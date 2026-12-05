"""v8 small soft / steel props (review fix: the faceted placeholder lumps).

Smooth, properly shaped vertex-lit ('vc') props for the v8 interiors. Every prop is built from FLAT colour materials
only, the pattern (pillow-case stripes, block-print cushion, steel reflection bands, kit-bag panels) is carried by
per-face material assignment on a dense enough grid, so v8_optimize folds it into the scene's single merged
'v8_vcmerged' primitive in BOTH tiers: no new textures, no new draw calls, identical LIGHT / HD look.
All shapes are smooth shaded (bl._obj builds flat; we switch smooth on afterwards) so the vertex-colour bake is soft.

    import v8props as P
    P.pillow('pillow_g1', (x, y, z), .58, .36, .13, yaw=0, pattern='pinstripe', pal=P.PAL['blue'])
    P.cushion('cushion_l', (x, y, z), .42, rot=(-.35, .15, .1), pal=P.PAL['indigo'])
    P.steel_jug('jug', (x, y, z));  P.tumbler('tum', (x, y, z));  P.thali('plate', (x, y, z));  P.pickle_jar(...)
    P.kit_bag('kitbag', (x, y, z), yaw)
"""
import math
import bmesh
import bpy
from mathutils import Vector, Matrix, Euler
import bl
import hd_kit as K

_M = {}


def mat(key):
    """flat vertex-lit materials (albedo sRGB-ish 0..1, as the rest of the v8 set)"""
    if not _M:
        F = K.flat
        for k, c, r in (('pc_white', (0.80, 0.79, 0.74), .9), ('pc_cream', (0.78, 0.72, 0.58), .9), ('pc_blue', (0.20, 0.30, 0.52), .9),
                        ('pc_pink', (0.80, 0.62, 0.62), .9), ('pc_maroon', (0.42, 0.10, 0.10), .9), ('pc_green', (0.26, 0.44, 0.30), .9),
                        ('pc_grey', (0.52, 0.54, 0.56), .9), ('pc_mustard', (0.72, 0.52, 0.14), .9),
                        ('ck_indigo', (0.10, 0.14, 0.32), .9), ('ck_madder', (0.46, 0.11, 0.07), .9), ('ck_cream', (0.66, 0.58, 0.44), .9),
                        ('ck_ochre', (0.56, 0.37, 0.10), .9),
                        ('st_base', (0.13, 0.135, 0.14), .25), ('st_hi', (0.46, 0.47, 0.49), .2), ('st_lo', (0.035, 0.035, 0.04), .3),
                        ('jar_pickle', (0.50, 0.20, 0.04), .5), ('jar_glass', (0.36, 0.40, 0.38), .1), ('jar_lid', (0.55, 0.08, 0.06), .5),
                        ('bag_navy', (0.07, 0.11, 0.25), .8), ('bag_grey', (0.33, 0.34, 0.36), .8), ('bag_black', (0.03, 0.03, 0.035), .6),
                        ('bag_white', (0.75, 0.75, 0.72), .7)):
            _M[k] = F('v8p_' + k, c, rough=r)
    return _M[key]


PAL = {   # pillow cases / cushions: (base, accent, accent2)
    'blue': ('pc_white', 'pc_blue', 'pc_blue'),
    'green': ('pc_cream', 'pc_green', 'pc_green'),
    'pink': ('pc_pink', 'pc_maroon', 'pc_white'),
    'grey': ('pc_grey', 'pc_blue', 'pc_white'),
    'floral': ('pc_cream', 'pc_maroon', 'pc_mustard'),
    'indigo': ('ck_indigo', 'ck_cream', 'ck_madder'),
    'madder': ('ck_madder', 'ck_cream', 'ck_ochre'),
}


def _xf(center, rot):
    R = Euler(rot, 'XYZ').to_matrix() if rot else Matrix.Identity(3)
    c = Vector(center)
    return lambda p: tuple(c + R @ Vector(p))


