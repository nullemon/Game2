"""Stylised human builder shared by characters_dad.py and characters_car.py.

Everything is built in GAME coordinates (metres, +Y up); a person faces -Z
(nose toward negative z) and +X is the person's own right-hand side.
Torsos are lofted cross-sections, limbs are subdivided tubes, heads are
hand-deformed spheres (jaw, nose, brows, sockets, lips), hair is a shell
grown from the scalp. All parts are kind='vc' flat colours; join_person()
merges them into one node with the contract dyn name and pivot.
"""
import math
import bpy, bmesh
from mathutils import Vector, Matrix
import bl


# ------------------------------------------------------------------ colours

def hexlin(h, k=1.0):
    """sRGB hex -> linear rgb tuple (Blender base colour), optional multiplier."""
    out = []
    for s in (16, 8, 0):
        c = ((h >> s) & 255) / 255
        c = c / 12.92 if c <= 0.04045 else ((c + .055) / 1.055) ** 2.4
        out.append(min(1.0, c * k))
    return tuple(out)


def M(name, h, k=1.0):
    return bl.material(name, color=hexlin(h, k), kind='vc')


# ------------------------------------------------------------------ math helpers

def V(*a):
    return Vector(a[0] if len(a) == 1 else a)


def lerp(a, b, t):
    return a + (b - a) * t


def smooth(e0, e1, x):
    t = max(0.0, min(1.0, (x - e0) / (e1 - e0)))
    return t * t * (3 - 2 * t)


def gauss(dx, dy, sx, sy):
    return math.exp(-(dx * dx) / (2 * sx * sx) - (dy * dy) / (2 * sy * sy))


def elbow(s, w, a, b, pole):
    """Two-bone IK: joint position for root s, end w, bone lengths a, b; pole = bend direction."""
    s, w, pole = V(s), V(w), V(pole)
    d = w - s
    L = min(d.length, a + b - 1e-4)
    n = d.normalized()
    x = (a * a - b * b + L * L) / (2 * L)
    h = math.sqrt(max(a * a - x * x, 0))
    p = (pole - n * pole.dot(n)).normalized()
    return s + n * x + p * h


def set_smooth(ob):
    for f in ob.data.polygons:
        f.use_smooth = True
    return ob


def _clean(ob, dist=1e-5):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=dist)
    bmesh.ops.dissolve_degenerate(bm, dist=dist, edges=bm.edges)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(ob.data)
    bm.free()


def _subsurf(ob, levels):
    if levels:
        sb = ob.modifiers.new('sub', 'SUBSURF')
        sb.levels = sb.render_levels = levels
        bl.apply_mods(ob)
    return ob


def mk(name, mat, verts, faces, subdiv=0):
    ob = bl.mesh(name, mat, [tuple(v) for v in verts], faces, uv=False)
    _clean(ob)
    _subsurf(ob, subdiv)
    return set_smooth(ob)


# ------------------------------------------------------------------ primitives

def tube(name, mat, pts, radii, sides=8, up=(0, 1, 0), caps=True, closed=False, subdiv=1, cap_round=.7):
    """Tube through game points. radii: r or (r_side, r_up) per point; the 'up' hint
    (vector or per-point list) orients flattened sections. closed=True for rings."""
    P = [V(p) for p in pts]
    n = len(P)
    R = [r if isinstance(r, (tuple, list)) else (r, r) for r in radii]
    ups = up if (isinstance(up, list) and len(up) == n) else [V(up)] * n
    verts, faces = [], []
    for i in range(n):
        if closed:
            t = (P[(i + 1) % n] - P[i - 1]).normalized()
        else:
            t = (P[min(i + 1, n - 1)] - P[max(i - 1, 0)]).normalized()
        u = V(ups[i])
        s = t.cross(u)
        if s.length < 1e-4:
            s = t.cross(Vector((1, 0, 0)))
        s.normalize()
        uu = s.cross(t).normalized()
        for k in range(sides):
            a = 2 * math.pi * k / sides
            verts.append(P[i] + s * R[i][0] * math.cos(a) + uu * R[i][1] * math.sin(a))
    rings = n if closed else n - 1
    for i in range(rings):
        j = (i + 1) % n
        for k in range(sides):
            k2 = (k + 1) % sides
            faces.append((i * sides + k, i * sides + k2, j * sides + k2, j * sides + k))
    if caps and not closed:
        for end, i0, sgn in ((0, 0, -1), (1, n - 1, 1)):
            t = (P[i0] - P[i0 - sgn]).normalized() if n > 1 else Vector((0, 0, 1))
            if end == 0:
                t = (P[0] - P[1]).normalized()
            tip = P[i0] + t * min(R[i0]) * cap_round
            verts.append(tip)
            ti = len(verts) - 1
            for k in range(sides):
                k2 = (k + 1) % sides
                faces.append((i0 * sides + k2, i0 * sides + k, ti) if end == 0 else (i0 * sides + k, i0 * sides + k2, ti))
    return mk(name, mat, verts, faces, subdiv)


