"""Stormreach (biome `storm`) - parallax background layers rendered with Cycles.

    /tmp/claude-0/bvenv/bin/python blender/levels/storm.py                    # everything, final quality
    /tmp/claude-0/bvenv/bin/python blender/levels/storm.py far mid --pct 50 --samples 16   # previews
    /tmp/claude-0/bvenv/bin/python blender/levels/storm.py comp               # review composites only

A high windswept clifftop at storm twilight. Cold grey-blue palette with a single
pale break of light low on the horizon (centre-right). Wind and rain run toward +X.

Layers (blender/ART_SPEC.md):
    sky   1920x1080 opaque   storm deck with silver edges, the horizon break, lightning glowing inside the
                             clouds, rain curtains, a strip of sea
    far   3840x1080 RGBA     headlands and sea stacks in rain haze over a grey sea
    mid   6400x1080 RGBA     clifftop: ruined lighthouse with a dying ember (~45%), collapsed bridge over a
                             chasm (~75%), wind-bent pines, combed grass, ruined wall
    near  10240x1080 RGBA    dark framing: rocks, krummholz pines, torn banners on poles, grass
    front 2560x420  RGBA     near-black wind-combed grass and stones with a cold rim
Renders go to /tmp/claude-0/storm, WebP exports to game/assets/{bg,fg}.
"""
import argparse
import math
import os
import random
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

import bpy  # noqa: E402
import bmesh  # noqa: E402
from mathutils import Vector, Matrix, noise  # noqa: E402

from common import NB, hexcol, new_mat  # noqa: E402
from mire_kit import (setup, Cam, world_sky, sun, point, spot, wrap_duplicates, Bag, stone_mat, bark_mat,  # noqa: E402
                      leaf_mat, matte_mat, glow_mat, fog_volume, water_plane, islet, tube, card, rand_dir)
import mire_kit as K  # noqa: E402
import mire_arch as A  # noqa: E402
import storm_kit as S  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(HERE))
BG = os.path.join(ROOT, "game", "assets", "bg")
FG = os.path.join(ROOT, "game", "assets", "fg")
SCR = "/tmp/claude-0/storm"
REVIEW = "/tmp/claude-0/review"
SIZES = dict(sky=(1920, 1080), far=(3840, 1080), mid=(6400, 1080), near=(10240, 1080), front=(2560, 420))
K.SCRATCH = SCR

PALE = "#d9e3e6"                 # the horizon break
COLD = (0.80, 0.88, 0.95)        # lightning glow
EMBER = (1.0, 0.66, 0.42)        # the lighthouse's dying fire
# key light: low pale break behind the scene, centre-right -> travels toward camera, a little down/left
KEY_DIR = (-0.32, -0.9, -0.22)
FILL_DIR = (0.2, 0.6, -0.75)


def periodic_profile(width, terms, seed):
    rnd = random.Random(seed)
    comps = [(k, a, rnd.uniform(0, 2 * math.pi)) for k, a in terms]
    return lambda x: sum(a * math.sin(2 * math.pi * k * x / width + ph) for k, a, ph in comps)


def pnoise(x, y, W, scale, z=0.0, octaves=4):
    th = 2 * math.pi * x / W
    R = W / (2 * math.pi)
    return noise.fractal(Vector((R * math.cos(th) * scale, R * math.sin(th) * scale, y * scale + z)), 0.6, 2.0, octaves)


def heightfield(bag, key, x0, x1, y0, y1, nx, ny, fn):
    b = bag.begin(key)
    rows = []
    for j in range(ny + 1):
        y = y0 + (y1 - y0) * j / ny
        rows.append([b.verts.new((x0 + (x1 - x0) * i / nx, y, fn(x0 + (x1 - x0) * i / nx, y))) for i in range(nx + 1)])
    for j in range(ny):
        for i in range(nx):
            b.faces.new((rows[j][i], rows[j][i + 1], rows[j + 1][i + 1], rows[j + 1][i]))
    bag.end(key, 0.5)


def smooth_gap(x, a, b, w, W=None):
    """1 inside the interval (a, b), 0 outside, soft edges of width w (wraps if W)."""
    def sig(v):
        v = max(-60.0, min(60.0, v))
        return 1 / (1 + math.exp(-v))

    def g(xx):
        return sig((xx - a) / w) * sig((b - xx) / w)
    if W is None:
        return g(x)
    return max(g(x), g(x - W), g(x + W))


def mats_all():
    return dict(
        rock=stone_mat("rock", base="#4b5357", dark="#121619", moss="#36432f", moss_amt=0.35, course=3.0, brick_w=3.0,
                       mortar=0.0, bump=1.0, wet_z=0.4),
        far_rock=stone_mat("far_rock", base="#3e464b", dark="#151a1e", moss="#2c3529", moss_amt=0.15, course=3.0,
                           brick_w=3.0, mortar=0.0, bump=0.6),
        ground=stone_mat("ground", base="#3d4440", dark="#101312", moss="#3b4632", moss_amt=0.8, course=5.0,
                         brick_w=5.0, mortar=0.0, bump=1.0),
        stone=stone_mat("stone", base="#596164", dark="#1b2023", moss="#33402e", moss_amt=0.35, course=0.18,
                        brick_w=0.42),
        stone2=stone_mat("stone2", base="#525a5d", dark="#181d20", moss="#33402e", moss_amt=0.45, course=0.22,
                         brick_w=0.5),
        far_stone=stone_mat("far_stone", base="#3f474b", dark="#171c1f", moss="#2a3328", moss_amt=0.2),
        roof=stone_mat("roof", base="#363c40", dark="#111416", course=0.07, brick_w=0.12, moss_amt=0.2, mortar=0.08),
        bark=bark_mat("bark", base="#2b2927", dark="#0d0c0b", moss="#2f3a2b", moss_amt=0.35),
        needles=leaf_mat("needles", "#17211c", "#26332a", trans="#465c4b", trans_amt=0.22, rough=0.6, spec=0.3),
        grass=leaf_mat("grass", "#30362f", "#454d42", trans="#717a66", trans_amt=0.32, rough=0.7, spec=0.35),
        cloth=leaf_mat("cloth", "#26282a", "#34363a", trans="#6d6c6a", trans_amt=0.4, rough=0.9, spec=0.1),
        cloth2=leaf_mat("cloth2", "#241a1a", "#2f2222", trans="#5a3a36", trans_amt=0.35, rough=0.9, spec=0.1),
        grass_dark=leaf_mat("grass_dark", "#1d211b", "#2b3127", trans="#4f5840", trans_amt=0.3, rough=0.7, spec=0.3),
        iron=matte_mat("iron", "#0b0b0c", rough=0.55),
        void=matte_mat("void", "#020203", rough=1.0),
        ember=glow_mat("ember", col="#ff9f66", strength=10, core="#ffd2a8"),
    )


