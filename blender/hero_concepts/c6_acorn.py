"""Concept 6 - Acorn Knight: a polished chestnut nut body with fine grain streaks and a pointed
apiculus, a scaly cupule cap worn at a jaunty angle with a gilt helmet-trim, and a twin
oak-leaf propeller on the cap stalk."""
import math
import random

import bpy
import bmesh
from mathutils import Vector, Matrix, noise

from hc_lib import *  # noqa

NAME = "6_acorn_knight"
CAP_TH = math.radians(60)   # cap covers polar angle 0..CAP_TH
CAP_R = 1.075


def mat_nut():
    mat = new_mat("nut")
    nb = NB(mat)
    oc = coord(nb, "Object")
    sep = nb.n("ShaderNodeSeparateXYZ")
    nb.l(oc, sep.inputs[0])
    ang = nb.n("ShaderNodeMath", operation="ARCTAN2")
    nb.l(sep.outputs[1], ang.inputs[0])
    nb.l(sep.outputs[0], ang.inputs[1])
    n1 = noise_tex(nb, 2.5, 4, 0.5, oc)
    # grain streaks: noise in (angle, z) space, stretched along z (meridians)
    comb = nb.n("ShaderNodeCombineXYZ")
    nb.l(nb.math("ADD", nb.math("MULTIPLY", ang.outputs[0], 9.0), nb.math("MULTIPLY", n1.outputs["Fac"], 1.2)), comb.inputs[0])
    nb.l(nb.math("MULTIPLY", sep.outputs[2], 0.6), comb.inputs[1])
    st = noise_tex(nb, 1.0, 6, 0.65, comb.outputs[0])
    st2 = noise_tex(nb, 4.0, 3, 0.5, comb.outputs[0])
    grain = nb.math("ADD", nb.math("MULTIPLY", st.outputs["Fac"], 0.7), nb.math("MULTIPLY", st2.outputs["Fac"], 0.3))
    # darker toward the bottom tip, a lighter band where the cap shades it
    zt = nb.n("ShaderNodeMapRange")
    zt.inputs["From Min"].default_value = -1.0
    zt.inputs["From Max"].default_value = 0.6
    nb.l(sep.outputs[2], zt.inputs["Value"])
    col = nb.ramp(grain, [(0.25, hexcol("#5a240a")), (0.5, hexcol("#8a3e14")), (0.7, hexcol("#a8521c")), (0.85, hexcol("#c87a34"))])
    col = nb.mix_rgb(nb.math("MULTIPLY", nb.math("SUBTRACT", 1.0, zt.outputs[0]), 0.45), col, hexcol("#2a1006"))
    sp = noise_tex(nb, 70, 2, 0.5, oc)
    col = nb.mix_rgb(nb.math("MULTIPLY", nb.math("GREATER_THAN", sp.outputs["Fac"], 0.7), 0.25), col, hexcol("#1a0a04"))
    nrm = bump_node(nb, grain, 0.18, 0.01)
    p = nb.n("ShaderNodeBsdfPrincipled")
    nb.l(col, p.inputs["Base Color"])
    p.inputs["Roughness"].default_value = 0.32
    p.inputs["Coat Weight"].default_value = 0.8
    p.inputs["Coat Roughness"].default_value = 0.08
    p.inputs["Subsurface Weight"].default_value = 0.15
    p.inputs["Subsurface Radius"].default_value = (1.0, 0.4, 0.15)
    p.inputs["Subsurface Scale"].default_value = 0.05
    nb.l(nrm, p.inputs["Normal"])
    nb.finish(p.outputs[0])
    return mat


def mat_scale():
    mat = new_mat("scale")
    nb = NB(mat)
    oc = coord(nb, "Object")
    au = nb.n("ShaderNodeAttribute", attribute_name="tipf")
    n1 = noise_tex(nb, 40, 6, 0.6, oc)
    n2 = noise_tex(nb, 3, 3, 0.5, oc)
    col = nb.ramp(n2.outputs["Fac"], [(0.35, hexcol("#5a4a2a")), (0.65, hexcol("#8a7444"))])
    col = nb.mix_rgb(nb.math("MULTIPLY", n1.outputs["Fac"], 0.35), col, hexcol("#b8a070"))
    col = nb.mix_rgb(nb.math("POWER", au.outputs["Fac"], 1.5), col, hexcol("#2a1a0a"))
    nb.finish(principled(nb, col, 0.7, 0.4, bump_node(nb, n1.outputs["Fac"], 0.5, 0.004), sheen=0.5, sheen_col=hexcol("#ffe8c0")))
    return mat


