"""Build distant Downtown Vancouver skyline backdrop + Helmcken Plaza upgrade.

Run externally with uv (not inside Unreal):
    uv run --no-project --with "shapely>=2.1" --with scipy python Tools/FirstDrive/district_landmarks.py

Outputs:
    Tools/FirstDrive/landmarks.json
"""
from collections import defaultdict
from pathlib import Path
import csv
import json
import math
import numpy as np
import shapely as sh
from scipy.interpolate import RegularGridInterpolator
from scipy.ndimage import gaussian_filter
from scipy.spatial import cKDTree

HERE = Path(__file__).resolve().parent
SRC = HERE.parent / 'Yaletown'
OUT_PATH = HERE / 'landmarks.json'


def read_json(name: str):
    return json.loads((SRC / name).read_text(encoding='utf8'))


# ---------------------------------------------------------------------------
# 1. Load Yaletown road network, height field, and exclusion polygons
#    (matches geometry.py coordinate & height conventions identically)
# ---------------------------------------------------------------------------
network = read_json('network.json')
profiles = read_json('profiles.json')['profiles']
streets_data = read_json('streets.json')
buildings_data = read_json('buildings.json')['buildings']
widths = {v['link']: v for v in csv.DictReader((SRC / 'widths.csv').open(encoding='utf8'))}

carriage = []
for link in profiles:
    if link['mode'] == 'plaza':
        continue
    line = sh.LineString([v[:2] for v in link['xyz']])
    w = widths[link['a'] + '-' + link['b']]
    carriage.extend([
        line.buffer(-float(w['left_m']), single_sided=True),
        line.buffer(float(w['right_m']), single_sided=True),
    ])

streets = sh.union_all(
    carriage + [sh.Point(n['xy']).buffer(7) for n in network['nodes'].values()]
)
streets = streets.buffer(4, quad_segs=4).buffer(-4, quad_segs=4).simplify(0.12)

mask = sh.union_all(
    [streets.buffer(18)]
    + [sh.Polygon([network['nodes'][i]['xy'] for i in ring]) for ring in network['blocks']]
)

building_polys = [
    sh.Polygon(r['rings'][0], r['rings'][1:])
    for r in buildings_data
    if r.get('height_m')
]
buildings_union = sh.union_all(building_polys)

# Strict skyline exclusion zone: 10-block drivable area + 45 m buffer (plus existing buildings)
skyline_mask_excl = mask.buffer(45.0)
skyline_full_excl = sh.union_all([skyline_mask_excl, buildings_union.buffer(12.0)])

# Continuous height field identical to geometry.py
cloud = np.unique(np.array([pt for p in profiles for pt in p['xyz']]), axis=0)
gx, gy = [
    np.arange(math.floor(lo) - 70, math.ceil(hi) + 71, 2.0)
    for lo, hi in zip(cloud.min(0)[:2], cloud.max(0)[:2])
]
xx, yy = np.meshgrid(gx, gy, indexing='ij')
dist, idx = cKDTree(cloud[:, :2]).query(np.c_[xx.ravel(), yy.ravel()], k=8)
wt = 1 / (0.4 + dist ** 2) ** 1.5
zz = gaussian_filter(((cloud[idx, 2] * wt).sum(1) / wt.sum(1)).reshape(xx.shape), 0.85)
height = RegularGridInterpolator((gx, gy), zz, bounds_error=False, fill_value=None)


def ground(u: float, v: float) -> float:
    return float(height((u, v)))


# ---------------------------------------------------------------------------
# 2. UE5.9 GeometryScript left-handed mesh builder helpers (same winding as geometry.py)
# ---------------------------------------------------------------------------
meshes = defaultdict(lambda: {'v': [], 't': []})
indices = defaultdict(dict)


def vertex(key: str, p) -> int:
    pos = tuple(round(float(c) * 100.0, 2) for c in p)
    table = indices[key]
    if pos not in table:
        table[pos] = len(table)
        meshes[key]['v'].append(list(pos))
    return table[pos]


def tri(key: str, a, b, c) -> None:
    ids = [vertex(key, v) for v in (a, b, c)]
    if len(set(ids)) == 3:
        meshes[key]['t'].append(ids)


def top(key: str, poly: sh.Polygon, z_fn) -> None:
    for t in sh.get_parts(sh.constrained_delaunay_triangles(poly)):
        a, b, c = list(sh.orient_polygons(t, exterior_cw=True).exterior.coords)[:3]
        if t.area > 0.0001:
            tri(key, *[(u, v, z_fn(u, v)) for u, v in (a, b, c)])


