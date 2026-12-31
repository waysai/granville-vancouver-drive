"""Drive12 Phase 1: Grounded Outer Street Infrastructure, Seawall, Tightened Mist Halos & Bridge Piers.

Run from project root:
    uv run --no-project --with "shapely>=2.1" --with scipy python Tools/Downtown/street_ground12.py

Outputs:
    Tools/Downtown/street_ground12.json

Generates 960 m super-chunked cosmetic meshes (NoCollision, cast_shadow=False, cm vertices,
UE 5.9 left-handed outward winding (p2-p0)x(p1-p0), explicit UV0 on every mesh):
  1. OuterPole_*         - Tapered dark-steel streetlamp shafts + curved luminaire arms on outer arterials
  2. OuterLampHead_*     - Glowing warm LED luminaire fixtures mounted at arm tips
  3. MistHalo12_*        - Tightened radial rain-mist halos snugly mounted on core & outer lamp heads
  4. OuterSignalPole_*   - Downtown intersection steel signal masts, cantilever arms & signal housings
  5. OuterSignalGlow_*   - Illuminated green/amber/red signal lenses at outer Downtown intersections
  6. OuterSidewalk_*     - Raised wet concrete curbs & sidewalks along major outer Downtown arterials
  7. SeawallRail_*       - False Creek Seawall promenade railings, stanchions & seawall lamp posts
  8. SeawallGlobe_*      - Warm frosted waterfront globe lamps along Pacific Blvd & Beach Crescent
  9. WaterfrontTrunk_*   - Waterfront & seawall tree trunks (outside drivable lanes)
 10. WaterfrontFoliage_* - Wet multi-tier opaque faceted deciduous crowns along False Creek Seawall
 11. BridgePier_*        - Landside/waterfront anchoring piers & under-deck cross-ribs for Cambie & Granville bridges
"""

from __future__ import annotations

from collections import Counter, defaultdict
import json
import math
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree
import shapely as sh
from shapely.ops import unary_union


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]

CHUNK_M = 960.0  # 2x2 super-chunks for low actor/draw-call overhead (>=66 FPS @ 1440p)
GRID_OX = 2400.0
GRID_OY = 2640.0
WATER_Z_M = -8.2


class RoadSurface:
    """Exact barycentric Z interpolation over district.json's triangulated Road mesh."""

    def __init__(self, road_mesh: dict):
        self.v = np.asarray(road_mesh["v"], dtype=np.float64) / 100.0
        self.t = np.asarray(road_mesh["t"], dtype=np.int32)
        self.tri_pts = self.v[self.t]
        self.centroids = self.tri_pts[:, :, :2].mean(axis=1)
        self.ct_tree = cKDTree(self.centroids)
        self.v_tree = cKDTree(self.v[:, :2])

    def z_at(self, pts_xy: np.ndarray) -> np.ndarray:
        pts = np.asarray(pts_xy, dtype=np.float64)
        single = pts.ndim == 1
        if single:
            pts = pts[None, :]
        m = len(pts)
        _, cand = self.ct_tree.query(pts, k=12)
        p = pts[:, None, :]
        a = self.tri_pts[cand, 0, :2]
        b = self.tri_pts[cand, 1, :2]
        c = self.tri_pts[cand, 2, :2]
        v0 = b - a
        v1 = c - a
        v2 = p - a
        den = v0[:, :, 0] * v1[:, :, 1] - v0[:, :, 1] * v1[:, :, 0]
        safe_den = np.where(np.abs(den) > 1e-10, den, 1.0)
        u = (v2[:, :, 0] * v1[:, :, 1] - v2[:, :, 1] * v1[:, :, 0]) / safe_den
        v = (v0[:, :, 0] * v2[:, :, 1] - v0[:, :, 1] * v2[:, :, 0]) / safe_den
        w = 1.0 - u - v
        inside = (np.abs(den) > 1e-10) & (u >= -1e-4) & (v >= -1e-4) & (w >= -1e-4)
        any_in = inside.any(axis=1)
        out = np.empty(m, dtype=np.float64)
        if any_in.any():
            rows = np.arange(m)[any_in]
            ks = np.argmax(inside[any_in], axis=1)
            ti = cand[rows, ks]
            out[rows] = (
                w[rows, ks] * self.tri_pts[ti, 0, 2]
                + u[rows, ks] * self.tri_pts[ti, 1, 2]
                + v[rows, ks] * self.tri_pts[ti, 2, 2]
            )
        miss = ~any_in
        if miss.any():
            dist, vi = self.v_tree.query(pts[miss], k=4)
            wt = 1.0 / (0.05 + dist * dist)
            out[miss] = (self.v[vi, 2] * wt).sum(1) / wt.sum(1)
        return float(out[0]) if single else out


