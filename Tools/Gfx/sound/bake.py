"""Cuts the recordings into seamless loops and crash hits at one common loudness (Saved/Gfx/sound/*.wav).
uv run --no-project --with numpy --with scipy --with soundfile python Tools/Gfx/sound/bake.py"""
from pathlib import Path; import numpy as np, soundfile as sf; from scipy.signal import butter, sosfiltfilt, correlate
R = Path(__file__).resolve().parents[3]; I = R / 'Tools/PhotoAsset/Incoming/Sounds62'; O = R / 'Saved/Gfx/sound'; O.mkdir(parents=True, exist_ok=True); SR = 48000; rng = np.random.default_rng(62)
def load(i, a=0, b=None, mono=True):
    x, _ = sf.read(I / f'{i}.wav', always_2d=True); x = x[int(a * SR):int(b * SR) if b else None]; return x.mean(1, keepdims=True) if mono else x
def filt(x, kind, f): return sosfiltfilt(butter(2, f, kind, fs=SR, output='sos'), x, axis=0)
def rms(x): return np.sqrt((x ** 2).mean())
def level(x, db=-20.):
    x = x * 10 ** (db / 20) / rms(x); return np.where(np.abs(x) > .7, np.sign(x) * (.7 + .28 * np.tanh((np.abs(x) - .7) / .28)), x)
def save(n, x): sf.write(O / f'S_{n}.wav', x, SR, subtype='PCM_16'); return x
def loop(x, fade=1.):
    """Long recordings: the end melts into the start."""
    x = filt(x, 'high', 28); n = int(fade * SR); t = np.linspace(0, np.pi / 2, n)[:, None]; y = x[:-n].copy(); y[:n] = x[:n] * np.sin(t) + x[-n:] * np.cos(t); return y
def even(x, win=.35):
    """Takes slow loudness swings out."""
    e = np.sqrt(np.maximum(filt(x.mean(1, keepdims=True) ** 2, 'low', 1 / win), 1e-9)); return x * np.clip(rms(x) / e, .35, 2.8)
def grains(x, secs, g=.32, ov=.09, reach=.014):
    """Short steady recordings: overlapping pieces, each lined up with the one before, so no beat repeats."""
    x = filt(x, 'high', 28); G, V, K = int(g * SR), int(ov * SR), int(reach * SR); t = np.linspace(0, np.pi / 2, V)[:, None]; up, dn = np.sin(t) ** 2, np.cos(t) ** 2; out = x[:G].copy(); last = 0
    def best(tail, lo):
        s = x[lo:lo + V + 2 * K, 0]; c = correlate(s, tail[:, 0], 'valid'); e = np.sqrt(np.convolve(s ** 2, np.ones(V), 'valid')) + 1e-9; return lo + int(np.argmax(c / e))
    while len(out) < secs * SR:
        for _ in range(20):
            lo = int(rng.integers(0, len(x) - G - 2 * K - 1))
            if abs(lo - last) > .12 * SR: break
        last = lo; s = best(out[-V:], lo); p = x[s:s + G]; out[-V:] = out[-V:] * dn + p[:V] * up; out = np.vstack([out, p[V:]])
    s = max(0, best(out[:V], int(rng.integers(0, len(x) - V - 2 * K - 1)))); out[:V] = out[:V] * up + 0 * out[:V]; tail = out[-V:].copy(); out = out[:-V]; out[:V] = out[:V] + tail * dn
    return out
def steady(x, f0, f1, ref):
    """Resamples a rising engine note to one pitch."""
    n = len(x); rate = ref / np.linspace(f0, f1, n); pos = np.cumsum(rate); pos = pos[pos < 1e12]; grid = np.interp(np.arange(0, pos[-1]), pos, np.arange(n)); return np.interp(grid, np.arange(n), x[:, 0])[:, None]
