# Phase 2.3A — Technical Design: East-North-Up (ENU) Local Tangent Coordinate System

**Status:** Design — corrected per Phase 2.3B review, implementing
**Prerequisite:** Phase 2.2 (Geodetic ↔ ECEF) accepted as baseline
**Branch:** feature/geospatial-v0.2

---

## 1. Executive Summary

Phase 2.3 adds the East-North-Up (ENU) local tangent plane coordinate system
to the engine's coordinate infrastructure. ENU provides the mathematically
correct bridge between global geodetic coordinates and the engine's local
rendering space, replacing the equirectangular approximation for
camera-relative positioning and enabling multi-tile terrain streaming.

This phase adds types and pure conversion functions only. No rendering
changes, no new runtime dependencies, no modifications to existing
terrain pipeline behavior.

### Scope

| In scope | Out of scope |
|----------|--------------|
| ENUCoord type | Rendering pipeline changes |
| LocalFrame type with precomputed rotation | Camera-relative floating-origin |
| 6 conversion functions (ECEF↔ENU, Geodetic↔ENU) | Multi-tile streaming |
| Checked variants with validation | Vertical datum (EGM96) |
| coord_query CLI extension | Shader modifications |
| Blood-native unit tests | Performance optimization |
| pyproj validation suite | README or promotional changes |

---

## 2. Phase 2.2 Inverse Convergence Review

### 2.1 Algorithm Summary

The current `ecef_to_geodetic()` (coordinates.blood:164-234) uses Bowring's
iterative method (1976/1985):

```
Initial:  θ = atan2(z·a, p·b)
          φ₀ = atan2(z + e'²·b·sin³θ, p - e²·a·cos³θ)
Iterate:  φ_{n+1} = atan2(z + e²·N(φₙ)·sin(φₙ), p)
Halt:     |φ_{n+1} - φₙ| < 10⁻¹² rad  OR  n ≥ 10
```

where p = √(x² + y²), N(φ) = a / √(1 - e²sin²φ).

### 2.2 Local Convergence Analysis

The iteration g(φ) = atan2(z + e²N(φ)sinφ, p) has a fixed point at the
true geodetic latitude φ*. The derivative at the fixed point determines
the local contraction rate:

```
g'(φ*) = e² · a · cos²φ / [(1 - e²sin²φ)^(3/2) · (N(φ*) + h)]
```

**Derivation.** The numerator of the atan2 argument is z + e²N(φ)sinφ.
Its derivative with respect to φ is:

```
d/dφ [N(φ)sinφ] = a·cosφ / (1 - e²sin²φ)^(3/2)
```

At the fixed point, z + e²Nsinφ = (N+h)sinφ and p = (N+h)cosφ, giving
denominator (N+h)². Therefore:

```
g'(φ*) = p · e² · a·cosφ / [(1 - e²sin²φ)^(3/2) · (N+h)²]
       = e² · a · cos²φ / [(1 - e²sin²φ)^(3/2) · (N+h)]
```

For |g'(φ*)| < 1 (local contraction), we require:

```
N(φ) + h > e² · a · cos²φ / (1 - e²sin²φ)^(3/2)
```

This simplifies (substituting N(φ) and collecting terms) to:

```
h > −a(1 − e²) / (1 − e²sin²φ)^(3/2) = −M(φ)
```

where M(φ) is the **meridional** radius of curvature. The convergence
boundary is h > −M(φ), not h > −N(φ).

### 2.3 Convergence Boundary Geometry

The surface h = −M(φ) corresponds to the **evolute** (envelope of
normals) of the WGS84 ellipsoid in the meridional plane. Its cusps lie at:

| Location | Distance from Earth's center | Depth below surface |
|----------|------------------------------|---------------------|
| Equatorial cusp | a·e² ≈ 42,698 m | a − a·e² ≈ 6,335,439 m |
| Polar cusp | b·e'² ≈ 42,841 m | b − b·e'² ≈ 6,313,911 m |

The evolute lies approximately **42.7 km from Earth's center** — roughly
**6,335 km below the equatorial surface**. It is a tiny astroid-shaped
curve deep inside the Earth, not a shell near the surface.

Reference: Karney, C.F.F. (2011). "Geodesics on an ellipsoid of
revolution." GeographicLib technical report. Also: ESA Navipedia,
"Transformations between ECEF and ENU coordinates."

### 2.4 Contraction Factor by Domain

| Domain | h range | max |g'(φ*)| | Iterations |
|--------|---------|------------------|------------|
| Terrestrial | −430 m to 9 km | 0.00669 (equator, h=0) | 2–3 |
| High-altitude | 9–100 km | < 0.00063 | 2 |
| Orbital | 100–35,786 km | < 0.000002 | 1–2 |
| Deep interior | h → −M(φ) | → ∞ (divergent) | May not converge |

For surface points at the equator (worst case): |g'(0)| = e² ≈ 0.00669.
Each iteration gains ≈ 2.17 decimal digits. Bowring's initial estimate
provides ≈ 10–12 correct digits for terrestrial points, so 2–3
iterations reach the 10⁻¹² rad threshold with margin.

At high altitudes, the contraction factor decreases as 1/(N+h), so
convergence improves. At the poles (cosφ = 0), g'(φ*) = 0 — the
iteration converges in one step from any starting point.

### 2.5 Local vs Global Convergence

The derivative analysis in Section 2.2 establishes **local** convergence:
if the iterate is sufficiently close to the fixed point, subsequent
iterates contract toward it. This does not by itself prove convergence
from an arbitrary starting point.

**For the engine's domain (terrestrial, h > −430 m):** Bowring's initial
estimate is within ~10⁻³ radians of the true latitude for near-surface
points (Bowring 1985, §3). The contraction factor is < 0.007. Together
these guarantee convergence in 2–3 iterations with wide margin — the
basin of attraction far exceeds the initial estimate error.

**For deep interior points:** Both the initial estimate and convergence
behavior degrade. Additionally, for points inside the evolute, the
geodetic inverse is **non-unique**: multiple geodetic latitudes can map
to the same ECEF point (the ellipsoid normal from different surface
points can pass through the same interior location). The Bowring
iteration may converge to any of these solutions, or may fail to
converge within 10 iterations.

**For the engine's purposes:** Non-uniqueness and deep-interior
convergence are irrelevant. All engine inputs are terrestrial surface
points (Nepal, 26.3°–30.4° N, h < 9 km), where convergence is
guaranteed and the solution is unique.

### 2.6 Supported Domain and Validation Status

**Operationally supported:** Nepal terrain, h ∈ [−430 m, 8849 m].
Contraction factor < 0.007. Convergence in 2–3 iterations.
Round-trip error empirically measured at < 10⁻¹³ degrees latitude
and < 13 nm height (Phase 2.2 test suite, 180 points).

**Mathematically supported (local convergence):** h > −M(φ), which for
any latitude includes all points above the evolute (~42.7 km from
Earth's center). This is a sufficient condition for local convergence
given an adequate initial estimate. This convergence guarantee is
demonstrated for the engine's operational domain (terrestrial surface
points) and the broader domain tested empirically (up to GEO orbit).
It has not been demonstrated for arbitrary ECEF inputs near the evolute.

