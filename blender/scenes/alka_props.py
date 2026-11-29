"""Aunt Alka's traces (HORROR_V7.md section 2): small separate, named, vertex-lit props for the foyer, hall and back room.
Outputs game/assets/baked/alka_props.glb (LIGHT) + alka_props_hd.glb (HD) + alka_props.json, and the letter overlays
game/assets/ui/letter_1..3.png.

Every prop is its own node (dyn = node name) with its origin at the pivot given in NODES below, in GAME coordinates
(the same as interior_foyer / interior_back). Lighting is baked to vertex colours ('vc') with the foyer's and the
back rooms' own light rigs, inside their real geometry (the baked interior glbs are loaded as occluders/bounce only).

Fonts: Caveat (OFL, game/packs/fonts) for the English handwriting, Kalam Devanagari (OFL, blender/assets_fonts)
for the Hindi header lines on the 3D pages.
"""
import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..')); import bl
import math, json
import numpy as np
import bpy
import mh
import mh_anim as A

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, '..', '..')
PREV = os.path.join(HERE, '..', 'out', 'previews')
UI = os.path.join(ROOT, 'game', 'assets', 'ui')
TEX = os.path.join(HERE, '..', 'out', 'tex_alka')
FONT_EN = os.path.join(ROOT, 'game', 'packs', 'fonts', 'pixelfork-fonts@0.1.0-A', 'files', 'fonts', 'caveat-latin-wght-normal.woff2')
FONT_EN_X = os.path.join(ROOT, 'game', 'packs', 'fonts', 'pixelfork-fonts@0.1.0-A', 'files', 'fonts', 'caveat-latin-ext-wght-normal.woff2')
FONT_HI = os.path.join(HERE, '..', 'assets_fonts', 'kalam-devanagari-400-normal.woff2')
for d in (PREV, UI, TEX):
    os.makedirs(d, exist_ok=True)
SCENE = 'alka_props'

# ------------------------------------------------------------------ placement (game coords) = node pivots
RADIO_TOP = 0.968          # radio table top (interior_foyer RTH)
DESK_TOP = 1.068           # ledger desk top (LDH)
NODES = {
    'alka_chai':        (3.36, RADIO_TOP, -3.17),     # saucer centre on the radio table, right of the radio
    'alka_steam':       (3.36, RADIO_TOP + .075, -3.17),
    'alka_rocker':      (-3.75, 1.10, -3.45),         # centre of the rocker arcs' curvature (radius 1.10 m)
    'alka_shawl_chair': (-4.62, 0.0, -0.80),          # the foyer chair by the left window (yaw .75)
    'alka_shawl_rail':  (4.32, 0.58, -1.825),         # over the jhoola's room-side rail (interior_foyer jhoola)
    'alka_chappals':    (-0.55, 0.0, -0.62),          # just inside the front door, left of the opening
    'alka_letter_1':    (2.70, RADIO_TOP + .003, -3.11),   # on the radio table, in front of the radio
    'alka_letter_2':    (-3.32, DESK_TOP + .003, -4.27),   # on the ledger desk, by the lantern
    'alka_letter_3':    (0.32, 0.067, -7.42),         # on the corridor floor, half under the back-room door
    'alka_phone':       (1.90, 0.0, -4.98),           # side table between the corridor opening and the sofa
    'alka_phone_handset': None,                       # filled in build(): handset rest position on the cradle
}


# ================================================================== textures

def _paper(W, H, seed, tone=(.80, .72, .55)):
    """aged paper RGBA (sRGB 0..1): stains, foxing, darker edges, fold creases, ragged alpha edge"""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:H, 0:W]
    u, v = xx / W, yy / H
    n1 = mh.noise2((H, W), 10, seed=seed, octaves=4)
    n2 = mh.noise2((H, W), 40, seed=seed + 1, octaves=2)
    col = np.ones((H, W, 3), np.float32) * np.array(tone)
    col *= (.86 + .2 * n1)[..., None]
    col *= (.97 + .06 * n2)[..., None]
    # tea/water rings and blotches
    for k in range(2):
        cx, cy, r = rng.uniform(.15, .85), rng.uniform(.5, .9), rng.uniform(.05, .10)
        d = np.hypot((u - cx) * W / H, v - cy) / r
        ring = mh.smoothstep(.05, 0, np.abs(d - 1)) * .14 + mh.smoothstep(1, .0, d) * .07
        col *= (1 - ring[..., None] * np.array([.35, .45, .6]))
    # foxing spots
    for k in range(60):
        cx, cy, r = rng.uniform(0, 1), rng.uniform(0, 1), rng.uniform(.002, .012)
        d = np.hypot((u - cx) * W / H, v - cy) / r
        col *= (1 - (mh.smoothstep(1, 0, d) * .35)[..., None] * np.array([.5, .7, .9]))
    # edges: darker, ragged alpha
    e = np.minimum(np.minimum(u, 1 - u) * W / H, np.minimum(v, 1 - v))
    edge_n = mh.noise2((H, W), 60, seed=seed + 2, octaves=2)
    col *= (1 - .45 * mh.smoothstep(.08, .0, e))[..., None]
    alpha = (e > .006 + .012 * edge_n).astype(np.float32)
    # one horizontal + one vertical fold crease (letters were folded in three)
    for fy in (1 / 3, 2 / 3):
        c = mh.smoothstep(.004, 0, np.abs(v - fy - .004 * np.sin(u * 9)))
        col *= (1 - c[..., None] * .25)
        col *= (1 + mh.smoothstep(.012, .004, np.abs(v - fy - .006))[..., None] * .06)
    return np.clip(col, 0, 1), alpha


