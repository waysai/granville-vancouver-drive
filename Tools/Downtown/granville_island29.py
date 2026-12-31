"""Phase 2 (Drive29): Drivable Granville Island Public Market, Drivable Granville Street Bridge,
Drivable Cambie Bridge & False Creek South Shore Connector — completing Vancouver's 3-Bridge False Creek Ring!

Run from project root:
    uv run --no-project --with "shapely>=2.1" --with scipy python Tools/Downtown/granville_island29.py [--merge-dt]

Outputs:
    Tools/Downtown/granville_island29.json
    With --merge-dt: idempotently replaces gi_* lanes in Content/Yaletown/Data/downtown.json
"""

from __future__ import annotations

import argparse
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


def add_granville_island_market(cx: float, cy: float, gz: float, m_yellow: SimpleMesh, m_red: SimpleMesh, m_wood: SimpleMesh, m_conc: SimpleMesh, m_glow: SimpleMesh):
    """Build iconic Granville Island Public Market pitched corrugated halls, boardwalk & warm lanterns."""
    yaw = math.radians(-18.0)
    ca, sa = math.cos(yaw), math.sin(yaw)

    def wp(lx: float, ly: float, dz: float):
        return (cx + lx * ca - ly * sa, cy + lx * sa + ly * ca, gz + dz)

    # Concrete island seawall apron & warm timber waterfront boardwalk jutting into False Creek
    m_conc.add_box(wp(0.0, 0.0, -3.4), (175.0, 118.0, 6.8), yaw_rad=yaw)
    m_wood.add_box(wp(0.0, -64.0, -0.35), (168.0, 14.0, 0.9), yaw_rad=yaw)
    # 3 iconic side-by-side industrial corrugated Public Market halls (signature mustard yellow & heritage crimson roofs!)
    for idx, lx in enumerate((-42.0, 0.0, 42.0)):
        body_m = m_yellow if idx != 1 else m_red
        roof_m = m_red if idx != 1 else m_yellow
        body_m.add_box(wp(lx, -18.0, 5.2), (34.0, 48.0, 10.4), yaw_rad=yaw)
        # Stepped pitched monitor skylight roof
        roof_m.add_box(wp(lx, -18.0, 11.4), (36.0, 50.0, 2.2), yaw_rad=yaw)
        roof_m.add_box(wp(lx, -18.0, 13.4), (16.0, 46.0, 2.0), yaw_rad=yaw)
        # Warm glowing market clerestory & entrance bays facing the waterfront
        m_glow.add_box(wp(lx, -42.2, 4.0), (26.0, 0.4, 5.2), yaw_rad=yaw)
        m_glow.add_box(wp(lx, -18.0, 13.4), (16.6, 42.0, 0.85), yaw_rad=yaw)
    # Warm glowing "PUBLIC MARKET" waterside beacon sign & waterfront boardwalk lamps
    m_glow.add_box(wp(0.0, -43.0, 11.8), (28.0, 0.8, 2.4), yaw_rad=yaw)
    for lx in np.linspace(-72.0, 72.0, 9):
        m_conc.add_box(wp(float(lx), -69.5, 2.2), (0.24, 0.24, 4.4), yaw_rad=yaw)
        m_glow.add_box(wp(float(lx), -69.5, 4.6), (0.55, 0.55, 0.55), yaw_rad=yaw)


