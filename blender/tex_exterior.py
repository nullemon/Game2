"""Extra tileable textures for the exterior scene (registered into textures.LIBRARY on import)."""
import numpy as np
import textures as TX
from textures import fbm, blur, colorize, rng


def flagstones(n=512, seed=31):
    """Irregular laterite/kota stone flags with dark wet joints."""
    r = rng(seed)
    pts = r.uniform(0, n, (18, 2))
    y, x = np.mgrid[0:n, 0:n].astype(np.float32)
    d1 = np.full((n, n), 1e9, np.float32)
    d2 = np.full((n, n), 1e9, np.float32)
    idx = np.zeros((n, n), np.int32)
    for i, (px, py) in enumerate(pts):
        for ox in (-n, 0, n):
            for oy in (-n, 0, n):
                d = np.hypot(x - px - ox, y - py - oy)
                closer = d < d1
                d2 = np.where(closer, d1, np.minimum(d2, d))
                idx = np.where(closer, i, idx)
                d1 = np.where(closer, d, d1)
    edge = d2 - d1
    tone = r.uniform(.75, 1.1, len(pts))[idx]
    t = fbm(n, seed, 2.0) * .6 + fbm(n, seed + 1, .9) * .4
    img = colorize(t, (0, (78, 70, 62)), (.5, (118, 106, 92)), (1, (150, 138, 120)))
    img *= tone[..., None]
    joint = np.clip(edge / 6, 0, 1)
    img *= (.25 + .75 * joint)[..., None]
    return np.clip(img, 0, 1)


def louvre(n=256, seed=33):
    """Wooden louvred shutter slats (horizontal), painted faded green."""
    y = np.arange(n)[:, None].repeat(n, 1)
    slat = (y % 32) / 32
    shade = .45 + .55 * np.clip(np.sin(slat * np.pi) * 1.2, 0, 1)
    t = fbm(n, seed, 1.8, aniso=(6, 1))
    img = colorize(t, (0, (40, 62, 52)), (.6, (66, 92, 76)), (1, (110, 104, 80)))
    peel = fbm(n, seed + 1, 2.6) > .66
    img[peel] = img[peel] * .3 + np.array([.42, .30, .2]) * .7
    return np.clip(img * shade[..., None], 0, 1)


def roof_r():
    return np.transpose(TX.roof_tiles(512), (1, 0, 2)).copy()


def grass_alpha(path, n=256, seed=35):
    """RGBA tuft of grass blades for cut-out cards."""
    from PIL import Image, ImageDraw
    r = rng(seed)
    im = Image.new('RGBA', (n, n), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for _ in range(70):
        x0 = r.uniform(n * .15, n * .85)
        h = r.uniform(n * .4, n * .98)
        lean = r.uniform(-n * .25, n * .25)
        w = r.uniform(2, 5)
        g = r.uniform(.6, 1.0)
        col = (int(48 * g), int(70 * g), int(36 * g), 255)
        pts = []
        for k in range(8):
            t = k / 7
            pts.append((x0 + lean * t * t, n - h * t))
        for a, b in zip(pts, pts[1:]):
            d.line([a, b], fill=col, width=max(1, int(w * (1 - (a[1] - n) / -h * .8))))
    im.save(path)
    return path


TX.LIBRARY.setdefault('flagstones', lambda: flagstones(512))
TX.LIBRARY.setdefault('louvre', lambda: louvre(256))
TX.LIBRARY.setdefault('roof_r', roof_r)
TX.LIBRARY.setdefault('plaster_lime', lambda: TX.plaster(512, 41, tint=(222, 214, 192), stain=(96, 104, 84)))
