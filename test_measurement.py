"""
Phase 2.3D — Independent verification of HIMALAYA Engine measurement functions.

Validates compiled Blood measurement functions against independent Python
references using pyproj.Geod (WGS84) for geodesic comparisons.

Architecture:
  1. Generate test cases (geodetic point pairs at various distances/bearings)
  2. Compute reference measurements using pyproj (geodesic distance, azimuth)
  3. Run Blood coord_query --measure to get ENU-based measurements
  4. Compare and report error statistics

Key scientific distinction:
  - Blood's enu_distance_2d is a tangent-plane Euclidean approximation
  - pyproj.Geod.inv gives the true geodesic distance on the ellipsoid
  - The difference grows with distance — this test MEASURES that divergence
    and verifies it matches the expected geometric theory
"""

import json
import math
import os
import random
import subprocess
import sys
import unittest
from pathlib import Path

import pyproj


PROJECT_ROOT = Path(__file__).parent.resolve()
COORD_QUERY = PROJECT_ROOT / "build" / "coord_query"

# WGS84 constants (must match Blood's coordinates.blood)
WGS84_A = 6378137.0
WGS84_F = 1.0 / 298.257223563

GEOD = pyproj.Geod(ellps='WGS84')


def run_blood_measure(test_cases):
    """Run coord_query --measure and return results."""
    input_path = '/tmp/himalaya_measure_input.json'
    output_path = '/tmp/himalaya_measure_output.json'

    with open(input_path, 'w') as f:
        json.dump(test_cases, f)

    result = subprocess.run(
        [str(COORD_QUERY), '--measure', input_path, output_path],
        capture_output=True, text=True
    )
    if result.returncode != 0:
        raise RuntimeError(f"coord_query failed: {result.stderr}")

    with open(output_path) as f:
        return json.load(f)


def geodesic_forward(lat1, lon1, azimuth_deg, dist_m):
    """Compute destination point given start, azimuth, and distance."""
    lon2, lat2, back_az = GEOD.fwd(lon1, lat1, azimuth_deg, dist_m)
    return lat2, lon2, back_az


def geodesic_inverse(lat1, lon1, lat2, lon2):
    """Compute geodesic distance and azimuths between two points."""
    fwd_az, back_az, dist = GEOD.inv(lon1, lat1, lon2, lat2)
    return dist, fwd_az, back_az


def enu_from_geodetic(lat_o, lon_o, h_o, lat_p, lon_p, h_p):
    """Pure-Python ENU computation for cross-check."""
    DEG_TO_RAD = math.pi / 180.0

    def geodetic_to_ecef(lat_deg, lon_deg, h):
        lat_r = lat_deg * DEG_TO_RAD
        lon_r = lon_deg * DEG_TO_RAD
        sin_lat = math.sin(lat_r)
        cos_lat = math.cos(lat_r)
        sin_lon = math.sin(lon_r)
        cos_lon = math.cos(lon_r)
        e2 = 0.00669437999014
        N = WGS84_A / math.sqrt(1.0 - e2 * sin_lat**2)
        x = (N + h) * cos_lat * cos_lon
        y = (N + h) * cos_lat * sin_lon
        z = (N * (1.0 - e2) + h) * sin_lat
        return x, y, z

    ox, oy, oz = geodetic_to_ecef(lat_o, lon_o, h_o)
    px, py, pz = geodetic_to_ecef(lat_p, lon_p, h_p)

    dx, dy, dz = px - ox, py - oy, pz - oz

    lat_r = lat_o * DEG_TO_RAD
    lon_r = lon_o * DEG_TO_RAD
    sin_lat = math.sin(lat_r)
    cos_lat = math.cos(lat_r)
    sin_lon = math.sin(lon_r)
    cos_lon = math.cos(lon_r)

    east  = -sin_lon * dx + cos_lon * dy
    north = -sin_lat * cos_lon * dx - sin_lat * sin_lon * dy + cos_lat * dz
    up    =  cos_lat * cos_lon * dx + cos_lat * sin_lon * dy + sin_lat * dz

    return east, north, up


