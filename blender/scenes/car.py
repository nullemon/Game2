"""Scene 'car': the family saloon (original design, 1990s Indian-saloon feel, no brand).

Built in CAR-LOCAL game coordinates exactly like world.js carBuild(): origin on the ground
under the car centre, +Y up, front of the car toward -Z, right-hand drive (driver at +X).
Player eye in the back seat: car-local (-0.055, 1.58, 0.78) looking -Z.

Nodes in car.glb:
  lm_car      lightmapped body + interior (lm group 'car', 2048 atlas)
  vc_car      vertex-lit small parts (chrome, tyres, wheel, charm, knobs ...)
  glow_car    emissive: headlight lenses, tail lights, dials, radio dial, mirror glass
  glow_glass  side/rear window glass (dark, opaque, emissive so it reads the same in/out)
  wiper       dyn: driver-side wiper, pivot (-.64, 1.006, -1.305), node rotated x=.345;
              blade lies along local +X, the game spins its local Z.
The windshield itself is NOT modelled (the game draws it + rain streaks).
"""
import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..')); import bl
import bpy, bmesh, math
import numpy as np
from mathutils import Vector, Matrix

pi = math.pi
LM = 'car'
sc = bl.reset(threads=2)
bl.world(color=(0.018, 0.026, 0.040), strength=1.4)

# ------------------------------------------------------------------ materials
def M(name, **k):
    return bl.material('car_' + name, **k)

PAINT = M('paint', tex='car_paint', meters=1.1)
UNDER = M('under', color=(.022, .022, .021))
BLACK = M('black', color=(.016, .016, .016))
CHROME = M('chrome', color=(.72, .74, .76))
CHROME_D = M('chrome_dull', color=(.40, .41, .42))
RUBBER = M('rubber', color=(.028, .028, .028))
TYRE = M('tyre', color=(.042, .041, .040))
STEEL = M('steel', color=(.16, .165, .17))
SEAT = M('seat', tex='car_seat', meters=.55)
VINYL = M('vinyl', tex='car_vinyl', meters=.5)
DASH = M('dash', tex='car_dash', meters=.6)
HEADL = M('headliner', tex='car_headliner', meters=1.0)
MAT = M('mat', tex='car_mat', meters=.45)
WOOD = M('wood', tex='wood_dark', meters=.45)
PLATE = M('plate', tex='car_plate', meters=1.0)
CARPET = M('carpet', color=(.075, .062, .05))
TRIM = M('trim_dark', color=(.085, .062, .05))      # dark brown vinyl piping / pads
VISOR = M('visor', color=(.34, .30, .25))
AMBER = M('amber', color=(.55, .24, .04))
BRASS = M('brass', color=(.56, .40, .15))
REDT = M('red_thread', color=(.50, .035, .03))
GOLDT = M('gold_thread', color=(.66, .48, .15))
CREAM = M('cream', color=(.62, .56, .44))
CLOTH = M('duster', color=(.70, .52, .12))
NEEDLE = M('needle', color=(.80, .22, .06))
LENS = M('lens_pale', color=(.66, .62, .52))
G_HEAD = M('g_head', emit=(1.0, .88, .68), strength=6.0)
G_TAIL = M('g_tail', emit=(.85, .06, .035), strength=3.0)
G_DIAL = M('g_dial', emit=(1.0, .62, .30), strength=.8)
G_RADIO = M('g_radio', emit=(1.0, .52, .22), strength=.8)
G_MIRR = M('g_mirror', emit=(.055, .065, .08), strength=1.0)
G_GLASS = M('g_glass', emit=(.008, .011, .016), strength=1.0, double=True)
G_DOME = M('g_dome', emit=(1.0, .78, .5), strength=1.5)


# ------------------------------------------------------------------ helpers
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
    return mk(name, m, verts, faces, smooth=smooth, sharp=70, **kw)


def lathe(name, m, center, axis, prof, seg=24, smooth=True, **kw):
    """Revolve (radius, axial) profile around game axis through center.
    Traverse the profile clockwise in the (axial right, radius up) plane for outward normals.
    A radius of 0 makes a pole (triangle fan)."""
    c = Vector(center)
    a = Vector(axis).normalized()
    ref = Vector((0, 1, 0)) if abs(a.y) < .9 else Vector((1, 0, 0))
    e1 = a.cross(ref).normalized()
    e2 = a.cross(e1)
    verts, faces, rows = [], [], []
    for r, h in prof:
        if r <= 1e-6:
            rows.append([len(verts)] * seg)
            verts.append(tuple(c + a * h))
        else:
            row = []
            for k in range(seg):
                th = 2 * pi * k / seg
                row.append(len(verts))
                verts.append(tuple(c + a * h + (e1 * math.cos(th) + e2 * math.sin(th)) * r))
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
    return mk(name, m, verts, faces, smooth=smooth, sharp=50, **kw)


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
    """Planar polygon (game points) extruded by thick along its normal (toward the car centre side)."""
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
NT = [(-2.2, 4.0), (-1.40, 4.0), (-1.26, 9.0), (1.50, 9.0), (1.72, 5.0), (2.2, 5.0)]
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


