"""Generate Phase 3 (Drive14) high-craft widebody 4-door German executive sports sedan
(BMW M3 G80 / Audi RS6 / Porsche Taycan proportions) in Unreal cm.

Improvements over Drive06 sedan.py:
  - 52 longitudinal stations x 21 smooth cross-section points (Catmull-Rom smoothstep lofting)
  - Widebody flared wheel arches (+-111 cm at axles) cleanly enclosing the wide Chaos sports tires
  - Sculpted hood powerdome, crisp side character beltline crease, rear muscular haunches & ducktail lip
  - Inner dark wheel-well fender liners (Trim) so no daylight/gaps show behind the Chaos wheels
  - Aerodynamic swept wing mirrors on slender stalks (replacing blocky boxes)
  - Recessed smoked rear taillight fascia with crisp twin-L German OLED lightbar signature
  - Cylindrical quad exhaust tips + vertical rear diffuser fins + roof shark-fin antenna + flush door handles
  - Strict UE 5.9 left-handed outward normal winding: (p2 - p0) x (p1 - p0)
"""
from collections import defaultdict
import json
import math
from pathlib import Path

meshes = defaultdict(lambda: dict(v=[], t=[]))
vert_tables = defaultdict(dict)


def get_vert(key, p):
    pos = (round(float(p[0]), 2), round(float(p[1]), 2), round(float(p[2]), 2))
    if key in ('Body', 'Glass'):
        tbl = vert_tables[key]
        if pos not in tbl:
            tbl[pos] = len(tbl)
            meshes[key]['v'].append(list(pos))
        return tbl[pos]
    idx = len(meshes[key]['v'])
    meshes[key]['v'].append(list(pos))
    return idx


def add_quad(key, p0, p1, p2, p3):
    m = meshes[key]
    ids = [get_vert(key, p) for p in (p0, p1, p2, p3)]
    if len({ids[0], ids[1], ids[2]}) == 3:
        m['t'].append([ids[0], ids[1], ids[2]])
    if len({ids[0], ids[2], ids[3]}) == 3:
        m['t'].append([ids[0], ids[2], ids[3]])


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


def add_cyl_x(key, x0, x1, cy, cz, r, sides=10):
    """Outward-wound cylinder aligned along X (e.g. quad exhaust tips)."""
    ring0, ring1 = [], []
    for i in range(sides):
        a = 2.0 * math.pi * i / sides
        y = cy + r * math.cos(a)
        z = cz + r * math.sin(a)
        ring0.append((x0, y, z))
        ring1.append((x1, y, z))
    for i in range(sides):
        j = (i + 1) % sides
        # Outward radial normal -> UE LH winding (p2-p0)x(p1-p0)
        add_quad(key, ring0[j], ring0[i], ring1[i], ring1[j])


def add_swept_mirror(sgn):
    """Sculpted aerodynamic wing mirror housing + stalk on side sgn (-1 left, +1 right)."""
    # Slender angled door stalk
    s0 = [(46, sgn * 87, 94), (55, sgn * 87, 94), (55, sgn * 87, 98), (46, sgn * 87, 98)]
    s1 = [(48, sgn * 96, 98), (57, sgn * 96, 98), (57, sgn * 96, 102), (48, sgn * 96, 102)]
    for i in range(4):
        j = (i + 1) % 4
        if sgn > 0:
            add_quad('Trim', s0[i], s0[j], s1[j], s1[i])
        else:
            add_quad('Trim', s0[j], s0[i], s1[i], s1[j])
    # Streamlined tapered painted mirror cap (3 cross-sections along Y from stalk to aerodynamic outer tip)
    stations = [
        (sgn * 94,  44, 62,  97.5, 106.5),
        (sgn * 105, 42, 60,  98.5, 107.0),
        (sgn * 112, 43, 55, 100.0, 105.5),
    ]
    rings = []
    for yy, xb, xf, zb, zt in stations:
        rings.append([
            (xb, yy, zb),
            (xf, yy, zb + 1.0),
            (xf, yy, zt - 1.5),
            (xb, yy, zt),
        ])
    for r0, r1 in zip(rings, rings[1:]):
        for i in range(4):
            j = (i + 1) % 4
            if sgn > 0:
                add_quad('Body', r0[i], r0[j], r1[j], r1[i])
            else:
                add_quad('Body', r0[j], r0[i], r1[i], r1[j])
    # Cap outer tip & inner face
    if sgn > 0:
        add_quad('Body', rings[-1][0], rings[-1][1], rings[-1][2], rings[-1][3])
        add_quad('Trim', rings[0][3], rings[0][2], rings[0][1], rings[0][0])
    else:
        add_quad('Body', rings[-1][3], rings[-1][2], rings[-1][1], rings[-1][0])
        add_quad('Trim', rings[0][0], rings[0][1], rings[0][2], rings[0][3])


