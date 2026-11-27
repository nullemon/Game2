"""HD texture sets for the interior scenes (numpy + PIL, no Blender).

Each generator writes albedo / normal / rough JPEGs into out/tex and returns
{'albedo': path, 'normal': path, 'rough': path}. They combine the CC0 photo scans
in assets_pbr/ (normal + roughness + micro detail) with procedural, art-directed
albedo (patterns, paint, damp, soot) so the result reads as real material but
still follows the story.

  athangudi()          Athangudi cement floor: procedural pattern albedo on a grid that
                       is warped to match a 4x4 tile crop of the dirty_tiles scan, so the
                       scan's grout, chips and roughness line up with the painted tiles.
  wall_pair(...)       height-aware wall textures (lower / upper material pair, see doc)
  retile(key, reps)    scan maps re-tiled `reps` times into one 1024 tile
"""
import os
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
import sys
sys.path.insert(0, HERE)
import textures as TX
import pbr as PBR

TEX = os.path.join(HERE, 'out', 'tex')
VER = 'v6'      # bump to force regeneration


def _load(path, mode='RGB', size=None):
    im = Image.open(path).convert(mode)
    if size and im.size != (size, size):
        im = im.resize((size, size), Image.LANCZOS)
    return np.asarray(im, np.float32) / 255


def _save(a, name, q=90):
    p = os.path.join(TEX, f'hd_{name}_{VER}.jpg')
    TX.save(np.clip(a, 0, 1) if a.ndim == 3 else np.repeat(np.clip(a, 0, 1)[..., None], 3, -1), p, quality=q)
    return p


def _done(names):
    ps = {k: os.path.join(TEX, f'hd_{n}_{VER}.jpg') for k, n in names.items()}
    return ps if all(os.path.exists(p) for p in ps.values()) else None


def lum(a):
    return a[..., 0] * .3 + a[..., 1] * .59 + a[..., 2] * .11


def gblur(a, r):
    """periodic gaussian-ish blur (repeated box blur on a wrapped array)"""
    k = max(1, int(r))
    out = a
    for _ in range(3):
        acc = np.zeros_like(out)
        for d in range(-k, k + 1):
            acc += np.roll(out, d, 0)
        out = acc / (2 * k + 1)
        acc = np.zeros_like(out)
        for d in range(-k, k + 1):
            acc += np.roll(out, d, 1)
        out = acc / (2 * k + 1)
    return out


def bilinear(img, sy, sx):
    """sample img (H,W[,C]) at float pixel coords (wrapping)."""
    H, W = img.shape[:2]
    x0 = np.floor(sx).astype(int); y0 = np.floor(sy).astype(int)
    fx = sx - x0; fy = sy - y0
    if img.ndim == 3:
        fx = fx[..., None]; fy = fy[..., None]
    x0 %= W; y0 %= H
    x1 = (x0 + 1) % W; y1 = (y0 + 1) % H
    return (img[y0, x0] * (1 - fx) * (1 - fy) + img[y0, x1] * fx * (1 - fy)
            + img[y1, x0] * (1 - fx) * fy + img[y1, x1] * fx * fy)


def height_to_normal(h, strength):
    """tangent-space normal (OpenGL, +Y up = image up) from a height map in 0..1."""
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * strength
    dy = (np.roll(h, 1, 0) - np.roll(h, -1, 0)) * strength
    n = np.stack([-dx, -dy, np.ones_like(h)], -1)
    return n / np.linalg.norm(n, axis=-1, keepdims=True)


def dec_n(a):
    n = a * 2 - 1
    return n / np.linalg.norm(n, axis=-1, keepdims=True)


def enc_n(n):
    n = n / np.linalg.norm(n, axis=-1, keepdims=True)
    return n * .5 + .5


def blend_n(a, b):
    """whiteout blend of two decoded normals"""
    n = np.stack([a[..., 0] + b[..., 0], a[..., 1] + b[..., 1], a[..., 2] * b[..., 2]], -1)
    return n / np.linalg.norm(n, axis=-1, keepdims=True)


