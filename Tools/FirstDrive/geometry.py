"""Build local Yaletown triangle buffers + streetscape metadata. Run externally with uv, not in Unreal."""
from pathlib import Path
from collections import defaultdict
import csv, json, math
import numpy as np
import shapely as sh
from shapely.ops import nearest_points
from scipy.spatial import cKDTree
from scipy.ndimage import gaussian_filter
from scipy.interpolate import RegularGridInterpolator

here = Path(__file__).resolve().parent
src = here.parent / 'Yaletown'
def read(name): return json.loads((src / name).read_text(encoding='utf8'))

network = read('network.json')
profiles = read('profiles.json')['profiles']
streets_data = read('streets.json')
widths = {v['link']: v for v in csv.DictReader((src / 'widths.csv').open(encoding='utf8'))}
storefronts = list(csv.DictReader((src / 'Storefronts.csv').open(encoding='utf8')))

carriage = []
centres = []
two_way_lines = []
loop_links = {('ME', 'MD'), ('MD', 'HD'), ('HD', 'MD'), ('HD', 'HE'), ('HE', 'HN'), ('HN', 'MN'), ('MN', 'ME')}
loop_lines = []
restaurant_lines = []

for link in profiles:
    if link['mode'] == 'plaza':
        continue
    xy = [v[:2] for v in link['xyz']]
    line = sh.LineString(xy)
    w = widths[link['a'] + '-' + link['b']]
    # East/south coordinates reverse geometric left and right.
    carriage.extend([line.buffer(-float(w['left_m']), single_sided=True), line.buffer(float(w['right_m']), single_sided=True)])
    centres.append(line)
    if link['mode'] == 'both':
        two_way_lines.append(line)
    if (link['a'], link['b']) in loop_links:
        loop_lines.append(line)
    if link['a'] in ('ME', 'MD', 'MN', 'HE', 'HD', 'HN') and link['b'] in ('ME', 'MD', 'MN', 'HE', 'HD', 'HN'):
        restaurant_lines.append(line)

streets = sh.union_all(carriage + [sh.Point(n['xy']).buffer(7) for n in network['nodes'].values()])
streets = streets.buffer(4, quad_segs=4).buffer(-4, quad_segs=4).simplify(0.12)
loop_corridor = sh.union_all(loop_lines).buffer(26)
restaurant_corridor = sh.union_all(restaurant_lines).buffer(32)
centre_union = sh.union_all(centres)

# Sample a continuous height field once. Avoid independent slabs at junctions.
cloud = np.unique(np.array([pt for p in profiles for pt in p['xyz']]), axis=0)
x, y = [np.arange(math.floor(lo) - 70, math.ceil(hi) + 71, 2.0) for lo, hi in zip(cloud.min(0)[:2], cloud.max(0)[:2])]
xx, yy = np.meshgrid(x, y, indexing='ij')
dist, idx = cKDTree(cloud[:, :2]).query(np.c_[xx.ravel(), yy.ravel()], k=8)
wt = 1 / (0.4 + dist ** 2) ** 1.5
zz = gaussian_filter(((cloud[idx, 2] * wt).sum(1) / wt.sum(1)).reshape(xx.shape), 0.85)
height = RegularGridInterpolator((x, y), zz, bounds_error=False, fill_value=None)

meshes = defaultdict(lambda: dict(v=[], t=[]))
indices = defaultdict(dict)

def vertex(key, p):
    pos = tuple(round(float(c) * 100, 2) for c in p)
    table = indices[key]
    if pos not in table:
        table[pos] = len(table)
        meshes[key]['v'].append(pos)
    return table[pos]

def tri(key, a, b, c):
    ids = [vertex(key, v) for v in (a, b, c)]
    if len(set(ids)) == 3:
        meshes[key]['t'].append(ids)

def top(key, poly, z):
    for t in sh.get_parts(sh.constrained_delaunay_triangles(poly)):
        a, b, c = list(sh.orient_polygons(t, exterior_cw=True).exterior.coords)[:3]
        if t.area > 0.0001:
            tri(key, *[(u, v, z(u, v)) for u, v in (a, b, c)])

def sides(key, poly, low, high):
    poly = sh.orient_polygons(poly)
    for ring in [poly.exterior, *poly.interiors]:
        for a, b in zip(ring.coords, list(ring.coords)[1:]):
            p, q = (*a, low(*a)), (*b, low(*b))
            r, s = (*a, high(*a)), (*b, high(*b))
            tri(key, p, r, q)
            tri(key, q, r, s)

def box_prism(key, cx, cy, z0, z1, r, sides_n=6):
    pts = [(cx + r * math.cos(2 * math.pi * i / sides_n), cy + r * math.sin(2 * math.pi * i / sides_n)) for i in range(sides_n)]
    poly = sh.Polygon(pts)
    top(key, poly, lambda u, v: z1)
    sides(key, poly, lambda u, v: z0, lambda u, v: z1)

def orient_rect(cx, cy, ux, uy, length, width):
    nx, ny = -uy, ux
    hl, hw = length * 0.5, width * 0.5
    return sh.Polygon([
        (cx - ux * hl - nx * hw, cy - uy * hl - ny * hw),
        (cx + ux * hl - nx * hw, cy + uy * hl - ny * hw),
        (cx + ux * hl + nx * hw, cy + uy * hl + ny * hw),
        (cx - ux * hl + nx * hw, cy - uy * hl + ny * hw),
    ])

def ground(u, v):
    return float(height((u, v)))

# 1. Road ground surface (2 m continuous mesh)
mask = sh.union_all([streets.buffer(18)] + [sh.Polygon([network['nodes'][i]['xy'] for i in ring]) for ring in network['blocks']])
inside = sh.contains_xy(mask, xx[:-1, :-1] + 1, yy[:-1, :-1] + 1)
for i, j in zip(*np.where(inside)):
    def pt(r, s): return x[r], y[s], zz[r, s]
    a, b, c, d = pt(i, j), pt(i + 1, j), pt(i + 1, j + 1), pt(i, j + 1)
    tri('Road', a, d, c)
    tri('Road', a, c, b)