# ============================================================================ SKY
def build_sky(o):
    Wd, H = 19.2, 10.8
    sc = setup(1920, 1080, samples=o.samples or 24, pct=o.pct, transparent=False, threads=o.threads)
    sc.cycles.use_denoising = False
    w = bpy.context.scene.world
    w.use_nodes = True
    bgn = w.node_tree.nodes.get("Background")
    if bgn:
        bgn.inputs[1].default_value = 0.0
    cam = Cam(0)
    cam.make(Wd / 2, Wd)
    bx, bz = 0.62 * Wd, 0.205 * H                # the break in the clouds, low on the horizon
    hz = 0.125 * H                               # sea horizon
    bm = bmesh.new()
    for v in ((-2, 0, -2), (Wd + 2, 0, -2), (Wd + 2, 0, H + 2), (-2, 0, H + 2)):
        bm.verts.new(v)
    bm.faces.new(bm.verts)
    me = bpy.data.meshes.new("backdrop")
    bm.to_mesh(me)
    bm.free()
    bd = bpy.data.objects.new("backdrop", me)
    bd.location.y = 30
    bpy.context.scene.collection.objects.link(bd)
    mat = new_mat("skybd")
    nb = NB(mat)
    tc = nb.n("ShaderNodeTexCoord")
    sep = nb.n("ShaderNodeSeparateXYZ")
    nb.l(tc.outputs["Object"], sep.inputs[0])
    X, Z = sep.outputs[0], sep.outputs[2]
    t = nb.math("DIVIDE", Z, H)
    grad = nb.ramp(t, [(0.0, hexcol("#2c363c")), (0.11, hexcol("#56636a")), (0.135, hexcol("#7f8d93")),
                       (0.2, hexcol("#56646c")), (0.4, hexcol("#26313a")), (0.7, hexcol("#10161d")),
                       (1.0, hexcol("#05080c"))])
    dx = nb.math("SUBTRACT", X, bx)
    dz = nb.math("SUBTRACT", Z, bz)
    # elliptical break glow (wide, shallow), plus a tight pale core
    e = nb.math("ADD", nb.math("POWER", nb.math("DIVIDE", dx, 6.5), 2.0), nb.math("POWER", nb.math("DIVIDE", dz, 1.1), 2.0))
    glow = nb.math("DIVIDE", 1.0, nb.math("ADD", 1.0, nb.math("MULTIPLY", e, 1.6)))
    core = nb.math("DIVIDE", 1.0, nb.math("ADD", 1.0, nb.math("MULTIPLY", e, 9.0)))
    col = nb.mix_rgb(nb.math("MULTIPLY", glow, 0.75), grad, hexcol("#a7b7bd"), blend="ADD")
    col = nb.mix_rgb(nb.math("MULTIPLY", core, 1.0), col, hexcol(PALE), blend="ADD")
    # wide soft proximity to the break (how strongly cloud edges catch its light)
    d = nb.math("SQRT", nb.math("ADD", nb.math("MULTIPLY", dx, dx), nb.math("MULTIPLY", nb.math("MULTIPLY", dz, 2.0),
                                                                                    nb.math("MULTIPLY", dz, 2.0))))
    prox = nb.math("DIVIDE", 1.0, nb.math("ADD", 1.0, nb.math("POWER", nb.math("MULTIPLY", d, 0.22), 2.0)))
    near_b = nb.math("DIVIDE", 1.0, nb.math("ADD", 1.0, nb.math("POWER", nb.math("MULTIPLY", d, 0.6), 2.0)))
    # ---- painted, lit cloud fields
    pos = nb.n("ShaderNodeCombineXYZ")
    nb.l(X, pos.inputs[0])
    nb.l(Z, pos.inputs[2])
    tgt = nb.n("ShaderNodeCombineXYZ")
    tgt.inputs[0].default_value = bx
    tgt.inputs[2].default_value = bz
    tob = nb.n("ShaderNodeVectorMath", operation="SUBTRACT")
    nb.l(tgt.outputs[0], tob.inputs[0])
    nb.l(pos.outputs[0], tob.inputs[1])
    tobn = nb.n("ShaderNodeVectorMath", operation="NORMALIZE")
    nb.l(tob.outputs[0], tobn.inputs[0])

    def dens(offset, scale, stretch, seed, warp=0.7, detail=9.0, shear=0.0):
        q = pos.outputs[0]
        if offset:
            sc_ = nb.n("ShaderNodeVectorMath", operation="SCALE")
            nb.l(tobn.outputs[0], sc_.inputs[0])
            sc_.inputs["Scale"].default_value = offset
            ad = nb.n("ShaderNodeVectorMath", operation="ADD")
            nb.l(q, ad.inputs[0])
            nb.l(sc_.outputs[0], ad.inputs[1])
            q = ad.outputs[0]
        if shear:
            # wind shear: clouds smeared toward +x with height
            sp = nb.n("ShaderNodeSeparateXYZ")
            nb.l(q, sp.inputs[0])
            cq = nb.n("ShaderNodeCombineXYZ")
            nb.l(nb.math("SUBTRACT", sp.outputs[0], nb.math("MULTIPLY", sp.outputs[2], shear)), cq.inputs[0])
            nb.l(sp.outputs[1], cq.inputs[1])
            nb.l(sp.outputs[2], cq.inputs[2])
            q = cq.outputs[0]
        st = nb.n("ShaderNodeVectorMath", operation="MULTIPLY")
        nb.l(q, st.inputs[0])
        st.inputs[1].default_value = (1.0 / stretch, 1.0, 1.0)
        wn = nb.n("ShaderNodeTexNoise")
        wn.noise_dimensions = "4D"
        wn.inputs["W"].default_value = seed + 10
        wn.inputs["Scale"].default_value = scale * 0.7
        wn.inputs["Detail"].default_value = 3
        nb.l(st.outputs[0], wn.inputs["Vector"])
        wsc = nb.n("ShaderNodeVectorMath", operation="SCALE")
        nb.l(wn.outputs["Color"], wsc.inputs[0])
        wsc.inputs["Scale"].default_value = warp
        wad = nb.n("ShaderNodeVectorMath", operation="ADD")
        nb.l(st.outputs[0], wad.inputs[0])
        nb.l(wsc.outputs[0], wad.inputs[1])
        n = nb.n("ShaderNodeTexNoise")
        n.noise_dimensions = "4D"
        n.inputs["W"].default_value = seed
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = 0.64
        nb.l(wad.outputs[0], n.inputs["Vector"])
        return n.outputs["Fac"]

    def layer(col_in, scale, stretch, seed, th, band, body, body_hi, rim_gain, alpha=1.0, warp=0.7, shear=0.0,
              open_break=0.12):
        D = dens(0, scale, stretch, seed, warp, shear=shear)
        D2 = dens(0.25 / scale, scale, stretch, seed, warp, shear=shear)
        th_ = nb.math("ADD", th, nb.math("MULTIPLY", near_b, open_break))   # thinning around the break
        cov = nb.n("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP")
        nb.l(D, cov.inputs["Value"])
        nb.l(th_, cov.inputs["From Min"])
        nb.l(nb.math("ADD", th_, 0.1), cov.inputs["From Max"])
        thick = nb.n("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP")
        nb.l(D, thick.inputs["Value"])
        nb.l(th_, thick.inputs["From Min"])
        nb.l(nb.math("ADD", th_, 0.32), thick.inputs["From Max"])
        edge = nb.math("POWER", nb.math("SUBTRACT", 1.0, thick.outputs[0]), 2.4)
        facing = nb.math("MULTIPLY", nb.math("SUBTRACT", D, D2), 9.0, clamp=True)
        lit = nb.math("MULTIPLY", nb.math("ADD", nb.math("MULTIPLY", edge, 0.75), nb.math("MULTIPLY", facing, 0.8)),
                      nb.math("ADD", 0.015, nb.math("POWER", prox, 2.6)))
        lit = nb.math("MULTIPLY", lit, rim_gain)
        bcol = nb.mix_rgb(nb.math("MULTIPLY", prox, 0.9), hexcol(body), hexcol(body_hi))
        ccol = nb.mix_rgb(nb.math("MINIMUM", lit, 1.0), bcol, hexcol("#c9d5da"))
        ccol = nb.mix_rgb(nb.math("MULTIPLY", nb.math("MAXIMUM", nb.math("SUBTRACT", lit, 1.0), 0.0), 0.45), ccol,
                          hexcol("#eef3f4"), blend="ADD")
        bm_ = nb.ramp(t, band)
        bsep = nb.n("ShaderNodeSeparateColor")
        nb.l(bm_, bsep.inputs[0])
        a = nb.math("MULTIPLY", nb.math("MULTIPLY", cov.outputs[0], bsep.outputs[0]), alpha)
        return nb.mix_rgb(a, col_in, ccol), cov.outputs[0]

    k0, k1 = (0, 0, 0, 1), (1, 1, 1, 1)
    # low ragged scud along the horizon (dark against the break)
    col, _ = layer(col, 1.25, 5.0, 3.3, 0.5, [(0.12, k0), (0.17, k1), (0.3, k1), (0.38, k0)],
                   "#1a2229", "#3b4850", 0.55, 0.95, shear=0.0, open_break=0.06)
    # the main storm deck: heavy, sheared downwind, opening only a little over the break
    col, deck = layer(col, 0.34, 3.2, 7.9, 0.38, [(0.24, k0), (0.36, k1), (1.0, k1)],
                      "#080c10", "#222c34", 1.25, 1.0, warp=1.0, shear=0.22, open_break=0.2)
    # torn mid-level wisps racing across (silver edged)
    col, _ = layer(col, 1.6, 7.5, 12.2, 0.56, [(0.3, k0), (0.42, k1), (0.75, k1), (0.88, k0)],
                   "#121a21", "#3a4750", 1.4, 0.8, warp=0.55, shear=0.4)
    # ---- lightning glowing inside the deck (soft, no bolts): two cells
    for (lx, lz, r, k) in ((0.2 * Wd, 0.72 * H, 2.2, 0.5), (0.9 * Wd, 0.58 * H, 1.5, 0.35)):
        ldx = nb.math("SUBTRACT", X, lx)
        ldz = nb.math("SUBTRACT", Z, lz)
        ld = nb.math("SQRT", nb.math("ADD", nb.math("MULTIPLY", ldx, ldx), nb.math("MULTIPLY", ldz, ldz)))
        lg = nb.math("DIVIDE", 1.0, nb.math("ADD", 1.0, nb.math("POWER", nb.math("DIVIDE", ld, r), 3.0)))
        # brightest where the cloud is thick (light diffusing inside it), with turbulent mottling
        mn = nb.n("ShaderNodeTexNoise")
        mn.inputs["Scale"].default_value = 1.1
        mn.inputs["Detail"].default_value = 6
        nb.l(pos.outputs[0], mn.inputs["Vector"])
        mot = nb.math("POWER", mn.outputs["Fac"], 1.2)
        amt = nb.math("MULTIPLY", nb.math("MULTIPLY", nb.math("MULTIPLY", lg, deck), mot), k * 2.2)
        col = nb.mix_rgb(nb.math("MINIMUM", amt, 1.0), col, (0.42, 0.5, 0.66, 1.0), blend="ADD")
    # ---- rain: fine slanting streaks + broad curtains hanging from the deck
    slant = 0.32
    u = nb.math("ADD", X, nb.math("MULTIPLY", Z, slant))
    rv = nb.n("ShaderNodeCombineXYZ")
    nb.l(nb.math("MULTIPLY", u, 16.0), rv.inputs[0])
    nb.l(nb.math("MULTIPLY", Z, 0.9), rv.inputs[1])
    rn = nb.n("ShaderNodeTexNoise")
    rn.inputs["Scale"].default_value = 1.0
    rn.inputs["Detail"].default_value = 2
    nb.l(rv.outputs[0], rn.inputs["Vector"])
    streak = nb.n("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP")
    nb.l(rn.outputs["Fac"], streak.inputs["Value"])
    streak.inputs["From Min"].default_value = 0.64
    streak.inputs["From Max"].default_value = 0.78
    cv = nb.n("ShaderNodeCombineXYZ")
    nb.l(nb.math("MULTIPLY", u, 0.35), cv.inputs[0])
    nb.l(nb.math("MULTIPLY", Z, 0.02), cv.inputs[1])
    cn = nb.n("ShaderNodeTexNoise")
    cn.inputs["Scale"].default_value = 1.0
    cn.inputs["Detail"].default_value = 3
    nb.l(cv.outputs[0], cn.inputs["Vector"])
    curtain = nb.n("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP")
    nb.l(cn.outputs["Fac"], curtain.inputs["Value"])
    curtain.inputs["From Min"].default_value = 0.45
    curtain.inputs["From Max"].default_value = 0.62
    cband = nb.ramp(t, [(0.1, k0), (0.16, k1), (0.42, k1), (0.62, k0)])
    cbs = nb.n("ShaderNodeSeparateColor")
    nb.l(cband, cbs.inputs[0])
    cmask = nb.math("MULTIPLY", curtain.outputs[0], cbs.outputs[0])
    # curtains veil (grey, slightly lighter where they cross the break) + streak sparkle
    veil = nb.mix_rgb(nb.math("MULTIPLY", prox, 1.2), hexcol("#252e35"), hexcol("#8e9ea4"))
    col = nb.mix_rgb(nb.math("MULTIPLY", cmask, 0.55), col, veil)
    col = nb.mix_rgb(nb.math("MULTIPLY", nb.math("MULTIPLY", streak.outputs[0], nb.math("ADD", 0.1, cmask)), 0.06), col,
                     hexcol("#c8d4d9"), blend="ADD")
    # ---- sea below the horizon: dark, with the break's light laid on it in a broken path
    sea_t = nb.math("DIVIDE", Z, hz)
    sea = nb.ramp(sea_t, [(0.0, hexcol("#0c1216")), (0.85, hexcol("#25313a")), (1.0, hexcol("#3d4b53"))])
    wv = nb.n("ShaderNodeCombineXYZ")
    nb.l(nb.math("MULTIPLY", X, 0.12), wv.inputs[0])
    nb.l(nb.math("MULTIPLY", nb.math("DIVIDE", 1.0, nb.math("ADD", nb.math("SUBTRACT", hz, Z), 0.25)), 1.6), wv.inputs[1])
    wn = nb.n("ShaderNodeTexNoise")
    wn.inputs["Scale"].default_value = 3.0
    wn.inputs["Detail"].default_value = 4
    nb.l(wv.outputs[0], wn.inputs["Vector"])
    path = nb.math("DIVIDE", 1.0, nb.math("ADD", 1.0, nb.math("POWER", nb.math("DIVIDE", dx, 2.2), 2.0)))
    glint = nb.math("MULTIPLY", nb.math("MULTIPLY", path, nb.math("POWER", wn.outputs["Fac"], 5.0)), 4.0)
    sea = nb.mix_rgb(nb.math("MINIMUM", glint, 1.0), sea, hexcol("#aab9be"), blend="ADD")
    below = nb.math("LESS_THAN", Z, hz)
    col = nb.mix_rgb(below, col, sea)
    nb.finish(nb.emission(col, 1.0))
    me.materials.append(mat)
    # far-off headland silhouettes on the horizon (barely there, rain-hazed)
    f = periodic_profile(Wd + 4, [(2, 0.22), (3, 0.18), (5, 0.12), (9, 0.05), (17, 0.025)], 9)
    bm = bmesh.new()
    xs = [-2 + (Wd + 4) * i / 300 for i in range(301)]
    top = []
    for x in xs:
        hh = max(0.0, f(x) + 0.05) * (1.0 - 0.75 * math.exp(-((x - bx) / 3.0) ** 2))
        top.append(bm.verts.new((x, 0, hz + hh)))
    bot = [bm.verts.new((x, 0, hz - 0.02)) for x in xs]
    for i in range(300):
        bm.faces.new((bot[i], bot[i + 1], top[i + 1], top[i]))
    me = bpy.data.meshes.new("hl")
    bm.to_mesh(me)
    bm.free()
    mo = bpy.data.objects.new("hl", me)
    mo.location.y = 25
    bpy.context.scene.collection.objects.link(mo)
    hm = new_mat("hlmat")
    nb = NB(hm)
    nb.finish(nb.emission(hexcol("#47555d"), 1.0))
    me.materials.append(hm)
    return dict(cam=cam)


