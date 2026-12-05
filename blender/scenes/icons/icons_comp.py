"""Grade + composite the raw icon renders (blender/out/icons/raw) into the app-icon candidates and the review sheet.
-> blender/out/icons/icon_<N>.png (1024 master), icon_<N>_512.png (Play store), sizes/icon_<N>_<px>.png (48..192 launcher),
   ICONS_sheet.png. Plain python (PIL + numpy): python scenes/icons/icons_comp.py"""
import os
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, '..', '..', 'out', 'icons')
RAW = os.path.join(ROOT, 'raw')
SIZES = os.path.join(ROOT, 'sizes')
os.makedirs(SIZES, exist_ok=True)
N = 1024
FONT = '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
FONTB = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'


def font(sz, bold=False):
    try:
        return ImageFont.truetype(FONTB if bold else FONT, sz)
    except Exception:
        return ImageFont.load_default()


def load(name, bg=(0, 0, 0)):
    im = Image.open(os.path.join(RAW, name)).convert('RGBA')
    if im.size != (N, N):
        im = im.resize((N, N), Image.LANCZOS)
    b = Image.new('RGBA', im.size, bg + (255,))
    b.alpha_composite(im)
    return np.asarray(b.convert('RGB')).astype(np.float32) / 255


def to_img(a):
    return Image.fromarray((np.clip(a, 0, 1) * 255 + .5).astype(np.uint8))


def zoom(a, k, cx=.5, cy=.5):
    """crop-zoom by k about (cx, cy) (fractions)"""
    im = to_img(a)
    w = N / k
    x0, y0 = min(max(cx * N - w / 2, 0), N - w), min(max(cy * N - w / 2, 0), N - w)
    return np.asarray(im.resize((N, N), Image.LANCZOS, box=(x0, y0, x0 + w, y0 + w))).astype(np.float32) / 255


YY, XX = np.mgrid[0:N, 0:N] / N
R = np.hypot(XX - .5, YY - .5)


def vignette(a, inner=.30, outer=.62, floor=.0):
    v = np.clip((R - inner) / (outer - inner), 0, 1)
    v = v * v * (3 - 2 * v)
    return a * (1 - (1 - floor) * v)[..., None]


def levels(a, black=0.0, white=1.0, gamma=1.0):
    return np.clip((a - black) / (white - black), 0, 1) ** gamma


def s_curve(a, k=.6):
    return a + k * a * (1 - a) * (a - .5) * 2


def cold(a, amt=.5, keep_accent=None):
    """push towards the cold blue-black palette (luma-mapped tint); keep_accent: mask of pixels to leave alone"""
    l = (a * [.3, .59, .11]).sum(-1, keepdims=True)
    tint = l * np.array([.80, .93, 1.12])
    out = a * (1 - amt) + tint * amt
    if keep_accent is not None:
        out = out * (1 - keep_accent[..., None]) + a * keep_accent[..., None]
    return out


def accent_mask(a, hue='red'):
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    if hue == 'red':
        m = np.clip((r - np.maximum(g, b)) * 4, 0, 1)
    else:   # warm
        m = np.clip((r - b) * 3, 0, 1)
    return m


def glow(a, thresh=.6, radius=18, amt=.6):
    im = to_img(np.clip(a - thresh, 0, 1) / (1 - thresh))
    bl = np.asarray(im.filter(ImageFilter.GaussianBlur(radius))).astype(np.float32) / 255
    return a + bl * amt


def sharpen(a, r=2, pct=60):
    return np.asarray(to_img(a).filter(ImageFilter.UnsharpMask(r, pct, 2))).astype(np.float32) / 255


def grain(a, amt=.012, seed=1):
    rng = np.random.default_rng(seed)
    return a + rng.normal(0, amt, a.shape[:2])[..., None]


# ------------------------------------------------------------------ the six

def icon1():
    """her face, extreme close-up"""
    a = load('c1.png')
    a = zoom(a, 1.12, .5, .47)
    a = levels(a, .02, .85, .95)
    a = s_curve(a, .5)
    a = cold(a, .55)
    a = glow(a, .75, 10, .35)
    return vignette(a, .30, .60)


def icon2():
    """the door ajar: a thin warm crack, her face in the gap"""
    a = load('c2.png')
    a = zoom(a, 1.05, .5, .5)
    m = accent_mask(a, 'warm')
    a = levels(a, .015, .80, .9)
    a = cold(a, .5, keep_accent=m)
    a = glow(a, .45, 26, .9)
    return vignette(a, .34, .66)


