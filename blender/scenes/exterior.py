"""Exterior: the Karanj Wadi farmhouse front + the walled yard and iron gate.

Zone: 'yard' (streams in with the road, out once the player is deep inside).
Contract nodes: door_front (pivot -.75,.08,.015), gate_l (pivot -1.02,0,8.12), gate_r (pivot 1.02,0,8.12).
"""
import sys, os, math
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import bl
import tex_exterior as TE
import textures as TX
import numpy as np
from PIL import Image, ImageDraw, ImageFont

R = np.random.default_rng(1938)
PI = math.pi


# ---------------------------------------------------------------- painted signs
def _font(size):
    for p in ('/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf', '/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf'):
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def _painted(w, h, bg, fg, lines, seed):
    im = Image.new('RGB', (w, h), bg)
    d = ImageDraw.Draw(im)
    d.rectangle([10, 10, w - 11, h - 11], outline=fg, width=6)
    y = h * .5 - sum(s for _, s in lines) * .55
    for text, size in lines:
        f = _font(size)
        tw = d.textlength(text, font=f)
        d.text(((w - tw) / 2, y), text, fill=fg, font=f)
        y += size * 1.15
    a = np.asarray(im).astype(np.float32) / 255
    grime = TX.fbm(max(w, h), seed, 2.6)[:h, :w]
    a = a * (.7 + .35 * grime[..., None])
    return np.clip(a, 0, 1)


TX.LIBRARY['sign_karanj'] = lambda: _painted(1024, 320, (60, 50, 34), (214, 186, 128), [('KARANJ  WADI', 118), ('EST. 1938', 52)], 3)
TX.LIBRARY['plaque16'] = lambda: _painted(256, 192, (92, 96, 82), (218, 210, 180), [('16', 120)], 4)


def rect_uv(ob, normal_axis='+z'):
    """Map the faces pointing along +z (game) of a sign box to the full 0..1 texture."""
    me = ob.data
    uvl = me.uv_layers['UVMap'].data
    xs = [v.co.x for v in me.vertices]
    zs = [v.co.z for v in me.vertices]
    x0, x1, z0, z1 = min(xs), max(xs), min(zs), max(zs)
    for p in me.polygons:
        for li in p.loop_indices:
            co = me.vertices[me.loops[li].vertex_index].co
            uvl[li].uv = ((co.x - x0) / (x1 - x0), (co.z - z0) / (z1 - z0))


# ---------------------------------------------------------------- materials
bl.reset(threads=int(os.environ.get('THREADS', '2')))
M = dict(
    lime=bl.material('ex_lime', 'plaster_lime', meters=2.6),
    damp=bl.material('ex_damp', 'plaster_damp', meters=2.2),
    later=bl.material('ex_laterite', 'laterite', meters=1.3),
    wood=bl.material('ex_wood', 'wood_dark', meters=1.4),
    door=bl.material('ex_door', 'wood_door', meters=1.1),
    roof=bl.material('ex_roof', 'roof', meters=1.5),
    roofr=bl.material('ex_roof_r', 'roof_r', meters=1.5),
    flag=bl.material('ex_flag', 'flagstones', meters=2.2),
    vflag=bl.material('ex_vflag', 'flagstones', meters=1.1),
    mud=bl.material('ex_mud', 'mud', meters=3.0),
    gravel=bl.material('ex_gravel', 'gravel', meters=1.4),
    louvre=bl.material('ex_louvre', 'louvre', meters=.55),
    iron=bl.material('ex_iron', 'iron', meters=.8, kind='vc'),
    ironlm=bl.material('ex_iron_lm', 'iron', meters=.8),
    brass=bl.material('ex_brass', color=(.55, .36, .14), kind='vc'),
    glass=bl.material('ex_glass', color=(.035, .045, .05)),
    glassclear=bl.material('ex_glass_clear', color=(.05, .065, .075)),
    void=bl.material('ex_void', color=(.01, .01, .012)),
    curtain=bl.material('ex_curtain', color=(.32, .12, .06), kind='vc'),
    winglow=bl.material('ex_winglow', emit=(1.0, .55, .24), strength=3.5),
    lampglow=bl.material('ex_lampglow', emit=(1.0, .62, .28), strength=12),
    sign=bl.material('ex_sign', 'sign_karanj', meters=1),
    plaque=bl.material('ex_plaque', 'plaque16', meters=1),
    cloth=bl.material('ex_cloth', 'cloth', meters=1, kind='vc', double=True),
    pot=bl.material('ex_pot', color=(.36, .17, .1), kind='vc'),
    leaf=bl.material('ex_leaf', color=(.08, .14, .06), kind='vc'),
    puddle=bl.material('ex_puddle', color=(.05, .07, .09), kind='puddle'),
)
grass_png = TE.grass_alpha(os.path.join(bl.TEX_DIR, 'grass_tuft.png'))
M['grass'] = bl.material('ex_grass', alpha_tex=grass_png, kind='vc', double=True)

_n = [0]


def nm(p):
    _n[0] += 1
    return f'{p}{_n[0]}'


def box(mat, c, s, lm='house', **kw):
    return bl.box(nm('b'), mat, c, s, lm=lm, **kw)