# 2. Sidewalks and Helmcken Plaza
walk = streets.buffer(4.2).difference(streets)
plaza = next(p for p in profiles if p['mode'] == 'plaza')
walk = walk.union(sh.LineString([p[:2] for p in plaza['xyz']]).buffer(6).difference(streets))
def sidewalk(u, v): return ground(u, v) + 0.155
for part in sh.get_parts(walk):
    if part.area < 0.1:
        continue
    part = part.simplify(0.08).segmentize(2.5)
    top('Pavement', part, sidewalk)
    sides('Pavement', part, lambda u, v: ground(u, v) - 0.22, sidewalk)

# 3. Buildings (heritage Brick along Mainland/Hamilton; Stone/Slate/Sand elsewhere)
count = 0
for rec in read('buildings.json')['buildings']:
    if not rec['height_m']:
        continue
    rings = rec['rings']
    shape = sh.Polygon(rings[0], rings[1:]).simplify(0.12).difference(streets.buffer(0.55))
    in_heritage = shape.intersects(restaurant_corridor) and rec['height_m'] < 32
    key = 'Brick' if in_heritage else ['Stone', 'Slate', 'Sand'][int(rec['id']) % 3]
    for part in sh.get_parts(shape):
        if part.area < 6:
            continue
        count += 1
        roof = rec['base_z_m'] + rec['height_m']
        basez = min(rec['base_z_m'], height(np.array(part.exterior.coords)).min()) - 3
        top(key, part, lambda u, v: roof)
        sides(key, part, lambda u, v: basez, lambda u, v: roof)
        # Heritage warehouse roof cornice parapet & vertical masonry pilasters on Mainland/Hamilton Brick buildings
        if key == 'Brick' and rec['height_m'] >= 6.0:
            corn = part.buffer(0.32).difference(part.buffer(-0.15))
            for cpart in sh.get_parts(corn):
                if cpart.area > 0.2:
                    cpart = cpart.simplify(0.08)
                    top('Cornice', cpart, lambda u, v, r=roof + 0.42: r)
                    sides('Cornice', cpart, lambda u, v, r=roof - 0.18: r, lambda u, v, r=roof + 0.42: r)
            # Vertical brick piers / pilasters along street-facing edges
            ring_b = list(sh.orient_polygons(part).exterior.coords)
            for ea, eb in zip(ring_b, ring_b[1:]):
                edx, edy = eb[0] - ea[0], eb[1] - ea[1]
                elen = math.hypot(edx, edy)
                if elen < 7.0:
                    continue
                eux, euy = edx / elen, edy / elen
                enx, eny = euy, -eux
                mx, my = (ea[0] + eb[0]) * 0.5, (ea[1] + eb[1]) * 0.5
                if part.contains(sh.Point(mx + enx * 0.1, my + eny * 0.1)):
                    enx, eny = -enx, -eny
                p_u = 2.0
                while p_u < elen - 1.5:
                    px_p = ea[0] + eux * p_u + enx * 0.12
                    py_p = ea[1] + euy * p_u + eny * 0.12
                    if not streets.buffer(0.35).contains(sh.Point(px_p, py_p)):
                        pil = orient_rect(px_p, py_p, eux, euy, 0.55, 0.28)
                        sides('Cornice', pil, lambda u, v, b=basez: b, lambda u, v, r=roof + 0.35: r)
                        top('Cornice', pil, lambda u, v, r=roof + 0.35: r)
                    p_u += 8.5
        # Deterministic lit upper-floor windows for downtown night skyline
        if rec['height_m'] >= 8.0:
            ring = list(sh.orient_polygons(part).exterior.coords)
            bid = int(rec['id'])
            for ei, (ea, eb) in enumerate(zip(ring, ring[1:])):
                edx, edy = eb[0] - ea[0], eb[1] - ea[1]
                elen = math.hypot(edx, edy)
                if elen < 5.5:
                    continue
                eux, euy = edx / elen, edy / elen
                # Outward normal for CCW exterior ring in east/south coords: (euy, -eux)
                enx, eny = euy, -eux
                # Verify outward by stepping 0.1 m and checking outside part
                mx, my = (ea[0] + eb[0]) * 0.5, (ea[1] + eb[1]) * 0.5
                if part.contains(sh.Point(mx + enx * 0.1, my + eny * 0.1)):
                    enx, eny = -enx, -eny
                fl_z = rec['base_z_m'] + 5.2
                fl_idx = 0
                while fl_z + 1.8 < roof - 1.2 and fl_idx < 14:
                    # Horizontal window strips spaced every 4.2 m along edge
                    u_pos = 1.6
                    win_idx = 0
                    while u_pos + 2.2 < elen - 1.2:
                        h = (bid * 31 + ei * 17 + fl_idx * 13 + win_idx * 7) % 100
                        if h < 34:
                            wkey = 'TowerWarm' if (key == 'Brick' or h < 20) else 'TowerCool'
                            p0 = (ea[0] + eux * u_pos + enx * 0.08, ea[1] + euy * u_pos + eny * 0.08)
                            p1 = (ea[0] + eux * (u_pos + 2.2) + enx * 0.08, ea[1] + euy * (u_pos + 2.2) + eny * 0.08)
                            tri(wkey, (*p0, fl_z), (*p0, fl_z + 1.55), (*p1, fl_z))
                            tri(wkey, (*p1, fl_z), (*p0, fl_z + 1.55), (*p1, fl_z + 1.55))
                        u_pos += 4.2
                        win_idx += 1
                    fl_z += 3.6
                    fl_idx += 1