def sides(key: str, poly: sh.Polygon, low_fn, high_fn) -> None:
    poly = sh.orient_polygons(poly)
    for ring in [poly.exterior, *poly.interiors]:
        coords = list(ring.coords)
        for a, b in zip(coords, coords[1:]):
            p, q = (*a, low_fn(*a)), (*b, low_fn(*b))
            r, s = (*a, high_fn(*a)), (*b, high_fn(*b))
            tri(key, p, r, q)
            tri(key, q, r, s)


def box_prism(key: str, cx: float, cy: float, z0: float, z1: float, r: float, sides_n: int = 6) -> None:
    pts = [
        (cx + r * math.cos(2 * math.pi * i / sides_n), cy + r * math.sin(2 * math.pi * i / sides_n))
        for i in range(sides_n)
    ]
    poly = sh.Polygon(pts)
    top(key, poly, lambda u, v: z1)
    sides(key, poly, lambda u, v: z0, lambda u, v: z1)


def orient_rect(cx: float, cy: float, ux: float, uy: float, length: float, width: float) -> sh.Polygon:
    nx, ny = -uy, ux
    hl, hw = length * 0.5, width * 0.5
    return sh.Polygon([
        (cx - ux * hl - nx * hw, cy - uy * hl - ny * hw),
        (cx + ux * hl - nx * hw, cy + uy * hl - ny * hw),
        (cx + ux * hl + nx * hw, cy + uy * hl + ny * hw),
        (cx - ux * hl + nx * hw, cy - uy * hl + ny * hw),
    ])


def octa_bulb(key: str, cx: float, cy: float, cz: float, r: float, hz: float) -> None:
    """8-triangle outward-wound octahedron for overhead warm festoon light bulbs."""
    top_pt = (cx, cy, cz + hz)
    bot_pt = (cx, cy, cz - hz)
    # CCW ring in (X, Y) so e_i -> e_{i+1} matches sides() outward winding
    eq = [
        (cx + r, cy, cz),
        (cx, cy + r, cz),
        (cx - r, cy, cz),
        (cx, cy - r, cz),
    ]
    for i in range(4):
        p = eq[i]
        q = eq[(i + 1) % 4]
        tri(key, p, top_pt, q)
        tri(key, p, q, bot_pt)


def ellipse_ring(cx: float, cy: float, rx: float, ry: float, rot_rad: float, n: int):
    """Return CCW 2D points around an oriented ellipse."""
    cr, sr = math.cos(rot_rad), math.sin(rot_rad)
    pts = []
    for i in range(n):
        th = 2.0 * math.pi * i / n
        lx, ly = rx * math.cos(th), ry * math.sin(th)
        pts.append((cx + lx * cr - ly * sr, cy + lx * sr + ly * cr))
    return pts


def quad_ring_band(key: str, outer_pts, z_outer: float, inner_pts, z_inner: float) -> None:
    """Sloped/flat annular ribbon from CCW outer ring to CCW inner ring facing UP/OUTWARD."""
    n = len(outer_pts)
    for i in range(n):
        j = (i + 1) % n
        o0 = (*outer_pts[i], z_outer)
        o1 = (*outer_pts[j], z_outer)
        i0 = (*inner_pts[i], z_inner)
        i1 = (*inner_pts[j], z_inner)
        # In UE LH coords, (p2-p0)x(p1-p0) points UP/OUTWARD for (o0, i0, o1) & (o1, i0, i1)
        tri(key, o0, i0, o1)
        tri(key, o1, i0, i1)


def spire_mast(key: str, base_xy, top_xy, z0: float, z1: float, r0: float, r1: float) -> None:
    """3-sided tapered prism mast (6 tris) for BC Place angled cable masts."""
    bx, by = base_xy
    tx, ty = top_xy
    b_ring = [
        (bx + r0 * math.cos(2 * math.pi * k / 3), by + r0 * math.sin(2 * math.pi * k / 3), z0)
        for k in range(3)
    ]
    t_ring = [
        (tx + r1 * math.cos(2 * math.pi * k / 3), ty + r1 * math.sin(2 * math.pi * k / 3), z1)
        for k in range(3)
    ]
    for k in range(3):
        kn = (k + 1) % 3
        tri(key, b_ring[k], t_ring[k], b_ring[kn])
        tri(key, b_ring[kn], t_ring[k], t_ring[kn])


