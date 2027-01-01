# Changelog

All notable changes to HIMALAYA Engine are documented here.

## [Unreleased] - Nepal Viewer Visual Upgrade

### Added
- Terrain shader visual upgrade: improved procedural materials, snow coverage, atmospheric fog, directional lighting (Visual 01+02)
- Atmospheric rendering system (Visual 03A): dawn gradient sky (`draw_mountain_sky`), elevation-dependent haze, CPU-side dawn/scatter/glow uniform pre-computation
- 3 new shader uniforms: `dawnFactor`, `scatterBase`, `glowColor` for atmospheric scattering in `terrain.fs`
- Graphics quality system: Low / Medium / High levels controlling shader detail (`detailLevel` uniform, Q key to cycle)
- Benchmark harness: 1000-frame measurement window with 120-frame warmup, deterministic mode (camera/sun frozen), CSV export of raw frame timings
- 6 camera presets (`--preset 0-5`) covering Ghandruk Sunrise, Ghandruk Daylight, East Ridge, High Summit, Panorama, and Valley View
- `--quality` and `--preset` command-line flags for nepal_viewer
- `coord_query` example: headless coordinate conversion and measurement tool
- Benchmark verification scripts: `scripts/verify_benchmark.py` (independent Python statistics verification), `scripts/run_interleaved_bench.sh` (interleaved benchmark runner)
- Benchmark evidence: 12 interleaved benchmark logs with raw CSV frame timings in `bench/`
- Performance documentation: [docs/BENCHMARK_03A.md](docs/BENCHMARK_03A.md) with measured results and methodology

### Changed
- Benchmark mode now uses 1000 measurement frames (was 300) with 120-frame warmup
- `draw_mountain_sky` replaces `draw_sky_gradient` for standard render mode (mode 0); debug modes still use the original gradient
- nepal_viewer HUD displays graphics quality level

### Fixed
- Deterministic benchmark mode: camera input and sun advancement now frozen during benchmark measurement (was only frozen during screenshot mode), eliminating mouse-induced frame time variance
- Preset 2 camera position: moved to (83.85, 28.30, 2000m) with adjusted pitch to prevent exposed background

## [Unreleased] - v0.2.0 Phase 2.1: Headless File I/O

### Added
- Headless terrain loading: `load_dataset_metadata`, `load_source_terrain`, and `load_source_terrain_validated` use `std.sys.Fs` instead of `raylib.Backend`
- `terrain_info` example (`examples/terrain_info/`): headless tool for loading and inspecting terrain data without a graphical window
- GeoBounds accessor functions: `bounds_south`, `bounds_north`, `bounds_west`, `bounds_east`
- Synthetic terrain generator (`scripts/gen_synthetic_terrain.py`) for testing without real datasets
- Headless test suite (`test_headless_terrain.py`): 22 tests covering metadata loading, terrain loading, error handling, truncated data, missing masks, void handling, and headless execution
- Verification suite expanded to 11 stages (106 Python tests, 16 parity readings, 4 builds)

### Changed
- `load_dataset_metadata` signature: `needs { raylib.Backend }` → `needs { std.sys.Fs }`
- `load_source_terrain` signature: `needs { raylib.Backend }` → `needs { std.sys.Fs } fails { TerrainError }` (now properly rejects invalid data)
- `load_source_terrain_validated` signature: `needs { raylib.Backend }` → `needs { std.sys.Fs }`
- Removed `raylib.unload_file_data` calls — `std.sys.Fs.read` returns owned `Vec<u8>` with automatic cleanup

### Fixed
- `load_source_terrain` now rejects invalid/truncated heightmap files with explicit errors instead of logging warnings and continuing with corrupt data

## [Unreleased] - Pre-Alpha Stabilization

### Fixed
- Mesh boundary strip: vertex counts capped at heightmap boundary — no flat strip from extrapolated data
- Void geometry: triangles with any void vertex are omitted from mesh (visible holes instead of artificial zero-elevation geometry)
- Projection error claim: corrected from "~3m" to **248m max** (measured against PROJ WGS84 geodesic)
- f32 precision claim: corrected from "~0.05m" to **0.0002m** (measured)

### Added
- Apache License 2.0 (LICENSE file)
- Ray-triangle terrain picking (exact Möller–Trumbore via raylib, replaces ray-march approximation)
- Scientific evidence tests (test_scientific_evidence.py): 12 tests with pyproj validation
- Complete error budget with 6 distinguished error sources
- THIRD_PARTY_NOTICES.md: complete dependency audit with verified licenses (Blood MIT, raylib zlib, GLFW zlib, etc.)

### Changed
- Terrain picking uses grid-cell ray march + exact ray-triangle intersection (was ray-march + binary-search approximation)
- ACCURACY.md: rewritten with measured error values from PROJ geodesic comparison
- SCIENTIFIC_VALIDATION.md: added measured-vs-claimed table, corrected projection error
- ARCHITECTURE.md: updated chunk system docs, precision analysis with measured values
- README.md: license section updated, projection error documented, experimental status emphasized

## [Unreleased] - Third Correction Pass

### Fixed
- Validity mask propagation: source_elevation_m() and source_elevation_bilinear() now use bilinear interpolation with void/NoData propagation — invalid samples cannot silently become zero-meter measurements
- Grid registration: half-cell offset correction for pixel-is-area registration — mesh vertices placed at pixel centers (~54m shift for 512-grid)
- Elevation queries use bilinear interpolation matching the mesh geometry (was nearest-neighbor with integer truncation)
- Terrain picking reports validity at intersection point
- nepal_viewer HUD displays NoData status for camera and pick elevations

