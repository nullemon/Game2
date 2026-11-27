"""Decal atlas for interior_foyer (1024x1024, numpy + PIL, no Blender needed).

Regions are given in PIXELS, top-left origin: (x0, y0, x1, y1).
uv(region) converts to Blender UV (v up)."""
import os
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

N = 1024
R = {
    'portrait': (0, 0, 448, 512),
    'ledger': (448, 0, 1024, 384),
    'calendar': (448, 384, 704, 768),
    'clock': (704, 384, 960, 640),
    'dial': (704, 640, 1024, 768),
    'elder': (0, 512, 224, 800),
    'house': (224, 512, 448, 800),
    'spines': (0, 800, 1024, 960),
    'pages': (0, 960, 128, 1024),
    'grille': (128, 960, 384, 1024),
    'paper': (384, 960, 640, 1024),
    'newspaper': (640, 960, 1024, 1024),
}
SPINES = 32


def uv(name, sub=(0, 0, 1, 1)):
    """UV rect (u0, v0, u1, v1) of a region, optionally a sub-rect in 0..1 (top-left origin)."""
    x0, y0, x1, y1 = R[name]
    a = x0 + (x1 - x0) * sub[0]
    b = x0 + (x1 - x0) * sub[2]
    c = y0 + (y1 - y0) * sub[1]
    d = y0 + (y1 - y0) * sub[3]
    return (a / N, 1 - d / N, b / N, 1 - c / N)


def spine_uv(i, part='spine'):
    """Book i (0..SPINES-1): 'spine' strip, 'cover' (plain cloth part), 'pages'."""
    if part == 'pages':
        return uv('pages', (.1, .1, .9, .9))
    w = 1 / SPINES
    if part == 'cover':
        return uv('spines', (i * w + w * .3, .55, i * w + w * .7, .62))
    return uv('spines', (i * w + .002, 0, (i + 1) * w - .002, 1))


FONTS = '/usr/share/fonts/truetype/'


def font(name, size):
    for p in (name, 'dejavu/DejaVuSerif.ttf'):
        try:
            return ImageFont.truetype(os.path.join(FONTS, p), size)
        except OSError:
            pass
    return ImageFont.load_default()


rng = np.random.default_rng(1604)


# ------------------------------------------------------------------ helpers

def grid(w, h):
    y, x = np.mgrid[0:h, 0:w]
    return (x + .5) / w, (y + .5) / h


def ell(X, Y, cx, cy, rx, ry, ang=0.0, soft=.02):
    """Soft ellipse mask and a pseudo-3D 'bulge' (sphere height) for shading."""
    c, s = np.cos(ang), np.sin(ang)
    dx, dy = X - cx, Y - cy
    u = (dx * c + dy * s) / rx
    v = (-dx * s + dy * c) / ry
    d = np.sqrt(u * u + v * v)
    m = np.clip((1 - d) / (soft / min(rx, ry)) + .5, 0, 1)
    z = np.sqrt(np.clip(1 - d * d, 0, 1))
    return m, u, v, z


def shade(u, v, z, light=(-.55, -.6, .58)):
    l = np.array(light) / np.linalg.norm(light)
    return np.clip(u * l[0] + v * l[1] + z * l[2], 0, 1)


def over(L, m, val):
    return L * (1 - m) + val * m


