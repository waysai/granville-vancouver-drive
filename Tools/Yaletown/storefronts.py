from street_base import *
from shapely.geometry import Point,Polygon
import csv
rows=read('Source/storefronts-2026.json')
matches={8304:5004150323,8306:5380908922,8320:1219255827,8321:6758046639,8335:4434847322,8340:4434847234,8342:1187574399,8345:1606145238,8350:4433659022,8353:4433659024,8354:4433658972,8414:4842937923,8415:4842976322,8418:652955247,8423:10066531383,8426:4842907227,8428:8533748445,8430:8533751526,8431:4842907228,8434:12703364034,8435:652955244,8437:2915198301,8459:1198763177,8460:4842907238,8461:652955240,8463:903721300,8464:1198758970,8466:14389073101,8469:4435420480,8470:4435420486,8475:4435421593,8477:2270985533}
if not (base/'Source/store-pois.json').exists():
    root=et.parse(os.environ['TEMP']+'/api.openstreetmap.org-yal.dat')
    write('Source/store-pois.json',{n.get('id'):[float(n.get('lon')),float(n.get('lat'))] for n in root.findall('node') if int(n.get('id')) in matches.values()})
pois=read('Source/store-pois.json')
buildings={b['id']:Polygon(b['rings'][0],b['rings'][1:]) for b in read('buildings.json')['buildings']}
counts=collections.Counter(tuple(coords(r)) for r in rows)
records=[]
for r in rows:
    key=r['store_id']
    osm=matches.get(key)
    ll=pois[str(osm)] if osm else coords(r)
    p=Point(xy(ll))
    hits=[i for i,poly in buildings.items() if poly.covers(p)]
    note={8466:'Rosalia Osteria reported November 2026',8469:'Ray’s lists this address',8465:'Bistro Sakana closure reported. Hold replacement sign.'}.get(key,'')
    records.append(dict(store_id=key,city_address=r['address'],door_label=r['address_above_door'],spring_2026=r['business_name'],category=r['general_business_category'],later_note=note,shared_city_point_count=counts[tuple(coords(r))],locator='OSM venue' if osm else 'City parcel',osm_node=osm or '',east_m=p.x,south_m=p.y,footprint_candidate=hits[0] if len(hits)==1 else ''))
assert len(records)==len(set(r['store_id'] for r in records))==105
assert set(matches)<=set(r['store_id'] for r in rows)
with (base/'Storefronts.csv').open('w',encoding='utf-8-sig',newline='') as f:
    out=csv.DictWriter(f,fieldnames=records[0]);out.writeheader();out.writerows(records)
print(len(matches),len(counts),sum(bool(r['footprint_candidate']) for r in records))
for r in records:
 if r['osm_node']: print(r['store_id'],r['spring_2026'][:15],r['footprint_candidate'])
