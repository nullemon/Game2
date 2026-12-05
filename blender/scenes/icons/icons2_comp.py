"""App icons round 2: illustrated / poster finish on top of the raw light passes from icons2_render.py.
Bold saturated colour, tight crops, coloured rim light, posterised (cel) shading, ink outline, glow, grain, vignette,
thin coloured border. Key elements stay inside the centred 66% circle; each is checked at 48 px on the sheet.
-> blender/out/icons/v2/icon_<N>.png (1024), icon_<N>_512.png, sizes/icon_<N>_<px>.png, ICONS_sheet.png, grid.png,
   home_screen.png.   Run: python scenes/icons/icons2_comp.py"""
import os, math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, '..', '..', 'out', 'icons', 'v2')
RAW = os.path.join(ROOT, 'raw')
SIZES = os.path.join(ROOT, 'sizes')
os.makedirs(SIZES, exist_ok=True)
N = 1024
FONT = '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
FONTB = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
YY, XX = np.mgrid[0:N, 0:N] / N
R = np.hypot(XX - .5, YY - .5)


def font(sz, bold=False):
    try:
        return ImageFont.truetype(FONTB if bold else FONT, sz)
    except Exception:
        return ImageFont.load_default()


def C(h):
    h = h.lstrip('#')
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], np.float32) / 255


# ------------------------------------------------------------------ pass loading / transforms

def P(shot, name):
    im = Image.open(os.path.join(RAW, f'{shot}_{name}.png')).convert('RGBA')
    if im.size != (N, N):
        im = im.resize((N, N), Image.LANCZOS)
    return np.asarray(im).astype(np.float32) / 255


def xform(a, k=1.0, cx=.5, cy=.5, tx=.5, ty=.5, rot=0.0, flip=False):
    """scale by k about source point (cx, cy) and put it at (tx, ty) of the output; rot in degrees; RGBA float"""
    im = Image.fromarray((np.clip(a, 0, 1) * 255 + .5).astype(np.uint8), 'RGBA')
    if flip:
        im = im.transpose(Image.FLIP_LEFT_RIGHT)
        cx = 1 - cx
    # inverse affine: out (x, y) -> src
    th = math.radians(rot)
    c, s = math.cos(th) / k, math.sin(th) / k
    ox, oy = tx * N, ty * N
    sx, sy = cx * N, cy * N
    # src = S + M (out - O),   M = [[c, s], [-s, c]]
    coeffs = (c, s, sx - c * ox - s * oy, -s, c, sy + s * ox - c * oy)
    im = im.transform((N, N), Image.AFFINE, coeffs, resample=Image.BICUBIC)
    return np.asarray(im).astype(np.float32) / 255


def lum(p):
    return p[..., :3].mean(-1) * p[..., 3]