# ============================================================================ FAR
def build_far(o):
    W = 38.4
    setup(3840, 1080, samples=o.samples or 40, pct=o.pct, threads=o.threads, exposure=-0.15)
    cam = Cam(2.5)
    cam.make(W / 2, W)
    world_sky(horizon="#7c8a91", zenith="#121920", ground="#0b0f12", strength=0.55)
    mats = mats_all()
    rnd = random.Random(31)
    bag = Bag("far")
    zs = 0.0
    # ---- distant headlands: big cliff masses at staggered depths, with gaps of open sea
    for (x, y, rx, ry, h, lean, jag) in [(2.5, 74, 4.4, 2.6, 3.6, 0.0, 0.05), (9.6, 86, 3.0, 2.0, 2.6, 0.05, 0.07),
                                         (19.8, 66, 3.6, 2.8, 4.4, -0.03, 0.04), (24.6, 76, 2.2, 1.8, 3.0, 0.0, 0.07),
                                         (31.5, 84, 4.8, 3.0, 3.3, 0.02, 0.05), (37.6, 64, 2.0, 1.6, 2.4, 0.0, 0.08)]:
        S.crag(bag, rnd, "far_rock", (x, y, zs - 0.2), rx, ry, h, rough=0.15, lean=lean, jag=jag, strata=0.1,
               top_round=0.06)
    A.round_tower(bag, rnd, "far_stone", (20.6, 66, zs + 4.2), 0.26, 1.2, roof=False, broken=True)
    A.round_tower(bag, rnd, "far_stone", (1.6, 74, zs + 3.4), 0.2, 0.75, roof=False, broken=True)
    # ---- sea stacks (closer, slender, eroded, some leaning), clustered off the headlands
    for (x, y, r, h, lean) in [(6.2, 40, 0.7, 3.0, 0.08), (7.7, 46, 0.42, 2.0, -0.06), (8.9, 36, 0.26, 1.1, 0.14),
                               (15.8, 48, 0.55, 2.6, 0.02), (16.9, 41, 0.3, 1.35, 0.1),
                               (26.2, 36, 0.85, 3.4, -0.04), (28.0, 41, 0.45, 2.2, 0.07), (29.0, 34, 0.22, 0.9, 0.0),
                               (34.0, 44, 0.5, 2.3, 0.05)]:
        S.crag(bag, rnd, "rock", (x, y, zs - 0.3), r, r * 0.85, h, rough=0.24, lean=lean, jag=0.22, strata=0.14)
    # natural sea arch: two eroded legs and a jagged lintel
    S.crag(bag, rnd, "rock", (21.8, 46, zs - 0.3), 0.55, 0.5, 2.5, rough=0.24, jag=0.15)
    S.crag(bag, rnd, "rock", (23.9, 46, zs - 0.3), 0.48, 0.5, 2.3, rough=0.24, jag=0.15)
    b = bag.begin("rock")
    res = bmesh.ops.create_icosphere(b, subdivisions=4, radius=1.0)
    for v in res["verts"]:
        d = v.co.copy()
        n = noise.fractal(d * 2.2 + Vector((4, 4, 4)), 0.6, 2.0, 5)
        v.co = Vector((22.85 + d.x * 1.45 * (1 + 0.12 * n), 46 + d.y * 0.5, zs + 2.3 + d.z * 0.32 * (1 + 0.45 * n)))
    bag.end("rock", 0.3)
    # surf foam at stack feet (pale low blobs)
    bag.build(mats)
    water_plane("water", -30, W + 30, -10, 95, zs, period=W, base="#070b0d", rough=0.12, ripple=0.08)
    key = sun(KEY_DIR, 3.2, hexcol(PALE), angle=4.0, name="Key")
    key.visible_volume_scatter = False
    sun(FILL_DIR, 0.35, hexcol("#5d6e7c"), angle=12, name="Fill")
    # lightning cell inside the rain on the right
    point((32.0, 60, 9.0), 900, COLD, radius=1.5, name="Lightning")
    fog_volume("fog", -30, W + 30, 10, 90, zs - 0.3, 14, W, color="#97a7b0", dens=0.03, low=0.1, low_h=0.8,
               z_water=zs, patch_scale=0.22, patch_amt=0.7, aniso=0.45, emission="#4a5a64", emission_strength=1.1,
               dens_h=3.5)
    S.rain_volume("fog_rain", -30, W + 30, 14, 60, zs, 12, W, slant=0.32, dens=0.06, streak_scale=7.0,
                  curtain_scale=0.09, curtain_amt=0.8, emission_strength=0.6)
    wrap_duplicates(W, margin=16.0)


