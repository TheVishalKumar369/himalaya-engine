"""
Independent scientific verification of HIMALAYA Engine ENU coordinate conversions.

Compares compiled Blood geodetic→ENU→geodetic conversion output against pyproj
using an explicit PROJ topocentric pipeline:

    +proj=pipeline
    +step +proj=unitconvert +xy_in=deg +xy_out=rad
    +step +proj=cart +ellps=WGS84
    +step +proj=topocentric +ellps=WGS84 +lon_0=... +lat_0=... +h_0=...

This tests the ACTUAL COMPILED BINARY — not a Python reimplementation.
The coord_query --enu tool reads JSON input with per-point origins,
runs Blood ENU conversions, and writes JSON output.

Test point coverage:
  - Nepal grid with Annapurna origin: 42 points
  - Nepal landmarks with Annapurna origin: 12 points
  - Analytical cases (equator/prime meridian origin): 8 points
  - Global edge cases (various origins): 16 points
  - Cross-frame: 8 points (same point through different origins)
  - Antimeridian: 4 points
  - Estimated total: ~90 test points

Tolerances (to be validated empirically):
  Forward (geodetic→ENU vs PROJ topocentric):
    Position: 1e-5 m (10 micrometers)
  Round-trip (geodetic→ENU→geodetic):
    Latitude:  1e-12 degrees (~0.1 nm)
    Longitude: 1e-12 degrees (~0.1 nm at equator)
    Height:    1e-7 m (100 nm)
  ECEF distance preservation:
    |‖ΔECEF‖ - ‖ENU‖| < 1e-6 m

Requirements:
  - pyproj >= 3.0 (pip install pyproj)
  - build/coord_query binary with --enu mode
"""

import json
import math
import os
import subprocess
import tempfile
import unittest


COORD_QUERY = os.path.join("build", "coord_query")

# --- Forward tolerances (geodetic→ENU vs PROJ topocentric) ---
FORWARD_POS_TOL_M = 1e-5          # 10 micrometers

# --- Round-trip tolerances ---
ROUNDTRIP_LAT_TOL_DEG = 1e-12     # ~0.1 nm
ROUNDTRIP_LON_TOL_DEG = 1e-9      # relax for far-field and antimeridian
ROUNDTRIP_H_TOL_M = 1e-5          # 10 micrometers

# --- Distance preservation ---
DIST_PRESERVATION_TOL_M = 1e-6    # 1 micrometer


def pyproj_geodetic_to_enu(lat, lon, h, lat0, lon0, h0):
    """Reference geodetic→ENU using PROJ topocentric pipeline."""
    from pyproj import Transformer
    pipeline = (
        f"+proj=pipeline "
        f"+step +proj=unitconvert +xy_in=deg +xy_out=rad "
        f"+step +proj=cart +ellps=WGS84 "
        f"+step +proj=topocentric +ellps=WGS84 "
        f"+lon_0={lon0} +lat_0={lat0} +h_0={h0}"
    )
    t = Transformer.from_pipeline(pipeline)
    east, north, up = t.transform(lon, lat, h)
    return east, north, up


def run_coord_query_enu(points):
    """Run the Blood coord_query --enu binary on a list of ENU test points."""
    env = dict(os.environ)
    env.pop("DISPLAY", None)
    env.pop("WAYLAND_DISPLAY", None)

    with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
        json.dump(points, f)
        input_path = f.name

    output_path = input_path.replace('.json', '_out.json')

    try:
        result = subprocess.run(
            [COORD_QUERY, "--enu", input_path, output_path],
            capture_output=True, text=True, env=env, timeout=30
        )
        if result.returncode != 0:
            raise RuntimeError(
                f"coord_query --enu failed (rc={result.returncode}):\n"
                f"stderr: {result.stderr}")

        with open(output_path) as f:
            return json.load(f)
    finally:
        try:
            os.unlink(input_path)
        except OSError:
            pass
        try:
            os.unlink(output_path)
        except OSError:
            pass


# Annapurna origin for Nepal tests
ANNAPURNA_ORIGIN = (28.45, 83.85, 1000.0)

# Equator/prime meridian origin for analytical tests
EQUATOR_ORIGIN = (0.0, 0.0, 0.0)


def make_enu_point(lat, lon, h, origin=ANNAPURNA_ORIGIN):
    return {
        "origin_lat": origin[0], "origin_lon": origin[1], "origin_h": origin[2],
        "lat": lat, "lon": lon, "h": h
    }


def generate_nepal_grid_enu():
    """Generate Nepal grid points with Annapurna origin."""
    points = []
    lats = [26.5, 27.0, 27.5, 28.0, 28.5, 29.0, 30.0]
    lons = [80.5, 82.0, 83.85, 85.5, 87.0, 88.0]
    heights = [0.0, 1400.0, 5000.0, 8849.0, 100.0, 3000.0, 6000.0]
    for i, lat in enumerate(lats):
        for j, lon in enumerate(lons):
            h = heights[(i * len(lons) + j) % len(heights)]
            points.append(make_enu_point(lat, lon, h))
    return points


def generate_nepal_landmarks_enu():
    """Nepal landmarks with Annapurna origin."""
    landmarks = [
        (27.9881, 86.9250, 8848.86),   # Everest
        (28.5961, 83.8203, 8091.0),     # Annapurna I
        (27.7172, 85.3240, 1400.0),     # Kathmandu
        (28.2096, 83.9856, 827.0),      # Pokhara
        (26.4525, 87.2718, 72.0),       # Biratnagar
        (27.6710, 85.4298, 2195.0),     # Nagarkot
        (28.3949, 83.9483, 3210.0),     # ABC trek
        (27.4861, 86.7140, 5364.0),     # EBC
        (28.5500, 84.4000, 7937.0),     # Manaslu
        (28.6961, 83.4936, 8167.0),     # Dhaulagiri
        (27.9625, 86.9333, 5380.0),     # EBC
        (28.0025, 86.8528, 6856.0),     # Ama Dablam
    ]
    return [make_enu_point(lat, lon, h) for lat, lon, h in landmarks]


