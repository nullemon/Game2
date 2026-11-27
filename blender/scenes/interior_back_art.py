"""Hand-painted (procedural numpy/PIL) unique images for scenes/interior_back.py.
No bpy here, so it can be iterated on its own:
    python blender/scenes/interior_back_art.py   -> writes blender/out/tex/back_*.png
"""
import os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import textures as TX

# mirror glass in game metres (must match the scene)
GW, GH, GY = .88, 1.218, 1.553          # width, height, centre height
EYE, DE = 1.62, .55                     # player eye height, player distance to the glass


def _mask(size, ss, draw_fn, blur=0.0):
    """Antialiased L mask: draw at ss x supersampling, blur, downsample -> float 0..1."""
    w, h = size
    im = Image.new('L', (w * ss, h * ss), 0)
    draw_fn(ImageDraw.Draw(im), w * ss, h * ss)
    if blur:
        im = im.filter(ImageFilter.GaussianBlur(blur * ss))
    im = im.resize((w, h), Image.LANCZOS)
    return np.asarray(im, np.float32) / 255


def _over(img, a, col):
    a = a[..., None] if a.ndim == 2 else a
    col = np.asarray(col, np.float32)
    return img * (1 - a) + col * a


def _gblur(a, r):
    im = Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8))
    return np.asarray(im.filter(ImageFilter.GaussianBlur(r)), np.float32) / 255


def _bez(p0, p1, p2, p3, n=24):
    t = np.linspace(0, 1, n)[:, None]
    p0, p1, p2, p3 = map(np.array, (p0, p1, p2, p3))
    return list(map(tuple, (1 - t) ** 3 * p0 + 3 * (1 - t) ** 2 * t * p1 + 3 * (1 - t) * t * t * p2 + t ** 3 * p3))


def _noise(w, h, seed, beta):
    n = max(w, h)
    return TX.fbm(n, seed, beta)[:h, :w]


# ---------------------------------------------------------------- the reflected room

