"""Scene 'car' (HD pass): the family saloon - original design, 1990s Indian family saloon feel, no brand.

Built in CAR-LOCAL game coordinates exactly like world.js carBuild(): origin on the ground
under the car centre, +Y up, front of the car toward -Z, right-hand drive (driver at +X).
Player eye in the back seat: car-local (-0.055, 1.58, 0.78) looking -Z.
Front occupants sit at (+-.48, .246, -.366) (characters_car).

Nodes in car.glb / car_hd.glb:
  lm_car         lightmapped body + interior (lm group 'car', 2048 atlas)
  vc_car         vertex-lit small parts (chrome, tyres, wheel, charm, knobs ...)
  glow_car       emissive: headlight lenses, tail lights, dials, radio display, mirror glass
  glow_glass     side/rear window glass, material car_g_glass (the game makes it see-through)
  *_hdonly       purely decorative detail (ob['hd_only']=True), hidden by the game in LIGHT
  wiper          dyn: driver-side wiper, pivot (-.64, 1.006, -1.305), node rotated x=.345;
                 blade lies along local +X, the game spins its local Z.
The windshield itself is NOT modelled (the game draws it + rain streaks).

Materials: CC0 photo-scanned PBR (blender/pbr.py) recoloured per part; the body paint gets a
custom wet roughness (rain beads) and a mud-splashed variant for the lower body.
"""
import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..')); import bl
import bpy, bmesh, math
import numpy as np
from mathutils import Vector, Matrix
import textures as TX
import pbr as PBR

pi = math.pi
LM = 'car'
sc = bl.reset(threads=2)
bl.world(color=(0.018, 0.026, 0.040), strength=1.4)


# ------------------------------------------------------------------ materials
def M(name, **k):
    return bl.material('car_' + name, **k)


def _mean_albedo(key):
    from PIL import Image
    a = np.asarray(Image.open(PBR.paths(key, '1k')['albedo']).convert('RGB')).astype(np.float32) / 255
    return a.reshape(-1, 3).mean(0)


def recolor(key, target):
    """tint that moves the scan's mean albedo onto `target` (sRGB 0..1), keeping its detail."""
    m = _mean_albedo(key)
    return tuple(round(float(t / max(c, 1e-3)), 3) for t, c in zip(target, m))


def PM(name, key, target, meters=None, ns=1.0):
    return M(name, pbr=key, tint=recolor(key, target), meters=meters, normal_strength=ns)


def _set_image(mat, which, path, srgb):
    """Replace the albedo ('BaseTex') or roughness image of a pbr material."""
    nt = mat.node_tree
    p = nt.nodes['Principled BSDF']
    if which == 'albedo':
        node = nt.nodes['BaseTex']
    else:
        node = p.inputs['Roughness'].links[0].from_node
    node.image = bpy.data.images.load(path, check_existing=True)
    if not srgb:
        node.image.colorspace_settings.name = 'Non-Color'


def paint_materials():
    """Body enamel (wet) + mud-splashed lower-body variant. One tile = 1 m, world UVs: on the
    side faces image V == height above the ground (mod 1 m), so the mud band sits at the sills."""
    from PIL import Image
    tint = recolor('metal_painted_car', (.255, .345, .375))
    paint = M('paint', pbr='metal_painted_car', tint=tint, meters=1.0, normal_strength=.6)
    low = bl.material('car_paint_low', pbr='metal_painted_car', tint=tint, meters=1.0, normal_strength=.6)
    alb_path = paint.node_tree.nodes['BaseTex'].image.filepath
    alb = np.asarray(Image.open(bpy.path.abspath(alb_path)).convert('RGB')).astype(np.float32) / 255
    n = alb.shape[0]
    rough = np.asarray(Image.open(PBR.paths('metal_painted_car', '1k')['rough']).convert('L')).astype(np.float32) / 255
    rough = rough.copy()
    if rough.shape[0] != n:
        rough = np.asarray(Image.fromarray((rough * 255).astype(np.uint8)).resize((n, n))).astype(np.float32) / 255
    r = TX.rng(907)
    # rain-wet enamel: glossy base, beads (very glossy dots with a rougher rim), run streaks
    wet = rough * .45 + .02
    streak = TX.fbm(n, 911, 2.0, aniso=(24, 1))
    wet = wet * (.85 + .3 * streak)
    beads = np.zeros((n, n), np.float32)
    rims = np.zeros((n, n), np.float32)
    for _ in range(2600):
        cx, cy, rr = r.uniform(0, n), r.uniform(0, n), r.uniform(1.5, 5.5)
        x0, x1, y0, y1 = int(cx - rr - 2), int(cx + rr + 3), int(cy - rr - 2), int(cy + rr + 3)
        yy, xx = np.mgrid[y0:y1, x0:x1]
        d = np.hypot(xx - cx, (yy - cy) * .8) / rr
        beads[yy % n, xx % n] = np.maximum(beads[yy % n, xx % n], np.clip(1 - d, 0, 1))
        rims[yy % n, xx % n] = np.maximum(rims[yy % n, xx % n], np.clip(1 - np.abs(d - 1) * 5, 0, 1))
    wet = np.clip(wet * (1 - .8 * (beads > .05)) + .18 * rims, .03, 1)
    alb_w = np.clip(alb * (1 - .10 * rims[..., None]) + .05 * beads[..., None] ** 2, 0, 1)
    pa = os.path.join(bl.TEX_DIR, 'car_paint_wet_albedo.jpg')
    pr = os.path.join(bl.TEX_DIR, 'car_paint_wet_rough.jpg')
    TX.save(alb_w, pa)
    TX.save(np.repeat(wet[..., None], 3, 2), pr)
    _set_image(paint, 'albedo', pa, True)
    _set_image(paint, 'rough', pr, False)
    # mud band: heavy at the sill (h < .40), splashes thrown up to ~.6 m, drips running down
    mud = np.asarray(Image.open(PBR.paths('mud_wet', '1k')['albedo']).convert('RGB').resize((n, n))).astype(np.float32) / 255
    mud = np.clip(mud * np.array([1.25, 1.08, .88]) * 1.15, 0, 1)
    h = 1 - (np.arange(n)[:, None] + .5) / n          # image row 0 = top = 1 m
    h = np.repeat(h, n, 1)
    nz = TX.fbm(n, 913, 2.2)
    vert = TX.fbm(n, 914, 1.6, aniso=(30, 1))           # vertical streaks
    edge = .43 + .10 * nz + .14 * (vert - .5)
    mask = np.clip((edge - h) / .05, 0, 1)
    spat = np.zeros((n, n), np.float32)                 # flung droplets above the band
    for _ in range(1400):
        hy = r.uniform(.38, .66) if r.random() < .8 else r.uniform(.30, .80)
        cy, cx, rr = (1 - hy) * n, r.uniform(0, n), r.uniform(1.0, 4.5) * (1.4 - hy)
        x0, x1, y0, y1 = int(cx - rr - 2), int(cx + rr + 3), int(cy - rr * 2 - 2), int(cy + rr * 2 + 3)
        yy, xx = np.mgrid[y0:y1, x0:x1]
        d = np.hypot(xx - cx, (yy - cy) * .6) / rr
        spat[yy % n, xx % n] = np.maximum(spat[yy % n, xx % n], np.clip((1 - d) * 3, 0, 1))
    mask = np.clip(np.maximum(mask, spat * (h < .75)), 0, 1)
    dirt = np.clip((.62 - h) / .3, 0, 1) * (.35 + .4 * nz)   # general grime film
    low_alb = alb_w * (1 - .45 * dirt[..., None])
    low_alb = low_alb * (1 - mask[..., None]) + mud * mask[..., None]
    low_r = np.clip(wet * (1 - mask) + (.72 + .2 * nz) * mask, .03, 1)
    low_r = low_r * (1 - .5 * dirt) + .6 * dirt * (1 - mask) * .5 + low_r * .5 * dirt * 0
    la = os.path.join(bl.TEX_DIR, 'car_paint_mud_albedo.jpg')
    lr = os.path.join(bl.TEX_DIR, 'car_paint_mud_rough.jpg')
    TX.save(np.clip(low_alb, 0, 1), la)
    TX.save(np.repeat(np.clip(low_r, 0, 1)[..., None], 3, 2), lr)
    _set_image(low, 'albedo', la, True)
    _set_image(low, 'rough', lr, False)
    return paint, low


PAINT, PAINT_LOW = paint_materials()
SEAT = PM('seat', 'fabric_upholstery', (.37, .165, .14), meters=.34, ns=1.2)      # faded maroon velour
VINYL = PM('vinyl', 'leather_worn', (.26, .18, .13), meters=.6)                  # brown vinyl / leatherette
DASH = PM('dash', 'leather_worn', (.085, .077, .07), meters=.45)                 # black grained dash vinyl
HEADL = PM('headliner', 'dust_sheet_cloth', (.50, .47, .41), meters=.5)           # beige headliner cloth
CARPET = PM('carpet', 'dust_sheet_cloth', (.14, .118, .095), meters=.22, ns=1.6)  # dark loop carpet
WOOD = PM('wood', 'mirror_frame_wood', (.26, .13, .055), meters=.4)               # dash veneer
UNDER = M('under', color=(.022, .022, .021))
BLACK = M('black', color=(.016, .016, .016))
PLAST = M('plastic', color=(.045, .043, .041))


def chrome_material(name, gain):
    """Baked-light friendly chrome: diffuse only (metals bake black), so the albedo carries a fake
    environment reflection - dark ground, bright horizon line, night sky - banded by height."""
    n = 256
    v = (np.arange(n)[::-1, None] + .5) / n          # 0 = bottom of the image
    col = np.zeros((n, 1, 3), np.float32)
    ground = np.array([.16, .14, .12]); hor = np.array([.95, .97, 1.0]); sky0 = np.array([.62, .67, .74]); sky1 = np.array([.34, .37, .43])
    for i, t in enumerate(v[:, 0]):
        if t < .42:
            c = ground * (.6 + .4 * t / .42)
        elif t < .5:
            c = ground + (hor - ground) * ((t - .42) / .08) ** 1.5
        else:
            c = hor + (sky0 - hor) * min((t - .5) / .12, 1) + (sky1 - sky0) * max((t - .62) / .38, 0)
        col[i, 0] = c
    img = np.repeat(col, n, 1) * (.92 + .16 * TX.fbm(n, 97, 3.0, aniso=(1, 12))[..., None])
    path = os.path.join(bl.TEX_DIR, f'{name}.jpg')
    TX.save(np.clip(img * gain, 0, 1), path)
    m = bl.image_material(name, path, kind='vc')
    m['meters'] = .274     # puts the horizon line at bumper height (y=.40)
    return m


CHROME = chrome_material('car_chrome', 1.0)
CHROME_D = chrome_material('car_chrome_dull', .55)
RUBBER = M('rubber', color=(.028, .028, .028))
TYRE = M('tyre', color=(.042, .041, .040))
STEEL = M('steel', color=(.16, .165, .17))
MUDC = M('mud', color=(.11, .085, .06))
PLATE = M('plate', tex='car_plate', meters=1.0)
TRIM = M('trim_dark', color=(.085, .062, .05))      # dark brown vinyl piping / pads
SEAM = M('seam', color=(.05, .028, .024))           # sewn channels in the velour
HSEAM = M('hseam', color=(.25, .23, .19))           # headliner bows / seams
BELT_M = M('belt', color=(.06, .06, .065))          # seat-belt webbing
AMBER = M('amber', color=(.55, .24, .04))
REDL = M('red_lens', color=(.30, .02, .02))
BRASS = M('brass', color=(.56, .40, .15))
REDT = M('red_thread', color=(.50, .035, .03))
GOLDT = M('gold_thread', color=(.66, .48, .15))
MARI = M('marigold', color=(.85, .42, .03))
MARI2 = M('marigold_y', color=(.88, .62, .06))
CREAM = M('cream', color=(.62, .56, .44))
CLOTH = M('duster', color=(.70, .52, .12))
PAPER = M('paper', color=(.55, .52, .45))
NEEDLE = M('needle', color=(.80, .22, .06))
LENS = M('lens_pale', color=(.66, .62, .52))
G_HEAD = M('g_head', emit=(1.0, .88, .68), strength=6.0)
G_HEAD2 = M('g_head_flute', emit=(1.0, .86, .64), strength=2.6)
G_TAIL = M('g_tail', emit=(.85, .06, .035), strength=3.0)
G_TAIL2 = M('g_tail_rib', emit=(.70, .04, .03), strength=1.6)
G_DIAL = M('g_dial', emit=(1.0, .62, .30), strength=.8)
G_WARN = M('g_warn', emit=(.2, 1.0, .3), strength=.6)
G_RADIO = M('g_radio', emit=(1.0, .52, .22), strength=.8)
G_MIRR = M('g_mirror', emit=(.055, .065, .08), strength=1.0)
G_GLASS = M('g_glass', emit=(.008, .011, .016), strength=1.0, double=True)
G_DOME = M('g_dome', emit=(1.0, .78, .5), strength=1.5)
for _m, _r in ((CHROME, .18), (CHROME_D, .35), (G_MIRR, .05), (BLACK, .5), (PLAST, .55), (RUBBER, .7),
               (AMBER, .2), (REDL, .2), (LENS, .2), (BRASS, .35), (STEEL, .4)):
    _m.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = _r


