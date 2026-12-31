"""Drive35 Phase 2: Robson Flagship Retail, Davie Village & Denman West End (+ Rainbow Crosswalks),
Chinatown E Pender St Heritage, Granville Island Market Hub & Coal Harbour Promenade Shelters.

Run from project root:
    uv run --no-project --with scipy --with numpy --with pillow python Tools/Downtown/corridors35.py
"""

from __future__ import annotations

import json
import math
from pathlib import Path
import sys

import numpy as np
from scipy.spatial import cKDTree

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import corridor_kit as ck


def _add_davie_bute_rainbow_crosswalks(cb: ck.CorridorChunkBuilder, height_kd: cKDTree, road_v: np.ndarray) -> int:
    """Add Vancouver's iconic 4-way Rainbow Crosswalks at Davie St & Bute St (-814.94, -806.09)."""
    cx, cy = -814.94, -806.09
    # Downtown Vancouver street grid is rotated ~45 deg: Davie runs ~(-0.707, -0.707), Bute runs ~(-0.707, +0.707)
    u_dav = np.array([-0.7071, -0.7071], dtype=np.float64)
    u_but = np.array([0.7071, -0.7071], dtype=np.float64)
    colors = ["RainbowR", "RainbowO", "RainbowY", "RainbowG", "RainbowB", "RainbowP"]

    def gz(xy: np.ndarray) -> float:
        d, j = height_kd.query(xy, k=5)
        return float(np.average(road_v[j, 2], weights=1.0 / (0.2 + d * d))) + 0.032

    added = 0
    # 4 crosswalk legs offset 9.0 m from intersection center along ±u_dav and ±u_but
    for axis, cross in ((u_dav, u_but), (-u_dav, u_but), (u_but, u_dav), (-u_but, u_dav)):
        base = np.array([cx, cy]) + axis * 9.2
        half_span = 5.4   # 10.8 m crosswalk across road width
        band_w = 0.46     # 6 stripes * 0.46 m = 2.76 m total crosswalk band width
        for ci, role in enumerate(colors):
            a0 = -1.38 + ci * band_w
            a1 = a0 + band_w - 0.03
            p0 = base + axis * a0 - cross * half_span
            p1 = base + axis * a1 - cross * half_span
            p2 = base + axis * a1 + cross * half_span
            p3 = base + axis * a0 + cross * half_span
            cb.add_quad(
                role,
                [(float(p0[0]), float(p0[1]), gz(p0)),
                 (float(p1[0]), float(p1[1]), gz(p1)),
                 (float(p2[0]), float(p2[1]), gz(p2)),
                 (float(p3[0]), float(p3[1]), gz(p3))],
                (0.0, 0.0, 1.0),
            )
            added += 1
    return added


def _add_granville_island_hub(cb: ck.CorridorChunkBuilder, lights: list) -> int:
    """Dress Granville Island Public Market promenade (-941.6, 218..290, z=-2.8 m) with glowing bays, umbrellas, signage & bollards."""
    mx, my, mz = -941.6, 256.0, -2.8
    u = np.array([1.0, 0.0], dtype=np.float64)
    n = np.array([0.0, 1.0], dtype=np.float64)   # facing south toward the road (-941.6, 310.0)
    origin = np.array([mx - 28.0, my], dtype=np.float64)

    # Illuminated Public Market storefront arcade (8 bays x 7 m = 56 m) right along south edge of market plaza
    for bi in range(8):
        s0 = bi * 7.0
        s1 = s0 + 7.0
        sc = (s0 + s1) * 0.5
        # Timber & steel arcade posts
        cb.add_wall_box("MarketTimber", origin, u, n, s0, s0 + 0.36, 0.0, 0.40, mz, mz + 4.4, uv_tile_m=2.0)
        if bi == 7:
            cb.add_wall_box("MarketTimber", origin, u, n, s1 - 0.36, s1, 0.0, 0.40, mz, mz + 4.4, uv_tile_m=2.0)
        # Warm glowing market bakery/produce bay
        cb.add_atlas_panel("Interior", origin, u, n, s0 + 0.40, s1 - 0.40, 0.14, mz + 0.75, mz + 3.65, 10 + (bi % 4), cols=4, rows=4)
        # Projecting crimson market awning + glowing warm under-strip
        cb.add_wall_box("CanopyCrimson", origin, u, n, s0 + 0.10, s1 - 0.10, 0.25, 2.35, mz + 3.70, mz + 3.92, uv_tile_m=2.0)
        cb.add_wall_box("WarmGlow", origin, u, n, s0 + 0.50, s1 - 0.50, 1.0, 1.45, mz + 3.58, mz + 3.68, uv_tile_m=1.0)
        # Illuminated PUBLIC MARKET sign plaques on central bays
        if bi in (1, 3, 5, 6):
            cb.add_wall_box("CastIron", origin, u, n, sc - 1.55, sc + 1.55, 2.25, 2.38, mz + 3.94, mz + 4.66, uv_tile_m=1.5)
            cb.add_atlas_panel("Signs", origin, u, n, sc - 1.50, sc + 1.50, 2.40, mz + 3.98, mz + 4.62, 31, cols=4, rows=8)
        # Festive patio umbrellas & timber bollards out on the promenade (y = 264..274 m, safely 36 m clear of road!)
        ux = origin[0] + sc
        uy = my + 8.5
        u_orig = np.array([ux, uy])
        cb.add_wall_box("CastIron", u_orig, u, n, -0.05, 0.05, -0.05, 0.05, mz, mz + 2.45, uv_tile_m=1.0)
        cb.add_wall_box("MarketUmbrella", u_orig, u, n, -1.55, 1.55, -1.55, 1.55, mz + 2.42, mz + 2.66, uv_tile_m=2.0)
        cb.add_wall_box("WarmGlow", u_orig, u, n, -0.14, 0.14, -0.14, 0.14, mz + 2.26, mz + 2.42, uv_tile_m=0.5)
        # Waterfront boardwalk bollard lamps along edge
        by = my + 16.0
        b_orig = np.array([ux, by])
        cb.add_wall_box("MarketTimber", b_orig, u, n, -0.18, 0.18, -0.18, 0.18, mz, mz + 1.05, uv_tile_m=1.0)
        cb.add_wall_box("WarmGlow", b_orig, u, n, -0.12, 0.12, -0.12, 0.12, mz + 1.05, mz + 1.24, uv_tile_m=0.5)

    for lx in (-962.0, -942.0, -922.0):
        lights.append([round(lx * 100.0, 1), round((my + 6.0) * 100.0, 1), round((mz + 3.2) * 100.0, 1), 1.0, 0.78, 0.36, 18500.0, 1400.0])
    return 8


