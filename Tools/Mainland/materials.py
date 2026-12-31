"""Original room and sign material atlas. No photograph pixels or extracted textures.

Atlas layout: 4096 x 2048 RGB (8 x 4 grid of 512 x 512 cells).
- Rows 0..2 (24 cells, tiles 0..23):
  - 0..15: 16 distinct warm interior variation tiles (lofts, galleries, wine bars, dining, boutiques, studios).
  - 16..23: 8 distinct cool/dim evening interior tiles with varied blind drops and subtle accents.
- Row 3 (bottom 512 px, y = 1536..2048): 8 cols x 4 rows = 32 heritage plaques (512 x 128 px each)
  with strict visual-bbox centering and symmetric left/right padding (>= 60 px each side).
"""
import math, random
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

root = Path(__file__).resolve().parent
font_path = Path.home() / 'Epic Games/UE_5.9/Engine/Content/Slate/Fonts/Roboto-Medium.ttf'
sheet = Image.new('RGB', (4096, 2048), '#0c151c')


def _scale(c, k):
    return tuple(max(0, min(255, int(v * k))) for v in c)


def draw_room(idx):
    r = random.Random(160 + idx * 17)
    buf = Image.new('RGB', (512, 512), '#0c151c')
    d = ImageDraw.Draw(buf)

    def rect(x, y, X, Y, c):
        d.rectangle((x, y, X, Y), fill=c)

    warm_tints = [
        (178, 118, 68),   # 0: warm amber loft
        (150, 108, 76),   # 1: honey oak studio
        (158, 152, 136),  # 2: gallery cream
        (206, 148, 86),   # 3: golden bistro
        (174, 106, 56),   # 4: burnt terracotta wine bar
        (138, 104, 96),   # 5: muted rose-walnut salon
        (182, 140, 84),   # 6: warm brass dining
        (164, 128, 86),   # 7: sunlit parchment boutique
        (192, 122, 64),   # 8: copper pub glow
        (146, 122, 92),   # 9: warm linen lounge
        (168, 112, 74),   # 10: heritage brick loft
        (196, 156, 102),  # 11: bright cream showroom
        (156, 98, 62),    # 12: deep amber bar
        (172, 138, 104),  # 13: soft oak cafe
        (142, 118, 88),   # 14: library walnut
        (186, 134, 78),   # 15: warm pendant atelier
    ]
    cool_tints = [
        (39, 57, 71),     # 16: dusk slate
        (25, 41, 60),     # 17: deep navy
        (37, 51, 55),     # 18: charcoal teal
        (24, 37, 51),     # 19: midnight office
        (44, 52, 62),     # 20: cool twilight loft
        (32, 46, 58),     # 21: dark studio
        (48, 46, 56),     # 22: muted plum dusk
        (30, 42, 48),     # 23: shadowed pine-slate
    ]

    is_warm = idx < 16
    tint = warm_tints[idx] if is_warm else cool_tints[idx - 16]
    peak_y = 170 + (idx * 23) % 75
    spread = 145 + (idx * 19) % 45

    # Vertical ambient wall wash
    for y in range(512):
        k = 0.34 + 0.66 * math.exp(-((y - peak_y) / spread) ** 2)
        rect(0, y, 512, y, _scale(tint, k))

    # Deep perspective side jambs
    jamb_w = 52 + (idx % 3) * 14
    for side in (0, 1):
        a, b = (512, 512 - jamb_w) if side else (0, jamb_w)
        d.polygon([(a, 0), (b, 82), (b, 446), (a, 512)], fill=_scale(tint, 0.40))

    # Subtle ceiling band
    d.polygon([(0, 0), (512, 0), (512 - jamb_w, 72), (jamb_w, 72)], fill=_scale(tint, 0.52))

    if is_warm:
        theme = idx % 8
        if theme == 0:
            # Classic loft office: 3 framed artworks, twin pendants, twin desks
            for x in range(94, 410, 136):
                rect(x, 165, x + 88, 275, '#302421')
                rect(x + 5, 170, x + 83, 270, '#c69c68')
                d.ellipse((x + 14, 188, x + 74, 252), fill=r.choice(['#4b554a', '#98603f', '#785546']))
            for x in (132, 368):
                rect(x, 0, x + 2, 124, '#32231d')
                d.ellipse((x - 13, 110, x + 13, 138), fill='#fff3b5')
                d.polygon([(x - 28, 124), (x - 7, 96), (x + 7, 96), (x + 28, 124)], fill='#312729')
            for x in (52, 282):
                rect(x, 364, x + 186, 379, '#271c19')
                rect(x + 24, 312, x + 104, 363, '#15191c')
                rect(x + 27, 316, x + 101, 356, '#272629')
                for g in (10, 168):
                    rect(x + g, 377, x + g + 5, 510, '#221b1a')
        elif theme == 1:
            # Gallery / showroom: large central canvas + track spots + low credenza
            rect(134, 140, 378, 302, '#2a201c')
            rect(144, 150, 368, 292, '#d8be92')
            d.polygon([(144, 292), (225, 212), (305, 256), (368, 198), (368, 292)], fill='#7c533c')
            d.ellipse((178, 174, 232, 228), fill='#c47b45')
            rect(110, 56, 402, 63, '#2b2421')
            for sx in (165, 256, 347):
                rect(sx - 6, 62, sx + 6, 78, '#201b1a')
                d.ellipse((sx - 10, 74, sx + 10, 88), fill='#fff0be')
            rect(118, 366, 394, 442, '#3a251a')
            rect(122, 370, 390, 378, '#66432c')
            for px in (140, 256, 372):
                rect(px, 442, px + 8, 504, '#241814')
        elif theme == 2:
            # Bistro / wine bar: backlit bottle shelves + 3 low globe pendants + timber bar
            for sy in (148, 206, 264):
                rect(84, sy - 44, 428, sy, _scale(tint, 1.18))
                rect(80, sy, 432, sy + 9, '#2b1b14')
                for bx in range(96, 418, 18):
                    bh = r.randrange(22, 38)
                    bc = r.choice(['#341c18', '#223322', '#4c261c', '#634224'])
                    rect(bx, sy - bh, bx + 9, sy - 1, bc)
                    rect(bx + 3, sy - bh - 7, bx + 6, sy - bh, bc)
            for gx in (136, 256, 376):
                rect(gx - 1, 0, gx + 1, 140, '#291f1b')
                d.ellipse((gx - 22, 128, gx + 22, 172), fill='#ffe49c')
                d.ellipse((gx - 14, 136, gx + 14, 164), fill='#fff8d4')
            rect(64, 358, 448, 378, '#4a2b1a')
            rect(74, 378, 438, 508, '#291913')
        elif theme == 3:
            # Heritage exposed-brick loft lounge: warm brick courses + arched floor lamp + sofa
            for by in range(88, 360, 18):
                off = 22 if (by // 18) % 2 else 0
                for bx in range(60 - off, 456, 44):
                    bshade = 0.72 + 0.14 * math.sin(bx * 0.09 + by * 0.13)
                    rect(bx, by, bx + 40, by + 14, _scale(tint, bshade))
            # Tall warm floor lamp on left
            rect(122, 198, 127, 454, '#2d221c')
            d.ellipse((94, 152, 156, 214), fill='#ffe9a8')
            d.polygon([(98, 204), (112, 158), (138, 158), (152, 204)], fill='#f6d48a')
            # Sofa & coffee table silhouette
            rect(168, 338, 404, 412, '#35241e')
            rect(160, 362, 186, 424, '#2a1c17')
            rect(386, 362, 412, 424, '#2a1c17')
            rect(198, 428, 368, 444, '#4c3020')
        elif theme == 4:
            # Design studio / library: tall bookcase + warm desk lamp + drafting table
            rect(88, 108, 232, 368, '#2b1e18')
            for sy in range(122, 358, 46):
                rect(94, sy, 226, sy + 6, '#523828')
                bx = 98
                while bx < 216:
                    bw = r.randrange(9, 18)
                    bh = r.randrange(24, 38)
                    rect(bx, sy - bh, min(222, bx + bw), sy - 1, r.choice(['#6e3b2c', '#3d4c42', '#8c683e', '#4b3b36', '#a87d48']))
                    bx += bw + 2
            # Framed board on right
            rect(264, 148, 422, 274, '#2e241e')
            rect(272, 156, 414, 266, '#d4b88c')
            rect(286, 174, 344, 224, '#8a6246')
            rect(354, 174, 402, 248, '#556056')
            # Drafting desk + warm lamp
            rect(246, 354, 442, 372, '#36261d')
            d.ellipse((356, 294, 418, 344), fill='#ffe8a2')
            d.polygon([(366, 326), (380, 298), (398, 298), (410, 326)], fill='#2b2524')
        elif theme == 5:
            # Boutique retail alcove: arched display niches + spotlights + plinths
            for nx in (106, 256, 406):
                rect(nx - 48, 152, nx + 48, 344, _scale(tint, 1.15))
                d.pieslice((nx - 48, 118, nx + 48, 186), 180, 360, fill=_scale(tint, 1.15))
                d.ellipse((nx - 18, 128, nx + 18, 152), fill='#fff0bc')
                rect(nx - 26, 286, nx + 26, 344, '#3a2b24')
                rect(nx - 16, 232, nx + 16, 284, r.choice(['#58463e', '#76503c', '#3c4948']))
            rect(74, 352, 438, 372, '#2d221d')
            rect(86, 372, 426, 504, '#1f1816')
        elif theme == 6:
            # Warm dining room: wood wainscot + brass picture rail + linen pendants + tables
            rect(64, 298, 448, 504, _scale(tint, 0.48))
            rect(64, 294, 448, 304, '#9a7446')
            rect(64, 154, 448, 160, '#b58d52')
            for px in (152, 360):
                rect(px - 1, 0, px + 1, 118, '#2d211c')
                rect(px - 34, 112, px + 34, 158, '#f5d996')
                rect(px - 28, 118, px + 28, 152, '#fff1c2')
            for tx in (152, 360):
                rect(tx - 66, 376, tx + 66, 392, '#3d2518')
                rect(tx - 8, 392, tx + 8, 504, '#221713')
                d.ellipse((tx - 10, 354, tx + 10, 376), fill='#ffea9f')
        else:
            # Cozy cafe / studio: diptych + wall sconces + counter + hanging plants
            for ax in (118, 276):
                rect(ax, 156, ax + 118, 278, '#2c201b')
                rect(ax + 6, 162, ax + 112, 272, '#cfb082')
                rect(ax + 20, 182, ax + 98, 252, r.choice(['#525c50', '#8d563c', '#6c5145']))
            for sx in (88, 424):
                d.ellipse((sx - 16, 196, sx + 16, 232), fill='#ffeaa2')
                rect(sx - 6, 224, sx + 6, 248, '#2c221d')
            rect(74, 368, 438, 386, '#382419')
            rect(88, 386, 424, 504, '#231814')

        # Varied indoor foliage silhouettes (shifted per tile so adjacent bays differ)
        plant_sides = [66] if idx % 3 == 0 else ([416] if idx % 3 == 1 else [66, 412])
        for px in plant_sides:
            for _ in range(18):
                lx = px + r.randrange(-38, 39)
                ly = r.randrange(248, 392)
                d.line((px, 432, lx, ly), '#192323', 3)
                d.ellipse((lx - 9, ly - 13, lx + 9, ly + 11), fill='#233327')
    else:
        # Cool/dim evening interior: dark desk/shelf silhouettes + occasional distant warm sliver
        for x in (54, 286):
            rect(x, 366, x + 178, 382, '#1b1d22')
            rect(x + 28, 316, x + 102, 365, '#12181f')
            for g in (12, 160):
                rect(x + g, 380, x + g + 5, 510, '#14181e')
        if idx in (16, 19, 22):
            # Faint distant warm doorway / desk lamp glow so dark rooms feel lived-in
            dx = 216 if idx == 16 else (320 if idx == 19 else 148)
            rect(dx, 178, dx + 46, 362, _scale((140, 96, 56), 0.42))
            d.ellipse((dx + 8, 220, dx + 38, 260), fill=_scale((195, 140, 80), 0.45))
        for _ in range(20):
            px = r.choice([68, 412])
            lx = px + r.randrange(-34, 35)
            ly = r.randrange(260, 392)
            d.line((px, 434, lx, ly), '#131b1f', 3)
            d.ellipse((lx - 8, ly - 12, lx + 8, ly + 10), fill='#192422')

    # Side drapery folds (varied width per tile)
    drape_w = r.randrange(22, 86)
    for x in (0, 512 - drape_w):
        for j in range(0, drape_w, 3):
            a = 0.44 + 0.11 * math.sin(j * 0.31)
            rect(x + j, 5, x + j + 2, 506, _scale(tint, a))

    # Venetian blinds at varied heights (some open, some mid-height)
    blind_h = r.choice([34, 68, 108, 156, 212, 288])
    for y in range(0, blind_h, 11):
        rect(0, y, 512, y + 6, _scale(tint, 0.64))

    # Top and bottom dark sash shadows
    for y in (0, 487):
        rect(0, y, 511, y + 24, '#111b22')
    return buf


# 24 interior tiles (rows 0..2, cols 0..7)
for i in range(24):
    sheet.paste(draw_room(i), ((i % 8) * 512, (i // 8) * 512))

# 32 heritage plaques in row 3 (y = 1536..2048): 8 cols x 4 rows, each 512 x 128 px
SIGNS = [
    # 0..15: Mainland 1100-block (preserved + symmetrically padded)
    '1152  M A I N L A N D',
    '1144  M A I N L A N D',
    'M I N A M I',
    'Y A L E T O W N',
    'E Y E W E A R',
    'M A I N L A N D',
    'D I N I N G',
    'T H E   D O C K',
    'G A L L E R Y',
    'M I S T E R',
    'R A Y ’ S',
    'R O S A L I A',
    'O S T E R I A',
    'K I T C H E N',
    'B R E W I N G',
    'P U B L I C   H O U S E',
    # 16..31: Mainland 1000-block & Hamilton 1100/1000-blocks
    'E A R L S',
    'D O V E T A I L',
    'T H E   G R E E K',
    'B A N T E R   R O O M',
    'W E S T   O A K',
    'T A C O F I N O',
    'T H E   K E G',
    '1000  M A I N L A N D',
    'H A P A   I Z A K A Y A',
    '1168  H A M I L T O N',
    'T H E   F L Y I N G   P I G',
    'E L I S A',
    'B L U E   W A T E R',
    '1038  H A M I L T O N',
    'T H E   P A R L O U R',
    'H A M I L T O N',
]
assert len(SIGNS) == 32

PLAQUE_BG = ['#152125', '#381c1b', '#112632', '#231a1a']
MAX_TEXT_W = 392  # >= 60 px symmetric padding on BOTH left and right inside 512 px cell
MAX_TEXT_H = 56   # >= 22 px top/bottom clearance from gold border rules at y+14 / y+113

plaque_report = []
for idx, label in enumerate(SIGNS):
    col = idx % 8
    row = idx // 8
    buf = Image.new('RGB', (512, 128), PLAQUE_BG[idx % 4])
    d = ImageDraw.Draw(buf)
    # Gold border rules cleanly inset from UV crop edges (UV samples x=10..502, y=5..123)
    d.rectangle((20, 12, 491, 14), fill='#b68d51')
    d.rectangle((20, 113, 491, 115), fill='#b68d51')

    size = 58
    f = ImageFont.truetype(str(font_path), size)
    while size > 18:
        bb = d.textbbox((0, 0), label, font=f)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        if tw <= MAX_TEXT_W and th <= MAX_TEXT_H:
            break
        size -= 1
        f = ImageFont.truetype(str(font_path), size)

    # Exact visual bounding-box centering (eliminates left/right bearing drift & clipping)
    bb = d.textbbox((0, 0), label, font=f)
    tx = (512 - (bb[0] + bb[2])) / 2.0
    ty = (128 - (bb[1] + bb[3])) / 2.0
    d.text((tx, ty), label, font=f, fill='#ffe6ac')

    # Verify final drawn ink bounding box strictly inside symmetric margins
    drawn = d.textbbox((tx, ty), label, font=f)
    pad_l, pad_r = drawn[0], 512 - drawn[2]
    pad_t, pad_b = drawn[1], 128 - drawn[3]
    assert pad_l >= 56 and pad_r >= 56, f'Plaque {idx} ({label}) horizontal clip: L={pad_l}, R={pad_r}'
    assert abs(pad_l - pad_r) <= 2.0, f'Plaque {idx} ({label}) asymmetric: L={pad_l}, R={pad_r}'
    assert pad_t >= 26 and pad_b >= 26, f'Plaque {idx} ({label}) vertical clip: T={pad_t}, B={pad_b}'
    plaque_report.append((idx, label, size, round(pad_l, 1), round(pad_r, 1)))
    sheet.paste(buf, (col * 512, 1536 + row * 128))

sheet.save(root / 'T_Mainland.png')
min_pad = min(min(p[3], p[4]) for p in plaque_report)
max_asym = max(abs(p[3] - p[4]) for p in plaque_report)
print(f'T_Mainland.png saved: {sheet.size}, 24 rooms (16 warm + 8 cool), {len(SIGNS)} plaques, min_lr_pad={min_pad}px, max_lr_asym={max_asym:.1f}px')

