"""Drive13 Phase 2: Iconic Vancouver District Identity (Granville Neon, Gastown Steam Clock & Brick Road, Robson Retail & Bus Shelters, West End Trees).

Run from project root:
    uv run --no-project --with "shapely>=2.1" --with scipy --with pillow python Tools/Downtown/districts13.py

Outputs:
    Tools/Downtown/districts13.json
    Tools/Downtown/T_District13.png (2048x1024 original procedural neon marquee & transit ad atlas, CAD $0)

All meshes use 960 m super-chunks, NoCollision, cast_shadow=False, cm vertices,
UE 5.9 left-handed outward winding (p2-p0)x(p1-p0), explicit UV0, and 0 road encroachments.
"""

from __future__ import annotations

from collections import Counter, defaultdict
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.spatial import cKDTree
import shapely as sh

import sys
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from street_ground12 import ChunkBuilder, RoadSurface, build_road_kd
import landmarks11 as lm


def _load_font(size: int, bold: bool = True):
    candidates = [
        "C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf",
        "C:/Windows/Fonts/segoeuib.ttf" if bold else "C:/Windows/Fonts/segoeui.ttf",
    ]
    for c in candidates:
        if Path(c).exists():
            try:
                return ImageFont.truetype(c, size)
            except Exception:
                pass
    return ImageFont.load_default()


