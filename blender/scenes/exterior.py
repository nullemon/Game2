"""Exterior (HD pass): the Karanj Wadi farmhouse front + the walled yard and iron gate.

Zone: 'yard' (streams in with the road, out once the player is deep inside).
Contract nodes: door_front (pivot -.75,.08,.015), gate_l (pivot -1.02,0,8.12), gate_r (pivot 1.02,0,8.12).

HD rebuild: photo-scanned PBR materials (blender/pbr.py) + real geometric detail (profiled cornices,
window joinery, louvred shutters, carved brackets, stepped Mangalore tile rows, scalloped fascia,
chipped plaster, worn steps, scrolled iron gate, tulsi vrindavan, wiring, rain spouts).
Purely decorative extra meshes carry ob['hd_only']=True (dropped from the LIGHT glb).
Layout, collision-relevant positions and all earlier QA fixes (BUG_REPORT 11-13, 36-37, 53-60, 65) are kept.

    QUICK=1 PREVIEW=1 BAKE=0 python scenes/exterior.py     # fast previews
    SHOTS=gate,door python scenes/exterior.py              # choose previews
    python scenes/exterior.py                              # final: previews + 2048 bake + HD/LIGHT export
"""
import sys, os, math
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import bl
import hdkit as K
import tex_exterior as TE
import textures as TX
import numpy as np
from PIL import Image, ImageDraw, ImageFont

R = np.random.default_rng(1938)
PI = math.pi


# ---------------------------------------------------------------- painted signs (numpy, kept)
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


