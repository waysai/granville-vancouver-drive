"""Offline Yaletown-to-Downtown seam audit for Granville / Drive11.

Audits every continuous driving exit crossing the old Yaletown perimeter into Downtown:
  1. Davie -> Pacific Blvd
  2. Davie -> Granville/Robson
  3. Nelson -> Cambie/BC Place
  4. Homer & Richards -> Smithe/Robson
  5. Drake -> Pacific
  (+ any remaining perimeter exits such as Helmcken & Nelson NW)

Checks:
  - Leftover perimeter barriers, poles, hydrants, uncut curbs, structures, or parked
    cars within 2.5 m of continuous driving lanes across the seam (vehicle height
    envelope 0.08..2.40 m above road, using triangle Z-spans so tall pole shafts are
    caught and overhead mast arms are ignored).
  - Vertical height discontinuities (> 6 cm step) and curvature/grade spikes
    (> 1.2 %/m) at core-to-outer lane junctions and road mesh boundaries.
  - Clear landmark sightlines from key Yaletown & Downtown corridors toward surveyed
    BC Place (49.2768 N, -123.1120 W), Science World (49.2734 N, -123.1038 W), and
    Vancouver House (49.2747 N, -123.1310 W).

Exits non-zero ONLY on true blocking driving obstructions (not informational sightline
notes or smoothable grade-transition warnings).
"""

from collections import defaultdict
import json
import math
from pathlib import Path
import sys
import numpy as np
import shapely as sh

# Audit thresholds
OBSTACLE_CLEARANCE_M = 2.5
VEHICLE_MIN_Z_M = 0.08
VEHICLE_MAX_Z_M = 2.40
MAX_STEP_CM = 6.0
MAX_DGRADE_PCT_PER_M = 1.2
SEAM_TOUCH_DIST_M = 10.0

# Default Mainland & Davie origin (fallback if Tools/Yaletown/network.json is absent)
DEFAULT_ORIGIN_LON = -123.12216021386583
DEFAULT_ORIGIN_LAT = 49.27453512100831

# Non-colliding decorative/emissive mesh layers (matches Tools/FirstDrive/generate.py)
NON_COLLIDING_MESHES = {
    'Road', 'Paint', 'Water', 'LampHead', 'SignalGreen', 'SignalAmber', 'SignalRed',
    'TowerWarm', 'TowerCool', 'Mullion', 'SignWarm', 'SignAccent', 'SignStreet',
    'PatioHeater', 'Cornice', 'StorefrontInterior', 'PendantGlow', 'BannerRed',
    'SignBlue', 'BCPlaceGlow', 'TreeCanopy', 'Awning', 'PlazaBrick',
}

# Surveyed landmark targets: (name, lat, lon, crown_height_m, self_footprint_radius_m, corridors)
LANDMARKS = [
    (
        'BC Place',
        49.2768,
        -123.1120,
        62.0,
        145.0,
        ['Expo Boulevard', 'Pacific Boulevard', 'Beatty St', 'Robson St', 'Cambie St', 'Nelson St', 'Smithe St'],
    ),
    (
        'Science World',
        49.2734,
        -123.1038,
        47.0,
        50.0,
        ['Quebec St', 'Expo Boulevard', 'Pacific Boulevard', 'Cambie St'],
    ),
    (
        'Vancouver House',
        49.2747,
        -123.1310,
        150.0,
        45.0,
        ['Granville St', 'Beach Crescent', 'Pacific St', 'Howe St', 'Drake St', 'Hornby St', 'Davie St', 'Pacific Boulevard'],
    ),
]


def load_json(path: Path):
    return json.loads(path.read_text(encoding='utf8'))


def make_local_projector(lon0: float, lat0: float):
    q = 1.0 - 0.00669437999014 * math.sin(math.radians(lat0)) ** 2
    east = math.pi / 180.0 * 6378137.0 * math.cos(math.radians(lat0)) / math.sqrt(q)
    south = math.pi / 180.0 * 6378137.0 * (1.0 - 0.00669437999014) / (q ** 1.5)

    def to_local(lat: float, lon: float):
        return (lon - lon0) * east, (lat0 - lat) * south

    return to_local