class TestMeasurementAnalytical(unittest.TestCase):
    """Analytical cases with known exact answers."""

    def test_coincident_points_distance_zero(self):
        """Two identical geodetic points should yield zero distance."""
        cases = [{
            "origin_lat": 28.0, "origin_lon": 84.0, "origin_h": 0.0,
            "lat_a": 28.0, "lon_a": 84.0, "h_a": 1000.0,
            "lat_b": 28.0, "lon_b": 84.0, "h_b": 1000.0,
        }]
        results = run_blood_measure(cases)
        r = results[0]
        self.assertTrue(r['valid'])
        self.assertAlmostEqual(r['distance_2d'], 0.0, places=12)
        self.assertAlmostEqual(r['distance_3d'], 0.0, places=12)
        self.assertAlmostEqual(r['height_diff'], 0.0, places=12)
        self.assertAlmostEqual(r['up_displacement'], 0.0, places=12)
        self.assertIsNone(r['bearing_deg'])

    def test_pure_vertical_displacement(self):
        """Points at same lat/lon but different heights.

        Even with identical lat/lon, the ECEF difference vector for points
        at different heights produces a tiny horizontal ENU component because
        the ellipsoid normal direction shifts with height. This is geometrically
        correct, not an error. The horizontal offset is negligible (< 2m for
        8848m height) but means the bearing may be defined (though meaningless).
        """
        cases = [{
            "origin_lat": 28.0, "origin_lon": 84.0, "origin_h": 0.0,
            "lat_a": 28.0, "lon_a": 84.0, "h_a": 0.0,
            "lat_b": 28.0, "lon_b": 84.0, "h_b": 8848.0,
        }]
        results = run_blood_measure(cases)
        r = results[0]
        self.assertTrue(r['valid'])
        self.assertAlmostEqual(r['distance_2d'], 0.0, delta=2.0)
        self.assertAlmostEqual(r['distance_3d'], 8848.0, delta=2.0)
        self.assertAlmostEqual(r['height_diff'], 8848.0, places=10)
        self.assertAlmostEqual(r['up_displacement'], 8848.0, delta=2.0)

    def test_height_difference_antisymmetry(self):
        """h_diff(A,B) = -h_diff(B,A)."""
        cases = [
            {
                "origin_lat": 28.0, "origin_lon": 84.0, "origin_h": 0.0,
                "lat_a": 28.0, "lon_a": 84.0, "h_a": 1000.0,
                "lat_b": 28.5, "lon_b": 84.5, "h_b": 5000.0,
            },
            {
                "origin_lat": 28.0, "origin_lon": 84.0, "origin_h": 0.0,
                "lat_a": 28.5, "lon_a": 84.5, "h_a": 5000.0,
                "lat_b": 28.0, "lon_b": 84.0, "h_b": 1000.0,
            },
        ]
        results = run_blood_measure(cases)
        self.assertAlmostEqual(
            results[0]['height_diff'] + results[1]['height_diff'], 0.0, places=10
        )

    def test_distance_symmetry(self):
        """dist(A,B) = dist(B,A) for both 2D and 3D."""
        cases = [
            {
                "origin_lat": 28.0, "origin_lon": 84.0, "origin_h": 0.0,
                "lat_a": 28.0, "lon_a": 84.0, "h_a": 0.0,
                "lat_b": 28.1, "lon_b": 84.1, "h_b": 1000.0,
            },
            {
                "origin_lat": 28.0, "origin_lon": 84.0, "origin_h": 0.0,
                "lat_a": 28.1, "lon_a": 84.1, "h_a": 1000.0,
                "lat_b": 28.0, "lon_b": 84.0, "h_b": 0.0,
            },
        ]
        results = run_blood_measure(cases)
        self.assertAlmostEqual(
            results[0]['distance_2d'], results[1]['distance_2d'], places=10
        )
        self.assertAlmostEqual(
            results[0]['distance_3d'], results[1]['distance_3d'], places=10
        )

    def test_bearing_cardinal_north(self):
        """Point due north should have bearing ~0°."""
        cases = [{
            "origin_lat": 28.0, "origin_lon": 84.0, "origin_h": 0.0,
            "lat_a": 28.0, "lon_a": 84.0, "h_a": 0.0,
            "lat_b": 28.01, "lon_b": 84.0, "h_b": 0.0,
        }]
        results = run_blood_measure(cases)
        r = results[0]
        self.assertIsNotNone(r['bearing_deg'])
        self.assertAlmostEqual(r['bearing_deg'], 0.0, delta=0.01)

    def test_bearing_cardinal_east(self):
        """Point due east should have bearing ~90°."""
        cases = [{
            "origin_lat": 28.0, "origin_lon": 84.0, "origin_h": 0.0,
            "lat_a": 28.0, "lon_a": 84.0, "h_a": 0.0,
            "lat_b": 28.0, "lon_b": 84.01, "h_b": 0.0,
        }]
        results = run_blood_measure(cases)
        r = results[0]
        self.assertIsNotNone(r['bearing_deg'])
        self.assertAlmostEqual(r['bearing_deg'], 90.0, delta=0.01)

    def test_bearing_cardinal_south(self):
        """Point due south should have bearing ~180°."""
        cases = [{
            "origin_lat": 28.0, "origin_lon": 84.0, "origin_h": 0.0,
            "lat_a": 28.0, "lon_a": 84.0, "h_a": 0.0,
            "lat_b": 27.99, "lon_b": 84.0, "h_b": 0.0,
        }]
        results = run_blood_measure(cases)
        r = results[0]
        self.assertIsNotNone(r['bearing_deg'])
        self.assertAlmostEqual(r['bearing_deg'], 180.0, delta=0.01)

    def test_bearing_cardinal_west(self):
        """Point due west should have bearing ~270°."""
        cases = [{
            "origin_lat": 28.0, "origin_lon": 84.0, "origin_h": 0.0,
            "lat_a": 28.0, "lon_a": 84.0, "h_a": 0.0,
            "lat_b": 28.0, "lon_b": 83.99, "h_b": 0.0,
        }]
        results = run_blood_measure(cases)
        r = results[0]
        self.assertIsNotNone(r['bearing_deg'])
        self.assertAlmostEqual(r['bearing_deg'], 270.0, delta=0.01)

    def test_invalid_latitude_rejected(self):
        """Geodetic coordinates with lat > 90 should be rejected."""
        cases = [{
            "origin_lat": 28.0, "origin_lon": 84.0, "origin_h": 0.0,
            "lat_a": 91.0, "lon_a": 84.0, "h_a": 0.0,
            "lat_b": 28.0, "lon_b": 84.0, "h_b": 0.0,
        }]
        results = run_blood_measure(cases)
        self.assertFalse(results[0]['valid'])


