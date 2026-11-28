"""Lantern Mire (level 2) — parallax background layers rendered with Cycles.

    /tmp/claude-0/bvenv/bin/python blender/levels/mire.py                 # everything, final quality
    /tmp/claude-0/bvenv/bin/python blender/levels/mire.py mid near --pct 50 --samples 16   # previews
    /tmp/claude-0/bvenv/bin/python blender/levels/mire.py comp            # review composites only

Layers (see blender/ART_SPEC.md):
    sky   1920x1080 opaque   crescent moon, moonlit cloud deck (real volumes), stars
    far   3840x1080 RGBA     drowned ruined city: spires, towers, broken aqueduct, hills in mist
    mid   6400x1080 RGBA     the lit ruined tower (~35%), gothic archway + arcade (~70%), still water
    near  10240x1080 RGBA    dark framing: swamp trees, balustrade, lantern posts, moss, reeds
    front 2560x420  RGBA     near-black reeds/ferns/lily leaves with a cool rim
Renders go to /tmp/claude-0/mire, WebP exports to game/assets/{bg,fg}.
"""
import argparse
import math
import os
import random
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

import bpy  # noqa: E402
import bmesh  # noqa: E402
from mathutils import Vector, Matrix, noise  # noqa: E402

from common import NB, hexcol, new_mat  # noqa: E402
from mire_kit import *  # noqa: E402,F401
import mire_kit as K  # noqa: E402
import mire_arch as A  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(HERE))
BG = os.path.join(ROOT, "game", "assets", "bg")
FG = os.path.join(ROOT, "game", "assets", "fg")
SCR = "/tmp/claude-0/mire"
REVIEW = "/tmp/claude-0/review"
SIZES = dict(sky=(1920, 1080), far=(3840, 1080), mid=(6400, 1080), near=(10240, 1080), front=(2560, 420))
MOON = "#cfe6ff"
WARM = (1.0, 0.63, 0.27)
# moon direction (travel) shared by every layer: from upper-left, slightly behind
MOON_DIR = (0.7, 0.28, -0.6)
FILL_DIR = (-0.55, 0.6, -0.45)
SHAFT_DIR = (0.62, -0.5, -0.6)


