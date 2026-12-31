"""Levels, clipping and spectrum balance of the silent sound tests, plus a picture of each.  uv run --no-project --with numpy --with scipy --with soundfile --with pillow python Tools/Gfx/sound/analyse.py [names]"""
import sys; from pathlib import Path; import numpy as np, soundfile as sf; from scipy.signal import stft; from PIL import Image, ImageDraw
D = Path(__file__).resolve().parents[3] / 'Saved/Gfx/sound'; F = sorted(p for p in D.glob('test_*.wav') if len(sys.argv) < 2 or p.stem[5:] in sys.argv[1:]); rows = []
for p in F:
    x, sr = sf.read(p, always_2d=True); m = x.mean(1); n = sr; e = [int(round(20 * np.log10(np.sqrt((x[k:k + n] ** 2).mean()) + 1e-9))) for k in range(0, len(x) - n // 2, n)]
    f, t, Z = stft(m, sr, nperseg=4096); P = np.abs(Z) ** 2; b = [P[(f >= a) & (f < c)].sum() for a, c in ((20, 250), (250, 2000), (2000, 8000), (8000, 20000))]; b = [int(round(100 * v / (sum(b) + 1e-20))) for v in b]
    hop = int(.05 * sr); q = np.sqrt([(m[k:k + hop] ** 2).mean() for k in range(0, len(m) - hop, hop)]); gaps = int((q < 1e-5).sum())
    print(f'{p.stem[5:]:7s} {len(x) / sr:.0f}s peak {np.abs(x).max():.2f} clipped {int((np.abs(x) >= .999).sum())} silent {gaps * .05:.1f}s bands low/mid/high/air {b}% dB/s {e}')
    fy = np.geomspace(40, 16000, 200)[::-1]; S = 10 * np.log10(P[np.searchsorted(f, fy).clip(0, len(f) - 1)] + 1e-10); S = np.clip((S + 85) / 60, 0, 1); im = Image.fromarray((S * 255).astype('uint8')).resize((900, 150)); ImageDraw.Draw(im).text((5, 5), p.stem[5:], 255); rows.append(im)
if rows:
    o = Image.new('L', (900, 155 * len(rows))); [o.paste(r, (0, 155 * i)) for i, r in enumerate(rows)]; o.save(D / 'tests.png')
