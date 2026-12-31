# HIMALAYA Engine

**An experimental, open-source 3D geospatial engine built in Blood, starting with the geography of Nepal.**

> **Status: v0.1.0-alpha** — Early development preview. The engine renders real-world elevation data with interactive navigation, geographic coordinate display, and elevation queries. Scientific accuracy is unvalidated. Not production-ready.

## What It Does

HIMALAYA Engine loads real-world elevation data and renders interactive 3D terrain with:

- **Geographic elevation queries** — select a location, get source elevation at both native HGT resolution (~30m) and processed grid resolution
- **Source/render separation** — rendering exaggeration never alters scientific measurements
- **Native HGT reader** — query original elevation tiles directly at 1-arcsecond resolution
- **Coordinate display** — real-time latitude, longitude, and elevation with correct decimal formatting
- **Multiple render modes** — standard, albedo, normals, snow mask, materials, lighting, atmosphere, elevation
- **Cinematic rendering** — procedural materials, snow system, atmospheric perspective, ACES tonemapping
- **Scientific data panel** — dataset source, CRS, vertical datum, resolution, validation status
- **Offline operation** — no network, no cloud, no GPU compute required

## Quick Start

### Requirements

- Linux x86-64
- [Blood](https://blood-lang.org/) v0.0.23
- Python 3.9+ (for terrain processing and tests)
- Clang 16+ (for raylib C backend)

### Build

```bash
# Clone with submodules (raylib-blood)
git clone --recurse-submodules https://github.com/TheVishalKumar369/himalaya-engine.git
cd himalaya-engine

# If you already cloned without --recurse-submodules:
# git submodule update --init --recursive

# Set Blood toolchain
export PATH="$HOME/.blood/bin:$PATH"
export BLOOD_TOOLCHAIN=0.0.23

# Build raylib C backend (once, fetches raylib sources automatically)
cd raylib-blood && make fetch && make backend && cd ..

# Download and process terrain data (~40 MB download)
./scripts/download_terrain.sh

# Build everything
./scripts/build.sh

# Run
./scripts/run.sh
```

### Quick Demo (No Datasets)

```bash
# After building raylib backend (see above):
blood build hello_terrain.main -o build/hello_terrain
./build/hello_terrain
```

This renders procedural terrain generated from noise functions. No geographic datasets or downloads required.

### Controls

| Key | Action |
|---|---|
| WASD | Move camera |
| Mouse | Look around |
| Shift | Run (3x speed) |
| Space / Ctrl | Ascend / Descend |
| E | Cycle vertical exaggeration (0.8x / 1.0x / 1.2x / 1.5x) |
| V | Cycle render mode (10 modes) |
| N | Toggle snow |
| G | Toggle fog |
| L | Toggle lighting preset |
| M | Toggle tonemapping |
| Tab | Toggle scientific data panel |
| F1 | Toggle HUD |
| F3 | Toggle wireframe |
| F8 | Screenshot |
| Left Click | Terrain pick (shows coordinates and elevation) |
| [ / ] | Adjust sun angle |
| Escape | Exit |

### Launch Options

| Flag | Description |
|---|---|
| `--benchmark` | Run 300-frame benchmark (uncapped FPS) |
| `--screenshot` | Capture screenshot and exit |

## Architecture

```
himalaya-engine/
    engine/                 # Reusable engine library
        core.blood          # Window, lifecycle, configuration
        math.blood          # Noise, interpolation, utility math
        camera.blood        # FPS camera with fly controls
        geospatial.blood    # WGS84 coordinates, geographic bounds, dataset info
        terrain.blood       # Source/render terrain, heightmap loading, chunk meshes
        rendering.blood     # Shader management, sky rendering, render modes
        hgt.blood           # Native HGT tile reader (no GPU dependency)
        metadata.blood      # Dataset metadata loader (JSON)
    shaders/terrain/        # GLSL 330 vertex and fragment shaders
    examples/
        nepal_viewer/       # Interactive Nepal terrain viewer
        hgt_query/          # Headless HGT elevation query tool
        hello_terrain/      # Synthetic offline demo (no datasets needed)
    tools/geospatial/       # Python terrain processing pipeline
    datasets/               # Terrain data, manifests, and provenance
    scripts/                # Build, run, test, download scripts
```

### Source vs. Render Terrain

The engine strictly separates measured data from visual representation:

- **Source terrain** holds original elevations in meters. Geographic queries always return source values.
- **Render terrain** holds GPU meshes with visual exaggeration, materials, and effects.

Changing vertical exaggeration from 1.0x to 1.5x makes mountains appear steeper, but `source_elevation_m()` still returns the original measurement.

## Terrain Data

The Nepal viewer uses elevation tiles from the Mapzen Terrain Tiles service:

| Property | Value |
|---|---|
| Distributor | Mapzen / Tilezen via AWS S3 |
| Upstream sources | Multiple: NASA SRTM, ASTER GDEM, NED, ETOPO1 |
| Native resolution | 1 arcsecond (~30m) |
| Render resolution | Resampled to 512x512 (~109m) |
| Region | 28.2N-28.7N, 83.6E-84.1E (Annapurna/Ghandruk) |
| CRS | EPSG:4326 (WGS 84) |
| Vertical datum | EGM96 geoid (assumed, not verified for composite) |
| License | Public domain |

**Important:** These tiles are NOT raw NASA SRTM v3. They are a Mapzen composite product that uses SRTM as one of several sources. Per-pixel provenance is unknown.

Run `./scripts/download_terrain.sh` to download and process the data.

## Scientific Limitations

This engine is experimental and under scientific validation.

- Elevation accuracy is **unvalidated** — SRTM nominally ±16m (90% LE), not independently verified for this composite
- Elevation tiles are a Mapzen composite, not raw NASA SRTM; per-pixel provenance unknown
- SRTM regions measure surface elevation (DSM), not bare earth (DTM)
- The 512x512 processed grid reduces resolution from ~30m to ~109m
- EGM96 geoid heights assumed, not ellipsoidal heights
- No independent field validation has been performed
- Equirectangular projection introduces **248m max distance error** over the 0.5° pilot region (measured against PROJ WGS84 geodesic; see `test_scientific_evidence.py` and [ACCURACY.md](ACCURACY.md))
- Not suitable for navigation, construction, or safety-critical applications

## Minimum Tested Hardware

| Component | Spec |
|---|---|
| CPU | Intel i7-7700HQ (2017) |
| GPU | Intel HD Graphics 630 |
| RAM | 16 GB |
| Resolution | 1600x900 |
| FPS | 30+ target |

## Technology

| Component | Technology |
|---|---|
| Language | Blood v0.0.23 |
| Graphics | raylib-blood (raylib 6.5-dev) |
| Graphics API | OpenGL 3.3 / GLSL 330 |
| Terrain data | Mapzen Terrain Tiles (composite, includes NASA SRTM) |
| Processing | Python 3 |

## Geospatial Reference Tests

The repository includes a Python reference implementation and synthetic parity tests:

```bash
# Run reference tests
python3 -m unittest test_reference -v

# Generate synthetic test fixture
python3 parity.py synthetic-test

# Query a tile
python3 reference.py synthetic-test/N28E083.hgt 28.5 83.5 --source synthetic --vertical arbitrary
```

See the [input contract](#input-contract) below for the HGT format specification.

## Input Contract

Uncompressed one-degree HGT with 1201 or 3601 point samples per edge, north row first, signed big-endian 16-bit meters. Standard N/S and E/W filename encodes the southwest corner. Queries use latitude then longitude in decimal degrees, WGS 84 assumed. Endpoints are inclusive. Reject out-of-bounds inputs. A -32768 value is void. The viewer's processed 512 grid is a separate derivative and cannot be read as raw HGT.

## Future Roadmap

- [x] Native Blood HGT reader (engine/hgt.blood)
- [x] Mouse-based terrain point selection with coordinate display
- [x] Metric geographic scaling (separate NS/EW at correct latitude)
- [x] Native HGT elevation service integrated into viewer (multi-tile support)
- [x] Validity mask support for void/nodata pixel tracking
- [x] Synthetic offline demonstration (no datasets needed)
- [ ] Photographic texture materials (CC0 albedo maps)
- [ ] LOD terrain streaming
- [ ] Copernicus DEM GLO-30 support
- [ ] Multiple dataset regions
- [ ] Measurement tools (distance, slope, profile)
- [ ] Scientific validation against surveyed reference points

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

Engine source code is licensed under the [Apache License 2.0](LICENSE).

Geographic datasets are not included in this repository and carry their
own terms — see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) and
[DATA_POLICY.md](DATA_POLICY.md) for details.
