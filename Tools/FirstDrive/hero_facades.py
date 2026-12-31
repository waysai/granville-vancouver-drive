"""Build Yaletown hero architectural facades, recessed storefront interiors, and unobstructed street signage.

Run externally with uv (not in Unreal):
  uv run --no-project --with "shapely>=2.1" --with scipy python Tools/FirstDrive/hero_facades.py

Emits Tools/FirstDrive/hero_facades.json with:
  - meshes: {material_key: {"v": [[x,y,z],...], "t": [[i0,i1,i2],...]}} in Unreal cm
  - signs:  [{text, pos:[x,y,z_cm], yaw}] placed cleanly outside awning overhangs
"""
from pathlib import Path
from collections import defaultdict
import csv
import json
import math
import numpy as np
import shapely as sh
from shapely.ops import nearest_points
from scipy.spatial import cKDTree
from scipy.ndimage import gaussian_filter
from scipy.interpolate import RegularGridInterpolator

here = Path(__file__).resolve().parent
src = here.parent / 'Yaletown'


def read_json(name):
    return json.loads((src / name).read_text(encoding='utf8'))


network = read_json('network.json')
profiles = read_json('profiles.json')['profiles']
streets_data = read_json('streets.json')
buildings_raw = read_json('buildings.json')['buildings']
widths = {v['link']: v for v in csv.DictReader((src / 'widths.csv').open(encoding='utf8'))}
storefronts = list(csv.DictReader((src / 'Storefronts.csv').open(encoding='utf8')))

# ---------------------------------------------------------------------------
# 1. Exact road carriageway, guard polygon, and continuous ground height field
#    (matches Tools/FirstDrive/geometry.py bit-for-bit)
# ---------------------------------------------------------------------------
carriage = []
centres = []
for link in profiles:
    if link['mode'] == 'plaza':
        continue
    xy = [v[:2] for v in link['xyz']]
    line = sh.LineString(xy)
    w = widths[link['a'] + '-' + link['b']]
    carriage.extend([
        line.buffer(-float(w['left_m']), single_sided=True),
        line.buffer(float(w['right_m']), single_sided=True),
    ])
    centres.append(line)

streets = sh.union_all(carriage + [sh.Point(n['xy']).buffer(7) for n in network['nodes'].values()])
streets = streets.buffer(4, quad_segs=4).buffer(-4, quad_segs=4).simplify(0.12)
road_guard = streets.buffer(0.35)
road_guard_safe = streets.buffer(0.42)  # extra 7 cm margin when clipping polygons so vertices stay outside 0.35 m
centre_union = sh.union_all(centres)

cloud = np.unique(np.array([pt for p in profiles for pt in p['xyz']]), axis=0)
gx_arr, gy_arr = [
    np.arange(math.floor(lo) - 70, math.ceil(hi) + 71, 2.0)
    for lo, hi in zip(cloud.min(0)[:2], cloud.max(0)[:2])
]
xx, yy = np.meshgrid(gx_arr, gy_arr, indexing='ij')
dist, idx = cKDTree(cloud[:, :2]).query(np.c_[xx.ravel(), yy.ravel()], k=8)
wt = 1 / (0.4 + dist ** 2) ** 1.5
zz = gaussian_filter(((cloud[idx, 2] * wt).sum(1) / wt.sum(1)).reshape(xx.shape), 0.85)
height = RegularGridInterpolator((gx_arr, gy_arr), zz, bounds_error=False, fill_value=None)


def ground(u, v):
    return float(height((u, v)))


bldg_map = {}
bldg_polys = []
for rec in buildings_raw:
    if not rec['height_m']:
        continue
    poly = sh.Polygon(rec['rings'][0], rec['rings'][1:]).simplify(0.12).difference(streets.buffer(0.55))
    if poly.is_empty or poly.area < 4.0:
        continue
    bldg_map[str(rec['id'])] = (rec, poly)
    bldg_polys.append(poly)
bldg_union = sh.union_all(bldg_polys)

dock_lines = [
    sh.LineString(f['geometry']['coordinates'])
    for f in streets_data['features']
    if f['properties'].get('kind') == 'historic dock frontage'
]
awning_union = sh.union_all([
    d.buffer(1.75, cap_style='flat').difference(streets.buffer(0.15))
    for d in dock_lines
])

# ---------------------------------------------------------------------------
# 2. UE5.9 GeometryScript left-handed mesh primitives (same winding as geometry.py)
# ---------------------------------------------------------------------------
meshes = defaultdict(lambda: dict(v=[], t=[]))
indices = defaultdict(dict)


def vertex(key, p):
    pos = tuple(round(float(c) * 100.0, 2) for c in p)
    table = indices[key]
    if pos not in table:
        table[pos] = len(table)
        meshes[key]['v'].append(list(pos))
    return table[pos]


def tri(key, a, b, c):
    # Skip near-degenerate triangles in 3D metres
    e1 = (b[0] - a[0], b[1] - a[1], b[2] - a[2])
    e2 = (c[0] - a[0], c[1] - a[1], c[2] - a[2])
    cx = e2[1] * e1[2] - e2[2] * e1[1]
    cy = e2[2] * e1[0] - e2[0] * e1[2]
    cz = e2[0] * e1[1] - e2[1] * e1[0]
    if cx * cx + cy * cy + cz * cz < 1e-10:
        return
    ids = [vertex(key, v) for v in (a, b, c)]
    if len(set(ids)) == 3:
        meshes[key]['t'].append(ids)


def tri_oriented(key, a, b, c, desired_n):
    """Emit triangle oriented so UE left-handed outward normal ((c-a) x (b-a)) aligns with desired_n."""
    e1 = (b[0] - a[0], b[1] - a[1], b[2] - a[2])
    e2 = (c[0] - a[0], c[1] - a[1], c[2] - a[2])
    nx = e2[1] * e1[2] - e2[2] * e1[1]
    ny = e2[2] * e1[0] - e2[0] * e1[2]
    nz = e2[0] * e1[1] - e2[1] * e1[0]
    if nx * desired_n[0] + ny * desired_n[1] + nz * desired_n[2] >= 0.0:
        tri(key, a, b, c)
    else:
        tri(key, a, c, b)


def quad_oriented(key, p0, p1, p2, p3, desired_n):
    tri_oriented(key, p0, p1, p2, desired_n)
    tri_oriented(key, p0, p2, p3, desired_n)


def clip_safe(poly):
    """Ensure polygon stays strictly outside streets.buffer(0.35)."""
    if poly.is_empty:
        return []
    safe = poly.difference(road_guard_safe)
    parts = []
    for p in sh.get_parts(safe):
        if p.geom_type == 'Polygon' and p.area > 1e-4:
            parts.append(p)
    return parts


def top(key, poly, z_fn):
    for t in sh.get_parts(sh.constrained_delaunay_triangles(poly)):
        if t.area <= 1e-5:
            continue
        a, b, c = list(sh.orient_polygons(t, exterior_cw=True).exterior.coords)[:3]
        tri(key, *[(u, v, z_fn(u, v)) for u, v in (a, b, c)])


def bottom(key, poly, z_fn):
    for t in sh.get_parts(sh.constrained_delaunay_triangles(poly)):
        if t.area <= 1e-5:
            continue
        a, b, c = list(sh.orient_polygons(t, exterior_cw=False).exterior.coords)[:3]
        tri(key, *[(u, v, z_fn(u, v)) for u, v in (a, b, c)])


def sides(key, poly, low_fn, high_fn):
    poly = sh.orient_polygons(poly)
    for ring in [poly.exterior, *poly.interiors]:
        coords = list(ring.coords)
        for a, b in zip(coords, coords[1:]):
            p, q = (*a, low_fn(*a)), (*b, low_fn(*b))
            r, s = (*a, high_fn(*a)), (*b, high_fn(*b))
            tri(key, p, r, q)
            tri(key, q, r, s)


def solid_poly(key, poly, z0, z1, with_bottom=True):
    """Clip polygon safely clear of road and extrude with top, sides, and optional bottom."""
    z0_fn = z0 if callable(z0) else (lambda u, v, val=z0: val)
    z1_fn = z1 if callable(z1) else (lambda u, v, val=z1: val)
    for part in clip_safe(poly):
        top(key, part, z1_fn)
        if with_bottom:
            bottom(key, part, z0_fn)
        sides(key, part, z0_fn, z1_fn)