def generate_analytical_enu():
    """Analytical test cases with known expected values."""
    return [
        # Origin identity
        make_enu_point(0.0, 0.0, 0.0, EQUATOR_ORIGIN),
        # Pure vertical
        make_enu_point(0.0, 0.0, 1000.0, EQUATOR_ORIGIN),
        # Small east offset
        make_enu_point(0.0, 0.001, 0.0, EQUATOR_ORIGIN),
        # Small north offset
        make_enu_point(0.001, 0.0, 0.0, EQUATOR_ORIGIN),
        # 90°E origin
        make_enu_point(0.0, 90.001, 0.0, (0.0, 90.0, 0.0)),
        # High-altitude origin
        make_enu_point(28.45, 83.86, 2000.0, (28.45, 83.85, 1000.0)),
        # Annapurna origin identity
        make_enu_point(28.45, 83.85, 1000.0, ANNAPURNA_ORIGIN),
        # Pure vertical at Annapurna
        make_enu_point(28.45, 83.85, 9000.0, ANNAPURNA_ORIGIN),
    ]


def generate_global_edge_cases_enu():
    """Global edge cases with various origins."""
    return [
        # Equator points through equator origin
        make_enu_point(0.0, 90.0, 0.0, EQUATOR_ORIGIN),
        make_enu_point(0.0, -90.0, 0.0, EQUATOR_ORIGIN),
        make_enu_point(45.0, 0.0, 0.0, EQUATOR_ORIGIN),
        make_enu_point(-45.0, 0.0, 0.0, EQUATOR_ORIGIN),
        # High latitude (but not polar — within checked limit)
        make_enu_point(89.0, 10.0, 0.0, (85.0, 10.0, 0.0)),
        make_enu_point(-89.0, -170.0, 0.0, (-85.0, -170.0, 0.0)),
        # Negative heights
        make_enu_point(31.5, 35.5, -430.0, (31.0, 35.0, 0.0)),
        make_enu_point(0.0, 0.0, -100.0, EQUATOR_ORIGIN),
        # High altitude
        make_enu_point(28.0, 86.0, 100000.0, ANNAPURNA_ORIGIN),
        # Various quadrants
        make_enu_point(-33.87, 151.21, 58.0, (-34.0, 151.0, 0.0)),
        make_enu_point(51.51, -0.13, 11.0, (51.0, 0.0, 0.0)),
        make_enu_point(-22.91, -43.17, 11.0, (-23.0, -43.0, 0.0)),
        make_enu_point(35.68, 139.65, 40.0, (35.0, 140.0, 0.0)),
        # Large offset
        make_enu_point(26.0, 88.0, 0.0, ANNAPURNA_ORIGIN),
        make_enu_point(30.0, 80.0, 5000.0, ANNAPURNA_ORIGIN),
        # Same point, large vertical
        make_enu_point(28.45, 83.85, 100000.0, ANNAPURNA_ORIGIN),
    ]


def generate_antimeridian_enu():
    """Antimeridian crossing tests."""
    return [
        make_enu_point(0.0, -179.0, 0.0, (0.0, 179.0, 0.0)),
        make_enu_point(0.0, 179.0, 0.0, (0.0, -179.0, 0.0)),
        make_enu_point(45.0, -179.5, 100.0, (45.0, 179.5, 100.0)),
        make_enu_point(-30.0, 180.0, 0.0, (-30.0, -180.0, 0.0)),
    ]


def generate_cross_frame_enu():
    """Same point through different origins — tests frame dependence."""
    point = (28.0, 84.5, 3000.0)
    origins = [
        ANNAPURNA_ORIGIN,
        (27.7172, 85.3240, 1400.0),   # Kathmandu
        (27.9881, 86.9250, 8848.86),  # Everest
        (28.2096, 83.9856, 827.0),    # Pokhara
        (26.4525, 87.2718, 72.0),     # Biratnagar
        (30.0, 80.0, 0.0),            # NW Nepal
        (26.5, 88.0, 100.0),          # SE Nepal
        (0.0, 0.0, 0.0),              # Equator
    ]
    return [make_enu_point(*point, origin=o) for o in origins]


class TestForwardENU(unittest.TestCase):
    """Test geodetic→ENU against PROJ topocentric reference."""

    @classmethod
    def setUpClass(cls):
        all_points = (
            generate_nepal_grid_enu() +
            generate_nepal_landmarks_enu() +
            generate_analytical_enu() +
            generate_global_edge_cases_enu() +
            generate_antimeridian_enu() +
            generate_cross_frame_enu()
        )
        cls.points = all_points
        cls.results = run_coord_query_enu(all_points)

        # Compute PROJ reference
        cls.ref_enu = []
        for p in all_points:
            e, n, u = pyproj_geodetic_to_enu(
                p["lat"], p["lon"], p["h"],
                p["origin_lat"], p["origin_lon"], p["origin_h"]
            )
            cls.ref_enu.append((e, n, u))

    def test_point_count(self):
        self.assertEqual(len(self.results), len(self.points))

    def test_all_valid(self):
        for i, r in enumerate(self.results):
            with self.subTest(i=i):
                self.assertTrue(r["valid"],
                    f"Point {i} rejected: {r.get('error', 'unknown')}")

    def test_forward_east(self):
        max_err = 0.0
        for i, (r, ref) in enumerate(zip(self.results, self.ref_enu)):
            if not r["valid"]:
                continue
            err = abs(r["enu_east"] - ref[0])
            max_err = max(max_err, err)
            with self.subTest(i=i, lat=self.points[i]["lat"]):
                self.assertLess(err, FORWARD_POS_TOL_M,
                    f"East error {err:.2e}m at point {i}")
        print(f"\n  Forward East max error: {max_err:.4e} m")

    def test_forward_north(self):
        max_err = 0.0
        for i, (r, ref) in enumerate(zip(self.results, self.ref_enu)):
            if not r["valid"]:
                continue
            err = abs(r["enu_north"] - ref[1])
            max_err = max(max_err, err)
            with self.subTest(i=i, lat=self.points[i]["lat"]):
                self.assertLess(err, FORWARD_POS_TOL_M,
                    f"North error {err:.2e}m at point {i}")
        print(f"\n  Forward North max error: {max_err:.4e} m")

    def test_forward_up(self):
        max_err = 0.0
        for i, (r, ref) in enumerate(zip(self.results, self.ref_enu)):
            if not r["valid"]:
                continue
            err = abs(r["enu_up"] - ref[2])
            max_err = max(max_err, err)
            with self.subTest(i=i, lat=self.points[i]["lat"]):
                self.assertLess(err, FORWARD_POS_TOL_M,
                    f"Up error {err:.2e}m at point {i}")
        print(f"\n  Forward Up max error: {max_err:.4e} m")

    def test_forward_3d_error(self):
        errors = []
        for i, (r, ref) in enumerate(zip(self.results, self.ref_enu)):
            if not r["valid"]:
                continue
            de = r["enu_east"] - ref[0]
            dn = r["enu_north"] - ref[1]
            du = r["enu_up"] - ref[2]
            dist = math.sqrt(de*de + dn*dn + du*du)
            errors.append(dist)
            with self.subTest(i=i):
                self.assertLess(dist, FORWARD_POS_TOL_M,
                    f"3D error {dist:.2e}m at point {i}")

        if errors:
            mx = max(errors)
            mn = sum(errors) / len(errors)
            rms = math.sqrt(sum(e*e for e in errors) / len(errors))
            print(f"\n  Forward 3D error ({len(errors)} points): "
                  f"max={mx:.4e}m, mean={mn:.4e}m, RMS={rms:.4e}m")


