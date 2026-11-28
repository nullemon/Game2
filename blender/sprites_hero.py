"""The mossling hero: fluffy moss-ball with luminous eyes, sprout and moth-leaf wings."""
import math
import random

import bpy
import bmesh
from mathutils import Vector, Matrix, noise

from sprites_lib import *  # noqa

CORE_R = 0.40
FUR_TIP = 0.565

# eyes: (screen x, screen z, radius)
EYES = [(0.075, 0.075, 0.135), (0.315, 0.095, 0.112)]

# flap cycle: (theta deg from vertical toward the back, feather deg, squash, sprout deg)
POSES = [
    (34, 20, 0.0, 0),      # 0 rest
    (0, 8, 0.03, -6),      # 1 wings up
    (38, 0, 0.015, -3),    # 2 sweep
    (78, 0, -0.025, 4),    # 3
    (110, 12, -0.045, 9),  # 4 lowest, squashed
    (96, 35, -0.025, 6),   # 5 recover (feathered)
    (62, 40, 0.0, 1),      # 6
    (24, 28, 0.02, -4),    # 7
]


def eye_dir(sx, sz):
    x, z = sx / CORE_R, sz / CORE_R
    y = -math.sqrt(max(0.0, 1 - x * x - z * z))
    return Vector((x, y, z)).normalized()


