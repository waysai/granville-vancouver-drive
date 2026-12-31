"""Check local geography, projected exports and estimated parking."""
from street_base import *
from shapely.geometry import shape
from shapely import STRtree,get_coordinates
from xml.etree.ElementTree import parse
items=read('streets.json')['features']
world=read('Streets.geojson')['features']
assert len(items)==len(world)
areas={}
stalls=[]
widths={}
flags=0
for feature,w in zip(items,world):
    a=feature['properties']
    geom=shape(feature['geometry'])
    ll=shape(w['geometry'])
    assert a==w['properties'] and geom.is_valid and not geom.is_empty and ll.is_valid
    assert all(math.dist(xy(p),q)<.002 for p,q in zip(get_coordinates(ll),get_coordinates(geom),strict=True))
    if a['kind']=='parking area':areas[a['ref']]=geom
    if a['kind']=='stall candidate':
        assert geom.difference(areas[a['ref']]).area<.001
        stalls.append(geom)
        flags+=bool(a['review_near'])
    if a['kind']=='road width':
        assert abs(a['width_m']-a['left_m']-a['right_m'])<.01
        widths[a['link']]=a['width_m']
assert set(widths)=={v['a']+'-'+v['b'] for v in g['links'] if v['mode']!='plaza'}
tree=STRtree(stalls)
for i,stall in enumerate(stalls):
    for j in tree.query(stall):
        if j>i:assert stall.intersection(stalls[j]).area<.001
parse(base/'Streets.svg')
print(len(items),'records,',len(widths),'width estimates,',len(stalls),'stalls,',flags,'review flags')

