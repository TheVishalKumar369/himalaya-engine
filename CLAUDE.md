# CLAUDE.md — HIMALAYA Engine

## Project Overview

HIMALAYA Engine is an open-source 3D geospatial engine built in Blood, starting with the geography of Nepal. It is extracted from a private game project ("Himalaya: Echoes of Nepal") but is fully independent.

## Build & Run

```bash
export PATH="$HOME/.blood/bin:$PATH"
export BLOOD_TOOLCHAIN=0.0.23

# Build raylib backend (once)
cd raylib-blood && make backend && cd ..

# Type check
blood check

# Build nepal_viewer
blood build nepal_viewer.main -o build/nepal_viewer

# Run
blood run nepal_viewer.main

# Tests
python3 -m unittest test_reference -v
```

## Workspace Structure

```
himalaya-engine/
    workspace.blood         # Top-level workspace (toolchain: 0.0.23)
    raylib-blood/           # raylib Blood port (dependency)
    engine/                 # Engine library package
        package.blood       # Library "himalaya_engine"
        core.blood          # Window lifecycle, config
        math.blood          # Noise, interpolation
        camera.blood        # FPS fly camera
        geospatial.blood    # WGS84 coordinates, bounds, dataset info
        terrain.blood       # Source/render terrain, heightmap, chunks
        rendering.blood     # Shader management, sky, render modes
    shaders/terrain/        # GLSL 330 shaders
    examples/nepal_viewer/  # Interactive viewer application
    tools/geospatial/       # Python processing scripts
    datasets/               # Terrain data and manifests
```

## Key Design Decisions

1. **Source/render separation**: `SourceTerrain` holds original elevations; `RenderTerrain` holds GPU meshes. Never mix them.
2. **No private game assets**: This repo must never contain game-specific placements, story content, or private assets.
3. **Offline-first**: No cloud dependencies. All terrain data processed locally.
4. **Scientific honesty**: Never claim accuracy without measured validation results.

## Blood Conventions

- `namespace himalaya_engine` for engine modules
- `namespace nepal_viewer` for the viewer example
- `move` for ownership transfer, `view` for borrows
- `needs { raylib.Backend }` on GPU functions
- No trailing semicolons

## Development Rules

- Do not copy private game assets into this repository
- Do not publish accuracy claims without validation data
- Do not add cloud service dependencies
- Keep the engine independent of the private game
- All terrain data must have documented provenance and license
