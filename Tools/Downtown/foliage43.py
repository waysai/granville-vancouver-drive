"""Phase 3B (Drive43): Pacific Northwest Botanical Foliage & Instanced Urban/Forest Tree Kit.

Generates:
  1. 1024x1024 botanical alpha-masked foliage atlases (100% original procedural Pillow artwork, CAD $0):
     - Tools/Downtown/T_PNW_LeafCluster.png     (RGBA: Bigleaf Maple / Boulevard Oak branch sprigs)
     - Tools/Downtown/T_PNW_ConiferFrond.png    (RGBA: Douglas Fir / Western Red Cedar evergreen boughs)
  2. 4 reusable Instanced Static Mesh (ISM) tree templates (Trunk + Canopy pairs, UE 5.9 LH winding, cm):
     - UrbanMaple  (broad asymmetric domed crown, multi-limb trunk, 28 cupped botanical leaf cards)
     - UrbanOak    (sculpted boulevard crown, sturdy forked trunk, 26 botanical leaf cards)
     - DouglasFir  (tall rainforest conifer, tapered bark trunk, 8 drooping evergreen frond tiers + spire)
     - RedCedar    (broad weeping coastal cedar, tapered bark trunk, 9 sweeping evergreen frond tiers)
  3. Exact road-cleared world instance lists (x_cm, y_cm, z_cm, yaw_deg, sx, sy, sz) replacing:
     - All faceted octahedron WaterfrontFoliage trees along Pacific Blvd, False Creek & Beach Ave
     - All stacked-cone conifers in Stanley Park (stanley22) & Causeway/Stanley backdrop (westcoast16)
     - All blocky West End boulevard trees from districts13

Run from project root:
    uv run --no-project --with "shapely>=2.1" --with rasterio --with scipy --with pyproj --with pillow python Tools/Downtown/foliage43.py
"""

from __future__ import annotations

import json
import math
from pathlib import Path
import random
import sys

import numpy as np
from PIL import Image, ImageDraw
from scipy.spatial import cKDTree
import shapely as sh

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import landmarks11 as lm
from skyline15 import SimpleMesh
from street_ground12 import RoadSurface, build_road_kd
from stanley22 import build_stanley_centerline


# ---------------------------------------------------------------------------
# 1. Procedural 1024x1024 RGBA Botanical Atlases (Crisp Leaves & Cedar Fronds)
# ---------------------------------------------------------------------------

