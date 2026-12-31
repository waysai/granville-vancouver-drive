"""Drive17 Phase 2: Iconic Vancouver Skyline Crowns, Surveyed Hero Spires, Waterfront Marinas & Canada Place Neighbor Podiums.

Run from project root:
    uv run --no-project --with "shapely>=2.1" --with scipy python Tools/Downtown/skyline_crowns17.py

Outputs:
    Tools/Downtown/skyline_crowns17.json

All meshes use 960 m super-chunks or lightweight landmark actors, NoCollision, cast_shadow=False,
cm vertices, UE 5.9 left-handed outward winding (p2-p0)x(p1-p0), explicit UV0, < 35,000 tris total,
0 car-height road encroachments.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
import random
import sys

import numpy as np
import shapely as sh

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import landmarks11 as lm
from skyline15 import SimpleMesh
from street_ground12 import ChunkBuilder, build_road_kd

WATER_Z_M = -8.2


def add_yacht(m_hull: SimpleMesh, m_glow: SimpleMesh, m_mast: SimpleMesh, cx: float, cy: float, yaw_deg: float, length: float):
    """Emit a sleek moored yacht silhouette on water (z = -8.2 m) with warm cabin glow & vertical mast."""
    yaw = math.radians(yaw_deg)
    ca, sa = math.cos(yaw), math.sin(yaw)

    def wp(lx, ly, dz):
        return (cx + lx * ca - ly * sa, cy + lx * sa + ly * ca, WATER_Z_M + dz)

    beam = length * 0.28
    # White hull + cabin superstructure
    m_hull.add_box(wp(0.0, 0.0, 0.85), (length, beam, 1.7), yaw_rad=yaw)
    m_hull.add_box(wp(-length * 0.08, 0.0, 2.2), (length * 0.52, beam * 0.72, 1.4), yaw_rad=yaw)
    # Warm cabin porthole / bridge glow
    m_glow.add_box(wp(-length * 0.05, 0.0, 2.25), (length * 0.36, beam * 0.78, 0.55), yaw_rad=yaw)
    # Slender sailboat/cruiser mast + navigation top light
    mast_h = length * 0.85
    m_mast.add_box(wp(length * 0.06, 0.0, 2.5 + mast_h * 0.5), (0.14, 0.14, mast_h), yaw_rad=yaw)
    m_glow.add_box(wp(length * 0.06, 0.0, 2.6 + mast_h), (0.30, 0.30, 0.30), yaw_rad=yaw)


def main() -> None:
    print("Building Phase 2 (Drive17): Skyline Crowns, Surveyed Hero Spires & Waterfront Marinas...")
    shells = json.loads((HERE / "shells.json").read_text(encoding="utf8"))
    routes = json.loads((HERE / "routes.json").read_text(encoding="utf8"))
    road_tree, _ = build_road_kd(routes)
    cs = lm.CoordSystem()

    # Exclude landmark footprints already modeled in Drive11/Drive15
    skip_ids = {"24734370", "24734371", "24745972", "24832062", "24840823"}

    builder = ChunkBuilder()
    rng = random.Random(17077)

    # 1. Rooftop Crowns, Mechanical Penthouses, Spires & Aviation Beacons across Tallest ~130 Downtown Towers
    tall_shells = []
    for s in shells:
        if str(s.get("id")) in skip_ids:
            continue
        z_top = float(s.get("roof", 0.0))
        if z_top < 52.0:
            continue
        ring = s.get("outline")
        if not ring or len(ring) < 3:
            continue
        poly = sh.Polygon(ring)
        if not poly.is_valid or poly.area < 180.0 or poly.area > 9000.0:
            continue
        tall_shells.append((z_top, s, poly))

    tall_shells.sort(key=lambda item: item[0], reverse=True)
    tall_shells = tall_shells[:135]

    crown_count = 0
    beacon_count = 0
    spire_count = 0

    for idx, (z_top, s, poly) in enumerate(tall_shells):
        mrr = poly.minimum_rotated_rectangle
        coords = list(mrr.exterior.coords)[:4]
        e0 = np.array(coords[1]) - np.array(coords[0])
        e1 = np.array(coords[2]) - np.array(coords[1])
        w0 = float(np.linalg.norm(e0))
        w1 = float(np.linalg.norm(e1))
        if w0 < 10.0 or w1 < 10.0:
            continue
        yaw = math.atan2(e0[1], e0[0])
        cx, cy = float(poly.centroid.x), float(poly.centroid.y)
        # Skip Harbour Centre exact spot so we don't collide with its UFO deck
        if math.hypot(cx - 739.35, cy + 1119.37) < 42.0:
            continue
        h = max(48.0, z_top)

        style = idx % 4
        # Mechanical setback penthouse on every tall tower
        pw, pd, ph = w0 * 0.62, w1 * 0.62, min(9.5, max(4.2, h * 0.075))
        builder.add_box("CrownStone", (cx, cy, z_top + ph * 0.5), (pw, pd, ph), yaw_rad=yaw)

        if style in (0, 2):
            # Illuminated architectural glass crown collar around roof perimeter!
            gh = min(4.8, max(2.6, ph * 0.55))
            builder.add_box("CrownGlass", (cx, cy, z_top + gh * 0.5), (w0 * 0.96, w1 * 0.96, gh), yaw_rad=yaw)
            builder.add_box("CrownGlow", (cx, cy, z_top + gh + 0.35), (w0 * 0.94, w1 * 0.94, 0.72), yaw_rad=yaw)
        elif style == 1:
            # Stepped twin-tier modernist crown
            builder.add_box("CrownGlass", (cx, cy, z_top + ph + 1.8), (pw * 0.72, pd * 0.72, 3.6), yaw_rad=yaw)
            builder.add_box("CrownGlow", (cx, cy, z_top + ph + 3.8), (pw * 0.68, pd * 0.68, 0.65), yaw_rad=yaw)
        else:
            # Dark architectural steel parapet cap + corner accent lights
            builder.add_box("CrownMetal", (cx, cy, z_top + 1.4), (w0 * 0.98, w1 * 0.98, 2.8), yaw_rad=yaw)
            builder.add_box("CrownGlow", (cx, cy, z_top + ph + 0.5), (pw * 0.85, pd * 0.85, 0.60), yaw_rad=yaw)

        crown_count += 1

        # Slender architectural spire on skyscrapers >= 86 m
        top_z = z_top + ph + 4.0
        if h >= 86.0 and idx % 2 == 0:
            sh_h = rng.uniform(11.0, 22.0)
            builder.add_tapered_prism("CrownMetal", (cx, cy, z_top + ph), (cx, cy, z_top + ph + sh_h), 0.75, 0.16, sides=4, cap_top=True)
            top_z = z_top + ph + sh_h + 0.6
            spire_count += 1

        # Red aviation warning beacon on towers >= 68 m
        if h >= 68.0:
            builder.add_box("AviationRed", (cx, cy, top_z), (1.35, 1.35, 1.35), yaw_rad=yaw)
            beacon_count += 1

    # 2. 5 Surveyed Hero Vancouver Architectural Crowns (Single landmark meshes!)
    hero_meshes = {
        "HeroCrown_Stone":    SimpleMesh(),
        "HeroCrown_Glass":    SimpleMesh(),
        "HeroCrown_Gold":     SimpleMesh(),
        "HeroCrown_Dark":     SimpleMesh(),
        "HeroCrown_Emerald":  SimpleMesh(),
        "HeroCrown_Red":      SimpleMesh(),
        "Marina_Pier":        SimpleMesh(),
        "Marina_YachtHull":   SimpleMesh(),
        "Marina_YachtMast":   SimpleMesh(),
        "Marina_YachtGlow":   SimpleMesh(),
    }

    # 2a. Marine Building (49.2874 N, -123.1170 W): 1930 Art Deco stepped terracotta & gold spire
    mbx, mby = cs.latlon_to_xy(49.2874, -123.1170)
    mb_yaw = math.radians(-38.0)
    hero_meshes["HeroCrown_Stone"].add_box((mbx, mby, 78.0), (26.0, 22.0, 14.0), yaw_rad=mb_yaw)
    hero_meshes["HeroCrown_Stone"].add_box((mbx, mby, 89.0), (19.0, 16.0, 10.0), yaw_rad=mb_yaw)
    hero_meshes["HeroCrown_Gold"].add_box((mbx, mby, 96.5), (14.5, 12.5, 5.5), yaw_rad=mb_yaw)
    hero_meshes["HeroCrown_Gold"].add_box((mbx, mby, 103.5), (7.5, 6.5, 9.0), yaw_rad=mb_yaw)
    hero_meshes["HeroCrown_Red"].add_box((mbx, mby, 110.0), (1.4, 1.4, 1.4))

    # 2b. Living Shangri-La (49.2859 N, -123.1235 W): Vancouver's tallest crystalline stepped crown (top 201 m)
    slx, sly = cs.latlon_to_xy(49.2859, -123.1235)
    sl_yaw = math.radians(-38.0)
    hero_meshes["HeroCrown_Glass"].add_box((slx, sly, 162.0), (32.0, 26.0, 44.0), yaw_rad=sl_yaw)
    hero_meshes["HeroCrown_Glass"].add_box((slx, sly, 189.0), (24.0, 19.0, 14.0), yaw_rad=sl_yaw)
    hero_meshes["HeroCrown_Gold"].add_box((slx, sly, 196.5), (25.0, 2.2, 11.0), yaw_rad=sl_yaw)  # Iconic illuminated roof fin
    hero_meshes["HeroCrown_Red"].add_box((slx, sly, 203.0), (1.6, 1.6, 1.6))

    # 2c. Paradox / Twisting Tower (49.2869 N, -123.1238 W): Rotated glass tiers rising to 188 m
    px, py = cs.latlon_to_xy(49.2869, -123.1238)
    for tier in range(6):
        zt = 118.0 + tier * 11.5
        tyaw = math.radians(-38.0 + tier * 7.5)
        hero_meshes["HeroCrown_Glass"].add_box((px, py, zt), (24.0 - tier * 0.4, 21.0 - tier * 0.3, 10.5), yaw_rad=tyaw)
        hero_meshes["HeroCrown_Gold"].add_box((px, py, zt + 5.3), (24.4 - tier * 0.4, 21.4 - tier * 0.3, 0.55), yaw_rad=tyaw)
    hero_meshes["HeroCrown_Red"].add_box((px, py, 189.5), (1.5, 1.5, 1.5))

    # 2d. One Wall Centre (49.2804 N, -123.1264 W): Signature curved elliptical dark-blue glass tower (top 158 m)
    owx, owy = cs.latlon_to_xy(49.2804, -123.1264)
    n_ow = 18
    ow_yaw = math.radians(-38.0)
    ca, sa = math.cos(ow_yaw), math.sin(ow_yaw)

    def ow_ring(rx, ry, z):
        pts = []
        for i in range(n_ow):
            a = 2.0 * math.pi * i / n_ow
            lx, ly = rx * math.cos(a), ry * math.sin(a)
            pts.append((owx + lx * ca - ly * sa, owy + lx * sa + ly * ca, z))
        return pts

    hero_meshes["HeroCrown_Glass"].add_ring_strip(ow_ring(16.0, 10.5, 105.0), ow_ring(15.5, 10.0, 150.0), (owx, owy))
    hero_meshes["HeroCrown_Gold"].add_ring_strip(ow_ring(15.8, 10.3, 150.0), ow_ring(13.0, 8.5, 156.5), (owx, owy))
    hero_meshes["HeroCrown_Red"].add_box((owx, owy, 159.0), (1.4, 1.4, 1.4))

    # 2e. TD Tower (49.2832 N, -123.1187 W): Matte black-steel monolith with glowing emerald parapet trim
    tdx, tdy = cs.latlon_to_xy(49.2832, -123.1187)
    td_yaw = math.radians(-38.0)
    hero_meshes["HeroCrown_Dark"].add_box((tdx, tdy, 126.0), (34.0, 34.0, 18.0), yaw_rad=td_yaw)
    hero_meshes["HeroCrown_Emerald"].add_box((tdx, tdy, 134.8), (34.8, 34.8, 1.8), yaw_rad=td_yaw)

    # 3. Illuminated Waterfront Convention & Hotel Curtain Walls Flanking Canada Place!
    # Brightens the dark waterfront shells immediately west & south of Canada Place (804.8, -1586.5)
    cp_yaw = math.radians(-112.0)
    for wcx, wcy, wl, ww, wh in [
        (560.0, -1620.0, 135.0, 48.0, 26.0),  # Vancouver Convention Centre West glass waterfront hall
        (405.0, -1710.0, 110.0, 42.0, 22.0),  # Coal Harbour waterfront pavilion
        (745.0, -1440.0, 72.0, 44.0, 36.0),   # Pan Pacific / Waterfront Hotel illuminated podium
    ]:
        rd, _ = road_tree.query([wcx, wcy], k=1)
        if rd >= 14.0:
            hero_meshes["HeroCrown_Glass"].add_box((wcx, wcy, wh * 0.5 - 4.0), (wl, ww, wh), yaw_rad=cp_yaw)
            hero_meshes["HeroCrown_Gold"].add_box((wcx, wcy, wh - 3.6), (wl * 0.96, ww * 0.96, 1.1), yaw_rad=cp_yaw)

    # 4. Coal Harbour & False Creek Floating Marinas & 36 Moored Yachts (strictly on water >= 24 m from roads!)
    marina_piers = 0
    yacht_count = 0
    marina_zones = [
        # (start_x, start_y, dir_x, dir_y, n_piers, pier_len, yaw_deg)
        (-460.0, -1890.0, 0.92, 0.39, 7, 78.0, -112.0),  # Coal Harbour Marina west of Canada Place
        (-210.0,   145.0, 0.96, -0.28, 6, 62.0,  72.0),  # False Creek Quayside Marina south of Yaletown
    ]
    for sx, sy, dx, dy, n_piers, plen, pyaw in marina_zones:
        nx_p, ny_p = -dy, dx  # Perpendicular pointing out into open water
        if sy < -1000.0 and ny_p > 0:
            nx_p, ny_p = -nx_p, -ny_p
        if sy > -100.0 and ny_p < 0:
            nx_p, ny_p = -nx_p, -ny_p
        for pi in range(n_piers):
            px0 = sx + pi * 54.0 * dx
            py0 = sy + pi * 54.0 * dy
            pxm = px0 + plen * 0.5 * nx_p
            pym = py0 + plen * 0.5 * ny_p
            rd, _ = road_tree.query([[px0, py0], [pxm, pym]], k=1)
            if float(rd.min()) < 24.0:
                continue
            # Floating concrete/timber marina dock walkway + warm dock bollards
            hero_meshes["Marina_Pier"].add_box((pxm, pym, WATER_Z_M + 0.55), (plen, 3.6, 0.85), yaw_rad=math.atan2(ny_p, nx_p))
            hero_meshes["Marina_YachtGlow"].add_box((px0 + plen * 0.95 * nx_p, py0 + plen * 0.95 * ny_p, WATER_Z_M + 2.2), (0.6, 0.6, 0.6))
            marina_piers += 1
            # 3 moored yachts nestled cleanly along each finger pier
            for yi in range(3):
                frac = 0.22 + yi * 0.28
                side = 1.0 if (yi % 2 == 0) else -1.0
                yx = px0 + plen * frac * nx_p + side * 8.5 * dx
                yy = py0 + plen * frac * ny_p + side * 8.5 * dy
                yrd, _ = road_tree.query([yx, yy], k=1)
                if yrd < 24.0:
                    continue
                add_yacht(
                    hero_meshes["Marina_YachtHull"],
                    hero_meshes["Marina_YachtGlow"],
                    hero_meshes["Marina_YachtMast"],
                    yx, yy, pyaw + (90.0 if side > 0 else -90.0), rng.uniform(11.5, 19.5),
                )
                yacht_count += 1

    # Merge chunked crown meshes + hero landmark meshes cleanly
    all_meshes = dict(builder.meshes)
    for hk, hm in hero_meshes.items():
        if hm.t:
            all_meshes[hk] = hm.to_dict()

    total_verts = sum(len(d["v"]) for d in all_meshes.values())
    total_tris = sum(len(d["t"]) for d in all_meshes.values())

    # Audit zero car-height road encroachments (all crowns sit >= 48 m above ground; marinas >= 24 m from roads!)
    encroachments = 0
    for k, d in all_meshes.items():
        if not d["v"]:
            continue
        vs = np.asarray(d["v"], dtype=np.float64) / 100.0
        low_mask = vs[:, 2] < 15.0
        if not low_mask.any():
            continue
        rd_all, _ = road_tree.query(vs[low_mask, :2], k=1)
        encroachments += int((rd_all < 5.0).sum())

    payload = {
        "meshes": all_meshes,
        "counts": {
            "tower_crowns": crown_count,
            "spires": spire_count,
            "aviation_beacons": beacon_count,
            "hero_crowns": 5,
            "marina_piers": marina_piers,
            "moored_yachts": yacht_count,
        },
        "stats": {
            "actors": len(all_meshes),
            "verts": total_verts,
            "tris": total_tris,
            "car_height_encroachments": encroachments,
        },
    }
    out_path = HERE / "skyline_crowns17.json"
    out_path.write_text(json.dumps(payload), encoding="utf8")
    print(f"Wrote {out_path} ({out_path.stat().st_size / 1e3:.1f} KB)")
    print(f"Stats: {payload['stats']}, Counts: {payload['counts']}")
    assert encroachments == 0, f"Found {encroachments} encroachments!"
    assert total_tris < 35_000, f"Tri budget exceeded: {total_tris}"


if __name__ == "__main__":
    main()
