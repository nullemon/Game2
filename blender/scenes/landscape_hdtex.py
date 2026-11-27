"""HD texture generation for the landscape scenes (numpy + PIL only, no bpy).

* leaf atlas 2048 RGBA (mango rosettes, neem pinnate leaves, coconut frond, torn banana
  leaf, grass, shrub, dry frond, leaf litter) with per-leaf colour variation, midribs,
  veins, edge translucency and painter's-order contact shadows
* croton cluster, distant tree-line silhouettes (2 layers)
* ground composites built from the CC0 photo-scanned library (blender/assets_pbr):
    road_strip  : across-the-road strip (mud ruts / wet mud / gravel shoulders / grass verge),
                  tiles along the road (V) only
    field       : fully tileable grass field with mud + leaf-litter patches
  each = albedo (sRGB) + normal (OpenGL) + roughness, written as jpg
"""
import os, sys, math
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..'))
import textures as TX
import pbr as PBR

ATLAS_N = 2048
RECTS = {
    'broad': (0, 0, 1024, 1024),
    'fine': (1024, 0, 2048, 1024),
    'frond': (0, 1024, 2048, 1408),
    'banana': (0, 1408, 1024, 1920),
    'grass': (1024, 1408, 1536, 1920),
    'bush': (1536, 1408, 2048, 1920),
    'dry': (0, 1920, 768, 2048),
    'litter': (768, 1920, 1280, 2048),
    'fern': (1280, 1920, 2048, 2048),
}


# ------------------------------------------------------------------ painting primitives

def _win(a, cx, cy, r):
    H, W = a.shape
    x0, x1 = int(max(cx - r, 0)), int(min(cx + r + 1, W))
    y0, y1 = int(max(cy - r, 0)), int(min(cy + r + 1, H))
    return x0, x1, y0, y1


def leaf(rgb, a, cx, cy, ln, wd, ang, col, rng, shape=(.55, .85), curve=0.0, serr=0.0,
         veins=True, shadow=.38, rib=.9, edge=.35, spots=0.0, tear=0.0):
    """Paint one leaf (painter's order). shape=(p1,p2): profile t^p1 (1-t)^p2 (widest where).
    curve bends the leaf sideways, serr serrates the edge, edge = translucent rim strength."""
    r = ln + wd + 6
    x0, x1, y0, y1 = _win(a, cx, cy, r)
    if x1 <= x0 or y1 <= y0:
        return
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    dx, dy = xx - cx, yy - cy
    ca, sa = math.cos(ang), math.sin(ang)
    u = dx * ca + dy * sa
    v = -dx * sa + dy * ca
    t = u / ln
    v = v - curve * ln * t * t
    p1, p2 = shape
    tc = np.clip(t, 1e-4, 1 - 1e-4)
    tm = p1 / (p1 + p2)
    norm = tm ** p1 * (1 - tm) ** p2
    prof = wd * (tc ** p1 * (1 - tc) ** p2) / norm
    if serr:
        prof = prof * (1 - serr * (.5 + .5 * np.sin(u * 2 * math.pi / max(2.5, ln * .07))))
    if tear:
        # notches from the margin
        prof = prof * np.where(np.sin(u * .9 + cx) > 1 - tear, .35, 1.0)
    inside = np.clip(prof - np.abs(v) + .5, 0, 1) * ((t > 0) & (t < 1))
    if not inside.any():
        return
    # contact shadow of this leaf onto what is already painted
    if shadow:
        sh = np.roll(np.roll(inside, 3, 0), 2, 1)
        old = a[y0:y1, x0:x1]
        rgb[y0:y1, x0:x1] *= (1 - shadow * sh * (old > .2))[..., None]
    rel = np.abs(v) / (prof + 1e-3)
    c = np.array(col, np.float32)
    shade = (.80 + .28 * t) * (1.0 + .10 * np.sign(v))          # fold: one half catches the moon
    shade = shade * (1 - .18 * rel ** 2)
    out = c[None, None] * shade[..., None]
    # translucent rim / tip (backlit hint: lighter, yellower)
    e = np.clip((rel - .62) / .38, 0, 1) * edge + np.clip((t - .85) / .15, 0, 1) * edge * .5
    out = out * (1 + .35 * e[..., None]) + np.array([.035, .05, .0], np.float32) * e[..., None]
    if veins:
        lat = np.abs(np.sin((u - np.abs(v) * 1.1) * 2 * math.pi / max(4.0, ln * .11)))
        out = out * (1 + .07 * (lat > .93)[..., None])
    if rib:
        m = (np.abs(v) < max(.7, wd * .07)) & (t < .93)
        out = np.where(m[..., None], out * .7 + np.array([.42, .46, .25]) * .3 * rib, out)
    if spots:
        sp = (np.sin(xx * .7 + cx) * np.sin(yy * .63 + cy) > 1 - spots)
        out = np.where(sp[..., None], out * .55 + np.array([.22, .16, .07]) * .45, out)
    m = inside[..., None]
    rgb[y0:y1, x0:x1] = rgb[y0:y1, x0:x1] * (1 - m) + out * m
    a[y0:y1, x0:x1] = np.maximum(a[y0:y1, x0:x1], inside)