class ChunkBuilder:
    def __init__(self):
        self.meshes: dict[str, dict] = defaultdict(lambda: {"v": [], "t": [], "uv": []})
        self.counts: Counter = Counter()

    @staticmethod
    def chunk_key(role: str, cx: float, cy: float) -> str:
        gx = math.floor((cx + GRID_OX) / CHUNK_M)
        gy = math.floor((cy + GRID_OY) / CHUNK_M)
        return f"{role}_{gx}_{gy}"

    @staticmethod
    def _lh_normal(p0: np.ndarray, p1: np.ndarray, p2: np.ndarray) -> np.ndarray:
        return np.cross(p2 - p0, p1 - p0)

    def add_quad(
        self,
        role: str,
        pts: list[tuple[float, float, float]],
        uvs: list[tuple[float, float]] | None = None,
        want_normal: tuple[float, float, float] | None = None,
        key_override: str | None = None,
    ) -> None:
        arr = np.asarray(pts, dtype=np.float64)
        n_avg = self._lh_normal(arr[0], arr[1], arr[2]) + self._lh_normal(arr[0], arr[2], arr[3])
        if np.linalg.norm(n_avg) < 1e-10:
            return
        flip = False
        if want_normal is not None:
            if float(np.dot(n_avg, np.asarray(want_normal, dtype=np.float64))) < 0.0:
                flip = True
        ctr = arr.mean(axis=0)
        key = key_override or self.chunk_key(role, float(ctr[0]), float(ctr[1]))
        m = self.meshes[key]
        base = len(m["v"])
        if uvs is None:
            uvs = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
        for p, uv in zip(arr, uvs):
            m["v"].append([round(float(p[0]) * 100.0, 1), round(float(p[1]) * 100.0, 1), round(float(p[2]) * 100.0, 1)])
            m["uv"].append([round(float(uv[0]), 4), round(float(uv[1]), 4)])
        if flip:
            m["t"].append([base, base + 2, base + 1])
            m["t"].append([base, base + 3, base + 2])
        else:
            m["t"].append([base, base + 1, base + 2])
            m["t"].append([base, base + 2, base + 3])

    def add_tapered_prism(
        self,
        role: str,
        p0: tuple[float, float, float],
        p1: tuple[float, float, float],
        r0: float,
        r1: float,
        sides: int = 4,
        cap_top: bool = False,
        key_override: str | None = None,
    ) -> None:
        a = np.asarray(p0, dtype=np.float64)
        b = np.asarray(p1, dtype=np.float64)
        axis = b - a
        L = float(np.linalg.norm(axis))
        if L < 1e-4:
            return
        z_hat = axis / L
        ref = np.array([1.0, 0.0, 0.0]) if abs(z_hat[2]) > 0.9 else np.array([0.0, 0.0, 1.0])
        u_hat = np.cross(ref, z_hat)
        u_hat /= np.linalg.norm(u_hat)
        v_hat = np.cross(z_hat, u_hat)

        ring0, ring1 = [], []
        for i in range(sides):
            ang = 2.0 * math.pi * i / sides + math.pi / sides
            c, s = math.cos(ang), math.sin(ang)
            radial = c * u_hat + s * v_hat
            ring0.append(tuple(a + r0 * radial))
            ring1.append(tuple(b + r1 * radial))

        ctr = 0.5 * (a + b)
        key = key_override or self.chunk_key(role, float(ctr[0]), float(ctr[1]))
        for i in range(sides):
            j = (i + 1) % sides
            mid = 0.25 * (np.asarray(ring0[i]) + np.asarray(ring0[j]) + np.asarray(ring1[i]) + np.asarray(ring1[j]))
            out = mid - (a + np.dot(mid - a, z_hat) * z_hat)
            self.add_quad(
                role,
                [ring0[i], ring0[j], ring1[j], ring1[i]],
                [(i / sides, 0.0), ((i + 1) / sides, 0.0), ((i + 1) / sides, L), (i / sides, L)],
                want_normal=tuple(out),
                key_override=key,
            )
        if cap_top and sides == 4:
            self.add_quad(role, [ring1[0], ring1[1], ring1[2], ring1[3]], want_normal=tuple(z_hat), key_override=key)

    def add_box(
        self,
        role: str,
        center: tuple[float, float, float],
        size: tuple[float, float, float],
        yaw_rad: float = 0.0,
        key_override: str | None = None,
    ) -> None:
        cx, cy, cz = center
        hx, hy, hz = size[0] * 0.5, size[1] * 0.5, size[2] * 0.5
        ca, sa = math.cos(yaw_rad), math.sin(yaw_rad)

        def pt(lx, ly, lz):
            return (cx + lx * ca - ly * sa, cy + lx * sa + ly * ca, cz + lz)

        b00 = pt(-hx, -hy, -hz)
        b10 = pt(hx, -hy, -hz)
        b11 = pt(hx, hy, -hz)
        b01 = pt(-hx, hy, -hz)
        t00 = pt(-hx, -hy, hz)
        t10 = pt(hx, -hy, hz)
        t11 = pt(hx, hy, hz)
        t01 = pt(-hx, hy, hz)
        key = key_override or self.chunk_key(role, cx, cy)
        faces = [
            ([t00, t10, t11, t01], (0.0, 0.0, 1.0)),
            ([b00, b01, b11, b10], (0.0, 0.0, -1.0)),
            ([b00, b10, t10, t00], (sa, -ca, 0.0)),
            ([b10, b11, t11, t10], (ca, sa, 0.0)),
            ([b11, b01, t01, t11], (-sa, ca, 0.0)),
            ([b01, b00, t00, t01], (-ca, -sa, 0.0)),
        ]
        for pts, nrm in faces:
            self.add_quad(role, pts, want_normal=nrm, key_override=key)

    def add_octa_cluster(
        self,
        role: str,
        center: tuple[float, float, float],
        rx: float,
        ry: float,
        rz: float,
        key_override: str | None = None,
    ) -> None:
        """Emit an organic 2-tier rounded wet foliage crown (8-sided dome, zero masked overdraw)."""
        cx, cy, cz = center
        key = key_override or self.chunk_key(role, cx, cy)
        m = self.meshes[key]
        sides = 8
        top = np.array([cx, cy, cz + rz])
        bot = np.array([cx, cy, cz - rz * 0.65])
        r_hi = [
            np.array([cx + rx * 0.72 * math.cos(2 * math.pi * i / sides), cy + ry * 0.72 * math.sin(2 * math.pi * i / sides), cz + rz * 0.45])
            for i in range(sides)
        ]
        r_lo = [
            np.array([cx + rx * math.cos(2 * math.pi * (i + 0.5) / sides), cy + ry * math.sin(2 * math.pi * (i + 0.5) / sides), cz - rz * 0.08])
            for i in range(sides)
        ]
        c_arr = np.array([cx, cy, cz])

        def emit_tri(p0, p1, p2):
            n = self._lh_normal(p0, p1, p2)
            out = (p0 + p1 + p2) / 3.0 - c_arr
            order = (0, 2, 1) if float(np.dot(n, out)) < 0.0 else (0, 1, 2)
            base = len(m["v"])
            for p, uv in zip((p0, p1, p2), ((0.0, 0.0), (1.0, 0.0), (0.5, 1.0))):
                m["v"].append([round(float(p[0]) * 100.0, 1), round(float(p[1]) * 100.0, 1), round(float(p[2]) * 100.0, 1)])
                m["uv"].append([uv[0], uv[1]])
            m["t"].append([base + order[0], base + order[1], base + order[2]])

        for i in range(sides):
            j = (i + 1) % sides
            emit_tri(r_hi[i], r_hi[j], top)
            emit_tri(r_lo[i], r_hi[j], r_hi[i])
            emit_tri(r_lo[i], r_lo[j], r_hi[j])
            emit_tri(r_lo[j], r_lo[i], bot)


