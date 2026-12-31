"""Drive09 cosmetic overlays in local metres. Do not modify Drive08 geometry."""
from pathlib import Path
from collections import Counter, defaultdict
import json, random, math
import numpy as np
from scipy.spatial import cKDTree
here=Path(__file__).resolve().parent
data=json.loads((here/'district.json').read_text())
lanes=json.loads((here.parents[1]/'Content/Yaletown/Data/downtown.json').read_text())['lanes']
roads=cKDTree(np.vstack([l['pts'] for l in lanes])[:,:2]/100)
names=[l['street'].split()[0] for l in lanes for p in l['pts']]
retail=set('Mainland Hamilton Robson Granville Davie Denman Water Burrard Alberni Bute Pacific Thurlow Nelson Homer Cambie Richards Seymour Beach Abbott'.split())
v=np.asarray(data['meshes']['Road']['v'])/100
height=cKDTree(v[:,:2])
def ground(p):
    d,j=height.query(p,k=5)
    return np.average(v[j,2],weights=1/(.2+d*d))
meshes=defaultdict(lambda:dict(v=[],t=[],uv=[]))
counts=Counter()
rng=random.Random(9)
def quad(key,points,tile=None,crop=(0,0,1,1)):
    if key in ('Rooms','Shop','Trim'):
        key+=f'_{math.floor((points[0][0]+2400)/480)}_{math.floor((points[0][1]+2640)/480)}'
    m=meshes[key]
    n=len(m['v'])
    m['v'].extend([[round(float(x)*100,1) for x in p] for p in points])
    m['t'].extend([[n,n+1,n+2],[n,n+2,n+3]])
    if tile is not None:
        x,y,w,h=crop
        m['uv'].extend([[(tile%8+.008+.984*s)/8,(tile//8+.008+.984*t)/4] for s,t in [(x+w,y+h),(x+w,y),(x,y),(x,y+h)]])
def walls(m):
    pts=np.array(m['v'])/100
    ts=pts[np.array(m['t'])]
    keep=(ts[:,1,2]-ts[:,0,2]>1.9)&(np.linalg.norm(ts[:,0,:2]-ts[:,1,:2],axis=1)<.01)
    for p,r,q in ts[keep]:
        a,b=p[:2],q[:2]
        length=float(np.linalg.norm(b-a))
        if length<2.7:continue
        u=(b-a)/length
        normal=np.array([u[1],-u[0]])
        yield a,u,normal,length,p[2],r[2]
def panel(key,p,q,z,h,tile=None,crop=(0,0,1,1)):
    quad(key,[(*p,z),(*p,z+h),(*q,z+h),(*q,z)],tile,crop)
# Clad the actual recessed back wall, retaining pendant lights, shelf and partition depth.
bays=[]
for a,u,n,L,lo,hi in walls(data['meshes']['StorefrontInterior']):
    mid=a+u*L*.5
    dist,j=roads.query(mid)
    if (roads.data[j]-mid)@n<0 or abs(L-3.26)>.08: continue
    p=a+n*.035
    panel('Dining',p,p+u*L,lo,hi-lo,rng.randrange(16,24))
    bays.append(mid)
    counts['dining']+=1
# Larger illuminated façades and station glazing use separate source geometry.
for a,u,n,L,lo,hi in walls(data['meshes']['StorefrontInterior']):
    if abs(L-3.26)<.08:continue
    count=max(1,round(L/4))
    for ix in range(count):
        p=a+n*.055+u*(ix*L/count)
        panel('Dining',p,p+u*(L/count),lo,hi-lo,16+(3*ix+int(L))%8)
        counts['feature_panels']+=1
assert bays
docks=cKDTree(bays)
for group in ['meshes','extension']:
    for material in ['Brick','Stone','Sand','Slate']:
        if material not in data[group]:continue
        for a,u,n,L,lo,roof in walls(data[group][material]):
            mid=a+u*L*.5
            dist,j=roads.query(mid)
            if dist>34 or (roads.data[j]-mid)@n<dist*.44:continue
            core=group=='meshes'
            base=ground(mid)
            if roof<base+3: continue
            counts['walls']+=1
            # Narrow window rhythm on towers. Limit upper draw cost on distant floors.
            pitch=3.45 if material=='Slate' else 3.85
            cols=max(1,int(L/pitch))
            step=L/cols
            w=min(step*.73,2.95)
            rows=min(24,max(0,int((roof-base-4.25)/3.3)))
            for row in range(rows):
                for col in range(cols):
                    z=base+4.42+3.3*row
                    p=a+u*((col+.5)*step-w*.5)+n*.083
                    tile=rng.randrange(24,28) if rng.random()<.34 else rng.randrange(28,32)
                    panel('Rooms',p,p+u*w,z,2.12 if material=='Slate' else 1.86,tile)
                    counts['windows']+=1
                    if row==0 and dist<21:
                        panel('Trim',p-u*.12+n*.08,p+u*(w+.12)+n*.08,z-.14,.14)
            if L<4 or dist>25:continue
            # Follow grade bay by bay. Leave the restaurant dock frontages visible.
            pieces=max(1,round(L/6.1))
            width=L/pieces
            for ix in range(pieces):
                center=a+u*(ix+.5)*width
                if docks.query(center)[0]<6:continue
                dist2,k=roads.query(center)
                if dist2>23 or (roads.data[k]-center)@n<dist2*.42: continue
                z=ground(center)+.19
                h=min(3.68,roof-z-.24,base+4.05-z)
                if h<2.65:continue
                A=center-u*(width*.5-.19)+n*.072
                B=center+u*(width*.5-.19)+n*.072
                commercial=names[k] in retail
                if not commercial or (not core and ix%4==3):
                    if ix%3==0:
                        panel('Dining',A,B,z,min(h,2.8),rng.randrange(16,24))
                        counts['lobbies']+=1
                    else:
                        for f in (.25,.75):
                            p=A+(B-A)*f-u*.8
                            panel('Rooms',p,p+u*1.6,z+.64,1.74,rng.randrange(24,32))
                    continue
                tile=rng.randrange(16)
                panel('Shop',A,B,z,h,tile)
                counts['shops']+=1
                for pt in [A,B]:
                    panel('Trim',pt-u*.072+n*.09,pt+u*.072+n*.09,z-.15,h+.27)
                    panel('Trim',pt,pt+n*.09,z-.15,h+.27)
                panel('Trim',A,B,z-.24,.255)
                # Projecting rainshed with folded canvas lip and a downlight.
                if dist2<7.4 or ix%3==2:continue
                key=['Wine','Pine','Navy','Ochre'][tile%4]
                top=z+h*.795
                C,D=A+n*1.12,B+n*1.12
                quad(key,[(*A,top),(*C,top-.24),(*D,top-.24),(*B,top)])
                panel(key,C,D,top-.39,.16)
                panel('Line',C+n*.01,D+n*.01,top-.37,.026)
                panel('Line',A+n*.25,B+n*.25,top-.13,.04)
                counts['awnings']+=1
                # Double-sided hanging fascia perpendicular to sidewalk.
                if width>4.9 and ix%2==0 and roof>z+h+.35:
                    beam=A+u*.38
                    panel('Trim',beam,beam+n*1.55,z+h+.08,.065)
                    f,g=beam+n*.12,beam+n*1.52
                    for p,q in ((f,g),(g,f)):
                        panel('Shop',p,q,z+h-.41,.49,tile,(0,0,1,.205))
                    counts['blades']+=1
print(counts)
for k,m in meshes.items():
    if m['uv']: assert len(m['uv'])==len(m['v'])
(here/'fronts09.json').write_text(json.dumps(dict(meshes=meshes,counts=counts),separators=(',',':'),allow_nan=False))