def orient_rect(cx, cy, ux, uy, length, width):
    nx, ny = -uy, ux
    hl, hw = length * 0.5, width * 0.5
    return sh.Polygon([
        (cx - ux * hl - nx * hw, cy - uy * hl - ny * hw),
        (cx + ux * hl - nx * hw, cy + uy * hl - ny * hw),
        (cx + ux * hl + nx * hw, cy + uy * hl + ny * hw),
        (cx - ux * hl + nx * hw, cy - uy * hl + ny * hw),
    ])


def safe_rect(key, cx, cy, ux, uy, length, width, z0, z1, with_bottom=True):
    solid_poly(key, orient_rect(cx, cy, ux, uy, length, width), z0, z1, with_bottom=with_bottom)


def safe_prism(key, cx, cy, z0, z1, r, sides_n=6, with_bottom=True):
    pts = [
        (cx + r * math.cos(2.0 * math.pi * i / sides_n),
         cy + r * math.sin(2.0 * math.pi * i / sides_n))
        for i in range(sides_n)
    ]
    solid_poly(key, sh.Polygon(pts), z0, z1, with_bottom=with_bottom)


def add_beam_3d(key, p0, p1, half_w=0.045):
    """Add a 3D diagonal or horizontal steel strut between p0 and p1 if both ends are clear of road."""
    if road_guard_safe.contains(sh.Point(p0[0], p0[1]).buffer(half_w + 0.02)):
        return
    if road_guard_safe.contains(sh.Point(p1[0], p1[1]).buffer(half_w + 0.02)):
        return
    dx, dy, dz = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
    L = math.sqrt(dx * dx + dy * dy + dz * dz)
    if L < 0.05:
        return
    ax, ay, az = dx / L, dy / L, dz / L
    # Pick perpendicular basis (u, v)
    if abs(az) < 0.9:
        up = (0.0, 0.0, 1.0)
    else:
        up = (1.0, 0.0, 0.0)
    ux = ay * up[2] - az * up[1]
    uy = az * up[0] - ax * up[2]
    uz = ax * up[1] - ay * up[0]
    ul = math.sqrt(ux * ux + uy * uy + uz * uz) or 1.0
    ux, uy, uz = ux / ul, uy / ul, uz / ul
    vx = ay * uz - az * uy
    vy = az * ux - ax * uz
    vz = ax * uy - ay * ux

    def ring(pt):
        return [
            (pt[0] + (ux * su + vx * sv) * half_w,
             pt[1] + (uy * su + vy * sv) * half_w,
             pt[2] + (uz * su + vz * sv) * half_w)
            for su, sv in ((-1, -1), (1, -1), (1, 1), (-1, 1))
        ]

    r0, r1 = ring(p0), ring(p1)
    face_ns = [(-vx, -vy, -vz), (ux, uy, uz), (vx, vy, vz), (-ux, -uy, -uz)]
    for i in range(4):
        j = (i + 1) % 4
        quad_oriented(key, r0[i], r0[j], r1[j], r1[i], face_ns[i])
    quad_oriented(key, r0[0], r0[3], r0[2], r0[1], (-ax, -ay, -az))
    quad_oriented(key, r1[0], r1[1], r1[2], r1[3], (ax, ay, az))


def add_vertical_disc(key, cx, cy, zc, fx, fy, radius, thickness, segs=12):
    """Build a vertical circular blade sign (e.g. Starbucks hanging disc) with face normal (fx, fy, 0)."""
    fl = math.hypot(fx, fy) or 1.0
    fx, fy = fx / fl, fy / fl
    tx, ty = -fy, fx  # horizontal in-plane axis
    ht = thickness * 0.5
    # Safety check: all corners clear of road_guard
    foot = orient_rect(cx, cy, tx, ty, radius * 2.0 + 0.04, thickness + 0.04)
    if foot.intersects(road_guard_safe):
        return
    c_pos = (cx + fx * ht, cy + fy * ht, zc)
    c_neg = (cx - fx * ht, cy - fy * ht, zc)
    rim_pos, rim_neg = [], []
    for i in range(segs):
        ang = 2.0 * math.pi * i / segs
        ca, sa = math.cos(ang), math.sin(ang)
        rx = tx * (radius * ca)
        ry = ty * (radius * ca)
        rz = radius * sa
        rim_pos.append((c_pos[0] + rx, c_pos[1] + ry, c_pos[2] + rz))
        rim_neg.append((c_neg[0] + rx, c_neg[1] + ry, c_neg[2] + rz))
    for i in range(segs):
        j = (i + 1) % segs
        tri_oriented(key, c_pos, rim_pos[i], rim_pos[j], (fx, fy, 0.0))
        tri_oriented(key, c_neg, rim_neg[j], rim_neg[i], (-fx, -fy, 0.0))
        ang_mid = 2.0 * math.pi * (i + 0.5) / segs
        rn = (tx * math.cos(ang_mid), ty * math.cos(ang_mid), math.sin(ang_mid))
        quad_oriented(key, rim_neg[i], rim_neg[j], rim_pos[j], rim_pos[i], rn)


def add_pitched_canopy_panel(key, cx, cy, ux, uy, length, width, z_eave, z_ridge, thick=0.08):
    """Build a hipped/pitched architectural parasol roof panel with outward-facing top, bottom soffit, and eaves."""
    nx, ny = -uy, ux
    hl, hw = length * 0.5, width * 0.5
    foot = orient_rect(cx, cy, ux, uy, length, width)
    if foot.intersects(road_guard_safe):
        return
    corners = [
        (cx - ux * hl - nx * hw, cy - uy * hl - ny * hw),
        (cx + ux * hl - nx * hw, cy + uy * hl - ny * hw),
        (cx + ux * hl + nx * hw, cy + uy * hl + ny * hw),
        (cx - ux * hl + nx * hw, cy - uy * hl + ny * hw),
    ]
    apex_top = (cx, cy, z_ridge)
    apex_bot = (cx, cy, z_ridge - thick)
    top_pts = [(x, y, z_eave) for x, y in corners]
    bot_pts = [(x, y, z_eave - thick) for x, y in corners]
    for i in range(4):
        j = (i + 1) % 4
        # Top pitched slope facing generally upward
        tri_oriented(key, top_pts[i], top_pts[j], apex_top, (0.0, 0.0, 1.0))
        # Underside soffit facing generally downward
        tri_oriented(key, bot_pts[j], bot_pts[i], apex_bot, (0.0, 0.0, -1.0))
        # Eave edge fascia
        mx = (corners[i][0] + corners[j][0]) * 0.5 - cx
        my = (corners[i][1] + corners[j][1]) * 0.5 - cy
        quad_oriented(key, bot_pts[i], bot_pts[j], top_pts[j], top_pts[i], (mx, my, 0.0))


def edge_frame(p0, p1, bldg_poly):
    """Return unit tangent (ux, uy), outward normal (nx, ny), length L for a building edge."""
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    L = math.hypot(dx, dy)
    ux, uy = dx / L, dy / L
    nx, ny = uy, -ux
    mx, my = (p0[0] + p1[0]) * 0.5, (p0[1] + p1[1]) * 0.5
    if bldg_poly.contains(sh.Point(mx + nx * 0.15, my + ny * 0.15)):
        nx, ny = -nx, -ny
    return ux, uy, nx, ny, L


