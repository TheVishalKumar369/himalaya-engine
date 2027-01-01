# Session Handoff — HIMALAYA Engine

## Current State

Branch: `feature/geospatial-v0.2`
Latest commit: See `git log --oneline -5`
Engine version: v0.2.0 (in development)
Status: Phase 2.1 complete, audited, and pushed.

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

# Headless terrain inspection (no datasets needed)
python3 scripts/gen_synthetic_terrain.py synthetic-terrain
./build/terrain_info synthetic-terrain/synthetic_32.json
./build/terrain_info synthetic-terrain/synthetic_32.json --query 27.5 85.5

# Nepal viewer (needs datasets — run scripts/download_terrain.sh first)
./build/nepal_viewer
```

## Phase 2.1 — Headless File I/O Architecture (COMPLETE)

### What Changed

Terrain data loading no longer requires a graphics context. Before Phase 2.1,
loading metadata and heightmap files used `raylib.Backend` for file I/O.
Now these operations use `std.sys.Fs` (Blood's standard filesystem API),
so headless tools can load and query terrain data without a window or GPU.

### Implementation

| File | Change |
|------|--------|
| `engine/metadata.blood` | `load_dataset_metadata`: `needs { raylib.Backend }` → `needs { std.sys.Fs } fails { MetadataError }` |
| `engine/terrain.blood` | `load_source_terrain`: `needs { raylib.Backend }` → `needs { std.sys.Fs } fails { TerrainError }` |
| `engine/terrain.blood` | `load_source_terrain_validated`: `needs { raylib.Backend }` → `needs { std.sys.Fs } fails { TerrainError }` |
| `engine/geospatial.blood` | Added `bounds_south`, `bounds_north`, `bounds_west`, `bounds_east` accessors |
| `examples/terrain_info/` | New headless terrain inspector example |
| `scripts/gen_synthetic_terrain.py` | Synthetic terrain fixture generator |
| `test_headless_terrain.py` | 22 headless tests |
| `scripts/test.sh` | Expanded to 11 verification stages |

### Commits

```
5c867ec feat: migrate terrain data loading from raylib to std.sys.Fs
3808d60 feat: add terrain_info headless example
63f5654 test: add headless terrain loading test suite
cb90b90 docs: document headless architecture for Phase 2.1
```

## Verification Results (Phase 2.1 Audit)

| Stage | Result |
|-------|--------|
| Blood type check | PASS |
| test_reference (9 tests) | 9/9 PASS |
| test_process_terrain (12 tests) | 12/12 PASS |
| test_validation (41 tests) | 41/41 PASS |
| test_scientific_evidence (22 tests) | 22/22 PASS |
| Build nepal_viewer | PASS (906KB) |
| Build hgt_query | PASS (435KB) |
| Build hello_terrain | PASS (661KB) |
| Build terrain_info | PASS (420KB) |
| Headless terrain tests (22 tests) | 22/22 PASS |
| HGT parity check (16 readings) | 16/16 PASS |
| **Total** | **11/11 stages, 0 failures** |

### Headless Test Breakdown (22 tests)

| Category | Count | Class |
|----------|-------|-------|
| Metadata loading | 6 | TestMetadataLoading |
| Missing/invalid metadata | 4 | TestMissingMetadata |
| Terrain loading + queries | 5 | TestTerrainLoading |
| Truncated/missing data | 4 | TestTruncatedData |
| NoData propagation | 1 | TestNoDataPropagation |
| Repeated loading | 1 | TestRepeatedLoading |
| Headless execution | 1 | TestHeadlessExecution |

### Dependency Analysis

**terrain_info link-time dependencies:**

| Library | Required at link time | Used at runtime |
|---------|----------------------|-----------------|
| libm.so.6 | Yes | Yes (math) |
| libGL.so.1 | Yes | No (never initialized) |
| libX11.so.6 | Yes | No (never initialized) |
| libc.so.6 | Yes | Yes |

The GL/X11 link-time dependencies exist because the Blood package system
requires `raylib` as a dependency for all examples that use `himalaya_engine`,
even when only headless code paths are exercised. The Blood type system
prevents calling GPU functions without `raylib.Backend`, so no GPU or display
initialization occurs. The tool runs correctly without DISPLAY or
WAYLAND_DISPLAY environment variables.

### Performance (measured, includes process startup)

| Operation | Time |
|-----------|------|
| Metadata-only load | 5-6ms |
| Full load + query | 2-3ms |

Note: These are wall-clock times measured with `date +%s%N`, including
process startup overhead (fork+exec). Actual computation time is sub-millisecond.

### Binary Sizes

| Binary | Size |
|--------|------|
| terrain_info | 420KB |
| hgt_query | 435KB |
| hello_terrain | 661KB |
| nepal_viewer | 906KB |

Memory usage for a 32x32 terrain: negligible. For the 512x512 Annapurna dataset,
estimated ~1.8MB (heightmap + validity mask + config). This is an estimate, not
a measured value — runtime memory profiling was not performed.

## Known Limitations

1. **Link-time graphics dependencies in headless tools** — terrain_info and
   hgt_query link against libGL and libX11 despite not using them. These
   libraries must be installed. Fix requires splitting the engine into
   separate headless and graphical packages.

2. **No runtime memory measurement** — the 1.8MB terrain memory figure is
   estimated from data structure sizes, not measured with a profiler.

3. **GitHub Actions unavailable** — CI cannot run due to account billing
   restriction. All verification is local.

4. **No graphical regression test** — hello_terrain and nepal_viewer build
   successfully but were not tested in a graphical session during this audit.
   Blood type checking and all source-level tests pass.

## Phase 2.2 — Coordinate Types & Geodetic↔ECEF (COMPLETE, CORRECTED)

### What Changed

Native Blood coordinate types (`GeodeticCoord`, `ECEFCoord`) and WGS84
geodetic↔ECEF conversion functions, independently verified against pyproj.

| File | Change |
|------|--------|
| `engine/coordinates.blood` | New: GeodeticCoord, ECEFCoord, WGS84 constants, forward/inverse/checked conversions, validation; `@derive(std.Eq)` on CoordValidation |
| `engine/coordinates_tests.blood` | New: 44 Blood-native tests for NaN, Inf, Earth center, polar axis, boundary values, checked APIs |
| `examples/coord_query/` | New: headless coordinate conversion tool |
| `workspace.blood` | Added coord_query to workspace members |
| `test_headless_terrain.py` | Strengthened: false-positive-prone tests now require numerical validation |
| `test_coordinate_conversions.py` | New: 184-point verification against pyproj (18 tests, 180 valid + 4 invalid); altitude-stratified inverse tolerances |
| `scripts/test.sh` | Added coord_query build, Blood native tests, and coordinate verification stages |

### Commits

```
a0b2f29 test: strengthen headless terrain tests against false positives
cfab96e feat: add GeodeticCoord/ECEFCoord types and coordinate conversions
b1e4daa test: add independent coordinate conversion verification (176 points)
6485b2b fix: consolidate WGS84 constants, expand edge case coverage, fix numerical reporting
2896e51 docs: correct numerical results and update point counts after audit
f7b51d9 fix: altitude-stratified tolerances, Blood-native invalid input tests, doc corrections
```

### Verification Results (Phase 2.2, after correction pass)

| Stage | Result |
|-------|--------|
| Blood type check | PASS |
| test_reference (9 tests) | 9/9 PASS |
| test_process_terrain (12 tests) | 12/12 PASS |
| test_validation (41 tests) | 41/41 PASS |
| test_scientific_evidence (22 tests) | 22/22 PASS |
| Build nepal_viewer | PASS |
| Build hgt_query | PASS |
| Build hello_terrain | PASS |
| Build terrain_info | PASS |
| Build coord_query | PASS |
| Headless terrain tests (22 tests) | 22/22 PASS |
| HGT parity check (16 readings) | 16/16 PASS |
| Blood native tests (44 tests) | 44/44 PASS |
| Coordinate conversions (18 tests, 180 valid + 4 invalid) | 18/18 PASS |
| **Total** | **14/14 stages, 0 failures** |

### Numerical Results — Altitude-Stratified (180 valid points)

#### Forward (geodetic → ECEF): all altitudes

| Metric | Max | Mean | RMS |
|---|---|---|---|
| 3D position error | 5.12×10⁻⁹ m | 3.49×10⁻⁹ m | 3.63×10⁻⁹ m |

#### Inverse (ECEF → geodetic) vs PROJ: terrestrial (177 points, h ≤ 10 km)

| Metric | Max | Mean | RMS | Tolerance |
|---|---|---|---|---|
| Latitude | 4.18×10⁻¹²° (0.47 μm) | 1.08×10⁻¹²° | 1.72×10⁻¹²° | 1×10⁻¹⁰° |
| Longitude | 2.84×10⁻¹⁴° | 2.13×10⁻¹⁶° | 2.27×10⁻¹⁵° | 1×10⁻¹⁰° |
| Height | 2.69×10⁻⁷ m (0.27 μm) | 6.39×10⁻⁸ m | 1.03×10⁻⁷ m | 1×10⁻⁶ m |

#### Inverse vs PROJ: high-altitude (1 point, 100 km)

| Metric | Max | Tolerance |
|---|---|---|
| Latitude | 4.37×10⁻¹⁰° (0.049 mm) | 1×10⁻⁸° |
| Height | 2.61×10⁻⁵ m | 1×10⁻⁴ m |

#### Inverse vs PROJ: orbital (2 points, GEO + ISS)

| Metric | Max | Mean | RMS | Tolerance |
|---|---|---|---|---|
| Latitude | 1.11×10⁻⁸° (1.24 mm) | 5.55×10⁻⁹° | 7.84×10⁻⁹° | 5×10⁻⁸° |
| Height | 1.31×10⁻³ m | 6.56×10⁻⁴ m | 9.28×10⁻⁴ m | 1×10⁻² m |

#### Round-trip (all altitudes)

| Metric | Max | Mean | RMS |
|---|---|---|---|
| Latitude | 1.07×10⁻¹³° | 7.20×10⁻¹⁵° | 1.25×10⁻¹⁴° |
| Height | 1.30×10⁻⁸ m | 6.30×10⁻¹⁰ m | 1.29×10⁻⁹ m |

Note: Inverse lat/height max errors occur at ISS orbit altitude (408 km, 45°N)
where Bowring's method and PROJ's algorithm diverge. Terrestrial errors are
sub-micrometer across all components.

### Correction Pass Changes

1. **Altitude-stratified tolerances**: Inverse comparison now applies separate
   tolerances for terrestrial (h ≤ 10 km), high-altitude (10–100 km), and
   orbital (> 100 km). Terrestrial lat tolerance tightened from 5×10⁻⁸° to
   1×10⁻¹⁰° (500× stricter). Original terrestrial thresholds recovered
   from git history (`b1e4daa`: 1×10⁻⁹°) and strengthened further.

2. **Blood-native invalid input tests**: 44 tests in `coordinates_tests.blood`
   covering NaN (6), ±Inf (9), out-of-range (5), boundary values (6),
   Earth center (1), valid ECEF (3), checked API (7), polar axis (3),
   near-axis (1), forward determinism (2), validation messages (1).

3. **Scientific documentation corrected**: SCIENTIFIC_VALIDATION.md no longer
   claims "176 points" or "0.000m forward error". All docs now report
   184 total (180 valid + 4 invalid), 5.12×10⁻⁹ m forward error,
   and altitude-stratified inverse errors.

4. **Near-polar longitude exclusion documented**: The 89.99° threshold
   for longitude comparison exclusion is justified numerically.

5. **NS error value corrected**: SCIENTIFIC_VALIDATION.md used 248m for the
   historical NS error; the measured value is 246.63m (rounds to 247m).
   Corrected to 247m to match ACCURACY.md and the test output.

6. **Blood test category sum corrected**: Original breakdown summed to 46
   due to double-counting NaN tests across validation and checked-API
   categories. Corrected to non-overlapping categories summing to 44.

### Inverse Convergence Verification

`ecef_to_geodetic` uses Bowring's iterative method (max 10 iterations,
1e-12 radian threshold). If max iterations are reached without convergence,
the function silently uses the last estimate — no error is signaled.

**Finding: no code fix needed.** Bowring's method converges in 2-3
iterations for all surface points and 4-5 for orbital altitudes. Non-
convergence is mathematically impossible for any finite non-center ECEF
point (the convergence proof covers all points where `validate_ecef`
returns `.Valid`).

The checked API (`ecef_to_geodetic_checked`) rejects NaN, Inf, and
exact (0,0,0). Near-center degenerate ECEF points (magnitude < 1 m)
pass validation but produce geometrically degenerate geodetic output.
This is inherent to the coordinate system (latitude is undefined at
Earth's center) and not a code defect. All physically meaningful ECEF
points (surface ± any realistic altitude) convert correctly.

## Phase 2.3B — ENU Local Tangent Plane Core (COMPLETE)

### What Changed

Native ENU (East-North-Up) local tangent plane coordinate system. LocalFrame
precomputes origin rotation matrix; conversions compose geodetic↔ECEF with the
ENU rotation. Checked variants validate inputs and detect convergence failure.
Independently verified against PROJ topocentric pipeline (pyproj 3.8.0, PROJ 9.8.1).

| File | Change |
|------|--------|
| `docs/PHASE_2_3_DESIGN.md` | Corrected: ULP calculation (0.93nm not 1.4nm), validation boundary (equator not poles), unconverged iteration policy, geoid seam qualification |
| `engine/coordinates.blood` | New: ENUCoord, LocalFrame, 4 unchecked conversions, 4 checked conversions, 4 ENUCoord accessors, 4 LocalFrame functions, validate_enu, format_enu (18 functions, 2 types); Modified: ecef_to_geodetic_checked convergence verification via round-trip |
| `engine/coordinates_tests.blood` | Added 49 ENU tests (total now 93): identity, axes, orthonormality, round-trips, curvature, antimeridian, polar, invalid inputs, multi-frame, Annapurna references |
| `examples/coord_query/main.blood` | Extended with `--enu` mode for ENU conversion testing |
| `test_enu_conversions.py` | New: 19 tests, 90 points verified against PROJ topocentric pipeline |
| `scripts/test.sh` | Added Stage 8: ENU conversion verification |
| `ARCHITECTURE.md` | Added ENUCoord to coordinate systems, ENU subsection |
| `COORDINATE_DESIGN.md` | Added Phase B.2: ENU Local Tangent Plane section |
| `ACCURACY.md` | Added ENU accuracy measurements |
| `docs/V0_2_DEVELOPMENT_PLAN.md` | Updated status: Phase 2.3B COMPLETE |

### Public API Additions

```
// Types
ENUCoord          — east, north, up in meters (right-handed)
LocalFrame        — precomputed origin + rotation (sin/cos lat/lon, origin ECEF)

