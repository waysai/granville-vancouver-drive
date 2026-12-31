"""Places the Vancouver Building Kit on the city's own buildings. KIT_ROUND=1, 2 or 3 (each round includes the ones before it).
Run: uv run --no-project --with numpy --with scipy --with "shapely>=2.1" python Tools/Gfx/kit/kit_city.py
Then with VAR_R3=K<round>: geo_skin.py, geo_depth.py. Then layer_city.py in the editor.
Reads the current shopfront walls (kit_top49.json). Writes to Tools/Gfx/variety: kit_topK<n>.json, buildingsK<n>.json, excludedK<n>.json, geo_roofsK<n>.json (copies without the bridge blocks), and Saved/Gfx/kit_cityK<n>.json (copies to place, zones to clear)."""
import collections, json, os, random, shutil, sys
from pathlib import Path
import numpy as np, shapely as sh
from scipy.spatial import cKDTree
RND = int(os.environ.get('KIT_ROUND', '3')); KEY = f'K{RND}'; HERE = Path(__file__).resolve().parent; ROOT = HERE.parents[2]; V = HERE.parent / 'variety'; DT = ROOT / 'Tools/Downtown'; sys.path.insert(0, str(DT)); sys.dont_write_bytecode = True
load = lambda p: json.loads(Path(p).read_text(encoding='utf8'))
AREAS = {a for r in (('granville', 'gastown', 'chinatown'), ('core', 'robson', 'yaletown', 'other'), ('westend', 'coal'))[:RND] for a in r}
shells = load(DT / 'shells.json'); B = load(V / 'buildings49.json')['buildings']; U = load(V / 'geo_unique.json'); gone = set(load(V / 'excluded49.json')) | {187, 852}; unique = gone | set(U['drop_kits']) | {int(b) for b in U['rows']}; mural = {tuple(x) for x in load(V / 'blank49.json')}
kit_old = {}
for b, w, t in load(V / 'kit_top49.json')['walls']: kit_old[b, w] = max(t, kit_old.get((b, w), 0))
# ---- roads, sidewalks and protected streets
lanes = [(r['street'], np.asarray(r['pts'], float)[:, :2] / 100) for r in load(ROOT / 'Content/Yaletown/Data/downtown.json')['lanes']]; prof = ROOT / 'Tools/Yaletown/profiles.json'
lanes += [(p['street'], np.asarray(p['xyz'], float)[:, :2]) for p in load(prof)['profiles']] if prof.exists() else []
def dense(p): s = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]; x = np.arange(0, s[-1] + 2, 2.); return np.c_[np.interp(x, s, p[:, 0]), np.interp(x, s, p[:, 1])]
quiet = cKDTree(np.vstack([dense(p) for s, p in lanes if s.split()[0] in ('Mainland', 'Hamilton')])); LT = sh.STRtree([sh.LineString(p) for _, p in lanes])
def protected(m, n): d, j = quiet.query(m); return (-175 <= m[0] <= 255) and (-285 <= m[1] <= 85) or (d < 40 and (quiet.data[j] - m) @ n > .2 * d)
from street_ground12 import RoadSurface
RS = RoadSurface(load(DT / 'district.json')['meshes']['Road']); walk = np.vstack([np.array(m['v'], float) for k, m in load(DT / 'street_ground12.json')['meshes'].items() if k.startswith('OuterSidewalk')]) / 100; walk_t = cKDTree(walk[:, :2])
def floor_at(P):
    P = np.asarray(P, float); z = np.asarray(RS.z_at(P), float).ravel(); d, j = walk_t.query(P, k=6); return np.array([max([walk[a, 2] for x, a in zip(D, J) if x < 3.5 and abs(walk[a, 2] - q) < .45] + [q]) for q, D, J in zip(z, d, j)])