# 4. Raised Yaletown loading docks, overhanging steel/glass awnings, and warm glowing storefront bays
dock_features = [f for f in streets_data['features'] if f['properties'].get('kind') == 'historic dock frontage']
storefront_lights = []

for f in dock_features:
    line = sh.LineString(f['geometry']['coordinates'])
    # Raised freight dock (~0.85 m above road), clipped safely clear of driving lanes
    dock_poly = line.buffer(1.35, cap_style='flat').difference(streets.buffer(0.35))
    for part in sh.get_parts(dock_poly):
        if part.area < 1.5:
            continue
        part = part.simplify(0.06).segmentize(2.5)
        top('Dock', part, lambda u, v: ground(u, v) + 0.85)
        sides('Dock', part, lambda u, v: ground(u, v) - 0.15, lambda u, v: ground(u, v) + 0.85)

    # Steel/glass overhead rain canopy (3.45 m to 3.68 m)
    awning_poly = line.buffer(1.75, cap_style='flat').difference(streets.buffer(0.15))
    for part in sh.get_parts(awning_poly):
        if part.area < 1.5:
            continue
        part = part.simplify(0.06).segmentize(3.0)
        top('Awning', part, lambda u, v: ground(u, v) + 3.68)
        sides('Awning', part, lambda u, v: ground(u, v) + 3.45, lambda u, v: ground(u, v) + 3.68)

    # Warm glowing restaurant storefront window bays along the back edge of the dock
    # Determine outward normal toward street so bays sit just inside the dock back wall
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
            # Push 1.2 m away from nearest street centerline (toward building face)
            np_street = nearest_points(sh.Point(mx, my), centre_union)[1]
            ax, ay = mx - np_street.x, my - np_street.y
            ad = math.hypot(ax, ay) or 1.0
            ax, ay = ax / ad, ay / ad
            wx, wy = mx + ax * 1.15, my + ay * 1.15
            # Note: opaque Storefront boxes skipped on dock bays so hero_facades.json's
            # 3D recessed StorefrontInterior + divider walls + PendantGlow show behind mullions.
            z0 = ground(wx, wy) + 1.0
            z1 = ground(wx, wy) + 3.25
            # Architectural dark-steel heritage window mullions (3 vertical bars + horizontal transom)
            mx_f, my_f = wx - ax * 0.22, wy - ay * 0.22
            for mu in (-1.55, -0.52, 0.52, 1.55):
                m_poly = orient_rect(mx_f + ux * mu, my_f + uy * mu, ux, uy, 0.11, 0.14)
                sides('Mullion', m_poly, lambda u, v, z=z0 - 0.05: z, lambda u, v, z=z1 + 0.05: z)
                top('Mullion', m_poly, lambda u, v, z=z1 + 0.05: z)
            for mz in (z0, z0 + 1.45, z1 - 0.08):
                h_poly = orient_rect(mx_f, my_f, ux, uy, 3.28, 0.14)
                sides('Mullion', h_poly, lambda u, v, z=mz: z, lambda u, v, z=mz + 0.10: z)
                top('Mullion', h_poly, lambda u, v, z=mz + 0.10: z)
            # Warm backlit restaurant fascia signboard mounted along awning front edge
            if bay_idx % 2 == 0:
                sx_f, sy_f = mx - ax * 1.45, my - ay * 1.45
                s_poly = orient_rect(sx_f, sy_f, ux, uy, 2.7, 0.18)
                sz0, sz1 = ground(sx_f, sy_f) + 3.68, ground(sx_f, sy_f) + 4.12
                skey = 'SignWarm' if (bay_idx % 4 == 0) else 'SignAccent'
                sides(skey, s_poly, lambda u, v, z=sz0: z, lambda u, v, z=sz1: z)
                top(skey, s_poly, lambda u, v, z=sz1: z)
            # Dock steel railing posts & top handrail along street-facing dock edge (with gaps every 5th bay for stairs)
            rx_d, ry_d = mx - ax * 1.15, my - ay * 1.15
            if not streets.buffer(0.25).contains(sh.Point(rx_d, ry_d)) and (bay_idx % 5 != 2):
                gz_d = ground(rx_d, ry_d)
                for ru in (-1.9, 0.0, 1.9):
                    rpost = orient_rect(rx_d + ux * ru, ry_d + uy * ru, ux, uy, 0.09, 0.09)
                    sides('Mullion', rpost, lambda u, v, z=gz_d + 0.85: z, lambda u, v, z=gz_d + 1.82: z)
                    top('Mullion', rpost, lambda u, v, z=gz_d + 1.82: z)
                rail = orient_rect(rx_d, ry_d, ux, uy, 4.1, 0.08)
                sides('Mullion', rail, lambda u, v, z=gz_d + 1.76: z, lambda u, v, z=gz_d + 1.84: z)
                top('Mullion', rail, lambda u, v, z=gz_d + 1.84: z)
                # Warm outdoor restaurant patio heaters & bistro tables under the Mainland/Hamilton canopies
                if bay_idx % 3 == 0:
                    hx_p, hy_p = mx - ax * 0.25, my - ay * 0.25
                    gz_h = ground(hx_p, hy_p)
                    # Patio heater pole + glowing orange-amber heat emitter dome
                    box_prism('Mullion', hx_p, hy_p, gz_h + 0.85, gz_h + 2.65, 0.07, 6)
                    box_prism('PatioHeater', hx_p, hy_p, gz_h + 2.65, gz_h + 2.95, 0.16, 6)
                    box_prism('Awning', hx_p, hy_p, gz_h + 2.95, gz_h + 3.08, 0.42, 6)
                    # Small café bistro table beside heater
                    tx_p, ty_p = hx_p + ux * 1.2, hy_p + uy * 1.2
                    box_prism('Mullion', tx_p, ty_p, gz_h + 0.85, gz_h + 1.55, 0.05, 6)
                    box_prism('Dock', tx_p, ty_p, gz_h + 1.55, gz_h + 1.62, 0.42, 6)
            # Budgeted warm restaurant fill lights (every 4th bay, ~18 m spacing)
            if bay_idx % 4 == 1:
                lx, ly = mx - ax * 1.2, my - ay * 1.2
                storefront_lights.append([round(lx * 100, 1), round(ly * 100, 1), round((ground(lx, ly) + 3.1) * 100, 1)])
            bay_idx += 1
        s_pos += 4.6

