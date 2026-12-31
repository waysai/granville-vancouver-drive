"""Create local and geographic streetscape layers. All local coordinates in metres."""
from street_base import *
from statistics import median
from shapely.geometry import Point,LineString,Polygon,mapping
from shapely.ops import unary_union,substring
from shapely import get_parts,transform
import csv

roads={r['a']+'-'+r['b']:LineString(r['xy']) for r in g['links']}
network=unary_union(list(roads.values()))
extent=network.buffer(16)
features=[]
def add(kind,geom,source,ref,quality='mapped',**attrs):
    if geom.is_empty:return
    assert geom.is_valid,(kind,ref)
    features.append((geom,dict(kind=kind,source=source,ref=str(ref),quality=quality,**attrs)))

def point_layer(dataset,kind,fields):
    for i,r in enumerate(city(dataset)):
        p=Point(xy(coords(r)))
        if not extent.covers(p):continue
        attrs={k:r[k] for k in fields.split()}
        if dataset=='parking-meters':
            if r['meter_head']=='Zone Only': category='parking zone marker'
            else: category='meter record'
        else:category=kind
        add(category,p,dataset,i,**attrs)

point_layer('water-hydrants','hydrant','id active color')
point_layer('public-trees','tree','asset_id common_name height_m')
point_layer('street-lighting-poles','light pole','block_number node_number')
point_layer('drinking-fountains','fountain','mapid location')
point_layer('disability-parking','accessible parking','object_id spaces location')
point_layer('motorcycle-parking','motorcycle parking','meter_id service_status')
point_layer('parking-meters','meter record','meter_id post_feature_id meter_head service_status vehicle_type')
point_layer('right-of-way-widths','legal width','width')
for r in city('sidewalk-condition-rating'):
    lines=coords(r)
    if r['geom']['geometry']['type']=='LineString':lines=[lines]
    for part in lines:
        for line in get_parts(LineString(list(map(xy,part))).intersection(extent)):
            if line.length>3:
                add('sidewalk inventory',line,'sidewalk-condition-rating',r['object_id'],block=r['hundred_block'],condition=r['sidewalk_condition_index_rating'])

walks=[]
parking=[]
dock_paths={'way/972119772':(0,6),'way/895770575':(0,5),'way/972119782':(1,7),'way/728181688':(0,5)}
for f in read('Source/Streets/osm.json'):
    t=f['tags']
    ref=f['id']
    pts=list(map(xy,f['pts']))
    if len(pts)==1:geom=Point(pts[0])
    elif pts[0]==pts[-1]:geom=Polygon(pts)
    else:geom=LineString(pts)
    if not extent.intersects(geom):continue
    if ref in dock_paths:
        i,j=dock_paths[ref]
        add('historic dock frontage',LineString(pts[i:j+1]),'OSM + City heritage references',ref,'inferred',use='raised walkway candidate, extent and height unverified')
    if t.get('parking') in ('lane','street_side') and geom.geom_type=='Polygon':
        if not extent.covers(geom.centroid): continue
        if t.get('parking:condition')=='loading':
            add('loading zone',geom,'OSM',ref,**t)
        else:
            add('parking area',geom,'OSM',ref,**t)
            parking.append((geom,ref,t))
    elif t.get('footway') in ('sidewalk','crossing') or t.get('highway')=='steps':
        for line in get_parts(geom.intersection(extent)):
            if line.geom_type!='LineString' or line.length<1:continue
            kind=t.get('footway','steps')
            add(kind,line,'OSM',ref,**t)
            if kind=='sidewalk':walks.append(line)
    elif geom.geom_type=='Point':
        kind=t.get('amenity') or t.get('barrier') or t.get('highway')
        if kind:add(kind,geom,'OSM',ref,**t)