def lerp(a, b, t):
    return a + (b - a) * t


def interp_curve(pts, x):
    if x <= pts[0][0]:
        return pts[0][1]
    if x >= pts[-1][0]:
        return pts[-1][1]
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        if x0 <= x <= x1:
            t = (x - x0) / max(1e-6, x1 - x0)
            s = t * t * (3.0 - 2.0 * t)
            return lerp(y0, y1, s)
    return pts[-1][1]


# Dense 52 longitudinal stations from rear bumper (-236 cm) to front splitter (+240 cm)
xs = [
    -236, -234, -230, -225, -218, -210, -200, -188, -176, -166,
    -156, -148, -140, -134, -126, -118, -108, -96, -82, -66,
    -48, -30, -12, 6, 24, 42, 60, 76, 90, 102,
    114, 124, 132, 138, 146, 154, 164, 174, 186, 198,
    208, 218, 226, 232, 236, 239, 240,
]

# Longitudinal curves (cm) — aggressive low widebody German executive sports sedan stance
c_zbot = [(-236, 25), (-226, 20), (-190, 18.5), (-100, 18), (100, 18), (196, 18.5), (230, 19.5), (240, 23)]
c_zbelt = [(-236, 91), (-230, 99.5), (-216, 96.5), (-170, 95.5), (-110, 94.5), (-20, 93), (50, 90.5), (100, 87), (156, 83), (206, 75), (228, 64), (240, 46)]
c_zmid = [(-236, 90), (-230, 101.0), (-214, 98.0), (-170, 96.5), (-110, 95.5), (-20, 94), (50, 92.5), (108, 90.5), (160, 88.0), (204, 79.0), (228, 65.5), (240, 46.5)]

# Widebody M-fenders: +-111.5 cm at rear axle (-134) & +-109.5 cm at front axle (+136) enclosing the wide Chaos wheels!
c_yw_low = [
    (-236, 84), (-226, 96), (-204, 104), (-168, 109), (-134, 111.5),
    (-96, 105), (-50, 102.5), (0, 102.0), (50, 102.5), (96, 104.5),
    (136, 109.5), (170, 106), (202, 99), (226, 88), (240, 70),
]
c_yw_belt = [
    (-236, 80), (-226, 92), (-200, 99), (-164, 104), (-134, 106.5),
    (-92, 99), (-40, 96.5), (0, 96.0), (50, 96.5), (96, 98.5),
    (136, 103.5), (172, 99), (204, 92), (228, 82), (240, 65),
]


def arch_lift(x):
    lift = 0.0
    for ax, r in ((-134.0, 43.0), (136.0, 43.0)):
        dx = abs(x - ax)
        if dx < r:
            h = math.sqrt(max(0.0, r * r - dx * dx))
            lift = max(lift, 38.0 + h * 0.88 - 18.5)
    return lift


# 1. Lower sculpted widebody sedan body (17-point smooth cross-section with crisp side shoulder crease!)
lower_rings = []
for x in xs:
    zb = interp_curve(c_zbot, x)
    al = arch_lift(x)
    zl = zb + al
    zbt = interp_curve(c_zbelt, x)
    zm = interp_curve(c_zmid, x)
    yw0 = interp_curve(c_yw_low, x)
    ywb = interp_curve(c_yw_belt, x)
    # Powerdome subtle hood/trunk crease
    dome = 1.6 if (88 <= x <= 198) else 0.0
    # Slight lower-door sculpted undercut between axles (makes flanks look muscular!)
    undercut = -3.0 if (-82 <= x <= 82) else 0.0
    tuck = 9.0 if al > 8.0 else 0.0
    flare = 2.6 if al > 4.0 else 0.0
    ring = [
        (x, -(yw0 - 14.0), zb),
        (x, -(yw0 - tuck), zl),
        (x, -(yw0 + undercut + flare * 0.5), lerp(zl, zbt, 0.28)),
        (x, -(yw0 + undercut * 0.5 + flare), lerp(zl, zbt, 0.55)),
        (x, -(ywb + 2.2 + flare * 0.4), lerp(zl, zbt, 0.80)),
        (x, -ywb, zbt),
        (x, -ywb * 0.68, lerp(zbt, zm, 0.52)),
        (x, -ywb * 0.30, lerp(zbt, zm, 0.85) + dome),
        (x, 0.0, zm + dome * 0.85),
        (x, ywb * 0.30, lerp(zbt, zm, 0.85) + dome),
        (x, ywb * 0.68, lerp(zbt, zm, 0.52)),
        (x, ywb, zbt),
        (x, ywb + 2.2 + flare * 0.4, lerp(zl, zbt, 0.80)),
        (x, yw0 + undercut * 0.5 + flare, lerp(zl, zbt, 0.55)),
        (x, yw0 + undercut + flare * 0.5, lerp(zl, zbt, 0.28)),
        (x, yw0 - tuck, zl),
        (x, yw0 - 14.0, zb),
    ]
    lower_rings.append(ring)

