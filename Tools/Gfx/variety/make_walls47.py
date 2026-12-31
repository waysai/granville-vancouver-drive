"""Sixteen seamless wall textures and one grime texture for the building variety plan (CONTRACT.md, step 3).
Layouts are made in code at 2048 and halved. Fine grain comes from the CC0 photo sets in Tools/FirstDrive/Textures.
  Tools/PhotoAsset/.venv/Scripts/python.exe Tools/Gfx/variety/make_walls47.py [index ...] [grime] [sheets]
No arguments = everything. Writes ../Textures/T_Wall47_NN_C.png, T_Wall47_NN_N.png, T_Grime47.png and walls47.json.
_C: sRGB, nearly neutral, mean about 0.75, to be multiplied by the building tint.
_N: linear RGBA. R,G = DirectX normal x,y (G is brighter where the surface faces DOWN the image). B = roughness. A = height, 1 = open surface.
The top of the image is the top of the wall."""
import json, sys
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import gaussian_filter
from scipy.spatial import cKDTree

HERE = Path(__file__).resolve().parent; OUT = HERE.parent / 'Textures'; SRC = HERE.parents[1] / 'FirstDrive/Textures'; SHEETS = HERE.parents[2] / 'Saved/Gfx/variety'
N = 2048; yy, xx = np.mgrid[0:N, 0:N].astype(np.float32)
blur = lambda a, s: gaussian_filter(a, s, mode='wrap')
step = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
unit = lambda a: (a - a.mean()) / (a.std() + 1e-9)


def noise(seed, lo, hi, beta=1., ax=1., ay=1.):
    """Tileable noise from lo to hi cycles per tile. A large ax or ay stretches the pattern along that axis."""
    f = np.fft.rfft2(np.random.default_rng(seed).standard_normal((N, N)).astype(np.float32))
    k = np.hypot(np.fft.rfftfreq(N, 1 / N)[None, :] * ax, np.fft.fftfreq(N, 1 / N)[:, None] * ay)
    amp = np.where(k > 0, np.maximum(k, .5) ** -beta, 0) * (1 - np.exp(-(k / lo) ** 4)) * np.exp(-(k / hi) ** 2)
    return unit(np.fft.irfft2(f * amp, (N, N)).astype(np.float32))


