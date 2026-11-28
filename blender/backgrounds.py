"""Parallax background layers for every Mosswing level, rendered with Cycles.

Each level gets:
  <lvl>_sky.png   1920x1080  static sky (gradient, sun/moon, rays, clouds, stars)
  <lvl>_far.png   2560x1080  seamless, transparent  (distant mountains / floating isles)
  <lvl>_mid.png   2560x1080  seamless, transparent  (hills + forest)
  <lvl>_near.png  2560x1080  seamless, transparent  (dark close forest)

Seamless tiling: every ridge line is a sum of sines with integer periods and
every prop near an edge is duplicated one period away, so x=0 and x=W match.
"""
import math
import random
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *  # noqa

import bmesh
from mathutils import Vector, Matrix
import flora

W = 25.6   # layer width in Blender units (100 px / unit)
H = 10.8
SKY_W = 19.2

LEVELS = {
    "amber": dict(
        sky_top="#1d1532", sky_mid="#6e3a5c", horizon="#f3a35c", haze="#ffd29a", sun="#fff2cf",
        sun_pos=(0.70, 0.40), sun_r=0.55, stars=0.0, clouds=0.9,
        fog="#ea9b63", far="#b05f69", mid="#5b2d45", near="#22121d", rim="#ffcf8a",
        flora="forest", glow=None,
    ),
    "mire": dict(
        sky_top="#030912", sky_mid="#0e2c3b", horizon="#3d8d88", haze="#8fd6c4", sun="#eafff8",
        sun_pos=(0.30, 0.62), sun_r=0.42, stars=1.0, clouds=0.5,
        fog="#4a9c94", far="#2a6670", mid="#11384a", near="#05171d", rim="#a2ffe2",
        flora="mire", glow="#ffc46b",
    ),
    "rose": dict(
        sky_top="#272146", sky_mid="#7b5b91", horizon="#f6c0b4", haze="#fff0e4", sun="#fffaf2",
        sun_pos=(0.55, 0.30), sun_r=0.65, stars=0.25, clouds=1.0,
        fog="#efb1ad", far="#b88aa7", mid="#6b4467", near="#29162f", rim="#ffd8e4",
        flora="blossom", glow="#ffe9f2",
    ),
}


