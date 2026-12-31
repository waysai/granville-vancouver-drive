"""Compares what Unreal received (Saved/Gfx/duet_import.json) with Duet's own manifests: size, triangles per level, slots, collision boxes."""
import json, re
R = json.load(open('Saved/Gfx/duet_import.json')); bad = 0
for n, r in R.items():
    w = r['want']; e = []; s = [(b - a) / 100 for a, b in zip(r['min'], r['max'])]
    if n.startswith('SM_CarP_'):
        b = R[n.replace('CarP', 'Car')]
        if len(r['slots']) != 7 or len(r['tris']) != 3 or r['boxes'] != b['boxes'] or r['tris'][0] <= b['tris'][0]: e.append(('joined', r['tris'], r['slots'], r['boxes']))
    else:
        low = {k.lower(): v for k, v in w.items() if k}; tri = [int(float(low[f'tris_lod{i}'])) for i in range(3)]
        if any(abs(a - b) > 72 for a, b in zip(r['tris'], tri)):   # Unreal drops a few zero-size triangles
            e.append(('tris', r['tris'], tri))
        size = next((v for k, v in low.items() if k.startswith('size_m')), None); ws = [float(x) for x in re.findall(r'\d+\.?\d*', size)] if size else [None, float(low['length_m(y)']), None] if low.get('length_m(y)') else None
        if ws and any(b is not None and abs(a - b) > .03 for a, b in zip(s, ws)): e.append(('size', [round(x, 2) for x in s], ws))
        if len(re.findall(r'\b(?:Skin|Top|Bottom|Extra|Body|Trim|Glass|GlowFront|GlowRear|Glow|Leaves)\b', next(v for k, v in low.items() if k.startswith('slots')))) != len(r['slots']): e.append(('slots', r['slots'], next(v for k, v in low.items() if k.startswith('slots'))))
        c = low['collision']
        if ('UBX' in c or 'box' in c.lower()) and not r['boxes'] and 'no ' not in c.lower(): e.append(('collision', r['boxes'], c[:60]))
    bad += bool(e); print(f"{n[3:]:36} z{r['min'][2]:7} tris {r['tris']} boxes {r['boxes']}", *e)
print(len(R), 'assets', bad, 'with differences')
