# Accuracy Statement — HIMALAYA Engine v0.1.0-alpha

## Current Status: UNVALIDATED

No independent field validation has been performed. All elevation values
displayed by the engine are derived from Mapzen Terrain Tiles and have not
been compared against ground-truth survey points.

## Geodetic ↔ ECEF Conversion Accuracy

Compiled Blood coordinate conversions validated against pyproj (PROJ library)
using EPSG:4979 (geodetic 3D) and EPSG:4978 (ECEF). 184 test points
(180 valid, 4 invalid). See `test_coordinate_conversions.py`.

### Forward (geodetic → ECEF)

| Metric | Max | Mean | RMS |
|--------|-----|------|-----|
| 3D position error | 5.12×10⁻⁹ m | 3.49×10⁻⁹ m | 3.63×10⁻⁹ m |

Both implementations use the same closed-form formula. The ~5 nanometer
maximum difference is f64 rounding-order variation.

### Inverse (ECEF → geodetic) vs PROJ — altitude-stratified

Blood uses Bowring's iterative method; PROJ uses a different algorithm.
The two algorithms agree at the sub-micrometer level for terrestrial
altitudes but diverge at orbital altitudes where the iterative geometry
changes. Tolerances are stratified to prevent orbital divergence from
masking terrestrial regressions.

#### Terrestrial (h ≤ 10 km, 177 points)

| Metric | Max | Mean | RMS | Tolerance |
|--------|-----|------|-----|-----------|
| Latitude | 4.18×10⁻¹²° (0.47 μm) | 1.08×10⁻¹²° | 1.72×10⁻¹²° | 1×10⁻¹⁰° |
| Longitude | 2.84×10⁻¹⁴° | 2.13×10⁻¹⁶° | 2.27×10⁻¹⁵° | 1×10⁻¹⁰° |
| Height | 2.69×10⁻⁷ m (0.27 μm) | 6.39×10⁻⁸ m | 1.03×10⁻⁷ m | 1×10⁻⁶ m |

Terrestrial tolerances are ~24× the measured maximum, providing strong
regression detection without false positives.

#### High-altitude (10–100 km, 1 point)

| Metric | Max | Mean | RMS | Tolerance |
|--------|-----|------|-----|-----------|
| Latitude | 4.37×10⁻¹⁰° (0.049 mm) | 4.37×10⁻¹⁰° | 4.37×10⁻¹⁰° | 1×10⁻⁸° |
| Height | 2.61×10⁻⁵ m | 2.61×10⁻⁵ m | 2.61×10⁻⁵ m | 1×10⁻⁴ m |

#### Orbital (h > 100 km, 2 points: GEO 35786 km, ISS 408 km)

| Metric | Max | Mean | RMS | Tolerance |
|--------|-----|------|-----|-----------|
| Latitude | 1.11×10⁻⁸° (1.24 mm) | 5.55×10⁻⁹° | 7.84×10⁻⁹° | 5×10⁻⁸° |
| Height | 1.31×10⁻³ m | 6.56×10⁻⁴ m | 9.28×10⁻⁴ m | 1×10⁻² m |

The 1.24 mm maximum latitude difference occurs at ISS orbit altitude
(408 km, 45°N), where Bowring's and PROJ's algorithms diverge most.

### Round-trip (geodetic → ECEF → geodetic)

| Metric | Max | Mean | RMS |
|--------|-----|------|-----|
| Latitude | 1.07×10⁻¹³° | 7.20×10⁻¹⁵° | 1.25×10⁻¹⁴° |
| Longitude | 2.84×10⁻¹⁴° | 4.18×10⁻¹⁶° | 2.78×10⁻¹⁵° |
| Height | 1.30×10⁻⁸ m | 6.30×10⁻¹⁰ m | 1.29×10⁻⁹ m |

### Near-polar longitude exclusion

