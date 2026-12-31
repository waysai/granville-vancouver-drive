"""Reusable Parametric Hero Corridor Kit Engine (Drive34+ — Round 1 & Future Rounds).

Transforms flat Downtown building walls along selected streets into Yaletown-grade 3D
architectural storefronts with:
  - 3D projecting pilasters, plinths, deep window jambs, transom beams & crown cornices
  - Recessed glowing storefront interiors sampling a custom 4096x2048 procedural atlas
  - Hanging 3D pendant lamps, dark steel mullions & upper-floor architectural relief
  - District-styled canopies (heritage iron/canvas, neon cinema marquees, glass retail,
    Chinatown upturned eaves) with glowing under-hems & tension tie-rods
  - Crisp, non-mirrored illuminated fascia plaques & double-sided vertical/hanging blade signs
  - Road-cleared sidewalk micro-props (patio string lights, glowing heaters, planters, rails)
  - Exported `lights` (for player-following Storefront Bounce Pool) and `trim_walls`
    (so old flat `fronts09` Shop/Trim quads never z-fight with Hero Corridor walls).

All geometry uses UE 5.9 left-handed outward winding `(p2 - p0) x (p1 - p0)`, 960 m spatial
super-chunks (`Role_sx_sy`), cm vertices, NoCollision, cast_shadow=False, and strict
road-clearance checks (`>= 3.2 m` from every lane centerline).

Designed for extensibility: adding Round 2+ corridors (Alberni, Coal Harbour, Crosstown,
Burrard, Beach Ave, etc.) only requires adding new entries to `CORRIDOR_ARCHETYPES`.
"""

from __future__ import annotations

from collections import Counter, defaultdict
import json
import math
from pathlib import Path
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.spatial import cKDTree

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


# ---------------------------------------------------------------------------
# Font & Atlas Helpers (100% original procedural Pillow artwork, CAD $0)
# ---------------------------------------------------------------------------

def _load_font(size: int, bold: bool = True):
    candidates = [
        "C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf",
        "C:/Windows/Fonts/segoeuib.ttf" if bold else "C:/Windows/Fonts/segoeui.ttf",
        "C:/Windows/Fonts/georgia.ttf",
    ]
    for c in candidates:
        if Path(c).exists():
            try:
                return ImageFont.truetype(c, size)
            except Exception:
                pass
    return ImageFont.load_default()