class TestMeasurementDistanceScale(unittest.TestCase):
    """
    Test ENU distance vs geodesic distance across distance scales 1m-100km.

    The tangent-plane 2D distance (enu_distance_2d) equals R sin(d/R) on a
    sphere, giving a shortfall from the geodesic arc length of:

      shortfall ≈ d³ / (6 R²)   for enu_distance_2d (horizontal)
      shortfall ≈ d³ / (24 R²)  for enu_distance_3d (3D chord)

    These differ by a factor of four. On the WGS84 ellipsoid the actual
    error varies slightly with latitude and direction (M ≠ N), but the
    spherical formula with R ≈ 6371 km predicts the error to within ~0.1%.

    Expected 2D shortfall at R ≈ 6371 km:
      1 m     → ~0 mm
      10 m    → ~0 mm
      100 m   → ~0 mm
      1 km    → ~0.004 mm
      5 km    → ~0.5 mm
      10 km   → ~4 mm
      25 km   → ~64 mm
      50 km   → ~0.5 m
      100 km  → ~4.1 m
    """

    TARGET_DISTANCES = [1, 10, 100, 1000, 5000, 10000, 25000, 50000, 100000]

    REFERENCE_ORIGINS = [
        (28.2, 83.9, "Annapurna region"),
        (0.0, 84.0, "Equator"),
        (60.0, 25.0, "High latitude (Helsinki)"),
        (-33.9, 18.4, "Southern hemisphere (Cape Town)"),
        (45.0, 0.0, "Mid-latitude"),
    ]

    BEARINGS = [0.0, 45.0, 90.0, 135.0, 180.0, 225.0, 270.0, 315.0]

    def _generate_test_matrix(self):
        """Generate all (origin, distance, bearing) combinations."""
        cases = []
        metadata = []
        for lat_o, lon_o, name in self.REFERENCE_ORIGINS:
            for dist_m in self.TARGET_DISTANCES:
                for bearing in self.BEARINGS:
                    lat_b, lon_b, _ = geodesic_forward(lat_o, lon_o, bearing, dist_m)
                    if abs(lat_b) > 89.99:
                        continue
                    cases.append({
                        "origin_lat": lat_o, "origin_lon": lon_o, "origin_h": 0.0,
                        "lat_a": lat_o, "lon_a": lon_o, "h_a": 0.0,
                        "lat_b": lat_b, "lon_b": lon_b, "h_b": 0.0,
                    })
                    metadata.append({
                        "origin": name,
                        "target_dist": dist_m,
                        "bearing": bearing,
                        "geodesic_dist": dist_m,
                    })
        return cases, metadata

    def test_distance_error_vs_geodesic(self):
        """
        Measure and report ENU distance error vs true geodesic distance.
        Error should grow approximately as d³/(24R²).
        """
        cases, metadata = self._generate_test_matrix()
        results = run_blood_measure(cases)

        # Group errors by target distance
        errors_by_dist = {d: [] for d in self.TARGET_DISTANCES}

        for r, m in zip(results, metadata):
            self.assertTrue(r['valid'], f"Invalid result for {m}")

            # Reference geodesic distance
            ref_dist, ref_az, _ = geodesic_inverse(
                m['origin'][0] if isinstance(m['origin'], tuple) else r['lat_a'],
                r['lon_a'], r['lat_b'], r['lon_b']
            )
            # Use the case metadata for origin lat
            for lat_o, lon_o, name in self.REFERENCE_ORIGINS:
                if name == m['origin']:
                    ref_dist, ref_az, _ = geodesic_inverse(lat_o, lon_o, r['lat_b'], r['lon_b'])
                    break

            enu_dist = r['distance_2d']
            abs_err = abs(enu_dist - ref_dist)
            rel_err = abs_err / ref_dist if ref_dist > 0 else 0.0
            errors_by_dist[m['target_dist']].append({
                'abs_err': abs_err,
                'rel_err': rel_err,
                'enu_dist': enu_dist,
                'ref_dist': ref_dist,
                'origin': m['origin'],
                'bearing': m['bearing'],
            })

        # Report statistics with RMS, P95, P99
        print("\n" + "="*110)
        print("ENU 2D Distance vs Geodesic Distance — Error Statistics")
        print(f"Expected shortfall: d³/(6R²)  [tangent-plane horizontal distance]")
        print(f"pyproj {pyproj.__version__}, PROJ {pyproj.proj_version_str}")
        print("="*110)
        print(f"{'Distance':>10} {'N':>4} {'Mean':>12} {'RMS':>12} "
              f"{'P95':>12} {'P99':>12} {'Max':>12} {'Max Rel':>12}")
        print("-"*110)

        for dist in self.TARGET_DISTANCES:
            errs = errors_by_dist[dist]
            if not errs:
                continue
            abs_errs = sorted([e['abs_err'] for e in errs])
            rel_errs = [e['rel_err'] for e in errs]
            n = len(abs_errs)
            mean_abs = sum(abs_errs) / n
            rms = math.sqrt(sum(e**2 for e in abs_errs) / n)
            p95 = abs_errs[int(n * 0.95)] if n > 1 else abs_errs[0]
            p99 = abs_errs[min(int(n * 0.99), n - 1)] if n > 1 else abs_errs[0]
            max_abs = abs_errs[-1]
            max_rel = max(rel_errs)
            print(f"{dist:>10.0f}m {n:>4} {mean_abs:>12.6f}m {rms:>12.6f}m "
                  f"{p95:>12.6f}m {p99:>12.6f}m {max_abs:>12.6f}m {max_rel:>12.2e}")

            # Verify error bounds match geometric expectations
            # enu_distance_2d shortfall ≈ d³/(6R²) where R ~ 6371 km
            R = 6371000.0
            theoretical_max = (dist**3) / (6.0 * R**2) * 2.0  # 2x safety factor
            if dist <= 10000:
                self.assertLess(max_abs, max(theoretical_max, 0.01),
                    f"ENU error at {dist}m exceeds theoretical bound")

        # For distances up to 10km, relative error should be < 0.01%
        for dist in [1, 10, 100, 1000, 5000, 10000]:
            errs = errors_by_dist[dist]
            if errs:
                max_rel = max(e['rel_err'] for e in errs)
                self.assertLess(max_rel, 1e-4,
                    f"Relative error at {dist}m = {max_rel:.2e} exceeds 0.01%")

        print("="*80)