def extract_components(mesh: dict) -> list[np.ndarray]:
    v = np.asarray(mesh["v"], dtype=np.float64) / 100.0
    t = np.asarray(mesh["t"], dtype=np.int32)
    n = len(v)
    parent = list(range(n))

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for a, b, c in t:
        ra, rb, rc = find(int(a)), find(int(b)), find(int(c))
        parent[rb] = ra
        parent[rc] = ra
    groups: dict[int, list[int]] = {}
    for i in range(n):
        groups.setdefault(find(i), []).append(i)
    return [v[idxs] for idxs in groups.values()]


def build_road_kd(routes: list[dict]) -> tuple[cKDTree, np.ndarray]:
    """Dense road centerline sample tree (1.5 m spacing) for fast road clearance checks."""
    pts = []
    for l in routes:
        arr = np.asarray(l["pts"], dtype=np.float64)[:, :2] / 100.0
        ls = sh.LineString(arr)
        if ls.length < 1.0:
            continue
        seg = ls.segmentize(1.5)
        pts.append(np.asarray(seg.coords, dtype=np.float64))
    all_pts = np.vstack(pts)
    return cKDTree(all_pts), all_pts


def emit_halo(builder: ChunkBuilder, x: float, y: float, z: float, r: float, gz: float) -> None:
    if z - r < gz + 2.80:
        r = max(0.85, z - (gz + 2.80))
    uv_full = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
    for ang_deg in (45.0, 135.0):
        rad = math.radians(ang_deg)
        ux, uy = math.cos(rad) * r, math.sin(rad) * r
        nx, ny = -math.sin(rad), math.cos(rad)
        pts = [
            (x - ux, y - uy, z - r),
            (x + ux, y + uy, z - r),
            (x + ux, y + uy, z + r),
            (x - ux, y - uy, z + r),
        ]
        builder.add_quad("MistHalo12", pts, uv_full, want_normal=(nx, ny, 0.0))


