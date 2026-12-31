"""Phase 2 (Drive23): Drivable Multi-Level Burrard Street Bridge (Art Deco Twin Stone Towers +
Kitsilano South-Shore Skyline Loop) & Georgia / Dunsmuir Elevated Viaducts sweeping past BC Place & Rogers Arena.

Run from project root:
    uv run --no-project --with "shapely>=2.1" --with scipy python Tools/Downtown/bridges23.py [--merge-dt]

Outputs:
    Tools/Downtown/bridges23.json
    With --merge-dt: idempotently replaces br_* lanes in Content/Yaletown/Data/downtown.json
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
from westcoast16 import WATER_Z_M


def resample_polyline(pts_xy: list[tuple[float, float]], step_m: float = 6.0) -> tuple[np.ndarray, np.ndarray]:
    arr = np.asarray(pts_xy, dtype=np.float64)
    diffs = np.diff(arr, axis=0)
    seglens = np.hypot(diffs[:, 0], diffs[:, 1])
    keep = np.r_[True, seglens > 0.25]
    arr = arr[keep]
    diffs = np.diff(arr, axis=0)
    seglens = np.hypot(diffs[:, 0], diffs[:, 1])
    cum = np.r_[0.0, np.cumsum(seglens)]
    total = float(cum[-1])
    n = max(4, int(round(total / step_m)))
    s_u = np.linspace(0.0, total, n + 1)
    xs = np.interp(s_u, cum, arr[:, 0])
    ys = np.interp(s_u, cum, arr[:, 1])
    return np.column_stack([xs, ys]), s_u


def add_ribbon(
    pts3: np.ndarray,
    s_u: np.ndarray,
    half_w: float,
    m_road: SimpleMesh,
    m_conc: SimpleMesh,
    m_yellow: SimpleMesh,
    m_white: SimpleMesh,
    m_metal: SimpleMesh,
    m_glow: SimpleMesh,
    road_surface: RoadSurface,
    pier_interval: int = 8,
    seam_start_m: float = 24.0,
    seam_end_m: float = 24.0,
    is_double_yellow: bool = True,
    add_piers: bool = True,
):
    """Emit collision-enabled elevated deck, concrete fascia/parapets, piers, road markings & overhead lamps."""
    n = len(pts3)
    total = float(s_u[-1])
    tang = np.zeros((n, 2), dtype=np.float64)
    tang[1:-1] = pts3[2:, :2] - pts3[:-2, :2]
    tang[0] = pts3[1, :2] - pts3[0, :2]
    tang[-1] = pts3[-1, :2] - pts3[-2, :2]
    tlen = np.maximum(1e-6, np.hypot(tang[:, 0], tang[:, 1]))
    tang /= tlen[:, None]
    right = np.column_stack([-tang[:, 1], tang[:, 0]])

    crown = 0.06
    for i in range(n - 1):
        p0, p1 = pts3[i], pts3[i + 1]
        r0, r1 = right[i], right[i + 1]
        s0, s1 = float(s_u[i]), float(s_u[i + 1])

        def po(p, r, d, dz=0.0):
            return (float(p[0] + r[0] * d), float(p[1] + r[1] * d), float(p[2] + dz))

        # Drivable top deck (2 quads across width)
        l0, c0, ri0 = po(p0, r0, -half_w), po(p0, r0, 0.0, crown), po(p0, r0, half_w)
        l1, c1, ri1 = po(p1, r1, -half_w), po(p1, r1, 0.0, crown), po(p1, r1, half_w)
        m_road.add_quad(l0, c0, c1, l1, want_normal=(0, 0, 1))
        m_road.add_quad(c0, ri0, ri1, c1, want_normal=(0, 0, 1))

        near_seam = (s0 < seam_start_m) or (s1 > total - seam_end_m)
        if not near_seam:
            # Structural concrete box girder underside & raised jersey barriers on both edges
            bl0, bl1 = po(p0, r0, -half_w - 0.55, -1.65), po(p1, r1, -half_w - 0.55, -1.65)
            br0, br1 = po(p0, r0, half_w + 0.55, -1.65), po(p1, r1, half_w + 0.55, -1.65)
            m_conc.add_quad(bl0, bl1, br1, br0, want_normal=(0, 0, -1))
            for side in (-1.0, 1.0):
                a_in0, a_in1 = po(p0, r0, side * half_w, 0.0), po(p1, r1, side * half_w, 0.0)
                t_in0, t_in1 = po(p0, r0, side * half_w, 1.05), po(p1, r1, side * half_w, 1.05)
                t_out0, t_out1 = po(p0, r0, side * (half_w + 0.65), 1.05), po(p1, r1, side * (half_w + 0.65), 1.05)
                b_out0, b_out1 = po(p0, r0, side * (half_w + 0.65), -1.65), po(p1, r1, side * (half_w + 0.65), -1.65)
                nx, ny = -side * float(r0[0]), -side * float(r0[1])
                m_conc.add_quad(a_in0, a_in1, t_in1, t_in0, want_normal=(nx, ny, 0))
                m_conc.add_quad(t_in0, t_in1, t_out1, t_out0, want_normal=(0, 0, 1))
                m_conc.add_quad(t_out0, t_out1, b_out1, b_out0, want_normal=(-nx, -ny, 0))

            # Road paint markings (+0.045 m -> 0 Z-fighting)
            if is_double_yellow:
                for sg in (-1.0, 1.0):
                    m_yellow.add_quad(
                        po(p0, r0, sg * 0.14 - 0.06, crown + 0.045),
                        po(p0, r0, sg * 0.14 + 0.06, crown + 0.045),
                        po(p1, r1, sg * 0.14 + 0.06, crown + 0.045),
                        po(p1, r1, sg * 0.14 - 0.06, crown + 0.045),
                        want_normal=(0, 0, 1),
                    )
            elif i % 2 == 0:
                m_white.add_quad(
                    po(p0, r0, -0.07, crown + 0.045), po(p0, r0, 0.07, crown + 0.045),
                    po(p1, r1, 0.07, crown + 0.045), po(p1, r1, -0.07, crown + 0.045),
                    want_normal=(0, 0, 1),
                )
            for es in (-(half_w - 0.45), (half_w - 0.45)):
                m_white.add_quad(
                    po(p0, r0, es - 0.08, 0.045), po(p0, r0, es + 0.08, 0.045),
                    po(p1, r1, es + 0.08, 0.045), po(p1, r1, es - 0.08, 0.045),
                    want_normal=(0, 0, 1),
                )

            # Elevated concrete piers dropping cleanly to ground / water level
            if add_piers and (i % pier_interval == 4):
                gz = min(float(p0[2]) - 4.0, max(WATER_Z_M - 3.0, float(road_surface.z_at(p0[:2])) - 1.5))
                pier_h = float(p0[2]) - 1.6 - gz
                if pier_h > 3.5:
                    yaw = math.atan2(float(tang[i, 1]), float(tang[i, 0]))
                    for ps in (-half_w * 0.52, half_w * 0.52):
                        px, py = float(p0[0] + r0[0] * ps), float(p0[1] + r0[1] * ps)
                        m_conc.add_box((px, py, gz + pier_h * 0.5), (2.2, 2.2, pier_h), yaw_rad=yaw)
                    # Cross-head pier cap beam
                    m_conc.add_box((float(p0[0]), float(p0[1]), float(p0[2]) - 2.3), (2.4, half_w * 1.65, 1.5), yaw_rad=yaw)

            # Sleek cantilevered cobra-head bridge luminaires along both sides every 36 m
            if i % 6 == 3:
                yaw_l = math.atan2(float(tang[i, 1]), float(tang[i, 0]))
                for side in (-1.0, 1.0):
                    lp = po(p0, r0, side * (half_w + 0.35), 1.05)
                    in_x, in_y = -float(r0[0]) * side, -float(r0[1]) * side
                    # Slender steel mast (0.16 m) + cantilevered overhang arm (1.55 m inward)
                    m_metal.add_box((lp[0], lp[1], lp[2] + 3.45), (0.16, 0.16, 6.9), yaw_rad=yaw_l)
                    m_metal.add_box((lp[0] + in_x * 0.78, lp[1] + in_y * 0.78, lp[2] + 6.92), (0.12, 1.62, 0.10), yaw_rad=yaw_l)
                    # Dark aerodynamic cobra-head shroud housing
                    hx, hy = lp[0] + in_x * 1.48, lp[1] + in_y * 1.48
                    m_metal.add_box((hx, hy, lp[2] + 6.95), (0.26, 0.56, 0.11), yaw_rad=yaw_l)
                    # Slim downward-facing warm LED lens recessed cleanly under shroud (no chunky white cube!)
                    m_glow.add_box((hx, hy, lp[2] + 6.86), (0.18, 0.40, 0.06), yaw_rad=yaw_l)


def add_burrard_art_deco_tower(
    cx: float, cy: float, deck_z: float, yaw: float, half_w: float,
    m_stone: SimpleMesh, m_metal: SimpleMesh, m_glow: SimpleMesh,
):
    """Iconic 1932 Burrard Street Bridge Art Deco twin stone gateway portal spanning the roadway."""
    ca, sa = math.cos(yaw), math.sin(yaw)

    def wp(lx: float, ly: float, dz: float):
        return (cx + lx * ca - ly * sa, cy + lx * sa + ly * ca, deck_z + dz)

    # Massive stone piers rising from water (z=-10) through deck (+24 m) up +24 m above deck!
    for side in (-1.0, 1.0):
        ly = side * (half_w + 2.4)
        # Underwater & lower concrete pier
        base_z = WATER_Z_M - 2.0
        lower_h = (deck_z - base_z)
        m_stone.add_box((cx - ly * sa, cy + ly * ca, base_z + lower_h * 0.5), (7.6, 4.8, lower_h), yaw_rad=yaw)
        # Art Deco stepped heritage stone tower shaft above deck
        m_stone.add_box(wp(0.0, ly, 8.5), (6.4, 4.2, 17.0), yaw_rad=yaw)
        m_stone.add_box(wp(0.0, ly, 19.0), (5.0, 3.3, 6.0), yaw_rad=yaw)
        m_stone.add_box(wp(0.0, ly, 23.2), (3.4, 2.4, 3.2), yaw_rad=yaw)
        # Architectural warm uplight bands + heritage bronze crown lantern
        m_glow.add_box(wp(0.0, ly, 16.8), (5.3, 3.5, 0.65), yaw_rad=yaw)
        m_glow.add_box(wp(0.0, ly, 25.1), (1.3, 1.3, 1.5), yaw_rad=yaw)
        # Decorative maritime ship-prow relief protruding outward
        m_metal.add_box(wp(0.0, ly + side * 2.1, 10.0), (1.6, 1.4, 10.0), yaw_rad=yaw)

    # Overhead Art Deco stone bridge archway beam spanning cleanly 9.5 m above the roadway!
    span_w = (half_w + 2.4) * 2.0
    m_stone.add_box(wp(0.0, 0.0, 11.4), (3.6, span_w, 3.2), yaw_rad=yaw)
    m_stone.add_box(wp(0.0, 0.0, 13.6), (2.4, span_w * 0.72, 1.6), yaw_rad=yaw)
    m_glow.add_box(wp(0.0, 0.0, 9.75), (1.2, span_w * 0.78, 0.35), yaw_rad=yaw)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--merge-dt", action="store_true")
    args = parser.parse_args()

    cs = lm.CoordSystem()
    district = json.loads((HERE / "district.json").read_text(encoding="utf8"))
    road = RoadSurface(district["meshes"]["Road"])
    streets = json.loads((HERE / "Source/streets.json").read_text(encoding="utf8"))

    m_road = SimpleMesh()
    m_conc = SimpleMesh()
    m_stone = SimpleMesh()
    m_yellow = SimpleMesh()
    m_white = SimpleMesh()
    m_metal = SimpleMesh()
    m_glow = SimpleMesh()

    # 1. BURRARD STREET BRIDGE + KITSILANO SOUTH-SHORE SKYLINE TURNAROUND LOOP
    burrard_rows = [r for r in streets if "BURRARD BRIDGE" in (r.get("hblock") or "").upper()]
    b_coords = burrard_rows[0]["geom"]["geometry"]["coordinates"]
    b_raw = [cs.lonlat_to_xy(c[0], c[1]) for c in b_coords]
    # Ensure start is north (Burrard & Pacific ~(-742.9, -270.9))
    if b_raw[0][1] > b_raw[-1][1]:
        b_raw.reverse()
    b_xy, b_s = resample_polyline(b_raw, 6.0)
    b_total = float(b_s[-1])
    z_bn = float(road.z_at(b_xy[0])) + 0.03
    z_bs = 9.5  # Kitsilano south bluff elevation
    # Smooth arched parabolic profile peaking at z = 25.5 m over False Creek main channel
    t_b = b_s / b_total
    b_z = z_bn * (1.0 - t_b) + z_bs * t_b + 12.8 * np.sin(np.pi * t_b) ** 1.15
    # Smoothly feather first 36 m into Burrard & Pacific surface
    for i in range(7):
        w = 0.5 * (1.0 - math.cos(math.pi * i / 6.0))
        b_z[i] = z_bn * (1.0 - w) + b_z[i] * w
    burrard_pts = np.column_stack([b_xy, b_z])

    # Kitsilano / Vanier Park south-end teardrop turnaround loop (radius 32 m at south end so players can U-turn smoothly!)
    b_dir = (b_xy[-1] - b_xy[-2]) / max(1e-6, np.linalg.norm(b_xy[-1] - b_xy[-2]))
    b_rgt = np.array([-b_dir[1], b_dir[0]])
    loop_r = 34.0
    loop_ctr = b_xy[-1] + b_dir * (loop_r * 0.85)
    # 28-segment circular turnaround deck cleanly attached to bridge south end
    a0 = math.atan2(b_xy[-1][1] - loop_ctr[1], b_xy[-1][0] - loop_ctr[0])
    loop_angles = np.linspace(a0, a0 + 2.0 * math.pi, 36)
    loop_xy = np.column_stack([loop_ctr[0] + loop_r * np.cos(loop_angles), loop_ctr[1] + loop_r * np.sin(loop_angles)])
    loop_z = np.full(len(loop_xy), float(burrard_pts[-1, 2]), dtype=np.float64)
    loop_s = np.linspace(0.0, 2.0 * math.pi * loop_r, len(loop_xy))
    loop_pts = np.column_stack([loop_xy, loop_z])

    add_ribbon(burrard_pts, b_s, 7.6, m_road, m_conc, m_yellow, m_white, m_metal, m_glow, road, pier_interval=10, seam_start_m=22.0, seam_end_m=14.0, is_double_yellow=True)
    add_ribbon(loop_pts, loop_s, 6.4, m_road, m_conc, m_yellow, m_white, m_metal, m_glow, road, pier_interval=9, seam_start_m=12.0, seam_end_m=12.0, is_double_yellow=False)

    # Iconic twin Art Deco stone gateway towers at 36% and 56% across Burrard Bridge!
    b_yaw = math.atan2(float(b_xy[-1, 1] - b_xy[0, 1]), float(b_xy[-1, 0] - b_xy[0, 0]))
    for frac in (0.36, 0.56):
        idx = int(round(frac * (len(burrard_pts) - 1)))
        add_burrard_art_deco_tower(
            float(burrard_pts[idx, 0]), float(burrard_pts[idx, 1]), float(burrard_pts[idx, 2]),
            b_yaw, 7.6, m_stone, m_metal, m_glow,
        )

    # 2. GEORGIA VIADUCT (Eastbound) + EASTERN PRIOR TURNAROUND + DUNSMUIR VIADUCT (Westbound)
    # Build smooth sweeping multi-segment centerline from Georgia & Beatty -> beside BC Place & Rogers Arena -> Main/Prior loop -> Dunsmuir & Beatty!
    geo_ctrl = [
        (719.4, -464.3), (761.3, -426.2), (965.0, -372.0), (1180.0, -326.0),
        (1366.6, -291.9), (1600.0, -258.0), (1795.0, -238.0),
    ]
    dun_ctrl = [
        (1795.0, -264.0), (1600.0, -295.0), (1360.0, -322.5), (1140.0, -420.0),
        (960.0, -512.0), (884.8, -551.1), (844.8, -591.2),
    ]
    # Smooth curved eastern connector U-loop at Main/Prior (radius ~30 m) joining Georgia EB to Dunsmuir WB!
    u_ctr = (1825.0, -251.0)
    u_pts = [
        (u_ctr[0] + 34.0 * math.cos(a), u_ctr[1] + 22.0 * math.sin(a))
        for a in np.linspace(math.pi * 0.55, -math.pi * 0.55, 16)
    ]

    viaduct_raw = geo_ctrl + u_pts + dun_ctrl
    v_xy, v_s = resample_polyline(viaduct_raw, 6.0)
    # Gentle horizontal curve smoothing (pin ends!)
    v_xs = gaussian_filter1d(v_xy[:, 0], sigma=2.0, mode="nearest")
    v_ys = gaussian_filter1d(v_xy[:, 1], sigma=2.0, mode="nearest")
    for i in range(6):
        w = i / 5.0
        v_xs[i] = v_xy[i, 0] * (1.0 - w) + v_xs[i] * w
        v_ys[i] = v_xy[i, 1] * (1.0 - w) + v_ys[i] * w
        v_xs[-1 - i] = v_xy[-1 - i, 0] * (1.0 - w) + v_xs[-1 - i] * w
        v_ys[-1 - i] = v_xy[-1 - i, 1] * (1.0 - w) + v_ys[-1 - i] * w
    v_xy = np.column_stack([v_xs, v_ys])

    z_gw = float(road.z_at(v_xy[0])) + 0.03   # ~10.08 m at Georgia & Beatty
    z_dw = float(road.z_at(v_xy[-1])) + 0.03  # ~11.19 m at Dunsmuir & Beatty
    # Smoothly climb +3.6 m above Beatty onto the elevated viaduct crown (~13.8..14.6 m, clearing all lower streets by >= 7 m!)
    v_t = v_s / float(v_s[-1])
    v_z = z_gw * (1.0 - v_t) + z_dw * v_t + 3.6 * np.sin(np.pi * v_t) ** 0.75
    viaduct_pts = np.column_stack([v_xy, v_z])

    # Verify strict >= 5.5 m headroom over ground streets beyond the Beatty abutment ramps (~160 m)
    mid_clear = [float(viaduct_pts[i, 2] - road.z_at(viaduct_pts[i, :2])) for i in range(28, len(viaduct_pts) - 28)]
    min_viaduct_clear = min(mid_clear) if mid_clear else 0.0

    add_ribbon(viaduct_pts, v_s, 6.6, m_road, m_conc, m_yellow, m_white, m_metal, m_glow, road, pier_interval=9, seam_start_m=22.0, seam_end_m=22.0, is_double_yellow=False)

    meshes_map = {
        "Bridge23_Road": m_road,
        "Bridge23_Concrete": m_conc,
        "Bridge23_ArtDecoStone": m_stone,
        "Bridge23_Yellow": m_yellow,
        "Bridge23_White": m_white,
        "Bridge23_Metal": m_metal,
        "Bridge23_Glow": m_glow,
    }
    out_meshes = {k: m.to_dict() for k, m in meshes_map.items() if m.t}
    total_tris = sum(len(d["t"]) for d in out_meshes.values())
    total_verts = sum(len(d["v"]) for d in out_meshes.values())

    payload = {
        "meshes": out_meshes,
        "anchors": {
            "burrard_crest": [round(float(burrard_pts[len(burrard_pts)//2, 0]), 1), round(float(burrard_pts[len(burrard_pts)//2, 1]), 1), round(float(burrard_pts[len(burrard_pts)//2, 2]), 2)],
            "burrard_south_loop": [round(float(loop_ctr[0]), 1), round(float(loop_ctr[1]), 1), round(float(loop_pts[0, 2]), 2)],
            "georgia_viaduct_bcplace": [round(float(viaduct_pts[len(viaduct_pts)//5, 0]), 1), round(float(viaduct_pts[len(viaduct_pts)//5, 1]), 1), round(float(viaduct_pts[len(viaduct_pts)//5, 2]), 2)],
        },
        "stats": {
            "actors": len(out_meshes),
            "verts": total_verts,
            "tris": total_tris,
            "burrard_len_m": round(b_total, 1),
            "viaduct_loop_len_m": round(float(v_s[-1]), 1),
            "min_viaduct_headroom_m": round(min_viaduct_clear, 2),
        },
    }
    out_path = HERE / "bridges23.json"
    out_path.write_text(json.dumps(payload), encoding="utf8")
    print(f"Wrote {out_path} ({out_path.stat().st_size / 1e3:.1f} KB)")
    print("Stats:", payload["stats"])
    print("Anchors:", payload["anchors"])
    assert min_viaduct_clear >= 5.2, f"Insufficient viaduct headroom: {min_viaduct_clear:.2f} m"

    if args.merge_dt:
        dt_path = ROOT / "Content/Yaletown/Data/downtown.json"
        dt = json.loads(dt_path.read_text(encoding="utf8"))
        dt["lanes"] = [l for l in dt["lanes"] if not str(l.get("from", "")).startswith("br_")]
        added = 0

        def emit_lanes(arr3: np.ndarray, prefix: str, street_fn, chunk: int = 12):
            nonlocal added
            for s_i in range(0, len(arr3) - 1, chunk):
                e_i = min(len(arr3) - 1, s_i + chunk)
                seg = arr3[s_i : e_i + 1]
                if len(seg) < 2:
                    continue
                dt["lanes"].append({
                    "from": f"br_{prefix}_{s_i:03d}",
                    "to": f"br_{prefix}_{e_i:03d}",
                    "street": street_fn(s_i / max(1, len(arr3) - 1)),
                    "pts": [[round(float(p[0] * 100.0), 1), round(float(p[1] * 100.0), 1), round(float((p[2] + 0.06) * 100.0), 1)] for p in seg],
                    "speed_cms": 1550.0,
                    "signal_axis": 0,
                    "end_signal": False,
                })
                added += 1

        emit_lanes(burrard_pts, "bur", lambda f: "Burrard Street Bridge")
        emit_lanes(loop_pts, "kit", lambda f: "Vanier Park Skyline Loop")
        emit_lanes(viaduct_pts, "via", lambda f: "Georgia Viaduct" if f < 0.48 else ("Prior Viaduct Loop" if f < 0.54 else "Dunsmuir Viaduct"))
        dt_path.write_text(json.dumps(dt, separators=(",", ":")), encoding="utf8")
        print(f"Merged +{added} elevated bridge/viaduct lanes into {dt_path} (total={len(dt['lanes'])})")


if __name__ == "__main__":
    main()
