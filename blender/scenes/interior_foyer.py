import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..')); import bl
"""interior_foyer: the front hall of the farmhouse (inside face of the front wall at
z=-0.2 back to the wall at z=-5.38, x -5.57..5.57). Lights ON state, baked.

Run:  QUICK=1 python blender/scenes/interior_foyer.py   (iteration)
      python blender/scenes/interior_foyer.py           (final)
"""
import math
import numpy as np
import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(__file__))
import foyer_decals as DEC
import foyer_tex  # noqa: F401  registers foyer_lime / foyer_rug in textures.LIBRARY

SCENE = 'interior_foyer'
LM = 'foyer'
NOSH = 'foyer_noshadow'          # vc objects that must not cast shadows (lantern bodies)
PREV = os.path.join(bl.WORK, 'previews')
os.makedirs(PREV, exist_ok=True)
ONLY = os.environ.get('ONLY')    # e.g. ONLY=1 renders just preview 1

sc = bl.reset(threads=2)
bl.world(color=(0.010, 0.013, 0.022), strength=1.0)

# fresh copies of this scene's own textures (others are shared + cached)
for t in ('foyer_lime', 'foyer_rug', 'foyer_decals'):
    p = os.path.join(bl.TEX_DIR, t + '.jpg')
    if os.path.exists(p):
        os.remove(p)
DEC.build(os.path.join(bl.TEX_DIR, 'foyer_decals.jpg'))

# ------------------------------------------------------------------ materials
M = dict(
    floor=bl.material('fy_floor', tex='floor_tiles', meters=1.2, tint=(0.78, 0.72, 0.66)),
    wall=bl.material('fy_wall', tex='foyer_lime', meters=3.0),
    ceil=bl.material('fy_ceiling', tex='wood', meters=1.6),
    beam=bl.material('fy_beam', tex='wood_dark', meters=2.2),
    furn=bl.material('fy_furniture', tex='wood_dark', meters=1.0),
    furn_vc=bl.material('fy_furniture_vc', tex='wood_dark', meters=1.0, kind='vc'),
    rug=bl.material('fy_rug', tex='foyer_rug', meters=1.2),
    dec=bl.material('fy_decal', tex='foyer_decals', meters=1.0),
    dec_vc=bl.material('fy_decal_vc', tex='foyer_decals', meters=1.0, kind='vc'),
    paint=bl.material('fy_paint', color=(0.15, 0.24, 0.23), kind='vc'),        # faded green window joinery
    paint_lm=bl.material('fy_paint_lm', color=(0.15, 0.24, 0.23)),
    iron=bl.material('fy_iron', color=(0.035, 0.034, 0.033), kind='vc'),
    brass=bl.material('fy_brass', color=(0.42, 0.28, 0.09), kind='vc'),
    sofa=bl.material('fy_sofa', color=(0.22, 0.075, 0.06), kind='vc'),
    cushion=bl.material('fy_cushion', color=(0.46, 0.30, 0.10), kind='vc'),
    curtain=bl.material('fy_curtain', color=(0.42, 0.30, 0.22), kind='vc', double=True),
    sheet=bl.material('fy_sheet', color=(0.50, 0.48, 0.42), kind='vc'),
    paper=bl.material('fy_paper', color=(0.62, 0.56, 0.44), kind='vc'),
    ceramic=bl.material('fy_ceramic', color=(0.62, 0.60, 0.54), kind='vc'),
    black=bl.material('fy_black', color=(0.02, 0.02, 0.022), kind='vc'),
    marigold=bl.material('fy_marigold', color=(0.42, 0.17, 0.03), kind='vc'),
    trunk=bl.material('fy_trunk', color=(0.10, 0.16, 0.12), kind='vc'),
    web=bl.material('fy_web', color=(0.55, 0.55, 0.52), kind='vc'),
    glass=bl.material('fy_window_glass', emit=(0.045, 0.06, 0.085), strength=1.0),
    globe=bl.material('fy_lantern_glass', emit=(1.0, 0.56, 0.22), strength=4.0),
    flame=bl.material('fy_lantern_flame', emit=(1.0, 0.72, 0.36), strength=18.0),
)

objects_noshadow = []


def B(name, mat, c, s, rot=None, bevel=0.0, **kw):
    kw.setdefault('lm', LM)
    return bl.box(name, mat, c, s, rot=rot, bevel=bevel, **kw)


def CY(name, mat, c, r, h, seg=12, **kw):
    kw.setdefault('lm', LM)
    return bl.cyl(name, mat, c, r, h, seg=seg, **kw)


def ROD(name, mat, a, b, r, seg=6, **kw):
    kw.setdefault('lm', LM)
    return bl.rod(name, mat, a, b, r, seg=seg, **kw)


def SPH(name, mat, c, radii, seg=10, rings=6, **kw):
    kw.setdefault('lm', LM)
    return bl.sphere(name, mat, c, radii, seg=seg, rings=rings, **kw)


def V(*a):
    return np.array(a, float)


def quad(name, mat, pts, facing, uvrect=None, **kw):
    """Planar quad through 4 game points (bl, br, tr, tl seen from the front), flipped so
    its normal points along `facing`. uvrect = (u0, v0, u1, v1) sets explicit atlas UVs."""
    kw.setdefault('lm', LM)
    P = [V(*p) for p in pts]
    n = np.cross(P[1] - P[0], P[2] - P[0])
    uvs = None
    if uvrect:
        u0, v0, u1, v1 = uvrect
        uvs = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
    if np.dot(n, facing) < 0:
        P = P[::-1]
        if uvs:
            uvs = uvs[::-1]
    ob = bl.mesh(name, mat, [tuple(p) for p in P], [(0, 1, 2, 3)], uv=uvs is None, **kw)
    if uvs:
        set_uv(ob, {i: uvs[i] for i in range(4)})
    return ob


def set_uv(ob, per_vertex):
    me = ob.data
    if 'UVMap' not in me.uv_layers:
        me.uv_layers.new(name='UVMap')
    uvl = me.uv_layers['UVMap'].data
    for li, lp in enumerate(me.loops):
        uvl[li].uv = per_vertex[lp.vertex_index]


def wall_rect(name, mat, axis, coord, a0, a1, y0, y1, facing, **kw):
    """Axis-aligned wall rectangle. axis 'x': plane x=coord spanning z a0..a1; 'z': plane z=coord spanning x a0..a1."""
    if axis == 'x':
        pts = [(coord, y0, a0), (coord, y0, a1), (coord, y1, a1), (coord, y1, a0)]
    else:
        pts = [(a0, y0, coord), (a1, y0, coord), (a1, y1, coord), (a0, y1, coord)]
    return quad(name, mat, pts, facing, **kw)


def uvbox(name, mat, c, s, rot=None, faces=None, default=None, **kw):
    """Box with per-face atlas UVs. faces: {'+x': uvrect | None(omit), ...}; missing sides use `default`."""
    kw.setdefault('lm', LM)
    w, h, d = s
    ext = {0: w, 1: h, 2: d}
    verts, polys, uvmap = [], [], {}
    sides = {'+x': (0, 1), '-x': (0, -1), '+y': (1, 1), '-y': (1, -1), '+z': (2, 1), '-z': (2, -1)}
    for key, (ax, sg) in sides.items():
        rect = (faces or {}).get(key, default)
        if rect is None:
            continue
        nrm = np.zeros(3); nrm[ax] = sg
        up = np.array([0, 0, -1.0]) if ax == 1 else np.array([0, 1.0, 0])
        right = np.cross(-nrm, up)
        ra = ext[int(np.argmax(np.abs(right)))]
        ua = ext[int(np.argmax(np.abs(up)))]
        cen = nrm * ext[ax] / 2
        u0, v0, u1, v1 = rect
        base = len(verts)
        for (fr, fu), uvv in zip(((-1, -1), (1, -1), (1, 1), (-1, 1)), ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
            verts.append(cen + right * ra / 2 * fr + up * ua / 2 * fu)
            uvmap[len(verts) - 1] = uvv
        polys.append((base, base + 1, base + 2, base + 3))
    R = bl.grot(*(rot or (0, 0, 0)))
    C = bl.C
    # rotate in game space: R is blender-space; convert local game vec -> blender, rotate, back
    out = []
    for p in verts:
        b = R @ bl.gv(*p)
        out.append((b.x + c[0], b.z + c[1], -b.y + c[2]))
    ob = bl.mesh(name, mat, out, polys, uv=False, **kw)
    set_uv(ob, uvmap)
    return ob


def blocker(name, c, s):
    """Light blocker used only by the bake: a filled, extruded CURVE (not a mesh), so
    bake_and_export neither bakes nor exports it."""
    w, h, d = s
    cu = bpy.data.curves.new(name, 'CURVE')
    cu.dimensions = '2D'
    cu.fill_mode = 'BOTH'
    sp = cu.splines.new('POLY')
    sp.points.add(3)
    for i, (a, b) in enumerate(((-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2), (-w / 2, d / 2))):
        sp.points[i].co = (a, b, 0, 1)
    sp.use_cyclic_u = True
    cu.extrude = h / 2
    ob = bpy.data.objects.new(name, cu)
    ob.location = bl.gv(*c)          # curve local xy = game x, -z ; extrude along blender z = game y
    sc.collection.objects.link(ob)
    mat = bpy.data.materials.new(name + '_m')
    mat.use_nodes = True
    mat.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.02, 0.02, 0.02, 1)
    cu.materials.append(mat)
    return ob