def line(rgb, a, p0, p1, w0, w1, col, shadow=0.0):
    H, W = a.shape
    x0, x1 = int(max(min(p0[0], p1[0]) - w0 - 3, 0)), int(min(max(p0[0], p1[0]) + w0 + 4, W))
    y0, y1 = int(max(min(p0[1], p1[1]) - w0 - 3, 0)), int(min(max(p0[1], p1[1]) + w0 + 4, H))
    if x1 <= x0 or y1 <= y0:
        return
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    d = np.array(p1, np.float32) - np.array(p0, np.float32)
    L2 = float(d @ d) + 1e-6
    t = np.clip(((xx - p0[0]) * d[0] + (yy - p0[1]) * d[1]) / L2, 0, 1)
    px, py = p0[0] + t * d[0], p0[1] + t * d[1]
    dist = np.hypot(xx - px, yy - py)
    w = w0 + (w1 - w0) * t
    inside = np.clip(w - dist + .5, 0, 1)
    if shadow:
        sh = np.roll(np.roll(inside, 2, 0), 1, 1)
        rgb[y0:y1, x0:x1] *= (1 - shadow * sh * (a[y0:y1, x0:x1] > .2))[..., None]
    sh2 = 1 - .35 * np.clip(dist / (w + 1e-3), 0, 1)   # round shading across the stick
    m = inside[..., None]
    rgb[y0:y1, x0:x1] = rgb[y0:y1, x0:x1] * (1 - m) + (np.array(col, np.float32)[None, None] * sh2[..., None]) * m
    a[y0:y1, x0:x1] = np.maximum(a[y0:y1, x0:x1], inside)


def polyline(rgb, a, pts, w0, w1, col, shadow=0.0):
    n = len(pts) - 1
    for i in range(n):
        line(rgb, a, pts[i], pts[i + 1], w0 + (w1 - w0) * i / n, w0 + (w1 - w0) * (i + 1) / n, col, shadow)


def palette(r, n, base, var=.22, yellow=.18, red=0.0):
    out = []
    for _ in range(n):
        k = r.uniform(1 - var, 1 + var)
        c = np.array(base, np.float32) / 255 * k
        c = c + np.array([.09, .07, -.02]) * r.uniform(0, yellow)
        if red and r.uniform() < red:
            c = c * .5 + np.array([.30, .12, .06]) * .5           # young bronze flush (mango)
        out.append(np.clip(c, 0, 1))
    return out


def bleed(rgb, a, iters=8):
    m = a > .3
    mean = rgb[m].mean(0) if m.any() else np.array([.15, .2, .1])
    out = rgb.copy()
    out[~m] = mean
    v = m.copy()
    for _ in range(iters):
        acc = np.zeros_like(out)
        cnt = np.zeros(v.shape, np.float32)
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            acc += np.roll(np.roll(out * v[..., None], dy, 0), dx, 1)
            cnt += np.roll(np.roll(v.astype(np.float32), dy, 0), dx, 1)
        g = (~v) & (cnt > 0)
        out[g] = acc[g] / cnt[g][:, None]
        v = v | g
    return out


# ------------------------------------------------------------------ leaf clusters

def mango_cluster(S, seed, base=(40, 62, 28), n_twigs=44, scale=1.0, red=.04):
    """Rosettes of long lanceolate leaves at twig tips (mango / jackfruit / banyan read)."""
    r = np.random.default_rng(seed)
    rgb = np.zeros((S, S, 3), np.float32)
    a = np.zeros((S, S), np.float32)
    c = S / 2
    rad = S * .40
    cols = palette(r, 32, base, .25, .2, red)
    twigs = []
    for i in range(n_twigs):
        ang = r.uniform(0, 2 * math.pi)
        lim = rad * (.72 + .28 * math.sin(ang * 3 + seed) * math.sin(ang * 5 + 1.3))
        d = lim * math.sqrt(r.uniform(.05, 1)) * .92
        tip = (c + math.cos(ang) * d, c + math.sin(ang) * d * .92)
        twigs.append((d, ang, tip))
    twigs.sort(key=lambda t: -t[0] * (1 if math.sin(t[1]) < 0 else .6))   # back (top) ones first
    for k, (d, ang, tip) in enumerate(twigs):
        start = (c + r.uniform(-.06, .06) * S, c + S * .1)
        mid = ((start[0] + tip[0]) / 2 + r.normal(0, 6), (start[1] + tip[1]) / 2 + r.normal(0, 6))
        polyline(rgb, a, [start, mid, tip], 4.2 * scale, 1.6 * scale, (.17, .13, .10), shadow=.25)
        depth = k / len(twigs)                        # 0 = back, 1 = front
        nl = r.integers(7, 12)
        for j in range(nl):
            la = ang + r.uniform(-1.6, 1.6)
            ln = r.uniform(90, 135) * scale * (.8 + .3 * r.uniform())
            wd = ln * r.uniform(.12, .16)
            col = cols[r.integers(len(cols))] * (.55 + .5 * depth) * r.uniform(.85, 1.1)
            if r.uniform() < .05:
                col = np.array([.33, .27, .12]) * (.6 + .4 * depth)          # yellowing old leaf
            leaf(rgb, a, tip[0] + r.normal(0, 4), tip[1] + r.normal(0, 4), ln, wd, la, col, r,
                 shape=(.62, .95), curve=r.uniform(-.18, .18), spots=.02 if r.uniform() < .2 else 0)
        # a few leaves further back along the twig
        for j in range(r.integers(2, 5)):
            f = r.uniform(.35, .8)
            p = (start[0] + (tip[0] - start[0]) * f, start[1] + (tip[1] - start[1]) * f)
            la = ang + r.choice([-1, 1]) * r.uniform(.6, 1.4)
            ln = r.uniform(75, 115) * scale
            col = cols[r.integers(len(cols))] * (.5 + .45 * depth)
            leaf(rgb, a, p[0], p[1], ln, ln * .14, la, col, r, shape=(.62, .95), curve=r.uniform(-.2, .2))
    return rgb, a


