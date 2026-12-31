# Accuracy Statement — HIMALAYA Engine v0.1.0-alpha

## Current Status: UNVALIDATED

No independent field validation has been performed. All elevation values
displayed by the engine are derived from Mapzen Terrain Tiles and have not
been compared against ground-truth survey points.

## Geodetic ↔ ECEF Conversion Accuracy

Compiled Blood coordinate conversions validated against pyproj (PROJ library)
using EPSG:4979 (geodetic 3D) and EPSG:4978 (ECEF). 176 test points.
See `test_coordinate_conversions.py`.

### Forward (geodetic → ECEF)

| Metric | Max | Mean | RMS |
|--------|-----|------|-----|
| 3D position error | 0.000000 m | 0.000000 m | 0.000000 m |

The forward conversion produces **exact agreement** with PROJ at f64 precision.
Both implementations use the same closed-form formula.

### Inverse (ECEF → geodetic) vs PROJ

| Metric | Max | Mean | RMS |
|--------|-----|------|-----|
| Latitude | 4.37×10⁻¹⁰° (0.049 mm) | 3.65×10⁻¹²° | 3.33×10⁻¹¹° |
| Longitude | 2.84×10⁻¹⁴° (~0 mm) | 2.15×10⁻¹⁶° | 2.28×10⁻¹⁵° |
| Height | 0.026 mm | 0.000 mm | 0.002 mm |

Blood uses Bowring's iterative method; PROJ uses a different algorithm.
The 0.049mm maximum latitude difference occurs at GEO orbit altitude
(35,786 km), where the two algorithms diverge most. At Earth-surface
altitudes, the difference is well below 0.001mm.

### Round-trip (geodetic → ECEF → geodetic)

| Metric | Max | Mean | RMS |
|--------|-----|------|-----|
| Latitude | 2.49×10⁻¹⁴° (2.8 nm) | 6.90×10⁻¹⁵° | 9.86×10⁻¹⁵° |
| Longitude | 2.84×10⁻¹⁴° (3.2 nm) | 4.31×10⁻¹⁶° | 2.82×10⁻¹⁵° |
| Height | 0.000 mm | 0.000 mm | 0.000 mm |

### Important distinction: conversion precision vs real-world accuracy

These numbers measure **numerical conversion precision** — how accurately
the Blood code reproduces the mathematical transformation between coordinate
systems. They say nothing about how accurately the engine's coordinates match
physical reality. Real-world accuracy depends on upstream data quality
(±16m SRTM), vertical datum assumptions, and measurement equipment.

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

`test_scientific_evidence.py` validates **Python reimplementations** of the
Blood coordinate formulas against PROJ WGS84 geodesic. The Python and Blood
formulas use identical mathematical expressions and constants. However, the
compiled Blood code has not yet been directly compared against PROJ. The
existing Blood/Python HGT parity tests (16 readings) confirm that the two
implementations agree on elevation queries, but direct coordinate-formula
parity testing is planned for v0.2.0.

## Recommendation

Do not use elevation values or metric distances from this engine for
navigation, construction, safety-critical decisions, or scientific
publications without independent verification.
