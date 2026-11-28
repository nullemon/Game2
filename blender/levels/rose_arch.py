"""Architecture for Rosefall: round towers with cut windows, corbelled
parapets and tiled conical roofs, curtain walls with arcades and broken tops,
a ruined gabled hall with a tracery-less pointed window, stone arches, a jetty
and a rowboat.  Ivy / spilling greenery is added via GN scatter."""
import math
import random
import bpy
import bmesh
from mathutils import Vector, Matrix, noise

import rose_lib as L
from rose_lib import C, mat


# ------------------------------------------------------------------ materials
def stone_material(name, base="#b9a99f", dark="#6a5a66", mortar="#4a3d48", moss="#5a7a42", fog=None,
                   cyl_r=None, scale=1.0, moss_amt=0.5):
    """Ashlar masonry.  cyl_r: wrap bricks around a cylinder of that radius."""
    m, sb = mat(name)
    p = sb.coord("Object")
    sp = sb.sep(p)
    if cyl_r:
        ang = sb.m("ARCTAN2", sp[1], sp[0])
        u = sb.m("MULTIPLY", ang, cyl_r)
        vec = sb.comb(u, sp[2], 0.0)
    else:
        vec = sb.comb(sb.m("ADD", sp[0], sp[1]), sp[2], 0.0)
    vec = sb.vm("SCALE", vec, scale=1.0 / scale)
    bc, bf = sb.brick(vec, scale=1.0, mortar=0.035, bw=0.42, rh=0.17, offset=0.5)
    # per-brick tint & weathering
    n1 = sb.noise(p, scale=1.2, detail=4)
    n2 = sb.noise(p, scale=9.0, detail=3)
    col = sb.ramp(n1, [(0.3, dark), (0.6, base), (0.85, "#d2c2b0")])
    col = sb.mix(sb.m("MULTIPLY", sb.m("SUBTRACT", 1.0, sb.sep(bc)[0]), 0.9), col, dark, "MULTIPLY")
    col = sb.mix(sb.m("MULTIPLY", bf, 0.75), col, mortar)
    streak = sb.noise(sb.mapv(p, scale=(8, 8, 0.4)), scale=1.0, detail=4)
    col = sb.mix(sb.m("MULTIPLY", sb.mapr(streak, 0.5, 0.75), 0.5), col, "#4a3e50", "MULTIPLY")
    up = sb.up_mask(0.4, 0.8)
    mn = sb.noise(p, scale=3.0, detail=4)
    mm = sb.m("MULTIPLY", up, sb.mapr(mn, 0.5 - moss_amt * 0.2, 0.56 - moss_amt * 0.2))
    low = sb.mapr(sp[2], 0.0, 0.8, 1.0, 0.0) if not cyl_r else 0.0
    mcol = sb.ramp(n2, [(0.3, "#2f4a2a"), (0.7, moss)])
    col = sb.mix(mm, col, mcol)
    h = sb.m("ADD", sb.m("MULTIPLY", bf, -0.6), sb.m("MULTIPLY", n2, 0.3))
    sh = sb.bsdf(col, rough=0.85, normal=sb.bump(h, 0.6, 0.02), spec=0.3)
    if fog:
        from rose_rocks import aerial
        sh = aerial(sb, sh, **fog)
    sb.finish(sh)
    return m