# ------------------------------------------------------------------ helpers
def hd(*obs):
    """purely decorative: hidden in the LIGHT tier"""
    for o in obs:
        o['hd_only'] = True
    return obs[0] if len(obs) == 1 else obs


def set_smooth(ob, ang=40):
    for p in ob.data.polygons:
        p.use_smooth = True
    try:
        ob.data.set_sharp_from_angle(angle=math.radians(ang))
    except Exception:
        pass
    return ob


def mk(name, m, verts, faces, smooth=False, sharp=40, recalc=False, **kw):
    bm = bmesh.new()
    vs = [bm.verts.new(bl.gv(*v)) for v in verts]
    for f in faces:
        try:
            bm.faces.new([vs[i] for i in f])
        except ValueError:
            pass
    if recalc:
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    kw.setdefault('lm', LM)
    ob = bl._obj(name, bm, m, **kw)
    if smooth:
        set_smooth(ob, sharp)
    return ob


def B(name, m, c, s, rot=None, bevel=0.0, smooth=False, **kw):
    kw.setdefault('lm', LM)
    ob = bl.box(name, m, c, s, rot=rot, bevel=bevel, **kw)
    if smooth:
        set_smooth(ob, 50)
    return ob


def ROD(name, m, a, b, r, seg=8, **kw):
    kw.setdefault('lm', LM)
    kw.setdefault('kind', 'vc')
    return set_smooth(bl.rod(name, m, a, b, r, seg=seg, **kw), 60)


def SPH(name, m, c, r, seg=12, rings=8, **kw):
    kw.setdefault('lm', LM)
    kw.setdefault('kind', 'vc')
    return bl.sphere(name, m, c, r, seg=seg, rings=rings, **kw)


def Rx(a):
    return Matrix.Rotation(a, 3, 'X')


def TF(c, rx, local):
    """game point = c + Rx(rx) @ local (single X rotation, same convention as three.js)."""
    return tuple(Vector(c) + Rx(rx) @ Vector(local))


def circle(r, n, rx=None):
    rx = rx or r
    return [(rx * math.cos(2 * pi * i / n), r * math.sin(2 * pi * i / n)) for i in range(n)]


def rrect(w, h, r, n=3):
    """rounded-rectangle 2D profile (CCW), w x h, corner radius r"""
    out = []
    for cx, cy, a0 in ((w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, pi / 2),
                       (-w / 2 + r, -h / 2 + r, pi), (w / 2 - r, -h / 2 + r, 1.5 * pi)):
        for i in range(n + 1):
            a = a0 + (pi / 2) * i / n
            out.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return out


def sweep(name, m, pts, prof, closed=False, up=None, cap=True, smooth=True, scale=None, **kw):
    """Sweep a closed 2D profile (CCW) along a game-space polyline."""
    P = [Vector(p) for p in pts]
    N = len(P)
    T = []
    for i in range(N):
        if closed:
            t = P[(i + 1) % N] - P[i - 1]
        else:
            t = P[min(i + 1, N - 1)] - P[max(i - 1, 0)]
        T.append(t.normalized())
    frames = []
    if up is not None:
        U = Vector(up)
        for t in T:
            n = U.cross(t)
            if n.length < 1e-6:
                n = Vector((1, 0, 0)).cross(t)
            n.normalize()
            frames.append((n, t.cross(n).normalized()))
    else:
        t0 = T[0]
        a = Vector((0, 1, 0)) if abs(t0.y) < .9 else Vector((1, 0, 0))
        n = a.cross(t0).normalized()
        for t in T:
            n = (n - t * n.dot(t)).normalized()
            frames.append((n, t.cross(n).normalized()))
    verts, faces = [], []
    k = len(prof)
    for i, (p, (n, u)) in enumerate(zip(P, frames)):
        s = scale[i] if scale else 1.0
        verts += [tuple(p + n * a * s + u * b * s) for a, b in prof]
    segs = N if closed else N - 1
    for i in range(segs):
        i2 = (i + 1) % N
        for j in range(k):
            j2 = (j + 1) % k
            faces.append((i * k + j, i * k + j2, i2 * k + j2, i2 * k + j))
    if cap and not closed:
        faces.append(tuple(range(k))[::-1])
        faces.append(tuple(range((N - 1) * k, N * k)))
    kw.setdefault('kind', 'vc')
    return mk(name, m, verts, faces, smooth=smooth, sharp=70, recalc=True, **kw)


def lathe(name, m, center, axis, prof, seg=24, smooth=True, rmod=None, sharp=50, **kw):
    """Revolve (radius, axial) profile around game axis through center.
    Traverse the profile clockwise in the (axial right, radius up) plane for outward normals.
    A radius of 0 makes a pole (triangle fan). rmod(j, k) -> radius offset (tread blocks)."""
    c = Vector(center)
    a = Vector(axis).normalized()
    ref = Vector((0, 1, 0)) if abs(a.y) < .9 else Vector((1, 0, 0))
    e1 = a.cross(ref).normalized()
    e2 = a.cross(e1)
    verts, faces, rows = [], [], []
    for j, (r, h) in enumerate(prof):
        if r <= 1e-6:
            rows.append([len(verts)] * seg)
            verts.append(tuple(c + a * h))
        else:
            row = []
            for k in range(seg):
                th = 2 * pi * k / seg
                rr = r + (rmod(j, k) if rmod else 0)
                row.append(len(verts))
                verts.append(tuple(c + a * h + (e1 * math.cos(th) + e2 * math.sin(th)) * rr))
            rows.append(row)
    for i in range(len(prof) - 1):
        A, Bq = rows[i], rows[i + 1]
        for k in range(seg):
            k2 = (k + 1) % seg
            f = [A[k], A[k2], Bq[k2], Bq[k]]
            ff = []
            for v in f:
                if v not in ff:
                    ff.append(v)
            if len(ff) >= 3:
                faces.append(tuple(ff))
    kw.setdefault('kind', 'vc')
    return mk(name, m, verts, faces, smooth=smooth, sharp=sharp, **kw)


def disc(name, m, center, normal, r, seg=20, **kw):
    return lathe(name, m, center, normal, [(r, 0), (0, 0.0005)], seg=seg, smooth=False, **kw)


