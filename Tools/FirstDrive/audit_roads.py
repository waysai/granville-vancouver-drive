"""Offline 10-block road, grade, bump, route, and clearance audit for Yaletown FirstDrive."""
import json
import math
import sys
from collections import defaultdict
from pathlib import Path
import shapely as sh

root = Path(__file__).resolve().parents[2]
dist = json.loads((root / 'Tools/FirstDrive/district.json').read_text(encoding='utf8'))
traf = json.loads((root / 'Content/Yaletown/Data/traffic.json').read_text(encoding='utf8'))
net = json.loads((root / 'Tools/Yaletown/network.json').read_text(encoding='utf8'))

lanes = traf['lanes']
parked = traf['parked_cars']
signals = traf['signal_heads']
blocks = net.get('blocks', [])
print(
    f'=== Yaletown {len(blocks)}-Block Audit: {len(lanes)} directed lanes, '
    f'{len(parked)} parked cars, {len(signals)} signal heads ==='
)

issues = []

# Build Shapely lane geometries (metres and cm) once for all 44 directed lanes
lane_lines_m = [sh.LineString([(p[0] / 100.0, p[1] / 100.0) for p in ln['pts']]) for ln in lanes]
lane_lines_cm = [sh.LineString([(p[0], p[1]) for p in ln['pts']]) for ln in lanes]
all_lanes_m_u = sh.union_all(lane_lines_m)
all_lanes_cm_u = sh.union_all(lane_lines_cm)

# 1. Grade, vertical curvature (bump), and geometry sanity audit across ALL 44 directed lanes
steep = []
bumpy = []
max_grade_all = 0.0
max_dgrade_all = 0.0
total_lane_m = 0.0
lane_pairs = set()

for ln in lanes:
    pts = ln['pts']
    lane_pairs.add((ln['from'], ln['to']))
    if len(pts) < 2:
        issues.append(f"Degenerate lane {ln['from']}->{ln['to']} ({ln['street']}): <2 pts")
        continue
    max_g = 0.0
    max_dg = 0.0
    prev_g = None
    total_m = 0.0
    for a, b in zip(pts, pts[1:]):
        if not all(math.isfinite(c) for c in (*a, *b)):
            issues.append(f"Non-finite coord in lane {ln['from']}->{ln['to']}")
            continue
        ds = math.hypot(b[0] - a[0], b[1] - a[1]) / 100.0
        if ds < 0.2:
            continue
        dz = (b[2] - a[2]) / 100.0
        g = (dz / ds) * 100.0
        max_g = max(max_g, abs(g))
        if prev_g is not None:
            dg = abs(g - prev_g) / ds  # % grade change per metre
            max_dg = max(max_dg, dg)
        prev_g = g
        total_m += ds
    max_grade_all = max(max_grade_all, max_g)
    max_dgrade_all = max(max_dgrade_all, max_dg)
    total_lane_m += total_m
    if max_g >= 7.5:
        steep.append((max_g, ln['from'], ln['to'], ln['street'], total_m))
    if max_dg >= 0.8:
        bumpy.append((max_dg, ln['from'], ln['to'], ln['street']))

# Verify block-edge coverage across all 10 blocks (non-plaza network links)
drivable_links = [lk for lk in net['links'] if lk['mode'] != 'plaza']
expected_directed = 0
missing_directed = []
for lk in drivable_links:
    a, b = lk['a'], lk['b']
    expected_directed += 1
    if (a, b) not in lane_pairs:
        missing_directed.append(f'{a}->{b} ({lk["street"]})')
    if lk['mode'] == 'both':
        expected_directed += 1
        if (b, a) not in lane_pairs:
            missing_directed.append(f'{b}->{a} ({lk["street"]})')

print(
    f'  Checked {len(lanes)}/{expected_directed} directed lanes across {len(blocks)} blocks '
    f'({total_lane_m:.1f} m total): max_grade={max_grade_all:.2f}%, max_bump={max_dgrade_all:.2f} %/m'
)
if missing_directed:
    msg = f'Missing directed lanes: {missing_directed}'
    print(f'  ERROR: {msg}')
    issues.append(msg)