def roof_material(name, base="#4d5878", dark="#2a2f48", lichen="#7e8a6a", fog=None, cyl=True, tile=0.09):
    """Overlapping fish-scale tiles on a cone: bricks in (angle*r, slope) space."""
    m, sb = mat(name)
    p = sb.coord("Object")
    sp = sb.sep(p)
    ang = sb.m("ARCTAN2", sp[1], sp[0])
    rr = sb.vm("LENGTH", sb.comb(sp[0], sp[1], 0.0))
    u = sb.m("MULTIPLY", ang, 0.5)
    vec = sb.comb(sb.m("DIVIDE", u, tile * 0.35), sb.m("DIVIDE", sp[2], tile), 0.0)
    bc, bf = sb.brick(vec, scale=1.0, mortar=0.06, bw=1.0, rh=1.0, offset=0.5)
    # scale shape: brightness ramp within each row (overlap shading)
    row = sb.m("FRACT", sb.sep(vec)[1])
    shade = sb.mapr(row, 0.0, 1.0, 0.55, 1.0)
    n = sb.noise(p, scale=6.0, detail=3)
    col = sb.ramp(n, [(0.3, dark), (0.65, base), (0.9, lichen)])
    col = sb.mix(sb.m("MULTIPLY", sb.m("SUBTRACT", 1.0, sb.sep(bc)[0]), 0.7), col, dark, "MULTIPLY")
    col = sb.mix(sb.m("SUBTRACT", 1.0, shade), col, dark, "MULTIPLY")
    h = sb.m("ADD", sb.m("MULTIPLY", row, 0.8), sb.m("MULTIPLY", bf, 0.4))
    sh = sb.bsdf(col, rough=0.55, normal=sb.bump(h, 0.7, 0.015), spec=0.45)
    if fog:
        from rose_rocks import aerial
        sh = aerial(sb, sh, **fog)
    sb.finish(sh)
    return m


def wood_material(name, base="#4a3a34", fog=None, wet=False):
    m, sb = mat(name)
    p = sb.coord("Object")
    grain = sb.noise(sb.mapv(p, scale=(1.0, 1.0, 1.0)), scale=4, detail=3)
    g2 = sb.wave(sb.mapv(p, scale=(0.4, 6.0, 6.0)), scale=3.0, dist=8.0, detail=3, direction="X")
    col = sb.ramp(sb.m("ADD", sb.m("MULTIPLY", grain, 0.5), sb.m("MULTIPLY", g2, 0.5)),
                  [(0.2, "#221a1e"), (0.6, base), (0.9, "#7a685e")])
    sh = sb.bsdf(col, rough=0.5 if wet else 0.8, normal=sb.bump(g2, 0.4, 0.01))
    if fog:
        from rose_rocks import aerial
        sh = aerial(sb, sh, **fog)
    sb.finish(sh)
    return m


def window_material(name, warm=False):
    m, sb = mat(name)
    if warm:
        n = sb.noise(sb.coord("Object"), scale=8, detail=2)
        col = sb.ramp(n, [(0.3, "#ff9a4a"), (0.7, "#ffd08a")])
        sb.finish(sb.emit(col, 6.0))
    else:
        sb.finish(sb.bsdf("#120d16", rough=0.9))
    return m


# ------------------------------------------------------------------ boolean helper
def boolean(ob, cutters, op="DIFFERENCE"):
    coll = bpy.data.collections.new("cutters_" + ob.name)
    for c in cutters:
        for uc in c.users_collection:
            uc.objects.unlink(c)
        coll.objects.link(c)
    md = ob.modifiers.new("bool", "BOOLEAN")
    md.operation = op
    md.operand_type = "COLLECTION"
    md.collection = coll
    md.solver = "EXACT"
    md.material_mode = "TRANSFER"
    L.apply_modifiers(ob)
    for c in list(coll.objects):
        bpy.data.objects.remove(c, do_unlink=True)
    bpy.data.collections.remove(coll)
    return ob


def box(name, ctr, size, rot_z=0.0, mat_=None):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Matrix.Rotation(rot_z, 3, "Z") @ Vector((v.co.x * size[0], v.co.y * size[1], v.co.z * size[2]))
        v.co += Vector(ctr)
    return L.bm_to_obj(name, bm, mat_, smooth=False)


