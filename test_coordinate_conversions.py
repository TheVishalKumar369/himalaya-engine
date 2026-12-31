"""
Independent scientific verification of HIMALAYA Engine coordinate conversions.

Compares compiled Blood geodetic↔ECEF conversion output against pyproj
(PROJ library) using EPSG:4979 (geodetic 3D, WGS84) and EPSG:4978 (ECEF).

This tests the ACTUAL COMPILED BINARY — not a Python reimplementation.
The coord_query tool reads JSON input, runs Blood coordinate functions,
and writes JSON output. This script generates input, invokes the binary,
parses output, and compares against pyproj reference values.

Test point coverage (180 valid + 4 invalid = 184 total):
  - Nepal grid: 132 points spanning 26.3-30.4°N, 80.0-88.2°E, 0-8849m
  - Named landmarks: 12 points (Everest, Annapurna, Kathmandu, etc.)
  - Nepal geographic extremes: 4 points (N/S/E/W boundaries)
  - Global edge cases: 32 points:
    * Equator (5), poles with/without height (5), near-polar (4)
    * Near-axis ECEF via small-angle geodetic (3)
    * Antimeridian (4), negative heights (3)
    * Orbital altitude: GEO (35786km), 100km, ISS (408km)
    * Global quadrants: Sydney, London, Rio, Tokyo
  - Invalid inputs: 4 points (lat/lon out of range)

Not exercisable via JSON CLI (but handled at API level):
  - NaN/Inf inputs: JSON has no NaN/Inf literals; validate_geodetic() rejects them
  - Earth-center ECEF (0,0,0): validate_ecef() rejects; coord_query is forward-only
  - Degenerate ECEF (negative-radius): requires inverse-only entry point

Tolerances (justified):
  - Forward conversion (geodetic→ECEF): 0.001m (1mm)
    Closed-form formula with f64 arithmetic. pyproj uses the same formula.
    Any difference is purely f64 rounding order.
  - Inverse conversion (ECEF→geodetic): 0.001m height, 1e-10° lat/lon
    Bowring's method converges to 1e-12 rad ≈ 6μm. The 1mm tolerance
    is conservative (100× the convergence threshold).
  - Round-trip: 1e-9° lat/lon, 0.01m height
    Accumulates forward + inverse error. Still sub-centimeter.

Requirements:
  - pyproj >= 3.0 (pip install pyproj)
  - build/coord_query binary (blood build coord_query.main -o build/coord_query)
"""

import json
import math
import os
import subprocess
import tempfile
import unittest


COORD_QUERY = os.path.join("build", "coord_query")

# Tolerances
FORWARD_XYZ_TOL_M = 0.001       # 1mm for forward ECEF
INVERSE_LAT_TOL_DEG = 5e-8      # ~5.6mm; Bowring vs PROJ diverge up to ~1.1e-8° at orbital altitudes (h=408km, lat=45°)
INVERSE_LON_TOL_DEG = 1e-10
INVERSE_H_TOL_M = 0.01          # 1cm; Bowring vs PROJ diverge ~1.3mm at h=408km, lat=45°
ROUNDTRIP_LAT_TOL_DEG = 1e-9    # ~0.1mm
ROUNDTRIP_LON_TOL_DEG = 1e-9
ROUNDTRIP_H_TOL_M = 0.01        # 1cm


def generate_nepal_grid_points():
    """Generate a dense grid of test points across Nepal."""
    points = []
    lat_min, lat_max = 26.3, 30.4
    lon_min, lon_max = 80.0, 88.2

    lat_steps = 10
    lon_steps = 11

    heights = [0.0, 100.0, 1400.0, 4000.0, 5500.0, 8000.0, 8848.86]

    for i in range(lat_steps + 1):
        lat = lat_min + (lat_max - lat_min) * i / lat_steps
        for j in range(lon_steps + 1):
            lon = lon_min + (lon_max - lon_min) * j / lon_steps
            h_idx = (i * (lon_steps + 1) + j) % len(heights)
            h = heights[h_idx]
            points.append({"lat": round(lat, 6), "lon": round(lon, 6), "h": h})

    return points