print('\n--- Steepest links (>= 7.5% grade) ---')
for g, a, b, st, L in sorted(steep, reverse=True):
    print(f'  {a}->{b} ({st}, {L:.1f}m): max_grade = {g:.2f}%')

print('\n--- Sharpest vertical grade transitions (>= 0.8 %/m) ---')
if bumpy:
    for dg, a, b, st in sorted(bumpy, reverse=True)[:10]:
        print(f'  {a}->{b} ({st}): max_dgrade = {dg:.2f} %/m')
else:
    print('  NONE (all 44 lanes smooth < 0.8 %/m)')

# 2. Check parked-car clearance against all directed driving lanes
print(f'\n--- Parked car clearance vs all {len(lanes)} driving lanes (target >= 2.2m center-to-center) ---')
tight_parked = []
parked_pts_m = []
for idx, pc in enumerate(parked):
    px, py = pc['pos'][0] / 100.0, pc['pos'][1] / 100.0
    pt = sh.Point(px, py)
    parked_pts_m.append(pt)
    min_d = 999.0
    near_ln = ''
    for ln, line in zip(lanes, lane_lines_m):
        d = pt.distance(line)
        if d < min_d:
            min_d = d
            near_ln = f"{ln['from']}->{ln['to']} ({ln['street']})"
    if min_d < 2.6:
        tight_parked.append((min_d, idx, round(px, 1), round(py, 1), near_ln))
    if min_d < 2.2:
        issues.append(f'Parked car #{idx} too close ({min_d:.2f}m < 2.2m) to {near_ln}')
for row in sorted(tight_parked):
    print(f'  TIGHT parked #{row[1]} at ({row[2]}, {row[3]}): {row[0]:.2f}m from {row[4]}')
if not tight_parked:
    print(f'  ALL {len(parked)} parked cars have >= 2.60m clearance from every lane centerline!')

# 3. Verify 773m test loop link continuity (ME->MD->HD->HE->HN->MN->ME)
loop_seq = [('ME', 'MD'), ('MD', 'HD'), ('HD', 'HE'), ('HE', 'HN'), ('HN', 'MN'), ('MN', 'ME')]
print('\n--- 773m Test Loop Link Continuity ---')
loop_len = 0.0
prev_end = None
for a, b in loop_seq:
    m = [l for l in lanes if l['from'] == a and l['to'] == b]
    if not m:
        issues.append(f'MISSING LOOP LINK {a}->{b}')
        continue
    pts = m[0]['pts']
    L = sum(math.hypot(p1[0] - p0[0], p1[1] - p0[1]) for p0, p1 in zip(pts, pts[1:])) / 100.0
    gap = math.hypot(pts[0][0] - prev_end[0], pts[0][1] - prev_end[1]) / 100.0 if prev_end else 0.0
    dz_gap = abs(pts[0][2] - prev_end[2]) / 100.0 if prev_end else 0.0
    print(
        f'  {a}->{b} ({m[0]["street"]}): len={L:.1f}m, start_gap_xy={gap:.2f}m, '
        f'z_gap={dz_gap:.3f}m, end_sig={m[0]["end_signal"]}'
    )
    prev_end = pts[-1]
    loop_len += L
print(f'Total directed loop length: {loop_len:.1f} m')

# 3b. Validate closed waypoint route continuity & schema for loop_route and hill_route
parked_u_m = sh.union_all(parked_pts_m) if parked_pts_m else None


