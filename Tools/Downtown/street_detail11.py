"""Drive11 Track 4: Street View Anatomy & Rain Atmosphere offline generator.

Run from project root:
    uv run --no-project --with "shapely>=2.1" --with scipy python Tools/Downtown/street_detail11.py

Outputs:
    Tools/Downtown/street_detail11.json

Generated 480 m spatial-grid chunks (NoCollision, cast_shadow=False, cm vertices,
UE 5.9 left-handed outward winding (p2-p0)x(p1-p0), explicit UV0 on every mesh):
  1. MistHalo_*      - Crossed vertical radial rain-mist glow cards at Yaletown
                       street_lights/LampHeads, sampled Downtown streetlights,
                       and signalized intersections.
  2. TrolleyWire_*   - Bidirectional Vancouver TransLink twin overhead DC contact
                       wires (z = road + 5.70 m, 3 cm crossed ribbons) + periodic
                       cross-span hangers along Granville, Robson, and Davie.
  3. BikeLaneGreen_* - Vancouver emerald-green separated bike-lane strips
                       (z = road + 0.03 m) along Richards, Hornby, Dunsmuir,
                       and Pacific Blvd / Pacific St.
  4. RoadMarkings_*  - Crisp white stop bars, lane arrows, Downtown crosswalks
                       on Robson, Granville, and Davie + bike-lane buffer lines.
  5. FoliageCard_*   - Multi-tier crossed + tilted wet leaf-cluster cards on all
                       existing Yaletown street tree canopies ([0, 1] UVs).
"""

from __future__ import annotations

from collections import Counter, defaultdict
import json
import math
from pathlib import Path
import random

import numpy as np
from scipy.spatial import cKDTree
import shapely as sh
from shapely.ops import substring


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]

CHUNK_M = 480.0
GRID_OX = 2400.0
GRID_OY = 2640.0

MAX_TRI_BUDGET = 85_000
BIKE_Z_OFFSET = 0.030       # Exact 3 cm above actual triangulated Road surface
MARKING_Z_OFFSET = 0.036    # 3.6 cm above asphalt, clears core/bike markings cleanly
WIRE_Z_HEIGHT = 5.70        # TransLink trolleybus overhead contact wire height (m)
WIRE_RIBBON_W = 0.032       # ~3.2 cm visible cross-section ribbon for clean 1440p readability


# ---------------------------------------------------------------------------
# Road Surface Exact Barycentric Height Sampler
# ---------------------------------------------------------------------------
class RoadSurface:
    """Exact barycentric Z interpolation over district.json's triangulated Road mesh."""

    def __init__(self, road_mesh: dict):
        self.v = np.asarray(road_mesh["v"], dtype=np.float64) / 100.0
        self.t = np.asarray(road_mesh["t"], dtype=np.int32)
        self.tri_pts = self.v[self.t]  # (N, 3, 3)
        self.centroids = self.tri_pts[:, :, :2].mean(axis=1)
        self.ct_tree = cKDTree(self.centroids)
        self.v_tree = cKDTree(self.v[:, :2])

    def z_at(self, pts_xy: np.ndarray) -> np.ndarray:
        pts = np.asarray(pts_xy, dtype=np.float64)
        single = pts.ndim == 1
        if single:
            pts = pts[None, :]
        m = len(pts)
        _, cand = self.ct_tree.query(pts, k=16)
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


# ---------------------------------------------------------------------------
# Chunked Mesh Builder (UE 5.9 LH winding + cm coordinates)
# ---------------------------------------------------------------------------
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

    def add_tri(
        self,
        role: str,
        pts: list[tuple[float, float, float]],
        uvs: list[tuple[float, float]],
        want_normal: tuple[float, float, float] | None = None,
    ) -> None:
        arr = np.asarray(pts, dtype=np.float64)
        nvec = self._lh_normal(arr[0], arr[1], arr[2])
        if np.linalg.norm(nvec) < 1e-10:
            return
        idx_order = (0, 1, 2)
        if want_normal is not None:
            wn = np.asarray(want_normal, dtype=np.float64)
            if float(np.dot(nvec, wn)) < 0.0:
                idx_order = (0, 2, 1)
        ctr = arr.mean(axis=0)
        key = self.chunk_key(role, float(ctr[0]), float(ctr[1]))
        m = self.meshes[key]
        base = len(m["v"])
        for p, uv in zip(arr, uvs):
            m["v"].append([round(float(p[0]) * 100.0, 1), round(float(p[1]) * 100.0, 1), round(float(p[2]) * 100.0, 1)])
            m["uv"].append([round(float(uv[0]), 4), round(float(uv[1]), 4)])
        m["t"].append([base + idx_order[0], base + idx_order[1], base + idx_order[2]])

    def add_quad(
        self,
        role: str,
        pts: list[tuple[float, float, float]],
        uvs: list[tuple[float, float]],
        want_normal: tuple[float, float, float] | None = None,
    ) -> None:
        """Emit a 4-vertex quad (pts ordered around perimeter p0->p1->p2->p3) with verified UE LH winding."""
        arr = np.asarray(pts, dtype=np.float64)
        n0 = self._lh_normal(arr[0], arr[1], arr[2])
        n1 = self._lh_normal(arr[0], arr[2], arr[3])
        n_avg = n0 + n1
        if np.linalg.norm(n_avg) < 1e-10:
            return
        flip = False
        if want_normal is not None:
            wn = np.asarray(want_normal, dtype=np.float64)
            if float(np.dot(n_avg, wn)) < 0.0:
                flip = True
        ctr = arr.mean(axis=0)
        key = self.chunk_key(role, float(ctr[0]), float(ctr[1]))
        m = self.meshes[key]
        base = len(m["v"])
        for p, uv in zip(arr, uvs):
            m["v"].append([round(float(p[0]) * 100.0, 1), round(float(p[1]) * 100.0, 1), round(float(p[2]) * 100.0, 1)])
            m["uv"].append([round(float(uv[0]), 4), round(float(uv[1]), 4)])
        if flip:
            m["t"].append([base, base + 2, base + 1])
            m["t"].append([base, base + 3, base + 2])
        else:
            m["t"].append([base, base + 1, base + 2])
            m["t"].append([base, base + 2, base + 3])


