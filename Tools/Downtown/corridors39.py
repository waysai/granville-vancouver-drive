"""Drive39 Round 4 Corridor Kit Variety — West End Residential Charm & Full Peninsula Completion:
  1. West End Edwardian Heritage & Garden Courtyards (Harwood St, Burnaby St, Nelson St West)
     - 4K brick & terracotta canopies, carved stone porch gate pillars with glowing carriage lanterns,
       continuous stone-bordered evergreen garden hedges & warm residential foyer interiors
  2. Mid-Century Modern West End High-Rise Lobbies (Cardero St, Nicola St, Broughton St, Jervis St)
     - Terrazzo cream & Mid-Century teal accents, signature 1960s perforated breeze-block screen piers,
       cantilevered porte-cochere lobby canopies, indoor palm foyers & brass apartment nameplates
  3. Stanley Park Edge & Lost Lagoon Leafy Lanes (Bidwell St, Gilford St, Chilco St, W Alberni/Robson)
     - Cedar timber & sandstone garden trellises, sage awnings, porch lantern pillars, flower stalls & bistro tables
  4. Coal Harbour Quays & Railtown Studio Edge (Coal Harbour Quay, Bayshore Dr, Canada Pl, Alexander, Columbia, E Cordova/Hastings, Helmcken outer)
     - Sleek glass-and-steel marina pergolas, copper-patina heritage trim & Railtown brick design lofts

Generates brand-new 4096x2048 T_CorridorInteriorR4.png (16 new themes -> 64 total!) &
2048x2048 T_CorridorSignsR4.png (32 new signs -> 128 total!), deduplicated cleanly against Rounds 1-3,
and merges all storefront bounce light anchors into `Content/Yaletown/Data/corridor_lights.json`.

Run from project root:
    uv run --no-project --with scipy --with numpy --with pillow python Tools/Downtown/corridors39.py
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


def build_round4_interior_atlas(out_png: Path) -> None:
    """Build 4096x2048 (4x4 = 16 brand-new Round 4 residential & waterfront interior themes, CAD $0)."""
    W, H = 4096, 2048
    cw, ch = 1024, 512
    img = Image.new("RGB", (W, H), (14, 15, 18))
    draw = ImageDraw.Draw(img)
    rng = random.Random(3901)
    f_sub = ck._load_font(24, False)

    themes = [
        # Row 0: West End Edwardian Heritage Apartment Foyers & Cozy Parlours
        ("edwardian_foyer", (54, 30, 22),  (255, 214, 134), (196, 132, 62),  "HERITAGE FOYER"),
        ("parlour",         (48, 28, 24),  (255, 204, 118), (168, 86, 52),   "WARM PARLOUR"),
        ("stairhall",       (58, 36, 24),  (255, 224, 148), (186, 146, 78),  "MANOR HALL"),
        ("conservatory",    (38, 48, 36),  (252, 232, 168), (88, 168, 102),  "GARDEN LOUNGE"),
        # Row 1: Mid-Century Modern 1960s West End Tower Lobbies
        ("mcm_lobby",       (78, 74, 66),  (255, 238, 194), (62, 174, 178),  "TERRACE LOBBY"),
        ("mcm_palm",        (68, 72, 68),  (248, 240, 214), (72, 168, 114),  "PALM FOYER"),
        ("mcm_terrazzo",    (84, 76, 68),  (255, 228, 168), (218, 128, 72),  "WEST END ARMS"),
        ("mcm_mail",        (62, 58, 52),  (252, 224, 156), (196, 162, 86),  "RESIDENCE"),
        # Row 2: Stanley Park Edge & Lost Lagoon Leafy Cafes/Lodges
        ("lagoon_cafe",     (64, 44, 28),  (255, 216, 132), (104, 178, 118), "LAGOON CAFE"),
        ("park_lodge",      (56, 36, 24),  (255, 208, 118), (186, 116, 54),  "CEDAR LODGE"),
        ("garden_tea",      (46, 58, 44),  (255, 234, 176), (224, 148, 102), "GARDEN TEA"),
        ("trail_bike",      (42, 52, 56),  (246, 242, 222), (228, 142, 58),  "PARKWAY CYCLES"),
        # Row 3: Coal Harbour Quays & Railtown Design Lofts
        ("yacht_gallery",   (30, 48, 58),  (238, 246, 255), (84, 198, 218),  "QUAY GALLERY"),
        ("marina_lounge",   (36, 46, 56),  (255, 226, 162), (96, 188, 176),  "BAYSHORE CLUB"),
        ("railtown_loft",   (58, 30, 22),  (255, 206, 118), (218, 134, 58),  "RAILTOWN LOFT"),
        ("studio_roast",    (48, 34, 28),  (255, 218, 142), (178, 122, 68),  "COLUMBIA ROAST"),
    ]

    for idx, (kind, bg, hi, acc, label) in enumerate(themes):
        col, row = idx % 4, idx // 4
        x0, y0 = col * cw, row * ch
        x1, y1 = x0 + cw, y0 + ch

        for dy in range(0, ch, 4):
            t = dy / ch
            mul = 1.22 - 0.50 * t if t < 0.74 else 0.48
            c = tuple(min(255, max(10, int(v * mul))) for v in bg)
            draw.rectangle([x0, y0 + dy, x1, y0 + dy + 4], fill=c)

        draw.rectangle([x0 + 24, y0 + 14, x1 - 24, y0 + 38], fill=hi)

        if kind.startswith("edwardian") or kind in ("parlour", "stairhall", "conservatory"):
            # Warm wood wainscoting, arched parlor doorway, glowing floor lamps & framed oil paintings
            for px in (96, 392, 688):
                draw.rectangle([x0 + px, y0 + 96, x0 + px + 240, y0 + 286], fill=(38, 24, 18), outline=acc, width=6)
                draw.rectangle([x0 + px + 18, y0 + 114, x0 + px + 222, y0 + 268], fill=tuple(min(255, int(v * 0.72)) for v in hi))
            # Cozy warm table lamps + dark walnut wainscoting
            draw.rectangle([x0 + 24, y0 + 332, x1 - 24, y0 + 496], fill=(36, 22, 16))
            draw.rectangle([x0 + 24, y0 + 328, x1 - 24, y0 + 344], fill=acc)
            for lx in (216, 512, 808):
                draw.ellipse([x0 + lx - 44, y0 + 256, x0 + lx + 44, y0 + 320], fill=hi)
        elif kind.startswith("mcm_"):
            # Mid-Century Modern terrazzo panels, brass globe sputnik lights, mid-century sofa & indoor palm fronds!
            for tx in range(x0 + 52, x1 - 40, 148):
                draw.rectangle([tx, y0 + 56, tx + 22, y0 + 492], fill=acc)
            for lx in (210, 512, 814):
                draw.line([x0 + lx, y0 + 18, x0 + lx, y0 + 124], fill=(42, 38, 34), width=5)
                draw.ellipse([x0 + lx - 38, y0 + 112, x0 + lx + 38, y0 + 168], fill=hi)
            # Potted mid-century indoor palms/ferns on left & right + low lounge bench
            for px in (132, 892):
                draw.rectangle([x0 + px - 36, y0 + 340, x0 + px + 36, y0 + 476], fill=(224, 218, 206))
                draw.ellipse([x0 + px - 64, y0 + 220, x0 + px + 64, y0 + 350], fill=(46, 128, 74))
            draw.rectangle([x0 + 260, y0 + 356, x1 - 260, y0 + 446], fill=acc)
            draw.rectangle([x0 + 260, y0 + 446, x1 - 260, y0 + 492], fill=(48, 44, 40))
        elif kind in ("lagoon_cafe", "park_lodge", "garden_tea", "trail_bike"):
            # Warm timber beams, glowing Edison lanterns & cozy cafe/garden windows
            for sx in range(x0 + 36, x1 - 36, 48):
                draw.rectangle([sx, y0 + 44, sx + 18, y0 + 340], fill=tuple(max(18, int(v * 0.8)) for v in bg))
            for lx in (176, 400, 624, 848):
                draw.ellipse([x0 + lx - 34, y0 + 96, x0 + lx + 34, y0 + 154], fill=hi)
            draw.rectangle([x0 + 54, y0 + 244, x1 - 54, y0 + 364], fill=tuple(min(255, int(v * 0.85)) for v in hi), outline=acc, width=6)
            draw.rectangle([x0 + 24, y0 + 364, x1 - 24, y0 + 496], fill=(42, 28, 20))
        else:
            # Coal Harbour Yacht Galleries & Railtown Brick Lofts
            for gx in (76, 386, 696):
                draw.rectangle([x0 + gx, y0 + 86, x0 + gx + 252, y0 + 332], fill=hi, outline=acc, width=6)
                draw.rectangle([x0 + gx + 26, y0 + 114, x0 + gx + 226, y0 + 304], fill=bg)
                draw.ellipse([x0 + gx + 76, y0 + 152, x0 + gx + 176, y0 + 252], fill=acc)
            draw.rectangle([x0 + 24, y0 + 372, x1 - 24, y0 + 496], fill=(32, 34, 38))

        bb = draw.textbbox((0, 0), label, font=f_sub)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        px0 = x0 + (cw - tw) // 2 - 18
        py0 = y0 + 48
        draw.rectangle([px0, py0, px0 + tw + 36, py0 + th + 14], fill=(22, 20, 18), outline=acc, width=3)
        draw.text((px0 + 18, py0 + 6), label, font=f_sub, fill=hi)
        draw.rectangle([x0, y0, x1 - 1, y1 - 1], outline=(16, 16, 18), width=12)

    out_png.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_png, optimize=True)


ROUND4_SIGNS = [
    # 0..7: West End Edwardian Heritage Apartments
    ("THE SYLVIA",       (44, 18, 16), (255, 232, 174), (218, 162, 74)),
    ("HARWOOD COURT",    (32, 20, 16), (255, 234, 182), (206, 152, 72)),
    ("BURNABY MANOR",    (22, 34, 24), (255, 236, 188), (198, 162, 82)),
    ("NELSON HOUSE",     (38, 18, 20), (255, 228, 172), (212, 156, 76)),
    ("MOLE HILL COURT",  (28, 32, 22), (252, 238, 192), (186, 158, 86)),
    ("ENGLISH BAY ARMS", (20, 34, 42), (250, 240, 204), (192, 164, 92)),
    ("THE PARKVIEW",     (24, 38, 28), (255, 238, 186), (178, 196, 128)),
    ("WEST END MANOR",   (42, 22, 18), (255, 230, 176), (214, 154, 72)),
    # 8..15: Mid-Century Modern West End High-Rises
    ("THE CARDERO",      (22, 36, 38), (252, 246, 226), (92, 196, 198)),
    ("NICOLA TOWERS",    (28, 30, 32), (252, 242, 214), (214, 168, 88)),
    ("BROUGHTON PLAZA",  (24, 34, 36), (248, 244, 228), (112, 198, 184)),
    ("JERVIS TERRACE",   (36, 26, 22), (255, 236, 192), (222, 146, 82)),
    ("PACIFIC VISTA",    (20, 34, 44), (246, 248, 252), (118, 202, 224)),
    ("OCEANVIEW ARMS",   (22, 38, 42), (252, 244, 218), (104, 198, 192)),
    ("THE BELVEDERE",    (30, 26, 24), (255, 236, 184), (208, 172, 92)),
    ("COASTLINE TOWER",  (20, 30, 38), (244, 246, 250), (146, 196, 222)),
    # 16..23: Stanley Park Edge & Lost Lagoon Leafy Lanes
    ("LAGOON CAFE",      (22, 40, 30), (255, 238, 192), (132, 198, 138)),
    ("GILFORD GARDENS",  (28, 42, 28), (252, 240, 196), (168, 206, 134)),
    ("BIDWELL BISTRO",   (42, 24, 18), (255, 232, 178), (224, 152, 74)),
    ("CHILCO TERRACE",   (24, 38, 32), (252, 242, 204), (142, 196, 152)),
    ("PARKWAY BOOKS",    (32, 24, 18), (255, 234, 182), (204, 156, 78)),
    ("CEDAR LODGE",      (44, 24, 16), (255, 228, 168), (214, 144, 68)),
    ("STANLEY GATE",     (18, 36, 26), (255, 236, 182), (156, 198, 136)),
    ("FOREST EDGE CAFE", (26, 38, 24), (252, 240, 192), (186, 176, 98)),
    # 24..31: Coal Harbour Quays & Railtown Studios
    ("BAYSHORE MARINA",  (16, 34, 46), (246, 250, 255), (88, 206, 228)),
    ("RAILTOWN CAFE",    (42, 20, 16), (255, 228, 164), (222, 146, 66)),
    ("ALEXANDER LOFT",   (28, 24, 22), (250, 242, 222), (206, 158, 86)),
    ("COLUMBIA DESIGN",  (24, 28, 34), (248, 248, 252), (148, 196, 226)),
    ("QUAYSIDE GALLERY", (18, 36, 40), (246, 248, 250), (96, 204, 196)),
    ("HARBOUR TERRACE",  (20, 32, 42), (252, 242, 212), (118, 198, 222)),
    ("SEAWALL YACHTS",   (16, 30, 44), (244, 248, 255), (104, 212, 236)),
    ("PORTLAND STUDIOS", (36, 22, 18), (255, 230, 176), (214, 148, 72)),
]


def build_round4_sign_atlas(out_png: Path) -> None:
    """Build 2048x2048 (4x8 = 32 brand-new Round 4 residential/parkside/marina signs, CAD $0)."""
    W, H = 2048, 2048
    cw, ch = 512, 256
    img = Image.new("RGB", (W, H), (16, 16, 20))
    draw = ImageDraw.Draw(img)
    f_big = ck._load_font(44, True)
    f_med = ck._load_font(36, True)

    for idx, (text, bg, fg, border) in enumerate(ROUND4_SIGNS):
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


ROUND4_ARCHETYPES: dict[str, dict] = {
    "westend_edwardian": {
        "label": "West End Edwardian Heritage & Garden Courtyards",
        "streets": {"Harwood St", "Burnaby St", "Nelson St"},
        "filter_fn": lambda x, y, st: (st != "Nelson St" or x < -420.0),
        "bay_pitch_m": 4.8,
        "ground_h_m": 4.05,
        "podium_floors": 1,
        "masonry_role": "Brick4K",
        "accent_role": "Sandstone",
        "metal_role": "ArtDecoBronze",
        "portal_role": "Sandstone",
        "sconce_role": "PorchGlow",
        "canopy_role": "CanopyTerracotta",
        "canopy_depth_m": 1.35,
        "canopy_slope_m": 0.30,
        "glow_role": "PorchGlow",
        "interior_tiles": [0, 1, 2, 3],
        "sign_tiles": [0, 1, 2, 3, 4, 5, 6, 7],
        "blade_style": "hanging_iron",
        "grand_portal": True,
        "porch_pillars": True,
        "garden_hedges": True,
        "arch_hoods": True,
        "string_lights": False,
        "patio_heaters": False,
        "planters": False,
        "neon_trim": False,
        "light_rgb": [1.00, 0.78, 0.44],
        "light_intensity": 13500.0,
    },
    "westend_midcentury": {
        "label": "Mid-Century Modern West End High-Rise Lobbies",
        "streets": {"Cardero St", "Nicola St", "Broughton St", "Jervis St"},
        "filter_fn": lambda x, y, st: True,
        "bay_pitch_m": 5.0,
        "ground_h_m": 4.15,
        "podium_floors": 1,
        "masonry_role": "TerrazzoCream",
        "accent_role": "Limestone",
        "metal_role": "MidCenturyTeal",
        "portal_role": "ChampagneBrass",
        "sconce_role": "ChampagneGlow",
        "breeze_role": "TerrazzoCream",
        "canopy_role": "CanopyDarkSteel",
        "canopy_depth_m": 1.55,
        "canopy_slope_m": 0.04,
        "glow_role": "ChampagneGlow",
        "interior_tiles": [4, 5, 6, 7],
        "sign_tiles": [8, 9, 10, 11, 12, 13, 14, 15],
        "blade_style": "modern_blade",
        "grand_portal": True,
        "breeze_blocks": True,
        "garden_hedges": True,
        "string_lights": False,
        "patio_heaters": False,
        "planters": False,
        "neon_trim": False,
        "light_rgb": [0.98, 0.90, 0.72],
        "light_intensity": 14000.0,
    },
    "stanley_edge": {
        "label": "Stanley Park Edge & Lost Lagoon Leafy Lanes",
        "streets": {"Bidwell St", "Gilford St", "Chilco St", "Alberni St", "Robson St"},
        "filter_fn": lambda x, y, st: (
            st in ("Bidwell St", "Gilford St", "Chilco St")
            or (st in ("Alberni St", "Robson St") and x < -980.0)
        ),
        "bay_pitch_m": 4.6,
        "ground_h_m": 3.95,
        "podium_floors": 1,
        "masonry_role": "CedarTimber",
        "accent_role": "Sandstone",
        "metal_role": "CastIron",
        "canopy_role": "CanopySage",
        "canopy_depth_m": 1.40,
        "canopy_slope_m": 0.26,
        "glow_role": "PorchGlow",
        "interior_tiles": [8, 9, 10, 11],
        "sign_tiles": [16, 17, 18, 19, 20, 21, 22, 23],
        "blade_style": "hanging_iron",
        "porch_pillars": True,
        "flower_stalls": True,
        "string_lights": True,
        "patio_heaters": False,
        "planters": True,
        "bistro_tables": True,
        "neon_trim": False,
        "light_rgb": [1.00, 0.82, 0.48],
        "light_intensity": 14500.0,
    },
    "coal_railtown": {
        "label": "Coal Harbour Quays & Railtown Studios",
        "streets": {
            "Coal Harbour Quay", "Bayshore Drive", "Canada Place",
            "Alexander St", "Columbia St", "E Cordova St", "E Hastings St",
            "Helmcken St", "Bute St", "Thurlow St", "Eveleigh St",
        },
        "filter_fn": lambda x, y, st: True,
        "bay_pitch_m": 4.9,
        "ground_h_m": 4.30,
        "podium_floors": 2,
        "masonry_role": "Brick4K",
        "accent_role": "BridgeConcrete",
        "metal_role": "CopperPatina",
        "pergola_role": "CastIron",
        "canopy_role": "CanopyGlass",
        "canopy_depth_m": 1.45,
        "canopy_slope_m": 0.08,
        "glow_role": "WarmGlow",
        "interior_tiles": [12, 13, 14, 15],
        "sign_tiles": [24, 25, 26, 27, 28, 29, 30, 31],
        "blade_style": "modern_blade",
        "louver_pergola": True,
        "string_lights": True,
        "patio_heaters": False,
        "planters": True,
        "bistro_tables": True,
        "neon_trim": False,
        "light_rgb": [0.92, 0.90, 0.80],
        "light_intensity": 15500.0,
    },
}


def main() -> None:
    build_round4_interior_atlas(HERE / "T_CorridorInteriorR4.png")
    build_round4_sign_atlas(HERE / "T_CorridorSignsR4.png")

    out_json = HERE / "corridors39.json"
    res = ck.generate_corridors(
        archetype_keys=["westend_edwardian", "westend_midcentury", "stanley_edge", "coal_railtown"],
        out_json=out_json,
        interior_atlas_png=None,
        sign_atlas_png=None,
        seed=3901,
        exclude_json_paths=[
            HERE / "corridors34.json",
            HERE / "corridors35.json",
            HERE / "corridors37.json",
            HERE / "corridors38.json",
        ],
        custom_archetypes=ROUND4_ARCHETYPES,
        interior_role="InteriorR4",
        sign_role="SignsR4",
    )

    # Merge Round 1 + Round 2 + Round 3 + Round 4 bounce lights into Content/Yaletown/Data/corridor_lights.json
    all_lights = []
    for fn in ("corridors34.json", "corridors35.json", "corridors37.json", "corridors38.json"):
        all_lights.extend(json.loads((HERE / fn).read_text(encoding="utf8")).get("lights", []))
    all_lights.extend(res["lights"])
    # Shared file has one writer that always merges every round.
    from corridor_lights import write_corridor_lights
    write_corridor_lights()

    print(
        f"CORRIDORS39_OK walls={res['wall_counts']} chunks={res['total_chunks']} "
        f"tris={res['total_tris']} r4_lights={len(res['lights'])} combined_lights={len(all_lights)}"
    )


if __name__ == "__main__":
    main()
