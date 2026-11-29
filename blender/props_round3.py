"""Mosswing silhouette art, round 3 (Blender / Cycles).

  decor     sprites/decor_{amber,mire,rose,deep,storm}_{a,b,c}.png  per-biome trees (bottom-centre anchor)
  lantern   sprites/lantern.png  (128x256, light at (64,48))         bolder, readable at small size
  crate     sprites/crate.png    (192, square 176)                  lopsided lashed bundle
  pause     ui/pause_art.png     (900x500)                          dozing jelly on a root swing

  /tmp/claude-0/bvenv/bin/python blender/props_round3.py [decor[:amber_a,...]] [lantern] [crate] [pause] [--preview]
Look: black organic forms with a thin neutral backlight rim (blender/ui_art_lib.py).
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa
import bmesh
from mathutils import Vector, Matrix, noise

from common import ROOT, render, hexcol, NB, new_mat, mesh_object, shade_smooth, link, ortho_camera
from ui_art_lib import PX, setup, lights_back, light, finish_bm, mat_ink, tendril, curl, RIM
import flora

UI = os.path.join(ROOT, "game", "assets", "ui")
SPR = os.path.join(ROOT, "game", "assets", "sprites")
ARGS = [a for a in sys.argv[1:] if not a.startswith("--")]
PREVIEW = "--preview" in sys.argv
SAMPLES = 12 if PREVIEW else 48
PREV = "/tmp/claude-0/props3_prev"
WARM = "#fff0dc"


def out(folder, name):
    if PREVIEW:
        os.makedirs(PREV, exist_ok=True)
        return os.path.join(PREV, name)
    return os.path.join(folder, name)


def mat_emit(name, color, strength):
    mat = new_mat(name)
    nb = NB(mat)
    nb.finish(nb.emission(hexcol(color), strength))
    return mat


def mat_haze(name, tint, strength=1.4, alpha=0.6):
    mat = new_mat(name)
    nb = NB(mat)
    lw = nb.n("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.5
    centre = nb.math("POWER", nb.math("SUBTRACT", 1.0, lw.outputs["Facing"]), 1.6)
    a = nb.math("MULTIPLY", centre, alpha, clamp=True)
    em = nb.emission(hexcol(tint), strength)
    tr = nb.n("ShaderNodeBsdfTransparent")
    mx = nb.n("ShaderNodeMixShader")
    nb.l(a, mx.inputs[0]); nb.l(tr.outputs[0], mx.inputs[1]); nb.l(em, mx.inputs[2])
    nb.finish(mx.outputs[0])
    return mat


def V(x, z, y=0.0):
    """Blender units (1 unit = 100 px)."""
    return Vector((x, y, z))


def frame_to_content(scale_px=100.0, pad_px=8, below_px=4, max_h=None):
    """Bottom-centre anchor: the base point (0,0) sits at the bottom middle of the image.
    Sizes the render to the content's bounding box (symmetric about x=0)."""
    xs, zs = [], []
    dg = bpy.context.evaluated_depsgraph_get()
    for ob in bpy.context.scene.objects:
        if ob.type != 'MESH' or ob.hide_render:
            continue
        ev = ob.evaluated_get(dg)
        me = ev.to_mesh()
        for v in me.vertices:
            w = ev.matrix_world @ v.co
            xs.append(w.x); zs.append(w.z)
        ev.to_mesh_clear()
    half = max(abs(min(xs)), abs(max(xs))) + pad_px / scale_px
    top = max(zs) + pad_px / scale_px
    bot = -below_px / scale_px
    W, H = round(2 * half * scale_px), round((top - bot) * scale_px)
    if max_h:                      # scale so the sprite is exactly max_h tall
        k = max_h / H
        scale_px *= k
        W, H = round(2 * half * scale_px), round((top - bot) * scale_px)
    s = bpy.context.scene
    s.render.resolution_x, s.render.resolution_y = W, H
    cam = s.camera
    cam.data.ortho_scale = max(2 * half, top - bot)
    cam.location = (0, -60, (top + bot) / 2)
    return W, H


def decor_scene():
    s = setup(64, 64, SAMPLES)
    return s


def finish_decor(name, wood, leaf, extra=None, rim=0.32, max_h=720):
    m = mat_ink("wood", rim=rim)
    finish_bm("wood", wood, m)
    if leaf is not None:
        finish_bm("leaf", leaf, mat_ink("leaf", rim=rim + 0.05))
    if extra:
        for bm, mat in extra:
            finish_bm("x", bm, mat)
    W, H = frame_to_content(max_h=max_h)
    k = max(W, H) / 640
    lights_back(scale=max(1.2, 3.0 * k), power=1.0)
    render(out(SPR, f"decor_{name}.png"))
    print("decor", name, W, H)