# ============================================================================ MID
def mid_ground(W):
    prof = periodic_profile(W, [(2, 0.35), (3, 0.25), (5, 0.18), (9, 0.1), (17, 0.05), (31, 0.025)], 14)
    # chasms (sea-cut gullies) where the far layer shows through; promontory under the lighthouse
    chasms = [(12.6, 14.6, 0.16), (32.4, 35.8, 0.2), (45.0, 53.0, 0.22), (61.5, 63.0, 0.15)]

    def gz(x, y):
        h = 3.1 + prof(x) * 0.7 + 0.2 * pnoise(x, y, W, 0.8, 0.5)
        h += 0.6 * math.exp(-((x - 28.6) / 3.0) ** 2)            # the lighthouse headland rises
        g = 0.0
        for (a, b, w) in chasms:
            g = max(g, smooth_gap(x, a, b, w, W))
        h -= 11.0 * g
        # back edge: cliff falls away to the sea behind
        h -= 10.0 * max(0.0, (y - 11.0) / 2.0) ** 1.6
        # rugged faces wherever the ground is falling away (chasm walls, back edge)
        wall = min(1.0, 4 * g * (1 - g) + max(0.0, (y - 10.6) / 2.5))
        h += wall * (0.9 * pnoise(x, y, W, 1.3, 2.0) + 0.5 * pnoise(x, y, W, 3.1, 5.0))
        return h
    return gz


