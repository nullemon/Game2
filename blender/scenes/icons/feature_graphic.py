"""Google Play feature graphic (1024 x 500, opaque) matching app icon #1 (the scream): the same raw light passes
(blender/out/icons/v2/raw/scream_*) and the same cel/rim finish as icons2_comp.icon1, recomposited wide.
Title in Cinzel Black (SIL OFL, shipped with the game in game/packs/fonts/pixelfork-fonts@0.1.0-A; the variable woff2 is
instanced to static TTFs with fontTools into blender/out/icons/v2/fonts).
Safe zones: face + title stay out of the centre 200 px band (Play's video play button) and 40 px inside every edge.
-> blender/out/icons/v2/feature_A.png (face left), feature_B.png (face right), feature_preview.png
Run (needs fonttools + brotli): python scenes/icons/feature_graphic.py"""
import os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import icons2_comp as IC

ROOT = IC.ROOT
FONTS = os.path.join(ROOT, 'fonts')
SRC = os.path.join(HERE, '..', '..', '..', 'game', 'packs', 'fonts', 'pixelfork-fonts@0.1.0-A', 'files', 'fonts', 'cinzel-latin-wght-normal.woff2')
W, H = 1024, 500
EDGE, MID = 40, 200


def cinzel(w):
    p = os.path.join(FONTS, f'cinzel-{w}.ttf')
    if not os.path.exists(p):
        from fontTools.ttLib import TTFont
        from fontTools.varLib import instancer
        os.makedirs(FONTS, exist_ok=True)
        f = TTFont(SRC)
        f.flavor = None
        instancer.instantiateVariableFont(f, {'wght': w}).save(p)
    return p


def face_square():
    """the icon-1 face, 1024^2: rgb, alpha, eye shine (same shading as the icon, framed a little wider)"""
    C = IC.C
    rgb, al, sh = IC.face('scream', 1.14, .488, .45, .5, .47, C('#e6e9ee'),
                          [('rimL', C('#ff2a18'), 3.0), ('rimR', C('#ff3a20'), 3.0)], key=1.05, bands=4)
    return rgb, al, sh


def fit(text, path, maxw, start):
    s = start
    while s > 8:
        f = ImageFont.truetype(path, s)
        if f.getlength(text) <= maxw:
            return f
        s -= 1
    return ImageFont.truetype(path, 8)


def text_layer(lines, box):
    """lines: [(text, fontpath, size_max, gap_after, fill, tracking)] centred in box (x0, y0, x1, y1). Returns RGBA."""
    x0, y0, x1, y1 = box
    im = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    fonts = [fit(t, p, x1 - x0, s) for (t, p, s, g, c, tr) in lines]
    hs = [f.getbbox(t)[3] - f.getbbox(t)[1] for f, (t, *_) in zip(fonts, lines)]
    total = sum(hs) + sum(l[3] for l in lines[:-1])
    y = y0 + (y1 - y0 - total) / 2
    for f, h, (t, p, s, g, c, tr) in zip(fonts, hs, lines):
        bb = f.getbbox(t)
        x = x0 + (x1 - x0 - f.getlength(t)) / 2
        d.text((x, y - bb[1]), t, font=f, fill=c)
        y += h + g
    return im


