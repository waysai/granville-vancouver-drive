"""Phase 4 (Drive31): Sculpted High-Detail Multi-Station JDM Twin-Turbo Coupe & PNW Electric Touring SUV
meshes (100% original CAD $0 procedural, strict UE 5.9 outward normal orientation, smooth loft contours).

Run from project root:
    uv run --no-project python Tools/FirstDrive/garage31.py
"""
from collections import defaultdict
import json
import math
from pathlib import Path


def make_builder():
    meshes = defaultdict(lambda: dict(v=[], t=[]))

    def add_quad(key, p0, p1, p2, p3):
        m = meshes[key]
        base = len(m['v'])
        for p in (p0, p1, p2, p3):
            m['v'].append([round(float(p[0]), 1), round(float(p[1]), 1), round(float(p[2]), 1)])
        m['t'].append([base, base + 1, base + 2])
        m['t'].append([base, base + 2, base + 3])

    def add_loft(key, sections):
        for i in range(len(sections) - 1):
            x0, r0 = sections[i]
            x1, r1 = sections[i + 1]
            cy0 = sum(p[0] for p in r0) / len(r0)
            cz0 = sum(p[1] for p in r0) / len(r0)
            n = len(r0)
            for j in range(n):
                jn = (j + 1) % n
                p0 = (x0, r0[j][0], r0[j][1])
                p1 = (x0, r0[jn][0], r0[jn][1])
                p2 = (x1, r1[jn][0], r1[jn][1])
                p3 = (x1, r1[j][0], r1[j][1])
                e1 = (p2[0] - p0[0], p2[1] - p0[1], p2[2] - p0[2])
                e2 = (p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2])
                ny = e1[2] * e2[0] - e1[0] * e2[2]
                nz = e1[0] * e2[1] - e1[1] * e2[0]
                my = 0.5 * (p0[1] + p1[1]) - cy0
                mz = 0.5 * (p0[2] + p1[2]) - cz0
                if ny * my + nz * mz >= 0.0:
                    add_quad(key, p0, p1, p2, p3)
                else:
                    add_quad(key, p0, p3, p2, p1)
        for x_end, ring, want_x in ((sections[0][0], sections[0][1], -1.0), (sections[-1][0], sections[-1][1], 1.0)):
            cy = sum(p[0] for p in ring) / len(ring)
            cz = sum(p[1] for p in ring) / len(ring)
            m = meshes[key]
            c_idx = len(m['v'])
            m['v'].append([round(x_end, 1), round(cy, 1), round(cz, 1)])
            base = len(m['v'])
            for y, z in ring:
                m['v'].append([round(x_end, 1), round(y, 1), round(z, 1)])
            n = len(ring)
            for j in range(n):
                jn = (j + 1) % n
                a = (x_end, cy, cz)
                b = (x_end, ring[j][0], ring[j][1])
                c = (x_end, ring[jn][0], ring[jn][1])
                e1 = (c[0] - a[0], c[1] - a[1], c[2] - a[2])
                e2 = (b[0] - a[0], b[1] - a[1], b[2] - a[2])
                nx = e1[1] * e2[2] - e1[2] * e2[1]
                if nx * want_x >= 0.0:
                    m['t'].append([c_idx, base + j, base + jn])
                else:
                    m['t'].append([c_idx, base + jn, base + j])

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

    return meshes, add_loft, add_box


def rounded_sec(wb, wm, wt, zb, zm, zt, crown=4.0):
    """12-point smooth rounded automotive cross-section (eliminates boxy edges!)."""
    return [
        (-wb, zb), (wb, zb),
        (wm * 0.96, zb + (zm - zb) * 0.35), (wm, zm),
        (wt + (wm - wt) * 0.45, zm + (zt - zm) * 0.68), (wt, zt),
        (wt * 0.45, zt + crown), (-wt * 0.45, zt + crown),
        (-wt, zt), (-(wt + (wm - wt) * 0.45), zm + (zt - zm) * 0.68),
        (-wm, zm), (-wm * 0.96, zb + (zm - zb) * 0.35),
    ]