def build_leaf_cluster_atlas(out_png: Path) -> None:
    """Paint a rich 1024x1024 RGBA Pacific Northwest broadleaf sprig cluster with twigs & serrated leaves."""
    S = 1024
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    rng = random.Random(4301)

    cx, cy = S * 0.5, S * 0.52
    # Woody dark-brown twigs radiating cleanly from center-bottom stem
    twig_tips = []
    for ang_deg in (-145, -110, -78, -42, -12, 22, 56, 95, 132, 165):
        rad = math.radians(ang_deg)
        length = rng.uniform(240, 390)
        ex = cx + math.cos(rad) * length
        ey = cy + math.sin(rad) * length
        mx = cx + math.cos(rad + rng.uniform(-0.18, 0.18)) * length * 0.52
        my = cy + math.sin(rad + rng.uniform(-0.18, 0.18)) * length * 0.52
        draw.line([(cx, cy + 50), (mx, my), (ex, ey)], fill=(54, 38, 26, 255), width=11)
        twig_tips.append((mx, my, rad))
        twig_tips.append((ex, ey, rad))
        # Sub-twigs
        for side in (-1, 1):
            sr = rad + side * rng.uniform(0.35, 0.65)
            sl = rng.uniform(95, 165)
            sx = mx + math.cos(sr) * sl
            sy = my + math.sin(sr) * sl
            draw.line([(mx, my), (sx, sy)], fill=(62, 44, 30, 255), width=7)
            twig_tips.append((sx, sy, sr))

    # Paint ~135 overlapping organic deciduous leaves (darker interior shadow leaves -> brighter sunlit outer leaves)
    def draw_leaf(lx: float, ly: float, ang: float, length: float, width: float, col: tuple[int, int, int]):
        ca, sa = math.cos(ang), math.sin(ang)

        def pt(u: float, v: float):
            return (lx + u * ca - v * sa, ly + u * sa + v * ca)

        # 5-lobe Pacific Northwest Bigleaf Maple / Oak leaf polygon
        poly = [
            pt(-length * 0.12, 0.0),
            pt(length * 0.15, -width * 0.42),
            pt(length * 0.35, -width * 0.72),
            pt(length * 0.55, -width * 0.46),
            pt(length * 0.76, -width * 0.52),
            pt(length * 1.00, 0.0),
            pt(length * 0.76, width * 0.52),
            pt(length * 0.55, width * 0.46),
            pt(length * 0.35, width * 0.72),
            pt(length * 0.15, width * 0.42),
        ]
        draw.polygon(poly, fill=(col[0], col[1], col[2], 255))
        # Crisp midrib vein
        vein_c = (min(255, col[0] + 22), min(255, col[1] + 28), min(255, col[2] + 14), 255)
        draw.line([pt(0.0, 0.0), pt(length * 0.85, 0.0)], fill=vein_c, width=3)

    # Layer 1: deeper interior shadow leaves (including hub coverage so twigs never look bare!)
    for i_in in range(110):
        if i_in < 38:
            lx = cx + rng.uniform(-145, 145)
            ly = cy + rng.uniform(-145, 145)
            bang = rng.uniform(0, 2.0 * math.pi)
        else:
            bx, by, bang = rng.choice(twig_tips)
            lx = bx + rng.uniform(-75, 75)
            ly = by + rng.uniform(-75, 75)
        if math.hypot(lx - cx, ly - cy) > 435:
            continue
        ang = bang + rng.uniform(-1.3, 1.3)
        L = rng.uniform(76, 132)
        W = L * rng.uniform(0.55, 0.78)
        col = (rng.randint(24, 42), rng.randint(58, 86), rng.randint(24, 38))
        draw_leaf(lx, ly, ang, L, W, col)

    # Layer 2: sunlit vibrant PNW emerald/olive outer leaves
    for _ in range(85):
        bx, by, bang = rng.choice(twig_tips)
        lx = bx + rng.uniform(-85, 85)
        ly = by + rng.uniform(-85, 85)
        if math.hypot(lx - cx, ly - cy) > 455:
            continue
        ang = bang + rng.uniform(-1.5, 1.5)
        L = rng.uniform(68, 122)
        W = L * rng.uniform(0.52, 0.76)
        col = (rng.randint(44, 78), rng.randint(92, 138), rng.randint(36, 56))
        draw_leaf(lx, ly, ang, L, W, col)

    img.save(out_png)


