"""Copies the BigSoundBank recordings from Downloads to Incoming/Sounds62 as plain 48 kHz WAV named by id, whatever format they came in, and checks them against SOUND_LIST.md.
uv run --no-project --with numpy --with scipy --with soundfile python -I Tools/Gfx/sound/collect.py"""
import re; from pathlib import Path; import soundfile as sf; from scipy.signal import resample_poly
R = Path(__file__).resolve().parents[3]; O = R / 'Tools/PhotoAsset/Incoming/Sounds62'; want = {b: a for a, b in re.findall(r'\[(.*?)\]\(https://bigsoundbank.com/s(\d{4})', (R / 'SOUND_LIST.md').read_text(encoding='utf8'))}
have = {}
for p in (Path.home() / 'Downloads').rglob('*'):
    m = re.search(r'\(ID (\d{4})\)|[-_ s](\d{4})[-_. ]', p.name) if 'bigsoundbank' in p.name.lower() and p.suffix.lower() in ('.wav', '.mp3', '.flac', '.ogg', '.aiff', '.aif') else None
    if m: have.setdefault(m[1] or m[2], p)
for i, n in want.items():
    if i not in have: print('MISSING', i, n); continue
    x, sr = sf.read(have[i], always_2d=True)
    if sf.info(have[i]).format != 'WAV': print(i, n, 'came as', sf.info(have[i]).format, have[i].name)
    if sr != 48000: x = resample_poly(x, 160, 147) if sr == 44100 else resample_poly(x, 48000, sr)
    sf.write(O / f'{i}.wav', x, 48000, subtype='FLOAT')
print(len([i for i in want if i in have]), 'of', len(want), '| not on the list:', [p.name for k, p in have.items() if k not in want])
