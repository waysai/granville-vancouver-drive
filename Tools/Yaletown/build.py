"""Rebuild the Yaletown road graph from City of Vancouver JSON exports."""
import json
import math
import sys
from pathlib import Path
from collections import defaultdict

HERE = Path(__file__).resolve().parent
# Each identifier names the two streets at a junction. Order follows travel
# on one-way streets. Split directions on divided roads are collapsed.
names = dict(R="Richards", O="Homer", H="Hamilton", M="Mainland", C="Cambie",
             P="Pacific", N="Nelson", E="Helmcken", D="Davie", K="Drake", S="Smithe")
lines = [
    ("S","OS RS","one"), ("R","RS RN RE RD RK","one"), ("O","OS ON OE OD OK","both"),
    ("H","HK HD HE HN","one"), ("M","MN ME MD","one"),
    ("N","RN ON HN MN CN","one"), ("E","RE OE HE","both"),
    ("E","HE ME","plaza"), ("D","RD OD HD MD DP","both"),
    ("K","RK OK HK","one"), ("K","HK KP","both"),
    ("C","CN CP","both"), ("P","CP DP KP","both")]
loop = "MD HD HE HN MN ME MD".split()
# Rings follow vehicle links only. The plaza divides one vehicle loop on foot.
rings = ["RN ON OE RE", "RE OE OD RD", "RD OD OK RK",
         "ON HN HE OE", "OE HE HD OD", "OD HD HK OK",
         "HN MN ME MD HD HE", "MN CN CP DP MD ME",
         "HD MD DP KP HK", "RS OS ON RN"]


def coordinates(row):
    return row["geom"]["geometry"]["coordinates"]


def build(streets, signals):
    adj = defaultdict(lambda: defaultdict(list))
    for row in streets:
        label = row["hblock"] or ""
        for k,name in names.items():
            if label.endswith(" "+name.upper()+(" BOULEVARD" if k=="P" else " ST")):
                pts = list(map(tuple,coordinates(row)))
                for a,b in zip(pts,pts[1:]):
                    adj[k][a].append(b)
                    adj[k][b].append(a)
                break
    ll = {}
    for key in sorted({n for _,line,_ in lines for n in line.split()}):
        a,b = key
        matches = set(adj[a]) & set(adj[b])
        if len(matches)!=1:
            raise ValueError((key,matches))
        ll[key] = matches.pop()
    lon,lat = ll["MD"]
    # WGS84 radii at the origin, local east and south in metres.
    phi = math.radians(lat)
    e2 = 0.00669437999014
    q = 1-e2*math.sin(phi)**2
    east = math.pi/180*6378137*math.cos(phi)/math.sqrt(q)
    south = math.pi/180*6378137*(1-e2)/q**1.5

    def xy(p):
        return [round((p[0]-lon)*east,3), round((lat-p[1])*south,3)]

    nodes = {}
    for key,p in ll.items():
        dist,kind = min((math.dist(xy(p),xy(coordinates(s))),s["type"]) for s in signals)
        nodes[key] = dict(name=" / ".join(names[k] for k in key),lonlat=p,xy=xy(p),
                          signal=kind if dist<=15 else None,signal_offset_m=round(dist,2) if dist<=15 else None)

    def trace(k,a,b):
        queue = [[ll[a]]]
        seen = {ll[a]}
        for path in queue:
            if path[-1]==ll[b]:
                return path
            for v in adj[k][path[-1]]:
                if v not in seen and (v==ll[b] or v not in ll.values()):
                    queue.append(path+[v])
                    seen.add(v)
        raise ValueError(f"No continuous city geometry for {k} {a}-{b}")

    features = []
    roads = []
    for k,line,mode in lines:
        seq = line.split()
        for a,b in zip(seq,seq[1:]):
            pts = trace(k,a,b)
            local = list(map(xy,pts))
            length = sum(map(math.dist,local,local[1:]))
            props = dict(street=names[k],a=a,b=b,mode=mode,length_m=round(length,3))
            roads.append(dict(**props,xy=local))
            features.append(dict(type="Feature",properties=props,geometry=dict(type="LineString",coordinates=pts)))
    for key,n in nodes.items():
        features.append(dict(type="Feature",properties=dict(id=key,name=n["name"],signal=n["signal"]),
                             geometry=dict(type="Point",coordinates=n["lonlat"])))
    # Spawn on the centreline, 22 m before the intersection. Lane offset awaits surveys.
    x,y = nodes["ME"]["xy"]
    spawn = dict(link=["ME","MD"],xy=[round(22*v/math.hypot(x,y),3) for v in (x,y)],
                 yaw_deg=round(math.degrees(math.atan2(-y,-x)),3))
    graph = dict(origin="MD",axes="east,south metres",nodes=nodes,links=roads,
                 blocks=[s.split() for s in rings],loop=loop,spawn=spawn)
    return graph,dict(type="FeatureCollection",features=features)


if __name__=="__main__":
    from verify import check
    graph,geo = build(*(json.loads(Path(f).read_text(encoding="utf-8")) for f in sys.argv[1:]))
    check(graph)
    for file,obj in [("network.json",graph),("Yaletown.geojson",geo)]:
        obj["credit"]="Contains information licensed under the Open Government Licence – Vancouver. Direction and access review © OpenStreetMap contributors, ODbL 1.0. See README.md."
        (HERE/file).write_text(json.dumps(obj,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")