class RoadSurface:
    """Fast barycentric Z sampler and inner/outer rim analyzer for district Road mesh."""

    def __init__(self, road_mesh: dict):
        self.v = np.asarray(road_mesh['v'], dtype=float) / 100.0
        self.t = np.asarray(road_mesh['t'], dtype=int)
        self.tri_xy = self.v[self.t, :2]
        self.tri_z = self.v[self.t, 2]
        self.polys = sh.polygons(self.tri_xy)
        self.tree = sh.STRtree(self.polys)

        # Distinguish 2 m core grid triangles from 7 m outer TIN triangles
        e0 = np.linalg.norm(self.v[self.t[:, 1], :2] - self.v[self.t[:, 0], :2], axis=1)
        e1 = np.linalg.norm(self.v[self.t[:, 2], :2] - self.v[self.t[:, 1], :2], axis=1)
        e2 = np.linalg.norm(self.v[self.t[:, 0], :2] - self.v[self.t[:, 2], :2], axis=1)
        self.is_inner = np.maximum(np.maximum(e0, e1), e2) < 3.5

        # Upward (+Z) unit normals (triangles are CW in UE left-handed coords, so cross < 0 in Z)
        nrm = -np.cross(
            self.v[self.t[:, 1]] - self.v[self.t[:, 0]],
            self.v[self.t[:, 2]] - self.v[self.t[:, 0]],
        )
        nrm /= np.maximum(1e-9, np.linalg.norm(nrm, axis=1)[:, None])
        self.normals = nrm

        # Precompute inner-outer seam edges and check manifoldness/steps
        edge_tris = defaultdict(list)
        for ti, tri in enumerate(self.t):
            for a, b in ((tri[0], tri[1]), (tri[1], tri[2]), (tri[2], tri[0])):
                key = (int(a), int(b)) if a < b else (int(b), int(a))
                edge_tris[key].append(ti)

        self.seam_edges = []  # (mid_x, mid_y, crease_deg, dslope_pct)
        self.open_edges = []  # (mid_x, mid_y)
        self.nonmanifold_edges = 0
        for (va, vb), tris in edge_tris.items():
            mid = 0.5 * (self.v[va, :2] + self.v[vb, :2])
            if len(tris) == 1:
                self.open_edges.append((float(mid[0]), float(mid[1])))
            elif len(tris) == 2:
                t0, t1 = tris
                if self.is_inner[t0] != self.is_inner[t1]:
                    cos_a = float(np.clip(np.dot(self.normals[t0], self.normals[t1]), -1.0, 1.0))
                    ang_deg = math.degrees(math.acos(cos_a))
                    g0 = math.hypot(self.normals[t0, 0], self.normals[t0, 1]) / max(1e-6, self.normals[t0, 2]) * 100.0
                    g1 = math.hypot(self.normals[t1, 0], self.normals[t1, 1]) / max(1e-6, self.normals[t1, 2]) * 100.0
                    self.seam_edges.append((float(mid[0]), float(mid[1]), ang_deg, abs(g0 - g1)))
            else:
                self.nonmanifold_edges += 1

        self.seam_edge_pts = (
            sh.points([e[0] for e in self.seam_edges], [e[1] for e in self.seam_edges])
            if self.seam_edges
            else None
        )

    def sample_z(self, x: float, y: float):
        pt = sh.Point(x, y)
        best_z = None
        for idx in self.tree.query(pt, predicate='intersects'):
            p0, p1, p2 = self.tri_xy[idx]
            v0 = p1 - p0
            v1 = p2 - p0
            v2 = np.array([x, y]) - p0
            denom = v0[0] * v1[1] - v1[0] * v0[1]
            if abs(denom) < 1e-10:
                continue
            u = (v2[0] * v1[1] - v1[0] * v2[1]) / denom
            v = (v0[0] * v2[1] - v2[0] * v0[1]) / denom
            w = 1.0 - u - v
            if u >= -1e-4 and v >= -1e-4 and w >= -1e-4:
                z = float(w * self.tri_z[idx, 0] + u * self.tri_z[idx, 1] + v * self.tri_z[idx, 2])
                if best_z is None or z > best_z:
                    best_z = z
        return best_z


