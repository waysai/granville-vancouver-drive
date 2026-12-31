"""Export an annotated plan of the actual generated box footprints."""
from pathlib import Path
from roads import ROWS, COLS, angle, start, unit
from check_map import verify

p, walks, objects = verify()
origin = p["ROBSON HOWE"]
axis = unit(p["ROBSON SEYMOUR"]-origin)
def xy(v):
    z = (v-origin)/axis
    return f"{z.real:.2f} {z.imag:.2f}"

svg = ['''<svg xmlns="http://www.w3.org/2000/svg" viewBox="-132 -110 390 1000" width="585" height="1500">
<rect x="-132" y="-110" width="390" height="1000" fill="#101923"/>
<g font-family="Segoe UI, sans-serif" fill="#e5eef3">
<text x="-110" y="-75" font-size="23" font-weight="bold">Granville / 01</text>
<text x="-110" y="-53" font-size="11">Vancouver   ·   10 blocks   /   18 junctions</text>
<rect x="-12" y="-12" width="228" height="848" fill="#263745"/>''']
for box in objects:
    w,h,z = box.size
    color = "#92aab3" if box in walks else ("#486679" if z<17 else "#385266")
    svg.append(f'<rect transform="translate({xy(box.center)}) rotate({box.yaw-angle(axis):.3f})" x="{-w/2:.2f}" y="{-h/2:.2f}" width="{w:.2f}" height="{h:.2f}" fill="{color}"/>')
for row in ROWS:
    svg.append(f'<text transform="translate({xy(p[row+" HOWE"])})" x="-22" y="4" font-size="12" text-anchor="end">{row.title()}</text>')
for col in COLS:
    svg.append(f'<text transform="translate({xy(p["ROBSON "+col])})" y="-22" font-size="12" text-anchor="middle">{col.title()}</text>')
route = ["ROBSON GRANVILLE","SMITHE GRANVILLE","NELSON GRANVILLE","NELSON SEYMOUR","SMITHE SEYMOUR","ROBSON SEYMOUR"]
points = " ".join(xy(p[k]) for k in route)
svg.append(f'<polyline points="{points}" stroke="#69e4ca" stroke-width="3" fill="none" stroke-linejoin="round"/>')
svg.append(f'<path transform="translate({xy(start(p)[0])})" d="M0 8 L-6 -6 L0 -3 L6 -6Z" fill="#ffc666"/>')
svg.append(f'<circle transform="translate({xy(p["SMITHE GRANVILLE"])})" r="7" fill="none" stroke="#ffc666" stroke-width="2"/>')
svg.append('''<text x="-110" y="855" font-size="11" fill="#69e4ca">Proposed test route</text>
<text x="5" y="855" font-size="11" fill="#ffc666">Start and showcase junction</text>
<text x="-110" y="876" font-size="9">City of Vancouver street data   ·   Illustrative building footprints</text></g></svg>''')
Path(__file__).resolve().parents[1].joinpath("Blockout.svg").write_text("\n".join(svg), encoding="utf8")
