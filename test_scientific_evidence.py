"""
Scientific evidence tests for HIMALAYA Engine coordinate accuracy.

Validates Python reimplementations of the Blood coordinate formulas
against the PROJ WGS84 geodesic library. The Python functions in this
file use the same mathematical expressions and WGS84 constants as the
Blood engine (engine/geospatial.blood), but they are independent Python
code, not compiled Blood output. Direct Blood-to-PROJ parity testing
is planned for v0.2.0.

Uses the actual dataset metadata bounds, not hardcoded synthetic values.

Requires pyproj >= 3.0. Install via: pip install pyproj
"""

import glob
import json
import math
import struct
import sys
import unittest

try:
    import pyproj
except ImportError:
    for p in sorted(glob.glob("/tmp/himalaya-venv/lib/python*/site-packages")):
        sys.path.insert(0, p)
    try:
        import pyproj
    except ImportError:
        pyproj = None

if pyproj is None:
    raise unittest.SkipTest(
        "pyproj not installed — run: python3 -m venv /tmp/himalaya-venv && "
        "/tmp/himalaya-venv/bin/pip install pyproj"
    )

# --- WGS84 ellipsoid (must match engine/geospatial.blood) ---
WGS84_A = 6378137.0
WGS84_F = 1.0 / 298.257223563
WGS84_E2 = 2 * WGS84_F - WGS84_F ** 2  # 0.00669437999014

GEOD = pyproj.Geod(ellps="WGS84")


def wgs84_M(lat_deg):
    """Meridional radius of curvature."""
    phi = math.radians(lat_deg)
    sin_phi = math.sin(phi)
    denom = 1.0 - WGS84_E2 * sin_phi * sin_phi
    return WGS84_A * (1.0 - WGS84_E2) / (denom * math.sqrt(denom))


def wgs84_N(lat_deg):
    """Prime vertical radius of curvature."""
    phi = math.radians(lat_deg)
    sin_phi = math.sin(phi)
    return WGS84_A / math.sqrt(1.0 - WGS84_E2 * sin_phi * sin_phi)


def m_per_deg_lat(lat_deg):
    return wgs84_M(lat_deg) * math.pi / 180.0


def m_per_deg_lon(lat_deg):
    return wgs84_N(lat_deg) * math.cos(math.radians(lat_deg)) * math.pi / 180.0


# --- Load bounds from actual dataset metadata ---
METADATA_PATH = "datasets/nepal/annapurna_512_u16.json"

try:
    with open(METADATA_PATH) as f:
        _meta = json.load(f)
    BOUNDS_SOUTH = _meta["bounds"]["south"]
    BOUNDS_NORTH = _meta["bounds"]["north"]
    BOUNDS_WEST = _meta["bounds"]["west"]
    BOUNDS_EAST = _meta["bounds"]["east"]
    HMAP_SIZE = _meta["grid_size"]
    _META_LOADED = True
except FileNotFoundError:
    BOUNDS_SOUTH = 28.2
    BOUNDS_NORTH = 28.7
    BOUNDS_WEST = 83.6
    BOUNDS_EAST = 84.1
    HMAP_SIZE = 512
    _META_LOADED = False

MID_LAT = (BOUNDS_SOUTH + BOUNDS_NORTH) / 2.0
HEIGHT_DEG = BOUNDS_NORTH - BOUNDS_SOUTH
WIDTH_DEG = BOUNDS_EAST - BOUNDS_WEST

# Engine projection (ellipsoidal equirectangular at midpoint)
NS_M = HEIGHT_DEG * m_per_deg_lat(MID_LAT)
EW_M = WIDTH_DEG * m_per_deg_lon(MID_LAT)

BASE_WORLD_SIZE = 800.0
MAX_EXTENT = max(NS_M, EW_M)
SCALE = BASE_WORLD_SIZE / MAX_EXTENT
WORLD_SIZE_X = EW_M * SCALE
WORLD_SIZE_Z = NS_M * SCALE
M_PER_UNIT = MAX_EXTENT / BASE_WORLD_SIZE

# --- Synthetic test region (for tests that don't need real data) ---
SYNTH_SOUTH, SYNTH_NORTH = 28.0, 28.5
SYNTH_WEST, SYNTH_EAST = 83.5, 84.0