def lathe(mat, base, profile, seg=12, lm='house', **kw):
    verts, faces = [], []
    n = len(profile)
    for r_, y in profile:
        for i in range(seg):
            a = 2 * PI * i / seg
            verts.append((base[0] + r_ * math.cos(a), base[1] + y, base[2] + r_ * math.sin(a)))
    for j in range(n - 1):
        for i in range(seg):
            a, b = j * seg + i, j * seg + (i + 1) % seg
            faces.append((a, a + seg, b + seg, b))
    faces.append(tuple(range(seg)))
    faces.append(tuple(range((n - 1) * seg, n * seg))[::-1])
    ob = bl.mesh(nm('lathe'), mat, verts, faces, smooth=True, lm=lm, **kw)
    import bmesh
    bm = bmesh.new(); bm.from_mesh(ob.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(ob.data); bm.free()
    for p in ob.data.polygons:
        p.use_smooth = True
    return ob


def slab(mat, a, b, c, d, t, lm='house', **kw):
    """Quad slab through 4 game points (counter-clockwise seen from the top side), thickness t downward."""
    return bl.poly(nm('slab'), mat, [a, b, c, d], thickness=t, lm=lm, **kw)


def wall_holes(mat, x0, x1, y0, y1, zc, t, holes, lm='house', bevel=0.0):
    """Wall in the XY plane with rectangular openings holes=[(cx, cy, w, h)]."""
    edges = sorted(holes, key=lambda h: h[0])
    x = x0
    for cx, cy, w, h in edges:
        hx0, hx1 = cx - w / 2, cx + w / 2
        if hx0 > x + 1e-3:
            box(mat, ((x + hx0) / 2, (y0 + y1) / 2, zc), (hx0 - x, y1 - y0, t), lm=lm, bevel=bevel)
        hy0, hy1 = cy - h / 2, cy + h / 2
        if hy0 > y0 + 1e-3:
            box(mat, (cx, (y0 + hy0) / 2, zc), (w, hy0 - y0, t), lm=lm)
        if y1 > hy1 + 1e-3:
            box(mat, (cx, (hy1 + y1) / 2, zc), (w, y1 - hy1, t), lm=lm)
        x = hx1
    if x1 > x + 1e-3:
        box(mat, ((x + x1) / 2, (y0 + y1) / 2, zc), (x1 - x, y1 - y0, t), lm=lm, bevel=bevel)


# ---------------------------------------------------------------- house pieces
def window(cx, cy, z_face, w, h, lit=False, depth=.33, shutters=True, awning=True, clear=False):
    """Window set into an opening whose outer face is at z_face."""
    zf = z_face
    # deep plaster reveal is the wall itself; frame sits mid-depth
    fz = zf - depth * .45
    box(M['wood'], (cx, cy + h / 2 - .04, fz), (w, .08, .12))
    box(M['wood'], (cx, cy - h / 2 + .04, fz), (w, .08, .12))
    for s in (-1, 1):
        box(M['wood'], (cx + s * (w / 2 - .04), cy, fz), (.08, h, .12))
    box(M['wood'], (cx, cy, fz), (.06, h - .1, .1))
    # glass / glow behind
    gz = fz - .05
    if lit:
        # glow sits just outside the foyer's own glass (z=-.06) so it never pokes into the room
        # QA: single quad facing +z only; a glow *box* showed its lit back face inside the foyer
        gx0, gx1, gy0, gy1 = cx - (w - .1) / 2, cx + (w - .1) / 2, cy - (h - .1) / 2, cy + (h - .1) / 2
        bl.mesh(nm('wglow'), M['winglow'], [(gx0, gy0, -.02), (gx1, gy0, -.02), (gx1, gy1, -.02), (gx0, gy1, -.02)], [(0, 1, 2, 3)], lm='house')
        # half-drawn curtains silhouetted against the light
        # QA: outward-facing quads only (as boxes they showed as red slats from inside the foyer)
        for s in (-1, 1):
            for k in range(4):
                x_ = cx + s * (w / 2 - .09 - k * .07)
                z_ = -.0005 - .005 * (k % 2)
                bl.mesh(nm('cur'), M['curtain'], [(x_ - .0325, cy - (h - .14) / 2, z_), (x_ + .0325, cy - (h - .14) / 2, z_),
                        (x_ + .0325, cy + (h - .14) / 2, z_), (x_ - .0325, cy + (h - .14) / 2, z_)], [(0, 1, 2, 3)], lm='house')
    else:
        box(M['glassclear'] if clear else M['glass'], (cx, cy, gz), (w - .1, h - .1, .02))
        if not clear:
            box(M['void'], (cx, cy, gz - .12), (w - .1, h - .1, .02))
    # glazing bars
    for k in (1, 2):
        box(M['wood'], (cx, cy - h / 2 + h * k / 3, fz + .02), (w - .1, .035, .05))
    # iron security bars in front of the glass
    nb = max(3, int(w / .14))
    for k in range(nb):
        x = cx - w / 2 + .07 + (w - .14) * k / (nb - 1)
        bl.rod(nm('bar'), M['iron'], (x, cy - h / 2 + .03, fz + .09), (x, cy + h / 2 - .03, fz + .09), .011, seg=6, lm='house')
    # sill and drip moulding
    box(M['later'], (cx, cy - h / 2 - .06, zf + .05), (w + .3, .1, .3), bevel=.012)
    box(M['lime'], (cx, cy + h / 2 + .07, zf + .03), (w + .32, .12, .16), bevel=.01)
    # louvred shutters, swung open flat against the wall
    if shutters:
        for s in (-1, 1):
            sx = cx + s * (w / 2 + w / 4 + .06)
            box(M['wood'], (sx, cy, zf + .035), (w / 2 + .04, h + .04, .05))
            box(M['louvre'], (sx, cy, zf + .065), (w / 2 - .06, h - .08, .02))
            for hy in (cy - h * .35, cy + h * .35):
                bl.box(nm('hinge'), M['iron'], (cx + s * (w / 2 + .03), hy, zf + .04), (.08, .03, .03), lm='house')
    # small tiled sunshade (chajja)
    if awning:
        y = cy + h / 2 + .26
        slab(M['roof'], (cx - w / 2 - .28, y + .1, zf), (cx + w / 2 + .28, y + .1, zf),
             (cx + w / 2 + .28, y - .1, zf + .5), (cx - w / 2 - .28, y - .1, zf + .5), .05)
        for s in (-1, 1):
            bl.poly(nm('brk'), M['wood'], [(cx + s * (w / 2 + .18), y - .08, zf), (cx + s * (w / 2 + .18), y - .45, zf),
                                           (cx + s * (w / 2 + .18), y - .08, zf + .42)], thickness=.05, lm='house')


def lantern(x, y, z, sc=1.0, wall_z=None):
    """Wall-mounted iron hurricane lantern with glowing chimney."""
    g = []
    k = sc
    if wall_z is not None:
        bl.box(nm('lbr'), M['ironlm'], (x, y + .32 * k, (wall_z + z) / 2), (.03 * k, .03 * k, abs(z - wall_z)), lm='house')
        bl.box(nm('lbp'), M['ironlm'], (x, y + .32 * k, wall_z + .02), (.12 * k, .18 * k, .04), lm='house')
    bl.cyl(nm('lt'), M['iron'], (x, y - .17 * k, z), .1 * k, .05 * k, seg=10, lm='house')
    bl.cyl(nm('lt'), M['iron'], (x, y + .15 * k, z), .11 * k, .04 * k, seg=10, lm='house')
    bl.cyl(nm('lt'), M['iron'], (x, y + .22 * k, z), .11 * k, .12 * k, seg=10, r2=.03 * k, lm='house')
    bl.rod(nm('lt'), M['iron'], (x, y + .26 * k, z), (x, y + .34 * k, z), .012 * k, seg=6, lm='house')
    for a in range(4):
        ang = a * PI / 2 + PI / 4
        px, pz = x + math.cos(ang) * .085 * k, z + math.sin(ang) * .085 * k
        bl.rod(nm('lt'), M['iron'], (px, y - .15 * k, pz), (px, y + .14 * k, pz), .008 * k, seg=5, lm='house')
    bl.sphere(nm('lglass'), M['lampglow'], (x, y - .01 * k, z), (.07 * k, .12 * k, .07 * k), seg=12, rings=8, lm='house')


def turned_pillar(x, z, top):
    base = .1
    box(M['later'], (x, base + .14, z), (.42, .28, .42), bevel=.02)
    prof = [(.15, 0), (.15, .06), (.12, .08), (.12, .14), (.1, .18), (.105, .3), (.09, .9), (.085, 1.6), (.1, 1.66),
            (.12, 1.7), (.1, 1.76), (.085, 1.85), (.08, top - base - .55), (.1, top - base - .5), (.12, top - base - .46),
            (.12, top - base - .4)]
    lathe(M['wood'], (x, base + .28, z), prof, seg=12)
    box(M['wood'], (x, top - .07, z), (.3, .14, .3), bevel=.015)
    # carved brackets toward the beam
    for s in (-1, 1):
        pts = [(x, top - .08, z), (x + s * .5, top - .02, z), (x + s * .46, top - .1, z), (x + s * .1, top - .55, z), (x, top - .6, z)]
        bl.poly(nm('kani'), M['wood'], [(p[0], p[1], z - .04) for p in pts], thickness=.08, lm='house')


def build_house():
    # veranda floor, steps and plinth
    box(M['vflag'], (0, .05, 1.31), (11.5, .1, 2.72), bevel=.015)
    box(M['later'], (0, .04, 2.69), (11.6, .08, .06))
    box(M['flag'], (0, .025, 2.83), (4.4, .05, .26), bevel=.01)
    box(M['later'], (0, .012, 3.0), (4.6, .025, .2))

    # ground-floor front wall with door and two windows
    holes = [(0, 1.21, 1.5, 2.22), (-3.29, 1.61, 1.35, 1.53), (3.29, 1.61, 1.35, 1.53)]
    wall_holes(M['lime'], -5.6, 5.6, .1, 3.75, 0, .33, holes)
    # laterite dado band, interrupted by the door
    for s in (-1, 1):
        box(M['later'], (s * 3.2, .36, .19), (4.8, .52, .06))
    for s in (-1, 1):
        box(M['damp'], (s * 3.2, .9, .171), (4.78, .56, .02))
    # pilasters on the facade
    for x in (-5.45, -1.62, 1.62, 5.45):   # QA: inner pair moved from +-2.1 (the open shutters cut through them)
        box(M['lime'], (x, 1.95, .2), (.28, 3.7, .08), bevel=.01)
        box(M['later'], (x, .4, .23), (.34, .6, .12), bevel=.01)
    # doorway: carved frame, lintel and threshold
    box(M['wood'], (0, 2.39, .19), (1.92, .22, .12), bevel=.015)
    box(M['wood'], (0, 2.56, .2), (2.06, .1, .16), bevel=.01)
    for s in (-1, 1):
        box(M['wood'], (s * .86, 1.2, .19), (.2, 2.3, .12), bevel=.015)
        for k in range(5):
            box(M['wood'], (s * .86, .35 + k * .45, .26), (.12, .06, .03))
    box(M['later'], (0, .11, .12), (1.62, .06, .3))
    # sign board above the door
    sg = bl.box(nm('sign'), M['sign'], (.02, 2.95, .26), (1.3, .38, .04), lm='house')
    rect_uv(sg)
    box(M['wood'], (.02, 2.95, .235), (1.4, .48, .03), bevel=.008)

    window(-3.29, 1.61, .165, 1.35, 1.53, lit=True)
    window(3.29, 1.61, .165, 1.35, 1.53, lit=False, clear=True)

    # belt course between floors
    box(M['lime'], (0, 3.78, .12), (11.4, .1, .5), bevel=.01)
    box(M['later'], (0, 3.86, .14), (11.3, .08, .5))
    box(M['lime'], (0, 3.93, .1), (11.2, .06, .42))

    # upper floor: front wall with 4 windows, sides, back
    uholes = [(x, 4.6, .86, 1.13) for x in (-3.7, -1.23, 1.23, 3.7)]
    wall_holes(M['lime'], -5.47, 5.47, 3.65, 5.5, -.04, .3, uholes)
    for s in (-1, 1):
        box(M['lime'], (s * 5.32, 4.58, -1.6), (.3, 1.85, 3.3))
    box(M['lime'], (0, 4.58, -3.12), (10.9, 1.85, .3))
    for x in (-3.7, -1.23, 1.23, 3.7):
        window(x, 4.6, .11, .86, 1.13, lit=(x == 1.23), depth=.3, awning=False)
    # top cornice
    box(M['lime'], (0, 5.47, -1.55), (11.4, .12, 3.75), bevel=.01)
    box(M['later'], (0, 5.38, .22), (11.3, .08, .12))

    # upper roof: gable, ridge along Z
    ey, ry, h = 5.5, 7.5, 6.05
    zb, zf = -3.75, .78
    for s in (-1, 1):
        slab(M['roofr'], (s * h, ey, zb), (s * h, ey, zf), (0, ry, zf), (0, ry, zb), .08) if s < 0 else \
            slab(M['roofr'], (0, ry, zb), (0, ry, zf), (s * h, ey, zf), (s * h, ey, zb), .08)
        for zz in (zb, zf):
            bl.rod(nm('barge'), M['wood'], (s * (h + .02), ey - .06, zz), (0, ry + .02, zz), .05, seg=6, lm='house')
    bl.rod(nm('ridge'), M['roof'], (0, ry + .04, zb - .05), (0, ry + .04, zf + .05), .1, seg=8, lm='house')
    # gable end walls (front and back) + timber vent
    for zz, flip in ((.36, False), (-3.3, True)):
        pts = [(-5.4, 5.5, zz), (5.4, 5.5, zz), (0, 7.33, zz)]
        bl.poly(nm('gable'), M['lime'], pts if not flip else pts[::-1], thickness=.2, lm='house')
    box(M['void'], (0, 6.05, .38), (.62, .42, .04))
    for k in range(6):
        box(M['wood'], (0, 5.87 + k * .075, .42), (.66, .03, .05), rot=(-.5, 0, 0))
    box(M['wood'], (0, 6.05, .41), (.74, .5, .03))
    # half-timbered gable: tie beam, king post, struts
    box(M['wood'], (0, 5.62, .48), (10.6, .12, .08))
    box(M['wood'], (0, 6.5, .48), (.12, 1.7, .08))
    for s_ in (-1, 1):
        for k, (x0, x1) in enumerate(((.5, 2.6), (2.6, 4.6))):
            y0 = 5.62 + (5.4 - x0) / 5.4 * 1.83 * 0 
        bl.rod(nm('strut'), M['wood'], (s_ * .1, 5.68, .48), (s_ * 2.4, 6.55, .48), .045, seg=6, lm='house')
        bl.rod(nm('strut'), M['wood'], (s_ * 2.6, 5.68, .48), (s_ * 2.6, 6.45, .48), .045, seg=6, lm='house')
        bl.rod(nm('strut'), M['wood'], (s_ * 4.2, 5.68, .48), (s_ * 4.2, 5.95, .48), .045, seg=6, lm='house')
    bl.cyl(nm('finial'), M['wood'], (0, ry + .25, zf), .05, .4, seg=8, r2=.01, lm='house')
    # soffit planks under the eaves
    for s in (-1, 1):
        box(M['wood'], (s * 5.75, 5.43, -1.49), (.6, .04, 4.4))

    # ground-floor hip roof behind the upper storey
    gy, gry = 3.72, 5.2
    slab(M['roofr'], (-5.95, gy, -12.9), (-5.95, gy, .25), (0, gry, .25), (0, gry, -11.4), .07)
    slab(M['roofr'], (0, gry, -11.4), (0, gry, .25), (5.95, gy, .25), (5.95, gy, -12.9), .07)
    bl.poly(nm('hip'), M['roof'], [(-5.95, gy, -12.9), (0, gry, -11.4), (5.95, gy, -12.9)][::-1], thickness=.07, lm='house')
    # side and back walls of the ground floor (seen from the yard at angles)
    for s in (-1, 1):
        box(M['lime'], (s * 5.62, 1.9, -6.4), (.3, 3.7, 12.8))
        box(M['later'], (s * 5.78, .36, -6.4), (.06, .52, 12.8))
    box(M['lime'], (0, 1.9, -12.75), (11.5, 3.7, .3))

    # side wings with their own small gables
    for s in (-1, 1):
        cx = s * 6.9
        # QA: solid block behind + front wall with a real window opening (the window used to be buried in the block)
        box(M['damp'], (cx, 1.35, -1.41), (2.72, 2.7, 2.5))
        wall_holes(M['damp'], cx - 1.36, cx + 1.36, 0, 2.7, -.01, .3, [(cx, 1.45, .74, .91)])
        box(M['later'], (cx, .3, -1.26), (2.8, .6, 2.88), bevel=.01)
        wall_holes(M['damp'], cx - 1.36, cx + 1.36, .02, .03, .16, .01, [])  # (no-op placeholder)
        window(cx, 1.45, .14, .74, .91, lit=False, depth=.2, awning=True)
        ey2, ry2 = 2.7, 3.55
        slab(M['roofr'], (cx - 1.62, ey2, -2.85), (cx - 1.62, ey2, .5), (cx, ry2, .5), (cx, ry2, -2.85), .06)
        slab(M['roofr'], (cx, ry2, -2.85), (cx, ry2, .5), (cx + 1.62, ey2, .5), (cx + 1.62, ey2, -2.85), .06)
        bl.poly(nm('wg'), M['damp'], [(cx - 1.36, 2.7, .12), (cx + 1.36, 2.7, .12), (cx, 3.46, .12)], thickness=.12, lm='house')
        bl.rod(nm('wr'), M['roof'], (cx, ry2 + .03, -2.9), (cx, ry2 + .03, .55), .07, seg=6, lm='house')

    # veranda canopy: sloping tile roof, rafters, beam, carved fascia
    slab(M['roof'], (-5.95, 3.62, .2), (5.95, 3.62, .2), (5.95, 2.98, 3.0), (-5.95, 2.98, 3.0), .07)
    for k in range(25):
        x = -5.8 + k * 11.6 / 24
        bl.box(nm('raf'), M['wood'], (x, 3.14, 1.6), (.06, .1, 2.85), rot=(.226, 0, 0), lm='house')
    box(M['wood'], (0, 3.205, 1.6), (11.85, .02, 2.86), rot=(.226, 0, 0))
    box(M['wood'], (0, 2.93, 2.69), (11.75, .2, .18), bevel=.015)
    box(M['wood'], (0, 2.8, 2.73), (11.7, .06, .12))
    for k in range(58):
        x = -5.75 + k * 11.5 / 57
        bl.sphere(nm('scal'), M['wood'], (x, 2.86, 2.8), (.1, .07, .02), seg=8, rings=4, lm='house')
    for x in (-5.17, -2.63, 2.63, 5.17):
        turned_pillar(x, 2.38, 2.85)
    # wooden balustrade between the outer pillars
    for s in (-1, 1):
        x0, x1 = s * 2.85, s * 4.95
        box(M['wood'], ((x0 + x1) / 2, .88, 2.42), (abs(x1 - x0), .07, .12), bevel=.01)
        box(M['wood'], ((x0 + x1) / 2, .2, 2.42), (abs(x1 - x0), .06, .1))
        for k in range(13):
            x = x0 + (x1 - x0) * (k + .5) / 13
            lathe(M['wood'], (x, .23, 2.42), [(.03, 0), (.045, .1), (.03, .22), (.05, .38), (.03, .55), (.035, .62)], seg=8)

    # benches on the veranda
    for s in (-1, 1):
        x = s * 4.47
        box(M['wood'], (x, .55, .78), (1.3, .06, .46), bevel=.01)
        box(M['wood'], (x, .85, .58), (1.3, .3, .05), bevel=.008)
        for a in (-1, 1):
            for b in (-1, 1):
                if b < 0:   # QA: rear legs continue up as backrest posts
                    box(M['wood'], (x + a * .55, .55, .6), (.06, .9, .06))
                else:
                    box(M['wood'], (x + a * .55, .32, .78 + b * .18), (.06, .45, .06))
    # clay pots with plants at the pillar bases
    for x in (-5.17, -2.63, 2.63, 5.17):
        for side in (-.32,):
            px = x + (side if x < 0 else -side)
            lathe(M['pot'], (px, .1, 2.15), [(.08, 0), (.16, .12), (.17, .3), (.14, .36), (.16, .38)], seg=10, kind='vc')
            for k in range(7):
                a = k * 2.4
                bl.sphere(nm('lf'), M['leaf'], (px + math.cos(a) * .1, .55 + (k % 3) * .06, 2.15 + math.sin(a) * .1),
                          (.12, .05, .06), seg=6, rings=4, rot=(0, a, .6), lm='house')

    # lanterns, drainpipes, electric wiring
    lantern(-1.07, 2.24, .52, .95, wall_z=.17)
    lantern(4.2, 2.35, .5, .78, wall_z=.17)
    for s in (-1, 1):
        x = s * 5.62
        bl.rod(nm('pipe'), M['iron'], (x, .14, .3), (x, 3.55, .3), .045, seg=8, lm='house')
        bl.rod(nm('pipe'), M['iron'], (x, 3.55, .3), (x, 3.66, .7), .045, seg=8, lm='house')
        for y in (.5, 1.7, 2.9):
            bl.box(nm('clip'), M['iron'], (x, y, .25), (.12, .03, .08), lm='house')
    bl.rod(nm('wire'), M['void'], (5.4, 3.5, .2), (1.6, 3.5, .2), .006, seg=4, kind='vc', lm='house')
    bl.box(nm('meter'), M['wood'], (1.6, 3.2, .21), (.3, .4, .08), lm='house')


# ---------------------------------------------------------------- front door (moves)
def build_door():
    pv = (-.75, .08, .015)
    parts = []
    W, H = 1.5, 2.28
    D = dict(dyn='door_front', pivot=pv, lm='house')
    # QA: leaf spans y .145 (top of the threshold) .. 2.31 (under the lintel at 2.32) so it never cuts the sill/lintel while swinging
    parts.append(bl.box('door', M['door'], (0, (.145 + 2.31) / 2, .015), (W, 2.31 - .145, .08), **D))
    for cx in (-.375, .375):
        for cy, ph in ((.6, .72), (1.48, .82)):
            parts.append(bl.box(nm('dp'), M['wood'], (cx, .08 + cy, .065), (.56, ph, .03), bevel=.012, **D))
            parts.append(bl.box(nm('dp'), M['door'], (cx, .08 + cy, .085), (.44, ph - .14, .02), bevel=.01, **D))
    parts.append(bl.box(nm('dp'), M['wood'], (0, .08 + 2.08, .065), (W - .1, .16, .03), bevel=.01, **D))
    parts.append(bl.box(nm('dp'), M['wood'], (0, .08 + H / 2, .07), (.08, H - .1, .035), **D))
    # brass studs on the rails
    for cy in (.2, 1.04, 1.96):
        for k in range(7):
            x = -.66 + k * .22
            parts.append(bl.sphere(nm('stud'), M['brass'], (x, .08 + cy, .085), .022, seg=8, rings=5, **D))
    # iron strap hinges and ring knocker
    for cy in (.35, 1.95):
        parts.append(bl.box(nm('dh'), M['iron'], (-.55, .08 + cy, .068), (.42, .05, .012), **D))
    parts.append(bl.box(nm('kn'), M['iron'], (.0, 1.25, .085), (.1, .1, .02), **D))
    ring = bl.cyl(nm('ring'), M['brass'], (.0, 1.13, .1), .07, .015, seg=14, rot=(PI / 2, 0, 0), **D)
    parts.append(ring)
    parts.append(bl.box(nm('lk'), M['iron'], (.62, 1.1, .075), (.1, .26, .03), **D))
    door = bl.join(parts, 'door_front')
    door['dyn'] = 'door_front'
    return door


# ---------------------------------------------------------------- yard and gate
def railing(x0, x1, z, base, height, lm='yard'):
    n = int(abs(x1 - x0) / .14)
    bl.box(nm('rr'), M['iron'], ((x0 + x1) / 2, base + .1, z), (abs(x1 - x0), .035, .035), lm=lm)
    bl.box(nm('rr'), M['iron'], ((x0 + x1) / 2, base + height - .14, z), (abs(x1 - x0), .035, .035), lm=lm)
    for k in range(n + 1):
        x = x0 + (x1 - x0) * k / n
        bl.box(nm('rb'), M['iron'], (x, base + height / 2, z), (.022, height, .022), lm=lm)
        bl.cyl(nm('rt'), M['iron'], (x, base + height + .04, z), .022, .09, seg=4, r2=.0, lm=lm)
        if k % 2 == 0 and k < n:
            bl.sphere(nm('rs'), M['iron'], ((x + (x1 - x0) / n / 2), base + .3, z), (.05, .05, .012), seg=8, rings=4, lm=lm)


def gate_wing(sign):
    """sign=-1 left wing (hinge at x=-1.02, spans to the centre), +1 right wing."""
    name = 'gate_l' if sign < 0 else 'gate_r'
    hx = sign * 1.02
    pv = (hx, 0, 8.12)
    D = dict(dyn=name, pivot=pv, lm='yard', kind='vc')
    parts = []
    span = 1.0
    xs = lambda t: hx - sign * span * t
    parts.append(bl.box(nm('gs'), M['iron'], (xs(.02), .82, 8.12), (.05, 1.45, .05), **D))
    parts.append(bl.box(nm('gs'), M['iron'], (xs(.98), .76, 8.12), (.05, 1.33, .05), **D))
    for y in (.16, .62, 1.3):
        parts.append(bl.box(nm('gr'), M['iron'], (xs(.5), y, 8.12), (span, .04, .04), **D))
    # arched top rail rising toward the hinge post
    prev = None
    for k in range(13):
        t = k / 12
        y = 1.42 + .18 * math.sin((1 - t) * PI / 2)
        p = (xs(t), y, 8.12)
        if prev:
            parts.append(bl.rod(nm('ga'), M['iron'], prev, p, .018, seg=6, **D))
        prev = p
    for k in range(1, 9):
        t = k / 9
        top = 1.42 + .18 * math.sin((1 - t) * PI / 2)
        parts.append(bl.box(nm('gb'), M['iron'], (xs(t), .78, 8.12), (.02, 1.3, .02), **D))
        parts.append(bl.box(nm('gb'), M['iron'], (xs(t), top + .06, 8.12), (.02, .14, .02), **D))
        parts.append(bl.cyl(nm('gt'), M['iron'], (xs(t), top + .17, 8.12), .03, .1, seg=4, r2=0, **D))
    # scroll rings in the lower panel
    for k in range(4):
        t = (k + .5) / 4
        parts.append(bl.cyl(nm('gc'), M['iron'], (xs(t), .39, 8.12), .1, .018, seg=16, rot=(PI / 2, 0, 0), cap=False, **D))
        parts.append(bl.cyl(nm('gc'), M['iron'], (xs(t), .39, 8.12), .05, .018, seg=12, rot=(PI / 2, 0, 0), cap=False, **D))
    if sign < 0:
        parts.append(bl.box(nm('latch'), M['brass'], (xs(.95), 1.0, 8.18), (.14, .08, .08), **D))
        parts.append(bl.rod(nm('chain'), M['iron'], (xs(.97), 1.0, 8.16), (xs(1.05), .78, 8.16), .012, seg=5, **D))
    w = bl.join(parts, name)
    w['dyn'] = name
    return w


def build_yard():
    # ground of the compound: subdivided, slightly uneven, muddy
    def hgt(x, z):
        return .015 * math.sin(x * 1.7 + z * .6) + .01 * math.sin(z * 2.9)
    bl.grid('yard_ground', M['mud'], -9.4, 2.66, 9.4, 8.45, 30, 10, height=hgt, lm='yard')
    bl.grid('yard_side_l', M['mud'], -9.4, .3, -5.6, 2.66, 6, 4, height=hgt, lm='yard')
    bl.grid('yard_side_r', M['mud'], 5.6, .3, 9.4, 2.66, 6, 4, height=hgt, lm='yard')
    # flagstone path, gate to steps, with gravel borders
    zs = np.linspace(3.15, 7.9, 9)
    for i, z in enumerate(zs):
        for j, x in enumerate((-.55, .55)):
            jx, jz, jy = R.uniform(-.04, .04), R.uniform(-.03, .03), R.uniform(.0, .015)
            bl.box(nm('flag'), M['flag'], (x + jx, .025 + jy, z + jz), (1.02 - R.uniform(0, .08), .06, .5 - R.uniform(0, .05)),
                   rot=(0, R.uniform(-.04, .04), 0), bevel=.012, lm='yard')
    for s in (-1, 1):
        bl.box(nm('grav'), M['gravel'], (s * 1.35, .012, 5.5), (.55, .03, 5.0), lm='yard')
        for k in range(24):
            z = 3.1 + k * .2
            bl.box(nm('edge'), M['later'], (s * 1.08, .04, z), (.07, .08, .18), rot=(0, R.uniform(-.1, .1), 0), lm='yard')
    # puddles (runtime shader: sky reflection + rain ripples)
    for k in range(16):
        x = R.uniform(-8.5, 8.5)
        z = R.uniform(3.0, 7.9)
        if abs(x) < 1.9:
            continue
        rx, rz = R.uniform(.25, .9), R.uniform(.2, .6)
        pts = [(x + math.cos(a) * rx * (1 + .2 * math.sin(a * 3 + k)), .036, z + math.sin(a) * rz) for a in np.linspace(0, 2 * PI, 14)[:-1]]
        bl.poly(nm('pud'), M['puddle'], pts[::-1], thickness=.004, lm='yard')

    # front boundary wall with iron railing and pillars
    for s in (-1, 1):
        box(M['later'], (s * 5.21, .2, 8.12), (8.0, .4, .44), lm='yard', bevel=.015)
        box(M['lime'], (s * 5.21, .44, 8.12), (8.08, .08, .52), lm='yard', bevel=.01)
        railing(s * 1.72, s * 9.05, 8.12, .48, 1.02)   # QA: starts at the (moved) gate pillar face
        for k in (3.46, 6.4, 9.15):
            box(M['damp'], (s * k, .8, 8.12), (.34, 1.6, .44), lm='yard', bevel=.015)
            box(M['lime'], (s * k, 1.64, 8.12), (.44, .08, .54), lm='yard', bevel=.01)
            box(M['lime'], (s * k, 1.72, 8.12), (.3, .08, .4), lm='yard', bevel=.01)
        # side and back walls
        box(M['damp'], (s * 9.23, .36, 4.27), (.35, .72, 7.9), lm='yard', bevel=.015)
        box(M['lime'], (s * 9.23, .75, 4.27), (.43, .06, 7.98), lm='yard')
        box(M['damp'], (s * 7.48, .36, .42), (3.55, .72, .32), lm='yard', bevel=.015)
        box(M['lime'], (s * 7.48, .75, .42), (3.6, .06, .4), lm='yard')

    # gate pillars
    for s in (-1, 1):
        x = s * 1.40   # QA: was 1.24 - the hinge stile sat inside the pillar and the open wing cut through its base
        box(M['later'], (x, .3, 8.12), (.62, .6, .7), lm='yard', bevel=.02)
        box(M['lime'], (x, 1.2, 8.12), (.52, 1.2, .6), lm='yard', bevel=.015)
        box(M['damp'], (x, 1.2, 8.12), (.54, .3, .62), lm='yard')
        box(M['lime'], (x, 1.86, 8.12), (.66, .1, .74), lm='yard', bevel=.015)
        box(M['lime'], (x, 1.95, 8.12), (.54, .08, .62), lm='yard', bevel=.01)
        lathe(M['lime'], (x, 1.99, 8.12), [(.12, 0), (.14, .04), (.06, .1), (.13, .2), (.15, .28), (.1, .38), (.02, .44)], seg=12, lm='yard')
        for hy in (.35, 1.3):
            bl.cyl(nm('pin'), M['iron'], (s * .99, hy, 8.12), .025, .12, seg=6, lm='yard')
            bl.box(nm('strap'), M['iron'], (s * 1.07, hy, 8.12), (.16, .04, .03), lm='yard')
    pl = bl.box(nm('plaque'), M['plaque'], (-1.40, 1.29, 8.441), (.34, .25, .02), lm='yard')   # QA: flush on the pillar
    rect_uv(pl)

    gate_wing(-1)
    gate_wing(1)

    # tulsi vrindavan (sacred basil planter) in the yard, left of the path
    tx, tz = -4.3, 5.4
    box(M['lime'], (tx, .35, tz), (.8, .7, .8), lm='yard', bevel=.02)
    box(M['later'], (tx, .05, tz), (1.0, .1, 1.0), lm='yard', bevel=.01)
    box(M['lime'], (tx, .74, tz), (.9, .08, .9), lm='yard', bevel=.01)
    box(M['void'], (tx, .38, tz + .405), (.22, .26, .02), lm='yard')
    for k in range(11):
        a = k * 2.4
        bl.sphere(nm('tl'), M['leaf'], (tx + math.cos(a) * .12, .88 + (k % 4) * .07, tz + math.sin(a) * .12), (.1, .07, .08),
                  seg=6, rings=4, rot=(0, a, .5), lm='yard')
    bl.cyl(nm('diya'), M['pot'], (tx + .25, .79, tz + .3), .04, .03, seg=8, lm='yard')

    # clothes line with a forgotten white kurta and a dupatta (right side of yard)
    for x in (4.6, 8.3):
        bl.rod(nm('post'), M['wood'], (x, 0, 4.0), (x, 2.05, 4.0), .045, seg=8, lm='yard')
    pts = [(4.6 + 3.7 * t, 1.98 - .18 * math.sin(t * PI), 4.0) for t in np.linspace(0, 1, 9)]
    for a, b in zip(pts, pts[1:]):
        bl.rod(nm('rope'), M['void'], a, b, .006, seg=4, kind='vc', lm='yard')
    # kurta: body + sleeves, hanging limp and wet
    kx = 6.1
    ky = 1.98 - .18 * math.sin((kx - 4.6) / 3.7 * PI)
    verts, faces = [], []
    cols, rows = 7, 9
    for j in range(rows):
        for i in range(cols):
            u = i / (cols - 1) - .5
            v = j / (rows - 1)
            wid = .5 + .25 * (v < .25) * (1 - v / .25)
            x = kx + u * wid
            y = ky - .02 - v * 1.0
            z = 4.0 + .035 * math.sin(u * 9 + v * 4) + .05 * v * math.sin(v * 6)
            verts.append((x, y, z))
    for j in range(rows - 1):
        for i in range(cols - 1):
            a = j * cols + i
            faces.append((a, a + 1, a + cols + 1, a + cols))
    bl.mesh('kurta', M['cloth'], verts, faces, smooth=True, lm='yard', kind='vc')
    dx = 7.4
    dy = 1.98 - .18 * math.sin((dx - 4.6) / 3.7 * PI)
    verts = []
    for j in range(rows):
        for i in range(3):
            verts.append((dx + (i - 1) * .14, dy - j * .13, 4.0 + .04 * math.sin(j * 1.3 + i)))
    faces = [(j * 3 + i, j * 3 + i + 1, j * 3 + i + 4, j * 3 + i + 3) for j in range(rows - 1) for i in range(2)]
    duppatta = bl.material('ex_dupatta', color=(.42, .1, .07), kind='vc', double=True)
    bl.mesh('dupatta', duppatta, verts, faces, smooth=True, lm='yard', kind='vc')

    # grass tufts along the walls and house plinth (alpha cards, two crossed quads each)
    def tuft(x, z, s):
        for a in (0.3, 1.9):
            dx_, dz_ = math.cos(a) * .3 * s, math.sin(a) * .3 * s
            q = bl.mesh(nm('gt'), M['grass'], [(x - dx_, 0, z - dz_), (x + dx_, 0, z + dz_), (x + dx_, .55 * s, z + dz_), (x - dx_, .55 * s, z - dz_)],
                        [(0, 1, 2, 3)], lm='yard', kind='vc')
            me = q.data
            uvl = me.uv_layers['UVMap'].data
            for li, uv in zip(me.polygons[0].loop_indices, ((0, 0), (1, 0), (1, 1), (0, 1))):
                uvl[li].uv = uv
    for k in range(70):
        side = R.integers(0, 4)
        if side == 0:
            x, z = R.uniform(-9.0, 9.0), R.uniform(7.65, 7.85)
            if abs(x) < 1.7:
                continue
        elif side == 1:
            x, z = R.choice([-1, 1]) * R.uniform(8.75, 9.0), R.uniform(.8, 7.8)
        elif side == 2:
            x, z = R.uniform(-9, 9), R.uniform(2.75, 3.0)
            if abs(x) < 2.4:
                continue
        else:
            x, z = R.uniform(-8.8, 8.8), R.uniform(3.2, 7.6)
            if abs(x) < 1.8:
                continue
        tuft(x, z, R.uniform(.6, 1.3))


# ---------------------------------------------------------------- lights for the bake
def lights():
    bl.world((.022, .032, .046), 1.0)
    bl.sun((-6, 12, 8), (.6, .7, .92), .09, angle=.35)
    bl.point((-1.07, 2.22, .62), (1, .6, .28), 55, .05, 'door_lamp')
    bl.point((4.2, 2.33, .6), (1, .6, .28), 30, .05, 'side_lamp')
    bl.area((-3.29, 1.61, -.35), (1.2, 1.4), (-3.29, 1.4, 3), (1, .55, .25), 45, 'win_g')
    bl.area((1.23, 4.6, -.4), (.8, 1.0), (1.23, 4.3, 3), (1, .55, .25), 25, 'win_u')
    bl.point((-2.86, 3.3, 14.0), (1, .55, .25), 160, .1, 'street_lamp')
    bl.point((0, 2.4, -2.9), (1, .62, .3), 30, .1, 'foyer_spill')


if __name__ == '__main__':
    build_house()
    build_door()
    build_yard()
    lights()
    os.makedirs(os.path.join(bl.WORK, 'previews'), exist_ok=True)
    pv = os.path.join(bl.WORK, 'previews')
    if os.environ.get('PREVIEW', '1') == '1':
        bl.preview(os.path.join(pv, 'exterior_1.png'), (0.3, 1.62, 11.5), (0, 2.6, 0), lens=22)
        bl.preview(os.path.join(pv, 'exterior_2.png'), (2.2, 1.62, 4.2), (-.6, 2.0, 0), lens=22)
    if os.environ.get('BAKE', '1') == '1':
        LMS = int(os.environ.get('LM_SIZE', '2048'))
        bl.bake_and_export('exterior', lm_size={'house': LMS, 'yard': LMS}, samples=int(os.environ.get('SAMPLES', '0')) or None)