def build_mid(o):
    W = 64.0
    setup(6400, 1080, samples=o.samples or 40, pct=o.pct, threads=o.threads, exposure=-0.2)
    cam = Cam(5)
    cam.make(W / 2, W)
    world_sky(horizon="#76858c", zenith="#10161c", ground="#090c0f", strength=0.5)
    mats = mats_all()
    rnd = random.Random(47)
    gz = mid_ground(W)
    gb = Bag("mid_ground")
    heightfield(gb, "rock", -30, W + 30, -1.0, 13.5, 2200, 26, gz)
    cb = Bag("mid_cliffs")
    for (a, b_) in [(12.6, 14.6), (32.4, 35.8), (45.0, 53.0), (61.5, 63.0)]:
        for xe, sg in ((a, 1), (b_, -1)):
            for k in range(3):
                yy = 2.0 + k * 3.4 + rnd.uniform(-0.5, 0.5)
                top_z = gz(xe - sg * 0.6, yy) - 0.15
                S.crag(cb, rnd, "rock", (xe + sg * rnd.uniform(0.05, 0.35), yy, -6.0), rnd.uniform(0.55, 0.9),
                       rnd.uniform(0.9, 1.4), top_z + 6.0, rough=0.26, jag=0.05, strata=0.16, top_round=0.08)
    for ob in gb.build(mats).values():
        ob["no_wrap"] = True
    cb.build(mats)
    # ---- the lighthouse (focal landmark, ~45%)
    lb = Bag("mid_light")
    LX, LY = 28.6, 6.2
    em = S.lighthouse(lb, random.Random(5), (LX, LY, gz(LX, LY) - 0.1), s=0.86)
    # ---- collapsed bridge over the great chasm (~75%)
    bb = Bag("mid_bridge")
    S.viaduct(bb, rnd, "stone2", 44.4, 53.8, 7.5, -8.0, gz(44.0, 7.5) - 0.05, bays=4, depth=0.8, broken=(1, 2),
              pier_w=0.6)
    # fallen blocks on the chasm lip
    for k in range(9):
        x = rnd.choice([44.0, 54.2]) + rnd.uniform(-0.6, 0.6)
        b = bb.begin("stone2")
        vs = K.box(b, (x, 7.5 + rnd.uniform(-1, 1), gz(x, 7.5) + 0.1), (rnd.uniform(0.25, 0.5), 0.4, rnd.uniform(0.2, 0.35)),
                   rot_z=rnd.uniform(-0.5, 0.5))
        K.jitter_verts(vs, 0.04, 3, k)
        bb.end("stone2", rnd.random())
    # ---- ruined curtain wall and a broken watch tower on the left heights
    S.broken_wall(bb, rnd, "stone", 7.0, 11.8, 9.5, gz(9.4, 9.5) - 0.1, 1.4)
    A.round_tower(bb, rnd, "stone", (5.6, 10.2, gz(5.6, 10.2) - 0.1), 0.55, 2.2, roof=False, broken=True)
    S.broken_wall(bb, rnd, "stone", 37.2, 40.0, 10.0, gz(38.6, 10.0) - 0.1, 0.9)
    # ---- wind-bent pines: clumped, varied, all streaming toward +x
    tb = Bag("mid_trees")
    for (x, y, h, bend) in [(2.2, 8.5, 3.4, 0.5), (3.4, 10.5, 2.4, 0.6), (16.8, 9.0, 3.9, 0.45), (18.2, 7.0, 2.8, 0.55),
                            (19.6, 10.2, 2.2, 0.6), (23.4, 9.8, 2.0, 0.65), (37.0, 7.8, 3.2, 0.5),
                            (39.4, 9.6, 4.2, 0.42), (41.2, 6.4, 2.4, 0.6), (56.0, 9.0, 3.6, 0.5), (57.6, 6.8, 2.6, 0.6),
                            (59.8, 10.4, 2.2, 0.62)]:
        S.wind_pine(tb, rnd, (x, y, gz(x, y) - 0.05), h, bend=bend, density=0.9)
    for (x, y, h) in [(10.6, 7.0, 2.6), (43.0, 9.8, 2.0), (25.0, 4.2, 1.6)]:
        S.dead_snag(tb, rnd, (x, y, gz(x, y) - 0.05), h)
    # ---- wind-combed grass over the whole plateau, denser at the lip
    gr = Bag("mid_grass")
    for i in range(520):
        x = rnd.uniform(-1, W + 1)
        y = rnd.uniform(0.5, 11.0)
        z = gz(x, y)
        if z < 0.6:
            continue
        S.grass_patch(gr, rnd, "grass", (x, y, z - 0.03), rnd.uniform(0.35, 0.8), rnd.randint(10, 22), spread=0.35,
                      wind=rnd.uniform(0.45, 0.75))
    # a few boulders
    for (x, y, r) in [(8.4, 6.0, 0.5), (21.6, 5.0, 0.4), (31.4, 5.4, 0.55), (42.4, 5.0, 0.35), (58.6, 5.2, 0.45)]:
        islet(gr, rnd, "rock", (x, y, gz(x, y) - 0.1), r, r * 0.8, r * 0.9)
    for bag in (lb, bb, tb, gr):
        bag.build(mats)
    # ---- light
    point(em, 22.0, EMBER, radius=0.06, name="Ember")
    # a faint beam the dying lamp still throws into the rain, swept downwind
    spot(em + Vector((0.15, 0, 0.05)), (1.0, -0.15, -0.05), 1400, (1.0, 0.86, 0.72), size_deg=9, blend=0.8,
         radius=0.04, name="Beam")
    key = sun(KEY_DIR, 3.4, hexcol(PALE), angle=3.0, name="Key")
    key.visible_volume_scatter = False
    sun(FILL_DIR, 0.4, hexcol("#5d6e7c"), angle=12, name="Fill")
    point((12.0, 30, 9.5), 1200, COLD, radius=2.0, name="Lightning")
    fog_volume("fog", -30, W + 30, -3, 40, -6.0, 14, W, color="#9aaab3", dens=0.012, low=0.05, low_h=1.2,
               z_water=-5.0, patch_scale=0.3, patch_amt=0.7, aniso=0.5, emission="#33414a", emission_strength=0.6,
               dens_h=5.0)
    S.rain_volume("fog_rain", -30, W + 30, -1, 24, -5.0, 12.5, W, slant=0.32, dens=0.045, streak_scale=8.0,
                  curtain_scale=0.07, curtain_amt=0.75, emission_strength=0.5)
    wrap_duplicates(W, margin=16.0)