def pinnate_cluster(S, seed, base=(42, 66, 30), n=40, leaflet=(36, 52), serr=.22):
    """Neem / tamarind: pinnately compound leaves (curved rachis + serrated sickle leaflets)."""
    r = np.random.default_rng(seed)
    rgb = np.zeros((S, S, 3), np.float32)
    a = np.zeros((S, S), np.float32)
    c = S / 2
    rad = S * .45
    cols = palette(r, 20, base, .22, .25)
    stems = []
    for i in range(n):
        ang = r.uniform(0, 2 * math.pi)
        d0 = rad * r.uniform(0, .55)
        p0 = (c + math.cos(ang) * d0, c + math.sin(ang) * d0)
        L = r.uniform(130, 230)
        stems.append((d0 * (1 if math.sin(ang) < 0 else .7), p0, L, ang + r.uniform(-1.2, 1.2)))
    stems.sort(key=lambda s: -s[0])
    # twigs below everything
    for _, p0, L, da in stems[::3]:
        line(rgb, a, (c, c + S * .08), p0, 4, 2, (.16, .12, .09))
    for k, (_, p0, L, da) in enumerate(stems):
        depth = k / len(stems)
        bend = r.uniform(-1.0, 1.0)
        pts = []
        for j in range(9):
            t = j / 8
            aa = da + bend * t
            if j == 0:
                pts.append(p0)
            else:
                q = pts[-1]
                pts.append((q[0] + math.cos(aa) * L / 8, q[1] + math.sin(aa) * L / 8))
        # clip to the crown radius
        keep = [p for p in pts if math.hypot(p[0] - c, p[1] - c) < rad]
        if len(keep) < 3:
            continue
        pts = keep
        polyline(rgb, a, pts, 1.6, .8, (.20, .22, .11))
        col = cols[r.integers(len(cols))] * (.55 + .5 * depth)
        npair = len(pts) * 2
        for j in range(1, npair):
            t = j / npair
            i0 = int(t * (len(pts) - 1))
            f = t * (len(pts) - 1) - i0
            q0, q1 = pts[i0], pts[min(i0 + 1, len(pts) - 1)]
            px, py = q0[0] + (q1[0] - q0[0]) * f, q0[1] + (q1[1] - q0[1]) * f
            sa = math.atan2(q1[1] - q0[1], q1[0] - q0[0])
            ll = r.uniform(*leaflet) * (1 - .35 * t)
            for s in (-1, 1):
                leaf(rgb, a, px, py, ll, ll * .2, sa + s * r.uniform(.75, 1.05), col * r.uniform(.85, 1.12), r,
                     shape=(.45, .9), curve=.22 * s, serr=serr, rib=.6, shadow=.3)
        # terminal leaflet
        q = pts[-1]
        leaf(rgb, a, q[0], q[1], leaflet[0], leaflet[0] * .2, da + bend, col, r, shape=(.45, .9), serr=serr)
    return rgb, a


def shrub_cluster(S, seed, base=(42, 60, 30), n=520, ln=(30, 48)):
    r = np.random.default_rng(seed)
    rgb = np.zeros((S, S, 3), np.float32)
    a = np.zeros((S, S), np.float32)
    c = S / 2
    rad = S * .45
    cols = palette(r, 24, base, .25, .2)
    for i in range(16):
        ang = r.uniform(0, 2 * math.pi)
        d = rad * r.uniform(.4, .85)
        line(rgb, a, (c + r.normal(0, 8), c + S * .2), (c + math.cos(ang) * d, c + math.sin(ang) * d * .8), 3, 1, (.15, .12, .09))
    pts = []
    for i in range(n):
        ang = r.uniform(0, 2 * math.pi)
        lim = rad * (.75 + .25 * math.sin(ang * 4 + seed) * math.sin(ang * 7 + 2))
        d = lim * math.sqrt(r.uniform(0, 1))
        pts.append((d, ang))
    pts.sort(key=lambda p: (math.sin(p[1]) < 0, -p[0]))
    for k, (d, ang) in enumerate(pts):
        x, y = c + math.cos(ang) * d, c + math.sin(ang) * d * .9
        depth = (.5 + .5 * d / rad) * (.75 + .25 * k / n)
        col = cols[r.integers(len(cols))] * depth
        l = r.uniform(*ln)
        leaf(rgb, a, x, y, l, l * r.uniform(.26, .34), ang + r.uniform(-1, 1), col, r, shape=(.7, .75),
             curve=r.uniform(-.15, .15), rib=.5, shadow=.32, veins=False)
    return rgb, a


