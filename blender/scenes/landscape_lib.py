"""Shared helpers for the two landscape scenes (landscape_road, landscape_house).

* leaf / frond / grass cut-out atlas + distant tree-line silhouette (RGBA png, numpy)
* Acc: a tiny mesh accumulator (one object per material, custom or world UVs)
* vegetation builders: skin-trunk trees with leaf-card canopies, palms, bananas, bushes, grass
* ground height shared by both files (the seams at z=8.45 / |x|=9.4 line up)
* shadow-only proxies for the house + compound walls (not exported)
* fogged preview renders (game-like exp2 fog from the depth pass)
"""
import sys, os, math
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import bl
import bpy
import numpy as np
from mathutils import Vector, Matrix
import textures as TX
from PIL import Image

TEX = bl.TEX_DIR
PREV = os.path.join(bl.WORK, 'previews')
FOG_COLOR = (0x26 / 255, 0x35 / 255, 0x42 / 255)
FOG_DENSITY = .047
SEAM_Z = 8.45          # road scene ground starts here; house scene ground ends here

# ------------------------------------------------------------------ smooth helpers


def sstep(a, b, x):
    t = min(max((x - a) / (b - a), 0.0), 1.0)
    return t * t * (3 - 2 * t)


def gauss(x, s):
    return math.exp(-(x / s) ** 2)


# ------------------------------------------------------------------ textures

# atlas rects in pixels (x0, y0, x1, y1), y from the top of the png
ATLAS_N = 1024
RECTS = {
    'broad': (0, 0, 512, 512),       # mango / banyan / bush leaf cluster
    'fine': (512, 0, 1024, 512),     # neem / tamarind / rain-tree feathery cluster
    'frond': (0, 512, 1024, 768),    # coconut frond, base at left
    'banana': (0, 768, 512, 1024),   # banana leaf, base at left
    'grass': (512, 768, 768, 1024),  # grass clump, roots at the bottom
    'bush': (768, 768, 1024, 1024),  # small-leaf shrub cluster
}


def uvrect(key):
    if key == 'all':
        return (.004, .004, .996, .996)
    x0, y0, x1, y1 = RECTS[key]
    n = ATLAS_N
    pad = 1.5 / n
    return (x0 / n + pad, 1 - y1 / n + pad, x1 / n - pad, 1 - y0 / n - pad)


def _leaf_stamp(rgb, a, cx, cy, ln, wd, ang, col, mid=1.12, curve=0.0):
    """Pointed leaf from (cx,cy) along angle ang, length ln, max half-width wd."""
    H, W = a.shape
    r = ln + wd + 2
    x0, x1 = int(max(cx - r, 0)), int(min(cx + r + 1, W))
    y0, y1 = int(max(cy - r, 0)), int(min(cy + r + 1, H))
    if x1 <= x0 or y1 <= y0:
        return
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    dx, dy = xx - cx, yy - cy
    ca, sa = math.cos(ang), math.sin(ang)
    u = dx * ca + dy * sa
    v = -dx * sa + dy * ca
    t = u / ln
    v = v - curve * ln * t * t
    prof = wd * np.clip(np.sin(np.clip(t, 0, 1) * math.pi), 0, 1) ** .75
    inside = np.clip(prof - np.abs(v) + .5, 0, 1) * ((t > 0) & (t < 1))
    shade = (.82 + .3 * t) * (1 - .25 * (np.abs(v) / (wd + 1e-3)))
    c = np.array(col, np.float32)[None, None] * shade[..., None]
    c = np.where((np.abs(v) < .9)[..., None] & (t < .9)[..., None], c * mid, c)
    m = inside[..., None]
    rgb[y0:y1, x0:x1] = rgb[y0:y1, x0:x1] * (1 - m) + c * m
    a[y0:y1, x0:x1] = np.maximum(a[y0:y1, x0:x1], inside)


def _line(rgb, a, p0, p1, w0, w1, col):
    H, W = a.shape
    x0, x1 = int(max(min(p0[0], p1[0]) - w0 - 2, 0)), int(min(max(p0[0], p1[0]) + w0 + 3, W))
    y0, y1 = int(max(min(p0[1], p1[1]) - w0 - 2, 0)), int(min(max(p0[1], p1[1]) + w0 + 3, H))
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
    m = inside[..., None]
    rgb[y0:y1, x0:x1] = rgb[y0:y1, x0:x1] * (1 - m) + np.array(col, np.float32) * m
    a[y0:y1, x0:x1] = np.maximum(a[y0:y1, x0:x1], inside)


def _greens(r, n, base=(46, 70, 34), var=.28, yellow=.15):
    out = []
    for _ in range(n):
        k = r.uniform(1 - var, 1 + var)
        y = r.uniform(0, yellow)
        c = np.array(base, np.float32) / 255 * k
        c = c + np.array([.10, .07, -.02]) * y
        out.append(np.clip(c, 0, 1))
    return out


def _cluster(S, seed, leaves=260, ln=(26, 46), wd=(6, 10), base=(46, 70, 34), twig=True, curve=.15):
    r = np.random.default_rng(seed)
    rgb = np.zeros((S, S, 3), np.float32)
    a = np.zeros((S, S), np.float32)
    c = S / 2
    rad = S * .44
    cols = _greens(r, 24, base)
    # twigs radiating from below-centre
    tips = []
    for i in range(14):
        ang = r.uniform(0, 2 * math.pi)
        L = rad * r.uniform(.55, .95)
        p1 = (c + math.cos(ang) * L, c + math.sin(ang) * L * .9)
        if twig:
            _line(rgb, a, (c + r.uniform(-8, 8), c + S * .12), p1, 2.2, .8, (.16, .12, .09))
        tips.append((ang, L))
    order = []
    for i in range(leaves):
        ang = r.uniform(0, 2 * math.pi)
        d = rad * math.sqrt(r.uniform(0, 1))
        # ragged silhouette: radius modulated by angle
        lim = rad * (.78 + .22 * math.sin(ang * 3 + seed) * math.sin(ang * 5 + 1.3))
        if d > lim:
            d = lim * r.uniform(.6, 1)
        order.append((d, ang))
    order.sort()
    for d, ang in order:
        x, y = c + math.cos(ang) * d, c + math.sin(ang) * d
        la = ang + r.uniform(-.9, .9)
        dark = .55 + .45 * (d / rad)          # inner leaves darker (self shadow)
        col = cols[r.integers(len(cols))] * dark
        _leaf_stamp(rgb, a, x, y, r.uniform(*ln), r.uniform(*wd), la, col, curve=r.uniform(-curve, curve))
    return rgb, a


