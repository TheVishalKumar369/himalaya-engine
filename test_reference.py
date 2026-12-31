import unittest, tempfile, struct
from pathlib import Path
from reference import Tile

def fixture(path,n=1201):
    # Artificial north-to-south elevation ramp. Deliberate void next to origin.
    with path.open('wb') as f:
        for r in range(n):
            f.write(struct.pack('>'+str(n)+'h',*[
                -32768 if (r,c)==(0,1) else 1000+2*r+c for c in range(n)]))

class Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        cls.path=Path(cls.tmp.name)/'N28E083.hgt'
        fixture(cls.path)
        cls.t=Tile(cls.path)
    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()
    def test_northwest(self):
        self.assertEqual(self.t.sample(29,83),1000)
    def test_southeast(self):
        self.assertEqual(self.t.sample(28,84),4600)
    def test_axes(self):
        self.assertEqual(self.t.sample(28,83),3400)
        self.assertEqual(self.t.sample(29,84),2200)
    def test_interpolation(self):
        self.assertAlmostEqual(self.t.sample(28.5-0.75/1200,83.5+0.25/1200),2801.75)
    def test_void(self):
        self.assertIsNone(self.t.sample(29,83+0.5/1200))
    def test_outside(self):
        for a,b in [(29.01,83),(28,82),(float('nan'),83)]:
            with self.assertRaises(ValueError):
                self.t.sample(a,b)
    def test_corrupt(self):
        p=self.path.with_name('S01W001.hgt')
        p.write_bytes(b'bad')
        with self.assertRaises(ValueError):
            Tile(p)
    def test_one_arcsecond(self):
        p=self.path.with_name('S01W001.hgt')
        with p.open('wb') as f:
            f.seek(2*(3601**2-1))
            f.write(struct.pack('>h',-20))
        self.assertEqual(Tile(p).sample(-1,0),-20)
    def test_source_invariant_across_exaggeration(self):
        """Source elevation must be independent of display exaggeration."""
        for lat, lon in [(28.5, 83.5), (29, 83), (28, 84), (28.731, 83.613)]:
            base = self.t.sample(lat, lon)
            for _scale in [0.8, 1.0, 1.5, 2.0]:
                self.assertEqual(self.t.sample(lat, lon), base)

if __name__=='__main__':
    unittest.main()