def mat_eye():
    mat = new_mat("eye")
    nb = NB(mat)
    lw = nb.n("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.35
    col = nb.ramp(lw.outputs["Facing"], [(0.0, hexcol("#fff1d6")), (0.5, hexcol("#f6d49a")), (1.0, hexcol("#8a5a26"))])
    st = nb.ramp(lw.outputs["Facing"], [(0.0, (1.7, 1.7, 1.7, 1)), (1.0, (0.5, 0.5, 0.5, 1))])
    e = nb.n("ShaderNodeEmission")
    nb.l(col, e.inputs[0])
    sep = nb.n("ShaderNodeSeparateColor")
    nb.l(st, sep.inputs[0])
    nb.l(sep.outputs[0], e.inputs[1])
    g = nb.n("ShaderNodeBsdfGlossy")
    g.inputs["Roughness"].default_value = 0.08
    nb.finish(add_shader(nb, e.outputs[0], g.outputs[0]))
    return mat


def mat_iris():
    mat = new_mat("iris")
    nb = NB(mat)
    lw = nb.n("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.4
    col = nb.ramp(lw.outputs["Facing"], [(0.0, hexcol("#d8902c")), (0.7, hexcol("#7a3e10"))])
    e = nb.emission(col, 1.1)
    nb.finish(e)
    return mat


def mat_pupil():
    mat = new_mat("pupil")
    nb = NB(mat)
    lw = nb.n("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.2
    col = nb.ramp(lw.outputs["Facing"], [(0.0, hexcol("#030202")), (0.8, hexcol("#120b04")), (1.0, hexcol("#3a2410"))])
    nb.finish(principled(nb, col, 0.12, 0.8, coat=1.0))
    return mat


def mat_wing(name, base="#07090a", glow="#a49a74", vein_col="#010101", trans_amt=0.5, bright=1.0):
    """Moth-leaf membrane: translucent, darker toward the edges, with midrib + side veins."""
    mat = new_mat(name)
    nb = NB(mat)
    au = nb.n("ShaderNodeAttribute", attribute_name="wu")
    av = nb.n("ShaderNodeAttribute", attribute_name="wv")
    u = au.outputs["Fac"]
    v = nb.math("ABSOLUTE", av.outputs["Fac"])
    # side veins: lines running outward-forward from the midrib
    sv = nb.math("SINE", nb.math("ADD", nb.math("MULTIPLY", u, 38.0), nb.math("MULTIPLY", v, -9.0)))
    sv = nb.math("POWER", nb.math("ABSOLUTE", sv), 14.0)
    mid = nb.math("LESS_THAN", v, 0.06)
    edge = nb.math("GREATER_THAN", v, 0.9)
    veins = nb.math("MAXIMUM", nb.math("MAXIMUM", mid, nb.math("MULTIPLY", sv, nb.math("GREATER_THAN", v, 0.1))), edge)
    # cell pattern (voronoi) for a moth-scale texture
    oc = coord(nb, "Object")
    vo = voronoi(nb, 60, oc, "DISTANCE_TO_EDGE")
    cell = nb.math("LESS_THAN", vo.outputs["Distance"], 0.05)
    veins = nb.math("MAXIMUM", veins, nb.math("MULTIPLY", cell, 0.5))
    # membrane glow: strongest near the inner middle, falling toward edges
    g = nb.math("MULTIPLY", nb.math("SUBTRACT", 1.0, nb.math("POWER", v, 1.6)),
                nb.math("SUBTRACT", 1.0, nb.math("POWER", u, 3.0)))
    tcol = nb.mix_rgb(nb.math("POWER", g, 1.5), hexcol("#141410"), hexcol(glow))
    tr = translucent(nb, tcol)
    d = principled(nb, hexcol(base), 0.45, 0.25, sheen=0.3, sheen_col=hexcol("#fff0dc"))
    memb = mix_shader(nb, trans_amt * bright, d, tr)
    vein = principled(nb, hexcol(vein_col), 0.5, 0.4)
    tp = nb.n("ShaderNodeBsdfTransparent")
    memb = mix_shader(nb, nb.math("MULTIPLY", g, 0.28), memb, tp.outputs[0])
    nb.finish(mix_shader(nb, nb.math("MINIMUM", veins, 1.0), memb, vein))
    return mat


def wing_mesh(name, mat, hinge, theta, phi, L=0.56, W=0.17, side_sign=1, hind=True, seed=0):
    """Wing in its own local frame (hinge at origin, +Z along the wing, +X across, Y normal)."""
    bm = bmesh.new()
    us, vs = [], []

    def lobe(L, W, off_ang, scal, nu=16, nv=8):
        rot = Matrix.Rotation(math.radians(off_ang), 3, "Y")
        grid = []
        for i in range(nu + 1):
            u = i / nu
            # moth-leaf outline: narrow root, broad shoulder, rounded falcate tip
            w = W * (math.sin(math.pi * min(1, u * 1.05) ** 0.7) ** 0.9) * (1 + 0.25 * u) * (1 - 0.15 * u * u)
            w += W * scal * 0.06 * math.sin(u * 30)  # faint scallop
            row = []
            for j in range(nv + 1):
                v = -1 + 2 * j / nv
                # trailing edge (v>0, toward back) is broader than the leading edge
                ww = w * (1.25 if v < 0 else 0.7)
                x = ww * v
                z = L * u - 0.05 * L * (v ** 2) * u
                y = 0.03 * L * (1 - v * v) * math.sin(math.pi * u) + 0.03 * L * u * u  # camber + curl
                # falcate tip curls backward
                x -= 0.12 * L * u ** 3
                p = rot @ Vector((x, y, z))
                row.append(bm.verts.new(p))
                us.append(u)
                vs.append(v)
            grid.append(row)
        for i in range(nu):
            for j in range(nv):
                bm.faces.new((grid[i][j], grid[i][j + 1], grid[i + 1][j + 1], grid[i + 1][j]))

    lobe(L, W, 0, 1)
    if hind:
        lobe(L * 0.45, W * 0.75, 62, 0.5, nu=10, nv=6)
    ob = obj(name, bm, mat)
    add_attr(ob, "wu", us)
    add_attr(ob, "wv", vs)
    sub = ob.modifiers.new("ss", "SUBSURF")
    sub.levels = sub.render_levels = 1
    # orient: theta rotates toward the back (-X) around Y; phi feathers around the wing axis
    ob.matrix_world = Matrix.Translation(hinge) @ Matrix.Rotation(-math.radians(theta), 4, "Y") \
        @ Matrix.Rotation(math.radians(phi * side_sign), 4, "Z")
    return ob


def build_body(parent, rnd, sprout_deg=0.0, dead=False):
    """Core + fur + eyes + sprout, parented to `parent` (an empty used for squash)."""
    objs = []
    core_m = mat_dark("core", "#050704", 0.8, 0.2, 0.0)
    bm = bmesh.new()
    blob(bm, (0, 0, 0), CORE_R, 3, subdiv=4, rough=0.04, freq=2.0)
    objs.append(obj("core", bm, core_m))

    eyes = []
    for sx, sz, er in EYES:
        d = eye_dir(sx, sz)
        eyes.append((Vector((sx, 0, sz)), d, er))

    # ---- fur: tufts of strands, converging to pointy moss tips
    strands = []
    N = 760
    ga = math.pi * (3 - math.sqrt(5))
    for i in range(N):
        zz = 1 - 2 * (i + 0.5) / N
        r = math.sqrt(1 - zz * zz)
        a = ga * i + rnd.uniform(-0.2, 0.2)
        d = Vector((math.cos(a) * r, math.sin(a) * r, zz))
        d = (d + Vector((rnd.gauss(0, 0.03), rnd.gauss(0, 0.03), rnd.gauss(0, 0.03)))).normalized()
        root = d * CORE_R * 0.97
        # distance to eyes (screen-space for front-facing part)
        near_eye = 9.0
        for c, ed, er in eyes:
            ang = d.angle(ed)
            near_eye = min(near_eye, ang * CORE_R / er)
        if near_eye < 1.05:
            continue
        lmul = 1.0
        if near_eye < 1.6:
            lmul = 0.35 + 0.65 * (near_eye - 1.05) / 0.55
        # moss tufts lean slightly back & down (swept by flight), longer on the top/back
        sweep = Vector((-0.35, 0, -0.1))
        L = (FUR_TIP - CORE_R) * rnd.uniform(0.85, 1.25) * lmul
        L *= 1.0 + 0.18 * max(0.0, d.z) + 0.1 * max(0.0, -d.x)
        tip = root + (d + sweep * 0.35 + Vector((rnd.gauss(0, 0.12), rnd.gauss(0, 0.12), rnd.gauss(0, 0.12)))).normalized() * L
        nstr = 11
        for k in range(nstr):
            off = Vector((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 1)))
            off -= d * off.dot(d)
            rt = root + off * 0.018
            mid = rt.lerp(tip, 0.5) + off * 0.012 + d * 0.01
            tp = tip + off * 0.004 * rnd.uniform(0.2, 1.0) - (tip - rt) * rnd.uniform(0, 0.3)
            pts = bezier(rt, rt.lerp(mid, 0.6), mid, tp, 4)
            rr = [0.0055, 0.005, 0.0038, 0.0022, 0.0006]
            strands.append((pts, rr))
    # sparse long whisps on the silhouette for extra fluff
    for i in range(260):
        a = rnd.uniform(0, 2 * math.pi)
        d = Vector((math.cos(a), rnd.uniform(-0.35, 0.6), math.sin(a))).normalized()
        if d.x > 0.2 and d.z < 0.3 and d.y < 0:
            continue
        root = d * CORE_R * 0.98
        L = (FUR_TIP - CORE_R) * rnd.uniform(1.0, 1.45)
        pts, rr = strand(root, d + Vector((-0.3, 0, -0.05)) + Vector((rnd.gauss(0, .2), 0, rnd.gauss(0, .2))), L,
                         0.004, 0.0005, n=5, bend=Vector((0, 0, -0.15)), curl=0.08, rnd=rnd)
        strands.append((pts, rr))
    fur_m = mat_moss_hair("fur", root="#030402", tip="#1f2c10", trans="#9aa860", trans_amt=0.42, sheen=0.4)
    fur = hair("fur", strands, fur_m)
    objs.append(fur)

    # tiny moss rosettes (star-moss) scattered on the visible surface for leafy texture
    rs = bmesh.new()
    for i in range(70):
        a = rnd.uniform(0, 2 * math.pi)
        d = Vector((math.cos(a), rnd.uniform(-0.9, -0.1), math.sin(a) * 0.9)).normalized()
        near = min(d.angle(ed) * CORE_R / er for c, ed, er in eyes)
        if near < 1.5:
            continue
        p = d * rnd.uniform(0.5, 0.55)
        sd = d.cross(UP).normalized() if abs(d.z) < 0.95 else Vector((1, 0, 0))
        for k in range(5):
            ang = 2 * math.pi * k / 5 + rnd.random()
            f = (Matrix.Rotation(ang, 3, d) @ sd)
            leaf_shape(rs, p, (f + d * 0.6).normalized(), d.cross(f), 0.035, 0.008, segs=2)
    objs.append(obj("rosettes", rs, mat_leaf("rosette", "#0a0f05", "#7a8a40", 0.3), smooth=False))

    if not dead:
        eye_m, pup_m = mat_eye(), mat_pupil()
        hl_m = mat_emit("catch", "#fff8ec", 3.0)
        iris_m = mat_iris()
        for c, d, er in eyes:
            centre = d * (CORE_R + 0.035) - d * er * 0.55
            centre = Vector((c.x, centre.y, c.z))
            bm = bmesh.new()
            bmesh.ops.create_uvsphere(bm, u_segments=40, v_segments=24, radius=er, matrix=Matrix.Translation(centre))
            objs.append(obj("eye", bm, eye_m))
            # iris + pupil look forward-right, flattened discs hugging the eye surface
            look = Vector((0.5, -0.86, 0.1)).normalized()
            q = look.to_track_quat("Z", "Y").to_matrix().to_4x4()
            for nm, rad, depth, m in (("iris", 0.64, 0.86, iris_m), ("pupil", 0.42, 0.9, pup_m)):
                bm = bmesh.new()
                bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=16, radius=1.0)
                ob = obj(nm, bm, m)
                ob.matrix_world = Matrix.Translation(centre + look * er * depth) @ q @ Matrix.Diagonal(
                    (er * rad * 0.92, er * rad, er * 0.2, 1))
                objs.append(ob)
            pc = centre + look * er
            pr = er * 0.42
            for off, rad in ((Vector((-0.55, 0, 0.55)), 0.2), (Vector((0.5, 0, -0.45)), 0.08)):
                bm = bmesh.new()
                bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=er * rad,
                                          matrix=Matrix.Translation(pc + off * pr + Vector((0, -0.05, 0))))
                objs.append(obj("hl", bm, hl_m))
            # brow: a soft fur ridge over the upper rim of the eye, gives a curious look
            br = []
            for k in range(70):
                t = rnd.uniform(-1, 1)
                a = math.radians(90 + 62 * t)
                rp = Vector((c.x + math.cos(a) * er * 1.02, 0, c.z + math.sin(a) * er * 1.0))
                yy = -math.sqrt(max(0.0, (CORE_R + 0.02) ** 2 - rp.x ** 2 - rp.z ** 2))
                rp.y = yy
                dd = Vector((math.cos(a) * 0.4, -0.3, 1.0)).normalized()
                pts, rr = strand(rp, dd + Vector((rnd.gauss(0, .2), 0, 0)), 0.05 * rnd.uniform(0.6, 1.1),
                                 0.0045, 0.0005, n=4, bend=Vector((-0.4, 0, -0.6)))
                br.append((pts, rr))
            objs.append(hair("brow", br, fur_m))

        # sprout
        sm = mat_leaf("sprout", "#0a1205", "#6f8a30", 0.35)
        bm = bmesh.new()
        base = Vector((-0.03, 0.02, CORE_R * 0.92))
        rot = Matrix.Rotation(math.radians(sprout_deg), 3, "Y")
        p = [base, base + rot @ Vector((0.0, 0, 0.12)), base + rot @ Vector((0.05, 0, 0.2)), base + rot @ Vector((0.09, 0, 0.235))]
        pts = bezier(*p, 8)
        tube(bm, pts, [0.016 - 0.008 * i / 8 for i in range(9)], ring=8, cap=True)
        tipp = pts[-1]
        leaf_shape(bm, tipp, rot @ Vector((0.9, -0.1, 0.45)), rot @ Vector((0.1, 0.25, -0.9)), 0.15, 0.05,
                   curl=0.2, normal=rot @ Vector((-0.3, 0, 0.95)), segs=8, fold=0.25)
        leaf_shape(bm, tipp, rot @ Vector((-0.75, 0.1, 0.7)), rot @ Vector((0.6, 0.2, 0.6)), 0.11, 0.04,
                   curl=0.25, normal=rot @ Vector((0.6, 0, 0.6)), segs=8, fold=0.25)
        objs.append(obj("sprout", bm, sm))
    for o in objs:
        o.parent = parent
    return objs