def rect_uv(ob):
    """Map a sign box (front faces +z) to the full 0..1 texture."""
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
P = lambda name, key, **kw: bl.material(name, pbr=key, **kw)
M = dict(
    # 12 photo-scanned PBR materials (1k albedo/normal/roughness in the HD glb)
    lime=P('ex_lime', 'lime_plaster_wall', tint=(.86, .85, .78), meters=2.4),
    damp=P('ex_damp', 'plaster_damp', tint=(.6, .6, .52), meters=1.5),
    later=P('ex_laterite', 'laterite_stone', tint=(.62, .47, .42), meters=1.5),
    roof=P('ex_roof', 'clay_roof_tiles', tint=(.68, .54, .47), meters=2.4),
    teak=P('ex_teak', 'teak_wood_old', tint=(.6, .46, .34), meters=1.6),
    green=P('ex_green', 'wood_painted_green', tint=(.6, .7, .64), meters=1.2),
    dark=P('ex_darkwood', 'mirror_frame_wood', tint=(.78, .66, .56), meters=1.1),
    kota=P('ex_kota', 'kota_stone_floor', tint=(.9, .9, .88), meters=2.0),
    iron=P('ex_iron', 'rusty_iron', tint=(.3, .26, .24), meters=1.2, kind='vc'),
    ground=P('ex_ground', 'mud_puddles_ground', tint=(.85, .8, .76), meters=2.6),
    gravel=P('ex_gravel', 'gravel', tint=(.72, .66, .62), meters=1.4),
    tracks=P('ex_tracks', 'mud_tracks', tint=(.7, .64, .6), meters=2.4),
    # flat / numpy / glow
    brass=bl.material('ex_brass', color=(.3, .19, .07), kind='vc'),
    glass=bl.material('ex_glass', color=(.035, .045, .05)),
    glassclear=bl.material('ex_glass_clear', color=(.05, .065, .075)),
    void=bl.material('ex_void', color=(.012, .011, .01)),
    soot=bl.material('ex_soot', color=(.03, .025, .02)),
    curtain=bl.material('ex_curtain', color=(.32, .12, .06), kind='vc'),
    winglow=bl.material('ex_winglow', emit=(1.0, .55, .24), strength=3.5),
    lampglow=bl.material('ex_lampglow', emit=(1.0, .62, .28), strength=12),
    water=bl.material('ex_water', emit=(.55, .62, .7), strength=.12),
    sign=bl.material('ex_sign', 'sign_karanj', meters=1),
    plaque=bl.material('ex_plaque', 'plaque16', meters=1),
    cloth=bl.material('ex_cloth', 'cloth', meters=1, kind='vc', double=True),
    pot=bl.material('ex_pot', color=(.4, .19, .1), kind='vc'),
    soil=bl.material('ex_soil', color=(.07, .05, .04), kind='vc'),
    leaf=bl.material('ex_leaf', color=(.07, .13, .055), kind='vc', double=True),
    porcelain=bl.material('ex_porcelain', color=(.62, .6, .55), kind='vc'),
    wire=bl.material('ex_wire', color=(.015, .015, .015), kind='vc'),
    mat=bl.material('ex_coir', color=(.05, .035, .022)),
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


def hdbox(mat, c, s, lm='house', **kw):
    return K.hd(box(mat, c, s, lm=lm, **kw))


def lathe(mat, base, profile, seg=12, lm='house', **kw):
    return K.lathe(nm('lathe'), mat, base, profile, seg=seg, lm=lm, **kw)


def sweep(mat, path, profile, lm='house', **kw):
    return K.sweep(nm('sw'), mat, path, profile, lm=lm, **kw)


def tube(mat, pts, r, seg=6, lm='house', **kw):
    return K.tube(nm('tb'), mat, pts, r, seg=seg, lm=lm, **kw)


def wall_holes(mat, x0, x1, y0, y1, zc, t, holes, lm='house', bevel=0.0):
    """Wall in the XY plane with rectangular openings holes=[(cx, cy, w, h)]."""
    x = x0
    for cx, cy, w, h in sorted(holes, key=lambda h: h[0]):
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


def skin(mat, x0, x1, bottom, top, z_face, thick=.016, seed=0, n=None, lm='house', normal=(0, 0, 1)):
    """Plaster/render skin on a wall facing `normal` (+z: x0..x1 along x; +-x: x0..x1 are z values).
    bottom/top: functions u -> v (ragged edges)."""
    n = n or max(6, int(abs(x1 - x0) / .14))
    lo = [(u, bottom(u)) for u in np.linspace(x0, x1, n)]
    hi = [(u, top(u)) for u in np.linspace(x1, x0, n)]
    pts = [(float(u), float(v)) for u, v in lo + hi]
    nx, ny, nz = normal
    if nz > .5:
        return K.outline(nm('skin'), mat, pts, (0, 0, z_face), (1, 0, 0), (0, 0, 1), thick, lm=lm, back=False)
    if nx > .5:   # facing +x: u runs along -z
        return K.outline(nm('skin'), mat, [(-u, v) for u, v in pts], (z_face, 0, 0), (0, 0, -1), (1, 0, 0), thick, lm=lm, back=False)
    return K.outline(nm('skin'), mat, pts, (z_face, 0, 0), (0, 0, 1), (-1, 0, 0), thick, lm=lm, back=False)


def noisy(base, amp, seed, freq=7.0, bites=.0):
    """ragged edge function u -> base(u) + smooth noise (+ occasional bites downward/upward)"""
    r = np.random.default_rng(abs(int(seed)) * 7 + (1 if seed < 0 else 0))
    ph = r.uniform(0, 2 * PI, 4)
    fr = freq * r.uniform(.8, 1.25, 4)
    bx = r.uniform(-12, 12, 6)
    bw = r.uniform(.05, .16, 6)

    def f(u):
        v = (math.sin(u * fr[0] + ph[0]) * .5 + math.sin(u * fr[1] * 2.3 + ph[1]) * .3 + math.sin(u * fr[2] * 5.1 + ph[2]) * .2)
        b = sum(math.exp(-((u - c) / w) ** 2) for c, w in zip(bx, bw))
        return (base(u) if callable(base) else base) + amp * v + bites * b
    return f


# ---------------------------------------------------------------- profiles (p outward, q up)
ARCH = [(0, 0), (.09, 0), (.09, .014), (.078, .022), (.055, .026), (.045, .034), (0, .036)]
HOOD = [(0, 0), (.04, 0), (.05, .02), (.075, .035), (.1, .07), (.105, .1), (0, .115)]
SILL = [(0, -.1), (.16, -.1), (.17, -.09), (.17, -.055), (.15, -.04), (0, 0)]
CAP = [(0, 0), (.02, 0), (.03, .02), (.03, .045), (.05, .065), (.06, .095), (.065, .12), (0, .13)]


def bracket(mat, x, y_top, z_wall, L, H, thick=.06, slope=0.0, axis='z', sign=1, lm='house', **kw):
    """Carved wooden bracket (kani). axis 'z': arm projects from a wall at z_wall toward +z
    (plane x=const); axis 'x': arm projects along x*sign from a post at x (plane z=z_wall)."""
    pts = [(u, v - slope * u) for u, v in K.bracket_points(L, H)]
    if axis == 'z':
        return K.outline(nm('kani'), mat, pts, (x, y_top, z_wall), (0, 0, 1), (-1, 0, 0), thick, center=True, lm=lm, **kw)
    n = (0, 0, 1) if sign > 0 else (0, 0, -1)
    return K.outline(nm('kani'), mat, pts, (x, y_top, z_wall), (sign, 0, 0), n, thick, center=True, lm=lm, **kw)


# ---------------------------------------------------------------- house pieces
def window(cx, cy, zf, w, h, lit=False, depth=.33, shutters=True, awning=True, clear=False):
    """Window set into an opening whose outer face is at zf."""
    x0, x1, y0, y1 = cx - w / 2, cx + w / 2, cy - h / 2, cy + h / 2
    fine = zf > .15          # only the ground-floor front windows are seen up close
    bv = (lambda b: b) if fine else (lambda b: 0.0)
    # plaster architrave (U on the sill), hood moulding, laterite sill
    sweep(M['lime'], [(x1, y0, zf), (x1, y1, zf), (x0, y1, zf), (x0, y0, zf)], ARCH, W=(0, 0, 1))
    sweep(M['lime'], [(x0 - .14, y1 + .09, zf), (x1 + .14, y1 + .09, zf)], HOOD)
    sweep(M['later'], [(x0 - .15, y0, zf), (x1 + .15, y0, zf)], SILL)
    # frame (sits mid-depth in the reveal)
    fz = zf - depth * .45
    box(M['teak'], (cx, y1 - .04, fz), (w, .08, .12), bevel=bv(.008))
    box(M['teak'], (cx, y0 + .04, fz), (w, .08, .12), bevel=bv(.008))
    for s in (-1, 1):
        box(M['teak'], (cx + s * (w / 2 - .04), cy, fz), (.08, h, .12), bevel=bv(.008))
    # two casement sashes with glazing bars
    sz = fz + .005
    lw = w / 2 - .08 - .02
    lh = h - .16
    box(M['teak'], (cx, cy, sz), (.04, lh, .045), bevel=bv(.006))
    for s in (-1, 1):
        lcx = cx + s * (.02 + lw / 2)
        for xx in (lcx - lw / 2 + .022, lcx + lw / 2 - .022):
            box(M['teak'], (xx, cy, sz), (.044, lh, .04), bevel=bv(.005))
        for yy, hh in ((cy - lh / 2 + .03, .06), (cy + lh / 2 - .025, .05)):
            box(M['teak'], (lcx, yy, sz), (lw, hh, .04), bevel=bv(.005))
        box(M['teak'], (lcx, cy, sz + .004), (.02, lh - .08, .025))
        for k in (1, 2):
            box(M['teak'], (lcx, cy - lh / 2 + .055 + (lh - .1) * k / 3, sz + .004), (lw - .06, .02, .025))
    if lit:
        # QA #11/#59: glow is ONE quad facing +z just outside the foyer glass (z=-.02); curtains are
        # outward-facing quads only
        gx0, gx1, gy0, gy1 = cx - (w - .1) / 2, cx + (w - .1) / 2, cy - (h - .1) / 2, cy + (h - .1) / 2
        bl.mesh(nm('wglow'), M['winglow'], [(gx0, gy0, -.02), (gx1, gy0, -.02), (gx1, gy1, -.02), (gx0, gy1, -.02)], [(0, 1, 2, 3)], lm='house')
        for s in (-1, 1):
            for k in range(4):
                x_ = cx + s * (w / 2 - .09 - k * .07)
                z_ = -.0005 - .005 * (k % 2)
                bl.mesh(nm('cur'), M['curtain'], [(x_ - .0325, cy - (h - .14) / 2, z_), (x_ + .0325, cy - (h - .14) / 2, z_),
                        (x_ + .0325, cy + (h - .14) / 2, z_), (x_ - .0325, cy + (h - .14) / 2, z_)], [(0, 1, 2, 3)], lm='house')
    else:
        # QA #12: the clear window has no black backing box (see-through glass)
        box(M['glassclear'] if clear else M['glass'], (cx, cy, sz - .022), (w - .1, h - .1, .006))
        if not clear:
            box(M['void'], (cx, cy, sz - .14), (w - .1, h - .1, .02))
    # iron security bars in front of the glass
    nb = max(3, int(w / .14))
    for k in range(nb):
        x = cx - w / 2 + .07 + (w - .14) * k / (nb - 1)
        bl.rod(nm('bar'), M['iron'], (x, y0 + .03, fz + .085), (x, y1 - .03, fz + .085), .011, seg=6, lm='house')
    for yy in (y0 + h * .3, y0 + h * .7):
        box(M['iron'], (cx, yy, fz + .085), (w - .1, .03, .008), kind='vc')
    # louvred shutters, swung open flat against the wall (QA #54: clear of the pilasters)
    if shutters:
        sw, sh = w / 2 + .04, h + .04
        zb = zf + .04
        for s in (-1, 1):
            sx = cx + s * (w / 2 + .04 + sw / 2)
            box(M['green'], (sx, cy, zb + .008), (sw - .05, sh - .05, .012))
            for xx in (sx - sw / 2 + .03, sx + sw / 2 - .03):
                box(M['green'], (xx, cy, zb + .02), (.06, sh, .04), bevel=bv(.006))
            for yy, hh in ((cy - sh / 2 + .045, .09), (cy + sh / 2 - .04, .08), (cy, .07)):
                box(M['green'], (sx, yy, zb + .02), (sw - .11, hh, .038), bevel=bv(.005))
            for ya, yb in ((cy - sh / 2 + .09, cy - .035), (cy + .035, cy + sh / 2 - .08)):
                ns = max(2, int((yb - ya) / .042))
                for k in range(ns):
                    yy = ya + (yb - ya) * (k + .5) / ns
                    K.hd(bl.box(nm('sl'), M['green'], (sx, yy, zb + .022), (sw - .115, .048, .007), rot=(-.7, 0, 0), lm='house', kind='vc'))
            for hy in (cy - h * .35, cy + h * .35):
                bl.box(nm('hinge'), M['iron'], (cx + s * (w / 2 + .045), hy, zf + .062), (.1, .035, .012), lm='house')
            # hold-back hook
            K.hd(bl.rod(nm('hook'), M['iron'], (sx + s * (sw / 2 - .02), cy - h * .2, zf + .001), (sx + s * (sw / 2 - .02), cy - h * .2, zb + .045), .006, seg=4, lm='house'))
    # small tiled sunshade (chajja) on carved brackets
    if awning:
        yw = y1 + .36
        K.tile_roof(nm('chajja'), M['roof'], (x0 - .28, yw - .2, zf + .5), (x1 + .28, yw - .2, zf + .5),
                    (x0 - .28, yw, zf), (x1 + .28, yw, zf), row=.27, under=.05, amp=.01, lm='house')
        box(M['lime'], (cx, yw + .02, zf + .03), (w + .6, .06, .06), bevel=.01)
        for s in (-1, 1):
            bracket(M['teak'], cx + s * (w / 2 + .17), yw - .065, zf, .42, .36, thick=.05, slope=.4)


def lantern(x, y, z, k=1.0, wall_z=None):
    """Wall-mounted square iron lantern with glass panes and a glowing core."""
    if wall_z is not None:
        top = y + .34 * k
        box(M['iron'], (x, top, wall_z + .015), (.1 * k, .2 * k, .03), kind='lm', bevel=.004)
        tube(M['iron'], [(x, top, wall_z + .02), (x, top, z - .02), (x, top - .03 * k, z)], .012 * k, seg=6)
        sp = K.spiral(0, 0, .0, .07 * k, 1.2, a0=0, n=16)
        tube(M['iron'], [(x, top - .1 * k - py, wall_z + .03 + (abs(z - wall_z) * .45) + px * .6) for px, py, _ in sp], .006 * k, seg=4)
        tube(M['iron'], [(x, top - .2 * k, wall_z + .02), (x, top - .02, z - .1 * k)], .007 * k, seg=4)
    rot45 = (0, PI / 4, 0)
    bl.cyl(nm('lt'), M['iron'], (x, y - .17 * k, z), .1 * k, .035 * k, seg=4, rot=rot45, lm='house')
    bl.cyl(nm('lt'), M['iron'], (x, y - .2 * k, z), .05 * k, .04 * k, seg=4, r2=.02 * k, rot=rot45, lm='house')
    bl.cyl(nm('lt'), M['iron'], (x, y + .15 * k, z), .105 * k, .03 * k, seg=4, rot=rot45, lm='house')
    bl.cyl(nm('lt'), M['iron'], (x, y + .22 * k, z), .13 * k, .11 * k, seg=4, r2=.025 * k, rot=rot45, lm='house')
    bl.cyl(nm('lt'), M['iron'], (x, y + .29 * k, z), .025 * k, .05 * k, seg=6, lm='house')
    tube(M['iron'], [(x, y + .31 * k, z), (x, y + .36 * k, z)], .012 * k, seg=4)
    for a in range(4):
        ang = a * PI / 2 + PI / 4
        px, pz = x + math.cos(ang) * .088 * k, z + math.sin(ang) * .088 * k
        bl.box(nm('lp'), M['iron'], (px, y - .01 * k, pz), (.014 * k, .32 * k, .014 * k), rot=(0, -ang, 0), lm='house')
    bl.box(nm('lglass'), M['lampglow'], (x, y - .01 * k, z), (.11 * k, .24 * k, .11 * k), lm='house')


def turned_pillar(x, z, top):
    base = .1
    box(M['later'], (x, base + .11, z), (.42, .22, .42), bevel=.02)
    box(M['later'], (x, base + .25, z), (.36, .06, .36), bevel=.012)
    h = top - base - .28 - .2
    prof = [(.15, 0), (.15, .04), (.125, .06), (.125, .1), (.105, .13), (.11, .18), (.1, .22),
            (.095, .45), (.088, h * .55), (.1, h * .55 + .03), (.115, h * .55 + .06), (.1, h * .55 + .09),
            (.088, h * .55 + .12), (.082, h - .14), (.095, h - .11), (.115, h - .07), (.12, h - .04), (.13, h)]
    lathe(M['teak'], (x, base + .28, z), prof, seg=12)
    box(M['teak'], (x, top - .13, z), (.27, .1, .27), bevel=.012)
    box(M['teak'], (x, top - .04, z), (.34, .08, .34), bevel=.012)
    # carved brackets under the plate beam
    for s in (-1, 1):
        bracket(M['teak'], x + s * .12, top + .03 - .06, z, .42, .5, thick=.075, axis='x', sign=s)
    # brass bands on the shaft (detail)
    for yy in (base + .28 + h * .55 + .06,):
        K.hd(lathe(M['brass'], (x, yy - .012, z), [(.118, 0), (.118, .024)], seg=16, kind='vc'))


def plant(px, py, pz, n, seed, size=1.0, lm='house'):
    """Clump of long arching leaf blades (one mesh, double-sided)."""
    r = np.random.default_rng(seed)
    verts, faces = [], []
    for i in range(n):
        a = r.uniform(0, 2 * PI)
        L = r.uniform(.3, .55) * size
        lean = r.uniform(.35, 1.1)
        wd = r.uniform(.025, .04) * size
        base = len(verts)
        segs = 5
        for j in range(segs + 1):
            t = j / segs
            out = math.sin(lean * t) * L * .8 + t * t * L * .25 * lean
            up = math.cos(lean * t * 1.3) * L * t
            cx_, cy_, cz_ = px + math.cos(a) * out, py + up, pz + math.sin(a) * out
            ww = wd * (1 - t * .85)
            dx, dz = -math.sin(a) * ww, math.cos(a) * ww
            verts += [(cx_ - dx, cy_, cz_ - dz), (cx_ + dx, cy_ + ww * .3, cz_ + dz)]
        for j in range(segs):
            q = base + 2 * j
            faces.append((q, q + 1, q + 3, q + 2))
    return K.smooth(bl.mesh(nm('plant'), M['leaf'], verts, faces, lm=lm, kind='vc'))


def clay_pot(px, py, pz, s=1.0, lm='house', soil=True):
    prof = [(.08, 0), (.11, .015), (.15, .1), (.165, .2), (.155, .29), (.13, .34), (.135, .36), (.158, .375), (.16, .395), (.142, .4)]
    lathe(M['pot'], (px, py, pz), [(a * s, b * s) for a, b in prof], seg=14, lm=lm, kind='vc', cap_top=not soil)
    if soil:
        bl.cyl(nm('soil'), M['soil'], (px, py + .385 * s, pz), .14 * s, .02, seg=12, lm=lm)


def drip(x, ytop, z, ybot=0.02, seed=0, lm='house'):
    """falling rain-water drip line (dashed glow streak) -- HD only"""
    r = np.random.default_rng(seed)
    y = ytop
    while y > ybot + .05:
        l = r.uniform(.12, .35)
        y2 = max(ybot, y - l)
        K.hd(bl.rod(nm('drip'), M['water'], (x, y, z), (x, y2, z), .0035, seg=3, lm=lm))
        y = y2 - r.uniform(.08, .3)


def puddle_shape(x, z, rx, rz, k, y=.036, lm='yard', rim=True, hfun=None):
    pts = [(x + math.cos(a) * rx * (1 + .2 * math.sin(a * 3 + k)), y, z + math.sin(a) * rz * (1 + .12 * math.cos(a * 2 + k)))
           for a in np.linspace(0, 2 * PI, 15)[:-1]]
    bl.poly(nm('pud'), M['puddle'], pts[::-1], thickness=.004, lm=lm)
    if rim and hfun:
        # raised mud rim: inner edge just under the water, outer edge sinks into the ground
        verts, faces = [], []
        n = len(pts)
        for (px, _, pz) in pts:
            verts.append((px, y - .003, pz))
        for (px, _, pz) in pts:
            ox, oz = x + (px - x) * 1.35, z + (pz - z) * 1.35
            verts.append((ox, hfun(ox, oz) - .006, oz))
        for i in range(n):
            j = (i + 1) % n
            faces.append(K._face(verts, (i, j, n + j, n + i), (0, 1, 0)))
        K.smooth(bl.mesh(nm('rim'), M['ground'], verts, faces, lm=lm))


def build_house():
    # ---- veranda floor: laterite core, kota top with rounded nosing, worn steps
    box(M['later'], (0, .035, 1.31), (11.5, .07, 2.72))
    box(M['kota'], (0, .085, 1.285), (11.5, .03, 2.67))
    sweep(M['kota'], [(-5.75, 0, .2), (-5.75, 0, 2.62), (5.75, 0, 2.62), (5.75, 0, .2)],
          [(0, .068), (.03, .068), (.045, .074), (.053, .085), (.046, .095), (.03, .1), (0, .1)])
    # upper step: kota tread, dished by a century of feet, bullnose front
    def tread(x, z):
        f = math.sin(PI * min(1, max(0, (z - 2.67) / .26)))
        return .052 - .007 * math.exp(-(x / .55) ** 2) * f ** .6 - .003 * math.exp(-((x - 1.2) / .4) ** 2) * f
    box(M['later'], (0, .02, 2.8), (4.4, .04, .26))
    bl.grid(nm('tread'), M['kota'], -2.2, 2.67, 2.2, 2.93, 22, 4, height=tread, lm='house')
    box(M['kota'], (0, .03, 2.8), (4.4, .044, .26))
    sweep(M['kota'], [(-2.2, 0, 2.93), (2.2, 0, 2.93)], [(0, .0), (.012, .0), (.022, .012), (.026, .03), (.02, .044), (.01, .051), (0, .052)])
    box(M['later'], (0, .0125, 3.03), (4.6, .025, .2), bevel=.01)

    # ---- ground-floor front wall with door and two windows
    holes = [(0, 1.21, 1.5, 2.22), (-3.29, 1.61, 1.35, 1.53), (3.29, 1.61, 1.35, 1.53)]
    wall_holes(M['lime'], -5.6, 5.6, .1, 3.75, 0, .33, holes)
    # laterite plinth band + chipped render over it + damp-stained base coat
    for s in (-1, 1):
        a, b = (-5.6, -.97) if s < 0 else (.97, 5.6)
        sweep(M['later'], [(a, 0, .165), (b, 0, .165)], [(0, .1), (.05, .1), (.05, .47), (.035, .495), (0, .515)])
        # render skin over the plinth with chunks broken out of its lower edge
        skin(M['damp'], a + .02, b - .02, noisy(.13, .03, 11 + s, 9, .22), lambda u: .468, .215, .018, seed=s)
        # damp-stained plaster band on the wall, low under the windows
        def topf(u, s=s):
            wx = 3.29 * s
            under = math.exp(-((u - wx) / .82) ** 6)
            return .98 - .33 * under
        skin(M['damp'], a + .02, b - .02, lambda u: .5, noisy(topf, .07, 21 + s, 6), .165, .014, seed=s + 3)
    # broken plaster patches showing the laterite beneath (raised plaster lip around each)
    for (px, py, rx, ry, sd) in ((-4.85, 1.35, .22, .14, 1), (2.15, 2.75, .18, .11, 2), (4.95, .82, .2, .1, 3), (-1.3, 3.05, .14, .09, 4)):
        rr = np.random.default_rng(sd)
        n = 11
        ang = np.linspace(0, 2 * PI, n + 1)[:-1]
        rad = rr.uniform(.7, 1.15, n)
        inner = [(px + math.cos(a) * rx * q, py + math.sin(a) * ry * q) for a, q in zip(ang, rad)]
        K.outline(nm('chip'), M['later'], inner, (0, 0, .1668), (1, 0, 0), (0, 0, 1), .002, lm='house')
        verts = [(u, v, .175) for u, v in inner] + [(px + (u - px) * 1.5, py + (v - py) * 1.5, .1652) for u, v in inner]
        faces = [K._face(verts, (i, (i + 1) % n, n + (i + 1) % n, n + i), (0, 0, 1)) for i in range(n)]
        # inner wall of the lip (plaster thickness)
        verts2 = verts + [(u, v, .1666) for u, v in inner]
        faces += [K._face(verts2, (i, 2 * n + i, 2 * n + (i + 1) % n, (i + 1) % n), (px - (inner[i][0] + inner[(i + 1) % n][0]) / 2, py - (inner[i][1] + inner[(i + 1) % n][1]) / 2, 0)) for i in range(n)]
        bl.mesh(nm('lip'), M['lime'], verts2, faces, lm='house')
    # pilasters with moulded bases and capitals (QA #54: inner pair at +-1.62, clear of the shutters)
    for x in (-5.45, -1.62, 1.62, 5.45):
        box(M['lime'], (x, 2.0, .2), (.28, 3.0, .08), bevel=.008)
        box(M['later'], (x, .33, .225), (.34, .46, .12), bevel=.012)
        sweep(M['lime'], [(x - .14, .56, .165), (x - .14, .56, .24), (x + .14, .56, .24), (x + .14, .56, .165)],
              [(0, 0), (.04, 0), (.04, .03), (.02, .045), (0, .06)])
        sweep(M['lime'], [(x - .14, 3.3, .165), (x - .14, 3.3, .24), (x + .14, 3.3, .24), (x + .14, 3.3, .165)], CAP)
    # doorway: profiled dark-wood architrave, plinth blocks, moulded head, threshold
    sweep(M['dark'], [(.76, .14, .165), (.76, 2.33, .165), (-.76, 2.33, .165), (-.76, .14, .165)],
          [(0, 0), (.2, 0), (.2, .025), (.185, .04), (.15, .045), (.14, .062), (.11, .066), (.095, .08), (.055, .08), (.035, .095), (0, .1)],
          W=(0, 0, 1), close_profile=True)
    for s in (-1, 1):
        box(M['dark'], (s * .86, .3, .225), (.22, .32, .13), bevel=.012)
    sweep(M['teak'], [(-1.06, 2.53, .165), (1.06, 2.53, .165)],
          [(0, 0), (.1, 0), (.11, .025), (.14, .045), (.165, .085), (.165, .11), (0, .12)])
    for s in (-1, 1):
        rs = bl.cyl(nm('ros'), M['dark'], (s * .86, 2.43, .27), .055, .015, seg=10, rot=(PI / 2, 0, 0), lm='house')
        K.hd(rs)
    box(M['later'], (0, .11, .12), (1.62, .06, .3), bevel=.008)
    # coir door mat
    box(M['mat'], (0, .104, .62), (1.1, .008, .55), bevel=.003)
    # sign board above the door
    sg = bl.box(nm('sign'), M['sign'], (.02, 2.95, .26), (1.3, .38, .04), lm='house')
    rect_uv(sg)
    box(M['dark'], (.02, 2.95, .235), (1.42, .5, .03), bevel=.008)
    for s in (-1, 1):
        K.hd(bl.sphere(nm('nail'), M['brass'], (.02 + s * .66, 2.95, .262), .012, seg=6, rings=4, lm='house'))

    window(-3.29, 1.61, .165, 1.35, 1.53, lit=True)
    window(3.29, 1.61, .165, 1.35, 1.53, lit=False, clear=True)

    # belt course between floors (profiled), sits above the veranda roof
    sweep(M['lime'], [(-5.62, 0, .11), (5.62, 0, .11)],
          [(.055, 3.64), (.1, 3.64), (.11, 3.66), (.11, 3.7), (.15, 3.73), (.17, 3.77), (.17, 3.81), (.14, 3.84),
           (.11, 3.85), (.09, 3.9), (.06, 3.93), (0, 3.95)])

    # upper floor: front wall with 4 windows, sides, back
    uholes = [(x, 4.6, .86, 1.13) for x in (-3.7, -1.23, 1.23, 3.7)]
    wall_holes(M['lime'], -5.47, 5.47, 3.65, 5.5, -.04, .3, uholes)
    for s in (-1, 1):
        box(M['lime'], (s * 5.32, 4.58, -1.6), (.3, 1.85, 3.3))
        skin(M['damp'], -.1, -3.2, lambda u: 3.96, noisy(4.35, .09, 40 + s, 4), s * 5.47, .012, seed=40 + s,
             normal=(s, 0, 0))
    box(M['lime'], (0, 4.58, -3.12), (10.9, 1.85, .3))
    for x in (-3.7, -1.23, 1.23, 3.7):
        window(x, 4.6, .11, .86, 1.13, lit=(x == 1.23), depth=.3, awning=False)
    # top cornice (profiled, returns along the sides)
    box(M['lime'], (0, 5.47, -1.55), (11.4, .12, 3.75), bevel=.01)
    sweep(M['lime'], [(-5.47, 0, -3.2), (-5.47, 0, .11), (5.47, 0, .11), (5.47, 0, -3.2)],
          [(0, 5.17), (.03, 5.17), (.04, 5.2), (.07, 5.23), (.07, 5.27), (.12, 5.31), (.16, 5.37), (.18, 5.4), (.18, 5.41), (0, 5.41)])
    # dentils under the cornice (HD)
    for k in range(56):
        x = -5.4 + k * 10.8 / 55
        hdbox(M['lime'], (x, 5.14, .14), (.06, .05, .06))

    # ---- upper roof: gable, ridge along Z, stepped Mangalore tile rows
    ey, ry, h = 5.5, 7.5, 6.05
    zb, zf = -3.75, .78
    K.tile_roof(nm('roofU'), M['roof'], (-h, ey, zb), (-h, ey, zf), (0, ry, zb), (0, ry, zf), lm='house')
    K.tile_roof(nm('roofU'), M['roof'], (h, ey, zf), (h, ey, zb), (0, ry, zf), (0, ry, zb), lm='house')
    K.ridge_tiles(nm('ridge'), M['roof'], (0, ry - .02, zb - .05), (0, ry - .02, zf + .06), r=.12, lm='house')
    # scalloped barge boards on the front gable + plain ones at the back
    th = math.atan2(ry - ey, h)
    for s in (-1, 1):
        for zz, sc in ((zf + .02, True), (zb - .02, False)):
            a = (s * (h + .05), ey - .02, zz)
            b = (0, ry + .03, zz)
            p0, p1 = (a, b) if s < 0 else (b, a)
            u = (p1[0] - p0[0], p1[1] - p0[1], 0)
            L = math.hypot(u[0], u[1])
            pts = K.scallop_points(L, .2, 22, .045, drop=.035, arc=5) if sc else [(0, 0), (0, -.24), (L, -.24), (L, 0)]
            n = (0, 0, 1) if zz > 0 else (0, 0, -1)
            if zz < 0:
                pts = [(L - uu, vv) for uu, vv in pts][::-1]
                p0, p1 = p1, p0
                u = (-u[0], -u[1], 0)
            # board top sits ~5 cm above the tile plane
            nx_, ny_ = -u[1] / L, u[0] / L
            if n[2] < 0:
                nx_, ny_ = -nx_, -ny_
            off = .07
            org = (p0[0] + nx_ * off, p0[1] + ny_ * off, zz)
            K.outline(nm('barge'), M['teak'], pts, org, u, n, .045, center=True, lm='house')
    lathe(M['teak'], (0, ry + .06, zf + .02), [(.06, 0), (.07, .05), (.05, .09), (.065, .14), (.04, .2), (.05, .26), (.025, .34), (.008, .46)], seg=10)
    # gable end walls (front and back) + timber vent
    for zz, flip in ((.36, False), (-3.3, True)):
        pts = [(-5.4, 5.5, zz), (5.4, 5.5, zz), (0, 7.33, zz)]
        bl.poly(nm('gable'), M['lime'], pts if not flip else pts[::-1], thickness=.2, lm='house')
    skin(M['damp'], -5.2, 5.2, lambda u: 5.5, noisy(lambda u: 5.62 + .2 * math.exp(-(u / 2.0) ** 2), .05, 61, 3), .36, .008, seed=61)
    box(M['void'], (0, 6.05, .38), (.62, .42, .04))
    for k in range(6):
        box(M['teak'], (0, 5.87 + k * .075, .42), (.62, .03, .05), rot=(-.5, 0, 0))
    for s in (-1, 1):
        box(M['teak'], (s * .35, 6.05, .41), (.05, .54, .05), bevel=.006)
    for yy in (5.79, 6.31):
        box(M['teak'], (0, yy, .41), (.75, .05, .05), bevel=.006)
    # half-timbered gable: tie beam, king post, struts
    box(M['teak'], (0, 5.62, .48), (10.6, .14, .1), bevel=.012)
    box(M['teak'], (0, 6.55, .47), (.13, 1.7, .09), bevel=.01)
    for s_ in (-1, 1):
        for a_, b_ in (((s_ * .1, 5.68, .47), (s_ * 2.4, 6.6, .47)), ((s_ * 2.6, 5.68, .47), (s_ * 2.6, 6.5, .47)),
                       ((s_ * 4.2, 5.68, .47), (s_ * 4.2, 5.98, .47))):
            L = math.dist(a_, b_)
            ang = math.atan2(b_[1] - a_[1], b_[0] - a_[0])
            box(M['teak'], ((a_[0] + b_[0]) / 2, (a_[1] + b_[1]) / 2, a_[2]), (L, .09, .08), rot=(0, 0, ang), bevel=.008)
    # carved brackets under the projecting gable
    for x in (-4.9, -2.0, 2.0, 4.9):
        bracket(M['teak'], x, 5.55, .11, .3, .32, thick=.07)
    # soffit planks + rafter tails under the side eaves
    for s in (-1, 1):
        box(M['teak'], (s * 5.75, 5.43, -1.49), (.6, .04, 4.4))
        for k in range(9):
            z = -3.6 + k * 4.3 / 8
            K.hd(box(M['teak'], (s * 5.82, 5.42, z), (.66, .07, .06), rot=(0, 0, -s * th), bevel=.006))

    # ---- ground-floor hip roof behind the upper storey
    gy, gry = 3.72, 5.2
    K.tile_roof(nm('roofH'), M['roof'], (-5.95, gy, -12.9), (-5.95, gy, .25), (0, gry, -11.4), (0, gry, .25), wave=False, lm='house')
    K.tile_roof(nm('roofH'), M['roof'], (5.95, gy, .25), (5.95, gy, -12.9), (0, gry, .25), (0, gry, -11.4), wave=False, lm='house')
    K.tile_roof(nm('roofH'), M['roof'], (5.95, gy, -12.9), (-5.95, gy, -12.9), (.04, gry, -11.4), (-.04, gry, -11.4), wave=False, verges=False, lm='house')
    for s in (-1, 1):
        K.hd(K.ridge_tiles(nm('hip'), M['roof'], (s * 5.95, gy, -12.9), (0, gry, -11.4), r=.1, lm='house'))
    # side and back walls of the ground floor
    for s in (-1, 1):
        box(M['lime'], (s * 5.62, 1.9, -6.4), (.3, 3.7, 12.8))
        box(M['later'], (s * 5.79, .36, -7.8), (.06, .52, 10.0))
        skin(M['damp'], -2.8, -12.7, lambda u: .1, noisy(1.0, .12, 70 + s, 3, .15), s * 5.77, .012, seed=70 + s, normal=(s, 0, 0))
    _bw = box(M['lime'], (0, 1.9, -12.75), (11.5, 3.7, .3))
    # v8: the hallway runs through the back wall into the rear extension -> no inward (+z) face (v8_patch.py does the
    # same on the shipped glbs). The outer face stays (seen from the terrace).
    _bw.data.polygons.foreach_set('select', [(_bw.matrix_world.to_3x3() @ p.normal).y < -0.9 for p in _bw.data.polygons])
    import bmesh as _bm
    _b = _bm.new(); _b.from_mesh(_bw.data)
    _bm.ops.delete(_b, geom=[f for f in _b.faces if f.select], context='FACES'); _b.to_mesh(_bw.data); _b.free()

    # ---- side wings with their own small gables
    for s in (-1, 1):
        cx = s * 6.9
        # QA #53: solid block behind + front wall with a real window opening
        box(M['damp'], (cx, 1.35, -1.41), (2.72, 2.7, 2.5))
        wall_holes(M['lime'], cx - 1.36, cx + 1.36, 0, 2.7, -.01, .3, [(cx, 1.45, .74, .91)])
        box(M['later'], (cx, .3, -1.26), (2.8, .6, 2.88), bevel=.012)
        skin(M['damp'], cx - 1.34, cx + 1.34, noisy(.58, .03, 80 + s, 8, .1), noisy(lambda u: 1.02 - .3 * math.exp(-((u - cx) / .55) ** 6), .1, 81 + s, 5), .14, .014, seed=82 + s)
        window(cx, 1.45, .14, .74, .91, lit=False, depth=.2, awning=True)
        ey2, ry2 = 2.7, 3.55
        K.tile_roof(nm('roofW'), M['roof'], (cx - 1.62, ey2, -2.85), (cx - 1.62, ey2, .5), (cx, ry2, -2.85), (cx, ry2, .5), lm='house')
        K.tile_roof(nm('roofW'), M['roof'], (cx + 1.62, ey2, .5), (cx + 1.62, ey2, -2.85), (cx, ry2, .5), (cx, ry2, -2.85), lm='house')
        bl.poly(nm('wg'), M['lime'], [(cx - 1.36, 2.7, .12), (cx + 1.36, 2.7, .12), (cx, 3.46, .12)], thickness=.12, lm='house')
        K.ridge_tiles(nm('wr'), M['roof'], (cx, ry2 - .02, -2.9), (cx, ry2 - .02, .55), r=.1, lm='house')
        for sx in (-1, 1):
            a = (cx + sx * 1.66, ey2 - .02, .52)
            b = (cx, ry2 + .03, .52)
            p0, p1 = (a, b) if sx < 0 else (b, a)
            u = (p1[0] - p0[0], p1[1] - p0[1], 0)
            L = math.hypot(u[0], u[1])
            nx_, ny_ = -u[1] / L, u[0] / L
            K.outline(nm('barge'), M['teak'], K.scallop_points(L, .15, 7, .035, drop=.025),
                      (p0[0] + nx_ * .06, p0[1] + ny_ * .06, .52), u, (0, 0, 1), .04, center=True, lm='house')
        # gable vent (small round)
        bl.cyl(nm('wvent'), M['void'], (cx, 3.02, .125), .09, .01, seg=12, rot=(PI / 2, 0, 0), lm='house')
        K.hd(tube(M['teak'], [(cx + math.cos(a) * .1, 3.02 + math.sin(a) * .1, .13) for a in np.linspace(0, 2 * PI, 13)], .012, seg=4))

    # ---- veranda canopy: stepped tile rows with scalloped eave, rafters, beams, carved valance
    K.tile_roof(nm('roofV'), M['roof'], (-5.95, 2.98, 3.0), (5.95, 2.98, 3.0), (-5.95, 3.62, .2), (5.95, 3.62, .2), lm='house')
    for k in range(25):
        x = -5.8 + k * 11.6 / 24
        bl.box(nm('raf'), M['teak'], (x, 3.14, 1.6), (.07, .1, 2.85), rot=(.226, 0, 0), lm='house', bevel=.008)
    box(M['teak'], (0, 3.205, 1.6), (11.85, .02, 2.86), rot=(.226, 0, 0))
    box(M['teak'], (0, 2.93, 2.69), (11.75, .2, .18), bevel=.015)
    box(M['teak'], (0, 2.8, 2.73), (11.7, .06, .12), bevel=.008)
    # plate beam on the pillar heads (the carved brackets carry it)
    box(M['teak'], (0, 2.865, 2.38), (11.7, .09, .15), bevel=.01)
    # scalloped valance board with little drops
    K.outline(nm('valance'), M['teak'], K.scallop_points(11.8, .07, 44, .05, drop=.04, arc=5), (-5.9, 2.84, 2.85), (1, 0, 0), (0, 0, 1), .025, lm='house')
    for k in range(43):
        x = -5.9 + (k + 1) * 11.8 / 44
        K.hd(lathe(M['teak'], (x, 2.68, 2.838), [(.004, 0), (.014, .02), (.01, .04), (.012, .06), (.006, .08)], seg=6))
    for x in (-5.17, -2.63, 2.63, 5.17):
        turned_pillar(x, 2.38, 2.85)
    # wooden balustrade between the outer pillars
    for s in (-1, 1):
        x0, x1 = s * 2.85, s * 4.95
        a, b = min(x0, x1), max(x0, x1)
        box(M['teak'], ((a + b) / 2, .855, 2.42), (b - a, .05, .1), bevel=.012)
        box(M['teak'], ((a + b) / 2, .9, 2.42), (b - a, .04, .13), bevel=.015)
        box(M['teak'], ((a + b) / 2, .2, 2.42), (b - a, .06, .1), bevel=.01)
        for k in range(13):
            x = a + (b - a) * (k + .5) / 13
            lathe(M['teak'], (x, .23, 2.42), [(.028, 0), (.034, .02), (.03, .05), (.048, .13), (.05, .2), (.035, .3), (.026, .36),
                                              (.034, .42), (.026, .48), (.03, .56), (.036, .6)], seg=6)

    # ---- benches on the veranda (QA #55: rear legs continue up as backrest posts)
    for s in (-1, 1):
        x = s * 4.47
        for k in range(4):
            box(M['teak'], (x, .55, .62 + k * .11), (1.3, .045, .095), bevel=.008)
        box(M['teak'], (x, .51, .78), (1.22, .04, .4))
        for yy in (.76, .95):
            box(M['teak'], (x, yy, .575), (1.3, .1 if yy > .8 else .07, .04), bevel=.008)
        for k in range(9):
            K.hd(box(M['teak'], (x - .52 + k * .13, .855, .58), (.04, .2, .025), bevel=.004))
        for a in (-1, 1):
            box(M['teak'], (x + a * .55, .55, .57), (.06, 1.0, .06), bevel=.008)
            lathe(M['teak'], (x + a * .55, .1, .96), [(.03, 0), (.035, .05), (.026, .15), (.034, .26), (.028, .38), (.035, .43)], seg=8)
            box(M['teak'], (x + a * .6, .74, .78), (.05, .04, .44), bevel=.008)
            box(M['teak'], (x + a * .6, .64, .94), (.04, .2, .04))
        box(M['teak'], (x, .25, .78), (1.1, .04, .04))
    # brass water pot and a clay pot under the left bench (story clutter, HD)
    K.hd(lathe(M['brass'], (-4.2, .1, .82), [(.05, 0), (.08, .03), (.1, .09), (.09, .14), (.05, .18), (.045, .21), (.06, .23)], seg=12, kind='vc'))
    K.hd(clay_pot_hd := lathe(M['pot'], (-4.75, .1, .8), [(.06, 0), (.1, .04), (.13, .12), (.12, .2), (.08, .25), (.075, .27), (.09, .29)], seg=12, kind='vc'))
    # chappals by the door (HD)
    for k, (cx_, cz_, a) in enumerate(((-.42, .5, .3), (-.3, .52, .1), (.55, .48, -.2))):
        K.hd(bl.box(nm('chap'), M['mat'], (cx_, .114, cz_), (.1, .012, .25), rot=(0, a, 0), lm='house', bevel=.004))

    # clay pots with plants at the pillar bases
    for i, x in enumerate((-5.17, -2.63, 2.63, 5.17)):
        px = x - .32 if x < 0 else x + .32
        clay_pot(px, .1, 2.15)
        plant(px, .48, 2.15, 18, 300 + i)

    # ---- lanterns, wiring, meter box, downpipes, spouts
    lantern(-1.07, 2.24, .52, .95, wall_z=.17)
    lantern(4.2, 2.35, .5, .78, wall_z=.17)
    # service drop arrives from the road pole at (-4.6, 4.95, .2) (landscape_road): porcelain insulator,
    # then the line drops down the left wing to the meter box
    bl.box(nm('ins_br'), M['iron'], (-4.6, 4.95, .3), (.03, .03, .12), lm='house')
    lathe(M['porcelain'], (-4.6, 4.86, .36), [(.025, 0), (.04, .02), (.03, .05), (.04, .07), (.02, .1)], seg=8, kind='vc')
    def catenary(a, b, sag, n=14):
        out = []
        for i in range(n + 1):
            t = i / n
            out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t - sag * 4 * t * (1 - t), a[2] + (b[2] - a[2]) * t))
        return out
    tube(M['wire'], catenary((-4.6, 4.92, .36), (-6.9, 3.32, .3), .22), .006, seg=4)
    bl.box(nm('ins_br'), M['iron'], (-6.9, 3.25, .2), (.03, .03, .16), lm='house')
    lathe(M['porcelain'], (-6.9, 3.2, .3), [(.022, 0), (.035, .02), (.026, .045), (.035, .065), (.018, .09)], seg=8, kind='vc')
    tube(M['wire'], [(-6.9, 3.29, .3), (-7.2, 3.0, .2), (-7.85, 2.48, .18), (-7.92, 2.2, .175)], .006, seg=4)
    # meter box (wooden case, glass window, iron fuse switch), left wing
    box(M['dark'], (-7.95, 1.92, .2), (.28, .38, .1), bevel=.01)
    box(M['glass'], (-7.95, 1.98, .252), (.14, .1, .004))
    box(M['iron'], (-7.95, 1.6, .2), (.16, .14, .08), kind='lm', bevel=.006)
    K.hd(tube(M['wire'], [(-7.95, 1.53, .2), (-7.95, 1.2, .2), (-7.9, .85, .2)], .008, seg=4))
    # wiring under the veranda ceiling to the door lamp, clipped to the wall
    wp = [(-5.25, 3.42, .245), (-1.07, 3.42, .245), (-1.07, 2.66, .19)]
    tube(M['wire'], wp, .006, seg=4)
    box(M['dark'], (-5.25, 3.42, .2), (.12, .12, .07), bevel=.006)
    box(M['dark'], (-.62, 1.45, .19), (.1, .14, .05), bevel=.005)   # switch board by the door
    K.hd(tube(M['wire'], [(-.62, 1.52, .2), (-.62, 2.4, .2), (-1.07, 2.6, .19)], .005, seg=4))
    for k in range(8):
        x = -5.0 + k * .55
        K.hd(box(M['iron'], (x, 3.42, .235), (.02, .03, .03)))
    # downpipe on the left wing corner, broken one on the right (water pours out at 2 m)
    for s in (-1, 1):
        x = s * 8.2
        y_end = .12 if s < 0 else 2.0
        bl.rod(nm('pipe'), M['iron'], (x, y_end, .22), (x, 2.62, .22), .04, seg=10, lm='house')
        bl.rod(nm('pipe'), M['iron'], (x, 2.62, .22), (x + s * .2, 2.72, .45), .04, seg=10, lm='house')
        for y in (.6, 1.6, 2.4):
            if y > y_end:
                box(M['iron'], (x, y, .18), (.1, .03, .08), kind='lm')
        if s < 0:
            bl.rod(nm('shoe'), M['iron'], (x, .12, .22), (x, .05, .4), .04, seg=10, lm='house')
        else:
            pts = [(x, 1.98, .22)] + [(x + .01 * math.sin(i), 1.98 - (1.98 - .03) * (i / 8) ** 1.0, .24 + .05 * (i / 8) ** .5) for i in range(1, 9)]
            for a_, b_ in zip(pts, pts[1:]):
                K.hd(bl.rod(nm('pour'), M['water'], a_, b_, .012, seg=4, lm='house'))
    # veranda roof corner spouts pour into the yard (valley water), splash puddles under them
    for s in (-1, 1):
        x = s * 5.9
        tube(M['iron'], [(x, 2.96, 2.75), (x + s * .1, 2.92, 3.1), (x + s * .14, 2.87, 3.38)], .045, seg=8)
        pts = [(x + s * .16, 2.84, 3.42)] + [(x + s * (.17 + .02 * t), 2.84 * (1 - t), 3.44 + .06 * t ** .5) for t in np.linspace(.12, 1, 8)]
        tube(M['water'], pts, .008, seg=4)
    # drips from the veranda eave
    for k, x in enumerate((-5.3, -4.1, -2.9, -1.4, 1.1, 2.4, 3.6, 4.8)):
        drip(x + R.uniform(-.1, .1), 2.9, 3.03, .03, seed=k)