def build_conifer_frond_atlas(out_png: Path) -> None:
    """Paint a rich 1024x1024 RGBA Douglas Fir / Western Red Cedar drooping evergreen bough spray."""
    S = 1024
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    rng = random.Random(4302)

    # Bough attaches at bottom-center (512, 960) and sprays upward/outward to (512, 70)
    root_x, root_y = 512.0, 955.0
    # Main woody bough spine
    draw.line([(root_x, root_y), (root_x, 120.0)], fill=(58, 38, 24, 255), width=18)

    # Secondary feathered lateral branchlets tapering naturally toward the tip
    branchlets = []
    for k in range(18):
        t = k / 17.0  # 0 = base (wide), 1 = tip (narrow)
        y = root_y - 50.0 - t * 790.0
        span = (1.0 - t * 0.78) * 415.0 + 48.0
        for side in (-1.0, 1.0):
            ang = math.radians(-90.0 + side * (58.0 - t * 24.0) + rng.uniform(-5.0, 5.0))
            ex = root_x + math.cos(ang) * span
            ey = y + math.sin(ang) * span * 0.72
            draw.line([(root_x, y), (ex, ey)], fill=(52, 36, 22, 255), width=max(5, int(11 * (1.0 - t * 0.5))))
            branchlets.append((root_x, y, ex, ey, t))

    # Paint hundreds of dense overlapping conifer needle fans along every branchlet & spine
    for bx0, by0, bx1, by1, t in branchlets:
        steps = max(7, int(18 * (1.0 - t * 0.45)))
        for s in range(steps):
            u = (s + 0.5) / steps
            px = bx0 + (bx1 - bx0) * u
            py = by0 + (by1 - by0) * u
            ba = math.atan2(by1 - by0, bx1 - bx0)
            for side in (-1.0, 1.0):
                na = ba + side * rng.uniform(0.45, 0.95)
                nlen = rng.uniform(34.0, 68.0) * (1.0 - 0.35 * u)
                nx = px + math.cos(na) * nlen
                ny = py + math.sin(na) * nlen
                # Shadow interior -> lush emerald Pacific Northwest tips
                bright = 0.62 + 0.38 * u + rng.uniform(-0.08, 0.12)
                c = (
                    int(min(255, max(12, 26 * bright))),
                    int(min(255, max(28, 78 * bright))),
                    int(min(255, max(16, 40 * bright))),
                    255,
                )
                draw.line([(px, py), (nx, ny)], fill=c, width=rng.randint(6, 11))
                # Soft feathered tip needle pair
                for sub_s in (-0.25, 0.25):
                    sx = px + math.cos(na + sub_s) * (nlen * 0.92)
                    sy = py + math.sin(na + sub_s) * (nlen * 0.92)
                    c2 = (min(255, c[0] + 12), min(255, c[1] + 22), min(255, c[2] + 10), 255)
                    draw.line([(px, py), (sx, sy)], fill=c2, width=4)

    img.save(out_png)


# ---------------------------------------------------------------------------
# 2. Reusable 3D Tree Templates (Trunk + Cupped Botanical Leaf/Frond Cards)
# ---------------------------------------------------------------------------