def build_hero(frame, path):
    theta, phi, sq, sprout = POSES[frame]
    scene(192, 192, samples=160)
    rnd = random.Random(7)
    body = bpy.data.objects.new("body", None)
    link(body)
    body.scale = (1 - sq * 0.6, 1, 1 + sq)
    build_body(body, rnd, sprout)
    wn = mat_wing("wing_near")
    wf = mat_wing("wing_far", base="#070a04", bright=0.7)
    # far wing: behind, slight lag; near wing: in front of the body
    wing_mesh("wfar", wf, Vector((-0.10, 0.5, 0.32)), max(-22, theta - 16), phi * 0.8, L=0.58, W=0.19, side_sign=-1)
    wing_mesh("wnear", wn, Vector((-0.22, -0.62, 0.28)), theta, phi, L=0.66, W=0.2, side_sign=1)
    rim_rig((0, 0, 0), 0.56, rim=1.0, fill=1.0, top=0.8)
    render(path)


def build_dead(path):
    """A puff of scattering moss tufts, leaf scraps and glowing spores."""
    scene(192, 192, samples=128)
    rnd = random.Random(11)
    leaf_m = mat_leaf("scrap", "#0a0f05", "#9aa860", 0.45)
    bm = bmesh.new()
    strands = []
    for i in range(46):
        d = Vector((rnd.gauss(0, 1), rnd.gauss(0, 0.5), rnd.gauss(0, 1))).normalized()
        r = rnd.uniform(0.15, 0.72) ** 0.8
        c = d * r * 0.85
        s = 0.07 * (1.2 - r) + 0.02
        # moss tuft: a little cluster of strands
        for k in range(rnd.randint(8, 18)):
            dd = (d + Vector((rnd.gauss(0, .6), rnd.gauss(0, .6), rnd.gauss(0, .6)))).normalized()
            pts, rr = strand(c, dd, s * rnd.uniform(0.6, 1.2), 0.005, 0.0005, n=4, curl=0.2, rnd=rnd)
            strands.append((pts, rr))
        if rnd.random() < 0.5:
            f = Vector((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 1))).normalized()
            leaf_shape(bm, c, f, f.cross(Vector((0, 1, 0.3))).normalized(), rnd.uniform(0.05, 0.11), 0.025,
                       curl=rnd.uniform(-0.3, 0.3), segs=5)
    hair("puff", strands, mat_moss_hair("pf", trans="#9aa860", trans_amt=0.45, sheen=0.4))
    obj("scraps", bm, leaf_m)
    # broken wing pieces
    wing_mesh("w1", mat_wing("wd"), Vector((-0.3, -0.1, 0.25)), 60, 30, L=0.3, hind=False)
    wing_mesh("w2", mat_wing("wd2"), Vector((0.25, 0.1, -0.2)), 200, 10, L=0.26, hind=False)
    # spores
    sp = bmesh.new()
    for i in range(60):
        d = Vector((rnd.gauss(0, 1), rnd.gauss(0, 0.4), rnd.gauss(0, 1))).normalized()
        c = d * rnd.uniform(0.2, 0.9)
        bmesh.ops.create_icosphere(sp, subdivisions=1, radius=rnd.uniform(0.008, 0.02), matrix=Matrix.Translation(c))
    obj("spores", sp, mat_emit("spore", "#ffe9b8", 5.0))
    rim_rig((0, 0, 0), 0.56, rim=1.0, fill=1.0, top=0.8)
    render(path)