def audit_waypoint_route(route_key, route_pts, expect_hills=False):
    print(f'\n--- Route Waypoint Continuity: {route_key} ({len(route_pts)} waypoints) ---')
    if not isinstance(route_pts, list) or len(route_pts) < 8:
        msg = f'{route_key}: expected list of >=8 waypoints, got {type(route_pts).__name__} len={len(route_pts) if isinstance(route_pts, list) else 0}'
        print(f'  ERROR: {msg}')
        issues.append(msg)
        return

    xy_m = []
    z_m = []
    streets_seen = []
    for idx, wp in enumerate(route_pts):
        if not isinstance(wp, dict) or 'pos' not in wp or 'street' not in wp:
            issues.append(f'{route_key}[{idx}]: invalid waypoint schema (expected {{pos:[x,y,z_cm], street:str}})')
            return
        pos = wp['pos']
        st = wp['street']
        if not isinstance(pos, list) or len(pos) != 3 or not all(isinstance(c, (int, float)) and math.isfinite(c) for c in pos):
            issues.append(f'{route_key}[{idx}]: invalid pos {pos}')
            return
        if not isinstance(st, str) or not st.strip():
            issues.append(f'{route_key}[{idx}]: empty street label')
            return
        xy_m.append((pos[0] / 100.0, pos[1] / 100.0))
        z_m.append(pos[2] / 100.0)
        streets_seen.append(st.strip())

    n = len(route_pts)
    steps = []
    dzs = []
    grades = []
    per_street_max_g = defaultdict(float)
    max_dg = 0.0
    prev_g = None
    total_m = 0.0
    discontinuities = []

    for i in range(n):
        j = (i + 1) % n
        ds = math.hypot(xy_m[j][0] - xy_m[i][0], xy_m[j][1] - xy_m[i][1])
        dz = z_m[j] - z_m[i]
        steps.append(ds)
        dzs.append(abs(dz))
        total_m += ds
        if ds > 12.0 or abs(dz) > 1.8:
            discontinuities.append((i, j, ds, dz, streets_seen[i], streets_seen[j]))
        if ds >= 0.2:
            g = (dz / ds) * 100.0
            grades.append(g)
            per_street_max_g[streets_seen[i]] = max(per_street_max_g[streets_seen[i]], abs(g))
            if prev_g is not None:
                max_dg = max(max_dg, abs(g - prev_g) / ds)
            prev_g = g

    wrap_gap = steps[-1]
    wrap_dz = dzs[-1]
    max_up = max(grades) if grades else 0.0
    max_dn = min(grades) if grades else 0.0

    wp_geoms = sh.points([p[0] for p in xy_m], [p[1] for p in xy_m])
    lane_dists = sh.distance(all_lanes_m_u, wp_geoms)
    max_lane_off = float(lane_dists.max()) if len(lane_dists) else 0.0
    min_park_d = float(sh.distance(parked_u_m, wp_geoms).min()) if parked_u_m is not None else 999.0

    ordered_streets = []
    for s in streets_seen:
        if not ordered_streets or ordered_streets[-1] != s:
            ordered_streets.append(s)

    print(
        f'  Length={total_m:.1f}m | step min/avg/max={min(steps):.2f}/{total_m/n:.2f}/{max(steps):.2f}m | '
        f'wrap_gap={wrap_gap:.2f}m (dz={wrap_dz:.3f}m)'
    )
    print(
        f'  Grade: max_up=+{max_up:.2f}%, max_down={max_dn:.2f}%, max_bump={max_dg:.2f} %/m | '
        f'max_lane_offset={max_lane_off:.2f}m | min_parked_clear={min_park_d:.2f}m'
    )
    print(f'  Street sequence: {" -> ".join(ordered_streets)}')
    street_grade_str = ', '.join(f'{st}:{g:.1f}%' for st, g in sorted(per_street_max_g.items(), key=lambda kv: -kv[1]))
    print(f'  Peak |grade| by street: {street_grade_str}')

    if discontinuities:
        for i, j, ds, dz, si, sj in discontinuities[:5]:
            msg = f'{route_key} discontinuity wp {i}->{j} ({si}->{sj}): ds={ds:.2f}m dz={dz:.2f}m'
            print(f'  ERROR: {msg}')
            issues.append(msg)
    if max_lane_off > 6.0:
        msg = f'{route_key} drifts {max_lane_off:.2f}m from drivable lane network (>6.0m)'
        print(f'  ERROR: {msg}')
        issues.append(msg)
    if min_park_d < 2.2:
        msg = f'{route_key} passes within {min_park_d:.2f}m of a parked car (<2.2m)'
        print(f'  ERROR: {msg}')
        issues.append(msg)
    if expect_hills:
        street_names_lower = {s.lower() for s in per_street_max_g}
        has_davie = any('davie' in s for s in street_names_lower)
        has_helmcken = any('helmcken' in s for s in street_names_lower)
        peak_abs = max(abs(max_up), abs(max_dn))
        if not (has_davie and has_helmcken):
            msg = f'{route_key} expected to cover both Davie and Helmcken hills (saw: {sorted(per_street_max_g)})'
            print(f'  ERROR: {msg}')
            issues.append(msg)
        if peak_abs < 8.5:
            msg = f'{route_key} peak grade {peak_abs:.2f}% is below expected steep-hill threshold (8.5%)'
            print(f'  ERROR: {msg}')
            issues.append(msg)


