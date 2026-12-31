"""Offline generator for Drive11 Surveyed Vancouver Landmarks & Waterfront.

Outputs Tools/Downtown/landmarks11.json with strictly < 12,000 total triangles,
NoCollision decorative meshes, exact City of Vancouver local coordinates
(X=East, Y=South, Z=Up from MD Mainland/Davie, datum 8.21546 m; vertex coords
exported in UE cm = m * 100), UE 5.9 left-handed winding ((p2-p0) x (p1-p0) =
outward normal), and overlap_shell_ids for suppressing Drive08 generic shells.

Run:
    uv run --no-project --with "shapely>=2.1" --with scipy --with pyproj python Tools/Downtown/landmarks11.py
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import shapely as sh
from scipy.spatial import cKDTree


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CORE = HERE.parent / "Yaletown"

# Surveyed WGS84 coordinates (lat, lon)
SURVEYED = {
    "BCPlace":        (49.2768, -123.1120),
    "RogersArena":    (49.2778, -123.1088),
    "ScienceWorld":   (49.2734, -123.1038),
    "VancouverHouse": (49.2747, -123.1310),
}

WATER_Z_M = -8.2  # Sea level relative to datum 8.21546 m


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf8"))


def save_json(path: Path, data: dict) -> None:
    path.write_text(
        json.dumps(data, default=float, allow_nan=False, separators=(",", ":")),
        encoding="utf8",
    )


class CoordSystem:
    """Exact local metre projection matching Tools/Downtown/build.py."""

    def __init__(self):
        network = read_json(CORE / "network.json")
        profiles = read_json(CORE / "profiles.json")
        self.lon0, self.lat0 = network["nodes"]["MD"]["lonlat"]
        self.datum_m = float(profiles["datum_m"])
        q = 1.0 - 0.00669437999014 * math.sin(math.radians(self.lat0)) ** 2
        self.east = math.pi / 180.0 * 6378137.0 * math.cos(math.radians(self.lat0)) / math.sqrt(q)
        self.south = math.pi / 180.0 * 6378137.0 * (1.0 - 0.00669437999014) / (q ** 1.5)

    def lonlat_to_xy(self, lon: float, lat: float) -> tuple[float, float]:
        return ((lon - self.lon0) * self.east, (self.lat0 - lat) * self.south)

    def latlon_to_xy(self, lat: float, lon: float) -> tuple[float, float]:
        return self.lonlat_to_xy(lon, lat)


class MeshBuilder:
    """Builds UE 5.9 left-handed meshes in metres and exports cm vertices + UVs.

    UE 5.9 GeometryScript left-handed rule:
        For triangle (p0, p1, p2), outward normal = (p2 - p0) x (p1 - p0).
    """

    def __init__(self, material_name: str):
        self.material_name = material_name
        self.v: list[tuple[float, float, float]] = []
        self.t: list[tuple[int, int, int]] = []
        self.uv: list[tuple[float, float]] = []

    def add_tri(
        self,
        p0,
        p1,
        p2,
        uv0=(0.0, 0.0),
        uv1=(1.0, 0.0),
        uv2=(1.0, 1.0),
        outward_hint=None,
    ) -> None:
        a = np.asarray(p0, dtype=float)
        b = np.asarray(p1, dtype=float)
        c = np.asarray(p2, dtype=float)
        n = np.cross(c - a, b - a)
        norm = float(np.linalg.norm(n))
        if norm < 1e-8:
            return
        if outward_hint is not None:
            h = np.asarray(outward_hint, dtype=float)
            if float(np.dot(n, h)) < 0.0:
                b, c = c, b
                uv1, uv2 = uv2, uv1
        base = len(self.v)
        self.v.extend([(float(a[0]), float(a[1]), float(a[2])),
                       (float(b[0]), float(b[1]), float(b[2])),
                       (float(c[0]), float(c[1]), float(c[2]))])
        self.uv.extend([(float(uv0[0]), float(uv0[1])),
                        (float(uv1[0]), float(uv1[1])),
                        (float(uv2[0]), float(uv2[1]))])
        self.t.append((base, base + 1, base + 2))

    def add_quad(
        self,
        p0,
        p1,
        p2,
        p3,
        uv0=(0.0, 0.0),
        uv1=(0.0, 1.0),
        uv2=(1.0, 1.0),
        uv3=(1.0, 0.0),
        outward_hint=None,
    ) -> None:
        a = np.asarray(p0, dtype=float)
        b = np.asarray(p1, dtype=float)
        c = np.asarray(p2, dtype=float)
        d = np.asarray(p3, dtype=float)
        # Ensure consistent winding for both triangles of the quad
        n = np.cross(c - a, b - a)
        if outward_hint is not None and float(np.dot(n, np.asarray(outward_hint, dtype=float))) < 0.0:
            a, b, c, d = a, d, c, b
            uv0, uv1, uv2, uv3 = uv0, uv3, uv2, uv1
        base = len(self.v)
        self.v.extend([
            (float(a[0]), float(a[1]), float(a[2])),
            (float(b[0]), float(b[1]), float(b[2])),
            (float(c[0]), float(c[1]), float(c[2])),
            (float(d[0]), float(d[1]), float(d[2])),
        ])
        self.uv.extend([
            (float(uv0[0]), float(uv0[1])),
            (float(uv1[0]), float(uv1[1])),
            (float(uv2[0]), float(uv2[1])),
            (float(uv3[0]), float(uv3[1])),
        ])
        if float(np.linalg.norm(np.cross(c - a, b - a))) >= 1e-8:
            self.t.append((base, base + 1, base + 2))
        if float(np.linalg.norm(np.cross(d - a, c - a))) >= 1e-8:
            self.t.append((base, base + 2, base + 3))

    def add_ring_strip(
        self,
        ring_bot: list[tuple[float, float, float]],
        ring_top: list[tuple[float, float, float]],
        v0: float = 0.0,
        v1: float = 1.0,
        u_repeats: float = 1.0,
        center_xy: tuple[float, float] | None = None,
        flip_inward: bool = False,
    ) -> None:
        """Connect two equal-length closed vertex rings (without repeating first pt)."""
        n = len(ring_bot)
        assert len(ring_top) == n and n >= 3
        if center_xy is None:
            pts = np.asarray(ring_bot, dtype=float)
            cx, cy = float(pts[:, 0].mean()), float(pts[:, 1].mean())
        else:
            cx, cy = center_xy
        for i in range(n):
            j = (i + 1) % n
            b0, b1 = np.asarray(ring_bot[i]), np.asarray(ring_bot[j])
            t0, t1 = np.asarray(ring_top[i]), np.asarray(ring_top[j])
            mid = 0.25 * (b0 + b1 + t0 + t1)
            # Outward hint perpendicular to edge and pointing away from center
            e_h = (b1 - b0) + (t1 - t0)
            e_v = (t0 - b0) + (t1 - b1)
            cand = np.cross(e_h, e_v)
            radial = np.array([mid[0] - cx, mid[1] - cy, 0.0])
            if np.linalg.norm(cand) < 1e-6:
                hint = radial
            else:
                hint = cand if float(np.dot(cand[:2], radial[:2])) >= 0.0 else -cand
            if flip_inward:
                hint = -hint
            u0 = u_repeats * (i / n)
            u1 = u_repeats * ((i + 1) / n)
            self.add_quad(b0, t0, t1, b1, (u0, v0), (u0, v1), (u1, v1), (u1, v0), outward_hint=hint)

    def add_cap_fan(
        self,
        ring: list[tuple[float, float, float]],
        center_pt: tuple[float, float, float],
        up: bool = True,
        uv_scale: float = 0.05,
    ) -> None:
        n = len(ring)
        c = np.asarray(center_pt, dtype=float)
        hint = np.array([0.0, 0.0, 1.0 if up else -1.0])
        for i in range(n):
            p0 = np.asarray(ring[i], dtype=float)
            p1 = np.asarray(ring[(i + 1) % n], dtype=float)
            self.add_tri(
                c,
                p0,
                p1,
                (0.5, 0.5),
                (0.5 + (p0[0] - c[0]) * uv_scale, 0.5 + (p0[1] - c[1]) * uv_scale),
                (0.5 + (p1[0] - c[0]) * uv_scale, 0.5 + (p1[1] - c[1]) * uv_scale),
                outward_hint=hint,
            )

    def add_oriented_box(
        self,
        center: tuple[float, float, float],
        size: tuple[float, float, float],
        yaw_rad: float = 0.0,
        include_bottom: bool = False,
        uv_scale: float = 0.1,
    ) -> None:
        """Add an oriented rectangular box (lx, ly, lz) centered at `center`."""
        cx, cy, cz = center
        hx, hy, hz = size[0] * 0.5, size[1] * 0.5, size[2] * 0.5
        ca, sa = math.cos(yaw_rad), math.sin(yaw_rad)

        def pt(lx, ly, lz):
            return (cx + lx * ca - ly * sa, cy + lx * sa + ly * ca, cz + lz)

        b = [pt(-hx, -hy, -hz), pt(hx, -hy, -hz), pt(hx, hy, -hz), pt(-hx, hy, -hz)]
        t = [pt(-hx, -hy, hz), pt(hx, -hy, hz), pt(hx, hy, hz), pt(-hx, hy, hz)]
        # 4 side walls
        for i in range(4):
            j = (i + 1) % 4
            mid = 0.5 * (np.asarray(b[i]) + np.asarray(t[j]))
            hint = mid - np.asarray(center)
            hint[2] = 0.0
            w = float(np.linalg.norm(np.asarray(b[j]) - np.asarray(b[i])))
            self.add_quad(
                b[i], t[i], t[j], b[j],
                (0.0, 0.0), (0.0, size[2] * uv_scale),
                (w * uv_scale, size[2] * uv_scale), (w * uv_scale, 0.0),
                outward_hint=hint,
            )
        # Top face
        self.add_quad(
            t[0], t[1], t[2], t[3],
            (0.0, 0.0), (size[0] * uv_scale, 0.0),
            (size[0] * uv_scale, size[1] * uv_scale), (0.0, size[1] * uv_scale),
            outward_hint=(0.0, 0.0, 1.0),
        )
        if include_bottom:
            self.add_quad(
                b[0], b[3], b[2], b[1],
                (0.0, 0.0), (0.0, size[1] * uv_scale),
                (size[0] * uv_scale, size[1] * uv_scale), (size[0] * uv_scale, 0.0),
                outward_hint=(0.0, 0.0, -1.0),
            )

    def add_tapered_strut(
        self,
        p_start,
        p_end,
        r_start: float,
        r_end: float,
        sides: int = 4,
        cap_top: bool = True,
    ) -> None:
        """Add an N-sided tapered strut/mast/cable between two 3D points."""
        a = np.asarray(p_start, dtype=float)
        b = np.asarray(p_end, dtype=float)
        axis = b - a
        length = float(np.linalg.norm(axis))
        if length < 1e-4:
            return
        u_dir = axis / length
        ref = np.array([0.0, 0.0, 1.0]) if abs(u_dir[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
        side1 = np.cross(u_dir, ref)
        side1 /= np.linalg.norm(side1)
        side2 = np.cross(u_dir, side1)
        ring_a, ring_b = [], []
        for i in range(sides):
            ang = 2.0 * math.pi * i / sides + math.pi / sides
            d = math.cos(ang) * side1 + math.sin(ang) * side2
            ring_a.append(a + r_start * d)
            ring_b.append(b + r_end * d)
        for i in range(sides):
            j = (i + 1) % sides
            mid = 0.25 * (ring_a[i] + ring_a[j] + ring_b[i] + ring_b[j])
            axis_pt = a + float(np.dot(mid - a, u_dir)) * u_dir
            hint = mid - axis_pt
            self.add_quad(
                ring_a[i], ring_b[i], ring_b[j], ring_a[j],
                (i / sides, 0.0), (i / sides, 1.0), ((i + 1) / sides, 1.0), ((i + 1) / sides, 0.0),
                outward_hint=hint,
            )
        if cap_top and sides >= 3:
            if sides == 3:
                self.add_tri(ring_b[0], ring_b[1], ring_b[2], outward_hint=u_dir)
            elif sides == 4:
                self.add_quad(ring_b[0], ring_b[1], ring_b[2], ring_b[3], outward_hint=u_dir)

    def add_polygon_flat(
        self,
        poly: sh.Polygon,
        z: float,
        up: bool = True,
        uv_scale: float = 0.02,
    ) -> None:
        """Triangulate any Shapely Polygon (with or without holes) at elevation z."""
        hint = (0.0, 0.0, 1.0 if up else -1.0)
        tris = sh.constrained_delaunay_triangles(poly)
        for t in sh.get_parts(tris):
            if t.geom_type != "Polygon" or t.area < 1e-4:
                continue
            coords = list(t.exterior.coords)[:3]
            if len(coords) < 3:
                continue
            p0 = (coords[0][0], coords[0][1], z)
            p1 = (coords[1][0], coords[1][1], z)
            p2 = (coords[2][0], coords[2][1], z)
            self.add_tri(
                p0, p1, p2,
                (p0[0] * uv_scale, p0[1] * uv_scale),
                (p1[0] * uv_scale, p1[1] * uv_scale),
                (p2[0] * uv_scale, p2[1] * uv_scale),
                outward_hint=hint,
            )

    def export_cm(self) -> dict:
        return {
            "v": [[round(x * 100.0, 1), round(y * 100.0, 1), round(z * 100.0, 1)] for x, y, z in self.v],
            "t": [[int(i0), int(i1), int(i2)] for i0, i1, i2 in self.t],
            "uv": [[round(u, 4), round(v, 4)] for u, v in self.uv],
        }


def ellipse_ring(
    cx: float,
    cy: float,
    a: float,
    b: float,
    angle_rad: float,
    z: float,
    n: int,
    z_scallop: float = 0.0,
    scallop_freq: int = 0,
) -> list[tuple[float, float, float]]:
    ca, sa = math.cos(angle_rad), math.sin(angle_rad)
    pts = []
    for i in range(n):
        th = 2.0 * math.pi * i / n
        lx = a * math.cos(th)
        ly = b * math.sin(th)
        wx = cx + lx * ca - ly * sa
        wy = cy + lx * sa + ly * ca
        dz = z_scallop * math.cos(scallop_freq * th) if scallop_freq else 0.0
        pts.append((wx, wy, z + dz))
    return pts


def superellipse_ring(
    cx: float,
    cy: float,
    a: float,
    b: float,
    angle_rad: float,
    z: float,
    n: int,
    power: float = 3.2,
) -> list[tuple[float, float, float]]:
    ca, sa = math.cos(angle_rad), math.sin(angle_rad)
    exp = 2.0 / power
    pts = []
    for i in range(n):
        th = 2.0 * math.pi * i / n
        ct, st = math.cos(th), math.sin(th)
        lx = a * math.copysign(abs(ct) ** exp, ct)
        ly = b * math.copysign(abs(st) ** exp, st)
        wx = cx + lx * ca - ly * sa
        wy = cy + lx * sa + ly * ca
        pts.append((wx, wy, z))
    return pts


def build_bc_place(
    cx: float,
    cy: float,
    angle_rad: float,
    builders: dict[str, MeshBuilder],
) -> tuple[sh.Polygon, dict]:
    """Build BC Place Stadium with elliptical bowl, 36 angled cable-suspension masts,
    translucent tensioned roof membrane, and multi-tone Northern Lights LED roof ring.
    """
    n_seg = 36
    # Fits strictly inside City footprint 24832062 (271.7 x 214.8 m) with >10 m street clearance
    a0, b0 = 112.0, 90.0
    z_skirt = -6.5   # Buried below Pacific Blvd (-4.0 m) so zero floating
    z_podium = 16.0
    z_glass_top = 31.0
    z_cornice = 35.5

    m_conc = builders["BCPlace_Bowl"]
    m_glass = builders["BCPlace_Glass"]
    m_ring = builders["BCPlace_Ring"]
    m_mem = builders["BCPlace_Membrane"]
    m_mast = builders["BCPlace_Masts"]

    # 1. Elliptical concourse concrete podium, stepped plaza collar, 36 structural ribs & 8 illuminated Gate A-H entry portals!
    r_skirt = ellipse_ring(cx, cy, a0, b0, angle_rad, z_skirt, n_seg)
    r_pod = ellipse_ring(cx, cy, a0, b0, angle_rad, z_podium, n_seg)
    r_pod_in = ellipse_ring(cx, cy, a0 - 2.2, b0 - 2.0, angle_rad, z_podium + 0.6, n_seg)
    m_conc.add_ring_strip(r_skirt, r_pod, 0.0, 2.0, u_repeats=18.0, center_xy=(cx, cy))
    m_conc.add_ring_strip(r_pod, r_pod_in, 0.0, 0.5, u_repeats=18.0, center_xy=(cx, cy))

    # Stepped granite/concrete perimeter concourse plaza collar (+4.5 m apron grounding BC Place into Pacific Blvd)
    r_plz_in = ellipse_ring(cx, cy, a0 - 0.5, b0 - 0.5, angle_rad, 0.8, n_seg)
    r_plz_out = ellipse_ring(cx, cy, a0 + 4.8, b0 + 4.2, angle_rad, 0.8, n_seg)
    r_plz_skirt = ellipse_ring(cx, cy, a0 + 5.2, b0 + 4.6, angle_rad, z_skirt, n_seg)
    m_conc.add_ring_strip(r_plz_in, r_plz_out, 0.0, 0.5, u_repeats=24.0, center_xy=(cx, cy))
    m_conc.add_ring_strip(r_plz_out, r_plz_skirt, 0.0, 0.8, u_repeats=24.0, center_xy=(cx, cy))

    # Mid-drum glazed concourse gallery band & horizontal concrete stringcourse
    r_mid_b = ellipse_ring(cx, cy, a0 + 0.45, b0 + 0.40, angle_rad, 7.2, n_seg)
    r_mid_t = ellipse_ring(cx, cy, a0 + 0.45, b0 + 0.40, angle_rad, 12.6, n_seg)
    m_glass.add_ring_strip(r_mid_b, r_mid_t, 0.0, 1.0, u_repeats=36.0, center_xy=(cx, cy))

    ca_p, sa_p = math.cos(angle_rad), math.sin(angle_rad)
    for i in range(n_seg):
        th = 2.0 * math.pi * i / n_seg
        ct, st = math.cos(th), math.sin(th)
        def _ep(sa_v, sb_v, z):
            lx, ly = sa_v * ct, sb_v * st
            return (cx + lx * ca_p - ly * sa_p, cy + lx * sa_p + ly * ca_p, z)
        # 36 projecting vertical structural piers dividing the lower concourse drum cleanly
        m_conc.add_tapered_strut(_ep(a0 + 0.9, b0 + 0.8, z_skirt), _ep(a0 + 1.2, b0 + 1.0, z_podium + 0.4), r_start=1.15, r_end=0.95, sides=4, cap_top=True)
        # 8 grand illuminated Gate A-H entry portals spaced evenly around the stadium plaza
        if i % 4 == 2:
            th2 = 2.0 * math.pi * ((i + 1) % n_seg) / n_seg
            ct2, st2 = math.cos(th2), math.sin(th2)
            def _ep2(sa_v, sb_v, z):
                lx, ly = sa_v * ct2, sb_v * st2
                return (cx + lx * ca_p - ly * sa_p, cy + lx * sa_p + ly * ca_p, z)
            # Dark glazed entrance bay + cantilevered steel portal canopy + glowing gate transom strip
            p00, p10 = _ep(a0 + 0.5, b0 + 0.45, 0.8), _ep2(a0 + 0.5, b0 + 0.45, 0.8)
            p11, p01 = _ep2(a0 + 0.5, b0 + 0.45, 6.2), _ep(a0 + 0.5, b0 + 0.45, 6.2)
            out_n = (ct * ca_p - st * sa_p, ct * sa_p + st * ca_p, 0.0)
            m_glass.add_quad(p00, p10, p11, p01, outward_hint=out_n)
            # Projecting Gate canopy slab
            c00, c10 = _ep(a0 + 0.2, b0 + 0.2, 6.3), _ep2(a0 + 0.2, b0 + 0.2, 6.3)
            c11, c01 = _ep2(a0 + 4.6, b0 + 4.0, 6.6), _ep(a0 + 4.6, b0 + 4.0, 6.6)
            m_mast.add_quad(c00, c10, c11, c01, outward_hint=(0.0, 0.0, 1.0))
            m_mast.add_quad(c00, c01, c11, c10, outward_hint=(0.0, 0.0, -1.0))
            # Illuminated gate header bar (warm stadium accent)
            g00, g10 = _ep(a0 + 4.55, b0 + 3.95, 6.15), _ep2(a0 + 4.55, b0 + 3.95, 6.15)
            g11, g01 = _ep2(a0 + 4.65, b0 + 4.05, 6.68), _ep(a0 + 4.65, b0 + 4.05, 6.68)
            m_ring.add_quad(g00, g10, g11, g01, outward_hint=out_n)

    # 2. Glazed upper concourse drum flaring slightly outward
    r_g_top = ellipse_ring(cx, cy, a0 + 3.5, b0 + 3.0, angle_rad, z_glass_top, n_seg)
    m_glass.add_ring_strip(r_pod_in, r_g_top, 0.0, 1.5, u_repeats=18.0, center_xy=(cx, cy))

    # 3. Upper compression ring cornice
    r_c_top = ellipse_ring(cx, cy, a0 + 4.5, b0 + 3.8, angle_rad, z_cornice, n_seg)
    r_c_in = ellipse_ring(cx, cy, a0 - 1.0, b0 - 1.0, angle_rad, z_cornice + 1.0, n_seg)
    m_conc.add_ring_strip(r_g_top, r_c_top, 0.0, 0.5, u_repeats=18.0, center_xy=(cx, cy))
    m_conc.add_ring_strip(r_c_top, r_c_in, 0.0, 0.4, u_repeats=18.0, center_xy=(cx, cy))

    # 4. Glowing Multi-Tone Northern Lights LED Roof Ring (exterior fascia band + upper crown halo)
    r_led_b = ellipse_ring(cx, cy, a0 + 4.8, b0 + 4.1, angle_rad, 28.8, n_seg)
    r_led_t = ellipse_ring(cx, cy, a0 + 5.4, b0 + 4.6, angle_rad, 36.8, n_seg)
    m_ring.add_ring_strip(r_led_b, r_led_t, 0.0, 1.0, u_repeats=1.0, center_xy=(cx, cy))
    # Secondary inner crown LED halo visible from distant elevated approaches (Robson, Cambie, Yaletown)
    r_halo_b = ellipse_ring(cx, cy, a0 * 0.62, b0 * 0.62, angle_rad, 45.8, n_seg)
    r_halo_t = ellipse_ring(cx, cy, a0 * 0.58, b0 * 0.58, angle_rad, 49.4, n_seg)
    m_ring.add_ring_strip(r_halo_b, r_halo_t, 0.15, 0.95, u_repeats=1.0, center_xy=(cx, cy))

    # 5. Translucent tensioned cable-net roof membrane (pillowed scalloped dome)
    r_mem0 = ellipse_ring(cx, cy, a0 - 1.0, b0 - 1.0, angle_rad, z_cornice + 0.8, n_seg, z_scallop=0.6, scallop_freq=18)
    r_mem1 = ellipse_ring(cx, cy, a0 * 0.78, b0 * 0.78, angle_rad, 43.5, n_seg, z_scallop=0.9, scallop_freq=18)
    r_mem2 = ellipse_ring(cx, cy, a0 * 0.56, b0 * 0.56, angle_rad, 48.8, n_seg, z_scallop=0.5, scallop_freq=18)
    r_mem3 = ellipse_ring(cx, cy, a0 * 0.28, b0 * 0.28, angle_rad, 52.0, n_seg)
    m_mem.add_ring_strip(r_mem0, r_mem1, 0.0, 0.35, u_repeats=6.0, center_xy=(cx, cy))
    m_mem.add_ring_strip(r_mem1, r_mem2, 0.35, 0.70, u_repeats=6.0, center_xy=(cx, cy))
    m_mem.add_ring_strip(r_mem2, r_mem3, 0.70, 0.92, u_repeats=6.0, center_xy=(cx, cy))
    m_mem.add_cap_fan(r_mem3, (cx, cy, 53.8), up=True, uv_scale=0.01)

    # 6. 36 Angled Cable-Suspension Perimeter Masts + Primary Suspension Cables
    ca, sa = math.cos(angle_rad), math.sin(angle_rad)
    for i in range(n_seg):
        th = 2.0 * math.pi * i / n_seg
        ct, st = math.cos(th), math.sin(th)

        def ep(scale_a, scale_b, z):
            lx, ly = scale_a * ct, scale_b * st
            return (cx + lx * ca - ly * sa, cy + lx * sa + ly * ca, z)

        mast_base = ep(a0 + 2.5, b0 + 2.2, 31.0)
        mast_tip = ep(a0 + 10.5, b0 + 9.0, 62.5)   # Iconic angled outward lean to ~62.5 m
        inner_ring = ep(a0 * 0.56, b0 * 0.56, 49.0)
        backstay_anchor = ep(a0 + 4.0, b0 + 3.5, 16.5)

        # Tapered 4-sided structural white-steel mast
        m_mast.add_tapered_strut(mast_base, mast_tip, r_start=1.35, r_end=0.55, sides=4, cap_top=True)
        # Upper suspension cable from mast tip inward to roof tension ring (3-sided crisp silhouette)
        m_mast.add_tapered_strut(mast_tip, inner_ring, r_start=0.28, r_end=0.22, sides=3, cap_top=False)
        # Outer tie-down backstay cable
        m_mast.add_tapered_strut(mast_tip, backstay_anchor, r_start=0.22, r_end=0.20, sides=3, cap_top=False)

    footprint = sh.Polygon([(p[0], p[1]) for p in r_pod])
    meta = {
        "name": "BC Place Stadium",
        "lat": SURVEYED["BCPlace"][0],
        "lon": SURVEYED["BCPlace"][1],
        "local_xy_m": [round(cx, 2), round(cy, 2)],
        "base_z_m": z_skirt,
        "top_z_m": 62.5,
        "masts": n_seg,
    }
    return footprint, meta


def build_rogers_arena(
    cx: float,
    cy: float,
    angle_rad: float,
    builders: dict[str, MeshBuilder],
) -> tuple[sh.Polygon, dict]:
    """Build Rogers Arena NE of BC Place with sculpted curved-roof massing and
    warm concourse glazing bands.
    """
    n_seg = 28
    # Fits strictly inside City footprint 24840823 (98.8% nested, 8.8 m street centerline clearance)
    a0, b0 = 62.0, 46.0
    z_base = -6.5
    z_b1 = 5.5
    z_g1 = 11.2
    z_b2 = 15.0
    z_g2 = 20.8
    z_eave = 24.8

    m_conc = builders["Rogers_Body"]
    m_glass = builders["Rogers_Glazing"]
    m_steel = builders["Rogers_Trusses"]

    r0 = superellipse_ring(cx, cy, a0, b0, angle_rad, z_base, n_seg, 2.6)
    r1 = superellipse_ring(cx, cy, a0, b0, angle_rad, z_b1, n_seg, 2.6)
    r2 = superellipse_ring(cx, cy, a0 - 0.6, b0 - 0.6, angle_rad, z_g1, n_seg, 2.6)
    r3 = superellipse_ring(cx, cy, a0, b0, angle_rad, z_b2, n_seg, 2.6)
    r4 = superellipse_ring(cx, cy, a0 - 0.6, b0 - 0.6, angle_rad, z_g2, n_seg, 2.6)
    r5 = superellipse_ring(cx, cy, a0 + 0.8, b0 + 0.8, angle_rad, z_eave, n_seg, 2.6)

    # Concrete podium & spandrel tiers
    m_conc.add_ring_strip(r0, r1, 0.0, 1.5, u_repeats=12.0, center_xy=(cx, cy))
    m_conc.add_ring_strip(r2, r3, 0.0, 0.6, u_repeats=12.0, center_xy=(cx, cy))
    m_conc.add_ring_strip(r4, r5, 0.0, 0.6, u_repeats=12.0, center_xy=(cx, cy))

    # Warm concourse glazing bands (two continuous glowing ribbons)
    m_glass.add_ring_strip(r1, r2, 0.0, 1.0, u_repeats=14.0, center_xy=(cx, cy))
    m_glass.add_ring_strip(r3, r4, 0.0, 1.0, u_repeats=14.0, center_xy=(cx, cy))

    # Vertical exterior structural buttress ribs framing the glazing bands
    for i in range(0, n_seg, 2):
        p_bot = r0[i]
        p_top = r5[i]
        m_steel.add_tapered_strut(
            (p_bot[0], p_bot[1], z_b1 - 1.0),
            (p_top[0], p_top[1], z_eave + 0.5),
            r_start=0.85,
            r_end=0.75,
            sides=4,
            cap_top=True,
        )

    # Sculpted curved-roof arena vault (doubly-curved barrel dome rising to z = 33.8 m)
    r_v1 = superellipse_ring(cx, cy, a0 * 0.78, b0 * 0.74, angle_rad, 29.2, n_seg, 3.0)
    r_v2 = superellipse_ring(cx, cy, a0 * 0.45, b0 * 0.38, angle_rad, 32.6, n_seg, 2.6)
    m_conc.add_ring_strip(r5, r_v1, 0.0, 0.5, u_repeats=8.0, center_xy=(cx, cy))
    m_conc.add_ring_strip(r_v1, r_v2, 0.5, 0.9, u_repeats=8.0, center_xy=(cx, cy))
    m_conc.add_cap_fan(r_v2, (cx, cy, 33.8), up=True, uv_scale=0.015)

    # Iconic arched roof steel truss spines spanning across the curved vault
    ca, sa = math.cos(angle_rad), math.sin(angle_rad)
    for frac in (-0.52, -0.26, 0.0, 0.26, 0.52):
        lx = frac * a0 * 0.85
        span_y = b0 * math.sqrt(max(0.15, 1.0 - (lx / a0) ** 2))
        arc_pts = []
        for s_idx in range(7):
            u = -1.0 + 2.0 * s_idx / 6.0
            ly = u * span_y * 0.96
            lz = z_eave + 0.8 + 9.4 * (1.0 - u * u) * (1.0 - 0.35 * frac * frac)
            wx = cx + lx * ca - ly * sa
            wy = cy + lx * sa + ly * ca
            arc_pts.append((wx, wy, lz))
        for k in range(len(arc_pts) - 1):
            m_steel.add_tapered_strut(arc_pts[k], arc_pts[k + 1], r_start=0.65, r_end=0.65, sides=3, cap_top=False)

    footprint = sh.Polygon([(p[0], p[1]) for p in r0])
    meta = {
        "name": "Rogers Arena",
        "lat": SURVEYED["RogersArena"][0],
        "lon": SURVEYED["RogersArena"][1],
        "local_xy_m": [round(cx, 2), round(cy, 2)],
        "base_z_m": z_base,
        "top_z_m": 34.4,
    }
    return footprint, meta


def icosphere_mesh(center: tuple[float, float, float], radius: float, subdiv: int = 2):
    """Generate an exact geodesic icosphere (subdiv=2 -> 320 triangular facets)."""
    phi = (1.0 + math.sqrt(5.0)) * 0.5
    raw_verts = [
        (-1, phi, 0), (1, phi, 0), (-1, -phi, 0), (1, -phi, 0),
        (0, -1, phi), (0, 1, phi), (0, -1, -phi), (0, 1, -phi),
        (phi, 0, -1), (phi, 0, 1), (-phi, 0, -1), (-phi, 0, 1),
    ]
    verts = [np.asarray(v, dtype=float) / np.linalg.norm(v) for v in raw_verts]
    faces = [
        (0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11),
        (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8),
        (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9),
        (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1),
    ]
    for _ in range(subdiv):
        mid_cache = {}
        new_faces = []

        def midpoint(i0, i1):
            key = (i0, i1) if i0 < i1 else (i1, i0)
            if key not in mid_cache:
                m = 0.5 * (verts[i0] + verts[i1])
                m = m / np.linalg.norm(m)
                mid_cache[key] = len(verts)
                verts.append(m)
            return mid_cache[key]

        for i0, i1, i2 in faces:
            a = midpoint(i0, i1)
            b = midpoint(i1, i2)
            c = midpoint(i2, i0)
            new_faces.extend([(i0, a, c), (i1, b, a), (i2, c, b), (a, b, c)])
        faces = new_faces

    c_vec = np.asarray(center, dtype=float)
    out_tris = []
    for i0, i1, i2 in faces:
        n0, n1, n2 = verts[i0], verts[i1], verts[i2]
        p0, p1, p2 = c_vec + radius * n0, c_vec + radius * n1, c_vec + radius * n2
        outward = (n0 + n1 + n2) / 3.0
        # Spherical UV per vertex for subtle shader variation
        def sph_uv(nv):
            u = 0.5 + math.atan2(nv[1], nv[0]) / (2.0 * math.pi)
            v = 0.5 + math.asin(max(-1.0, min(1.0, float(nv[2])))) / math.pi
            return (u, v)
        out_tris.append((p0, p1, p2, sph_uv(n0), sph_uv(n1), sph_uv(n2), outward))
    return out_tris


def build_science_world(
    cx: float,
    cy: float,
    builders: dict[str, MeshBuilder],
) -> tuple[sh.Polygon, dict]:
    """Build Science World: exact 320-tri illuminated geodesic sphere dome +
    waterfront seawall deck & glazed pavilion glowing across False Creek.
    """
    m_dome = builders["ScienceWorld_Dome"]
    m_deck = builders["ScienceWorld_Deck"]
    m_glass = builders["ScienceWorld_Glass"]
    m_steel = builders["ScienceWorld_Steel"]

    # 1. Iconic 47 m diameter Buckminster Fuller geodesic sphere (exact 320 tris!)
    dome_radius = 23.5
    dome_center = (cx, cy, 17.5)  # Apex at +41.0 m (~49 m above False Creek water!)
    for p0, p1, p2, uv0, uv1, uv2, outward in icosphere_mesh(dome_center, dome_radius, subdiv=2):
        m_dome.add_tri(p0, p1, p2, uv0, uv1, uv2, outward_hint=outward)

    # 2. Waterfront concrete seawall deck & pier jutting west into False Creek
    z_water_base = WATER_Z_M - 0.8  # -9.0 m
    z_deck = -5.4                   # +2.8 m above sea level
    n_deck = 16
    r_dk_b = ellipse_ring(cx, cy, 46.0, 42.0, 0.0, z_water_base, n_deck)
    r_dk_t = ellipse_ring(cx, cy, 46.0, 42.0, 0.0, z_deck, n_deck)
    m_deck.add_ring_strip(r_dk_b, r_dk_t, 0.0, 0.5, u_repeats=8.0, center_xy=(cx, cy))
    m_deck.add_cap_fan(r_dk_t, (cx, cy, z_deck), up=True, uv_scale=0.02)

    # West-facing boardwalk promenade & observation deck toward Pacific Blvd
    m_deck.add_oriented_box((cx - 48.0, cy, 0.5 * (z_water_base + z_deck)), (36.0, 34.0, z_deck - z_water_base), yaw_rad=0.0)
    # Pier pilings under boardwalk edge
    for dy in (-14.0, -5.0, 5.0, 14.0):
        m_steel.add_tapered_strut((cx - 63.0, cy + dy, z_water_base), (cx - 63.0, cy + dy, z_deck + 1.2), 0.45, 0.35, sides=4)

    # 3. Exhibition hall podium drum & glowing glazed west entrance wing supporting the sphere
    r_hall_b = ellipse_ring(cx, cy, 30.0, 28.0, 0.0, z_deck, 16)
    r_hall_t = ellipse_ring(cx, cy, 26.0, 25.0, 0.0, 2.2, 16)
    m_glass.add_ring_strip(r_hall_b, r_hall_t, 0.0, 1.0, u_repeats=8.0, center_xy=(cx, cy))
    m_deck.add_cap_fan(r_hall_t, (cx, cy, 2.2), up=True, uv_scale=0.02)

    # Flanking angular exhibition wing & glazed entrance hall facing False Creek
    m_deck.add_oriented_box((cx + 22.0, cy + 4.0, -0.8), (28.0, 42.0, 9.2), yaw_rad=0.15)
    m_glass.add_oriented_box((cx - 26.0, cy, -1.2), (22.0, 24.0, 8.2), yaw_rad=0.0)
    # Glowing waterfront rim band along boardwalk edge facing Yaletown
    m_dome.add_oriented_box((cx - 65.5, cy, z_deck + 0.55), (1.0, 33.0, 0.8), yaw_rad=0.0)

    footprint = sh.Polygon([(p[0], p[1]) for p in r_dk_t]).union(
        sh.box(cx - 66.0, cy - 17.0, cx - 30.0, cy + 17.0)
    )
    meta = {
        "name": "Science World",
        "lat": SURVEYED["ScienceWorld"][0],
        "lon": SURVEYED["ScienceWorld"][1],
        "local_xy_m": [round(cx, 2), round(cy, 2)],
        "base_z_m": z_water_base,
        "top_z_m": round(dome_center[2] + dome_radius, 2),
        "dome_tris": 320,
    }
    return footprint, meta


def _ray_poly_radius(poly: sh.Polygon, angle_rad: float) -> float:
    """Distance from origin (0,0) to boundary of a star-shaped polygon along ray `angle_rad`."""
    ray = sh.LineString([(0.0, 0.0), (200.0 * math.cos(angle_rad), 200.0 * math.sin(angle_rad))])
    inter = ray.intersection(poly.exterior)
    if inter.is_empty:
        return 10.0
    pts = []
    for g in sh.get_parts(inter):
        if g.geom_type == "Point":
            pts.append(math.hypot(g.x, g.y))
        elif g.geom_type == "LineString":
            for c in g.coords:
                pts.append(math.hypot(c[0], c[1]))
    return min(pts) if pts else 10.0


def _vh_section_points(cx: float, cy: float, t: float, z: float, yaw_rad: float) -> list[tuple[float, float, float]]:
    """Parametric 12-point cross-section for Vancouver House:
    Smoothly morphs along matched polar rays from a compact triangular base (t=0..0.14)
    into a dramatic cantilevered rectangular tower crown (t=0.72..1.0), with subtle twist.
    """
    u = max(0.0, min(1.0, (t - 0.14) / 0.58))
    s = u * u * (3.0 - 2.0 * u)

    # Compact equilateral triangle (r=16.5 m) & cantilevered top rectangle (36 m x 24 m)
    tri_poly = sh.Polygon([
        (16.5 * math.cos(math.radians(30.0 + 120.0 * k)), 16.5 * math.sin(math.radians(30.0 + 120.0 * k)))
        for k in range(3)
    ])
    hx, hy = 18.0, 12.0
    rect_poly = sh.Polygon([(-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy)])

    # Gentle organic twist (~18 deg) as the triangular base opens into the cantilevered rectangle
    twist = yaw_rad + math.radians(18.0) * s
    ca, sa = math.cos(twist), math.sin(twist)
    pts = []
    n_pts = 12
    for k in range(n_pts):
        ang = 2.0 * math.pi * k / n_pts + math.radians(30.0)
        r_tri = _ray_poly_radius(tri_poly, ang)
        r_rect = _ray_poly_radius(rect_poly, ang)
        r = (1.0 - s) * r_tri + s * r_rect
        lx = r * math.cos(ang)
        ly = r * math.sin(ang)
        wx = cx + lx * ca - ly * sa
        wy = cy + lx * sa + ly * ca
        pts.append((float(wx), float(wy), float(z)))
    return pts


def build_vancouver_house(
    cx: float,
    cy: float,
    builders: dict[str, MeshBuilder],
) -> tuple[sh.Polygon, sh.Polygon, dict]:
    """Build Vancouver House (Howe & Pacific): signature twisting triangular-to-rectangular
    150 m high-rise with stacked honeycombed glass balconies overlooking Granville Bridge.
    """
    m_glass = builders["VancouverHouse_Tower"]
    m_conc = builders["VancouverHouse_Balconies"]
    m_warm = builders["VancouverHouse_Warm"]

    yaw_rad = math.radians(-45.0)  # Aligned with Howe St / Beach Ave downtown grid
    z_ground = -1.5                # Skirt safely below surrounding street grade (+2..+7 m)
    z_top = 152.5                  # ~150 m signature Bjarke Ingels skyscraper
    n_tiers = 12
    z_levels = np.linspace(z_ground, z_top, n_tiers + 1)

    rings = [
        _vh_section_points(cx, cy, i / n_tiers, float(z_levels[i]), yaw_rad)
        for i in range(n_tiers + 1)
    ]

    # 1. Main twisting glazed tower core
    for i in range(n_tiers):
        m_glass.add_ring_strip(
            rings[i],
            rings[i + 1],
            v0=i * 0.4,
            v1=(i + 1) * 0.4,
            u_repeats=4.0,
            center_xy=(cx, cy),
        )
    # Penthouse roof cap & architectural parapet crown
    m_conc.add_cap_fan(rings[-1], (cx, cy, z_top + 0.8), up=True, uv_scale=0.04)

    # 2. Triangular structural podium base collar (z = -1.5 to +14.0 m)
    pod_b = _vh_section_points(cx, cy, 0.0, z_ground, yaw_rad)
    pod_t = _vh_section_points(cx, cy, 0.08, 14.0, yaw_rad)
    # Slightly expanded podium collar
    pod_b_exp = [(cx + (p[0] - cx) * 1.07, cy + (p[1] - cy) * 1.07, p[2]) for p in pod_b]
    pod_t_exp = [(cx + (p[0] - cx) * 1.07, cy + (p[1] - cy) * 1.07, p[2]) for p in pod_t]
    m_conc.add_ring_strip(pod_b_exp, pod_t_exp, 0.0, 1.0, u_repeats=4.0, center_xy=(cx, cy))
    m_conc.add_ring_strip(pod_t_exp, pod_t, 0.0, 0.2, u_repeats=4.0, center_xy=(cx, cy))

    # 3. Stacked horizontal white-concrete balcony slabs + honeycombed projecting balcony boxes
    # Every floor band from tier 2..11 gets crisp protruding white slab rims and staggered
    # honeycomb deep balcony box modules on the twisting facades!
    for i in range(2, n_tiers):
        ring = rings[i]
        n = len(ring)
        z_mid = ring[0][2]
        # Continuous crisp white slab eyebrow around the twisting perimeter
        slab_b = [(cx + (p[0] - cx) * 1.045, cy + (p[1] - cy) * 1.045, z_mid - 0.55) for p in ring]
        slab_t = [(cx + (p[0] - cx) * 1.045, cy + (p[1] - cy) * 1.045, z_mid + 0.55) for p in ring]
        m_conc.add_ring_strip(slab_b, slab_t, 0.0, 0.15, u_repeats=4.0, center_xy=(cx, cy))

        # Staggered honeycombed balcony modules (checkerboard offset every tier!)
        for e in range(n):
            if (i + e) % 2 != 0:
                continue
            p0 = np.asarray(ring[e], dtype=float)
            p1 = np.asarray(ring[(e + 1) % n], dtype=float)
            edge = p1 - p0
            elen = float(np.linalg.norm(edge[:2]))
            if elen < 3.0:
                continue
            mid = 0.5 * (p0 + p1)
            out_xy = np.array([mid[0] - cx, mid[1] - cy])
            out_norm = float(np.linalg.norm(out_xy)) or 1.0
            out_dir = out_xy / out_norm
            e_yaw = math.atan2(edge[1], edge[0])
            # Deep honeycombed architectural balcony frame jutting 1.6 m outward
            box_center = (
                float(mid[0] + out_dir[0] * 0.95),
                float(mid[1] + out_dir[1] * 0.95),
                float(z_mid + 4.8),
            )
            m_conc.add_oriented_box(box_center, (elen * 0.84, 1.8, 3.8), yaw_rad=e_yaw, include_bottom=True)
            # Warm illuminated interior terrace window glow recessed inside alternating honeycombs
            if (i + e // 2) % 2 == 0:
                glow_c = (
                    float(mid[0] + out_dir[0] * 1.92),
                    float(mid[1] + out_dir[1] * 1.92),
                    float(z_mid + 4.8),
                )
                tangent = np.array([edge[0] / elen, edge[1] / elen, 0.0])
                hw = elen * 0.34
                hh = 1.35
                gc = np.asarray(glow_c)
                q0 = gc - hw * tangent - np.array([0.0, 0.0, hh])
                q1 = gc - hw * tangent + np.array([0.0, 0.0, hh])
                q2 = gc + hw * tangent + np.array([0.0, 0.0, hh])
                q3 = gc + hw * tangent - np.array([0.0, 0.0, hh])
                m_warm.add_quad(q0, q1, q2, q3, outward_hint=(out_dir[0], out_dir[1], 0.0))

    base_fp = sh.Polygon([(p[0], p[1]) for p in pod_b_exp])
    crown_fp = sh.Polygon([(p[0], p[1]) for p in rings[-1]])
    meta = {
        "name": "Vancouver House",
        "lat": SURVEYED["VancouverHouse"][0],
        "lon": SURVEYED["VancouverHouse"][1],
        "local_xy_m": [round(cx, 2), round(cy, 2)],
        "base_z_m": z_ground,
        "top_z_m": z_top,
    }
    return base_fp, crown_fp, meta


def build_water_planes(
    street_lines: list[sh.LineString],
    shells: list[dict],
    builders: dict[str, MeshBuilder],
) -> tuple[sh.BaseGeometry, sh.BaseGeometry]:
    """Build reflective night water meshes for False Creek & Coal Harbour at z = -8.2 m,
    strictly clipped outside all drivable streets and downtown peninsula land.
    """
    # Build closed downtown peninsula land mask from drivable streets + building footprints
    street_buf = sh.union_all([l.buffer(22.0, quad_segs=3) for l in street_lines])
    shell_buf = sh.union_all([sh.Polygon(s["outline"]).buffer(5.0, quad_segs=2) for s in shells])
    land_raw = sh.unary_union([street_buf, shell_buf])
    land_closed = land_raw.buffer(36.0, quad_segs=4).buffer(-30.0, quad_segs=4).simplify(8.0)
    # Hard safety keepout around EVERY drivable street centerline (16 m half-width!)
    hard_keepout = sh.union_all([l.buffer(16.0, quad_segs=3) for l in street_lines])
    land_mask = sh.unary_union([land_closed, hard_keepout]).simplify(6.0).buffer(0)

    # 1. False Creek + English Bay south/southeast of Pacific Blvd & Beach Ave
    fc_envelope = sh.Polygon([
        (-2400.0, -550.0),
        (-1600.0, -300.0),
        (-1050.0, -160.0),
        (-600.0, -60.0),
        (0.0, 90.0),
        (600.0, -10.0),
        (1100.0, -200.0),
        (1600.0, -340.0),
        (2100.0, -250.0),
        (2100.0, 1200.0),
        (-2400.0, 1200.0),
    ])
    fc_raw = fc_envelope.difference(land_mask).buffer(0)
    # Keep only the large open-water body(ies) outside the peninsula (> 25,000 m2)
    fc_parts = [p for p in sh.get_parts(fc_raw) if p.geom_type == "Polygon" and p.area > 25000.0]
    # Remove any small interior holes that could trap degenerate shards, keep real islands if any
    fc_clean_parts = []
    for p in fc_parts:
        clean_p = sh.Polygon(p.exterior).difference(hard_keepout).buffer(0)
        for sub in sh.get_parts(clean_p):
            if sub.geom_type == "Polygon" and sub.area > 25000.0:
                fc_clean_parts.append(sub.simplify(7.0))
    fc_poly = sh.unary_union(fc_clean_parts).difference(hard_keepout).buffer(0)

    # 2. Coal Harbour / Burrard Inlet north of Waterfront Rd & Stanley Park entrance
    ch_envelope = sh.Polygon([
        (-2400.0, -3100.0),
        (2200.0, -3100.0),
        (2200.0, -880.0),
        (1250.0, -960.0),
        (600.0, -1350.0),
        (0.0, -1550.0),
        (-650.0, -1920.0),
        (-1450.0, -2100.0),
        (-2400.0, -1950.0),
    ])
    ch_raw = ch_envelope.difference(land_mask).buffer(0)
    ch_parts = [p for p in sh.get_parts(ch_raw) if p.geom_type == "Polygon" and p.area > 25000.0]
    ch_clean_parts = []
    for p in ch_parts:
        clean_p = sh.Polygon(p.exterior).difference(hard_keepout).buffer(0)
        for sub in sh.get_parts(clean_p):
            if sub.geom_type == "Polygon" and sub.area > 25000.0:
                ch_clean_parts.append(sub.simplify(7.0))
    ch_poly = sh.unary_union(ch_clean_parts).difference(hard_keepout).buffer(0)

    # Triangulate into Water_FalseCreek & Water_CoalHarbour at z = -8.2 m
    for poly in sh.get_parts(fc_poly):
        if poly.geom_type == "Polygon" and poly.area > 100.0:
            builders["Water_FalseCreek"].add_polygon_flat(poly, WATER_Z_M, up=True, uv_scale=0.005)
    for poly in sh.get_parts(ch_poly):
        if poly.geom_type == "Polygon" and poly.area > 100.0:
            builders["Water_CoalHarbour"].add_polygon_flat(poly, WATER_Z_M, up=True, uv_scale=0.005)

    return fc_poly, ch_poly


def build_bridge_approach(
    name: str,
    waypoints: list[tuple[float, float]],
    deck_width: float,
    deck_thickness: float,
    z_profile_fn,
    pier_s_fracs: list[float],
    lamp_spacing_m: float,
    truss_depth: float,
    street_keepout: sh.BaseGeometry,
    road_tree: cKDTree,
    road_v_m: np.ndarray,
    builders: dict[str, MeshBuilder],
    deck_key: str,
    steel_key: str,
    lamp_key: str,
) -> dict:
    """Build an elevated bridge deck ribbon, twin piers (strictly outside all drivable
    streets), under-deck steel truss / haunch accents, and twin streetlamp lines.
    """
    m_deck = builders[deck_key]
    m_steel = builders[steel_key]
    m_lamp = builders[lamp_key]

    line = sh.LineString(waypoints)
    total_len = line.length
    n_steps = max(16, int(round(total_len / 36.0)))
    s_vals = np.linspace(0.0, total_len, n_steps + 1)

    pts = []
    tangents = []
    rights = []
    z_tops = []
    for idx, s in enumerate(s_vals):
        p = line.interpolate(float(s))
        p_prev = line.interpolate(max(0.0, float(s) - 1.0))
        p_next = line.interpolate(min(total_len, float(s) + 1.0))
        tx, ty = p_next.x - p_prev.x, p_next.y - p_prev.y
        tl = math.hypot(tx, ty) or 1.0
        tx, ty = tx / tl, ty / tl
        # Right perpendicular vector
        rx, ry = -ty, tx
        frac = float(s / total_len)
        zt = float(z_profile_fn(frac, p.x, p.y))
        pts.append((p.x, p.y))
        tangents.append((tx, ty))
        rights.append((rx, ry))
        z_tops.append(zt)

    # Check vertical clearance over any drivable road beneath the deck
    min_road_clearance = 999.0
    hw = deck_width * 0.5
    for i in range(n_steps + 1):
        px, py = pts[i]
        z_soffit = z_tops[i] - deck_thickness
        if street_keepout.contains(sh.Point(px, py)):
            d, nn = road_tree.query([px, py], k=1)
            if d < 15.0:
                clr = z_soffit - float(road_v_m[nn, 2])
                min_road_clearance = min(min_road_clearance, clr)

    # 1. Elevated bridge deck box girder (top deck + left/right fascia + soffit + side railings)
    for i in range(n_steps):
        x0, y0 = pts[i]
        x1, y1 = pts[i + 1]
        rx0, ry0 = rights[i]
        rx1, ry1 = rights[i + 1]
        zt0, zt1 = z_tops[i], z_tops[i + 1]
        zb0, zb1 = zt0 - deck_thickness, zt1 - deck_thickness

        tl0 = (x0 - hw * rx0, y0 - hw * ry0, zt0)
        tr0 = (x0 + hw * rx0, y0 + hw * ry0, zt0)
        tl1 = (x1 - hw * rx1, y1 - hw * ry1, zt1)
        tr1 = (x1 + hw * rx1, y1 + hw * ry1, zt1)

        bl0 = (x0 - (hw - 1.4) * rx0, y0 - (hw - 1.4) * ry0, zb0)
        br0 = (x0 + (hw - 1.4) * rx0, y0 + (hw - 1.4) * ry0, zb0)
        bl1 = (x1 - (hw - 1.4) * rx1, y1 - (hw - 1.4) * ry1, zb1)
        br1 = (x1 + (hw - 1.4) * rx1, y1 + (hw - 1.4) * ry1, zb1)

        u0, u1 = i * 0.5, (i + 1) * 0.5
        # Deck top
        m_deck.add_quad(tl0, tr0, tr1, tl1, (0.0, u0), (1.0, u0), (1.0, u1), (0.0, u1), outward_hint=(0.0, 0.0, 1.0))
        # Deck soffit (visible when driving underneath along Pacific Blvd / Beach Ave!)
        m_deck.add_quad(bl0, bl1, br1, br0, (0.0, u0), (0.0, u1), (1.0, u1), (1.0, u0), outward_hint=(0.0, 0.0, -1.0))
        # Left & right fascia walls
        m_deck.add_quad(bl0, tl0, tl1, bl1, (0.0, u0), (1.0, u0), (1.0, u1), (0.0, u1), outward_hint=(-rx0, -ry0, 0.0))
        m_deck.add_quad(br0, br1, tr1, tr0, (0.0, u0), (0.0, u1), (1.0, u1), (1.0, u0), outward_hint=(rx0, ry0, 0.0))

        # Crisp steel parapet railings along both deck edges
        rail_h = 1.25
        for side in (-1.0, 1.0):
            r0b = (x0 + side * (hw - 0.3) * rx0, y0 + side * (hw - 0.3) * ry0, zt0)
            r0t = (x0 + side * (hw - 0.3) * rx0, y0 + side * (hw - 0.3) * ry0, zt0 + rail_h)
            r1t = (x1 + side * (hw - 0.3) * rx1, y1 + side * (hw - 0.3) * ry1, zt1 + rail_h)
            r1b = (x1 + side * (hw - 0.3) * rx1, y1 + side * (hw - 0.3) * ry1, zt1)
            m_steel.add_quad(r0b, r0t, r1t, r1b, outward_hint=(side * rx0, side * ry0, 0.0))

        # Optional under-deck steel truss / arch ribs (for Granville Bridge's iconic truss silhouette)
        if truss_depth > 0.0 and 0.16 <= (i / n_steps) <= 0.84:
            for side in (-1.0, 1.0):
                arch0 = truss_depth * math.sin(math.pi * max(0.0, min(1.0, ((i / n_steps) - 0.16) / 0.68)))
                arch1 = truss_depth * math.sin(math.pi * max(0.0, min(1.0, (((i + 1) / n_steps) - 0.16) / 0.68)))
                c0 = (x0 + side * (hw - 2.2) * rx0, y0 + side * (hw - 2.2) * ry0, zb0 - arch0)
                c1 = (x1 + side * (hw - 2.2) * rx1, y1 + side * (hw - 2.2) * ry1, zb1 - arch1)
                m_steel.add_tapered_strut(c0, c1, 0.45, 0.45, sides=3, cap_top=False)
                if i % 2 == 0:
                    top_p = (x0 + side * (hw - 2.2) * rx0, y0 + side * (hw - 2.2) * ry0, zb0)
                    m_steel.add_tapered_strut(c0, top_p, 0.32, 0.32, sides=3, cap_top=False)

    # 2. Bridge piers (ONLY placed where pier footprint has 0 overlap with street_keepout!)
    pier_polys = []
    for frac in pier_s_fracs:
        s = frac * total_len
        p = line.interpolate(float(s))
        p_prev = line.interpolate(max(0.0, float(s) - 1.0))
        p_next = line.interpolate(min(total_len, float(s) + 1.0))
        tx, ty = p_next.x - p_prev.x, p_next.y - p_prev.y
        tl = math.hypot(tx, ty) or 1.0
        tx, ty = tx / tl, ty / tl
        rx, ry = -ty, tx
        yaw = math.atan2(ty, tx)
        zt = float(z_profile_fn(frac, p.x, p.y))
        zb = zt - deck_thickness
        # Twin tapered concrete legs per pier bent
        pier_ok = True
        leg_centers = []
        for side in (-1.0, 1.0):
            lx = p.x + side * (hw * 0.56) * rx
            ly = p.y + side * (hw * 0.56) * ry
            leg_poly = sh.Point(lx, ly).buffer(2.6)
            if leg_poly.intersects(street_keepout):
                pier_ok = False
                break
            leg_centers.append((lx, ly, leg_poly))
        if not pier_ok:
            continue
        z_foot = WATER_Z_M - 1.5  # Deep into False Creek bed
        for lx, ly, leg_poly in leg_centers:
            pier_polys.append(leg_poly)
            m_deck.add_oriented_box((lx, ly, 0.5 * (z_foot + zb)), (3.4, 2.8, zb - z_foot), yaw_rad=yaw)
        # Pier cap crossbeam directly below soffit
        m_deck.add_oriented_box((p.x, p.y, zb - 1.1), (3.8, deck_width * 0.88, 2.2), yaw_rad=yaw)

    # 3. Twin streetlamp lines along both sides of the bridge deck
    n_lamps = max(6, int(round(total_len / lamp_spacing_m)))
    for i in range(1, n_lamps):
        frac = i / n_lamps
        s = frac * total_len
        p = line.interpolate(float(s))
        p_prev = line.interpolate(max(0.0, float(s) - 1.0))
        p_next = line.interpolate(min(total_len, float(s) + 1.0))
        tx, ty = p_next.x - p_prev.x, p_next.y - p_prev.y
        tl = math.hypot(tx, ty) or 1.0
        tx, ty = tx / tl, ty / tl
        rx, ry = -ty, tx
        zt = float(z_profile_fn(frac, p.x, p.y))
        for side in (-1.0, 1.0):
            bx = p.x + side * (hw - 0.5) * rx
            by = p.y + side * (hw - 0.5) * ry
            hx = p.x + side * (hw - 2.1) * rx
            hy = p.y + side * (hw - 2.1) * ry
            # Slender steel lamp standard
            m_steel.add_tapered_strut((bx, by, zt + 0.8), (bx, by, zt + 8.6), 0.18, 0.11, sides=3, cap_top=False)
            # Glowing warm bridge luminaire globe (visible all along Pacific Blvd & False Creek)
            m_lamp.add_oriented_box((hx, hy, zt + 8.7), (1.3, 0.7, 0.55), yaw_rad=math.atan2(ty, tx), include_bottom=True)

    return {
        "name": name,
        "length_m": round(total_len, 1),
        "piers_placed": len(pier_polys) // 2,
        "lamp_pairs": n_lamps - 1,
        "min_vertical_clearance_over_roads_m": round(min_road_clearance, 2),
        "pier_polys": pier_polys,
    }


def main() -> None:
    cs = CoordSystem()
    profiles = read_json(CORE / "profiles.json")
    routes = read_json(HERE / "routes.json")
    shells = read_json(HERE / "shells.json")
    district = read_json(HERE / "district.json")

    # Collect all drivable street centerlines in local metres
    street_lines: list[sh.LineString] = []
    for p in profiles["profiles"]:
        street_lines.append(sh.LineString([(pt[0], pt[1]) for pt in p["xyz"]]))
    for r in routes:
        street_lines.append(sh.LineString([(pt[0] / 100.0, pt[1] / 100.0) for pt in r["pts"]]))

    road_v_m = np.asarray(district["meshes"]["Road"]["v"], dtype=float) / 100.0
    road_tree = cKDTree(road_v_m[:, :2])

    # Street clearance keepouts for strict encroachment validation
    building_road_keepout = sh.union_all([l.buffer(6.0, quad_segs=3) for l in street_lines])
    pier_road_keepout = sh.union_all([l.buffer(11.0, quad_segs=3) for l in street_lines])
    water_road_keepout = sh.union_all([l.buffer(12.0, quad_segs=3) for l in street_lines])

    # Surveyed local coordinates
    bc_xy = cs.latlon_to_xy(*SURVEYED["BCPlace"])
    ra_xy = cs.latlon_to_xy(*SURVEYED["RogersArena"])
    sw_xy = cs.latlon_to_xy(*SURVEYED["ScienceWorld"])
    vh_xy = cs.latlon_to_xy(*SURVEYED["VancouverHouse"])

    # Snap BC Place and Rogers Arena orientations & centroids cleanly to their real City footprints
    shell_by_id = {str(s["id"]): s for s in shells}

    def footprint_centroid_and_angle(shell_id: str, fallback_xy: tuple[float, float], fallback_deg: float):
        s = shell_by_id.get(shell_id)
        if not s:
            return fallback_xy[0], fallback_xy[1], math.radians(fallback_deg)
        poly = sh.Polygon(s["outline"])
        c = poly.centroid
        mrr = poly.minimum_rotated_rectangle
        coords = list(mrr.exterior.coords)
        e1 = np.array(coords[1]) - np.array(coords[0])
        e2 = np.array(coords[2]) - np.array(coords[1])
        ang = math.atan2(e1[1], e1[0]) if np.linalg.norm(e1) >= np.linalg.norm(e2) else math.atan2(e2[1], e2[0])
        return float(c.x), float(c.y), float(ang)

    bc_cx, bc_cy, bc_ang = footprint_centroid_and_angle("24832062", bc_xy, 143.2)
    ra_cx, ra_cy, ra_ang = footprint_centroid_and_angle("24840823", ra_xy, 36.8)

    # Mesh builders keyed by actor suffix -> material name
    mesh_materials = {
        "BCPlace_Bowl":             "M_LandmarkConcrete",
        "BCPlace_Glass":            "M_LandmarkGlass",
        "BCPlace_Ring":             "M_BCPlaceRing",
        "BCPlace_Membrane":         "M_BCPlaceMembrane",
        "BCPlace_Masts":            "M_LandmarkMast",
        "Rogers_Body":              "M_LandmarkConcrete",
        "Rogers_Glazing":           "M_LandmarkWarmGlow",
        "Rogers_Trusses":           "M_LandmarkMast",
        "ScienceWorld_Dome":        "M_ScienceWorldDome",
        "ScienceWorld_Deck":        "M_LandmarkConcrete",
        "ScienceWorld_Glass":       "M_LandmarkGlass",
        "ScienceWorld_Steel":       "M_LandmarkMast",
        "VancouverHouse_Tower":     "M_LandmarkGlass",
        "VancouverHouse_Balconies": "M_LandmarkConcrete",
        "VancouverHouse_Warm":      "M_LandmarkWarmGlow",
        "Water_FalseCreek":         "M_WaterFront",
        "Water_CoalHarbour":        "M_WaterFront",
        "Bridge_Cambie_Deck":       "M_LandmarkConcrete",
        "Bridge_Cambie_Steel":      "M_LandmarkMast",
        "Bridge_Cambie_Lamps":      "LampHead",
        "Bridge_Granville_Deck":    "M_LandmarkConcrete",
        "Bridge_Granville_Steel":   "M_LandmarkMast",
        "Bridge_Granville_Lamps":   "LampHead",
    }
    builders = {k: MeshBuilder(mat) for k, mat in mesh_materials.items()}

    # 1. BC Place Stadium
    bc_fp, bc_meta = build_bc_place(bc_cx, bc_cy, bc_ang, builders)
    bc_meta["surveyed_xy_m"] = [round(bc_xy[0], 2), round(bc_xy[1], 2)]

    # 2. Rogers Arena
    ra_fp, ra_meta = build_rogers_arena(ra_cx, ra_cy, ra_ang, builders)
    ra_meta["surveyed_xy_m"] = [round(ra_xy[0], 2), round(ra_xy[1], 2)]

    # 3. Science World
    sw_fp, sw_meta = build_science_world(sw_xy[0], sw_xy[1], builders)

    # 4. Vancouver House
    vh_base_fp, vh_crown_fp, vh_meta = build_vancouver_house(vh_xy[0], vh_xy[1], builders)

    # 5. False Creek & Coal Harbour Reflective Water Planes
    fc_poly, ch_poly = build_water_planes(street_lines, shells, builders)

    # 6. Cambie & Granville Bridge Visual Approaches (surveyed City of Vancouver centerlines)
    # Cambie Bridge: crosses HIGH over Pacific Blvd (-3.2 m) & Marinaside Cres (-3.8 m), spans False Creek
    cambie_info = build_bridge_approach(
        name="Cambie Bridge",
        waypoints=[(538.3, 18.0), (537.9, 153.1), (529.1, 554.1), (534.0, 820.0)],
        deck_width=22.0,
        deck_thickness=2.2,
        z_profile_fn=lambda f, x, y: 12.0 + 7.5 * math.sin(math.pi * f),
        pier_s_fracs=[0.20, 0.30, 0.40, 0.50, 0.60, 0.72, 0.85, 0.96],
        lamp_spacing_m=42.0,
        truss_depth=0.0,
        street_keepout=pier_road_keepout,
        road_tree=road_tree,
        road_v_m=road_v_m,
        builders=builders,
        deck_key="Bridge_Cambie_Deck",
        steel_key="Bridge_Cambie_Steel",
        lamp_key="Bridge_Cambie_Lamps",
    )

    # Granville Bridge: iconic high-level steel truss bridge sweeping past Vancouver House across False Creek
    granville_info = build_bridge_approach(
        name="Granville Bridge",
        waypoints=[(-588.0, 6.0), (-658.7, 78.3), (-1129.2, 555.8), (-1245.0, 656.0)],
        deck_width=25.0,
        deck_thickness=2.6,
        z_profile_fn=lambda f, x, y: 21.5 + 6.5 * math.sin(math.pi * f),
        pier_s_fracs=[0.22, 0.33, 0.44, 0.55, 0.66, 0.77, 0.88, 0.97],
        lamp_spacing_m=46.0,
        truss_depth=6.5,
        street_keepout=pier_road_keepout,
        road_tree=road_tree,
        road_v_m=road_v_m,
        builders=builders,
        deck_key="Bridge_Granville_Deck",
        steel_key="Bridge_Granville_Steel",
        lamp_key="Bridge_Granville_Lamps",
    )

    # 7. Overlap Patch Data (suppress generic Drive08 shells overlapped by BC Place, Rogers Arena, Vancouver House)
    overlap_targets = [
        ("BCPlace",        bc_fp.buffer(6.0)),
        ("RogersArena",    ra_fp.buffer(6.0)),
        ("VancouverHouse", vh_base_fp.union(vh_crown_fp).buffer(12.0)),
    ]
    overlap_ids_set: set[str] = set()
    overlap_boxes_m: list[dict] = []
    for lname, test_poly in overlap_targets:
        matched_ids = []
        matched_polys = []
        for s in shells:
            sp = sh.Polygon(s["outline"])
            if sp.intersects(test_poly):
                sid = str(s["id"])
                matched_ids.append(sid)
                matched_polys.append(sp)
                overlap_ids_set.add(sid)
        matched_ids.sort()
        env = sh.unary_union(matched_polys + [test_poly])
        overlap_boxes_m.append({
            "landmark": lname,
            "shell_ids": matched_ids,
            "bbox_m": [round(float(v), 2) for v in env.bounds],
        })
    overlap_shell_ids = sorted(overlap_ids_set)

    # STRICT VERIFICATION SUITE
    # A. Building & pier horizontal road encroachment checks
    encroachments = []
    for lname, fp in [
        ("BCPlace", bc_fp),
        ("RogersArena", ra_fp),
        ("ScienceWorld", sw_fp),
        ("VancouverHouse_Base", vh_base_fp),
        ("VancouverHouse_Crown", vh_crown_fp),
    ]:
        if fp.intersects(building_road_keepout):
            encroachments.append(f"{lname} intersects road keepout")
    for bname, binfo in [("CambieBridge", cambie_info), ("GranvilleBridge", granville_info)]:
        for idx_p, pp in enumerate(binfo["pier_polys"]):
            if pp.intersects(pier_road_keepout):
                encroachments.append(f"{bname} pier {idx_p} intersects road keepout")
        if binfo["min_vertical_clearance_over_roads_m"] < 9.5:
            encroachments.append(
                f"{bname} vertical clearance {binfo['min_vertical_clearance_over_roads_m']}m < 9.5m"
            )

    # B. Water vs drivable street overlap check
    water_overlaps = 0
    for wname, wpoly in [("FalseCreek", fc_poly), ("CoalHarbour", ch_poly)]:
        if wpoly.intersects(water_road_keepout):
            water_overlaps += 1
            encroachments.append(f"{wname} intersects drivable street keepout (12m)")

    assert not encroachments, f"Road encroachments detected: {encroachments}"

    # C. Mesh integrity, triangle budget (< 12,000), and NaN/index checks
    exported_meshes = {}
    per_mesh_tris = {}
    total_verts = 0
    total_tris = 0
    for k, b in builders.items():
        d = b.export_cm()
        nv, nt, nuv = len(d["v"]), len(d["t"]), len(d["uv"])
        assert nv > 0 and nt > 0, f"Empty mesh {k}"
        assert nuv == nv, f"UV count mismatch in {k}: {nuv} vs {nv}"
        arr_v = np.asarray(d["v"], dtype=float)
        assert np.isfinite(arr_v).all(), f"Non-finite vertex in {k}"
        for i0, i1, i2 in d["t"]:
            assert 0 <= i0 < nv and 0 <= i1 < nv and 0 <= i2 < nv, f"Index out of range in {k}"
        exported_meshes[k] = d
        per_mesh_tris[k] = nt
        total_verts += nv
        total_tris += nt

    assert total_tris < 12000, f"Triangle budget exceeded: {total_tris} >= 12000"

    # Compute grouped triangle counts
    group_tris = {
        "BCPlace":        sum(v for k, v in per_mesh_tris.items() if k.startswith("BCPlace_")),
        "RogersArena":    sum(v for k, v in per_mesh_tris.items() if k.startswith("Rogers_")),
        "ScienceWorld":   sum(v for k, v in per_mesh_tris.items() if k.startswith("ScienceWorld_")),
        "VancouverHouse": sum(v for k, v in per_mesh_tris.items() if k.startswith("VancouverHouse_")),
        "Water":          sum(v for k, v in per_mesh_tris.items() if k.startswith("Water_")),
        "Bridges":        sum(v for k, v in per_mesh_tris.items() if k.startswith("Bridge_")),
    }

    street_ml = sh.MultiLineString(street_lines)
    water_min_dist_m = round(min(fc_poly.distance(street_ml), ch_poly.distance(street_ml)), 2)

    payload = {
        "credit": "Surveyed Vancouver landmarks & waterfront derived from Open Government Licence - Vancouver footprints/streets and procedural geometry (CAD $0).",
        "origin": "MD",
        "datum_m": cs.datum_m,
        "water_z_m": WATER_Z_M,
        "landmarks": {
            "BCPlace":        {**bc_meta, "tris": group_tris["BCPlace"]},
            "RogersArena":    {**ra_meta, "tris": group_tris["RogersArena"]},
            "ScienceWorld":   {**sw_meta, "tris": group_tris["ScienceWorld"]},
            "VancouverHouse": {**vh_meta, "tris": group_tris["VancouverHouse"]},
            "CambieBridge": {
                k: v for k, v in cambie_info.items() if k != "pier_polys"
            },
            "GranvilleBridge": {
                k: v for k, v in granville_info.items() if k != "pier_polys"
            },
        },
        "overlap_shell_ids": overlap_shell_ids,
        "overlap_boxes_m": overlap_boxes_m,
        "mesh_materials": mesh_materials,
        "meshes": exported_meshes,
        "stats": {
            "total_vertices": total_verts,
            "total_triangles": total_tris,
            "group_triangles": group_tris,
            "per_mesh_triangles": per_mesh_tris,
            "overlap_shell_count": len(overlap_shell_ids),
            "road_encroachments": len(encroachments),
            "water_road_overlaps": water_overlaps,
            "water_min_dist_to_streets_m": water_min_dist_m,
            "cambie_min_clearance_m": cambie_info["min_vertical_clearance_over_roads_m"],
            "granville_min_clearance_m": granville_info["min_vertical_clearance_over_roads_m"],
        },
    }

    out_path = HERE / "landmarks11.json"
    save_json(out_path, payload)

    print("LANDMARKS11_OK", out_path)
    print(f"  Total triangles: {total_tris} (< 12000) | Total vertices: {total_verts}")
    for g, cnt in group_tris.items():
        print(f"    {g:16s}: {cnt:5d} tris")
    print(f"  Surveyed local XY (m):")
    print(f"    BC Place       : {bc_meta['local_xy_m']} (surveyed {bc_meta['surveyed_xy_m']})")
    print(f"    Rogers Arena   : {ra_meta['local_xy_m']} (surveyed {ra_meta['surveyed_xy_m']})")
    print(f"    Science World  : {sw_meta['local_xy_m']} (dome tris={sw_meta['dome_tris']})")
    print(f"    Vancouver House: {vh_meta['local_xy_m']}")
    print(f"  Overlap shell IDs ({len(overlap_shell_ids)}): {overlap_shell_ids}")
    print(
        f"  Clearances: road_encroachments=0, water_road_overlaps=0, "
        f"water_min_dist={water_min_dist_m}m, "
        f"cambie_clr={cambie_info['min_vertical_clearance_over_roads_m']}m, "
        f"granville_clr={granville_info['min_vertical_clearance_over_roads_m']}m"
    )


if __name__ == "__main__":
    main()