# ============================================================================ SKY
def build_sky(o):
    Wd, H = 19.2, 10.8
    sc = setup(1920, 1080, samples=o.samples or 24, pct=o.pct, transparent=False, threads=o.threads)
    sc.cycles.use_denoising = False
    bpy.context.scene.world.use_nodes = True
    bg = bpy.context.scene.world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[1].default_value = 0.0
    cam = Cam(0)
    cam.make(Wd / 2, Wd)
    mx, mz = 0.255 * Wd, 0.735 * H            # moon centre (sky-plane units)
    # ---------------- backdrop: gradient, stars, moon, halo (emission)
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
    grad = nb.ramp(t, [(0.0, hexcol("#2c5c66")), (0.16, hexcol("#173c4b")), (0.42, hexcol("#0a1f30")),
                       (0.75, hexcol("#050f1c")), (1.0, hexcol("#03080f"))])
    dx = nb.math("SUBTRACT", X, mx)
    dz = nb.math("SUBTRACT", Z, mz)
    d = nb.math("SQRT", nb.math("ADD", nb.math("MULTIPLY", dx, dx), nb.math("MULTIPLY", dz, dz)))
    glow_w = nb.math("DIVIDE", 1.0, nb.math("ADD", 1.0, nb.math("POWER", nb.math("MULTIPLY", d, 0.55), 2.0)))
    glow_t = nb.math("DIVIDE", 1.0, nb.math("ADD", 1.0, nb.math("POWER", nb.math("MULTIPLY", d, 2.4), 2.0)))
    col = nb.mix_rgb(nb.math("MULTIPLY", glow_w, 0.55), grad, hexcol("#5f8fa6"), blend="ADD")
    col = nb.mix_rgb(nb.math("MULTIPLY", glow_t, 0.6), col, hexcol("#b9d8ea"), blend="ADD")
    # stars: voronoi points, sparse, fading toward horizon and moon
    vor = nb.n("ShaderNodeTexVoronoi")
    vor.feature = "F1"
    vor.inputs["Scale"].default_value = 0.0
    vv = nb.n("ShaderNodeCombineXYZ")
    nb.l(nb.math("MULTIPLY", X, 5.2), vv.inputs[0])
    nb.l(nb.math("MULTIPLY", Z, 5.2), vv.inputs[1])
    vor.inputs["Scale"].default_value = 1.0
    nb.l(vv.outputs[0], vor.inputs["Vector"])
    star = nb.math("POWER", nb.math("SUBTRACT", 1.0, nb.math("MULTIPLY", vor.outputs["Distance"], 11.0), clamp=True), 3.0)
    sc = nb.n("ShaderNodeSeparateColor")
    nb.l(vor.outputs["Color"], sc.inputs[0])
    bright = nb.math("POWER", sc.outputs[0], 6.0)
    sel = nb.math("GREATER_THAN", sc.outputs[1], 0.5)
    star = nb.math("MULTIPLY", nb.math("MULTIPLY", star, sel), nb.math("ADD", 0.35, nb.math("MULTIPLY", bright, 4.0)))
    fade = nb.ramp(t, [(0.3, (0, 0, 0, 1)), (0.6, (1, 1, 1, 1))])
    star = nb.math("MULTIPLY", star, fade)
    star = nb.math("MULTIPLY", star, nb.math("SUBTRACT", 1.0, nb.math("MULTIPLY", glow_w, 1.6), clamp=True))
    col = nb.mix_rgb(nb.math("MULTIPLY", star, 1.0), col, hexcol("#e6f2ff"), blend="ADD")
    # crescent moon: disc minus offset disc, + faint earthshine on the dark part
    R = 0.52
    disc = nb.n("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP")
    nb.l(d, disc.inputs["Value"])
    disc.inputs["From Min"].default_value = R
    disc.inputs["From Max"].default_value = R - 0.025
    ox, oz = 0.2, 0.17
    dx2 = nb.math("SUBTRACT", X, mx + ox)
    dz2 = nb.math("SUBTRACT", Z, mz + oz)
    d2 = nb.math("SQRT", nb.math("ADD", nb.math("MULTIPLY", dx2, dx2), nb.math("MULTIPLY", dz2, dz2)))
    disc2 = nb.n("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP")
    nb.l(d2, disc2.inputs["Value"])
    disc2.inputs["From Min"].default_value = R * 0.97
    disc2.inputs["From Max"].default_value = R * 0.97 - 0.05
    cres = nb.math("MULTIPLY", disc.outputs[0], nb.math("SUBTRACT", 1.0, disc2.outputs[0]))
    # moon surface mottling
    mn = nb.n("ShaderNodeTexNoise")
    mn.inputs["Scale"].default_value = 3.0
    mn.inputs["Detail"].default_value = 5
    nb.l(tc.outputs["Object"], mn.inputs["Vector"])
    mott = nb.ramp(mn.outputs["Fac"], [(0.35, (0.78, 0.82, 0.86, 1)), (0.65, (1, 1, 1, 1))])
    mooncol = nb.mix_rgb(1.0, hexcol("#f4fbff"), mott, blend="MULTIPLY")
    col = nb.mix_rgb(nb.math("MULTIPLY", disc.outputs[0], 0.06), col, hexcol("#6f8fa8"), blend="ADD")
    col = nb.mix_rgb(cres, col, nb.mix_rgb(1.0, mooncol, (9.0, 9.0, 9.0, 1.0), blend="MULTIPLY"))
    # ---------------- painted-light cloud deck (2-D fields, lit from the moon)
    sky_col = col
    tmp = nb.n("ShaderNodeCombineXYZ")
    tmp.inputs[0].default_value = mx
    tmp.inputs[2].default_value = mz
    pos = nb.n("ShaderNodeCombineXYZ")
    nb.l(X, pos.inputs[0])
    nb.l(Z, pos.inputs[2])
    tom = nb.n("ShaderNodeVectorMath", operation="SUBTRACT")
    nb.l(tmp.outputs[0], tom.inputs[0])
    nb.l(pos.outputs[0], tom.inputs[1])
    tomn = nb.n("ShaderNodeVectorMath", operation="NORMALIZE")
    nb.l(tom.outputs[0], tomn.inputs[0])

    def dens(offset, scale, stretch, seed, warp=0.6, detail=8.0):
        q = pos.outputs[0]
        if offset:
            sc_ = nb.n("ShaderNodeVectorMath", operation="SCALE")
            nb.l(tomn.outputs[0], sc_.inputs[0])
            sc_.inputs["Scale"].default_value = offset
            ad = nb.n("ShaderNodeVectorMath", operation="ADD")
            nb.l(q, ad.inputs[0])
            nb.l(sc_.outputs[0], ad.inputs[1])
            q = ad.outputs[0]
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
        n.inputs["Roughness"].default_value = 0.62
        nb.l(wad.outputs[0], n.inputs["Vector"])
        return n.outputs["Fac"]

    moonprox = nb.math("DIVIDE", 1.0, nb.math("ADD", 1.0, nb.math("POWER", nb.math("MULTIPLY", d, 0.33), 2.0)))
    near_moon = nb.math("DIVIDE", 1.0, nb.math("ADD", 1.0, nb.math("POWER", nb.math("MULTIPLY", d, 1.3), 2.0)))

    def layer(col_in, scale, stretch, seed, th, band, body, body_hi, rim_gain, alpha=1.0, warp=0.6):
        D = dens(0, scale, stretch, seed, warp)
        D2 = dens(0.22 / scale, scale, stretch, seed, warp)
        th_ = nb.math("ADD", th, nb.math("MULTIPLY", near_moon, 0.13))  # clearing around the moon
        cov = nb.n("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP")
        nb.l(D, cov.inputs["Value"])
        nb.l(th_, cov.inputs["From Min"])
        nb.l(nb.math("ADD", th_, 0.09), cov.inputs["From Max"])
        thick = nb.n("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP")
        nb.l(D, thick.inputs["Value"])
        nb.l(th_, thick.inputs["From Min"])
        nb.l(nb.math("ADD", th_, 0.3), thick.inputs["From Max"])
        edge = nb.math("POWER", nb.math("SUBTRACT", 1.0, thick.outputs[0]), 2.2)
        facing = nb.math("MULTIPLY", nb.math("SUBTRACT", D, D2), 9.0, clamp=True)
        lit = nb.math("MULTIPLY", nb.math("ADD", nb.math("MULTIPLY", edge, 0.8), nb.math("MULTIPLY", facing, 0.7)),
                      nb.math("ADD", 0.03, nb.math("POWER", moonprox, 1.8)))
        lit = nb.math("MULTIPLY", lit, rim_gain)
        # body: darker in thick cores, faint top-light
        bcol = nb.mix_rgb(nb.math("MULTIPLY", moonprox, 0.8), hexcol(body), hexcol(body_hi))
        ccol = nb.mix_rgb(nb.math("MINIMUM", lit, 1.0), bcol, hexcol("#cfe4f5"))
        ccol = nb.mix_rgb(nb.math("MULTIPLY", nb.math("MAXIMUM", nb.math("SUBTRACT", lit, 1.0), 0.0), 0.5), ccol,
                          hexcol("#ffffff"), blend="ADD")
        bm_ = nb.ramp(t, band)
        bsep = nb.n("ShaderNodeSeparateColor")
        nb.l(bm_, bsep.inputs[0])
        a = nb.math("MULTIPLY", nb.math("MULTIPLY", cov.outputs[0], bsep.outputs[0]), alpha)
        return nb.mix_rgb(a, col_in, ccol)

    k0, k1 = (0, 0, 0, 1), (1, 1, 1, 1)
    # distant low bank near the horizon (dark, small)
    col = layer(col, 1.4, 4.5, 3.1, 0.5, [(0.12, k0), (0.2, k1), (0.36, k1), (0.46, k0)],
                "#0a1823", "#1a3040", 0.5, 0.9)
    # main dramatic deck: large masses sweeping through the upper sky, opening around the moon
    col = layer(col, 0.42, 3.6, 7.7, 0.48, [(0.3, k0), (0.45, k1), (0.95, k1), (1.0, k1)],
                "#060e17", "#172a3b", 1.5, 1.0, warp=0.9)
    # thin silvery wisps drifting across the moon
    col = layer(col, 1.5, 7.0, 12.4, 0.55, [(0.45, k0), (0.6, k1), (0.85, k1), (0.95, k0)],
                "#0f2032", "#3b5a72", 2.2, 0.8, warp=0.5)
    nb.finish(nb.emission(col, 1.0))
    me.materials.append(mat)
    # very distant mountain silhouettes at the horizon (soft, hazy)
    f = periodic_profile_local(Wd + 4, [(2, 0.35), (3, 0.25), (5, 0.12), (9, 0.06), (17, 0.03)], 4)
    bm = bmesh.new()
    xs = [-2 + (Wd + 4) * i / 300 for i in range(301)]
    top = [bm.verts.new((x, 0, 2.2 + f(x))) for x in xs]
    bot = [bm.verts.new((x, 0, -1)) for x in xs]
    for i in range(300):
        bm.faces.new((bot[i], bot[i + 1], top[i + 1], top[i]))
    me = bpy.data.meshes.new("mtn")
    bm.to_mesh(me)
    bm.free()
    mo = bpy.data.objects.new("mtn", me)
    mo.location.y = 25
    bpy.context.scene.collection.objects.link(mo)
    me.materials.append(emissive_grad("mtnmat", "#12303a", "#1f4a55", 2.4, 0.0))
    return dict(cam=cam)


def periodic_profile_local(width, terms, seed):
    rnd = random.Random(seed)
    comps = [(k, a, rnd.uniform(0, 2 * math.pi)) for k, a in terms]
    return lambda x: sum(a * math.sin(2 * math.pi * k * x / width + ph) for k, a, ph in comps)


def emissive_grad(name, top, bot, ztop, zbot, strength=1.0):
    mat = new_mat(name)
    nb = NB(mat)
    tc = nb.n("ShaderNodeTexCoord")
    sp = nb.n("ShaderNodeSeparateXYZ")
    nb.l(tc.outputs["Object"], sp.inputs[0])
    t = nb.math("DIVIDE", nb.math("SUBTRACT", sp.outputs[2], zbot), ztop - zbot)
    c = nb.ramp(t, [(0.0, hexcol(bot)), (1.0, hexcol(top))])
    nb.finish(nb.emission(c, strength))
    return mat