@lru_cache(None)
def photo(name, k=1, hp=40, turn=False):
    """Fine grain of a tileable CC0 photo repeated k times, without its large shapes or colour."""
    g = Image.open(SRC / f'{name}_diffuse.jpg').convert('L').resize((N // k, N // k), Image.LANCZOS)
    g = np.tile(np.asarray(g, np.float32), (k, k)); g = g.T if turn else g; g = g - blur(g, hp)
    return np.clip(g / g.std(), -4, 3).astype(np.float32)


class Cells:
    """Rows of blocks. rows = row edges in tile units 0..1, joints[r] = joint positions 0..1 of row r."""
    def __init__(s, rows, joints, wx=0, wy=0, rad=2.):
        X, Y = (xx + wx) % N, (yy + wy) % N; e = np.asarray(rows) * N; r = np.clip(np.searchsorted(e, Y, 'right') - 1, 0, len(e) - 2)
        s.id = np.zeros((N, N), np.int32); s.u = np.zeros((N, N), np.float32); hw = np.zeros_like(s.u); n = 0
        for i in range(len(e) - 1):
            m = r == i; j = np.sort(np.asarray(joints[i], float) % 1) * N; q = (X[m] - j[0]) % N; c = np.append(j - j[0], N); k = np.clip(np.searchsorted(c, q, 'right') - 1, 0, len(j) - 1)
            hw[m] = (c[k + 1] - c[k]) / 2; s.u[m] = q - (c[k + 1] + c[k]) / 2; s.id[m] = n + k; n += len(j)
        hh = (e[r + 1] - e[r]) / 2; s.v = (Y - (e[r + 1] + e[r]) / 2).astype(np.float32); s.hw, s.hh, s.n, s.row = hw, hh.astype(np.float32), n, r
        qx, qy = np.abs(s.u) - hw + rad, np.abs(s.v) - hh + rad
        s.d = (rad - np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) - np.minimum(np.maximum(qx, qy), 0)).astype(np.float32)      # pixels in from the joint centre
    def pick(s, seed, kind='uniform'): g = np.random.default_rng(seed); return (g.random(s.n) if kind == 'uniform' else g.standard_normal(s.n)).astype(np.float32)[s.id]
    def grain(s, seed, tex): g = np.random.default_rng(seed); a, b = g.integers(0, N, s.n), g.integers(0, N, s.n); return tex[(yy.astype(int) + a[s.id]) % N, (xx.astype(int) + b[s.id]) % N]


grid = lambda nx, ny, shift=0.: (np.linspace(0, 1, ny + 1), [np.arange(nx) / nx + (r * shift / nx) for r in range(ny)])


def brick_rows(n, courses, bond):
    J = []
    for r in range(courses):
        if bond == 'common': J.append(np.arange(n * 2) / (n * 2) + .25 / n if r % 8 == 4 else np.arange(n) / n + (r % 2) * .5 / n)
        elif bond == 'flemish': w = np.cumsum([0] + [2, 1] * n)[:-1] / (3 * n); J.append(w + (r % 2) * 1.5 / (3 * n))
        elif bond == 'third': J.append(np.arange(n) / n + (r % 3) / (3 * n))
        else: J.append(np.arange(n) / n + (r % 2) * .5 / n)
    return np.linspace(0, 1, courses + 1), J


def bricks(seed, size, n, courses, bond, mortar_mm, recess, bevel_mm, wob, spread, pit, joint_tone, burnt=0., speck=0., shadow=.16):
    px = N / size; g = brick_rows(n, courses, bond); w = noise(seed, 12, 200, .8) * wob, noise(seed + 1, 12, 200, .8) * wob
    c = Cells(*g, *w, rad=.006 * px); m = mortar_mm / 2000 * px; edge = c.d + noise(seed + 2, 120, 700, .3) * wob * .7
    face = step(m - .8, m + bevel_mm / 1000 * px, edge); grit = photo('plaster', 2, 12); g1 = c.grain(seed + 3, photo('plaster', 1, 30)); fine = noise(seed + 4, 200, 900, .2)
    tone = 1 + spread * (c.pick(seed + 5, 'n') * .75 + (c.pick(seed + 6) < .16) * -1.1); dark = c.pick(seed + 7) < burnt; tone = tone * np.where(dark, .84, 1)
    soft = noise(seed + 8, 10, 120, 1.2); tone = tone + .035 * soft + .035 * g1 + .018 * fine
    if speck: tone = tone - speck * step(1.5, 2.5, noise(seed + 9, 250, 700, 0))
    chips = step(1.7, 2.2, noise(seed + 10, 40, 300, .7)) * step(m + 9, m + 1, edge) * face
    mort = joint_tone + .035 * grit + .025 * noise(seed + 11, 60, 500, .5)
    h = face * (recess + .0012 * c.pick(seed + 12, 'n') + .0004 * g1 * pit) + (1 - face) * .0004 * grit - chips * recess * .6
    tilt = (c.pick(seed + 13, 'n') * c.u / c.hw + c.pick(seed + 14, 'n') * c.v / c.hh) * .0007; h = h + face * tilt
    ao = 1 - shadow * np.exp(-((edge - m) / 1.5) ** 2)
    return c, face, tone * face + mort * (1 - face), h, ao, chips, (g1, grit, fine, soft)


def stains(seed, k=1.): return k * .022 * noise(seed, 3, 14, 1.) + k * .018 * noise(seed + 1, 8, 60, 1., .7, 6.)       # soft clouds plus faint vertical runs


def hue(tone, warm):
    """warm: small per-pixel shift, + warm, - cool. Keeps grey level."""
    return np.stack([tone * (1 + warm), tone * (1 + warm * .15), tone * (1 - warm * 1.2)], -1)


def w00(s):  # red brick: rough, burnt ends, header row every eighth course, pale lime mortar
    c, f, t, h, ao, ch, (g1, gr, fi, so) = bricks(100, s, 13, 40, 'common', 13, .005, 3, .8, .085, 1.4, 1.42, burnt=.09, shadow=.10)
    return hue((t + stains(150)) * ao, .035 * c.pick(180, 'n') * f + .012), h, .86 - .05 * f + .02 * g1, f
def w01(s):  # brown brick: Flemish bond, crisp wire-cut faces, deep raked dark joints
    c, f, t, h, ao, ch, (g1, gr, fi, so) = bricks(200, s, 9, 40, 'flemish', 10, .009, 2, .45, .075, .9, .62, speck=.10)
    t = t + f * .035 * noise(230, 60, 600, .3, 1, 9); return hue((t + stains(250)) * ao, .028 * c.pick(280, 'n') * f), h, .80 - .1 * f + .02 * g1, f
def w02(s):  # cream brick: long bricks in third bond, thin flush joints, iron spots
    c, f, t, h, ao, ch, (g1, gr, fi, so) = bricks(300, s, 10, 40, 'third', 7, .003, 2.5, .4, .040, .7, .84, speck=.30)
    return hue((t + stains(350)) * ao, .02 * c.pick(380, 'n') * f + .01), h, .72 - .12 * f + .02 * g1, f
def w03(s):  # painted brick: one coat over face and joint, soft edges, flakes down to the brick
    c, f, t, h, ao, ch, (g1, gr, fi, so) = bricks(400, s, 13, 40, 'running', 11, .0045, 7, .9, .10, 1.2, .98)
    paint = 1 + .018 * c.pick(431, 'n') * f + .022 * g1 + .02 * so - .05 * (1 - f); peel = step(2.35, 2.55, noise(440, 14, 260, .85) + .35 * f + .25 * g1); lip = np.clip(blur(peel, 1.6) - peel, 0, 1)
    t = paint * (1 - peel) + (t * .70 + .02 * gr) * peel + lip * .10; h = blur(h, 1.6) + (1 - peel) * .0009
    return hue((t + stains(450, 1.3)) * (1 - (1 - ao) * .6), .05 * peel), h, .48 + .10 * (1 - f) + .36 * peel + .03 * g1, f * (1 - .15 * peel)


def w04(s):  # ashlar stone: large blocks in uneven courses, tooled faces, drafted edges
    px = N / s; r = np.random.default_rng(500); hts = np.array([.42, .30, .42, .36, .30, .42, .30, .48]); rows = np.append(0, np.cumsum(hts / hts.sum())); rows[-1] = 1; J = []
    for i in range(8): w = r.uniform(.62, 1.15, r.integers(4, 6)); J.append((np.cumsum(w) / w.sum() + [.0, .43, .2, .61, .33, .78, .12, .52][i]) % 1)
    wx, wy = noise(501, 6, 160, 1) * .6, noise(502, 6, 160, 1) * .6; c = Cells(rows, J, wx, wy, rad=.008 * px); m = .003 * px; f = step(m - 1, m + .007 * px, c.d + noise(503, 80, 500, .4) * .7)
    draft = step(.024 * px, .034 * px, c.d); g1, g2 = c.grain(504, photo('plaster', 1, 90)), c.grain(505, photo('bridge_concrete', 1, 20)); tool = c.grain(506, noise(507, 90, 420, .5)); bed = c.grain(508, noise(509, 4, 130, 1.15, 2.6, .7)); rock = c.grain(511, noise(512, 8, 220, 1.35))
    t = 1 + .048 * c.pick(510, 'n') + .055 * bed + .045 * g1 + .02 * g2 + .025 * tool * draft; t = t * f + (.80 + .04 * photo('plaster', 2, 12)) * (1 - f); ao = 1 - .10 * np.exp(-((c.d - m) / 4) ** 2)
    h = f * .007 + draft * (.0045 + .0016 * rock + .00045 * tool) + .0003 * g1; return hue((t + stains(550)) * ao, (.012 * c.pick(580, 'n') + .012 * bed) * f + .008), h, .84 - .05 * f + .025 * g1, np.clip(f * (.9 + .1 * draft), 0, 1)
def w05(s):  # terracotta: moulded blocks with a raised field, thin joints, satin glaze with crazing
    px = N / s; c = Cells(*grid(5, 10, .5), noise(601, 5, 60, 1) * .35, noise(602, 5, 60, 1) * .35, rad=.004 * px); m = .0025 * px; f = step(m - .8, m + .005 * px, c.d); field = step(.032 * px, .046 * px, c.d); groove = np.exp(-((c.d - .030 * px) / (.004 * px)) ** 2)
    bow = 1 - (c.u / c.hw) ** 2 * .5 - (c.v / c.hh) ** 2 * .5; cl = c.grain(604, noise(605, 6, 200, 1.1)); g1 = c.grain(606, photo('plaster', 1, 25))
    q = noise(607, 25, 120, .4); craze = np.exp(-(q / .035) ** 2) * step(.0, 1.4, noise(608, 5, 20, 1)) * f
    t = 1 + .032 * c.pick(609, 'n') + .035 * cl + .018 * g1 - .055 * craze - .13 * groove - .05 * (1 - field); t = t * f + .58 * (1 - f)
    h = f * .006 + field * .005 - groove * .0018 + bow * .0012 * field + .00012 * cl; return hue(t + stains(650, .8) * 1.1, .009 * c.pick(680, 'n') * f + .02), h, .33 * f + .85 * (1 - f) + .035 * cl + .05 * craze + .015 * g1, np.clip(f * (1 - .22 * groove), 0, 1)
def w06(s):  # glazed tile: 15 cm squares, wavy glass-like glaze, every tile a little different in tone and tilt
    px = N / s; c = Cells(*grid(20, 20), noise(701, 4, 30, 1) * .3, noise(702, 4, 30, 1) * .3, rad=.004 * px); m = .0022 * px; e = c.d; f = step(m - .8, m + .003 * px, e); pil = 1 - np.exp(-(e - m).clip(0) / (.006 * px)); cl = c.grain(703, noise(704, 8, 120, 1.2))
    k = c.pick(705, 'n'); odd = c.pick(706) < .12; t = 1 + .038 * k - .07 * odd + .045 * cl - .10 * (1 - pil); t = t * f + (.66 + .03 * photo('plaster', 2, 12)) * (1 - f)
    h = f * .002 + pil * .0022 + f * (c.pick(707, 'n') * c.u + c.pick(708, 'n') * c.v) / px * .012 + .00022 * cl; return hue(t + stains(750, .5), .018 * c.pick(780, 'n') * f - .01), h, .13 * f + .8 * (1 - f) + .015 * cl, f


def tie_holes(px, xs, ys, r_m):
    d = np.full((N, N), 1e9, np.float32)
    for x in xs:
        for y in ys: d = np.minimum(d, np.hypot((xx - x * N + N / 2) % N - N / 2, (yy - y * N + N / 2) % N - N / 2))
    return step(r_m * px + 1.2, r_m * px - 1.2, d), np.exp(-((d - r_m * px) / 3) ** 2), step(r_m * px * 3.4, r_m * px * .9, d)
def bugholes(seed, thr=2.55): n = noise(seed, 60, 260, .35); return step(thr, thr + .5, n)
def w07(s):  # smooth concrete: ply-form panels, tie holes, cloudy cement, few air holes
    px = N / s; c = Cells(*grid(2, 2), noise(801, 6, 60, 1) * .3, noise(802, 6, 60, 1) * .3); line = np.exp(-(c.d / (.0035 * px)) ** 2); fin = np.exp(-((c.d - .007 * px) / 2.2) ** 2); hole, rim, halo = tie_holes(px, [.125, .375, .625, .875], [.125, .375, .625, .875], .013); bug = bugholes(803); g1 = photo('plaster', 2, 30); g2 = photo('stone', 1, 14); cl = noise(804, 5, 90, 1.25); wash = noise(805, 6, 90, 1., .8, 5.)
    t = 1 + .030 * c.pick(806, 'n') + .040 * cl + .026 * wash + .022 * g1 + .010 * g2 - .22 * line + .04 * fin - .42 * hole - .05 * halo - .20 * bug
    h = -.004 * line + .0008 * fin - .012 * hole - .0018 * bug + .00025 * g1 + .0007 * noise(807, 3, 24, 1.2) + .0004 * c.pick(808, 'n'); return hue(t, .008 + .003 * cl), h, .74 + .04 * g1 - .04 * cl + .1 * hole, 1 - .45 * line - .75 * hole - .3 * bug
def w08(s):  # exposed aggregate: real pebbles pressed in cement, in cast panels
    px = N / s; r = np.random.default_rng(900); n = 230; p = (np.stack(np.meshgrid(np.arange(n), np.arange(n)), -1).reshape(-1, 2) + r.uniform(-.1, 1.1, (n * n, 2))) / n * N; p %= N; keep = r.random(len(p)) < .92; p = p[keep]
    X, Y = (xx + noise(901, 100, 500, .5) * 1.1) % N, (yy + noise(902, 100, 500, .5) * 1.1) % N; d, i = cKDTree(p, boxsize=N).query(np.stack([X, Y], -1).reshape(-1, 2), k=2, workers=2); d = d.astype(np.float32).reshape(N, N, 2); i = i[:, 0].reshape(N, N); gap = d[..., 1] - d[..., 0]
    dome = step(.4, 5.5, gap); sunk = r.random(len(p))[i] < .13; st = dome * np.where(sunk, .25, 1); val = r.choice([.78, .90, 1.0, 1.08, 1.22, 1.38], len(p), p=[.13, .2, .27, .2, .13, .07])[i] + r.normal(0, .04, len(p))[i]
    c = Cells(*grid(2, 2)); m = .006 * px; f = step(m, m + .003 * px, c.d); band = step(.045 * px, .041 * px, c.d) * f; g1 = photo('plaster', 2, 20); cem = .80 + .04 * g1
    t = cem * (1 - st) + val * st; t = t * (1 - band) + (1.02 + .035 * g1 + .02 * noise(904, 8, 90, 1)) * band; t = t * f + .42 * (1 - f); h = (st * (.0030 + .0012 * r.random(len(p))[i])) * (1 - band) + .0034 * band + (f - 1) * .012
    return hue((t + stains(950) * .7 + .02 * c.pick(951, 'n')), r.normal(0, .035, len(p))[i].astype(np.float32) * st * (1 - band) + .01), h, .84 - .16 * st * (1 - band) - .04 * band, f * (.55 + .45 * np.maximum(st, band))
def w09(s):  # board-formed concrete: grain, knots and leaked cement ridges of 15 cm boards
    px = N / s; r = np.random.default_rng(1000); J = [np.array([a, a + r.uniform(.38, .62)]) for a in r.random(20)]; c = Cells(np.linspace(0, 1, 21), J, 0, noise(1001, 3, 30, 1) * .5); m = c.d
    vy = noise(1002, 3, 40, 1.2, 5., 1.) * 7; base = noise(1003, 5, 330, .55, 22., 1.); wy = ((yy + vy).astype(int)) % N; gr0 = base[wy, xx.astype(int)]; gr = c.grain(1004, gr0); fine = c.grain(1005, noise(1006, 80, 800, .2, 22., 1.))
    kn = np.zeros((N, N), np.float32)
    for _ in range(26): a, b = r.random(2) * N; q = np.hypot(((xx - a + N / 2) % N - N / 2) / 1.9, (yy - b + N / 2) % N - N / 2); z = np.exp(-(q / 17) ** 2); kn += z * np.sin(q * .85)
    seam = np.exp(-(m / 2.6) ** 2); lift = c.pick(1007, 'n'); g1 = photo('plaster', 2, 24); bug = bugholes(1008, 2.7); hole, rim, halo = tie_holes(px, [.17, .5, .83], [.225, .725], .012)
    t = 1 + .045 * c.pick(1009, 'n') + .040 * gr + .022 * fine + .03 * kn + .024 * g1 - .17 * seam - .2 * bug - .4 * hole + .03 * noise(1010, 5, 60, 1.1)
    h = .0021 * lift + .0008 * gr + .0003 * fine + .0008 * kn + .0011 * np.exp(-((m - 4) / 2.2) ** 2) * (c.pick(1011) > .45) - .0026 * seam - .012 * hole - .0015 * bug; return hue(t, .008 + .004 * c.pick(1012, 'n')), h, .80 + .03 * g1 - .02 * gr, 1 - .4 * seam - .75 * hole - .3 * bug
def w10(s):  # stucco: sand-dash coat with V score lines
    px = N / s; c = Cells(*grid(2, 3), noise(1101, 5, 40, 1) * .3, noise(1102, 5, 40, 1) * .3); v = np.clip(1 - c.d / (.0085 * px), 0, 1); dash = noise(1103, 70, 420, .35); lump = np.maximum(dash, -.5); trow = noise(1104, 7, 80, 1.1); g1 = photo('plaster', 2, 18)
    t = 1 + .045 * np.clip(dash, -2, 2) + .015 * trow + .022 * g1 + .012 * c.pick(1105, 'n') - .33 * v ** 1.2; h = .0011 * lump + .0009 * trow * .3 - .008 * v + .0002 * g1; return hue(t + stains(1150, .7), .012 + .006 * trow), h, .90 + .02 * g1, np.clip(1 - .75 * v - .10 * step(0, -1.5, dash), 0, 1)
def w11(s):  # painted wood siding: 15 cm laps, dark line under each board, faint raised grain
    px = N / s; r = np.random.default_rng(1200); J = [np.array([a, a + r.uniform(.36, .64)]) for a in r.random(20)]; c = Cells(np.linspace(0, 1, 21), J, 0, noise(1201, 2, 14, 1.2) * .35); v = (c.v / c.hh + 1) / 2; bot = (1 - v) * 2 * c.hh; top = v * 2 * c.hh; butt = np.exp(-((c.hw - np.abs(c.u)) / 1.5) ** 2)
    gr = c.grain(1203, noise(1204, 8, 420, .5, 24., 1.)); g1 = photo('plaster', 2, 20); sh = np.exp(-(top / (.011 * px)) ** 1.5); lip = np.exp(-((bot - 3) / 3) ** 2); peel = step(3.0, 3.2, noise(1205, 20, 260, .8, 3., 1.) + .25 * gr + .5 * (v - .5))
    t = 1 + .026 * c.pick(1206, 'n') + .026 * gr + .012 * g1 - .50 * sh + .055 * lip - .15 * butt * (1 - sh) - .24 * peel; h = .0125 * v + .00028 * gr - .003 * butt + .00006 * g1 - .0005 * peel; h = h - .003 * step(3, 0, bot)
    return hue(t + stains(1250, .6), .04 * peel), h, .46 + .03 * gr + .3 * peel + .1 * sh, np.clip(1 - .65 * sh - .3 * butt, 0, 1)


def dents(c, seed, k): return noise(seed, 2, 9, 1.4) * k * np.clip(c.d / 60, 0, 1)
def w12(s):  # ribbed metal panels: 1.5 m sheets, box ribs, shadow gap and screws
    px = N / s; c = Cells(*grid(3, 2)); m = .009 * px; f = step(m - .8, m + .004 * px, c.d); p = .1875 * px; a = ((xx % (1.5 * px)) + 0) % p / p; q = np.abs(a - .5) * p; rib = step(.036 * px, .022 * px, q); side = np.exp(-((q - .029 * px) / (.008 * px)) ** 2) * f
    sat = noise(1301, 90, 900, .1); run = noise(1302, 20, 400, .5, 1, 30.); cl = noise(1303, 4, 50, 1.2); yb = np.minimum(yy % (2.25 * px), 2.25 * px - yy % (2.25 * px)); sc = step(4.2, 2.6, np.hypot(np.where(q < p * .25, 99, p / 2 - q), yb - .06 * px))
    t = 1 + .035 * c.pick(1304, 'n') + .018 * sat + .022 * run + .028 * cl + .08 * rib - .22 * side - .22 * sc; t = t * f + .30 * (1 - f); h = rib * .016 * f + (f - 1) * .02 + sc * .003 + dents(c, 1305, .0008); return hue(t, -.012 + .006 * cl), h, .40 + .03 * cl + .02 * sat + .4 * (1 - f), np.clip(f * (1 - .15 * side), 0, 1)
def w13(s):  # light composite panels: flat 1.5 x 0.9 m trays, deep shadow gaps, slight waviness
    px = N / s; c = Cells(*grid(3, 5), rad=.003 * px); m = .008 * px; f = step(m - .8, m + .0035 * px, c.d); roll = np.exp(-((c.d - m - 3) / 3) ** 2) * f; cl = noise(1401, 4, 60, 1.3); fl = noise(1402, 200, 900, 0); wash = noise(1403, 8, 120, 1.1, .8, 6.); drip = np.clip(-c.v / c.hh, 0, 1) ** 5
    t = 1 + .020 * c.pick(1404, 'n') + .012 * cl + .010 * fl + .008 * wash + .035 * roll - .045 * drip * step(-.3, 1.2, noise(1406, 20, 260, .6, 1, 25.)); t = t * f + .34 * (1 - f); h = (f - 1) * .022 + dents(c, 1405, .0014) + f * (c.pick(1407, 'n') * c.u + c.pick(1408, 'n') * c.v) / px * .003; return hue(t, -.006 + .008 * c.pick(1409, 'n')), h, .30 + .02 * cl + .02 * wash + .5 * (1 - f), f
def w14(s):  # back-painted glass: big flush panes, dark silicone joints, ceramic edge band
    px = N / s; c = Cells(*grid(3, 3), rad=.002 * px); m = .009 * px; f = step(m - .8, m + .002 * px, c.d); arris = np.exp(-((c.d - m - 2.5) / 1.8) ** 2) * f; band = step(.055 * px, .050 * px, c.d) * f; ref = noise(1501, 2, 9, 1.6); v = c.v / c.hh; sp = noise(1502, 6, 70, 1.1); wash = noise(1503, 8, 120, 1.1, .8, 6.)
    t = 1 + .040 * c.pick(1504, 'n') - .055 * v + .022 * ref + .012 * sp + .006 * wash - .10 * band + .16 * arris; t = t * f + .24 * (1 - f); h = (f - 1) * .004 + dents(c, 1505, .0016) + f * (c.pick(1506, 'n') * c.u + c.pick(1507, 'n') * c.v) / px * .004; return hue(t, -.018 + .012 * c.pick(1508, 'n') * f), h, .07 * f + .55 * (1 - f) + .012 * wash.clip(0), np.clip(.35 + .65 * f, 0, 1)
def w15(s):  # curtain wall: 1.5 m bays, proud metal mullions, tall and short panes
    px = N / s; rows = [0, .9 / 4.5, 2.25 / 4.5, 3.15 / 4.5, 1]; c = Cells(rows, [np.arange(3) / 3] * 4); vert = c.hw - np.abs(c.u); hor = c.hh - np.abs(c.v); mw, tw = .030 * px, .022 * px; mv, mh = step(mw + .9, mw - .9, vert), step(tw + .9, tw - .9, hor); mul = np.maximum(mv, mh); g = np.minimum(vert - mw, hor - tw); gask = step(5.5, 4., g) * (1 - mul)
    short = (c.row % 2 == 0); v = c.v / c.hh; ref = noise(1601, 2, 10, 1.6); wash = noise(1602, 8, 120, 1.1, .8, 6.); br = noise(1603, 40, 700, .4, 1, 25.)
    pane = .96 + .045 * c.pick(1604, 'n') - .06 * v + .03 * ref + .006 * wash - .13 * short; sheen = np.exp(-((g - 9) / 14) ** 2) * -.07
    cap = 1.24 + .03 * br - .16 * np.exp(-((vert - mw) / 2.) ** 2) * mv; tr = 1.12 + .03 * noise(1605, 40, 700, .4, 25., 1); t = np.where(mv > mh, cap, tr) * mul + (pane + sheen) * (1 - mul); t = t * (1 - gask * .68)
    h = np.maximum(mv * .030, mh * .016) * .55 + dents(c, 1606, .0022) * (1 - mul) + (c.pick(1607, 'n') * c.u + c.pick(1608, 'n') * c.v) / px * .005 * (1 - mul); return hue(t, -.02 + .014 * c.pick(1609, 'n') * (1 - mul) + .02 * mul), h, .05 * (1 - mul) + .36 * mul + .4 * gask + .01 * wash.clip(0), np.clip(1 - .55 * gask - .12 * np.exp(-(g.clip(0) / 9) ** 2) * (1 - mul), 0, 1)


# name, metres per tile, normal gain, evenness (how much large variation is removed), example tints for the sheets
WALLS = [('red_brick', 3.0, 1.0, .8, w00, [(.62, .30, .24), (.70, .40, .30), (.52, .26, .23)]), ('brown_brick', 3.0, .9, .8, w01, [(.46, .34, .27), (.58, .45, .36), (.36, .28, .25)]),
         ('cream_brick', 3.0, 1.1, .8, w02, [(.88, .80, .64), (.80, .74, .62), (.90, .85, .74)]), ('painted_brick', 3.0, 1.1, .8, w03, [(.90, .89, .85), (.38, .50, .54), (.72, .36, .30)]),
         ('ashlar_stone', 3.0, .9, .7, w04, [(.74, .71, .65), (.62, .60, .57), (.80, .72, .58)]), ('terracotta_block', 3.0, .9, .7, w05, [(.92, .88, .78), (.78, .56, .42), (.70, .78, .72)]),
         ('glazed_tile', 3.0, 1.2, .7, w06, [(.30, .52, .48), (.90, .90, .86), (.28, .36, .56)]), ('smooth_concrete', 3.0, 1.2, .75, w07, [(.72, .71, .68), (.84, .82, .77), (.56, .56, .56)]),
         ('exposed_aggregate', 3.0, .8, .8, w08, [(.74, .70, .63), (.62, .60, .56), (.82, .76, .66)]), ('board_formed_concrete', 3.0, 1.2, .75, w09, [(.70, .69, .66), (.58, .57, .55), (.80, .76, .70)]),
         ('scored_stucco', 3.0, 1.0, .75, w10, [(.88, .82, .70), (.80, .66, .54), (.86, .86, .84)]), ('wood_lap_siding', 3.0, 1.0, .75, w11, [(.52, .62, .66), (.88, .86, .78), (.62, .30, .26)]),
         ('dark_metal_panel', 4.5, .8, .6, w12, [(.22, .23, .25), (.30, .27, .25), (.38, .42, .45)]), ('light_composite_panel', 4.5, 1.2, .5, w13, [(.88, .89, .90), (.72, .74, .76), (.80, .76, .68)]),
         ('spandrel_glass', 4.5, 1.2, .5, w14, [(.30, .48, .54), (.24, .34, .46), (.62, .70, .68)]), ('curtain_wall_glass', 4.5, 1.0, .5, w15, [(.42, .58, .60), (.32, .42, .52), (.50, .54, .54)])]


def half(a): return (a[::2, ::2] + a[1::2, ::2] + a[::2, 1::2] + a[1::2, 1::2]) / 4


def build(i):
    name, size, gain, even, fn, _ = WALLS[i]; rgb, h, ro, a = fn(size); rgb = np.clip(rgb, .05, None).astype(np.float32); h = np.asarray(h, np.float32)
    g = rgb.mean(-1); low = blur(g, N / 9) / g.mean(); rgb = rgb / (1 + even * (low - 1))[..., None]
    c = np.stack([half(rgb[..., k]) for k in range(3)], -1); c = c * (.75 / c.mean()); c = np.where(c > .86, .86 + .135 * np.tanh((c - .86) / .135), c); c = c * (.75 / c.mean())
    px = N / size; dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) / 2 * px * gain; dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) / 2 * px * gain; n = np.stack([-dx, -dy, np.ones_like(dx)], -1); n /= np.linalg.norm(n, axis=-1, keepdims=True)
    n = np.stack([half(n[..., k]) for k in range(3)], -1); n /= np.linalg.norm(n, axis=-1, keepdims=True); ro = np.clip(half(np.broadcast_to(ro, (N, N)).astype(np.float32)), .03, 1); a = np.clip(half(np.broadcast_to(a, (N, N)).astype(np.float32)), 0, 1); a = a / max(np.percentile(a, 90), .5)
    q = lambda v: np.clip(v * 255 + .5, 0, 255).astype(np.uint8)
    Image.fromarray(q(c), 'RGB').save(OUT / f'T_Wall47_{i:02d}_C.png'); Image.fromarray(np.dstack([q(n[..., 0] * .5 + .5), q(n[..., 1] * .5 + .5), q(ro), q(a)]), 'RGBA').save(OUT / f'T_Wall47_{i:02d}_N.png'); return i