def half_profile(z, ntop=15, nbot=7):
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
    zs = [ZF + RF * (1 - math.cos(a)) for a in np.linspace(0, pi / 2, 6)]
    zs += list(np.arange(ZF + RF + .1, ZR - RR - .05, .1))
    zs += [-1.45, -1.34, -1.30, -1.26, 1.52, 1.62, 1.70]
    zs += [ZR - RR * (1 - math.cos(a)) for a in np.linspace(0, pi / 2, 6)]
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
boolean(body, bl.box('cut_cab', VINYL, (0, 1.535, .155), (1.81, 2.13, 2.89)))
boolean(body, bl.box('cut_foot', VINYL, (0, .635, -1.40), (1.72, .33, .25)))
for s in (-1, 1):
    for zc in (-1.36, 1.43):
        boolean(body, bl.cyl('cut_arch', UNDER, (s * 1.12, .36, zc), .445, .72, seg=40, rot=(0, 0, pi / 2)))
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
    return mk(name, m, verts, faces, **kw)


def densify(pts, step=.04):
    out = [pts[0]]
    for a, b in zip(pts, pts[1:]):
        d = math.dist(a, b)
        n = max(1, int(d / step))
        for i in range(1, n + 1):
            out.append(tuple(a[j] + (b[j] - a[j]) * i / n for j in range(len(a))))
    return out


def side_path(s, zy, w, m, name, lift=.0015):
    zy = densify(zy)
    pts, ns = [], []
    for z, y in zy:
        x = side_x(y, z)
        dy = (side_x(y + .004, z) - side_x(y - .004, z)) / .008
        dz = (side_x(y, z + .004) - side_x(y, z - .004)) / .008
        pts.append((s * x, y, z))
        ns.append((s * 1, -dy * s, -dz * s))
    return surf_ribbon(name, m, pts, ns, w, lift)


def top_path(xz, w, m, name, lift=.0015):
    xz = densify(xz)
    pts, ns = [], []
    for x, z in xz:
        y = top_y(x, z)
        dx = (top_y(x + .004, z) - top_y(x - .004, z)) / .008
        dz = (top_y(x, z + .004) - top_y(x, z - .004)) / .008
        pts.append((x, y, z))
        ns.append((-dx, 1, -dz))
    return surf_ribbon(name, m, pts, ns, w, lift)


def arc(zc, yc, r, a0, a1, n=12):
    return [(zc + r * math.sin(a), yc + r * math.cos(a)) for a in np.linspace(a0, a1, n)]


# panel gaps, chrome side moulding
for s in (-1, 1):
    a0 = math.asin((-1.27 + 1.36) / .5)
    fd = [(-1.27, belt(-1.27) - .01), (-1.27, .9)] + arc(-1.36, .36, .5, a0, pi / 2) + [(-.86, .345), (.445, .345), (.445, belt(.445) - .01)]
    side_path(s, fd, .006, BLACK, 'gap_fdoor')
    a1 = math.asin((1.60 - 1.43) / .5)
    rd = [(.46, .345), (.93, .345)] + arc(1.43, .36, .5, -pi / 2, a1) + [(1.60, .95), (1.56, belt(1.5) - .01)]
    side_path(s, rd, .006, BLACK, 'gap_rdoor')
    for z0, z1 in ((-2.06, -1.75), (-0.97, 1.04), (1.82, 2.08)):
        side_path(s, [(z0, .60), (z1, .60)], .016, CHROME, 'side_chrome', lift=.003)
    # door handles
    for zc in (.30, 1.44):
        x = side_x(.93, zc)
        B('door_handle', CHROME, (s * (x + .012), .93, zc), (.022, .026, .13), bevel=.009, kind='vc')
        B('door_handle_bk', BLACK, (s * (x + .002), .93, zc), (.008, .036, .15), kind='vc')
    # rocker shadow strip
    side_path(s, [(-.84, .37), (.92, .37)], .025, UNDER, 'rocker')

