"""Drive18 Phase 3: Citywide North American Road Markings (Double Yellow Centerlines, Dashed White Lane Dividers & Outer Crosswalks).

Run from project root:
    uv run --no-project --with "shapely>=2.1" --with scipy python Tools/Downtown/road_markings18.py

Outputs:
    Tools/Downtown/road_markings18.json

All meshes use 960 m super-chunks, exact RoadSurface barycentric crest-lift (+0.032 m so 0 Z-fighting!),
NoCollision, cast_shadow=False, cm vertices, UE 5.9 LH outward winding, explicit UV0, < 45,000 tris.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
import sys

import numpy as np
import shapely as sh

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from street_ground12 import ChunkBuilder, RoadSurface


def emit_road_ribbon(
    builder: ChunkBuilder,
    road: RoadSurface,
    role: str,
    p0: np.ndarray,
    p1: np.ndarray,
    nx: float,
    ny: float,
    lat_offset: float,
    half_w: float,
    z_off: float,
) -> None:
    c0 = p0 + np.array([(lat_offset - half_w) * nx, (lat_offset - half_w) * ny])
    c1 = p1 + np.array([(lat_offset - half_w) * nx, (lat_offset - half_w) * ny])
    c2 = p1 + np.array([(lat_offset + half_w) * nx, (lat_offset + half_w) * ny])
    c3 = p0 + np.array([(lat_offset + half_w) * nx, (lat_offset + half_w) * ny])
    mid = 0.25 * (c0 + c1 + c2 + c3)
    zs = road.z_at(np.vstack([c0, c1, c2, c3, mid]))
    crest = max(0.0, float(zs[4] - zs[:4].mean()))
    zf = zs[:4] + z_off + crest
    builder.add_quad(
        role,
        [(c0[0], c0[1], zf[0]), (c1[0], c1[1], zf[1]), (c2[0], c2[1], zf[2]), (c3[0], c3[1], zf[3])],
        [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)],
        want_normal=(0.0, 0.0, 1.0),
    )


def main() -> None:
    print("Building Phase 3 (Drive18): Citywide Double Yellow Centerlines, White Lane Dashes & Crosswalks...")
    district = json.loads((HERE / "district.json").read_text(encoding="utf8"))
    routes = json.loads((HERE / "routes.json").read_text(encoding="utf8"))
    road = RoadSurface(district["meshes"]["Road"])

    # Skip core Yaletown (already has authored M_Paint lane lines & crosswalks)
    core_pts = np.asarray(district["meshes"]["Pavement"]["v"], dtype=np.float64)[:, :2] / 100.0
    core_zone = sh.MultiPoint(core_pts[::4]).convex_hull.buffer(10.0)

    # Bidirectional arterials receiving crisp North American DOUBLE YELLOW centerlines
    yellow_streets = {
        "W Georgia St", "Burrard St", "Pacific Blvd", "Pacific St", "Cambie St",
        "Robson St", "Granville St", "Davie St", "Denman St", "Beach Ave",
        "Beach Cres", "W Cordova St", "W Hastings St", "W Pender St", "Alberni St",
        "Thurlow St", "Bute St", "Chilco St", "Expo Blvd", "Quebec St",
    }
    # Multi-lane one-way or wide arterials receiving dashed white lane dividers
    white_dash_streets = {
        "Howe St", "Hornby St", "Seymour St", "Richards St", "Homer St",
        "Nelson St", "Smithe St", "Dunsmuir St", "Helmcken St", "Drake St",
        "W Georgia St", "Burrard St", "Pacific Blvd", "Cambie St", "W Hastings St",
    }
    # Outer intersections needing crisp painted crosswalk bars (excluding Robson/Granville/Davie already marked in Drive11)
    xwalk_streets = {
        "W Georgia St", "Burrard St", "Pacific Blvd", "Cambie St", "Denman St",
        "W Hastings St", "W Pender St", "Howe St", "Hornby St", "Seymour St",
        "Richards St", "Smithe St", "Nelson St", "Dunsmuir St",
    }

    builder = ChunkBuilder()
    seen_segments: set[tuple[int, int, int, int]] = set()
    yellow_quads = 0
    white_dashes = 0
    xwalk_bars = 0

    for l in routes:
        st = l.get("street", "")
        if st not in yellow_streets and st not in white_dash_streets and st not in xwalk_streets:
            continue
        pts_xy = np.asarray(l["pts"], dtype=np.float64)[:, :2] / 100.0
        ls = sh.LineString(pts_xy)
        if ls.length < 22.0:
            continue

        # Deduplicate opposite-direction route edges sharing the same physical street centerline
        a_key = (round(pts_xy[0, 0] / 4.0), round(pts_xy[0, 1] / 4.0))
        b_key = (round(pts_xy[-1, 0] / 4.0), round(pts_xy[-1, 1] / 4.0))
        seg_id = (*a_key, *b_key) if a_key <= b_key else (*b_key, *a_key)
        if seg_id in seen_segments:
            continue
        seen_segments.add(seg_id)

        mid_pt = ls.interpolate(ls.length * 0.5)
        if core_zone.contains(mid_pt):
            continue

        # Trim 9.5 m at both ends so centerlines & lane dashes stop cleanly at intersection crosswalks!
        sub = sh.ops.substring(ls, 9.5, ls.length - 9.5)
        if sub.is_empty or sub.geom_type != "LineString" or sub.length < 6.0:
            continue

        # 1. Double Yellow Centerlines (two 11 cm yellow ribbons separated by 18 cm gap)
        if st in yellow_streets:
            spts = np.asarray(sub.segmentize(12.0).coords, dtype=np.float64)
            for i in range(len(spts) - 1):
                p0, p1 = spts[i], spts[i + 1]
                dv = p1 - p0
                L = float(np.linalg.norm(dv))
                if L < 1.0:
                    continue
                nx, ny = -dv[1] / L, dv[0] / L
                emit_road_ribbon(builder, road, "YellowLine", p0, p1, nx, ny, -0.15, 0.06, 0.032)
                emit_road_ribbon(builder, road, "YellowLine", p0, p1, nx, ny, +0.15, 0.06, 0.032)
                yellow_quads += 2

        # 2. Dashed White Lane Dividers (3.0 m dash every 9.0 m at +-3.15 m offset on wide arterials, or 0 m on one-ways)
        if st in white_dash_streets:
            offsets = (-3.10, +3.10) if st in yellow_streets else (0.0,)
            d = 1.5
            while d + 3.0 < sub.length - 1.0:
                q0 = sub.interpolate(d)
                q1 = sub.interpolate(d + 3.0)
                p0 = np.array([q0.x, q0.y])
                p1 = np.array([q1.x, q1.y])
                dv = p1 - p0
                L = float(np.linalg.norm(dv))
                if L > 0.5:
                    nx, ny = -dv[1] / L, dv[0] / L
                    for off in offsets:
                        emit_road_ribbon(builder, road, "WhiteDash", p0, p1, nx, ny, off, 0.065, 0.033)
                        white_dashes += 1
                d += 9.5

        # 3. Crisp Intersection Stop Bars & Zebra Crosswalk Stripes at both ends of outer arterials
        if st in xwalk_streets and ls.length >= 34.0:
            for end_d in (8.2, ls.length - 8.2):
                q0 = ls.interpolate(max(0.0, end_d - 1.1))
                q1 = ls.interpolate(min(ls.length, end_d + 1.1))
                p0 = np.array([q0.x, q0.y])
                p1 = np.array([q1.x, q1.y])
                if core_zone.contains(sh.Point(p0[0], p0[1])):
                    continue
                dv = p1 - p0
                L = float(np.linalg.norm(dv))
                if L < 0.5:
                    continue
                nx, ny = -dv[1] / L, dv[0] / L
                for stripe_off in (-3.6, -2.4, -1.2, 0.0, 1.2, 2.4, 3.6):
                    emit_road_ribbon(builder, road, "WhiteDash", p0, p1, nx, ny, stripe_off, 0.24, 0.035)
                    xwalk_bars += 1

    total_verts = sum(len(m["v"]) for m in builder.meshes.values())
    total_tris = sum(len(m["t"]) for m in builder.meshes.values())
    payload = {
        "meshes": dict(builder.meshes),
        "counts": {
            "yellow_line_quads": yellow_quads,
            "white_lane_dashes": white_dashes,
            "outer_crosswalk_bars": xwalk_bars,
            "chunks": len(builder.meshes),
            "verts": total_verts,
            "tris": total_tris,
        },
    }
    out_path = HERE / "road_markings18.json"
    out_path.write_text(json.dumps(payload), encoding="utf8")
    print(f"Wrote {out_path} ({out_path.stat().st_size / 1e6:.2f} MB)")
    print(f"Counts: {payload['counts']}")
    assert total_tris < 45_000, f"Tri budget exceeded: {total_tris}"


if __name__ == "__main__":
    main()
