"""Phase 1 (Drive28): Drivable Stanley Park Causeway, Drivable Lions Gate Bridge Deck (aligned to
westcoast16 green Art Deco suspension towers & necklace lights), North Shore / Ambleside Overlook Loop,
and Brockton Point Totem Poles silhouette terrace.

Run from project root:
    uv run --no-project --with "shapely>=2.1" --with scipy python Tools/Downtown/lionsgate28.py

Outputs:
    Tools/Downtown/lionsgate28.json
    Idempotently merges lg_* lanes into Content/Yaletown/Data/downtown.json
"""

from __future__ import annotations

import json
import math
from pathlib import Path
import sys

import numpy as np
from scipy.ndimage import gaussian_filter1d

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import landmarks11 as lm
from skyline15 import SimpleMesh
from street_ground12 import RoadSurface
from bridges23 import add_ribbon, resample_polyline
from westcoast16 import WATER_Z_M


def add_totem_poles(cx: float, cy: float, gz: float, m_wood: SimpleMesh, m_accent: SimpleMesh, m_glow: SimpleMesh):
    """Respectful stylized silhouette of the iconic Brockton Point Totem Poles & viewing terrace."""
    m_wood.add_box((cx, cy, gz - 0.6), (34.0, 12.0, 2.0), yaw_rad=0.25)
    for i, off in enumerate(np.linspace(-13.0, 13.0, 7)):
        px = cx + float(off) * math.cos(0.25)
        py = cy + float(off) * math.sin(0.25)
        h = 9.5 + (i % 3) * 2.2
        m_wood.add_box((px, py, gz + h * 0.5), (0.85, 0.85, h))
        # Top Thunderbird outstretched wings silhouette on two tall central poles
        if i in (2, 4):
            m_accent.add_box((px, py, gz + h - 0.7), (4.6, 0.55, 1.0), yaw_rad=0.25)
        # Subtle warm uplight bollard at base
        if i % 2 == 0:
            m_glow.add_box((px + 1.8, py + 1.4, gz + 0.55), (0.35, 0.35, 0.35))


