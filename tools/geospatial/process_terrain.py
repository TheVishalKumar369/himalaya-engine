"""Process SRTM HGT tiles into a cropped, resampled u16 heightmap for the engine."""
import argparse, struct, math, json
from pathlib import Path

def read_hgt(path):
    data = Path(path).read_bytes()
    n = math.isqrt(len(data) // 2)
    if n not in (1201, 3601):
        raise ValueError(f"Unexpected HGT size: {n}x{n}")
    elevations = struct.unpack(f">{n*n}h", data)
    return elevations, n

def sample_tiles(tiles_data, lat, lon):
    for path, elevs, n, south, west in tiles_data:
        if south <= lat <= south + 1 and west <= lon <= west + 1:
            row = (south + 1 - lat) * (n - 1)
            col = (lon - west) * (n - 1)
            r0 = min(int(row), n - 2)
            c0 = min(int(col), n - 2)
            fr = row - r0
            fc = col - c0
            def get(r, c):
                v = elevs[r * n + c]
                return None if v == -32768 else v
            nw, ne = get(r0, c0), get(r0, c0 + 1)
            sw, se = get(r0 + 1, c0), get(r0 + 1, c0 + 1)
            corners = [nw, ne, sw, se]
            if any(c is None for c in corners):
                valid = [c for c in corners if c is not None]
                return sum(valid) / len(valid) if valid else 0
            return (nw * (1 - fc) + ne * fc) * (1 - fr) + (sw * (1 - fc) + se * fc) * fr
    return 0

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

    import re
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
    grid = []
    for row in range(size):
        lat = a.north - (row + 0.5) / size * (a.north - a.south)
        for col in range(size):
            lon = a.west + (col + 0.5) / size * (a.east - a.west)
            e = sample_tiles(tiles_data, lat, lon)
            grid.append(e)
            if e < elev_min:
                elev_min = e
            if e > elev_max:
                elev_max = e

    print(f"Elevation range: {elev_min:.1f}m - {elev_max:.1f}m")

    elev_range = elev_max - elev_min
    if elev_range < 1:
        elev_range = 1

    out = bytearray(size * size * 2)
    for i, e in enumerate(grid):
        u16 = int((e - elev_min) / elev_range * 65535 + 0.5)
        u16 = max(0, min(65535, u16))
        out[i * 2] = u16 & 0xFF
        out[i * 2 + 1] = (u16 >> 8) & 0xFF

    a.output.parent.mkdir(parents=True, exist_ok=True)
    a.output.write_bytes(out)
    print(f"Written: {a.output} ({len(out)} bytes)")

    meta = {
        "source": "NASA SRTM v3",
        "license": "Public domain (NASA/USGS)",
        "horizontal_crs": "EPSG:4326 (WGS 84)",
        "vertical_datum": "EGM96 geoid",
        "bounds": {"south": a.south, "north": a.north, "west": a.west, "east": a.east},
        "grid_size": size,
        "elevation_min_m": round(elev_min, 1),
        "elevation_max_m": round(elev_max, 1),
        "encoding": "u16 little-endian, row-major from NW",
    }
    meta_path = a.output.with_suffix(".json")
    meta_path.write_text(json.dumps(meta, indent=2))
    print(f"Metadata: {meta_path}")

if __name__ == "__main__":
    main()
