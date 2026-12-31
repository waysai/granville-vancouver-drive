"""Generate Phase 3 (Drive24) procedural Vancouver TransLink Mark III SkyTrain car meshes (in Unreal cm).

Brushed stainless steel + TransLink cobalt-blue livery (16.8 m long x 2.68 m wide x 3.18 m tall),
warm illuminated panoramic passenger windows, bright LED headlights, and red tail lamps.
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
    # Brushed stainless steel hull (X: -830..+830 cm, Y: -134..+134 cm, Z: 48..320 cm)
    add_box('Body', -830, 830, -134, 134, 48, 152)
    add_box('Body', -830, 830, -130, 130, 272, 318)
    add_box('Body', -620, 620, -104, 104, 318, 336)  # Roof HVAC pod
    # Sleek TransLink cobalt-blue + charcoal lower bogie skirt & stripes
    add_box('Stripe', -834, 834, -136, 136, 98, 136)
    add_box('Stripe', -760, 760, -118, 118, 12, 50)   # Underbody traction bogies
    for px in (-830, -560, -280, 0, 280, 560, 814):
        add_box('Body', px, px + 18, -134, 134, 152, 274)
    # Warm glowing panoramic passenger cabin windows + front/rear windshields
    add_box('Glass', -812, 812, -132.5, 132.5, 156, 268)
    add_box('Glass', 822, 836, -116, 116, 146, 268)
    add_box('Glass', -836, -822, -116, 116, 146, 268)
    # Bright front LED headlights & rear crimson tail clusters
    for sy in (-96, 62):
        add_box('Lights', 831, 838, sy, sy + 34, 72, 92)
        add_box('TailLights', -838, -831, sy, sy + 34, 72, 92)
    add_box('Lights', 831, 838, -68, 68, 282, 302)  # Glowing destination bar

    out = Path(__file__).with_name('skytrain24.json')
    out.write_text(json.dumps({k: v for k, v in meshes.items()}), encoding='utf8')
    print(f"Wrote {out} ({sum(len(m['t']) for m in meshes.values())} tris)")


if __name__ == '__main__':
    main()