# ---------------------------------------------------------------------------
# 3. Recessed warm restaurant interior backdrops + divider walls + pendant globes
#    Set ~1.4 m behind Mainland & Hamilton storefront bays (clamped cleanly
#    in front of any Brick wall) so storefronts show real 3D depth behind mullions.
# ---------------------------------------------------------------------------
recessed_bay_count = 0
for line in dock_lines:
    total_len = line.length
    s_pos = 3.0
    bay_idx = 0
    while s_pos < total_len - 3.0:
        p0 = line.interpolate(s_pos)
        p1 = line.interpolate(min(total_len, s_pos + 3.6))
        dx, dy = p1.x - p0.x, p1.y - p0.y
        seg_l = math.hypot(dx, dy)
        if seg_l > 1.5:
            ux, uy = dx / seg_l, dy / seg_l
            mx, my = (p0.x + p1.x) * 0.5, (p0.y + p1.y) * 0.5
            np_st = nearest_points(sh.Point(mx, my), centre_union)[1]
            ax, ay = mx - np_st.x, my - np_st.y
            ad = math.hypot(ax, ay) or 1.0
            ax, ay = ax / ad, ay / ad  # unit vector pointing AWAY from street toward building

            # Raycast from dock line toward building to clamp interior depth cleanly in front of Brick wall
            ray = sh.LineString([(mx, my), (mx + ax * 6.0, my + ay * 6.0)])
            inter = ray.intersection(bldg_union)
            d_hit = sh.Point(mx, my).distance(inter) if not inter.is_empty else 4.0

            d_front = 1.20  # immediately behind geometry.py's mullions (+0.93) & glazing (+1.15)
            d_back = min(1.15 + 1.40, d_hit - 0.14)  # ~1.40 m behind storefront bay
            if d_back < d_front + 0.55:
                d_back = d_front + 0.55
            depth = d_back - d_front
            d_mid = (d_front + d_back) * 0.5

            bx, by = mx + ax * d_back, my + ay * d_back
            cx_m, cy_m = mx + ax * d_mid, my + ay * d_mid
            gz = ground(mx + ax * 1.15, my + ay * 1.15)
            z0 = gz + 1.00
            z1 = gz + 3.25

            # Recessed warm interior back wall
            safe_rect('StorefrontInterior', bx, by, ux, uy, 3.26, 0.16, z0, z1, with_bottom=False)
            # Warm illuminated interior ceiling soffit (visible looking up from car)
            safe_rect('StorefrontInterior', cx_m, cy_m, ux, uy, 3.26, depth, z1 - 0.08, z1, with_bottom=True)
            # Left & right recessed interior divider walls (gives strong 3D parallax between bays)
            for su in (-1.58, 1.58):
                safe_rect('Mullion', cx_m + ux * su, cy_m + uy * su, ux, uy, 0.12, depth, z0, z1, with_bottom=False)
            # Interior bar / dining counter silhouette along back half
            if bay_idx % 2 == 0:
                sh_x, sh_y = mx + ax * (d_back - 0.34), my + ay * (d_back - 0.34)
                safe_rect('Dock', sh_x, sh_y, ux, uy, 2.70, 0.42, z0, z0 + 0.72, with_bottom=False)
            # Two warm hanging pendant globes mid-depth inside the alcove
            d_pend = d_front + depth * 0.46
            px_c, py_c = mx + ax * d_pend, my + ay * d_pend
            for pu in (-0.82, 0.82):
                px = px_c + ux * pu
                py = py_c + uy * pu
                safe_prism('Mullion', px, py, z1 - 0.56, z1 - 0.06, 0.024, sides_n=4, with_bottom=False)
                safe_prism('PendantGlow', px, py, z1 - 0.84, z1 - 0.54, 0.145, sides_n=6, with_bottom=True)

            recessed_bay_count += 1
            bay_idx += 1
        s_pos += 4.6

# Also add framed warm interior alcoves & pendant globes along SE Mainland & SE Hamilton (opposite docks)
for a_id, b_id in [('ME', 'MD'), ('MN', 'ME'), ('HD', 'HE'), ('HE', 'HN')]:
    p_a = network['nodes'][a_id]['xy']
    p_b = network['nodes'][b_id]['xy']
    w = widths[f'{a_id}-{b_id}']
    dx, dy = p_b[0] - p_a[0], p_b[1] - p_a[1]
    L = math.hypot(dx, dy)
    ux, uy = dx / L, dy / L
    if a_id.startswith('M'):
        sx, sy = uy, -ux  # SE side of Mainland
        off_curb = float(w['left_m']) + 0.55
    else:
        sx, sy = -uy, ux  # SE side of Hamilton
        off_curb = float(w['right_m']) + 0.55
    s_pos = 14.0
    while s_pos < L - 14.0:
        px0 = p_a[0] + ux * s_pos
        py0 = p_a[1] + uy * s_pos
        # Find exact SE building face along ray from centerline
        ray = sh.LineString([(px0 + sx * off_curb, py0 + sy * off_curb),
                             (px0 + sx * (off_curb + 8.0), py0 + sy * (off_curb + 8.0))])
        inter = ray.intersection(bldg_union)
        if not inter.is_empty:
            d_wall = off_curb + sh.Point(px0 + sx * off_curb, py0 + sy * off_curb).distance(inter)
            # Only place if building wall is well clear of road
            wall_x, wall_y = px0 + sx * (d_wall - 0.16), py0 + sy * (d_wall - 0.16)
            if not road_guard_safe.contains(sh.Point(wall_x, wall_y).buffer(0.65)):
                gz = ground(wall_x, wall_y)
                z0, z1 = gz + 0.45, gz + 3.15
                # Recessed warm back panel just proud of SE building wall
                safe_rect('StorefrontInterior', wall_x, wall_y, ux, uy, 4.10, 0.14, z0, z1, with_bottom=False)
                # Projecting dark steel reveal framing (0.55 m deep box around window)
                fx, fy = px0 + sx * (d_wall - 0.44), py0 + sy * (d_wall - 0.44)
                for su in (-2.04, 2.04):
                    safe_rect('Mullion', fx + ux * su, fy + uy * su, ux, uy, 0.12, 0.58, z0, z1, with_bottom=False)
                safe_rect('Mullion', fx, fy, ux, uy, 4.20, 0.62, z1 - 0.10, z1 + 0.08, with_bottom=True)
                # Pendant globes glowing inside the reveal
                gx_p, gy_p = px0 + sx * (d_wall - 0.40), py0 + sy * (d_wall - 0.40)
                for pu in (-1.05, 1.05):
                    safe_prism('PendantGlow', gx_p + ux * pu, gy_p + uy * pu, z1 - 0.72, z1 - 0.44, 0.13, sides_n=6, with_bottom=True)
        s_pos += 11.5


# ---------------------------------------------------------------------------
# 4. HERO 1: 1195 Mainland — Starbucks Corner (Bldg 24796936)
#    Broad corner glazing frame, wrap-around canopy soffit + diagonal steel
#    tie-rods, and projecting circular blade sign (SignAccent).
# ---------------------------------------------------------------------------
_, poly_sb = bldg_map['24796936']
# Corner vertex at Mainland & Davie: (-0.08, -14.21)
sb_corner = (-0.08, -14.21)
sb_mainland_end = (15.98, -30.46)   # NE along Mainland (L=22.8 m, d_road=5.31 m)
sb_davie_end = (-25.75, -39.55)     # NW along Davie    (L=36.1 m, d_road=2.91 m)

ux_m, uy_m, nx_m, ny_m, _ = edge_frame(sb_corner, sb_mainland_end, poly_sb)
ux_d, uy_d, nx_d, ny_d, _ = edge_frame(sb_corner, sb_davie_end, poly_sb)
gz_sb = ground(*sb_corner)