# ============================================================================ NEAR
def build_near(o):
    W = 102.4
    setup(10240, 1080, samples=o.samples or 32, pct=o.pct, threads=o.threads, exposure=-0.25)
    cam = Cam(3)
    cam.make(W / 2, W)
    world_sky(horizon="#66747b", zenith="#0d1217", ground="#07090b", strength=0.4)
    mats = mats_all()
    rnd = random.Random(83)
    prof = periodic_profile(W, [(3, 0.25), (5, 0.22), (8, 0.16), (13, 0.1), (21, 0.06), (34, 0.03)], 19)

    def gz(x, y):
        h = 0.85 + prof(x) + 0.25 * pnoise(x, y, W, 0.7, 0.3)
        t = y / 4.0
        return h * (1 - 0.2 * t) - 0.4 * max(0.0, t - 0.75)
    gb = Bag("near_ground")
    heightfield(gb, "ground", -30, W + 30, -1.0, 4.5, 1500, 10, gz)
    for ob in gb.build(mats).values():
        ob["no_wrap"] = True
    # ---- framing rocks (big, irregular, spaced unevenly)
    rb = Bag("near_rocks")
    for (x, y, rx, h) in [(9.0, 1.6, 1.6, 2.6), (11.2, 2.4, 0.9, 1.4), (31.5, 1.2, 1.2, 1.9), (52.0, 2.0, 2.1, 3.1),
                          (54.6, 1.0, 0.8, 1.1), (73.5, 1.4, 1.4, 2.2), (94.0, 1.8, 1.7, 2.8), (96.4, 1.0, 0.7, 1.0)]:
        S.crag(rb, rnd, "rock", (x, y, gz(x, y) - 0.4), rx, rx * 0.8, h, segs=26, rough=0.26, top_round=0.4)
    # ---- big wind-bent pines whose crowns leave the top of the frame
    tb = Bag("near_trees")
    for (x, y, h, bend) in [(3.5, 2.0, 11.5, 0.38), (24.0, 1.4, 10.0, 0.45), (44.5, 2.6, 12.5, 0.33),
                            (64.0, 1.8, 10.5, 0.42), (84.5, 2.2, 11.8, 0.36)]:
        S.wind_pine(tb, rnd, (x, y, gz(x, y) - 0.1), h, bend=bend, r0=h * 0.03, density=1.1)
    for (x, y, h) in [(17.5, 1.0, 4.2), (39.0, 0.8, 3.4), (79.0, 1.2, 4.6)]:
        S.dead_snag(tb, rnd, (x, y, gz(x, y) - 0.1), h)
    # small krummholz shrubs hugging the ground
    for i in range(14):
        x = rnd.uniform(0, W)
        S.wind_pine(tb, rnd, (x, rnd.uniform(0.6, 2.8), gz(x, 1.5) - 0.1), rnd.uniform(1.0, 1.8), bend=0.75,
                    density=0.8)
    # ---- torn banners on poles
    cb = Bag("near_banners")
    for (x, y, ph, L, ck) in [(14.0, 0.8, 6.2, 2.6, "cloth"), (35.0, 1.3, 5.4, 2.1, "cloth2"),
                              (58.5, 0.9, 6.8, 2.9, "cloth"), (89.5, 1.1, 5.8, 2.3, "cloth")]:
        S.banner(cb, rnd, (x, y, gz(x, y)), ph, cloth_key=ck, length=L, height=L * 0.4, tatter=0.5)
    # ---- grass along the bank, thick and combed
    gr = Bag("near_grass")
    for i in range(560):
        x = rnd.uniform(-1, W + 1)
        y = rnd.uniform(-0.6, 3.5)
        S.grass_patch(gr, rnd, "grass_dark", (x, y, gz(x, y) - 0.05), rnd.uniform(0.6, 1.4), rnd.randint(12, 26),
                      spread=0.4, wind=rnd.uniform(0.5, 0.8), seedheads=0.25)
    for bag in (rb, tb, cb, gr):
        bag.build(mats)
    key = sun(KEY_DIR, 3.0, hexcol(PALE), angle=3.0, name="Key")
    key.visible_volume_scatter = False
    sun(FILL_DIR, 0.35, hexcol("#5d6e7c"), angle=12, name="Fill")
    point((70.0, 14, 10.0), 900, COLD, radius=2.0, name="Lightning")
    fog_volume("fog", -30, W + 30, -3, 7, -0.6, 12.5, W, color="#9aaab3", dens=0.006, low=0.03, low_h=0.8,
               z_water=-0.6, patch_scale=0.35, patch_amt=0.8, aniso=0.5, emission="#2b3740", emission_strength=0.3,
               dens_h=6.0)
    S.rain_volume("fog_rain", -30, W + 30, -3, 6, -0.6, 12.5, W, slant=0.32, dens=0.03, streak_scale=10.0,
                  curtain_scale=0.06, curtain_amt=0.7, emission_strength=0.4)
    wrap_duplicates(W, margin=16.0)