def _font(path, size, var=None):
    from PIL import ImageFont
    f = ImageFont.truetype(path, size, layout_engine=ImageFont.Layout.RAQM)
    if var is not None:
        try:
            f.set_variation_by_axes([var])
        except Exception:
            pass
    return f


def _wrap(draw, text, font, width):
    words, lines, cur = text.split(' '), [], ''
    for w in words:
        t = (cur + ' ' + w).strip()
        if draw.textlength(t, font=font) > width and cur:
            lines.append(cur)
            cur = w
        else:
            cur = t
    if cur:
        lines.append(cur)
    return lines


LETTERS = {
    1: dict(body=['Dear ones,', 'Another year, another letter you will never answer.', 'The house is quiet. She is not.'],
            sign='— Alka,', dates=['1938', '1951', '1979', '2003', '2016'], hi='॥ श्री ॥   प्रिय परिवार,'),
    2: dict(body=["I keep her company, so she doesn't go looking.", 'She likes the radio.', "She likes the children's songs."],
            sign='— A.', dates=[], hi='॥ श्री ॥   वो रेडियो सुनती है…'),
    3: dict(body=["If you're reading this, I couldn't keep her waiting.", "Don't let her see you in the glass."],
            sign='— A.', dates=[], hi='॥ श्री ॥   माफ़ करना, बेटा।'),
}


def letter_image(k, W=900, H=1240, hindi=False):
    """parchment page with Alka's handwriting (exact English text). hindi=True adds a Devanagari header
    (only on the 3D pages; the 2D overlays carry exactly the English text)."""
    from PIL import Image, ImageDraw
    L = LETTERS[k]
    col, alpha = _paper(W, H, 30 + k)
    img = Image.fromarray((np.concatenate([col, alpha[..., None]], -1) * 255).astype(np.uint8), 'RGBA')
    ink = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ink)
    rng = np.random.default_rng(k)
    INK = (38, 30, 46)
    margin = int(W * .11)
    y = int(H * .12)
    if hindi:
        fh = _font(FONT_HI, int(W * .048))
        d.text((margin, y), L['hi'], font=fh, fill=INK + (225,))
        y += int(W * .09)
    fsize = int(W * .088)
    f = _font(FONT_EN, fsize, 520)
    lh = int(fsize * 1.25)
    for para in L['body']:
        for line in _wrap(d, para, f, W - 2 * margin):
            x = margin + rng.integers(-4, 5)
            # slight per-line slant/baseline wobble: draw words separately
            for w in line.split(' '):
                d.text((x, y + rng.integers(-2, 3)), w, font=f, fill=INK + (int(rng.uniform(200, 245)),))
                x += d.textlength(w + ' ', font=f)
            y += lh
        y += int(lh * .6)
    y += int(lh * .4)
    xs = margin + int(W * .30)
    d.text((xs, y), L['sign'], font=f, fill=INK + (235,))
    if L['dates']:
        # the year, crossed out and rewritten again and again in the same hand
        x = xs + d.textlength(L['sign'] + ' ', font=f)
        yy = y
        for i, yr in enumerate(L['dates']):
            fd = _font(FONT_EN, int(fsize * (1 - .04 * i)), 480 + 40 * i)
            tw = d.textlength(yr, font=fd)
            if x + tw > W - margin * .6:
                x = xs + int(W * .05)
                yy += lh
            inkc = (INK[0] + 10 * i, INK[1] + 4 * i, INK[2] - 4 * i, 240)
            d.text((x, yy + rng.integers(-3, 4)), yr, font=fd, fill=inkc)
            if i < len(L['dates']) - 1:
                ym = yy + int(fsize * .62)
                for s in range(2):
                    d.line([(x - 4, ym + rng.integers(-4, 4)), (x + tw + 4, ym + rng.integers(-6, 3))], fill=INK + (230,), width=4)
            x += tw + d.textlength('  ', font=f)
    # ink bleed: blur the ink a little and keep the paper's alpha
    from PIL import ImageFilter
    ink = ink.filter(ImageFilter.GaussianBlur(.7))
    out = Image.alpha_composite(img, ink)
    a = np.asarray(out).copy()
    a[..., 3] = (alpha * 255).astype(np.uint8)
    return Image.fromarray(a, 'RGBA')


def make_letters():
    paths = {}
    for k in (1, 2, 3):
        im = letter_image(k)
        p = os.path.join(UI, f'letter_{k}.png')
        im.save(p, optimize=True)
        im3 = letter_image(k, 600, 826, hindi=True)
        p3 = os.path.join(TEX, f'letter3d_{k}.png')
        im3.save(p3)
        paths[k] = p3
        print('[alka] letter', k, '->', p, flush=True)
    return paths