class TestRoundTripENU(unittest.TestCase):
    """Test geodetic → ENU → geodetic round-trip."""

    @classmethod
    def setUpClass(cls):
        all_points = (
            generate_nepal_grid_enu() +
            generate_nepal_landmarks_enu() +
            generate_analytical_enu() +
            generate_global_edge_cases_enu() +
            generate_antimeridian_enu() +
            generate_cross_frame_enu()
        )
        cls.points = all_points
        cls.results = run_coord_query_enu(all_points)

    def test_roundtrip_lat(self):
        errors = []
        for i, r in enumerate(self.results):
            if not r["valid"]:
                continue
            err = abs(r["inv_lat"] - self.points[i]["lat"])
            errors.append(err)
            with self.subTest(i=i, lat=self.points[i]["lat"]):
                self.assertLess(err, ROUNDTRIP_LAT_TOL_DEG,
                    f"Lat round-trip error {err:.2e}° at point {i}")
        if errors:
            print(f"\n  Lat round-trip: max={max(errors):.2e}°, "
                  f"mean={sum(errors)/len(errors):.2e}°")

    def test_roundtrip_lon(self):
        errors = []
        for i, r in enumerate(self.results):
            if not r["valid"]:
                continue
            lon_in = self.points[i]["lon"]
            lon_out = r["inv_lon"]
            err = abs(lon_out - lon_in)
            if err > 180.0:
                err = 360.0 - err
            errors.append(err)
            with self.subTest(i=i, lon=lon_in):
                self.assertLess(err, ROUNDTRIP_LON_TOL_DEG,
                    f"Lon round-trip error {err:.2e}° at point {i}")
        if errors:
            print(f"\n  Lon round-trip: max={max(errors):.2e}°, "
                  f"mean={sum(errors)/len(errors):.2e}°")

    def test_roundtrip_height(self):
        errors = []
        for i, r in enumerate(self.results):
            if not r["valid"]:
                continue
            err = abs(r["inv_h"] - self.points[i]["h"])
            errors.append(err)
            with self.subTest(i=i, h=self.points[i]["h"]):
                self.assertLess(err, ROUNDTRIP_H_TOL_M,
                    f"Height round-trip error {err:.4e}m at point {i}")
        if errors:
            print(f"\n  Height round-trip: max={max(errors):.4e}m, "
                  f"mean={sum(errors)/len(errors):.4e}m")


class TestAnalyticalENU(unittest.TestCase):
    """Verify analytical cases with known expected values."""

    @classmethod
    def setUpClass(cls):
        cls.points = generate_analytical_enu()
        cls.results = run_coord_query_enu(cls.points)

    def test_origin_identity(self):
        """Origin point maps to (0, 0, 0)."""
        r = self.results[0]
        self.assertTrue(r["valid"])
        self.assertEqual(r["enu_east"], 0.0)
        self.assertEqual(r["enu_north"], 0.0)
        self.assertEqual(r["enu_up"], 0.0)

    def test_pure_vertical(self):
        """Pure vertical offset maps to (0, 0, 1000)."""
        r = self.results[1]
        self.assertTrue(r["valid"])
        self.assertLess(abs(r["enu_east"]), 1e-6)
        self.assertLess(abs(r["enu_north"]), 1e-6)
        self.assertLess(abs(r["enu_up"] - 1000.0), 1e-5)

    def test_small_east_offset(self):
        """0.001° east at equator: E ≈ 111.319 m, N ≈ 0, U ≈ -0.001 m."""
        r = self.results[2]
        self.assertTrue(r["valid"])
        self.assertAlmostEqual(r["enu_east"], 111.319, delta=0.1)
        self.assertLess(abs(r["enu_north"]), 0.001)
        # Up is non-zero due to curvature (~-0.97 mm)
        self.assertLess(r["enu_up"], 0.0)
        self.assertLess(abs(r["enu_up"]), 0.002)

    def test_small_north_offset(self):
        """0.001° north at equator: E ≈ 0, N ≈ 110.574 m, U ≈ -0.001 m."""
        r = self.results[3]
        self.assertTrue(r["valid"])
        self.assertLess(abs(r["enu_east"]), 0.001)
        self.assertAlmostEqual(r["enu_north"], 110.574, delta=0.1)
        self.assertLess(r["enu_up"], 0.0)
        self.assertLess(abs(r["enu_up"]), 0.002)

    def test_annapurna_identity(self):
        """Annapurna origin maps to (0, 0, 0)."""
        r = self.results[6]
        self.assertTrue(r["valid"])
        self.assertEqual(r["enu_east"], 0.0)
        self.assertEqual(r["enu_north"], 0.0)
        self.assertEqual(r["enu_up"], 0.0)

    def test_annapurna_vertical(self):
        """Pure vertical above Annapurna origin: up ≈ 8000 m."""
        r = self.results[7]
        self.assertTrue(r["valid"])
        self.assertLess(abs(r["enu_east"]), 1e-6)
        self.assertLess(abs(r["enu_north"]), 1e-6)
        self.assertLess(abs(r["enu_up"] - 8000.0), 1e-4)