def classify_seam_corridor(street: str, nearest_node: str) -> str:
    """Dynamically map a seam-crossing outer route to one of the named exit corridors."""
    st = street.lower()
    if nearest_node in ('DP', 'CP') and ('davie' in st or 'pacific' in st):
        return 'Davie -> Pacific Blvd'
    if nearest_node == 'RD' and 'davie' in st:
        return 'Davie -> Granville/Robson'
    if nearest_node in ('CN', 'MN', 'HN') and any(k in st for k in ('nelson', 'cambie', 'mainland', 'hamilton', 'beatty', 'expo')):
        return 'Nelson -> Cambie/BC Place'
    if nearest_node in ('OS', 'RS') and any(k in st for k in ('homer', 'richards', 'smithe', 'robson')):
        return 'Homer & Richards -> Smithe/Robson'
    if nearest_node in ('KP', 'RK', 'OK') and any(k in st for k in ('drake', 'pacific', 'richards', 'homer')):
        return 'Drake -> Pacific'
    return 'Other Perimeter Exits (Helmcken & Nelson NW)'


def cluster_obstacles(hits, cluster_radius_m=1.5):
    """Merge adjacent blocking triangles from the same mesh layer into distinct obstacles."""
    clusters = []
    for h in hits:
        merged = False
        for c in clusters:
            if c['layer'] == h['layer'] and math.hypot(h['x'] - c['x'], h['y'] - c['y']) < cluster_radius_m:
                c['dist_m'] = min(c['dist_m'], h['dist_m'])
                c['rel_z_min'] = min(c['rel_z_min'], h['rel_z_min'])
                c['rel_z_max'] = max(c['rel_z_max'], h['rel_z_max'])
                c['tris'] += 1
                merged = True
                break
        if not merged:
            clusters.append(dict(h, tris=1))
    return sorted(clusters, key=lambda c: (c['dist_m'], c['layer']))


def audit_corridor_obstacles(corridor_routes, dist_data, road_surf: RoadSurface, parked_cars):
    """Check collidable meshes (using triangle Z-spans) and parked cars within 2.5 m."""
    corridor_union = sh.union_all([r['line'] for r in corridor_routes])
    raw_hits = []

    for grp_name in ('meshes', 'extension'):
        grp = dist_data.get(grp_name, {})
        for mname, mdata in grp.items():
            if mname in NON_COLLIDING_MESHES:
                continue
            t = np.asarray(mdata.get('t', []), dtype=int)
            if len(t) == 0:
                continue
            v = np.asarray(mdata['v'], dtype=float) / 100.0
            txy = v[t, :2]
            tz = v[t, 2]
            mids = txy.mean(axis=1)

            # Fast prefilter by centroid distance
            cd = sh.distance(corridor_union, sh.points(mids[:, 0], mids[:, 1]))
            cand = np.where(cd < OBSTACLE_CLEARANCE_M + 8.0)[0]
            if len(cand) == 0:
                continue

            # Exact 2D polygon distance to corridor driving centerlines
            polys = sh.polygons(txy[cand])
            pd = sh.distance(corridor_union, polys)
            near_mask = pd < OBSTACLE_CLEARANCE_M
            for ti, d_m in zip(cand[near_mask], pd[near_mask]):
                zmin = float(tz[ti].min())
                zmax = float(tz[ti].max())
                mx, my = float(mids[ti, 0]), float(mids[ti, 1])
                rz = road_surf.sample_z(mx, my)
                if rz is None:
                    continue
                rel_min = zmin - rz
                rel_max = zmax - rz
                # Check if triangle's vertical Z-span intersects vehicle clearance envelope
                if rel_max >= VEHICLE_MIN_Z_M and rel_min <= VEHICLE_MAX_Z_M:
                    near_r = min(corridor_routes, key=lambda r: sh.Point(mx, my).distance(r['line']))
                    raw_hits.append({
                        'layer': f'{grp_name}.{mname}' if grp_name == 'extension' else mname,
                        'x': mx,
                        'y': my,
                        'dist_m': float(d_m),
                        'rel_z_min': rel_min,
                        'rel_z_max': rel_max,
                        'route': f"{near_r['from']} ({near_r['street']})",
                        'node': near_r['node'],
                    })

    obstacles = cluster_obstacles(raw_hits)

    # Check parked cars within 2.5 m of seam-crossing routes
    parked_hits = []
    for idx, pc in enumerate(parked_cars):
        px, py = pc['pos'][0] / 100.0, pc['pos'][1] / 100.0
        pt = sh.Point(px, py)
        d_m = float(pt.distance(corridor_union))
        if d_m < OBSTACLE_CLEARANCE_M:
            near_r = min(corridor_routes, key=lambda r: pt.distance(r['line']))
            parked_hits.append({
                'layer': f'ParkedCar#{idx}',
                'x': px,
                'y': py,
                'dist_m': d_m,
                'rel_z_min': 0.0,
                'rel_z_max': 1.5,
                'route': f"{near_r['from']} ({near_r['street']})",
                'node': near_r['node'],
                'tris': 1,
            })

    return obstacles + parked_hits