# ---------------------------------------------------------------- front door (moves)
def build_door():
    pv = (-.75, .08, .015)
    parts = []
    W = 1.5
    D = dict(dyn='door_front', pivot=pv, lm='house')
    # QA #58: leaf spans y .145 (top of the threshold) .. 2.31 (under the lintel) so it never cuts sill/lintel
    y0, y1 = .145, 2.31
    parts.append(bl.box('door', M['dark'], (0, (y0 + y1) / 2, .015), (W, y1 - y0, .08), **D))
    # raised frame (stiles/rails) and fielded panels, two visual leaves
    zf = .055
    for cx in (-.375, .375):
        for xx in (cx - .33, cx + .33):
            parts.append(bl.box(nm('dp'), M['dark'], (xx, (y0 + y1) / 2, zf + .01), (.09, y1 - y0, .02), bevel=.006, **D))
        rails = ((y0 + .08, .16), (.93, .14), (1.81, .12), (y1 - .065, .13))
        for yy, hh in rails:
            parts.append(bl.box(nm('dp'), M['dark'], (cx, yy, zf + .01), (.57, hh, .02), bevel=.006, **D))
        for (ya, yb) in ((y0 + .16, .86), (1.0, 1.75), (1.87, y1 - .13)):
            parts.append(bl.box(nm('dp'), M['dark'], (cx, (ya + yb) / 2, zf + .006), (.53, yb - ya, .012), **D))
            parts.append(bl.box(nm('dp'), M['dark'], (cx, (ya + yb) / 2, zf + .016), (.44, yb - ya - .1, .02), bevel=.014, **D))
        # pyramid iron studs on the rails
        for yy, _ in rails:
            for k in range(4):
                xs_ = cx - .21 + k * .14
                parts.append(bl.cyl(nm('stud'), M['iron'], (xs_, yy, zf + .032), .018, .02, seg=4, r2=.002, rot=(PI / 2, 0, PI / 4), **D))
    # central astragal with brass bosses
    parts.append(bl.box(nm('dp'), M['dark'], (0, (y0 + y1) / 2, zf + .018), (.07, y1 - y0 - .02, .036), bevel=.008, **D))
    for yy in (.4, .93, 1.4, 1.81, 2.2):
        parts.append(bl.sphere(nm('boss'), M['brass'], (0, yy, zf + .04), .024, seg=8, rings=5, **D))
    # iron strap hinges with fleur ends (hinge side)
    for cy in (.42, 1.95):
        parts.append(bl.box(nm('dh'), M['iron'], (-.52, cy, zf + .026), (.44, .045, .008), **D))
        parts.append(bl.cyl(nm('dh'), M['iron'], (-.29, cy, zf + .026), .04, .008, seg=4, rot=(PI / 2, 0, PI / 4), **D))
        for k in range(3):
            parts.append(bl.sphere(nm('dhn'), M['iron'], (-.68 + k * .16, cy, zf + .032), .009, seg=6, rings=3, **D))
    # ring pulls (brass), lock plate with keyhole
    for s in (-1, 1):
        x = s * .1
        parts.append(bl.cyl(nm('rp'), M['brass'], (x, 1.2, zf + .028), .035, .01, seg=8, rot=(PI / 2, 0, 0), **D))
        ring = [(x + math.sin(a) * .065, 1.13 + math.cos(a) * .065 - .0, zf + .045) for a in np.linspace(0, 2 * PI, 17)]
        parts.append(K.tube(nm('ring'), M['brass'], ring, .008, seg=5, caps=False, **D))
    parts.append(bl.box(nm('lk'), M['iron'], (.3, 1.12, zf + .03), (.09, .2, .012), bevel=.003, **D))
    parts.append(bl.box(nm('kh'), M['void'], (.3, 1.09, zf + .037), (.012, .035, .003), **D))
    # kadi chain latch at the top centre: staple on the right half, chain hanging from the left
    parts.append(bl.box(nm('kd'), M['iron'], (.12, 2.12, zf + .03), (.12, .05, .012), **D))
    parts.append(K.tube(nm('kd'), M['iron'], [(.11, 2.12, zf + .04), (.11, 2.16, zf + .06), (.15, 2.16, zf + .06), (.15, 2.12, zf + .04)], .006, seg=4, **D))
    for k in range(4):
        cy = 2.12 - k * .045
        ring = [(-.06 + .012 * math.sin(a), cy + .024 * math.cos(a), zf + .04 + (k % 2) * .004) for a in np.linspace(0, 2 * PI, 9)]
        parts.append(K.tube(nm('ch'), M['iron'], ring, .004, seg=4, caps=False, **D))
    door = bl.join(parts, 'door_front')
    door['dyn'] = 'door_front'
    return door


