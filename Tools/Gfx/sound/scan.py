"""Lists the BigSoundBank recordings in Downloads against SOUND_LIST.md, with a loudness and pitch profile. Read only.  uv run --no-project --with numpy --with scipy python -I Tools/Gfx/sound/scan.py"""
import re, warnings; from pathlib import Path; import numpy as np; from scipy.io import wavfile; from scipy.signal import resample_poly
warnings.filterwarnings('ignore'); R = Path(__file__).resolve().parents[3]; D = Path.home() / 'Downloads'
want = dict(re.findall(r'\[(.*?)\]\(https://bigsoundbank.com/s(\d{4})', (R / 'SOUND_LIST.md').read_text(encoding='utf8')) and [(b, a) for a, b in re.findall(r'\[(.*?)\]\(https://bigsoundbank.com/s(\d{4})', (R / 'SOUND_LIST.md').read_text(encoding='utf8'))])
have = {m[1]: p for p in D.glob('*BigSoundBank*.wav') if (m := re.search(r'\(ID (\d{4})\)', p.name))}
for i, n in want.items():
    if i not in have: print(i, n, 'MISSING'); continue
    sr, x = wavfile.read(have[i]); x = x.astype(float) / (np.iinfo(x.dtype).max if x.dtype.kind == 'i' else 1); m = x.mean(1) if x.ndim > 1 else x
    k = max(1, len(m) // 12); env = [int(round(20 * np.log10(np.sqrt(np.mean(m[j * k:(j + 1) * k] ** 2)) + 1e-9))) for j in range(12)]
    print(i, n, f'{sr} Hz {1 if x.ndim < 2 else x.shape[1]}ch {len(m) / sr:.1f}s peak {np.abs(m).max():.2f} dB', env)
print('extra', [p.name for k, p in have.items() if k not in want])
