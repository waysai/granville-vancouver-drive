"""Phase 1 (Drive22): Drivable 9.1 km Stanley Park Drive Coastal Loop, 1 m HRDEM LiDAR elevations,
Brockton Point Lighthouse, Prospect Point Overlook, Siwash Rock & 520 road-cleared Old-Growth Conifers.

Run from project root:
    uv run --no-project --with "shapely>=2.1" --with rasterio --with scipy --with pyproj python Tools/Downtown/stanley22.py

Outputs:
    Tools/Downtown/stanley22.json
    Updates Content/Yaletown/Data/downtown.json (idempotent: replaces only sp_* lanes + stanley_route)
"""

from __future__ import annotations

from collections import defaultdict
import heapq
import json
import math
from pathlib import Path
import random
import sys

import numpy as np
from pyproj import Transformer
import rasterio
from scipy.ndimage import gaussian_filter1d, map_coordinates
from scipy.spatial import cKDTree

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import landmarks11 as lm
from skyline15 import SimpleMesh
from street_ground12 import RoadSurface, build_road_kd
from westcoast16 import WATER_Z_M, add_conifer

DATUM_M = 8.21546


def build_stanley_centerline(cs: lm.CoordSystem, road: RoadSurface):
    osm = json.loads((HERE / "Source/stanley_osm.json").read_text(encoding="utf8"))
    nodes = {e["id"]: (e["lat"], e["lon"]) for e in osm["elements"] if e["type"] == "node"}
    adj: dict[int, list[tuple[int, float, str]]] = defaultdict(list)
    for e in osm["elements"]:
        if e["type"] != "way":
            continue
        name = e.get("tags", {}).get("name", "")
        ns = e["nodes"]
        for i in range(len(ns) - 1):
            a, b = ns[i], ns[i + 1]
            if a in nodes and b in nodes:
                pa, pb = cs.latlon_to_xy(*nodes[a]), cs.latlon_to_xy(*nodes[b])
                d = math.hypot(pb[0] - pa[0], pb[1] - pa[1])
                adj[a].append((b, d, name))
                adj[b].append((a, d, name))

    def nearest_node(tx: float, ty: float, name_filter: str | None = None) -> int:
        best = (1e18, -1)
        for nid, edges in adj.items():
            if name_filter and not any(e[2] == name_filter for e in edges):
                continue
            x, y = cs.latlon_to_xy(*nodes[nid])
            d = math.hypot(x - tx, y - ty)
            if d < best[0]:
                best = (d, nid)
        return best[1]

    def dijkstra(src: int, dst: int) -> list[tuple[float, float]]:
        pq = [(0.0, src)]
        dist = {src: 0.0}
        prev: dict[int, int] = {}
        while pq:
            c, u = heapq.heappop(pq)
            if c > dist.get(u, 1e18):
                continue
            if u == dst:
                break
            for v, d, nm in adj[u]:
                w = d * (1.0 if nm == "Stanley Park Drive" else (1.4 if nm == "" else 3.0))
                nc = c + w
                if nc < dist.get(v, 1e18):
                    dist[v] = nc
                    prev[v] = u
                    heapq.heappush(pq, (nc, v))
        assert dst in prev, f"Disconnected Stanley Park leg {src}->{dst}"
        out = []
        cur = dst
        while cur != src:
            out.append(cs.latlon_to_xy(*nodes[cur]))
            cur = prev[cur]
        out.append(cs.latlon_to_xy(*nodes[src]))
        out.reverse()
        return out

    # Downtown seam anchors: W Georgia & Chilco (-1057.5, -2220.9) and Beach Ave (-1703.8, -1757.7)
    n_geo = nearest_node(-1057.5, -2220.9)
    n_brk = nearest_node(370.0, -2950.0, "Stanley Park Drive")
    n_pp = nearest_node(-1250.0, -4150.0, "Stanley Park Drive")
    n_2nd = nearest_node(-2400.0, -2750.0, "Stanley Park Drive")
    n_bch = nearest_node(-1703.8, -1757.7)

    raw_pts: list[tuple[float, float]] = [(-1057.5, -2220.9)]
    for a, b in [(n_geo, n_brk), (n_brk, n_pp), (n_pp, n_2nd), (n_2nd, n_bch)]:
        leg = dijkstra(a, b)
        for p in leg:
            if math.hypot(p[0] - raw_pts[-1][0], p[1] - raw_pts[-1][1]) > 1.0:
                raw_pts.append(p)
    if math.hypot(-1703.8 - raw_pts[-1][0], -1757.7 - raw_pts[-1][1]) > 0.5:
        raw_pts.append((-1703.8, -1757.7))

    # Resample uniformly every 6.0 m
    arr = np.asarray(raw_pts, dtype=np.float64)
    diffs = np.diff(arr, axis=0)
    seglens = np.hypot(diffs[:, 0], diffs[:, 1])
    cum = np.r_[0.0, np.cumsum(seglens)]
    total_len = float(cum[-1])
    n_steps = int(round(total_len / 6.0))
    s_u = np.linspace(0.0, total_len, n_steps + 1)
    xs = np.interp(s_u, cum, arr[:, 0])
    ys = np.interp(s_u, cum, arr[:, 1])
    # Gentle horizontal curve smoothing (keep exact endpoints pinned!)
    xs_s = gaussian_filter1d(xs, sigma=1.4, mode="nearest")
    ys_s = gaussian_filter1d(ys, sigma=1.4, mode="nearest")
    # Pin first and last 3 stations smoothly to exact DT endpoints
    for i in range(6):
        w = i / 5.0
        xs_s[i] = xs[i] * (1.0 - w) + xs_s[i] * w
        ys_s[i] = ys[i] * (1.0 - w) + ys_s[i] * w
        xs_s[-1 - i] = xs[-1 - i] * (1.0 - w) + xs_s[-1 - i] * w
        ys_s[-1 - i] = ys[-1 - i] * (1.0 - w) + ys_s[-1 - i] * w

    # Sample 1 m HRDEM LiDAR elevations along the Stanley Park loop
    with rasterio.open(HERE / "Source/dtm_stanley.tif") as src:
        dtm = src.read(1)
        crs_tf = Transformer.from_crs(4326, src.crs, always_xy=True)
        inv = ~src.transform

    def sample_lidar_xy(px: np.ndarray, py: np.ndarray) -> np.ndarray:
        lons = cs.lon0 + px / cs.east
        lats = cs.lat0 - py / cs.south
        ux, vy = crs_tf.transform(lons, lats)
        col, row = inv * (ux, vy)
        vals = map_coordinates(dtm, [row - 0.5, col - 0.5], order=1, mode="nearest")
        valid = vals > -500.0
        out = np.where(valid, vals - DATUM_M, -4.5)
        return np.clip(out, -5.2, 72.0)

    z_raw = sample_lidar_xy(xs_s, ys_s)
    z_smooth = gaussian_filter1d(z_raw, sigma=4.5, mode="nearest")

    # Clamp longitudinal grade <= 10.5% so Chaos suspension & camera feel buttery-smooth
    ds = total_len / n_steps
    max_dz = 0.105 * ds
    for _ in range(40):
        dz = np.diff(z_smooth)
        bad = np.abs(dz) > max_dz
        if not np.any(bad):
            break
        excess = dz - np.clip(dz, -max_dz, max_dz)
        z_smooth[:-1] += excess * 0.45
        z_smooth[1:] -= excess * 0.45

    # Exact seamless elevation match into existing Downtown road surface at BOTH ends!
    z_start_dt = float(road.z_at(np.array([xs_s[0], ys_s[0]]))) + 0.03
    z_end_dt = float(road.z_at(np.array([xs_s[-1], ys_s[-1]]))) + 0.03
    blend_n = 14
    for i in range(blend_n):
        t = 0.5 * (1.0 - math.cos(math.pi * i / (blend_n - 1)))
        z_smooth[i] = z_start_dt * (1.0 - t) + z_smooth[i] * t
        z_smooth[-1 - i] = z_end_dt * (1.0 - t) + z_smooth[-1 - i] * t

    max_grade = float(np.max(np.abs(np.diff(z_smooth)) / ds))
    max_bump = float(np.max(np.abs(np.diff(np.diff(z_smooth) / ds)) / ds))
    return np.column_stack([xs_s, ys_s, z_smooth]), s_u, sample_lidar_xy, max_grade, max_bump