# ---------------------------------------------------------------------------
# Connected-Component Extraction for Existing District Geometry
# ---------------------------------------------------------------------------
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


# ---------------------------------------------------------------------------
# Polyline Helpers
# ---------------------------------------------------------------------------
def resample_polyline(pts_xy: np.ndarray, max_step: float) -> np.ndarray:
    """Resample 2D polyline so every sub-segment is <= max_step metres."""
    ls = sh.LineString(pts_xy)
    if ls.length < 0.25:
        return pts_xy
    seg = ls.segmentize(max_step)
    return np.asarray(seg.coords, dtype=np.float64)


def trim_polyline(pts_xy: np.ndarray, trim_start: float, trim_end: float) -> np.ndarray | None:
    """Trim start and end distances along a 2D polyline."""
    ls = sh.LineString(pts_xy)
    L = ls.length
    if L <= trim_start + trim_end + 1.5:
        return None
    sub = substring(ls, trim_start, L - trim_end)
    if sub.is_empty or sub.geom_type != "LineString" or sub.length < 1.5:
        return None
    return np.asarray(sub.coords, dtype=np.float64)


def orient_polyline(pts_xy: np.ndarray, ref_dir: tuple[float, float]) -> np.ndarray:
    """Canonicalize segment orientation so dot(end - start, ref_dir) >= 0."""
    delta = pts_xy[-1] - pts_xy[0]
    if delta[0] * ref_dir[0] + delta[1] * ref_dir[1] < 0.0:
        return pts_xy[::-1].copy()
    return pts_xy.copy()


def right_normals(pts_xy: np.ndarray) -> np.ndarray:
    """Return smooth unit right-hand normals in East (+X) / South (+Y) coordinates.

    In East/South (+X east, +Y south), rotating forward tangent (tx, ty) 90 deg clockwise
    to the right-hand side of travel gives (-ty, tx).
    """
    n = len(pts_xy)
    tang = np.zeros((n, 2), dtype=np.float64)
    diffs = np.diff(pts_xy, axis=0)
    lens = np.linalg.norm(diffs, axis=1, keepdims=True)
    unit_seg = diffs / np.maximum(lens, 1e-8)
    tang[0] = unit_seg[0]
    tang[-1] = unit_seg[-1]
    if n > 2:
        tang[1:-1] = unit_seg[:-1] + unit_seg[1:]
    tlen = np.linalg.norm(tang, axis=1, keepdims=True)
    tang = tang / np.maximum(tlen, 1e-8)
    return np.column_stack([-tang[:, 1], tang[:, 0]])


def road_strip_quad(
    builder: ChunkBuilder,
    road: RoadSurface,
    role: str,
    p0: np.ndarray,
    p1: np.ndarray,
    p2: np.ndarray,
    p3: np.ndarray,
    z_offset: float,
    uv_scale: float = 3.0,
) -> float:
    """Emit a road-hugging upward-facing quad guaranteed >= z_offset above Road surface.

    Checks all 4 corners + quad centroid against the exact triangulated Road mesh so
    crests never poke through or Z-fight. Returns minimum clearance above Road (m).
    """
    corners_xy = np.vstack([p0, p1, p2, p3])
    mid_xy = corners_xy.mean(axis=0)
    tri0_xy = (p0 + p1 + p2) / 3.0
    tri1_xy = (p0 + p2 + p3) / 3.0
    zs = road.z_at(np.vstack([corners_xy, mid_xy[None, :], tri0_xy[None, :], tri1_xy[None, :]]))
    zc = zs[:4]
    crest_lift = max(
        0.0,
        float(zs[4] - zc.mean()),
        float(zs[5] - (zc[0] + zc[1] + zc[2]) / 3.0),
        float(zs[6] - (zc[0] + zc[2] + zc[3]) / 3.0),
    )
    z_final = zc + z_offset + crest_lift

    pts3 = [(float(corners_xy[i, 0]), float(corners_xy[i, 1]), float(z_final[i])) for i in range(4)]
    uvs = [(float(corners_xy[i, 0] / uv_scale), float(corners_xy[i, 1] / uv_scale)) for i in range(4)]
    builder.add_quad(role, pts3, uvs, want_normal=(0.0, 0.0, 1.0))
    return float(min(z_final - zc))