def ellip(name, mat, c, ax, ay, az, seg=12, rings=8):
    """Ellipsoid with arbitrary half-axis vectors (game coords)."""
    c, ax, ay, az = V(c), V(ax), V(ay), V(az)
    verts, faces = [], []
    for j in range(rings + 1):
        th = math.pi * j / rings
        for i in range(seg):
            ph = 2 * math.pi * i / seg
            u = (math.sin(th) * math.cos(ph), math.cos(th), math.sin(th) * math.sin(ph))
            verts.append(c + ax * u[0] + ay * u[1] + az * u[2])
    for j in range(rings):
        for i in range(seg):
            a, b = j * seg + i, j * seg + (i + 1) % seg
            faces.append((a, a + seg, b + seg, b))
    return mk(name, mat, verts, faces)


def ribbon(name, mat, centers, sides, cols=2, thick=0.006, subdiv=1, border=None, border_side=1):
    """Cloth strip along a centre polyline with per-point half-width vectors.
    Solidified (stays single-sided-safe). border: material for the outer column."""
    verts, faces, fcol = [], [], []
    for c, s in zip(centers, sides):
        c, s = V(c), V(s)
        for k in range(cols + 1):
            verts.append(c + s * (-1 + 2 * k / cols))
    for i in range(len(centers) - 1):
        for k in range(cols):
            a = i * (cols + 1) + k
            faces.append((a, a + cols + 1, a + cols + 2, a + 1))
            fcol.append(k)
    ob = bl.mesh(name, mat, [tuple(v) for v in verts], faces, uv=False)
    if border is not None:
        ob.data.materials.append(border)
        edge = cols - 1 if border_side > 0 else 0
        for p, k in zip(ob.data.polygons, fcol):
            if k == edge:
                p.material_index = 1
    sd = ob.modifiers.new('solid', 'SOLIDIFY')
    sd.thickness = thick
    sd.offset = 0
    bl.apply_mods(ob)
    _subsurf(ob, subdiv)
    return set_smooth(ob)


def loft(name, mat, sections, origin=(0, 0, 0), lean=0.0, seg=24, subdiv=1, cap_bottom=True, expo=2.5):
    """Torso-like loft. sections: (h, half_width, depth_front, depth_back, z_offset).
    h runs along the spine, which is tilted back by `lean` (radians, top toward +z)."""
    o = V(origin)
    cl, sl = math.cos(lean), math.sin(lean)
    verts, faces = [], []
    for (h, w, df, db, dz) in sections:
        for k in range(seg):
            a = 2 * math.pi * k / seg
            ca, sa = math.cos(a), math.sin(a)
            x = w * math.copysign(abs(ca) ** (2 / expo), ca)
            zz = math.copysign(abs(sa) ** (2 / expo), sa)
            z = (db if zz > 0 else df) * zz + dz
            verts.append(o + Vector((x, h * cl - z * sl, h * sl + z * cl)))
    n = len(sections)
    for i in range(n - 1):
        for k in range(seg):
            k2 = (k + 1) % seg
            faces.append((i * seg + k, (i + 1) * seg + k, (i + 1) * seg + k2, i * seg + k2))
    if cap_bottom:
        h, w, df, db, dz = sections[0]
        verts.append(o + Vector((0, (h + .02) * cl - dz * sl, (h + .02) * sl + dz * cl)))
        c = len(verts) - 1
        for k in range(seg):
            faces.append((c, k, (k + 1) % seg) if False else (k, (k + 1) % seg, c))
    ob = mk(name, mat, verts, faces, subdiv)
    return ob


def spine(origin, lean):
    o = V(origin)
    cl, sl = math.cos(lean), math.sin(lean)
    return lambda h, z=0.0, x=0.0: o + Vector((x, h * cl - z * sl, h * sl + z * cl))


def displace(ob, fn):
    """Move each vertex along its normal by fn(game_pos) metres (cloth folds)."""
    me = ob.data
    me.update()
    for v in me.vertices:
        d = fn((v.co.x, v.co.z, -v.co.y))
        if d:
            v.co += v.normal * d
    me.update()
    return ob


def paint(ob, mat, pred):
    """Assign mat to faces whose game-space centre satisfies pred."""
    me = ob.data
    names = [m.name for m in me.materials]
    if mat.name not in names:
        me.materials.append(mat)
        names.append(mat.name)
    idx = names.index(mat.name)
    for p in me.polygons:
        c = p.center
        if pred((c.x, c.z, -c.y)):
            p.material_index = idx
    return ob