# ====================================================================== decor trees
def amber_a():   # ancient oak with buttress roots
    rnd = random.Random(101)
    wood, core, leaf = bmesh.new(), bmesh.new(), bmesh.new()
    flora.broadleaf_tree(wood, core, leaf, rnd, V(0, 0), 6.2, style="oak", leaf_density=0.9, clump_scale=1.15)
    # heavy buttress roots flaring from the trunk
    for i in range(7):
        side = -1 if i % 2 else 1
        a = side * rnd.uniform(0.5, 1.3)
        pts = []
        r0 = rnd.uniform(0.12, 0.2)
        p = V(side * 0.08, rnd.uniform(0.3, 0.7))
        d = Vector((math.sin(a), rnd.uniform(-0.4, 0.4), -0.6)).normalized()
        for k in range(7):
            pts.append(p.copy())
            d = (d + Vector((0, 0, -0.18))).normalized()
            p = p + d * 0.22
        pts[-1].z = min(pts[-1].z, -0.05)
        flora.tube(wood, pts, [r0 * (1 - k / 8) + 0.02 for k in range(7)], ring=8, bark=0.15, seed=i)
    finish_decor("amber_a", wood, leaf, extra=[(core, mat_ink("core", rim=0.0))], max_h=720)


def amber_b():   # leaning, slender birch-like tree with sparse leaves
    rnd = random.Random(202)
    wood, leaf = bmesh.new(), bmesh.new()
    pts, rr = [], []
    for i in range(16):
        t = i / 15
        pts.append(V(math.sin(t * 1.2) * 0.9 + t * 0.6, -0.2 + t * 5.4, 0))
        rr.append(0.11 * (1 - 0.8 * t) + 0.015)
    flora.tube(wood, pts, rr, ring=8, bark=0.08)
    flora.roots(wood, rnd, V(0, 0), 0.1, count=4, spread=0.8)
    # few thin branches with sparse leaves
    for i in range(7):
        t = 0.45 + 0.07 * i
        base = pts[int(t * 15)]
        side = -1 if i % 2 else 1
        tip = base + Vector((side * rnd.uniform(0.6, 1.3), 0, rnd.uniform(-0.2, 0.5)))
        mid = base.lerp(tip, 0.5) + Vector((0, 0, 0.2))
        flora.tube(wood, [base, mid, tip], [0.035, 0.02, 0.008], ring=5, bark=0.05)
        for _ in range(rnd.randint(6, 12)):
            q = base.lerp(tip, rnd.uniform(0.3, 1.0)) + Vector((rnd.uniform(-0.15, 0.15), 0, rnd.uniform(-0.25, 0.05)))
            flora.leaf_card(leaf, q, Vector((rnd.uniform(-.4, .4), -1, rnd.uniform(-.3, .3))).normalized(), Vector((rnd.uniform(-.5, .5), 0, -1)).normalized(), rnd.uniform(0.08, 0.13), "oval")
    finish_decor("amber_b", wood, leaf, rim=0.22, max_h=640)


def amber_c():   # broken stump crowned with ferns
    rnd = random.Random(303)
    wood, leaf = bmesh.new(), bmesh.new()
    pts = [V(0, -0.2 + 1.5 * i / 8, 0) for i in range(9)]
    flora.tube(wood, pts, [0.42 - 0.06 * i / 8 for i in range(9)], ring=12, bark=0.2, cap=False)
    # jagged broken top: splinters
    for k in range(9):
        a = 2 * math.pi * k / 9
        b = V(math.cos(a) * 0.32, 1.25, math.sin(a) * 0.2)
        flora.tube(wood, [b, b + Vector((math.cos(a) * 0.04, 0, rnd.uniform(0.15, 0.45)))], [0.07, 0.01], ring=5, bark=0.1)
    flora.roots(wood, rnd, V(0, 0), 0.4, count=6, spread=1.0)
    for i in range(5):
        flora.fern(leaf, rnd, V(rnd.uniform(-0.3, 0.3), 1.25, -0.05), rnd.uniform(1.0, 1.6))
    for i in range(3):
        flora.fern(leaf, rnd, V(rnd.choice((-0.55, 0.6)), 0.0), rnd.uniform(0.6, 0.9))
    finish_decor("amber_c", wood, leaf, max_h=420)


def mire_a():    # drowned willow with hanging moss
    rnd = random.Random(404)
    wood, core, leaf, moss = bmesh.new(), bmesh.new(), bmesh.new(), bmesh.new()
    flora.broadleaf_tree(wood, core, leaf, rnd, V(0, 0), 5.6, style="willow", leaf_density=0.45, clump_scale=0.8)
    for _ in range(26):
        x = rnd.uniform(-1.6, 1.6)
        flora.hanging_moss(moss, rnd, V(x, rnd.uniform(3.2, 4.6), -0.1), rnd.uniform(1.0, 2.6))
    finish_decor("mire_a", wood, leaf, extra=[(core, mat_ink("core", rim=0.0)), (moss, mat_ink("moss", rim=0.4))], max_h=660)


def mire_b():    # mangrove on arching stilt roots
    rnd = random.Random(505)
    wood, core, leaf = bmesh.new(), bmesh.new(), bmesh.new()
    flora.mangrove(wood, core, leaf, rnd, V(0, 0), 5.0)
    finish_decor("mire_b", wood, leaf, extra=[(core, mat_ink("core", rim=0.0))], max_h=600)