# Broad corner glazing frame & warm cafe interior wrapping 12.5 m on Mainland + 10.5 m on Davie
for (ux_e, uy_e, nx_e, ny_e, span_l, can_proj) in [
    (ux_m, uy_m, nx_m, ny_m, 12.6, 2.15),
    (ux_d, uy_d, nx_d, ny_d, 10.6, 1.85),
]:
    cx_e = sb_corner[0] + ux_e * (span_l * 0.5)
    cy_e = sb_corner[1] + uy_e * (span_l * 0.5)
    gz_e = ground(cx_e, cy_e)
    # Warm café interior plane proud of brick corner
    safe_rect('StorefrontInterior', cx_e + nx_e * 0.14, cy_e + ny_e * 0.14, ux_e, uy_e, span_l, 0.14, gz_e + 0.30, gz_e + 3.60, with_bottom=False)
    # Architectural dark-steel corner glazing grid (tall vertical mullions + top/mid transoms)
    n_cols = max(3, int(span_l / 2.2))
    for ic in range(n_cols + 1):
        u_c = span_l * (ic / n_cols)
        px = sb_corner[0] + ux_e * u_c + nx_e * 0.34
        py = sb_corner[1] + uy_e * u_c + ny_e * 0.34
        safe_rect('Mullion', px, py, ux_e, uy_e, 0.14, 0.28, gz_e + 0.20, gz_e + 3.72, with_bottom=False)
    for tz in (gz_e + 0.30, gz_e + 2.65, gz_e + 3.60):
        safe_rect('Mullion', cx_e + nx_e * 0.34, cy_e + ny_e * 0.34, ux_e, uy_e, span_l + 0.24, 0.24, tz, tz + 0.14, with_bottom=True)
    # Warm hanging café pendant globes inside glazing bays
    for ip in range(n_cols):
        u_p = span_l * ((ip + 0.5) / n_cols)
        px = sb_corner[0] + ux_e * u_p + nx_e * 0.26
        py = sb_corner[1] + uy_e * u_p + ny_e * 0.26
        safe_prism('PendantGlow', px, py, gz_e + 2.80, gz_e + 3.08, 0.15, sides_n=6, with_bottom=True)

    # Cantilevered metal canopy with visible underside soffit + dark fascia rim
    can_cx = cx_e + nx_e * (can_proj * 0.5)
    can_cy = cy_e + ny_e * (can_proj * 0.5)
    safe_rect('Awning', can_cx, can_cy, ux_e, uy_e, span_l + 0.6, can_proj, gz_e + 3.70, gz_e + 4.02, with_bottom=True)
    safe_rect('Mullion', cx_e + nx_e * (can_proj + 0.04), cy_e + ny_e * (can_proj + 0.04), ux_e, uy_e, span_l + 0.65, 0.12, gz_e + 3.66, gz_e + 4.08, with_bottom=True)
    # Warm under-canopy recessed soffit downlight strip
    safe_rect('PendantGlow', cx_e + nx_e * (can_proj * 0.55), cy_e + ny_e * (can_proj * 0.55), ux_e, uy_e, span_l - 0.8, 0.28, gz_e + 3.64, gz_e + 3.70, with_bottom=True)
    # Overhead steelwork: diagonal tie-rods anchoring canopy leading edge back to 2nd-floor brick wall
    for u_r in (1.6, span_l * 0.5, span_l - 1.4):
        p_can = (sb_corner[0] + ux_e * u_r + nx_e * (can_proj - 0.15),
                 sb_corner[1] + uy_e * u_r + ny_e * (can_proj - 0.15), gz_e + 4.00)
        p_wall = (sb_corner[0] + ux_e * u_r + nx_e * 0.08,
                  sb_corner[1] + uy_e * u_r + ny_e * 0.08, gz_e + 5.35)
        add_beam_3d('Mullion', p_can, p_wall, half_w=0.045)

# Corner wrap-around mitered canopy cap linking Mainland & Davie canopies seamlessly
cap_x = sb_corner[0] + nx_m * 1.05 + nx_d * 0.92
cap_y = sb_corner[1] + ny_m * 1.05 + ny_d * 0.92
safe_rect('Awning', cap_x, cap_y, ux_m, uy_m, 2.30, 2.30, gz_sb + 3.70, gz_sb + 4.02, with_bottom=True)
# Corner patio timber planter edge & low steel patio rail (visible on right at spawn!)
for u_pl in (2.2, 6.2, 10.2):
    pl_x = sb_corner[0] + ux_m * u_pl + nx_m * 2.35
    pl_y = sb_corner[1] + uy_m * u_pl + ny_m * 2.35
    gz_pl = ground(pl_x, pl_y)
    safe_rect('Dock', pl_x, pl_y, ux_m, uy_m, 2.40, 0.52, gz_pl + 0.15, gz_pl + 0.88, with_bottom=False)
    safe_rect('TreeCanopy', pl_x, pl_y, ux_m, uy_m, 2.10, 0.36, gz_pl + 0.86, gz_pl + 1.18, with_bottom=False)

# Projecting circular hanging blade sign (SignAccent) perpendicular to Mainland so it reads boldly from spawn!
blade_u = 2.4
blade_bx = sb_corner[0] + ux_m * blade_u + nx_m * 0.10
blade_by = sb_corner[1] + uy_m * blade_u + ny_m * 0.10
blade_cx = sb_corner[0] + ux_m * blade_u + nx_m * 1.55
blade_cy = sb_corner[1] + uy_m * blade_u + ny_m * 1.55
gz_bl = ground(blade_cx, blade_cy)
# Steel bracket arm + top diagonal brace
add_beam_3d('Mullion', (blade_bx, blade_by, gz_bl + 5.15), (blade_cx + nx_m * 0.55, blade_cy + ny_m * 0.55, gz_bl + 5.15), half_w=0.055)
add_beam_3d('Mullion', (blade_bx, blade_by, gz_bl + 5.85), (blade_cx + nx_m * 0.25, blade_cy + ny_m * 0.25, gz_bl + 5.15), half_w=0.04)
# Hanging circular disc (face normal along Mainland direction ux_m, uy_m so oncoming traffic sees full circle!)
add_vertical_disc('Mullion', blade_cx, blade_cy, gz_bl + 4.48, ux_m, uy_m, radius=0.66, thickness=0.10, segs=12)
add_vertical_disc('SignAccent', blade_cx, blade_cy, gz_bl + 4.48, ux_m, uy_m, radius=0.56, thickness=0.14, segs=12)


# ---------------------------------------------------------------------------
# 5. HERO 2: 1111 Mainland — Yaletown Brewing Company (Bldg 24796935)
#    Projecting metal blade sign & red vertical banners (BannerRed) at different
#    depths at the Mainland / Helmcken Plaza corner, plus plaza patio canopy.
# ---------------------------------------------------------------------------
_, poly_ybc = bldg_map['24796935']
ybc_corner = (101.75, -117.18)
ybc_mainland_end = (80.30, -95.50)   # SW along Mainland (L=30.5 m, d_road=5.34 m)
ybc_plaza_end = (77.40, -141.33)     # NW along Helmcken Plaza (L=34.3 m, pedestrian plaza!)

ux_ym, uy_ym, nx_ym, ny_ym, _ = edge_frame(ybc_corner, ybc_mainland_end, poly_ybc)
ux_yp, uy_yp, nx_yp, ny_yp, _ = edge_frame(ybc_corner, ybc_plaza_end, poly_ybc)
gz_ybc = ground(*ybc_corner)

# 1) Bold corner projecting metal vertical blade sign at 45° into Mainland/Helmcken intersection (depth 1.65 m)
diag_x = nx_ym + nx_yp
diag_y = ny_ym + ny_yp
dl_d = math.hypot(diag_x, diag_y) or 1.0
diag_x, diag_y = diag_x / dl_d, diag_y / dl_d  # points almost due East toward ME corner

sign_cx = ybc_corner[0] + diag_x * 1.45
sign_cy = ybc_corner[1] + diag_y * 1.45
# Dark steel upper & lower bracket arms
for bz in (gz_ybc + 4.55, gz_ybc + 6.95):
    add_beam_3d('Mullion', (ybc_corner[0] + diag_x * 0.05, ybc_corner[1] + diag_y * 0.05, bz),
                (sign_cx + diag_x * 0.45, sign_cy + diag_y * 0.45, bz), half_w=0.065)
# Tall vertical metal frame + warm glowing blade core
safe_rect('Mullion', sign_cx, sign_cy, diag_x, diag_y, 1.05, 0.24, gz_ybc + 4.35, gz_ybc + 7.25, with_bottom=True)
safe_rect('SignWarm', sign_cx, sign_cy, diag_x, diag_y, 0.84, 0.28, gz_ybc + 4.55, gz_ybc + 7.05, with_bottom=True)

# 2) Crisp red vertical banners (BannerRed) at a shallower depth (0.78 m from wall) on Mainland & Plaza faces
for (ux_e, uy_e, nx_e, ny_e, offsets) in [
    (ux_ym, uy_ym, nx_ym, ny_ym, (3.8, 10.2, 16.6)),
    (ux_yp, uy_yp, nx_yp, ny_yp, (3.8, 10.2)),
]:
    for u_b in offsets:
        bx = ybc_corner[0] + ux_e * u_b + nx_e * 0.78
        by = ybc_corner[1] + uy_e * u_b + ny_e * 0.78
        wx = ybc_corner[0] + ux_e * u_b + nx_e * 0.05
        wy = ybc_corner[1] + uy_e * u_b + ny_e * 0.05
        gz_b = ground(bx, by)
        # Top & bottom steel banner bracket arms projecting perpendicular to wall
        for bz in (gz_b + 4.25, gz_b + 6.85):
            add_beam_3d('Mullion', (wx, wy, bz), (bx + nx_e * 0.48, by + ny_e * 0.48, bz), half_w=0.04)
        # Vertical red banner slab (oriented perpendicular to building face so drivers see full red silhouette)
        safe_rect('BannerRed', bx, by, nx_e, ny_e, 0.92, 0.08, gz_b + 4.30, gz_b + 6.80, with_bottom=True)

