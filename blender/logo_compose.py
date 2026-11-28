"""Composite the jelly hero into the open "O" of the rendered wordmark (run with system python3 + PIL).

python3 blender/logo_compose.py /tmp/claude-0/logo/letters.png game/assets/sprites/hero_0.png game/assets/ui/logo.png
"""
import json
import os
import sys
from PIL import Image, ImageFilter

letters_p, hero_p, out_p = sys.argv[1:4]
letters = Image.open(letters_p).convert('RGBA')
meta = json.load(open(os.path.splitext(letters_p)[0] + '.json'))
hero = Image.open(hero_p).convert('RGBA')
ppu = meta['cap'] / 0.72          # pixels per Blender unit
# Close up the gap: slide everything right of the O's centre to the left; the jelly
# sits exactly over the seam, so the vine stays continuous to the eye.
shift = round(0.15 * ppu)
cut = round(meta['ocx'])
left = letters.crop((0, 0, cut, letters.height))
right = letters.crop((cut, 0, letters.width, letters.height))
letters = Image.new('RGBA', letters.size, (0, 0, 0, 0))
letters.alpha_composite(left, (0, 0))
letters.alpha_composite(right, (cut - shift, 0))
meta['ocx'] -= shift / 2
# hero sprite: bell centre (96,96), radius 56 px; bell as tall as the lowercase-free caps (~0.5 em)
r = 0.255 * ppu
k = r / 56
h = hero.resize((round(hero.width * k), round(hero.height * k)), Image.LANCZOS)
meta['ocy'] += 0.07 * ppu        # letters' vertical middle (camera centre)
x = round(meta['ocx'] - 96 * k)
y = round(meta['ocy'] - 96 * k)
# soft warm halo behind the jelly so its eyes read as the O's "glow"
glow = Image.new('RGBA', letters.size, (0, 0, 0, 0))
from PIL import ImageDraw
hs = round(r * 6)
halo = Image.new('RGBA', (hs, hs), (255, 196, 110, 0))
d = ImageDraw.Draw(halo)
d.ellipse((hs / 2 - r * 1.5, hs / 2 - r * 1.5, hs / 2 + r * 1.5, hs / 2 + r * 1.5), fill=(255, 196, 110, 60))
halo = halo.filter(ImageFilter.GaussianBlur(r * 0.5))
glow.alpha_composite(halo, (round(meta['ocx'] - hs / 2), round(meta['ocy'] - hs / 2)))
out = Image.new('RGBA', letters.size, (0, 0, 0, 0))
out.alpha_composite(glow)
out.alpha_composite(letters)
out.alpha_composite(h, (x, y))
bbox = out.getbbox()
out = out.crop((max(0, bbox[0] - 12), max(0, bbox[1] - 12), min(out.width, bbox[2] + 12), min(out.height, bbox[3] + 12)))
out.save(out_p, optimize=True)
print(out_p, out.size)
