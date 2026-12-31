"""Twelve original murals and ten faded wall signs for blank building sides (BUILDING_VARIETY_PLAN.md, step 10).
Everything is invented and drawn here with Pillow: no photos, no copied artworks, no real businesses.
  Tools/PhotoAsset/.venv/Scripts/python.exe Tools/Gfx/variety/make_murals47.py
Writes ../Textures/T_Mural47.png (4096 x 4096, sRGB colour, linear alpha), murals47.json and a sheet in Saved/Gfx/variety.
Alpha = how much paint is left. Blend over the wall with it, or ignore it: the colour under worn paint is plain brick."""
import json, math, os, random
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import gaussian_filter

HERE = Path(__file__).resolve().parent; OUT = HERE.parent / 'Textures'; SHEETS = HERE.parents[2] / 'Saved/Gfx/variety'
FONT = Path(os.environ['USERPROFILE']) / 'Epic Games/UE_5.9/Engine/Content/Slate/Fonts'
K = 2048 / 1000                                                          # art is drawn on a 1000 x 1000 board at 2048 pixels
H = lambda s: tuple(int(s[i:i + 2], 16) for i in (0, 2, 4)); mix = lambda a, b, t: tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3)); shade = lambda c, k: tuple(max(0, min(255, int(v * k))) for v in c)
sin, cos, pi = math.sin, math.cos, math.pi


def smooth(p, closed=False, n=14):
    p = [np.array(q, float) for q in p]; m = len(p); out = []
    for i in range(m if closed else m - 1):
        a, b, c, d = (p[(i + j) % m] if closed else p[min(max(i + j, 0), m - 1)] for j in (-1, 0, 1, 2))
        for t in np.linspace(0, 1, n, endpoint=False): out.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return out if closed else out + [p[-1]]


class Board:
    def __init__(s, bg, w=1000, h=1000): s.w, s.h = w, h; s.im = Image.new('RGB', (round(w * K), round(h * K)), bg); s.d = ImageDraw.Draw(s.im)
    def poly(s, p, c): s.d.polygon([(float(x) * K, float(y) * K) for x, y in p], fill=c)
    def blob(s, p, c): s.poly(smooth(p, True), c)
    def rect(s, x0, y0, x1, y1, c, r=0): s.d.rounded_rectangle((x0 * K, y0 * K, x1 * K, y1 * K), r * K, fill=c)
    def oval(s, x, y, rx, ry, c): s.d.ellipse(((x - rx) * K, (y - ry) * K, (x + rx) * K, (y + ry) * K), fill=c)
    def disc(s, x, y, r, c): s.oval(x, y, r, r, c)
    def ring(s, x, y, r, w, c): s.d.ellipse(((x - r) * K, (y - r) * K, (x + r) * K, (y + r) * K), outline=c, width=max(1, round(w * K)))
    def stroke(s, p, w, c, curve=True):
        """Line whose width follows the list w, with round ends."""
        q = smooth(p) if curve and len(p) > 2 else [np.array(a, float) for a in p]; w = [w] * 2 if isinstance(w, (int, float)) else w; ws = np.interp(np.linspace(0, 1, len(q)), np.linspace(0, 1, len(w)), w)
        for i in range(len(q) - 1):
            v = q[i + 1] - q[i]; n = np.array([-v[1], v[0]]) / (np.hypot(*v) + 1e-9); s.poly([q[i] + n * ws[i] / 2, q[i + 1] + n * ws[i + 1] / 2, q[i + 1] - n * ws[i + 1] / 2, q[i] - n * ws[i] / 2], c)
            if ws[i] > 1.5: s.disc(*q[i], ws[i] / 2, c)
        s.disc(*q[-1], ws[-1] / 2, c)
    def wave(s, y, amp, length, phase, c, bottom=1000): s.poly([(x, y + amp * sin(x / length * 2 * pi + phase) + amp * .4 * sin(x / length * 3.3 + phase * 2)) for x in range(-5, 1010, 5)] + [(1005, bottom), (-5, bottom)], c)
    def scallops(s, x, y, w, c, seed=0):
        """Flat-bottomed cloud."""
        r = random.Random(seed); a = x
        while a < x + w: q = w * r.uniform(.10, .17); s.oval(a + q * .6, y - q * .15, q, q * r.uniform(.7, 1), c); a += q * 1.05
        s.rect(x - w * .06, y - w * .03, x + w * 1.1, y + w * .06, c, w * .045)


def ridge(b, y, amp, seed, c, bottom=1000, rough=.55, steps=7):
    r = random.Random(seed); p = [0., 0.]
    p = [r.uniform(-.5, .5), r.uniform(-.5, .5)]; k = 1.
    for _ in range(steps): p = [v for i in range(len(p) - 1) for v in (p[i], (p[i] + p[i + 1]) / 2 + r.uniform(-k, k) * .55)] + [p[-1]]; k *= rough
    pts = [(i * 1000 / (len(p) - 1), y - v * amp) for i, v in enumerate(p)]; b.poly(pts + [(1000, bottom), (0, bottom)], c); return pts


def tide_pools(b):
    r = random.Random(1); b.rect(0, 0, 1000, 1000, H('22303f'))
    for _ in range(150): x, y, q = r.uniform(0, 1000), r.uniform(0, 1000), r.uniform(14, 44); b.blob([(x + q * r.uniform(.7, 1.2) * cos(a), y + q * .7 * r.uniform(.7, 1.2) * sin(a)) for a in np.linspace(0, 2 * pi, 7)[:-1]], r.choice([H('2b3c4d'), H('1b2734'), H('33475a')]))
    pools = [(330, 250, 285, 200), (770, 480, 235, 265), (290, 720, 250, 215), (800, 880, 210, 120), (820, 105, 150, 95)]
    for i, (x, y, rx, ry) in enumerate(pools):
        a = np.linspace(0, 2 * pi, 12)[:-1]; j = [r.uniform(.86, 1.14) for _ in a]
        for k, c in ((1.10, 'e9dcc0'), (1.04, '7fd0c4'), (.94, '38a3a5'), (.78, '1f7a8c'), (.56, '155e75')): b.blob([(x + rx * k * q * cos(t), y + ry * k * q * sin(t)) for t, q in zip(a, j)], H(c))
    def star(x, y, q, rot, c):
        for col, k in ((shade(c, .55), 1.14), (c, 1.)):
            p = []
            for i in range(5): t = rot + i * 2 * pi / 5; p += [(x + q * k * .36 * cos(t - .63), y + q * k * .36 * sin(t - .63)), (x + q * k * .9 * cos(t - .14), y + q * k * .9 * sin(t - .14)), (x + q * k * cos(t), y + q * k * sin(t)), (x + q * k * .9 * cos(t + .14), y + q * k * .9 * sin(t + .14))]
            b.blob(p, col)
        for i in range(5):
            t = rot + i * 2 * pi / 5
            for u in (.18, .34, .5, .66, .8): b.disc(x + q * u * cos(t), y + q * u * sin(t), q * .035, H('ffe9c9'))
    def anem(x, y, q, c, c2):
        for n, k, w, col in ((18, 1., .12, shade(c, .7)), (18, .86, .10, c), (13, .62, .09, c2)): [b.stroke([(x, y), (x + q * k * .6 * cos(t), y + q * k * .6 * sin(t)), (x + q * k * cos(t + .12), y + q * k * sin(t + .12))], [q * w, q * w, q * w * .8], col) for t in np.arange(n) * 2 * pi / n + (0 if k == 1. else .17)]
        b.disc(x, y, q * .34, shade(c, .5)); b.disc(x, y, q * .22, c2)
    def urchin(x, y, q, c): [b.stroke([(x, y), (x + q * cos(t), y + q * sin(t))], [q * .1, q * .02], shade(c, 1.25 if i % 2 else .8)) for i, t in enumerate(np.arange(34) * 2 * pi / 34)]; b.disc(x, y, q * .56, c); [b.disc(x + q * .33 * cos(t), y + q * .33 * sin(t), q * .05, shade(c, 1.6)) for t in np.arange(8) * pi / 4]
    for x, y, a in ((560, 640, 1.9), (595, 655, 1.7), (950, 700, 2.4), (640, 330, 2.2)): b.stroke([(x, y), (x + 60 * cos(a), y - 60), (x + 30 * cos(a) - 30, y - 150), (x + 80 * cos(a), y - 230)], [6, 26, 30, 4], H('7a8b2f'))
    star(300, 240, 165, .35, H('7b3f8c')); star(745, 560, 130, -.2, H('ef6f3c')); star(395, 790, 92, .8, H('e8505b')); star(850, 120, 72, .2, H('f2a541'))
    anem(765, 345, 100, H('62b06a'), H('d8ef9f')); anem(205, 660, 92, H('ee7fa0'), H('ffd6dc')); anem(505, 185, 62, H('62b06a'), H('e6f5b0')); anem(890, 890, 66, H('ee7fa0'), H('fff0e0'))
    urchin(120, 310, 62, H('5b2a86')); urchin(640, 470, 56, H('b8325e')); urchin(245, 850, 58, H('5b2a86')); urchin(715, 860, 50, H('5b2a86'))
    for cx, cy in ((545, 420), (50, 520), (540, 930), (970, 250), (40, 60)):
        for _ in range(11): x, y, t = cx + r.gauss(0, 38), cy + r.gauss(0, 32), r.uniform(0, pi); c, s = cos(t), sin(t); b.blob([(x + 24 * c, y + 24 * s), (x - 9 * s, y + 9 * c), (x - 22 * c, y - 22 * s), (x + 11 * s, y - 11 * c)], r.choice([H('3e5c8a'), H('5579a8'), H('2b3f66')]))


