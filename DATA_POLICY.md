# Data Policy

## Principles

1. **Source data integrity**: Original elevation data is never modified by rendering parameters.
2. **Provenance tracking**: Every dataset includes metadata documenting its origin, processing history, and known limitations.
3. **Void transparency**: Missing or invalid elevation values are explicitly represented, never silently replaced with zero or artificial fill.
4. **Separation of concerns**: Scientific elevation queries operate on source data. Rendered terrain is a separate visual representation.

## Dataset Metadata

Each processed dataset includes a JSON metadata file with:

- Geographic bounds, grid dimensions, elevation range
- Encoding format and byte order
- Source provenance (distributor, upstream datasets, product version)
- Download date and checksums (when recorded)
- Processing history
- Void/nodata count and policy
- Validation status (always starts as UNVALIDATED)

## Validation Status

Datasets carry one of:

- **UNVALIDATED**: No independent accuracy assessment has been performed.
- **VALIDATED**: Accuracy has been assessed against independent reference data with documented methodology and results.

The engine does not claim validated accuracy for any dataset unless a documented validation has been completed and published.

## Void Handling

- HGT source tiles: -32768 (signed 16-bit) indicates void/nodata.
- Processed u16 heightmaps: A separate `.mask` file marks each pixel as valid (1) or void (0).
- Bilinear interpolation: If any corner sample with positive weight is void, the entire query result is void.
- Zero-weight corners: Void values at corners with zero interpolation weight are ignored (the sample doesn't contribute).

## Exaggeration Policy

- **Source queries** (`source_elevation_m()`, `hgt_query()`): Always return the original measured value. Exaggeration is never applied.
- **Render queries** (`world_y_to_elev()`): Convert from exaggerated display coordinates back to source elevation. The conversion accounts for the current exaggeration factor.
- **Default exaggeration**: Scientific presentation defaults to 1.0x. Visual presets may use other values (e.g., 1.5x).

## Grid Registration

- **HGT tiles**: Pixel-is-point (edge-registered). The first and last samples sit exactly on the degree boundary.
- **Processed heightmaps**: Pixel-is-area. Sample centers sit at half-pixel offsets from the grid edge.
- Both conventions are documented in the dataset metadata (`grid_registration` field).

## Geographic Projection

The engine uses a simple equirectangular projection with latitude-dependent EW scaling:

- NS distance: `degrees * 111320 m/deg`
- EW distance: `degrees * 111320 * cos(mid_latitude) m/deg`

This is adequate for the pilot region (~0.5 degree extent) but introduces increasing error for larger regions or higher latitudes. The projection is not conformal and does not preserve angles.
