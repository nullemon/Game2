"""In-context readability test: creature composited at ~56 px body radius (and a smaller 28 px copy)
over darkened crops of the amber and mire sky backdrops with a dark silhouette ground strip.

usage: python ingame.py <hero.png> <out.png>
"""
import math
import random
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

BG = "/home/user/Game2/game/assets/bg/"
VIEW_W = 5.2   # world units across the hero render (hc_lib.VIEW_W); body radius = 1
VIEW_CZ = 0.15


def backdrop(name, box, size, dark=0.55):
    import os
    path = BG + name
    if not os.path.exists(path):
        path = os.path.splitext(path)[0] + ".webp"
    im = Image.open(path).convert("RGB").crop(box).resize(size, Image.LANCZOS)
    im = ImageEnhance.Brightness(im).enhance(dark)
    # vignette
    w, h = size
    yy, xx = np.mgrid[0:h, 0:w]
    v = 1 - 0.45 * (((xx - w / 2) / (w / 2)) ** 2 + ((yy - h / 2) / (h / 2)) ** 2) / 2
    a = np.asarray(im).astype(np.float32) * v[..., None]
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert("RGBA")


def ground(size, seed):
    w, h = size
    rnd = random.Random(seed)
    img = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    pts = [(0, h)]
    ph = [rnd.uniform(0, 6) for _ in range(3)]
    for x in range(0, w + 8, 8):
        y = h * 0.84 + 12 * math.sin(x / 70 + ph[0]) + 7 * math.sin(x / 23 + ph[1]) + 4 * math.sin(x / 9 + ph[2])
        pts.append((x, y))
    pts.append((w, h))
    d.polygon(pts, fill=(8, 10, 9, 255))
    # a hanging silhouette stalactite from the top
    cx = w * 0.82
    d.polygon([(cx - 60, 0), (cx + 50, 0), (cx + 12, h * 0.22), (cx - 5, h * 0.3), (cx - 22, h * 0.18)], fill=(8, 10, 9, 255))
    return img.filter(ImageFilter.GaussianBlur(0.8))


def sprite(hero, radius_px):
    im = Image.open(hero).convert("RGBA")
    W = im.width
    body_px = W / VIEW_W
    s = radius_px / body_px
    return im.resize((max(1, round(W * s)), max(1, round(W * s))), Image.LANCZOS), s


def panel(hero, name, box, size, pos, seed):
    bg = backdrop(name, box, size)
    bg.alpha_composite(ground(size, seed))
    for rad, (fx, fy) in ((56, pos), (28, (0.8, 0.62))):
        sp, s = sprite(hero, rad)
        # body centre in the sprite: image centre shifted by VIEW_CZ
        cx = sp.width / 2
        cy = sp.height / 2 + VIEW_CZ * (sp.width / VIEW_W)
        bg.alpha_composite(sp, (int(size[0] * fx - cx), int(size[1] * fy - cy)))
    return bg


def main(hero, out):
    size = (520, 320)
    a = panel(hero, "amber_sky.png", (300, 250, 1340, 890), size, (0.38, 0.45), 1)
    b = panel(hero, "mire_sky.png", (500, 200, 1540, 840), size, (0.38, 0.45), 2)
    sheet = Image.new("RGBA", (size[0] * 2 + 6, size[1]), (0, 0, 0, 255))
    sheet.alpha_composite(a, (0, 0))
    sheet.alpha_composite(b, (size[0] + 6, 0))
    sheet.convert("RGB").save(out, quality=92)
    print("  ingame ->", out)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
