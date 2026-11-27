"""Geometry helpers for the HD scene passes (profiles, sweeps, tiles, tubes, outlines).

All helpers take GAME coordinates (metres, +Y up), like bl.py, and return bl objects
(world-space triplanar UVs, kind/lm props) unless noted.

    import hdkit as K
    K.sweep('cornice', mat, [(-5, 0, .1), (5, 0, .1)], [(0, 3.7), (.1, 3.7), (.1, 3.8), (0, 3.85)])
    K.lathe('pot', mat, (x, 0, z), [(.1, 0), (.16, .2), (.1, .32)], seg=14)
    K.outline('bracket', mat, pts_uv, origin, uax, normal, thick)
    K.tube('wire', mat, pts, .005)
    K.tile_roof('roof', mat, ea, eb, ra, rb)      # stepped Mangalore tile rows + wavy eave
    K.ridge_tiles('ridge', mat, a, b)
"""
import math
import bmesh
import numpy as np
from mathutils import Vector
import bl


def V(p):
    return Vector(p)


def smooth(ob, on=True):
    for p in ob.data.polygons:
        p.use_smooth = on
    return ob


def hd(ob):
    """purely decorative extra detail: hidden in the LIGHT tier"""
    ob['hd_only'] = True
    return ob


def recalc(ob):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(ob.data)
    bm.free()
    return ob


def newell(pts):
    n = Vector((0, 0, 0))
    for i in range(len(pts)):
        a, b = Vector(pts[i]), Vector(pts[(i + 1) % len(pts)])
        n.x += (a.y - b.y) * (a.z + b.z)
        n.y += (a.z - b.z) * (a.x + b.x)
        n.z += (a.x - b.x) * (a.y + b.y)
    return n


def _face(verts, idx, want):
    """return idx ordered so the polygon normal points along `want`"""
    n = newell([verts[i] for i in idx])
    return list(idx) if n.dot(Vector(want)) >= 0 else list(idx)[::-1]


# ------------------------------------------------------------------ sweeps

def sweep(name, mat, path, profile, W=(0, 1, 0), closed=False, caps=True, close_profile=False, flip=False, **kw):
    """Extrude a 2D profile along a polyline.
    profile: [(p, q)] p = outward (S = T x W), q = along W. Order: start on the wall (0, q0), go
    outward, along W, back in (so faces point outward). close_profile adds the last->first face."""
    W = V(W).normalized()
    P = [V(p) for p in path]
    n = len(P)
    segs = [(P[(i + 1) % n] - P[i]) for i in range(n if closed else n - 1)]
    Ss = [s.normalized().cross(W).normalized() for s in segs]
    if flip:
        Ss = [-s for s in Ss]
    verts = []
    for i in range(n):
        if closed:
            s1, s2 = Ss[i - 1], Ss[i % len(Ss)]
        else:
            s1 = Ss[max(0, i - 1)]
            s2 = Ss[min(i, len(Ss) - 1)]
        sa = (s1 + s2).normalized()
        k = 1.0 / max(.3, sa.dot(s1))
        for p, q in profile:
            verts.append(P[i] + sa * (p * k) + W * q)
    m = len(profile)
    faces = []
    rng = range(n if closed else n - 1)
    for i in rng:
        i2 = (i + 1) % n
        for j in range(m if close_profile else m - 1):
            j2 = (j + 1) % m
            f = (i * m + j, i2 * m + j, i2 * m + j2, i * m + j2)
            faces.append(f[::-1] if flip else f)
    if caps and not closed:
        t0 = segs[0].normalized()
        t1 = segs[-1].normalized()
        faces.append(_face(verts, range(0, m), -t0))
        faces.append(_face(verts, range((n - 1) * m, n * m), t1))
    return bl.mesh(name, mat, [tuple(v) for v in verts], faces, **kw)


