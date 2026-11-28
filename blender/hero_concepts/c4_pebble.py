"""Concept 4 - Moss Pebble Spirit: a polished slate river-stone with quartz veins, lichen and carved
jade-glowing rune lines; a moss cushion on top grows a tiny bonsai whose two round
seed-leaves form the propeller."""
import math
import random

import bpy
import bmesh
from mathutils import Vector, Matrix, noise

from hc_lib import *  # noqa

NAME = "4_moss_pebble"


def mat_pebble():
    mat = new_mat("pebble")
    nb = NB(mat)
    oc = coord(nb, "Object")
    n1 = noise_tex(nb, 2.2, 6, 0.6, oc, distortion=0.3)
    gr = voronoi(nb, 55, oc, "F1")
    fleck = nb.math("GREATER_THAN", gr.outputs["Color"], 0.0)
    sepc = nb.n("ShaderNodeSeparateColor")
    nb.l(gr.outputs["Color"], sepc.inputs[0])
    fl = sepc.outputs[0]
    # quartz veins: thin bands of a distorted sine
    nq = noise_tex(nb, 1.2, 3, 0.5, oc)
    sep = nb.n("ShaderNodeSeparateXYZ")
    nb.l(oc, sep.inputs[0])
    band_in = nb.math("ADD", nb.math("ADD", nb.math("MULTIPLY", sep.outputs[0], 1.3), nb.math("MULTIPLY", sep.outputs[2], -2.2)),
                      nb.math("MULTIPLY", nq.outputs["Fac"], 2.5))
    vein = nb.math("POWER", nb.math("ABSOLUTE", nb.math("SINE", nb.math("MULTIPLY", band_in, 2.1))), 60.0)
    vein2 = nb.math("POWER", nb.math("ABSOLUTE", nb.math("SINE", nb.math("ADD", nb.math("MULTIPLY", band_in, 5.3), 1.0))), 200.0)
    vein = nb.math("MAXIMUM", vein, nb.math("MULTIPLY", vein2, 0.6))
    lw = nb.n("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.4
    face = nb.math("SUBTRACT", 1.0, lw.outputs["Facing"])
    col = nb.ramp(n1.outputs["Fac"], [(0.25, hexcol("#1e2a36")), (0.55, hexcol("#3e5262")), (0.8, hexcol("#6a7e8c"))])
    col = nb.mix_rgb(nb.math("MULTIPLY", nb.math("GREATER_THAN", fl, 0.82), 0.6), col, hexcol("#8a98a0"))
    col = nb.mix_rgb(nb.math("MULTIPLY", nb.math("LESS_THAN", fl, 0.12), 0.7), col, hexcol("#0a0e12"))
    col = nb.mix_rgb(nb.math("MULTIPLY", vein, 0.85), col, hexcol("#d8dcd8"))
    # lichen rosettes, mostly on the upper back
    li = voronoi(nb, 6, oc, "F1")
    ln = noise_tex(nb, 18, 4, 0.6, oc)
    lich = nb.math("MULTIPLY", nb.math("LESS_THAN", nb.math("ADD", li.outputs["Distance"], nb.math("MULTIPLY", ln.outputs["Fac"], 0.25)), 0.26),
                   nb.math("GREATER_THAN", nb.math("ADD", sep.outputs[2], nb.math("MULTIPLY", sep.outputs[0], -0.6)), 0.25))
    col = nb.mix_rgb(nb.math("MULTIPLY", lich, 0.85), col, nb.ramp(ln.outputs["Fac"], [(0.3, hexcol("#5a6a2a")), (0.7, hexcol("#b0b060"))]))
    rough = nb.math("ADD", 0.22, nb.math("MULTIPLY", lich, 0.6))
    h = nb.math("ADD", nb.math("MULTIPLY", n1.outputs["Fac"], 0.2), nb.math("MULTIPLY", lich, 0.4))
    h = nb.math("ADD", h, nb.math("MULTIPLY", vein, 0.05))
    nrm = bump_node(nb, h, 0.25, 0.02)
    p = nb.n("ShaderNodeBsdfPrincipled")
    nb.l(col, p.inputs["Base Color"])
    nb.l(rough, p.inputs["Roughness"])
    p.inputs["Coat Weight"].default_value = 0.9
    p.inputs["Coat Roughness"].default_value = 0.05
    nb.l(nrm, p.inputs["Normal"])
    # faint jade inner light bleeding through the stone near the runes
    p.inputs["Emission Color"].default_value = hexcol("#1a6a5a")
    nb.l(nb.math("MULTIPLY", nb.math("POWER", face, 3.0), 0.12), p.inputs["Emission Strength"])
    nb.finish(p.outputs[0])
    return mat


def mat_rune():
    mat = new_mat("rune")
    nb = NB(mat)
    lw = nb.n("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.3
    c = nb.ramp(lw.outputs["Facing"], [(0.0, hexcol("#7af0c8")), (0.6, hexcol("#18c890")), (1.0, hexcol("#087a60"))])
    nb.finish(nb.emission(c, 3.0))
    return mat


def frame(c):
    c = Vector(c).normalized()
    t1 = c.cross(Vector((0, 0, 1)))
    if t1.length < 1e-3:
        t1 = Vector((1, 0, 0))
    t1.normalize()
    t2 = t1.cross(c).normalized()
    return c, t1, t2


def proj(c, t1, t2, u, v, r=R):
    return (c + t1 * u + t2 * v).normalized() * r


def runes(bm, rnd):
    rr = R + 0.004
    w = 0.017
    # spiral glyph on the back-left flank
    c, t1, t2 = frame((-0.38, -0.72, -0.5))
    pts = []
    for i in range(120):
        t = i / 119
        a = t * 2.3 * 2 * math.pi
        rad = 0.04 + 0.22 * t
        pts.append(proj(c, t1, t2, math.cos(a) * rad, math.sin(a) * rad, rr))
    tube(bm, pts, [w * (0.6 + 0.4 * t) for t in [i / 119 for i in range(120)]], ring=8, cap=True)
    # a rune band arcing down the back-left limb
    c, t1, t2 = frame((-0.8, -0.55, 0.05))
    band = []
    for i in range(100):
        t = i / 99
        v = -0.75 + 1.5 * t
        band.append(proj(c, t1, t2, 0.18 * math.cos(v * 1.6) - 0.05, v, rr))
    for k in range(5, len(band) - 4, 8):
        p = band[k]
        tng = (band[k + 1] - band[k - 1]).normalized()
        nrm = p.normalized()
        bit = nrm.cross(tng).normalized()
        kind = (k // 8) % 3
        L = 0.11
        if kind == 0:   # tick
            seg = [(p - bit * s).normalized() * rr for s in (0.0, L * 0.5, L)]
        elif kind == 1:  # chevron
            seg = [(p + bit * L * 0.9 - tng * 0.05).normalized() * rr, (p + bit * L * 0.4 + tng * 0.03).normalized() * rr,
                   (p - tng * 0.05).normalized() * rr]
        else:            # dot below
            seg = None
            q = (p - bit * 0.07).normalized() * rr
            bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.024, matrix=Matrix.Translation(q))
        if seg:
            tube(bm, seg, [w * 0.7] * len(seg), ring=6, cap=True, cap_base=True)
    # small eye-of-stone glyph (circle + dot) on the upper back
    c, t1, t2 = frame((-0.25, -0.62, 0.72))
    pts = [proj(c, t1, t2, math.cos(a) * 0.13, math.sin(a) * 0.13, rr) for a in [2 * math.pi * i / 48 for i in range(49)]]
    tube(bm, pts, [w * 0.7] * 49, ring=6, cap=False)
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.03, matrix=Matrix.Translation(proj(c, t1, t2, 0, 0, rr)))


def mat_cotyledon():
    mat = new_mat("cot")
    nb = NB(mat)
    oc = coord(nb, "Object")
    au = nb.n("ShaderNodeAttribute", attribute_name="lu")
    n1 = noise_tex(nb, 30, 4, 0.6, oc)
    col = nb.ramp(au.outputs["Fac"], [(0.0, hexcol("#1a4a10")), (1.0, hexcol("#5aa028"))])
    col = nb.mix_rgb(nb.math("MULTIPLY", n1.outputs["Fac"], 0.3), col, hexcol("#a0d050"))
    d = principled(nb, col, 0.35, 0.5, bump_node(nb, n1.outputs["Fac"], 0.15, 0.005), sheen=0.5, sheen_col=hexcol("#f0ffe0"), coat=0.3)
    tr = translucent(nb, hexcol("#b0f050"))
    nb.finish(mix_shader(nb, 0.4, d, tr))
    return mat


def round_leaf(bm, base, fwd, side, L, W, cup=0.25):
    """Broad rounded seed-leaf (cotyledon) with a slight cup and a midrib crease; records u attr."""
    us = []
    fwd = Vector(fwd).normalized()
    side = Vector(side).normalized()
    nrm = fwd.cross(side).normalized()
    nu, nv = 14, 10
    grid = []
    for i in range(nu + 1):
        t = i / nu
        w = W * math.sin(math.pi * min(1.0, t ** 0.65)) if t < 1 else 0.0
        w = max(w, 0.004)
        row = []
        for j in range(nv + 1):
            s = -1 + 2 * j / nv
            c = Vector(base) + fwd * L * t + side * s * w + nrm * (cup * w * s * s - 0.02 * abs(s) * w + 0.12 * L * t * t)
            row.append(bm.verts.new(c))
            us.append(t)
        grid.append(row)
    for i in range(nu):
        for j in range(nv):
            bm.faces.new((grid[i][j], grid[i][j + 1], grid[i + 1][j + 1], grid[i + 1][j]))
    return us


def build(pose, qual):
    scene(qual)
    action = pose == "action"
    rnd = random.Random(11)
    root = empty("root")
    objs = [sphere("pebble", mat_pebble())]
    look = (0.62, -0.72, 0.3) if action else (0.5, -0.85, 0.1)
    objs += eyes(look, lid_col="#0a1014", lid_rough=0.25)
    bm = bmesh.new()
    runes(bm, rnd)
    objs.append(obj("runes", bm, mat_rune()))
    # moss cushion on the crown (hair curves)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=64, v_segments=48, radius=R)
    def w(f):
        c = f.calc_center_median()
        zz = c.z + 0.12 * noise.noise(c * 4.0) - 0.06 * c.x
        return 1.0 if zz > 0.74 else (0.25 if zz > 0.66 else 0.0)
    samp = surface_samples(bm, 1500, rnd, w)
    bm.free()
    mm = mat_moss_hair("moss", "#0a1a06", "#4a8a22", "#a0e050", 0.4)
    objs.append(hair("moss", moss_strands(samp, rnd, 0.075, 0.007, tuft=6, spread=0.016), mm))
    # bonsai trunk
    bark = mat_bark("bonsai", "#1a120c", "#5a4430", "#3a5a1a", 0.6, 9, stretch=(1, 1, 3), bump=0.4, rough=0.7)
    lean = -10 if action else 0
    rot = Matrix.Rotation(math.radians(lean), 3, "Y")
    b0 = Vector((-0.06, 0, 0.97))
    tip = b0 + rot @ Vector((0.05, 0, 0.62))
    pts = bezier(b0, b0 + rot @ Vector((-0.16, 0, 0.18)), b0 + rot @ Vector((0.2, 0, 0.3)), tip, 16)
    bm = bmesh.new()
    tube(bm, pts, [0.07 * (1 - 0.6 * i / 16) for i in range(17)], ring=10, bark=0.12, bark_f=14, cap=True, cap_base=True)
    # side branch with a cloud-pad of tiny leaves
    br0 = pts[7]
    br1 = br0 + rot @ Vector((-0.36, 0.02, 0.12))
    bpts = bezier(br0, br0 + rot @ Vector((-0.12, 0, 0.0)), br1 - rot @ Vector((-0.1, 0, -0.06)), br1, 8)
    tube(bm, bpts, [0.035 * (1 - 0.6 * i / 8) for i in range(9)], ring=8, bark=0.1, bark_f=14, cap=True)
    objs.append(obj("trunk", bm, bark))
    pad_c = br1 + rot @ Vector((-0.04, 0, 0.06))
    lb = bmesh.new()
    for i in range(70):
        d = Vector((rnd.gauss(0, 1), rnd.gauss(0, 1), abs(rnd.gauss(0, 0.6)) + 0.2)).normalized()
        p = pad_c + Vector((d.x * 0.17, d.y * 0.13, d.z * 0.07))
        f = (d + Vector((rnd.gauss(0, .4), rnd.gauss(0, .4), 0.3))).normalized()
        sd = f.cross(Vector((0, 0, 1)))
        if sd.length < 1e-3:
            sd = Vector((1, 0, 0))
        leaf_shape(lb, p, f, sd, 0.075, 0.026, curl=-0.2, segs=4, fold=0.2)
    objs.append(obj("pad", lb, mat_leaf("padleaf", "#163a10", "#8ad040", 0.4)))
    parent_all(objs, root)
    # propeller: two broad seed-leaves on the trunk tip
    rotor = empty("rotor", tip)
    rotor.rotation_mode = "ZYX"
    rotor.rotation_euler = (0, math.radians(lean), math.radians(20 if not action else 60))
    cot = mat_cotyledon()
    parts = []
    bm = bmesh.new()
    us = []
    for k in (0, 1):
        a = math.pi * k
        fwd = Vector((math.cos(a), math.sin(a), 0.22))
        side = Vector((-math.sin(a), math.cos(a), 0))
        us += round_leaf(bm, Vector((math.cos(a) * 0.02, math.sin(a) * 0.02, 0.0)), fwd,
                         Matrix.Rotation(math.radians(18 if k == 0 else -18), 3, fwd.normalized()) @ side, 0.5, 0.17)
    lo = obj("cotyledons", bm, cot)
    add_attr(lo, "lu", us)
    parts.append(lo)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=10, radius=0.035)
    parts.append(obj("hub", bm, bark))
    for p in parts:
        p.parent = rotor
    if action:
        motion_blur(0.6)
        spin(rotor, 2, 240)
        root.rotation_euler = (0, math.radians(-12), 0)
        rotor.location = Matrix.Rotation(math.radians(-12), 4, "Y") @ tip
        rotor.rotation_euler[1] = math.radians(lean - 12)
    lights(rim=1.0, rim_col="#d8fff0", rim2_col="#ffe0b8", fill_col="#7090b0")
    finish(NAME, pose, qual, glow=0.6)


if __name__ == "__main__":
    build(*args())