# ---------------------------------------------------------------------------
# 3. PART 1A — BC Place Stadium (NE beyond Cambie/Nelson, ~320-480 m NE)
# ---------------------------------------------------------------------------
# Vancouver street-grid basis vectors (verified from network.json):
#   NE (up Hamilton/Mainland toward Nelson/Smithe): (+0.703, -0.711)
#   SE (down Nelson/Davie/Drake toward False Creek): (+0.711, +0.703)
U_NE = (0.7035, -0.7107)
U_SE = (0.7107, 0.7035)


def build_bc_place() -> None:
    # Positioned ~333 m NE of Cambie/Nelson (CN) and ~372 m ENE of Mainland/Nelson (MN),
    # clearly visible looking up Mainland, Hamilton, and along Nelson!
    cx, cy = 595.0, -315.0
    rot = math.radians(-45.0)
    n_seg = 18

    # Lower concrete podium apron (Stone)
    pod_pts = ellipse_ring(cx, cy, 114.0, 92.0, rot, n_seg)
    pod_poly = sh.Polygon(pod_pts)
    assert not pod_poly.intersects(skyline_full_excl), 'BC Place overlaps exclusion zone'
    sides('Stone', pod_poly, lambda u, v: -6.0, lambda u, v: 13.5)
    top('Stone', pod_poly, lambda u, v: 13.5)

    # Iconic dark stadium bowl (Slate)
    bowl_pts = ellipse_ring(cx, cy, 108.0, 86.0, rot, n_seg)
    bowl_poly = sh.Polygon(bowl_pts)
    sides('Slate', bowl_poly, lambda u, v: 13.0, lambda u, v: 34.5)

    # Glowing Northern Lights LED facade band + cable-suspended translucent roof ring (BCPlaceGlow)
    glow_outer = ellipse_ring(cx, cy, 109.5, 87.5, rot, n_seg)
    glow_poly = sh.Polygon(glow_outer)
    sides('BCPlaceGlow', glow_poly, lambda u, v: 34.0, lambda u, v: 46.5)

    roof_inner = ellipse_ring(cx, cy, 50.0, 38.0, rot, n_seg)
    quad_ring_band('BCPlaceGlow', glow_outer, 46.5, roof_inner, 57.5)

    # Inner dark retractable-roof oculus cap (Slate)
    oculus_poly = sh.Polygon(roof_inner)
    top('Slate', oculus_poly, lambda u, v: 56.8)

    # 12 iconic outward-canting cable masts rising above the glowing roof crown
    n_masts = 12
    cr, sr = math.cos(rot), math.sin(rot)
    for i in range(n_masts):
        th = 2.0 * math.pi * i / n_masts
        ct, st_a = math.cos(th), math.sin(th)
        # Base at outer bowl rim, tipping slightly outward like BC Place's 36 steel masts
        b_lx, b_ly = 104.0 * ct, 82.0 * st_a
        m_lx, m_ly = 112.0 * ct, 89.0 * st_a
        t_lx, t_ly = 118.0 * ct, 94.0 * st_a
        b_xy = (cx + b_lx * cr - b_ly * sr, cy + b_lx * sr + b_ly * cr)
        m_xy = (cx + m_lx * cr - m_ly * sr, cy + m_lx * sr + m_ly * cr)
        t_xy = (cx + t_lx * cr - t_ly * sr, cy + t_lx * sr + t_ly * cr)
        spire_mast('Stone', b_xy, m_xy, 32.0, 56.0, 2.2, 1.4)
        spire_mast('BCPlaceGlow', m_xy, t_xy, 56.0, 71.0, 1.4, 0.55)


# ---------------------------------------------------------------------------
# 4. PART 1B — Surrounding Downtown High-Rise Silhouettes
#    (Slate / Stone towers + sparse TowerWarm / TowerCool window strips)
# ---------------------------------------------------------------------------
DISTRICT_CENTER = (20.0, -180.0)


