"""One identity per downtown building: age, type, wall, colours, windows, floor height, roof and neighbours. See CONTRACT.md.
Run: uv run --no-project --with numpy --with scipy --with "shapely>=2.1" --with pillow python Tools/Gfx/variety/identities.py
Reads shells.json, footprints.json, district.json and city_buildings.json (fetch_city.py). Writes buildings47.json and Saved/Gfx/variety/identity_*.png
"""
import json, math, random, re
from collections import Counter, defaultdict
from pathlib import Path
import numpy as np, shapely as sh
from scipy.spatial import cKDTree
HERE = Path(__file__).resolve().parent; ROOT = HERE.parents[2]; DT = ROOT / 'Tools/Downtown'; YT = ROOT / 'Tools/Yaletown'; PICS = ROOT / 'Saved/Gfx/variety'
load = lambda p: json.loads(Path(p).read_text(encoding='utf8'))
TYPES = ['brick_warehouse', 'edwardian_commercial', 'stone_bank', 'wood_house', 'brick_walkup', 'midcentury_slab', 'concrete_office', 'mirrored_office',
         'green_glass_condo', 'slim_modern_condo', 'retail_box', 'brick_loft', 'civic', 'parkade']
WARE, EDW, BANK, HOUSE, WALKUP, SLAB, OFFICE, MIRROR, GREEN, SLIM, RETAIL, LOFT, CIVIC, PARK = range(14)
# sRGB. The shader multiplies these with a light grey texture, so they are a little brighter than the finished wall.
TINTS = dict(oxblood=(.58, .33, .28), red_brick=(.68, .39, .31), salmon=(.75, .51, .41), rust=(.70, .45, .30), plum=(.53, .37, .36),
             umber=(.53, .41, .33), tobacco=(.61, .47, .37), mocha=(.65, .54, .45), buff=(.80, .70, .54), straw=(.85, .78, .62), cream=(.88, .83, .71),
             white=(.90, .89, .86), ivory=(.88, .84, .77), sage=(.67, .73, .64), duck_egg=(.70, .78, .76), slate_blue=(.56, .63, .70), dusty_rose=(.78, .65, .60), mustard=(.77, .67, .45), charcoal=(.40, .41, .43),
             sandstone=(.77, .70, .59), limestone=(.82, .80, .74), granite=(.63, .63, .62), greystone=(.72, .71, .68),
             warm_concrete=(.74, .71, .66), grey_concrete=(.68, .69, .69), pale_concrete=(.81, .81, .79), dark_concrete=(.56, .56, .55), taupe=(.65, .59, .53),
             beige=(.82, .76, .66), peach=(.86, .75, .65), pale_green=(.76, .81, .72), pale_blue=(.74, .80, .83), lemon=(.88, .85, .70),
             navy=(.42, .49, .57), forest=(.43, .52, .45), barn_red=(.60, .37, .32),
             graphite=(.40, .41, .43), bronze=(.48, .42, .36), zinc=(.55, .58, .60), silver=(.76, .78, .79), champagne=(.78, .74, .66),
             sea_green=(.56, .71, .66), blue_green=(.52, .68, .71), steel_blue=(.52, .62, .71), smoke=(.48, .52, .55), aqua=(.68, .80, .79), bronze_glass=(.57, .52, .45))
WALL_TINTS = {0: 'oxblood red_brick salmon rust plum', 1: 'umber tobacco mocha plum', 2: 'buff straw cream sandstone', 3: 'white ivory sage duck_egg slate_blue dusty_rose mustard charcoal cream',
              4: 'sandstone limestone granite greystone', 5: 'ivory cream white sandstone duck_egg', 6: 'white sage aqua mustard slate_blue ivory',
              7: 'warm_concrete grey_concrete pale_concrete dark_concrete taupe white', 8: 'warm_concrete greystone taupe sandstone beige', 9: 'grey_concrete dark_concrete warm_concrete pale_concrete',
              10: 'beige peach white pale_green pale_blue lemon ivory cream dusty_rose', 11: 'white cream pale_blue sage slate_blue navy forest barn_red lemon mustard dusty_rose taupe',
              12: 'graphite bronze zinc navy', 13: 'silver champagne white zinc', 14: 'sea_green blue_green steel_blue aqua bronze_glass', 15: 'sea_green blue_green steel_blue smoke aqua bronze_glass'}
WALL_TINTS = {k: v.split() for k, v in WALL_TINTS.items()}
GLASS = dict(clear=(.62, .70, .72), green=(.50, .68, .61), blue=(.48, .62, .74), dark=(.27, .31, .35), bronze=(.46, .39, .31), teal=(.42, .61, .64), pale=(.72, .80, .81))
TRIMS = dict(cream=(.88, .83, .71), white=(.92, .91, .88), black=(.20, .20, .21), dark_green=(.22, .36, .29), oxblood=(.45, .20, .18), bronze=(.40, .33, .27), stone=(.76, .72, .64), grey=(.60, .61, .61),
             silver=(.78, .80, .81), copper_green=(.45, .66, .57), navy=(.22, .29, .40), cn_red=(.72, .16, .13), cn_green=(.12, .45, .33), cn_gold=(.80, .60, .22))