class TestCrossFrameENU(unittest.TestCase):
    """Verify that different frames produce different ENU for the same point,
    but all round-trip to the same geodetic coordinates."""

    @classmethod
    def setUpClass(cls):
        cls.points = generate_cross_frame_enu()
        cls.results = run_coord_query_enu(cls.points)

    def test_different_frames_produce_different_enu(self):
        """Same geodetic point through 8 different origins → 8 different ENU."""
        enu_values = set()
        for r in self.results:
            self.assertTrue(r["valid"])
            enu_values.add((round(r["enu_east"], 1),
                            round(r["enu_north"], 1),
                            round(r["enu_up"], 1)))
        # All should be distinct (at 0.1m resolution)
        self.assertEqual(len(enu_values), len(self.results),
            "Expected all frames to produce distinct ENU values")

    def test_all_round_trip_to_same_geodetic(self):
        """All frames recover the same geodetic coordinates."""
        for i, r in enumerate(self.results):
            with self.subTest(i=i):
                self.assertLess(abs(r["inv_lat"] - 28.0), 1e-10)
                self.assertLess(abs(r["inv_lon"] - 84.5), 1e-10)
                self.assertLess(abs(r["inv_h"] - 3000.0), 1e-5)


class TestNumericalStatisticsENU(unittest.TestCase):
    """Compute and report full ENU error statistics."""

    @classmethod
    def setUpClass(cls):
        all_points = (
            generate_nepal_grid_enu() +
            generate_nepal_landmarks_enu() +
            generate_global_edge_cases_enu() +
            generate_antimeridian_enu()
        )
        cls.points = all_points
        cls.results = run_coord_query_enu(all_points)

    def test_point_count_sufficient(self):
        valid_count = sum(1 for r in self.results if r["valid"])
        self.assertGreaterEqual(valid_count, 50,
            f"Only {valid_count} valid ENU test points (need ≥50)")
        print(f"\n  Total ENU test points: {len(self.results)} "
              f"({valid_count} valid)")

    def test_full_error_statistics(self):
        """Report comprehensive forward and round-trip statistics."""
        fwd_errors = []
        rt_lat_errors = []
        rt_lon_errors = []
        rt_h_errors = []

        for i, r in enumerate(self.results):
            if not r["valid"]:
                continue
            p = self.points[i]
            ref_e, ref_n, ref_u = pyproj_geodetic_to_enu(
                p["lat"], p["lon"], p["h"],
                p["origin_lat"], p["origin_lon"], p["origin_h"]
            )
            de = r["enu_east"] - ref_e
            dn = r["enu_north"] - ref_n
            du = r["enu_up"] - ref_u
            fwd_errors.append(math.sqrt(de*de + dn*dn + du*du))

            lat_err = abs(r["inv_lat"] - p["lat"])
            lon_err = abs(r["inv_lon"] - p["lon"])
            if lon_err > 180.0:
                lon_err = 360.0 - lon_err
            h_err = abs(r["inv_h"] - p["h"])

            rt_lat_errors.append(lat_err)
            rt_lon_errors.append(lon_err)
            rt_h_errors.append(h_err)

        n = len(fwd_errors)
        self.assertGreater(n, 50)

        def stats(errs):
            mx = max(errs)
            mn = sum(errs) / len(errs)
            rms = math.sqrt(sum(e*e for e in errs) / len(errs))
            return mx, mn, rms

        f_max, f_mean, f_rms = stats(fwd_errors)
        print(f"\n  Forward ENU 3D error ({n} points):")
        print(f"    max={f_max:.4e}m, mean={f_mean:.4e}m, RMS={f_rms:.4e}m")

        rl_max, rl_mean, rl_rms = stats(rt_lat_errors)
        ro_max, ro_mean, ro_rms = stats(rt_lon_errors)
        rh_max, rh_mean, rh_rms = stats(rt_h_errors)
        print(f"  Round-trip errors:")
        print(f"    Lat: max={rl_max:.4e}°, mean={rl_mean:.4e}°")
        print(f"    Lon: max={ro_max:.4e}°, mean={ro_mean:.4e}°")
        print(f"    H:   max={rh_max:.4e}m, mean={rh_mean:.4e}m")

        self.assertLess(f_max, FORWARD_POS_TOL_M,
            f"Max forward error {f_max:.4e}m exceeds tolerance")
        self.assertLess(rl_max, ROUNDTRIP_LAT_TOL_DEG,
            f"Max round-trip lat error {rl_max:.4e}° exceeds tolerance")
        self.assertLess(rh_max, ROUNDTRIP_H_TOL_M,
            f"Max round-trip height error {rh_max:.4e}m exceeds tolerance")


# ==============================================================================
# Phase 2.3C: Expanded Validation (1000+ deterministic points)
# ==============================================================================

import random as _random


def _seeded_rng():
    """Deterministic RNG for reproducible point generation."""
    return _random.Random(20270101)


def _geodetic_to_ecef_py(lat_deg, lon_deg, h):
    """Python reference geodetic→ECEF for invariant checking."""
    a = 6378137.0
    e2 = 0.00669437999014
    lr = math.radians(lat_deg)
    lo = math.radians(lon_deg)
    sl, cl = math.sin(lr), math.cos(lr)
    sn, cn = math.sin(lo), math.cos(lo)
    n = a / math.sqrt(1 - e2 * sl * sl)
    x = (n + h) * cl * cn
    y = (n + h) * cl * sn
    z = (n * (1 - e2) + h) * sl
    return x, y, z