# Also add warm storefront glow bays along the opposite (east/southeast) side of Mainland & Hamilton
for a_id, b_id in [('ME', 'MD'), ('MN', 'ME'), ('HD', 'HE'), ('HE', 'HN')]:
    p_a = network['nodes'][a_id]['xy']
    p_b = network['nodes'][b_id]['xy']
    line = sh.LineString([p_a, p_b])
    w = widths[f'{a_id}-{b_id}']
    # Offset to the non-dock side (opposite of where docks live)
    dx, dy = p_b[0] - p_a[0], p_b[1] - p_a[1]
    L = math.hypot(dx, dy)
    ux, uy = dx / L, dy / L
    # Left side in east/south coords is (uy, -ux); right is (-uy, ux)
    # For ME->MD & MN->ME (going SW), docks are on NW (right side in travel dir); non-dock side is SE (left)
    # For HD->HE & HE->HN (going NE), docks are on NW (left side in travel dir); non-dock side is SE (right)
    if a_id.startswith('M'):
        sx, sy = uy, -ux  # SE side of Mainland (opposite NW docks)
        off = float(w['left_m']) + 3.8
    else:
        sx, sy = -uy, ux  # SE side of Hamilton (opposite NW docks)
        off = float(w['right_m']) + 3.8
    s_pos = 14.0
    while s_pos < L - 14.0:
        bx = p_a[0] + ux * s_pos + sx * off
        by = p_a[1] + uy * s_pos + sy * off
        if not streets.contains(sh.Point(bx, by).buffer(1.2)):
            z0 = ground(bx, by) + 0.55
            z1 = ground(bx, by) + 3.1
            # Opaque Storefront box skipped so hero_facades.json recessed interior shows through mullions
            # Mullions on opposite-side storefronts facing the street
            mx_f, my_f = bx - sx * 0.22, by - sy * 0.22
            for mu in (-2.05, -0.68, 0.68, 2.05):
                m_poly = orient_rect(mx_f + ux * mu, my_f + uy * mu, ux, uy, 0.11, 0.14)
                sides('Mullion', m_poly, lambda u, v, z=z0: z, lambda u, v, z=z1: z)
                top('Mullion', m_poly, lambda u, v, z=z1: z)
            h_poly = orient_rect(mx_f, my_f, ux, uy, 4.25, 0.14)
            sides('Mullion', h_poly, lambda u, v, z=z0 + 1.65: z, lambda u, v, z=z0 + 1.75: z)
            top('Mullion', h_poly, lambda u, v, z=z0 + 1.75: z)
        s_pos += 11.5

# 5. Paint: parking stalls, crosswalk zebra stripes, and two-way centerlines
stall_polys = []
for f in streets_data['features']:
    a = f['properties']
    kind = a.get('kind')
    if kind == 'stall candidate' and not a.get('review_near'):
        poly = sh.geometry.shape(f['geometry'])
        stall_polys.append(poly)
        strip = poly.difference(poly.buffer(-0.085)).intersection(streets.buffer(-0.1))
        for part in sh.get_parts(strip):
            if part.area > 0.05:
                top('Paint', part.segmentize(1.25), lambda u, v: ground(u, v) + 0.027)
    elif kind == 'crossing':
        cline = sh.LineString(f['geometry']['coordinates']).intersection(streets.buffer(-0.25))
        for seg in sh.get_parts(cline):
            if seg.geom_type != 'LineString' or seg.length < 2.5:
                continue
            c_len = seg.length
            d = 0.8
            while d < c_len - 0.8:
                p0 = seg.interpolate(d)
                p1 = seg.interpolate(min(c_len, d + 0.4))
                dx, dy = p1.x - p0.x, p1.y - p0.y
                dl = math.hypot(dx, dy)
                if dl > 0.05:
                    ux, uy = dx / dl, dy / dl
                    # Zebra bar perpendicular to crossing direction (parallel to traffic)
                    bar = orient_rect(p0.x, p0.y, -uy, ux, 2.4, 0.42).intersection(streets.buffer(-0.15))
                    for part in sh.get_parts(bar):
                        if part.area > 0.1:
                            top('Paint', part, lambda u, v: ground(u, v) + 0.029)
                d += 1.05
            # Add crisp white stop bar 2.2 m outside the crosswalk on street centerline
            mid_c = seg.interpolate(c_len * 0.5)
            p_a0, p_a1 = seg.interpolate(0.0), seg.interpolate(min(c_len, 1.0))
            cdx, cdy = p_a1.x - p_a0.x, p_a1.y - p_a0.y
            cl = math.hypot(cdx, cdy) or 1.0
            cux, cuy = cdx / cl, cdy / cl
            for sgn in (-1.0, 1.0):
                sbx, sby = mid_c.x - cuy * 2.6 * sgn, mid_c.y + cux * 2.6 * sgn
                if streets.buffer(-0.4).contains(sh.Point(sbx, sby)):
                    sbar = orient_rect(sbx, sby, cux, cuy, max(2.0, c_len * 0.45), 0.36).intersection(streets.buffer(-0.25))
                    for part in sh.get_parts(sbar):
                        if part.area > 0.15:
                            top('Paint', part, lambda u, v: ground(u, v) + 0.029)
    elif kind == 'steps':
        sline = sh.LineString(f['geometry']['coordinates'])
        if sline.length >= 1.0:
            spoly = sline.buffer(0.75, cap_style='flat').difference(streets.buffer(0.25))
            for part in sh.get_parts(spoly):
                if part.area > 0.25:
                    top('Dock', part, lambda u, v: ground(u, v) + 0.52)
                    sides('Dock', part, lambda u, v: ground(u, v) - 0.1, lambda u, v: ground(u, v) + 0.52)