# ============================================================================ shared
def base_mats():
    return dict(
        stone=stone_mat("stone", base="#596360", dark="#1a2121", moss="#2c3f22", wet_z=0.6, moss_amt=0.6),
        far_stone=stone_mat("far_stone", base="#3f4948", dark="#161c1d", moss="#24301f", moss_amt=0.3),
        stone2=stone_mat("stone2", base="#646c67", dark="#1e2626", moss="#2c3f22", course=0.2, brick_w=0.45, moss_amt=0.5),
        roof=stone_mat("roof", base="#3b4346", dark="#121618", course=0.07, brick_w=0.12, moss_amt=0.3, mortar=0.08),
        far_rock=stone_mat("far_rock", base="#4a5458", dark="#1a2226", course=3.0, brick_w=3.0, moss_amt=0.2,
                           mortar=0.0, bump=0.5),
        rock=stone_mat("rock", base="#3b4341", dark="#101414", moss="#26361e", course=3.0, brick_w=3.0, moss_amt=0.9, mortar=0.0,
                       bump=0.9),
        glow=glow_mat("glow", strength=18),
        void=matte_mat("void", "#020303", rough=1.0),
        iron=matte_mat("iron", "#0b0a09", rough=0.6),
        wood=bark_mat("wood", base="#2a251f"),
        bark=bark_mat("bark", base="#2b2924", dark="#0f0f0d"),
        ivy=leaf_mat("ivy", "#1d3819", "#3b5e27", trans="#6f9a3a"),
        ivystem=matte_mat("ivystem", "#1a1813"),
        moss=leaf_mat("moss", "#4a5249", "#6b7465", trans="#9aab90", trans_amt=0.55, rough=0.85),
        treeleaf=leaf_mat("treeleaf", "#1b301d", "#34512b", trans="#55803a"),
        reed=leaf_mat("reed", "#1e2a17", "#3d4a26", trans="#6b7a3a", trans_amt=0.25),
        cattail=matte_mat("cattail", "#1e130c", rough=0.9),
        lily=leaf_mat("lily", "#0c1a12", "#1a2e1f", trans="#2c4a2a", trans_amt=0.12, rough=0.35, spec=0.5),
        firefly=glow_mat("firefly", col="#c8f07a", strength=9, core="#ffe9a0"),
        lampglow=glow_mat("lampglow", col="#ffb257", strength=7, core="#ffd89a"),
    )


def pnoise(x, y, W, scale, z=0.0, octaves=4):
    """Fractal noise that is periodic in x with period W (seamless wrap)."""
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


# ============================================================================ FAR
def build_far(o):
    W = 38.4
    setup(3840, 1080, samples=o.samples or 48, pct=o.pct, threads=o.threads, exposure=-0.2)
    cam = Cam(2.5)
    cam.make(W / 2, W)
    world_sky(horizon="#2d5562", zenith="#07131f", ground="#030708", strength=0.5)
    mats = base_mats()
    rnd = random.Random(21)
    zw = 2.35
    bag = Bag("far")
    fb = Bag("far_terrain")
    lamps = []
    # ---- mountains (3-D ridge heightfield, periodic) and nearer hills
    ridge = periodic_profile_local(W, [(1, 0.5), (2, 0.45), (3, 0.3), (5, 0.18), (8, 0.1), (13, 0.05), (21, 0.025)], 8)
    def mtn(x, y):
        t = (y - 72) / 18
        prof = 1.2 + ridge(x) + 0.35 * pnoise(x, y, W, 0.3)
        return zw - 0.5 + max(0.0, prof * math.sin(math.pi * min(1, max(0, t))) ** 0.6)
    heightfield(fb, "far_rock", -30, W + 30, 72, 90, 400, 12, mtn)
    hills = periodic_profile_local(W, [(2, 0.25), (3, 0.2), (7, 0.1), (11, 0.05)], 3)
    def hill(x, y):
        t = (y - 54) / 8
        return zw - 0.3 + max(0.0, (0.5 + hills(x)) * math.sin(math.pi * min(1, max(0, t))) ** 0.7)
    heightfield(fb, "far_rock", -30, W + 30, 54, 62, 300, 8, hill)
    S = "far_stone"
    # ---- left: the drowned old town, a dense skyline of spires and towers
    islet(bag, rnd, "rock", (6.0, 33, zw - 0.15), 4.6, 3.2, 0.55)
    for (x, y, w, h, kw) in [(3.0, 32, 0.42, 3.0, {}), (4.5, 36, 0.36, 2.3, dict(broken=True)),
                             (6.3, 30.5, 0.5, 3.9, dict(lit=0.33)), (7.6, 34, 0.44, 2.4, dict(dome=True)),
                             (9.2, 38, 0.34, 2.0, dict(broken=True)), (1.0, 39, 0.36, 2.0, dict(dome=True))]:
        L = A.spire_tower(bag, rnd, S, (x, y, zw + 0.2), w, h, **kw)
        if L:
            lamps.append(L)
    for (x, y, r, h, kw) in [(5.3, 31, 0.28, 1.9, {}), (8.4, 31.5, 0.3, 1.5, dict(broken=True)),
                             (2.0, 34.5, 0.24, 1.4, {}), (10.4, 33, 0.26, 1.2, dict(broken=True))]:
        A.round_tower(bag, rnd, S, (x, y, zw + 0.15), r, h, **kw)
    for i in range(16):
        x = rnd.uniform(1.0, 10.8)
        y = rnd.uniform(29.5, 34)
        A.house(bag, rnd, S, (x, y, zw + 0.1), rnd.uniform(0.35, 0.6), rnd.uniform(0.35, 0.55), rnd.uniform(0.35, 0.7),
                ruined=rnd.random() < 0.5)
    # ---- the broken aqueduct receding across the middle
    A.aqueduct(bag, rnd, S, 12.4, 25.2, 44, zw - 0.25, 2.0, span=1.1, depth=0.4, gaps=[(16.8, 18.9), (23.9, 26)])
    # distant spires deeper in the mist (depth layering)
    for (x, y, w, h, kw) in [(15.6, 56, 0.4, 2.6, {}), (20.4, 58, 0.34, 2.0, dict(broken=True)),
                             (22.6, 55, 0.36, 1.6, dict(dome=True)), (32.8, 54, 0.36, 2.3, {}), (12.0, 52, 0.3, 1.5, dict(broken=True))]:
        A.spire_tower(bag, rnd, S, (x, y, zw), w, h, **kw)
    # ---- cathedral landmark on its island
    islet(bag, rnd, "rock", (28.6, 37, zw - 0.2), 3.6, 2.6, 0.45)
    A.cathedral(bag, rnd, S, (27.2, 36.5, zw + 0.15), s=0.62)
    for i in range(6):
        A.house(bag, rnd, S, (rnd.uniform(26, 31.5), rnd.uniform(33.5, 35), zw + 0.05), rnd.uniform(0.35, 0.55),
                0.45, rnd.uniform(0.35, 0.55), ruined=rnd.random() < 0.6)
    # ---- right & wrap cluster
    islet(bag, rnd, "rock", (36.2, 34, zw - 0.2), 2.6, 2.2, 0.4)
    A.spire_tower(bag, rnd, S, (35.8, 33, zw + 0.1), 0.4, 3.0, spire=1.2)
    A.round_tower(bag, rnd, S, (37.2, 36, zw + 0.1), 0.28, 1.6)
    for i in range(5):
        A.house(bag, rnd, S, (rnd.uniform(34.2, 38.2), rnd.uniform(31.5, 33.5), zw + 0.05), rnd.uniform(0.35, 0.55),
                0.45, rnd.uniform(0.3, 0.5), ruined=rnd.random() < 0.6)
    # small scattered ruins between
    for (x, y, k) in [(13.2, 30, 0), (20.8, 32, 1), (24.4, 29.5, 0), (32.6, 31, 1), (18.2, 35, 0)]:
        islet(bag, rnd, "rock", (x, y + 0.4, zw - 0.15), 1.0, 0.8, 0.25)
        if k:
            A.round_tower(bag, rnd, S, (x, y, zw), 0.24, rnd.uniform(0.8, 1.3), broken=True)
        else:
            A.house(bag, rnd, S, (x, y, zw), 0.5, 0.45, 0.4, ruined=True)
    # dead trees on the islands (tiny silhouettes)
    for (x, y, h) in [(3.6, 30.5, 1.1), (10.9, 30.5, 0.9), (14.0, 30.6, 1.0), (25.4, 33.5, 1.0), (33.6, 30.5, 1.2),
                      (21.8, 30.4, 0.8), (31.4, 34.2, 0.9)]:
        swamp_tree(bag, rnd, (x, y, zw - 0.1), h, lean=rnd.uniform(-0.2, 0.2), moss=1.0, leaves=0.6, r0=h * 0.035,
                   leaf_size=0.05)
    bag.build(mats)
    for ob in fb.build(mats).values():
        ob["no_wrap"] = True
    for p in lamps:
        point(p, 3.0, WARM, radius=0.05)
    water_plane("water", -30, W + 30, -60, 75, zw, period=W, base="#020506", rough=0.08, ripple=0.05)
    key = sun(MOON_DIR, 3.6, hexcol(MOON), angle=0.6)
    key.visible_volume_scatter = False
    shaft_light(SHAFT_DIR, 3.0, hexcol("#bcd8ec"))
    sun(FILL_DIR, 0.3, hexcol("#5f86a8"), angle=8, name="Fill")
    gobo("gobo", -45, W + 45, -10, 90, 18, W, scale=0.22, th=0.48)
    fog_volume("fog", -30, W + 30, 18, 95, zw - 0.5, 16, W, color="#8eaeb9", dens=0.02, low=0.09, low_h=0.9,
               z_water=zw, patch_scale=0.3, patch_amt=0.75, aniso=0.5, emission="#2f5462", emission_strength=0.75, dens_h=2.6)
    wrap_duplicates(W, margin=16.0)


