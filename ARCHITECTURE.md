# Architecture — HIMALAYA Engine v0.1.0-alpha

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
            ├── terrain.blood     (raylib, geospatial)
            └── rendering.blood   (raylib, math)
```

## Data Flow

```
SRTM .hgt files
    → Python process_terrain.py
    → u16 heightmap (.raw)
    → load_source_terrain() → SourceTerrain (elevations in meters)
    → load_render_terrain() → RenderTerrain (GPU chunk meshes)
    → draw_render_terrain() → OpenGL rendering
```

## Source/Render Separation

The core architectural invariant: **rendering modifications never alter scientific data**.

- `SourceTerrain.heightmap` stores elevations in meters (f32)
- `source_elevation_m(source, wx, wz)` always returns the original elevation
- `RenderTerrain` stores GPU meshes built from source data at 1.0x scale
- Vertical exaggeration is applied in the vertex shader (`pos.y *= vertExag`)
- `world_y_to_elev()` reverses the render transform to recover source elevation

## Terrain Chunk System

The heightmap is divided into a grid of chunks (default 4x4 = 16 chunks):

- Each chunk: 129x129 vertices = 32,768 triangles
- Total: 524,288 triangles
- Index format: u16 (max 65,535 vertices per chunk)
- All chunks share the same shader

## Coordinate Systems

| System | Usage |
|---|---|
| Geographic (lat/lon, WGS 84) | Source data, user display, queries |
| World (x, y, z in engine units) | Rendering, camera, physics |
| Heightmap pixel (row, col) | Internal terrain sampling |

Conversion functions: `geo_to_world_x/z`, `world_to_lat/lon`, `elev_to_world_y`, `world_y_to_elev`.

## Shader Architecture

One terrain shader pair (vertex + fragment):

- **Vertex**: applies vertical exaggeration, corrects normals for non-uniform scaling
- **Fragment**: elevation-based materials, snow system, lighting, atmospheric fog, tonemapping, 10 debug modes

No texture dependencies in the alpha — all materials are procedural from math.

## Performance Budget (Intel HD 630)

- 524K triangles at 1600x900: ~60 FPS (vertex-bound)
- 2 valueNoise + procedural materials: ~31 FPS (fragment-bound)
- Maximum per-fragment: 2 noise + 18 texture reads for 30+ FPS