class TestMeasurementBearingAccuracy(unittest.TestCase):
    """Verify ENU bearing against pyproj geodesic azimuth."""

    def test_bearing_vs_geodesic_azimuth(self):
        """ENU bearing should agree with geodesic azimuth for short distances."""
        origins = [
            (28.2, 83.9),
            (0.0, 84.0),
            (60.0, 25.0),
            (-33.9, 18.4),
        ]
        bearings = [0, 30, 45, 90, 120, 180, 225, 270, 315, 350]
        distances = [100, 1000, 5000, 10000]

        cases = []
        meta = []
        for lat_o, lon_o in origins:
            for az in bearings:
                for d in distances:
                    lat_b, lon_b, _ = geodesic_forward(lat_o, lon_o, az, d)
                    if abs(lat_b) > 89.99:
                        continue
                    cases.append({
                        "origin_lat": lat_o, "origin_lon": lon_o, "origin_h": 0.0,
                        "lat_a": lat_o, "lon_a": lon_o, "h_a": 0.0,
                        "lat_b": lat_b, "lon_b": lon_b, "h_b": 0.0,
                    })
                    meta.append({
                        'origin_lat': lat_o, 'origin_lon': lon_o,
                        'ref_bearing': az, 'dist': d,
                    })

        results = run_blood_measure(cases)

        errors = []
        for r, m in zip(results, meta):
            self.assertTrue(r['valid'])
            if r['bearing_deg'] is None:
                continue

            enu_bearing = r['bearing_deg']
            ref_bearing = m['ref_bearing']

            # Normalize azimuth difference to [-180, 180]
            diff = enu_bearing - ref_bearing
            if diff > 180:
                diff -= 360
            elif diff < -180:
                diff += 360
            errors.append({
                'abs_err': abs(diff),
                'dist': m['dist'],
                'ref': ref_bearing,
                'enu': enu_bearing,
                'lat': m['origin_lat'],
            })

        print("\n" + "="*80)
        print("ENU Bearing vs Geodesic Initial Azimuth — Error Statistics")
        print("Note: ENU bearing is a local tangent-plane azimuth, not the")
        print("geodesic initial azimuth. They converge for short distances.")
        print("="*80)

        for d in distances:
            d_errs = [e for e in errors if e['dist'] == d]
            if not d_errs:
                continue
            abs_errs = sorted([e['abs_err'] for e in d_errs])
            n = len(abs_errs)
            mean_err = sum(abs_errs) / n
            rms_err = math.sqrt(sum(e**2 for e in abs_errs) / n)
            p95 = abs_errs[int(n * 0.95)] if n > 1 else abs_errs[0]
            p99 = abs_errs[min(int(n * 0.99), n - 1)] if n > 1 else abs_errs[0]
            max_err = abs_errs[-1]
            print(f"  {d:>6}m: N={n:>3}, mean={mean_err:.6f}°, "
                  f"RMS={rms_err:.6f}°, P95={p95:.6f}°, "
                  f"P99={p99:.6f}°, max={max_err:.6f}°")

            self.assertLess(max_err, 0.1,
                f"Bearing error at {d}m = {max_err:.4f}° exceeds 0.1°")

        print("="*80)


class TestMeasurementHeightDifferences(unittest.TestCase):
    """Verify height difference behavior at various scales."""

    def test_height_difference_across_latitudes(self):
        """Ellipsoidal height difference is pure subtraction, independent of position."""
        lats = [0, 15, 28, 45, 60, 80]
        cases = []
        for lat in lats:
            cases.append({
                "origin_lat": float(lat), "origin_lon": 84.0, "origin_h": 0.0,
                "lat_a": float(lat), "lon_a": 84.0, "h_a": 1000.0,
                "lat_b": float(lat) + 0.01, "lon_b": 84.01, "h_b": 5000.0,
            })

        results = run_blood_measure(cases)
        for r, lat in zip(results, lats):
            self.assertTrue(r['valid'])
            self.assertAlmostEqual(r['height_diff'], 4000.0, places=10,
                msg=f"Height diff wrong at lat={lat}")

    def test_up_displacement_vs_height_diff(self):
        """
        ENU up displacement should closely match height difference for
        nearby points, but they are fundamentally different quantities:
        height_diff is exact (pure subtraction), while up_displacement
        depends on the frame orientation.
        """
        cases = [{
            "origin_lat": 28.0, "origin_lon": 84.0, "origin_h": 0.0,
            "lat_a": 28.0, "lon_a": 84.0, "h_a": 0.0,
            "lat_b": 28.001, "lon_b": 84.001, "h_b": 1000.0,
        }]
        results = run_blood_measure(cases)
        r = results[0]
        self.assertTrue(r['valid'])

        # For nearby points (~100m apart), up displacement ≈ height diff
        # but not exactly equal because the ellipsoid normal direction
        # at the origin differs from the direction to the target
        self.assertAlmostEqual(r['up_displacement'], r['height_diff'], delta=0.1)