At |lat| ≥ 89.99°, ECEF p = sqrt(x² + y²) shrinks below ~1.1 km,
making atan2(y, x) poorly conditioned. Longitude is geometrically
undefined at the poles. The 89.99° threshold corresponds to p ≈ 1.1 km
where atan2 noise exceeds the test tolerance. Longitude comparisons
are excluded for these 10 polar test points.

### Supported height domain

Checked conversions accept heights ≥ -50,000 m (50 km below the ellipsoid).
This covers all terrestrial terrain, ocean floors, underground facilities,
and aerospace/orbital applications. Deep-interior-Earth inputs (below -50 km)
are rejected because geodetic inversion can be non-unique in the ellipsoid's
evolute zone (which begins at ~-6,335 km). The unchecked APIs accept any
finite height but provide no uniqueness or convergence guarantees outside
the supported domain.

### Important distinction: conversion precision vs real-world accuracy

These numbers measure **numerical conversion precision** — how accurately
the Blood code reproduces the mathematical transformation between coordinate
systems. They say nothing about how accurately the engine's coordinates match
physical reality. Real-world accuracy depends on upstream data quality
(±16m SRTM), vertical datum assumptions, and measurement equipment.

## ENU Local Tangent Plane Accuracy

Compiled Blood ENU conversions validated against PROJ topocentric pipeline
(pyproj 3.8.0, PROJ 9.8.1). 1,049 deterministic test points across 12
categories: Annapurna region, Nepal-wide, multiple origins, equatorial,
southern hemisphere, antimeridian, near-polar, negative heights, high-
altitude, tiny offsets, large separations, identity. See
`test_enu_conversions.py`.

### Forward (geodetic → ENU vs PROJ topocentric): 1,049 points

| Metric | Max | Mean | RMS | P95 | P99 |
|--------|-----|------|-----|-----|-----|
| 3D error | 1.12×10⁻⁸ m | 9.54×10⁻¹⁰ m | 1.92×10⁻⁹ m | 3.76×10⁻⁹ m | 9.32×10⁻⁹ m |
| East | 2.79×10⁻⁹ m | 1.65×10⁻¹⁰ m | 4.05×10⁻¹⁰ m | 9.31×10⁻¹⁰ m | 1.86×10⁻⁹ m |
| North | 9.31×10⁻⁹ m | 5.74×10⁻¹⁰ m | 1.48×10⁻⁹ m | 3.03×10⁻⁹ m | 7.92×10⁻⁹ m |
| Up | 9.31×10⁻⁹ m | 5.62×10⁻¹⁰ m | 1.16×10⁻⁹ m | 2.07×10⁻⁹ m | 4.66×10⁻⁹ m |

Worst-case point: (-43.84°, -170.32°, h=-241m) with origin at (49.92°, 177.91°),
category: negative ellipsoidal height.

The ~11 nm maximum 3D difference is ECEF subtraction and rotation ULP noise.
High-altitude and negative-height points contribute the largest errors due to
larger ECEF magnitudes.

### Round-trip (geodetic → ENU → geodetic): 1,049 points

| Metric | Max | Mean | RMS | P95 | P99 |
|--------|-----|------|-----|-----|-----|
| Latitude | 3.13×10⁻¹³° (~35 nm) | 5.97×10⁻¹⁵° | 1.71×10⁻¹⁴° | 2.13×10⁻¹⁴° | 6.04×10⁻¹⁴° |
| Longitude | 1.14×10⁻¹²° | 5.39×10⁻¹⁵° | 4.16×10⁻¹⁴° | 2.84×10⁻¹⁴° | 2.84×10⁻¹⁴° |
| Height | 1.42×10⁻⁷ m | 1.01×10⁻⁹ m | 6.56×10⁻⁹ m | 2.14×10⁻⁹ m | 7.63×10⁻⁹ m |

Worst-case latitude: high-altitude point (7.22°, 80.79°).
Worst-case height: near-polar point (-89.98°, 165.26°).