def build_sculpted_coupe():
    meshes, add_loft, add_box = make_builder()
    # 12-station sculpted widebody JDM Twin-Turbo fastback with muscular rear haunches & low nose!
    secs = [
        (-228, rounded_sec(86, 102, 90, 26, 58, 84, 2.0)),
        (-210, rounded_sec(98, 114, 96, 22, 64, 92, 3.0)),
        (-168, rounded_sec(108, 120, 100, 20, 68, 96, 3.5)),  # Flared rear fender haunch!
        (-112, rounded_sec(104, 116, 98, 19, 66, 95, 3.5)),
        (-40,  rounded_sec(100, 110, 96, 19, 64, 93, 3.5)),   # Sculpted wasp-waist door!
        (45,   rounded_sec(102, 112, 96, 19, 62, 90, 3.5)),
        (115,  rounded_sec(106, 118, 98, 20, 60, 86, 3.0)),   # Flared front fender!
        (166,  rounded_sec(104, 116, 94, 20, 56, 78, 2.5)),
        (206,  rounded_sec(94, 108, 86, 18, 48, 66, 2.0)),
        (230,  rounded_sec(80, 94, 76, 17, 38, 52, 1.5)),     # Low sculpted nose!
    ]
    add_loft('Coupe_Body', secs)
    # Sleek double-bubble fastback glasshouse
    gsecs = [
        (-182, rounded_sec(78, 76, 62, 86, 92, 98, 2.0)),
        (-128, rounded_sec(84, 80, 64, 88, 104, 118, 3.5)),
        (-65,  rounded_sec(86, 82, 66, 88, 112, 129, 4.0)),
        (16,   rounded_sec(86, 82, 66, 88, 113, 129, 4.0)),
        (68,   rounded_sec(86, 82, 70, 86, 102, 110, 2.5)),
        (106,  rounded_sec(86, 82, 74, 84, 90, 94, 1.5)),
    ]
    add_loft('Coupe_Glass', gsecs)
    # Sculpted carbon swan-neck GT wing, splitter with winglets, 4-fin diffuser, side aero skirts, hood vents, quad titanium exhausts!
    add_box('Coupe_Trim', -226, -196, -108, 108, 113, 118)
    for sy in (-66, 66):
        add_box('Coupe_Trim', -216, -200, sy - 3, sy + 3, 88, 116)
        add_box('Coupe_Trim', -230, -192, sy * 1.63 - 3, sy * 1.63 + 3, 105, 124)
    add_box('Coupe_Trim', 216, 236, -108, 108, 13, 19)
    for sy in (-108, 108):
        add_box('Coupe_Trim', 212, 232, sy - 4, sy + 4, 13, 28)   # Front splitter canards
    add_box('Coupe_Trim', -115, 115, -118, -108, 15, 24)
    add_box('Coupe_Trim', -115, 115, 108, 118, 15, 24)
    add_box('Coupe_Trim', -232, -218, -82, 82, 16, 36)            # Carbon rear diffuser
    for fy in (-56, -20, 20, 56):
        add_box('Coupe_Trim', -234, -220, fy - 2, fy + 2, 14, 34) # Diffuser strakes
    for ey in (-68, -50, 50, 68):
        add_box('Coupe_Trim', -236, -222, ey - 5, ey + 5, 22, 32) # Quad exhaust tips
    for sy in (-104, 104):
        add_box('Coupe_Trim', 44, 64, sy - 11, sy + 11, 88, 97)   # Swept wing mirrors
    add_box('Coupe_Trim', 120, 158, -42, -16, 82, 86)             # Twin carbon hood vents
    add_box('Coupe_Trim', 120, 158, 16, 42, 82, 86)
    return meshes


def build_sculpted_suv():
    meshes, add_loft, add_box = make_builder()
    # 10-station sleek modern PNW Electric Touring SUV (Rivian/Polestar/Taycan Cross silhouette)
    secs = [
        (-236, rounded_sec(94, 108, 98, 34, 72, 108, 3.0)),
        (-205, rounded_sec(106, 116, 104, 28, 76, 112, 3.5)),
        (-145, rounded_sec(108, 118, 106, 26, 78, 114, 4.0)),
        (85,   rounded_sec(108, 118, 106, 26, 78, 112, 4.0)),
        (155,  rounded_sec(106, 116, 102, 26, 74, 106, 3.5)),
        (208,  rounded_sec(98, 110, 96, 28, 68, 98, 3.0)),
        (238,  rounded_sec(88, 102, 88, 30, 60, 88, 2.5)),
    ]
    add_loft('Suv_Body', secs)
    gsecs = [
        (-222, rounded_sec(90, 86, 74, 108, 134, 154, 3.5)),
        (-168, rounded_sec(94, 90, 78, 108, 144, 164, 4.5)),
        (-35,  rounded_sec(94, 90, 78, 108, 145, 166, 4.5)),
        (52,   rounded_sec(94, 90, 78, 106, 142, 162, 4.0)),
        (106,  rounded_sec(94, 90, 82, 104, 122, 130, 2.5)),
        (132,  rounded_sec(94, 90, 84, 102, 108, 112, 1.5)),
    ]
    add_loft('Suv_Glass', gsecs)
    # Brushed roof rails, rear roof spoiler lip, matte overland cladding, front/rear skid plates, wing mirrors
    for sy in (-76, 76):
        add_box('Suv_Trim', -196, 48, sy - 3, sy + 3, 165, 173)
    add_box('Suv_Trim', -234, -206, -84, 84, 154, 162)            # Rear aero roof spoiler
    add_box('Suv_Trim', -236, 238, -118, -108, 22, 36)
    add_box('Suv_Trim', -236, 238, 108, 118, 22, 36)
    add_box('Suv_Trim', 226, 242, -90, 90, 24, 44)
    add_box('Suv_Trim', -242, -228, -90, 90, 24, 46)
    for sy in (-108, 108):
        add_box('Suv_Trim', 56, 76, sy - 11, sy + 11, 108, 120)
    return meshes


def main():
    out = {}
    out.update(build_sculpted_coupe())
    out.update(build_sculpted_suv())
    # Preserve Wiper_Blade
    g27 = json.loads(Path(__file__).with_name('garage27.json').read_text(encoding='utf8'))
    out['Wiper_Blade'] = g27['Wiper_Blade']
    p = Path(__file__).with_name('garage31.json')
    p.write_text(json.dumps(out), encoding='utf8')
    print(f"Wrote {p} ({sum(len(v['t']) for v in out.values())} tris across {len(out)} parts)")
    for k, v in out.items():
        print(f"  {k:14s}: {len(v['v']):4d} verts, {len(v['t']):4d} tris")


if __name__ == '__main__':
    main()
