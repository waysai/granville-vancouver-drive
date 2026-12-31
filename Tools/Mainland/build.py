"""Mainland & Hamilton heritage brick architectural kit (Drive11 / Generated11).

Original procedural façade geometry in metre units, anchored to measured City
building footprint edges across four Yaletown blocks:
  - Mainland 1100-block (8 preserved Drive10B walls, plaque padding fixed)
  - Mainland 1000-block (1000-1095 Mainland: Earls, Dovetail, Oshi Nori,
    Banter Room, The Greek, West Oak, Tacofino, The Keg, 1000-1076 Mainland)
  - Hamilton 1100-block (1109-1193 Hamilton: Hapa Izakaya, 1168 The Flying Pig,
    1128-1150 Hamilton, 1116 Hamilton, 1109 Elisa)
  - Hamilton 1000-block (1001-1095 Hamilton: Blue Water Cafe, 1038 & 1028
    Hamilton heritage warehouses, 1011 The Parlour, 1001-1076 Hamilton)

Uses UE 5.9 left-handed outward winding (p2 - p0) x (p1 - p0).
"""
from pathlib import Path
import json, math, random
import numpy as np
from collections import defaultdict, Counter
from scipy.spatial import cKDTree

here = Path(__file__).resolve().parent
src = here.parent / 'Downtown'


def read(p):
    return json.loads(p.read_text(encoding='utf8'))


data = read(src / 'district.json')
buildings = {int(b['id']): b for b in read(here.parent / 'Yaletown/buildings.json')['buildings']}
road = np.array(data['meshes']['Road']['v']) / 100.0
tree = cKDTree(road[:, :2])

dock_v = np.array(data['meshes']['Dock']['v']) / 100.0
awn_v = np.array(data['meshes']['Awning']['v']) / 100.0
paint_v = np.array(data['meshes']['Paint']['v']) / 100.0


def zground(p):
    d, i = tree.query(p, 4)
    return float(np.average(road[i, 2], weights=1 / (.05 + d * d)))


# Plaque indices matching SIGNS[0..31] in Tools/Mainland/materials.py
P_1152_MAINLAND = 0
P_1144_MAINLAND = 1
P_MINAMI = 2
P_YALETOWN = 3
P_EYEWEAR = 4
P_MAINLAND = 5
P_DINING = 6
P_THE_DOCK = 7
P_GALLERY = 8
P_MISTER = 9
P_RAYS = 10
P_ROSALIA = 11
P_OSTERIA = 12
P_KITCHEN = 13
P_BREWING = 14
P_PUBLIC_HOUSE = 15
P_EARLS = 16
P_DOVETAIL = 17
P_THE_GREEK = 18
P_BANTER_ROOM = 19
P_WEST_OAK = 20
P_TACOFINO = 21
P_THE_KEG = 22
P_1000_MAINLAND = 23
P_HAPA_IZAKAYA = 24
P_1168_HAMILTON = 25
P_THE_FLYING_PIG = 26
P_ELISA = 27
P_BLUE_WATER = 28
P_1038_HAMILTON = 29
P_THE_PARLOUR = 30
P_HAMILTON = 31