**Current validation boundary:** `validate_geodetic()` rejects
h < −b (≈ −6,356,752 m). The convergence boundary h > −M(φ) varies
with latitude:

| Location | −M(φ) | −b | Relation |
|----------|-------|-----|----------|
| Equator (φ = 0°) | −6,335,439 m | −6,356,752 m | −b < −M(0): validation allows a ~21,313 m gap below the convergence boundary |
| Poles (φ = ±90°) | −6,399,594 m | −6,356,752 m | −b > −M(90°): validation is more restrictive by ~42,841 m — no gap |

The discrepancy is **near the equator**, where h > −b does not enforce
h > −M(φ). A point with h ∈ (−6,356,752, −6,335,439) at the equator
passes validation but lies inside the evolute where convergence is not
guaranteed. Both boundaries are ~6,300 km below the surface — the gap
has no practical consequence for any terrestrial or even orbital
application. The engine's domain (h > −430 m) is >6,300 km above
the convergence boundary.

**Unconverged iteration policy:** The current `ecef_to_geodetic()`
iteration loop exits after at most 10 iterations. If the threshold
is not met, the last iterate is returned silently. For the engine's
domain this never occurs. The checked variant `ecef_to_geodetic_checked()`
validates inputs before calling the conversion; inputs that pass
validation are within the convergence domain. However, as a defense-in-
depth measure, Phase 2.3B adds convergence detection to the iteration:
if the loop exhausts its iterations without reaching the threshold,
the checked API path will report a failure rather than returning an
unconverged result.

**No changes to the inverse algorithm are needed for Phase 2.3.** The
existing implementation is mathematically sound for the engine's domain.
ENU conversions compose geodetic↔ECEF with a rotation — they inherit
these characteristics without amplifying them.

---

## 3. ENU Coordinate System Design

### 3.1 Coordinate Conventions

The East-North-Up system is a local tangent plane coordinate system
defined at a reference point (the origin) on the WGS84 ellipsoid.

| Axis | Direction | Sign convention | Units |
|------|-----------|-----------------|-------|
| East | Along the parallel, toward increasing longitude | Positive eastward | meters |
| North | Along the meridian, toward increasing latitude | Positive northward | meters |
| Up | Along the ellipsoid normal, away from Earth center | Positive upward | meters |

**Handedness:** Right-handed (East × North = Up).

**Origin:** A `GeodeticCoord` on or near the WGS84 ellipsoid. For terrain
tiles, this is the tile center. For camera-relative rendering, this would
be the camera's geodetic position.

**Vertical reference:** The "Up" axis follows the ellipsoid normal, not the
geoid normal or the gravity vector. The difference between ellipsoid normal
and gravity direction is the deflection of the vertical, which is < 30
arcseconds (< 0.15 mrad) in Nepal. For positioning purposes this is
negligible; for precise leveling it is not.

**Zero point:** ENUCoord (0, 0, 0) corresponds to the origin point in
geodetic coordinates. A point 1000 m east of the origin has
east = 1000.0, north = 0.0, up = 0.0.

**Frame dependence:** ENU coordinates are relative to a specific
LocalFrame origin. The same geodetic point produces different ENU
coordinates when converted through different LocalFrames. Two ENU
values are only comparable if they share the same LocalFrame. Future
seam verification (Phase 2.4) requires transforming vertices from
per-tile frames into a common camera frame before comparison.

Reference: ESA Navipedia, "Transformations between ECEF and ENU
coordinates"; Torge & Müller (2012), Geodesy, 4th ed., §4.2.

### 3.2 Type Definitions

```blood
// East-North-Up local tangent plane coordinate.
//
// Axis conventions (right-handed, meters):
//   east  — positive eastward (along the parallel)
//   north — positive northward (along the meridian)
//   up    — positive upward (along the ellipsoid normal)
//
// All values in meters, relative to a LocalFrame origin.
// The ENU plane is tangent to the ellipsoid at the origin.
// Earth curvature causes the ellipsoid surface to depart from
// the tangent plane by approximately d²/(2R) at distance d.
@derive(Copy)
pub struct ENUCoord {
    east: f64
    north: f64
    up: f64
}
```

```blood
// A local tangent frame anchored at a geodetic origin.
//
// Precomputes the ECEF position and trigonometric terms of the
// rotation matrix to avoid redundant computation when converting
// many points through the same frame.
//
// The rotation matrix is orthonormal for all (φ₀, λ₀), including
// at the poles. However, at the geographic poles East and North
// directions depend on the arbitrary choice of λ₀ — see Section 5.1.
@derive(Copy)
pub struct LocalFrame {
    origin: GeodeticCoord
    origin_ecef: ECEFCoord
    sin_lat: f64
    cos_lat: f64
    sin_lon: f64
    cos_lon: f64
}
```

### 3.3 Rotation Matrix

The rotation from ECEF to ENU at origin (φ₀, λ₀) is:

```
         ┌                                          ┐
R_enu =  │ -sin(λ₀)        cos(λ₀)          0      │
         │ -sin(φ₀)cos(λ₀) -sin(φ₀)sin(λ₀)  cos(φ₀)│
         │  cos(φ₀)cos(λ₀)  cos(φ₀)sin(λ₀)  sin(φ₀)│
         └                                          ┘
```

This is an orthogonal rotation matrix (R⁻¹ = Rᵀ, det R = +1). It maps
the ECEF basis vectors {X̂, Ŷ, Ẑ} to the local {Ê, N̂, Û} basis.

**Row interpretation:**
- Row 0 (East):  projection onto the local eastward direction
- Row 1 (North): projection onto the local northward direction
- Row 2 (Up):    projection onto the ellipsoid normal

**Inverse** (ENU to ECEF) uses the transpose:

```
         ┌                                          ┐
Rᵀ    =  │ -sin(λ₀)   -sin(φ₀)cos(λ₀)   cos(φ₀)cos(λ₀)│
         │  cos(λ₀)   -sin(φ₀)sin(λ₀)   cos(φ₀)sin(λ₀)│
         │  0           cos(φ₀)           sin(φ₀)        │
         └                                          ┘
```

**Reference:** Torge & Müller (2012), Geodesy, 4th ed., §4.2.3.
ESA Navipedia, "Transformations between ECEF and ENU coordinates."

### 3.4 Conversion Functions

#### ECEF → ENU

```
Given: point P in ECEF, origin O in ECEF (from LocalFrame)

Δx = P.x - O.x
Δy = P.y - O.y
Δz = P.z - O.z

east  = -sin(λ₀)·Δx        + cos(λ₀)·Δy
north = -sin(φ₀)·cos(λ₀)·Δx - sin(φ₀)·sin(λ₀)·Δy + cos(φ₀)·Δz
up    =  cos(φ₀)·cos(λ₀)·Δx + cos(φ₀)·sin(λ₀)·Δy + sin(φ₀)·Δz
```

#### ENU → ECEF

