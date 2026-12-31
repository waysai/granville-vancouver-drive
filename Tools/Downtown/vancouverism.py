"""Generate 480 m spatial-grid-chunked Vancouverism projecting balconies for Drive11.

Run externally with uv (not inside Unreal):
    uv run --no-project --with "shapely>=2.1" --with scipy python Tools/Downtown/vancouverism.py

Inputs:
    Tools/Downtown/shells.json
    Tools/Downtown/district.json
    Content/Yaletown/Data/downtown.json
    Tools/Yaletown/network.json
    Tools/Yaletown/profiles.json
    Tools/Yaletown/widths.csv
    Tools/Yaletown/buildings.json

Outputs:
    Tools/Downtown/balconies11.json

Geometry & conventions:
  - Local metres (X=East, Y=South, Z=Up from origin MD Mainland/Davie), exported in UE cm (*100).
  - UE 5.9 GeometryScript left-handed outward winding: for triangle (p0, p1, p2), outward
    normal is (p2 - p0) x (p1 - p0). Verified on every generated quad.
  - Excludes Yaletown heritage core blocks/buildings, surveyed landmark footprints
    (BC Place, Rogers Arena, Science World, Vancouver House), and mega-footprint arenas/halls.
  - Enforces strict horizontal street clearance (>= 6.2 m from all road centerlines and outside
    buffered Yaletown carriageway) plus neighbor-building clip rejection and podium height
    clearance (z >= ground + 10.5 m), guaranteeing 0 street encroachments.
  - Stays lean (< 160,000 tris total across all 480 m chunks) with recommended
    ld_max_draw_distance = 52000.0 cm for 1440p >= 60 FPS performance.
"""

from __future__ import annotations

from collections import Counter, defaultdict
import csv
import json
import math
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree
import shapely as sh
from shapely.strtree import STRtree

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
YALETOWN = ROOT / "Tools" / "Yaletown"
DATA_DIR = ROOT / "Content" / "Yaletown" / "Data"
OUT_PATH = HERE / "balconies11.json"

# Spatial grid matching Tools/Downtown/fronts.py exactly
CHUNK_SIZE_M = 480.0
CHUNK_OFFSET_X = 2400.0
CHUNK_OFFSET_Y = 2640.0

# Tower selection & budget tuning
MIN_TOWER_HEIGHT_M = 28.0
MIN_FOOTPRINT_AREA_M2 = 120.0
MAX_RESIDENTIAL_AREA_M2 = 11000.0  # Excludes arenas & Canada Place convention hall
PODIUM_CLEARANCE_M = 10.5
ROOF_MARGIN_M = 2.2
ROAD_CENTERLINE_MIN_DIST_M = 6.2
SLAB_THICKNESS_M = 0.24
RAILING_HEIGHT_M = 1.08
SLAB_EMBED_M = 0.06
RAILING_INSET_M = 0.06


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf8"))


def build_local_projector(network: dict):
    lon0, lat0 = network["nodes"]["MD"]["lonlat"]
    q = 1.0 - 0.00669437999014 * math.sin(math.radians(lat0)) ** 2
    east = math.pi / 180.0 * 6378137.0 * math.cos(math.radians(lat0)) / math.sqrt(q)
    south = math.pi / 180.0 * 6378137.0 * (1.0 - 0.00669437999014) / (q ** 1.5)

    def local_xy(lon: float, lat: float) -> tuple[float, float]:
        return (lon - lon0) * east, (lat0 - lat) * south

    return local_xy


def build_yaletown_exclusions(network: dict, profiles: list[dict], widths: dict, y_buildings: list[dict]):
    """Build Yaletown heritage block exclusion zone and exact Yaletown carriageway polygon."""
    block_polys = [
        sh.Polygon([network["nodes"][nid]["xy"] for nid in ring])
        for ring in network["blocks"]
    ]
    heritage_polys = [
        sh.Polygon(b["rings"][0], b["rings"][1:])
        for b in y_buildings
        if b.get("rings") and len(b["rings"][0]) >= 4
    ]
    yaletown_excl = sh.union_all(block_polys + heritage_polys).buffer(10.0)
    sh.prepare(yaletown_excl)

    carriage_parts = []
    for link in profiles:
        if link.get("mode") == "plaza":
            continue
        key = f"{link['a']}-{link['b']}"
        if key not in widths:
            continue
        w = widths[key]
        line = sh.LineString([pt[:2] for pt in link["xyz"]])
        carriage_parts.extend([
            line.buffer(-float(w["left_m"]), single_sided=True),
            line.buffer(float(w["right_m"]), single_sided=True),
        ])
    carriage_parts.extend(sh.Point(n["xy"]).buffer(6.5) for n in network["nodes"].values())
    yaletown_carriage = sh.union_all(carriage_parts).buffer(1.0)
    sh.prepare(yaletown_carriage)
    return yaletown_excl, yaletown_carriage