def spire_tower_(bag, rnd, base, w, h, lit=None):
    return A.spire_tower(bag, rnd, "stone", base, w, h, lit=lit)




# ============================================================================ MID
def build_mid(o):
    W = 64.0
    setup(6400, 1080, samples=o.samples or 40, pct=o.pct, threads=o.threads, exposure=-0.25)
    cam = Cam(7)
    cam.make(W / 2, W)
    world_sky(horizon="#29505c", zenith="#06111c", ground="#020507", strength=0.45)
    mats = base_mats()
    rnd = random.Random(42)
    lamps = []
    # ---------------- the tower (focal landmark, ~35%)
    TX, TY = 22.4, 20.0
    rb = Bag("mid_rocks")
    islet(rb, rnd, "rock", (TX + 0.2, TY + 0.3, -0.05), 3.0, 2.3, 0.75)
    islet(rb, rnd, "rock", (TX - 2.4, TY - 1.2, -0.05), 1.3, 1.0, 0.45)
    islet(rb, rnd, "rock", (TX + 2.7, TY - 0.8, -0.05), 1.1, 0.9, 0.35)
    T = A.ruined_tower(mats, random.Random(7), (TX, TY, 0.35), scale=0.78, light_power=110.0)
    # ---------------- the archway (~70%)
    AX, AY = 45.6, 17.0
    islet(rb, rnd, "rock", (AX + 3.0, AY + 1.2, -0.1), 6.5, 2.4, 0.3)
    AR = A.ruined_archway(mats, random.Random(3), (AX, AY, 0.3), s=0.85)
    # lantern hanging in the archway from the arch apex
    lb = Bag("mid_lamps")
    apex_z = 0.3 + AR["spring"] + 0.85 * math.sqrt((1.2 + 0.5) ** 2 - 0.5 ** 2)
    lp = Vector((AX, AY - 0.1, apex_z - 0.85))
    chain(lb, (AX, AY - 0.1, apex_z - 0.02), lp)
    c = lantern(lb, rnd, lp, s=1.1)
    lamps.append((c, 18.0))
    # ---------------- jetty with a lantern post on the left
    jb = lb
    for k in range(7):
        x = 6.0 + k * 0.55
        jb.begin("wood")
        tube(jb.bm("wood"), [Vector((x, 11.0, -0.6)), Vector((x + rnd.uniform(-0.05, 0.05), 11.0, 0.45 + rnd.uniform(-0.1, 0.15)))],
             [0.06, 0.05], ring=6, bark=0.15)
        jb.end("wood", rnd.random())
        if k < 5:
            for q in range(3):
                jb.begin("wood")
                vs = box(jb.bm("wood"), (x + 0.27, 11.0 + (q - 1) * 0.3, 0.42 + rnd.uniform(-0.03, 0.03)),
                         (0.55, 0.26, 0.05), rot=Matrix.Rotation(rnd.uniform(-0.06, 0.06), 3, "Y"))
                jb.end("wood", rnd.random())
    post = [Vector((9.2, 10.9, 0.4)), Vector((9.25, 10.9, 1.4)), Vector((9.15, 10.9, 2.2))]
    tube(jb.bm("wood"), post, [0.07, 0.06, 0.05], ring=6, bark=0.15)
    tube(jb.bm("iron"), [Vector((9.15, 10.9, 2.1)), Vector((9.45, 10.9, 2.15)), Vector((9.7, 10.9, 2.05))], [0.015] * 3,
         ring=4, bark=0.0)
    c = lantern(jb, rnd, (9.68, 10.9, 2.0), s=0.9)
    lamps.append((c, 10.0))
    # ---------------- trees: hand-placed (x, y, height, lean, stilts, moss, leaves)
    tb = Bag("mid_trees")
    KINDS = dict(
        # bald cypress: tall buttressed trunk, short level boughs high up, long moss
        cypress=dict(trunk_frac=0.68, buttress=1.4, style=dict(spread=(1.2, 1.65), len_ratio=(0.35, 0.6), droop=0.02,
                                                                 depth=2, children=(2, 3), photo=0.03), moss_len=1.5),
        # live-oak: low, wide, sprawling limbs heavy with moss
        oak=dict(trunk_frac=0.3, buttress=0.8, style=dict(spread=(0.8, 1.35), len_ratio=(0.6, 0.85), droop=0.14,
                                                            depth=3, wiggle=0.22), moss_len=1.1),
        # dead snag: bare, twisted, a few broken limbs
        snag=dict(trunk_frac=0.55, buttress=0.7, style=dict(spread=(0.35, 0.9), len_ratio=(0.45, 0.75), droop=0.0,
                                                              depth=3, wiggle=0.28, photo=0.06, children=(1, 2)),
                  moss_len=0.7),
    )
    for (x, y, h, lean, st, moss, lv, kind) in [
        (2.6, 14.0, 4.0, 0.15, 0, 0.4, 0.0, "snag"),
        (12.0, 16.5, 5.0, -0.06, 0, 1.3, 0.8, "cypress"), (16.4, 13.0, 3.2, 0.25, 4, 0.9, 0.6, "oak"),
        (31.6, 25.0, 5.6, 0.04, 0, 1.4, 0.5, "cypress"),
        (36.0, 15.5, 2.8, -0.3, 0, 0.3, 0.0, "snag"),
        (38.8, 19.5, 4.2, 0.12, 0, 1.4, 0.8, "oak"),
        (57.4, 16.0, 4.8, -0.08, 5, 1.2, 0.8, "cypress"), (62.6, 13.5, 3.0, 0.22, 0, 0.5, 0.0, "snag"),
    ]:
        kd = KINDS[kind]
        swamp_tree(tb, rnd, (x, y, 0.0), h, lean=lean, moss=moss, leaves=lv, stilts=st, r0=h * 0.042,
                   leaf_size=h * 0.018, moss_len=kd["moss_len"], buttress=kd["buttress"], trunk_frac=kd["trunk_frac"],
                   style=kd["style"])
    # background trees deep in the mist (bridge to the far layer)
    for i, x in enumerate([7.5, 17.0, 35.5, 52.0, 61.0]):
        swamp_tree(tb, rnd, (x + rnd.uniform(-1, 1), rnd.uniform(29, 33), 0.0), rnd.uniform(3.5, 5.0),
                   lean=rnd.uniform(-0.2, 0.2), moss=1.0, leaves=0.5, stilts=0, r0=0.2,
                   leaf_size=0.09)
    # ---------------- small ruins: broken wall pieces, round stump, fallen column
    sb = Bag("mid_ruins")
    for (x, y, w, h) in []:
        islet(sb, rnd, "rock", (x, y + 0.2, -0.1), w * 0.8, 0.9, 0.25)
        sb.begin("stone")
        prof = []
        n = 9
        for i in range(n + 1):
            xx = -w / 2 + w * i / n
            prof.append((xx, h * (0.55 + 0.45 * math.sin(i * 1.7 + x)) if 0 < i < n else 0.0))
        pts = [(x - w / 2, -0.3)] + [(x + px, max(0.25, pz)) for px, pz in prof[1:-1]] + [(x + w / 2, -0.3)]
        pts = [(px, math.floor(pz / 0.2) * 0.2 if pz > 0.25 else pz) for px, pz in pts]
        # stepped outline
        step = []
        for i, (px, pz) in enumerate(pts):
            if i and 0 < i < len(pts) - 1:
                step.append((px, step[-1][1]))
            step.append((px, pz))
        prism(sb.bm("stone"), step, y - 0.18, y + 0.18)
        sb.end("stone", rnd.random())
    # ---------------- reeds, cattails, lily pads
    for (x, y, h, n) in [(3.0, 8.0, 1.3, 30), (7.0, 6.0, 1.1, 20), (11.0, 9.5, 1.4, 30), (17.5, 10.0, 1.2, 26),
                         (20.0, 17.6, 1.0, 22), (25.2, 18.0, 0.9, 18), (29.5, 12.5, 1.2, 24), (36.0, 10.5, 1.3, 28),
                         (42.0, 14.5, 1.1, 22), (52.5, 12.0, 1.4, 30), (55.5, 9.0, 1.2, 24), (61.0, 10.0, 1.3, 28),
                         (48.0, 6.0, 1.0, 16), (33.0, 7.0, 0.9, 14), (14.0, 4.0, 1.2, 18), (24.0, 5.0, 1.0, 14)]:
        reed_clump(sb, rnd, (x, y, 0.0), h, n=n, spread=0.35, cattails=rnd.randint(1, 4))
    for (x, y, n) in [(6.0, 4.0, 8), (19.5, 8.0, 10), (27.0, 6.0, 7), (38.5, 7.5, 9), (44.5, 9.5, 8),
                      (51.0, 4.5, 10), (59.0, 6.5, 8), (13.5, 7.0, 6)]:
        for k in range(n):
            sb.begin("lily")
            lily_pad(sb.bm("lily"), rnd, (x + rnd.gauss(0, 0.9), y + rnd.gauss(0, 0.6), 0.004), rnd.uniform(0.08, 0.2))
            sb.end("lily", rnd.random())
    # ---------------- fireflies (clustered around the landmarks)
    fireflies(sb, rnd, "firefly", 18, TX - 4, TX + 4, TY - 6, TY - 1, 0.3, 3.5, r=0.014)
    fireflies(sb, rnd, "firefly", 16, AX - 3, AX + 6, AY - 5, AY, 0.3, 3.0, r=0.014)
    fireflies(sb, rnd, "firefly", 30, 0, W, 4, 16, 0.2, 2.2, r=0.012)
    for bag in (rb, lb, tb, sb):
        bag.build(mats)
    for (pnt, pw) in lamps:
        point(pnt, pw, WARM, radius=0.06)
    # ---------------- environment
    water_plane("water", -30, W + 30, -10, 36, 0.0, period=W, fade=(25.0, 34.0), base="#010304", rough=0.05, ripple=0.08)
    key = sun(MOON_DIR, 3.8, hexcol(MOON), angle=0.5)
    key.visible_volume_scatter = False
    shaft_light(SHAFT_DIR, 8.0, hexcol("#bcd8ec"))
    sun(FILL_DIR, 0.35, hexcol("#5f86a8"), angle=8, name="Fill")
    gobo("gobo", -45, W + 45, 24, 75, 18, W, scale=0.55, th=0.45, stretch=1.0)
    fog_volume("fog", -30, W + 30, -4, 40, -0.3, 13, W, color="#a3c2cc", dens=0.02, low=0.09, low_h=0.55,
               patch_scale=0.33, patch_amt=0.6, aniso=0.62, emission="#17303a", emission_strength=0.3, dens_h=4.0)
    wrap_duplicates(W, margin=16.0)



