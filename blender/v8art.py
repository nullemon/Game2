"""v8 unique images (PIL): family photo (+ midnight variant), May 2016 calendar, posters, rain-streaked glass,
TV static. save_all(dir) -> {key: path}"""
import os, math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

CIRCLED = 19        # the circled date on the calendar (feeds a lock code) -- also in LAYOUT_V8.md


def _font(size, bold=True):
    for p in ('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf' if bold else '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',
              '/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf'):
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def _noise(w, h, seed, amp):
    r = np.random.default_rng(seed)
    return r.normal(0, amp, (h, w, 1)).astype(np.float32)


def _person(d, x, y, s, shirt, skin=(150, 105, 78), hair=(25, 20, 18), turned=False, sari=False):
    """simple standing figure, feet at y, height s px"""
    hw = s * 0.11
    # legs / dress
    if sari:
        d.polygon([(x - s * .13, y), (x + s * .13, y), (x + s * .10, y - s * .55), (x - s * .10, y - s * .55)], fill=shirt)
    else:
        d.rectangle([x - s * .08, y - s * .45, x - s * .01, y], fill=(40, 40, 52))
        d.rectangle([x + s * .01, y - s * .45, x + s * .08, y], fill=(40, 40, 52))
    d.rounded_rectangle([x - s * .12, y - s * .80, x + s * .12, y - s * .42], radius=int(s * .04), fill=shirt)
    d.rectangle([x - s * .015, y - s * .84, x + s * .015, y - s * .79], fill=skin)
    cy = y - s * .90
    if turned:
        d.ellipse([x - hw, cy - hw * 1.15, x + hw, cy + hw * 1.15], fill=hair)
    else:
        d.ellipse([x - hw, cy - hw * 1.15, x + hw, cy + hw * 1.15], fill=skin)
        d.chord([x - hw, cy - hw * 1.2, x + hw, cy + hw * .3], 180, 360, fill=hair)
        d.point([(x - hw * .35, cy - hw * .05), (x + hw * .35, cy - hw * .05)], fill=(20, 15, 12))