def mountains_rain(b):
    for i, c in enumerate(('dfe7e4', 'cfdedf', 'bdd2d8')): b.rect(0, i * 130, 1000, 1000, H(c))
    b.disc(690, 215, 128, H('f4b860')); b.disc(690, 215, 98, H('f7d08a'))
    def range_(peaks, base, c, snow):
        c = H(c)
        for x, y, w in peaks:
            q = random.Random(int(x)); L = [(x, y)] + [(x - w * t + q.uniform(-9, 9), y + (base - y) * (t ** .9) + q.uniform(-10, 10)) for t in (.2, .42, .66, 1)]; R = [(x, y)] + [(x + w * t + q.uniform(-9, 9), y + (base - y) * (t ** .9) + q.uniform(-10, 10)) for t in (.18, .4, .7, 1)]; b.poly(L + R[::-1], c); mid = [(x, y), (x + 14, y + (base - y) * .3), (x - 16, y + (base - y) * .55), (x + 12, base)]; b.poly(R + mid[::-1], shade(c, .84))
            if snow:
                h = base - y; e = lambda S, t: next((S[i][0] + (S[i + 1][0] - S[i][0]) * (y + h * t - S[i][1]) / (S[i + 1][1] - S[i][1]), y + h * t) for i in range(4) if S[i][1] <= y + h * t <= S[i + 1][1]); k = snow; l0, r0 = e(L, k), e(R, k * .9)
                b.poly([(x, y), L[1], l0, (x + (l0[0] - x) * .62, y + h * k * .74), (x + (l0[0] - x) * .36, y + h * k * 1.12), (x - 4, y + h * k * .72)] if L[1][1] < l0[1] else [(x, y), l0, (x + (l0[0] - x) * .6, y + h * k * .72), (x + (l0[0] - x) * .34, y + h * k * 1.15), (x - 4, y + h * k * .75)], H('f6f8f3'))
                b.poly([(x, y), (x - 4, y + h * k * .75), (x + (r0[0] - x) * .34, y + h * k * 1.05), (x + (r0[0] - x) * .62, y + h * k * .68), r0] + ([R[1]] if R[1][1] < r0[1] else []), H('cfdfe6'))
        b.rect(0, base - 12, 1000, 1000, c)
    range_([(110, 330, 230), (900, 305, 240), (520, 250, 260)], 560, '8fb4c6', .36); range_([(300, 335, 260), (745, 385, 250), (-10, 430, 200)], 640, '5f91ae', .30); range_([(120, 505, 220), (560, 500, 260), (960, 520, 220)], 720, '37688a', 0)
    for x, y, w, sd in ((40, 330, 330, 4), (560, 440, 380, 5), (-60, 560, 300, 6), (330, 610, 260, 9)): b.scallops(x, y, w, H('eef2ee'), sd); b.scallops(x + 24, y + 13, w * .8, H('d7e2e3'), sd + 1)
    r = random.Random(7)
    for lay, c, y0 in ((0, '24506b', 745), (1, '173a50', 790)):
        for i in range(34): x = i * 31 + r.uniform(-8, 8) - 10; h = r.uniform(70, 135) * (1 + lay * .15); [b.poly([(x, y0 - h + k * h * .2), (x + h * (.09 + .055 * k), y0 - h + (k + 2.0) * h * .2), (x - h * (.09 + .055 * k), y0 - h + (k + 2.0) * h * .2)], H(c)) for k in range(4)]
        b.rect(0, y0 - 10, 1000, 1000, H(c))
    for i, c in enumerate(('2c6e8f', '3b86a4', '5aa3b8', '86c2cb')): b.wave(815 + i * 48, 9, 330 - i * 40, i * 1.7, H(c))
    for i in range(9): w = 130 - i * 10; b.rect(690 - w * r.uniform(.5, 1), 830 + i * 19, 690 + w * r.uniform(.5, 1), 838 + i * 19, H('f7c97a'), 4)
    for i in range(120): x, y = r.uniform(-60, 1040), r.uniform(-30, 980); L = r.uniform(40, 95); b.stroke([(x, y), (x - L * .32, y + L)], [2.2, 5], H('f7faf7') if i % 3 else H('214a63'))


def heron(b):
    for i, c in enumerate(('f6d9a8', 'f5c78c', 'f0aa73')): b.rect(0, i * 170, 1000, 1000, H(c))
    b.disc(610, 330, 265, H('e4572e')); b.disc(610, 330, 215, H('ee6c3f'))
    ridge(b, 545, 90, 5, H('c98a72'), 1000); ridge(b, 610, 60, 15, H('8f6a74'), 1000)
    for i, c in enumerate(('2a6f7f', '1f5a6b', '184856', '123643')): b.wave(660 + i * 85, 9, 360 - i * 45, i * 2.1, H(c))
    r = random.Random(3)
    for i in range(13): w = 210 - i * 12; y = 675 + i * 24; b.rect(610 - w * r.uniform(.4, 1), y, 610 + w * r.uniform(.4, 1), y + 9, H('ee7f52'), 4)
    leg = H('2b2a33')
    for p in ([(545, 640), (530, 765), (548, 910)], [(615, 650), (640, 770), (612, 915)]):
        b.stroke(p, [20, 11, 10], leg, False); b.disc(*p[1], 11, leg); x, y = p[2]; [b.stroke([(x, y), (x + dx, y + 12)], [8, 4], leg) for dx in (-46, -20, 30)]
    blue, mid, dark, pale = H('6d8fa8'), H('4d6f8c'), H('26384d'), H('eef0ea')
    b.blob([(385, 520), (425, 440), (520, 425), (640, 480), (745, 585), (850, 735), (720, 712), (590, 690), (470, 650), (402, 590)], blue)
    for i in range(6): t = i / 5; x, y = 500 + 95 * t, 500 + 62 * t; b.blob([(x, y), (x + 95, y + 38), (x + 205 + 28 * t, y + 150 + 10 * t), (x + 110, y + 118), (x + 25, y + 62)], [mid, dark, shade(blue, 1.18), mid, dark, shade(mid, .8)][i])
    b.blob([(420, 450), (520, 432), (615, 480), (590, 545), (500, 545), (430, 520)], shade(blue, 1.18))
    neck = [(430, 545), (372, 455), (420, 375), (462, 300), (425, 222), (352, 196)]; b.stroke(neck, [104, 78, 58, 50, 50, 58], shade(blue, 1.22)); b.stroke([(x - 9, y + 3) for x, y in neck], [60, 34, 24, 20, 20, 24], pale)
    for t in range(6): x, y = np.array(smooth(neck))[8 + t * 9]; b.stroke([(x - 12, y - 6), (x - 7, y + 14)], [7, 3], dark)
    for i in range(5): b.stroke([(405 + i * 12, 560), (395 + i * 10, 630), (408 + i * 11, 690 - i * 10)], [15, 9, 2], pale if i % 2 else shade(blue, 1.3))
    b.oval(345, 190, 54, 35, pale); b.poly([(318, 166), (322, 214), (80, 226)], H('f2b134')); b.poly([(318, 192), (322, 214), (80, 226)], H('c98420')); b.stroke([(300, 168), (365, 160), (450, 190), (560, 262)], [6, 30, 17, 2], dark); b.stroke([(380, 170), (460, 215), (520, 290)], [14, 9, 2], dark); b.disc(333, 186, 11, H('f2d13c')); b.disc(331, 186, 5.5, H('15151c'))
    for side in (0, 1):
        for i in range(17):
            x = (-10 + i * 15) if not side else (790 + i * 14); y = 1000; h = r.uniform(230, 500) * (1 - .3 * (i / 17 if not side else 1 - i / 17)); lean = r.uniform(-50, 50); c = r.choice([H('0f2a33'), H('2f5d50'), H('4f7f5b')]); b.stroke([(x, y), (x + lean * .3, y - h * .55), (x + lean, y - h)], [15, 10, 2], c)
            if i % 3 == 0: b.stroke([(x + lean * .8, y - h * .86), (x + lean, y - h)], [17, 17], H('6b3f2a'))