def mire_c():    # dead snag with an owl hole cut right through
    rnd = random.Random(606)
    wood = bmesh.new()
    pts = [V(math.sin(i * 0.35) * 0.08, -0.2 + 4.2 * i / 14, 0) for i in range(15)]
    flora.tube(wood, pts, [0.34 * (1 - 0.55 * i / 14) for i in range(15)], ring=12, bark=0.22, cap=False)
    # broken top + two dead limbs
    for k in range(6):
        a = 2 * math.pi * k / 6
        b = pts[-1] + Vector((math.cos(a) * 0.12, 0, 0))
        flora.tube(wood, [b, b + Vector((math.cos(a) * 0.05, 0, rnd.uniform(0.1, 0.35)))], [0.05, 0.008], ring=5)
    for side, z in ((1, 2.5), (-1, 3.2)):
        base = V(0, z)
        p1 = base + Vector((side * 0.7, 0, 0.35)); p2 = p1 + Vector((side * 0.5, 0, 0.5))
        flora.tube(wood, [base, p1, p2], [0.1, 0.05, 0.01], ring=7, bark=0.2)
        flora.tube(wood, [p1, p1 + Vector((side * 0.3, 0, -0.25))], [0.035, 0.005], ring=5)
    flora.roots(wood, rnd, V(0, 0), 0.32, count=6)
    ob = finish_bm("wood", wood, mat_ink("wood", rim=0.35))
    # the owl hole: boolean through the trunk so the sky shows through the silhouette
    cut = bmesh.new()
    bmesh.ops.create_cone(cut, cap_ends=True, segments=24, radius1=0.13, radius2=0.13, depth=2.0,
                          matrix=Matrix.Translation(V(0.02, 2.0)) @ Matrix.Rotation(math.pi / 2, 4, 'X') @ Matrix.Diagonal((1.0, 1.25, 1, 1)))
    co = mesh_object("cut", cut)
    bo = ob.modifiers.new("hole", "BOOLEAN"); bo.operation = 'DIFFERENCE'; bo.object = co; bo.solver = 'EXACT'
    co.hide_render = True; co.hide_viewport = True
    W, H = frame_to_content(max_h=580)
    lights_back(scale=2.6)
    render(out(SPR, "decor_mire_c.png"))
    print("decor mire_c", W, H)


def rose_a():    # blossom tree, petals as silhouettes
    rnd = random.Random(707)
    wood, core, leaf = bmesh.new(), bmesh.new(), bmesh.new()
    flora.broadleaf_tree(wood, core, leaf, rnd, V(0, 0), 5.8, style="blossom", leaf_shape="petal", leaf_density=0.75, clump_scale=1.0)
    for _ in range(40):   # a few petals falling
        flora.leaf_card(leaf, V(rnd.uniform(-2.0, 2.0), rnd.uniform(0.4, 3.4), -0.3), Vector((rnd.uniform(-1, 1), -1, rnd.uniform(-1, 1))).normalized(),
                        Vector((rnd.uniform(-1, 1), 0, 1)).normalized(), 0.06, "petal")
    finish_decor("rose_a", wood, leaf, extra=[(core, mat_ink("core", rim=0.0))], max_h=660)


def rose_b():    # twisted pine clinging to a rock
    rnd = random.Random(808)
    wood, leaf, rock = bmesh.new(), bmesh.new(), bmesh.new()
    flora.rock(rock, rnd, V(0, 0.35), 0.9, squash=0.55)
    flora.rock(rock, rnd, V(0.7, 0.2), 0.5, squash=0.6)
    # a contorted trunk growing out of the rock, then a flat-topped crown
    pts = [V(-0.2 + math.sin(i * 0.8) * 0.35 + i * 0.09, 0.5 + i * 0.32, 0) for i in range(12)]
    flora.tube(wood, pts, [0.13 * (1 - 0.7 * i / 11) + 0.02 for i in range(12)], ring=8, bark=0.25)
    flora.pine_tree(wood, leaf, rnd, pts[5] + Vector((0, 0, -0.2)), 3.4, sparse=False)
    for i in range(4):   # roots gripping the rock
        side = -1 if i % 2 else 1
        tendril(wood, curl(side * 30 - 20, 60, side * rnd.uniform(30, 60), -rnd.uniform(30, 60), n=8, seed=i), 5, 1, y=-0.4)
    finish_decor("rose_b", wood, leaf, extra=[(rock, mat_ink("rock", rim=0.3))], max_h=560)


def rose_c():    # flowering shrub
    rnd = random.Random(909)
    wood, leaf = bmesh.new(), bmesh.new()
    for i in range(9):
        a = (i / 8 - 0.5) * 1.6
        d = Vector((math.sin(a), rnd.uniform(-0.3, 0.3), math.cos(a))).normalized()
        L = rnd.uniform(1.2, 2.0)
        pts = [V(0, 0) + d * L * t + Vector((0, 0, -0.3 * t * t * abs(math.sin(a)))) for t in [k / 6 for k in range(7)]]
        flora.tube(wood, pts, [0.05 * (1 - k / 7) + 0.008 for k in range(7)], ring=6, bark=0.1)
        for _ in range(28):
            q = pts[rnd.randint(2, 6)] + Vector((rnd.uniform(-0.25, 0.25), rnd.uniform(-0.2, 0.2), rnd.uniform(-0.2, 0.25)))
            flora.leaf_card(leaf, q, Vector((rnd.uniform(-.5, .5), -1, rnd.uniform(-.5, .5))).normalized(), Vector((rnd.uniform(-1, 1), 0, 1)).normalized(), rnd.uniform(0.06, 0.1), "oval")
        # flower heads: rosettes of petals on the tips
        tip = pts[-1]
        for k in range(6):
            ang = k * math.pi / 3
            flora.leaf_card(leaf, tip, Vector((0, -1, 0)), Vector((math.cos(ang), 0, math.sin(ang))), 0.12, "petal")
    finish_decor("rose_c", wood, leaf, max_h=420)