# ---------------------------------------------------------------- yard and gate
def railing(x0, x1, z, base, height, lm='yard'):
    n = int(abs(x1 - x0) / .14)
    a, b = min(x0, x1), max(x0, x1)
    for yy in (base + .1, base + height - .14):
        bl.box(nm('rr'), M['iron'], ((a + b) / 2, yy, z), (b - a, .035, .03), lm=lm, kind='vc')
    for k in range(n + 1):
        x = x0 + (x1 - x0) * k / n
        bl.box(nm('rb'), M['iron'], (x, base + height / 2, z), (.022, height, .022), lm=lm, kind='vc')
        bl.cyl(nm('rt'), M['iron'], (x, base + height + .045, z), .026, .1, seg=4, r2=.0, rot=(0, PI / 4, 0), lm=lm, kind='vc')
        K.hd(bl.box(nm('rc'), M['iron'], (x, base + height - .005, z), (.04, .02, .04), lm=lm, kind='vc'))
        if k % 2 == 0 and k < n:
            xm = x + (x1 - x0) / n / 2
            ring = [(xm + .055 * math.sin(t), base + .3 + .055 * math.cos(t), z) for t in np.linspace(0, 2 * PI, 11)]
            K.hd(K.tube(nm('rs'), M['iron'], ring, .007, seg=4, caps=False, lm=lm, kind='vc'))