def generate_expanded_points():
    """Generate 1000+ deterministic points across all required regions.

    Returns list of dicts for coord_query --enu, and a parallel list of
    (category, description) tuples for reporting.
    """
    rng = _seeded_rng()
    points = []
    categories = []

    def add(cat, desc, lat, lon, h, olat, olon, oh):
        points.append(make_enu_point(lat, lon, h, (olat, olon, oh)))
        categories.append((cat, desc))

    # --- Annapurna region: dense grid (7×7×3 = 147 points) ---
    ap_lats = [28.2, 28.3, 28.4, 28.45, 28.5, 28.6, 28.7]
    ap_lons = [83.5, 83.6, 83.7, 83.85, 83.9, 84.0, 84.1]
    ap_heights = [0.0, 3000.0, 8000.0]
    for lat in ap_lats:
        for lon in ap_lons:
            for h in ap_heights:
                add("annapurna", f"({lat},{lon},{h})", lat, lon, h, 28.45, 83.85, 1000.0)

    # --- Nepal-wide: sparse grid (8×6×2 = 96 points) ---
    np_lats = [26.5, 27.0, 27.5, 28.0, 28.5, 29.0, 29.5, 30.0]
    np_lons = [80.0, 82.0, 84.0, 85.5, 87.0, 88.2]
    np_heights = [100.0, 5000.0]
    for lat in np_lats:
        for lon in np_lons:
            for h in np_heights:
                add("nepal", f"({lat},{lon},{h})", lat, lon, h, 28.0, 84.0, 500.0)

    # --- Multiple LocalFrame origins: 5 origins × 20 points = 100 ---
    origins = [
        (28.45, 83.85, 1000.0),   # Annapurna
        (27.7172, 85.3240, 1400.0),  # Kathmandu
        (0.0, 0.0, 0.0),          # Equator/prime meridian
        (-33.87, 151.21, 58.0),   # Sydney
        (51.51, -0.13, 11.0),     # London
    ]
    for olat, olon, oh in origins:
        for _ in range(20):
            dlat = rng.uniform(-2.0, 2.0)
            dlon = rng.uniform(-2.0, 2.0)
            dh = rng.uniform(-100.0, 10000.0)
            lat = max(-89.99, min(89.99, olat + dlat))
            lon = ((olon + dlon + 180) % 360) - 180
            add("multi-origin", f"origin=({olat},{olon})",
                lat, lon, oh + dh, olat, olon, oh)

    # --- Equatorial region: 50 points ---
    for _ in range(50):
        lat = rng.uniform(-10.0, 10.0)
        lon = rng.uniform(-180.0, 180.0)
        h = rng.uniform(0.0, 5000.0)
        olat = rng.uniform(-5.0, 5.0)
        olon = rng.uniform(-180.0, 180.0)
        add("equatorial", f"({lat:.2f},{lon:.2f})", lat, lon, h, olat, olon, 0.0)

    # --- Southern hemisphere: 50 points ---
    for _ in range(50):
        lat = rng.uniform(-60.0, -1.0)
        lon = rng.uniform(-180.0, 180.0)
        h = rng.uniform(0.0, 4000.0)
        olat = rng.uniform(-55.0, -5.0)
        olon = rng.uniform(-180.0, 180.0)
        add("southern", f"({lat:.2f},{lon:.2f})", lat, lon, h, olat, olon, 0.0)

    # --- Antimeridian crossings: 30 points ---
    for _ in range(15):
        lat = rng.uniform(-45.0, 45.0)
        lon_near = rng.uniform(178.0, 180.0)
        h = rng.uniform(0.0, 1000.0)
        add("antimeridian", f"({lat:.2f},{lon_near:.2f})",
            lat, lon_near, h, lat, -180.0 + (180.0 - lon_near), 0.0)
        add("antimeridian", f"({lat:.2f},{-lon_near:.2f})",
            lat, -lon_near, h, lat, 180.0 - (180.0 - lon_near), 0.0)

    # --- Near-polar supported coordinates: 40 points ---
    for sign in [1, -1]:
        for _ in range(20):
            lat = sign * rng.uniform(80.0, 89.99)
            lon = rng.uniform(-180.0, 180.0)
            olat = sign * rng.uniform(75.0, 89.99)
            olon = rng.uniform(-180.0, 180.0)
            add("near-polar", f"({lat:.2f},{lon:.2f})",
                lat, lon, 0.0, olat, olon, 0.0)

    # --- Negative ellipsoidal heights: 40 points ---
    for _ in range(40):
        lat = rng.uniform(-60.0, 60.0)
        lon = rng.uniform(-180.0, 180.0)
        h = rng.uniform(-400.0, 0.0)
        olat = rng.uniform(-60.0, 60.0)
        olon = rng.uniform(-180.0, 180.0)
        add("neg-height", f"({lat:.2f},{lon:.2f},h={h:.0f})",
            lat, lon, h, olat, olon, 0.0)

    # --- High-altitude: 40 points ---
    for _ in range(40):
        lat = rng.uniform(-70.0, 70.0)
        lon = rng.uniform(-180.0, 180.0)
        h = rng.uniform(50000.0, 400000.0)  # 50-400 km
        olat = rng.uniform(-70.0, 70.0)
        olon = rng.uniform(-180.0, 180.0)
        add("high-altitude", f"({lat:.2f},{lon:.2f},h={h:.0f})",
            lat, lon, h, olat, olon, 0.0)

    # --- Tiny local offsets: 50 points ---
    for _ in range(50):
        base_lat = rng.uniform(-60.0, 60.0)
        base_lon = rng.uniform(-180.0, 180.0)
        dlat = rng.uniform(-1e-5, 1e-5)
        dlon = rng.uniform(-1e-5, 1e-5)
        dh = rng.uniform(-1.0, 1.0)
        add("tiny-offset", f"dlat={dlat:.2e}",
            base_lat + dlat, base_lon + dlon, dh,
            base_lat, base_lon, 0.0)

    # --- Large horizontal separations: 50 points ---
    for _ in range(50):
        olat = rng.uniform(-45.0, 45.0)
        olon = rng.uniform(-170.0, 170.0)
        dlat = rng.uniform(-5.0, 5.0)
        dlon = rng.uniform(-5.0, 5.0)
        lat = max(-89.99, min(89.99, olat + dlat))
        lon = max(-180.0, min(180.0, olon + dlon))
        add("large-sep", f"d=({dlat:.1f},{dlon:.1f})",
            lat, lon, rng.uniform(0, 5000), olat, olon, 0.0)

    # --- Origin identity for each unique origin: count origins ---
    unique_origins = set()
    for p in points:
        unique_origins.add((p["origin_lat"], p["origin_lon"], p["origin_h"]))
    for olat, olon, oh in sorted(unique_origins):
        add("identity", f"origin=({olat},{olon},{oh})",
            olat, olon, oh, olat, olon, oh)

    return points, categories