def build_district_atlas(out_png: Path) -> None:
    """Build original 2048x1024 procedural neon marquee, clock face & transit ad sheet (4x2 tiles)."""
    W, H = 2048, 1024
    img = Image.new("RGB", (W, H), (14, 16, 22))
    draw = ImageDraw.Draw(img)

    # Tile grid: 4 cols x 2 rows (each 512x512)
    # (0,0): VOGUE THEATRE vertical/horizontal crimson-gold marquee
    # (1,0): ORPHEUM classic amber-red marquee
    # (2,0): COMMODORE BALLROOM Art Deco cyan-gold marquee
    # (3,0): GRANVILLE LIVE MUSIC / CINEMA generic neon marquee
    # (0,1): Gastown Steam Clock illuminated cream dial
    # (1,1): TransLink / Robson Arts Transit Shelter Ad #1 (Pacific teal)
    # (2,1): TransLink / Vancouver Symphony Transit Shelter Ad #2 (Warm amber)
    # (3,1): Robson Luxury Retail glowing storefront fascia banner

    def tile_rect(col: int, row: int):
        return (col * 512, row * 512, (col + 1) * 512, (row + 1) * 512)

    def draw_centered(box, text, font, fill, y_off=0):
        x0, y0, x1, y1 = box
        bb = draw.textbbox((0, 0), text, font=font)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        cx = (x0 + x1) * 0.5 - tw * 0.5 - bb[0]
        cy = (y0 + y1) * 0.5 - th * 0.5 - bb[1] + y_off
        draw.text((cx, cy), text, font=font, fill=fill)

    f_big = _load_font(84, True)
    f_med = _load_font(54, True)
    f_sm = _load_font(34, True)
    f_xs = _load_font(26, False)

    # Tile (0,0): VOGUE THEATRE
    b = tile_rect(0, 0)
    draw.rectangle(b, fill=(32, 6, 12))
    draw.rectangle((b[0] + 18, b[1] + 18, b[2] - 18, b[3] - 18), outline=(255, 198, 74), width=10)
    draw.rectangle((b[0] + 34, b[1] + 34, b[2] - 34, b[3] - 34), outline=(255, 58, 72), width=6)
    draw_centered(b, "VOGUE", f_big, (255, 224, 130), -64)
    draw_centered(b, "THEATRE", f_med, (255, 76, 88), 32)
    draw_centered(b, "GRANVILLE STREET", f_xs, (240, 210, 165), 118)
    for k in range(14):
        px = b[0] + 44 + k * 32
        draw.ellipse((px - 5, b[1] + 48, px + 5, b[1] + 58), fill=(255, 232, 150))
        draw.ellipse((px - 5, b[3] - 58, px + 5, b[3] - 48), fill=(255, 232, 150))

    # Tile (1,0): ORPHEUM
    b = tile_rect(1, 0)
    draw.rectangle(b, fill=(38, 14, 6))
    draw.rectangle((b[0] + 18, b[1] + 18, b[2] - 18, b[3] - 18), outline=(255, 178, 56), width=10)
    draw.rectangle((b[0] + 36, b[1] + 36, b[2] - 36, b[3] - 36), outline=(245, 96, 42), width=5)
    draw_centered(b, "ORPHEUM", _load_font(76, True), (255, 236, 162), -50)
    draw_centered(b, "CONCERT HALL", f_sm, (255, 146, 68), 46)
    draw_centered(b, "VANCOUVER SYMPHONY", f_xs, (245, 216, 170), 116)

    # Tile (2,0): COMMODORE BALLROOM
    b = tile_rect(2, 0)
    draw.rectangle(b, fill=(8, 22, 34))
    draw.rectangle((b[0] + 18, b[1] + 18, b[2] - 18, b[3] - 18), outline=(56, 226, 245), width=10)
    draw.rectangle((b[0] + 36, b[1] + 36, b[2] - 36, b[3] - 36), outline=(255, 186, 64), width=5)
    draw_centered(b, "COMMODORE", _load_font(62, True), (110, 244, 255), -56)
    draw_centered(b, "BALLROOM", f_med, (255, 206, 86), 34)
    draw_centered(b, "LIVE MUSIC SINCE 1929", f_xs, (190, 236, 248), 118)

    # Tile (3,0): GRANVILLE NEON STRIP SIGN
    b = tile_rect(3, 0)
    draw.rectangle(b, fill=(24, 8, 34))
    draw.rectangle((b[0] + 18, b[1] + 18, b[2] - 18, b[3] - 18), outline=(255, 68, 178), width=9)
    draw.rectangle((b[0] + 34, b[1] + 34, b[2] - 34, b[3] - 34), outline=(66, 220, 255), width=5)
    draw_centered(b, "GRANVILLE", _load_font(68, True), (255, 118, 206), -58)
    draw_centered(b, "LIVE  •  LOUNGE", f_sm, (108, 238, 255), 32)
    draw_centered(b, "ENTERTAINMENT DISTRICT", f_xs, (246, 214, 238), 114)

    # Tile (0,1): Gastown Steam Clock Antique Ivory Roman-Numeral Dial (toned so Morning sun never blows it out!)
    b = tile_rect(0, 1)
    draw.rectangle(b, fill=(32, 24, 16))
    cx, cy = (b[0] + b[2]) // 2, (b[1] + b[3]) // 2
    draw.ellipse((cx - 224, cy - 224, cx + 224, cy + 224), fill=(116, 86, 36), outline=(62, 44, 18), width=10)
    draw.ellipse((cx - 202, cy - 202, cx + 202, cy + 202), fill=(214, 198, 164), outline=(144, 108, 44), width=12)
    draw.ellipse((cx - 182, cy - 182, cx + 182, cy + 182), outline=(66, 50, 26), width=3)
    draw.ellipse((cx - 128, cy - 128, cx + 128, cy + 128), outline=(92, 72, 38), width=3)
    romans = ["XII", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI"]
    f_rom = _load_font(34, True)
    for m in range(60):
        ang = math.radians(m * 6.0 - 90.0)
        r0 = 168 if m % 5 == 0 else 174
        draw.line((cx + math.cos(ang) * r0, cy + math.sin(ang) * r0, cx + math.cos(ang) * 182, cy + math.sin(ang) * 182), fill=(32, 24, 16), width=5 if m % 5 == 0 else 2)
    for h, txt in enumerate(romans):
        ang = math.radians(h * 30.0 - 90.0)
        rx = cx + math.cos(ang) * 148
        ry = cy + math.sin(ang) * 148
        bb = draw.textbbox((0, 0), txt, font=f_rom)
        draw.text((rx - (bb[2] - bb[0]) * 0.5 - bb[0], ry - (bb[3] - bb[1]) * 0.5 - bb[1]), txt, font=f_rom, fill=(24, 18, 12))
    draw_centered(b, "GASTOWN", _load_font(22, True), (72, 54, 28), -44)
    draw_centered(b, "1977", _load_font(20, True), (72, 54, 28), 54)
    # Ornate spade clock hands set to 10:10
    draw.line((cx, cy, cx - 86, cy - 50), fill=(18, 14, 10), width=14)
    draw.line((cx, cy, cx + 122, cy - 76), fill=(18, 14, 10), width=9)
    draw.ellipse((cx - 16, cy - 16, cx + 16, cy + 16), fill=(138, 102, 38), outline=(28, 20, 12), width=4)

    # Tile (1,1): Transit Shelter Ad #1 (Pacific Coastal Gallery)
    b = tile_rect(1, 1)
    draw.rectangle(b, fill=(14, 48, 66))
    draw.rectangle((b[0] + 24, b[1] + 24, b[2] - 24, b[3] - 24), outline=(120, 224, 232), width=5)
    draw.polygon([(b[0] + 40, b[3] - 60), (b[0] + 190, b[1] + 230), (b[0] + 340, b[3] - 60)], fill=(28, 86, 108))
    draw.polygon([(b[0] + 180, b[3] - 60), (b[0] + 340, b[1] + 190), (b[2] - 40, b[3] - 60)], fill=(42, 118, 136))
    draw_centered(b, "PACIFIC", _load_font(64, True), (234, 248, 252), -110)
    draw_centered(b, "NIGHTS", f_med, (132, 234, 242), -36)
    draw_centered(b, "VANCOUVER ARTS", f_xs, (220, 240, 246), 150)

    # Tile (2,1): Transit Shelter Ad #2 (Coffee & Rain)
    b = tile_rect(2, 1)
    draw.rectangle(b, fill=(48, 28, 18))
    draw.rectangle((b[0] + 24, b[1] + 24, b[2] - 24, b[3] - 24), outline=(245, 192, 112), width=5)
    draw_centered(b, "ROAST", _load_font(74, True), (255, 226, 168), -88)
    draw_centered(b, "ROBSON • GASTOWN", f_xs, (238, 198, 132), 20)
    draw_centered(b, "OPEN LATE", f_sm, (255, 166, 78), 110)

    # Tile (3,1): Robson Luxury Retail Illuminated Fascia
    b = tile_rect(3, 1)
    draw.rectangle(b, fill=(240, 236, 226))
    draw.rectangle((b[0] + 16, b[1] + 16, b[2] - 16, b[3] - 16), outline=(36, 40, 48), width=6)
    draw_centered(b, "ATELIER ROBSON", _load_font(48, True), (24, 28, 36), -40)
    draw_centered(b, "GALLERY  •  DESIGN  •  CAFE", f_xs, (76, 82, 92), 46)

    img.save(out_png)


def tile_uvs(col: int, row: int, pad: float = 0.012) -> list[tuple[float, float]]:
    u0 = (col + pad) / 4.0
    u1 = (col + 1.0 - pad) / 4.0
    v0 = (row + pad) / 2.0
    v1 = (row + 1.0 - pad) / 2.0
    return [(u0, v1), (u1, v1), (u1, v0), (u0, v0)]


def add_textured_quad_panel(
    builder: ChunkBuilder,
    role: str,
    center: tuple[float, float, float],
    width: float,
    height: float,
    facing_nx: float,
    facing_ny: float,
    col: int,
    row: int,
) -> None:
    """Emit an outward-facing vertical textured sign quad with clean left-to-right UE LH tile UVs."""
    hl = math.hypot(facing_nx, facing_ny) or 1.0
    nx, ny = facing_nx / hl, facing_ny / hl
    # In UE East(+X)/South(+Y)/Up(+Z) left-handed coords, viewer looking into (-nx, -ny) has their RIGHT along (ny, -nx)
    tx, ty = ny, -nx
    cx, cy, cz = center
    hw, hh = width * 0.5, height * 0.5
    p0 = (cx - hw * tx, cy - hw * ty, cz - hh)
    p1 = (cx + hw * tx, cy + hw * ty, cz - hh)
    p2 = (cx + hw * tx, cy + hw * ty, cz + hh)
    p3 = (cx - hw * tx, cy - hw * ty, cz + hh)
    builder.add_quad(role, [p0, p1, p2, p3], tile_uvs(col, row), want_normal=(nx, ny, 0.0))


def main() -> None:
    print("Building Phase 2 (Drive13) district atlas & geometry...")
    build_district_atlas(HERE / "T_District13.png")

    district = json.loads((HERE / "district.json").read_text(encoding="utf8"))
    routes = json.loads((HERE / "routes.json").read_text(encoding="utf8"))
    shells = json.loads((HERE / "shells.json").read_text(encoding="utf8"))

    road = RoadSurface(district["meshes"]["Road"])
    road_tree, _ = build_road_kd(routes)
    cs = lm.CoordSystem()

    shell_polys = []
    for s in shells:
        ring = s.get("outline")
        if ring and len(ring) >= 3:
            p = sh.Polygon(ring)
            if p.is_valid and p.area > 10.0:
                shell_polys.append(p)
    shell_tree = sh.STRtree(shell_polys)

    def inside_building(x: float, y: float, pad: float = 0.25) -> bool:
        pt = sh.Point(x, y).buffer(pad)
        for idx in shell_tree.query(pt):
            if shell_polys[idx].intersects(pt):
                return True
        return False

    builder = ChunkBuilder()

    # ------------------------------------------------------------------
    # 1. GRANVILLE ENTERTAINMENT DISTRICT (700–1000 blocks): Hero Neon Marquees & Blade Signs
    # ------------------------------------------------------------------
    # Gather Granville street centerline in entertainment corridor (y in [-960, -320])
    gran_segs = []
    for r in routes:
        if r.get("street") == "Granville St":
            pts = np.asarray(r["pts"], dtype=np.float64)[:, :2] / 100.0
            ym = float(pts[:, 1].mean())
            if -980.0 <= ym <= -280.0:
                gran_segs.append(pts)

    # 1a. Hero Marquees (Vogue, Orpheum, Commodore) snapped cleanly onto Granville curb/facade edge!
    hero_venues = [
        ("Vogue",     49.2800, -123.1221, 0, 0, "NeonRed",  14.5),
        ("Orpheum",   49.2804, -123.1205, 1, 0, "NeonGold", 13.5),
        ("Commodore", 49.2806, -123.1202, 2, 0, "NeonCyan", 12.5),
    ]
    gran_all_pts = np.vstack(gran_segs) if gran_segs else np.zeros((1, 2))
    gran_kd = cKDTree(gran_all_pts)

    hero_placed = 0
    for vname, lat, lon, tcol, trow, neon_role, blade_h in hero_venues:
        vx, vy = cs.latlon_to_xy(lat, lon)
        # Find nearest point on Granville St and direction along street
        _, idx = gran_kd.query([vx, vy], k=1)
        gp = gran_all_pts[idx]
        # Street tangent along Granville (runs NE->SW, roughly (0.71, -0.71))
        tx, ty = 0.7071, -0.7071
        nx, ny = -ty, tx  # Right normal (SE side = +1, NW side = -1)
        side = 1.0 if ((vx - gp[0]) * nx + (vy - gp[1]) * ny) >= 0.0 else -1.0
        # Place marquee canopy & vertical blade at facade/curb line (7.2 m from centerline, >= 5.5 m clear)
        mx = gp[0] + side * 7.2 * nx
        my = gp[1] + side * 7.2 * ny
        # Keep strictly clear of drivable lane
        rd, _ = road_tree.query([mx, my], k=1)
        if rd < 5.5:
            mx = gp[0] + side * 8.4 * nx
            my = gp[1] + side * 8.4 * ny
        gz = float(road.z_at(np.array([mx, my])))
        in_x, in_y = -side * nx, -side * ny  # Facing into Granville St!
        yaw = math.atan2(ty, tx)

        # Glowing marquee canopy extending out over sidewalk (z = 4.1..5.3 m — strictly above car/bus clearance!)
        can_x = mx + in_x * 1.45
        can_y = my + in_y * 1.45
        builder.add_box("MarqueeFrame", (can_x, can_y, gz + 4.55), (12.5, 2.8, 1.05), yaw_rad=yaw)
        # Front illuminated marquee fascia panel facing the street
        add_textured_quad_panel(builder, "MarqueeSign", (can_x + in_x * 1.45, can_y + in_y * 1.45, gz + 4.55), 11.4, 1.0, in_x, in_y, tcol, trow)
        # Left & right end marquee panels (visible driving down Granville!)
        add_textured_quad_panel(builder, "MarqueeSign", (can_x + tx * 6.30, can_y + ty * 6.30, gz + 4.55), 2.7, 1.0, tx, ty, tcol, trow)
        add_textured_quad_panel(builder, "MarqueeSign", (can_x - tx * 6.30, can_y - ty * 6.30, gz + 4.55), 2.7, 1.0, -tx, -ty, tcol, trow)
        # Warm under-canopy ceiling glow strip
        builder.add_quad(
            "NeonGold",
            [
                (can_x - 5.8 * tx - 1.1 * in_x, can_y - 5.8 * ty - 1.1 * in_y, gz + 4.00),
                (can_x + 5.8 * tx - 1.1 * in_x, can_y + 5.8 * ty - 1.1 * in_y, gz + 4.00),
                (can_x + 5.8 * tx + 1.1 * in_x, can_y + 5.8 * ty + 1.1 * in_y, gz + 4.00),
                (can_x - 5.8 * tx + 1.1 * in_x, can_y - 5.8 * ty + 1.1 * in_y, gz + 4.00),
            ],
            want_normal=(0.0, 0.0, -1.0),
        )
        # Iconic Art Deco vertical neon blade tower rising above marquee (z = 5.2 .. 5.2 + blade_h)
        bx = mx + in_x * 1.35
        by = my + in_y * 1.35
        bz0 = gz + 5.2
        bz1 = bz0 + blade_h
        builder.add_box("MarqueeFrame", (bx, by, 0.5 * (bz0 + bz1)), (0.55, 2.2, blade_h), yaw_rad=yaw)
        # Bright neon side border rails on the vertical blade (visible down the entire street!)
        builder.add_box(neon_role, (bx + in_x * 1.15, by + in_y * 1.15, 0.5 * (bz0 + bz1)), (0.28, 0.24, blade_h + 0.3), yaw_rad=yaw)
        builder.add_box(neon_role, (bx, by, bz1 + 0.35), (0.65, 2.5, 0.45), yaw_rad=yaw)
        # Textured vertical blade faces facing both NE & SW along Granville St!
        add_textured_quad_panel(builder, "MarqueeSign", (bx + tx * 0.32, by + ty * 0.32, 0.5 * (bz0 + bz1)), 2.0, min(blade_h - 0.6, 8.0), tx, ty, tcol, trow)
        add_textured_quad_panel(builder, "MarqueeSign", (bx - tx * 0.32, by - ty * 0.32, 0.5 * (bz0 + bz1)), 2.0, min(blade_h - 0.6, 8.0), -tx, -ty, tcol, trow)
        hero_placed += 1

    # 1b. Entertainment District Vertical Neon Blades along Granville 700-1000 blocks
    neon_palette = ("NeonRed", "NeonCyan", "NeonMagenta", "NeonGold")
    gran_blades = 0
    placed_blades: list[tuple[float, float]] = []
    for seg in gran_segs:
        ls = sh.LineString(seg)
        if ls.length < 24.0:
            continue
        d = 14.0
        while d < ls.length - 14.0:
            pt = ls.interpolate(d)
            p0 = ls.interpolate(max(0.0, d - 1.0))
            p1 = ls.interpolate(min(ls.length, d + 1.0))
            tx, ty = p1.x - p0.x, p1.y - p0.y
            tl = math.hypot(tx, ty) or 1.0
            tx, ty = tx / tl, ty / tl
            nx, ny = -ty, tx
            yaw = math.atan2(ty, tx)
            d += 28.0
            for side in (-1.0, 1.0):
                bx = pt.x + side * 7.6 * nx
                by = pt.y + side * 7.6 * ny
                if any((bx - px) ** 2 + (by - py) ** 2 < 18.0 * 18.0 for px, py in placed_blades):
                    continue
                rd, _ = road_tree.query([bx, by], k=1)
                if rd < 5.5:
                    continue
                gz = float(road.z_at(np.array([bx, by])))
                in_x, in_y = -side * nx, -side * ny
                role = neon_palette[gran_blades % len(neon_palette)]
                h_blade = 5.2 + (gran_blades % 3) * 1.4
                zc = gz + 5.0 + h_blade * 0.5
                builder.add_box("MarqueeFrame", (bx, by, zc), (0.34, 1.45, h_blade), yaw_rad=yaw)
                builder.add_box(role, (bx + in_x * 0.78, by + in_y * 0.78, zc), (0.18, 0.18, h_blade + 0.15), yaw_rad=yaw)
                add_textured_quad_panel(builder, "MarqueeSign", (bx + tx * 0.21, by + ty * 0.21, zc), 1.32, h_blade - 0.5, tx, ty, 3, 0)
                add_textured_quad_panel(builder, "MarqueeSign", (bx - tx * 0.21, by - ty * 0.21, zc), 1.32, h_blade - 0.5, -tx, -ty, 3, 0)
                placed_blades.append((bx, by))
                gran_blades += 1

    builder.counts["granville_hero_marquees"] = hero_placed
    builder.counts["granville_neon_blades"] = gran_blades

    # ------------------------------------------------------------------
    # 2. GASTOWN / WATER STREET: Red-Brick Roadway, Cast-Iron Globe Lamps & Steam Clock
    # ------------------------------------------------------------------
    gastown_brick_quads = 0
    gastown_lamps = 0
    placed_gt_lamps: list[tuple[float, float]] = []

    for r in routes:
        if r.get("street") != "Water St":
            continue
        pts_xy = np.asarray(r["pts"], dtype=np.float64)[:, :2] / 100.0
        ls = sh.LineString(pts_xy)
        if ls.length < 8.0:
            continue
        # 2a. Red-brick cobblestone street overlay hugging RoadSurface cleanly (+0.032 m, 0 Z-fighting!)
        seg_pts = np.asarray(ls.segmentize(4.0).coords, dtype=np.float64)
        half_w = 4.65
        for i in range(len(seg_pts) - 1):
            p0, p1 = seg_pts[i], seg_pts[i + 1]
            dv = p1 - p0
            L = float(np.linalg.norm(dv))
            if L < 0.5:
                continue
            tx, ty = dv[0] / L, dv[1] / L
            nx, ny = -ty, tx
            c0 = p0 - np.array([half_w * nx, half_w * ny])
            c1 = p1 - np.array([half_w * nx, half_w * ny])
            c2 = p1 + np.array([half_w * nx, half_w * ny])
            c3 = p0 + np.array([half_w * nx, half_w * ny])
            mid = 0.25 * (c0 + c1 + c2 + c3)
            zs = road.z_at(np.vstack([c0, c1, c2, c3, mid]))
            crest = max(0.0, float(zs[4] - zs[:4].mean()))
            zf = zs[:4] + 0.032 + crest
            builder.add_quad(
                "GastownBrickRoad",
                [(c0[0], c0[1], zf[0]), (c1[0], c1[1], zf[1]), (c2[0], c2[1], zf[2]), (c3[0], c3[1], zf[3])],
                [(c0[0] / 2.2, c0[1] / 2.2), (c1[0] / 2.2, c1[1] / 2.2), (c2[0] / 2.2, c2[1] / 2.2), (c3[0] / 2.2, c3[1] / 2.2)],
                want_normal=(0.0, 0.0, 1.0),
            )
            gastown_brick_quads += 1

        # 2b. Cast-iron Gastown heritage globe lampposts along both sides of Water St (every 20 m)
        d = 10.0
        while d < ls.length - 8.0:
            pt = ls.interpolate(d)
            p0 = ls.interpolate(max(0.0, d - 1.0))
            p1 = ls.interpolate(min(ls.length, d + 1.0))
            tx, ty = p1.x - p0.x, p1.y - p0.y
            tl = math.hypot(tx, ty) or 1.0
            nx, ny = -ty / tl, tx / tl
            d += 20.0
            for side in (-1.0, 1.0):
                lx = pt.x + side * 5.75 * nx
                ly = pt.y + side * 5.75 * ny
                rd, _ = road_tree.query([lx, ly], k=1)
                if rd < 5.05 or inside_building(lx, ly, 0.3):
                    continue
                if any((lx - px) ** 2 + (ly - py) ** 2 < 14.0 * 14.0 for px, py in placed_gt_lamps):
                    continue
                gz = float(road.z_at(np.array([lx, ly])))
                # Fluted heritage cast-iron pedestal + post + Victorian lantern cage + warm glowing globe
                builder.add_tapered_prism("GastownIron", (lx, ly, gz - 0.08), (lx, ly, gz + 0.85), 0.18, 0.10, sides=6)
                builder.add_tapered_prism("GastownIron", (lx, ly, gz + 0.85), (lx, ly, gz + 3.88), 0.08, 0.055, sides=6)
                builder.add_tapered_prism("GastownIron", (lx, ly, gz + 3.88), (lx, ly, gz + 4.04), 0.17, 0.11, sides=6)
                builder.add_tapered_prism("GastownGlobe", (lx, ly, gz + 4.04), (lx, ly, gz + 4.36), 0.11, 0.15, sides=6, cap_top=True)
                builder.add_tapered_prism("GastownIron", (lx, ly, gz + 4.36), (lx, ly, gz + 4.62), 0.18, 0.025, sides=6, cap_top=True)
                placed_gt_lamps.append((lx, ly))
                gastown_lamps += 1

    # 2c. Gastown Steam Clock at Cambie & Water (49.2844 N, -123.1089 W), shifted safely onto sidewalk corner!
    sc_x, sc_y = cs.latlon_to_xy(49.2844, -123.1089)
    # Check distance from nearest road centerline; push onto SE sidewalk corner if too close to lane
    best_sc = (sc_x, sc_y)
    rd, _ = road_tree.query([sc_x, sc_y], k=1)
    if rd < 5.4 or inside_building(sc_x, sc_y, 0.8):
        for r_try in (2.0, 4.0, 6.0, 8.0, 10.0):
            found = False
            for ang_deg in range(0, 360, 20):
                tx_c = sc_x + math.cos(math.radians(ang_deg)) * r_try
                ty_c = sc_y + math.sin(math.radians(ang_deg)) * r_try
                d_r, _ = road_tree.query([tx_c, ty_c], k=1)
                if 5.45 <= d_r <= 11.0 and not inside_building(tx_c, ty_c, 0.7):
                    best_sc = (tx_c, ty_c)
                    found = True
                    break
            if found:
                break
    sc_x, sc_y = best_sc
    sc_z = float(road.z_at(np.array([sc_x, sc_y]))) + 0.12
    # High-Craft Victorian Gastown Steam Clock (stepped granite/iron base, 4 corner pilasters framing brass pendulum vitrine,
    # ornate brass mouldings, 4 Roman-numeral clock faces, sculpted cupola & 5 cylindrical brass steam whistles!)
    # Stepped octagonal/square cast-iron & brass base plinth (z = 0..0.95 m)
    builder.add_tapered_prism("GastownIron", (sc_x, sc_y, sc_z - 0.05), (sc_x, sc_y, sc_z + 0.30), 0.92, 0.86, sides=8, cap_top=True)
    builder.add_tapered_prism("SteamClockBrass", (sc_x, sc_y, sc_z + 0.30), (sc_x, sc_y, sc_z + 0.42), 0.84, 0.76, sides=8, cap_top=True)
    builder.add_box("GastownIron", (sc_x, sc_y, sc_z + 0.68), (1.10, 1.10, 0.54))
    builder.add_box("SteamClockBrass", (sc_x, sc_y, sc_z + 0.98), (1.18, 1.18, 0.10))
    # Middle vitrine shaft (z = 1.03..2.52 m): 4 corner fluted cast-iron pilasters + visible internal brass pendulum & weights!
    for sx_c in (-0.42, 0.42):
        for sy_c in (-0.42, 0.42):
            builder.add_tapered_prism("GastownIron", (sc_x + sx_c, sc_y + sy_c, sc_z + 1.00), (sc_x + sx_c, sc_y + sy_c, sc_z + 2.54), 0.085, 0.075, sides=6)
    builder.add_box("GastownIron", (sc_x, sc_y, sc_z + 1.78), (0.68, 0.68, 1.48))  # Dark recessed glass backing
    # Gleaming brass pendulum rod, bob & dual drive-weight cylinders visible on all 4 sides of the vitrine!
    for fnx, fny in ((1.0, 0.0), (-1.0, 0.0), (0.0, 1.0), (0.0, -1.0)):
        builder.add_tapered_prism("SteamClockBrass", (sc_x + fnx * 0.36, sc_y + fny * 0.36, sc_z + 1.25), (sc_x + fnx * 0.36, sc_y + fny * 0.36, sc_z + 2.40), 0.035, 0.035, sides=6)
        builder.add_tapered_prism("SteamClockBrass", (sc_x + fnx * 0.37, sc_y + fny * 0.37, sc_z + 1.20), (sc_x + fnx * 0.37, sc_y + fny * 0.37, sc_z + 1.48), 0.11, 0.11, sides=8, cap_top=True)
    # Ornate mid-cornice + Upper clock housing (z = 2.52..3.88 m) with 4 corner brass columns & projecting bevels
    builder.add_box("SteamClockBrass", (sc_x, sc_y, sc_z + 2.58), (1.16, 1.16, 0.14))
    builder.add_box("GastownIron", (sc_x, sc_y, sc_z + 3.18), (0.94, 0.94, 1.08))
    for sx_c in (-0.45, 0.45):
        for sy_c in (-0.45, 0.45):
            builder.add_tapered_prism("SteamClockBrass", (sc_x + sx_c, sc_y + sy_c, sc_z + 2.64), (sc_x + sx_c, sc_y + sy_c, sc_z + 3.74), 0.065, 0.065, sides=6)
    builder.add_box("SteamClockBrass", (sc_x, sc_y, sc_z + 3.78), (1.20, 1.20, 0.14))
    builder.add_tapered_prism("GastownIron", (sc_x, sc_y, sc_z + 3.85), (sc_x, sc_y, sc_z + 4.02), 0.80, 0.68, sides=8, cap_top=True)
    # Sculpted Victorian brass cupola roof (8-sided flared bell dome)
    builder.add_tapered_prism("SteamClockBrass", (sc_x, sc_y, sc_z + 4.02), (sc_x, sc_y, sc_z + 4.38), 0.66, 0.38, sides=8, cap_top=True)
    builder.add_tapered_prism("SteamClockBrass", (sc_x, sc_y, sc_z + 4.38), (sc_x, sc_y, sc_z + 4.62), 0.36, 0.12, sides=8, cap_top=True)
    # 5 iconic cylindrical brass steam whistle pipes (tall central whistle + 4 pitched Westminster-chime whistles!)
    for px_o, py_o, ph, pr in (
        (0.0, 0.0, 0.96, 0.062),
        (0.24, 0.0, 0.72, 0.048),
        (-0.24, 0.0, 0.66, 0.046),
        (0.0, 0.24, 0.60, 0.044),
        (0.0, -0.24, 0.54, 0.042),
    ):
        builder.add_tapered_prism("SteamClockBrass", (sc_x + px_o, sc_y + py_o, sc_z + 4.32), (sc_x + px_o, sc_y + py_o, sc_z + 4.32 + ph), pr, pr * 0.94, sides=8, cap_top=True)
        builder.add_tapered_prism("GastownIron", (sc_x + px_o, sc_y + py_o, sc_z + 4.32 + ph - 0.12), (sc_x + px_o, sc_y + py_o, sc_z + 4.32 + ph - 0.05), pr * 1.15, pr * 1.15, sides=8)
    # 4 crisp antique ivory Roman-numeral clock faces (tile (0,1) of T_District13.png)
    for fnx, fny in ((1.0, 0.0), (-1.0, 0.0), (0.0, 1.0), (0.0, -1.0)):
        add_textured_quad_panel(builder, "MarqueeSign", (sc_x + fnx * 0.49, sc_y + fny * 0.49, sc_z + 3.18), 0.84, 0.84, fnx, fny, 0, 1)
    # Billowing soft white steam plume crossed cards rising above whistle pipes (z = 4.9..8.1 m)
    uv_full = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
    for ang_deg in (30.0, 90.0, 150.0):
        rad = math.radians(ang_deg)
        ux, uy = math.cos(rad) * 1.35, math.sin(rad) * 1.35
        nx_p, ny_p = -math.sin(rad), math.cos(rad)
        builder.add_quad(
            "SteamPlume",
            [
                (sc_x - ux, sc_y - uy, sc_z + 4.75),
                (sc_x + ux, sc_y + uy, sc_z + 4.75),
                (sc_x + ux * 1.45, sc_y + uy * 1.45, sc_z + 8.15),
                (sc_x - ux * 1.45, sc_y - uy * 1.45, sc_z + 8.15),
            ],
            uv_full,
            want_normal=(nx_p, ny_p, 0.0),
        )

    builder.counts["gastown_brick_quads"] = gastown_brick_quads
    builder.counts["gastown_globe_lamps"] = gastown_lamps
    builder.counts["steam_clock_xy"] = [round(sc_x, 1), round(sc_y, 1)]

    # ------------------------------------------------------------------
    # 3. ROBSON STREET & WEST END: Luxury Retail Canopies, TransLink Glass Bus Shelters & Boulevard Trees
    # ------------------------------------------------------------------
    bus_shelters = 0
    robson_canopies = 0
    westend_trees = 0
    placed_shelters: list[tuple[float, float]] = []
    placed_we_trees: list[tuple[float, float]] = []

    shelter_corridors = ("Robson St", "Granville St", "Davie St", "Denman St", "W Georgia St", "Burrard St")
    for r in routes:
        st = r.get("street", "")
        pts_xy = np.asarray(r["pts"], dtype=np.float64)[:, :2] / 100.0
        ls = sh.LineString(pts_xy)
        if ls.length < 24.0:
            continue

        # 3a. TransLink Modern Glass Bus Shelters with Backlit Ad Boxes
        if st in shelter_corridors:
            d = 22.0
            while d < ls.length - 18.0:
                pt = ls.interpolate(d)
                p0 = ls.interpolate(max(0.0, d - 1.0))
                p1 = ls.interpolate(min(ls.length, d + 1.0))
                tx, ty = p1.x - p0.x, p1.y - p0.y
                tl = math.hypot(tx, ty) or 1.0
                tx, ty = tx / tl, ty / tl
                nx, ny = -ty, tx
                yaw = math.atan2(ty, tx)
                d += 95.0
                side = 1.0 if (bus_shelters % 2 == 0) else -1.0
                sx = pt.x + side * 6.35 * nx
                sy = pt.y + side * 6.35 * ny
                rd, _ = road_tree.query([sx, sy], k=1)
                if rd < 5.35 or inside_building(sx, sy, 1.1):
                    continue
                if any((sx - px) ** 2 + (sy - py) ** 2 < 75.0 * 75.0 for px, py in placed_shelters):
                    continue
                gz = float(road.z_at(np.array([sx, sy]))) + 0.16
                in_x, in_y = -side * nx, -side * ny
                # Dark aluminum roof canopy + 3 slender rear posts + rear glass screen + illuminated backlit ad lightbox!
                builder.add_box("MarqueeFrame", (sx, sy, gz + 2.55), (3.8, 1.55, 0.12), yaw_rad=yaw)
                for off_l in (-1.75, 0.0, 1.75):
                    px_p = sx + off_l * tx - 0.65 * in_x
                    py_p = sy + off_l * ty - 0.65 * in_y
                    builder.add_tapered_prism("MarqueeFrame", (px_p, py_p, gz), (px_p, py_p, gz + 2.52), 0.045, 0.045, sides=4)
                # Bench seat
                builder.add_box("MarqueeFrame", (sx - 0.35 * in_x, sy - 0.35 * in_y, gz + 0.48), (2.4, 0.45, 0.08), yaw_rad=yaw)
                # Backlit ad lightbox on the upstream side (visible to oncoming drivers!)
                ad_x = sx - 1.75 * tx
                ad_y = sy - 1.75 * ty
                builder.add_box("MarqueeFrame", (ad_x, ad_y, gz + 1.32), (0.20, 1.35, 1.95), yaw_rad=yaw)
                ad_col = 1 if (bus_shelters % 2 == 0) else 2
                add_textured_quad_panel(builder, "MarqueeSign", (ad_x - tx * 0.12, ad_y - ty * 0.12, gz + 1.32), 1.18, 1.78, -tx, -ty, ad_col, 1)
                add_textured_quad_panel(builder, "MarqueeSign", (ad_x + tx * 0.12, ad_y + ty * 0.12, gz + 1.32), 1.18, 1.78, tx, ty, ad_col, 1)
                # Subtle warm shelter ceiling glow strip
                builder.add_box("RobsonGlow", (sx, sy, gz + 2.46), (3.2, 0.38, 0.05), yaw_rad=yaw)
                placed_shelters.append((sx, sy))
                bus_shelters += 1

        # 3b. Robson Street Bright Luxury-Retail Glass Canopies & Illuminated Fascias
        if st == "Robson St" and -880.0 <= float(pts_xy[:, 0].mean()) <= 420.0:
            d = 16.0
            while d < ls.length - 16.0:
                pt = ls.interpolate(d)
                p0 = ls.interpolate(max(0.0, d - 1.0))
                p1 = ls.interpolate(min(ls.length, d + 1.0))
                tx, ty = p1.x - p0.x, p1.y - p0.y
                tl = math.hypot(tx, ty) or 1.0
                tx, ty = tx / tl, ty / tl
                nx, ny = -ty, tx
                yaw = math.atan2(ty, tx)
                d += 32.0
                for side in (-1.0, 1.0):
                    cx = pt.x + side * 7.6 * nx
                    cy = pt.y + side * 7.6 * ny
                    rd, _ = road_tree.query([cx, cy], k=1)
                    if rd < 5.5:
                        continue
                    gz = float(road.z_at(np.array([cx, cy])))
                    in_x, in_y = -side * nx, -side * ny
                    # Sleek architectural glass canopy + bright white-cream luxury fascia sign + under-canopy warm glow
                    builder.add_box("MarqueeFrame", (cx, cy, gz + 4.05), (11.0, 2.2, 0.18), yaw_rad=yaw)
                    add_textured_quad_panel(builder, "MarqueeSign", (cx + in_x * 1.12, cy + in_y * 1.12, gz + 4.38), 7.6, 0.72, in_x, in_y, 3, 1)
                    builder.add_box("RobsonGlow", (cx, cy, gz + 3.92), (9.8, 0.45, 0.06), yaw_rad=yaw)
                    robson_canopies += 1

        # 3c. West End Mature Boulevard Trees (Denman, West End Davie, Beach Ave)
        is_west_end = (st == "Denman St") or (st in ("Davie St", "Beach Ave") and float(pts_xy[:, 0].mean()) < -520.0)
        if is_west_end:
            d = 14.0
            while d < ls.length - 12.0:
                pt = ls.interpolate(d)
                p0 = ls.interpolate(max(0.0, d - 1.0))
                p1 = ls.interpolate(min(ls.length, d + 1.0))
                tx, ty = p1.x - p0.x, p1.y - p0.y
                tl = math.hypot(tx, ty) or 1.0
                nx, ny = -ty / tl, tx / tl
                d += 24.0
                for side in (-1.0, 1.0):
                    tx_p = pt.x + side * 6.45 * nx
                    ty_p = pt.y + side * 6.45 * ny
                    rd, _ = road_tree.query([tx_p, ty_p], k=1)
                    if rd < 5.65 or inside_building(tx_p, ty_p, 1.8):
                        continue
                    if any((tx_p - px) ** 2 + (ty_p - py) ** 2 < 16.0 * 16.0 for px, py in placed_we_trees):
                        continue
                    gz = float(road.z_at(np.array([tx_p, ty_p]))) + 0.14
                    builder.add_tapered_prism("WestEndTrunk", (tx_p, ty_p, gz - 0.1), (tx_p, ty_p, gz + 3.7), 0.25, 0.14, sides=4)
                    builder.add_octa_cluster("WestEndFoliage", (tx_p, ty_p, gz + 5.4), 2.55, 2.55, 2.05)
                    builder.add_octa_cluster("WestEndFoliage", (tx_p + 1.2, ty_p - 0.8, gz + 4.7), 1.70, 1.70, 1.40)
                    builder.add_octa_cluster("WestEndFoliage", (tx_p - 1.0, ty_p + 0.9, gz + 4.8), 1.65, 1.65, 1.35)
                    placed_we_trees.append((tx_p, ty_p))
                    westend_trees += 1

    builder.counts["bus_shelters"] = bus_shelters
    builder.counts["robson_canopies"] = robson_canopies
    builder.counts["westend_trees"] = westend_trees

    # ------------------------------------------------------------------
    # Audit & Export
    # ------------------------------------------------------------------
    total_verts = sum(len(m["v"]) for m in builder.meshes.values())
    total_tris = sum(len(m["t"]) for m in builder.meshes.values())

    # Strict car-height road encroachment audit (z in ground+0.08..2.50 m, skip GastownBrickRoad flat road surface)
    encroachments = 0
    min_clear = {}
    for k, m in builder.meshes.items():
        role = k.split("_")[0]
        if role == "GastownBrickRoad" or not m["v"]:
            continue
        vs = np.asarray(m["v"], dtype=np.float64) / 100.0
        gz = road.z_at(vs[:, :2])
        car_mask = (vs[:, 2] >= gz + 0.08) & (vs[:, 2] <= gz + 2.50)
        if not car_mask.any():
            continue
        d_road, _ = road_tree.query(vs[car_mask, :2], k=1)
        min_clear[role] = min(min_clear.get(role, 999.0), round(float(d_road.min()), 2))
        encroachments += int((d_road < 4.50).sum())

    out_path = HERE / "districts13.json"
    payload = {
        "meshes": dict(builder.meshes),
        "counts": dict(builder.counts),
        "stats": {
            "chunks": len(builder.meshes),
            "verts": total_verts,
            "tris": total_tris,
            "car_height_encroachments": encroachments,
            "min_road_clearance_m": min_clear,
        },
    }
    out_path.write_text(json.dumps(payload), encoding="utf8")
    print(f"Wrote {out_path} ({out_path.stat().st_size / 1e6:.2f} MB)")
    print(f"Stats: {payload['stats']}")
    print(f"Counts: {payload['counts']}")
    assert encroachments == 0, f"Found {encroachments} car-height encroachments!"


if __name__ == "__main__":
    main()