def icon3():
    """upside down, hanging into frame from the top"""
    a = load('c3.png')
    a = zoom(a, 1.25, .54, .45)
    m = accent_mask(a, 'red')
    a = levels(a, .015, .78, .9)
    a = s_curve(a, .4)
    a = cold(a, .5, keep_accent=m)
    a = glow(a, .7, 12, .3)
    return vignette(a, .32, .64)


def icon4():
    """the torch cone down the black hallway, her pale figure in it"""
    a = load('c4.png')
    a = zoom(a, 1.0, .5, .5)
    m = accent_mask(a, 'warm')
    a = levels(a, .03, .85, 1.1)
    a = s_curve(a, .5)
    a = cold(a, .35, keep_accent=m * .7)
    a = glow(a, .6, 30, .45)
    return vignette(a, .36, .70)


def icon5():
    """old brass keyhole; her hollow eye fills it from the other side"""
    plate = Image.open(os.path.join(RAW, 'c5_plate.png')).convert('RGBA').resize((N, N), Image.LANCZOS)
    eye = load('c5_eye.png')
    eye = levels(eye, .01, .7, .85)
    eye = cold(eye, .6)
    # the eye render scaled to sit behind the hole (the hole occupies the centre)
    al = np.asarray(plate)[..., 3]
    ys, xs = np.nonzero(al < 128)
    cx, cy = xs.mean() / N, (ys.min() + (ys.max() - ys.min()) * .33) / N
    e_im = to_img(eye).resize((int(N * .80), int(N * .80)), Image.LANCZOS)
    back = Image.new('RGB', (N, N), (0, 0, 0))
    back.paste(e_im, (int(cx * N - e_im.width / 2), int(cy * N - e_im.height / 2)))
    b = np.asarray(back).astype(np.float32) / 255
    # light falls off away from the hole: the eye only exists inside it
    p = np.asarray(plate).astype(np.float32) / 255
    out = b * (1 - p[..., 3:]) + p[..., :3] * p[..., 3:]
    m = np.clip(p[..., 3] * 1.0, 0, 1)
    out_p = out
    out_p = levels(out_p, .02, .9, 1.0)
    pl = p[..., :3] * p[..., 3:]
    lum = (pl * [.3, .59, .11]).sum(-1)
    warm = np.clip(lum * 1.4, 0, 1)
    out_p = out_p * (1 - m[..., None]) + (levels(pl, .02, .9, 1.15) * np.array([1.0, .82, .58]) * 1.05)[..., :] * m[..., None]
    out_p = glow(out_p, .6, 14, .35)
    return vignette(out_p, .30, .62)


def icon6():
    """a pale long-fingered hand curling round the door edge; deep-red room in the gap"""
    a = load('c6.png')
    a = zoom(a, 1.2, .62, .45)
    m = accent_mask(a, 'red')
    a = levels(a, .01, .82, .95)
    a = s_curve(a, .4)
    a = cold(a, .5, keep_accent=m)
    a = glow(a, .65, 12, .3)
    return vignette(a, .34, .66)


ICONS = [icon1, icon2, icon3, icon4, icon5, icon6]
WHY = [
    'Her face fills the circle: two black hollows + the screaming mouth = an instant face at any size, two pinpoint glints catch the eye.',
    'Pure black door with one hair-thin warm crack: a single bright vertical line is the strongest silhouette at 48 px; her face sits in it.',
    'Upside-down pale face hanging from the top, hair streaming up, deep-red underlight: wrong-way-up reads as uncanny at a glance.',
    'Warm torch cone cutting a black corridor with her white figure at its end: one bright shape, one accent, tells the game in one look.',
    'Bold brass keyhole on black, the cold hollow eye filling the hole: an iconic silhouette (keyhole) + the eye as the focal point.',
    'A pale long-fingered hand coming round the door edge from deep red darkness: gesture + red accent read even when the details blur.',
]


# ------------------------------------------------------------------ masks, sizes, sheet

def circle_mask(sz):
    m = Image.new('L', (sz * 4, sz * 4), 0)
    ImageDraw.Draw(m).ellipse((0, 0, sz * 4 - 1, sz * 4 - 1), fill=255)
    return m.resize((sz, sz), Image.LANCZOS)


def squircle_mask(sz, n=5.0):
    s = sz * 4
    y, x = np.mgrid[0:s, 0:s] / (s - 1) * 2 - 1
    m = (np.abs(x) ** n + np.abs(y) ** n) <= 1
    return Image.fromarray((m * 255).astype(np.uint8)).resize((sz, sz), Image.LANCZOS)


def masked(im, mask, bg):
    out = Image.new('RGBA', im.size, bg + (0,))
    out.paste(im, (0, 0), mask)
    return out


