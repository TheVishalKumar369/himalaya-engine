"""
Headless terrain loading tests for HIMALAYA Engine v0.2.0.

Tests the compiled Blood terrain_info binary and the headless
metadata/terrain loading APIs through synthetic fixtures.

All tests run without DISPLAY or WAYLAND_DISPLAY.
"""

import json
import math
import os
import struct
import subprocess
import tempfile
import unittest


TERRAIN_INFO = os.path.join("build", "terrain_info")


def parse_elevation_line(output):
    """Extract elevation value from terrain_info output.

    Returns (float, True) for a valid numeric elevation,
    ("NoData", True) if the output explicitly reports NoData,
    or (None, False) if no Elevation: line was found at all.
    """
    for line in output.split('\n'):
        stripped = line.strip()
        if not stripped.startswith("Elevation:"):
            continue
        rest = stripped[len("Elevation:"):].strip()
        if rest.startswith("NoData"):
            return ("NoData", True)
        # Expected format: "1234.5m (processed grid, bilinear)"
        if "m" not in rest:
            return (None, False)
        token = rest.split("m")[0].strip()
        try:
            return (float(token), True)
        except ValueError:
            return (None, False)
    return (None, False)


def gen_terrain_fixture(outdir, grid_size=32,
                        south=27.0, north=28.0,
                        west=85.0, east=86.0,
                        elev_min=100.0, elev_max=5000.0,
                        void_indices=None,
                        encoding="u16_le",
                        byte_order="little-endian"):
    """Generate a synthetic terrain dataset for testing."""
    os.makedirs(outdir, exist_ok=True)
    total = grid_size * grid_size
    elev_range = elev_max - elev_min

    heights = []
    for row in range(grid_size):
        for col in range(grid_size):
            u = col / max(grid_size - 1, 1)
            v = row / max(grid_size - 1, 1)
            dx = u - 0.5
            dy = v - 0.5
            dist = math.sqrt(dx*dx + dy*dy)
            elev = elev_min + elev_range * math.exp(-dist*dist * 8.0)
            heights.append(elev)

    mask = bytearray(b'\x01' * total)
    void_count = 0
    if void_indices:
        for idx in void_indices:
            if 0 <= idx < total:
                mask[idx] = 0
                heights[idx] = 0.0
                void_count += 1

    raw = bytearray()
    for h in heights:
        if elev_range > 0:
            normalized = max(0.0, min(1.0, (h - elev_min) / elev_range))
        else:
            normalized = 0.0
        u16_val = int(round(normalized * 65535))
        raw += struct.pack('<H', u16_val)

    base = f"test_{grid_size}"
    raw_path = os.path.join(outdir, f"{base}.raw")
    mask_path = os.path.join(outdir, f"{base}.mask")
    json_path = os.path.join(outdir, f"{base}.json")

    with open(raw_path, 'wb') as f:
        f.write(raw)
    with open(mask_path, 'wb') as f:
        f.write(mask)

    metadata = {
        "grid_size": grid_size,
        "elevation_min_m": elev_min,
        "elevation_max_m": elev_max,
        "bounds": {"south": south, "north": north, "west": west, "east": east},
        "void_count": void_count,
        "total_pixels": total,
        "nodata_u16": 0,
        "encoding": encoding,
        "byte_order": byte_order,
        "grid_registration": "pixel-is-area",
        "validation_status": "SYNTHETIC"
    }
    with open(json_path, 'w') as f:
        json.dump(metadata, f, indent=2)

    return json_path


def run_terrain_info(json_path, query_lat=None, query_lon=None):
    """Run terrain_info binary and return (stdout, stderr, returncode)."""
    env = dict(os.environ)
    env.pop("DISPLAY", None)
    env.pop("WAYLAND_DISPLAY", None)

    cmd = [TERRAIN_INFO, json_path]
    if query_lat is not None and query_lon is not None:
        cmd += ["--query", str(query_lat), str(query_lon)]

    result = subprocess.run(cmd, capture_output=True, text=True, env=env,
                            timeout=10)
    return result.stderr, result.returncode