poly = [sh.make_valid(sh.Polygon(s['outline'])) for s in shells]; PT = sh.STRtree(poly)
# ---- palettes (linear colour): shop timber, stone, metal
TIMBER = [(.17, .29, .23), (.14, .20, .34), (.10, .11, .12), (.50, .11, .09), (.62, .47, .20), (.80, .77, .68), (.33, .12, .18), (.12, .30, .33), (.42, .26, .15), (.52, .56, .50)]; STONE = [(.80, .74, .64), (.62, .60, .56), (.72, .52, .42), (.55, .30, .23), (.86, .84, .78)]; METAL = [(.11, .12, .12), (.30, .30, .32), (.46, .34, .20), (.72, .74, .76), (.13, .21, .17)]
SASH = [(.88, .85, .76), (.13, .21, .17), (.10, .11, .12), (.42, .10, .08), (.60, .60, .56), (.16, .24, .32)]
A_ROOM = {0: 0, 1: 1, 2: 2, 3: 2, 4: 3, 5: 0, 6: 1, 7: 0, 8: 3, 9: 0, 10: 2, 11: 3, 12: 3, 13: 2, 14: 3}      # sign -> room that suits it (0 grocer, 1 books, 2 bakery, 3 boutique)
B_ROOM = [2, 3, 1, 2, 3, 2, 3, 3, 2, 0, 2, 2, 2, 3, 2, 2, 3, 3, 3, 3, 2, 2, 2, 2, 3, 3, 0, 2, 3, 3, 1, 0]; ROOM = {**A_ROOM, **{16 + i: r for i, r in enumerate(B_ROOM)}}
FOOD = [s for s in ROOM if s in (2, 3, 10, 13, 16, 19, 21, 24, 25, 26, 27, 30, 36, 37, 38, 39, 43)]; GOODS = [s for s in ROOM if s not in FOOD]
LOCAL = {'gastown': set(range(16, 24)) | {4, 6, 12, 13, 1}, 'chinatown': set(range(24, 28)) | {2, 10, 0, 9}, 'granville': set(range(28, 32)) | {6, 13, 2, 14, 5}, 'robson': set(range(32, 40)) | {7, 12, 14, 8}, 'westend': set(range(40, 48)) | {0, 1, 3, 4, 5, 7, 11}, 'coal': {40, 44, 45, 32, 33, 14, 12, 7}, 'core': {44, 45, 46, 19, 8, 14, 7, 3, 32}, 'yaletown': {33, 34, 35, 36, 14, 11, 12, 3, 19}}
HER = {0, 1, 2, 11}; UP = {0, 1, 2, 3, 4, 5, 10, 11}
out = collections.defaultdict(list); zones = []; full = []; tops = dict(kit_old); recent = collections.defaultdict(list); stat = collections.Counter(); done = collections.defaultdict(set)
def put(name, m, n, s, z, sx, sz, body, trim, sign=-1, room=-1, sy=1., back=0.):
    p = m + n * back; out[name].append([round(float(p[0] * 100), 1), round(float(p[1] * 100), 1), round(float(z * 100), 1), round(float(np.degrees(np.arctan2(-n[0], n[1]))), 3), round(sx, 4), sy, round(sz, 4), *[round(c, 3) for c in (*body, *trim)], sign, room, round(random.random(), 3)])