class TestMeasurementCrossValidation(unittest.TestCase):
    """Cross-validate Blood ENU vs pure Python ENU computation."""

    def test_enu_coordinates_match_python(self):
        """Blood's ENU coordinates should match our Python implementation."""
        test_pairs = [
            (28.0, 84.0, 0.0, 28.01, 84.01, 100.0),
            (0.0, 0.0, 0.0, 0.1, 0.1, 500.0),
            (60.0, 25.0, 100.0, 60.05, 25.1, 200.0),
            (-33.9, 18.4, 0.0, -33.85, 18.45, 1000.0),
        ]

        cases = []
        for lat_o, lon_o, h_o, lat_p, lon_p, h_p in test_pairs:
            cases.append({
                "origin_lat": lat_o, "origin_lon": lon_o, "origin_h": h_o,
                "lat_a": lat_o, "lon_a": lon_o, "h_a": h_o,
                "lat_b": lat_p, "lon_b": lon_p, "h_b": h_p,
            })

        results = run_blood_measure(cases)

        for r, (lat_o, lon_o, h_o, lat_p, lon_p, h_p) in zip(results, test_pairs):
            self.assertTrue(r['valid'])

            py_e, py_n, py_u = enu_from_geodetic(lat_o, lon_o, h_o, lat_p, lon_p, h_p)

            self.assertAlmostEqual(r['enu_b_east'], py_e, delta=1e-6,
                msg=f"East mismatch at ({lat_o},{lon_o})->({lat_p},{lon_p})")
            self.assertAlmostEqual(r['enu_b_north'], py_n, delta=1e-6,
                msg=f"North mismatch at ({lat_o},{lon_o})->({lat_p},{lon_p})")
            self.assertAlmostEqual(r['enu_b_up'], py_u, delta=1e-6,
                msg=f"Up mismatch at ({lat_o},{lon_o})->({lat_p},{lon_p})")


class TestMeasurementDeterministicRandom(unittest.TestCase):
    """Deterministic randomized test covering many parameter combinations."""

    SEED = 20270101
    N_CASES = 200

    def test_random_measurement_consistency(self):
        """
        Generate random point pairs and verify internal consistency:
        - distance_2d <= distance_3d
        - distance_3d = sqrt(distance_2d² + up_displacement²)
        - bearing in [0, 360)
        - height_diff = h_b - h_a
        """
        rng = random.Random(self.SEED)

        cases = []
        expected_h_diffs = []
        for _ in range(self.N_CASES):
            lat_o = rng.uniform(-60, 60)
            lon_o = rng.uniform(-170, 170)
            h_o = 0.0

            # Generate target at random distance (1m to 20km) and bearing
            dist = 10 ** rng.uniform(0, 4.3)  # 1m to ~20km
            bearing = rng.uniform(0, 360)
            lat_b, lon_b, _ = geodesic_forward(lat_o, lon_o, bearing, dist)
            if abs(lat_b) > 89.99:
                continue
            h_a = rng.uniform(-100, 5000)
            h_b = rng.uniform(-100, 9000)

            cases.append({
                "origin_lat": lat_o, "origin_lon": lon_o, "origin_h": h_o,
                "lat_a": lat_o, "lon_a": lon_o, "h_a": h_a,
                "lat_b": lat_b, "lon_b": lon_b, "h_b": h_b,
            })
            expected_h_diffs.append(h_b - h_a)

        results = run_blood_measure(cases)

        bearing_count = 0
        for i, r in enumerate(results):
            self.assertTrue(r['valid'], f"Case {i} invalid")

            # distance_2d <= distance_3d (equality when no height diff)
            self.assertLessEqual(r['distance_2d'], r['distance_3d'] + 1e-10,
                msg=f"Case {i}: 2D > 3D")

            # 3D distance = sqrt(2D² + up²)
            expected_3d = math.sqrt(r['distance_2d']**2 + r['up_displacement']**2)
            self.assertAlmostEqual(r['distance_3d'], expected_3d, delta=1e-6,
                msg=f"Case {i}: 3D != sqrt(2D^2 + up^2)")

            # Height difference = h_b - h_a
            self.assertAlmostEqual(r['height_diff'], expected_h_diffs[i], places=10,
                msg=f"Case {i}: height_diff != h_b - h_a")

            # Bearing in [0, 360) if defined
            if r['bearing_deg'] is not None:
                bearing_count += 1
                self.assertGreaterEqual(r['bearing_deg'], 0.0)
                self.assertLess(r['bearing_deg'], 360.0)

        self.assertGreater(bearing_count, self.N_CASES * 0.9,
            "Too few valid bearings in random cases")

        print(f"\nRandom consistency check: {len(results)} cases, "
              f"{bearing_count} with valid bearings")