def noise(h, w, scale, seed):
    r = np.random.default_rng(seed)
    small = r.random((max(2, h // scale), max(2, w // scale)))
    im = Image.fromarray((small * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC)
    return np.asarray(im, np.float32) / 255


def sepia(L, dark=(34, 24, 16), mid=(128, 94, 60), light=(228, 206, 166)):
    out = np.empty(L.shape + (3,), np.float32)
    for c in range(3):
        out[..., c] = np.interp(L, [0, .5, 1], [dark[c] / 255, mid[c] / 255, light[c] / 255])
    return out


def age_photo(img, seed, fox=60, scratches=26, crease=True):
    h, w = img.shape[:2]
    r = np.random.default_rng(seed)
    X, Y = grid(w, h)
    # uneven fading + silvering toward edges
    fade = noise(h, w, 40, seed) * .5 + noise(h, w, 9, seed + 1) * .5
    img = img * (.86 + .2 * fade[..., None]) + .05 * (1 - fade[..., None])
    edge = np.clip(1 - np.minimum(np.minimum(X, 1 - X), np.minimum(Y, 1 - Y)) / .09, 0, 1)
    img = img * (1 - .25 * edge[..., None]) + np.array([.40, .42, .44]) * .25 * edge[..., None]
    # foxing spots
    for _ in range(fox):
        cx, cy, rr = r.random(), r.random(), r.uniform(.002, .012)
        m = np.clip(1 - np.hypot((X - cx) * w, (Y - cy) * h) / (rr * w), 0, 1) ** 1.5
        img = img * (1 - .45 * m[..., None]) + np.array([.45, .30, .16]) * .45 * m[..., None]
    base = Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8))
    pim = base.copy()
    d = ImageDraw.Draw(pim)
    for _ in range(scratches):
        x0, y0 = r.random() * w, r.random() * h
        ang = r.uniform(-.5, .5) + (np.pi / 2 if r.random() < .5 else 0)
        ln = r.uniform(.02, .12) * h
        col = (235, 225, 200) if r.random() < .7 else (30, 24, 18)
        d.line([(x0, y0), (x0 + np.cos(ang) * ln, y0 + np.sin(ang) * ln)], fill=col, width=1)
    if crease:
        x0 = r.uniform(.05, .2) * w
        d.line([(x0, 0), (x0 + .12 * w, h)], fill=(214, 200, 172), width=2)
        d.line([(x0 + 2, 0), (x0 + .12 * w + 2, h)], fill=(60, 48, 36), width=1)
    img = np.asarray(Image.blend(base, pim, .45), np.float32) / 255
    grain = r.normal(0, .035, (h, w))
    return np.clip(img + grain[..., None], 0, 1)


# ------------------------------------------------------------------ portrait (Aunt Alka + child)

def portrait(w=448, h=512):
    X, Y = grid(w, h)
    A = w / h
    # studio backdrop: light painted cloth, brighter behind heads, darker floor
    L = .58 + .22 * np.exp(-((X - .55) ** 2 * 3 + (Y - .32) ** 2 * 4)) - .25 * np.clip((Y - .72) / .3, 0, 1)
    L += (noise(h, w, 60, 3) - .5) * .12
    # painted backdrop: arch + balustrade hint
    arch, *_ = ell(X, Y, .52, .40, .30, .34, soft=.01)
    arch2, *_ = ell(X, Y, .52, .40, .27, .31, soft=.01)
    L = over(L, (arch - arch2) * (Y < .55), L * .78)
    for i in range(9):
        x = .2 + i * .085
        bm = (np.abs(X - x) < .012) & (Y > .60) & (Y < .74)
        L = np.where(bm, L * .8, L)
    L = np.where((Y > .585) & (Y < .60), L * .75, L)
    # floor rug
    L = np.where(Y > .86, L * .7 + (noise(h, w, 8, 5) - .5) * .08, L)

    # ---- chair back (carved wood) behind the woman
    cb, u, v, z = ell(X, Y, .62, .50, .17, .20, soft=.01)
    L = over(L, cb, .20 + .12 * shade(u, v, z))
    # ---- woman (seated, right of centre)
    hx, hy = .62, .265           # head centre
    # saree body: shoulders to lap (dark silk), drape lit from the left
    body, u, v, z = ell(X, Y, .63, .64, .23, .33, soft=.015)
    sh = shade(u, v, z)
    folds = .5 + .5 * np.sin((X * 38 + Y * 10) + noise(h, w, 30, 7) * 4)
    L = over(L, body, .16 + .26 * sh + .05 * folds)
    # lap / knees widening at the bottom
    lap, u, v, z = ell(X, Y, .62, .86, .28, .14, soft=.015)
    L = over(L, lap, .18 + .26 * shade(u, v, z) + .04 * folds)
    # pallu: lighter band with zari border, diagonal from left shoulder across the chest
    t = (X - .45) * .9 - (Y - .40) * .45
    band = (np.abs(t) < .036) & (Y > .36) & (Y < .80) & (body > .5)
    L = np.where(band, .36 + .20 * shade(u, v, z) + .06 * folds, L)
    zari = (np.abs(np.abs(t) - .033) < .005) & (Y > .36) & (Y < .80) & (body > .5)
    L = np.where(zari, .66, L)
    zig = zari | ((np.abs(np.abs(t) - .026) < .003) & (np.sin(Y * 260) > 0) & band)
    L = np.where(zig, .6, L)
    # blouse sleeves + arms
    arm, u, v, z = ell(X, Y, hx + .16, .52, .042, .13, ang=.25, soft=.01)
    L = over(L, arm * (Y > .45), .36 + .28 * shade(u, v, z))
    arm, u, v, z = ell(X, Y, .45, .47, .04, .10, ang=1.05, soft=.01)       # arm round the child
    L = over(L, arm, .36 + .28 * shade(u, v, z))
    for sx in (-1, 1):
        sl, u, v, z = ell(X, Y, hx + sx * .15, .42, .05, .045, soft=.01)
        L = over(L, sl, .20 + .20 * shade(u, v, z))
    # hands folded in the lap
    hd, u, v, z = ell(X, Y, .62, .66, .07, .035, soft=.01)
    L = over(L, hd, .42 + .3 * shade(u, v, z))
    for k in range(4):
        L = np.where((np.abs(X - (.585 + k * .022)) < .002) & (hd > .5), L * .7, L)
    bang, *_ = ell(X, Y, .555, .655, .016, .03, soft=.005)
    L = over(L, bang - ell(X, Y, .555, .655, .010, .022, soft=.005)[0], .85)   # bangle
    # neck
    nk, u, v, z = ell(X, Y, hx, .37, .036, .06, soft=.01)
    L = over(L, nk, .40 + .22 * shade(u, v, z))
    neckl = (np.abs(np.hypot((X - hx) / .05, (Y - .385) / .04) - 1) < .1) & (Y > .38)
    L = np.where(neckl, .82, L)
    # hair (dark, middle parting, bun behind)
    bun, u, v, z = ell(X, Y, hx + .055, .24, .07, .065, soft=.01)
    L = over(L, bun, .08 + .10 * shade(u, v, z))
    hair, u, v, z = ell(X, Y, hx, .245, .085, .105, soft=.008)
    L = over(L, hair, .07 + .14 * shade(u, v, z))
    # face: egg, lit from upper left
    fc, u, v, z = ell(X, Y, hx, .282, .066, .088, soft=.006)
    chin = np.clip((v - .3) * 1.1, 0, 1)
    fc = fc * (1 - np.clip(np.abs(u) * chin * 2.4 - .2, 0, 1))
    sh = shade(u, v, z)
    L = over(L, fc, .30 + .48 * sh)
    # hairline covering the forehead top + parting
    hl, *_ = ell(X, Y, hx, .222, .07, .05, soft=.006)
    L = over(L, hl * (Y < .235), .09)
    L = np.where((np.abs(X - hx) < .0025) & (Y > .17) & (Y < .225), .45, L)
    # features
    for ex in (-.026, .026):
        so, *_ = ell(X, Y, hx + ex, .272, .020, .011, soft=.006)
        L = over(L, so * .55, L * .55)
        ey, *_ = ell(X, Y, hx + ex, .274, .009, .005, soft=.003)
        L = over(L, ey, .06)
        br, *_ = ell(X, Y, hx + ex, .257, .021, .0045, ang=-ex * 4, soft=.003)
        L = over(L, br * .8, .1)
    bindi, *_ = ell(X, Y, hx, .250, .0055, .0055, soft=.002)
    L = over(L, bindi, .05)
    ns, *_ = ell(X, Y, hx + .008, .300, .006, .02, soft=.006)
    L = over(L, ns * .5, L * .65)
    nh, *_ = ell(X, Y, hx - .004, .298, .004, .016, soft=.004)
    L = over(L, nh * .5, np.minimum(L * 1.2, 1))
    lip, *_ = ell(X, Y, hx, .328, .02, .0065, soft=.003)
    L = over(L, lip, .3)
    L = np.where((np.abs(Y - .328) < .0015) & (lip > .5), .07, L)
    for ex in (-1, 1):
        ear, *_ = ell(X, Y, hx + ex * .066, .292, .009, .007, soft=.003)
        L = over(L, ear, .85)                                     # earrings
    # ---- child standing at her right side (viewer's left), hooded raincoat
    cx, cy = .33, .55
    coat, u, v, z = ell(X, Y, cx, cy + .16, .12, .23, soft=.012)
    flare = np.clip((Y - (cy + .05)) * 1.6, 0, .4)
    coat2, u2, v2, z2 = ell(X, Y, cx, cy + .22, .12 + .05, .20, soft=.012)
    cm = np.maximum(coat, coat2 * (Y > cy + .15))
    L = over(L, cm, .26 + .34 * shade(u, v, z) + flare * .1)
    # coat seams / toggles / pocket flaps
    L = np.where((np.abs(X - cx) < .003) & (cm > .5) & (Y > cy + .07), .16, L)
    for k in range(4):
        tg, *_ = ell(X, Y, cx + .014, cy + .06 + k * .06, .008, .004, soft=.002)
        L = over(L, tg, .6)
    for sx in (-1, 1):
        pk = (np.abs(X - (cx + sx * .06)) < .03) & (np.abs(Y - (cy + .24)) < .004)
        L = np.where(pk & (cm > .5), .14, L)
        arm, u, v, z = ell(X, Y, cx + sx * .105, cy + .14, .035, .12, ang=sx * .15, soft=.01)
        L = over(L, arm, .24 + .3 * shade(u, v, z))
        hand, u, v, z = ell(X, Y, cx + sx * .118, cy + .26, .022, .025, soft=.008)
        L = over(L, hand, .42 + .3 * shade(u, v, z))
    # legs + shoes
    for sx in (-1, 1):
        lg = (np.abs(X - (cx + sx * .035)) < .02) & (Y > cy + .40) & (Y < .94)
        L = np.where(lg, .40 + .1 * (sx < 0), L)
        sh_, *_ = ell(X, Y, cx + sx * .04, .945, .032, .015, soft=.006)
        L = over(L, sh_, .08)
    # hood framing the face
    hood, u, v, z = ell(X, Y, cx, cy - .035, .085, .095, soft=.01)
    L = over(L, hood, .28 + .36 * shade(u, v, z))
    face, u, v, z = ell(X, Y, cx, cy - .022, .055, .066, soft=.006)
    L = over(L, face, .34 + .46 * shade(u, v, z))
    fr, *_ = ell(X, Y, cx, cy - .072, .05, .02, soft=.006)       # fringe under the hood
    L = over(L, fr * (Y < cy - .066), .1)
    for ex in (-.02, .02):
        ey, *_ = ell(X, Y, cx + ex, cy - .03, .008, .005, soft=.003)
        L = over(L, ey, .05)
    mo, *_ = ell(X, Y, cx, cy + .01, .012, .004, soft=.002)
    L = over(L, mo, .18)
    hem = (np.abs(np.hypot((X - cx) / .085, (Y - (cy - .035)) / .095) - 1) < .04)
    L = np.where(hem, L * .7, L)
    hs, u, v, z = ell(X, Y, .385, .515, .028, .02, ang=.4, soft=.006)
    L = over(L, hs, .40 + .3 * shade(u, v, z))
    # soft focus + contrast curve
    pim = Image.fromarray((np.clip(L, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.1))
    L = np.asarray(pim, np.float32) / 255
    L = np.clip((L - .04) * 1.12, 0, 1) ** 1.05
    # oval vignette inside a cream mount
    ov, *_ = ell(X, Y, .5, .5, .44, .45, soft=.03)
    vig = np.clip(1 - (((X - .5) / .44) ** 2 + ((Y - .5) / .45) ** 2), 0, 1) ** .35
    L = L * (.55 + .45 * vig)
    img = sepia(L)
    mount = np.array([.80, .74, .62]) * (.9 + .15 * noise(h, w, 20, 11)[..., None])
    img = img * ov[..., None] + mount * (1 - ov[..., None])
    rim = (np.abs(np.hypot((X - .5) / .44, (Y - .5) / .45) - 1) < .008)
    img[rim] = img[rim] * .55
    pim = Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8))
    d = ImageDraw.Draw(pim)
    d.text((w * .5, h * .975), 'NEW STUDIO  ·  KARANJ', fill=(110, 92, 66), font=font('freefont/FreeSerif.ttf', 11), anchor='ms')
    d.text((w * .07, h * .965), 'Alka', fill=(62, 50, 64), font=font('freefont/FreeSerifItalic.ttf', 15), anchor='ls')
    img = np.asarray(pim, np.float32) / 255
    return age_photo(img, 21, fox=70, scratches=30)


# ------------------------------------------------------------------ other decals

def paper(w, h, seed, base=(214, 198, 160)):
    n = noise(h, w, 30, seed) * .6 + noise(h, w, 4, seed + 1) * .4
    img = np.empty((h, w, 3), np.float32)
    img[:] = np.array(base) / 255
    X, Y = grid(w, h)
    edge = np.clip(1 - np.minimum(np.minimum(X, 1 - X), np.minimum(Y, 1 - Y)) / .08, 0, 1)
    img = img * (.88 + .18 * n[..., None]) * (1 - .25 * edge[..., None])
    return img


def ledger(w=576, h=384):
    img = paper(w, h, 31)
    X, Y = grid(w, h)
    gutter = np.exp(-((X - .5) / .03) ** 2)
    img = img * (1 - .45 * gutter[..., None])
    pim = Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8))
    d = ImageDraw.Draw(pim)
    hand = font('freefont/FreeSerifItalic.ttf', 15)
    small = font('freefont/FreeSerifItalic.ttf', 13)
    for side in (0, 1):
        x0 = side * w // 2 + 16
        x1 = (side + 1) * w // 2 - 16
        for i in range(17):
            y = 34 + i * 20
            d.line([(x0, y), (x1, y)], fill=(120, 150, 170), width=1)
        for xx in (x0 + 52, x1 - 70, x1 - 30):
            d.line([(xx, 14), (xx, h - 14)], fill=(176, 70, 60), width=1)
    rows_l = [('2 May', 'Milk (Gopal)', '42'), ('3 May', 'Kerosene 2 L', '96'), ('5 May', 'Lantern wick, matches', '18'),
              ('7 May', 'Rice 5 kg', '210'), ('8 May', 'Postman - tea', '10'), ('9 May', 'Roof tiles, 12', '180'),
              ('11 May', 'Electricity - none', '-'), ('12 May', 'Mirror cloth (white)', '65'), ('13 May', 'Candles', '30'),
              ('14 May', 'Kerosene 2 L', '96'), ('15 May', 'Glass man - refused', '-')]
    for i, (a, b, c) in enumerate(rows_l):
        y = 30 + i * 20
        d.text((22, y), a, fill=(36, 40, 70), font=small, anchor='ls')
        d.text((76, y), b, fill=(36, 40, 70), font=hand, anchor='ls')
        d.text((w // 2 - 50, y), c, fill=(36, 40, 70), font=small, anchor='rs')
    xr = w // 2 + 22
    d.text((xr, 30), '16 May, 2016', fill=(30, 30, 60), font=hand, anchor='ls')
    lines = ['If you come back after dark,', "don't let it see you", 'in the glass.']
    for i, t in enumerate(lines):
        d.text((xr + 6 + i * 3, 70 + i * 26), t, fill=(26, 24, 50), font=font('freefont/FreeSerifItalic.ttf', 19), anchor='ls')
    d.text((xr + 40, 160), '- A.', fill=(26, 24, 50), font=hand, anchor='ls')
    # ink blot and a dragged pen stroke
    img = np.asarray(pim, np.float32) / 255
    blot, *_ = ell(X, Y, .80, .55, .02, .028, soft=.01)
    img = img * (1 - .85 * blot[..., None]) + np.array([.08, .08, .18]) * .85 * blot[..., None]
    pim = Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8))
    d = ImageDraw.Draw(pim)
    d.line([(w * .80, h * .55), (w * .93, h * .78), (w * .95, h * .95)], fill=(40, 40, 80), width=2)
    return np.asarray(pim, np.float32) / 255