def add_skyline_tower(
    tid: int,
    cx: float,
    cy: float,
    w_ne: float,
    w_se: float,
    base_z: float,
    height_m: float,
    mat_key: str,
    stepped: bool = True,
    window_bands: int = 3,
) -> bool:
    """Build a distant downtown high-rise strictly outside skyline_full_excl."""
    poly = orient_rect(cx, cy, U_NE[0], U_NE[1], w_ne, w_se)
    if poly.intersects(skyline_full_excl):
        return False

    roof_z = base_z + height_m
    top(mat_key, poly, lambda u, v, z=roof_z: z)
    sides(mat_key, poly, lambda u, v, z=base_z: z, lambda u, v, z=roof_z: z)

    # Optional stepped upper penthouse crown for varied Vancouver skyline silhouette
    if stepped and height_m >= 72.0:
        crown_h = min(18.0, height_m * 0.16)
        crown_poly = orient_rect(cx, cy, U_NE[0], U_NE[1], w_ne * 0.64, w_se * 0.64)
        c_top = roof_z + crown_h
        top(mat_key, crown_poly, lambda u, v, z=c_top: z)
        sides(mat_key, crown_poly, lambda u, v, z=roof_z - 0.5: z, lambda u, v, z=c_top: z)

    # Sparse lit horizontal window strips on the 1-2 faces turned toward Yaletown
    if window_bands > 0:
        ring = list(sh.orient_polygons(poly).exterior.coords)
        to_dist = (DISTRICT_CENTER[0] - cx, DISTRICT_CENTER[1] - cy)
        dl = math.hypot(*to_dist) or 1.0
        dx_c, dy_c = to_dist[0] / dl, to_dist[1] / dl

        for ei, (ea, eb) in enumerate(zip(ring, ring[1:])):
            edx, edy = eb[0] - ea[0], eb[1] - ea[1]
            elen = math.hypot(edx, edy)
            if elen < 12.0:
                continue
            eux, euy = edx / elen, edy / elen
            enx, eny = euy, -eux
            mx, my = (ea[0] + eb[0]) * 0.5, (ea[1] + eb[1]) * 0.5
            if poly.contains(sh.Point(mx + enx * 0.2, my + eny * 0.2)):
                enx, eny = -enx, -eny
            # Only place window strips on faces visibly facing Yaletown
            if enx * dx_c + eny * dy_c < 0.15:
                continue

            z_span = max(14.0, height_m - 16.0)
            for bi in range(window_bands):
                frac = (bi + 0.6) / (window_bands + 0.2)
                fz = base_z + 14.0 + z_span * frac
                if fz + 2.6 >= roof_z - 2.0:
                    continue
                h_val = (tid * 37 + ei * 19 + bi * 11) % 10
                if h_val < 3:
                    continue
                wkey = 'TowerWarm' if (h_val % 2 == 0) else 'TowerCool'
                # Slight horizontal offset variation so strips feel inhabited, not uniform grids
                u0 = elen * (0.10 + 0.08 * ((tid + bi) % 3))
                u1 = elen * (0.90 - 0.08 * ((tid + bi + 1) % 3))
                if u1 - u0 < 6.0:
                    continue
                p0 = (ea[0] + eux * u0 + enx * 0.28, ea[1] + euy * u0 + eny * 0.28)
                p1 = (ea[0] + eux * u1 + enx * 0.28, ea[1] + euy * u1 + eny * 0.28)
                # Ensure window strip vertices are also outside exclusion zone
                if skyline_mask_excl.contains(sh.Point(p0)) or skyline_mask_excl.contains(sh.Point(p1)):
                    continue
                tri(wkey, (*p0, fz), (*p0, fz + 2.3), (*p1, fz))
                tri(wkey, (*p1, fz), (*p0, fz + 2.3), (*p1, fz + 2.3))

    return True