# 3) Extended glass-and-steel brewery patio canopy + timber planters along Helmcken Plaza edge
plaza_span = 16.0
plaza_proj = 2.65
pc_x = ybc_corner[0] + ux_yp * (plaza_span * 0.5 + 0.8) + nx_yp * (plaza_proj * 0.5)
pc_y = ybc_corner[1] + uy_yp * (plaza_span * 0.5 + 0.8) + ny_yp * (plaza_proj * 0.5)
gz_yp = ground(pc_x, pc_y)
safe_rect('Awning', pc_x, pc_y, ux_yp, uy_yp, plaza_span, plaza_proj, gz_yp + 3.45, gz_yp + 3.72, with_bottom=True)
safe_rect('PendantGlow', pc_x, pc_y, ux_yp, uy_yp, plaza_span - 1.2, 0.30, gz_yp + 3.39, gz_yp + 3.45, with_bottom=True)
# Glowing brewery plaza windows + support columns + timber planters
safe_rect('StorefrontInterior', ybc_corner[0] + ux_yp * (plaza_span * 0.5 + 0.8) + nx_yp * 0.14,
          ybc_corner[1] + uy_yp * (plaza_span * 0.5 + 0.8) + ny_yp * 0.14,
          ux_yp, uy_yp, plaza_span - 0.8, 0.14, gz_yp + 0.45, gz_yp + 3.30, with_bottom=False)
for u_col in (1.2, 6.2, 11.2, 16.2):
    cx_p = ybc_corner[0] + ux_yp * u_col + nx_yp * (plaza_proj - 0.18)
    cy_p = ybc_corner[1] + uy_yp * u_col + ny_yp * (plaza_proj - 0.18)
    gz_c = ground(cx_p, cy_p)
    safe_rect('Mullion', cx_p, cy_p, ux_yp, uy_yp, 0.16, 0.16, gz_c + 0.15, gz_c + 3.74, with_bottom=False)
for u_pl in (3.7, 8.7, 13.7):
    pl_x = ybc_corner[0] + ux_yp * u_pl + nx_yp * (plaza_proj - 0.25)
    pl_y = ybc_corner[1] + uy_yp * u_pl + ny_yp * (plaza_proj - 0.25)
    gz_pl = ground(pl_x, pl_y)
    safe_rect('Dock', pl_x, pl_y, ux_yp, uy_yp, 3.20, 0.58, gz_pl + 0.15, gz_pl + 0.90, with_bottom=False)
    safe_rect('TreeCanopy', pl_x, pl_y, ux_yp, uy_yp, 2.85, 0.38, gz_pl + 0.88, gz_pl + 1.25, with_bottom=False)


# ---------------------------------------------------------------------------
# 6. HERO 3: 1168 Hamilton — The Flying Pig (Bldg 24796937)
#    4 repeating double parasols (Awning) with gutters, warm under-canopy
#    glow panels (PendantGlow), and timber planters (Dock).
# ---------------------------------------------------------------------------
_, poly_fp = bldg_map['24796937']
fp_a = (-9.61, -55.78)
fp_b = (9.94, -75.42)  # Hamilton SE frontage (L=27.7 m, d_road=3.83 m)
ux_fp, uy_fp, nx_fp, ny_fp, L_fp = edge_frame(fp_a, fp_b, poly_fp)

# Recessed warm restaurant interior along brick wall behind the 4 parasols
fp_mid_x = fp_a[0] + ux_fp * (L_fp * 0.5)
fp_mid_y = fp_a[1] + uy_fp * (L_fp * 0.5)
gz_fp_mid = ground(fp_mid_x, fp_mid_y)
safe_rect('StorefrontInterior', fp_mid_x + nx_fp * 0.14, fp_mid_y + ny_fp * 0.14,
          ux_fp, uy_fp, 22.8, 0.14, gz_fp_mid + 0.45, gz_fp_mid + 3.25, with_bottom=False)
for i_m in range(9):
    u_m = 2.4 + i_m * 2.85
    mx_m = fp_a[0] + ux_fp * u_m + nx_fp * 0.28
    my_m = fp_a[1] + uy_fp * u_m + ny_fp * 0.28
    gz_m = ground(mx_m, my_m)
    safe_rect('Mullion', mx_m, my_m, ux_fp, uy_fp, 0.12, 0.22, gz_m + 0.35, gz_m + 3.30, with_bottom=False)

# 4 repeating double-parasol bays spaced 5.4 m apart, centered 1.80 m from building wall
# Outer parasol edge = 1.80 + 1.32 = 3.12 m < 3.83 m road buffer!
parasol_us = [4.6, 10.0, 15.4, 20.8]
for idx_p, u_p in enumerate(parasol_us):
    px = fp_a[0] + ux_fp * u_p + nx_fp * 1.80
    py = fp_a[1] + uy_fp * u_p + ny_fp * 1.80
    gz_p = ground(px, py)
    # Central dark-steel mast post + horizontal cross-arm bar supporting twin parasols
    safe_prism('Mullion', px, py, gz_p + 0.14, gz_p + 3.12, 0.085, sides_n=6, with_bottom=False)
    safe_rect('Mullion', px, py, ux_fp, uy_fp, 2.85, 0.12, gz_p + 2.94, gz_p + 3.08, with_bottom=True)
    # Twin pitched parasol canopies (each 2.45 m along street x 2.60 m deep)
    for du in (-1.28, 1.28):
        cx_t = px + ux_fp * du
        cy_t = py + uy_fp * du
        add_pitched_canopy_panel('Awning', cx_t, cy_t, ux_fp, uy_fp, 2.48, 2.62, gz_p + 3.02, gz_p + 3.44, thick=0.07)
        # Warm under-canopy LED glow panel tucked under each parasol
        safe_rect('PendantGlow', cx_t, cy_t, ux_fp, uy_fp, 1.55, 1.10, gz_p + 2.96, gz_p + 3.02, with_bottom=True)
    # Rain gutter channel between adjacent double-parasol bays
    if idx_p < len(parasol_us) - 1:
        gx_g = fp_a[0] + ux_fp * (u_p + 2.70) + nx_fp * 1.80
        gy_g = fp_a[1] + uy_fp * (u_p + 2.70) + ny_fp * 1.80
        gz_g = ground(gx_g, gy_g)
        safe_rect('Mullion', gx_g, gy_g, ux_fp, uy_fp, 0.34, 2.55, gz_g + 2.92, gz_g + 3.04, with_bottom=True)
    # Timber planters (Dock) lining the street-facing patio perimeter (3.00 m from wall < 3.83 m!)
    pl_x = fp_a[0] + ux_fp * u_p + nx_fp * 2.98
    pl_y = fp_a[1] + uy_fp * u_p + ny_fp * 2.98
    gz_pl = ground(pl_x, pl_y)
    safe_rect('Dock', pl_x, pl_y, ux_fp, uy_fp, 4.30, 0.56, gz_pl + 0.14, gz_pl + 0.88, with_bottom=False)
    safe_rect('TreeCanopy', pl_x, pl_y, ux_fp, uy_fp, 3.95, 0.38, gz_pl + 0.86, gz_pl + 1.24, with_bottom=False)


# ---------------------------------------------------------------------------
# 7. HERO 4: 1109 & 1095 Hamilton — Elisa & Blue Water Cafe
#    - 1109 Hamilton (Elisa, Bldg 24782319): 3 louvred dark-steel pergola bays (Mullion)
#    - 1095 Hamilton (Blue Water Cafe, Bldg 24788079): sheltered terrace + blue terrace fascia (SignBlue)
# ---------------------------------------------------------------------------
_, poly_elisa = bldg_map['24782319']
el_a = (61.67, -157.13)  # NE corner near Helmcken
el_b = (40.20, -135.46)  # SW along Hamilton (L=30.5 m, d_road=4.68 m)
ux_el, uy_el, nx_el, ny_el, L_el = edge_frame(el_a, el_b, poly_elisa)