def reflected_room(W, H):
    """Ray-cast the back room as the mirror would show it to a player standing at z=-10.9:
    side walls, tiled floor, beamed ceiling, the open door and the lit corridor behind it,
    the hanging lantern at the far left. Returns linear-ish 0..1 RGB (display referred)."""
    j, i = np.mgrid[0:H, 0:W].astype(np.float32)
    X = (i / W - .5) * GW
    Y = GY + GH / 2 - j / H * GH
    big = 1e9
    kx = np.where(np.abs(X) > 1e-4, 2.355 / np.maximum(np.abs(X), 1e-4), big)
    kf = np.where(Y < EYE - 1e-4, (EYE - .065) / np.maximum(EYE - Y, 1e-4), big)
    kc = np.where(Y > EYE + 1e-4, (EYE - 2.90) / np.minimum(EYE - Y, -1e-4), big)
    kd = np.full_like(X, 1 + 3.69 / DE)                       # door wall (z=-7.77)
    kdoor = np.where(X < -1e-4, .671 / np.maximum(-X, 1e-4), big)   # open door leaf, plane x=-.671
    k = np.minimum.reduce([kx, kf, kc, kd])
    D = DE * (k - 1)
    x = X * k
    y = EYE + (Y - EYE) * k
    z = -11.46 + D
    rng = np.random.default_rng(3)
    nz = _noise(W, H, 5, 2.2)
    alb = np.zeros((H, W, 3), np.float32)
    nrm = np.zeros((H, W, 3), np.float32)
    # floor: Athangudi tiles, 30cm, dusty
    fl = (k == kf)
    tu, tv = (x / .3) % 1 - .5, (z / .3) % 1 - .5
    dia = np.abs(tu) + np.abs(tv)
    tile = np.where(dia < .36, .55, np.where(dia < .44, .30, .45))
    tile = np.where((np.abs(tu) > .47) | (np.abs(tv) > .47), .18, tile)
    alb[fl] = (np.stack([tile * .9, tile * .66, tile * .52], -1) * (.7 + .4 * nz[..., None]))[fl]
    nrm[fl] = (0, 1, 0)
    # walls: rotten plaster
    wl = (k == kx)
    mould = np.clip((_noise(W, H, 8, 2.6) - .45) * 3, 0, 1)
    wc = np.stack([.42 - .2 * mould, .43 - .18 * mould, .36 - .17 * mould], -1)
    alb[wl] = wc[wl]
    nrm[wl] = np.stack([-np.sign(X), 0 * X, 0 * X], -1)[wl]
    # ceiling: dark planks + beams
    ce = (k == kc)
    beam = ((z + 20) % .95) < .16
    cc = np.where(beam, .16, .24)[..., None] * np.array([1, .72, .52])
    alb[ce] = cc[ce]
    nrm[ce] = (0, -1, 0)
    # door wall
    dw = (k == kd)
    opening = dw & (np.abs(x) < .675) & (y < 2.30)
    alb[dw] = (np.array([.40, .41, .34]) * (.75 + .4 * nz[..., None]))[dw]
    nrm[dw] = (0, 0, -1)
    # light: room lantern + cold window wash + faint ambient
    L = np.array([-1.80, 1.74, -9.46])
    P = np.stack([x, y, z], -1)
    dv = L - P
    dist = np.linalg.norm(dv, axis=-1) + 1e-3
    lam = np.clip((dv * nrm).sum(-1) / dist, 0, 1)
    E = (1.1 * lam / dist ** 2)[..., None] * np.array([1.0, .62, .32])
    Wn = np.array([-2.3, 2.4, -10.6])
    dw2 = Wn - P
    d2 = np.linalg.norm(dw2, axis=-1) + 1e-3
    E = E + .18 * np.clip((dw2 * nrm).sum(-1) / d2, 0, 1)[..., None] / d2[..., None] ** 1.2 * np.array([.45, .58, .85])
    E = E + .035
    img = alb * E
    # corridor seen through the open door: lantern-lit right wall, dark floor, black far end
    cor = opening
    t = np.clip((x + .675) / 1.35, 0, 1)
    sy = np.clip(y / 2.3, 0, 1)
    lumc = .15 + .62 * t ** 1.6 * np.clip((sy - .12) * 3, 0, 1) * np.clip((1 - sy) * 4, .3, 1)
    lumc *= np.where(np.abs(x) < .32, np.clip(.35 + (np.abs(x - .05) / .32) ** 2, .35, 1), 1)  # far end recedes into dark
    corc = np.array([.62, .37, .17]) * lumc[..., None] * (.75 + .4 * nz[..., None])
    img[cor] = corc[cor]
    jamb = dw & ~opening & (np.abs(x) < .855) & (y < 2.46)
    img[jamb] = (np.array([.16, .10, .06]) * (.7 + .5 * nz[..., None]))[jamb]
    # the open door leaf (dark teak) in front of the left jamb
    leaf = (kdoor < k + .001) & (kdoor > 1 + 2.35 / DE) & (kdoor < 1 + 3.69 / DE)
    ly = EYE + (Y - EYE) * kdoor
    leaf &= (ly > .09) & (ly < 2.30)
    img[leaf] = np.array([.10, .065, .045]) * (.8 + .5 * nz[leaf][:, None])
    # depth haze
    img = img * np.exp(-D[..., None] * .10) + np.array([.02, .025, .03]) * (1 - np.exp(-D[..., None] * .10))
    # the hanging lantern at the far left edge
    lu, lv = (-.388 / GW + .5) * W, (GY + GH / 2 - 1.646) / GH * H
    rr = np.hypot(i - lu, (j - lv) * .8)
    img += (np.exp(-(rr / (W * .05)) ** 2) * .9 + np.exp(-(rr / (W * .16)) ** 2) * .18)[..., None] * np.array([1, .6, .28])
    core = (np.abs(i - lu) < W * .013) & (np.abs(j - lv) < H * .016)
    img[core] = np.array([1.0, .86, .55])
    return np.clip(img, 0, 1)


# ---------------------------------------------------------------- the figure