def gate_wing(sign):
    """sign=-1 left wing (hinge at x=-1.02, spans to the centre), +1 right wing."""
    name = 'gate_l' if sign < 0 else 'gate_r'
    hx = sign * 1.02
    zc = 8.12
    pv = (hx, 0, zc)
    D = dict(dyn=name, pivot=pv, lm='yard', kind='vc')
    parts = []
    span = 1.0
    xs = lambda t: hx - sign * span * t
    I = M['iron']
    parts.append(bl.box(nm('gs'), I, (xs(.02), .82, zc), (.05, 1.45, .05), bevel=.006, **D))
    parts.append(bl.box(nm('gs'), I, (xs(.98), .76, zc), (.05, 1.33, .05), bevel=.006, **D))
    parts.append(K.lathe(nm('gk'), I, (xs(.02), 1.545, zc), [(.03, 0), (.04, .02), (.045, .05), (.03, .08), (.01, .1)], seg=8, **D))
    for y in (.16, .62, 1.3):
        parts.append(bl.box(nm('gr'), I, (xs(.5), y, zc), (span, .045 if y != .62 else .03, .035), **D))
    # arched top rail rising toward the hinge post
    arc = [(xs(k / 14), 1.42 + .18 * math.sin((1 - k / 14) * PI / 2), zc) for k in range(15)]
    parts.append(K.tube(nm('ga'), I, arc, .018, seg=6, **D))
    for k in range(1, 9):
        t = k / 9
        top = 1.42 + .18 * math.sin((1 - t) * PI / 2)
        parts.append(bl.box(nm('gb'), I, (xs(t), (.16 + top) / 2 + .03, zc), (.022, top - .16 + .06, .022), **D))
        parts.append(bl.box(nm('gcol'), I, (xs(t), top + .07, zc), (.04, .025, .04), **D))
        parts.append(bl.cyl(nm('gt'), I, (xs(t), top + .14, zc), .032, .12, seg=4, r2=0, rot=(0, PI / 4, 0), **D))
        # dog bars with small spear points in the bottom panel
        tm = (k - .5) / 9
        parts.append(bl.box(nm('gd'), I, (xs(tm), .33, zc), (.016, .34, .016), **D))
        parts.append(bl.cyl(nm('gdt'), I, (xs(tm), .53, zc), .022, .06, seg=4, r2=0, rot=(0, PI / 4, 0), **D))
    # C-scroll pairs in the middle panel, back to back (heart shapes)
    for k in range(4):
        t = (k + .5) / 4
        cx = xs(t)
        for s2 in (-1, 1):
            pts = K.spiral(cx + s2 * .055, .96, .11, .02, .85, a0=PI / 2 + (0 if s2 > 0 else 0), n=14, z=zc, sign=s2)
            pts = [(p[0], p[1] - .02, p[2]) for p in pts]
            parts.append(K.tube(nm('gsc'), I, pts, .0085, seg=4, **D))
        parts.append(bl.box(nm('gcl'), I, (cx, 1.07, zc), (.03, .03, .03), **D))
    # big scroll under the arch at the hinge side
    pts = K.spiral(xs(.17), 1.42, .14, .025, 1.1, a0=-PI / 2, n=20, z=zc, sign=-sign)
    parts.append(K.tube(nm('gsc'), I, pts, .009, seg=4, **D))
    # rosettes on the bottom rail
    for k in range(3):
        parts.append(bl.cyl(nm('gro'), I, (xs((k + 1) / 4), .62, zc + .02), .03, .012, seg=8, rot=(PI / 2, 0, 0), **D))
    if sign < 0:
        # drop latch, chain and padlock hanging open
        parts.append(bl.box(nm('latch'), M['brass'], (xs(.95), 1.0, zc + .06), (.16, .07, .05), bevel=.008, **D))
        parts.append(bl.box(nm('lbar'), I, (xs(1.02), 1.0, zc + .06), (.16, .03, .03), **D))
        for k in range(5):
            cy = .96 - k * .05
            ring = [(xs(.97) + .012 * math.sin(a) * (1 if k % 2 else .3), cy + .026 * math.cos(a), zc + .07 + .012 * math.sin(a) * (0 if k % 2 else 1)) for a in np.linspace(0, 2 * PI, 9)]
            parts.append(K.tube(nm('chain'), I, ring, .005, seg=4, caps=False, **D))
        parts.append(bl.box(nm('lock'), M['brass'], (xs(.97), .67, zc + .07), (.06, .07, .025), bevel=.008, **D))
        shackle = [(xs(.97) + .02 * math.cos(a), .7 + .03 * math.sin(a), zc + .07) for a in np.linspace(0, PI, 7)]
        parts.append(K.tube(nm('shk'), I, shackle, .005, seg=4, **D))
    w = bl.join(parts, name)
    w['dyn'] = name
    return w


