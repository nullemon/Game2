"""Review images for the final hero sprites: strip of all 9 frames on dark, an in-context contact
sheet (amber/mire backdrops at true 56 px radius), and an animated GIF of the puff loop.

usage: python hero_review.py [sprite_dir]
"""
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ingame  # noqa: E402

SRC = sys.argv[1] if len(sys.argv) > 1 else "/tmp/claude-0/hero_final"
OUT = "/tmp/claude-0/review"
FONT = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 15)
names = [f"hero_{k}" for k in range(8)] + ["hero_dead"]
ims = [Image.open(f"{SRC}/{n}.png").convert("RGBA") for n in names]
os.makedirs(OUT, exist_ok=True)

# 1) strip, 2x scale, with the 56 px collision circle hinted on frame 0
S = 2
cell = 192 * S
strip = Image.new("RGBA", (cell * 9 + 20 * 10, cell + 60), (14, 15, 20, 255))
d = ImageDraw.Draw(strip)
for i, (n, im) in enumerate(zip(names, ims)):
    x = 20 + i * (cell + 20)
    d.rectangle((x, 20, x + cell - 1, 20 + cell - 1), fill=(24, 26, 33, 255))
    strip.alpha_composite(im.resize((cell, cell), Image.LANCZOS), (x, 20))
    if i == 0:
        c = 20 + cell // 2
        d.ellipse((x + cell // 2 - 56 * S, c - 56 * S, x + cell // 2 + 56 * S, c + 56 * S), outline=(90, 160, 140), width=1)
    d.text((x + cell // 2, cell + 30), n, font=FONT, fill=(150, 150, 160), anchor="ma")
strip.convert("RGB").save(f"{OUT}/hero_final_strip.jpg", quality=92)

# 2) contact sheet: every frame in context at true size on both darkened backdrops
size = (300, 220)
rows = [("amber_sky.png", (300, 250, 1500, 1130)), ("mire_sky.png", (500, 200, 1700, 1080))]
sheet = Image.new("RGBA", (size[0] * 9 + 8 * 4, size[1] * 2 + 4), (0, 0, 0, 255))
for r, (bgname, box) in enumerate(rows):
    for i, im in enumerate(ims):
        bg = ingame.backdrop(bgname, box, size, dark=0.55)
        bg.alpha_composite(ingame.ground(size, 3 + r))
        bg.alpha_composite(im, (size[0] // 2 - 96, int(size[1] * 0.45) - 96))
        sheet.alpha_composite(bg, (i * (size[0] + 4), r * (size[1] + 4)))
sheet.convert("RGB").save(f"{OUT}/hero_final_contact.jpg", quality=92)

# 3) animated GIF of the loop (0..7) in context
frames = []
for im in ims[:8]:
    bg = ingame.backdrop("mire_sky.png", (500, 200, 1700, 1080), size, dark=0.55)
    bg.alpha_composite(ingame.ground(size, 4))
    bg.alpha_composite(im, (size[0] // 2 - 96, int(size[1] * 0.45) - 96))
    frames.append(bg.convert("RGB").resize((size[0] * 2, size[1] * 2), Image.LANCZOS))
frames[0].save(f"{OUT}/hero_final_loop.gif", save_all=True, append_images=frames[1:], duration=90, loop=0)

# sanity: alpha extents
for n, im in zip(names, ims):
    a = np.asarray(im)[..., 3]
    ys, xs = np.nonzero(a > 8)
    print(n, im.size, "alpha bbox", xs.min(), xs.max(), ys.min(), ys.max())
print("->", OUT)