def lathe(name, mat, base, profile, seg=12, cap_bottom=True, cap_top=True, smooth_=True, **kw):
    """Surface of revolution around a vertical axis through base. profile [(r, y)] bottom->top."""
    verts, faces = [], []
    n = len(profile)
    for r_, y in profile:
        for i in range(seg):
            a = 2 * math.pi * i / seg
            verts.append((base[0] + r_ * math.cos(a), base[1] + y, base[2] + r_ * math.sin(a)))
    for j in range(n - 1):
        for i in range(seg):
            a, b = j * seg + i, j * seg + (i + 1) % seg
            faces.append((a, a + seg, b + seg, b))
    if cap_bottom:
        faces.append(tuple(range(seg)))
    if cap_top:
        faces.append(tuple(range((n - 1) * seg, n * seg))[::-1])
    ob = bl.mesh(name, mat, verts, faces, **kw)
    recalc(ob)
    bl.world_uv(ob)
    if smooth_:
        smooth(ob)
        # keep caps flat-looking: caps are planar anyway
    return ob


# ------------------------------------------------------------------ planar outlines

def outline(name, mat, pts, origin, uax, normal, thick, center=False, back=True, **kw):
    """Extruded planar polygon. pts: [(u, v)] CCW in the (uax, vax) plane where vax = normal x uax.
    Front face lies at origin (or centred on it with center=True) and faces `normal`."""
    o, u, n = V(origin), V(uax).normalized(), V(normal).normalized()
    v = n.cross(u).normalized()
    if center:
        o = o + n * (thick / 2)
    front = [o + u * a + v * b for a, b in pts]
    back = [p - n * thick for p in front]
    verts = [tuple(p) for p in front + back]
    m = len(pts)
    faces = [_face(verts, range(m), n)] + ([_face(verts, range(m, 2 * m), -n)] if back else [])
    # side quads (orientation from the outline winding)
    ccw = newell(front).dot(n) > 0
    for k in range(m):
        k2 = (k + 1) % m
        f = (k, m + k, m + k2, k2)
        faces.append(f if ccw else f[::-1])
    return bl.mesh(name, mat, verts, faces, **kw)


def ragged(u0, u1, base, amp, n, rng, smooth_=2):
    """list of (u, v) along u0->u1 with v = base(u) + noise*amp"""
    us = np.linspace(u0, u1, n)
    r = rng.uniform(-1, 1, n)
    for _ in range(smooth_):
        r = np.convolve(np.pad(r, 1, mode='edge'), [.25, .5, .25], 'valid')
    # occasional deeper bites
    bite = (rng.uniform(0, 1, n) > .86) * rng.uniform(.5, 1.4, n)
    return [(float(u), float(base(u) + amp * (rr + bb))) for u, rr, bb in zip(us, r, bite)]


# ------------------------------------------------------------------ tubes

def tube(name, mat, pts, r, seg=6, caps=True, **kw):
    """Round tube along a polyline (parallel transport frames). r: float or list per point."""
    P = [V(p) for p in pts]
    n = len(P)
    rs = r if isinstance(r, (list, tuple, np.ndarray)) else [r] * n
    T = []
    for i in range(n):
        a, b = P[max(0, i - 1)], P[min(n - 1, i + 1)]
        T.append((b - a).normalized())
    up = Vector((0, 1, 0)) if abs(T[0].y) < .9 else Vector((1, 0, 0))
    N = T[0].cross(up).normalized()
    verts = []
    for i in range(n):
        if i:
            N = (N - T[i] * N.dot(T[i])).normalized()
        B = T[i].cross(N)
        for k in range(seg):
            a = 2 * math.pi * k / seg
            verts.append(tuple(P[i] + (N * math.cos(a) + B * math.sin(a)) * rs[i]))
    faces = []
    for i in range(n - 1):
        for k in range(seg):
            k2 = (k + 1) % seg
            faces.append((i * seg + k, i * seg + k2, (i + 1) * seg + k2, (i + 1) * seg + k))
    if caps:
        faces.append(_face(verts, range(seg), -T[0]))
        faces.append(_face(verts, range((n - 1) * seg, n * seg), T[-1]))
    ob = bl.mesh(name, mat, verts, faces, **kw)
    return smooth(ob)


def spiral(cx, cy, r0, r1, turns, a0=0.0, n=24, plane='xy', z=0.0, sign=1):
    """points of an Archimedean spiral (for iron scrolls) in the game xy plane at depth z"""
    out = []
    for i in range(n + 1):
        t = i / n
        a = a0 + sign * 2 * math.pi * turns * t
        r = r0 + (r1 - r0) * t
        out.append((cx + r * math.cos(a), cy + r * math.sin(a), z))
    return out


# ------------------------------------------------------------------ roofs

