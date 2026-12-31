"""Create a disposable test tile or check exported Blood readings against it."""
import argparse, json, math
from pathlib import Path
from test_reference import fixture
from reference import Tile

p=argparse.ArgumentParser(description=__doc__)
p.add_argument('folder',type=Path)
p.add_argument('--check',type=Path,help='JSON array of {id,scale,height_m} from the engine')
a=p.parse_args()
path=a.folder/'N28E083.hgt'
if not a.check:
    a.folder.mkdir(parents=True,exist_ok=False)
    fixture(path)
t=Tile(path)
points=[(29,83),(29,84),(28,83),(28,84),(28.5,83.5),
        (28.5-.75/1200,83.5+.25/1200),(29,83+.5/1200),(28.731,83.613)]
queries=[dict(id=i,lat=x,lon=y,scale=s) for i,(x,y) in enumerate(points) for s in (1,1.5)]
if not a.check:
    (a.folder/'queries.json').write_text(json.dumps(queries,indent=2))
    print('SYNTHETIC ONLY. Never use this tile as Nepal data.')
else:
    rows=json.loads(a.check.read_text())
    by_key={(r['id'],r['scale']):r['height_m'] for r in rows}
    if len(rows)!=len(queries) or set(by_key)!={(r['id'],r['scale']) for r in queries}:
        p.error('Missing, duplicate or unexpected readings')
    for q in queries:
        z=t.sample(q['lat'],q['lon'])
        actual=by_key[q['id'],q['scale']]
        if actual is None and z is None:
            continue
        if z is None or type(actual) not in (float,int) or not math.isclose(z,actual,rel_tol=0,abs_tol=1e-6):
            p.error(f'{q} expected {z}, received {actual}')
    print('16 synthetic readings agree. This does not establish real-world accuracy.')
