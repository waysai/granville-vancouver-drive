"""Compares what Unreal received (Saved/Gfx/kit_import.json) with the kit's own manifest."""
import json, sys
R = json.load(open(sys.argv[1] if len(sys.argv) > 1 else 'Saved/Gfx/kit_import.json')); bad = 0
for n, r in R.items():
    w = r['want']; s = [(b - a) / 100 for a, b in zip(r['min'], r['max'])]; ws = [float(w[k]) for k in ('width_m', 'depth_m', 'height_m')]; wt = [int(w['tris_lod0'])] + ([int(w['tris_lod1'])] if w['tris_lod1'] else []); wl = [x.split('=')[0] for x in w['slots'].split(';')]; wc = int(w['collision'].split('x')[-1]) if 'box' in w['collision'] else 0; e = []
    if max(abs(a - b) for a, b in zip(s, ws)) > .011: e.append(('size', s, ws))
    if r['tris'] != wt: e.append(('tris', r['tris'], wt))
    if r['slots'] != wl: e.append(('slots', r['slots'], wl))
    if r['boxes'] + r['convex'] != wc: e.append(('collision', r['boxes'], r['convex'], wc))
    bad += bool(e); print(n[7:], r['min'], r['max'], *e)
print(len(R), 'pieces', bad, 'with differences')