// Constructors & Accessors
enu_coord(e, n, u) -> ENUCoord
enu_east(c) -> f64
enu_north(c) -> f64
enu_up(c) -> f64
local_frame(origin: GeodeticCoord) -> LocalFrame
local_frame_checked(lat, lon, h) -> LocalFrame fails { CoordError }
frame_origin(f) -> GeodeticCoord
frame_origin_ecef(f) -> ECEFCoord

// Conversions
ecef_to_enu(point: ECEFCoord, frame: LocalFrame) -> ENUCoord
enu_to_ecef(point: ENUCoord, frame: LocalFrame) -> ECEFCoord
geodetic_to_enu(point: GeodeticCoord, frame: LocalFrame) -> ENUCoord
enu_to_geodetic(point: ENUCoord, frame: LocalFrame) -> GeodeticCoord

// Checked Variants (fails { CoordError })
ecef_to_enu_checked(x, y, z, frame) -> ENUCoord
enu_to_ecef_checked(e, n, u, frame) -> ECEFCoord
geodetic_to_enu_checked(lat, lon, h, frame) -> ENUCoord
enu_to_geodetic_checked(e, n, u, frame) -> GeodeticCoord

// Utilities
validate_enu(east, north, up) -> CoordValidation
format_enu(c: ENUCoord, decimals: u64) -> str
```

### Mathematical Implementation

**Rotation matrix R_enu** (orthonormal, det = +1):
```
R = [ -sin_lon,           cos_lon,          0        ]
    [ -sin_lat*cos_lon,  -sin_lat*sin_lon,  cos_lat  ]
    [  cos_lat*cos_lon,   cos_lat*sin_lon,  sin_lat  ]