def _fine_cluster(S, seed, base=(40, 64, 32)):
    r = np.random.default_rng(seed)
    rgb = np.zeros((S, S, 3), np.float32)
    a = np.zeros((S, S), np.float32)
    c = S / 2
    rad = S * .45
    cols = _greens(r, 16, base, .25, .2)
    stems = []
    for i in range(46):
        ang = r.uniform(0, 2 * math.pi)
        d0 = rad * r.uniform(0, .6)
        p0 = (c + math.cos(ang) * d0, c + math.sin(ang) * d0)
        L = r.uniform(70, 130)
        da = ang + r.uniform(-.7, .7)
        stems.append((d0, p0, L, da))
    stems.sort(key=lambda s: s[0])
    for d0, p0, L, da in stems:
        p1 = (p0[0] + math.cos(da) * L, p0[1] + math.sin(da) * L)
        if math.hypot(p1[0] - c, p1[1] - c) > rad:
            k = rad / math.hypot(p1[0] - c, p1[1] - c)
            p1 = (c + (p1[0] - c) * k, c + (p1[1] - c) * k)
            L = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
        dark = .6 + .4 * (d0 / rad)
        _line(rgb, a, p0, p1, 1.2, .6, (.14, .16, .08))
        col = cols[r.integers(len(cols))] * dark
        n = int(L / 7)
        for k in range(1, n):
            t = k / n
            px, py = p0[0] + (p1[0] - p0[0]) * t, p0[1] + (p1[1] - p0[1]) * t
            ll = 15 * (1 - .4 * t) * r.uniform(.8, 1.1)
            for s in (-1, 1):
                _leaf_stamp(rgb, a, px, py, ll, 3.4, da + s * 1.05, col * r.uniform(.85, 1.1), curve=.25 * s)
    return rgb, a


def _frond(W, H, seed, base=(58, 76, 34)):
    r = np.random.default_rng(seed)
    rgb = np.zeros((H, W, 3), np.float32)
    a = np.zeros((H, W), np.float32)
    cy = H / 2
    cols = _greens(r, 10, base, .2, .35)
    x0, x1 = 10, W - 8
    n = 110
    for i in range(n):
        t = i / n
        x = x0 + (x1 - x0) * t
        Lmax = (H / 2 - 6) * (math.sin(math.pi * (.08 + .92 * t)) ** .55)
        for s in (-1, 1):
            if r.uniform() < .06:
                continue                  # missing leaflet (storm damage)
            L = Lmax * r.uniform(.82, 1.0)
            if r.uniform() < .08:
                L *= r.uniform(.3, .6)    # broken
            ang = s * (math.pi / 2 - .62 - .25 * t) + r.uniform(-.06, .06)
            col = cols[r.integers(len(cols))] * (.8 + .25 * t)
            _leaf_stamp(rgb, a, x, cy, L / max(math.sin(abs(ang)), .3), 5.2 - 2 * t, ang, col, mid=1.2, curve=s * .05)
    _line(rgb, a, (x0 - 8, cy), (x1, cy), 5, 1.2, (.30, .30, .16))
    return rgb, a


def _banana(W, H, seed):
    r = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    t = (xx - 6) / (W - 14)
    cy = H / 2
    prof = (H / 2 - 5) * np.clip(np.sin(np.clip(t, 0, 1) * math.pi), 0, 1) ** .32
    v = yy - cy
    inside = np.clip(prof - np.abs(v) + .5, 0, 1) * ((t > 0) & (t < 1))
    veins = .9 + .1 * np.sin((xx + np.abs(v) * 1.6) * .55)
    tone = TX.fbm(512, seed, 2.6)[:H, :W]
    base = np.array([66, 98, 38], np.float32) / 255
    rgb = base[None, None] * (veins * (.78 + .35 * tone))[..., None]
    rgb[np.abs(v) < 3.5] = np.array([.42, .50, .26])
    dry = (np.abs(v) > prof * (.7 + .25 * tone)) & (tone > .55)
    rgb[dry] = rgb[dry] * .4 + np.array([.36, .28, .14]) * .6
    a = inside.copy()
    # tears from the edge toward the midrib along the vein direction
    for i in range(16):
        x = r.uniform(.15, .95) * W
        s = r.choice([-1, 1])
        depth = r.uniform(.4, .98)
        for k in range(int(H / 2)):
            yv = s * (H / 2 - k)
            if abs(yv) < (H / 2) * (1 - depth):
                break
            xv = x + abs(yv) * .62
            ix, iy = int(xv), int(cy + yv)
            if 0 <= ix < W - 1 and 0 <= iy < H:
                a[iy, ix:ix + 2] = 0
    return rgb, a


def _grass(S, seed):
    r = np.random.default_rng(seed)
    rgb = np.zeros((S, S, 3), np.float32)
    a = np.zeros((S, S), np.float32)
    for i in range(46):
        bx = S / 2 + r.normal(0, S * .1)
        h = r.uniform(.45, .97) * S
        lean = r.normal(0, S * .18)
        col = np.array([r.uniform(.14, .26), r.uniform(.22, .34), r.uniform(.08, .14)])
        if r.uniform() < .2:
            col = np.array([.36, .32, .18])     # dry blade
        pts = []
        for k in range(7):
            t = k / 6
            pts.append((bx + lean * t * t, S - 2 - h * t))
        for k in range(6):
            t = k / 6
            _line(rgb, a, pts[k], pts[k + 1], 2.6 * (1 - t) + .6, 2.6 * (1 - (k + 1) / 6) + .5, col * (.7 + .5 * t))
    return rgb, a


def _bleed(rgb, a):
    """Fill transparent texels with nearby leaf colour so mipmaps don't fringe dark."""
    m = a > .3
    mean = rgb[m].mean(0) if m.any() else np.array([.15, .2, .1])
    out = rgb.copy()
    out[~m] = mean
    v = m.copy()
    for _ in range(6):
        acc = np.zeros_like(out)
        cnt = np.zeros(v.shape, np.float32)
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            acc += np.roll(np.roll(out * v[..., None], dy, 0), dx, 1)
            cnt += np.roll(np.roll(v.astype(np.float32), dy, 0), dx, 1)
        g = (~v) & (cnt > 0)
        out[g] = acc[g] / cnt[g][:, None]
        v = v | g
    return out


