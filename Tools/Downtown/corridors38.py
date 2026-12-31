"""Drive38 Round 3 Corridor Kit Variety:
  1. Stadium District & Marinaside Seawall (Beatty, Cambie, Pacific Blvd, Marinaside, Hamilton outer, Drake)
     - Open-slat steel louver pergolas, stadium-teal neon cornice accents, brewpub/marina patios & bistro tables
  2. Midtown Tech, Design & Theatre Row (Howe, Hornby, Smithe, Dunsmuir, Nelson east)
     - Sleek dark steel & limestone gallery portals, cantilevered pergola canopies & warm amber accents
  3. Coal Harbour & W Pender Heritage/Waterfront (W Pender, W Cordova west, Thurlow, Bute north)
     - Beaux-Arts sandstone pediments with oxidized sea-green CopperPatina crowns, emerald glass & bronze
  4. West End Tree-Lined Village Lanes (Barclay, Haro, Comox, Pendrell)
     - Warm brick & sage/terracotta awnings, colorful sidewalk flower stalls, sushi/bakery/bookshop bays & string lights

Generates brand-new 4096x2048 T_CorridorInteriorR3.png (16 new interior themes -> 48 total!) &
2048x2048 T_CorridorSignsR3.png (32 new signs -> 96 total!), deduplicated cleanly against Rounds 1 & 2,
and merges all storefront bounce light anchors into `Content/Yaletown/Data/corridor_lights.json`.

Run from project root:
    uv run --no-project --with scipy --with numpy --with pillow python Tools/Downtown/corridors38.py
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


def build_round3_interior_atlas(out_png: Path) -> None:
    """Build 4096x2048 (4x4 = 16 brand-new Round 3 interior themes, CAD $0)."""
    W, H = 4096, 2048
    cw, ch = 1024, 512
    img = Image.new("RGB", (W, H), (14, 16, 20))
    draw = ImageDraw.Draw(img)
    rng = random.Random(3801)
    f_sign = ck._load_font(38, True)
    f_sub = ck._load_font(24, False)

    themes = [
        # Row 0: Stadium District & Marinaside Seawall
        ("brewpub",    (52, 26, 18),  (255, 198, 96),  (52, 224, 232),  "STADIUM BREW"),
        ("sportsbar",  (24, 30, 48),  (84, 232, 246),  (255, 168, 56),  "ARENA TAPROOM"),
        ("marina",     (36, 56, 66),  (246, 240, 222), (72, 204, 212),  "MARINASIDE"),
        ("oysterbar",  (48, 32, 28),  (255, 222, 152), (214, 134, 62),  "CREEK OYSTER"),
        # Row 1: Midtown Tech, Design & Theatre Row
        ("gallerymod", (96, 98, 102), (248, 250, 255), (68, 196, 224),  "HORNBY ART"),
        ("theatrebar", (44, 18, 26),  (255, 216, 118), (232, 76, 68),   "ORPHEUM LOUNGE"),
        ("espresso",   (64, 46, 32),  (255, 224, 158), (196, 138, 68),  "HOWE ESPRESSO"),
        ("jazzclub",   (24, 20, 38),  (255, 192, 84),  (92, 196, 255),  "SMITHE JAZZ"),
        # Row 2: Coal Harbour & W Pender Heritage/Waterfront
        ("clublib",    (44, 24, 18),  (255, 214, 128), (58, 158, 122),  "HARBOUR CLUB"),
        ("wineroom",   (52, 18, 22),  (255, 218, 138), (206, 156, 78),  "BUTE CELLAR"),
        ("yachtcafe",  (32, 52, 58),  (244, 246, 248), (64, 184, 152),  "COAL HARBOUR"),
        ("chambers",   (54, 48, 40),  (252, 236, 192), (178, 148, 86),  "PENDER HALL"),
        # Row 3: West End Village Lanes (bakery, sushi, florist, bookshop)
        ("westbake",   (84, 48, 28),  (255, 224, 146), (222, 132, 62),  "VILLAGE BAKERY"),
        ("sushi",      (62, 34, 22),  (255, 228, 168), (228, 72, 56),   "COMOX SUSHI"),
        ("florist",    (42, 62, 44),  (255, 236, 178), (236, 98, 142),  "HARO FLOWERS"),
        ("bookshop",   (56, 36, 24),  (255, 220, 142), (124, 178, 122), "BARCLAY BOOKS"),
    ]

    for idx, (kind, bg, hi, acc, label) in enumerate(themes):
        col, row = idx % 4, idx // 4
        x0, y0 = col * cw, row * ch
        x1, y1 = x0 + cw, y0 + ch

        for dy in range(0, ch, 4):
            t = dy / ch
            mul = 1.25 - 0.52 * t if t < 0.72 else 0.46
            c = tuple(min(255, max(10, int(v * mul))) for v in bg)
            draw.rectangle([x0, y0 + dy, x1, y0 + dy + 4], fill=c)

        draw.rectangle([x0 + 20, y0 + 12, x1 - 20, y0 + 40], fill=hi)

        if kind in ("brewpub", "sportsbar", "oysterbar", "jazzclub"):
            # Copper brew tanks / glowing sports screens + illuminated bar tap wall
            for bx in (86, 386, 686):
                draw.rectangle([x0 + bx, y0 + 82, x0 + bx + 250, y0 + 230], fill=(16, 22, 32), outline=acc, width=6)
                draw.rectangle([x0 + bx + 16, y0 + 98, x0 + bx + 234, y0 + 214], fill=tuple(min(255, int(v * 0.75)) for v in hi))
            # Tap handles & bar counter
            draw.rectangle([x0 + 24, y0 + 340, x1 - 24, y0 + 496], fill=(32, 22, 18))
            draw.rectangle([x0 + 24, y0 + 336, x1 - 24, y0 + 356], fill=acc)
            for tx in range(x0 + 90, x1 - 90, 56):
                draw.rectangle([tx, y0 + 278, tx + 14, y0 + 336], fill=hi)
        elif kind in ("gallerymod", "marina", "yachtcafe", "espresso"):
            # Bright architectural wall frames, hanging globe pendants & clean counter
            for gx in (76, 388, 700):
                draw.rectangle([x0 + gx, y0 + 96, x0 + gx + 248, y0 + 318], fill=hi, outline=(36, 40, 44), width=6)
                draw.rectangle([x0 + gx + 28, y0 + 124, x0 + gx + 220, y0 + 290], fill=acc)
            draw.rectangle([x0 + 24, y0 + 372, x1 - 24, y0 + 496], fill=(42, 46, 52))
            draw.rectangle([x0 + 24, y0 + 368, x1 - 24, y0 + 382], fill=hi)
        elif kind in ("clublib", "wineroom", "chambers", "theatrebar"):
            # Rich wood-paneled wine racks / library shelves + warm brass sconce globes
            for sy in (152, 222, 292):
                draw.rectangle([x0 + 44, y0 + sy, x1 - 44, y0 + sy + 12], fill=(28, 16, 12))
                for wx in range(x0 + 62, x1 - 74, 30):
                    wc = acc if ((wx // 30) % 3 == 0) else hi
                    draw.rectangle([wx, y0 + sy - 42, wx + 18, y0 + sy - 2], fill=tuple(max(22, int(v * 0.85)) for v in wc))
            for lx in (176, 512, 848):
                draw.ellipse([x0 + lx - 36, y0 + 78, x0 + lx + 36, y0 + 132], fill=hi)
            draw.rectangle([x0 + 24, y0 + 366, x1 - 24, y0 + 496], fill=(34, 18, 14))
        else:
            # West End Village Florist / Sushi Bar / Bakery / Bookshop — cozy colorful shelves & warm lantern globes
            for lx in (168, 400, 624, 856):
                draw.ellipse([x0 + lx - 38, y0 + 74, x0 + lx + 38, y0 + 148], fill=acc if kind == "sushi" else hi, outline=hi, width=4)
            for sy in (224, 300, 376):
                draw.rectangle([x0 + 40, y0 + sy, x1 - 40, y0 + sy + 12], fill=(44, 28, 20))
                bx = x0 + 54
                while bx < x1 - 66:
                    bw = rng.randint(18, 42)
                    bh = rng.randint(34, 58)
                    bc = random.Random(idx * 100 + bx).choice([hi, acc, (238, 178, 72), (108, 188, 118)])
                    draw.rectangle([bx, y0 + sy - bh, bx + bw, y0 + sy - 2], fill=bc)
                    bx += bw + rng.randint(6, 16)
            draw.rectangle([x0 + 24, y0 + 410, x1 - 24, y0 + 496], fill=(44, 28, 20))

        bb = draw.textbbox((0, 0), label, font=f_sub if kind not in ("brewpub", "sportsbar") else f_sign)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        px0 = x0 + (cw - tw) // 2 - 20
        py0 = y0 + 50
        draw.rectangle([px0, py0, px0 + tw + 40, py0 + th + 16], fill=(18, 20, 24), outline=acc, width=3)
        draw.text((px0 + 20, py0 + 6), label, font=f_sub if kind not in ("brewpub", "sportsbar") else f_sign, fill=hi)

        draw.rectangle([x0, y0, x1 - 1, y1 - 1], outline=(16, 16, 18), width=12)

    out_png.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_png, optimize=True)


ROUND3_SIGNS = [
    # 0..7: Stadium District & Marinaside Seawall
    ("MARINASIDE CAFE",  (16, 36, 44), (248, 248, 252), (68, 214, 224)),
    ("STADIUM BREWPUB",  (36, 18, 14), (255, 218, 122), (72, 218, 230)),
    ("BEATTY ST LOFT",   (24, 24, 28), (250, 242, 224), (218, 152, 68)),
    ("SEAWALL MARKET",   (18, 42, 36), (252, 246, 228), (112, 212, 186)),
    ("CAMBIE TAPROOM",   (42, 16, 16), (255, 224, 142), (232, 142, 58)),
    ("DRAKE BISTRO",     (32, 22, 20), (255, 232, 186), (216, 158, 78)),
    ("CREEK OYSTER",     (18, 30, 44), (246, 244, 232), (88, 206, 226)),
    ("ARENA SPORTS BAR", (20, 24, 46), (92, 236, 252),  (255, 168, 62)),
    # 8..15: Midtown Tech, Design & Theatre Row
    ("HORNBY GALLERY",   (24, 26, 30), (252, 252, 255), (146, 204, 232)),
    ("HOWE ESPRESSO",    (32, 22, 16), (255, 232, 182), (218, 154, 72)),
    ("SMITHE THEATRE",   (46, 14, 22), (255, 224, 118), (238, 86, 74)),
    ("MIDTOWN COFFEE",   (26, 28, 32), (252, 242, 218), (212, 168, 88)),
    ("NELSON LOUNGE",    (22, 20, 34), (255, 222, 142), (104, 208, 242)),
    ("DUNSMUIR STUDIO",  (24, 30, 36), (246, 248, 252), (168, 198, 224)),
    ("PACIFIC PLAZA",    (20, 26, 34), (250, 246, 236), (192, 174, 126)),
    ("ORPHEUM BISTRO",   (44, 18, 18), (255, 228, 164), (226, 158, 72)),
    # 16..23: Coal Harbour & W Pender Heritage/Waterfront
    ("PENDER EXCHANGE",  (20, 32, 28), (255, 236, 178), (94, 188, 154)),
    ("COAL HARBOUR",     (16, 36, 42), (244, 250, 252), (76, 198, 178)),
    ("THURLOW BISTRO",   (36, 22, 18), (255, 232, 182), (216, 164, 82)),
    ("BUTE WINE ROOM",   (46, 16, 22), (255, 228, 176), (214, 156, 86)),
    ("HARBOUR CLUB",     (18, 28, 32), (252, 234, 176), (88, 178, 148)),
    ("CORDOVA ROASTERY", (32, 20, 14), (255, 224, 148), (208, 142, 66)),
    ("PACIFIC CHAMBERS", (24, 28, 26), (248, 240, 216), (186, 162, 102)),
    ("WATERFRONT GRILL", (18, 34, 44), (252, 242, 214), (108, 204, 228)),
    # 24..31: West End Village Lanes (Barclay, Haro, Comox, Pendrell)
    ("WEST END BAKERY",  (48, 26, 18), (255, 234, 182), (232, 156, 76)),
    ("BARCLAY BOOKS",    (22, 38, 28), (255, 238, 194), (138, 198, 142)),
    ("COMOX SUSHI",      (56, 18, 16), (255, 236, 186), (238, 98, 72)),
    ("HARO FLOWERS",     (24, 44, 30), (255, 240, 196), (238, 128, 168)),
    ("PENDRELL CAFE",    (38, 24, 18), (255, 232, 178), (218, 152, 74)),
    ("VILLAGE GROCER",   (26, 42, 26), (252, 244, 212), (178, 208, 118)),
    ("CEDAR & TEA",      (36, 28, 20), (255, 236, 188), (198, 152, 84)),
    ("VILLAGE PUB",      (44, 18, 16), (255, 224, 142), (222, 158, 68)),
]


def build_round3_sign_atlas(out_png: Path) -> None:
    """Build 2048x2048 (4x8 = 32 brand-new Round 3 district signs, CAD $0)."""
    W, H = 2048, 2048
    cw, ch = 512, 256
    img = Image.new("RGB", (W, H), (16, 16, 20))
    draw = ImageDraw.Draw(img)
    f_big = ck._load_font(44, True)
    f_med = ck._load_font(36, True)

    for idx, (text, bg, fg, border) in enumerate(ROUND3_SIGNS):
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


ROUND3_ARCHETYPES: dict[str, dict] = {
    "stadium_marina": {
        "label": "Stadium District & Marinaside Seawall",
        "streets": {"Beatty St", "Cambie St", "Pacific Boulevard", "Marinaside Crescent", "Hamilton St", "Drake St", "Pacific St"},
        "filter_fn": lambda x, y, st: True,
        "bay_pitch_m": 4.8,
        "ground_h_m": 4.30,
        "podium_floors": 2,
        "masonry_role": "Brick4K",
        "accent_role": "BridgeConcrete",
        "metal_role": "CastIron",
        "pergola_role": "CastIron",
        "canopy_role": "CanopyGlass",
        "canopy_depth_m": 1.50,
        "canopy_slope_m": 0.08,
        "glow_role": "WarmGlow",
        "accent_bar_role": "StadiumTealGlow",
        "interior_tiles": [0, 1, 2, 3],
        "sign_tiles": [0, 1, 2, 3, 4, 5, 6, 7],
        "blade_style": "modern_blade",
        "louver_pergola": True,
        "neon_accent_bar": True,
        "string_lights": True,
        "patio_heaters": True,
        "planters": True,
        "bistro_tables": True,
        "patio_umbrellas": False,
        "neon_trim": False,
        "light_rgb": [0.76, 0.92, 1.00],
        "light_intensity": 17000.0,
    },
    "midtown_theatre": {
        "label": "Midtown Tech, Design & Theatre Row",
        "streets": {"Howe St", "Hornby St", "Smithe St", "Dunsmuir St", "Nelson St"},
        "filter_fn": lambda x, y, st: (st != "Nelson St" or x >= -420.0),
        "bay_pitch_m": 5.0,
        "ground_h_m": 4.45,
        "podium_floors": 2,
        "masonry_role": "Limestone",
        "accent_role": "BridgeConcrete",
        "metal_role": "BrushedSteel",
        "portal_role": "BrushedSteel",
        "sconce_role": "MidtownAmberGlow",
        "pergola_role": "BrushedSteel",
        "canopy_role": "CanopyDarkSteel",
        "canopy_depth_m": 1.45,
        "canopy_slope_m": 0.06,
        "glow_role": "MidtownAmberGlow",
        "accent_bar_role": "MidtownAmberGlow",
        "interior_tiles": [4, 5, 6, 7],
        "sign_tiles": [8, 9, 10, 11, 12, 13, 14, 15],
        "blade_style": "modern_blade",
        "grand_portal": True,
        "louver_pergola": True,
        "neon_accent_bar": True,
        "string_lights": False,
        "patio_heaters": False,
        "planters": True,
        "bistro_tables": False,
        "neon_trim": False,
        "light_rgb": [1.00, 0.84, 0.56],
        "light_intensity": 16500.0,
    },
    "coal_pender": {
        "label": "Coal Harbour & W Pender Heritage",
        "streets": {"W Pender St", "W Cordova St", "Thurlow St", "Bute St"},
        "filter_fn": lambda x, y, st: (
            st == "W Pender St"
            or (st == "W Cordova St" and x < 630.0)
            or (st in ("Thurlow St", "Bute St") and y <= -780.0)
        ),
        "bay_pitch_m": 5.1,
        "ground_h_m": 4.60,
        "podium_floors": 2,
        "masonry_role": "Sandstone",
        "accent_role": "Limestone",
        "metal_role": "CopperPatina",
        "portal_role": "ArtDecoBronze",
        "sconce_role": "ChampagneGlow",
        "pediment_cap_role": "CopperPatina",
        "canopy_role": "CanopyTeal",
        "canopy_depth_m": 1.40,
        "canopy_slope_m": 0.14,
        "glow_role": "ChampagneGlow",
        "interior_tiles": [8, 9, 10, 11],
        "sign_tiles": [16, 17, 18, 19, 20, 21, 22, 23],
        "blade_style": "hanging_iron",
        "grand_portal": True,
        "corner_pediment": True,
        "arch_hoods": True,
        "string_lights": False,
        "patio_heaters": False,
        "planters": True,
        "bistro_tables": False,
        "neon_trim": False,
        "light_rgb": [0.96, 0.90, 0.72],
        "light_intensity": 17000.0,
    },
    "westend_village": {
        "label": "West End Village Lanes",
        "streets": {"Barclay St", "Haro St", "Comox St", "Pendrell St"},
        "filter_fn": lambda x, y, st: True,
        "bay_pitch_m": 4.6,
        "ground_h_m": 3.90,
        "podium_floors": 1,
        "masonry_role": "Brick4K",
        "accent_role": "Limestone",
        "metal_role": "CastIron",
        "canopy_role": "CanopySage",
        "canopy_depth_m": 1.32,
        "canopy_slope_m": 0.32,
        "glow_role": "WarmGlow",
        "interior_tiles": [12, 13, 14, 15],
        "sign_tiles": [24, 25, 26, 27, 28, 29, 30, 31],
        "blade_style": "hanging_iron",
        "flower_stalls": True,
        "string_lights": True,
        "patio_heaters": False,
        "planters": True,
        "bistro_tables": True,
        "patio_umbrellas": False,
        "neon_trim": False,
        "light_rgb": [1.00, 0.78, 0.46],
        "light_intensity": 14500.0,
    },
}


def main() -> None:
    build_round3_interior_atlas(HERE / "T_CorridorInteriorR3.png")
    build_round3_sign_atlas(HERE / "T_CorridorSignsR3.png")

    out_json = HERE / "corridors38.json"
    res = ck.generate_corridors(
        archetype_keys=["stadium_marina", "midtown_theatre", "coal_pender", "westend_village"],
        out_json=out_json,
        interior_atlas_png=None,
        sign_atlas_png=None,
        seed=3801,
        exclude_json_paths=[
            HERE / "corridors34.json",
            HERE / "corridors35.json",
            HERE / "corridors37.json",
        ],
        custom_archetypes=ROUND3_ARCHETYPES,
        interior_role="InteriorR3",
        sign_role="SignsR3",
    )

    # Merge Round 1 + Round 2 + Round 3 storefront bounce lights into Content/Yaletown/Data/corridor_lights.json
    c34 = json.loads((HERE / "corridors34.json").read_text(encoding="utf8"))
    c35 = json.loads((HERE / "corridors35.json").read_text(encoding="utf8"))
    c37 = json.loads((HERE / "corridors37.json").read_text(encoding="utf8"))
    all_lights = c34.get("lights", []) + c35.get("lights", []) + c37.get("lights", []) + res["lights"]
    # Shared file has one writer that always merges every round.
    from corridor_lights import write_corridor_lights
    write_corridor_lights()

    print(
        f"CORRIDORS38_OK walls={res['wall_counts']} chunks={res['total_chunks']} "
        f"tris={res['total_tris']} r3_lights={len(res['lights'])} combined_lights={len(all_lights)}"
    )


if __name__ == "__main__":
    main()
