# Architecture — HIMALAYA Engine

## Overview

HIMALAYA Engine is a modular 3D geospatial engine. The engine library (`engine/`) provides reusable systems. Applications like the Nepal viewer (`examples/nepal_viewer/`) build on the engine.

## Module Dependency Graph

```
nepal_viewer
    └── himalaya_engine
            ├── core.blood        (raylib)
            ├── math.blood        (std)
            ├── camera.blood      (raylib)
            ├── geospatial.blood  (std)
            ├── terrain.blood     (raylib, geospatial, metadata)
            ├── rendering.blood   (raylib, math)
            ├── hgt.blood         (std.sys.Fs — no raylib)
            └── metadata.blood    (raylib, std.json, geospatial)

hello_terrain (synthetic offline demo)
    └── himalaya_engine
            ├── core, camera, terrain, rendering, math, geospatial

hgt_query (headless)
    └── himalaya_engine
            └── hgt.blood         (std.sys.Fs only)
```

## Data Flow

```
Mapzen .hgt tiles (composite, includes SRTM among others)
    → Python process_terrain.py (bilinear resample, void mask)
    → u16 heightmap (.raw) + validity mask (.mask) + metadata (.json)
    → load_dataset_metadata() → DatasetMetadata (validated JSON)
    → load_source_terrain_validated() → SourceTerrain (elevations in meters)
    → load_render_terrain() → RenderTerrain (GPU chunk meshes)
    → draw_render_terrain() → OpenGL rendering

Native HGT path (no Python required):
    .hgt tile → load_hgt_tile() → HgtTile → hgt_query() → ElevationResult
```

## Source/Render Separation

The core architectural invariant: **rendering modifications never alter scientific data**.

- `SourceTerrain.heightmap` stores elevations in meters (f32)
- `source_elevation_m(source, wx, wz)` always returns the original elevation
- `RenderTerrain` stores GPU meshes built from source data at 1.0x scale
- Vertical exaggeration is applied in the vertex shader (`pos.y *= vertExag`)
- `world_y_to_elev()` reverses the render transform to recover source elevation
- `hgt_query()` operates on raw HGT data, independent of any rendering pipeline

## Metric Scaling

The engine maps geographic bounds to world coordinates with correct metric proportions:

- NS distance: `height_deg * 111320 m/deg`
- EW distance: `width_deg * 111320 * cos(mid_lat) m/deg`
- The larger dimension maps to `base_world_size` (default 800 units)
- The smaller dimension is proportionally shorter
- `m_per_unit` is constant across both axes (from the larger dimension)

This equirectangular approximation is adequate for the pilot region (~0.5°) but not for large-scale mapping.

## Terrain Chunk System

The heightmap is divided into a grid of chunks (default 4x4 = 16 chunks):

- Each chunk: 129x129 vertices = 32,768 triangles
- Total: 524,288 triangles
- Index format: u16 (max 65,535 vertices per chunk)
- All chunks share the same shader
- Chunk meshes use `stride = chunk_pix + 1` to include the boundary vertex

## Coordinate Systems

| System | Usage |
|---|---|
| Geographic (lat/lon, WGS 84) | Source data, user display, queries |
| World (x, y, z in engine units) | Rendering, camera, picking |
| Heightmap pixel (row, col) | Internal terrain sampling |

Conversion functions: `geo_to_world_x/z`, `world_to_lat/lon`, `elev_to_world_y`, `world_y_to_elev`.

## Grid Registration

- **HGT tiles**: Pixel-is-point. Edge-registered. First/last samples sit on degree boundaries.
- **Processed heightmaps**: Pixel-is-area. Sample centers at half-pixel offsets from grid edges.
- **Half-cell correction**: Mesh vertices are placed at pixel centers, not grid boundaries. Query functions apply the same `-0.5` pixel offset. For a 512-pixel grid, the correction shifts vertex positions by ~54m.
- **Edge behavior**: The mesh has `hmap_size + 1` unique vertices per edge but only `hmap_size` pixel values. The outermost vertices clamp to the nearest pixel, creating a narrow flat strip (~1 pixel wide) at terrain edges.

## Void Handling

- HGT source: -32768 is void/nodata
- Bilinear interpolation: positive-weight void propagates (query returns void)
- Zero-weight corners: void values ignored
- Processed heightmap: separate `.mask` file tracks per-pixel validity
- `source_elevation_m()` returns bilinear-interpolated elevation (no validity check)
- `source_elevation_bilinear()` returns `SourceElevation` with explicit validity flag
- Mesh generation uses raw heightmap values (void pixels render as 0.0m elevation pits)
- Terrain picking reports validity at the intersection point

## Precision Analysis

- Geographic coordinates: f64 throughout (sub-millimeter precision)
- World coordinates: f32 (~0.05m precision at world_size=800)
- Equirectangular projection error: ~3m over the 0.5° pilot region
- cos(lat) correction computed at the region midpoint latitude
- The f32 world coordinate quantization is well below the projection approximation error

## Shader Architecture

One terrain shader pair (vertex + fragment):

- **Vertex**: applies vertical exaggeration, corrects normals for non-uniform scaling
- **Fragment**: elevation-based materials, snow system, lighting, atmospheric fog, tonemapping, 10 debug modes

No texture dependencies in the alpha — all materials are procedural from math.

## Performance Budget (Intel HD 630)

- 524K triangles at 1600x900: ~60 FPS (vertex-bound)
- 2 valueNoise + procedural materials: ~31 FPS (fragment-bound)
- Maximum per-fragment: 2 noise + 18 texture reads for 30+ FPS