def deep_a():    # giant cap mushroom cluster
    rnd = random.Random(1010)
    stem, cap = bmesh.new(), bmesh.new()
    for x, h, r, lean in ((0.0, 3.6, 1.6, -0.08), (-1.3, 2.2, 0.95, -0.3), (1.2, 1.6, 0.8, 0.35), (0.5, 0.8, 0.45, 0.2)):
        flora.mushroom(stem, cap, rnd, V(x, 0), h, cap_r=r, lean=lean)
    flora.roots(stem, rnd, V(0, 0), 0.25, count=5)
    finish_decor("deep_a", stem, None, extra=[(cap, mat_ink("cap", rim=0.45))], max_h=600)


def deep_b():    # cluster of irregular stalagmites with a few thick gripping roots
    rnd = random.Random(1111)
    rock, wood = bmesh.new(), bmesh.new()
    for (x, h, r) in ((0.0, 4.2, 0.75), (-0.75, 2.4, 0.45), (0.8, 1.7, 0.4), (-1.25, 1.1, 0.3)):
        res = bmesh.ops.create_cone(rock, cap_ends=True, segments=20, radius1=r, radius2=0.03, depth=h,
                                    matrix=Matrix.Translation(V(x, h / 2 - 0.1)))
        off = Vector((rnd.random() * 30, rnd.random() * 30, 0))
        for v in res["verts"]:
            t = (v.co.z + 0.1) / h
            v.co.x += (noise.noise(v.co * 2.3 + off) * 0.18 + noise.noise(v.co * 7 + off) * 0.05) * (1 - 0.5 * t) + 0.12 * t * t * (1 if x >= 0 else -1)
            v.co.y += noise.noise(v.co * 2.0 + off * 2) * 0.1
            v.co.z += noise.noise(v.co * 5 + off) * 0.06 * (1 - t)
    flora.rock(rock, rnd, V(0.3, 0.15), 0.55, squash=0.5)
    flora.rock(rock, rnd, V(-0.5, 0.12), 0.45, squash=0.5)
    for i in range(3):   # thick roots draped over the main spire
        side = -1 if i % 2 else 1
        tendril(wood, curl(side * 10, 150 + i * 70, side * rnd.uniform(40, 80), -rnd.uniform(120, 200), n=12, seed=i + 3), 9, 2, y=-0.6)
    finish_decor("deep_b", rock, None, extra=[(wood, mat_ink("roots", rim=0.35))], rim=0.3, max_h=600)


def deep_c():    # thin fungus stalks with softly glowing cyan tips
    rnd = random.Random(1212)
    stalk, tips = bmesh.new(), bmesh.new()
    for i in range(11):
        x = rnd.uniform(-0.9, 0.9)
        h = rnd.uniform(1.2, 3.2)
        lean = rnd.uniform(-0.35, 0.35)
        pts = [V(x + lean * h * t * t, -0.1 + h * t, rnd.uniform(-0.2, 0.2)) for t in [k / 10 for k in range(11)]]
        flora.tube(stalk, pts, [0.045 * (1 - 0.6 * k / 10) for k in range(11)], ring=6, bark=0.05)
        bmesh.ops.create_icosphere(tips, subdivisions=2, radius=1.0, matrix=Matrix.Translation(pts[-1]) @ Matrix.Diagonal((0.07, 0.07, 0.1, 1)))
    flora.rock(stalk, rnd, V(0, 0.1), 0.45, squash=0.5)
    finish_bm("stalk", stalk, mat_ink("stalk", rim=0.25))
    finish_bm("tips", tips, mat_emit("tip", "#86e3dc", 1.5))
    W, H = frame_to_content(max_h=480)
    lights_back(scale=2.0)
    render(out(SPR, "decor_deep_c.png"))
    print("decor deep_c", W, H)


def bend_right(bm, k=0.09, z0=0.3):
    """Wind shear: push everything right in proportion to height²."""
    for v in bm.verts:
        h = max(0.0, v.co.z - z0)
        v.co.x += k * h * h


def storm_a():   # wind-bent pine, everything streaming right
    rnd = random.Random(1313)
    wood, leaf = bmesh.new(), bmesh.new()
    flora.pine_tree(wood, leaf, rnd, V(0, 0), 5.6)
    bend_right(wood, 0.1); bend_right(leaf, 0.1)
    for v in leaf.verts:      # needles combed by the wind
        v.co.x += 0.05 * max(0.0, v.co.z)
    finish_decor("storm_a", wood, leaf, max_h=680)


