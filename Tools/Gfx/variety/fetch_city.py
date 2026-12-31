"""Construction years, zoning and heritage buildings for our own footprints, from the City of Vancouver open data portal
(Open Government Licence - Vancouver). Only two data sets and only the fields named here.
Run: uv run --no-project python Tools/Gfx/variety/fetch_city.py   -> city_buildings.json
"""
import json, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
HERE = Path(__file__).resolve().parent; DT = HERE.parents[1] / 'Downtown'
BASE = 'https://opendata.vancouver.ca/api/explore/v2.1/catalog/datasets/'
FIELDS = 'land_coordinate,year_built,big_improvement_year,zoning_district,zoning_classification'


def get(dataset, **q):
    url = BASE + dataset + '/records?' + urllib.parse.urlencode(q)
    for wait in (2, 5, 15, None):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'python-urllib'}), timeout=60) as r: return json.load(r)
        except OSError:
            if wait is None: raise
            time.sleep(wait)


def tax(keys):
    where = 'land_coordinate in (' + ','.join(f'"{k}"' for k in keys) + ')'; out = []
    while True:
        r = get('property-tax-report', select=FIELDS + ',count(*) as n', where=where, group_by=FIELDS, limit=1000, offset=len(out))['results']
        out += r
        if len(r) < 1000: return out


def main():
    ids = {b['id'] for b in json.loads((DT / 'shells.json').read_text(encoding='utf8'))}
    feet = {r['object_id']: r['land_coordinate'] for r in json.loads((DT / 'Source/footprints.json').read_text(encoding='utf8'))}
    keys = sorted({feet[i] for i in ids if feet.get(i)}); assert all(k.isalnum() for k in keys)
    with ThreadPoolExecutor(3) as ex: rows = [r for part in ex.map(tax, [keys[i:i + 40] for i in range(0, len(keys), 40)]) for r in part]
    lots = {}
    for r in rows:
        d = lots.setdefault(r['land_coordinate'], dict(years={}, improved={}, zone=None, zclass=None))
        for src, dst in (('year_built', 'years'), ('big_improvement_year', 'improved')):
            if r[src] and str(r[src])[:4].isdigit(): y = str(int(str(r[src])[:4])); d[dst][y] = d[dst].get(y, 0) + r['n']
        d['zone'] = d['zone'] or r['zoning_district']; d['zclass'] = d['zclass'] or r['zoning_classification']
    heritage = []     # one narrow strip of longitude at a time, so no answer needs a second page
    lo = -123.150
    while lo < -123.095:
        r = get('heritage-sites', select='geo_point_2d,heritage_classification', limit=100,
                where=f'category="Buildings" and local_area in ("Downtown","West End") and in_bbox(geo_point_2d,49.265,{lo:.4f},49.305,{lo + .0025:.4f})')
        assert r['total_count'] <= 100, r['total_count']
        heritage += [[round(h['geo_point_2d']['lon'], 6), round(h['geo_point_2d']['lat'], 6), h['heritage_classification'] or ''] for h in r['results']]; lo += .0025
    (HERE / 'city_buildings.json').write_text(json.dumps(dict(source='City of Vancouver Open Data: property-tax-report, heritage-sites', lots=lots, heritage=heritage), separators=(',', ':')), encoding='utf8')
    print('lots asked', len(keys), 'found', len(lots), 'with a year', sum(bool(v['years']) for v in lots.values()), 'heritage buildings', len(heritage), 'distinct places', len({tuple(h) for h in heritage}))


main()
