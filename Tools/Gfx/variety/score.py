"""Repetition score, old city against new. Lower repetition and more looks nearby are better.
Run: uv run --no-project --with numpy --with scipy --with "shapely>=2.1" --with pillow python Tools/Gfx/variety/score.py   -> score47.json
Import: score(looks, polygons, street_points) works for any list of looks, one per building.
Look, old city = its one wall material (Stone or Slate). Look, new city = type + wall + named tint. "plain" ignores the tint, as a stricter test.
"""
import json
from collections import Counter, defaultdict
import numpy as np, shapely as sh
from identities import DT, HERE, load, read_floors, roads
MAIN = ('Robson St', 'Granville St', 'Water St', 'Davie St', 'Denman St', 'W Georgia St', 'Burrard St', 'W Hastings St', 'W Pender St', 'E Pender St')


def street_points(rd, step=40):
    out = defaultdict(list)
    for name, l in rd:
        if name in MAIN: out[name] += list(sh.line_interpolate_point(l, np.arange(0, l.length, step)))
    return out


def score(looks, polys, streets, touch=1.0, radius=150.0):
    tree = sh.STRtree(polys); a, b = tree.query(polys, predicate='dwithin', distance=touch); pairs = [(i, j) for i, j in zip(a, b) if i < j]; per = {}
    for name, p in streets.items():
        q = tree.query(np.array(p), predicate='dwithin', distance=radius); near = defaultdict(set)
        for i, j in q.T: near[i].add(looks[j])
        per[name] = round(float(np.mean([len(near[i]) for i in near])), 2) if near else 0
    pts = sum(len(p) for p in streets.values())
    return dict(touching_pairs=len(pairs), touching_same_look=round(sum(looks[i] == looks[j] for i, j in pairs) / len(pairs), 4), looks_within_150m=round(sum(per[k] * len(streets[k]) for k in per) / pts, 2),
                most_common_look=round(Counter(looks).most_common(1)[0][1] / len(looks), 4), different_looks=len(set(looks)), looks_by_street=per)


def main():
    shells = load(DT / 'shells.json'); polys = np.array([sh.Polygon(s['outline']) for s in shells]); rows = load(HERE / 'buildings47.json')['buildings']; assert [r['id'] for r in rows] == [s['id'] for s in shells]
    st = street_points(roads()); old = read_floors(shells)[1]
    out = dict(old=score(old, polys, st), new=score([(r['type'], r['wall'], r['tint_name']) for r in rows], polys, st), new_plain=score([(r['type'], r['wall']) for r in rows], polys, st))
    (HERE / 'score47.json').write_text(json.dumps(out, indent=1), encoding='utf8')
    for k in out['old']: print('%-22s' % k, *(f'{n}: {out[n][k]}' for n in out), sep='  ')
    assert out['new']['touching_same_look'] == 0 and out['new']['most_common_look'] < .03 and out['new']['looks_within_150m'] >= 6


if __name__ == '__main__': main()
