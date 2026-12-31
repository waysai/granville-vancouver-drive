"""Run from Granville with the City public-streets JSON export as argument."""
import json, sys, math
from pathlib import Path
roads = json.loads(Path(sys.argv[1]).read_text())
cols = "HOWE GRANVILLE SEYMOUR".split()
rows = "ROBSON SMITHE NELSON HELMCKEN DAVIE DRAKE".split()
def points(name):
    return {tuple(p) for r in roads if str(r['hblock']).endswith(' '+name+' ST') for p in r['geom']['geometry']['coordinates'] if len(p)==2 and isinstance(p[0],float)}
nodes={}
for row in rows:
    for col in cols:
        match=points(col)&points(row)
        assert len(match)==1,(row,col,match)
        nodes[row+' '+col]=match.pop()
lon,lat=nodes['SMITHE GRANVILLE']
xy={n:[round((x-lon)*111320*math.cos(math.radians(lat)),3),round((lat-y)*111220,3)] for n,(x,y) in nodes.items()}
edges=[]
for line in [[r+' '+c for c in cols] for r in rows]+[[r+' '+c for r in rows] for c in cols]:
    edges.extend(zip(line,line[1:]))
assert len(nodes)==18 and len(edges)==27
lengths=[math.dist(xy[a],xy[b]) for a,b in edges]
print(len(nodes),len(edges),min(lengths),max(lengths),sum(lengths))
assert min(lengths)>45 and max(lengths)<250
Path('Tools/grid.json').write_text(json.dumps(dict(lonlat=nodes,east_south_m=xy,edges=edges),indent=2))