# ============================================================================ NEAR
def ground_mat(name="ground"):
    return stone_mat(name, base="#3a3f33", dark="#0f120e", moss="#33492a", moss_amt=1.0, course=5.0, brick_w=5.0,
                     mortar=0.0, bump=1.0)


def build_near(o):
    W = 102.4
    setup(10240, 1080, samples=o.samples or 32, pct=o.pct, threads=o.threads, exposure=-0.3)
    cam = Cam(3)
    cam.make(W / 2, W)
    world_sky(horizon="#244652", zenith="#050e18", ground="#020406", strength=0.35)
    mats = base_mats()
    mats["ground"] = ground_mat()
    mats["bark"] = bark_mat("bark", base="#26241f", dark="#0b0b09", moss="#2f4524", moss_amt=0.8)
    rnd = random.Random(77)
    lamps = []
    # ---------------- ground bank along the bottom (periodic), with pools
    prof = periodic_profile_local(W, [(3, 0.25), (5, 0.2), (8, 0.15), (13, 0.1), (21, 0.06), (34, 0.03)], 11)
    pools = [(12.5, 2.2), (33.0, 2.6), (56.5, 3.0), (80.0, 2.4), (99.0, 1.8)]

    def gz(x, y):
        h = 0.75 + prof(x)
        for (px, pw) in pools:
            dx = min(abs(x - px), W - abs(x - px))
            h -= 1.1 * math.exp(-(dx / pw) ** 4)
        h += 0.25 * pnoise(x, y, W, 0.7, 0.3)
        t = (y - 0.0) / 3.5
        return h * (1 - 0.25 * t) - 0.35 * max(0.0, t - 0.7)
    gb = Bag("near_ground")
    heightfield(gb, "ground", -30, W + 30, -1.0, 4.0, 1500, 10, gz)
    # ---------------- great swamp trees (trunk positions hand-placed; tops leave the frame)
    tb = Bag("near_trees")
    trees = [  # x, y, height, lean, r0
        (5.5, 2.2, 15.0, 0.06, 0.5), (26.0, 1.6, 13.0, -0.08, 0.42), (47.5, 2.8, 16.0, 0.1, 0.55),
        (70.5, 1.8, 14.0, -0.05, 0.46), (90.0, 2.5, 12.5, 0.12, 0.38),
    ]
    tree_pts = []
    for (x, y, h, lean, r0) in trees:
        pts, br, tips = swamp_tree(tb, rnd, (x, y, gz(x, y) - 0.1), h, lean=lean, moss=0.8, leaves=0.9, stilts=0,
                                   r0=r0, trunk_frac=0.72, leaf_size=0.16, moss_len=0.55, buttress=1.2, moss_w=0.035,
                                   moss_minz=8.6,
                                   style=dict(spread=(1.15, 1.6), droop=0.04, wiggle=0.14, seg=0.35, min_r=0.03,
                                              len_ratio=(0.5, 0.8), photo=0.02))
        tree_pts.append(pts)
    # thin saplings / dead snags between
    for (x, y, h) in [(15.5, 1.0, 5.0), (37.0, 0.9, 4.2), (60.0, 1.2, 5.5), (83.0, 0.8, 4.0), (98.5, 1.3, 4.8)]:
        swamp_tree(tb, rnd, (x, y, gz(x, y) - 0.1), h, lean=rnd.uniform(-0.25, 0.25), moss=0.5, leaves=0.4,
                   r0=0.09, trunk_frac=0.55, leaf_size=0.12, buttress=0.5, moss_w=0.025, moss_len=0.6)
    tobs = tb.build(mats)
    # ivy climbing the big trunks
    surf = SurfaceBVH([tobs["bark"]])
    ib = Bag("near_ivy")
    for (x, y, h, lean, r0) in trees:
        for k in range(10):
            st = Vector((x + rnd.uniform(-r0, r0) * 1.6, y - r0 * 1.4, gz(x, y) + rnd.uniform(0.0, 0.5)))
            ivy_crawl(ib, rnd, surf, st, steps=int(rnd.uniform(30, 90)), step=0.12, up_bias=0.9, leaf=0.17,
                      density=1.8, branch=0.08, wander=0.35, max_gap=0.6, off=0.04)
    # ---------------- hanging vines & moss curtains from the top edge
    vb = Bag("near_vines")
    for i in range(34):
        x = (i + rnd.uniform(-0.3, 0.3)) * W / 34
        top = 11.6
        L = rnd.uniform(0.8, 2.2) if rnd.random() < 0.8 else rnd.uniform(2.2, 3.4)
        if rnd.random() < 0.35:
            vb.begin("moss")
            spanish_moss(vb.bm("moss"), rnd, (x, rnd.uniform(0.5, 3.0), top - rnd.uniform(0.6, 1.2)), L * 0.7,
                         width=0.035, strands=rnd.randint(10, 20), sway=0.12)
            vb.end("moss", rnd.random())
        else:
            p = Vector((x, rnd.uniform(0.3, 2.5), top))
            pts = [p.copy()]
            lb = vb.bm("ivy")
            n = int(L / 0.12)
            ph = rnd.uniform(0, 6)
            for j in range(n):
                p = p + Vector((math.sin(j * 0.3 + ph) * 0.03, 0, -0.12))
                pts.append(p.copy())
                for q in range(2):
                    vb.begin("ivy")
                    card(lb, p + rand_dir(rnd) * 0.06, (Vector((0, -1, 0)) + rand_dir(rnd) * 0.6).normalized(),
                         (Vector((0, 0, -1)) + rand_dir(rnd) * 0.5).normalized(), 0.15 * rnd.uniform(0.6, 1.2) *
                         (1 - 0.4 * j / n), K.IVY, cup=0.1)
                    vb.end("ivy", rnd.random())
            tube(vb.bm("ivystem"), pts, [0.012] * len(pts), ring=4, bark=0.0, cap=False)
    # leafy canopy masses along the very top (dark, broken by gaps)
    for i in range(60):
        x = rnd.uniform(0, W)
        if any(abs(x - c) < 2.0 for c in (16, 37, 60, 82)) and rnd.random() < 0.7:
            continue  # open sky gaps for the moon shafts
        c = Vector((x, rnd.uniform(0.5, 3.0), rnd.uniform(10.0, 11.4)))
        for k in range(240):
            q = c + Vector((rnd.gauss(0, 0.9), rnd.gauss(0, 0.35), rnd.gauss(0, 0.28)))
            vb.begin("treeleaf")
            card(vb.bm("treeleaf"), q, (Vector((0, -1, 0)) + rand_dir(rnd) * 0.7).normalized(),
                 (Vector((0, 0, -1)) + rand_dir(rnd) * 0.7).normalized(), rnd.uniform(0.13, 0.24), K.LANCE, aspect=1.3)
            vb.end("treeleaf", rnd.random())
    # ---------------- ruined balustrade + a wall niche
    sb = Bag("near_stone")
    bx0, bx1 = 38.5, 45.5
    by = 0.9
    bz = gz((bx0 + bx1) / 2, by) - 0.05
    balustrade(sb, rnd, "stone2", bx0, bx1, by, bz, h=1.05, spacing=0.3, broken=[(41.8, 43.4)])
    for xx in (bx0 - 0.25, bx1 + 0.25):
        sb.begin("stone2")
        box(sb.bm("stone2"), (xx, by, bz + 0.65), (0.5, 0.5, 1.3))
        box(sb.bm("stone2"), (xx, by, bz + 1.35), (0.62, 0.62, 0.12))
        sb.end("stone2", rnd.random())
    # urn on the right pier
    lathe(sb.bm("stone2"), (bx1 + 0.25, by, bz + 1.41), [(0.12, 0), (0.08, 0.08), (0.2, 0.25), (0.22, 0.35), (0.12, 0.5),
                                                       (0.17, 0.55), (0.0, 0.56)], segs=16)
    # fallen balusters
    for k in range(3):
        p = Vector((42.0 + k * 0.5, by - 0.4 - k * 0.15, bz + 0.1))
        sb.begin("stone2")
        lathe(sb.bm("stone2"), (0, 0, 0), [(0.07, 0), (0.1, 0.2), (0.05, 0.45), (0.07, 0.5)], segs=10, cap_top=True,
              cap_bot=True)
        sb.end("stone2", rnd.random())
    # ---------------- lantern posts (crooked) with warm lanterns
    lb = Bag("near_lamps")
    for (x, y, h, lean) in [(18.5, 1.2, 3.4, 0.1), (bx1 + 0.25, by, 0.0, 0.0), (62.0, 1.0, 3.0, -0.12),
                            (86.0, 1.4, 3.6, 0.08)]:
        if h == 0.0:
            hook = Vector((x + 0.45, y, bz + 2.9))
            tube(lb.bm("iron"), [Vector((x, y, bz + 1.4)), Vector((x + 0.05, y, bz + 2.5)), Vector((x + 0.1, y, bz + 3.0)),
                                 Vector((x + 0.45, y, bz + 3.0))], [0.03, 0.025, 0.02, 0.018], ring=5, bark=0.0)
        else:
            z0 = gz(x, y) - 0.3
            pts = [Vector((x + math.sin(lean * t * 3) * 0.4, y, z0 + h * t)) for t in (0, 0.25, 0.5, 0.75, 1.0)]
            lb.begin("wood")
            tube(lb.bm("wood"), pts, [0.11, 0.1, 0.09, 0.08, 0.07], ring=7, bark=0.2)
            lb.end("wood", rnd.random())
            top = pts[-1]
            d = 1 if lean <= 0 else -1
            arm = [top + Vector((0, 0, -0.15)), top + Vector((d * 0.35, 0, 0.0)), top + Vector((d * 0.65, 0, -0.05))]
            tube(lb.bm("wood"), arm, [0.05, 0.045, 0.04], ring=5, bark=0.15)
            hook = arm[-1] + Vector((0, 0, -0.05))
        c = lantern(lb, rnd, hook - Vector((0, 0, 0.12)), s=1.6)
        chain(lb, hook, hook - Vector((0, 0, 0.12)))
        lamps.append(c)
        # moss on the lamp arm
        lb.begin("moss")
        spanish_moss(lb.bm("moss"), rnd, hook + Vector((-0.2 * (1 if lean <= 0 else -1), 0, 0)), 0.8, width=0.06)
        lb.end("moss", rnd.random())
    # ---------------- reeds, ferns, lily pads along the bank
    for i in range(70):
        x = rnd.uniform(0, W)
        y = rnd.uniform(0.0, 2.5)
        reed_clump(sb, rnd, (x, y, gz(x, y)), rnd.uniform(1.0, 2.0), n=rnd.randint(10, 26), spread=0.35,
                   cattails=rnd.randint(0, 3))
    for i in range(40):
        x = rnd.uniform(0, W)
        y = rnd.uniform(0.0, 2.0)
        sb.begin("reed")
        fern_(sb.bm("reed"), rnd, Vector((x, y, gz(x, y))), rnd.uniform(0.7, 1.3))
        sb.end("reed", rnd.random())
    for (px, pw) in pools:
        for k in range(int(pw * 8)):
            x = px + rnd.gauss(0, pw * 0.4)
            sb.begin("lily")
            lily_pad(sb.bm("lily"), rnd, (x, rnd.uniform(0.0, 2.5), -0.3), rnd.uniform(0.15, 0.32))
            sb.end("lily", rnd.random())
    fireflies(sb, rnd, "firefly", 50, 0, W, -0.5, 2.0, 1.0, 4.5, r=0.025)
    for ob in gb.build(mats).values():
        ob["no_wrap"] = True
    for bag in (ib, vb, sb, lb):
        bag.build(mats)
    for c in lamps:
        point(c, 40.0, WARM, radius=0.08)
    water_plane("water", -30, W + 30, -6, 8, -0.3, period=W, base="#010203", rough=0.06, ripple=0.06)
    key = sun(MOON_DIR, 3.4, hexcol(MOON), angle=0.6)
    key.visible_volume_scatter = False
    shaft_light(SHAFT_DIR, 6.0, hexcol("#bcd8ec"))
    gobo("gobo", -45, W + 45, 8, 60, 18, W, scale=0.5, th=0.47, stretch=1.0)
    sun(FILL_DIR, 0.3, hexcol("#5f86a8"), angle=8, name="Fill")
    fog_volume("fog", -30, W + 30, -3, 6, -0.4, 12.5, W, color="#a3c2cc", dens=0.007, low=0.05, low_h=0.6,
               z_water=-0.3, patch_scale=0.4, patch_amt=0.85, aniso=0.62, emission="#162a34", emission_strength=0.25,
               dens_h=5.0)
    wrap_duplicates(W, margin=16.0)