# ---------------------------------------------------------------------------
# 1. Additive Rain-Mist Halos (MistHalo_*)
# ---------------------------------------------------------------------------
def build_mist_halos(
    builder: ChunkBuilder,
    road: RoadSurface,
    district: dict,
    downtown: dict,
    routes: list[dict],
    core_zone: sh.Geometry,
) -> dict:
    """Generate crossed vertical billboard radial glow quads at streetlights & signals."""
    halo_positions: list[tuple[float, float, float, float, str]] = []  # (x, y, z, radius, kind)
    placed_xy: list[tuple[float, float]] = []

    def too_close(x: float, y: float, min_dist: float) -> bool:
        for px, py in placed_xy:
            if (x - px) ** 2 + (y - py) ** 2 < min_dist * min_dist:
                return True
        return False

    # 1a. Core Yaletown SpotLight street_lights
    for sl in district.get("street_lights", []):
        x, y, z = sl[0] / 100.0, sl[1] / 100.0, sl[2] / 100.0
        halo_positions.append((x, y, z, 2.65, "yaletown_spotlight"))
        placed_xy.append((x, y))

    # 1b. All Yaletown LampHead streetlamps (skip any already covered by street_lights)
    for comp in extract_components(district["meshes"]["LampHead"]):
        ctr = comp.mean(axis=0)
        x, y, z = float(ctr[0]), float(ctr[1]), float(ctr[2])
        if not too_close(x, y, 2.5):
            halo_positions.append((x, y, z - 0.10, 2.45, "yaletown_lamp"))
            placed_xy.append((x, y))

    # 1c. Yaletown signal_heads (deduplicated per mast within 4.0 m)
    for sh_item in downtown.get("signal_heads", []):
        p = sh_item["pos"]
        x, y, z = p[0] / 100.0, p[1] / 100.0, p[2] / 100.0
        gz = road.z_at(np.array([x, y]))
        # Keep bottom edge >= gz + 3.4 m so halos never encroach on car/bus height
        r = min(1.85, max(1.35, (z - gz) - 3.40))
        if not too_close(x, y, 4.5):
            halo_positions.append((x, y, z, r, "yaletown_signal"))
            placed_xy.append((x, y))

    # 1d. Sampled Downtown corridor streetlights (major arterials outside core Yaletown)
    major_corridors = (
        "Granville", "Robson", "Davie", "Burrard", "Georgia", "Hornby",
        "Richards", "Dunsmuir", "Pacific", "Seymour", "Homer", "Cambie",
        "Denman", "Thurlow", "Alberni", "Nelson", "Smithe", "Helmcken", "Beach",
    )
    side_toggle = 1
    for l in routes:
        st = l.get("street", "")
        if not any(k in st for k in major_corridors):
            continue
        pts_xy = np.asarray(l["pts"], dtype=np.float64)[:, :2] / 100.0
        ls = sh.LineString(pts_xy)
        if ls.length < 28.0:
            continue
        spacing = 46.0 if any(k in st for k in ("Granville", "Robson", "Davie", "Georgia", "Burrard", "Pacific")) else 62.0
        d = 18.0
        while d < ls.length - 14.0:
            pt = ls.interpolate(d)
            p_prev = ls.interpolate(max(0.0, d - 1.0))
            p_next = ls.interpolate(min(ls.length, d + 1.0))
            tx, ty = p_next.x - p_prev.x, p_next.y - p_prev.y
            tl = math.hypot(tx, ty) or 1.0
            nx, ny = -ty / tl, tx / tl
            lx = pt.x + side_toggle * 5.25 * nx
            ly = pt.y + side_toggle * 5.25 * ny
            side_toggle *= -1
            d += spacing
            if core_zone.contains(sh.Point(lx, ly)):
                continue
            if too_close(lx, ly, 26.0):
                continue
            gz = road.z_at(np.array([lx, ly]))
            halo_positions.append((lx, ly, gz + 7.10, 2.55, "downtown_lamp"))
            placed_xy.append((lx, ly))

    # 1e. Key Downtown signalized intersections (Granville, Robson, Davie, Georgia, Burrard)
    node_streets: dict[tuple[int, int], set[str]] = defaultdict(set)
    node_xy: dict[tuple[int, int], list[tuple[float, float]]] = defaultdict(list)
    for l in routes:
        pts = l["pts"]
        for p in (pts[0], pts[-1]):
            x, y = p[0] / 100.0, p[1] / 100.0
            k = (round(x), round(y))
            node_streets[k].add(l["street"])
            node_xy[k].append((x, y))

    signal_corridors = {"Granville St", "Robson St", "Davie St", "W Georgia St", "Burrard St"}
    for k, sts in node_streets.items():
        if len(sts) < 2 or not (sts & signal_corridors):
            continue
        arr = np.asarray(node_xy[k], dtype=np.float64)
        ix, iy = float(arr[:, 0].mean()), float(arr[:, 1].mean())
        if core_zone.contains(sh.Point(ix, iy)):
            continue
        if too_close(ix, iy, 18.0):
            continue
        gz = road.z_at(np.array([ix, iy]))
        halo_positions.append((ix, iy, gz + 6.15, 2.15, "downtown_signal"))
        placed_xy.append((ix, iy))

    # Emit 2 crossed vertical quads (at 45 deg and 135 deg aligned to downtown grid) per halo
    uv_full = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
    min_bottom_clear = 999.0
    kind_counts = Counter()
    for x, y, z, r, kind in halo_positions:
        gz = road.z_at(np.array([x, y]))
        # Safety guard: ensure bottom of halo card stays >= 3.2 m above asphalt
        z_bot = z - r
        if z_bot < gz + 3.20:
            r = max(1.0, z - (gz + 3.20))
            z_bot = z - r
        min_bottom_clear = min(min_bottom_clear, z_bot - gz)
        kind_counts[kind] += 1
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
            builder.add_quad("MistHalo", pts, uv_full, want_normal=(nx, ny, 0.0))

    builder.counts["mist_halos"] = len(halo_positions)
    return {"total": len(halo_positions), "by_kind": dict(kind_counts), "min_bottom_clearance_m": round(min_bottom_clear, 2)}


