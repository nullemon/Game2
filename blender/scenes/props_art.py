"""Procedural (numpy + PIL) images for scenes/props.py. No bpy here:
    python blender/scenes/props_art.py      -> writes blender/out/tex/props_*.png for a quick look

  brass(n)            tileable tarnished brass albedo (combination lock, bezels)
  wheel_digits()      number band of one combination-lock wheel: digits 0..9 stacked along V
                      (digit d centred at v = (d + .5) / 10, glyphs upright toward +V)
  radio_scale()       back-lit tuning scale of the foyer radio (MW / SW bands, stations)
  portrait_alt()      the foyer portrait after the change: the child is gone, Alka stares out
  prelight(img, irr)  bake baked irradiance into an image shown unlit in the game
"""
import os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..'))
sys.path.insert(0, HERE)
import textures as TX
import foyer_decals as DEC          # read-only reuse of the portrait helpers (ell, shade, sepia, age_photo ...)

FONTS = '/usr/share/fonts/truetype/'


def font(name, size):
    for p in (name, 'dejavu/DejaVuSans-Bold.ttf', 'dejavu/DejaVuSans.ttf'):
        try:
            return ImageFont.truetype(os.path.join(FONTS, p), size)
        except OSError:
            pass
    return ImageFont.load_default()


def to_lin(c):
    c = np.clip(c, 0, 1)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def to_srgb(x):
    x = np.clip(x, 0, 1)
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * np.power(x, 1 / 2.4) - 0.055)


GAIN = 1.75   # game LOOK.gain: a vertex-lit texel shows as tex * irradiance * GAIN


def prelight(img, irr):
    """img: sRGB float HxWx3. irr: raw Cycles diffuse irradiance, scalar/(3,) or HxWx3.
    Returns the sRGB image that, drawn unlit, matches a vertex-lit/lightmapped surface."""
    irr = np.asarray(irr, np.float32)
    return to_srgb(to_lin(img) * irr * GAIN)


# ------------------------------------------------------------------ brass
def brass(n=256, seed=1938):
    t = TX.fbm(n, seed, 2.2)
    tarn = TX.fbm(n, seed + 1, 2.8)
    img = TX.colorize(t, (0, (120, 84, 34)), (.55, (168, 122, 52)), (1, (196, 152, 74)))
    # dark olive-brown tarnish blooms + fine scratches along U
    m = np.clip((tarn - .52) * 3.2, 0, 1)[..., None]
    img = img * (1 - .55 * m) + np.array([.24, .20, .10]) * .55 * m
    scr = TX.fbm(n, seed + 2, 1.2, aniso=(1, 14))
    img *= (.92 + .14 * scr)[..., None]
    return np.clip(img, 0, 1)


# ------------------------------------------------------------------ combination wheel number band
def wheel_digits(w=128, h=768):
    """U across the wheel width (+X), V around the wheel. 10 cells; digit d in cell d (v from d/10)."""
    base = brass(256, 77)
    img = np.array(Image.fromarray((base * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC), np.float32) / 255
    img = img[:h, :w] * 1.05
    pim = Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8))
    d = ImageDraw.Draw(pim)
    cell = h / 10
    f = font('dejavu/DejaVuSans-Bold.ttf', int(cell * .62))
    for k in range(10):
        y0 = h - (k + 1) * cell           # top row of cell k (PIL rows grow downward = -V)
        yc = y0 + cell / 2
        # engraved separator grooves between digits
        d.line([(0, y0), (w, y0)], fill=(58, 40, 16), width=3)
        d.line([(0, y0 + 3), (w, y0 + 3)], fill=(214, 176, 98), width=1)
        # the digit: dark enamel-filled engraving with a bright lower bevel
        d.text((w / 2 + 1, yc + 2), str(k), fill=(222, 186, 110), font=f, anchor='mm')
        d.text((w / 2, yc), str(k), fill=(22, 15, 8), font=f, anchor='mm')
    # knurl shading at both rims
    a = np.asarray(pim, np.float32) / 255
    x = (np.arange(w) + .5) / w
    rim = np.clip(1 - np.minimum(x, 1 - x) / .09, 0, 1)
    a *= (1 - .45 * rim)[None, :, None]
    return np.clip(a, 0, 1)


