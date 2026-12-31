"""Generate Phase 6 (Drive21) procedural Vancouver TransLink Trolleybus meshes (in Unreal cm).

White-blue-yellow New Flyer E40LFR proportions (12.2 m long x 2.55 m wide x 3.15 m body height)
with twin angled roof trolley poles rising to z = 568 cm to meet our overhead catenary wires!
Strict UE 5.9 left-handed outward winding: (p2 - p0) x (p1 - p0).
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
    if x0 > x1:
        x0, x1 = x1, x0
    if y0 > y1:
        y0, y1 = y1, y0
    if z0 > z1:
        z0, z1 = z1, z0
    add_quad(key, (x1, y0, z0), (x1, y0, z1), (x1, y1, z1), (x1, y1, z0))
    add_quad(key, (x0, y1, z0), (x0, y1, z1), (x0, y0, z1), (x0, y0, z0))
    add_quad(key, (x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1))
    add_quad(key, (x1, y0, z0), (x0, y0, z0), (x0, y0, z1), (x1, y0, z1))
    add_quad(key, (x0, y0, z1), (x0, y1, z1), (x1, y1, z1), (x1, y0, z1))
    add_quad(key, (x0, y1, z0), (x0, y0, z0), (x1, y0, z0), (x1, y1, z0))


def add_pole(key, p0, p1, hw=3.0):
    """Slender 4-sided trolley pole beam from p0 to p1."""
    x0, y0, z0 = p0
    x1, y1, z1 = p1
    # Horizontal & vertical offset prism
    add_quad(key, (x0, y0 - hw, z0), (x0, y0 + hw, z0), (x1, y1 + hw, z1), (x1, y1 - hw, z1))
    add_quad(key, (x0, y0 + hw, z0), (x0, y0 - hw, z0), (x1, y1 - hw, z1), (x1, y1 + hw, z1))
    add_quad(key, (x0, y0, z0 - hw), (x0, y0, z0 + hw), (x1, y1, z1 + hw), (x1, y1, z1 - hw))
    add_quad(key, (x0, y0, z0 + hw), (x0, y0, z0 - hw), (x1, y1, z1 - hw), (x1, y1, z1 + hw))


def main():
    # Main white-silver TransLink bus hull (X: -610..+610 cm, Y: -126..+126 cm, Z: 32..312 cm)
    add_box('Body', -608, 608, -126, 126, 34, 148)        # Lower skirt & body belt
    add_box('Body', -608, 608, -124, 124, 268, 314)       # Upper roof fascia & HVAC cowling
    add_box('Body', -340, 280, -96, 96, 314, 336)         # Roof electric trolley equipment pod
    # Pillars between side windows
    for px in (-608, -420, -240, -60, 120, 300, 480, 594):
        add_box('Body', px, px + 16, -126, 126, 148, 270)
    # TransLink signature cobalt-blue lower stripe & dark wheel wells (Stripe)
    add_box('Stripe', -610, 610, -128, 128, 86, 126)      # TransLink blue side/front/rear stripe
    add_box('Stripe', -610, 610, -128, 128, 28, 44)       # Lower rubber bumper skirt
    # 4 bus wheels (dark rubber cylinders approximated as sleek 8-sided hubs/boxes inside wheel wells)
    for wx in (-370, 355):
        for sgn in (-1, 1):
            y0, y1 = sorted((sgn * 96, sgn * 124))
            add_box('Stripe', wx - 48, wx + 48, y0, y1, 0, 96)
    # Twin roof trolley poles rising cleanly from equipment pod (x=-120, z=336) back/up to overhead catenary (x=-540, z=568)!
    for sy in (-32, 32):
        add_pole('Stripe', (-110, sy, 336), (-535, sy, 568), hw=2.6)
        add_box('Stripe', (-545), (-525), sy - 8, sy + 8, 562, 574)  # Carbon collector shoe

    # Panoramic warm-lit tinted cabin windows + windshield (Glass)
    add_box('Glass', -596, 596, -124.5, 124.5, 150, 266)
    add_box('Glass', 596, 611, -118, 118, 128, 268)       # Front panoramic windshield

    # Glowing amber destination LED header ("10 GRANVILLE") + crisp headlights + rear red tailbar (Lights)
    add_box('Lights', 606, 614, -84, 84, 276, 302)        # Amber front route header sign
    add_box('Lights', 606, 613, -112, -74, 58, 76)        # Left headlight
    add_box('Lights', 606, 613, 74, 112, 58, 76)          # Right headlight
    add_box('TailLights', -613, -606, -114, -76, 68, 102) # Left rear red cluster
    add_box('TailLights', -613, -606, 76, 114, 68, 102)   # Right rear red cluster
    add_box('TailLights', -613, -606, -108, 108, 286, 296)# High rear red marker bar

    out = Path(__file__).with_name('transit21.json')
    out.write_text(json.dumps({k: v for k, v in meshes.items()}), encoding='utf8')
    total_t = sum(len(m['t']) for m in meshes.values())
    print(f'Wrote {out} ({total_t} tris across {len(meshes)} parts)')
    for k, m in meshes.items():
        print(f'  {k:12s}: {len(m["v"]):4d} verts, {len(m["t"]):4d} tris')


if __name__ == '__main__':
    main()