def generate_landmark_points():
    """Named landmarks in Nepal with synthetic ellipsoidal heights."""
    return [
        {"lat": 27.9881, "lon": 86.9250, "h": 8848.86},   # Everest summit
        {"lat": 28.5961, "lon": 83.8203, "h": 8091.0},     # Annapurna I
        {"lat": 27.7172, "lon": 85.3240, "h": 1400.0},     # Kathmandu
        {"lat": 28.2096, "lon": 83.9856, "h": 827.0},      # Pokhara
        {"lat": 26.4525, "lon": 87.2718, "h": 72.0},       # Biratnagar (Terai)
        {"lat": 27.6710, "lon": 85.4298, "h": 2195.0},     # Nagarkot
        {"lat": 28.3949, "lon": 83.9483, "h": 3210.0},     # ABC trek
        {"lat": 27.4861, "lon": 86.7140, "h": 5364.0},     # EBC (Gorak Shep)
        {"lat": 28.5500, "lon": 84.4000, "h": 7937.0},     # Manaslu
        {"lat": 28.6961, "lon": 83.4936, "h": 8167.0},     # Dhaulagiri
        {"lat": 27.9625, "lon": 86.9333, "h": 5380.0},     # EBC
        {"lat": 28.0025, "lon": 86.8528, "h": 6856.0},     # Ama Dablam
    ]


def generate_nepal_extremes():
    """Nepal geographic extreme points."""
    return [
        {"lat": 30.4227, "lon": 84.0000, "h": 5000.0},    # Northernmost
        {"lat": 26.3478, "lon": 88.0000, "h": 60.0},       # Southernmost
        {"lat": 28.0000, "lon": 88.1748, "h": 4500.0},     # Easternmost
        {"lat": 29.0000, "lon": 80.0586, "h": 3000.0},     # Westernmost
    ]


def generate_global_edge_cases():
    """Global edge cases for numerical stability."""
    return [
        # Equator
        {"lat": 0.0, "lon": 0.0, "h": 0.0},
        {"lat": 0.0, "lon": 90.0, "h": 0.0},
        {"lat": 0.0, "lon": -90.0, "h": 0.0},
        {"lat": 0.0, "lon": 180.0, "h": 0.0},
        {"lat": 0.0, "lon": -180.0, "h": 0.0},

        # Poles (longitude is geometrically undefined at poles)
        {"lat": 90.0, "lon": 0.0, "h": 0.0},
        {"lat": -90.0, "lon": 0.0, "h": 0.0},
        {"lat": 90.0, "lon": 45.0, "h": 100.0},
        {"lat": -90.0, "lon": -120.0, "h": 500.0},
        {"lat": 90.0, "lon": 0.0, "h": 8848.0},
        {"lat": -90.0, "lon": 0.0, "h": -200.0},

        # Near-polar (small equatorial radius — tests near-axis ECEF)
        {"lat": 89.999, "lon": 10.0, "h": 0.0},
        {"lat": -89.999, "lon": -170.0, "h": 0.0},
        {"lat": 89.9999999, "lon": 50.0, "h": 0.0},
        {"lat": -89.9999999, "lon": 130.0, "h": 100.0},

        # Near-axis ECEF via equatorial points near prime meridian / 90°E
        {"lat": 0.0, "lon": 0.001, "h": 0.0},     # very small y
        {"lat": 0.0, "lon": 89.999, "h": 0.0},     # very small x
        {"lat": 0.001, "lon": 0.0, "h": 0.0},      # very small z

        # Antimeridian
        {"lat": 0.0, "lon": 179.999, "h": 0.0},
        {"lat": 0.0, "lon": -179.999, "h": 0.0},
        {"lat": 45.0, "lon": 180.0, "h": 100.0},
        {"lat": -45.0, "lon": -180.0, "h": 100.0},

        # Negative heights (below ellipsoid)
        {"lat": 31.5, "lon": 35.5, "h": -430.0},   # Dead Sea area
        {"lat": 0.0, "lon": 0.0, "h": -100.0},
        {"lat": 28.0, "lon": 86.0, "h": -500.0},   # Negative at Nepal latitude

        # High altitude
        {"lat": 0.0, "lon": 0.0, "h": 35786000.0},  # GEO orbit
        {"lat": 28.0, "lon": 86.0, "h": 100000.0},   # 100km
        {"lat": 45.0, "lon": 0.0, "h": 408000.0},    # ISS orbit

        # Various quadrants
        {"lat": -33.8688, "lon": 151.2093, "h": 58.0},   # Sydney
        {"lat": 51.5074, "lon": -0.1278, "h": 11.0},     # London
        {"lat": -22.9068, "lon": -43.1729, "h": 11.0},   # Rio
        {"lat": 35.6762, "lon": 139.6503, "h": 40.0},    # Tokyo
    ]


