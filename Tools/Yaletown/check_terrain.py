"""Validate the saved terrain exports without geospatial dependencies."""
from pathlib import Path
import math, json
from xml.etree import ElementTree

root=Path(__file__).resolve().parent
def read(name):
    return json.loads((root/name).read_text(encoding='utf8'))

g=read('network.json')
p=read('profiles.json')
b=read('buildings.json')
geo=read('Buildings.geojson')
assert p['origin']==g['origin']==b['origin']=='MD'
assert p['datum_m']==b['datum_m']
assert len(p['profiles'])==len(g['links'])
junctions={}
for r,l in zip(p['profiles'],g['links']):
    assert all(r[k]==l[k] for k in ('a','b','street','mode'))
    assert len(r['xyz'])==len(r['terrain_m'])
    for key,pt in [(r['a'],r['xyz'][0]),(r['b'],r['xyz'][-1])]:
        assert pt[:2]==g['nodes'][key]['xy']
        assert junctions.setdefault(key,pt)==pt
    for a,c in zip(r['xyz'],r['xyz'][1:]):
        assert 0<math.dist(a[:2],c[:2])<=2.002
    for xyz,z in zip(r['xyz'],r['terrain_m']):
        assert abs(xyz[2]+p['datum_m']-z)<1
assert set(junctions)==set(g['nodes']) and junctions['MD']==[0,0,0]
assert len(b['buildings'])==len(geo['features'])==len({v['id'] for v in b['buildings']})
for v,f in zip(b['buildings'],geo['features']):
    assert {k:t for k,t in v.items() if k!='rings'}==f['properties']
    assert len(v['rings'])==len(f['geometry']['coordinates'])
    assert all(len(r)>=4 and r[0]==r[-1] for r in v['rings'])
    assert (v['height_m'] is None)==('weak roof signal' in v['review'])
    if v['height_m'] is not None:
        assert v['height_m']>0
        assert abs(v['base_z_m']+v['height_m']-v['roof_p10_p50_p90_z_m'][2])<.02
ElementTree.parse(root/'Heights.svg')
print('Verified profiles at',len(junctions),'junctions and',len(b['buildings']),'footprint records.')