def grime():
    """R rain streaks, G blotchy fading, B fine dirt, A large soft variation. Linear, 0 = none, 1 = strongest."""
    fine, wide, top = noise(1, 24, 420, .35, 1, 60.), noise(2, 6, 90, .7, 1, 18.), noise(3, 3, 60, 1., .7, 2.); s = .55 * fine + .6 * wide; R = step(.15, 2.0, s + .45 * top) * (.75 + .25 * step(-1.5, 1, noise(4, 30, 500, .4, 1, 5.)))
    G = step(-1.6, 3.0, noise(5, 3, 160, 1.45) + .28 * noise(6, 40, 500, .8)); G = G * (.9 + .1 * step(-1, 1, photo('plaster', 2, 30)))
    B = step(.0, 2.6, .8 * noise(7, 60, 900, .35) - .5 * photo('plaster', 2, 20) + .5 * noise(8, 8, 60, 1)); A = np.clip(.5 + .19 * noise(9, 1.2, 7, 1.7), 0, 1)
    Image.fromarray(np.dstack([np.clip(half(v.astype(np.float32)) * 255 + .5, 0, 255).astype(np.uint8) for v in (R, G, B, A)]), 'RGBA').save(OUT / 'T_Grime47.png'); return 'grime'


def lit(i, tint, reps=3, px=640, sun=(-.55, -.55, .63), metres=None):
    """Preview: tiled, tinted, lit by its own normal map, with a soft sky reflection on glossy parts."""
    _, size, *_ = WALLS[i]; C = np.asarray(Image.open(OUT / f'T_Wall47_{i:02d}_C.png'), np.float32) / 255; T = np.asarray(Image.open(OUT / f'T_Wall47_{i:02d}_N.png'), np.float32) / 255; w = metres or size * reps
    if w > 20: C = np.asarray(Image.open(OUT / f'T_Wall47_{i:02d}_C.png').resize((256, 256), Image.BOX), np.float32) / 255; T = np.stack([np.asarray(Image.fromarray(T[..., k]).resize((256, 256), Image.BOX)) for k in range(4)], -1)
    k = int(np.ceil(w / size)); full = int(round(C.shape[0] * w / size)); C = np.tile(C, (k, k, 1))[:full, :full]; T = np.tile(T, (k, k, 1))[:full, :full]
    x, y = T[..., 0] * 2 - 1, T[..., 1] * 2 - 1; z = np.sqrt(np.clip(1 - x * x - y * y, 0, 1)); L = np.array(sun) / np.linalg.norm(sun); nl = np.clip(x * L[0] + y * L[1] + z * L[2], 0, 1); H = L + [0, 0, 1]; H /= np.linalg.norm(H); nh = np.clip(x * H[0] + y * H[1] + z * H[2], 0, 1); r = T[..., 2]; e = 2 / np.maximum(r, .12) ** 4 * .5
    al = C ** 2.2 * np.array(tint) ** 2.2 / .75 ** 2.2 * (.75 ** 2.2 / .55); up = np.linspace(1, 0, full)[:, None] - y * 1.6 + x * .8; sky = (.10 + .35 * step(.15, .95, up)) * (1 - r) ** 3 * .7
    out = al * (np.array([.30, .34, .40]) * (.45 + .55 * T[..., 3:4]) + np.array([1.0, .93, .82]) * 1.05 * nl[..., None] * (.6 + .4 * T[..., 3:4])) + (sky * T[..., 3])[..., None] * np.array([.8, .95, 1.1]) + (.05 * (1 - r) * nh ** np.minimum(e, 400))[..., None]
    im = Image.fromarray((np.clip(out, 0, 1) ** (1 / 2.2) * 255).astype(np.uint8)); return im.resize((px, px), Image.LANCZOS)