```

**Forward**: `enu = R × (ecef_point - ecef_origin)`
**Inverse**: `ecef_point = Rᵀ × enu + ecef_origin` (R⁻¹ = Rᵀ for orthonormal R)

**Convergence verification**: `ecef_to_geodetic_checked()` round-trips the result
back through `geodetic_to_ecef()` and fails if 3D distance exceeds 1m.

**Polar policy**: `local_frame_checked` rejects |lat| > 89.99° where the choice
of longitude (and thus East/North orientation) is geographically ambiguous.
Unchecked `local_frame` allows all latitudes — the rotation matrix is
mathematically valid everywhere, but at the poles East/North depend on the
arbitrary longitude value.

### Verification Results (Phase 2.3B)

| Stage | Result |
|-------|--------|
| Blood type check | PASS |
| test_reference (9 tests) | 9/9 PASS |
| test_process_terrain (12 tests) | 12/12 PASS |
| test_validation (41 tests) | 41/41 PASS |
| test_scientific_evidence (22 tests) | 22/22 PASS |
| Build nepal_viewer | PASS |
| Build hgt_query | PASS |
| Build hello_terrain | PASS |
| Build terrain_info | PASS |
| Build coord_query | PASS |
| Headless terrain tests (22 tests) | 22/22 PASS |
| HGT parity check (16 readings) | 16/16 PASS |
| Blood native tests (93 tests) | 93/93 PASS |
| Coordinate conversions (18 tests, 184 points) | 18/18 PASS |
| ENU conversions (19 tests, 90 points) | 19/19 PASS |
| **Total** | **15/15 stages, 0 failures** |

### Numerical Results — ENU vs PROJ Topocentric

#### Forward (geodetic → ENU): 90 points across Nepal grid, landmarks, global edge cases

| Metric | Max | Mean | RMS |
|---|---|---|---|
| 3D error | 4.17×10⁻⁹ m (4.17 nm) | — | — |
| East | 9.31×10⁻¹⁰ m | — | — |
| North | 3.73×10⁻⁹ m | — | — |
| Up | 1.88×10⁻⁹ m | — | — |

#### Round-trip (geodetic → ENU → geodetic)

| Metric | Max | Mean |
|---|---|---|
| Latitude | 2.13×10⁻¹⁴° (~2.4 nm) | — |
| Longitude | 1.42×10⁻¹⁴° | — |
| Height | 2.79×10⁻⁹ m (~2.8 nm) | — |

All errors well within IEEE 754 double-precision limits. Forward 3D error
(4.17 nm) is ~4.5× the unit ULP of 0.93 nm, consistent with 3 rotated
multiply-add operations.

### Design Document Corrections (committed separately)

1. **ULP calculation**: `math.ulp(6400000.0) = 2⁻³⁰ ≈ 0.93 nm`, not the
   previously stated 1.4nm (which is the relative-error bound x × 2⁻⁵²)
2. **Validation boundary**: h > -b vs h > -M(φ) gap is at the **equator**
   (21,313m gap), not the poles (42,841m margin). Table added.
3. **Unconverged iteration**: Checked API round-trip verification added
4. **Geoid seam mismatch**: Qualified as **unverified** estimate
5. **Frame dependence**: Clarified different LocalFrames → different ENU
6. **Curvature test values**: Corrected from "negligible" to -0.97mm at 0.001°

## Phase 2.3C — Independent Numerical Validation (COMPLETE)

### What Changed

Implementation hardening and expanded validation. No new public API.

| File | Change |
|------|--------|
| `engine/coordinates.blood` | Height domain: SUPPORTED_MIN_HEIGHT (-50 km) replaces evolute h > -M(φ); ecef_to_geodetic_checked validates result domain; polar comments corrected; enu_to_geodetic_checked routes through ecef_to_geodetic_checked |
| `engine/coordinates_tests.blood` | 114 tests: 14 polar boundary + 7 height domain/convergence regression tests (counterexample at ±45°, deep-interior ECEF, near-axis degenerate) |
| `test_enu_conversions.py` | Expanded from 90 to 1,049 deterministic points (32 tests). Added: seeded sampling across 12 categories, mathematical invariants, full statistics with P95/P99, per-category breakdown |
| `ACCURACY.md` | Updated ENU section with 1,049-point statistics, invariant table, corrected pm→nm |
| `docs/PHASE_2_3_DESIGN.md` | Removed unsupported geoid undulation numbers, removed orphaned Lemoine reference |
| `COORDINATE_DESIGN.md` | Corrected geoid/datum section wording |
| `scripts/test.sh` | Updated test counts |
| `SESSION_HANDOFF.md` | This update |

### Verification Results (Phase 2.3C)

| Stage | Result |
|-------|--------|
| Blood type check | PASS |
| test_reference (9) | 9/9 PASS |
| test_process_terrain (12) | 12/12 PASS |
| test_validation (41) | 41/41 PASS |
| test_scientific_evidence (22) | 22/22 PASS |
| Build nepal_viewer | PASS |
| Build hgt_query | PASS |
| Build hello_terrain | PASS |
| Build terrain_info | PASS |
| Build coord_query | PASS |
| Headless terrain (22) | 22/22 PASS |
| HGT parity (16 readings) | 16/16 PASS |
| Blood native tests (114) | 114/114 PASS |
| Coordinate conversions (18 tests, 184 points) | 18/18 PASS |
| ENU conversions (32 tests, 1049 points) | 32/32 PASS |
| hello_terrain graphical smoke test | PASS (3s) |
| **Total** | **15/15 stages + 1 graphical, 0 failures** |

Pre-existing: 1 raylib i8080 test failure in raylib-blood dependency (not our code).

### Key Numerical Results (1,049 points, pyproj 3.8.0, PROJ 9.8.1)

| Metric | Max | Mean | P95 | P99 |
|--------|-----|------|-----|-----|
| Forward 3D | 11.2 nm | 0.95 nm | 3.76 nm | 9.32 nm |
| RT latitude | 3.13e-13° (~35 nm) | 5.97e-15° | 2.13e-14° | 6.04e-14° |
| RT height | 142 nm | 1.01 nm | 2.14 nm | 7.63 nm |
| ECEF distance preservation | 3.73 nm | — | — | — |

### Changes from Phase 2.3B

1. **Height domain**: `h > -M(φ)` replaced with SUPPORTED_MIN_HEIGHT (-50 km). The evolute boundary h > -M(φ) is insufficient for geodetic inversion uniqueness: at ±45° with h = -N(φ)*(1-e²) ≈ -6346069m, both latitudes satisfy h > -M(φ) but map to the same ECEF point (~30242, 0, 0). The practical -50 km floor covers all terrestrial, oceanic, underground, and orbital applications while rejecting the deep-interior ambiguity zone.
2. **ECEF→geodetic domain check**: `ecef_to_geodetic_checked` now validates the computed result against the supported domain (3 safety layers: input validation, result domain, round-trip accuracy).
3. **Polar documentation**: Removed inaccurate "degenerate" claims. The rotation matrix is orthonormal at all latitudes (det = +1, orthogonality error < 1e-16). At the poles, East/North orientation is geographically ambiguous (depends on arbitrary longitude), not mathematically singular.
4. **Convergence safety**: `enu_to_geodetic_checked` routes through `ecef_to_geodetic_checked`. Iteration exhaustion cannot silently return success — the round-trip check rejects all such cases (verified: near-axis and deep-interior ECEF points all produce round-trip errors > 1m).
5. **Unit correction**: 2.13e-14° ≈ 2.4 nm (not pm — factor 1000 error in Phase 2.3B report).
6. **Geoid claims removed**: Removed unsupported Nepal undulation numbers (-25 to -42m, -28m Everest, ~5-10m seam estimate).
7. **Test expansion**: 90 → 1,049 deterministic points; 19 → 32 Python tests; 93 → 114 Blood tests.
8. **Third-party failure confirmed**: raylib-blood i8080 test (0 != 512) at `raylib-blood/examples/src/i8080_tests.blood:62` reproduces on the unchanged submodule (commit 37f54ae). Unrelated to our changes.

## Outstanding Technical Debt

- hgt_query hardcodes N28E083 tile path
- 15-parameter shader update function (should be a struct)

## Next Planned Milestone

Phase 2.3D or Phase 2.4 (per human instruction).
See `docs/V0_2_DEVELOPMENT_PLAN.md` for full plan.

## Do Not

- Merge into main until CI passes and PR is reviewed
- Resume private game development (game is frozen)
- Use cloud services
- Copy private game assets
- Force-push
- Begin next phase without explicit instruction