def compose(face_left=True):
    C = IC.C
    rgb, al, sh = face_square()
    # face square -> 500 px tall panel, placed on its side of the band
    S = H + 40
    fx = -30 if face_left else W - S + 30
    face_cx = fx + S / 2
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    d = np.hypot((xx - face_cx) / H, (yy - H * .46) / H)
    t = IC.smooth(.02, .95, d)[..., None]
    bg = C('#d01622') * (1 - t) + C('#0e0102') * t
    # a faint warm wash behind the title, so the black isn't dead
    tcx = W - 230 if face_left else 230
    tw = IC.smooth(.55, 0, np.hypot((xx - tcx) / W, (yy - H * .5) / H * .55))[..., None]
    bg = bg + C('#5a0408') * tw * .55

    def place(a, ch):
        im = Image.fromarray((np.clip(a, 0, 1) * 255 + .5).astype(np.uint8)) if ch else Image.fromarray((np.clip(a, 0, 1) * 255 + .5).astype(np.uint8), 'L')
        im = im.resize((S, S), Image.LANCZOS)
        out = Image.new(im.mode, (W, H), 0)
        out.paste(im, (int(fx), int((H - S) / 2) + 10))
        return np.asarray(out).astype(np.float32) / 255
    frgb, fal, fsh = place(rgb, True), place(al, False), place(sh, False)
    # keep her out of the centre band: fade the far side of the hair/gown before it reaches it
    band_edge = W / 2 - MID / 2 if face_left else W / 2 + MID / 2
    fade = IC.smooth(band_edge, band_edge - 150, xx) if face_left else IC.smooth(band_edge, band_edge + 150, xx)
    fal = fal * fade
    halo = IC.blurf(IC.dilate(fal, 4), 16) * (1 - fal)
    img = bg + C('#ff3020') * (halo * .55)[..., None]
    img = img * (1 - fal[..., None]) + frgb * fal[..., None]
    core = IC.dilate(fsh * fal, 1)
    img = img + C('#ff1a10') * np.clip(IC.blurf(core, 14) * 6, 0, 1)[..., None] * .9
    img = img * (1 - core[..., None]) + (np.ones(3) * .55 + C('#ff1a10') * .45) * core[..., None]
    # glow, vignette, grain on the photo part (sizes differ from the 1024 icon helpers: local versions)
    l = img.max(-1)
    b = img * IC.smooth(.85, 1.0, l)[..., None]
    img = img + IC.blurf(b, 14) * .5
    r = np.hypot((xx - W / 2) / W, (yy - H / 2) / H)
    img = img * (1 - .55 * IC.smooth(.35, .75, r))[..., None]
    rng = np.random.default_rng(5)
    img = img + rng.normal(0, .02, (H, W, 1)).astype(np.float32)
    base = Image.fromarray((np.clip(img, 0, 1) * 255 + .5).astype(np.uint8))
    # ---- title block
    x0, x1 = (W / 2 + MID / 2 + 10, W - EDGE - 8) if face_left else (EDGE + 8, W / 2 - MID / 2 - 10)
    f9, f6, f4 = cinzel(900), cinzel(600), cinzel(400)
    lines = [('THE ROOM', f9, 120, 14, (246, 240, 232, 255), 0),
             ('I NEVER SHOULD', f9, 42, 6, (236, 228, 220, 255), 0),
             ('HAVE ENTERED', f9, 42, 30, (236, 228, 220, 255), 0),
             ('Based on a true story', f6, 26, 18, (255, 120, 100, 255), 0),
             ('OJ GAMES', f6, 17, 0, (200, 180, 176, 255), 0)]
    tl = text_layer(lines, (x0, EDGE + 22, x1, H - EDGE - 22))
    a = tl.split()[3]
    # red outer glow + dark ink edge behind the letters (no drips: 12+)
    glow = Image.new('RGBA', (W, H), (255, 30, 20, 0))
    glow.putalpha(a.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(12)).point(lambda v: int(v * .75)))
    ink = Image.new('RGBA', (W, H), (10, 0, 0, 0))
    ink.putalpha(a.filter(ImageFilter.MaxFilter(5)))
    out = base.convert('RGBA')
    out.alpha_composite(glow)
    out.alpha_composite(ink)
    # a thin rule between the title and the tagline-ish block: subtle red line
    out.alpha_composite(tl)
    out = out.convert('RGB').filter(ImageFilter.UnsharpMask(1.5, 40, 2))
    # thin red frame like the icon (inside the 40 px safe edge it's decorative only)
    dd = ImageDraw.Draw(out)
    dd.rectangle((0, 0, W - 1, H - 1), outline=(255, 42, 24), width=6)
    return out


def preview(A, B):
    pad = 30
    f = ImageFont.truetype(cinzel(600), 22)
    small = [im.resize((512, 250), Image.LANCZOS) for im in (A, B)]
    PW = W + 512 + pad * 3
    PH = (H + pad + 40) * 2 + pad
    pv = Image.new('RGB', (PW, PH), (22, 22, 26))
    d = ImageDraw.Draw(pv)
    for i, (im, sm, nm) in enumerate(zip((A, B), small, ('A: face left, title right', 'B: face right, title left'))):
        y = pad + i * (H + pad + 40)
        d.text((pad, y), f'{nm}  (1024 x 500, full size, guides: 40 px edge + centre 200 px band)', font=f, fill=(230, 230, 236))
        g = im.copy()
        gd = ImageDraw.Draw(g)
        gd.rectangle((EDGE, EDGE, W - EDGE, H - EDGE), outline=(80, 200, 255), width=1)
        gd.rectangle((W / 2 - MID / 2, 0, W / 2 + MID / 2, H), outline=(80, 200, 255), width=1)
        gd.ellipse((W / 2 - 40, H / 2 - 40, W / 2 + 40, H / 2 + 40), outline=(255, 255, 255), width=2)
        gd.polygon([(W / 2 - 12, H / 2 - 18), (W / 2 - 12, H / 2 + 18), (W / 2 + 20, H / 2)], fill=(255, 255, 255))
        pv.paste(g, (pad, y + 34))
        pv.paste(sm, (pad * 2 + W, y + 34))
        d.text((pad * 2 + W, y + 34 + 260), 'at 512 px wide', font=f, fill=(200, 200, 210))
    return pv


if __name__ == '__main__':
    A, B = compose(True), compose(False)
    A.save(os.path.join(ROOT, 'feature_A.png'))
    B.save(os.path.join(ROOT, 'feature_B.png'))
    preview(A, B).save(os.path.join(ROOT, 'feature_preview.png'))
    for n in ('feature_A.png', 'feature_B.png'):
        p = os.path.join(ROOT, n)
        print(n, Image.open(p).size, Image.open(p).mode, os.path.getsize(p) // 1024, 'KB')