```
Given: point P in ENU, origin O in ECEF (from LocalFrame)

Δx = -sin(λ₀)·east - sin(φ₀)·cos(λ₀)·north + cos(φ₀)·cos(λ₀)·up
Δy =  cos(λ₀)·east - sin(φ₀)·sin(λ₀)·north + cos(φ₀)·sin(λ₀)·up
Δz =                  cos(φ₀)·north           + sin(φ₀)·up

P_ecef.x = O.x + Δx
P_ecef.y = O.y + Δy
P_ecef.z = O.z + Δz
```

#### Geodetic → ENU

```
1. Convert point to ECEF:  P_ecef = geodetic_to_ecef(point)
2. Apply ECEF → ENU:       P_enu  = ecef_to_enu(P_ecef, frame)
```

#### ENU → Geodetic

```
1. Apply ENU → ECEF:       P_ecef = enu_to_ecef(P_enu, frame)
2. Convert ECEF to geodetic: P_geo = ecef_to_geodetic(P_ecef)
```

The ENU → Geodetic path inherits the Bowring iteration's convergence
characteristics (Section 2). For the engine's domain this adds
sub-micrometer composition error (theoretical estimate — to be
confirmed empirically during implementation).

### 3.5 Proposed API Signatures

```blood
// LocalFrame construction
pub fn local_frame(origin: GeodeticCoord) -> LocalFrame
pub fn local_frame_checked(lat_deg: f64, lon_deg: f64, height_m: f64) -> LocalFrame
    fails { CoordError }

// Frame accessors
pub fn frame_origin(frame: LocalFrame) -> GeodeticCoord
pub fn frame_origin_ecef(frame: LocalFrame) -> ECEFCoord

// ECEF ↔ ENU
pub fn ecef_to_enu(point: ECEFCoord, frame: LocalFrame) -> ENUCoord
pub fn enu_to_ecef(point: ENUCoord, frame: LocalFrame) -> ECEFCoord

// Geodetic ↔ ENU (convenience — composes the above)
pub fn geodetic_to_enu(point: GeodeticCoord, frame: LocalFrame) -> ENUCoord
pub fn enu_to_geodetic(point: ENUCoord, frame: LocalFrame) -> GeodeticCoord

// Checked variants
pub fn ecef_to_enu_checked(x: f64, y: f64, z: f64, frame: LocalFrame) -> ENUCoord
    fails { CoordError }
pub fn enu_to_ecef_checked(east: f64, north: f64, up: f64, frame: LocalFrame) -> ECEFCoord
    fails { CoordError }
pub fn geodetic_to_enu_checked(lat: f64, lon: f64, h: f64, frame: LocalFrame) -> ENUCoord
    fails { CoordError }
pub fn enu_to_geodetic_checked(east: f64, north: f64, up: f64, frame: LocalFrame) -> GeodeticCoord
    fails { CoordError }

// ENUCoord construction and accessors
pub fn enu_coord(east: f64, north: f64, up: f64) -> ENUCoord
pub fn enu_east(c: ENUCoord) -> f64
pub fn enu_north(c: ENUCoord) -> f64
pub fn enu_up(c: ENUCoord) -> f64

// Display formatting
pub fn format_enu(c: ENUCoord, decimals: u64) -> str
```

**Design note on `LocalFrame` vs raw origin parameter:**

The V0.2 development plan specified conversion signatures like
`geodetic_to_enu(point: GeodeticCoord, origin: GeodeticCoord) -> ENUCoord`.
This design uses `LocalFrame` instead because:

1. Converting N points through the same frame reuses precomputed sin/cos
   (6 trig calls saved per point after the first).
2. The precomputed `origin_ecef` avoids N redundant forward conversions.
3. The explicit frame type makes it clear when two conversions share the
   same reference point — important for correctness in multi-tile code.
4. The frame can be extended later (e.g., with curvature correction
   terms) without changing call sites.

A raw-origin convenience overload is intentionally omitted to avoid
two ways of doing the same thing. Single-point conversions construct
a `LocalFrame` and call through it.

---

## 4. Numerical Precision Analysis

### Precision Claim Classification

Every numerical precision statement in this section is classified:

- **(M)** Mathematically established bound (IEEE 754 arithmetic, exact formulas)
- **(T)** Theoretical estimate (derived from known bounds, not yet measured for ENU)
- **(E)** Empirically measured (Phase 2.2 test suite, compiled Blood binary)
- **(P)** Proposed acceptance tolerance (to be validated during implementation)

### 4.1 ECEF Subtraction (Catastrophic Cancellation)

The first step of ECEF→ENU subtracts two large ECEF coordinates to get a
small difference vector:

```
Δx = P.x - O.x    (both ~6.4 × 10⁶ m for surface points)
```

**Precision terminology:** The exact floating-point spacing (ULP) at
6,400,000.0 is `math.ulp(6400000.0) = 2⁻³⁰ ≈ 9.31 × 10⁻¹⁰ m ≈ 0.93 nm`
(because 6.4 × 10⁶ ∈ [2²², 2²³), so ULP = 2²²⁻⁵² = 2⁻³⁰). **(M)**

The representation error of each ECEF component is at most 0.5 ULP ≈
0.47 nm. When subtracting two values in the same binade, the difference
inherits at most 1 ULP of error from the two operands (~0.93 nm), plus
the subtraction itself may round (at most 0.5 ULP of the result, which
is ≤ 0.5 ULP of the operands for nearby points). The total subtraction
error per component is bounded at ~1.4 nm (1.5 ULP). **(M)**

Note: the often-cited bound `x × 2⁻⁵² ≈ 1.42 nm` is the relative-error
estimate (machine epsilon × value), which is a correct but looser bound
than the exact ULP. Both give sub-2-nm bounds for ECEF magnitudes.

| Point separation | Subtraction error bound | After rotation (est.) |
|-----------------|------------------------|----------------------|
| 100 m | ≤ 1.4 nm per component **(M)** | ≤ ~2.5 nm **(T)** |
| 1 km | ≤ 1.4 nm per component **(M)** | ≤ ~2.5 nm **(T)** |
| 10 km | ≤ 1.4 nm per component **(M)** | ≤ ~2.5 nm **(T)** |
| 100 km | ≤ 1.4 nm per component **(M)** | ≤ ~2.5 nm **(T)** |

The rotation matrix multiply (3 multiplies + 2 adds per component) can
amplify the subtraction error by at most a factor of √3 (condition number
of an orthogonal matrix is 1). **(M)**

**Conclusion:** ECEF→ENU arithmetic error is bounded at ~2.5 nm for all
distances relevant to the engine (< 1000 km). **(T — to be confirmed
empirically via ECEF round-trip tests)**

### 4.2 Composition Error (Geodetic → ECEF → ENU)

The geodetic→ENU path chains two conversions:
1. `geodetic_to_ecef`: max error 5.12 × 10⁻⁹ m **(E — Phase 2.2, 180 points vs PROJ)**
2. ECEF subtraction + rotation: ≤ ~2.5 nm **(T)**