# ====================================================================== SKY
def build_sky(name, cfg):
    reset_scene(1920, 1080, samples=12, transparent=False)
    ortho_camera(SKY_W / 2, H / 2, SKY_W)
    bm = bmesh.new()
    v = [bm.verts.new(p) for p in ((0, 0, 0), (SKY_W, 0, 0), (SKY_W, 0, H), (0, 0, H))]
    bm.faces.new(v)
    plane = mesh_object("Sky", bm)

    mat = new_mat("SkyMat")
    nb = NB(mat)
    geo = nb.n("ShaderNodeNewGeometry")
    sep = nb.n("ShaderNodeSeparateXYZ")
    nb.l(geo.outputs["Position"], sep.inputs[0])
    t = nb.math("DIVIDE", sep.outputs[2], H)
    grad = nb.ramp(t, [
        (0.0, hexcol(cfg["haze"])),
        (0.22, hexcol(cfg["horizon"])),
        (0.55, hexcol(cfg["sky_mid"])),
        (1.0, hexcol(cfg["sky_top"])),
    ])

    sx, sz = cfg["sun_pos"][0] * SKY_W, cfg["sun_pos"][1] * H
    dx = nb.math("SUBTRACT", sep.outputs[0], sx)
    dz = nb.math("SUBTRACT", sep.outputs[2], sz)
    d = nb.math("SQRT", nb.math("ADD", nb.math("MULTIPLY", dx, dx), nb.math("MULTIPLY", dz, dz)))
    r = cfg["sun_r"]
    mr = nb.n("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP")
    nb.l(d, mr.inputs["Value"])
    mr.inputs["From Min"].default_value = r
    mr.inputs["From Max"].default_value = r * 0.93
    disc = mr.outputs["Result"]
    # wide glow: 1/(1+(d*k)^2)
    glow = nb.math("DIVIDE", 1.0, nb.math("ADD", 1.0, nb.math("POWER", nb.math("MULTIPLY", d, 0.9), 2.0)))
    glow_tight = nb.math("DIVIDE", 1.0, nb.math("ADD", 1.0, nb.math("POWER", nb.math("MULTIPLY", d, 2.6), 2.0)))

    # god rays: noise around the sun angle, (cos a, sin a) avoids the atan seam
    ang = nb.math("ARCTAN2", dz, dx)
    comb = nb.n("ShaderNodeCombineXYZ")
    nb.l(nb.math("MULTIPLY", nb.math("COSINE", ang), 3.0), comb.inputs[0])
    nb.l(nb.math("MULTIPLY", nb.math("SINE", ang), 3.0), comb.inputs[1])
    rn = nb.n("ShaderNodeTexNoise")
    rn.inputs["Scale"].default_value = 2.2
    rn.inputs["Detail"].default_value = 1.0
    nb.l(comb.outputs[0], rn.inputs["Vector"])
    rays = nb.math("POWER", nb.math("MULTIPLY", rn.outputs["Fac"], 1.55, clamp=True), 4.0)
    rays = nb.math("MULTIPLY", rays, nb.math("DIVIDE", 1.0, nb.math("ADD", 1.0, nb.math("MULTIPLY", d, 0.35))))
    rays = nb.math("MULTIPLY", rays, 0.2)

    # clouds: stretched noise, thresholded, confined to a band
    cv = nb.n("ShaderNodeCombineXYZ")
    nb.l(nb.math("MULTIPLY", sep.outputs[0], 0.22), cv.inputs[0])
    nb.l(nb.math("MULTIPLY", sep.outputs[2], 1.1), cv.inputs[1])
    cv.inputs[2].default_value = hash(name) % 97
    cn = nb.n("ShaderNodeTexNoise")
    cn.inputs["Scale"].default_value = 1.6
    cn.inputs["Detail"].default_value = 6.0
    cn.inputs["Roughness"].default_value = 0.62
    nb.l(cv.outputs[0], cn.inputs["Vector"])
    cloud = nb.ramp(cn.outputs["Fac"], [(0.5, (0, 0, 0, 1)), (0.68, (1, 1, 1, 1))])
    band = nb.ramp(t, [(0.25, (0, 0, 0, 1)), (0.45, (1, 1, 1, 1)), (0.8, (1, 1, 1, 1)), (0.98, (0, 0, 0, 1))])
    cloud = nb.math("MULTIPLY", nb.math("MULTIPLY", cloud, band), cfg["clouds"])
    cloud_col = nb.mix_rgb(glow, hexcol(cfg["sky_mid"]), hexcol(cfg["haze"]))
    cloud_col = nb.mix_rgb(0.35, cloud_col, hexcol(cfg["sky_top"]))

    # stars
    vor = nb.n("ShaderNodeTexVoronoi")
    vor.inputs["Scale"].default_value = 38.0
    vc = nb.n("ShaderNodeCombineXYZ")
    nb.l(nb.math("DIVIDE", sep.outputs[0], H), vc.inputs[0])
    nb.l(t, vc.inputs[1])
    nb.l(vc.outputs[0], vor.inputs["Vector"])
    star = nb.math("SUBTRACT", 1.0, nb.math("MULTIPLY", vor.outputs["Distance"], 22.0, clamp=True))
    star = nb.math("POWER", star, 3.0)
    starmask = nb.ramp(t, [(0.35, (0, 0, 0, 1)), (0.85, (1, 1, 1, 1))])
    star = nb.math("MULTIPLY", nb.math("MULTIPLY", star, starmask), cfg["stars"])
    star = nb.math("MULTIPLY", star, nb.math("SUBTRACT", 1.0, cloud, clamp=True))

    col = nb.mix_rgb(cloud, grad, cloud_col)
    sun = hexcol(cfg["sun"])
    hz = hexcol(cfg["haze"])
    col = nb.mix_rgb(nb.math("MULTIPLY", glow, 0.55), col, hz, blend="ADD")
    col = nb.mix_rgb(nb.math("MULTIPLY", glow_tight, 0.5), col, sun, blend="ADD")
    col = nb.mix_rgb(rays, col, hz, blend="ADD")
    col = nb.mix_rgb(star, col, (1, 1, 1, 1), blend="ADD")
    col = nb.mix_rgb(disc, col, sun)
    nb.finish(nb.emission(col, 1.0))
    plane.data.materials.append(mat)
    render(os.path.join(OUT, "bg", f"{name}_sky.png"))