# ---------------------------------------------------------------------------
# 2. Vancouver Trolleybus Overhead Catenary Wires (TrolleyWire_*)
# ---------------------------------------------------------------------------
def _emit_wire_ribbon(
    builder: ChunkBuilder,
    a: np.ndarray,
    b: np.ndarray,
    width: float,
) -> None:
    """Emit a slender crossed ribbon (horizontal + vertical) between 3D points a and b."""
    d = b - a
    L = float(np.linalg.norm(d))
    if L < 0.05:
        return
    hw = width * 0.5
    # Horizontal cross-vector perpendicular to segment in XY
    hl = math.hypot(float(d[0]), float(d[1]))
    if hl > 1e-4:
        rx, ry = -float(d[1]) / hl * hw, float(d[0]) / hl * hw
    else:
        rx, ry = hw, 0.0

    # Plane 1: horizontal ribbon (visible from below looking up)
    pts_h = [
        (float(a[0] - rx), float(a[1] - ry), float(a[2])),
        (float(a[0] + rx), float(a[1] + ry), float(a[2])),
        (float(b[0] + rx), float(b[1] + ry), float(b[2])),
        (float(b[0] - rx), float(b[1] - ry), float(b[2])),
    ]
    uvs = [(0.0, 0.0), (1.0, 0.0), (1.0, L), (0.0, L)]
    builder.add_quad("TrolleyWire", pts_h, uvs, want_normal=(0.0, 0.0, -1.0))

    # Plane 2: vertical ribbon (visible horizontally down the street corridor)
    pts_v = [
        (float(a[0]), float(a[1]), float(a[2] - hw)),
        (float(a[0]), float(a[1]), float(a[2] + hw)),
        (float(b[0]), float(b[1]), float(b[2] + hw)),
        (float(b[0]), float(b[1]), float(b[2] - hw)),
    ]
    builder.add_quad("TrolleyWire", pts_v, uvs, want_normal=(rx, ry, 0.0))


def build_trolley_wires(
    builder: ChunkBuilder,
    road: RoadSurface,
    corridor_lines: dict[str, list[np.ndarray]],
) -> dict:
    """Generate twin bidirectional overhead contact wires + cross-span hangers on Granville, Robson, Davie."""
    # Two pairs of positive/negative DC contact wires (0.60 m pair spacing, centered at +/- 1.65 m)
    wire_offsets = (-1.95, -1.35, 1.35, 1.95)
    total_len_m = 0.0
    span_count = 0
    min_wire_clear = 999.0

    for st_name in ("Granville", "Robson", "Davie"):
        for raw_xy in corridor_lines[st_name]:
            pts_xy = resample_polyline(raw_xy, max_step=12.0)
            if len(pts_xy) < 2:
                continue
            norms = right_normals(pts_xy)
            seg_len = float(np.linalg.norm(np.diff(pts_xy, axis=0), axis=1).sum())
            total_len_m += seg_len

            # Continuous twin-pair contact wires following exact HRDEM/Road grade at +5.70 m
            center_z = road.z_at(pts_xy)
            for off in wire_offsets:
                wxy = pts_xy + norms * off
                wz = road.z_at(wxy) + WIRE_Z_HEIGHT
                # Keep wire smoothly aligned to max(center_z, local_z) + 5.70 so cambered crowns stay >= 5.70 m
                wz = np.maximum(wz, center_z + WIRE_Z_HEIGHT)
                min_wire_clear = min(min_wire_clear, float((wz - road.z_at(wxy)).min()))
                w3 = np.column_stack([wxy, wz])
                for i in range(len(w3) - 1):
                    _emit_wire_ribbon(builder, w3[i], w3[i + 1], WIRE_RIBBON_W)

            # Periodic cross-span suspension cables + vertical frog insulator droppers every ~26 m
            ls = sh.LineString(pts_xy)
            if ls.length >= 20.0:
                n_spans = max(1, int(round(ls.length / 26.0)))
                for k in range(n_spans):
                    d = ls.length * (k + 0.5) / n_spans
                    pt = ls.interpolate(d)
                    p_prev = ls.interpolate(max(0.0, d - 1.0))
                    p_next = ls.interpolate(min(ls.length, d + 1.0))
                    tx, ty = p_next.x - p_prev.x, p_next.y - p_prev.y
                    tl = math.hypot(tx, ty) or 1.0
                    nx, ny = -ty / tl, tx / tl
                    cx, cy = pt.x, pt.y
                    cz = float(road.z_at(np.array([cx, cy])))

                    # Gently arched cross-span cable from -5.1 m to +5.1 m (pole-to-pole / facade anchors)
                    span_pts = []
                    for s_off, arch in ((-5.1, 0.36), (-1.65, 0.22), (1.65, 0.22), (5.1, 0.36)):
                        sx, sy = cx + nx * s_off, cy + ny * s_off
                        sz = max(cz, float(road.z_at(np.array([sx, sy])))) + WIRE_Z_HEIGHT + arch
                        span_pts.append(np.array([sx, sy, sz], dtype=np.float64))
                    for i in range(len(span_pts) - 1):
                        _emit_wire_ribbon(builder, span_pts[i], span_pts[i + 1], 0.024)

                    # Short vertical insulator droppers connecting span wire down to contact wires
                    for off in wire_offsets:
                        dx_p, dy_p = cx + nx * off, cy + ny * off
                        base_z = max(cz, float(road.z_at(np.array([dx_p, dy_p])))) + WIRE_Z_HEIGHT
                        _emit_wire_ribbon(
                            builder,
                            np.array([dx_p, dy_p, base_z], dtype=np.float64),
                            np.array([dx_p, dy_p, base_z + 0.24], dtype=np.float64),
                            0.024,
                        )
                    span_count += 1

    builder.counts["trolley_corridor_m"] = round(total_len_m, 1)
    builder.counts["trolley_cross_spans"] = span_count
    return {
        "corridor_length_m": round(total_len_m, 1),
        "cross_spans": span_count,
        "min_wire_clearance_m": round(min_wire_clear, 3),
    }