Theoretical composition error for geodetic→ENU: < 10 nm. **(T — to be
confirmed empirically against PROJ topocentric during implementation)**

### 4.3 Inverse Composition Error (ENU → ECEF → Geodetic)

The enu→geodetic path chains:
1. ENU→ECEF rotation + addition: ≤ ~2.5 nm **(T)**
2. `ecef_to_geodetic` (Bowring): terrestrial max 0.47 μm lat,
   0.27 μm height **(E — Phase 2.2, measured vs PROJ)**

Theoretical enu→geodetic error: dominated by the Bowring inverse,
< 1 μm. **(T — to be confirmed empirically)**

### 4.4 Round-Trip Error (Geodetic → ENU → Geodetic)

Theoretical: the composition of forward (< 10 nm) and inverse (< 1 μm)
errors. The round-trip ceiling is estimated at approximately 1 μm in
position and 10⁻¹³ degrees in latitude — matching the existing
geodetic↔ECEF round-trip measurements. **(T — to be confirmed
empirically; Phase 2.2 geodetic↔ECEF round-trips are (E))**

### 4.5 f32 Truncation for GPU Upload

When ENU coordinates are truncated to f32 for rendering (future Phase 2.4):

| ENU magnitude | f32 ULP | Position precision |
|---------------|---------|-------------------|
| 100 m | 0.000008 m | 8 μm **(M)** |
| 1 km | 0.000061 m | 61 μm **(M)** |
| 10 km | 0.001 m | 1 mm **(M)** |
| 25 km (half-tile) | 0.002 m | 2 mm **(M)** |
| 50 km (full tile) | 0.004 m | 4 mm **(M)** |
| 400 km (Nepal-wide) | 0.031 m | 31 mm **(M)** |

These are IEEE 754 ULP bounds — mathematically exact for the given
magnitudes. For camera-relative rendering (Phase 2.4), magnitudes stay
< 50 km in practice (f32 ULP < 4 mm).

---

## 5. Edge Cases and Limitations

### 5.1 Polar Behavior

At the geographic poles, latitude = ±90° and longitude is geographically
undefined. However, the ENU rotation matrix remains **mathematically
well-defined and orthonormal** for any value of λ₀.

**At the north pole (φ₀ = 90°, cos φ₀ = 0, sin φ₀ = 1):**

```
R_enu = │ -sin(λ₀)   cos(λ₀)   0 │
        │ -cos(λ₀)  -sin(λ₀)   0 │
        │  0          0          1 │
```

All three rows have unit magnitude. Row 0 · Row 1 = sinλ₀cosλ₀ −
cosλ₀sinλ₀ = 0. Row 0 × Row 1 = (0, 0, sin²λ₀ + cos²λ₀) = (0, 0, 1)
= Row 2. The matrix is orthonormal with det = +1. **(M)**

**At the south pole (φ₀ = −90°, cos φ₀ = 0, sin φ₀ = −1):**

```
R_enu = │ -sin(λ₀)   cos(λ₀)   0 │
        │  cos(λ₀)   sin(λ₀)   0 │
        │  0          0         -1 │
```

Also orthonormal with det = +1. **(M)**

**The issue at the poles is geographical, not mathematical.** The
rotation matrix is always valid, but its orientation in the horizontal
plane depends on the choice of λ₀, which is arbitrary at the poles
(longitude is undefined). Different λ₀ values produce different —
but equally correct — East/North orientations.

**Numerical concern:** If a polar LocalFrame is constructed from the
output of `ecef_to_geodetic()` for a near-polar ECEF point, the
longitude value comes from `atan2(y, x)` where p = √(x²+y²) is tiny.
The longitude is noisy but finite, and the resulting rotation matrix is
still orthonormal — just with an unpredictable horizontal orientation.

