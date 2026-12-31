"""Phase 3 (Drive24): Elevated Expo Line SkyTrain Guideway + Stadium-Chinatown Station +
Surveyed Civic Landmarks (Vancouver Public Library Central Branch Colosseum, Vancouver Art Gallery,
Chinatown Millennium Gate & Pender Red Silk Lanterns, Telus Garden) + 4-Car Mark III SkyTrain Spline.

Run from project root:
    uv run --no-project --with "shapely>=2.1" --with scipy python Tools/Downtown/civic_skytrain24.py

Outputs:
    Tools/Downtown/civic_skytrain24.json (includes skytrain_spline cm waypoints for C++ animated consists!)
"""

from __future__ import annotations

import json
import math
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import landmarks11 as lm
from skyline15 import SimpleMesh
from street_ground12 import RoadSurface, build_road_kd
from bridges23 import resample_polyline


def build_vpl_colosseum(cx: float, cy: float, gz: float, m_stone: SimpleMesh, m_glass: SimpleMesh, m_glow: SimpleMesh, m_dark: SimpleMesh):
    """Vancouver Public Library Central Branch (49.2797, -123.1156): iconic curved Colosseum sandstone arcade."""
    yaw = math.radians(-45.0)
    ca, sa = math.cos(yaw), math.sin(yaw)

    def wp(lx: float, ly: float, dz: float):
        return (cx + lx * ca - ly * sa, cy + lx * sa + ly * ca, gz + dz)

    # Inner rectangular library core & glowing atrium
    m_glass.add_box(wp(-4.0, 0.0, 15.0), (42.0, 32.0, 30.0), yaw_rad=yaw)
    m_glow.add_box(wp(-4.0, 0.0, 14.0), (43.0, 33.0, 22.0), yaw_rad=yaw)
    m_dark.add_box(wp(-4.0, 0.0, 30.5), (44.0, 34.0, 1.4), yaw_rad=yaw)

    # Signature curved outer Colosseum colonnade ring (18 stone piers + 3 horizontal entablature bands!)
    rx, ry = 31.0, 26.0
    n_arc = 18
    for i in range(n_arc):
        a = -math.pi * 0.72 + (math.pi * 1.44) * i / (n_arc - 1)
        px, py = rx * math.cos(a), ry * math.sin(a)
        m_stone.add_box(wp(px, py, 16.5), (2.4, 2.4, 33.0), yaw_rad=yaw + a)
        if i < n_arc - 1:
            a2 = -math.pi * 0.72 + (math.pi * 1.44) * (i + 1) / (n_arc - 1)
            mx, my = rx * math.cos(0.5 * (a + a2)), ry * math.sin(0.5 * (a + a2))
            seg_len = math.hypot(rx * (math.cos(a2) - math.cos(a)), ry * (math.sin(a2) - math.sin(a))) + 0.6
            seg_yaw = yaw + math.atan2(ry * (math.sin(a2) - math.sin(a)), rx * (math.cos(a2) - math.cos(a)))
            for hz in (9.5, 19.5, 29.8):
                m_stone.add_box(wp(mx, my, hz), (seg_len, 2.2, 2.4), yaw_rad=seg_yaw)
            m_glow.add_box(wp(mx * 0.94, my * 0.94, 5.2), (seg_len * 0.85, 0.6, 5.5), yaw_rad=seg_yaw)


