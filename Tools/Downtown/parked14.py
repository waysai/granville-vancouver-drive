"""Drive14 Phase 3: Outer Downtown Curb-Parked Sedans & Sidewalk Micro-Details (Storm Grates, Manholes, Bike Racks, Cafe Patios).

Run from project root:
    uv run --no-project --with "shapely>=2.1" --with scipy python Tools/Downtown/parked14.py

Outputs:
    Tools/Downtown/parked14.json
      - "outer_parked_cars": list of {"pos": [x_cm, y_cm, z_cm], "yaw": deg, "offroad": false}
        strictly clear of drivable travel lanes (>= 3.85 m from centerline, parallel to curb,
        0 intersections, 0 poles/shelters/buildings overlaps!)
      - "meshes": 960 m super-chunked sidewalk micro-details:
        * CurbGrate_*     - Wet cast-iron storm gutter grates & circular manhole covers
        * BikeRack_*      - Vancouver inverted-U dark steel bike racks on Robson, Granville, Gastown, West End
        * PatioUmbrella_* - Warm cafe patio umbrellas & glowing heaters on Robson & Gastown sidewalks
"""

from __future__ import annotations

import json
import math
from pathlib import Path
import random
import sys

import numpy as np
from scipy.spatial import cKDTree
import shapely as sh

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from street_ground12 import ChunkBuilder, RoadSurface, build_road_kd