def cedar_roots(b):
    b.rect(0, 0, 1000, 1000, H('f2e3c2')); b.disc(500, 200, 230, H('f3bf5c')); b.disc(500, 200, 172, H('f7d485'))
    r = random.Random(11); ridge(b, 330, 90, 3, H('9db8a5'), 600); ridge(b, 385, 60, 8, H('6f9a8a'), 600)
    soil = ('3e2a2a', '5b3a30', '7a4b36', '94603f', 'ad7b4d'); ys = (440, 555, 665, 780, 895)
    for i, (y, c) in enumerate(zip(ys, soil)): b.wave(y, 13, 520 - i * 50, i * 1.3, H(c))
    b.poly([(x, 440 + 13 * sin(x / 520 * 2 * pi) + 5 * sin(x / 520 * 3.3)) for x in range(0, 1001, 5)] + [(x, 420 + 10 * sin(x / 300 * 2 * pi)) for x in range(1000, -1, -5)], H('4f8a5b'))
    for _ in range(52):
        x, y, q = r.uniform(0, 1000), r.uniform(500, 985), r.uniform(9, 30); a = np.linspace(0, 2 * pi, 7)[:-1]; b.blob([(x + q * r.uniform(.8, 1.2) * cos(t), y + q * .62 * r.uniform(.8, 1.2) * sin(t)) for t in a], r.choice([H('d9b88a'), H('5e8c8a'), H('c96f4a'), H('8fb3a5'), H('efd9ae')]))
    bark, lite = H('b5482f'), H('e07a4a')
    def root(x, y, a, L, w, n):
        p = [(x, y)]
        for k in range(4): a += r.uniform(-.32, .32); a += (pi / 2 - a) * .06; x += cos(a) * L / 4; y += sin(a) * L / 4; p.append((x, y))
        b.stroke(p, [w, w * .62], bark); b.stroke([(u - w * .14, v - w * .1) for u, v in p], [w * .26, w * .14], lite)
        if n: [root(*p[-1], a + d, L * r.uniform(.68, .86), w * .6, n - 1) for d in ((-.42, .38) if n % 2 else (-.5, .06, .52))]
    for a, w in ((.30, 52), (.72, 56), (1.15, 60), (1.57, 62), (1.98, 60), (2.42, 56), (2.84, 52)): root(500 + 70 * cos(a), 432, a, 172, w, 3)
    b.blob([(455, -40), (545, -40), (548, 150), (562, 300), (625, 440), (590, 505), (500, 480), (410, 505), (375, 440), (438, 300), (452, 150)], bark)
    for dx in (-30, -12, 8, 27): b.stroke([(500 + dx * .8, -20), (500 + dx, 180), (500 + dx * 1.15, 320), (500 + dx * 2.6, 465)], [7, 8, 11, 4], lite if dx % 4 == 0 else shade(bark, .66))
    g = [H('1b5245'), H('2b7358'), H('4f9a68')]
    for k, (y, L) in enumerate(((255, 300), (180, 345), (100, 330), (20, 300), (-60, 250))):
        for sg in (-1, 1):
            for lay in range(3):
                l2 = L * (1 - .2 * lay); y2 = y - 14 * lay; n = 9; top = [(500 + sg * 12, y2 - 30), (500 + sg * l2 * .45, y2 - 12), (500 + sg * l2, y2 + 62)]; low = []
                for j in range(n): u = 1 - (j + .5) / n; x = 500 + sg * l2 * u; base = y2 - 4 + 66 * u ** 1.6; low += [(500 + sg * l2 * (u + .5 / n), base + 6), (x + sg * 7, base + (58 - 13 * lay) * (.55 + .45 * sin(pi * min(1, u + .15))))]
                b.poly(smooth(top) + low + [(500 + sg * 12, y2 + 4)], g[lay])
            b.stroke([(500 + sg * 20, y - 44), (500 + sg * L * .4, y - 32), (500 + sg * L * .74, y)], [9, 6, 2], shade(bark, .72))
    b.poly([(462, -40), (538, -40), (545, 150), (556, 300), (444, 300), (455, 150)], bark); [b.stroke([(500 + dx * .8, -20), (500 + dx, 180), (500 + dx * 1.1, 305)], [7, 8, 10], lite if dx % 4 == 0 else shade(bark, .66)) for dx in (-30, -12, 8, 27)]
    b.stroke([(700, 640), (735, 620), (770, 640), (805, 620), (835, 636)], [9, 13, 13, 12, 6], H('f0a7a0'))


def cargo_cranes(b):
    for i, c in enumerate(('2b2350', '4a2c66', '78366f', 'ad4469', 'd95f5b', 'ef8551', 'f7ae5c', 'fbd07c')): b.rect(0, i * 78, 1000, 1000, H(c))
    b.disc(330, 560, 118, H('fff0bf')); ridge(b, 600, 55, 14, H('8a4a78'), 760); ridge(b, 640, 38, 24, H('5f3a6f'), 760)
    navy, steel = H('171a36'), H('f04e37')
    def crane(x, y, s, c, up=False):
        L = lambda p, w: b.stroke([(x + u * s, y + v * s) for u, v in p], w * s, c, False)
        for u in (0, 150): L([(u, 0), (u + 6, -330)], 17)
        for u in (52, 202): L([(u, -6), (u - 2, -326)], 9)
        L([(-10, -120), (160, -120)], 14); L([(0, -120), (150, -320)], 8); L([(-150, -330), (250, -330)], 22); L([(60, -330), (95, -495)], 14); L([(150, -330), (95, -495)], 12)
        end = (-390, -330) if not up else (-250, -640); L([(-20, -330), end], 16); L([(95, -495), ((-20 + end[0] * 1.6) / 2.6, (-330 + end[1] * 1.6) / 2.6)], 6); L([(95, -495), end], 5); L([(95, -495), (250, -330)], 6)
        for t in np.linspace(.12, .92, 8): u, v = -20 + (end[0] + 20) * t, -330 + (end[1] + 330) * t; L([(u, v), (u + 18, v - 22)], 5)
        b.rect(x + 175 * s, y - 372 * s, x + 245 * s, y - 335 * s, c, 4)
        if not up: L([(-250, -330), (-250, -190)], 3); L([(-232, -330), (-232, -190)], 3); b.rect(x - 292 * s, y - 192 * s, x - 192 * s, y - 150 * s, H('f7ae5c'), 2)
    crane(770, 735, .62, H('4b2f66'), True); crane(560, 745, .72, H('3a2759'), True); crane(720, 790, 1.12, navy)
    b.rect(0, 770, 1000, 1000, H('22254a'))
    for i in range(11): r = random.Random(i); w = 170 - i * 9; b.rect(330 - w * r.uniform(.4, 1), 782 + i * 11, 330 + w * r.uniform(.4, 1), 788 + i * 11, H('f7ae5c') if i % 2 else H('ef8551'), 3)
    b.poly([(-10, 742), (420, 742), (470, 700), (520, 700), (470, 850), (-10, 850)], H('10132b')); b.poly([(-10, 822), (479, 822), (470, 850), (-10, 850)], steel); b.rect(40, 560, 150, 742, H('f6e7c8'), 3); b.rect(30, 540, 160, 566, H('f6e7c8'), 3); [b.rect(52 + i * 24, 580, 68 + i * 24, 596, navy) for i in range(4)]; b.rect(70, 500, 110, 545, steel)
    r = random.Random(5); cols = [H(c) for c in ('e4572e', 'f2a541', '2a9d8f', '3d6fa5', 'f6e7c8', 'b83b5e', '6fb1a0')]
    def box(x, y, w, h): c = r.choice(cols); b.rect(x, y, x + w - 3, y + h - 3, c); [b.rect(x + w * t, y + 5, x + w * t + 3, y + h - 8, shade(c, .78)) for t in np.linspace(.1, .86, 7)]; b.rect(x, y + h - 8, x + w - 3, y + h - 3, shade(c, .6))
    for i in range(3): [box(172 + i * 86, 742 - 38 * (j + 1), 84, 38) for j in range(r.randint(2, 4))]
    b.rect(0, 905, 1000, 1000, H('0e1024'))
    for row in range(3):
        for i in range(8): x = -40 + i * 134 + row * 30; (box(x, 950 - row * 52, 132, 52) if row == 0 or r.random() < (.75, .55)[row - 1] else None)
    b.rect(0, 1000 - 6, 1000, 1000, navy)
    for x, y in ((120, 190), (205, 232), (275, 178), (180, 290)): b.stroke([(x - 30, y - 10), (x - 12, y - 17), (x, y), (x + 14, y - 17), (x + 32, y - 8)], [2, 8, 8, 8, 2], H('fbd07c'))


