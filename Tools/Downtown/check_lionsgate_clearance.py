"""Read-only vertical probes through exported Lions Gate mesh triangles. Uses metres."""
import json,math
from pathlib import Path
here=Path(__file__).resolve().parent
wc=json.loads((here/'westcoast16.json').read_text())
lg=json.loads((here/'lionsgate28.json').read_text())
start,end=[wc['counts']['lions_gate_'+s+'_xy_m'] for s in ('south','north')]
length=math.dist(start,end)
ux,uy=[(b-a)/length for a,b in zip(start,end)]
def heights(mesh,off):
    result={}
    for i,j,k in mesh['t']:
        pts=[]
        for idx in (i,j,k):
            x,y,z=mesh['v'][idx]
            x=x/100-start[0]; y=y/100-start[1]
            pts.append((x*ux+y*uy,y*ux-x*uy-off,z/100))
        (x,y,z),(u,v,w),(a,b,c)=pts
        den=(u-x)*(b-y)-(v-y)*(a-x)
        if abs(den)<1e-7 or min(y,v,b)>0 or max(y,v,b)<0:continue
        for s in range(max(1,math.ceil(min(x,u,a))),min(int(length),math.floor(max(x,u,a)))+1):
            p=((s-x)*(b-y)+y*(a-x))/den
            q=(-y*(u-x)-(s-x)*(v-y))/den
            if min(p,q,1-p-q)>=-1e-8:
                result[s]=max(result.get(s,-1e6),z+p*(w-z)+q*(c-z))
    return result
for off in (-6, -3, 0, 3, 6):
    deck=heights(wc['meshes']['LionsGate_Deck'],off)
    road=heights(lg['meshes']['LionsGate28_Road'],off)
    delta={s:deck[s]-road[s] for s in sorted(deck.keys()&road.keys())}
    if not delta:
        print(f'offset {off:+} m | No shared coverage. Check whether the old deck was intentionally removed.')
        continue
    hits=[s for s,d in delta.items() if d>.01]
    worst=max(delta,key=delta.get)
    print(f'offset {off:+} m | samples {len(delta)} | deck >1 cm above road {len(hits)} | max {delta[worst]:.3f} m at {worst} m from south | first hits {hits[:8]}')