def surf(ob, origin, direction):
    """Ray-cast onto ob from a game point along a game direction -> (point, normal) or None."""
    bpy.context.view_layer.update()
    o = bl.gv(*origin)
    d = bl.gv(*direction)
    ok, loc, nrm, _ = ob.ray_cast(o, d.normalized())
    if not ok:
        return None
    return Vector((loc.x, loc.z, -loc.y)), Vector((nrm.x, nrm.z, -nrm.y))


def front_z(ob, x, y):
    r = surf(ob, (x, y, -2), (0, 0, 1))
    return r[0].z if r else None


# ------------------------------------------------------------------ head

class Head:
    """Deformed-sphere head centred at c; pitch (rad, + = chin down) nods it."""

    def __init__(self, c, rx=.076, ry=.108, rz=.098, pitch=0.0, female=False, age=1.0, yaw=0.0):
        self.c = V(c)
        self.r = (rx, ry, rz)
        self.female = female
        self.age = age
        cp, sp = math.cos(pitch), math.sin(pitch)
        Rx = Matrix(((1, 0, 0), (0, cp, sp), (0, -sp, cp)))
        cy, sy = math.cos(yaw), math.sin(yaw)
        Ry = Matrix(((cy, 0, sy), (0, 1, 0), (-sy, 0, cy)))
        self.R = Ry @ Rx

    def local(self, u):
        x, y, z = u
        rx, ry, rz = self.r
        f = -z
        if y > -.2 and z > 0:                     # fuller occiput
            z *= 1 + .12 * (y + .2) * (1 - .4 * max(0, y - .6))
        if y < -.05:                               # jaw taper and chin
            t = (-y - .05) / .95
            x *= 1 - (.26 if not self.female else .34) * t * t * (1 if f > -.3 else .55)
            if f > 0:
                z -= .08 * t * f
        if y < -.4 and f < .2:                     # jaw line under the ears / neck
            z *= 1 - .25 * smooth(-.4, -.9, y) * (1 - smooth(-.2, .2, f))
        if f > .4:
            z *= 1 - .07 * (f - .4)                # flatter face plane
        if f > .1 and abs(x) > .7 and y > .0:
            x *= 1 - .03 * smooth(.1, .5, f)       # temples
        o = Vector((x * rx, y * ry, z * rz))
        if f > 0:
            ax = abs(x)
            fm = self.female
            dz = 0.0
            if -.36 < y < .22:                     # nose ridge growing toward the tip
                k = lerp(.002, .018 if not fm else .014, smooth(.2, -.27, y))
                cut = smooth(-.37, -.28, y)
                dz += k * cut * gauss(x, 0, .10 if y > -.2 else .13, 1) * f ** 2
            dz += .005 * gauss(ax - .12, y + .30, .055, .05) * f       # nostril wings
            dz -= .003 * gauss(x, y + .38, .1, .03) * f
            dz -= .013 * gauss(ax - .36, y - .08, .13, .085) * f       # eye sockets
            dz += (.006 if not fm else .0035) * gauss(ax - .33, y - .26, .24, .06) * f   # brow ridge
            dz -= .003 * gauss(x, y - .19, .07, .1)
            dz += .004 * gauss(ax - .52, y + .08, .14, .14) * f        # cheekbones
            dz += .0055 * gauss(x, y + .49, .25, .05) * f              # upper lip
            dz += .0035 * gauss(x, y + .60, .2, .04) * f               # lower lip
            dz -= .003 * gauss(x, y + .545, .28, .012) * f             # mouth line
            dz -= .0025 * gauss(x, y + .68, .2, .035) * f
            dz += .007 * gauss(x, y + .82, .25, .08) * f               # chin
            dz -= .002 * self.age * gauss(ax - .26, y + .40, .04, .12) * f
            o.z -= dz
        return o

    def normal_l(self, u):
        u = V(u).normalized()
        t1 = u.cross(Vector((0, 1, 0)) if abs(u.y) < .9 else Vector((1, 0, 0))).normalized()
        t2 = u.cross(t1)
        e = .01
        a = self.local((u + t1 * e).normalized()) - self.local((u - t1 * e).normalized())
        b = self.local((u + t2 * e).normalized()) - self.local((u - t2 * e).normalized())
        n = a.cross(b).normalized()
        return -n if n.dot(self.local(u)) < 0 else n

    def pt(self, u, out=0.0):
        u = V(u).normalized()
        p = self.local(u)
        if out:
            p = p + self.normal_l(u) * out
        return self.c + self.R @ p

    def nrm(self, u):
        return self.R @ self.normal_l(u)

    def w(self, local_pt):
        return self.c + self.R @ V(local_pt)

    def _grid(self, seg, rings):
        dirs = []
        for j in range(rings + 1):
            th = math.pi * j / rings
            for i in range(seg):
                ph = 2 * math.pi * i / seg
                dirs.append(Vector((math.sin(th) * math.cos(ph), math.cos(th), math.sin(th) * math.sin(ph))))
        faces = []
        for j in range(rings):
            for i in range(seg):
                a, b = j * seg + i, j * seg + (i + 1) % seg
                faces.append((a, a + seg, b + seg, b))
        return dirs, faces

    def skull(self, name, mat, seg=48, rings=32):
        dirs, faces = self._grid(seg, rings)
        return mk(name, mat, [self.pt(u) for u in dirs], faces)

    def shell(self, name, mat, mask, thick, seg=48, rings=32):
        """Hair grown from the scalp: pushed out by thick(u) where mask(u)>0; the rim
        sinks below the skin so the hairline is a clean intersection."""
        dirs, faces = self._grid(seg, rings)
        m = [mask(u) for u in dirs]
        verts = [self.pt(u, out=(thick(u) + .004) * m[i] - .0035) for i, u in enumerate(dirs)]
        faces = [f for f in faces if max(m[i] for i in f) > 0.0]
        return mk(name, mat, verts, faces)


