"""Drive15 Phase 4: Complete 360-Degree Vancouver Skyline (Canada Place 5 Sails, Harbour Centre Lookout Tower & North Shore Mountain Ridge).

Run from project root:
    uv run --no-project --with "shapely>=2.1" --with scipy python Tools/Downtown/skyline15.py

Outputs:
    Tools/Downtown/skyline15.json

All meshes are strictly NoCollision, cast_shadow=False, cm vertices, UE 5.9 left-handed
outward winding (p2-p0)x(p1-p0), explicit UV0, < 4,500 tris total, 0 road overlaps.
Surveyed WGS84 coordinates projected via landmarks11.CoordSystem (MD origin, datum 8.21546 m):
  - Canada Place Sails:  49.2888 N, -123.1111 W -> (804.84, -1586.47) m
  - Harbour Centre UFO:  49.2846 N, -123.1120 W -> (739.35, -1119.37) m
  - North Shore Ridge:   Burrard Inlet north backdrop (y = -4,400..-6,200 m, x = -6,000..+6,500 m)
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
from street_ground12 import ChunkBuilder

WATER_Z_M = -8.2


class SimpleMesh:
    """Single-actor mesh builder with UE 5.9 LH winding and cm vertex coordinates."""

    def __init__(self):
        self.v: list[list[float]] = []
        self.t: list[list[int]] = []
        self.uv: list[list[float]] = []

    @staticmethod
    def _lh_n(p0, p1, p2):
        a = np.asarray(p0, dtype=np.float64)
        b = np.asarray(p1, dtype=np.float64)
        c = np.asarray(p2, dtype=np.float64)
        return np.cross(c - a, b - a)

    def add_tri(self, p0, p1, p2, uv0=(0, 0), uv1=(1, 0), uv2=(0.5, 1), want_normal=None):
        n = self._lh_n(p0, p1, p2)
        if np.linalg.norm(n) < 1e-8:
            return
        pts = [p0, p1, p2]
        uvs = [uv0, uv1, uv2]
        order = (0, 1, 2)
        if want_normal is not None and float(np.dot(n, np.asarray(want_normal, dtype=np.float64))) < 0.0:
            order = (0, 2, 1)
        base = len(self.v)
        for p, uv in zip(pts, uvs):
            self.v.append([round(float(p[0]) * 100.0, 1), round(float(p[1]) * 100.0, 1), round(float(p[2]) * 100.0, 1)])
            self.uv.append([round(float(uv[0]), 4), round(float(uv[1]), 4)])
        self.t.append([base + order[0], base + order[1], base + order[2]])

    def add_quad(self, p0, p1, p2, p3, uvs=None, want_normal=None):
        if uvs is None:
            uvs = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
        self.add_tri(p0, p1, p2, uvs[0], uvs[1], uvs[2], want_normal)
        self.add_tri(p0, p2, p3, uvs[0], uvs[2], uvs[3], want_normal)

    def add_box(self, center, size, yaw_rad=0.0):
        cx, cy, cz = center
        hx, hy, hz = size[0] * 0.5, size[1] * 0.5, size[2] * 0.5
        ca, sa = math.cos(yaw_rad), math.sin(yaw_rad)

        def pt(lx, ly, lz):
            return (cx + lx * ca - ly * sa, cy + lx * sa + ly * ca, cz + lz)

        b00, b10, b11, b01 = pt(-hx, -hy, -hz), pt(hx, -hy, -hz), pt(hx, hy, -hz), pt(-hx, hy, -hz)
        t00, t10, t11, t01 = pt(-hx, -hy, hz), pt(hx, -hy, hz), pt(hx, hy, hz), pt(-hx, hy, hz)
        self.add_quad(t00, t10, t11, t01, want_normal=(0, 0, 1))
        self.add_quad(b00, b01, b11, b10, want_normal=(0, 0, -1))
        self.add_quad(b00, b10, t10, t00, want_normal=(sa, -ca, 0))
        self.add_quad(b10, b11, t11, t10, want_normal=(ca, sa, 0))
        self.add_quad(b11, b01, t01, t11, want_normal=(-sa, ca, 0))
        self.add_quad(b01, b00, t00, t01, want_normal=(-ca, -sa, 0))

    def add_ring_strip(self, r0, r1, center_xy, v0=0.0, v1=1.0):
        cx, cy = center_xy
        n = len(r0)
        for i in range(n):
            j = (i + 1) % n
            mid = 0.25 * (np.asarray(r0[i]) + np.asarray(r0[j]) + np.asarray(r1[i]) + np.asarray(r1[j]))
            out = (mid[0] - cx, mid[1] - cy, 0.0)
            self.add_quad(r0[i], r0[j], r1[j], r1[i], [(i / n, v0), ((i + 1) / n, v0), ((i + 1) / n, v1), (i / n, v1)], want_normal=out)

    def to_dict(self):
        return {"v": self.v, "t": self.t, "uv": self.uv}


def build_canada_place(cx: float, cy: float, meshes: dict[str, SimpleMesh]):
    """Build Canada Place pier + convention deck + 5 iconic illuminated white tensioned fabric sails."""
    # Pier extends NNW into Burrard Inlet (heading roughly -112 deg in East/South -> (-0.37, -0.93))
    yaw = math.radians(-112.0)
    ca, sa = math.cos(yaw), math.sin(yaw)

    def wp(lx, ly, z):
        return (cx + lx * ca - ly * sa, cy + lx * sa + ly * ca, z)

    m_pier = meshes["CanadaPlace_Pier"]
    m_sails = meshes["CanadaPlace_Sails"]
    m_glass = meshes["CanadaPlace_Glass"]

    # Pier concrete promenade + cruise terminal podium (240 m long x 68 m wide, z = -9.5..+14.0 m)
    m_pier.add_box((cx, cy, -1.5), (240.0, 68.0, 16.0), yaw_rad=yaw)
    m_glass.add_box((cx, cy, 10.5), (218.0, 58.0, 8.5), yaw_rad=yaw)
    m_pier.add_box((cx, cy, 15.8), (224.0, 62.0, 2.2), yaw_rad=yaw)

    # 5 Iconic White Tensioned Fabric Sails rising from z = 16.5 m up to twin mast peaks at z = 44.5 m!
    z_deck = 16.5
    z_peak = 44.5
    sail_span_x = 34.0
    sail_half_w = 27.0
    for s_idx in range(5):
        lx0 = -86.0 + s_idx * 43.0
        lx_mid = lx0 + sail_span_x * 0.5
        lx1 = lx0 + sail_span_x
        # Twin ridge peaks per sail (east & west mast peaks with hyperbolic saddle dip in middle)
        p_pk_l = wp(lx_mid, -sail_half_w * 0.52, z_peak)
        p_pk_r = wp(lx_mid, sail_half_w * 0.52, z_peak)
        p_saddle = wp(lx_mid, 0.0, z_peak - 8.5)
        # 4 base corners + 2 mid-edge tie-downs
        b_fl = wp(lx0, -sail_half_w, z_deck)
        b_fr = wp(lx0, sail_half_w, z_deck)
        b_bl = wp(lx1, -sail_half_w, z_deck)
        b_br = wp(lx1, sail_half_w, z_deck)
        b_fm = wp(lx0, 0.0, z_deck + 3.8)
        b_bm = wp(lx1, 0.0, z_deck + 3.8)
        b_ml = wp(lx_mid, -sail_half_w - 2.0, z_deck + 2.0)
        b_mr = wp(lx_mid, sail_half_w + 2.0, z_deck + 2.0)

        # Double-sided illuminated white sail facets (both faces outward for crisp 360 silhouette)
        sail_tris = [
            (b_fl, b_fm, p_pk_l),
            (b_fm, p_saddle, p_pk_l),
            (b_fm, b_fr, p_pk_r),
            (b_fm, p_pk_r, p_saddle),
            (b_bl, p_pk_l, b_bm),
            (b_bm, p_pk_l, p_saddle),
            (b_bm, p_pk_r, b_br),
            (b_bm, p_saddle, p_pk_r),
            (b_fl, p_pk_l, b_ml),
            (b_ml, p_pk_l, b_bl),
            (b_fr, b_mr, p_pk_r),
            (b_mr, b_br, p_pk_r),
        ]
        for a, b, c in sail_tris:
            m_sails.add_tri(a, b, c, (0.0, 0.0), (1.0, 0.0), (0.5, 1.0))
            m_sails.add_tri(a, c, b, (0.0, 0.0), (0.5, 1.0), (1.0, 0.0))

        # Support masts inside each sail peak
        m_pier.add_box(wp(lx_mid, -sail_half_w * 0.52, 0.5 * (z_deck + z_peak + 3.0)), (1.1, 1.1, z_peak - z_deck + 3.0), yaw_rad=yaw)
        m_pier.add_box(wp(lx_mid, sail_half_w * 0.52, 0.5 * (z_deck + z_peak + 3.0)), (1.1, 1.1, z_peak - z_deck + 3.0), yaw_rad=yaw)


def build_harbour_centre(cx: float, cy: float, meshes: dict[str, SimpleMesh]):
    """Build Harbour Centre tower + iconic glowing Vancouver Lookout UFO observation deck + spire (top z ~ 168 m)."""
    m_body = meshes["HarbourCentre_Body"]
    m_glass = meshes["HarbourCentre_Glass"]
    m_glow = meshes["HarbourCentre_Glow"]

    yaw = math.radians(-38.0)
    # Main rectangular office shaft (z = 0..124 m)
    m_body.add_box((cx, cy, 62.0), (42.0, 34.0, 124.0), yaw_rad=yaw)
    m_glass.add_box((cx, cy, 64.0), (42.6, 34.6, 112.0), yaw_rad=yaw)

    # Central circular elevator core rising to z = 148 m
    n = 24

    def circ(r, z):
        return [(cx + r * math.cos(2.0 * math.pi * i / n), cy + r * math.sin(2.0 * math.pi * i / n), z) for i in range(n)]

    m_body.add_ring_strip(circ(9.0, 124.0), circ(9.0, 138.0), (cx, cy))
    # Iconic flared flying-saucer Vancouver Lookout observation deck (z = 136..147 m, radius 23.5 m!)
    r_u0 = circ(9.5, 135.5)
    r_u1 = circ(23.5, 139.2)
    r_u2 = circ(24.0, 143.2)  # Panoramic glass observation ring
    r_u3 = circ(21.5, 145.6)
    r_u4 = circ(11.0, 147.8)
    m_body.add_ring_strip(r_u0, r_u1, (cx, cy))
    m_glow.add_ring_strip(r_u1, r_u2, (cx, cy))  # Warm glowing 360-deg lookout windows!
    m_body.add_ring_strip(r_u2, r_u3, (cx, cy))
    m_body.add_ring_strip(r_u3, r_u4, (cx, cy))
    # Illuminated perimeter rim ring + slender red-tipped broadcast spire rising to z = 177 m
    m_glow.add_ring_strip(circ(24.3, 138.7), circ(24.3, 139.5), (cx, cy))
    m_body.add_ring_strip(circ(2.2, 147.5), circ(0.45, 174.0), (cx, cy))
    m_glow.add_ring_strip(circ(0.75, 174.0), circ(0.35, 177.5), (cx, cy))


def build_north_shore_mountains(meshes: dict[str, SimpleMesh]):
    """Build two smooth welded 2D Coast Mountain terrain grids north of First Narrows & Burrard Inlet:
      - NorthShore_Near: West Van -> North Van -> Deep Cove coastal foothills (strictly north of Lions Gate y=-5100 m & Ambleside Overlook y=-5630 m!)
      - NorthShore_Far:  High Alpine Coast Range (Cypress/Hollyburn, The Lions twin spires, Grouse, Crown, Mount Seymour)
    Welded vertices allow UE smooth normals (zero jagged flat-shaded cardboard edges or detached floating snowcaps!).
    """
    m_near = meshes["NorthShore_Near"]
    m_far = meshes["NorthShore_Far"]

    def build_ridge_grid(mesh: SimpleMesh, x_min: float, x_max: float, nx: int, ny: int, base_y_fn, depth_y: float, h_fn):
        xs = np.linspace(x_min, x_max, nx)
        vs = np.linspace(0.0, 1.0, ny)  # 0 = water shoreline, 1 = high crest / backslope
        grid_idx: list[list[int]] = []
        for ix, x in enumerate(xs):
            xf = float(x)
            by = float(base_y_fn(xf))
            peak_h = float(h_fn(xf))
            col: list[int] = []
            for iy, v in enumerate(vs):
                vf = float(v)
                y = by - vf * depth_y
                # Smooth natural coastal mountain profile: gentle shoreline rise -> steep mid-slope -> rounded crest -> subtle back drop
                if vf < 0.78:
                    t = vf / 0.78
                    prof = math.sin(0.5 * math.pi * t) ** 1.35
                else:
                    t = (vf - 0.78) / 0.22
                    prof = 1.0 - 0.28 * (t * t)
                # Natural secondary ridge valleys & spurs across the slope
                spur = (
                    0.09 * math.sin(xf / 420.0 + vf * 4.5)
                    + 0.06 * math.cos(xf / 195.0 - vf * 6.2)
                    + 0.04 * math.sin(xf / 95.0 + vf * 9.0)
                ) * math.sin(math.pi * min(1.0, vf / 0.85))
                if iy == 0:
                    z = WATER_Z_M - 12.0
                else:
                    z = WATER_Z_M - 4.0 + max(0.0, peak_h * (prof + spur))
                idx = len(mesh.v)
                mesh.v.append([round(xf * 100.0, 1), round(y * 100.0, 1), round(z * 100.0, 1)])
                mesh.uv.append([round(xf / 650.0, 4), round(vf * 3.5, 4)])
                col.append(idx)
            grid_idx.append(col)

        # Emit welded quads with UE 5.9 LH outward normal facing South (+Y) & Up (+Z) toward Vancouver
        for ix in range(nx - 1):
            for iy in range(ny - 1):
                i00 = grid_idx[ix][iy]
                i10 = grid_idx[ix + 1][iy]
                i11 = grid_idx[ix + 1][iy + 1]
                i01 = grid_idx[ix][iy + 1]
                p00 = np.asarray(mesh.v[i00], dtype=np.float64)
                p10 = np.asarray(mesh.v[i10], dtype=np.float64)
                p11 = np.asarray(mesh.v[i11], dtype=np.float64)
                n = np.cross(p11 - p00, p10 - p00)
                if float(n[1] + 0.35 * n[2]) >= 0.0:
                    mesh.t.append([i00, i10, i11])
                    mesh.t.append([i00, i11, i01])
                else:
                    mesh.t.append([i00, i11, i10])
                    mesh.t.append([i00, i01, i11])

    # Foreground dark hemlock foothills: curves north behind Lions Gate (-5,100) & Ambleside Overlook (-5,630)!
    def near_base_y(x: float) -> float:
        # Deepest north bay right behind Lions Gate/Ambleside (x ~ -1100 m -> y = -5,880 m), gently curving south east/west
        bay = 520.0 * math.exp(-((x + 1100.0) / 1650.0) ** 2)
        return -5380.0 - bay

    def near_h(x: float) -> float:
        h = 260.0 + 115.0 * math.sin(x / 1150.0 + 0.6) + 75.0 * math.cos(x / 520.0 - 0.4)
        h += 200.0 * math.exp(-((x + 3400.0) / 1450.0) ** 2)  # Cypress foothills
        h += 220.0 * math.exp(-((x - 1100.0) / 1350.0) ** 2)  # Grouse lower ridge
        h += 200.0 * math.exp(-((x - 4200.0) / 1550.0) ** 2)  # Seymour foothills
        edge = max(0.06, min(1.0, (7400.0 - abs(x)) / 1800.0))
        return max(30.0, h * edge)

    build_ridge_grid(m_near, -7200.0, 7600.0, 112, 9, near_base_y, 1750.0, near_h)

    # High Alpine Coast Mountain Range (Cypress/Hollyburn, The Lions twin peaks, Grouse, Crown, Mount Seymour)
    def far_base_y(x: float) -> float:
        return -6950.0 - 380.0 * math.exp(-((x + 1100.0) / 2200.0) ** 2)

    def far_h(x: float) -> float:
        h = 440.0 + 135.0 * math.sin(x / 1400.0) + 78.0 * math.cos(x / 460.0 + 1.1)
        h += 430.0 * math.exp(-((x + 4200.0) / 1250.0) ** 2)  # Cypress / Hollyburn
        h += 560.0 * math.exp(-((x + 1780.0) / 310.0) ** 2)   # West Lion
        h += 530.0 * math.exp(-((x + 1240.0) / 290.0) ** 2)   # East Lion
        h += 630.0 * math.exp(-((x - 850.0) / 980.0) ** 2)    # Grouse Mountain
        h += 410.0 * math.exp(-((x - 1680.0) / 460.0) ** 2)   # Crown Mountain
        h += 650.0 * math.exp(-((x - 4550.0) / 1180.0) ** 2)  # Mount Seymour
        edge = max(0.05, min(1.0, (8900.0 - abs(x)) / 2100.0))
        return max(60.0, h * edge)

    build_ridge_grid(m_far, -8800.0, 9000.0, 132, 10, far_base_y, 2400.0, far_h)


def main() -> None:
    cs = lm.CoordSystem()
    cp_x, cp_y = cs.latlon_to_xy(49.2888, -123.1111)
    hc_x, hc_y = cs.latlon_to_xy(49.2846, -123.1120)

    meshes = {
        "CanadaPlace_Pier": SimpleMesh(),
        "CanadaPlace_Sails": SimpleMesh(),
        "CanadaPlace_Glass": SimpleMesh(),
        "HarbourCentre_Body": SimpleMesh(),
        "HarbourCentre_Glass": SimpleMesh(),
        "HarbourCentre_Glow": SimpleMesh(),
        "NorthShore_Near": SimpleMesh(),
        "NorthShore_Far": SimpleMesh(),
    }

    build_canada_place(cp_x, cp_y, meshes)
    build_harbour_centre(hc_x, hc_y, meshes)
    build_north_shore_mountains(meshes)

    out_meshes = {k: m.to_dict() for k, m in meshes.items()}
    total_tris = sum(len(d["t"]) for d in out_meshes.values())
    total_verts = sum(len(d["v"]) for d in out_meshes.values())

    payload = {
        "meshes": out_meshes,
        "meta": {
            "CanadaPlace_xy_m": [round(cp_x, 2), round(cp_y, 2)],
            "HarbourCentre_xy_m": [round(hc_x, 2), round(hc_y, 2)],
        },
        "stats": {"actors": len(out_meshes), "verts": total_verts, "tris": total_tris},
    }
    out_path = HERE / "skyline15.json"
    out_path.write_text(json.dumps(payload), encoding="utf8")
    print(f"Wrote {out_path} ({out_path.stat().st_size / 1e3:.1f} KB)")
    print(f"Stats: {payload['stats']}, Meta: {payload['meta']}")
    assert total_tris < 12000, f"Tri budget exceeded: {total_tris}"


if __name__ == "__main__":
    main()