def noshadow(ob):
    ob.visible_shadow = False
    return ob


# ------------------------------------------------------------------ room shell
X0, X1 = -5.425, 5.425          # side wall faces
ZF = -0.200                     # inside face of the front wall
ZB = -5.245                     # foyer face of the back wall
ZE = -5.50                      # stop: corridor belongs to interior_back
XO = 1.41                       # corridor opening half width (corridor wall faces)
YC = 2.95                       # ceiling
YO = 2.45                       # head of the corridor opening
DOOR = 0.75; YD = 2.38          # front door opening
WX0, WX1, WY0, WY1 = 2.32, 4.12, 0.89, 2.335   # window opening (mirrored at -x)

# floor (+ the first bit of the corridor floor)
quad('floor', M['floor'], [(X0, 0, ZF), (X1, 0, ZF), (X1, 0, ZB), (X0, 0, ZB)], (0, 1, 0))
quad('floor_corr', M['floor'], [(-XO, 0, ZB), (XO, 0, ZB), (XO, 0, ZE), (-XO, 0, ZE)], (0, 1, 0))
for x0, x1 in ((-DOOR, DOOR),):
    B('threshold', M['furn'], (0, 0.035, -0.11), (1.5, 0.07, 0.19), bevel=0.01)

# ceiling planks
quad('ceiling', M['ceil'], [(X0, YC, ZF), (X1, YC, ZF), (X1, YC, ZB), (X0, YC, ZB)], (0, -1, 0))

# side walls
wall_rect('wall_l', M['wall'], 'x', X0, ZB, ZF, 0, YC, (1, 0, 0))
wall_rect('wall_r', M['wall'], 'x', X1, ZB, ZF, 0, YC, (-1, 0, 0))
# back wall (two piers + band over the corridor opening)
wall_rect('wall_bl', M['wall'], 'z', ZB, X0, -XO, 0, YC, (0, 0, 1))
wall_rect('wall_br', M['wall'], 'z', ZB, XO, X1, 0, YC, (0, 0, 1))
wall_rect('wall_bh', M['wall'], 'z', ZB, -XO, XO, YO, YC, (0, 0, 1))
wall_rect('rev_l', M['wall'], 'x', -XO, ZE, ZB, 0, YO, (1, 0, 0))
wall_rect('rev_r', M['wall'], 'x', XO, ZE, ZB, 0, YO, (-1, 0, 0))
quad('rev_top', M['wall'], [(-XO, YO, ZB), (XO, YO, ZB), (XO, YO, ZE), (-XO, YO, ZE)], (0, -1, 0))
# front wall, inside face, with the door and two window openings
for sgn in (-1, 1):
    s = 'l' if sgn < 0 else 'r'
    xs = lambda a: a * sgn
    segs = [(DOOR, WX0, 0, YC), (WX1, X1, 0, YC), (WX0, WX1, 0, WY0), (WX0, WX1, WY1, YC)]
    for i, (a0, a1, y0, y1) in enumerate(segs):
        wall_rect(f'front_{s}{i}', M['wall'], 'z', ZF, min(xs(a0), xs(a1)), max(xs(a0), xs(a1)), y0, y1, (0, 0, -1))
    # window reveals (plaster returns into the wall thickness)
    for xx, f in ((WX0, 1), (WX1, -1)):
        wall_rect(f'wrev_{s}{xx}', M['wall'], 'x', xs(xx), ZF, -0.05, WY0, WY1, (f * sgn, 0, 0))
    quad(f'wrev_top_{s}', M['wall'], [(xs(WX0), WY1, ZF), (xs(WX1), WY1, ZF), (xs(WX1), WY1, -0.05), (xs(WX0), WY1, -0.05)], (0, -1, 0))
    # door reveal
    # QA: 4 mm inside the exterior wall's own reveal (x=+-.75) - the two were coplanar and z-fought
    wall_rect(f'drev_{s}', M['furn'], 'x', xs(DOOR - 0.004), ZF, -0.06, 0, YD, (-sgn, 0, 0))
wall_rect('front_top', M['wall'], 'z', ZF, -DOOR, DOOR, YD, YC, (0, 0, -1))
quad('drev_top', M['furn'], [(-DOOR, YD, ZF), (DOOR, YD, ZF), (DOOR, YD, -0.06), (-DOOR, YD, -0.06)], (0, -1, 0))

# ---- blockers (bake only): closes the box so only windows + door + corridor let light in
T = 0.25
blocker('bk_l', (X0 - T / 2 - 0.01, 1.5, -2.7), (T, 3.6, 6.0))
blocker('bk_r', (X1 + T / 2 + 0.01, 1.5, -2.7), (T, 3.6, 6.0))
blocker('bk_roof', (0, YC + T / 2 + 0.001, -4.0), (11.6, T, 9.0))
blocker('bk_floor', (0, -T / 2 - 0.002, -4.0), (11.6, T, 9.0))
blocker('bk_bl', (-(XO + 0.01 + (X1 - XO + .3) / 2), 1.5, ZB - .14), (X1 - XO + .3, 3.2, .26))
blocker('bk_br', (XO + 0.01 + (X1 - XO + .3) / 2, 1.5, ZB - .14), (X1 - XO + .3, 3.2, .26))
blocker('bk_bh', (0, (YO + YC) / 2 + .11, ZB - .14), (2 * XO + .1, YC - YO + .2, .26))
blocker('bk_cl', (-XO - .12, 1.5, -7.0), (.22, 3.2, 3.0))     # corridor walls (dark tunnel)
blocker('bk_cr', (XO + .12, 1.5, -7.0), (.22, 3.2, 3.0))
blocker('bk_ce', (0, 1.5, -8.6), (3.2, 3.2, .2))
for sgn in (-1, 1):
    blocker(f'bk_f1{sgn}', (sgn * (WX1 + 0.01 + (X1 - WX1 + .3) / 2), 1.5, -0.02), (X1 - WX1 + .3, 3.2, .34))
    blocker(f'bk_f2{sgn}', (sgn * (WX0 + DOOR) / 2, 1.5, -0.02), (WX0 - DOOR - 0.02, 3.2, .34))
    blocker(f'bk_f3{sgn}', (sgn * (WX0 + WX1) / 2, WY0 / 2 - 0.01, -0.02), (WX1 - WX0, WY0, .34))
    blocker(f'bk_f4{sgn}', (sgn * (WX0 + WX1) / 2, (WY1 + 3.2) / 2 + 0.01, -0.02), (WX1 - WX0, 3.2 - WY1, .34))
blocker('bk_f5', (0, (YD + 3.2) / 2 + 0.01, -0.02), (2 * DOOR - 0.02, 3.2 - YD, .34))

# ---- skirting, dado rail, cornice along the walls
def run_trim(tag, y, h, proud, mat, segs):
    """segs: list of (axis, coord, a0, a1, inward sign) wall runs."""
    for i, (ax, co, a0, a1, sg) in enumerate(segs):
        L = a1 - a0
        if ax == 'x':
            B(f'{tag}{i}', mat, (co + sg * proud / 2, y, (a0 + a1) / 2), (proud, h, L), bevel=min(.008, proud * .3))
        else:
            B(f'{tag}{i}', mat, ((a0 + a1) / 2, y, co + sg * proud / 2), (L, h, proud), bevel=min(.008, proud * .3))


runs_full = [('x', X0, ZB, ZF, 1), ('x', X1, ZB, ZF, -1),
             ('z', ZB, X0, -XO, 1), ('z', ZB, XO, X1, 1),
             ('z', ZF, -X1, -WX1, -1), ('z', ZF, -WX0, -DOOR, -1), ('z', ZF, DOOR, WX0, -1), ('z', ZF, WX1, X1, -1)]
runs_skirt = runs_full + [('z', ZF, -WX1, -WX0, -1), ('z', ZF, WX0, WX1, -1)]
run_trim('skirt', 0.07, 0.14, 0.022, M['furn'], runs_skirt)
run_trim('dado', 1.05, 0.045, 0.026, M['furn'], runs_full)
run_trim('cornice', YC - 0.04, 0.08, 0.045, M['furn'], runs_full + [('z', ZB, -XO, XO, 1), ('z', ZF, -WX1, -WX0, -1), ('z', ZF, WX0, WX1, -1), ('z', ZF, -DOOR, DOOR, -1)])

# ---- ceiling: two main beams along z, joists across x
for bx in (-2.75, 2.75):
    B(f'mainbeam{bx}', M['beam'], (bx, YC - 0.30, (ZF + ZB) / 2), (0.24, 0.26, ZF - ZB), bevel=0.02)
    for zz in (ZF - 0.25, ZB + 0.25):
        B(f'corbel{bx}{zz}', M['beam'], (bx, YC - 0.50, zz), (0.20, 0.16, 0.42), bevel=0.02)