# ============================================================================ FRONT
def build_front(o):
    W, H = 25.6, 4.2
    setup(2560, 420, samples=o.samples or 32, pct=o.pct, threads=o.threads)
    cam = Cam(0)
    cam.make(W / 2, W, height=H)
    world_sky(horizon="#2a3338", zenith="#080b0e", ground="#020303", strength=0.25)
    dark = leaf_mat("frontleaf", "#030404", "#070909", trans="#3a4650", trans_amt=0.3, rough=0.5, spec=0.5)
    mats = dict(f=dark, g=matte_mat("fground", "#020303", rough=0.9),
                r=stone_mat("frock", base="#0c0e0f", dark="#030404", moss_amt=0.0, course=3.0, brick_w=3.0, mortar=0.0))
    rnd = random.Random(6)
    bag = Bag("front")
    gfb = Bag("front_ground")
    prof = periodic_profile(W, [(2, 0.08), (3, 0.07), (7, 0.05), (13, 0.03), (29, 0.015)], 4)
    heightfield(gfb, "g", -8, W + 8, -0.5, 0.5, 800, 2, lambda x, y: 0.3 + prof(x) - abs(y) * 0.2)
    b = gfb.begin("g")
    xs = [-8 + (W + 16) * i / 800 for i in range(801)]
    top = [b.verts.new((x, -0.45, 0.3 + prof(x) - 0.09)) for x in xs]
    bot = [b.verts.new((x, -0.45, -1.0)) for x in xs]
    for i in range(800):
        b.faces.new((bot[i], bot[i + 1], top[i + 1], top[i]))
    gfb.end("g", 0.5)
    tall = [(2.0, 1.2), (7.2, 1.5), (12.0, 0.9), (16.4, 1.6), (21.0, 1.1)]
    for i in range(1500):
        x = rnd.uniform(-0.5, W + 0.5)
        boost = sum(a * math.exp(-((x - c) / 1.0) ** 2) for c, a in tall)
        h = rnd.uniform(0.3, 0.8) * (1 + boost * 1.4)
        bag.begin("f")
        S.blade(bag.bm("f"), rnd, Vector((x, rnd.uniform(-0.4, 0.4), 0.18)), h, rnd.uniform(0.45, 0.85),
                w=h * rnd.uniform(0.02, 0.035))
        bag.end("f", rnd.random())
    for (x, r) in [(4.6, 0.55), (10.2, 0.35), (18.8, 0.6), (24.0, 0.4)]:
        S.crag(bag, rnd, "r", (x, -0.2, 0.0), r, r * 0.7, r * 1.2, segs=20, rough=0.3, top_round=0.5)
    for x in (13.6, 23.2):
        S.wind_pine(bag, rnd, (x, 0.1, 0.25), rnd.uniform(1.2, 1.6), bend=0.8, needle_key="f", wood_key="f",
                    density=0.7)
    bag.build(mats)
    for ob in gfb.build(mats).values():
        ob["no_wrap"] = True
    sun((-0.4, -0.75, -0.45), 3.5, hexcol("#dbe6ec"), angle=1.5)
    sun((0.0, 0.5, -0.8), 0.12, hexcol("#4b5b66"), angle=10, name="Fill")
    wrap_duplicates(W, margin=3.0)


# ============================================================================ post / export / review
def _load(name, pct):
    from PIL import Image
    for f in (os.path.join(SCR, f"{name}{'' if pct == 100 else '_p%d' % pct}_post.png"),
              os.path.join(SCR, f"{name}{'' if pct == 100 else '_p%d' % pct}.png")):
        if os.path.exists(f):
            im = Image.open(f).convert("RGBA")
            w, h = SIZES[name]
            if im.size != (w, h):
                im = im.resize((w, h), Image.LANCZOS)
            return im
    return None