hood = [(-.80, -1.375), (.80, -1.375), (.80, -2.02), (-.80, -2.02), (-.80, -1.375)]
top_path(hood, .006, BLACK, 'gap_hood')
boot = [(-.80, 1.71), (.80, 1.71), (.80, 2.07), (-.80, 2.07), (-.80, 1.71)]
top_path(boot, .006, BLACK, 'gap_boot')
top_path([(0, -2.03), (0, -1.40)], .012, CHROME, 'hood_strip', lift=.004)
# hood ornament: small abstract chrome fin (no logo)
yo = top_y(0, -1.98)
sweep('ornament', CHROME, [(0, yo, -1.995), (0, yo + .028, -1.955), (0, yo + .036, -1.90)],
      circle(.009, 8, rx=.004), scale=[1.2, 1.0, .35])
SPH('ornament_ball', CHROME, (0, yo + .006, -1.997), .013, seg=10, rings=6)

# ------------------------------------------------------------------ greenhouse
def gx(y, s, base=.95):
    return s * (base - .06 * (y - BELT) / (TOPG - BELT))


RW0 = .985     # rear window bottom


def zA(y):
    return -1.30 + (y - .90) / 1.315 * .415


for s in (-1, 1):
    beam('a_pillar', PAINT, (s * .948, .90, -1.30), (s * .88, 2.215, -.885), .085, .06, bevel=.012)
    beam('b_pillar', PAINT, (s * .955, BELT - .03, .445), (s * .905, 2.205, .48), .10, .07, bevel=.012)
    # C pillar side panel + wrap to the rear window
    yc = top_y(.95, 1.665) - .012
    panel('c_pillar', PAINT, [(s * .955, BELT_R, 1.50), (s * .955, yc, 1.665), (s * .886, 2.19, 1.46),
                              (s * .886, 2.19, 1.24)], .04 * s, bevel=.008)
    panel('c_wrap', PAINT, [(s * .955, yc, 1.665), (s * .90, RW0, 1.672), (s * .84, 2.17, 1.462),
                            (s * .886, 2.19, 1.46)], .03, bevel=.006)
    B('roof_side', PAINT, (s * .912, 2.125, .27), (.06, .12, 2.42), bevel=.015, smooth=True)
    # side glass
    fw = [(zA(BELT + .01) + .05, BELT + .01), (zA(TOPG) + .05, TOPG), (.40, TOPG), (.40, BELT + .01)]
    rw = [(.50, BELT_R), (.50, TOPG), (1.24, TOPG), (1.49, BELT_R)]
    for nm, win in (('glass_f', fw), ('glass_r', rw)):
        g = mk(nm, G_GLASS, [(gx(y, s, .943), y, z) for z, y in win], [(0, 1, 2, 3)], lm='glass', kind='glow')
        sweep('win_frame', CHROME, [(gx(y, s, .948), y, z) for z, y in win], circle(.008, 6), closed=True)
    # quarter vent bar (front door)
    ROD('vent_bar', CHROME, (gx(BELT, s, .948), BELT, -.99), (gx(TOPG, s, .948), TOPG, -.76), .009)
    # rain gutter
    ROD('drip_rail', CHROME, (s * .945, 2.19, -.93), (s * .945, 2.19, 1.45), .009, seg=6)

# rear glass, windshield gasket + chrome
mk('glass_back', G_GLASS, [(-.90, RW0, 1.665), (.90, RW0, 1.665), (.84, 2.17, 1.458), (-.84, 2.17, 1.458)],
   [(0, 1, 2, 3)], lm='glass', kind='glow')
sweep('rear_frame', CHROME, [(-.90, RW0, 1.668), (.90, RW0, 1.668), (.84, 2.17, 1.461), (-.84, 2.17, 1.461)],
      circle(.009, 6), closed=True)
WS = [(-.942, .993, -1.32), (.942, .993, -1.32), (.879, 2.18, -.893), (-.879, 2.18, -.893)]
sweep('ws_gasket', BLACK, WS, circle(.016, 6), closed=True)
sweep('ws_chrome', CHROME, [(x * 1.018, y + (.012 if y > 2 else -.004), z - .004) for x, y, z in WS],
      circle(.007, 6), closed=True)
B('cowl', BLACK, (0, .982, -1.345), (1.86, .03, .06))
for i in range(14):
    B('cowl_slot', UNDER, (-.65 + i * .1, .998, -1.37), (.06, .004, .012), kind='vc')

