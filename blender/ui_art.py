"""Mosswing UI art kit, modelled and rendered in Blender (Cycles).

Every piece of UI chrome (buttons, panels, card frames, plaque, icons, stars,
progress thread, Flex-mode pad, launcher icon) is a lit 3D object: carved dark
wood/stone with bevels, moss and leaves, warm grazing light. Outputs go to
game/assets/ui/ (launcher icons to android/.../mipmap-*).

  /tmp/claude-0/bvenv/bin/python blender/ui_art.py [names...] [--preview]
  names: btn panel card toast icons stars thread beads pad launcher  (default: all)
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa
import bmesh
from mathutils import Vector

from common import ROOT, render, hexcol
from ui_art_lib import (PX, setup, lights_carved, light, rounded_rect, star_pts, circle_pts, shape, mat_wood, mat_stone,
                        mat_gold, mat_cream, mat_plant, mat_glow, tufts, leaves_at, vine, finish_bm)
import flora

OUT = os.path.join(ROOT, "game", "assets", "ui")
ARGS = [a for a in sys.argv[1:] if not a.startswith("--")]
PREVIEW = "--preview" in sys.argv
SAMPLES = 16 if PREVIEW else 64


def out(name):
    return os.path.join(OUT if not PREVIEW else "/tmp/claude-0/ui_art_prev", name)


def plants(rnd):
    return bmesh.new(), bmesh.new(), bmesh.new()  # grass, leaves, vine wood


def plant_objects(grass, leaves, wood):
    finish_bm("grass", grass, mat_plant("grass", "#1f2a12", "#8fa858"))
    finish_bm("leaves", leaves, mat_plant("leaves", "#1c2611", "#6f8a3e"))
    finish_bm("vinewood", wood, mat_wood("vinewood", "#16110b", "#2b2015", bump=0.2))


# ====================================================================== buttons
def build_btn(variant):
    W, H = 480, 112
    setup(W, H, SAMPLES)
    bev = 7
    outline = rounded_rect(W - 22 - 2 * bev, H - 24 - 2 * bev, 26, seed=11, jitter=0.4, wobble=1.2)
    wood = mat_wood("btnwood", "#120c08", "#2a1c11", bump=0.45)
    shape("slab", [outline], 18, bev, wood)
    if variant == "primary":
        ring_o = rounded_rect(W - 48, H - 50, 18, seed=12, jitter=0.25, wobble=0.5)
        ring_i = rounded_rect(W - 56, H - 58, 14, seed=12, jitter=0.25, wobble=0.5)
        shape("inlay", [ring_o, ring_i], 2, 0.8, mat_gold("gold"), y=-0.085)
    rnd = random.Random(5)
    grass, leaves, vw = plants(rnd)
    top = (H - 24) / 2
    for sx in (-1, 1):
        x = sx * (W / 2 - 42)
        tufts(grass, rnd, x, top, 16, h_px=(6, 15), spread_px=14)
        tufts(grass, rnd, x + sx * 18, top - 3, 6, h_px=(4, 9), spread_px=6)
        leaves_at(leaves, rnd, x + sx * 8, top + 3, 3, size_px=(5, 8))
    plant_objects(grass, leaves, vw)
    if variant == "hover":
        lights_carved(warm=1.45, key="#ffcf8f", rim="#ffb35c")
        light('POINT', (0, -1.2, 0.9), (0, 0, 0), 40, "#ffb866", size=0.4)
    else:
        lights_carved()
    render(out({"base": "btn.png", "hover": "btn_hover.png", "primary": "btn_primary.png"}[variant]))


# ====================================================================== panel
def build_panel():
    W = H = 640
    setup(W, H, SAMPLES)
    bev = 10
    outline = rounded_rect(W - 60 - 2 * bev, H - 70 - 2 * bev, 34, seed=21, jitter=0.9, wobble=3.0, chips=6)
    stone = mat_stone("tablet", "#121110", "#2a2520", cracks=0.45, crack_scale=0.8, moss=0.9)
    shape("tablet", [outline], 26, bev, stone)
    rnd = random.Random(9)
    grass, leaves, vw = plants(rnd)
    top = (H - 70) / 2
    # moss creeping along the top edge, thicker toward the corners
    for x in range(-280, 281, 12):
        k = 0.45 + 0.55 * (abs(x) / 280) ** 1.5
        if rnd.random() < 0.85:
            tufts(grass, rnd, x, top, int(4 + 10 * k), h_px=(5, 11 + 12 * k), spread_px=9)
    # vines curling over two corners (top-left, bottom-right)
    tl = [(-300 + t * 3, top - 70 + 80 * math.sin(t / 26 * math.pi / 2) + 6 * math.sin(t * 0.7)) for t in range(27)]
    tl += [(-300 + 78 + t * 4, top + 6 + 3 * math.sin(t * 0.9)) for t in range(1, 16)]
    vine(vw, leaves, rnd, tl, r_px=2.2, leaf_every=2)
    br = [(300 - t * 3, -top + 70 - 80 * math.sin(t / 26 * math.pi / 2) - 6 * math.sin(t * 0.6)) for t in range(27)]
    br += [(300 - 78 - t * 4, -top - 6 - 3 * math.sin(t * 0.8)) for t in range(1, 14)]
    vine(vw, leaves, rnd, br, r_px=2.0, leaf_every=2)
    plant_objects(grass, leaves, vw)
    lights_carved(scale=2.6)
    render(out("panel.png"))


# ====================================================================== card frame
def build_card(hi):
    W, H = 660, 760
    setup(W, H, SAMPLES)
    bev = 6
    outer = rounded_rect(W - 40 - 2 * bev, H - 40 - 2 * bev, 40, seed=31, jitter=0.7, wobble=2.0)
    inner = rounded_rect(W - 40 - 2 * 46, H - 40 - 2 * 46, 22, seed=32, jitter=0.6, wobble=1.6)
    wood = mat_wood("framewood", "#130d08" if not hi else "#1c130a", "#2f2014" if not hi else "#4a3118", bump=0.6)
    shape("frame", [outer, inner], 22, bev, wood)
    rnd = random.Random(14)
    grass, leaves, vw = plants(rnd)
    # roots twisting along the frame: two strands per side, crossing over
    def side(p0, p1, n, amp, seed):
        r = random.Random(seed)
        pts = []
        for i in range(n + 1):
            t = i / n
            x = p0[0] + (p1[0] - p0[0]) * t
            z = p0[1] + (p1[1] - p0[1]) * t
            nx, nz = -(p1[1] - p0[1]), (p1[0] - p0[0])
            L = math.hypot(nx, nz) or 1
            o = amp * math.sin(t * math.pi * 3 + seed) + r.uniform(-1.5, 1.5)
            pts.append((x + nx / L * o, z + nz / L * o))
        return pts
    hw, hh = (W - 40) / 2 - 22, (H - 40) / 2 - 22
    edges = [((-hw, hh), (hw, hh)), ((hw, hh), (hw, -hh)), ((hw, -hh), (-hw, -hh)), ((-hw, -hh), (-hw, hh))]
    roots = bmesh.new()
    for k, (a, b) in enumerate(edges):
        for s in (0, 1):
            pts = side(a, b, 60, 10 + 4 * s, k * 2 + s)
            vine(roots, leaves, rnd, pts, r_px=12.0 - 4 * s, leaf_every=99, y=-0.2 - 0.08 * s)
    # leafy knots at the four corners, moss on the top bar
    for cx, cz in ((-hw, hh), (hw, hh), (hw, -hh), (-hw, -hh)):
        leaves_at(leaves, rnd, cx, cz, 14, size_px=(9, 16), y=-0.28)
    for x in range(-int(hw), int(hw), 16):
        if rnd.random() < 0.6:
            tufts(grass, rnd, x, hh + 22, 4, h_px=(4, 11), spread_px=8, y=-0.1)
    plant_objects(grass, leaves, vw)
    finish_bm("roots", roots, mat_stone("rootbark", "#24170e" if not hi else "#2e1d10", "#5c3e22" if not hi else "#7a5228", moss=0.9))
    if hi:
        lights_carved(warm=1.6, key="#ffd08a", rim="#ffbf6a", scale=2.6)
        light('AREA', (0, -3.0, 0.0), (0, 0, 0), 120, "#ffc36e", size=5)
    else:
        lights_carved(scale=2.6)
    render(out("card_frame_hi.png" if hi else "card_frame.png"))


# ====================================================================== toast plaque
def build_toast():
    W, H = 640, 150
    setup(W, H, SAMPLES)
    bev = 5
    outline = rounded_rect(W - 30 - 2 * bev, H - 46 - 2 * bev, 18, seed=41, jitter=0.6, wobble=1.5, chips=3)
    shape("plaque", [outline], 18, bev, mat_wood("plaquewood", "#1c120a", "#4a311a", bump=0.9))
    # two plank seams (shallow grooves) near the edges only, so the centre stretches cleanly
    rnd = random.Random(3)
    grass, leaves, vw = plants(rnd)
    top = (H - 46) / 2
    # little vine ropes from the top corners up to the frame edge
    for sx in (-1, 1):
        x0 = sx * (W / 2 - 50)
        pts = [(x0 + sx * 2 * math.sin(t * 0.8), top - 6 + t * 3.4) for t in range(12)]
        vine(vw, leaves, rnd, pts, r_px=2.6, leaf_every=2, leaf_size=(6, 10))
        leaves_at(leaves, rnd, x0, top, 5, size_px=(6, 10))
    # iron nails
    nail = mat_stone("nail", "#2a2522", "#4a423a")
    for sx in (-1, 1):
        for sz in (-1, 1):
            p = circle_pts(4.5, 16, seed=sx * 3 + sz)
            ob = shape("nail", [p], 4, 1.5, nail, y=-0.09)
            ob.location.x += sx * (W / 2 - 34) * PX
            ob.location.z += sz * (top - 14) * PX
    plant_objects(grass, leaves, vw)
    lights_carved()
    render(out("toast.png"))


# ====================================================================== icons
def build_icon_bg(hover):
    setup(128, 128, SAMPLES)
    disc = circle_pts(52, 72, seed=51, jitter=0.5, wobble=1.3)
    shape("disc", [disc], 14, 6, mat_stone("disc", "#141210", "#2a2520", moss=0.8))
    rnd = random.Random(8)
    grass, leaves, vw = plants(rnd)
    for a in (100, 80, 60, 120):
        r = 56
        tufts(grass, rnd, math.cos(math.radians(a)) * r, math.sin(math.radians(a)) * r - 2, 4, h_px=(3, 7), spread_px=5)
    plant_objects(grass, leaves, vw)
    if hover:
        lights_carved(warm=1.5, key="#ffcf8f", rim="#ffb35c", scale=0.6)
        light('POINT', (0, -0.6, 0.3), (0, 0, 0), 6, "#ffb866", size=0.2)
    else:
        lights_carved(scale=0.6)
    render(out("icon_bg_hover.png" if hover else "icon_bg.png"))


def glyph_scene(name, loops_list):
    """loops_list: list of loop-sets; each becomes one carved cream inlay piece."""
    setup(128, 128, SAMPLES)
    cream = mat_cream("cream")
    for i, loops in enumerate(loops_list):
        shape(f"g{i}", loops, 6, 1.8, cream)
    lights_carved(scale=0.6)
    render(out(name))


def poly(*pts):
    return [[x * PX, z * PX] for x, z in pts]


def stroke_path(pts, w):
    """Thick polyline (pixels) as one closed outline (for arcs / waves)."""
    left, right = [], []
    for i, (x, z) in enumerate(pts):
        a = pts[max(0, i - 1)]
        b = pts[min(len(pts) - 1, i + 1)]
        dx, dz = b[0] - a[0], b[1] - a[1]
        L = math.hypot(dx, dz) or 1
        nx, nz = -dz / L * w / 2, dx / L * w / 2
        left.append((x + nx, z + nz))
        right.append((x - nx, z - nz))
    return poly(*(left + right[::-1]))


def arc(cx, cz, r, a0, a1, n=16):
    return [(cx + math.cos(math.radians(a0 + (a1 - a0) * i / n)) * r, cz + math.sin(math.radians(a0 + (a1 - a0) * i / n)) * r) for i in range(n + 1)]


def build_icons():
    speaker = poly((-22, -8), (-12, -8), (2, -20), (2, 20), (-12, 8), (-22, 8))
    glyph_scene("icon_sound_on.png", [[speaker], [stroke_path(arc(4, 0, 12, -50, 50), 5)], [stroke_path(arc(4, 0, 22, -55, 55), 5)]])
    glyph_scene("icon_sound_off.png", [[speaker], [stroke_path([(10, -9), (26, 9)], 5)], [stroke_path([(10, 9), (26, -9)], 5)]])
    glyph_scene("icon_pause.png", [[poly((-14, -20), (-5, -20), (-5, 20), (-14, 20))], [poly((5, -20), (14, -20), (14, 20), (5, 20))]])
    def corner(sx, sz, inward):
        a, L = 20, 11
        if not inward:
            return stroke_path([(sx * a, sz * (a - L)), (sx * a, sz * a), (sx * (a - L), sz * a)], 5)
        b = 8
        return stroke_path([(sx * b, sz * (b + L)), (sx * b, sz * b), (sx * (b + L), sz * b)], 5)
    glyph_scene("icon_fullscreen.png", [[corner(sx, sz, False)] for sx in (-1, 1) for sz in (-1, 1)])
    glyph_scene("icon_fullscreen_exit.png", [[corner(sx, sz, True)] for sx in (-1, 1) for sz in (-1, 1)])
    ring_o = [(math.cos(a) * 11 - 10, math.sin(a) * 11) for a in [i * math.pi / 12 for i in range(24)]]
    ring_i = [(math.cos(a) * 5 - 10, math.sin(a) * 5) for a in [i * math.pi / 12 for i in range(24)]]
    glyph_scene("icon_key.png", [[poly(*ring_o), poly(*ring_i)], [poly((0, -3), (24, -3), (24, 3), (0, 3))],
                                 [poly((14, -3), (18, -3), (18, -11), (14, -11))], [poly((20, -3), (24, -3), (24, -9), (20, -9))]])
    curl = arc(2, 2, 14, 200, -60, 20)
    glyph_scene("icon_back.png", [[stroke_path(curl, 5)], [poly((-18, -2), (-6, 12), (-4, -6))]])


# ====================================================================== stars
def build_stars():
    setup(128, 128, SAMPLES)
    shape("star", [star_pts(54, 23, seed=1)], 14, 4, mat_gold("gold", wear=0.5))
    lights_carved(scale=0.6, warm=1.2)
    light('AREA', (-0.4, -0.8, 0.7), (0, 0, 0), 8, "#fff0d0", size=0.5)
    render(out("star_full.png"))
    setup(128, 128, SAMPLES)
    shape("socket", [star_pts(54, 23, seed=1), star_pts(44, 18, seed=2)], 12, 3, mat_stone("sock", "#16130f", "#2e2822"))
    shape("hollow", [star_pts(45, 19, seed=2)], 4, 1, mat_stone("hollow", "#070605", "#100d0b"), y=0.04)
    lights_carved(scale=0.6)
    render(out("star_empty.png"))


# ====================================================================== progress thread + beads
def build_thread():
    W, H = 1024, 48
    setup(W, H, SAMPLES)
    rnd = random.Random(4)
    grass, leaves, vw = plants(rnd)
    # periodic over the width so it can tile as well as stretch
    pts = [(-W / 2 - 20 + t * 4, 1.5 * math.sin((t * 4) / W * 2 * math.pi * 6) + 0.8 * math.sin((t * 4) / W * 2 * math.pi * 17)) for t in range(int((W + 40) / 4) + 1)]
    vine(vw, leaves, rnd, pts, r_px=3.2, leaf_every=5, leaf_size=(7, 11), y=-0.02)
    plant_objects(grass, leaves, vw)
    lights_carved(scale=1.5)
    render(out("thread.png"))


def build_beads():
    rnd = random.Random(2)
    # lit lantern bead: glass with a warm ember inside and a tiny cap
    setup(64, 64, SAMPLES)
    bm = bmesh.new()
    flora.lumpy_blob(bm, Vector((0, 0, -0.02)), 0.15, rnd, squash=1.05, subdiv=3, rough=0.04)
    finish_bm("glass", bm, mat_glow("ember", "#ffb050", 2.2))
    cap = circle_pts(8, 20, seed=3)
    o = shape("cap", [cap], 6, 2, mat_stone("cap", "#1a1510", "#3a3024"), y=-0.05)
    o.location.z = 0.15
    o.scale = (1.0, 0.5, 1.0)
    lights_carved(scale=0.35)
    render(out("bead_lit.png"))
    # dark seed bead
    setup(64, 64, SAMPLES)
    bm = bmesh.new()
    flora.lumpy_blob(bm, Vector((0, 0, 0)), 0.13, rnd, squash=1.25, subdiv=3, rough=0.12)
    finish_bm("seed", bm, mat_wood("seedwood", "#120c08", "#2e2014", bump=0.4))
    lights_carved(scale=0.35)
    render(out("bead_off.png"))
    # tiny stone ring (the gate)
    setup(64, 64, SAMPLES)
    shape("ring", [circle_pts(20, 40, seed=5, wobble=1.2), circle_pts(11, 32, seed=6)], 8, 3, mat_stone("ring", "#1a1714", "#3a342e", moss=0.9))
    lights_carved(scale=0.35, warm=1.2)
    render(out("bead_gate.png"))
    # you: a tiny dark glass jelly with two cream eyes
    setup(64, 64, SAMPLES)
    bm = bmesh.new()
    flora.lumpy_blob(bm, Vector((0, 0, 0)), 0.17, rnd, squash=0.95, subdiv=4, rough=0.0)
    gl = bpy.data.materials.new("jglass")
    gl.use_nodes = True
    p = gl.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = hexcol("#0b0d14")
    p.inputs["Roughness"].default_value = 0.12
    p.inputs["Coat Weight"].default_value = 1.0
    finish_bm("jelly", bm, gl)
    for sx in (-1, 1):
        e = bmesh.new()
        flora.lumpy_blob(e, Vector((0.06 + sx * 0.045, -0.15, 0.03)), 0.04, rnd, subdiv=2, rough=0)
        finish_bm("eye", e, mat_cream("eye", emit=0.8))
    lights_carved(scale=0.35, warm=1.3)
    render(out("bead_you.png"))


# ====================================================================== Flex-mode pad
def build_pad(lit):
    W = H = 512
    setup(W, H, SAMPLES)
    rnd = random.Random(12)
    grass, leaves, vw = plants(rnd)
    # dark glass dome in the middle of the ring, with a faint glow deep inside
    bm = bmesh.new()
    flora.lumpy_blob(bm, Vector((0, 0.3, 0)), 1.80, rnd, squash=1.0, subdiv=5, rough=0.0)
    dome = bpy.data.materials.new("dome")
    dome.use_nodes = True
    p = dome.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = hexcol("#04070a")
    p.inputs["Roughness"].default_value = 0.32
    p.inputs["Coat Weight"].default_value = 0.35
    p.inputs["Coat Roughness"].default_value = 0.25
    finish_bm("dome", bm, dome)
    core = bmesh.new()
    flora.lumpy_blob(core, Vector((0, -1.2, 0)), 0.95 if not lit else 1.2, rnd, squash=1.0, subdiv=3, rough=0.0)
    gm = bpy.data.materials.new("core")
    gm.use_nodes = True
    nt = gm.node_tree
    nt.nodes.clear()
    o = nt.nodes.new("ShaderNodeOutputMaterial")
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.6
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs[0].default_value = hexcol("#7fd8bc" if not lit else "#b8ffe6")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    mx = nt.nodes.new("ShaderNodeMixShader")
    inv = nt.nodes.new("ShaderNodeMath"); inv.operation = 'SUBTRACT'; inv.inputs[0].default_value = 1.0
    nt.links.new(lw.outputs["Facing"], inv.inputs[1])
    em.inputs["Strength"].default_value = 1.0 if not lit else 2.6
    pw = nt.nodes.new("ShaderNodeMath"); pw.operation = 'POWER'; pw.inputs[1].default_value = 3.0
    nt.links.new(inv.outputs[0], pw.inputs[0])
    sc = nt.nodes.new("ShaderNodeMath"); sc.operation = 'MULTIPLY'; sc.inputs[1].default_value = 0.35 if not lit else 0.6
    nt.links.new(pw.outputs[0], sc.inputs[0])
    nt.links.new(sc.outputs[0], mx.inputs[0])
    nt.links.new(tr.outputs[0], mx.inputs[1])
    nt.links.new(em.outputs[0], mx.inputs[2])
    nt.links.new(mx.outputs[0], o.inputs[0])
    finish_bm("core", core, gm)
    # woven ring: four strands braiding around the rim
    R = 196
    for s in range(4):
        pts = []
        for i in range(181):
            a = 2 * math.pi * i / 180
            rr = R + 9 * math.sin(a * 7 + s * math.pi / 2) + rnd.uniform(-0.6, 0.6)
            pts.append((math.cos(a) * rr, math.sin(a) * rr))
        p3 = [Vector((x * PX, -0.08 - 0.05 * math.sin(i / 180 * 2 * math.pi * 7 + s * math.pi / 2), z * PX)) for i, (x, z) in enumerate(pts)]
        flora.tube(vw, p3, [6.5 * PX] * len(p3), ring=7, bark=0.18, cap=False, seed=s)
    for a in range(0, 360, 14):
        if rnd.random() < 0.7:
            x, z = math.cos(math.radians(a)) * (R + 6), math.sin(math.radians(a)) * (R + 6)
            leaves_at(leaves, rnd, x, z, 2, size_px=(9, 15), y=-0.2)
    for a in (70, 90, 110):
        x, z = math.cos(math.radians(a)) * (R + 12), math.sin(math.radians(a)) * (R + 12)
        tufts(grass, rnd, x, z, 6, h_px=(8, 16), spread_px=10, y=-0.15)
    finish_bm("grass", grass, mat_plant("grass", "#1f2a12", "#8fa858"))
    finish_bm("leaves", leaves, mat_plant("leaves", "#1c2611", "#6f8a3e"))
    finish_bm("roots", vw, mat_wood("roots", "#140e09", "#33231a", bump=0.5))
    lights_carved(scale=2.2, warm=1.0 if not lit else 1.3)
    if lit:
        light('POINT', (0, -2.4, 0), (0, 0, 0), 90, "#a8ffe0", size=1)
    render(out("deck_pad_lit.png" if lit else "deck_pad.png"))


# ====================================================================== launcher icon
def build_launcher():
    W = H = 512
    s = setup(W, H, SAMPLES)
    s.render.film_transparent = False
    rnd = random.Random(3)
    # warm glowing backdrop: a big emissive card with a radial falloff
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=4)
    for v in bm.verts:
        v.co = Vector((v.co.x, 1.5, v.co.y))
    m = bpy.data.materials.new("back")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    o = nt.nodes.new("ShaderNodeOutputMaterial")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Location"].default_value = (0, 0, -0.35)
    mp.inputs["Scale"].default_value = (0.42, 0.42, 0.42)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    g = nt.nodes.new("ShaderNodeTexGradient")
    g.gradient_type = 'SPHERICAL'
    nt.links.new(mp.outputs["Vector"], g.inputs["Vector"])
    r = nt.nodes.new("ShaderNodeValToRGB")
    r.color_ramp.elements[0].color = hexcol("#0a0705")
    r.color_ramp.elements[1].color = hexcol("#f2a65a")
    e1 = r.color_ramp.elements.new(0.55)
    e1.color = hexcol("#6b3a1c")
    nt.links.new(g.outputs["Fac"], r.inputs[0])
    em = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(r.outputs[0], em.inputs[0])
    nt.links.new(em.outputs[0], o.inputs[0])
    finish_bm("back", bm, m)
    # mossy stone the jelly sits on
    st = bmesh.new()
    flora.lumpy_blob(st, Vector((0, 0, -1.95)), 1.25, rnd, squash=0.55, subdiv=4, rough=0.18)
    finish_bm("stone", st, mat_stone("stone", "#121010", "#2a2420", moss=1.0))
    grass = bmesh.new()
    for i in range(70):
        x = rnd.uniform(-1.6, 1.6)
        flora.grass_blade(grass, rnd, Vector((x, rnd.uniform(-0.6, 0.1), -1.32 - 0.25 * (x / 1.6) ** 2)), rnd.uniform(0.08, 0.26), lean=rnd.uniform(-0.6, 0.6))
    finish_bm("grass", grass, mat_plant("grass", "#1f2a12", "#c2d48a", 0.45))
    lights_carved(scale=2.2, warm=1.2)
    render("/tmp/claude-0/ui_art_prev/launcher_bg.png")
    compose_launcher()


def compose_launcher():
    """Composite the jelly hero onto the rendered backdrop, mask to a soft squircle,
    and write the Android mipmaps (PIL lives in the system python, so shell out)."""
    import subprocess
    code = r'''
import sys
from PIL import Image, ImageDraw, ImageFilter
bg = Image.open("/tmp/claude-0/ui_art_prev/launcher_bg.png").convert("RGBA")
hero = Image.open(sys.argv[1]).convert("RGBA")
k = 2.15
h = hero.resize((round(192 * k), round(192 * k)), Image.LANCZOS)
bg.alpha_composite(h, (256 - round(96 * k), 236 - round(96 * k)))
mask = Image.new("L", bg.size, 0)
ImageDraw.Draw(mask).rounded_rectangle((8, 8, 503, 503), radius=118, fill=255)
mask = mask.filter(ImageFilter.GaussianBlur(1.2))
bg.putalpha(mask)
bg.save(sys.argv[2])
for name, s in dict(mdpi=48, hdpi=72, xhdpi=96, xxhdpi=144, xxxhdpi=192).items():
    bg.resize((s, s), Image.LANCZOS).save(f"{sys.argv[3]}/mipmap-{name}/ic_launcher.png")
print("launcher ok")
'''
    res_dir = os.path.join(ROOT, "android", "app", "src", "main", "res")
    subprocess.run(["python3", "-c", code, os.path.join(ROOT, "game", "assets", "sprites", "hero_0.png"),
                    out("launcher_512.png"), res_dir], check=True)


BUILDERS = {
    "btn": lambda: [build_btn(v) for v in ("base", "hover", "primary")],
    "panel": build_panel,
    "card": lambda: [build_card(False), build_card(True)],
    "toast": build_toast,
    "icons": lambda: [build_icon_bg(False), build_icon_bg(True), build_icons()],
    "stars": build_stars,
    "thread": build_thread,
    "beads": build_beads,
    "pad": lambda: [build_pad(False), build_pad(True)],
    "launcher": build_launcher,
}

if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    os.makedirs("/tmp/claude-0/ui_art_prev", exist_ok=True)
    for name in (ARGS or list(BUILDERS)):
        BUILDERS[name]()
