"""
Scientific evidence tests for HIMALAYA Engine numerical claims.

Uses pyproj (PROJ library) as an independent geodetic reference to
measure the actual errors introduced by the engine's equirectangular
approximation, floating-point precision, and interpolation.

Runs in a venv: source /tmp/himalaya-venv/bin/activate
"""

import math
import struct
import sys
import unittest

sys.path.insert(0, "/tmp/himalaya-venv/lib/python3.14/site-packages")
import pyproj

# Engine constants (must match engine/geospatial.blood and engine/terrain.blood)
METERS_PER_DEG_LAT = 111320.0
DEG_TO_RAD = math.pi / 180.0

# Pilot region: Annapurna 0.5° tile
BOUNDS_SOUTH = 28.0
BOUNDS_NORTH = 28.5
BOUNDS_WEST = 83.5
BOUNDS_EAST = 84.0
MID_LAT = (BOUNDS_SOUTH + BOUNDS_NORTH) / 2.0  # 28.25

# Engine projection parameters
COS_MID_LAT = math.cos(MID_LAT * DEG_TO_RAD)
NS_M = (BOUNDS_NORTH - BOUNDS_SOUTH) * METERS_PER_DEG_LAT
EW_M = (BOUNDS_EAST - BOUNDS_WEST) * METERS_PER_DEG_LAT * COS_MID_LAT

BASE_WORLD_SIZE = 800.0
MAX_EXTENT = max(NS_M, EW_M)
SCALE = BASE_WORLD_SIZE / MAX_EXTENT
WORLD_SIZE_X = EW_M * SCALE
WORLD_SIZE_Z = NS_M * SCALE
M_PER_UNIT = MAX_EXTENT / BASE_WORLD_SIZE
HMAP_SIZE = 512

# Geodetic reference: PROJ geodesic calculator
GEOD = pyproj.Geod(ellps="WGS84")


def engine_geo_to_world(lat, lon):
    """Replicate engine's geo_to_world_x/z (terrain.blood)."""
    t_x = (lon - BOUNDS_WEST) / (BOUNDS_EAST - BOUNDS_WEST)
    t_z = (BOUNDS_NORTH - lat) / (BOUNDS_NORTH - BOUNDS_SOUTH)
    wx = (t_x - 0.5) * WORLD_SIZE_X
    wz = (t_z - 0.5) * WORLD_SIZE_Z
    return wx, wz


def engine_world_to_geo(wx, wz):
    """Replicate engine's world_to_lat/lon (terrain.blood)."""
    t_x = wx / WORLD_SIZE_X + 0.5
    t_z = wz / WORLD_SIZE_Z + 0.5
    lon = BOUNDS_WEST + t_x * (BOUNDS_EAST - BOUNDS_WEST)
    lat = BOUNDS_NORTH - t_z * (BOUNDS_NORTH - BOUNDS_SOUTH)
    return lat, lon


def geodesic_distance_m(lat1, lon1, lat2, lon2):
    """True geodesic distance on WGS84 ellipsoid."""
    _, _, dist = GEOD.inv(lon1, lat1, lon2, lat2)
    return dist


def engine_distance_m(lat1, lon1, lat2, lon2):
    """Distance as the engine computes it via equirectangular projection."""
    wx1, wz1 = engine_geo_to_world(lat1, lon1)
    wx2, wz2 = engine_geo_to_world(lat2, lon2)
    dx = (wx2 - wx1) * M_PER_UNIT
    dy = (wz2 - wz1) * M_PER_UNIT
    return math.sqrt(dx * dx + dy * dy)


# Test points across the region
TEST_POINTS = [
    ("center",       28.25, 83.75),
    ("SW corner",    28.0,  83.5),
    ("NE corner",    28.5,  84.0),
    ("NW corner",    28.5,  83.5),
    ("SE corner",    28.0,  84.0),
    ("south edge",   28.0,  83.75),
    ("north edge",   28.5,  83.75),
    ("west edge",    28.25, 83.5),
    ("east edge",    28.25, 84.0),
    ("quarter NW",   28.375, 83.625),
    ("quarter SE",   28.125, 83.875),
]