# roof: lofted solid
def roof_ring(z, n=14):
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
    r = [(-hw, yb, z), (0.0, yb, z)][:1]
    right = [(x_, y_, z) for x_, y_ in top]
    left = [(-x_, y_, z) for x_, y_ in reversed(top[:-1])]
    # ring: bottom centre -> right edge -> top -> left edge (CCW)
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
    hc = (s * .625, .60, -2.205)
    lathe('head_bezel', CHROME, hc, (0, 0, -1),
          [(.096, -.02), (.112, -.01), (.116, .012), (.108, .03), (.094, .026)], seg=24)
    lathe('head_lens', G_HEAD, hc, (0, 0, -1), [(.095, .022), (.07, .036), (.035, .043), (0, .045)], seg=24,
          kind='glow')
    B('indicator', AMBER, (s * .625, .465, -2.205), (.15, .045, .022), bevel=.008)
    B('ind_rim', CHROME, (s * .625, .465, -2.198), (.165, .058, .016), bevel=.006, kind='vc')
# grille
B('grille_back', BLACK, (0, .575, -2.197), (.80, .22, .02))
gr = []
for a in np.linspace(0, 2 * pi, 29)[:-1]:
    c, s_ = math.cos(a), math.sin(a)
    gr.append((.40 * np.sign(c) * abs(c) ** .25, .575 + .115 * np.sign(s_) * abs(s_) ** .25, -2.212))
sweep('grille_frame', CHROME, gr, circle(.013, 6), closed=True)
for i in range(7):
    B('grille_slat', CHROME, (0, .49 + i * .029, -2.212), (.78, .010, .012), kind='vc')
for x in (-.2, 0, .2):
    B('grille_bar', CHROME_D, (x, .575, -2.214), (.012, .22, .01), kind='vc')


def bumper(zs, name):
    zz, zm = zs
    path = [(-.94, zz), (-.92, zz + (zm - zz) * .55), (-.84, zz + (zm - zz) * .88), (-.70, zm), (-.35, zm),
            (0, zm), (.35, zm), (.70, zm), (.84, zz + (zm - zz) * .88), (.92, zz + (zm - zz) * .55), (.94, zz)]
    if zm > 0:
        path = path[::-1]
    pts = [(x, .40, z) for x, z in densify(path, .12)]
    sweep(name, CHROME, pts, [(a * .036, b * .075) for a, b in circle(1, 12)], up=(0, 1, 0))
    sweep(name + '_rub', RUBBER, [(x * 1.0, .40, z + (-.034 if zm < 0 else .034)) for x, y, z in pts],
          [(a * .008, b * .016) for a, b in circle(1, 6)], up=(0, 1, 0))
    sgn = -1 if zm < 0 else 1
    for x in (-.36, .36):
        B(name + '_over', CHROME, (x, .43, zm + sgn * .03), (.06, .17, .06), bevel=.025, kind='vc', smooth=True)
    for x in (-.55, .55):
        B(name + '_bracket', UNDER, (x, .40, (zm + (ZF if zm < 0 else ZR)) / 2), (.08, .06, abs(zm) - 2.18), kind='vc')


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
    B('plate_rim', CHROME_D, (c[0], c[1], c[2] + (.005 if c[2] > 0 else -.005) * -1), (.475, .125, .006), kind='vc')
    return ob


plate((0, .40, -2.343), True)
plate((0, .60, 2.198), False)
B('plate_lamp', CHROME, (0, .672, 2.205), (.12, .025, .03), bevel=.01, kind='vc')
B('boot_handle', CHROME, (0, .76, 2.2), (.18, .03, .03), bevel=.012, kind='vc', smooth=True)
for s in (-1, 1):
    B('tail_bezel', CHROME, (s * .63, .71, 2.196), (.30, .14, .02), bevel=.012, kind='vc')
    B('tail_lens', G_TAIL, (s * .665, .712, 2.206), (.19, .105, .016), bevel=.008)
    B('tail_amber', AMBER, (s * .52, .712, 2.206), (.05, .105, .016), bevel=.006)
    B('mudflap', RUBBER, (s * .895, .30, -.93), (.20, .23, .012), kind='vc')
    B('mudflap', RUBBER, (s * .895, .30, 1.89), (.20, .23, .012), kind='vc')
ROD('exhaust', STEEL, (.52, .26, 1.85), (.52, .255, 2.31), .028, seg=10)
disc('exhaust_hole', BLACK, (.52, .255, 2.312), (0, 0, 1), .021, seg=10)

# door mirror (driver + passenger), aerial, fuel cap
for s in (-1, 1):
    ROD('mirror_stalk', CHROME, (s * .955, .935, -1.13), (s * 1.06, 1.02, -1.10), .011)
    lathe('mirror_shell', CHROME, (s * 1.075, 1.035, -1.09), (0, 0, -1),
          [(.0, -.012), (.055, -.01), (.06, .0), (.05, .03), (.0, .04)], seg=16)
    disc('mirror_glass', G_MIRR, (s * 1.075, 1.035, -1.101), (0, 0, 1), .053, seg=16, kind='glow')