def calendar(w=256, h=384):
    img = paper(w, h, 41, base=(222, 212, 186))
    X, Y = grid(w, h)
    # printed picture on top: lotus pond at dusk (faded offset print)
    top = Y < .44
    sky = np.stack([.86 - .3 * Y, .62 - .2 * Y, .46 + .1 * Y], -1)
    water = (Y > .30) & top
    pic = np.where(water[..., None], np.stack([.30 + 0 * Y, .45 + 0 * Y, .48 + 0 * Y], -1), sky)
    for cx, cy, r in ((.3, .36, .05), (.62, .38, .06), (.8, .34, .035)):
        m, *_ = ell(X, Y, cx, cy, r, r * .45, soft=.01)
        pic = pic * (1 - m[..., None]) + np.array([.25, .42, .22]) * m[..., None]
        fl, *_ = ell(X, Y, cx, cy - .03, r * .4, r * .45, soft=.01)
        pic = pic * (1 - fl[..., None]) + np.array([.86, .55, .58]) * fl[..., None]
    sun_, *_ = ell(X, Y, .7, .16, .07, .045, soft=.01)
    pic = pic * (1 - sun_[..., None]) + np.array([.95, .85, .55]) * sun_[..., None]
    inset = top & (X > .06) & (X < .94) & (Y > .03)
    img = np.where(inset[..., None], pic * .85 + img * .15, img)
    pim = Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8))
    d = ImageDraw.Draw(pim)
    d.text((w / 2, h * .505), 'MAY  2016', fill=(150, 30, 26), font=font('dejavu/DejaVuSerif-Bold.ttf', 24), anchor='ms')
    d.text((w / 2, h * .545), 'Shree Ganesh Traders, Karanj', fill=(60, 50, 40), font=font('freefont/FreeSerif.ttf', 11), anchor='ms')
    days = 'SMTWTFS'
    gx0, gy0, cw, ch = 14, h * .58, (w - 28) / 7, (h * .40) / 6
    for i, c in enumerate(days):
        d.text((gx0 + cw * (i + .5), gy0 + 12), c, fill=(150, 30, 26) if i == 0 else (40, 36, 30), font=font('dejavu/DejaVuSans-Bold.ttf', 11), anchor='ms')
    f = font('dejavu/DejaVuSans.ttf', 13)
    for day in range(1, 32):
        k = day - 1            # 1 May 2016 was a Sunday
        col, row = k % 7, k // 7 + 1
        x = gx0 + cw * (col + .5)
        y = gy0 + ch * row + 12
        d.text((x, y), str(day), fill=(150, 30, 26) if col == 0 else (40, 36, 30), font=f, anchor='ms')
        if day < 16:
            d.line([(x - 9, y - 11), (x + 9, y + 2)], fill=(60, 60, 110), width=1)
        if day == 16:
            d.ellipse([x - 13, y - 17, x + 13, y + 6], outline=(170, 30, 30), width=2)
    img = np.asarray(pim, np.float32) / 255
    return age_photo(img, 43, fox=25, scratches=6, crease=False)