# ------------------------------------------------------------------ radio scale (back-lit)
def radio_scale(w=512, h=340):
    X, Y = DEC.grid(w, h)
    glow = np.exp(-((X - .5) ** 2 * 2.2 + (Y - .55) ** 2 * 3.0))
    n = DEC.noise(h, w, 24, 501) * .6 + DEC.noise(h, w, 5, 502) * .4
    img = np.empty((h, w, 3), np.float32)
    lit = np.array([.95, .74, .42])
    img[:] = lit
    img *= (.50 + .48 * glow)[..., None] * (.9 + .12 * n)[..., None]
    pim = Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8))
    d = ImageDraw.Draw(pim)
    ink = (46, 30, 16)
    red = (150, 34, 18)
    fs = font('dejavu/DejaVuSans.ttf', 15)
    fb = font('dejavu/DejaVuSans-Bold.ttf', 17)
    fc = font('dejavu/DejaVuSansCondensed.ttf', 13)
    fsr = font('freefont/FreeSerifBoldItalic.ttf', 30)
    L, R = 52, w - 18
    # brand + sun emblem at the top
    d.text((w / 2 + 16, 34), 'Suraj', fill=red, font=fsr, anchor='ms')
    cx, cy = w / 2 - 40, 24
    d.ellipse([cx - 7, cy - 7, cx + 7, cy + 7], outline=red, width=2)
    for k in range(10):
        a = k * np.pi / 5
        d.line([(cx + 10 * np.cos(a), cy + 10 * np.sin(a)), (cx + 14 * np.cos(a), cy + 14 * np.sin(a))], fill=red, width=2)
    bands = [('MW', 108, ['550', '600', '700', '800', '1000', '1200', '1400', '1600'], 'kc/s',
              ['BOMBAY', 'POONA', 'DELHI', 'MADRAS', 'CALCUTTA', 'CEYLON']),
             ('SW1', 196, ['3', '4', '5', '6', '7', '8', '9', '10'], 'Mc/s',
              ['KARACHI', 'DACCA', 'KABUL', 'LONDON', 'TOKYO']),
             ('SW2', 284, ['11', '12', '13', '15', '17', '19', '21', '25'], 'Mc/s',
              ['MOSCOW', 'PEKING', 'CAIRO', 'PARIS'])]
    for name, y, nums, unit, stations in bands:
        d.text((10, y + 6), name, fill=red, font=fb, anchor='ls')
        d.line([(L, y), (R, y)], fill=ink, width=2)
        for i in range(57):
            x = L + i * (R - L) / 56
            big = i % 8 == 0
            d.line([(x, y), (x, y - (11 if big else (6 if i % 4 == 0 else 3)))], fill=ink, width=2 if big else 1)
        for i, s in enumerate(nums):
            d.text((L + i * (R - L) / 7, y + 18), s, fill=ink, font=fc, anchor='ms')
        d.text((R, y + 34), unit, fill=ink, font=fc, anchor='rs')
        for i, s in enumerate(stations):
            x = L + 14 + i * (R - L - 28) / max(1, len(stations) - 1)
            d.text((x, y - 18), s, fill=ink, font=fs, anchor='ms')
    a = np.asarray(pim, np.float32) / 255
    # aged glass: dust specks, a hairline crack, darker corners
    r = np.random.default_rng(88)
    pim = Image.fromarray((a * 255).astype(np.uint8))
    d = ImageDraw.Draw(pim)
    for _ in range(60):
        x, y, s = r.random() * w, r.random() * h, r.uniform(.5, 2.2)
        d.ellipse([x - s, y - s, x + s, y + s], fill=(70, 52, 34))
    pts = [(w * .78, 0)]
    for k in range(7):
        pts.append((pts[-1][0] - r.uniform(4, 16), pts[-1][1] + h / 6))
    d.line(pts, fill=(250, 232, 190), width=1)
    a = np.asarray(pim.filter(ImageFilter.GaussianBlur(.6)), np.float32) / 255
    vig = np.clip(1 - (np.abs(X - .5) * 2) ** 6 - (np.abs(Y - .5) * 2) ** 6, 0, 1)
    a *= (.55 + .45 * vig)[..., None]
    return np.clip(a, 0, 1)