def beam(name, m, a, b, w, d, ref=(1, 0, 0), bevel=0.0, **kw):
    """Box from game point a to b; d = thickness along ref, w = width across."""
    A, Bv = Vector(a), Vector(b)
    L = (Bv - A).normalized()
    X = Vector(ref)
    X = (X - L * X.dot(L)).normalized()
    Y = L.cross(X)
    vs = []
    for p in (A, Bv):
        for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            vs.append(tuple(p + X * sx * d / 2 + Y * sy * w / 2))
    faces = [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    ob = mk(name, m, vs, faces, recalc=True, **kw)
    if bevel:
        bl.bevel(ob, bevel, 2)
        set_smooth(ob, 50)
    return ob


def panel(name, m, pts, thick, bevel=0.0, **kw):
    """Planar polygon (game points) extruded by thick along its normal."""
    kw.setdefault('lm', LM)
    ob = bl.poly(name, m, pts, thickness=thick, **kw)
    if bevel:
        bl.bevel(ob, bevel, 2)
    return ob


def boolean(ob, cutter, op='DIFFERENCE'):
    md = ob.modifiers.new('b', 'BOOLEAN')
    md.operation = op
    md.solver = 'EXACT'
    md.object = cutter
    try:
        md.material_mode = 'TRANSFER'
    except Exception:
        pass
    bl.apply_mods(ob)
    bpy.data.objects.remove(cutter)


# ------------------------------------------------------------------ body shell (lofted solid)
W, ZF, ZR, RF, RR, YM, NB = .975, -2.20, 2.19, .16, .18, .62, 5.0
BELT, BELT_R, TOPG = 1.06, 1.085, 2.07     # side window sill (front / rear) and glass top
YT = [(-2.20, .90), (-2.0, .925), (-1.7, .948), (-1.45, .958), (-1.36, .96), (-1.24, BELT),
      (1.48, BELT_R), (1.72, .975), (1.95, .962), (2.19, .91)]
YB = [(-2.20, .36), (-1.85, .33), (-1.45, .30), (1.55, .30), (1.95, .33), (2.19, .36)]
NT = [(-2.2, 5.0), (-1.40, 5.0), (-1.26, 10.0), (1.50, 10.0), (1.72, 6.0), (2.2, 6.0)]
CR = [(-2.2, .02), (-1.40, .025), (-1.26, 0.0), (1.50, 0.0), (1.72, .022), (2.2, .018)]


def belt(z):
    return BELT + (BELT_R - BELT) * min(max((z + 1.24) / 2.72, 0), 1)


def ip(tab, z):
    return float(np.interp(z, [a for a, b in tab], [b for a, b in tab]))


def params(z):
    hw, yb, yt, nt, cr = W, ip(YB, z), ip(YT, z), ip(NT, z), ip(CR, z)
    e = 0.0
    if z < ZF + RF:
        d = ZF + RF - z
        e = RF - math.sqrt(max(RF * RF - d * d, 0))
    if z > ZR - RR:
        d = z - (ZR - RR)
        e = RR - math.sqrt(max(RR * RR - d * d, 0))
    return hw - e, yb + e * .45, yt - e * .4, nt, cr


def _resample(x, y, n):
    d = np.hypot(np.diff(x), np.diff(y))
    ang = np.unwrap(np.arctan2(np.diff(y), np.diff(x)))
    turn = np.abs(np.diff(ang, prepend=ang[0]))
    w = d + .05 * turn
    m = np.concatenate([[0], np.cumsum(w)])
    m /= m[-1]
    t = np.linspace(0, 1, n + 1)
    return list(zip(np.interp(t, m, x), np.interp(t, m, y)))


def half_profile(z, ntop=18, nbot=9):
    hw, yb, yt, nt, cr = params(z)
    th = np.linspace(0, pi / 2, 400)
    c, s = np.cos(th), np.sin(th)
    x = hw * c ** (2 / nt)
    y = YM + (yt - YM) * s ** (2 / nt) + cr * (1 - (x / hw) ** 2)
    top = _resample(x, y, ntop)
    xb = hw * c ** (2 / NB)
    ybb = YM - (YM - yb) * s ** (2 / NB)
    bot = _resample(xb, ybb, nbot)
    hp = bot[::-1] + top[1:]
    hp[0] = (0.0, hp[0][1])
    hp[-1] = (0.0, hp[-1][1])
    return hp


def ring(z):
    hp = half_profile(z)
    right = [(x, y, z) for x, y in hp]
    left = [(-x, y, z) for x, y in reversed(hp[1:-1])]
    return right + left


def top_y(x, z):
    hw, yb, yt, nt, cr = params(z)
    r = min(abs(x) / hw, 1)
    return YM + (yt - YM) * (1 - r ** nt) ** (1 / nt) + cr * (1 - r * r)


def side_x(y, z):
    hw, yb, yt, nt, cr = params(z)
    if y >= YM:
        r = min((y - YM) / (yt - YM), .9999)
        return hw * (1 - r ** nt) ** (1 / nt)
    r = min((YM - y) / (YM - yb), .9999)
    return hw * (1 - r ** NB) ** (1 / NB)


def stations():
    zs = [ZF + RF * (1 - math.cos(a)) for a in np.linspace(0, pi / 2, 7)]
    zs += list(np.arange(ZF + RF + .08, ZR - RR - .04, .08))
    zs += [-1.45, -1.34, -1.30, -1.26, 1.52, 1.62, 1.70]
    zs += [ZR - RR * (1 - math.cos(a)) for a in np.linspace(0, pi / 2, 7)]
    zs = sorted(set(round(z, 4) for z in zs))
    out = []
    for z in zs:
        if not out or z - out[-1] > .02:
            out.append(z)
    return out


def loft(name, m, rings, **kw):
    n = len(rings[0])
    verts, faces = [], []
    for r in rings:
        verts += r
    for k in range(len(rings) - 1):
        a, b = k * n, (k + 1) * n
        for i in range(n):
            j = (i + 1) % n
            faces.append((a + i, a + j, b + j, b + i))
    faces.append(tuple(range(n))[::-1])
    faces.append(tuple(range((len(rings) - 1) * n, len(rings) * n)))
    return mk(name, m, verts, faces, recalc=True, **kw)


body = loft('body', PAINT, [ring(z) for z in stations()])
# cabin cavity, footwell, wheel arches
boolean(body, bl.box('cut_cab', CARPET, (0, 1.535, .155), (1.81, 2.13, 2.89)))
boolean(body, bl.box('cut_foot', CARPET, (0, .635, -1.40), (1.72, .33, .25)))
for s in (-1, 1):
    for zc in (-1.36, 1.43):
        boolean(body, bl.cyl('cut_arch', UNDER, (s * 1.12, .36, zc), .445, .72, seg=48, rot=(0, 0, pi / 2)))
# lower body (sills, bumper skirts) gets the mud-splashed paint variant
body.data.materials.append(PAINT_LOW)
i_low = list(body.data.materials).index(PAINT_LOW)
i_paint = list(body.data.materials).index(PAINT)
for p in body.data.polygons:
    if p.material_index == i_paint and p.center.z < .56 and abs(p.normal.z) < .75:
        p.material_index = i_low
bl.world_uv(body)
set_smooth(body, 32)


def surf_ribbon(name, m, pts3, normals, w, lift=.0015, **kw):
    verts, faces = [], []
    P = [Vector(p) for p in pts3]
    for i, (p, n) in enumerate(zip(P, normals)):
        t = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized()
        n = Vector(n).normalized()
        sd = t.cross(n).normalized() * (w / 2)
        q = p + n * lift
        verts += [tuple(q - sd), tuple(q + sd)]
    for i in range(len(P) - 1):
        faces.append((2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2))
    kw.setdefault('kind', 'vc')
    ob = mk(name, m, verts, faces, **kw)
    # make sure the ribbon faces outward (along the given normals)
    me = ob.data
    nn = Vector(normals[len(normals) // 2]).normalized()
    nb = bl.gv(*nn)
    if me.polygons and me.polygons[len(me.polygons) // 2].normal.dot(nb) < 0:
        me.flip_normals()
    return ob


def densify(pts, step=.04):
    out = [pts[0]]
    for a, b in zip(pts, pts[1:]):
        d = math.dist(a, b)
        n = max(1, int(d / step))
        for i in range(1, n + 1):
            out.append(tuple(a[j] + (b[j] - a[j]) * i / n for j in range(len(a))))
    return out


def side_pt(s, z, y, lift=0.0):
    x = side_x(y, z)
    dy = (side_x(y + .004, z) - side_x(y - .004, z)) / .008
    dz = (side_x(y, z + .004) - side_x(y, z - .004)) / .008
    n = Vector((s * 1, -dy * s, -dz * s)).normalized()
    return Vector((s * x, y, z)) + n * lift, n


def side_path(s, zy, w, m, name, lift=.0015, **kw):
    zy = densify(zy)
    pts, ns = [], []
    for z, y in zy:
        p, n = side_pt(s, z, y)
        pts.append(tuple(p))
        ns.append(tuple(n))
    return surf_ribbon(name, m, pts, ns, w, lift, **kw)


def top_path(xz, w, m, name, lift=.0015, **kw):
    xz = densify(xz)
    pts, ns = [], []
    for x, z in xz:
        y = top_y(x, z)
        dx = (top_y(x + .004, z) - top_y(x - .004, z)) / .008
        dz = (top_y(x, z + .004) - top_y(x, z - .004)) / .008
        pts.append((x, y, z))
        ns.append((-dx, 1, -dz))
    return surf_ribbon(name, m, pts, ns, w, lift, **kw)


def arc(zc, yc, r, a0, a1, n=12):
    return [(zc + r * math.sin(a), yc + r * math.cos(a)) for a in np.linspace(a0, a1, n)]


# ------------------------------------------------------------------ exterior body details
for s in (-1, 1):
    # panel gaps: front wing / doors / rear quarter
    a0 = math.asin((-1.27 + 1.36) / .5)
    fd = [(-1.27, belt(-1.27) - .01), (-1.27, .9)] + arc(-1.36, .36, .5, a0, pi / 2) + [(-.86, .345), (.445, .345), (.445, belt(.445) - .01)]
    side_path(s, fd, .006, BLACK, 'gap_fdoor')
    a1 = math.asin((1.60 - 1.43) / .5)
    rd = [(.46, .345), (.93, .345)] + arc(1.43, .36, .5, -pi / 2, a1) + [(1.60, .95), (1.56, belt(1.5) - .01)]
    side_path(s, rd, .006, BLACK, 'gap_rdoor')
    # front wing to bonnet shut line along the top of the wing
    side_path(s, [(-2.02, .935), (-1.40, .952)], .005, BLACK, 'gap_wing', lift=.002)
    # waist chrome strip under the windows + rubbing strip with chrome inlay at mid-height
    side_path(s, [(-1.24, belt(-1.24) - .02), (1.49, belt(1.49) - .02)], .012, CHROME, 'belt_chrome', lift=.003)
    for z0, z1 in ((-2.08, -1.84), (-0.86, .43), (.48, .95), (1.92, 2.10)):
        side_path(s, [(z0, .62), (z1, .62)], .032, RUBBER, 'rub_strip', lift=.004)
        side_path(s, [(z0 + .005, .62), (z1 - .005, .62)], .006, CHROME, 'rub_inlay', lift=.009)
    # sill chrome
    side_path(s, [(-.84, .37), (.92, .37)], .014, CHROME_D, 'sill_chrome', lift=.003)
    # door handles: black recess plate + chrome pull handle + key barrel on front doors
    for zc, key in ((.30, True), (1.44, False)):
        p, n = side_pt(s, zc, .93)
        hd(B('door_handle_bk', BLACK, (p.x + s * .001, .93, zc), (.006, .045, .16), bevel=.003, kind='vc'))
        sweep('door_handle', CHROME, [(p.x + s * .004, .93, zc - .075), (p.x + s * .016, .935, zc - .055),
                                      (p.x + s * .019, .937, zc), (p.x + s * .016, .935, zc + .055),
                                      (p.x + s * .004, .93, zc + .075)], rrect(.024, .012, .005, 2), up=(0, 1, 0))
        if key:
            hd(lathe('door_key', CHROME, (p.x + s * .003, .93, zc + .11), (s, 0, 0),
                     [(0, -.003), (.011, -.003), (.011, .004), (.007, .007), (0, .007)], seg=12))
    # front wing side indicator repeater
    p, n = side_pt(s, -1.62, .76)
    B('side_rep', AMBER, (p.x + s * .004, .76, -1.62), (.01, .028, .065), bevel=.004, kind='vc')
    hd(B('side_rep_rim', CHROME, (p.x + s * .001, .76, -1.62), (.008, .036, .075), bevel=.004, kind='vc'))

hood = [(-.80, -1.375), (.80, -1.375), (.80, -2.02), (-.80, -2.02), (-.80, -1.375)]
top_path(hood, .006, BLACK, 'gap_hood')
boot = [(-.80, 1.71), (.80, 1.71), (.80, 2.07), (-.80, 2.07), (-.80, 1.71)]
top_path(boot, .006, BLACK, 'gap_boot')
top_path([(0, -2.03), (0, -1.40)], .010, CHROME, 'hood_strip', lift=.004)
for x in (-.42, .42):      # bonnet pressings (raised ribs, painted)
    top_path([(x, -2.0), (x * .92, -1.42)], .04, PAINT, 'hood_rib', lift=.004, kind='lm')
# hood ornament: small abstract chrome fin (no logo)
yo = top_y(0, -1.98)
sweep('ornament', CHROME, [(0, yo, -1.995), (0, yo + .028, -1.955), (0, yo + .036, -1.90)],
      circle(.009, 8, rx=.004), scale=[1.2, 1.0, .35])
SPH('ornament_ball', CHROME, (0, yo + .006, -1.997), .013, seg=10, rings=6)
# washer jets
for x in (-.35, .35):
    hd(SPH('washer_jet', BLACK, (x, top_y(x, -1.43) + .006, -1.43), (.012, .008, .018), seg=8, rings=5))

# ------------------------------------------------------------------ greenhouse
def gx(y, s, base=.95):
    return s * (base - .06 * (y - BELT) / (TOPG - BELT))


RW0 = .985     # rear window bottom


def zA(y):
    return -1.30 + (y - .90) / 1.315 * .415


for s in (-1, 1):
    beam('a_pillar', PAINT, (s * .948, .90, -1.30), (s * .88, 2.215, -.885), .085, .06, bevel=.012)
    beam('b_pillar', PAINT, (s * .955, BELT - .03, .445), (s * .905, 2.205, .48), .10, .07, bevel=.012)
    # black-out on the B pillar between the windows
    beam('b_pillar_blk', BLACK, (s * .992, BELT + .01, .445), (s * .942, 2.07, .48), .07, .01, kind='vc')
    # C pillar side panel + wrap to the rear window
    yc = top_y(.95, 1.665) - .012
    panel('c_pillar', PAINT, [(s * .955, BELT_R, 1.50), (s * .955, yc, 1.665), (s * .886, 2.19, 1.46),
                              (s * .886, 2.19, 1.24)], .04 * s, bevel=.008)
    panel('c_wrap', PAINT, [(s * .955, yc, 1.665), (s * .90, RW0, 1.672), (s * .84, 2.17, 1.462),
                            (s * .886, 2.19, 1.46)], .03, bevel=.006)
    B('roof_side', PAINT, (s * .912, 2.125, .27), (.06, .12, 2.42), bevel=.015, smooth=True)
    # side glass + rubber seals + chrome frames
    fw = [(zA(BELT + .01) + .05, BELT + .01), (zA(TOPG) + .05, TOPG), (.40, TOPG), (.40, BELT + .01)]
    rw = [(.50, BELT_R), (.50, TOPG), (1.24, TOPG), (1.49, BELT_R)]
    for nm, win in (('glass_f', fw), ('glass_r', rw)):
        mk(nm, G_GLASS, [(gx(y, s, .943), y, z) for z, y in win], [(0, 1, 2, 3)], lm='glass', kind='glow')
        sweep('win_seal', RUBBER, [(gx(y, s, .946), y, z) for z, y in win], circle(.012, 6), closed=True)
        sweep('win_frame', CHROME, [(gx(y, s, .952), y, z) for z, y in win], circle(.0065, 6), closed=True)
    # quarter vent (front door): chrome bar + small vent glass
    ROD('vent_bar', CHROME, (gx(BELT, s, .948), BELT, -.99), (gx(TOPG, s, .948), TOPG, -.76), .009)
    # rain gutter
    ROD('drip_rail', CHROME, (s * .945, 2.19, -.93), (s * .945, 2.19, 1.45), .009, seg=6)

# rear window (v8 review: from the back seat the old full-width glass read as "no car behind you").
# The rear screen sits in the same sloped plane as before but is now a framed, rounded opening (~1.3 x .68 m)
# in a painted rear panel outside and a trimmed surround inside (vinyl frame, rubber gasket, reveal), so every
# look back from the player's seat shows the parcel shelf, the C-pillars, the frame and the glass.
RW_Y0, RW_Y1, RW_Z0, RW_Z1 = .985, 2.17, 1.665, 1.458          # old glass extents (plane through these lines)
RW_T = Vector((0, RW_Y1 - RW_Y0, RW_Z1 - RW_Z0)).normalized()    # up the slope
RW_N = Vector((0, -(RW_Z1 - RW_Z0), RW_Y1 - RW_Y0)).normalized()  # outward (+z, toward the boot)


def rwp(x, y, off=0.0):
    """point on the rear-screen plane at height y (game), pushed `off` metres outward (negative = into the cabin)"""
    z = RW_Z0 + (y - RW_Y0) * (RW_Z1 - RW_Z0) / (RW_Y1 - RW_Y0)
    return tuple(Vector((x, y, z)) + RW_N * off)


def rw_open(grow=0.0, n=5):
    """the opening outline (x, y), CCW seen from behind the car: a rounded trapezoid, wider at the bottom"""
    yb, yt, wb, wt, r = 1.285 - grow, 1.965 + grow, .66 + grow, .60 + grow, .10 + grow
    out = []
    for cx, cy, a0 in ((wt - r, yt - r, 0), (-wt + r, yt - r, pi / 2), (-wb + r, yb + r, pi), (wb - r, yb + r, 1.5 * pi)):
        for i in range(n + 1):
            a = a0 + (pi / 2) * i / n
            out.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return out


def rw_outer(m, x0=.90, x1=.84, y0=RW_Y0, y1=RW_Y1):
    """outline of the old aperture with m points per side, matching rw_open's point count (4 corners x (n+1))"""
    pts = []
    k = m
    corners = [((x1, y1), (-x1, y1)), ((-x1, y1), (-x0, y0)), ((-x0, y0), (x0, y0)), ((x0, y0), (x1, y1))]
    for (ax, ay), (bx, by) in corners:
        for i in range(k):
            t = i / (k - 1)
            pts.append((ax + (bx - ax) * t, ay + (by - ay) * t))
    return pts


def rw_ring(name, m, outer, inner, off, facing, **kw):
    """planar quad strip between two outlines (same count) on the rear-screen plane, facing +-RW_N"""
    n = len(outer)
    verts = [rwp(x, y, off) for x, y in outer] + [rwp(x, y, off) for x, y in inner]
    faces = []
    for i in range(n):
        j = (i + 1) % n
        f = (i, j, n + j, n + i)
        a, b, c = (Vector(verts[q]) for q in f[:3])
        if (b - a).cross(c - a).dot(RW_N * facing) < 0:
            f = f[::-1]
        faces.append(f)
    return mk(name, m, verts, faces, **kw)


_op = rw_open()
_np = len(_op) // 4
# glass: the rounded opening (a fan), a little larger than the visible hole so the gaskets overlap it
_g = rw_open(.012)
mk('glass_back', G_GLASS, [rwp(x, y) for x, y in _g], [tuple(range(len(_g)))], lm='glass', kind='glow')
# outside: painted rear panel round the screen (closes the old full-width aperture), chrome trim + rubber seal
rw_ring('rear_panel', PAINT, rw_outer(_np, .905, .845, RW_Y0 - .005, RW_Y1 + .006), rw_open(.004), .004, 1)
sweep('rear_seal', RUBBER, [rwp(x, y, .006) for x, y in rw_open(.006)], circle(.011, 6), closed=True)
sweep('rear_frame', CHROME, [rwp(x, y, .012) for x, y in rw_open(.018)], circle(.0065, 6), closed=True)
# inside: vinyl surround from the C-pillar trims / headliner to the opening, a black reveal down to the glass and a
# rubber gasket lip; the headliner colour band across the top continues the roof lining down to the screen
RW_IN = -.035
rw_ring('rear_surround', VINYL, rw_outer(_np, .925, .87, 1.20, 2.165), rw_open(), RW_IN, -1)
_hv = [rwp(x, y, RW_IN - .003) for x, y in ((-.87, 1.995), (.87, 1.995), (.925, 2.165), (-.925, 2.165))]
_hf = [(0, 1, 2, 3)]
if (Vector(_hv[1]) - Vector(_hv[0])).cross(Vector(_hv[2]) - Vector(_hv[0])).dot(-RW_N) < 0:
    _hf = [(3, 2, 1, 0)]
mk('rear_header_in', HEADL, _hv, _hf)
_rv_v, _rv_f = [], []
for k, (x, y) in enumerate(_op):
    _rv_v += [rwp(x, y, RW_IN), rwp(x, y, -.002)]
for k in range(len(_op)):
    k2 = (k + 1) % len(_op)
    f = (2 * k, 2 * k2, 2 * k2 + 1, 2 * k + 1)
    a, b, c = (Vector(_rv_v[q]) for q in f[:3])
    ctr = Vector(rwp(0, 1.62, -.02))
    if (b - a).cross(c - a).dot(ctr - a) < 0:      # the reveal faces the middle of the opening
        f = f[::-1]
    _rv_f.append(f)
mk('rear_reveal', BLACK, _rv_v, _rv_f)
sweep('rear_gasket', RUBBER, [rwp(x, y, RW_IN - .002) for x, y in rw_open(-.004)], circle(.009, 6), closed=True)
# heated-screen element lines on the rear glass (inside), now spanning the smaller screen
for k in range(8):
    t = .10 + k * .105
    y = 1.285 + (1.965 - 1.285) * t
    hw_ = .66 + (.60 - .66) * t - .06
    hd(B('defog_line', M('defog', color=(.12, .07, .04)), rwp(0, y, -.004), (2 * hw_, .0025, .0015),
         rot=(-math.atan2(RW_Z0 - RW_Z1, RW_Y1 - RW_Y0), 0, 0), kind='vc'))
for sx in (-1, 1):
    hd(B('defog_bus', M('defog', color=(.12, .07, .04)), rwp(sx * .60, 1.625, -.004), (.012, .55, .0025),
         rot=(-math.atan2(RW_Z0 - RW_Z1, RW_Y1 - RW_Y0), 0, 0), kind='vc'))
WS = [(-.942, .993, -1.32), (.942, .993, -1.32), (.879, 2.18, -.893), (-.879, 2.18, -.893)]
sweep('ws_gasket', BLACK, WS, circle(.016, 6), closed=True)
sweep('ws_chrome', CHROME, [(x * 1.018, y + (.012 if y > 2 else -.004), z - .004) for x, y, z in WS],
      circle(.007, 6), closed=True)
B('cowl', BLACK, (0, .982, -1.345), (1.86, .03, .06), bevel=.006)
for i in range(18):
    hd(B('cowl_slot', UNDER, (-.72 + i * .085, .998, -1.37), (.055, .004, .012), kind='vc'))


# roof: lofted solid
def roof_ring(z, n=16):
    e = 0.0
    if z < -.90:
        d = -.90 - z
        e = .06 - math.sqrt(max(.0036 - d * d, 0))
    if z > 1.42:
        d = z - 1.42
        e = .06 - math.sqrt(max(.0036 - d * d, 0))
    hw, yb, yt = .958 - e * .3, 2.15 + e * .5, 2.29 - e * .9
    th = np.linspace(0, pi / 2, 300)
    x = hw * np.cos(th) ** (2 / 3.2)
    y = yb + (yt - yb) * np.sin(th) ** (2 / 3.2)
    top = _resample(x, y, n)
    top[-1] = (0.0, top[-1][1])
    right = [(x_, y_, z) for x_, y_ in top]
    left = [(-x_, y_, z) for x_, y_ in reversed(top[:-1])]
    return [(0.0, yb, z)] + right + left


rz = [-.96 + .06 * (1 - math.cos(a)) for a in np.linspace(0, pi / 2, 5)] + list(np.arange(-.85, 1.42, .15)) + \
     [1.48 - .06 * (1 - math.cos(a)) for a in np.linspace(pi / 2, 0, 5)]
rz = sorted(set(round(z, 4) for z in rz))
roof = loft('roof', PAINT, [roof_ring(z) for z in rz])
set_smooth(roof, 35)
B('ws_header', PAINT, (0, 2.19, -.905), (1.78, .04, .06), bevel=.012)
B('rear_header', PAINT, (0, 2.185, 1.462), (1.70, .03, .05), bevel=.01)

# ------------------------------------------------------------------ front & rear
for s in (-1, 1):
    hc = Vector((s * .625, .60, -2.205))
    # deep chrome bezel with a lip, black inner ring
    lathe('head_bezel', CHROME, tuple(hc), (0, 0, -1),
          [(.092, -.03), (.108, -.02), (.118, -.004), (.121, .014), (.113, .03), (.099, .028), (.095, .02)], seg=32)
    # lens: bright inner zone, fluted outer ring (alternating flutes), chrome bulb shield in the centre
    lathe('head_lens', G_HEAD, tuple(hc), (0, 0, -1), [(.062, .033), (.036, .040), (0, .041)], seg=32, kind='glow')
    fl = []
    nfl = 16
    for k in range(nfl):
        a0, a1 = 2 * pi * k / nfl, 2 * pi * (k + 1) / nfl
        ring_v = []
        for a in np.linspace(a0, a1, 3):
            for r_, h_ in ((.062, .033), (.078, .030), (.095, .022)):
                ring_v.append(tuple(hc + Vector((math.cos(a) * r_, math.sin(a) * r_, -h_))))
        f = [(i * 3 + j, i * 3 + j + 1, (i + 1) * 3 + j + 1, (i + 1) * 3 + j) for i in range(2) for j in range(2)]
        mk('head_flute', G_HEAD if k % 2 else G_HEAD2, ring_v, f, kind='glow', recalc=False)
    lathe('head_shield', CHROME, tuple(hc + Vector((0, 0, -.041))), (0, 0, -1),
          [(.022, -.001), (.024, .004), (.018, .012), (0, .014)], seg=16)
    lathe('head_reflector_rim', CHROME, tuple(hc), (0, 0, -1), [(.0625, .0345), (.0645, .036), (.0605, .0345)], seg=32)
    # parking light / indicator under the headlamp: amber + clear halves, chrome rim
    B('indicator', AMBER, (s * .66, .465, -2.205), (.09, .045, .022), bevel=.008)
    B('park_lamp', LENS, (s * .575, .465, -2.205), (.07, .045, .022), bevel=.008)
    B('ind_rim', CHROME, (s * .625, .465, -2.198), (.178, .058, .016), bevel=.006, kind='vc')
    for k in range(4):
        hd(B('ind_rib', M('amber_rib', color=(.40, .16, .02)), (s * (.63 + k * .02), .465, -2.217), (.004, .04, .002), kind='vc'))

# grille: chrome surround, egg-crate of horizontal slats + vertical bars, black back
B('grille_back', BLACK, (0, .575, -2.197), (.80, .22, .02))
gr = []
for a in np.linspace(0, 2 * pi, 33)[:-1]:
    c, s_ = math.cos(a), math.sin(a)
    gr.append((.40 * np.sign(c) * abs(c) ** .25, .575 + .115 * np.sign(s_) * abs(s_) ** .25, -2.214))
sweep('grille_frame', CHROME, gr, circle(.013, 6), closed=True)
for i in range(7):
    B('grille_slat', CHROME, (0, .49 + i * .029, -2.212), (.78, .010, .012), kind='vc')
for k in range(11):
    x = -.35 + k * .07
    hd(B('grille_bar', CHROME_D, (x, .575, -2.209), (.006, .21, .014), kind='vc'))
B('grille_badge_bar', CHROME, (0, .575, -2.222), (.10, .038, .01), bevel=.006, kind='vc')


def bumper(zs, name):
    zz, zm = zs
    path = [(-.94, zz), (-.92, zz + (zm - zz) * .55), (-.84, zz + (zm - zz) * .88), (-.70, zm), (-.35, zm),
            (0, zm), (.35, zm), (.70, zm), (.84, zz + (zm - zz) * .88), (.92, zz + (zm - zz) * .55), (.94, zz)]
    if zm > 0:
        path = path[::-1]
    pts = [(x, .40, z) for x, z in densify(path, .08)]
    # C-section chrome blade with rolled edges
    prof = [(-.036, -.072), (-.02, -.08), (.012, -.076), (.03, -.05), (.036, 0), (.03, .05), (.012, .076),
            (-.02, .08), (-.036, .072), (-.03, 0)]
    sweep(name, CHROME, pts, prof[::-1], up=(0, 1, 0))
    sgn = -1 if zm < 0 else 1
    sweep(name + '_rub', RUBBER, [(x, .40, z + sgn * .034) for x, y, z in pts],
          [(a * .010, b * .018) for a, b in circle(1, 8)], up=(0, 1, 0))
    for x in (-.36, .36):   # overriders with rubber tips
        lathe(name + '_over', CHROME, (x, .37, zm + sgn * .035), (0, 1, 0),
              [(0, -.06), (.026, -.055), (.034, -.02), (.034, .09), (.028, .14), (.016, .165), (0, .17)], seg=14)
        hd(SPH(name + '_over_tip', RUBBER, (x, .50, zm + sgn * .062), (.03, .025, .012), seg=10, rings=6))
    for x in (-.55, .55):
        B(name + '_bracket', UNDER, (x, .40, (zm + (ZF if zm < 0 else ZR)) / 2), (.08, .06, abs(zm) - 2.18), kind='vc')
    # muddy underside lip
    sweep(name + '_mud', MUDC, [(x, .335, z) for x, y, z in pts[2:-2]], [(a * .02, b * .006) for a, b in circle(1, 6)],
          up=(0, 1, 0))


bumper((-2.02, -2.30), 'bumper_f')
bumper((2.02, 2.30), 'bumper_r')


def plate(c, flip):
    ob = B('plate', PLATE, c, (.46, .11, .008))
    me = ob.data
    uvl = me.uv_layers['UVMap'].data
    mw = ob.matrix_world
    for poly in me.polygons:
        for li in poly.loop_indices:
            co = mw @ me.vertices[me.loops[li].vertex_index].co
            u = (co.x - (c[0] - .23)) / .46
            uvl[li].uv = ((1 - u) if flip else u, (co.z - (c[1] - .055)) / .11)
    sg = 1 if c[2] > 0 else -1
    B('plate_rim', CHROME_D, (c[0], c[1], c[2] - sg * .004), (.475, .125, .006), kind='vc')
    for x in (-.19, .19):
        hd(lathe('plate_screw', CHROME, (c[0] + x, c[1] + .038, c[2] + sg * .004), (0, 0, sg),
                 [(0, 0), (.007, 0), (.006, .003), (0, .004)], seg=8))
    return ob


plate((0, .40, -2.343), True)
plate((0, .60, 2.198), False)
B('plate_lamp', CHROME, (0, .672, 2.205), (.12, .025, .03), bevel=.01, kind='vc')
B('boot_handle', CHROME, (0, .76, 2.2), (.18, .03, .03), bevel=.012, kind='vc', smooth=True)
hd(lathe('boot_key', CHROME, (0, .76, 2.218), (0, 0, 1), [(0, -.002), (.012, -.002), (.012, .004), (0, .006)], seg=12))
for s in (-1, 1):
    # tail lamp cluster: chrome bezel, ribbed red tail section, amber indicator, white reverse lamp
    B('tail_bezel', CHROME, (s * .63, .71, 2.196), (.31, .15, .02), bevel=.012, kind='vc')
    B('tail_lens', G_TAIL, (s * .675, .728, 2.206), (.17, .072, .016), bevel=.006)
    for k in range(6):
        hd(B('tail_rib', G_TAIL2, (s * (.605 + k * .028), .728, 2.215), (.010, .066, .003), kind='glow'))
    B('tail_reverse', LENS, (s * .675, .668, 2.206), (.17, .034, .016), bevel=.005)
    B('tail_amber', AMBER, (s * .525, .712, 2.206), (.055, .11, .016), bevel=.006)
    for k in range(3):
        hd(B('amber_rib', M('amber_rib', color=(.40, .16, .02)), (s * .525, .68 + k * .03, 2.215), (.05, .004, .002), kind='vc'))
    B('tail_div', CHROME, (s * .675, .69, 2.214), (.17, .005, .006), kind='vc')
    for zc, nm in ((-.93, 'mudflap_f'), (1.89, 'mudflap_r')):
        B(nm, RUBBER, (s * .895, .30, zc), (.20, .23, .012), bevel=.003, kind='vc')
        hd(B(nm + '_mud', MUDC, (s * .895, .245, zc + (.007 if zc > 0 else -.007)), (.20, .11, .003), kind='vc'))
ROD('exhaust', STEEL, (.52, .26, 1.85), (.52, .255, 2.31), .028, seg=12)
disc('exhaust_hole', BLACK, (.52, .255, 2.312), (0, 0, 1), .021, seg=12)

# door mirrors, aerial, fuel cap
for s in (-1, 1):
    p, n = side_pt(s, -1.11, .955)
    B('mirror_base', BLACK, (p.x + s * .005, .955, -1.11), (.02, .05, .09), bevel=.006, kind='vc')
    ROD('mirror_stalk', CHROME, (s * .96, .96, -1.11), (s * 1.06, 1.03, -1.095), .011)
    lathe('mirror_shell', CHROME, (s * 1.075, 1.045, -1.085), (0, 0, -1),
          [(.0, -.03), (.035, -.026), (.055, -.012), (.064, .004), (.062, .012)], seg=20)
    lathe('mirror_rim', BLACK, (s * 1.075, 1.045, -1.085), (0, 0, -1), [(.062, .012), (.063, .016), (.057, .016)], seg=20)
    disc('mirror_glass', G_MIRR, (s * 1.075, 1.045, -1.100), (0, 0, 1), .057, seg=20, kind='glow')
ROD('aerial', CHROME, (.80, top_y(.80, -1.75) - .01, -1.75), (.86, 1.95, -1.88), .003, seg=4)
SPH('aerial_tip', CHROME, (.86, 1.95, -1.88), .006, seg=6, rings=4)
lathe('aerial_base', CHROME, (.80, top_y(.80, -1.75), -1.75), (0, 1, 0), [(0, -.01), (.014, -.01), (.012, .01), (.005, .02), (0, .02)], seg=10)
xf = side_x(.80, 1.86)
lathe('fuel_cap', CHROME, (-(xf + .002), .80, 1.86), (-1, 0, 0),
      [(0, -.002), (.048, -.002), (.05, .004), (.044, .01), (0, .012)], seg=20)
hd(B('fuel_tab', CHROME_D, (-(xf + .016), .80, 1.86), (.008, .012, .05), kind='vc'))


# ------------------------------------------------------------------ wheels
def tyre(c, s):
    """tyre with sidewall, shoulder blocks and a staggered tread (radius modulated per segment)"""
    prof = [(.255, -.10), (.29, -.106), (.325, -.104), (.348, -.094), (.360, -.078), (.367, -.062),
            (.367, -.050), (.360, -.046), (.360, -.040), (.368, -.036), (.368, -.008), (.360, -.004), (.360, .004),
            (.368, .008), (.368, .036), (.360, .040), (.360, .046), (.367, .050), (.367, .062),
            (.360, .078), (.348, .094), (.325, .104), (.29, .106), (.255, .10)]
    ribs = {5: 0, 6: 0, 9: 1, 10: 1, 13: 2, 14: 2, 17: 3, 18: 3}

    def rmod(j, k):
        if j in ribs:
            g = ribs[j]
            if (k + (g % 2) * 2) % 4 == 0:
                return -.008
        return 0.0
    return lathe('tyre', TYRE, c, (s, 0, 0), prof, seg=64, rmod=rmod, sharp=35)


for s in (-1, 1):
    for zc in (-1.36, 1.43):
        c = (s * .895, .36, zc)
        ax = (s, 0, 0)
        tyre(c, s)
        lathe('rim', STEEL, c, ax, [(.262, .101), (.25, .092), (.22, .066), (.192, .06)], seg=32)
        # full wheel cover: rolled outer lip, stepped dish, raised centre cap
        lathe('hubcap', CHROME, c, ax, [(.198, .058), (.197, .074), (.185, .084), (.165, .086), (.150, .092),
                                        (.105, .094), (.088, .100), (.060, .104), (.05, .110), (.035, .114), (0, .115)], seg=32)
        # slots in the dish
        for k in range(10):
            a = 2 * pi * k / 10
            cy, cz = .36 + .128 * math.sin(a), zc + .128 * math.cos(a)
            hd(B('hub_slot', BLACK, (s * (.895 + .0935), cy, cz), (.004, .034, .014), rot=(a, 0, 0), kind='vc'))
        hd(lathe('hub_ring', CHROME_D, c, ax, [(.062, .1045), (.064, .1065), (.050, .1105)], seg=24))
        hd(ROD('valve', BLACK, (s * .97, .36 + .225, zc), (s * .99, .36 + .225, zc), .004, seg=6))
        lathe('rim_in', STEEL, c, ax, [(0, -.06), (.258, -.085)], seg=20, smooth=False)
        # mud caked on the lower tyre sidewall
        hd(lathe('tyre_mud', MUDC, (s * (.895 + .1035), .36, zc), ax, [(.30, 0), (.345, 0.0005)], seg=32, smooth=False,
                 rmod=lambda j, k: 0.0))
# drop the mud ring to the lower half only (remove faces above the hub)
for ob in [o for o in bpy.data.objects if o.name.startswith('tyre_mud')]:
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    kill = [f for f in bm.faces if (ob.matrix_world @ f.calc_center_median()).z > .30]
    bmesh.ops.delete(bm, geom=kill, context='FACES')
    bm.to_mesh(ob.data)
    bm.free()

# ------------------------------------------------------------------ interior: floor, tunnel, mats
B('floor', CARPET, (0, .476, .05), (1.80, .012, 2.86))
B('tunnel', CARPET, (0, .535, -.55), (.32, .13, 1.70), bevel=.05, smooth=True)
B('tunnel_r', CARPET, (0, .52, .75), (.28, .08, .9), bevel=.035, smooth=True)
B('foot_floor', CARPET, (0, .476, -1.40), (1.70, .012, .24))
B('toe_board', CARPET, (0, .60, -1.30), (1.70, .02, .30), rot=(-.75, 0, 0))
for s in (-1, 1):
    for nm, c, sz in (('mat_f', (s * .52, .487, -.95), (.52, .010, .62)), ('mat_r', (s * .46, .487, .45), (.60, .010, .58))):
        B(nm, DASH, c, sz, bevel=.004)
        for k in range(9):
            hd(B(nm + '_rib', DASH, (c[0], c[1] + .006, c[2] - sz[2] * .38 + k * sz[2] * .095), (sz[0] * .84, .004, .012), kind='vc'))
    B('kick', VINYL, (s * .80, .64, -1.11), (.22, .34, .38), bevel=.03, smooth=True)
    hd(lathe('kick_vent', PLAST, (s * .69, .62, -1.08), (-s, 0, 0), [(0, -.002), (.045, -.002), (.045, .004), (0, .004)], seg=16))
    B('wheelhouse_r', VINYL, (s * .845, .64, 1.29), (.12, .34, .62), bevel=.03, smooth=True)
    B('sill_scuff', CHROME_D, (s * .905, .50, .05), (.06, .01, 2.6), kind='vc')
for x in (.36, .52, .62):
    B('pedal', CHROME_D, (x, .60, -1.34), (.07, .09, .015), rot=(-.5, 0, 0), kind='vc')

# ------------------------------------------------------------------ dashboard
DP = [(-1.46, .70), (-1.46, .95), (-1.31, .975), (-1.10, .998), (-1.03, 1.005), (-.992, 1.0), (-.97, .985),
      (-.962, .962), (-.975, .92), (-.995, .86), (-1.03, .79), (-1.08, .74), (-1.20, .70)]
verts = [(-.902, y, z) for z, y in DP] + [(.902, y, z) for z, y in DP]
n = len(DP)
faces = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)] + [tuple(range(n)), tuple(range(n, 2 * n))]
dash = mk('dash', DASH, verts, faces, recalc=True)
bl.bevel(dash, .010, 3)
set_smooth(dash, 35)
FA = -.31                                   # fascia tilt (face looks to the rear and slightly up)


def FZ(y):
    return -.975 + (y - .92) * .31


def fascia(name, m, x, y, w, h, t, out=0.0, **kw):
    """box sitting on the fascia face: protrudes `out` toward the cabin"""
    return B(name, m, (x, y, FZ(y) + out - t / 2 + .003), (w, h, t), rot=(FA, 0, 0), **kw)


# defrost slots on the dash top
for s in (-1, 1):
    B('defrost', UNDER, (s * .42, .982, -1.25), (.34, .004, .03), rot=(.2, 0, 0), kind='vc')
    for k in range(6):
        hd(B('defrost_vane', PLAST, (s * (.27 + k * .06), .985, -1.25), (.004, .004, .028), rot=(.2, 0, 0), kind='vc'))
# wood veneer fascia band (passenger side + centre), chrome edge
fascia('dash_wood', WOOD, -.25, .915, 1.10, .085, .012, out=.006, bevel=.004)
fascia('dash_wood_r', WOOD, .80, .915, .20, .085, .012, out=.006, bevel=.004)
B('dash_chrome', CHROME, (0, .962, -.961), (1.78, .004, .006), kind='vc')
# glovebox lid in the wood band with shut line + lock
fascia('glovebox', WOOD, -.50, .91, .40, .075, .012, out=.010, bevel=.004)
for dy in (-.039, .039):
    hd(fascia('glove_gap', BLACK, -.50, .91 + dy, .405, .003, .004, out=.0175, kind='vc'))
lathe('glove_lock', CHROME, (-.50, .945, FZ(.945) + .016), (0, -math.sin(FA), math.cos(FA)),
      [(.0, 0), (.012, .0), (.012, .006), (.008, .009), (.0, .009)], seg=12)
# eyeball side vents
for s in (-1, 1):
    vc_ = (s * .80, .93, FZ(.93) + .006)
    lathe('vent', CHROME, vc_, (0, 0, 1), [(.034, -.012), (.036, .006), (.027, .009)], seg=16)
    lathe('vent_ball', PLAST, (vc_[0], vc_[1], vc_[2] - .006), (0, 0, 1), [(.027, -.004), (.029, .004), (.022, .012), (0, .016)], seg=14)
    for k in range(3):
        hd(B('vent_vane', BLACK, (vc_[0], vc_[1] - .012 + k * .012, vc_[2] + .011), (.04, .003, .006), kind='vc'))
# centre vents (two rectangles with louvres)
for s in (-1, 1):
    x = s * .105
    fascia('cvent_frame', CHROME_D, x, .925, .16, .058, .014, out=.010, bevel=.004, kind='vc')
    fascia('cvent_hole', BLACK, x, .925, .145, .046, .012, out=.0125, kind='vc')
    for k in range(4):
        hd(fascia('cvent_louvre', PLAST, x, .907 + k * .012, .14, .005, .01, out=.0165, kind='vc'))
    hd(fascia('cvent_tab', CHROME, x, .925, .012, .02, .008, out=.021, kind='vc'))

# centre console under the fascia: radio-cassette, heater sliders, ashtray, lighter
CY0, CY1 = .86, .56


def CZ(y):
    return -.995 - (.86 - y) * .30


cons_prof = [(CZ(CY0), CY0), (CZ(CY1), CY1), (CZ(CY1) - .25, CY1), (-1.10, CY0)]
cv = [(x, y, z) for x in (-.15, .15) for z, y in cons_prof]
cf = [(0, 1, 2, 3), (4, 7, 6, 5), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]
cons = mk('console', DASH, cv, cf, recalc=True)
bl.bevel(cons, .012, 2)
set_smooth(cons, 40)
CA = -math.atan(.30)


def cbox(name, m, x, y, w, h, t, out=0.0, **kw):
    return B(name, m, (x, y, CZ(y) + out - t / 2 + .003), (w, h, t), rot=(CA, 0, 0), **kw)


CN = (0, -math.sin(CA), math.cos(CA))
cbox('radio', PLAST, 0, .805, .205, .066, .02, out=.012, bevel=.004)
cbox('radio_face', CHROME_D, 0, .805, .19, .056, .006, out=.0145, kind='vc')
cbox('radio_slot', BLACK, -.02, .822, .11, .009, .006, out=.0165, kind='vc')     # cassette door slot
cbox('radio_dial', G_RADIO, -.02, .796, .10, .016, .004, out=.0175)
for k in range(5):
    hd(cbox('radio_btn', PLAST, -.06 + k * .02, .781, .014, .009, .008, out=.019, bevel=.002, kind='vc'))
for x in (-.083, .075):
    lathe('radio_knob', CHROME, (x, .805, CZ(.805) + .016), CN,
          [(.0, 0), (.013, .0), (.013, .010), (.010, .014), (.0, .015)], seg=12)
cbox('heater_panel', PLAST, 0, .725, .19, .055, .012, out=.008, bevel=.003, kind='vc')
for k in range(3):
    x = -.06 + k * .06
    hd(cbox('heater_slot', BLACK, x, .725, .006, .040, .004, out=.0105, kind='vc'))
    cbox('heater_lever', CREAM, x, .717 + k * .01, .018, .008, .012, out=.016, bevel=.002, kind='vc')
cbox('ashtray', CHROME_D, -.03, .655, .12, .035, .012, out=.006, bevel=.003, kind='vc')
lathe('lighter', CHROME, (.08, .655, CZ(.655) + .010), CN, [(.0, 0), (.011, 0), (.011, .006), (.0, .008)], seg=10)

# instrument binnacle (driver side): hooded pod, three chrome-cupped dials + two small gauges
BC = (.486, 1.025, -.995)
BR = -.22
B('binnacle', DASH, BC, (.46, .15, .10), rot=(BR, 0, 0), bevel=.03, smooth=True)
sweep('binnacle_brow', DASH, [TF(BC, BR, (x, .07 + .012 * math.cos(x / .24 * pi / 2), .045)) for x in np.linspace(-.24, .24, 11)],
      rrect(.05, .02, .008, 2), up=tuple(Rx(BR) @ Vector((0, 1, 0))))
B('binnacle_face', PLAST, TF(BC, BR, (0, -.004, .046)), (.42, .11, .006), rot=(BR, 0, 0), kind='vc')
nrm = tuple(Rx(BR) @ Vector((0, 0, 1)))
U, X = Rx(BR) @ Vector((0, 1, 0)), Vector((1, 0, 0))
for dx, dy, r, ang in ((-.11, 0, .056, -.6), (.11, 0, .056, .9), (0, .012, .030, .2), (-.185, -.02, .020, .5), (.185, -.02, .020, -.3)):
    c = TF(BC, BR, (dx, -.004 + dy, .046))
    disc('dial', G_DIAL, c, nrm, r, seg=24, kind='glow')
    lathe('dial_bezel', CHROME, TF(BC, BR, (dx, -.004 + dy, .045)), nrm,
          [(r + .001, -.002), (r + .008, .006), (r + .005, .013), (r - .001, .008)], seg=24)
    a = pi / 2 + ang
    p0 = Vector(TF(BC, BR, (dx, -.004 + dy, .0485)))
    tip = p0 + (X * math.cos(a) + U * math.sin(a)) * r * .82
    side = (X * -math.sin(a) + U * math.cos(a)) * .0025
    mk('needle', NEEDLE, [tuple(p0 - side), tuple(p0 + side), tuple(tip)], [(2, 1, 0)], kind='vc')
    hd(disc('needle_cap', BLACK, tuple(p0 + Vector(nrm) * .001), nrm, r * .12 + .002, seg=8))
    for k in range(11 if r > .04 else 5):
        nk = 11 if r > .04 else 5
        t = pi * 1.25 - k * (pi * 1.5 / (nk - 1))
        d = X * math.cos(t) + U * math.sin(t)
        q0, q1 = p0 + d * r * (.74 if k % 2 else .68), p0 + d * r * .9
        sd = (X * -math.sin(t) + U * math.cos(t)) * .0016
        hd(mk('tick', BLACK, [tuple(q0 - sd), tuple(q0 + sd), tuple(q1 + sd), tuple(q1 - sd)], [(3, 2, 1, 0)], kind='vc'))
for k in range(5):     # warning lamp row
    hd(disc('warn', G_WARN if k % 2 else G_RADIO, TF(BC, BR, (-.04 + k * .02, -.047, .0485)), nrm, .0045, seg=8, kind='glow'))
# switches left of the binnacle, ignition right of the column
for k in range(3):
    hd(fascia('switch', PLAST, .20 + k * .035, .93, .022, .03, .012, out=.012, bevel=.003, kind='vc'))

# things lying on the dash top: duster, cassette, a small brass idol with a marigold string
B('duster', CLOTH, (-.55, 1.004, -1.16), (.20, .022, .13), rot=(0, .35, 0), bevel=.009, kind='vc', smooth=True)
B('cassette', BLACK, (-.18, 1.009, -1.08), (.105, .014, .068), rot=(0, -.25, 0), kind='vc')
hd(B('cassette_label', CREAM, (-.18, 1.0165, -1.08), (.085, .002, .04), rot=(0, -.25, 0), kind='vc'))
IC = (-.02, 1.003, -1.13)
lathe('idol_base', BRASS, IC, (0, 1, 0), [(0, 0), (.032, 0), (.032, .008), (.026, .012), (.026, .018), (0, .018)], seg=16)
lathe('idol_body', BRASS, (IC[0], IC[1] + .018, IC[2]), (0, 1, 0),
      [(0, 0), (.022, 0), (.025, .015), (.02, .035), (.012, .048), (.016, .056), (.016, .068), (.008, .078), (0, .082)], seg=14)
SPH('idol_crown', BRASS, (IC[0], IC[1] + .103, IC[2]), (.008, .012, .008), seg=8, rings=5)
for k in range(14):
    a = 2 * pi * k / 14
    hd(SPH('idol_mari', MARI if k % 3 else MARI2, (IC[0] + .03 * math.cos(a), IC[1] + .012, IC[2] + .03 * math.sin(a)), .0065, seg=7, rings=4))

# ------------------------------------------------------------------ steering wheel + column (driver right)
SW = Vector((.486, 1.116, -.854))
SR = Rx(-.32)


def swp(lx, ly, lz):
    return tuple(SW + SR @ Vector((lx, ly, lz)))


SA = SR @ Vector((0, 0, 1))
rim = [swp(.183 * math.cos(a), .183 * math.sin(a), 0) for a in np.linspace(0, 2 * pi, 49)[:-1]]
sweep('wheel_rim', DASH, rim, rrect(.026, .032, .011, 2), closed=True)
# finger grips on the back of the rim
for a in np.linspace(0, 2 * pi, 29)[:-1]:
    if abs(math.sin(a)) < .3:
        continue
    hd(SPH('wheel_grip', DASH, swp(.183 * math.cos(a), .183 * math.sin(a), -.012), (.009, .009, .009), seg=6, rings=4))
# three flat spokes and a padded horn pad
for a in (0, pi, -pi / 2):
    p0, p1 = swp(.045 * math.cos(a), .045 * math.sin(a), .022), swp(.172 * math.cos(a), .172 * math.sin(a), 0)
    beam('wheel_spoke', PLAST, p0, p1, .034 if a != -pi / 2 else .05, .012, ref=tuple(SA), bevel=.004, kind='vc')
lathe('wheel_hub', PLAST, tuple(SW), tuple(SA), [(.0, -.03), (.045, -.03), (.052, .0), (.05, .02), (0, .024)], seg=16)
B('horn_pad', DASH, swp(0, -.005, .035), (.12, .095, .03), rot=(-.32, 0, 0), bevel=.012, smooth=True)
hd(B('horn_emblem', CHROME_D, swp(0, -.005, .051), (.04, .02, .003), rot=(-.32, 0, 0), kind='vc'))
ROD('column', PLAST, swp(0, 0, -.03), swp(0, 0, -.40), .035, seg=12)
B('column_shroud', PLAST, swp(0, -.01, -.11), (.11, .09, .14), rot=(-.32, 0, 0), bevel=.02, smooth=True)
for sx in (-1, 1):   # stalks: indicator right, wipers left
    ROD('stalk', PLAST, swp(sx * .05, -.01, -.09), swp(sx * .16, -.045, -.10), .006)
    SPH('stalk_tip', PLAST, swp(sx * .165, -.047, -.10), (.012, .012, .012), seg=8, rings=5)
# ignition key with a keyring
kp = swp(.07, -.06, -.14)
hd(B('ign_key', CHROME, kp, (.012, .034, .004), rot=(-.32, 0, 0), kind='vc'))
hd(sweep('keyring', CHROME, [(kp[0] + .02 * math.cos(a), kp[1] - .03 + .02 * math.sin(a), kp[2]) for a in np.linspace(0, 2 * pi, 13)[:-1]],
         circle(.0018, 4), closed=True))
hd(B('key_tag', REDT, (kp[0] + .005, kp[1] - .065, kp[2] + .002), (.025, .035, .004), bevel=.003, kind='vc'))
# gear lever with leather boot, handbrake between the seats
lathe('gear_boot', DASH, (.12, .60, -.64), (0, 1, 0), [(.0, -.002), (.07, 0), (.06, .02), (.04, .04), (.022, .07), (.014, .09), (0, .092)], seg=14,
      rmod=lambda j, k: (.004 if k % 2 else 0) if 1 <= j <= 4 else 0)
lathe('gear_ring', CHROME_D, (.12, .60, -.64), (0, 1, 0), [(.075, -.002), (.078, .006), (.068, .008)], seg=14)
ROD('gear_lever', CHROME, (.12, .67, -.645), (.11, .89, -.71), .008)
SPH('gear_knob', CREAM, (.11, .905, -.713), .026)
B('hb_base', DASH, (0, .615, -.08), (.12, .04, .26), bevel=.015, smooth=True)
beam('handbrake', PLAST, (0, .63, -.16), (0, .70, .10), .045, .03, bevel=.008, kind='vc')
hd(ROD('hb_button', CHROME, (0, .705, .10), (0, .71, .118), .007))

# ------------------------------------------------------------------ front seats (driver +X, Mum -X)
for s in (-1, 1):
    x = s * .49
    B('seat_base', DASH, (x, .54, -.30), (.50, .10, .50), bevel=.01)
    # cushion: four sewn flutes between raised side bolsters, front roll
    for k in range(4):
        B('seat_flute', SEAT, (x - .15 + k * .1, .645, -.29), (.10, .14, .50), bevel=.04, smooth=True)
    for sx in (-1, 1):
        B('seat_bolster', SEAT, (x + sx * .245, .655, -.30), (.075, .17, .56), bevel=.035, smooth=True)
        sweep('seat_pipe', TRIM, [(x + sx * .284, .74, -.575), (x + sx * .284, .745, -.30), (x + sx * .284, .74, -.025)], circle(.006, 6))
    B('seat_roll', SEAT, (x, .66, -.575), (.56, .10, .07), bevel=.03, smooth=True)
    C, R = (x, .955, .165), .13
    B('seat_back', SEAT, C, (.56, .60, .15), rot=(R, 0, 0), bevel=.05, smooth=True)
    # rear face of the back: stitched panel, piping, elastic-topped map pocket (with a folded newspaper)
    B('seat_backpanel', VINYL, TF(C, R, (0, -.02, .074)), (.50, .52, .012), rot=(R, 0, 0), bevel=.006)
    B('seat_pocket', VINYL, TF(C, R, (0, -.13, .086)), (.44, .26, .018), rot=(R, 0, 0), bevel=.007, smooth=True)
    B('pocket_lip', TRIM, TF(C, R, (0, .0, .092)), (.44, .022, .018), rot=(R, 0, 0), bevel=.007)
    if s < 0:
        hd(B('newspaper', PAPER, TF(C, R, (-.08, .03, .088)), (.22, .08, .008), rot=(R, 0, .05), bevel=.002, kind='vc'))
    else:
        hd(B('map_book', M('map', color=(.20, .28, .40)), TF(C, R, (.10, .015, .089)), (.16, .06, .01), rot=(R, 0, -.04), bevel=.002, kind='vc'))
    for sx in (-1, 1):
        sweep('piping', TRIM, [TF(C, R, (sx * .276, yy, .072)) for yy in (-.27, -.1, .1, .27)], circle(.0065, 6))
    sweep('piping', TRIM, [TF(C, R, (xx, .298, .072)) for xx in (-.25, -.08, .08, .25)], circle(.0065, 6))
    for k in range(4):
        hd(B('back_seam', SEAM, TF(C, R, (-.15 + k * .1, .0, -.076)), (.006, .5, .004), rot=(R, 0, 0), kind='vc'))
    # recline lever on the outer side
    hd(B('recline', PLAST, (x + s * .29, .66, -.08), (.02, .03, .12), bevel=.008, kind='vc'))
    for sx in (-1, 1):
        ROD('hr_post', CHROME, TF(C, R, (sx * .08, .27, 0)), TF(C, R, (sx * .08, .38, 0)), .0065, seg=8)
        hd(lathe('hr_guide', PLAST, TF(C, R, (sx * .08, .298, 0)), tuple(Rx(R) @ Vector((0, 1, 0))),
                 [(0, -.004), (.013, -.004), (.013, .006), (0, .008)], seg=8))
    # chrome grab rail across the top of the seat back (for the rear passengers)
    sweep('grab_rail', CHROME, [TF(C, R, (xx, yy, zz)) for xx, yy, zz in
                                ((-.22, .20, .076), (-.21, .245, .10), (-.17, .262, .108), (.17, .262, .108),
                                 (.21, .245, .10), (.22, .20, .076))], circle(.008, 8))
    B('headrest', SEAT, TF(C, R, (0, .44, 0)), (.27, .15, .10), rot=(R, 0, 0), bevel=.045, smooth=True)
    hd(sweep('hr_pipe', TRIM, [TF(C, R, (.135 * math.cos(a), .44 + .075 * math.sin(a), 0)) for a in np.linspace(0, 2 * pi, 21)[:-1]],
             circle(.005, 5), closed=True))
    B('seat_rail', CHROME_D, (x + s * .24, .495, -.30), (.02, .02, .52), kind='vc')
    B('seat_rail_i', CHROME_D, (x - s * .24, .495, -.30), (.02, .02, .52), kind='vc')

# ------------------------------------------------------------------ rear bench
B('rear_base', DASH, (0, .54, 1.20), (1.70, .12, .58))
RB = .12
for k in range(8):       # cushion flutes
    xk = -.735 + k * .21
    B('rear_flute', SEAT, (xk, .645, 1.17), (.21, .17, .58), bevel=.05, smooth=True)
B('rear_roll', SEAT, (0, .66, .88), (1.74, .11, .08), bevel=.035, smooth=True)
RC = (0, .975, 1.475)
for k in range(7):       # backrest: horizontal flutes in a bolstered frame
    B('rear_bflute', SEAT, TF(RC, RB, (0, -.21 + k * .07, -.005)), (1.48, .075, .14), rot=(RB, 0, 0), bevel=.03, smooth=True)
for sx in (-1, 1):
    B('rear_bbolster', SEAT, TF(RC, RB, (sx * .80, 0, 0)), (.14, .56, .16), rot=(RB, 0, 0), bevel=.05, smooth=True)
B('rear_btop', SEAT, TF(RC, RB, (0, .26, .005)), (1.74, .08, .16), rot=(RB, 0, 0), bevel=.035, smooth=True)
for sx in (-1, 1):
    hd(sweep('rear_pipe', TRIM, [TF(RC, RB, (sx * .735, yy, -.076)) for yy in (-.26, 0, .24)], circle(.006, 6)))
B('rear_shelf', CARPET, (0, 1.255, 1.575), (1.78, .02, .09))
B('rear_shelf_b', CARPET, (0, 1.262, 1.64), (1.78, .02, .12))
for sx in (-1, 1):
    hd(disc('shelf_spk', PLAST, (sx * .55, 1.274, 1.63), (0, 1, 0), .065, seg=18))
    hd(lathe('shelf_spk_rim', CHROME_D, (sx * .55, 1.272, 1.63), (0, 1, 0), [(.066, 0), (.07, .003), (.062, .004)], seg=18))
# tissue box + folded towel on the parcel shelf
hd(B('tissue_box', M('tissue', color=(.45, .14, .12)), (.25, 1.31, 1.60), (.24, .09, .12), rot=(0, .1, 0), bevel=.006, kind='vc'))
hd(B('tissue', CREAM, (.25, 1.36, 1.60), (.04, .03, .02), rot=(0, .3, .2), bevel=.008, kind='vc'))
hd(B('towel', M('towel', color=(.55, .50, .40)), (-.35, 1.285, 1.60), (.34, .04, .14), rot=(0, -.08, 0), bevel=.015, smooth=True, kind='vc'))
# rear seat belt buckles
for sx in (-1, 1):
    hd(B('buckle', PLAST, (sx * .12, .74, 1.02), (.03, .06, .02), rot=(-.3, 0, 0), bevel=.006, kind='vc'))
    hd(B('buckle_c', CHROME, (sx * .12, .775, 1.01), (.022, .012, .01), kind='vc'))

# ------------------------------------------------------------------ door cards and trims
DOORS = ((-1.25, .42), (.47, 1.585))
for s in (-1, 1):
    for di, (z0, z1) in enumerate(DOORS):
        zc, ln = (z0 + z1) / 2, z1 - z0
        bt = belt(zc)
        xi = s * .873       # inner face of the card
        B('door_card', VINYL, (s * .888, (.48 + bt - .05) / 2, zc), (.03, bt - .53, ln - .01), bevel=.01)
        # cloth insert panel framed by piping, carpet kick strip
        B('door_insert', SEAT, (xi - s * .002, .86, zc + .02), (.008, .18, ln - .16), bevel=.004)
        hd(sweep('door_pipe', TRIM, [(xi - s * .005, .86 + .09 * sy, zc + .02 + (ln - .16) / 2 * sx)
                                     for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))], circle(.005, 5), closed=True))
        B('door_carpet', CARPET, (xi - s * .001, .54, zc), (.006, .09, ln - .04))
        B('door_top', DASH, (s * .88, bt - .04, zc), (.05, .07, ln), bevel=.014, smooth=True)
        B('sill_pad', TRIM, (s * .93, bt - .003, zc), (.075, .022, ln + .02), bevel=.008)
        hd(B('win_felt', BLACK, (s * .925, bt + .006, zc), (.018, .008, ln), kind='vc'))
        B('door_kick', CHROME_D, (xi, .505, zc), (.006, .04, ln - .04), kind='vc')
        # armrest with a pull cup
        ar = (z0 + .14 + .19) if di == 0 else (z0 + .10 + .19)
        B('armrest', VINYL, (s * .835, .745, ar), (.075, .055, .40), bevel=.022, smooth=True)
        B('armrest_cup', BLACK, (s * .83, .775, ar + .07), (.04, .006, .09), bevel=.002, kind='vc')
        B('armrest_post', VINYL, (s * .855, .69, ar - .1), (.035, .07, .06), bevel=.01)
        if di == 1:
            hd(B('door_ashtray', CHROME_D, (s * .835, .773, ar - .11), (.05, .006, .07), bevel=.003, kind='vc'))
        B('pocket', VINYL, (s * .862, .60, zc + .05), (.025, .11, ln * .55), bevel=.008, smooth=True)
        if di == 0:
            hd(disc('door_spk', PLAST, (xi - s * .003, .62, z0 + .17), (-s, 0, 0), .06, seg=18))
            hd(lathe('door_spk_rim', CHROME_D, (xi - s * .002, .62, z0 + .17), (-s, 0, 0), [(.06, 0), (.065, .003), (.058, .004)], seg=18))
        # window winder crank
        wz = z0 + ln * .62
        lathe('winder_base', CHROME, (xi, .80, wz), (-s, 0, 0), [(.0, 0), (.024, 0), (.022, .012), (.012, .016), (0, .018)], seg=12)
        ROD('winder_arm', CHROME, (xi - s * .016, .80, wz), (xi - s * .022, .762, wz + .065), .006, seg=6)
        lathe('winder_knob', CREAM, (xi - s * .034, .762, wz + .065), (-s, 0, 0), [(.0, -.012), (.011, -.01), (.012, .02), (0, .026)], seg=10)
        # inner door lever in a chrome escutcheon cup
        B('lever_cup', CHROME_D, (xi - s * .002, .84, z0 + .15), (.008, .045, .12), bevel=.003, kind='vc')
        B('door_lever', CHROME, (xi - s * .010, .84, z0 + .15), (.01, .016, .09), bevel=.004, kind='vc')
        # lock pin at the sill
        ROD('lock_pin', CREAM, (s * .935, bt, z1 - .10), (s * .935, bt + .035, z1 - .10), .0055, seg=8)
        hd(lathe('lock_bush', CHROME, (s * .935, bt + .009, z1 - .10), (0, 1, 0), [(0, 0), (.011, 0), (.009, .003), (0, .003)], seg=10))
    # B pillar inner trim, seat belt (D-ring + webbing to the retractor), grab handle above rear door
    beam('b_trim', VINYL, (s * .915, BELT, .445), (s * .875, 2.12, .48), .13, .025)
    bx = s * .868
    lathe('belt_dring', PLAST, (bx, 1.86, .46), (-s, 0, 0), [(0, 0), (.022, 0), (.020, .01), (0, .012)], seg=10)
    beam('belt_web', BELT_M, (bx - s * .008, 1.85, .45), (s * .86, .62, .40), .046, .003, ref=(1, 0, 0), kind='vc')
    B('belt_retractor', PLAST, (s * .87, .58, .40), (.04, .10, .08), bevel=.01, kind='vc')
    hd(B('belt_tongue', CHROME, (s * .855, .70, .385), (.006, .05, .03), kind='vc'))
    for gz0, gz1 in ((.78, 1.02), (-.75, -.51)) if s < 0 else ((.78, 1.02),):
        sweep('grab', DASH, [(s * .86, 2.085, gz0), (s * .82, 2.02, gz0 + .02), (s * .815, 2.015, (gz0 + gz1) / 2),
                             (s * .82, 2.02, gz1 - .02), (s * .86, 2.085, gz1)], rrect(.024, .014, .006, 2))
        for gz in (gz0, gz1):
            hd(B('grab_cap', PLAST, (s * .865, 2.09, gz), (.025, .02, .03), bevel=.006, kind='vc'))
    hd(sweep('coat_hook', PLAST, [(s * .87, 2.06, 1.12), (s * .85, 2.03, 1.12), (s * .845, 2.0, 1.13)], circle(.006, 6)))
    beam('a_trim', VINYL, (s * .925, 1.02, -1.25), (s * .862, 2.12, -.90), .10, .02)
    # C pillar inner trim
    panel('c_trim', VINYL, [(s * .90, BELT_R + .02, 1.50), (s * .90, 1.0, 1.64), (s * .84, 2.12, 1.44), (s * .85, 2.12, 1.25)],
          .02 * -s, bevel=.006)