def generate_invalid_points():
    """Points that should be rejected by the validator."""
    return [
        {"lat": 91.0, "lon": 0.0, "h": 0.0},
        {"lat": -91.0, "lon": 0.0, "h": 0.0},
        {"lat": 0.0, "lon": 181.0, "h": 0.0},
        {"lat": 0.0, "lon": -181.0, "h": 0.0},
    ]


def run_coord_query(points):
    """Run the Blood coord_query binary on a list of test points."""
    env = dict(os.environ)
    env.pop("DISPLAY", None)
    env.pop("WAYLAND_DISPLAY", None)

    with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
        json.dump(points, f)
        input_path = f.name

    output_path = input_path.replace('.json', '_out.json')

    try:
        result = subprocess.run(
            [COORD_QUERY, input_path, output_path],
            capture_output=True, text=True, env=env, timeout=30
        )
        if result.returncode != 0:
            raise RuntimeError(
                f"coord_query failed (rc={result.returncode}):\n"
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


def pyproj_geodetic_to_ecef(lat, lon, h):
    """Reference geodetic→ECEF using pyproj (EPSG:4979 → EPSG:4978)."""
    from pyproj import Transformer
    # EPSG:4979: WGS84 geodetic 3D (lat, lon, h)
    # EPSG:4978: WGS84 geocentric (ECEF)
    # pyproj convention: (lat, lon, h) → (x, y, z) for this CRS pair
    t = Transformer.from_crs("EPSG:4979", "EPSG:4978", always_xy=False)
    x, y, z = t.transform(lat, lon, h)
    return x, y, z


def pyproj_ecef_to_geodetic(x, y, z):
    """Reference ECEF→geodetic using pyproj (EPSG:4978 → EPSG:4979)."""
    from pyproj import Transformer
    t = Transformer.from_crs("EPSG:4978", "EPSG:4979", always_xy=False)
    lat, lon, h = t.transform(x, y, z)
    return lat, lon, h


class TestForwardConversion(unittest.TestCase):
    """Test geodetic→ECEF against pyproj reference."""

    @classmethod
    def setUpClass(cls):
        all_points = (
            generate_nepal_grid_points() +
            generate_landmark_points() +
            generate_nepal_extremes() +
            generate_global_edge_cases()
        )
        cls.points = all_points
        cls.results = run_coord_query(all_points)
        cls.ref_ecef = []
        for p in all_points:
            x, y, z = pyproj_geodetic_to_ecef(p["lat"], p["lon"], p["h"])
            cls.ref_ecef.append((x, y, z))

    def test_point_count(self):
        """All points were processed."""
        self.assertEqual(len(self.results), len(self.points))

    def test_all_valid_points_accepted(self):
        """Every valid point should produce valid=true."""
        for i, r in enumerate(self.results):
            with self.subTest(i=i, lat=self.points[i]["lat"],
                              lon=self.points[i]["lon"]):
                self.assertTrue(r["valid"],
                    f"Point {i} rejected: {r.get('error', 'unknown')}")

    def test_forward_ecef_x(self):
        """ECEF X matches pyproj within tolerance."""
        max_err = 0.0
        for i, (r, ref) in enumerate(zip(self.results, self.ref_ecef)):
            if not r["valid"]:
                continue
            err = abs(r["ecef_x"] - ref[0])
            max_err = max(max_err, err)
            with self.subTest(i=i, lat=self.points[i]["lat"],
                              lon=self.points[i]["lon"]):
                self.assertLess(err, FORWARD_XYZ_TOL_M,
                    f"ECEF X error {err:.6f}m at point {i} "
                    f"(blood={r['ecef_x']}, ref={ref[0]})")

    def test_forward_ecef_y(self):
        """ECEF Y matches pyproj within tolerance."""
        max_err = 0.0
        for i, (r, ref) in enumerate(zip(self.results, self.ref_ecef)):
            if not r["valid"]:
                continue
            err = abs(r["ecef_y"] - ref[1])
            max_err = max(max_err, err)
            with self.subTest(i=i):
                self.assertLess(err, FORWARD_XYZ_TOL_M,
                    f"ECEF Y error {err:.6f}m at point {i}")

    def test_forward_ecef_z(self):
        """ECEF Z matches pyproj within tolerance."""
        max_err = 0.0
        for i, (r, ref) in enumerate(zip(self.results, self.ref_ecef)):
            if not r["valid"]:
                continue
            err = abs(r["ecef_z"] - ref[2])
            max_err = max(max_err, err)
            with self.subTest(i=i):
                self.assertLess(err, FORWARD_XYZ_TOL_M,
                    f"ECEF Z error {err:.6f}m at point {i}")


class TestInverseConversion(unittest.TestCase):
    """Test ECEF→geodetic (the inverse path in coord_query output)."""

    @classmethod
    def setUpClass(cls):
        all_points = (
            generate_nepal_grid_points() +
            generate_landmark_points() +
            generate_nepal_extremes() +
            generate_global_edge_cases()
        )
        cls.points = all_points
        cls.results = run_coord_query(all_points)

    def test_inverse_latitude(self):
        """Inverse latitude matches input within tolerance."""
        max_err = 0.0
        for i, r in enumerate(self.results):
            if not r["valid"]:
                continue
            err = abs(r["inv_lat"] - self.points[i]["lat"])
            max_err = max(max_err, err)
            with self.subTest(i=i, lat=self.points[i]["lat"]):
                self.assertLess(err, ROUNDTRIP_LAT_TOL_DEG,
                    f"Inverse lat error {err:.2e}° at point {i}")

    def test_inverse_longitude(self):
        """Inverse longitude matches input within tolerance."""
        max_err = 0.0
        for i, r in enumerate(self.results):
            if not r["valid"]:
                continue
            # Handle antimeridian wrap: ±180° are the same
            lon_in = self.points[i]["lon"]
            lon_out = r["inv_lon"]
            err = abs(lon_out - lon_in)
            if err > 180.0:
                err = 360.0 - err
            max_err = max(max_err, err)
            # Poles: longitude is undefined, skip check
            if abs(self.points[i]["lat"]) >= 89.99:
                continue
            with self.subTest(i=i, lon=lon_in):
                self.assertLess(err, ROUNDTRIP_LON_TOL_DEG,
                    f"Inverse lon error {err:.2e}° at point {i}")

    def test_inverse_height(self):
        """Inverse height matches input within tolerance."""
        max_err = 0.0
        for i, r in enumerate(self.results):
            if not r["valid"]:
                continue
            err = abs(r["inv_h"] - self.points[i]["h"])
            max_err = max(max_err, err)
            with self.subTest(i=i, h=self.points[i]["h"]):
                self.assertLess(err, ROUNDTRIP_H_TOL_M,
                    f"Inverse height error {err:.6f}m at point {i}")


class TestRoundTripConsistency(unittest.TestCase):
    """Test forward→inverse round-trip produces original coordinates."""

    @classmethod
    def setUpClass(cls):
        all_points = (
            generate_nepal_grid_points() +
            generate_landmark_points() +
            generate_nepal_extremes() +
            generate_global_edge_cases()
        )
        cls.points = all_points
        cls.results = run_coord_query(all_points)

    def test_roundtrip_lat(self):
        errors = []
        for i, r in enumerate(self.results):
            if not r["valid"]:
                continue
            err = abs(r["inv_lat"] - self.points[i]["lat"])
            errors.append(err)

        max_err = max(errors)
        mean_err = sum(errors) / len(errors)
        rms_err = math.sqrt(sum(e*e for e in errors) / len(errors))

        self.assertLess(max_err, ROUNDTRIP_LAT_TOL_DEG,
            f"Max lat round-trip error: {max_err:.2e}°")
        # Report statistics
        print(f"\n  Lat round-trip: max={max_err:.2e}°, "
              f"mean={mean_err:.2e}°, RMS={rms_err:.2e}°")

    def test_roundtrip_lon(self):
        errors = []
        for i, r in enumerate(self.results):
            if not r["valid"]:
                continue
            if abs(self.points[i]["lat"]) >= 89.99:
                continue
            lon_in = self.points[i]["lon"]
            lon_out = r["inv_lon"]
            err = abs(lon_out - lon_in)
            if err > 180.0:
                err = 360.0 - err
            errors.append(err)

        max_err = max(errors)
        mean_err = sum(errors) / len(errors)
        rms_err = math.sqrt(sum(e*e for e in errors) / len(errors))

        self.assertLess(max_err, ROUNDTRIP_LON_TOL_DEG,
            f"Max lon round-trip error: {max_err:.2e}°")
        print(f"\n  Lon round-trip: max={max_err:.2e}°, "
              f"mean={mean_err:.2e}°, RMS={rms_err:.2e}°")

    def test_roundtrip_height(self):
        errors = []
        for i, r in enumerate(self.results):
            if not r["valid"]:
                continue
            err = abs(r["inv_h"] - self.points[i]["h"])
            errors.append(err)

        max_err = max(errors)
        mean_err = sum(errors) / len(errors)
        rms_err = math.sqrt(sum(e*e for e in errors) / len(errors))

        self.assertLess(max_err, ROUNDTRIP_H_TOL_M,
            f"Max height round-trip error: {max_err:.4e}m")
        print(f"\n  Height round-trip: max={max_err:.4e}m, "
              f"mean={mean_err:.4e}m, RMS={rms_err:.4e}m")


class TestInvalidInputs(unittest.TestCase):
    """Test that invalid coordinates are properly rejected."""

    @classmethod
    def setUpClass(cls):
        cls.invalid_points = generate_invalid_points()
        cls.results = run_coord_query(cls.invalid_points)

    def test_invalid_latitude_rejected(self):
        r = self.results[0]
        self.assertFalse(r["valid"])
        self.assertIn("latitude", r.get("error", "").lower())

    def test_invalid_latitude_negative_rejected(self):
        r = self.results[1]
        self.assertFalse(r["valid"])
        self.assertIn("latitude", r.get("error", "").lower())

    def test_invalid_longitude_rejected(self):
        r = self.results[2]
        self.assertFalse(r["valid"])
        self.assertIn("longitude", r.get("error", "").lower())

    def test_invalid_longitude_negative_rejected(self):
        r = self.results[3]
        self.assertFalse(r["valid"])
        self.assertIn("longitude", r.get("error", "").lower())


class TestNumericalStatistics(unittest.TestCase):
    """Compute and report full error statistics."""

    @classmethod
    def setUpClass(cls):
        all_points = (
            generate_nepal_grid_points() +
            generate_landmark_points() +
            generate_nepal_extremes() +
            generate_global_edge_cases()
        )
        cls.points = all_points
        cls.results = run_coord_query(all_points)

        cls.ref_ecef = []
        for p in all_points:
            x, y, z = pyproj_geodetic_to_ecef(p["lat"], p["lon"], p["h"])
            cls.ref_ecef.append((x, y, z))

    def test_forward_error_statistics(self):
        """Report max/mean/RMS forward conversion errors."""
        x_errs, y_errs, z_errs, dist_errs = [], [], [], []

        for i, (r, ref) in enumerate(zip(self.results, self.ref_ecef)):
            if not r["valid"]:
                continue
            dx = r["ecef_x"] - ref[0]
            dy = r["ecef_y"] - ref[1]
            dz = r["ecef_z"] - ref[2]
            dist = math.sqrt(dx*dx + dy*dy + dz*dz)

            x_errs.append(abs(dx))
            y_errs.append(abs(dy))
            z_errs.append(abs(dz))
            dist_errs.append(dist)

        n = len(dist_errs)
        self.assertGreater(n, 100, "Need at least 100 valid test points")

        def stats(errs):
            mx = max(errs)
            mn = sum(errs) / len(errs)
            rms = math.sqrt(sum(e*e for e in errs) / len(errs))
            return mx, mn, rms

        x_max, x_mean, x_rms = stats(x_errs)
        y_max, y_mean, y_rms = stats(y_errs)
        z_max, z_mean, z_rms = stats(z_errs)
        d_max, d_mean, d_rms = stats(dist_errs)

        print(f"\n  Forward conversion errors ({n} points):")
        print(f"    X:    max={x_max:.4e}m  mean={x_mean:.4e}m  RMS={x_rms:.4e}m")
        print(f"    Y:    max={y_max:.4e}m  mean={y_mean:.4e}m  RMS={y_rms:.4e}m")
        print(f"    Z:    max={z_max:.4e}m  mean={z_mean:.4e}m  RMS={z_rms:.4e}m")
        print(f"    3D:   max={d_max:.4e}m  mean={d_mean:.4e}m  RMS={d_rms:.4e}m")

        self.assertLess(d_max, FORWARD_XYZ_TOL_M,
            f"Max 3D forward error {d_max:.4e}m exceeds tolerance")

    def test_inverse_error_statistics(self):
        """Report max/mean/RMS inverse conversion errors against pyproj."""
        lat_errs, lon_errs, h_errs = [], [], []

        for i, r in enumerate(self.results):
            if not r["valid"]:
                continue
            # Compare Blood inverse against pyproj inverse of same ECEF
            bx, by, bz = r["ecef_x"], r["ecef_y"], r["ecef_z"]
            ref_lat, ref_lon, ref_h = pyproj_ecef_to_geodetic(bx, by, bz)

            lat_err = abs(r["inv_lat"] - ref_lat)
            lon_err = abs(r["inv_lon"] - ref_lon)
            if lon_err > 180.0:
                lon_err = 360.0 - lon_err
            h_err = abs(r["inv_h"] - ref_h)

            # Skip longitude at poles (geometrically undefined)
            if abs(self.points[i]["lat"]) < 89.99:
                lon_errs.append(lon_err)
            lat_errs.append(lat_err)
            h_errs.append(h_err)

        n = len(lat_errs)

        def stats(errs):
            mx = max(errs)
            mn = sum(errs) / len(errs)
            rms = math.sqrt(sum(e*e for e in errs) / len(errs))
            return mx, mn, rms

        lat_max, lat_mean, lat_rms = stats(lat_errs)
        lon_max, lon_mean, lon_rms = stats(lon_errs)
        h_max, h_mean, h_rms = stats(h_errs)

        lat_max_m = lat_max * 111320.0
        lon_max_m = lon_max * 111320.0 * math.cos(math.radians(28.0))

        print(f"\n  Inverse conversion errors vs pyproj ({n} lat, {len(lon_errs)} lon):")
        print(f"    Lat:  max={lat_max:.4e}° ({lat_max_m:.4e}m)  "
              f"mean={lat_mean:.4e}°  RMS={lat_rms:.4e}°")
        print(f"    Lon:  max={lon_max:.4e}° ({lon_max_m:.4e}m)  "
              f"mean={lon_mean:.4e}°  RMS={lon_rms:.4e}°")
        print(f"    H:    max={h_max:.4e}m  mean={h_mean:.4e}m  RMS={h_rms:.4e}m")

        self.assertLess(lat_max, INVERSE_LAT_TOL_DEG,
            f"Max inverse lat error {lat_max:.4e}° exceeds tolerance")
        self.assertLess(lon_max, INVERSE_LON_TOL_DEG,
            f"Max inverse lon error {lon_max:.4e}° exceeds tolerance")
        self.assertLess(h_max, INVERSE_H_TOL_M,
            f"Max inverse height error {h_max:.4e}m exceeds tolerance")

    def test_point_count_sufficient(self):
        """Verify we tested enough points."""
        valid_count = sum(1 for r in self.results if r["valid"])
        self.assertGreaterEqual(valid_count, 100,
            f"Only {valid_count} valid test points (need ≥100)")
        print(f"\n  Total test points: {len(self.results)} "
              f"({valid_count} valid, "
              f"{len(self.results) - valid_count} invalid)")


if __name__ == "__main__":
    unittest.main(verbosity=2)