# ------------------------------------------------------------------ portrait, changed
def portrait_alt(w=448, h=512):
    """DEC.portrait() with the child gone (only a faint smear of the backdrop where it stood),
    Alka's head turned square to the viewer and tilted, eyes sunk into dark hollows, staring.
    Same backdrop, framing, mount, caption and ageing seed as the original, so it reads as the
    same photograph that has changed."""
    ell, shade, over, noise = DEC.ell, DEC.shade, DEC.over, DEC.noise
    X, Y = DEC.grid(w, h)
    L = .58 + .22 * np.exp(-((X - .55) ** 2 * 3 + (Y - .32) ** 2 * 4)) - .25 * np.clip((Y - .72) / .3, 0, 1)
    L += (noise(h, w, 60, 3) - .5) * .12
    arch, *_ = ell(X, Y, .52, .40, .30, .34, soft=.01)
    arch2, *_ = ell(X, Y, .52, .40, .27, .31, soft=.01)
    L = over(L, (arch - arch2) * (Y < .55), L * .78)
    for i in range(9):
        x = .2 + i * .085
        bm = (np.abs(X - x) < .012) & (Y > .60) & (Y < .74)
        L = np.where(bm, L * .8, L)
    L = np.where((Y > .585) & (Y < .60), L * .75, L)
    L = np.where(Y > .86, L * .7 + (noise(h, w, 8, 5) - .5) * .08, L)
    # where the child stood: the backdrop shows through, with a faint long-exposure smear
    cx, cy = .33, .55
    ghost, *_ = ell(X, Y, cx, cy + .14, .11, .30, soft=.08)
    ghead, *_ = ell(X, Y, cx, cy - .03, .07, .08, soft=.06)
    gm = np.clip(ghost * .10 + ghead * .14, 0, 1) * (.6 + .4 * noise(h, w, 14, 9))
    L = L * (1 - gm) + .82 * gm
    # ---- chair back
    cb, u, v, z = ell(X, Y, .62, .50, .17, .20, soft=.01)
    L = over(L, cb, .20 + .12 * shade(u, v, z))
    hx, hy = .615, .27
    body, u, v, z = ell(X, Y, .63, .64, .23, .33, soft=.015)
    sh = shade(u, v, z)
    folds = .5 + .5 * np.sin((X * 38 + Y * 10) + noise(h, w, 30, 7) * 4)
    L = over(L, body, .16 + .26 * sh + .05 * folds)
    lap, u, v, z = ell(X, Y, .62, .86, .28, .14, soft=.015)
    L = over(L, lap, .18 + .26 * shade(u, v, z) + .04 * folds)
    t = (X - .45) * .9 - (Y - .40) * .45
    band = (np.abs(t) < .036) & (Y > .36) & (Y < .80) & (body > .5)
    L = np.where(band, .36 + .20 * shade(u, v, z) + .06 * folds, L)
    zari = (np.abs(np.abs(t) - .033) < .005) & (Y > .36) & (Y < .80) & (body > .5)
    L = np.where(zari, .66, L)
    zig = zari | ((np.abs(np.abs(t) - .026) < .003) & (np.sin(Y * 260) > 0) & band)
    L = np.where(zig, .6, L)
    arm, u, v, z = ell(X, Y, hx + .16, .52, .042, .13, ang=.25, soft=.01)
    L = over(L, arm * (Y > .45), .36 + .28 * shade(u, v, z))
    # the arm still curls round the empty space where the child was
    arm, u, v, z = ell(X, Y, .45, .47, .04, .10, ang=1.05, soft=.01)
    L = over(L, arm, .36 + .28 * shade(u, v, z))
    hand, u, v, z = ell(X, Y, .385, .50, .026, .02, ang=.6, soft=.008)
    L = over(L, hand, .38 + .26 * shade(u, v, z))
    for k in range(3):                                  # fingers closed on nothing
        fg = (np.abs(X - (.37 + k * .012)) < .0025) & (hand > .5)
        L = np.where(fg, L * .72, L)
    for sx in (-1, 1):
        sl, u, v, z = ell(X, Y, hx + sx * .15, .42, .05, .045, soft=.01)
        L = over(L, sl, .20 + .20 * shade(u, v, z))
    hd, u, v, z = ell(X, Y, .62, .66, .07, .035, soft=.01)
    L = over(L, hd, .42 + .3 * shade(u, v, z))
    for k in range(4):
        L = np.where((np.abs(X - (.585 + k * .022)) < .002) & (hd > .5), L * .7, L)
    bang, *_ = ell(X, Y, .555, .655, .016, .03, soft=.005)
    L = over(L, bang - ell(X, Y, .555, .655, .010, .022, soft=.005)[0], .85)
    nk, u, v, z = ell(X, Y, hx, .375, .036, .06, soft=.01)
    L = over(L, nk, .40 + .22 * shade(u, v, z))
    neckl = (np.abs(np.hypot((X - hx) / .05, (Y - .385) / .04) - 1) < .1) & (Y > .38)
    L = np.where(neckl, .82, L)
    # head: square to the camera, tilted a little toward the empty space, slightly larger (leaning in)
    TA = -.13
    ca, sa = np.cos(TA), np.sin(TA)
    Xr = hx + (X - hx) * ca - (Y - hy) * sa
    Yr = hy + (X - hx) * sa + (Y - hy) * ca
    S = 1.06
    Xr = hx + (Xr - hx) / S
    Yr = hy + (Yr - hy) / S
    bun, u, v, z = ell(Xr, Yr, hx + .055, .24, .07, .065, soft=.01)
    L = over(L, bun, .08 + .10 * shade(u, v, z))
    hair, u, v, z = ell(Xr, Yr, hx, .245, .085, .105, soft=.008)
    L = over(L, hair, .07 + .14 * shade(u, v, z))
    fc, u, v, z = ell(Xr, Yr, hx, .282, .066, .088, soft=.006)
    chin = np.clip((v - .3) * 1.1, 0, 1)
    fc = fc * (1 - np.clip(np.abs(u) * chin * 2.4 - .2, 0, 1))
    sh = shade(u, v, z, light=(0, -.5, .8))           # flat frontal light: the face looks pale and out of place
    L = over(L, fc, .36 + .44 * sh)
    hl, *_ = ell(Xr, Yr, hx, .222, .07, .05, soft=.006)
    L = over(L, hl * (Yr < .235), .09)
    L = np.where((np.abs(Xr - hx) < .0025) & (Yr > .17) & (Yr < .225), .45, L)
    for ex in (-.026, .026):
        so, *_ = ell(Xr, Yr, hx + ex, .273, .025, .016, soft=.008)       # deep dark hollows
        L = over(L, so * .9, L * .2)
        ey, *_ = ell(Xr, Yr, hx + ex, .274, .011, .0065, soft=.003)      # eyes: black, wide, no catch-light
        L = over(L, ey, .015)
        br, *_ = ell(Xr, Yr, hx + ex, .254, .022, .0045, ang=ex * 3, soft=.003)
        L = over(L, br * .85, .08)
    bindi, *_ = ell(Xr, Yr, hx, .250, .0055, .0055, soft=.002)
    L = over(L, bindi, .05)
    ns, *_ = ell(Xr, Yr, hx + .006, .301, .006, .02, soft=.006)
    L = over(L, ns * .45, L * .7)
    lip, *_ = ell(Xr, Yr, hx, .330, .018, .004, soft=.003)                # thin, unsmiling
    L = over(L, lip, .22)
    L = np.where((np.abs(Yr - .330) < .0012) & (lip > .5), .05, L)
    for ex in (-1, 1):
        ear, *_ = ell(Xr, Yr, hx + ex * .066, .292, .009, .007, soft=.003)
        L = over(L, ear, .85)
    pim = Image.fromarray((np.clip(L, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.1))
    L = np.asarray(pim, np.float32) / 255
    L = np.clip((L - .04) * 1.12, 0, 1) ** 1.05
    ov, *_ = ell(X, Y, .5, .5, .44, .45, soft=.03)
    vig = np.clip(1 - (((X - .5) / .44) ** 2 + ((Y - .5) / .45) ** 2), 0, 1) ** .35
    L = L * (.50 + .50 * vig)
    img = DEC.sepia(L)
    mount = np.array([.80, .74, .62]) * (.9 + .15 * noise(h, w, 20, 11)[..., None])
    img = img * ov[..., None] + mount * (1 - ov[..., None])
    rim = (np.abs(np.hypot((X - .5) / .44, (Y - .5) / .45) - 1) < .008)
    img[rim] = img[rim] * .55
    pim = Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8))
    d = ImageDraw.Draw(pim)
    d.text((w * .5, h * .975), 'NEW STUDIO  ·  KARANJ', fill=(110, 92, 66), font=DEC.font('freefont/FreeSerif.ttf', 11), anchor='ms')
    d.text((w * .07, h * .965), 'Alka', fill=(62, 50, 64), font=DEC.font('freefont/FreeSerifItalic.ttf', 15), anchor='ls')
    img = np.asarray(pim, np.float32) / 255
    return DEC.age_photo(img, 21, fox=70, scratches=30)


def save_png(img, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    Image.fromarray((np.clip(img, 0, 1) * 255 + .5).astype(np.uint8)).save(path)
    return path


if __name__ == '__main__':
    out = os.path.join(HERE, '..', 'out', 'tex')
    save_png(brass(), os.path.join(out, 'props_brass_look.png'))
    save_png(wheel_digits(), os.path.join(out, 'props_wheel_look.png'))
    save_png(radio_scale(), os.path.join(out, 'props_scale_look.png'))
    a = portrait_alt()
    b = DEC.portrait()
    save_png(np.concatenate([b, a], 1), os.path.join(out, 'props_portrait_compare.png'))
    print('ok')
