"""Presentation sheet for the six Mosswing hero concepts -> /tmp/claude-0/concepts/concept_sheet.jpg"""
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageEnhance

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ingame  # noqa: E402

D = "/tmp/claude-0/concepts"
FONT = "/usr/share/fonts/truetype/dejavu/"
W, H = 2400, 1500

CONCEPTS = [
    ("1_seedpod_lumen", "Seed-pod Lumen", "translucent teal pod  ·  amber heart-glow  ·  samara rotor", ["#1d7a64", "#e08a2a", "#c89050"]),
    ("2_dandelion_puff", "Dandelion Puff", "seed-head body  ·  halo of pappus parachutes  ·  flies by puffing", ["#efe2c0", "#c8a060", "#fff8ea"]),
    ("3_lantern_bug", "Lantern Bug", "washi-paper lantern  ·  gilt ribs  ·  firefly belly  ·  silk tassel", ["#a01c0c", "#e8b850", "#b8f040"]),
    ("4_moss_pebble", "Moss Pebble Spirit", "polished slate  ·  jade runes  ·  bonsai with seed-leaf rotor", ["#3e5262", "#18c890", "#5aa028"]),
    ("5_bubble_jelly", "Bubble Jelly", "iridescent glass bell  ·  glowing heart  ·  frilled ribbons", ["#2ab0e0", "#c02ab0", "#9a70ff"]),
    ("6_acorn_knight", "Acorn Knight", "polished chestnut  ·  scaly cupule helm  ·  twin oak-leaf rotor", ["#7a3410", "#8a7444", "#5a9a24"]),
]


def hexrgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def font(name, size):
    return ImageFont.truetype(FONT + name, size)


def background():
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    top = np.array([16, 18, 24], np.float32)
    bot = np.array([8, 9, 13], np.float32)
    t = (yy / H)[..., None]
    img = top * (1 - t) + bot * t
    # soft vignette
    v = 1 - 0.35 * (((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2) / 2
    img *= v[..., None]
    # fine grain
    rng = np.random.default_rng(3)
    img += rng.normal(0, 1.4, img.shape[:2])[..., None]
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).convert("RGBA")


def radial_glow(size, col, alpha=70):
    w, h = size
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    r = np.sqrt(((xx - w / 2) / (w / 2)) ** 2 + ((yy - h / 2) / (h / 2)) ** 2)
    a = np.clip(1 - r, 0, 1) ** 2.2 * alpha
    img = np.zeros((h, w, 4), np.uint8)
    img[..., :3] = col
    img[..., 3] = a.astype(np.uint8)
    return Image.fromarray(img, "RGBA")


def rounded(im, rad=14):
    m = Image.new("L", im.size, 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, im.width - 1, im.height - 1), rad, fill=255)
    out = im.copy()
    out.putalpha(m)
    return out


def ingame_thumb(hero, size=(250, 150), bgname="mire_sky.png", box=(500, 260, 1500, 860), radius=26):
    bg = ingame.backdrop(bgname, box, size, dark=0.5)
    bg.alpha_composite(ingame.ground(size, 5))
    sp, s = ingame.sprite(hero, radius)
    cx = sp.width / 2
    cy = sp.height / 2 + ingame.VIEW_CZ * (sp.width / ingame.VIEW_W)
    bg.alpha_composite(sp, (int(size[0] * 0.4 - cx), int(size[1] * 0.46 - cy)))
    return rounded(bg)