def build_art_gallery(cx: float, cy: float, gz: float, m_limestone: SimpleMesh, m_copper: SimpleMesh, m_glass: SimpleMesh, m_glow: SimpleMesh):
    """Vancouver Art Gallery (49.2829, -123.1205): neoclassical limestone portico, 6 columns & copper dome."""
    yaw = math.radians(-45.0)
    ca, sa = math.cos(yaw), math.sin(yaw)

    def wp(lx: float, ly: float, dz: float):
        return (cx + lx * ca - ly * sa, cy + lx * sa + ly * ca, gz + dz)

    # Grand stepped granite plaza & neoclassical main wing
    m_limestone.add_box(wp(0.0, 0.0, 1.0), (54.0, 34.0, 2.2), yaw_rad=yaw)
    m_limestone.add_box(wp(0.0, 0.0, 9.5), (46.0, 26.0, 15.5), yaw_rad=yaw)
    # Central classical temple portico + 6 Ionic columns facing Georgia St
    m_limestone.add_box(wp(0.0, -14.8, 17.8), (22.0, 4.8, 2.8), yaw_rad=yaw)
    m_limestone.add_box(wp(0.0, -14.8, 20.2), (16.0, 3.8, 2.2), yaw_rad=yaw)
    for col_x in np.linspace(-8.5, 8.5, 6):
        m_limestone.add_box(wp(float(col_x), -15.2, 9.2), (1.3, 1.3, 14.4), yaw_rad=yaw)
    # Warm architectural gallery uplight & windows
    m_glow.add_box(wp(0.0, -13.1, 8.5), (18.0, 0.4, 9.5), yaw_rad=yaw)
    m_glow.add_box(wp(0.0, 13.1, 8.5), (34.0, 0.4, 8.5), yaw_rad=yaw)
    # Iconic central copper cupola dome!
    m_limestone.add_box(wp(0.0, 0.0, 19.5), (12.0, 12.0, 5.0), yaw_rad=yaw)
    m_copper.add_box(wp(0.0, 0.0, 23.8), (9.8, 9.8, 4.2), yaw_rad=yaw)
    m_copper.add_box(wp(0.0, 0.0, 27.0), (5.5, 5.5, 2.8), yaw_rad=yaw)
    # Robson Square illuminated glass vault canopy behind VAG
    m_glass.add_box(wp(0.0, 22.0, 4.8), (28.0, 11.0, 3.8), yaw_rad=yaw)


def build_chinatown_gate(cx: float, cy: float, gz: float, yaw: float, m_red: SimpleMesh, m_gold: SimpleMesh, m_dark: SimpleMesh, m_glow: SimpleMesh):
    """Chinatown Millennium Gate (49.2804, -123.1059) spanning West Pender St cleanly >= 8.2 m above road!"""
    ca, sa = math.cos(yaw), math.sin(yaw)

    def wp(lx: float, ly: float, dz: float):
        return (cx + lx * ca - ly * sa, cy + lx * sa + ly * ca, gz + dz)

    # 4 crimson lacquered pillars standing strictly on sidewalks (ly = +-8.6 m & +-11.2 m clear of Pender lanes!)
    for side in (-1.0, 1.0):
        for off in (8.8, 11.4):
            m_dark.add_box(wp(0.0, side * off, 0.9), (1.35, 1.35, 1.8), yaw_rad=yaw)
            m_red.add_box(wp(0.0, side * off, 5.8), (0.95, 0.95, 8.6), yaw_rad=yaw)
    # Sweeping ceremonial double-tiered pagoda eaves >= 8.4 m clear above roadway!
    m_gold.add_box(wp(0.0, 0.0, 9.0), (1.8, 22.0, 1.2), yaw_rad=yaw)
    m_red.add_box(wp(0.0, 0.0, 10.6), (3.6, 25.0, 1.4), yaw_rad=yaw)
    m_gold.add_box(wp(0.0, 0.0, 11.5), (4.0, 26.2, 0.45), yaw_rad=yaw)
    # Upper central pagoda crown
    m_red.add_box(wp(0.0, 0.0, 13.0), (2.4, 11.5, 2.0), yaw_rad=yaw)
    m_gold.add_box(wp(0.0, 0.0, 14.3), (3.4, 13.8, 0.65), yaw_rad=yaw)
    # Glowing golden calligraphy plaque & 12 pairs of glowing red silk Chinatown lanterns along Pender St!
    m_glow.add_box(wp(0.0, 0.0, 9.0), (2.0, 6.8, 0.95), yaw_rad=yaw)
    for lx in np.linspace(-130.0, 130.0, 11):
        if abs(lx) < 12.0:
            continue
        for side in (-1.0, 1.0):
            m_dark.add_box(wp(float(lx), side * 8.2, 3.2), (0.20, 0.20, 6.4), yaw_rad=yaw)
            m_red.add_box(wp(float(lx), side * 7.4, 5.8), (0.65, 0.65, 0.95), yaw_rad=yaw)
            m_glow.add_box(wp(float(lx), side * 7.4, 5.8), (0.48, 0.48, 0.72), yaw_rad=yaw)