def frond_tex(W, H, seed, base=(60, 78, 34), dry=False):
    """Coconut frond, base at left. Leaflets angle toward the tip, droop, some broken/split."""
    r = np.random.default_rng(seed)
    rgb = np.zeros((H, W, 3), np.float32)
    a = np.zeros((H, W), np.float32)
    cy = H / 2
    if dry:
        base = (96, 74, 44)
    cols = palette(r, 14, base, .18, .35)
    x0, x1 = W * .01, W - W * .006
    n = int(W / 13)
    s_ = H / 384
    for i in range(n):
        t = i / n
        x = x0 + (x1 - x0) * t
        Lmax = (H / 2 - 4 * s_) * (math.sin(math.pi * (.06 + .94 * t)) ** .5)
        for s in (-1, 1):
            if r.uniform() < (.05 if not dry else .18):
                continue
            L = Lmax * r.uniform(.84, 1.0)
            broken = r.uniform() < (.07 if not dry else .2)
            if broken:
                L *= r.uniform(.3, .6)
            ang = s * (math.pi / 2 - .78 - .25 * t) + r.uniform(-.07, .07)
            ln = L / max(math.sin(abs(ang)), .3)
            col = cols[r.integers(len(cols))] * (.72 + .35 * t) * r.uniform(.9, 1.08)
            if not dry and r.uniform() < .08:
                col = col * .6 + np.array([.30, .25, .1]) * .4
            leaf(rgb, a, x, cy + s * 2 * s_, ln, (6.5 - 2.5 * t) * s_, ang, col, r, shape=(.25, .5),
                 curve=s * .06, rib=1.0, shadow=.22, edge=.45, veins=False)
            if not dry and not broken and r.uniform() < .5:
                # brown dry tip
                tx = x + math.cos(ang) * ln * .9
                ty = cy + math.sin(ang) * ln * .9
                leaf(rgb, a, tx, ty, ln * .1, 2.2 * s_, ang, np.array([.30, .25, .12]), r, shape=(.3, .6),
                     shadow=0, rib=0, veins=False)
    polyline(rgb, a, [(x0 - 8, cy), (x0 + (x1 - x0) * .5, cy), (x1, cy)], 7 * s_, 1.5 * s_,
             (.34, .33, .18) if not dry else (.36, .28, .16))
    return rgb, a


def banana_tex(W, H, seed):
    """Banana leaf, base at left: midrib, parallel veins, wind tears to the midrib, dry edges."""
    r = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    t = (xx - 10) / (W - 22)
    cy = H / 2
    tc = np.clip(t, 0, 1)
    prof = (H / 2 - 8) * np.clip(np.sin(tc * math.pi), 0, 1) ** .28 * (1 - .15 * tc)
    edgen = TX.fbm(1024, seed + 3, 2.4)[:H, :W]
    prof = prof * (.94 + .08 * edgen)
    v = yy - cy
    side = np.sign(v)
    inside = np.clip(prof - np.abs(v) + .5, 0, 1) * ((t > 0) & (t < 1))
    tone = TX.fbm(1024, seed, 2.6)[:H, :W]
    rel = np.abs(v) / (prof + 1e-3)
    base = np.array([62, 96, 36], np.float32) / 255
    veins = .92 + .08 * np.sin((xx + np.abs(v) * 1.35) * .75)
    rgb = base[None, None] * (veins * (.72 + .4 * tone) * (1 + .08 * side) * (1 - .15 * rel))[..., None]
    rgb = rgb * (1 + .3 * np.clip((rel - .7) / .3, 0, 1))[..., None] + np.array([.03, .045, 0]) * np.clip((rel - .7) / .3, 0, 1)[..., None]
    rib = np.abs(v) < 5 + 4 * (1 - tc)
    rgb[rib] = np.array([.44, .52, .28]) * (.85 + .2 * tone[rib])[:, None]
    # brown necrotic margin + dry patches
    dry = (rel > (.9 + .09 * tone)) | ((tone > .8) & (rel > .45))
    rgb[dry] = rgb[dry] * .3 + np.array([.38, .29, .14]) * .7
    a = inside.copy()
    # tears: from the margin toward the midrib along the vein direction (veins run ~ +- 55 deg)
    for i in range(22):
        x = r.uniform(.12, .96) * W
        s = r.choice([-1, 1])
        depth = r.uniform(.45, .99)
        w = r.uniform(1.5, 5.5)
        jit = 0.0
        for k in range(int(H / 2)):
            yv = s * (H / 2 - k)
            if abs(yv) < (H / 2) * (1 - depth) + 5:
                break
            jit = jit * .8 + r.normal(0, .6)
            f = abs(yv) / (H / 2)
            xv = x + abs(yv) * .72 + jit
            ww = w * (.25 + .9 * f * f)
            ix, iy = int(xv), int(cy + yv)
            if 0 <= iy < H:
                a[iy, max(int(xv - ww), 0):max(min(int(xv + ww) + 1, W), 0)] = 0
    return rgb.astype(np.float32), a.astype(np.float32)


def grass_tex(S, seed, n=120):
    r = np.random.default_rng(seed)
    rgb = np.zeros((S, S, 3), np.float32)
    a = np.zeros((S, S), np.float32)
    blades = []
    for i in range(n):
        bx = S / 2 + r.normal(0, S * .11)
        h = r.uniform(.35, .97) * S
        lean = r.normal(0, S * .17)
        blades.append((h, bx, lean))
    blades.sort(key=lambda b: -b[0])
    for h, bx, lean in blades:
        g = r.uniform()
        col = np.array([.12 + .1 * g, .2 + .12 * g, .07 + .05 * g]) * r.uniform(.8, 1.15)
        if r.uniform() < .18:
            col = np.array([.34, .30, .16]) * r.uniform(.8, 1.1)          # dry blade
        pts = []
        for k in range(9):
            t = k / 8
            pts.append((bx + lean * t * t + math.sin(t * 3 + bx) * 3, S - 2 - h * t))
        w = r.uniform(3.0, 5.5)
        for k in range(8):
            t = k / 8
            c2 = col * (.45 + .75 * t)            # dark at the roots, lighter tips
            line(rgb, a, pts[k], pts[k + 1], w * (1 - t) + .7, w * (1 - (k + 1) / 8) + .6, c2, shadow=.15)
        if r.uniform() < .08:
            # seed head
            p = pts[-1]
            for k in range(6):
                leaf(rgb, a, p[0] + r.normal(0, 2), p[1] + k * 4, 14, 3, -math.pi / 2 + r.normal(0, .5),
                     np.array([.36, .32, .2]), r, shadow=0, rib=0, veins=False)
    return rgb, a