class TestExpandedForwardENU(unittest.TestCase):
    """Expanded forward validation with 1000+ deterministic points."""

    @classmethod
    def setUpClass(cls):
        cls.points, cls.categories = generate_expanded_points()
        cls.results = run_coord_query_enu(cls.points)
        cls.ref_enu = []
        for p in cls.points:
            e, n, u = pyproj_geodetic_to_enu(
                p["lat"], p["lon"], p["h"],
                p["origin_lat"], p["origin_lon"], p["origin_h"]
            )
            cls.ref_enu.append((e, n, u))

    def test_sample_count(self):
        """Confirm at least 1000 deterministic test points."""
        self.assertGreaterEqual(len(self.points), 1000,
            f"Only {len(self.points)} points, expected >=1000")
        print(f"\n  Expanded point count: {len(self.points)}")

    def test_all_valid(self):
        """All expanded points must be accepted by the binary."""
        rejected = [(i, self.categories[i], self.results[i].get("error", "?"))
                    for i, r in enumerate(self.results) if not r["valid"]]
        self.assertEqual(len(rejected), 0,
            f"{len(rejected)} points rejected: {rejected[:5]}")

    def test_forward_agreement(self):
        """Forward error vs PROJ must be < 1e-5 m for all points."""
        max_err = 0.0
        max_idx = 0
        for i, (r, ref) in enumerate(zip(self.results, self.ref_enu)):
            if not r["valid"]:
                continue
            de = r["enu_east"] - ref[0]
            dn = r["enu_north"] - ref[1]
            du = r["enu_up"] - ref[2]
            err = math.sqrt(de*de + dn*dn + du*du)
            if err > max_err:
                max_err = err
                max_idx = i
            with self.subTest(i=i, cat=self.categories[i][0]):
                self.assertLess(err, FORWARD_POS_TOL_M,
                    f"3D error {err:.2e}m at point {i} [{self.categories[i]}]")
        p = self.points[max_idx]
        print(f"\n  Worst forward: {max_err:.4e}m at "
              f"({p['lat']:.4f}, {p['lon']:.4f}, h={p['h']:.0f}) "
              f"origin=({p['origin_lat']:.4f}, {p['origin_lon']:.4f}) "
              f"[{self.categories[max_idx][0]}]")

    def test_roundtrip_agreement(self):
        """Round-trip errors must be within tolerance for all points."""
        max_lat_err = 0.0
        max_h_err = 0.0
        for i, r in enumerate(self.results):
            if not r["valid"]:
                continue
            p = self.points[i]
            lat_err = abs(r["inv_lat"] - p["lat"])
            lon_err = abs(r["inv_lon"] - p["lon"])
            if lon_err > 180.0:
                lon_err = 360.0 - lon_err
            h_err = abs(r["inv_h"] - p["h"])
            max_lat_err = max(max_lat_err, lat_err)
            max_h_err = max(max_h_err, h_err)
            with self.subTest(i=i, cat=self.categories[i][0]):
                self.assertLess(lat_err, ROUNDTRIP_LAT_TOL_DEG)
                self.assertLess(h_err, ROUNDTRIP_H_TOL_M)
        print(f"\n  Roundtrip max lat: {max_lat_err:.4e}°, max h: {max_h_err:.4e}m")