JOISTS = [-0.70, -1.45, -2.20, -3.25, -4.00, -4.75]
for i, jz in enumerate(JOISTS):
    B(f'joist{i}', M['beam'], (0, YC - 0.085, jz), (X1 - X0, 0.17, 0.13), bevel=0.012)
# wall plates
for sgn in (-1, 1):
    B(f'plate{sgn}', M['beam'], (sgn * (X1 - 0.07), YC - 0.12, (ZF + ZB) / 2), (0.14, 0.12, ZF - ZB), bevel=0.01)

# ---- door: inside architrave (the door leaf is the exterior scene's dyn 'door_front')
AW = 0.13
for sgn in (-1, 1):
    B(f'arch_d{sgn}', M['furn'], (sgn * (DOOR + AW / 2 - 0.01), YD / 2 + 0.06, ZF - 0.018), (AW, YD + 0.12, 0.036), bevel=0.01)
    B(f'plinth_d{sgn}', M['furn'], (sgn * (DOOR + AW / 2 - 0.01), 0.11, ZF - 0.026), (AW + .02, 0.22, 0.052), bevel=0.008)
B('arch_dh', M['furn'], (0, YD + 0.12, ZF - 0.018), (2 * DOOR + 2 * AW + 0.04, 0.16, 0.036), bevel=0.01)
B('arch_dcap', M['furn'], (0, YD + 0.215, ZF - 0.03), (2 * DOOR + 2 * AW + 0.12, 0.04, 0.06), bevel=0.01)
B('door_stop_h', M['furn'], (0, YD - 0.02, -0.08), (2 * DOOR, 0.04, 0.04))

# ---- corridor opening architrave (foyer side)
for sgn in (-1, 1):
    B(f'arch_c{sgn}', M['furn'], (sgn * (XO + 0.07), YO / 2 + 0.07, ZB + 0.018), (0.15, YO + 0.14, 0.036), bevel=0.01)
    B(f'arch_cp{sgn}', M['furn'], (sgn * (XO + 0.075), 0.12, ZB + 0.026), (0.17, 0.24, 0.052), bevel=0.008)
B('arch_ch', M['furn'], (0, YO + 0.1, ZB + 0.018), (2 * XO + 0.30, 0.17, 0.036), bevel=0.01)
B('arch_ccap', M['furn'], (0, YO + 0.205, ZB + 0.03), (2 * XO + 0.38, 0.04, 0.06), bevel=0.01)

# ------------------------------------------------------------------ windows (inside)
def window(sgn):
    s = 'l' if sgn < 0 else 'r'
    cx = sgn * (WX0 + WX1) / 2
    W, H = WX1 - WX0, WY1 - WY0
    cy = (WY0 + WY1) / 2
    fz = -0.085                    # frame mid-plane
    fw = 0.07
    # outer frame (lm, painted)
    B(f'wf_l{s}', M['paint_lm'], (cx - W / 2 + fw / 2, cy, fz), (fw, H, 0.07), bevel=0.008)
    B(f'wf_r{s}', M['paint_lm'], (cx + W / 2 - fw / 2, cy, fz), (fw, H, 0.07), bevel=0.008)
    B(f'wf_t{s}', M['paint_lm'], (cx, WY1 - fw / 2, fz), (W, fw, 0.07), bevel=0.008)
    B(f'wf_b{s}', M['paint_lm'], (cx, WY0 + fw / 2, fz), (W, fw, 0.07), bevel=0.008)
    ty = WY1 - 0.38                # transom (fanlight above)
    B(f'wf_tr{s}', M['paint_lm'], (cx, ty, fz), (W - 2 * fw, 0.06, 0.07), bevel=0.006)
    B(f'wf_m{s}', M['paint_lm'], (cx, (WY0 + ty) / 2, fz - 0.005), (0.08, ty - WY0, 0.075), bevel=0.006)
    # glass (glow, does not block the moon)
    g = quad(f'glass_{s}', M['glass'], [(cx - W / 2, WY0, -0.06), (cx + W / 2, WY0, -0.06), (cx + W / 2, WY1, -0.06), (cx - W / 2, WY1, -0.06)], (0, 0, -1))
    noshadow(g)
    # glazing bars (vc): casements 2x3 panes each, fanlight 4 panes
    gz = -0.095
    for k in (-1, 1):
        ccx = cx + k * (W / 4)
        for yy in np.linspace(WY0, ty, 4)[1:-1]:
            B(f'gb_h{s}{k}{yy:.2f}', M['paint'], (ccx, yy, gz), (W / 2 - 0.1, 0.022, 0.03), kind='vc')
        B(f'gb_v{s}{k}', M['paint'], (ccx, (WY0 + ty) / 2, gz), (0.022, ty - WY0 - 0.08, 0.03), kind='vc')
    for xx in np.linspace(cx - W / 2, cx + W / 2, 5)[1:-1]:
        B(f'gb_f{s}{xx:.2f}', M['paint'], (xx, (ty + WY1) / 2, gz), (0.022, WY1 - ty - 0.1, 0.03), kind='vc')
    # iron security bars
    for xx in np.linspace(cx - W / 2 + 0.16, cx + W / 2 - 0.16, 7):
        ROD(f'bar_{s}{xx:.2f}', M['iron'], (xx, WY0, -0.15), (xx, WY1, -0.15), 0.008, kind='vc')
    B(f'bar_h{s}', M['iron'], (cx, (WY0 + ty) / 2 + .1, -0.15), (W - 0.02, 0.025, 0.008), kind='vc')
    # window board + architrave
    B(f'wboard_{s}', M['furn'], (cx, WY0 - 0.02, ZF - 0.06), (W + 0.24, 0.04, 0.32), bevel=0.01)
    B(f'wapron_{s}', M['furn'], (cx, WY0 - 0.09, ZF - 0.012), (W + 0.12, 0.10, 0.024), bevel=0.006)
    for xx in (cx - W / 2 - 0.055, cx + W / 2 + 0.055):
        B(f'warch_{s}{xx:.2f}', M['paint_lm'], (xx, (WY0 + WY1) / 2 + 0.03, ZF - 0.015), (0.11, H + 0.06, 0.03), bevel=0.008)
    B(f'warch_t{s}', M['paint_lm'], (cx, WY1 + 0.055, ZF - 0.015), (W + 0.22, 0.11, 0.03), bevel=0.008)
    # curtain rod + brackets + finials
    ry, rz = WY1 + 0.20, ZF - 0.13
    ROD(f'crod_{s}', M['brass'], (cx - W / 2 - 0.28, ry, rz), (cx + W / 2 + 0.28, ry, rz), 0.012, seg=8, kind='vc')
    for xx in (cx - W / 2 - 0.18, cx + W / 2 + 0.18):
        ROD(f'cbr_{s}{xx:.2f}', M['brass'], (xx, ry, ZF), (xx, ry, rz), 0.008, kind='vc')
    for xx in (cx - W / 2 - 0.30, cx + W / 2 + 0.30):
        SPH(f'cfin_{s}{xx:.2f}', M['brass'], (xx, ry, rz), 0.028, seg=8, rings=5, kind='vc')
    # faded curtains: two gathered panels; the left window's left panel has slipped off two rings
    for k in (-1, 1):
        pw = 0.5 if not (sgn < 0 and k < 0) else 0.62
        x_in = cx + k * (W / 2 - 0.30)
        x_out = cx + k * (W / 2 + 0.24)
        curtain(f'curt_{s}{k}', min(x_in, x_out), max(x_in, x_out), ry - 0.02, 0.06 if sgn > 0 else 0.12,
                rz - 0.02, droop=(sgn < 0 and k < 0), side=k)


def curtain(name, xa, xb, ytop, ybot, z, droop=False, side=1, nx=18, ny=9):
    verts, faces = [], []
    W = xb - xa
    for j in range(ny + 1):
        t = j / ny                       # 0 top .. 1 bottom
        for i in range(nx + 1):
            u = i / nx
            x = xa + W * u
            y = ytop + (ybot - ytop) * t
            amp = 0.035 + 0.03 * t
            zz = z - amp * (0.5 + 0.5 * math.sin(u * math.pi * 7 + 0.6 * side)) - 0.01 * t
            # gathered toward the wall side at the bottom (tied back look)
            if side < 0:
                x = xa + W * u * (1 - 0.35 * t * t)
            else:
                x = xb - W * (1 - u) * (1 - 0.35 * t * t)
            if droop:
                # slipped rings: inner top corner hangs lower
                y -= 0.22 * max(0, u - .45) / .55 * (1 - t) * (1 if side > 0 else 0) + 0.22 * max(0, .55 - u) / .55 * (1 - t) * (1 if side < 0 else 0) * 0
                y -= 0.18 * (u) * (1 - t)
            verts.append((x, y, zz))
    for j in range(ny):
        for i in range(nx):
            a = j * (nx + 1) + i
            faces.append((a, a + 1, a + nx + 2, a + nx + 1))
    ob = bl.mesh(name, M['curtain'], verts, faces, lm=LM)
    return ob


for sgn in (-1, 1):
    window(sgn)

