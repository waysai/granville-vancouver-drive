"""Check the exported collision surface against both sets of street samples."""
from pathlib import Path
import json
import numpy as np
import shapely as sh
here=Path(__file__).resolve().parent
road=json.loads((here/'district.json').read_text())['meshes']['Road']
lanes=json.loads((here.parents[1]/'Content/Yaletown/Data/downtown.json').read_text())['lanes']
verts=np.array(road['v'])/100
tri=verts[np.array(road['t'])]
normals=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
assert np.all(normals[:,2]<0), 'inverted or degenerate road triangle'
polys=sh.polygons(tri[:,:,:2])
tree=sh.STRtree(polys)
samples=[]
for lane in lanes:
    p=np.array(lane['pts'])/100
    d=np.diff(p[:,:2],axis=0)
    n=np.c_[-d[:,1],d[:,0]]/np.maximum(1e-6,np.linalg.norm(d,axis=1)[:,None])
    for t in [0,.25,.5,.75,1]:
        mid=p[:-1,:2]+d*t
        samples.extend([mid,mid+n,mid-n])
xy=np.vstack(samples)
hits=tree.query(sh.points(xy),predicate='intersects')[0]
missing=len(xy)-len(np.unique(hits))
print(len(lanes),'paths,',len(xy),'surface probes,',missing,'uncovered')
assert not missing
print('All collision road triangles face up. Coverage excludes vertical obstacles and driving physics.')
