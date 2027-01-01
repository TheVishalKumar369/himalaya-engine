# HIMALAYA Engine

**An open-source 3D geospatial engine built in Blood, starting with the geography of Nepal.**

> **Status: v0.1.0-alpha** — Early development preview. The engine renders real-world elevation data with interactive navigation, geographic coordinate display, and elevation queries. Scientific accuracy is unvalidated. Not production-ready.

## What Is HIMALAYA Engine?

HIMALAYA Engine is a reusable 3D terrain engine for loading, querying, and rendering real-world elevation data. It is extracted from a private game project but is fully independent — any Blood developer can use the engine library to build their own geospatial application.

The engine currently covers a pilot region in the Annapurna range of Nepal (28.2–28.7°N, 83.6–84.1°E), with architecture designed for future multi-tile streaming across larger regions.

### Core Capabilities

- **Geographic elevation queries** — select a location, get source elevation at both native HGT resolution (~30m) and processed grid resolution
- **Source/render separation** — rendering exaggeration never alters scientific measurements
- **Native HGT reader** — query original elevation tiles directly at 1-arcsecond resolution (no Python dependency at runtime)
- **WGS84 ellipsoidal scaling** — sub-meter NS accuracy, correct EW proportions at tile midpoint
- **Coordinate display** — real-time latitude, longitude, and elevation with correct decimal formatting
- **Multiple render modes** — standard, albedo, normals, snow mask, materials, lighting, atmosphere, elevation (10 total)
- **Cinematic rendering** — procedural materials, snow system, atmospheric scattering, elevation-dependent haze, ACES tonemapping
- **Scientific data panel** — dataset source, CRS, vertical datum, resolution, validation status
- **Offline operation** — no network, no cloud services, no GPU compute required

## Why Blood?