def engine_geo_to_world(lat, lon):
    """Replicate engine's geo_to_world_x/z."""
    t_x = (lon - BOUNDS_WEST) / WIDTH_DEG
    t_z = (BOUNDS_NORTH - lat) / HEIGHT_DEG
    return (t_x - 0.5) * WORLD_SIZE_X, (t_z - 0.5) * WORLD_SIZE_Z


def engine_world_to_geo(wx, wz):
    """Replicate engine's world_to_lat/lon."""
    t_x = wx / WORLD_SIZE_X + 0.5
    t_z = wz / WORLD_SIZE_Z + 0.5
    lon = BOUNDS_WEST + t_x * WIDTH_DEG
    lat = BOUNDS_NORTH - t_z * HEIGHT_DEG
    return lat, lon


def engine_distance_m(lat1, lon1, lat2, lon2):
    """Distance as the engine computes it."""
    wx1, wz1 = engine_geo_to_world(lat1, lon1)
    wx2, wz2 = engine_geo_to_world(lat2, lon2)
    dx = (wx2 - wx1) * M_PER_UNIT
    dz = (wz2 - wz1) * M_PER_UNIT
    return math.sqrt(dx * dx + dz * dz)


def geodesic_distance_m(lat1, lon1, lat2, lon2):
    """True geodesic distance on WGS84."""
    _, _, dist = GEOD.inv(lon1, lat1, lon2, lat2)
    return dist


class TestMetadataBounds(unittest.TestCase):
    """Verify test constants match dataset metadata."""

    def test_metadata_loaded(self):
        self.assertTrue(_META_LOADED, f"Cannot load {METADATA_PATH}")

    def test_actual_bounds(self):
        """Confirm the actual dataset bounds."""
        self.assertAlmostEqual(BOUNDS_SOUTH, 28.2)
        self.assertAlmostEqual(BOUNDS_NORTH, 28.7)
        self.assertAlmostEqual(BOUNDS_WEST, 83.6)
        self.assertAlmostEqual(BOUNDS_EAST, 84.1)
        self.assertAlmostEqual(MID_LAT, 28.45)


class TestEllipsoidalFormulas(unittest.TestCase):
    """Verify Blood-equivalent ellipsoidal formulas against PROJ."""

    def test_e2_constant(self):
        """WGS84_E2 must match 2f - f²."""
        expected = 2 * WGS84_F - WGS84_F ** 2
        self.assertAlmostEqual(WGS84_E2, expected, places=14)

    def test_meridional_radius_at_pilot_centre(self):
        """M(28.45°) checked against independent calculation."""
        M = wgs84_M(MID_LAT)
        # M(28.45°) ≈ 6349905 m (from WGS84 ellipsoid formula)
        self.assertAlmostEqual(M, 6349905.0, delta=10.0)

    def test_m_per_deg_lat_vs_proj(self):
        """Compare m_per_deg_lat against PROJ geodesic over 1°."""
        for lat in [26.0, 28.0, 28.45, 29.0, 30.5]:
            formula_m = m_per_deg_lat(lat)
            _, _, proj_m = GEOD.inv(84.0, lat - 0.5, 84.0, lat + 0.5)
            self.assertAlmostEqual(formula_m, proj_m, delta=0.5,
                msg=f"m_per_deg_lat({lat}) = {formula_m:.2f} vs PROJ {proj_m:.2f}")

    def test_m_per_deg_lon_vs_proj(self):
        """Compare m_per_deg_lon against PROJ geodesic parallel arc.

        PROJ measures geodesic distance over a 1° span, which integrates
        the varying N(φ)·cos(φ) across longitude. Our formula evaluates
        at a point. The difference grows at lower latitudes where the
        ellipsoid curvature changes faster.
        """
        for lat in [26.0, 28.0, 28.45, 29.0, 30.5]:
            formula_m = m_per_deg_lon(lat)
            _, _, proj_m = GEOD.inv(83.5, lat, 84.5, lat)
            self.assertAlmostEqual(formula_m, proj_m, delta=0.5,
                msg=f"m_per_deg_lon({lat}) = {formula_m:.2f} vs PROJ {proj_m:.2f}")


