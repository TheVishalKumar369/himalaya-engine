# Technical Design: Coordinate System Architecture

## Status: Phases A–B IMPLEMENTED — Phases C–D proposed

## Problem Statement

The engine's equirectangular projection uses `METERS_PER_DEG_LAT = 111320.0`
(a constant derived from WGS84 semi-major axis) and `cos(mid_lat)` for EW
scaling. This introduces a **248m NS distance error** over the 0.5° Annapurna
pilot region, and would produce **2074m NS error and 16km+ EW error** across
all of Nepal.

### What the 248m Actually Represents

The 248m is a **uniform metric scale error**, not a per-point positional
displacement. The terrain is stretched by 0.45% in the NS direction because
111320 m/deg is incorrect for latitude 28°N.

| What | True (WGS84 ellipsoid) | Engine (constant) | Error |
|------|------------------------|-------------------|-------|
| m/deg latitude at 28.25°N | 110,823 | 111,320 | +497 m/deg |
| NS extent (0.5°) | 55,412 m | 55,660 m | +248 m |
| Relative error | — | — | +0.45% |

**For rendering**: The terrain shape is geometrically correct to within 0.45%.
Mountains, valleys, and ridgelines are in the right relative positions. This
is visually imperceptible.

**For measurement**: A 1 km NS distance is reported as 1004.5 m. This matters
for tools that display metric distances or areas.

**For geographic positioning**: Latitude/longitude round-trips are within f64
precision (<10⁻¹¹ m). The engine maps coordinates correctly — it just converts
them to world units with the wrong scale factor.

## Coordinate System Options Evaluated

### 1. WGS84 Geodetic (lat/lon/h)

Already used for geographic coordinates. f64 precision gives sub-nanometer
accuracy. Not directly usable for Cartesian rendering — must be projected.

### 2. ECEF (Earth-Centered Earth-Fixed)

| Property | Value |
|----------|-------|
| Coordinate magnitudes | ~5.6 million meters |
| f32 ULP at max | 0.07–0.12 m |
| Nepal-wide applicability | Yes |

ECEF coordinates are too large for f32 GPU rendering and are unintuitive for
a surface terrain engine. Not suitable as the primary rendering coordinate
system. Useful only as an intermediate for datum transformations.

**Verdict: Not recommended.**

### 3. Local ENU (East-North-Up) / Floating Origin

| Property | Value |
|----------|-------|
| Pilot region coordinates | ±25 km from center |
| Nepal-wide coordinates | ±410 km from center |
| f32 ULP (pilot) | 0.003 m |
| f32 ULP (Nepal-wide) | 0.049 m |
| Per-tile coordinates | ±28 km max |
| f32 ULP (per-tile) | 0.003 m |

A local tangent plane at the region center. Coordinates are metric and
axis-aligned (East, North, Up). With a floating origin that shifts per tile
or per camera position, f32 precision stays excellent everywhere.

**Verdict: Best long-term architecture for streaming.**

### 4. UTM Zones Covering Nepal

Nepal spans UTM zones 44N (78–84°E) and 45N (84–88°E). The zone boundary
at 84°E bisects the Annapurna pilot region.

| Property | Zone 44N | Zone 45N |
|----------|----------|----------|
| Pilot region NS error | 28 m | 64 m |
| Nepal far-edge error | 2,408 m | 2,408 m |
| Northing values | ~2.9–3.4 million | same |
| f32 ULP at max | 0.35–0.40 m | same |

The f32 precision problem: UTM northing values are ~3 million meters, giving
f32 ULP of ~0.4m. This is 100× worse than the current f32 precision (0.003m)
and would require camera-relative subtraction to restore rendering quality.

**Verdict: Zone boundary problem + f32 precision issue. Not recommended as-is.**

### 5. Custom Transverse Mercator (central meridian 84°E)

| Property | Value |
|----------|-------|
| Pilot region NS error | 22 m |
| Nepal-wide max error | 665 m (at corners) |
| Central meridian | 84°E (centered on Nepal) |
| Scale factor | 0.9996 (standard UTM) |

Better than UTM for Nepal because a single zone covers the whole country.
But still has the f32 northing problem (~3 million meters) and introduces
its own scale factor distortion (0.04%).