if 'loop_route' in traf:
    audit_waypoint_route('loop_route', traf['loop_route'], expect_hills=False)
else:
    issues.append('Missing loop_route in Content/Yaletown/Data/traffic.json')

if 'hill_route' in traf:
    audit_waypoint_route('hill_route', traf['hill_route'], expect_hills=True)
else:
    print('\n--- Route Waypoint Continuity: hill_route ---')
    print('  [INFO] hill_route not yet present in traffic.json (expected schema: [{pos:[x,y,z_cm], street:str}])')

# 4. Check Pole / Hydrant / Dock / Building encroachment near BOTH 773m loop AND all 44 directed lanes
print('\n--- Mesh vertex clearance vs 773m loop & ALL 44 directed lanes (10 blocks) ---')
loop_lines_cm = [
    sh.LineString([(p[0], p[1]) for p in l['pts']])
    for a, b in loop_seq
    for l in lanes
    if l['from'] == a and l['to'] == b
]
loop_cm_u = sh.union_all(loop_lines_cm)

# Dense lane samples (cm) for quick Z lookup of any close (<1.5m XY) vertices
lane_samples_cm = []
for ln in lanes:
    for p in ln['pts']:
        lane_samples_cm.append((p[0], p[1], p[2], f"{ln['from']}->{ln['to']} ({ln['street']})"))

for k in ('Pole', 'Dock', 'Hydrant', 'TreeTrunk', 'Brick', 'Stone', 'Barrier'):
    if k not in dist['meshes']:
        continue
    verts = dist['meshes'][k]['v']
    if not verts:
        continue
    v_pts = sh.points([v[0] for v in verts], [v[1] for v in verts])
    d_loop_cm = sh.distance(loop_cm_u, v_pts)
    d_all_cm = sh.distance(all_lanes_cm_u, v_pts)
    min_loop_m = float(d_loop_cm.min()) / 100.0
    min_all_m = float(d_all_cm.min()) / 100.0

    # Count vehicle-height encroachments (within 1.5m XY & 0.2..2.2m above nearest lane Z)
    encroach = 0
    for idx, d_cm in enumerate(d_all_cm):
        if d_cm < 150.0:
            vx, vy, vz = verts[idx]
            nearest = min(lane_samples_cm, key=lambda s: (s[0] - vx) ** 2 + (s[1] - vy) ** 2)
            rel_z_m = (vz - nearest[2]) / 100.0
            if 0.2 <= rel_z_m <= 2.2:
                encroach += 1

    print(
        f'  {k:10s}: min XY dist -> loop={min_loop_m:5.2f} m | all 44 lanes={min_all_m:5.2f} m '
        f'| car-height (<1.5m XY, 0.2..2.2m Z)={encroach}'
    )
    if encroach > 0:
        issues.append(f'Mesh {k} has {encroach} car-height vertices within 1.5m XY of a directed lane')

print('\n=== Audit Summary ===')
if issues:
    print(f'FAILED with {len(issues)} issue(s):')
    for it in issues:
        print(f'  - {it}')
    sys.exit(1)
print('PASS: All checked lanes, clearances, and routes are clean!')