# Subdivide mapped parking polygons. Diagonal banks follow the end edges.
for poly,ref,t in parking:
    if ref=='way/1371337282':
        # Curved parking bank. Follow its two sides instead of fitting a box.
        pts=list(poly.exterior.coords)
        u,v=LineString(pts[1:6]),LineString(pts[6:][::-1])
        count=int(min(u.length,v.length)//6)
        for i in range(count):
            def part(side):return list(substring(side,i/count,(i+1)/count,normalized=True).coords)
            stall=Polygon(part(u)+part(v)[::-1])
            add('stall candidate',stall.intersection(poly),'subdivision of OSM parking',ref,'estimated',index=i+1,layout='parallel')
        continue
    rect=poly.minimum_rotated_rectangle
    edges=list(zip(rect.exterior.coords,list(rect.exterior.coords)[1:]))
    a,b=max(edges,key=lambda pair:math.dist(*pair))
    origin=complex(*a)
    axis=(complex(*b)-origin)/math.dist(a,b)
    if ((complex(*poly.centroid.coords[0])-origin)/axis).imag<0:
        origin=complex(*b)
        axis=-axis
    length=math.dist(a,b)
    depth=rect.area/length
    diagonal=t.get('orientation')=='diagonal'
    skew=0
    if diagonal:
        arr=[(complex(*p)-origin)/axis for p in poly.exterior.coords]
        steep=[(v-u) for u,v in zip(arr,arr[1:]) if abs((v-u).imag)>depth*.65]
        skew=median(v.real/v.imag for v in steep)*depth
    pitch=2.55*math.hypot(1,skew/depth) if diagonal else (6 if depth<4 else 2.7)
    usable=length-abs(skew)
    count=int(t.get('capacity') or math.floor(usable/pitch))
    if not 1.6<depth<8 or count<1:continue
    def pos(i,j):
        p=origin+axis*(max(0,-skew)+i*usable/count+j*complex(skew,depth))
        return (p.real,p.imag)
    for i in range(count):
        stall=Polygon([pos(i,0),pos(i+1,0),pos(i+1,1),pos(i,1)])
        if poly.intersection(stall).area<.82*stall.area:continue
        add('stall candidate',stall.intersection(poly), 'subdivision of OSM parking',ref,'estimated',index=i+1,layout='diagonal' if diagonal else 'parallel' if depth<4 else 'perpendicular')

# Estimate left/right offsets in the direction of each link. Positive cross
# product is the right side in east/south coordinates.
walknet=unary_union(walks)
widths=[]
for link,line in roads.items():
    r=next(v for v in g['links'] if v['a']+'-'+v['b']==link)
    if r['mode']=='plaza':continue
    pairs=[]
    for i in range(2,9):
        m=i*line.length/10
        def at(d):return complex(*line.interpolate(d).coords[0])
        tangent=at(m+1)-at(m-1)
        normal=1j*tangent/abs(tangent)
        def pt(d):
            v=at(m)+normal*d
            return v.real,v.imag
        offsets=[]
        for sign in [-1,1]:
            section=LineString([pt(sign*2.7),pt(sign*21)])
            cut=walknet.intersection(section)
            if cut.is_empty:break
            offsets.append(Point(pt(0)).distance(cut))
        if len(offsets)==2:pairs.append(offsets)
    if len(pairs)>=3:
        left,right=[round(median(v)-1.5,2) for v in zip(*pairs)]
        method='paired sidewalk paths'
    else:
        left=right={'Pacific':11,'Cambie':10,'Nelson':7,'Smithe':7,'Richards':6}.get(r['street'],5.5)
        method='prototype fallback'
    width=round(left+right,2)
    record=dict(link=link,street=r['street'],left_m=left,right_m=right,width_m=width,paired_samples=len(pairs),method=method)
    widths.append(record)
    add('road width',line,method,link,'estimated',**record)

checks={'crossing':1.0,'hydrant':3.0,'steps':.75,'accessible parking':4.0,'motorcycle parking':4.0,'loading zone':1.0}
nearby=[(geom,a['kind']) for geom,a in features if a['kind'] in checks]
for geom,a in features:
    if a['kind']=='stall candidate':
        a['review_near']=sorted({kind for other,kind in nearby if geom.distance(other)<checks[kind]})
credit=g['credit']
def geo(x,y):return lon+x/east,lat-y/south
def export(world):
    return dict(credit=credit,features=[dict(type='Feature',properties=attr,geometry=mapping(transform(geom,geo,interleaved=False) if world else geom)) for geom,attr in features])
write('streets.json',dict(axes='east,south metres from MD',**export(False)))
write('Streets.geojson',dict(type='FeatureCollection',**export(True)))
with (base/'widths.csv').open('w',newline='') as fp:
    out=csv.DictWriter(fp,fieldnames=widths[0])
    out.writeheader()
    out.writerows(widths)
print(collections.Counter(a['kind'] for _,a in features))