def _build(name, verts, faces, fmats, smooth=True, weld=True, **kw):
    """game-space verts/faces + one material key per face -> one smooth vc object"""
    keys = []
    for k in fmats:
        if k not in keys:
            keys.append(k)
    kw.setdefault('kind', 'vc')
    ob = bl.mesh(name, mat(keys[0]), verts, faces, uv=False, **kw)
    me = ob.data
    for k in keys[1:]:
        me.materials.append(mat(k))
    idx = {k: i for i, k in enumerate(keys)}
    assert len(me.polygons) == len(faces), (name, len(me.polygons), len(faces))
    for p, k in zip(me.polygons, fmats):
        p.material_index = idx[k]
    if weld:
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        # recalc can still pick 'inward' for the dented / pinched cushions: closed shell -> signed volume must be > 0
        vol = sum(f.verts[0].co.dot(f.verts[i].co.cross(f.verts[i + 1].co)) for f in bm.faces for i in range(1, len(f.verts) - 1))
        if vol < 0:
            bmesh.ops.reverse_faces(bm, faces=bm.faces)
        bm.to_mesh(me)
        bm.free()
    if 'UVMap' not in me.uv_layers:
        me.uv_layers.new(name='UVMap')
    fa = me.attributes.new('v8p', 'INT', 'FACE')     # v8kit smooths the baked vertex colours of these faces
    fa.data.foreach_set('value', [1] * len(me.polygons))
    for p in me.polygons:
        p.use_smooth = smooth
    me.update()
    return ob


def _smooth_all(ob):
    for p in ob.data.polygons:
        p.use_smooth = True
    return ob


def tube(name, key, pts, r, seg=8, closed=False, flat=1.0, **kw):
    """round (or flattened: flat<1 squashes the local 'up' axis) tube along game points, parallel-transport frames"""
    P = [Vector(p) for p in pts]
    n = len(P)
    T = []
    for i in range(n):
        a, b = (P[i - 1], P[(i + 1) % n]) if closed else (P[max(i - 1, 0)], P[min(i + 1, n - 1)])
        T.append((b - a).normalized())
    up = Vector((0, 1, 0)) if abs(T[0].y) < .9 else Vector((1, 0, 0))
    N = up.cross(T[0]).normalized()
    verts, faces = [], []
    for i in range(n):
        N = (N - T[i] * N.dot(T[i])).normalized()
        Bv = T[i].cross(N).normalized()
        for k in range(seg):
            a = 2 * math.pi * k / seg
            verts.append(tuple(P[i] + N * (r * math.cos(a)) + Bv * (r * flat * math.sin(a))))
    rows = n if closed else n - 1
    for i in range(rows):
        i2 = (i + 1) % n
        for k in range(seg):
            k2 = (k + 1) % seg
            faces.append((i * seg + k, i * seg + k2, i2 * seg + k2, i2 * seg + k))
    if not closed:
        faces.append(tuple(range(seg))[::-1])
        faces.append(tuple(range((n - 1) * seg, n * seg)))
    return _build(name, verts, faces, [key] * len(faces), weld=False, **kw)


# ---------------------------------------------------------------------------------------------- soft furnishings
def _soft(name, center, L, W, T, rot, pattern, nu, nv, dent=.25, pinch=(.07, .09), bottom=.55, seed=0, piping=None, **kw):
    """pillow / cushion body: two bulging grids (top, bottom) sewn along a pinched outline. Local x = L, z = W, y up;
    the bottom rests at y=0 under the centre. pattern(u, v, top) -> material key per face."""
    X = _xf(center, rot)

    def outline(u, v):
        return u * L / 2 * (1 - pinch[0] * v * v), v * W / 2 * (1 - pinch[1] * u * u)

    def h(u, v):
        return T / 2 * max((1 - abs(u) ** 3.0) * (1 - abs(v) ** 2.6), 0) ** .55

    yc = bottom * T / 2
    verts, faces, fm = [], [], []
    for side in (1, -1):
        base = len(verts)
        for j in range(nv + 1):
            for i in range(nu + 1):
                u, v = -1 + 2 * i / nu, -1 + 2 * j / nv
                x, z = outline(u, v)
                hh = h(u, v)
                if side > 0:
                    hh *= 1 - dent * math.exp(-((u / .45) ** 2 + (v / .55) ** 2))
                    hh *= 1 + .04 * math.sin(3.1 * u + seed) * math.sin(2.3 * v + seed * .7)    # a little lumpy
                    y = yc + hh
                else:
                    y = yc - hh * bottom
                verts.append(X((x, y, z)))
        for j in range(nv):
            for i in range(nu):
                a = base + j * (nu + 1) + i
                f = (a, a + nu + 1, a + nu + 2, a + 1)       # faces +y (top) in game space
                faces.append(f if side > 0 else f[::-1])
                fm.append(pattern((-1 + (2 * i + 1) / nu), (-1 + (2 * j + 1) / nv), side > 0))
    ob = _build(name, verts, faces, fm, **kw)
    out = [ob]
    if piping:
        ring = []
        for i in range(nu):
            ring.append(outline(-1 + 2 * i / nu, -1))
        for j in range(nv):
            ring.append(outline(1, -1 + 2 * j / nv))
        for i in range(nu, 0, -1):
            ring.append(outline(-1 + 2 * i / nu, 1))
        for j in range(nv, 0, -1):
            ring.append(outline(-1, -1 + 2 * j / nv))
        out.append(tube(name + '_piping', piping, [X((x, yc, z)) for x, z in ring], .0055, seg=6, closed=True, **kw))
    return out