# ------------------------------------------------------------------ rug (runner to the corridor)
def rug_h(x, z):
    h = 0.012
    # rucked fold near the corridor end, kicked corner near the door
    h += 0.035 * math.exp(-((z + 4.55) / 0.10) ** 2) * (0.6 + 0.4 * math.sin(x * 3))
    if z > -0.75 and x > 0.25:
        h += 0.05 * ((x - 0.25) / 0.32) ** 2 * ((z + 0.75) / 0.35)
    return h


bl.grid('rug', M['rug'], -0.57, -5.10, 0.57, -0.42, 6, 40, height=rug_h, lm=LM)
for zz, sgn in ((-0.42, 1), (-5.10, -1)):
    for i in range(18):
        x = -0.54 + i * 1.08 / 17
        ROD(f'fringe{zz}{i}', M['sheet'], (x, rug_h(x, zz), zz), (x + 0.01 * math.sin(i * 7), 0.004, zz + sgn * 0.06), 0.004, seg=3, kind='vc')

# ------------------------------------------------------------------ furniture helpers
def table(tag, x, z, w, d, h, drawer=True, mat=None, shelf=True):
    m = mat or M['furn']
    top = B(f'{tag}_top', m, (x, h - 0.024, z), (w, 0.048, d), bevel=0.012)
    B(f'{tag}_apron', m, (x, h - 0.12, z), (w - 0.08, 0.14, d - 0.08), bevel=0.006)
    for a in (-1, 1):
        for b in (-1, 1):
            lx, lz = x + a * (w / 2 - 0.06), z + b * (d / 2 - 0.06)
            # turned leg: square top block + tapered round shaft + bulb + foot
            B(f'{tag}_lb{a}{b}', M['furn_vc'], (lx, h - 0.16, lz), (0.065, 0.16, 0.065), kind='vc')
            CY(f'{tag}_ls{a}{b}', M['furn_vc'], (lx, (h - 0.24) / 2 + 0.05, lz), 0.026, h - 0.34, seg=8, r2=0.03, kind='vc')
            SPH(f'{tag}_lk{a}{b}', M['furn_vc'], (lx, h - 0.27, lz), (0.035, 0.03, 0.035), seg=8, rings=5, kind='vc')
            CY(f'{tag}_lf{a}{b}', M['furn_vc'], (lx, 0.04, lz), 0.024, 0.08, seg=8, r2=0.02, kind='vc')
    if shelf:
        B(f'{tag}_shelf', m, (x, 0.18, z), (w - 0.10, 0.025, d - 0.10))
    if drawer:
        B(f'{tag}_drawer', m, (x, h - 0.12, z + d / 2 - 0.035), (w * 0.5, 0.10, 0.012), bevel=0.004)
        SPH(f'{tag}_knob', M['brass'], (x, h - 0.12, z + d / 2 - 0.02), (0.018, 0.018, 0.014), seg=8, rings=4, kind='vc')
    return h


def lantern(tag, c, s=1.0, hang_to=None):
    """Brass + iron hurricane lantern; c = centre of the glass globe."""
    x, y, z = c
    p = lambda dx, dy, dz: (x + dx * s, y + dy * s, z + dz * s)
    parts = []
    k = dict(kind='vc', lm=NOSH)
    parts.append(CY(f'{tag}_tank', M['brass'], p(0, -0.125, 0), 0.085 * s, 0.05 * s, seg=14, r2=0.07 * s, **k))
    parts.append(CY(f'{tag}_tankb', M['iron'], p(0, -0.155, 0), 0.088 * s, 0.012 * s, seg=14, **k))
    parts.append(CY(f'{tag}_collar', M['brass'], p(0, -0.092, 0), 0.04 * s, 0.018 * s, seg=10, **k))
    parts.append(CY(f'{tag}_knob', M['brass'], p(0.05, -0.088, 0), 0.008 * s, 0.03 * s, seg=6, **k))
    g = SPH(f'{tag}_globe', M['globe'], p(0, -0.005, 0), (0.058 * s, 0.078 * s, 0.058 * s), seg=14, rings=9)
    f = SPH(f'{tag}_flame', M['flame'], p(0, -0.035, 0), (0.010 * s, 0.024 * s, 0.010 * s), seg=6, rings=4)
    noshadow(g); noshadow(f)
    parts.append(CY(f'{tag}_cap', M['iron'], p(0, 0.088, 0), 0.062 * s, 0.03 * s, seg=12, r2=0.035 * s, **k))
    parts.append(CY(f'{tag}_capt', M['iron'], p(0, 0.112, 0), 0.044 * s, 0.014 * s, seg=12, **k))
    parts.append(CY(f'{tag}_chim', M['iron'], p(0, 0.13, 0), 0.02 * s, 0.03 * s, seg=8, **k))
    for i in range(4):
        a = i * math.pi / 2 + math.pi / 4
        ca, sa = math.cos(a), math.sin(a)
        parts.append(ROD(f'{tag}_g{i}a', M['iron'], p(0.055 * ca, -0.09, 0.055 * sa), p(0.072 * ca, -0.005, 0.072 * sa), 0.0025 * s, seg=4, **k))
        parts.append(ROD(f'{tag}_g{i}b', M['iron'], p(0.072 * ca, -0.005, 0.072 * sa), p(0.05 * ca, 0.08, 0.05 * sa), 0.0025 * s, seg=4, **k))
    parts.append(ROD(f'{tag}_ring', M['iron'], p(-0.072, -0.005, 0), p(0.072, -0.005, 0), 0.002 * s, seg=4, **k))
    for sx in (-1, 1):   # side air tubes
        parts.append(ROD(f'{tag}_tube{sx}', M['brass'], p(sx * 0.085, -0.115, 0), p(sx * 0.085, 0.07, 0), 0.007 * s, seg=6, **k))
        parts.append(ROD(f'{tag}_tubet{sx}', M['brass'], p(sx * 0.085, 0.07, 0), p(sx * 0.04, 0.11, 0), 0.007 * s, seg=6, **k))
    # bail handle
    pts = [p(0.088 * math.cos(t), 0.07 + 0.13 * math.sin(t), 0) for t in np.linspace(0, math.pi, 9)]
    for i in range(8):
        parts.append(ROD(f'{tag}_bail{i}', M['iron'], pts[i], pts[i + 1], 0.0028 * s, seg=4, **k))
    top = p(0, 0.20, 0)
    if hang_to is not None:
        ROD(f'{tag}_chain', M['iron'], top, (top[0], hang_to, top[2]), 0.004, seg=4, kind='vc', lm=NOSH)
        CY(f'{tag}_hook', M['iron'], (top[0], hang_to + 0.01, top[2]), 0.02, 0.02, seg=6, kind='vc', lm=NOSH)
    return parts


# ------------------------------------------------------------------ photo console + lantern + portrait
PCX, PCZ, PCW, PCD, PCH = -1.34, -3.34, 0.72, 0.42, 0.988
table('pcon', PCX, PCZ, PCW, PCD, PCH)
# photograph frame on a stand, facing the door, tilted back
FX, FY, FZ = -1.10, 1.225, -3.30
TILT = -0.16
fw_, fh_ = 0.43, 0.50
fr = (TILT, 0, 0)


def tilted(dx, dy, dz):
    """point in the frame's local space (x right, y up, z out of the picture)."""
    ct, st = math.cos(TILT), math.sin(TILT)
    return (FX + dx, FY + dy * ct - dz * st, FZ + dy * st + dz * ct)


bw = 0.055
for nm, (dx, dy, w, h) in {'t': (0, fh_ / 2 - bw / 2, fw_, bw), 'b': (0, -fh_ / 2 + bw / 2, fw_, bw),
                            'l': (-fw_ / 2 + bw / 2, 0, bw, fh_ - 2 * bw), 'r': (fw_ / 2 - bw / 2, 0, bw, fh_ - 2 * bw)}.items():
    B(f'pframe_{nm}', M['furn'], tilted(dx, dy, 0), (w, h, 0.035), rot=fr, bevel=0.012)
    B(f'pframe_g{nm}', M['brass'], tilted(dx * 0.86 if nm in 'lr' else dx, dy * 0.9 if nm in 'tb' else dy, 0.018), (w if nm in 'tb' else 0.008, 0.008 if nm in 'tb' else h, 0.006), rot=fr, kind='vc')
B('pframe_back', M['furn'], tilted(0, 0, -0.012), (fw_ - 0.02, fh_ - 0.02, 0.012), rot=fr)
pu = DEC.uv('portrait')
iw, ih = fw_ - 2 * bw + 0.01, fh_ - 2 * bw + 0.01
quad('portrait', M['dec'], [tilted(-iw / 2, -ih / 2, 0.006), tilted(iw / 2, -ih / 2, 0.006), tilted(iw / 2, ih / 2, 0.006), tilted(-iw / 2, ih / 2, 0.006)],
     (0, math.sin(-TILT), math.cos(TILT)), uvrect=pu)
