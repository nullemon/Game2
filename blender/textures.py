"""Tileable texture generator (numpy only, no Blender needed).

Every function returns an (H, W, 3) float32 array in sRGB 0..1 that tiles seamlessly,
because all noise is built from periodic spectra (FFT) or wrapped grids.

    from textures import save, plaster
    save(plaster(512), 'out/tex/plaster.jpg')
"""
import numpy as np
from PIL import Image


def rng(seed):
    return np.random.default_rng(seed)


def fbm(n, seed=0, beta=2.0, lo=1.0, aniso=(1.0, 1.0)):
    """Periodic fractal noise in 0..1. beta: spectral falloff (higher = smoother).
    aniso stretches frequencies, e.g. (1, 8) gives streaks along x."""
    r = rng(seed)
    white = r.standard_normal((n, n))
    fy = np.fft.fftfreq(n)[:, None] * n * aniso[1]
    fx = np.fft.fftfreq(n)[None, :] * n * aniso[0]
    f = np.sqrt(fx * fx + fy * fy)
    f[0, 0] = 1
    amp = 1.0 / np.maximum(f, lo) ** (beta / 2)
    amp[0, 0] = 0
    out = np.real(np.fft.ifft2(np.fft.fft2(white) * amp))
    out -= out.min()
    return (out / max(out.max(), 1e-9)).astype(np.float32)


def blur(a, k=1):
    """Cheap periodic box blur."""
    out = a.copy()
    for _ in range(k):
        out = (out + np.roll(out, 1, 0) + np.roll(out, -1, 0) + np.roll(out, 1, 1) + np.roll(out, -1, 1)) / 5
    return out


def colorize(t, *stops):
    """Map 0..1 array through colour stops [(pos, (r,g,b) 0..255), ...]."""
    pos = np.array([s[0] for s in stops], np.float32)
    cols = np.array([s[1] for s in stops], np.float32) / 255
    out = np.empty(t.shape + (3,), np.float32)
    for c in range(3):
        out[..., c] = np.interp(t, pos, cols[:, c])
    return out


def mul(img, v):
    return np.clip(img * v[..., None], 0, 1)


def save(img, path, quality=88):
    import os
    os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
    im = Image.fromarray((np.clip(img, 0, 1) * 255 + .5).astype(np.uint8))
    if path.endswith('.png'):
        im.save(path, optimize=True)
    else:
        im.save(path, quality=quality, optimize=True, progressive=True)
    return path


# ------------------------------------------------------------------ materials

def plaster(n=512, seed=1, tint=(214, 205, 182), stain=(120, 122, 98)):
    """Old lime-washed plaster: soft blotches, flaking, hairline cracks."""
    big = fbm(n, seed, 3.2)
    mid = fbm(n, seed + 1, 2.2)
    fine = fbm(n, seed + 2, 0.8)
    t = .55 * big + .3 * mid + .15 * fine
    img = colorize(t, (0, stain), (.45, tuple(np.array(tint) * .9)), (1, tint))
    flake = (fbm(n, seed + 3, 2.6) > .72).astype(np.float32)
    flake = blur(flake, 1)
    img = img * (1 - .18 * flake[..., None]) + np.array([.62, .55, .45]) * .18 * flake[..., None]
    cracks = np.abs(fbm(n, seed + 4, 2.8) - .5) < .006
    img[cracks] *= .62
    return np.clip(img * (.92 + .16 * fine[..., None]), 0, 1)