**Recommended policy for `local_frame_checked()`:** Reject
|lat_deg| > 89.99° with a descriptive error ("polar origin: East/North
directions are undefined at the poles"). This prevents accidental use
of an arbitrarily-oriented frame, consistent with the existing
ECEF→geodetic polar longitude exclusion in test tolerances. The
unchecked `local_frame()` documents this as a precondition but does
not enforce it. Nepal (26.3°–30.4° N) is far from the poles.

### 5.2 Antimeridian Behavior

The antimeridian (±180° longitude) poses no problem for ENU:

- sin(180°) = 0, cos(180°) = −1 — the rotation matrix is well-defined.
- sin(−180°) = 0, cos(−180°) = −1 — identical to +180°.
- A LocalFrame at lon = 179° correctly handles a point at lon = −179°
  because the conversion goes through ECEF, which has no discontinuity.

Nepal (80°–88° E) is far from the antimeridian.

### 5.3 Earth Curvature Limitations

ENU is a tangent plane coordinate system. The ellipsoid surface departs
from the tangent plane as distance from the origin increases. This
departure is not an error in the ENU transformation — it is the correct
geometric representation of a curved surface in a flat coordinate system.

**Surface departure from tangent plane** (first-order spherical
approximation, R ≈ 6,371 km): **(T)**

| Distance from origin | Surface departure (Up component) |
|---------------------|----------------------------------|
| 1 km | −0.078 m |
| 5 km | −1.96 m |
| 10 km | −7.85 m |
| 25 km (half-tile) | −49 m |
| 55 km (full tile diagonal) | −237 m |

The sign is negative: at distance d from the origin, a point on the
ellipsoid surface at the same geodetic height as the origin has
ENU Up ≈ −d²/(2R), because the surface curves away below the tangent
plane.

**Critical implication:** The difference in ENU "Up" between two
points does NOT equal their difference in ellipsoidal height, unless
they are at the same horizontal position. For two points at the same
geodetic height but separated horizontally by distance d:

```
ΔUp_enu ≈ −d²/(2R) ≠ 0 = Δh_ellipsoidal
```

ENU "Up" conflates ellipsoidal height with tangent-plane geometry.
Callers must not interpret ΔUp as Δh without accounting for curvature.
For the engine's per-vertex geodetic→ECEF→ENU pipeline, this is
handled correctly: each vertex's full 3D geodetic position is
transformed independently through the ellipsoid, so the mesh faithfully
represents the curved surface.

**Mitigation for multi-tile streaming (Phase 2.5):** Each tile will use
its own LocalFrame at tile center, keeping distances < 25 km (half-tile).
Camera-relative rendering (Phase 2.4) recenters every frame, making the
effective distance to the camera zero.

### 5.4 Vertical Datum Limitations

The ENU "Up" axis is referenced to the **WGS84 ellipsoid**. The engine's
terrain elevations are **orthometric** (referenced to the EGM96 geoid via
SRTM). The relationship is:

```
h_ellipsoidal = H_orthometric + N_geoid
```

where N_geoid is the geoid undulation (negative in Nepal: the geoid
surface lies below the WGS84 ellipsoid). In Nepal, N ranges from
approximately −25 m to −42 m (values from EGM96; see Lemoine et al.
1998).

**Consequences:**
- An SRTM elevation of 8849 m (Everest) is orthometric. The
  corresponding ellipsoidal height is approximately 8849 + (−28) ≈
  8821 m (the geoid undulation at Everest is roughly −28 m).
- Passing SRTM orthometric heights directly to `height_m` (which
  expects ellipsoidal) introduces a systematic vertical offset of
  25–42 m across Nepal. The sign means the engine would place the
  terrain ~30 m too high relative to the ellipsoid.
- For a single tile, this offset is nearly constant (~1 m variation
  over 0.5°) and is absorbed into the vertical scale. For multi-tile
  rendering with varying geoid undulation, adjacent tiles could show
  vertical mismatches at seams. The magnitude depends on how geoid
  evaluation is handled: if both tiles evaluate the geoid consistently
  at shared boundary vertices (same model, same interpolation), the
  mismatch may be eliminated entirely. The previously estimated ~5–10 m
  figure is **unverified** — it was derived from the range of geoid
  undulation across Nepal, not from actual seam measurements. The actual
  seam behavior requires investigation during Phase 2.6/Phase D.

**Phase 2.3 does not address this.** The ENU system works correctly in
the ellipsoidal domain. Geoid separation correction is deferred to
Phase 2.6/Phase D. The design explicitly avoids any implicit datum
conversion. Functions document that height_m is ellipsoidal; callers
must not pass orthometric heights without correction.

### 5.5 Near-Origin Numerical Stability

When the point and origin are identical (distance = 0), the ECEF
subtraction produces (0, 0, 0), and the rotation produces ENU (0, 0, 0).
This is exact with no precision loss. **(M)**

When the point is very close to the origin (< 1 mm), the ECEF difference
components are ~10⁻³ m while ECEF magnitudes are ~10⁷ m. The subtraction
error is bounded by the ULP of the operands (~0.93 nm for 6.4 × 10⁶)
regardless of the result magnitude (Section 4.1). **(M)**

---

## 6. ENU-to-Raylib Coordinate Mapping

### 6.1 Current World Coordinate System

The engine's rendering space (terrain.blood) uses:

| Axis | Direction | Formula |
|------|-----------|---------|
| World X | East (increasing longitude) | `(lon - west) / width * size_x - size_x/2` |
| World Y | Up (increasing elevation) | `(elev - elev_min) / m_per_unit * vert_exag` |
| World Z | South (increasing toward south) | `(north - lat) / height * size_z - size_z/2` |

Handedness: Right-handed (X × Y = −Z, so X-right × Y-up = Z-toward-viewer,
which is south in the engine's convention).

### 6.2 ENU Axis Mapping

```
ENU East   →  World +X
ENU North  →  World −Z   (sign flip)
ENU Up     →  World +Y
```

In matrix form:

```
         ┌           ┐
M_enu→w = │ 1   0   0 │    world_x = east
         │ 0   0   1 │    world_y = up
         │ 0  -1   0 │    world_z = -north
         └           ┘
```

This is an orthogonal transformation (det = +1). The sign flip on North→Z
preserves handedness: both ENU and the world system are right-handed.
Verified: M × Mᵀ = I. **(M)**

### 6.3 Scaling Considerations

ENU coordinates are in meters. The current world system uses
`m_per_unit` scaling (the ratio is typically ~69 m/unit for the
Annapurna tile at base_world_size = 800).

For Phase 2.3 (no rendering changes), ENU coordinates are used purely
for coordinate conversion — no scaling is applied. When ENU is adopted
as the rendering basis (Phase 2.4), the scaling will be:

```
world_x = east / m_per_unit
world_y = (up - elev_min_ellipsoidal) / m_per_unit * vert_exag
world_z = -north / m_per_unit
```

This scaling is a future concern. Phase 2.3 documents the mapping but
does not implement it.

### 6.4 Comparison with Current Projection

For a single 0.5° tile with the origin at tile center, the ENU and
equirectangular projections produce nearly identical results:

| Metric | Equirectangular | ENU |
|--------|----------------|-----|
| Coordinate type | Scaled lat/lon offsets (f32) | Metric offsets from origin (f64) |
| NS accuracy (full tile) | < 0.01 m **(E)** | No single-scale-factor error (each point converted through ellipsoid) |
| EW accuracy (tile center) | 0.04 m **(E)** | No single-scale-factor error |
| EW accuracy (tile edge) | ±116 m **(E)** | No single-scale-factor error |
| Earth curvature in Up | Not modeled (flat projection) | d²/(2R) ≈ 49 m at edges **(T)** |
| Precision near camera | f32 ULP = 0.003 m **(M)** | f64, ≤ ~3 nm; f32 after truncation **(T/M)** |

ENU eliminates the equirectangular single-scale-factor distortion by
converting each point individually through the ellipsoid. The trade-off
is that the "Up" component reflects tangent-plane geometry (Section 5.3),
which is the correct 3D representation of the curved surface.

---

## 7. Floating-Origin Rendering Architecture

### 7.1 Problem Statement

The current rendering stores vertex positions in f32 world coordinates.
For a single 0.5° tile (world_size ≈ 800 units), f32 precision is
0.003 m — excellent. For Nepal-wide rendering (±400 km from center),
f32 precision degrades to 31 mm if all vertices share a single origin.

### 7.2 How ENU Enables Floating Origin

ENU provides the mathematical framework for camera-relative rendering:

```
Per frame:
  1. Camera position in geodetic: cam_geo
  2. Camera's LocalFrame: frame = local_frame(cam_geo)
  3. For each tile:
     a. Tile center in ECEF: tile_ecef (precomputed, stored per tile)
     b. Tile offset = ecef_to_enu(tile_ecef, frame)  → f64 ENU
     c. Convert to f32: tile_offset_f32
     d. Upload tile_offset_f32 as a uniform
  4. Vertex shader: gl_Position = MVP * (vertex_pos + tile_offset)
```

Each tile's vertices are stored relative to the tile center (f32,
magnitudes < 25 km, ULP < 2 mm). The per-frame tile offset shifts
the tile to camera-relative space (f32, magnitudes < visible range,
typically < 50 km).

### 7.3 Why Phase 2.3 Comes Before Floating Origin

The floating-origin pipeline depends on:

| Requirement | Provided by |
|-------------|-------------|
| Geodetic → ECEF (tile centers) | Phase 2.2 ✓ |
| ECEF → ENU (camera-relative offset) | **Phase 2.3** |
| ENU → world axis mapping | **Phase 2.3** (Section 6) |
| Per-frame camera LocalFrame | **Phase 2.3** (LocalFrame type) |
| Shader uniform for tile offset | Phase 2.4 (future) |
| Multi-tile tile-set management | Phase 2.5 (future) |

Phase 2.3 provides the coordinate infrastructure. Phases 2.4 and 2.5
implement the rendering and streaming pipelines that consume it.

### 7.4 Multi-Tile Stitching Strategy

Adjacent tiles will use different LocalFrames (each centered at their
own midpoint) for per-tile vertex computation. When rendered
camera-relative, all tiles are transformed into a common camera ENU
frame.

**f64 seam guarantee:** Shared boundary vertices produce identical f64
ENU coordinates when converted through the **same** camera LocalFrame,
because the computation path (geodetic→ECEF→subtraction→rotation) is
deterministic and both tiles share the same boundary geodetic values.
**(M — deterministic IEEE 754 arithmetic on identical inputs)**

**f32 seam risk (future Phase 2.4):** In the floating-origin pipeline,
each tile's vertices are stored as f32 offsets relative to its own tile
center. For a shared boundary vertex V:

```
Tile A: screen_pos_A = f32(V_local_A) + f32(offset_A)
Tile B: screen_pos_B = f32(V_local_B) + f32(offset_B)
```

V_local_A and V_local_B are computed from different tile centers, so
they have different values. The two f32 additions can produce different
results due to independent rounding — the seam is NOT bit-identical in
f32.

**Required future mitigation (Phase 2.4 design responsibility):**
- Option 1: Compute boundary vertex screen positions in f64 from
  geodetic coordinates through the camera LocalFrame, then truncate
  once to f32.
- Option 2: Designate one tile as the owner of each shared vertex.
- Option 3: Snap shared vertices to a canonical computation path.

Phase 2.3 provides the f64 infrastructure that makes Option 1 viable.
The specific seam resolution strategy is deferred to Phase 2.4.

**Seam validation requirement:** Phase 2.4 must include a test that
verifies shared boundary vertices across adjacent tiles produce
identical final screen positions (within f32 ULP tolerance).

---

## 8. Validation Plan

### 8.1 Reference Implementation

All ENU conversions will be validated against PROJ via pyproj using an
explicit pipeline that specifies WGS84 at every stage.

**Geodetic → ENU (forward):**

```python
from pyproj import Transformer

# Explicit pipeline: geodetic (degrees) → ECEF → topocentric ENU
# +proj=cart converts geodetic to geocentric (ECEF)
# +proj=topocentric converts ECEF to local ENU
t_fwd = Transformer.from_pipeline(
    f"+proj=pipeline "
    f"+step +proj=cart +ellps=WGS84 "
    f"+step +proj=topocentric +ellps=WGS84 "
    f"+lat_0={lat0} +lon_0={lon0} +h_0={h0}"
)
# pyproj pipeline input order: lon (deg), lat (deg), h (m)
east_ref, north_ref, up_ref = t_fwd.transform(lon, lat, h)
```

**ENU → Geodetic (inverse):**

```python
t_inv = Transformer.from_pipeline(
    f"+proj=pipeline "
    f"+step +inv +proj=topocentric +ellps=WGS84 "
    f"+lat_0={lat0} +lon_0={lon0} +h_0={h0} "
    f"+step +inv +proj=cart +ellps=WGS84"
)
lon_ref, lat_ref, h_ref = t_inv.transform(east, north, up)
```

**Coordinate ordering and units:**
- PROJ `+proj=cart` expects input in **radians** by default when used
  in raw pipelines. When the input CRS is geographic (degrees), pyproj
  handles the conversion. The pipeline approach above may require
  explicit `+step +proj=unitconvert +xy_in=deg +xy_out=rad` before
  `+proj=cart`. This must be verified empirically before finalizing the
  test suite.
- `+proj=topocentric` accepts ECEF (meters) input and produces ENU
  (meters) output. The `lat_0`, `lon_0` parameters are in **degrees**.
  `h_0` is in meters, ellipsoidal.
- The compiled Blood binary `coord_query --enu` will output
  `east north up` in meters. The test script parses this and compares
  against the PROJ reference.

**Alternative reference (fallback):** If the PROJ topocentric pipeline
proves difficult to configure, implement the reference rotation in pure
Python using the same formula as the Blood implementation (Section 3.4)
and validate both against each other and against a small set of manually
computed analytical cases. This provides weaker independent validation
(shared formula) but still catches implementation bugs.

Reference: PROJ documentation, "Topocentric conversion"
(proj.org/operations/conversions/topocentric.html).

### 8.2 Test Point Categories

| Category | Count (est.) | Purpose |
|----------|-------------|---------|
| **Analytical** | 12 | Hand-computable cases with known exact results |
| **Nepal terrain** | 40+ | Grid across 26.3–30.4°N, 80.0–88.2°E, elevations 0–8849 m |
| **Nepal landmarks** | 8 | Everest, Kathmandu, Annapurna, Lumbini, etc. |
| **Global edge cases** | 16 | Equator, antimeridian, near-polar, high altitude |
| **Round-trip** | All | Every forward conversion verified by inverse |
| **Cross-frame** | 8 | Same point through different LocalFrames |

**Estimated total: 80–100 test points.**

### 8.3 Analytical Test Cases

These have exact or hand-computable expected values:

1. **Origin identity:** geodetic_to_enu(origin, frame) = (0, 0, 0)
   **(exact in IEEE 754: identical inputs to geodetic_to_ecef produce
   identical outputs, so ΔECEF = 0 exactly)**

2. **Pure up offset:** Same lat/lon as origin, height + 1000 m.
   Expected: east = 0, north = 0, up = 1000.0.
   **(Mathematically exact: ΔECEF = 1000 × Û, and Û · Û = 1.
   In IEEE 754: exact to ~1.4 nm due to ECEF subtraction ULP.)**

3. **Small east offset:** Point 0.001° east of origin at equator/prime
   meridian, h = 0. Expected: east ≈ 111.319 m, north ≈ 0,
   up ≈ −0.00097 m (≈ −0.97 mm). Verified against PROJ topocentric:
   the curvature departure d²/(2R) at 111 m is not negligible — it is
   ≈ 0.97 mm. Test tolerance must accommodate this non-zero Up value.
   **(Note: at 1° offset, up ≈ −971 m from curvature — large offsets
   must not use the "up ≈ 0" approximation.)**

4. **Small north offset:** Point 0.001° north of origin at equator/prime
   meridian, h = 0. Expected: east ≈ 0, north ≈ 110.574 m,
   up ≈ −0.00096 m (≈ −0.96 mm). As with the east offset, the Up
   component is non-zero due to Earth curvature. Tests must not assume
   Up = 0 for any horizontal displacement.

5. **Frame at equator/prime meridian (0°, 0°):** Simplified rotation
   matrix (sinφ₀ = 0, cosφ₀ = 1, sinλ₀ = 0, cosλ₀ = 1):
   R = │ 0  1  0 │ — allows manual verification of each component.
       │ 0  0  1 │
       │ 1  0  0 │

6. **Frame at 90°E:** cosλ₀ = 0, sinλ₀ = 1 — another simplified
   rotation matrix for manual verification.

7. **Frame at north pole (φ₀ = 90°, λ₀ = 0°):** R has known closed
   form (Section 5.1). Verify the matrix is orthonormal and produces
   the expected ENU for a nearby equatorial point.

8. **Quadrant consistency:** Points in all four quadrants relative to
   origin produce correct east/north signs.

9. **Symmetry:** Points at equal angular offsets N/S/E/W from origin
   produce symmetric east/north magnitudes (to within curvature
   corrections for the NS pair).

### 8.4 Tolerance Specification

| Conversion | Metric | Tolerance | Classification |
|------------|--------|-----------|---------------|
| ECEF → ENU (vs PROJ topocentric) | Position | 1 × 10⁻⁶ m | **(P)** |
| ENU → ECEF (vs direct ECEF) | Position | 1 × 10⁻⁶ m | **(P)** |
| Geodetic → ENU (vs PROJ) | Position | 1 × 10⁻⁵ m | **(P)** |
| ENU → Geodetic (vs direct geodetic) | Latitude | 1 × 10⁻¹⁰° | **(P)** |
| ENU → Geodetic (vs direct geodetic) | Height | 1 × 10⁻⁵ m | **(P)** |
| Round-trip geodetic→ENU→geodetic | Latitude | 1 × 10⁻¹² ° | **(P)** |
| Round-trip geodetic→ENU→geodetic | Height | 1 × 10⁻⁷ m | **(P)** |
| Round-trip ECEF→ENU→ECEF | Position | 1 × 10⁻⁹ m | **(P)** |

All tolerances are **(P)** — proposed acceptance values based on
theoretical analysis. They will be validated against empirical
measurements during implementation. If measured errors significantly
exceed these tolerances, the cause must be investigated before
acceptance. If measured errors are significantly below, tolerances
should be tightened to provide meaningful regression detection (as was
done for Phase 2.2 altitude-stratified tolerances).

### 8.5 Test Infrastructure

| Component | Purpose |
|-----------|---------|
| `coordinates_tests.blood` (extend) | Blood-native unit tests for ENUCoord, LocalFrame, edge cases |
| `test_coordinate_conversions.py` (extend) | Compiled-binary ENU verification against pyproj |
| `coord_query` CLI (extend) | Add `--enu` mode: `coord_query --enu <lat0> <lon0> <h0> <lat> <lon> <h>` |
| `scripts/test.sh` (no change) | Already runs all test suites |

### 8.6 Validation Methodology

1. **Blood-native tests** verify internal consistency: constructor
   round-trips, origin identity, axis orthogonality, frame accessor
   correctness, invalid input rejection.

2. **Python tests** verify the compiled binary output against pyproj.
   The test calls `coord_query --enu ...` and parses stdout, comparing
   against PROJ topocentric reference values. This tests the actual
   deployed code path, not a reimplementation.

3. **Cross-validation** checks that different conversion paths produce
   the same result: geodetic→ENU vs geodetic→ECEF→ENU, and
   ENU→geodetic vs ENU→ECEF→geodetic.

---

## 9. Hardware and Toolchain Compatibility

### 9.1 Blood Toolchain (0.0.23)

All new code is pure f64 math with no I/O, no FFI, and no new
dependencies. The implementation uses only:

- `std.f64.sin`, `std.f64.cos`, `std.f64.sqrt`, `std.f64.atan2` —
  already used in coordinates.blood
- `std.f64.abs`, `std.f64.is_finite` — already used in validation
- Struct construction, field access, `@derive(Copy)` — standard Blood

No new Blood language features or library functions are required.
No `needs { }` capabilities are required (pure math, no I/O, no GPU).

### 9.2 Development Machine

| Resource | Impact |
|----------|--------|
| CPU (i7-7700HQ) | No impact — pure math, microsecond-scale |
| RAM (16 GB) | No impact — LocalFrame is 80 bytes |
| GPU (HD 630 / GTX 1050M) | No impact — Phase 2.3 has no GPU code |
| Disk | ~200 lines of Blood, ~300 lines of Python tests |

### 9.3 Rendering Architecture

Phase 2.3 does not touch the rendering pipeline:

- No new shaders
- No new uniforms
- No mesh generation changes
- No camera changes
- `coordinates.blood` has no `needs { raylib.Backend }` — this remains true

The `coord_query` headless binary will be extended with ENU mode.
It uses `needs { std.sys.Host }` for stdin/stdout — no GPU required.

### 9.4 Dependency Analysis

| Dependency | Status |
|------------|--------|
| raylib | Not used by any new code |
| std.sys.Fs | Not used by any new code |
| std.f64 | Already a dependency (math functions) |
| pyproj (test-time only) | Already installed for Phase 2.2 tests |
| PROJ (runtime) | Not introduced — all conversions are native Blood |

---

## 10. Proposed Changes

### 10.1 File Changes

| File | Change | Lines (est.) |
|------|--------|-------------|
| `engine/coordinates.blood` | Add ENUCoord, LocalFrame, 6 conversion functions, 4 checked variants, accessors, formatting | +150–200 |
| `engine/coordinates_tests.blood` | Add ENU unit tests (origin identity, axis tests, edge cases, invalid inputs) | +100–150 |
| `examples/coord_query/main.blood` | Add `--enu` CLI mode | +40–60 |
| `test_coordinate_conversions.py` | Add ENU validation suite against pyproj topocentric | +150–200 |
| `docs/V0_2_DEVELOPMENT_PLAN.md` | Mark Phase 2.3 as COMPLETE | ~5 |
| `ARCHITECTURE.md` | Add ENU to coordinate systems table | ~15 |
| `COORDINATE_DESIGN.md` | Add Phase B.2 (ENU) section | ~30 |
| `ACCURACY.md` | Add ENU precision section | ~20 |

**Estimated total: +500–700 lines across 8 files.**

### 10.2 Files NOT Changed

| File | Reason |
|------|--------|
| `engine/terrain.blood` | No rendering changes in Phase 2.3 |
| `engine/rendering.blood` | No shader changes |
| `engine/camera.blood` | No camera changes |
| `engine/geospatial.blood` | ENU lives in coordinates.blood |
| `shaders/*` | No GPU changes |
| `examples/nepal_viewer/*` | Viewer is not modified |
| `examples/hello_terrain/*` | Synthetic demo is not modified |
| `README.md` | No promotional changes |

---

## 11. Risks

### 11.1 Technical Risks

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| pyproj `+proj=topocentric` pipeline requires non-obvious configuration | Medium | Test suite delays | Prototype pipeline early; fall back to pure-Python rotation |
| Blood 0.0.23 struct field access limitation | Low | API design change | Use accessor functions (already the pattern) |
| Bowring inverse error amplified through ENU composition | Very low | Higher than expected ENU error | Theoretical bound: < 1 μm total; to be confirmed empirically |
| f32 seam mismatch in future multi-tile rendering | High (deferred) | Visible seam artifacts in Phase 2.4 | Phase 2.3 provides f64 path; Phase 2.4 must design seam resolution |

### 11.2 Process Risks

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| Scope creep into rendering changes | Medium | Schedule slip | Hard boundary: Phase 2.3 = types + conversions only |
| Over-engineering LocalFrame | Low | Unnecessary complexity | Start minimal; extend only when needed |
| Test count inflation without coverage gain | Low | False confidence | Each test point must cover a distinct code path or domain |

---

## 12. Acceptance Criteria

### 12.1 Functional

- [ ] `ENUCoord` and `LocalFrame` types compile and pass `blood check`
- [ ] `local_frame(origin)` correctly precomputes sin/cos and ECEF
- [ ] `geodetic_to_enu(origin, frame)` returns (0, 0, 0) exactly
- [ ] All 6 conversion functions produce correct results for Nepal terrain points
- [ ] Checked variants reject NaN, Inf, out-of-range, and polar origins (|lat| > 89.99°)
- [ ] `coord_query --enu` produces parseable output for all valid inputs

### 12.2 Numerical

- [ ] ECEF↔ENU round-trip error < 1 × 10⁻⁹ m (all test points) **(P)**
- [ ] Geodetic→ENU vs pyproj topocentric < 1 × 10⁻⁵ m (all test points) **(P)**
- [ ] Geodetic↔ENU round-trip lat error < 1 × 10⁻¹² degrees **(P)**
- [ ] Geodetic↔ENU round-trip height error < 1 × 10⁻⁷ m **(P)**

### 12.3 Regression

- [ ] All existing tests pass unchanged (`scripts/test.sh`)
- [ ] No modifications to existing conversion functions
- [ ] No modifications to terrain rendering or shaders
- [ ] No new runtime dependencies

### 12.4 Documentation

- [ ] ARCHITECTURE.md updated with ENU coordinate system entry
- [ ] COORDINATE_DESIGN.md updated with Phase B.2 section
- [ ] ACCURACY.md updated with ENU precision measurements (empirical, not theoretical)
- [ ] All new public functions have doc comments with axis conventions

---

## 13. Implementation Order

```
Phase 2.3 Implementation Steps (estimated: 3 sessions)

Step 0: Validate PROJ topocentric pipeline
  └── Prototype pyproj pipeline in Python, verify coordinate
      ordering and unit conventions, confirm round-trip works

Step 1: Types and core conversions
  ├── ENUCoord struct + accessors + format
  ├── LocalFrame struct + local_frame() constructor
  ├── ecef_to_enu() and enu_to_ecef()
  ├── geodetic_to_enu() and enu_to_geodetic()
  └── blood check

Step 2: Validation and edge cases
  ├── Checked variants (4 functions)
  ├── local_frame_checked() with polar rejection
  ├── Blood-native tests (coordinates_tests.blood)
  └── blood check + blood test

Step 3: External validation
  ├── coord_query --enu CLI extension
  ├── Python pyproj validation suite
  ├── Full test run (scripts/test.sh)
  └── Documentation updates

Step 4: Review and acceptance
  ├── Verify all acceptance criteria
  ├── Update ARCHITECTURE.md, COORDINATE_DESIGN.md, ACCURACY.md
  └── Update V0_2_DEVELOPMENT_PLAN.md status
```

---

## Appendix A: Rotation Matrix Derivation

The ENU rotation matrix is constructed from the unit vectors of the local
ENU basis expressed in ECEF coordinates.

The local **Up** direction at (φ₀, λ₀) is the outward ellipsoid normal:
```
Û = (cos(φ₀)cos(λ₀), cos(φ₀)sin(λ₀), sin(φ₀))
```

The local **North** direction (tangent to the meridian, toward the pole):
```
N̂ = (-sin(φ₀)cos(λ₀), -sin(φ₀)sin(λ₀), cos(φ₀))
```

The local **East** direction (tangent to the parallel, toward increasing λ):
```
Ê = (-sin(λ₀), cos(λ₀), 0)
```

These three vectors are orthonormal by construction:
- |Ê| = sin²λ₀ + cos²λ₀ = 1  ✓
- |N̂| = sin²φ₀(cos²λ₀ + sin²λ₀) + cos²φ₀ = 1  ✓
- |Û| = cos²φ₀(cos²λ₀ + sin²λ₀) + sin²φ₀ = 1  ✓
- Ê · N̂ = sin(λ₀)sin(φ₀)cos(λ₀) − cos(λ₀)sin(φ₀)sin(λ₀) = 0  ✓
- Ê · Û = −sin(λ₀)cos(φ₀)cos(λ₀) + cos(λ₀)cos(φ₀)sin(λ₀) = 0  ✓
- N̂ · Û = −sin(φ₀)cos²(φ₀)(cos²λ₀+sin²λ₀) + cos(φ₀)sin(φ₀) = 0  ✓

Handedness check:
Ê × N̂ = (cos(λ₀)cos(φ₀), sin(λ₀)cos(φ₀), sin(φ₀)) = Û  ✓

The rows of R_enu are Ê, N̂, Û:
```
R_enu = │ Ê │ = │ -sin(λ₀)        cos(λ₀)         0      │
        │ N̂ │   │ -sin(φ₀)cos(λ₀) -sin(φ₀)sin(λ₀)  cos(φ₀)│
        │ Û │   │  cos(φ₀)cos(λ₀)  cos(φ₀)sin(λ₀)  sin(φ₀)│
```

Reference: Torge & Müller (2012), Geodesy, 4th ed., §4.2.3.
ESA Navipedia, "Transformations between ECEF and ENU coordinates."
Karney, C.F.F., GeographicLib documentation, "Local cartesian coordinates."

---

## Appendix B: Glossary

| Term | Definition |
|------|-----------|
| ECEF | Earth-Centered Earth-Fixed Cartesian coordinate system |
| ENU | East-North-Up local tangent plane coordinate system |
| Ellipsoidal height | Height above the WGS84 reference ellipsoid (not sea level) |
| Evolute | Envelope of normals to the ellipsoid; a small astroid curve near Earth's center |
| Geodetic latitude | Angle between the ellipsoid normal and the equatorial plane |
| Geoid | Equipotential surface of Earth's gravity field (≈ mean sea level) |
| LocalFrame | Engine type that anchors an ENU plane at a geodetic origin |
| M(φ) | Meridional radius of curvature: a(1−e²)/(1−e²sin²φ)^(3/2) |
| N(φ) | Prime vertical radius of curvature: a/(1−e²sin²φ)^(1/2) |
| Orthometric height | Height above the geoid (≈ height above sea level) |
| Tangent plane | Plane touching the ellipsoid at a single point; the ENU plane |
| WGS84 | World Geodetic System 1984; the reference ellipsoid and datum |

---

## Appendix C: References

1. Bowring, B.R. (1976). "Transformation from spatial to geographical
   coordinates." Survey Review 23(181):323-327.
2. Bowring, B.R. (1985). "The accuracy of geodetic latitude and height
   equations." Survey Review 28(218):202-206.
3. Torge, W. & Müller, J. (2012). Geodesy, 4th edition. De Gruyter. §4.2.
4. Karney, C.F.F. (2011). "Geodesics on an ellipsoid of revolution."
   GeographicLib technical report.
5. Lemoine, F.G. et al. (1998). "The Development of the Joint NASA GSFC
   and NIMA Geopotential Model EGM96." NASA/TP-1998-206861.
6. ESA Navipedia. "Transformations between ECEF and ENU coordinates."
   https://gssc.esa.int/navipedia/
7. PROJ documentation. "Topocentric conversion."
   https://proj.org/operations/conversions/topocentric.html
8. NIMA (2000). "Department of Defense World Geodetic System 1984."
   TR8350.2, 3rd edition.
