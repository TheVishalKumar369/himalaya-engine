"""Offline reference for standard one-degree, uncompressed SRTM HGT tiles."""
import argparse, hashlib, json, math, re, struct
from pathlib import Path

class Tile:
    def __init__(self, path):
        path = Path(path)
        m = re.fullmatch(r'([NS])(\d{2})([EW])(\d{3})\.hgt',path.name,re.I)
        if not m:
            raise ValueError('Expected a name such as N28E083.hgt')
        self.south = int(m[2]) * (1 if m[1].upper()=='N' else -1)
        self.west = int(m[4]) * (1 if m[3].upper()=='E' else -1)
        if not (-90 <= self.south < 90 and -180 <= self.west < 180):
            raise ValueError('Invalid southwest corner')
        size = path.stat().st_size
        self.n = math.isqrt(size//2)
        if self.n not in (1201,3601) or size != 2*self.n**2:
            raise ValueError('Expected 1201 or 3601 samples per edge, signed big-endian int16')
        self.data = path.read_bytes()
        if len(self.data) != size:
            raise ValueError('File changed during read')
        self.name = path.name

    def sample(self,lat,lon):
        if not (self.south <= lat <= self.south+1 and self.west <= lon <= self.west+1):
            raise ValueError('Query outside tile')
        k = self.n - 1
        def axis(x):
            if abs(x-round(x)) < 1e-9:
                x = round(x)
            i = min(math.floor(x),k-1)
            return i,x-i
        r,v = axis((self.south+1-lat)*k)
        c,u = axis((lon-self.west)*k)
        total = 0.0
        for j,wy in enumerate((1-v,v)):
            for i,wx in enumerate((1-u,u)):
                if wx*wy == 0:
                    continue
                h = struct.unpack_from('>h',self.data,2*((r+j)*self.n+c+i))[0]
                if h == -32768:
                    return None
                total += wx*wy*h
        return total

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('tile',type=Path)
    p.add_argument('lat',type=float)
    p.add_argument('lon',type=float)
    p.add_argument('--source',required=True,help='Provider and product version or synthetic fixture')
    p.add_argument('--vertical',required=True,help='Source height reference, e.g. EGM96 if verified')
    a = p.parse_args()
    try:
        t = Tile(a.tile)
        z = t.sample(a.lat,a.lon)
    except (ValueError,OSError) as exc:
        p.error(str(exc))
    print(json.dumps(dict(tile=t.name,sha256=hashlib.sha256(t.data).hexdigest(),
        source_declared=a.source,vertical_declared=a.vertical,lat=a.lat,lon=a.lon,
        horizontal_assumed='EPSG:4326',arcseconds=3600//(t.n-1),
        method='bilinear, positive-weight void propagates',height_m=z,
        status='void' if z is None else 'unvalidated estimate'),indent=2))

if __name__=='__main__':
    main()