class TestMetadataLoading(unittest.TestCase):
    """Test metadata JSON loading through terrain_info."""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp(prefix="himalaya_test_")

    def test_valid_metadata(self):
        json_path = gen_terrain_fixture(self.tmpdir)
        output, rc = run_terrain_info(json_path)
        self.assertEqual(rc, 0)
        self.assertIn("Grid size:", output)
        self.assertIn("32x32", output)
        self.assertIn("1024 pixels", output)

    def test_elevation_range_reported(self):
        json_path = gen_terrain_fixture(self.tmpdir, elev_min=0.0, elev_max=8848.0)
        output, rc = run_terrain_info(json_path)
        self.assertEqual(rc, 0)
        self.assertIn("0.0m to 8848.0m", output)

    def test_bounds_reported(self):
        json_path = gen_terrain_fixture(self.tmpdir)
        output, rc = run_terrain_info(json_path)
        self.assertEqual(rc, 0)
        self.assertIn("27.0000N", output)
        self.assertIn("28.0000N", output)
        self.assertIn("85.0000E", output)
        self.assertIn("86.0000E", output)

    def test_void_count_reported(self):
        json_path = gen_terrain_fixture(self.tmpdir, void_indices=[0, 1, 2])
        output, rc = run_terrain_info(json_path)
        self.assertEqual(rc, 0)
        self.assertIn("Void pixels:  3", output)
        self.assertIn("Valid pixels: 1021", output)

    def test_validation_status_reported(self):
        json_path = gen_terrain_fixture(self.tmpdir)
        output, rc = run_terrain_info(json_path)
        self.assertEqual(rc, 0)
        self.assertIn("SYNTHETIC", output)

    def test_extent_calculated(self):
        json_path = gen_terrain_fixture(self.tmpdir)
        output, rc = run_terrain_info(json_path)
        self.assertEqual(rc, 0)
        self.assertIn("km NS", output)
        self.assertIn("km EW", output)


class TestMissingMetadata(unittest.TestCase):
    """Test error handling for missing/invalid metadata."""

    def test_missing_file(self):
        output, rc = run_terrain_info("/nonexistent/path.json")
        self.assertEqual(rc, 0)
        self.assertIn("Cannot read metadata file", output)

    def test_malformed_json(self):
        tmpdir = tempfile.mkdtemp(prefix="himalaya_test_")
        bad_json = os.path.join(tmpdir, "bad.json")
        with open(bad_json, 'w') as f:
            f.write("{not valid json!!")
        output, rc = run_terrain_info(bad_json)
        self.assertEqual(rc, 0)
        self.assertIn("Invalid JSON", output)

    def test_missing_grid_size(self):
        tmpdir = tempfile.mkdtemp(prefix="himalaya_test_")
        bad_json = os.path.join(tmpdir, "missing_field.json")
        with open(bad_json, 'w') as f:
            json.dump({"elevation_min_m": 0, "elevation_max_m": 100,
                        "bounds": {"south": 27, "north": 28, "west": 85, "east": 86},
                        "encoding": "u16_le", "byte_order": "little-endian"}, f)
        output, rc = run_terrain_info(bad_json)
        self.assertEqual(rc, 0)
        self.assertIn("Missing", output)

    def test_unsupported_encoding(self):
        tmpdir = tempfile.mkdtemp(prefix="himalaya_test_")
        bad_json = os.path.join(tmpdir, "bad_encoding.json")
        with open(bad_json, 'w') as f:
            json.dump({"grid_size": 32, "elevation_min_m": 0, "elevation_max_m": 100,
                        "bounds": {"south": 27, "north": 28, "west": 85, "east": 86},
                        "encoding": "float32", "byte_order": "little-endian"}, f)
        output, rc = run_terrain_info(bad_json)
        self.assertEqual(rc, 0)
        self.assertIn("Unsupported encoding", output)