def arch_cutter(name, ctr, width, height, depth, pointed=True, segs=16, mat_=None, rot_z=0.0):
    """Prism with an arched (pointed/gothic or round) top, axis along Y."""
    w = width / 2
    spring = height - (w * (1.25 if pointed else 1.0))
    pts = [(-w, 0.0), (w, 0.0), (w, spring)]
    if pointed:
        R = w * 1.6
        cx = R - w
        a_top = math.acos(cx / R)
        right = [(-cx + R * math.cos(a_top * i / segs), spring + R * math.sin(a_top * i / segs))
                 for i in range(1, segs + 1)]
        right[-1] = (0.0, right[-1][1])
        pts += right
        for (x, z) in reversed(right[:-1]):
            pts.append((-x, z))
    else:
        for i in range(1, segs):
            a = math.pi * i / segs
            pts.append((w * math.cos(a), spring + w * math.sin(a)))
    pts.append((-w, spring))
    bm = bmesh.new()
    f = [bm.verts.new((x, -depth / 2, z)) for x, z in pts]
    b = [bm.verts.new((x, depth / 2, z)) for x, z in pts]
    bm.faces.new(f)
    bm.faces.new(list(reversed(b)))
    n = len(pts)
    for i in range(n):
        bm.faces.new((f[i], b[i], b[(i + 1) % n], f[(i + 1) % n]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = L.bm_to_obj(name, bm, mat_, smooth=False)
    ob.rotation_euler = (0, 0, rot_z)
    ob.location = ctr
    L.apply_modifiers(ob) if False else None
    # bake transform into mesh
    ob.data.transform(ob.matrix_basis)
    ob.matrix_basis = Matrix.Identity(4)
    return ob


# ------------------------------------------------------------------ tower
def tower(prefix, x, y, z, r, h, rnd, mats, roof="cone", roof_h=None, windows=3, warm_window=None,
          broken=False, segs=40, batter=0.08, coll=None):
    """Round tower: battered base, string courses, corbelled parapet, cut arched
    windows (one optionally lit), conical tiled roof with flared eaves."""
    parts = []
    # shaft as lathe: slight batter (wider base), ring mouldings
    prof = [(0.0, 1.0 + batter), (0.12, 1.0 + batter * 0.4), (0.13, 1.03), (0.15, 1.0), (0.6, 1.0),
            (0.61, 1.03), (0.62, 1.0), (0.86, 1.0)]
    if not broken:
        prof += [(0.87, 1.12), (0.93, 1.16), (0.94, 1.12), (1.0, 1.12)]
    else:
        prof += [(1.0, 1.0)]

    def pr(t):
        for k in range(len(prof) - 1):
            if prof[k][0] <= t <= prof[k + 1][0]:
                a = (t - prof[k][0]) / max(1e-6, prof[k + 1][0] - prof[k][0])
                return prof[k][1] * (1 - a) + prof[k + 1][1] * a
        return prof[-1][1]

    bm = bmesh.new()
    rings = []
    ts = sorted(set([p[0] for p in prof] + [i / 40 for i in range(41)]))
    for t in ts:
        row = []
        for j in range(segs):
            a = 2 * math.pi * j / segs
            rr = r * pr(t)
            row.append(bm.verts.new((math.cos(a) * rr, math.sin(a) * rr, -0.6 + t * (h + 0.6))))
        rings.append(row)
    for i in range(len(rings) - 1):
        for j in range(segs):
            bm.faces.new((rings[i][j], rings[i][(j + 1) % segs], rings[i + 1][(j + 1) % segs], rings[i + 1][j]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    shaft = L.bm_to_obj(prefix + "_shaft", bm, mats["stone_cyl"](r), smooth=False)
    shaft.data.polygons.foreach_set("use_smooth", [True] * len(shaft.data.polygons))
    cutters = []
    # windows: slender pointed lancets at staggered heights on the camera-facing half
    for k in range(windows):
        a = math.radians(rnd.uniform(-140, -40))  # facing -y (camera)
        zc = (0.3 + 0.45 * k / max(1, windows - 1)) * h if windows > 1 else 0.55 * h
        ww = r * rnd.uniform(0.18, 0.24)
        hh = ww * rnd.uniform(2.2, 2.8)
        c = arch_cutter(f"{prefix}_win{k}", (math.cos(a) * r, math.sin(a) * r, zc), ww, hh, r * 0.5,
                        mat_=mats["window_warm"] if warm_window == k else mats["window"],
                        rot_z=a - math.pi / 2)
        cutters.append(c)
    # crenels on the parapet
    if not broken:
        nc = int(segs / 3)
        for k in range(nc):
            a = 2 * math.pi * (k + 0.5) / nc
            c = box(f"{prefix}_cren{k}", (math.cos(a) * r * 1.12, math.sin(a) * r * 1.12, h - 0.02),
                    (r * 0.18, r * 0.5, h * 0.05), rot_z=a)
            cutters.append(c)
    else:
        # jagged broken crown
        for k in range(6):
            a = rnd.uniform(0, 2 * math.pi)
            c = box(f"{prefix}_brk{k}", (math.cos(a) * r, math.sin(a) * r, h - rnd.uniform(0.0, 0.25 * h)),
                    (r * rnd.uniform(0.5, 1.0), r * 0.9, h * 0.25), rot_z=a + rnd.uniform(-0.5, 0.5))
            c.rotation_euler = (rnd.uniform(-0.4, 0.4), rnd.uniform(-0.4, 0.4), a)
            c.data.transform(c.matrix_basis)
            c.matrix_basis = Matrix.Identity(4)
            cutters.append(c)
        # hollow it so you see inside the ruin
        inner = bmesh.new()
        bmesh.ops.create_cone(inner, cap_ends=True, segments=segs, radius1=r * 0.82, radius2=r * 0.82,
                              depth=h, matrix=Matrix.Translation((0, 0, h * 0.75)))
        cutters.append(L.bm_to_obj(prefix + "_hollow", inner, mats["window"], smooth=False))
    boolean(shaft, cutters)
    parts.append(shaft)
    # corbel ring under parapet
    if not broken:
        bm = bmesh.new()
        ncb = int(segs * 0.75)
        for k in range(ncb):
            a = 2 * math.pi * k / ncb
            m_ = Matrix.Translation((math.cos(a) * r * 1.04, math.sin(a) * r * 1.04, h * 0.84)) @ \
                Matrix.Rotation(a, 4, "Z") @ Matrix.Diagonal((r * 0.12, r * 0.09, h * 0.035, 1))
            bmesh.ops.create_cube(bm, size=1.0, matrix=m_)
        parts.append(L.bm_to_obj(prefix + "_corbels", bm, mats["stone_cyl"](r), smooth=False))
    # roof
    if roof == "cone" and not broken:
        rh = roof_h or r * 2.6
        rb = r * 1.22
        bm = bmesh.new()
        nr = 24
        rings = []
        for i in range(nr + 1):
            t = i / nr
            # concave witch-hat profile with flared eave
            rad = rb * ((1 - t) ** 1.35) * (1.0 + 0.12 * max(0.0, 0.12 - t) / 0.12)
            zz = h * 1.0 + rh * t - (0.05 * rh * (1 - t) if t < 0.1 else 0)
            row = [bm.verts.new((math.cos(2 * math.pi * j / segs) * rad, math.sin(2 * math.pi * j / segs) * rad, zz))
                   for j in range(segs)]
            rings.append(row)
        for i in range(nr):
            for j in range(segs):
                bm.faces.new((rings[i][j], rings[i][(j + 1) % segs], rings[i + 1][(j + 1) % segs], rings[i + 1][j]))
        bm.faces.new(list(reversed(rings[0])))
        ro = L.bm_to_obj(prefix + "_roof", bm, mats["roof"], smooth=True)
        # finial
        bm = bmesh.new()
        L.flora.tube(bm, [Vector((0, 0, h + rh * 0.95)), Vector((0, 0, h + rh * 1.12)), Vector((0.01, 0, h + rh * 1.2))],
                     [r * 0.05, r * 0.03, r * 0.01], ring=6, bark=0.0)
        parts.append(L.bm_to_obj(prefix + "_finial", bm, mats["metal"], smooth=True))
        parts.append(ro)
    elif roof == "collapsed" and not broken:
        # half-collapsed roof: rafters sticking out
        bm = bmesh.new()
        rh = roof_h or r * 2.4
        for k in range(7):
            a = 2 * math.pi * k / 7 + rnd.uniform(-0.2, 0.2)
            ln = rnd.uniform(0.4, 1.0)
            p0 = Vector((math.cos(a) * r * 1.1, math.sin(a) * r * 1.1, h))
            p1 = p0.lerp(Vector((0, 0, h + rh)), ln)
            L.flora.tube(bm, [p0, p1], [r * 0.05, r * 0.04], ring=4, bark=0.05)
        parts.append(L.bm_to_obj(prefix + "_rafters", bm, mats["wood"], smooth=False))
    for o in parts:
        o.location = Vector(o.location) + Vector((x, y, z))
    return parts


# ------------------------------------------------------------------ walls
def wall(prefix, x0, x1, y, z, h, thick, rnd, mats, arches=0, arch_w=0.5, arch_h=None, broken=0.3,
         crenel=True, z_end=None):
    """Straight curtain wall from x0 to x1 with optional arcade and a broken,
    jagged top (fraction `broken` of the length knocked down)."""
    L_ = x1 - x0
    z1 = z if z_end is None else z_end
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        t = v.co.x + 0.5
        zb = z * (1 - t) + z1 * t
        v.co = Vector((x0 + t * L_, y + v.co.y * thick, (zb - 0.8) if v.co.z < 0 else (zb + h)))
    ob = L.bm_to_obj(prefix, bm, mats["stone"], smooth=False)
    # subdivide so later displacement/bevel reads
    cutters = []
    if arches:
        ah = arch_h or h * 0.72
        for k in range(arches):
            cx = x0 + L_ * (k + 0.5) / arches
            zb = z * (1 - (cx - x0) / L_) + z1 * ((cx - x0) / L_)
            cutters.append(arch_cutter(f"{prefix}_arch{k}", (cx, y, zb + 0.02), arch_w, ah, thick * 3,
                                       pointed=True, mat_=mats["stone"]))
    if crenel:
        n = int(L_ / 0.22)
        for k in range(n):
            if k % 2:
                continue
            cx = x0 + (k + 0.5) * L_ / n
            zb = z * (1 - (cx - x0) / L_) + z1 * ((cx - x0) / L_)
            cutters.append(box(f"{prefix}_c{k}", (cx, y, zb + h), (L_ / n, thick * 3, 0.16)))
    if broken > 0:
        # knock down sections with tilted jagged blocks
        nb = max(1, int(L_ * broken * 1.2))
        for k in range(nb):
            cx = x0 + rnd.uniform(0.1, 0.9) * L_
            zb = z * (1 - (cx - x0) / L_) + z1 * ((cx - x0) / L_)
            w = rnd.uniform(0.25, 0.8)
            dz = rnd.uniform(0.15, 0.6) * h
            c = box(f"{prefix}_b{k}", (cx, y, zb + h - dz + 0.5), (w, thick * 3, 1.0))
            c.rotation_euler = (0, rnd.uniform(-0.5, 0.5), 0)
            c.data.transform(Matrix.Translation(-Vector((cx, y, zb + h - dz + 0.5))))
            c.data.transform(Matrix.Rotation(rnd.uniform(-0.6, 0.6), 4, "Y"))
            c.data.transform(Matrix.Translation(Vector((cx, y, zb + h - dz + 0.5))))
            c.rotation_euler = (0, 0, 0)
            cutters.append(c)
            # jagged rubble steps
            for j in range(3):
                c2 = box(f"{prefix}_bj{k}{j}", (cx + rnd.uniform(-w, w) * 0.6, y,
                                                 zb + h - dz * rnd.uniform(0.3, 0.9) + 0.06),
                         (rnd.uniform(0.08, 0.2), thick * 3, 0.12))
                cutters.append(c2)
    if cutters:
        boolean(ob, cutters)
    return ob


def gable_hall(prefix, x, y, z, w, h, rnd, mats, depth=1.6):
    """Ruined hall: front gable wall with a tall pointed window and a rose
    oculus, side walls half fallen, no roof."""
    parts = []
    # gable front wall as extruded pentagon
    bm = bmesh.new()
    pts = [(-w / 2, 0), (w / 2, 0), (w / 2, h), (0, h + w * 0.55), (-w / 2, h)]
    th = 0.22
    f = [bm.verts.new((px, -th / 2, pz)) for px, pz in pts]
    b = [bm.verts.new((px, th / 2, pz)) for px, pz in pts]
    bm.faces.new(f)
    bm.faces.new(list(reversed(b)))
    for i in range(5):
        bm.faces.new((f[i], b[i], b[(i + 1) % 5], f[(i + 1) % 5]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    g = L.bm_to_obj(prefix + "_gable", bm, mats["stone"], smooth=False)
    cut = [arch_cutter(prefix + "_gw", (0, 0, h * 0.18), w * 0.34, h * 0.78, 1.0, mat_=mats["stone"])]
    # oculus
    oc = bmesh.new()
    bmesh.ops.create_cone(oc, cap_ends=True, segments=24, radius1=w * 0.1, radius2=w * 0.1, depth=1.0,
                          matrix=Matrix.Translation((0, 0, h + w * 0.22)) @ Matrix.Rotation(math.pi / 2, 4, "X"))
    cut.append(L.bm_to_obj(prefix + "_oc", oc, mats["stone"], smooth=False))
    # broken corner
    c = box(prefix + "_gb", (w * 0.42, 0, h + w * 0.3), (w * 0.4, 1.0, w * 0.5))
    c.data.transform(Matrix.Translation(-Vector((w * 0.42, 0, h + w * 0.3))))
    c.data.transform(Matrix.Rotation(0.6, 4, "Y"))
    c.data.transform(Matrix.Translation(Vector((w * 0.42, 0, h + w * 0.3))))
    cut.append(c)
    boolean(g, cut)
    # buttresses
    for sx in (-1, 1):
        bb = box(prefix + f"_bt{sx}", (sx * (w / 2 + 0.06), -0.12, h * 0.4), (0.16, 0.34, h * 0.8), mat_=mats["stone"])
        parts.append(bb)
    parts.append(g)
    # side walls receding (half height, broken)
    for sx in (-1, 1):
        sw = wall(prefix + f"_side{sx}", -depth / 2, depth / 2, 0, 0, h * 0.75, 0.18, rnd, mats, arches=2,
                  arch_w=0.32, broken=0.6, crenel=False)
        sw.data.transform(Matrix.Rotation(math.pi / 2, 4, "Z"))
        sw.data.transform(Matrix.Translation((sx * w / 2, depth / 2, 0)))
        parts.append(sw)
    for o in parts:
        o.data.transform(Matrix.Translation((x, y, z)))
    return parts


def stone_arch(prefix, x, y, z, span, h, rnd, mats, pier_w=0.45, thick=0.5):
    """Free-standing ruined arch (two piers + voussoir arc), one side cracked."""
    parts = []
    for sx in (-1, 1):
        # piers of irregular stacked blocks
        zz = z
        while zz < z + h - 0.05:
            bh = rnd.uniform(0.18, 0.32)
            bh = min(bh, z + h - zz)
            parts.append(box(f"{prefix}_pier{sx}_{zz:.2f}", (x + sx * (span / 2 + pier_w / 2) + rnd.uniform(-0.03, 0.03),
                                                              y + rnd.uniform(-0.03, 0.03), zz + bh / 2),
                             (pier_w * rnd.uniform(0.94, 1.04), thick * rnd.uniform(0.94, 1.04), bh * 0.97),
                             rot_z=rnd.uniform(-0.05, 0.05), mat_=mats["stone"]))
            zz += bh
        parts.append(box(f"{prefix}_cap{sx}", (x + sx * (span / 2 + pier_w / 2), y, z + h + 0.05),
                         (pier_w * 1.2, thick * 1.15, 0.1), mat_=mats["stone"]))
    # voussoirs
    bm = bmesh.new()
    n = 15
    R = span / 2 + pier_w * 0.5
    for k in range(n):
        if k in (6, 7, 11):  # collapsed keystone section + one missing stone
            continue
        a0 = math.pi * k / n
        a1 = math.pi * (k + 1) / n
        am = (a0 + a1) / 2
        c = Vector((x + math.cos(am) * R, y, z + h + 0.1 + math.sin(am) * R))
        m_ = Matrix.Translation(c) @ Matrix.Rotation(-am + math.pi / 2, 4, "Y") @ \
            Matrix.Diagonal((R * (a1 - a0) * 0.97, thick, pier_w * 0.95, 1))
        bmesh.ops.create_cube(bm, size=1.0, matrix=m_)
    parts.append(L.bm_to_obj(prefix + "_arc", bm, mats["stone"], smooth=False))
    return parts


# ------------------------------------------------------------------ jetty & boat
def jetty(prefix, x0, x1, y, z_water, deck_z, rnd, wood, y_depth=0.9):
    bm_p = bmesh.new()
    bm_d = bmesh.new()
    n_posts = int((x1 - x0) / 0.9) + 1
    for k in range(n_posts):
        x = x0 + k * (x1 - x0) / (n_posts - 1)
        for sy in (-1, 1):
            lean = rnd.uniform(-0.06, 0.06)
            top = deck_z + rnd.uniform(0.15, 0.45)
            pts = [Vector((x, y + sy * y_depth / 2, z_water - 0.8)),
                   Vector((x + lean * 0.5, y + sy * y_depth / 2, (z_water + top) / 2)),
                   Vector((x + lean, y + sy * y_depth / 2, top))]
            L.flora.tube(bm_p, pts, [0.07, 0.065, 0.06], ring=8, bark=0.12, seed=k + sy)
    # planks across, a few missing / askew
    x = x0 - 0.2
    while x < x1 + 0.2:
        pw = rnd.uniform(0.11, 0.15)
        if rnd.random() > 0.08:
            m_ = Matrix.Translation((x, y, deck_z + rnd.uniform(-0.01, 0.01))) @ \
                Matrix.Rotation(rnd.uniform(-0.06, 0.06), 4, "Z") @ Matrix.Rotation(rnd.uniform(-0.04, 0.04), 4, "X") @ \
                Matrix.Diagonal((pw, y_depth * rnd.uniform(1.05, 1.2), 0.035, 1))
            bmesh.ops.create_cube(bm_d, size=1.0, matrix=m_)
        x += pw + rnd.uniform(0.01, 0.03)
    # stringers
    for sy in (-1, 1):
        m_ = Matrix.Translation(((x0 + x1) / 2, y + sy * y_depth * 0.45, deck_z - 0.06)) @ \
            Matrix.Diagonal((x1 - x0 + 0.3, 0.08, 0.08, 1))
        bmesh.ops.create_cube(bm_d, size=1.0, matrix=m_)
    a = L.bm_to_obj(prefix + "_posts", bm_p, wood)
    b = L.bm_to_obj(prefix + "_deck", bm_d, wood, smooth=False)
    return [a, b]


def rowboat(prefix, x, y, z_water, length, rnd, wood, paint="#5d4a52", rot=0.15):
    """Clinker-ish rowboat hull from cross-sections; seats; tied by a rope."""
    bm = bmesh.new()
    ns, nr = 22, 10
    rows = []
    for i in range(ns + 1):
        t = i / ns
        u = 2 * t - 1
        half_w = length * 0.2 * (1 - abs(u) ** 2.2) ** 0.7 + 0.01
        depth = length * 0.12 * (1 - abs(u) ** 3) ** 0.5 + 0.02
        sheer = length * 0.05 * abs(u) ** 2.5
        row = []
        for j in range(nr + 1):
            s = j / nr
            a = math.pi * s
            yy = -math.cos(a) * half_w
            zz = -math.sin(a) * depth + sheer
            row.append(bm.verts.new((u * length / 2, yy, zz)))
        rows.append(row)
    for i in range(ns):
        for j in range(nr):
            bm.faces.new((rows[i][j], rows[i + 1][j], rows[i + 1][j + 1], rows[i][j + 1]))
    hull = L.bm_to_obj(prefix + "_hull", bm, wood)
    sol = hull.modifiers.new("sol", "SOLIDIFY")
    sol.thickness = 0.025
    L.apply_modifiers(hull)
    bm = bmesh.new()
    for sx in (-0.18, 0.15):
        m_ = Matrix.Translation((sx * length, 0, -length * 0.03)) @ Matrix.Diagonal((0.1, length * 0.34, 0.025, 1))
        bmesh.ops.create_cube(bm, size=1.0, matrix=m_)
    # oar resting across
    L.flora.tube(bm, [Vector((-0.3 * length, -0.25 * length, length * 0.02)), Vector((0.35 * length, 0.28 * length, length * 0.05))],
                 [0.012, 0.012], ring=5, bark=0.0)
    seats = L.bm_to_obj(prefix + "_seats", bm, wood, smooth=False)
    for o in (hull, seats):
        o.data.transform(Matrix.Rotation(rot, 4, "Z"))
        o.data.transform(Matrix.Translation((x, y, z_water + length * 0.07)))
    return [hull, seats]