# Wall specification:
#   (building_id, start_xy, end_xy, cols, style, mode, opt)
#   mode: 'street' (sidewalk entry + canopies), 'dock' (raised loading dock),
#         'patio' (recessed ground storefront behind existing patio parasols)
#   opt dict keys:
#     canopy_color: 'Wine' | 'Steel' (street mode)
#     plaques: {bay_index: plaque_idx} (street/patio mode)
#     listings: bool (framed display listings behind glass on even bays)
#     legacy_dock: bool (preserves exact Drive10B Mainland 1100 dock offsets)
spec = [
    # --- Mainland 1100-block (8 preserved Drive10B walls) ---
    (24775709, (51.984, -36.481), (72.417, -57.175), 8, 'arches', 'street',
     dict(canopy_color='Wine', listings=True, plaques={1: P_1152_MAINLAND, 6: P_1144_MAINLAND})),
    (24775710, (73.627, -59.399), (116.412, -102.714), 14, 'steel', 'street',
     dict(canopy_color='Steel', plaques={7: P_MINAMI})),
    (24796935, (101.74, -117.17), (80.296, -95.497), 7, 'brew', 'dock', dict(legacy_dock=True)),
    (24796934, (80.296, -95.497), (69.579, -84.656), 4, 'loft', 'dock', dict(legacy_dock=True)),
    (24796933, (69.579, -84.656), (53.49, -68.383), 6, 'steel', 'dock', dict(legacy_dock=True)),
    (24796938, (53.49, -68.383), (37.419, -52.141), 6, 'loft', 'dock', dict(legacy_dock=True)),
    (24796937, (37.419, -52.141), (15.985, -30.457), 8, 'arches', 'dock', dict(legacy_dock=True)),
    (24796936, (15.985, -30.457), (-.084, -14.215), 6, 'loft', 'dock', dict(legacy_dock=True)),

    # --- Mainland 1000-block: NE even side (1000-1076 Mainland) ---
    (24859258, (128.321, -115.411), (162.452, -149.841), 12, 'arches', 'street',
     dict(canopy_color='Wine', plaques={2: P_MAINLAND, 8: P_DINING})),
    (24859257, (162.452, -149.841), (232.180, -220.170), 24, 'steel', 'street',
     dict(canopy_color='Steel', plaques={4: P_KITCHEN, 12: P_1000_MAINLAND, 20: P_DINING})),

    # --- Mainland 1000-block: SW odd dock row (1095 Earls .. 1011 The Keg) ---
    (24801353, (131.502, -148.007), (115.427, -131.921), 6, 'arches', 'dock', {}),   # 1095 Earls
    (24801354, (148.034, -163.914), (131.943, -147.692), 6, 'loft', 'dock', {}),     # 1079 Dovetail
    (24801355, (164.124, -180.136), (148.034, -163.914), 6, 'steel', 'dock', {}),    # 1051-1063 Oshi Nori
    (24800911, (185.338, -202.037), (166.128, -182.739), 7, 'arches', 'dock', {}),   # 1039-1043 Banter Room / The Greek
    (24800912, (196.129, -212.806), (192.122, -208.795), 2, 'brew', 'dock', {}),     # 1025 Tacofino (south bay)
    (24800912, (192.332, -208.585), (188.791, -205.015), 2, 'brew', 'dock', {}),     # 1025-1035 projecting center bay
    (24800912, (188.547, -205.259), (185.338, -202.037), 2, 'brew', 'dock', {}),     # 1035 West Oak (north bay)
    (24800913, (201.099, -217.781), (196.129, -212.806), 2, 'arches', 'dock', {}),   # 1011 The Keg (north wing)
    (24800913, (217.751, -234.203), (201.278, -217.601), 6, 'arches', 'dock', {}),   # 1011 The Keg (main)

    # --- Hamilton 1100-block: NE even side (1116-1192 Hamilton, incl. 1168 The Flying Pig) ---
    (24796936, (-25.754, -39.553), (-9.606, -55.778), 6, 'loft', 'street',
     dict(canopy_color='Steel', plaques={2: P_HAMILTON})),
    (24796937, (-9.606, -55.778), (9.941, -75.418), 7, 'arches', 'patio',
     dict(plaques={1: P_1168_HAMILTON, 4: P_THE_FLYING_PIG})),                       # 1168 The Flying Pig (1912 5-storey brick)
    (24796938, (12.620, -76.715), (28.739, -92.910), 6, 'steel', 'street',
     dict(canopy_color='Steel', plaques={3: P_GALLERY})),
    (24796933, (28.739, -92.910), (43.538, -107.779), 6, 'steel', 'street',
     dict(canopy_color='Wine', plaques={2: P_DINING})),                              # 1128-1132 Hamilton brick piers & lintels
    (24796934, (43.675, -110.337), (53.796, -120.498), 4, 'loft', 'street',
     dict(canopy_color='Steel', plaques={})),
    (24796935, (55.437, -120.133), (76.762, -141.559), 8, 'brew', 'street',
     dict(canopy_color='Wine', plaques={3: P_YALETOWN})),                            # 1116 Hamilton

    # --- Hamilton 1100-block: SW odd dock row (1193 Hapa Izakaya .. 1109 Elisa) ---
    (24782320, (-23.227, -71.340), (-40.396, -53.995), 6, 'arches', 'dock', {}),     # 1193 Hapa Izakaya
    (24782321, (-12.530, -82.152), (-23.227, -71.340), 4, 'loft', 'dock', {}),       # 1189 Brooklyn
    (24782322, (9.033, -103.955), (-12.530, -82.152), 8, 'steel', 'dock', {}),       # 1159 Hamilton
    (24782323, (24.035, -119.115), (9.033, -103.955), 6, 'arches', 'dock', {}),      # 1141 Hamilton
    (24782324, (40.204, -135.459), (24.035, -119.115), 6, 'loft', 'dock', {}),       # 1133 Hamilton
    (24782319, (61.668, -157.132), (40.204, -135.459), 8, 'brew', 'dock', {}),       # 1109 Elisa / 1119 Luigi

    # --- Hamilton 1000-block: NE even side (1004-1094 Hamilton, incl. 1038 & 1028 Hamilton) ---
    (24801353, (89.970, -157.167), (106.051, -173.400), 6, 'arches', 'street',
     dict(canopy_color='Wine', plaques={2: P_HAMILTON})),
    (24801354, (106.051, -173.400), (122.131, -189.633), 6, 'loft', 'street',
     dict(canopy_color='Steel', plaques={})),
    (24801355, (122.131, -189.633), (138.182, -205.845), 6, 'steel', 'street',
     dict(canopy_color='Steel', plaques={3: P_GALLERY})),
    (24800911, (138.182, -205.845), (159.617, -227.477), 8, 'arches', 'street',
     dict(canopy_color='Wine', listings=True, plaques={2: P_1038_HAMILTON, 6: P_THE_DOCK})),  # 1038 Hamilton warehouse
    (24800912, (159.617, -227.477), (170.324, -238.279), 4, 'brew', 'street',
     dict(canopy_color='Wine', plaques={1: P_DINING})),                              # 1028 Hamilton (1911 4-storey brick)
    (24800913, (170.324, -238.279), (191.749, -259.922), 8, 'steel', 'street',
     dict(canopy_color='Steel', plaques={4: P_HAMILTON})),

    # --- Hamilton 1000-block: SW odd dock row (1095 Blue Water Cafe .. 1011 The Parlour) ---
    (24788079, (90.914, -186.665), (75.621, -171.230), 6, 'arches', 'dock', {}),     # 1095 Blue Water Cafe (main)
    (24788079, (97.175, -192.983), (92.041, -187.802), 2, 'arches', 'dock', {}),     # 1095 Blue Water Cafe (south wing)
    (24791078, (118.453, -214.773), (97.175, -192.983), 8, 'loft', 'dock', {}),      # 1061-1067 Hamilton
    (24791079, (139.576, -236.514), (118.453, -214.773), 8, 'steel', 'dock', {}),    # 1039 Hamilton
    (24791080, (142.946, -239.984), (139.576, -236.514), 2, 'arches', 'dock', {}),   # 1011 The Parlour (north wing)
    (24791080, (156.015, -252.392), (143.342, -239.600), 5, 'arches', 'dock', {}),   # 1011 The Parlour (main)
    (24791081, (169.229, -265.960), (156.015, -252.392), 5, 'steel', 'dock', {}),    # 1007 Hamilton (dock wing)
    (24791081, (176.873, -273.452), (169.344, -265.850), 3, 'steel', 'street',
     dict(canopy_color='Steel', plaques={1: P_HAMILTON})),                           # 1001 Hamilton (Nelson corner)
]

