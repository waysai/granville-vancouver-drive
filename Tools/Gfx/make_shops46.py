"""Original shop pictures for Drive51: 16 invented shops, each with a back wall and goods near the glass, plus matching signs.
Everything is drawn here with Pillow. No downloaded pictures.
  Tools/PhotoAsset/.venv/Scripts/python.exe Tools/Gfx/make_shops46.py
Writes Textures/T_ShopBack46.png, T_ShopFront46.png (alpha), T_ShopSign46.png. All are 4 x 4 grids in the order of SHOPS."""
import colorsys, math, os, random
from pathlib import Path
import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageFont

OUT = Path(__file__).parent / 'Textures'; S = 1024; K = 2; W = S * K      # drawn at double size, then halved
FONT = Path(os.environ['USERPROFILE']) / 'Epic Games/UE_5.9/Engine/Content/Slate/Fonts'
# name, second line, wall, trim, light, goods on the shelves, goods near the glass, hanging goods
SHOPS = [
    ('Fern & Fig', 'FLOWERS', (74, 98, 78), (222, 206, 170), 'warm', 'pots', 'bouquets', 'baskets'),
    ("Alder's", 'BARBER', (52, 60, 72), (196, 66, 56), 'cool', 'bottles', 'chairs', 'globes'),
    ('Side B', 'RECORDS', (92, 48, 58), (240, 176, 72), 'warm', 'covers', 'crates', 'globes'),
    ('Harbour Page', 'BOOKS', (58, 76, 88), (206, 160, 96), 'warm', 'books', 'bookstacks', 'globes'),
    ('Kintsu', 'RAMEN', (110, 42, 34), (244, 196, 104), 'warm', 'bowls', 'stools', 'lanterns'),
    ('Tidewell', 'PHARMACY', (196, 214, 208), (40, 132, 104), 'cool', 'boxes', 'displays', 'panels'),
    ('Paper Kite', 'TOYS', (236, 190, 96), (52, 116, 164), 'warm', 'toys', 'bears', 'kites'),
    ('Loop', 'CYCLES', (70, 74, 78), (236, 116, 48), 'cool', 'helmets', 'bikes', 'panels'),
    ('Clearview', 'OPTICIAN', (214, 210, 202), (36, 58, 92), 'cool', 'glasses', 'displays', 'panels'),
    ('Thread & Tide', 'TAILOR', (66, 58, 74), (208, 180, 132), 'warm', 'fabric', 'mannequins', 'globes'),
    ('Common Sole', 'SHOES', (226, 220, 210), (24, 26, 30), 'cool', 'shoes', 'plinths', 'panels'),
    ('Moss & Stone', 'PLANTS', (206, 212, 196), (64, 92, 62), 'warm', 'pots', 'jungle', 'baskets'),
    ('Cedar & Nail', 'HARDWARE', (122, 88, 58), (32, 74, 66), 'warm', 'tools', 'cans', 'globes'),
    ('Rind', 'CHEESE & DELI', (232, 222, 196), (152, 48, 44), 'warm', 'wheels', 'counter', 'hams'),
    ('Extra Life', 'ARCADE', (34, 26, 62), (238, 72, 168), 'neon', 'cabinets', 'cabinetsfront', 'neon'),
    ('Second Spin', 'LAUNDRY', (176, 212, 224), (230, 96, 82), 'cool', 'washers', 'hampers', 'panels'),
]
LIGHT = dict(warm=(255, 214, 150), cool=(236, 244, 255), neon=(150, 120, 255))
font = lambda px, bold=True: ImageFont.truetype(str(FONT / ('Roboto-Bold.ttf' if bold else 'Roboto-Regular.ttf')), px)
mix = lambda a, b, t: tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))
shade = lambda c, k: tuple(max(0, min(255, int(v * k))) for v in c)


def hue(r, s=.55, v=.75): return tuple(int(255 * c) for c in colorsys.hsv_to_rgb(r.random(), s * r.uniform(.6, 1.2) if s < .8 else s, v * r.uniform(.75, 1.15) if v < .85 else v))