def home_screen(icon, dark=True, W=520, H=230):
    """a mock launcher row: our icon (circle mask) among plain-colour generic icons, on a wallpaper"""
    wall = Image.new('RGB', (W, H))
    g = np.linspace(0, 1, H)[:, None, None]
    if dark:
        c0, c1 = np.array([18, 22, 38]), np.array([40, 30, 60])
    else:
        c0, c1 = np.array([200, 214, 232]), np.array([238, 226, 210])
    arr = (c0 * (1 - g) + c1 * g) * np.ones((1, W, 1))
    wall = Image.fromarray(arr.astype(np.uint8))
    d = ImageDraw.Draw(wall)
    sz = 96
    names = [('Messages', (66, 133, 244)), ('Camera', (90, 90, 96)), ('THE ROOM', None), ('Music', (234, 67, 53)), ('Maps', (52, 168, 83))]
    gap = (W - len(names) * sz) / (len(names) + 1)
    f = font(14)
    for i, (nm, col) in enumerate(names):
        x = int(gap + i * (sz + gap))
        y = 40
        if col is None:
            ic = icon.resize((sz, sz), Image.LANCZOS)
            wall.paste(ic, (x, y), circle_mask(sz))
        else:
            gi = Image.new('RGB', (sz, sz), col)
            dd = ImageDraw.Draw(gi)
            dd.rounded_rectangle((sz * .3, sz * .3, sz * .7, sz * .7), radius=8, outline=(255, 255, 255), width=5)
            wall.paste(gi, (x, y), circle_mask(sz))
        tw = d.textlength(nm, font=f)
        d.text((x + sz / 2 - tw / 2, y + sz + 10), nm, font=f, fill=(240, 240, 240) if dark else (30, 30, 34))
    return wall


def main():
    finals = []
    for i, fn in enumerate(ICONS, 1):
        a = fn()
        a = sharpen(grain(a, .008, i), 2, 40)
        im = to_img(a)
        im.save(os.path.join(ROOT, f'icon_{i}.png'))
        im.resize((512, 512), Image.LANCZOS).save(os.path.join(ROOT, f'icon_{i}_512.png'))
        for px in (48, 72, 96, 144, 192):
            im.resize((px, px), Image.LANCZOS).save(os.path.join(SIZES, f'icon_{i}_{px}.png'))
        finals.append(im)
        print('icon', i, flush=True)
    # sheet: one row per icon
    RW, RH = 512 + 3 * 210 + 2 * 540 + 120, 560
    sheet = Image.new('RGB', (RW, RH * 6 + 70), (14, 14, 18))
    d = ImageDraw.Draw(sheet)
    d.text((20, 18), 'The Room I Never Should Have Entered - app icon candidates (OJ Games).  512 | circle 192 | squircle 192 | 48 px x3 '
                     '(nearest) | home screen, dark + light wallpaper', font=font(22, True), fill=(230, 230, 236))
    for i, im in enumerate(finals):
        y0 = 70 + i * RH
        x = 20
        d.text((x, y0 + 4), f'#{i + 1}', font=font(30, True), fill=(250, 200, 120))
        sheet.paste(im.resize((512, 512), Image.LANCZOS), (x + 50, y0 + 20))
        # guide: the 66% safe circle (thin) on the 512 view
        d.ellipse((x + 50 + 87, y0 + 20 + 87, x + 50 + 512 - 87, y0 + 20 + 512 - 87), outline=(80, 200, 255), width=1)
        x += 50 + 512 + 30
        c = im.resize((192, 192), Image.LANCZOS)
        sheet.paste(c, (x, y0 + 40), circle_mask(192))
        d.text((x, y0 + 240), 'circle', font=font(16), fill=(170, 170, 180))
        sheet.paste(c, (x, y0 + 290), squircle_mask(192))
        d.text((x, y0 + 490), 'squircle', font=font(16), fill=(170, 170, 180))
        x += 220
        s48 = im.resize((48, 48), Image.LANCZOS)
        sheet.paste(s48.resize((144, 144), Image.NEAREST), (x, y0 + 40))
        d.text((x, y0 + 190), '48 px x3', font=font(16), fill=(170, 170, 180))
        sheet.paste(s48, (x, y0 + 240), circle_mask(48))
        d.text((x + 56, y0 + 254), '48 px 1:1', font=font(14), fill=(170, 170, 180))
        x += 180
        sheet.paste(home_screen(im, True), (x, y0 + 30))
        sheet.paste(home_screen(im, False), (x, y0 + 290))
        x += 540
        # why-it-works line
        txt = WHY[i]
        d.text((x - 540, y0 + 525), txt, font=font(15), fill=(200, 200, 210))
    sheet.save(os.path.join(ROOT, 'ICONS_sheet.png'))
    print('sheet', sheet.size)


if __name__ == '__main__':
    main()