def shawl_texture(size=512, seed=3):
    """maroon wool shawl with a mustard paisley border (border along v=0 and v=1)"""
    H = W = size
    v = (np.arange(H)[:, None] + .5) / H * np.ones((1, W))
    u = (np.arange(W)[None, :] + .5) / W * np.ones((H, 1))
    base = mh.s2l(np.array((.30, .07, .07), np.float32))
    gold = mh.s2l(np.array((.62, .45, .15), np.float32))
    n = mh.noise2((H, W), size / 4, seed=seed, octaves=1)
    out = np.ones((H, W, 3), np.float32) * base * (.85 + .3 * n)[..., None]
    out *= (1 + .06 * np.sin(u * W * 1.6) * np.sin(v * H * 1.6))[..., None]   # twill
    d = np.minimum(v, 1 - v)
    band = mh.smoothstep(.12, .11, d)
    # paisley drops along the border
    pu = (u * 8) % 1
    pv = (d / .12)
    drop = mh.smoothstep(.22, .18, np.hypot(pu - .5, (pv - .5) * 1.4)) * band
    stripe = mh.smoothstep(.006, .0, np.abs(d - .125)) + mh.smoothstep(.004, .0, np.abs(d - .02))
    out = out * (1 - band[..., None] * .5) + band[..., None] * .5 * base * 1.3
    out = out * (1 - drop[..., None]) + gold * drop[..., None]
    out = out * (1 - stripe[..., None]) + gold * stripe[..., None]
    # fringe darker at the very ends; wet darkening near one edge
    return mh.save_img(mh.l2s(np.clip(out, 0, 1)), 'alka_shawl_512')


def steam_texture(W=128, H=256, seed=7):
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:H, 0:W]
    u, v = xx / W, 1 - yy / H                    # v=0 bottom (cup) .. 1 top
    a = np.zeros((H, W), np.float32)
    for k in range(3):
        ph = rng.uniform(0, 6.3)
        cx = .5 + .18 * np.sin(v * (5 + k) + ph) * v
        w = .05 + .12 * v
        a += np.exp(-((u - cx) / w) ** 2) * (.5 + .5 * np.sin(v * 9 + ph)) * .5
    a *= mh.smoothstep(0, .12, v) * mh.smoothstep(1, .55, v)
    a = np.clip(a * 1.2, 0, 1) * (.6 + .4 * mh.noise2((H, W), 6, seed=seed, octaves=2))
    rgb = np.ones((H, W, 3)) * .92
    return mh.save_img(np.concatenate([rgb, a[..., None]], -1), 'alka_steam', fmt='png')


def dial_texture(size=256):
    """rotary dial face: black with a cream number ring"""
    from PIL import Image, ImageDraw
    im = Image.new('RGB', (size, size), (14, 14, 15))
    d = ImageDraw.Draw(im)
    c = size / 2
    d.ellipse([c - size * .44, c - size * .44, c + size * .44, c + size * .44], fill=(205, 196, 170))
    d.ellipse([c - size * .20, c - size * .20, c + size * .20, c + size * .20], fill=(230, 224, 205))
    f = _font(FONT_EN, int(size * .08))
    for i in range(10):
        a = math.radians(-60 - i * 28)
        x, y = c + math.cos(a) * size * .33, c - math.sin(a) * size * .33
        d.ellipse([x - size * .055, y - size * .055, x + size * .055, y + size * .055], fill=(14, 14, 15))
        d.text((x, y), str((i + 1) % 10), font=f, fill=(225, 220, 200), anchor='mm')
    p = os.path.join(TEX, 'alka_dial.png')
    im.save(p)
    return p


# ================================================================== geometry helpers (game coords)

def M_(name, **kw):
    kw.setdefault('kind', 'vc')
    return bl.material(name, **kw)


def lathe(name, mat, c, prof, seg=20):
    """surface of revolution around the vertical axis at c; prof = [(r, y), ...] bottom->top"""
    vs, fs = [], []
    for j, (r, y) in enumerate(prof):
        for i in range(seg):
            a = 2 * math.pi * i / seg
            vs.append((c[0] + r * math.cos(a), c[1] + y, c[2] + r * math.sin(a)))
    for j in range(len(prof) - 1):
        for i in range(seg):
            a, b = j * seg + i, j * seg + (i + 1) % seg
            fs.append((a, b, b + seg, a + seg))
    ob = bl.mesh(name, mat, vs, fs, smooth=True, kind='vc')
    mh._recalc(ob)
    return ob


def tube(name, mat, pts, r, seg=8):
    pts = np.asarray(pts, float)
    vs, fs = [], []
    n = len(pts)
    for i in range(n):
        tg = mh.nrm(pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)])
        a1 = mh.nrm(np.cross(tg, [0, 1, 0] if abs(tg[1]) < .9 else [1, 0, 0]))
        a2 = np.cross(tg, a1)
        for k in range(seg):
            t = 2 * math.pi * k / seg
            vs.append(tuple(pts[i] + (a1 * math.cos(t) + a2 * math.sin(t)) * r))
    for i in range(n - 1):
        for k in range(seg):
            a, b = i * seg + k, i * seg + (k + 1) % seg
            fs.append((a, b, b + seg, a + seg))
    return bl.mesh(name, mat, vs, fs, smooth=True, kind='vc')


def cloth(name, mat, grid, uv=None):
    """grid (nj, ni, 3) game coords -> double-sided cloth object with uv (u along i, v along j)"""
    nj, ni, _ = grid.shape
    vs = grid.reshape(-1, 3)
    fs = [(j * ni + i, j * ni + i + 1, (j + 1) * ni + i + 1, (j + 1) * ni + i) for j in range(nj - 1) for i in range(ni - 1)]
    if uv is None:
        uv = np.array([(i / (ni - 1), j / (nj - 1)) for j in range(nj) for i in range(ni)])
    return mh.make_mesh(name, vs, fs, fs, uv, mat)