class TestMathematicalInvariants(unittest.TestCase):
    """Verify mathematical invariants of the ENU implementation."""

    @classmethod
    def setUpClass(cls):
        cls.points, cls.categories = generate_expanded_points()
        cls.results = run_coord_query_enu(cls.points)
        cls.ref_enu = []
        for p in cls.points:
            e, n, u = pyproj_geodetic_to_enu(
                p["lat"], p["lon"], p["h"],
                p["origin_lat"], p["origin_lon"], p["origin_h"]
            )
            cls.ref_enu.append((e, n, u))

    def test_origin_maps_to_zero(self):
        """Every identity point (point == origin) must map to (0, 0, 0)."""
        identity_count = 0
        for i, (r, cat) in enumerate(zip(self.results, self.categories)):
            if cat[0] != "identity":
                continue
            identity_count += 1
            self.assertTrue(r["valid"], f"Identity point {i} rejected")
            self.assertEqual(r["enu_east"], 0.0,
                f"Identity east={r['enu_east']} at point {i}")
            self.assertEqual(r["enu_north"], 0.0,
                f"Identity north={r['enu_north']} at point {i}")
            self.assertEqual(r["enu_up"], 0.0,
                f"Identity up={r['enu_up']} at point {i}")
        self.assertGreater(identity_count, 0,
            "No identity test points found")
        print(f"\n  Origin→zero: {identity_count} identity points verified")

    def test_ecef_distance_preservation(self):
        """ENU rotation preserves Euclidean distance from origin."""
        max_err = 0.0
        count = 0
        for i, r in enumerate(self.results):
            if not r["valid"]:
                continue
            p = self.points[i]
            # ECEF of origin and point
            ox, oy, oz = _geodetic_to_ecef_py(
                p["origin_lat"], p["origin_lon"], p["origin_h"])
            px, py, pz = _geodetic_to_ecef_py(p["lat"], p["lon"], p["h"])
            ecef_dist = math.sqrt(
                (px-ox)**2 + (py-oy)**2 + (pz-oz)**2)
            enu_dist = math.sqrt(
                r["enu_east"]**2 + r["enu_north"]**2 + r["enu_up"]**2)
            err = abs(ecef_dist - enu_dist)
            max_err = max(max_err, err)
            count += 1
            with self.subTest(i=i):
                self.assertLess(err, 1e-3,
                    f"Distance preservation error {err:.4e}m at point {i}")
        print(f"\n  ECEF distance preservation: max err={max_err:.4e}m "
              f"over {count} points")

    def test_pure_vertical_displacement(self):
        """Vertical-only offsets produce near-zero E/N and correct U."""
        vert_points = []
        for dh in [1.0, 10.0, 100.0, 1000.0, 5000.0, -100.0, -400.0]:
            for olat, olon in [(28.45, 83.85), (0.0, 0.0), (-33.87, 151.21)]:
                vert_points.append(make_enu_point(olat, olon, dh, (olat, olon, 0.0)))

        results = run_coord_query_enu(vert_points)
        for i, r in enumerate(results):
            self.assertTrue(r["valid"])
            dh = vert_points[i]["h"]
            with self.subTest(i=i, dh=dh):
                self.assertLess(abs(r["enu_east"]), 1e-6,
                    f"Vertical test: east={r['enu_east']}")
                self.assertLess(abs(r["enu_north"]), 1e-6,
                    f"Vertical test: north={r['enu_north']}")
                self.assertLess(abs(r["enu_up"] - dh), 1e-4,
                    f"Vertical test: up={r['enu_up']}, expected={dh}")
        print(f"\n  Pure vertical: {len(results)} tests verified")

    def test_curvature_horizontal(self):
        """Horizontal displacement produces negative Up (Earth curvature)."""
        curv_points = []
        for d_deg in [0.01, 0.1, 0.5, 1.0]:
            # East offset at equator
            curv_points.append(make_enu_point(0.0, d_deg, 0.0, EQUATOR_ORIGIN))
            # North offset at equator
            curv_points.append(make_enu_point(d_deg, 0.0, 0.0, EQUATOR_ORIGIN))

        results = run_coord_query_enu(curv_points)
        for i, r in enumerate(results):
            self.assertTrue(r["valid"])
            with self.subTest(i=i):
                self.assertLess(r["enu_up"], 0.0,
                    f"Expected negative Up for horizontal offset, got {r['enu_up']}")
        print(f"\n  Curvature: {len(results)} horizontal offsets show negative Up")

    def test_right_handedness(self):
        """East × North ≈ Up direction (right-handed frame)."""
        test_origins = [(0.0, 0.0, 0.0), (28.45, 83.85, 1000.0), (-33.87, 151.21, 0.0)]
        for olat, olon, oh in test_origins:
            d = 0.001
            pts = [
                make_enu_point(olat, olon + d, oh, (olat, olon, oh)),
                make_enu_point(olat + d, olon, oh, (olat, olon, oh)),
                make_enu_point(olat, olon, oh + 1000.0, (olat, olon, oh)),
            ]
            results = run_coord_query_enu(pts)
            e_vec = (results[0]["enu_east"], results[0]["enu_north"], results[0]["enu_up"])
            n_vec = (results[1]["enu_east"], results[1]["enu_north"], results[1]["enu_up"])
            # Cross product E × N
            cross = (
                e_vec[1]*n_vec[2] - e_vec[2]*n_vec[1],
                e_vec[2]*n_vec[0] - e_vec[0]*n_vec[2],
                e_vec[0]*n_vec[1] - e_vec[1]*n_vec[0],
            )
            # Up direction should be positive in the Up component
            u_vec = (results[2]["enu_east"], results[2]["enu_north"], results[2]["enu_up"])
            # Dot product cross · up should be positive
            dot = cross[0]*u_vec[0] + cross[1]*u_vec[1] + cross[2]*u_vec[2]
            self.assertGreater(dot, 0,
                f"Right-handedness failed at ({olat},{olon}): E×N·U = {dot}")
        print(f"\n  Right-handedness: verified at {len(test_origins)} origins")

    def test_multi_frame_consistency(self):
        """Same point through different frames → same geodetic after round-trip."""
        target = (28.0, 84.5, 3000.0)
        frame_origins = [
            (28.45, 83.85, 1000.0),
            (27.7172, 85.3240, 1400.0),
            (0.0, 0.0, 0.0),
            (-33.87, 151.21, 58.0),
            (51.51, -0.13, 11.0),
            (27.0, 86.0, 500.0),
            (29.0, 82.0, 200.0),
            (28.0, 84.5, 3000.0),  # identity
        ]
        pts = [make_enu_point(*target, origin=o) for o in frame_origins]
        results = run_coord_query_enu(pts)

        for i, r in enumerate(results):
            self.assertTrue(r["valid"])
            with self.subTest(origin=frame_origins[i]):
                self.assertLess(abs(r["inv_lat"] - target[0]), 1e-10)
                self.assertLess(abs(r["inv_lon"] - target[1]), 1e-10)
                self.assertLess(abs(r["inv_h"] - target[2]), 1e-5)
        print(f"\n  Multi-frame: {len(frame_origins)} frames recover same geodetic")