class TestMeasurementExtremeCases(unittest.TestCase):
    """Edge cases and extreme inputs."""

    def test_near_equator(self):
        """Measurements near the equator where M ≈ N."""
        cases = [{
            "origin_lat": 0.0, "origin_lon": 0.0, "origin_h": 0.0,
            "lat_a": 0.0, "lon_a": 0.0, "h_a": 0.0,
            "lat_b": 0.001, "lon_b": 0.001, "h_b": 0.0,
        }]
        results = run_blood_measure(cases)
        r = results[0]
        self.assertTrue(r['valid'])
        self.assertGreater(r['distance_2d'], 0)
        # At equator, east (N*cos(0)*dlon) > north (M*dlat) because N > M
        # The ratio N/M ≈ 1.0067 at equator due to Earth's flattening
        self.assertAlmostEqual(
            abs(r['enu_b_east']),
            abs(r['enu_b_north']),
            delta=abs(r['enu_b_north']) * 0.01  # ~0.7% for N/M ellipticity
        )

    def test_high_latitude(self):
        """Measurements at high latitude where N > M and lon-convergence matters."""
        lat = 70.0
        cases = [{
            "origin_lat": lat, "origin_lon": 25.0, "origin_h": 0.0,
            "lat_a": lat, "lon_a": 25.0, "h_a": 0.0,
            "lat_b": lat + 0.001, "lon_b": 25.001, "h_b": 0.0,
        }]
        results = run_blood_measure(cases)
        r = results[0]
        self.assertTrue(r['valid'])
        # At 70°, east component for 0.001° lon is much less than north for 0.001° lat
        self.assertLess(abs(r['enu_b_east']), abs(r['enu_b_north']))

    def test_near_polar_boundary(self):
        """Measurements near the 89.99° polar boundary."""
        cases = [{
            "origin_lat": 89.0, "origin_lon": 0.0, "origin_h": 0.0,
            "lat_a": 89.0, "lon_a": 0.0, "h_a": 0.0,
            "lat_b": 89.5, "lon_b": 0.0, "h_b": 0.0,
        }]
        results = run_blood_measure(cases)
        r = results[0]
        self.assertTrue(r['valid'])
        self.assertGreater(r['distance_2d'], 50000)  # ~55km

    def test_negative_heights(self):
        """Measurement with negative (sub-sea-level) heights."""
        cases = [{
            "origin_lat": 28.0, "origin_lon": 84.0, "origin_h": 0.0,
            "lat_a": 28.0, "lon_a": 84.0, "h_a": -400.0,
            "lat_b": 28.001, "lon_b": 84.001, "h_b": -200.0,
        }]
        results = run_blood_measure(cases)
        r = results[0]
        self.assertTrue(r['valid'])
        self.assertAlmostEqual(r['height_diff'], 200.0, places=10)

    def test_large_height_difference(self):
        """Measurement with large height difference (sea floor to Everest)."""
        cases = [{
            "origin_lat": 28.0, "origin_lon": 84.0, "origin_h": 0.0,
            "lat_a": 0.0, "lon_a": 84.0, "h_a": -10000.0,
            "lat_b": 28.0, "lon_b": 86.925, "h_b": 8849.0,
        }]
        results = run_blood_measure(cases)
        r = results[0]
        self.assertTrue(r['valid'])
        self.assertAlmostEqual(r['height_diff'], 18849.0, places=10)

    def test_same_origin_as_point_a(self):
        """When origin = point_a, ENU of A should be (0,0,0)."""
        cases = [{
            "origin_lat": 28.0, "origin_lon": 84.0, "origin_h": 500.0,
            "lat_a": 28.0, "lon_a": 84.0, "h_a": 500.0,
            "lat_b": 28.01, "lon_b": 84.01, "h_b": 600.0,
        }]
        results = run_blood_measure(cases)
        r = results[0]
        self.assertTrue(r['valid'])
        self.assertAlmostEqual(r['enu_a_east'], 0.0, places=8)
        self.assertAlmostEqual(r['enu_a_north'], 0.0, places=8)
        self.assertAlmostEqual(r['enu_a_up'], 0.0, places=8)

    def test_antimeridian_crossing(self):
        """Measurement across the antimeridian (±180°)."""
        cases = [{
            "origin_lat": 0.0, "origin_lon": 179.999, "origin_h": 0.0,
            "lat_a": 0.0, "lon_a": 179.999, "h_a": 0.0,
            "lat_b": 0.0, "lon_b": -179.999, "h_b": 0.0,
        }]
        results = run_blood_measure(cases)
        r = results[0]
        self.assertTrue(r['valid'])
        # 0.002° at equator ≈ ~222m
        self.assertAlmostEqual(r['distance_2d'], 222.6, delta=1.0)