# ====================================================================== LAYERS
# Per-level foliage colours (sRGB hex) layered on top of the fog/base palette.
EXTRA = {
    "amber": dict(leaf="#6a3f2a", moss="#9a8a4a", cap="#8a3a3a", grass="#7a4a2a", trans="#ffb070"),
    "mire": dict(leaf="#1d4a44", moss="#6f9a6a", cap="#2f5f5a", grass="#1e4a44", trans="#8fffd8"),
    "rose": dict(leaf="#b0607e", moss="#c08aa0", cap="#7a3a5e", grass="#6a3a58", trans="#ffd0dc"),
}

LAYER_SPEC = {
    #          fog   bottom  depth   rim
    "far":   (0.50, 0.40, 0.050, 0.15),
    "mid":   (0.20, 0.50, 0.040, 0.35),
    "near":  (0.03, 0.25, 0.025, 0.55),
    "front": (0.00, 0.00, 0.000, 0.70),
}


def layer_mat(name, cfg, base_hex, which, kind="solid", trans_hex=None, height=H):
    """Lit material (real lights) blended into the level fog.

    fog = layer fog + quadratic ground haze + depth along +Y + painterly noise.
    Leaves mix in a translucent lobe so the backlight glows through them, and a
    thin fresnel rim gives the classic backlit-silhouette edge."""
    fog_amt, bottom_fog, depth_fog, rim_amt = LAYER_SPEC[which]
    mat = new_mat(name)
    nb = NB(mat)
    nfac, sep = periodic_noise(nb, W, scale=0.35, detail=6.0)
    t = nb.math("DIVIDE", sep.outputs[2], height)
    low = nb.math("POWER", nb.math("SUBTRACT", 1.0, nb.math("MULTIPLY", t, 1.6), clamp=True), 2.0)
    fog = nb.math("ADD", fog_amt, nb.math("MULTIPLY", low, bottom_fog))
    fog = nb.math("ADD", fog, nb.math("MULTIPLY", nb.math("ADD", sep.outputs[1], 2.0), depth_fog))
    fog = nb.math("ADD", fog, nb.math("MULTIPLY", nb.math("SUBTRACT", nfac, 0.5), 0.12), clamp=True)

    if kind == "glow":
        shaded = nb.emission(hexcol(base_hex), 4.0)
        nb.finish(shaded)
        return mat
    p = nb.n("ShaderNodeBsdfPrincipled")
    p.inputs["Base Color"].default_value = hexcol(base_hex)
    p.inputs["Roughness"].default_value = 0.85
    shaded = p.outputs[0]
    if kind == "leaf":
        tr = nb.n("ShaderNodeBsdfTranslucent")
        tr.inputs[0].default_value = hexcol(trans_hex or cfg["rim"])
        mx = nb.n("ShaderNodeMixShader")
        mx.inputs[0].default_value = 0.45
        nb.l(shaded, mx.inputs[1])
        nb.l(tr.outputs[0], mx.inputs[2])
        shaded = mx.outputs[0]
    lw = nb.n("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.35
    rim = nb.math("MULTIPLY", nb.math("POWER", lw.outputs["Facing"], 4.0), rim_amt)
    rim = nb.math("MULTIPLY", rim, nb.math("ADD", 0.4, nfac))
    add = nb.n("ShaderNodeAddShader")
    nb.l(shaded, add.inputs[0])
    nb.l(nb.emission(hexcol(cfg["rim"]), rim), add.inputs[1])
    mix = nb.n("ShaderNodeMixShader")
    nb.l(fog, mix.inputs[0])
    nb.l(add.outputs[0], mix.inputs[1])
    nb.l(nb.emission(hexcol(cfg["fog"]), 1.0), mix.inputs[2])
    nb.finish(mix.outputs[0])
    return mat


def mix_hex(a, b, t):
    a = [int(a.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)]
    b = [int(b.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)]
    return "#" + "".join(f"{int(x + (y - x) * t):02x}" for x, y in zip(a, b))


def setup_lights(cfg, strength=1.0):
    s = bpy.context.scene
    bg = s.world.node_tree.nodes["Background"]
    bg.inputs[0].default_value = hexcol(cfg["fog"])
    bg.inputs[1].default_value = 0.45 * strength
    sx = cfg["sun_pos"][0] - 0.5
    # key: low sun behind the scene, shining toward the camera -> rims and glowing leaves
    add_light("SUN", (0, 20, 10), rot=(math.radians(-70), 0, math.radians(-25 * sx * 2)),
              energy=4.5 * strength, color=hexcol(cfg["sun"]), size=4)
    # soft front fill so bark isn't pure black
    add_light("SUN", (0, -20, 10), rot=(math.radians(55), 0, 0), energy=0.5 * strength,
              color=hexcol(cfg["sky_mid"]), size=20)


def periodic(rnd, x, fn):
    """Run fn(rnd, x) and, near the tile edges, again one period away (seamless)."""
    margin = 3.5
    state = rnd.getstate()
    for xx in [x] + ([x + W] if x < margin else []) + ([x - W] if x > W - margin else []):
        rnd.setstate(state)
        fn(rnd, xx)


def grass_line(bm, rnd, ground, density, hmin, hmax, ys=(-1.5, 1.5), z_off=-0.04):
    n = int(W * density)
    for i in range(n):
        x = rnd.uniform(0, W)
        h = rnd.uniform(hmin, hmax)
        lean = rnd.uniform(-0.7, 0.7)
        y = rnd.uniform(*ys)
        for xx in (x, x - W, x + W):
            if -1 < xx < W + 1:
                flora.grass_blade(bm, random.Random(i), Vector((xx, y, ground(xx) + z_off)), h, lean=lean)


def build_layer(name, cfg, which):
    ex = EXTRA[name]
    res_y = 420 if which == "front" else 1080
    hh = res_y / 100
    reset_scene(2560, res_y, samples=48 if which != "far" else 32, transparent=True)
    ortho_camera(W / 2, hh / 2, W)
    setup_lights(cfg, 1.0 if which != "front" else 0.6)
    seed = sum(map(ord, name + which)) * 7
    rnd = random.Random(seed)
    flora_kind = cfg["flora"]
    bms = {k: bmesh.new() for k in ("ground", "wood", "leaf", "moss", "cap", "glow", "rock")}
    lights = []
    base = {"far": cfg["far"], "mid": cfg["mid"], "near": cfg["near"], "front": "#0b0709"}[which]
    if which == "front":
        base = mix_hex(cfg["near"], "#000000", 0.55)

    def ground_poly(fn, y):
        bm = bms["ground"]
        steps = 512
        top = [bm.verts.new((-1 + (W + 2) * i / steps, y, fn(-1 + (W + 2) * i / steps))) for i in range(steps + 1)]
        bot = [bm.verts.new((v.co.x, y, -2)) for v in top]
        for i in range(steps):
            bm.faces.new((bot[i], bot[i + 1], top[i + 1], top[i]))

    if which == "far":
        r1 = periodic_profile(W, [(1, 0.9), (2, 0.6), (3, 0.35), (5, 0.25), (9, 0.12), (17, 0.06), (31, 0.03)], seed)
        r2 = periodic_profile(W, [(1, 0.6), (3, 0.5), (4, 0.3), (7, 0.18), (13, 0.08), (29, 0.03)], seed + 1)
        g1 = lambda x: 6.0 + r1(x)
        g2 = lambda x: 4.5 + r2(x)
        ground_poly(g1, 6.0)
        ground_poly(g2, 3.0)
        if flora_kind != "blossom":
            # ridgeline forests: hundreds of tiny modelled pines / dead trees
            for g, y, cnt, hr in ((g1, 5.5, 260, (0.25, 0.5)), (g2, 2.5, 200, (0.35, 0.75))):
                for i in range(cnt):
                    x = rnd.uniform(0, W)
                    h = rnd.uniform(*hr)
                    if flora_kind == "forest":
                        periodic(rnd, x, lambda r, xx: flora.pine_tree(bms["wood"], bms["leaf"], r,
                                 Vector((xx, y, g(xx) - 0.05)), h, sparse=True))
                    else:
                        periodic(rnd, x, lambda r, xx: flora.dead_tree(bms["wood"], None, r,
                                 Vector((xx, y, g(xx) - 0.05)), h * 1.3, moss=False))
        if flora_kind == "mire":
            for i in range(4):
                x = (i + rnd.uniform(0.2, 0.8)) * W / 4
                h = rnd.uniform(2.0, 3.2)

                def spire(r, xx, h=h):
                    pts = [Vector((xx + math.sin(k * 0.7) * 0.05, 3.5, 3.6 + h * k / 8)) for k in range(9)]
                    flora.tube(bms["rock"], pts, [0.42 - 0.2 * k / 8 for k in range(9)], ring=8, bark=0.25)
                    flora.rock(bms["rock"], r, pts[-1] + Vector((0, 0, 0.3)), 0.45, squash=1.4)
                    for k in range(3):
                        flora.hanging_moss(bms["moss"], r, pts[-1] + Vector((r.uniform(-.3, .3), -0.5, 0)), r.uniform(0.6, 1.5))
                periodic(rnd, x, spire)
        if flora_kind == "blossom":
            for i in range(7):
                x = (i + rnd.uniform(0.15, 0.85)) * W / 7
                z = rnd.uniform(6.8, 9.0)
                rr = rnd.uniform(0.45, 0.95)
                periodic(rnd, x, lambda r, xx: flora.floating_isle(bms["rock"], bms["wood"], bms["leaf"], bms["leaf"],
                                                                   bms["moss"], r, Vector((xx, 1.0, z)), rr, "petal"))
            for g, y, cnt in ((g2, 2.5, 160),):
                for i in range(cnt):
                    x = rnd.uniform(0, W)
                    periodic(rnd, x, lambda r, xx: flora.broadleaf_tree(bms["wood"], bms["leaf"], bms["leaf"], r,
                             Vector((xx, y, g(xx) - 0.05)), r.uniform(0.4, 0.8), style="blossom",
                             leaf_density=0.25, with_roots=False))

    elif which == "mid":
        rg = periodic_profile(W, [(1, 0.5), (2, 0.4), (4, 0.25), (7, 0.12), (15, 0.05), (37, 0.02)], seed)
        g = lambda x: 2.6 + rg(x)
        ground_poly(g, 1.5)
        n = 26
        for i in range(n):
            x = (i + rnd.uniform(0, 1)) * W / n
            y = rnd.uniform(-1.0, 1.5)
            h = rnd.uniform(1.8, 3.4)
            if flora_kind == "forest":
                if rnd.random() < 0.55:
                    fn = lambda r, xx, h=h, y=y: flora.pine_tree(bms["wood"], bms["leaf"], r, Vector((xx, y, g(xx))), h)
                else:
                    fn = lambda r, xx, h=h, y=y: flora.broadleaf_tree(bms["wood"], bms["leaf"], bms["leaf"], r,
                                                                       Vector((xx, y, g(xx))), h * 0.9, leaf_density=0.55)
            elif flora_kind == "mire":
                c = rnd.random()
                if c < 0.45:
                    fn = lambda r, xx, h=h, y=y: flora.dead_tree(bms["wood"], bms["moss"], r, Vector((xx, y, g(xx))), h)
                elif c < 0.75:
                    fn = lambda r, xx, h=h, y=y: flora.mangrove(bms["wood"], bms["leaf"], bms["leaf"], r,
                                                                 Vector((xx, y, g(xx))), h * 0.9)
                else:
                    fn = lambda r, xx, h=h, y=y: [flora.grass_blade(bms["leaf"], r, Vector((xx + r.gauss(0, .25), y, g(xx))),
                                                                    r.uniform(0.6, 1.3), lean=r.uniform(-.3, .3)) for _ in range(25)]
            else:
                if rnd.random() < 0.75:
                    fn = lambda r, xx, h=h, y=y: flora.broadleaf_tree(bms["wood"], bms["leaf"], bms["leaf"], r,
                                                                       Vector((xx, y, g(xx))), h, style="blossom",
                                                                       leaf_shape="petal", leaf_density=0.55)
                else:
                    fn = lambda r, xx, h=h, y=y: flora.pine_tree(bms["wood"], bms["leaf"], r, Vector((xx, y, g(xx))), h * 1.1)
            periodic(rnd, x, fn)
        grass_line(bms["leaf"], rnd, g, 90, 0.08, 0.25)
        for i in range(18):
            x = rnd.uniform(0, W)
            periodic(rnd, x, lambda r, xx: flora.rock(bms["rock"], r, Vector((xx, r.uniform(-1, 1), g(xx) - 0.05)),
                                                      r.uniform(0.12, 0.35)))
        if flora_kind == "mire":
            for i in range(50):
                x, z = rnd.uniform(0, W), rnd.uniform(2.2, 5.5)
                for xx in (x, x - W, x + W):
                    flora.lumpy_blob(bms["glow"], Vector((xx, -1.5, z)), 0.03, rnd, subdiv=1, rough=0)
        if flora_kind == "blossom":
            for i in range(120):
                x, z = rnd.uniform(0, W), rnd.uniform(1.5, 8.5)
                for xx in (x, x - W, x + W):
                    flora.leaf_card(bms["leaf"], Vector((xx, -1.8, z)), Vector((rnd.uniform(-1, 1), -1, rnd.uniform(-1, 1))).normalized(),
                                    Vector((rnd.uniform(-1, 1), 0, 1)).normalized(), 0.06, "petal")

    elif which == "near":
        rg = periodic_profile(W, [(1, 0.35), (3, 0.3), (5, 0.18), (11, 0.08), (23, 0.04), (47, 0.02)], seed)
        g = lambda x: 1.3 + rg(x)
        ground_poly(g, 1.0)
        n = {"forest": 10, "mire": 10, "blossom": 7}[flora_kind]
        for i in range(n):
            x = (i + rnd.uniform(0.1, 0.9)) * W / n
            y = rnd.uniform(-0.5, 0.8)
            c = rnd.random()
            if flora_kind == "forest":
                if c < 0.3:
                    fn = lambda r, xx, y=y: flora.mushroom(bms["wood"], bms["cap"], r, Vector((xx, y, g(xx))),
                                                           r.uniform(1.4, 2.6), cap_r=r.uniform(0.8, 1.3))
                elif c < 0.6:
                    fn = lambda r, xx, y=y: flora.pine_tree(bms["wood"], bms["leaf"], r, Vector((xx, y, g(xx))), r.uniform(6, 9))
                else:
                    fn = lambda r, xx, y=y: flora.broadleaf_tree(bms["wood"], bms["leaf"], bms["leaf"], r,
                                                                 Vector((xx, y, g(xx))), r.uniform(5, 7.5))
            elif flora_kind == "mire":
                if c < 0.45:
                    fn = lambda r, xx, y=y: flora.dead_tree(bms["wood"], bms["moss"], r, Vector((xx, y, g(xx))), r.uniform(5, 8))
                elif c < 0.75:
                    fn = lambda r, xx, y=y: flora.mangrove(bms["wood"], bms["leaf"], bms["leaf"], r,
                                                           Vector((xx, y, g(xx))), r.uniform(4, 6))
                else:
                    def fn(r, xx, y=y):
                        # crooked lantern post with a real point light
                        pts = [Vector((xx + math.sin(k * 0.9) * 0.06, y - 0.6, g(xx) - 0.3 + k * 0.3)) for k in range(9)]
                        flora.tube(bms["wood"], pts, [0.07 - 0.004 * k for k in range(9)], ring=6, bark=0.2)
                        top = pts[-1]
                        arm = [top, top + Vector((0.25, 0, 0.1)), top + Vector((0.45, 0, 0.05))]
                        flora.tube(bms["wood"], arm, [0.035, 0.03, 0.025], ring=5)
                        lamp = arm[-1] + Vector((0, 0, -0.3))
                        flora.lumpy_blob(bms["glow"], lamp, 0.13, r, squash=1.3, subdiv=2, rough=0.05)
                        flora.hanging_moss(bms["moss"], r, top, 0.7)
                        lights.append(lamp.copy())
                        for _ in range(30):
                            flora.grass_blade(bms["leaf"], r, Vector((xx + r.gauss(0, .3), y, g(xx))), r.uniform(.4, 1.2))
            else:
                if c < 0.65:
                    fn = lambda r, xx, y=y: flora.broadleaf_tree(bms["wood"], bms["leaf"], bms["leaf"], r,
                                                                 Vector((xx, y, g(xx))), r.uniform(5.5, 7.5),
                                                                 style="blossom", leaf_shape="petal", clump_scale=0.85)
                else:
                    fn = lambda r, xx, y=y: flora.mushroom(bms["wood"], bms["cap"], r, Vector((xx, y, g(xx))),
                                                           r.uniform(1.2, 2.0), cap_r=r.uniform(0.7, 1.0))
            periodic(rnd, x, fn)
        for i in range(14):
            x = rnd.uniform(0, W)
            periodic(rnd, x, lambda r, xx: flora.fern(bms["leaf"], r, Vector((xx, r.uniform(-1.2, 0), g(xx) - 0.05)),
                                                      r.uniform(0.6, 1.1)))
        for i in range(14):
            x = rnd.uniform(0, W)
            periodic(rnd, x, lambda r, xx: flora.rock(bms["rock"], r, Vector((xx, r.uniform(-1.5, 0.5), g(xx) - 0.1)),
                                                      r.uniform(0.15, 0.45)))
        grass_line(bms["leaf"], rnd, g, 140, 0.12, 0.4, ys=(-2.0, 1.0))
        if flora_kind == "blossom":
            for i in range(70):
                x, z = rnd.uniform(0, W), rnd.uniform(1.5, 9.5)
                for xx in (x, x - W, x + W):
                    flora.leaf_card(bms["leaf"], Vector((xx, -2.5, z)),
                                    Vector((rnd.uniform(-1, 1), -1, rnd.uniform(-1, 1))).normalized(),
                                    Vector((rnd.uniform(-1, 1), 0, 1)).normalized(), 0.09, "petal")

    else:  # front: very close, near-black ground cover, drawn over the gameplay
        rg = periodic_profile(W, [(1, 0.25), (2, 0.2), (5, 0.15), (9, 0.08), (19, 0.04)], seed)
        g = lambda x: 0.55 + rg(x)
        ground_poly(g, 0.0)
        for i in range(26):
            x = rnd.uniform(0, W)
            c = rnd.random()
            if c < 0.55:
                periodic(rnd, x, lambda r, xx: flora.fern(bms["leaf"], r, Vector((xx, r.uniform(-1, 0), g(xx) - 0.1)),
                                                          r.uniform(1.2, 2.4)))
            elif c < 0.8:
                periodic(rnd, x, lambda r, xx: flora.grass_tuft(bms["leaf"], r, Vector((xx, 0, g(xx) - 0.1)),
                                                                r.uniform(0.9, 2.2), blades=22))
            elif flora_kind == "forest":
                periodic(rnd, x, lambda r, xx: flora.mushroom(bms["wood"], bms["cap"], r, Vector((xx, -0.5, g(xx))),
                                                              r.uniform(0.6, 1.2), cap_r=r.uniform(0.35, 0.6)))
            elif flora_kind == "mire":
                periodic(rnd, x, lambda r, xx: [flora.grass_blade(bms["leaf"], r, Vector((xx + r.gauss(0, .2), 0, g(xx))),
                                                                  r.uniform(1.5, 3.2), lean=r.uniform(-.25, .25),
                                                                  width=0.05) for _ in range(9)])
            else:
                periodic(rnd, x, lambda r, xx: flora.rock(bms["rock"], r, Vector((xx, 0, g(xx))), r.uniform(0.3, 0.6)))
        grass_line(bms["leaf"], rnd, g, 120, 0.2, 0.6, ys=(-1, 1), z_off=-0.08)

    # ---------------------------------------------------------------- materials
    mats = {
        "ground": layer_mat("ground", cfg, base, which, height=hh),
        "rock": layer_mat("rock", cfg, mix_hex(base, "#000000", 0.1), which, height=hh),
        "wood": layer_mat("wood", cfg, mix_hex(base, "#000000", 0.15), which, height=hh),
        "leaf": layer_mat("leaf", cfg, mix_hex(base, ex["leaf"], 0.35 if which != "front" else 0.12), which,
                          kind="leaf", trans_hex=mix_hex(ex["trans"], "#000000", 0.25 if which != "front" else 0.7), height=hh),
        "moss": layer_mat("moss", cfg, mix_hex(base, ex["moss"], 0.5), which, kind="leaf", trans_hex=ex["trans"], height=hh),
        "cap": layer_mat("cap", cfg, mix_hex(base, ex["cap"], 0.45 if which != "front" else 0.15), which, kind="leaf",
                         trans_hex=ex["trans"], height=hh),
        "glow": layer_mat("glow", cfg, cfg["glow"] or cfg["sun"], which, kind="glow", height=hh),
    }
    for k, bm in bms.items():
        if not len(bm.verts):
            bm.free()
            continue
        ob = mesh_object(f"{which}_{k}", bm)
        shade_smooth(ob)
        ob.data.materials.append(mats[k])
    for pos in lights:
        for xx in (pos.x, pos.x - W, pos.x + W):
            add_light("POINT", (xx, pos.y - 0.4, pos.z), energy=60, color=hexcol(cfg["glow"]), size=0.2)

    folder = "fg" if which == "front" else "bg"
    render(os.path.join(OUT, folder, f"{name}_{which}.png"))


def build(levels=None, layers=("sky", "far", "mid", "near", "front")):
    for name, cfg in LEVELS.items():
        if levels and name not in levels:
            continue
        for which in layers:
            if which == "sky":
                build_sky(name, cfg)
            else:
                build_layer(name, cfg, which)


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    L = ("sky", "far", "mid", "near", "front")
    build(levels=[a for a in args if a in LEVELS] or None, layers=[a for a in args if a in L] or L)
