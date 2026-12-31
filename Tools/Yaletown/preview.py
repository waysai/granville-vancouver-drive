"""Render a rotated, scaled street map with the restaurant streets horizontal."""
import cmath
import json
from pathlib import Path
from verify import check

here = Path(__file__).resolve().parent
g = json.loads((here/'network.json').read_text(encoding='utf8'))
check(g)
ink, muted, road, teal, gold = '#edf4f6','#adc1d0','#607a90','#53e4c1','#ffbf67'
s = ['''<svg xmlns="http://www.w3.org/2000/svg" width="1240" height="960" viewBox="0 0 1240 960">
<title>Yaletown restaurant district — first drive</title>
<desc>Start on Mainland approaching Davie. Turn right onto Davie, Hamilton, Nelson, and Mainland. Helmcken plaza is pedestrian only.</desc>
<rect width="1240" height="960" fill="#101b27"/>
<g font-family="Segoe UI, Arial, sans-serif" fill="#edf4f6">''']

def text(x,y,label,size=16,color=ink,weight=500,rot=0,anchor='start'):
    s.append(f'<text transform="translate({x:.1f} {y:.1f}) rotate({rot})" font-size="{size}" fill="{color}" font-weight="{weight}" text-anchor="{anchor}">{label}</text>')

def path(pts,color,width,dash='none'):
    data=' '.join(f'{x:.1f},{y:.1f}' for x,y in pts)
    s.append(f'<polyline points="{data}" stroke="{color}" stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round" stroke-dasharray="{dash}" fill="none"/>')

def point(x,y,r,c):
    s.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{r}" fill="{c}"/>')

def project(p):
    z=complex(*p)*cmath.exp(.791j)*1.55
    return 337+z.real,555+z.imag

def arrow(x,y,angle,color=ink,scale=1):
    s.append(f'<path transform="translate({x:.1f} {y:.1f}) rotate({angle}) scale({scale})" d="M8 0 L-6 -5 L-3 0 L-6 5 Z" fill="{color}"/>')

n={k:project(v['xy']) for k,v in g['nodes'].items()}
text(54,47,'VANCOUVER    /    FIRST DRIVE',15,teal,700)
text(52,99,'Yaletown restaurant district',43,ink,700)
text(54,132,'10 road blocks     /     21 junctions     /     3.75 km of streets',19,muted)
arrow(1163,76,-45,ink,2.3)
text(1182,57,'N',15,ink,700)
for i,ring in enumerate(g['blocks']):
    pts=[n[k] for k in ring]
    x,y=[sum(v)/len(v) for v in zip(*pts)]
    if i==6: x,y=411,518
    if i==7: x,y=726,658
    text(x,y+8,f'{i+1:02}',23,'#637d90',600,anchor='middle')
route=set(zip(g['loop'],g['loop'][1:]))
for r in g['links']:
    a,b=r['a'],r['b']
    pts=list(map(project,r['xy']))
    if r['mode']=='plaza':
        path(pts,gold,5,'3 9')
        continue
    active=(a,b) in route or (b,a) in route
    path(pts,teal if active else road,14 if active else 12)
    if r['mode']=='one' or active:
        x,y=n[a]
        u,v=n[b]
        deg=cmath.phase(complex(u-x,v-y))*57.2958
        if (b,a) in route: deg+=180
        arrow((x+u)/2,(y+v)/2,deg,'#133745' if active else ink)
for k,(x,y) in n.items():
    point(x,y,8,'#101b27')
    point(x,y,5,ink if g['nodes'][k]['signal'] else road)
for key,label in [('RK','Richards'),('OK','Homer'),('HK','Hamilton')]:
    text(68,n[key][1]+5,label,14,ink,600,anchor='end')
for key,label in [('RK','Drake'),('RD','Davie'),('RE','Helmcken'),('RN','Nelson'),('RS','Smithe')]:
    text(n[key][0],195,label,18,ink,600,anchor='middle')
text(829,538,'Mainland',18,teal,700,anchor='end')
text(713,453,'Hamilton',16,teal,600,anchor='middle')
text(610,520,'Plaza',15,gold,600)
text(752,769,'Cambie',18,ink,600,-13)
text(327,724,'Pacific Boulevard',18,ink,600,26)
x,y=project(g['spawn']['xy'])
point(x,y,15,'#101b27')
point(x,y,12,gold)
arrow(x,y,180,'#101b27')
text(x-10,y+38,'START',15,gold,700)
text(x-10,y+60,'Mainland at Davie',16,ink,600)
path([(1005,517),(1005,525),(1160,525),(1160,517)],muted,2)
text(1083,510,'100 m',15,muted,anchor='middle')
path([(54,823),(1186,823)],'#35495b',1)
path([(60,858),(98,858)],teal,9)
text(114,864,'773 m test loop',17)
arrow(320,858,0)
text(339,864,'One-way travel',17)
point(522,858,5,ink)
text(537,864,'Signal match',17)
path([(713,858),(751,858)],gold,4,'3 8')
text(768,864,'Pedestrian plaza',17)
text(54,899,'Game map. Arrows on the highlighted loop show the test direction. Road widths are symbolic.',15,muted)
text(54,928,'Contains information licensed under the Open Government Licence – Vancouver.   © OpenStreetMap contributors, ODbL 1.0.',14,muted)
s.append('</g></svg>')
(here/'Yaletown.svg').write_text('\n'.join(s),encoding='utf8')