def face_parts(h, name, pal, seg=48, rings=32, moustache=True, ears=True, eyes=True, brows=True):
    parts = []
    sk = h.skull(name + '_skull', pal['skin'], seg, rings)
    Ri = h.R.inverted()
    rx, ry, rz = h.r

    def lips(g):
        l = Ri @ (V(g) - h.c)
        yy = l.y / ry
        return l.z < -rz * .6 and -.63 < yy < -.46 and abs(l.x) < rx * (.27 - .25 * ((yy + .545) / .09) ** 2)
    # (lip colour painting removed: on this face resolution it read as a dark goatee)
    parts.append(sk)
    if ears:
        for s in (-1, 1):
            p = h.pt((s, -.03, .14))
            R = h.R
            ear = ellip(f'{name}_ear{s}', pal['skin'], p + R @ Vector((s * .008, .002, .004)),
                        R @ Vector((.010, 0, 0)), R @ Vector((0, .030, .005)), R @ Vector((s * .005, 0, .019)), 10, 8)
            parts.append(ear)
            parts.append(ellip(f'{name}_earc{s}', pal['lip'], p + R @ Vector((s * .0145, -.003, .002)),
                               R @ Vector((.0035, 0, 0)), R @ Vector((0, .013, 0)), R @ Vector((0, 0, .008)), 8, 5))
    if eyes:
        for s in (-1, 1):
            u = (s * .36, .08, -1)
            p = h.pt(u)
            n = h.nrm(u)
            ec = p - n * .0078
            parts.append(ellip(f'{name}_eye{s}', pal['white'], ec, (.0115, 0, 0), (0, .0098, 0), (0, 0, .0115), 10, 6))
            parts.append(ellip(f'{name}_iris{s}', pal['iris'], ec + h.R @ Vector((s * -.0012, -.0004, -.0102)),
                               (.0056, 0, 0), (0, .0058, 0), (0, 0, .0022), 8, 5))
            lid = [h.pt((s * (.36 + .165 * t), .135 + .035 * (1 - t * t) - .02 * abs(t) * (t * s < 0), -1), out=.0013)
                   for t in (-1, -.5, 0, .5, 1)]
            parts.append(tube(f'{name}_lid{s}', pal['skin'], lid, [.0018, .0034, .0040, .0034, .0018], sides=6, subdiv=0))
            low = [h.pt((s * (.36 + .14 * t), .015 - .018 * (1 - t * t), -1), out=.0006) for t in (-1, 0, 1)]
            parts.append(tube(f'{name}_llid{s}', pal['skin'], low, [.0015, .0024, .0015], sides=5, subdiv=0))
    if brows:
        for s in (-1, 1):
            xs = (.13, .25, .37, .49, .59)
            pts = [h.pt((s * x, .245 + .045 * math.sin(x * 3.6) - .03 * smooth(.45, .6, x), -1), out=.0028) for x in xs]
            r = [(.0045, .0035), (.0062, .0045), (.0060, .0040), (.0050, .0032), (.0030, .0022)]
            parts.append(tube(f'{name}_brow{s}', pal['hair'], pts, r, sides=6, up=[h.nrm((s * x, .25, -1)) for x in xs], subdiv=0))
    if moustache:
        xs = [-.41, -.31, -.19, -.06, .06, .19, .31, .41]
        pts = [h.pt((x, -.425 - .11 * smooth(.18, .42, abs(x)), -1), out=.0035 + .001 * (1 - abs(x) * 2)) for x in xs]
        rad = [(.003, .0025), (.0055, .004), (.0072, .0048), (.0068, .0045), (.0068, .0045), (.0072, .0048), (.0055, .004), (.003, .0025)]
        ups = [Vector((0, 1, 0)) * .5 + h.nrm((x, -.43, -1)) * 0 for x in xs]
        parts.append(tube(f'{name}_mou', pal['hair'], pts, rad, sides=8, up=ups, subdiv=1))
    return parts


