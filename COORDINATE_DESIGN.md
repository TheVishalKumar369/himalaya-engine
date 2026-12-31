# Technical Design: Coordinate System Architecture

## Status: PROPOSAL — not yet implemented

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

**For geographic positioning**: Latitude/longitude round-trips are exact (0.0m
error). The engine maps coordinates correctly — it just converts them to world
units with the wrong scale factor.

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

### 6. Ellipsoidal Equirectangular (recommended immediate fix)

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
| Pilot region NS error | **0.00 m** |
| Pilot region EW error | 0.04 m |
| Nepal-wide NS error (per 0.5° tile) | **0.00 m** |
| Nepal-wide EW error (per 0.5° tile) | **0.04 m** |
| Implementation complexity | Minimal — replace 2 constants |
| Breaking changes | None — same coordinate system, just better scale factors |
| f32 precision | Unchanged (0.003 m) |

**This is a 6000× improvement (248m → 0.04m) for approximately 10 lines of
code change.**

### 7. PROJ-Based Independent Validation

Not a runtime coordinate system — a test-time reference. Already implemented
in `test_scientific_evidence.py` using pyproj. Should be extended to validate
the corrected scale factors.

## Measured Errors: Current vs Proposed

### Per 0.5° tile (the streaming unit)

| Metric | Current | Ellipsoidal Equirect | UTM | Custom TM |
|--------|---------|---------------------|-----|-----------|
| Max NS error | 248 m | 0.00 m | 28 m | 22 m |
| Max EW error | 151 m | 0.04 m | 37 m | 29 m |
| f32 ULP | 0.003 m | 0.003 m | 0.40 m | 0.37 m |
| Implementation | 0 lines | ~10 lines | ~100 lines + PROJ | ~100 lines + PROJ |

### Nepal-wide (future streaming)

| Metric | Current (single tile) | Ellipsoidal (per-tile) | Custom TM |
|--------|----------------------|------------------------|-----------|
| Max NS error | 2,074 m | 0.00 m/tile | 186 m |
| Max EW error | 16,378 m | 0.04 m/tile | 665 m |
| Tile seaming | N/A | Exact (shared formula) | Exact |
| f32 precision | 0.003 m/tile | 0.003 m/tile | 0.37 m |

## Recommended Implementation Plan

### Phase A: Ellipsoidal Scale Factors (immediate, 0 risk)

**What**: Replace the constant `111320.0` with WGS84 ellipsoidal formulas.
**Where**: `engine/terrain.blood` → `terrain_config()` function.
**Lines changed**: ~10.
**Risk**: None — same projection, just correct scale factors.
**Error reduction**: 248m → 0.04m per tile.

```
// In terrain_config(), replace:
//   let ns_m = bounds_height_deg(bounds).to_f32() * 111320.0
//   let ew_m = bounds_width_deg(bounds).to_f32() * 111320.0 * cos_lat
// With:
//   let ns_m = bounds_height_deg(bounds).to_f32() * m_per_deg_lat(mid_lat)
//   let ew_m = bounds_width_deg(bounds).to_f32() * m_per_deg_lon(mid_lat)
```

New helper functions in `engine/geospatial.blood`:

```
pub fn m_per_deg_lat(lat_deg: f64) -> f64
    // M(φ) × π/180 using WGS84 ellipsoid parameters

pub fn m_per_deg_lon(lat_deg: f64) -> f64
    // N(φ) × cos(φ) × π/180 using WGS84 ellipsoid parameters
```

### Phase B: Per-Tile Coordinate System (future, for streaming)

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

The current engine assumes all elevations are on the EGM96 geoid (consistent
with SRTM). If other elevation sources with different vertical datums are
added, geoid separation values must be applied. This requires:

- EGM96 geoid model (lookup table or spherical harmonic expansion)
- Conversion between orthometric height (EGM96) and ellipsoidal height (WGS84)
- Per-dataset datum metadata

Not needed until non-SRTM elevation sources are integrated.

## Error Source Hierarchy (Updated)

After implementing Phase A:

| Source | Error | Category |
|--------|-------|----------|
| Source data (SRTM LE90) | ±16 m vertical | Dominant |
| Raster resolution (512 grid) | 109 m horizontal | Resolution-limited |
| Bilinear interpolation | ~30 m (terrain-dependent) | Resolution-limited |
| Equirectangular projection | **0.04 m** | Negligible |
| u16 quantization | ±0.056 m | Negligible |
| f32 world coordinates | 0.0002 m | Negligible |
| f64 geographic coordinates | ~10⁻¹¹ m | Negligible |

The projection would drop from the dominant engine error to the least
significant error — a 6000× improvement.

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

These are future concerns that require more complex projections. The
ellipsoidal equirectangular approach is sufficient for all planned use
cases (terrain visualization up to country scale with per-tile streaming).