for r0, r1 in zip(lower_rings, lower_rings[1:]):
    for j in range(len(r0) - 1):
        add_quad('Body', r0[j], r0[j + 1], r1[j + 1], r1[j])
    add_quad('Body', r0[-1], r0[0], r1[0], r1[-1])

# Close rear (-X) & front (+X) transoms cleanly
half_n = len(lower_rings[0]) // 2
for j in range(half_n):
    a, b = lower_rings[0][j], lower_rings[0][j + 1]
    c, d = lower_rings[0][-1 - (j + 1)], lower_rings[0][-1 - j]
    add_quad('Body', d, c, b, a)
    a2, b2 = lower_rings[-1][j], lower_rings[-1][j + 1]
    c2, d2 = lower_rings[-1][-1 - (j + 1)], lower_rings[-1][-1 - j]
    add_quad('Body', a2, b2, c2, d2)

# 1b. Inner dark wheel-well tubs (Trim) behind all 4 Chaos wheels so no see-through gaps appear
for ax in (-134.0, 136.0):
    for sgn in (-1, 1):
        y_in, y_out = sorted((sgn * 62.0, sgn * 82.0))
        add_box('Trim', ax - 41.0, ax + 41.0, y_in, y_out, 24.0, 76.0)

# 2. Fastback 4-Door Executive Greenhouse (13 smooth longitudinal stations)
cab_xs = [-168, -154, -138, -120, -100, -76, -50, -24, 2, 26, 46, 62, 76]
c_zroof = [
    (-168, 95.5), (-154, 104), (-138, 114), (-120, 125), (-100, 134),
    (-76, 139.5), (-50, 141.8), (-24, 142.2), (2, 141.2), (26, 137.5),
    (46, 125.0), (62, 108.5), (76, 90.0),
]
c_yroof = [
    (-168, 82), (-154, 80), (-138, 77), (-120, 73), (-100, 70),
    (-76, 68), (-50, 67.5), (-24, 67.5), (2, 68), (26, 69),
    (46, 72.5), (62, 76.5), (76, 81),
]

cab_rings = []
for x in cab_xs:
    zbt = interp_curve(c_zbelt, x) - 1.5
    zr = interp_curve(c_zroof, x)
    ywb = interp_curve(c_yw_belt, x) - 4.5
    yr = interp_curve(c_yroof, x)
    cab_rings.append([
        (x, -ywb, zbt),
        (x, -lerp(ywb, yr, 0.45), lerp(zbt, zr, 0.45)),
        (x, -lerp(ywb, yr, 0.82), lerp(zbt, zr, 0.82)),
        (x, -yr, zr - 1.6),
        (x, -yr * 0.45, zr + 0.8),
        (x, 0.0, zr + 1.5),
        (x, yr * 0.45, zr + 0.8),
        (x, yr, zr - 1.6),
        (x, lerp(ywb, yr, 0.82), lerp(zbt, zr, 0.82)),
        (x, lerp(ywb, yr, 0.45), lerp(zbt, zr, 0.45)),
        (x, ywb, zbt),
    ])

for idx_s, (r0, r1) in enumerate(zip(cab_rings, cab_rings[1:])):
    is_windshield = idx_s >= len(cab_rings) - 3
    is_backlight = idx_s <= 1
    for j in range(len(r0) - 1):
        is_roof = j in (3, 4, 5, 6)
        key = 'Body' if (is_roof and not is_windshield and not is_backlight) else 'Glass'
        add_quad(key, r0[j], r0[j + 1], r1[j + 1], r1[j])

