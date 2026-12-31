# Accuracy Statement — HIMALAYA Engine v0.1.0-alpha

## Current Status: UNVALIDATED

No independent field validation has been performed. All elevation values displayed by the engine are derived from Mapzen Terrain Tiles (a composite product that includes NASA SRTM among other sources) and have not been compared against ground-truth survey points.

## What the Engine Reports

- **Source elevation**: The bilinear-interpolated value from the processed heightmap grid. This is a derived value, not a direct measurement.
- **Render elevation**: The source elevation multiplied by the display exaggeration factor. This is explicitly labelled and never presented as a measurement.

## Measured Error Budget

The following errors were measured against the PROJ geodesic library
(pyproj 3.8.0, WGS84 ellipsoid) for the 0.5° Annapurna pilot region
(28.0–28.5°N, 83.5–84.0°E). See `test_scientific_evidence.py` for
reproducible calculations.

### 1. Floating-point precision

| Metric | Value |
|--------|-------|
| f64 geographic coordinate ULP | ~2.5×10⁻¹¹ m |
| f32 world coordinate max error | 0.0002 m |
| f32 world coordinate mean error | 0.0001 m |

f32 world coordinates introduce sub-millimeter positional error.
This is negligible compared to all other error sources.

### 2. Projection distortion (equirectangular vs WGS84 geodesic)

| Metric | Value |
|--------|-------|
| Max distance error (NS full-tile) | 248 m |
| Max distance error (EW full-tile) | 151 m (at tile boundary) |
| Mean absolute error | 77 m |
| RMSE | 116 m |
| Max relative error | 0.45% |

The equirectangular projection uses a fixed cos(lat) correction at
the region midpoint (28.25°N). Error grows with distance from the
midpoint latitude. The 248m NS error arises because a degree of
latitude is not exactly 111320m — it varies from ~110574m at the
equator to ~111694m at the poles due to Earth's ellipsoidal shape.

**This is the dominant engine-introduced error.** For the 0.5° pilot
region, it is acceptable for visualization but not for surveying.

### 3. Bilinear interpolation (within-cell residual)

| Metric | Value |
|--------|-------|
| Linear surface | exact (< 10⁻¹² m) |
| Quadratic surface max | 0.002 m |
| Terrain (curvature 0.01/m typical) | ~30 m (theoretical bound) |

Bilinear interpolation is exact for linear surfaces and introduces
error proportional to `h²/4 × |f″|` where h is grid spacing (~109m).
On real terrain, the actual error depends on local curvature and is
bounded by raster resolution, not the interpolation method.

### 4. Raster resolution

| Metric | Value |
|--------|-------|
| Source resolution (HGT) | ~30 m |
| Processed grid spacing | ~109 m (512 pixels over 0.5°) |

Resampling from 3601×3601 to 512×512 smooths features smaller than
~109m. Ridge positions may shift by up to half a grid cell (~54m).

### 5. Source dataset uncertainty

| Metric | Value |
|--------|-------|
| SRTM nominal LE90 | ±16 m |
| Actual accuracy | UNVALIDATED for this tile |

This is the **dominant total error source**. The engine cannot
improve on the accuracy of its input data.

### 6. u16 quantization

| Metric | Value |
|--------|-------|
| Quantization step (7300m range) | 0.111 m |
| Max quantization error | ±0.056 m |

Negligible compared to other error sources.

## Error Summary

| Source | Max Error | Category |
|--------|-----------|----------|
| f32 precision | 0.0002 m | Negligible |
| u16 quantization | 0.056 m | Negligible |
| Projection distortion | 248 m | Significant |
| Interpolation residual | ~30 m | Resolution-limited |
| Raster resolution | 109 m | Resolution-limited |
| Source data (SRTM LE90) | ±16 m (vertical) | Dominant |

## What Would Be Needed for Validation

1. Independent surveyed reference points with compatible datum (EGM96)
2. Cross-check against GDAL/GeographicLib with matching pixel registration
3. Statistical comparison: signed bias, MAE, RMSE by slope and land cover
4. Clear documentation of comparison methodology

## Recommendation

Do not use elevation values from this engine for navigation, construction,
safety-critical decisions, or scientific publications without independent
verification.