def _add_coal_harbour_plaza(cb: ck.CorridorChunkBuilder, height_kd: cKDTree, road_v: np.ndarray, lights: list) -> int:
    """Add illuminated glass promenade shelters & warm waterfront bollards along Canada Place plaza."""
    # Canada Place roadway runs X=[310..620], Y=[-1560..-1460]; place 6 architectural glass shelters along north waterfront sidewalk!
    u = np.array([0.85, -0.52], dtype=np.float64)
    u /= np.linalg.norm(u)
    n = np.array([u[1], -u[0]], dtype=np.float64)
    placed = 0
    for ix in range(6):
        px = 340.0 + ix * 48.0
        py = -1475.0 - ix * 16.0
        d, j = height_kd.query([px, py], k=5)
        gz = float(np.average(road_v[j, 2], weights=1.0 / (0.2 + d * d)))
        orig = np.array([px, py], dtype=np.float64)
        # Sleek brushed-steel & glass waterfront shelter pavilion
        cb.add_wall_box("BrushedSteel", orig, u, n, -2.4, -2.2, 0.0, 0.2, gz, gz + 3.1, uv_tile_m=1.5)
        cb.add_wall_box("BrushedSteel", orig, u, n,  2.2,  2.4, 0.0, 0.2, gz, gz + 3.1, uv_tile_m=1.5)
        cb.add_wall_box("CanopyGlass", orig, u, n, -2.8, 2.8, -0.6, 1.8, gz + 3.05, gz + 3.22, uv_tile_m=2.0)
        cb.add_wall_box("RetailWhite", orig, u, n, -2.2, 2.2, 0.4, 0.8, gz + 2.94, gz + 3.04, uv_tile_m=1.0)
        cb.add_wall_box("Limestone", orig, u, n, -1.8, 1.8, 0.1, 0.75, gz, gz + 0.52, uv_tile_m=1.5)
        lights.append([round(px * 100.0, 1), round(py * 100.0, 1), round((gz + 2.8) * 100.0, 1), 0.86, 0.94, 1.0, 15000.0, 1200.0])
        placed += 1
    return placed


def main() -> None:
    out_json = HERE / "corridors35.json"
    res = ck.generate_corridors(
        archetype_keys=["robson", "davie_denman", "chinatown"],
        out_json=out_json,
        interior_atlas_png=None,  # Already built in Drive34 (T_CorridorInterior.png covers all 16 themes!)
        sign_atlas_png=None,      # Already built in Drive34 (T_CorridorSigns.png covers all 32 signs!)
        seed=3501,
    )

    # Append pocket destination hubs & Davie/Bute Rainbow Crosswalks into corridors35.json
    district = json.loads((HERE / "district.json").read_text(encoding="utf8"))
    road_v = np.asarray(district["meshes"]["Road"]["v"], dtype=np.float64) / 100.0
    height_kd = cKDTree(road_v[:, :2])

    cb_extra = ck.CorridorChunkBuilder(chunk_m=960.0)
    extra_lights: list[list[float]] = []
    n_rain = _add_davie_bute_rainbow_crosswalks(cb_extra, height_kd, road_v)
    n_gi = _add_granville_island_hub(cb_extra, extra_lights)
    n_ch = _add_coal_harbour_plaza(cb_extra, height_kd, road_v, extra_lights)

    # Merge cb_extra chunks into res['meshes']
    meshes = res["meshes"]
    for k, v in cb_extra.meshes.items():
        if not v["t"]:
            continue
        if k not in meshes:
            meshes[k] = v
        else:
            base = len(meshes[k]["v"])
            meshes[k]["v"].extend(v["v"])
            meshes[k]["uv"].extend(v["uv"])
            meshes[k]["t"].extend([[base + a, base + b, base + c] for a, b, c in v["t"]])

    res["lights"].extend(extra_lights)
    res["total_chunks"] = len(meshes)
    res["total_tris"] = sum(len(v["t"]) for v in meshes.values())
    res["pocket_hubs"] = {"rainbow_stripes": n_rain, "granville_island_bays": n_gi, "coal_harbour_shelters": n_ch}
    out_json.write_text(json.dumps(res), encoding="utf8")

    # Also write combined all-corridor lights manifest for Phase 4's C++ Storefront Bounce Pool!
    c34 = json.loads((HERE / "corridors34.json").read_text(encoding="utf8"))
    all_lights = c34.get("lights", []) + res["lights"]
    # Shared file has one writer that always merges every round.
    from corridor_lights import write_corridor_lights
    write_corridor_lights()

    print(
        f"CORRIDORS35_OK walls={res['wall_counts']} chunks={res['total_chunks']} "
        f"tris={res['total_tris']} hubs={res['pocket_hubs']} combined_lights={len(all_lights)}"
    )


if __name__ == "__main__":
    main()