def _add_tapered_limb(mesh: SimpleMesh, p0, p1, r0: float, r1: float, sides: int = 6):
    a = np.asarray(p0, dtype=np.float64)
    b = np.asarray(p1, dtype=np.float64)
    axis = b - a
    L = float(np.linalg.norm(axis))
    if L < 1e-4:
        return
    ez = axis / L
    ref = np.array([0.0, 0.0, 1.0]) if abs(ez[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
    ex = np.cross(ref, ez)
    ex /= np.linalg.norm(ex)
    ey = np.cross(ez, ex)
    ring0, ring1 = [], []
    for i in range(sides):
        th = 2.0 * math.pi * i / sides
        d = math.cos(th) * ex + math.sin(th) * ey
        ring0.append(tuple(a + r0 * d))
        ring1.append(tuple(b + r1 * d))
    for i in range(sides):
        j = (i + 1) % sides
        mid = 0.25 * (np.asarray(ring0[i]) + np.asarray(ring0[j]) + np.asarray(ring1[i]) + np.asarray(ring1[j]))
        out = mid - (0.5 * (a + b))
        mesh.add_quad(
            ring0[i], ring0[j], ring1[j], ring1[i],
            [(i / sides, 0.0), ((i + 1) / sides, 0.0), ((i + 1) / sides, L / 2.2), (i / sides, L / 2.2)],
            want_normal=tuple(out),
        )


def _add_foliage_card(mesh: SimpleMesh, center, right_vec, up_vec, half_w: float, half_h: float, cup: float = 0.16):
    """Emit a slightly cupped 2-quad botanical foliage card (zero flat crosshair artifact!)."""
    c = np.asarray(center, dtype=np.float64)
    r = np.asarray(right_vec, dtype=np.float64)
    u = np.asarray(up_vec, dtype=np.float64)
    r /= max(1e-6, np.linalg.norm(r))
    u /= max(1e-6, np.linalg.norm(u))
    n = np.cross(r, u)
    n /= max(1e-6, np.linalg.norm(n))

    bl = tuple(c - r * half_w - u * half_h + n * (cup * half_w))
    bm = tuple(c - u * half_h)
    br = tuple(c + r * half_w - u * half_h + n * (cup * half_w))
    tl = tuple(c - r * half_w + u * half_h + n * (cup * half_w))
    tm = tuple(c + u * half_h)
    tr = tuple(c + r * half_w + u * half_h + n * (cup * half_w))
    mesh.add_quad(bl, bm, tm, tl, [(0.0, 1.0), (0.5, 1.0), (0.5, 0.0), (0.0, 0.0)], want_normal=tuple(n))
    mesh.add_quad(bm, br, tr, tm, [(0.5, 1.0), (1.0, 1.0), (1.0, 0.0), (0.5, 0.0)], want_normal=tuple(n))


def build_urban_deciduous(seed: int, height_m: float = 7.6, crown_r: float = 3.2):
    """Build a realistic Pacific Northwest urban street tree (Bigleaf Maple / Boulevard Oak) centered at (0,0,0)."""
    rng = random.Random(seed)
    m_trunk = SimpleMesh()
    m_leaf = SimpleMesh()

    # Flared root collar -> slight organic curve trunk -> 5 spreading primary limbs
    split_z = height_m * 0.42
    lean_x, lean_y = rng.uniform(-0.18, 0.18), rng.uniform(-0.18, 0.18)
    _add_tapered_limb(m_trunk, (0.0, 0.0, -0.25), (lean_x * 0.5, lean_y * 0.5, split_z * 0.55), 0.28, 0.20, sides=6)
    _add_tapered_limb(m_trunk, (lean_x * 0.5, lean_y * 0.5, split_z * 0.55), (lean_x, lean_y, split_z), 0.20, 0.15, sides=6)

    limb_tips = [(lean_x, lean_y, height_m * 0.86)]
    n_limbs = 5
    for i in range(n_limbs):
        az = 2.0 * math.pi * i / n_limbs + rng.uniform(-0.28, 0.28)
        reach = crown_r * rng.uniform(0.55, 0.85)
        tip_z = split_z + (height_m - split_z) * rng.uniform(0.45, 0.82)
        p1 = (lean_x + math.cos(az) * reach, lean_y + math.sin(az) * reach, tip_z)
        _add_tapered_limb(m_trunk, (lean_x, lean_y, split_z - 0.15), p1, 0.12, 0.05, sides=5)
        limb_tips.append(p1)

    # 28 cupped botanical leaf-cluster cards forming an organic asymmetric Pacific Northwest canopy
    crown_cz = height_m * 0.68
    for idx in range(28):
        if idx < len(limb_tips):
            bx, by, bz = limb_tips[idx]
        else:
            az = rng.uniform(0.0, 2.0 * math.pi)
            elev = rng.uniform(-0.35, 0.85)
            rad = crown_r * rng.uniform(0.35, 0.92) * math.cos(elev * 0.65)
            bx = lean_x + math.cos(az) * rad
            by = lean_y + math.sin(az) * rad
            bz = crown_cz + math.sin(elev) * (height_m * 0.28)
        # Orient card tangentially outward + tilted upward so canopy looks full from street & aerial views
        out_v = np.array([bx - lean_x, by - lean_y, (bz - crown_cz) * 1.15], dtype=np.float64)
        if np.linalg.norm(out_v) < 0.05:
            out_v = np.array([0.0, 0.0, 1.0])
        out_v /= np.linalg.norm(out_v)
        yaw = rng.uniform(0.0, 2.0 * math.pi)
        ref = np.array([math.cos(yaw), math.sin(yaw), 0.35], dtype=np.float64)
        r_vec = np.cross(out_v, ref)
        if np.linalg.norm(r_vec) < 0.05:
            r_vec = np.array([1.0, 0.0, 0.0])
        u_vec = np.cross(r_vec, out_v)
        sz = rng.uniform(1.05, 1.62)
        _add_foliage_card(m_leaf, (bx, by, bz), r_vec, u_vec, sz, sz * rng.uniform(0.88, 1.12), cup=0.18)

    return m_trunk, m_leaf


def build_pnw_conifer(seed: int, height_m: float = 28.0, base_r: float = 5.6, tiers: int = 8):
    """Build a towering Stanley Park Douglas Fir / Western Red Cedar (tapered trunk + drooping bough frond cards)."""
    rng = random.Random(seed)
    m_trunk = SimpleMesh()
    m_frond = SimpleMesh()

    # Tapered old-growth cedar/fir trunk (6-sided, reaching 88% of tree height)
    r_base = max(0.38, base_r * 0.115)
    _add_tapered_limb(m_trunk, (0.0, 0.0, -0.8), (0.0, 0.0, height_m * 0.45), r_base, r_base * 0.62, sides=6)
    _add_tapered_limb(m_trunk, (0.0, 0.0, height_m * 0.45), (0.0, 0.0, height_m * 0.88), r_base * 0.62, 0.10, sides=6)

    # Drooping evergreen bough frond tiers from 22% to 94% height
    for ti in range(tiers):
        frac = ti / max(1, tiers - 1)  # 0 = lower broad skirt, 1 = slender crown peak
        tz = height_m * (0.22 + frac * 0.72)
        tier_r = base_r * (1.0 - frac * 0.74) * rng.uniform(0.92, 1.08)
        n_boughs = 6 if frac < 0.55 else (5 if frac < 0.85 else 4)
        az0 = rng.uniform(0.0, 2.0 * math.pi)
        for bi in range(n_boughs):
            az = az0 + 2.0 * math.pi * bi / n_boughs + rng.uniform(-0.20, 0.20)
            dx, dy = math.cos(az), math.sin(az)
            # Bough card radiates from trunk outward with realistic PNW downward droop (-18 deg lower -> +12 deg near apex)
            droop_z = -0.30 + frac * 0.48
            bough_dir = np.array([dx, dy, droop_z], dtype=np.float64)
            bough_dir /= np.linalg.norm(bough_dir)
            side_vec = np.array([-dy, dx, 0.0], dtype=np.float64)
            card_len = tier_r * rng.uniform(0.92, 1.12)
            card_w = card_len * rng.uniform(0.46, 0.60)
            # Card center sits half a bough length out from trunk (UV bottom = trunk attachment, UV top = outer needle tip!)
            ctr = np.array([0.0, 0.0, tz]) + bough_dir * (card_len * 0.52)
            _add_foliage_card(m_frond, ctr, side_vec, bough_dir, card_w, card_len * 0.54, cup=-0.16)

    # Crossed vertical leader spire cards at very top (84% -> 100% height)
    spire_h = height_m * 0.18
    spire_z = height_m * 0.91
    for a_deg in (0.0, 60.0, 120.0):
        rad = math.radians(a_deg)
        _add_foliage_card(m_frond, (0.0, 0.0, spire_z), (math.cos(rad), math.sin(rad), 0.0), (0.0, 0.0, 1.0), base_r * 0.24, spire_h * 0.55, cup=0.05)

    return m_trunk, m_frond


# ---------------------------------------------------------------------------
# 3. Collect Road-Cleared Urban & Stanley Park Tree Instances
# ---------------------------------------------------------------------------

def main() -> None:
    print("Building Phase 3B (Drive43) Pacific Northwest Botanical Foliage & ISM Tree Kit...")
    build_leaf_cluster_atlas(HERE / "T_PNW_LeafCluster.png")
    build_conifer_frond_atlas(HERE / "T_PNW_ConiferFrond.png")
    print("  Painted T_PNW_LeafCluster.png & T_PNW_ConiferFrond.png (1024x1024 RGBA)")

    # Build 4 reusable ISM mesh templates
    t_maple_tr, t_maple_lf = build_urban_deciduous(4310, height_m=7.8, crown_r=3.3)
    t_oak_tr,   t_oak_lf   = build_urban_deciduous(4320, height_m=7.2, crown_r=2.9)
    t_fir_tr,   t_fir_lf   = build_pnw_conifer(4330, height_m=28.0, base_r=5.4, tiers=8)
    t_ced_tr,   t_ced_lf   = build_pnw_conifer(4340, height_m=25.0, base_r=6.0, tiers=9)

    templates = {
        "UrbanMaple_Trunk": t_maple_tr.to_dict(),
        "UrbanMaple_Leaf":  t_maple_lf.to_dict(),
        "UrbanOak_Trunk":   t_oak_tr.to_dict(),
        "UrbanOak_Leaf":    t_oak_lf.to_dict(),
        "DouglasFir_Trunk": t_fir_tr.to_dict(),
        "DouglasFir_Leaf":  t_fir_lf.to_dict(),
        "RedCedar_Trunk":   t_ced_tr.to_dict(),
        "RedCedar_Leaf":    t_ced_lf.to_dict(),
    }

    cs = lm.CoordSystem()
    district = json.loads((HERE / "district.json").read_text(encoding="utf8"))
    routes = json.loads((HERE / "routes.json").read_text(encoding="utf8"))
    shells = json.loads((HERE / "shells.json").read_text(encoding="utf8"))
    road = RoadSurface(district["meshes"]["Road"])
    dt_road_tree, _ = build_road_kd(routes)

    shell_polys = []
    for s in shells:
        ring = s.get("outline")
        if ring and len(ring) >= 3:
            p = sh.Polygon(ring)
            if p.is_valid and p.area > 10.0:
                shell_polys.append(p)
    shell_tree = sh.STRtree(shell_polys)

    def inside_building(x: float, y: float, pad: float = 2.0) -> bool:
        pt = sh.Point(x, y).buffer(pad)
        for idx in shell_tree.query(pt):
            if shell_polys[idx].intersects(pt):
                return True
        return False

    instances: dict[str, list[list[float]]] = {
        "UrbanMaple": [],
        "UrbanOak":   [],
        "DouglasFir": [],
        "RedCedar":   [],
    }
    rng = random.Random(4343)

    # A. Urban Pacific Blvd, Beach Ave & West End Boulevard Street Trees (replaces octahedron WaterfrontFoliage & WestEnd blobs!)
    placed_urban: list[tuple[float, float]] = []
    urban_corridors = ("Pacific", "Beach", "Robson", "Denman", "Davie", "Barclay", "Comox", "Haro", "Pendrell", "Burnaby", "Harwood", "Cardero", "Coal Harbour")
    for l in routes:
        st = l.get("street", "")
        if not any(k in st for k in urban_corridors):
            continue
        pts_xy = np.asarray(l["pts"], dtype=np.float64)[:, :2] / 100.0
        ls = sh.LineString(pts_xy)
        if ls.length < 18.0:
            continue
        spacing = 22.0 if any(k in st for k in ("Pacific", "Beach")) else 28.0
        d = 12.0
        while d < ls.length - 10.0:
            pt = ls.interpolate(d)
            p0 = ls.interpolate(max(0.0, d - 1.5))
            p1 = ls.interpolate(min(ls.length, d + 1.5))
            tx, ty = p1.x - p0.x, p1.y - p0.y
            tl = math.hypot(tx, ty) or 1.0
            nx, ny = -ty / tl, tx / tl
            for side in (-1.0, 1.0):
                off = 7.6 if any(k in st for k in ("Pacific", "Beach")) else 6.8
                ux, uy = pt.x + side * off * nx, pt.y + side * off * ny
                if any((ux - px) ** 2 + (uy - py) ** 2 < 16.0 * 16.0 for px, py in placed_urban):
                    continue
                rd, _ = dt_road_tree.query([ux, uy], k=1)
                if rd < 6.4 or inside_building(ux, uy, 2.2):
                    continue
                # Keep Yaletown Mainland/Hamilton pilot clean
                if -240.0 < ux < 240.0 and -240.0 < uy < 240.0:
                    continue
                gz = float(road.z_at(np.array([ux, uy]))) + 0.12
                species = "UrbanMaple" if rng.random() < 0.55 else "UrbanOak"
                sc_xy = rng.uniform(0.84, 1.18)
                sc_z = rng.uniform(0.86, 1.20)
                instances[species].append([
                    round(ux * 100.0, 1), round(uy * 100.0, 1), round(gz * 100.0, 1),
                    round(rng.uniform(0.0, 360.0), 1), round(sc_xy, 3), round(sc_xy, 3), round(sc_z, 3),
                ])
                placed_urban.append((ux, uy))
            d += spacing

    # B. Stanley Park & Causeway Old-Growth Rainforest Conifers (replaces ALL 520+ stacked 6-sided cone pyramids!)
    pts, s_u, sample_lidar_xy, _, _ = build_stanley_centerline(cs, road)
    n = len(pts)
    tang = np.zeros((n, 2), dtype=np.float64)
    tang[1:-1] = pts[2:, :2] - pts[:-2, :2]
    tang[0] = pts[1, :2] - pts[0, :2]
    tang[-1] = pts[-1, :2] - pts[-2, :2]
    tang /= np.maximum(1e-6, np.hypot(tang[:, 0], tang[:, 1]))[:, None]
    right = np.column_stack([-tang[:, 1], tang[:, 0]])

    sp_tree = cKDTree(pts[:, :2])
    sp_poly = sh.Polygon(pts[:, :2]).buffer(-6.0)
    llx, lly = cs.latlon_to_xy(49.2953, -123.1445)

    # Also build Causeway centerline KDTree so NO conifer ever encroaches on Stanley Park Causeway!
    lg28 = json.loads((HERE / "lionsgate28.json").read_text(encoding="utf8"))
    cw_verts = np.asarray(lg28["meshes"]["LionsGate28_Road"]["v"], dtype=np.float64)[:, :2] / 100.0
    cw_tree = cKDTree(cw_verts)

    placed_con: list[tuple[float, float]] = []

    def try_add_conifer(tx: float, ty: float, min_sep: float = 9.0):
        if ((tx - llx) / 275.0) ** 2 + ((ty - lly) / 160.0) ** 2 < 1.0:
            return False
        if any((tx - px) ** 2 + (ty - py) ** 2 < min_sep * min_sep for px, py in placed_con):
            return False
        if float(sp_tree.query([tx, ty], k=1)[0]) < 12.5:
            return False
        if float(dt_road_tree.query([tx, ty], k=1)[0]) < 14.0:
            return False
        if float(cw_tree.query([tx, ty], k=1)[0]) < 13.5:
            return False
        gz = float(sample_lidar_xy(np.array([tx]), np.array([ty]))[0])
        if gz < -5.8:
            return False
        species = "DouglasFir" if rng.random() < 0.58 else "RedCedar"
        sc_xy = rng.uniform(0.75, 1.28)
        sc_z = rng.uniform(0.78, 1.42)
        instances[species].append([
            round(tx * 100.0, 1), round(ty * 100.0, 1), round((gz - 0.5) * 100.0, 1),
            round(rng.uniform(0.0, 360.0), 1), round(sc_xy, 3), round(sc_xy, 3), round(sc_z, 3),
        ])
        placed_con.append((tx, ty))
        return True

    # 340 roadside rainforest conifers framing Stanley Park Drive
    for idx in range(12, n - 12, 3):
        if len(placed_con) >= 340:
            break
        for side in (-1.0, 1.0):
            dist_off = rng.uniform(13.5, 38.0)
            tx = float(pts[idx, 0] + right[idx, 0] * side * dist_off)
            ty = float(pts[idx, 1] + right[idx, 1] * side * dist_off)
            if not sp_poly.contains(sh.Point(tx, ty)) and side > 0:
                continue
            try_add_conifer(tx, ty, min_sep=9.5)

    # 280 interior rainforest & Causeway canopy conifers
    for _ in range(1400):
        if len(placed_con) >= 620:
            break
        tx = rng.uniform(-2480.0, 200.0)
        ty = rng.uniform(-4120.0, -2060.0)
        if not sp_poly.contains(sh.Point(tx, ty)):
            continue
        try_add_conifer(tx, ty, min_sep=11.0)

    # Lone iconic Douglas Fir atop Siwash Rock!
    srx, sry = cs.latlon_to_xy(49.3086, -123.1558)
    instances["DouglasFir"].append([
        round((srx + 0.5) * 100.0, 1), round((sry - 0.5) * 100.0, 1), round((-8.2 + 17.8) * 100.0, 1),
        25.0, 0.45, 0.45, 0.42,
    ])

    # Bake instances into 960 m spatial super-chunks (same proven ultra-fast pipeline as corridor_kit.py!)
    CHUNK_M = 960.0
    chunk_meshes: dict[str, SimpleMesh] = {}

    def _append_inst(role: str, tmpl: dict, x_cm: float, y_cm: float, z_cm: float, yaw_deg: float, sx: float, sy: float, sz: float):
        gx = math.floor((x_cm / 100.0 + 3000.0) / CHUNK_M)
        gy = math.floor((y_cm / 100.0 + 4800.0) / CHUNK_M)
        key = f"{role}_{gx}_{gy}"
        m = chunk_meshes.get(key)
        if m is None:
            m = SimpleMesh()
            chunk_meshes[key] = m
        rad = math.radians(yaw_deg)
        ca, sa = math.cos(rad), math.sin(rad)
        base = len(m.v)
        for vx, vy, vz in tmpl["v"]:
            lx, ly, lz = vx * sx, vy * sy, vz * sz
            wx = x_cm + lx * ca - ly * sa
            wy = y_cm + lx * sa + ly * ca
            wz = z_cm + lz
            m.v.append([round(wx, 1), round(wy, 1), round(wz, 1)])
        m.uv.extend(tmpl["uv"])
        for i0, i1, i2 in tmpl["t"]:
            m.t.append([base + i0, base + i1, base + i2])

    for species, inst_list in instances.items():
        is_con = species in ("DouglasFir", "RedCedar")
        tr_t = templates[f"{species}_Trunk"]
        lf_t = templates[f"{species}_Leaf"]
        tr_role = "ConiferTrunk" if is_con else "UrbanTrunk"
        lf_role = "ConiferFrond" if is_con else "UrbanLeaf"
        for x, y, z, yaw, sx, sy, sz in inst_list:
            _append_inst(tr_role, tr_t, x, y, z, yaw, sx, sy, sz)
            _append_inst(lf_role, lf_t, x, y, z, yaw, sx, sy, sz)

    out_meshes = {k: m.to_dict() for k, m in chunk_meshes.items() if m.t}
    payload = {
        "meshes": out_meshes,
        "counts": {k: len(v) for k, v in instances.items()},
        "chunks": len(out_meshes),
        "tris": sum(len(d["t"]) for d in out_meshes.values()),
    }
    out_path = HERE / "foliage43.json"
    out_path.write_text(json.dumps(payload, separators=(",", ":")), encoding="utf8")
    print(f"Wrote {out_path} ({out_path.stat().st_size / 1e6:.2f} MB) | chunks={payload['chunks']} tris={payload['tris']} counts={payload['counts']}")


if __name__ == "__main__":
    main()