def storm_b():   # broken signal pole with a torn rag
    rnd = random.Random(1414)
    wood, rag = bmesh.new(), bmesh.new()
    pts = [V(0.02 * math.sin(i), -0.2 + 4.6 * i / 10, 0) for i in range(11)]
    pts[-1] += Vector((0.18, 0, -0.05))
    flora.tube(wood, pts, [0.11 - 0.04 * i / 10 for i in range(11)], ring=8, bark=0.12, cap=False)
    # crossbar (one end snapped) and a hanging wire
    flora.tube(wood, [V(-0.75, 3.7), V(0, 3.75), V(0.55, 3.65)], [0.06, 0.06, 0.05], ring=6, bark=0.08)
    flora.tube(wood, [V(0.55, 3.65), V(0.62, 3.45), V(0.7, 3.3)], [0.05, 0.035, 0.02], ring=6, bark=0.1)
    flora.tube(wood, [V(-0.72, 3.68)] + [V(-0.72 + 0.5 * t, 3.62 - 1.1 * math.sin(t * math.pi) * 0.9) for t in [k / 10 for k in range(1, 11)]], [0.012] * 11, ring=5)
    # a few rungs/staples
    for z in (1.0, 1.4, 1.8, 2.2):
        flora.tube(wood, [V(-0.12, z), V(-0.2, z + 0.02)], [0.02, 0.02], ring=5)
    # torn rag: a ribbon strip tied near the top, fluttering right with ragged notches
    top = V(0.04, 4.0)
    n = 14
    prev = None
    for i in range(n + 1):
        t = i / n
        x = top.x + 1.4 * t
        zc = top.z - 0.1 * t + math.sin(t * 7) * 0.12 * t
        w = 0.32 * (1 - 0.5 * t) * (0.6 if i % 3 == 2 else 1.0)
        a = rag.verts.new((x, -0.05, zc + w / 2)); b = rag.verts.new((x, -0.05, zc - w / 2))
        if prev:
            rag.faces.new((prev[0], prev[1], b, a))
        prev = (a, b)
    flora.roots(wood, rnd, V(0, 0), 0.1, count=3, spread=0.6)
    finish_decor("storm_b", wood, None, extra=[(rag, mat_ink("rag", rim=0.6))], max_h=600)


def storm_c():   # gnarled thorn bush
    rnd = random.Random(1515)
    wood = bmesh.new()
    branches, tips = [], []
    for i in range(6):
        a = (i / 5 - 0.5) * 1.8
        flora.grow(rnd, V(rnd.uniform(-0.2, 0.2), -0.1), Vector((math.sin(a), 0, math.cos(a))), 1.2, 0.06, 3,
                   dict(seg=0.1, wiggle=0.35, photo=0.0, droop=0.05, taper=0.4, depth=3, min_r=0.006,
                        children=(2, 3), child_from=0.3, spread=(0.4, 1.2), len_ratio=(0.5, 0.75), r_ratio=0.6), branches, tips)
    for pts, rr in branches:
        flora.tube(wood, pts, rr, ring=5, bark=0.2)
        # thorns along the branch
        for k in range(1, len(pts) - 1, 2):
            d = (pts[k + 1] - pts[k - 1]).normalized()
            side = Vector((-d.z, 0, d.x)) * (1 if k % 4 == 1 else -1)
            base = pts[k]
            tip = base + (side * 0.7 + d * 0.5).normalized() * max(0.05, rr[k] * 2.2)
            flora.tube(wood, [base, tip], [rr[k] * 0.6, 0.002], ring=4, bark=0.0)
    finish_decor("storm_c", wood, None, rim=0.18, max_h=440)


DECOR = dict(amber_a=amber_a, amber_b=amber_b, amber_c=amber_c, mire_a=mire_a, mire_b=mire_b, mire_c=mire_c,
             rose_a=rose_a, rose_b=rose_b, rose_c=rose_c, deep_a=deep_a, deep_b=deep_b, deep_c=deep_c,
             storm_a=storm_a, storm_b=storm_b, storm_c=storm_c)