W = lambda s: {int(k) if k.isdigit() else k: float(v) for k, v in (p.split(":") for p in s.split())}
# type: walls, windows, floor height, ground floor, bay width, glass, trim, low roofs
STYLE = {
    WARE: ('0:5 1:4 2:1.5 3:1', '2:6 0:3 1:1', (3.9, 4.6), (4.4, 5.2), (3.6, 5.0), 'clear dark', 'cream black dark_green stone', 'parapet:4 cornice:3 stair_box:2 roof_deck:1'),
    EDW: ('0:3 1:2 2:3 3:3 4:1.5 5:2.5', '0:4 1:5 3:1', (3.5, 4.2), (4.2, 5.0), (2.6, 3.6), 'clear dark', 'cream oxblood dark_green black stone white', 'cornice:4 deep_cornice:4 parapet:2 stair_box:1'),
    BANK: ('4:6 5:3 2:1', '1:5 0:3', (3.8, 4.4), (5.0, 6.0), (3.0, 4.2), 'dark clear', 'stone bronze cream copper_green', 'deep_cornice:5 cornice:3 parapet:1'),
    HOUSE: ('11:9 10:1.5', '10:1', (2.7, 3.0), (2.9, 3.2), (2.4, 3.4), 'clear pale', 'white cream dark_green oxblood navy', 'gable:6 hip:4'),
    WALKUP: ('0:3 1:2.5 2:3 10:4 3:1.5 8:1', '1:3 3:5 5:2', (2.75, 3.1), (3.0, 3.5), (2.6, 3.6), 'clear dark', 'cream white dark_green stone oxblood', 'parapet:5 cornice:3 stair_box:3 roof_deck:1'),
    SLAB: ('7:4 8:2.5 9:2 10:3 2:1 6:.8', '4:3 5:4 6:4', (2.65, 2.85), (3.2, 4.2), (3.2, 4.8), 'clear dark bronze', 'white cream grey bronze', 'stair_box:5 flat_mech:4 parapet:2 roof_deck:1'),
    OFFICE: ('7:4 8:3 9:3 4:1 14:1.5 13:1', '7:6 4:3 9:2', (3.55, 3.9), (4.8, 6.0), (3.0, 4.6), 'dark bronze blue', 'grey bronze white black', 'flat_mech:6 parapet:2 stair_box:2'),
    MIRROR: ('15:6 14:2.5 12:1', '8:1', (3.8, 4.0), (5.0, 6.5), (1.5, 2.2), 'blue dark teal bronze', 'silver black bronze grey', 'flat_mech:4 parapet:2 roof_garden:1'),
    GREEN: ('15:3 14:3 7:3 13:1', '8:3 6:5 5:2', (2.75, 2.95), (4.2, 5.4), (2.8, 4.0), 'green teal pale blue', 'white silver grey', 'flat_mech:3 roof_garden:2 stair_box:2 roof_deck:2'),
    SLIM: ('13:3 12:2.5 15:2 7:3 14:1', '9:4 6:4 8:3', (2.9, 3.1), (4.5, 5.6), (2.2, 3.6), 'pale blue clear dark', 'white black silver bronze', 'roof_garden:3 roof_deck:2 flat_mech:2 parapet:1'),
    RETAIL: ('3:3 6:2 10:2 13:2 12:1.5 7:1.5 0:1 2:1', '3:3 4:3 9:2 8:2', (3.8, 4.4), (4.4, 5.2), (3.4, 5.4), 'clear dark pale', 'black white silver bronze oxblood dark_green', 'parapet:5 flat_mech:3 roof_deck:1'),
    LOFT: ('0:5 1:4 2:2 3:1', '2:6 5:2 1:1', (3.2, 3.7), (4.2, 5.0), (3.4, 4.8), 'clear dark green', 'black dark_green bronze cream', 'parapet:3 roof_deck:3 stair_box:3 roof_garden:1 cornice:1'),
    CIVIC: ('4:3 9:2 13:2 7:2 15:1', '9:4 7:3 8:3', (4.4, 5.2), (5.4, 6.8), (4.0, 6.0), 'clear dark teal', 'stone white silver', 'flat_mech:3 roof_garden:2 parapet:2'),
    PARK: ('7:3 9:4 8:2', '11:1', (3.0, 3.2), (3.4, 4.2), (6.0, 7.6), 'dark', 'grey black white', 'parapet:4 stair_box:4')}