ROD('pframe_stand', M['furn_vc'], tilted(0, 0.05, -0.02), (FX, PCH, FZ - 0.17), 0.008, kind='vc')
# dried marigold garland on the frame (separate node so the game can hide it)
gparts = []
for i in range(29):
    t = i / 28
    ang = math.pi * (1.0 - t)
    dx = 0.19 * math.cos(ang)
    dy = 0.17 - 0.28 * math.sin(math.pi * t) ** 1.2 + 0.0 * t
    gparts.append(SPH(f'garland{i}', M['marigold'], tilted(dx, dy, 0.032 + 0.01 * math.sin(math.pi * t)), 0.018 + 0.004 * ((i * 7) % 3),
                      seg=6, rings=4, kind='vc', dyn='photo_garland', pivot=(FX, FY, FZ)))
garland = bl.join(gparts, 'photo_garland')
garland['dyn'] = 'photo_garland'
# brass plate with diya + ash, a matchbox
CY('pcon_plate', M['brass'], (-1.56, PCH + 0.006, -3.40), 0.10, 0.012, seg=16, kind='vc')
CY('pcon_diya', M['ceramic'], (-1.56, PCH + 0.025, -3.40), 0.035, 0.025, seg=10, r2=0.045, kind='vc')
B('pcon_match', M['paper'], (-1.20, PCH + 0.008, -3.20), (0.05, 0.016, 0.035), rot=(0, 0.5, 0), kind='vc')
# the main lantern hangs from the joist above (z -3.25)
LANT_A = (-1.37, 1.88, -3.25)
lantern('lantA', LANT_A, s=1.0, hang_to=YC - 0.17)

# ------------------------------------------------------------------ radio table + radio
RTX, RTZ = 2.99, -3.35
RTH = 0.968
table('rtab', RTX, RTZ, 1.0, 0.60, RTH)
B('rtab_doily', M['sheet'], (2.90, RTH + 0.002, -3.33), (0.74, 0.004, 0.42), kind='vc')
RX, RY, RZ = 2.88, RTH + 0.004, -3.33        # radio sits on the doily
rw, rh, rd = 0.62, 0.36, 0.28
B('radio_body', M['furn'], (RX, RY + rh / 2, RZ), (rw, rh, rd), bevel=0.03)
B('radio_top', M['furn'], (RX, RY + rh + 0.01, RZ), (rw + 0.02, 0.02, rd + 0.02), bevel=0.008)
B('radio_base', M['furn'], (RX, RY + 0.012, RZ), (rw + 0.03, 0.024, rd + 0.03), bevel=0.008)
fz = RZ + rd / 2 + 0.001
quad('radio_grille', M['dec'], [(RX - rw / 2 + 0.04, RY + 0.08, fz), (RX + 0.03, RY + 0.08, fz), (RX + 0.03, RY + rh - 0.04, fz), (RX - rw / 2 + 0.04, RY + rh - 0.04, fz)], (0, 0, 1), uvrect=DEC.uv('grille'))
for i in range(5):
    xx = RX - rw / 2 + 0.07 + i * 0.055
    B(f'radio_slat{i}', M['furn_vc'], (xx, RY + rh / 2 + 0.02, fz + 0.006), (0.012, rh - 0.13, 0.012), kind='vc')
quad('radio_dial', M['dec'], [(RX + 0.06, RY + 0.17, fz), (RX + rw / 2 - 0.04, RY + 0.17, fz), (RX + rw / 2 - 0.04, RY + rh - 0.05, fz), (RX + 0.06, RY + rh - 0.05, fz)], (0, 0, 1), uvrect=DEC.uv('dial'))
B('radio_dialrim', M['brass'], (RX + 0.06 + (rw / 2 - 0.10) / 2, RY + 0.17 - 0.006, fz + 0.004), (rw / 2 - 0.08, 0.008, 0.008), kind='vc')
for i, xx in enumerate((RX + 0.09, RX + 0.17, RX + 0.25)):
    CY(f'radio_knob{i}', M['black'], (xx, RY + 0.085, fz + 0.015), 0.022, 0.03, seg=10, rot=(math.pi / 2, 0, 0), kind='vc')
B('radio_badge', M['brass'], (RX - 0.12, RY + 0.055, fz + 0.003), (0.08, 0.016, 0.004), kind='vc')
# aerial wire up to a nail on the beam
ROD('radio_aerial', M['black'], (RX - rw / 2 + 0.02, RY + rh - 0.02, RZ - rd / 2), (2.20, 2.55, -3.32), 0.003, seg=3, kind='vc')
ROD('radio_aerial2', M['black'], (2.20, 2.55, -3.32), (2.66, YC - 0.29, -3.32), 0.003, seg=3, kind='vc')
# cold tea, saucer, spectacles case, letters
CY('tea_saucer', M['ceramic'], (3.32, RTH + 0.008, -3.18), 0.07, 0.01, seg=14, r2=0.06, kind='vc')
CY('tea_cup', M['ceramic'], (3.32, RTH + 0.05, -3.18), 0.04, 0.07, seg=12, r2=0.047, kind='vc')
CY('tea_in', M['furn_vc'], (3.32, RTH + 0.08, -3.18), 0.041, 0.004, seg=12, kind='vc')
B('letters', M['paper'], (2.62, RTH + 0.008, -3.15), (0.16, 0.012, 0.11), rot=(0, 0.3, 0), kind='vc')
B('letters2', M['paper'], (2.64, RTH + 0.02, -3.14), (0.15, 0.008, 0.10), rot=(0, -0.2, 0), kind='vc')

# ------------------------------------------------------------------ ledger desk (clerk's desk with pigeonholes)
LDX, LDZ, LDW, LDD, LDH = -3.02, -4.41, 1.02, 0.50, 1.068
table('ldesk', LDX, LDZ, LDW, LDD, LDH, shelf=True)
gz = LDZ - LDD / 2 + 0.09
B('ld_gal_back', M['furn'], (LDX, LDH + 0.16, LDZ - LDD / 2 + 0.01), (LDW, 0.32, 0.02))
B('ld_gal_top', M['furn'], (LDX, LDH + 0.33, gz - 0.03), (LDW + 0.02, 0.025, 0.2), bevel=0.006)
for i in range(6):
    xx = LDX - LDW / 2 + 0.01 + i * (LDW - 0.02) / 5
    B(f'ld_gal_v{i}', M['furn'], (xx, LDH + 0.16, gz - 0.03), (0.016, 0.32, 0.18))
B('ld_gal_h', M['furn'], (LDX, LDH + 0.16, gz - 0.03), (LDW, 0.014, 0.18))
rr = np.random.default_rng(7)
for i in range(5):
    for j in range(2):
        if rr.random() < 0.7:
            xx = LDX - LDW / 2 + 0.11 + i * (LDW - 0.02) / 5
            B(f'ld_ph{i}{j}', M['paper'], (xx + rr.uniform(-.03, .03), LDH + 0.06 + j * 0.16, gz - 0.03), (0.13, 0.08 + rr.uniform(0, .05), 0.14), rot=(0, 0, rr.uniform(-.25, .25)), kind='vc')
# the house ledger lying open (target 'note' at x -2.85, z -4.23)
LGX, LGY, LGZ, LGY_ = -2.88, LDH, -4.26, -0.16
LR = (0, LGY_, 0)
uvbox('ledger_block', M['dec_vc'], (LGX, LGY + 0.017, LGZ), (0.44, 0.034, 0.30), rot=LR,
      faces={'+y': None, '-y': None}, default=DEC.uv('pages'), kind='vc')
B('ledger_cover', M['sofa'], (LGX, LGY + 0.003, LGZ), (0.46, 0.006, 0.32), rot=LR, kind='vc')
uvbox('ledger_pages', M['dec'], (LGX, LGY + 0.036, LGZ), (0.44, 0.004, 0.30), rot=LR, faces={'+y': DEC.uv('ledger')}, default=None)
ROD('ledger_pen', M['black'], (-2.60, LDH + 0.008, -4.33), (-2.70, LDH + 0.008, -4.18), 0.005, seg=6, kind='vc')
CY('inkpot', M['black'], (-2.62, LDH + 0.03, -4.53), 0.03, 0.06, seg=10, r2=0.022, kind='vc')
# spectacles (two lens rims + bridge)
for sx in (-1, 1):
    CY(f'spec{sx}', M['brass'], (-3.25 + sx * 0.03, LDH + 0.005, -4.25), 0.022, 0.004, seg=10, kind='vc')