def apparition(W=512, H=704):
    room = reflected_room(W, H)
    img = room.copy()
    SS = 3
    u = lambda v: v * W * SS
    v_ = lambda v: v * H * SS

    def M(fn, blur=0.0):
        return _mask((W, H), SS, fn, blur)

    hx, hy = .535, .315          # head centre (uv, v down)
    tilt = -.16                  # head tilted toward its right shoulder (radians)

    def rot(px, py, cx=hx, cy=hy, a=tilt):
        dx, dy = (px - cx) * W, (py - cy) * H
        c, s = np.cos(a), np.sin(a)
        return (cx * W + dx * c - dy * s) / W, (cy * H + dx * s + dy * c) / H

    jj = np.arange(H)[:, None] / H
    # body: narrow, too-long torso, sloping shoulders, dark clothes, rim-lit by the doorway
    body_pts = _bez((.20, 1.02), (.24, .74), (.30, .60), (.40, .565)) + \
        _bez((.40, .565), (.46, .55), (.49, .51), (.505, .49)) + [(.535, .535)] + \
        _bez((.565, .49), (.58, .51), (.62, .55), (.68, .565)) + \
        _bez((.68, .565), (.78, .60), (.83, .74), (.86, 1.02))
    body = M(lambda d, w, h: d.polygon([(x * w, y * h) for x, y in body_pts], fill=255))
    shade = np.clip(1 - _noise(W, H, 12, 2.4) * .6, 0, 1)
    img = _over(img, body * .97, np.array([.045, .045, .05]) * (.6 + .6 * shade[..., None]))
    rim = np.clip(body - _gblur(body, 2.5), 0, 1) * 2.2
    jj = np.arange(H)[:, None] / H
    rim *= np.clip(1.2 - np.abs(jj - .52) * 4, 0, 1)
    img += rim[..., None] * np.array([.55, .32, .14])

    # long black wet hair behind the head, falling past the shoulders
    def hair_back(d, w, h):
        pts = _bez((.43, .26), (.36, .38), (.37, .60), (.33, .76)) + \
            _bez((.33, .76), (.42, .80), (.56, .80), (.70, .74)) + \
            _bez((.70, .74), (.66, .58), (.68, .36), (.62, .24)) + \
            _bez((.62, .24), (.58, .17), (.47, .17), (.43, .26))
        d.polygon([(x * w, y * h) for x, y in pts], fill=255)
    hb = M(hair_back, .6)
    img = _over(img, hb * .96, (.018, .02, .022))

    # neck: too long, thin, pale
    neck = M(lambda d, w, h: d.polygon([(x * w, y * h) for x, y in
                                       _bez((.505, .36), (.512, .44), (.505, .50), (.49, .56)) +
                                       _bez((.58, .56), (.565, .50), (.558, .44), (.565, .36))], fill=255), .4)
    ny = np.clip((jj - .40) / .15, 0, 1)
    skin_dark = np.array([.30, .31, .28])
    img = _over(img, neck, skin_dark * (1.25 - .75 * ny[..., None]))

    collar = M(lambda d, w, h: d.polygon([(x * w, y * h) for x, y in [(.455, .64), (.50, .495), (.535, .54), (.57, .495), (.615, .64)]], fill=255), .5)
    img = _over(img, collar * .97, (.03, .03, .034))
    # face: elongated pale oval, rotated
    face_pts = [rot(hx + .072 * np.sin(t), hy + .105 * np.cos(t) * (1.08 if np.cos(t) > 0 else 1.0))
                for t in np.linspace(0, 2 * np.pi, 80)]
    face = M(lambda d, w, h: d.polygon([(x * w, y * h) for x, y in face_pts], fill=255), .5)
    ii = np.arange(W)[None, :] / W
    # light from the left (lantern) + from above (window); cheeks hollow
    fx, fy = (ii - hx) / .072, (jj - hy) / .105
    lit = np.clip(.88 - .75 * fx - .30 * fy, .14, 1.1) * np.clip(1 - .45 * (fx * fx + fy * fy) ** 2, .3, 1)
    hollow = np.exp(-(((np.abs(fx) - .62) / .22) ** 2 + ((fy - .18) / .3) ** 2))
    skin = np.array([.55, .58, .53])[None, None] * (lit[..., None] * (1 - .38 * hollow[..., None]))
    skin *= np.clip(1.15 - np.clip(fy, 0, 2) * .35, .5, 1.1)[..., None]   # jaw falls into shadow
    skin *= (.92 + .12 * _noise(W, H, 21, 1.8)[..., None])
    img = _over(img, face, skin)

    def ell(cx, cy, rx, ry, a=0.0, n=40):
        pts = []
        for t in np.linspace(0, 2 * np.pi, n):
            px, py = cx + rx * np.cos(t), cy + ry * np.sin(t)
            pts.append(rot(px, py, cx, cy, a))
        return [rot(x, y) for x, y in pts]

    # eye sockets: deep, bruised, black centres
    for ex, ey, sc in ((.505, .295, 1.0), (.568, .292, 1.08)):
        bruise = M(lambda d, w, h: d.polygon([(x * w, y * h) for x, y in ell(ex, ey, .030 * sc, .024 * sc)], fill=255), 1.6)
        img = _over(img, bruise * .75, (.16, .15, .15))
        hole = M(lambda d, w, h: d.polygon([(x * w, y * h) for x, y in ell(ex, ey + .003, .019 * sc, .019 * sc, .4)], fill=255), 1.0)
        img = _over(img, hole, (.004, .004, .005))
        drip = M(lambda d, w, h: [d.line([(rot(x, y)[0] * w, rot(x, y)[1] * h) for x, y in
                                          _bez((ex + o, ey + .012), (ex + o * 1.3, ey + .03), (ex + o * .6, ey + .045), (ex + o * 1.1, ey + .045 + L), 12)],
                                         fill=255, width=int(2 * SS)) for o, L in ((-.006, .012), (.004, .03))], 1.0)
        img = _over(img, drip * face * .8, (.05, .045, .045))
    # pin-prick pupils staring straight out, not quite level
    for ex, ey in ((.507, .2965), (.566, .2905)):
        px, py = rot(ex, ey)
        rr = np.hypot((ii - px) * W, (jj - py) * H)
        img += (np.exp(-(rr / 1.1) ** 2) * .95)[..., None] * np.array([.95, .93, .86])
    # nose: just two dark slits
    for nx in (.528, .544):
        sl = M(lambda d, w, h: d.polygon([(x * w, y * h) for x, y in ell(nx, .352, .0045, .003)], fill=255), .3)
        img = _over(img, sl * .9, (.08, .07, .07))
    # the smile: far too wide, corners pulled up to the cheekbones
    up = _bez((.468, .332), (.49, .392), (.585, .392), (.612, .326), 40)
    lo = _bez((.612, .326), (.590, .418), (.488, .420), (.468, .332), 40)
    mouth_pts = [rot(x, y) for x, y in up + lo]
    mouth = M(lambda d, w, h: d.polygon([(x * w, y * h) for x, y in mouth_pts], fill=255), .35)
    img = _over(img, mouth, (.03, .012, .012))
    # teeth: a row of small, slightly uneven, yellow-grey teeth, gums dark
    teeth = np.zeros((H, W), np.float32)
    for t in np.linspace(.06, .94, 17):
        k = int(t * 39)
        ax, ay = up[k]
        bx, by = lo[39 - k]
        tl = .55 + .25 * np.sin(t * 9)
        tx, ty = ax, ay + .004
        tw = .0042
        pts = [rot(tx - tw, ty), rot(tx + tw, ty), rot(tx + tw * .8, ty + (by - ay) * tl * .55), rot(tx - tw * .8, ty + (by - ay) * tl * .55)]
        teeth = np.maximum(teeth, M(lambda d, w, h: d.polygon([(x * w, y * h) for x, y in pts], fill=255), .15))
        pts = [rot(bx - tw, by - .003), rot(bx + tw, by - .003), rot(bx + tw * .8, by - (by - ay) * tl * .38), rot(bx - tw * .8, by - (by - ay) * tl * .38)]
        teeth = np.maximum(teeth, M(lambda d, w, h: d.polygon([(x * w, y * h) for x, y in pts], fill=255), .15))
    teeth *= mouth
    img = _over(img, teeth, np.array([.50, .47, .38]) * (.7 + .25 * lit[..., None]))
    # creases from the mouth corners up toward the eyes (the skin straining)
    for side in (0, 1):
        c0 = up[0] if side == 0 else up[-1]
        sx = -1 if side == 0 else 1
        cr = _bez(c0, (c0[0] + sx * .006, c0[1] - .02), (c0[0] + sx * .004, c0[1] - .04), (c0[0] - sx * .006, c0[1] - .058), 20)
        crm = M(lambda d, w, h: d.line([(rot(x, y)[0] * w, rot(x, y)[1] * h) for x, y in cr], fill=255, width=int(1.4 * SS)), .5)
        img = _over(img, crm * face * .7, (.22, .21, .2))
    # hair over the face: centre part, lank strands hanging across the forehead and cheeks
    def hair_front(d, w, h):
        pl = [rot(x, y) for x, y in _bez((.536, .208), (.47, .205), (.455, .27), (.463, .345))] + \
             [rot(x, y) for x, y in _bez((.468, .38), (.47, .31), (.49, .24), (.536, .222))]
        d.polygon([(x * w, y * h) for x, y in pl], fill=255)
        pr = [rot(x, y) for x, y in _bez((.536, .208), (.60, .205), (.62, .27), (.611, .33))] + \
             [rot(x, y) for x, y in _bez((.606, .37), (.60, .30), (.58, .24), (.536, .222))]
        d.polygon([(x * w, y * h) for x, y in pr], fill=255)
    hf = M(hair_front, .4)
    img = _over(img, hf * .97, (.016, .017, .02))
    r = np.random.default_rng(9)
    strands = M(lambda d, w, h: [d.line([(rot(x, y)[0] * w, rot(x, y)[1] * h) for x, y in
                                         _bez((a, .22), (a + r.uniform(-.02, .02), .30), (a + r.uniform(-.03, .03), .40), (a + r.uniform(-.04, .04), r.uniform(.42, .62)), 16)],
                                        fill=255, width=int(r.uniform(.8, 1.6) * SS))
                                 for a in list(r.uniform(.46, .49, 7)) + list(r.uniform(.585, .61, 7))], .2)
    img = _over(img, strands * .9, (.02, .02, .024))
    # sheen on the wet hair from the doorway behind
    sheen = np.clip(hb - _gblur(hb, 3), 0, 1) * 1.6 * np.clip(1 - np.abs(jj - .30) * 3, 0, 1)
    img += sheen[..., None] * np.array([.45, .28, .14])

    # composite the figure: a little smaller, standing right of centre so the lit doorway shows
    A = np.clip(np.maximum.reduce([body, hb, neck, collar, face, hf, strands]), 0, 1)
    def affine(arr, sc, dx, dy):
        # output pixel p samples input at (p - c)/sc + c - d   (c = bottom centre)
        cx, cy = W * .5, H * 1.0
        coeffs = (1 / sc, 0, cx - cx / sc - dx / sc, 0, 1 / sc, cy - cy / sc - dy / sc)
        chans = arr if arr.ndim == 3 else arr[..., None]
        out = [np.asarray(Image.fromarray(chans[..., c].astype(np.float32), 'F').transform((W, H), Image.AFFINE, coeffs, Image.BILINEAR), np.float32)
               for c in range(chans.shape[-1])]
        out = np.stack(out, -1)
        return out if arr.ndim == 3 else out[..., 0]
    figA = affine(A, .90, W * .085, 0)
    fig = affine(img, .90, W * .085, 0)
    figA = _gblur(figA, .6)
    fig = np.stack([_gblur(fig[..., c], .7) for c in range(3)], -1)
    img = room * (1 - figA[..., None]) + fig * figA[..., None]
    ii = np.arange(W)[None, :] / W

    # a long arm reaching forward, the hand pressed flat against the glass from the inside
    sleeve = M(lambda d, w, h: d.polygon([(x * w, y * h) for x, y in
                                         _bez((.47, .60), (.40, .64), (.33, .70), (.285, .80)) +
                                         _bez((.255, .79), (.30, .68), (.37, .58), (.45, .53))], fill=255), .8)
    img = _over(img, sleeve * .95, (.035, .034, .04))
    wrist = M(lambda d, w, h: d.polygon([(x * w, y * h) for x, y in
                                        [(.258, .795), (.288, .802), (.282, .76), (.262, .755)]], fill=255), .5)
    hcx, hcy = .265, .70
    palm_pts = [(hcx - .040, hcy + .060), (hcx - .028, hcy + .012), (hcx + .036, hcy + .004),
                (hcx + .046, hcy + .045), (hcx + .030, hcy + .085), (hcx - .018, hcy + .088)]
    palm = M(lambda d, w, h: d.polygon([(x * w, y * h) for x, y in palm_pts], fill=255), .6)
    fingers = np.zeros((H, W), np.float32)
    tips = []
    spec = ((-1.15, .062, hcx - .034, hcy + .040), (-.20, .118, hcx - .022, hcy + .014),
            (-.04, .132, hcx - .002, hcy + .008), (.12, .124, hcx + .018, hcy + .006), (.30, .098, hcx + .036, hcy + .012))
    for ang, ln, bx, by in spec:
        ln = ln * 1.18                      # too long
        ex, ey = bx + np.sin(ang) * ln * .70, by - np.cos(ang) * ln * (H and 1)
        tips.append((ex, ey))
        nx_, ny_ = np.cos(ang), np.sin(ang) * .7
        pts = []
        for t, wdt in ((0, .0105), (.33, .0085), (.38, .0098), (.66, .0075), (.71, .0086), (.93, .0062), (1, .0035)):
            px, py = bx + (ex - bx) * t, by + (ey - by) * t
            pts.append((px - nx_ * wdt, py - ny_ * wdt))
        for t, wdt in reversed(((0, .0105), (.33, .0085), (.38, .0098), (.66, .0075), (.71, .0086), (.93, .0062), (1, .0035))):
            px, py = bx + (ex - bx) * t, by + (ey - by) * t
            pts.append((px + nx_ * wdt, py + ny_ * wdt))
        fingers = np.maximum(fingers, M(lambda d, w, h: d.polygon([(x * w, y * h) for x, y in pts], fill=255), .35))
    handm = np.clip(np.maximum.reduce([palm, fingers, wrist]), 0, 1)
    lantern_side = np.clip(1.25 - (ii - .18) * 4.5, .35, 1.25)
    hand_col = np.array([.31, .33, .30]) * lantern_side[..., None] * np.array([1.06, 1.0, .9]) * (.82 + .25 * _noise(W, H, 31, 1.6)[..., None])
    handm = _gblur(handm, .5)
    img = _over(img, handm, hand_col)
    # knuckle creases and the blue-grey between the tendons
    img *= (1 - .45 * np.clip(handm - _gblur(handm, 1.2), 0, 1))[..., None]
    for ang, ln, bx, by in spec:
        for t in (.36, .69):
            ln2 = ln * 1.18
            px, py = bx + np.sin(ang) * ln2 * .70 * t, by - np.cos(ang) * ln2 * t
            rr = np.hypot((ii - px) * W, (jj - py) * H)
            img *= (1 - .35 * np.exp(-(rr / 1.6) ** 2) * handm)[..., None]
    # flattened, bloodless pads where it presses on the glass, greasy smears dragging down
    for (tx, ty) in tips + [(hcx + .004, hcy + .06)]:
        rr = np.hypot((ii - tx) * W, (jj - ty - .010) * H)
        img += (np.exp(-(rr / 4.5) ** 2) * .20)[..., None] * np.array([.9, .95, .95])
        smear = np.exp(-((ii - tx) * W / 3.5) ** 2) * (jj > ty) * np.exp(-np.clip(jj - ty, 0, 1) * H / 55)
        img += (smear * .05)[..., None]

    # old mirror: desilvering from the edges, foxing, smears, vignette, grain
    edge = np.minimum.reduce([ii, 1 - ii, jj * W / H, (1 - jj) * W / H]) if False else \
        np.minimum(np.minimum(ii, 1 - ii) * W, np.minimum(jj, 1 - jj) * H) / W
    fox = _noise(W, H, 41, 2.0)
    desilver = np.clip((.16 - edge) / .16, 0, 1) * np.clip((fox - .35) * 2.5, 0, 1)
    img = img * (1 - desilver[..., None] * .85) + np.array([.07, .055, .04]) * desilver[..., None] * .85
    spots = (_noise(W, H, 43, .4) > .78) & (fox > .55)
    img[spots] = img[spots] * .45 + np.array([.10, .08, .05]) * .4
    vig = np.clip(1.15 - np.hypot((ii - .5) * 1.3, (jj - .47) * 1.0) * 1.1, .25, 1)
    img *= vig[..., None]
    grime = _noise(W, H, 47, 1.0)
    img = img * (.88 + .18 * grime[..., None]) + .012
    grain = np.random.default_rng(7).normal(0, .018, (H, W, 1))
    img = np.clip(img + grain, 0, 1)
    # slight cold cast overall
    img *= np.array([.94, .98, 1.04])
    return np.clip(img, 0, 1)