def fern_tex(W, H, seed):
    """Low weedy undergrowth strip (ground cover band), roots at the bottom."""
    r = np.random.default_rng(seed)
    rgb = np.zeros((H, W, 3), np.float32)
    a = np.zeros((H, W), np.float32)
    cols = palette(r, 12, (44, 64, 30), .25, .25)
    for i in range(int(W / 6)):
        x = r.uniform(0, W)
        ang = -math.pi / 2 + r.normal(0, .55)
        ln = r.uniform(.35, .95) * H
        col = cols[r.integers(len(cols))] * r.uniform(.6, 1.05)
        leaf(rgb, a, x, H - 1, ln, ln * r.uniform(.08, .16), ang, col, r, shape=(.5, .8), curve=r.uniform(-.25, .25),
             serr=.15 if r.uniform() < .4 else 0, shadow=.3)
    return rgb, a


def litter_tex(W, H, seed):
    """Scattered fallen leaves (ground decal cards)."""
    r = np.random.default_rng(seed)
    rgb = np.zeros((H, W, 3), np.float32)
    a = np.zeros((H, W), np.float32)
    pal = [np.array(c) for c in ((.30, .20, .10), (.36, .27, .12), (.22, .16, .09), (.28, .26, .12), (.18, .2, .1))]
    for i in range(int(W * H / 260)):
        x, y = r.uniform(8, W - 8), r.uniform(8, H - 8)
        ln = r.uniform(14, 30)
        leaf(rgb, a, x, y, ln, ln * r.uniform(.2, .32), r.uniform(0, 2 * math.pi), pal[r.integers(len(pal))] * r.uniform(.7, 1.1),
             r, shape=(.6, .8), curve=r.uniform(-.3, .3), shadow=.4, spots=.05, edge=.1)
    # fade alpha toward the border so cards never show edges
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    k = np.minimum(np.minimum(xx, W - 1 - xx) / (H * .3), np.minimum(yy, H - 1 - yy) / (H * .3))
    a = a * (np.clip(k, 0, 1) > np.random.default_rng(seed + 1).uniform(0, 1, a.shape) * .6)
    return rgb, a.astype(np.float32)


def leaf_atlas(path, croton_path=None):
    N = ATLAS_N
    rgb = np.zeros((N, N, 3), np.float32)
    a = np.zeros((N, N), np.float32)
    parts = {
        'broad': mango_cluster(1024, 3),
        'fine': pinnate_cluster(1024, 5, n=72),
        'frond': frond_tex(2048, 384, 7),
        'banana': banana_tex(1024, 512, 9),
        'grass': grass_tex(512, 11),
        'bush': shrub_cluster(512, 13),
        'dry': frond_tex(768, 128, 17, dry=True),
        'litter': litter_tex(512, 128, 19),
        'fern': fern_tex(768, 128, 23),
    }
    for k, (c, al) in parts.items():
        x0, y0, x1, y1 = RECTS[k]
        assert c.shape[:2] == (y1 - y0, x1 - x0), (k, c.shape)
        if k == 'bush':
            c = c * .65          # shrubs sit in dark corners (QA): keep their vc-lit leaves below the ground
        rgb[y0:y1, x0:x1] = bleed(c, al)
        a[y0:y1, x0:x1] = al
    rgb = np.clip(rgb, 0, 1)
    img = np.concatenate([rgb, a[..., None]], -1)
    _save_rgba((img * 255 + .5).astype(np.uint8), path)
    return path


def croton_tex(path, S=512):
    r = np.random.default_rng(29)
    rgb = np.zeros((S, S, 3), np.float32)
    a = np.zeros((S, S), np.float32)
    c = S / 2
    rad = S * .44
    pal = [np.array(p) for p in ((.46, .10, .06), (.58, .42, .08), (.16, .26, .09), (.40, .17, .05), (.30, .32, .08))]
    pts = []
    for i in range(170):
        ang = r.uniform(0, 2 * math.pi)
        d = rad * math.sqrt(r.uniform(.05, 1))
        pts.append((d, ang))
    pts.sort(key=lambda p: (math.sin(p[1]) < 0, -p[0]))
    for k, (d, ang) in enumerate(pts):
        x, y = c + math.cos(ang) * d * .8, c + math.sin(ang) * d * .8
        ln = r.uniform(70, 110)
        col = pal[r.integers(len(pal))] * (.55 + .45 * k / len(pts))
        leaf(rgb, a, x, y, ln, ln * r.uniform(.13, .2), ang + r.uniform(-.7, .7), col, r, shape=(.6, .85),
             curve=r.uniform(-.25, .25), rib=1.6, shadow=.4, spots=.06)
    col = bleed(np.clip(rgb * .45, 0, 1).astype(np.float32), a)      # QA: crotons darkened
    img = np.concatenate([col, a[..., None]], -1)
    _save_rgba((np.clip(img, 0, 1) * 255 + .5).astype(np.uint8), path)
    return path


