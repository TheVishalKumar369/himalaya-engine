# Accuracy Statement — HIMALAYA Engine v0.1.0-alpha

## Current Status: UNVALIDATED

No independent field validation has been performed. All elevation values
displayed by the engine are derived from Mapzen Terrain Tiles and have not
been compared against ground-truth survey points.

## Coordinate Projection

The engine uses an **ellipsoidal equirectangular** projection:

- NS scale factor: `M(φ_mid) × π/180` (WGS84 meridional radius at tile midpoint)
- EW scale factor: `N(φ_mid) × cos(φ_mid) × π/180` (WGS84 prime vertical radius)
- Both computed once at the midpoint latitude of the loaded tile

This projection maps latitude and longitude linearly to world-space XZ
coordinates with correct metric proportions **at the midpoint latitude**.

### Measured Errors (pilot region: 28.2–28.7°N, 83.6–84.1°E)

Validated against PROJ WGS84 geodesic (pyproj 3.8.0).
See `test_scientific_evidence.py` for reproducible calculations.

#### NS distance errors

| Measurement | Error |
|-------------|-------|
| Full tile (0.5°, ~55 km) | 0.00 m |
| 0.1° segments (away from midpoint) | up to 0.33 m |

NS accuracy is excellent because the meridional radius M varies slowly
with latitude. The midpoint value is representative of the entire tile.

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
| f32 world coordinates | 0.0007 m | Negligible |
| u16 elevation quantization | ±0.060 m | Negligible |
| Coordinate round-trip (f64) | 0.0 m | Exact |
| Diagonal distances | 0.22 m | NS and EW errors partially cancel |

### Improvement Over Previous Version

| Metric | Before (constant 111320) | After (ellipsoidal) |
|--------|--------------------------|---------------------|
| NS full-tile error | 247 m | 0.00 m |
| EW centre error | 37 m | 0.04 m |
| EW edge error | 151 m | 116 m |

The ellipsoidal formula eliminated the NS error entirely and improved
the EW centre accuracy. The remaining EW edge error is an inherent
limitation of equirectangular projection, not a formula error.

### What This Means for Users

- **Lat/lon positioning**: Exact. Geographic coordinates round-trip perfectly.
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

## Recommendation

Do not use elevation values or metric distances from this engine for
navigation, construction, safety-critical decisions, or scientific
publications without independent verification.