# ------------------------------------------------------------------ hands & feet

def hand(name, mat, wrist, fwd, palm_n, grip=0.0, thumb_side=1, spread=1.0, size=1.0, thumb_in=.4, thumb_out=.55):
    """Hand from the wrist along fwd; palm_n = palm normal; grip 0..1 curls fingers;
    thumb_side=+1 puts the thumb on fwd x palm_n."""
    w, f = V(wrist), V(fwd).normalized()
    pn = V(palm_n)
    pn = (pn - f * pn.dot(f)).normalized()
    side = f.cross(pn).normalized() * thumb_side
    S = size
    parts = [ellip(name + '_palm', mat, w + f * .046 * S + pn * .002, side * .040 * S, f * .052 * S, pn * .0155 * S, 10, 7)]
    k = grip
    p1 = w + f * .088 * S
    d1 = (f * (1 - .5 * k) + pn * .75 * k).normalized()
    d2 = (f * (1 - .95 * k) + pn * 1.0 * k).normalized()
    for i, o in enumerate((-.026, -.0088, .0088, .0255)):
        o_ = side * o * S * spread
        L = (.88, 1.0, .96, .80)[i] * S
        q1 = p1 + o_ - f * .004 * abs(o) / .026
        q2 = q1 + d1 * .042 * L
        q3 = q2 + d2 * .032 * L
        parts.append(tube(f'{name}_f{i}', mat, [q1, q2, q3], [.0094 * S, .0086 * S, .0070 * S], sides=6, subdiv=0, cap_round=.9))
    t0 = w + f * .022 * S + side * .022 * S + pn * .008 * S
    t1 = t0 + (f * .6 + side * thumb_out + pn * (thumb_in + .5 * k)).normalized() * .038 * S
    t2 = t1 + (f * .8 + pn * (.35 + .5 * k) - side * .25 * k).normalized() * .030 * S
    parts.append(tube(name + '_th', mat, [t0, t1, t2], [.0125 * S, .0105 * S, .0082 * S], sides=6, subdiv=0, cap_round=.9))
    return parts


def chappal(name, pal, ankle, toe_dir=(0, 0, -1), floor=0.0, length=.305, shoe=False):
    """Bare foot in a leather chappal (or a closed shoe when shoe=True)."""
    a = V(ankle)
    d = V((toe_dir[0], 0, toe_dir[2])).normalized()
    side = d.cross(Vector((0, 1, 0))).normalized()
    g = Vector((a.x, floor, a.z))
    parts = []
    fm = pal['sole'] if shoe else pal['skin']
    foot = [a + Vector((0, .01, 0)), g + d * -.035 + Vector((0, .045, 0)), g + d * .05 + Vector((0, .055, 0)),
            g + d * .13 + Vector((0, .038, 0)), g + d * .19 + Vector((0, .026, 0))]
    parts.append(tube(name + '_foot', fm, foot, [(.034, .034), (.034, .028), (.039, .028), (.043, .021), (.040, .015)],
                      sides=8, up=(0, 1, 0), subdiv=1, cap_round=.9))
    if not shoe:
        for i in range(3):
            o = (-.024, -.003, .02)[i]
            L = (.03, .025, .02)[i]
            c = g + d * (.205 + L * .3 - abs(o) * .25) + side * o * (1 if True else -1) + Vector((0, .014, 0))
            parts.append(ellip(f'{name}_toe{i}', fm, c, side * (.0105 if i == 0 else .011), Vector((0, .0085, 0)), d * L * .55, 6, 4))
    ang = math.atan2(-d.x, -d.z)
    c = g + d * (.238 - length / 2)          # sole front just past the toes
    parts.append(bl.box(name + '_sole', pal['sole'], (c.x, floor + .009, c.z), (.10, .018, length), rot=(0, ang, 0), bevel=.007, uv=False))
    if not shoe:
        sp = g + d * .09
        strap = [sp + side * -.047 + Vector((0, .014, 0)), sp + side * -.03 + Vector((0, .047, 0)), sp + Vector((0, .058, 0)),
                 sp + side * .03 + Vector((0, .047, 0)), sp + side * .047 + Vector((0, .014, 0))]
        parts.append(tube(name + '_strap', pal['strap'], strap, [(.012, .004)] * 5, sides=6, up=list(d for _ in range(5)), subdiv=0))
    return [set_smooth(p) for p in parts]


# ------------------------------------------------------------------ hair masks