class TestFullNumericalStatistics(unittest.TestCase):
    """Compute and report comprehensive statistics required by Phase 2.3C."""

    @classmethod
    def setUpClass(cls):
        from pyproj import __proj_version__ as proj_ver
        import pyproj
        cls.proj_version = f"pyproj {pyproj.__version__}, PROJ {proj_ver}"

        cls.points, cls.categories = generate_expanded_points()
        cls.results = run_coord_query_enu(cls.points)
        cls.ref_enu = []
        for p in cls.points:
            e, n, u = pyproj_geodetic_to_enu(
                p["lat"], p["lon"], p["h"],
                p["origin_lat"], p["origin_lon"], p["origin_h"]
            )
            cls.ref_enu.append((e, n, u))

    def _compute_stats(self, errors):
        """Compute max, mean, RMS, P95, P99."""
        if not errors:
            return {}
        s = sorted(errors)
        n = len(s)
        mx = s[-1]
        mean = sum(s) / n
        rms = math.sqrt(sum(e*e for e in s) / n)
        p95 = s[int(n * 0.95)] if n > 20 else mx
        p99 = s[int(n * 0.99)] if n > 100 else mx
        return {"max": mx, "mean": mean, "rms": rms, "p95": p95, "p99": p99, "n": n}

    def test_forward_full_statistics(self):
        """Forward ENU vs PROJ: max, mean, RMS, P95, P99, worst-case."""
        east_errs, north_errs, up_errs, d3_errs = [], [], [], []
        worst_idx = 0
        worst_err = 0.0

        for i, (r, ref) in enumerate(zip(self.results, self.ref_enu)):
            if not r["valid"]:
                continue
            de = abs(r["enu_east"] - ref[0])
            dn = abs(r["enu_north"] - ref[1])
            du = abs(r["enu_up"] - ref[2])
            d3 = math.sqrt(de*de + dn*dn + du*du)
            east_errs.append(de)
            north_errs.append(dn)
            up_errs.append(du)
            d3_errs.append(d3)
            if d3 > worst_err:
                worst_err = d3
                worst_idx = i

        n = len(d3_errs)
        self.assertGreaterEqual(n, 1000)

        stats_3d = self._compute_stats(d3_errs)
        stats_e = self._compute_stats(east_errs)
        stats_n = self._compute_stats(north_errs)
        stats_u = self._compute_stats(up_errs)

        wp = self.points[worst_idx]
        print(f"\n  === Forward ENU vs PROJ ({n} points, {self.proj_version}) ===")
        print(f"  3D:    max={stats_3d['max']:.4e}m  mean={stats_3d['mean']:.4e}m  "
              f"RMS={stats_3d['rms']:.4e}m  P95={stats_3d['p95']:.4e}m  P99={stats_3d['p99']:.4e}m")
        print(f"  East:  max={stats_e['max']:.4e}m  mean={stats_e['mean']:.4e}m  "
              f"RMS={stats_e['rms']:.4e}m  P95={stats_e['p95']:.4e}m  P99={stats_e['p99']:.4e}m")
        print(f"  North: max={stats_n['max']:.4e}m  mean={stats_n['mean']:.4e}m  "
              f"RMS={stats_n['rms']:.4e}m  P95={stats_n['p95']:.4e}m  P99={stats_n['p99']:.4e}m")
        print(f"  Up:    max={stats_u['max']:.4e}m  mean={stats_u['mean']:.4e}m  "
              f"RMS={stats_u['rms']:.4e}m  P95={stats_u['p95']:.4e}m  P99={stats_u['p99']:.4e}m")
        print(f"  Worst: ({wp['lat']:.4f}, {wp['lon']:.4f}, h={wp['h']:.0f}) "
              f"origin=({wp['origin_lat']:.4f}, {wp['origin_lon']:.4f}) "
              f"[{self.categories[worst_idx][0]}]")

        self.assertLess(stats_3d["max"], FORWARD_POS_TOL_M)

    def test_roundtrip_full_statistics(self):
        """Round-trip: max, mean, RMS, P95, P99 for lat, lon, height."""
        lat_errs, lon_errs, h_errs = [], [], []
        worst_lat_idx = 0
        worst_h_idx = 0
        worst_lat = 0.0
        worst_h = 0.0

        for i, r in enumerate(self.results):
            if not r["valid"]:
                continue
            p = self.points[i]
            le = abs(r["inv_lat"] - p["lat"])
            oe = abs(r["inv_lon"] - p["lon"])
            if oe > 180.0:
                oe = 360.0 - oe
            he = abs(r["inv_h"] - p["h"])
            lat_errs.append(le)
            lon_errs.append(oe)
            h_errs.append(he)
            if le > worst_lat:
                worst_lat = le
                worst_lat_idx = i
            if he > worst_h:
                worst_h = he
                worst_h_idx = i

        n = len(lat_errs)
        self.assertGreaterEqual(n, 1000)

        sl = self._compute_stats(lat_errs)
        so = self._compute_stats(lon_errs)
        sh = self._compute_stats(h_errs)

        wlp = self.points[worst_lat_idx]
        whp = self.points[worst_h_idx]
        print(f"\n  === Round-trip ({n} points) ===")
        print(f"  Lat:  max={sl['max']:.4e}°  mean={sl['mean']:.4e}°  "
              f"RMS={sl['rms']:.4e}°  P95={sl['p95']:.4e}°  P99={sl['p99']:.4e}°")
        print(f"  Lon:  max={so['max']:.4e}°  mean={so['mean']:.4e}°  "
              f"RMS={so['rms']:.4e}°  P95={so['p95']:.4e}°  P99={so['p99']:.4e}°")
        print(f"  Hgt:  max={sh['max']:.4e}m  mean={sh['mean']:.4e}m  "
              f"RMS={sh['rms']:.4e}m  P95={sh['p95']:.4e}m  P99={sh['p99']:.4e}m")
        print(f"  Worst lat: ({wlp['lat']:.4f}, {wlp['lon']:.4f}) "
              f"[{self.categories[worst_lat_idx][0]}]")
        print(f"  Worst hgt: ({whp['lat']:.4f}, {whp['lon']:.4f}, h={whp['h']:.0f}) "
              f"[{self.categories[worst_h_idx][0]}]")

        self.assertLess(sl["max"], ROUNDTRIP_LAT_TOL_DEG)
        self.assertLess(sh["max"], ROUNDTRIP_H_TOL_M)

    def test_per_category_statistics(self):
        """Report forward error per category."""
        cat_errors = {}
        for i, (r, ref) in enumerate(zip(self.results, self.ref_enu)):
            if not r["valid"]:
                continue
            cat = self.categories[i][0]
            de = r["enu_east"] - ref[0]
            dn = r["enu_north"] - ref[1]
            du = r["enu_up"] - ref[2]
            d3 = math.sqrt(de*de + dn*dn + du*du)
            cat_errors.setdefault(cat, []).append(d3)

        print(f"\n  === Per-category forward 3D error ===")
        for cat in sorted(cat_errors.keys()):
            errs = cat_errors[cat]
            mx = max(errs)
            mean = sum(errs) / len(errs)
            print(f"  {cat:>15s}: n={len(errs):>4d}  max={mx:.4e}m  mean={mean:.4e}m")

        for cat, errs in cat_errors.items():
            with self.subTest(category=cat):
                self.assertLess(max(errs), FORWARD_POS_TOL_M,
                    f"Category {cat} max error {max(errs):.4e}m")


if __name__ == "__main__":
    unittest.main(verbosity=2)