# ------------------------------------------------------------------ re-tiling of scans

def retile(key, reps=(1, 1), n=1024, tint=None, maps=('albedo', 'normal', 'rough'), tag=None):
    """Scan maps squeezed so the tile repeats reps=(nx, ny) times inside one n x n image."""
    tag = tag or f'{key}_r{reps[0]}x{reps[1]}'
    have = _done({m: f'{tag}_{m}' for m in maps})
    if have:
        return have
    src = PBR.paths(key, '2k')
    out = {}
    for m in maps:
        a = _load(src[m], 'RGB')
        H, W = a.shape[:2]
        yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
        sx = ((xx + .5) / n * reps[0] % 1) * W - .5
        sy = ((yy + .5) / n * reps[1] % 1) * H - .5
        r = bilinear(a, sy, sx)
        if m == 'albedo' and tint is not None:
            r = r * np.array(tint, np.float32)
        if m == 'normal':
            r = enc_n(dec_n(r))
        out[m] = _save(r if m != 'rough' else r[..., 0], f'{tag}_{m}')
    return out


# ------------------------------------------------------------------ Athangudi floor

SC_COLS = [403, 608, 811, 1016, 1217]       # grout lines of dirty_tiles (2k), 4 tiles
SC_ROWS = [365, 565, 773, 974, 1177]


def _warp_coords(n, lines):
    """output pixel -> source pixel, piecewise linear so out grid k*n/4 == lines[k]."""
    o = (np.arange(n) + .5) / (n / 4)
    k = np.clip(np.floor(o).astype(int), 0, 3)
    f = o - k
    L = np.array(lines, np.float32)
    return L[k] + f * (L[k + 1] - L[k])