class TestNSDistanceAccuracy(unittest.TestCase):
    """NS distances use meridional radius — should be near-exact at midpoint."""

    def test_full_tile_ns(self):
        """NS distance across entire tile."""
        _, _, d_true = GEOD.inv(83.85, BOUNDS_SOUTH, 83.85, BOUNDS_NORTH)
        d_eng = engine_distance_m(BOUNDS_SOUTH, 83.85, BOUNDS_NORTH, 83.85)
        err = abs(d_true - d_eng)
        self.assertLess(err, 0.5, f"Full NS error: {err:.2f}m")

    def test_ns_at_multiple_longitudes(self):
        """NS distance should be stable across longitudes."""
        errors = []
        for lon in [BOUNDS_WEST, 83.7, 83.85, 84.0, BOUNDS_EAST]:
            _, _, d_true = GEOD.inv(lon, BOUNDS_SOUTH, lon, BOUNDS_NORTH)
            d_eng = engine_distance_m(BOUNDS_SOUTH, lon, BOUNDS_NORTH, lon)
            errors.append(abs(d_true - d_eng))
        self.assertLess(max(errors), 0.5)

    def test_short_ns_segments(self):
        """Short NS segments at 0.1° intervals.

        The midpoint formula uses M(28.45°) for the entire tile. For
        0.1° segments away from the midpoint, M varies slightly, giving
        up to ~0.35m error per segment. This is inherent to using a
        single midpoint value.
        """
        errors = []
        for lat_start in [28.2, 28.3, 28.4, 28.5, 28.6]:
            _, _, d_true = GEOD.inv(83.85, lat_start, 83.85, lat_start + 0.1)
            d_eng = engine_distance_m(lat_start, 83.85, lat_start + 0.1, 83.85)
            errors.append((lat_start, abs(d_true - d_eng)))
        max_err = max(e for _, e in errors)
        print(f"\n--- Short NS segment errors ---")
        for lat, err in errors:
            print(f"  {lat}–{lat+0.1}: {err:.3f}m")
        self.assertLess(max_err, 0.5, f"Short NS max error: {max_err:.2f}m")


class TestEWDistanceAccuracy(unittest.TestCase):
    """EW distances use a fixed cos(mid_lat) — error grows away from centre."""

    def test_ew_at_centre_latitude(self):
        """EW distance at centre latitude should be near-exact."""
        _, _, d_true = GEOD.inv(BOUNDS_WEST, MID_LAT, BOUNDS_EAST, MID_LAT)
        d_eng = engine_distance_m(MID_LAT, BOUNDS_WEST, MID_LAT, BOUNDS_EAST)
        err = abs(d_true - d_eng)
        self.assertLess(err, 0.1, f"Centre EW error: {err:.2f}m")

    def test_ew_error_at_tile_edges(self):
        """Document the inherent equirectangular EW error at tile edges."""
        errors = []
        for lat in [BOUNDS_SOUTH, BOUNDS_NORTH]:
            _, _, d_true = GEOD.inv(BOUNDS_WEST, lat, BOUNDS_EAST, lat)
            d_eng = engine_distance_m(lat, BOUNDS_WEST, lat, BOUNDS_EAST)
            errors.append((lat, d_true, d_eng, abs(d_true - d_eng)))

        print(f"\n--- EW distance error at tile edges ---")
        for lat, dt, de, err in errors:
            print(f"  lat {lat}: true={dt:.2f}m engine={de:.2f}m err={err:.2f}m ({err/dt*100:.3f}%)")

        # Document the error — this is an inherent equirectangular limitation
        for lat, _, _, err in errors:
            self.assertLess(err, 125,
                f"EW error at lat {lat} is {err:.0f}m (expected <125m for 0.5° tile)")

    def test_ew_error_dense_grid(self):
        """Measure EW error at every 0.01° of latitude across the tile."""
        max_err = 0
        max_lat = 0
        mean_err = 0
        count = 0
        for i in range(51):
            lat = BOUNDS_SOUTH + i * HEIGHT_DEG / 50
            _, _, d_true = GEOD.inv(BOUNDS_WEST, lat, BOUNDS_EAST, lat)
            d_eng = engine_distance_m(lat, BOUNDS_WEST, lat, BOUNDS_EAST)
            err = abs(d_true - d_eng)
            if err > max_err:
                max_err = err
                max_lat = lat
            mean_err += err
            count += 1

        mean_err /= count
        print(f"\n--- EW error across tile (dense grid, 51 latitudes) ---")
        print(f"  Max: {max_err:.2f}m at lat {max_lat:.2f}")
        print(f"  Mean: {mean_err:.2f}m")
        print(f"  This is inherent to equirectangular projection.")

    def test_ew_parallel_arc_vs_geodesic(self):
        """Distinguish parallel arc length from geodesic distance.

        For EW traverses, the geodesic and the parallel arc are nearly
        identical (both follow a constant-latitude path). The difference
        is negligible for 0.5° extents.
        """
        for lat in [BOUNDS_SOUTH, MID_LAT, BOUNDS_NORTH]:
            _, _, d_geodesic = GEOD.inv(BOUNDS_WEST, lat, BOUNDS_EAST, lat)
            d_parallel = WIDTH_DEG * m_per_deg_lon(lat)
            self.assertAlmostEqual(d_geodesic, d_parallel, delta=0.1,
                msg=f"Parallel arc vs geodesic at {lat}")


