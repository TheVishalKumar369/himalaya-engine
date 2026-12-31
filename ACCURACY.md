# Accuracy Statement — HIMALAYA Engine v0.1.0-alpha

## Current Status: UNVALIDATED

No independent field validation has been performed. All elevation values displayed by the engine are derived from Mapzen Terrain Tiles (a composite product that includes NASA SRTM among other sources) and have not been compared against ground-truth survey points.

## What the Engine Reports

- **Source elevation**: The bilinear-interpolated value from the processed SRTM heightmap grid. This is a derived value, not a direct measurement.
- **Render elevation**: The source elevation multiplied by the display exaggeration factor. This is explicitly labelled and never presented as a measurement.

## Known Accuracy Limitations

### Source Data (Mapzen Terrain Tiles)
- These tiles are a composite product, NOT raw NASA SRTM v3
- Upstream sources include NASA SRTM, ASTER GDEM, NED, ETOPO1; per-pixel provenance unknown
- SRTM regions: nominal ±16m (90% LE), but accuracy of composite gap-fill is unknown
- Surface model (DSM), not terrain model (DTM) — includes vegetation and structures
- Radar shadowing and layover affect steep SRTM regions
- Mapzen applied gap-filling; fill quality is undocumented
- Acquisition epoch varies by source (SRTM: Feb 2000, others: various)

### Processing
- Resampling from 3601x3601 to 512x512 reduces ground resolution from ~30m to ~109m
- Bilinear interpolation smooths sharp features
- u16 encoding introduces ±0.06m quantization at the current elevation range

### Display
- Geographic coordinates use a cos(lat) equirectangular projection with separate NS/EW scaling
- Latitude/longitude display uses fixed-point formatting to 5 decimal places (~1.1m nominal)
- The HUD reports "Source elev" and "Render elev" separately

## What Would Be Needed for Validation

1. Independent surveyed reference points with compatible datum (EGM96)
2. Cross-check against GDAL or GeographicLib with matching pixel registration
3. Statistical comparison: signed bias, MAE, RMSE by slope and land cover
4. Clear documentation of comparison methodology

## Recommendation

Do not use elevation values from this engine for navigation, construction, safety-critical decisions, or scientific publications without independent verification.
