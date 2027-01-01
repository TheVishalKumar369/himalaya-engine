# HIMALAYA Engine v0.2.0 Development Plan

**Status:** Phase 2.3B (ENU Core) COMPLETE — Phase 2.3C validation planned
**Prerequisite:** v0.1.0-alpha merged and tagged (done)

## Theme: Coordinate System Foundation + Headless Decoupling

v0.2.0 establishes the coordinate system depth needed for multi-tile streaming and decouples file I/O from the graphics backend so headless tools work without a window context.

## Architecture Findings from v0.1.0

### Strengths to Preserve

- Source/render separation — rendering exaggeration never alters scientific data
- WGS84 ellipsoidal formulas — correct M(phi) and N(phi) eliminate NS formula error
- Validity tracking — .mask files prevent void/zero confusion
- Fail-on-invalid pattern — rejects bad input rather than silently continuing
- GPU boundary clarity — `needs { raylib.Backend }` makes dependencies explicit
- Headless HGT path — hgt.blood uses std.sys.Fs, independent of graphics

### Issues to Address

| Issue | Impact | Fix |
|---|---|---|
| ~~metadata.blood uses raylib for file I/O~~ | ~~Headless tools can't load metadata~~ | **DONE** — Migrated to std.sys.Fs |
| ~~terrain.blood load functions use raylib I/O~~ | ~~Headless tools can't load terrain data~~ | **DONE** — Migrated to std.sys.Fs |
| hgt_query hardcodes N28E083 tile | Example isn't reusable as a template | Parameterize tile path |
| `METERS_PER_DEG_LAT` constant unused | Dead code after ellipsoidal migration | Remove |
| `DEG_TO_RAD` duplicated across modules | Inconsistency | Consolidate into math.blood |
| 15-parameter shader update function | Hard to extend | Introduce ShaderUniforms struct |
| No checked coordinate conversions | Out-of-bounds inputs produce garbage | Add bounds-checking variants |

### Missing APIs for Reusability

**Critical:**
- Headless file I/O (metadata + terrain loading without raylib)
- Multi-tile terrain stitching
- Terrain data format documentation for third-party developers

**Important:**
- Geodesic distance and bearing calculations
- Terrain profile/transect queries
- Render mode as enum instead of raw u64
- Configurable camera controls

## Coordinate System APIs

### New Types

```
GeodeticCoord { lat_deg: f64, lon_deg: f64, height_m: f64 }  -- WGS84 geodetic
ECEFCoord { x: f64, y: f64, z: f64 }                         -- Earth-Centered Earth-Fixed
ENUCoord { east: f64, north: f64, up: f64 }                   -- Local East-North-Up
```

### Conversion Functions (all pure Blood, f64)

```
geodetic_to_ecef(GeodeticCoord) -> ECEFCoord
ecef_to_geodetic(ECEFCoord) -> GeodeticCoord
geodetic_to_enu(point: GeodeticCoord, origin: GeodeticCoord) -> ENUCoord
enu_to_geodetic(ENUCoord, origin: GeodeticCoord) -> GeodeticCoord
ecef_to_enu(ECEFCoord, origin: GeodeticCoord) -> ENUCoord
enu_to_ecef(ENUCoord, origin: GeodeticCoord) -> ECEFCoord
```

### Implementation Notes

- All conversions are closed-form (geodetic-to-ECEF is direct)
- ECEF-to-geodetic uses Bowring's iterative method (2-3 iterations for Earth)
- All intermediate computations in f64
- Validated against PROJ at >100 test points across Nepal's latitude range (26.3-30.4N, 80.0-88.2E)
- Altitude test range: -100m to 9000m

## Camera-Relative Floating-Origin Rendering

### Problem

For regions larger than ~50km, f32 vertex positions lose sub-meter precision. Nepal spans ~800km E-W.

### Solution

- Store all world positions in f64 (CPU-side)
- Each frame, subtract camera position before converting to f32 for GPU upload
- GPU always works with camera-relative coordinates (magnitudes < 50km, f32 ULP < 0.006m)
- Camera matrix uses f64 for view computation, f32 for the final MVP upload