def build_corridor_interior_atlas(out_png: Path) -> None:
    """Build 4096x2048 (4x4 grid of 1024x512) rich district storefront interior atlas.

    Row 0 (0..3):   Gastown — warm brick pubs, espresso roasteries, vintage galleries, bistros
    Row 1 (4..7):   Granville — neon music clubs, cinema ticket lobbies, late-night ramen, vinyl bars
    Row 2 (8..11):  Robson — bright luxury flagship boutiques, patisseries, espresso bars, ateliers
    Row 3 (12..15): Davie/Denman/Chinatown — West End bistros, ramen shops, Chinatown bakeries, tea houses
    """
    W, H = 4096, 2048
    cw, ch = 1024, 512
    img = Image.new("RGB", (W, H), (16, 14, 18))
    draw = ImageDraw.Draw(img)
    rng = random.Random(3401)
    f_sign = _load_font(42, True)
    f_sub = _load_font(24, False)

    themes = [
        # Row 0: Gastown (warm brick, amber wood, bottles, framed art, espresso bar)
        ("pub",      (56, 26, 18),  (255, 188, 96),  (160, 82, 34),  "ALE & OYSTER"),
        ("cafe",     (64, 38, 22),  (255, 208, 128), (190, 120, 52), "ESPRESSO ROAST"),
        ("gallery",  (48, 42, 38),  (250, 228, 182), (170, 140, 96), "GALLERY"),
        ("bistro",   (60, 24, 22),  (255, 178, 84),  (180, 68, 44),  "WATER ST BISTRO"),
        # Row 1: Granville (neon magenta/cyan/gold club, cinema lobby, ramen, vinyl)
        ("club",     (34, 14, 48),  (255, 76, 196),  (64, 225, 255), "LIVE MUSIC"),
        ("cinema",   (52, 16, 20),  (255, 212, 86),  (240, 68, 72),  "BOX OFFICE"),
        ("ramen",    (58, 28, 16),  (255, 168, 66),  (235, 78, 46),  "LATE RAMEN"),
        ("lounge",   (20, 28, 48),  (74, 228, 255),  (255, 110, 190),"VINYL LOUNGE"),
        # Row 2: Robson (bright architectural white/cream/gold luxury retail & patisserie)
        ("fashion",  (118, 110, 102),(255, 246, 228),(212, 178, 118),"ATELIER"),
        ("flagship", (96, 104, 116),(244, 248, 255), (175, 198, 222),"FLAGSHIP"),
        ("patisserie",(112, 92, 74),(255, 224, 166), (222, 156, 98), "PATISSERIE"),
        ("roastery", (82, 62, 46),  (255, 216, 142), (186, 126, 68), "COFFEE BAR"),
        # Row 3: Davie / Denman / Chinatown
        ("westbistro",(68, 36, 26), (255, 194, 106), (220, 112, 66), "DAVIE BISTRO"),
        ("gelato",   (76, 56, 74),  (255, 212, 162), (120, 225, 204),"GELATO & CAFE"),
        ("bakery",   (86, 32, 22),  (255, 208, 92),  (232, 66, 48),  "GOLDEN BAKERY"),
        ("teahouse", (62, 26, 20),  (255, 192, 74),  (48, 168, 116), "JADE TEA HOUSE"),
    ]

    for idx, (kind, bg, hi, acc, label) in enumerate(themes):
        col, row = idx % 4, idx // 4
        x0, y0 = col * cw, row * ch
        x1, y1 = x0 + cw, y0 + ch

        # Vertical warm interior gradient (brighter ceiling wash -> cozy mid-wall -> dark floor/counter)
        for dy in range(0, ch, 4):
            t = dy / ch
            mul = 1.25 - 0.55 * t if t < 0.72 else 0.45
            c = tuple(min(255, max(8, int(v * mul))) for v in bg)
            draw.rectangle([x0, y0 + dy, x1, y0 + dy + 4], fill=c)

        # Ceiling warm light trough & 4 hanging pendant globes
        draw.rectangle([x0 + 18, y0 + 12, x1 - 18, y0 + 44], fill=hi)
        for px in (150, 390, 634, 874):
            draw.line([x0 + px, y0 + 14, x0 + px, y0 + 112], fill=(28, 24, 22), width=6)
            # Soft warm halo behind pendant
            for rad, alpha in ((62, 0.25), (36, 0.55), (18, 1.0)):
                hc = tuple(min(255, int(bg[i] * (1 - alpha) + hi[i] * alpha)) for i in range(3))
                draw.ellipse([x0 + px - rad, y0 + 112 - rad // 2, x0 + px + rad, y0 + 112 + rad // 2], fill=hc)

        # Back-wall architectural detail by theme
        if kind in ("pub", "cafe", "bistro", "westbistro", "ramen", "roastery"):
            # Illuminated back-bar shelves with bottles / cups / warm menu board
            for sy in (176, 232, 288):
                draw.rectangle([x0 + 44, y0 + sy, x1 - 44, y0 + sy + 12], fill=(34, 22, 16))
                draw.rectangle([x0 + 48, y0 + sy - 8, x1 - 48, y0 + sy], fill=hi)
                bx = x0 + 62
                while bx < x1 - 74:
                    bw = rng.randint(14, 26)
                    bh = rng.randint(28, 46)
                    bc = acc if rng.random() < 0.45 else hi
                    bc = tuple(max(20, int(v * rng.uniform(0.55, 0.95))) for v in bc)
                    draw.rectangle([bx, y0 + sy - bh, bx + bw, y0 + sy - 2], fill=bc)
                    bx += bw + rng.randint(8, 20)
            # Front bar/cafe counter + stools
            draw.rectangle([x0 + 24, y0 + 356, x1 - 24, y0 + 498], fill=(32, 22, 18))
            draw.rectangle([x0 + 24, y0 + 352, x1 - 24, y0 + 370], fill=tuple(min(255, int(v * 0.85)) for v in hi))
        elif kind in ("club", "cinema", "lounge"):
            # Neon light bars, velvet curtain ribs, glowing back-sign
            for nx in range(x0 + 56, x1 - 40, 88):
                nc = hi if ((nx // 88) % 2 == 0) else acc
                draw.rectangle([nx, y0 + 64, nx + 14, y0 + 360], fill=nc)
            draw.rectangle([x0 + 190, y0 + 148, x1 - 190, y0 + 258], fill=(18, 12, 26), outline=hi, width=6)
            bb = draw.textbbox((0, 0), label, font=f_sign)
            tw, th = bb[2] - bb[0], bb[3] - bb[1]
            draw.text((x0 + (cw - tw) // 2, y0 + 203 - th // 2), label, font=f_sign, fill=hi)
            # Silhouette crowd / lounge booths
            draw.rectangle([x0 + 24, y0 + 370, x1 - 24, y0 + 498], fill=(22, 14, 28))
            draw.rectangle([x0 + 30, y0 + 366, x1 - 30, y0 + 378], fill=acc)
        elif kind in ("fashion", "flagship", "gallery"):
            # Bright architectural display niches, framed art / garment silhouettes, warm pedestals
            for nx in (80, 386, 692):
                draw.rectangle([x0 + nx, y0 + 96, x0 + nx + 252, y0 + 364], fill=hi, outline=acc, width=6)
                # Minimalist framed art or clothing display rail inside niche
                draw.rectangle([x0 + nx + 26, y0 + 126, x0 + nx + 226, y0 + 264], fill=bg)
                draw.rectangle([x0 + nx + 54, y0 + 150, x0 + nx + 198, y0 + 242], fill=acc)
                draw.rectangle([x0 + nx + 42, y0 + 318, x0 + nx + 210, y0 + 360], fill=(42, 38, 36))
            draw.rectangle([x0 + 24, y0 + 392, x1 - 24, y0 + 498], fill=(54, 48, 44))
        else:
            # Patisserie / Gelato / Chinatown Bakery / Tea House — bright glass display case + hanging lanterns
            for lx in (170, 512, 854):
                draw.ellipse([x0 + lx - 44, y0 + 78, x0 + lx + 44, y0 + 158], fill=acc, outline=hi, width=4)
            # Illuminated glass pastry/tea display case
            draw.rectangle([x0 + 48, y0 + 240, x1 - 48, y0 + 446], fill=hi, outline=(52, 34, 24), width=8)
            for sy in (306, 368):
                draw.line([x0 + 54, y0 + sy, x1 - 54, y0 + sy], fill=(56, 38, 28), width=6)
                for px in range(x0 + 82, x1 - 96, 68):
                    draw.ellipse([px, y0 + sy - 26, px + 42, y0 + sy - 4], fill=acc)
            draw.rectangle([x0 + 48, y0 + 412, x1 - 48, y0 + 498], fill=(46, 26, 20))

        # Subtle back interior signage plaque (unless club/cinema already drew big neon)
        if kind not in ("club", "cinema", "lounge"):
            bb = draw.textbbox((0, 0), label, font=f_sub)
            tw, th = bb[2] - bb[0], bb[3] - bb[1]
            px0 = x0 + (cw - tw) // 2 - 20
            py0 = y0 + 56
            draw.rectangle([px0, py0, px0 + tw + 40, py0 + th + 16], fill=(24, 18, 16), outline=hi, width=3)
            draw.text((px0 + 20, py0 + 6), label, font=f_sub, fill=hi)

        # Crisp dark storefront window border frame
        draw.rectangle([x0, y0, x1 - 1, y1 - 1], outline=(18, 16, 18), width=12)

    out_png.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_png, optimize=True)


# 32 crisp district signs (4 cols x 8 rows in 2048x2048 -> 512x256 per sign)
CORRIDOR_SIGNS = [
    # 0..7: Gastown (warm cream/gold on deep espresso/crimson/hunter green)
    ("GASTOWN COFFEE",   (26, 18, 14), (255, 226, 168), (212, 152, 68)),
    ("WATER ST BISTRO",  (44, 16, 16), (255, 232, 186), (222, 166, 82)),
    ("STEAM CLOCK PUB",  (18, 34, 24), (255, 224, 152), (218, 168, 72)),
    ("CORDOVA TAVERN",   (32, 20, 16), (255, 218, 142), (198, 118, 56)),
    ("MAPLE TREE CAFE",  (46, 22, 14), (255, 236, 198), (214, 142, 64)),
    ("HERITAGE GALLERY", (22, 24, 28), (246, 238, 222), (196, 174, 130)),
    ("OLD BRICK OYSTER", (38, 14, 18), (255, 226, 168), (226, 158, 78)),
    ("GASTOWN ROASTERY", (24, 18, 14), (255, 212, 128), (206, 134, 58)),
    # 8..15: Granville Entertainment (vibrant neon magenta/cyan/gold/crimson)
    ("THE ROXY LIVE",    (28, 8, 36),  (255, 92, 214),  (255, 62, 184)),
    ("GRANVILLE CINEMA", (48, 10, 14), (255, 226, 98),  (255, 86, 64)),
    ("NEON MUSIC HALL",  (10, 22, 42), (76, 238, 255),  (255, 84, 196)),
    ("LATE NIGHT RAMEN", (46, 16, 10), (255, 194, 72),  (255, 96, 48)),
    ("ARCADE & BAR",     (24, 10, 44), (92, 246, 222),  (255, 76, 188)),
    ("VINYL & LOUNGE",   (16, 18, 36), (255, 208, 92),  (74, 224, 255)),
    ("GRANVILLE CLUB",   (36, 8, 26),  (255, 112, 226), (255, 214, 88)),
    ("CONCERT STAGE",    (14, 20, 38), (255, 236, 128), (74, 232, 255)),
    # 16..23: Robson Street Flagship Retail (architectural ivory/charcoal/champagne)
    ("ROBSON FLAGSHIP",  (24, 26, 30), (252, 248, 238), (218, 192, 132)),
    ("PACIFIC ATELIER",  (28, 30, 34), (250, 242, 226), (206, 178, 122)),
    ("BLUEBIRD CAFE",    (20, 34, 46), (242, 248, 255), (124, 204, 240)),
    ("NORTH OUTFITTERS", (24, 34, 28), (248, 244, 234), (178, 206, 168)),
    ("ROBSON PATISSERIE",(42, 26, 22), (255, 238, 204), (232, 174, 112)),
    ("WESTCOAST BOOKS",  (22, 28, 38), (252, 244, 222), (214, 176, 102)),
    ("STUDIO GALLERY",   (26, 26, 28), (255, 255, 255), (192, 196, 206)),
    ("ARTISAN ROASTERS", (34, 22, 16), (255, 230, 178), (216, 152, 76)),
    # 24..27: Davie Village & Denman West End
    ("DAVIE BISTRO",     (42, 18, 28), (255, 228, 176), (244, 118, 162)),
    ("WEST END RAMEN",   (46, 20, 14), (255, 218, 118), (238, 108, 62)),
    ("SUNSET GELATO",    (26, 34, 48), (255, 226, 168), (112, 228, 208)),
    ("ENGLISH BAY CAFE", (18, 36, 44), (246, 248, 252), (126, 214, 238)),
    # 28..31: Chinatown Pender St & Granville Island
    ("CHINATOWN BAKERY", (78, 12, 14), (255, 222, 86),  (255, 186, 46)),
    ("JADE APOTHECARY",  (12, 52, 34), (255, 224, 96),  (242, 74, 58)),
    ("DIM SUM HOUSE",    (84, 14, 16), (255, 232, 116), (255, 196, 56)),
    ("PUBLIC MARKET",    (74, 24, 14), (255, 224, 88),  (248, 184, 44)),
]


def build_corridor_sign_atlas(out_png: Path) -> None:
    """Build 2048x2048 (4x8 = 32 tiles, each 512x256) crisp district signage plaque/blade atlas."""
    W, H = 2048, 2048
    cw, ch = 512, 256
    img = Image.new("RGB", (W, H), (16, 16, 20))
    draw = ImageDraw.Draw(img)
    f_big = _load_font(44, True)
    f_med = _load_font(36, True)

    for idx, (text, bg, fg, border) in enumerate(CORRIDOR_SIGNS):
        col, row = idx % 4, idx // 4
        x0, y0 = col * cw, row * ch
        x1, y1 = x0 + cw, y0 + ch
        draw.rectangle([x0, y0, x1 - 1, y1 - 1], fill=bg)
        draw.rectangle([x0 + 12, y0 + 12, x1 - 13, y1 - 13], outline=border, width=6)
        draw.rectangle([x0 + 24, y0 + 24, x1 - 25, y1 - 25], outline=fg, width=2)

        font = f_big if len(text) <= 13 else f_med
        bb = draw.textbbox((0, 0), text, font=font)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        draw.text((x0 + (cw - tw) // 2 - bb[0], y0 + (ch - th) // 2 - bb[1]), text, font=font, fill=fg)

    out_png.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_png, optimize=True)


# ---------------------------------------------------------------------------
# Reusable Geometry Builder (UE 5.9 left-handed outward winding + 960 m chunks)
# ---------------------------------------------------------------------------

class CorridorChunkBuilder:
    """Spatial chunk accumulator with guaranteed UE 5.9 outward face winding."""

    def __init__(self, chunk_m: float = 960.0):
        self.chunk_m = chunk_m
        self.meshes: dict[str, dict] = defaultdict(lambda: {"v": [], "t": [], "uv": []})
        self.stats: Counter = Counter()

    def _chunk_key(self, role: str, x_m: float, y_m: float) -> str:
        gx = math.floor((x_m + 3840.0) / self.chunk_m)
        gy = math.floor((y_m + 3840.0) / self.chunk_m)
        return f"{role}_{gx}_{gy}"

    def add_quad(
        self,
        role: str,
        pts_m: list[tuple[float, float, float]],
        out_normal: tuple[float, float, float],
        uvs: list[tuple[float, float]] | None = None,
    ) -> None:
        """Add a 4-vertex quad with automatic UE 5.9 left-handed outward winding `(p2-p0)x(p1-p0)`."""
        p0, p1, p2, p3 = pts_m
        # Check UE 5.9 left-handed face normal: (p2 - p0) x (p1 - p0)
        ax, ay, az = p2[0] - p0[0], p2[1] - p0[1], p2[2] - p0[2]
        bx, by, bz = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
        nx = ay * bz - az * by
        ny = az * bx - ax * bz
        nz = ax * by - ay * bx
        dot = nx * out_normal[0] + ny * out_normal[1] + nz * out_normal[2]

        cx = (p0[0] + p1[0] + p2[0] + p3[0]) * 0.25
        cy = (p0[1] + p1[1] + p2[1] + p3[1]) * 0.25
        key = self._chunk_key(role, cx, cy)
        m = self.meshes[key]
        base = len(m["v"])

        if uvs is None:
            uvs = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]

        for p, uv in zip(pts_m, uvs):
            m["v"].append([round(p[0] * 100.0, 1), round(p[1] * 100.0, 1), round(p[2] * 100.0, 1)])
            m["uv"].append([round(float(uv[0]), 4), round(float(uv[1]), 4)])

        if dot >= 0.0:
            m["t"].append([base, base + 1, base + 2])
            m["t"].append([base, base + 2, base + 3])
        else:
            m["t"].append([base, base + 2, base + 1])
            m["t"].append([base, base + 3, base + 2])
        self.stats[role] += 2

    def add_wall_box(
        self,
        role: str,
        origin_xy: np.ndarray,
        u: np.ndarray,
        n: np.ndarray,
        s0: float,
        s1: float,
        d0: float,
        d1: float,
        z0: float,
        z1: float,
        uv_tile_m: float = 2.4,
        skip_back: bool = True,
    ) -> None:
        """Add an oriented 3D architectural box in wall-local (s along wall, d outward, z up)."""
        def pt(s: float, d: float, z: float) -> tuple[float, float, float]:
            xy = origin_xy + u * s + n * d
            return (float(xy[0]), float(xy[1]), float(z))

        w = max(0.05, s1 - s0)
        dep = max(0.02, d1 - d0)
        h = max(0.02, z1 - z0)
        ut = w / uv_tile_m
        dt = dep / uv_tile_m
        ht = h / uv_tile_m

        un = (float(u[0]), float(u[1]), 0.0)
        mun = (-float(u[0]), -float(u[1]), 0.0)
        nn = (float(n[0]), float(n[1]), 0.0)
        mnn = (-float(n[0]), -float(n[1]), 0.0)

        # Front (+n)
        self.add_quad(
            role,
            [pt(s0, d1, z0), pt(s1, d1, z0), pt(s1, d1, z1), pt(s0, d1, z1)],
            nn,
            [(0, ht), (ut, ht), (ut, 0), (0, 0)],
        )
        # Left (-u)
        self.add_quad(
            role,
            [pt(s0, d0, z0), pt(s0, d1, z0), pt(s0, d1, z1), pt(s0, d0, z1)],
            mun,
            [(0, ht), (dt, ht), (dt, 0), (0, 0)],
        )
        # Right (+u)
        self.add_quad(
            role,
            [pt(s1, d1, z0), pt(s1, d0, z0), pt(s1, d0, z1), pt(s1, d1, z1)],
            un,
            [(0, ht), (dt, ht), (dt, 0), (0, 0)],
        )
        # Top (+z)
        self.add_quad(
            role,
            [pt(s0, d0, z1), pt(s1, d0, z1), pt(s1, d1, z1), pt(s0, d1, z1)],
            (0.0, 0.0, 1.0),
            [(0, 0), (ut, 0), (ut, dt), (0, dt)],
        )
        # Bottom (-z)
        self.add_quad(
            role,
            [pt(s0, d1, z0), pt(s1, d1, z0), pt(s1, d0, z0), pt(s0, d0, z0)],
            (0.0, 0.0, -1.0),
            [(0, 0), (ut, 0), (ut, dt), (0, dt)],
        )
        if not skip_back:
            self.add_quad(
                role,
                [pt(s1, d0, z0), pt(s0, d0, z0), pt(s0, d0, z1), pt(s1, d0, z1)],
                mnn,
                [(0, ht), (ut, ht), (ut, 0), (0, 0)],
            )

    def add_atlas_panel(
        self,
        role: str,
        origin_xy: np.ndarray,
        u: np.ndarray,
        n: np.ndarray,
        s0: float,
        s1: float,
        d: float,
        z0: float,
        z1: float,
        tile_idx: int,
        cols: int,
        rows: int,
        flip_outward: bool = False,
    ) -> None:
        """Add a crisp non-mirrored atlas-mapped vertical panel facing +n (or -n when flip_outward)."""
        def pt(s: float, z: float) -> tuple[float, float, float]:
            xy = origin_xy + u * s + n * d
            return (float(xy[0]), float(xy[1]), float(z))

        tc, tr = tile_idx % cols, tile_idx // cols
        u0 = (tc + 0.012) / cols
        u1 = (tc + 0.988) / cols
        v0 = (tr + 0.015) / rows
        v1 = (tr + 0.985) / rows

        # In UE left-handed coords (X east, Y south, Z up), when facing a wall looking along -n,
        # moving from left to right along screen corresponds to +u (since n = (u_y, -u_x) => u x n = -Z!).
        # Let's verify: if u = (1, 0) (East), n = (0, -1) (North, outward). Looking South (-n = +Y) at the wall,
        # left on screen is East (+X = +u) and right on screen is West (-X = -u)!
        # Therefore s1 is LEFT on screen (u0) and s0 is RIGHT on screen (u1)!
        if not flip_outward:
            nn = (float(n[0]), float(n[1]), 0.0)
            self.add_quad(
                role,
                [pt(s1, z0), pt(s0, z0), pt(s0, z1), pt(s1, z1)],
                nn,
                [(u0, v1), (u1, v1), (u1, v0), (u0, v0)],
            )
        else:
            nn = (-float(n[0]), -float(n[1]), 0.0)
            self.add_quad(
                role,
                [pt(s0, z0), pt(s1, z0), pt(s1, z1), pt(s0, z1)],
                nn,
                [(u0, v1), (u1, v1), (u1, v0), (u0, v0)],
            )


# ---------------------------------------------------------------------------
# Corridor Archetype Definitions (Extensible for Round 2+!)
# ---------------------------------------------------------------------------

CORRIDOR_ARCHETYPES: dict[str, dict] = {
    "gastown": {
        "label": "Gastown Heritage",
        "streets": {"Water St", "W Cordova St", "Carrall St"},
        "filter_fn": lambda x, y, st: (
            st == "Water St"
            or (st == "W Cordova St" and x >= 630.0)
            or (st == "Carrall St" and y <= -760.0)
        ),
        "bay_pitch_m": 4.4,
        "ground_h_m": 4.15,
        "podium_floors": 2,
        "masonry_role": "Brick4K",
        "accent_role": "Sandstone",
        "metal_role": "CastIron",
        "canopy_role": "CanopyWine",
        "canopy_depth_m": 1.35,
        "canopy_slope_m": 0.34,
        "glow_role": "WarmGlow",
        "interior_tiles": [0, 1, 2, 3],
        "sign_tiles": [0, 1, 2, 3, 4, 5, 6, 7],
        "blade_style": "hanging_iron",
        "string_lights": True,
        "patio_heaters": True,
        "planters": True,
        "neon_trim": False,
        "light_rgb": [1.00, 0.72, 0.36],
        "light_intensity": 16500.0,
    },
    "granville": {
        "label": "Granville Entertainment",
        "streets": {"Granville St"},
        "filter_fn": lambda x, y, st: (-520.0 <= x <= 620.0 and -1180.0 <= y <= -70.0),
        "bay_pitch_m": 4.8,
        "ground_h_m": 4.35,
        "podium_floors": 2,
        "masonry_role": "BridgeConcrete",
        "accent_role": "Limestone",
        "metal_role": "CastIron",
        "canopy_role": "CanopyDarkSteel",
        "canopy_depth_m": 1.65,
        "canopy_slope_m": 0.08,
        "glow_role": "NeonMagenta",
        "alt_glow_role": "NeonCyan",
        "interior_tiles": [4, 5, 6, 7],
        "sign_tiles": [8, 9, 10, 11, 12, 13, 14, 15],
        "blade_style": "vertical_neon",
        "string_lights": False,
        "patio_heaters": False,
        "planters": False,
        "neon_trim": True,
        "light_rgb": [1.00, 0.42, 0.76],
        "alt_light_rgb": [0.38, 0.88, 1.00],
        "light_intensity": 20000.0,
    },
    "robson": {
        "label": "Robson Flagship Retail",
        "streets": {"Robson St"},
        "filter_fn": lambda x, y, st: (-1020.0 <= x <= 480.0),
        "bay_pitch_m": 5.2,
        "ground_h_m": 4.55,
        "podium_floors": 2,
        "masonry_role": "Limestone",
        "accent_role": "BridgeConcrete",
        "metal_role": "BrushedSteel",
        "canopy_role": "CanopyGlass",
        "canopy_depth_m": 1.55,
        "canopy_slope_m": 0.05,
        "glow_role": "RetailWhite",
        "interior_tiles": [8, 9, 10, 11],
        "sign_tiles": [16, 17, 18, 19, 20, 21, 22, 23],
        "blade_style": "modern_blade",
        "string_lights": False,
        "patio_heaters": False,
        "planters": True,
        "neon_trim": False,
        "light_rgb": [1.00, 0.94, 0.86],
        "light_intensity": 17500.0,
    },
    "davie_denman": {
        "label": "Davie Village & Denman West End",
        "streets": {"Davie St", "Denman St"},
        "filter_fn": lambda x, y, st: (st == "Denman St" or x <= -340.0),
        "bay_pitch_m": 4.5,
        "ground_h_m": 3.95,
        "podium_floors": 1,
        "masonry_role": "Brick4K",
        "accent_role": "Limestone",
        "metal_role": "CastIron",
        "canopy_role": "CanopyTeal",
        "canopy_depth_m": 1.35,
        "canopy_slope_m": 0.30,
        "glow_role": "WarmGlow",
        "interior_tiles": [12, 13, 1, 6],
        "sign_tiles": [24, 25, 26, 27],
        "blade_style": "hanging_iron",
        "string_lights": True,
        "patio_heaters": True,
        "planters": True,
        "neon_trim": False,
        "light_rgb": [1.00, 0.78, 0.44],
        "light_intensity": 15500.0,
    },
    "chinatown": {
        "label": "Chinatown Pender Heritage",
        "streets": {"E Pender St", "Carrall St"},
        "filter_fn": lambda x, y, st: (
            st == "E Pender St"
            or (st == "Carrall St" and -760.0 < y <= -500.0)
        ),
        "bay_pitch_m": 4.2,
        "ground_h_m": 4.05,
        "podium_floors": 2,
        "masonry_role": "Brick4K",
        "accent_role": "Sandstone",
        "metal_role": "ChinatownEmerald",
        "canopy_role": "CanopyCrimson",
        "canopy_depth_m": 1.40,
        "canopy_slope_m": 0.38,
        "glow_role": "LanternRed",
        "interior_tiles": [14, 15, 6, 3],
        "sign_tiles": [28, 29, 30],
        "blade_style": "vertical_lantern",
        "string_lights": True,
        "patio_heaters": False,
        "planters": True,
        "neon_trim": False,
        "light_rgb": [1.00, 0.46, 0.24],
        "light_intensity": 18000.0,
    },
}


# ---------------------------------------------------------------------------
# Wall Extraction & Parametric Dressing Engine
# ---------------------------------------------------------------------------

def _iter_building_walls(district_data: dict):
    """Yield (a_xy, u, n, length_m, lo_z, roof_z) for every street-facing building wall."""
    for group in ("meshes", "extension"):
        for mat in ("Brick", "Stone", "Sand", "Slate"):
            if mat not in district_data.get(group, {}):
                continue
            m = district_data[group][mat]
            pts = np.asarray(m["v"], dtype=np.float64) / 100.0
            ts = pts[np.asarray(m["t"], dtype=np.int32)]
            keep = (ts[:, 1, 2] - ts[:, 0, 2] > 1.9) & (
                np.linalg.norm(ts[:, 0, :2] - ts[:, 1, :2], axis=1) < 0.01
            )
            for p, r, q in ts[keep]:
                a, b = p[:2], q[:2]
                length = float(np.linalg.norm(b - a))
                if length < 4.5:
                    continue
                u = (b - a) / length
                n = np.array([u[1], -u[0]], dtype=np.float64)
                yield a, u, n, length, float(p[2]), float(r[2])


def _is_yaletown_pilot(x: float, y: float) -> bool:
    """Protect bespoke Mainland 1100/1000 & Hamilton 1100/1000 pilot blocks."""
    return (-175.0 <= x <= 255.0) and (-285.0 <= y <= 85.0)


def generate_corridors(
    archetype_keys: list[str],
    out_json: Path,
    interior_atlas_png: Path | None = None,
    sign_atlas_png: Path | None = None,
    seed: int = 3400,
    exclude_json_paths: list[Path] | None = None,
    custom_archetypes: dict[str, dict] | None = None,
    interior_role: str = "Interior",
    sign_role: str = "Signs",
) -> dict:
    """Build 3D Hero Corridor meshes, sidewalk micro-props, storefront lights & fronts09 trim boxes."""
    if interior_atlas_png is not None:
        build_corridor_interior_atlas(interior_atlas_png)
    if sign_atlas_png is not None:
        build_corridor_sign_atlas(sign_atlas_png)

    archetypes = dict(CORRIDOR_ARCHETYPES)
    if custom_archetypes:
        archetypes.update(custom_archetypes)

    district = json.loads((HERE / "district.json").read_text(encoding="utf8"))
    downtown = json.loads((ROOT / "Content/Yaletown/Data/downtown.json").read_text(encoding="utf8"))
    lanes = downtown["lanes"]

    lane_pts = np.vstack([l["pts"] for l in lanes])[:, :2] / 100.0
    lane_streets = [l["street"] for l in lanes for _ in l["pts"]]
    road_kd = cKDTree(lane_pts)

    road_v = np.asarray(district["meshes"]["Road"]["v"], dtype=np.float64) / 100.0
    height_kd = cKDTree(road_v[:, :2])

    def ground_z(xy: np.ndarray) -> float:
        d, j = height_kd.query(xy, k=5)
        return float(np.average(road_v[j, 2], weights=1.0 / (0.2 + d * d)))

    cb = CorridorChunkBuilder(chunk_m=960.0)
    rng = random.Random(seed)
    lights: list[list[float]] = []
    trim_walls: list[list[float]] = []
    per_arch_walls: Counter = Counter()

    # Track already-dressed wall centers (including prior corridor rounds!) to avoid double-dressing
    dressed_centers: list[tuple[float, float]] = []
    if exclude_json_paths:
        for ep in exclude_json_paths:
            if ep.exists():
                edata = json.loads(ep.read_text(encoding="utf8"))
                for tw in edata.get("trim_walls", []):
                    dressed_centers.append((float(tw[0]), float(tw[1])))

    for a, u, n, L, lo_z, roof_z in _iter_building_walls(district):
        mid = a + u * (L * 0.5)
        mx, my = float(mid[0]), float(mid[1])
        if _is_yaletown_pilot(mx, my):
            continue

        dist, j = road_kd.query(mid)
        if dist > 26.0:
            continue
        if float((lane_pts[j] - mid) @ n) < dist * 0.44:
            continue

        street_name = lane_streets[j]

        matched_key = None
        for key in archetype_keys:
            cfg = archetypes[key]
            if street_name in cfg["streets"] and cfg["filter_fn"](mx, my, street_name):
                matched_key = key
                break
        if matched_key is None:
            continue

        # Deduplicate overlapping segments
        if any((mx - cx) ** 2 + (my - cy) ** 2 < 4.5 for cx, cy in dressed_centers):
            continue

        gz_mid = ground_z(mid)
        if roof_z < gz_mid + 3.8:
            continue

        cfg = archetypes[matched_key]
        dressed_centers.append((mx, my))
        per_arch_walls[matched_key] += 1

        # Record wall footprint so build_fronts.py strips flat fronts09 Shop/Trim on this wall
        trim_walls.append([round(mx, 2), round(my, 2), round(float(u[0]), 4), round(float(u[1]), 4), round(L * 0.5 + 0.6, 2), round(float(n[0]), 4), round(float(n[1]), 4)])

        bay_pitch = cfg["bay_pitch_m"]
        n_bays = max(1, int(round(L / bay_pitch)))
        step = L / n_bays
        gh = min(cfg["ground_h_m"], roof_z - gz_mid - 0.5)
        if gh < 3.1:
            continue

        masonry = cfg["masonry_role"]
        accent = cfg["accent_role"]
        metal = cfg["metal_role"]
        canopy_role = cfg["canopy_role"]
        glow_role = cfg["glow_role"]
        if matched_key == "granville" and (per_arch_walls[matched_key] % 2 == 0):
            glow_role = cfg["alt_glow_role"]

        # Safe canopy projection clamped so it stays >= 3.2 m away from nearest lane centerline
        max_proj = max(0.0, float(dist) - 3.35)
        canopy_d = min(cfg["canopy_depth_m"], max_proj)

        # Wall-spanning ground cornice + base stone plinth per bay (follows hill slope cleanly!)
        prev_int_tile = -1
        wall_seed_idx = per_arch_walls[matched_key]
        for bi in range(n_bays):
            s0 = bi * step
            s1 = (bi + 1) * step
            sc = (s0 + s1) * 0.5
            b_xy = a + u * sc
            gz = ground_z(b_xy)
            top_g = gz + gh

            pil_w = min(0.46, step * 0.12)
            # 1. Left & right 3D masonry pilasters (+22 cm deep!)
            cb.add_wall_box(masonry, a, u, n, s0, s0 + pil_w, 0.0, 0.22, gz - 0.35, top_g + 0.18, uv_tile_m=2.2)
            if bi == n_bays - 1:
                cb.add_wall_box(masonry, a, u, n, s1 - pil_w, s1, 0.0, 0.22, gz - 0.35, top_g + 0.18, uv_tile_m=2.2)

            win_s0 = s0 + pil_w
            win_s1 = s1 - (pil_w if bi == n_bays - 1 else 0.0)
            if win_s1 - win_s0 < 1.2:
                continue

            # 2. Base stone kickplate / water table (0..0.52 m) + projecting window sill
            cb.add_wall_box(accent, a, u, n, win_s0, win_s1, 0.0, 0.18, gz - 0.35, gz + 0.50, uv_tile_m=2.0)
            cb.add_wall_box(accent, a, u, n, win_s0 - 0.04, win_s1 + 0.04, 0.0, 0.24, gz + 0.48, gz + 0.58, uv_tile_m=1.8)

            # 3. Recessed glowing storefront interior mural (+0.07 m off base wall, inside 0.22 m pilasters!)
            # Vary adjacent bays deterministically (never repeat the same tile back-to-back on Water St / Robson!)
            is_portal = bool(cfg.get("grand_portal")) and (n_bays >= 3) and (bi == n_bays // 2)
            portal_extra_h = min(1.55, max(0.0, roof_z - top_g - 0.8)) if is_portal else 0.0
            tiles_pool = cfg["interior_tiles"]
            int_tile = tiles_pool[(wall_seed_idx * 3 + bi + rng.randint(0, max(0, len(tiles_pool) - 1))) % len(tiles_pool)]
            if bi > 0 and len(tiles_pool) > 1 and int_tile == prev_int_tile:
                int_tile = tiles_pool[(tiles_pool.index(int_tile) + 1) % len(tiles_pool)]
            prev_int_tile = int_tile
            cb.add_atlas_panel(
                interior_role, a, u, n,
                win_s0 + 0.02, win_s1 - 0.02, 0.075,
                gz + 0.56, top_g - 0.48 + portal_extra_h,
                int_tile, cols=4, rows=4,
            )

            # Grand Portal architectural surround + twin glowing entry sconces (Round 2 Luxury & Financial!)
            if is_portal:
                portal_mat = cfg.get("portal_role", metal)
                sconce_mat = cfg.get("sconce_role", glow_role)
                cb.add_wall_box(portal_mat, a, u, n, s0 - 0.04, s0 + pil_w + 0.10, 0.0, 0.36, gz - 0.30, top_g + portal_extra_h + 0.28, uv_tile_m=1.8)
                cb.add_wall_box(portal_mat, a, u, n, s1 - pil_w - 0.10, s1 + 0.04, 0.0, 0.36, gz - 0.30, top_g + portal_extra_h + 0.28, uv_tile_m=1.8)
                cb.add_wall_box(portal_mat, a, u, n, s0 - 0.08, s1 + 0.08, 0.0, 0.42, top_g + portal_extra_h - 0.16, top_g + portal_extra_h + 0.34, uv_tile_m=1.8)
                # Twin glowing architectural entry sconces flanking the portal
                for sx in (s0 + pil_w * 0.5, s1 - pil_w * 0.5):
                    cb.add_wall_box(sconce_mat, a, u, n, sx - 0.09, sx + 0.09, 0.36, 0.48, gz + 1.85, gz + 2.75, uv_tile_m=0.5)

            # Stepped Art Deco / Victorian Arch Hoods & Vertical Fins (Round 2 silhouette variety!)
            if cfg.get("arch_hoods"):
                # Stepped 2-tier decorative transom arch hood + pilaster finial cap
                cb.add_wall_box(accent, a, u, n, win_s0 + 0.14, win_s1 - 0.14, 0.0, 0.30, top_g - 0.58, top_g - 0.40, uv_tile_m=1.6)
                cb.add_wall_box(metal, a, u, n, win_s0 + 0.42, win_s1 - 0.42, 0.0, 0.36, top_g - 0.40, top_g - 0.22, uv_tile_m=1.4)
                cb.add_wall_box(accent, a, u, n, s0 + 0.05, s0 + pil_w - 0.05, 0.0, 0.34, top_g + 0.18, top_g + 0.54, uv_tile_m=1.2)
            if cfg.get("vertical_fins"):
                fin_role = cfg.get("fin_role", metal)
                n_fins = max(2, int((win_s1 - win_s0) / 0.95))
                for fi in range(1, n_fins):
                    fs = win_s0 + (win_s1 - win_s0) * (fi / n_fins)
                    cb.add_wall_box(fin_role, a, u, n, fs - 0.04, fs + 0.04, 0.08, 0.26, top_g - 0.98, top_g - 0.42, uv_tile_m=1.4)
            if cfg.get("corner_pediment") and is_portal:
                # Classic stepped Beaux-Arts / heritage sandstone pediment crown above grand portal
                ped_z = top_g + portal_extra_h + 0.34
                cb.add_wall_box(accent, a, u, n, s0 + 0.25, s1 - 0.25, 0.0, 0.44, ped_z, ped_z + 0.34, uv_tile_m=1.8)
                cb.add_wall_box(cfg.get("pediment_cap_role", "CopperPatina"), a, u, n, s0 + 0.65, s1 - 0.65, 0.0, 0.46, ped_z + 0.34, ped_z + 0.62, uv_tile_m=1.6)
            if cfg.get("neon_accent_bar"):
                # Architectural illuminated stadium/midtown cornice light line
                bar_role = cfg.get("accent_bar_role", glow_role)
                cb.add_wall_box(bar_role, a, u, n, s0 + 0.08, s1 - 0.08, 0.30, 0.38, top_g - 0.20, top_g - 0.11, uv_tile_m=1.0)
            if cfg.get("breeze_blocks") and (bi % 2 == 0):
                # Signature 1960s Vancouver Mid-Century Modern perforated screen pier beside lobby bay
                bb_role = cfg.get("breeze_role", "Limestone")
                for b_row in range(4):
                    bz = gz + 0.65 + b_row * 0.68
                    if bz + 0.45 > top_g - 0.45:
                        break
                    cb.add_wall_box(bb_role, a, u, n, s0 + pil_w, s0 + pil_w + 0.56, 0.14, 0.34, bz, bz + 0.16, uv_tile_m=1.0)
                    cb.add_wall_box(bb_role, a, u, n, s0 + pil_w + 0.22, s0 + pil_w + 0.34, 0.14, 0.34, bz + 0.16, bz + 0.54, uv_tile_m=1.0)

            # 4. Crisp 3D dark steel storefront mullions + transom bar (+0.13 m in front of interior!)
            mid_s = (win_s0 + win_s1) * 0.5
            cb.add_wall_box(metal, a, u, n, mid_s - 0.04, mid_s + 0.04, 0.075, 0.14, gz + 0.56, top_g - 0.48, uv_tile_m=1.5)
            cb.add_wall_box(metal, a, u, n, win_s0, win_s1, 0.075, 0.15, top_g - 1.05, top_g - 0.96, uv_tile_m=1.5)

            # 5. Hanging 3D warm pendant lamp globes inside upper storefront bay
            for frac in (0.28, 0.72):
                ps = win_s0 + (win_s1 - win_s0) * frac
                cb.add_wall_box("WarmGlow", a, u, n, ps - 0.11, ps + 0.11, 0.08, 0.18, top_g - 0.90, top_g - 0.70, uv_tile_m=1.0)

            # 6. Projecting ground-floor crown cornice ledge (+0.32 m overhang!)
            cb.add_wall_box(accent, a, u, n, s0, s1, 0.0, 0.32, top_g - 0.42, top_g - 0.16, uv_tile_m=2.2)
            cb.add_wall_box(masonry, a, u, n, s0, s1, 0.0, 0.24, top_g - 0.16, top_g + 0.18, uv_tile_m=2.2)

            # 7. District Canopy + Illuminated Under-Hem + Tie Rods (strictly road-cleared!)
            if canopy_d >= 0.65:
                cz_wall = top_g - 0.34
                cz_tip = cz_wall - cfg["canopy_slope_m"]
                # Canopy top sloped slab
                p_bl = a + u * (s0 + 0.06) + n * 0.20
                p_br = a + u * (s1 - 0.06) + n * 0.20
                p_fl = a + u * (s0 + 0.06) + n * (0.20 + canopy_d)
                p_fr = a + u * (s1 - 0.06) + n * (0.20 + canopy_d)
                cb.add_quad(
                    canopy_role,
                    [(float(p_bl[0]), float(p_bl[1]), cz_wall), (float(p_br[0]), float(p_br[1]), cz_wall),
                     (float(p_fr[0]), float(p_fr[1]), cz_tip), (float(p_fl[0]), float(p_fl[1]), cz_tip)],
                    (0.0, 0.0, 1.0),
                )
                # Canopy underside
                cb.add_quad(
                    canopy_role,
                    [(float(p_fl[0]), float(p_fl[1]), cz_tip - 0.08), (float(p_fr[0]), float(p_fr[1]), cz_tip - 0.08),
                     (float(p_br[0]), float(p_br[1]), cz_wall - 0.08), (float(p_bl[0]), float(p_bl[1]), cz_wall - 0.08)],
                    (0.0, 0.0, -1.0),
                )
                # Canopy front fascia lip
                cb.add_wall_box(
                    metal, a, u, n,
                    s0 + 0.06, s1 - 0.06,
                    0.20 + canopy_d - 0.08, 0.20 + canopy_d + 0.03,
                    cz_tip - 0.24, cz_tip + 0.04,
                    uv_tile_m=2.0,
                )
                # Illuminated under-hem glow strip along underside of canopy
                cb.add_wall_box(
                    glow_role, a, u, n,
                    s0 + 0.24, s1 - 0.24,
                    0.20 + canopy_d * 0.45, 0.20 + canopy_d * 0.65,
                    cz_tip - 0.14, cz_tip - 0.06,
                    uv_tile_m=1.0,
                )
                # Steel diagonal tension tie-rods anchoring canopy to masonry pilasters
                for ts in (s0 + 0.25, s1 - 0.25):
                    cb.add_wall_box(metal, a, u, n, ts - 0.025, ts + 0.025, 0.20, 0.20 + canopy_d * 0.85, cz_wall + 0.30, cz_wall + 0.35, uv_tile_m=1.0)

                # Modern open-slat pergola rafters over Stadium / Midtown canopies (Round 3 silhouette variety!)
                if cfg.get("louver_pergola"):
                    raf_role = cfg.get("pergola_role", metal)
                    n_raf = max(3, int((s1 - s0) / 0.72))
                    for ri in range(n_raf):
                        rs = s0 + 0.22 + (s1 - s0 - 0.44) * (ri / max(1, n_raf - 1))
                        cb.add_wall_box(raf_role, a, u, n, rs - 0.03, rs + 0.03, 0.22, 0.22 + canopy_d + 0.14, cz_wall + 0.02, cz_wall + 0.14, uv_tile_m=1.2)

                # Festive warm string-light bulbs along Gastown / Davie / Chinatown canopies
                if cfg["string_lights"]:
                    n_bulbs = max(3, int((s1 - s0) / 0.85))
                    for kb in range(n_bulbs):
                        bs = s0 + 0.30 + (s1 - s0 - 0.60) * (kb / max(1, n_bulbs - 1))
                        sag = 0.14 * math.sin(math.pi * (kb / max(1, n_bulbs - 1)))
                        cb.add_wall_box(
                            "LanternRed" if matched_key == "chinatown" else "WarmGlow",
                            a, u, n,
                            bs - 0.055, bs + 0.055,
                            0.20 + canopy_d - 0.06, 0.20 + canopy_d + 0.05,
                            cz_tip - 0.32 - sag, cz_tip - 0.20 - sag,
                            uv_tile_m=0.5,
                        )

            # 8. Crisp Illuminated Fascia Plaque on every 2nd bay (clean left-to-right UVs!)
            if (bi % 2 == 0) and (win_s1 - win_s0 >= 2.2):
                sign_tile = rng.choice(cfg["sign_tiles"])
                pw = min(2.35, (win_s1 - win_s0) * 0.72)
                ps0, ps1 = sc - pw * 0.5, sc + pw * 0.5
                pd = (0.24 + canopy_d) if canopy_d >= 0.65 else 0.36
                pz0 = (top_g - 0.34 - cfg["canopy_slope_m"] - 0.02) if canopy_d >= 0.65 else (top_g - 0.38)
                pz1 = pz0 + 0.58
                # Dark plaque backing box
                cb.add_wall_box(metal, a, u, n, ps0 - 0.05, ps1 + 0.05, pd - 0.06, pd, pz0 - 0.04, pz1 + 0.04, uv_tile_m=1.5)
                cb.add_atlas_panel(sign_role, a, u, n, ps0, ps1, pd + 0.015, pz0, pz1, sign_tile, cols=4, rows=8)

            # 9. Double-Sided Projecting Blade Sign (1 per wall or every 3rd bay, road-cleared!)
            if (bi == 0 or bi % 3 == 0) and max_proj >= 1.45:
                blade_tile = rng.choice(cfg["sign_tiles"])
                bs = s0 + pil_w * 0.5
                bstyle = cfg["blade_style"]
                if bstyle in ("vertical_neon", "vertical_lantern"):
                    # Tall vertical glowing theatre/club or Chinatown blade sign projecting 1.15 m
                    bz0, bz1 = top_g + 0.25, min(roof_z - 0.4, top_g + 3.65)
                    if bz1 - bz0 >= 1.6:
                        bd0, bd1 = 0.32, 1.25
                        cb.add_wall_box(metal, a, u, n, bs - 0.07, bs + 0.07, 0.20, bd1, bz0, bz1, uv_tile_m=1.5)
                        # Neon / lantern accent edge rails
                        cb.add_wall_box(glow_role, a, u, n, bs - 0.08, bs + 0.08, bd1, bd1 + 0.06, bz0, bz1, uv_tile_m=1.0)
                        # Two outward-facing vertical sign faces (+u and -u)
                        u_face = (float(u[0]), float(u[1]), 0.0)
                        mu_face = (-float(u[0]), -float(u[1]), 0.0)
                        tc, tr = blade_tile % 4, blade_tile // 4
                        u0, u1 = (tc + 0.02) / 4.0, (tc + 0.98) / 4.0
                        v0, v1 = (tr + 0.02) / 8.0, (tr + 0.98) / 8.0
                        def bp(so: float, do: float, zo: float):
                            xy = a + u * so + n * do
                            return (float(xy[0]), float(xy[1]), float(zo))
                        cb.add_quad(sign_role, [bp(bs + 0.085, bd0, bz0), bp(bs + 0.085, bd1, bz0), bp(bs + 0.085, bd1, bz1), bp(bs + 0.085, bd0, bz1)], u_face, [(u0, v1), (u1, v1), (u1, v0), (u0, v0)])
                        cb.add_quad(sign_role, [bp(bs - 0.085, bd1, bz0), bp(bs - 0.085, bd0, bz0), bp(bs - 0.085, bd0, bz1), bp(bs - 0.085, bd1, bz1)], mu_face, [(u0, v1), (u1, v1), (u1, v0), (u0, v0)])
                else:
                    # Hanging wrought-iron / modern architectural blade sign below canopy
                    bz0, bz1 = top_g - 1.25, top_g - 0.65
                    bd0, bd1 = 0.28, min(1.22, max_proj - 0.15)
                    if bd1 - bd0 >= 0.55:
                        cb.add_wall_box(metal, a, u, n, bs - 0.04, bs + 0.04, 0.20, bd1 + 0.05, bz1, bz1 + 0.07, uv_tile_m=1.0)
                        cb.add_wall_box(metal, a, u, n, bs - 0.04, bs + 0.04, bd0, bd1, bz0, bz1, uv_tile_m=1.0)
                        tc, tr = blade_tile % 4, blade_tile // 4
                        u0, u1 = (tc + 0.02) / 4.0, (tc + 0.98) / 4.0
                        v0, v1 = (tr + 0.02) / 8.0, (tr + 0.98) / 8.0
                        u_face = (float(u[0]), float(u[1]), 0.0)
                        mu_face = (-float(u[0]), -float(u[1]), 0.0)
                        def bp(so: float, do: float, zo: float):
                            xy = a + u * so + n * do
                            return (float(xy[0]), float(xy[1]), float(zo))
                        cb.add_quad(sign_role, [bp(bs + 0.055, bd0, bz0), bp(bs + 0.055, bd1, bz0), bp(bs + 0.055, bd1, bz1), bp(bs + 0.055, bd0, bz1)], u_face, [(u0, v1), (u1, v1), (u1, v0), (u0, v0)])
                        cb.add_quad(sign_role, [bp(bs - 0.055, bd1, bz0), bp(bs - 0.055, bd0, bz0), bp(bs - 0.055, bd0, bz1), bp(bs - 0.055, bd1, bz1)], mu_face, [(u0, v1), (u1, v1), (u1, v0), (u0, v0)])

            # 10. Upper-Story Podium Architectural Relief (floors 2..3: sills, pilasters & cornice)
            for fl in range(cfg["podium_floors"]):
                fz0 = top_g + 0.22 + fl * 3.35
                fz1 = fz0 + 3.25
                if fz1 > roof_z - 0.25:
                    break
                # Continue pilasters up podium floors
                cb.add_wall_box(masonry, a, u, n, s0, s0 + pil_w * 0.85, 0.0, 0.16, fz0, fz1, uv_tile_m=2.2)
                if bi == n_bays - 1:
                    cb.add_wall_box(masonry, a, u, n, s1 - pil_w * 0.85, s1, 0.0, 0.16, fz0, fz1, uv_tile_m=2.2)
                # Projecting stone window sill & upper lintel/cornice
                cb.add_wall_box(accent, a, u, n, win_s0 + 0.12, win_s1 - 0.12, 0.0, 0.20, fz0 + 0.48, fz0 + 0.64, uv_tile_m=2.0)
                cb.add_wall_box(accent, a, u, n, win_s0 + 0.08, win_s1 - 0.08, 0.0, 0.22, fz0 + 2.55, fz0 + 2.75, uv_tile_m=2.0)
                if fl == cfg["podium_floors"] - 1:
                    cb.add_wall_box(accent, a, u, n, s0, s1, 0.0, 0.34, fz1 - 0.28, fz1 + 0.08, uv_tile_m=2.2)
                # Chinatown ornate Juliet balcony rail on 2nd floor
                if matched_key == "chinatown" and fl == 0 and max_proj >= 1.1:
                    cb.add_wall_box(metal, a, u, n, win_s0, win_s1, 0.0, 0.72, fz0, fz0 + 0.14, uv_tile_m=1.5)
                    cb.add_wall_box("CanopyCrimson", a, u, n, win_s0, win_s1, 0.64, 0.72, fz0 + 0.14, fz0 + 0.96, uv_tile_m=1.5)

            # 11. Sidewalk-Edge Micro-Props (planters & glowing patio heaters — strictly >= 3.4 m from lanes!)
            if max_proj >= 1.65:
                prop_xy = a + u * (s0 + pil_w * 0.5) + n * 0.92
                pd_road, _ = road_kd.query(prop_xy)
                if pd_road >= 3.45:
                    if cfg["planters"] and ((wall_seed_idx + bi) % 3 == 0):
                        # Architectural stone/timber sidewalk planter + lush evergreen shrub mound
                        cb.add_wall_box(accent, a, u, n, s0 + 0.08, s0 + 0.98, 0.55, 1.15, gz - 0.12, gz + 0.56, uv_tile_m=1.4)
                        cb.add_wall_box("Shrub", a, u, n, s0 + 0.16, s0 + 0.90, 0.62, 1.08, gz + 0.56, gz + 1.12, uv_tile_m=1.0)
                    if cfg["patio_heaters"] and (bi % 3 == 1):
                        # Tall dark-steel patio heater post + glowing amber-orange heat dome!
                        hs = s0 + step * 0.5
                        h_xy = a + u * hs + n * 1.15
                        if road_kd.query(h_xy)[0] >= 3.55:
                            cb.add_wall_box(metal, a, u, n, hs - 0.06, hs + 0.06, 1.09, 1.21, gz - 0.05, gz + 2.10, uv_tile_m=1.0)
                            cb.add_wall_box("HeaterGlow", a, u, n, hs - 0.14, hs + 0.14, 1.01, 1.29, gz + 1.82, gz + 2.12, uv_tile_m=0.5)
                            cb.add_wall_box(metal, a, u, n, hs - 0.34, hs + 0.34, 0.81, 1.49, gz + 2.12, gz + 2.22, uv_tile_m=1.0)
                    if cfg.get("bistro_tables") and (bi % 2 == 1):
                        # Sidewalk bistro cafe table + 2 chairs + optional patio umbrella (road-cleared >= 3.6 m!)
                        ts = s0 + step * 0.5
                        t_xy = a + u * ts + n * 1.35
                        if road_kd.query(t_xy)[0] >= 3.65:
                            cb.add_wall_box(metal, a, u, n, ts - 0.05, ts + 0.05, 1.30, 1.40, gz - 0.02, gz + 0.74, uv_tile_m=0.8)
                            cb.add_wall_box("CedarTimber", a, u, n, ts - 0.38, ts + 0.38, 0.97, 1.73, gz + 0.74, gz + 0.80, uv_tile_m=0.8)
                            # Two flanking bistro chairs
                            for cs in (ts - 0.58, ts + 0.58):
                                cb.add_wall_box(metal, a, u, n, cs - 0.16, cs + 0.16, 1.19, 1.51, gz + 0.42, gz + 0.48, uv_tile_m=0.8)
                                cb.add_wall_box(metal, a, u, n, cs - 0.16, cs + 0.16, 1.46, 1.52, gz + 0.48, gz + 0.86, uv_tile_m=0.8)
                            if cfg.get("patio_umbrellas") and (bi % 4 == 1):
                                cb.add_wall_box(metal, a, u, n, ts - 0.03, ts + 0.03, 1.32, 1.38, gz + 0.80, gz + 2.45, uv_tile_m=0.8)
                                cb.add_wall_box("MarketUmbrella", a, u, n, ts - 1.05, ts + 1.05, 0.30, 2.40, gz + 2.42, gz + 2.60, uv_tile_m=1.8)
                    if cfg.get("flower_stalls") and (bi % 3 == 0):
                        # Vibrant West End corner flower-shop stepped display rack (road-cleared >= 3.45 m!)
                        fs0, fs1 = s0 + pil_w + 0.18, min(s1 - 0.22, s0 + pil_w + 1.95)
                        if fs1 - fs0 >= 0.85:
                            cb.add_wall_box("CedarTimber", a, u, n, fs0, fs1, 0.35, 1.05, gz - 0.05, gz + 0.58, uv_tile_m=1.2)
                            cb.add_wall_box("CedarTimber", a, u, n, fs0, fs1, 0.35, 0.72, gz + 0.58, gz + 0.96, uv_tile_m=1.2)
                            bloom = ("BloomCrimson", "BloomGold", "BloomLavender")[bi % 3]
                            cb.add_wall_box(bloom, a, u, n, fs0 + 0.08, fs1 - 0.08, 0.72, 1.02, gz + 0.56, gz + 0.86, uv_tile_m=0.8)
                            cb.add_wall_box("Shrub", a, u, n, fs0 + 0.08, fs1 - 0.08, 0.38, 0.70, gz + 0.96, gz + 1.28, uv_tile_m=0.8)
                    if cfg.get("garden_hedges"):
                        # Continuous low stone garden wall + lush evergreen West End apartment hedge (road-cleared >= 3.45 m!)
                        gh_s0, gh_s1 = s0 + 0.12, s1 - 0.12
                        if (not is_portal) and (gh_s1 - gh_s0 >= 1.2):
                            cb.add_wall_box(accent, a, u, n, gh_s0, gh_s1, 0.55, 1.05, gz - 0.10, gz + 0.44, uv_tile_m=1.6)
                            cb.add_wall_box("Shrub", a, u, n, gh_s0 + 0.06, gh_s1 - 0.06, 0.60, 1.00, gz + 0.44, gz + 1.08, uv_tile_m=1.2)
                    if cfg.get("porch_pillars") and (is_portal or bi == 0):
                        # Twin carved stone entry pillars topped with warm glowing brass carriage-lantern globes!
                        for ps in (s0 + pil_w * 0.5, s1 - pil_w * 0.5):
                            p_xy = a + u * ps + n * 1.10
                            if road_kd.query(p_xy)[0] >= 3.45:
                                cb.add_wall_box(accent, a, u, n, ps - 0.20, ps + 0.20, 0.88, 1.28, gz - 0.10, gz + 1.38, uv_tile_m=1.2)
                                cb.add_wall_box("ArtDecoBronze", a, u, n, ps - 0.24, ps + 0.24, 0.84, 1.32, gz + 1.38, gz + 1.48, uv_tile_m=1.0)
                                cb.add_wall_box("WarmGlow", a, u, n, ps - 0.13, ps + 0.13, 0.95, 1.21, gz + 1.48, gz + 1.78, uv_tile_m=0.5)
                                cb.add_wall_box("ArtDecoBronze", a, u, n, ps - 0.16, ps + 0.16, 0.92, 1.24, gz + 1.78, gz + 1.88, uv_tile_m=0.5)

        # 12. Export Storefront Bounce Light anchors every ~14 m along wall (for Phase 4 moving pool!)
        n_lights = max(1, int(round(L / 14.0)))
        for li in range(n_lights):
            ls = (li + 0.5) * (L / n_lights)
            l_xy = a + u * ls + n * min(1.85, max(0.85, max_proj * 0.65))
            lz = ground_z(l_xy) + 2.95
            rgb = cfg["light_rgb"]
            if matched_key == "granville" and ((li + per_arch_walls[matched_key]) % 2 == 0):
                rgb = cfg["alt_light_rgb"]
            lights.append([
                round(float(l_xy[0]) * 100.0, 1),
                round(float(l_xy[1]) * 100.0, 1),
                round(lz * 100.0, 1),
                rgb[0], rgb[1], rgb[2],
                cfg["light_intensity"],
                1150.0,
            ])

    # Filter out empty chunks
    clean_meshes = {k: v for k, v in cb.meshes.items() if v["t"]}
    total_tris = sum(len(v["t"]) for v in clean_meshes.values())

    payload = {
        "archetypes": archetype_keys,
        "wall_counts": dict(per_arch_walls),
        "total_chunks": len(clean_meshes),
        "total_tris": total_tris,
        "lights": lights,
        "trim_walls": trim_walls,
        "meshes": clean_meshes,
    }
    out_json.write_text(json.dumps(payload), encoding="utf8")
    return payload
