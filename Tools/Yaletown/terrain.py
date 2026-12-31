import json
from pathlib import Path
import numpy as np
import rasterio
from pyproj import Transformer
from scipy.ndimage import map_coordinates, gaussian_filter1d
from shapely.geometry import shape, LineString, Polygon
from shapely.ops import unary_union
from shapely import contains_xy, transform
import math

base=Path(__file__).resolve().parent
source=base/'Source'
def read(p):
    return json.loads((base/p).read_text(encoding='utf8'))
def write(p,data):
    (base/p).write_text(json.dumps(data,ensure_ascii=False,allow_nan=False,indent=1)+'\n',encoding='utf8')

g=read('network.json')
lon,lat=g['nodes']['MD']['lonlat']
q=1-.00669437999014*math.sin(math.radians(lat))**2
east=math.pi/180*6378137*math.cos(math.radians(lat))/math.sqrt(q)
south=math.pi/180*6378137*(1-.00669437999014)/q**1.5
def local(x,y):
    return ((np.asarray(x)-lon)*east,(lat-np.asarray(y))*south)

with rasterio.open(source/'terrain.tif') as dt, rasterio.open(source/'surface.tif') as ds:
    assert dt.crs==ds.crs and dt.transform==ds.transform and dt.shape==ds.shape
    crs=Transformer.from_crs('EPSG:4326',dt.crs,always_xy=True)
    inv=~dt.transform
    ground=dt.read(1,masked=True).filled(np.nan).astype(float)
    surface=ds.read(1,masked=True).filled(np.nan).astype(float)

def pixel(x,y):
    col,row=inv*crs.transform(x,y)
    return col-.5,row-.5

def elevation(xy):
    x,y=np.array(xy).T
    u,v=pixel(lon+x/east,lat-y/south)
    # Median of a 3 m square around each centreline sample.
    z=np.median([map_coordinates(ground,[v+j,u+i],order=1,cval=np.nan)
                 for j in (-1,0,1) for i in (-1,0,1)],axis=0)
    assert np.isfinite(z).all()
    return z

datum=float(elevation([[0,0]])[0])
def profile(link):
    line=LineString(link['xy'])
    d=np.linspace(0,line.length,math.ceil(line.length/2)+1)
    xy=np.array([line.interpolate(m).coords[0] for m in d])
    raw=elevation(xy)
    smooth=gaussian_filter1d(raw,2,mode='nearest')
    # Keep all incident links at exactly the same terrain elevation.
    smooth+=(raw[0]-smooth[0])*np.maximum(0,1-d/12)+(raw[-1]-smooth[-1])*np.maximum(0,1-(line.length-d)/12)
    return dict(a=link['a'],b=link['b'],street=link['street'],mode=link['mode'],
                xyz=np.round(np.column_stack([xy,smooth-datum]),3).tolist(),
                terrain_m=np.round(raw,3).tolist(),
                max_abs_grade_pct=round(float(100*np.max(np.abs(np.diff(smooth)/np.diff(d)))),2))

profiles=[profile(link) for link in g['links']]
roads=[p for p in profiles if p['mode']!='plaza']
area=unary_union([Polygon([g['nodes'][k]['xy'] for k in ring]) for ring in g['blocks']]+
                 [LineString(link['xy']).buffer(35) for link in g['links']])
buildings=[]
features=[]
for row in sorted(read('Source/footprints.json'),key=lambda r:r['outline_id']):
    geom=row['geom']['geometry']
    footprint=shape(geom)
    poly=transform(footprint,local,interleaved=False)
    if not area.intersects(poly): continue
    assert poly.is_valid
    raster=transform(footprint,pixel,interleaved=False)
    lo,top,hi,bottom=raster.bounds
    assert lo>=0 and top>=0 and hi<ground.shape[1] and bottom<ground.shape[0]
    y,x=np.mgrid[int(top):int(bottom)+1,int(lo):int(hi)+1]
    mask=contains_xy(raster.buffer(-1.5),x,y)
    if mask.sum()<10: mask=contains_xy(raster,x,y)
    z=ground[y[mask],x[mask]]
    roofs=surface[y[mask],x[mask]]
    assert np.isfinite(z).all() and np.isfinite(roofs).all() and len(z)>0
    low,mid,high=np.percentile(roofs,[10,50,90])
    floor=np.median(z)
    flags=[]
    if len(z)<12 or mid-floor<2.5: flags.append('weak roof signal')
    if high-low>6: flags.append('variable roof')
    if not area.contains(poly): flags.append('edge')
    props=dict(id=row['object_id'],outline_id=row['outline_id'],area_m2=round(poly.area,1),
               base_z_m=round(float(floor-datum),2),height_m=round(float(high-floor),2) if 'weak roof signal' not in flags else None,
               roof_p10_p50_p90_z_m=np.round(np.array([low,mid,high])-datum,2).tolist(),
               pixels=len(z),review=flags)
    rings=[np.round(r.coords,3).tolist() for r in [poly.exterior,*poly.interiors]]
    buildings.append(dict(**props,rings=rings))
    features.append(dict(type='Feature',properties=props,geometry=geom))
assert len(set(b["id"] for b in buildings))==len(buildings)
spawn_link=next(p for p in roads if [p["a"],p["b"]]==g["spawn"]["link"])
sx,sy,sz=np.array(spawn_link["xyz"]).T
spawn_z=np.interp(np.hypot(*g["spawn"]["xy"]),np.hypot(sx,sy)[::-1],sz[::-1])
credit='Contains information licensed under the Open Government Licence – Vancouver and Open Government Licence – Canada (Natural Resources Canada, HRDEM).'
write('Buildings.geojson',dict(type='FeatureCollection',credit=credit,features=features))
write('buildings.json',dict(credit=credit,origin='MD',datum_m=datum,buildings=buildings))
write('profiles.json',dict(credit=g['credit']+' '+credit,origin='MD',datum_m=datum,
                           spawn_z_m=round(float(spawn_z),3),profiles=profiles))
print('Building count',len(buildings),'heights',sum(b['height_m'] is not None for b in buildings))
print('Flags',[(f,sum(f in b['review'] for b in buildings)) for f in ['weak roof signal','variable roof','edge']])
print('Origin',datum,'max heights',sorted([b['height_m'] or 0 for b in buildings])[-10:])
for p in roads: print(p['a'],p['b'],p['terrain_m'][0],p['terrain_m'][-1],p['max_abs_grade_pct'])

