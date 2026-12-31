import json,numpy as np
from pathlib import Path
d=json.load(open('Tools/Downtown/district.json'))
def project(v):
 x,y,z=v.T
 return np.c_[.71085*x-.70334*y,.70334*x+.71085*y,z]
for key in ['Brick','Stone','Pavement','Dock','Mullion','SignWarm','StorefrontInterior','Cornice','Awning']:
 m=d['meshes'][key]
 v=project(np.array(m['v'])/100)
 a,b,c=v[np.array(m['t'])].transpose(1,0,2)
 sel=(a[:,0]>0)&(a[:,0]<152)&(abs(a[:,1])<16)&(np.linalg.norm(a[:,:2]-b[:,:2],axis=1)<.01)&(abs(a[:,0]-c[:,0])>2)&(b[:,2]>a[:,2])
 if key in ['Brick','Stone']:
  print(key,np.round(np.c_[a[sel],c[sel,:2],b[sel,2]],1).tolist())
 else:
  for side in [-1,1]:
   sub=v[(v[:,0]>15)&(v[:,0]<135)&(v[:,1]*side>0)&(v[:,1]*side<15)]
   if len(sub):print(key,side,np.round(np.percentile(sub[:,1:],[0,50,100],axis=0),2).tolist())
print([(r['text'],project(np.array([r['pos']])/100).round(1).tolist()) for r in d['restaurant_signs'] if abs(sum(r['pos'][:2]))<2050])