TILE_ROWS_PER_IMAGE = 6       # clay_roof_tiles: 6 tile rows per texture tile along V
TILE_ROW_PHASE = 0.109        # V of the lower edge (shadow line) of a tile row


def tile_roof(name, mat, ea, eb, ra, rb, row=0.40, t=0.028, under=0.06, wave=True, col=0.22, amp=0.014,
              verges=True, **kw):
    """Mangalore tile roof plane from eave line ea->eb up to ridge line ra->rb (game points).
    Rows of tiles are stepped (each row's lower lip stands proud by t) and the eave row has a
    scalloped edge (one hump per tile column). UVs: U along the eave, V up the slope, so the
    clay_roof_tiles rows line up with the geometric steps (1 image = 6 rows)."""
    ea, eb, ra, rb = V(ea), V(eb), V(ra), V(rb)
    L = ((ra + rb) / 2 - (ea + eb) / 2).length
    n = max(1, round(L / row))
    rowlen = L / n
    meters = rowlen * TILE_ROWS_PER_IMAGE
    N = (eb - ea).cross(ra - ea).normalized()
    if N.y < 0:
        N = -N
    W = (eb - ea).length
    verts, faces, uvs = [], [], []

    def at(s, f):          # s along slope 0..1, f across 0..1
        e = ea.lerp(eb, f)
        r_ = ra.lerp(rb, f)
        return e.lerp(r_, s)

    def add(p, uv):
        verts.append(tuple(p))
        uvs.append(uv)
        return len(verts) - 1

    def quad_strip(edge_a, edge_b):   # two lists of vertex ids, same length -> faces
        for i in range(len(edge_a) - 1):
            faces.append((edge_a[i], edge_a[i + 1], edge_b[i + 1], edge_b[i]))

    nc = max(2, int(round(W / col)) * 4) if wave else 1
    fs0 = [i / nc for i in range(nc + 1)]

    def hump(f):
        if not wave:
            return 0.0
        u = f * W / col
        return amp * (abs(math.sin(math.pi * u)) - .5)

    for k in range(n):
        s0, s1 = k / n, (k + 1) / n
        fs = fs0 if k == 0 else [0.0, 1.0]
        v0 = TILE_ROW_PHASE + k / TILE_ROWS_PER_IMAGE
        v1 = v0 + 1 / TILE_ROWS_PER_IMAGE
        lo_top, hi, lip_bot = [], [], []
        for f in fs:
            u = f * W / meters
            h = hump(f) if k == 0 else 0.0
            lo_top.append(add(at(s0, f) + N * (t + h), (u, v0)))
            hi.append(add(at(s1, f), (u, v1)))
            lip_bot.append(add(at(s0, f) + N * (-under if k == 0 else 0.0), (u, v0 - .018)))
        # top surface of the row (lower edge proud by t)
        for i in range(len(fs) - 1):
            faces.append(_face(verts, (lo_top[i], lo_top[i + 1], hi[i + 1], hi[i]), N))
            faces.append(_face(verts, (lip_bot[i], lip_bot[i + 1], lo_top[i + 1], lo_top[i]),
                               (ea - ra).normalized()))
    # underside
    ub = [add(at(0, 0) - N * under, (0, 0)), add(at(0, 1) - N * under, (0, 0)),
          add(at(1, 1) - N * under, (0, 0)), add(at(1, 0) - N * under, (0, 0))]
    faces.append(_face(verts, ub, -N))
    # verges (sawtooth side profiles)
    if verges:
        for f, sgn in ((0.0, -1), (1.0, 1)):
            side = (eb - ea).normalized() * sgn
            for k in range(n):
                h = hump(f) if k == 0 else 0.0
                a = add(at(k / n, f) - N * under, (0, 0))
                b = add(at((k + 1) / n, f) - N * under, (0, 0))
                lo = add(at(k / n, f) + N * (t + h), (0, 0))
                hi_ = add(at((k + 1) / n, f), (0, 0))
                faces.append(_face(verts, (a, b, hi_, lo), side))
        # ridge end (hidden under ridge tiles)
        rr = [add(at(1, 0) - N * under, (0, 0)), add(at(1, 1) - N * under, (0, 0)),
              add(at(1, 1), (0, 0)), add(at(1, 0), (0, 0))]
        faces.append(_face(verts, rr, (ra - ea).normalized()))
    custom = len(faces)
    ob = bl.mesh(name, mat, verts, faces, **kw)
    # custom UVs (slope-aligned) for the tile faces; triplanar for the rest
    me = ob.data
    uvl = me.uv_layers['UVMap'].data
    tilefaces = 2 * (len(fs0) - 1) + 2 * (n - 1)
    for pi, poly in enumerate(me.polygons):
        if pi >= tilefaces:
            break
        for li in poly.loop_indices:
            uvl[li].uv = uvs[me.loops[li].vertex_index]
    return ob