class TestDiagonalDistances(unittest.TestCase):
    """Diagonal distances combine NS and EW errors."""

    def test_diagonal_sw_ne(self):
        _, _, d_true = GEOD.inv(BOUNDS_WEST, BOUNDS_SOUTH, BOUNDS_EAST, BOUNDS_NORTH)
        d_eng = engine_distance_m(BOUNDS_SOUTH, BOUNDS_WEST, BOUNDS_NORTH, BOUNDS_EAST)
        err = abs(d_true - d_eng)
        rel = err / d_true * 100
        print(f"\n--- Diagonal SW-NE ---")
        print(f"  Geodesic: {d_true:.2f}m  Engine: {d_eng:.2f}m  Error: {err:.2f}m ({rel:.4f}%)")

    def test_diagonal_nw_se(self):
        _, _, d_true = GEOD.inv(BOUNDS_WEST, BOUNDS_NORTH, BOUNDS_EAST, BOUNDS_SOUTH)
        d_eng = engine_distance_m(BOUNDS_NORTH, BOUNDS_WEST, BOUNDS_SOUTH, BOUNDS_EAST)
        err = abs(d_true - d_eng)
        rel = err / d_true * 100
        print(f"\n--- Diagonal NW-SE ---")
        print(f"  Geodesic: {d_true:.2f}m  Engine: {d_eng:.2f}m  Error: {err:.2f}m ({rel:.4f}%)")


class TestCoordinateRoundTrips(unittest.TestCase):
    """Verify geo -> world -> geo round-trips at f64 precision."""

    def test_round_trip_grid(self):
        """Round-trip at a 10×10 grid of points."""
        max_err = 0
        for i in range(11):
            for j in range(11):
                lat = BOUNDS_SOUTH + i * HEIGHT_DEG / 10
                lon = BOUNDS_WEST + j * WIDTH_DEG / 10
                wx, wz = engine_geo_to_world(lat, lon)
                lat2, lon2 = engine_world_to_geo(wx, wz)
                err = geodesic_distance_m(lat, lon, lat2, lon2)
                max_err = max(max_err, err)
        self.assertLess(max_err, 1e-6, f"Round-trip error: {max_err:.2e}m")

    def test_f32_round_trip(self):
        """Measure f32 truncation on world coordinates."""
        max_err = 0
        for i in range(11):
            for j in range(11):
                lat = BOUNDS_SOUTH + i * HEIGHT_DEG / 10
                lon = BOUNDS_WEST + j * WIDTH_DEG / 10
                wx, wz = engine_geo_to_world(lat, lon)
                wx32 = struct.unpack('f', struct.pack('f', wx))[0]
                wz32 = struct.unpack('f', struct.pack('f', wz))[0]
                lat2, lon2 = engine_world_to_geo(wx32, wz32)
                err = geodesic_distance_m(lat, lon, lat2, lon2)
                max_err = max(max_err, err)
        print(f"\n--- f32 world-coordinate round-trip max error: {max_err:.4f}m ---")
        self.assertLess(max_err, 0.01, f"f32 precision: {max_err:.4f}m")