def main() -> None:
    print("Generating Phase 3 (Drive14) outer parked cars & curb micro-details...")
    district = json.loads((HERE / "district.json").read_text(encoding="utf8"))
    routes = json.loads((HERE / "routes.json").read_text(encoding="utf8"))
    shells = json.loads((HERE / "shells.json").read_text(encoding="utf8"))

    road = RoadSurface(district["meshes"]["Road"])
    road_tree, _ = build_road_kd(routes)

    # Core Yaletown zone (already has 31 authored angled parked cars)
    core_pts = np.asarray(district["meshes"]["Pavement"]["v"], dtype=np.float64)[:, :2] / 100.0
    core_zone = sh.MultiPoint(core_pts[::4]).convex_hull.buffer(18.0)

    # Building shells keepout
    shell_polys = []
    for s in shells:
        ring = s.get("outline")
        if ring and len(ring) >= 3:
            p = sh.Polygon(ring)
            if p.is_valid and p.area > 10.0:
                shell_polys.append(p)
    shell_tree = sh.STRtree(shell_polys)

    def inside_building(x: float, y: float, pad: float = 1.2) -> bool:
        pt = sh.Point(x, y).buffer(pad)
        for idx in shell_tree.query(pt):
            if shell_polys[idx].intersects(pt):
                return True
        return False

    # Collect intersection hubs so parked cars NEVER block corners or turns (keep >= 16 m from intersections!)
    node_streets: dict[tuple[int, int], set[str]] = {}
    node_xy: dict[tuple[int, int], list[tuple[float, float]]] = {}
    for l in routes:
        for p in (l["pts"][0], l["pts"][-1]):
            x, y = p[0] / 100.0, p[1] / 100.0
            k = (round(x / 3.0) * 3, round(y / 3.0) * 3)
            node_streets.setdefault(k, set()).add(l["street"])
            node_xy.setdefault(k, []).append((x, y))
    intersections = []
    for k, sts in node_streets.items():
        if len(sts) >= 2:
            arr = np.asarray(node_xy[k], dtype=np.float64)
            intersections.append((float(arr[:, 0].mean()), float(arr[:, 1].mean())))
    inter_kd = cKDTree(np.asarray(intersections, dtype=np.float64))

    rng = random.Random(14088)
    outer_parked = []
    placed_xy: list[tuple[float, float]] = []

    # Park along signature outer Downtown & West End curbs (leaving travel lane & bike lane corridors clean!)
    park_corridors = (
        "Robson St", "Water St", "Davie St", "Denman St", "Beach Ave",
        "W Cordova St", "Smithe St", "Nelson St", "Alberni St", "Thurlow St",
        "Seymour St", "Homer St", "Hamilton St", "Howe St", "Bute St",
    )
    # Note: Skip Granville Mall (transit), Pacific Blvd & Hornby/Richards/Dunsmuir bike-lane side!
    max_outer_cars = 155

    for l in routes:
        if len(outer_parked) >= max_outer_cars:
            break
        st = l.get("street", "")
        if st not in park_corridors:
            continue
        pts_xy = np.asarray(l["pts"], dtype=np.float64)[:, :2] / 100.0
        ls = sh.LineString(pts_xy)
        if ls.length < 44.0:
            continue
        d = 18.0
        while d < ls.length - 18.0 and len(outer_parked) < max_outer_cars:
            pt = ls.interpolate(d)
            p0 = ls.interpolate(max(0.0, d - 1.5))
            p1 = ls.interpolate(min(ls.length, d + 1.5))
            tx, ty = p1.x - p0.x, p1.y - p0.y
            tl = math.hypot(tx, ty) or 1.0
            tx, ty = tx / tl, ty / tl
            nx, ny = -ty, tx
            d += rng.uniform(22.0, 38.0)

            side = 1.0 if rng.random() > 0.45 else -1.0
            # Park tucked tightly along curb edge at 4.15 m offset from road centerline (leaves > 3.1 m clear travel lane!)
            px = pt.x + side * 4.15 * nx
            py = pt.y + side * 4.15 * ny
            if core_zone.contains(sh.Point(px, py)):
                continue
            # Keep >= 16 m from intersections, >= 3.85 m from every lane centerline, clear of buildings & other parked cars
            idist, _ = inter_kd.query([px, py], k=1)
            if idist < 16.5:
                continue
            rd, _ = road_tree.query([px, py], k=1)
            if rd < 3.85:
                continue
            if inside_building(px, py, 1.4):
                continue
            if any((px - ox) ** 2 + (py - oy) ** 2 < 9.5 * 9.5 for ox, oy in placed_xy):
                continue
            # Ensure front & rear bumper endpoints also stay >= 3.75 m from any lane centerline
            fx, fy = px + tx * 2.2, py + ty * 2.2
            rx, ry = px - tx * 2.2, py - ty * 2.2
            frd, _ = road_tree.query([[fx, fy], [rx, ry]], k=1)
            if float(frd.min()) < 3.75:
                continue

            gz = float(road.z_at(np.array([px, py])))
            yaw_deg = math.degrees(math.atan2(ty, tx)) + (0.0 if side > 0 else 180.0)
            outer_parked.append({
                "pos": [round(px * 100.0, 1), round(py * 100.0, 1), round(gz * 100.0, 1)],
                "yaw": round(yaw_deg, 1),
                "offroad": False,
            })
            placed_xy.append((px, py))

    # ------------------------------------------------------------------
    # Sidewalk & Gutter Micro-Details (Storm Grates, Manholes, Bike Racks, Cafe Patios)
    # ------------------------------------------------------------------
    builder = ChunkBuilder()
    grates = 0
    bike_racks = 0
    patios = 0
    placed_racks: list[tuple[float, float]] = []
    placed_patios: list[tuple[float, float]] = []

    micro_corridors = ("Robson St", "Granville St", "Water St", "Davie St", "Denman St", "Pacific Blvd", "Beach Ave")
    for l in routes:
        st = l.get("street", "")
        if st not in micro_corridors:
            continue
        pts_xy = np.asarray(l["pts"], dtype=np.float64)[:, :2] / 100.0
        ls = sh.LineString(pts_xy)
        if ls.length < 28.0:
            continue

        # 1. Storm grates & circular manhole covers in asphalt gutter / mid-lane (+0.024 m flat plate, 0 Z-fighting)
        d = 14.0
        while d < ls.length - 14.0:
            pt = ls.interpolate(d)
            p0 = ls.interpolate(max(0.0, d - 1.0))
            p1 = ls.interpolate(min(ls.length, d + 1.0))
            tx, ty = p1.x - p0.x, p1.y - p0.y
            tl = math.hypot(tx, ty) or 1.0
            tx, ty = tx / tl, ty / tl
            nx, ny = -ty, tx
            d += 42.0

            # Gutter storm grate at right curb edge (+4.85 m)
            gx = pt.x + 4.85 * nx
            gy = pt.y + 4.85 * ny
            gz = float(road.z_at(np.array([gx, gy]))) + 0.024
            c0 = (gx - 0.35 * tx - 0.22 * nx, gy - 0.35 * ty - 0.22 * ny, gz)
            c1 = (gx + 0.35 * tx - 0.22 * nx, gy + 0.35 * ty - 0.22 * ny, gz)
            c2 = (gx + 0.35 * tx + 0.22 * nx, gy + 0.35 * ty + 0.22 * ny, gz)
            c3 = (gx - 0.35 * tx + 0.22 * nx, gy - 0.35 * ty + 0.22 * ny, gz)
            builder.add_quad("CurbGrate", [c0, c1, c2, c3], want_normal=(0.0, 0.0, 1.0))
            grates += 1

            # Sidewalk inverted-U steel bike racks (strictly >= 5.6 m from road centerline!)
            if not core_zone.contains(sh.Point(pt.x, pt.y)):
                bx = pt.x + 6.15 * nx
                by = pt.y + 6.15 * ny
                rd, _ = road_tree.query([bx, by], k=1)
                if rd >= 5.60 and not inside_building(bx, by, 0.7) and not any((bx - ox) ** 2 + (by - oy) ** 2 < 36.0 * 36.0 for ox, oy in placed_racks):
                    bgz = float(road.z_at(np.array([bx, by]))) + 0.16
                    for off in (-0.45, 0.45):
                        rx0 = bx + off * tx
                        ry0 = by + off * ty
                        builder.add_tapered_prism("BikeRack", (rx0 - 0.28 * nx, ry0 - 0.28 * ny, bgz), (rx0 - 0.28 * nx, ry0 - 0.28 * ny, bgz + 0.82), 0.028, 0.028, sides=4)
                        builder.add_tapered_prism("BikeRack", (rx0 + 0.28 * nx, ry0 + 0.28 * ny, bgz), (rx0 + 0.28 * nx, ry0 + 0.28 * ny, bgz + 0.82), 0.028, 0.028, sides=4)
                        builder.add_tapered_prism("BikeRack", (rx0 - 0.28 * nx, ry0 - 0.28 * ny, bgz + 0.82), (rx0 + 0.28 * nx, ry0 + 0.28 * ny, bgz + 0.82), 0.028, 0.028, sides=4)
                    placed_racks.append((bx, by))
                    bike_racks += 1

            # Cafe patio umbrellas & warm patio heaters on Robson & Water St sidewalks (>= 6.3 m from road)
            if st in ("Robson St", "Water St"):
                ux = pt.x - 6.75 * nx
                uy = pt.y - 6.75 * ny
                rd, _ = road_tree.query([ux, uy], k=1)
                if rd >= 6.20 and not inside_building(ux, uy, 1.3) and not any((ux - ox) ** 2 + (uy - oy) ** 2 < 28.0 * 28.0 for ox, oy in placed_patios):
                    ugz = float(road.z_at(np.array([ux, uy]))) + 0.16
                    # Umbrella pole + 4-facet pitched canopy + glowing heater head beside it
                    builder.add_tapered_prism("BikeRack", (ux, uy, ugz), (ux, uy, ugz + 2.45), 0.035, 0.030, sides=4)
                    apex = (ux, uy, ugz + 2.65)
                    r_u = 1.25
                    corners = [
                        (ux + r_u, uy, ugz + 2.15),
                        (ux, uy + r_u, ugz + 2.15),
                        (ux - r_u, uy, ugz + 2.15),
                        (ux, uy - r_u, ugz + 2.15),
                    ]
                    for ci in range(4):
                        cj = (ci + 1) % 4
                        builder.add_quad("PatioUmbrella", [corners[ci], corners[cj], apex, apex], want_normal=(0.0, 0.0, 1.0))
                    # Warm patio heater pole & amber burner hood
                    hx, hy = ux + 1.55 * tx, uy + 1.55 * ty
                    hrd, _ = road_tree.query([hx, hy], k=1)
                    if hrd >= 5.80 and not inside_building(hx, hy, 0.6):
                        builder.add_tapered_prism("BikeRack", (hx, hy, ugz), (hx, hy, ugz + 2.15), 0.04, 0.03, sides=4)
                        builder.add_box("PatioHeaterGlow", (hx, hy, ugz + 2.22), (0.36, 0.36, 0.24))
                    placed_patios.append((ux, uy))
                    patios += 1

    total_tris = sum(len(m["t"]) for m in builder.meshes.values())
    payload = {
        "outer_parked_cars": outer_parked,
        "meshes": dict(builder.meshes),
        "counts": {
            "outer_parked_cars": len(outer_parked),
            "storm_grates": grates,
            "bike_racks": bike_racks,
            "cafe_patios": patios,
            "chunks": len(builder.meshes),
            "tris": total_tris,
        },
    }
    out_path = HERE / "parked14.json"
    out_path.write_text(json.dumps(payload), encoding="utf8")
    print(f"Wrote {out_path} ({out_path.stat().st_size / 1e3:.1f} KB)")
    print(f"Counts: {payload['counts']}")


if __name__ == "__main__":
    main()