def build_downtown_skyline() -> int:
    # Curated 360-degree downtown Vancouver skyline framing all 4 quadrants.
    # Format: (cx, cy, w_ne, w_se, base_z, height_m, mat_key, stepped, window_bands)
    tower_specs = [
        # --- NW QUADRANT: Granville / Burrard / Downtown Core (beyond Richards St) ---
        # Near backdrop framing Davie NW, Helmcken NW, Nelson NW, Drake NW
        (-380, -320, 46, 36, 4.0, 96.0, 'Slate', True, 4),
        (-305, -405, 42, 34, 6.0, 118.0, 'Stone', True, 4),
        (-220, -485, 48, 38, 8.0, 134.0, 'Slate', True, 4),
        (-125, -565, 44, 34, 9.0, 112.0, 'Slate', True, 3),
        (-25, -635, 50, 38, 10.0, 146.0, 'Stone', True, 4),
        (-455, -230, 44, 34, 2.0, 88.0, 'Stone', True, 3),
        (-510, -145, 42, 36, 1.0, 98.0, 'Slate', True, 3),
        # Tall hero skyline wall behind NW near row
        (-495, -420, 56, 44, 5.0, 148.0, 'Slate', True, 3),
        (-390, -525, 58, 44, 7.0, 162.0, 'Slate', True, 4),
        (-275, -625, 54, 42, 9.0, 152.0, 'Stone', True, 3),
        (-150, -710, 56, 44, 10.0, 138.0, 'Slate', True, 3),
        (-575, -305, 52, 42, 3.0, 128.0, 'Stone', False, 3),

        # --- NE QUADRANT: Robson / Smithe / Library / Stadium District (flanking BC Place) ---
        # Framing Richards NE, Homer NE, Hamilton NE, Mainland NE without blocking BC Place (568,-352)
        (85, -675, 46, 36, 9.0, 124.0, 'Slate', True, 3),
        (195, -685, 50, 38, 8.0, 142.0, 'Stone', True, 4),
        (305, -645, 46, 36, 6.0, 116.0, 'Slate', True, 3),
        (415, -590, 48, 36, 4.0, 132.0, 'Slate', True, 4),
        (515, -535, 44, 36, 2.0, 104.0, 'Stone', True, 3),
        (405, -485, 40, 32, 3.0, 84.0, 'Slate', False, 3),
        # East / SE of Cambie & Nelson (Parq / Rogers Arena / False Creek North)
        (535, -85, 46, 36, -3.0, 92.0, 'Slate', True, 4),
        (615, -15, 52, 38, -4.0, 108.0, 'Stone', True, 3),
        (495, 45, 44, 34, -4.0, 82.0, 'Slate', True, 3),
        (595, 115, 48, 36, -5.0, 96.0, 'Slate', True, 3),
        (710, -145, 52, 40, -3.0, 112.0, 'Stone', True, 3),

        # --- SW QUADRANT: Downtown South / Beach District / Granville Bridge (beyond Drake St) ---
        (-485, -25, 44, 36, 1.0, 94.0, 'Slate', True, 3),
        (-435, 75, 46, 36, 0.0, 116.0, 'Stone', True, 4),
        (-365, 165, 48, 36, -1.0, 132.0, 'Slate', True, 4),
        (-285, 245, 44, 36, -2.0, 104.0, 'Slate', True, 3),
        (-190, 295, 42, 34, -3.0, 86.0, 'Stone', False, 3),
        # Outer SW skyline wall
        (-545, 135, 54, 42, -1.0, 138.0, 'Slate', True, 3),
        (-455, 245, 52, 42, -2.0, 146.0, 'Slate', True, 3),
        (-345, 335, 50, 40, -3.0, 118.0, 'Stone', True, 3),

        # --- SE FAR SHORE: Fairview Slopes / Olympic Village across False Creek ---
        # Low-to-mid-rise skyline beyond the False Creek water plane so looking down Davie/Drake
        # sees distant city lights reflecting in the dark creek water.
        (-30, 625, 54, 34, -8.5, 44.0, 'Stone', False, 2),
        (85, 605, 58, 36, -8.5, 56.0, 'Slate', False, 2),
        (210, 565, 56, 36, -8.5, 48.0, 'Stone', False, 2),
        (335, 515, 58, 36, -8.5, 62.0, 'Slate', False, 2),
        (465, 445, 54, 36, -8.5, 52.0, 'Stone', False, 2),
        (590, 365, 56, 36, -8.5, 58.0, 'Slate', False, 2),
    ]

    placed = 0
    for tid, spec in enumerate(tower_specs):
        if add_skyline_tower(tid, *spec):
            placed += 1
    return placed


# ---------------------------------------------------------------------------
# 5. PART 1C — False Creek Water Hint (z = -8.2 m local sea level, ~180-550 m S of Pacific)
# ---------------------------------------------------------------------------
def build_false_creek_water() -> None:
    sea_level_z = -8.2
    # Spans ~180-550 m south/SE of Pacific Blvd (from west of Drake to east of Cambie)
    # framing the full sightlines looking down Davie (MD->DP) and Drake (HK->KP).
    raw_water = sh.Polygon([
        (-155.0, 345.0),
        (30.0, 265.0),
        (225.0, 200.0),
        (445.0, 145.0),
        (615.0, 260.0),
        (485.0, 425.0),
        (295.0, 525.0),
        (85.0, 585.0),
        (-95.0, 575.0),
    ])
    # Strictly outside 10-block drivable area + 45 m buffer (and existing buildings)
    water_poly = raw_water.difference(mask.buffer(50.0)).difference(buildings_union.buffer(18.0))
    for part in sh.get_parts(water_poly):
        if part.area < 500.0:
            continue
        # Lightly segmentize edges so large plane triangulates cleanly (~20-40 tris)
        clean = part.simplify(4.0).segmentize(140.0)
        top('Water', clean, lambda u, v, z=sea_level_z: z)