# ------------------------------------------------------------------ headliner with bows, visors, dome, mirror
nx, nz = 16, 48
hv, hf = [], []
bows = np.linspace(-.93, 1.43, 8)
for j in range(nz + 1):
    z = -.93 + 2.36 * j / nz
    dz = min(abs(z - b) for b in bows)
    puff = .007 * math.sin(min(dz / (2.36 / 7 / 2), 1) * pi / 2)
    for i in range(nx + 1):
        x = -.89 + 1.78 * i / nx
        hv.append((x, 2.14 - .05 * (abs(x) / .89) ** 4 - puff * (1 - (abs(x) / .89) ** 6), z))
for j in range(nz):
    for i in range(nx):
        a = j * (nx + 1) + i
        hf.append((a, a + 1, a + nx + 2, a + nx + 1))
set_smooth(mk('headliner', HEADL, hv, hf), 80)
for b in bows[1:-1]:
    hd(mk('headliner_bow', HSEAM, [(-.85, 2.1395 - .043, b - .003), (.85, 2.1395 - .043, b - .003), (.85, 2.1395 - .043, b + .003),
                                   (-.85, 2.1395 - .043, b + .003)], [(0, 1, 2, 3)], kind='vc'))
# the bow strips follow the curve: build them as ribbons instead
for ob in [o for o in bpy.data.objects if o.name.startswith('headliner_bow')]:
    bpy.data.objects.remove(ob)
