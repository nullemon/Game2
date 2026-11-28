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
MOON_DIR = (0.72, -0.3, -0.56)


# ============================================================================ SKY
def build_sky(o):
    Wd, H = 19.2, 10.8
    setup(1920, 1080, samples=o.samples or 64, pct=o.pct, transparent=False, threads=o.threads)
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
    sel = nb.math("GREATER_THAN", sc.outputs[1], 0.72)
    star = nb.math("MULTIPLY", nb.math("MULTIPLY", star, sel), nb.math("ADD", 0.15, nb.math("MULTIPLY", bright, 3.0)))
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
    nb.finish(nb.emission(col, 1.0))
    me.materials.append(mat)
    # ---------------- cloud deck: real volume, back-lit by a lamp at the moon
    def cloud_slab(name, y0, y1, z0, z1, scale, thresh, dens, stretch, seed, bandlo, bandhi, col="#c9d9e6"):
        bmc = bmesh.new()
        bmesh.ops.create_cube(bmc, size=1.0)
        for v in bmc.verts:
            v.co = Vector((-3 if v.co.x < 0 else Wd + 3, y0 if v.co.y < 0 else y1, z0 if v.co.z < 0 else z1))
        mec = bpy.data.meshes.new(name)
        bmc.to_mesh(mec)
        bmc.free()
        ob = bpy.data.objects.new(name, mec)
        bpy.context.scene.collection.objects.link(ob)
        m = new_mat(name)
        nb = NB(m)
        tc = nb.n("ShaderNodeTexCoord")
        sp = nb.n("ShaderNodeSeparateXYZ")
        nb.l(tc.outputs["Object"], sp.inputs[0])
        cv = nb.n("ShaderNodeCombineXYZ")
        nb.l(nb.math("MULTIPLY", sp.outputs[0], 1.0 / stretch), cv.inputs[0])
        nb.l(nb.math("MULTIPLY", sp.outputs[1], 0.6), cv.inputs[1])
        nb.l(sp.outputs[2], cv.inputs[2])
        # domain warp for billowy shapes
        wn = nb.n("ShaderNodeTexNoise")
        wn.inputs["Scale"].default_value = scale * 1.3
        wn.inputs["Detail"].default_value = 2
        nb.l(cv.outputs[0], wn.inputs["Vector"])
        warped = nb.n("ShaderNodeVectorMath", operation="ADD")
        nb.l(cv.outputs[0], warped.inputs[0])
        sc2 = nb.n("ShaderNodeVectorMath", operation="SCALE")
        nb.l(wn.outputs["Color"], sc2.inputs[0])
        sc2.inputs["Scale"].default_value = 0.55
        nb.l(sc2.outputs[0], warped.inputs[1])
        n = nb.n("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = 8
        n.inputs["Roughness"].default_value = 0.62
        n.noise_dimensions = "4D"
        n.inputs["W"].default_value = seed
        nb.l(warped.outputs[0], n.inputs["Vector"])
        tz = nb.math("DIVIDE", sp.outputs[2], H)
        band = nb.ramp(tz, [(bandlo - 0.08, (0, 0, 0, 1)), (bandlo, (1, 1, 1, 1)), (bandhi, (1, 1, 1, 1)),
                            (bandhi + 0.1, (0, 0, 0, 1))])
        # vertical profile inside slab: flatter bottoms
        dd = nb.math("SUBTRACT", n.outputs["Fac"], thresh)
        dd = nb.math("MULTIPLY", nb.math("MAXIMUM", dd, 0.0), dens)
        sepb = nb.n("ShaderNodeSeparateColor")
        nb.l(band, sepb.inputs[0])
        dd = nb.math("MULTIPLY", dd, sepb.outputs[0])
        v = nb.n("ShaderNodeVolumePrincipled")
        v.inputs["Color"].default_value = hexcol(col)
        v.inputs["Anisotropy"].default_value = 0.62
        nb.l(dd, v.inputs["Density"])
        nb.l(v.outputs[0], nb.out.inputs["Volume"])
        mec.materials.append(m)
        return ob

    cloud_slab("clouds_hi", 4, 9, 4.5, H + 2, 0.55, 0.5, 9.0, 3.2, 1.7, 0.5, 0.95)
    cloud_slab("clouds_lo", 10, 16, -1, 6.5, 0.45, 0.47, 7.0, 4.0, 5.3, 0.12, 0.5, col="#b7cad6")
    # lamp behind the clouds at the moon (silver linings), weak cool sun for the rest
    point((mx, 20, mz), 60000, hexcol("#dcecff"), radius=0.8, name="MoonLamp")
    sun((0.35, 0.6, -0.4), 0.6, hexcol("#7d9cb8"), angle=4, name="SkyFill")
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
    me.materials.append(emissive_grad("mtnmat", "#1c4450", "#2d5d68", 2.2, 0.0))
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
    bpy.ops.render.render(write_still=True)
    dt = time.time() - t
    print(f"[mire] rendered {path} in {dt:.0f}s", flush=True)
    return dt


BUILDERS = {"sky": build_sky}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("layers", nargs="*", default=[])
    ap.add_argument("--pct", type=int, default=100)
    ap.add_argument("--samples", type=int, default=0)
    ap.add_argument("--threads", type=int, default=3)
    ap.add_argument("--border", type=str, default="")
    ap.add_argument("--no-export", action="store_true")
    o = ap.parse_args()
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
    if "comp" in layers:
        composites(o.pct)
    print("[mire] times", times)


if __name__ == "__main__":
    main()
