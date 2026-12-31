"""Check clearance against generated oriented boxes. No UE installation needed."""
from roads import load_grid, layout, start, unit
import cmath
import math



def clearance(point, box):
    local = (point-box.center)*cmath.exp(-1j*math.radians(box.yaw))
    return max(abs(local.real)-box.size[0]/2, abs(local.imag)-box.size[1]/2)


def verify():
    p, edges = load_grid()
    deck, *objects = layout(p)
    walks = [b for b in objects if b.label.startswith("Sidewalk")]
    assert len(p)==18 and len(edges)==len(set(map(tuple,edges)))==27
    assert len(walks)==10 and len(objects)==70
    assert all(min(b.size)>0 for b in [deck]+objects)
    assert deck.bottom+deck.size[2]==0
    reached = {"ROBSON GRANVILLE"}
    for _ in p:
        for a,b in edges:
            if a in reached or b in reached:
                reached.update([a,b])
    assert reached==set(p)
    for b in objects:
        if b not in walks:
            parent = next(w for w in walks if clearance(b.center,w)<0)
            assert b.yaw==parent.yaw and b.bottom==parent.size[2]
            delta = (b.center-parent.center)*cmath.exp(-1j*math.radians(b.yaw))
            for i,v in enumerate((delta.real,delta.imag)):
                assert abs(v)+b.size[i]/2 <= parent.size[i]/2-3.99
    pos,yaw = start(p)
    assert min(clearance(pos,w) for w in walks)>5
    assert abs(cmath.exp(1j*math.radians(yaw))-unit(p["SMITHE GRANVILLE"]-p["ROBSON GRANVILLE"]))<.001
    minimum = 100
    for a,b in edges:
        n = math.ceil(abs(p[b]-p[a])*2)
        for i in range(n+1):
            point = p[a]+(p[b]-p[a])*i/n
            assert clearance(point,deck)<-10
            minimum = min(minimum, *(clearance(point,w) for w in walks))
    assert minimum>8.5, minimum
    print(f"18 connected junctions, 27 segments, 10 sidewalks, 60 buildings. Minimum sampled clearance {minimum:.2f} m.")
    return p,walks,objects


if __name__=="__main__":
    verify()