# Dashed yellow/white lane centerlines on two-way roads (Davie, Homer, Pacific, Cambie)
for line in two_way_lines:
    L = line.length
    d = 10.0
    while d < L - 10.0:
        sub = sh.ops.substring(line, d, min(L - 10.0, d + 3.0))
        if sub.geom_type == 'LineString' and sub.length > 0.8:
            strip = sub.buffer(0.075, cap_style='flat').intersection(streets.buffer(-0.3))
            for part in sh.get_parts(strip):
                if part.area > 0.05:
                    top('Paint', part, lambda u, v: ground(u, v) + 0.028)
        d += 7.5

# 6. Real City of Vancouver streetlight poles + budgeted light actor positions
pole_pts = []
street_lights = []
for f in streets_data['features']:
    if f['properties'].get('kind') != 'light pole':
        continue
    px, py = f['geometry']['coordinates'][:2]
    pt = sh.Point(px, py)
    if not mask.contains(pt) or streets.buffer(0.35).contains(pt):
        continue
    if any(math.hypot(px - qx, py - qy) < 4.5 for qx, qy in pole_pts):
        continue
    pole_pts.append((px, py))
    gz = ground(px, py)
    box_prism('Pole', px, py, gz - 0.2, gz + 7.2, 0.11, 6)
    # Mast arm reaching 1.35 m toward nearest street centerline
    np_st = nearest_points(pt, centre_union)[1]
    dx, dy = np_st.x - px, np_st.y - py
    dl = math.hypot(dx, dy) or 1.0
    ux, uy = dx / dl, dy / dl
    arm = orient_rect(px + ux * 0.65, py + uy * 0.65, ux, uy, 1.4, 0.14)
    top('Pole', arm, lambda u, v, z=gz + 7.2: z)
    sides('Pole', arm, lambda u, v, z=gz + 7.06: z, lambda u, v, z=gz + 7.2: z)
    hx, hy = px + ux * 1.25, py + uy * 1.25
    head = orient_rect(hx, hy, ux, uy, 0.55, 0.28)
    top('LampHead', head, lambda u, v, z=gz + 7.05: z)
    sides('LampHead', head, lambda u, v, z=gz + 6.90: z, lambda u, v, z=gz + 7.05: z)
    # Place real UE SpotLights along the loop corridor spaced >= 28 m apart (budget ~26 lights)
    if loop_corridor.contains(pt):
        if all(math.hypot(hx * 100 - lx, hy * 100 - ly) >= 2800 for lx, ly, _ in street_lights):
            street_lights.append([round(hx * 100, 1), round(hy * 100, 1), round((gz + 6.8) * 100, 1)])

# 7. Real City of Vancouver street trees
tree_pts = []
for f in streets_data['features']:
    if f['properties'].get('kind') != 'tree':
        continue
    tx, ty = f['geometry']['coordinates'][:2]
    pt = sh.Point(tx, ty)
    if not mask.contains(pt) or streets.buffer(0.75).contains(pt):
        continue
    if any(math.hypot(tx - qx, ty - qy) < 4.5 for qx, qy in tree_pts):
        continue
    tree_pts.append((tx, ty))
    h_m = float(f['properties'].get('height_m') or 5.5)
    h_m = max(3.8, min(9.5, h_m))
    gz = ground(tx, ty)
    trunk_h = h_m * 0.42
    box_prism('TreeTrunk', tx, ty, gz - 0.1, gz + trunk_h, 0.15, 6)
    canopy_r = max(1.1, min(2.4, h_m * 0.28))
    # Two-tier stylized night canopy prism
    box_prism('TreeCanopy', tx, ty, gz + trunk_h - 0.2, gz + h_m * 0.82, canopy_r, 7)
    box_prism('TreeCanopy', tx, ty, gz + h_m * 0.80, gz + h_m, canopy_r * 0.62, 7)

# 8. Traffic signal masts + export dynamic signal_heads for ALL 17 City signal intersections
signal_heads = []
street_signs = []
for nid, node in network['nodes'].items():
    if not node.get('signal'):
        continue
    nx, ny = node['xy']
    placed_axes = 0
    for ang_idx, base_ang in enumerate((0.7, 3.85)):
        chosen = None
        for r_try in (8.5, 10.5, 12.5, 14.5, 16.5):
            for da in (0.0, 0.35, -0.35, 0.7, -0.7):
                ang = base_ang + da
                sx, sy = nx + math.cos(ang) * r_try, ny + math.sin(ang) * r_try
                pt_s = sh.Point(sx, sy)
                if mask.contains(pt_s) and not streets.buffer(0.35).contains(pt_s):
                    chosen = (sx, sy)
                    break
            if chosen:
                break
        if not chosen:
            continue
        sx, sy = chosen
        placed_axes += 1
        gz = ground(sx, sy)
        box_prism('Pole', sx, sy, gz - 0.2, gz + 5.9, 0.12, 6)
        dx, dy = nx - sx, ny - sy
        dl = math.hypot(dx, dy) or 1.0
        ux, uy = dx / dl, dy / dl
        arm = orient_rect(sx + ux * 1.45, sy + uy * 1.45, ux, uy, 2.9, 0.14)
        top('Pole', arm, lambda u, v, z=gz + 5.85: z)
        sides('Pole', arm, lambda u, v, z=gz + 5.72: z, lambda u, v, z=gz + 5.85: z)
        gx, gy = sx + ux * 2.5, sy + uy * 2.5
        box_prism('Pole', gx, gy, gz + 5.15, gz + 5.75, 0.24, 6)
        signal_heads.append(dict(pos=[round(gx * 100, 1), round(gy * 100, 1), round((gz + 5.45) * 100, 1)], axis=ang_idx))
        # Vancouver green street-name sign plaque on key loop corners
        if ang_idx == 0 and any(k in node['name'] for k in ('Mainland', 'Hamilton', 'Davie', 'Nelson')):
            st_label = node['name'].upper().replace(' / ', ' & ')
            plaque = orient_rect(sx + ux * 0.9, sy + uy * 0.9, -uy, ux, 2.2, 0.10)
            sides('SignStreet', plaque, lambda u, v, z=gz + 4.55: z, lambda u, v, z=gz + 4.95: z)
            top('SignStreet', plaque, lambda u, v, z=gz + 4.95: z)
            yaw_st = round(math.degrees(math.atan2(uy, ux)), 1)
            street_signs.append(dict(
                text=st_label,
                pos=[round((sx + ux * 1.02) * 100, 1), round((sy + uy * 1.02) * 100, 1), round((gz + 4.75) * 100, 1)],
                yaw=yaw_st,
            ))