def family_photo(midnight=False, W=640, H=448):
    im = Image.new('RGB', (W, H), (120, 135, 150))
    d = ImageDraw.Draw(im)
    # sky + the house (Karanj Wadi front, lime walls, tiled roof, veranda)
    for yy in range(H // 2):
        t = yy / (H / 2)
        d.line([(0, yy), (W, yy)], fill=(int(150 + 40 * t), int(165 + 30 * t), int(180 + 15 * t)))
    d.polygon([(70, 130), (570, 130), (520, 60), (120, 60)], fill=(130, 70, 52))           # upper roof
    d.rectangle([110, 125, 530, 190], fill=(214, 205, 180))                                # upper storey
    for x in (150, 250, 390, 490):
        d.rectangle([x - 18, 140, x + 18, 178], fill=(60, 66, 70))
    d.polygon([(40, 205), (600, 205), (560, 180), (80, 180)], fill=(140, 76, 56))           # veranda roof
    d.rectangle([60, 200, 580, 330], fill=(206, 196, 170))                                 # ground floor
    d.rectangle([292, 228, 348, 330], fill=(84, 54, 36))                                   # front door
    for x in (160, 480):
        d.rectangle([x - 40, 240, x + 40, 300], fill=(64, 70, 72))
    for x in (90, 210, 430, 550):
        d.rectangle([x - 7, 205, x + 7, 330], fill=(226, 218, 196))
    d.rectangle([0, 330, W, H], fill=(110, 96, 72))                                        # yard
    d.rectangle([40, 300, 600, 312], fill=(140, 130, 110))
    # the family: front row (5), back row (4); one back-row figure, face turned away, blurred
    # the puzzle count: evening print = exactly 7 people (3 back row, one of them turned away + blurred; 4 front row),
    # midnight print = the same 7 + an 8th: a pale woman standing much closer to the camera at the right.
    front = [(170, (180, 60, 50), True), (262, (40, 90, 150), False), (354, (200, 160, 60), True), (446, (60, 120, 70), False)]
    back = [(216, (90, 90, 120), False), (308, (170, 120, 70), True)]
    for x, c, sari in back:
        _person(d, x, 352, 170, c, sari=sari)
    turned = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    _person(ImageDraw.Draw(turned), 400, 352, 170, (120, 110, 100), turned=True)
    im.paste(turned.filter(ImageFilter.GaussianBlur(2.4)), (0, 0), turned.filter(ImageFilter.GaussianBlur(2.4)))
    for x, c, sari in front:
        _person(d, x, 395, 190, c, sari=sari)
    if midnight:
        layer = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        _person(ImageDraw.Draw(layer), 548, 436, 250, (222, 220, 212), skin=(205, 200, 194), hair=(16, 14, 13), turned=True, sari=True)
        layer = layer.filter(ImageFilter.GaussianBlur(1.8))
        im.paste(layer, (0, 0), layer)
    a = np.asarray(im).astype(np.float32) / 255
    # faded 2010s print: warm cast, lifted blacks, vignette, grain
    a = a * np.array([1.02, 0.96, 0.86]) * 0.85 + 0.08
    yy, xx = np.mgrid[0:H, 0:W]
    v = 1 - 0.35 * (((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2)
    a = a * v[..., None] + _noise(W, H, 5, 0.025)
    a = np.clip(a, 0, 1)
    # white print border
    out = np.ones((H + 40, W + 40, 3), np.float32) * np.array([0.86, 0.84, 0.78])
    out[20:20 + H, 20:20 + W] = a
    return Image.fromarray((out * 255).astype(np.uint8))


def calendar(W=384, H=576):
    im = Image.new('RGB', (W, H), (238, 232, 218))
    d = ImageDraw.Draw(im)
    # picture on the top half: a deity-ish / landscape print (abstract warm shapes)
    d.rectangle([16, 16, W - 16, H * .45], fill=(200, 120, 50))
    d.ellipse([W * .30, H * .06, W * .70, H * .33], fill=(240, 190, 80))
    d.rectangle([16, H * .34, W - 16, H * .45], fill=(70, 110, 60))
    d.text((W / 2, H * .41), 'SHREE GANESH TRADERS', fill=(250, 240, 210), font=_font(20), anchor='mm')
    d.text((W / 2, H * .50), 'MAY  2016', fill=(150, 20, 20), font=_font(36), anchor='mm')
    days = ['S', 'M', 'T', 'W', 'T', 'F', 'S']
    x0, y0, cw, ch = 24, H * .56, (W - 48) / 7, (H * .40) / 6.2
    for i, n in enumerate(days):
        d.text((x0 + cw * (i + .5), y0), n, fill=(150, 20, 20) if i == 0 else (40, 40, 40), font=_font(18), anchor='mm')
    # May 1 2016 was a Sunday
    for day in range(1, 32):
        k = day - 1
        r, c = k // 7, k % 7
        cx, cy = x0 + cw * (c + .5), y0 + ch * (r + 1)
        d.text((cx, cy), str(day), fill=(150, 20, 20) if c == 0 else (30, 30, 30), font=_font(20), anchor='mm')
        if day == CIRCLED:
            d.ellipse([cx - 19, cy - 17, cx + 19, cy + 17], outline=(20, 40, 160), width=4)
    a = np.asarray(im).astype(np.float32) / 255 * 0.9 + _noise(W, H, 9, 0.02)
    return Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8))


def poster(kind, W=384, H=544):
    im = Image.new('RGB', (W, H), (20, 20, 24))
    d = ImageDraw.Draw(im)
    if kind == 'car':
        for yy in range(H):
            t = yy / H
            d.line([(0, yy), (W, yy)], fill=(int(20 + 60 * t), int(30 + 20 * t), int(60 + 30 * (1 - t))))
        d.polygon([(40, 360), (90, 300), (290, 290), (350, 340), (350, 380), (40, 385)], fill=(190, 25, 25))
        d.polygon([(110, 300), (150, 260), (250, 258), (285, 292)], fill=(40, 50, 70))
        for x in (100, 290):
            d.ellipse([x - 32, 350, x + 32, 414], fill=(15, 15, 15)); d.ellipse([x - 14, 368, x + 14, 396], fill=(150, 150, 150))
        d.text((W / 2, 80), 'SPEED', fill=(250, 220, 40), font=_font(64), anchor='mm')
        d.text((W / 2, 470), 'TURBO GT', fill=(240, 240, 240), font=_font(34), anchor='mm')
    elif kind == 'cricket':
        im.paste((24, 70, 140), [0, 0, W, H])
        d.ellipse([110, 70, 270, 230], fill=(170, 120, 90))
        d.rectangle([90, 230, 290, 470], fill=(40, 90, 200))
        d.polygon([(250, 260), (340, 120), (355, 128), (268, 270)], fill=(220, 200, 150))
        d.text((W / 2, 505), 'CHAMPIONS 2011', fill=(255, 210, 40), font=_font(30), anchor='mm')
    else:   # film
        im.paste((10, 8, 8), [0, 0, W, H])
        d.ellipse([60, 120, 320, 380], fill=(120, 20, 18))
        d.ellipse([110, 170, 270, 330], fill=(15, 10, 10))
        d.text((W / 2, 60), 'THE LAST', fill=(230, 230, 220), font=_font(40), anchor='mm')
        d.text((W / 2, 440), 'NIGHT', fill=(220, 40, 30), font=_font(70), anchor='mm')
        d.text((W / 2, 510), 'IN CINEMAS FRIDAY', fill=(180, 180, 170), font=_font(18), anchor='mm')
    a = np.asarray(im).astype(np.float32) / 255
    a = a * 0.8 + 0.05 + _noise(W, H, hash(kind) % 999, 0.02)
    # a fold line + curled faded corner
    a[:, W // 2 - 1:W // 2 + 1] *= 0.85
    return Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8))