made = {}
def put(n, x, db=-20.): made[n] = save(n, level(x, db))
# engines (the revs each was recorded at are in YaletownAudioComponent.cpp)
put('Eng_Small', loop(even(load('0966', 10, 34)))); put('Eng_Courier', loop(even(load('0896', 3, 15.8))))
put('Eng_V8', loop(even(load('0534', 13.6, 19.8)), .6)); put('Eng_V8Load', grains(even(load('0534', 9.3, 11.4)), 9))
put('Eng_High', grains(even(steady(load('0600', 1.45, 2.65), 186, 238, 215)), 9, .26)); put('Eng_Diesel', loop(even(load('0967', 8, 30))))
put('Squeal', grains(even(load('2371', 4.45, 6.3)), 8)); put('Squeal2', grains(even(load('2369', .05, 1.75)), 8)); put('Roll', grains(even(load('2987', 5.2, 7.6)), 8))
put('RainRoof', loop(load('1293', 5, 40))); put('RainRoad', loop(load('1289', 3, 30))); put('RainGlass', loop(load('1295', 2, 28))); put('Cabin', loop(even(load('3098', 17, 48, False), 2)))
# city beds stay stereo
put('Street', loop(load('2372', 0, 53, False), 2)); put('Cafe', loop(even(load('3542', 33, 63, False), 3), 2)); put('Crowd', loop(load('3515', 32, 76, False), 2)); put('Traffic', loop(load('1080', 0, 75, False), 2))
put('Gulls', loop(load('2573', 0, 50, False), 2)); put('Marina', loop(load('1444', 22, 62, False), 2) * 1. ); put('Masts', loop(even(load('2443', 4, 60), 3), 2)); put('Train', grains(even(load('3374', 3, 6.6)), 9, .5, .15))
# one-shots
def shot(n, x, peak=.9):
    e = int(.06 * SR); x = x.copy(); x[-e:] *= np.linspace(1, 0, e)[:, None]; made[n] = save(n, x * peak / np.abs(x).max())
shot('Horn1', load('0257')); shot('Horn2', load('0258')); shot('HornTruck', load('2721', 0, 1.2)); shot('Ship', load('0261')); shot('Siren', load('1463', 0, 20) * .5)
def mix(secs, *parts):
    y = np.zeros((int(secs * SR), 1))
    for at, gain, x in parts:
        s = int(at * SR); n = min(len(x), len(y) - s); y[s:s + n] += gain * x[:n] / np.abs(x).max()
    return y
def pitch(x, k): return np.interp(np.arange(0, len(x) - 1, k), np.arange(len(x)), x[:, 0])[:, None]
door = [load('0655', a, a + .5) for a in (0, 3.4, 6.4, 10)]; bar = [load('1771'), load('1773', 0, .8)]; bars = [load('1776', 0, 1.6), load('1777', 0, 1.4)]; mirror, burst, broken = load('0387'), load('0148'), load('0771', 0, 1)
def onset(x):
    k = np.argmax(np.abs(x[:, 0]) > .25 * np.abs(x).max()); return x[max(0, k - 96):]
door, bar, bars = [[onset(x) for x in L] for L in (door, bar, bars)]; mirror, burst, broken = onset(mirror), onset(burst), onset(broken)
thud = [filt(pitch(d, .55), 'low', 420) for d in door]
for v in range(3):
    d, b, B = door[v], bar[v % 2], bars[v % 2]; k = (.9, 1., 1.12)[v]
    shot(f'Hit_Light{v + 1}', mix(.8, (0, .8, pitch(d, k)), (.004, .28, pitch(b, k * .8))), .7)
    shot(f'Hit_Mid{v + 1}', mix(1.5, (0, 1., thud[v]), (0, .5, d), (.012, .5, pitch(b, k * .7)), (.05, .3, pitch(broken, k))), .85)
    shot(f'Hit_Hard{v + 1}', np.tanh(1.7 * mix(2.2, (0, 1., thud[v]), (.03, .6, thud[(v + 1) % 4]), (.0, .6, pitch(B, k * .62)), (.02, .45, pitch(b, k * .55)), (.035, .55, pitch(burst, k)), (.16, .3, pitch(mirror, k)), (.45, .16, pitch(broken, k)))), .95)
for n, x in made.items():
    j = np.abs(x[0] - x[-1]).max(); h = int(.25 * SR); e = [20 * np.log10(rms(x[a:a + h]) + 1e-9) for a in range(0, len(x) - h, h)]
    print(f'{n:12s} {len(x) / SR:5.1f}s {x.shape[1]}ch peak {np.abs(x).max():.2f} rms {20 * np.log10(rms(x)):.0f} quarter-second range {min(e):.0f}..{max(e):.0f} seam {j:.3f}')