# 8b. Real City of Vancouver street furniture (hydrants, benches, bins, bollards)
for f in streets_data['features']:
    kind = f['properties'].get('kind')
    if kind not in ('hydrant', 'bench', 'waste_basket', 'bollard'):
        continue
    fx, fy = f['geometry']['coordinates'][:2]
    pt = sh.Point(fx, fy)
    if not mask.contains(pt) or streets.buffer(0.35).contains(pt):
        continue
    gz = ground(fx, fy)
    if kind == 'hydrant':
        box_prism('Hydrant', fx, fy, gz - 0.05, gz + 0.78, 0.16, 6)
    elif kind == 'bench':
        box_prism('Dock', fx, fy, gz + 0.10, gz + 0.55, 0.55, 4)
    elif kind == 'waste_basket':
        box_prism('Pole', fx, fy, gz, gz + 0.95, 0.26, 6)
    else:
        box_prism('Pole', fx, fy, gz, gz + 0.90, 0.12, 6)

# 9. Low retaining barriers at the edge of the test area
for poly in sh.get_parts(mask.buffer(-4)):
    for p in sh.get_parts(poly.exterior.buffer(0.28)):
        sides('Barrier', p.segmentize(3), lambda u, v: ground(u, v) - 1, lambda u, v: ground(u, v) + 0.95)
        top('Barrier', p.segmentize(3), lambda u, v: ground(u, v) + 0.95)

# 10. Updated Spawn: Mainland St (1100 block) ~88 m before Davie, in open travel lane clear of angled stalls
me = network['nodes']['ME']['xy']
md = network['nodes']['MD']['xy']
dx, dy = md[0] - me[0], md[1] - me[1]
L = math.hypot(dx, dy)
ux, uy = dx / L, dy / L
# Pick optimal SE lateral offset at 88 m before Davie maximizing clearance from both stalls and curb
stall_union = sh.union_all(stall_polys) if stall_polys else sh.Polygon()
best = None
for lat in np.linspace(0.5, 4.5, 41):
    cx = md[0] - ux * 88.0 + uy * float(lat)
    cy = md[1] - uy * 88.0 - ux * float(lat)
    cpt = sh.Point(cx, cy)
    if not streets.contains(cpt.buffer(1.6)):
        continue
    curb_clear = cpt.distance(streets.boundary)
    st_clear = cpt.distance(stall_union) if not stall_union.is_empty else 9.0
    score = min(curb_clear, st_clear)
    if best is None or score > best[0]:
        best = (score, cx, cy, curb_clear, st_clear, float(lat))
assert best is not None, 'Could not find clear spawn lane on Mainland'
_, sx, sy, curb_clear, stall_clear, lat_used = best
print(f'Spawn lat={lat_used:.2f} m -> curb clearance={curb_clear:.2f} m, stall clearance={stall_clear:.2f} m')
assert curb_clear >= 1.6 and stall_clear >= 1.2, f'Tight spawn clearance: curb={curb_clear:.2f}, stall={stall_clear:.2f}'

spawn = {
    'link': ['ME', 'MD'],
    'xy': [round(sx, 3), round(sy, 3)],
    'yaw_deg': round(math.degrees(math.atan2(dy, dx)), 3),
    'ground': round(ground(sx, sy), 4),
    'dist_to_davie_m': 88.0,
}

errors = np.abs(height(cloud[:, :2]) - cloud[:, 2])
print('Road profile errors m (median, max)', round(float(np.median(errors)), 4), round(float(max(errors)), 4), 'volumes', count)
assert max(errors) < 0.4
print('Poles:', len(pole_pts), 'Trees:', len(tree_pts), 'SpotLights:', len(street_lights), 'StorefrontLights:', len(storefront_lights))
for k, v in meshes.items():
    print(f'  {k}: {len(v["v"])} verts, {len(v["t"])} tris')

# 10b. Merge hero_facades.json (3D recessed interiors, hero silhouettes, unobstructed signs)
#      and landmarks.json (Helmcken Plaza upgrade + distant downtown skyline & BC Place backdrop)
def merge_mesh_dict(dst, src_meshes, allowed_keys=None):
    for mk, md in src_meshes.items():
        if allowed_keys is not None and mk not in allowed_keys:
            continue
        if not md.get('v') or not md.get('t'):
            continue
        base_idx = len(dst[mk]['v'])
        dst[mk]['v'].extend(md['v'])
        dst[mk]['t'].extend([[i0 + base_idx, i1 + base_idx, i2 + base_idx] for i0, i1, i2 in md['t']])