def clock(w=256, h=256):
    X, Y = grid(w, h)
    img = paper(w, h, 51, base=(220, 206, 172))
    pim = Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8))
    d = ImageDraw.Draw(pim)
    c = w / 2
    d.ellipse([6, 6, w - 6, h - 6], outline=(40, 34, 26), width=3)
    d.ellipse([22, 22, w - 22, h - 22], outline=(60, 50, 40), width=1)
    rom = ['XII', 'I', 'II', 'III', 'IIII', 'V', 'VI', 'VII', 'VIII', 'IX', 'X', 'XI']
    f = font('dejavu/DejaVuSerif.ttf', 22)
    for i, t in enumerate(rom):
        a = i / 12 * 2 * np.pi
        d.text((c + np.sin(a) * 92, c - np.cos(a) * 92 + 8), t, fill=(30, 26, 20), font=f, anchor='ms')
    for i in range(60):
        a = i / 60 * 2 * np.pi
        r0 = 108 if i % 5 else 104
        d.line([(c + np.sin(a) * r0, c - np.cos(a) * r0), (c + np.sin(a) * 114, c - np.cos(a) * 114)], fill=(40, 34, 26), width=1)
    # stopped at 3:42
    for frac, ln, wd in ((3 / 12 + 42 / 720, 58, 6), (42 / 60, 90, 4)):
        a = frac * 2 * np.pi
        d.line([(c, c), (c + np.sin(a) * ln, c - np.cos(a) * ln)], fill=(18, 16, 14), width=wd)
    d.ellipse([c - 7, c - 7, c + 7, c + 7], fill=(30, 26, 20))
    d.text((c, c + 46), 'H.M.T.', fill=(60, 50, 40), font=font('dejavu/DejaVuSerif.ttf', 12), anchor='ms')
    img = np.asarray(pim, np.float32) / 255
    return age_photo(img, 53, fox=20, scratches=5, crease=False)