STYLE = {k: (W(v[0]), W(v[1]), *v[2:5], v[5].split(), v[6].split(), W(v[7])) for k, v in STYLE.items()}
# tops for buildings over 30 m
TOPS = {BANK: 'copper_hip:4 deep_cornice:4 stepped:2 mech_crown:1', EDW: 'deep_cornice:4 cornice:3 copper_hip:1 stepped:1', WARE: 'parapet:3 cornice:3 stair_box:2 deep_cornice:1', LOFT: 'parapet:2 roof_deck:2 stair_box:3 stepped:2 mech_crown:1',
        WALKUP: 'parapet:3 stair_box:3 cornice:2 roof_deck:1', SLAB: 'flat_mech:5 stair_box:4 parapet:2 roof_deck:2 mech_crown:2 curved:.6 roof_garden:1', OFFICE: 'flat_mech:4 mech_crown:4 stepped:2 lit_crown:1.5 parapet:1 slanted:.7',
        MIRROR: 'mech_crown:3 slanted:3 lit_crown:3 flat_mech:2 stepped:2 curved:1.5 copper_hip:.3', GREEN: 'stepped:4 lit_crown:2 mech_crown:3 curved:2 slanted:1.5 roof_garden:2 flat_mech:2 copper_hip:.5',
        SLIM: 'slanted:3 stepped:2.5 lit_crown:2.5 curved:2 roof_garden:2.5 mech_crown:2 flat_mech:1', RETAIL: 'flat_mech:3 mech_crown:2 parapet:2', CIVIC: 'flat_mech:2 curved:1 mech_crown:2 stepped:1 roof_garden:1', PARK: 'stair_box:2 parapet:2', HOUSE: 'gable:1'}
TOPS = {k: W(v) for k, v in TOPS.items()}


def lab(c):
    c = np.asarray(c, float); c = np.where(c > .04045, ((c + .055) / 1.055) ** 2.4, c / 12.92)
    x = np.array([[.4124, .3576, .1805], [.2126, .7152, .0722], [.0193, .1192, .9505]]) @ c / [.9505, 1, 1.089]; f = np.where(x > .008856, np.cbrt(x), 7.787 * x + 16 / 116)
    return np.array([116 * f[1] - 16, 500 * (f[0] - f[1]), 200 * (f[1] - f[2])])


LAB = {k: lab(v) for k, v in TINTS.items()}; SIMILAR = 13.0
DIST = {(a, b): float(np.linalg.norm(LAB[a] - LAB[b])) for a in TINTS for b in TINTS}


def pick(rng, w): return rng.choices(list(w), list(w.values()))[0]


def read_floors(shells):
    """Wall floor and old material of each shell, from the boxes that build.py made."""
    ext = load(DT / 'district.json')['extension']; key = defaultdict(list)
    for kind in ('Stone', 'Slate'):
        v = np.asarray(ext[kind]['v']); t = np.asarray(ext[kind]['t'])
        for i in np.where((t[:-1, 0] == t[1:, 0]) & (t[:-1, 2] == t[1:, 1]))[0]:
            a, b = v[t[i, 0]], v[t[i, 1]]
            if abs(a[:2] - b[:2]).sum() < 1: key[round(a[0] / 20), round(a[1] / 20)].append((a[2] / 100, b[2] / 100, kind))
    floor, old = [], []
    for s in shells:
        hit = [z for x, y in s['outline'][:-1] for i in (-1, 0, 1) for j in (-1, 0, 1) for z in key[round(x * 5) + i, round(y * 5) + j] if abs(z[1] - s['roof']) < .1]
        assert hit, s['id']; best = Counter((h[0], h[2]) for h in hit).most_common(1)[0][0]; floor.append(best[0]); old.append(best[1])
    return np.array(floor), old


def roads():
    """(name, line in metres) of every drivable street, the protected core included."""
    out = [(r['street'], sh.LineString(np.asarray(r['pts'])[:, :2] / 100)) for r in load(DT / 'routes.json') if len(r['pts']) > 1]
    return out + [(p['street'] + ' St', sh.LineString(np.asarray(p['xyz'])[:, :2])) for p in load(YT / 'profiles.json')['profiles']]