def male_mask(u):
    x, y, z = u
    f = -z
    if f >= 0:
        thr = lerp(.02, .44, smooth(0, .8, f))
    else:
        thr = lerp(.02, -.55, smooth(0, .9, -f))
    if abs(x) > .78 and -.3 < f < .32:                       # sideburns
        thr = min(thr, lerp(-.30, thr, smooth(.08, .32, abs(f))))
    if f > .5:                                               # receding temples
        thr += .09 * gauss(abs(x) - .48, 0, .11, 1)
    return smooth(thr - .02, thr + .13, y)


def male_thick(u):
    x, y, z = u
    top = max(y, 0)
    wave = .0022 * math.sin(x * 23 + z * 9) * math.sin(y * 17 - x * 5)
    return .004 + .010 * top + .004 * smooth(.2, .8, -z) * top + wave


def female_mask(u):
    x, y, z = u
    f = -z
    if f >= 0:
        thr = lerp(-.12, .47, smooth(0, .85, f))
    else:
        thr = lerp(-.12, -.62, smooth(0, .8, -f))
    if f > .3:
        thr += .04 * gauss(x, 0, .25, 1)                     # widow's peak softness
    return smooth(thr - .02, thr + .10, y)


def female_thick(u):
    x, y, z = u
    f = -z
    part = 1 - .75 * gauss(x, 0, .045, 1) * smooth(-.1, .35, f) * smooth(.3, .9, y)
    combed = .0011 * math.sin(x * 75 + y * 6)
    return (.004 + .007 * max(y, 0) + .003 * smooth(-.2, .6, -f) * smooth(-.7, -.2, y)) * part + combed


# ------------------------------------------------------------------ assembly

def join_person(parts, name, dyn, pivot, offset=(0, 0, 0)):
    """Join parts into one dyn node. Geometry built around the local origin is moved
    by `offset` (game), and the node origin is put at `pivot` (game, after the move)."""
    objs = [p for p in parts if p is not None]
    ob = bl.join(objs, name)
    ob['kind'] = 'vc'
    ob['lm'] = 'main'
    ob['dyn'] = dyn
    pv = bl.gv(*pivot)
    me = ob.data
    me.transform(ob.matrix_world)
    ob.matrix_world = Matrix()
    me.transform(Matrix.Translation(bl.gv(*offset)))
    me.transform(Matrix.Translation(-pv))
    ob.location = pv
    set_smooth(ob)
    if 'UVMap' not in me.uv_layers:
        me.uv_layers.new(name='UVMap')
    bpy.context.view_layer.update()
    bl.world_uv(ob)
    return ob


def tris(ob):
    return sum(len(p.vertices) - 2 for p in ob.data.polygons)


def occluder(name, center, size, mat=None, rot=None):
    """Bake-only occluder (metaball cube: Cycles renders it, the exporter skips it)."""
    mb = bpy.data.metaballs.new(name)
    mb.resolution = .05
    mb.render_resolution = .04
    el = mb.elements.new(type='CUBE')
    el.radius = .03
    el.size_x, el.size_y, el.size_z = size[0] / 2, size[2] / 2, size[1] / 2
    ob = bpy.data.objects.new(name, mb)
    ob.location = bl.gv(*center)
    if rot is not None:
        ob.rotation_euler = bl.grot(*rot).to_euler()
    bpy.context.scene.collection.objects.link(ob)
    if mat is not None:
        mb.materials.append(mat)
    return ob


# ------------------------------------------------------------------ clothing pieces

def man_palette():
    return dict(
        shirt=M('shirt_khaki', 0x8a8670),
        shirt_d=M('shirt_khaki_seam', 0x8a8670, .62),
        button=M('button', 0xc9c2a8, .8),
        trousers=M('trousers', 0x47433c),
        skin=M('skin_m', 0x987053),
        lip=M('lip_m', 0x6e4636),
        hair=M('hair_m', 0x28231f),
        iris=M('iris', 0x120d0b),
        white=M('eyewhite', 0xb8ab98, .7),
        sole=M('sole', 0x2a221c),
        strap=M('strap', 0x4a3324),
        watch=M('watch', 0x2b2a28),
        steel=M('steel', 0x8c8a86),
    )


MAN_TORSO = [  # h, half width, depth front, depth back, z offset
    (-.085, .173, .121, .116, 0), (0, .168, .120, .111, 0), (.10, .163, .126, .107, -.004),
    (.20, .166, .125, .110, -.004), (.29, .174, .117, .114, -.002), (.36, .184, .107, .110, 0),
    (.415, .190, .096, .100, .004), (.448, .172, .082, .088, .006), (.466, .140, .070, .076, .008),
    (.481, .100, .060, .066, .010), (.491, .072, .054, .059, .010), (.496, .063, .050, .055, .010)]


