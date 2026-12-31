# Scientific Validation

## Current Status: UNVALIDATED

No independent accuracy assessment has been performed for any elevation data used by this engine.

## What "Unvalidated" Means

- Elevation values displayed by the engine have not been compared against independent ground-truth measurements.
- The vertical accuracy claimed by upstream data sources (e.g., ±16m for SRTM) has not been independently verified for the specific tiles used.
- The resampling pipeline (bilinear interpolation from native resolution to 512x512) has been verified for numerical correctness against a Python reference implementation using synthetic data, but not validated against real-world measurements.
- Geographic coordinate conversions have been verified for round-trip consistency but not against survey-grade reference points.

## What Has Been Verified

1. **Bilinear interpolation correctness**: Blood and Python implementations produce identical results on synthetic data (16 parity readings, all matching to 1e-6 tolerance).
2. **Void handling**: Missing values (-32768) propagate correctly through interpolation. Zero-weight corners are correctly ignored.
3. **Source/render separation**: Changing vertical exaggeration does not affect `source_elevation_m()` return values.
4. **Coordinate round-trips**: `geo_to_world_x(world_to_lon(x)) ≈ x` within floating-point tolerance.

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
- The equirectangular projection introduces metric distortion that grows with distance from the region center.
