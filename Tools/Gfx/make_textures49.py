"""Original textures for sky and driving effects (no third-party sources). Tools/PhotoAsset/.venv/Scripts/python.exe Tools/Gfx/make_textures49.py"""
from pathlib import Path
import numpy as np
from PIL import Image
OUT = Path(__file__).parent / 'Textures'; rng = np.random.default_rng(4949)


def fbm(n, slope, lo=1):
    """Tileable noise: random spectrum with a power-law falloff."""
    f = np.hypot(*np.meshgrid(np.fft.fftfreq(n) * n, np.fft.fftfreq(n) * n)); f[0, 0] = 1
    a = np.where(f < lo, 0, f ** -slope)
    x = np.fft.ifft2(np.fft.fft2(rng.standard_normal((n, n))) * a).real
    r = x.argsort(None).argsort().reshape(n, n) / (n * n - 1)  # even histogram, so coverage equals the threshold
    return r


n = 1024
big, fine = fbm(n, 1.9, 2), fbm(n, 1.35, 6)
stars = np.zeros((n, n)); k = 520; y, x = rng.integers(0, n, (2, k)); stars[y, x] = rng.random(k) ** 3 * .9 + .1
stars = np.maximum.reduce([stars, np.roll(stars, 1, 0) * .45, np.roll(stars, 1, 1) * .45])
Image.fromarray((np.dstack([big, fine, stars]) * 255).astype('u1')).save(OUT / 'T_SkyNoise49.png')
m = 256; g = np.linspace(-1, 1, m); X, Y = np.meshgrid(g, g); r = np.hypot(X, Y)
soft = np.clip(1 - r, 0, 1); soft = soft * soft * (3 - 2 * soft)
puff = np.clip(soft * (.45 + 1.0 * fbm(m, 1.7, 2)) * 1.15, 0, 1)
drops = np.clip((fbm(m, .5, 14) - .86) * 9, 0, 1) * soft
Image.fromarray((np.dstack([puff, np.clip(drops + soft * .10, 0, 1), soft]) * 255).astype('u1')).save(OUT / 'T_Puff49.png')
print('ok')
