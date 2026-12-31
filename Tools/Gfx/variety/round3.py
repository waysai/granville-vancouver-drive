"""Round 3 inputs, run after geo_unique.py and geo_extras.py: building colours, buildings replaced by a unique model, walls left blank for a mural, and street kits without the nine unique buildings that bring their own ground floor.
Then: VAR_R3=1 geo_skin.py, geo_roofs.py, geo_depth.py   and layer49.py.   uv run --no-project --with numpy --with "shapely>=2.1" python Tools/Gfx/variety/round3.py"""
import json
from pathlib import Path
import numpy as np, shapely as sh
H = Path(__file__).resolve().parent; ROOT = H.parents[2]; load = lambda p: json.loads(Path(p).read_text(encoding='utf8')); dump = lambda n, d: (H / n).write_text(json.dumps(d, separators=(',', ':')))
U, X, D = load(H / 'geo_unique.json'), load(H / 'geo_extras.json'), load(H / 'buildings47.json'); gone = set(U['replace']); drop = set(U['drop_kits']); blank = [w for w in X['blank'] if w[0] not in gone]
for b, r in U['rows'].items(): D['buildings'][int(b)].update(r)
for b in D['buildings']:      # whole floors up to the roof, so low buildings do not end in a blank strip above the shops
    up = b['height'] - b['ground_h'] - .4; n = max(1, round(up / b['floor_h'])); f = up / n
    if b['win'] >= 0 and f >= 2.4 and .72 < f / b['floor_h'] < 1.3: b['floor_h'] = round(f, 3)
dump('buildings49.json', D); dump('excluded49.json', sorted(set(load(H / 'excluded.json')) | gone)); dump('blank49.json', blank)
dump('kit_top49.json', {'walls': [w for w in load(H / 'kit_top.json')['walls'] if w[0] not in drop and [w[0], w[1]] not in blank] + [[*w, 999] for w in blank]})
S = load(ROOT / 'Tools/Downtown/shells.json'); poly = [sh.make_valid(sh.Polygon(s['outline'])) for s in S]; tree = sh.STRtree(poly); IN = ROOT / 'Saved/Gfx/variety/street'; OUT = ROOT / 'Saved/Gfx/variety/street49'; OUT.mkdir(exist_ok=True); [p.unlink() for p in OUT.glob('*.json')]
zone = {b: poly[b].buffer(2.4) for b in gone}; index = load(IN / '_index.json'); cut = {}
for k in index['info']:
    who = gone if k.startswith('StreetNew') else drop; d = load(IN / f'{k}.json'); v = np.array(d['v'], float) / 100; t = np.array(d['t'], int).reshape(-1, 3); c = v[t].mean(1); hit = np.zeros(len(t), bool)
    for b in who:
        z = zone[b]; x0, y0, x1, y1 = z.bounds; i = np.flatnonzero((c[:, 0] > x0) & (c[:, 0] < x1) & (c[:, 1] > y0) & (c[:, 1] < y1) & (c[:, 2] < S[b]['roof'] + 1))
        if len(i):
            p = sh.points(c[i, :2]); i, p = i[sh.contains(z, p)], p[sh.contains(z, p)]
            if len(i): hit[i[tree.nearest(p) == b]] = True; hit[i[sh.contains(poly[b], p)]] = True
    if hit.any() or k.startswith('StreetNew'):
        ids, inv = np.unique(t[~hit], return_inverse=True); (OUT / f'{k}.json').write_text(json.dumps({f: ([x[i] for i in ids] if f != 't' else inv.reshape(-1, 3).tolist()) for f, x in d.items()}))
        if hit.any(): cut[k] = int(hit.sum())
print('blank walls', len(blank), 'replaced', len(gone), 'street meshes cut', len(cut), 'triangles', sum(cut.values()))
# signs, valances and shop props of the same nine buildings, and the two older theatre signs that would stand through the new theatre
G46 = load(ROOT / 'Tools/Gfx/geo46.json')['meshes']; other = {}; theatre = {1735: poly[1735].buffer(8)}; near9 = {b: poly[b].buffer(3.2) for b in drop}
for path, pre in ((ROOT / 'Tools/Gfx/geo46.json', 'Gfx46_'), (ROOT / 'Tools/Downtown/districts13.json', 'District13_')):
    for k, d in load(path)['meshes'].items():
        kind = k.split('_')[0]; big = kind.startswith(('Marquee', 'Neon')); Z = theatre if big else near9 if kind in ('ShopSign', 'Valance', 'Prop') else None
        if not Z: continue
        d = G46.get('Swap_' + pre + k, d)      # the version now in the map
        v = np.array(d['v'], float) / 100; t = np.array(d['t'], int).reshape(-1, 3); c = v[t].mean(1); hit = np.zeros(len(t), bool)
        for b, z in Z.items():
            p = sh.points(c[:, :2]); hit |= sh.contains(z, p) & (tree.nearest(p) == b) & (c[:, 2] < S[b]['roof'] + 8)
        if hit.any(): ids, inv = np.unique(t[~hit], return_inverse=True); (OUT / f'Other_{pre}{k}.json').write_text(json.dumps({f: ([x[i] for i in ids] if f != 't' else inv.reshape(-1, 3).tolist()) for f, x in d.items() if isinstance(x, list)})); other[pre + k] = int(hit.sum())
print('signs and props cut', other)