ROD('aerial', CHROME, (.80, top_y(.80, -1.75) - .01, -1.75), (.86, 1.95, -1.88), .003, seg=4)
SPH('aerial_tip', CHROME, (.86, 1.95, -1.88), .006, seg=6, rings=4)
xf = side_x(.80, 1.86)
disc('fuel_cap', CHROME, (-(xf + .004), .80, 1.86), (-1, 0, 0), .045, seg=16)

# ------------------------------------------------------------------ wheels
for s in (-1, 1):
    for zc in (-1.36, 1.43):
        c = (s * .895, .36, zc)
        ax = (s, 0, 0)
        lathe('tyre', TYRE, c, ax, [(.255, -.10), (.31, -.107), (.345, -.099), (.362, -.07), (.368, -.025),
                                    (.368, .025), (.362, .07), (.345, .099), (.31, .107), (.255, .10)], seg=30)
        lathe('rim', STEEL, c, ax, [(.262, .101), (.25, .092), (.22, .066), (.192, .06)], seg=30)
        lathe('hubcap', CHROME, c, ax, [(.194, .058), (.19, .078), (.155, .094), (.09, .103), (0, .106)], seg=24)
        lathe('rim_in', STEEL, c, ax, [(0, -.06), (.258, -.085)], seg=20, smooth=False)

# ------------------------------------------------------------------ interior
# floor, tunnel, mats, kick panels, wheelhouses
B('floor', CARPET, (0, .476, .05), (1.80, .012, 2.86))
B('tunnel', CARPET, (0, .535, -.55), (.32, .13, 1.70), bevel=.05, smooth=True)
B('foot_floor', CARPET, (0, .476, -1.40), (1.70, .012, .24))
for s in (-1, 1):
    B('mat_f', MAT, (s * .52, .487, -.95), (.52, .012, .62), bevel=.004)
    B('mat_r', MAT, (s * .46, .487, .45), (.62, .012, .62), bevel=.004)
    B('kick', VINYL, (s * .80, .64, -1.11), (.22, .34, .38), bevel=.03, smooth=True)
    B('wheelhouse_r', VINYL, (s * .845, .64, 1.29), (.12, .34, .62), bevel=.03)
for x in (.36, .52, .62):
    B('pedal', CHROME_D, (x, .60, -1.34), (.07, .09, .015), rot=(-.5, 0, 0), kind='vc')

# dashboard: extruded profile
DP = [(-1.46, .70), (-1.46, .95), (-1.31, .975), (-1.10, .998), (-1.03, 1.005), (-.992, 1.0), (-.97, .985),
      (-.962, .962), (-.975, .92), (-.995, .86), (-1.03, .79), (-1.08, .74), (-1.20, .70)]
verts = [(-.902, y, z) for z, y in DP] + [(.902, y, z) for z, y in DP]
n = len(DP)
faces = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)] + [tuple(range(n)), tuple(range(n, 2 * n))]
dash = mk('dash', DASH, verts, faces, recalc=True)
bl.bevel(dash, .008, 2)
set_smooth(dash, 35)
B('dash_wood', WOOD, (0, .973, -.9645), (1.78, .026, .008), rot=(.30, 0, 0), bevel=.003)
B('dash_chrome', CHROME, (0, .958, -.967), (1.78, .004, .006), kind='vc')
for s in (-1, 1):
    B('defrost', UNDER, (s * .42, .982, -1.25), (.34, .004, .03), rot=(.2, 0, 0), kind='vc')
    lathe('vent', CHROME, (s * .80, .93, -.976), (0, 0, 1), [(.032, -.01), (.034, .006), (.024, .008)], seg=14)
    disc('vent_in', BLACK, (s * .80, .93, -.973), (0, 0, 1), .025, seg=14)