class Pen:
    """Draws lit solids: every shape gets a light edge, a dark edge and a soft shadow."""
    def __init__(s, im): s.im = im; s.d = ImageDraw.Draw(im); s.a = im.mode == 'RGBA'
    def c(s, c): return tuple(c) + ((255,) if s.a else ())
    def box(s, x0, y0, x1, y1, c, r=0):
        s.d.rounded_rectangle((x0, y0, x1, y1), r, fill=s.c(c)); e = max(2, int((x1 - x0) * .07))
        if x1 - x0 > 3 * e and y1 - y0 > 3 * e:
            s.d.rectangle((x0 + r / 2, y0 + r, x0 + r / 2 + e, y1 - r), fill=s.c(shade(c, 1.28))); s.d.rectangle((x1 - r / 2 - e, y0 + r, x1 - r / 2, y1 - r), fill=s.c(shade(c, .62)))
    def ball(s, x, y, rx, ry, c):
        for i in range(7): t = i / 6; s.d.ellipse((x - rx * (1 - .8 * t) - rx * .18 * t, y - ry * (1 - .8 * t) - ry * .22 * t, x + rx * (1 - .8 * t) - rx * .18 * t, y + ry * (1 - .8 * t) - ry * .22 * t), fill=s.c(shade(c, .60 + .75 * t)))
    def poly(s, p, c): s.d.polygon(p, fill=s.c(c))
    def line(s, p, c, w): s.d.line(p, fill=s.c(c), width=w, joint='curve')
    def leaf(s, x, y, ang, ln, wd, c):
        ax, ay = math.cos(ang), math.sin(ang); s.poly([(x, y), (x + ax * ln * .5 - ay * wd, y + ay * ln * .5 + ax * wd), (x + ax * ln, y + ay * ln), (x + ax * ln * .5 + ay * wd, y + ay * ln * .5 - ax * wd)], c)
        s.line([(x, y), (x + ax * ln * .9, y + ay * ln * .9)], shade(c, 1.3), max(2, int(wd * .12)))
    def plant(s, r, x, y, h, c=None, n=16):
        c = c or (r.randint(40, 80), r.randint(95, 150), r.randint(45, 80))
        for _ in range(n): s.leaf(x + r.uniform(-.1, .1) * h, y, -math.pi / 2 + r.uniform(-1.15, 1.15), h * r.uniform(.55, 1), h * r.uniform(.06, .12), shade(c, r.uniform(.6, 1.35)))
    def pot(s, r, x, y, w, h):
        c = r.choice([(176, 96, 62), (220, 214, 200), (70, 84, 96), (196, 160, 90)]); s.poly([(x - w * .5, y - h), (x + w * .5, y - h), (x + w * .36, y), (x - w * .36, y)], c)
        s.poly([(x + w * .2, y - h), (x + w * .5, y - h), (x + w * .36, y), (x + w * .14, y)], shade(c, .65)); s.box(x - w * .55, y - h * 1.12, x + w * .55, y - h * .88, shade(c, 1.1), 4)