def hgt(x, z):
    """uneven, muddy yard height"""
    h = .015 * math.sin(x * 1.7 + z * .6) + .01 * math.sin(z * 2.9) + .006 * math.sin(x * 4.3 - z * 3.1)
    # flatter near the path and the veranda
    k = min(1, max(0, (abs(x) - 1.0) / 1.0))
    return h * (.35 + .65 * k)


def build_yard():
    # ---- ground of the compound (wet mud with shiny patches)
    bl.grid('yard_ground', M['ground'], -9.4, 2.66, 9.4, 8.45, 40, 12, height=hgt, lm='yard')
    bl.grid('yard_side_l', M['ground'], -9.4, .3, -5.6, 2.66, 8, 5, height=hgt, lm='yard')
    bl.grid('yard_side_r', M['ground'], 5.6, .3, 9.4, 2.66, 8, 5, height=hgt, lm='yard')
    # trodden muddy track along the path (ragged edges, tracks run toward the gate)
    r = np.random.default_rng(5)
    zs = np.linspace(2.75, 8.0, 22)
    eL = noisy(-2.15, .18, 7, 2.2)
    eR = noisy(2.1, .2, 8, 2.4)
    verts, faces = [], []
    nu = 10
    for j, z in enumerate(zs):
        xl, xr = eL(z), eR(z)
        for i in range(nu + 1):
            x = xl + (xr - xl) * i / nu
            verts.append((x, hgt(x, z) + .007, z))
    for j in range(len(zs) - 1):
        for i in range(nu):
            a = j * (nu + 1) + i
            faces.append((a, a + nu + 1, a + nu + 2, a + 1))
    bl.mesh('yard_track', M['tracks'], verts, faces, lm='yard')
    # kota flagstone path, gate to steps: each stone shows one slab of the scan (no grid seams)
    for i, z in enumerate(np.linspace(3.2, 7.86, 10)):
        for j, x in enumerate((-.78, -.26, .26, .78)):
            jx, jz, jy = R.uniform(-.025, .025), R.uniform(-.02, .02), R.uniform(.0, .012)
            w_, d_ = .5 - R.uniform(0, .04), .47 - R.uniform(0, .04)
            sx, sz = x + jx, z + jz
            ob = bl.box(nm('flag'), M['kota'], (sx, .03 + jy, sz), (w_, .06, d_), rot=(R.uniform(-.015, .015), R.uniform(-.05, .05), R.uniform(-.015, .015)), bevel=.012, lm='yard')
            ci, cj = R.integers(0, 4), R.integers(0, 4)
            bl.set_uv(ob, lambda X, Y, Z, sx=sx, sz=sz, w_=w_, d_=d_, ci=ci, cj=cj:
                      (ci / 4 + .012 + (X - sx + w_ / 2) / w_ * .226, cj / 4 + .012 + (Z - sz + d_ / 2) / d_ * .226))
    for s in (-1, 1):
        # gravel borders (ragged outer edge) + laterite edging stones
        e = noisy(s * 1.62, .07, 30 + s, 4)
        zs2 = np.linspace(3.0, 7.95, 16)
        verts = []
        for z in zs2:
            for x in (s * 1.06, e(z)):
                verts.append((x, hgt(x, z) + .016, z))
        faces = [(2 * j, 2 * j + 2, 2 * j + 3, 2 * j + 1) if s > 0 else (2 * j, 2 * j + 1, 2 * j + 3, 2 * j + 2) for j in range(len(zs2) - 1)]
        bl.mesh(nm('grav'), M['gravel'], verts, faces, lm='yard')
        for k in range(24):
            z = 3.1 + k * .2
            bl.box(nm('edge'), M['later'], (s * 1.08, .04, z), (.07, .08, .18), rot=(R.uniform(-.05, .05), R.uniform(-.1, .1), 0), lm='yard')
    # ---- puddles with raised mud rims (QA #36/#37: off the path, above the ground)
    k = 0
    while k < 15:
        x = R.uniform(-8.5, 8.5)
        z = R.uniform(3.4, 7.7)
        if abs(x) < 2.6 or (4.4 < x < 8.5 and 3.6 < z < 4.4) or math.hypot(x + 4.3, z - 5.4) < 1.0:
            continue
        rx, rz = R.uniform(.25, .8), R.uniform(.2, .5)
        puddle_shape(x, z, rx, rz, k, hfun=hgt)
        k += 1
    # drip-line puddle strip under the veranda eave + splash puddles under the corner spouts
    for s in (-1, 1):
        xs_ = np.linspace(s * 2.45, s * 5.85, 12)
        top = [(x, .03, 3.12 + .05 * math.sin(x * 3.1)) for x in xs_]
        bot = [(x, .03, 3.33 + .07 * math.sin(x * 2.3 + 1)) for x in xs_[::-1]]
        pts = top + bot
        if s > 0:
            pts = pts[::-1]
        verts = [p for p in pts]
        n = len(xs_)
        faces = [K._face(verts, (i, i + 1, 2 * n - 2 - i, 2 * n - 1 - i), (0, 1, 0)) for i in range(n - 1)]
        bl.mesh(nm('dripline'), M['puddle'], verts, faces, lm='yard')
        puddle_shape(s * 6.12, 3.55, .42, .32, 20 + s, hfun=hgt)

    # ---- front boundary wall with iron railing and pillars
    for s in (-1, 1):
        box(M['later'], (s * 5.21, .2, 8.12), (8.0, .4, .44), lm='yard', bevel=.015)
        box(M['lime'], (s * 5.21, .44, 8.12), (8.08, .08, .52), lm='yard', bevel=.012)
        box(M['lime'], (s * 5.21, .405, 8.12), (8.04, .03, .5), lm='yard', bevel=.008)
        railing(s * 1.72, s * 9.05, 8.12, .48, 1.02)   # QA: starts at the (moved) gate pillar face
        for kx in (3.46, 6.4, 9.15):
            x = s * kx
            box(M['later'], (x, .25, 8.12), (.4, .5, .5), lm='yard', bevel=.015)
            box(M['damp'], (x, .98, 8.12), (.34, 1.24, .44), lm='yard', bevel=.012)
            sweep(M['lime'], [(x - .17, 1.6, 7.9), (x - .17, 1.6, 8.34), (x + .17, 1.6, 8.34), (x + .17, 1.6, 7.9)],
                  [(0, 0), (.02, 0), (.03, .02), (.05, .04), (.06, .07), (.06, .1), (0, .1)], closed=True, lm='yard')
            box(M['lime'], (x, 1.71, 8.12), (.44, .04, .54), lm='yard', bevel=.01)
            box(M['lime'], (x, 1.76, 8.12), (.3, .06, .4), lm='yard', bevel=.01)
            bl.cyl(nm('pyr'), M['lime'], (x, 1.84, 8.12), .18, .1, seg=4, r2=.02, rot=(0, PI / 4, 0), lm='yard')
        # side and back walls
        box(M['damp'], (s * 9.23, .36, 4.27), (.35, .72, 7.9), lm='yard', bevel=.015)
        box(M['lime'], (s * 9.23, .75, 4.27), (.43, .06, 7.98), lm='yard', bevel=.01)
        box(M['later'], (s * 9.23 - s * .18, .12, 4.27), (.03, .2, 7.9), lm='yard')
        box(M['damp'], (s * 7.48, .36, .42), (3.55, .72, .32), lm='yard', bevel=.015)
        box(M['lime'], (s * 7.48, .75, .42), (3.6, .06, .4), lm='yard', bevel=.01)

    # ---- gate pillars (QA #57: at x=+-1.40, clear of the swinging wings)
    for s in (-1, 1):
        x = s * 1.40
        box(M['later'], (x, .3, 8.12), (.62, .6, .7), lm='yard', bevel=.025)
        box(M['later'], (x, 1.2, 8.12), (.5, 1.2, .58), lm='yard')
        # lime render on all four faces, broken away at the bottom and at a corner
        zf_, zb_ = 8.12 + .31, 8.12 - .31
        top = lambda u: 1.8
        skin(M['lime'], x - .27, x + .27, noisy(.66, .03, 50 + s, 12, .22), top, zf_, .02, seed=50 + s, lm='yard')
        K.outline(nm('skinb'), M['lime'], [(-u, v) for u, v in
                  [(uu, noisy(.7, .04, 52 + s, 10, .3)(uu)) for uu in np.linspace(x - .27, x + .27, 12)] + [(x + .27, 1.8), (x - .27, 1.8)]],
                  (0, 0, zb_), (-1, 0, 0), (0, 0, -1), .02, lm='yard')
        for sx in (-1, 1):
            xs_ = x + sx * .27
            pts = [(u, noisy(.68, .035, 54 + s + sx, 11, .25)(u)) for u in np.linspace(8.12 - .29, 8.12 + .29, 10)]
            pts = pts + [(8.12 + .29, 1.8), (8.12 - .29, 1.8)]
            if sx > 0:
                K.outline(nm('skins'), M['lime'], [(-u, v) for u, v in pts][::-1], (xs_, 0, 0), (0, 0, -1), (1, 0, 0), .02, lm='yard')
            else:
                K.outline(nm('skins'), M['lime'], pts[::-1], (xs_, 0, 0), (0, 0, 1), (-1, 0, 0), .02, lm='yard')
        # damp lower coat over the render (QA #56: plaque stays flush with the render face)
        skin(M['damp'], x - .272, x + .272, noisy(.7, .03, 56 + s, 12, .2), noisy(1.05, .06, 57 + s, 6), zf_ + .003, .02, seed=58 + s, lm='yard')
        # moulded cap, cap slab and urn finial
        sweep(M['lime'], [(x - .27, 1.8, 8.12 - .31), (x - .27, 1.8, 8.12 + .31), (x + .27, 1.8, 8.12 + .31), (x + .27, 1.8, 8.12 - .31)],
              [(0, 0), (.025, 0), (.035, .02), (.06, .035), (.075, .065), (.075, .1), (0, .1)], closed=True, lm='yard')
        box(M['lime'], (x, 1.92, 8.12), (.73, .04, .81), lm='yard', bevel=.012)
        box(M['lime'], (x, 1.965, 8.12), (.54, .05, .62), lm='yard', bevel=.012)
        lathe(M['lime'], (x, 1.99, 8.12), [(.15, 0), (.15, .03), (.1, .06), (.08, .09), (.14, .17), (.155, .23), (.14, .29),
                                            (.09, .34), (.06, .37), (.08, .39), (.05, .43), (.02, .47), (.001, .48)], seg=12, lm='yard')
        for hy in (.35, 1.3):
            bl.cyl(nm('pin'), M['iron'], (s * .99, hy, 8.12), .025, .12, seg=6, lm='yard')
            bl.box(nm('strap'), M['iron'], (s * 1.07, hy, 8.12), (.16, .04, .03), lm='yard')
    pl = bl.box(nm('plaque'), M['plaque'], (-1.40, 1.29, 8.441), (.34, .25, .02), lm='yard')   # QA #56: flush on the pillar
    rect_uv(pl)

    gate_wing(-1)
    gate_wing(1)

    # ---- tulsi vrindavan (sacred basil planter), left of the path
    tx, tz = -4.3, 5.4
    box(M['later'], (tx, .05, tz), (1.0, .1, 1.0), lm='yard', bevel=.02)
    box(M['lime'], (tx, .14, tz), (.88, .08, .88), lm='yard', bevel=.012)
    box(M['lime'], (tx, .5, tz), (.7, .64, .7), lm='yard', bevel=.01)
    for ax_ in (-1, 1):
        for az in (-1, 1):
            box(M['lime'], (tx + ax_ * .33, .5, tz + az * .33), (.1, .64, .1), lm='yard', bevel=.008)
    sweep(M['lime'], [(tx - .38, .18, tz - .38), (tx - .38, .18, tz + .38), (tx + .38, .18, tz + .38), (tx + .38, .18, tz - .38)],
          [(0, 0), (.03, 0), (.03, .025), (.015, .04), (0, .05)], closed=True, lm='yard')
    sweep(M['lime'], [(tx - .38, .8, tz - .38), (tx - .38, .8, tz + .38), (tx + .38, .8, tz + .38), (tx + .38, .8, tz - .38)],
          [(0, 0), (.02, 0), (.03, .02), (.05, .035), (.06, .06), (.06, .08), (0, .09)], closed=True, lm='yard')
    box(M['lime'], (tx, .905, tz), (.86, .03, .86), lm='yard', bevel=.01)
    # damp stain round the bottom
    skin(M['damp'], tx - .3, tx + .3, lambda u: .19, noisy(.34, .05, 71, 14), tz + .385, .006, seed=71, lm='yard')
    # soot-blackened lamp niche (arched) on the front
    arch = [(-.09, 0), (.09, 0)] + [(.09 * math.cos(a), .14 + .09 * math.sin(a)) for a in np.linspace(0, PI, 9)]
    K.outline(nm('niche'), M['soot'], arch, (tx, .36, tz + .356), (1, 0, 0), (0, 0, 1), .006, lm='yard')
    lathe(M['pot'], (tx, .365, tz + .33), [(.02, 0), (.035, .012), (.04, .025), (.03, .028)], seg=10, lm='yard', kind='vc')
    for ax_ in (-1, 1):
        for az in (-1, 1):
            lathe(M['lime'], (tx + ax_ * .32, .92, tz + az * .32), [(.055, 0), (.055, .04), (.04, .06), (.048, .09), (.03, .14), (.012, .19), (.001, .2)], seg=8, lm='yard')
    lathe(M['pot'], (tx, .92, tz), [(.16, 0), (.2, .05), (.21, .09), (.19, .1)], seg=14, lm='yard', kind='vc', cap_top=False)
    bl.cyl(nm('soil'), M['soil'], (tx, 1.0, tz), .19, .02, seg=14, lm='yard')
    # the tulsi: woody stems + clusters of small leaves
    rt = np.random.default_rng(77)
    stems = []
    for k in range(6):
        a = k * 1.05 + rt.uniform(-.3, .3)
        top = (tx + math.cos(a) * .14, 1.32 + rt.uniform(-.08, .1), tz + math.sin(a) * .14)
        mid = (tx + math.cos(a) * .06, 1.15, tz + math.sin(a) * .06)
        stems.append((mid, top))
        tube(M['teak'], [(tx, 1.0, tz), mid, top], [.014, .01, .005], seg=4, lm='yard')
    for k in range(34):
        mid, top = stems[k % 6]
        t = rt.uniform(.2, 1.15)
        p = (mid[0] + (top[0] - mid[0]) * t + rt.uniform(-.06, .06), mid[1] + (top[1] - mid[1]) * t + rt.uniform(-.03, .05),
             mid[2] + (top[2] - mid[2]) * t + rt.uniform(-.06, .06))
        s_ = rt.uniform(.04, .07)
        K.smooth(bl.sphere(nm('tl'), M['leaf'], p, (s_, s_ * .6, s_ * .8), seg=6, rings=4, rot=(rt.uniform(0, .6), rt.uniform(0, 6), 0), lm='yard'))
    # clay pots and a diya on the plinth
    clay_pot(tx + .33, .1, tz + .43, s=.45, lm='yard', soil=False)
    lathe(M['pot'], (tx - .28, .18, tz + .42), [(.025, 0), (.045, .015), (.05, .03), (.04, .033)], seg=10, lm='yard', kind='vc')
    K.hd(bl.sphere(nm('marigold'), bl.material('ex_marigold', color=(.55, .22, .03), kind='vc'), (tx - .12, .2, tz + .44), (.035, .025, .035), seg=6, rings=4, lm='yard'))
    K.hd(bl.sphere(nm('marigold'), bl.material('ex_marigold', color=(.55, .22, .03), kind='vc'), (tx - .05, .195, tz + .455), (.03, .022, .03), seg=6, rings=4, lm='yard'))

    # ---- clothes line with a forgotten white kurta and a dupatta (right side of yard)
    for x in (4.6, 8.3):
        tube(M['teak'], [(x, 0, 4.0), (x + .01, 1.0, 4.0), (x, 2.05, 4.0)], [.05, .045, .04], seg=8, lm='yard')
        box(M['teak'], (x, 1.98, 4.0), (.06, .06, .3), lm='yard', bevel=.008)
    pts = [(4.6 + 3.7 * t, 1.98 - .18 * math.sin(t * PI), 4.0) for t in np.linspace(0, 1, 13)]
    tube(M['wire'], pts, .006, seg=4, lm='yard')
    kx = 6.1
    ky = 1.98 - .18 * math.sin((kx - 4.6) / 3.7 * PI)
    verts, faces = [], []
    cols, rows = 9, 12
    for j in range(rows):
        for i in range(cols):
            u = i / (cols - 1) - .5
            v = j / (rows - 1)
            wid = .5 + .25 * (v < .25) * (1 - v / .25)
            x = kx + u * wid
            y = ky - .02 - v * 1.0 - .03 * math.cos(u * 9) * v
            z = 4.0 + .035 * math.sin(u * 9 + v * 4) + .05 * v * math.sin(v * 6)
            verts.append((x, y, z))
    for j in range(rows - 1):
        for i in range(cols - 1):
            a = j * cols + i
            faces.append((a, a + 1, a + cols + 1, a + cols))
    K.smooth(bl.mesh('kurta', M['cloth'], verts, faces, lm='yard', kind='vc'))
    dx = 7.4
    dy = 1.98 - .18 * math.sin((dx - 4.6) / 3.7 * PI)
    verts = []
    for j in range(rows):
        for i in range(3):
            verts.append((dx + (i - 1) * .14, dy - j * .11, 4.0 + .04 * math.sin(j * 1.3 + i)))
    faces = [(j * 3 + i, j * 3 + i + 1, j * 3 + i + 4, j * 3 + i + 3) for j in range(rows - 1) for i in range(2)]
    duppatta = bl.material('ex_dupatta', color=(.42, .1, .07), kind='vc', double=True)
    K.smooth(bl.mesh('dupatta', duppatta, verts, faces, lm='yard', kind='vc'))
    for x in (kx - .2, kx + .2, dx - .1, dx + .1):
        y = 1.98 - .18 * math.sin((x - 4.6) / 3.7 * PI)
        K.hd(bl.box(nm('peg'), M['teak'], (x, y - .02, 4.0), (.012, .07, .02), lm='yard'))

    # ---- grass tufts along the walls and house plinth (alpha cards, two crossed quads each)
    def tuft(x, z, s):
        for a in (0.3, 1.9):
            dx_, dz_ = math.cos(a) * .3 * s, math.sin(a) * .3 * s
            q = bl.mesh(nm('gt'), M['grass'], [(x - dx_, 0, z - dz_), (x + dx_, 0, z + dz_), (x + dx_, .55 * s, z + dz_), (x - dx_, .55 * s, z - dz_)],
                        [(0, 1, 2, 3)], lm='yard', kind='vc')
            me = q.data
            uvl = me.uv_layers['UVMap'].data
            for li, uv in zip(me.polygons[0].loop_indices, ((0, 0), (1, 0), (1, 1), (0, 1))):
                uvl[li].uv = uv
    for k in range(80):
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