def treeline_tex(path, W=2048, H=512, seed=21):
    """Horizontally tileable distant tree line: two layers of leafy crowns + palms."""
    r = np.random.default_rng(seed)
    rgb = np.zeros((H, W, 3), np.float32)
    a = np.zeros((H, W), np.float32)
    xs = np.arange(W)

    def crowns(n, hlo, hhi, rlo, rhi, col, k):
        top = np.full(W, float(H))
        for i in range(n):
            cx, rad = r.uniform(0, W), r.uniform(rlo, rhi)
            hgt = H * r.uniform(hlo, hhi)
            for j in range(18):                      # crown = union of round leafy masses
                bx = cx + r.normal(0, rad * .5)
                br = rad * r.uniform(.35, .6)
                by = H - hgt + br * .6 + abs(bx - cx) / rad * br * .8 + r.normal(0, rad * .12)
                d = np.minimum(np.abs(xs - bx), W - np.abs(xs - bx))
                cap = by - np.sqrt(np.clip(br * br - d * d, 0, None))
                top = np.where(d < br, np.minimum(top, cap), top)
        ry = np.arange(H)[:, None]
        edge = (TX.fbm(W, seed + 11 + k, 1.1)[:H, :W] - .5) * 26
        m = (ry - top[None, :] > edge).astype(np.float32)
        tone = TX.fbm(W, seed + 7 + k, 2.0)[:H, :W]
        c = np.array(col, np.float32)[None, None] * (.75 + .45 * tone)[..., None]
        g = np.clip((ry - top[None, :]) / 140, 0, 1)
        c = c * (1.15 - .35 * g)[..., None]
        mm = m[..., None]
        rgb[:] = rgb * (1 - mm) + c * mm
        a[:] = np.maximum(a, m)

    crowns(26, .5, .85, 60, 120, (.12, .16, .14), 1)      # back layer: taller, paler
    crowns(34, .25, .55, 45, 95, (.08, .11, .09), 2)      # front layer: darker
    for i in range(10):          # palms poking out
        cx = r.uniform(0, W)
        hgt = r.uniform(.6, .95) * H
        lean = r.uniform(-30, 30)
        tip = (cx + lean, H - hgt)
        polyline(rgb, a, [(cx, H), (cx + lean * .3, H - hgt * .5), tip], 4.5, 2.6, (.09, .11, .1))
        for k in range(12):
            ang = -math.pi / 2 + (k - 5.5) * .42 + r.uniform(-.12, .12)
            L = r.uniform(48, 75)
            pts = [tip]
            for j in range(1, 6):
                t = j / 5
                pts.append((tip[0] + math.cos(ang) * L * t, tip[1] + math.sin(ang) * L * t * .55 + L * .55 * t * t))
            polyline(rgb, a, pts, 3.5, .8, (.09, .12, .1))
            for j in range(1, 5):
                p = pts[j]
                for s in (-1, 1):
                    line(rgb, a, p, (p[0] + s * 6 + math.cos(ang) * 4, p[1] + 12), 1.4, .4, (.09, .12, .1))
    rgb = bleed(rgb, a)
    img = np.concatenate([np.clip(rgb, 0, 1), a[..., None]], -1)
    _save_rgba((img * 255 + .5).astype(np.uint8), path)
    return path


# ------------------------------------------------------------------ ground composites

def _load(key, tile_px, reps_u, reps_v, tint=None):
    """Photo maps for key, each tile resized to tile_px, tiled reps -> arrays."""
    p = PBR.paths(key, '2k')
    out = {}
    for m in ('albedo', 'normal', 'rough', 'ao'):
        if not p[m]:
            continue
        im = Image.open(p[m]).convert('RGB' if m in ('albedo', 'normal') else 'L')
        im = im.resize((tile_px, tile_px), Image.LANCZOS)
        arr = np.asarray(im).astype(np.float32) / 255
        arr = np.tile(arr, (reps_v, reps_u) + ((1,) if arr.ndim == 3 else ()))
        out[m] = arr
    t = tint if tint is not None else PBR.PBR[key].get('tint')
    if t is not None:
        out['albedo'] = out['albedo'] * np.array(t, np.float32)[None, None]
    if 'ao' in out:
        out['albedo'] = out['albedo'] * (.55 + .45 * out['ao'])[..., None]
    out['normal'] = out['normal'] * 2 - 1
    return out


def _fit(arr, W, H):
    if arr.shape[1] == W and arr.shape[0] == H:
        return arr
    if arr.ndim == 2:
        return np.asarray(Image.fromarray(arr.astype(np.float32), 'F').resize((W, H), Image.BILINEAR))
    return np.stack([np.asarray(Image.fromarray(arr[..., c].astype(np.float32), 'F').resize((W, H), Image.BILINEAR))
                     for c in range(arr.shape[2])], -1)


def _src(key, W, H, mu, mv, tint=None, scale=1.0):
    """Maps for `key` covering mu x mv metres at W x H px; tile count along V integral (tileable)."""
    m = PBR.PBR[key]['meters'] * scale
    rv = max(1, int(round(mv / m)))
    ru = max(1, int(round(mu / m)))
    tile = int(round(H / rv))
    d = _load(key, tile, ru, rv, tint)
    return {k: _fit(v, W, H) for k, v in d.items()}