# small lantern on the desk, turned low
LANT_B = (-3.38, LDH + 0.16 * 0.82, -4.48)
lantern('lantB', LANT_B, s=0.82)
# calendar above the desk + nail
calc = (-3.02, 1.86, ZB + 0.004)
quad('calendar', M['dec'], [(calc[0] - 0.13, calc[1] - 0.195, calc[2]), (calc[0] + 0.13, calc[1] - 0.195, calc[2]), (calc[0] + 0.13, calc[1] + 0.195, calc[2]), (calc[0] - 0.13, calc[1] + 0.195, calc[2])], (0, 0, 1), uvrect=DEC.uv('calendar'))
B('calendar_strip', M['furn'], (calc[0], calc[1] + 0.2, ZB + 0.006), (0.27, 0.02, 0.01), kind='vc')
# papers fallen on the floor
for i, (x, z, a) in enumerate(((-2.55, -3.95, 0.4), (-2.30, -3.70, -0.7), (-3.30, -3.88, 1.2))):
    quad(f'floorpaper{i}', M['dec'], [(x - .1 * math.cos(a) + .14 * math.sin(a), 0.003, z + .1 * math.sin(a) + .14 * math.cos(a)),
                                      (x + .1 * math.cos(a) + .14 * math.sin(a), 0.003, z - .1 * math.sin(a) + .14 * math.cos(a)),
                                      (x + .1 * math.cos(a) - .14 * math.sin(a), 0.003, z - .1 * math.sin(a) - .14 * math.cos(a)),
                                      (x - .1 * math.cos(a) - .14 * math.sin(a), 0.003, z + .1 * math.sin(a) - .14 * math.cos(a))],
         (0, 1, 0), uvrect=DEC.uv('paper' if i else 'newspaper'))

# ------------------------------------------------------------------ sofa (3.29,-4.54)
SX, SZ = 3.30, -4.50
SW, SD = 1.90, 0.64
for a in (-1, 1):
    for b in (-1, 1):
        CY(f'sofa_leg{a}{b}', M['furn_vc'], (SX + a * (SW / 2 - 0.06), 0.07, SZ + b * (SD / 2 - 0.06)), 0.028, 0.14, seg=8, r2=0.022, kind='vc')
B('sofa_rail', M['furn'], (SX, 0.20, SZ), (SW - 0.02, 0.12, SD - 0.02), bevel=0.012)
B('sofa_seat', M['sofa'], (SX, 0.33, SZ + 0.03), (SW - 0.22, 0.15, SD - 0.12), bevel=0.04, kind='vc')
B('sofa_back', M['sofa'], (SX, 0.66, SZ - SD / 2 + 0.11), (SW - 0.22, 0.52, 0.14), rot=(-0.10, 0, 0), bevel=0.04, kind='vc')
B('sofa_backrail', M['furn'], (SX, 0.95, SZ - SD / 2 + 0.06), (SW, 0.07, 0.08), bevel=0.015)
for a in (-1, 1):
    ax = SX + a * (SW / 2 - 0.055)
    B(f'sofa_arm{a}', M['furn'], (ax, 0.64, SZ + 0.02), (0.10, 0.05, SD - 0.02), bevel=0.015)
    B(f'sofa_armp{a}', M['sofa'], (ax, 0.45, SZ + 0.0), (0.09, 0.30, SD - 0.12), bevel=0.02, kind='vc')
    CY(f'sofa_armpost{a}', M['furn_vc'], (ax, 0.45, SZ + SD / 2 - 0.05), 0.03, 0.40, seg=8, kind='vc')
    B(f'sofa_side{a}', M['furn'], (ax, 0.62, SZ - SD / 2 + 0.06), (0.08, 0.66, 0.08), bevel=0.012)
# cushions: one squashed, one fallen on the floor
SPH('cushion1', M['cushion'], (2.78, 0.58, -4.62), (0.21, 0.17, 0.07), seg=12, rings=8, rot=(-0.35, 0.15, 0.1), kind='vc')
SPH('cushion2', M['cushion'], (3.66, 0.56, -4.60), (0.21, 0.16, 0.07), seg=12, rings=8, rot=(-0.45, -0.1, -0.25), kind='vc')
SPH('cushion3', M['sofa'], (2.05, 0.07, -3.92), (0.20, 0.06, 0.17), seg=12, rings=8, rot=(0.05, 0.6, 0), kind='vc')
# dust sheet half pulled off, crumpled over the right arm and onto the floor
def sheet_h(x, z):
    return 0.012 + 0.09 * abs(math.sin(x * 9.0 + z * 4)) * math.exp(-((x - 4.55) ** 2 / 0.06 + (z + 4.3) ** 2 / 0.12)) \
        + 0.05 * math.exp(-((x - 4.42) ** 2 / 0.02 + (z + 3.95) ** 2 / 0.02))


bl.grid('dustsheet', M['sheet'], 4.30, -4.85, 4.95, -3.70, 9, 12, height=sheet_h, lm=LM, kind='vc')
drape = []
for j in range(6):
    for i in range(8):
        u, t = i / 7, j / 5
        x = SX + SW / 2 - 0.02 + 0.10 * t + 0.02 * math.sin(u * 13)
        y = 0.68 - 0.6 * t * t
        z = SZ - SD / 2 + 0.04 + u * (SD - 0.02)
        x += 0.12 * t
        drape.append((x, max(y, 0.02), z))
dfaces = [(j * 8 + i, j * 8 + i + 1, (j + 1) * 8 + i + 1, (j + 1) * 8 + i) for j in range(5) for i in range(7)]
bl.mesh('sheet_drape', M['sheet'], drape, dfaces, lm=LM, kind='vc')
# farmhouse photo above the sofa
def framed(tag, c, w, h, region, depth=0.03, mat=None):
    x, y, z = c
    bw = 0.04
    m = mat or M['furn']
    for nm, (dx, dy, ww, hh) in {'t': (0, h / 2 - bw / 2, w, bw), 'b': (0, -h / 2 + bw / 2, w, bw), 'l': (-w / 2 + bw / 2, 0, bw, h - 2 * bw), 'r': (w / 2 - bw / 2, 0, bw, h - 2 * bw)}.items():
        B(f'{tag}_{nm}', m, (x + dx, y + dy, z + depth / 2), (ww, hh, depth), bevel=0.008)
    iw, ih = w - 2 * bw + 0.005, h - 2 * bw + 0.005
    quad(f'{tag}_pic', M['dec'], [(x - iw / 2, y - ih / 2, z + 0.01), (x + iw / 2, y - ih / 2, z + 0.01), (x + iw / 2, y + ih / 2, z + 0.01), (x - iw / 2, y + ih / 2, z + 0.01)], (0, 0, 1), uvrect=DEC.uv(region))


framed('house_photo', (3.30, 1.70, ZB), 0.44, 0.55, 'house')
ROD('house_photo_cord', M['black'], (3.12, 1.98, ZB + 0.01), (3.30, 2.12, ZB + 0.01), 0.002, seg=3, kind='vc')
ROD('house_photo_cord2', M['black'], (3.48, 1.98, ZB + 0.01), (3.30, 2.12, ZB + 0.01), 0.002, seg=3, kind='vc')
framed('elder_photo', (-4.42, 1.78, ZB), 0.30, 0.38, 'elder')
# a pale rectangle where a picture used to hang (taken in a hurry) + its nail
B('ghost_nail', M['iron'], (-1.95, 1.98, ZB + 0.01), (0.008, 0.008, 0.02), kind='vc')

# wall-bracket lantern on the back wall, left of the farmhouse photo
LANT_C = (2.30, 1.78, ZB + 0.20)
lantern('lantC', LANT_C, s=0.85)
B('lantC_plate', M['iron'], (LANT_C[0], LANT_C[1] + 0.09, ZB + 0.01), (0.07, 0.18, 0.02), kind='vc', lm=NOSH)
ROD('lantC_arm', M['iron'], (LANT_C[0], LANT_C[1] + 0.17, ZB + 0.02), (LANT_C[0], LANT_C[1] + 0.17, LANT_C[2]), 0.008, kind='vc', lm=NOSH)
ROD('lantC_arm2', M['iron'], (LANT_C[0], LANT_C[1] + 0.0, ZB + 0.02), (LANT_C[0], LANT_C[1] + 0.17, LANT_C[2] - 0.08), 0.006, kind='vc', lm=NOSH)
ROD('lantC_hook', M['iron'], (LANT_C[0], LANT_C[1] + 0.17, LANT_C[2]), (LANT_C[0], LANT_C[1] + 0.21, LANT_C[2]), 0.005, kind='vc', lm=NOSH)

# ------------------------------------------------------------------ bookshelf (-4.75,-2.68)
BX0, BX1 = -5.00, -4.48            # back .. front
BZ0, BZ1 = -3.93, -1.57
BH = 2.18
bcx, bcz = (BX0 + BX1) / 2, (BZ0 + BZ1) / 2
bd = BX1 - BX0
B('bs_back', M['furn'], (BX0 + 0.01, BH / 2, bcz), (0.02, BH, BZ1 - BZ0))
for zz in (BZ0 + 0.02, BZ1 - 0.02, bcz):
    B(f'bs_side{zz:.2f}', M['furn'], (bcx, BH / 2, zz), (bd, BH, 0.04 if zz != bcz else 0.03), bevel=0.006)
B('bs_top', M['furn'], (bcx + 0.01, BH + 0.02, bcz), (bd + 0.06, 0.04, BZ1 - BZ0 + 0.08), bevel=0.01)
B('bs_crown', M['furn'], (bcx + 0.02, BH + 0.07, bcz), (bd + 0.08, 0.06, BZ1 - BZ0 + 0.1), bevel=0.015)
B('bs_plinth', M['furn'], (bcx + 0.005, 0.05, bcz), (bd + 0.01, 0.10, BZ1 - BZ0), bevel=0.006)
SHELVES = [0.10, 0.50, 0.90, 1.30, 1.70, 2.10]
for i, yy in enumerate(SHELVES[1:-1]):
    B(f'bs_shelf{i}', M['furn'], (bcx, yy, bcz), (bd - 0.01, 0.025, BZ1 - BZ0 - 0.04), bevel=0.004)