# ====================================================================== lantern / crate
def build_lantern():
    setup(128, 256, SAMPLES)          # x in [-64,64] px, z in [-128,128]; light at image (64,48) -> (0, +80) px
    P = lambda x, z, y=0.0: Vector((x * PX, y, z * PX))
    mat = mat_ink("post", rim=0.9)
    bm = bmesh.new()
    rnd = random.Random(4)
    # chunky crooked post that curls over the top; the lantern hangs at (0, +80)
    post = [P(-28 + math.sin(t * 2.2) * 8, -128 + 222 * t, 0) for t in [i / 14 for i in range(15)]]
    flora.tube(bm, post, [(11 - 5 * i / 14) * PX for i in range(15)], ring=9, bark=0.25)
    arm = [post[-1], P(-14, 104), P(0, 108), P(8, 104)]
    flora.tube(bm, arm, [6 * PX, 5 * PX, 4 * PX, 3.5 * PX], ring=8, bark=0.2)
    flora.tube(bm, [P(4, 104), P(2, 98), P(0, 96)], [1.4 * PX] * 3, ring=5, bark=0.0)
    for z in (-70, -30, 10):
        tendril(bm, curl(-24, z, rnd.uniform(6, 12), -rnd.uniform(14, 26), n=7, seed=z % 11), 2.6, 0.6)
    flora.roots(bm, rnd, P(-28, -126), 9 * PX, count=4, spread=1.2)
    # a bigger cage: cap, ring, six bars, base, finial
    cx, cz = 0, 80
    bmesh.ops.create_cone(bm, cap_ends=True, segments=14, radius1=17 * PX, radius2=5 * PX, depth=10 * PX, matrix=Matrix.Translation(P(cx, cz + 21)))
    bmesh.ops.create_cone(bm, cap_ends=True, segments=14, radius1=14 * PX, radius2=14 * PX, depth=4 * PX, matrix=Matrix.Translation(P(cx, cz - 18)))
    bmesh.ops.create_cone(bm, cap_ends=True, segments=10, radius1=6 * PX, radius2=1 * PX, depth=8 * PX, matrix=Matrix.Translation(P(cx, cz - 24)) @ Matrix.Rotation(math.pi, 4, 'X'))
    for k in range(6):
        a = k * math.pi / 3 + 0.3
        x, y = math.cos(a) * 13, math.sin(a) * 13
        flora.tube(bm, [Vector(((cx + x) * PX, y * PX, (cz - 17) * PX)), Vector(((cx + x * 1.12) * PX, y * PX, (cz + 1) * PX)), Vector(((cx + x) * PX, y * PX, (cz + 17) * PX))], [1.6 * PX] * 3, ring=5, bark=0.0)
    finish_bm("post", bm, mat)
    gl = bmesh.new()
    bmesh.ops.create_cone(gl, cap_ends=True, segments=20, radius1=12.5 * PX, radius2=10.5 * PX, depth=34 * PX, matrix=Matrix.Translation(P(cx, cz)))
    finish_bm("glass", gl, mat_haze("glass", "#ffdcb4", strength=1.3, alpha=0.55))
    fl = bmesh.new()
    bmesh.ops.create_icosphere(fl, subdivisions=3, radius=1.0, matrix=Matrix.Translation(P(cx, cz - 2, -0.05)) @ Matrix.Diagonal((4 * PX, 4 * PX, 7 * PX, 1)))
    finish_bm("flame", fl, mat_emit("flame", "#fff4e4", 6.0))
    # baked soft halo: a camera-facing card with a radial falloff
    hb = bmesh.new()
    v = [hb.verts.new(P(cx + dx, cz + dz, 0.6)) for dx, dz in ((-60, -60), (60, -60), (60, 60), (-60, 60))]
    hb.faces.new(v)
    halo = mesh_object("halo", hb)
    m = new_mat("halo"); nb = NB(m)
    geo = nb.n("ShaderNodeNewGeometry"); sep = nb.n("ShaderNodeSeparateXYZ"); nb.l(geo.outputs["Position"], sep.inputs[0])
    dx_ = nb.math("SUBTRACT", sep.outputs[0], cx * PX); dz_ = nb.math("SUBTRACT", sep.outputs[2], cz * PX)
    d = nb.math("SQRT", nb.math("ADD", nb.math("MULTIPLY", dx_, dx_), nb.math("MULTIPLY", dz_, dz_)))
    a = nb.math("POWER", nb.math("SUBTRACT", 1.0, nb.math("DIVIDE", d, 0.58), clamp=True), 2.4)
    a = nb.math("MULTIPLY", a, 0.8)
    tr = nb.n("ShaderNodeBsdfTransparent"); mx = nb.n("ShaderNodeMixShader")
    nb.l(a, mx.inputs[0]); nb.l(tr.outputs[0], mx.inputs[1]); nb.l(nb.emission(hexcol("#ffe6c8"), 1.0), mx.inputs[2])
    nb.finish(mx.outputs[0]); halo.data.materials.append(m)
    lights_back(scale=0.8)
    pl = bpy.data.lights.new("lamp", "POINT"); pl.energy = 6.0; pl.color = hexcol(WARM)[:3]; pl.shadow_soft_size = 0.06
    lo = bpy.data.objects.new("lamp", pl); link(lo); lo.location = (cx * PX, -0.2, cz * PX)
    render(out(SPR, "lantern.png"))