for b in bows[1:-1]:
    pts = [(x, 2.1385 - .05 * (abs(x) / .89) ** 4, b) for x in np.linspace(-.86, .86, 17)]
    hd(surf_ribbon('headliner_bow', HSEAM, pts, [(0, -1, 0)] * len(pts), .006, lift=.0005))
B('header', HEADL, (0, 2.105, -.885), (1.80, .07, .07), rot=(-.35, 0, 0), bevel=.02, smooth=True)
for s in (-1, 1):
    B('roof_rail', TRIM, (s * .875, 2.10, .25), (.04, .05, 2.36), bevel=.012)
    VC = (s * .45, 2.075, -.79)
    B('visor', HEADL, VC, (.38, .022, .16), rot=(-.45, 0, 0), bevel=.010, smooth=True)
    hd(sweep('visor_pipe', HSEAM, [TF(VC, -.45, (.19 * sx, -.012, .08 * sz)) for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))],
             circle(.0035, 5), closed=True))
    ROD('visor_hinge', CHROME_D, (s * .25, 2.11, -.85), (s * .64, 2.11, -.85), .006, seg=6)
    hd(B('visor_clip', PLAST, (s * .22, 2.115, -.84), (.025, .02, .03), bevel=.005, kind='vc'))
    if s < 0:   # closed vanity-mirror cover
        hd(B('vanity_cover', PLAST, TF(VC, -.45, (0, -.0125, 0)), (.15, .003, .065), rot=(-.45, 0, 0), bevel=.001, kind='vc'))
