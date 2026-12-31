from street_base import *
r=et.parse(os.environ['TEMP']+'/api.openstreetmap.org-yal.dat')
nodes={n.get('id'):[float(n.get('lon')),float(n.get('lat'))] for n in r.findall('node')}
features=[]
for w in r.getroot():
 t={a.get('k'):a.get('v') for a in w.findall('tag')}
 if not (t.get('footway') in ('sidewalk','crossing') or t.get('barrier') in ('kerb','bollard') or t.get('parking') in ('lane','street_side') or t.get('amenity') in ('bench','waste_basket','post_box','bicycle_parking','loading_dock','parking_space','motorcycle_parking') or t.get('highway') in ('bus_stop','steps')):continue
 if w.tag not in ('node','way'):continue
 pts=[nodes[n.get('ref')] for n in w.findall('nd')] if w.tag=='way' else [nodes[w.get('id')]]
 features.append(dict(id=w.tag+'/'+w.get('id'),pts=pts,tags={k:t[k] for k in ['footway','amenity','parking','parking:condition','orientation','capacity','width','barrier','highway','kerb','surface','wheelchair','bicycle_parking'] if k in t}))
write('Source/Streets/osm.json',features)