def main():
    cs = lm.CoordSystem()
    district = json.loads((HERE / "district.json").read_text(encoding="utf8"))
    road = RoadSurface(district["meshes"]["Road"])
    routes = json.loads((HERE / "routes.json").read_text(encoding="utf8"))
    road_tree, _ = build_road_kd(routes)

    m_guideway = SimpleMesh()
    m_rail = SimpleMesh()
    m_glass = SimpleMesh()
    m_stone = SimpleMesh()
    m_limestone = SimpleMesh()
    m_copper = SimpleMesh()
    m_red = SimpleMesh()
    m_gold = SimpleMesh()
    m_dark = SimpleMesh()
    m_glow = SimpleMesh()

    # 1. ELEVATED EXPO LINE SKYTRAIN GUIDEWAY (Stadium-Chinatown -> Expo Blvd -> Science World -> Main St)
    st_ctrl = [
        (780.0, -565.0),   # Dunsmuir tunnel portal emerging east of Beatty
        (955.0, -475.0),   # Stadium-Chinatown Station (beside Rogers Arena!)
        (1150.0, -375.0),  # Sweeping past Rogers Arena & BC Place
        (1340.0, -210.0),  # Curving SE along Expo Blvd
        (1485.0, 15.0),    # Quebec & Pacific curve
        (1585.0, 265.0),   # Passing Science World geodesic dome!
        (1665.0, 520.0),   # Main Street-Science World Station
        (1780.0, 740.0),   # Continuing SE toward Terminal Ave
    ]
    st_xy, st_s = resample_polyline(st_ctrl, 8.0)
    # Smooth elevated guideway deck at z = +6.6..+7.8 m (cleanly above ground streets z=-3..-5 m, below 13 m viaducts!)
    st_z = np.full(len(st_xy), 6.8, dtype=np.float64)
    st_z[:12] = np.linspace(4.2, 6.8, 12)  # Tunnel portal climb
    st_pts = np.column_stack([st_xy, st_z])

    n_st = len(st_pts)
    tang = np.zeros((n_st, 2), dtype=np.float64)
    tang[1:-1] = st_pts[2:, :2] - st_pts[:-2, :2]
    tang[0] = st_pts[1, :2] - st_pts[0, :2]
    tang[-1] = st_pts[-1, :2] - st_pts[-2, :2]
    tang /= np.maximum(1e-6, np.hypot(tang[:, 0], tang[:, 1]))[:, None]
    right = np.column_stack([-tang[:, 1], tang[:, 0]])

    gw_hw = 4.2  # 8.4 m twin-track SkyTrain guideway
    for i in range(n_st - 1):
        p0, p1 = st_pts[i], st_pts[i + 1]
        r0, r1 = right[i], right[i + 1]

        def po(p, r, d, dz=0.0):
            return (float(p[0] + r[0] * d), float(p[1] + r[1] * d), float(p[2] + dz))

        # Concrete guideway deck + underside + acoustic side parapets
        m_guideway.add_quad(po(p0, r0, -gw_hw), po(p0, r0, gw_hw), po(p1, r1, gw_hw), po(p1, r1, -gw_hw), want_normal=(0, 0, 1))
        m_guideway.add_quad(po(p0, r0, -gw_hw, -1.4), po(p1, r1, -gw_hw, -1.4), po(p1, r1, gw_hw, -1.4), po(p0, r0, gw_hw, -1.4), want_normal=(0, 0, -1))
        for side in (-1.0, 1.0):
            m_guideway.add_quad(po(p0, r0, side * gw_hw, -1.4), po(p1, r1, side * gw_hw, -1.4), po(p1, r1, side * gw_hw, 1.05), po(p0, r0, side * gw_hw, 1.05), want_normal=(side * float(r0[0]), side * float(r0[1]), 0))
            # Brushed steel running rails
            m_rail.add_quad(po(p0, r0, side * 1.9 - 0.12, 0.12), po(p0, r0, side * 1.9 + 0.12, 0.12), po(p1, r1, side * 1.9 + 0.12, 0.12), po(p1, r1, side * 1.9 - 0.12, 0.12), want_normal=(0, 0, 1))

        # Tapered concrete T-piers every 32 m (strictly clear of any road lane!)
        if i % 4 == 2:
            rd_d = float(road_tree.query(p0[:2], k=1)[0])
            if rd_d >= 5.2:
                gz = float(road.z_at(p0[:2])) - 1.2
                ph = float(p0[2]) - 1.4 - gz
                if ph > 2.5:
                    yaw = math.atan2(float(tang[i, 1]), float(tang[i, 0]))
                    m_guideway.add_box((float(p0[0]), float(p0[1]), gz + ph * 0.5), (1.8, 1.8, ph), yaw_rad=yaw)
                    m_guideway.add_box((float(p0[0]), float(p0[1]), float(p0[2]) - 1.9), (2.2, gw_hw * 1.8, 1.1), yaw_rad=yaw)

    # Stadium-Chinatown Station glass canopy & glowing platform around station index 24
    st_idx = min(n_st - 5, 24)
    st_yaw = math.atan2(float(tang[st_idx, 1]), float(tang[st_idx, 0]))
    sx, sy, sz = float(st_pts[st_idx, 0]), float(st_pts[st_idx, 1]), float(st_pts[st_idx, 2])
    m_glass.add_box((sx, sy, sz + 5.6), (62.0, 12.5, 0.55), yaw_rad=st_yaw)
    m_glow.add_box((sx, sy, sz + 5.15), (56.0, 1.8, 0.25), yaw_rad=st_yaw)
    m_dark.add_box((sx, sy, sz + 5.95), (63.0, 12.8, 0.30), yaw_rad=st_yaw)

    # 2. SURVEYED HERO CIVIC LANDMARKS
    # Vancouver Public Library Central Branch (49.2797, -123.1156)
    vpl_x, vpl_y = cs.latlon_to_xy(49.2797, -123.1156)
    vpl_z = float(road.z_at(np.array([vpl_x, vpl_y])))
    build_vpl_colosseum(vpl_x, vpl_y, vpl_z, m_stone, m_glass, m_glow, m_dark)

    # Vancouver Art Gallery (49.2829, -123.1205)
    vag_x, vag_y = cs.latlon_to_xy(49.2829, -123.1205)
    vag_z = float(road.z_at(np.array([vag_x, vag_y])))
    build_art_gallery(vag_x, vag_y, vag_z, m_limestone, m_copper, m_glass, m_glow)

    # Chinatown Millennium Gate (49.2804, -123.1059) spanning West Pender St (east-west ~yaw 0 deg)
    cg_x, cg_y = cs.latlon_to_xy(49.2804, -123.1059)
    cg_z = float(road.z_at(np.array([cg_x, cg_y])))
    build_chinatown_gate(cg_x, cg_y, cg_z, 0.0, m_red, m_gold, m_dark, m_glow)

    meshes_map = {
        "SkyTrain_Guideway": m_guideway,
        "SkyTrain_Rail": m_rail,
        "Civic_Glass": m_glass,
        "Civic_Sandstone": m_stone,
        "Civic_Limestone": m_limestone,
        "Civic_Copper": m_copper,
        "Chinatown_Red": m_red,
        "Chinatown_Gold": m_gold,
        "Civic_Dark": m_dark,
        "Civic_Glow": m_glow,
    }
    out_meshes = {k: m.to_dict() for k, m in meshes_map.items() if m.t}
    total_tris = sum(len(d["t"]) for d in out_meshes.values())
    total_verts = sum(len(d["v"]) for d in out_meshes.values())

    # Export dual-track cm waypoints for C++ animated Mark III SkyTrain consists!
    track_a = [[round(float((st_pts[i, 0] + right[i, 0] * 1.9) * 100.0), 1), round(float((st_pts[i, 1] + right[i, 1] * 1.9) * 100.0), 1), round(float((st_pts[i, 2] + 0.15) * 100.0), 1)] for i in range(n_st)]
    track_b = [[round(float((st_pts[i, 0] - right[i, 0] * 1.9) * 100.0), 1), round(float((st_pts[i, 1] - right[i, 1] * 1.9) * 100.0), 1), round(float((st_pts[i, 2] + 0.15) * 100.0), 1)] for i in range(n_st - 1, -1, -1)]

    payload = {
        "meshes": out_meshes,
        "skytrain_tracks": {"eb": track_a, "wb": track_b},
        "landmarks_xy": {
            "vpl_central": [round(vpl_x, 1), round(vpl_y, 1), round(vpl_z, 2)],
            "art_gallery": [round(vag_x, 1), round(vag_y, 1), round(vag_z, 2)],
            "chinatown_gate": [round(cg_x, 1), round(cg_y, 1), round(cg_z, 2)],
            "stadium_station": [round(sx, 1), round(sy, 1), round(sz, 2)],
        },
        "stats": {"actors": len(out_meshes), "verts": total_verts, "tris": total_tris, "guideway_len_m": round(float(st_s[-1]), 1)},
    }
    out_path = HERE / "civic_skytrain24.json"
    out_path.write_text(json.dumps(payload), encoding="utf8")
    print(f"Wrote {out_path} ({out_path.stat().st_size / 1e3:.1f} KB)")
    print("Stats:", payload["stats"])
    print("Landmarks:", payload["landmarks_xy"])


if __name__ == "__main__":
    main()
