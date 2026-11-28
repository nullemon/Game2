"""Final game sprites: DARK Bubble Jelly (concept 5, "make it dark").

Smoked ink-indigo glass bell with a thin cool iridescent fresnel rim, a dim magenta heart and a few
faint motes inside, near-black translucent ribbon-tentacles with faint iridescent edges trailing
back-down; the signature white/amber eyes are the brightest thing.

Contract: hero_0..7.png 192x192 RGBA, bell centred at (96,96), bell radius exactly 56 px, facing
right; the 8 frames are one seamless jellyfish-pulse loop (frame 0 = rest, phase 2*pi*k/8);
hero_dead.png = the jelly popping into dark glass droplets + faint motes.

usage: python jelly_final.py [all|0..7|dead] [scratch]
"""
import math
import os
import random
import sys

import bpy
import bmesh
from mathutils import Vector, Matrix

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hc_lib as L  # noqa: E402
from hc_lib import (hexcol, NB, new_mat, obj, hair, principled, mix_shader, add_shader, translucent,  # noqa: E402
                    noise_tex, coord, bump_node, eyes, lights, empty, parent_all, emit_mat, add_attr)
from c5_jelly import ribbon  # noqa: E402

SPR = "/home/user/Game2/game/assets/sprites"
SCR = "/tmp/claude-0/jelly_final"
PX = 192
BODY_PX = 56
ORTHO = PX / BODY_PX          # world units across the frame (bell radius = 1)
LIMIT = ORTHO / 2 - 0.1       # keep everything this far inside the frame edge
NFR = 8


def scene(samples=192):
    s = L.scene("final", samples=samples)
    s.render.resolution_x = PX
    s.render.resolution_y = PX
    s.cycles.adaptive_threshold = 0.01
    s.cycles.film_transparent_glass = False     # the smoked bell is an opaque dark silhouette
    s.cycles.volume_bounces = 1
    s.world.node_tree.nodes["Background"].inputs[1].default_value = 0.0
    cam = s.camera
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = ORTHO
    cam.location = (0, -30, 0)
    return s


