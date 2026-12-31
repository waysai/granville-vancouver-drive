"""Downtown free-drive extension. Run from project root, after geometry.py."""
import json, math, re
from pathlib import Path
import numpy as np
import rasterio, shapely as sh
from pyproj import Transformer
from scipy.spatial import Delaunay, cKDTree
from scipy.ndimage import gaussian_filter, map_coordinates
from collections import defaultdict
from shapely.geometry import shape
from shapely.ops import transform

here=Path(__file__).resolve().parent
core=here.parent/'Yaletown'
game=here.parents[1]/'Content/Yaletown/Data'
def read(p): return json.loads(p.read_text(encoding='utf8'))
def save(p,d): p.write_text(json.dumps(d,default=float,allow_nan=False,separators=(',',':')),encoding='utf8')
network=read(core/'network.json')
profiles=read(core/'profiles.json')
lon,lat=network['nodes']['MD']['lonlat']
q=1-.00669437999014*math.sin(math.radians(lat))**2
east=math.pi/180*6378137*math.cos(math.radians(lat))/math.sqrt(q)
south=math.pi/180*6378137*(1-.00669437999014)/q**1.5
def local(x,y): return (np.asarray(x)-lon)*east,(lat-np.asarray(y))*south
def xy(p): return tuple(np.round(local(*p),2))
# Cut at the waterfront, park entrances and bridge approaches.
bounds=sh.Polygon([xy(p) for p in [
 (-123.149,49.2916),(-123.136,49.296),(-123.127,49.293),(-123.108,49.288),
 (-123.101,49.285),(-123.101,49.278),(-123.108,49.274),(-123.118,49.272),
 (-123.127,49.2696),(-123.136,49.273),(-123.146,49.282)]])
links=[]
for row in read(here/'Source/streets.json'):
    name=re.sub(r'^[0-9-]+ ','',row['hblock'] or '')
    if not name or row['streetuse']=='Closed' or any(t in name for t in ('BRIDGE','VIADUCT','RAMP')): continue
    if not bounds.contains(sh.Point(*local(row['geo_point_2d']['lon'],row['geo_point_2d']['lat']))): continue
    line=sh.LineString([xy(p) for p in row['geom']['geometry']['coordinates']]).intersection(bounds)
    for part in sh.get_parts(line):
        if part.length>4: links.append((name.title(),part))
# Keep only the connected street component attached to Mainland/Davie.
adj=defaultdict(set)
for i,(_,l) in enumerate(links):
    for pt in l.coords: adj[pt].add(i)
seen=set()
todo=[min(range(len(links)),key=lambda i:links[i][1].distance(sh.Point(0,0)))]
while todo:
    i=todo.pop()
    if i in seen: continue
    seen.add(i)
    for pt in links[i][1].coords: todo.extend(adj[pt]-seen)
links=[links[i] for i in sorted(seen)]
print('connected',len(links),round(sum(l.length for _,l in links)/1000,2),'km',flush=True)
with rasterio.open(here/'Source/dtm.tif') as src:
    crs=Transformer.from_crs(4326,src.crs,always_xy=True)
    inv=~src.transform
    dtm=src.read(1)
    assert abs(src.transform.a-1)<.01
with rasterio.open(here/'Source/dsm.tif') as src:
    assert ~src.transform==inv
    dsm=src.read(1)
def sample(img,pts):
    x,y=np.asarray(pts).T
    u,v=inv*crs.transform(lon+x/east,lat-y/south)
    return map_coordinates(img,[v-.5,u-.5],order=1,mode='nearest')-profiles['datum_m']
# Smooth out sidewalk and road-edge noise before meshing.
smooth=gaussian_filter(np.clip(dtm,0,80),6)
district=read(here.parent/'FirstDrive/district.json')
meshes=district['meshes']
del meshes['Barrier']
district['landmark_meshes']={}
road=meshes['Road']
v=np.asarray(road['v'])/100
idx=cKDTree(v[:,:2])
# All original ground cells are aligned 2 m squares. Retain the exact seam vertices.
cells=np.min(v[np.asarray(road['t'][::2]),:2],axis=1)
grid0=cells.min(0)
occupied=set(map(tuple,np.rint((cells-grid0)/2).astype(int)))
def inside(points):
    return np.array([tuple(p) in occupied for p in np.floor((points-grid0)/2).astype(int)])