Round-trip precision is dominated by the Bowring inverse iteration (inherited
from geodetic↔ECEF), not the ENU rotation which is exact to ULP.

### ECEF ↔ ENU distance preservation

The ENU rotation matrix is orthonormal (R⁻¹ = Rᵀ, det R = +1). The Euclidean
distance between a point and the origin is preserved under rotation. Empirically
verified: max error 3.73×10⁻⁹ m across 1,049 points.

### Mathematical invariants verified

| Invariant | Points tested | Result |
|-----------|---------------|--------|
| Origin maps to zero | 356 unique origins | All exact (0, 0, 0) |
| ECEF distance preservation | 1,049 | Max err 3.73 nm |
| Right-handedness (E × N · U > 0) | 3 origins | Confirmed |
| Pure vertical displacement | 21 cases | Max E/N < 1e-6 m |
| Curvature (horizontal → negative Up) | 8 displacements | Confirmed |
| Multi-frame geodetic recovery | 8 frames | Max err < 1e-10° |
| Forward/inverse consistency | 1,049 | Max lat 3.13e-13° |

### Earth curvature in ENU

ENU is a tangent plane — the ellipsoid surface departs from it at distance d
by approximately d²/(2R). At 0.001° displacement (~111 m): Up ≈ -0.97 mm.
At 10 km: Up ≈ -7.85 m. At 25 km (half-tile): Up ≈ -49 m. This is the
correct geometric representation, not an error.

## Coordinate Projection

The engine uses an **ellipsoidal equirectangular** projection:

- NS scale factor: `M(φ_mid) × π/180` (WGS84 meridional radius at tile midpoint)
- EW scale factor: `N(φ_mid) × cos(φ_mid) × π/180` (WGS84 prime vertical radius)
- Both computed once at the midpoint latitude of the loaded tile

This projection maps latitude and longitude linearly to world-space XZ
coordinates with correct metric proportions **at the midpoint latitude**.

### Measured Errors (pilot region: 28.2–28.7°N, 83.6–84.1°E)

Python implementations of the engine's ellipsoidal formulas were compared
against PROJ WGS84 geodesic (pyproj 3.8.0). These tests validate the
mathematical formulas, not the compiled Blood code directly. Direct
Blood-to-PROJ parity testing is planned for v0.2.0.

See `test_scientific_evidence.py` for reproducible calculations.

#### NS distance errors

| Measurement | Error |
|-------------|-------|
| Full tile (0.5°, ~55 km) | <0.01 m (below measurement resolution) |
| 0.1° segments (away from midpoint) | up to 0.33 m |

The full-tile NS distance is computed using M(φ_mid) evaluated at the
tile midpoint. Because the PROJ geodesic reference also integrates
symmetrically about the same midpoint, the residual is below the
measurement resolution of the test (~0.005 m). Away from the midpoint,
the single-latitude approximation introduces measurable error up to
0.33 m at tile edges.

#### EW distance errors

| Latitude | True EW width | Engine EW width | Error |
|----------|---------------|-----------------|-------|
| 28.20°N (south edge) | 49,090 m | 48,975 m | 115 m |
| 28.45°N (centre) | 48,975 m | 48,975 m | 0.04 m |
| 28.70°N (north edge) | 48,859 m | 48,975 m | 116 m |

EW error is **inherent to equirectangular projection**. No single EW scale
factor is correct for all latitudes. The parallel arc length at 28.2°N
(49,090 m) differs from the parallel arc length at 28.7°N (48,859 m) by
230 m. Using the midpoint value (48,975 m) produces ±116 m error at the
tile edges. This is a 0.24% error.

| EW error statistic | Value |
|--------------------|-------|
| Maximum (at tile edges) | 116 m |
| Mean | 59 m |
| RMS | 68 m |

#### Other error sources

| Source | Max error | Notes |
|--------|-----------|-------|
| f32 world coordinates | 0.0007 m | Numerical precision |
| u16 elevation quantization | ±0.060 m | Numerical precision |
| Coordinate round-trip (f64) | <10⁻¹¹ m | Numerical precision (f64 limit) |
| Diagonal distances | 0.22 m | Projection distortion |