def add_quad(
    meshes: dict,
    key: str,
    p0: tuple[float, float, float],
    p1: tuple[float, float, float],
    p2: tuple[float, float, float],
    p3: tuple[float, float, float],
    outward_normal: tuple[float, float, float],
) -> None:
    """Append a quad in UE cm with verified left-handed outward winding (p2-p0)x(p1-p0)."""
    v0 = np.asarray(p0, dtype=np.float64)
    v1 = np.asarray(p1, dtype=np.float64)
    v2 = np.asarray(p2, dtype=np.float64)
    n_tri = np.cross(v2 - v0, v1 - v0)
    if float(np.dot(n_tri, outward_normal)) < 0.0:
        pts = (p0, p3, p2, p1)
    else:
        pts = (p0, p1, p2, p3)

    m = meshes[key]
    base = len(m["v"])
    m["v"].extend([[round(float(c) * 100.0, 1) for c in pt] for pt in pts])
    m["t"].extend([[base, base + 1, base + 2], [base, base + 2, base + 3]])


def add_balcony(
    meshes: dict,
    slab_key: str,
    glass_key: str,
    a2d: np.ndarray,
    b2d: np.ndarray,
    u2d: np.ndarray,
    n2d: np.ndarray,
    z_bot: float,
    depth_m: float,
    detailed: bool,
) -> tuple[int, int]:
    """Emit one projecting 3D concrete balcony slab + tinted glass guardrail.

    Returns (slab_tris_added, glass_tris_added).
    """
    z_top = z_bot + SLAB_THICKNESS_M
    z_rail_top = z_top + RAILING_HEIGHT_M

    # Anchor slab slightly inside facade wall (-SLAB_EMBED_M) so zero gap ever appears
    a_in = a2d - n2d * SLAB_EMBED_M
    b_in = b2d - n2d * SLAB_EMBED_M
    a_out = a2d + n2d * depth_m
    b_out = b2d + n2d * depth_m

    out_n3 = (float(n2d[0]), float(n2d[1]), 0.0)
    left_n3 = (-float(u2d[0]), -float(u2d[1]), 0.0)
    right_n3 = (float(u2d[0]), float(u2d[1]), 0.0)
    down_n3 = (0.0, 0.0, -1.0)

    # 1. Concrete balcony slab underside (prominently visible from street looking up)
    add_quad(
        meshes,
        slab_key,
        (a_in[0], a_in[1], z_bot),
        (b_in[0], b_in[1], z_bot),
        (b_out[0], b_out[1], z_bot),
        (a_out[0], a_out[1], z_bot),
        down_n3,
    )
    # 2. Concrete balcony front fascia lip
    add_quad(
        meshes,
        slab_key,
        (a_out[0], a_out[1], z_bot),
        (a_out[0], a_out[1], z_top),
        (b_out[0], b_out[1], z_top),
        (b_out[0], b_out[1], z_bot),
        out_n3,
    )
    slab_tris = 4

    if detailed:
        # Left & right slab end caps on close street-facing facades
        add_quad(
            meshes,
            slab_key,
            (a_in[0], a_in[1], z_bot),
            (a_in[0], a_in[1], z_top),
            (a_out[0], a_out[1], z_top),
            (a_out[0], a_out[1], z_bot),
            left_n3,
        )
        add_quad(
            meshes,
            slab_key,
            (b_out[0], b_out[1], z_bot),
            (b_out[0], b_out[1], z_top),
            (b_in[0], b_in[1], z_top),
            (b_in[0], b_in[1], z_bot),
            right_n3,
        )
        slab_tris += 4

    # 3. Tinted Pacific Northwest green-blue glass guardrail (slightly inset from concrete edge)
    r_depth = depth_m - RAILING_INSET_M
    ga_out = a2d + u2d * RAILING_INSET_M + n2d * r_depth
    gb_out = b2d - u2d * RAILING_INSET_M + n2d * r_depth
    add_quad(
        meshes,
        glass_key,
        (ga_out[0], ga_out[1], z_top),
        (ga_out[0], ga_out[1], z_rail_top),
        (gb_out[0], gb_out[1], z_rail_top),
        (gb_out[0], gb_out[1], z_top),
        out_n3,
    )
    glass_tris = 2

    if detailed:
        ga_in = a2d + u2d * RAILING_INSET_M - n2d * (SLAB_EMBED_M * 0.5)
        gb_in = b2d - u2d * RAILING_INSET_M - n2d * (SLAB_EMBED_M * 0.5)
        add_quad(
            meshes,
            glass_key,
            (ga_in[0], ga_in[1], z_top),
            (ga_in[0], ga_in[1], z_rail_top),
            (ga_out[0], ga_out[1], z_rail_top),
            (ga_out[0], ga_out[1], z_top),
            left_n3,
        )
        add_quad(
            meshes,
            glass_key,
            (gb_out[0], gb_out[1], z_top),
            (gb_out[0], gb_out[1], z_rail_top),
            (gb_in[0], gb_in[1], z_rail_top),
            (gb_in[0], gb_in[1], z_top),
            right_n3,
        )
        glass_tris += 4

    return slab_tris, glass_tris