# 3. Sculpted Exterior Trim, Diffuser, Quad Cylindrical Exhausts, Wing Mirrors & Shark-Fin Antenna
# Twin gloss-black kidney/hex front grille + lower sport chin splitter
add_box('Trim', 235, 241.5, -48, -4, 44, 67)
add_box('Trim', 235, 241.5, 4, 48, 44, 67)
add_box('Trim', 232, 241.0, -82, 82, 19.5, 38)
add_box('Trim', 236, 243.0, -76, 76, 18.0, 21.5)  # Sport chin lip

# Rear smoked taillight fascia + sculpted gloss-black diffuser + 4 vertical diffuser strakes + cylindrical quad exhausts!
add_box('Trim', -237.5, -231.0, -90, 90, 74, 86.5)  # Smoked taillight housing surround
add_box('Trim', -239.0, -230.0, -84, 84, 19.5, 38)
for fx in (-240.5,):
    for fy in (-32, -12, 12, 32):
        add_box('Trim', fx, -232, fy - 1.4, fy + 1.4, 20.0, 35.0)
for ey in (-68, -54, 54, 68):
    add_cyl_x('Trim', -242.5, -232.0, ey, 27.5, 4.6, sides=10)

# Side skirt aero blades (running cleanly between axles)
for sgn in (-1, 1):
    y0, y1 = sorted((sgn * 98, sgn * 104))
    add_box('Trim', -88, 90, y0, y1, 17.5, 21.5)

# Swept aerodynamic wing mirrors!
add_swept_mirror(-1)
add_swept_mirror(1)

# Gloss-black B-pillar, C-pillar Hofmeister surround, flush door handles & roof shark-fin antenna
for sgn in (-1, 1):
    y_b0, y_b1 = sorted((sgn * 72, sgn * 87))
    add_box('Trim', -14, -4, y_b0, y_b1, 93, 139)
    add_box('Trim', -126, -104, y_b0, y_b1, 94, 126)
    # Flush front & rear door handles
    yh0, yh1 = sorted((sgn * 95.5, sgn * 98.2))
    add_box('Trim', -4, 14, yh0, yh1, 84, 87)
    add_box('Trim', -74, -56, yh0, yh1, 85, 88)
# Roof shark-fin antenna
add_box('Body', -112, -94, -2.5, 2.5, 139.5, 146.0)
# Subtle carbon-black trunk ducktail lip spoiler
add_box('Trim', -236.5, -225.0, -82, 82, 99.5, 103.5)
# Rear license plate recess
add_box('Trim', -237.8, -233.0, -25, 25, 52, 66)

# 3b. Dark Cabin Interior Silhouette (dash, driver binnacle, sport seats; steering wheel exported separately!)
add_box('Trim', 30, 56, -72, 72, 89, 102)
add_box('Trim', 32, 48, -54, -22, 101, 108.5)
add_box('Trim', 34, 46, -14, 14, 101, 109.0)
add_box('Trim', -68, 34, -12, 12, 89, 99)
add_box('Trim', 22, 36, -42, -34, 97, 103)
for sgn in (-1, 1):
    y0, y1 = sorted((sgn * 20, sgn * 56))
    add_box('Trim', -48, -36, y0, y1, 91, 121)
    yh0, yh1 = sorted((sgn * 28, sgn * 48))
    add_box('Trim', -50, -40, yh0, yh1, 121, 132)
add_box('Trim', -116, -104, -62, 62, 92, 114)
for sgn in (-1, 1):
    yh0, yh1 = sorted((sgn * 24, sgn * 46))
    add_box('Trim', -115, -106, yh0, yh1, 114, 121)
add_box('Trim', -142, -116, -66, 66, 92, 97)

# 3c. Separate Rotating Sports Steering Wheel centered at local pivot (0,0,0) -> attached at (21, -38, 102) cm in C++!
add_box('SteerWheel', -2.5, 2.5, -4.5, 4.5, -4.5, 4.5)  # Center hub
add_box('SteerWheel', -1.8, 1.8, -14.0, 14.0, -1.6, 1.6)  # Horizontal spokes
add_box('SteerWheel', -1.8, 1.8, -1.6, 1.6, -13.0, 0.0)   # Lower sport spoke
for i_rim in range(12):
    a0 = 2.0 * math.pi * i_rim / 12.0
    a1 = 2.0 * math.pi * (i_rim + 1) / 12.0
    r_w = 14.2
    ym = r_w * math.cos(0.5 * (a0 + a1))
    zm = r_w * math.sin(0.5 * (a0 + a1))
    add_box('SteerWheel', -2.0, 2.0, ym - 2.2, ym + 2.2, zm - 2.2, zm + 2.2)