### Improvement Over Previous Version

| Metric | Before (constant 111320) | After (ellipsoidal) |
|--------|--------------------------|---------------------|
| NS full-tile error | 247 m | <0.01 m |
| EW centre error | 37 m | 0.04 m |
| EW edge error | 151 m | 116 m |

The ellipsoidal formula reduced the NS formula error from 247 m to
below measurement resolution (<0.01 m). The EW centre accuracy also
improved. The remaining EW edge error is an inherent limitation of
equirectangular projection, not a formula error.

### What This Means for Users

- **Lat/lon positioning**: Geographic coordinates round-trip within f64 precision (<10⁻¹¹ m).
- **NS distances**: Sub-meter accuracy across the entire tile.
- **EW distances at centre**: Sub-meter accuracy.
- **EW distances at tile edges**: ±116 m (0.24%) error — features at the
  southern edge are 0.24% wider in reality than the engine renders them.
- **Shape fidelity**: The terrain shape is correct to within 0.24%. This
  is visually imperceptible.

### Known Limitations

- The equirectangular projection cannot be made more accurate for EW distances
  without per-row scaling (which breaks the linear coordinate mapping) or a
  conformal projection (UTM/TM).
- Adjacent tiles use different midpoint latitudes, so their metric sizes
  differ by ~4 m per 0.5° tile. Geographic boundaries are shared exactly.
- The projection is not conformal — angles are not preserved.
- Error grows linearly with tile size. For 1° tiles, EW error doubles.

## Elevation Accuracy

| Source | Error | Status |
|--------|-------|--------|
| SRTM nominal LE90 | ±16 m vertical | UNVALIDATED |
| Raster resolution | 108 m (512 grid over 0.5°) | Measured |
| Bilinear interpolation | 0.002 m (synthetic quadratic) | Measured |
| u16 quantization | ±0.060 m | Measured |
| Mapzen gap-fill quality | Unknown | No provenance data |

## Error Categories

This document distinguishes three categories of error:

1. **Numerical precision** — Finite-width arithmetic (f32, f64, u16) introduces
   rounding. These errors are deterministic, bounded, and negligible for this
   application (sub-millimeter). They affect both the Blood runtime and the
   Python test reference equally.

2. **Projection distortion** — The equirectangular projection maps a curved
   surface to a flat plane. The single-latitude EW scale factor is correct only
   at the midpoint; away from it, metric EW distances diverge from geodesic
   truth. This is a geometric limitation of the projection choice, not a code
   error. It affects rendered metric proportions but not geographic coordinates.

3. **Real-world accuracy** — How closely the engine's elevation values match
   physical ground truth. This depends on upstream data quality (SRTM, Mapzen
   composite), resampling artifacts, and vertical datum assumptions. This
   category is **UNVALIDATED** — no comparison against independent survey
   measurements has been performed.

## Validation Scope

Two independent validation paths exist:

1. **`test_scientific_evidence.py`** validates **Python reimplementations** of
   the Blood coordinate formulas against PROJ WGS84 geodesic (22 tests).

2. **`test_coordinate_conversions.py`** validates the **compiled Blood binary**
   (`coord_query`) directly against pyproj (EPSG:4979 ↔ EPSG:4978) across
   184 test points (180 valid + 4 invalid, 18 tests). Inverse tolerances are
   altitude-stratified (terrestrial / high-altitude / orbital) to prevent
   orbital algorithmic divergence from masking terrestrial regressions. This
   exercises the actual compiled code, not a Python reimplementation.

The existing Blood/Python HGT parity tests (16 readings) additionally confirm
that the two implementations agree on elevation queries.

## Recommendation

Do not use elevation values or metric distances from this engine for
navigation, construction, safety-critical decisions, or scientific
publications without independent verification.
