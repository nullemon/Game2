"""Concept 1 - Seed-pod Lumen: translucent teal seed-pod, warm amber heart-glow, leaf-vein skin,
maple-seed (samara) rotor on a little stem with sepal collar."""
import math
import random

import bpy
import bmesh
from mathutils import Vector, Matrix

from hc_lib import *  # noqa

NAME = "1_seedpod_lumen"


def mat_pod():
    """Translucent teal skin; a branching leaf-vein network (meridian main veins from the stem +
    voronoi net) carries warm amber light from the glowing heart."""
    mat = new_mat("pod")
    nb = NB(mat)
    oc = coord(nb, "Object")
    nz = noise_tex(nb, 1.6, 3, 0.5, oc)
    mv = nb.n("ShaderNodeMix", data_type="VECTOR", clamp_factor=True)
    nb.l(oc, nb.sock(mv.inputs, "A", "VECTOR"))
    nb.l(nz.outputs["Color"], nb.sock(mv.inputs, "B", "VECTOR"))
    nb.sock(mv.inputs, "Factor", "VALUE").default_value = 0.3
    wv = nb.sock(mv.outputs, "Result", "VECTOR")
    sep = nb.n("ShaderNodeSeparateXYZ")
    nb.l(oc, sep.inputs[0])
    x, y, z = sep.outputs[0], sep.outputs[1], sep.outputs[2]
    phi = nb.n("ShaderNodeMath", operation="ARCTAN2")
    nb.l(y, phi.inputs[0])
    nb.l(x, phi.inputs[1])
    wob = noise_tex(nb, 1.8, 1, 0.5, oc).outputs["Fac"]
    mer = nb.math("ABSOLUTE", nb.math("SINE", nb.math("ADD", nb.math("MULTIPLY", phi.outputs[0], 4.5),
                                                       nb.math("MULTIPLY", wob, 1.5))))
    # sin(theta) so the main veins taper toward the poles
    st = nb.math("SQRT", nb.math("MAXIMUM", nb.math("SUBTRACT", 1.0, nb.math("MULTIPLY", z, z)), 0.0))
    main = nb.math("SUBTRACT", 1.0, nb.math("MINIMUM", nb.math("DIVIDE", mer, nb.math("ADD", nb.math("MULTIPLY", st, 0.04), 0.05)), 1.0))
    # main veins fade out toward the bottom
    zfade = nb.n("ShaderNodeMapRange")
    zfade.inputs["From Min"].default_value = -0.75
    zfade.inputs["From Max"].default_value = 0.1
    nb.l(z, zfade.inputs["Value"])
    main = nb.math("MULTIPLY", main, zfade.outputs[0])
    # secondary veins branch off lower down, between the mains
    mer2 = nb.math("ABSOLUTE", nb.math("SINE", nb.math("ADD", nb.math("MULTIPLY", phi.outputs[0], 9.0),
                                                        nb.math("ADD", nb.math("MULTIPLY", wob, 3.2), 1.2))))
    sec = nb.math("SUBTRACT", 1.0, nb.math("MINIMUM", nb.math("DIVIDE", mer2, 0.045), 1.0))
    zb = nb.n("ShaderNodeMapRange")
    zb.inputs["From Min"].default_value = 0.45
    zb.inputs["From Max"].default_value = 0.0
    nb.l(z, zb.inputs["Value"])
    zb2 = nb.n("ShaderNodeMapRange")
    zb2.inputs["From Min"].default_value = -0.95
    zb2.inputs["From Max"].default_value = -0.5
    nb.l(z, zb2.inputs["Value"])
    sec = nb.math("MULTIPLY", nb.math("MULTIPLY", sec, nb.math("MULTIPLY", zb.outputs[0], zb2.outputs[0])), 0.7)
    main = nb.math("MAXIMUM", main, sec)
    vo2 = voronoi(nb, 7.0, wv, "DISTANCE_TO_EDGE")
    vo3 = voronoi(nb, 18.0, wv, "DISTANCE_TO_EDGE")
    v2 = nb.math("MULTIPLY", nb.math("SUBTRACT", 1.0, nb.math("MINIMUM", nb.math("MULTIPLY", vo2.outputs["Distance"], 60), 1.0)), 0.35)
    v3 = nb.math("MULTIPLY", nb.math("SUBTRACT", 1.0, nb.math("MINIMUM", nb.math("MULTIPLY", vo3.outputs["Distance"], 90), 1.0)), 0.18)
    vein = nb.math("MAXIMUM", nb.math("MAXIMUM", main, v2), v3)
    cell = nb.math("POWER", nb.math("MINIMUM", nb.math("MULTIPLY", vo2.outputs["Distance"], 7), 1.0), 0.5)
    sp = noise_tex(nb, 45, 2, 0.5, oc)
    speck = nb.math("GREATER_THAN", sp.outputs["Fac"], 0.7)
    lw = nb.n("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.45
    face = nb.math("SUBTRACT", 1.0, lw.outputs["Facing"])
    dz = nb.math("ADD", z, 0.12)
    dx = nb.math("ADD", x, 0.1)
    rad = nb.math("SQRT", nb.math("ADD", nb.math("MULTIPLY", dz, dz), nb.math("MULTIPLY", dx, dx)))
    heart = nb.math("POWER", nb.math("MAXIMUM", nb.math("SUBTRACT", 1.0, nb.math("MULTIPLY", rad, 1.05)), 0.0), 1.4)
    glow = nb.math("MULTIPLY", heart, nb.math("POWER", face, 0.7))
    base = nb.ramp(face, [(0.0, hexcol("#073a36")), (0.6, hexcol("#106a5c")), (1.0, hexcol("#1c8a6c"))])
    base = nb.mix_rgb(nb.math("MULTIPLY", speck, 0.25), base, hexcol("#6ab898"))
    base = nb.mix_rgb(nb.math("MULTIPLY", vein, 0.7), base, hexcol("#c88a3a"))
    # inner light: teal between veins, amber heart; veins carry amber light everywhere
    em_col = nb.ramp(glow, [(0.0, hexcol("#052a28")), (0.3, hexcol("#11604e")), (0.65, hexcol("#c86a1c")), (1.0, hexcol("#ffa030"))])
    em_col = nb.mix_rgb(vein, em_col, hexcol("#ff9a2a"))
    em_str = nb.math("ADD", nb.math("MULTIPLY", glow, 1.6), 0.07)
    em_str = nb.math("ADD", em_str, nb.math("MULTIPLY", vein, nb.math("ADD", 0.9, nb.math("MULTIPLY", heart, 2.6))))
    h = nb.math("ADD", nb.math("MULTIPLY", cell, 0.5), nb.math("MULTIPLY", vein, 0.35))
    nrm = bump_node(nb, h, 0.3, 0.02)
    p = nb.n("ShaderNodeBsdfPrincipled")
    nb.l(base, p.inputs["Base Color"])
    p.inputs["Roughness"].default_value = 0.35
    p.inputs["Subsurface Weight"].default_value = 0.85
    p.inputs["Subsurface Radius"].default_value = (0.35, 0.75, 0.55)
    p.inputs["Subsurface Scale"].default_value = 0.25
    p.inputs["Coat Weight"].default_value = 0.6
    p.inputs["Coat Roughness"].default_value = 0.05
    p.inputs["Sheen Weight"].default_value = 0.3
    p.inputs["Sheen Tint"].default_value = hexcol("#c8ffe8")
    nb.l(nrm, p.inputs["Normal"])
    nb.l(em_col, p.inputs["Emission Color"])
    nb.l(em_str, p.inputs["Emission Strength"])
    nb.finish(p.outputs[0])
    return mat


def mat_samara():
    mat = new_mat("samara")
    nb = NB(mat)
    au = nb.n("ShaderNodeAttribute", attribute_name="wu")
    av = nb.n("ShaderNodeAttribute", attribute_name="wv")
    u, v = au.outputs["Fac"], av.outputs["Fac"]
    ratio = nb.math("DIVIDE", nb.math("ADD", v, 1.0), nb.math("ADD", u, 0.1))
    vl = nb.math("POWER", nb.math("ABSOLUTE", nb.math("SINE", nb.math("MULTIPLY", ratio, 9.0))), 14.0)
    lead = nb.math("LESS_THAN", v, -0.8)
    vein = nb.math("MAXIMUM", nb.math("MULTIPLY", vl, 0.75), lead)
    n1 = noise_tex(nb, 30, 4, 0.6, coord(nb, "Object"))
    glowc = nb.mix_rgb(nb.math("POWER", u, 0.7), hexcol("#c07828"), hexcol("#ffc878"))
    glowc = nb.mix_rgb(nb.math("MULTIPLY", n1.outputs["Fac"], 0.35), glowc, hexcol("#a05a20"))
    glowc = nb.mix_rgb(vein, glowc, hexcol("#4a2408"))
    tr = translucent(nb, glowc)
    dcol = nb.mix_rgb(vein, hexcol("#6a4418"), hexcol("#2a1406"))
    d = principled(nb, dcol, 0.5, 0.4, sheen=0.5, sheen_col=hexcol("#fff0dc"))
    sh = mix_shader(nb, 0.6, d, tr)
    edge = nb.math("GREATER_THAN", nb.math("ABSOLUTE", v), 0.92)
    tp = nb.n("ShaderNodeBsdfTransparent")
    sh = mix_shader(nb, nb.math("MULTIPLY", nb.math("SUBTRACT", 1.0, nb.math("MAXIMUM", vein, edge)), 0.15), sh, tp.outputs[0])
    nb.finish(sh)
    return mat


def samara_blade(name, mat, root, yaw, L=1.1, W=0.27, pitch=14, dihedral=12):
    bm = bmesh.new()
    us, vs = [], []
    nu, nv = 28, 10
    grid = []
    for i in range(nu + 1):
        u = i / nu
        w = W * (0.3 + 0.7 * math.sin(min(1.0, u * 1.3) * math.pi / 2)) * math.sqrt(max(0.0, 1 - max(0.0, (u - 0.7) / 0.3) ** 2))
        row = []
        for j in range(nv + 1):
            v = -1 + 2 * j / nv
            off = (v * (1.15 if v > 0 else 0.55)) * w
            x = L * u
            y = off + 0.25 * W * u * u
            z = 0.035 * math.sin(math.pi * u) * (1 - v * v) + 0.02 * math.sin(u * 7 + v * 2) * u
            row.append(bm.verts.new(Vector((x, y, z))))
            us.append(u)
            vs.append(v)
        grid.append(row)
    for i in range(nu):
        for j in range(nv):
            bm.faces.new((grid[i][j], grid[i][j + 1], grid[i + 1][j + 1], grid[i + 1][j]))
    ob = obj(name, bm, mat)
    add_attr(ob, "wu", us)
    add_attr(ob, "wv", vs)
    ob.matrix_world = Matrix.Translation(root) @ Matrix.Rotation(math.radians(yaw), 4, "Z") \
        @ Matrix.Rotation(math.radians(-dihedral), 4, "Y") @ Matrix.Rotation(math.radians(pitch), 4, "X")
    return ob


def build(pose, qual):
    scene(qual)
    action = pose == "action"
    rnd = random.Random(3)
    root = empty("root")
    objs = [sphere("pod", mat_pod())]
    look = (0.62, -0.74, 0.3) if action else (0.5, -0.85, 0.1)
    objs += eyes(look, lid_col="#04201c")
    # sepal collar around the stem
    leaf_m = new_mat("sepal")
    nb = NB(leaf_m)
    n1 = noise_tex(nb, 20, 3, 0.5, coord(nb, "Object"))
    c = nb.ramp(n1.outputs["Fac"], [(0.3, hexcol("#0e3a26")), (0.8, hexcol("#2a6a3a"))])
    d = principled(nb, c, 0.45, 0.5, bump_node(nb, n1.outputs["Fac"], 0.2, 0.01), sheen=0.4, sheen_col=hexcol("#e8ffe0"))
    nb.finish(mix_shader(nb, 0.35, d, translucent(nb, hexcol("#8ac060"))))
    lb = bmesh.new()
    top = Vector((-0.05, 0, R))
    for k in range(6):
        a = 2 * math.pi * k / 6 + 0.3
        rr = 0.12
        p = Vector((math.cos(a) * rr - 0.05, math.sin(a) * rr, math.sqrt(R * R - rr * rr) - 0.01))
        f = (p.normalized() * 0.55 + Vector((math.cos(a), math.sin(a), 0))).normalized()
        leaf_shape(lb, p, f, Vector((-math.sin(a), math.cos(a), 0)), 0.32, 0.1, curl=-0.35, segs=8, fold=0.25)
    sep_ob = obj("sepals", lb, leaf_m)
    subsurf(sep_ob, 1)
    objs.append(sep_ob)
    # stem
    stem_m = mat_bark("stem", "#0c1a0e", "#3a5a2a", "#2a4a1a", 0.0, 8, bump=0.15, rough=0.6)
    bm = bmesh.new()
    lean = -8 if action else 4
    rot = Matrix.Rotation(math.radians(lean), 3, "Y")
    tip = top + rot @ Vector((0.03, 0, 0.3))
    pts = bezier(top - Vector((0, 0, 0.05)), top + rot @ Vector((0, 0, 0.14)), tip - rot @ Vector((0.02, 0, 0.1)), tip, 10)
    tube(bm, pts, [0.045 - 0.018 * i / 10 for i in range(11)], ring=10, cap=True)
    objs.append(obj("stem", bm, stem_m))
    parent_all(objs, root)
    # rotor
    rotor = empty("rotor", tip)
    rotor.rotation_mode = "ZYX"
    rotor.rotation_euler = (0, math.radians(lean), math.radians(25 if not action else 70))
    nut_m = new_mat("nut")
    nb = NB(nut_m)
    lw = nb.n("ShaderNodeLayerWeight")
    face = nb.math("SUBTRACT", 1.0, lw.outputs["Facing"])
    col = nb.ramp(face, [(0.0, hexcol("#2a1a08")), (1.0, hexcol("#8a5a22"))])
    nb.finish(principled(nb, col, 0.35, 0.5, sss=0.3, emis=hexcol("#ffa040"), emis_str=nb.math("MULTIPLY", nb.math("POWER", face, 3), 0.6), coat=0.6))
    parts = []
    nbm = bmesh.new()
    for k in (0, 1):
        a = math.radians(180 * k)
        cc = Vector((math.cos(a) * 0.08, math.sin(a) * 0.08, 0.0))
        bmesh.ops.create_uvsphere(nbm, u_segments=24, v_segments=14, radius=0.075,
                                  matrix=Matrix.Translation(cc) @ Matrix.Rotation(a, 4, "Z") @ Matrix.Diagonal((1.4, 0.85, 0.75, 1)))
    nuts = obj("nuts", nbm, nut_m)
    parts.append(nuts)
    sam = mat_samara()
    for k in (0, 1):
        a = 180 * k
        r0 = Vector((math.cos(math.radians(a)) * 0.13, math.sin(math.radians(a)) * 0.13, 0.0))
        parts.append(samara_blade(f"blade{k}", sam, r0, a, pitch=16, dihedral=10))
    for p in parts:
        p.parent = rotor
    if action:
        motion_blur(0.6)
        spin(rotor, 2, 260)
        root.rotation_euler = (0, math.radians(-12), 0)
    lights(rim=1.0, rim_col="#ffd6a0", rim2_col="#a8ffe0", fill_col="#80b0c8")
    if action:
        # rotor follows the tilted body
        bpy.context.view_layer.update()
        rotor.location = Matrix.Rotation(math.radians(-12), 4, "Y") @ tip
        rotor.rotation_euler[1] = math.radians(lean - 12)
    finish(NAME, pose, qual)


if __name__ == "__main__":
    build(*args())
