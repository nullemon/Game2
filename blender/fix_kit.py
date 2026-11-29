"""Mosswing silhouette art, second pass (Blender / Cycles).

Rebuilds pieces that still looked placeholder or off-direction:
  stars      ui/star_full.png, ui/star_empty.png   light glowing *through* cracks, no outer haze
  panel      ui/panel.png                          a root-woven hollow-log slab with light peeking through
  orbs       sprites/orb_*.png                     dark smoked glass, softly glowing symbol inside
  props      sprites/stone.png crate.png boulder.png thornwheel.png lantern.png
  strips     sprites/grass_strip.png hang_strip.png hang_a/b/c.png   edge dressing (seamless strips)

  /tmp/claude-0/bvenv/bin/python blender/fix_kit.py [group ...] [--preview]
All black forms share the UI kit's look (blender/ui_art_lib.py): organic edges, thin neutral rim.
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa
import bmesh
from mathutils import Vector, Matrix, noise

from common import ROOT, render, hexcol, NB, new_mat, mesh_object, shade_smooth, link
from ui_art_lib import (PX, setup, lights_back, light, rounded_rect, star_pts, circle_pts, shape, organic, tendril, curl,
                        finish_bm, mat_ink, RIM, INK)
import flora

UI = os.path.join(ROOT, "game", "assets", "ui")
SPR = os.path.join(ROOT, "game", "assets", "sprites")
ARGS = [a for a in sys.argv[1:] if not a.startswith("--")]
PREVIEW = "--preview" in sys.argv
SAMPLES = 16 if PREVIEW else 64
PREV = "/tmp/claude-0/fix_prev"
WARM = "#fff0dc"   # warm-neutral light (not orange, not gold)


def out(folder, name):
    if PREVIEW:
        os.makedirs(PREV, exist_ok=True)
        return os.path.join(PREV, name)
    return os.path.join(folder, name)


# ------------------------------------------------------------------ materials
def mat_ink_relief(name, rim=0.5, bump=0.25, scale=6.0, lift=0.0):
    """Ink with a low-contrast bark/stone relief (bump) so big dark areas aren't flat."""
    mat = new_mat(name)
    nb = NB(mat)
    p = nb.n("ShaderNodeBsdfPrincipled")
    tex = nb.n("ShaderNodeTexNoise")
    tex.inputs["Scale"].default_value = scale
    tex.inputs["Detail"].default_value = 10.0
    tex.inputs["Roughness"].default_value = 0.6
    geo = nb.n("ShaderNodeNewGeometry")
    nb.l(geo.outputs["Position"], tex.inputs["Vector"])
    col = nb.mix_rgb(tex.outputs["Fac"], hexcol("#040404"), hexcol("#121212"))
    nb.l(col, p.inputs["Base Color"])
    p.inputs["Roughness"].default_value = 0.6
    b = nb.n("ShaderNodeBump")
    b.inputs["Strength"].default_value = bump
    nb.l(tex.outputs["Fac"], b.inputs["Height"])
    nb.l(b.outputs["Normal"], p.inputs["Normal"])
    lw = nb.n("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.3
    edge = nb.math("POWER", lw.outputs["Facing"], 4.0)
    p.inputs["Emission Color"].default_value = hexcol(RIM)
    nb.l(nb.math("ADD", nb.math("MULTIPLY", edge, rim), lift), p.inputs["Emission Strength"])
    nb.finish(p.outputs[0])
    return mat


def mat_emit(name, color, strength):
    mat = new_mat(name)
    nb = NB(mat)
    nb.finish(nb.emission(hexcol(color), strength))
    return mat


def mat_cracked_light(name, strength=6.0, core=1.0, rim=1.2, base="#060606"):
    """Black star whose light shines *through*: thin voronoi cracks + a warm core."""
    mat = new_mat(name)
    nb = NB(mat)
    p = nb.n("ShaderNodeBsdfPrincipled")
    p.inputs["Base Color"].default_value = hexcol(base)
    p.inputs["Roughness"].default_value = 0.5
    geo = nb.n("ShaderNodeNewGeometry")
    vor = nb.n("ShaderNodeTexVoronoi")
    vor.feature = "DISTANCE_TO_EDGE"
    vor.inputs["Scale"].default_value = 4.5
    vor.inputs["Randomness"].default_value = 0.9
    nb.l(geo.outputs["Position"], vor.inputs["Vector"])
    crack = nb.math("SUBTRACT", 1.0, nb.math("MULTIPLY", vor.outputs["Distance"], 22.0, clamp=True))
    crack = nb.math("POWER", crack, 3.0)
    # cracks are brighter toward the middle (light comes from the core)
    sep = nb.n("ShaderNodeSeparateXYZ")
    nb.l(geo.outputs["Position"], sep.inputs[0])
    r = nb.math("SQRT", nb.math("ADD", nb.math("MULTIPLY", sep.outputs[0], sep.outputs[0]), nb.math("MULTIPLY", sep.outputs[2], sep.outputs[2])))
    centre = nb.math("SUBTRACT", 1.0, nb.math("MULTIPLY", r, 3.4, clamp=True))
    glow = nb.math("ADD", nb.math("MULTIPLY", crack, nb.math("MULTIPLY", centre, 1.4)), nb.math("MULTIPLY", nb.math("POWER", centre, 2.0), core))
    lw = nb.n("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.3
    edge = nb.math("POWER", lw.outputs["Facing"], 3.0)
    # light through the cracks (warm-neutral) + a crisp neutral rim
    em_col = nb.mix_rgb(nb.math("MULTIPLY", edge, 1.0), hexcol("#ffd9ae"), hexcol(RIM))
    nb.l(em_col, p.inputs["Emission Color"])
    nb.l(nb.math("ADD", nb.math("MULTIPLY", glow, strength), nb.math("MULTIPLY", edge, rim)), p.inputs["Emission Strength"])
    nb.finish(p.outputs[0])
    return mat


def mat_smoked_glass(name, tint, rim=1.6):
    """Dark smoked glass (like the jelly): near-black, glossy coat, tinted fresnel rim."""
    mat = new_mat(name)
    nb = NB(mat)
    p = nb.n("ShaderNodeBsdfPrincipled")
    p.inputs["Base Color"].default_value = hexcol("#0a0d10")
    p.inputs["Roughness"].default_value = 0.08
    p.inputs["Coat Weight"].default_value = 1.0
    p.inputs["Coat Roughness"].default_value = 0.03
    p.inputs["Alpha"].default_value = 0.93
    lw = nb.n("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.25
    edge = nb.math("POWER", lw.outputs["Facing"], 2.5)
    p.inputs["Emission Color"].default_value = hexcol(tint)
    nb.l(nb.math("MULTIPLY", edge, rim), p.inputs["Emission Strength"])
    nb.finish(p.outputs[0])
    return mat


def mat_inner_haze(name, tint, strength=1.2, alpha=0.35):
    """Soft tinted haze inside the orb, denser toward the middle."""
    mat = new_mat(name)
    nb = NB(mat)
    lw = nb.n("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.5
    centre = nb.math("POWER", nb.math("SUBTRACT", 1.0, lw.outputs["Facing"]), 2.0)
    a = nb.math("MULTIPLY", centre, alpha, clamp=True)
    em = nb.emission(hexcol(tint), strength)
    tr = nb.n("ShaderNodeBsdfTransparent")
    mx = nb.n("ShaderNodeMixShader")
    nb.l(a, mx.inputs[0])
    nb.l(tr.outputs[0], mx.inputs[1])
    nb.l(em, mx.inputs[2])
    nb.finish(mx.outputs[0])
    return mat


def sphere(name, r_px, mat, loc=(0, 0, 0), subdiv=4):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=r_px * PX, matrix=Matrix.Translation(Vector(loc)))
    ob = mesh_object(name, bm)
    shade_smooth(ob)
    ob.data.materials.append(mat)
    return ob


def P(x, z, y=0.0):
    return Vector((x * PX, y, z * PX))


# ====================================================================== stars
def build_stars():
    for full in (True, False):
        setup(128, 128, SAMPLES)
        if full:
            mat = mat_cracked_light("lit", strength=6.0, core=0.55, rim=1.5)
        else:
            mat = new_mat("dim")
            nbd = NB(mat)
            pd = nbd.n("ShaderNodeBsdfPrincipled")
            pd.inputs["Base Color"].default_value = hexcol("#242424")
            pd.inputs["Roughness"].default_value = 0.7
            lwd = nbd.n("ShaderNodeLayerWeight"); lwd.inputs["Blend"].default_value = 0.3
            pd.inputs["Emission Color"].default_value = hexcol("#5a5a5a")
            nbd.l(nbd.math("ADD", 0.22, nbd.math("MULTIPLY", nbd.math("POWER", lwd.outputs["Facing"], 3.0), 1.4)), pd.inputs["Emission Strength"])
            nbd.finish(pd.outputs[0])
        st = shape("star", [star_pts(52, 24, seed=1)], 16, 5, mat)
        organic(st, voxel_px=0.8, disp_px=1.4, scale=0.2, seed=5)
        lights_back(scale=0.5, power=1.3 if full else 0.9)
        if not full:
            light('AREA', (0, -3.0, 1.0), (0, 0, 0), 25, "#d7d9db", size=3)
        render(out(UI, "star_full.png" if full else "star_empty.png"))


# ====================================================================== panel
def build_panel():
    W = H = 640
    setup(W, H, SAMPLES)
    mat = mat_ink_relief("slab", rim=0.7, bump=0.55, scale=2.6)
    root_mat = mat_ink("roots", rim=0.8, rim_pow=3.5)
    rnd = random.Random(7)
    # a few knot-holes where light peeks through (in the 9-slice corner/edge zones so they don't stretch)
    holes_at = []
    holes = [[[x + hx * PX, z + hz * PX] for x, z in circle_pts(hr, 24, seed=int(hx) % 13, wobble=1.0)] for hx, hz, hr in holes_at]
    slab = shape("slab", [rounded_rect(556, 524, 80, seed=13, wobble=26.0, chips=18, step=4)] + holes, 34, 11, mat)
    slab.location.z = 0.1
    organic(slab, voxel_px=1.5, disp_px=4.0, scale=0.4, seed=4)
    for hx, hz, hr in holes_at:   # the light behind each hole
        sphere(f"peek{hx}", hr * 2.2, mat_emit(f"pk{hx}", WARM, 5.0), loc=(hx * PX, 0.3, hz * PX + 0.1), subdiv=2)
    # gnarled root border: thick strands that wind along the rim, over and under it
    bm = bmesh.new()
    hw, hh = 292, 276
    for k in range(3):
        pts = []
        n = 120
        for i in range(n + 1):
            t = i / n
            per = t * 4
            side = int(per) % 4
            f = per - int(per)
            if side == 0: x, z = -hw + 2 * hw * f, hh
            elif side == 1: x, z = hw, hh - 2 * hh * f
            elif side == 2: x, z = hw - 2 * hw * f, -hh
            else: x, z = -hw, -hh + 2 * hh * f
            wob = noise.noise(Vector((t * 9 + k * 3.1, k, 0))) * 14 + math.sin(t * 46 + k * 2) * 6
            inward = 1 if side in (0, 3) else -1
            braid = math.sin(t * 2 * math.pi * 26 + k * 2 * math.pi / 3) * 7
            depth = math.cos(t * 2 * math.pi * 26 + k * 2 * math.pi / 3) * 0.06
            off = wob * 0.5 + braid
            x += (off if side in (1, 3) else 0) * inward
            z += (off if side in (0, 2) else 0) * inward
            pts.append((x, z + 10, depth))
        n_ = len(pts)
        tube_pts = [P(x, z, -0.2 + d) for x, z, d in pts]
        flora.tube(bm, tube_pts, [(7.0 + 1.5 * math.sin(i * 0.3 + k)) * PX for i in range(n_)], ring=8, bark=0.25, cap=False, seed=k)
    # knotted root balls at the corners
    for cx_, cz_ in ((-hw, hh + 10), (hw, hh + 10), (hw, -hh + 10), (-hw, -hh + 10)):
        flora.lumpy_blob(bm, P(cx_, cz_, -0.22), 20 * PX, rnd, squash=0.85, subdiv=3, rough=0.35, freq=2.2)
    # hanging tendrils off the bottom corners and a couple mid-bottom (short, so stretching is harmless)
    for x, L in ((-270, 52), (-244, 30), (-214, 40), (226, 46), (258, 34), (-30, 18), (64, 22)):
        tendril(bm, curl(x, -262, rnd.uniform(-8, 8), -L, n=10, seed=x % 31), 3.0, 0.6, y=-0.04)
    # a sprig of tiny leaves on one top corner (black, not green)
    for i in range(6):
        flora.leaf_card(bm, P(-262 + i * 6, 274 + rnd.uniform(-3, 5), -0.08), Vector((rnd.uniform(-.3, .3), -1, rnd.uniform(-.2, .2))).normalized(),
                        Vector((rnd.uniform(-1, 0.2), 0, 1)).normalized(), rnd.uniform(0.09, 0.15), "oval")
    finish_bm("border", bm, root_mat)
    lights_back(scale=2.0, power=1.0)
    render(out(UI, "panel.png"))


# ====================================================================== orbs
ORBS = {
    "clone": "#fff3e6",   # warm white
    "grow": "#a6e6a0",    # soft green
    "shrink": "#c2a8f5",  # soft violet
    "fast": "#9fe6f2",    # soft cyan
    "slow": "#f2a8be",    # soft rose
}


def orb_symbol(kind, bm):
    """Glowing symbol geometry inside the orb (pixel coords around the centre)."""
    if kind == "clone":       # three little seeds/jellies
        for x, z, r in ((-18, -8, 11), (18, -8, 11), (0, 16, 12)):
            bmesh.ops.create_icosphere(bm, subdivisions=3, radius=r * PX, matrix=Matrix.Translation(P(x, z, -0.05)))
    elif kind == "grow":      # a sprout: stem + two leaves
        flora.tube(bm, [P(0, -26 + i * 6, -0.05) for i in range(8)], [2.4 * PX] * 8, ring=6, bark=0.0)
        for sgn in (-1, 1):
            flora.leaf_card(bm, P(0, 10, -0.06), Vector((0, -1, 0)), Vector((sgn * 0.9, 0, 0.5)).normalized(), 0.22, "oval")
            flora.leaf_card(bm, P(0, 10, -0.04), Vector((0, 1, 0)), Vector((sgn * 0.9, 0, 0.5)).normalized(), 0.22, "oval")
    elif kind == "shrink":    # a tiny seed with arrows pointing in
        bmesh.ops.create_icosphere(bm, subdivisions=3, radius=7 * PX, matrix=Matrix.Translation(P(0, 0, -0.05)))
        for a in range(4):
            ang = a * math.pi / 2 + math.pi / 4
            ux, uz = math.cos(ang), math.sin(ang)
            flora.tube(bm, [P(ux * 32, uz * 32, -0.05), P(ux * 16, uz * 16, -0.05)], [2.2 * PX, 2.2 * PX], ring=6, bark=0.0)
            for s in (-1, 1):
                bx, bz = ux * 16 + (-uz * s) * 6 + ux * 6, uz * 16 + (ux * s) * 6 + uz * 6
                flora.tube(bm, [P(ux * 16, uz * 16, -0.05), P(bx, bz, -0.05)], [2.0 * PX, 2.0 * PX], ring=6, bark=0.0)
    elif kind == "fast":      # wind streaks
        for k, (z, L) in enumerate(((14, 44), (0, 56), (-14, 40))):
            pts = [P(-L / 2 + L * t / 10, z + math.sin(t * 0.7 + k) * 3, -0.05) for t in range(11)]
            pts += [P(L / 2 + 6 * math.sin(a), z + 6 - 6 * math.cos(a), -0.05) for a in (0.8, 1.6, 2.4)]
            flora.tube(bm, pts, [2.4 * PX] * len(pts), ring=6, bark=0.0)
    else:                     # slow: a snail-shell spiral
        pts = []
        for i in range(60):
            t = i / 59
            a = t * math.pi * 4.2
            r = 4 + 26 * t
            pts.append(P(math.cos(a) * r, math.sin(a) * r, -0.05))
        flora.tube(bm, pts, [2.6 * PX] * len(pts), ring=6, bark=0.0)


def build_orbs():
    for kind, tint in ORBS.items():
        setup(160, 160, SAMPLES)
        sphere("glass", 60, mat_smoked_glass("glass", tint, rim=1.8))
        sphere("haze", 50, mat_inner_haze("haze", tint, strength=1.3, alpha=0.38), loc=(0, -0.02, 0))
        bm = bmesh.new()
        orb_symbol(kind, bm)
        ob = mesh_object("sym", bm)
        shade_smooth(ob)
        ob.data.materials.append(mat_emit("sym", tint, 3.2))
        ob.location.y = -0.62    # in front of the glass surface so it reads clearly
        lights_back(scale=0.7, power=0.9)
        light('AREA', (-1.2, -3.0, 1.6), (0, 0, 0), 60, "#e9eef2", size=1.2)   # specular glint
        render(out(SPR, f"orb_{kind}.png"))


# ====================================================================== props
def build_stone():
    setup(256, 256, SAMPLES)
    mat = mat_ink_relief("stone", rim=0.6, bump=0.35, scale=5.0)
    blk = shape("blk", [rounded_rect(236, 236, 18, seed=5, wobble=5.0, chips=10, step=3)], 40, 6, mat)
    organic(blk, voxel_px=1.0, disp_px=3.2, scale=0.3, seed=8)
    # a carved rune line that glows dimly
    bm = bmesh.new()
    flora.tube(bm, [P(0, -62, -0.21), P(2, -10, -0.21), P(0, 62, -0.21)], [1.7 * PX] * 3, ring=6, bark=0.0)
    for z, L in ((40, 30), (8, 24)):
        for sg in (-1, 1):
            flora.tube(bm, [P(1, z - 10, -0.21), P(sg * L * 0.6, z + 4, -0.21), P(sg * L, z + 16, -0.21)], [1.5 * PX] * 3, ring=6, bark=0.0)
    flora.tube(bm, [P(-16, -62, -0.21), P(0, -48, -0.21), P(16, -62, -0.21)], [1.5 * PX] * 3, ring=6, bark=0.0)
    r = mesh_object("rune", bm)
    r.data.materials.append(mat_emit("rune", "#c9d9de", 0.45))
    rnd = random.Random(3)
    vines = bmesh.new()
    for x in (-96, -70, 40, 88):
        tendril(vines, curl(x, 118, rnd.uniform(-6, 6), -rnd.uniform(40, 120), n=12, seed=x % 23), 3.0, 0.7, y=-0.23)
    for i in range(14):
        x = rnd.choice((-96, -70, 40, 88)) + rnd.uniform(-8, 8)
        flora.leaf_card(vines, P(x, rnd.uniform(10, 110), -0.24), Vector((0, -1, 0)), Vector((rnd.uniform(-1, 1), 0, -0.5)).normalized(), rnd.uniform(0.06, 0.1), "oval")
    finish_bm("vines", vines, mat_ink("vine", rim=0.8))
    lights_back(scale=1.0)
    render(out(SPR, "stone.png"))


def build_crate():
    setup(192, 192, SAMPLES)
    mat = mat_ink("branch", rim=0.75)
    bm = bmesh.new()
    rnd = random.Random(11)
    # lashed bundle of branches: horizontal logs stacked, two vertical posts, cross lashing
    for i, z in enumerate((-72, -44, -16, 12, 40, 70)):
        x0, x1 = -88 - rnd.uniform(0, 8), 88 + rnd.uniform(0, 8)
        tilt = rnd.uniform(-5, 5)
        rr = rnd.uniform(9, 15)
        pts = [P(x0 + (x1 - x0) * t / 10, z + tilt * (t / 5 - 1) + noise.noise(Vector((t * 0.5, i, 0))) * 4, rnd.uniform(-0.02, 0.02)) for t in range(11)]
        flora.tube(bm, pts, [rr * (1 - 0.15 * abs(t / 5 - 1)) * PX for t in range(11)], ring=10, bark=0.22, seed=i)
        if rnd.random() < 0.5:   # a twig sticking out of a log end
            ex = x1 if rnd.random() < 0.5 else x0
            flora.tube(bm, [P(ex, z), P(ex + (14 if ex > 0 else -14), z + rnd.uniform(6, 14)), P(ex + (20 if ex > 0 else -20), z + rnd.uniform(14, 22))], [3 * PX, 2 * PX, 0.8 * PX], ring=6, bark=0.1)
    for x in (-78, 78):
        flora.tube(bm, [P(x + rnd.uniform(-2, 2), -88 + 176 * t / 8, -0.13) for t in range(9)], [9 * PX] * 9, ring=10, bark=0.16, seed=x)
    pts = [P(-72 + 144 * t / 10, -66 + 132 * t / 10 + math.sin(t) * 4, -0.2) for t in range(11)]
    flora.tube(bm, pts, [5 * PX] * len(pts), ring=8, bark=0.2)
    # rope/root lashings around the posts
    for x in (-78, 78):
        for z in (-56, 56):
            ring = [P(x + 13 * math.cos(a), z + 6 * math.sin(a) + a * 1.2, -0.2 - 0.05 * math.sin(a)) for a in [k * 0.4 for k in range(32)]]
            flora.tube(bm, ring, [1.8 * PX] * len(ring), ring=6, bark=0.0)
    for x in (-60, 52):
        tendril(bm, curl(x, -88, rnd.uniform(-4, 4), -rnd.uniform(4, 6), n=6, seed=x % 7), 1.8, 0.5, y=-0.15)
    finish_bm("crate", bm, mat)
    lights_back(scale=1.0)
    render(out(SPR, "crate.png"))


def build_boulder():
    setup(256, 256, SAMPLES)
    mat = mat_ink_relief("rock", rim=0.3, bump=0.4, scale=4.0)
    rb = bmesh.new()
    flora.lumpy_blob(rb, Vector((0, 0, -0.02)), 1.04, random.Random(8), squash=0.94, subdiv=5, rough=0.13, freq=1.4)
    b = finish_bm("b", rb, mat)
    rnd = random.Random(5)
    bm = bmesh.new()
    for a in (-0.6, -1.9, 0.3, 2.6):
        x, z = math.cos(a) * 108, math.sin(a) * 108
        tendril(bm, curl(x, z, math.cos(a) * 14 + rnd.uniform(-6, 6), -rnd.uniform(14, 30), n=10, seed=int(a * 10) % 19), 3.0, 0.6, y=-0.5)
    finish_bm("roots", bm, mat_ink("roots", rim=0.8))
    lights_back(scale=1.0, power=0.5)
    render(out(SPR, "boulder.png"))


def build_thornwheel():
    setup(384, 384, SAMPLES)
    mat = mat_ink("bramble", rim=0.8)
    bm = bmesh.new()
    rnd = random.Random(17)
    R = 136
    # three twisted bramble strands forming the ring
    for k in range(3):
        pts = []
        for i in range(121):
            a = 2 * math.pi * i / 120
            rr = R + math.sin(a * 7 + k * 2.1) * 7 + noise.noise(Vector((math.cos(a) * 2, math.sin(a) * 2, k))) * 6
            pts.append(P(math.cos(a) * rr, math.sin(a) * rr, -0.02 * k + math.sin(a * 5 + k) * 0.03))
        flora.tube(bm, pts, [(7.5 - k * 1.5) * PX] * len(pts), ring=8, bark=0.2, cap=False, seed=k)
    # gnarled branch spokes meeting at a knotted hub
    for s in range(5):
        a0 = s * 2 * math.pi / 5 + 0.3
        pts = [P(math.cos(a0 + t * 0.35) * (14 + (R - 14) * t), math.sin(a0 + t * 0.35) * (14 + (R - 14) * t), 0) for t in [i / 10 for i in range(11)]]
        flora.tube(bm, pts, [(7 - 3 * i / 10) * PX for i in range(11)], ring=7, bark=0.25, seed=s)
    bmesh.ops.create_icosphere(bm, subdivisions=3, radius=20 * PX, matrix=Matrix.Translation(P(0, 0, 0)))
    # thorns pointing outward (and a few inward), the tips get a faint dim red glow
    tips = []
    for i in range(36):
        a = 2 * math.pi * i / 36 + rnd.uniform(-0.05, 0.05)
        out_ = rnd.random() < 0.8
        base_r = R + (6 if out_ else -6)
        L = rnd.uniform(20, 34) if out_ else rnd.uniform(10, 16)
        d = 1 if out_ else -1
        tilt = rnd.uniform(-0.35, 0.35)
        ux, uz = math.cos(a + tilt * 0.3), math.sin(a + tilt * 0.3)
        base = P(math.cos(a) * base_r, math.sin(a) * base_r, 0)
        tip = base + Vector((ux * L * d * PX, 0, uz * L * d * PX))
        flora.tube(bm, [base, base.lerp(tip, 0.5), tip], [5 * PX, 2.6 * PX, 0.4 * PX], ring=6, bark=0.0, cap=True)
        tips.append(tip)
    # hanging tendrils
    for a in (-1.9, -1.2, -0.4):
        x, z = math.cos(a) * R, math.sin(a) * R
        tendril(bm, curl(x, z, rnd.uniform(-6, 6), -rnd.uniform(18, 34), n=8, seed=int(a * 10) % 13), 2.4, 0.5)
    finish_bm("wheel", bm, mat)
    tb = bmesh.new()
    for t in tips:
        bmesh.ops.create_icosphere(tb, subdivisions=1, radius=1.8 * PX, matrix=Matrix.Translation(t + Vector((0, -0.01, 0))))
    finish_bm("tips", tb, mat_emit("tip", "#a8322a", 2.2))
    lights_back(scale=1.4)
    render(out(SPR, "thornwheel.png"))


def build_lantern():
    setup(128, 256, SAMPLES)   # ortho fits 256 tall: x in [-64,64] px, z in [-128,128]
    mat = mat_ink("post", rim=0.8)
    bm = bmesh.new()
    rnd = random.Random(2)
    # crooked post from the ground (bottom-centre) up and over: light hangs at (64,48) -> (0, +80) px
    post = [P(-6 + math.sin(t * 2.4) * 5, -128 + 214 * t, 0) for t in [i / 14 for i in range(15)]]
    flora.tube(bm, post, [(7 - 3 * i / 14) * PX for i in range(15)], ring=8, bark=0.25)
    arm = [P(-6 + 3, 84), P(8, 102), P(22, 104), P(30, 98)]
    flora.tube(bm, arm, [3.6 * PX, 3 * PX, 2.6 * PX, 2.2 * PX], ring=7, bark=0.2)
    flora.tube(bm, [P(30, 98), P(30, 94), P(16, 98) if False else P(30, 92)], [1.0 * PX] * 3, ring=5, bark=0.0)
    for z in (-60, -20):
        tendril(bm, curl(-8, z, rnd.uniform(4, 10), -rnd.uniform(10, 22), n=7, seed=z % 7), 1.8, 0.4)
    # lantern frame: cap, four thin bars, base
    cx, cz = 30, 80
    for dz, r in ((14, 9), (-14, 8)):
        bmesh.ops.create_cone(bm, cap_ends=True, segments=10, radius1=r * PX, radius2=(r - 5) * PX if dz > 0 else r * PX, depth=4 * PX,
                              matrix=Matrix.Translation(P(cx, cz + dz)) @ Matrix.Rotation(math.pi / 2 if False else 0, 4, 'X'))
    for k in range(4):
        a = k * math.pi / 2 + math.pi / 4
        x, y = math.cos(a) * 7.5, math.sin(a) * 7.5
        flora.tube(bm, [Vector((cx * PX + x * PX, y * PX, (cz - 13) * PX)), Vector((cx * PX + x * PX, y * PX, (cz + 13) * PX))], [1.1 * PX] * 2, ring=5, bark=0.0)
    finish_bm("post", bm, mat)
    gl = bmesh.new()
    bmesh.ops.create_cone(gl, cap_ends=True, segments=16, radius1=7.5 * PX, radius2=6.0 * PX, depth=24 * PX, matrix=Matrix.Translation(P(cx, cz)))
    g = finish_bm("glass", gl, mat_inner_haze("glass", "#ffe2bc", strength=1.6, alpha=0.75))
    flame = sphere("flame", 2.6, mat_emit("flame", "#fff1de", 4.0), loc=(cx * PX, 0, cz * PX - 0.02), subdiv=2)
    lights_back(scale=0.7)
    # the lantern lights its own post a little
    pl = bpy.data.lights.new("lamp", "POINT"); pl.energy = 3.5; pl.color = hexcol(WARM)[:3]; pl.shadow_soft_size = 0.05
    lo = bpy.data.objects.new("lamp", pl); link(lo); lo.location = (cx * PX, -0.15, cz * PX)
    # the light point must sit at pixel (64,48) of a 128x256 image: centre (0,+80) px -> shift camera
    cam = bpy.context.scene.camera
    cam.location.x = (cx - 0) * PX    # lantern centre to image x=64
    render(out(SPR, "lantern.png"))


# ====================================================================== edge strips
def seamless(fn, W, rnd_seed, count):
    """Call fn(rnd, x) for `count` positions, duplicating near edges at ±W px."""
    rnd = random.Random(rnd_seed)
    for i in range(count):
        x = rnd.uniform(-W / 2, W / 2)
        st = rnd.getstate()
        for xx in (x, x - W, x + W):
            if -W / 2 - 160 < xx < W / 2 + 160:
                rnd.setstate(st)
                fn(rnd, xx)


def build_grass_strip():
    W, H = 1024, 128
    setup(W, H, SAMPLES)
    mat = mat_ink("grass", rim=0.7)
    bm = bmesh.new()
    base_z = -H / 2 + 14
    # solid soil band (wider than the frame so the seam is clean)
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation(P(0, -H / 2 + 6)) @ Matrix.Diagonal((W * 1.5 * PX, 0.2, 20 * PX, 1)))

    def blade(rnd, x):
        h = rnd.choice((rnd.uniform(18, 46), rnd.uniform(40, 80), rnd.uniform(70, 104)))
        flora.grass_blade(bm, rnd, P(x, base_z, rnd.uniform(-0.05, 0.05)), h * PX, lean=rnd.uniform(-0.55, 0.55), width=h * PX * rnd.uniform(0.035, 0.06))
    seamless(blade, W, 3, 520)

    def extra(rnd, x):
        k = rnd.random()
        if k < 0.45:      # seed head on a thin stalk
            h = rnd.uniform(60, 104)
            lean = rnd.uniform(-0.25, 0.25)
            pts = [P(x + lean * h * t * t, base_z + h * t) for t in [i / 8 for i in range(9)]]
            flora.tube(bm, pts, [1.1 * PX] * 9, ring=5, bark=0.0)
            bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0, matrix=Matrix.Translation(pts[-1]) @ Matrix.Diagonal((2.6 * PX, 2.6 * PX, 6 * PX, 1)))
        elif k < 0.8:     # tiny fern
            flora.fern(bm, rnd, P(x, base_z - 2), rnd.uniform(0.3, 0.5))
        else:             # a few small leaves
            for _ in range(3):
                flora.leaf_card(bm, P(x + rnd.uniform(-8, 8), base_z + rnd.uniform(4, 20)), Vector((0, -1, 0)), Vector((rnd.uniform(-1, 1), 0, 1)).normalized(), rnd.uniform(0.06, 0.1), "oval")
    seamless(extra, W, 9, 34)
    finish_bm("grass", bm, mat)
    lights_back(scale=2.2, power=0.9)
    render(out(SPR, "grass_strip.png"))


def hanging_cluster(bm, rnd, x, top, Lmax, n):
    for _ in range(n):
        L = rnd.uniform(0.25, 1.0) * Lmax
        k = rnd.random()
        x0 = x + rnd.uniform(-10, 10)
        if k < 0.5:
            tendril(bm, curl(x0, top, rnd.uniform(-10, 10), -L, n=12, seed=rnd.randint(0, 99), wind=rnd.uniform(0.8, 2.2)), rnd.uniform(1.6, 3.4), 0.5)
        elif k < 0.8:   # moss strand
            flora.hanging_moss(bm, rnd, P(x0, top), L * PX)
        else:           # root with a few leaves along it
            pts = curl(x0, top, rnd.uniform(-6, 6), -L, n=10, seed=rnd.randint(0, 99))
            tendril(bm, pts, 2.4, 0.6)
            for (px, pz) in pts[2::3]:
                flora.leaf_card(bm, P(px, pz, -0.02), Vector((0, -1, 0)), Vector((rnd.uniform(-1, 1), 0, -0.7)).normalized(), rnd.uniform(0.05, 0.09), "oval")


def build_hang_strip():
    W, H = 1024, 200
    setup(W, H, SAMPLES)
    mat = mat_ink("hang", rim=0.75)
    bm = bmesh.new()
    top = H / 2 - 14
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation(P(0, H / 2 - 6)) @ Matrix.Diagonal((W * 1.5 * PX, 0.2, 20 * PX, 1)))
    seamless(lambda rnd, x: hanging_cluster(bm, rnd, x, top + 2, rnd.choice((40, 90, 170)), rnd.randint(1, 3)), W, 21, 46)
    finish_bm("hang", bm, mat)
    lights_back(scale=2.2, power=0.9)
    render(out(SPR, "hang_strip.png"))


def build_hang_singles():
    for name, Lmax, n, seed in (("hang_a", 300, 4, 3), ("hang_b", 200, 3, 7), ("hang_c", 120, 5, 12)):
        setup(128, 320, SAMPLES)
        mat = mat_ink("h", rim=0.8)
        bm = bmesh.new()
        rnd = random.Random(seed)
        hanging_cluster(bm, rnd, 0, 156, Lmax, n)
        finish_bm("h", bm, mat)
        lights_back(scale=1.0)
        render(out(SPR, f"{name}.png"))


GROUPS = {
    "stars": build_stars,
    "panel": build_panel,
    "orbs": build_orbs,
    "props": lambda: [build_stone(), build_crate(), build_boulder(), build_thornwheel(), build_lantern()],
    "stone": build_stone, "crate": build_crate, "boulder": build_boulder, "thornwheel": build_thornwheel, "lantern": build_lantern,
    "strips": lambda: [build_grass_strip(), build_hang_strip(), build_hang_singles()],
}

if __name__ == "__main__":
    for g in ARGS or ["stars", "panel", "orbs", "props", "strips"]:
        GROUPS[g]()