def mat_oak():
    mat = new_mat("oak")
    nb = NB(mat)
    oc = coord(nb, "Object")
    au = nb.n("ShaderNodeAttribute", attribute_name="lu")
    av = nb.n("ShaderNodeAttribute", attribute_name="lv")
    u, v = au.outputs["Fac"], av.outputs["Fac"]
    mid = nb.math("LESS_THAN", nb.math("ABSOLUTE", v), 0.06)
    lat = nb.math("POWER", nb.math("ABSOLUTE", nb.math("SINE", nb.math("ADD", nb.math("MULTIPLY", u, 25.0),
                                                                           nb.math("MULTIPLY", nb.math("ABSOLUTE", v), -6.0)))), 30.0)
    vein = nb.math("MAXIMUM", mid, nb.math("MULTIPLY", lat, 0.6))
    n1 = noise_tex(nb, 25, 4, 0.6, oc)
    edge = nb.math("POWER", nb.math("ABSOLUTE", v), 3.0)
    col = nb.ramp(u, [(0.0, hexcol("#1e4a10")), (0.7, hexcol("#3e7a1c")), (1.0, hexcol("#6a9024"))])
    col = nb.mix_rgb(nb.math("MULTIPLY", edge, 0.6), col, hexcol("#c88a20"))
    col = nb.mix_rgb(nb.math("MULTIPLY", vein, 0.5), col, hexcol("#c8d870"))
    col = nb.mix_rgb(nb.math("MULTIPLY", n1.outputs["Fac"], 0.2), col, hexcol("#1a3a0a"))
    d = principled(nb, col, 0.4, 0.5, bump_node(nb, nb.math("SUBTRACT", 1.0, vein), 0.3, 0.004), sheen=0.4, sheen_col=hexcol("#f8ffe0"), coat=0.25)
    tr = translucent(nb, nb.mix_rgb(edge, hexcol("#a0e040"), hexcol("#ffb040")))
    nb.finish(mix_shader(nb, 0.38, d, tr))
    return mat


def oak_leaf(bm, base, fwd, side, L, W, us, vs, droop=0.1):
    fwd = Vector(fwd).normalized()
    side = Vector(side).normalized()
    nrm = fwd.cross(side).normalized()
    nu, nv = 40, 8
    grid = []
    for i in range(nu + 1):
        t = i / nu
        lobes = 0.62 + 0.38 * abs(math.cos(t * math.pi * 4.5 - 0.3))
        w = W * math.sin(math.pi * min(1.0, t ** 0.75)) * lobes * (1 - 0.25 * t)
        w = max(w, 0.003)
        row = []
        for j in range(nv + 1):
            s = -1 + 2 * j / nv
            c = Vector(base) + fwd * L * t + side * s * w + nrm * (0.18 * w * abs(s) - droop * L * t * t
                                                                     + 0.015 * math.sin(t * 20 + s * 3))
            row.append(bm.verts.new(c))
            us.append(t)
            vs.append(s)
        grid.append(row)
    for i in range(nu):
        for j in range(nv):
            bm.faces.new((grid[i][j], grid[i][j + 1], grid[i + 1][j + 1], grid[i + 1][j]))