def man_torso(name, pal, pelvis, lean=0.0, sections=MAN_TORSO, folds=True, seated=False):
    ob = loft(name, pal['shirt'], sections, pelvis, lean, seg=24, subdiv=1, cap_bottom=True)
    sp = spine(pelvis, lean)
    base = V(pelvis)
    cl, sl = math.cos(lean), math.sin(lean)

    def hloc(g):
        d = V(g) - base
        return d.y * cl + d.z * sl, -d.y * sl + d.z * cl

    if folds:
        def fn(g):
            h, z = hloc(g)
            x = g[0]
            dd = .0035 * math.sin((abs(x) * 1.7 + h * 1.0) * 38) * smooth(.04, .2, h) * smooth(.40, .28, h) * smooth(.06, .15, abs(x))
            dd += .003 * math.sin(h * 110 + x * 8) * smooth(.04, -.04, h)
            if seated:
                dd += .004 * math.sin(h * 70 + abs(x) * 25) * smooth(.12, .0, h) * (z < 0)
            return dd
        displace(ob, fn)
    return ob, sp


def man_shirt_details(name, pal, torso, sp, xs_y=(.40, .31, .22, .13, .04, -.05), pocket=True, collar_back=True):
    parts = []
    # collar band: stands around the neck, opens into a V at the front, points lying on the chest
    n = 16
    ring, ups = [], []
    for i in range(n + 1):
        a = -math.pi / 2 + .42 + (2 * math.pi - .84) * i / n       # leave the front gap
        r = .068
        c = sp(.492, math.sin(a) * r * .95 + .012, math.cos(a) * r)
        fr = max(0, -math.sin(a))
        c = c + Vector((0, -.022 * fr ** 2, -.006 * fr))
        ring.append(c)
        ups.append(Vector((math.cos(a), 0, math.sin(a))))
    parts.append(tube(name + '_collar', pal['shirt'], ring, [(.0055, .02)] * (n + 1), sides=6,
                      up=[Vector((0, 1, 0))] * (n + 1), subdiv=0))
    # placket + buttons
    pts = []
    for h in xs_y:
        p = sp(h)
        r = surf(torso, (p.x - .004, p.y, p.z - 1), (0, 0, 1))
        if r:
            pts.append(r[0] + Vector((0, 0, -.0012)))
    if len(pts) > 1:
        parts.append(ribbon(name + '_plk', pal['shirt_d'], pts, [Vector((.0115, 0, 0))] * len(pts), cols=1, thick=.0025, subdiv=0))
        for i, p in enumerate(pts[:-1]):
            q = lerp(p, pts[i + 1], .5) + Vector((0, 0, -.0025))
            parts.append(ellip(f'{name}_btn{i}', pal['button'], q, (.0052, 0, 0), (0, .0052, 0), (0, 0, .0022), 6, 4))
    # back yoke seam and centre box pleat
    yk = []
    for x in (-.17, -.11, -.05, 0, .05, .11, .17):
        o = sp(.405 - .02 * abs(x) / .17, .6, x)
        r = surf(torso, tuple(o), tuple(sp(.405, 0, x) - o))
        if r:
            yk.append(r[0] + r[1] * .0012)
    if len(yk) > 2:
        parts.append(tube(name + '_yoke', pal['shirt_d'], yk, [.0022] * len(yk), sides=4, subdiv=0))
    pl = []
    for hh in (.39, .25, .10, -.06):
        o = sp(hh, .6, 0)
        r = surf(torso, tuple(o), tuple(sp(hh, 0, 0) - o))
        if r:
            pl.append(r[0] + r[1] * .001)
    if len(pl) > 1:
        parts.append(tube(name + '_bpleat', pal['shirt_d'], pl, [(.006, .0016)] * len(pl), sides=4, subdiv=0, up=(0, 0, 1)))
    if pocket:
        # patch conformed to the chest: every vertex ray-cast onto the shirt
        cx, top = .082, sp(.33)
        xs = [cx - .05, cx - .025, cx, cx + .025, cx + .05]
        ys = [top.y, top.y - .04, top.y - .08, top.y - .115]
        grid = []
        for y in ys:
            row = []
            for x in xs:
                r = surf(torso, (x, y, top.z - 1), (0, 0, 1))
                row.append(r[0] + r[1] * .0022 if r else Vector((x, y, top.z - .12)))
            grid.append(row)
        nx = len(xs)
        verts = [v for row in grid for v in row]
        faces = [(j * nx + i, j * nx + i + 1, (j + 1) * nx + i + 1, (j + 1) * nx + i) for j in range(len(ys) - 1) for i in range(nx - 1)]
        pk = bl.mesh(name + '_pocket', pal['shirt'], [tuple(v) for v in verts], faces, uv=False)
        sd = pk.modifiers.new('solid', 'SOLIDIFY')
        sd.thickness = .0024
        sd.offset = 0
        bl.apply_mods(pk)
        parts.append(pk)
        parts.append(tube(name + '_ptop', pal['shirt_d'], [grid[0][0] + Vector((0, 0, -.0012)), grid[0][2] + Vector((0, 0, -.0016)),
                                                         grid[0][-1] + Vector((0, 0, -.0012))], [.0026] * 3, sides=5, subdiv=0))
    return [set_smooth(p) for p in parts]