def dial(w=320, h=128):
    img = np.empty((h, w, 3), np.float32)
    X, Y = grid(w, h)
    img[:] = np.array([.86, .74, .52])
    img = img * (.9 + .1 * noise(h, w, 20, 61)[..., None])
    pim = Image.fromarray((img * 255).astype(np.uint8))
    d = ImageDraw.Draw(pim)
    f = font('dejavu/DejaVuSans.ttf', 11)
    fb = font('dejavu/DejaVuSans-Bold.ttf', 12)
    for band, y in (('MW', 38), ('SW', 88)):
        d.text((10, y), band, fill=(120, 30, 20), font=fb, anchor='ls')
        d.line([(40, y + 4), (w - 10, y + 4)], fill=(40, 30, 20), width=1)
        for i in range(30):
            x = 40 + i * (w - 50) / 29
            d.line([(x, y + 4), (x, y - (6 if i % 5 == 0 else 2))], fill=(40, 30, 20), width=1)
    for i, s in enumerate(['BOMBAY', 'POONA', 'DELHI', 'MADRAS', 'CEYLON']):
        d.text((48 + i * 55, 20), s, fill=(40, 30, 20), font=f, anchor='ls')
    for i, s in enumerate(['LONDON', 'KABUL', 'TOKYO', 'MOSCOW']):
        d.text((48 + i * 68, 72), s, fill=(40, 30, 20), font=f, anchor='ls')
    for i, s in enumerate(['550', '700', '900', '1200', '1600']):
        d.text((48 + i * 62, 120), s, fill=(60, 45, 30), font=f, anchor='ls')
    d.line([(197, 6), (197, h - 6)], fill=(170, 20, 10), width=3)          # needle
    return np.asarray(pim, np.float32) / 255