**Verdict: Viable if combined with floating origin. More complex than needed.**

### 6. Ellipsoidal Equirectangular (implemented)

Replace the constant `111320.0` with the WGS84 ellipsoidal formulas:

```
M(φ) = a(1-e²) / (1 - e²sin²φ)^(3/2)     (meridional radius)
N(φ) = a / (1 - e²sin²φ)^(1/2)             (normal radius)

m_per_deg_lat = M(φ_mid) × π/180
m_per_deg_lon = N(φ_mid) × cos(φ_mid) × π/180
```

Computed once at the region midpoint latitude. No per-pixel computation.

| Property | Value |
|----------|-------|
| Pilot region NS error (full tile) | **<0.01 m** |
| Pilot region NS error (0.1° segments) | up to 0.33 m |
| Pilot region EW error (at centre) | 0.04 m |
| Pilot region EW error (at tile edges) | **±116 m** |
| Nepal-wide NS error (per 0.5° tile) | **<0.01 m** (at tile midpoint) |
| Nepal-wide EW error (per 0.5° tile) | **±116 m** (at tile edges) |
| Implementation complexity | Minimal — replace 2 constants |
| Breaking changes | None — same coordinate system, just better scale factors |
| f32 precision | Unchanged (0.003 m) |

**NS improvement**: The 248m NS formula error is reduced to below measurement resolution (→ <0.01m).

**EW limitation**: The EW error at the tile centre drops from 37m to 0.04m,
but the EW error at tile edges is still ±116m. This is inherent to
equirectangular projection — the parallel arc length at 28.2°N (49,090m)
differs from 28.7°N (48,859m) by 230m, and no single scale factor is correct
at all latitudes. The 0.04m figure applies **only at the midpoint latitude**.

**Verdict: Implemented. Eliminates the dominant NS formula error. Remaining
EW edge distortion (0.24%) is a projection limitation, not a formula error.**

### 7. PROJ-Based Independent Validation

Not a runtime coordinate system — a test-time reference. Already implemented
in `test_scientific_evidence.py` using pyproj. Should be extended to validate
the corrected scale factors.

## Measured Errors: Before vs After Ellipsoidal Fix

### Per 0.5° tile (the streaming unit)

| Metric | Before (constant 111320) | After (ellipsoidal) | UTM | Custom TM |
|--------|--------------------------|---------------------|-----|-----------|
| Max NS error | 248 m | <0.01 m (0.33 m for sub-segments) | 28 m | 22 m |
| EW error at centre | 37 m | 0.04 m | — | — |
| EW error at edges | 151 m | **116 m** | 37 m | 29 m |
| f32 ULP | 0.003 m | 0.003 m | 0.40 m | 0.37 m |

The ellipsoidal fix eliminates the NS error but cannot fix the EW edge
distortion — that is inherent to equirectangular projection. UTM and TM
projections have lower EW error because they are conformal, but suffer
from large-offset f32 precision problems.

### Nepal-wide (future streaming)

| Metric | Before (single tile) | After (per-tile) | Custom TM |
|--------|---------------------|-------------------|-----------|
| Max NS error | 2,074 m | <0.01 m/tile | 186 m |
| EW error at centre | — | 0.04 m/tile | — |
| EW error at edges | 16,378 m | ~116 m/tile | 665 m |
| Tile seaming | N/A | Exact (shared formula) | Exact |
| f32 precision | 0.003 m/tile | 0.003 m/tile | 0.37 m |

## Implementation Plan

### Phase A: Ellipsoidal Scale Factors — DONE

**What**: Replaced the constant `111320.0` with WGS84 ellipsoidal formulas.
**Where**: `engine/geospatial.blood` (4 new functions), `engine/terrain.blood` → `terrain_config()`.
**Result**: NS formula error reduced from 248m to below measurement resolution (<0.01m). EW centre error reduced (37m → 0.04m).
EW edge error reduced (151m → 116m) but cannot be eliminated by this projection.

Functions added in `engine/geospatial.blood`:

```
pub fn wgs84_meridional_radius(lat_deg: f64) -> f64
pub fn wgs84_prime_vertical_radius(lat_deg: f64) -> f64
pub fn m_per_deg_lat(lat_deg: f64) -> f64
pub fn m_per_deg_lon(lat_deg: f64) -> f64
```