B('dome', G_DOME, (0, 2.115, .62), (.16, .014, .075), bevel=.005)
B('dome_rim', PLAST, (0, 2.121, .62), (.19, .01, .095), bevel=.004, kind='vc')
hd(B('dome_switch', PLAST, (.085, 2.112, .62), (.015, .008, .025), kind='vc'))

# rear-view mirror + hanging charm and a marigold string
ROD('rv_stem', PLAST, (0, 2.10, -.90), (0, 1.775, -.975), .011)
hd(lathe('rv_mount', PLAST, (0, 2.10, -.90), (0, -1, 0), [(0, -.004), (.025, -.004), (.02, .01), (0, .012)], seg=10))
sweep('rv_body', PLAST, [(-.15 + .3 * t, 1.734, -.985) for t in np.linspace(0, 1, 9)], rrect(.085, .045, .02, 3), up=(0, 1, 0))
B('rv_glass', G_MIRR, (0, 1.734, -.9615), (.27, .062, .004))
hd(B('rv_tab', PLAST, (0, 1.69, -.99), (.03, .012, .02), bevel=.004, kind='vc'))
ax0 = (.105, 1.692, -.978)
sweep('charm_str', REDT, [ax0, (.102, 1.65, -.974), (.098, 1.605, -.971)], circle(.0016, 4))
for k in range(5):
    SPH('charm_bead', GOLDT if k % 2 else REDT, (.098 - k * .0007, 1.597 - k * .0125, -.971), .0062, seg=8, rings=5)