def add_lighthouse(cx: float, cy: float, gz: float, m_white: SimpleMesh, m_red: SimpleMesh, m_dark: SimpleMesh, m_glow: SimpleMesh):
    """Brockton Point Lighthouse (49.3005 N, -123.1172 W): white octagonal tower, iconic red stripe, lantern dome."""
    # Rocky seawall plinth
    m_dark.add_box((cx, cy, gz - 0.8), (11.5, 11.5, 3.0))
    m_white.add_box((cx, cy, gz + 1.0), (8.2, 8.2, 0.9))
    sides = 8
    # Tower tiers: white lower, iconic red middle band, white upper
    tiers = [
        (gz + 1.4, gz + 5.6, 2.35, 2.05, m_white),
        (gz + 5.6, gz + 8.6, 2.05, 1.85, m_red),
        (gz + 8.6, gz + 11.4, 1.85, 1.68, m_white),
    ]
    for z0, z1, r0, r1, mesh in tiers:
        for i in range(sides):
            a0 = 2.0 * math.pi * i / sides
            a1 = 2.0 * math.pi * (i + 1) / sides
            p0 = (cx + r0 * math.cos(a0), cy + r0 * math.sin(a0), z0)
            p1 = (cx + r0 * math.cos(a1), cy + r0 * math.sin(a1), z0)
            p2 = (cx + r1 * math.cos(a1), cy + r1 * math.sin(a1), z1)
            p3 = (cx + r1 * math.cos(a0), cy + r1 * math.sin(a0), z1)
            mid = (math.cos(0.5 * (a0 + a1)), math.sin(0.5 * (a0 + a1)), 0.0)
            mesh.add_quad(p0, p1, p2, p3, want_normal=mid)
    # Iron gallery deck, glowing lantern room, and dark cupola dome
    m_dark.add_box((cx, cy, gz + 11.65), (4.2, 4.2, 0.45))
    m_glow.add_box((cx, cy, gz + 12.85), (2.2, 2.2, 1.95))
    m_dark.add_box((cx, cy, gz + 14.15), (2.7, 2.7, 0.75))
    m_dark.add_box((cx, cy, gz + 14.95), (1.3, 1.3, 0.95))


