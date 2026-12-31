"""Draws 128 invented number plates, 8 across and 16 down, 256 x 64 pixels each: Saved/Gfx/duet/T_Car_Plates_BC.png.
uv run --no-project --with pillow python Tools/Gfx/duet/make_plates.py
Plates 0 and 1 are the two that were painted on every car before. The game gives a car a number from 2 to 127."""
import os, random
from PIL import Image, ImageDraw, ImageFont
R = os.path.abspath(os.path.join(os.path.dirname(__file__), '../../..')) + '/'
OLD = Image.open(R + 'Tools/PhotoAsset/Incoming/DuetJobs/Job1_Cars_Batch1/Textures/T_Car_Exterior_BC.png').convert('RGB')
WHITE, NAVY, BLUE, LIGHT = (234, 235, 229), (24, 33, 95), (39, 70, 140), (235, 238, 245)
COLS, ROWS, W, H, Z = 8, 16, 256, 64, 4   # Z = drawn this much larger, then made smaller
font = lambda px: ImageFont.truetype('C:/Windows/Fonts/verdanab.ttf', px)
BIG, SMALL = font(36 * Z), font(8 * Z)

# No vowels, so no words. No letters that look like digits. The rest are short forms that mean something rude or unpleasant.
LETTERS = 'BCDGHJKLMNPRTVWXZ'
BAD = ('BJ', 'HJ', 'BDSM', 'CNT', 'CP', 'DCK', 'DGN', 'DK', 'GTM', 'HH', 'JZ', 'KGB', 'KKK', 'KMN', 'NGR', 'NZ', 'PCP', 'PRC', 'TT', 'TRD', 'WTC', 'WNK', 'XXX', 'CRP', 'DMN', 'MDM', 'MG', 'BMW', 'GMC', 'VW', 'BTCH', 'BCH', 'WHR', 'WP', 'KL', 'DTH', 'KLR', 'NTL')
NUMBERS = ('13', '14', '18', '69', '88', '187', '420', '666', '911')
def fine(t):
    a, n = ''.join(c for c in t if c.isalpha()), ''.join(c for c in t if c.isdigit())
    return len(set(a)) == len(a) and not any(b in a for b in BAD) and not any(b in n for b in NUMBERS) and t not in ('KT4 81R', 'RVM 2Q6')
def make(rng, kind):
    l, d = (lambda: rng.choice(LETTERS)), (lambda: rng.choice('23456789'))
    return f'{l()}{l()}{d()} {d()}{d()}{l()}' if kind == 0 else f'{l()}{l()}{l()} {d()}{l()}{d()}' if kind == 1 else f'{l()}{l()}{l()} {d()}{d()}{d()}'
def texts():
    rng, out = random.Random(604), []
    while len(out) < COLS * ROWS - 2:
        t = make(rng, len(out) % 3)
        if fine(t) and t not in out: out.append(t)
    return out
def plate(text):
    im = Image.new('RGB', (W * Z, H * Z), WHITE); d = ImageDraw.Draw(im); r = lambda *v: [round(x * Z) for x in v]
    d.rectangle(r(2, 3, 253.5, 60.5), fill=NAVY); d.rectangle(r(4.5, 5.5, 251, 58), fill=WHITE); d.rectangle(r(5, 6, 250.5, 15), fill=BLUE)
    d.text((W * Z / 2, 10.5 * Z), 'NORTHWEST COAST', font=SMALL, fill=LIGHT, anchor='mm')
    b = d.textbbox((0, 0), 'H', font=BIG); y = 38.5 * Z - (b[1] + b[3]) / 2   # every plate on the same line, whatever its letters
    d.text((W * Z / 2, y), text, font=BIG, fill=NAVY, anchor='ma'); assert d.textlength(text, font=BIG) < 236 * Z, text
    return im.resize((W, H), Image.LANCZOS)

T = texts(); atlas = Image.new('RGB', (COLS * W, ROWS * H), WHITE)
for i in range(COLS * ROWS):
    if i < 2: p = OLD.crop((1536, 1024 + 128 * i, 2048, 1152 + 128 * i)).resize((W, H), Image.LANCZOS)
    else: p = plate(T[i - 2])
    atlas.paste(p, (i % COLS * W, i // COLS * H))
assert len(set(T)) == 126 and atlas.size == (2048, 1024)
atlas.save(R + 'Saved/Gfx/duet/T_Car_Plates_BC.png'); print(len(T) + 2, 'plates', ' '.join(t.replace(' ', '') for t in T))