### Added
- source_elevation_bilinear(): bilinear interpolation with explicit validity, out-of-bounds detection, and void propagation
- TerrainHit.valid field for validity-aware terrain picking
- 41 comprehensive validation tests: multi-tile boundaries, negative elevations, valid zero elevation, NoData propagation, missing tiles, malformed datasets, coordinate round trips, grid registration, exaggeration invariance
- Local CI verification script (scripts/verify_local.sh)
- hello_terrain build in CI workflow and test script
- Precision analysis in ARCHITECTURE.md

### Changed
- source_elevation_m() uses bilinear interpolation with half-cell offset (was nearest-neighbor)
- source_elevation_checked() delegates to source_elevation_bilinear()
- Mesh vertex positions corrected for pixel-is-area registration
- Test suite expanded from 21 to 62 Python tests

## [Unreleased] - Second Correction Pass

### Fixed
- Coordinate formatting: replaced integer truncation with fmt_f64_fixed_ties_even (preserves leading zeros: 84.00500)
- Terrain picking: replaced fixed 1.0-unit ray march with adaptive coarse march + 16-step binary refinement
- Input validation: load_source_terrain_validated now fails on truncated/empty heightmaps and mismatched masks instead of logging and continuing
- Terrain loader now reads .mask validity file (dimensions validated, void vs zero-elevation distinguished)

### Added
- ElevationService multi-tile container for native HGT queries across adjacent tiles
- nepal_viewer loads N28E083 + N28E084 HGT tiles and displays native-resolution elevation alongside processed values
- Synthetic offline demonstration (examples/hello_terrain/): procedural terrain with no external datasets required
- Geographic coordinate formatting functions: format_lat, format_lon, format_coord, format_elevation
- TerrainMode enum (Scientific / Visualization) for future mode switching
- SourceElevation struct with explicit validity for checked terrain queries
- Source elevation invariance test (exaggeration independence verified at 0.8x/1.0x/1.5x/2.0x)
- Dataset metadata JSON committed for Annapurna region

### Changed
- Terrain pick HUD now shows native HGT elevation, processed elevation, and rendered elevation separately
- CI workflow: fixed Blood installer flag (--version instead of --toolchain), added workflow_dispatch

## [Unreleased] - First Correction Audit

### Fixed
- Bilinear interpolation in process_terrain.py: void values now propagate correctly (positive-weight missing values fail the query instead of being averaged with valid neighbors)
- Out-of-bounds queries now raise explicit errors instead of silently returning 0
- Hardcoded elevation parameters (64.0, 7967.0, 512) replaced with JSON metadata loading
- Dataset provenance: tiles are from Mapzen Terrain Tiles (composite), not raw NASA SRTM v3
- Geographic scale: NS and EW metric distances now computed separately at the correct latitude
- Test script: parity comparison now actually executes (was generating fixture but never checking)

### Added
- Native Blood HGT reader (engine/hgt.blood): big-endian i16 decoding, void handling, bilinear interpolation, f64 precision, no GPU dependency
- Dataset metadata loader (engine/metadata.blood): JSON parsing with validation of encoding, byte order, bounds, elevation range
- Headless HGT query tool (examples/hgt_query/): reads queries.json, produces readings.json for parity checking
- Terrain picking: click to query geographic coordinates and elevation
- Separate validity mask (.mask file) for void/nodata pixels in processed heightmaps
- 12 process_terrain regression tests (test_process_terrain.py)
- DATA_POLICY.md: void handling, exaggeration policy, grid registration, projection limitations
- SCIENTIFIC_VALIDATION.md: validation status, what has been verified, what validation would require
- CITATION.cff
- GitHub Actions CI workflow (Python tests, Blood type check, parity tests)

### Changed
- TerrainConfig: separate world_size_x/world_size_z for rectangular geographic regions
- Metric scaling uses cos(mid_latitude) equirectangular projection instead of averaging NS/EW
- Dataset manifest: corrected provenance to show Mapzen as distributor, multiple upstream sources
- README: corrected build instructions (--recurse-submodules), provenance, limitations

## [0.1.0-alpha] - 2026-12-31

### Added
- Core engine library with modular Blood source files
- Geospatial module with WGS84 coordinate system, geographic bounds, bilinear interpolation
- Source/render terrain separation: rendering exaggeration never alters scientific measurements
- Terrain chunk renderer loading u16 heightmaps (512x512, 4x4 grid, 524K triangles)
- Geographic coordinate conversion (world-to-geo, geo-to-world)
- Elevation query API returning source measurements in meters
- FPS fly camera with WASD/mouse/shift-run controls
- GLSL 330 terrain shader with procedural materials, snow, atmospheric fog, ACES tonemapping
- 10 render/debug modes
- Sky gradient renderer with sun-angle interpolation
- Nepal viewer example application (Annapurna/Ghandruk region)
- Scientific data panel showing dataset source, CRS, vertical datum, accuracy status
- Vertical exaggeration toggle (0.8x / 1.0x / 1.2x / 1.5x)
- Lighting presets (Neutral Daylight / Himalayan Sunrise)
- Python reference HGT reader with bilinear interpolation
- Synthetic parity test suite (8 unit tests + 16-reading parity check)
- Terrain download and processing scripts
- Dataset manifest with provenance metadata
- Build/run/test scripts