def salmon_run(b):
    b.rect(0, 0, 1000, 1000, H('0f4c5c')); pal = [H(c) for c in ('136f7f', '1b8a99', '0d3f52', '2aa6ac', '116073', '74cfc6')]
    path = lambda x, o: 1000 * (o + .16 * sin(x * 2 * pi * .9 + .5) + .055 * sin(x * 2 * pi * 2.1))
    for i in range(24):
        o = -.35 + i * .075; w = (.052, .030, .044, .016, .036, .012)[i % 6]; b.poly([(t * 1000, path(t, o)) for t in np.linspace(-.02, 1.02, 90)] + [(t * 1000, path(t, o + w)) for t in np.linspace(1.02, -.02, 90)], pal[i % 6])
    r = random.Random(4)
    for x, y, q in ((90, 910, 95), (300, 965, 70), (930, 935, 105), (905, 70, 80), (60, 85, 70)): b.blob([(x + q * r.uniform(.85, 1.1) * cos(t), y + q * .62 * r.uniform(.85, 1.1) * sin(t)) for t in np.linspace(0, 2 * pi, 8)[:-1]], H('5c6b73')); b.blob([(x - q * .1 + q * .72 * cos(t), y - q * .12 + q * .38 * sin(t)) for t in np.linspace(0, 2 * pi, 8)[:-1]], H('86959b'))
    def fish(x, y, L, a, bend, red, green):
        def T(u, v): v2 = v + bend * (u * u - .15) * .9; return x + L * (u * cos(a) - v2 * sin(a)), y + L * (u * sin(a) + v2 * cos(a))
        B = lambda p, c: b.poly([T(*q) for q in smooth(p, True)], c); S = lambda p, w, c: b.stroke([T(*q) for q in p], [k * L for k in w], c)
        B([(-.40, -.03), (-.60, -.17), (-.53, 0), (-.60, .17), (-.40, .03)], shade(red, .62)); [S([(-.42, 0), (-.57, k)], [.012, .006], shade(red, 1.1)) for k in (-.11, -.05, .05, .11)]
        B([(.10, -.13), (-.02, -.235), (-.13, -.20), (-.12, -.10)], shade(red, .62)); B([(-.27, -.07), (-.35, -.125), (-.33, -.05)], shade(red, .62)); B([(-.16, .10), (-.26, .20), (-.30, .07)], shade(red, .62)); B([(.02, .13), (-.09, .225), (-.10, .11)], shade(red, .62))
        B([(.50, -.005), (.40, -.085), (.22, -.145), (.02, -.155), (-.22, -.085), (-.42, -.035), (-.42, .035), (-.22, .08), (.02, .145), (.22, .13), (.40, .075)], red); B([(.30, .115), (.05, .135), (-.25, .072), (-.40, .03), (-.2, .035), (.05, .07), (.25, .07)], shade(mix(red, (255, 220, 190), .45), 1.05))
        B([(.24, -.14), (.40, -.088), (.52, -.012), (.565, .035), (.53, .045), (.49, .015), (.40, .025), (.51, .062), (.42, .088), (.24, .128), (.285, 0)], green); S([(.255, -.115), (.292, 0), (.255, .108)], [.012, .014, .01], shade(green, .5)); b.disc(*T(.39, -.035), L * .021, H('f6e7a8')); b.disc(*T(.393, -.035), L * .011, H('101820'))
        B([(.22, .06), (.10, .17), (.05, .13), (.14, .055)], shade(red, .7)); q = random.Random(int(x)); [b.disc(*T(q.uniform(-.3, .2), q.uniform(-.115, -.045) * (1 if True else 0)), L * .008, shade(red, .42)) for _ in range(20)]
        S([(-.38, 0), (-.1, -.01), (.22, -.01)], [.004, .008, .008], shade(red, .7))
    for x, y, L, a, bd, c in ((190, 850, 330, -.55, .5, 0), (600, 885, 340, -.30, -.4, 1), (150, 500, 320, -.85, -.4, 1), (845, 690, 330, -.70, .5, 0), (490, 600, 420, -.62, .5, 1), (300, 215, 340, -.70, .5, 0), (690, 330, 390, -.48, -.45, 1), (640, 80, 270, -.25, .4, 0)): fish(x, y, L, a, bd, H('d8372f') if c else H('ec5b3b'), H('3f7d4f') if c else H('56935a'))
    for _ in range(46): x, y, q = r.uniform(0, 1000), r.uniform(0, 1000), r.uniform(3, 11); b.ring(x, y, q, 2.6, H('d9f5ee'))


def bicycles(b):
    for i, c in enumerate(('f7c948', 'f6b73c', 'f29e38')): b.rect(0, i * 130, 1000, 1000, H(c))
    b.disc(770, 170, 105, H('fff1c9')); ridge(b, 330, 80, 41, H('6bb7ae'), 700); ridge(b, 385, 50, 42, H('3f958f'), 700); b.rect(0, 415, 1000, 700, H('2a7f97')); [b.wave(440 + i * 34, 5, 200, i * 2., H(('3a93a8', '236d85')[i % 2])) for i in range(5)]
    for y, h, c in ((585, 90, 'e9e1cf'), (640, 200, '39566b'), (795, 90, 'e2543f'), (845, 200, '223645')): b.poly([(0, y + 40), (1000, y - 30), (1000, y + h), (0, y + h + 70)], H(c))
    for i in range(8): x = 30 + i * 135; b.poly([(x, 762 - x * .07), (x + 70, 757 - x * .07), (x + 72, 768 - x * .07), (x + 2, 773 - x * .07)], H('f7e9c5'))
    def bike(x, y, s, c, tyre, rim, basket=None):
        P = lambda u, v: (x + u * s, y + v * s); Ln = lambda p, w, k: b.stroke([P(*q) for q in p], w * s, k, False); F, R, BB, HT, ST = (128, 0), (-128, 0), (-22, 6), (92, -128), (-58, -118)
        for w in (F, R): b.ring(*P(*w), 92 * s, 13 * s, tyre); b.ring(*P(*w), 80 * s, 5 * s, rim); [b.stroke([P(*w), P(w[0] + 78 * cos(t), w[1] + 78 * sin(t))], 1.7 * s, rim) for t in np.arange(16) * pi / 8]; b.disc(*P(*w), 9 * s, tyre)
        for p in ([R, BB], [R, ST]): Ln(p, 7, shade(c, .75))
        Ln([BB, (-68, -150)], 9, c); Ln([BB, (86, -108)], 11, c); Ln([ST, HT], 10, c); Ln([(88, -150), HT, (100, -88), F], 9, c); Ln([(-68, -150), (-73, -168)], 6, tyre); b.poly([P(*q) for q in smooth([(-112, -178), (-70, -182), (-32, -174), (-38, -166), (-80, -164), (-108, -166)], True)], tyre)
        Ln([(88, -150), (83, -172)], 7, tyre); b.stroke([P(*q) for q in ((83, -172), (112, -180), (134, -160), (118, -140))], 8 * s, tyre); b.ring(*P(*BB), 23 * s, 6 * s, tyre); Ln([(-22, 28), R], 3, tyre); Ln([(-22, -16), R], 3, tyre); Ln([(-36, -24), (-8, 36)], 7, tyre); Ln([(-50, -26), (-22, -24)], 7, tyre); Ln([(-22, 38), (8, 36)], 7, tyre)
        if basket: b.poly([P(100, -146), P(166, -146), P(156, -92), P(108, -92)], H('b9793f')); [Ln([(103 + k * 13, -144), (110 + k * 10, -94)], 3, H('8b562a')) for k in range(5)]; [b.disc(*P(108 + k * 13, -156 - 10 * (k % 2)), 14 * s, cc) for k, cc in enumerate((H('ef6f8a'), H('fff1c9'), H('e2543f'), H('fff1c9'), H('ef6f8a')))]
    bike(255, 610, .86, H('fff1c9'), H('16303d'), H('9fd3cd')); bike(745, 575, .86, H('e2543f'), H('16303d'), H('fff1c9')); bike(480, 850, 1.62, H('19b5a5'), H('0f1f29'), H('fff1c9'), True)