def ridge_tiles(name, mat, a, b, r=0.11, seglen=0.42, seg=6, flare=1.12, lift=0.0, **kw):
    """row of half-round ridge tiles from a to b (each slightly flared, overlapping)"""
    A, B = V(a), V(b)
    d = B - A
    Lt = d.length
    T = d.normalized()
    up = Vector((0, 1, 0))
    side = T.cross(up).normalized()
    upv = side.cross(T).normalized()
    if upv.y < 0:
        upv = -upv
    nseg = max(1, int(math.ceil(Lt / (seglen - .04))))
    verts, faces = [], []
    for k in range(nseg):
        s0 = k * (Lt / nseg)
        s1 = min(Lt, s0 + Lt / nseg + .04)
        base = len(verts)
        rings = [(s0, r * flare), (s0 + .03, r * flare * .97), (s1, r)]
        for (s, rr) in rings:
            for i in range(seg + 1):
                ang = math.pi * i / seg
                p = A + T * s + upv * (lift + rr * math.sin(ang) * .8) + side * (rr * math.cos(ang))
                verts.append(tuple(p))
        for j in range(len(rings) - 1):
            for i in range(seg):
                a_ = base + j * (seg + 1) + i
                faces.append(_face(verts, (a_, a_ + 1, a_ + seg + 2, a_ + seg + 1), upv * 0 + (V(verts[a_]) - (A + T * rings[j][0] + upv * lift))))
        # front lip (thickness ring)
        lipb = len(verts)
        for i in range(seg + 1):
            ang = math.pi * i / seg
            rr = r * flare - .018
            verts.append(tuple(A + T * s0 + upv * (lift + rr * math.sin(ang) * .8) + side * (rr * math.cos(ang))))
        for i in range(seg):
            faces.append(_face(verts, (base + i, base + i + 1, lipb + i + 1, lipb + i), -T))
    ob = bl.mesh(name, mat, verts, faces, **kw)
    return smooth(ob)


def scallop_points(L, depth, n, sc, drop=0.0, arc=8):
    """CCW outline of a board 0..L (top v=0) with n scallops on its lower edge."""
    pts = [(0.0, 0.0), (0.0, -depth)]
    for i in range(n):
        u0 = i * L / n
        for k in range(1, arc):
            f = k / arc
            pts.append((u0 + f * L / n, -depth - sc * math.sin(math.pi * f)))
        if drop and i < n - 1:
            u = (i + 1) * L / n
            pts.append((u - .012, -depth - drop * .6))
            pts.append((u, -depth - drop))
            pts.append((u + .012, -depth - drop * .6))
        else:
            pts.append(((i + 1) * L / n, -depth))
    pts.append((L, -depth))
    pts.append((L, 0.0))
    # dedupe consecutive
    out = []
    for p in pts:
        if not out or abs(out[-1][0] - p[0]) + abs(out[-1][1] - p[1]) > 1e-5:
            out.append(p)
    if abs(out[0][0] - out[-1][0]) + abs(out[0][1] - out[-1][1]) < 1e-5:
        out.pop()
    return out


def bracket_points(L, H, top=0.07, curl=0.05):
    """carved wooden bracket (kani) outline: horizontal arm L under a beam, ogee curve down to H
    at the post. u=0 at the post, v=0 at the beam soffit; CCW."""
    pts = [(0.0, 0.0), (0.0, -H)]
    n = 14
    for i in range(1, n + 1):
        f = i / n
        u = f * L
        # ogee from the post (bottom) to the arm tip
        g = f * f * (3 - 2 * f)
        v = -H + (H - top) * g + .035 * math.sin(f * math.pi * 2)
        pts.append((u * .96, v))
    # rolled tip
    pts += [(L, -top + .01), (L + curl * .3, -top * .5), (L, 0.0)]
    return pts