hero_path = here / 'hero_facades.json'
assert hero_path.exists(), f'Missing {hero_path}; run hero_facades.py first'
hero_data = json.loads(hero_path.read_text(encoding='utf8'))
merge_mesh_dict(meshes, hero_data.get('meshes', {}))
restaurant_signs = hero_data.get('signs', [])

lm_path = here / 'landmarks.json'
assert lm_path.exists(), f'Missing {lm_path}; run district_landmarks.py first'
lm_data = json.loads(lm_path.read_text(encoding='utf8'))
lm_meta = lm_data.get('meta', {})
plaza_keys = set(lm_meta.get('plaza_keys', ['PlazaBrick', 'Pole', 'Dock', 'PendantGlow']))
skyline_keys = set(lm_meta.get('skyline_keys', ['BCPlaceGlow', 'Water', 'Slate', 'Stone', 'TowerWarm', 'TowerCool']))
merge_mesh_dict(meshes, lm_data.get('meshes', {}), allowed_keys=plaza_keys)
landmark_meshes = {k: v for k, v in lm_data.get('meshes', {}).items() if k in skyline_keys and v.get('t')}
plaza_lights = lm_data.get('plaza_lights', [])

print(f'Merged hero_facades ({len(hero_data.get("meshes", {}))} keys, {len(restaurant_signs)} signs) & landmarks ({len(plaza_keys)} plaza keys, {len(landmark_meshes)} skyline keys, {len(plaza_lights)} plaza lights)')

out = here / 'district.json'
out.write_text(json.dumps(dict(
    meshes=meshes,
    landmark_meshes=landmark_meshes,
    spawn=spawn,
    street_lights=street_lights,
    storefront_lights=storefront_lights,
    plaza_lights=plaza_lights,
    restaurant_signs=restaurant_signs,
    street_signs=street_signs,
), allow_nan=False, separators=(',', ':')))

# 11. Export runtime traffic & pedestrian graph to Content/Yaletown/Data/traffic.json
ne_sw_streets = {'Mainland', 'Hamilton', 'Homer', 'Richards'}
traffic_lanes = []
for link in profiles:
    if link['mode'] == 'plaza':
        continue
    a_id, b_id = link['a'], link['b']
    st_name = link.get('street') or f'{a_id}-{b_id}'
    axis = 0 if any(s in st_name for s in ne_sw_streets) else 1
    raw_xy = [p[:2] for p in link['xyz']]
    # Determine travel directions (forward a->b, and reverse b->a if two-way)
    dirs = [(a_id, b_id, raw_xy)]
    if link['mode'] == 'both':
        dirs.append((b_id, a_id, list(reversed(raw_xy))))
    for fr, to, pts in dirs:
        line = sh.LineString(pts)
        # Offset into right-hand driving lane on two-way roads; SE open lane on Mainland
        if link['mode'] == 'both':
            lat = 2.0  # right side in east/south coords (since +Y is south, right of travel is (-uy, ux))
        elif fr in ('ME', 'MN') and to in ('MD', 'ME'):
            lat = -3.4  # Mainland SE clear lane (away from NW angled stalls)
        elif fr in ('HD', 'HE') and to in ('HE', 'HN'):
            lat = 3.5   # Hamilton SE clear lane (wide open right lane away from NW angled stalls)
        else:
            lat = 0.0
        out_pts = []
        n_samp = max(4, int(line.length / 8.0) + 1)
        for k_s in range(n_samp):
            d_s = line.length * (k_s / (n_samp - 1))
            p0 = line.interpolate(max(0.0, d_s - 0.5))
            p1 = line.interpolate(min(line.length, d_s + 0.5))
            pm = line.interpolate(d_s)
            dx_l, dy_l = p1.x - p0.x, p1.y - p0.y
            dl_l = math.hypot(dx_l, dy_l) or 1.0
            ux_l, uy_l = dx_l / dl_l, dy_l / dl_l
            # In east/south (X=E, Y=S), right-hand side of travel vector (ux, uy) is (-uy, ux)
            rx_l, ry_l = -uy_l, ux_l
            px_l, py_l = pm.x + rx_l * lat, pm.y + ry_l * lat
            if not streets.contains(sh.Point(px_l, py_l)):
                px_l, py_l = pm.x, pm.y
            out_pts.append([round(px_l * 100, 1), round(py_l * 100, 1), round(ground(px_l, py_l) * 100, 1)])
        traffic_lanes.append(dict(
            **{'from': fr, 'to': to, 'street': st_name, 'pts': out_pts,
               'speed_cms': 950.0 if ('Mainland' in st_name or 'Hamilton' in st_name) else 1200.0,
               'signal_axis': axis,
               'end_signal': bool(network['nodes'][to].get('signal'))}
        ))

ped_paths = []
md_pt = sh.Point(network['nodes']['MD']['xy'])
me_pt = sh.Point(network['nodes']['ME']['xy'])
for f in streets_data['features']:
    kind = f['properties'].get('kind')
    if kind not in ('historic dock frontage', 'crossing', 'sidewalk'):
        continue
    coords = f['geometry']['coordinates']
    if len(coords) < 2:
        continue
    line = sh.LineString(coords)
    if line.length < 4.5 or not loop_corridor.intersects(line):
        continue
    d_md = min(line.distance(md_pt), line.distance(me_pt))
    if kind == 'historic dock frontage':
        weight = 6.0 if d_md < 110 else 3.5
        z_add = 0.85
    elif kind == 'crossing':
        weight = 5.0 if d_md < 90 else 2.0
        z_add = 0.02
    else:
        if d_md > 160:
            continue
        weight = 3.0 if d_md < 90 else 1.2
        z_add = 0.16
    n_s = max(2, min(14, int(line.length / 6.0) + 1))
    p_pts = []
    for k_s in range(n_s):
        pm = line.interpolate(line.length * (k_s / (n_s - 1)))
        p_pts.append([round(pm.x * 100, 1), round(pm.y * 100, 1), round((ground(pm.x, pm.y) + z_add) * 100, 1)])
    ped_paths.append(dict(pts=p_pts, crossing=(kind == 'crossing'), weight=weight))