def umbrellas(b):
    b.rect(0, 0, 1000, 1000, H('243447'))
    for i in range(6): b.poly([(-80 + i * 210, -10), (40 + i * 210, -10), (240 + i * 210, 1010), (120 + i * 210, 1010)], H('d5dbd9') if i % 2 else H('2d4259'))
    r = random.Random(9); pal = [('e63946', 'f3727b'), ('f4a261', 'f9c795'), ('2a9d8f', '5fc3b6'), ('e9c46a', 'f6dd9b'), ('3d5a98', '6d8ac6'), ('f1faee', 'cfdcd8'), ('b5489a', 'd98cc6'), ('ef7d32', 'f7aa74'), ('14202b', '3a4c5c')]; pts = []
    for _ in range(9000):
        q = r.choice((132, 112, 96, 80, 66)); x, y = r.uniform(-30, 1030), r.uniform(-30, 1030)
        if all(math.hypot(x - a, y - c) > (q + d) * .84 for a, c, d in pts): pts.append((x, y, q))
    r.shuffle(pts)
    for x, y, q in pts: b.poly([(x + 20 + q * 1.02 * cos(t), y + 28 + q * 1.02 * sin(t)) for t in np.arange(16) * pi / 8], H('111c27'))
    last = None
    for i, (x, y, q) in enumerate(pts):
        c = r.choice([p for p in pal if p != last]); last = c; A, B = H(c[0]), H(c[1]); t0 = r.uniform(0, pi / 4); kind = r.randrange(4); P = lambda t, k=1.: (x + q * k * cos(t), y + q * k * sin(t))
        for j in range(8):
            a, e = t0 + j * pi / 4, t0 + (j + 1) * pi / 4; m = (a + e) / 2; lightness = 1 + .20 * cos(m + 2.3); col = (B if j % 2 else A) if kind == 0 else A; edge = [P(a), P(a * .7 + m * .3, .962), P(m, .945), P(e * .7 + m * .3, .962), P(e)]; b.poly([(x, y)] + edge, shade(col, lightness))
            if kind == 1: b.poly([P(a, .98), P(m, .93), P(e, .98), P(e, .78), P(m, .73), P(a, .78)], shade(B, lightness))
            if kind == 2: b.disc(*P(m, .62), q * .085, shade(B, lightness)); b.disc(*P(m, .34), q * .05, shade(B, lightness))
        for j in range(8): b.stroke([(x, y), P(t0 + j * pi / 4)], [q * .035, q * .02], shade(A, .62)); b.disc(*P(t0 + j * pi / 4), q * .03, H('f7f3e6'))
        b.disc(x, y, q * .075, shade(A, .5)); b.disc(x - q * .015, y - q * .02, q * .04, H('f7f3e6'))
    for _ in range(95): x, y, L = r.uniform(0, 1000), r.uniform(-20, 980), r.uniform(18, 44); b.stroke([(x, y), (x - L * .3, y + L)], [1.5, 4.5], H('e8f4f6'))


def whale(b):
    for i, c in enumerate(('8fd6d2', '5dbcc4', '349fb5', '2183a3', '2183a3', '2b93ad', '3aa3b3', '54b3b5')): b.wave(-60 + i * 128, 16, 620, i * 1.1, H(c)) if i else b.rect(0, 0, 1000, 1000, H(c))
    for x0, x1, w in ((120, -60, 60), (330, 240, 90), (610, 640, 70), (840, 980, 85)):
        L = Image.new('L', b.im.size, 0); ImageDraw.Draw(L).polygon([(x0 * K, 0), ((x0 + w) * K, 0), ((x1 + w * 2.1) * K, 1010 * K), (x1 * K, 1010 * K)], fill=46); b.im.paste(Image.new('RGB', b.im.size, H('c9f2e6')), (0, 0), L)
    b.d = ImageDraw.Draw(b.im); r = random.Random(2); back, belly, line = H('1d2b45'), H('e6eee6'), H('8aa7b5')
    spine = np.array(smooth([(800, 905), (742, 780), (640, 640), (520, 520), (425, 400), (365, 270), (350, 135)], n=20)); s = np.linspace(0, 1, len(spine)); hw = np.interp(s, [0, .1, .25, .42, .6, .76, .88, .96, 1], [16, 24, 58, 104, 134, 136, 108, 62, 18]); hw = gaussian_filter(hw, 3); v = np.gradient(spine, axis=0); nrm = np.stack([-v[:, 1], v[:, 0]], 1) / np.hypot(*v.T)[:, None]
    off = lambda k, a=0, e=None: [spine[i] + nrm[i] * hw[i] * k for i in range(a, e or len(spine))]
    b.blob([(805, 885), (700, 905), (575, 965), (640, 868), (735, 838), (800, 850)], back); b.blob([(795, 885), (870, 940), (965, 990), (960, 880), (890, 800), (800, 850)], back); b.blob([(780, 868), (700, 885), (625, 930), (690, 872)], shade(back, 1.6)); b.blob([(825, 880), (890, 915), (935, 950), (915, 880)], shade(back, 1.6))
    b.blob([(520, 420), (610, 400), (730, 330), (850, 215), (872, 235), (800, 370), (680, 480), (560, 535)], shade(back, .75))
    b.poly(off(1) + off(-1)[::-1], back); n = len(spine); side = -1; a = int(n * .30)
    b.poly(off(side * 1.0, a) + [q for q in reversed([spine[i] + nrm[i] * hw[i] * side * np.interp(i, [a, a + 18, n - 14, n - 1], [1, .34, .10, .05]) for i in range(a, n)])], belly)
    for k in np.linspace(.26, .92, 8): q = off(side * k, a + 14 + int((1 - k) * 10), n - 5); b.stroke(q[::4], [2, 5, 5, 2], line)
    b.stroke(off(side * .10, int(n * .80), n), [3, 8, 6], H('0c1424')); e = spine[int(n * .80)] + nrm[int(n * .80)] * 6; b.disc(*e, 11, belly); b.disc(*e, 7, H('0c1424'))
    b.blob([(330, 430), (250, 470), (150, 590), (95, 745), (118, 752), (190, 690), (300, 610), (405, 540)], back); b.blob([(330, 465), (255, 505), (170, 615), (125, 715), (200, 645), (300, 575), (370, 520)], belly); [b.disc(150 - i * 11 + 118 * (1 - i / 6), 590 + i * 26 - 105 * (1 - i / 6), 9, back) for i in range(6)]
    q = off(1.0); i = int(n * .36); x, y = q[i]; b.blob([(x - 22, y + 28), (x + 40, y - 8), (x + 34, y - 40), (x - 38, y - 50)], back)
    for _ in range(60): i = r.randrange(int(n * .70), n - 4); k = r.uniform(.15, .9); p = spine[i] + nrm[i] * hw[i] * k; b.disc(*p, r.uniform(2.5, 6), H('b9cdd2'))
    for _ in range(70): t = r.random(); x, y, w = 345 + r.gauss(0, 25 + 130 * t), 120 - 100 * t + r.uniform(-30, 30), r.uniform(4, 17); b.ring(x, y, w, 3, H('effbf4'))
    for i in range(34): t = r.uniform(0, 2 * pi); d = 95 * r.random() ** .5; x, y = 180 + d * 1.5 * cos(t), 285 + d * .6 * sin(t); b.poly([(x + 15, y), (x, y - 5), (x - 11, y), (x - 19, y - 7), (x - 19, y + 7), (x - 11, y), (x, y + 5)], H('f6c453') if i % 4 else H('fff0bf'))
    for i in range(12): x = i * 92 + r.uniform(-20, 20); (abs(x - 850) > 130 or True) and b.stroke([(x, 1005), (x + 22, 950), (x - 14, 905), (x + 12, 1000 - r.uniform(110, 190))], [14, 24, 20, 3], r.choice([H('1c5a58'), H('1f6b5c'), H('0f4a55')]))