def altitude(points):
    dist,nn=idx.query(points,k=4)
    w=(dist+.01)**-2
    edge=(v[nn,2]*w).sum(1)/w.sum(1)
    return edge+(sample(smooth,points)-edge)*np.clip((dist[:,0]-1)/30,0,1)
counts=np.bincount(np.array(road['t']).ravel())
rim=np.where(counts<6)[0]
cloud=np.concatenate([np.array(l.segmentize(6).coords) for _,l in links])
tree=cKDTree(cloud)
lo=cloud.min(0)-50
hi=cloud.max(0)+50
pts=np.mgrid[lo[0]:hi[0]:7,lo[1]:hi[1]:7].reshape(2,-1).T
pts=pts[(tree.query(pts)[0]<45)&(idx.query(pts)[0]>2)]
groundpts=np.vstack([v[rim,:2],pts])
z=np.r_[v[rim,2],altitude(pts)]
# Limit sudden raster jumps at seawalls and underneath bridges.
pairs=cKDTree(groundpts).query_pairs(10,output_type="ndarray")
a,b=pairs.T
limit=.145*np.linalg.norm(groundpts[a]-groundpts[b],axis=1)
for _ in range(32):
    delta=z[a]-z[b]
    bad=np.where(abs(delta)>limit+.001)[0]
    if not len(bad): break
    i,j=a[bad],b[bad]
    adjust=(delta[bad]-np.clip(delta[bad],-limit[bad],limit[bad]))*.5
    bump=np.bincount(np.r_[i,j],np.r_[-adjust,adjust],minlength=len(z))
    bump/=np.maximum(1,np.bincount(np.r_[i,j],minlength=len(z)))
    z[len(rim):]+=bump[len(rim):]
tin=Delaunay(groundpts)
tri=tin.simplices
centers=groundpts[tri].mean(1)
keep=(~inside(centers)) & (tree.query(centers)[0]<43)
keep &= (np.linalg.norm(groundpts[tri]-centers[:,None,:],axis=2).max(1)<10)
def ground(points):
    h=tin.find_simplex(points)
    tr=tin.transform[h]
    w=np.einsum('ijk,ik->ij',tr[:,:2],points-tr[:,2])
    out=(np.c_[w,1-w.sum(1)]*z[tri[h]]).sum(1)
    out[~keep[h]|(h<0)]=altitude(points[~keep[h]|(h<0)])
    return out
remap=np.r_[rim,len(v)+np.arange(len(pts))]
road['v'].extend(np.round(np.c_[pts,z[len(rim):]]*100,2).tolist())
road['t'].extend(remap[tri[keep,::-1]].tolist())
# Trim original perimeter curbs only where new roads leave the neighbourhood.
corelines=sh.MultiLineString([[pt[:2] for pt in p['xyz']] for p in profiles['profiles']])
outside=sh.difference(sh.MultiLineString([l for _,l in links]),corelines.buffer(2.5))
portals=outside.buffer(5.2)
sh.prepare(portals)
pave=meshes['Pavement']
tv=np.asarray(pave['v'])[pave['t'],:2]/100
cut=sh.contains_xy(portals,tv[:,:,0],tv[:,:,1]).any(1)
pave['t']=np.array(pave['t'])[~cut].tolist()
print('curb triangles opened',cut.sum(),flush=True)
extras=defaultdict(lambda:dict(v=[],t=[]))
def face(k,vs):
    m=extras[k]
    n=len(m['v'])
    m['v'].extend([[round(100*float(c),1) for c in p] for p in vs])
    m['t'].append([n,n+1,n+2])
    if len(vs)==4: m['t'].append([n,n+2,n+3])