### Implementation

- Add `CameraRelativeTransform` that takes f64 world positions and camera position, outputs f32 offsets
- Chunk meshes store f64 origin + f32 vertex offsets (vertices are already chunk-relative)
- Per-frame: upload `chunk_origin - camera_pos` as f32 uniform, vertex shader adds it

### Unchanged

- Source terrain (f32 heightmap, adequate for single-tile)
- Shader uniforms (already camera-relative for fog/atmosphere)
- Terrain picking (works in world coordinates)

## Multi-Tile Terrain Architecture

### Per-Tile Coordinate System

- Each tile computes its own M(phi_mid) and N(phi_mid) scale factors
- Tiles at the same latitude share identical EW scale factors
- Geographic boundaries are shared exactly (no gaps)
- Adjacent tile metric sizes differ by ~4m per 0.5 degree of latitude separation

### Tile Loading

- Load tiles on demand as camera moves
- Each tile is an independent SourceTerrain + RenderTerrain pair
- Shared vertex positions at tile boundaries
- Maximum loaded tiles limited by RAM (16GB allows ~40 tiles at 512x512)

## Datum Handling

### Horizontal Datum

- v0.2.0 scope: WGS84 only (matches all current data sources)
- Future: ITRFxx alignment (sub-cm differences, not needed yet)

### Vertical Datum

- EGM96 geoid model for orthometric-to-ellipsoidal conversion
- Needed when mixing SRTM (EGM96 orthometric) with other sources
- Implementation: precomputed geoid grid (15' resolution, ~1MB lookup table)
- Deferred until non-SRTM elevation sources are integrated

## PROJ Validation Strategy

- Validate all 6 coordinate conversion functions against pyproj
- Test grid: 100+ points spanning Nepal (26.3-30.4N, 80.0-88.2E)
- Altitude range: -100m to 9000m
- Tolerance: < 1mm for round-trips, < 0.01m for PROJ comparison
- Tests in Python (test_coordinate_conversions.py)

## Implementation Order

1. **Headless I/O decoupling** — ~~prerequisite for clean testing~~ **DONE (Phase 2.1)**
2. **Coordinate types and geodetic-ECEF conversion** — **DONE (Phase 2.2)**
3. **ENU conversion** — **DONE (Phase 2.3B)** — LocalFrame-based, validated vs PROJ topocentric
4. **PROJ validation suite** — **DONE** — 184+90 test points, altitude-stratified tolerances
5. **Camera-relative floating-origin** — enables large regions
6. **Multi-tile loading** — uses all of the above
7. **Vertical datum handling** — only if new elevation sources added

## Resource Requirements

### Development Machine

| Resource | Available | v0.2.0 Demand |
|---|---|---|
| CPU | i7-7700HQ (4C/8T) | Adequate |
| RAM | 16 GB | ~40 tiles at 512x512 (330MB data) |
| GPU | Intel HD 630 / GTX 1050M | Adequate for single-tile; multi-tile needs LOD (v0.3.0) |
| Disk | ~100 MB current | ~500 MB with all Nepal tiles (~60 tiles) |
| Network | None required | Terrain data downloaded once |

### Performance Estimates

| Scenario | Estimate |
|---|---|
| Single tile, HD 630 | 30+ FPS (unchanged) |
| 4 adjacent tiles, HD 630 | ~15 FPS without LOD |
| 4 adjacent tiles, GTX 1050 | 30+ FPS |
| Coordinate conversion | < 1 microsecond per point (estimate, not benchmarked) |
| Camera-relative transform | < 0.1ms per frame |

## Constraints

- All runtime math in native Blood (no Python at runtime)
- Python remains offline processing and independent validation
- No cloud infrastructure or paid services
- Arch Linux, 16GB RAM, Intel HD 630 / GTX 1050 Mobile
- Engine must remain independent of the private game project