def build(pose, qual):
    scene(qual)
    action = pose == "action"
    rnd = random.Random(17)
    root = empty("root")
    objs = [sphere("nut", mat_nut())]
    # apiculus (pointed tip at the bottom)
    bm = bmesh.new()
    pts = [Vector((0, 0, -0.96)), Vector((0.0, 0, -1.04)), Vector((0.01, 0, -1.1))]
    tube(bm, pts, [0.07, 0.035, 0.012], ring=12, cap=True)
    objs.append(obj("apiculus", bm, mat_dark("tipm", "#1a0a04", 0.4, 0.5)))
    look = (0.62, -0.72, 0.3) if action else (0.5, -0.85, 0.1)
    objs += eyes(look, lid_col="#1a0804", lid_rough=0.3)
    parent_all(objs, root)
    # ---- cap group
    cap = empty("cap")
    cparts = []
    # under-shell
    bm = bmesh.new()
    nth, nph = 24, 64
    rings = []
    for i in range(nth + 1):
        th = CAP_TH * i / nth
        rr = CAP_R + 0.025 * (i / nth) ** 4
        ring = []
        for j in range(nph):
            ph = 2 * math.pi * j / nph
            ring.append(bm.verts.new(Vector((math.sin(th) * math.cos(ph) * rr, math.sin(th) * math.sin(ph) * rr, math.cos(th) * rr))))
        rings.append(ring)
    for i in range(nth):
        for j in range(nph):
            bm.faces.new((rings[i][j], rings[i][(j + 1) % nph], rings[i + 1][(j + 1) % nph], rings[i + 1][j]))
    sm = mat_scale()
    shell = obj("shell", bm, sm)
    add_attr(shell, "tipf", [0.6] * len(shell.data.vertices))
    cparts.append(shell)
    # overlapping scales in a phyllotactic spiral
    bm = bmesh.new()
    tipf = []
    N = 420
    ga = math.pi * (3 - math.sqrt(5))
    for i in range(N):
        f = (i + 0.5) / N
        th = math.acos(1 - f * (1 - math.cos(CAP_TH)))
        ph = ga * i
        d = Vector((math.sin(th) * math.cos(ph), math.sin(th) * math.sin(ph), math.cos(th)))
        down = Vector((math.cos(th) * math.cos(ph), math.cos(th) * math.sin(ph), -math.sin(th)))
        if down.length < 1e-3:
            down = Vector((1, 0, 0))
        down.normalize()
        side = d.cross(down).normalized()
        sz = 0.085 * (0.75 + 0.5 * math.sin(th) ** 0.5) * rnd.uniform(0.9, 1.1)
        c = d * (CAP_R + 0.012 + 0.02 * (th / CAP_TH))
        # scale: a small cupped tongue pointing down the meridian, tip lifted
        nu, nv = 6, 4
        grid = []
        for a in range(nu + 1):
            t = a / nu
            w = sz * 0.55 * math.sin(math.pi * min(1.0, 0.25 + t * 0.85)) * (1 - 0.3 * t)
            row = []
            for b in range(nv + 1):
                s = -1 + 2 * b / nv
                p = c - down * sz * 0.3 + down * sz * 1.2 * t + side * s * w + d * (0.03 * t * t + 0.012 * (1 - s * s))
                row.append(bm.verts.new(p))
                tipf.append(t)
            grid.append(row)
        for a in range(nu):
            for b in range(nv):
                bm.faces.new((grid[a][b], grid[a][b + 1], grid[a + 1][b + 1], grid[a + 1][b]))
    so = obj("scales", bm, sm)
    sol = so.modifiers.new("solid", "SOLIDIFY")
    sol.thickness = 0.012
    add_attr(so, "tipf", tipf)
    cparts.append(so)
    # gilt helmet trim along the rim
    bm = bmesh.new()
    th = CAP_TH + math.radians(1.5)
    rr = CAP_R + 0.05
    pts = [Vector((math.sin(th) * math.cos(a) * rr, math.sin(th) * math.sin(a) * rr, math.cos(th) * rr)) for a in
           [2 * math.pi * i / 96 for i in range(97)]]
    tube(bm, pts, [0.032] * 97, ring=10, cap=False)
    gm = new_mat("gilt")
    nb = NB(gm)
    n1 = noise_tex(nb, 30, 5, 0.6, coord(nb, "Object"))
    gc = nb.ramp(n1.outputs["Fac"], [(0.3, hexcol("#8a5a1a")), (0.7, hexcol("#e8b850"))])
    nb.finish(principled(nb, gc, 0.25, 0.5, bump_node(nb, n1.outputs["Fac"], 0.2, 0.004), metallic=1.0))
    cparts.append(obj("trim", bm, gm))
    # stalk
    bm = bmesh.new()
    s0 = Vector((0, 0, CAP_R + 0.02))
    lean = -0.12 if action else 0.05
    s1 = s0 + Vector((lean, 0, 0.26))
    pts = bezier(s0, s0 + Vector((0, 0, 0.1)), s1 - Vector((0.03, 0, 0.08)), s1, 10)
    tube(bm, pts, [0.06 - 0.02 * i / 10 for i in range(11)], ring=10, bark=0.08, bark_f=20, cap=True, cap_base=True)
    stalk_m = mat_bark("stalk", "#2a1a0c", "#6a5030", "#3a4a1a", 0.0, 12, bump=0.3, rough=0.7)
    cparts.append(obj("stalk", bm, stalk_m))
    for p in cparts:
        p.parent = cap
    cap.rotation_mode = "XYZ"
    tilt_y = -20 if not action else -26
    cap.rotation_euler = (math.radians(-8), math.radians(tilt_y), 0)
    cap.parent = root
    # rotor: twin oak leaves
    rotor = empty("rotor", s1 + Vector((0, 0, 0.02)))
    rotor.rotation_mode = "ZYX"
    rotor.rotation_euler = (0, 0, math.radians(10 if not action else 65))
    rotor.parent = cap
    bm = bmesh.new()
    us, vs = [], []
    for k in (0, 1):
        a = math.pi * k
        fwd = Vector((math.cos(a), math.sin(a), 0.12))
        side = Vector((-math.sin(a), math.cos(a), 0))
        side = Matrix.Rotation(math.radians(38), 3, fwd.normalized()) @ side
        oak_leaf(bm, Vector((math.cos(a) * 0.03, math.sin(a) * 0.03, 0)), fwd, side, 0.85, 0.27, us, vs)
    lo = obj("oakleaves", bm, mat_oak())
    add_attr(lo, "lu", us)
    add_attr(lo, "lv", vs)
    lo.parent = rotor
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=10, radius=0.045)
    hub = obj("hub", bm, stalk_m)
    hub.parent = rotor
    if action:
        motion_blur(0.6)
        spin(rotor, 2, 240)
        root.rotation_euler = (0, math.radians(-12), 0)
    lights(rim=1.0, rim_col="#ffd8a8", rim2_col="#e8ffd0", fill_col="#8090b8")
    finish(NAME, pose, qual, glow=0.5)


if __name__ == "__main__":
    build(*args())
