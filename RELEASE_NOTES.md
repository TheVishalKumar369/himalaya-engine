# Release Notes — HIMALAYA Engine v0.1.0-alpha

**Date:** 2026-12-31
**Branch:** `feature/engine-foundation`
**Status:** Alpha preview — not production-ready

## Summary

First public alpha of HIMALAYA Engine, an open-source 3D geospatial engine built in Blood. This release establishes the engine foundation: real-world terrain rendering, geographic coordinate handling, elevation queries, and a comprehensive test suite. Python reimplementations of the engine's coordinate formulas have been compared against PROJ WGS84 geodesic; direct compiled Blood coordinate parity testing is planned for v0.2.0.

The engine currently covers a pilot region in the Annapurna range of Nepal (28.2–28.7°N, 83.6–84.1°E).

## What's Included

### Engine Library (`engine/`)

A reusable Blood library (`namespace himalaya_engine`) with 8 modules:

- **core.blood** — Window lifecycle, configuration, timing
- **math.blood** — Noise functions, interpolation, utility math
- **camera.blood** — FPS fly camera with keyboard/mouse controls
- **geospatial.blood** — WGS84 ellipsoidal scaling, coordinate conversion, geographic bounds, dataset metadata types
- **terrain.blood** — Source/render terrain separation, heightmap loading, chunk mesh generation, ray-triangle picking
- **rendering.blood** — Shader management, sky rendering, 10 render/debug modes, procedural materials
- **hgt.blood** — Native HGT tile reader with bilinear interpolation, void handling, multi-tile elevation service (no GPU dependency)
- **metadata.blood** — Dataset metadata loader with JSON validation

### Example Applications

| Example | Description |
|---|---|
| `nepal_viewer` | Interactive terrain viewer with full HUD, elevation queries, scientific data panel |
| `hello_terrain` | Synthetic procedural terrain demo (no datasets needed) |
| `hgt_query` | Headless elevation query tool for Blood/Python parity testing |

### Terrain Processing Pipeline

Python scripts (`tools/geospatial/`) for downloading, resampling, and validating terrain data from Mapzen Terrain Tiles.

### Test Suite

| Suite | Tests | What It Covers |
|---|---|---|
| `test_reference.py` | 9 | HGT reader correctness, void handling, coordinate formatting |
| `test_process_terrain.py` | 12 | Processing pipeline regression, bilinear interpolation, void propagation |
| `test_validation.py` | 41 | Multi-tile boundaries, negative elevations, valid zero, NoData propagation, grid registration, exaggeration invariance, malformed datasets |
| `test_scientific_evidence.py` | 22 | Ellipsoidal formulas vs PROJ geodesic, error budget, NS/EW distance accuracy |
| Blood HGT parity | 16 | Blood and Python HGT readers produce identical results on synthetic data |
| **Total** | **100** | |

## Key Design Decisions

1. **Source/render separation** — Rendering exaggeration never alters scientific measurements. `source_elevation_m()` always returns the original value regardless of visual settings.

2. **WGS84 ellipsoidal scaling** — Scale factors use the WGS84 meridional radius M(phi) and prime vertical radius N(phi) instead of the spherical constant 111320. This reduces the NS full-tile error from 248m to below measurement resolution (<0.01m).

3. **Validity tracking** — A separate `.mask` file distinguishes void pixels from valid zero-elevation measurements. Void values propagate through bilinear interpolation.

4. **No runtime Python dependency** — The engine reads preprocessed heightmaps or loads HGT tiles natively via Blood. Python is a build-time and test-time dependency only.

5. **Offline operation** — No network, cloud, or GPU compute required at runtime.

## Measured Accuracy

Python reimplementations of the Blood formulas compared against PROJ WGS84 geodesic (pyproj 3.8.0). See `test_scientific_evidence.py` for reproducible calculations. Direct compiled Blood coordinate parity testing is planned for v0.2.0.

| Metric | Category | Value |
|---|---|---|
| NS full-tile distance residual | Projection distortion | <0.01 m (below measurement resolution) |
| NS 0.1° segment error | Projection distortion | up to 0.33 m |
| EW at centre latitude | Projection distortion | 0.04 m |
| EW at tile edges | Projection distortion | ±116 m (0.24%) |
| f32 world coordinate precision | Numerical precision | 0.0007 m |
| u16 elevation quantization | Numerical precision | ±0.060 m |
| Geographic coordinate round-trip | Numerical precision | <10⁻¹¹ m (f64 limit) |

Elevation accuracy is **unvalidated** — SRTM nominally ±16m (90% LE), not independently verified for the Mapzen composite tiles used.

## Known Limitations

- Hosted CI (GitHub Actions) is currently unavailable due to an external account restriction. All verification runs locally via `./scripts/test.sh`.
- Linux x86-64 only (not tested on macOS, Windows, or ARM).
- Blood toolchain v0.0.23 required (early-stage language, limited ecosystem).
- Single-tile rendering only (no streaming or LOD).
- Procedural materials only (no photographic textures).
- EW metric accuracy degrades at tile edges (inherent to equirectangular projection).
- Elevation data is unvalidated against ground truth.
- Not suitable for navigation, construction, or safety-critical applications.

## Hardware Tested

| Component | Spec |
|---|---|
| CPU | Intel i7-7700HQ (4C/8T, 2017) |
| GPU | Intel HD Graphics 630 / GTX 1050 Mobile |
| RAM | 16 GB |
| OS | Arch Linux (EndeavourOS) |
| Resolution | 1600x900 |

## Dependencies

| Dependency | Version | License |
|---|---|---|
| Blood | 0.0.23 | MIT |
| raylib (via raylib-blood) | 6.5-dev | zlib |
| GLFW (via raylib) | 3.4+ | zlib |
| Python | 3.9+ | PSF |
| pyproj (test only) | 3.8+ | MIT |

## What's Next (v0.2.0)

- WGS84 geodetic / ECEF / local ENU coordinate conversion APIs
- Camera-relative floating-origin rendering for large-region support
- Horizontal and vertical datum handling
- Multi-tile terrain streaming architecture
- Independent PROJ validation for all coordinate transforms

## Verification Instructions

```bash
export PATH="$HOME/.blood/bin:$PATH"
export BLOOD_TOOLCHAIN=0.0.23

# Full verification (type check + 84 Python tests + 16 parity readings + 3 builds)
./scripts/test.sh

# Individual suites
python3 -m unittest test_reference test_process_terrain test_validation test_scientific_evidence -v
```