# ---------------------------------------------------------------------------
# 6. PART 2 — Helmcken Neighbourhood Plaza (HE to ME) Upgrade
#    - PlazaBrick (~2 cm above sidewalk), Pole bollards (outside streets.buffer(0.4)),
#      Dock timber planters, PendantGlow overhead festoon bulbs, <= 4 warm PointLights
# ---------------------------------------------------------------------------
def build_helmcken_plaza():
    plaza_link = next(p for p in profiles if p['mode'] == 'plaza')
    plaza_line = sh.LineString([p[:2] for p in plaza_link['xyz']])

    # Direction along Helmcken Plaza from Hamilton (HE) to Mainland (ME)
    p_start = plaza_link['xyz'][0][:2]
    p_end = plaza_link['xyz'][-1][:2]
    dx, dy = p_end[0] - p_start[0], p_end[1] - p_start[1]
    L = math.hypot(dx, dy)
    ux, uy = dx / L, dy / L           # HE -> ME (~SE)
    nx, ny = -uy, ux                  # perpendicular across plaza (~SW)

    # Clipped centerline strictly outside streets.buffer(0.4)
    street_guard = streets.buffer(0.4)
    clipped = plaza_line.difference(street_guard)
    if clipped.geom_type != 'LineString':
        clipped = max(sh.get_parts(clipped), key=lambda g: g.length)
    clip_len = clipped.length

    # Collect existing sidewalk poles/furniture near plaza so planters avoid clipping them
    existing_obs = []
    zone = plaza_line.buffer(10.0)
    for f in streets_data['features']:
        if f['properties'].get('kind') in ('light pole', 'waste_basket', 'hydrant', 'bench'):
            g = sh.geometry.shape(f['geometry'])
            if g.intersects(zone):
                existing_obs.append(g.centroid)

    # 2A. Raised warm brick-paver plaza surface (PlazaBrick: +2.0 cm above 0.155 m sidewalk)
    paver_poly = (
        plaza_line.buffer(5.55, cap_style='flat')
        .difference(streets.buffer(0.50))
        .difference(buildings_union.buffer(0.25))
    )
    for part in sh.get_parts(paver_poly):
        if part.area < 2.0:
            continue
        part = part.simplify(0.08).segmentize(3.5)
        top('PlazaBrick', part, lambda u, v: ground(u, v) + 0.175)
        sides('PlazaBrick', part, lambda u, v: ground(u, v) + 0.145, lambda u, v: ground(u, v) + 0.175)

    # 2B. Protective dark-steel bollards (Pole) at both Hamilton (HE) and Mainland (ME) entrances
    # Placed 1.35 m inside each entrance so every bollard vertex stays well clear of streets.buffer(0.4)
    bollard_count = 0
    for dist_along in (1.35, clip_len - 1.35):
        base_pt = clipped.interpolate(dist_along)
        for lat in (-4.0, -2.0, 0.0, 2.0, 4.0):
            bx = base_pt.x + nx * lat
            by = base_pt.y + ny * lat
            b_foot = sh.Point(bx, by).buffer(0.14)
            if street_guard.intersects(b_foot) or buildings_union.intersects(b_foot):
                continue
            gz = ground(bx, by)
            box_prism('Pole', bx, by, gz + 0.14, gz + 1.04, 0.095, sides_n=6)
            bollard_count += 1

    # 2C. Timber planters (Dock) lining both sides of the pedestrian plaza
    planter_count = 0
    for frac in (0.24, 0.50, 0.74):
        c_pt = clipped.interpolate(clip_len * frac)
        for sgn in (-1.0, 1.0):
            lat = sgn * 3.85
            px = c_pt.x + nx * lat
            py = c_pt.y + ny * lat
            # Nudge slightly inward if an existing light pole sits nearby
            if any(sh.Point(px, py).distance(obs) < 1.9 for obs in existing_obs):
                px = c_pt.x + nx * (sgn * 3.15)
                py = c_pt.y + ny * (sgn * 3.15)
            body = orient_rect(px, py, ux, uy, 3.10, 1.08)
            rim = orient_rect(px, py, ux, uy, 3.24, 1.22)
            if street_guard.intersects(rim) or buildings_union.intersects(rim):
                continue
            gz = ground(px, py)
            sides('Dock', body, lambda u, v, z=gz + 0.15: z, lambda u, v, z=gz + 0.72: z)
            top('Dock', body, lambda u, v, z=gz + 0.72: z)
            sides('Dock', rim, lambda u, v, z=gz + 0.70: z, lambda u, v, z=gz + 0.79: z)
            top('Dock', rim, lambda u, v, z=gz + 0.79: z)
            planter_count += 1

    # 2D. Overhead warm festoon string-light bulbs (PendantGlow) + slender anchor posts (Pole)
    strand_fracs = (0.16, 0.33, 0.50, 0.67, 0.84)
    post_lat = 5.15
    bulb_count = 0
    post_count = 0

    for si, frac in enumerate(strand_fracs):
        c_pt = clipped.interpolate(clip_len * frac)
        p_a = (c_pt.x - nx * post_lat, c_pt.y - ny * post_lat)
        p_b = (c_pt.x + nx * post_lat, c_pt.y + ny * post_lat)

        # Slender dark-steel festoon anchor posts on both sides of the plaza
        for ax, ay in (p_a, p_b):
            a_foot = sh.Point(ax, ay).buffer(0.10)
            if not street_guard.intersects(a_foot) and not buildings_union.intersects(a_foot):
                gz_p = ground(ax, ay)
                box_prism('Pole', ax, ay, gz_p + 0.14, gz_p + 5.25, 0.06, sides_n=6)
                post_count += 1

        # Slight diagonal alternation on interior strands for warm lively cafe-plaza pattern
        if si % 2 == 1 and si + 1 < len(strand_fracs):
            c_next = clipped.interpolate(clip_len * strand_fracs[si + 1])
            p_end_strand = (c_next.x + nx * post_lat, c_next.y + ny * post_lat)
        else:
            p_end_strand = p_b

        za = ground(*p_a) + 5.10
        zb = ground(*p_end_strand) + 5.10
        n_bulbs = 9
        for bi in range(n_bulbs):
            s = (bi + 0.5) / n_bulbs
            bx = p_a[0] + (p_end_strand[0] - p_a[0]) * s
            by = p_a[1] + (p_end_strand[1] - p_a[1]) * s
            if street_guard.contains(sh.Point(bx, by)):
                continue
            # Parabolic catenary droop (~0.62 m sag at mid-span)
            sag = 4.0 * s * (1.0 - s) * 0.62
            bz = za + (zb - za) * s - sag
            octa_bulb('PendantGlow', bx, by, bz, r=0.095, hz=0.115)
            bulb_count += 1

    # 2E. Budgeted warm PointLights (<= 4) beneath the festoon canopy
    plaza_lights = []
    for frac in (0.20, 0.40, 0.60, 0.80):
        lp = clipped.interpolate(clip_len * frac)
        gz_l = ground(lp.x, lp.y)
        plaza_lights.append([
            round(lp.x * 100.0, 1),
            round(lp.y * 100.0, 1),
            round((gz_l + 4.15) * 100.0, 1),
        ])

    return bollard_count, planter_count, post_count, bulb_count, plaza_lights