def audit_corridor_vertical(corridor_routes, core_lanes, road_surf: RoadSurface):
    """Check height steps (> 6 cm), road mesh coverage, and grade spikes (> 1.2 %/m)."""
    steps = []
    spikes = []
    uncovered = []
    max_step_cm = 0.0
    max_dg = 0.0
    max_rim_crease = 0.0

    for r in corridor_routes:
        pts = r['pts_m']
        # Orient points starting at the core junction end
        ordered = pts if r['core_end'] == 0 else pts[::-1]
        ep = ordered[0]

        # 1. Core-to-outer lane junction height step & collinear grade jump
        best_d = 1e9
        best_cl = None
        best_ci = 0
        for cl in core_lanes:
            cpts = np.asarray(cl['pts'], dtype=float) / 100.0
            for ci in (0, -1):
                dxy = math.hypot(cpts[ci, 0] - ep[0], cpts[ci, 1] - ep[1])
                if dxy < best_d:
                    best_d = dxy
                    best_cl = (cl, cpts)
                    best_ci = ci

        if best_cl is not None:
            cl, cpts = best_cl
            dz_cm = abs(ep[2] - cpts[best_ci, 2]) * 100.0
            max_step_cm = max(max_step_cm, dz_cm)
            if dz_cm > MAX_STEP_CM:
                steps.append(
                    f"Junction Z-step {dz_cm:.1f} cm (> {MAX_STEP_CM:.0f} cm) at "
                    f"{r['from']} ({r['street']}) <-> {cl['from']}->{cl['to']} ({cl['street']})"
                )

            # Check collinear grade continuity across the junction
            if len(ordered) >= 2 and len(cpts) >= 2:
                out_vec = ordered[1, :2] - ordered[0, :2]
                out_ds = float(np.linalg.norm(out_vec))
                in_nb = cpts[1] if best_ci == 0 else cpts[-2]
                in_vec = cpts[best_ci, :2] - in_nb[:2]
                in_ds = float(np.linalg.norm(in_vec))
                if out_ds >= 0.5 and in_ds >= 0.5:
                    cos_dir = float(np.dot(out_vec, in_vec) / (out_ds * in_ds))
                    if cos_dir > 0.85:
                        g_in = (cpts[best_ci, 2] - in_nb[2]) / in_ds * 100.0
                        g_out = (ordered[1, 2] - ordered[0, 2]) / out_ds * 100.0
                        dg_j = abs(g_out - g_in) / (0.5 * (in_ds + out_ds))
                        max_dg = max(max_dg, dg_j)
                        if dg_j > MAX_DGRADE_PCT_PER_M:
                            spikes.append(
                                f"Junction grade spike {dg_j:.2f} %/m ({g_in:+.1f}% -> {g_out:+.1f}%) at "
                                f"{r['from']} ({r['street']}) <-> {cl['from']}->{cl['to']}"
                            )

        # 2. Sample along outer route: road mesh Z discrepancy, mesh coverage, and internal grade spikes
        prev_g = None
        for i in range(len(ordered)):
            px, py, pz = ordered[i]
            rz = road_surf.sample_z(px, py)
            if rz is None:
                uncovered.append(f"{r['from']} ({r['street']}) pt[{i}] at ({px:.1f}, {py:.1f}) uncovered by Road mesh")
            else:
                mdz_cm = abs(pz - rz) * 100.0
                max_step_cm = max(max_step_cm, mdz_cm)
                if mdz_cm > MAX_STEP_CM:
                    steps.append(
                        f"Road mesh Z-offset {mdz_cm:.1f} cm (> {MAX_STEP_CM:.0f} cm) on "
                        f"{r['from']} ({r['street']}) at ({px:.1f}, {py:.1f})"
                    )
            if i > 0:
                a, b = ordered[i - 1], ordered[i]
                ds = math.hypot(b[0] - a[0], b[1] - a[1])
                if ds >= 0.2:
                    g = (b[2] - a[2]) / ds * 100.0
                    if prev_g is not None:
                        dg = abs(g - prev_g) / ds
                        max_dg = max(max_dg, dg)
                        if dg > MAX_DGRADE_PCT_PER_M:
                            spikes.append(
                                f"Grade spike {dg:.2f} %/m ({prev_g:+.1f}% -> {g:+.1f}%, ds={ds:.1f}m) on "
                                f"{r['from']} ({r['street']}) at ({a[0]:.1f}, {a[1]:.1f})"
                            )
                    prev_g = g

        # 3. Road mesh inner-to-outer rim crease near this route
        if road_surf.seam_edge_pts is not None:
            d_rim = sh.distance(r['line'], road_surf.seam_edge_pts)
            near_rim = np.where(d_rim < 5.0)[0]
            if len(near_rim):
                max_rim_crease = max(max_rim_crease, max(road_surf.seam_edges[idx][2] for idx in near_rim))

    return {
        'steps': steps,
        'spikes': spikes,
        'uncovered': uncovered,
        'max_step_cm': max_step_cm,
        'max_dg': max_dg,
        'max_rim_crease': max_rim_crease,
    }