[Blood](https://blood-lang.org/) is a systems-level language with explicit ownership semantics (`move`/`view`), compile-time memory safety, and dependency injection (`needs { ... }`). It compiles to native code via C.

For a geospatial engine, Blood provides:

- **Predictable performance** — no GC pauses during rendering or large dataset processing
- **Memory safety** — ownership tracking prevents use-after-free in terrain chunk management
- **Clear GPU boundaries** — `needs { raylib.Backend }` makes GPU dependencies explicit in function signatures, so headless tools (like `hgt_query`) never accidentally link graphics code
- **Lightweight binary** — the full viewer builds to ~900KB

Blood is early-stage (toolchain v0.0.23), which means limited ecosystem and tooling compared to Rust or C++. This project serves as both a real-world test of Blood for systems programming and a standalone geospatial engine.

## How Blood, raylib, and Python Fit Together

| Component | Role | When It Runs |
|---|---|---|
| **Blood** (engine library + examples) | All runtime code: terrain loading, coordinate math, elevation queries, rendering, camera | At runtime |
| **raylib** (via `raylib-blood` bindings) | Windowing, OpenGL context, input, mesh upload, shader compilation, texture management | At runtime (linked) |
| **Python** (`tools/geospatial/`) | Offline terrain processing: downloads HGT tiles, resamples to engine format, generates metadata JSON, runs validation tests | Build time / test time only |

Python is never required at runtime. The engine reads preprocessed `.raw` heightmaps and `.json` metadata, or loads `.hgt` tiles directly via the native Blood HGT reader. Python exists for two purposes: preparing terrain datasets and providing an independent reference implementation for correctness testing.

## Quick Start

### Requirements

- Linux x86-64
- [Blood](https://blood-lang.org/) v0.0.23
- Python 3.9+ (for terrain processing and tests)
- Clang 16+ (for raylib C backend)
- OpenGL 3.3 capable GPU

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

### Headless Terrain Inspection (No GPU)

```bash
# Generate synthetic terrain fixture (no downloads needed)
python3 scripts/gen_synthetic_terrain.py synthetic-terrain

# Inspect terrain metadata
./build/terrain_info synthetic-terrain/synthetic_32.json

# Query elevation at a coordinate
./build/terrain_info synthetic-terrain/synthetic_32.json --query 27.5 85.5

# Works without a display server
unset DISPLAY WAYLAND_DISPLAY
./build/terrain_info datasets/nepal/annapurna_512_u16.json --query 28.45 83.85
```

### Verification

```bash
# Run the full local verification suite
./scripts/test.sh
```

This runs Blood type checking, all Python test suites (106 tests), Blood/Python HGT parity checks (16 readings), and compiles all five examples. All verification is local — see [CI Status](#ci-status) below.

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
| Q | Cycle graphics quality (Low / Medium / High) |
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
| `--benchmark` | Run 1000-frame benchmark with 120-frame warmup (uncapped FPS) |
| `--screenshot` | Capture screenshot and exit |
| `--quality <low\|medium\|high>` | Set graphics quality level (default: high) |
| `--preset <0-5>` | Start at a predefined camera position |

## Architecture

```
himalaya-engine/
    engine/                 # Reusable engine library (namespace: himalaya_engine)
        core.blood          # Window lifecycle, configuration
        math.blood          # Noise, interpolation, utility math
        camera.blood        # FPS fly camera with controls
        geospatial.blood    # WGS84 coordinates, ellipsoidal scaling, geographic bounds
        terrain.blood       # Source/render terrain, heightmap, chunk meshes, picking
        rendering.blood     # Shader management, sky rendering, render modes
        hgt.blood           # Native HGT tile reader (no GPU dependency)
        metadata.blood      # Dataset metadata loader with JSON validation
    shaders/terrain/        # GLSL 330 vertex and fragment shaders
    examples/
        nepal_viewer/       # Interactive Nepal terrain viewer (requires datasets)
        hgt_query/          # Headless HGT elevation query tool
        hello_terrain/      # Synthetic offline demo (no datasets needed)
        terrain_info/       # Headless terrain dataset inspector
        coord_query/        # Headless coordinate conversion tool
    tools/geospatial/       # Python terrain processing pipeline
    datasets/               # Terrain data, manifests, and provenance
    scripts/                # Build, run, test, download scripts
```

### Source vs. Render Terrain

The engine strictly separates measured data from visual representation:

- **Source terrain** holds original elevations in meters. Geographic queries always return source values.
- **Render terrain** holds GPU meshes with visual exaggeration, materials, and effects.

Changing vertical exaggeration from 1.0x to 1.5x makes mountains appear steeper, but `source_elevation_m()` still returns the original measurement. This invariant is enforced by tests.

### Working Examples

| Example | Description | Datasets Required | Window |
|---|---|---|---|
| `hello_terrain` | Procedural terrain from noise functions | None | Yes |
| `nepal_viewer` | Interactive Annapurna region viewer with full HUD | Yes (`./scripts/download_terrain.sh`) | Yes |
| `hgt_query` | Headless elevation query tool (reads queries.json, outputs readings.json) | Synthetic tiles generated at build time | No |
| `terrain_info` | Headless terrain dataset inspector with optional elevation queries | Synthetic or real datasets | No |
| `coord_query` | Headless coordinate conversion and measurement tool | None | No |

## Geographic Data Sources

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
- Ellipsoidal equirectangular projection: NS full-tile residual <0.01m, EW error **±116m at tile edges** (0.24%, inherent to equirectangular projection). See [ACCURACY.md](ACCURACY.md) and `test_scientific_evidence.py`
- Not suitable for navigation, construction, or safety-critical applications

For detailed error measurements and budget, see [ACCURACY.md](ACCURACY.md) and [SCIENTIFIC_VALIDATION.md](SCIENTIFIC_VALIDATION.md).

## Hardware Requirements

| Component | Minimum Tested |
|---|---|
| CPU | Intel i7-7700HQ (4C/8T, 2017) |
| GPU | Intel HD Graphics 630 (OpenGL 3.3) |
| Dedicated GPU | Optional (GTX 1050 Mobile tested) |
| RAM | 16 GB |
| Disk | ~100 MB (source + datasets + build artifacts) |
| Resolution | 1600x900 |
| Target FPS | 30+ on integrated graphics |

The engine is designed for modest hardware. No GPU compute (CUDA/OpenCL/Vulkan) is required. All terrain processing is CPU-based. The dedicated GPU is optional — integrated Intel HD 630 sustains 30+ FPS at 1600x900 with procedural materials enabled.

## Technology Stack

| Component | Technology |
|---|---|
| Language | [Blood](https://blood-lang.org/) v0.0.23 |
| Graphics | raylib-blood (raylib 6.5-dev) |
| Graphics API | OpenGL 3.3 / GLSL 330 |
| Terrain data | Mapzen Terrain Tiles (composite, includes NASA SRTM) |
| Processing & tests | Python 3.9+ |
| Geospatial validation | pyproj (PROJ WGS84 geodesic reference) |

## CI Status

Hosted CI (GitHub Actions) is currently **unavailable** due to an external account restriction unrelated to this project. The CI workflow exists (`.github/workflows/`) but cannot run.

All verification is performed locally using `./scripts/test.sh`, which runs:

1. Blood type checking
2. Python reference tests (9 tests)
3. Python terrain processing regression tests (12 tests)
4. Python validation suite (41 tests)
5. Python scientific evidence tests (22 tests)
6. Blood build verification (all 5 examples)
7. Headless terrain tests (22 tests)
8. Blood/Python HGT parity checks (16 synthetic readings)

**Latest local result: 106 Python tests passing, 16 parity readings matching, all 5 examples building, 18/18 test stages passed.**

Contributors should run `./scripts/test.sh` before submitting changes.

## Geospatial Reference Tests

The repository includes a Python reference implementation and synthetic parity tests:

```bash
# Run all test suites
./scripts/test.sh

# Or run individual suites:
python3 -m unittest test_reference -v          # HGT reader correctness
python3 -m unittest test_process_terrain -v    # Processing pipeline
python3 -m unittest test_validation -v         # Comprehensive validation
python3 -m unittest test_scientific_evidence -v # Ellipsoidal formulas vs PROJ
```

## Input Contract

Uncompressed one-degree HGT with 1201 or 3601 point samples per edge, north row first, signed big-endian 16-bit meters. Standard N/S and E/W filename encodes the southwest corner. Queries use latitude then longitude in decimal degrees, WGS 84 assumed. Endpoints are inclusive. Reject out-of-bounds inputs. A -32768 value is void. The viewer's processed 512 grid is a separate derivative and cannot be read as raw HGT.

## Future Roadmap

### Completed (v0.1.0-alpha)

- [x] Native Blood HGT reader (engine/hgt.blood)
- [x] Mouse-based terrain point selection with coordinate display
- [x] WGS84 ellipsoidal metric scaling (separate NS/EW, sub-meter NS accuracy)
- [x] Native HGT elevation service integrated into viewer (multi-tile support)
- [x] Validity mask support for void/nodata pixel tracking
- [x] Synthetic offline demonstration (no datasets needed)
- [x] Ray-triangle terrain picking (exact intersection)
- [x] 84 Python tests + 16 Blood parity readings
- [x] Scientific error budget documented and measured against PROJ
- [x] Terrain shader visual upgrade (procedural materials, snow, fog, lighting)
- [x] Atmospheric rendering (dawn gradient sky, elevation-dependent haze, scatter/glow)
- [x] Graphics quality system (Low / Medium / High)
- [x] Benchmark harness (1000-frame measurement, 120-frame warmup, deterministic mode)
- [x] Camera presets (6 viewpoints across Annapurna region)

### Planned (v0.2.0)

- [ ] WGS84 geodetic / ECEF / local ENU coordinate conversion APIs
- [ ] Camera-relative floating-origin rendering
- [ ] Horizontal and vertical datum handling
- [ ] Multi-tile terrain streaming
- [ ] Independent PROJ validation for coordinate transforms

### Future

- [ ] Photographic texture materials (CC0 albedo maps)
- [ ] LOD terrain streaming
- [ ] Copernicus DEM GLO-30 support
- [ ] Multiple dataset regions beyond Nepal
- [ ] Measurement tools (distance, slope, profile)
- [ ] Scientific validation against surveyed reference points

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

Engine source code is licensed under the [Apache License 2.0](LICENSE).

Geographic datasets are not included in this repository and carry their
own terms — see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) and
[DATA_POLICY.md](DATA_POLICY.md) for details.