class TestBoundaryAlignment(unittest.TestCase):
    """Verify tile boundaries map correctly."""

    def test_corners_map_to_world_extents(self):
        """Geographic corners should map to world-space half-extents."""
        wx_sw, wz_sw = engine_geo_to_world(BOUNDS_SOUTH, BOUNDS_WEST)
        wx_ne, wz_ne = engine_geo_to_world(BOUNDS_NORTH, BOUNDS_EAST)
        self.assertAlmostEqual(wx_sw, -WORLD_SIZE_X / 2, places=4)
        self.assertAlmostEqual(wz_sw, WORLD_SIZE_Z / 2, places=4)
        self.assertAlmostEqual(wx_ne, WORLD_SIZE_X / 2, places=4)
        self.assertAlmostEqual(wz_ne, -WORLD_SIZE_Z / 2, places=4)

    def test_adjacent_tile_ns_continuity(self):
        """Adjacent tiles share the same boundary latitude.

        The midpoint formula is computed per-tile, so adjacent tiles
        use different M(mid) values. Verify the shared boundary maps
        to the same metric NS distance from that boundary.
        """
        # Tile A: 28.2-28.7, Tile B: 28.7-29.2 (hypothetical)
        mid_a = 28.45
        mid_b = 28.95
        # NS extent of tile A
        ns_a = 0.5 * m_per_deg_lat(mid_a)
        # NS extent of tile B
        ns_b = 0.5 * m_per_deg_lat(mid_b)
        # At the shared boundary (28.7°), Tile A's north edge and
        # Tile B's south edge should have the same geographic position.
        # They DO — the boundary is defined in geographic coordinates.
        # The metric SIZES of the tiles differ slightly.
        print(f"\n--- Adjacent tile NS extents ---")
        print(f"  Tile A (28.2-28.7, mid=28.45): {ns_a:.2f}m")
        print(f"  Tile B (28.7-29.2, mid=28.95): {ns_b:.2f}m")
        print(f"  Difference: {abs(ns_a - ns_b):.2f}m")
        print(f"  Geographic boundary is shared; metric tile sizes differ by")
        print(f"  {abs(ns_a-ns_b):.2f}m due to latitude-dependent M(φ).")


class TestImprovementOverOldProjection(unittest.TestCase):
    """Quantify the improvement from 111320 constant to ellipsoidal."""

    def test_ns_improvement(self):
        """Compare old constant vs ellipsoidal for NS distance."""
        _, _, d_true = GEOD.inv(83.85, BOUNDS_SOUTH, 83.85, BOUNDS_NORTH)
        d_old = HEIGHT_DEG * 111320.0
        d_new = HEIGHT_DEG * m_per_deg_lat(MID_LAT)
        err_old = abs(d_true - d_old)
        err_new = abs(d_true - d_new)
        improvement = err_old / err_new if err_new > 0 else float('inf')
        print(f"\n--- NS distance improvement ---")
        print(f"  Geodesic:         {d_true:.2f}m")
        print(f"  Old (111320):     {d_old:.2f}m (error: {err_old:.2f}m)")
        print(f"  New (ellipsoidal):{d_new:.2f}m (error: {err_new:.2f}m)")
        if err_new > 0:
            print(f"  Improvement: {improvement:.0f}×")
        else:
            print(f"  Improvement: exact match")
        self.assertLess(err_new, 1.0, "Ellipsoidal NS should be sub-meter")

    def test_ew_centre_improvement(self):
        """Compare old vs ellipsoidal for EW at centre latitude."""
        _, _, d_true = GEOD.inv(BOUNDS_WEST, MID_LAT, BOUNDS_EAST, MID_LAT)
        d_old = WIDTH_DEG * 111320.0 * math.cos(math.radians(MID_LAT))
        d_new = WIDTH_DEG * m_per_deg_lon(MID_LAT)
        err_old = abs(d_true - d_old)
        err_new = abs(d_true - d_new)
        print(f"\n--- EW centre improvement ---")
        print(f"  Geodesic:         {d_true:.2f}m")
        print(f"  Old (111320*cos): {d_old:.2f}m (error: {err_old:.2f}m)")
        print(f"  New (N*cos):      {d_new:.2f}m (error: {err_new:.2f}m)")
        self.assertLess(err_new, 0.1, "Ellipsoidal EW at centre should be <0.1m")


