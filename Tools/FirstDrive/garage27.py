"""Generate Phase 6 (Drive27) original CAD $0 Garage Vehicles & Cockpit Wiper Blade meshes (in Unreal cm):
1. JDM Twin-Turbo Coupe (SM_JdmCoupe_Body/Glass/Trim) - sleek low-slung 2-door fastback + sculpted GT wing + front splitter
2. PNW Electric Touring SUV (SM_EvSuv_Body/Glass/Trim) - modern tall panoramic-glass coastal touring SUV
3. Cockpit Windshield Wiper Blade (SM_WiperBlade) - oscillating rubber/steel wiper pivoted from hood cowl!

All aligned to the Chaos sedan wheelbase (front axle X=+139, rear axle X=-137, track width +-114 cm, ground Z=0).
"""
from collections import defaultdict
import json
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
        """Loft a closed 2D cross-section [(y, z), ...] along X sections [(x, [(y,z)...]), ...], enforcing strict UE5 outward winding."""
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
                # UE 5.9 left-handed outward normal is (p2 - p0) x (p1 - p0); orient outward from section centroid!
                e1 = (p2[0] - p0[0], p2[1] - p0[1], p2[2] - p0[2])
                e2 = (p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2])
                nx = e1[1] * e2[2] - e1[2] * e2[1]
                ny = e1[2] * e2[0] - e1[0] * e2[2]
                nz = e1[0] * e2[1] - e1[1] * e2[0]
                my = 0.5 * (p0[1] + p1[1]) - cy0
                mz = 0.5 * (p0[2] + p1[2]) - cz0
                if ny * my + nz * mz >= 0.0:
                    add_quad(key, p0, p1, p2, p3)
                else:
                    add_quad(key, p0, p3, p2, p1)
        # Front (+X outward) & rear (-X outward) end caps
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
                # UE outward normal = (c - a) x (b - a)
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


def section(w_bot, w_mid, w_top, z_bot, z_mid, z_top):
    return [
        (-w_bot, z_bot), (w_bot, z_bot),
        (w_mid, z_mid), (w_top, z_top),
        (-w_top, z_top), (-w_mid, z_mid),
    ]


def build_jdm_coupe():
    meshes, add_loft, add_box = make_builder()
    # Low-slung aggressive JDM fastback body (length 446 cm, width 228 cm widebody, roof height 128 cm!)
    body_secs = [
        (-224, section(92, 108, 94, 24, 62, 86)),
        (-182, section(106, 116, 98, 22, 66, 92)),
        (-102, section(108, 117, 102, 20, 68, 95)),
        (82,   section(106, 116, 100, 20, 64, 88)),
        (178,  section(104, 114, 96, 20, 58, 78)),
        (224,  section(88, 102, 88, 18, 46, 62)),
    ]
    add_loft('Coupe_Body', body_secs)
    # Fastback greenhouse roof (sloping cleanly to rear deck)
    roof_secs = [
        (-168, section(84, 82, 68, 86, 94, 102)),
        (-86,  section(86, 82, 66, 88, 112, 128)),
        (14,   section(86, 82, 66, 88, 114, 129)),
        (92,   section(88, 84, 72, 84, 94, 98)),
    ]
    add_loft('Coupe_Glass', roof_secs)
    # Sculpted twin-pylon GT rear wing + aggressive carbon front splitter + side skirts + twin wing mirrors!
    add_box('Coupe_Trim', -222, -194, -104, 104, 112, 117)  # GT wing airfoil
    for sy in (-72, 72):
        add_box('Coupe_Trim', -216, -196, sy - 4, sy + 4, 86, 114)  # Wing pylons
        add_box('Coupe_Trim', -224, -192, sy * 1.44 - 3, sy * 1.44 + 3, 106, 122)  # Wing endplates
    add_box('Coupe_Trim', 214, 232, -106, 106, 14, 20)      # Carbon front splitter
    add_box('Coupe_Trim', -110, 110, -118, -108, 16, 26)    # Left side skirt
    add_box('Coupe_Trim', -110, 110, 108, 118, 16, 26)      # Right side skirt
    add_box('Coupe_Trim', -226, -214, -76, 76, 18, 36)      # Rear carbon diffuser
    for sy in (-104, 104):
        add_box('Coupe_Trim', 42, 62, sy - 10, sy + 10, 88, 98)  # Aerodynamic wing mirrors
    return meshes


def build_ev_suv():
    meshes, add_loft, add_box = make_builder()
    # Modern tall PNW Electric Touring SUV (length 468 cm, width 228 cm, roof height 164 cm!)
    body_secs = [
        (-232, section(100, 112, 102, 32, 76, 110)),
        (-176, section(108, 116, 106, 28, 78, 112)),
        (96,   section(108, 116, 106, 28, 78, 110)),
        (186,  section(106, 115, 102, 28, 74, 104)),
        (234,  section(94, 106, 94, 30, 68, 92)),
    ]
    add_loft('Suv_Body', body_secs)
    # Tall panoramic-glass SUV greenhouse cabin
    cabin_secs = [
        (-216, section(94, 90, 78, 108, 138, 160)),
        (-136, section(96, 92, 80, 108, 144, 165)),
        (36,   section(96, 92, 80, 106, 144, 165)),
        (114,  section(96, 92, 82, 104, 116, 120)),
    ]
    add_loft('Suv_Glass', cabin_secs)
    # Sleek roof rails, protective matte cladding arches, lower skid plate & wing mirrors
    for sy in (-76, 76):
        add_box('Suv_Trim', -196, 36, sy - 3, sy + 3, 164, 171)  # Roof rails
    add_box('Suv_Trim', -234, 236, -116, -108, 24, 38)
    add_box('Suv_Trim', -234, 236, 108, 116, 24, 38)
    add_box('Suv_Trim', 224, 238, -86, 86, 26, 44)          # Front skid plate
    add_box('Suv_Trim', -238, -226, -86, 86, 26, 46)        # Rear diffuser plate
    for sy in (-108, 108):
        add_box('Suv_Trim', 56, 76, sy - 11, sy + 11, 106, 120)  # Mirrors
    return meshes


def build_wiper():
    meshes, _, add_box = make_builder()
    # Pivoted at local origin (0,0,0), blade extends +Y/upward along windshield plane (length 58 cm)
    add_box('Wiper_Blade', -2.0, 2.0, 0.0, 58.0, -1.8, 1.8)
    add_box('Wiper_Blade', -3.0, 3.0, 14.0, 58.0, -2.5, 2.5)
    return meshes


def main():
    out_all = {}
    for m in (build_jdm_coupe(), build_ev_suv(), build_wiper()):
        out_all.update({k: v for k, v in m.items()})
    out = Path(__file__).with_name('garage27.json')
    out.write_text(json.dumps(out_all), encoding='utf8')
    print(f"Wrote {out} ({sum(len(v['t']) for v in out_all.values())} tris across {len(out_all)} parts)")
    for k, v in out_all.items():
        print(f"  {k:14s}: {len(v['v']):4d} verts, {len(v['t']):4d} tris")


if __name__ == '__main__':
    main()
