"""Regression tests for process_terrain.py elevation sampling."""
import unittest, struct, math
from pathlib import Path
from tools.geospatial.process_terrain import sample_tiles, read_hgt

def make_fixture(path, n=1201):
    """1201x1201 synthetic tile: elev = 1000+2*row+col, void at (0,1)."""
    with path.open("wb") as f:
        for r in range(n):
            f.write(struct.pack(
                ">" + str(n) + "h",
                *[-32768 if (r, c) == (0, 1) else 1000 + 2 * r + c for c in range(n)]
            ))

def load_fixture(path):
    elevs, n = read_hgt(path)
    return [(str(path), elevs, n, 28, 83)]

class TestSampleTiles(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import tempfile
        cls.tmp = tempfile.TemporaryDirectory()
        cls.path = Path(cls.tmp.name) / "N28E083.hgt"
        make_fixture(cls.path)
        cls.tiles = load_fixture(cls.path)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_nw_corner_exact(self):
        e, v = sample_tiles(self.tiles, 29, 83)
        self.assertTrue(v)
        self.assertAlmostEqual(e, 1000.0)

    def test_se_corner_exact(self):
        e, v = sample_tiles(self.tiles, 28, 84)
        self.assertTrue(v)
        self.assertAlmostEqual(e, 4600.0)

    def test_sw_corner_exact(self):
        e, v = sample_tiles(self.tiles, 28, 83)
        self.assertTrue(v)
        self.assertAlmostEqual(e, 3400.0)

    def test_ne_corner_exact(self):
        e, v = sample_tiles(self.tiles, 29, 84)
        self.assertTrue(v)
        self.assertAlmostEqual(e, 2200.0)

    def test_bilinear_interpolation(self):
        e, v = sample_tiles(self.tiles, 28.5 - 0.75 / 1200, 83.5 + 0.25 / 1200)
        self.assertTrue(v)
        self.assertAlmostEqual(e, 2801.75)

    def test_void_propagates(self):
        e, v = sample_tiles(self.tiles, 29, 83 + 0.5 / 1200)
        self.assertFalse(v)
        self.assertIsNone(e)

    def test_void_at_exact_position_with_nonzero_weight(self):
        e, v = sample_tiles(self.tiles, 29, 83 + 0.25 / 1200)
        self.assertFalse(v)
        self.assertIsNone(e)

    def test_zero_weight_void_ignored(self):
        """When void corner has zero interpolation weight, result is valid."""
        e, v = sample_tiles(self.tiles, 29, 83)
        self.assertTrue(v)
        self.assertAlmostEqual(e, 1000.0)

    def test_out_of_coverage_raises(self):
        with self.assertRaises(ValueError):
            sample_tiles(self.tiles, 27, 83)

    def test_out_of_coverage_east(self):
        with self.assertRaises(ValueError):
            sample_tiles(self.tiles, 28.5, 85)

    def test_out_of_coverage_south(self):
        with self.assertRaises(ValueError):
            sample_tiles(self.tiles, 27.5, 83.5)

class TestReadHgt(unittest.TestCase):
    def test_reject_corrupt(self):
        import tempfile
        with tempfile.NamedTemporaryFile(suffix=".hgt") as f:
            f.write(b"bad")
            f.flush()
            with self.assertRaises(ValueError):
                read_hgt(f.name)

if __name__ == "__main__":
    unittest.main()
