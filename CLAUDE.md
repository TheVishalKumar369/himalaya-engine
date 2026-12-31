# CLAUDE.md — HIMALAYA Engine

## Project Overview

HIMALAYA Engine is an open-source 3D geospatial engine built in Blood, starting with the geography of Nepal. It is extracted from a private game project ("Himalaya: Echoes of Nepal") but is fully independent.

## Build & Run

```bash
export PATH="$HOME/.blood/bin:$PATH"
export BLOOD_TOOLCHAIN=0.0.23

# Build raylib backend (once)
cd raylib-blood && make fetch && make backend && cd ..

# Type check
blood check

# Build all examples
blood build nepal_viewer.main -o build/nepal_viewer
blood build hgt_query.main -o build/hgt_query
blood build hello_terrain.main -o build/hello_terrain
blood build terrain_info.main -o build/terrain_info
blood build coord_query.main -o build/coord_query

# Run synthetic demo (no datasets needed)
./build/hello_terrain

# Headless terrain inspection (no window needed)
./build/terrain_info datasets/nepal/annapurna_512_u16.json
./build/terrain_info datasets/nepal/annapurna_512_u16.json --query 28.45 83.85

# Run Nepal viewer (needs datasets — ./scripts/download_terrain.sh)
./build/nepal_viewer

# Tests
python3 -m unittest test_reference -v
python3 -m unittest test_process_terrain -v
./scripts/test.sh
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
        coordinates.blood   # GeodeticCoord, ECEFCoord, WGS84 conversions
        geospatial.blood    # WGS84 coordinates, bounds, formatting, dataset info
        terrain.blood       # Source/render terrain, heightmap, chunks, picking
        rendering.blood     # Shader management, sky, render modes
        hgt.blood           # Native HGT reader, ElevationService
        metadata.blood      # JSON metadata loader with validation
    shaders/terrain/        # GLSL 330 shaders
    examples/
        nepal_viewer/       # Interactive viewer (requires datasets)
        hgt_query/          # Headless elevation query tool
        hello_terrain/      # Synthetic offline demo (no datasets)
        terrain_info/       # Headless terrain inspector (no window)
        coord_query/        # Headless coordinate conversion tool
    tools/geospatial/       # Python processing scripts
    datasets/               # Terrain data and manifests
```

## Key Design Decisions

1. **Source/render separation**: `SourceTerrain` holds original elevations; `RenderTerrain` holds GPU meshes. Never mix them.
2. **No private game assets**: This repo must never contain game-specific placements, story content, or private assets.
3. **Offline-first**: No cloud dependencies. All terrain data processed locally.
4. **Scientific honesty**: Never claim accuracy without measured validation results.
5. **Validity tracking**: `.mask` file distinguishes void pixels from valid zero-elevation. Never silently substitute data.

## Blood Conventions

- `namespace himalaya_engine` for engine modules
- `namespace nepal_viewer` / `hello_terrain` / `hgt_query` / `terrain_info` for examples
- `move` for ownership transfer, `view` for borrows
- `needs { raylib.Backend }` on GPU functions
- `needs { std.sys.Fs }` for filesystem access (hgt.blood, metadata.blood, terrain load functions)
- `fails { ErrorType }` for functions that can fail — callers must handle
- No trailing semicolons

## Development Rules

- Do not copy private game assets into this repository
- Do not publish accuracy claims without validation data
- Do not add cloud service dependencies
- Keep the engine independent of the private game
- All terrain data must have documented provenance and license
- Invalid inputs must be rejected (fail), not logged and continued
