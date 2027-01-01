# Architecture — HIMALAYA Engine

## Overview

HIMALAYA Engine is a modular 3D geospatial engine. The engine library (`engine/`) provides reusable systems. Applications like the Nepal viewer (`examples/nepal_viewer/`) build on the engine.

## Module Dependency Graph

```
nepal_viewer (graphical)
    └── himalaya_engine
            ├── core.blood        (raylib)
            ├── math.blood        (std)
            ├── camera.blood      (raylib)
            ├── geospatial.blood  (std)
            ├── coordinates.blood (std — pure f64 math, no I/O)
            ├── terrain.blood     load: std.sys.Fs | render: raylib
            ├── rendering.blood   (raylib, math)
            ├── hgt.blood         (std.sys.Fs — no raylib)
            └── metadata.blood    (std.sys.Fs, std.json — no raylib)

hello_terrain (synthetic graphical demo)
    └── himalaya_engine
            ├── core, camera, terrain (render), rendering, math, geospatial

terrain_info (headless)
    └── himalaya_engine
            ├── metadata.blood    (std.sys.Fs)
            ├── terrain.blood     load functions (std.sys.Fs)
            └── geospatial.blood  (std)

coord_query (headless)
    └── himalaya_engine
            └── coordinates.blood (pure math — no I/O, no raylib)

hgt_query (headless)
    └── himalaya_engine
            └── hgt.blood         (std.sys.Fs only)
```

### Headless vs. Graphical Boundary

The engine separates data-loading operations from GPU operations:

| Operation | Backend | Window Required |
|---|---|---|
| `load_dataset_metadata` | `std.sys.Fs` | No |
| `load_source_terrain` | `std.sys.Fs` | No |
| `load_source_terrain_validated` | `std.sys.Fs` | No |
| `load_hgt_tile`, `hgt_query` | `std.sys.Fs` | No |
| `terrain_config`, coordinate math | Pure functions | No |
| `load_render_terrain` | `raylib.Backend` | Yes |
| `draw_render_terrain` | `raylib.Backend` | Yes |
| Shader management, sky rendering | `raylib.Backend` | Yes |

Headless tools provide `std.sys.Host` (which includes `std.sys.Fs`) without providing `raylib.Backend`. The Blood type system enforces this at compile time — a function with `needs { raylib.Backend }` cannot be called without a GPU context.

**Link-time caveat:** Because headless tools depend on the `himalaya_engine` package, which contains modules referencing raylib types (e.g. `RenderTerrain`, `raylib.Model`), the Blood package system requires `raylib` as a build dependency. This causes the linker to pull in `libGL.so.1` and `libX11.so.6` as shared library dependencies even for headless binaries. These libraries must be present on the system but are never initialized — no GPU context, window, or display server connection is created. The tools run correctly without `DISPLAY` or `WAYLAND_DISPLAY`. Eliminating this link-time dependency would require splitting the engine into separate headless and graphical packages (planned for a future release).

## Data Flow

```
Mapzen .hgt tiles (composite, includes SRTM among others)
    → Python process_terrain.py (bilinear resample, void mask)
    → u16 heightmap (.raw) + validity mask (.mask) + metadata (.json)

Headless path (no window, no GPU — needs std.sys.Fs only):
    → load_dataset_metadata() → DatasetMetadata (validated JSON)
    → load_source_terrain_validated() → SourceTerrain (elevations in meters)
    → source_elevation_bilinear() → elevation queries

Graphical path (extends headless — needs raylib.Backend):
    → load_render_terrain() → RenderTerrain (GPU chunk meshes)
    → draw_render_terrain() → OpenGL rendering

Native HGT path (no Python required, headless):
    .hgt tile → load_hgt_tile() → HgtTile → hgt_query() → ElevationResult
```

## Source/Render Separation

The core architectural invariant: **rendering modifications never alter scientific data**.

- `SourceTerrain.heightmap` stores elevations in meters (f32)
- `source_elevation_m(source, wx, wz)` always returns the original elevation
- `RenderTerrain` stores GPU meshes built from source data at 1.0x scale
- Vertical exaggeration is applied in the vertex shader (`pos.y *= vertExag`)
- `world_y_to_elev()` reverses the render transform to recover source elevation
- `hgt_query()` operates on raw HGT data, independent of any rendering pipeline

