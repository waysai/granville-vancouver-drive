"""32 more shop signs (invented names) in the layout of the kit's own sign texture: 2 columns, 16 rows, 1024 x 128 each. Writes Tools/Gfx/Textures/T_KitSigns2.png. Fonts: Roboto (Apache 2.0, ships with Unreal)."""
import os
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter
F = Path(os.environ['USERPROFILE']) / 'Epic Games/UE_5.9/Engine/Content/Slate/Fonts'; font = lambda n, s: ImageFont.truetype(str(F / f'Roboto-{n}.ttf'), s)
# name, line below, board, text, weight, glow
S = [('Cobble & Rye', 'WHISKY ROOM', '#1d1a17', '#e9c37a', 'BoldCondensed', 0), ('GASLAMP GOODS', 'LEATHER · CANVAS', '#23392f', '#f0e3c0', 'Bold', 0), ('Rainy Day Records', 'BUY · SELL · TRADE', '#5a1420', '#f6dcae', 'Black', 0), ('Foghorn Coffee', 'ROASTED HERE', '#e9dcc3', '#3a241a', 'Bold', 0),
     ('IRON ANCHOR', 'TATTOO', '#101214', '#f1f1ee', 'Black', 0), ('Tin Whistle', 'PUB & OYSTERS', '#17324a', '#f3cf86', 'Bold', 0), ('Red Maple Hats', 'MADE BY HAND', '#8d1f1c', '#fff1da', 'Bold', 0), ('Saltbox Studio', 'CERAMICS', '#dfe4e2', '#27424c', 'Light', 0),
     ('Golden Carp', 'SEAFOOD RESTAURANT', '#9b1714', '#ffd982', 'Black', 0), ('Lotus Garden Tea', 'LOOSE LEAF · GIFTS', '#164536', '#f2d58c', 'Bold', 0), ('Double Crane', 'BARBECUE HOUSE', '#b3261b', '#fff0c4', 'Black', 0), ('Plum Blossom', 'BAKERY', '#f3dede', '#8b2344', 'Bold', 0),
     ('NEON ALLEY', 'ARCADE BAR', '#120a1e', '#ff63c4', 'Black', 1), ('ENCORE', 'GUITARS · AMPS', '#0e1218', '#6fe0ff', 'Black', 1), ('Midnight Slice', 'PIZZA UNTIL 3', '#151515', '#ff8d3a', 'Black', 1), ('VELVET ROOM', 'COCKTAILS', '#1c0a14', '#ff7f9d', 'Light', 1),
     ('NORTH & PINE', 'OUTDOOR CLOTHING', '#24352b', '#f4f1e6', 'Bold', 0), ('Maison Alder', 'WOMENSWEAR', '#f1eeea', '#191919', 'Light', 0), ('KINDRED', 'SHOES', '#c7502e', '#fff7ec', 'Black', 0), ('Pixel & Thread', 'SNEAKERS', '#f4f4f2', '#2a49c8', 'Black', 0),
     ('Sora Sushi', 'TAKE OUT', '#1b1c1f', '#f0ece2', 'Bold', 0), ('Kimchi House', 'KOREAN KITCHEN', '#f6c744', '#2a1712', 'Black', 0), ('Olive & Lemon', 'GREEK TAVERNA', '#e8edf2', '#1f5ca8', 'Bold', 0), ('Spice Route', 'CURRY · DOSA', '#73240f', '#ffd27a', 'Bold', 0),
     ('Seawall Cycles', 'RENTALS', '#0f6f78', '#ffffff', 'Bold', 0), ('Bayview Cleaners', 'SAME DAY', '#dbe9f3', '#164a80', 'Bold', 0), ('Beach Avenue Market', 'OPEN LATE', '#1f6a3a', '#fff6d8', 'Bold', 0), ('Sunset Gelato', '24 FLAVOURS', '#fbd5c5', '#a12a55', 'Black', 0),
     ('Harbour Dental', 'NEW PATIENTS', '#f3f7f8', '#0d7c86', 'Light', 0), ('Meridian Travel', 'TICKETS · TOURS', '#12325e', '#ffffff', 'Bold', 0), ('PAPER & INK', 'PRINT SHOP', '#efe9dd', '#20252b', 'Black', 0), ('Corner Pantry', 'GROCERY · DELI', '#2f4a27', '#f7ecc9', 'Bold', 0)]
A = Image.new('RGB', (2048, 2048))
for i, (n, sub, bg, fg, w, glow) in enumerate(S):
    c = Image.new('RGB', (1024, 128), bg); d = ImageDraw.Draw(c); s = 74
    while font(w, s).getlength(n) > 800: s -= 2
    if glow:
        g = Image.new('RGB', c.size, bg); ImageDraw.Draw(g).text((512, 52), n, font=font(w, s), fill=fg, anchor='mm'); c = Image.blend(c, g.filter(ImageFilter.GaussianBlur(7)), .8); d = ImageDraw.Draw(c)
    if i % 3 == 0: d.rectangle((7, 7, 1016, 120), outline=fg, width=3)
    elif i % 3 == 1: d.line((60, 98, 300, 98), fill=fg, width=3); d.line((724, 98, 964, 98), fill=fg, width=3)
    d.text((512, 50), n, font=font(w, s), fill=fg, anchor='mm'); d.text((512, 100), sub, font=font('Bold', 21), fill=fg, anchor='mm'); A.paste(c, (i % 2 * 1024, i // 2 * 128))
A.save(Path(__file__).resolve().parents[1] / 'Textures/T_KitSigns2.png'); A.resize((1024, 1024)).save('Saved/Gfx/signs2.jpg'); print(len(S))
