# Scientific Validation

## Current Status: UNVALIDATED

No independent accuracy assessment has been performed for any elevation data used by this engine.

## What "Unvalidated" Means

- Elevation values displayed by the engine have not been compared against independent ground-truth measurements.
- The vertical accuracy claimed by upstream data sources (e.g., ±16m for SRTM) has not been independently verified for the specific tiles used.
- The resampling pipeline (bilinear interpolation from native resolution to 512×512) has been verified for numerical correctness against a Python reference implementation using synthetic data, but not validated against real-world measurements.
- Geographic coordinate conversions have been verified for round-trip consistency but not against survey-grade reference points.

## What Has Been Verified

1. **Bilinear interpolation correctness**: Blood and Python implementations produce identical results on synthetic data (16 parity readings, all matching to 1e-6 tolerance).
2. **Void handling**: Missing values (-32768) propagate correctly through interpolation. Zero-weight void corners are correctly ignored.
3. **Source/render separation**: Changing vertical exaggeration does not affect `source_elevation_m()` return values.
4. **Coordinate round-trips**: `geo_to_world_x(world_to_lon(x)) ≈ x` within floating-point tolerance (measured: 0.0m error at all test points).
5. **Projection error quantified**: Equirectangular projection error measured against PROJ WGS84 geodesic library at 7 point pairs (see `test_scientific_evidence.py`):
   - Max distance error: 248m (NS full-tile traverse)
   - Mean absolute error: 77m
   - RMSE: 116m
   - Max relative error: 0.45%
6. **f32 precision quantified**: World coordinate f32 truncation introduces max 0.0002m positional error (measured at 11 test points).
7. **Interpolation error bounded**: Bilinear interpolation is exact for linear surfaces (<10⁻¹² m), and bounded by h²/4 × |f″| for nonlinear surfaces (~0.002m for quadratic test surface).

## Measured vs Previously Claimed Values

| Metric | Previously Claimed | Measured | Method |
|--------|-------------------|----------|--------|
| Projection error | "~3m" | **248m max** | PROJ WGS84 geodesic |
| Interpolation residual | "<0.1m" | **0.002m** (synthetic) | Quadratic test surface |
| f32 coordinate precision | "~0.05m" | **0.0002m** | f32 round-trip measurement |

The original "~3m" projection claim was incorrect by two orders of magnitude. The 248m error is the full-tile NS distance error; shorter distances have proportionally smaller errors (e.g., 10m for a 2km NS traverse).

## What Validation Would Require

To move from UNVALIDATED to VALIDATED:

1. **Reference data**: Independent elevation measurements for the region (e.g., GNSS survey points, leveling data, or higher-accuracy DEMs like TanDEM-X).
2. **Comparison methodology**: Documented point-by-point comparison with statistical analysis (RMSE, mean error, percentile errors).
3. **Spatial coverage**: Reference points distributed across the elevation range and terrain types in the region.
4. **Provenance verification**: Confirm the actual upstream data sources for the Mapzen tiles used (currently unknown per-pixel).
5. **Datum consistency**: Verify that the vertical datum of the reference data matches or can be converted to the dataset's assumed EGM96 geoid.
6. **Publication**: Results documented with methodology, data sources, and reproducible analysis.

## Known Accuracy Limitations

- Mapzen tiles are a composite product; the per-pixel accuracy depends on which upstream source contributed each sample.
- SRTM measures surface elevation (DSM), not bare earth (DTM). Vegetation and buildings add systematic positive bias.
- Resampling from ~30m to ~109m smooths fine features and may shift ridge/valley positions.
- The equirectangular projection introduces metric distortion that grows with distance from the region center. Maximum: 248m over the full 0.5° tile.
- Projection error scales linearly with region size. The current projection is unsuitable for regions larger than ~1°.