# instrument binnacle (driver side) with dials
BC = (.486, 1.025, -.995)
BR = -.22
B('binnacle', DASH, BC, (.46, .15, .10), rot=(BR, 0, 0), bevel=.025, smooth=True)
B('binnacle_brow', DASH, TF(BC, BR, (0, .085, .03)), (.47, .03, .13), rot=(BR, 0, 0), bevel=.012)
nrm = tuple(Rx(BR) @ Vector((0, 0, 1)))
for dx, r, ang in ((-.11, .056, -.6), (.11, .056, .9), (0, .032, .2)):
    c = TF(BC, BR, (dx, -.004, .051))
    disc('dial', G_DIAL, c, nrm, r, seg=22, kind='glow')
    lathe('dial_bezel', CHROME, TF(BC, BR, (dx, -.004, .050)), nrm,
          [(r + .001, -.001), (r + .009, .004), (r + .004, .011), (r - .001, .006)], seg=22)
    # needle and tick marks
    a = pi / 2 + ang
    p0 = Vector(TF(BC, BR, (dx, -.004, .0525)))
    U, X = Rx(BR) @ Vector((0, 1, 0)), Vector((1, 0, 0))
    tip = p0 + (X * math.cos(a) + U * math.sin(a)) * r * .82
    side = (X * -math.sin(a) + U * math.cos(a)) * .0025
    mk('needle', NEEDLE, [tuple(p0 - side), tuple(p0 + side), tuple(tip)], [(2, 1, 0)], kind='vc')
    for k in range(9):
        t = pi * 1.25 - k * (pi * 1.5 / 8)
        d = X * math.cos(t) + U * math.sin(t)
        q0, q1 = p0 + d * r * .72, p0 + d * r * .9
        sd = (X * -math.sin(t) + U * math.cos(t)) * .0018
        mk('tick', BLACK, [tuple(q0 - sd), tuple(q0 + sd), tuple(q1 + sd), tuple(q1 - sd)], [(3, 2, 1, 0)], kind='vc')
# centre: radio, ashtray; glovebox (passenger side)
B('radio', BLACK, (0, .90, -.987), (.22, .068, .02), bevel=.004)
B('radio_dial', G_RADIO, (0, .91, -.976), (.13, .016, .004))
for x in (-.088, .088):
    lathe('radio_knob', CHROME, (x, .893, -.977), (0, 0, 1), [(.0, 0), (.014, .0), (.014, .012), (.0, .016)], seg=10)
B('ashtray', CHROME_D, (0, .845, -1.0), (.15, .035, .012), rot=(.3, 0, 0), kind='vc')
B('glovebox', DASH, (-.47, .918, -.975), (.40, .075, .014), rot=(.3, 0, 0), bevel=.006)
lathe('glove_lock', CHROME, (-.47, .93, -.966), (0, 0, 1), [(.0, 0), (.011, .0), (.011, .008), (.0, .009)], seg=10)
# things lying on the dash top
B('duster', CLOTH, (-.55, 1.004, -1.16), (.20, .022, .13), rot=(0, .35, 0), bevel=.009, kind='vc', smooth=True)
B('cassette', BLACK, (-.18, 1.009, -1.08), (.105, .014, .068), rot=(0, -.25, 0), kind='vc')

# steering wheel + column (driver right)
SW = Vector((.486, 1.116, -.854))
SR = Rx(-.32)
def swp(lx, ly, lz):
    return tuple(SW + SR @ Vector((lx, ly, lz)))
SA = SR @ Vector((0, 0, 1))
sweep('wheel_rim', TRIM, [swp(.183 * math.cos(a), .183 * math.sin(a), 0) for a in np.linspace(0, 2 * pi, 37)[:-1]],
      circle(.0135, 8), closed=True)
for a in (0, pi, -pi / 2):
    ROD('wheel_spoke', CHROME_D, swp(.03 * math.cos(a), .03 * math.sin(a), .012),
        swp(.175 * math.cos(a), .175 * math.sin(a), 0), .007)
lathe('wheel_hub', TRIM, tuple(SW), tuple(SA), [(.0, -.03), (.045, -.03), (.045, .01), (.035, .022), (0, .026)], seg=16)
sweep('horn_ring', CHROME, [swp(.11 * math.cos(a), .11 * math.sin(a), .012) for a in np.linspace(.15, pi - .15, 14)],
      circle(.004, 5))
ROD('column', TRIM, swp(0, 0, -.03), swp(0, 0, -.40), .035, seg=12)
ROD('stalk', CHROME_D, swp(.03, -.02, -.10), swp(.14, -.06, -.12), .005)
# gear lever on the tunnel
lathe('gear_boot', BLACK, (.12, .60, -.64), (0, 1, 0), [(.0, -.002), (.055, 0), (.04, .03), (.014, .06), (0, .062)], seg=12)
ROD('gear_lever', CHROME, (.12, .63, -.64), (.11, .89, -.71), .008)
SPH('gear_knob', CREAM, (.11, .905, -.713), .026)

