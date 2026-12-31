"""Drive37 Round 2 Corridor Kit Variety:
  1. Alberni Street Luxury Row (Champagne Brass, Dark Granite, Double-Height Portals, Luxury Vitrines)
  2. Burrard & W Georgia / W Hastings Art Deco Financial Canyon (Monumental Stone/Bronze Lobbies, Stepped Crowns)
  3. Beach Ave & English Bay Coastal Promenade (West Coast Cedar Fins, Bistro Tables, Patio Umbrellas & String Lights)
  4. Crosstown & Yaletown-Adjacent Indie Lofts (Homer/Richards/Seymour/Abbott: Stepped Victorian Arch Hoods, Cafes & Studios)

Generates brand-new 4096x2048 T_CorridorInteriorR2.png (16 new interior themes) &
2048x2048 T_CorridorSignsR2.png (32 new signs), deduplicated cleanly against Round 1
(`corridors34.json` + `corridors35.json`), and updates `Content/Yaletown/Data/corridor_lights.json`.

Run from project root:
    uv run --no-project --with scipy --with numpy --with pillow python Tools/Downtown/corridors37.py
"""

from __future__ import annotations

import json
from pathlib import Path
import random
import sys

from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import corridor_kit as ck


def build_round2_interior_atlas(out_png: Path) -> None:
    """Build 4096x2048 (4x4 = 16 brand-new Round 2 interior themes, 100% original procedural CAD $0)."""
    W, H = 4096, 2048
    cw, ch = 1024, 512
    img = Image.new("RGB", (W, H), (14, 14, 18))
    draw = ImageDraw.Draw(img)
    rng = random.Random(3701)
    f_sign = ck._load_font(38, True)
    f_sub = ck._load_font(24, False)

    themes = [
        # Row 0: Alberni Luxury (watch vitrine, couture gallery, exotic showroom, champagne bar)
        ("vitrine",   (36, 30, 26),  (255, 232, 178), (218, 178, 96),  "HOROLOGIE"),
        ("couture",   (86, 78, 70),  (255, 246, 232), (204, 166, 98),  "MAISON COUTURE"),
        ("showroom",  (32, 34, 40),  (236, 242, 255), (218, 172, 84),  "ATELIER MOTORS"),
        ("champagne", (48, 28, 24),  (255, 214, 134), (228, 164, 78),  "CRU WINE BAR"),
        # Row 1: Burrard / W Georgia Financial & Art Deco Hotel Lobbies
        ("marble",    (88, 82, 72),  (255, 238, 198), (196, 152, 78),  "GRAND LOBBY"),
        ("artdeco",   (46, 38, 30),  (255, 216, 128), (186, 132, 62),  "MARINE HALL"),
        ("atrium",    (62, 74, 86),  (232, 244, 255), (142, 188, 224), "PACIFIC ATRIUM"),
        ("bankhall",  (56, 52, 46),  (248, 234, 196), (178, 146, 86),  "EXCHANGE"),
        # Row 2: Beach Ave & English Bay Coastal Cedar Cafes
        ("cedarcafe", (74, 44, 24),  (255, 208, 124), (216, 132, 58),  "SEAWALL COFFEE"),
        ("patiobar",  (44, 58, 66),  (255, 214, 136), (78, 196, 218),  "SUNSET GRILL"),
        ("gelateria", (84, 72, 64),  (255, 236, 194), (108, 216, 198), "OCEAN GELATO"),
        ("surfshop",  (36, 54, 62),  (242, 238, 222), (238, 146, 62),  "COASTAL CO"),
        # Row 3: Crosstown Indie Lofts (design studio, brick bakery, indie bookstore, hi-fi vinyl)
        ("studio",    (68, 70, 74),  (248, 244, 232), (232, 168, 72),  "DESIGN STUDIO"),
        ("loftbake",  (76, 38, 24),  (255, 212, 126), (214, 124, 52),  "BRICK BAKERY"),
        ("books",     (54, 34, 22),  (255, 218, 142), (168, 84, 48),   "INDIE BOOKS"),
        ("hifi",      (34, 28, 36),  (255, 196, 98),  (88, 214, 232),  "HI-FI & VINYL"),
    ]

    for idx, (kind, bg, hi, acc, label) in enumerate(themes):
        col, row = idx % 4, idx // 4
        x0, y0 = col * cw, row * ch
        x1, y1 = x0 + cw, y0 + ch

        # Smooth architectural lighting gradient
        for dy in range(0, ch, 4):
            t = dy / ch
            mul = 1.24 - 0.50 * t if t < 0.74 else 0.48
            c = tuple(min(255, max(10, int(v * mul))) for v in bg)
            draw.rectangle([x0, y0 + dy, x1, y0 + dy + 4], fill=c)

        # Ceiling architectural cove lighting
        draw.rectangle([x0 + 22, y0 + 12, x1 - 22, y0 + 40], fill=hi)

        if kind in ("vitrine", "couture", "showroom"):
            # Luxury glowing display vitrines framed in champagne brass
            for vx in (74, 382, 690):
                draw.rectangle([x0 + vx, y0 + 82, x0 + vx + 260, y0 + 382], fill=(24, 20, 18), outline=acc, width=8)
                # Spotlight cone wash inside luxury vitrine
                draw.polygon(
                    [(x0 + vx + 90, y0 + 90), (x0 + vx + 170, y0 + 90), (x0 + vx + 240, y0 + 360), (x0 + vx + 20, y0 + 360)],
                    fill=tuple(min(255, int(v * 0.78)) for v in hi),
                )
                # Pedestal & luxury object silhouette (mannequin / watch bust / sculpture)
                draw.rectangle([x0 + vx + 84, y0 + 286, x0 + vx + 176, y0 + 372], fill=(38, 34, 32), outline=acc, width=3)
                draw.ellipse([x0 + vx + 104, y0 + 186, x0 + vx + 156, y0 + 278], fill=acc)
            draw.rectangle([x0 + 20, y0 + 400, x1 - 20, y0 + 498], fill=(28, 24, 22))
        elif kind in ("marble", "artdeco", "atrium", "bankhall"):
            # Monumental Art Deco fluted pilasters, sunburst arch & warm chandelier globes
            for ax in range(x0 + 64, x1 - 40, 192):
                draw.rectangle([ax, y0 + 56, ax + 42, y0 + 494], fill=tuple(min(255, int(v * 0.7)) for v in acc))
                draw.rectangle([ax + 12, y0 + 62, ax + 30, y0 + 494], fill=hi)
            # Grand central chandelier cluster
            for cx_o in (280, 512, 744):
                draw.line([x0 + cx_o, y0 + 20, x0 + cx_o, y0 + 140], fill=acc, width=6)
                for r_c, col_c in ((76, acc), (48, hi), (24, (255, 252, 240))):
                    draw.ellipse([x0 + cx_o - r_c, y0 + 148 - r_c // 2, x0 + cx_o + r_c, y0 + 148 + r_c // 2], fill=col_c)
            # Reception marble desk
            draw.rectangle([x0 + 140, y0 + 356, x1 - 140, y0 + 494], fill=(42, 38, 34), outline=acc, width=6)
            draw.rectangle([x0 + 148, y0 + 356, x1 - 148, y0 + 378], fill=hi)
        elif kind in ("cedarcafe", "patiobar", "gelateria", "surfshop"):
            # West Coast vertical cedar timber slats + warm hanging Edison bulbs + surfboard/cafe art
            for sx in range(x0 + 28, x1 - 28, 32):
                sc = tuple(max(18, int(v * rng.uniform(0.75, 1.05))) for v in bg)
                draw.rectangle([sx, y0 + 46, sx + 20, y0 + 350], fill=sc)
            for px in (160, 395, 630, 864):
                draw.line([x0 + px, y0 + 24, x0 + px, y0 + 126], fill=(24, 20, 18), width=5)
                draw.ellipse([x0 + px - 28, y0 + 120, x0 + px + 28, y0 + 168], fill=hi)
            # Glowing coastal bar / espresso menu & counter
            draw.rectangle([x0 + 96, y0 + 188, x1 - 96, y0 + 286], fill=(22, 30, 34), outline=acc, width=5)
            draw.rectangle([x0 + 24, y0 + 344, x1 - 24, y0 + 496], fill=(44, 30, 20))
            draw.rectangle([x0 + 24, y0 + 340, x1 - 24, y0 + 360], fill=hi)
        else:
            # Crosstown Design Studio / Brick Bakery / Indie Books / Hi-Fi Vinyl — tall packed shelves + warm desk lamps
            for sy in (148, 214, 280, 346):
                draw.rectangle([x0 + 36, y0 + sy, x1 - 36, y0 + sy + 10], fill=(32, 22, 16))
                bx = x0 + 48
                while bx < x1 - 60:
                    bw = rng.randint(12, 34)
                    bh = rng.randint(36, 54)
                    bc = acc if rng.random() < 0.4 else hi
                    bc = tuple(max(24, int(v * rng.uniform(0.50, 0.96))) for v in bc)
                    draw.rectangle([bx, y0 + sy - bh, bx + bw, y0 + sy - 2], fill=bc)
                    bx += bw + rng.randint(4, 12)
            draw.rectangle([x0 + 24, y0 + 382, x1 - 24, y0 + 496], fill=(34, 26, 22))
            draw.rectangle([x0 + 24, y0 + 378, x1 - 24, y0 + 394], fill=hi)

        # Crisp interior wall plaque
        bb = draw.textbbox((0, 0), label, font=f_sub if kind not in ("vitrine", "showroom") else f_sign)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        px0 = x0 + (cw - tw) // 2 - 22
        py0 = y0 + 52
        draw.rectangle([px0, py0, px0 + tw + 44, py0 + th + 16], fill=(20, 18, 18), outline=acc, width=3)
        draw.text((px0 + 22, py0 + 6), label, font=f_sub if kind not in ("vitrine", "showroom") else f_sign, fill=hi)

        draw.rectangle([x0, y0, x1 - 1, y1 - 1], outline=(16, 16, 18), width=12)

    out_png.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_png, optimize=True)


ROUND2_SIGNS = [
    # 0..7: Alberni Luxury Row (champagne gold on obsidian/ivory/burgundy)
    ("ALBERNI LUXURY",   (18, 18, 22), (252, 232, 178), (218, 178, 96)),
    ("MAISON PACIFIC",   (22, 20, 24), (255, 244, 220), (208, 172, 92)),
    ("HOROLOGIE",        (16, 20, 26), (248, 226, 166), (212, 174, 88)),
    ("ATELIER NOIR",     (20, 18, 20), (255, 250, 240), (196, 166, 102)),
    ("COUTURE SALON",    (32, 20, 24), (255, 236, 198), (222, 178, 104)),
    ("GRAND STEAKHOUSE", (36, 14, 14), (255, 226, 152), (218, 164, 72)),
    ("CRU WINE BAR",     (42, 16, 22), (255, 232, 184), (214, 154, 76)),
    ("ALBERNI LOUNGE",   (18, 22, 28), (246, 236, 208), (198, 168, 98)),
    # 8..15: Burrard / W Georgia / W Hastings Financial & Art Deco
    ("ROYAL TOWER",      (22, 26, 32), (248, 236, 198), (198, 162, 84)),
    ("HOTEL PACIFIC",    (26, 32, 28), (255, 236, 176), (214, 172, 78)),
    ("BURRARD EXCHANGE", (20, 22, 26), (246, 242, 230), (186, 154, 88)),
    ("MARINE LOBBY",     (18, 30, 34), (255, 228, 156), (212, 168, 72)),
    ("GEORGIA PLAZA",    (24, 26, 30), (252, 248, 238), (192, 174, 128)),
    ("HASTINGS BANK",    (26, 24, 22), (252, 234, 182), (204, 162, 80)),
    ("CATHEDRAL CLUB",   (32, 22, 20), (255, 232, 184), (210, 158, 74)),
    ("PACIFIC CENTRE",   (18, 28, 40), (242, 248, 255), (146, 196, 232)),
    # 16..23: Beach Ave & English Bay Coastal Promenade
    ("ENGLISH BAY CAFE", (18, 38, 46), (252, 248, 236), (118, 212, 232)),
    ("SUNSET GRILL",     (46, 24, 18), (255, 224, 148), (242, 142, 62)),
    ("SEAWALL COFFEE",   (24, 34, 28), (255, 236, 194), (198, 142, 74)),
    ("OCEAN GELATO",     (20, 42, 48), (255, 236, 186), (112, 226, 206)),
    ("BEACH AVE BISTRO", (38, 24, 20), (255, 232, 184), (226, 152, 78)),
    ("PACIFIC BREWHOUSE",(26, 30, 22), (255, 220, 134), (212, 154, 64)),
    ("INUKSHUK LOUNGE",  (22, 32, 42), (246, 242, 228), (142, 198, 228)),
    ("COASTAL PATIO",    (32, 26, 20), (255, 234, 182), (220, 148, 72)),
    # 24..31: Crosstown & Indie Lofts (Homer, Richards, Seymour, Abbott)
    ("CROSSTOWN COFFEE", (30, 20, 16), (255, 228, 168), (214, 142, 66)),
    ("HOMER DESIGN",     (24, 26, 30), (248, 244, 234), (206, 168, 92)),
    ("RICHARDS BAKERY",  (44, 22, 16), (255, 232, 178), (226, 148, 68)),
    ("ABBOTT BOOKS",     (22, 34, 26), (255, 234, 184), (196, 152, 76)),
    ("LOFT STUDIO",      (28, 28, 32), (250, 246, 238), (186, 192, 204)),
    ("INDIE ROASTERY",   (36, 20, 14), (255, 218, 132), (212, 128, 56)),
    ("SEYMOUR VINYL",    (26, 18, 36), (255, 214, 108), (104, 218, 238)),
    ("BRICK & BEAN",     (42, 18, 16), (255, 226, 164), (218, 146, 68)),
]


def build_round2_sign_atlas(out_png: Path) -> None:
    """Build 2048x2048 (4x8 = 32 brand-new Round 2 district signs, CAD $0)."""
    W, H = 2048, 2048
    cw, ch = 512, 256
    img = Image.new("RGB", (W, H), (16, 16, 20))
    draw = ImageDraw.Draw(img)
    f_big = ck._load_font(44, True)
    f_med = ck._load_font(36, True)

    for idx, (text, bg, fg, border) in enumerate(ROUND2_SIGNS):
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


ROUND2_ARCHETYPES: dict[str, dict] = {
    "alberni_luxury": {
        "label": "Alberni Luxury Row",
        "streets": {"Alberni St"},
        "filter_fn": lambda x, y, st: (-1080.0 <= x <= 260.0),
        "bay_pitch_m": 5.0,
        "ground_h_m": 4.65,
        "podium_floors": 2,
        "masonry_role": "GraniteDark",
        "accent_role": "Limestone",
        "metal_role": "ChampagneBrass",
        "portal_role": "ChampagneBrass",
        "sconce_role": "ChampagneGlow",
        "fin_role": "ChampagneBrass",
        "canopy_role": "CanopyChampagne",
        "canopy_depth_m": 1.45,
        "canopy_slope_m": 0.06,
        "glow_role": "ChampagneGlow",
        "interior_tiles": [0, 1, 2, 3],
        "sign_tiles": [0, 1, 2, 3, 4, 5, 6, 7],
        "blade_style": "modern_blade",
        "grand_portal": True,
        "vertical_fins": True,
        "arch_hoods": False,
        "string_lights": False,
        "patio_heaters": False,
        "planters": True,
        "bistro_tables": True,
        "patio_umbrellas": False,
        "neon_trim": False,
        "light_rgb": [1.00, 0.88, 0.62],
        "light_intensity": 18500.0,
    },
    "financial_deco": {
        "label": "Burrard & Georgia Art Deco Financial",
        "streets": {"Burrard St", "W Georgia St", "W Hastings St"},
        "filter_fn": lambda x, y, st: (
            st in ("Burrard St", "W Georgia St")
            or (st == "W Hastings St" and x <= 1080.0)
        ),
        "bay_pitch_m": 5.4,
        "ground_h_m": 4.85,
        "podium_floors": 2,
        "masonry_role": "Sandstone",
        "accent_role": "Limestone",
        "metal_role": "ArtDecoBronze",
        "portal_role": "ArtDecoBronze",
        "sconce_role": "ChampagneGlow",
        "canopy_role": "CanopyDarkSteel",
        "canopy_depth_m": 1.40,
        "canopy_slope_m": 0.05,
        "glow_role": "ChampagneGlow",
        "interior_tiles": [4, 5, 6, 7],
        "sign_tiles": [8, 9, 10, 11, 12, 13, 14, 15],
        "blade_style": "modern_blade",
        "grand_portal": True,
        "arch_hoods": True,
        "vertical_fins": False,
        "string_lights": False,
        "patio_heaters": False,
        "planters": True,
        "bistro_tables": False,
        "patio_umbrellas": False,
        "neon_trim": False,
        "light_rgb": [1.00, 0.86, 0.64],
        "light_intensity": 17500.0,
    },
    "beach_coastal": {
        "label": "Beach Ave & English Bay Coastal",
        "streets": {"Beach Av", "Beach Crescent"},
        "filter_fn": lambda x, y, st: True,
        "bay_pitch_m": 4.6,
        "ground_h_m": 4.10,
        "podium_floors": 1,
        "masonry_role": "CedarTimber",
        "accent_role": "Limestone",
        "metal_role": "CastIron",
        "fin_role": "CedarTimber",
        "canopy_role": "CanopyCedar",
        "canopy_depth_m": 1.55,
        "canopy_slope_m": 0.24,
        "glow_role": "CoastalAmber",
        "interior_tiles": [8, 9, 10, 11],
        "sign_tiles": [16, 17, 18, 19, 20, 21, 22, 23],
        "blade_style": "hanging_iron",
        "grand_portal": False,
        "arch_hoods": False,
        "vertical_fins": True,
        "string_lights": True,
        "patio_heaters": True,
        "planters": True,
        "bistro_tables": True,
        "patio_umbrellas": True,
        "neon_trim": False,
        "light_rgb": [1.00, 0.78, 0.44],
        "light_intensity": 16500.0,
    },
    "crosstown_lofts": {
        "label": "Crosstown & Indie Lofts",
        "streets": {"Homer St", "Richards St", "Seymour St", "Abbott St"},
        "filter_fn": lambda x, y, st: True,
        "bay_pitch_m": 4.5,
        "ground_h_m": 4.15,
        "podium_floors": 2,
        "masonry_role": "Brick4K",
        "accent_role": "BridgeConcrete",
        "metal_role": "CastIron",
        "canopy_role": "CanopyDarkSteel",
        "canopy_depth_m": 1.30,
        "canopy_slope_m": 0.28,
        "glow_role": "WarmGlow",
        "interior_tiles": [12, 13, 14, 15],
        "sign_tiles": [24, 25, 26, 27, 28, 29, 30, 31],
        "blade_style": "hanging_iron",
        "grand_portal": False,
        "arch_hoods": True,
        "vertical_fins": False,
        "string_lights": True,
        "patio_heaters": True,
        "planters": True,
        "bistro_tables": True,
        "patio_umbrellas": False,
        "neon_trim": False,
        "light_rgb": [1.00, 0.74, 0.40],
        "light_intensity": 15500.0,
    },
}


def main() -> None:
    build_round2_interior_atlas(HERE / "T_CorridorInteriorR2.png")
    build_round2_sign_atlas(HERE / "T_CorridorSignsR2.png")

    out_json = HERE / "corridors37.json"
    res = ck.generate_corridors(
        archetype_keys=["alberni_luxury", "financial_deco", "beach_coastal", "crosstown_lofts"],
        out_json=out_json,
        interior_atlas_png=None,
        sign_atlas_png=None,
        seed=3701,
        exclude_json_paths=[HERE / "corridors34.json", HERE / "corridors35.json"],
        custom_archetypes=ROUND2_ARCHETYPES,
        interior_role="InteriorR2",
        sign_role="SignsR2",
    )

    # Merge Round 1 + Round 2 storefront bounce lights into Content/Yaletown/Data/corridor_lights.json
    c34 = json.loads((HERE / "corridors34.json").read_text(encoding="utf8"))
    c35 = json.loads((HERE / "corridors35.json").read_text(encoding="utf8"))
    all_lights = c34.get("lights", []) + c35.get("lights", []) + res["lights"]
    # Shared file has one writer that always merges every round.
    from corridor_lights import write_corridor_lights
    write_corridor_lights()

    print(
        f"CORRIDORS37_OK walls={res['wall_counts']} chunks={res['total_chunks']} "
        f"tris={res['total_tris']} r2_lights={len(res['lights'])} combined_lights={len(all_lights)}"
    )


if __name__ == "__main__":
    main()