def node(objs, name, pivot):
    ob = mh.join_node(objs, name, name, pivot)
    return ob


# ================================================================== props

def build_chai(mats):
    x, y, z = NODES['alka_chai']
    objs = [lathe('chai_saucer', mats['ceramic'], (x, y, z), [(0, 0), (.040, .001), (.058, .004), (.072, .014), (.075, .016), (.070, .013),
                                                              (.045, .006), (.0, .006)], 24)]
    cy = y + .006
    objs.append(lathe('chai_cup', mats['ceramic'], (x, cy, z), [(0, 0), (.026, .0), (.030, .004), (.036, .03), (.042, .062), (.043, .066),
                                                                 (.040, .066), (.035, .032), (.029, .008), (0, .008)], 20))
    objs.append(lathe('chai_rim', mats['blue'], (x, cy + .062, z), [(.0418, 0), (.0432, .004), (.0405, .004)], 20))
    objs.append(lathe('chai_tea', mats['tea'], (x, cy + .052, z), [(0, 0), (.0385, 0), (.0385, .0005)], 16))
    # handle (toward the viewer's right)
    hp = [(x + .040 + .018 * math.sin(a), cy + .035 + .016 * math.cos(a), z) for a in np.linspace(.2, math.pi - .2, 9)]
    objs.append(tube('chai_handle', mats['ceramic'], hp, .004, 6))
    ch = node(objs, 'alka_chai', NODES['alka_chai'])
    # steam: one camera-facing plane (game billboards / scrolls / fades it)
    sx, sy, sz = NODES['alka_steam']
    w, h = .10, .24
    st = mh.make_mesh('alka_steam', np.array([(sx - w / 2, sy, sz), (sx + w / 2, sy, sz), (sx + w / 2, sy + h, sz), (sx - w / 2, sy + h, sz)]),
                      [[0, 1, 2, 3]], [[0, 1, 2, 3]], np.array([(0, 0), (1, 0), (1, 1), (0, 1)]), mats['steam'], smooth=False)
    st = node([st], 'alka_steam', NODES['alka_steam'])
    st.visible_shadow = False
    return [ch, st]


def build_rocker(mats):
    """rocking chair facing +X (back to the left wall). Rockers are arcs of radius R about the pivot."""
    px, py, pz = NODES['alka_rocker']
    R = py
    wood, cane = mats['wood'], mats['cane']
    objs = []
    W = .26                                    # half width (rocker runners at z +-W)
    # runners: arc from local x -.48 .. +.42 on the circle of radius R centred at the pivot
    for s in (-1, 1):
        pts = []
        for xx in np.linspace(-.50, .42, 14):
            yy = R - math.sqrt(R * R - xx * xx)
            pts.append((px + xx, yy + .02, pz + s * W))
        objs.append(tube(f'rk_run{s}', wood, pts, .022, 8))
        # legs from the runners to the seat frame
        for lx, top in ((-.20, .46), (.22, .40)):
            yy = R - math.sqrt(R * R - lx * lx) + .03
            objs.append(bl.rod(f'rk_leg{s}{lx}', wood, (px + lx, yy, pz + s * W), (px + lx, top, pz + s * W * .96), .018, seg=8, kind='vc'))
        # back posts (lean back), arms
        objs.append(bl.rod(f'rk_post{s}', wood, (px - .20, .44, pz + s * W * .96), (px - .36, 1.12, pz + s * W * .92), .02, seg=8, kind='vc'))
        objs.append(bl.cyl(f'rk_finial{s}', wood, (px - .365, 1.14, pz + s * W * .92), .024, .04, seg=8, kind='vc'))
        objs.append(bl.rod(f'rk_arm{s}', wood, (px - .27, .70, pz + s * (W + .02)), (px + .26, .64, pz + s * (W + .02)), .018, seg=8, kind='vc'))
        objs.append(bl.rod(f'rk_armp{s}', wood, (px + .22, .41, pz + s * W * .97), (px + .24, .64, pz + s * (W + .02)), .014, seg=6, kind='vc'))
        objs.append(bl.rod(f'rk_str{s}', wood, (px - .19, .22, pz + s * W * .97), (px + .21, .20, pz + s * W * .97), .011, seg=6, kind='vc'))
    # seat frame + cane seat
    objs.append(bl.box('rk_seatf', wood, (px + .01, .45, pz), (.46, .035, 2 * W + .02), rot=(0, 0, -.06), kind='vc'))
    seat = bl.box('rk_seat', cane, (px + .01, .468, pz), (.40, .006, 2 * W - .04), rot=(0, 0, -.06), kind='vc')
    objs.append(seat)
    # back: top rail + 5 spindles + cane panel
    objs.append(bl.box('rk_top', wood, (px - .355, 1.06, pz), (.05, .07, 2 * W * .92), rot=(0, 0, .23), bevel=.008, kind='vc'))
    objs.append(bl.box('rk_mid', wood, (px - .25, .62, pz), (.035, .04, 2 * W * .95), rot=(0, 0, .23), kind='vc'))
    for k in range(5):
        zz = pz + (-.16 + k * .08)
        objs.append(bl.rod(f'rk_sp{k}', wood, (px - .26, .64, zz), (px - .345, 1.03, zz), .009, seg=6, kind='vc'))
    for s in (-1, 1):
        objs.append(bl.rod(f'rk_cross{s}', wood, (px - .20, .30, pz + s * W * .97), (px - .20, .30, pz - s * W * .97), .01, seg=6, kind='vc')) if s > 0 else None
    objs = [o for o in objs if o is not None]
    # a folded cushion, worn
    objs.append(bl.box('rk_cushion', mats['cushion'], (px + .02, .50, pz), (.36, .05, 2 * W - .08), rot=(0, 0, -.06), bevel=.02, kind='vc'))
    return [node(objs, 'alka_rocker', NODES['alka_rocker'])]


