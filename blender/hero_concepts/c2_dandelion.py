"""Concept 2 - Dandelion Puff: a honey-gold seed-head body wrapped in a halo of dandelion
parachutes (achene + beak + pappus umbrella of fine filaments as real hair curves).
Flies by puffing: in the action pose the halo streams back and a few seeds break loose."""
import math
import random

import bpy
import bmesh
from mathutils import Vector, Matrix, noise

from hc_lib import *  # noqa

NAME = "2_dandelion_puff"
BARBS = True


def mat_head():
    mat = new_mat("head")
    nb = NB(mat)
    oc = coord(nb, "Object")
    vo = voronoi(nb, 14, oc, "F1")
    pit = nb.math("POWER", nb.math("MINIMUM", nb.math("MULTIPLY", vo.outputs["Distance"], 3.2), 1.0), 0.7)
    n1 = noise_tex(nb, 6, 4, 0.55, oc)
    lw = nb.n("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.45
    face = nb.math("SUBTRACT", 1.0, lw.outputs["Facing"])
    col = nb.ramp(face, [(0.0, hexcol("#6a5a40")), (0.55, hexcol("#c8b48a")), (1.0, hexcol("#efe2c0"))])
    col = nb.mix_rgb(nb.math("MULTIPLY", nb.math("SUBTRACT", 1.0, pit), 0.25), col, hexcol("#8a6a3a"))
    col = nb.mix_rgb(nb.math("MULTIPLY", n1.outputs["Fac"], 0.3), col, hexcol("#f0d090"))
    glow = nb.math("POWER", face, 2.2)
    emc = nb.ramp(glow, [(0.0, hexcol("#3a2a14")), (0.6, hexcol("#c89848")), (1.0, hexcol("#ffe0a0"))])
    emc = nb.mix_rgb(nb.math("MULTIPLY", nb.math("SUBTRACT", 1.0, pit), 0.8), emc, hexcol("#2a1406"))
    nrm = bump_node(nb, pit, 0.6, 0.02)
    p = nb.n("ShaderNodeBsdfPrincipled")
    nb.l(col, p.inputs["Base Color"])
    p.inputs["Roughness"].default_value = 0.6
    p.inputs["Subsurface Weight"].default_value = 0.6
    p.inputs["Subsurface Radius"].default_value = (0.8, 0.5, 0.25)
    p.inputs["Subsurface Scale"].default_value = 0.15
    p.inputs["Sheen Weight"].default_value = 0.8
    p.inputs["Sheen Roughness"].default_value = 0.35
    p.inputs["Sheen Tint"].default_value = hexcol("#fff2d8")
    nb.l(nrm, p.inputs["Normal"])
    nb.l(emc, p.inputs["Emission Color"])
    nb.l(nb.math("ADD", nb.math("MULTIPLY", glow, 0.45), 0.03), p.inputs["Emission Strength"])
    nb.finish(p.outputs[0])
    return mat


def mat_fluff(name, root="#d8c8a8", tip="#fffaf0", em=0.35, trans=0.45):
    mat = new_mat(name)
    nb = NB(mat)
    hi = nb.n("ShaderNodeHairInfo")
    t = hi.outputs["Intercept"]
    col = nb.ramp(t, [(0.0, hexcol(root)), (1.0, hexcol(tip))])
    d = principled(nb, col, 0.35, 0.5)  # NB: sheen+emission+transparent on curves segfaults Cycles
    tr = translucent(nb, hexcol("#fff4dc"))
    sh = mix_shader(nb, trans, d, tr)
    e = nb.emission(nb.mix_rgb(hi.outputs["Random"], hexcol("#fff0d0"), hexcol("#ffe0a8")), em)
    sh = add_shader(nb, sh, e)
    tp = nb.n("ShaderNodeBsdfTransparent")
    sh = mix_shader(nb, nb.math("MULTIPLY", nb.math("POWER", t, 2.0), 0.55), sh, tp.outputs[0])
    nb.finish(sh)
    return mat


def mat_achene():
    mat = new_mat("achene")
    nb = NB(mat)
    oc = coord(nb, "Object")
    n1 = noise_tex(nb, 60, 3, 0.5, oc)
    col = nb.ramp(n1.outputs["Fac"], [(0.3, hexcol("#6a4a24")), (0.8, hexcol("#b08850"))])
    nb.finish(principled(nb, col, 0.5, 0.4, bump_node(nb, n1.outputs["Fac"], 0.3, 0.005), sheen=0.3))
    return mat


def fib_dirs(n):
    ga = math.pi * (3 - math.sqrt(5))
    for i in range(n):
        z = 1 - 2 * (i + 0.5) / n
        r = math.sqrt(1 - z * z)
        yield Vector((math.cos(ga * i) * r, math.sin(ga * i) * r, z))


def parachute(base, d, rnd, stalk, sweep, fil_n=30, fil_len=0.26, beak_strands=None, fil_strands=None,
              ach_bm=None, ach=True):
    """One seed: achene at base along d, beak stalk, pappus umbrella."""
    d = d.normalized()
    side = d.cross(Vector((0, 0, 1)))
    if side.length < 1e-3:
        side = d.cross(Vector((1, 0, 0)))
    side.normalize()
    up = side.cross(d).normalized()
    a0 = base + d * 0.02
    a1 = base + d * 0.15
    if ach and ach_bm is not None:
        q = d.to_track_quat("Z", "Y").to_matrix().to_4x4()
        bmesh.ops.create_uvsphere(ach_bm, u_segments=10, v_segments=8, radius=1.0,
                                  matrix=Matrix.Translation((a0 + a1) * 0.5) @ q @ Matrix.Diagonal((0.022, 0.022, 0.075, 1)))
    # beak: gently curved, swept by `sweep`
    tip = a1 + (d + sweep).normalized() * stalk
    mid = a1.lerp(tip, 0.5) + sweep * stalk * 0.15
    pts = bezier(a1, a1.lerp(mid, 0.6), mid, tip, 6)
    beak_strands.append((pts, [0.0055 - 0.0025 * i / 6 for i in range(7)]))
    # pappus umbrella: filaments fan out at ~65-80 deg from the beak axis, tips drooping back a bit
    ax = (tip - mid).normalized()
    s2 = ax.cross(up)
    if s2.length < 1e-3:
        s2 = ax.cross(side)
    s2.normalize()
    u2 = s2.cross(ax).normalized()
    for k in range(fil_n):
        a = 2 * math.pi * (k + rnd.random() * 0.4) / fil_n
        open_ = math.radians(rnd.uniform(58, 82))
        rd = (s2 * math.cos(a) + u2 * math.sin(a))
        dirv = (ax * math.cos(open_) + rd * math.sin(open_)).normalized()
        L = fil_len * rnd.uniform(0.8, 1.1)
        p0 = tip
        p3 = tip + dirv * L - ax * L * 0.12 + sweep * L * 0.4
        p1 = tip + dirv * L * 0.3 + ax * L * 0.08
        p2 = tip + dirv * L * 0.7 + ax * L * 0.02
        pts = bezier(p0, p1, p2, p3, 5)
        fil_strands.append((pts, [0.0024, 0.0021, 0.0017, 0.0013, 0.0009, 0.0004]))
        # tiny barbs on some filaments (the pappus is plumose)
        if BARBS and rnd.random() < 0.5:
            for b in (0.45, 0.75):
                q = bezier(p0, p1, p2, p3, 20)[int(b * 20)]
                bd = (dirv + Vector((rnd.gauss(0, 0.6), rnd.gauss(0, 0.6), rnd.gauss(0, 0.6)))).normalized()
                fil_strands.append(([q, q + bd * L * 0.12], [0.0009, 0.0003]))
    return tip


def build(pose, qual):
    scene(qual)
    action = pose == "action"
    rnd = random.Random(21)
    objs = [sphere("head", mat_head())]
    look = (0.62, -0.72, 0.32) if action else (0.5, -0.85, 0.1)
    objs += eyes(look, lid_col="#2a1606", lid_rho=1.2, lid_k=0.72)
    beaks, fils = [], []
    ach = bmesh.new()
    sweep_dir = Vector((-1.0, 0.0, -0.15)) if action else Vector((-0.12, 0.0, 0.05))
    eye_c = Vector((0.3, -0.85, 0.15)).normalized()
    for d in fib_dirs(150):
        # keep the face clear: skip seeds whose root is near the eyes or the lower front face
        if d.dot(eye_c) > 0.55:
            continue
        if d.y < -0.82:
            continue
        d = (d + Vector((rnd.gauss(0, 0.05), rnd.gauss(0, 0.05), rnd.gauss(0, 0.05)))).normalized()
        frontness = max(0.0, -d.y)
        stalk = rnd.uniform(0.42, 0.58) * (1 - 0.4 * frontness)
        sw = sweep_dir * (0.55 + 0.45 * max(0.0, d.x)) if action else sweep_dir
        parachute(d * R * 0.97, d, rnd, stalk, sw, beak_strands=beaks, fil_strands=fils, ach_bm=ach)
    fm = mat_fluff("pappus")
    bm_ = mat_fluff("beak", "#b09060", "#f0e4c8", em=0.15, trans=0.3)
    objs.append(hair("pappus", fils, fm))
    objs.append(hair("beaks", beaks, bm_))
    objs.append(obj("achenes", ach, mat_achene()))
    # phyllotactic seed-sockets: tiny golden domes in a Fibonacci spiral over the receptacle
    sk = bmesh.new()
    for d in fib_dirs(900):
        if d.dot(eye_c) > 0.8:
            continue
        q = d.to_track_quat("Z", "Y").to_matrix().to_4x4()
        bmesh.ops.create_uvsphere(sk, u_segments=8, v_segments=5, radius=1.0,
                                  matrix=Matrix.Translation(d * 0.985) @ q @ Matrix.Diagonal((0.034, 0.034, 0.03, 1)))
    sock_m = new_mat("sock")
    nb = NB(sock_m)
    lw = nb.n("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.45
    face = nb.math("SUBTRACT", 1.0, lw.outputs["Facing"])
    nb.finish(principled(nb, hexcol("#b08848"), 0.45, 0.5, sss=0.4, sheen=0.5, sheen_col=hexcol("#fff0d0"),
                         emis=hexcol("#ffc060"), emis_str=nb.math("MULTIPLY", nb.math("POWER", face, 2.5), 0.5)))
    objs.append(obj("sockets", sk, sock_m))
    if action:
        # loose seeds drifting behind
        lb, lf = [], []
        lach = bmesh.new()
        for i in range(9):
            base = Vector((rnd.uniform(-2.4, -1.2), rnd.uniform(-0.3, 0.6), rnd.uniform(-1.2, 1.4)))
            d = Vector((rnd.gauss(0, 0.3), rnd.gauss(0, 0.2), 1.0)).normalized()
            parachute(base, d, rnd, rnd.uniform(0.3, 0.42), Vector((-0.3, 0, 0)), fil_n=24, fil_len=0.2,
                      beak_strands=lb, fil_strands=lf, ach_bm=lach)
        hair("loose_p", lf, fm)
        hair("loose_b", lb, bm_)
        obj("loose_a", lach, mat_achene())
        root = empty("root")
        parent_all(objs, root)
        root.rotation_euler = (0, math.radians(-10), 0)
    lights(rim=1.0, rim_col="#ffe2b8", rim2_col="#d8c8ff", fill_col="#a0a8c8")
    finish(NAME, pose, qual, glow=0.6)


if __name__ == "__main__":
    build(*args())
