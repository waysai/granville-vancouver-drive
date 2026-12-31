"""Build Phase 5 (Drive20) Grand Downtown Tour autopilot route (`tour20.json`) over the 882-lane directed road graph.

Traverses: Yaletown Mainland -> Pacific Blvd Waterfront -> Beach Ave / West End -> Robson St -> Granville St -> Water St Gastown -> back to Yaletown.
Run:
    uv run --no-project --with numpy python Tools/Downtown/build_tour20.py
"""
from __future__ import annotations

from collections import defaultdict
import heapq
import json
import math
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def main() -> None:
    dt = json.loads((ROOT / "Content/Yaletown/Data/downtown.json").read_text(encoding="utf8"))
    lanes = dt["lanes"]

    # Outer `dt` lanes are bidirectional streets stored once -> expand each `dt` lane into forward + reverse directed edges
    edges = []  # (pts_np, street, length)
    for l in lanes:
        pts = np.array(l["pts"], dtype=float)
        L = float(np.linalg.norm(np.diff(pts, axis=0), axis=1).sum())
        edges.append((pts, l["street"], L))
        if l.get("from", "").startswith("dt"):
            edges.append((pts[::-1].copy(), l["street"], L))

    starts = np.array([e[0][0][:2] for e in edges], dtype=float)
    ends = np.array([e[0][-1][:2] for e in edges], dtype=float)

    adj: dict[int, list[tuple[int, float]]] = defaultdict(list)
    for i, (pts_i, _, _) in enumerate(edges):
        ex, ey = ends[i]
        d2 = (starts[:, 0] - ex) ** 2 + (starts[:, 1] - ey) ** 2
        pi_end = pts_i[-1][:2] - pts_i[-2][:2]
        pi_end /= max(1e-6, np.linalg.norm(pi_end))
        for j in np.where(d2 < 2200.0 * 2200.0)[0]:
            j = int(j)
            if j == i:
                continue
            pts_j = edges[j][0]
            pj_st = pts_j[1][:2] - pts_j[0][:2]
            pj_st /= max(1e-6, np.linalg.norm(pj_st))
            if float(np.dot(pi_end, pj_st)) < -0.60:
                continue
            adj[i].append((j, edges[j][2] + math.sqrt(float(d2[j]))))

    def nearest_lane(x_cm: float, y_cm: float, prefer_street: str | None = None) -> int:
        best_i, best_d = 0, 1e18
        for i, (pts, st, _) in enumerate(edges):
            if prefer_street and prefer_street.lower() not in st.lower():
                continue
            d = float(np.hypot(pts[:, 0] - x_cm, pts[:, 1] - y_cm).min())
            if d < best_d:
                best_d, best_i = d, i
        return best_i

    def dijkstra(src: int, dst: int) -> list[int]:
        pq = [(0.0, src)]
        dist = {src: 0.0}
        prev: dict[int, int] = {}
        while pq:
            cost, u = heapq.heappop(pq)
            if u == dst:
                break
            if cost > dist.get(u, 1e18):
                continue
            for v, w in adj[u]:
                nc = cost + w
                if nc < dist.get(v, 1e18):
                    dist[v] = nc
                    prev[v] = u
                    heapq.heappush(pq, (nc, v))
        if dst not in prev and dst != src:
            return []
        path = [dst]
        cur = dst
        while cur != src:
            cur = prev[cur]
            path.append(cur)
        path.reverse()
        return path

    # Grand Downtown Tour checkpoints (cm):
    stops = [
        (6395.0, -5980.0, "Mainland"),      # Start Yaletown Mainland
        (45310.0, 5736.0, "Pacific"),       # Pacific Blvd / BC Place / Science World
        (-45043.0, 15304.0, "Beach"),       # Beach Cres / Vancouver House / Granville Bridge
        (-12000.0, -104700.0, "Robson"),    # Robson St Luxury Retail
        (7500.0, -66400.0, "Granville"),    # Granville Entertainment District Neon
        (97385.0, -108814.0, "Water"),      # Gastown Steam Clock & Brick Road
        (6395.0, -5980.0, "Mainland"),      # Return to Yaletown Mainland
    ]
    lane_seq: list[int] = []
    for a, b in zip(stops, stops[1:]):
        la = nearest_lane(*a)
        lb = nearest_lane(*b)
        seg = dijkstra(la, lb)
        if not seg:
            print(f"WARN: no path {a[2]} -> {b[2]}")
            continue
        if lane_seq and seg[0] == lane_seq[-1]:
            seg = seg[1:]
        lane_seq.extend(seg)
        print(f"Leg {a[2]:10s} -> {b[2]:10s}: {len(seg):2d} lanes")

    # Resample smoothly every 450 cm (4.5 m) into exact loop_route format
    waypoints = []
    for li in lane_seq:
        pts, st, _ = edges[li]
        for p0, p1 in zip(pts, pts[1:]):
            seg_l = float(np.linalg.norm(p1 - p0))
            if seg_l < 10.0:
                continue
            n_sub = max(1, int(round(seg_l / 450.0)))
            for k in range(n_sub):
                p = p0 + (p1 - p0) * (k / n_sub)
                if waypoints and float(np.linalg.norm(p - np.array(waypoints[-1]["pos"]))) < 200.0:
                    continue
                waypoints.append({"pos": [round(float(p[0]), 1), round(float(p[1]), 1), round(float(p[2]), 1)], "street": st})

    total_m = sum(
        float(np.linalg.norm(np.array(waypoints[i]["pos"]) - np.array(waypoints[i - 1]["pos"]))) / 100.0
        for i in range(1, len(waypoints))
    )
    out = HERE / "tour20.json"
    out.write_text(json.dumps({"tour_route": waypoints, "stats": {"lanes": len(lane_seq), "waypoints": len(waypoints), "length_m": round(total_m, 1)}}), encoding="utf8")
    print(f"Wrote {out}: {len(lane_seq)} lanes, {len(waypoints)} waypoints, {total_m:.1f} m total tour")


if __name__ == "__main__":
    main()