Python reimplementations validated against PROJ WGS84 geodesic — see `test_scientific_evidence.py` (22 tests). Direct compiled Blood parity testing planned for v0.2.0.

### Phase B: Geodetic ↔ ECEF Coordinate Types — DONE

**What**: Native Blood coordinate types and WGS84 geodetic↔ECEF conversions.
**Where**: `engine/coordinates.blood`, `examples/coord_query/`.
**Result**: Forward conversion max error 5.12×10⁻⁹ m (f64 rounding) across 180 valid points.
Inverse errors altitude-stratified: terrestrial max 0.47 μm lat, 0.27 μm height;
orbital max 1.24 mm lat at ISS orbit (Bowring vs PROJ divergence). Round-trip max ~13 nm height.

Types added in `engine/coordinates.blood`:

```
GeodeticCoord { lat_deg: f64, lon_deg: f64, height_m: f64 }  -- WGS84 ellipsoidal
ECEFCoord { x: f64, y: f64, z: f64 }                         -- Earth-Centered Earth-Fixed
CoordValidation                                                -- Validation result enum
CoordError { message: str }                                    -- Error type
```

Functions added:

```
pub fn geodetic_to_ecef(GeodeticCoord) -> ECEFCoord
pub fn ecef_to_geodetic(ECEFCoord) -> GeodeticCoord
pub fn geodetic_to_ecef_checked(lat, lon, h) -> ECEFCoord fails { CoordError }
pub fn ecef_to_geodetic_checked(x, y, z) -> GeodeticCoord fails { CoordError }
pub fn validate_geodetic(lat, lon, h) -> CoordValidation
pub fn validate_ecef(x, y, z) -> CoordValidation
```

Conventions:
- Latitude: geodetic, degrees, positive north, [-90, +90]
- Longitude: degrees, positive east, [-180, +180]
- Height: ellipsoidal (above WGS84 ellipsoid), meters
- ECEF: right-handed, meters. X→prime meridian, Y→90°E, Z→north pole
- **Height is NOT orthometric**. SRTM elevations must not be assigned to height_m.

Validated against pyproj (EPSG:4979 ↔ EPSG:4978) across 184 deterministic test points
(180 valid, 4 invalid) including Nepal grid (132), landmarks (12), geographic extremes (4),
global edge cases (32: poles, equator, antimeridian, near-axis ECEF, orbital altitudes).
Inverse tolerances are altitude-stratified (terrestrial/high-altitude/orbital).

### Phase B.2: ENU Local Tangent Plane — DONE

**What**: East-North-Up coordinate system with precomputed LocalFrame rotation.
**Where**: `engine/coordinates.blood` (+170 lines), `examples/coord_query/main.blood` (+ENU mode).
**Result**: Forward conversion max error 4.17 nm (vs PROJ topocentric, 90 points).
Round-trip max 2.13×10⁻¹⁴° latitude, 2.79 nm height. Distance-preserving rotation
verified to < 1×10⁻⁸ m.

Types added in `engine/coordinates.blood`:

```
ENUCoord { east: f64, north: f64, up: f64 }         -- East-North-Up (meters)
LocalFrame { origin, origin_ecef, sin/cos lat/lon }  -- Precomputed rotation frame
```

Functions added:

```
pub fn local_frame(GeodeticCoord) -> LocalFrame
pub fn local_frame_checked(lat, lon, h) -> LocalFrame fails { CoordError }
pub fn ecef_to_enu(ECEFCoord, LocalFrame) -> ENUCoord
pub fn enu_to_ecef(ENUCoord, LocalFrame) -> ECEFCoord
pub fn geodetic_to_enu(GeodeticCoord, LocalFrame) -> ENUCoord
pub fn enu_to_geodetic(ENUCoord, LocalFrame) -> GeodeticCoord
pub fn ecef_to_enu_checked(x, y, z, LocalFrame) -> ENUCoord fails { CoordError }
pub fn enu_to_ecef_checked(e, n, u, LocalFrame) -> ECEFCoord fails { CoordError }
pub fn geodetic_to_enu_checked(lat, lon, h, LocalFrame) -> ENUCoord fails { CoordError }
pub fn enu_to_geodetic_checked(e, n, u, LocalFrame) -> GeodeticCoord fails { CoordError }
pub fn validate_enu(e, n, u) -> CoordValidation
```