# ---------------------------------------------------------------- lights for the bake (unchanged: runtime glows match)
def lights():
    bl.world((.022, .032, .046), 1.0)
    bl.sun((-6, 12, 8), (.6, .7, .92), .09, angle=.35)
    bl.point((-1.07, 2.22, .62), (1, .6, .28), 55, .05, 'door_lamp')
    bl.point((4.2, 2.33, .6), (1, .6, .28), 30, .05, 'side_lamp')
    bl.area((-3.29, 1.61, -.35), (1.2, 1.4), (-3.29, 1.4, 3), (1, .55, .25), 45, 'win_g')
    bl.area((1.23, 4.6, -.4), (.8, 1.0), (1.23, 4.3, 3), (1, .55, .25), 25, 'win_u')
    bl.point((-2.86, 3.3, 14.0), (1, .55, .25), 160, .1, 'street_lamp')
    bl.point((0, 2.4, -2.9), (1, .62, .3), 30, .1, 'foyer_spill')


SHOTS = {
    'gate': ((0, 1.62, 11.5), (0, 2.7, 0), 22),
    'door': ((1.2, 1.62, 3.0), (-.3, 1.6, 0), 20),
    'yard': ((-8.4, 1.62, 7.5), (-1.5, 1.6, 2.6), 20),
    'gateclose': ((.9, 1.55, 9.7), (-.5, 1.0, 8.12), 22),
    # extra QA angles (not shipped to the client)
    'eave': ((3.2, 1.62, 4.6), (4.6, 2.9, 2.5), 20),
    'tulsi': ((-2.6, 1.62, 7.2), (-4.3, .8, 5.4), 24),
}