def audit_sightlines(dist_data, routes_raw, road_surf: RoadSurface, to_local):
    """Informational 3D sightline audit from key corridors toward surveyed landmarks."""
    b_tris_list = []
    for grp_name, keys in (('meshes', ('Brick', 'Stone', 'Slate', 'Sand')), ('extension', ('Stone', 'Slate'))):
        grp = dist_data.get(grp_name, {})
        for k in keys:
            if k not in grp:
                continue
            t = np.asarray(grp[k].get('t', []), dtype=int)
            if len(t) == 0:
                continue
            v = np.asarray(grp[k]['v'], dtype=float) / 100.0
            b_tris_list.append(v[t])

    if not b_tris_list:
        return []

    b_tris = np.concatenate(b_tris_list, axis=0)
    tri_max_z = b_tris[:, :, 2].max(axis=1)
    tri_ctr_xy = b_tris[:, :, :2].mean(axis=1)

    def ray_clear(vx, vy, vz, lx, ly, lm_top_z, self_rad):
        eye_z = vz + 1.5
        dx, dy = lx - vx, ly - vy
        dist_m = math.hypot(dx, dy)
        if dist_m < self_rad + 15.0:
            return True, dist_m, 90.0
        ux, uy = dx / dist_m, dy / dist_m
        target_elev = math.degrees(math.atan2(lm_top_z - eye_z, dist_m))

        rel_x = tri_ctr_xy[:, 0] - vx
        rel_y = tri_ctr_xy[:, 1] - vy
        along = rel_x * ux + rel_y * uy
        perp = np.abs(-rel_x * uy + rel_y * ux)
        cand = np.where((along > 6.0) & (along < dist_m - self_rad) & (perp < 30.0))[0]
        if len(cand) == 0:
            return True, dist_m, target_elev
        t_dist = np.hypot(tri_ctr_xy[cand, 0] - lx, tri_ctr_xy[cand, 1] - ly)
        cand = cand[t_dist > self_rad]
        if len(cand) == 0:
            return True, dist_m, target_elev

        ray = sh.LineString([(vx, vy), (lx, ly)])
        hit_mask = sh.intersects(sh.polygons(b_tris[cand, :, :2]), ray)
        hit_idx = cand[hit_mask]
        if len(hit_idx) == 0:
            return True, dist_m, target_elev
        d_hits = np.maximum(6.0, along[hit_idx])
        elevs = np.degrees(np.arctan2(tri_max_z[hit_idx] - eye_z, d_hits))
        return bool(float(elevs.max()) < target_elev), dist_m, target_elev

    results = []
    for lm_name, lat, lon, crown_h, self_rad, streets in LANDMARKS:
        lx, ly = to_local(lat, lon)
        base_z = road_surf.sample_z(lx, ly)
        if base_z is None:
            base_z = -2.0  # False Creek basin near sea level relative to 8.215m datum
        lm_top_z = base_z + crown_h

        corridor_rows = []
        total_clear = 0
        total_samples = 0
        for st in streets:
            tot = 0
            clr = 0
            best = None
            for r in routes_raw:
                if st.lower() not in r['street'].lower():
                    continue
                pts = np.asarray(r['pts'], dtype=float) / 100.0
                for p in pts[::5]:
                    d = math.hypot(p[0] - lx, p[1] - ly)
                    if d < self_rad + 20.0 or d > 1300.0:
                        continue
                    tot += 1
                    ok, dm, te = ray_clear(p[0], p[1], p[2], lx, ly, lm_top_z, self_rad)
                    if ok:
                        clr += 1
                        if best is None or dm < best[0]:
                            best = (dm, p[0], p[1], te)
            if tot > 0:
                total_clear += clr
                total_samples += tot
                corridor_rows.append((st, clr, tot, best))

        results.append({
            'name': lm_name,
            'lat': lat,
            'lon': lon,
            'local': (lx, ly),
            'crown_z': lm_top_z,
            'total_clear': total_clear,
            'total_samples': total_samples,
            'corridors': corridor_rows,
        })
    return results