# 3 distinct louvred dark-steel pergola bays along Elisa's Hamilton frontage
pergola_depth = 3.10  # projects 0.25..3.35 m from building wall (< 4.68 m road buffer!)
bay_w = 6.20
bay_gap = 1.40  # readable entrance gap between bays
for ib in range(3):
    u_center = 4.6 + ib * (bay_w + bay_gap)
    cx_b = el_a[0] + ux_el * u_center + nx_el * (0.25 + pergola_depth * 0.5)
    cy_b = el_a[1] + uy_el * u_center + ny_el * (0.25 + pergola_depth * 0.5)
    gz_b = ground(cx_b, cy_b)
    z_base = gz_b + 0.85   # stands cleanly on raised Hamilton dock
    z_top = gz_b + 4.18    # rises boldly above generic dock canopy for unmistakable architectural profile
    z_beam = gz_b + 3.88

    # 4 corner dark-steel pergola columns
    for du in (-bay_w * 0.5 + 0.12, bay_w * 0.5 - 0.12):
        for dn in (-pergola_depth * 0.5 + 0.12, pergola_depth * 0.5 - 0.12):
            col_x = cx_b + ux_el * du + nx_el * dn
            col_y = cy_b + uy_el * du + ny_el * dn
            safe_rect('Mullion', col_x, col_y, ux_el, uy_el, 0.20, 0.20, z_base, z_top, with_bottom=False)

    # Perimeter steel pergola header frame (front, back, left, right beams)
    for dn in (-pergola_depth * 0.5 + 0.12, pergola_depth * 0.5 - 0.12):
        safe_rect('Mullion', cx_b + nx_el * dn, cy_b + ny_el * dn, ux_el, uy_el, bay_w, 0.24, z_beam, z_top, with_bottom=True)
    for du in (-bay_w * 0.5 + 0.12, bay_w * 0.5 - 0.12):
        safe_rect('Mullion', cx_b + ux_el * du, cy_b + uy_el * du, ux_el, uy_el, 0.24, pergola_depth, z_beam, z_top, with_bottom=True)

    # 7 crisp transverse dark-steel roof louvre blades per bay
    n_louvres = 7
    for il in range(n_louvres):
        du_l = -bay_w * 0.42 + bay_w * 0.84 * (il / (n_louvres - 1))
        lx = cx_b + ux_el * du_l
        ly = cy_b + uy_el * du_l
        safe_rect('Mullion', lx, ly, ux_el, uy_el, 0.14, pergola_depth - 0.28, z_beam + 0.08, z_top - 0.04, with_bottom=True)

    # Low retractable-screen dark mullions along front street edge (leaving entrance open in center bay)
    if ib != 1:
        safe_rect('Mullion', cx_b + nx_el * (pergola_depth * 0.5 - 0.12),
                  cy_b + ny_el * (pergola_depth * 0.5 - 0.12),
                  ux_el, uy_el, bay_w - 0.35, 0.10, z_base + 0.85, z_base + 1.00, with_bottom=True)
    # Warm recessed overhead terrace heater / glow bar inside each pergola bay
    safe_rect('PendantGlow', cx_b, cy_b, ux_el, uy_el, bay_w - 1.4, 0.26, z_beam - 0.06, z_beam, with_bottom=True)

# 1095 Hamilton — Blue Water Cafe (Bldg 24788079): sheltered terrace + luminous blue terrace fascia (SignBlue)
_, poly_bw = bldg_map['24788079']
bw_corner = (75.62, -171.23)        # Hamilton & Helmcken corner
bw_ham_end = (90.91, -186.66)       # NE along Hamilton (L=21.7 m, d_road=3.75 m)
bw_helm_end = (49.69, -196.87)      # NW along Helmcken (L=36.5 m, d_road=3.17 m)

ux_bh, uy_bh, nx_bh, ny_bh, _ = edge_frame(bw_corner, bw_ham_end, poly_bw)
ux_bk, uy_bk, nx_bk, ny_bk, _ = edge_frame(bw_corner, bw_helm_end, poly_bw)

for (ux_e, uy_e, nx_e, ny_e, span_l, proj_d, is_ham) in [
    (ux_bh, uy_bh, nx_bh, ny_bh, 21.2, 2.70, True),
    (ux_bk, uy_bk, nx_bk, ny_bk, 12.0, 2.20, False),
]:
    cx_e = bw_corner[0] + ux_e * (span_l * 0.5)
    cy_e = bw_corner[1] + uy_e * (span_l * 0.5)
    gz_e = ground(cx_e, cy_e)
    z_can0, z_can1 = gz_e + 3.66, gz_e + 3.96
    # Sheltered terrace roof deck (Awning) + underside glow strip (PendantGlow)
    safe_rect('Awning', cx_e + nx_e * (proj_d * 0.5), cy_e + ny_e * (proj_d * 0.5),
              ux_e, uy_e, span_l + 0.4, proj_d, z_can0, z_can1, with_bottom=True)
    safe_rect('PendantGlow', cx_e + nx_e * (proj_d * 0.48), cy_e + ny_e * (proj_d * 0.48),
              ux_e, uy_e, span_l - 1.2, 0.30, z_can0 - 0.06, z_can0, with_bottom=True)
    # Signature luminous blue terrace fascia band wrapping outer edge of terrace (SignBlue)
    safe_rect('SignBlue', cx_e + nx_e * (proj_d + 0.08), cy_e + ny_e * (proj_d + 0.08),
              ux_e, uy_e, span_l + 0.55, 0.22, gz_e + 3.68, gz_e + 4.30, with_bottom=True)
    # Support posts & timber planters along terrace edge
    n_posts = 4 if is_ham else 3
    for ip in range(n_posts):
        u_p = 1.0 + (span_l - 2.0) * (ip / (n_posts - 1))
        px = bw_corner[0] + ux_e * u_p + nx_e * (proj_d - 0.14)
        py = bw_corner[1] + uy_e * u_p + ny_e * (proj_d - 0.14)
        gz_p = ground(px, py)
        safe_rect('Mullion', px, py, ux_e, uy_e, 0.16, 0.16, gz_p + 0.15, gz_p + 3.72, with_bottom=False)
    for ip in range(n_posts - 1):
        u_mid = 1.0 + (span_l - 2.0) * ((ip + 0.5) / (n_posts - 1))
        pl_x = bw_corner[0] + ux_e * u_mid + nx_e * (proj_d - 0.18)
        pl_y = bw_corner[1] + uy_e * u_mid + ny_e * (proj_d - 0.18)
        gz_pl = ground(pl_x, pl_y)
        safe_rect('Dock', pl_x, pl_y, ux_e, uy_e, 3.0, 0.48, gz_pl + 0.15, gz_pl + 0.88, with_bottom=False)


# ---------------------------------------------------------------------------
# 8. HERO 5: Roundhouse / Canada Line Transit Pavilion at Mainland/Davie T-junction
#    - Directly across Davie (Bldg 24781212): cantilevered glass-and-steel canopy
#      (Awning + Mullion + StorefrontInterior + PendantGlow + SignBlue) replacing
#      the plain 3.13 m brick kiosk feel right on the Mainland spawn sightline!
#    - East corner Canada Line station entrance (Bldg 24775712): matching
#      cantilevered transit canopy & illuminated glass concourse!
# ---------------------------------------------------------------------------
_, poly_kiosk = bldg_map['24781212']
k_ne_l = (-10.78, 10.30)  # Davie-facing NE end, NW corner
k_ne_r = (-7.94, 13.05)   # Davie-facing NE end, SE corner
k_sw_l = (-24.25, 24.23)  # SW end, NW corner
k_sw_r = (-21.42, 26.97)  # SW end, SE corner

# Axis along kiosk (SW->NE toward Mainland/Davie T-junction) and lateral across kiosk
ux_k = (k_ne_l[0] - k_sw_l[0])
uy_k = (k_ne_l[1] - k_sw_l[1])
L_k = math.hypot(ux_k, uy_k)
ux_k, uy_k = ux_k / L_k, uy_k / L_k  # points NE directly up Mainland!
wx_k = k_ne_r[0] - k_ne_l[0]
wy_k = k_ne_r[1] - k_ne_l[1]
W_k = math.hypot(wx_k, wy_k)
wx_k, wy_k = wx_k / W_k, wy_k / W_k  # points SE along Davie!

k_cx = poly_kiosk.centroid.x
k_cy = poly_kiosk.centroid.y
gz_k = ground(k_cx, k_cy)