books = np.random.default_rng(2016)
nb = 0
for si in range(len(SHELVES) - 1):
    y0 = SHELVES[si] + (0.0125 if si else 0.0)
    space = SHELVES[si + 1] - y0 - 0.03
    for bay in ((BZ0 + 0.04, bcz - 0.015), (bcz + 0.015, BZ1 - 0.04)):
        z = bay[0] + 0.01
        lean = 0
        while z < bay[1] - 0.03:
            r = books.random()
            if r < 0.07:                    # a gap where books were pulled out
                z += books.uniform(0.06, 0.18)
                continue
            if r < 0.13 and z < bay[1] - 0.25:   # a flat stack
                for k in range(books.integers(2, 5)):
                    th = books.uniform(0.025, 0.05)
                    w_, d_ = books.uniform(0.15, 0.22), books.uniform(0.13, 0.17)
                    i = int(books.integers(DEC.SPINES))
                    uvbox(f'book{nb}', M['dec_vc'], (BX1 - 0.02 - d_ / 2, y0 + th / 2 + k * th, z + w_ / 2), (d_, th, w_),
                          rot=(0, books.uniform(-.1, .1), 0), faces={'+x': DEC.spine_uv(i), '-x': None}, default=DEC.spine_uv(i, 'cover'), kind='vc')
                    nb += 1
                z += 0.24
                continue
            th = books.uniform(0.022, 0.06)
            hh = min(space, books.uniform(0.20, 0.33))
            dd = books.uniform(0.14, 0.22)
            i = int(books.integers(DEC.SPINES))
            tilt = 0.0
            if books.random() < 0.12:
                tilt = books.uniform(0.15, 0.3)
            zc = z + th / 2 + math.sin(tilt) * hh / 2
            uvbox(f'book{nb}', M['dec_vc'], (BX1 - 0.015 - dd / 2 - books.uniform(0, .03), y0 + hh / 2 * math.cos(tilt), zc), (dd, hh, th),
                  rot=(-tilt, 0, 0), faces={'+x': DEC.spine_uv(i), '-x': None, '+z': DEC.spine_uv(i, 'cover'), '-z': DEC.spine_uv(i, 'cover')},
                  default=DEC.spine_uv(i, 'pages'), kind='vc')
            nb += 1
            z += th + 0.002 + math.sin(tilt) * hh
# a few books dropped on the floor, one open face-down
for k, (x, z, a) in enumerate(((-4.15, -2.20, .5), (-4.05, -2.45, 1.4), (-3.95, -1.95, 2.2))):
    i = (k * 11) % DEC.SPINES
    uvbox(f'floorbook{k}', M['dec_vc'], (x, 0.017, z), (0.16, 0.034, 0.23), rot=(0, a, 0),
          faces={'+y': DEC.spine_uv(i, 'cover'), '-y': None}, default=DEC.spine_uv(i, 'pages'), kind='vc')
B('openbook', M['paper'], (-3.85, 0.02, -2.75), (0.30, 0.03, 0.22), rot=(0, 0.3, 0.12), kind='vc')
# brass pot + rolled papers on top of the shelf
CY('bs_pot', M['brass'], (-4.75, BH + 0.17, -3.55), 0.09, 0.16, seg=12, r2=0.05, kind='vc')
for k in range(3):
    ROD(f'bs_roll{k}', M['paper'], (-4.85, BH + 0.12 + k * .035, -2.4 + k * 0.05), (-4.62, BH + 0.12 + k * .035, -2.1 + k * 0.02), 0.03, seg=8, kind='vc')

# ------------------------------------------------------------------ wall clock (stopped) on the right wall
CKX, CKY, CKZ = X1, 1.95, -3.45
B('clock_case', M['furn'], (CKX - 0.075, CKY - 0.12, CKZ), (0.15, 0.78, 0.38), bevel=0.02)
B('clock_crown', M['furn'], (CKX - 0.085, CKY + 0.30, CKZ), (0.17, 0.08, 0.44), bevel=0.02)
B('clock_foot', M['furn'], (CKX - 0.085, CKY - 0.53, CKZ), (0.17, 0.05, 0.30), bevel=0.015)
quad('clock_face', M['dec'], [(CKX - 0.152, CKY - 0.03, CKZ + 0.15), (CKX - 0.152, CKY - 0.03, CKZ - 0.15), (CKX - 0.152, CKY + 0.27, CKZ - 0.15), (CKX - 0.152, CKY + 0.27, CKZ + 0.15)], (-1, 0, 0), uvrect=DEC.uv('clock'))
quad('clock_glass', M['black'], [(CKX - 0.152, CKY - 0.48, CKZ + 0.13), (CKX - 0.152, CKY - 0.48, CKZ - 0.13), (CKX - 0.152, CKY - 0.07, CKZ - 0.13), (CKX - 0.152, CKY - 0.07, CKZ + 0.13)], (-1, 0, 0), kind='vc')
ROD('clock_pend', M['brass'], (CKX - 0.155, CKY - 0.08, CKZ), (CKX - 0.155, CKY - 0.36, CKZ + 0.01), 0.004, seg=4, kind='vc')
CY('clock_bob', M['brass'], (CKX - 0.158, CKY - 0.38, CKZ + 0.012), 0.04, 0.008, seg=12, rot=(0, 0, math.pi / 2), kind='vc')

# ------------------------------------------------------------------ jhoola (wooden swing) near the right window
JX, JZ, JY = 4.62, -1.825, 0.46
jparts = []
jk = dict(kind='vc', dyn='jhoola', pivot=(JX, YC - 0.17, JZ))
jparts.append(B('jhoola_seat', M['furn_vc'], (JX, JY, JZ), (0.62, 0.06, 1.25), bevel=0.012, **jk))
for zz in (-0.58, 0.58):
    jparts.append(B(f'jhoola_end{zz}', M['brass'], (JX, JY + 0.035, JZ + zz), (0.64, 0.02, 0.04), **jk))
for a in (-1, 1):
    jparts.append(B(f'jhoola_rail{a}', M['furn_vc'], (JX + a * 0.30, JY + 0.12, JZ), (0.03, 0.03, 1.15), **jk))
    for k in range(7):
        zz = JZ - 0.5 + k * (1.0 / 6)
        jparts.append(CY(f'jhoola_sp{a}{k}', M['furn_vc'], (JX + a * 0.30, JY + 0.07, zz), 0.008, 0.09, seg=5, **jk))
for a in (-1, 1):
    for b in (-1, 1):
        jparts.append(ROD(f'jhoola_ch{a}{b}', M['brass'], (JX + a * 0.28, JY + 0.03, JZ + b * 0.56), (JX + a * 0.10, YC - 0.17, JZ + b * 0.375), 0.007, seg=5, **jk))
jh = bl.join(jparts, 'jhoola')
jh['dyn'] = 'jhoola'
for zz in (-0.375, 0.375):
    CY(f'jhoola_hook{zz}', M['iron'], (JX, YC - 0.19, JZ + zz), 0.03, 0.04, seg=8, kind='vc')
    B(f'jhoola_hb{zz}', M['iron'], (JX, YC - 0.172, JZ + zz), (0.26, 0.02, 0.03), kind='vc')

# ------------------------------------------------------------------ by the door: umbrella stand, chappals
CY('ustand', M['brass'], (1.22, 0.24, -0.48), 0.13, 0.48, seg=14, r2=0.11, kind='vc')
CY('ustand_rim', M['brass'], (1.22, 0.49, -0.48), 0.12, 0.02, seg=14, kind='vc')
for k, (dx, dz, ln) in enumerate(((0.04, 0.03, 0.95), (-0.05, -0.02, 0.88))):
    top = (1.22 + dx * 3, 0.95, -0.48 + dz * 3)
    # QA: shaft reaches the handle (it stopped at y .90, leaving the hook floating 5 cm above)
    CY(f'umb{k}', M['black'], ((1.22 + dx + top[0]) / 2, 0.585, (-0.48 + dz + top[2]) / 2), 0.035, 0.77, seg=8, r2=0.012, kind='vc',
       rot=(dz * 2, 0, -dx * 2))
    pts = [(top[0] + 0.05 * (1 - math.cos(t)), top[1] + 0.06 * math.sin(t), top[2]) for t in np.linspace(0, math.pi, 6)]
    for i in range(5):
        ROD(f'umb_h{k}{i}', M['furn_vc'], pts[i], pts[i + 1], 0.009, seg=5, kind='vc')
# one umbrella left open to dry on the floor, half under the window
bl.mesh('umb_open', M['black'], [(3.7, 0.30, -0.75)] + [(3.7 + 0.48 * math.cos(a), 0.06 + 0.03 * (i % 2), -0.75 + 0.48 * math.sin(a)) for i, a in enumerate(np.linspace(0, 2 * math.pi, 17)[:-1])],
        [(0, i + 1, (i + 1) % 16 + 1) for i in range(16)], lm=LM, kind='vc')
