"""Geometry + material helpers for the HD interior rebuild (needs bpy; uses bl).

All points are GAME coordinates (x right, y up, z toward the road), like bl.

  hdmat(name, maps, meters, kind)      material from explicit albedo/normal/rough paths
  sweep(name, mat, path, profile, W)   profile swept along a polyline with mitred joints
  lathe(name, mat, base, prof, seg)    turned part (legs, finials, pots)
  prism(name, mat, pts2d, origin, U, V, depth)   extruded flat outline (corbels, crests)
  rosette(name, mat, center, N, U, R, petals, h) carved lotus boss
  planks(...)                          ceiling boards with gaps
  peel(name, ...)                      chipped plaster patch with exposed brick
  web(name, mat, O, A, C)              alpha cut-out cobweb triangle
  tris(objs)                           triangle count
"""
import math
import numpy as np
import bpy
import bl


def V(*a):
    return np.array(a, float)


def _n(v):
    v = np.asarray(v, float)
    L = np.linalg.norm(v)
    return v / L if L > 1e-12 else v


# ------------------------------------------------------------------ materials

def hdmat(name, maps, meters, kind='lm', double=False, normal_strength=1.0, rough_mul=None):
    """Same node layout as bl.material(pbr=...), but with explicit map paths (custom albedo)."""
    if name in bl._mats:
        return bl._mats[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes['Principled BSDF']
    p.inputs['Roughness'].default_value = 0.85
    uv = nt.nodes.new('ShaderNodeUVMap'); uv.uv_map = 'UVMap'

    def img(path, srgb):
        n = nt.nodes.new('ShaderNodeTexImage')
        n.image = bpy.data.images.load(path, check_existing=True)
        if not srgb:
            n.image.colorspace_settings.name = 'Non-Color'
        nt.links.new(uv.outputs['UV'], n.inputs['Vector'])
        return n
    a = img(maps['albedo'], True); a.name = 'BaseTex'
    nt.links.new(a.outputs['Color'], p.inputs['Base Color'])
    if maps.get('rough'):
        nt.links.new(img(maps['rough'], False).outputs['Color'], p.inputs['Roughness'])
    if maps.get('normal'):
        nm = nt.nodes.new('ShaderNodeNormalMap'); nm.inputs['Strength'].default_value = normal_strength
        nt.links.new(img(maps['normal'], False).outputs['Color'], nm.inputs['Color'])
        nt.links.new(nm.outputs['Normal'], p.inputs['Normal'])
    m.use_backface_culling = not double
    m['kind'] = kind
    m['meters'] = meters
    m['double'] = bool(double)
    bl._mats[name] = m
    return m


def flat(name, color, kind='vc', rough=0.6):
    m = bl.material(name, color=color, kind=kind)
    m.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = rough
    return m


# ------------------------------------------------------------------ geometry

def sweep(name, mat, path, profile, W, flip=False, closed=False, **kw):
    """Sweep a closed 2D outline along a polyline.
    profile: [(a, b), ...] closed outline; a is measured along the 'side' direction
    (cross(tangent, W), negated with flip), b along W. Joints are mitred."""
    P = [V(*p) for p in path]
    Wv = _n(W)
    n = len(P)
    segs = [(i, (i + 1) % n) for i in range(n if closed else n - 1)]
    T = [_n(P[b] - P[a]) for a, b in segs]

    def side(t):
        s = _n(np.cross(t, Wv))
        return -s if flip else s
    A = []
    for i in range(n):
        if closed:
            t0, t1 = T[i - 1], T[i % len(T)]
        else:
            t0 = T[max(i - 1, 0)]; t1 = T[min(i, len(T) - 1)]
        a0, a1 = side(t0), side(t1)
        A.append((a0 + a1) / (1 + float(np.dot(a0, a1))))
    m = len(profile)
    verts, faces = [], []
    for i in range(n):
        for (pa, pb) in profile:
            verts.append(tuple(P[i] + A[i] * pa + Wv * pb))
    for a, b in segs:
        for k in range(m):
            k2 = (k + 1) % m
            faces.append((a * m + k, a * m + k2, b * m + k2, b * m + k))
    if not closed:
        faces.append(tuple(range(m))[::-1])
        faces.append(tuple((n - 1) * m + k for k in range(m)))
    ob = bl.mesh(name, mat, verts, faces, **kw)
    _fix_normals(ob)
    return ob


def _fix_normals(ob):
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(ob.data)
    bm.free()
    bl.world_uv(ob)
    return ob


def lathe(name, mat, base, prof, seg=12, smooth=True, **kw):
    """prof: [(r, dy), ...] bottom to top, revolved around the vertical through base."""
    bx, by, bz = base
    verts, faces = [], []
    for r, dy in prof:
        for k in range(seg):
            t = 2 * math.pi * k / seg
            verts.append((bx + r * math.cos(t), by + dy, bz + r * math.sin(t)))
    for j in range(len(prof) - 1):
        for k in range(seg):
            a, b = j * seg + k, j * seg + (k + 1) % seg
            faces.append((a, b, b + seg, a + seg))
    if prof[0][0] > 1e-4:
        faces.append(tuple(range(seg))[::-1])
    if prof[-1][0] > 1e-4:
        faces.append(tuple((len(prof) - 1) * seg + k for k in range(seg)))
    ob = bl.mesh(name, mat, verts, faces, smooth=smooth, **kw)
    _fix_normals(ob)
    for f in ob.data.polygons:
        f.use_smooth = smooth
    return ob


def turned_leg(name, mat, base, h, r=0.03, seg=10, style=0, **kw):
    """Classic turned leg from the floor (base y) up to h: foot, vase, rings, square-ish top."""
    if style == 0:
        P = [(0.55, 0), (0.75, .02), (0.8, .05), (0.55, .09), (0.6, .16), (0.95, .30), (1.0, .38), (0.7, .52),
             (0.55, .62), (0.8, .66), (0.8, .70), (0.55, .74), (0.65, .80), (1.15, .84), (1.15, .88), (1.1, 1.0)]
    else:   # cabriole-ish bulb + bun foot
        P = [(0.6, 0), (1.0, .03), (1.05, .07), (0.6, .12), (0.55, .30), (0.7, .45), (1.0, .58), (0.95, .66),
             (0.6, .74), (0.8, .80), (0.8, .84), (1.1, .88), (1.1, 1.0)]
    return lathe(name, mat, base, [(r * a, h * b) for a, b in P], seg=seg, **kw)


def prism(name, mat, pts2d, origin, U, Vv, depth, **kw):
    """Extrude a planar outline (u, v) in the plane origin + u*U + v*V by depth along U x V."""
    O, U_, V_ = V(*origin), _n(U), _n(Vv)
    N = _n(np.cross(U_, V_))
    m = len(pts2d)
    verts = [tuple(O + U_ * u + V_ * v - N * depth / 2) for u, v in pts2d] + \
            [tuple(O + U_ * u + V_ * v + N * depth / 2) for u, v in pts2d]
    faces = [tuple(range(m))[::-1], tuple(range(m, 2 * m))]
    for k in range(m):
        k2 = (k + 1) % m
        faces.append((k, k2, m + k2, m + k))
    ob = bl.mesh(name, mat, verts, faces, **kw)
    return _fix_normals(ob)


def rosette(name, mat, center, N, U, R, petals=8, h=0.012, rings=4, seg=None, **kw):
    """Carved lotus boss on a surface with outward normal N."""
    C, N_, U_ = V(*center), _n(N), _n(U)
    W_ = np.cross(N_, U_)
    seg = seg or petals * 4
    verts = [tuple(C + N_ * h)]
    for j in range(1, rings + 1):
        t = j / rings
        for k in range(seg):
            th = 2 * math.pi * k / seg
            rr = R * t * (0.72 + 0.28 * abs(math.cos(petals * th / 2)) ** 0.6)
            z = h * (1 - t ** 2) ** 0.7 + h * 0.25 * (1 - t) * abs(math.cos(petals * th / 2))
            verts.append(tuple(C + (U_ * math.cos(th) + W_ * math.sin(th)) * rr + N_ * z))
    faces = [(0, 1 + k, 1 + (k + 1) % seg) for k in range(seg)]
    for j in range(rings - 1):
        for k in range(seg):
            a = 1 + j * seg + k; b = 1 + j * seg + (k + 1) % seg
            faces.append((a, a + seg, b + seg, b))
    ob = bl.mesh(name, mat, verts, faces, smooth=True, **kw)
    # orient faces toward N
    me = ob.data
    for p in me.polygons:
        pass
    import bmesh
    bm = bmesh.new(); bm.from_mesh(me)
    Nb = bl.gv(*N_)
    flip = [f for f in bm.faces if f.normal.dot(Nb) < 0]
    if flip:
        bmesh.ops.reverse_faces(bm, faces=flip)
    bm.to_mesh(me); bm.free()
    bl.world_uv(ob)
    for f in me.polygons:
        f.use_smooth = True
    return ob


def planks(tag, mat, x0, x1, z0, z1, y, board=0.16, gap=0.007, th=0.022, along='z', seed=3, joints=(), **kw):
    """Ceiling boards under the plane y (bottom face + two sides), running along `along`.
    joints: positions along the board direction where some boards are butted (staggered)."""
    rng = np.random.default_rng(seed)
    verts, faces = [], []
    a0, a1, b0, b1 = (x0, x1, z0, z1) if along == 'z' else (z0, z1, x0, x1)
    k = 0
    c = a0
    while c < a1 - 1e-3:
        w = min(board * rng.uniform(.85, 1.15), a1 - c)
        cuts = [b0] + sorted(j + rng.uniform(-.25, .25) for j in joints if (k % 2 == 0)) + [b1]
        sag = rng.uniform(0, .006)
        for s0, s1 in zip(cuts[:-1], cuts[1:]):
            yy = y - th - sag
            q0, q1 = c + gap / 2, c + w - gap / 2
            pts = [(q0, yy, s0), (q1, yy, s0), (q1, yy, s1), (q0, yy, s1), (q0, y, s0), (q1, y, s0), (q1, y, s1), (q0, y, s1)]
            if along != 'z':
                pts = [(p[2], p[1], p[0]) for p in pts]
            base = len(verts)
            verts += pts
            faces += [(base + 0, base + 1, base + 2, base + 3), (base + 0, base + 3, base + 7, base + 4), (base + 1, base + 5, base + 6, base + 2)]
        c += w
        k += 1
    ob = bl.mesh(tag, mat, verts, faces, **kw)
    # bottom faces must look down, sides outward: recompute from box-like topology
    import bmesh
    bm = bmesh.new(); bm.from_mesh(ob.data)
    for f in bm.faces:
        cen = f.calc_center_median()
        n = f.normal
        if abs(n.z) > .5:       # blender z = game y
            if n.z > 0:
                f.normal_flip()
    bm.to_mesh(ob.data); bm.free()
    # side faces: point away from board centre
    me = ob.data
    import bmesh as _b
    bm = _b.new(); bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    for i, f in enumerate(bm.faces):
        if abs(f.normal.z) < .5:
            board_id = f.verts[0].index // 8
            cen = sum((bm.verts[board_id * 8 + q].co for q in range(8)), bl.Vector()) / 8
            if f.normal.dot(f.calc_center_median() - cen) < 0:
                f.normal_flip()
    bm.to_mesh(me); bm.free()
    bl.world_uv(ob)
    return ob


def peel(name, wall_mat, brick_mat, center, N, R, seed=1, lip=0.014, **kw):
    """Chipped-off lime plaster: an irregular hole showing brick, with the plaster's
    broken edge (thickness `lip`) and a feathered rim that blends back into the wall.
    center: point ON the wall surface; N: wall normal into the room."""
    rng = np.random.default_rng(seed)
    C, N_ = V(*center), _n(N)
    U_ = _n(np.cross(V(0, 1, 0), N_)) if abs(N_[1]) < .9 else V(1, 0, 0)
    W_ = np.cross(N_, U_)
    K = 28
    ph = rng.uniform(0, 6.28, 4)
    rad = []
    for k in range(K):
        t = 2 * math.pi * k / K
        r = R * (1 + .28 * math.sin(2 * t + ph[0]) + .16 * math.sin(3 * t + ph[1]) + .10 * math.sin(5 * t + ph[2]) + rng.uniform(-.08, .08))
        rad.append(max(r, R * .35))
    ring = lambda k, r, off: tuple(C + (U_ * math.cos(2 * math.pi * k / K) + W_ * math.sin(2 * math.pi * k / K)) * r + N_ * off)
    bverts = [tuple(C + N_ * .0015)] + [ring(k, rad[k] * 1.02, .0015) for k in range(K)]
    bfaces = [(0, 1 + k, 1 + (k + 1) % K) for k in range(K)]
    brick = bl.mesh(name + '_brick', brick_mat, bverts, bfaces, **kw)
    # plaster: broken edge (cliff) + lip ring + feather ring
    verts, faces = [], []
    out1 = [rad[k] * (1.0 + rng.uniform(.10, .25)) for k in range(K)]
    out2 = [out1[k] + R * rng.uniform(.25, .45) for k in range(K)]
    for k in range(K):
        verts += [ring(k, rad[k], .0015), ring(k, rad[k] * 1.01, lip), ring(k, out1[k], lip * .8), ring(k, out2[k], .0008)]
    for k in range(K):
        a, b = k * 4, ((k + 1) % K) * 4
        for q in range(3):
            faces.append((a + q, b + q, b + q + 1, a + q + 1))
    rim = bl.mesh(name + '_rim', wall_mat, verts, faces, **kw)
    for ob in (brick, rim):
        import bmesh
        bm = bmesh.new(); bm.from_mesh(ob.data)
        Nb = bl.gv(*N_)
        for f in bm.faces:
            if f.normal.dot(Nb) < -0.2:
                f.normal_flip()
        bm.to_mesh(ob.data); bm.free()
        bl.world_uv(ob)
    return brick, rim


def web(name, mat, O, A, Cc, **kw):
    """Cut-out cobweb triangle anchored at corner O (texture origin)."""
    ob = bl.mesh(name, mat, [O, A, Cc], [(0, 1, 2)], **kw)
    me = ob.data
    uvl = me.uv_layers['UVMap'].data
    for li, uvv in zip(me.polygons[0].loop_indices, ((0, 1), (1, 1), (0, 0))):
        uvl[li].uv = uvv
    return ob


def strand(name, mat, a, b, sag=0.03, r=0.0012, n=5, **kw):
    """A sagging single thread (dusty cobweb strand)."""
    pts = []
    for i in range(n + 1):
        t = i / n
        p = V(*a) * (1 - t) + V(*b) * t
        p[1] -= sag * 4 * t * (1 - t)
        pts.append(tuple(p))
    obs = [bl.rod(f'{name}_{i}', mat, pts[i], pts[i + 1], r, seg=3, **kw) for i in range(n)]
    return obs


def tris(objs=None):
    objs = objs or [o for o in bpy.context.scene.objects if o.type == 'MESH']
    return sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in objs)