def smooth_xy(xy: np.ndarray, sigma: float = 2.0) -> np.ndarray:
    xs = gaussian_filter1d(xy[:, 0], sigma=sigma, mode="nearest")
    ys = gaussian_filter1d(xy[:, 1], sigma=sigma, mode="nearest")
    for i in range(min(6, len(xy) // 3)):
        w = i / 5.0
        xs[i] = xy[i, 0] * (1.0 - w) + xs[i] * w
        ys[i] = xy[i, 1] * (1.0 - w) + ys[i] * w
        xs[-1 - i] = xy[-1 - i, 0] * (1.0 - w) + xs[-1 - i] * w
        ys[-1 - i] = xy[-1 - i, 1] * (1.0 - w) + ys[-1 - i] * w
    return np.column_stack([xs, ys])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--merge-dt", action="store_true")
    args = parser.parse_args()

    district = json.loads((HERE / "district.json").read_text(encoding="utf8"))
    road = RoadSurface(district["meshes"]["Road"])

    m_road = SimpleMesh()
    m_conc = SimpleMesh()
    m_yellow = SimpleMesh()
    m_white = SimpleMesh()
    m_metal = SimpleMesh()
    m_glow = SimpleMesh()
    m_wood = SimpleMesh()
    m_mkt_yellow = SimpleMesh()
    m_mkt_red = SimpleMesh()

    # 1. DRIVABLE GRANVILLE STREET BRIDGE: Granville & Drake (-461, -121.7) past Vancouver House over Granville Island to South Shore (-1129, 555.8)!
    gr_xy, gr_s = resample_polyline([(-461.0, -121.7), (-560.0, -20.0), (-780.0, 200.0), (-960.0, 380.0), (-1129.2, 555.8)], 8.0)
    gr_xy = smooth_xy(gr_xy, 1.8)
    z_gr_n = float(road.z_at(gr_xy[0])) + 0.04
    z_gr_s = 12.0
    t_gr = gr_s / float(gr_s[-1])
    gr_z = z_gr_n * (1.0 - t_gr) + z_gr_s * t_gr + 15.5 * np.sin(np.pi * t_gr) ** 1.1
    granville_pts = np.column_stack([gr_xy, gr_z])

    # 2. DRIVABLE CAMBIE BRIDGE: Pacific/Smithe (363.8, -104.5) beside BC Place across False Creek to Olympic Village (529.1, 554.1)!
    cb_xy, cb_s = resample_polyline([(363.8, -104.5), (465.0, 25.0), (537.9, 153.1), (533.0, 360.0), (529.1, 554.1)], 8.0)
    cb_xy = smooth_xy(cb_xy, 2.0)
    z_cb_n = float(road.z_at(cb_xy[0])) + 0.04
    z_cb_s = 6.5
    t_cb = cb_s / float(cb_s[-1])
    cb_z = z_cb_n * (1.0 - t_cb) + z_cb_s * t_cb + 14.0 * np.sin(np.pi * t_cb) ** 1.1
    cambie_pts = np.column_stack([cb_xy, cb_z])

    # 3. FALSE CREEK SOUTH SHORE & GRANVILLE ISLAND CONNECTOR:
    # Links Burrard South (-1674.9, 235.0, z=9.5) -> Granville Island Waterfront (-941.6, 285.0, z=-3.2) ->
    # South Granville Ramp junction -> Olympic Village Seawall -> Cambie Bridge South (529.1, 554.1, z=6.5)!
    ss_ctrl = [
        (-1674.9, 235.0),   # Burrard Bridge South (z=9.5)
        (-1420.0, 290.0),   # Vanier Park / Kitsilano edge
        (-1160.0, 335.0),   # Granville Island western entrance (Anderson St)
        (-941.6,  310.0),   # Granville Island Public Market promenade (right beside the yellow/red market halls!)
        (-740.0,  365.0),   # False Creek South seawall east of Granville Island
        (-420.0,  475.0),   # Charleson Park / Fairview Slopes waterfront
        (-40.0,   555.0),   # Spyglass / False Creek South
        (310.0,   580.0),   # Olympic Village approach
        (529.1,   554.1),   # Cambie Bridge South (z=6.5)
    ]
    ss_xy, ss_s = resample_polyline(ss_ctrl, 8.0)
    ss_xy = smooth_xy(ss_xy, 2.2)
    # Elevation profile: 9.5 m at Burrard South -> descends smoothly to -2.8 m through Granville Island -> rises to 6.5 m at Cambie South!
    ss_u = ss_s / float(ss_s[-1])
    ss_z = np.interp(ss_u, [0.0, 0.20, 0.35, 0.65, 0.85, 1.0], [9.5, 0.5, -2.8, -2.4, 2.2, 6.5])
    ss_z = gaussian_filter1d(ss_z, sigma=4.0, mode="nearest")
    ss_z[0] = 9.52
    ss_z[-1] = 6.52
    south_shore_pts = np.column_stack([ss_xy, ss_z])

    # Sweeping ramp linking Granville Bridge South (-1129.2, 555.8, z=12.0) down onto Granville Island entrance (-1160, 335, z=0.5)!
    gr_ramp_xy, gr_ramp_s = resample_polyline([(-1129.2, 555.8), (-1245.0, 505.0), (-1255.0, 390.0), (-1160.0, 335.0)], 8.0)
    gr_ramp_xy = smooth_xy(gr_ramp_xy, 1.8)
    tr = gr_ramp_s / float(gr_ramp_s[-1])
    z_gi_join = float(ss_z[int(np.argmin(np.hypot(ss_xy[:, 0] + 1160.0, ss_xy[:, 1] - 335.0)))])
    gr_ramp_z = z_gr_s * (1.0 - tr) + z_gi_join * tr
    gr_ramp_pts = np.column_stack([gr_ramp_xy, gr_ramp_z])

    add_ribbon(granville_pts, gr_s, 7.6, m_road, m_conc, m_yellow, m_white, m_metal, m_glow, road, pier_interval=10, seam_start_m=22.0, seam_end_m=10.0, is_double_yellow=True)
    add_ribbon(cambie_pts, cb_s, 7.4, m_road, m_conc, m_yellow, m_white, m_metal, m_glow, road, pier_interval=10, seam_start_m=22.0, seam_end_m=10.0, is_double_yellow=True)
    add_ribbon(south_shore_pts, ss_s, 6.4, m_road, m_conc, m_yellow, m_white, m_metal, m_glow, road, pier_interval=14, seam_start_m=12.0, seam_end_m=12.0, is_double_yellow=True)
    add_ribbon(gr_ramp_pts, gr_ramp_s, 5.8, m_road, m_conc, m_yellow, m_white, m_metal, m_glow, road, pier_interval=8, seam_start_m=10.0, seam_end_m=12.0, is_double_yellow=False)

    # Iconic Granville Island Public Market right on the waterfront north of the road (-941.6, 228.0, z=-2.8 m)!
    add_granville_island_market(-941.6, 218.0, -2.8, m_mkt_yellow, m_mkt_red, m_wood, m_conc, m_glow)

    meshes_map = {
        "GI29_Road": m_road,
        "GI29_Concrete": m_conc,
        "GI29_Yellow": m_yellow,
        "GI29_White": m_white,
        "GI29_Metal": m_metal,
        "GI29_Glow": m_glow,
        "GI29_Wood": m_wood,
        "GI29_MarketYellow": m_mkt_yellow,
        "GI29_MarketRed": m_mkt_red,
    }
    out_meshes = {k: m.to_dict() for k, m in meshes_map.items() if m.t}
    total_tris = sum(len(d["t"]) for d in out_meshes.values())
    total_verts = sum(len(d["v"]) for d in out_meshes.values())

    payload = {
        "meshes": out_meshes,
        "anchors": {
            "granville_island": [-941.6, 310.0, -2.8],
            "granville_bridge_crest": [round(float(granville_pts[len(granville_pts)//2, 0]), 1), round(float(granville_pts[len(granville_pts)//2, 1]), 1), round(float(granville_pts[len(granville_pts)//2, 2]), 2)],
            "cambie_bridge_crest": [round(float(cambie_pts[len(cambie_pts)//2, 0]), 1), round(float(cambie_pts[len(cambie_pts)//2, 1]), 1), round(float(cambie_pts[len(cambie_pts)//2, 2]), 2)],
        },
        "stats": {
            "actors": len(out_meshes),
            "verts": total_verts,
            "tris": total_tris,
            "granville_bridge_m": round(float(gr_s[-1]), 1),
            "cambie_bridge_m": round(float(cb_s[-1]), 1),
            "south_shore_m": round(float(ss_s[-1]), 1),
        },
    }
    out_path = HERE / "granville_island29.json"
    out_path.write_text(json.dumps(payload), encoding="utf8")
    print(f"Wrote {out_path} ({out_path.stat().st_size / 1e3:.1f} KB)")
    print("Stats:", payload["stats"])
    print("Anchors:", payload["anchors"])

    if args.merge_dt:
        dt_path = ROOT / "Content/Yaletown/Data/downtown.json"
        dt = json.loads(dt_path.read_text(encoding="utf8"))
        dt["lanes"] = [l for l in dt["lanes"] if not str(l.get("from", "")).startswith("gi_")]
        added = 0

        def emit_lanes(arr3: np.ndarray, prefix: str, sname: str, chunk: int = 12):
            nonlocal added
            for s_i in range(0, len(arr3) - 1, chunk):
                e_i = min(len(arr3) - 1, s_i + chunk)
                seg = arr3[s_i : e_i + 1]
                if len(seg) < 2:
                    continue
                dt["lanes"].append({
                    "from": f"gi_{prefix}_{s_i:03d}",
                    "to": f"gi_{prefix}_{e_i:03d}",
                    "street": sname,
                    "pts": [[round(float(p[0] * 100.0), 1), round(float(p[1] * 100.0), 1), round(float((p[2] + 0.06) * 100.0), 1)] for p in seg],
                    "speed_cms": 1550.0,
                    "signal_axis": 0,
                    "end_signal": False,
                })
                added += 1

        emit_lanes(granville_pts, "gb", "Granville Street Bridge")
        emit_lanes(cambie_pts, "cb", "Cambie Bridge")
        emit_lanes(south_shore_pts, "ss", "Granville Island & False Creek South")
        emit_lanes(gr_ramp_pts, "gr", "Granville Island Off-Ramp")
        dt_path.write_text(json.dumps(dt, separators=(",", ":")), encoding="utf8")
        print(f"Merged +{added} 3-Bridge Ring & Granville Island lanes into {dt_path} (total={len(dt['lanes'])})")


if __name__ == "__main__":
    main()