def pillow(name, center, L=.58, W=.36, T=.13, yaw=0.0, tilt=(0.0, 0.0), pal='blue', style='pinstripe', seed=0, **kw):
    """bed pillow in a cotton pillow case. style: 'pinstripe' (thin stripes along the length + a band at the open end),
    'border' (a coloured hem band all round), 'dots' (small printed buti on a lattice + end band)"""
    base, acc, acc2 = PAL[pal]

    def pat(u, v, top):
        end = .80 < u < .90                     # the hem band near the open end of the case
        if style == 'pinstripe':
            if end:
                return acc
            k = int(round((v + 1) / 2 * 14))
            return acc if k % 3 == 0 else base
        if style == 'border':
            return acc if (abs(u) > .84 and abs(u) < .93) or (abs(v) > .80 and abs(v) < .90) else base
        if style == 'dots':
            if end:
                return acc
            i, j = int((u + 1) * 12), int((v + 1) * 7)
            return (acc if (i + j) % 4 == 0 else acc2) if (i % 2 == 0 and j % 2 == 0) else base
        return base
    return _soft(name, center, L, W, T, (tilt[0], yaw, tilt[1]), pat, 24, 14, dent=.28, seed=seed, **kw)


def cushion(name, center, S=.42, T=.15, rot=(0, 0, 0), pal='indigo', seed=0, **kw):
    """square sofa cushion in a hand block-printed cover (Sanganeri / Bagru feel): a border band, a lattice of
    small buti and a central medallion, cream piping round the seam"""
    base, acc, acc2 = PAL[pal]

    def pat(u, v, top):
        r = math.hypot(u, v)
        if max(abs(u), abs(v)) > .80:
            return acc if max(abs(u), abs(v)) < .90 else base       # printed border band
        if r < .20:
            return acc2                                              # medallion centre
        if r < .30:
            return acc                                               # medallion ring
        if .36 < r < .42:
            return acc2
        i, j = int((u + 1) * 11), int((v + 1) * 11)
        if (i + j) % 4 == 0 and i % 2 == 0:
            return acc                                               # buti lattice
        return base
    return _soft(name, center, S, S, T, rot, pat, 22, 22, dent=.10, pinch=(.10, .10), bottom=1.0, seed=seed, piping='ck_cream', **kw)


# ---------------------------------------------------------------------------------------------- steel ware
def _lathe(name, center, prof, seg, band, extra=None, **kw):
    """revolve (r, y) bottom->top around the vertical through center; band(row, ny, y) -> material key per face.
    extra(k, row, (x, y, z)) may deform a vertex (spout)."""
    cx, cy, cz = center
    verts, faces, fm = [], [], []
    rows = []
    for j, (r, y) in enumerate(prof):
        if r < 1e-6:
            rows.append([len(verts)] * seg)
            verts.append((cx, cy + y, cz))
            continue
        row = []
        for k in range(seg):
            a = 2 * math.pi * k / seg
            p = (r * math.cos(a), y, r * math.sin(a))
            if extra:
                p = extra(k, j, p)
            row.append(len(verts))
            verts.append((cx + p[0], cy + p[1], cz + p[2]))
        rows.append(row)
    for j in range(len(prof) - 1):
        A, Bq = rows[j], rows[j + 1]
        (r0, y0), (r1, y1) = prof[j], prof[j + 1]
        ln = math.hypot(r1 - r0, y1 - y0) or 1
        ny = (r0 - r1) / ln            # +1 when the face looks up
        for k in range(seg):
            k2 = (k + 1) % seg
            f = [A[k], Bq[k], Bq[k2], A[k2]]
            ff = []
            for v in f:
                if v not in ff:
                    ff.append(v)
            if len(ff) >= 3:
                faces.append(tuple(ff))
                fm.append(band(j, ny, (y0 + y1) / 2))
    return _build(name, verts, faces, fm, weld=False, **kw)