# front seats (driver +X, Mum -X): cushion, reclined back, headrest, back pocket, piping
for s in (-1, 1):
    x = s * .49
    B('seat_base', DASH, (x, .54, -.30), (.50, .10, .50))
    B('seat_cush', SEAT, (x, .645, -.30), (.56, .15, .56), bevel=.045, smooth=True)
    B('seat_roll', SEAT, (x, .66, -.575), (.56, .10, .07), bevel=.03, smooth=True)
    C, R = (x, .955, .165), .13
    B('seat_back', SEAT, C, (.56, .60, .15), rot=(R, 0, 0), bevel=.045, smooth=True)
    B('seat_pocket', VINYL, TF(C, R, (0, -.08, .077)), (.46, .34, .012), rot=(R, 0, 0), bevel=.005)
    B('pocket_lip', TRIM, TF(C, R, (0, .09, .086)), (.46, .022, .014), rot=(R, 0, 0), bevel=.005)
    for sx in (-1, 1):
        sweep('piping', TRIM, [TF(C, R, (sx * .274, yy, .07)) for yy in (-.27, -.1, .1, .27)], circle(.0065, 6))
    sweep('piping', TRIM, [TF(C, R, (xx, .296, .07)) for xx in (-.25, -.08, .08, .25)], circle(.0065, 6))
    for sx in (-1, 1):
        ROD('hr_post', CHROME, TF(C, R, (sx * .08, .27, 0)), TF(C, R, (sx * .08, .37, 0)), .0065, seg=6)
    # chrome grab rail across the top of the seat back (for the rear passengers)
    sweep('grab_rail', CHROME, [TF(C, R, (xx, yy, zz)) for xx, yy, zz in
                                ((-.22, .20, .076), (-.21, .245, .10), (-.17, .262, .108), (.17, .262, .108),
                                 (.21, .245, .10), (.22, .20, .076))], circle(.008, 8))
    B('headrest', SEAT, TF(C, R, (0, .43, 0)), (.26, .14, .095), rot=(R, 0, 0), bevel=.038, smooth=True)
    B('seat_rail', CHROME_D, (x + s * .24, .495, -.30), (.02, .02, .52), kind='vc')

# rear bench
B('rear_base', DASH, (0, .54, 1.20), (1.70, .12, .58))
B('rear_cush', SEAT, (0, .645, 1.19), (1.74, .17, .64), bevel=.06, smooth=True)
B('rear_back', SEAT, (0, .975, 1.475), (1.74, .56, .14), rot=(.12, 0, 0), bevel=.05, smooth=True)
B('rear_shelf', DASH, (0, 1.255, 1.575), (1.78, .02, .09))
for sx in (-.30, .30):
    B('rear_seam', TRIM, (sx, .733, 1.19), (.012, .006, .58), kind='vc')

# door cards and trims
DOORS = ((-1.25, .42), (.47, 1.585))
for s in (-1, 1):
    for di, (z0, z1) in enumerate(DOORS):
        zc, ln = (z0 + z1) / 2, z1 - z0
        bt = belt(zc)
        B('door_card', VINYL, (s * .888, (.48 + bt - .05) / 2, zc), (.03, bt - .53, ln - .01), bevel=.008)
        B('door_top', DASH, (s * .88, bt - .04, zc), (.045, .06, ln), bevel=.01)
        B('sill_pad', TRIM, (s * .93, bt - .003, zc), (.075, .022, ln + .02), bevel=.008)
        B('door_kick', CHROME_D, (s * .872, .505, zc), (.006, .04, ln - .04), kind='vc')
        ar = (z0 + .14 + .19) if di == 0 else (z0 + .10 + .19)
        B('armrest', TRIM, (s * .845, .745, ar), (.07, .05, .38), bevel=.018, smooth=True)
        B('pocket', VINYL, (s * .866, .57, zc + .05), (.02, .11, ln * .55), bevel=.006)
        # window winder crank
        wz = z0 + ln * .62
        lathe('winder_base', CHROME, (s * .872, .80, wz), (s * -1, 0, 0), [(.0, 0), (.022, 0), (.02, .012), (0, .014)], seg=10)
        ROD('winder_arm', CHROME, (s * .858, .80, wz), (s * .852, .76, wz + .06), .006, seg=6)
        lathe('winder_knob', CREAM, (s * .838, .76, wz + .06), (s * -1, 0, 0), [(.0, -.012), (.011, -.01), (.011, .02), (0, .024)], seg=8)
        # inner door lever
        ROD('door_lever', CHROME, (s * .87, .825, z0 + .10), (s * .862, .825, z0 + .19), .007, seg=6)
        # lock pin at the sill
        ROD('lock_pin', CREAM, (s * .935, bt, z1 - .10), (s * .935, bt + .035, z1 - .10), .005, seg=6)
    # B pillar inner trim and grab handle above rear door
    beam('b_trim', VINYL, (s * .915, BELT, .445), (s * .875, 2.12, .48), .13, .025)
    sweep('grab', TRIM, [(s * .86, 2.08, .78), (s * .82, 2.02, .80), (s * .82, 2.02, 1.0), (s * .86, 2.08, 1.02)],
          circle(.009, 6))
    beam('a_trim', VINYL, (s * .925, 1.02, -1.25), (s * .862, 2.12, -.90), .10, .02)