def hd(ob):
    """mark decorative detail as HD-only (hidden in the LIGHT tier)"""
    if isinstance(ob, (list, tuple)):
        for o in ob:
            hd(o)
        return ob
    ob['hd_only'] = True
    return ob


# ------------------------------------------------------------------ profiles (a = out from the wall, b = along W)

SKIRTING = [(0, 0), (0.020, 0), (0.020, 0.105), (0.016, 0.112), (0.017, 0.120), (0.013, 0.128), (0.010, 0.140),
            (0.008, 0.148), (0.004, 0.152), (0, 0.153)]
DADO = [(0, -0.030), (0.008, -0.030), (0.010, -0.024), (0.018, -0.016), (0.024, -0.004), (0.026, 0.006),
        (0.022, 0.016), (0.014, 0.022), (0.014, 0.028), (0.006, 0.030), (0, 0.030)]
PICTURE_RAIL = [(0, -0.028), (0.006, -0.028), (0.014, -0.018), (0.022, -0.006), (0.024, 0.006), (0.016, 0.014),
                (0.016, 0.022), (0.006, 0.026), (0, 0.026)]
# plaster cornice under a ceiling at b=0, hanging down (b negative)
CORNICE = [(0, 0), (0, -0.150), (0.010, -0.150), (0.012, -0.135), (0.020, -0.128), (0.024, -0.118), (0.030, -0.110),
           (0.046, -0.090), (0.062, -0.075), (0.080, -0.060), (0.090, -0.052), (0.096, -0.045), (0.096, -0.035),
           (0.110, -0.030), (0.114, -0.018), (0.122, -0.012), (0.126, 0)]