# ---------------------------------------------------------------------------
# 7. Generate, verify strictly offline, and emit Tools/FirstDrive/landmarks.json
# ---------------------------------------------------------------------------
SKYLINE_KEYS = ('BCPlaceGlow', 'Water', 'Slate', 'Stone', 'TowerWarm', 'TowerCool')
PLAZA_KEYS = ('PlazaBrick', 'Pole', 'Dock', 'PendantGlow')


def verify_meshes(plaza_lights) -> None:
    street_guard = streets.buffer(0.4)
    skyline_tris = 0
    plaza_tris = 0

    for key, data in meshes.items():
        vs = data['v']
        ts = data['t']
        n_v = len(vs)
        assert n_v > 0 and len(ts) > 0, f'Empty mesh for {key}'

        # Validate coordinates and spatial boundaries
        for x_cm, y_cm, z_cm in vs:
            assert all(math.isfinite(c) for c in (x_cm, y_cm, z_cm)), f'Non-finite vertex in {key}'
            pt = sh.Point(x_cm / 100.0, y_cm / 100.0)
            assert not streets.contains(pt), f'Vertex in {key} encroaches drivable streets at ({x_cm/100:.2f}, {y_cm/100:.2f})'
            if key in SKYLINE_KEYS:
                assert not skyline_mask_excl.contains(pt), (
                    f'Skyline vertex in {key} inside 10-block+45m buffer at ({x_cm/100:.2f}, {y_cm/100:.2f})'
                )
            elif key in PLAZA_KEYS:
                assert not street_guard.contains(pt), (
                    f'Plaza vertex in {key} inside streets.buffer(0.4) at ({x_cm/100:.2f}, {y_cm/100:.2f})'
                )

        # Validate triangles (indices, non-degenerate, area > 0)
        for i0, i1, i2 in ts:
            assert 0 <= i0 < n_v and 0 <= i1 < n_v and 0 <= i2 < n_v, f'Bad tri index in {key}'
            assert len({i0, i1, i2}) == 3, f'Degenerate index tri in {key}'
            a, b, c = vs[i0], vs[i1], vs[i2]
            e1 = (b[0] - a[0], b[1] - a[1], b[2] - a[2])
            e2 = (c[0] - a[0], c[1] - a[1], c[2] - a[2])
            cx_n = e1[1] * e2[2] - e1[2] * e2[1]
            cy_n = e1[2] * e2[0] - e1[0] * e2[2]
            cz_n = e1[0] * e2[1] - e1[1] * e2[0]
            area2 = math.sqrt(cx_n * cx_n + cy_n * cy_n + cz_n * cz_n)
            assert area2 > 1e-4, f'Zero-area triangle in {key}'
            # In UE LH coords, outward normal is (c-a) x (b-a) = -(e1 x e2)
            if key == 'Water':
                assert -cz_n > 0.0, 'Water triangle normal must point +Z up'

        if key in SKYLINE_KEYS:
            skyline_tris += len(ts)
        else:
            plaza_tris += len(ts)

    total_tris = skyline_tris + plaza_tris
    assert skyline_tris < 2000, f'Skyline triangle budget exceeded: {skyline_tris} >= 2000'
    assert total_tris < 3500, f'Total triangle budget exceeded: {total_tris} >= 3500'
    assert len(plaza_lights) <= 4, f'Plaza light budget exceeded: {len(plaza_lights)} > 4'
    for lp in plaza_lights:
        assert len(lp) == 3 and all(math.isfinite(c) for c in lp)
        assert not street_guard.contains(sh.Point(lp[0] / 100.0, lp[1] / 100.0))

    print(f'VERIFIED OK: skyline={skyline_tris} tris (<2000), plaza={plaza_tris} tris, total={total_tris} tris (<3500)')
    print(f'Plaza lights: {len(plaza_lights)} (<=4)')
    for k, d in meshes.items():
        tag = 'skyline' if k in SKYLINE_KEYS else 'plaza'
        print(f'  {k:12s} [{tag:7s}]: {len(d["v"]):4d} verts, {len(d["t"]):4d} tris')


