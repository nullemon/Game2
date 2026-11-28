"""Review images for the dark Bubble Jelly sprites.

- jelly_strip.jpg   : all 9 sprites at 2x on dark, with the 56 px collision circle on frame 0
- jelly_contact.jpg : every sprite at true size on a bright golden backdrop and a dark mire backdrop,
                      each next to pure-black silhouette terrain (as in the game's foreground)
- jelly_loop.gif    : the 8-frame pulse loop in context (bright and dark side by side)

usage: python jelly_review.py [sprite_dir]
"""
import math
import os
import random
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

SRC = sys.argv[1] if len(sys.argv) > 1 else "/home/user/Game2/game/assets/sprites"
OUT = "/tmp/claude-0/review"
BG = "/home/user/Game2/game/assets/bg/"
FONT = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 15)
names = [f"hero_{k}" for k in range(8)] + ["hero_dead"]
ims = [Image.open(f"{SRC}/{n}.png").convert("RGBA") for n in names]
os.makedirs(OUT, exist_ok=True)


def load_bg(name):
    for ext in (".png", ".webp"):
        if os.path.exists(BG + name + ext):
            return Image.open(BG + name + ext).convert("RGB")
    raise FileNotFoundError(name)


def backdrop(name, box, size, bright=1.0):
    im = load_bg(name).crop(box).resize(size, Image.LANCZOS)
    return ImageEnhance.Brightness(im).enhance(bright).convert("RGBA")


def silhouettes(size, seed):
    """Pure-black terrain: a lumpy ground, an overhang from the top, a thin hanging vine."""
    w, h = size
    rnd = random.Random(seed)
    img = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    ph = [rnd.uniform(0, 6) for _ in range(4)]
    pts = [(0, h)] + [(x, h * 0.8 + 14 * math.sin(x / 60 + ph[0]) + 6 * math.sin(x / 17 + ph[1])) for x in range(0, w + 6, 6)] + [(w, h)]
    d.polygon(pts, fill=(0, 0, 0, 255))
    top = [(0, 0)] + [(x, h * 0.13 + 12 * math.sin(x / 45 + ph[2]) + 5 * math.sin(x / 11 + ph[3])) for x in range(0, int(w * 0.55), 6)] + [(int(w * 0.55), 0)]
    d.polygon(top, fill=(0, 0, 0, 255))
    vx = w * 0.72
    d.line([(vx + 6 * math.sin(y / 14), y) for y in range(0, int(h * 0.5), 4)], fill=(0, 0, 0, 255), width=3)
    return img.filter(ImageFilter.GaussianBlur(0.6))


BACKS = [("amber_sky", (500, 150, 1500, 750), 1.15, "bright golden"), ("mire_sky", (500, 200, 1700, 1080), 0.6, "dark mire")]


def scene_tile(im, back, size=(300, 220), seed=1):
    name, box, br, _ = back
    bg = backdrop(name, box, size, br)
    bg.alpha_composite(silhouettes(size, seed))
    bg.alpha_composite(im, (int(size[0] * 0.42) - 96, int(size[1] * 0.47) - 96))
    return bg


# 1) strip
S = 2
cell = 192 * S
strip = Image.new("RGBA", (cell * 9 + 20 * 10, cell + 60), (14, 15, 20, 255))
d = ImageDraw.Draw(strip)
for i, (n, im) in enumerate(zip(names, ims)):
    x = 20 + i * (cell + 20)
    d.rectangle((x, 20, x + cell - 1, 20 + cell - 1), fill=(30, 32, 40, 255))
    strip.alpha_composite(im.resize((cell, cell), Image.LANCZOS), (x, 20))
    if i == 0:
        c = 20 + cell // 2
        d.ellipse((x + cell // 2 - 56 * S, c - 56 * S, x + cell // 2 + 56 * S, c + 56 * S), outline=(90, 200, 170), width=1)
    d.text((x + cell // 2, cell + 30), n, font=FONT, fill=(150, 150, 160), anchor="ma")
strip.convert("RGB").save(f"{OUT}/jelly_strip.jpg", quality=92)

# 2) contact sheet at true size
size = (300, 220)
sheet = Image.new("RGBA", (size[0] * 9 + 8 * 4, size[1] * 2 + 4), (0, 0, 0, 255))
for r, back in enumerate(BACKS):
    for i, im in enumerate(ims):
        sheet.alpha_composite(scene_tile(im, back, size, 3 + r), (i * (size[0] + 4), r * (size[1] + 4)))
sheet.convert("RGB").save(f"{OUT}/jelly_contact.jpg", quality=92)

# 3) GIF: loop 0..7, bright | dark side by side at 1.5x
frames = []
for im in ims[:8]:
    a = scene_tile(im, BACKS[0], size, 3)
    b = scene_tile(im, BACKS[1], size, 4)
    f = Image.new("RGB", (size[0] * 2 + 4, size[1]), (0, 0, 0))
    f.paste(a.convert("RGB"), (0, 0))
    f.paste(b.convert("RGB"), (size[0] + 4, 0))
    frames.append(f.resize((int(f.width * 1.5), int(f.height * 1.5)), Image.LANCZOS))
frames[0].save(f"{OUT}/jelly_loop.gif", save_all=True, append_images=frames[1:], duration=110, loop=0)

for n, im in zip(names, ims):
    a = np.asarray(im)[..., 3]
    ys, xs = np.nonzero(a > 8)
    print(n, im.size, "alpha bbox x", xs.min(), xs.max(), "y", ys.min(), ys.max())
print("->", OUT)
