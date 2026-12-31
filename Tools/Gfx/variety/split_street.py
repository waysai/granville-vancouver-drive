"""Cuts geo_street.json into one file per mesh (Saved/Gfx/variety/street/), so the editor never holds all of it at once. Run after geo_street.py."""
import json, pathlib
H = pathlib.Path(__file__).parent; O = H.parents[2] / 'Saved/Gfx/variety/street'; O.mkdir(parents=True, exist_ok=True); [p.unlink() for p in O.glob('*.json')]
d = json.loads((H / 'geo_street.json').read_text()); m = d.pop('meshes'); d['info'] = {}
for k, x in m.items(): (O / f'{k}.json').write_text(json.dumps(x)); d['info'][k] = dict(t=len(x['t']), tint='uv3' in x and 'col' in x)
(O / '_index.json').write_text(json.dumps(d)); print(len(m), 'meshes')
