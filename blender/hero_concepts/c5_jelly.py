"""Concept 5 - Bubble Jelly: a glassy, iridescent jelly sphere with a glowing four-lobed heart
(moon-jelly gonads), drifting inner motes, and frilled oral-arm ribbons + fine tentacles
trailing behind. Flies with a jellyfish pulse (action: squeezed bell, ribbons streaming)."""
import math
import random

import bpy
import bmesh
from mathutils import Vector, Matrix, noise

from hc_lib import *  # noqa

NAME = "5_bubble_jelly"


def mat_bell():
    mat = new_mat("bell")
    nb = NB(mat)
    lw = nb.n("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.35
    fres = lw.outputs["Facing"]
    oc = coord(nb, "Object")
    n1 = noise_tex(nb, 3, 3, 0.5, oc)
    p = nb.n("ShaderNodeBsdfPrincipled")
    sepz = nb.n("ShaderNodeSeparateXYZ")
    nb.l(oc, sepz.inputs[0])
    zt = nb.math("MULTIPLY", nb.math("ADD", sepz.outputs[2], 1.0), 0.5)
    nb.l(nb.ramp(zt, [(0.0, hexcol("#c8a8ff")), (0.5, hexcol("#a0d8ff")), (1.0, hexcol("#b0fff0"))]), p.inputs["Base Color"])
    p.inputs["Roughness"].default_value = 0.04
    p.inputs["IOR"].default_value = 1.18
    p.inputs["Transmission Weight"].default_value = 1.0
    try:
        p.inputs["Thin Film Thickness"].default_value = 520.0
        p.inputs["Thin Film IOR"].default_value = 1.4
    except KeyError:
        pass
    nrm = bump_node(nb, n1.outputs["Fac"], 0.08, 0.02)
    nb.l(nrm, p.inputs["Normal"])
    # fresnel rim glow so the bell edge reads on dark backgrounds
    rimc = nb.ramp(fres, [(0.0, hexcol("#000000")), (0.7, hexcol("#082a4a")), (0.9, hexcol("#2ab0e0")), (1.0, hexcol("#a8f0ff"))])
    e = nb.emission(rimc, 1.1)
    nb.finish(add_shader(nb, p.outputs[0], e))
    # interior jelly haze
    v = nb.n("ShaderNodeVolumePrincipled")
    v.inputs["Color"].default_value = hexcol("#4ab8ff")
    v.inputs["Density"].default_value = 0.05
    v.inputs["Anisotropy"].default_value = 0.3
    v.inputs["Absorption Color"].default_value = hexcol("#6aa8ff")
    v.inputs["Emission Color"].default_value = hexcol("#3a4aff")
    v.inputs["Emission Strength"].default_value = 0.35
    nb.l(v.outputs[0], nb.out.inputs["Volume"])
    return mat


def mat_heart():
    mat = new_mat("heart")
    nb = NB(mat)
    lw = nb.n("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.5
    c = nb.ramp(lw.outputs["Facing"], [(0.0, hexcol("#ff6ad0")), (0.6, hexcol("#b020a8")), (1.0, hexcol("#3a0a70"))])
    st = nb.ramp(lw.outputs["Facing"], [(0.0, (1.4, 1.4, 1.4, 1)), (1.0, (0.0, 0.0, 0.0, 1))])
    sc = nb.n("ShaderNodeSeparateColor")
    nb.l(st, sc.inputs[0])
    e = nb.emission(c, sc.outputs[0])
    tp = nb.n("ShaderNodeBsdfTransparent")
    nb.finish(mix_shader(nb, lw.outputs["Facing"], e, tp.outputs[0]))
    return mat


def mat_ribbon(name, edge_col="#ff90e8", body_col="#8a60ff", em=1.2):
    mat = new_mat(name)
    nb = NB(mat)
    av = nb.n("ShaderNodeAttribute", attribute_name="rv")
    au = nb.n("ShaderNodeAttribute", attribute_name="ru")
    v = av.outputs["Fac"]
    u = au.outputs["Fac"]
    edge = nb.math("POWER", nb.math("ABSOLUTE", v), 4.0)
    col = nb.mix_rgb(edge, hexcol(body_col), hexcol(edge_col))
    col = nb.mix_rgb(nb.math("MULTIPLY", u, 0.6), col, hexcol("#40c8ff"))
    tr = translucent(nb, col)
    g = nb.n("ShaderNodeBsdfPrincipled")
    nb.l(col, g.inputs["Base Color"])
    g.inputs["Roughness"].default_value = 0.1
    g.inputs["Transmission Weight"].default_value = 0.7
    g.inputs["IOR"].default_value = 1.15
    sh = mix_shader(nb, 0.5, g.outputs[0], tr)
    sh = add_shader(nb, sh, nb.emission(col, nb.math("MULTIPLY", nb.math("ADD", nb.math("MULTIPLY", edge, 1.0), 0.25),
                                                        nb.math("SUBTRACT", 1.0, nb.math("MULTIPLY", u, 0.6)))))
    tp = nb.n("ShaderNodeBsdfTransparent")
    fade = nb.math("MULTIPLY", nb.math("POWER", u, 2.0), 0.8)
    fade = nb.math("ADD", fade, nb.math("MULTIPLY", nb.math("SUBTRACT", 1.0, edge), 0.2))
    sh = mix_shader(nb, nb.math("MINIMUM", fade, 0.9), sh, tp.outputs[0])
    nb.finish(sh)
    return mat


def ribbon(bm, path, width, twist, ruffle, rnd, us, vs, nv=6):
    """Frilled ribbon along a polyline; edges ruffled sinusoidally."""
    n = len(path)
    rows = []
    for i, p in enumerate(path):
        t = i / (n - 1)
        tng = (path[min(i + 1, n - 1)] - path[max(i - 1, 0)]).normalized()
        side = tng.cross(Vector((0, 1, 0)))
        if side.length < 1e-3:
            side = Vector((0, 0, 1))
        side.normalize()
        a = twist * t
        nrm = tng.cross(side).normalized()
        sd = side * math.cos(a) + nrm * math.sin(a)
        nd = tng.cross(sd).normalized()
        w = width * (1 - 0.75 * t) * (0.8 + 0.2 * math.sin(t * 9))
        row = []
        for j in range(nv + 1):
            v = -1 + 2 * j / nv
            fr = ruffle * w * math.sin(t * 22 + v * 2) * v * v
            row.append(bm.verts.new(p + sd * v * w + nd * fr))
            us.append(t)
            vs.append(v)
        rows.append(row)
    for i in range(n - 1):
        for j in range(nv):
            bm.faces.new((rows[i][j], rows[i][j + 1], rows[i + 1][j + 1], rows[i + 1][j]))


def build(pose, qual):
    scene(qual, glass=True)
    s = bpy.context.scene
    s.cycles.volume_bounces = 2
    s.cycles.volume_step_rate = 2.0
    action = pose == "action"
    rnd = random.Random(8)
    root = empty("root")
    objs = [sphere("bell", mat_bell())]
    look = (0.62, -0.72, 0.3) if action else (0.5, -0.85, 0.1)
    objs += eyes(look, lid_col="#0c0a2a", lid_rough=0.2, embed=0.3)
    # four soft glowing lobes (moon-jelly gonads) around a bright nucleus, behind/left of the eyes
    hm = mat_heart()
    bm = bmesh.new()
    hc = Vector((-0.4, 0.25, 0.02))
    for k in range(4):
        a = math.pi / 4 + k * math.pi / 2
        c = hc + Vector((math.cos(a) * 0.2, 0.02 * k, math.sin(a) * 0.2))
        q = Matrix.Rotation(a, 4, "Y")
        bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=16, radius=1.0,
                                  matrix=Matrix.Translation(c) @ q @ Matrix.Diagonal((0.18, 0.1, 0.12, 1)))
    bmesh.ops.create_icosphere(bm, subdivisions=3, radius=0.075, matrix=Matrix.Translation(hc))
    objs.append(obj("heart", bm, hm))
    # marginal lights: a ring of tiny glowing dots around the lower bell, where the ribbons hang from
    bm = bmesh.new()
    for i in range(36):
        a = 2 * math.pi * i / 36
        th = math.radians(122)
        p = Vector((math.sin(th) * math.cos(a), math.sin(th) * math.sin(a), math.cos(th))) * 1.005
        bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.022 if i % 2 else 0.014, matrix=Matrix.Translation(p))
    objs.append(obj("margin", bm, emit_mat("marg", "#a8f4ff", 5.0)))
    # motes inside
    bm = bmesh.new()
    bm2 = bmesh.new()
    for i in range(70):
        while True:
            p = Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-1, 1)))
            if p.length < 0.85:
                break
        rr = rnd.uniform(0.008, 0.028)
        bmesh.ops.create_icosphere(bm if rnd.random() < 0.6 else bm2, subdivisions=2, radius=rr, matrix=Matrix.Translation(p))
    objs.append(obj("motes", bm, emit_mat("mote1", "#9ff6ff", 6.0)))
    objs.append(obj("motes2", bm2, emit_mat("mote2", "#ffb0f0", 6.0)))
    # oral-arm ribbons + fine tentacles from the lower back
    rm = mat_ribbon("ribbon")
    bm = bmesh.new()
    us, vs = [], []
    trail = Vector((-1.0, 0.1, -0.35)).normalized() if action else Vector((-0.55, 0.15, -0.85)).normalized()
    ribbon_roots = [(-0.6, 0.35, -0.62), (-0.3, 0.5, -0.65), (-0.78, 0.15, -0.5), (0.0, 0.55, -0.7), (-0.45, -0.25, -0.62)]
    for k, rt in enumerate(ribbon_roots):
        r0 = Vector(rt).normalized() * 0.9
        L = rnd.uniform(1.4, 1.9) * (1.15 if action else 1.0)
        pts = []
        ph = rnd.uniform(0, 6)
        for i in range(60):
            t = i / 59
            wav = math.sin(t * 3.2 + ph) * 0.2 * t * (0.6 if action else 1.0)
            perp = trail.cross(Vector((0, 1, 0))).normalized()
            pts.append(r0 + trail * L * t + perp * wav + Vector(rt).normalized() * 0.25 * t * (1 - t))
        ribbon(bm, pts, rnd.uniform(0.14, 0.2), rnd.uniform(1.5, 3), 0.8, rnd, us, vs, nv=10)
    rob = obj("ribbons", bm, rm)
    add_attr(rob, "ru", us)
    add_attr(rob, "rv", vs)
    objs.append(rob)
    strands = []
    for k in range(16):
        a = rnd.uniform(0, 2 * math.pi)
        d0 = (Vector((-0.5, 0.2, -0.85)) + Vector((math.cos(a), 0.3 * math.sin(a), math.sin(a))) * 0.35).normalized()
        r0 = d0 * 0.95
        L = rnd.uniform(1.2, 2.2)
        ph = rnd.uniform(0, 6)
        pts = []
        for i in range(24):
            t = i / 23
            perp = trail.cross(Vector((0, 1, 0))).normalized()
            pts.append(r0 + trail * L * t + perp * math.sin(t * 5 + ph) * 0.1 * t + d0 * 0.2 * t)
        strands.append((pts, [0.011 * (1 - 0.85 * i / 23) for i in range(24)]))
    tm = new_mat("tentacle")
    nb = NB(tm)
    hi = nb.n("ShaderNodeHairInfo")
    col = nb.ramp(hi.outputs["Intercept"], [(0.0, hexcol("#b0f0ff")), (0.5, hexcol("#9a70ff")), (1.0, hexcol("#ff80d8"))])
    e = nb.emission(col, 1.6)
    tp = nb.n("ShaderNodeBsdfTransparent")
    nb.finish(mix_shader(nb, nb.math("MULTIPLY", hi.outputs["Intercept"], 0.7), e, tp.outputs[0]))
    objs.append(hair("tentacles", strands, tm))
    parent_all(objs, root)
    if action:
        root.rotation_euler = (0, math.radians(-14), 0)
    lights(rim=1.0, rim_col="#b8f0ff", rim2_col="#ffc0f0", fill_col="#6070c0")
    finish(NAME, pose, qual, glow=0.7)


if __name__ == "__main__":
    build(*args())