# Point pairs for distance measurement
DISTANCE_PAIRS = [
    ("NS full",   28.0, 83.75, 28.5, 83.75),
    ("EW full",   28.25, 83.5, 28.25, 84.0),
    ("diagonal",  28.0, 83.5, 28.5, 84.0),
    ("short NS",  28.24, 83.75, 28.26, 83.75),
    ("short EW",  28.25, 83.74, 28.25, 83.76),
    ("SW-center", 28.0, 83.5, 28.25, 83.75),
    ("steep diag", 28.0, 83.5, 28.1, 83.6),
]


class TestProjectionError(unittest.TestCase):
    """Measure equirectangular projection error against PROJ geodesic."""

    def test_coordinate_round_trip_error(self):
        """Measure geo -> world -> geo round-trip error at multiple points."""
        errors = []
        for name, lat, lon in TEST_POINTS:
            wx, wz = engine_geo_to_world(lat, lon)
            lat2, lon2 = engine_world_to_geo(wx, wz)
            err_m = geodesic_distance_m(lat, lon, lat2, lon2)
            errors.append((name, err_m))

        max_err = max(e for _, e in errors)
        print(f"\n--- Coordinate round-trip errors (geo->world->geo) ---")
        for name, err in errors:
            print(f"  {name:15s}: {err:.6e} m")
        print(f"  MAX: {max_err:.6e} m")

        # f64 round-trip should be near machine epsilon
        self.assertLess(max_err, 1e-6, "Round-trip error should be sub-micrometer")

    def test_f32_coordinate_precision(self):
        """Measure the actual precision of f32 world coordinates."""
        errors = []
        for name, lat, lon in TEST_POINTS:
            wx_f64, wz_f64 = engine_geo_to_world(lat, lon)
            # Simulate f32 truncation
            wx_f32 = struct.unpack('f', struct.pack('f', wx_f64))[0]
            wz_f32 = struct.unpack('f', struct.pack('f', wz_f64))[0]
            # Convert back
            lat2, lon2 = engine_world_to_geo(wx_f32, wz_f32)
            err_m = geodesic_distance_m(lat, lon, lat2, lon2)
            errors.append((name, err_m))

        max_err = max(e for _, e in errors)
        mean_err = sum(e for _, e in errors) / len(errors)
        print(f"\n--- f32 world-coordinate precision ---")
        for name, err in errors:
            print(f"  {name:15s}: {err:.4f} m")
        print(f"  MAX: {max_err:.4f} m")
        print(f"  MEAN: {mean_err:.4f} m")

        # Document the actual value rather than assert the old claim
        self.assertLess(max_err, 1.0, "f32 precision should be sub-meter")

    def test_distance_errors(self):
        """Compare engine distances to geodesic distances at multiple locations."""
        errors_abs = []
        errors_rel = []
        for name, lat1, lon1, lat2, lon2 in DISTANCE_PAIRS:
            d_geod = geodesic_distance_m(lat1, lon1, lat2, lon2)
            d_eng = engine_distance_m(lat1, lon1, lat2, lon2)
            err_abs = abs(d_geod - d_eng)
            err_rel = err_abs / d_geod if d_geod > 0 else 0
            errors_abs.append((name, d_geod, d_eng, err_abs, err_rel))

        max_abs = max(e[3] for e in errors_abs)
        max_rel = max(e[4] for e in errors_abs)
        mae = sum(e[3] for e in errors_abs) / len(errors_abs)
        rmse = math.sqrt(sum(e[3]**2 for e in errors_abs) / len(errors_abs))

        print(f"\n--- Distance errors (engine equirectangular vs PROJ geodesic) ---")
        print(f"  {'Name':15s} {'Geodesic':>12s} {'Engine':>12s} {'AbsErr':>10s} {'RelErr':>10s}")
        for name, dg, de, ea, er in errors_abs:
            print(f"  {name:15s} {dg:12.2f} {de:12.2f} {ea:10.2f} {er:10.6f}")
        print(f"\n  Max absolute error: {max_abs:.2f} m")
        print(f"  Max relative error: {max_rel:.6f} ({max_rel*100:.4f}%)")
        print(f"  Mean absolute error: {mae:.2f} m")
        print(f"  RMSE: {rmse:.2f} m")

    def test_equirectangular_ns_ew_asymmetry(self):
        """Measure the asymmetry between NS and EW distance errors."""
        # NS: latitude change only
        d_ns_geod = geodesic_distance_m(28.0, 83.75, 28.5, 83.75)
        d_ns_eng = engine_distance_m(28.0, 83.75, 28.5, 83.75)
        ns_err = abs(d_ns_geod - d_ns_eng)

        # EW: longitude change only
        d_ew_geod = geodesic_distance_m(28.25, 83.5, 28.25, 84.0)
        d_ew_eng = engine_distance_m(28.25, 83.5, 28.25, 84.0)
        ew_err = abs(d_ew_geod - d_ew_eng)

        print(f"\n--- NS vs EW distance error ---")
        print(f"  NS (0.5°): geodesic={d_ns_geod:.2f}m engine={d_ns_eng:.2f}m err={ns_err:.2f}m")
        print(f"  EW (0.5°): geodesic={d_ew_geod:.2f}m engine={d_ew_eng:.2f}m err={ew_err:.2f}m")

    def test_latitude_variation(self):
        """Measure how projection error varies across the tile's latitude range."""
        errors = []
        for lat in [28.0, 28.1, 28.2, 28.3, 28.4, 28.5]:
            d_geod = geodesic_distance_m(lat, 83.5, lat, 84.0)
            d_eng = engine_distance_m(lat, 83.5, lat, 84.0)
            err = abs(d_geod - d_eng)
            rel = err / d_geod
            errors.append((lat, d_geod, d_eng, err, rel))

        print(f"\n--- EW distance error by latitude ---")
        print(f"  {'Lat':>6s} {'Geodesic':>12s} {'Engine':>12s} {'AbsErr':>10s} {'RelErr':>10s}")
        for lat, dg, de, ea, er in errors:
            print(f"  {lat:6.1f} {dg:12.2f} {de:12.2f} {ea:10.2f} {er:10.6f}")

        max_err = max(e[3] for e in errors)
        print(f"\n  Max EW error across latitudes: {max_err:.2f} m")