def chair_P(x, z, yaw):
    c, s_ = math.cos(yaw), math.sin(yaw)
    return lambda dx, dy, dz: np.array((x + dx * c + dz * s_, dy, z - dx * s_ + dz * c))


def drape_over(P, top_y, back_z, front_y, back_y, width, nj=16, ni=11, seed=2, front_dz=.07, back_dz=-.06, seat=None):
    """cloth hung over a bar: from back_y (behind) up over the bar at (back_z, top_y) and down the front to
    front_y (then over the seat to `seat` if given). Returns grid (nj, ni, 3)."""
    rng = np.random.default_rng(seed)
    G = np.zeros((nj, ni, 3))
    Lb, Lf = top_y - back_y, top_y - front_y
    for j in range(nj):
        t = j / (nj - 1)                        # 0 back hem .. 1 front hem
        for i in range(ni):
            uu = i / (ni - 1) - .5
            dx = uu * width * (1 + .08 * math.sin(t * 7))
            fold = .018 * math.sin(i * 1.9 + t * 4) * (1 - abs(t - .5) * 1.2)
            if t < .45:                         # back side, hangs down behind the bar
                k = (.45 - t) / .45
                p = P(dx, top_y - Lb * k ** 1.1, back_z + back_dz * k - .012 + fold)
            elif t < .55:                       # over the bar
                k = (t - .45) / .1
                p = P(dx, top_y + .012 * math.sin(k * math.pi), back_z - .012 + .024 * k)
            else:                               # front side
                k = (t - .55) / .45
                p = P(dx, top_y - Lf * k ** 1.1, back_z + .012 + front_dz * math.sin(k * 1.4) + fold)
                if seat is not None and p[1] < seat[0] + .02:
                    p = P(dx, seat[0] + .015, back_z + .012 + (seat[0] - p[1]) * .0 + seat[1] * (k - .7) / .3)
            G[j, i] = p + rng.normal(0, .002, 3)
    return G


def build_shawls(mats):
    out = []
    # over the foyer chair (interior_foyer chair(-4.62, -0.80, yaw .75): back bar top at y 1.0, z_local -.19)
    P = chair_P(-4.62, -0.80, 0.75)
    G = drape_over(P, 1.035, -.19, .47, .36, .60, seed=3, front_dz=.10, back_dz=-.07)
    o = cloth('alka_shawl_chair_c', mats['shawl'], G)
    out.append(node([o], 'alka_shawl_chair', NODES['alka_shawl_chair']))
    # over the jhoola's room-side rail (rail along z at x 4.32, y .58): drapes toward -x (room) and +x (seat)
    rx, ry, rz = NODES['alka_shawl_rail']
    Pr = lambda dx, dy, dz: np.array((rx - dz, dy, rz + dx))        # local: dx along the rail (z), dz across (-x = room)
    G = drape_over(Pr, ry + .035, 0.0, .12, .47, .62, seed=5, front_dz=.06, back_dz=-.10)
    o = cloth('alka_shawl_rail_c', mats['shawl'], G)
    out.append(node([o], 'alka_shawl_rail', NODES['alka_shawl_rail']))
    return out


def build_chappals(mats):
    x, y, z = NODES['alka_chappals']
    objs = []
    for k, (dx, dz, a) in enumerate(((-.07, .02, .25), (.08, -.05, -.15))):
        cx, cz = x + dx, z + dz
        ca, sa = math.cos(a), math.sin(a)
        P = lambda lx, lz: (cx + lx * ca + lz * sa, cz - lx * sa + lz * ca)
        # sole: rounded outline (foot shape), facing the door (+z = heel toward the room? toes toward the door)
        ring = []
        for t in np.linspace(0, 2 * math.pi, 22, endpoint=False):
            lz = .115 * math.sin(t)
            lx = (.042 if lz > 0 else .036) * math.cos(t) * (1 - .15 * (lz < -.05))
            ring.append(P(lx, -lz))
        vs = [(p[0], .002, p[1]) for p in ring] + [(p[0], .013, p[1]) for p in ring] + [(cx, .002, cz), (cx, .013, cz)]
        n = len(ring)
        fs = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)] + [(2 * n, (i + 1) % n, i) for i in range(n)] + [(2 * n + 1, n + i, n + (i + 1) % n) for i in range(n)]
        o = bl.mesh(f'ch_sole{k}', mats['sole'], vs, fs, kind='vc')
        mh._recalc(o)
        objs.append(o)
        # strap: thin maroon V from the toe post to both sides
        tp = P(0, -.07)
        for s in (-1, 1):
            e = P(s * .042, .005)
            pts = [(tp[0], .014, tp[1])] + [((tp[0] * (1 - u) + e[0] * u), .014 + .03 * math.sin(u * math.pi * .9), (tp[1] * (1 - u) + e[1] * u)) for u in np.linspace(.2, 1, 5)]
            objs.append(tube(f'ch_strap{k}{s}', mats['strap'], pts, .005, 6))
    # wet patch under them + three wet footprints walking in from the door
    for k, (fx, fz, r) in enumerate(((x, z, .17),)):
        vs = [(fx + r * math.cos(t) * (1 + .2 * math.sin(3 * t)), .0012, fz + r * .8 * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 18, endpoint=False)]
        objs.append(bl.mesh('ch_wet', mats['wet'], [(fx, .0012, fz)] + vs, [(0, i + 1, (i + 1) % 18 + 1) for i in range(18)], kind='vc'))
    for k, (fx, fz, a) in enumerate(((-.30, -.95, .1), (-.12, -1.32, -.05), (-.28, -1.70, .08))):
        ca, sa = math.cos(a), math.sin(a)
        pts = [(fx + .045 * math.cos(t) * ca + .11 * math.sin(t) * sa, .0012, fz - .045 * math.cos(t) * sa + .11 * math.sin(t) * ca) for t in np.linspace(0, 2 * math.pi, 12, endpoint=False)]
        objs.append(bl.mesh(f'ch_print{k}', mats['wet'], [(fx, .0012, fz)] + pts, [(0, i + 1, (i + 1) % 12 + 1) for i in range(12)], kind='vc'))
    return [node(objs, 'alka_chappals', NODES['alka_chappals'])]