# 11b. Select well-spaced parked cars inside Mainland & Hamilton angled stalls (strict >= 2.8m lane clearance)
parked_cars = []
spawn_pt_xy = sh.Point(spawn['xy'])
node_pts = [sh.Point(n['xy']) for n in network['nodes'].values()]
lane_lines_m = [sh.LineString([(p[0] / 100.0, p[1] / 100.0) for p in ln['pts']]) for ln in traffic_lanes]
for idx_st, poly in enumerate(stall_polys):
    if idx_st % 3 != 0:
        continue
    c = poly.centroid
    if not restaurant_corridor.contains(c):
        continue
    if c.distance(spawn_pt_xy) < 10.0:
        continue
    if any(c.distance(np_n) < 15.0 for np_n in node_pts):
        continue
    if any(c.distance(ll) < 3.6 for ll in lane_lines_m):
        continue
    if any(math.hypot(c.x * 100 - pc['pos'][0], c.y * 100 - pc['pos'][1]) < 620.0 for pc in parked_cars):
        continue
    mrr = poly.minimum_rotated_rectangle
    coords = list(mrr.exterior.coords)
    e0 = (coords[1][0] - coords[0][0], coords[1][1] - coords[0][1])
    e1 = (coords[2][0] - coords[1][0], coords[2][1] - coords[1][1])
    ex, ey = e0 if math.hypot(*e0) >= math.hypot(*e1) else e1
    yaw_p = math.degrees(math.atan2(ey, ex))
    gz = ground(c.x, c.y)
    parked_cars.append(dict(
        pos=[round(c.x * 100, 1), round(c.y * 100, 1), round(gz * 100, 1)],
        yaw=round(yaw_p, 1),
        offroad=(len(parked_cars) % 3 == 1),
    ))

# 11c. Build smooth corner-filleted polylines for both the 773 m core loop and the steep hill route
def build_smooth_route(order):
    links_in_order = [next(l for l in traffic_lanes if l['from'] == la and l['to'] == lb) for la, lb in order]
    raw_pts = []
    n_ord = len(links_in_order)
    for li, ln in enumerate(links_in_order):
        prev_st = links_in_order[(li - 1) % n_ord]['street']
        next_st = links_in_order[(li + 1) % n_ord]['street']
        pts_m = [(p[0] / 100.0, p[1] / 100.0) for p in ln['pts']]
        line_l = sh.LineString(pts_m)
        t0 = 6.0 if ln['street'] != prev_st else 0.0
        t1 = max(t0 + 4.0, line_l.length - (6.0 if ln['street'] != next_st else 0.0))
        sub = sh.ops.substring(line_l, t0, t1)
        n_p = max(3, int(sub.length / 4.0) + 1)
        for k_p in range(n_p):
            pm = sub.interpolate(sub.length * (k_p / (n_p - 1)))
            raw_pts.append((pm.x, pm.y, ln['street']))

    # Rotate route so index 0 is closest to Mainland spawn
    best_i = min(range(len(raw_pts)), key=lambda i: math.hypot(raw_pts[i][0] - spawn['xy'][0], raw_pts[i][1] - spawn['xy'][1]))
    ordered = raw_pts[best_i:] + raw_pts[:best_i]
    sm_xy = [(p[0], p[1]) for p in ordered]
    sm_st = [p[2] for p in ordered]
    for _ in range(2):
        n_l = len(sm_xy)
        sm_xy = [
            (0.25 * sm_xy[(i - 1) % n_l][0] + 0.5 * sm_xy[i][0] + 0.25 * sm_xy[(i + 1) % n_l][0],
             0.25 * sm_xy[(i - 1) % n_l][1] + 0.5 * sm_xy[i][1] + 0.25 * sm_xy[(i + 1) % n_l][1])
            for i in range(n_l)
        ]
    return [
        dict(pos=[round(x * 100, 1), round(y * 100, 1), round(ground(x, y) * 100, 1)], street=st)
        for (x, y), st in zip(sm_xy, sm_st)
    ]

loop_order = [('ME', 'MD'), ('MD', 'HD'), ('HD', 'HE'), ('HE', 'HN'), ('HN', 'MN'), ('MN', 'ME')]
# Steep hill loop: Mainland -> Davie (11.0% climb HD->OD) -> Homer (OD->OE) -> Helmcken (11.3% descent OE->HE) -> Hamilton -> Nelson -> Mainland
hill_order = [('ME', 'MD'), ('MD', 'HD'), ('HD', 'OD'), ('OD', 'OE'), ('OE', 'HE'), ('HE', 'HN'), ('HN', 'MN'), ('MN', 'ME')]

loop_route = build_smooth_route(loop_order)
hill_route = build_smooth_route(hill_order)

data_dir = here.parent.parent / 'Content/Yaletown/Data'
data_dir.mkdir(parents=True, exist_ok=True)
(data_dir / 'traffic.json').write_text(json.dumps(dict(
    lanes=traffic_lanes,
    ped_paths=ped_paths,
    signal_heads=signal_heads,
    parked_cars=parked_cars,
    loop_route=loop_route,
    hill_route=hill_route,
), allow_nan=False, separators=(',', ':')))
print(f'Exported traffic.json: {len(traffic_lanes)} lanes, {len(ped_paths)} ped paths, {len(signal_heads)} signals, {len(parked_cars)} parked cars, {len(loop_route)} loop pts, {len(hill_route)} hill pts, {len(restaurant_signs)} signs')