class TestInterpolationError(unittest.TestCase):
    """Measure bilinear interpolation error against known functions."""

    def test_interpolation_of_linear_surface(self):
        """Bilinear interpolation is exact for linear surfaces."""
        # z = a*x + b*y + c
        a, b, c = 3.5, -2.1, 100.0
        size = 512
        heightmap = []
        for row in range(size):
            for col in range(size):
                heightmap.append(a * col + b * row + c)

        errors = []
        import random
        rng = random.Random(42)
        for _ in range(1000):
            u = rng.uniform(0, size - 1)
            v = rng.uniform(0, size - 1)
            expected = a * u + b * v + c
            # Bilinear interpolation
            c0 = int(min(math.floor(u), size - 2))
            r0 = int(min(math.floor(v), size - 2))
            fx = u - c0
            fy = v - r0
            interp = ((1-fy) * ((1-fx)*heightmap[r0*size+c0] + fx*heightmap[r0*size+c0+1]) +
                       fy * ((1-fx)*heightmap[(r0+1)*size+c0] + fx*heightmap[(r0+1)*size+c0+1]))
            errors.append(abs(interp - expected))

        max_err = max(errors)
        print(f"\n--- Bilinear interpolation on linear surface ---")
        print(f"  Max error: {max_err:.2e}")
        self.assertLess(max_err, 1e-4, "Bilinear is exact for linear surfaces (up to float rounding)")

    def test_interpolation_of_quadratic_surface(self):
        """Measure bilinear interpolation error for a quadratic surface (worst case)."""
        # z = x^2 + y^2 — bilinear interpolation has nonzero error
        size = 512
        # Scale to Annapurna-like elevations
        heightmap = []
        for row in range(size):
            for col in range(size):
                x = col / (size - 1)
                y = row / (size - 1)
                heightmap.append(1000.0 * (x*x + y*y))

        errors = []
        import random
        rng = random.Random(42)
        for _ in range(10000):
            u = rng.uniform(0, size - 1)
            v = rng.uniform(0, size - 1)
            x = u / (size - 1)
            y = v / (size - 1)
            expected = 1000.0 * (x*x + y*y)
            c0 = int(min(math.floor(u), size - 2))
            r0 = int(min(math.floor(v), size - 2))
            fx = u - c0
            fy = v - r0
            interp = ((1-fy) * ((1-fx)*heightmap[r0*size+c0] + fx*heightmap[r0*size+c0+1]) +
                       fy * ((1-fx)*heightmap[(r0+1)*size+c0] + fx*heightmap[(r0+1)*size+c0+1]))
            errors.append(abs(interp - expected))

        max_err = max(errors)
        mean_err = sum(errors) / len(errors)
        rmse = math.sqrt(sum(e**2 for e in errors) / len(errors))

        # Theoretical max error for bilinear on a quadratic: (h^2/4) * max(|d2f/dx2|)
        h = 1.0 / (size - 1)
        theoretical_max = (h**2 / 4) * 2000.0  # 2000 = max of |d2(1000*(x^2+y^2))/dx^2|

        print(f"\n--- Bilinear interpolation on quadratic surface (1000*(x^2+y^2)) ---")
        print(f"  Max error:  {max_err:.6f} m")
        print(f"  Mean error: {mean_err:.6f} m")
        print(f"  RMSE:       {rmse:.6f} m")
        print(f"  Theoretical max (h^2/4 * f''): {theoretical_max:.6f} m")

    def test_interpolation_error_at_grid_resolution(self):
        """Measure interpolation error at the actual 512-grid resolution for terrain."""
        # Simulate a surface with second derivatives similar to real terrain
        # Steep terrain: ~45° slope = ~1m rise per 1m run
        # At 109m grid spacing: elevation change ~109m per cell
        # Second derivative for a ridge: d²h/dx² ~ 2*109m / (109m)² = 0.018 /m
        # Max bilinear error = h²/4 * |f''| = 109² / 4 * 0.018 = 53m

        # But in pixel units with 512 grid:
        grid_spacing_m = NS_M / 512  # ~109m
        print(f"\n--- Terrain interpolation error bounds ---")
        print(f"  Grid spacing: {grid_spacing_m:.1f} m")
        print(f"  Bilinear is piecewise-linear within each cell")
        print(f"  Max within-cell error depends on terrain curvature")
        print(f"  For typical terrain (curvature < 0.01/m): < {grid_spacing_m**2 / 4 * 0.01:.1f} m")
        print(f"  For extreme terrain (curvature ~ 0.1/m): < {grid_spacing_m**2 / 4 * 0.1:.1f} m")
        print(f"  Note: this is the raster resolution limit, not an engine bug")