def laterite(n=512, seed=5):
    """Rough red laterite / stone block with mortar lines (block 4x2 per tile)."""
    r = rng(seed)
    t = fbm(n, seed, 1.6) * .5 + fbm(n, seed + 1, 3) * .5
    pores = (fbm(n, seed + 2, .3) > .8)
    img = colorize(t, (0, (92, 52, 40)), (.5, (140, 78, 55)), (1, (176, 112, 78)))
    img[pores] *= .55
    rows, cols = 4, 2
    bh, bw = n // rows, n // cols
    y = np.arange(n)[:, None]
    x = np.arange(n)[None, :]
    off = ((y // bh) % 2) * (bw // 2)
    mortar = ((y % bh) < 5) | (((x + off) % bw) < 5)
    for i in range(rows):
        for j in range(cols + 1):
            img[i * bh:(i + 1) * bh] *= 1  # per-block tint below
    tint = r.uniform(.85, 1.1, (rows, cols + 1))
    bi = (y // bh) % rows
    bj = ((x + off) // bw) % (cols + 1)
    img = img * tint[bi, bj][..., None]
    img[mortar] = np.array([.55, .52, .46]) * (.8 + .3 * t[mortar][:, None])
    return np.clip(img, 0, 1)


def wood(n=512, seed=7, base=(104, 70, 46), planks=4, vertical=True):
    """Teak planks with grain; grain runs along v (vertical) by default."""
    grain = fbm(n, seed, 2.0, aniso=(1, 14))
    rings = np.sin((fbm(n, seed + 1, 3.0, aniso=(1, 6)) * 40)) * .5 + .5
    t = .6 * grain + .4 * rings
    b = np.array(base)
    img = colorize(t, (0, tuple(b * .55)), (.5, tuple(b)), (1, tuple(np.minimum(b * 1.35, 255))))
    pw = n // planks
    x = np.arange(n)[None, :].repeat(n, 0)
    seam = (x % pw) < 3
    r = rng(seed)
    tint = r.uniform(.82, 1.12, planks)
    img = img * tint[(x // pw) % planks][..., None]
    img[seam] *= .35
    knots = fbm(n, seed + 5, .2) > .9
    img[knots] *= .7
    if not vertical:
        img = np.transpose(img, (1, 0, 2)).copy()
    return np.clip(img, 0, 1)


def roof_tiles(n=512, seed=9, rows=8, cols=6):
    """Mangalore clay tiles, moss in the gaps, rain darkening."""
    y = np.arange(n)[:, None] / n * rows
    x = np.arange(n)[None, :] / n * cols
    fx = x % 1
    fy = y % 1
    ridge = np.sin(fx * np.pi) ** .6            # curved tile profile
    lap = np.clip(fy * 1.2, 0, 1)                 # darker under the lap of the row above
    r = rng(seed)
    tint = r.uniform(.78, 1.1, (rows, cols))
    tt = tint[(y.astype(int)) % rows, (x.astype(int)) % cols]
    t = fbm(n, seed, 1.8)
    img = colorize(t, (0, (96, 44, 32)), (.5, (150, 70, 48)), (1, (182, 98, 66)))
    img = img * (ridge * lap * tt * .85 + .15)[..., None]
    moss = fbm(n, seed + 3, 3.0) * (1 - lap) > .45
    img[moss] = img[moss] * .5 + np.array([.18, .22, .12]) * .5
    return np.clip(img, 0, 1)


def ground_mud(n=512, seed=11):
    t = fbm(n, seed, 2.4) * .6 + fbm(n, seed + 1, 1.0) * .4
    img = colorize(t, (0, (40, 36, 30)), (.5, (70, 62, 50)), (1, (104, 94, 78)))
    pebbles = fbm(n, seed + 2, .2) > .78
    img[pebbles] = img[pebbles] * .6 + .4 * np.array([.55, .53, .48])
    wet = fbm(n, seed + 3, 3.4)
    return np.clip(img * (.7 + .4 * wet[..., None]), 0, 1)


def gravel(n=512, seed=13):
    t = fbm(n, seed, .4)
    cells = blur((t > .5).astype(np.float32), 2)
    tone = fbm(n, seed + 1, .6)
    img = colorize(tone, (0, (70, 68, 62)), (.5, (118, 114, 104)), (1, (160, 154, 140)))
    return np.clip(img * (.55 + .5 * cells[..., None]), 0, 1)


def grass(n=512, seed=15):
    t = fbm(n, seed, 1.2) * .5 + fbm(n, seed + 1, 2.8) * .5
    blades = fbm(n, seed + 2, .6, aniso=(1, 5))
    img = colorize(t, (0, (26, 38, 22)), (.5, (44, 62, 34)), (1, (72, 88, 46)))
    return np.clip(img * (.65 + .5 * blades[..., None]), 0, 1)


def iron(n=256, seed=17):
    t = fbm(n, seed, 2.0)
    rust = fbm(n, seed + 1, 2.6) > .62
    img = colorize(t, (0, (24, 26, 27)), (1, (60, 62, 62)))
    img[rust] = img[rust] * .4 + np.array([.36, .18, .09]) * .6
    return np.clip(img, 0, 1)


def floor_tiles(n=512, seed=19, count=4):
    """Patterned cement tiles (Athangudi style), worn in the middle."""
    s = n // count
    y, x = np.mgrid[0:n, 0:n]
    u = (x % s) / s - .5
    v = (y % s) / s - .5
    d = np.abs(u) + np.abs(v)
    petal = (np.cos(np.arctan2(v, u) * 4) * .5 + .5) * (np.hypot(u, v) < .32)
    img = np.empty((n, n, 3), np.float32)
    img[:] = np.array([180, 160, 130]) / 255
    img[d < .44] = np.array([128, 58, 44]) / 255
    img[d < .36] = np.array([196, 176, 140]) / 255
    img[petal > .55] = np.array([40, 70, 66]) / 255
    img[np.hypot(u, v) < .06] = np.array([128, 58, 44]) / 255
    grout = (np.abs(u) > .485) | (np.abs(v) > .485)
    img[grout] = np.array([70, 64, 56]) / 255
    wear = fbm(n, seed, 2.6)
    return np.clip(img * (.78 + .3 * wear[..., None]), 0, 1)


def cloth(n=256, seed=21, base=(150, 146, 132)):
    weave = (np.sin(np.arange(n)[:, None] * 1.6) * np.sin(np.arange(n)[None, :] * 1.6)) * .05
    t = fbm(n, seed, 2.4)
    img = colorize(t, (0, tuple(np.array(base) * .7)), (1, base))
    return np.clip(img + weave[..., None], 0, 1)


def flat(n=64, rgb=(128, 128, 128), seed=23, var=.06):
    t = fbm(n, seed, 2.0)
    return np.clip(np.array(rgb, np.float32)[None, None] / 255 * (1 - var + 2 * var * t[..., None]), 0, 1)


# ------------------------------------------------------------------ interior_back additions

def plaster_peel(n=512, seed=31):
    """Old distemper (faded duck-egg paint) peeling off lime plaster, grime streaks."""
    paint = colorize(fbm(n, seed, 2.6) * .7 + fbm(n, seed + 1, 1.2) * .3,
                     (0, (104, 122, 112)), (.5, (138, 156, 144)), (1, (162, 176, 160)))
    under = plaster(n, seed + 2, tint=(196, 184, 156), stain=(118, 108, 86))
    p = fbm(n, seed + 3, 2.3) * .75 + fbm(n, seed + 4, 1.0) * .25
    mask = (p > .57).astype(np.float32)
    soft = blur(mask, 2)
    edge = np.clip(1 - np.abs(soft - .5) * 4, 0, 1)          # ring around each peel
    img = paint * (1 - mask[..., None]) + under * mask[..., None]
    img *= (1 - .45 * edge[..., None])
    lip = np.clip(blur(mask, 1) - mask, 0, 1)                  # lifted paint lip catches light
    img += .10 * lip[..., None]
    streak = fbm(n, seed + 5, 1.6, aniso=(1, 9))
    img *= (.80 + .28 * streak[..., None])
    cracks = np.abs(fbm(n, seed + 6, 2.6) - .5) < .005
    img[cracks] *= .55
    return np.clip(img, 0, 1)


def plaster_rot(n=512, seed=41):
    """Rotting damp lime plaster: black-green mould blooms, salt crust, water runs."""
    base = plaster(n, seed, tint=(150, 148, 124), stain=(84, 88, 66))
    m1 = fbm(n, seed + 1, 2.8)
    m2 = fbm(n, seed + 2, 1.4)
    mould = np.clip((m1 * .7 + m2 * .3 - .50) * 4.0, 0, 1)
    mould_col = colorize(fbm(n, seed + 3, 1.0), (0, (22, 26, 20)), (1, (52, 60, 44)))
    img = base * (1 - mould[..., None] * .85) + mould_col * (mould[..., None] * .85)
    spots = (fbm(n, seed + 4, .25) > .74) & (m1 > .42)
    img[spots] *= .45
    salt = np.clip((fbm(n, seed + 5, 2.2) - .74) * 6, 0, 1)
    img = img * (1 - salt[..., None] * .5) + np.array([.78, .76, .70]) * salt[..., None] * .5
    runs = fbm(n, seed + 6, 1.4, aniso=(1, 16))
    img *= (.70 + .38 * runs[..., None])
    cracks = np.abs(fbm(n, seed + 7, 2.4) - .5) < .007
    img[cracks] *= .45
    return np.clip(img, 0, 1)


def sheet_dusty(n=256, seed=51):
    """Old muslin dust sheet: off-white, grey dust, tea-brown water stains."""
    t = fbm(n, seed, 2.2)
    img = colorize(t, (0, (168, 160, 140)), (.6, (204, 198, 180)), (1, (220, 214, 196)))
    y, x = np.mgrid[0:n, 0:n]
    weave = (np.sin(x * 2.1) * np.sin(y * 2.1)) * .035
    img += weave[..., None]
    dust = fbm(n, seed + 1, 1.0)
    img *= (.86 + .18 * dust[..., None])
    st = fbm(n, seed + 2, 3.0)
    ring = np.clip(1 - np.abs(st - .70) * 30, 0, 1) * .25 + np.clip((st - .70) * 5, 0, 1) * .12
    img = img * (1 - ring[..., None]) + np.array([.52, .40, .26]) * ring[..., None]
    return np.clip(img, 0, 1)


def rug_dhurrie(n=512, seed=61):
    """Faded hand-woven dhurrie (NOT tileable: map it 0..1 over the rug)."""
    y, x = np.mgrid[0:n, 0:n] / n
    img = np.empty((n, n, 3), np.float32)
    img[:] = np.array([112, 38, 34]) / 255                       # madder red field
    b = np.minimum(np.minimum(x, 1 - x), np.minimum(y, 1 - y))
    img[b < .11] = np.array([38, 44, 70]) / 255                   # indigo border
    img[(b > .07) & (b < .085)] = np.array([176, 150, 104]) / 255
    img[(b > .11) & (b < .125)] = np.array([176, 150, 104]) / 255
    # stepped diamonds in the field
    cx, cy = (x * 4) % 1 - .5, (y * 6) % 1 - .5
    d = np.abs(cx) + np.abs(cy)
    q = (np.floor(d * 10) % 3 == 0) & (d < .42) & (b > .14)
    img[q] = np.array([170, 128, 70]) / 255
    img[(d < .12) & (b > .14)] = np.array([38, 44, 70]) / 255
    # border zig-zag
    zz = (np.abs(((np.where(np.minimum(x, 1 - x) < np.minimum(y, 1 - y), y, x) * 40) % 1) - .5) * .05)
    img[(np.abs(b - .045 - zz) < .008)] = np.array([170, 128, 70]) / 255
    warp = np.sin(x * n * 1.3) * .04
    img += warp[..., None]
    wear = fbm(n, seed, 2.4)
    worn = np.clip((wear - .60) * 4, 0, 1) * np.clip(1 - b * 3, 0.3, 1)
    img = img * (1 - worn[..., None] * .55) + np.array([.46, .40, .32]) * worn[..., None] * .55
    img *= (.72 + .3 * fbm(n, seed + 1, 1.2)[..., None])
    grey = img.mean(-1, keepdims=True)
    img = grey + (img - grey) * .62                              # sun-faded, dusty
    img = img * .85 + np.array([.36, .32, .27]) * .15
    return np.clip(img, 0, 1)


def cobweb(n=256, seed=71):
    """RGBA corner web anchored at pixel (0,0): radial threads + sagging spiral + dust."""
    from PIL import Image as _I, ImageDraw as _D, ImageFilter as _F
    r = rng(seed)
    s = n * 2
    im = _I.new('L', (s, s), 0)
    dr = _D.Draw(im)
    angs = np.sort(r.uniform(.04, np.pi / 2 - .04, 9))
    for a in angs:
        dr.line([(0, 0), (np.cos(a) * s * 1.5, np.sin(a) * s * 1.5)], fill=int(r.uniform(140, 230)), width=2)
    rad = 18
    while rad < s * 1.3:
        pts = []
        for i, a in enumerate(angs):
            rr = rad * r.uniform(.93, 1.04)
            pts.append((np.cos(a) * rr, np.sin(a) * rr))
        for (x0, y0), (x1, y1) in zip(pts[:-1], pts[1:]):
            mx, my = (x0 + x1) / 2, (y0 + y1) / 2
            sag = .10
            dr.line([(x0, y0), (mx * (1 - sag), my * (1 - sag)), (x1, y1)], fill=int(r.uniform(90, 190)), width=1)
        rad *= r.uniform(1.10, 1.22)
        rad += 6
    for _ in range(14):
        x0, y0 = r.uniform(0, s, 2)
        dr.line([(x0, y0), (x0 + r.uniform(-60, 60), y0 + r.uniform(-80, 80))], fill=90, width=1)
    im = im.filter(_F.GaussianBlur(.7)).resize((n, n), _I.LANCZOS)
    a = np.asarray(im, np.float32) / 255
    dust = fbm(n, seed + 1, 2.0)
    a = np.clip(a * 1.5 + np.clip((dust - .6) * 1.2, 0, .35) * (a > .02), 0, 1)
    y, x = np.mgrid[0:n, 0:n] / n
    a *= np.clip(1.25 - np.hypot(x, y) * .85, 0, 1)
    out = np.zeros((n, n, 4), np.float32)
    out[..., :3] = np.array([.80, .79, .75]) * (.8 + .2 * dust[..., None])
    out[..., 3] = a
    return out





def ls_bark(n=512, seed=31):
    """Rough grey-brown tree bark: vertical fissured ridges, lichen blotches (grain along v)."""
    ridges = fbm(n, seed, 2.2, aniso=(1, 10))
    fiss = np.abs(fbm(n, seed + 1, 1.8, aniso=(1, 7)) - .5) < .05
    tone = fbm(n, seed + 2, 2.8)
    img = colorize(.65 * ridges + .35 * tone, (0, (34, 30, 26)), (.5, (72, 64, 54)), (1, (112, 104, 90)))
    img[fiss] *= .45
    lichen = fbm(n, seed + 3, 3.0) > .68
    img[lichen] = img[lichen] * .55 + np.array([.42, .44, .36]) * .45
    return np.clip(img * (.8 + .3 * fbm(n, seed + 4, .8)[..., None]), 0, 1)


def ls_verge(n=512, seed=33):
    """Road shoulder: wet mud with patches of trampled grass."""
    mud = ground_mud(n, seed)
    gr = grass(n, seed + 1)
    m = blur((fbm(n, seed + 2, 2.6) * .7 + fbm(n, seed + 3, .9) * .3 > .5).astype(np.float32), 3)
    return np.clip(mud * (1 - m[..., None]) + gr * m[..., None], 0, 1)

LIBRARY = {
    'plaster': lambda: plaster(512, 1),
    'plaster_damp': lambda: plaster(512, 2, tint=(150, 156, 132), stain=(70, 82, 62)),
    'plaster_warm': lambda: plaster(512, 3, tint=(196, 160, 118), stain=(110, 84, 60)),
    'laterite': lambda: laterite(512),
    'wood': lambda: wood(512),
    'wood_dark': lambda: wood(512, 8, base=(70, 46, 32)),
    'wood_door': lambda: wood(512, 9, base=(92, 60, 42), planks=3),
    'roof': lambda: roof_tiles(512),
    'mud': lambda: ground_mud(512),
    'gravel': lambda: gravel(512),
    'grass': lambda: grass(512),
    'iron': lambda: iron(256),
    'floor_tiles': lambda: floor_tiles(512),
    'cloth': lambda: cloth(256),
    'plaster_peel': lambda: plaster_peel(512),
    'plaster_rot': lambda: plaster_rot(512),
    'sheet_dusty': lambda: sheet_dusty(256),
    'rug_dhurrie': lambda: rug_dhurrie(512),
}


# ------------------------------------------------------------------ car (scene 'car')

def car_paint(n=512, seed=301, base=(88, 112, 118)):
    """Old wet car enamel: faded blotches, fine orange-peel, rain beads and run streaks."""
    r = rng(seed)
    t = fbm(n, seed, 3.0) * .6 + fbm(n, seed + 1, 1.2) * .4
    img = colorize(t, (0, tuple(np.array(base) * .82)), (.6, base), (1, tuple(np.minimum(np.array(base) * 1.12, 255))))
    streak = fbm(n, seed + 2, 2.2, aniso=(1, 16))
    img = img * (.9 + .16 * streak[..., None])
    y, x = np.mgrid[0:n, 0:n]
    bead = np.zeros((n, n), np.float32)
    rim = np.zeros((n, n), np.float32)
    for _ in range(900):
        cx, cy, rr = r.uniform(0, n), r.uniform(0, n), r.uniform(1.2, 4.2)
        x0, x1 = int(cx - rr - 2), int(cx + rr + 3)
        y0, y1 = int(cy - rr - 2), int(cy + rr + 3)
        yy, xx = np.mgrid[y0:y1, x0:x1]
        d = np.hypot(xx - cx, (yy - cy) * .85) / rr
        hl = np.clip(1 - np.hypot(xx - cx + rr * .3, yy - cy + rr * .35) / (rr * .45), 0, 1)
        bead[yy % n, xx % n] = np.maximum(bead[yy % n, xx % n], hl)
        rim[yy % n, xx % n] = np.maximum(rim[yy % n, xx % n], np.clip(1 - np.abs(d - .9) * 4, 0, 1))
    img = img * (1 - .25 * rim[..., None]) + .5 * bead[..., None] * np.array([.75, .82, .86])
    runs = (fbm(n, seed + 4, 1.0, aniso=(1, 30)) > .8).astype(np.float32)
    img = img * (1 + .12 * blur(runs, 1)[..., None])
    return np.clip(img, 0, 1)


def car_seat(n=512, seed=311):
    """Woven striped seat-cover cloth (tan/brown/cream) with wear and sewn channels."""
    x = np.arange(n)[None, :].repeat(n, 0).astype(np.float32)
    y = np.arange(n)[:, None].repeat(n, 1).astype(np.float32)
    band = (x / n * 8) % 1
    col = np.empty((n, n, 3), np.float32)
    col[:] = np.array([146, 112, 76]) / 255
    col[band < .34] = np.array([96, 62, 42]) / 255
    col[(band > .46) & (band < .52)] = np.array([196, 172, 128]) / 255
    col[(band > .78) & (band < .81)] = np.array([120, 40, 34]) / 255
    weave = (np.sin(x * 2.1) * np.sin(y * 2.1)) * .06 + (np.sin(y * 1.05) > 0) * .03
    wear = fbm(n, seed, 2.8)
    img = col * (.82 + .26 * wear[..., None]) + weave[..., None]
    chan = ((y % (n / 4)) < 3)
    img[chan] *= .55
    pill = fbm(n, seed + 1, .3) > .8
    img[pill] = img[pill] * .85 + .15 * np.array([.7, .62, .5])
    return np.clip(img, 0, 1)


def car_vinyl(n=512, seed=321, base=(104, 66, 52)):
    """Door-card vinyl (rexine): leather grain, horizontal pleats with stitching, scuffs."""
    grain = fbm(n, seed, .9)
    blot = fbm(n, seed + 1, 3.0)
    img = colorize(grain * .5 + blot * .5, (0, tuple(np.array(base) * .72)), (1, tuple(np.minimum(np.array(base) * 1.18, 255))))
    y = np.arange(n)[:, None].repeat(n, 1)
    x = np.arange(n)[None, :].repeat(n, 0)
    p = n // 8
    f = (y % p) / p
    img = img * (.8 + .3 * np.sin(f * np.pi) ** .5)[..., None]
    stitch = ((y % p) == 4) & ((x % 8) < 4)
    img[stitch] = img[stitch] * .6 + .4 * np.array([.62, .5, .4])
    scuff = fbm(n, seed + 2, 1.6, aniso=(6, 1)) > .82
    img[scuff] = img[scuff] * .8 + .2 * np.array([.55, .46, .38])
    return np.clip(img, 0, 1)


def car_dash(n=512, seed=331, base=(72, 63, 56)):
    """Painted-metal / grained plastic for the dashboard and trim."""
    t = fbm(n, seed, .7) * .5 + fbm(n, seed + 1, 2.6) * .5
    img = colorize(t, (0, tuple(np.array(base) * .75)), (1, tuple(np.array(base) * 1.2)))
    scr = fbm(n, seed + 2, 1.2, aniso=(10, 1)) > .86
    img[scr] *= 1.25
    return np.clip(img, 0, 1)


def car_headliner(n=512, seed=341):
    """Yellowed perforated vinyl headliner, transverse bows, damp stains."""
    t = fbm(n, seed, 3.0)
    img = colorize(t, (0, (150, 136, 112)), (1, (190, 178, 152)))
    y, x = np.mgrid[0:n, 0:n]
    holes = ((x % 6) < 2) & ((y % 6) < 2)
    img[holes] *= .9
    seam = (y % (n // 2)) < 4
    img[seam] *= .62
    img = img * (.9 + .1 * np.sin((y % (n // 2)) / (n // 2) * np.pi)[..., None])
    st = fbm(n, seed + 1, 2.6)
    ring = np.abs(st - .80) < .008
    img[st > .80] *= np.array([.93, .9, .82])
    img[ring] *= np.array([.84, .79, .68])
    return np.clip(img, 0, 1)


def car_mat(n=256, seed=351):
    """Worn ribbed rubber floor mat."""
    y = np.arange(n)[:, None].repeat(n, 1)
    rib = (np.sin(y / n * np.pi * 2 * 24) > .3).astype(np.float32)
    t = fbm(n, seed, 2.0)
    img = colorize(t, (0, (30, 29, 27)), (1, (58, 54, 48)))
    img = img * (.75 + .35 * rib[..., None])
    mud = fbm(n, seed + 1, 2.8) > .66
    img[mud] = img[mud] * .5 + .5 * np.array([.30, .25, .19])
    return np.clip(img, 0, 1)


def car_plate(w=512, h=128, text='MH 12 KW 4471', seed=361):
    """Old white Indian number plate with black lettering (made-up number). Not tileable."""
    from PIL import ImageDraw, ImageFont
    im = Image.new('RGB', (w, h), (214, 210, 196))
    d = ImageDraw.Draw(im)
    font = None
    for fs in range(int(h * .62), 8, -2):
        try:
            font = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', fs)
        except Exception:
            font = ImageFont.load_default()
            break
        bb = d.textbbox((0, 0), text, font=font)
        if bb[2] - bb[0] < w * .9:
            break
    bb = d.textbbox((0, 0), text, font=font)
    d.text(((w - (bb[2] - bb[0])) / 2 - bb[0], (h - (bb[3] - bb[1])) / 2 - bb[1]), text, fill=(22, 22, 24), font=font)
    d.rectangle([3, 3, w - 4, h - 4], outline=(30, 30, 30), width=4)
    a = np.asarray(im, np.float32) / 255
    g = fbm(256, seed, 2.4)
    g = np.array(Image.fromarray((g * 255).astype(np.uint8)).resize((w, h)), np.float32) / 255
    a = a * (.78 + .26 * g[..., None])
    return np.clip(a * np.array([1, .97, .9]), 0, 1)


LIBRARY.update({
    'car_paint': lambda: car_paint(512),
    'car_seat': lambda: car_seat(512),
    'car_vinyl': lambda: car_vinyl(512),
    'car_dash': lambda: car_dash(512),
    'car_headliner': lambda: car_headliner(512),
    'car_mat': lambda: car_mat(256),
    'car_plate': lambda: car_plate(),
})


# ------------------------------------------------------------------ landscape (scenes 'landscape_road', 'landscape_house')

LIBRARY.update({
    'ls_bark': lambda: ls_bark(512),
    'ls_verge': lambda: ls_verge(512),
})