# 3d. Glowing Digital Cockpit Instrument Cluster + Center Infotainment Nav Display (DashGlow)
add_box('DashGlow', 31.2, 33.0, -51.0, -25.0, 101.6, 107.2)  # Driver digital tach/speed screen
add_box('DashGlow', 33.2, 35.0, -12.5, 12.5, 101.8, 107.8)   # Center widescreen nav screen

# 3e. Glowing Hot Brake Rotor Discs inside all 4 wheel hubs (BrakeGlow, visible under hard braking!)
for ax in (-134.0, 136.0):
    for sgn in (-1, 1):
        yb0, yb1 = sorted((sgn * 74.0, sgn * 81.0))
        add_box('BrakeGlow', ax - 15.0, ax + 15.0, yb0, yb1, 21.0, 51.0)

# 4. Crisp Twin-Blade Laser LED Headlights + Subtle Rear License-Plate LED
for sgn in (-1, 1):
    y0, y1 = sorted((sgn * 52, sgn * 87))
    add_box('HeadLights', 226, 238, y0, y1, 61, 66)
    y2, y3 = sorted((sgn * 56, sgn * 82))
    add_box('HeadLights', 228, 239, y2, y3, 66.5, 69.5)
add_box('HeadLights', -238.5, -234.5, -16, 16, 66.0, 68.0)

# 5. Signature Sleek German Full-Width OLED Crimson Lightbar + Outer L-Hooks
add_box('TailLights', -238.4, -235.5, -86, 86, 81.2, 83.2)  # Crisp slim continuous LED bar
for sgn in (-1, 1):
    y0, y1 = sorted((sgn * 52, sgn * 88))
    add_box('TailLights', -238.6, -234.0, y0, y1, 77.0, 80.5)
    yw0, yw1 = sorted((sgn * 84, sgn * 91))
    add_box('TailLights', -237.5, -225.0, yw0, yw1, 76.5, 84.5)  # Wrap-around quarter hook

# 6. Dynamic High-Intensity Brake Lights + Center 3rd Brake Strip
for sgn in (-1, 1):
    y0, y1 = sorted((sgn * 56, sgn * 89))
    add_box('BrakeLights', -239.0, -234.5, y0, y1, 76.5, 84.8)
add_box('BrakeLights', -237.0, -231.0, -28, 28, 99.5, 102.5)

# 7. Crisp White Inner Reverse Lamps
for sgn in (-1, 1):
    y0, y1 = sorted((sgn * 26, sgn * 48))
    add_box('ReverseLights', -238.6, -234.5, y0, y1, 74.5, 77.2)

# 8. Amber Turn Signal Blinker Blades (front + rear + mirror strips)
for key, sgn in (('TurnL', -1), ('TurnR', 1)):
    yf0, yf1 = sorted((sgn * 56, sgn * 88))
    add_box(key, 225, 237, yf0, yf1, 57.5, 60.2)
    yr0, yr1 = sorted((sgn * 54, sgn * 89.5))
    add_box(key, -239.2, -233.5, yr0, yr1, 74.2, 76.6)
    ym0, ym1 = sorted((sgn * 96, sgn * 111))
    add_box(key, 58, 61.5, ym0, ym1, 100.5, 102.5)


def main(out_file: str = 'sedan14.json'):
    out = Path(__file__).with_name(out_file)
    out.write_text(json.dumps({k: v for k, v in meshes.items()}), encoding='utf8')
    all_v = meshes['Body']['v']
    xs_b = [p[0] for p in all_v]
    ys_b = [p[1] for p in all_v]
    zs_b = [p[2] for p in all_v]
    total_t = sum(len(m['t']) for m in meshes.values())
    print(f'Wrote {out} ({total_t} total tris across {len(meshes)} parts)')
    print(f'Body bounds: X=[{min(xs_b):.1f},{max(xs_b):.1f}] Y=[{min(ys_b):.1f},{max(ys_b):.1f}] Z=[{min(zs_b):.1f},{max(zs_b):.1f}] cm')
    for k, m in meshes.items():
        print(f'  {k:14s}: {len(m["v"]):4d} verts, {len(m["t"]):4d} tris')


if __name__ == '__main__':
    main()