traffic=read(game/'traffic.json')
lanes=[]
# Use paired edge lines, with gaps through intersections.
for i,(street,l) in enumerate(links):
    coords=np.asarray(l.segmentize(5).coords)
    heights=ground(coords)
    if np.max(sh.distance(sh.points(coords),corelines))<3: continue
    lanes.append({'from':f'dt{i}a','to':f'dt{i}b','street':street,'pts':np.round(np.c_[coords,heights]*100,1).tolist()})
    d=np.diff(coords,axis=0)
    lengths=np.linalg.norm(d,axis=1)
    normals=np.c_[-d[:,1],d[:,0]]/np.maximum(lengths[:,None],1e-6)
    for side in [-1,1]:
        a=coords[:-1]+side*5*normals
        b=coords[1:]+side*5*normals
        valid=(idx.query(a)[0]>2)&(lengths>.3)
        valid[:2]=False
        valid[-2:]=False
        if not valid.any(): continue
        a,b,n=a[valid],b[valid],normals[valid]*.12
        za,zb=ground(a)+.045,ground(b)+.045
        for p,r,s,t in zip(np.c_[a,za],np.c_[a+n,za],np.c_[b+n,zb],np.c_[b,zb]):
            face('Paint',[p,r,s,t])
traffic['lanes'].extend(lanes)
save(game/'downtown.json',traffic)
save(here/'routes.json',lanes)
print('lanes',len(lanes),flush=True)

# Low-detail shells with LiDAR roof estimates and lit frontage strips.
clearance=sh.union_all([l.buffer(6.3,quad_segs=3) for _,l in links])
sh.prepare(clearance)
existing={str(b['id']) for b in read(core/'buildings.json')['buildings'] if b['height_m']}
shells=[]
rng=np.random.default_rng(801)
for row in read(here/'Source/footprints.json'):
    if str(row['object_id']) in existing or not row['geom']: continue
    footprint=transform(local,shape(row['geom']['geometry'])).buffer(0).simplify(1.3)
    if footprint.area<28 or not bounds.intersects(footprint): continue
    if clearance.intersects(footprint): footprint=footprint.difference(clearance)
    for poly in sh.get_parts(footprint):
        if poly.area<28 or poly.geom_type!='Polygon': continue
        poly=sh.orient_polygons(poly)
        ring=np.array(poly.exterior.coords)
        base=sample(smooth,ring)
        mid=np.array(poly.representative_point().coords)
        scan=ring*.8+mid*.2
        h=float(np.percentile(sample(dsm,np.vstack([scan,mid])),75)-np.median(base))
        if h<3 or h>210: h=9.
        roof=max(base.max()+3,np.median(base)+h)
        floor=base.min()-5
        k='Slate' if h>24 else 'Stone'
        for t in sh.get_parts(sh.constrained_delaunay_triangles(poly)):
            face(k,[(*p,roof) for p in list(sh.orient_polygons(t,exterior_cw=True).exterior.coords)[:3]])
        for a,b in zip(ring,ring[1:]):
            face(k,[(*a,floor),(*a,roof),(*b,roof),(*b,floor)])
            length=np.linalg.norm(b-a)
            if length<7: continue
            u=(b-a)/length
            normal=np.array([u[1],-u[0]])*.09
            for level in np.arange(np.median(base)+1.4,roof-2,4.2):
                if level>np.median(base)+2 and rng.random()>.38: continue
                p=a+u*rng.uniform(.8,length*.45)+normal
                r=p+u*min(5,length*.36)
                face('TowerWarm' if rng.random()<.65 else 'TowerCool',
                     [(*p,level),(*p,level+1.45),(*r,level+1.45),(*r,level)])
        shells.append(dict(id=row['object_id'],roof=round(roof,2),outline=ring.round(2).tolist()))
save(here/'shells.json',shells)
face('Water',[(-4000,-4000,-9),(-4000,2500,-9),(3000,2500,-9),(3000,-4000,-9)])
district['extension']=extras
# Check collision ground continuity and street coverage.
edges=np.sort(np.vstack([np.array(road['t'])[:,[i,(i+1)%3]] for i in range(3)]),axis=1)
e,num=np.unique(edges,axis=0,return_counts=True)
boundary=np.array(road['v'])[e[num==1],:2].mean(1)/100
dist=tree.query(boundary)[0]
print('shells',len(shells),'road triangles',len(road['t']),'nearest open edge',dist.min(),'nonmanifold',sum(num>2),flush=True)
assert dist.min()>7 and max(num)==2
save(here/'district.json',district)