def _steel_band(H, hi=(.58, .70), lo=(.18, .34)):
    """fake reflection: up-facing faces catch the tube light, a pale horizon band on the wall, a dark band below it"""
    def band(j, ny, y):
        t = y / H
        if ny > .55:
            return 'st_hi'
        if ny < -.55:
            return 'st_lo'
        if hi[0] < t < hi[1]:
            return 'st_hi'
        if lo[0] < t < lo[1]:
            return 'st_lo'
        return 'st_base'
    return band


def tumbler(name, center, h=.11, seg=28, **kw):
    """Indian steel tumbler: slight taper, two turned grooves, rolled rim, open top"""
    s = h / .11
    prof = [(0, 0), (.0285, 0), (.031, .0025), (.0312, .007), (.0322, .03), (.0316, .032), (.0326, .034), (.0350, .090), (.0344, .092),
            (.0354, .094), (.0362, .106), (.0372, .1095), (.0366, .1115), (.0350, .1100), (.0342, .1060), (.0298, .010), (.0270, .007), (0, .007)]
    prof = [(r * s ** .3, y * s) for r, y in prof]
    return _lathe(name, center, prof, seg, _steel_band(h * 1.02, hi=(.62, .74), lo=(.20, .36)), **kw)


def thali(name, center, r=.14, seg=32, **kw):
    """steel thali: flat well, sloped wall, rolled rim"""
    k = r / .13
    prof = [(0, 0), (.098 * k, 0), (.103 * k, .0025), (.124 * k, .017), (.1305 * k, .0205), (.1295 * k, .0222), (.1235 * k, .0195),
            (.102 * k, .0045), (0, .0045)]
    return _lathe(name, center, prof, seg, _steel_band(.022, hi=(.80, 1.1), lo=(.0, .25)), **kw)


def steel_jug(name, center, seg=32, **kw):
    """stainless-steel water jug (~1.5 l): bellied body, waisted neck, flared rim with a pouring lip, a strap handle"""
    prof = [(0, 0), (.050, 0), (.056, .004), (.058, .012), (.070, .045), (.078, .085), (.077, .105), (.070, .135), (.060, .165),
            (.056, .190), (.058, .205), (.064, .222), (.067, .230), (.066, .233), (.062, .229), (.055, .214), (.052, .195), (.054, .03), (0, .012)]
    H = .233

    def spout(k, j, p):
        a = 2 * math.pi * k / seg
        w = math.exp(-(((a + math.pi) % (2 * math.pi) - math.pi) / .45) ** 2)   # around angle 0 (+x)
        y = p[1]
        if y > .19:
            f = (y - .19) / .043
            return (p[0] * (1 + .30 * w * f), y + .012 * w * f, p[2] * (1 - .10 * w * f))
        return p
    body = _lathe(name, center, prof, seg, _steel_band(H, hi=(.40, .52), lo=(.62, .72)), extra=spout, **kw)
    cx, cy, cz = center
    # strap handle on the far side (-x): from under the rim down to the belly, both ends sitting on the body
    def rb(y):
        for (r0, y0), (r1, y1) in zip(prof, prof[1:12]):
            if y0 <= y <= y1:
                return r0 + (r1 - r0) * (y - y0) / max(y1 - y0, 1e-6)
        return .06
    pts = []
    for i in range(15):
        t = i / 14
        y = .200 - .120 * t + .012 * math.sin(math.pi * t)
        x = -(rb(y) + .002 + .042 * math.sin(math.pi * t) ** .8)
        pts.append((cx + x, cy + y, cz))
    hd = tube(name + '_handle', 'st_base', pts, .009, seg=8, flat=.45)
    return [body, hd]