def main() -> None:
    build_bc_place()
    towers_placed = build_downtown_skyline()
    build_false_creek_water()
    bollards, planters, posts, bulbs, plaza_lights = build_helmcken_plaza()

    print(
        f'Built BC Place + {towers_placed} skyline towers + False Creek Water + '
        f'Helmcken Plaza ({bollards} bollards, {planters} planters, {posts} posts, {bulbs} bulbs)'
    )
    verify_meshes(plaza_lights)

    payload = {
        'meshes': dict(meshes),
        'plaza_lights': plaza_lights,
        'meta': {
            'skyline_keys': list(SKYLINE_KEYS),
            'plaza_keys': list(PLAZA_KEYS),
            'no_collision_keys': list(SKYLINE_KEYS) + ['PendantGlow'],
            'no_shadow_keys': list(SKYLINE_KEYS) + ['PendantGlow'],
            'recommended_materials': {
                'BCPlaceGlow': {
                    'base_rgb': [0.76, 0.80, 1.00],
                    'roughness': 0.14,
                    'metallic': 0.0,
                    'emissive_rgb': [2.20, 2.50, 5.40],
                },
                'Water': {
                    'base_rgb': [0.015, 0.028, 0.048],
                    'roughness': 0.04,
                    'metallic': 0.12,
                    'emissive_rgb': None,
                },
                'PlazaBrick': {
                    'pbr_role': 'brick',
                    'tint_rgb': [0.64, 0.38, 0.30],
                    'rough_mul': 0.56,
                    'puddle_cfg': [0.0032, 0.12],
                    'fallback_base_rgb': [0.30, 0.14, 0.10],
                    'fallback_roughness': 0.36,
                },
                'PendantGlow': {
                    'base_rgb': [1.00, 0.84, 0.48],
                    'roughness': 0.10,
                    'metallic': 0.0,
                    'emissive_rgb': [9.50, 5.80, 2.00],
                },
            },
        },
    }
    OUT_PATH.write_text(json.dumps(payload, allow_nan=False, separators=(',', ':')), encoding='utf8')
    print(f'Wrote {OUT_PATH} ({OUT_PATH.stat().st_size:,} bytes)')


if __name__ == '__main__':
    main()
