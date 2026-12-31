"""Vector overview of streets actually staged in Drive08."""
import json
from pathlib import Path
here=Path(__file__).resolve().parent
lanes=json.loads((here.parents[1]/'Content/Yaletown/Data/downtown.json').read_text())['lanes']
shells=json.loads((here/'shells.json').read_text())
svg=['''<svg xmlns="http://www.w3.org/2000/svg" viewBox="-1950 -2660 3800 3420">
<rect x="-1950" y="-2660" width="3800" height="3420" fill="#091822"/>
<style>text{font-family:Segoe UI,Arial,sans-serif;fill:#ecf7ff} .label{font-size:43px;font-weight:bold;paint-order:stroke;stroke:#091822;stroke-width:12;stroke-linejoin:round}</style>
<text x="-1770" y="-2450" font-size="98" font-weight="bold">Vancouver  /  Free drive</text>
<text x="-1760" y="-2345" font-size="45" fill="#96afbb">DRIVE 08    •    78 km of mapped street centrelines    •    North up</text>''']
for shell in shells:
    points=' '.join(f'{x:.0f},{y:.0f}' for x,y in shell['outline'])
    svg.append(f'<polygon points="{points}" fill="#203b4e"/>')
for lane in sorted(lanes,key=lambda l:not l['from'].startswith('dt')):
    points=' '.join(f'{x/100:.1f},{y/100:.1f}' for x,y,z in lane['pts'])
    color,width=('#8cacca',6) if lane['from'].startswith('dt') else ('#35efbe',10)
    svg.append(f'<polyline points="{points}" fill="none" stroke="{color}" stroke-width="{width}" stroke-linecap="round"/>')
for i,(x,y,name) in enumerate([(-120,-1047,'Robson'),(1223,-1019,'Water'),(592,10,'Pacific'),(-793,-1713,'West End'),(0,0,'Yaletown')],1):
    svg.append(f'<circle cx="{x}" cy="{y}" r="17" fill="#ffad4c" stroke="#091822" stroke-width="6"/><text class="label" x="{x+28}" y="{y-14}">{i}  {name}</text>')
svg.append('''<path d="M-1750 410v30h500v-30" stroke="#eaf3fc" stroke-width="6" fill="none"/><text x="-1560" y="390" font-size="42">500 m</text>
<text x="-1750" y="570" font-size="44">Mint  /  Detailed core      •      Blue  /  Blockout      •      Amber  /  F7 travel stops</text>
<text x="-1750" y="670" font-size="31">City of Vancouver OGL   ·   NRCan HRDEM OGL Canada   ·   © OpenStreetMap contributors ODbL   ·   Game prototype</text></svg>''')
(here/'Downtown.svg').write_text('\n'.join(svg),encoding='utf8')