def pickle_jar(name, center, seg=24, **kw):
    """glass achaar jar (mango pickle showing through) with a red screw lid"""
    prof = [(0, 0), (.040, 0), (.045, .006), (.046, .085), (.040, .100), (.032, .108), (.033, .118), (0, .118)]

    def band(j, ny, y):
        if y < .080:
            return 'jar_pickle'
        if y < .104:
            return 'jar_glass'
        return 'jar_lid'
    a = _lathe(name, center, prof, seg, band, **kw)
    cx, cy, cz = center
    b = _lathe(name + '_lid', (cx, cy + .104, cz), [(0, 0), (.036, 0), (.037, .002), (.037, .018), (.035, .021), (0, .021)], seg,
               lambda j, ny, y: 'jar_lid', **kw)
    return [a, b]


# ---------------------------------------------------------------------------------------------- Cousin 2's cricket kit bag
def kit_bag(name, center, yaw=0.0, L=.82, W=.30, H=.27, **kw):
    """padded cricket kit bag lying on the floor: superellipse cross-section lofted along its length with rounded ends,
    navy body, grey lower side panels, a black zip track along the top, end panels, two carry handles and a strap"""
    X = _xf(center, (0, yaw, 0))
    nx, nr = 26, 28
    verts, faces, fm = [], [], []

    def sec(t):
        """half-width, height scale of the section at t (-1..1 along the length): rounded, slightly squashed ends"""
        e = max(0.0, (abs(t) - .78) / .22)
        k = math.sqrt(max(1 - e * e, 0))
        return k, .55 + .45 * k

    for i in range(nx + 1):
        t = -1 + 2 * i / nx
        k, kh = sec(t)
        x = t * L / 2
        for j in range(nr):
            a = 2 * math.pi * j / nr
            c, s = math.cos(a), math.sin(a)
            r = (abs(c) ** 2.6 + abs(s) ** 2.6) ** (-1 / 2.6)       # superellipse
            z = W / 2 * k * r * c
            y = H / 2 * kh * r * s
            y = max(y, -H / 2 * .92) + H / 2 * .92                   # flat bottom on the floor
            y *= 1 - .06 * (1 - k) - .05 * math.exp(-(t / .35) ** 2) * max(s, 0)   # a little slump in the middle
            verts.append(X((x, max(y, 0.0), max(min(z, W / 2), -W / 2))))
    for i in range(nx):
        t = -1 + 2 * (i + .5) / nx
        for j in range(nr):
            j2 = (j + 1) % nr
            a = i * nr + j
            faces.append((a, a + nr, i * nr + nr + j2, i * nr + j2))
            ang = 2 * math.pi * (j + .5) / nr
            s = math.sin(ang)
            if abs(t) > .93:
                fm.append('bag_grey')                                  # end panels
            elif s > .96:
                fm.append('bag_black')                                 # zip track
            elif s < -.35:
                fm.append('bag_grey')                                  # lower side panels + base
            elif -.20 < s < -.05 and abs(t) < .85:
                fm.append('bag_white')                                 # piping line
            else:
                fm.append('bag_navy')
    # end caps (fans to the centre of each end ring)
    for end, i in ((0, 0), (1, nx)):
        cidx = len(verts)
        ring = [i * nr + j for j in range(nr)]
        p = [Vector(verts[q]) for q in ring]
        verts.append(tuple(sum(p, Vector()) / len(p)))
        for j in range(nr):
            j2 = (j + 1) % nr
            f = (cidx, ring[j2], ring[j]) if end == 0 else (cidx, ring[j], ring[j2])
            faces.append(f)
            fm.append('bag_grey')
    out = [_build(name, verts, faces, fm, weld=False, **kw)]
    # carry handles: two arcs over the top, a shoulder strap lying across the bag and onto the floor
    top = H / 2 + H / 2 * .92
    for sx in (-1, 1):
        pts = [X((sx * .11 + (q / 8 - .5) * .17, top - .004 + .055 * math.sin(math.pi * q / 8), .0)) for q in range(9)]
        out.append(tube(f'{name}_handle{sx}', 'bag_black', pts, .010, seg=6, flat=.5))
    strap = []
    for q in range(17):
        z = -.27 + .54 * q / 16
        e = abs(z) / (W / 2 + .005)
        y = top * max(1 - e ** 4, 0) ** .25 if e < 1 else 0.0
        strap.append(X((-.16 + .05 * math.sin(q * .4), y + .007, z)))
    out.append(tube(name + '_strap', 'bag_black', strap, .019, seg=6, flat=.2))
    return out
