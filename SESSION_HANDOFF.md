# Session Handoff — HIMALAYA Engine

## Current State

Branch: `feature/engine-foundation`
Latest commit: See `git log --oneline -5`
Engine version: v0.1.0-alpha
Status: Pre-alpha stabilization complete. Scientific evidence measured and documented.

## Build

```bash
export PATH="$HOME/.blood/bin:$PATH"
export BLOOD_TOOLCHAIN=0.0.23

cd himalaya-engine

# Build raylib backend (if not built)
cd raylib-blood && make fetch && make backend && cd ..

# Build everything
./scripts/build.sh

# Run tests
./scripts/test.sh

# Scientific evidence tests (requires pyproj in venv)
source /tmp/himalaya-venv/bin/activate
python3 -m unittest test_scientific_evidence -v

# Quick demo (no datasets needed)
./build/hello_terrain

# Nepal viewer (needs datasets — run scripts/download_terrain.sh first)
./build/nepal_viewer
```

## Pre-Alpha Stabilization (This Session)

### Phase 1: Open-Source Licensing
1. **Apache 2.0 LICENSE** added to repo root
2. **Blood license verified**: MIT (confirmed from toolchain LICENSE file)
3. **THIRD_PARTY_NOTICES.md** rewritten: complete dependency audit (Blood MIT, raylib zlib, GLFW zlib, miniaudio MIT/Unlicense, stb MIT/Unlicense, dr_libs MIT/Unlicense, cgltf MIT, par_shapes MIT, GLAD MIT)
4. **Dataset licensing separated** from engine code licensing
5. **ASTER GDEM attribution** documented (NASA/METI acknowledgment required)
6. **No secrets or restricted datasets** found in committed files

### Phase 2: Geometry Corrections
7. **Mesh boundary strip removed**: Vertex counts capped at heightmap boundary — no flat strip from extrapolated data
8. **Void geometry fixed**: Triangles with any void vertex omitted from mesh (holes instead of artificial zero-elevation)
9. **Ray-triangle picking**: Exact Möller–Trumbore intersection via `raylib.get_ray_collision_triangle()` replaces ray-march approximation
10. **Void vertex height**: Set to 0.0 (below terrain base) as a visual cue

### Phase 3: Scientific Evidence
11. **Projection error measured**: 248m max (was incorrectly claimed as "~3m")
12. **f32 precision measured**: 0.0002m max (was incorrectly claimed as "~0.05m")
13. **Interpolation error bounded**: 0.002m on quadratic surface, exact on linear
14. **Complete error budget**: 6 error sources distinguished and quantified
15. **12 scientific evidence tests** with pyproj validation
16. **ACCURACY.md** rewritten with measured values
17. **SCIENTIFIC_VALIDATION.md** updated with measured-vs-claimed table

### Phase 4: Release Preparation
18. **README.md**: License section updated, projection error documented, experimental status emphasized
19. **CHANGELOG.md**: Pre-alpha stabilization entries added
20. **ARCHITECTURE.md**: Updated with measured precision values and corrected chunk system docs

## Test Results (Local)

| Test | Result |
|------|--------|
| Blood type check | PASS |
| Python reference tests | 9/9 PASS |
| Process terrain regression | 12/12 PASS |
| Validation tests | 41/41 PASS |
| Scientific evidence tests | 12/12 PASS |
| Blood HGT parity | 16/16 PASS |
| nepal_viewer build | PASS |
| hgt_query build | PASS |
| hello_terrain build | PASS |

## Key Corrections

| Metric | Previously Claimed | Measured | Method |
|--------|-------------------|----------|--------|
| Projection error | ~3m | **248m max** | PROJ WGS84 geodesic |
| f32 precision | ~0.05m | **0.0002m** | f32 round-trip |
| Interpolation residual | <0.1m | **0.002m** (synthetic) | Quadratic test surface |

## Remaining Before Merge

- [ ] GitHub Actions billing resolved and CI runs verified
- [ ] PR review

## Outstanding Issues (Not Addressed)

- Renderer smoke test in CI (Xvfb + Mesa) not implemented
- No Windows/macOS build support or CI
- Projection error (248m) is acceptable for visualization but not for surveying; a proper map projection (UTM) would reduce this to <1m

## Do Not

- Merge into main until CI passes
- Resume private game development (game is frozen at v0.6.1)
- Use cloud services
- Copy private game assets
- Force-push
