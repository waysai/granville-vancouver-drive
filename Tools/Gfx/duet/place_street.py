"""Patios, stalls and other street life in front of the shops (Duet job 13). Construction sites (job 14) are not placed yet.
Run: uv run --no-project --with numpy --with scipy --with "shapely>=2.1" --with pillow python Tools/Gfx/duet/place_street.py   (after place_plants.py; then run place_plants.py again)
Uses the first part of place_people.py for ground, walls, props and roads. Writes Saved/Gfx/duet/street.json ("feet" = outlines, read by place_plants.py) and views_street.json.
Everything stands between the shopfront and the strip where walkers go (people_paths.json), so no walking path has to move."""
import pathlib
__file__ = str(pathlib.Path(__file__).resolve()); exec(pathlib.Path(__file__).with_name('place_people.py').read_text(encoding='utf8').split('# ---- loops along the block edges')[0])
rng = random.Random(1360); lin = lambda h: [round((c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4), 4) for c in (int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))]
MAIN = re.compile(r'^(Granville St|Robson|Davie|Denman|Water|Alberni|W Cordova|Abbott|Carrall|W Hastings|W Pender|Alexander|Burrard|Hornby|Seymour)'); SHOPPING = re.compile(r'^(Granville St|Robson|Davie|Denman|Water|Alberni)')
SIZE = dict(TableForTwo=(1.68, .7), TableForFour=(1.3, 1.74), StackedChairs=(1.02, .69), PatioHeater=(.82, .82), MenuStand=(.55, .45), FlowerStall=(2.5, 1.46), FruitStand=(2.48, 1.47), HotDogCart=(1.87, 1.85), QueueRail=(3.34, 1.54), BikeDock=(6., 2.07))
TINT = dict(TableForTwo=('#C9A877', '#34405A', '#E6DDCB', '#8E3B32'), StackedChairs=('#C9A877', '#34405A', '#8E3B32'), PatioHeater=('#5A4632', '#1E1E1E', '#A8AAAD'), MenuStand=('#2E3B33', '#222222', '#5A2422'), FlowerStall=('#4D6B57', '#E8E0CC', '#5C7488'), FruitStand=('#4D7F57', '#8E3B2E', '#2D3E5C', '#B88A2E'), HotDogCart=('#B8322A', '#D9A520', '#2F4F9A'), QueueRail=('#242426',), BikeDock=('#348A9E',)); TINT['TableForFour'] = TINT['TableForTwo']
# ---- what must stay free
J = load(ROOT / 'Content/Yaletown/Data/people_paths.json'); strips, centre = [], []
for w in J['walks']:
    a = np.array(w['p'], float).reshape(-1, 6)
    for p, q in zip(a[:-1], a[1:]):
        l = sh.LineString([p[:2] / 100, q[:2] / 100]); centre.append(l)
        if l.length > .05: strips.append(l.buffer(max(q[3:5]) / 100 + .3))      # the walkers' own room plus half a body
SP, CL = sh.STRtree(strips), sh.STRtree(centre); LN = sh.STRtree([sh.LineString(p[:, :2]) for _, _, p in lanes])
XW = sh.STRtree([sh.LineString([(l[4] / 100, l[5] / 100), (l[7] / 100, l[8] / 100)]).buffer(1.5) for l in load(ROOT / 'Content/Yaletown/Data/crossings.json')['walks']])
STAND = cKDTree(np.array([r[:2] for f in ('signals', 'people') for v in load(OUT / f'{f}.json')['pieces'].values() for r in v]) / 100)
kit = load(ROOT / 'Saved/Gfx/kit_cityK3.json')['pieces']; DOOR = dict(CafeFront=(-1.23, .5), RestaurantFront=(-1.19, .5), ModernGlass=(1.13, .65), Heritage=(0, .6), Roller=(0, 2)); doors = []
for k, rows in kit.items():
    if k.startswith('Ground_'):
        c, h = next((v for n, v in DOOR.items() if n in k), (0, 1.1))
        for r in rows: a = math.radians(r[3]); u, n = np.array([math.cos(a), math.sin(a)]), np.array([-math.sin(a), math.cos(a)]); p = np.array(r[:2]) / 100 + u * c * r[4]; doors.append(sh.LineString([p, p + n * 2.4]).buffer(h * r[4], cap_style='flat'))      # the way out of each door