def fern_(bm, rnd, base, size):
    """Arching fern fronds with paired leaflets (facing the camera)."""
    for f in range(rnd.randint(5, 8)):
        side = rnd.uniform(-1, 1)
        d = Vector((side * 0.9, rnd.uniform(-0.3, 0.3), 1.0)).normalized()
        p = base.copy()
        L = size * rnd.uniform(0.7, 1.1)
        steps = 10
        for st in range(steps):
            d = (d + Vector((side * 0.06, 0, -0.17))).normalized()
            q = p + d * L / steps
            ll = L * 0.2 * math.sin(math.pi * (st + 1) / (steps + 1)) + 0.01
            sd = d.cross(Vector((0, 1, 0))).normalized()
            for sg in (-1, 1):
                ld = (sd * sg + d * 0.5 + Vector((0, 0, -0.2))).normalized()
                card(bm, q, Vector((0, -1, 0)), ld, ll, K.LANCE, aspect=1.6)
            p = q


# ============================================================================ FRONT
def build_front(o):
    W, H = 25.6, 4.2
    sc = setup(2560, 420, samples=o.samples or 32, pct=o.pct, threads=o.threads)
    cam = Cam(0)
    cam.make(W / 2, W, height=H)
    world_sky(horizon="#16303a", zenith="#050c14", ground="#010203", strength=0.25)
    dark = leaf_mat("frontleaf", "#020303", "#050a07", trans="#1d3a3c", trans_amt=0.35, rough=0.5, spec=0.5)
    mats = dict(f=dark, g=matte_mat("fground", "#020302", rough=0.9), cattail=matte_mat("fcat", "#030202"))
    rnd = random.Random(5)
    bag = Bag("front")
    gfb = Bag("front_ground")
    prof = periodic_profile_local(W, [(2, 0.08), (3, 0.06), (7, 0.05), (13, 0.03), (29, 0.015)], 2)
    heightfield(gfb, "g", -8, W + 8, -0.5, 0.5, 800, 2, lambda x, y: 0.28 + prof(x) - abs(y) * 0.2)
    # solid silhouette fill under the bank down past the frame bottom
    b = gfb.begin("g")
    xs = [-8 + (W + 16) * i / 800 for i in range(801)]
    top = [b.verts.new((x, -0.45, 0.28 + prof(x) - 0.09)) for x in xs]
    bot = [b.verts.new((x, -0.45, -1.0)) for x in xs]
    for i in range(800):
        b.faces.new((bot[i], bot[i + 1], top[i + 1], top[i]))
    gfb.end("g", 0.5)
    fb = bag.bm("f")
    # dense swamp grass along the whole strip with taller clumps at chosen spots
    tall = [(1.5, 1.0), (6.8, 1.4), (11.0, 0.8), (15.2, 1.6), (20.4, 1.1), (24.0, 0.9)]
    for i in range(1400):
        x = rnd.uniform(-0.5, W + 0.5)
        boost = sum(a * math.exp(-((x - c) / 0.9) ** 2) for c, a in tall)
        h = rnd.uniform(0.25, 0.75) * (1 + boost * 1.3)
        bag.begin("f")
        reed(fb, rnd, Vector((x, rnd.uniform(-0.4, 0.4), 0.15)), h, lean=rnd.gauss(0, 0.25),
             w=h * rnd.uniform(0.02, 0.035), bend=0.5)
        bag.end("f", rnd.random())
    # reeds with cattails
    for (c, a) in tall:
        for k in range(int(10 * a)):
            x = c + rnd.gauss(0, 0.4)
            bag.begin("f")
            reed(fb, rnd, Vector((x, rnd.uniform(-0.3, 0.3), 0.1)), rnd.uniform(1.6, 2.9) * a, lean=rnd.gauss(0, 0.12),
                 w=0.025, bend=0.3)
            bag.end("f", rnd.random())
        for k in range(rnd.randint(1, 3)):
            cattail(bag, rnd, (c + rnd.gauss(0, 0.3), 0.0, 0.1), rnd.uniform(2.0, 3.0) * a, stem_key="f", head_key="cattail")
    # ferns
    for x in (3.6, 9.4, 17.6, 22.2):
        bag.begin("f")
        fern_(fb, rnd, Vector((x, 0.0, 0.2)), rnd.uniform(1.0, 1.5))
        bag.end("f", rnd.random())
    # arrowhead / lily leaves on arching stalks
    for x in (5.2, 13.2, 19.0):
        for k in range(rnd.randint(3, 5)):
            base = Vector((x + rnd.gauss(0, 0.25), 0, 0.15))
            top = base + Vector((rnd.uniform(-0.5, 0.5), rnd.uniform(-0.2, 0.2), rnd.uniform(0.6, 1.2)))
            tube(fb, [base, base.lerp(top, 0.5) + Vector((0, 0, 0.05)), top], [0.018, 0.014, 0.01], ring=4, bark=0.0)
            nrm = (Vector((0, -1, 0)) + rand_dir(rnd) * 0.5).normalized()
            bag.begin("f")
            card(fb, top, nrm, (Vector((rnd.uniform(-0.6, 0.6), 0, 1))).normalized(), rnd.uniform(0.35, 0.55),
                 [(0, -0.3), (0.3, -0.15), (0.42, 0.2), (0.3, 0.6), (0, 1.0), (-0.3, 0.6), (-0.42, 0.2), (-0.3, -0.15),
                  (-0.08, -0.05)], cup=0.1)
            bag.end("f", rnd.random())
    bag.build(mats)
    for ob in gfb.build(mats).values():
        ob["no_wrap"] = True
    # back light (moon from behind) for a faint cool rim, very little fill
    sun((0.45, -0.75, -0.45), 4.0, hexcol("#bfe0ff"), angle=1.0)
    sun((0.0, 0.5, -0.8), 0.15, hexcol("#4d6f8a"), angle=10, name="Fill")
    wrap_duplicates(W, margin=3.0)