## Metric Scaling

The engine maps geographic bounds to world coordinates using WGS84 ellipsoidal scale factors computed at the tile midpoint latitude:

- NS distance: `height_deg × M(φ_mid) × π/180` (meridional radius of curvature)
- EW distance: `width_deg × N(φ_mid) × cos(φ_mid) × π/180` (prime vertical radius)
- The larger dimension maps to `base_world_size` (default 800 units)
- The smaller dimension is proportionally shorter
- `m_per_unit` is constant across both axes (from the larger dimension)

This ellipsoidal equirectangular projection has sub-meter NS accuracy across a 0.5° tile (NS full-tile residual <0.01 m). EW accuracy degrades by ±116m at tile edges due to the inherent projection limitation. See [ACCURACY.md](ACCURACY.md) for measured error values.

## Terrain Chunk System

The heightmap is divided into a grid of chunks (default 4x4 = 16 chunks):

- Each chunk: up to (chunk_pix+1)² vertices, capped at the heightmap boundary
- Interior chunks share one edge vertex row/column with the next chunk
- Boundary chunks have fewer vertices — no artificial flat strip
- Triangles with any void vertex are omitted (holes in the mesh)
- Index format: u16 (max 65,535 vertices per chunk)
- All chunks share the same shader

## Coordinate Systems

| System | Type | Usage |
|---|---|---|
| Geodetic (lat/lon/h, WGS84) | `GeodeticCoord` (f64) | Scientific coordinates, conversions |
| ECEF (x/y/z, meters) | `ECEFCoord` (f64) | Datum transformations, intermediate |
| ENU (east/north/up, meters) | `ENUCoord` (f64) via `LocalFrame` | Local tangent plane, future rendering basis |
| Geographic (lat/lon, WGS84) | `GeoCoord` / `GeoBounds` (f64) | Source data, user display, queries |
| World (x, y, z in engine units) | f32 | Rendering, camera, picking |
| Heightmap pixel (row, col) | u64 | Internal terrain sampling |

### Geodetic ↔ ECEF (coordinates.blood)

- `GeodeticCoord`: lat_deg [-90,+90], lon_deg [-180,+180], height_m (ellipsoidal)
- `ECEFCoord`: x/y/z in meters, right-handed (X→prime meridian, Z→north pole)
- Forward: `geodetic_to_ecef()` — closed-form, exact match with PROJ
- Inverse: `ecef_to_geodetic()` — Bowring's iterative method (1976/1985)
  - Convergence: 1e-12 rad (~6μm), max 10 iterations
  - Polar special case: handles x=0, y=0 without division by zero
- Validation: `validate_geodetic()` / `validate_ecef()` reject NaN/Inf/out-of-range
- Checked variants: `geodetic_to_ecef_checked()` / `ecef_to_geodetic_checked()` fail with `CoordError`
  - `ecef_to_geodetic_checked()` verifies convergence via round-trip (fails if error > 1m)
- Height is explicitly ellipsoidal. SRTM heights are orthometric (EGM96). No silent conversion.

### ENU Local Tangent Plane (coordinates.blood — Phase 2.3B)

- `ENUCoord`: east/north/up in meters, right-handed (East × North = Up)
- `LocalFrame`: precomputed rotation matrix anchored at a geodetic origin
  - Stores sin/cos of origin lat/lon and the origin's ECEF position
  - Reuses these for all points converted through the same frame
- Conversions: `geodetic_to_enu()`, `enu_to_geodetic()`, `ecef_to_enu()`, `enu_to_ecef()`
- Checked variants: all four conversions have `_checked()` variants with input validation
- `local_frame_checked()` rejects polar origins (|lat| > 89.99°) and invalid coordinates
- ENU coordinates are frame-relative: different LocalFrames produce different ENU for the same point
- Vertical axis follows the ellipsoid normal, not the geoid or gravity vector
- Forward error vs PROJ topocentric: max 4.17 nm (90 points)
- Round-trip: max 2.13×10⁻¹⁴° latitude, max 2.79 nm height

### Equirectangular projection (geospatial.blood → terrain.blood)

Conversion functions: `geo_to_world_x/z`, `world_to_lat/lon`, `elev_to_world_y`, `world_y_to_elev`.

## Grid Registration