def main():
    cs = lm.CoordSystem()
    district = json.loads((HERE / "district.json").read_text(encoding="utf8"))
    road = RoadSurface(district["meshes"]["Road"])

    # Exact surveyed Lions Gate Bridge endpoints matching westcoast16.py!
    lg_s = cs.latlon_to_xy(49.3106, -123.1394)  # (-1254.5, -4011.0)
    lg_n = cs.latlon_to_xy(49.3204, -123.1369)  # (-1072.6, -5100.9)
    dx, dy = lg_n[0] - lg_s[0], lg_n[1] - lg_s[1]
    L_lg = math.hypot(dx, dy)
    tx, ty = dx / L_lg, dy / L_lg

    # 1. STANLEY PARK CAUSEWAY: W Georgia & Chilco (-1057.5, -2220.9) -> curving gently NW through forest -> Lions Gate South Abutment!
    cw_ctrl = [
        (-1057.5, -2220.9),
        (-1095.0, -2420.0),
        (-1160.0, -2760.0),
        (-1255.0, -3140.0),
        (-1310.0, -3520.0),
        (-1285.0, -3800.0),
        (lg_s[0] - tx * 12.0, lg_s[1] - ty * 12.0),
        lg_s,
    ]
    cw_xy, cw_s = resample_polyline(cw_ctrl, 8.0)
    cw_xs = gaussian_filter1d(cw_xy[:, 0], sigma=2.2, mode="nearest")
    cw_ys = gaussian_filter1d(cw_xy[:, 1], sigma=2.2, mode="nearest")
    for i in range(6):
        w = i / 5.0
        cw_xs[i] = cw_xy[i, 0] * (1.0 - w) + cw_xs[i] * w
        cw_ys[i] = cw_xy[i, 1] * (1.0 - w) + cw_ys[i] * w
        cw_xs[-1 - i] = cw_xy[-1 - i, 0] * (1.0 - w) + cw_xs[-1 - i] * w
        cw_ys[-1 - i] = cw_xy[-1 - i, 1] * (1.0 - w) + cw_ys[-1 - i] * w
    cw_xy = np.column_stack([cw_xs, cw_ys])

    z_geo = float(road.z_at(cw_xy[0])) + 0.04  # ~ -4.07 m at W Georgia & Chilco
    z_lg_end = 44.0 + 2.28  # 46.28 m — sits 18 cm flush above westcoast16 Lions Gate truss deck!
    t_cw = cw_s / float(cw_s[-1])
    # Smooth S-curve climb from -4.07 m to +46.28 m over 1,830 m (max grade ~4.3%!)
    cw_z = z_geo + (z_lg_end - z_geo) * (0.5 - 0.5 * np.cos(np.pi * t_cw))
    causeway_pts = np.column_stack([cw_xy, cw_z])

    # 2. DRIVABLE LIONS GATE BRIDGE DECK (exact parabolic arch matching westcoast16.py!)
    n_lg = int(round(L_lg / 8.0))
    lg_s_arr = np.linspace(0.0, L_lg, n_lg + 1)
    lg_u = lg_s_arr / L_lg
    lg_x = lg_s[0] + lg_s_arr * tx
    lg_y = lg_s[1] + lg_s_arr * ty
    lg_z = 46.28 + (65.28 - 46.28) * np.sin(np.pi * lg_u)
    lionsgate_pts = np.column_stack([lg_x, lg_y, lg_z])

    # 3. NORTH SHORE / AMBLESIDE OVERLOOK RAMP & PANORAMIC TURNAROUND LOOP!
    ns_ramp_ctrl = [
        lg_n,
        (lg_n[0] + tx * 140.0, lg_n[1] + ty * 140.0),
        (lg_n[0] + tx * 310.0, lg_n[1] + ty * 310.0),
        (lg_n[0] + tx * 460.0, lg_n[1] + ty * 460.0),
    ]
    ns_xy, ns_s = resample_polyline(ns_ramp_ctrl, 8.0)
    z_ns_loop = 28.0
    t_ns = ns_s / float(ns_s[-1])
    ns_z = z_lg_end + (z_ns_loop - z_lg_end) * (0.5 - 0.5 * np.cos(np.pi * t_ns))
    ns_ramp_pts = np.column_stack([ns_xy, ns_z])

    # Panoramic 42 m radius North Shore Ambleside Overlook teardrop loop facing back at Downtown Vancouver!
    loop_r = 42.0
    loop_ctr = np.array([ns_xy[-1, 0] + tx * loop_r * 0.85, ns_xy[-1, 1] + ty * loop_r * 0.85])
    a0 = math.atan2(ns_xy[-1, 1] - loop_ctr[1], ns_xy[-1, 0] - loop_ctr[0])
    ang = np.linspace(a0, a0 + 2.0 * math.pi, 40)
    ns_loop_xy = np.column_stack([loop_ctr[0] + loop_r * np.cos(ang), loop_ctr[1] + loop_r * np.sin(ang)])
    ns_loop_s = np.linspace(0.0, 2.0 * math.pi * loop_r, len(ns_loop_xy))
    ns_loop_pts = np.column_stack([ns_loop_xy, np.full(len(ns_loop_xy), z_ns_loop)])

    m_road = SimpleMesh()
    m_conc = SimpleMesh()
    m_yellow = SimpleMesh()
    m_white = SimpleMesh()
    m_metal = SimpleMesh()
    m_glow = SimpleMesh()
    m_wood = SimpleMesh()
    m_accent = SimpleMesh()

    # Build ribbons (skip concrete piers on the suspension span itself since westcoast16 has the Art Deco towers!)
    add_ribbon(causeway_pts, cw_s, 6.4, m_road, m_conc, m_yellow, m_white, m_metal, m_glow, road, pier_interval=10, seam_start_m=24.0, seam_end_m=10.0, is_double_yellow=True, add_piers=True)
    add_ribbon(lionsgate_pts, lg_s_arr, 6.8, m_road, m_conc, m_yellow, m_white, m_metal, m_glow, road, pier_interval=999, seam_start_m=10.0, seam_end_m=10.0, is_double_yellow=True, add_piers=False)
    add_ribbon(ns_ramp_pts, ns_s, 6.4, m_road, m_conc, m_yellow, m_white, m_metal, m_glow, road, pier_interval=9, seam_start_m=10.0, seam_end_m=10.0, is_double_yellow=True, add_piers=True)
    add_ribbon(ns_loop_pts, ns_loop_s, 6.2, m_road, m_conc, m_yellow, m_white, m_metal, m_glow, road, pier_interval=10, seam_start_m=10.0, seam_end_m=10.0, is_double_yellow=False, add_piers=True)

    # North Shore Overlook scenic timber terrace & warm glowing pavilion facing south toward Lions Gate & Skyline!
    ov_x, ov_y = float(loop_ctr[0] + tx * (loop_r + 14.0)), float(loop_ctr[1] + ty * (loop_r + 14.0))
    ov_yaw = math.atan2(ty, tx)
    m_wood.add_box((ov_x, ov_y, z_ns_loop - 1.2), (16.0, 32.0, 2.8), yaw_rad=ov_yaw)
    m_wood.add_box((ov_x, ov_y, z_ns_loop + 2.8), (8.0, 18.0, 4.4), yaw_rad=ov_yaw)
    m_glow.add_box((ov_x - tx * 4.2, ov_y - ty * 4.2, z_ns_loop + 2.6), (0.35, 14.0, 2.1), yaw_rad=ov_yaw)

    # Brockton Point Totem Poles silhouette terrace near (160, -2840) clear of Stanley Park Drive
    add_totem_poles(155.0, -2850.0, 1.4, m_wood, m_accent, m_glow)

    meshes_map = {
        "LionsGate28_Road": m_road,
        "LionsGate28_Concrete": m_conc,
        "LionsGate28_Yellow": m_yellow,
        "LionsGate28_White": m_white,
        "LionsGate28_Metal": m_metal,
        "LionsGate28_Glow": m_glow,
        "LionsGate28_Wood": m_wood,
        "LionsGate28_Accent": m_accent,
    }
    out_meshes = {k: m.to_dict() for k, m in meshes_map.items() if m.t}
    total_tris = sum(len(d["t"]) for d in out_meshes.values())
    total_verts = sum(len(d["v"]) for d in out_meshes.values())

    mid_lg = lionsgate_pts[len(lionsgate_pts) // 2]
    payload = {
        "meshes": out_meshes,
        "anchors": {
            "lions_gate_crest": [round(float(mid_lg[0]), 1), round(float(mid_lg[1]), 1), round(float(mid_lg[2]), 2)],
            "north_shore_overlook": [round(float(ns_loop_pts[len(ns_loop_pts)//2, 0]), 1), round(float(ns_loop_pts[len(ns_loop_pts)//2, 1]), 1), round(z_ns_loop, 2)],
        },
        "stats": {
            "actors": len(out_meshes),
            "verts": total_verts,
            "tris": total_tris,
            "causeway_m": round(float(cw_s[-1]), 1),
            "lions_gate_m": round(L_lg, 1),
            "north_shore_m": round(float(ns_s[-1] + ns_loop_s[-1]), 1),
        },
    }
    out_path = HERE / "lionsgate28.json"
    out_path.write_text(json.dumps(payload), encoding="utf8")
    print(f"Wrote {out_path} ({out_path.stat().st_size / 1e3:.1f} KB)")
    print("Stats:", payload["stats"])
    print("Anchors:", payload["anchors"])

    # Merge lg_* lanes idempotently into Content/Yaletown/Data/downtown.json!
    dt_path = ROOT / "Content/Yaletown/Data/downtown.json"
    dt = json.loads(dt_path.read_text(encoding="utf8"))
    dt["lanes"] = [l for l in dt["lanes"] if not str(l.get("from", "")).startswith("lg_")]
    added = 0

    def emit_lanes(arr3: np.ndarray, prefix: str, sname: str, chunk: int = 12):
        nonlocal added
        for s_i in range(0, len(arr3) - 1, chunk):
            e_i = min(len(arr3) - 1, s_i + chunk)
            seg = arr3[s_i : e_i + 1]
            if len(seg) < 2:
                continue
            dt["lanes"].append({
                "from": f"lg_{prefix}_{s_i:03d}",
                "to": f"lg_{prefix}_{e_i:03d}",
                "street": sname,
                "pts": [[round(float(p[0] * 100.0), 1), round(float(p[1] * 100.0), 1), round(float((p[2] + 0.06) * 100.0), 1)] for p in seg],
                "speed_cms": 1650.0,
                "signal_axis": 0,
                "end_signal": False,
            })
            added += 1

    emit_lanes(causeway_pts, "cw", "Stanley Park Causeway")
    emit_lanes(lionsgate_pts, "br", "Lions Gate Bridge")
    emit_lanes(ns_ramp_pts, "nr", "North Shore Approach")
    emit_lanes(ns_loop_pts, "ov", "Ambleside North Shore Overlook")
    dt_path.write_text(json.dumps(dt, separators=(",", ":")), encoding="utf8")
    print(f"Merged +{added} Lions Gate & North Shore lanes into {dt_path} (total={len(dt['lanes'])})")


if __name__ == "__main__":
    main()