def build_letters(mats):
    out = []
    for k, yaw, curl in ((1, .35, .010), (2, -.4, .012), (3, .9, .006)):
        x, y, z = NODES[f'alka_letter_{k}']
        w, h = .148, .204                      # A5-ish page, lying flat, a little curled
        ni, nj = 5, 7
        G = np.zeros((nj, ni, 3))
        c, s = math.cos(yaw), math.sin(yaw)
        for j in range(nj):
            for i in range(ni):
                lx, lz = (i / (ni - 1) - .5) * w, (j / (nj - 1) - .5) * h
                yy = y + curl * ((2 * i / (ni - 1) - 1) ** 2) + .004 * ((2 * j / (nj - 1) - 1) ** 2) * (k == 3)
                G[j, i] = (x + lx * c + lz * s, yy, z - lx * s + lz * c)
        uv = np.array([(i / (ni - 1), 1 - j / (nj - 1)) for j in range(nj) for i in range(ni)])
        o = cloth(f'alka_letter_{k}_p', mats[f'letter{k}'], G, uv)
        out.append(node([o], f'alka_letter_{k}', NODES[f'alka_letter_{k}']))
    return out


def build_phone(mats):
    x, y, z = NODES['alka_phone']
    wood, blk = mats['wood'], mats['bakelite']
    objs = []
    TH = .62
    # small round side table, three splayed legs, lace doily
    objs.append(bl.cyl('pt_top', wood, (x, TH - .015, z), .21, .03, seg=24, kind='vc'))
    objs.append(bl.cyl('pt_apron', wood, (x, TH - .05, z), .17, .05, seg=20, kind='vc'))
    for k in range(3):
        a = k * 2 * math.pi / 3 + .3
        objs.append(bl.rod(f'pt_leg{k}', wood, (x + .12 * math.cos(a), TH - .06, z + .12 * math.sin(a)), (x + .19 * math.cos(a), 0, z + .19 * math.sin(a)), .016, seg=8, r2=.011, kind='vc'))
    objs.append(bl.cyl('pt_doily', mats['lace'], (x, TH + .001, z), .16, .002, seg=24, kind='vc'))
    # rotary phone body (front faces +z, toward the room), dial, cradle
    by = TH + .002
    bx, bz = x, z + .01
    prof_body = [(-.11, 0), (.11, 0), (.10, .07), (.06, .10), (-.06, .10), (-.10, .07)]
    vs = []
    for zz in (-.09, .09):
        for (px_, py_) in prof_body:
            vs.append((bx + px_, by + py_, bz + zz * (1 - .15 * (py_ / .1))))
    n = len(prof_body)
    fs = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)] + [tuple(range(n))[::-1], tuple(range(n, 2 * n))]
    body = bl.mesh('ph_body', blk, vs, fs, kind='vc')
    mh._recalc(body)
    bl.bevel(body, .01, 2)
    objs.append(body)
    # dial on the sloped front: a disc tilted toward the viewer
    dc = np.array((bx, by + .062, bz + .072))
    nrm_ = mh.nrm(np.array((0, .55, 1)))
    a1 = np.array((1., 0, 0))
    a2 = np.cross(nrm_, a1)
    seg = 24
    dv = [tuple(dc + nrm_ * .004)] + [tuple(dc + nrm_ * .004 + (a1 * math.cos(t) + a2 * math.sin(t)) * .052) for t in np.linspace(0, 2 * math.pi, seg, endpoint=False)]
    df = [(0, i + 1, (i + 1) % seg + 1) for i in range(seg)]
    duv = [(.5, .5)] + [(.5 + .5 * math.cos(t) * .98, .5 + .5 * math.sin(t) * .98) for t in np.linspace(0, 2 * math.pi, seg, endpoint=False)]
    objs.append(mh.make_mesh('ph_dial', np.array(dv), [list(f) for f in df], [list(f) for f in df], np.array(duv), mats['dial'], smooth=False))
    for s in (-1, 1):
        objs.append(bl.box(f'ph_cradle{s}', blk, (bx + s * .075, by + .112, bz - .01), (.03, .03, .05), bevel=.006, kind='vc'))
    # coiled cord from the body side to the handset end
    cpts = []
    for t in np.linspace(0, 1, 60):
        base = np.array((bx - .11 - .04 * t, by + .03 + .02 * math.sin(t * math.pi), bz + .02 - .12 * t))
        cpts.append(base + np.array((0, .006 * math.cos(t * 70), .006 * math.sin(t * 70))))
    objs.append(tube('ph_cord', blk, cpts, .0025, 5))
    # wire to the wall
    objs.append(tube('ph_wire', blk, [(bx + .02, by + .01, bz - .09), (bx + .05, by - .005, z - .2), (x + .02, TH - .04, z - .21), (x + .04, .02, z - .26), (x + .05, .02, -5.20)], .003, 5))
    phone = node(objs, 'alka_phone', NODES['alka_phone'])
    # handset (its own node so the game can jiggle it when the phone rings / lift it)
    hy = by + .135
    hp = (bx, hy, bz - .01)
    NODES['alka_phone_handset'] = hp
    hs = [tube('hs_grip', blk, [(bx - .085, hy + .012, bz - .01), (bx - .05, hy + .022, bz - .01), (bx + .05, hy + .022, bz - .01), (bx + .085, hy + .012, bz - .01)], .012, 8)]
    for s in (-1, 1):
        hs.append(lathe(f'hs_cup{s}', blk, (bx + s * .085, hy - .012, bz - .01), [(0, 0), (.022, .0), (.026, .012), (.02, .024), (0, .026)], 12))
    hset = node(hs, 'alka_phone_handset', hp)
    return [phone, hset]