# ============================================================================ post / export / review
def _load(name, pct):
    from PIL import Image
    f = os.path.join(SCR, f"{name}{'' if pct == 100 else '_p%d' % pct}_post.png")
    if not os.path.exists(f):
        f = os.path.join(SCR, f"{name}{'' if pct == 100 else '_p%d' % pct}.png")
    if not os.path.exists(f):
        return None
    im = Image.open(f).convert("RGBA")
    w, h = SIZES[name]
    if im.size != (w, h):
        im = im.resize((w, h), Image.LANCZOS)
    return im


def postprocess(name, path):
    """Bloom on emissive highlights (lanterns/windows/fireflies/moon) + gentle
    alpha cleanup; returns path of the processed PNG."""
    from PIL import Image, ImageFilter
    import numpy as np
    im = Image.open(path).convert("RGBA")
    a = np.asarray(im).astype(np.float32) / 255.0
    rgb, al = a[..., :3], a[..., 3:4]
    lum = rgb.max(axis=2, keepdims=True)
    thr = 0.62 if name != "sky" else 0.8
    hi = np.clip((lum - thr) / (1 - thr), 0, 1) * rgb * al
    hi_im = Image.fromarray((np.clip(hi, 0, 1) * 255).astype(np.uint8))
    blo = np.zeros_like(rgb)
    scale = im.size[1] / 1080.0
    for rad, k in ((6, 0.5), (22, 0.45), (60, 0.35)):
        b = np.asarray(hi_im.filter(ImageFilter.GaussianBlur(rad * scale))).astype(np.float32) / 255.0
        blo += b * k
    # warm-tint the bloom slightly
    blo *= np.array([1.0, 0.93, 0.82], dtype=np.float32)
    prem = rgb * al + blo
    bl = blo.max(axis=2, keepdims=True)
    al2 = np.clip(al + bl * (1 - al), 0, 1)
    out = np.where(al2 > 1e-4, prem / np.maximum(al2, 1e-4), 0)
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
    dst = os.path.join(FG if name == "front" else BG, f"mire_{name}.webp")
    im.save(dst, "WEBP", quality=88, method=6)
    old = dst[:-5] + ".png"
    if os.path.exists(old):
        os.remove(old)
    print("[mire] exported", dst, im.size, im.mode)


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
        fa = fr.copy()
        fa.putalpha(fa.getchannel("A").point(lambda v: int(v * 0.95)))
        while x < VW:
            out.alpha_composite(fa, (int(x), VH - 420 + 9)) if x >= 0 else out.alpha_composite(
                fa.crop((int(-x), 0, fa.width, 420)), (0, VH - 420 + 9))
            x += fr.width
    return out.convert("RGB")