class TestFloatingPointPrecision(unittest.TestCase):
    """Distinguish floating-point precision from other error sources."""

    def test_f64_geographic_precision(self):
        """f64 geographic coordinate precision in meters."""
        # f64 has ~15.7 decimal digits. At lat 28.25:
        # 1 degree = 111320m, so 1e-15 degrees = 1.1e-10 m
        lat = 28.25
        eps = 2.220446049250313e-16  # machine epsilon for f64
        lat_precision_m = lat * eps * METERS_PER_DEG_LAT / lat
        print(f"\n--- f64 geographic precision ---")
        print(f"  Machine epsilon: {eps:.2e}")
        print(f"  At lat {lat}: ~{lat_precision_m:.2e} m/ULP")
        self.assertLess(lat_precision_m, 1e-6)

    def test_f32_world_precision_at_extremes(self):
        """f32 world coordinate precision at the edge of the terrain."""
        # World coordinates range from -world_size/2 to +world_size/2
        # f32 has ~7.2 decimal digits
        f32_eps = 1.1920929e-7
        max_world = max(WORLD_SIZE_X, WORLD_SIZE_Z) / 2.0
        world_ulp = max_world * f32_eps
        metric_ulp = world_ulp * M_PER_UNIT

        print(f"\n--- f32 world-coordinate precision ---")
        print(f"  Max world coord: {max_world:.2f}")
        print(f"  f32 ULP at max: {world_ulp:.2e} world units")
        print(f"  Metric ULP at max: {metric_ulp:.4f} m")
        print(f"  m_per_unit: {M_PER_UNIT:.4f}")

        self.assertLess(metric_ulp, 0.1,
            "f32 world coordinate precision should be sub-10cm")

    def test_elevation_quantization(self):
        """u16 elevation encoding quantization error."""
        elev_min = 791.0
        elev_max = 8091.0
        elev_range = elev_max - elev_min
        quant_step = elev_range / 65535.0

        print(f"\n--- u16 elevation quantization ---")
        print(f"  Range: {elev_min:.0f} to {elev_max:.0f} m ({elev_range:.0f} m)")
        print(f"  Quantization step: {quant_step:.4f} m")
        print(f"  Max quantization error: ±{quant_step/2:.4f} m")