# ================================================================== scene

def materials(tier):
    letters = make_letters()
    m = {
        'ceramic': M_('alka_ceramic', color=(.80, .78, .72)),
        'blue': M_('alka_blue_rim', color=(.12, .22, .45)),
        'tea': M_('alka_tea', color=(.33, .20, .10)),
        'wood': M_('alka_wood', pbr='mirror_frame_wood', tint=(.80, .66, .55), meters=.6),
        'cane': M_('alka_cane', pbr='fabric_cotton', tint=(.75, .62, .40), meters=.25),
        'cushion': M_('alka_cushion', pbr='fabric_upholstery', tint=(.55, .40, .28), meters=.35),
        'sole': M_('alka_sole', color=(.10, .07, .05)),
        'strap': M_('alka_strap', color=(.30, .05, .06)),
        'wet': M_('alka_wet', color=(.015, .016, .018)),
        'bakelite': M_('alka_bakelite', color=(.025, .024, .024)),
        'lace': M_('alka_lace', color=(.72, .69, .60)),
        'shawl': mh.tex_material('alka_shawl', shawl_texture(), double=True, rough=.9),
        'dial': mh.tex_material('alka_dial', dial_texture(), rough=.3),
        'steam': bl.image_material('alka_steam_m', steam_texture(), unlit=True, strength=.6, double=True),
    }
    for k, p in letters.items():
        m[f'letter{k}'] = mh.tex_material(f'alka_letter{k}', p, alpha=True, double=True, rough=.9)
    # the steam sprite: blended by its alpha
    st = m['steam']
    nt = st.node_tree
    tx = nt.nodes['BaseTex']
    nt.links.new(tx.outputs['Alpha'], nt.nodes['Principled BSDF'].inputs['Alpha'])
    try:
        st.blend_method = 'BLEND'
    except Exception:
        pass
    return m


def light_rig():
    """the foyer's and the back rooms' baked lights (interior_foyer.py / interior_back.py, lights ON)"""
    for name, c, col, p, r in (('lantern_photo', (-1.37, 1.86, -3.25), (1.0, .60, .28), 70, .03),
                               ('lantern_ledger', (-3.38, DESK_TOP + .116, -4.48), (1.0, .55, .24), 16, .025),
                               ('lantern_sofa', (2.30, 1.765, -5.045), (1.0, .58, .26), 24, .025),
                               ('hall_spill', (-1.285, 2.06, -6.21), (1.0, .62, .32), 35, .05),
                               ('porch_spill', (-1.15, 2.1, 0.68), (1.0, .68, .38), 25, .05),
                               ('room_lamp', (-1.80, 1.71, -9.46), (1.0, .54, .26), 40, .04)):
        bl.point(c, color=col, power=p, radius=r, name=name)
    bl.sun(direction_to=(0.35, 0.75, 1.0), color=(0.55, 0.66, 0.90), strength=1.3, angle=0.05, name='moon')


def load_context():
    """the baked interiors as occluders / bounce for the bake and the previews (never exported)"""
    objs = []
    for g in ('interior_foyer.glb', 'interior_back.glb'):
        p = os.path.join(bl.GAME_DIR, g)
        if not os.path.exists(p):
            continue
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=p)
        new = [o for o in bpy.data.objects if o not in before]
        for o in new:
            o['context'] = True
            if o.type == 'MESH':
                for ms in o.material_slots:
                    if ms.material and 'glass' in ms.material.name.lower():
                        o.hide_render = True
                # glTF emissive lantern glass would double the lamps: drop emission
                for ms in o.material_slots:
                    mt = ms.material
                    if mt and mt.node_tree and 'Principled BSDF' in mt.node_tree.nodes:
                        try:
                            mt.node_tree.nodes['Principled BSDF'].inputs['Emission Strength'].default_value = 0
                        except Exception:
                            pass
        objs += new
    print('[alka] context objects', len(objs), flush=True)
    return objs