def athangudi(n=1024, seed=1938, variant='foyer'):
    names = {m: f'athangudi_{variant}_{m}' for m in ('albedo', 'normal', 'rough')}
    have = _done(names)
    if have:
        return have
    src = PBR.paths('patterned_floor_tiles', '2k')
    sx = _warp_coords(n, SC_COLS)[None, :].repeat(n, 0)
    sy = _warp_coords(n, SC_ROWS)[:, None].repeat(n, 1)
    s_alb = bilinear(_load(src['albedo']), sy, sx)
    s_nrm = dec_n(bilinear(_load(src['normal']), sy, sx))
    s_rgh = bilinear(_load(src['rough'], 'L'), sy, sx)
    rng = np.random.default_rng(seed)
    t = n // 4
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    # hand-made wobble of the pigment boundaries
    wob = (TX.fbm(n, seed + 1, 2.2) - .5) * 2.2 / t
    wob2 = (TX.fbm(n, seed + 2, 2.2) - .5) * 2.2 / t
    u = ((xx + .5) % t) / t + wob
    v = ((yy + .5) % t) / t + wob2
    ti = (xx // t).astype(int) + 4 * (yy // t).astype(int)
    C = {k: np.array(c, np.float32) / 255 for k, c in dict(
        cream=(200, 186, 152), red=(128, 56, 42), black=(40, 36, 33), green=(50, 80, 70),
        ochre=(176, 132, 66), grout=(70, 64, 56), cement=(140, 132, 118)).items()}
    if variant == 'back':      # the back rooms: an older, darker batch (green-black on red)
        C['cream'] = np.array((186, 168, 134), np.float32) / 255
        C['green'] = np.array((36, 64, 58), np.float32) / 255
    img = np.empty((n, n, 3), np.float32)
    img[:] = C['cream']
    # corner discs (they make full circles across four tiles)
    dcx = np.minimum(u, 1 - u); dcy = np.minimum(v, 1 - v)
    rc = np.hypot(dcx, dcy)
    img[rc < .34] = C['black']
    img[rc < .315] = C['red']
    thc = np.arctan2(dcy, dcx)
    star = .23 * (.55 + .45 * np.abs(np.cos(4 * thc)) ** 2)
    img[rc < star + .015] = C['black']
    img[rc < star] = C['cream']
    img[rc < .075] = C['ochre']
    img[rc < .03] = C['red']
    # central four-petal flower on the diagonals + outline
    cu, cv = u - .5, v - .5
    r = np.hypot(cu, cv)
    th = np.arctan2(cv, cu)
    petal = .30 * (.42 + .58 * np.abs(np.cos(2 * th + np.pi / 2)) ** 1.6)
    img[(r < petal + .022) & (rc > .34)] = C['black']
    img[(r < petal) & (rc > .34)] = C['green']
    img[r < .085] = C['black']
    img[r < .065] = C['ochre']
    img[r < .025] = C['red']
    # edge-midpoint diamonds (full diamonds across two tiles)
    dm = np.minimum(np.abs(u - .5) + dcy, np.abs(v - .5) + dcx)
    img[(dm < .10) & (rc > .34)] = C['black']
    img[(dm < .075) & (rc > .34)] = C['green']
    # pigment bleed
    img = gblur(img, 1)
    # per-tile batch variation + wear (pigment layer polished away to the cement body)
    tb = rng.uniform(.90, 1.06, 16)[ti]
    fade = rng.uniform(.15, .38, 16)[ti]
    g = lum(img)[..., None]
    img = (img * (1 - fade[..., None]) + g * fade[..., None]) * tb[..., None]
    wear = TX.fbm(n, seed + 3, 1.6) * .6 + TX.fbm(n, seed + 4, 3.0) * .4
    worn = np.clip((wear - .58) * 3.2, 0, 1) * rng.uniform(.4, 1.0, 16)[ti]
    img = img * (1 - .45 * worn[..., None]) + C['cement'] * .45 * worn[..., None]
    # scan micro detail: grime, pits, scratches (luminance ratio against its local mean)
    L = lum(s_alb)
    det = np.clip(L / np.maximum(gblur(L, 12), 1e-3), .55, 1.35)
    img = img * det[..., None] ** .9
    grime = TX.fbm(n, seed + 7, 2.8)
    img = img * (.70 + .28 * grime[..., None]) * np.array([.97, .95, .90])
    # grout + chipped tile corners (cement shows)
    gu = np.minimum((xx + .5) % t, t - (xx + .5) % t)
    gv = np.minimum((yy + .5) % t, t - (yy + .5) % t)
    grout = np.minimum(gu, gv) < 2.2
    chips = np.zeros((n, n), bool)
    for k in range(16):
        if rng.random() < .45:
            cx = (k % 4) * t + rng.choice([0, t]) ; cy = (k // 4) * t + rng.choice([0, t])
            rad = rng.uniform(5, 13)
            dd = np.hypot(((xx - cx + n / 2) % n) - n / 2, ((yy - cy + n / 2) % n) - n / 2)
            chips |= (dd < rad * (1 + .4 * (TX.fbm(n, seed + 20 + k, 1.5) - .5))) & (ti == k)
    img[chips] = img[chips] * .35 + C['cement'] * .55
    img[grout] = C['grout'] * (.8 + .4 * det[grout, None])
    # a long hairline crack across two tiles
    cr = np.abs(yy - (2.4 * t + 18 * np.sin(xx / 41.0) + 6 * (TX.fbm(n, seed + 9, 2.0) - .5) * 4)) < 1.0
    cr &= (xx > .6 * t) & (xx < 2.3 * t)
    img[cr] *= .45
    # normal: scan + chips + crack
    hgt = np.zeros((n, n), np.float32)
    hgt[chips] = -1
    hgt[cr] = -.6
    hn = height_to_normal(gblur(hgt, 1), 1.5)
    nrm = blend_n(s_nrm, hn)
    rough = np.clip(.30 + .55 * (s_rgh - s_rgh.mean()) + .30 * worn + .35 * grout + .3 * chips, .18, .95)
    out = {'albedo': _save(np.clip(img, 0, 1), names['albedo']),
           'normal': _save(enc_n(nrm), names['normal']),
           'rough': _save(rough, names['rough'])}
    return out


# ------------------------------------------------------------------ walls

def wall_pair(tag, key, look, ysplit=1.0, n=1024, seed=7, recolor=None):
    """Height-aware wall textures with a 2 m tile (meters=2, world UV v = y / 2).

    Returns (lower, upper): two map sets. `lower` is for wall geometry below ysplit
    (image row v -> y = 2v), `upper` for geometry from ysplit up to ysplit + 2 m
    (y = 2v, +2 when below ysplit). Both come from the same look(base, Y) so they meet
    without a seam at ysplit. look(alb, nrm, rgh, Y, rng) -> (alb, nrm, rgh)."""
    nm = {f'{p}_{m}': f'{tag}_{p}_{m}' for p in ('lo', 'up') for m in ('albedo', 'normal', 'rough')}
    have = _done(nm)
    if have:
        return ({m: have[f'lo_{m}'] for m in ('albedo', 'normal', 'rough')},
                {m: have[f'up_{m}'] for m in ('albedo', 'normal', 'rough')})
    src = PBR.paths(key, '2k')
    alb = _load(src['albedo'], 'RGB', n)
    nrm = dec_n(_load(src['normal'], 'RGB', n))
    rgh = _load(src['rough'], 'L', n)
    if recolor:
        alb = recolor(alb)
    v = 1 - (np.arange(n, dtype=np.float32) + .5) / n
    res = {}
    for part in ('lo', 'up'):
        Y = 2 * v
        if part == 'up':
            Y = np.where(Y < ysplit, Y + 2, Y)
        Y = Y[:, None].repeat(n, 1)
        a, nn, r = look(alb.copy(), nrm.copy(), rgh.copy(), Y, np.random.default_rng(seed))
        res[part] = {'albedo': _save(a, nm[f'{part}_albedo']), 'normal': _save(enc_n(nn), nm[f'{part}_normal']),
                     'rough': _save(r, nm[f'{part}_rough'])}
    return res['lo'], res['up']


def _recolor(target, keep=.25, gamma=1.0):
    t = np.array(target, np.float32) / 255

    def f(a):
        L = lum(a)
        rel = (L / L.mean()) ** gamma
        return np.clip(t * rel[..., None] * (1 - keep) + a * (t.mean() / a.mean()) * keep, 0, 1)
    return f


def _damp(Y, n, seed, base=.62, amp=.22):
    tl = TX.fbm(n, seed, 3.6)
    tide = base + amp * (tl[n // 3:n // 3 + 1, :] - .5) * 2 + (TX.fbm(n, seed + 1, 2.2) - .5) * .12
    return tide


def look_foyer(alb, nrm, rgh, Y, rng):
    """lime whitewash above a teal oil-paint dado (1.05 m); rising damp, soot, roof-leak streaks."""
    n = alb.shape[0]
    big = TX.fbm(n, 11, 3.2); mid = TX.fbm(n, 12, 2.2); fine = TX.fbm(n, 13, 1.0)
    paint_c = np.array((60, 88, 82), np.float32) / 255
    dado = (Y < 1.05).astype(np.float32)
    # oil paint: smooth layer that keeps the plaster's large relief, flaking in patches
    fl = TX.fbm(n, 14, 2.4)
    tide = _damp(Y, n, 15, .58, .26)
    flake = (fl + .12 * np.clip((tide + .1 - Y) / .5, 0, 1) - .80 > 0).astype(np.float32)
    flake = gblur(flake, 1)
    L = lum(alb)
    paint = paint_c * (.85 + .3 * (L / L.mean() - 1))[..., None] * (.92 + .16 * mid[..., None])
    pm = dado * (1 - flake)
    a = alb * (1 - pm[..., None]) + paint * pm[..., None]
    # paint edge relief (raised paint layer)
    hn = height_to_normal(gblur(pm, 1), 2.5)
    nrm = blend_n(nrm, hn)
    # rising damp: darker, greenish below a wavy tide line, salt bloom on the line, mould spots
    below = np.clip((tide - Y) / .40, 0, 1) * (.55 + .45 * big)
    a = a * (1 - .42 * below[..., None]) + np.array([.20, .21, .15]) * .25 * below[..., None]
    salt = np.exp(-((Y - tide) / .035) ** 2) * (.4 + .6 * fine)
    a = a + np.array([.20, .19, .16]) * salt[..., None] * .30
    brown = np.exp(-((Y - tide + .06) / .06) ** 2) * (.5 + .5 * mid)
    a = a * (1 - .25 * brown[..., None])
    mould = np.clip((TX.fbm(n, 16, 1.4) - .62) * 4, 0, 1) * np.clip((tide + .1 - Y) / .5, 0, 1)
    a = a * (1 - .45 * mould[..., None])
    # roof-leak streaks from the top + soot under the ceiling
    st = TX.fbm(n, 17, 2.0, aniso=(1, 22))
    streak = np.clip((st - .60) * 4, 0, 1) * np.clip((Y - 1.3) / 1.4, 0, 1)
    a = a * (1 - .28 * streak[..., None]) + np.array([.10, .08, .04]) * .25 * streak[..., None]
    soot = np.clip((Y - 2.35) / .6, 0, 1) ** 1.4 * (.6 + .4 * big)
    a = a * (1 - .42 * soot[..., None])
    # skirting scuffs
    scuff = np.clip((.22 - Y) / .2, 0, 1) * np.clip((TX.fbm(n, 18, 1.2) - .5) * 3, 0, 1)
    a = a * (1 - .3 * scuff[..., None])
    r = rgh * .3 + .62
    r = r * (1 - pm) + pm * (.42 + .15 * fine)          # oil paint has a dull sheen
    r = np.clip(r - .12 * below * (1 - pm) + .1 * soot, .25, .95)
    return np.clip(a, 0, 1), nrm, r


def look_corridor(alb, nrm, rgh, Y, rng):
    """pale green distemper over lime, flaking to grey render (plaster_peeling scan), damp + soot."""
    n = alb.shape[0]
    big = TX.fbm(n, 21, 3.2); mid = TX.fbm(n, 22, 2.2); fine = TX.fbm(n, 23, 1.0)
    L = lum(alb)
    lost = np.clip((.62 - L) * 4, 0, 1)                   # dark parts of the scan = plaster gone
    green = np.array((132, 146, 120), np.float32) / 255 * (.85 + .3 * (L / L.mean() - 1))[..., None]
    render = np.array((96, 92, 84), np.float32) / 255 * (.8 + .4 * mid[..., None])
    a = green * (1 - lost[..., None]) + render * lost[..., None]
    tide = _damp(Y, n, 25, .82, .20)
    below = np.clip((tide - Y) / .5, 0, 1) * (.5 + .5 * big)
    a = a * (1 - .45 * below[..., None]) + np.array([.16, .16, .11]) * .3 * below[..., None]
    salt = np.exp(-((Y - tide) / .04) ** 2) * (.4 + .6 * fine)
    a = a + np.array([.18, .18, .15]) * salt[..., None] * .5
    st = TX.fbm(n, 27, 2.0, aniso=(1, 22))
    streak = np.clip((st - .58) * 4, 0, 1) * np.clip((Y - 1.2) / 1.5, 0, 1)
    a = a * (1 - .30 * streak[..., None])
    soot = np.clip((Y - 2.3) / .6, 0, 1) ** 1.4 * (.6 + .4 * big)
    a = a * (1 - .45 * soot[..., None])
    r = np.clip(rgh * .4 + .55 - .1 * below, .3, .95)
    return np.clip(a, 0, 1), nrm, r


def look_room(alb, nrm, rgh, Y, rng):
    """the shut back room: ochre limewash gone grey-brown, heavy damp, black mould, leak stains."""
    n = alb.shape[0]
    big = TX.fbm(n, 31, 3.4); mid = TX.fbm(n, 32, 2.2); fine = TX.fbm(n, 33, 1.0)
    a = alb
    tide = _damp(Y, n, 35, 1.05, .30)
    below = np.clip((tide - Y) / .7, 0, 1) * (.55 + .45 * big)
    a = a * (1 - .5 * below[..., None]) + np.array([.14, .15, .10]) * .3 * below[..., None]
    salt = np.exp(-((Y - tide) / .05) ** 2) * (.4 + .6 * fine)
    a = a + np.array([.17, .16, .13]) * salt[..., None] * .55
    mould = np.clip((TX.fbm(n, 36, 1.3) - .58) * 4, 0, 1) * (np.clip((tide + .2 - Y) / .6, 0, 1) + np.clip((Y - 2.3) / .5, 0, 1))
    a = a * (1 - .55 * mould[..., None])
    st = TX.fbm(n, 37, 2.0, aniso=(1, 20))
    streak = np.clip((st - .56) * 4, 0, 1) * np.clip((Y - 1.0) / 1.6, 0, 1)
    a = a * (1 - .35 * streak[..., None]) + np.array([.10, .07, .03]) * .3 * streak[..., None]
    soot = np.clip((Y - 2.25) / .65, 0, 1) ** 1.3 * (.6 + .4 * big)
    a = a * (1 - .5 * soot[..., None])
    r = np.clip(rgh * .4 + .55 - .12 * below, .3, .95)
    return np.clip(a, 0, 1), nrm, r


def foyer_walls():
    return wall_pair('fywall', 'plaster_interior', look_foyer, ysplit=1.04,
                     recolor=_recolor((206, 190, 158), keep=.35, gamma=1.2))


def corridor_walls():
    return wall_pair('corwall', 'plaster_peeling', look_corridor, ysplit=1.0)


def room_walls():
    return wall_pair('roomwall', 'plaster_damp', look_room, ysplit=1.0,
                     recolor=_recolor((150, 132, 102), keep=.45, gamma=1.1))


# ------------------------------------------------------------------ rugs (custom albedo + woven scan relief)

def rug_set(tag, albedo_img, reps, n=1024):
    names = {m: f'rug_{tag}_{m}' for m in ('albedo', 'normal', 'rough')}
    have = _done(names)
    if have:
        return have
    a = np.asarray(Image.fromarray((np.clip(albedo_img, 0, 1) * 255).astype(np.uint8)).resize((n, n), Image.BICUBIC), np.float32) / 255
    cl = retile('dust_sheet_cloth', reps, n)
    cn = _load(cl['normal']); cr = _load(cl['rough'], 'L')
    L = lum(_load(retile('dust_sheet_cloth', reps, n, maps=('albedo',))['albedo']))
    a = a * np.clip(L / L.mean(), .7, 1.3)[..., None] ** .8
    pile = TX.fbm(n, 5, .6)
    a = a * (.9 + .2 * pile[..., None])
    return {'albedo': _save(a, names['albedo']), 'normal': _save(enc_n(blend_n(dec_n(cn), height_to_normal(pile, 1.0))), names['normal']),
            'rough': _save(np.clip(cr * .3 + .72, 0, 1), names['rough'])}


if __name__ == '__main__':
    print(athangudi())
    print(athangudi(variant='back'))
    print(foyer_walls())
    print(corridor_walls())
    print(room_walls())


def rotated(key, tint=None, n=1024):
    """Scan maps rotated 90 degrees (grain / boards along V instead of U), tint baked in.
    For members that run along z where world UVs would put the grain across them."""
    tag = f'rot_{key}' + ('' if tint is None else '_%02x%02x%02x' % tuple(int(c * 255) for c in tint))
    names = {m: f'{tag}_{m}' for m in ('albedo', 'normal', 'rough')}
    have = _done(names)
    if have:
        return have
    src = PBR.paths(key, '1k')
    a = np.rot90(_load(src['albedo'], 'RGB', n))
    if tint is not None:
        a = a * np.array(tint, np.float32)
    nn = np.rot90(dec_n(_load(src['normal'], 'RGB', n)))
    nn = np.stack([-nn[..., 1], nn[..., 0], nn[..., 2]], -1)
    r = np.rot90(_load(src['rough'], 'L', n))
    return {'albedo': _save(a, names['albedo']), 'normal': _save(enc_n(nn), names['normal']), 'rough': _save(r, names['rough'])}