for k, (x, z, a) in enumerate(((0.98, -0.62, .3), (1.12, -0.70, .1), (-1.12, -0.60, -.4), (-0.98, -0.72, 2.6))):
    B(f'chappal{k}', M['furn_vc'], (x, 0.008, z), (0.10, 0.016, 0.26), rot=(0, a, 0), bevel=0.004, kind='vc')
    B(f'chappal_s{k}', M['sofa'], (x, 0.022, z), (0.105, 0.012, 0.03), rot=(0, a, 0), kind='vc')

# ------------------------------------------------------------------ chair by the left window, shawl over it
def chair(tag, x, z, yaw):
    c, s_ = math.cos(yaw), math.sin(yaw)
    P = lambda dx, dy, dz: (x + dx * c + dz * s_, dy, z - dx * s_ + dz * c)
    R = (0, yaw, 0)
    B(f'{tag}_seat', M['furn'], P(0, 0.45, 0), (0.46, 0.04, 0.44), rot=R, bevel=0.01)
    for a in (-1, 1):
        for b in (-1, 1):
            h = 0.45 if b > 0 else 1.0
            B(f'{tag}_leg{a}{b}', M['furn_vc'], P(a * 0.20, h / 2, b * 0.19), (0.04, h, 0.04), rot=R, kind='vc')
        B(f'{tag}_arm{a}', M['furn_vc'], P(a * 0.22, 0.66, 0.0), (0.05, 0.03, 0.46), rot=R, kind='vc')
        B(f'{tag}_armp{a}', M['furn_vc'], P(a * 0.22, 0.56, 0.19), (0.03, 0.2, 0.03), rot=R, kind='vc')
    for yy in (0.72, 0.96):
        B(f'{tag}_br{yy}', M['furn_vc'], P(0, yy, -0.19), (0.40, 0.06, 0.02), rot=R, kind='vc')
    for k in range(4):
        B(f'{tag}_sl{k}', M['furn_vc'], P(-0.12 + k * 0.08, 0.84, -0.19), (0.025, 0.2, 0.015), rot=R, kind='vc')
    for b in (-1, 1):
        B(f'{tag}_str{b}', M['furn_vc'], P(0, 0.16, b * 0.19), (0.36, 0.025, 0.025), rot=R, kind='vc')
    return P


P = chair('chair', -4.62, -0.80, 0.75)
# shawl draped over the chair back
sh_v, sh_f = [], []
for j in range(5):
    for i in range(7):
        u, t = i / 6 - .5, j / 4
        dx = u * 0.5
        if t < .4:
            p = P(dx, 1.0 - 0.0 * t + 0.01, -0.19 + 0.10 * (t / .4) - 0.05)
            p = (p[0], 1.0 + 0.02 - 0.3 * max(0, t - .2), p[2])
        p = P(dx, 1.02 - 0.55 * t, -0.24 + (0.12 if t < .5 else 0.10) * math.sin(t * math.pi) + 0.02 * math.sin(i * 1.7))
        sh_v.append(p)
sh_f = [(j * 7 + i, j * 7 + i + 1, (j + 1) * 7 + i + 1, (j + 1) * 7 + i) for j in range(4) for i in range(6)]
bl.mesh('shawl', M['cushion'], sh_v, sh_f, lm=LM, kind='vc')

# ------------------------------------------------------------------ tin trunk, open, clothes spilling (left of corridor)
TX, TZ = -2.05, -4.92
B('trunk', M['trunk'], (TX, 0.17, TZ), (0.72, 0.34, 0.40), bevel=0.01, kind='vc')
B('trunk_in', M['furn_vc'], (TX, 0.343, TZ), (0.68, 0.01, 0.36), kind='vc')   # QA: was coplanar with the trunk top (z-fight)
B('trunk_lid', M['trunk'], (TX, 0.52, TZ - 0.24), (0.72, 0.38, 0.05), rot=(0.22, 0, 0), bevel=0.01, kind='vc')
for xx in (TX - 0.30, TX + 0.30):
    B(f'trunk_band{xx:.2f}', M['brass'], (xx, 0.17, TZ), (0.03, 0.345, 0.405), kind='vc')
B('trunk_lock', M['brass'], (TX, 0.30, TZ + 0.205), (0.06, 0.07, 0.01), kind='vc')


def clothes_h(x, z):
    return 0.33 + 0.08 * math.exp(-((x - TX) ** 2 / 0.05 + (z - TZ) ** 2 / 0.03)) + 0.03 * math.sin(x * 23) * math.cos(z * 17)


bl.grid('trunk_clothes', M['curtain'], TX - 0.32, TZ - 0.16, TX + 0.32, TZ + 0.16, 8, 4, height=clothes_h, lm=LM, kind='vc')
spill = [(TX + 0.15 + 0.35 * u, 0.33 * (1 - u) ** 2 + 0.01 + 0.02 * math.sin(v * 7), TZ + 0.2 + 0.25 * u * u + (v - .5) * 0.3) for u in np.linspace(0, 1, 6) for v in np.linspace(0, 1, 4)]
bl.mesh('trunk_spill', M['sheet'], spill, [(j * 4 + i, j * 4 + i + 1, (j + 1) * 4 + i + 1, (j + 1) * 4 + i) for j in range(5) for i in range(3)], lm=LM, kind='vc')

# ------------------------------------------------------------------ cobwebs in the upper corners
web_r = np.random.default_rng(3)
for k, (cx_, cz_, sx_, sz_) in enumerate(((X0, ZF, 1, -1), (X1, ZB, -1, 1), (X0, ZB, 1, 1), (X1, ZF, -1, -1))):
    for i in range(7):
        a = web_r.uniform(0.2, 1.3)
        b = web_r.uniform(0.15, 0.6)
        ROD(f'web{k}_{i}', M['web'], (cx_ + sx_ * a * 0.5, YC - 0.09, cz_ + sz_ * 0.02), (cx_ + sx_ * 0.02, YC - 0.09 - b * 0.6, cz_ + sz_ * a * 0.4), 0.0012, seg=3, kind='vc')

# ------------------------------------------------------------------ lights (lights ON state)
LIGHTS = []


def P_(name, c, col, power, radius=0.03):
    bl.point(c, color=col, power=power, radius=radius, name=name)
    LIGHTS.append((name, c, col, power))


# main hurricane lantern over the photograph (foyerGlow)
P_('lantern_photo', (LANT_A[0], LANT_A[1] - 0.02, LANT_A[2]), (1.0, 0.60, 0.28), 70, 0.03)
# small lantern on the ledger desk, wick turned low
P_('lantern_ledger', (LANT_B[0], LANT_B[1] - 0.015, LANT_B[2]), (1.0, 0.55, 0.24), 16, 0.025)
# wall-bracket lantern by the sofa (back wall)
P_('lantern_sofa', (LANT_C[0], LANT_C[1] - 0.015, LANT_C[2]), (1.0, 0.58, 0.26), 24, 0.025)
# spill from the hall lantern (interior_back's hallGlow at -1.285,2.06,-6.21)
P_('hall_spill', (-1.285, 2.06, -6.21), (1.0, 0.62, 0.32), 35, 0.05)
# warm porch lamp outside the front door (exterior 'warm' light) leaking through the door
P_('porch_spill', (-1.15, 2.1, 0.68), (1.0, 0.68, 0.38), 25, 0.05)
# cold moonlight through the front windows and the door
bl.sun(direction_to=(0.35, 0.75, 1.0), color=(0.55, 0.66, 0.90), strength=1.3, angle=0.05, name='moon')

# ------------------------------------------------------------------ previews + bake
for o in sc.objects:
    if o.type == 'MESH' and o.get('lm') == NOSH:
        o.visible_shadow = False
print('[foyer] objects:', len([o for o in sc.objects if o.type == 'MESH']), flush=True)
shots = [
    ('1', (0.3, 1.62, -0.3), (-1.0, 1.1, -3.2), 24, (540, 960)),
    ('2', (0.4, 1.62, -0.8), (3.1, 0.95, -4.0), 24, (540, 960)),
    ('3', (0.0, 2.45, -0.45), (0.0, 0.7, -4.6), 14, (960, 540)),
]
for n, eye, look, lens, res in shots:
    if ONLY and n not in ONLY.split(','):
        continue
    bl.preview(os.path.join(PREV, f'{SCENE}_{n}.png'), eye, look, lens=lens, res=res)
if os.environ.get('NOBAKE') == '1':
    sys.exit(0)
bl.bake_and_export(SCENE, lm_size={LM: int(os.environ.get('LM_SIZE', '1024'))}, samples=int(os.environ.get('BAKE_SPP', '64')), denoise=3)

tris = 0
for o in sc.objects:
    if o.type == 'MESH':
        tris += sum(len(p.vertices) - 2 for p in o.data.polygons)
print('[foyer] triangles:', tris, flush=True)
for o in sc.objects:
    if o.type == 'MESH':
        print('  node', o.name, o.get('kind'), o.get('dyn'), tuple(round(v, 3) for v in (o.location.x, o.location.z, -o.location.y)), flush=True)