def build_crate():
    setup(192, 192, SAMPLES)
    P = lambda x, z, y=0.0: Vector((x * PX, y, z * PX))
    mat = mat_ink("branch", rim=0.45)
    bm = bmesh.new()
    rnd = random.Random(23)
    # uneven branches stacked into a lopsided block (still reads as a pushable square)
    zs = [-70, -47, -23, 1, 25, 49, 71]
    for i, z in enumerate(zs):
        x0 = -70 - rnd.uniform(-8, 8)
        x1 = 70 + rnd.uniform(-8, 8)
        tilt = rnd.uniform(-14, 14)
        rr = rnd.uniform(7, 13)
        pts = []
        for t in range(13):
            u = t / 12
            pts.append(P(x0 + (x1 - x0) * u, z + tilt * (u - 0.5) + noise.noise(Vector((u * 1.7, i * 1.3, 0))) * 6, rnd.uniform(-0.03, 0.03)))
        flora.tube(bm, pts, [rr * (0.75 + 0.35 * math.sin(math.pi * t / 12)) * PX for t in range(13)], ring=10, bark=0.3, seed=i)
        for end in (x0, x1):       # snapped twigs at some log ends
            if rnd.random() < 0.55:
                sg = 1 if end > 0 else -1
                flora.tube(bm, [P(end, z), P(end + sg * rnd.uniform(6, 9), z + rnd.uniform(-4, 8)), P(end + sg * rnd.uniform(9, 13), z + rnd.uniform(4, 12))],
                           [3.2 * PX, 2 * PX, 0.6 * PX], ring=6, bark=0.1)
    # two crooked posts and a diagonal brace
    for x in (-64, 62):
        pts = [P(x + rnd.uniform(-4, 4) + math.sin(t * 0.9) * 3, -84 + 168 * t / 9, -0.14) for t in range(10)]
        flora.tube(bm, pts, [rnd.uniform(8, 11) * PX] * 10, ring=10, bark=0.2, seed=x)
    pts = [P(-58 + 118 * t / 10, -64 + 128 * t / 10 + math.sin(t * 1.3) * 5, -0.21) for t in range(11)]
    flora.tube(bm, pts, [5.5 * PX] * 11, ring=8, bark=0.22)
    # root lashings, wound unevenly
    for x, z in ((-64, -58), (-64, 46), (62, -50), (62, 56), (0, 4)):
        turns = rnd.randint(2, 3)
        ring = [P(x + 13 * math.cos(a), z + 7 * math.sin(a) + a * 1.6, -0.22 - 0.06 * math.sin(a)) for a in [k * 0.35 for k in range(turns * 18)]]
        flora.tube(bm, ring, [2.0 * PX] * len(ring), ring=6, bark=0.0)
    for x in (-50, 30):
        tendril(bm, curl(x, -88, rnd.uniform(-4, 4), -rnd.uniform(4, 7), n=6, seed=x % 7), 2.0, 0.5, y=-0.15)
    for v in bm.verts:          # lopsided: lean the whole bundle a little and sag one corner
        v.co.x += v.co.z * 0.06
        v.co.z -= max(0.0, v.co.x) * 0.05
    finish_bm("crate", bm, mat)
    lights_back(scale=1.0)
    render(out(SPR, "crate.png"))


