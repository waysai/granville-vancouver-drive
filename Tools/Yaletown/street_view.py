"""Render a self-contained layer viewer plus an SVG detail sheet."""
from street_base import *
import cmath
from html import escape

layers=[
 ('Buildings','#334b5d',['building']),
 ('Road estimates','#466882',['road width']),
 ('Sidewalks','#83e8ce',['sidewalk','crossing','steps']),
 ('City inventory','#80aafa',['sidewalk inventory','legal width']),
 ('Curb points','#91a9c3',['kerb']),
 ('Dock frontages','#ff9876',['historic dock frontage','loading zone']),
 ('Parking areas','#6186c9',['parking area']),
 ('Stall estimates','#cbdcff',['stall candidate']),
 ('Meters & zones','#ffdae1',['meter record','parking zone marker','motorcycle parking','accessible parking','motorcycle_parking']),
 ('Trees','#84ba74',['tree']),
 ('Lighting','#ffe48b',['light pole']),
 ('Furniture','#eeadf7',['bench','waste_basket','post_box','bicycle_parking','bollard','bus_stop','fountain']),
 ('Hydrants','#ff646c',['hydrant'])]
hidden={3,4,8,9,10,12}
features=read('streets.json')['features']
for b in read('buildings.json')['buildings']:
    features.append(dict(properties=dict(kind='building',ref=b['id'],height_m=b['height_m']),geometry=dict(type='Polygon',coordinates=b['rings'])))
def pos(p):
    z=complex(*p)*cmath.exp(.791j)
    return f'{z.real:.2f},{z.imag:.2f}'
def path(coords):return 'M'+' L'.join(map(pos,coords))
def label(x,y,t,size=4):
    return f'<text x="{x}" y="{y}" text-anchor="middle" font-size="{size}" fill="#e4edf7" stroke="#0c1925" stroke-width="{size*.37}" paint-order="stroke">{t}</text>'
groups=[]
buttons=[]
for j,(title,color,kinds) in enumerate(layers):
    items=[]
    for f in features:
        a=f['properties']
        k=a['kind']
        if k not in kinds:continue
        tip=' · '.join(str(v) if key=='kind' else key.replace('_',' ')+' '+str(v) for key,v in a.items() if v is not None and v!=[])
        geom=f['geometry']
        pts=geom['coordinates']
        c=color
        if geom['type']=='Point':
            x,y=pos(pts).split(',')
            r={'tree':1.2,'light pole':.83,'kerb':.58}.get(k,1.15)
            draw=f'circle cx="{x}" cy="{y}" r="{r}" fill="{c}" stroke="#102331" stroke-width=".18"'
        elif geom['type']=='LineString':
            size={'road width':a.get('width_m'),'historic dock frontage':2,'steps':1.3,'crossing':.8}.get(k,1)
            dash='stroke-dasharray="1 1"' if k in ['crossing','steps','historic dock frontage'] else ''
            if k=='road width' and a['paired_samples']==0:c='#574e68'
            draw=f'path d="{path(pts)}" fill="none" stroke="{c}" stroke-width="{size}" {dash}'
        else:
            d=' '.join(path(ring)+' Z' for ring in pts)
            fill='none' if k=='stall candidate' else c
            if a.get('review_near'):c='#ff9f7d'
            draw=f'path d="{d}" fill="{fill}" fill-rule="evenodd" stroke="{c if k!="building" else "#102331"}" stroke-width=".25"'
        tag=draw.split()[0]
        items.append(f'<{draw}><title>{escape(tip)}</title></{tag}>')
    groups.append(f'<g id="l{j}">'+''.join(items)+'</g>')
    tick='' if j in hidden else 'checked'
    buttons.append(f'<label><input type="checkbox" data-id="l{j}" {tick} style="accent-color:{color}">{escape(title)} <small>{len(items)}</small></label>')