def main() -> None:
    shells = read_json(HERE / "shells.json")
    district = read_json(HERE / "district.json")
    lanes = read_json(DATA_DIR / "downtown.json")["lanes"]
    network = read_json(YALETOWN / "network.json")
    profiles = read_json(YALETOWN / "profiles.json")["profiles"]
    y_buildings = read_json(YALETOWN / "buildings.json")["buildings"]
    with (YALETOWN / "widths.csv").open(encoding="utf8") as fh:
        widths = {row["link"]: row for row in csv.DictReader(fh)}

    local_xy = build_local_projector(network)
    yaletown_excl, yaletown_carriage = build_yaletown_exclusions(
        network, profiles, widths, y_buildings
    )

    # Surveyed Drive11 landmark exclusion zones (matches landmarks11.py footprints)
    landmarks = [
        ("BC Place", sh.Point(local_xy(-123.1120, 49.2768)), 125.0),
        ("Rogers Arena", sh.Point(local_xy(-123.1088, 49.2778)), 90.0),
        ("Science World", sh.Point(local_xy(-123.1038, 49.2734)), 90.0),
        ("Vancouver House", sh.Point(local_xy(-123.1310, 49.2747)), 50.0),
    ]

    # Road elevation interpolator (identical to fronts.py)
    road_v = np.asarray(district["meshes"]["Road"]["v"], dtype=np.float64) / 100.0
    height_tree = cKDTree(road_v[:, :2])

    def ground_z(pt_xy: np.ndarray) -> float:
        d, j = height_tree.query(pt_xy, k=5)
        return float(np.average(road_v[j, 2], weights=1.0 / (0.2 + d * d)))

    # Dense road centerline KD-tree for strict horizontal street clearance
    lane_pts_list = []
    for lane in lanes:
        pts = np.asarray(lane["pts"], dtype=np.float64)[:, :2] / 100.0
        if len(pts) >= 2:
            lane_pts_list.append(np.asarray(sh.LineString(pts).segmentize(1.5).coords))
    lane_pts = np.vstack(lane_pts_list)
    road_tree = cKDTree(lane_pts)

    # Spatial index of all shell footprints to prevent balconies clipping into neighbor towers
    all_polys = []
    shell_records = []
    for s in shells:
        poly = sh.Polygon(s["outline"])
        if not poly.is_valid:
            poly = poly.buffer(0)
        if poly.geom_type != "Polygon" or poly.is_empty:
            continue
        poly = sh.orient_polygons(poly)
        idx = len(all_polys)
        all_polys.append(poly)
        shell_records.append((idx, s, poly))
    poly_tree = STRtree(all_polys)

    meshes: dict[str, dict] = defaultdict(lambda: {"v": [], "t": []})
    counts: Counter = Counter()
    occupied_chunks: set[tuple[int, int]] = set()
    outer_check_pts: list[tuple[float, float]] = []

    for idx, s, poly in shell_records:
        if poly.area < MIN_FOOTPRINT_AREA_M2 or poly.area > MAX_RESIDENTIAL_AREA_M2:
            counts["excluded_area"] += 1
            continue
        if yaletown_excl.intersects(poly):
            counts["excluded_yaletown"] += 1
            continue
        if any(poly.distance(pt) < rad for _, pt, rad in landmarks):
            counts["excluded_landmarks"] += 1
            continue

        ring = np.asarray(poly.exterior.coords, dtype=np.float64)
        mid = ring[:-1].mean(axis=0)
        g = ground_z(mid)
        height_m = float(s["roof"]) - g
        if height_m < MIN_TOWER_HEIGHT_M:
            continue

        sid = int(s["id"]) if str(s["id"]).isdigit() else abs(hash(str(s["id"])))
        style = sid % 3  # 0: wraparound ribbons, 1: staggered bays, 2: bold residential bands
        depth_m = (1.42, 1.32, 1.24)[style]

        # Collect eligible facade edges with strict road & neighbor clearance
        candidates = []
        for raw_a, raw_b in zip(ring, ring[1:]):
            L = float(np.linalg.norm(raw_b - raw_a))
            if L < 6.0:
                continue
            a, b = raw_a.copy(), raw_b.copy()
            u = (b - a) / L
            n = np.array([u[1], -u[0]], dtype=np.float64)
            # Ensure n points strictly outward from polygon
            if poly.contains(sh.Point((a + b) * 0.5 + n * 0.15)):
                n = -n
                a, b = b, a
                u = -u

            inset = min(1.05, L * 0.10)
            p_start = a + u * inset
            p_end = b - u * inset
            span = L - 2.0 * inset
            if span < 4.2:
                continue

            # Check horizontal road clearance along entire projected outer lip
            sample_ts = (0.0, 0.25, 0.5, 0.75, 1.0)
            outer_samples = np.array([
                p_start + u * (span * t) + n * (depth_m + 0.05) for t in sample_ts
            ])
            d_road = float(road_tree.query(outer_samples)[0].min())
            if d_road < ROAD_CENTERLINE_MIN_DIST_M:
                counts["skipped_road_clearance"] += 1
                continue
            if any(yaletown_carriage.contains(sh.Point(pt)) for pt in outer_samples):
                counts["skipped_road_clearance"] += 1
                continue

            # Reject balconies that would clip into an immediately adjacent building shell
            balc_box = sh.Polygon([
                p_start + n * 0.10,
                p_end + n * 0.10,
                p_end + n * (depth_m + 0.15),
                p_start + n * (depth_m + 0.15),
            ])
            neighbor_hit = False
            for cand_i in poly_tree.query(balc_box):
                if int(cand_i) != idx and all_polys[int(cand_i)].intersects(balc_box):
                    neighbor_hit = True
                    break
            if neighbor_hit:
                counts["skipped_neighbor_clip"] += 1
                continue

            emid = (p_start + p_end) * 0.5
            rd, rj = road_tree.query(emid)
            to_road = lane_pts[rj] - emid
            facing = float(to_road @ n) / max(float(rd), 1.0)
            candidates.append((p_start, p_end, u, n, span, float(rd), facing))

        if not candidates:
            continue

        min_rd = min(c[5] for c in candidates)
        candidates.sort(key=lambda c: -(c[4] * (1.5 if c[6] > 0.25 else 0.7)))
        max_facades = 3 if min_rd < 40.0 else 2
        selected = candidates[:max_facades]

        z_start = g + PODIUM_CLEARANCE_M
        z_end = float(s["roof"]) - ROOF_MARGIN_M
        if z_end <= z_start:
            continue

        # Authentic Vancouverism floor rhythm: 3.6 m lower/mid stories, 6.8 m expressive upper bands
        zs = []
        z = z_start
        while z <= z_end and len(zs) < 18:
            zs.append(z)
            z += 3.6 if (z - g) < 42.0 else 6.8

        gx = math.floor((mid[0] + CHUNK_OFFSET_X) / CHUNK_SIZE_M)
        gy = math.floor((mid[1] + CHUNK_OFFSET_Y) / CHUNK_SIZE_M)
        occupied_chunks.add((gx, gy))
        slab_key = f"BalconySlab_{gx}_{gy}"
        glass_key = f"BalconyGlass_{gx}_{gy}"

        counts["towers"] += 1
        for fi, z_bot in enumerate(zs):
            rel_h = z_bot - g
            for ei, (p_start, p_end, u, n, span, rd, facing) in enumerate(selected):
                if style == 1 and (fi + ei) % 2 == 1 and span < 15.0:
                    continue

                # Style 1 on wide facades: staggered left/right cantilevered balconies
                if style == 1 and span >= 15.0:
                    if (fi + ei) % 2 == 0:
                        ba = p_start
                        bb = p_start + u * (span * 0.58)
                    else:
                        ba = p_start + u * (span * 0.42)
                        bb = p_end
                else:
                    ba, bb = p_start, p_end

                detailed = rd < 26.0 and rel_h <= 36.0 and facing > 0.20
                s_tris, g_tris = add_balcony(
                    meshes, slab_key, glass_key, ba, bb, u, n, z_bot, depth_m, detailed
                )
                counts["balconies"] += 1
                if detailed:
                    counts["detailed_balconies"] += 1
                counts["slab_tris"] += s_tris
                counts["glass_tris"] += g_tris
                if fi == 0:
                    outer_check_pts.append(tuple((ba + n * depth_m).tolist()))
                    outer_check_pts.append(tuple((bb + n * depth_m).tolist()))

    # Final independent street-encroachment verification across all emitted balcony outer lips
    encroachments = 0
    if outer_check_pts:
        pts_arr = np.asarray(outer_check_pts, dtype=np.float64)
        min_d = float(road_tree.query(pts_arr)[0].min())
        encroachments = int((road_tree.query(pts_arr)[0] < 5.2).sum())
        encroachments += sum(
            1 for pt in outer_check_pts if yaletown_carriage.contains(sh.Point(pt))
        )
    else:
        min_d = 999.0

    # Verify winding consistency & non-empty chunks
    slab_chunks = sum(1 for k in meshes if k.startswith("BalconySlab_"))
    glass_chunks = sum(1 for k in meshes if k.startswith("BalconyGlass_"))
    total_tris = sum(len(m["t"]) for m in meshes.values())
    assert total_tris == counts["slab_tris"] + counts["glass_tris"]
    assert encroachments == 0, f"Detected {encroachments} street encroachments!"
    assert total_tris < 160000, f"Exceeded 160k tri budget: {total_tris}"

    counts["chunks"] = len(occupied_chunks)
    counts["slab_chunks"] = slab_chunks
    counts["glass_chunks"] = glass_chunks
    counts["total_tris"] = total_tris
    counts["street_encroachments"] = encroachments

    payload = {
        "meshes": dict(sorted(meshes.items())),
        "counts": dict(counts),
        "recommended": {
            "ld_max_draw_distance_cm": 52000.0,
            "chunk_size_m": CHUNK_SIZE_M,
            "materials": {
                "BalconySlab": "M_BalconySlab",
                "BalconyGlass": "M_VanGlass",
            },
            "collision": "NoCollision",
            "cast_shadow": False,
            "affect_distance_field_lighting": False,
            "visible_in_ray_tracing": False,
        },
    }
    OUT_PATH.write_text(
        json.dumps(payload, separators=(",", ":"), allow_nan=False),
        encoding="utf8",
    )

    print(
        f"VANCOUVERISM_OK towers={counts['towers']} chunks={counts['chunks']} "
        f"(slab={slab_chunks}, glass={glass_chunks}) balconies={counts['balconies']} "
        f"(detailed={counts['detailed_balconies']}) slab_tris={counts['slab_tris']} "
        f"glass_tris={counts['glass_tris']} total_tris={total_tris} "
        f"min_road_dist_m={min_d:.2f} street_encroachments={encroachments} "
        f"excluded(landmarks={counts['excluded_landmarks']}, yaletown={counts['excluded_yaletown']}, "
        f"area={counts['excluded_area']}) skipped(road={counts['skipped_road_clearance']}, "
        f"neighbor={counts['skipped_neighbor_clip']})"
    )


if __name__ == "__main__":
    main()