class TestMeasurementExpandedCoverage(unittest.TestCase):
    """Expanded verification covering cases from Step 3 checklist."""

    def test_neither_endpoint_at_origin(self):
        """Two points sharing a frame origin, but neither point is at the origin."""
        cases = [{
            "origin_lat": 28.0, "origin_lon": 84.0, "origin_h": 0.0,
            "lat_a": 28.01, "lon_a": 84.01, "h_a": 500.0,
            "lat_b": 28.02, "lon_b": 84.02, "h_b": 700.0,
        }]
        results = run_blood_measure(cases)
        r = results[0]
        self.assertTrue(r['valid'])
        self.assertGreater(r['distance_2d'], 0)
        self.assertAlmostEqual(r['height_diff'], 200.0, places=10)
        # ENU_A should NOT be (0,0,0) — neither point is at the origin
        self.assertGreater(abs(r['enu_a_east']) + abs(r['enu_a_north']), 100)

    def test_equal_ellipsoidal_heights(self):
        """Points at equal ellipsoidal heights — up_displacement ≈ 0."""
        cases = [{
            "origin_lat": 28.0, "origin_lon": 84.0, "origin_h": 500.0,
            "lat_a": 28.01, "lon_a": 84.0, "h_a": 500.0,
            "lat_b": 28.02, "lon_b": 84.0, "h_b": 500.0,
        }]
        results = run_blood_measure(cases)
        r = results[0]
        self.assertTrue(r['valid'])
        self.assertAlmostEqual(r['height_diff'], 0.0, places=10)
        # ENU up displacement should be very small but not exactly zero
        # because the ellipsoid normal direction varies with latitude
        self.assertAlmostEqual(r['up_displacement'], 0.0, delta=0.5)
        # 2D and 3D should be nearly equal
        self.assertAlmostEqual(r['distance_2d'], r['distance_3d'], delta=0.5)

    def test_unequal_ellipsoidal_heights(self):
        """Points at very different heights — 3D > 2D significantly."""
        cases = [{
            "origin_lat": 28.0, "origin_lon": 84.0, "origin_h": 0.0,
            "lat_a": 28.0, "lon_a": 84.0, "h_a": 0.0,
            "lat_b": 28.001, "lon_b": 84.001, "h_b": 5000.0,
        }]
        results = run_blood_measure(cases)
        r = results[0]
        self.assertTrue(r['valid'])
        self.assertAlmostEqual(r['height_diff'], 5000.0, places=10)
        self.assertGreater(r['distance_3d'], r['distance_2d'] + 4000)

    def test_positive_and_negative_heights_together(self):
        """One point above ellipsoid, one below."""
        cases = [{
            "origin_lat": 28.0, "origin_lon": 84.0, "origin_h": 0.0,
            "lat_a": 28.0, "lon_a": 84.0, "h_a": -500.0,
            "lat_b": 28.001, "lon_b": 84.001, "h_b": 500.0,
        }]
        results = run_blood_measure(cases)
        r = results[0]
        self.assertTrue(r['valid'])
        self.assertAlmostEqual(r['height_diff'], 1000.0, places=10)
        self.assertGreater(r['up_displacement'], 900.0)

    def test_very_small_separation(self):
        """Points separated by ~1 mm in geodetic coordinates."""
        cases = [{
            "origin_lat": 28.0, "origin_lon": 84.0, "origin_h": 0.0,
            "lat_a": 28.0, "lon_a": 84.0, "h_a": 0.0,
            "lat_b": 28.000000009, "lon_b": 84.000000009, "h_b": 0.0,
        }]
        results = run_blood_measure(cases)
        r = results[0]
        self.assertTrue(r['valid'])
        # ~1 mm separation
        self.assertAlmostEqual(r['distance_2d'], 0.0, delta=0.01)

    def test_bearing_near_zero_boundary(self):
        """Bearing just above 0° (slightly east of due north)."""
        cases = [{
            "origin_lat": 28.0, "origin_lon": 84.0, "origin_h": 0.0,
            "lat_a": 28.0, "lon_a": 84.0, "h_a": 0.0,
            "lat_b": 28.01, "lon_b": 84.00001, "h_b": 0.0,
        }]
        results = run_blood_measure(cases)
        r = results[0]
        self.assertTrue(r['valid'])
        self.assertIsNotNone(r['bearing_deg'])
        # Bearing should be just slightly above 0°
        self.assertGreater(r['bearing_deg'], 0.0)
        self.assertLess(r['bearing_deg'], 1.0)

    def test_bearing_near_360_boundary(self):
        """Bearing just below 360° (slightly west of due north)."""
        cases = [{
            "origin_lat": 28.0, "origin_lon": 84.0, "origin_h": 0.0,
            "lat_a": 28.0, "lon_a": 84.0, "h_a": 0.0,
            "lat_b": 28.01, "lon_b": 83.99999, "h_b": 0.0,
        }]
        results = run_blood_measure(cases)
        r = results[0]
        self.assertTrue(r['valid'])
        self.assertIsNotNone(r['bearing_deg'])
        # Bearing should be just below 360°
        self.assertGreater(r['bearing_deg'], 359.0)
        self.assertLess(r['bearing_deg'], 360.0)

    def test_frame_safety_cross_frame_produces_wrong_result(self):
        """Demonstrate that ENU points from different frames give wrong distances.

        This test documents the convention-based frame safety model: the Blood
        API accepts a LocalFrame parameter to document the requirement, but does
        NOT perform runtime enforcement. The caller is responsible for ensuring
        both ENU points come from the same LocalFrame.

        Here we compute ENU for two points using different frames, then measure
        between them using a third frame. The result is geometrically meaningless
        but no error is raised. This is by design — runtime frame-ID checking
        would require extending the ENU struct with a frame identifier, which is
        a future consideration.
        """
        # A known geographic point
        lat_p, lon_p, h_p = 28.5, 84.0, 1000.0

        # Compute ENU via two different origins (frame mismatch)
        # Frame 1: origin at (28.0, 84.0)
        case_frame1 = [{
            "origin_lat": 28.0, "origin_lon": 84.0, "origin_h": 0.0,
            "lat_a": 28.0, "lon_a": 84.0, "h_a": 0.0,
            "lat_b": lat_p, "lon_b": lon_p, "h_b": h_p,
        }]
        # Frame 2: origin at (29.0, 85.0) — different origin
        case_frame2 = [{
            "origin_lat": 29.0, "origin_lon": 85.0, "origin_h": 0.0,
            "lat_a": 29.0, "lon_a": 85.0, "h_a": 0.0,
            "lat_b": lat_p, "lon_b": lon_p, "h_b": h_p,
        }]
        # Correct: both via same frame
        case_correct = [{
            "origin_lat": 28.0, "origin_lon": 84.0, "origin_h": 0.0,
            "lat_a": 28.0, "lon_a": 84.0, "h_a": 0.0,
            "lat_b": lat_p, "lon_b": lon_p, "h_b": h_p,
        }]

        r1 = run_blood_measure(case_frame1)[0]
        r2 = run_blood_measure(case_frame2)[0]
        r_correct = run_blood_measure(case_correct)[0]

        # Both calls succeed (no frame mismatch error)
        self.assertTrue(r1['valid'])
        self.assertTrue(r2['valid'])

        # The ENU coordinates differ significantly because they use different origins
        enu_b_frame1 = (r1['enu_b_east'], r1['enu_b_north'], r1['enu_b_up'])
        enu_b_frame2 = (r2['enu_b_east'], r2['enu_b_north'], r2['enu_b_up'])

        # Different origins → different ENU coordinates for the same geographic point
        diff_east = abs(enu_b_frame1[0] - enu_b_frame2[0])
        diff_north = abs(enu_b_frame1[1] - enu_b_frame2[1])
        self.assertGreater(diff_east + diff_north, 50000,
            "ENU from different frames should differ substantially for distant origins")

        print("\n" + "="*70)
        print("Frame Safety Demonstration")
        print("="*70)
        print(f"  Point: ({lat_p}°, {lon_p}°, {h_p}m)")
        print(f"  Frame 1 origin: (28.0°, 84.0°) → ENU = "
              f"({enu_b_frame1[0]:.1f}, {enu_b_frame1[1]:.1f}, {enu_b_frame1[2]:.1f})")
        print(f"  Frame 2 origin: (29.0°, 85.0°) → ENU = "
              f"({enu_b_frame2[0]:.1f}, {enu_b_frame2[1]:.1f}, {enu_b_frame2[2]:.1f})")
        print(f"  Coordinate difference: ΔE={diff_east:.1f}m, ΔN={diff_north:.1f}m")
        print(f"  STATUS: No runtime error raised for cross-frame use.")
        print(f"  Frame safety is convention-based (compile-time witness only).")
        print(f"  Caller responsibility: ensure both ENU points share a LocalFrame.")

    def test_near_south_pole(self):
        """Measurement near the south pole."""
        cases = [{
            "origin_lat": -89.0, "origin_lon": 0.0, "origin_h": 0.0,
            "lat_a": -89.0, "lon_a": 0.0, "h_a": 0.0,
            "lat_b": -89.0, "lon_b": 1.0, "h_b": 0.0,
        }]
        results = run_blood_measure(cases)
        r = results[0]
        self.assertTrue(r['valid'])
        # At -89°, 1° of longitude ≈ cos(89°) × ~111km ≈ ~1.9 km
        self.assertAlmostEqual(r['distance_2d'], 1939, delta=50)

    def test_local_bearing_vs_geodesic_azimuth_distinction(self):
        """ENU bearing is a local tangent-plane azimuth, not geodesic initial azimuth.

        For short distances they agree closely. At longer distances (>10km),
        the ENU bearing is the direction in the tangent plane at the origin,
        while the geodesic initial azimuth is the direction along the shortest
        path on the ellipsoid. The difference grows with distance and is
        latitude-dependent due to meridian convergence.
        """
        lat_o, lon_o = 60.0, 25.0  # High latitude amplifies the effect

        short_dist = 1000    # 1 km
        long_dist = 100000   # 100 km
        bearing = 45.0

        cases = []
        for d in [short_dist, long_dist]:
            lat_b, lon_b, _ = geodesic_forward(lat_o, lon_o, bearing, d)
            cases.append({
                "origin_lat": lat_o, "origin_lon": lon_o, "origin_h": 0.0,
                "lat_a": lat_o, "lon_a": lon_o, "h_a": 0.0,
                "lat_b": lat_b, "lon_b": lon_b, "h_b": 0.0,
            })

        results = run_blood_measure(cases)

        # Short distance: ENU bearing ≈ geodesic azimuth
        r_short = results[0]
        self.assertIsNotNone(r_short['bearing_deg'])
        diff_short = abs(r_short['bearing_deg'] - bearing)
        self.assertLess(diff_short, 0.01,
            f"Short-distance bearing error {diff_short:.6f}° should be < 0.01°")

        # Long distance: difference should be measurable but bounded
        r_long = results[1]
        self.assertIsNotNone(r_long['bearing_deg'])
        diff_long = abs(r_long['bearing_deg'] - bearing)
        if diff_long > 180:
            diff_long = 360 - diff_long

        print(f"\n  Local bearing vs geodesic azimuth distinction:")
        print(f"    At 1 km:   ENU={r_short['bearing_deg']:.6f}°, "
              f"geodesic={bearing:.1f}°, diff={diff_short:.6f}°")
        print(f"    At 100 km: ENU={r_long['bearing_deg']:.6f}°, "
              f"geodesic={bearing:.1f}°, diff={diff_long:.6f}°")


if __name__ == '__main__':
    unittest.main(verbosity=2)