def make_textures():
    os.makedirs(TEX, exist_ok=True)
    atlas = os.path.join(TEX, 'ls_leaves.png')
    line = os.path.join(TEX, 'ls_treeline.png')
    if os.path.exists(atlas) and os.path.exists(line) and not os.environ.get('RETEX'):
        return atlas, line
    N = ATLAS_N
    rgb = np.zeros((N, N, 3), np.float32)
    a = np.zeros((N, N), np.float32)
    parts = {
        'broad': _cluster(512, 3, 300, (30, 50), (7, 11), (40, 64, 30)),
        'fine': _fine_cluster(512, 5),
        'frond': _frond(1024, 256, 7),
        'banana': _banana(512, 256, 9),
        'grass': _grass(256, 11),
        'bush': _cluster(256, 13, 220, (13, 22), (4, 6.5), (44, 62, 32), twig=False),
    }
    for k, (c, al) in parts.items():
        x0, y0, x1, y1 = RECTS[k]
        if k == 'bush':
            c = c * .65          # shrubs sit in dark corners: keep their vc-lit leaves below the ground
        rgb[y0:y1, x0:x1] = _bleed(c, al)
        a[y0:y1, x0:x1] = al
    img = np.concatenate([np.clip(rgb, 0, 1), a[..., None]], -1)
    Image.fromarray((img * 255 + .5).astype(np.uint8), 'RGBA').save(atlas, optimize=True)
    # distant tree line: crowns + the odd palm, horizontally tileable
    W, H = 1024, 256
    r = np.random.default_rng(21)
    top = np.full(W, H * .82)
    xs = np.arange(W)
    for i in range(70):
        cx, rad = r.uniform(0, W), r.uniform(14, 46)
        hgt = H * r.uniform(.25, .6)
        d = np.minimum(np.abs(xs - cx), W - np.abs(xs - cx))
        cap = H - hgt - np.sqrt(np.clip(rad * rad - d * d, 0, None)) * .9
        top = np.where(d < rad, np.minimum(top, cap), top)
    ry = np.arange(H)[:, None]
    al = (ry > top[None, :]).astype(np.float32)
    lrgb = np.zeros((H, W, 3), np.float32)
    lrgb[:] = np.array([.11, .15, .12])
    tone = TX.fbm(1024, 23, 2.2)[:H, :W]
    lrgb *= (.8 + .4 * tone)[..., None]
    for i in range(6):          # palms
        cx = r.uniform(0, W)
        hgt = r.uniform(.55, .9) * H
        lean = r.uniform(-14, 14)
        _line(lrgb, al, (cx, H), (cx + lean, H - hgt), 2.4, 1.6, (.1, .12, .1))
        for k in range(9):
            ang = -math.pi / 2 + (k - 4) * .38 + r.uniform(-.1, .1)
            L = r.uniform(22, 36)
            p0 = (cx + lean, H - hgt)
            p1 = (p0[0] + math.cos(ang) * L, p0[1] + math.sin(ang) * L * .5 + L * .35)
            _line(lrgb, al, p0, p1, 2.0, .6, (.1, .13, .1))
    lrgb = _bleed(lrgb, al)
    img = np.concatenate([np.clip(lrgb, 0, 1), al[..., None]], -1)
    Image.fromarray((img * 255 + .5).astype(np.uint8), 'RGBA').save(line, optimize=True)
    return atlas, line


def make_croton():
    """256px RGBA cluster of variegated croton leaves (red / ochre / green)."""
    path = os.path.join(TEX, 'ls_croton.png')
    if os.path.exists(path) and not os.environ.get('RETEX'):
        return path
    rgb, a = _cluster(256, 29, 150, (18, 30), (5.5, 8.5), (60, 60, 30), twig=False, curve=.2)
    lum = rgb.mean(-1, keepdims=True) / max(rgb.mean(), 1e-3)
    t = TX.fbm(256, 31, 1.6)
    pal = np.stack([np.array([.42, .10, .06]), np.array([.55, .40, .08]), np.array([.16, .24, .09]), np.array([.36, .16, .05])])
    idx = np.clip((t * 4).astype(int), 0, 3)
    col = pal[idx] * lum
    vein = TX.fbm(256, 33, .6) > .7
    col[vein] = col[vein] * .6 + np.array([.6, .5, .12]) * .4 * lum[vein]
    col = _bleed(np.clip(col * .45, 0, 1).astype(np.float32), a)
    img = np.concatenate([col, a[..., None]], -1)
    Image.fromarray((np.clip(img, 0, 1) * 255 + .5).astype(np.uint8), 'RGBA').save(path, optimize=True)
    return path


# ------------------------------------------------------------------ materials

LEAF_MATS = []


def leaf_material(name, path):
    m = bl.material(name, alpha_tex=path, kind='vc', double=True)
    it = m.node_tree.nodes['BaseTex']
    it.image.alpha_mode = 'CHANNEL_PACKED'
    it.interpolation = 'Linear'
    m['alpha'] = 'clip'
    m['alpha_cutoff'] = .5
    LEAF_MATS.append(m)
    _leaf_mode(m, 'bake')
    return m


def _leaf_mode(m, mode):
    """bake: the card's own surface is opaque for the bake (alpha 0 would zero the
    baked irradiance at card corners) but shadow rays see the cut-out.
    preview: camera + shadow rays see the cut-out.
    export: plain texture alpha through a Round node -> glTF alphaMode MASK."""
    nt = m.node_tree
    p = nt.nodes['Principled BSDF']
    it = nt.nodes['BaseTex']
    for n in list(nt.nodes):
        if n.name.startswith('lf_'):
            nt.nodes.remove(n)
    if mode == 'export':
        rd = nt.nodes.new('ShaderNodeMath')
        rd.name = 'lf_round'
        rd.operation = 'ROUND'
        nt.links.new(it.outputs['Alpha'], rd.inputs[0])
        nt.links.new(rd.outputs[0], p.inputs['Alpha'])
        return
    lp = nt.nodes.new('ShaderNodeLightPath')
    lp.name = 'lf_lp'
    mx = nt.nodes.new('ShaderNodeMath')
    mx.name = 'lf_max'
    mx.operation = 'MAXIMUM'
    nt.links.new(lp.outputs['Is Shadow Ray'], mx.inputs[0])
    if mode == 'preview':
        nt.links.new(lp.outputs['Is Camera Ray'], mx.inputs[1])
    else:
        mx.inputs[1].default_value = 0.0
    mix = nt.nodes.new('ShaderNodeMix')
    mix.name = 'lf_mix'
    mix.data_type = 'FLOAT'
    nt.links.new(mx.outputs[0], mix.inputs['Factor'])
    mix.inputs['A'].default_value = 1.0
    nt.links.new(it.outputs['Alpha'], mix.inputs['B'])
    nt.links.new(mix.outputs['Result'], p.inputs['Alpha'])


def leaf_mode(mode):
    for m in LEAF_MATS:
        _leaf_mode(m, mode)


# ------------------------------------------------------------------ export hook (proxies + leaf materials)

_orig_select = bl._select


def _select_hook(objs):
    _orig_select(objs)
    if any(o.get('kind') == 'proxy' for o in objs):
        # only the final export selection contains the shadow proxies
        leaf_mode('export')
        for o in objs:
            if o.get('kind') == 'proxy':
                o.select_set(False)