def rain_glass(W=256, H=384, seed=3):
    """night window: blue-black outside, wet streaks and drops (drawn as an unlit image)"""
    r = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    base = np.stack([0.030 + 0.03 * (1 - yy / H), 0.040 + 0.035 * (1 - yy / H), 0.060 + 0.05 * (1 - yy / H)], -1)
    # far tree-line silhouette
    tl = H * 0.62 + 18 * np.sin(xx / 23) + 9 * np.sin(xx / 7.3)
    base[yy > tl] *= 0.35
    a = base.copy()
    for _ in range(70):
        x = r.uniform(0, W); y0 = r.uniform(-H * .2, H); L = r.uniform(30, 160); w = r.uniform(0.8, 2.2)
        m = (np.abs(xx - x - 3 * np.sin(yy / 17 + x)) < w) & (yy > y0) & (yy < y0 + L)
        a[m] += np.array([0.05, 0.06, 0.075]) * r.uniform(0.6, 1.4)
    for _ in range(260):
        x, y, rr = r.uniform(0, W), r.uniform(0, H), r.uniform(0.8, 2.6)
        m = (xx - x) ** 2 + (yy - y) ** 2 < rr * rr
        a[m] = a[m] * 0.7 + np.array([0.09, 0.11, 0.14])
    a = np.clip(a, 0, 1)
    return Image.fromarray((a * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.6))


def tv_static(W=256, H=192, seed=1):
    r = np.random.default_rng(seed)
    n = r.uniform(0, 1, (H, W)).astype(np.float32)
    n = np.repeat(n[:, ::2], 2, 1)[:, :W] * 0.85 + 0.1 * (np.sin(np.arange(H) / 2.0)[:, None] > 0.7)
    return Image.fromarray((np.clip(n, 0, 1) * 255).astype(np.uint8)).convert('RGB')


def tv_off(W=128, H=96):
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    v = 0.045 + 0.05 * np.exp(-(((xx - W * .35) / (W * .35)) ** 2 + ((yy - H * .3) / (H * .3)) ** 2))
    a = np.stack([v * 0.9, v, v * 1.05], -1)
    return Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8))


def save_all(out_dir):
    os.makedirs(out_dir, exist_ok=True)
    jobs = {
        'v8_family_photo_day': lambda: family_photo(False),
        'v8_family_photo_night': lambda: family_photo(True),
        'v8_calendar': calendar,
        'v8_poster_car': lambda: poster('car'),
        'v8_poster_cricket': lambda: poster('cricket'),
        'v8_poster_film': lambda: poster('film'),
        'v8_rain_glass': rain_glass,
        'v8_rain_glass2': lambda: rain_glass(seed=8),
        'v8_tv_static': tv_static,
        'v8_tv_off': tv_off,
    }
    paths = {}
    for k, f in jobs.items():
        p = os.path.join(out_dir, k + '.png')
        f().save(p)
        paths[k] = p
    return paths


if __name__ == '__main__':
    import sys
    print(save_all(sys.argv[1] if len(sys.argv) > 1 else '/tmp/v8art'))
