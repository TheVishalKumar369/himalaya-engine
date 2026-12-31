# Scientific Validation

## Current Status: UNVALIDATED

No independent field validation has been performed for any elevation data used by this engine.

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
5. **Ellipsoidal scale factors**: Python reimplementations of the Blood formulas compared against PROJ WGS84 geodesic (see `test_scientific_evidence.py`). The Python and Blood code use identical mathematical expressions and constants.
   - WGS84 meridional radius M(φ) matches PROJ to <0.5m over 0.1° segments
   - m_per_deg_lon matches PROJ to <0.5m over full parallel arcs
   - See detailed error table below
6. **f32 precision quantified**: World coordinate f32 truncation introduces max 0.0007m positional error (measured at test points).
7. **Interpolation error bounded**: Bilinear interpolation residual is <10⁻¹² m for linear surfaces (numerical noise only), and bounded by h²/4 × |f″| for nonlinear surfaces (~0.002m for quadratic test surface).
8. **Geodetic ↔ ECEF conversions (compiled Blood)**: The actual compiled Blood binary (`coord_query`) was compared against pyproj EPSG:4979↔4978. 184 deterministic test points (180 valid, 4 invalid) across Nepal grid, landmarks, global edge cases, and orbital altitudes. Forward conversion: max 5.12×10⁻⁹ m (f64 rounding). Inverse errors stratified by altitude — terrestrial (177 pts): max 4.18×10⁻¹² deg lat (0.47 μm), max 2.69×10⁻⁷ m height; orbital (2 pts): max 1.11×10⁻⁸ deg lat (1.24 mm) at ISS orbit (408 km), max 1.31×10⁻³ m height (Bowring vs PROJ algorithm difference). Round-trip: max 1.07×10⁻¹³ deg lat, max 1.30×10⁻⁸ m height. See `test_coordinate_conversions.py`.

## Measured Errors After Ellipsoidal Fix

Pilot region: 28.2–28.7°N, 83.6–84.1°E (bounds loaded from dataset metadata).
Reference: PROJ WGS84 geodesic (pyproj 3.8.0).
All measurements use Python reimplementations of the Blood formulas compared
against PROJ. Reproducible via `test_scientific_evidence.py`.

### NS distance accuracy

| Measurement | Error | Notes |
|-------------|-------|-------|
| Full tile (0.5°, ~55 km) | <0.01 m | M(φ_mid) evaluated at midpoint; residual below measurement resolution |
| 0.1° segments (away from midpoint) | up to 0.33 m | M varies slowly across tile |

### EW distance accuracy

| Latitude | True width | Engine width | Error |
|----------|------------|--------------|-------|
| 28.20°N (south edge) | 49,090 m | 48,975 m | 115 m |
| 28.45°N (centre) | 48,975 m | 48,975 m | 0.04 m |
| 28.70°N (north edge) | 48,859 m | 48,975 m | 116 m |

The ±116m EW edge error is **inherent to equirectangular projection**.
The engine uses a single EW scale factor (computed at the midpoint latitude).
Parallel arc length varies with latitude — there is no single scale factor
that is correct at all latitudes simultaneously.

### Improvement over previous version

| Metric | Before (constant 111320) | After (ellipsoidal) |
|--------|--------------------------|---------------------|
| NS full-tile error | 247 m | <0.01 m |
| EW centre error | 37 m | 0.04 m |
| EW edge error | 151 m | 116 m |

The previous 247m NS error was a formula error (using spherical
approximation instead of ellipsoidal). The ellipsoidal formula reduces
the NS full-tile residual to below measurement resolution (<0.01 m).

The EW edge error decreased from 151m to 116m — a modest improvement. The
remaining 116m is a projection limitation, not a formula error.

### Complete error budget

| Source | Max error | Category |
|--------|-----------|----------|
| Source data (SRTM LE90) | ±16 m vertical | Dominant, uncontrollable |
| Raster resolution (512 grid) | 109 m horizontal | Resolution-limited |
| Bilinear interpolation | ~30 m (terrain-dependent) | Resolution-limited |
| **EW projection distortion** | **116 m at edges** | **Projection limitation** |
| NS midpoint approximation | 0.33 m | Negligible |
| u16 quantization | ±0.060 m | Negligible |
| f32 world coordinates | 0.0007 m | Negligible |
| f64 geographic coordinates | ~10⁻¹¹ m | Negligible |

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
- The equirectangular projection introduces ±116m EW metric distortion at tile edges (0.24% relative error). This is inherent to the projection type and cannot be fixed without per-row scaling or a conformal projection.
- NS metric distortion is sub-meter across a 0.5° tile but would increase for larger tiles.
- Error scales with tile size. For 1° tiles, EW edge error approximately doubles.