def goods(p, r, kind, x0, x1, y, h, shop):
    """Fill one shelf of height h whose board is at y."""
    x = x0 + 14
    while x < x1 - 40:
        if kind == 'books': w = r.randint(14, 34); hh = h * r.uniform(.62, .9); p.box(x, y - hh, x + w, y, hue(r, .6, .6), 2); p.d.rectangle((x + 4, y - hh * .8, x + w - 4, y - hh * .72), fill=p.c((226, 206, 150))); x += w + 1
        elif kind == 'bottles': w = r.randint(28, 44); c = hue(r, .6, .7); hh = h * r.uniform(.45, .7); p.box(x, y - hh, x + w, y, c, 8); p.box(x + w * .32, y - hh * 1.28, x + w * .68, y - hh, shade(c, .8), 3); p.d.rectangle((x + 3, y - hh * .62, x + w - 3, y - hh * .28), fill=p.c((240, 234, 218))); x += w + 9
        elif kind == 'boxes': w = r.randint(48, 92); c = hue(r, .5, .85); hh = h * r.uniform(.4, .8); p.box(x, y - hh, x + w, y, mix(c, (250, 250, 250), .45), 3); p.d.rectangle((x + 5, y - hh * .7, x + w - 5, y - hh * .45), fill=p.c(c)); x += w + 5
        elif kind == 'covers':
            w = int(h * .86); c = hue(r, .7, .75); c2 = hue(r, .7, .9); p.box(x, y - w, x + w, y, c, 2); t = r.randrange(4)
            if t == 0: p.d.ellipse((x + w * .2, y - w * .8, x + w * .8, y - w * .2), fill=p.c(c2))
            elif t == 1: p.poly([(x + 6, y - 6), (x + w - 6, y - 6), (x + w / 2, y - w + 10)], c2)
            elif t == 2: [p.d.rectangle((x + 8, y - w * (.2 + .2 * i), x + w - 8, y - w * (.1 + .2 * i)), fill=p.c(shade(c2, .6 + .15 * i))) for i in range(4)]
            else: p.ball(x + w / 2, y - w / 2, w * .3, w * .36, c2)
            x += w + 12
        elif kind == 'pots': w = r.randint(64, 96); p.plant(r, x + w / 2, y - h * .3, h * .6); p.pot(r, x + w / 2, y, w * .7, h * .34); x += w + 8
        elif kind == 'bowls': w = r.randint(76, 92); c = r.choice([(38, 52, 92), (222, 214, 196), (150, 44, 38)]); n = r.randint(2, 4); [p.poly([(x, y - 20 * i - 34), (x + w, y - 20 * i - 34), (x + w * .72, y - 20 * i), (x + w * .28, y - 20 * i)], shade(c, .8 + .12 * i)) for i in range(n)]; x += w + 16
        elif kind == 'toys':
            w = r.randint(60, 100); c = hue(r, .75, .9); t = r.randrange(3)
            if t == 0: [p.box(x + 8 * i, y - 34 * (i + 1), x + w - 8 * i, y - 34 * i, hue(r, .8, .9), 6) for i in range(3)]
            elif t == 1: p.ball(x + w / 2, y - w * .45, w * .45, w * .45, c)
            else: p.box(x, y - 44, x + w, y - 14, c, 8); p.box(x + w * .2, y - 74, x + w * .7, y - 42, shade(c, 1.2), 8); [p.ball(x + w * q, y - 12, 14, 14, (40, 40, 44)) for q in (.22, .78)]
            x += w + 14
        elif kind == 'helmets': w = 96; c = hue(r, .7, .85); p.d.pieslice((x, y - 86, x + w, y + 62), 180, 360, fill=p.c(c)); [p.line([(x + w * q, y - 74 + abs(q - .5) * 60), (x + w * q, y - 24)], shade(c, .4), 7) for q in (.3, .5, .7)]; p.box(x, y - 16, x + w, y - 6, shade(c, .5), 3); x += w + 18
        elif kind == 'glasses': w = 104; c = r.choice([(30, 30, 34), (120, 70, 36), (40, 74, 120), (150, 40, 48)]); [p.d.ellipse((x + q, y - 58, x + q + 44, y - 18), outline=p.c(c), width=7) for q in (0, 58)]; p.line([(x + 42, y - 42), (x + 60, y - 42)], c, 6); p.d.rectangle((x - 4, y - 8, x + w + 2, y), fill=p.c((250, 250, 250))); x += w + 22
        elif kind == 'fabric': w = r.randint(36, 60); c = hue(r, .5, .65); hh = h * r.uniform(.75, .92); p.box(x, y - hh, x + w, y, c, 10); [p.line([(x + 4, y - hh * q), (x + w - 4, y - hh * q)], shade(c, 1.35), 3) for q in np.linspace(.1, .9, 7)] if r.random() < .5 else None; x += w + 4
        elif kind == 'shoes': w = 104; c = hue(r, .65, .85) if r.random() < .6 else (236, 236, 236); p.d.rectangle((x - 2, y - 6, x + w + 2, y), fill=p.c((250, 250, 250))); p.poly([(x, y - 58), (x + 34, y - 60), (x + 60, y - 34), (x + w, y - 24), (x + w, y - 12), (x, y - 12)], c); p.d.rectangle((x, y - 16, x + w, y - 7), fill=p.c((252, 252, 252))); [p.line([(x + 34 + 8 * i, y - 54 + 8 * i), (x + 46 + 8 * i, y - 60 + 9 * i)], (30, 30, 30), 3) for i in range(3)]; x += w + 24
        elif kind == 'tools':
            w = r.randint(36, 60); c = r.choice([(206, 64, 44), (232, 180, 44), (70, 90, 110)]); hh = h * .8; p.box(x + w * .38, y - hh, x + w * .62, y - 20, (148, 104, 62), 3)
            if r.random() < .5: p.box(x, y - hh - 8, x + w, y - hh + 24, (150, 156, 162), 4)
            else: p.box(x + w * .2, y - 60, x + w * .8, y - 6, c, 8)
            x += w + 16
        elif kind == 'wheels': w = r.randint(82, 118); c = r.choice([(236, 190, 88), (244, 224, 160), (206, 76, 52), (222, 164, 74)]); hh = r.randint(34, 54); p.d.ellipse((x, y - 18, x + w, y + 8), fill=p.c(shade(c, .7))); p.d.rectangle((x, y - hh, x + w, y - 5), fill=p.c(shade(c, .84))); p.d.ellipse((x, y - hh - 14, x + w, y - hh + 14), fill=p.c(shade(c, 1.1))); x += w + 12
        elif kind == 'cabinets': x = x1
        else: x += 60


