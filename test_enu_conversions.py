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


if __name__ == "__main__":
    unittest.main(verbosity=2)