def main():
    sheet = background()
    d = ImageDraw.Draw(sheet)
    # header
    d.text((90, 62), "MOSSWING", font=font("DejaVuSans-Bold.ttf", 46), fill=(232, 222, 200))
    d.text((90 + 330, 74), "hero concepts  —  six directions for the flying seed-creature", font=font("DejaVuSans.ttf", 26),
           fill=(150, 150, 160))
    d.text((W - 90, 80), "Blender · Cycles", font=font("DejaVuSans.ttf", 20), fill=(110, 112, 122), anchor="ra")
    d.line((90, 140, W - 90, 140), fill=(60, 62, 72), width=1)
    cw, ch = 716, 640
    gx, gy = 90, 168
    gapx = (W - 2 * gx - 3 * cw) // 2
    for i, (key, name, tag, sw) in enumerate(CONCEPTS):
        col, row = i % 3, i // 3
        x0 = gx + col * (cw + gapx)
        y0 = gy + row * (ch + 10)
        hero = f"{D}/{key}.png"
        act = f"{D}/{key}_action.png"
        if not os.path.exists(hero):
            hero = f"{D}/wip/{key}.png"
            act = f"{D}/wip/{key}_action.png"
        # card
        card = Image.new("RGBA", (cw, ch - 20), (0, 0, 0, 0))
        ImageDraw.Draw(card).rounded_rectangle((0, 0, cw - 1, ch - 21), 22, fill=(22, 24, 32, 150), outline=(48, 50, 62, 255))
        sheet.alpha_composite(card, (x0, y0))
        acc = hexrgb(sw[0])
        g = radial_glow((560, 560), acc, 60)
        sheet.alpha_composite(g, (x0 + 245 - 280, y0 + 250 - 280))
        big = Image.open(hero).convert("RGBA")
        m = (big.width - int(big.width * 0.9)) // 2
        big = big.crop((m, m, big.width - m, big.height - m)).resize((500, 500), Image.LANCZOS)
        sheet.alpha_composite(big, (x0 + 245 - 250, y0 + 245 - 250))
        # right column: flight pose + in-game thumb
        rx = x0 + 462
        if os.path.exists(act):
            a = Image.open(act).convert("RGBA")
            m = (a.width - int(a.width * 0.82)) // 2
            a = a.crop((m, m, a.width - m, a.height - m)).resize((230, 230), Image.LANCZOS)
            sheet.alpha_composite(radial_glow((230, 230), acc, 40), (rx, y0 + 18))
            sheet.alpha_composite(a, (rx, y0 + 18))
        d.text((rx + 115, y0 + 252), "FLIGHT", font=font("DejaVuSans.ttf", 14), fill=(120, 122, 134), anchor="ma")
        th = ingame_thumb(hero)
        sheet.alpha_composite(th, (rx - 10, y0 + 290))
        d.rounded_rectangle((rx - 10, y0 + 290, rx - 10 + th.width - 1, y0 + 290 + th.height - 1), 14, outline=(70, 72, 84), width=1)
        d.text((rx + 115, y0 + 448), "IN-GAME SIZE", font=font("DejaVuSans.ttf", 14), fill=(120, 122, 134), anchor="ma")
        # caption
        cy = y0 + 520
        d.text((x0 + 36, cy), f"{i + 1:02d}", font=font("DejaVuSans-Bold.ttf", 40), fill=acc if sum(acc) > 200 else (200, 200, 200))
        d.text((x0 + 104, cy + 2), name, font=font("DejaVuSerif.ttf", 34), fill=(238, 232, 218))
        d.text((x0 + 106, cy + 52), tag, font=font("DejaVuSans.ttf", 17), fill=(140, 142, 152))
        for k, c in enumerate(sw):
            cx_ = x0 + cw - 112 + k * 28
            d.ellipse((cx_, cy + 14, cx_ + 20, cy + 34), fill=hexrgb(c), outline=(90, 92, 104))
    d.text((W / 2, H - 38), "Every concept shares the round body and the signature big amber-iris eyes facing right; "
           "each brings its own silhouette accessory for readability against dark, moody levels.",
           font=font("DejaVuSans.ttf", 18), fill=(110, 112, 124), anchor="ma")
    sheet.convert("RGB").save(f"{D}/concept_sheet.jpg", quality=93)
    print("sheet ->", f"{D}/concept_sheet.jpg")


if __name__ == "__main__":
    main()