- **HGT tiles**: Pixel-is-point. Edge-registered. First/last samples sit on degree boundaries.
- **Processed heightmaps**: Pixel-is-area. Sample centers at half-pixel offsets from grid edges.
- **Half-cell correction**: Mesh vertices are placed at pixel centers, not grid boundaries. Query functions apply the same `-0.5` pixel offset. For a 512-pixel grid, the correction shifts vertex positions by ~54m.
- **Edge behavior**: Vertex counts are capped at the heightmap boundary — no pixels are extrapolated beyond the data extent.

## Void Handling

- HGT source: -32768 is void/nodata
- Bilinear interpolation: positive-weight void propagates (query returns void)
- Zero-weight corners: void values ignored
- Processed heightmap: separate `.mask` file tracks per-pixel validity
- `source_elevation_m()` returns bilinear-interpolated elevation (no validity check)
- `source_elevation_bilinear()` returns `SourceElevation` with explicit validity flag
- Mesh generation omits triangles with any void vertex (visible holes)
- Void vertex heights set to 0.0 (below terrain base) as a visual cue
- Terrain picking uses exact ray-triangle intersection and reports validity

## Precision Analysis

### Coordinate Conversions (Phase 2.2 — compiled Blood vs PROJ)

Measured by running the actual compiled `coord_query` binary and comparing
output against pyproj (EPSG:4979 ↔ EPSG:4978). 184 test points across
Nepal and global edge cases. See `test_coordinate_conversions.py`.

| Conversion | Max error | Mean error | Notes |
|---|---|---|---|
| Geodetic→ECEF (forward) | 5.12e-9 m | 3.49e-9 m | f64 rounding-order difference |
| ECEF→Geodetic latitude (inverse vs PROJ) | 1.24 mm | 7.25e-6 mm | Bowring vs PROJ at orbital altitude |
| ECEF→Geodetic height (inverse vs PROJ) | 1.31e-3 m | 7.50e-6 m | Bowring vs PROJ at orbital altitude |
| Round-trip latitude | 1.07e-13° | 7.20e-15° | Forward + inverse accumulation |
| Round-trip height | 1.30e-8 m | 6.30e-10 m | Sub-nanometer at ground level |

### Equirectangular Projection (Phase A — Python reimplementations vs PROJ)

- Geographic coordinates: f64 throughout (~2.5×10⁻¹¹ m precision)
- World coordinates: f32 (0.0007m max error, measured)
- Ellipsoidal equirectangular projection (WGS84 M/N radii at midpoint):
  - NS full-tile error: **<0.01 m** (below measurement resolution)
  - NS 0.1° segment error: up to 0.33 m
  - EW at centre latitude: 0.04 m
  - EW at tile edges: **±116 m** (inherent projection limitation, 0.24%)
- u16 quantization: ±0.060m (negligible)
- Dominant error source: upstream data uncertainty (±16m SRTM LE90)

## Shader Architecture

One terrain shader pair (vertex + fragment):

- **Vertex**: applies vertical exaggeration, corrects normals for non-uniform scaling
- **Fragment**: elevation-based materials, snow system, lighting, atmospheric scattering, tonemapping, 10 debug modes

### Atmospheric Rendering (Visual 03A)

Three CPU-side uniforms drive per-pixel atmospheric haze:

| Uniform | Computation | Purpose |
|---|---|---|
| `dawnFactor` | Smoothstep of sun red-blue difference | Dawn vs daylight intensity |
| `scatterBase` | Fog color × dawn-modulated coefficients | Base haze color |
| `glowColor` | Dawn-interpolated warm↔cool | Horizon glow tint |

The fragment shader blends atmospheric haze proportional to elevation and camera distance. `draw_mountain_sky()` renders a tuned dawn-to-daylight sky gradient for standard render mode; debug modes use the simpler `draw_sky_gradient()`.

No texture dependencies — all materials and atmosphere are procedural from math.

## Performance Budget (Intel HD 630)

- 524K triangles at 1600x900: ~60 FPS (vertex-bound)
- 2 valueNoise + procedural materials: ~31 FPS (fragment-bound)
- Maximum per-fragment: 2 noise + 18 texture reads for 30+ FPS
- Atmospheric rendering overhead: ~0.5ms at Medium quality (measured); see [docs/BENCHMARK_03A.md](docs/BENCHMARK_03A.md)
