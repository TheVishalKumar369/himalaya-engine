# Changelog

All notable changes to HIMALAYA Engine are documented here.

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