def export(nodes):
    import glbtool
    G = bl.GAME_DIR
    meshes = [o for o in nodes if o.type == 'MESH']
    for o in meshes:
        A.vc_to_point(o)
    bl._select(meshes)
    hd = os.path.join(G, f'{SCENE}_hd.glb')
    kw = dict(filepath=hd, export_format='GLB', use_selection=True, export_extras=True, export_normals=True, export_tangents=False,
              export_apply=False, export_texcoords=True, export_materials='EXPORT', export_image_format='AUTO', export_yup=True,
              export_cameras=False, export_lights=False, export_animations=False)
    try:
        bpy.ops.export_scene.gltf(**kw, export_vertex_color='ACTIVE', export_all_vertex_colors=False)
    except TypeError:
        bpy.ops.export_scene.gltf(**kw)
    lite = os.path.join(G, f'{SCENE}.glb')
    glbtool.lighten(hd, lite, bl.LIGHT_TEX)
    man = {'scene': SCENE, 'lm_scale': bl.LM_SCALE, 'vc_scale': bl.VC_SCALE, 'lightmaps': {}, 'hd': f'{SCENE}_hd.glb',
           'nodes': {k: [round(c, 3) for c in v] for k, v in NODES.items()}}
    json.dump(man, open(os.path.join(G, f'{SCENE}.json'), 'w'), indent=1)
    for p in (lite, hd):
        print('[alka] export', os.path.basename(p), A.glb_stats(p), flush=True)


def previews(nodes):
    shots = [('chai', (3.05, 1.35, -2.75), (3.33, 1.0, -3.17), 40), ('rocker', (-2.5, 1.45, -2.65), (-3.75, .55, -3.45), 32),
             ('shawl_chair', (-3.7, 1.35, -1.3), (-4.62, .75, -.85), 34), ('shawl_rail', (3.3, 1.45, -1.2), (4.4, .45, -1.83), 34),
             ('chappals', (-.2, 1.25, -1.6), (-.45, 0, -.85), 34), ('letter_1', (2.55, 1.45, -2.65), (2.72, .97, -3.15), 40),
             ('letter_2', (-3.0, 1.62, -3.85), (-3.25, 1.07, -4.3), 40), ('letter_3', (.0, 1.3, -6.7), (.35, 0, -7.45), 38),
             ('phone', (1.55, 1.25, -4.2), (1.9, .65, -4.98), 38)]
    from PIL import Image, ImageDraw
    ims = []
    for nm, e, l, lens in shots:
        p = os.path.join(bl.WORK, 'tmp_strip', f'alka_{nm}.png')
        os.makedirs(os.path.dirname(p), exist_ok=True)
        bl.preview(p, e, l, lens=lens, res=(360, 360), samples=24 if not bl.QUICK else 8)
        im = Image.open(p).convert('RGB')
        im = Image.fromarray(np.clip(np.asarray(im, np.float32) * 1.8, 0, 255).astype(np.uint8))     # night scene: lifted for review
        ImageDraw.Draw(im).text((6, 6), 'alka_' + nm, fill=(255, 220, 120))
        ims.append(im)
    sheet = Image.new('RGB', (360 * 3, 360 * 3))
    for i, im in enumerate(ims):
        sheet.paste(im, ((i % 3) * 360, (i // 3) * 360))
    sheet.save(os.path.join(PREV, 'alka_props_sheet.png'))
    lt = [Image.open(os.path.join(UI, f'letter_{k}.png')).convert('RGBA') for k in (1, 2, 3)]
    L = Image.new('RGB', (3 * 450, 620), (20, 20, 24))
    for i, im in enumerate(lt):
        im = im.resize((450, 620))
        L.paste(im, (450 * i, 0), im)
    L.save(os.path.join(PREV, 'alka_letters_ui.png'))


def run():
    sc = bl.reset(threads=2)
    mh.reset_cache()
    bl.world(color=(0.010, 0.013, 0.022), strength=1.0)
    mats = materials('hd')
    nodes = []
    for f in (build_chai, build_rocker, build_shawls, build_chappals, build_letters, build_phone):
        nodes += f(mats)
    for o in nodes:
        print(f'[alka] {o.name:20s} tris {mh.ob_tris(o):5d}  pivot {[round(c, 3) for c in NODES[o.name]]}', flush=True)
    ctx = load_context()
    light_rig()
    if os.environ.get('NOPREV') != '1':
        previews(nodes)
    meshes = [o for o in nodes if o.name != 'alka_steam']
    A.bake_vc(meshes, samples=int(os.environ.get('SAMPLES', '128')))
    st = bpy.data.objects['alka_steam']
    me = st.data
    ca = me.color_attributes.new('Col', 'FLOAT_COLOR', 'CORNER')
    ca.data.foreach_set('color', np.ones(len(ca.data) * 4, np.float32).tolist())
    me.color_attributes.active_color = ca
    for o in ctx:
        bpy.data.objects.remove(o, do_unlink=True)
    export(nodes)


if __name__ == '__main__':
    run()