def main() -> None:
    print("Loading district.json, routes.json, shells.json, landmarks11.json...")
    district = json.loads((HERE / "district.json").read_text(encoding="utf8"))
    routes = json.loads((HERE / "routes.json").read_text(encoding="utf8"))
    shells = json.loads((HERE / "shells.json").read_text(encoding="utf8"))
    downtown = json.loads((ROOT / "Content/Yaletown/Data/downtown.json").read_text(encoding="utf8"))

    road = RoadSurface(district["meshes"]["Road"])
    road_tree, _ = build_road_kd(routes)

    # Core Yaletown polygon (where authored poles/sidewalks already exist)
    core_pts = np.asarray(district["meshes"]["Pavement"]["v"], dtype=np.float64)[:, :2] / 100.0
    core_zone = sh.MultiPoint(core_pts[::4]).convex_hull.buffer(12.0)

    # Shell keepout so poles/trees never spawn inside building shells
    shell_polys = []
    for s in shells:
        ring = s.get("outline")
        if ring and len(ring) >= 3:
            p = sh.Polygon(ring)
            if p.is_valid and p.area > 10.0:
                shell_polys.append(p)
    shell_tree = sh.STRtree(shell_polys)

    def inside_building(x: float, y: float, pad: float = 0.3) -> bool:
        pt = sh.Point(x, y).buffer(pad)
        for idx in shell_tree.query(pt):
            if shell_polys[idx].intersects(pt):
                return True
        return False

    builder = ChunkBuilder()
    placed_halos: list[tuple[float, float]] = []

    def halo_too_close(x: float, y: float, min_d: float) -> bool:
        m2 = min_d * min_d
        for px, py in placed_halos:
            if (x - px) ** 2 + (y - py) ** 2 < m2:
                return True
        return False

    # ------------------------------------------------------------------
    # 1. Core Yaletown tightened lamp halos (replacing oversized Drive11 orbs)
    # ------------------------------------------------------------------
    core_halo_count = 0
    for sl in district.get("street_lights", []):
        x, y, z = sl[0] / 100.0, sl[1] / 100.0, sl[2] / 100.0
        gz = road.z_at(np.array([x, y]))
        emit_halo(builder, x, y, z, 1.65, gz)
        placed_halos.append((x, y))
        core_halo_count += 1

    for comp in extract_components(district["meshes"]["LampHead"]):
        ctr = comp.mean(axis=0)
        x, y, z = float(ctr[0]), float(ctr[1]), float(ctr[2])
        if not halo_too_close(x, y, 2.5):
            gz = road.z_at(np.array([x, y]))
            emit_halo(builder, x, y, z - 0.08, 1.50, gz)
            placed_halos.append((x, y))
            core_halo_count += 1

    # ------------------------------------------------------------------
    # 2. Grounded Outer Downtown Streetlamp Poles + Arms + Fixtures + Tight Halos
    # ------------------------------------------------------------------
    major_corridors = (
        "Granville", "Robson", "Davie", "Burrard", "Georgia", "Hornby",
        "Richards", "Dunsmuir", "Pacific", "Seymour", "Homer", "Cambie",
        "Denman", "Thurlow", "Alberni", "Nelson", "Smithe", "Helmcken",
        "Beach", "Water", "Cordova", "Howe",
    )
    outer_poles: list[tuple[float, float]] = []

    def pole_too_close(x: float, y: float, min_d: float) -> bool:
        m2 = min_d * min_d
        for px, py in outer_poles:
            if (x - px) ** 2 + (y - py) ** 2 < m2:
                return True
        return False

    side_toggle = 1
    for l in routes:
        st = l.get("street", "")
        if not any(k in st for k in major_corridors):
            continue
        pts_xy = np.asarray(l["pts"], dtype=np.float64)[:, :2] / 100.0
        ls = sh.LineString(pts_xy)
        if ls.length < 28.0:
            continue
        is_hero = any(k in st for k in ("Granville", "Robson", "Davie", "Georgia", "Burrard", "Pacific", "Beach", "Water"))
        spacing = 42.0 if is_hero else 58.0
        d = 16.0
        while d < ls.length - 14.0:
            pt = ls.interpolate(d)
            p_prev = ls.interpolate(max(0.0, d - 1.0))
            p_next = ls.interpolate(min(ls.length, d + 1.0))
            tx, ty = p_next.x - p_prev.x, p_next.y - p_prev.y
            tl = math.hypot(tx, ty) or 1.0
            tx, ty = tx / tl, ty / tl
            nx, ny = -ty, tx
            side = side_toggle
            side_toggle *= -1
            d += spacing

            # Place pole base cleanly outside road asphalt (curb edge ~5.65 m)
            bx = pt.x + side * 5.75 * nx
            by = pt.y + side * 5.75 * ny
            if core_zone.contains(sh.Point(bx, by)):
                continue
            rd, _ = road_tree.query([bx, by], k=1)
            if rd < 4.95:
                # Try pushing slightly further onto sidewalk
                bx = pt.x + side * 6.55 * nx
                by = pt.y + side * 6.55 * ny
                rd, _ = road_tree.query([bx, by], k=1)
                if rd < 4.95:
                    continue
            if inside_building(bx, by, 0.35):
                continue
            if pole_too_close(bx, by, 24.0):
                continue

            gz = road.z_at(np.array([bx, by]))
            # Inward vector toward street centerline for luminaire arm
            in_x, in_y = -side * nx, -side * ny
            yaw = math.atan2(in_y, in_x)

            # Base pedestal + tapered dark-steel shaft + angled cantilever arm
            builder.add_tapered_prism("OuterPole", (bx, by, gz - 0.10), (bx, by, gz + 0.55), 0.16, 0.12, sides=4)
            builder.add_tapered_prism("OuterPole", (bx, by, gz + 0.55), (bx, by, gz + 7.10), 0.11, 0.065, sides=4, cap_top=True)
            arm_tip = (bx + in_x * 1.65, by + in_y * 1.65, gz + 7.35)
            builder.add_tapered_prism("OuterPole", (bx, by, gz + 6.75), arm_tip, 0.055, 0.04, sides=4)
            # Luminaire fixture housing & glowing LED diffuser panel facing downward
            builder.add_box("OuterPole", (arm_tip[0], arm_tip[1], arm_tip[2] + 0.04), (0.62, 0.28, 0.10), yaw_rad=yaw)
            builder.add_box("OuterLampHead", (arm_tip[0], arm_tip[1], arm_tip[2] - 0.04), (0.50, 0.22, 0.07), yaw_rad=yaw)
            # Tightened mist halo snugly anchored right at the luminaire!
            emit_halo(builder, arm_tip[0], arm_tip[1], arm_tip[2] - 0.12, 1.48, gz)

            outer_poles.append((bx, by))
            placed_halos.append((arm_tip[0], arm_tip[1]))

    builder.counts["core_halos"] = core_halo_count
    builder.counts["outer_lamp_poles"] = len(outer_poles)

    # ------------------------------------------------------------------
    # 3. Outer Downtown Signalized Intersection Mast Arms & Signal Heads
    # ------------------------------------------------------------------
    node_streets: dict[tuple[int, int], set[str]] = defaultdict(set)
    node_xy: dict[tuple[int, int], list[tuple[float, float]]] = defaultdict(list)
    for l in routes:
        pts = l["pts"]
        for p in (pts[0], pts[-1]):
            x, y = p[0] / 100.0, p[1] / 100.0
            k = (round(x / 3.0) * 3, round(y / 3.0) * 3)
            node_streets[k].add(l["street"])
            node_xy[k].append((x, y))

    sig_corridors = {
        "Granville St", "Robson St", "Davie St", "W Georgia St", "Burrard St",
        "Pacific Blvd", "Cambie St", "Richards St", "Hornby St", "Seymour St", "Water St",
    }
    placed_signals: list[tuple[float, float]] = []
    for k, sts in node_streets.items():
        if len(sts) < 2 or not (sts & sig_corridors):
            continue
        arr = np.asarray(node_xy[k], dtype=np.float64)
        ix, iy = float(arr[:, 0].mean()), float(arr[:, 1].mean())
        if core_zone.contains(sh.Point(ix, iy)):
            continue
        if any((ix - sx) ** 2 + (iy - sy) ** 2 < 24.0 * 24.0 for sx, sy in placed_signals):
            continue
        # Place 2 opposite-corner signal masts around the intersection (strictly outside road!)
        gz = road.z_at(np.array([ix, iy]))
        placed_any = False
        for c_ang in (math.radians(45.0), math.radians(225.0)):
            ux, uy = math.cos(c_ang), math.sin(c_ang)
            mx, my = ix + ux * 8.6, iy + uy * 8.6
            rd, _ = road_tree.query([mx, my], k=1)
            if rd < 4.95 or inside_building(mx, my, 0.4):
                mx, my = ix + ux * 10.2, iy + uy * 10.2
                rd, _ = road_tree.query([mx, my], k=1)
                if rd < 4.95 or inside_building(mx, my, 0.4):
                    continue
            mgz = road.z_at(np.array([mx, my]))
            in_x, in_y = -ux, -uy
            yaw = math.atan2(in_y, in_x)
            # Vertical signal mast + horizontal cantilever arm reaching over the intersection
            builder.add_tapered_prism("OuterSignalPole", (mx, my, mgz - 0.1), (mx, my, mgz + 6.2), 0.14, 0.09, sides=4, cap_top=True)
            arm_end = (mx + in_x * 4.4, my + in_y * 4.4, mgz + 5.95)
            builder.add_tapered_prism("OuterSignalPole", (mx, my, mgz + 5.85), arm_end, 0.08, 0.055, sides=4)
            # Signal head housing + illuminated lens at mid-arm & tip
            for frac in (0.58, 0.96):
                hx = mx + in_x * (4.4 * frac)
                hy = my + in_y * (4.4 * frac)
                hz = mgz + 5.85 + 0.10 * frac - 0.36
                builder.add_box("OuterSignalPole", (hx, hy, hz), (0.34, 0.32, 0.88), yaw_rad=yaw)
                builder.add_box("OuterSignalGlow", (hx, hy, hz - 0.18), (0.38, 0.22, 0.24), yaw_rad=yaw)
            placed_any = True
        if placed_any:
            placed_signals.append((ix, iy))

    builder.counts["outer_signal_intersections"] = len(placed_signals)

    # ------------------------------------------------------------------
    # 4. Raised Wet Concrete Outer Sidewalk Curbs along Major Arterials
    # ------------------------------------------------------------------
    sidewalk_corridors = (
        "Pacific", "Beach", "Granville", "Robson", "Davie", "Georgia",
        "Burrard", "Cambie", "Water", "Cordova", "Seymour", "Richards",
        "Homer", "Hornby", "Howe", "Denman", "Smithe", "Nelson",
    )
    sw_quads = 0
    for l in routes:
        st = l.get("street", "")
        if not any(k in st for k in sidewalk_corridors):
            continue
        pts_xy = np.asarray(l["pts"], dtype=np.float64)[:, :2] / 100.0
        ls = sh.LineString(pts_xy)
        if ls.length < 22.0:
            continue
        # Trim 9 m at both ends so sidewalks never jut across cross-street intersections
        sub = sh.ops.substring(ls, 9.0, ls.length - 9.0)
        if sub.is_empty or sub.geom_type != "LineString" or sub.length < 6.0:
            continue
        seg_pts = np.asarray(sub.segmentize(10.0).coords, dtype=np.float64)
        for i in range(len(seg_pts) - 1):
            p0, p1 = seg_pts[i], seg_pts[i + 1]
            dvec = p1 - p0
            seg_len = float(np.linalg.norm(dvec))
            if seg_len < 1.5:
                continue
            tx, ty = dvec[0] / seg_len, dvec[1] / seg_len
            nx, ny = -ty, tx
            mid = 0.5 * (p0 + p1)
            if core_zone.contains(sh.Point(mid[0], mid[1])):
                continue
            for side in (-1.0, 1.0):
                # Inner curb edge at 5.35 m from lane centerline, outer deck at 8.15 m
                c0 = p0 + np.array([side * 5.35 * nx, side * 5.35 * ny])
                c1 = p1 + np.array([side * 5.35 * nx, side * 5.35 * ny])
                o0 = p0 + np.array([side * 8.15 * nx, side * 8.15 * ny])
                o1 = p1 + np.array([side * 8.15 * nx, side * 8.15 * ny])
                # Strict clearance check against ALL road centerlines at all 4 corners + mids so zero sidewalk touches asphalt!
                test_pts = np.vstack([c0, c1, o0, o1, 0.5 * (c0 + c1), 0.5 * (o0 + o1)])
                rd, _ = road_tree.query(test_pts, k=1)
                if float(rd.min()) < 4.90:
                    continue
                if inside_building(float(c0[0]), float(c0[1]), 0.1) and inside_building(float(c1[0]), float(c1[1]), 0.1):
                    continue
                zs = road.z_at(np.vstack([c0, c1, o0, o1]))
                curb_h = 0.17
                # Curb riser face (facing toward road)
                builder.add_quad(
                    "OuterSidewalk",
                    [
                        (c0[0], c0[1], zs[0] - 0.04),
                        (c1[0], c1[1], zs[1] - 0.04),
                        (c1[0], c1[1], zs[1] + curb_h),
                        (c0[0], c0[1], zs[0] + curb_h),
                    ],
                    [(0.0, 0.0), (seg_len / 2.8, 0.0), (seg_len / 2.8, 0.1), (0.0, 0.1)],
                    want_normal=(-side * nx, -side * ny, 0.0),
                )
                # Top wet concrete sidewalk slab
                builder.add_quad(
                    "OuterSidewalk",
                    [
                        (c0[0], c0[1], zs[0] + curb_h),
                        (c1[0], c1[1], zs[1] + curb_h),
                        (o1[0], o1[1], zs[3] + curb_h + 0.03),
                        (o0[0], o0[1], zs[2] + curb_h + 0.03),
                    ],
                    [(c0[0] / 2.8, c0[1] / 2.8), (c1[0] / 2.8, c1[1] / 2.8), (o1[0] / 2.8, o1[1] / 2.8), (o0[0] / 2.8, o0[1] / 2.8)],
                    want_normal=(0.0, 0.0, 1.0),
                )
                sw_quads += 2
    builder.counts["outer_sidewalk_quads"] = sw_quads

    # ------------------------------------------------------------------
    # 5. False Creek Seawall Promenade Railings, Globe Lamps & Waterfront Trees
    # ------------------------------------------------------------------
    # Pick Pacific Blvd & Beach Cres / Beach Ave segments bordering False Creek (south side = +Y)
    seawall_trees = 0
    seawall_globes = 0
    seawall_spans = 0
    placed_wf: list[tuple[float, float]] = []

    for l in routes:
        st = l.get("street", "")
        if not any(k in st for k in ("Pacific", "Beach")):
            continue
        pts_xy = np.asarray(l["pts"], dtype=np.float64)[:, :2] / 100.0
        ls = sh.LineString(pts_xy)
        if ls.length < 18.0:
            continue
        seg = np.asarray(ls.segmentize(6.0).coords, dtype=np.float64)
        for i in range(len(seg) - 1):
            p0, p1 = seg[i], seg[i + 1]
            dvec = p1 - p0
            L = float(np.linalg.norm(dvec))
            if L < 2.0:
                continue
            tx, ty = dvec[0] / L, dvec[1] / L
            # Pick whichever normal points more southerly (toward False Creek +Y)
            nx, ny = -ty, tx
            if ny < 0.0:
                nx, ny = -nx, -ny
            # Seawall railing offset ~8.6 m on the waterfront side
            r0 = p0 + np.array([8.6 * nx, 8.6 * ny])
            r1 = p1 + np.array([8.6 * nx, 8.6 * ny])
            mid = 0.5 * (r0 + r1)
            # Only emit on the true waterfront side (south of Pacific/Beach, no buildings south, >= 6.8 m from roads)
            rd, _ = road_tree.query(np.vstack([r0, r1, mid]), k=1)
            if float(rd.min()) < 6.80:
                continue
            if inside_building(float(mid[0]), float(mid[1]), 2.0):
                continue
            # Ensure we are in the False Creek waterfront band (south of y = -280 m)
            if mid[1] < -280.0 or mid[0] < -1100.0 or mid[0] > 1250.0:
                continue
            zs = road.z_at(np.vstack([r0, r1]))
            z0, z1 = float(zs[0]) + 0.18, float(zs[1]) + 0.18
            # Top & mid dark-steel seawall rails + stanchion post at r0
            builder.add_tapered_prism("SeawallRail", (r0[0], r0[1], z0 + 1.05), (r1[0], r1[1], z1 + 1.05), 0.045, 0.045, sides=4)
            builder.add_tapered_prism("SeawallRail", (r0[0], r0[1], z0 + 0.55), (r1[0], r1[1], z1 + 0.55), 0.032, 0.032, sides=4)
            builder.add_tapered_prism("SeawallRail", (r0[0], r0[1], z0 - 0.10), (r0[0], r0[1], z0 + 1.08), 0.048, 0.048, sides=4)
            seawall_spans += 1

            # Periodic frosted seawall globe lamps + waterfront trees (24 m spacing)
            if not any((mid[0] - px) ** 2 + (mid[1] - py) ** 2 < 24.0 * 24.0 for px, py in placed_wf):
                placed_wf.append((float(mid[0]), float(mid[1])))
                gz = float(road.z_at(mid)) + 0.18
                # Globe lamppost right behind railing
                gx, gy = float(mid[0] - 0.55 * nx), float(mid[1] - 0.55 * ny)
                builder.add_tapered_prism("SeawallRail", (gx, gy, gz - 0.08), (gx, gy, gz + 3.55), 0.075, 0.05, sides=6)
                builder.add_tapered_prism("SeawallGlobe", (gx, gy, gz + 3.55), (gx, gy, gz + 3.82), 0.11, 0.14, sides=6, cap_top=True)
                builder.add_tapered_prism("SeawallRail", (gx, gy, gz + 3.82), (gx, gy, gz + 3.96), 0.17, 0.03, sides=6, cap_top=True)
                emit_halo(builder, gx, gy, gz + 3.72, 1.15, gz)
                seawall_globes += 1

                # Waterfront deciduous tree slightly offset along promenade
                tx_p = float(mid[0] + 6.5 * tx - 0.9 * nx)
                ty_p = float(mid[1] + 6.5 * ty - 0.9 * ny)
                trd, _ = road_tree.query([tx_p, ty_p], k=1)
                if trd >= 6.80 and not inside_building(tx_p, ty_p, 2.2):
                    tgz = float(road.z_at(np.array([tx_p, ty_p]))) + 0.15
                    builder.add_tapered_prism("WaterfrontTrunk", (tx_p, ty_p, tgz - 0.10), (tx_p, ty_p, tgz + 3.4), 0.24, 0.14, sides=4)
                    # 3-lobe opaque wet foliage crown (zero masked alpha overdraw!)
                    builder.add_octa_cluster("WaterfrontFoliage", (tx_p, ty_p, tgz + 4.9), 2.35, 2.35, 1.85)
                    builder.add_octa_cluster("WaterfrontFoliage", (tx_p + 1.15, ty_p - 0.75, tgz + 4.2), 1.65, 1.65, 1.35)
                    builder.add_octa_cluster("WaterfrontFoliage", (tx_p - 0.95, ty_p + 0.90, tgz + 4.3), 1.55, 1.55, 1.30)
                    seawall_trees += 1

    builder.counts["seawall_spans"] = seawall_spans
    builder.counts["seawall_globes"] = seawall_globes
    builder.counts["seawall_trees"] = seawall_trees

    # ------------------------------------------------------------------
    # 6. Bridge Anchoring Piers & Under-Deck Soffit Ribs (Cambie & Granville)
    # ------------------------------------------------------------------
    # Exact centerlines from Tools/Downtown/landmarks11.py
    cambie_pts = [(570.0, -52.0), (545.0, 95.0), (528.0, 265.0), (520.0, 440.0), (520.0, 620.0)]
    granville_pts = [(-510.0, -145.0), (-585.0, -35.0), (-670.0, 110.0), (-755.0, 280.0), (-845.0, 480.0), (-920.0, 650.0)]

    def cambie_z(frac):
        return 17.0 + 13.5 * math.sin(math.pi * min(1.0, max(0.0, frac * 0.95 + 0.05)))

    def granville_z(frac):
        return 19.0 + 19.5 * math.sin(math.pi * min(1.0, max(0.0, frac * 0.92 + 0.04)))

    bridge_piers = 0
    bridge_ribs = 0
    for bname, wpts, deck_w, deck_t, zfn in [
        ("Cambie", cambie_pts, 23.0, 2.4, cambie_z),
        ("Granville", granville_pts, 24.5, 2.8, granville_z),
    ]:
        line = sh.LineString(wpts)
        L = line.length
        hw = deck_w * 0.5
        # Transverse under-deck soffit ribs every 32 m so the bridge underside reads as engineered concrete
        n_ribs = int(L // 32.0)
        for i in range(1, n_ribs):
            frac = i / n_ribs
            s = frac * L
            p = line.interpolate(s)
            p0 = line.interpolate(max(0.0, s - 1.0))
            p1 = line.interpolate(min(L, s + 1.0))
            tx, ty = p1.x - p0.x, p1.y - p0.y
            tl = math.hypot(tx, ty) or 1.0
            tx, ty = tx / tl, ty / tl
            rx, ry = -ty, tx
            yaw = math.atan2(ty, tx)
            zb = zfn(frac) - deck_t
            builder.add_box("BridgePier", (p.x, p.y, zb - 0.55), (1.2, deck_w * 0.86, 1.1), yaw_rad=yaw)
            bridge_ribs += 1

        # Extra anchoring landside/foreshore pier bents (strictly >= 7.5 m from every road centerline!)
        for frac in np.linspace(0.06, 0.92, 11):
            s = float(frac) * L
            p = line.interpolate(s)
            p0 = line.interpolate(max(0.0, s - 1.0))
            p1 = line.interpolate(min(L, s + 1.0))
            tx, ty = p1.x - p0.x, p1.y - p0.y
            tl = math.hypot(tx, ty) or 1.0
            tx, ty = tx / tl, ty / tl
            rx, ry = -ty, tx
            yaw = math.atan2(ty, tx)
            zb = zfn(float(frac)) - deck_t
            legs = []
            ok = True
            for side in (-1.0, 1.0):
                lx = p.x + side * (hw * 0.62) * rx
                ly = p.y + side * (hw * 0.62) * ry
                rd, _ = road_tree.query([lx, ly], k=1)
                if rd < 7.50 or inside_building(lx, ly, 1.5):
                    ok = False
                    break
                legs.append((lx, ly))
            if not ok:
                continue
            for lx, ly in legs:
                z_foot = min(WATER_Z_M - 1.5, float(road.z_at(np.array([lx, ly]))) - 1.0)
                builder.add_tapered_prism("BridgePier", (lx, ly, z_foot), (lx, ly, zb), 1.45, 1.20, sides=6)
            builder.add_box("BridgePier", (p.x, p.y, zb - 0.95), (2.8, deck_w * 0.82, 1.9), yaw_rad=yaw)
            bridge_piers += 1

    builder.counts["bridge_piers"] = bridge_piers
    builder.counts["bridge_ribs"] = bridge_ribs

    # ------------------------------------------------------------------
    # Audit & Export
    # ------------------------------------------------------------------
    total_verts = sum(len(m["v"]) for m in builder.meshes.values())
    total_tris = sum(len(m["t"]) for m in builder.meshes.values())

    # Strict car-height road encroachment audit on all solid vertical street furniture
    check_roles = ("OuterPole", "OuterSignalPole", "OuterSidewalk", "SeawallRail", "WaterfrontTrunk", "BridgePier")
    encroachments = 0
    min_clear_by_role = {}
    for k, m in builder.meshes.items():
        role = k.split("_")[0]
        if role not in check_roles or not m["v"]:
            continue
        vs = np.asarray(m["v"], dtype=np.float64) / 100.0
        gz = road.z_at(vs[:, :2])
        car_mask = (vs[:, 2] >= gz + 0.05) & (vs[:, 2] <= gz + 2.50)
        if not car_mask.any():
            continue
        d_road, _ = road_tree.query(vs[car_mask, :2], k=1)
        min_d = float(d_road.min())
        min_clear_by_role[role] = min(min_clear_by_role.get(role, 999.0), round(min_d, 2))
        bad = int((d_road < 4.50).sum())
        encroachments += bad

    out_path = HERE / "street_ground12.json"
    payload = {
        "meshes": dict(builder.meshes),
        "counts": dict(builder.counts),
        "stats": {
            "chunks": len(builder.meshes),
            "verts": total_verts,
            "tris": total_tris,
            "car_height_encroachments": encroachments,
            "min_road_clearance_m": min_clear_by_role,
        },
    }
    out_path.write_text(json.dumps(payload), encoding="utf8")
    print(f"Wrote {out_path} ({out_path.stat().st_size / 1e6:.2f} MB)")
    print(f"Stats: {payload['stats']}")
    print(f"Counts: {payload['counts']}")
    assert encroachments == 0, f"Found {encroachments} car-height encroachments!"
    assert total_tris < 120_000, f"Tri budget exceeded: {total_tris}"


if __name__ == "__main__":
    main()