class TestTerrainLoading(unittest.TestCase):
    """Test terrain heightmap loading through coordinate queries."""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp(prefix="himalaya_test_")

    def test_center_query(self):
        """Center of Gaussian mountain should have high elevation."""
        json_path = gen_terrain_fixture(self.tmpdir)
        output, rc = run_terrain_info(json_path, 27.5, 85.5)
        self.assertEqual(rc, 0)
        elev, found = parse_elevation_line(output)
        self.assertTrue(found, "No Elevation: line found in output")
        self.assertIsInstance(elev, float,
            f"Expected numeric elevation, got: {elev!r}")
        self.assertGreater(elev, 4000.0,
            f"Center elevation should be near peak, got {elev}")

    def test_edge_query(self):
        """Edge point should have lower elevation than center."""
        json_path = gen_terrain_fixture(self.tmpdir)
        output, rc = run_terrain_info(json_path, 27.05, 85.05)
        self.assertEqual(rc, 0)
        elev, found = parse_elevation_line(output)
        self.assertTrue(found, "No Elevation: line found in output")
        self.assertIsInstance(elev, float,
            f"Expected numeric elevation at edge, got: {elev!r}")
        self.assertGreaterEqual(elev, 100.0,
            f"Edge elevation below dataset minimum, got {elev}")
        self.assertLess(elev, 4000.0,
            f"Edge elevation should be well below peak, got {elev}")

    def test_out_of_bounds_query(self):
        """Query outside bounds should report error."""
        json_path = gen_terrain_fixture(self.tmpdir)
        output, rc = run_terrain_info(json_path, 50.0, 85.5)
        self.assertEqual(rc, 0)
        self.assertIn("outside dataset bounds", output)

    def test_negative_elevation(self):
        """Dataset with negative elevations should load correctly."""
        json_path = gen_terrain_fixture(self.tmpdir, elev_min=-100.0, elev_max=2000.0)
        output, rc = run_terrain_info(json_path, 27.5, 85.5)
        self.assertEqual(rc, 0)
        self.assertIn("Elev range:   -100.0m", output)
        elev, found = parse_elevation_line(output)
        self.assertTrue(found, "No Elevation: line found in output")
        self.assertIsInstance(elev, float,
            f"Expected numeric elevation, got: {elev!r}")
        self.assertGreaterEqual(elev, -100.0,
            f"Elevation below dataset minimum, got {elev}")
        self.assertLessEqual(elev, 2000.0,
            f"Elevation above dataset maximum, got {elev}")

    def test_valid_zero_elevation(self):
        """Dataset with zero minimum should not confuse void/zero."""
        json_path = gen_terrain_fixture(self.tmpdir, elev_min=0.0, elev_max=1000.0)
        output, rc = run_terrain_info(json_path, 27.5, 85.5)
        self.assertEqual(rc, 0)
        elev, found = parse_elevation_line(output)
        self.assertTrue(found, "No Elevation: line found in output")
        self.assertIsInstance(elev, float,
            f"Expected numeric elevation (not NoData), got: {elev!r}")
        self.assertGreaterEqual(elev, 0.0,
            f"Elevation below dataset minimum, got {elev}")
        self.assertLessEqual(elev, 1000.0,
            f"Elevation above dataset maximum, got {elev}")


