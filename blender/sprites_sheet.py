"""Contact sheet for the sprites (run with a Python that has PIL).

usage: python3 sprites_sheet.py SPRITE_DIR TEX_DIR [out.jpg] [--only a,b] [--zoom 2]
Each sprite is shown on a mid-grey and on a warm golden background (and the
rock texture tiled 2x2), labelled with its name and size.
"""
import os
import sys
from PIL import Image, ImageDraw

args = sys.argv[1:]
zoom = 1.0
only = None
if "--zoom" in args:
    i = args.index("--zoom"); zoom = float(args[i + 1]); del args[i:i + 2]
if "--only" in args:
    i = args.index("--only"); only = args[i + 1].split(","); del args[i:i + 2]
sdir, tdir = args[0], args[1]
out = args[2] if len(args) > 2 else "/tmp/claude-0/review/sprites_sheet.jpg"

ORDER = [f"hero_{i}" for i in range(8)] + ["hero_dead", "orb_clone", "orb_grow", "orb_shrink", "orb_fast",
         "orb_slow", "thornwheel", "boulder", "crate", "stone", "log", "flytrap_open", "flytrap_shut",
         "lantern", "gate", "grass_strip", "decor_fern", "decor_mushroom", "decor_vine", "decor_tree_a",
         "decor_tree_b", "decor_tree_c", "decor_tree_d", "vent", "occluder_a", "occluder_b", "occluder_c",
         "occluder_d", "occluder_e"]
names = [n for n in ORDER if os.path.exists(os.path.join(sdir, n + ".png"))]
if only:
    names = [n for n in names if any(n.startswith(o) for o in only)]
items = [(n, Image.open(os.path.join(sdir, n + ".png")).convert("RGBA")) for n in names]
rock = os.path.join(tdir, "rock.png")
if os.path.exists(rock) and (not only or "rock" in only):
    r = Image.open(rock).convert("RGBA")
    t = Image.new("RGBA", (r.width * 2, r.height * 2))
    for x in (0, 1):
        for y in (0, 1):
            t.paste(r, (x * r.width, y * r.height))
    items.append(("rock (2x2)", t.resize((512, 512))))

W = int(2400)
pad = 14


def bg_warm(w, h):
    g = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(g)
    for y in range(h):
        t = y / max(1, h - 1)
        c = (int(250 - 60 * t), int(196 - 80 * t), int(120 - 50 * t))
        d.line([(0, y), (w, y)], fill=c)
    return g


def bg_night(w, h):
    g = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(g)
    for y in range(h):
        t = y / max(1, h - 1)
        c = (int(30 + 40 * t), int(70 + 60 * t), int(80 + 50 * t))
        d.line([(0, y), (w, y)], fill=c)
    return g


rows, row, x, rh = [], [], pad, 0
for n, im in items:
    im = im.resize((int(im.width * zoom), int(im.height * zoom)), Image.LANCZOS) if zoom != 1 else im
    if x + im.width + pad > W and row:
        rows.append((row, rh)); row, x, rh = [], pad, 0
    row.append((n, im, x)); x += im.width + pad; rh = max(rh, im.height)
if row:
    rows.append((row, rh))
H = sum(rh + 30 for _, rh in rows) + pad
sheets = []
for bgf in ((lambda w, h: Image.new("RGB", (w, h), (118, 118, 118))), bg_warm, bg_night):
    sheet = bgf(W, H)
    d = ImageDraw.Draw(sheet)
    y = pad
    for row, rh in rows:
        for n, im, x in row:
            sheet.paste(im, (x, y + rh - im.height), im)
            d.text((x, y + rh + 4), f"{n} {im.width}x{im.height}", fill=(20, 20, 20))
        y += rh + 30
    sheets.append(sheet)
full = Image.new("RGB", (W, H * len(sheets)))
for i, s in enumerate(sheets):
    full.paste(s, (0, i * H))
os.makedirs(os.path.dirname(out), exist_ok=True)
full.save(out, quality=90)
print("sheet:", out, full.size)