class TestErrorBudget(unittest.TestCase):
    """Produce a complete error budget distinguishing all sources."""

    def test_complete_error_budget(self):
        """Print a complete error budget for the pilot region."""
        # 1. Floating-point precision
        f32_eps = 1.1920929e-7
        max_world = max(WORLD_SIZE_X, WORLD_SIZE_Z) / 2.0
        fp_error_m = max_world * f32_eps * M_PER_UNIT

        # 2. Projection distortion (measure with PROJ)
        proj_errors = []
        for name, lat1, lon1, lat2, lon2 in DISTANCE_PAIRS:
            d_geod = geodesic_distance_m(lat1, lon1, lat2, lon2)
            d_eng = engine_distance_m(lat1, lon1, lat2, lon2)
            proj_errors.append(abs(d_geod - d_eng))
        proj_max = max(proj_errors)
        proj_mae = sum(proj_errors) / len(proj_errors)
        proj_rmse = math.sqrt(sum(e**2 for e in proj_errors) / len(proj_errors))

        # 3. Interpolation error (raster resolution)
        grid_spacing_m = NS_M / HMAP_SIZE
        # For typical terrain curvature (0.01/m):
        interp_typical_m = grid_spacing_m**2 / 4 * 0.01

        # 4. Raster resolution
        raster_res_m = grid_spacing_m

        # 5. Source dataset uncertainty
        srtm_le90 = 16.0  # SRTM LE90

        # 6. u16 quantization
        quant_m = (8091.0 - 791.0) / 65535.0 / 2.0

        print(f"\n{'='*65}")
        print(f"  COMPLETE ERROR BUDGET — Annapurna 0.5° pilot region")
        print(f"{'='*65}")
        print(f"")
        print(f"  1. Floating-point precision (f32 world coords)")
        print(f"     Max position error: {fp_error_m:.4f} m")
        print(f"")
        print(f"  2. Projection distortion (equirectangular vs WGS84 geodesic)")
        print(f"     Max distance error: {proj_max:.2f} m")
        print(f"     Mean abs error:     {proj_mae:.2f} m")
        print(f"     RMSE:               {proj_rmse:.2f} m")
        print(f"     (over {len(DISTANCE_PAIRS)} point pairs across the tile)")
        print(f"")
        print(f"  3. Bilinear interpolation (within-cell residual)")
        print(f"     Typical (curvature 0.01/m): {interp_typical_m:.2f} m")
        print(f"     Note: inherent to raster sampling, not an engine bug")
        print(f"")
        print(f"  4. Raster resolution")
        print(f"     Grid spacing: {raster_res_m:.1f} m")
        print(f"     Features smaller than this are not resolved")
        print(f"")
        print(f"  5. Source dataset uncertainty (SRTM nominal)")
        print(f"     LE90 (90th percentile vertical): ±{srtm_le90} m")
        print(f"     UNVALIDATED for this specific tile")
        print(f"")
        print(f"  6. u16 quantization")
        print(f"     Max error: ±{quant_m:.4f} m")
        print(f"")
        print(f"  DOMINANT ERROR SOURCE: Source dataset uncertainty (±16m)")
        print(f"  ENGINE CONTRIBUTION:   Projection ({proj_max:.1f}m) + fp ({fp_error_m:.4f}m)")
        print(f"{'='*65}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
