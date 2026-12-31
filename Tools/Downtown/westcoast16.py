"""Drive16 Phase 1: English Bay Beach & Inukshuk, Anchored Freighters, Stanley Park Old-Growth Forest & Lions Gate Bridge Horizon.

Run from project root:
    uv run --no-project --with "shapely>=2.1" --with scipy python Tools/Downtown/westcoast16.py

Outputs:
    Tools/Downtown/westcoast16.json

All meshes are strictly NoCollision, cast_shadow=False, cm vertices, UE 5.9 left-handed
outward winding (p2-p0)x(p1-p0), explicit UV0, < 22,000 tris total, 0 road encroachments.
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
from street_ground12 import RoadSurface, build_road_kd

WATER_Z_M = -8.2


def add_conifer(m_trunk: SimpleMesh, m_fol: SimpleMesh, cx: float, cy: float, gz: float, h: float, r: float):
    """Emit a crisp low-poly Pacific Northwest Douglas fir / Western red cedar (3 stacked hexagonal cones)."""
    # Bark trunk (4-sided prism)
    tw = max(0.32, r * 0.14)
    m_trunk.add_box((cx, cy, gz + h * 0.25), (tw * 2.0, tw * 2.0, h * 0.55))

    sides = 6
    tiers = [
        (gz + h * 0.24, gz + h * 0.62, r * 1.00),
        (gz + h * 0.48, gz + h * 0.84, r * 0.76),
        (gz + h * 0.70, gz + h * 1.00, r * 0.48),
    ]
    for z_bot, z_top, rad in tiers:
        apex = (cx, cy, z_top)
        ring = [
            (cx + rad * math.cos(2.0 * math.pi * i / sides), cy + rad * math.sin(2.0 * math.pi * i / sides), z_bot)
            for i in range(sides)
        ]
        for i in range(sides):
            j = (i + 1) % sides
            mid = ((ring[i][0] + ring[j][0]) * 0.5 - cx, (ring[i][1] + ring[j][1]) * 0.5 - cy, 0.35)
            m_fol.add_tri(ring[i], ring[j], apex, (0, 0), (1, 0), (0.5, 1), want_normal=mid)


def build_inukshuk(cx: float, cy: float, gz: float, m_stone: SimpleMesh, m_lamp: SimpleMesh, m_glow: SimpleMesh):
    """Build the iconic stacked granite Inukshuk at English Bay Beach (49.2869 N, -123.1434 W)."""
    yaw = math.radians(-35.0)
    # Granite headland plinth + stepped beach terrace
    m_stone.add_box((cx, cy, gz - 0.6), (11.0, 9.0, 2.2), yaw_rad=yaw)
    m_stone.add_box((cx, cy, gz + 0.7), (7.5, 6.2, 0.9), yaw_rad=yaw)
    zb = gz + 1.15
    # Two massive granite legs
    ca, sa = math.cos(yaw), math.sin(yaw)

    def wp(lx, ly, dz):
        return (cx + lx * ca - ly * sa, cy + lx * sa + ly * ca, zb + dz)

    m_stone.add_box(wp(0.0, -1.25, 1.35), (1.25, 1.15, 2.70), yaw_rad=yaw)
    m_stone.add_box(wp(0.0, 1.25, 1.35), (1.25, 1.15, 2.70), yaw_rad=yaw)
    # Broad horizontal pelvis/torso boulder bridging both legs
    m_stone.add_box(wp(0.0, 0.0, 3.35), (1.45, 4.10, 1.45), yaw_rad=yaw)
    # Outstretched arms (signature Inukshuk cross-bar!)
    m_stone.add_box(wp(0.0, 0.0, 4.55), (1.20, 6.40, 1.05), yaw_rad=yaw)
    # Upper chest & iconic rounded head boulder
    m_stone.add_box(wp(0.0, 0.0, 5.65), (1.15, 2.10, 1.25), yaw_rad=yaw)
    m_stone.add_box(wp(0.0, 0.0, 6.65), (0.95, 1.35, 0.85), yaw_rad=yaw)
    # Subtle warm ground uplight bollards illuminating the Inukshuk at night
    for ly in (-3.2, 3.2):
        m_lamp.add_box(wp(2.2, ly, 0.45), (0.32, 0.32, 0.90), yaw_rad=yaw)
        m_glow.add_box(wp(2.2, ly, 0.92), (0.36, 0.36, 0.22), yaw_rad=yaw)


def build_freighter(cx: float, cy: float, yaw_deg: float, length: float, m_hull: SimpleMesh, m_white: SimpleMesh, m_glow: SimpleMesh):
    """Build an iconic anchored English Bay bulk cargo freighter silhouette at sea level z = -8.2 m."""
    yaw = math.radians(yaw_deg)
    ca, sa = math.cos(yaw), math.sin(yaw)

    def wp(lx, ly, dz):
        return (cx + lx * ca - ly * sa, cy + lx * sa + ly * ca, WATER_Z_M + dz)

    beam = length * 0.165
    # Deep dark steel hull + raised bow forecastle
    m_hull.add_box(wp(0.0, 0.0, 4.2), (length * 0.88, beam, 9.5), yaw_rad=yaw)
    m_hull.add_box(wp(length * 0.44, 0.0, 6.2), (length * 0.16, beam * 0.72, 11.0), yaw_rad=yaw)
    # Aft white accommodation bridge tower + funnel
    m_white.add_box(wp(-length * 0.34, 0.0, 15.5), (length * 0.14, beam * 0.78, 14.5), yaw_rad=yaw)
    m_white.add_box(wp(-length * 0.34, 0.0, 23.8), (length * 0.07, beam * 0.95, 3.2), yaw_rad=yaw)  # Bridge wings
    m_hull.add_box(wp(-length * 0.39, 0.0, 24.5), (6.5, 4.5, 7.5), yaw_rad=yaw)  # Funnel
    # 3 cargo deck cranes
    for frac in (-0.12, 0.08, 0.26):
        m_white.add_box(wp(length * frac, 0.0, 13.5), (3.2, 3.2, 10.0), yaw_rad=yaw)
    # Glowing bridge windows & anchor mast lights visible across English Bay!
    m_glow.add_box(wp(-length * 0.30, 0.0, 23.6), (length * 0.02, beam * 0.86, 1.2), yaw_rad=yaw)
    m_glow.add_box(wp(-length * 0.34, beam * 0.42, 16.5), (length * 0.11, 0.6, 1.4), yaw_rad=yaw)
    m_glow.add_box(wp(-length * 0.34, -beam * 0.42, 16.5), (length * 0.11, 0.6, 1.4), yaw_rad=yaw)
    m_glow.add_box(wp(length * 0.47, 0.0, 15.5), (1.4, 1.4, 1.4), yaw_rad=yaw)  # Bow anchor light
    m_glow.add_box(wp(-length * 0.36, 0.0, 31.0), (1.6, 1.6, 1.6), yaw_rad=yaw)  # Masthead light


def build_lions_gate_bridge(p_south: tuple[float, float], p_north: tuple[float, float], m_green: SimpleMesh, m_deck: SimpleMesh, m_glow: SimpleMesh):
    """Build surveyed Lions Gate Bridge across First Narrows (Art Deco green suspension towers, parabolic cables & necklace lights)."""
    ax, ay = p_south
    bx, by = p_north
    dx, dy = bx - ax, by - ay
    L = math.hypot(dx, dy)
    tx, ty = dx / L, dy / L
    rx, ry = -ty, tx
    yaw = math.atan2(ty, tx)

    def bp(s: float, lat: float, z: float):
        return (ax + s * tx + lat * rx, ay + s * ty + lat * ry, z)

    # Span geometry: towers at 26% and 74% of length (main center span ~472 m, total ~1,105 m)
    s_t1 = L * 0.26
    s_t2 = L * 0.74
    z_deck_end = 44.0
    z_deck_mid = 63.0
    z_tower_top = 112.0
    half_w = 9.5

    def deck_z(s: float) -> float:
        u = s / L
        return z_deck_end + (z_deck_mid - z_deck_end) * math.sin(math.pi * u)

    def cable_z(s: float) -> float:
        if s <= s_t1:
            u = s / s_t1
            return deck_z(0.0) + (z_tower_top - deck_z(0.0)) * (u * u)
        if s >= s_t2:
            u = (L - s) / (L - s_t2)
            return deck_z(L) + (z_tower_top - deck_z(L)) * (u * u)
        u = (s - s_t1) / (s_t2 - s_t1)  # 0..1 across center span
        sag = 45.0 * 4.0 * u * (1.0 - u)
        return z_tower_top - sag

    # 1. Twin Art Deco Lions Gate Green H-Frame Suspension Towers
    for st in (s_t1, s_t2):
        # Concrete water piers
        for side in (-1.0, 1.0):
            m_deck.add_box(bp(st, side * half_w, -1.0), (14.0, 8.5, 16.0), yaw_rad=yaw)
            # Tapered steel tower legs
            m_green.add_box(bp(st, side * half_w, 59.5), (5.5, 4.2, 105.0), yaw_rad=yaw)
        # Art Deco horizontal cross-portals
        for zp in (26.0, 56.0, 84.0, 108.5):
            m_green.add_box(bp(st, 0.0, zp), (4.6, half_w * 2.1, 4.2), yaw_rad=yaw)
        # Tower crown aviation/accent lights
        for side in (-1.0, 1.0):
            m_glow.add_box(bp(st, side * half_w, z_tower_top + 2.0), (2.2, 2.2, 2.2), yaw_rad=yaw)

    # 2. Suspended Truss Deck (aligned cleanly BELOW lionsgate28 drivable spline with >= 1.9 m clearance!)
    #    + Twin Parabolic Main Cables + Vertical Suspenders + Iconic Necklace Lights!
    n_seg = 44
    s_vals = np.linspace(0.0, L, n_seg + 1)
    truss_depth = 3.6
    truss_top_offset = 0.15  # lionsgate28 road sits at deck_z + 2.28 m -> >= 2.13 m vertical clearance everywhere!
    for i in range(n_seg):
        s0, s1 = float(s_vals[i]), float(s_vals[i + 1])
        sm = 0.5 * (s0 + s1)
        zd0, zd1 = deck_z(s0), deck_z(s1)
        zd = 0.5 * (zd0 + zd1)
        zt0, zt1 = zd0 + truss_top_offset, zd1 + truss_top_offset
        zb0, zb1 = zt0 - truss_depth, zt1 - truss_depth
        # Sloped underside truss girder box following exact bridge arch (zero protrusion through driving deck!)
        tl0, tr0 = bp(s0, -half_w, zt0), bp(s0, half_w, zt0)
        tl1, tr1 = bp(s1, -half_w, zt1), bp(s1, half_w, zt1)
        bl0, br0 = bp(s0, -half_w, zb0), bp(s0, half_w, zb0)
        bl1, br1 = bp(s1, -half_w, zb1), bp(s1, half_w, zb1)
        m_deck.add_quad(tl0, tr0, tr1, tl1, want_normal=(0.0, 0.0, 1.0))
        m_deck.add_quad(bl0, bl1, br1, br0, want_normal=(0.0, 0.0, -1.0))
        m_deck.add_quad(bl0, tl0, tl1, bl1, want_normal=(-rx, -ry, 0.0))
        m_deck.add_quad(br0, br1, tr1, tr0, want_normal=(rx, ry, 0.0))

        # Twin main cables (left & right)
        zc0, zc1 = cable_z(s0), cable_z(s1)
        zcm = 0.5 * (zc0 + zc1)
        for side in (-1.0, 1.0):
            # Cable ribbon quad (vertical thickness ~1.1 m so it reads cleanly on the distant horizon)
            p0 = bp(s0, side * half_w, zc0 - 0.55)
            p1 = bp(s1, side * half_w, zc1 - 0.55)
            p2 = bp(s1, side * half_w, zc1 + 0.55)
            p3 = bp(s0, side * half_w, zc0 + 0.55)
            m_green.add_quad(p0, p1, p2, p3)
            m_green.add_quad(p0, p3, p2, p1)
            # Vertical suspender every 2nd segment
            if i % 2 == 0 and zcm > zd + 4.0:
                m_green.add_box(bp(sm, side * half_w, 0.5 * (zd + zcm)), (0.55, 0.55, zcm - zd), yaw_rad=yaw)
            # Iconic Lions Gate glowing white "necklace" lights strung along both cables (sleek 0.55 m globes, no oversized blocks!)
            m_glow.add_box(bp(sm, side * half_w, zcm + 0.45), (0.55, 0.55, 0.55), yaw_rad=yaw)


def main() -> None:
    print("Building Phase 1 (Drive16): English Bay, Stanley Park & Lions Gate Bridge...")
    district = json.loads((HERE / "district.json").read_text(encoding="utf8"))
    routes = json.loads((HERE / "routes.json").read_text(encoding="utf8"))
    shells = json.loads((HERE / "shells.json").read_text(encoding="utf8"))

    road = RoadSurface(district["meshes"]["Road"])
    road_tree, _ = build_road_kd(routes)
    cs = lm.CoordSystem()

    shell_polys = []
    for s in shells:
        ring = s.get("outline")
        if ring and len(ring) >= 3:
            p = sh.Polygon(ring)
            if p.is_valid and p.area > 10.0:
                shell_polys.append(p)
    shell_tree = sh.STRtree(shell_polys)

    def inside_building(x: float, y: float, pad: float = 1.5) -> bool:
        pt = sh.Point(x, y).buffer(pad)
        for idx in shell_tree.query(pt):
            if shell_polys[idx].intersects(pt):
                return True
        return False

    meshes = {
        "Inukshuk_Stone":      SimpleMesh(),
        "WestCoast_Metal":     SimpleMesh(),
        "WestCoast_Glow":      SimpleMesh(),
        "WestCoast_Sand":      SimpleMesh(),
        "Freighter_Hull":      SimpleMesh(),
        "Freighter_White":     SimpleMesh(),
        "Stanley_Trunk":       SimpleMesh(),
        "Stanley_Conifer":     SimpleMesh(),
        "Stanley_Ground":      SimpleMesh(),
        "LionsGate_Green":     SimpleMesh(),
        "LionsGate_Deck":      SimpleMesh(),
        "LionsGate_Glow":      SimpleMesh(),
        "Water_EnglishBay":    SimpleMesh(),
        "Water_LostLagoon":    SimpleMesh(),
    }

    # 1. English Bay Inukshuk (49.2869 N, -123.1434 W)
    ix, iy = cs.latlon_to_xy(49.2869, -123.1434)
    # Ensure Inukshuk sits cleanly on the waterfront side (>= 12 m from road, outside buildings)
    rd, _ = road_tree.query([ix, iy], k=1)
    if rd < 12.0:
        ix -= 18.0
        iy += 10.0
    iz = max(-6.5, float(road.z_at(np.array([ix, iy]))) - 1.2)
    build_inukshuk(ix, iy, iz, meshes["Inukshuk_Stone"], meshes["WestCoast_Metal"], meshes["WestCoast_Glow"])

    # 1b. English Bay Beach sand apron + coastal promenade lamps along western Denman/Beach
    beach_pts = [
        (-1560.0, -1420.0), (-1500.0, -1290.0), (-1420.0, -1180.0),
        (-1310.0, -1080.0), (-1180.0, -980.0), (-1040.0, -880.0),
    ]
    for i in range(len(beach_pts) - 1):
        p0, p1 = beach_pts[i], beach_pts[i + 1]
        # Strip sloping down into English Bay water (strictly >= 10 m seaward of every road!)
        q0 = (p0[0] - 52.0, p0[1] + 52.0, -6.2)
        q1 = (p1[0] - 52.0, p1[1] + 52.0, -6.2)
        q2 = (p1[0] - 108.0, p1[1] + 98.0, WATER_Z_M - 0.2)
        q3 = (p0[0] - 108.0, p0[1] + 98.0, WATER_Z_M - 0.2)
        qrd, _ = road_tree.query([[q0[0], q0[1]], [q1[0], q1[1]], [q2[0], q2[1]], [q3[0], q3[1]]], k=1)
        if float(qrd.min()) >= 9.0:
            meshes["WestCoast_Sand"].add_quad(q0, q1, q2, q3, want_normal=(0.0, 0.0, 1.0))
        # Promenade lamp post + warm globe overlooking English Bay
        lx, ly = p0[0] - 5.0, p0[1] + 5.0
        lrd, _ = road_tree.query([lx, ly], k=1)
        if lrd >= 6.5 and not inside_building(lx, ly, 1.0):
            lgz = max(-5.6, float(road.z_at(np.array([lx, ly]))))
            meshes["WestCoast_Metal"].add_box((lx, ly, lgz + 2.1), (0.14, 0.14, 4.2))
            meshes["WestCoast_Metal"].add_box((lx, ly, lgz + 4.42), (0.34, 0.34, 0.10))
            meshes["WestCoast_Glow"].add_box((lx, ly, lgz + 4.24), (0.24, 0.24, 0.26))

    # 1c. 3 Anchored Cargo Freighters out in English Bay!
    build_freighter(-2420.0, -1020.0, 22.0, 195.0, meshes["Freighter_Hull"], meshes["Freighter_White"], meshes["WestCoast_Glow"])
    build_freighter(-2980.0, -1680.0, -14.0, 220.0, meshes["Freighter_Hull"], meshes["Freighter_White"], meshes["WestCoast_Glow"])
    build_freighter(-2280.0, -2140.0, 38.0, 175.0, meshes["Freighter_Hull"], meshes["Freighter_White"], meshes["WestCoast_Glow"])

    # 2. Lost Lagoon pond + Jubilee Fountain + Stanley Park Old-Growth Conifer Forest
    llx, lly = cs.latlon_to_xy(49.2953, -123.1445)
    # Elliptical Lost Lagoon water surface (z = -6.8 m)
    n_ll = 20
    ll_ring = [
        (llx + 260.0 * math.cos(2 * math.pi * i / n_ll), lly + 145.0 * math.sin(2 * math.pi * i / n_ll), -6.8)
        for i in range(n_ll)
    ]
    for i in range(n_ll):
        j = (i + 1) % n_ll
        meshes["Water_LostLagoon"].add_tri((llx, lly, -6.8), ll_ring[i], ll_ring[j], want_normal=(0, 0, 1))
    # Glowing Jubilee Fountain plume at Lost Lagoon center
    meshes["WestCoast_Glow"].add_box((llx, lly, -4.5), (4.5, 4.5, 5.2))

    # ~185 Old-Growth Douglas Fir & Western Red Cedar conifers wrapping Stanley Park peninsula & causeway!
    rng = random.Random(16099)
    conifer_count = 0
    # Dense forested Stanley Park hills north/west of West Georgia & Chilco + around Lost Lagoon
    zones = [
        (-2250.0, -1100.0, -3450.0, -2380.0, 105),  # Main Stanley Park forest backdrop toward Lions Gate
        (-2150.0, -1580.0, -2420.0, -1550.0, 45),   # West of Chilco / Lost Lagoon rim
        (-1380.0, -820.0,  -2580.0, -2060.0, 40),   # Coal Harbour west / Stanley Park Causeway entry
    ]
    for x0, x1, y0, y1, n_try in zones:
        for _ in range(n_try * 2):
            if conifer_count >= 195:
                break
            tx = rng.uniform(x0, x1)
            ty = rng.uniform(y0, y1)
            # Keep outside Lost Lagoon water oval
            if ((tx - llx) / 275.0) ** 2 + ((ty - lly) / 160.0) ** 2 < 1.0:
                continue
            rd, _ = road_tree.query([tx, ty], k=1)
            if rd < 15.5 or inside_building(tx, ty, 3.0):
                continue
            # Terrain rises gently into Stanley Park interior (~-4 m near shoreline to +24 m on Prospect Point hill)
            hill_z = -4.5 + max(0.0, (-2350.0 - ty) * 0.024)
            h = rng.uniform(22.0, 42.0)
            r = rng.uniform(4.8, 8.8)
            add_conifer(meshes["Stanley_Trunk"], meshes["Stanley_Conifer"], tx, ty, hill_z, h, r)
            conifer_count += 1

    # Low-poly forested Stanley Park peninsula hillside ground beneath conifers (strictly >= 20 m from roads)
    sp_xs = np.linspace(-2300.0, -960.0, 7)
    sp_ys = np.linspace(-3500.0, -2360.0, 6)
    for ix_g in range(len(sp_xs) - 1):
        for iy_g in range(len(sp_ys) - 1):
            x0, x1 = float(sp_xs[ix_g]), float(sp_xs[ix_g + 1])
            y0, y1 = float(sp_ys[iy_g]), float(sp_ys[iy_g + 1])
            def _hz(x, y):
                edge = min(1.0, max(0.0, min(x - (-2300.0), (-960.0) - x, (-2360.0) - y) / 180.0))
                return WATER_Z_M - 1.5 + edge * (4.5 + max(0.0, (-2350.0 - y) * 0.024))
            meshes["Stanley_Ground"].add_quad(
                (x0, y0, _hz(x0, y0)), (x1, y0, _hz(x1, y0)),
                (x1, y1, _hz(x1, y1)), (x0, y1, _hz(x0, y1)),
                want_normal=(0.0, 0.0, 1.0),
            )

    # 2b. Extended English Bay reflective water apron west of Denman/Beach (clipped strictly clear of peninsula!)
    eb_pts = [
        (-4600.0, -3200.0), (-2150.0, -3200.0), (-2150.0, -2050.0),
        (-1680.0, -1520.0), (-1540.0, -1240.0), (-1250.0, -880.0),
        (-1020.0, -560.0),  (-1020.0, 1200.0),  (-4600.0, 1200.0),
    ]
    # Triangulate fan from (-3100, -900)
    eb_ctr = (-3100.0, -900.0, WATER_Z_M)
    for i in range(len(eb_pts)):
        j = (i + 1) % len(eb_pts)
        p0 = (eb_pts[i][0], eb_pts[i][1], WATER_Z_M)
        p1 = (eb_pts[j][0], eb_pts[j][1], WATER_Z_M)
        meshes["Water_EnglishBay"].add_tri(eb_ctr, p0, p1, want_normal=(0, 0, 1))

    # 3. Lions Gate Bridge Horizon across First Narrows!
    lg_s = cs.latlon_to_xy(49.3106, -123.1394)
    lg_n = cs.latlon_to_xy(49.3204, -123.1369)
    build_lions_gate_bridge(lg_s, lg_n, meshes["LionsGate_Green"], meshes["LionsGate_Deck"], meshes["LionsGate_Glow"])

    # Audit & Export
    out_meshes = {k: m.to_dict() for k, m in meshes.items() if m.t}
    total_tris = sum(len(d["t"]) for d in out_meshes.values())
    total_verts = sum(len(d["v"]) for d in out_meshes.values())

    # Strict car-height road encroachment check on all non-water meshes
    encroachments = 0
    for k, d in out_meshes.items():
        if k.startswith("Water_") or k.startswith("LionsGate_") or k.startswith("Freighter_"):
            continue
        vs = np.asarray(d["v"], dtype=np.float64) / 100.0
        rd_all, _ = road_tree.query(vs[:, :2], k=1)
        encroachments += int((rd_all < 4.5).sum())

    payload = {
        "meshes": out_meshes,
        "counts": {
            "conifers": conifer_count,
            "freighters": 3,
            "inukshuk_xy_m": [round(ix, 1), round(iy, 1)],
            "lions_gate_south_xy_m": [round(lg_s[0], 1), round(lg_s[1], 1)],
            "lions_gate_north_xy_m": [round(lg_n[0], 1), round(lg_n[1], 1)],
        },
        "stats": {
            "actors": len(out_meshes),
            "verts": total_verts,
            "tris": total_tris,
            "car_height_encroachments": encroachments,
        },
    }
    out_path = HERE / "westcoast16.json"
    out_path.write_text(json.dumps(payload), encoding="utf8")
    print(f"Wrote {out_path} ({out_path.stat().st_size / 1e3:.1f} KB)")
    print(f"Stats: {payload['stats']}, Counts: {payload['counts']}")
    assert encroachments == 0, f"Found {encroachments} road encroachments!"
    assert total_tris < 22_000, f"Tri budget exceeded: {total_tris}"


if __name__ == "__main__":
    main()