def back(i, shop):
    name, sub, wall, trim, light, shelf, near, hang = shop; r = random.Random(4600 + i); L = LIGHT[light]
    im = Image.new('RGB', (W, W), wall); p = Pen(im); floor_y = int(W * .80)
    for y in range(0, floor_y, 4): p.d.rectangle((0, y, W, y + 4), fill=shade(mix(wall, L, .16 * (1 - y / floor_y)), 1.10 - .35 * y / floor_y))
    if i % 3 == 0: [p.d.rectangle((x, 0, x + 5, floor_y), fill=shade(wall, .78)) for x in range(0, W, 92)]                      # boards
    elif i % 3 == 1:                                                                                                       # tiles
        for y in range(int(W * .08), floor_y, 64):
            for x in range(-(y // 64 % 2) * 64, W, 128): p.d.rectangle((x, y, x + 124, y + 60), outline=shade(wall, .84), width=3)
    for y in range(floor_y, W, 4): p.d.rectangle((0, y, W, y + 4), fill=shade((112, 84, 60) if light != 'cool' else (120, 124, 128), .55 + .5 * (y - floor_y) / (W - floor_y)))
    if shelf == 'washers':
        for row in range(2):
            for k in range(5):
                x0 = 90 + k * 380; y0 = 560 + row * 520; p.box(x0, y0, x0 + 350, y0 + 490, (236, 240, 242), 14); p.d.ellipse((x0 + 60, y0 + 140, x0 + 290, y0 + 370), fill=(150, 158, 166)); p.d.ellipse((x0 + 86, y0 + 166, x0 + 264, y0 + 344), fill=(40, 58, 78)); [p.leaf(x0 + 175, y0 + 255, r.uniform(0, 6.3), 74, 22, hue(r, .5, .8)) for _ in range(6)]; p.box(x0 + 26, y0 + 30, x0 + 324, y0 + 92, (92, 104, 116), 6); p.ball(x0 + 280, y0 + 61, 18, 18, trim)
    elif shelf == 'cabinets':
        for k in range(5):
            x0 = 80 + k * 390; c = hue(r, .85, .6); g = hue(r, .8, 1.0); p.box(x0, 520, x0 + 330, floor_y + 60, c, 16); p.box(x0 + 26, 560, x0 + 304, 660, g, 8); p.box(x0 + 34, 700, x0 + 296, 960, (12, 14, 24), 8)
            for _ in range(26): q = hue(r, .9, 1.0); a, b = x0 + 48 + r.randrange(14) * 16, 716 + r.randrange(13) * 17; p.d.rectangle((a, b, a + 13, b + 13), fill=q)
            p.poly([(x0, 990), (x0 + 330, 990), (x0 + 330, 1080), (x0, 1080)], shade(c, 1.4)); [p.ball(x0 + 70 + 60 * q, 1036, 18, 14, hue(r, .9, 1.0)) for q in range(4)]
    else:
        for a, b in ((.05, .47), (.53, .95)):                                                                              # two bays of shelves with a lit back
            x0, x1 = int(W * a), int(W * b); top, n = int(W * .22), 4; h = (floor_y - top - 60) // n; p.box(x0 - 18, top - 30, x1 + 18, floor_y, shade(trim, .55), 6); p.d.rectangle((x0, top - 8, x1, floor_y - 30), fill=shade(mix(wall, L, .35), .72))
            for k in range(n):
                y = top + h * (k + 1) - 12; p.d.rectangle((x0, y - h + 12, x1, y - h + 34), fill=mix(shade(wall, .7), L, .7)); goods(p, r, shelf, x0, x1, y, h - 26, shop); p.d.rectangle((x0 - 10, y, x1 + 10, y + 13), fill=shade(trim, .9)); p.d.rectangle((x0 - 10, y + 13, x1 + 10, y + 26), fill=shade(trim, .3))
    p.d.rectangle((0, 0, W, int(W * .055)), fill=shade(mix(wall, (255, 255, 255), .4), .75)); [p.d.rounded_rectangle((x, int(W * .035), x + 250, int(W * .052)), 8, fill=(255, 250, 238)) for x in range(130, W, 480)]
    f = fit(p.d, name, (W * .42, 150)); w = p.d.textlength(name, font=f); p.d.text((W * .265 - w / 2 + 6, 176), name, font=f, fill=shade(wall, .4)); p.d.text((W * .265 - w / 2, 168), name, font=f, fill=trim if light != 'neon' else (255, 120, 210))
    glow = Image.new('RGB', (W, W), (0, 0, 0)); g = ImageDraw.Draw(glow); [g.ellipse((x - 330, -260, x + 330, 820), fill=shade(L, .34)) for x in range(255, W, 480)]
    im = ImageChops.screen(im, glow.filter(ImageFilter.GaussianBlur(150)))
    return ImageEnhance.Color(im.filter(ImageFilter.GaussianBlur(2.5))).enhance(1.0 if light == 'neon' else .66)


def front(i, shop):
    name, sub, wall, trim, light, shelf, near, hang = shop; r = random.Random(9100 + i); im = Image.new('RGBA', (W, W), (0, 0, 0, 0)); p = Pen(im); base = int(W * .93); y0 = int(W * .84)
    p.d.rectangle((0, y0, W, W), fill=p.c(shade(trim, .62))); p.d.rectangle((0, y0, W, y0 + 22), fill=p.c(shade(trim, 1.0))); [p.d.rectangle((x, y0 + 50, x + 8, W), fill=p.c(shade(trim, .42))) for x in range(0, W, 256)]     # window platform
    b = y0
    if near == 'bouquets':
        for x in range(140, W - 60, 250):
            c = hue(r, .75, .95); p.poly([(x - 66, b - 190), (x + 66, b - 190), (x + 50, b), (x - 50, b)], r.choice([(150, 158, 164), (196, 176, 130), (72, 92, 88)])); p.plant(r, x, b - 180, 220, n=12)
            for _ in range(15): a, q = r.uniform(-120, 120), r.uniform(190, 400); p.ball(x + a, b - q, 30, 27, shade(c, r.uniform(.75, 1.2))); p.ball(x + a, b - q, 10, 9, (250, 222, 120))
    elif near == 'chairs':
        for x in (430, 1130, 1730): p.box(x - 22, b - 170, x + 22, b, (186, 190, 196), 4); p.box(x - 150, b - 250, x + 150, b - 160, trim, 30); p.box(x - 130, b - 560, x + 130, b - 240, trim, 34); p.box(x - 80, b - 660, x + 80, b - 560, shade(trim, .8), 26); [p.box(x + q - 24, b - 370, x + q + 24, b - 320, (206, 210, 214), 10) for q in (-170, 170)]
    elif near == 'crates':
        for x in range(60, W - 200, 480):
            for k in range(13): c = hue(r, .7, .85); p.poly([(x + 20 + k * 30, b - 330 + r.randint(-24, 24)), (x + 150 + k * 22, b - 350 + r.randint(-24, 24)), (x + 150 + k * 22, b - 60), (x + 20 + k * 30, b - 60)], c)
            p.box(x, b - 200, x + 430, b, (170, 122, 76), 6); [p.d.rectangle((x, b - q, x + 430, b - q + 8), fill=p.c((112, 78, 46))) for q in (136, 70)]
    elif near == 'bookstacks':
        for x in range(150, W - 100, 270):
            y = b
            for _ in range(r.randint(4, 10)): h = r.randint(30, 52); w = r.randint(150, 210); q = r.randint(-14, 14); p.box(x - w / 2 + q, y - h, x + w / 2 + q, y - 2, hue(r, .6, .65), 4); p.d.rectangle((x - w / 2 + q + 8, y - h + 8, x + w / 2 + q - 60, y - h + 14), fill=p.c((236, 220, 180))); y -= h
            if r.random() < .5: c = hue(r, .6, .7); p.box(x - 74, y - 210, x + 74, y, c, 4); p.box(x - 48, y - 170, x + 48, y - 120, (240, 228, 196), 2)
    elif near == 'stools':
        p.box(40, b - 430, W - 40, b - 370, (150, 104, 62), 10)
        for x in range(190, W, 330): p.box(x - 14, b - 240, x + 14, b, (44, 44, 48), 3); p.ball(x, b - 250, 92, 34, (170, 48, 40)); c = r.choice([(38, 52, 92), (226, 218, 200)]); p.poly([(x - 86, b - 520), (x + 86, b - 520), (x + 50, b - 430), (x - 50, b - 430)], c); p.d.ellipse((x - 86, b - 540, x + 86, b - 500), fill=p.c((226, 170, 92))); p.line([(x - 20, b - 520), (x + 110, b - 610)], (120, 74, 40), 9)
    elif near in ('displays', 'plinths'):
        for x in range(200, W - 60, 330):
            h = r.randint(150, 420); p.box(x - 110, b - h, x + 110, b, (244, 244, 242), 4)
            if near == 'plinths': goods(p, r, 'shoes', x - 74, x + 70, b - h, 100, shop)
            else: goods(p, r, 'boxes' if shelf == 'boxes' else 'glasses', x - 100, x + 110, b - h, 150, shop)
        for x in ((90, W - 420) if near == 'displays' else ()): p.box(x, b - 1050, x + 330, b - 470, mix(trim, (255, 255, 255), .15), 10); p.ball(x + 165, b - 800, 96, 120, (232, 196, 170)); p.d.text((x + 34, b - 590), sub[:8], font=font(58), fill=p.c((255, 255, 255)))
    elif near == 'bears':
        for x in range(180, W, 330):
            c = r.choice([(168, 112, 66), (232, 206, 164), (236, 140, 160), (120, 150, 190)]); z = r.uniform(.8, 1.15); p.ball(x, b - 130 * z, 110 * z, 130 * z, c); p.ball(x, b - 320 * z, 90 * z, 82 * z, c); [p.ball(x + q * z, b - 392 * z, 32 * z, 32 * z, c) for q in (-70, 70)]; p.ball(x, b - 300 * z, 38 * z, 30 * z, shade(c, 1.3)); [p.ball(x + q * z, b - 336 * z, 9, 9, (20, 20, 20)) for q in (-28, 28)]; [p.ball(x + q * z, b - 36 * z, 48 * z, 38 * z, shade(c, .9)) for q in (-80, 80)]
    elif near == 'bikes':
        for x in (520, 1480):
            c = hue(r, .8, .9)
            for q in (-250, 250): p.d.ellipse((x + q - 210, b - 430, x + q + 210, b - 10), outline=p.c((28, 30, 32)), width=26); [p.line([(x + q, b - 220), (x + q + 190 * math.cos(a), b - 220 + 190 * math.sin(a))], (176, 180, 184), 3) for a in np.linspace(0, 6.28, 17)]
            A, B, C, D = (x - 250, b - 220), (x - 30, b - 210), (x - 110, b - 520), (x + 170, b - 540); [p.line(l, c, 28) for l in ([A, B], [A, C], [B, C], [C, D], [B, D], [D, (x + 250, b - 220)])]; p.box(x - 190, b - 580, x - 40, b - 545, (30, 30, 32), 14); p.line([D, (x + 150, b - 640), (x + 260, b - 640)], (34, 34, 36), 22); p.ball(x - 30, b - 210, 44, 44, (120, 124, 128))
    elif near == 'mannequins':
        for x in (330, 860, 1390, 1840):
            c = hue(r, .45, .55); p.box(x - 10, b - 240, x + 10, b, (190, 160, 110), 3); p.ball(x, b - 10, 90, 18, (120, 90, 60)); p.poly([(x - 150, b - 830), (x + 150, b - 830), (x + 108, b - 560), (x + 150, b - 220), (x - 150, b - 220), (x - 108, b - 560)], c); p.poly([(x + 40, b - 830), (x + 150, b - 830), (x + 108, b - 560), (x + 150, b - 220), (x + 60, b - 220)], shade(c, .68)); p.poly([(x - 60, b - 830), (x + 60, b - 830), (x, b - 640)], (244, 240, 232)); p.poly([(x - 14, b - 800), (x + 14, b - 800), (x + 22, b - 560), (x, b - 520), (x - 22, b - 560)], hue(r, .8, .7)); p.ball(x, b - 880, 34, 60, (216, 190, 150))
    elif near == 'jungle':
        for x in range(110, W, 210): z = r.uniform(300, 780); p.plant(r, x, b - 150, z, n=20); p.pot(r, x, b, r.randint(130, 190), r.randint(140, 200))
    elif near == 'cans':
        for x in range(150, W - 100, 420):
            for row in range(4):
                for k in range(4 - row): c = hue(r, .7, .85); a = x + k * 92 + row * 46; y = b - row * 108; p.box(a, y - 104, a + 86, y, (196, 200, 204), 6); p.d.rectangle((a + 2, y - 82, a + 84, y - 24), fill=p.c(c)); p.d.ellipse((a, y - 112, a + 86, y - 92), fill=p.c((226, 228, 230)))
    elif near == 'counter':
        p.box(0, b - 420, W, b, (240, 236, 226), 8); p.box(60, b - 370, W - 60, b - 90, (70, 60, 52), 6); goods(p, r, 'wheels', 80, W - 70, b - 100, 120, shop); goods(p, r, 'wheels', 80, W - 70, b - 230, 100, shop); p.d.rectangle((60, b - 380, W - 60, b - 362), fill=p.c((255, 244, 214)))
    elif near == 'cabinetsfront':
        for x in (170, 1500): c = hue(r, .9, .55); p.poly([(x, b - 900), (x + 300, b - 900), (x + 360, b), (x - 20, b)], c); p.box(x + 30, b - 860, x + 290, b - 560, (14, 14, 30), 8); [p.d.rectangle((x + 50 + 26 * a, b - 840 + 26 * q, x + 70 + 26 * a, b - 820 + 26 * q), fill=p.c(hue(r, .9, 1.0))) for a in range(9) for q in range(10) if r.random() < .3]; p.box(x, b - 540, x + 330, b - 470, shade(c, 1.6), 6); [p.ball(x + 60 + 64 * q, b - 508, 20, 16, hue(r, .9, 1.0)) for q in range(4)]
    elif near == 'hampers':
        for x in range(170, W, 380): c = r.choice([(232, 214, 180), (140, 176, 190), (236, 150, 130)]); [p.ball(x + r.randint(-90, 90), b - 270 + r.randint(-40, 20), 80, 52, hue(r, .4, .9)) for _ in range(6)]; p.poly([(x - 150, b - 270), (x + 150, b - 270), (x + 116, b), (x - 116, b)], c); [p.line([(x - 140 + 8 * k, b - 230 + 50 * k), (x + 140 - 8 * k, b - 230 + 50 * k)], shade(c, .74), 8) for k in range(5)]
    n = {'baskets': 5, 'lanterns': 5, 'kites': 4, 'hams': 7, 'neon': 3}.get(hang, 4)                                                        # hanging goods
    for k in range(n):
        u = (k + .5) / n; u = .56 + u * .42; x = int(W * u); h = r.randint(150, 330)
        if hang == 'panels': continue
        p.line([(x, 0), (x, h)], (34, 32, 30), 6)
        if hang == 'globes': p.ball(x, h + 62, 66, 66, (255, 226, 170))
        elif hang == 'lanterns': p.ball(x, h + 110, 104, 118, (228, 62, 42)); [p.d.arc((x - 100, h - 8 + q, x + 100, h + 30 + q), 0, 180, fill=p.c((150, 30, 24)), width=5) for q in range(24, 190, 34)]; p.box(x - 40, h - 14, x + 40, h + 8, (30, 24, 20), 3); p.box(x - 40, h + 212, x + 40, h + 234, (30, 24, 20), 3)
        elif hang == 'baskets': p.plant(r, x, h + 60, 170, n=16); [p.leaf(x + r.randint(-60, 60), h + 90, math.pi / 2 + r.uniform(-.5, .5), r.randint(120, 260), 18, (70, 128, 66)) for _ in range(9)]; p.d.pieslice((x - 86, h - 10, x + 86, h + 150), 0, 180, fill=p.c((150, 104, 62)))
        elif hang == 'kites': c = hue(r, .85, .95); p.poly([(x, h), (x + 130, h + 140), (x, h + 340), (x - 130, h + 140)], c); p.poly([(x, h), (x + 130, h + 140), (x, h + 140)], shade(c, 1.3)); p.poly([(x, h + 340), (x - 130, h + 140), (x, h + 140)], shade(c, .6)); p.line([(x, h + 340), (x + 40, h + 420), (x - 20, h + 500)], (240, 240, 240), 7)
        elif hang == 'hams': p.ball(x, h + 130, 58 if k % 2 else 34, 140, (164, 72, 54) if k % 2 else (120, 44, 36)); p.ball(x, h + 10, 20, 24, (230, 214, 180))
        elif hang == 'neon': c = [(255, 70, 170), (80, 230, 255), (255, 220, 80)][k]; p.d.ellipse((x - 110, h, x + 110, h + 220), outline=p.c(c), width=20) if k != 1 else p.line([(x - 110, h + 200), (x, h + 20), (x + 110, h + 200), (x - 110, h + 200)], c, 20)
    q = font(74); w = p.d.textlength(sub, font=q); p.d.text((W * .25 - w / 2, W * .885), sub, font=q, fill=p.c(mix(trim, (255, 255, 255), .75) if sum(trim) < 420 else shade(trim, .22)))
    a = im.getchannel('A'); im = ImageEnhance.Color(im.convert('RGB')).enhance(1.0 if light == 'neon' else .78).convert('RGBA'); im.putalpha(a)
    return im


def colours(shop):
    name, sub, wall, trim, *_ = shop; dark = sum(wall) / 3 < 130; bg = shade(wall if dark else trim, .85); fg = trim if dark else (250, 244, 230)
    if abs(sum(bg) - sum(fg)) < 230: fg = (250, 240, 216)
    return bg, fg


def lines(name):
    return name.replace(' & ', ' &|').replace(' ', '|', 0 if '&' in name else 1).split('|') if len(name) > 9 else [name]


def fit(d, text, box, bold=True):
    z = 400
    while z > 12 and (d.textlength(text, font=font(z, bold)) > box[0] or z > box[1]): z -= 4
    return font(z, bold)


def centre(d, text, f, x, y, c): d.text((x, y), text, font=f, fill=c, anchor='mm')


def sign(i, shop, w, h, kind):
    """kind: 'fascia' (long nameplate), 'blade' (hangs over the pavement), 'board' (stands on the pavement)."""
    name, sub, *_ = shop; bg, fg = colours(shop); im = Image.new('RGB', (w, h), bg); d = ImageDraw.Draw(im); e = max(4, h // 40)
    if kind == 'fascia':
        d.rectangle((e * 2, e * 2, w - e * 2, h - e * 2), outline=fg, width=e); centre(d, name, fit(d, name, (w * .84, h * .56)), w / 2, h * .42, fg); centre(d, '  '.join(sub), fit(d, '  '.join(sub), (w * .7, h * .15), False), w / 2, h * .79, fg)
    elif kind == 'blade':
        d.rounded_rectangle((e * 2, e * 2, w - e * 2, h - e * 2), h // 8, outline=fg, width=e + 2); L = lines(name); f = min((fit(d, q, (w * .8, h * (.46 if len(L) == 1 else .31))) for q in L), key=lambda q: q.size)
        for k, q in enumerate(L): centre(d, q, f, w / 2, h * (.42 if len(L) == 1 else .28 + .29 * k), fg)
        centre(d, sub, fit(d, sub, (w * .7, h * .13), False), w / 2, h * .82, fg)
    else:
        r = random.Random(77 + i); d.rectangle((0, 0, w, h), fill=(104, 72, 46)); d.rectangle((w * .07, h * .045, w * .93, h * .955), fill=(30, 34, 34)); chalk = (232, 230, 218); L = lines(name)
        for k, q in enumerate(L): centre(d, q, fit(d, q, (w * .72, h * .13)), w / 2, h * (.15 + .12 * k), mix(fg, (255, 255, 255), .35))
        for k, q in enumerate(r.choice((('OPEN', 'come on in'), ('TODAY', '2 for 1'), ('NEW IN', 'this week'), ('RAINY DAY', '10% off')))): centre(d, q, fit(d, q, (w * .66, h * .11), k == 0), w / 2, h * (.50 + .12 * k), chalk)
        [d.line((w * .24, h * (.73 + .055 * k), w * r.uniform(.5, .78), h * (.73 + .055 * k)), fill=mix(chalk, (30, 34, 34), .35), width=5) for k in range(4)]
    return im


BOARDS = [('ROBSON ARCADE', (20, 34, 46), (255, 214, 140)), ('LANTERN COURT', (72, 16, 24), (255, 226, 170)), ('NORTH SHORE ROW', (24, 56, 46), (236, 232, 214)), ('PACIFIC MARKET HALL', (226, 222, 212), (28, 30, 34)),
          ('GRANVILLE PASSAGE', (34, 22, 60), (255, 150, 214)), ('SEAWALL SHOPS', (22, 66, 96), (244, 240, 228)), ('FALSE CREEK ARCADE', (150, 84, 48), (255, 240, 214)), ('ENGLISH BAY ROW', (38, 40, 44), (150, 220, 226))]
# colours used by the solid pieces, 8 x 8
PALETTE = [(24, 26, 28), (70, 74, 78), (150, 154, 158), (226, 226, 222), (190, 46, 38), (228, 96, 40), (240, 182, 60), (52, 116, 84), (28, 66, 60), (40, 88, 140), (22, 38, 66), (112, 60, 104), (232, 150, 168), (122, 82, 50), (74, 48, 32), (242, 232, 208),
           (255, 214, 150), (255, 246, 226), (60, 230, 205), (90, 150, 255), (170, 100, 255), (255, 96, 170), (255, 60, 40), (60, 110, 50), (92, 146, 62), (240, 110, 130), (250, 214, 90), (238, 238, 246), (150, 84, 190), (236, 130, 60), (16, 20, 26), (160, 120, 78)]


# food trucks and the flower kiosk: name panel, then menu
HEROES = [('SALT & CEDAR', 'wood-fired salmon', (20, 74, 78), (255, 214, 140), ('Salmon bun  12', 'Candied salmon  9', 'Slaw & chips  7', 'Cedar lemonade  5')),
          ('TINY DUMPLING', 'steamed all day', (196, 58, 44), (255, 236, 196), ('Pork & chive  10', 'Prawn  12', 'Mushroom  9', 'Oolong tea  4')),
          ('RAINCITY WAFFLES', 'hot, sweet, worth it', (236, 178, 62), (52, 34, 30), ('Maple butter  8', 'Berry & cream  10', 'Banana fudge  10', 'Hot chocolate  5')),
          ('PETAL', 'flowers to go', (38, 78, 62), (246, 226, 210), ('Mixed bunch  15', 'Tulips  12', 'Roses  20', 'Little fern  9'))]


def heroes():
    im = Image.new('RGB', (2048, 2048))
    for i, (name, sub, bg, fg, menu) in enumerate(HEROES):
        a = Image.new('RGB', (3072, 1024), bg); d = ImageDraw.Draw(a); r = random.Random(i)
        for k in range(9): d.arc((k * 420 - 420, 700 + r.randint(-20, 20), k * 420 + 60, 1160), 180, 360, fill=mix(bg, fg, .35), width=26)
        centre(d, name, fit(d, name, (2700, 430)), 1536, 380, fg); centre(d, sub, fit(d, sub, (1900, 170), False), 1536, 700, fg); im.paste(a.resize((1536, 512), Image.LANCZOS), (0, i * 512))
        b = Image.new('RGB', (1024, 1024), (28, 30, 32)); d = ImageDraw.Draw(b); d.rectangle((24, 24, 1000, 1000), outline=fg if sum(fg) > 400 else bg, width=12); centre(d, 'MENU', font(150), 512, 150, bg if sum(bg) > 330 else fg)
        for k, q in enumerate(menu): centre(d, q, fit(d, q, (860, 110)), 512, 340 + 165 * k, (240, 236, 222))
        im.paste(b.resize((512, 512), Image.LANCZOS), (1536, i * 512))
    im.save(OUT / 'T_Hero46.png')


def main():
    heroes(); back_, front_ = Image.new('RGB', (4 * S, 4 * S)), Image.new('RGBA', (4 * S, 4 * S)); signs = Image.new('RGB', (4096, 2048)); two = lambda i, s, w, h, k: sign(i, s, w * 2, h * 2, k).resize((w, h), Image.LANCZOS)
    for i, shop in enumerate(SHOPS):
        for im, fn in ((back_, back), (front_, front)): im.paste(fn(i, shop).resize((S, S), Image.LANCZOS), (i % 4 * S, i // 4 * S))
        signs.paste(two(i, shop, 1024, 256, 'fascia'), (i % 4 * 1024, i // 4 * 256)); signs.paste(two(i, shop, 384, 256, 'blade'), (i % 4 * 384, 1024 + i // 4 * 256)); signs.paste(two(i, shop, 320, 512, 'board'), (1536 + i % 8 * 320, 1024 + i // 8 * 512))
    back_.save(OUT / 'T_ShopBack46.png'); front_.save(OUT / 'T_ShopFront46.png'); signs.save(OUT / 'T_ShopSign46.png'); mq = Image.new('RGB', (2048, 2048))
    for i, (text, bg, fg) in enumerate(BOARDS):
        im = Image.new('RGB', (4096, 376), bg); d = ImageDraw.Draw(im); [d.ellipse((x - 11, y - 11, x + 11, y + 11), fill=mix(fg, (255, 255, 255), .5)) for x in range(40, 4096, 84) for y in (30, 346)]; q = ' '.join(text); centre(d, q, fit(d, q, (3600, 200)), 2048, 188, fg); mq.paste(im.resize((2048, 256), Image.LANCZOS), (0, i * 256))
    mq.save(OUT / 'T_Marquee46.png'); pal = Image.new('RGB', (64, 64)); [pal.paste(c, (i % 8 * 8, i // 8 * 8, i % 8 * 8 + 8, i // 8 * 8 + 8)) for i, c in enumerate(PALETTE)]; pal.save(OUT / 'T_Palette46.png')
    v = back_.convert('RGBA'); v.alpha_composite(front_); v = v.convert('RGB').resize((1200, 1200)); o = Image.new('RGB', (1200, 1200 + 600 + 300)); o.paste(v, (0, 0)); o.paste(signs.resize((1200, 600)), (0, 1200)); o.paste(mq.resize((1200, 600)).crop((0, 0, 1200, 300)), (0, 1800)); o.save(Path(__file__).parents[2] / 'Saved/Gfx/shops46.jpg')


if __name__ == '__main__': main()