# headliner (curved, faces down), header, roof rails, sun visors, dome light
nx, nz = 12, 18
hv, hf = [], []
for j in range(nz + 1):
    z = -.93 + 2.36 * j / nz
    for i in range(nx + 1):
        x = -.89 + 1.78 * i / nx
        hv.append((x, 2.14 - .05 * (abs(x) / .89) ** 4, z))
for j in range(nz):
    for i in range(nx):
        a = j * (nx + 1) + i
        hf.append((a, a + 1, a + nx + 2, a + nx + 1))
set_smooth(mk('headliner', HEADL, hv, hf))
B('header', HEADL, (0, 2.105, -.885), (1.80, .07, .07), rot=(-.35, 0, 0), bevel=.02, smooth=True)
for s in (-1, 1):
    B('roof_rail', TRIM, (s * .875, 2.10, .25), (.04, .05, 2.36), bevel=.012)
    B('visor', VISOR, (s * .45, 2.075, -.79), (.38, .022, .15), rot=(-.45, 0, 0), bevel=.01, smooth=True)
    ROD('visor_hinge', CHROME_D, (s * .25, 2.11, -.85), (s * .64, 2.11, -.85), .006, seg=6)
B('dome', G_DOME, (0, 2.115, .62), (.16, .014, .075), bevel=.005)
B('dome_rim', CHROME_D, (0, 2.121, .62), (.18, .008, .09), kind='vc')

# rear-view mirror + hanging charm
ROD('rv_stem', BLACK, (0, 2.10, -.90), (0, 1.775, -.975), .011)
B('rv_body', BLACK, (0, 1.734, -.985), (.30, .085, .042), bevel=.018, kind='vc', smooth=True)
B('rv_glass', G_MIRR, (0, 1.734, -.9625), (.27, .062, .004))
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

# ------------------------------------------------------------------ wiper (dyn)
PIV = Vector((-.64, 1.006, -1.305))
WR = Rx(.345)
def wl(lx, ly, lz):
    return tuple(PIV + WR @ Vector((lx, ly, lz)))
def wbox(x0, x1, y, z, h, d):
    v = [wl(x, y + sy * h / 2, z + sz * d / 2) for x in (x0, x1) for sy, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    return v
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
gnd = B('ground_tmp', GROUND, (0, -.01, 0), (14, .02, 14), kind='glow', lm='tmpground')

# ------------------------------------------------------------------ lights
bl.sun(direction_to=(-3.5, 10, 2.5), color=(.60, .70, .92), strength=.42, angle=.25)
bl.point((.10, 1.03, -.95), color=(1, .70, .42), power=5.0, radius=.16, name='cab')
bl.area((.25, 1.07, -.94), (.6, .1), (.2, 1.5, .2), color=(1, .66, .36), power=3.0, name='dashglow')
bl.spot((0, 2.09, .62), (0, .5, .35), color=(1, .74, .46), power=7.0, angle=2.0, blend=.9, radius=.05, name='dome')

tris = sum(len(p.vertices) - 2 for o in bpy.data.objects if o.type == 'MESH' and o.name != 'ground_tmp'
           for p in o.data.polygons)
print(f'[car] objects={len([o for o in bpy.data.objects if o.type == "MESH"])} tris={tris}', flush=True)

# ------------------------------------------------------------------ previews
PV = os.path.join(bl.HERE, 'out', 'previews')
os.makedirs(PV, exist_ok=True)
ONLY = os.environ.get('ONLY')
shots = [
    ('car_1', (-.055, 1.58, .78), (-.055, 1.43, -3.0), 18, (540, 960)),
    ('car_2', (-3.3, 1.55, -3.6), (0, .75, -.2), 30, (960, 540)),
    ('car_3', (2.9, 1.35, 3.9), (0, .8, .4), 30, (960, 540)),
    ('car_4', (.20, 1.45, .10), (.30, 1.10, -1.0), 22, (540, 960)),
]
for nm, eye, look, lens, res in shots:
    if ONLY and nm not in ONLY.split(','):
        continue
    bl.preview(os.path.join(PV, nm + '.png'), eye, look, lens=lens, res=res)

if os.environ.get('NOBAKE') == '1':
    sys.exit(0)

# exclude the temporary ground from export
_orig_select = bl._select
def _sel(objs):
    objs = [o for o in objs if not o.name.startswith('glow_tmpground') and not o.name.startswith('ground_tmp')]
    _orig_select(objs)
bl._select = _sel
bl.bake_and_export('car', lm_size=2048, samples=128)