DT_ = sh.STRtree(doors); quiet = cKDTree(np.vstack([p for s, p in LP if s.split()[0] in ('Mainland', 'Hamilton')])); PIECES = collections.defaultdict(list); feet = []; grid = collections.defaultdict(list); no = collections.Counter(); widths_ = []
def rect(p, yaw, w, d): a = math.radians(yaw); u, n = np.array([math.cos(a), math.sin(a)]), np.array([-math.sin(a), math.cos(a)]); return sh.Polygon([p + u * i * w / 2 + n * j * d / 2 for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
def fits(p, yaw, w, d):
    """Free of doors, walking strips, roads, walls, props and each other, on level ground. Returns the outline and the height, or None."""
    g = rect(p, yaw, w, d); q = np.vstack([np.asarray(g.exterior.segmentize(.3).coords), p]); r = math.hypot(w, d) / 2
    def fail(x): no[x] += 1
    if -180 < p[0] < 260 and -290 < p[1] < 90 or quiet.query(p)[0] < 34: return fail('protected')
    if len(LN.query(g, predicate='dwithin', distance=5.95)) or road_gap(q).min() < .6: return fail('road')
    if len(SP.query(g, predicate='intersects')): return fail('walking strip')
    if len(DT_.query(g, predicate='intersects')): return fail('door')
    if len(XW.query(g, predicate='intersects')): return fail('crossing')
    if STAND.query(p)[0] < r + .45: return fail('mast or person')
    if len(BT.query(g, predicate='intersects')) or WT.query(q)[0].min() < .06: return fail('wall')
    near = PT.query_ball_point(p, r + .1)
    if near and len(sh.STRtree(sh.points(prop[near])).query(g.buffer(.05), predicate='intersects')): return fail('prop')
    if any(g.distance(o) < .12 for i in (-1, 0, 1) for j in (-1, 0, 1) for o in grid[int(p[0] // 8) + i, int(p[1] // 8) + j]): return fail('own piece')
    z = surface(q)[0]
    if np.ptp(z) > .16: return fail('slope')
    j = CL.query_nearest(sh.Point(p)); j = int(np.atleast_1d(j)[0]); c = np.asarray(sh.shortest_line(centre[j], g).coords)[0]
    if centre[j].distance(g) < 25:
        free = centre[j].distance(g) + min(float(road_gap(c[None])[0]), float(PT.query(c)[0]))
        if free < 1.5: return fail('under 1.5 m left')
        widths_.append(free)
    return g, float(z.min())
def put(kind, p, yaw, tint=None):
    f = fits(p, yaw, *SIZE[kind])
    if not f: return None
    c = lin(tint or rng.choice(TINT[kind])); PIECES[f'SM_Street_{kind}_01'].append([round(p[0] * 100, 1), round(p[1] * 100, 1), round(f[1] * 100 + .5, 1), round((yaw + 180) % 360 - 180, 1), 1, *c, *c, 0, 1]); grid[int(p[0] // 8), int(p[1] // 8)].append(f[0]); feet.append(np.round(sh.get_coordinates(f[0])[:4], 2).tolist()); return f[1]
MAN = {r['name']: r for f in (ROOT / 'Tools/PhotoAsset/Incoming/DuetJobs').glob('Job2_People_Batch*/manifest.csv') for r in csv.DictReader(f.open(encoding='utf8'))}; TOPS = ['#2F5D50', '#8C3B45', '#CFC7B8', '#2C3E5A', '#9C8A6A', '#4B4F55', '#7A3B2E']; LEGS = ['#3A4A63', '#2B2D33', '#5A5D62', '#6B5E4B']
def sit(p, z, face): n = rng.choice(('SM_Ped_SeatedBenchM_01', 'SM_Ped_SeatedBenchF_01')); PIECES[n].append([round(p[0] * 100, 1), round(p[1] * 100, 1), round(z * 100 + .5, 1), round((face - 90 + 180) % 360 - 180, 1), 1, *lin(rng.choice(TOPS)), *lin(rng.choice(LEGS)), 0, 0])
# ---- shopfront by shopfront
fronts = [(k, r) for k, rows in kit.items() if re.match('Ground_(Cafe|Rest|Heritage|Modern)', k) for r in rows]; rng.shuffle(fronts); special = collections.defaultdict(list); patios = []
def spaced(kind, p, d):
    if any(np.hypot(*(p - q)) < d for q in special[kind]): return False
    return True
for k, r in fronts:
    p0 = np.array(r[:2]) / 100; yaw = r[3]; a = math.radians(yaw); u, n = np.array([math.cos(a), math.sin(a)]), np.array([-math.sin(a), math.cos(a)]); at = lambda x, y: p0 + u * x * r[4] + n * y; d, j = lane_t.query(p0); s = str(lane_name[j])
    if d > 24 or not MAIN.match(s): continue
    shop = bool(SHOPPING.match(s))
    if 'Heritage' in k or 'Modern' in k:                          # stalls and bikes beside shops
        for kind, gap in (('FlowerStall', 170), ('FruitStand', 170), ('HotDogCart', 190), ('BikeDock', 260)):
            if not spaced(kind, p0, gap): continue
            for x, y in ((-1.9, 1.15), (1.9, 1.15), (-1.9, 1.6), (0, 3.6)) if kind != 'BikeDock' else ((0, 3.6), (0, 4.4), (0, 2.8)):
                if put(kind, at(x, y), yaw) is not None:
                    special[kind].append(p0)
                    if kind == 'HotDogCart': put('QueueRail', at(x, y) + u * 2.75, yaw) is not None or put('QueueRail', at(x, y) - u * 2.75, yaw + 180)
                    break
            else: continue
            break
        continue
    if rng.random() > (.4 if shop else .12): continue
    colour = random.Random(f'{p0[0] // 9}{p0[1] // 9}').choice(TINT['TableForTwo']); got = 0
    for x, y, kind in ((1.0, 1.35, 'TableForFour'), (.95, .8, 'TableForTwo'), (.95, 1.75, 'TableForTwo'), (.95, 2.7, 'TableForTwo')):
        if kind == 'TableForFour' and rng.random() < .55 or got > 1: continue
        q = at(x, y); z = put(kind, q, yaw, colour)
        if z is None: continue
        got += 1; seat = [(u * i * .6, i) for i in (-1, 1)] if kind == 'TableForTwo' else [(n * i * .62 + u * o, i) for i in (-1, 1) for o in (-.3, .3)]
        if rng.random() < .32:
            for v, i in rng.sample(seat, 1 if rng.random() < .6 else 2): sit(q + v, z, yaw + (90 if kind == 'TableForFour' else 0) + (180 if i > 0 else 0))
    if got:
        patios.append((p0, s, got))
        if rng.random() < .5: put('PatioHeater', at(-.22, 1.75), yaw)
        if rng.random() < .55: put('MenuStand', at(-.25, .75), yaw)
    elif rng.random() < .2: put('StackedChairs', at(1.2, .75), yaw, colour)
# ---- views from the road
views = {}; T = cKDTree(np.array([p for p, _, _ in patios])); used = []; ends = np.array([sh.Point(p).distance(sh.Point(0, 0)) for p, *_ in patios])
for tag, want in (('egranville', 'Granville'), ('erobson', 'Robson'), ('edavie', 'Davie'), ('edenman', 'Denman'), ('ewater', 'Water|W Cordova'), ('ealberni', 'Alberni')) + tuple((f'e{k.lower()}', k) for k in ('FlowerStall', 'FruitStand', 'HotDogCart', 'BikeDock')):
    c = [p for p, s, _ in patios if re.match(want, s)] or special.get(want, [])
    if not len(c): continue
    p = np.array(max(c, key=lambda q: len(T.query_ball_point(q, 14)))); j = lane_t.query(p)[1]; e = lane_pts[min(j + 1, len(lane_pts) - 1)] - lane_pts[j]
    if not .5 < np.hypot(*e) < 2.5: e = lane_pts[j] - lane_pts[j - 1]
    e = e / np.hypot(*e); car = lane_pts[j] - e * 10; z = float(np.ravel(RS.z_at(car[None]))[0]); q = p - car; views[tag[:12]] = [f'{car[0] * 100:.0f} {car[1] * 100:.0f} {z * 100 + 60:.0f} {math.degrees(math.atan2(e[1], e[0])):.0f}', f'150,0,130,{(q @ e) * 100:.0f},{(q @ np.array([-e[1], e[0]])) * 100:.0f},40,60', f'{want}: patios and stalls']
(OUT / 'street.json').write_text(json.dumps(dict(pieces=PIECES, remove=[], feet=feet), separators=(',', ':'))); (OUT / 'views_street.json').write_text(json.dumps(views, indent=1))
# ---- checks from the saved file
J = load(OUT / 'street.json'); G = [sh.Polygon(f) for f in J['feet']]; t = sh.STRtree(G); i, j = t.query(G, predicate='intersects'); C = [sh.Point(c) for c in np.array([r[:2] for k, v in J['pieces'].items() if 'Ped' not in k for r in v]) / 100]; P = np.array([(c.x, c.y) for c in C]); Z = np.array([r[2] for k, v in J['pieces'].items() if 'Ped' not in k for r in v]) / 100
say('copies', sum(map(len, J['pieces'].values())), {k: len(v) for k, v in J['pieces'].items()}); say('turned down', dict(no)); say('overlaps', int((i < j).sum()), 'nearest lane centre', round(min(g.distance(LN.geometries[int(np.atleast_1d(LN.query_nearest(g))[0])]) for g in G), 2), 'least free width for walkers', round(min(widths_), 2), 'height against ground', np.round([np.min(Z - surface(P)[0]), np.max(Z - surface(P)[0])], 3)); say('patios by street', dict(collections.Counter(s for _, s, _ in patios))); say('views', list(views))
from PIL import Image, ImageDraw
im = Image.new('RGB', (1400, 1400), (236, 232, 222)); dr = ImageDraw.Draw(im); pics = [c for w in ('Granville', 'Robson', 'Denman', 'Water') for c in [[p for p, s, _ in patios if s.startswith(w)]] if c]
for m, c in enumerate(pics):
    c = max(c, key=lambda q: len(T.query_ball_point(q, 14))); ox, oy = 700 * (m % 2), 700 * (m // 2); box = sh.box(*(c - 17), *(c + 17)); f = lambda g: [((x - c[0] + 17.5) * 20 + ox, (y - c[1] + 17.5) * 20 + oy) for x, y in sh.get_coordinates(g)]
    for tr, col in ((sh.STRtree(sh.get_parts(ROADS.intersection(box))), (150, 150, 155)), (BT, (196, 160, 130)), (SP, (170, 200, 240)), (DT_, (250, 220, 120)), (t, (200, 40, 40))):
        for g in tr.geometries[tr.query(box)]:
            for h in sh.get_parts(g.intersection(box)):
                if h.geom_type == 'Polygon' and not h.is_empty: dr.polygon(f(h.exterior), fill=col)
    dr.point(f(sh.multipoints(prop[(np.abs(prop - c) < 17).all(1)])), fill=(0, 90, 0))
im.save(OUT / 'street_check.png'); say('done')