# ====================================================================== pause art
def build_pause():
    W, H = 900, 500
    setup(W, H, SAMPLES)
    P = lambda x, z, y=0.0: Vector((x * PX, y, z * PX))
    mat = mat_ink("root", rim=0.85)
    bm = bmesh.new()
    rnd = random.Random(31)
    # A heavy root comes in from the top-left edge; a swing of two thin roots hangs from it
    # with a curled leaf for a seat. Everything sits in the left 40%, buttons go on the right.
    beam = [P(-470 + 30 * t, 250 - 14 * t - 40 * t * t, 0) for t in [i / 12 for i in range(13)]]
    beam = [P(-470 + 330 * u, 262 - 30 * u - 26 * math.sin(u * 2.4), 0) for u in [i / 14 for i in range(15)]]
    flora.tube(bm, beam, [(20 - 12 * i / 14) * PX for i in range(15)], ring=10, bark=0.25)
    for i in range(7):
        u = rnd.uniform(0.1, 0.95)
        b = beam[int(u * 14)]
        tendril(bm, curl(b.x / PX, b.z / PX - 4, rnd.uniform(-10, 10), -rnd.uniform(30, 110), n=10, seed=i), rnd.uniform(2, 3.5), 0.5)
    for i in range(10):
        b = beam[rnd.randint(2, 14)]
        flora.leaf_card(bm, b + Vector((rnd.uniform(-0.1, 0.1), -0.05, rnd.uniform(-0.15, 0.05))), Vector((rnd.uniform(-.4, .4), -1, rnd.uniform(-.3, .3))).normalized(),
                        Vector((rnd.uniform(-1, 1), 0, -0.6)).normalized(), rnd.uniform(0.09, 0.15), "oval")
    # swing ropes (slightly uneven) from the beam down to the leaf seat
    sx, sz = -250, -100
    for dx, top in ((-42, beam[7]), (42, beam[10])):
        bottom = P(sx + dx, sz + 6)
        pts = [top.lerp(bottom, t) + Vector((math.sin(t * 3) * 0.04, 0, 0)) for t in [k / 12 for k in range(13)]]
        flora.tube(bm, pts, [2.2 * PX] * 13, ring=6, bark=0.0)
    # leaf seat: a long curled leaf seen from the front (a crescent with a rolled tip)
    prev = None
    n = 28
    for i in range(n + 1):
        t = i / n
        x = sx - 78 + 156 * t
        zc = sz - 10 * math.sin(t * math.pi) + 26 * max(0.0, t - 0.8) ** 2 * 25
        w = 11 * math.sin(math.pi * min(1.0, t * 1.04)) + 1.5
        a = bm.verts.new((x * PX, -0.22, (zc + w * 0.35) * PX))
        b = bm.verts.new((x * PX, -0.22, (zc - w) * PX))
        if prev:
            bm.faces.new((prev[0], prev[1], b, a))
        prev = (a, b)
    flora.tube(bm, [P(sx - 78 + 156 * k / 10, sz - 10 * math.sin(k / 10 * math.pi) - 2, -0.23) for k in range(11)], [1.2 * PX] * 11, ring=5, bark=0.0)
    tendril(bm, curl(sx + 70, sz, 10, 14, n=8, seed=4), 3.0, 1.0, y=-0.2)   # rolled leaf tip
    # a small lantern hanging from the beam at the far left
    lx, lz = -400, 120
    flora.tube(bm, [beam[2] + Vector((0, 0, -0.1)), P(lx, lz + 26)], [1.4 * PX, 1.4 * PX], ring=5)
    bmesh.ops.create_cone(bm, cap_ends=True, segments=12, radius1=11 * PX, radius2=3 * PX, depth=7 * PX, matrix=Matrix.Translation(P(lx, lz + 20)))
    bmesh.ops.create_cone(bm, cap_ends=True, segments=12, radius1=9 * PX, radius2=9 * PX, depth=3 * PX, matrix=Matrix.Translation(P(lx, lz - 14)))
    for k in range(5):
        a = k * 2 * math.pi / 5
        flora.tube(bm, [Vector(((lx + math.cos(a) * 8.5) * PX, math.sin(a) * 8.5 * PX, (lz - 13) * PX)), Vector(((lx + math.cos(a) * 8.5) * PX, math.sin(a) * 8.5 * PX, (lz + 17) * PX))], [1.1 * PX] * 2, ring=5, bark=0.0)
    finish_bm("roots", bm, mat)
    gl = bmesh.new()
    bmesh.ops.create_cone(gl, cap_ends=True, segments=16, radius1=8 * PX, radius2=7 * PX, depth=26 * PX, matrix=Matrix.Translation(P(lx, lz + 2)))
    finish_bm("glass", gl, mat_haze("glass", "#ffe9cc", strength=2.2, alpha=0.85))
    pl = bpy.data.lights.new("lamp", "POINT"); pl.energy = 9.0; pl.color = hexcol(WARM)[:3]; pl.shadow_soft_size = 0.06
    lo = bpy.data.objects.new("lamp", pl); link(lo); lo.location = (lx * PX, -0.3, lz * PX)
    lights_back(scale=3.2)
    p = out(UI, "pause_art.png")
    render(p)
    # composite the dozing jelly onto the seat (eyes as closed lids: darken the eye band)
    import subprocess
    subprocess.run(["python3", "-c", f"""
from PIL import Image, ImageDraw, ImageFilter
art = Image.open({p!r}).convert('RGBA')
hero = Image.open({os.path.join(SPR, 'hero_0.png')!r}).convert('RGBA')
k = 62 / 56
h = hero.resize((round(192 * k), round(192 * k)), Image.LANCZOS)
# dozing: cover the eyes with sleepy lids (dark crescents with a thin rim)
d = ImageDraw.Draw(h)
w = h.width
# find the bright eye whites and paint them over with the body's dark glass, then draw closed lids
px = h.load()
eyes = [(x, y) for y in range(int(0.3 * w), int(0.62 * w)) for x in range(int(0.45 * w), int(0.85 * w)) if px[x, y][3] > 200 and sum(px[x, y][:3]) > 520]
if eyes:
    xs = sorted(e[0] for e in eyes); mid = (xs[0] + xs[-1]) / 2
    for grp in ([e for e in eyes if e[0] < mid], [e for e in eyes if e[0] >= mid]):
        if not grp: continue
        gx = [e[0] for e in grp]; gy = [e[1] for e in grp]
        cx, cy = (min(gx) + max(gx)) / 2, (min(gy) + max(gy)) / 2
        r = max(max(gx) - min(gx), max(gy) - min(gy)) / 2 + 3
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(10, 11, 16, 255))
        d.arc((cx - r * 0.75, cy - r * 0.55, cx + r * 0.75, cy + r * 0.45), 20, 160, fill=(214, 218, 222, 255), width=max(2, round(w * 0.014)))
# seat position: leaf centre at (sx, sz) px from the image centre
x = round({W} / 2 + ({sx}) - 96 * k)
y = round({H} / 2 - ({sz}) - 96 * k - 46 * k)
art.alpha_composite(h, (x, y))
# a tiny 'z' trail drawn from three dark leaf flecks
art.save({p!r})
"""], check=True)


if __name__ == "__main__":
    if not ARGS:
        ARGS = ["decor", "lantern", "crate", "pause"]
    for a in ARGS:
        if a.startswith("decor"):
            names = a.split(":", 1)[1].split(",") if ":" in a else list(DECOR)
            for n in names:
                setup(64, 64, SAMPLES)
                DECOR[n]()
        elif a == "lantern":
            build_lantern()
        elif a == "crate":
            build_crate()
        elif a == "pause":
            build_pause()