# ---------------------------------------------------------------------------
# 3. Vancouver Emerald-Green Separated Bike Lanes (BikeLaneGreen_*)
#    & Crisp White Stop Bars / Lane Arrows / Crosswalks (RoadMarkings_*)
# ---------------------------------------------------------------------------
def build_bike_lanes_and_markings(
    builder: ChunkBuilder,
    road: RoadSurface,
    corridor_lines: dict[str, list[np.ndarray]],
    intersections: set[tuple[int, int]],
    core_zone: sh.Geometry,
) -> dict:
    """Generate emerald-green separated bike lanes and white stop bars / lane arrows / crosswalks."""
    # Canonical street directions so each separated bike lane stays on one consistent side:
    # Richards (NW curb), Hornby (NW curb), Dunsmuir (SW curb), Pacific (south/waterfront side)
    bike_canon = {
        "Richards": (-1.0, 1.0),
        "Hornby": (-1.0, 1.0),
        "Dunsmuir": (1.0, 1.0),
        "Pacific": (-1.0, 0.35),
    }

    bike_len_m = 0.0
    min_bike_clear = 999.0
    min_mark_clear = 999.0

    # 3a. Emerald-green separated bike-lane strips (+3.30 m to +4.65 m, width 1.35 m)
    #     plus crisp white separation buffer line (+3.02 m to +3.18 m) in RoadMarkings
    for st_name, ref_dir in bike_canon.items():
        for raw_xy in corridor_lines[st_name]:
            oriented = orient_polyline(raw_xy, ref_dir)
            # Trim 8.5 m back from intersection nodes so green paint never Z-fights crosswalks
            trimmed = trim_polyline(oriented, 8.5, 8.5)
            if trimmed is None:
                continue
            pts_xy = resample_polyline(trimmed, max_step=4.0)
            if len(pts_xy) < 2:
                continue
            norms = right_normals(pts_xy)
            bike_len_m += float(np.linalg.norm(np.diff(pts_xy, axis=0), axis=1).sum())

            inner_g = pts_xy + norms * 3.30
            outer_g = pts_xy + norms * 4.65
            inner_w = pts_xy + norms * 3.02
            outer_w = pts_xy + norms * 3.18

            for i in range(len(pts_xy) - 1):
                c_g = road_strip_quad(
                    builder, road, "BikeLaneGreen",
                    inner_g[i], outer_g[i], outer_g[i + 1], inner_g[i + 1],
                    z_offset=BIKE_Z_OFFSET, uv_scale=3.0,
                )
                min_bike_clear = min(min_bike_clear, c_g)

                c_w = road_strip_quad(
                    builder, road, "RoadMarkings",
                    inner_w[i], outer_w[i], outer_w[i + 1], inner_w[i + 1],
                    z_offset=MARKING_Z_OFFSET, uv_scale=3.0,
                )
                min_mark_clear = min(min_mark_clear, c_w)

    # 3b. Stop bars, lane arrows, and Downtown zebra crosswalks on Robson, Granville, Davie
    stop_bars = 0
    crosswalks = 0
    arrows = 0

    def emit_rect_marking(cx: float, cy: float, ux: float, uy: float, length: float, width: float) -> None:
        nonlocal min_mark_clear
        nx, ny = -uy, ux
        hl, hw = length * 0.5, width * 0.5
        c0 = np.array([cx - ux * hl - nx * hw, cy - uy * hl - ny * hw])
        c1 = np.array([cx + ux * hl - nx * hw, cy + uy * hl - ny * hw])
        c2 = np.array([cx + ux * hl + nx * hw, cy + uy * hl + ny * hw])
        c3 = np.array([cx - ux * hl + nx * hw, cy - uy * hl + ny * hw])
        cl = road_strip_quad(builder, road, "RoadMarkings", c0, c1, c2, c3, z_offset=MARKING_Z_OFFSET, uv_scale=2.5)
        min_mark_clear = min(min_mark_clear, cl)

    def emit_lane_arrow(cx: float, cy: float, ux: float, uy: float) -> None:
        """Crisp white straight-ahead painted driving-lane arrow (3 tris: shaft quad + head tri)."""
        nonlocal min_mark_clear, arrows
        nx, ny = -uy, ux
        # Shaft: 2.3 m long x 0.28 m wide behind arrow center
        emit_rect_marking(cx - ux * 0.55, cy - uy * 0.55, ux, uy, 2.30, 0.28)
        # Triangular head: base at +0.60 m, tip at +1.85 m, half-width 0.55 m
        p_tip = np.array([cx + ux * 1.85, cy + uy * 1.85])
        p_l = np.array([cx + ux * 0.55 - nx * 0.55, cy + uy * 0.55 - ny * 0.55])
        p_r = np.array([cx + ux * 0.55 + nx * 0.55, cy + uy * 0.55 + ny * 0.55])
        pts_2d = np.vstack([p_tip, p_l, p_r])
        zs = road.z_at(pts_2d) + MARKING_Z_OFFSET
        min_mark_clear = min(min_mark_clear, MARKING_Z_OFFSET)
        pts3 = [(float(pts_2d[i, 0]), float(pts_2d[i, 1]), float(zs[i])) for i in range(3)]
        uvs = [(float(pts_2d[i, 0] / 2.5), float(pts_2d[i, 1] / 2.5)) for i in range(3)]
        builder.add_tri("RoadMarkings", pts3, uvs, want_normal=(0.0, 0.0, 1.0))
        arrows += 1

    for st_name in ("Robson", "Granville", "Davie"):
        for raw_xy in corridor_lines[st_name]:
            ls = sh.LineString(raw_xy)
            if ls.length < 26.0:
                continue
            # Check both approaching directions (start->end approaching end, and end->start approaching start)
            for rev in (False, True):
                seg = raw_xy[::-1] if rev else raw_xy
                ls_dir = sh.LineString(seg)
                end_pt = seg[-1]
                end_key = (round(float(end_pt[0])), round(float(end_pt[1])))
                is_inter = end_key in intersections

                if is_inter:
                    # Approach direction toward intersection
                    p_stop = ls_dir.interpolate(ls_dir.length - 7.6)
                    p_back = ls_dir.interpolate(ls_dir.length - 8.6)
                    ux, uy = p_stop.x - p_back.x, p_stop.y - p_back.y
                    ul = math.hypot(ux, uy) or 1.0
                    ux, uy = ux / ul, uy / ul
                    nx, ny = -uy, ux

                    # Skip stop bar/crosswalk inside core Yaletown where core Paint already painted crosswalks
                    in_core = core_zone.contains(sh.Point(p_stop.x, p_stop.y))
                    if not in_core:
                        # Stop bar across approaching right-hand lane (+0.35 m to +4.35 m)
                        sb_x = p_stop.x + nx * 2.35
                        sb_y = p_stop.y + ny * 2.35
                        emit_rect_marking(sb_x, sb_y, ux, uy, 0.55, 4.00)
                        stop_bars += 1

                        # Zebra crosswalk bars (6 crisp bars at 4.4 m back from intersection center)
                        p_cw = ls_dir.interpolate(ls_dir.length - 4.4)
                        for lat in (-3.35, -2.01, -0.67, 0.67, 2.01, 3.35):
                            emit_rect_marking(p_cw.x + nx * lat, p_cw.y + ny * lat, ux, uy, 2.35, 0.46)
                        crosswalks += 1

                    # Painted driving-lane forward arrow at 15.5 m back from intersection
                    if ls_dir.length >= 34.0:
                        p_arr = ls_dir.interpolate(ls_dir.length - 15.5)
                        p_arr_b = ls_dir.interpolate(ls_dir.length - 16.5)
                        ax, ay = p_arr.x - p_arr_b.x, p_arr.y - p_arr_b.y
                        al = math.hypot(ax, ay) or 1.0
                        ax, ay = ax / al, ay / al
                        anx, any_ = -ay, ax
                        if not core_zone.contains(sh.Point(p_arr.x, p_arr.y)):
                            emit_lane_arrow(p_arr.x + anx * 2.35, p_arr.y + any_ * 2.35, ax, ay)

                # Mid-block lane arrow on longer blocks (>= 88 m)
                if ls_dir.length >= 88.0:
                    d_mid = ls_dir.length * 0.50
                    p_m = ls_dir.interpolate(d_mid)
                    p_mb = ls_dir.interpolate(d_mid - 1.0)
                    ax, ay = p_m.x - p_mb.x, p_m.y - p_mb.y
                    al = math.hypot(ax, ay) or 1.0
                    ax, ay = ax / al, ay / al
                    anx, any_ = -ay, ax
                    if not core_zone.contains(sh.Point(p_m.x, p_m.y)):
                        emit_lane_arrow(p_m.x + anx * 2.35, p_m.y + any_ * 2.35, ax, ay)

    builder.counts["bike_lane_m"] = round(bike_len_m, 1)
    builder.counts["stop_bars"] = stop_bars
    builder.counts["crosswalks"] = crosswalks
    builder.counts["lane_arrows"] = arrows
    return {
        "bike_lane_length_m": round(bike_len_m, 1),
        "stop_bars": stop_bars,
        "crosswalks": crosswalks,
        "lane_arrows": arrows,
        "min_bike_clearance_m": round(min_bike_clear, 4),
        "min_marking_clearance_m": round(min_mark_clear, 4),
    }