lathe('charm_disc', BRASS, (.095, 1.522, -.970), (0, 0, 1), [(0, -.003), (.022, -.003), (.022, .003), (0, .004)], seg=16)
SPH('charm_cap', GOLDT, (.094, 1.493, -.969), (.009, .011, .009), seg=8, rings=6)
lathe('tassel', REDT, (.093, 1.488, -.969), (-.04, -1, .0),
      [(0, 0), (.007, .004), (.011, .03), (.016, .07), (.019, .085), (0, .086)], seg=12, smooth=False)
for k in range(10):
    a = 2 * pi * k / 10
    ROD('tassel_thr', GOLDT if k % 3 == 0 else REDT, (.093 + .009 * math.cos(a), 1.47, -.969 + .009 * math.sin(a)),
        (.089 + .02 * math.cos(a), 1.398, -.969 + .02 * math.sin(a)), .0024, seg=4)
# small marigold string draped from the two ends of the mirror
for k in range(19):
    t = k / 18
    xg = -.135 + .2 * t
    yg = 1.70 - .085 * math.sin(t * pi) ** .8
    hd(SPH('rv_mari', MARI if k % 2 else MARI2, (xg, yg, -.974 - .006 * math.sin(t * pi)), .0105, seg=8, rings=5))

# ------------------------------------------------------------------ wiper (dyn)
PIV = Vector((-.64, 1.006, -1.305))
WR = Rx(.345)