def sea_to_sky(b):
    n = 8; u = 1000 / n; r = random.Random(16); sky = [H(c) for c in ('f9e2ae', 'fbc78d', 'f2a37e', 'a7d3c7')]; mtn = [H(c) for c in ('1f4e79', '2f6f9f', '5fa1c4', '183a5a', 'f4f1e6')]; tree = [H(c) for c in ('1f6f5c', '2f8f6b', '88b04b', '14493f')]; sea = [H(c) for c in ('0f5e78', '1b86a0', '4fb3bf', '0b3f56', 'f4f1e6')]
    for j in range(n):
        for i in range(n):
            x, y = i * u, j * u; pal = sky if j < 2 else mtn if j < 4 else tree if j < 5 else sea; q = pal[:4]; a, c = r.sample(q, 2); b.rect(x, y, x + u + 1, y + u + 1, a)
            if j < 2: k = r.randrange(4); b.d.pieslice(((x - u * (k % 2)) * K, (y - u * (k // 2)) * K, (x + u * (2 - k % 2)) * K, (y + u * (2 - k // 2)) * K), *((180, 270) if k == 0 else (270, 360) if k == 1 else (90, 180) if k == 2 else (0, 90)), fill=c) if r.random() < .75 else None
            elif j == 4: [b.poly([(x + u * (.25 + .5 * h), y + u * t), (x + u * .5 * (h + 1), y + u * (t + .5)), (x + u * .5 * h, y + u * (t + .5))], c) for h in (0, 1) for t in (0, .5)]
            elif j > 4:
                if (i + j) % 2: [b.d.pieslice(((x + u * .5 * h) * K, (y + u * (.5 * t + .0)) * K, (x + u * .5 * (h + 1)) * K, (y + u * (.5 * t + .5)) * K), 180, 360, fill=c) for h in (0, 1) for t in (0, 1)]
                else: b.d.pieslice((x * K, (y - u * .5) * K, (x + u) * K, (y + u * .5) * K), 0, 180, fill=c); b.d.pieslice((x * K, (y + u * .0) * K, (x + u) * K, (y + u) * K), 0, 180, fill=c) if r.random() < .5 else None
    b.disc(u * 6, u * 1.5, u * 1.18, H('e4572e')); b.d.pieslice(((u * 6 - u * .82) * K, (u * 1.5 - u * .82) * K, (u * 6 + u * .82) * K, (u * 1.5 + u * .82) * K), 180, 360, fill=H('f6b042'))
    for cx, w, top in ((1.5, 2.0, 1.4), (6.2, 1.8, 2.1), (3.8, 2.8, .35)):
        a, base = cx * u, 4 * u; w *= u; y = top * u; b.poly([(a, y), (a, base), (a - w, base)], H('2f6f9f')); b.poly([(a, y), (a + w, base), (a, base)], H('163a5c')); b.poly([(a, y), (a, y + (base - y) * .72), (a - w * .36, base)], H('5fa1c4')) if False else None
        f = .36; h = (base - y) * f; b.poly([(a, y), (a - w * f, y + h), (a - w * f * .62, y + h * .84), (a - w * f * .34, y + h * 1.18), (a, y + h * .86)], H('fbf7ea')); b.poly([(a, y), (a + w * f, y + h), (a + w * f * .6, y + h * .86), (a + w * f * .3, y + h * 1.2), (a, y + h * .86)], H('b9d3df')); b.poly([(a, y + h * 1.5), (a - w * .62, base), (a - w * .28, base)], H('5fa1c4')); b.poly([(a, y + h * 1.7), (a + w * .25, base), (a + w * .5, base)], H('24557f'))
    road = [(5.3, 8.1), (3.4, 7.1), (4.9, 6.2), (3.5, 5.4), (4.25, 4.75), (3.8, 4.05)]; p = [(a * u, c * u) for a, c in road]; b.stroke(p, [92, 66, 46, 30, 19, 7], H('fbf7ea')); b.stroke(p, [74, 52, 35, 22, 13, 4], H('e4572e')); q = smooth(p); [b.stroke([q[i], q[i + 2]], [w := 8 * (1 - i / len(q)) + 1, w], H('fbf7ea')) for i in range(2, len(q) - 12, 5)]


def blossoms(b):
    for i, c in enumerate(('5cc0c0', '4bb0b8', '3a9cab')): b.wave(-20 + i * 340, 22, 700, i * 2.3, H(c)) if i else b.rect(0, 0, 1000, 1000, H(c))
    b.disc(640, 330, 250, H('fff3d6')); r = random.Random(23); bark, hi = H('3b2230'), H('7a4650'); tips = []
    def branch(x, y, a, L, w, n):
        p = [(x, y)]
        for _ in range(3): a += r.uniform(-.3, .3); x += cos(a) * L / 3; y += sin(a) * L / 3; p.append((x, y))
        b.stroke(p, [w, w * .66], bark); w > 9 and b.stroke([(u - w * .18, v - w * .16) for u, v in p], [w * .2, w * .12], hi); tips.extend(p[1:] if n < 3 else p[2:])
        if n: [branch(x, y, a + d * r.uniform(.8, 1.2), L * r.uniform(.68, .85), w * .64, n - 1) for d in ((-.55, .45) if n % 2 else (-.4, .62))]
    branch(-20, 1010, -.98, 330, 74, 5); branch(230, 700, -.15, 250, 32, 4); branch(-20, 300, -.12, 190, 26, 3)
    tips = [t for t in tips if -20 < t[0] < 1020 and -20 < t[1] < 1020]; pal = [('f58ea8', 'd6486f'), ('fbc4cf', 'e8718f'), ('fde3e4', 'f08aa2'), ('ef6c8f', 'b52e5a')]
    def flower(x, y, q, t0, c):
        A, B = H(c[0]), H(c[1])
        for j in range(5):
            t = t0 + j * 2 * pi / 5; R = lambda d, o: (x + q * (d * cos(t) - o * sin(t)), y + q * (d * sin(t) + o * cos(t))); b.blob([R(.08, 0), R(.45, .36), R(.86, .36), R(1.0, .13), R(.88, 0), R(1.0, -.13), R(.86, -.36), R(.45, -.36)], shade(A, 1 - .06 * (j % 2))); b.blob([R(.1, 0), R(.4, .1), R(.6, 0), R(.4, -.1)], B)
        for j in range(9): t = t0 + j * 2 * pi / 9 + .2; b.stroke([(x, y), (x + q * .36 * cos(t), y + q * .36 * sin(t))], q * .03, H('fff3d6')); b.disc(x + q * .38 * cos(t), y + q * .38 * sin(t), q * .05, H('f7b32b'))
        b.disc(x, y, q * .1, B)
    r.shuffle(tips); put = []
    for lay, (cnt, lo, hi2) in enumerate(((90, 24, 40), (70, 34, 58), (26, 62, 92))):
        k = 0
        for x, y in tips * 3:
            x += r.gauss(0, 30); y += r.gauss(0, 30); q = r.uniform(lo, hi2)
            if k >= cnt: break
            if lay == 0 or all(math.hypot(x - a, y - c) > (q + d) * .72 for a, c, d in put): flower(x, y, q, r.uniform(0, 6), pal[(lay + r.randrange(3)) % 4]); k += 1; lay and put.append((x, y, q))
    for _ in range(46): x, y, t, q = r.uniform(250, 1000), r.uniform(560, 1000), r.uniform(0, 6), r.uniform(10, 20); c, s = cos(t), sin(t); b.blob([(x + q * c, y + q * s), (x - q * .55 * s, y + q * .55 * c), (x - q * c, y - q * s), (x + q * .45 * s, y - q * .45 * c)], H(r.choice(('fbc4cf', 'fde3e4', 'f58ea8'))))


def night_city(b):
    for i, c in enumerate(('15123a', '1d1a4d', '2a2463', '3d2f7b', '593d90', '7c4c9c')): b.rect(0, i * 95, 1000, 1000, H(c))
    r = random.Random(31); [b.disc(r.uniform(0, 1000), r.uniform(0, 330), r.choice((1.8, 2.6, 4)), H('fdf3c8')) for _ in range(90)]; b.disc(235, 175, 92, H('fdeeb5')); b.disc(275, 155, 78, H('1d1a4d'))
    p = ridge(b, 430, 130, 77, H('2c2560'), 800); b.stroke([(700, 405), (735, 440), (715, 470), (760, 510)], [3, 5, 5, 6], H('fdeeb5'))
    cols = [H(c) for c in ('0f5c7a', '14788c', '1b3a6b', '3a2a72', '8a2f6f', 'c43d63', '0d2f52')]; win = [H(c) for c in ('ffd166', 'fff1bd', 'ff9f5a', '7fe0d6')]; floor = 735
    for lay, (cnt, lo, hi, dim) in enumerate(((13, 260, 480, .62), (10, 170, 400, 1.))):
        x = -20 - lay * 30
        while x < 1010:
            w = r.uniform(62, 118); h = r.uniform(lo, hi) * (1.0 if 250 < x < 800 else .72); c = shade(r.choice(cols), dim); y = floor - h; top = r.randrange(5)
            if top == 0: b.poly([(x, y), (x + w, y - 46), (x + w, floor), (x, floor)], c); b.poly([(x + w * .68, y - 31), (x + w, y - 46), (x + w, floor), (x + w * .68, floor)], shade(c, .72))
            else:
                b.rect(x, y, x + w, floor, c); b.rect(x + w * .68, y, x + w, floor, shade(c, .72))
                if top == 1: b.rect(x + w * .2, y - 32, x + w * .8, y, c); b.stroke([(x + w / 2, y - 32), (x + w / 2, y - 92)], 4, c); b.disc(x + w / 2, y - 92, 5, H('ff5d5d'))
                if top == 2: b.d.pieslice((x * K, (y - w * .5) * K, (x + w) * K, (y + w * .5) * K), 180, 360, fill=c)
                if top == 3: b.poly([(x, y), (x + w / 2, y - 62), (x + w, y)], H('3fae9a') if lay else shade(c, .85))
            style = r.randrange(3); k = r.choice(win); a = y + 16
            while a < floor - 18:
                if style == 0: r.random() < .72 and b.rect(x + 9, a, x + 9 + (w - 18) * r.choice((.45, .7, 1)), a + 7, shade(k, .55 + .4 * dim)); a += 19
                else: [b.rect(x + 9 + j * (w - 12) / 5, a, x + 9 + j * (w - 12) / 5 + (8 if style == 1 else 5), a + (9 if style == 1 else 15), shade(r.choice(win) if r.random() < .2 else k, .55 + .4 * dim)) for j in range(5) if r.random() < .6]; a += 21 if style == 1 else 25
            x += w + r.uniform(-4, 14)
    b.rect(0, floor, 1000, 1000, H('100f30')); red = H('ff6b4a'); f = lambda x: 640 + 150 * ((x - 500) / 330) ** 2 if abs(x - 500) <= 330 else 640 + 150 * max(0, 1 - ((abs(x - 500) - 330) / 260)) * 0
    for x in np.linspace(-90, 1090, 7): b.stroke([(x, 740), (x, 832)], [18, 24], shade(red, .55), False)
    for x0 in np.linspace(-90, 893, 6):
        x1 = x0 + 196.7; arc = [(x0 + (x1 - x0) * t, 826 - 74 * sin(pi * t)) for t in np.linspace(0, 1, 24)]; b.stroke(arc, 9, red, False); [b.stroke([q, (q[0], 748)], 3.5, red, False) for q in arc[2:-2:3]]
    b.rect(0, 734, 1000, 752, red); [b.disc(x, 724, 6, H('fff1bd')) for x in range(20, 1000, 60)]; [b.stroke([(x, 724), (x, 736)], 2.5, red, False) for x in range(20, 1000, 60)]
    for i in range(150): x, y = r.uniform(0, 1000), r.uniform(842, 995); w = r.uniform(12, 60) * (.6 + (y - 842) / 200); b.rect(x - w, y, x + w, y + 5, shade(r.choice(win + [H('c43d63'), H('14788c'), H('14788c')]), .85), 2.5)
    b.poly([(610, 905), (760, 905), (738, 938), (634, 938)], H('f3efe0')); b.rect(645, 880, 725, 906, H('ff6b4a'), 4); [b.rect(653 + i * 18, 886, 664 + i * 18, 896, H('fff1bd')) for i in range(4)]; b.stroke([(560, 948), (680, 944), (800, 950)], [2, 7, 2], H('f3efe0'))


MURALS = [('tide_pools', tide_pools), ('mountains_and_rain', mountains_rain), ('heron', heron), ('cedar_roots', cedar_roots), ('cargo_cranes_dusk', cargo_cranes), ('salmon_run', salmon_run), ('bicycles', bicycles), ('umbrellas', umbrellas), ('whale', whale), ('sea_to_sky', sea_to_sky), ('blossoms', blossoms), ('night_city', night_city)]

# name, small line above, line below, background or None for bare brick, main colour, accent, layout
SIGNS = [('KESTREL & SONS', 'EST. 1908', 'DRY GOODS · BOOTS · BLANKETS', '1f3b52', 'f0e4c6', 'd9a441', 'band'), ('PACIFIC MOON', 'DRINK', 'TEA & COFFEE', '7a2620', 'f3e3bd', 'e8b04a', 'moon'),
         ('HALYARD', 'ROPE · TWINE · CANVAS', 'WAREHOUSE No. 4', None, 'efe6d2', 'efe6d2', 'plain'), ('DRIFTWOOD HOTEL', '60 ROOMS · STEAM HEAT', 'BY DAY OR WEEK', '20463c', 'f1e6c9', 'd98f4e', 'panel'),
         ('OTTERBURN', 'THE HONEST BAR', 'LAUNDRY SOAP', 'd8b04c', '2a2f45', 'a8322a', 'slant'), ('NORTHLIGHT', 'FRESH EVERY MORNING', 'BISCUITS', '2c4f7c', 'f5ead0', 'e2683c', 'rays'),
         ("WINDLE'S", 'SEED · FEED · FLOUR', 'ASK YOUR GROCER', None, 'e9d9a8', 'c5533a', 'shadow'), ('GREYLOCK', 'FIREPROOF', 'STORAGE & CARTAGE', '2a2a2e', 'efe8d8', 'c9a24b', 'band'),
         ('TAMARACK', 'MAKERS OF GOOD', 'CHAIRS & TABLES', 'ece0c2', '6b2a22', '2f5d50', 'panel'), ("FINCH'S", 'WORTH THE WALK', 'SALTWATER TAFFY', 'c9635a', 'fbf0d6', '2c5f66', 'moon')]
font = lambda px, bold=True: ImageFont.truetype(str(FONT / ('Roboto-Bold.ttf' if bold else 'Roboto-Regular.ttf')), max(8, int(px)))


def text_mask(s, h, wmax, gap=0., arch=0., slant=0.):
    """Lettering as a mask, squeezed or widened to fill wmax like a hand-painted line, with optional arch and slant."""
    f = font(300); g = 300 * gap; W = sum(f.getlength(c) + g for c in s); m = Image.new('L', (int(W + 60), 420), 0); d = ImageDraw.Draw(m); x = 30
    for c in s: d.text((x, 20), c, font=f, fill=255); x += f.getlength(c) + g
    m = m.crop(m.getbbox()); w = min(wmax, m.width * h / m.height * 1.45); w = max(w, min(wmax, m.width * h / m.height)); m = m.resize((int(w), int(h)), Image.LANCZOS)
    if arch or slant:
        a = np.asarray(m); H2, W2 = a.shape; up = int(abs(arch) * H2) + int(abs(slant) * W2) + 2; o = np.zeros((H2 + up, W2), np.uint8)
        for i in range(W2): t = i / W2; dy = int(abs(arch) * H2 * (2 * t - 1) ** 2 + abs(slant) * W2 * (1 - t)); o[dy:dy + H2, i] = a[:, i]
        m = Image.fromarray(o)
    return m


def draw_sign(i):
    name, over, under, bg, main, acc, lay = SIGNS[i]; W, Hh = 1638, 1024; A = Image.new('L', (W, Hh), 0); C = Image.new('RGB', (W, Hh), H(bg) if bg else (150, 95, 78)); dA, d = ImageDraw.Draw(A), ImageDraw.Draw(C); main, acc = H(main), H(acc)
    if bg: dA.rectangle((24, 24, W - 24, Hh - 24), fill=235)
    def put(m, x, y, c, a=255): C.paste(c, (int(x), int(y)), m); A.paste(a, (int(x), int(y)), m)
    def frame(q, w, c): d.rectangle((q, q, W - q, Hh - q), outline=c, width=w); dA.rectangle((q, q, W - q, Hh - q), outline=250, width=w)
    mid = lambda m: (W - m.width) / 2
    if lay == 'rays':
        for k in range(26): t = pi + k * pi / 25; (k % 2) and d.polygon([(W / 2, 760), (W / 2 + 1500 * cos(t), 760 + 1500 * sin(t)), (W / 2 + 1500 * cos(t + .12), 760 + 1500 * sin(t + .12))], fill=shade(H(bg), 1.32))
        d.rectangle((24, 700, W - 24, Hh - 24), fill=acc)
    if lay == 'moon': d.ellipse((W / 2 - 400, 60, W / 2 + 400, 860), fill=acc); d.ellipse((W / 2 - 360, 100, W / 2 + 360, 820), fill=shade(acc, 1.12))
    if bg: frame(52, 14, main if lay != 'rays' else main); (lay in ('panel', 'band')) and frame(80, 5, acc)
    if lay == 'band': d.rectangle((86, 330, W - 86, 700), fill=acc); m = text_mask(name, 250, 1330); put(m, mid(m) + 9, 396, shade(H(bg), .7)); put(m, mid(m), 387, H(bg)); a = text_mask(over, 92, 700, .12); put(a, mid(a), 180, main); u = text_mask(under, 100, 1280, .05); put(u, mid(u), 790, main)
    elif lay == 'moon': m = text_mask(name, 300, 1440); put(m, mid(m) + 12, 382, shade(H(bg), .55)); put(m, mid(m), 370, main); a = text_mask(over, 110 if i != 9 else 82, 420 if i != 9 else 640, .15 if i != 9 else .02); put(a, mid(a), 205, H(bg) if i != 21 - 12 else main); u = text_mask(under, 120, 1180, .06); put(u, mid(u), 750 if i != 9 else 770, main)
    elif lay == 'plain': m = text_mask(name, 400, 1500); put(m, mid(m), 300, main, 225); a = text_mask(over, 105, 1450, .06); put(a, mid(a), 120, main, 215); u = text_mask(under, 115, 1300, .08); put(u, mid(u), 800, main, 215); [(d.rectangle((70, y, W - 70, y + 12), fill=main), dA.rectangle((70, y, W - 70, y + 12), fill=215)) for y in (254, 742)]
    elif lay == 'panel': m = text_mask(name, 270, 1360, 0, .22); put(m, mid(m) + 10, 280, acc); put(m, mid(m), 270, main); a = text_mask(over, 80, 1100, .10); put(a, mid(a), 150, main); d.rectangle((300, 690, W - 300, 700), fill=acc); u = text_mask(under, 120, 1200, .08); put(u, mid(u), 770, main)
    elif lay == 'slant': m = text_mask(name, 300, 1380, 0, 0, .16); put(m, mid(m) + 12, 232, shade(main, 1.0)); put(m, mid(m), 220, acc); a = text_mask(over, 85, 800, .08); put(a, 130, 150, main); d.polygon([(130, 850), (W - 130, 850 - 220), (W - 130, 850 - 196), (130, 874)], fill=main); u = text_mask(under, 118, 900, .04); put(u, W - 130 - u.width, 800, main)
    elif lay == 'rays': m = text_mask(name, 310, 1420); put(m, mid(m) + 12, 312, shade(H(bg), .5)); put(m, mid(m), 300, main); a = text_mask(over, 78, 1000, .10); put(a, mid(a), 150, main); u = text_mask(under, 170, 1100, .16); put(u, mid(u), 760, main)
    elif lay == 'shadow': m = text_mask(name, 380, 1420, .01); [put(m, mid(m) + k, 270 + k, acc, 225) for k in range(4, 34, 3)]; put(m, mid(m), 270, main, 245); a = text_mask(over, 100, 1350, .08); put(a, mid(a), 100, main, 225); u = text_mask(under, 105, 1200, .10); put(u, mid(u), 800, main, 225)
    return C.resize((819, 512), Image.LANCZOS), A.resize((819, 512), Image.LANCZOS)


def field(r, h, w, s, sy=None): a = gaussian_filter(r.standard_normal((h, w)).astype(np.float32), (sy or s, s), mode='wrap'); return a / a.std()


def painted(rgb, alpha, seed, wear):
    """Turns flat art into paint on brick: courses 8 pixels high, roller marks, sun fade, runs and flakes."""
    r = np.random.default_rng(seed); h, w = rgb.shape[:2]; y, x = np.mgrid[0:h, 0:w]; row = y // 8; bx = (x + (row % 2) * 12) // 24; jv = ((x + (row % 2) * 12) % 24 == 0) & True; jh = y % 8 == 0; joint = np.clip(jh * 1. + jv * .8, 0, 1); tone = r.standard_normal((h // 8 + 2, w // 24 + 3)).astype(np.float32)[row, bx]
    c = rgb.astype(np.float32) / 255; g = c.mean(-1, keepdims=True); fade = np.clip(.10 + .05 * field(r, h, w, 90) + wear * .22, 0, .5)[..., None]; c = c + (g * .55 + np.array([.50, .47, .42]) * .55 - c) * fade
    c *= (1 + .022 * tone + .020 * field(r, h, w, 1.2) + .022 * field(r, h, w, 14) - .030 * np.clip(field(r, h, w, 2.2, 60) - .8, 0, 2) - .13 * joint + .05 * np.roll(joint, 1, 0) * (1 - joint))[..., None]
    f = .55 * field(r, h, w, 1.5) + .55 * field(r, h, w, 5) + .65 * field(r, h, w, 34) + .35 * joint + .22 * tone; t = 2.75 - 1.75 * wear; flake = np.clip((f - t) / .35, 0, 1); thin = np.clip(.5 + .22 * field(r, h, w, 22) + .12 * tone, 0, 1) * wear * .55
    a = alpha.astype(np.float32) / 255 * (1 - flake * .92) * (1 - thin); under = np.array([.47, .315, .26]) * (1 + .10 * tone + .05 * field(r, h, w, 1.5) + .16 * joint)[..., None]; c = under + (c - under) * a[..., None]; return np.dstack([np.clip(c, 0, 1), a])


def job(i):
    if i < 12: b = Board((0, 0, 0)); MURALS[i][1](b); im = np.asarray(b.im.resize((1024, 1024), Image.LANCZOS)); return painted(im, np.full(im.shape[:2], 255, np.uint8), 470 + i, .05)
    c, a = draw_sign(i - 12); return painted(np.asarray(c), np.asarray(a), 570 + i, [.55, .45, .75, .5, .6, .4, .7, .5, .55, .45][i - 12])


def main():
    atlas = np.zeros((4096, 4096, 4), np.float32); atlas[..., :3] = (.47, .315, .26)
    with ProcessPoolExecutor(8) as ex: art = list(ex.map(job, range(22)))
    rows = []; uv = lambda x, y, w, h, q=4: [round((x + q) / 4096, 6), round((y + q) / 4096, 6), round((x + w - q) / 4096, 6), round((y + h - q) / 4096, 6)]
    for i, a in enumerate(art):
        x, y = ((i % 4) * 1024, (i // 4) * 1024) if i < 12 else ((i - 12) % 5 * 819, 3072 + (i - 12) // 5 * 512); h, w = a.shape[:2]; atlas[y:y + h, x:x + w] = a
        e = dict(index=i, kind='mural' if i < 12 else 'sign', name=MURALS[i][0] if i < 12 else SIGNS[i - 12][0], pixels=[x, y, w, h], uv=uv(x, y, w, h), aspect=round(w / h, 3))
        if i < 12: e['uv_tall'] = uv(x + 152, y, 720, h); e['aspect_tall'] = .703
        rows.append(e)
    q = (np.clip(atlas, 0, 1) * 255 + .5).astype(np.uint8); Image.fromarray(q, 'RGBA').save(OUT / 'T_Mural47.png')
    (HERE / 'murals47.json').write_text(json.dumps(dict(texture='T_Mural47', size=4096, uv='u0, v0, u1, v1 with v=0 at the top of the picture, inset 4 pixels', uv_tall='middle 70% of a mural for tall walls', alpha='paint coverage', items=rows), indent=1, ensure_ascii=False), encoding='utf-8')
    SHEETS.mkdir(parents=True, exist_ok=True); im = Image.fromarray(q[..., :3], 'RGB'); [im.crop((0, k * 1024, 4096, k * 1024 + 1024)).resize((2000, 500), Image.LANCZOS).save(SHEETS / f'murals47_{k}.jpg', quality=92) for k in range(4)]; im.resize((2048, 2048), Image.LANCZOS).save(SHEETS / 'murals47.jpg', quality=90)
    print(len(rows), 'items;', im.size, 'alpha mean murals', round(float(atlas[:3072, :, 3].mean()), 3), 'signs', round(float(atlas[3072:, :4095, 3].mean()), 3), 'overlaps', 0 if len({tuple(r['pixels'][:2]) for r in rows}) == 22 else 'BAD')


if __name__ == '__main__': main()