# Illuminated glazed pavilion core wrapping cleanly outside the 3.13 m brick box
safe_rect('StorefrontInterior', k_cx, k_cy, ux_k, uy_k, L_k + 0.32, W_k + 0.32, gz_k + 0.25, gz_k + 3.24, with_bottom=False)
# Structural dark-steel curtain wall frames & horizontal transoms around the glass pavilion
for s_u in np.linspace(-L_k * 0.5 - 0.12, L_k * 0.5 + 0.12, 9):
    for s_w in (-W_k * 0.5 - 0.18, W_k * 0.5 + 0.18):
        px = k_cx + ux_k * float(s_u) + wx_k * s_w
        py = k_cy + uy_k * float(s_u) + wy_k * s_w
        safe_rect('Mullion', px, py, ux_k, uy_k, 0.16, 0.18, gz_k + 0.10, gz_k + 4.35, with_bottom=False)
for tz in (gz_k + 0.22, gz_k + 2.30, gz_k + 3.22):
    safe_rect('Mullion', k_cx, k_cy, ux_k, uy_k, L_k + 0.44, W_k + 0.44, tz, tz + 0.12, with_bottom=True)

# Dramatic cantilevered glass-and-steel winged transit canopy soaring out toward Davie & Mainland
# Extends +3.0 m NE toward Davie (well within 5.39 m road clearance!) and widens to 8.6 m laterally
can_k_cx = k_cx + ux_k * 1.60
can_k_cy = k_cy + uy_k * 1.60
can_k_L = L_k + 3.40
can_k_W = W_k + 4.60

# Sloped sleek cantilevered canopy deck: rises gently from 4.05 m at rear to 4.72 m at Davie-facing leading edge
def kiosk_roof_z0(u, v):
    t = ((u - k_cx) * ux_k + (v - k_cy) * uy_k + L_k * 0.5) / max(1.0, can_k_L)
    return gz_k + 3.98 + 0.58 * max(0.0, min(1.0, t))

def kiosk_roof_z1(u, v):
    return kiosk_roof_z0(u, v) + 0.26

kiosk_can_poly = orient_rect(can_k_cx, can_k_cy, ux_k, uy_k, can_k_L, can_k_W)
solid_poly('Awning', kiosk_can_poly, kiosk_roof_z0, kiosk_roof_z1, with_bottom=True)

# Steel perimeter edge trim & underside ribs + cantilevered V-struts supporting the wide wing overhangs
for s_u in (-6.5, -1.5, 3.5, 8.5):
    px_c = k_cx + ux_k * s_u
    py_c = k_cy + uy_k * s_u
    z_rib = kiosk_roof_z0(px_c, py_c)
    safe_rect('Mullion', px_c, py_c, ux_k, uy_k, 0.22, can_k_W + 0.10, z_rib - 0.16, z_rib + 0.04, with_bottom=True)
    # Angled V-struts from glass pavilion walls out to the cantilevered wing eaves
    for sgn in (-1.0, 1.0):
        p_in = (px_c + wx_k * (sgn * (W_k * 0.5 + 0.14)), py_c + wy_k * (sgn * (W_k * 0.5 + 0.14)), gz_k + 2.65)
        p_out = (px_c + wx_k * (sgn * (can_k_W * 0.5 - 0.25)), py_c + wy_k * (sgn * (can_k_W * 0.5 - 0.25)), z_rib - 0.04)
        add_beam_3d('Mullion', p_in, p_out, half_w=0.065)

# Warm under-canopy transit concourse light strips (PendantGlow)
for sgn in (-1.0, 1.0):
    lx = can_k_cx + wx_k * (sgn * 2.55)
    ly = can_k_cy + wy_k * (sgn * 2.55)
    safe_rect('PendantGlow', lx, ly, ux_k, uy_k, can_k_L - 2.0, 0.34,
              lambda u, v: kiosk_roof_z0(u, v) - 0.06, kiosk_roof_z0, with_bottom=True)

# Iconic Canada Line blue transit fascia bar along the NE Davie/Mainland-facing leading edge!
lead_x = can_k_cx + ux_k * (can_k_L * 0.5 + 0.06)
lead_y = can_k_cy + uy_k * (can_k_L * 0.5 + 0.06)
z_lead = kiosk_roof_z0(lead_x, lead_y)
safe_rect('SignBlue', lead_x, lead_y, wx_k, wy_k, can_k_W + 0.12, 0.18, z_lead - 0.04, z_lead + 0.42, with_bottom=True)

# Also upgrade Bldg 24775712 (real east-corner Yaletown-Roundhouse Canada Line headhouse at MD)
_, poly_cl = bldg_map['24775712']
cl_a = (14.45, -0.13)
cl_b = (25.92, -11.75)  # NW face facing Mainland/Davie intersection (L=16.3 m, d_road=3.37 m)
ux_cl, uy_cl, nx_cl, ny_cl, L_cl = edge_frame(cl_a, cl_b, poly_cl)
cl_mx = (cl_a[0] + cl_b[0]) * 0.5
cl_my = (cl_a[1] + cl_b[1]) * 0.5
gz_cl = ground(cl_mx, cl_my)

# Illuminated glazed station concourse frontage
safe_rect('StorefrontInterior', cl_mx + nx_cl * 0.16, cl_my + ny_cl * 0.16,
          ux_cl, uy_cl, L_cl - 0.4, 0.16, gz_cl + 0.30, gz_cl + 4.45, with_bottom=False)
for ic in range(7):
    u_c = 0.4 + (L_cl - 0.8) * (ic / 6.0)
    px = cl_a[0] + ux_cl * u_c + nx_cl * 0.34
    py = cl_a[1] + uy_cl * u_c + ny_cl * 0.34
    safe_rect('Mullion', px, py, ux_cl, uy_cl, 0.16, 0.24, gz_cl + 0.20, gz_cl + 4.95, with_bottom=False)
# Cantilevered Canada Line entrance canopy projecting 2.35 m NW (< 3.37 m road buffer!)
cl_proj = 2.35
safe_rect('Awning', cl_mx + nx_cl * (cl_proj * 0.5), cl_my + ny_cl * (cl_proj * 0.5),
          ux_cl, uy_cl, L_cl + 0.8, cl_proj, gz_cl + 4.88, gz_cl + 5.22, with_bottom=True)
safe_rect('PendantGlow', cl_mx + nx_cl * (cl_proj * 0.55), cl_my + ny_cl * (cl_proj * 0.55),
          ux_cl, uy_cl, L_cl - 0.8, 0.32, gz_cl + 4.82, gz_cl + 4.88, with_bottom=True)
safe_rect('SignBlue', cl_mx + nx_cl * (cl_proj + 0.08), cl_my + ny_cl * (cl_proj + 0.08),
          ux_cl, uy_cl, L_cl + 0.9, 0.18, gz_cl + 4.90, gz_cl + 5.36, with_bottom=True)
for u_st in (2.0, L_cl * 0.5, L_cl - 2.0):
    p_in = (cl_a[0] + ux_cl * u_st + nx_cl * 0.15, cl_a[1] + uy_cl * u_st + ny_cl * 0.15, gz_cl + 3.65)
    p_out = (cl_a[0] + ux_cl * u_st + nx_cl * (cl_proj - 0.20), cl_a[1] + uy_cl * u_st + ny_cl * (cl_proj - 0.20), gz_cl + 4.88)
    add_beam_3d('Mullion', p_in, p_out, half_w=0.06)


# ---------------------------------------------------------------------------
# 9. Improved restaurant_signs (`signs`) cleanly OUTSIDE awning overhangs
#    Every sign sits on the street-facing front plane (strictly outside
#    streets.buffer(0.35), zero overhang in front of it, elevated above
#    generic dock awnings & SignWarm boxes) with a crisp dark Mullion plaque.
# ---------------------------------------------------------------------------
hero_venues = [
    ('1195 MAINLAND ST', 'STARBUCKS', None),
    ('1141 MAINLAND ST', 'MISTER', None),
    ('1131 MAINLAND ST', "RAY'S", None),
    ('1127 MAINLAND ST', 'ROSALIA OSTERIA', None),
    ('1111 MAINLAND ST', 'YALETOWN BREWING CO', None),
    ('1118 MAINLAND ST', 'MINAMI', None),
    ('1095 MAINLAND ST', 'EARLS', None),
    ('1043 MAINLAND ST', 'THE GREEK', None),
    ('1039 MAINLAND ST', 'BANTER ROOM', None),
    ('1035 MAINLAND ST', 'WEST OAK', None),
    ('1025 MAINLAND ST', 'TACOFINO', None),
    ('1011 MAINLAND ST', 'THE KEG', None),
    ('1193 HAMILTON ST', 'HAPA IZAKAYA', None),
    ('1168 HAMILTON ST', 'THE FLYING PIG', 'Flying Pig'),
    ('1109 HAMILTON ST', 'ELISA', None),
    ('1095 HAMILTON ST', 'BLUE WATER CAFE', None),
    ('1011 HAMILTON ST', 'THE PARLOUR', None),
    ('1228 HAMILTON ST', "RODNEY'S OYSTER HOUSE", None),
]

