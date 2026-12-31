"""Offline sanity checks for the cosmetic frontages. Run after fronts.py."""
from pathlib import Path
import json
import numpy as np
data=json.loads((Path(__file__).parent/'fronts09.json').read_text())
assert data['counts']['dining']==117
faces=0
for name,m in data['meshes'].items():
    v=np.array(m['v'])
    t=np.array(m['t'])
    assert np.isfinite(v).all() and t.min()>=0 and t.max()<len(v),name
    a,b,c=v[t].transpose(1,0,2)
    assert np.linalg.norm(np.cross(b-a,c-a),axis=1).min()>.01,name
    faces+=len(t)
    if name.split('_')[0] in ('Shop','Dining','Rooms'):
        uv=np.array(m['uv']).reshape(-1,4,2)
        assert uv.shape[0]*4==len(v) and uv.min()>0 and uv.max()<1,name
        cells=np.floor(uv*[8,4])
        assert (cells==cells[:,0:1]).all(),name
print('PASS',len(data['meshes']),'meshes',faces,'triangles. Geometry and atlas coordinates valid.')