def main():
    shells = load(DT / 'shells.json'); feet = {r['object_id']: r for r in load(DT / 'Source/footprints.json')}; city = load(HERE / 'city_buildings.json'); lots = city['lots']; n = len(shells)
    polys = np.array([sh.Polygon(s['outline']) for s in shells]); area = sh.area(polys); xy = np.array([p.representative_point().coords[0] for p in polys])
    floor, old = read_floors(shells); ground = floor + 5; roof = np.array([s['roof'] for s in shells]); height = roof - ground; tree = sh.STRtree(polys)
    lot = [feet[s['id']]['land_coordinate'] for s in shells]; zone = [(lots.get(k) or {}).get('zone') or '' for k in lot]; west = [feet[s['id']]['local_area'] == 'West End' for s in shells]
    rd = roads(); streets = defaultdict(list)
    for k, l in rd: streets[k].append(l)
    line = {k: sh.union_all(v) for k, v in streets.items()}

    # ---- heritage list
    lat0 = load(YT / 'network.json')['nodes']['MD']['lonlat']; q = 1 - .00669437999014 * math.sin(math.radians(lat0[1])) ** 2
    ex = math.pi / 180 * 6378137 * math.cos(math.radians(lat0[1])) / math.sqrt(q); sy = math.pi / 180 * 6378137 * (1 - .00669437999014) / q ** 1.5
    hp = sh.points([((h[0] - lat0[0]) * ex, (lat0[1] - h[1]) * sy) for h in city['heritage']]); heritage = np.zeros(n, bool)
    for i, p in enumerate(hp):
        k = tree.nearest(p)
        if polys[k].distance(p) < 8: heritage[k] = True

    # ---- neighbourhood
    def side(k, p):   # signed distance to a straight street, + = right of it when walking to larger x (south-east)
        c = np.vstack([np.asarray(l.coords) for l in sh.get_parts(line[k])]); m = c.mean(0); d = np.linalg.svd(c - m, full_matrices=False)[2][0]; d = d if d[0] > 0 else -d
        return d[0] * (p[:, 1] - m[1]) - d[1] * (p[:, 0] - m[0])
    pts = sh.points(xy); near = {k: sh.distance(polys, line[k]) for k in ('Robson St', 'Granville St', 'Water St', 'E Pender St', 'Davie St', 'Denman St')}
    georgia, burrard, homer, robson_side, howe = (side(k, xy) for k in ('W Georgia St', 'Burrard St', 'Richards St', 'Robson St', 'Howe St')); areas = []
    for b in range(n):
        x, y = xy[b]; z = zone[b]
        if z.startswith('HA-1') or (x > 1130 and -770 < y < -480 and not z.startswith('HA-2')): a = 'chinatown'
        elif z.startswith('HA-2') or near['Water St'][b] < 60 or (x > 1130 and y <= -770): a = 'gastown'
        elif near['Robson St'][b] < 24 and x < 560: a = 'robson'
        elif near['Granville St'][b] < 24 and -520 <= x <= 640: a = 'granville'
        elif georgia[b] < 0 and burrard[b] < 0: a = 'coal'
        elif west[b]: a = 'westend'
        elif x > 700 and y > -480: a = 'other'
        elif robson_side[b] > 0 and howe[b] > 0: a = 'yaletown'
        elif robson_side[b] > 0 and y > -420 and howe[b] <= 0: a = 'yaletown'
        else: a = 'core'
        areas.append(a)

    # ---- years
    year, src = [0] * n, ['near'] * n; notes = Counter(); sites = defaultdict(list)
    for b in range(n): sites[lot[b]].append(b)
    for b in range(n):
        d = lots.get(lot[b]) or {}; ys = {int(k): v for k, v in d.get('years', {}).items() if 1885 <= int(k) <= 2026}
        if not ys: continue
        y = max(ys, key=ys.get)
        if len(ys) > 1:                           # several buildings on the lot: the tower is the newer one, small listed ones the older
            tallest = height[b] >= max(height[c] for c in sites[lot[b]]) - 3
            y = max(ys) if height[b] > 22 and tallest else min(ys) if heritage[b] or height[b] < 13 else y; notes['lots with several years'] += 1
        hint = [int(k) for k in d.get('improved', {}) if int(k) >= 1970]
        if y < 1945 and height[b] > (62 if heritage[b] else 34) and not (heritage[b] and y >= 1908 and height[b] < 115): notes['old year, too tall'] += 1; y = max(hint) if hint else 0
        elif y > 2016 and areas[b] == 'westend' and height[b] < 14 and area[b] < 260: notes['survey older than new building'] += 1; y = 0       # the footprint survey still shows the house
        if y: year[b], src[b] = y, 'city'
    known = np.array([b for b in range(n) if year[b]]); feat = lambda i: np.c_[xy[i] / 130, np.log(height[i]) * 3.2, np.log(area[i]) * 1.1]; kd = cKDTree(feat(known)); rng = random.Random(4747)
    for b in range(n):
        if not year[b]:
            k = [int(known[i]) for i in kd.query(feat([b])[0], k=6)[1]]; k = [c for c in k if not (height[b] > 34 and year[c] < 1945)] or k[:1]; year[b] = year[rng.choice(k[:3])]

    # ---- type
    size = [sum((lots.get(k) or {}).get('years', {}).values()) for k in lot]; kind = []; road_far = sh.distance(polys, sh.union_all([l for _, l in rd]))
    for b in range(n):
        r = random.Random(b * 7919 + 47); y, h, A, a, z = year[b], height[b], area[b], areas[b], zone[b]; homes = z.startswith('RM') or size[b] > (60 if west[b] or a == 'coal' else 170) or (a == 'westend' and not z.startswith(('C-', 'DD'))) or (a == 'coal' and y >= 1993); off = road_far[b]; w = None
        big = A > 7000 and h < 45 and (h < 14 or z in ('BCPED', 'FCCDD', 'CWD', '') or z.startswith('CD-1'))
        big = big or A > 14000 or (A > 2300 and h < 16 and 1950 < y < 1993 and a != 'robson') or (off > 110 and A > 700)     # stadium, piers, terminals, pools, community centres
        if big and not (y < 1931 and west[b]): w = {CIVIC: 1}
        elif off > 60 and A < 260 and h < 10: w = {HOUSE: 1}                    # boathouses and sheds on the water
        elif heritage[b] and y < 1931 and A > 2300 and not west[b] and a not in ('gastown', 'chinatown', 'yaletown'): w = {BANK: 1}
        elif a in ('gastown', 'chinatown') and y >= 1979 and h < 32: w = {LOFT: 4, RETAIL: 1.2 if h < 14 else 0, SLIM: .6, EDW: 1}
        elif y < 1931:
            if a in ('westend', 'coal') or (z.startswith('RM')):
                if A < 330 and h < 15: w = {HOUSE: 1} if y < 1916 or A < 230 else {HOUSE: 1, WALKUP: 1}
                elif h < 7 and not z.startswith('RM'): w = {RETAIL: 2, EDW: 3}
                else: w = {WALKUP: 1}
            elif h > 32 : w = {BANK: 2, EDW: 1} if heritage[b] else {EDW: 1, LOFT: 1}
            elif a == 'gastown': w = {WARE: 5, EDW: 4, LOFT: 2} if A > 420 else {EDW: 5, WARE: 2}
            elif a == 'chinatown': w = {EDW: 6, WALKUP: 1, LOFT: 1.5, RETAIL: .7}
            elif a == 'yaletown' or a == 'other': w = {HOUSE: 1} if A < 200 and h < 12 and y < 1915 else {WARE: 4, LOFT: 3, EDW: 2} if A > 400 else {EDW: 2, LOFT: 1, RETAIL: 1}
            elif h < 8: w = {RETAIL: 2, EDW: 3}
            else: w = {EDW: 5, BANK: 2.5 if heritage[b] and h > 11 else .3, WARE: .7, LOFT: .7}
        elif y < 1948:
            if homes: w = {HOUSE: 1} if A < 230 and h < 12 else {WALKUP: 1}
            else: w = {BANK: 1} if heritage[b] and h > 14 else {EDW: 2, RETAIL: 3, LOFT: 1} if h < 14 else {EDW: 2, BANK: 1, OFFICE: 1.5, LOFT: 1}
        elif y < 1979:
            if homes: w = {WALKUP: 1} if h < 13.5 else {SLAB: 3, WALKUP: 1} if h < 20 else {SLAB: 1}
            else: w = {RETAIL: 1} if h < 11 else {OFFICE: 3, RETAIL: 1.2, SLAB: .5 if h > 18 else 0} if h < 24 else {OFFICE: 5, MIRROR: 1 if y > 1968 else .2, SLAB: 1 if a in ('granville', 'yaletown', 'robson') else 0}
        elif y < 1993:
            if homes: w = {WALKUP: 3, LOFT: 1.5, SLAB: .8} if h < 16 else {SLAB: 2, GREEN: 1.5, LOFT: 1.2} if h < 30 else {SLAB: 2, GREEN: 3} if y < 1988 else {GREEN: 5, SLAB: .8}
            else: w = {RETAIL: 1} if h < 11 else {OFFICE: 2, LOFT: 1, RETAIL: .7, MIRROR: .6} if h < 26 else {MIRROR: 3.5, OFFICE: 3}
        elif y < 2007:
            if homes: w = {LOFT: 2, WALKUP: 1.5, GREEN: .7} if h < 16 else {GREEN: 2, LOFT: 2} if h < 28 else {GREEN: 6, SLIM: 1}
            else: w = {RETAIL: 1} if h < 11 else {LOFT: 2, RETAIL: 1, OFFICE: 1, GREEN: 1} if h < 28 else {MIRROR: 3, GREEN: 2 if a in ('yaletown', 'granville', 'robson') else .7, OFFICE: .6}
        else:
            if homes: w = {SLIM: 3, LOFT: 1.5, GREEN: .5} if h < 24 else {SLIM: 5, GREEN: 1}
            else: w = {RETAIL: 1} if h < 11 else {SLIM: 2, RETAIL: 1, MIRROR: 1.3} if h < 28 and a not in ('robson', 'granville') else {SLIM: 2, RETAIL: 2, LOFT: 1} if h < 28 else {MIRROR: 3, SLIM: 2.2}
        if not homes and 1955 <= y <= 1988 and 800 < A < 5000 and 9 < h < 27 and a in ('core', 'gastown', 'granville', 'yaletown', 'other') and size[b] < 30: w = {**w, PARK: .35 * sum(w.values())}
        if a in ('robson', 'granville') and h < 12 and y > 1930 and not big: w = {RETAIL: 5, LOFT: .7}
        kind.append(pick(r, w))

    # ---- walls: which face a street, which are shared
    others = [sh.Polygon(b['rings'][0]).buffer(0) for b in load(YT / 'buildings.json')['buildings'] if b['height_m']]; other_top = [b['base_z_m'] + b['height_m'] for b in load(YT / 'buildings.json')['buildings'] if b['height_m']]
    solid = np.array([*polys, *others], dtype=object); top = np.r_[roof, other_top]; st = sh.STRtree(solid); rl = np.array([l for _, l in rd], dtype=object); rt = sh.STRtree(rl); shrunk = sh.buffer(solid, -.05)
    street_sides, party = [], []; own = np.arange(n)
    for b, s in enumerate(shells):
        o = np.asarray(s['outline']); ss, pp = [], []
        for i, (p, q2) in enumerate(zip(o, o[1:])):
            d = q2 - p; L = float(np.hypot(*d))
            if L < .3: continue
            u = d / L; nrm = np.array([u[1], -u[0]]); t = (np.arange(max(3, int(L))) + .5) / max(3, int(L)); probe = p + d * t[:, None] + nrm * .5
            hit = st.query(sh.points(probe), predicate='dwithin', distance=.5); covered = np.zeros(len(t))
            for a, c in hit.T:
                if c != b and not (c < n and lot[c] == lot[b] and sh.contains(solid[c], solid[b])): covered[a] = max(covered[a], min(1, (top[c] - ground[b]) / height[b]))
            if (covered >= .75).mean() > .6: pp.append(i); continue
            if L < 1.5: continue
            good = 0; fr = (.15, .5, .85)
            for f in fr:
                a0 = p + d * f + nrm * .1
                for ang in (0, .35, -.35):
                    dirn = nrm * math.cos(ang) + u * math.sin(ang); ray = sh.LineString([a0, a0 + dirn * 34]); cr = [rl[k].intersection(ray) for k in rt.query(ray, predicate='intersects')]
                    if not cr: continue
                    dist = min(sh.Point(a0).distance(c) for c in cr); short = sh.LineString([a0, a0 + dirn * dist])
                    if not len(st.query(short, predicate='intersects')) or not any(shrunk[k].intersects(short) for k in st.query(short, predicate='intersects')): good += 1; break
            if good >= 2: ss.append(i)
        street_sides.append(ss); party.append(pp)

    # ---- who is next to whom
    adj = [set() for _ in range(n)]
    for a, c in tree.query(polys, predicate='dwithin', distance=12).T:
        if a != c: adj[a].add(int(c)); adj[c].add(int(a))
    for b in range(n):
        for r in (20, 40, 80, 200):
            k = [c for c in tree.query(polys[b], predicate='dwithin', distance=r) if c != b]
            if len(k) >= 2: break
        for c in sorted(k, key=lambda c: polys[b].distance(polys[c]))[:2]: adj[b].add(int(c)); adj[c].add(b)
    wide = [set() for _ in range(n)]
    for a, c in tree.query(polys, predicate='dwithin', distance=45).T:
        if a != c: wide[a].add(int(c))

    # ---- walls and colours, the most crowded buildings first
    rng = random.Random(4748); look = [None] * n; use = Counter(); cap = int(.02 * n)
    def cost(b, w, t, p):
        c = -math.log(p) * .9 + rng.random() * .8 + 5 * max(0, use[kind[b], w, t] / cap - .5)
        for o in wide[b] | adj[b]:
            if look[o] is None: continue
            k2, w2, t2 = kind[o], *look[o]; close = DIST[t, t2] < SIMILAR; first = o in adj[b]
            if first and close: c += 1000 if (k2 == kind[b] and w2 == w) else 14 if w2 == w else 5
            elif first and w2 == w: c += 1.6
            elif close and w2 == w: c += 1.2
            elif t == t2: c += .5
        return c
    for sweep in range(4):
        for b in sorted(range(n), key=lambda b: (-len(adj[b]), b)):
            if look[b]: use[(kind[b], *look[b])] -= 1; look[b] = None
            ws = dict(STYLE[kind[b]][0])
            if kind[b] == GREEN and year[b] < 1996: ws[7] = 4.0
            if kind[b] == WALKUP and year[b] > 1947: ws = {0: 1.5, 1: 1.5, 2: 2, 3: 1, 10: 5, 7: 1, 8: 1.5}
            if kind[b] == EDW and height[b] > 32: ws = {0: 2, 2: 2, 4: 2, 5: 3}
            if kind[b] == WALKUP and area[b] > 5000: ws = {0: 1, 1: 1}       # the old hospital is red brick
            if kind[b] == HOUSE and height[b] > 13: ws = {11: 3, 10: 3}
            tot = sum(ws.values()); w, t = min(((w, t) for w in ws for t in WALL_TINTS[w]), key=lambda c: cost(b, *c, ws[c[0]] / tot / len(WALL_TINTS[c[0]]))); look[b] = (w, t); use[(kind[b], w, t)] += 1

    # ---- roofs: a tower differs from every tower near it, a low roof from most of its neighbours
    tower = height > 30; tw = np.where(tower)[0]; tt = sh.STRtree(polys[tw]); tadj = [set() for _ in range(n)]
    for b in tw:
        k = [int(c) for c in tw[tt.query(polys[b], predicate='dwithin', distance=90)] if c != b]
        for c in sorted(k, key=lambda c: polys[b].distance(polys[c]))[:5]: tadj[b].add(c); tadj[c].add(int(b))
    top_of = [None] * n
    for sweep in range(4):
        for b in sorted(range(n), key=lambda b: (-len(tadj[b]), -len(adj[b]), b)):
            opts = TOPS[kind[b]] if tower[b] else STYLE[kind[b]][7]; tot = sum(opts.values()); r = random.Random(b * 31 + sweep)
            if tower[b] and sweep: opts = {**{k: .02 for k in ('flat_mech', 'mech_crown', 'stepped', 'roof_deck', 'parapet')}, **opts}
            if area[b] < 90 and not tower[b]: opts = {k: v for k, v in opts.items() if k not in ('roof_garden', 'roof_deck', 'flat_mech')} or opts
            if kind[b] == BANK and 1930 < year[b] < 1945 and polys[b].distance(sh.Point(75, -1025)) < 20: opts = {'copper_hip': 1.}; tot = 1.
            elif kind[b] == BANK and tower[b]: opts = {k: v * (.25 if k == 'copper_hip' else 1) for k, v in opts.items()}
            top_of[b] = min(opts, key=lambda k: -math.log(opts[k] / tot) + r.random() * 1.5 + sum(100 for c in tadj[b] if top_of[c] == k) + sum(1. for c in adj[b] if top_of[c] == k))

    rows = []
    for b in range(n):
        r = random.Random(b * 104729 + 4747); k = kind[b]; S = STYLE[k]; w, t = look[b]; h = float(height[b]); win = pick(r, S[1])
        if w == 15: win = 8
        elif w == 14 and k in (OFFICE, MIRROR, GREEN): win = 8
        elif k == GREEN and w == 7: win = r.choice((6, 6, 5))
        elif k == MIRROR and w == 12: win = r.choice((8, 9))
        elif k == RETAIL and w in (0, 2, 3): win = r.choice((3, 3, 1, 2))
        elif k == SLAB and year[b] < 1958 and win == 6: win = r.choice((4, 5))
        elif k == CIVIC and w == 4: win = r.choice((9, 7))
        for c in sorted(adj[b]):      # where the wall material repeats next door, try for other windows
            if c < b and kind[c] == k and rows[c]['wall'] == w and rows[c]['win'] == win and w not in (14, 15): win = pick(r, S[1]); break
        gh = r.uniform(*S[3]); lo, hi = S[2]; fh = r.uniform(lo, hi); homes = k in (WALKUP, SLAB, HOUSE)
        if k == EDW and areas[b] in ('westend',) : gh -= .4
        if h < gh + lo + .5: gh = max(2.6, min(gh, h - .7))                     # one storey
        else:
            m = max(1, round((h - gh - .9) / fh)); f2 = (h - gh - .9) / m
            if lo - .12 <= f2 <= hi + .12: fh = f2
            else:                                                          # short buildings: let the ground floor take up the rest
                fh = min(max(f2, lo), hi); gh = min(max(h - .9 - m * fh, 2.6 if homes else 3.2), S[3][1] + .8)
        trims = S[6]
        if areas[b] == 'chinatown' and k in (EDW, LOFT, RETAIL, WALKUP): trims = ['cn_red', 'cn_green', 'cn_red', 'cn_green', 'cn_gold', 'cream']
        trims = [c for c in trims if np.linalg.norm(lab(TRIMS[c]) - LAB[t]) > 9] or trims; jig = lambda c, a: [round(min(.95, max(.05, v * f)), 3) for f in [1 + r.uniform(-a, a)] for v in c]
        glass = r.choice(S[5])
        if t in ('sea_green', 'aqua') and k in (GREEN, MIRROR): glass = 'green' if k == GREEN else 'teal'
        if t == 'bronze_glass': glass = 'bronze'
        if t in ('steel_blue', 'blue_green'): glass = r.choice(('blue', 'teal'))
        rows.append(dict(b=b, id=shells[b]['id'], year=int(year[b]), year_src=src[b], heritage=bool(heritage[b]), area=areas[b], type=k, wall=w, tint=jig(TINTS[t], .025), trim=jig(TRIMS[r.choice(trims)], .03), glass=jig(GLASS[glass], .04),
                         win=win, floor_h=round(fh, 2), ground_h=round(gh, 2), bay_w=round(r.uniform(*S[4]), 2), seed=round(r.random(), 4), ground=round(float(ground[b]), 2), height=round(h, 2), roof_kind=top_of[b],
                         street_sides=street_sides[b], party=party[b], neighbours=sorted(adj[b]), tint_name=t))
    palette = dict(tints={k: list(v) for k, v in TINTS.items()}, trims={k: list(v) for k, v in TRIMS.items()}, glass={k: list(v) for k, v in GLASS.items()})
    for b in (187, 852):      # the stone gateways of the Burrard Bridge, not office towers
        rows[b].update(type=12, wall=7, win=-1, tint=[.78, .74, .66], trim=[.66, .62, .55], roof_kind='parapet')
    (HERE / 'buildings47.json').write_text(json.dumps(dict(types=TYPES, palette=palette, source=city['source'], buildings=rows), separators=(',', ':')), encoding='utf8')

    # ---- self-checks
    print('buildings', n, 'year from the City', src.count('city'), 'from neighbours', src.count('near'), 'heritage', int(heritage.sum()), dict(notes))
    bad = [(a, c) for a in range(n) for c in adj[a] if a < c and kind[a] == kind[c] and look[a][0] == look[c][0] and DIST[look[a][1], look[c][1]] < SIMILAR]; print('neighbour pairs', sum(map(len, adj)) // 2, 'with same type, wall and similar tint', len(bad), bad[:5])
    big = use.most_common(3); print('most common looks', [(TYPES[k], w, t, c, f'{100 * c / n:.1f}%') for (k, w, t), c in big], 'looks', sum(v > 0 for v in use.values()))
    tb = [(a, c) for a in tw for c in tadj[a] if a < c and top_of[a] == top_of[c]]; print('towers', len(tw), 'neighbouring towers with the same top', len(tb))
    tab = defaultdict(Counter)
    for r in rows: tab[r['area']][r['type']] += 1
    print('%-10s' % '', *('%6s' % k[:6] for k in TYPES)); [print('%-10s' % a, *('%6d' % tab[a][k] for k in range(14)), sum(tab[a].values())) for a in tab]; print('%-10s' % 'all', *('%6d' % kind.count(k) for k in range(14)))
    print('roofs', Counter(top_of)); print('walls', sum(len(s['outline']) - 1 for s in shells), 'street', sum(map(len, street_sides)), 'party', sum(map(len, party)), 'buildings with no street side', sum(not s for s in street_sides))
    assert not bad and big[0][1] < .03 * n and all(0 < r['ground_h'] < r['height'] and all(0 <= v <= 1 for v in r['tint'] + r['trim'] + r['glass']) for r in rows)
    maps(shells, rows, rd)


def maps(shells, rows, rd):
    from PIL import Image, ImageDraw, ImageFont
    PICS.mkdir(parents=True, exist_ok=True); S = .82; ox, oy = -1720, -2260; W_, H_ = int(3330 * S), int(2720 * S); font = ImageFont.load_default(20)
    hue = [(150, 60, 45), (225, 120, 60), (235, 205, 130), (120, 190, 70), (190, 90, 120), (170, 165, 155), (100, 100, 110), (30, 60, 130), (60, 170, 150), (120, 190, 240), (240, 60, 160), (120, 80, 40), (150, 80, 220), (20, 20, 20)]
    ages = [(1885, (90, 20, 20)), (1915, (190, 60, 40)), (1931, (235, 140, 60)), (1948, (240, 210, 110)), (1965, (170, 200, 110)), (1979, (80, 170, 130)), (1993, (50, 130, 190)), (2007, (70, 60, 170))]
    zones = dict(gastown=(180, 60, 40), chinatown=(230, 170, 0), westend=(90, 170, 90), core=(90, 90, 110), robson=(230, 60, 160), granville=(240, 120, 40), coal=(60, 190, 200), yaletown=(120, 90, 200), other=(170, 170, 170))
    roofs = sorted({r['roof_kind'] for r in rows}); rc = {k: tuple(int(127 + 110 * math.cos(6.283 * (i / len(roofs) + o))) for o in (0, .33, .67)) for i, k in enumerate(roofs)}
    for name, col, legend in (('type', lambda r: hue[r['type']], list(zip(TYPES, hue))), ('tint', lambda r: tuple(int(255 * v) for v in r['tint']), []), ('year', lambda r: [c for y, c in ages if r['year'] >= y][-1], [(f'{y}+', c) for y, c in ages]),
                              ('area', lambda r: zones[r['area']], list(zones.items())), ('roof', lambda r: rc[r['roof_kind']], list(rc.items()))):
        im = Image.new('RGB', (W_, H_), (28, 30, 34)); d = ImageDraw.Draw(im); tr = lambda p: [((x - ox) * S, (y - oy) * S) for x, y in p]
        for _, l in rd: d.line(tr(np.asarray(l.coords)), fill=(74, 77, 84), width=5)
        for s, r in zip(shells, rows):
            d.polygon(tr(s['outline']), fill=col(r), outline=(0, 0, 0))
            if name == 'type':
                o = s['outline']
                for i in r['party']: d.line(tr(o[i:i + 2]), fill=(255, 0, 0), width=2)
                for i in r['street_sides']: d.line(tr(o[i:i + 2]), fill=(255, 255, 255), width=2)
        for i, (k, c) in enumerate(legend): d.rectangle((20, 1250 + i * 28, 44, 1270 + i * 28), fill=c); d.text((52, 1246 + i * 28), k, fill=(255, 255, 255), font=font)
        im.save(PICS / f'identity_{name}.png')
    print('pictures in', PICS)


if __name__ == '__main__': main()