def _mix(layers, weights):
    """layers: list of map dicts; weights: list of HxW arrays (normalised here)."""
    ws = np.stack(weights, 0)
    ws = ws / np.maximum(ws.sum(0, keepdims=True), 1e-4)
    out = {}
    for k in ('albedo', 'normal', 'rough'):
        acc = 0
        for L, w in zip(layers, ws):
            v = L[k]
            acc = acc + (v * (w[..., None] if v.ndim == 3 else w))
        out[k] = acc
    n = out['normal']
    out['normal'] = n / np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-4)
    return out


def _save_maps(d, prefix):
    """albedo at full size (q86); normal + roughness at half size (1k) to keep the HD glb small."""
    a = np.clip(d['albedo'], 0, 1)
    n = np.clip(d['normal'] * .5 + .5, 0, 1)
    r = np.clip(d['rough'], 0, 1)
    pa, pn, pr = prefix + '_albedo.jpg', prefix + '_normal.jpg', prefix + '_rough.jpg'
    H, W = a.shape[:2]
    Image.fromarray((a * 255 + .5).astype(np.uint8)).save(pa, quality=86, optimize=True)
    Image.fromarray((n * 255 + .5).astype(np.uint8)).resize((W // 2, H // 2), Image.LANCZOS).save(pn, quality=88, optimize=True)
    Image.fromarray((r * 255 + .5).astype(np.uint8)).resize((W // 2, H // 2), Image.LANCZOS).save(pr, quality=86, optimize=True)
    return {'albedo': pa, 'normal': pn, 'rough': pr}


def _save_rgba(img, path):
    """RGBA uint8 -> png with hard alpha and 5-bit colour (foliage hides it; ~half the bytes)."""
    img = img.copy()
    img[..., 3] = np.where(img[..., 3] > 127, 255, 0)
    img[..., :3] = (img[..., :3] // 8) * 8 + 4
    img[img[..., 3] == 0, :3] = (img[img[..., 3] == 0, :3] // 32) * 32 + 16
    Image.fromarray(img, 'RGBA').save(path, optimize=True)


def _ss(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def field_maps(prefix, N=2048, meters=8.0, seed=51):
    """Tileable wet grass field with mud and leaf-litter patches."""
    if os.path.exists(prefix + '_albedo.jpg') and not os.environ.get('RETEX'):
        return {k: f'{prefix}_{k}.jpg' for k in ('albedo', 'normal', 'rough')}
    grass = _src('grass_ground', N, N, meters, meters, tint=(.78, .86, .70))
    mud = _src('mud_wet', N, N, meters, meters, tint=(.8, .72, .64))
    litter = _src('leaves_ground', N, N, meters, meters, tint=(.62, .56, .48))
    n1 = TX.fbm(N, seed, 3.2)
    n2 = TX.fbm(N, seed + 1, 3.0)
    n3 = TX.fbm(N, seed + 2, 1.6)
    w_mud = _ss(.66, .78, n1) * (.5 + .5 * n3)
    w_lit = _ss(.68, .8, n2) * .7
    w_grass = 1 - np.maximum(w_mud, w_lit) * .9
    d = _mix([grass, mud, litter], [w_grass, w_mud, w_lit])
    d['albedo'] = d['albedo'] * (.85 + .3 * n3)[..., None]
    d['rough'] = np.maximum(d['rough'] * (1 - .2 * w_mud), .5)
    return _save_maps(d, prefix)


ROAD_W = 12.0      # metres across the strip (u = -6 .. 6 from the road centre line)
ROAD_L = 12.0      # metres along the road per tile


def _n1d(N, seed, beta=2.4):
    """Periodic 1-D noise along V (column vector -0.5..0.5)."""
    v = TX.fbm(N, seed, beta)[:, 7]
    v = (v - v.min()) / max(v.max() - v.min(), 1e-6)
    return (v - .5)[:, None].astype(np.float32)


def road_maps(prefix, W=2048, H=2048, seed=61):
    """Across-the-road strip: u = 0..1 maps to -6..+6 m from the centre line, V tiles along the road."""
    if os.path.exists(prefix + '_albedo.jpg') and not os.environ.get('RETEX'):
        return {k: f'{prefix}_{k}.jpg' for k in ('albedo', 'normal', 'rough')}
    tracks = _src('mud_tracks', W, H, ROAD_W, ROAD_L, tint=(.92, .78, .66))
    wet = _src('mud_wet', W, H, ROAD_W, ROAD_L, tint=(.86, .76, .66))
    pud = _src('mud_puddles_ground', W, H, ROAD_W, ROAD_L, tint=(.9, .8, .7))
    grav = _src('gravel', W, H, ROAD_W, ROAD_L, tint=(.86, .76, .70))
    grass = _src('grass_ground', W, H, ROAD_W, ROAD_L, tint=(.78, .86, .70))
    litter = _src('leaves_ground', W, H, ROAD_W, ROAD_L, tint=(.62, .56, .48))
    u = (np.arange(W, dtype=np.float32) / W - .5) * ROAD_W
    U = np.broadcast_to(u[None, :], (H, W)).astype(np.float32)
    n1 = TX.fbm(max(W, H), seed, 2.6)[:H, :W]
    n2 = TX.fbm(max(W, H), seed + 1, 2.2, aniso=(1, .3))[:H, :W]      # streaks along the road
    n3 = TX.fbm(max(W, H), seed + 2, 1.8)[:H, :W]
    n4 = TX.fbm(max(W, H), seed + 3, 3.2)[:H, :W]                     # big blobs
    # left / right edges wander independently along the road
    eL, eR = _n1d(H, seed + 4), _n1d(H, seed + 5)
    gL, gR = _n1d(H, seed + 6), _n1d(H, seed + 7)
    side = U > 0
    edge = np.where(side, 2.15 + 1.0 * eR, 2.15 + 1.0 * eL) + .45 * (n1 - .5) + .2 * (n4 - .5)
    gedge = np.maximum(np.where(side, 2.6 + 1.1 * gR, 2.6 + 1.1 * gL) + .5 * (n3 - .5), edge + .1)
    AU = np.abs(U)
    # ruts (the geometry has them at |u| = .72): wet, dark, puddly, wobbling a little
    wob = .06 * np.where(side, eR, eL)
    rut = np.exp(-((AU - .72 - wob) / (.17 + .1 * n2)) ** 2)
    blobs = _ss(.55, .7, n4)
    w_pud = rut * (.5 + .8 * n1) + blobs * (AU < edge) * .9
    body = 1 - _ss(edge - .15, edge + .25, AU)
    w_tracks = body * (.35 + .9 * n2) * (1 - .6 * blobs)
    w_wet = body * (.3 + .9 * (1 - n2)) * (.5 + .6 * n3)
    hump = np.exp(-(U / .24) ** 2) * _ss(.42, .6, n1)
    shoulder = np.exp(-((AU - edge) / .32) ** 2) * (.5 + .7 * n1)
    w_grav = np.maximum(shoulder, body * _ss(.68, .82, n3) * .8)
    verge = _ss(gedge - .2, gedge + .35, AU)
    ditch = np.exp(-((AU - 3.25) / .42) ** 2) * verge * (.4 + .6 * n1)
    tufts = _ss(.62, .72, n4 * .5 + n1 * .5) * (AU > edge - .4)       # grass creeping into the shoulder
    w_grass = verge * (1 - .5 * ditch) + hump * 1.1 + tufts * .9
    w_lit = verge * _ss(.6, .75, n2) * .6
    w_mudv = verge * (ditch * 1.2 + _ss(.64, .8, n3) * .45)
    d = _mix([tracks, wet, pud, grav, grass, litter, wet],
             [w_tracks, w_wet, w_pud * 1.3, w_grav * 1.1, w_grass * 1.3, w_lit, w_mudv])
    wetness = np.clip(rut * .8 + ditch * .6 + body * .2 + blobs * body * .5, 0, 1)
    d['albedo'] = d['albedo'] * (1 - .3 * wetness)[..., None] * (.85 + .3 * n3)[..., None]
    d['rough'] = np.maximum(d['rough'] * (1 - .25 * wetness), .56 - .16 * wetness)
    return _save_maps(d, prefix)


def milestone_tex(path, W=256, H=512):
    """Painted face of a roadside milestone: saffron cap band, white body, black lettering."""
    if os.path.exists(path) and not os.environ.get('RETEX'):
        return path
    r = np.random.default_rng(81)
    img = np.ones((H, W, 3), np.float32) * np.array([.78, .77, .72])
    cap = int(H * .3)
    img[:cap] = np.array([.80, .42, .12])
    grime = TX.fbm(512, 83, 2.2)[:H, :W]
    streak = TX.fbm(512, 85, 2.0, aniso=(6, 1))[:H, :W]
    img = img * (.72 + .3 * grime)[..., None] * (1 - .25 * _ss(.55, .8, streak) * np.linspace(.3, 1, H)[:, None])[..., None]
    moss = _ss(.62, .78, TX.fbm(512, 87, 2.4)[:H, :W]) * np.linspace(0, 1, H)[:, None] ** 2
    img = img * (1 - moss[..., None]) + np.array([.22, .26, .14]) * moss[..., None]
    pil = Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8))
    dr = ImageDraw.Draw(pil)
    try:
        f1 = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 46)
        f2 = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 64)
        f3 = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 34)
    except OSError:
        f1 = f2 = f3 = ImageFont.load_default()
    dr.text((W / 2, cap * .55), 'MH SH', fill=(40, 26, 18), font=f3, anchor='mm')
    dr.text((W / 2, cap + 70), 'KARANJ', fill=(28, 28, 26), font=f1, anchor='mm')
    dr.text((W / 2, cap + 125), 'WADI', fill=(28, 28, 26), font=f1, anchor='mm')
    dr.text((W / 2, cap + 215), '2', fill=(28, 28, 26), font=f2, anchor='mm')
    dr.text((W / 2, cap + 280), 'KM', fill=(28, 28, 26), font=f3, anchor='mm')
    arr = np.asarray(pil).astype(np.float32) / 255
    # chipped paint: let the grime through the letters a bit
    arr = arr * (.9 + .1 * grime[..., None])
    TX.save(arr, path)
    return path


if __name__ == '__main__':
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, '..', 'out', 'tex')
    os.makedirs(out, exist_ok=True)
    import time
    t = time.time()
    leaf_atlas(os.path.join(out, 'ls_hd_leaves.png'))
    print('atlas', time.time() - t)
    croton_tex(os.path.join(out, 'ls_hd_croton.png'))
    treeline_tex(os.path.join(out, 'ls_hd_treeline.png'))
    print('tex', time.time() - t)