# architrave: a = away from the opening, b = out of the wall
ARCHITRAVE = [(0, 0), (0, 0.020), (0.010, 0.026), (0.020, 0.028), (0.035, 0.024), (0.040, 0.030), (0.060, 0.032),
              (0.090, 0.030), (0.110, 0.026), (0.118, 0.032), (0.126, 0.034), (0.132, 0.028), (0.135, 0.018), (0.135, 0)]
PANEL_MOULD = [(0, 0), (0, 0.012), (0.006, 0.016), (0.012, 0.012), (0.018, 0.006), (0.022, 0)]
FRAME = [(0, 0), (0, 0.030), (0.010, 0.036), (0.022, 0.034), (0.030, 0.026), (0.040, 0.028), (0.048, 0.022), (0.050, 0)]


def casing(tag, mat, mat_vc, xa, xb, ytop, zw, wn, ybot=0.0, plinth=True, head=True, dentils=False, lm='main', w=0.135):
    """Profiled, mitred door/window casing on a wall plane z=zw facing wn (+-1), opening x xa..xb
    (inner edge) up to ytop; plinth blocks, a frieze + crown head, carved corner rosettes (HD)."""
    Wv = (0, 0, wn)
    path = [(xa, ybot, zw), (xa, ytop, zw), (xb, ytop, zw), (xb, ybot, zw)]
    T = _n(V(*path[1]) - V(*path[0]))
    flip = float(np.dot(np.cross(T, V(*Wv)), V(-1, 0, 0))) < 0
    out = [sweep(f'{tag}_casing', mat, path, ARCHITRAVE, Wv, flip=flip, lm=lm)]
    if plinth:
        for x, s in ((xa, -1), (xb, 1)):
            out.append(bl.box(f'{tag}_plinth{s}', mat, (x + s * w / 2, 0.11 + ybot, zw + wn * 0.025), (w + 0.02, 0.22, 0.05), bevel=0.006, lm=lm))
    if head:
        yh = ytop + w
        out.append(bl.box(f'{tag}_frieze', mat, ((xa + xb) / 2, yh + 0.04, zw + wn * 0.016), (xb - xa + 2 * w + 0.02, 0.08, 0.032), bevel=0.006, lm=lm))
        out.append(sweep(f'{tag}_crown', mat, [(xa - w - 0.045, yh + 0.08, zw), (xb + w + 0.045, yh + 0.08, zw)],
                         [(0, 0), (0.055, 0), (0.055, 0.014), (0.042, 0.022), (0.03, 0.036), (0.012, 0.046), (0, 0.05)], (0, 1, 0),
                         flip=wn < 0, lm=lm))
        for x in (xa - w / 2, xb + w / 2):
            hd(rosette(f'{tag}_ros{x:.2f}', mat_vc, (x, ytop + w / 2, zw + wn * 0.033), (0, 0, wn), (1, 0, 0), 0.044,
                       petals=8, h=0.012, kind='vc', lm=lm))
        if dentils:
            n = int((xb - xa + 2 * w) / 0.05)
            for i in range(n):
                x = xa - w + 0.025 + i * (xb - xa + 2 * w - 0.05) / (n - 1)
                hd(bl.box(f'{tag}_dent{i}', mat, (x, yh + 0.069, zw + wn * 0.04), (0.022, 0.022, 0.016), kind='lm', lm=lm))
    return out
