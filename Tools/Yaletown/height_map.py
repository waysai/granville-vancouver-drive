"""Generate the height plan and longitudinal section of the four-turn loop."""
from pathlib import Path
import cmath, json, math

root=Path(__file__).resolve().parent
def load(file):
    return json.loads((root/file).read_text(encoding='utf8'))

b=load('buildings.json')['buildings']
g=load('network.json')
data=load('profiles.json')
profiles=data['profiles']
bg='#0d1925'
white='#f0f6fa'
muted='#a2bccc'
accent='#6ff2ce'
colors=['#416481','#4e9aa9','#accb97','#ffbd69','#eb8184','#726c81']
s=[f'''<svg xmlns="http://www.w3.org/2000/svg" width="1400" height="1230" viewBox="0 0 1400 1230">
<title>Yaletown • Building heights and test loop terrain</title>
<style>text{{font-family:Segoe UI,Arial,sans-serif}} .building:hover{{stroke:white;stroke-width:2;fill:#fdf4ce}}</style>
<rect width="1400" height="1230" fill="{bg}"/>''']

def text(x,y,msg,size=16,color=white,align='start',bold=500):
    s.append(f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{align}" font-size="{size}" font-weight="{bold}" fill="{color}">{msg}</text>')

def line(pts,color,width=1):
    xy=' '.join(f'{x:.1f},{y:.1f}' for x,y in pts)
    s.append(f'<polyline points="{xy}" stroke="{color}" stroke-width="{width}" fill="none" stroke-linecap="round" stroke-linejoin="round"/>')

def point(x,y,color,r=5):
    s.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{color}"/>')

def project(p):
    v=complex(*p[:2])*cmath.exp(.791j)*1.57
    return 433+v.real,595+v.imag

text(56,46,'VANCOUVER    /    TERRAIN STUDY',16,accent,bold=700)
text(54,101,'Yaletown   /   Building heights',42,bold=700)
text(57,139,'2015 footprint polygons and 2016 LiDAR estimates   •   Heights above local ground',19,muted)
for i,label in enumerate(['Under 10 m','10 to &lt;20 m','20 to &lt;40 m','40 to &lt;70 m','70 m +','Unknown']):
    x=57+i*215
    point(x+8,181,colors[i],8)
    text(x+27,187,label,17)
s.append('<clipPath id="frame"><rect x="50" y="214" width="1300" height="686" rx="14"/></clipPath><g clip-path="url(#frame)"><rect x="50" y="214" width="1300" height="686" fill="#162736"/>')
for record in b:
    h=record['height_m']
    color=colors[5 if h is None else sum(h>=lim for lim in [10,20,40,70])]
    d=' '.join('M'+' L'.join('%.2f,%.2f'%project(pt) for pt in ring)+'Z' for ring in record['rings'])
    label=f"{record['id']} | {str(h)+' m' if h else 'Unknown'} | "+', '.join(record['review'])
    s.append(f'<path class="building" d="{d}" fill="{color}" fill-rule="evenodd" stroke="{bg}" stroke-width="1"><title>{label}</title></path>')

n={k:project(v['xy']) for k,v in g['nodes'].items()}
route=list(zip(g['loop'],g['loop'][1:]))
for p in profiles:
    pts=list(map(project,p['xyz']))
    a,bkey=p['a'],p['b']
    active=(a,bkey) in route or (bkey,a) in route
    line(pts,bg,9)
    line(pts,accent if active else '#678297' if p['mode']!='plaza' else '#ffbd69',5 if active else 2)
for key,(x,y) in n.items():
    point(x,y,white if key in g['loop'] else muted,4)
for key,name in [('RK','Drake'),('RD','Davie'),('RE','Helmcken'),('RN','Nelson'),('RS','Smithe')]:
    x,y=n[key]
    line([(x-44,233),(x+44,233)],bg,24)
    text(x,239,name,16,white,'middle')
for k,name in [('RK','Richards'),('OK','Homer'),('HK','Hamilton'),('MD','Mainland')]:
    x,y=n[k]
    line([(x-115,y),(x-25,y)],bg,25)
    text(x-69,y+6,name,16,white,'middle')
for x,y,msg in [(490,780,'Pacific Blvd'),(857,820,'Cambie')]:
    line([(x-51,y),(x+51,y)],bg,24)
    text(x,y+6,msg,16,white,'middle')
x,y=project(g['spawn']['xy'])
point(x,y,bg,12)
point(x,y,'#ffca79',8)
text(1297,669,'N',19,white,'middle',700)
line([(1251,718),(1288,681),(1273,683)],white,3)
line([(1288,681),(1286,696)],white,3)
line([(1120,817),(1120,824),(1277,824),(1277,817)],white,2)
text(1198,804,'100 m',16,white,'middle')
s.append('</g>')
text(56,946,'Road elevation along the 773 m loop',26,white,bold=700)
text(1340,945,'Metres relative to Mainland at Davie   •   Vertical scale exaggerated',16,muted,'end')
chain=[]
ticks=[]
for a,c in route:
    r=next(p for p in profiles if {p['a'],p['b']}=={a,c})
    points=r['xyz'] if a==r['a'] else r['xyz'][::-1]
    if chain: assert chain[-1]==points[0]
    ticks.append((len(chain)-1 if chain else 0,a))
    chain.extend(points[1:] if chain else points)
ticks.append((len(chain)-1,'MD'))
dist=[0.]
for p,q in zip(chain,chain[1:]):
    dist.append(dist[-1]+math.dist(p[:2],q[:2]))
graph=[(92+1222*d/dist[-1],1110-38*p[2]) for d,p in zip(dist,chain)]
for i in range(4):
    line([(92,1110-38*i),(1314,1110-38*i)],'#345063')
    text(74,1116-38*i,str(i),15,muted,'end')
line(graph,accent,4)
for i,key in ticks:
    x,y=graph[i]
    point(x,y,white)
    first,second=g['nodes'][key]['name'].split(' / ')
    text(x,1132,first,14,white,'middle')
    text(x,1149,'at '+second,13,muted,'middle')
    text(x,1171,f'{dist[i]:.0f} m',15,muted,'middle')
text(56,1206,'City of Vancouver  /  Natural Resources Canada HRDEM  /  © OpenStreetMap contributors, ODbL 1.0     •     Estimates for game development',15,muted)
s.append('</svg>')
(root/'Heights.svg').write_text('\n'.join(s),encoding='utf8')