# ---------------------------------------------------------------------------
# 4. Upgraded Layered Wet Tree Foliage (FoliageCard_*)
# ---------------------------------------------------------------------------
def build_tree_foliage_cards(
    builder: ChunkBuilder,
    road: RoadSurface,
    district: dict,
) -> dict:
    """Generate multi-tier crossed + tilted wet leaf-cluster cards on all Yaletown street trees."""
    trunks = extract_components(district["meshes"]["TreeTrunk"])
    canopies = extract_components(district["meshes"]["TreeCanopy"])

    tr_ctrs = np.array([c.mean(axis=0) for c in trunks], dtype=np.float64)
    tr_tree = cKDTree(tr_ctrs[:, :2])

    # Group canopy shells to their parent street tree trunk (strictly within 1.0 m so low planters are excluded)
    tree_canopies: dict[int, list[np.ndarray]] = defaultdict(list)
    for comp in canopies:
        ctr = comp.mean(axis=0)
        dist, idx = tr_tree.query(ctr[:2])
        if dist <= 1.0:
            tree_canopies[int(idx)].append(comp)

    uv_full = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
    rng = random.Random(1104)
    cards_total = 0
    min_foliage_clear = 999.0

    for t_idx, comps in sorted(tree_canopies.items()):
        all_v = np.vstack(comps)
        cx = float(tr_ctrs[t_idx, 0])
        cy = float(tr_ctrs[t_idx, 1])
        gz = float(road.z_at(np.array([cx, cy])))

        # Combined canopy bounds; enforce bottom clearance >= gz + 2.55 m
        z_lo = max(float(all_v[:, 2].min()), gz + 2.55)
        z_hi = max(float(all_v[:, 2].max()), z_lo + 1.80)
        H = z_hi - z_lo
        R = max(1.15, float(max(all_v[:, 0].max() - all_v[:, 0].min(), all_v[:, 1].max() - all_v[:, 1].min())) * 0.5)
        min_foliage_clear = min(min_foliage_clear, z_lo - gz)

        base_yaw = rng.uniform(0.0, 180.0)

        # 3 vertical multi-tier crossed card layers (lower skirt, lush mid crown, upper peak)
        tiers = [
            # (z_bot_frac, z_top_frac, radius_mul, yaw_offset, count)
            (0.02, 0.56, 1.18, 0.0,  4),
            (0.30, 0.84, 1.02, 22.5, 4),
            (0.58, 1.06, 0.72, 45.0, 3),
        ]
        for f0, f1, r_mul, yaw_off, n_cards in tiers:
            zb = z_lo + f0 * H
            zt = z_lo + f1 * H
            rad_w = R * r_mul
            for k in range(n_cards):
                ang = math.radians(base_yaw + yaw_off + (180.0 * k / n_cards))
                ux, uy = math.cos(ang) * rad_w, math.sin(ang) * rad_w
                nx, ny = -math.sin(ang), math.cos(ang)
                # Slight radial jitter for organic layered silhouette
                jx = rng.uniform(-0.14, 0.14) * R
                jy = rng.uniform(-0.14, 0.14) * R
                pts = [
                    (cx + jx - ux, cy + jy - uy, zb),
                    (cx + jx + ux, cy + jy + uy, zb),
                    (cx + jx + ux, cy + jy + uy, zt),
                    (cx + jx - ux, cy + jy - uy, zt),
                ]
                builder.add_quad("FoliageCard", pts, uv_full, want_normal=(nx, ny, 0.0))
                cards_total += 1

        # 4 gently pitched umbrella/bough leaf cards (catch overhead streetlamp wet specular)
        for k in range(4):
            ang = math.radians(base_yaw + 90.0 * k + rng.uniform(-12.0, 12.0))
            dx, dy = math.cos(ang), math.sin(ang)
            px, py = -dy, dx  # tangential width axis
            bw = R * 0.92
            bl_in = R * 0.15
            bl_out = R * 1.18
            z_in = z_lo + H * (0.48 + 0.12 * (k % 2))
            z_out = max(gz + 2.60, z_in - H * 0.18)
            pts = [
                (cx + dx * bl_in - px * bw, cy + dy * bl_in - py * bw, z_in),
                (cx + dx * bl_in + px * bw, cy + dy * bl_in + py * bw, z_in),
                (cx + dx * bl_out + px * bw, cy + dy * bl_out + py * bw, z_out),
                (cx + dx * bl_out - px * bw, cy + dy * bl_out - py * bw, z_out),
            ]
            builder.add_quad("FoliageCard", pts, uv_full, want_normal=(dx * 0.25, dy * 0.25, 0.95))
            cards_total += 1

    builder.counts["trees_upgraded"] = len(tree_canopies)
    builder.counts["foliage_cards"] = cards_total
    return {
        "trees_upgraded": len(tree_canopies),
        "foliage_cards": cards_total,
        "min_foliage_clearance_m": round(min_foliage_clear, 2),
    }