def main():
    root = Path(__file__).resolve().parents[2]
    dist_path = root / 'Tools/Downtown/district.json'
    routes_path = root / 'Tools/Downtown/routes.json'
    downtown_path = root / 'Content/Yaletown/Data/downtown.json'
    network_path = root / 'Tools/Yaletown/network.json'

    dist = load_json(dist_path)
    routes_raw = load_json(routes_path)
    dt_data = load_json(downtown_path) if downtown_path.exists() else {}
    net_data = load_json(network_path) if network_path.exists() else {}

    core_lanes = [l for l in dt_data.get('lanes', []) if not str(l.get('from', '')).startswith('dt')]
    parked_cars = dt_data.get('parked_cars', [])
    nodes = net_data.get('nodes', {})

    lon0, lat0 = (
        nodes['MD']['lonlat']
        if 'MD' in nodes and 'lonlat' in nodes['MD']
        else (DEFAULT_ORIGIN_LON, DEFAULT_ORIGIN_LAT)
    )
    to_local = make_local_projector(lon0, lat0)

    print('=== Yaletown-to-Downtown Seam Audit (Drive11) ===')
    print(
        f"Loaded district.json ({len(dist.get('meshes', {}))} core meshes, "
        f"{len(dist.get('extension', {}))} extension meshes), "
        f"routes.json ({len(routes_raw)} outer routes), "
        f"{len(core_lanes)} core lanes, {len(parked_cars)} parked cars"
    )

    road_surf = RoadSurface(dist['meshes']['Road'])
    has_barrier_mesh = 'Barrier' in dist.get('meshes', {}) or 'Barrier' in dist.get('extension', {})
    print(
        f"Road mesh: {len(road_surf.t)} tris "
        f"({int(road_surf.is_inner.sum())} inner 2m + {int((~road_surf.is_inner).sum())} outer TIN), "
        f"{len(road_surf.seam_edges)} inner-outer rim edges, "
        f"nonmanifold={road_surf.nonmanifold_edges}, "
        f"Barrier mesh={'PRESENT' if has_barrier_mesh else 'removed (0)'}"
    )

    if core_lanes:
        core_lines = sh.MultiLineString([[(p[0] / 100.0, p[1] / 100.0) for p in l['pts']] for l in core_lanes])
    else:
        # Fallback to network links if downtown.json isn't present
        core_lines = sh.MultiLineString([lk['xy'] for lk in net_data.get('links', []) if lk.get('mode') != 'plaza'])

    # Find every outer route that touches or crosses the Yaletown perimeter seam
    seam_routes = []
    for r in routes_raw:
        pts_m = np.asarray(r['pts'], dtype=float) / 100.0
        line = sh.LineString(pts_m[:, :2])
        if line.distance(core_lines) <= SEAM_TOUCH_DIST_M:
            d0 = float(sh.Point(pts_m[0, :2]).distance(core_lines))
            d1 = float(sh.Point(pts_m[-1, :2]).distance(core_lines))
            core_end = 0 if d0 <= d1 else -1
            ep = pts_m[core_end]
            if nodes:
                nearest_node = min(
                    nodes.keys(),
                    key=lambda k: math.hypot(ep[0] - nodes[k]['xy'][0], ep[1] - nodes[k]['xy'][1]),
                )
            else:
                nearest_node = '?'
            corridor = classify_seam_corridor(r['street'], nearest_node)
            seam_routes.append({
                'from': r['from'],
                'to': r['to'],
                'street': r['street'],
                'pts_m': pts_m,
                'line': line,
                'core_end': core_end,
                'node': nearest_node,
                'corridor': corridor,
            })

    corridor_order = [
        'Davie -> Pacific Blvd',
        'Davie -> Granville/Robson',
        'Nelson -> Cambie/BC Place',
        'Homer & Richards -> Smithe/Robson',
        'Drake -> Pacific',
        'Other Perimeter Exits (Helmcken & Nelson NW)',
    ]
    by_corridor = defaultdict(list)
    for sr in seam_routes:
        by_corridor[sr['corridor']].append(sr)

    print(f'\n--- Exit Corridor Audit ({len(seam_routes)} seam-crossing routes across {len(corridor_order)} corridors) ---')
    blocking_total = 0
    step_fail_total = 0
    spike_warn_total = 0
    corridor_statuses = {}

    for cname in corridor_order:
        croutes = by_corridor.get(cname, [])
        if not croutes:
            corridor_statuses[cname] = 'WARN'
            print(f'\n[WARN] {cname}: no seam-crossing routes matched')
            continue

        obs = audit_corridor_obstacles(croutes, dist, road_surf, parked_cars)
        vert = audit_corridor_vertical(croutes, core_lanes, road_surf)

        corridor_blockers = len(obs) + len(vert['steps']) + len(vert['uncovered'])
        blocking_total += corridor_blockers
        step_fail_total += len(vert['steps']) + len(vert['uncovered'])
        spike_warn_total += len(vert['spikes'])

        if corridor_blockers > 0:
            status = 'FAIL'
        elif vert['spikes']:
            status = 'WARN'
        else:
            status = 'PASS'
        corridor_statuses[cname] = status

        route_list = ', '.join(f"{r['from']}:{r['street']}@{r['node']}" for r in croutes)
        print(f'\n[{status}] {cname}')
        print(f'  Routes ({len(croutes)}): {route_list}')
        print(
            f"  Vertical: max_step={vert['max_step_cm']:.1f} cm (limit {MAX_STEP_CM:.0f} cm) | "
            f"max_dgrade={vert['max_dg']:.2f} %/m (limit {MAX_DGRADE_PCT_PER_M:.1f} %/m) | "
            f"max_rim_crease={vert['max_rim_crease']:.2f} deg"
        )
        if obs:
            print(f'  BLOCKING OBSTRUCTIONS (< {OBSTACLE_CLEARANCE_M:.1f} m at car height): {len(obs)}')
            for o in obs:
                print(
                    f"    - {o['layer']} at ({o['x']:.1f}, {o['y']:.1f}) m: "
                    f"d={o['dist_m']:.2f} m from {o['route']} "
                    f"(rel_z=[{o['rel_z_min']:+.2f}, {o['rel_z_max']:+.2f}] m, {o['tris']} tris)"
                )
        else:
            print(f'  Clearance: CLEAR (0 barriers/poles/hydrants/curbs/parked cars within {OBSTACLE_CLEARANCE_M:.1f} m)')
        for s in vert['steps']:
            print(f'  BLOCKING STEP: {s}')
        for u in vert['uncovered']:
            print(f'  BLOCKING GAP: {u}')
        for sp in vert['spikes']:
            print(f'  WARN GRADE SPIKE: {sp}')

    # Informational landmark sightline audit (does not fail exit code)
    print('\n--- Landmark Sightline Check (Informational) ---')
    lm_meshes = dist.get('landmark_meshes', {})
    print(
        f"  district.json landmark_meshes: {len(lm_meshes)} mesh(es)"
        + (' (awaiting surveyed Drive11 landmark builds)' if not lm_meshes else '')
    )
    sightlines = audit_sightlines(dist, routes_raw, road_surf, to_local)
    for sl in sightlines:
        pct = (100.0 * sl['total_clear'] / sl['total_samples']) if sl['total_samples'] else 0.0
        tag = 'CLEAR' if sl['total_clear'] > 0 else 'WARN'
        print(
            f"\n  [{tag}] {sl['name']} ({sl['lat']:.4f} N, {sl['lon']:.4f} W) -> "
            f"local ({sl['local'][0]:.1f}, {sl['local'][1]:.1f}) m, crown_z~{sl['crown_z']:.1f} m "
            f"| {sl['total_clear']}/{sl['total_samples']} corridor samples unobstructed ({pct:.1f}%)"
        )
        for st, clr, tot, best in sl['corridors']:
            if best:
                binfo = f"closest clear @ d={best[0]:.0f} m ({best[1]:.0f}, {best[2]:.0f}) elev={best[3]:.1f} deg"
            else:
                binfo = 'occluded along sampled corridor'
            print(f"    - {st:20s}: {clr:3d}/{tot:3d} clear ({100.0 * clr / tot:5.1f}%) | {binfo}")

    # Final Summary
    n_pass = sum(1 for v in corridor_statuses.values() if v == 'PASS')
    n_warn = sum(1 for v in corridor_statuses.values() if v == 'WARN')
    n_fail = sum(1 for v in corridor_statuses.values() if v == 'FAIL')
    print('\n=== Seam Audit Summary ===')
    print(
        f'Corridors: {n_pass} PASS, {n_warn} WARN, {n_fail} FAIL | '
        f'Blocking obstructions: {blocking_total} (steps/gaps: {step_fail_total}) | '
        f'Grade spike warnings: {spike_warn_total}'
    )
    if blocking_total > 0 or road_surf.nonmanifold_edges > 0:
        print('RESULT: FAIL (true blocking driving obstructions detected across Yaletown-Downtown seam)')
        sys.exit(1)
    print('RESULT: PASS (no blocking driving obstructions across Yaletown-Downtown seam)')
    sys.exit(0)


if __name__ == '__main__':
    main()