def elder(w=224, h=288):
    X, Y = grid(w, h)
    L = .62 - .25 * Y + (noise(h, w, 40, 71) - .5) * .1
    body, u, v, z = ell(X, Y, .5, .9, .36, .36, soft=.02)
    L = over(L, body, .14 + .2 * shade(u, v, z))            # dark coat
    col, *_ = ell(X, Y, .5, .62, .07, .05, soft=.01)
    L = over(L, col, .7)
    fc, u, v, z = ell(X, Y, .5, .44, .13, .17, soft=.01)
    L = over(L, fc, .32 + .45 * shade(u, v, z))
    cap, u, v, z = ell(X, Y, .5, .30, .15, .08, soft=.01)
    L = over(L, cap * (Y < .33), .78 + .1 * shade(u, v, z))   # white topi
    for ex in (-.05, .05):
        ey, *_ = ell(X, Y, .5 + ex, .42, .012, .007, soft=.004)
        L = over(L, ey, .08)
        gl = np.abs(np.hypot((X - .5 - ex) / .035, (Y - .42) / .026) - 1) < .05
        L = np.where(gl, .1, L)
    mu, *_ = ell(X, Y, .5, .505, .07, .018, soft=.006)
    L = over(L, mu, .08)                                    # moustache
    pim = Image.fromarray((np.clip(L, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.0))
    L = np.asarray(pim, np.float32) / 255
    ov, *_ = ell(X, Y, .5, .48, .42, .44, soft=.03)
    img = sepia(L) * ov[..., None] + np.array([.18, .16, .14]) * (1 - ov[..., None])
    return age_photo(img, 73, fox=40, scratches=14)


def house(w=224, h=288):
    """Faded photo of the farmhouse itself: KARANJ WADI, 1938."""
    X, Y = grid(w, h)
    L = .78 - .3 * Y + (noise(h, w, 30, 81) - .5) * .08
    roof = (Y > .30 - (np.abs(X - .5)) * .25) & (Y < .42) & (np.abs(X - .5) < .46)
    L = np.where(roof, .22 + .05 * np.sin(X * 120), L)
    wall = (Y >= .42) & (Y < .70) & (np.abs(X - .5) < .42)
    L = np.where(wall, .66, L)
    for x in (.24, .76):
        L = np.where((np.abs(X - x) < .07) & (Y > .48) & (Y < .62), .15, L)
    L = np.where((np.abs(X - .5) < .06) & (Y > .50) & (Y < .70), .12, L)
    for x in np.linspace(.12, .88, 7):
        L = np.where((np.abs(X - x) < .012) & (Y > .42) & (Y < .70), .8, L)
    L = np.where(Y >= .70, .40 + (noise(h, w, 6, 83) - .5) * .2, L)
    for x in (.06, .93):
        tr, u, v, z = ell(X, Y, x, .38, .1, .3, soft=.03)
        L = over(L, tr, .12 + .1 * noise(h, w, 4, 85))
    pim = Image.fromarray((np.clip(L, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(.8))
    d = ImageDraw.Draw(pim)
    d.text((w / 2, h * .93), 'Karanj Wadi  1938', fill=(235,), font=font('freefont/FreeSerifItalic.ttf', 16), anchor='ms')
    L = np.asarray(pim, np.float32) / 255
    img = sepia(L, dark=(40, 30, 24), mid=(120, 104, 84), light=(214, 200, 170))
    return age_photo(img, 87, fox=30, scratches=12)


def spines(w=1024, h=160):
    r = np.random.default_rng(91)
    img = np.zeros((h, w, 3), np.float32)
    sw = w // SPINES
    pal = [(96, 32, 28), (52, 60, 40), (36, 42, 66), (120, 84, 40), (70, 46, 32), (30, 28, 26), (110, 96, 72),
           (84, 30, 44), (46, 70, 70), (140, 120, 90)]
    pim = Image.new('RGB', (w, h))
    d = ImageDraw.Draw(pim)
    for i in range(SPINES):
        c = np.array(pal[r.integers(len(pal))]) * r.uniform(.75, 1.1)
        x0 = i * sw
        d.rectangle([x0, 0, x0 + sw - 1, h], fill=tuple(int(v) for v in np.clip(c, 0, 255)))
        gold = (176, 148, 88) if r.random() < .7 else (200, 190, 160)
        for yb in r.choice([12, 20, 30, 128, 140, 148], r.integers(2, 4), replace=False):
            d.rectangle([x0 + 2, yb, x0 + sw - 3, yb + r.integers(2, 5)], fill=gold)
        if r.random() < .8:
            ty = r.integers(40, 70)
            d.rectangle([x0 + 4, ty, x0 + sw - 5, ty + r.integers(24, 50)], fill=tuple(int(v * .6) for v in c) if r.random() < .5 else gold)
            for k in range(r.integers(2, 5)):
                yy = ty + 4 + k * 8
                d.line([(x0 + 9, yy), (x0 + sw - 10, yy)], fill=(205, 190, 150), width=1)
    img = np.asarray(pim, np.float32) / 255
    wear = noise(h, w, 8, 93)
    img = img * (.7 + .4 * wear[..., None])
    rub = noise(h, w, 3, 95) > .82
    img[rub] = img[rub] * .6 + .4 * np.array([.55, .5, .42])
    return np.clip(img, 0, 1)


def grille(w=256, h=64):
    X, Y = grid(w, h)
    weave = (np.sin(X * w * 1.4) * np.sin(Y * h * 1.4)) * .06
    base = np.array([.52, .40, .26]) * (.85 + weave[..., None] + .15 * noise(h, w, 10, 101)[..., None])
    gold = (np.abs(np.sin(X * 40)) < .12)
    base[gold] = base[gold] * .7 + np.array([.7, .58, .32]) * .3
    return base


def newspaper(w=384, h=64):
    img = paper(w, h, 111, base=(196, 186, 160))
    pim = Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8))
    d = ImageDraw.Draw(pim)
    d.text((8, 16), 'SAKAL   17 May 2016', fill=(30, 28, 26), font=font('dejavu/DejaVuSerif-Bold.ttf', 13), anchor='ls')
    for row in range(5):
        for col in range(5):
            x = 8 + col * 75
            d.line([(x, 26 + row * 8), (x + 66, 26 + row * 8)], fill=(80, 76, 70), width=2)
    return np.asarray(pim, np.float32) / 255


def build(path):
    atlas = np.zeros((N, N, 3), np.float32)

    def put(name, img):
        x0, y0, x1, y1 = R[name]
        atlas[y0:y1, x0:x1] = img[:y1 - y0, :x1 - x0]

    put('portrait', portrait())
    put('ledger', ledger())
    put('calendar', calendar())
    put('clock', clock())
    put('dial', dial())
    put('elder', elder())
    put('house', house())
    put('spines', spines())
    put('pages', paper(128, 64, 121, base=(206, 192, 160)))
    put('grille', grille())
    put('paper', paper(256, 64, 131, base=(220, 210, 184)))
    put('newspaper', newspaper())
    os.makedirs(os.path.dirname(path), exist_ok=True)
    Image.fromarray((np.clip(atlas, 0, 1) * 255 + .5).astype(np.uint8)).save(path, quality=90, optimize=True)
    return path


if __name__ == '__main__':
    import sys
    build(sys.argv[1] if len(sys.argv) > 1 else 'decals.jpg')