# ---------------------------------------------------------------------------
# Main Offline Build & Verification
# ---------------------------------------------------------------------------
def main() -> None:
    district = json.loads((HERE / "district.json").read_text(encoding="utf8"))
    routes = json.loads((HERE / "routes.json").read_text(encoding="utf8"))
    downtown = json.loads((ROOT / "Content/Yaletown/Data/downtown.json").read_text(encoding="utf8"))
    profiles = json.loads((HERE.parent / "Yaletown/profiles.json").read_text(encoding="utf8"))["profiles"]

    road = RoadSurface(district["meshes"]["Road"])

    # Core Yaletown polygon (union of core street profiles buffered by 16 m)
    core_lines = [sh.LineString([pt[:2] for pt in p["xyz"]]) for p in profiles if p.get("mode") != "plaza"]
    core_zone = sh.union_all([l.buffer(16.0, quad_segs=3) for l in core_lines])
    sh.prepare(core_zone)

    # Gather continuous corridor polylines (Downtown routes.json + Core Yaletown profiles.json)
    target_corridors = ("Granville", "Robson", "Davie", "Richards", "Hornby", "Dunsmuir", "Pacific")
    corridor_lines: dict[str, list[np.ndarray]] = {k: [] for k in target_corridors}

    for l in routes:
        st = l.get("street", "")
        for key in target_corridors:
            if key.lower() in st.lower():
                corridor_lines[key].append(np.asarray(l["pts"], dtype=np.float64)[:, :2] / 100.0)
                break

    for p in profiles:
        st = p.get("street", "")
        if st in ("Davie", "Richards", "Pacific"):
            corridor_lines[st].append(np.asarray([pt[:2] for pt in p["xyz"]], dtype=np.float64))

    # Build intersection set from all routes + core profiles
    node_streets: dict[tuple[int, int], set[str]] = defaultdict(set)
    for l in routes:
        pts = l["pts"]
        for pt in (pts[0], pts[-1]):
            node_streets[(round(pt[0] / 100.0), round(pt[1] / 100.0))].add(l["street"])
    for p in profiles:
        xyz = p["xyz"]
        st = p.get("street", "")
        for pt in (xyz[0], xyz[-1]):
            node_streets[(round(pt[0]), round(pt[1]))].add(st)
    intersections = {k for k, v in node_streets.items() if len(v) >= 2}

    builder = ChunkBuilder()

    mist_stats = build_mist_halos(builder, road, district, downtown, routes, core_zone)
    wire_stats = build_trolley_wires(builder, road, corridor_lines)
    bike_mark_stats = build_bike_lanes_and_markings(builder, road, corridor_lines, intersections, core_zone)
    foliage_stats = build_tree_foliage_cards(builder, road, district)

    # Post-build verification: finite coords, UV match, LH upward winding on horizontal roles, tri budget
    role_tris: Counter = Counter()
    role_chunks: Counter = Counter()
    total_tris = 0
    total_verts = 0
    for key, m in builder.meshes.items():
        role = key.split("_")[0]
        nv = len(m["v"])
        nt = len(m["t"])
        nuv = len(m["uv"])
        assert nv > 0 and nt > 0, f"Empty mesh chunk {key}"
        assert nuv == nv, f"UV count mismatch in {key}: {nuv} != {nv}"
        v_arr = np.asarray(m["v"], dtype=np.float64)
        t_arr = np.asarray(m["t"], dtype=np.int32)
        uv_arr = np.asarray(m["uv"], dtype=np.float64)
        assert np.isfinite(v_arr).all() and np.isfinite(uv_arr).all(), f"Non-finite values in {key}"
        assert t_arr.min() >= 0 and t_arr.max() < nv, f"Out-of-range tri index in {key}"

        if role in ("BikeLaneGreen", "RoadMarkings"):
            p0, p1, p2 = v_arr[t_arr[:, 0]], v_arr[t_arr[:, 1]], v_arr[t_arr[:, 2]]
            nlh = np.cross(p2 - p0, p1 - p0)
            assert (nlh[:, 2] > 0.0).all(), f"Downward-facing horizontal tri in {key}"

        role_tris[role] += nt
        role_chunks[role] += 1
        total_tris += nt
        total_verts += nv

    assert total_tris < MAX_TRI_BUDGET, f"Triangle budget exceeded: {total_tris} >= {MAX_TRI_BUDGET}"
    assert bike_mark_stats["min_bike_clearance_m"] >= 0.025, f"Bike lane Z-fight risk: {bike_mark_stats}"
    assert bike_mark_stats["min_marking_clearance_m"] >= 0.030, f"Road marking Z-fight risk: {bike_mark_stats}"
    assert wire_stats["min_wire_clearance_m"] >= 5.65, f"Trolley wire clearance too low: {wire_stats}"
    assert mist_stats["min_bottom_clearance_m"] >= 3.15, f"Mist halo clearance too low: {mist_stats}"
    assert foliage_stats["min_foliage_clearance_m"] >= 2.50, f"Foliage clearance too low: {foliage_stats}"

    payload = {
        "meshes": dict(builder.meshes),
        "counts": dict(builder.counts),
        "meta": {
            "chunk_size_m": CHUNK_M,
            "grid_origin_m": [-GRID_OX, -GRID_OY],
            "collision_profile": "NoCollision",
            "cast_shadow": False,
            "material_map": {
                "MistHalo": "M_MistHalo",
                "TrolleyWire": "M_TrolleyWire",
                "BikeLaneGreen": "M_BikeLaneGreen",
                "RoadMarkings": "M_Paint",
                "FoliageCard": "M_FoliageCard",
            },
            "role_chunks": dict(role_chunks),
            "role_tris": dict(role_tris),
            "total_chunks": len(builder.meshes),
            "total_verts": total_verts,
            "total_tris": total_tris,
            "stats": {
                "mist_halos": mist_stats,
                "trolley_wires": wire_stats,
                "bike_and_markings": bike_mark_stats,
                "foliage_cards": foliage_stats,
            },
        },
    }

    out_path = HERE / "street_detail11.json"
    out_path.write_text(json.dumps(payload, separators=(",", ":"), allow_nan=False), encoding="utf8")

    print(f"Wrote {out_path} ({out_path.stat().st_size / 1_048_576:.2f} MB)")
    print(f"Total chunks: {len(builder.meshes)}, total verts: {total_verts:,}, total tris: {total_tris:,} (budget < {MAX_TRI_BUDGET:,})")
    for role in ("MistHalo", "TrolleyWire", "BikeLaneGreen", "RoadMarkings", "FoliageCard"):
        print(f"  {role:15s}: {role_chunks[role]:2d} chunks, {role_tris[role]:6,d} tris")
    print("Clearance verification:")
    print(f"  MistHalo bottom min clearance   : +{mist_stats['min_bottom_clearance_m']:.2f} m above road (halos={mist_stats['total']}, {mist_stats['by_kind']})")
    print(f"  TrolleyWire min clearance       : +{wire_stats['min_wire_clearance_m']:.3f} m above road ({wire_stats['corridor_length_m']} m, {wire_stats['cross_spans']} spans)")
    print(f"  BikeLaneGreen min clearance     : +{bike_mark_stats['min_bike_clearance_m']:.4f} m above road ({bike_mark_stats['bike_lane_length_m']} m)")
    print(f"  RoadMarkings min clearance      : +{bike_mark_stats['min_marking_clearance_m']:.4f} m above road (stop_bars={bike_mark_stats['stop_bars']}, crosswalks={bike_mark_stats['crosswalks']}, arrows={bike_mark_stats['lane_arrows']})")
    print(f"  FoliageCard bottom min clearance: +{foliage_stats['min_foliage_clearance_m']:.2f} m above road ({foliage_stats['trees_upgraded']} trees, {foliage_stats['foliage_cards']} cards)")


if __name__ == "__main__":
    main()