order = sorted(range(len(shells)), key=lambda i: (B[i]['area'], poly[i].centroid.x // 60, poly[i].centroid.y))
for i in order:
    b = B[i]; ty = b['type']
    if i in unique or b['area'] not in AREAS: continue
    ring = np.asarray(shells[i]['outline'], float); ring = ring[:-1] if np.allclose(ring[0], ring[-1]) else ring; ring = ring if sh.Polygon(ring).exterior.is_ccw else ring[::-1]
    rng = random.Random(i * 7919 + 5); random.seed(i); lot, H, gh, fh, g = rng.random(), b['height'], b['ground_h'], b['floor_h'], b['ground']; brick = ty in HER or ty == 4
    nf = max(0, int((H - gh - .1) // fh)); walls = []
    for w in range(len(ring)):
        a, c = ring[w], ring[(w + 1) % len(ring)]; L = float(np.hypot(*(c - a)))
        if L < 3.3 or w in set(b['party']) or (i, w) in mural: continue
        u = (c - a) / L; n = np.array([u[1], -u[0]]); m = (a + c) / 2; ray = sh.LineString([m + n * .5, m + n * 26]); hit = LT.query(ray, predicate='intersects')
        if not len(hit) or protected(m, n): continue
        d = min(sh.Point(m).distance(ray.intersection(LT.geometries[h])) for h in hit)
        if any(p != i for p in PT.query(sh.LineString([m + n * .5, m + n * max(d, 1)]), predicate='intersects')): continue
        walls.append((w, a, u, n, L, d))
    if not walls: continue
    shop_wall = [x for x in walls if (i, x[0]) in kit_old]; swap = lot < (.85 if b['area'] in ('gastown', 'chinatown', 'granville') else .6); body = rng.choice(TIMBER); stone = rng.choice(STONE); sash = rng.choice(SASH); metal = rng.choice(METAL)
    upper = ty in UP and b['win'] >= 0 and 1 <= nf <= (8 if ty == 5 else 6) and fh > 2.5 and b['area'] != 'robson'
    style = {0: rng.choice(('grid', 'arch')), 1: rng.choice(('sash', 'bay', 'mix')) if b['area'] != 'chinatown' else rng.choice(('china', 'sash')), 2: 'arch', 3: 'sash', 4: rng.choice(('sash', 'juliet', 'juliet')), 5: rng.choice(('strip', 'condo', 'condo')), 10: 'strip', 11: rng.choice(('grid', 'arch'))}.get(ty); rail = rng.choice(('RoundedMidCenturyBalcony', 'SolidConcrete', 'MetalBar', 'GlassRail')); escaped = False
    for w, a, u, n, L, d in walls:
        ground = None; s3 = lambda k: a + u * k
        # ---- ground floor: only where a shopfront stands today, so homes keep their gardens and doors
        nb = max(1, round(L / 4)); sx = L / (4 * nb)
        if swap and (i, w) in kit_old and .8 <= sx <= 1.25 and L < 90:
            lo = floor_at([s3(L * k / nb) + n * .5 for k in range(nb + 1)]); base = np.minimum(lo[:-1], lo[1:]); top = g + gh; sz = (top - base) / 4.6
            if sz.min() > .76 and sz.max() < 1.34 and top < g + H + .1:
                ground = top; mid = nb // 2; k = 0; lobby = ty in (6, 7, 8, 9, 12, 5) or (ty in (2, 4) and lot < .4)
                while k < nb:
                    p = s3(L * (k + .5) / nb); cx, cy = int(p[0] // 90), int(p[1] // 90); near = [q for e in (-1, 0, 1) for f in (-1, 0, 1) for q in recent[cx + e, cy + f] if np.hypot(*(q[0] - p)) < 90]; near.sort(key=lambda q: -np.hypot(*(q[0] - p))); name = None; sign = room = -1; bc, tc = body, stone
                    if ty == 13: name = 'Ground_ParkadeEntrance_01' if k == mid else 'Ground_RollerShutterBay_01'; bc, tc = (.62, .62, .60), metal
                    elif lobby and k == mid and nb > 1: name = 'Ground_BankEntranceColumns_01' if ty == 2 else 'Ground_HotelEntrance_01' if lot < .06 else 'Ground_OfficeLobbyEntrance_01'; bc, tc = stone, metal
                    elif ty == 2 and nb == 1 and lot < .3: name = 'Ground_BankEntranceColumns_01'; bc, tc = stone, metal
                    elif b['area'] == 'granville' and k == mid and nb > 2 and lot < .10: name = 'Ground_TheatreEntrance_01'; bc, tc = (.88, .82, .71), (.66, .5, .26)
                    elif ty == 0 and rng.random() < .10: name = 'Ground_RollerShutterBay_01'; bc, tc = metal, (.3, .3, .32)
                    if not name:
                        fam = (['HeritageTimberShopfront', 'CafeFrontFoldingWindows', 'RestaurantFront'] if brick or b['area'] in ('gastown', 'chinatown') else ['ModernGlassShopfront', 'ModernGlassShopfront', 'CafeFrontFoldingWindows', 'RestaurantFront', 'HeritageTimberShopfront'])
                        f = min(fam, key=lambda q: 1.0 * sum(q == r[1] for r in near[-3:]) + rng.random() + (.9 if b['area'] == 'chinatown' and q != 'RestaurantFront' else 0)); pool = FOOD if f in ('RestaurantFront', 'CafeFrontFoldingWindows') else GOODS; loc = LOCAL.get(b['area'], set())
                        sign = min(pool, key=lambda q: 6 * sum(q == r[2] for r in near) + (0 if q in loc else 1.1) + rng.random()); room = ROOM[sign]; name = f'Ground_{f}_0{rng.choice((2, 3))}'; bc = min(TIMBER, key=lambda q: 1.5 * sum(q == r[3] for r in near[-4:]) + rng.random())
                        if f == 'ModernGlassShopfront': bc, tc = stone, metal
                        elif f == 'RestaurantFront': tc = rng.choice(((.60, .72, .64), (.80, .78, .70), (.30, .36, .40)))
                        if f != 'ModernGlassShopfront' and rng.random() < .42: put('Trim_FabricAwning4m_01', p, n, 0, base[k], sx, float(sz[k]), min(TIMBER, key=lambda q: (q == bc) + rng.random()), (.11, .12, .12))
                    recent[cx, cy].append((p, name.split('_')[1], sign, bc)); put(name, p, n, 0, base[k], sx, float(sz[k]), bc, tc, sign, room); stat['ground'] += 1
                    if brick and gh < H - 1: put('Trim_SimpleBrickCornice_01', p, n, 0, top - .12, sx, .8, tuple(b['trim']), (.30, .31, .32))
                    k += 1
                zones.append([*(a * 100).tolist(), *u.tolist(), *n.tolist(), L * 100, (float(lo.min()) - 1) * 100, (top + 1.1) * 100]); tops[i, w] = gh + .02; done['ground'].add(i); done['ground walls'].add((i, w))
        elif (i, w) not in kit_old and ty == 3 and L >= 3.9 and d > 13.5 and lot < .7:      # a porch in front of a house, only where it stays off the sidewalk
            z = float(floor_at([m + n * .6 for m in (s3(L / 2),)])[0])
            if abs(z - g) < .6: put('Balcony_WoodHousePorch_01', s3(L / 2), n, 0, z, 1., 1., (.9, .84, .68), (.88, .88, .86)); zones.append([*((s3(L / 2) - u * 2.05) * 100).tolist(), *u.tolist(), *n.tolist(), 410., (z - 1) * 100, (z + 3.9) * 100]); stat['porch'] += 1; done['porch'].add(i)
        # ---- upper floors
        start = max(tops.get((i, w), 0) if (i, w) in kit_old else 0, gh)
        if not upper or (start > gh + .6): continue
        wide = {'grid': 4, 'arch': 3.2, 'sash': 3.1, 'bay': 4, 'mix': 4, 'china': 4, 'juliet': 3.1, 'strip': 4, 'condo': 3}[style]; nu = max(1, round(L / wide)); sp = L / nu; tight = style in ('strip', 'condo', 'china', 'grid'); sx = sp / wide if tight else min(1., sp / 2.5)
        if not .72 <= sx <= 1.32 or (style in ('bay', 'mix') and sp < 3.4): style2 = 'sash'; nu = max(1, round(L / 3.1)); sp = L / nu; sx = min(1., sp / 2.5)
        else: style2 = style
        if sp < 2.2: continue
        esc = not escaped and ty in (0, 1, 11, 4) and 2 <= nf <= 5 and L > 9 and lot > .72; ek = rng.randrange(nu) if esc else -1; escaped |= esc; tone = np.clip(np.array(b['trim']) ** 1.4, 0, 1); wall_tone = tuple(tone if b['area'] == 'chinatown' else tone * .55 + (tone.mean() * .7 + .12) * np.array([.48, .45, .40]))      # calmer than the painted trim: whole window frames carry it
        for f in range(nf):
            z = g + gh + f * fh; sz = fh / 3.8
            for k in range(nu):
                p = s3(sp * (k + .5)); q = style2
                if q == 'mix': q = 'bay' if (k % 3 == 1 or nu < 3) else 'sash'
                if q == 'bay' and (esc and k == ek): q = 'sash'
                if q == 'bay' and fh > 2.9:
                    put('Window_BayWindowMiddle_01', p, n, 0, z, min(1., sp / 3.6), sz, sash, sash); stat['upper'] += 1
                    if f == 0: put('Window_BayWindowBottomBracket_01', p, n, 0, z - .55, min(1., sp / 3.6), 1., sash, sash)
                    if f == nf - 1: put('Window_BayWindowTopCap_01', p, n, 0, z + fh, min(1., sp / 4), .8, (.22, .30, .25), sash)
                    continue
                name = {'grid': 'Window_WarehouseGrid_01', 'arch': 'Window_ArchedBrick_01' if f == nf - 1 or ty == 2 else 'Window_HeritageSash_01', 'sash': 'Window_HeritageSash_01', 'bay': 'Window_HeritageSash_01', 'china': 'Balcony_ChinatownRecessedBalcony_01', 'juliet': 'Window_JulietWindowRail_01', 'strip': 'Window_MidCenturyStrip_01', 'condo': 'Window_CondoFloorToCeiling_01'}[q]
                bc, tc = wall_tone, sash
                if q == 'grid': tc = (.11, .12, .12)
                if q == 'china': bc, tc = tuple(b['tint']), rng.choice(((.10, .32, .24), (.50, .09, .07)))
                if q == 'juliet': bc, tc, = wall_tone, (.13, .14, .15)
                if q in ('strip', 'condo'): bc, tc = (.30, .44, .50) if q == 'strip' and lot < .3 else (.62, .60, .55), metal
                h0 = 2.8 if q in ('juliet', 'condo') else 3.8; put(name, p, n, 0, z, sx if q in ('grid', 'china', 'strip', 'condo') else min(1., sp / 2.5), fh / h0, bc, tc); stat['upper'] += 1
                if q == 'condo' and (k + (lot > .5)) % (1 if L < 14 else 2) == 0: put(f'Balcony_{rail}_01', p, n, 0, z, sx, 1., (.85, .83, .77), metal); stat['balcony'] += 1
            if esc: put('Balcony_FireEscape' + ('BottomLadder' if f == 0 else 'Top' if f == nf - 1 else 'Middle') + '_01', s3(sp * (ek + .5)), n, 0, z + .75 * sz, 1., sz, (.10, .11, .11), (.10, .11, .11)); stat['fire escape'] += 1
        if style2 in ('china', 'bay', 'mix') or esc: zones.append([*(a * 100).tolist(), *u.tolist(), *n.tolist(), L * 100, (g + gh + .8) * 100, (g + H - 1.3) * 100])      # old hanging signs would stick through these
        nc = max(1, round(L / 4)); up = {'parapet': 1, 'stair_box': 1, 'roof_deck': 1}.get(b['roof_kind'])
        if up and ty in HER | {4} and L > 3.5:      # a cornice only where the roof has none yet
            alone = not any(x[0] in ((w - 1) % len(ring), (w + 1) % len(ring)) for x in walls); c, h = ('Trim_DeepBracketedCornice_01', 1.02) if alone and ty in (1, 11) else ('Trim_StoneCornice_01', 1.2) if ty == 2 or lot > .6 else ('Trim_SimpleBrickCornice_01', .75)
            for k in range(nc): put(c, s3(L * (k + .5) / nc), n, 0, g + H - h + .1, L / (4 * nc), 1., sash if c.startswith('Trim_Deep') else wall_tone, sash if c.startswith('Trim_Deep') else (.30, .31, .32)); stat['cornice'] += 1
        full.append([i, w, nu, round(gh, 3)]); tops[i, w] = H + 1; done['upper'].add(i)
# ---- rooftop equipment near the street edge of low buildings, only where the roof is free, plus red-light masts on some tall offices
R = load(V / 'geo_roofs49.json'); pts = np.vstack([np.array(d['v'], float) for d in R['meshes'].values() if d['t']]) / 100; roof_t = cKDTree(pts[:, :2])
for i in order:
    b = B[i]; ty = b['type']; H = b['height']; top = b['ground'] + H; rng = random.Random(i * 31 + 7); random.seed(i + 5)
    if i in unique or b['area'] not in AREAS or b['area'] == 'robson' or ty in (3, 12): continue
    if H > 34: kind = 'Roof_RoofMastRedLight_01' if ty in (6, 7) and rng.random() < .3 else None; need = 2.
    elif 6 < H < 26 and b['roof_kind'] in ('parapet', 'cornice', 'deep_cornice', 'flat_mech', 'stair_box'): kind = {0: rng.choice(('Roof_WoodenWaterTank_01', 'Roof_VentPipeCluster_01')), 1: rng.choice(('Roof_WoodenWaterTank_01', 'Roof_SmallAC_01', 'Roof_StairElevatorBox_01')), 11: rng.choice(('Roof_WoodenWaterTank_01', 'Roof_StairElevatorBox_01', 'Roof_RoofGardenPlanter_01')), 5: rng.choice(('Roof_LargeRooftopAC_01', 'Roof_DuctRun_01', 'Roof_CoolingTower_01')), 10: rng.choice(('Roof_LargeRooftopAC_01', 'Roof_VentPipeCluster_01'))}.get(ty, 'Roof_StairElevatorBox_01') if rng.random() < .7 else None; need = 2.6
    else: kind = None
    if not kind: continue
    free = poly[i].buffer(-need - .6); street = [e for e in b['street_sides']]
    if free.is_empty: continue
    ring = np.asarray(shells[i]['outline'], float); mids = [(ring[e] + ring[(e + 1) % len(ring)]) / 2 for e in street if e < len(ring)] or [ring.mean(0)]
    x0, y0, x1, y1 = free.bounds; C = [(x, y) for x in np.arange(x0, x1 + .1, 1.5) for y in np.arange(y0, y1 + .1, 1.5) if sh.contains_xy(free, x, y)]; C.sort(key=lambda c: min(np.hypot(*(m - c)) for m in mids))
    for c in C[:60]:
        q = roof_t.query_ball_point(c, need)
        if q and pts[q, 2].max() > top + .25: continue
        e = np.asarray(ring[1] - ring[0]); e = e / np.hypot(*e); put(kind, np.array(c), np.array([e[1], -e[0]]), 0, top, 1., 1., {'Roof_WoodenWaterTank_01': (.42, .28, .17), 'Roof_StairElevatorBox_01': (.55, .54, .50), 'Roof_RoofGardenPlanter_01': (.36, .24, .15)}.get(kind, (.60, .61, .60)), (.20, .21, .21)); stat['roof'] += 1; break
K = {'walls': [[b, w, t] for (b, w), t in tops.items()], 'full': full}; (V / f'kit_top{KEY}.json').write_text(json.dumps(K)); shutil.copy(V / 'buildings49.json', V / f'buildings{KEY}.json'); (V / f'excluded{KEY}.json').write_text(json.dumps(sorted(gone)))
box = [poly[b].buffer(2.2) for b in (187, 852)]      # the bridge blocks stay out
for d in R['meshes'].values():
    v = np.array(d['v'], float) / 100; t = np.array(d['t'], int).reshape(-1, 3)
    if not len(t): continue
    c = v[t].mean(1); hit = sh.contains_xy(box[0], c[:, 0], c[:, 1]) | sh.contains_xy(box[1], c[:, 0], c[:, 1]); d['t'] = t[~hit].tolist()
(V / f'geo_roofs{KEY}.json').write_text(json.dumps(R, separators=(',', ':')))
(ROOT / f'Saved/Gfx/kit_city{KEY}.json').write_text(json.dumps(dict(pieces=out, zones=zones)))
print(KEY, dict(stat), 'copies', sum(map(len, out.values())), 'kinds', len(out)); print({k: len(v) for k, v in done.items()}, 'buildings touched', len(done['ground'] | done['upper'] | done['porch'])); print(sorted(((len(v), k) for k, v in out.items()), reverse=True)); print('signs', len({r[13] for v in out.values() for r in v}))
