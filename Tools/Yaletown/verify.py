import json, math
from pathlib import Path


def check(g):
    nodes = g["nodes"]
    streets = [r for r in g["links"] if r["mode"]!="plaza"]
    assert len(streets)-len(nodes)+1==len(g["blocks"])==10
    travel = {}
    borders = {}
    for r in g["links"]:
        a,b = r["a"],r["b"]
        assert r["xy"][0]==nodes[a]["xy"] and r["xy"][-1]==nodes[b]["xy"]
        assert 35<r["length_m"]<300, r
        assert abs(sum(map(math.dist,r["xy"],r["xy"][1:]))-r["length_m"])<.001
        if r["mode"]=="plaza":
            assert (a,b)==("HE","ME")
            continue
        travel[a,b]=r["length_m"]
        if r["mode"]=="both":
            travel[b,a]=r["length_m"]
        borders[frozenset([a,b])]=[]
    assert ("HE","ME") not in travel and ("ME","HE") not in travel
    for ring in g["blocks"]:
        assert len(set(ring))==len(ring)
        for a,b in zip(ring,ring[1:]+ring[:1]):
            borders[frozenset([a,b])].append((a,b))
    for pairs in borders.values():
        assert len(pairs)==1 or (len(pairs)==2 and pairs[0]==pairs[1][::-1]), pairs
    for direction in [list(travel),[(b,a) for a,b in travel]]:
        seen={"MD"}
        for _ in nodes:
            seen.update(b for a,b in direction if a in seen)
        print("Reachable" if direction==list(travel) else "Can return",len(seen),"of",len(nodes),"missing",set(nodes)-seen)
        assert seen==set(nodes)
    route=g["loop"]
    assert route[0]==route[-1]=="MD"
    distance=sum(travel[a,b] for a,b in zip(route,route[1:]))
    print(len(nodes),"junctions,",len(streets),"roads,",len(g["blocks"]),"blocks,",
          sum(bool(n["signal"]) for n in nodes.values()),"signal matches")
    print(round(sum(r["length_m"] for r in streets),1),"m of roads,",round(distance,1),"m loop")


if __name__=="__main__":
    check(json.loads(Path(__file__).with_name("network.json").read_text(encoding="utf-8")))
