"""Process SRTM HGT tiles into a cropped, resampled u16 heightmap for the engine."""
import argparse, struct, math, json, re, sys
from pathlib import Path

NODATA = -32768

def read_hgt(path):
    data = Path(path).read_bytes()
    n = math.isqrt(len(data) // 2)
    if n not in (1201, 3601) or len(data) != 2 * n * n:
        raise ValueError(f"Unexpected HGT size: {len(data)} bytes ({n}x{n})")
    elevations = struct.unpack(f">{n*n}h", data)
    return elevations, n

def sample_tiles(tiles_data, lat, lon):
    """Bilinear interpolation with correct void handling.

    Returns (elevation, True) for valid samples,
    (None, False) for void/nodata, or raises ValueError for out-of-coverage.
    """
    for path, elevs, n, south, west in tiles_data:
        if south <= lat <= south + 1 and west <= lon <= west + 1:
            k = n - 1
            row_f = (south + 1 - lat) * k
            col_f = (lon - west) * k
            if abs(row_f - round(row_f)) < 1e-9:
                row_f = round(row_f)
            if abs(col_f - round(col_f)) < 1e-9:
                col_f = round(col_f)
            r0 = min(math.floor(row_f), k - 1)
            c0 = min(math.floor(col_f), k - 1)
            fr = row_f - r0
            fc = col_f - c0

            def get(r, c):
                v = elevs[r * n + c]
                return None if v == NODATA else v

            nw, ne = get(r0, c0), get(r0, c0 + 1)
            sw, se = get(r0 + 1, c0), get(r0 + 1, c0 + 1)

            weights = [
                ((1 - fc) * (1 - fr), nw),
                (fc * (1 - fr), ne),
                ((1 - fc) * fr, sw),
                (fc * fr, se),
            ]

            total = 0.0
            for w, v in weights:
                if w == 0:
                    continue
                if v is None:
                    return None, False
                total += w * v
            return total, True

    raise ValueError(f"No tile covers ({lat}, {lon})")

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--tiles", nargs="+", required=True, type=Path)
    p.add_argument("--output", required=True, type=Path)
    p.add_argument("--south", required=True, type=float)
    p.add_argument("--north", required=True, type=float)
    p.add_argument("--west", required=True, type=float)
    p.add_argument("--east", required=True, type=float)
    p.add_argument("--size", default=512, type=int)
    a = p.parse_args()

    tiles_data = []
    for path in a.tiles:
        m = re.fullmatch(r"([NS])(\d{2})([EW])(\d{3})\.hgt", path.name, re.I)
        if not m:
            p.error(f"Invalid HGT filename: {path.name}")
        south = int(m[2]) * (1 if m[1].upper() == "N" else -1)
        west = int(m[4]) * (1 if m[3].upper() == "E" else -1)
        elevs, n = read_hgt(path)
        tiles_data.append((str(path), elevs, n, south, west))
        print(f"Loaded {path.name}: {n}x{n}, SW=({south},{west})")

    size = a.size
    print(f"Resampling to {size}x{size}...")

    elev_min = float("inf")
    elev_max = float("-inf")
    void_count = 0
    grid = []
    validity = []
    for row in range(size):
        lat = a.north - (row + 0.5) / size * (a.north - a.south)
        for col in range(size):
            lon = a.west + (col + 0.5) / size * (a.east - a.west)
            try:
                e, valid = sample_tiles(tiles_data, lat, lon)
            except ValueError:
                e, valid = None, False
            if valid and e is not None:
                grid.append(e)
                validity.append(True)
                if e < elev_min:
                    elev_min = e
                if e > elev_max:
                    elev_max = e
            else:
                grid.append(None)
                validity.append(False)
                void_count += 1

    if elev_min == float("inf"):
        p.error("No valid elevation data found")

    print(f"Elevation range: {elev_min:.1f}m - {elev_max:.1f}m")
    if void_count > 0:
        print(f"Void pixels: {void_count} of {size*size} ({100*void_count/(size*size):.2f}%)")

    elev_range = elev_max - elev_min
    if elev_range < 1:
        elev_range = 1

    NODATA_U16 = 0
    out = bytearray(size * size * 2)
    mask = bytearray(size * size)
    for i in range(len(grid)):
        if validity[i] and grid[i] is not None:
            u16 = int((grid[i] - elev_min) / elev_range * 65535 + 0.5)
            u16 = max(0, min(65535, u16))
            out[i * 2] = u16 & 0xFF
            out[i * 2 + 1] = (u16 >> 8) & 0xFF
            mask[i] = 1
        else:
            out[i * 2] = NODATA_U16 & 0xFF
            out[i * 2 + 1] = (NODATA_U16 >> 8) & 0xFF
            mask[i] = 0

    a.output.parent.mkdir(parents=True, exist_ok=True)
    a.output.write_bytes(out)
    print(f"Written: {a.output} ({len(out)} bytes)")

    if void_count > 0:
        mask_path = a.output.with_suffix(".mask")
        mask_path.write_bytes(mask)
        print(f"Validity mask: {mask_path} ({len(mask)} bytes)")

    meta = {
        "bounds": {"south": a.south, "north": a.north, "west": a.west, "east": a.east},
        "grid_size": size,
        "elevation_min_m": round(elev_min, 6),
        "elevation_max_m": round(elev_max, 6),
        "encoding": "u16 little-endian, row-major from NW",
        "byte_order": "little-endian",
        "nodata_u16": NODATA_U16,
        "nodata_policy": "void pixels encoded as 0, separate .mask file marks validity (1=valid, 0=void)",
        "void_count": void_count,
        "total_pixels": size * size,
        "grid_registration": "pixel-is-area (sample centers at half-pixel offsets)",
        "horizontal_crs": "EPSG:4326 (WGS 84)",
        "vertical_datum": "EGM96 geoid",
        "source": "unknown (see provenance fields)",
        "source_url": "unknown",
        "distributor": "unknown",
        "upstream_datasets": "unknown",
        "product_version": "unknown",
        "acquisition_epoch": "unknown",
        "download_date": "unknown",
        "processing_history": "bilinear resampling from HGT source tiles",
        "license": "Public domain (NASA/USGS)",
        "validation_status": "UNVALIDATED",
    }
    meta_path = a.output.with_suffix(".json")
    meta_path.write_text(json.dumps(meta, indent=2))
    print(f"Metadata: {meta_path}")

if __name__ == "__main__":
    main()