def compress_normal_maps(q=int(os.environ.get('NQ', '74'))):
    """HD glb budget (<=12 MB): the exporter embeds the 1k normal JPEGs as-is (~0.5 MB each);
    re-save them at JPEG q~74 (visually identical at phone size) and point the materials there."""
    for im in bl.bpy.data.images:
        fp = bl.bpy.path.abspath(im.filepath or '')
        if 'assets_pbr' not in fp or not os.path.basename(fp).startswith('normal'):
            continue
        key = os.path.basename(os.path.dirname(fp))
        out = os.path.join(bl.TEX_DIR, f'pbrn_{key}_q{q}b.jpg')
        if not os.path.exists(out):
            src = Image.open(fp).convert('RGB')
            if key in ('gravel', 'mud_tracks'):      # small strips: 512 is plenty
                src = src.resize((512, 512), Image.LANCZOS)
            src.save(out, quality=q, optimize=True)
        im.filepath = out
        im.reload()
        im.name = f'{key}_normal'


def stats():
    tris = {'all': 0, 'hd_only': 0}
    for o in bl.bpy.context.scene.objects:
        if o.type != 'MESH':
            continue
        t = sum(len(p.vertices) - 2 for p in o.data.polygons)
        tris['all'] += t
        if o.get('hd_only'):
            tris['hd_only'] += t
    if os.environ.get('STATS'):
        import re
        g = {}
        for o in bl.bpy.context.scene.objects:
            if o.type == 'MESH':
                k = re.sub(r'\d+$', '', o.name) + ('*' if o.get('hd_only') else '')
                t = sum(len(p.vertices) - 2 for p in o.data.polygons)
                g[k] = (g.get(k, (0, 0))[0] + t, g.get(k, (0, 0))[1] + 1)
        for k, v in sorted(g.items(), key=lambda kv: -kv[1][0])[:40]:
            print(f'   {k:14s} {v[0]:6d} tris {v[1]:5d} obj')
    print(f"[tris] HD {tris['all']}  LIGHT {tris['all'] - tris['hd_only']}  (hd_only {tris['hd_only']})", flush=True)


if __name__ == '__main__':
    build_house()
    build_door()
    build_yard()
    lights()
    compress_normal_maps()
    stats()
    pv = os.path.join(bl.WORK, 'previews')
    os.makedirs(pv, exist_ok=True)
    if os.environ.get('PREVIEW', '1') == '1':
        want = os.environ.get('SHOTS', 'gate,door,yard,gateclose').split(',')
        for k in want:
            eye, look, lens = SHOTS[k]
            bl.preview(os.path.join(pv, f'hd_exterior_{k}.png'), eye, look, lens=lens, samples=int(os.environ.get('PSAMPLES', '0')) or None)
    if os.environ.get('BAKE', '1') == '1':
        LMS = int(os.environ.get('LM_SIZE', '2048'))
        bl.bake_and_export('exterior', lm_size={'house': LMS, 'yard': LMS}, samples=int(os.environ.get('SAMPLES', '0')) or 144)