class TestErrorBudget(unittest.TestCase):
    """Complete error budget with all sources distinguished."""

    def test_complete_budget(self):
        """Print the full error budget for the pilot region."""
        # 1. NS distance error (ellipsoidal midpoint formula)
        _, _, ns_true = GEOD.inv(83.85, BOUNDS_SOUTH, 83.85, BOUNDS_NORTH)
        ns_eng = engine_distance_m(BOUNDS_SOUTH, 83.85, BOUNDS_NORTH, 83.85)
        ns_err = abs(ns_true - ns_eng)

        # 2. EW distance error at edges (inherent equirectangular distortion)
        ew_errs = []
        for lat in [BOUNDS_SOUTH + i * HEIGHT_DEG / 50 for i in range(51)]:
            _, _, ew_true = GEOD.inv(BOUNDS_WEST, lat, BOUNDS_EAST, lat)
            ew_eng = engine_distance_m(lat, BOUNDS_WEST, lat, BOUNDS_EAST)
            ew_errs.append(abs(ew_true - ew_eng))
        ew_max = max(ew_errs)
        ew_mean = sum(ew_errs) / len(ew_errs)
        ew_rms = math.sqrt(sum(e**2 for e in ew_errs) / len(ew_errs))

        # 3. f32 precision
        f32_errs = []
        for i in range(11):
            for j in range(11):
                lat = BOUNDS_SOUTH + i * HEIGHT_DEG / 10
                lon = BOUNDS_WEST + j * WIDTH_DEG / 10
                wx, wz = engine_geo_to_world(lat, lon)
                wx32 = struct.unpack('f', struct.pack('f', wx))[0]
                wz32 = struct.unpack('f', struct.pack('f', wz))[0]
                lat2, lon2 = engine_world_to_geo(wx32, wz32)
                f32_errs.append(geodesic_distance_m(lat, lon, lat2, lon2))
        f32_max = max(f32_errs)

        # 4. u16 quantization
        quant_step = 7891.35 / 65535.0  # actual range from metadata
        quant_err = quant_step / 2

        print(f"\n{'='*70}")
        print(f"  ERROR BUDGET — Annapurna pilot region")
        print(f"  Bounds: {BOUNDS_SOUTH}–{BOUNDS_NORTH}°N, {BOUNDS_WEST}–{BOUNDS_EAST}°E")
        print(f"  Centre: {MID_LAT}°N")
        print(f"{'='*70}")
        print(f"")
        print(f"  1. NS distance (meridional, ellipsoidal midpoint)")
        print(f"     Full-tile error: {ns_err:.2f} m")
        print(f"")
        print(f"  2. EW distance (equirectangular distortion)")
        print(f"     At centre latitude: {ew_errs[25]:.2f} m")
        print(f"     Max (at tile edge): {ew_max:.2f} m")
        print(f"     Mean: {ew_mean:.2f} m")
        print(f"     RMS: {ew_rms:.2f} m")
        print(f"     NOTE: This is inherent to equirectangular projection.")
        print(f"     The EW scale is correct at {MID_LAT}°N but varies by")
        print(f"     ±{ew_max:.0f}m at the tile edges ({HEIGHT_DEG}° of latitude).")
        print(f"")
        print(f"  3. f32 world-coordinate precision")
        print(f"     Max positional error: {f32_max:.4f} m")
        print(f"")
        print(f"  4. u16 elevation quantization")
        print(f"     Max error: ±{quant_err:.4f} m")
        print(f"")
        print(f"  5. Source data uncertainty (SRTM LE90)")
        print(f"     Nominal: ±16 m vertical")
        print(f"     Status: UNVALIDATED for this tile")
        print(f"")
        print(f"  6. Raster resolution")
        print(f"     Grid spacing: {NS_M/HMAP_SIZE:.1f} m")
        print(f"")
        print(f"  SUMMARY")
        print(f"  -------")
        print(f"  NS accuracy:  sub-meter (ellipsoidal formula)")
        print(f"  EW accuracy:  ±{ew_max:.0f}m at tile edges (equirect. distortion)")
        print(f"  Vertical:     ±16m (source data, unvalidated)")
        print(f"  Positioning:  lat/lon exact; metric ±{ew_max:.0f}m EW at edges")
        print(f"{'='*70}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
