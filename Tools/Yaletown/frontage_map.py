from street_base import *
import csv,cmath,html
rows={int(r['store_id']):r for r in csv.DictReader((base/'Storefronts.csv').open(encoding='utf-8-sig'))}
ids=[8477,8475,8470,8469,8466,8463,8464,8461,8435,8340,8335,8321,8320,8306,8345]
names=['Starbucks','Hannam / Strozzi','Mister','Ray’s','Rosalia Osteria','Yaletown Brewing','Minami','Earls','The Greek','Hapa Izakaya','The Flying Pig','Elisa','Blue Water Cafe','The Parlour','Rodney’s']
s=['''<svg xmlns="http://www.w3.org/2000/svg" width="1460" height="850" viewBox="0 0 1460 850">
<title>Yaletown façade references • location index</title><rect width="1460" height="850" fill="#0e1d28"/>
<g font-family="Segoe UI,Arial" fill="#eef6fa">''']
def txt(x,y,v,size=17,c='#eef6fa',anchor='start',weight=500):
    s.append(f'<text x="{x}" y="{y}" text-anchor="{anchor}" fill="{c}" font-size="{size}" font-weight="{weight}">{html.escape(v)}</text>')
def orient(p):return complex(*p)*cmath.exp(.791j)
def screen(p):
    v=orient(p)
    return 380+v.real*2.92,467+v.imag*2.92
def path(pts):return 'M'+' L'.join('%.1f,%.1f'%screen(p) for p in pts)
green='#6ee3c2'
orange='#ffc479'
gray='#b2c7d2'
txt(48,47,'VANCOUVER     /     STREET REFERENCES                                      DEC 2026',16,green,weight=700)
txt(46,105,'Yaletown   /   Façade locator',44,weight=700)
txt(48,141,'Mainland and Hamilton streets     •     Numbers match the field guide. Pins locate businesses, not doors.',19,gray)
s.append('<clipPath id="box"><rect x="45" y="178" width="1370" height="371" rx="12"/></clipPath><g clip-path="url(#box)"><rect x="45" y="178" width="1370" height="371" fill="#172f40"/>')
for b in read('buildings.json')['buildings']:
    d=' '.join(path(r)+'Z' for r in b['rings'])
    s.append(f'<path d="{d}" fill="#355266" fill-rule="evenodd" stroke="#142a39" stroke-width="1.6"/>')
for l in g['links']:
    dash='stroke-dasharray="3 8"' if l['mode']=='plaza' else ''
    s.append(f'<path d="{path(l["xy"])}" fill="none" stroke="#7799aa" stroke-width="2" {dash}/>')
for key,name in [('HD','Davie'),('HE','Helmcken'),('HN','Nelson')]:
    x,_=screen(g['nodes'][key]['xy'])
    s.append(f'<rect x="{x-51}" y="183" width="102" height="28" rx="6" fill="#0e1d28"/>')
    txt(x,203,name,17,anchor='middle')
for y,label,c in [(307,'HAMILTON',orange),(473,'MAINLAND',green)]:
    s.append(f'<rect x="65" y="{y-22}" width="124" height="30" rx="6" fill="#0e1d28"/>')
    txt(127,y,label,16,c,'middle',700)
x,y=screen(g['spawn']['xy'])
s.append(f'<path d="M{x-9} {y} l16 -8 v16Z" fill="#fff"/>')
txt(x+15,y+17,'Start',16)
s.append('</g>')
def badge(x,y,num,c):
    s.append(f'<circle cx="{x}" cy="{y}" r="14" fill="{c}" stroke="#0e1d28" stroke-width="2"/>')
    txt(x,y+4.8,f'{num:02}',13,'#0e1d28','middle',750)
seen=[]
for j,(i,name) in enumerate(zip(ids,names)):
    r=rows[i]
    assert r['osm_node'] and r['footprint_candidate']
    x,y=screen([float(r['east_m']),float(r['south_m'])])
    if i==8469:
        s.append(f'<path d="M{x} {y} v-32" stroke="#6ee3c2" stroke-width="2"/><circle cx="{x}" cy="{y}" r="3" fill="#6ee3c2"/>')
        y-=32
    assert 60<x<1400 and 193<y<534
    assert all(math.dist((x,y),other)>28 for other in seen)
    seen.append((x,y))
    c=green if j<9 else orange
    s.append('<g><title>'+html.escape(name+' · '+r['city_address']+' · '+r['footprint_candidate'])+'</title>')
    badge(x,y,j+1,c)
    s.append('</g>')
    xx,yy=65+(j//5)*455,590+(j%5)*40
    badge(xx,yy,j+1,c)
    txt(xx+24,yy+6,name,18)
    txt(xx+402,yy+6,'1185 / 1175 Mainland' if i==8475 else r['city_address'].title(),16,gray,'end')
txt(48,813,'City of Vancouver storefronts and building outlines    /    © OpenStreetMap contributors, ODbL 1.0    /    Locations approximate',16,gray)
s.append('</g></svg>')
(base/'Frontages.svg').write_text('\n'.join(s),encoding='utf8')