def postprocess(name, path):
    """Soft bloom on the few emissive highlights (ember, lightning, the break) and a
    vertical grade: darker toward top/bottom so the glow sits in the central band."""
    from PIL import Image, ImageFilter
    import numpy as np
    im = Image.open(path).convert("RGBA")
    a = np.asarray(im).astype(np.float32) / 255.0
    rgb, al = a[..., :3], a[..., 3:4]
    lum = rgb.max(axis=2, keepdims=True)
    thr = 0.66 if name != "sky" else 0.78
    hi = np.clip((lum - thr) / (1 - thr), 0, 1) * rgb * al
    hi_im = Image.fromarray((np.clip(hi, 0, 1) * 255).astype(np.uint8))
    blo = np.zeros_like(rgb)
    scale = im.size[1] / 1080.0
    for rad, k in ((5, 0.45), (20, 0.4), (55, 0.3)):
        b = np.asarray(hi_im.filter(ImageFilter.GaussianBlur(rad * scale))).astype(np.float32) / 255.0
        blo += b * k
    prem = rgb * al + blo
    bl = blo.max(axis=2, keepdims=True)
    al2 = np.clip(al + bl * (1 - al), 0, 1)
    out = np.where(al2 > 1e-4, prem / np.maximum(al2, 1e-4), 0)
    # vertical grade (not on the front strip)
    if name != "front":
        h = out.shape[0]
        yy = np.linspace(0, 1, h)[:, None, None]
        g = 1.0 - 0.28 * np.clip((0.28 - yy) / 0.28, 0, 1) ** 1.5 - 0.22 * np.clip((yy - 0.8) / 0.2, 0, 1) ** 1.5
        out = out * g
    res = np.concatenate([np.clip(out, 0, 1), al2], axis=2)
    if name == "sky":
        res[..., 3] = 1.0
    o = Image.fromarray((res * 255 + 0.5).astype(np.uint8), "RGBA")
    if name == "sky":
        o = o.convert("RGB")
    outp = path[:-4] + "_post.png"
    o.save(outp)
    return outp


def export(name, path):
    from PIL import Image
    pp = postprocess(name, path)
    im = Image.open(pp)
    dst = os.path.join(FG if name == "front" else BG, f"storm_{name}.webp")
    im.save(dst, "WEBP", quality=88, method=6)
    print("[storm] exported", dst, im.size, im.mode, flush=True)


PARALLAX = dict(far=0.12, mid=0.30, near=0.55)


def compose_view(L, camX, front=True):
    """Emulate render.js drawBackdrop/drawFront at 1920x1080 (layer px)."""
    from PIL import Image
    VW, VH = 1920, 1080
    out = Image.new("RGBA", (VW, VH), (0, 0, 0, 255))
    sky = L.get("sky")
    if sky:
        k = max(VW * 1.15 / sky.width, VH / sky.height)
        sw, sh = int(sky.width * k), int(sky.height * k)
        sx = -min(sw - VW, camX * 0.02 * 1.5)
        out.alpha_composite(sky.resize((sw, sh), Image.LANCZOS).convert("RGBA"), (int(sx), int((VH - sh) / 2)))
    for l in ("far", "mid", "near"):
        im = L.get(l)
        if im is None:
            continue
        tw = im.width
        x = -((camX * 1.5 * PARALLAX[l]) % tw)
        while x < VW:
            xi = int(round(x))
            crop = im.crop((max(0, -xi), 0, min(tw, VW - xi), VH))
            out.alpha_composite(crop, (max(0, xi), 0))
            x += tw
    fr = L.get("front")
    if front and fr is not None:
        x = -((camX * 1.5 * 1.3) % fr.width)
        while x < VW:
            if x >= 0:
                out.alpha_composite(fr, (int(x), VH - 420 + 9))
            else:
                out.alpha_composite(fr.crop((int(-x), 0, fr.width, 420)), (0, VH - 420 + 9))
            x += fr.width
    return out.convert("RGB")


def composites(pct=100):
    from PIL import Image
    L = {n: _load(n, pct) for n in SIZES}
    os.makedirs(REVIEW, exist_ok=True)
    # game px (level ~10000 long): the mid landmarks sit at layer x = camX*1.5*0.3 + screen x
    shots = dict(a_start=0, b_tower=4600, c_between=6600, d_bridge=9300, e_end=11500)
    paths = []
    for k, cx in shots.items():
        im = compose_view(L, cx)
        p = os.path.join(REVIEW, f"storm_{k}.jpg")
        im.save(p, quality=90)
        paths.append(p)
    th = [Image.open(p).resize((960, 540), Image.LANCZOS) for p in paths]
    sheet = Image.new("RGB", (1920, 540 * 3), (0, 0, 0))
    for i, t in enumerate(th):
        sheet.paste(t, ((i % 2) * 960, (i // 2) * 540))
    sheet.save(os.path.join(REVIEW, "storm_sheet.jpg"), quality=88)
    print("[storm] composites:", paths, flush=True)


def render_to(path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    r = bpy.context.scene.render
    r.filepath = path
    t = time.time()
    if r.film_transparent and any(ob.name.startswith("fog") for ob in bpy.context.scene.objects):
        K.render_clean_alpha(path, alpha_samples=ALPHA_SAMPLES)
    else:
        bpy.ops.render.render(write_still=True)
    dt = time.time() - t
    print(f"[storm] rendered {path} in {dt:.0f}s", flush=True)
    return dt


ALPHA_SAMPLES = 16
BUILDERS = {"sky": build_sky, "far": build_far, "mid": build_mid, "near": build_near, "front": build_front}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("layers", nargs="*", default=[])
    ap.add_argument("--pct", type=int, default=100)
    ap.add_argument("--samples", type=int, default=0)
    ap.add_argument("--threads", type=int, default=3)
    ap.add_argument("--no-export", action="store_true")
    ap.add_argument("--alpha-samples", type=int, default=16)
    o = ap.parse_args()
    global ALPHA_SAMPLES
    ALPHA_SAMPLES = o.alpha_samples
    layers = o.layers or ["sky", "far", "mid", "near", "front", "comp"]
    times = {}
    for name in layers:
        if name == "comp":
            continue
        BUILDERS[name](o)
        out = os.path.join(SCR, f"{name}{'' if o.pct == 100 else '_p%d' % o.pct}.png")
        times[name] = render_to(out)
        if o.pct == 100 and not o.no_export:
            export(name, out)
        else:
            postprocess(name, out)
    if "comp" in layers:
        composites(o.pct)
    print("[storm] times", times, flush=True)


if __name__ == "__main__":
    main()