bl._select = _select_hook


# ------------------------------------------------------------------ mesh accumulator

FORBID = []   # game-space AABBs (x0, x1, y0, y1, z0, z1) that leaf cards must stay out of


def _inside(p):
    for x0, x1, y0, y1, z0, z1 in FORBID:
        if x0 < p[0] < x1 and y0 < p[1] < y1 and z0 < p[2] < z1:
            return True
    return False


def _card_hits(c, t1, t2):
    # corners, edge midpoints and centre
    for a in (-1, -.5, 0, .5, 1):
        for b in (-1, -.5, 0, .5, 1):
            if _inside(c + t1 * a + t2 * b):
                return True
    return False


class Acc:
    """Collects quads/tris in GAME space for one material; build() makes one object."""

    def __init__(self, name, mat, custom_uv=False, lm='main'):
        self.name, self.mat, self.custom, self.lm = name, mat, custom_uv, lm
        self.v, self.f, self.uv = [], [], []
        self.step = None      # max spacing between tube rings (so vertex lighting can vary along it)

    def add(self, verts, faces, uvs=None):
        o = len(self.v)
        self.v += [tuple(map(float, p)) for p in verts]
        for i, f in enumerate(faces):
            self.f.append(tuple(o + k for k in f))
            if self.custom:
                self.uv.append([uvs[k] for k in f] if uvs is not None else [(0, 0)] * len(f))

    def tris(self):
        return sum(len(f) - 2 for f in self.f)

    def audit(self):
        """Drop faces that still cut into a FORBID box (dense sampling); return how many."""
        bad = 0
        keep_f, keep_uv = [], []
        for fi, f in enumerate(self.f):
            P = [Vector(self.v[k]) for k in f]
            hit = False
            for a in np.linspace(0, 1, 7):
                for b in np.linspace(0, 1, 7):
                    if len(P) == 4:
                        p = P[0].lerp(P[1], a).lerp(P[3].lerp(P[2], a), b)
                    else:
                        p = P[0].lerp(P[1], a).lerp(P[2], b * (1 - a) if False else b)
                    if _inside(p):
                        hit = True
            bad += hit
            if not hit:
                keep_f.append(f)
                if self.custom:
                    keep_uv.append(self.uv[fi])
        self.f = keep_f
        if self.custom:
            self.uv = keep_uv
        return bad

    def build(self):
        if not self.f:
            return None
        if FORBID and self.custom:
            print(f'[audit] {self.name}: {self.audit()} faces cut into walls -> dropped', flush=True)
        me = bpy.data.meshes.new(self.name)
        me.from_pydata([bl.gv(*p) for p in self.v], [], self.f)
        me.validate(clean_customdata=False)
        ob = bpy.data.objects.new(self.name, me)
        bpy.context.scene.collection.objects.link(ob)
        me.materials.append(self.mat)
        ob['kind'] = self.mat['kind']
        ob['lm'] = self.lm
        if self.custom:
            uvl = me.uv_layers.new(name='UVMap')
            k = 0
            for poly, uvs in zip(me.polygons, self.uv):
                for j, li in enumerate(poly.loop_indices):
                    uvl.data[li].uv = uvs[j]
        else:
            bl.world_uv(ob)
        for p in me.polygons:
            p.use_smooth = False
        return ob

    # ---- primitives
    def tube(self, pts, radii, sides=6, cap_end=True, twist=0.0, step=None):
        """Generalised cylinder through game points with per-point radius.
        step (or self.step): resample so rings are at most that far apart."""
        pts = [Vector(p) for p in pts]
        step = step if step is not None else self.step
        if step and len(pts) > 1:
            rl = list(radii) if isinstance(radii, (list, tuple)) else [radii] * len(pts)
            np_, nr = [pts[0]], [rl[0]]
            for a, b, ra, rb in zip(pts, pts[1:], rl, rl[1:]):
                k = max(1, int(math.ceil((b - a).length / step)))
                for j in range(1, k + 1):
                    t = j / k
                    np_.append(a.lerp(b, t))
                    nr.append(ra + (rb - ra) * t)
            pts, radii = np_, nr
        n = len(pts)
        rings = []
        prev_side = None
        for i, p in enumerate(pts):
            d = (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized()
            if prev_side is None:
                ref = Vector((0, 1, 0)) if abs(d.y) < .9 else Vector((1, 0, 0))
                side = d.cross(ref).normalized()
            else:
                side = (prev_side - d * prev_side.dot(d)).normalized()
            prev_side = side
            up = d.cross(side).normalized()
            r = radii[i] if isinstance(radii, (list, tuple)) else radii
            ring = []
            for k in range(sides):
                a = 2 * math.pi * k / sides + twist * i
                ring.append(p + (side * math.cos(a) + up * math.sin(a)) * r)
            rings.append(ring)
        verts = [v for ring in rings for v in ring]
        faces = []
        for i in range(n - 1):
            for k in range(sides):
                a, b = i * sides + k, i * sides + (k + 1) % sides
                faces.append((a, b, b + sides, a + sides))
        if cap_end:
            faces.append(tuple((n - 1) * sides + k for k in range(sides)))
        uvs = None
        if self.custom:
            raise ValueError('tube needs world uvs')
        self.add(verts, faces)

    def box(self, c, size, rot=None):
        w, h, d = size
        M = bl.grot(*rot) if rot else None
        vs = []
        for sx in (-1, 1):
            for sy in (-1, 1):
                for sz in (-1, 1):
                    v = Vector((sx * w / 2, sy * h / 2, sz * d / 2))
                    if M is not None:
                        # grot works in blender space; rotate via game->blender->game
                        vb = M @ bl.gv(*v)
                        v = Vector((vb.x, vb.z, -vb.y))
                    vs.append(Vector(c) + v)
        f = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
        self.add(vs, f)

    def card(self, center, t1, t2, uv, flip=False):
        """Quad centred at center spanning +-t1 (u) and +-t2 (v)."""
        c, t1, t2 = Vector(center), Vector(t1), Vector(t2)
        if FORBID and self.custom:
            for k in (1.0, .75, .55, .4, 0):
                if k == 0:
                    return
                if not _card_hits(c, t1 * k, t2 * k):
                    t1, t2 = t1 * k, t2 * k
                    break
        vs = [c - t1 - t2, c + t1 - t2, c + t1 + t2, c - t1 + t2]
        u0, v0, u1, v1 = uv
        if flip:
            u0, u1 = u1, u0
        self.add(vs, [(0, 1, 2, 3)], [(u0, v0), (u1, v0), (u1, v1), (u0, v1)])

    def strip(self, rows, uv):
        """rows: list of lists of points (each row across the strip, along u).
        UV: v runs across a row, u along the rows."""
        u0, v0, u1, v1 = uv
        if FORBID:
            keep = 0
            for i, row in enumerate(rows):
                pts = [Vector(p) for p in row]
                if i > 0:
                    prev = [Vector(p) for p in rows[i - 1]]
                    pts += [a.lerp(b, t) for a, b in zip(prev, pts[:len(prev)]) for t in (.25, .5, .75)]
                pts += [pts[0].lerp(pts[-1], t) for t in (.25, .5, .75)]
                if any(_inside(p) for p in pts):
                    break
                keep += 1
            if keep < 2:
                return
            if keep < len(rows):
                u1 = u0 + (u1 - u0) * (keep - 1) / (len(rows) - 1)
                rows = rows[:keep]
        nr, nc = len(rows), len(rows[0])
        vs = [p for row in rows for p in row]
        uvs = []
        for i in range(nr):
            for j in range(nc):
                uvs.append((u0 + (u1 - u0) * i / (nr - 1), v0 + (v1 - v0) * j / (nc - 1)))
        faces = []
        for i in range(nr - 1):
            for j in range(nc - 1):
                a = i * nc + j
                faces.append((a, a + nc, a + nc + 1, a + 1))
        self.add(vs, faces, uvs)


# ------------------------------------------------------------------ vegetation

def _basis(n):
    n = Vector(n).normalized()
    ref = Vector((0, 1, 0)) if abs(n.y) < .95 else Vector((1, 0, 0))
    a = n.cross(ref).normalized()
    b = n.cross(a).normalized()
    return a, b


def canopy(acc, r, center, radii, n, size, key, up_bias=.35, center_of_tree=None, flat=0.0):
    """Cloud of alpha leaf cards on/inside an ellipsoid."""
    c = Vector(center)
    rx, ry, rz = radii
    uv = uvrect(key)
    toc = Vector(center_of_tree) if center_of_tree is not None else c
    for i in range(n):
        while True:
            d = Vector((r.normal(), r.normal() + up_bias, r.normal()))
            if d.length > 1e-3:
                break
        d.normalize()
        k = r.uniform(.45, 1.0) ** .6
        p = c + Vector((d.x * rx, d.y * ry, d.z * rz)) * k
        out = (p - toc)
        out = out.normalized() if out.length > 1e-3 else d
        nrm = (out + Vector((r.normal() * .55, r.normal() * .55 + flat, r.normal() * .55))).normalized()
        a, b = _basis(nrm)
        ang = r.uniform(0, 2 * math.pi)
        t1 = a * math.cos(ang) + b * math.sin(ang)
        t2 = nrm.cross(t1).normalized()
        s = r.uniform(*size) / 2
        acc.card(p, t1 * s, t2 * s, uv, flip=r.uniform() < .5)


def _grow(r, V, E, RAD, tips, parent, p, d, L, rad, lvl, cfg):
    segs = cfg['segs'][min(lvl, len(cfg['segs']) - 1)]
    cur = parent
    pos = Vector(p)
    for s in range(segs):
        bend = Vector((r.normal(), r.normal() * .3, r.normal())) * cfg['wiggle']
        d = (d + bend + Vector((0, cfg['photo'], 0))).normalized()
        pos = pos + d * (L / segs)
        rr = rad * (1 - (s + 1) / segs * (1 - cfg['taper']))
        V.append(tuple(pos))
        RAD.append(rr)
        E.append((cur, len(V) - 1))
        cur = len(V) - 1
    if lvl >= cfg['levels']:
        tips.append((tuple(pos), L))
        return
    kids = cfg['kids'][min(lvl, len(cfg['kids']) - 1)]
    a0 = r.uniform(0, 2 * math.pi)
    for k in range(kids):
        az = a0 + 2 * math.pi * k / kids + r.uniform(-.4, .4)
        sp = cfg['spread'][min(lvl, len(cfg['spread']) - 1)] * r.uniform(.8, 1.15)
        side = Vector((math.cos(az), 0, math.sin(az)))
        nd = (d * math.cos(sp) + side * math.sin(sp)).normalized()
        _grow(r, V, E, RAD, tips, cur, pos, nd, L * cfg['lscale'] * r.uniform(.85, 1.1),
              rad * cfg['rscale'], lvl + 1, cfg)


TREES = {
    # rain tree (Samanea saman): short thick trunk, very wide umbrella crown, feathery leaves
    'rain': dict(h=2.4, r=.36, segs=[3, 2, 2], kids=[4, 2, 2], levels=3, spread=[1.05, .55, .5], lscale=.72,
                 rscale=.55, taper=.75, wiggle=.12, photo=.05, L1=3.8, leaf='fine', cl=(2.6, 1.3), cards=13,
                 size=(2.0, 3.0), flat=.6, roots=4),
    # mango: dense dark dome, broad leaves
    'mango': dict(h=1.9, r=.27, segs=[2, 2, 1], kids=[3, 3, 2], levels=3, spread=[.65, .6, .55], lscale=.68,
                  rscale=.58, taper=.7, wiggle=.15, photo=.12, L1=2.6, leaf='broad', cl=(1.9, 1.5), cards=12,
                  size=(1.7, 2.5), flat=.2, roots=3),
    # neem: slender, open irregular crown, fine leaves
    'neem': dict(h=3.0, r=.2, segs=[3, 2, 1], kids=[3, 2, 2], levels=3, spread=[.55, .6, .5], lscale=.7,
                 rscale=.58, taper=.7, wiggle=.2, photo=.15, L1=2.4, leaf='fine', cl=(1.6, 1.1), cards=9,
                 size=(1.5, 2.3), flat=.1, roots=0),
    # tamarind: gnarled, massive, dense feathery crown
    'tamarind': dict(h=3.0, r=.48, segs=[3, 2, 2], kids=[3, 3, 2], levels=3, spread=[.7, .62, .55], lscale=.7,
                     rscale=.56, taper=.72, wiggle=.2, photo=.1, L1=3.4, leaf='fine', cl=(2.3, 1.7), cards=13,
                     size=(2.0, 3.0), flat=.15, roots=4),
    # banyan: huge spreading limbs + aerial roots, broad leaves
    'banyan': dict(h=2.6, r=.62, segs=[2, 3, 2], kids=[5, 2, 2], levels=3, spread=[1.15, .45, .5], lscale=.75,
                   rscale=.52, taper=.72, wiggle=.12, photo=.03, L1=4.6, leaf='broad', cl=(2.6, 1.6), cards=13,
                   size=(2.0, 3.0), flat=.4, roots=5),
}


def skin(name, mat, verts, edges, radii, subdiv=1):
    """Like bl.skin (which keeps a stale mesh reference after applying modifiers)."""
    me = bpy.data.meshes.new(name)
    me.from_pydata([bl.gv(*v) for v in verts], edges, [])
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    ob.modifiers.new('skin', 'SKIN')
    for i, r in enumerate(radii):
        me.skin_vertices[0].data[i].radius = (r, r)
    me.skin_vertices[0].data[0].use_root = True
    if subdiv:
        sb = ob.modifiers.new('sub', 'SUBSURF')
        sb.levels = sb.render_levels = subdiv
    bl.apply_mods(ob)
    ob.data.materials.append(mat)
    for f in ob.data.polygons:
        f.use_smooth = False
    ob['kind'] = mat['kind']
    ob['lm'] = 'main'
    bl.world_uv(ob)
    return ob


def tree(kind, x, z, scale, seed, bark, leaves, y0=0.0, subdiv=1, stats=None):
    """Skin-modifier trunk/limbs (bark, vc) + leaf-card canopy clusters at the branch tips."""
    cfg = TREES[kind]
    r = np.random.default_rng(seed)
    s = scale
    V = [(x, y0 - .3, z)]
    RAD = [cfg['r'] * s * 1.15]
    E = []
    lean = Vector((r.normal() * .08, 1, r.normal() * .08)).normalized()
    # trunk
    cur = 0
    pos = Vector(V[0])
    nseg = 3
    for i in range(nseg):
        pos = pos + lean * ((cfg['h'] * s + .3) / nseg) + Vector((r.normal() * .05, 0, r.normal() * .05)) * s
        V.append(tuple(pos))
        RAD.append(cfg['r'] * s * (1 - .18 * (i + 1) / nseg))
        E.append((cur, len(V) - 1))
        cur = len(V) - 1
    tips = []
    kids = cfg['kids'][0]
    a0 = r.uniform(0, 2 * math.pi)
    sub = dict(cfg, segs=cfg['segs'][1:], kids=cfg['kids'][1:], spread=cfg['spread'][1:], levels=cfg['levels'] - 1)
    for k in range(kids):
        az = a0 + 2 * math.pi * k / kids + r.uniform(-.35, .35)
        sp = cfg['spread'][0] * r.uniform(.8, 1.15)
        side = Vector((math.cos(az), 0, math.sin(az)))
        nd = (lean * math.cos(sp) + side * math.sin(sp)).normalized()
        _grow(r, V, E, RAD, tips, cur, pos, nd, cfg['L1'] * s * r.uniform(.85, 1.15), cfg['r'] * s * .62, 0, sub)
    # buttress roots
    for k in range(cfg['roots']):
        az = r.uniform(0, 2 * math.pi)
        rp = Vector((x + math.cos(az) * cfg['r'] * s * 2.6, y0 - .12, z + math.sin(az) * cfg['r'] * s * 2.6))
        V.append(tuple(rp))
        RAD.append(cfg['r'] * s * .22)
        E.append((1, len(V) - 1))
    # trunk + limbs as tapered tubes along branch chains (much cheaper than a skin modifier)
    acc_b = Acc(f'trunk_{kind}_{seed}', bark)
    kids = {}
    for a, b in E:
        kids.setdefault(a, []).append(b)
    starts = [(0, None)]
    while starts:
        v, parent = starts.pop()
        chain = [v] if parent is None else [parent, v]
        cur = v
        while cur in kids:
            ks = kids[cur]
            for extra in ks[1:]:
                starts.append((extra, cur))
            cur = ks[0]
            chain.append(cur)
        rmax = RAD[chain[0]] if parent is None else RAD[chain[1]] * 1.08
        sides = 8 if rmax > .25 else 6 if rmax > .1 else 4
        rads = [RAD[i] for i in chain]
        if parent is not None:
            rads[0] = rads[1]
        acc_b.tube([V[i] for i in chain], rads, sides=sides, step=.75 if rmax > .12 else 0)
    ob = acc_b.build()
    # aerial roots (banyan): thin rods dropping from the limbs
    acc_roots = None
    if kind == 'banyan':
        acc_roots = Acc(f'aerial_{seed}', bark)
        acc_roots.step = 1.2
        cands = [v for v, rr in zip(V, RAD) if v[1] > 3.0 and rr < cfg['r'] * s * .4]
        for i in range(min(18, len(cands))):
            v = cands[r.integers(len(cands))]
            top = Vector(v)
            bot = Vector((top.x + r.normal() * .1, y0 - .05 if r.uniform() < .6 else top.y * r.uniform(.2, .6), top.z + r.normal() * .1))
            acc_roots.tube([top, (top + bot) / 2 + Vector((r.normal() * .08, 0, r.normal() * .08)), bot],
                           [.05 * s, .04 * s, .035 * s], sides=4)
        acc_roots = acc_roots.build()
    # canopy clusters at tips
    centre = Vector((x, y0 + cfg['h'] * s + cfg['L1'] * s * .7, z))
    clx, cly = cfg['cl']
    for (tp, L) in tips:
        p = Vector(tp) + Vector((0, cly * s * .35, 0))
        canopy(leaves, r, p, (clx * s, cly * s, clx * s), cfg['cards'], (cfg['size'][0] * s, cfg['size'][1] * s),
               cfg['leaf'], center_of_tree=centre, flat=cfg['flat'])
    # a few inner cards to close the crown
    if tips:
        tp = np.array([t[0] for t in tips])
        cm = Vector(tp.mean(0))
        ext = np.abs(tp - tp.mean(0)).max(0)
        canopy(leaves, r, cm, (ext[0] * .8 + 1, ext[1] * .5 + 1, ext[2] * .8 + 1), int(len(tips) * 2.5),
               (cfg['size'][0] * s * 1.1, cfg['size'][1] * s * 1.2), cfg['leaf'], up_bias=.2, center_of_tree=centre, flat=.3)
    return ob


def far_tree(acc_trunk, leaves, x, z, scale, seed, y0=0.0, key='broad'):
    """Cheap distant tree: 5-sided trunk + a lollipop of big cards."""
    r = np.random.default_rng(seed)
    h = r.uniform(2.6, 3.8) * scale
    acc_trunk.tube([(x, y0 - .2, z), (x + r.normal() * .2, y0 + h * .6, z), (x + r.normal() * .3, y0 + h, z + r.normal() * .2)],
                   [.25 * scale, .2 * scale, .13 * scale], sides=5, step=0)
    c = Vector((x, y0 + h + 1.4 * scale, z))
    canopy(leaves, r, c, (2.6 * scale, 1.9 * scale, 2.6 * scale), 16, (2.6 * scale, 3.6 * scale), key, flat=.2)


def palm(acc_trunk, leaves, x, z, height, seed, kind='coconut', y0=0.0, nuts=None):
    """Curved ringed trunk + arching V-folded frond strips."""
    r = np.random.default_rng(seed)
    lean_dir = r.uniform(0, 2 * math.pi)
    lean = (r.uniform(.6, 1.8) if kind == 'coconut' else r.uniform(0, .3))
    pts, rad = [], []
    n = 7
    for i in range(n + 1):
        t = i / n
        off = lean * (t ** 1.6)
        pts.append((x + math.cos(lean_dir) * off, y0 - .2 + (height + .2) * t, z + math.sin(lean_dir) * off))
        rad.append((.2 - .07 * t + (.08 if i == 0 else 0)) if kind == 'coconut' else (.11 - .03 * t + (.04 if i == 0 else 0)))
    acc_trunk.tube(pts, rad, sides=7 if kind == 'coconut' else 5)
    top = Vector(pts[-1])
    # crown shaft / boss
    acc_trunk.tube([top - Vector((0, .3, 0)), top + Vector((0, .25, 0)), top + Vector((0, .5, 0))],
                   [.2 if kind == 'coconut' else .13, .17 if kind == 'coconut' else .12, .05], sides=6)
    if nuts is not None and kind == 'coconut':
        for k in range(r.integers(3, 7)):
            a = r.uniform(0, 2 * math.pi)
            c = top + Vector((math.cos(a) * .25, -.15 + r.uniform(-.1, .05), math.sin(a) * .25))
            nuts.box(tuple(c), (.2, .22, .2), rot=(r.uniform(0, 1), r.uniform(0, 3), 0))
    nf = r.integers(13, 18) if kind == 'coconut' else r.integers(8, 11)
    L0 = 4.3 if kind == 'coconut' else 2.9
    uv = uvrect('frond')
    for k in range(nf):
        az = 2 * math.pi * k / nf + r.uniform(-.2, .2)
        old = r.uniform()
        elev = (.9 - 1.5 * old) if kind == 'coconut' else (1.1 - 1.0 * old)
        L = L0 * r.uniform(.8, 1.1) * (.8 if old < .15 else 1)
        droop = (.55 + .7 * old) if kind == 'coconut' else (.35 + .5 * old)
        hd = Vector((math.cos(az), 0, math.sin(az)))
        sd = Vector((-math.sin(az), 0, math.cos(az)))
        w = L * .26
        fold = r.uniform(.35, .6)
        rows = []
        for i in range(6):
            t = i / 5
            p = top + Vector((0, .3, 0)) + hd * (L * t * math.cos(elev)) + Vector((0, L * t * math.sin(elev) - droop * L * t * t, 0))
            # local tangent for the fold direction
            tang = (hd * math.cos(elev) + Vector((0, math.sin(elev) - 2 * droop * t, 0))).normalized()
            upn = tang.cross(sd).normalized()
            if upn.y < 0:
                upn = -upn
            ww = w * (.45 + .55 * math.sin(math.pi * (.15 + .85 * t)))
            rows.append([p - sd * ww * math.cos(fold) + upn * ww * math.sin(fold), p, p + sd * ww * math.cos(fold) + upn * ww * math.sin(fold)])
        leaves.strip(rows, uv)


def banana(acc_stem, leaves, x, z, seed, y0=0.0, h=None):
    r = np.random.default_rng(seed)
    h = h or r.uniform(1.6, 2.5)
    lean = Vector((r.normal() * .12, 1, r.normal() * .12)).normalized()
    top = Vector((x, y0, z)) + lean * h
    acc_stem.tube([(x, y0 - .1, z), tuple(Vector((x, y0, z)) + lean * h * .5), tuple(top)], [.17, .13, .1], sides=6)
    uv = uvrect('banana')
    nl = r.integers(6, 9)
    for k in range(nl):
        az = 2 * math.pi * k / nl + r.uniform(-.3, .3)
        dead = r.uniform() < .2
        elev = r.uniform(.5, 1.2) if not dead else r.uniform(-1.2, -.7)
        L = r.uniform(1.5, 2.2)
        droop = r.uniform(.15, .45) if not dead else .1
        hd = Vector((math.cos(az), 0, math.sin(az)))
        sd = Vector((-math.sin(az), 0, math.cos(az)))
        w = L * .25
        rows = []
        base = top + Vector((0, r.uniform(-.25, .25), 0)) + hd * .1
        for i in range(5):
            t = i / 4
            p = base + hd * (L * t * math.cos(elev)) + Vector((0, L * t * math.sin(elev) - droop * L * t * t, 0))
            sag = Vector((0, -w * .25, 0))
            rows.append([p - sd * w + sag, p, p + sd * w + sag])
        leaves.strip(rows, uv)


def bush(leaves, x, z, size, seed, y0=0.0, key='bush'):
    r = np.random.default_rng(seed)
    canopy(leaves, r, (x, y0 + size * .45, z), (size * .9, size * .5, size * .9), int(8 + size * 6),
           (size * .9, size * 1.4), key, up_bias=.5, flat=.3)


def grass_clump(leaves, x, z, h, seed, y0=0.0):
    r = np.random.default_rng(seed)
    uv = uvrect('grass')
    a0 = r.uniform(0, math.pi)
    for k in range(3):
        a = a0 + k * math.pi / 3
        t1 = Vector((math.cos(a), 0, math.sin(a))) * h * .55
        lean = Vector((r.normal() * .15, 1, r.normal() * .15)).normalized() * h / 2
        leaves.card((x, y0 - .04 + h / 2, z), t1, lean, uv, flip=r.uniform() < .5)


def treeline(acc, path_uv_key, a, b, height, y0=-.5, segs=4, u0=0.0):
    """Big vertical silhouette card strip from game point a to b (x,z)."""
    ax, az = a
    bx, bz = b
    L = math.hypot(bx - ax, bz - az)
    rows = []
    for i in range(segs + 1):
        t = i / segs
        x, z = ax + (bx - ax) * t, az + (bz - az) * t
        rows.append([(x, y0 + height, z), (x, y0, z)])
    # strip(): u along rows, v across a row (row[0] top -> v0 ... ) ; texture top = v1
    U = L / (height * 4)
    acc.strip([[r[1], r[0]] for r in rows], (u0, 0.0, u0 + U, 1.0))


# ------------------------------------------------------------------ ground


def _n2(x, z):
    return (math.sin(x * .21 + z * .13) * .5 + math.sin(x * .47 - z * .31 + 1.3) * .3
            + math.sin(x * 1.13 + z * .77 + 2.1) * .14 + math.sin(z * .59 - x * .9) * .12)


def road_center(z):
    return .22 * math.sin(z * .11 + .6) * sstep(10, 18, z)


_R = np.random.default_rng(4471)
POTHOLES = []
for _i in range(26):
    _z = float(_R.uniform(9.5, 61))
    _x = float(_R.choice([-.72, .72, -.72, .72, 0, -1.2, 1.2]) + _R.normal(0, .12))
    POTHOLES.append((_x, _z, float(_R.uniform(.25, .6)), float(_R.uniform(.5, 1.6)), float(_R.uniform(.03, .06))))


def ground_h(x, z):
    """Shared terrain height (game y). Flat where people walk/drive, gentle elsewhere."""
    # distance outside the walkable/compound rectangle
    dx = max(abs(x) - 9.6, 0.0)
    dz = max(z - 16.0, -13.5 - z, 0.0)
    d_rect = math.hypot(dx, dz) if (dx > 0 or dz > 0) else 0.0
    if z > 8:
        rc = road_center(z)
        d_road = max(abs(x - rc) - 2.4, 0.0)
        d = min(d_rect, d_road)
    else:
        d = d_rect
    amp = .42 * sstep(0, 10, d)
    if abs(x) > 9.4:
        amp *= sstep(0, 3, abs(z - SEAM_Z))       # flat along the scene seam
    h = amp * _n2(x, z) + .55 * sstep(16, 36, abs(x)) * sstep(0, 3, abs(z - SEAM_Z))
    if z > 8.6:
        rc = road_center(z)
        u = x - rc
        k = sstep(8.6, 10.5, z)
        # crown, ruts, edge berms
        h += k * (.025 * gauss(u, .35) - .045 * (gauss(u - .72, .17) + gauss(u + .72, .17))
                  + .03 * (gauss(u - 1.8, .25) + gauss(u + 1.8, .25)))
        h += k * .006 * math.sin(z * 3.1 + x * 5.3)
        # roadside ditches (only beyond where the car parks / player walks)
        h -= .26 * sstep(16.5, 20, z) * (gauss(u - 3.15, .45) + gauss(u + 3.15, .45))
        for (px, pz, pw, pl, pd) in POTHOLES:
            h -= pd * k * math.exp(-((u - px) / pw) ** 2 - ((z - pz) / pl) ** 2)
    return h


# ------------------------------------------------------------------ proxies (shadow casters only)

def proxies():
    """House + compound walls as invisible shadow casters so the bake matches the real scene."""
    acc = Acc('proxy', bl.material('proxy_mat', color=(.35, .33, .3), kind='lm'))
    acc.box((0, 2.8, -6.2), (11.2, 5.6, 12.6))          # main block
    acc.box((0, 6.5, -6.2), (8.0, 1.9, 12.6))           # roof mass
    for s in (-1, 1):
        acc.box((s * 6.95, 1.5, -1.9), (2.7, 3.0, 4.4))  # side wings
        acc.box((s * 5.3, .45, 8.12), (8.0, .9, .46))   # front low wall (+ railing base)
        acc.box((s * 9.23, .35, 4.3), (.35, .7, 7.9))   # side walls
        acc.box((s * 7.48, .35, .42), (3.55, .7, .32))  # back corners
        acc.box((s * 1.24, 1.0, 8.12), (.5, 2.0, .55))  # gate pillars
    ob = acc.build()
    ob['kind'] = 'proxy'
    ob.visible_camera = False
    ob.visible_glossy = False
    return ob


# ------------------------------------------------------------------ lights (shared values with exterior.py)

def base_lights():
    bl.world((.022, .032, .046), 1.0)
    bl.sun((-6, 12, 8), (.6, .7, .92), .09, angle=.35)


def setup_render():
    sc = bpy.context.scene
    sc.cycles.max_bounces = 4
    sc.cycles.diffuse_bounces = 3
    sc.cycles.glossy_bounces = 1
    sc.cycles.transparent_max_bounces = 16
    return sc


# ------------------------------------------------------------------ fogged preview

def _aces(x):
    a, b, c, d, e = 2.51, .03, 2.43, .59, .14
    return np.clip((x * (a * x + b)) / (x * (c * x + d) + e), 0, 1)


def preview(name, eye, look, lens=24, exposure=2.0, samples=None, fog=FOG_DENSITY, res=(540, 960)):
    """Cycles render + exp2 fog from the depth pass (like three.js FogExp2) + ACES tonemap."""
    import OpenEXR
    os.makedirs(PREV, exist_ok=True)
    leaf_mode('preview')
    sc = bpy.context.scene
    vl = bpy.context.view_layer
    vl.use_pass_z = True
    sc.render.image_settings.media_type = 'MULTI_LAYER_IMAGE'
    sc.render.image_settings.file_format = 'OPEN_EXR_MULTILAYER'
    sc.render.image_settings.color_depth = '32'
    exr = os.path.join(bl.WORK, f'_{name}.exr')
    bl.preview(exr, eye, look, lens=lens, samples=samples, res=res)
    f = OpenEXR.File(exr)
    rgb = z = None
    for p in f.parts:
        for k, v in p.channels.items():
            if k.endswith('Combined'):
                rgb = v.pixels[..., :3].astype(np.float32)
            elif k.endswith('Depth.Z'):
                z = v.pixels.astype(np.float32)
    os.remove(exr)
    fogc = np.array([c ** 2.2 for c in FOG_COLOR], np.float32)
    z = np.where(np.isfinite(z) & (z < 1e9), z, 1e4)
    ff = 1 - np.exp(-(z * fog) ** 2)
    rgb = rgb * (1 - ff[..., None]) + fogc * ff[..., None]
    out = _aces(rgb * exposure)
    out = np.where(out <= .0031308, out * 12.92, 1.055 * np.power(out, 1 / 2.4) - .055)
    path = os.path.join(PREV, f'{name}.png')
    Image.fromarray((np.clip(out, 0, 1) * 255 + .5).astype(np.uint8)).save(path)
    sc.render.image_settings.media_type = 'IMAGE'
    sc.render.image_settings.file_format = 'PNG'
    leaf_mode('bake')
    print('[preview]', path, flush=True)
    return path


def context_glb(names):
    """Import other scenes' baked .glb files for preview context only; returns the objects
    (delete them with drop() before baking)."""
    objs = []
    for n in names:
        path = os.path.join(bl.GAME_DIR, n + '.glb')
        if not os.path.exists(path):
            continue
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=path)
        objs += [o for o in bpy.data.objects if o not in before]
    for o in objs:
        o['kind'] = 'context'
    return objs


def drop(objs):
    for o in objs:
        bpy.data.objects.remove(o, do_unlink=True)


def tri_count():
    n = 0
    per = {}
    for o in bpy.context.scene.objects:
        if o.type == 'MESH' and o.get('kind') != 'proxy':
            t = sum(len(p.vertices) - 2 for p in o.data.polygons)
            n += t
            k = o.name.split('_')[0]
            per[k] = per.get(k, 0) + t
    return n, per