def sleeve(name, mat, sh, el, frac=.56, r0=.056, r1=.060):
    """Half sleeve from the shoulder toward the elbow with a turned hem."""
    sh, el = V(sh), V(el)
    d = (el - sh).normalized()
    pts = [sh - d * .015, lerp(sh, el, frac * .45), lerp(sh, el, frac), lerp(sh, el, frac) + d * .012]
    return tube(name, mat, pts, [r0 * .85, r0, r1, r1 * .9], sides=8, subdiv=1, cap_round=.4)


def arm(name, skin_m, sh, el, wr, r=(.048, .043, .037, .029), up=None):
    sh, el, wr = V(sh), V(el), V(wr)
    pts = [sh, lerp(sh, el, .5), el, lerp(el, wr, .3), lerp(el, wr, .7), wr]
    rr = [r[0], r[1], r[2], r[2] * 1.12, r[3] * 1.12, (r[3] * 1.12, r[3] * .82)]
    return tube(name, skin_m, pts, rr, sides=8, subdiv=1, up=up or (0, 0, 1))


def ring_band(name, mat, center, axis, r, thick=.005, sides=5, n=12):
    c, a = V(center), V(axis).normalized()
    t1 = a.cross(Vector((0, 1, 0)) if abs(a.y) < .9 else Vector((1, 0, 0))).normalized()
    t2 = a.cross(t1).normalized()
    pts = [c + (t1 * math.cos(2 * math.pi * i / n) + t2 * math.sin(2 * math.pi * i / n)) * r for i in range(n)]
    return tube(name, mat, pts, [(thick, thick * 1.4)] * n, sides=sides, closed=True, subdiv=0, up=[a] * n)


def leg(name, mat, pts, radii, folds=None, sides=10):
    ob = tube(name, mat, pts, radii, sides=sides, subdiv=1, cap_round=.3)
    if folds:
        displace(ob, folds)
    return ob


def man_head(c, pal, pitch=0.0, yaw=0.0, seg=48, rings=32, name='m'):
    h = Head(c, pitch=pitch, yaw=yaw)
    parts = face_parts(h, name, pal, seg=seg, rings=rings)
    parts.append(h.shell(name + '_hair', pal['hair'], male_mask, male_thick, seg, rings))
    return h, parts


# ------------------------------------------------------------------ QA helpers

def qa_render(path, eye, look, hide=(), lens=35, res=(480, 640), samples=24):
    """Neutral, evenly lit inspection render: brightens the world, hides objects in `hide`
    (and every bake-only occluder), restores everything afterwards."""
    sc = bpy.context.scene
    w = sc.world.node_tree.nodes['Background']
    old = tuple(w.inputs[0].default_value), w.inputs[1].default_value
    w.inputs[0].default_value = (.35, .35, .38, 1)
    w.inputs[1].default_value = 1.0
    hidden = []
    for o in sc.objects:
        if o.name in hide or o.name.startswith('occ_') or o.type == 'LIGHT':
            if not o.hide_render:
                o.hide_render = True
                hidden.append(o)
    try:
        bl.preview(path, eye, look, lens=lens, res=res, samples=samples)
    finally:
        for o in hidden:
            o.hide_render = False
        w.inputs[0].default_value = old[0]
        w.inputs[1].default_value = old[1]


def bake_only_ring(name, center, radius, tube_r, rot=(0, 0, 0)):
    """Torus that Cycles renders/occludes but the glTF export skips (curve object)."""
    cu = bpy.data.curves.new(name, 'CURVE')
    cu.dimensions = '3D'
    cu.bevel_depth = tube_r
    cu.bevel_resolution = 2
    sp = cu.splines.new('POLY')
    n = 24
    sp.points.add(n - 1)
    for i in range(n):
        a = 2 * math.pi * i / n
        sp.points[i].co = (radius * math.cos(a), radius * math.sin(a), 0, 1)
    sp.use_cyclic_u = True
    ob = bpy.data.objects.new(name, cu)
    # torus lies in the game XY plane (axis along game z), then tilted like world.js
    R = bl.grot(*rot)
    ob.matrix_world = Matrix.Translation(bl.gv(*center)) @ R.to_4x4() @ bl.C.to_4x4()
    bpy.context.scene.collection.objects.link(ob)
    return ob


def bbox(ob):
    vs = [ob.matrix_world @ v.co for v in ob.data.vertices]
    g = [(v.x, v.z, -v.y) for v in vs]
    return tuple(min(p[i] for p in g) for i in range(3)), tuple(max(p[i] for p in g) for i in range(3))