def mirror_glass(W=128, H=192):
    """Dark old mirror seen unlit: green-black with a soft diagonal sheen and desilvered edges."""
    j, i = np.mgrid[0:H, 0:W].astype(np.float32)
    u, v = i / W, j / H
    base = np.array([.020, .026, .026]) * (1 + .4 * (1 - v))[..., None]
    band = np.exp(-((u * .8 + v * .55 - .55) / .10) ** 2) * .055 + np.exp(-((u * .8 + v * .55 - .78) / .03) ** 2) * .025
    img = base + band[..., None] * np.array([.85, .95, 1.0])
    edge = np.minimum(np.minimum(u, 1 - u) * W, np.minimum(v, 1 - v) * H) / W
    fox = TX.fbm(256, 44, 2.0)[:H, :W]
    des = np.clip((.18 - edge) / .18, 0, 1) * np.clip((fox - .35) * 2.5, 0, 1)
    img = img * (1 - des[..., None]) + np.array([.065, .05, .035]) * des[..., None]
    dust = TX.fbm(256, 45, 1.0)[:H, :W]
    img += (np.clip(dust - .55, 0, 1) * .05)[..., None]
    return np.clip(img, 0, 1)


def photos(n=256):
    """2x2 atlas of old sepia photographs. Cells (u0,v0 in image space, top-left origin):
    0 couple portrait (0,0)  1 old woman, eyes scratched out (.5,0)
    2 the house, 1938 (0,.5)  3 family group, one face burnt away (.5,.5)"""
    c = n // 2
    out = Image.new('RGB', (n, n))
    r = np.random.default_rng(12)

    def cell(kind):
        S = 3
        im = Image.new('RGB', (c * S, c * S), (150, 128, 96))
        d = ImageDraw.Draw(im)
        W = c * S
        e = lambda x, y, rx, ry, col: d.ellipse([(x - rx) * W, (y - ry) * W, (x + rx) * W, (y + ry) * W], fill=col)
        if kind == 0:
            d.rectangle([0, 0, W, W], fill=(118, 100, 76))
            for x, sh in ((.33, (52, 44, 36)), (.67, (40, 34, 28))):
                e(x, .95, .2, .38, sh); e(x, .38, .085, .11, (172, 148, 112)); e(x, .30, .09, .07, (40, 32, 26))
                e(x - .03, .38, .012, .008, (50, 40, 30)); e(x + .03, .38, .012, .008, (50, 40, 30))
        elif kind == 1:
            d.rectangle([0, 0, W, W], fill=(126, 108, 82))
            e(.5, .98, .32, .42, (58, 48, 38)); e(.5, .42, .13, .17, (176, 150, 116)); e(.5, .30, .15, .12, (60, 52, 46))
            e(.5, .40, .16, .2, (90, 80, 70)); e(.5, .43, .12, .16, (170, 146, 112))
            for k in range(40):           # violent scratches over the eyes
                y = .40 + r.uniform(-.03, .03)
                d.line([(.32 * W + r.uniform(-9, 9), y * W + r.uniform(-12, 12)), (.68 * W + r.uniform(-9, 9), y * W + r.uniform(-12, 12))],
                       fill=(225, 214, 190), width=2)
            e(.5, .53, .03, .01, (70, 52, 40))
        elif kind == 2:
            d.rectangle([0, 0, W, .55 * W], fill=(170, 150, 118))
            d.rectangle([0, .55 * W, W, W], fill=(96, 84, 64))
            d.polygon([(.12 * W, .5 * W), (.5 * W, .26 * W), (.88 * W, .5 * W)], fill=(70, 56, 44))
            d.rectangle([.18 * W, .5 * W, .82 * W, .78 * W], fill=(196, 178, 146))
            for x in (.28, .44, .62, .74):
                d.rectangle([x * W, .58 * W, (x + .06) * W, .68 * W], fill=(46, 40, 34))
            d.rectangle([.49 * W, .6 * W, .55 * W, .78 * W], fill=(40, 32, 26))
            e(.92, .45, .1, .2, (60, 64, 46)); e(.06, .42, .08, .22, (54, 58, 42))
        else:
            d.rectangle([0, 0, W, W], fill=(120, 104, 80))
            for k, x in enumerate((.18, .39, .61, .82)):
                hgt = .32 if k in (1, 2) else .42
                e(x, 1.0, .1, .45, (54, 46, 38)); e(x, hgt + .08, .06, .075, (170, 146, 112))
            e(.61, .40, .09, .1, (22, 16, 12)); e(.61, .40, .11, .12, (60, 40, 26))
            e(.61, .40, .075, .085, (12, 10, 8))
        im = im.resize((c, c), Image.LANCZOS)
        a = np.asarray(im, np.float32) / 255
        yy, xx = np.mgrid[0:c, 0:c] / c
        vig = np.clip(1.25 - np.hypot(xx - .5, yy - .5) * 1.5, .3, 1)
        a = a * vig[..., None]
        a += r.normal(0, .035, a.shape[:2])[..., None]
        fox = TX.fbm(c, int(r.integers(99)), 1.2)
        a = a * (1 - .25 * (fox[..., None] > .7)) + .08 * (fox[..., None] > .8)
        g = a.mean(-1, keepdims=True)
        a = g * np.array([1.08, .95, .74]) * .9 + a * .1
        return Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8))
    for k in range(4):
        out.paste(cell(k), ((k % 2) * c, (k // 2) * c))
    return np.asarray(out, np.float32) / 255


def save_all(out_dir):
    os.makedirs(out_dir, exist_ok=True)
    paths = {}
    paths['apparition'] = TX.save(apparition(), os.path.join(out_dir, 'back_apparition.png'))
    paths['glass'] = TX.save(mirror_glass(), os.path.join(out_dir, 'back_mirror_glass.png'))
    paths['photos'] = TX.save(photos(), os.path.join(out_dir, 'back_photos.png'))
    cw = TX.cobweb(256)
    im = Image.fromarray((np.clip(cw, 0, 1) * 255 + .5).astype(np.uint8), 'RGBA')
    paths['cobweb'] = os.path.join(out_dir, 'back_cobweb.png')
    im.save(paths['cobweb'], optimize=True)
    return paths


if __name__ == '__main__':
    here = os.path.dirname(os.path.abspath(__file__))
    print(save_all(os.path.join(here, '..', 'out', 'tex')))