out = defaultdict(lambda: dict(v=[], t=[], uv=[]))
stats = Counter()
rng = random.Random(1152)
_last_tile = -1


def pick_room_tile(warm_prob=0.50):
    global _last_tile
    pool = range(0, 16) if rng.random() < warm_prob else range(16, 24)
    tile = rng.choice(pool)
    if tile == _last_tile:
        tile = (tile + 3) % (16 if tile < 16 else 8) + (0 if tile < 16 else 16)
    _last_tile = tile
    return tile


def world(x, y, z):
    return (round(100 * (A[0] + ux * x + uy * y), 2),
            round(100 * (A[1] + uy * x - ux * y), 2),
            round(100 * z, 2))


def face(k, ps, uv=None):
    m = out[k]
    off = len(m['v'])
    m['v'].extend(world(*p) for p in ps)
    for j in range(1, len(ps) - 1):
        m['t'].append((off, off + j, off + j + 1))
    if uv:
        m['uv'].extend(uv)


def panel(k, x, X, y, z, Z, tile=None):
    uv = None
    if k == 'Plaque':
        # 8 cols x 16 rows atlas (bottom 4 rows = 32 plaques, 512 x 128 px each).
        # Symmetric 2% horizontal / 4% vertical UV inset keeps borders & padded text crisp.
        col, row = tile % 8, 12 + tile // 8
        uv = [((col + .02 + .96 * s) / 8, (row + .04 + .92 * t) / 16)
              for s, t in [(1, 1), (1, 0), (0, 0), (0, 1)]]
    elif tile is not None:
        # Both Glass (T_Mainland 4096x2048) and Interior (M_Dining T_Frontage 4096x2048) use 8x4 grids.
        cols, rows = 8, 4
        uv = [((tile % cols + .01 + .98 * s) / cols, (tile // cols + .01 + .98 * t) / rows)
              for s, t in [(1, 1), (1, 0), (0, 0), (0, 1)]]
    face(k, [(x, y, z), (x, y, Z), (X, y, Z), (X, y, z)], uv)


def box(k, x, X, y, Y, z, Z):
    # Decorative trim, omit the back against the wall.
    panel(k, x, X, Y, z, Z)
    face(k, [(x, y, z), (x, y, Z), (x, Y, Z), (x, Y, z)])
    face(k, [(X, Y, z), (X, Y, Z), (X, y, Z), (X, y, z)])
    face(k, [(x, Y, Z), (x, y, Z), (X, y, Z), (X, Y, Z)])
    face(k, [(x, y, z), (x, Y, z), (X, Y, z), (X, y, z)])


def rod(k, x, y, z, X, Y, Z, w):
    a = np.array([x, y, z])
    b = np.array([X, Y, Z])
    d = b - a
    v = np.cross(d, [0, 0, 1])
    if np.linalg.norm(v) < 1e-6:
        v = np.array([1., 0., 0.])
    v = v * w / np.linalg.norm(v)
    q = np.cross(v, d) / np.linalg.norm(d)
    for p, r in [(v, q), (q, -v), (-v, -q), (-q, v)]:
        face(k, [a + p, b + p, b + r, a + r])


def arch(x, w, z, rise, segs=13):
    def pt(t, dr, y):
        return (x + (w + dr) * math.cos(t), y, z + (rise + dr) * math.sin(t))
    mid = segs // 2
    for i in range(segs):
        p, q = (i + .025) * math.pi / segs, (i + .975) * math.pi / segs
        y = .49 if i == mid else .428
        k = 'Lime' if i == mid else ['Russet', 'Oxide', 'Oxide'][i % 3]
        face(k, [pt(p, 0, y), pt(q, 0, y), pt(q, .235, y), pt(p, .235, y)])
        face('Umber', [pt(p, 0, .15), pt(q, 0, .15), pt(q, 0, y), pt(p, 0, y)])
        face('Oxide', [pt(p, .235, y), pt(q, .235, y), pt(q, .235, .12), pt(p, .235, .12)])
        face('Shadow', [(x, .172, z), pt(p, 0, .172), pt(q, 0, .172)])
    stats['arches'] += 1


def window(center, width, z, h, arched, style, segs=13):
    x = center - width / 2
    X = x + width
    Z = z + h
    panel('Shadow', x - .09, X + .09, .132, z - .06, Z + .05)
    panel('Glass', x, X, .16, z, Z, pick_room_tile(0.50))
    metal = 'Pearl' if style == 'loft' else 'Steel'
    for s in (x, X):
        box('Umber', s - .055, s + .055, .133, .34, z, Z)
    for t in np.linspace(x, X, 5):
        panel(metal, t - .023, t + .023, .23, z, Z)
    for t in (z + .05, z + h * .43, z + h * .76, Z - .03):
        panel(metal, x, X, .232, t - .026, t + .026)
    box(metal, center - .044, center + .044, .24, .32, z, Z)
    box('Lime', x - .21, X + .21, .09, .46, z - .145, z + .008)
    panel('Shadow', x - .12, X + .12, .108, z - .225, z - .145)
    if arched:
        arch(center, width / 2 + .06, Z, .285, segs=segs)
    else:
        box('Oxide' if style != 'steel' else 'Lime', x - .16, X + .16, .085, .355, Z, Z + .13)
    stats['windows'] += 1


def canopy(x, X, y, z, drop, depth, color):
    Y = y + depth
    face(color, [(x, y, z), (x, Y, z - drop), (X, Y, z - drop), (X, y, z)])
    box(color, x, X, Y - .06, Y, z - drop - .18, z - drop + .016)
    panel('Brass', x, X, Y + .012, z - drop - .168, z - drop - .145)
    for t in (x + .045, X - .045):
        rod('Steel', t, y, z, t, Y, z - drop, .033)
        rod('Steel', t, y, z + .85, t, Y - .07, z - drop, .023)
        face(color, [(t, y, z), (t, Y, z - drop), (t, y, z - drop)])
    stats['canopies'] += 1


def entry(x, X, z, number, i, opt):
    # Street-level glazing, recessed display, independent brass pull and kick plate.
    y = .67
    use_listings = opt.get('listings', False)
    canopy_color = opt.get('canopy_color', 'Steel')
    plaques = opt.get('plaques', {})
    bay_w = X - x
    if use_listings or i in (1, 4, 8, 12, 16, 20):
        # Pick from the 16 warm + 8 cool interior tiles with no adjacent repeat
        shop_tile = (i * 5 + number % 7) % 16 if (i % 3 != 2) else 16 + (i * 3 + number) % 8
        panel('Glass', x, X, y, z + .08, z + 3.06, shop_tile)
        if use_listings and i in (0, 2, 4, 6):
            # Framed property listings behind the glass.
            for col in range(4):
                for row in range(2):
                    a = x + .23 + col * bay_w * .235
                    h = z + 1.15 + row * .53
                    panel('Brass', a, a + .5, y + .028, h, h + .45)
                    panel('Glass', a + .02, a + .48, y + .035, h + .08, h + .43, (row * 5 + col * 3 + i) % 16)
                    panel('Lime', a + .02, a + .48, y + .04, h + .02, h + .075)
    else:
        panel('Interior', x, X, y, z + .08, z + 3.06, 16 + (i + number) % 8)
    for s in np.linspace(x, X, 5):
        box('Steel', s - .047, s + .047, y, y + .155, z, z + 3.33)
    for h in (0, .36, 2.31, 3.05):
        box('Steel', x, X, y, y + .145, z + h, z + h + .072)
    box('Umber', x, X, y, y + .06, z, z + .34)
    for h in (2.48, 2.66, 2.84):
        panel('Brass', x, X, y + .08, z + h, z + h + .018)
    if i % 2:
        q = x + bay_w * .25
        panel('Glass', x + .05, q - .05, y + .05, z + .12, z + 2.29, 16 + (i % 8))
        box('Brass', q - .16, q - .13, y + .08, y + .21, z + .72, z + 1.52)
    else:
        for frac in (.26, .72):
            s = x + frac * bay_w
            box('Walnut', s - .51, s + .51, y + .06, y + .45, z + .71, z + .79)
            box('Steel', s - .055, s + .055, y + .18, y + .255, z, z + .71)
            rod('Steel', s, y + .28, z + 3.02, s, y + .28, z + 1.99, .012)
            box('Glow', s - .086, s + .086, y + .21, y + .35, z + 1.83, z + 1.99)
    box('Steel', x, X, y, y + .16, z + 3.08, z + 3.54)
    if canopy_color == 'Wine':
        canopy(x + .04, X - .04, y + .2, z + 3.11, .57, 1.32, 'Wine')
    else:
        canopy(x + .02, X - .02, y + .19, z + 3.11, .18, 1.41, 'Steel')
    if i in plaques:
        # Generous horizontal inset keeps plaque lettering cleanly inside canopy stays from oblique views.
        inset = min(.26, bay_w * .085)
        panel('Plaque', x + inset, X - inset, y + .19, z + 3.11, z + 3.52, plaques[i])
        stats['street_plaques'] += 1
    stats['street_bays'] += 1


def patio_entry(x, X, z, number, i, opt):
    # Recessed heritage storefront behind existing patio parasols (1168 Hamilton · The Flying Pig).
    # Keeps all ground-level geometry <= 0.42 m from wall (strictly behind parasols at d=0.49..3.11 m),
    # and mounts prominent dark heritage frieze plaques above the parasol line (dz=3.56..4.02 m).
    y = .28
    bay_w = X - x
    plaques = opt.get('plaques', {})
    if i % 2 == 0:
        panel('Interior', x, X, y, z + .08, z + 3.06, 16 + (i * 3 + 2) % 8)
    else:
        panel('Glass', x, X, y, z + .08, z + 3.06, (i * 5 + 3) % 16)
    for s in np.linspace(x, X, 5):
        box('Steel', s - .042, s + .042, y, y + .12, z, z + 3.35)
    for h in (0, .36, 2.31, 3.05):
        box('Steel', x, X, y, y + .11, z + h, z + h + .07)
    box('Umber', x, X, y, y + .05, z, z + .34)
    for h in (2.52, 2.74):
        panel('Brass', x, X, y + .07, z + h, z + h + .018)
    # Continuous dark steel signboard frieze above parasol tops
    box('Steel', x, X, y - .04, y + .14, z + 3.38, z + 3.92)
    panel('Brass', x, X, y + .148, z + 3.40, z + 3.425)
    if i in plaques:
        inset = min(.22, bay_w * .07)
        panel('Plaque', x + inset, X - inset, y + .16, z + 3.45, z + 3.89, plaques[i])
        stats['street_plaques'] += 1
    stats['street_bays'] += 1


def measure_dock(A_pt, u_vec, n_vec, L):
    def strip(pts, dmax=7.5):
        rel = pts[:, :2] - A_pt
        f = rel @ u_vec
        d = rel @ n_vec
        m = (f >= -0.3) & (f <= L + 0.3) & (d >= -0.1) & (d <= dmax)
        return d[m], pts[m, 2]
    ad, az = strip(awn_v, 6.5)
    dd, _ = strip(dock_v, 6.5)
    pd, _ = strip(paint_v, 11.0)
    awn_out = float(np.percentile(ad, 97)) if len(ad) else 4.9
    awn_in = float(np.percentile(ad, 8)) if len(ad) else 1.8
    awn_zmax = float(az.max()) if len(az) else -99.0
    dock_out = float(np.percentile(dd, 97)) if len(dd) else awn_out - 0.1
    paint_min = float(pd.min()) if len(pd) else 9.0
    # Clamp outer canopy rim strictly behind painted lane / parking edge.
    edge = min(awn_out, paint_min - 0.65)
    return dict(edge=edge, awn_in=max(0.55, awn_in), awn_zmax=awn_zmax,
                dock_out=min(dock_out, edge - 0.05))


def block(num, start, end, cols, style, mode, opt):
    global A, ux, uy
    A = np.array(start, dtype=float)
    B = np.array(end, dtype=float)
    L = float(np.linalg.norm(B - A))
    ux, uy = (B - A) / L
    u_vec = np.array([ux, uy])
    n_vec = np.array([uy, -ux])
    rec = buildings[num]
    roof = rec['base_z_m'] + rec['height_m']
    near = (A + B) * .5

    # Verify outward normal points away from building footprint centroid (UE LH outward winding).
    ring = np.array(rec['rings'][0], dtype=float)
    centroid = ring[:-1].mean(axis=0) if np.allclose(ring[0], ring[-1]) else ring.mean(axis=0)
    assert (near - centroid) @ n_vec > 0, f'Inward normal on building {num} edge {start}->{end}'

    z0 = zground(near)
    first = max(zground(A), zground(B), z0) + 5.16

    dock_info = None
    legacy_dock = opt.get('legacy_dock', False)
    if mode == 'dock' and not legacy_dock:
        dock_info = measure_dock(A, u_vec, n_vec, L)
        if dock_info['awn_zmax'] > first - 0.55:
            first = dock_info['awn_zmax'] + 0.55

    avail = roof - first - .45
    if avail < 1.8:
        count = 0
        pitch = 0.0
    else:
        count = max(1, round((roof - first - .42) / 3.48))
        pitch = avail / count
    w = L / cols
    is_legacy = num in (24775709, 24775710) or legacy_dock
    arch_segs = 17 if is_legacy else 11

    # Layered parapet coping and corbel course
    for dz, depth, h, k in [(-.52, .36, .17, 'Oxide'), (-.31, .47, .11, 'Lime'),
                            (-.18, .56, .23, 'Umber'), (.04, .62, .16, 'Lime')]:
        box(k, 0, L, .10, depth, roof + dz, roof + dz + h)
    corbel_step = .61 if is_legacy else .86
    for t in np.arange(.32, L - .15, corbel_step):
        box('Oxide', t - .1, t + .1, .18, .43, roof - .72, roof - .48)
    if first - .52 < roof - .75:
        box('Lime', 0, L, .07, .45, first - .52, first - .29)
        box('Umber', 0, L, .07, .43, first - .28, first - .195)
    for j in range(cols + 1):
        s = min(max(w * j, .19), L - .19)
        if j % 2 == 0 or j == cols:
            if first - .22 < roof - .60:
                box('Brick', s - .18, s + .18, .055, .382, first - .22, roof - .48)
            box('Lime', s - .255, s + .255, .082, .46, roof - .96, roof - .76)

    for i in range(cols):
        s = w * (i + .5)
        for row in range(count):
            arched = style == 'arches' or (style == 'brew' and row == count - 1)
            width = min(3.15, w * (.73 if style == 'steel' else .63))
            wh = min(2.56, pitch - (1.13 if arched else .82))
            if wh > 0.75:
                wz = first + pitch * row
                if count == 1 and pitch > 3.6:
                    wz += 0.30 * (pitch - wh - (0.35 if arched else 0.15))
                window(s, width, wz, wh, arched, style, segs=arch_segs)

        z = zground(A + u_vec * s) + .18
        if mode == 'street':
            entry(i * w + .04, (i + 1) * w - .04, z, num, i, opt)
            continue
        if mode == 'patio':
            patio_entry(i * w + .04, (i + 1) * w - .04, z, num, i, opt)
            continue

        # Raised loading dock kit: exact Drive10B offsets on legacy walls,
        # auto-measured awning/dock offsets on new Mainland 1000 & Hamilton walls.
        if legacy_dock:
            fascia_in, fascia_out = 5.33, 5.71
            rod_out = 5.78
            glow_y = 5.73
            string_y = 5.34
            soffit_in, soffit_out = 2.08, 5.51
            planter_in, planter_out = 4.37, 4.76
            slat_step, n_bulbs, bulb_sides, n_leaves = .28, 7, 6, 24
        else:
            edge = dock_info['edge']
            fascia_in, fascia_out = edge - .20, edge + .16
            rod_out = edge + .20
            glow_y = edge + .18
            string_y = edge - .18
            soffit_in = min(dock_info['awn_in'] + .12, edge - 1.45)
            soffit_out = edge - .02
            d_out = dock_info['dock_out']
            planter_in, planter_out = max(1.65, d_out - 1.00), max(2.04, d_out - .61)
            slat_step, n_bulbs, bulb_sides, n_leaves = .42, 5, 4, 14

        rod_top_z = min(roof - .85, z + 5.66)
        for q in (s - .32 * w, s + .32 * w):
            rod('Steel', q, .34, rod_top_z, q, rod_out, z + 3.61, .033)
            box('Steel', q - .083, q + .083, .22, .44, rod_top_z - .16, rod_top_z + .13)
        box('Steel', s - w * .5, s + w * .5, fascia_in, fascia_out, z + 3.33, z + 3.51)
        panel('Glow', s - w * .43, s + w * .43, glow_y, z + 3.365, z + 3.39)
        for t in np.arange(s - w * .5 + .14, s + w * .5, slat_step):
            box('Walnut', t - .05, t + .05, soffit_in, soffit_out, z + 3.25, z + 3.305)

        # Suspended string lighting and planters, strictly behind the curb.
        for j in range(n_bulbs):
            t = s - w * .5 + (j + .5) * w / n_bulbs
            h = z + 3.07 - .235 * math.sin(math.pi * (j + .5) / n_bulbs)
            rod('Steel', t, string_y, z + 3.32, t, string_y, h, .011)
            box('Steel', t - .026, t + .026, string_y - .028, string_y + .03, h - .02, h + .02)
            for l in range(bulb_sides):
                p = l * 2 * math.pi / bulb_sides
                q_ang = p + 2 * math.pi / bulb_sides
                r_pt = (t + .055 * math.cos(p), string_y + .055 * math.sin(p), h - .059)
                b_pt = (t + .055 * math.cos(q_ang), string_y + .055 * math.sin(q_ang), h - .059)
                face('Glow', [r_pt, b_pt, (t, string_y, h + .003)])
                face('Glow', [b_pt, r_pt, (t, string_y, h - .113)])

        if i % 3 != 1 and w >= 2.2:
            pw = min(.72, w * .30)
            box('Walnut', s - pw, s + pw, planter_in, planter_out, z + .66, z + 1.04)
            box('Steel', s - pw - .04, s + pw + .04, planter_in - .05, planter_out + .04, z + 1.03, z + 1.1)
            leaf_y = planter_in + .29
            for _ in range(n_leaves):
                p = s + rng.uniform(-(pw - .07), pw - .07)
                h = z + rng.uniform(1.23, 1.61)
                face('Leaf', [(p - .08, leaf_y, z + 1.08),
                              (p + rng.uniform(-.23, .23), leaf_y + .07, h),
                              (p + .08, leaf_y - .02, z + 1.08)])
            stats['planters'] += 1
    stats['walls'] += 1


for args in spec:
    block(*args)

# Cap ALL 60 glowing dock sign boxes across Mainland 1100, Mainland 1000,
# Hamilton 1100, and Hamilton 1000 with dark steel bezels and padded heritage plaques.
MAINLAND_1100_SIGNS = [
    P_EYEWEAR, P_MAINLAND, P_DINING, P_THE_DOCK, P_GALLERY, P_MISTER, P_RAYS,
    P_ROSALIA, P_OSTERIA, P_KITCHEN, P_BREWING, P_PUBLIC_HOUSE, P_MAINLAND, P_YALETOWN,
]
MAINLAND_1000_SIGNS = [
    P_EARLS, P_DINING, P_EARLS, P_DOVETAIL, P_KITCHEN, P_MAINLAND, P_DINING,
    P_GALLERY, P_THE_GREEK, P_BANTER_ROOM, P_THE_DOCK, P_WEST_OAK, P_TACOFINO,
    P_THE_KEG, P_1000_MAINLAND,
]
HAMILTON_1100_SIGNS = [
    P_HAPA_IZAKAYA, P_KITCHEN, P_HAMILTON, P_GALLERY, P_THE_DOCK, P_YALETOWN,
    P_HAMILTON, P_DINING, P_GALLERY, P_HAMILTON, P_THE_DOCK, P_KITCHEN,
    P_ELISA, P_DINING, P_ELISA, P_YALETOWN,
]
HAMILTON_1000_SIGNS = [
    P_BLUE_WATER, P_DINING, P_BLUE_WATER, P_HAMILTON, P_GALLERY, P_THE_DOCK,
    P_HAMILTON, P_YALETOWN, P_GALLERY, P_1038_HAMILTON, P_THE_PARLOUR, P_KITCHEN,
    P_THE_PARLOUR, P_HAMILTON, P_YALETOWN,
]

dock_sign_groups = defaultdict(list)
for key in ['SignWarm', 'SignAccent']:
    m = data['meshes'][key]
    for a, b, c in np.array(m['v'])[np.array(m['t'])] / 100.0:
        if np.linalg.norm(a[:2] - b[:2]) > .01 or b[2] - a[2] < .4:
            continue
        edge = c[:2] - a[:2]
        L = float(np.linalg.norm(edge))
        if not (2.65 < L < 2.75 and edge[0] < 0):
            continue
        mid = (a[:2] + c[:2]) * .5
        along = float((mid[0] - mid[1]) * .707107)
        across = float((mid[0] + mid[1]) * .707107)
        if -7.5 < across < -3.5 and 25 < along < 160:
            dock_sign_groups['M1100'].append((along, a, b, c, edge, L))
        elif -7.5 < across < -4.5 and 165 < along < 312:
            dock_sign_groups['M1000'].append((along, a, b, c, edge, L))
        elif -66 < across < -59 and 10 < along < 165:
            dock_sign_groups['H1100'].append((along, a, b, c, edge, L))
        elif -66 < across < -59 and 165 < along < 315:
            dock_sign_groups['H1000'].append((along, a, b, c, edge, L))

sign_tables = {
    'M1100': MAINLAND_1100_SIGNS,
    'M1000': MAINLAND_1000_SIGNS,
    'H1100': HAMILTON_1100_SIGNS,
    'H1000': HAMILTON_1000_SIGNS,
}
for grp, items in dock_sign_groups.items():
    items.sort(key=lambda x: x[0])
    table = sign_tables[grp]
    for idx, (_, a, b, c, edge, L) in enumerate(items):
        A = a[:2]
        ux, uy = edge / L
        plaque_idx = table[idx % len(table)]
        box('Steel', -.04, L + .04, -.02, .045, a[2] - .03, b[2] + .03)
        panel('Plaque', -.018, L + .018, .061, a[2] - .008, b[2] + .008, plaque_idx)
        stats['dock_signs'] += 1

# Remove overlapping Drive09B generic overlays within EVERY measured wall strip across all 4 blocks.
front = read(src / 'fronts09.json')
patch = {}
all_pts = np.array([p for entry_spec in spec for p in (entry_spec[1], entry_spec[2])])
bb_min = all_pts.min(axis=0) - 6.0
bb_max = all_pts.max(axis=0) + 6.0

# Precompute wall strip basis vectors for fast vectorized suppression.
strips = []
for _, a_pt, b_pt, _, _, _, _ in spec:
    a_v = np.array(a_pt, dtype=float)
    diff = np.array(b_pt, dtype=float) - a_v
    L = float(np.linalg.norm(diff))
    u = diff / L
    strips.append((a_v, u, np.array([u[1], -u[0]]), L))

for key, m in front['meshes'].items():
    if key == 'Dining':
        continue
    vs = np.array(m['v']).reshape(-1, 4, 3)
    mid = vs.mean(axis=1) / 100.0
    in_bb = ((mid[:, 0] >= bb_min[0]) & (mid[:, 0] <= bb_max[0]) &
             (mid[:, 1] >= bb_min[1]) & (mid[:, 1] <= bb_max[1]))
    if not in_bb.any():
        continue
    keep = np.ones(len(mid), bool)
    for a_v, u, n, L in strips:
        points = mid[:, :2] - a_v
        f = points @ u
        d = points @ n
        keep &= ~((f > -.08) & (f < L + .08) & (d > -.08) & (d < 2.25))
    if keep.all():
        continue
    stats['removed_panels'] += int(sum(~keep))
    t = np.arange(int(keep.sum()) * 4).reshape(-1, 4)
    patch[key] = dict(
        v=vs[keep].reshape(-1, 3).tolist(),
        t=t[:, [0, 1, 2, 0, 2, 3]].reshape(-1, 3).tolist(),
        uv=np.array(m['uv']).reshape(-1, 4, 2)[keep].reshape(-1, 2).tolist() if m['uv'] else []
    )

# Geometry integrity & drivable lane clearance validation
lanes = read(here.parents[1] / 'Content/Yaletown/Data/downtown.json')['lanes']
lane_pts = []
for ln in lanes:
    pts = np.array(ln['pts'])[:, :2] / 100.0
    for p0, p1 in zip(pts, pts[1:]):
        steps = max(2, int(np.linalg.norm(p1 - p0) * 2) + 1)
        for frac in np.linspace(0.0, 1.0, steps):
            lane_pts.append(p0 * (1.0 - frac) + p1 * frac)
lane_tree = cKDTree(np.array(lane_pts))

min_lane_clearance = 999.0
for k, m in out.items():
    v = np.array(m['v'])
    tri = v[np.array(m['t'])]
    assert np.isfinite(v).all() and (not m['uv'] or len(m['uv']) == len(v))
    if m['uv']:
        uv_arr = np.array(m['uv'])
        assert np.isfinite(uv_arr).all() and uv_arr.min() >= 0.0 and uv_arr.max() <= 1.0, k
    assert np.min(np.linalg.norm(np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]), axis=1)) > .01, k
    d_lane, _ = lane_tree.query(v[:, :2] / 100.0)
    min_lane_clearance = min(min_lane_clearance, float(d_lane.min()))
    stats['triangles'] += len(tri)

assert min_lane_clearance >= 3.8, f'Drivable lane encroachment: min_lane_clearance={min_lane_clearance:.2f}m'
stats['patched_meshes'] = len(patch)
stats['min_lane_clearance_cm'] = int(round(min_lane_clearance * 100))

print(stats, sorted(patch))
(here / 'mainland.json').write_text(
    json.dumps(dict(patch=patch, meshes=out, stats=stats), allow_nan=False, separators=(',', ':'))
)