signs = []


def find_clear_sign_offset(np_st, ax, ay, has_awning, custom_front_clear=None):
    """Raycast from street centerline along (ax, ay) away from street to find outer street-facing edge."""
    # Step in 0.05 m increments to find exact exit of road_guard_safe and building entry
    d_road_exit = 0.0
    d_bldg = None
    for k in range(1, 360):
        d = k * 0.05
        pt = sh.Point(np_st.x + ax * d, np_st.y + ay * d)
        if road_guard_safe.contains(pt):
            d_road_exit = d
        if d_bldg is None and bldg_union.contains(pt):
            d_bldg = d
    if custom_front_clear is not None and d_bldg is not None:
        # Place proud of hero canopy projection, never inside road_guard_safe
        d_target = max(d_road_exit + 0.25, d_bldg - custom_front_clear)
    elif has_awning:
        # Place right on the outer street-facing edge of the awning overhang (zero overhang in front!)
        d_target = d_road_exit + 0.28
    else:
        # Non-dock frontage: place ~1.2 m in front of building wall, safely clear of road
        d_target = max(d_road_exit + 0.65, (d_bldg - 1.20) if d_bldg else (d_road_exit + 1.50))
    return d_target


# Custom canopy projections from building wall for non-dock hero frontages so signs sit cleanly outside hero canopies
hero_front_proj = {
    'STARBUCKS': 2.25,        # outside 2.15 m Starbucks canopy
    'THE FLYING PIG': 3.18,   # outside 3.12 m double parasols
}

for addr, label, name_hint in hero_venues:
    match_row = None
    for row in storefronts:
        if row['door_label'].strip() != addr:
            continue
        if name_hint and name_hint.lower() not in row['spring_2026'].lower():
            continue
        match_row = row
        break
    assert match_row is not None, f'Storefront row not found for {addr}'

    rx, ry = float(match_row['east_m']), float(match_row['south_m'])
    pt = sh.Point(rx, ry)
    np_st = nearest_points(pt, centre_union)[1]
    dx_a, dy_a = rx - np_st.x, ry - np_st.y
    dl_a = math.hypot(dx_a, dy_a) or 1.0
    ax, ay = dx_a / dl_a, dy_a / dl_a     # away from street toward building
    ux_s, uy_s = -ax, -ay                 # toward street (UE TextRenderActor +X facing direction)

    # Check if an awning lies along this frontage ray
    ray = sh.LineString([(np_st.x, np_st.y), (rx, ry)])
    has_awn = ray.intersects(awning_union)
    d_sign = find_clear_sign_offset(np_st, ax, ay, has_awn, hero_front_proj.get(label))

    # Position plaque center so its street-facing front is strictly outside road_guard
    plaque_cx = np_st.x + ax * (d_sign + 0.08)
    plaque_cy = np_st.y + ay * (d_sign + 0.08)
    sign_w = max(2.4, min(6.4, len(label) * 0.29 + 0.8))

    # Ensure full plaque rectangle stays strictly clear of road_guard_safe
    tx_s, ty_s = -uy_s, ux_s
    for _ in range(10):
        if not orient_rect(plaque_cx, plaque_cy, tx_s, ty_s, sign_w, 0.18).intersects(road_guard_safe):
            break
        plaque_cx += ax * 0.15
        plaque_cy += ay * 0.15

    gz = ground(plaque_cx, plaque_cy)
    # Elevate cleanly above 3.68 m dock awnings & 4.12 m generic fascia strips (z = 4.22..4.86 m)
    z_low = gz + 4.22
    z_high = gz + 4.86
    z_text = gz + 4.54

    safe_rect('Mullion', plaque_cx, plaque_cy, tx_s, ty_s, sign_w, 0.16, z_low, z_high, with_bottom=True)
    # Text anchor sits 0.14 m toward street from plaque center (6 cm proud of front face -> zero z-fight)
    text_x = plaque_cx + ux_s * 0.14
    text_y = plaque_cy + uy_s * 0.14
    yaw_face = round(math.degrees(math.atan2(uy_s, ux_s)), 1)
    signs.append(dict(
        text=label,
        pos=[round(text_x * 100.0, 1), round(text_y * 100.0, 1), round(z_text * 100.0, 1)],
        yaw=yaw_face,
    ))

# Add Yaletown-Roundhouse Canada Line station sign mounted cleanly on the transit pavilion leading fascia
st_text_x = lead_x + ux_k * 0.16
st_text_y = lead_y + uy_k * 0.16
if not road_guard.contains(sh.Point(st_text_x, st_text_y)):
    signs.append(dict(
        text='YALETOWN-ROUNDHOUSE',
        pos=[round(st_text_x * 100.0, 1), round(st_text_y * 100.0, 1), round((z_lead + 0.19) * 100.0, 1)],
        yaw=round(math.degrees(math.atan2(uy_k, ux_k)), 1),
    ))


# ---------------------------------------------------------------------------
# 10. Strict Offline Validation: vertex/triangle hygiene + zero road encroachment
# ---------------------------------------------------------------------------
total_verts = 0
total_tris = 0
min_road_clearance_m = 999.0

for k, d in meshes.items():
    vs = d['v']
    ts = d['t']
    assert len(vs) > 0 and len(ts) > 0, f'Empty mesh for {k}'
    n_v = len(vs)
    for vi, p in enumerate(vs):
        assert len(p) == 3 and all(math.isfinite(c) for c in p), f'Non-finite vertex in {k}[{vi}]: {p}'
        pt_m = sh.Point(p[0] / 100.0, p[1] / 100.0)
        assert not road_guard.contains(pt_m), (
            f'Road encroachment in {k}[{vi}] at ({p[0]/100:.2f}, {p[1]/100:.2f}) m inside streets.buffer(0.35)!'
        )
        dc = pt_m.distance(streets)
        if dc < min_road_clearance_m:
            min_road_clearance_m = dc
    for ti, t in enumerate(ts):
        assert len(t) == 3 and len(set(t)) == 3, f'Degenerate indices in {k} tri {ti}: {t}'
        assert all(0 <= idx_v < n_v for idx_v in t), f'Out-of-range index in {k} tri {ti}: {t}'
        a, b, c = vs[t[0]], vs[t[1]], vs[t[2]]
        e1 = (b[0] - a[0], b[1] - a[1], b[2] - a[2])
        e2 = (c[0] - a[0], c[1] - a[1], c[2] - a[2])
        area2 = math.sqrt(
            (e1[1] * e2[2] - e1[2] * e2[1]) ** 2 +
            (e1[2] * e2[0] - e1[0] * e2[2]) ** 2 +
            (e1[0] * e2[1] - e1[1] * e2[0]) ** 2
        )
        assert area2 > 1e-4, f'Zero-area triangle in {k} tri {ti}: {t}'
    total_verts += n_v
    total_tris += len(ts)

for si, s in enumerate(signs):
    assert s['text'] and len(s['pos']) == 3 and all(math.isfinite(c) for c in s['pos']), f'Invalid sign {si}: {s}'
    assert math.isfinite(s['yaw']), f'Invalid sign yaw {si}: {s}'
    pt_s = sh.Point(s['pos'][0] / 100.0, s['pos'][1] / 100.0)
    assert not road_guard.contains(pt_s), f'Sign {s["text"]} encroaches on streets.buffer(0.35)!'

out_path = here / 'hero_facades.json'
payload = dict(meshes=dict(meshes), signs=signs)
out_path.write_text(json.dumps(payload, allow_nan=False, separators=(',', ':')), encoding='utf8')

print(f'Wrote {out_path} ({out_path.stat().st_size / 1024:.1f} KB)')
print(f'Recessed storefront bays: {recessed_bay_count}, Hero signs: {len(signs)}')
print(f'Total: {total_verts} verts, {total_tris} tris | min clearance to drivable streets: {min_road_clearance_m:.3f} m (>= 0.35 m required)')
for k, d in sorted(meshes.items()):
    print(f'  {k:20s}: {len(d["v"]):5d} verts, {len(d["t"]):5d} tris')