def composites(pct=100):
    L = {n: _load(n, pct) for n in SIZES}
    os.makedirs(REVIEW, exist_ok=True)
    # camX in game px over the level (length 10200): start, tower, middle, archway, end/wrap
    shots = dict(a_start=0, b_tower=2840, c_between=5200, d_arch=7800, e_end=10200)
    paths = []
    for k, cx in shots.items():
        im = compose_view(L, cx)
        p = os.path.join(REVIEW, f"mire_{k}.jpg")
        im.save(p, quality=90)
        paths.append(p)
    # half-size contact sheet of all shots
    from PIL import Image
    th = [Image.open(p).resize((960, 540), Image.LANCZOS) for p in paths]
    sheet = Image.new("RGB", (1920, 540 * 3), (0, 0, 0))
    for i, t in enumerate(th):
        sheet.paste(t, ((i % 2) * 960, (i // 2) * 540))
    sheet.save(os.path.join(REVIEW, "mire_sheet.jpg"), quality=88)
    print("[mire] composites:", paths)

# ============================================================================ render driver
def render_to(path, border=None):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    r = bpy.context.scene.render
    if border:
        r.use_border = True
        r.use_crop_to_border = True
        r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = border
    r.filepath = path
    t = time.time()
    if r.film_transparent and any(ob.name.startswith('fog') for ob in bpy.context.scene.objects):
        K.render_clean_alpha(path, alpha_samples=ALPHA_SAMPLES)
    else:
        bpy.ops.render.render(write_still=True)
    dt = time.time() - t
    print(f"[mire] rendered {path} in {dt:.0f}s", flush=True)
    return dt


ALPHA_SAMPLES = 16
BUILDERS = {"sky": build_sky, "far": build_far, "mid": build_mid, "near": build_near, "front": build_front}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("layers", nargs="*", default=[])
    ap.add_argument("--pct", type=int, default=100)
    ap.add_argument("--samples", type=int, default=0)
    ap.add_argument("--threads", type=int, default=3)
    ap.add_argument("--border", type=str, default="")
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
        border = tuple(map(float, o.border.split(","))) if o.border else None
        times[name] = render_to(out, border)
        if o.pct == 100 and not border and not o.no_export:
            export(name, out)
        elif not border:
            postprocess(name, out)
    if "comp" in layers:
        composites(o.pct)
    print("[mire] times", times)


if __name__ == "__main__":
    main()