Conventions:
- Right-handed: East × North = Up
- East along the parallel (positive eastward)
- North along the meridian (positive northward)
- Up along the ellipsoid normal (positive upward)
- ENU coordinates are relative to a LocalFrame — not comparable across frames
- Polar origins (|lat| > 89.99°) rejected by checked constructor
- `local_frame()` precomputes sin/cos and ECEF to avoid per-point redundancy

Validated against PROJ topocentric pipeline (pyproj 3.8.0, PROJ 9.8.1) across 90 points
(Nepal grid, landmarks, analytical, global edge cases, antimeridian, cross-frame).
49 Blood-native tests cover identity, axis orientation, orthonormality, right-handedness,
round-trip, distance preservation, negative heights, antimeridian, polar boundaries,
invalid inputs, multiple frames, curvature effects, and Annapurna-region references.

### Phase B.1: Per-Tile Coordinate System (future, for streaming)

When implementing Nepal-wide terrain streaming, each tile computes its own
scale factors at its midpoint latitude. Tiles are stitched by shared vertex
positions at boundaries (same latitude → same scale factors for shared edges).

This requires no architectural change — just calling `terrain_config()` with
each tile's bounds instead of the global bounds.

### Phase C: Floating-Origin Rendering (future, for large regions)

For regions larger than ~100 km, subtract the camera position from all vertex
coordinates before sending to the GPU. This keeps f32 precision near the
camera regardless of absolute position.

Required for Nepal-wide streaming but not needed for 0.5° tiles.

### Phase D: Datum Handling (future, for validation)

SRTM elevations are orthometric (referenced to a geoid model). The engine's
`height_m` is ellipsoidal (WGS84). If orthometric heights are used without
correction, a systematic vertical offset equal to the local geoid undulation
is introduced. Converting between the two requires a geoid model lookup
(e.g. EGM96, EGM2008) and per-dataset datum metadata.

Not needed until non-SRTM elevation sources are integrated or until the
systematic ellipsoidal/orthometric offset must be corrected.

## Error Source Hierarchy (After Ellipsoidal Fix)

| Source | Error | Category |
|--------|-------|----------|
| Source data (SRTM LE90) | ±16 m vertical | Dominant, uncontrollable |
| Raster resolution (512 grid) | 109 m horizontal | Resolution-limited |
| **EW projection distortion** | **116 m at tile edges** | **Projection limitation** |
| Bilinear interpolation | ~30 m (terrain-dependent) | Resolution-limited |
| NS midpoint approximation | 0.33 m | Negligible |
| u16 quantization | ±0.060 m | Negligible |
| f32 world coordinates | 0.0007 m | Negligible |
| f64 geographic coordinates | ~10⁻¹¹ m | Negligible |

The NS formula error (248m) is reduced to below measurement resolution. The EW projection distortion
(116m at edges) remains as an inherent limitation of equirectangular
projection, comparable in magnitude to the raster resolution.

## Implementation Requirements Checklist

- [x] Native Blood implementation (no PROJ dependency at runtime)
- [x] f64 geographic calculations (already in place)
- [x] f32 camera-relative GPU rendering (already in place)
- [x] Preserve original elevation data (Phase A doesn't touch elevation)
- [x] Support future Nepal-wide streaming (per-tile scale factors)
- [x] Maintain renderer compatibility (same coordinate system)
- [x] Quantify errors against independent references (pyproj tests)
- [x] Distinguish error sources (6-source budget documented)

## What This Design Does NOT Address

- Vertical datum transformations (EGM96 ↔ WGS84 ellipsoidal)
- UTM grid convergence
- Map-scale rendering for distances > ~200 km
- Conformal projection properties (angle preservation)
- Geodesic path rendering (great circle routes)
- **EW metric accuracy at tile edges** — requires per-row scaling or a conformal projection

These are future concerns that require more complex projections. The
ellipsoidal equirectangular approach is sufficient for terrain visualization.
Applications requiring accurate EW distances across the full tile (e.g.,
area measurement) should use geodesic computations, not the projected
coordinates.
