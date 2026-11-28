"""Final game sprites for the chosen hero: Dandelion Puff (concept 2).

Contract: hero_0..hero_7.png 192x192 RGBA, body centred at (96,96), body radius exactly 56 px,
facing right; hero_dead.png 192x192 (burst of parachute seeds + motes, no body).
Frames form a seamless puff cycle over k=0..7 (phase 2*pi*k/8); frame 0 = rest pose
(the engine cycles hero_{phase % 8}, so 7 -> 0 -> 1 also loops cleanly).

usage: python hero_final.py [all|0..7|dead] [preview]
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
                    noise_tex, voronoi, coord, bump_node, eyes, lights, empty, parent_all, emit_mat, bezier)

SPR = "/home/user/Game2/game/assets/sprites"
SCR = "/tmp/claude-0/hero_final"
PX = 192
BODY_PX = 56
ORTHO = PX / BODY_PX        # world units across the frame (body radius R = 1)
NFR = 8
SEEDS = 150


# ===================================================================== scene
def scene(samples=160):
    s = L.scene("final", samples=samples)
    s.render.resolution_x = PX
    s.render.resolution_y = PX
    s.cycles.adaptive_threshold = 0.01
    cam = s.camera
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = ORTHO
    cam.location = (0, -30, 0)
    cam.data.clip_end = 100
    return s


# ===================================================================== materials
def mat_head():
    """Soft velvety seed-head: warm cream, fine fibrous fuzz in the sheen, a gentle inner glow,
    a faint phyllotactic dimpling only in the normal (no spikes)."""
    mat = new_mat("head")
    nb = NB(mat)
    oc = coord(nb, "Object")
    vo = voronoi(nb, 16, oc, "F1")
    dimple = nb.math("POWER", nb.math("MINIMUM", nb.math("MULTIPLY", vo.outputs["Distance"], 2.6), 1.0), 0.6)
    fz = noise_tex(nb, 90, 6, 0.75, oc)
    n1 = noise_tex(nb, 5, 4, 0.55, oc)
    lw = nb.n("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.45
    face = nb.math("SUBTRACT", 1.0, lw.outputs["Facing"])
    col = nb.ramp(face, [(0.0, hexcol("#5a4a34")), (0.55, hexcol("#a8946e")), (1.0, hexcol("#cdb88c"))])
    col = nb.mix_rgb(nb.math("MULTIPLY", nb.math("SUBTRACT", 1.0, dimple), 0.25), col, hexcol("#8a6c40"))
    col = nb.mix_rgb(nb.math("MULTIPLY", n1.outputs["Fac"], 0.25), col, hexcol("#e0cc9c"))
    col = nb.mix_rgb(nb.math("MULTIPLY", fz.outputs["Fac"], 0.2), col, hexcol("#f2e4c0"))
    glow = nb.math("POWER", face, 2.4)
    emc = nb.ramp(glow, [(0.0, hexcol("#2a1e10")), (0.6, hexcol("#b08840")), (1.0, hexcol("#f0c878"))])
    h = nb.math("ADD", nb.math("MULTIPLY", dimple, 0.6), nb.math("MULTIPLY", fz.outputs["Fac"], 0.4))
    nrm = bump_node(nb, h, 0.22, 0.01)
    p = nb.n("ShaderNodeBsdfPrincipled")
    nb.l(col, p.inputs["Base Color"])
    p.inputs["Roughness"].default_value = 0.75
    p.inputs["Specular IOR Level"].default_value = 0.3
    p.inputs["Subsurface Weight"].default_value = 0.6
    p.inputs["Subsurface Radius"].default_value = (0.8, 0.5, 0.25)
    p.inputs["Subsurface Scale"].default_value = 0.15
    p.inputs["Sheen Weight"].default_value = 1.0
    p.inputs["Sheen Roughness"].default_value = 0.45
    p.inputs["Sheen Tint"].default_value = hexcol("#f4e6c8")
    nb.l(nrm, p.inputs["Normal"])
    nb.l(emc, p.inputs["Emission Color"])
    nb.l(nb.math("ADD", nb.math("MULTIPLY", glow, 0.32), 0.02), p.inputs["Emission Strength"])
    nb.finish(p.outputs[0])
    return mat


def mat_fluff(name, root="#b8a888", tip="#e8dcc4", em=0.12, trans=0.4):
    mat = new_mat(name)
    nb = NB(mat)
    hi = nb.n("ShaderNodeHairInfo")
    t = hi.outputs["Intercept"]
    col = nb.ramp(t, [(0.0, hexcol(root)), (1.0, hexcol(tip))])
    d = principled(nb, col, 0.4, 0.4)  # NB: sheen+emission+transparent on curves segfaults Cycles
    sh = mix_shader(nb, trans, d, translucent(nb, hexcol("#f0e2c4")))
    sh = add_shader(nb, sh, nb.emission(nb.mix_rgb(hi.outputs["Random"], hexcol("#f4e2c0"), hexcol("#f0cc90")), em))
    tp = nb.n("ShaderNodeBsdfTransparent")
    sh = mix_shader(nb, nb.math("MULTIPLY", nb.math("POWER", t, 2.0), 0.5), sh, tp.outputs[0])
    nb.finish(sh)
    return mat


def mat_seed():
    mat = new_mat("achene")
    nb = NB(mat)
    n1 = noise_tex(nb, 60, 3, 0.5, coord(nb, "Object"))
    col = nb.ramp(n1.outputs["Fac"], [(0.3, hexcol("#5a4428")), (0.8, hexcol("#8a6c44"))])
    nb.finish(principled(nb, col, 0.55, 0.3, sheen=0.4, sheen_col=hexcol("#f0e0c0")))
    return mat


# ===================================================================== seeds
def fib_dirs(n):
    ga = math.pi * (3 - math.sqrt(5))
    for i in range(n):
        z = 1 - 2 * (i + 0.5) / n
        r = math.sqrt(1 - z * z)
        yield Vector((math.cos(ga * i) * r, math.sin(ga * i) * r, z))


def seed_params(rnd):
    eye_c = Vector((0.3, -0.85, 0.15)).normalized()
    out = []
    for d in fib_dirs(SEEDS):
        if d.dot(eye_c) > 0.55 or d.y < -0.82:
            continue
        d = (d + Vector((rnd.gauss(0, 0.05), rnd.gauss(0, 0.05), rnd.gauss(0, 0.05)))).normalized()
        front = max(0.0, -d.y)
        fil = []
        n = 26
        for k in range(n):
            fil.append((2 * math.pi * (k + rnd.random() * 0.4) / n, math.radians(rnd.uniform(58, 82)),
                        rnd.uniform(0.8, 1.1), rnd.random() < 0.45, Vector((rnd.gauss(0, .6), rnd.gauss(0, .6), rnd.gauss(0, .6)))))
        out.append(dict(d=d, stalk=rnd.uniform(0.27, 0.33) * (1 - 0.35 * front), fil=fil, ph=rnd.uniform(-0.3, 0.3)))
    return out


def parachute(base, d, stalk, sweep, fil, beaks, fils, ach_bm, fil_len=0.17, close=0.0, ach_r=0.018):
    d = d.normalized()
    side = d.cross(Vector((0, 0, 1)))
    if side.length < 1e-3:
        side = d.cross(Vector((1, 0, 0)))
    side.normalize()
    up = side.cross(d).normalized()
    a0 = base - d * 0.02
    a1 = base + d * 0.07
    if ach_bm is not None:
        q = d.to_track_quat("Z", "Y").to_matrix().to_4x4()
        bmesh.ops.create_uvsphere(ach_bm, u_segments=8, v_segments=6, radius=1.0,
                                  matrix=Matrix.Translation((a0 + a1) * 0.5) @ q @ Matrix.Diagonal((ach_r, ach_r, 0.05, 1)))
    tip = a1 + (d + sweep).normalized() * stalk
    mid = a1.lerp(tip, 0.5) + sweep * stalk * 0.15
    beaks.append((bezier(a1, a1.lerp(mid, 0.6), mid, tip, 6), [0.008 - 0.0035 * i / 6 for i in range(7)]))
    ax = (tip - mid).normalized()
    s2 = ax.cross(up)
    if s2.length < 1e-3:
        s2 = ax.cross(side)
    s2.normalize()
    u2 = s2.cross(ax).normalized()
    for a, open_, lf, barb, bd in fil:
        open_ = open_ * (1 - close)
        rd = s2 * math.cos(a) + u2 * math.sin(a)
        dirv = (ax * math.cos(open_) + rd * math.sin(open_)).normalized()
        Lf = fil_len * lf
        p0 = tip
        p3 = tip + dirv * Lf - ax * Lf * 0.12 + sweep * Lf * 0.5
        p1 = tip + dirv * Lf * 0.3 + ax * Lf * 0.08
        p2 = tip + dirv * Lf * 0.7 + ax * Lf * 0.02 + sweep * Lf * 0.15
        pts = bezier(p0, p1, p2, p3, 5)
        fils.append((pts, [0.0046, 0.0041, 0.0034, 0.0027, 0.0018, 0.0008]))
        if barb:
            q = bezier(p0, p1, p2, p3, 20)[11]
            bdir = (dirv + bd).normalized()
            fils.append(([q, q + bdir * Lf * 0.12], [0.0018, 0.0006]))


# ===================================================================== frames
def build_frame(k, out):
    scene()
    rnd = random.Random(21)
    params = seed_params(rnd)
    t = 2 * math.pi * k / NFR
    s = math.sin(t)                           # body squash/stretch (rest at k=0)
    sq = 0.05 * s
    S = Matrix.Diagonal((1 + sq * 0.6, 1 + sq * 0.6, 1 - sq))
    body = empty("body")
    objs = [L.sphere("head", mat_head())]
    look = (0.55, -0.82, 0.16)
    objs += eyes(look, lid_col="#2a1606", lid_rho=1.2, lid_k=0.72)
    parent_all(objs, body)
    body.scale = (1 + sq * 0.6, 1 + sq * 0.6, 1 - sq)
    beaks, fils = [], []
    ach = bmesh.new()
    for p in params:
        d = p["d"]
        # breathing ripple travels from the front to the back of the halo
        lag = 0.9 * (1 - d.x) + p["ph"]
        ph = t - lag
        breathe = 1.0 + (0.11 * math.sin(ph) if k else 0.0)
        push = (0.5 + 0.5 * math.sin(ph - 0.5)) if k else 0.0   # 0..1: filaments swept back
        sweep = Vector((-0.12, 0, 0.04)) + Vector((-0.55, 0, -0.08)) * push * (0.4 + 0.6 * max(0.0, d.x + 0.3))
        base = S @ (d * 0.985)
        parachute(base, d, p["stalk"] * breathe, sweep, p["fil"], beaks, fils, ach, close=0.25 * push)
    hair("pappus", fils, mat_fluff("pappus"))
    hair("beaks", beaks, mat_fluff("beak", "#8a7454", "#cfc0a0", em=0.05, trans=0.3))
    obj("achenes", ach, mat_seed())
    lights(rim=0.75, rim_col="#ffdcae", rim2_col="#c8c0f0", fill_col="#8890b8", key=0.8)
    raw = f"{SCR}/raw_{k}.png"
    L.render_raw(raw)
    L.glow_post(raw, out, strength=0.35, radius=0.03, threshold=0.62)


def build_dead(out):
    scene()
    rnd = random.Random(99)
    params = seed_params(random.Random(21))
    rnd.shuffle(params)
    beaks, fils = [], []
    ach = bmesh.new()
    for i, p in enumerate(params[:34]):
        d = p["d"]
        r = rnd.uniform(0.25, 1.15)
        base = d * r + Vector((rnd.gauss(0, 0.08), 0, rnd.gauss(0, 0.08) + 0.1))
        if base.length > 1.25:
            base *= 1.25 / base.length
        tumble = Vector((rnd.gauss(0, 0.6), rnd.gauss(0, 0.4), rnd.gauss(0, 0.6)))
        parachute(base, (d + tumble).normalized(), p["stalk"] * 0.9, Vector((-0.15, 0, 0.1)), p["fil"], beaks, fils, ach,
                  close=rnd.uniform(0.0, 0.3), ach_r=0.022)
    hair("pappus", fils, mat_fluff("pappus"))
    hair("beaks", beaks, mat_fluff("beak", "#8a7454", "#cfc0a0", em=0.05, trans=0.3))
    obj("achenes", ach, mat_seed())
    mb, mb2 = bmesh.new(), bmesh.new()
    for i in range(60):
        d = Vector((rnd.gauss(0, 1), rnd.gauss(0, 0.4), rnd.gauss(0, 1))).normalized()
        bmesh.ops.create_icosphere(mb if i % 3 else mb2, subdivisions=2, radius=rnd.uniform(0.012, 0.035),
                                   matrix=Matrix.Translation(d * rnd.uniform(0.05, 1.3)))
    obj("motes", mb, emit_mat("mote", "#f0cc88", 2.2))
    obj("motes2", mb2, emit_mat("mote2", "#e8dcc4", 1.6))
    lights(rim=0.75, rim_col="#ffdcae", rim2_col="#c8c0f0", fill_col="#8890b8", key=0.8)
    raw = f"{SCR}/raw_dead.png"
    L.render_raw(raw)
    L.glow_post(raw, out, strength=0.4, radius=0.03, threshold=0.6)


if __name__ == "__main__":
    which = sys.argv[1] if len(sys.argv) > 1 else "all"
    dest = SCR if (len(sys.argv) > 2 and sys.argv[2] == "preview") else SPR
    os.makedirs(SCR, exist_ok=True)
    ks = list(range(NFR)) if which == "all" else ([] if which == "dead" else [int(which)])
    for k in ks:
        build_frame(k, f"{dest}/hero_{k}.png")
    if which in ("all", "dead"):
        build_dead(f"{dest}/hero_dead.png")