class TestTruncatedData(unittest.TestCase):
    """Test handling of corrupted/truncated data files."""

    def test_truncated_heightmap(self):
        tmpdir = tempfile.mkdtemp(prefix="himalaya_test_")
        json_path = gen_terrain_fixture(tmpdir)
        raw_path = os.path.join(tmpdir, "test_32.raw")
        # Truncate the raw file
        with open(raw_path, 'r+b') as f:
            f.truncate(100)
        output, rc = run_terrain_info(json_path, 27.5, 85.5)
        self.assertEqual(rc, 0)
        self.assertIn("size", output.lower())

    def test_missing_heightmap(self):
        tmpdir = tempfile.mkdtemp(prefix="himalaya_test_")
        json_path = gen_terrain_fixture(tmpdir)
        raw_path = os.path.join(tmpdir, "test_32.raw")
        os.remove(raw_path)
        output, rc = run_terrain_info(json_path, 27.5, 85.5)
        self.assertEqual(rc, 0)
        self.assertIn("Cannot read heightmap", output)

    def test_wrong_mask_size(self):
        tmpdir = tempfile.mkdtemp(prefix="himalaya_test_")
        json_path = gen_terrain_fixture(tmpdir, void_indices=[0])
        mask_path = os.path.join(tmpdir, "test_32.mask")
        # Write wrong-size mask
        with open(mask_path, 'wb') as f:
            f.write(b'\x01' * 10)
        output, rc = run_terrain_info(json_path, 27.5, 85.5)
        self.assertEqual(rc, 0)
        self.assertIn("Mask file size", output)

    def test_missing_mask_when_voids_declared(self):
        tmpdir = tempfile.mkdtemp(prefix="himalaya_test_")
        json_path = gen_terrain_fixture(tmpdir, void_indices=[0])
        mask_path = os.path.join(tmpdir, "test_32.mask")
        os.remove(mask_path)
        output, rc = run_terrain_info(json_path, 27.5, 85.5)
        self.assertEqual(rc, 0)
        self.assertIn("Cannot read mask", output)


class TestNoDataPropagation(unittest.TestCase):
    """Test that void pixels are properly handled."""

    def test_void_at_center(self):
        """Center pixels are void — querying there must report NoData."""
        tmpdir = tempfile.mkdtemp(prefix="himalaya_test_")
        gs = 32
        mid = gs // 2
        center_indices = [
            mid * gs + mid,
            mid * gs + mid + 1,
            (mid + 1) * gs + mid,
            (mid + 1) * gs + mid + 1,
        ]
        json_path = gen_terrain_fixture(tmpdir, grid_size=gs,
                                         void_indices=center_indices)
        output, rc = run_terrain_info(json_path, 27.5, 85.5)
        self.assertEqual(rc, 0)
        elev, found = parse_elevation_line(output)
        self.assertTrue(found, "No Elevation: line found in output")
        self.assertEqual(elev, "NoData",
            "Query at void center pixels must report NoData")


class TestRepeatedLoading(unittest.TestCase):
    """Test that loading works multiple times with different datasets."""

    def test_two_different_datasets(self):
        tmpdir1 = tempfile.mkdtemp(prefix="himalaya_test_a_")
        tmpdir2 = tempfile.mkdtemp(prefix="himalaya_test_b_")

        json1 = gen_terrain_fixture(tmpdir1, elev_min=0.0, elev_max=1000.0)
        json2 = gen_terrain_fixture(tmpdir2, elev_min=500.0, elev_max=8000.0)

        out1, rc1 = run_terrain_info(json1)
        out2, rc2 = run_terrain_info(json2)

        self.assertEqual(rc1, 0)
        self.assertEqual(rc2, 0)
        self.assertIn("0.0m to 1000.0m", out1)
        self.assertIn("500.0m to 8000.0m", out2)


class TestHeadlessExecution(unittest.TestCase):
    """Verify the tool runs without DISPLAY or WAYLAND_DISPLAY."""

    def test_runs_without_display(self):
        tmpdir = tempfile.mkdtemp(prefix="himalaya_test_")
        json_path = gen_terrain_fixture(tmpdir)

        env = dict(os.environ)
        env.pop("DISPLAY", None)
        env.pop("WAYLAND_DISPLAY", None)

        result = subprocess.run(
            [TERRAIN_INFO, json_path, "--query", "27.5", "85.5"],
            capture_output=True, text=True, env=env, timeout=10
        )
        self.assertEqual(result.returncode, 0)
        self.assertIn("No graphical context", result.stderr)
        elev, found = parse_elevation_line(result.stderr)
        self.assertTrue(found, "No Elevation: line in headless output")
        self.assertIsInstance(elev, float,
            f"Expected numeric elevation in headless mode, got: {elev!r}")


if __name__ == "__main__":
    unittest.main()