# ===================================================================== materials
def mat_bell(name="bell", rim=1.0):
    mat = new_mat(name)
    nb = NB(mat)
    oc = coord(nb, "Object")
    lw = nb.n("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.3
    fac = lw.outputs["Facing"]
    sep = nb.n("ShaderNodeSeparateXYZ")
    nb.l(oc, sep.inputs[0])
    n1 = noise_tex(nb, 2.5, 3, 0.5, oc)
    p = nb.n("ShaderNodeBsdfPrincipled")
    p.inputs["Base Color"].default_value = hexcol("#0e1622")
    p.inputs["Roughness"].default_value = 0.07
    p.inputs["IOR"].default_value = 1.3
    p.inputs["Transmission Weight"].default_value = 0.7
    p.inputs["Coat Weight"].default_value = 0.6
    p.inputs["Coat Roughness"].default_value = 0.03
    p.inputs["Specular IOR Level"].default_value = 0.6
    try:
        p.inputs["Thin Film Thickness"].default_value = 430.0
        p.inputs["Thin Film IOR"].default_value = 1.45
    except KeyError:
        pass
    nb.l(bump_node(nb, n1.outputs["Fac"], 0.05, 0.02), p.inputs["Normal"])
    # thin cool iridescent rim: hue drifts teal -> cyan -> violet around the silhouette
    hue = nb.math("ADD", nb.math("MULTIPLY", sep.outputs[2], 0.35), nb.math("MULTIPLY", n1.outputs["Fac"], 0.5))
    rc = nb.ramp(hue, [(0.0, hexcol("#7a5aff")), (0.35, hexcol("#3ab8e0")), (0.6, hexcol("#40e0c0")), (0.9, hexcol("#9a8aff"))])
    rimw = nb.ramp(fac, [(0.0, (0, 0, 0, 1)), (0.62, (0, 0, 0, 1)), (0.85, (0.45, 0.45, 0.45, 1)), (1.0, (2.2, 2.2, 2.2, 1))])
    sc = nb.n("ShaderNodeSeparateColor")
    nb.l(rimw, sc.inputs[0])
    e = nb.emission(rc, nb.math("MULTIPLY", sc.outputs[0], rim))
    # very faint deep-teal inner tint so the bell is not dead black
    e2 = nb.emission(hexcol("#12303e"), nb.math("ADD", 0.05, nb.math("MULTIPLY", n1.outputs["Fac"], 0.06)))
    nb.finish(add_shader(nb, add_shader(nb, p.outputs[0], e), e2))
    v = nb.n("ShaderNodeVolumePrincipled")
    v.inputs["Color"].default_value = hexcol("#101830")
    v.inputs["Density"].default_value = 0.3
    v.inputs["Absorption Color"].default_value = hexcol("#203858")
    nb.l(v.outputs[0], nb.out.inputs["Volume"])
    return mat


def mat_heart(k=2.6):
    mat = new_mat("heart")
    nb = NB(mat)
    lw = nb.n("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.5
    c = nb.ramp(lw.outputs["Facing"], [(0.0, hexcol("#c03aa8")), (0.6, hexcol("#6a1690")), (1.0, hexcol("#1a0640"))])
    st = nb.ramp(lw.outputs["Facing"], [(0.0, (k, k, k, 1)), (1.0, (0.0, 0.0, 0.0, 1))])
    sc = nb.n("ShaderNodeSeparateColor")
    nb.l(st, sc.inputs[0])
    e = nb.emission(c, sc.outputs[0])
    tp = nb.n("ShaderNodeBsdfTransparent")
    nb.finish(mix_shader(nb, lw.outputs["Facing"], e, tp.outputs[0]))
    return mat


def mat_ribbon():
    mat = new_mat("ribbon")
    nb = NB(mat)
    v = nb.n("ShaderNodeAttribute", attribute_name="rv").outputs["Fac"]
    u = nb.n("ShaderNodeAttribute", attribute_name="ru").outputs["Fac"]
    edge = nb.math("POWER", nb.math("ABSOLUTE", v), 3.0)
    irid = nb.ramp(nb.math("ADD", u, nb.math("MULTIPLY", v, 0.2)),
                   [(0.0, hexcol("#3ab8e0")), (0.45, hexcol("#7a5aff")), (0.8, hexcol("#c048b0")), (1.0, hexcol("#3a8ac0"))])
    g = nb.n("ShaderNodeBsdfPrincipled")
    g.inputs["Base Color"].default_value = hexcol("#0c1220")
    g.inputs["Roughness"].default_value = 0.12
    g.inputs["Transmission Weight"].default_value = 0.2
    g.inputs["Coat Weight"].default_value = 0.4
    sh = mix_shader(nb, 0.25, g.outputs[0], translucent(nb, hexcol("#0a0e18")))
    sh = add_shader(nb, sh, nb.emission(irid, nb.math("MULTIPLY", nb.math("ADD", nb.math("MULTIPLY", edge, 1.6), 0.06),
                                                      nb.math("MINIMUM", nb.math("MULTIPLY", u, 5.0), nb.math("SUBTRACT", 1.0, nb.math("MULTIPLY", u, 0.7))))))
    tp = nb.n("ShaderNodeBsdfTransparent")
    fade = nb.math("ADD", nb.math("MULTIPLY", nb.math("POWER", u, 1.6), 0.85), nb.math("MULTIPLY", nb.math("SUBTRACT", 1.0, edge), 0.12))
    nb.finish(mix_shader(nb, nb.math("MINIMUM", fade, 0.95), sh, tp.outputs[0]))
    return mat


def mat_thread():
    mat = new_mat("thread")
    nb = NB(mat)
    hi = nb.n("ShaderNodeHairInfo")
    t = hi.outputs["Intercept"]
    col = nb.ramp(t, [(0.0, hexcol("#3ab8e0")), (0.5, hexcol("#6a4ad8")), (1.0, hexcol("#a03a98"))])
    d = principled(nb, hexcol("#0a0e18"), 0.3, 0.5)
    sh = add_shader(nb, d, nb.emission(col, nb.math("MULTIPLY", nb.math("SUBTRACT", 1.0, t), 0.45)))
    tp = nb.n("ShaderNodeBsdfTransparent")
    nb.finish(mix_shader(nb, nb.math("MULTIPLY", nb.math("POWER", t, 1.3), 0.9), sh, tp.outputs[0]))
    return mat


# ===================================================================== geometry
def fit(pts, limit=LIMIT):
    """Scale a trailing path about its root so it stays inside the frame."""
    r0 = pts[0]
    worst = 1.0
    for p in pts:
        for c in (p.x, p.z):
            if abs(c) > limit:
                rc = r0.x if c is p.x else r0.z
                worst = min(worst, (math.copysign(limit, c) - rc) / (c - rc))
    if worst < 1.0:
        pts = [r0 + (p - r0) * worst for p in pts]
    return pts


def tentacles(objs, S, t, rnd):
    push = 0.5 + 0.5 * math.sin(t - 0.8)                  # 0 relaxed .. 1 streaming back
    relaxed = Vector((-0.5, 0.0, -0.87))
    pushed = Vector((-0.92, 0.0, -0.4))
    trail = relaxed.lerp(pushed, push).normalized()
    perp = trail.cross(Vector((0, 1, 0))).normalized()
    stretch = 1.0 + 0.07 * push
    amp = 0.13 * (1.15 - 0.5 * push)
    bm = bmesh.new()
    us, vs = [], []
    roots = [(-0.62, 0.3, -0.62), (-0.3, 0.45, -0.72), (-0.8, 0.1, -0.45), (0.02, 0.5, -0.78), (-0.48, -0.3, -0.64)]
    lens = [1.15, 1.05, 0.9, 0.95, 1.0]
    for k, rt in enumerate(roots):
        d = Vector(rt).normalized()
        r0 = S @ (d * 0.93)
        Lr = lens[k] * stretch
        ph = 1.3 * k
        pts = []
        for i in range(44):
            u = i / 43
            wav = math.sin(2 * math.pi * u * 1.1 - t + ph) * amp * u
            pts.append(r0 + trail * Lr * u + perp * wav + d * 0.18 * u * (1 - u))
        pts = fit(pts)
        ribbon(bm, pts, 0.17 + 0.04 * (k % 2), 1.0 + 0.3 * k, 0.45, rnd, us, vs, nv=8)
    rob = obj("ribbons", bm, mat_ribbon())
    add_attr(rob, "ru", us)
    add_attr(rob, "rv", vs)
    objs.append(rob)
    strands = []
    srnd = random.Random(5)
    for k in range(9):
        a = srnd.uniform(0, 2 * math.pi)
        d0 = (Vector((-0.45, 0.2, -0.87)) + Vector((math.cos(a), 0.3 * math.sin(a), math.sin(a))) * 0.35).normalized()
        r0 = S @ (d0 * 0.96)
        Lr = srnd.uniform(0.8, 1.15) * stretch
        ph = srnd.uniform(0, 6.28)
        pts = []
        for i in range(26):
            u = i / 25
            pts.append(r0 + trail * Lr * u + perp * math.sin(2 * math.pi * u * 1.3 - t + ph) * amp * 0.8 * u + d0 * 0.15 * u)
        pts = fit(pts)
        strands.append((pts, [0.014 * (1 - 0.8 * i / 25) for i in range(26)]))
    objs.append(hair("threads", strands, mat_thread()))


def interior(objs, rnd, dim=1.0):
    bm = bmesh.new()
    hc = Vector((-0.4, -0.25, 0.0))
    for k in range(4):
        a = math.pi / 4 + k * math.pi / 2
        c = hc + Vector((math.cos(a) * 0.19, 0.02 * k, math.sin(a) * 0.19))
        bmesh.ops.create_uvsphere(bm, u_segments=20, v_segments=12, radius=1.0,
                                  matrix=Matrix.Translation(c) @ Matrix.Rotation(a, 4, "Y") @ Matrix.Diagonal((0.17, 0.09, 0.11, 1)))
    bmesh.ops.create_icosphere(bm, subdivisions=3, radius=0.07, matrix=Matrix.Translation(hc))
    objs.append(obj("heart", bm, mat_heart()))
    m1, m2 = bmesh.new(), bmesh.new()
    for i in range(14):
        while True:
            p = Vector((rnd.uniform(-1, 1), rnd.uniform(-0.6, 0.6), rnd.uniform(-1, 1)))
            if p.length < 0.8 and not (p.x > 0.0 and p.z > -0.2):  # keep motes away from the eyes
                break
        bmesh.ops.create_icosphere(m1 if i % 3 else m2, subdivisions=2, radius=rnd.uniform(0.014, 0.03),
                                   matrix=Matrix.Translation(p))
    objs.append(obj("motes", m1, emit_mat("mote1", "#5ad8d0", 1.6 * dim)))
    objs.append(obj("motes2", m2, emit_mat("mote2", "#c070d0", 1.6 * dim)))


def rig_lights():
    ls = lights(key=0.6, rim=0.8, rim_col="#a8d8ff", rim2_col="#c8b0ff", fill=0, top=0.6)
    ls[0].data.specular_factor = 0.3
    ls[1].data.specular_factor = 0.6
    ls[2].data.specular_factor = 0.6
    ls[3].data.specular_factor = 0.2
    for l in ls:
        l.data.transmission_factor = 0.0   # no refracted light-disc inside the smoked bell


def post(raw, out):
    L.glow_post(raw, out, strength=0.3, radius=0.025, threshold=0.72)


def build_frame(k, out):
    scene()
    rnd = random.Random(8)
    t = 2 * math.pi * k / NFR
    p = math.sin(t)
    sx, sz = 1 - 0.06 * p, 1 + 0.035 * p         # contraction: narrower + a touch taller, centred
    S = Matrix.Diagonal((sx, sx, sz))
    bell = empty("bell_root")
    objs = [L.sphere("bell", mat_bell())]
    objs += eyes((0.5, -0.85, 0.1), lid=False, embed=0.3)
    for o in objs:
        if o.name.startswith(("eye", "hl")):
            o.visible_transmission = False   # no refracted ghost of the eye backs inside the bell
    interior(objs, rnd)
    parent_all(objs, bell)
    bell.scale = (sx, sx, sz)
    tents = []
    tentacles(tents, S, t, rnd)
    rig_lights()
    raw = f"{SCR}/raw_{k}.png"
    L.render_raw(raw)
    post(raw, out)


def build_dead(out):
    scene()
    rnd = random.Random(31)
    bm = bmesh.new()
    for i in range(46):
        d = Vector((rnd.gauss(0, 1), rnd.gauss(0, 0.35), rnd.gauss(0, 1))).normalized()
        r = rnd.uniform(0.35, 1.35)
        c = d * r
        s = rnd.uniform(0.035, 0.13) * (1.25 - 0.5 * r / 1.35)
        q = d.to_track_quat("Z", "Y").to_matrix().to_4x4()
        bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=10, radius=1.0,
                                  matrix=Matrix.Translation(c) @ q @ Matrix.Diagonal((s, s, s * rnd.uniform(1.1, 1.6), 1)))
    obj("droplets", bm, mat_bell("dropglass", rim=1.3))
    m1, m2 = bmesh.new(), bmesh.new()
    for i in range(40):
        d = Vector((rnd.gauss(0, 1), rnd.gauss(0, 0.4), rnd.gauss(0, 1))).normalized()
        bmesh.ops.create_icosphere(m1 if i % 3 else m2, subdivisions=2, radius=rnd.uniform(0.012, 0.03),
                                   matrix=Matrix.Translation(d * rnd.uniform(0.05, 1.3)))
    obj("motes", m1, emit_mat("mote1", "#5ad8d0", 2.0))
    obj("motes2", m2, emit_mat("mote2", "#c070d0", 2.0))
    # a faint dissipating heart glow at the centre
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=3, radius=0.11)
    hf = mat_heart(0.35)
    obj("heartfade", bm, hf)
    rig_lights()
    raw = f"{SCR}/raw_dead.png"
    L.render_raw(raw)
    post(raw, out)


if __name__ == "__main__":
    which = sys.argv[1] if len(sys.argv) > 1 else "all"
    dest = SCR if (len(sys.argv) > 2 and sys.argv[2] == "scratch") else SPR
    os.makedirs(SCR, exist_ok=True)
    ks = list(range(NFR)) if which == "all" else ([] if which == "dead" else [int(which)])
    for k in ks:
        build_frame(k, f"{dest}/hero_{k}.png")
    if which in ("all", "dead"):
        build_dead(f"{dest}/hero_dead.png")