def blur(x, r):
    if x.ndim == 2:
        im = Image.fromarray((np.clip(x, 0, 1) * 65535).astype(np.uint16).astype(np.int32), 'I')
        return np.asarray(Image.fromarray(np.clip(x * 255, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(r))).astype(np.float32) / 255
    return np.stack([blur(x[..., i], r) for i in range(x.shape[-1])], -1)


def blurf(x, r):
    """float blur (keeps values > 1) via scaled 8-bit, 2 ranges"""
    m = max(float(x.max()), 1e-6)
    return blur(x / m, r) * m


def smooth(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


def poster(x, n=4, soft=.06):
    """posterise a 0..1 map into n bands with slightly soft (anti-aliased) steps"""
    y = x * n
    f = np.floor(y)
    fr = y - f
    return np.clip((f + smooth(1 - soft * n, 1, fr)) / n, 0, 1)


def edges(x, thr=.08):
    """ink lines from a luminance/alpha map (Sobel magnitude)"""
    gx = np.zeros_like(x); gy = np.zeros_like(x)
    gx[:, 1:-1] = x[:, 2:] - x[:, :-2]
    gy[1:-1] = x[2:] - x[:-2]
    g = np.hypot(gx, gy)
    return smooth(thr, thr * 2.5, g)


def dilate(m, r):
    im = Image.fromarray((np.clip(m, 0, 1) * 255).astype(np.uint8))
    return np.asarray(im.filter(ImageFilter.MaxFilter(r * 2 + 1))).astype(np.float32) / 255


def over(bg, rgb, a):
    return bg * (1 - a[..., None]) + rgb * a[..., None]


def radial(c0, c1, cx=.5, cy=.5, r0=0.0, r1=.72, c2=None):
    d = np.hypot(XX - cx, YY - cy)
    t = smooth(r0, r1, d)[..., None]
    out = c0 * (1 - t) + c1 * t
    return out


def linear(c0, c1, y0=0., y1=1.):
    t = np.clip((YY - y0) / (y1 - y0), 0, 1)[..., None]
    return c0 * (1 - t) + c1 * t


def vignette(a, inner=.38, outer=.75, amt=.75):
    v = smooth(inner, outer, R)
    return a * (1 - amt * v)[..., None]


def grain(a, amt=.03, seed=1):
    rng = np.random.default_rng(seed)
    g = rng.normal(0, 1, (N // 2, N // 2)).astype(np.float32)
    g = np.asarray(Image.fromarray(((g * .25 + .5) * 255).clip(0, 255).astype(np.uint8)).resize((N, N), Image.BILINEAR)).astype(np.float32) / 255 - .5
    return a + g[..., None] * amt * 2


def glow(a, thresh=.7, radius=24, amt=.8):
    l = a.max(-1)
    b = a * smooth(thresh, 1.0, l)[..., None]
    return a + blurf(b, radius) * amt + blurf(b, radius * 3) * amt * .5


def sharpen(a, r=2, pct=70):
    im = Image.fromarray((np.clip(a, 0, 1) * 255 + .5).astype(np.uint8))
    return np.asarray(im.filter(ImageFilter.UnsharpMask(r, pct, 2))).astype(np.float32) / 255


def border(a, col, w=14, inset=0, r=0):
    """thin coloured frame on the square (store/launcher masks crop to the circle: this is for the square/squircle look)"""
    im = Image.fromarray((np.clip(a, 0, 1) * 255 + .5).astype(np.uint8))
    d = ImageDraw.Draw(im)
    c = tuple(int(v * 255) for v in col)
    d.rounded_rectangle((inset, inset, N - 1 - inset, N - 1 - inset), radius=r, outline=c, width=w)
    return np.asarray(im).astype(np.float32) / 255


def to_img(a):
    return Image.fromarray((np.clip(a, 0, 1) * 255 + .5).astype(np.uint8))


# ------------------------------------------------------------------ painted hair (2D strands, supersampled)

def bez(p0, p1, p2, p3, n=40):
    t = np.linspace(0, 1, n)[:, None]
    return (1 - t) ** 3 * p0 + 3 * (1 - t) ** 2 * t * p1 + 3 * (1 - t) * t * t * p2 + t ** 3 * p3


def hair_layer(strands, seed=3, ss=2, sheen=(.30, .34, .42), base=(.012, .012, .016)):
    """strands: list of (p0, p1, p2, p3, w0, w1) in 0..1 coords. Returns (rgb, alpha) float arrays.
    Tapered wet black locks with a thin cold sheen line down one side."""
    S = N * ss
    a_im = Image.new('L', (S, S), 0)
    s_im = Image.new('L', (S, S), 0)
    da, ds = ImageDraw.Draw(a_im), ImageDraw.Draw(s_im)
    rng = np.random.default_rng(seed)
    for (p0, p1, p2, p3, w0, w1) in strands:
        pts = bez(*(np.array(p) for p in (p0, p1, p2, p3))) * S
        n = len(pts)
        tang = np.gradient(pts, axis=0)
        nr = np.stack([-tang[:, 1], tang[:, 0]], 1)
        nr /= np.linalg.norm(nr, axis=1, keepdims=True) + 1e-9
        w = np.linspace(w0, w1, n)[:, None] * S
        left, right = pts + nr * w / 2, pts - nr * w / 2
        poly = [tuple(p) for p in left] + [tuple(p) for p in right[::-1]]
        da.polygon(poly, fill=255)
        # sheen: a thin line offset toward one side, fading at the ends
        off = rng.uniform(-.25, .25)
        sl = pts + nr * w * off
        for i in range(n - 1):
            k = math.sin(math.pi * i / (n - 1)) ** 1.5
            ds.line([tuple(sl[i]), tuple(sl[i + 1])], fill=int(255 * k * rng.uniform(.5, 1)), width=max(1, int(w[i, 0] * .12)))
    a = np.asarray(a_im.resize((N, N), Image.LANCZOS)).astype(np.float32) / 255
    s = np.asarray(s_im.filter(ImageFilter.GaussianBlur(ss)).resize((N, N), Image.LANCZOS)).astype(np.float32) / 255
    rgb = np.array(base)[None, None] * (1 - s[..., None]) + np.array(sheen)[None, None] * s[..., None]
    return rgb, a * 1.0, s


def locks(cx, top, bottom, spread, n, seed, sway=.0, w=(.05, .006), part=.0, inward=.0):
    """long locks falling from a crown at (cx, top) down both sides to y=bottom; spread = half width at the bottom"""
    rng = np.random.default_rng(seed)
    out = []
    for i in range(n):
        side = -1 if i % 2 == 0 else 1
        u = rng.uniform(.25, 1)
        x0 = cx + side * (part + rng.uniform(0, .05))
        p0 = (x0, top + rng.uniform(-.02, .02))
        p1 = (x0 + side * spread * u * .9, top + (bottom - top) * .18)
        p2 = (cx + side * (spread * u - inward) + rng.uniform(-.03, .03) + sway, top + (bottom - top) * .6)
        p3 = (cx + side * (spread * u * .8 - inward * .5) + rng.uniform(-.06, .06) + sway * 1.5, bottom + rng.uniform(-.08, .08))
        out.append((p0, p1, p2, p3, w[0] * rng.uniform(.6, 1.3), w[1]))
    return out


# ------------------------------------------------------------------ the face shader (cel + rim)

def face(shot, k, cx, cy, tx, ty, skin, rims, under=None, key=1.0, bands=4, ink=.9, rot=0., flip=False, glint=None):
    """returns (rgb, alpha, eye_glint_mask): skin-toned posterised key + coloured rims (+ underlight), ink lines"""
    T = lambda nm: xform(P(shot, nm), k, cx, cy, tx, ty, rot, flip)
    pk = T('key')
    al = pk[..., 3]
    lk = lum(pk)
    # emissive eye shine is in every pass at full strength: isolate it from the key pass
    shine = smooth(.93, .99, pk[..., :3].min(-1)) * al
    lk_ = np.clip(lk * (1 - shine), 0, 1) ** .85
    tone = poster(np.clip(lk_ * key * 1.25, 0, 1), bands)
    rgb = skin[None, None] * (.10 + .95 * tone)[..., None]
    for nm, col, amt in rims:
        lr = lum(T(nm)) * (1 - shine)
        rgb = rgb + col[None, None] * poster(np.clip(lr * amt, 0, 1), 3)[..., None]
    if under is not None:
        col, amt = under
        lu = lum(T('under')) * (1 - shine)
        rgb = rgb * (1 - .55 * smooth(0, .3, lu))[..., None] + col[None, None] * poster(np.clip(lu * amt, 0, 1), 4)[..., None]
    # ink: silhouette + inner contours (features) from the key luminance
    e = np.clip(edges(blur(lk_, 1.2), .05) * .8 + edges(blur(al, 1), .25), 0, 1) * ink
    rgb = rgb * (1 - e[..., None])
    return rgb, al, shine


def eye_glints(img, shine, col, size=26, amt=1.4):
    """coloured pinpoint glints + halo where the eye shine is"""
    core = dilate(shine, 2)
    halo = blurf(core, size) * 6
    img = img + col[None, None] * np.clip(halo, 0, 1)[..., None] * amt * .6
    img = over(img, np.ones(3) * .95 + col * .05, np.clip(core * 1.2, 0, 1))
    return img


# ------------------------------------------------------------------ the six icons

def icon1():
    """(a) the scream: face fills the frame, red rim + red-glint black eyes, deep red -> black radial"""
    bg = radial(C('#d01622'), C('#120203'), .5, .45, .05, .62)
    k = 2.05
    rgb, al, sh = face('scream', k, .5, .45, .5, .48, C('#e6e9ee'), [('rimL', C('#ff2a18'), 3.0), ('rimR', C('#ff3a20'), 3.0)], key=1.05, bands=4)
    # outer red glow around the silhouette, then the face
    halo = blurf(dilate(al, 6), 22) * (1 - al)
    img = bg + C('#ff3020')[None, None] * halo[..., None] * .55
    img = over(img, rgb, al)
    hr, ha, _ = hair_layer(locks(.5, .06, 1.05, .40, 16, 11, w=(.075, .008), part=.02, inward=.05), seed=4, sheen=(.55, .12, .10))
    # locks frame the face but stay off the eyes/mouth: carve the centre
    keep = 1 - smooth(.20, .30, np.hypot((XX - .5) / 1.0, (YY - .52) / 1.6))
    img = over(img, hr, ha * keep)
    img = eye_glints(img, sh, C('#ff1a10'), 30, 1.6)
    img = glow(img, .85, 20, .5)
    img = vignette(img, .40, .74, .55)
    return border(img, C('#ff2a18'), 16)


def icon2():
    """(b) half her face peeking in from the right edge, one huge black eye with a glint; toxic green"""
    bg = radial(C('#9cff3c'), C('#062006'), .36, .50, .0, .70)
    k = 3.0
    rgb, al, sh = face('calm', k, .565, .37, .80, .50, C('#d9f2c9'), [('rimR', C('#7dff2a'), 3.2), ('rimL', C('#c8ff60'), 1.2)], key=.9, bands=3)
    al = al * smooth(.47, .52, XX)                      # only her (screen-) left eye half reads; the rest is off-frame
    shadow = blurf(al, 40) * .7
    img = bg * (1 - shadow[..., None])
    img = over(img, rgb, al)
    strands = []
    rng = np.random.default_rng(7)
    for i in range(12):
        x0 = .58 + rng.uniform(-.06, .2)
        strands.append(((x0, -.05), (x0 - .1, .25), (.52 + rng.uniform(-.1, .04), .6), (.50 + rng.uniform(-.12, .1), 1.08), .06 * rng.uniform(.6, 1.3), .006))
    hr, ha, _ = hair_layer(strands, seed=8, sheen=(.35, .6, .25))
    eye_keep = 1 - smooth(.09, .14, np.hypot(XX - .58, (YY - .40) * 1.3))
    img = over(img, hr, ha * eye_keep)
    img = eye_glints(img, sh, C('#b6ff5a'), 40, 1.8)
    img = glow(img, .85, 26, .45)
    img = vignette(img, .42, .78, .45)
    return border(img, C('#9cff3c'), 16)


def icon3():
    """(c) long hair framing her face, an orange diya underlight, painterly; violet night around it"""
    bg = radial(C('#3a1452'), C('#07020c'), .5, .40, .0, .72)
    bg = bg + C('#ff7a1a')[None, None] * (smooth(.45, 0, np.hypot(XX - .5, (YY - 1.0) * 1.4)) * .55)[..., None]
    k = 1.85
    rgb, al, sh = face('calm', k, .5, .40, .5, .44, C('#b9a8c8'), [('rimL', C('#8a5cff'), 1.6), ('rimR', C('#8a5cff'), 1.6)],
                       under=(C('#ffa040'), 3.4), key=.45, bands=5, ink=.75)
    img = over(bg, rgb, al)
    hr, ha, _ = hair_layer(locks(.5, .04, 1.08, .36, 22, 21, w=(.07, .01), part=.03, inward=.07), seed=5, sheen=(.75, .40, .14))
    keep = 1 - smooth(.17, .25, np.hypot((XX - .5) / 1.0, (YY - .47) / 1.55))
    img = over(img, hr, ha * keep)
    # the diya flame at the bottom centre (the underlight's source)
    fl = np.clip(1 - np.hypot((XX - .5) / .035, (YY - .86) / .075 + np.clip((YY - .86) / .075, -9, 0) * .0) * 1.0, 0, 1)
    flame = smooth(0, .5, fl)
    img = img + C('#ffb040')[None, None] * blurf(flame, 30)[..., None] * 1.4
    img = over(img, C('#fff2c0'), smooth(.2, .7, fl))
    lamp = (np.abs(XX - .5) < .09 - (YY - .925) * .6) & (YY > .925) & (YY < .965)
    img = over(img, C('#2a1206') + C('#ff8a30') * .35, lamp.astype(np.float32))
    img = sh_glint = eye_glints(img, sh, C('#ffb060'), 24, 1.2)
    # painterly: mode/median filter + posterised colour
    im = to_img(img).filter(ImageFilter.ModeFilter(7)).filter(ImageFilter.MedianFilter(3))
    img = np.asarray(im).astype(np.float32) / 255
    img = glow(img, .8, 22, .45)
    img = vignette(img, .42, .76, .5)
    return border(img, C('#ff8a2a'), 16)


def handprint(cx, cy, s, rot=-12, seed=2):
    """a smeared red handprint (palm + 5 fingers + drips), as an alpha map"""
    S = 2 * N
    im = Image.new('L', (S, S), 0)
    d = ImageDraw.Draw(im)
    th = math.radians(rot)
    def P_(x, y):
        X, Y = x * math.cos(th) - y * math.sin(th), x * math.sin(th) + y * math.cos(th)
        return ((cx + X * s) * S, (cy + Y * s) * S)
    def caps(x0, y0, x1, y1, w):
        n = 14
        for i in range(n + 1):
            t = i / n
            x, y = P_(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t)
            r = w * s * S / 2
            d.ellipse((x - r, y - r, x + r, y + r), fill=255)
    # palm
    for (x, y, r) in ((0, .05, .32), (-.1, .18, .26), (.1, .2, .26), (0, .3, .24)):
        X, Y = P_(x, y)
        rr = r * s * S
        d.ellipse((X - rr, Y - rr * 1.05, X + rr, Y + rr * 1.05), fill=255)
    for (x0, y0, x1, y1, w) in ((-.26, -.12, -.36, -.52, .14), (-.10, -.2, -.13, -.70, .15), (.06, -.2, .08, -.74, .15),
                                (.21, -.15, .29, -.62, .14), (.30, .12, .58, -.10, .15)):
        caps(x0, y0, x1, y1, w)
    rng = np.random.default_rng(seed)
    for x in (-.22, -.05, .1, .2):
        L = rng.uniform(.25, .7)
        caps(x, .4, x + rng.uniform(-.02, .02), .4 + L, .05)
        X, Y = P_(x, .4 + L)
        rr = .045 * s * S
        d.ellipse((X - rr, Y - rr, X + rr, Y + rr * 1.3), fill=255)
    im = im.filter(ImageFilter.GaussianBlur(3))
    a = np.asarray(im.resize((N, N), Image.LANCZOS)).astype(np.float32) / 255
    return smooth(.35, .6, a)


def icon4():
    """(d) graphic poster: the guest-room door ajar on sickly teal, a red handprint on it, her eye in the black gap"""
    bg = linear(C('#25d0c0'), C('#06302e'), 0, 1.0)
    bg = bg * (1 - .35 * smooth(.2, .7, R))[..., None]
    # door: a cream slab with two recessed panels, gap on its left edge
    x0, x1, y0, y1 = .38, .80, .12, 1.02
    gx0 = .25
    img = bg.copy()
    # black interior + frame
    fr = ((XX > gx0 - .04) & (XX < x1 + .04) & (YY > y0 - .04)).astype(np.float32)
    img = over(img, C('#1b1410'), fr)
    gap = ((XX > gx0) & (XX < x0) & (YY > y0)).astype(np.float32)
    img = over(img, C('#020203'), gap)
    # her eye in the gap
    rgb, al, sh = face('calm', 3.4, .565, .37, .315, .44, C('#cfe7e4'), [('rimR', C('#5cfff0'), 2.4)], key=.85, bands=3)
    m = gap * al * smooth(.0, .02, XX - gx0) * smooth(.0, .02, x0 - XX)
    img = over(img, rgb, m)
    door = ((XX > x0) & (XX < x1) & (YY > y0)).astype(np.float32)
    shade = .85 + .15 * smooth(x0, x1, XX)
    img = over(img, C('#efe2c4') * shade[..., None], door)
    for (py0, py1) in ((.20, .48), (.56, .98)):
        pan = ((XX > x0 + .06) & (XX < x1 - .06) & (YY > py0) & (YY < py1)).astype(np.float32)
        img = over(img, C('#d2c19c'), pan)
        e = edges(pan, .2)
        img = img * (1 - .6 * e[..., None])
    # knob
    kn = smooth(.022, .016, np.hypot(XX - (x0 + .05), YY - .58))
    img = over(img, C('#7a5a22'), kn)
    hp = handprint(.62, .40, .30, rot=-14)
    hp = hp * door
    img = over(img, C('#c4060c'), hp * .97)
    img = img + C('#ff2020')[None, None] * blurf(hp, 10)[..., None] * .12
    # ink: bold outline on every shape
    e = edges(blur(img.mean(-1), 1), .06)
    img = img * (1 - .85 * e[..., None])
    img = eye_glints(img, sh * m, C('#ff2020'), 22, 1.5)
    img = vignette(img, .45, .80, .35)
    return border(img, C('#25d0c0'), 16)


def icon5():
    """(e) her silhouette in the doorway, blood-red light behind her, high-contrast poster"""
    img = np.zeros((N, N, 3), np.float32) + C('#0a0203')
    dx0, dx1, dy0, dy1 = .32, .68, .14, .86
    door = ((XX > dx0) & (XX < dx1) & (YY > dy0) & (YY < dy1)).astype(np.float32)
    inner = radial(C('#ffe0b0'), C('#d0000a'), .5, .55, .0, .28)
    inner = inner * (1 - .35 * smooth(.25, .5, np.abs(YY - .5) * 1.2))[..., None]
    img = over(img, inner, door)
    # floor spill: a trapezoid of red light coming out of the door
    t = np.clip((YY - dy1) / (1 - dy1), 0, 1)
    spill = ((YY > dy1) & (np.abs(XX - .5) < (dx1 - dx0) / 2 + t * .28)).astype(np.float32) * (1 - t) ** 1.2
    img = img + C('#c0000a')[None, None] * spill[..., None] * .9
    fig = xform(P('figure', 'key'), 1.18, .5, .5, .5, .515)
    fa = fig[..., 3]
    back = lum(xform(P('figure', 'back'), 1.18, .5, .5, .5, .515))
    # her shadow on the floor (long, toward the viewer)
    sh_ = xform(np.dstack([np.zeros((N, N, 3)), fa]), 1.0, .5, .86, .5, .86)
    shadow = np.asarray(Image.fromarray((sh_[..., 3] * 255).astype(np.uint8)).transform((N, N), Image.AFFINE, (1, 0, 0, 0, -.6, .86 * N * 1.6), Image.BILINEAR)).astype(np.float32) / 255
    img = img * (1 - .85 * shadow[..., None] * (YY > dy1)[..., None])
    img = glow(img, .55, 40, .65)
    img = over(img, C('#030001'), fa)
    rim = poster(np.clip(back * 3.5, 0, 1), 3) * fa
    img = img + C('#ff3a20')[None, None] * rim[..., None]
    # two pale eye points
    for ex in (.488, .512):
        e = smooth(.006, .002, np.hypot(XX - ex, (YY - .275) * 1.6))
        img = over(img, C('#ffffff'), e)
        img = img + C('#ff4040')[None, None] * blurf(e, 8)[..., None] * 2
    # door frame
    fr = ((XX > dx0 - .035) & (XX < dx1 + .035) & (YY > dy0 - .035) & (YY < dy1)).astype(np.float32) * (1 - door)
    img = over(img, C('#160608'), fr)
    img = vignette(img, .42, .74, .6)
    return border(img, C('#e0101a'), 16)


def keyhole_mask(cx, cy, s):
    c = smooth(.0, .004, s * .34 - np.hypot(XX - cx, YY - (cy - s * .25)))
    w = s * .22 + (YY - cy) * .35
    slot = ((np.abs(XX - cx) < w) & (YY > cy - s * .25) & (YY < cy + s * .72)).astype(np.float32)
    return np.clip(c + blur(slot, 1), 0, 1)


def icon6():
    """(f) a glowing keyhole on a violet door; through it, her black eye with a red glint looking straight at you"""
    bg = radial(C('#7a1fa8'), C('#12031c'), .5, .45, .0, .75)
    # door wood grain (subtle vertical streaks)
    rng = np.random.default_rng(3)
    gr = np.asarray(Image.fromarray((rng.random((8, N)) * 255).astype(np.uint8)).resize((N, N), Image.BICUBIC)).astype(np.float32) / 255
    bg = bg * (.85 + .3 * gr[..., None])
    km = keyhole_mask(.5, .47, .62)
    rgb, al, sh = face('calm', 4.2, .5835, .37, .5, .36, C('#f4e6d8'), [('rimR', C('#ffcf40'), 2.4), ('rimL', C('#ffcf40'), 2.4)], key=1.1, bands=3)
    inside = C('#ffd040')[None, None] * (.25 + .75 * smooth(.35, 0, np.hypot(XX - .5, YY - .40)))[..., None]
    inside = over(inside, rgb, al)
    img = bg + C('#ffb020')[None, None] * blurf(km, 40)[..., None] * .9
    # brass escutcheon ring
    ring = dilate(km, 22) - km
    img = over(img, C('#c58a2a') * (.7 + .5 * (1 - YY))[..., None], ring)
    img = img * (1 - .9 * edges(blur(dilate(km, 22), 1), .2)[..., None])
    img = over(img, inside, km)
    img = img * (1 - .9 * edges(blur(km, 1), .2)[..., None])
    img = eye_glints(img, sh * km, C('#ff2020'), 26, 1.7)
    img = glow(img, .8, 26, .5)
    img = vignette(img, .40, .76, .6)
    return border(img, C('#ffc040'), 16)


ICONS = [icon1, icon2, icon3, icon4, icon5, icon6]
WHY = ['(a) scream: face fills the frame, red rim + red-glint black eyes, red -> black radial',
       '(b) half her face peeks in, one huge black eye with a glint, toxic green',
       '(c) hair-framed face lit from below by a diya flame, painterly orange on violet',
       '(d) poster: the door ajar on teal, a red handprint, her eye in the black gap',
       '(e) her silhouette in the doorway, blood-red light, red floor spill',
       '(f) a glowing keyhole on a violet door: her eye with a red glint looks back']


# ------------------------------------------------------------------ sheets

def circle_mask(sz):
    m = Image.new('L', (sz * 4, sz * 4), 0)
    ImageDraw.Draw(m).ellipse((0, 0, sz * 4 - 1, sz * 4 - 1), fill=255)
    return m.resize((sz, sz), Image.LANCZOS)


def squircle_mask(sz, n=5.0):
    s = sz * 4
    y, x = np.mgrid[0:s, 0:s] / (s - 1) * 2 - 1
    m = (np.abs(x) ** n + np.abs(y) ** n) <= 1
    return Image.fromarray((m * 255).astype(np.uint8)).resize((sz, sz), Image.LANCZOS)


GENERIC = [('Chat', (37, 211, 102), 'bubble'), ('Photos', (251, 188, 4), 'flower'), ('Video', (255, 0, 0), 'play'),
           ('Mail', (66, 133, 244), 'env'), ('Music', (30, 215, 96), 'notes'), ('Shop', (255, 153, 0), 'bag'),
           ('Social', (225, 48, 108), 'cam'), ('Maps', (52, 168, 83), 'pin'), ('Games', (124, 77, 255), 'pad'),
           ('Notes', (255, 213, 79), 'lines'), ('Weather', (3, 169, 244), 'sun'), ('Bank', (0, 150, 136), 'card')]


def generic_icon(sz, col, glyph):
    """a plain bright app icon: flat colour + a simple white glyph (no real brands)"""
    s = sz * 4
    im = Image.new('RGB', (s, s), col)
    d = ImageDraw.Draw(im)
    w = (255, 255, 255)
    c = s / 2
    L = s * .22
    if glyph == 'bubble':
        d.ellipse((c - L, c - L * .8, c + L, c + L * .8), fill=w); d.polygon([(c - L * .6, c + L * .5), (c - L, c + L * 1.1), (c - L * .1, c + L * .7)], fill=w)
    elif glyph == 'flower':
        for k in range(6):
            a = k * math.pi / 3
            d.ellipse((c + math.cos(a) * L * .55 - L * .45, c + math.sin(a) * L * .55 - L * .45, c + math.cos(a) * L * .55 + L * .45, c + math.sin(a) * L * .55 + L * .45), fill=w)
    elif glyph == 'play':
        d.rounded_rectangle((c - L * 1.2, c - L * .85, c + L * 1.2, c + L * .85), radius=L * .3, fill=w); d.polygon([(c - L * .35, c - L * .45), (c - L * .35, c + L * .45), (c + L * .5, c)], fill=col)
    elif glyph == 'env':
        d.rectangle((c - L * 1.1, c - L * .75, c + L * 1.1, c + L * .75), fill=w); d.line([(c - L * 1.1, c - L * .75), (c, c + L * .1), (c + L * 1.1, c - L * .75)], fill=col, width=int(s * .03))
    elif glyph == 'notes':
        d.ellipse((c - L, c + L * .2, c - L * .3, c + L * .8), fill=w); d.ellipse((c + L * .2, c, c + L * .9, c + L * .6), fill=w)
        d.rectangle((c - L * .42, c - L * .9, c - L * .3, c + L * .5), fill=w); d.rectangle((c + L * .78, c - L * 1.1, c + L * .9, c + L * .3), fill=w)
        d.polygon([(c - L * .42, c - L * .9), (c + L * .9, c - L * 1.1), (c + L * .9, c - L * .8), (c - L * .42, c - L * .6)], fill=w)
    elif glyph == 'bag':
        d.rounded_rectangle((c - L, c - L * .5, c + L, c + L), radius=L * .15, fill=w); d.arc((c - L * .5, c - L * 1.1, c + L * .5, c + L * .1), 180, 360, fill=w, width=int(s * .03))
    elif glyph == 'cam':
        d.rounded_rectangle((c - L, c - L, c + L, c + L), radius=L * .45, outline=w, width=int(s * .035)); d.ellipse((c - L * .45, c - L * .45, c + L * .45, c + L * .45), outline=w, width=int(s * .035))
    elif glyph == 'pin':
        d.ellipse((c - L * .7, c - L * 1.1, c + L * .7, c + L * .3), fill=w); d.polygon([(c - L * .6, c - L * .2), (c + L * .6, c - L * .2), (c, c + L * 1.1)], fill=w); d.ellipse((c - L * .25, c - L * .65, c + L * .25, c - L * .15), fill=col)
    elif glyph == 'pad':
        d.rounded_rectangle((c - L * 1.2, c - L * .6, c + L * 1.2, c + L * .6), radius=L * .5, fill=w); d.ellipse((c + L * .4, c - L * .2, c + L * .75, c + L * .15), fill=col)
        d.rectangle((c - L * .8, c - L * .07, c - L * .3, c + L * .07), fill=col); d.rectangle((c - L * .62, c - L * .25, c - L * .48, c + L * .25), fill=col)
    elif glyph == 'lines':
        d.rounded_rectangle((c - L * .9, c - L * 1.1, c + L * .9, c + L * 1.1), radius=L * .2, fill=w)
        for k in range(4):
            d.rectangle((c - L * .6, c - L * .7 + k * L * .45, c + L * .6, c - L * .6 + k * L * .45), fill=col)
    elif glyph == 'sun':
        d.ellipse((c - L * .55, c - L * .55, c + L * .55, c + L * .55), fill=w)
        for k in range(8):
            a = k * math.pi / 4
            d.line([(c + math.cos(a) * L * .8, c + math.sin(a) * L * .8), (c + math.cos(a) * L * 1.15, c + math.sin(a) * L * 1.15)], fill=w, width=int(s * .03))
    elif glyph == 'card':
        d.rounded_rectangle((c - L * 1.2, c - L * .75, c + L * 1.2, c + L * .75), radius=L * .15, fill=w); d.rectangle((c - L * 1.2, c - L * .4, c + L * 1.2, c - L * .15), fill=col)
    return im.resize((sz, sz), Image.LANCZOS)


def home_screen(finals, dark=True, sz=132):
    """a phone home screen: our six (circle-masked, as most launchers do) spread among twelve plain bright icons"""
    cols, rows = 6, 3
    gx, gy = 70, 92
    W, H = cols * sz + (cols + 1) * gx, rows * (sz + 40) + (rows + 1) * gy + 60
    g = np.linspace(0, 1, H)[:, None, None]
    c0, c1 = (np.array([24, 30, 58]), np.array([86, 40, 90])) if dark else (np.array([196, 214, 236]), np.array([246, 226, 206]))
    wall = Image.fromarray(((c0 * (1 - g) + c1 * g) * np.ones((1, W, 1))).astype(np.uint8))
    d = ImageDraw.Draw(wall)
    f = font(22)
    d.text((gx, 22), ('dark' if dark else 'light') + ' wallpaper: ours = the 6 icons labelled THE ROOM 1-6 (circle mask)', font=font(24, True), fill=(240, 240, 245) if dark else (20, 20, 26))
    order = []
    gi = iter(GENERIC)
    ours = iter(range(6))
    slots = [0, 1, 0, 0, 1, 0, 1, 0, 0, 1, 0, 1, 0, 0, 1, 0, 0, 1]      # 1 = ours
    for s_ in slots:
        order.append(('o', next(ours)) if s_ else ('g', next(gi)))
    for i, (kind, v) in enumerate(order):
        r_, c_ = divmod(i, cols)
        x, y = gx + c_ * (sz + gx), 60 + gy + r_ * (sz + 40 + gy)
        if kind == 'o':
            wall.paste(finals[v].resize((sz, sz), Image.LANCZOS), (x, y), circle_mask(sz))
            nm = f'THE ROOM {v + 1}'
        else:
            nm, col, gl = v
            wall.paste(generic_icon(sz, col, gl), (x, y), circle_mask(sz))
        tw = d.textlength(nm, font=f)
        d.text((x + sz / 2 - tw / 2, y + sz + 10), nm, font=f, fill=(245, 245, 245) if dark else (25, 25, 30))
    return wall


def main():
    finals = []
    for i, fn in enumerate(ICONS, 1):
        a = fn()
        a = sharpen(np.clip(grain(a, .022, i), 0, 1), 2, 50)
        im = to_img(a)
        im.save(os.path.join(ROOT, f'icon_{i}.png'))
        im.resize((512, 512), Image.LANCZOS).save(os.path.join(ROOT, f'icon_{i}_512.png'))
        for px in (48, 72, 96, 144, 192):
            im.resize((px, px), Image.LANCZOS).save(os.path.join(SIZES, f'icon_{i}_{px}.png'))
        finals.append(im)
        print('icon', i, flush=True)
    # simple 3 x 2 grid
    g = Image.new('RGB', (3 * 512 + 4 * 24, 2 * 512 + 3 * 24 + 40), (16, 16, 20))
    dg = ImageDraw.Draw(g)
    for i, im in enumerate(finals):
        r_, c_ = divmod(i, 3)
        x, y = 24 + c_ * 536, 40 + 24 + r_ * 536
        g.paste(im.resize((512, 512), Image.LANCZOS), (x, y))
        dg.text((x + 8, y - 30), WHY[i], font=font(16), fill=(220, 220, 228))
    g.save(os.path.join(ROOT, 'grid.png'))
    # review sheet: one row per icon
    RW, RH = 50 + 512 + 30 + 220 + 180 + 3 * 120 + 40, 560
    sheet = Image.new('RGB', (RW, RH * 6 + 70), (14, 14, 18))
    d = ImageDraw.Draw(sheet)
    d.text((20, 18), 'App icons v2: 512 (66% safe circle) | circle 192 | squircle 192 | 48 px x3 (nearest) | 48 / 72 / 96 px 1:1',
           font=font(22, True), fill=(230, 230, 236))
    for i, im in enumerate(finals):
        y0 = 70 + i * RH
        x = 20
        d.text((x, y0 + 4), f'#{i + 1}', font=font(30, True), fill=(250, 200, 120))
        sheet.paste(im.resize((512, 512), Image.LANCZOS), (x + 50, y0 + 20))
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
        x += 180
        xx = x
        for px in (48, 72, 96):
            sheet.paste(im.resize((px, px), Image.LANCZOS), (xx, y0 + 40), circle_mask(px))
            d.text((xx, y0 + 50 + px), f'{px}', font=font(14), fill=(170, 170, 180))
            xx += px + 24
        d.text((x - 400, y0 + 525), WHY[i], font=font(16), fill=(200, 200, 210))
    sheet.save(os.path.join(ROOT, 'ICONS_sheet.png'))
    hs_d, hs_l = home_screen(finals, True), home_screen(finals, False)
    hs = Image.new('RGB', (hs_d.width, hs_d.height * 2 + 20), (0, 0, 0))
    hs.paste(hs_d, (0, 0)); hs.paste(hs_l, (0, hs_d.height + 20))
    hs.save(os.path.join(ROOT, 'home_screen.png'))
    print('sheet', sheet.size, 'home', hs.size)


if __name__ == '__main__':
    import sys
    if len(sys.argv) > 1:          # quick: python icons2_comp.py 3  -> only icon 3 to icon_<n>.png
        for a_ in sys.argv[1:]:
            i = int(a_)
            to_img(np.clip(ICONS[i - 1](), 0, 1)).save(os.path.join(ROOT, f'icon_{i}.png'))
            print('icon', i)
    else:
        main()