def add_prospect_point_pavilion(cx: float, cy: float, gz: float, yaw: float, m_stone: SimpleMesh, m_timber: SimpleMesh, m_glow: SimpleMesh):
    """Prospect Point cliffside overlook terrace & rustic timber cafe overlooking Lions Gate Bridge."""
    ca, sa = math.cos(yaw), math.sin(yaw)

    def wp(lx: float, ly: float, dz: float):
        return (cx + lx * ca - ly * sa, cy + lx * sa + ly * ca, gz + dz)

    # Stone overlook terrace deck & low parapet wall
    m_stone.add_box(wp(0.0, 0.0, -1.6), (26.0, 14.0, 3.6), yaw_rad=yaw)
    m_stone.add_box(wp(0.0, 6.6, 0.75), (26.0, 0.75, 1.1), yaw_rad=yaw)
    # Rustic Stanley Park timber pavilion & peaked roof
    m_timber.add_box(wp(-4.0, -2.5, 2.4), (16.0, 7.5, 4.4), yaw_rad=yaw)
    m_timber.add_box(wp(-4.0, -2.5, 5.2), (18.4, 9.6, 1.3), yaw_rad=yaw)
    # Warm glowing cafe windows & overlook lanterns
    m_glow.add_box(wp(-4.0, 1.35, 2.3), (12.8, 0.25, 2.2), yaw_rad=yaw)
    for lx in (-10.5, -3.5, 3.5, 10.5):
        m_timber.add_box(wp(lx, 6.5, 2.4), (0.24, 0.24, 3.2), yaw_rad=yaw)
        m_glow.add_box(wp(lx, 6.5, 4.1), (0.55, 0.55, 0.55), yaw_rad=yaw)


