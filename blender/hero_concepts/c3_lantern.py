"""Concept 3 - Lantern Bug: a round paper-lantern body (vermilion washi membrane, glowing gilt ribs),
firefly-green glowing belly, bronze cap with curled glow-tipped antennae, translucent veined
fan-fins, and a silk tassel hanging below."""
import math
import random

import bpy
import bmesh
from mathutils import Vector, Matrix, noise

from hc_lib import *  # noqa

NAME = "3_lantern_bug"
NRIB = 9  # horizontal ribs


def mat_paper():
    mat = new_mat("paper")
    nb = NB(mat)
    oc = coord(nb, "Object")
    sep = nb.n("ShaderNodeSeparateXYZ")
    nb.l(oc, sep.inputs[0])
    z = sep.outputs[2]
    # fibrous washi: stretched noise + fine fibres
    mp = nb.n("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1, 1, 6)
    nb.l(oc, mp.inputs["Vector"])
    fib = noise_tex(nb, 9, 8, 0.7, mp.outputs[0], distortion=1.5)
    n1 = noise_tex(nb, 3, 4, 0.5, oc)
    lw = nb.n("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.45
    face = nb.math("SUBTRACT", 1.0, lw.outputs["Facing"])
    # panels bulge between ribs: brightness peaks mid-panel
    rib_phase = nb.math("MULTIPLY", nb.math("ARCCOSINE", nb.math("MULTIPLY", z, 0.999)), (NRIB + 1) / math.pi)
    panel = nb.math("SINE", nb.math("MULTIPLY", rib_phase, math.pi))
    panel = nb.math("ABSOLUTE", panel)
    belly = nb.n("ShaderNodeMapRange")
    belly.inputs["From Min"].default_value = -0.62
    belly.inputs["From Max"].default_value = -0.92
    nb.l(z, belly.inputs["Value"])
    belly = belly.outputs[0]
    col = nb.ramp(face, [(0.0, hexcol("#2a0404")), (0.6, hexcol("#6a0c08")), (1.0, hexcol("#9a1c0c"))])
    col = nb.mix_rgb(nb.math("MULTIPLY", fib.outputs["Fac"], 0.3), col, hexcol("#c04a1a"))
    col = nb.mix_rgb(belly, col, hexcol("#9ac040"))
    glow = nb.math("MULTIPLY", nb.math("POWER", face, 1.4), nb.math("ADD", 0.45, nb.math("MULTIPLY", panel, 0.55)))
    emc = nb.ramp(glow, [(0.0, hexcol("#1a0302")), (0.4, hexcol("#6a0a04")), (0.8, hexcol("#d02a08")), (1.0, hexcol("#ff6a1c"))])
    emc = nb.mix_rgb(nb.math("MULTIPLY", nb.math("POWER", fib.outputs["Fac"], 2.0), 0.6), emc, hexcol("#ff9a40"))
    bel_c = nb.ramp(glow, [(0.0, hexcol("#3a4a08")), (0.6, hexcol("#c8e040")), (1.0, hexcol("#f8ffb0"))])
    emc = nb.mix_rgb(belly, emc, bel_c)
    ems = nb.math("ADD", nb.math("MULTIPLY", nb.math("POWER", glow, 1.8), 1.1), nb.math("MULTIPLY", belly, nb.math("ADD", 0.5, nb.math("MULTIPLY", glow, 1.5))))
    h = nb.math("ADD", nb.math("MULTIPLY", panel, 0.5), nb.math("MULTIPLY", fib.outputs["Fac"], 0.25))
    nrm = bump_node(nb, h, 0.3, 0.02)
    p = nb.n("ShaderNodeBsdfPrincipled")
    nb.l(col, p.inputs["Base Color"])
    p.inputs["Roughness"].default_value = 0.65
    p.inputs["Subsurface Weight"].default_value = 0.5
    p.inputs["Subsurface Radius"].default_value = (1.0, 0.35, 0.2)
    p.inputs["Subsurface Scale"].default_value = 0.1
    p.inputs["Sheen Weight"].default_value = 0.5
    p.inputs["Sheen Tint"].default_value = hexcol("#ffd8b0")
    nb.l(nrm, p.inputs["Normal"])
    nb.l(emc, p.inputs["Emission Color"])
    nb.l(ems, p.inputs["Emission Strength"])
    nb.finish(p.outputs[0])
    return mat


def mat_gilt(name="gilt", glow=1.2):
    mat = new_mat(name)
    nb = NB(mat)
    oc = coord(nb, "Object")
    n1 = noise_tex(nb, 25, 5, 0.6, oc)
    col = nb.ramp(n1.outputs["Fac"], [(0.3, hexcol("#6a3a10")), (0.7, hexcol("#d8a040"))])
    lw = nb.n("ShaderNodeLayerWeight")
    face = nb.math("SUBTRACT", 1.0, lw.outputs["Facing"])
    nb.finish(principled(nb, col, 0.3, 0.5, bump_node(nb, n1.outputs["Fac"], 0.2, 0.005), metallic=0.85,
                         emis=hexcol("#ffb050"), emis_str=nb.math("MULTIPLY", nb.math("POWER", face, 2.0), glow)))
    return mat


def mat_bronze():
    mat = new_mat("bronze")
    nb = NB(mat)
    oc = coord(nb, "Object")
    n1 = noise_tex(nb, 14, 8, 0.65, oc)
    pat = noise_tex(nb, 5, 4, 0.5, oc)
    col = nb.ramp(n1.outputs["Fac"], [(0.3, hexcol("#2a1608")), (0.65, hexcol("#7a4a1c")), (0.8, hexcol("#b07a38"))])
    col = nb.mix_rgb(nb.math("GREATER_THAN", pat.outputs["Fac"], 0.6), col, hexcol("#2a5a48"))  # verdigris patches
    nb.finish(principled(nb, col, 0.38, 0.5, bump_node(nb, n1.outputs["Fac"], 0.3, 0.01), metallic=0.8, coat=0.2))
    return mat


def mat_fin():
    mat = new_mat("fin")
    nb = NB(mat)
    au = nb.n("ShaderNodeAttribute", attribute_name="fu")
    av = nb.n("ShaderNodeAttribute", attribute_name="fv")
    u, v = au.outputs["Fac"], av.outputs["Fac"]
    rays = nb.math("POWER", nb.math("ABSOLUTE", nb.math("COSINE", nb.math("MULTIPLY", v, math.pi * 7))), 30.0)
    cross_ = nb.math("POWER", nb.math("ABSOLUTE", nb.math("SINE", nb.math("MULTIPLY", u, math.pi * 5))), 40.0)
    vein = nb.math("MAXIMUM", rays, nb.math("MULTIPLY", cross_, 0.0))
    lw = nb.n("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.3
    # thin-film-ish tint shift along the fin
    tint = nb.ramp(nb.math("ADD", nb.math("MULTIPLY", u, 0.7), nb.math("MULTIPLY", lw.outputs["Fresnel"], 0.5)),
                   [(0.0, hexcol("#ffb060")), (0.45, hexcol("#ff7a50")), (0.75, hexcol("#d86ab0")), (1.0, hexcol("#8ad8e0"))])
    glass = nb.n("ShaderNodeBsdfPrincipled")
    nb.l(tint, glass.inputs["Base Color"])
    glass.inputs["Roughness"].default_value = 0.15
    glass.inputs["Transmission Weight"].default_value = 0.8
    glass.inputs["IOR"].default_value = 1.2
    nb.l(tint, glass.inputs["Emission Color"])
    nb.l(nb.math("MULTIPLY", u, 0.5), glass.inputs["Emission Strength"])
    veinsh = principled(nb, hexcol("#6a2a0a"), 0.4, 0.5, emis=hexcol("#ffa040"), emis_str=0.9)
    sh = mix_shader(nb, vein, glass.outputs[0], veinsh)
    tp = nb.n("ShaderNodeBsdfTransparent")
    sh = mix_shader(nb, nb.math("MULTIPLY", nb.math("SUBTRACT", 1.0, vein), 0.45), sh, tp.outputs[0])
    nb.finish(sh)
    return mat


def fin(name, root, yaw, pitch, roll, L=0.75, spread=0.9):
    """Fan-shaped membrane fin: rays from a root, scalloped outer edge."""
    bm = bmesh.new()
    nu, nv = 12, 28
    us, vs = [], []
    grid = []
    for i in range(nu + 1):
        u = i / nu
        row = []
        for j in range(nv + 1):
            v = j / nv
            a = (v - 0.5) * spread
            scal = 1 - 0.08 * (1 - abs(math.cos(v * math.pi * 7)))   # scalloped edge between rays
            rr = L * u * (0.75 + 0.25 * math.sin(v * math.pi)) * (scal if u > 0.85 else 1.0)
            x = rr * math.cos(a)
            zz = rr * math.sin(a)
            y = 0.04 * math.sin(v * math.pi * 7) * u + 0.08 * u * u   # pleats
            row.append(bm.verts.new(Vector((x, y, zz))))
            us.append(u)
            vs.append(v)
        grid.append(row)
    for i in range(nu):
        for j in range(nv):
            bm.faces.new((grid[i][j], grid[i][j + 1], grid[i + 1][j + 1], grid[i + 1][j]))
    ob = obj(name, bm, mat_fin())
    add_attr(ob, "fu", us)
    add_attr(ob, "fv", vs)
    ob.rotation_mode = "ZYX"
    ob.location = root
    ob.rotation_euler = (math.radians(roll), math.radians(pitch), math.radians(yaw))
    return ob


def build(pose, qual):
    scene(qual)
    action = pose == "action"
    rnd = random.Random(5)
    root = empty("root")
    paper = sphere("paper", mat_paper())
    for v in paper.data.vertices:
        th = math.acos(max(-1.0, min(1.0, v.co.z / R)))
        ph = th * (NRIB + 1) / math.pi
        v.co *= 1 - 0.028 * (1 - abs(math.sin(math.pi * ph))) ** 2
    objs = [paper]
    look = (0.62, -0.72, 0.3) if action else (0.5, -0.85, 0.1)
    objs += eyes(look, lid_col="#1a0402", lid_rho=1.2, lid_k=0.72)
    gilt = mat_gilt()
    # horizontal ribs (latitude rings) - skip where they would cross the eyes? they pass behind (eyes protrude)
    bm = bmesh.new()
    for k in range(1, NRIB + 1):
        th = math.pi * k / (NRIB + 1)
        z = math.cos(th) * R
        r = math.sin(th) * R
        pts = [Vector((math.cos(a) * r * 0.976, math.sin(a) * r * 0.976, z * 0.976)) for a in
               [2 * math.pi * i / 96 for i in range(97)]]
        tube(bm, pts, [0.016] * len(pts), ring=8, cap=False)
    objs.append(obj("ribs", bm, gilt))
    # two meridian spines (front/back) give the lantern frame
    bm = bmesh.new()
    for a in (math.radians(90), math.radians(270)):
        pts = [Vector((math.sin(t) * math.cos(a) * 1.006, math.sin(t) * math.sin(a) * 1.006, math.cos(t))) for t in
               [math.pi * i / 64 for i in range(65)]]
        tube(bm, pts, [0.012] * len(pts), ring=6, cap=False)
    objs.append(obj("spines", bm, gilt))
    bronze = mat_bronze()
    # cap + bottom ring
    bm = bmesh.new()
    prof = [(0.0, 1.16), (0.30, 1.16), (0.34, 1.10), (0.36, 1.03), (0.30, 1.0), (0.26, 0.96), (0.0, 0.96)]
    for zsgn, scale in ((1, 1.0), (-1, 0.85)):
        rings = []
        for rr, zz in prof:
            ring = []
            for i in range(48):
                a = 2 * math.pi * i / 48
                ring.append(bm.verts.new(Vector((math.cos(a) * rr * scale, math.sin(a) * rr * scale, zsgn * zz * (1 if zsgn > 0 else 0.99)))))
            rings.append(ring)
        for a_, b_ in zip(rings[:-1], rings[1:]):
            for i in range(48):
                f = (a_[i], a_[(i + 1) % 48], b_[(i + 1) % 48], b_[i])
                bm.faces.new(f if zsgn > 0 else f[::-1])
    capob = obj("caps", bm, bronze)
    subsurf(capob, 1)
    objs.append(capob)
    # little hanging loop on top
    bm = bmesh.new()
    pts = [Vector((math.cos(a) * 0.09, 0, 1.24 + math.sin(a) * 0.09)) for a in [2 * math.pi * i / 32 for i in range(33)]]
    tube(bm, pts, [0.018] * 33, ring=8, cap=False)
    objs.append(obj("loop", bm, bronze))
    # antennae: curl forward, glowing bulb tips
    bm = bmesh.new()
    tips = []
    for side, yoff in ((1, -0.06), (-1, 0.12)):
        b0 = Vector((0.18, yoff, 1.14))
        sweep = -0.15 if action else 0.0
        p1 = b0 + Vector((0.15, 0, 0.35))
        p2 = b0 + Vector((0.55 + sweep, yoff * 0.5, 0.55 + 0.1 * side))
        p3 = b0 + Vector((0.68 + sweep, yoff * 0.6, 0.32 + 0.08 * side))
        pts = bezier(b0, p1, p2, p3, 16)
        tube(bm, pts, [0.022 - 0.012 * i / 16 for i in range(17)], ring=8, cap=False)
        tips.append(p3)
    objs.append(obj("antennae", bm, bronze))
    bm = bmesh.new()
    for t in tips:
        bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=10, radius=0.055, matrix=Matrix.Translation(t))
    objs.append(obj("bulbs", bm, emit_mat("bulb", "#d8ff70", 7.0)))
    # tassel: bead + silk threads (hair curves) swinging back in flight
    bead_c = Vector((0, 0, -1.12))
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=20, v_segments=12, radius=0.07, matrix=Matrix.Translation(bead_c))
    bead_m = mat_gilt("bead", 2.0)
    objs.append(obj("bead", bm, bead_m))
    threads = []
    swing = Vector((-0.55, 0, 0.12)) if action else Vector((-0.06, 0, 0))
    knot = bead_c + Vector((0, 0, -0.12)) + swing * 0.15
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=10, radius=0.05, matrix=Matrix.Translation(knot))
    objs.append(obj("knot", bm, bead_m))
    for i in range(260):
        a = rnd.uniform(0, 2 * math.pi)
        rr = rnd.uniform(0.0, 0.06)
        p0 = knot + Vector((math.cos(a) * rr, math.sin(a) * rr, -0.02))
        L = rnd.uniform(0.62, 0.78)
        spread = Vector((math.cos(a), math.sin(a), 0)) * rr * 1.6
        p3 = p0 + Vector((0, 0, -L)) + spread + swing * L * 1.3
        p1 = p0 + Vector((0, 0, -L * 0.3)) + spread * 0.3
        p2 = p0 + Vector((0, 0, -L * 0.7)) + spread * 0.8 + swing * L * 0.6
        threads.append((bezier(p0, p1, p2, p3, 7), [0.0045 - 0.003 * k / 7 for k in range(8)]))
    tm = new_mat("silk")
    nb = NB(tm)
    hi = nb.n("ShaderNodeHairInfo")
    col = nb.ramp(hi.outputs["Intercept"], [(0.0, hexcol("#c8901a")), (0.25, hexcol("#b0200c")), (1.0, hexcol("#ff5a2a"))])
    hb = nb.n("ShaderNodeBsdfHairPrincipled")
    hb.parametrization = "COLOR"
    nb.l(col, hb.inputs["Color"])
    hb.inputs["Roughness"].default_value = 0.25
    hb.inputs["Radial Roughness"].default_value = 0.4
    nb.finish(add_shader(nb, hb.outputs[0], nb.emission(col, 0.35)))
    objs.append(hair("tassel", threads, tm))
    parent_all(objs, root)
    # fins on the back-left flank, angled out behind
    fins = []
    flap = 35 if action else 0
    fins.append(fin("finA", Vector((-0.7, 0.2, 0.45)), 160, -35 - flap * 0.6, -15, L=1.0, spread=1.1))
    fins.append(fin("finB", Vector((-0.75, 0.3, -0.2)), 195, 20 + flap * 0.3, 15, L=0.72, spread=0.9))
    parent_all(fins, root)
    if action:
        motion_blur(0.5)
        for f in fins:
            base = f.rotation_euler[0]
            for fr, k in ((0, -1), (1, 0), (2, 1)):
                f.rotation_euler[0] = base + math.radians(30) * k
                f.keyframe_insert("rotation_euler", index=0, frame=fr)
            f.rotation_euler[0] = base
        root.rotation_euler = (0, math.radians(-12), 0)
    bpy.context.scene.frame_set(1)
    lights(rim=0.9, rim_col="#ffc890", rim2_col="#ffb0a0", fill_col="#8090c0")
    finish(NAME, pose, qual, glow=0.6)


if __name__ == "__main__":
    build(*args())