def label(im, xy, s): d = ImageDraw.Draw(im); f = ImageFont.load_default(22); d.rectangle((xy[0], xy[1], xy[0] + d.textlength(s, font=f) + 12, xy[1] + 30), fill=(0, 0, 0)); d.text((xy[0] + 6, xy[1] + 2), s, font=f, fill=(255, 255, 255))


def sheet(job):
    kind, k = job
    if kind == 'tiled':        # four walls down, three tints across, each 3 x 3 tiles
        S = Image.new('RGB', (3 * 648, 4 * 648))
        for r in range(4):
            i = k * 4 + r
            for t in range(3): S.paste(lit(i, WALLS[i][5][t]), (t * 648, r * 648))
            label(S, (4, r * 648 + 4), f'{i} {WALLS[i][0]}  {WALLS[i][1] * 3:g} m wide')
    elif kind == 'close':      # 2.2 m of wall, about what fills the view from a few metres
        S = Image.new('RGB', (4 * 648, 2 * 648))
        for r in range(8): i = k * 8 + r; S.paste(lit(i, WALLS[i][5][0], metres=2.2), (r % 4 * 648, r // 4 * 648)); label(S, (r % 4 * 648 + 4, r // 4 * 648 + 4), f'{i} {WALLS[i][0]}  2.2 m')
    else:                      # 30 m of wall, to look for visible repeats
        S = Image.new('RGB', (4 * 648, 4 * 648))
        for i in range(16): S.paste(lit(i, WALLS[i][5][0], metres=30), (i % 4 * 648, i // 4 * 648)); label(S, (i % 4 * 648 + 4, i // 4 * 648 + 4), f'{i} {WALLS[i][0]}  30 m')
    S.save(SHEETS / f'walls47_{kind}_{k}.jpg', quality=90); return job


def task(j): return build(j) if isinstance(j, int) else grime() if j == 'grime' else sheet(j)


def main():
    OUT.mkdir(exist_ok=True); SHEETS.mkdir(parents=True, exist_ok=True); arg = sys.argv[1:]; ids = [int(a) for a in arg if a.isdigit()] or ([] if arg else list(range(16)))
    with ProcessPoolExecutor(6) as ex:
        list(ex.map(task, ids + (['grime'] if not arg or 'grime' in arg else [])))
        info = []
        for i, w in enumerate(WALLS):
            c, n = Image.open(OUT / f'T_Wall47_{i:02d}_C.png'), Image.open(OUT / f'T_Wall47_{i:02d}_N.png'); C, T = np.asarray(c, np.float32) / 255, np.asarray(n, np.float32) / 255; info.append(dict(index=i, name=w[0], size_m=w[1], avg_rgb=[round(float(v), 4) for v in C.mean((0, 1))], rough_avg=round(float(T[..., 2].mean()), 4)))
            g = C.mean(-1); seam = max(np.abs(g[0] - g[-1]).mean() / np.abs(np.diff(g, axis=0)).mean(1).max(), np.abs(g[:, 0] - g[:, -1]).mean() / np.abs(np.diff(g, axis=1)).mean(0).max()); small = np.asarray(Image.fromarray((g * 255).astype(np.uint8)).resize((8, 8), Image.BOX), float)
            ok = c.mode == 'RGB' and n.mode == 'RGBA' and c.size == n.size == (1024, 1024) and seam < 1.15 and .70 <= g.mean() <= .80
            print(f'{i:2d} {w[0]:22s} {w[1]} m  mean {g.mean():.3f} contrast {g.std():.3f} seam/worst inner line {seam:.2f} large-scale spread {small.std() / 255:.4f} normal mean {T[..., 0].mean():.3f},{T[..., 1].mean():.3f} rough {T[..., 2].mean():.2f} {"OK" if ok else "BAD"}')
        (HERE / 'walls47.json').write_text(json.dumps(info, indent=1))
        pick = Image.open(OUT / 'T_Grime47.png'); S = Image.new('L', (1296, 1296)); [S.paste(b.resize((648, 648)), (k % 2 * 648, k // 2 * 648)) for k, b in enumerate(pick.split())]; S.save(SHEETS / 'grime47.jpg', quality=90)      # R G over B A
        if not arg or 'sheets' in arg: list(ex.map(task, [('tiled', k) for k in range(4)] + [('close', 0), ('close', 1), ('far', 0)]))


if __name__ == '__main__': main()