labels=''.join(label(x,-229,t,8) for x,t in [(-165,'Drake'),(0,'Davie'),(165,'Helmcken'),(330,'Nelson'),(495,'Smithe')])
labels+=''.join(label(-195,y,t,7) for y,t in [(-212,'Richards'),(-112,'Homer'),(-55,'Hamilton')])
labels+=label(-23,2,'Mainland',6)+label(18,116,'Pacific Blvd',7)+label(270,145,'Cambie',7)
detail=label(0,-77,'Davie')+label(165,-77,'Helmcken')+label(330,-77,'Nelson')+label(76,-44,'Hamilton')+label(76,15,'Mainland')
detail+='<path d="M22 -2 L18 0 L22 2 Z" fill="#ffdc79"/>'+label(22,14,'Start',3.5)
credit='City of Vancouver  /  Natural Resources Canada  /  © OpenStreetMap contributors, ODbL 1.0'
def visible():return ''.join(v for i,v in enumerate(groups) if i not in hidden)
sheet=f'''<svg xmlns="http://www.w3.org/2000/svg" width="1440" height="680" viewBox="0 0 1440 680">
<rect width="1440" height="680" fill="#0c1925"/><g font-family="Segoe UI,Arial" fill="#edf4fa">
<text x="46" y="58" font-size="34" font-weight="700">Yaletown   /   Restaurant district</text>
<text x="46" y="92" font-size="19">Davie to Nelson    •    Preliminary streetscape    •    50 m scale bar</text>
<path d="M1200 74 h190" stroke="white" stroke-width="4"/>
<svg x="36" y="120" width="1368" height="419" viewBox="-15 -84 360 110" overflow="hidden">{visible()}{detail}</svg>
<text x="46" y="584" font-size="19"><tspan fill="#83e8ce">Sidewalks and crossings</tspan>　　 <tspan fill="#ff9876">Inferred dock frontages</tspan>　　 <tspan fill="#cbdcff">Stalls · coral edges for review</tspan>　　 <tspan fill="#eeadf7">Street furniture</tspan>　　 <tspan fill="#ffdc79">Start</tspan></text>
<text x="46" y="633" font-size="16" fill="#a4bcca">{credit}</text></g></svg>'''
(base/'Streets.svg').write_text(sheet,encoding='utf8')
html='''<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Yaletown | Street layers</title><style>
*{box-sizing:border-box}body{margin:0;font:15px Segoe UI,Arial;background:#0c1925;color:#eef6fa;display:flex;height:100vh}
aside{width:266px;background:#162a39;padding:20px;overflow:auto;flex-shrink:0}h1{font-size:25px;margin:0}p,small,footer{color:#aac3d3}
label{display:block;padding:5px 0;cursor:pointer}small{float:right}input{margin-right:10px}
button{background:#274758;color:white;border:0;border-radius:5px;padding:9px;cursor:pointer}
main{position:relative;flex:1;min-width:0}svg{height:100%;width:100%;touch-action:none;cursor:grab}svg :is(path,circle):hover{stroke:#fff;stroke-width:.8}
text{pointer-events:none}#tip{position:absolute;top:15px;left:15px;right:15px;background:#162a39e8;padding:12px;pointer-events:none;border-radius:6px}
footer{position:absolute;bottom:8px;left:12px;font-size:12px}a{color:#83e8ce}
@media(max-width:700px){body{flex-direction:column}aside{width:100%;height:32vh}}
</style><aside><h1>Yaletown</h1><p>Street layers · 10 blocks</p>
<button id="all">District</button> <button id="core">Restaurants</button> <button id="plus">+</button> <button id="minus">−</button><hr>''' + ''.join(buttons)+'''
<p>Drag to pan. Scroll to zoom. Select a feature to inspect it. Counts refer to records.</p>
<p>Coral stall edges flag nearby features for review. Purple roads use fallback widths. Road bands are centred for display.</p>
<a href="widths.csv">Road widths</a> · <a href="STREETS.md">Sources</a></aside>
<main><svg id="map" xmlns="http://www.w3.org/2000/svg">'''+''.join(groups)+f'<g id="districtLabels">{labels}</g><g id="coreLabels">{detail}</g>'+'''</svg>
<div id="tip">Select a street, stall, or object for source details.</div><footer>'''+credit+'''</footer></main>
<script>
const $=id=>document.getElementById(id),m=$('map')
let box,drag
function draw(b){$('districtLabels').style.display=b[2]>530?'':'none';$('coreLabels').style.display=b[2]>530?'none':'';box=b;m.setAttribute('viewBox',b.join(' '))}
$('all').onclick=()=>draw([-225,-265,765,470])
$('core').onclick=()=>draw([-20,-108,370,160])
$('core').click()
for(const el of document.querySelectorAll('input')){
 el.onchange=()=>$(el.dataset.id).style.display=el.checked?'':'none';el.onchange()
}
function zoom(k,x=box[0]+box[2]/2,y=box[1]+box[3]/2){
 if(box[2]*k>1600||box[2]*k<15)return
 draw([x+(box[0]-x)*k,y+(box[1]-y)*k,box[2]*k,box[3]*k])
}
$('plus').onclick=()=>zoom(.7)
$('minus').onclick=()=>zoom(1/.7)
m.onwheel=e=>{e.preventDefault();let p=new DOMPoint(e.clientX,e.clientY).matrixTransform(m.getScreenCTM().inverse());zoom(e.deltaY>0?1.2:1/1.2,p.x,p.y)}
m.onpointerdown=e=>{drag=[e.clientX,e.clientY,box];let t=e.target.querySelector(':scope > title');if(t)$('tip').textContent=t.textContent;m.setPointerCapture(e.pointerId)}
m.onpointermove=e=>{if(!drag)return;let [x,y,b]=drag,k=m.getScreenCTM().a;draw([b[0]+(x-e.clientX)/k,b[1]+(y-e.clientY)/k,b[2],b[3]])}
m.onlostpointercapture=m.onpointercancel=m.onpointerup=()=>drag=null
</script>'''
(base/'Streets.html').write_text(html,encoding='utf8')