def wl(lx, ly, lz):
    return tuple(PIV + WR @ Vector((lx, ly, lz)))


def wbox(x0, x1, y, z, h, d):
    return [wl(x, y + sy * h / 2, z + sz * d / 2) for x in (x0, x1) for sy, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))]


wv, wf = [], []


def addbox(v):
    o = len(wv)
    wv.extend(v)
    wf.extend([(o, o + 1, o + 2, o + 3), (o + 4, o + 7, o + 6, o + 5), (o, o + 4, o + 5, o + 1),
               (o + 1, o + 5, o + 6, o + 2), (o + 2, o + 6, o + 7, o + 3), (o + 3, o + 7, o + 4, o)])


addbox(wbox(-.015, .50, .010, -.034, .012, .007))      # arm
addbox(wbox(.13, .64, .028, -.026, .010, .010))        # blade holder
addbox(wbox(.14, .63, .028, -.016, .004, .010))        # rubber
addbox(wbox(-.02, .02, .0, -.025, .04, .03))           # spindle cap
for xx in (.20, .385, .57):                            # blade claws
    addbox(wbox(xx - .012, xx + .012, .022, -.03, .02, .012))
wip = mk('wiper', BLACK, wv, wf, recalc=True, kind='vc', dyn='wiper', pivot=tuple(PIV), orient=(.345, 0, 0))
lathe('wiper_spindle', CHROME_D, wl(0, 0, -.005), tuple(WR @ Vector((0, 0, -1))),
      [(0, -.004), (.016, -.004), (.016, .012), (0, .012)], seg=10)

# ------------------------------------------------------------------ glass: invisible to bake/shadow rays
for ob in bpy.data.objects:
    if ob.type == 'MESH' and ob.get('lm') == 'glass':
        ob.visible_shadow = False
        ob.visible_diffuse = False
        ob.visible_glossy = False
        ob.visible_transmission = False

# temporary ground for bake occlusion/bounce (excluded from export)
GROUND = M('ground_tmp', color=(.05, .05, .052))
GROUND.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = .25
gnd = B('ground_tmp', GROUND, (0, -.01, 0), (14, .02, 14), kind='glow', lm='tmpground')

# ------------------------------------------------------------------ lights
bl.sun(direction_to=(-3.5, 10, 2.5), color=(.60, .70, .92), strength=.42, angle=.25)
bl.point((.10, 1.03, -.95), color=(1, .70, .42), power=5.0, radius=.16, name='cab')
bl.area((.25, 1.07, -.94), (.6, .1), (.2, 1.5, .2), color=(1, .66, .36), power=3.0, name='dashglow')
bl.spot((0, 2.09, .62), (0, .5, .35), color=(1, .74, .46), power=7.0, angle=2.0, blend=.9, radius=.05, name='dome')


def tri_count():
    tot = light = 0
    for o in bpy.data.objects:
        if o.type != 'MESH' or o.name.startswith('ground_tmp'):
            continue
        t = sum(len(p.vertices) - 2 for p in o.data.polygons)
        tot += t
        if not o.get('hd_only'):
            light += t
    return tot, light


T_HD, T_LIGHT = tri_count()
print(f'[car] objects={len([o for o in bpy.data.objects if o.type == "MESH"])} tris HD={T_HD} LIGHT={T_LIGHT}', flush=True)

# ------------------------------------------------------------------ previews
PV = os.path.join(bl.HERE, 'out', 'previews')
os.makedirs(PV, exist_ok=True)
ONLY = os.environ.get('ONLY')
EYE = (-.055, 1.58, .78)
shots = [   # name, eye, look, lens, res, exposure (photo only), exterior fill lights
    ('hd_car_1', EYE, (-.055, 1.43, -3.0), 18, (540, 960), 1.0, False),          # back seat, forward
    ('hd_car_2', EYE, (-3.0, .55, .10), 18, (540, 960), 3.0, False),            # back seat, looking left
    ('hd_car_3', EYE, (3.0, .55, .10), 18, (540, 960), 3.0, False),             # back seat, looking right
    ('hd_car_4', (-3.0, 1.55, -4.0), (0, .80, -.25), 32, (960, 540), .8, True),  # exterior 3/4 front
    ('hd_car_5', (2.9, 1.55, 4.1), (0, .80, .30), 32, (960, 540), .8, True),     # exterior 3/4 rear
    ('hd_car_6', EYE, (-.055, 1.50, 4.0), 18, (960, 540), 3.0, False),           # back seat, looking back (rear screen)
]
if os.environ.get('NOPREVIEW') != '1':
    # in the game the side/rear glass is 40% see-through: mimic that for the photos only
    nt = G_GLASS.node_tree
    p = nt.nodes['Principled BSDF']
    out = nt.nodes['Material Output']
    tr = nt.nodes.new('ShaderNodeBsdfTransparent')
    mix = nt.nodes.new('ShaderNodeMixShader')
    mix.inputs[0].default_value = .6
    nt.links.new(p.outputs[0], mix.inputs[1])
    nt.links.new(tr.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs[0])
    # photo-only moonlight fill + rim for the exterior shots (removed before the bake)
    fills = [bl.area((-4.5, 5.0, -3.5), (4, 4), (0, .6, 0), color=(.55, .65, .85), power=900, name='pv_fill'),
             bl.area((4.0, 3.5, 5.5), (3, 3), (0, .8, 0), color=(.6, .7, .9), power=700, name='pv_rim')]
    for nm, eye, look, lens, res, expo, ext in shots:
        if ONLY and nm not in ONLY.split(','):
            continue
        for f in fills:
            f.hide_render = not ext
        sc.view_settings.exposure = math.log2(expo) if expo != 1.0 else 0.0
        bl.preview(os.path.join(PV, nm + '.png'), eye, look, lens=lens, res=res)
    sc.view_settings.exposure = 0.0
    for f in fills:
        bpy.data.objects.remove(f)
    nt.links.new(p.outputs[0], out.inputs[0])
    nt.nodes.remove(mix)
    nt.nodes.remove(tr)

if os.environ.get('NOBAKE') == '1':
    sys.exit(0)

# exclude the temporary ground from export
_orig_select = bl._select


def _sel(objs):
    objs = [o for o in objs if not o.name.startswith('glow_tmpground') and not o.name.startswith('ground_tmp')]
    _orig_select(objs)


bl._select = _sel
bl.bake_and_export('car', lm_size=2048, samples=160)
print(f'[car] tris HD={T_HD} LIGHT={T_LIGHT}', flush=True)