def add_siwash_rock(cx: float, cy: float, m_stone: SimpleMesh, m_trunk: SimpleMesh, m_conifer: SimpleMesh):
    """Iconic Siwash Rock offshore basalt sea stack crowned with a lone Douglas fir."""
    m_stone.add_box((cx, cy, WATER_Z_M + 6.5), (14.0, 12.5, 15.0), yaw_rad=0.4)
    m_stone.add_box((cx + 1.0, cy - 0.8, WATER_Z_M + 14.8), (10.5, 9.5, 7.5), yaw_rad=-0.2)
    add_conifer(m_trunk, m_conifer, cx + 0.5, cy - 0.5, WATER_Z_M + 18.0, 10.5, 3.2)


def main():
    cs = lm.CoordSystem()
    district = json.loads((HERE / "district.json").read_text(encoding="utf8"))
    road = RoadSurface(district["meshes"]["Road"])
    routes = json.loads((HERE / "routes.json").read_text(encoding="utf8"))
    dt_road_tree, _ = build_road_kd(routes)

    pts, s_u, sample_lidar_xy, max_grade, max_bump = build_stanley_centerline(cs, road)
    n = len(pts)
    total_len = float(s_u[-1])
    print(f"Stanley Park centerline: {n} pts, {total_len:.1f} m, z=[{pts[:,2].min():.2f}, {pts[:,2].max():.2f}] m, max_grade={max_grade*100:.2f}%, max_bump={max_bump*100:.3f}%/m")

    # Compute smooth tangents & right-hand perpendicular normals (+right looking along forward travel)
    tang = np.zeros((n, 2), dtype=np.float64)
    tang[1:-1] = pts[2:, :2] - pts[:-2, :2]
    tang[0] = pts[1, :2] - pts[0, :2]
    tang[-1] = pts[-1, :2] - pts[-2, :2]
    tlen = np.maximum(1e-6, np.hypot(tang[:, 0], tang[:, 1]))
    tang /= tlen[:, None]
    # In UE left-handed XY (X=East, Y=South): right of (tx, ty) is (-ty, tx)
    right = np.column_stack([-tang[:, 1], tang[:, 0]])

    m_road = SimpleMesh()
    m_terrain = SimpleMesh()
    m_rail = SimpleMesh()
    m_yellow = SimpleMesh()
    m_white = SimpleMesh()
    m_lamp_metal = SimpleMesh()
    m_lamp_glow = SimpleMesh()
    m_stone = SimpleMesh()
    m_timber = SimpleMesh()
    m_white_lm = SimpleMesh()
    m_red_lm = SimpleMesh()

    # 4 spatial conifer chunks so distant forest quadrants cull cleanly!
    conifer_trunks = [SimpleMesh() for _ in range(4)]
    conifer_crowns = [SimpleMesh() for _ in range(4)]

    half_w = 5.4  # 10.8 m drivable 2-lane coastal roadway!
    crown = 0.08  # gentle 8 cm road crown for realistic drainage/specular sheen
    curb_w = 0.65
    curb_h = 0.22

    # 1. Build continuous collision-enabled Stanley Park Drive asphalt ribbon + terrain embankments + guardrails + markings
    for i in range(n - 1):
        p0, p1 = pts[i], pts[i + 1]
        r0, r1 = right[i], right[i + 1]
        s0, s1 = float(s_u[i]), float(s_u[i + 1])

        def pt_off(p, r, d, dz=0.0):
            return (float(p[0] + r[0] * d), float(p[1] + r[1] * d), float(p[2] + dz))

        # Road surface (2 quads across width for smooth crown)
        l0, c0, ri0 = pt_off(p0, r0, -half_w, 0.0), pt_off(p0, r0, 0.0, crown), pt_off(p0, r0, half_w, 0.0)
        l1, c1, ri1 = pt_off(p1, r1, -half_w, 0.0), pt_off(p1, r1, 0.0, crown), pt_off(p1, r1, half_w, 0.0)
        m_road.add_quad(l0, c0, c1, l1, want_normal=(0, 0, 1))
        m_road.add_quad(c0, ri0, ri1, c1, want_normal=(0, 0, 1))

        # Gentle sloped asphalt shoulder lips so tires never snag an edge
        sl0, sl1 = pt_off(p0, r0, -(half_w + 1.1), -0.18), pt_off(p1, r1, -(half_w + 1.1), -0.18)
        sr0, sr1 = pt_off(p0, r0, (half_w + 1.1), -0.18), pt_off(p1, r1, (half_w + 1.1), -0.18)
        m_road.add_quad(sl0, l0, l1, sl1, want_normal=(0, 0, 1))
        m_road.add_quad(ri0, sr0, sr1, ri1, want_normal=(0, 0, 1))

        # Skip embankment/guardrails right at the Downtown seam ends (first/last 42 m) so nothing clips W Georgia or Beach Ave!
        near_seam = (s0 < 42.0) or (s1 > total_len - 42.0)
        if not near_seam:
            # Left shoulder = interior forest bank; Right shoulder = coastal seawall/cliff slope down toward water
            in0 = pt_off(p0, r0, -(half_w + 16.0), 3.6)
            in1 = pt_off(p1, r1, -(half_w + 16.0), 3.6)
            m_terrain.add_quad(in0, sl0, sl1, in1, want_normal=(0, 0, 1))

            out0 = pt_off(p0, r0, (half_w + 14.0), max(WATER_Z_M - 1.2, float(p0[2]) - 6.5) - float(p0[2]))
            out1 = pt_off(p1, r1, (half_w + 14.0), max(WATER_Z_M - 1.2, float(p1[2]) - 6.5) - float(p1[2]))
            m_terrain.add_quad(sr0, out0, out1, sr1, want_normal=(0, 0, 1))

            # Coastal guardrail / stone seawall parapet along right (ocean-side) edge
            g_in0, g_in1 = pt_off(p0, r0, half_w + 0.55, 0.0), pt_off(p1, r1, half_w + 0.55, 0.0)
            g_top0, g_top1 = pt_off(p0, r0, half_w + 0.55, 0.72), pt_off(p1, r1, half_w + 0.55, 0.72)
            g_out0, g_out1 = pt_off(p0, r0, half_w + 0.95, 0.72), pt_off(p1, r1, half_w + 0.95, 0.72)
            m_rail.add_quad(g_in0, g_in1, g_top1, g_top0, want_normal=(-float(r0[0]), -float(r0[1]), 0.0))
            m_rail.add_quad(g_top0, g_top1, g_out1, g_out0, want_normal=(0, 0, 1))

            # Wet double-yellow centerline + white coastal edge fog lines (+0.04 m above crown -> 0 Z-fighting!)
            for sign in (-1.0, 1.0):
                ya0 = pt_off(p0, r0, sign * 0.14 - 0.06, crown + 0.045)
                yb0 = pt_off(p0, r0, sign * 0.14 + 0.06, crown + 0.045)
                ya1 = pt_off(p1, r1, sign * 0.14 - 0.06, crown + 0.045)
                yb1 = pt_off(p1, r1, sign * 0.14 + 0.06, crown + 0.045)
                m_yellow.add_quad(ya0, yb0, yb1, ya1, want_normal=(0, 0, 1))
            for edge_s in (-(half_w - 0.45), (half_w - 0.45)):
                wa0 = pt_off(p0, r0, edge_s - 0.08, 0.045)
                wb0 = pt_off(p0, r0, edge_s + 0.08, 0.045)
                wa1 = pt_off(p1, r1, edge_s - 0.08, 0.045)
                wb1 = pt_off(p1, r1, edge_s + 0.08, 0.045)
                m_white.add_quad(wa0, wb0, wb1, wa1, want_normal=(0, 0, 1))

            # Refined heritage Stanley Park lamp posts every 48 m along the inner forest side
            if i % 8 == 4:
                lp = pt_off(p0, r0, -(half_w + 1.35), 0.0)
                in_x, in_y = float(r0[0]), float(r0[1])
                m_lamp_metal.add_box((lp[0], lp[1], lp[2] + 2.55), (0.14, 0.14, 5.1))
                m_lamp_metal.add_box((lp[0] + in_x * 0.42, lp[1] + in_y * 0.42, lp[2] + 5.05), (0.10, 0.92, 0.08))
                hx, hy = lp[0] + in_x * 0.80, lp[1] + in_y * 0.80
                m_lamp_metal.add_box((hx, hy, lp[2] + 5.14), (0.34, 0.34, 0.10))
                m_lamp_glow.add_box((hx, hy, lp[2] + 4.96), (0.22, 0.22, 0.24))

    # 2. Surveyed Stanley Park Landmarks
    # Brockton Point Lighthouse (49.3005, -123.1172)
    bx, by = cs.latlon_to_xy(49.3005, -123.1172)
    bz = float(sample_lidar_xy(np.array([bx]), np.array([by]))[0])
    add_lighthouse(bx, by, max(-4.8, bz), m_white_lm, m_red_lm, m_lamp_metal, m_lamp_glow)

    # Prospect Point Overlook Terrace & Cafe (surveyed 49.3135, -123.1422 right beside Lions Gate Bridge!)
    pp_tgt = cs.latlon_to_xy(49.3135, -123.1422)
    pp_idx = int(np.argmin(np.hypot(pts[:, 0] - pp_tgt[0], pts[:, 1] - pp_tgt[1])))
    pp_xy = pts[pp_idx, :2] + right[pp_idx] * 22.0
    pp_yaw = math.atan2(float(tang[pp_idx, 1]), float(tang[pp_idx, 0]))
    add_prospect_point_pavilion(float(pp_xy[0]), float(pp_xy[1]), float(pts[pp_idx, 2]) - 0.2, pp_yaw, m_stone, m_timber, m_lamp_glow)

    # Siwash Rock offshore sea stack (49.3086, -123.1558)
    srx, sry = cs.latlon_to_xy(49.3086, -123.1558)
    add_siwash_rock(srx, sry, m_stone, conifer_trunks[3], conifer_crowns[3])

    # 3. Road-Cleared Stanley Park Interior Forest Hillside + 520 Old-Growth Conifers!
    sp_tree = cKDTree(pts[:, :2])
    llx, lly = cs.latlon_to_xy(49.2953, -123.1445)

    # Interior peninsula ground cap (only where strictly >= 16 m inside Stanley Park away from roads & Lost Lagoon!)
    gx = np.linspace(-2520.0, 220.0, 26)
    gy = np.linspace(-4160.0, -1980.0, 24)
    # Build polygon of Stanley Park loop so interior terrain stays strictly inside the park peninsula
    import shapely as sh
    sp_poly = sh.Polygon(pts[:, :2]).buffer(-6.0)
    for ix in range(len(gx) - 1):
        for iy in range(len(gy) - 1):
            x0, x1 = float(gx[ix]), float(gx[ix + 1])
            y0, y1 = float(gy[iy]), float(gy[iy + 1])
            cx, cy = 0.5 * (x0 + x1), 0.5 * (y0 + y1)
            if not sp_poly.contains(sh.Point(cx, cy)):
                continue
            if ((cx - llx) / 285.0) ** 2 + ((cy - lly) / 168.0) ** 2 < 1.0:
                continue
            corners = np.array([[x0, y0], [x1, y0], [x1, y1], [x0, y1]])
            if float(sp_tree.query(corners, k=1)[0].min()) < 10.0:
                continue
            if float(dt_road_tree.query(corners, k=1)[0].min()) < 16.0:
                continue
            zs = sample_lidar_xy(corners[:, 0], corners[:, 1]) - 0.6
            m_terrain.add_quad(
                (x0, y0, float(zs[0])), (x1, y0, float(zs[1])),
                (x1, y1, float(zs[2])), (x0, y1, float(zs[3])),
                want_normal=(0, 0, 1),
            )

    # 520 Towering Douglas Fir & Western Red Cedar Conifers strictly >= 12.5 m from every road!
    rng = random.Random(22026)
    conifer_count = 0
    # 300 lining both sides of Stanley Park Drive for immersive rainforest corridor feel
    for idx in range(12, n - 12, 3):
        if conifer_count >= 300:
            break
        for side in (-1.0, 1.0):
            dist_off = rng.uniform(13.5, 36.0)
            tx = float(pts[idx, 0] + right[idx, 0] * side * dist_off)
            ty = float(pts[idx, 1] + right[idx, 1] * side * dist_off)
            if not sp_poly.contains(sh.Point(tx, ty)) and side > 0:
                continue
            if ((tx - llx) / 275.0) ** 2 + ((ty - lly) / 160.0) ** 2 < 1.0:
                continue
            r_tree = rng.uniform(4.4, 8.2)
            if float(sp_tree.query([tx, ty], k=1)[0]) < r_tree + 8.5:
                continue
            if float(dt_road_tree.query([tx, ty], k=1)[0]) < r_tree + 10.0:
                continue
            gz = float(sample_lidar_xy(np.array([tx]), np.array([ty]))[0])
            if gz < -5.8:
                continue
            q = (0 if tx > -1150 else 1) + (0 if ty > -3100 else 2)
            add_conifer(conifer_trunks[q], conifer_crowns[q], tx, ty, gz - 0.5, rng.uniform(22.0, 42.0), r_tree)
            conifer_count += 1

    # 220 interior Stanley Park ridge conifers filling the skyline behind Lost Lagoon & Prospect Point
    for _ in range(900):
        if conifer_count >= 520:
            break
        tx = rng.uniform(-2460.0, 180.0)
        ty = rng.uniform(-4120.0, -2060.0)
        if not sp_poly.contains(sh.Point(tx, ty)):
            continue
        if ((tx - llx) / 280.0) ** 2 + ((ty - lly) / 165.0) ** 2 < 1.0:
            continue
        r_tree = rng.uniform(5.0, 9.0)
        if float(sp_tree.query([tx, ty], k=1)[0]) < r_tree + 8.5 or float(dt_road_tree.query([tx, ty], k=1)[0]) < r_tree + 10.0:
            continue
        gz = float(sample_lidar_xy(np.array([tx]), np.array([ty]))[0])
        if gz < -5.5:
            continue
        q = (0 if tx > -1150 else 1) + (0 if ty > -3100 else 2)
        add_conifer(conifer_trunks[q], conifer_crowns[q], tx, ty, gz - 0.5, rng.uniform(24.0, 46.0), r_tree)
        conifer_count += 1

    # Audit zero road encroachments on all non-road Stanley Park meshes!
    meshes_map = {
        "Stanley_Road": m_road,
        "Stanley_Terrain": m_terrain,
        "Stanley_Rail": m_rail,
        "Stanley_Yellow": m_yellow,
        "Stanley_White": m_white,
        "Stanley_LampMetal": m_lamp_metal,
        "Stanley_LampGlow": m_lamp_glow,
        "Stanley_Stone": m_stone,
        "Stanley_Timber": m_timber,
        "Lighthouse_White": m_white_lm,
        "Lighthouse_Red": m_red_lm,
    }
    for q in range(4):
        meshes_map[f"Stanley_Trunk_Q{q}"] = conifer_trunks[q]
        meshes_map[f"Stanley_Conifer_Q{q}"] = conifer_crowns[q]

    out_meshes = {k: m.to_dict() for k, m in meshes_map.items() if m.t}
    encroach = 0
    for k, d in out_meshes.items():
        if k in ("Stanley_Road", "Stanley_Yellow", "Stanley_White", "Stanley_Rail", "Stanley_Terrain", "Stanley_LampMetal", "Stanley_LampGlow"):
            continue
        vs = np.asarray(d["v"], dtype=np.float64) / 100.0
        # Check car-height clearance against Stanley Park Drive centerline (road half-width = 5.4 m)
        d_sp = sp_tree.query(vs[:, :2], k=1)[0]
        d_dt = dt_road_tree.query(vs[:, :2], k=1)[0]
        encroach += int(((d_sp < 6.2) | (d_dt < 5.0)).sum())

    total_tris = sum(len(d["t"]) for d in out_meshes.values())
    total_verts = sum(len(d["v"]) for d in out_meshes.values())
    payload = {
        "meshes": out_meshes,
        "landmarks_xy": {
            "brockton_point": [round(bx, 1), round(by, 1), round(max(-4.8, bz), 2)],
            "prospect_point": [round(float(pts[pp_idx, 0]), 1), round(float(pts[pp_idx, 1]), 1), round(float(pts[pp_idx, 2]), 2)],
            "second_beach": [round(float(pts[int(n * 0.80), 0]), 1), round(float(pts[int(n * 0.80), 1]), 1), round(float(pts[int(n * 0.80), 2]), 2)],
            "siwash_rock": [round(srx, 1), round(sry, 1)],
        },
        "stats": {
            "actors": len(out_meshes),
            "verts": total_verts,
            "tris": total_tris,
            "conifers": conifer_count,
            "loop_length_m": round(total_len, 1),
            "max_grade_pct": round(max_grade * 100.0, 2),
            "max_bump_pct_per_m": round(max_bump * 100.0, 3),
            "encroachments": encroach,
        },
    }
    out_path = HERE / "stanley22.json"
    out_path.write_text(json.dumps(payload), encoding="utf8")
    print(f"Wrote {out_path} ({out_path.stat().st_size / 1e3:.1f} KB)")
    print("Stats:", payload["stats"])
    print("Landmarks:", payload["landmarks_xy"])
    assert encroach == 0, f"Found {encroach} road encroachments!"

    # 4. Merge Stanley Park Drive lanes + stanley_route spline into Content/Yaletown/Data/downtown.json (idempotent!)
    dt_path = ROOT / "Content/Yaletown/Data/downtown.json"
    dt = json.loads(dt_path.read_text(encoding="utf8"))
    # Remove any prior sp_ lanes before appending fresh ones
    dt["lanes"] = [l for l in dt["lanes"] if not str(l.get("from", "")).startswith("sp_")]

    # Chunk the 9.1 km drive into ~18-station (~108 m) directed lanes so GPS, HUD street names, and R Reset work cleanly!
    step_chunk = 18
    sp_lanes_added = 0
    for start_i in range(0, n - 1, step_chunk):
        end_i = min(n - 1, start_i + step_chunk)
        seg = pts[start_i : end_i + 1]
        if len(seg) < 2:
            continue
        frac = start_i / max(1, n - 1)
        if frac < 0.23:
            sname = "Stanley Park Dr (Coal Harbour)"
        elif frac < 0.42:
            sname = "Stanley Park Dr (Brockton Pt)"
        elif frac < 0.62:
            sname = "Stanley Park Dr (Prospect Pt)"
        elif frac < 0.85:
            sname = "Stanley Park Dr (Third & Second Beach)"
        else:
            sname = "Stanley Park Dr (English Bay)"
        dt["lanes"].append(
            {
                "from": f"sp_{start_i:04d}",
                "to": f"sp_{end_i:04d}",
                "street": sname,
                "pts": [[round(float(p[0] * 100.0), 1), round(float(p[1] * 100.0), 1), round(float((p[2] + crown) * 100.0), 1)] for p in seg],
                "speed_cms": 1350.0,
                "signal_axis": 0,
                "end_signal": False,
            }
        )
        sp_lanes_added += 1

    # Add smooth stanley_route autopilot waypoints (every 2 stations = 12 m spacing, {"pos": [...], "street": ...})
    sp_route = []
    for idx in range(0, n, 2):
        frac = idx / max(1, n - 1)
        st = (
            "Stanley Park Dr (Coal Harbour)" if frac < 0.23 else
            "Stanley Park Dr (Brockton Pt)" if frac < 0.42 else
            "Stanley Park Dr (Prospect Pt)" if frac < 0.62 else
            "Stanley Park Dr (Third & Second Beach)" if frac < 0.85 else
            "Stanley Park Dr (English Bay)"
        )
        p = pts[idx]
        sp_route.append({
            "pos": [round(float(p[0] * 100.0), 1), round(float(p[1] * 100.0), 1), round(float((p[2] + crown) * 100.0), 1)],
            "street": st,
        })
    dt["stanley_route"] = sp_route
    dt_path.write_text(json.dumps(dt, separators=(",", ":")), encoding="utf8")
    print(f"Updated {dt_path}: total lanes={len(dt['lanes'])} (+{sp_lanes_added} Stanley Park lanes), stanley_route={len(dt['stanley_route'])} wpts")


if __name__ == "__main__":
    main()
