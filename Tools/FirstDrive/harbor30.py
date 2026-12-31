"""Generate Phase 3 (Drive30) Living Vancouver Harbor & Sky original CAD $0 procedural meshes (in Unreal cm):
1. TransLink SeaBus Catamaran (SM_SeaBus_Body / Glass / Glow) - 34 m twin-hull Burrard Inlet ferry!
2. Harbour Air De Havilland Beaver Floatplane (SM_Floatplane_Body / Trim) - yellow-blue coastal seaplane!
3. False Creek Aquabus Mini-Ferry (SM_Aquabus_Body / Glass) - colorful False Creek foot ferry!
"""
from collections import defaultdict
import json
from pathlib import Path

meshes = defaultdict(lambda: dict(v=[], t=[]))


def add_quad(key, p0, p1, p2, p3):
    m = meshes[key]
    base = len(m['v'])
    for p in (p0, p1, p2, p3):
        m['v'].append([round(float(p[0]), 1), round(float(p[1]), 1), round(float(p[2]), 1)])
    m['t'].append([base, base + 1, base + 2])
    m['t'].append([base, base + 2, base + 3])


def add_box(key, x0, x1, y0, y1, z0, z1):
    if x0 > x1: x0, x1 = x1, x0
    if y0 > y1: y0, y1 = y1, y0
    if z0 > z1: z0, z1 = z1, z0
    add_quad(key, (x1, y0, z0), (x1, y0, z1), (x1, y1, z1), (x1, y1, z0))
    add_quad(key, (x0, y1, z0), (x0, y1, z1), (x0, y0, z1), (x0, y0, z0))
    add_quad(key, (x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1))
    add_quad(key, (x1, y0, z0), (x0, y0, z0), (x0, y0, z1), (x1, y0, z1))
    add_quad(key, (x0, y0, z1), (x0, y1, z1), (x1, y1, z1), (x1, y0, z1))
    add_quad(key, (x0, y1, z0), (x0, y0, z0), (x1, y0, z0), (x1, y1, z0))


def main():
    # 1. TransLink SeaBus Catamaran (34 m x 12.6 m x 6.5 m)
    for sy in (-460, 460):
        add_box('SeaBus_Body', -1700, 1700, sy - 165, sy + 165, -80, 180)  # Twin aluminum catamaran hulls
    add_box('SeaBus_Body', -1560, 1560, -610, 610, 160, 290)               # Main passenger deck apron
    add_box('SeaBus_Body', -1440, 1440, -560, 560, 480, 560)               # Upper roof overhang
    add_box('SeaBus_Body', -360, 360, -240, 240, 560, 710)                 # Elevated central wheelhouse bridge
    add_box('SeaBus_Glass', -1460, 1460, -580, 580, 290, 485)              # Warm glowing panoramic passenger cabin!
    add_box('SeaBus_Glass', -340, 340, -255, 255, 585, 685)                # Bridge windows
    add_box('SeaBus_Glow', 1550, 1585, -360, 360, 495, 545)                # Front & rear LED beacon bars
    add_box('SeaBus_Glow', -1585, -1550, -360, 360, 495, 545)

    # 2. Harbour Air De Havilland Beaver Floatplane (11 m long x 15 m wingspan!)
    add_box('Floatplane_Body', -560, 460, -86, 86, 175, 315)               # Bright coastal yellow fuselage
    add_box('Floatplane_Body', -140, 130, -760, 760, 315, 345)             # High straight coastal wing
    add_box('Floatplane_Body', -560, -440, -240, 240, 265, 285)            # Horizontal tailplane
    add_box('Floatplane_Body', -560, -455, -14, 14, 285, 445)              # Vertical tail fin
    add_box('Floatplane_Trim', 455, 515, -62, 62, 185, 295)                # Dark radial engine cowling
    add_box('Floatplane_Trim', 515, 526, -125, 125, 228, 252)              # Spinning propeller disc bar
    for sy in (-175, 175):
        add_box('Floatplane_Trim', -380, 380, sy - 42, sy + 42, 0, 78)     # Twin amphibious pontoons/floats!
        add_box('Floatplane_Trim', -140, 120, sy - 10, sy + 10, 78, 195)   # Float struts

    # 3. False Creek Aquabus Mini-Ferry (7.8 m x 2.9 m colorful rainbow ferry)
    add_box('Aquabus_Body', -390, 390, -145, 145, -30, 110)
    add_box('Aquabus_Body', -310, 310, -135, 135, 230, 265)
    add_box('Aquabus_Glass', -320, 320, -140, 140, 110, 232)

    out = Path(__file__).with_name('harbor30.json')
    out.write_text(json.dumps({k: v for k, v in meshes.items()}), encoding='utf8')
    print(f"Wrote {out} ({sum(len(v['t']) for v in meshes.values())} tris across {len(meshes)} parts)")


if __name__ == '__main__':
    main()
