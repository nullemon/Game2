"""Mosswing UI art kit, "silhouette" direction, modelled and rendered in Blender (Cycles).

Every piece of UI chrome is a black organic form that belongs to the game's
silhouette world: soft irregular edges, thin roots and tendrils, a thin neutral
backlight rim, and neutral light (never orange or gold) where something should
glow. Outputs go to game/assets/ui/ (launcher icons to android/.../mipmap-*);
names, sizes and 9-slice insets are what game/js/ui.js expects.

  /tmp/claude-0/bvenv/bin/python blender/ui_art.py [names...] [--preview]
  names: btn panel card toast icons stars thread beads pad glow launcher  (default: all)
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
from ui_art_lib import (PX, setup, lights_back, light, rounded_rect, star_pts, circle_pts, shape, organic, tendril, curl,
                        finish_bm, mat_ink, mat_white, glow_card, sdf_rect, sdf_ellipse, RIM)
import flora

OUT = os.path.join(ROOT, "game", "assets", "ui")
ARGS = [a for a in sys.argv[1:] if not a.startswith("--")]
PREVIEW = "--preview" in sys.argv
SAMPLES = 16 if PREVIEW else 56
PREV = "/tmp/claude-0/ui_art_prev"


def out(name):
    return os.path.join(OUT if not PREVIEW else PREV, name)


def roots(name, mat, strands):
    """strands: list of (points_px, r0_px, r1_px)."""
    bm = bmesh.new()
    for pts, r0, r1 in strands:
        tendril(bm, pts, r0, r1)
    return finish_bm(name, bm, mat)


# ====================================================================== buttons
def build_btn(variant):
    W, H = 480, 112
    setup(W, H, SAMPLES)
    rim = {"base": 0.55, "hover": 1.25, "primary": 0.8}[variant]
    inner = {"base": 0.0, "hover": 0.004, "primary": 0.0}[variant]
    mat = mat_ink("ink", rim=rim, inner=inner)
    slab = shape("slab", [rounded_rect(436, 80, 38, seed=3, wobble=6.0, chips=6)], 22, 7, mat)
    organic(slab, voxel_px=1.2, disp_px=4.0, scale=0.35, seed=1)
    # two thin roots: one curling off the right end, a shorter one off the lower left
    roots("roots", mat, [
        (curl(208, -14, 18, -30, n=12, seed=2), 3.2, 0.7),
        (curl(-206, -20, -14, -22, n=9, seed=5), 2.4, 0.6),
        (curl(214, 10, 14, 18, n=7, seed=8), 1.8, 0.5),
    ])
    if variant == "primary":
        glow_card("halo", W, H, lambda nb: sdf_rect(nb, 2.2, 0.42, 0.36), reach=0.16, strength=3.0, alpha=0.9)
    if variant == "hover":
        glow_card("halo", W, H, lambda nb: sdf_rect(nb, 2.2, 0.42, 0.36), reach=0.12, strength=1.6, alpha=0.45)
    lights_back(scale=1.2, power=1.3 if variant == "hover" else 1.0)
    render(out({"base": "btn.png", "hover": "btn_hover.png", "primary": "btn_primary.png"}[variant]))


# ====================================================================== panel
def build_panel():
    W = H = 640
    setup(W, H, SAMPLES)
    mat = mat_ink("ink", rim=0.5)
    holes = []
    for hx, hz, hr in ((-236, 214, 7), (244, -196, 5), (-226, -206, 4), (252, 226, 3)):
        holes.append([[x + hx * PX, z + hz * PX] for x, z in circle_pts(hr, 24, seed=hx % 17, wobble=0.8)])
    slab = shape("slab", [rounded_rect(572, 540, 64, seed=11, wobble=13.0, chips=10, step=4)] + holes, 26, 8, mat)
    slab.location.z = 0.12
    organic(slab, voxel_px=1.5, disp_px=6.0, scale=0.45, seed=2)
    rnd = random.Random(4)
    strands = []
    # hanging roots under the bottom edge (mostly in the corner zones so 9-slice stretching leaves them alone)
    for x in (-262, -238, -206, 214, 240, 266, -40, 52):
        L = rnd.uniform(22, 44) if abs(x) > 100 else rnd.uniform(14, 24)
        strands.append((curl(x + rnd.uniform(-6, 6), -254, rnd.uniform(-6, 6), -L, n=10, seed=int(x) % 97), rnd.uniform(2.4, 3.6), 0.6))
    # a couple creeping over the top corners
    strands.append((curl(-280, 270, -12, 26, n=8, seed=3), 2.6, 0.6))
    strands.append((curl(276, 272, 14, 20, n=8, seed=9), 2.2, 0.5))
    roots("roots", mat, strands)
    lights_back(scale=2.0)
    render(out("panel.png"))


# ====================================================================== card frame (roots around a window)
def build_card(hi):
    W, H = 660, 760
    setup(W, H, SAMPLES)
    mat = mat_ink("ink", rim=0.9 if hi else 0.55)
    hw, hh = W / 2 - 34, H / 2 - 34
    rnd = random.Random(21)
    strands = []
    per = 2 * (2 * hw + 2 * hh)
    for s in range(4):
        pts = []
        n = 220
        ph = rnd.uniform(0, 6)
        for i in range(n + 1):
            t = i / n * per
            # walk the perimeter
            if t < 2 * hw:
                x, z, nx, nz = -hw + t, hh, 0, 1
            elif t < 2 * hw + 2 * hh:
                x, z, nx, nz = hw, hh - (t - 2 * hw), 1, 0
            elif t < 4 * hw + 2 * hh:
                x, z, nx, nz = hw - (t - 2 * hw - 2 * hh), -hh, 0, -1
            else:
                x, z, nx, nz = -hw, -hh + (t - 4 * hw - 2 * hh), -1, 0
            off = 9 * math.sin(t / 37 + ph + s * 1.7) + 4 * math.sin(t / 13 + s)
            pts.append((x + nx * off, z + nz * off))
        strands.append((pts, rnd.uniform(6.5, 10.0), rnd.uniform(6.0, 9.5)))
    # twigs at the corners, reaching outward and inward
    for sx in (-1, 1):
        for sz in (-1, 1):
            cx, cz = sx * hw, sz * hh
            strands.append((curl(cx, cz, sx * 22, sz * 26, n=8, seed=int(cx + cz) % 53), 4.0, 0.7))
            strands.append((curl(cx - sx * 30, cz, -sx * 6, -sz * 30, n=8, seed=int(cx - cz) % 41), 3.0, 0.6))
    roots("roots", mat, strands)
    if hi:
        glow_card("halo", W, H, lambda nb: nb.math("ABSOLUTE", sdf_rect(nb, hw * PX, hh * PX, 0.05)), reach=0.34,
                  strength=3.0, alpha=0.85)
    lights_back(scale=2.2)
    render(out("card_frame_hi.png" if hi else "card_frame.png"))


# ====================================================================== toast (a little slab hung on tendrils)
def build_toast():
    W, H = 640, 150
    setup(W, H, SAMPLES)
    mat = mat_ink("ink", rim=0.6)
    slab = shape("slab", [rounded_rect(596, 90, 40, seed=31, wobble=6.0, chips=6)], 22, 7, mat)
    slab.location.z = -0.22
    organic(slab, voxel_px=1.3, disp_px=3.0, scale=0.3, seed=4)
    strands = []
    for sx in (-1, 1):
        x = sx * 284
        pts = [(x + sx * 3 * math.sin(i * 0.7), -0.0 + 75 - i * (75 - 22) / 10) for i in range(11)]
        strands.append((pts, 1.6, 2.4))
        strands.append((curl(x, 72, sx * 10, -4, n=5, seed=7 + sx), 1.6, 0.5))
    roots("ties", mat, strands)
    lights_back(scale=1.4)
    render(out("toast.png"))


# ====================================================================== icons
def build_icon_bg(hover):
    setup(128, 128, SAMPLES)
    mat = mat_ink("ink", rim=1.4 if hover else 0.6, inner=0.0)
    peb = shape("pebble", [circle_pts(50, seed=7, wobble=4.0)], 22, 8, mat)
    organic(peb, voxel_px=1.0, disp_px=2.0, scale=0.25, seed=3)
    roots("root", mat, [(curl(36, -38, 14, -16, n=7, seed=4), 2.2, 0.5)])
    if hover:
        glow_card("halo", 128, 128, lambda nb: sdf_ellipse(nb, 0.36, 0.36), reach=0.3, strength=3.2, alpha=1.0)
    lights_back(scale=0.5)
    render(out("icon_bg_hover.png" if hover else "icon_bg.png"))


def poly(*pts):
    return [[x * PX, z * PX] for x, z in pts]


def stroke_path(pts, w):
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


def glyph_scene(name, loops_list):
    setup(128, 128, SAMPLES)
    white = mat_white("white", emit=1.5)
    for i, loops in enumerate(loops_list):
        o = shape(f"g{i}", loops, 4, 1.4, white, y=-0.12)
        organic(o, voxel_px=0.7, disp_px=0.6, scale=0.15, seed=i, smooth=0.3)
    glow_card("glow", 128, 128, lambda nb: sdf_ellipse(nb, 0.14, 0.14), reach=0.12, strength=0.5, alpha=0.1, y=-0.05)
    lights_back(scale=0.5)
    render(out(name))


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
    c = arc(2, 2, 14, 200, -60, 20)
    glyph_scene("icon_back.png", [[stroke_path(c, 5)], [poly((-18, -2), (-6, 12), (-4, -6))]])


# ====================================================================== stars
def build_stars():
    setup(128, 128, SAMPLES)
    mat = mat_ink("ink", rim=1.6, rim_pow=3.0)
    st = shape("star", [star_pts(52, 23, seed=1)], 14, 4, mat)
    organic(st, voxel_px=0.9, disp_px=1.6, scale=0.2, seed=5)
    glow_card("halo", 128, 128, lambda nb: sdf_ellipse(nb, 0.22, 0.22), reach=0.42, strength=3.6, alpha=1.0)
    lights_back(scale=0.5, power=1.4)
    render(out("star_full.png"))
    setup(128, 128, SAMPLES)
    mat = mat_ink("ink", rim=0.22)
    st = shape("star", [star_pts(52, 23, seed=1)], 14, 4, mat)
    organic(st, voxel_px=0.9, disp_px=1.6, scale=0.2, seed=5)
    lights_back(scale=0.5, power=0.4)
    render(out("star_empty.png"))


# ====================================================================== progress thread + beads
def build_thread():
    W, H = 1024, 48
    setup(W, H, SAMPLES)
    mat = mat_ink("ink", rim=0.7)
    rnd = random.Random(4)
    # periodic over the width so it tiles as well as stretches
    pts = [(-W / 2 - 20 + t * 4, 2.0 * math.sin((t * 4) / W * 2 * math.pi * 6) + 1.0 * math.sin((t * 4) / W * 2 * math.pi * 17))
           for t in range(int((W + 40) / 4) + 1)]
    bm = bmesh.new()
    tendril(bm, pts, 2.6, 2.6, ring=6)
    leaves = bmesh.new()
    for i in range(0, len(pts), 6):
        x, z = pts[i]
        side = 1 if (i // 6) % 2 else -1
        flora.leaf_card(leaves, Vector((x * PX, -0.01, z * PX)), Vector((0, -1, 0)),
                        Vector((0.4 * side, 0, side)).normalized(), rnd.uniform(7, 11) * PX, "oval")
    finish_bm("vine", bm, mat)
    finish_bm("leaves", leaves, mat_ink("leafink", rim=0.5))
    lights_back(scale=1.5)
    render(out("thread.png"))


def build_beads():
    rnd = random.Random(2)
    # lit: a black seed with soft white light glowing from behind it
    setup(64, 64, SAMPLES)
    bm = bmesh.new()
    flora.lumpy_blob(bm, Vector((0, 0, 0)), 0.1, rnd, squash=1.2, subdiv=3, rough=0.1)
    finish_bm("seed", bm, mat_ink("ink", rim=1.4))
    glow_card("halo", 64, 64, lambda nb: sdf_ellipse(nb, 0.05, 0.05), reach=0.26, strength=3.2, alpha=0.95)
    lights_back(scale=0.3)
    render(out("bead_lit.png"))
    # off: black seed, faint rim
    setup(64, 64, SAMPLES)
    bm = bmesh.new()
    flora.lumpy_blob(bm, Vector((0, 0, 0)), 0.1, rnd, squash=1.2, subdiv=3, rough=0.12)
    finish_bm("seed", bm, mat_ink("ink", rim=0.5))
    lights_back(scale=0.3, power=0.6)
    render(out("bead_off.png"))
    # gate: a black ring
    setup(64, 64, SAMPLES)
    r = shape("ring", [circle_pts(21, 48, seed=5, wobble=1.2), circle_pts(12, 40, seed=6, wobble=0.8)], 8, 3, mat_ink("ink", rim=0.9))
    organic(r, voxel_px=0.6, disp_px=0.8, scale=0.12, seed=6)
    lights_back(scale=0.3)
    render(out("bead_gate.png"))
    # you: a tiny dark glass jelly with two soft-white eyes
    setup(64, 64, SAMPLES)
    bm = bmesh.new()
    flora.lumpy_blob(bm, Vector((0, 0, 0)), 0.17, rnd, squash=0.95, subdiv=4, rough=0.0)
    gl = bpy.data.materials.new("jglass")
    gl.use_nodes = True
    p = gl.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = hexcol("#0a0c10")
    p.inputs["Roughness"].default_value = 0.12
    p.inputs["Coat Weight"].default_value = 1.0
    finish_bm("jelly", bm, gl)
    for sx in (-1, 1):
        e = bmesh.new()
        flora.lumpy_blob(e, Vector((0.06 + sx * 0.045, -0.15, 0.03)), 0.04, rnd, subdiv=2, rough=0)
        finish_bm("eye", e, mat_white("eye", emit=1.0))
    lights_back(scale=0.35, power=1.2)
    render(out("bead_you.png"))


# ====================================================================== Flex-mode pad
def build_pad(lit):
    W = H = 512
    setup(W, H, SAMPLES)
    mat = mat_ink("ink", rim=0.9 if lit else 0.55)
    rnd = random.Random(12)
    strands = []
    for s in range(5):
        R = 186 + rnd.uniform(-8, 8)
        ph = rnd.uniform(0, 6)
        pts = []
        for i in range(181):
            a = 2 * math.pi * i / 180
            rr = R + 10 * math.sin(a * 5 + ph + s) + 5 * math.sin(a * 13 + s * 2)
            pts.append((math.cos(a) * rr, math.sin(a) * rr))
        strands.append((pts, rnd.uniform(9, 14), rnd.uniform(9, 14)))
    for k in range(7):  # little roots escaping the ring
        a = rnd.uniform(0, 2 * math.pi)
        x, z = math.cos(a) * 196, math.sin(a) * 196
        strands.append((curl(x, z, math.cos(a) * 34, math.sin(a) * 34, n=8, seed=k), 5.0, 0.8))
    roots("ring", mat, strands)
    # the hollow: a dark disc set back, with neutral light deep inside
    disc = shape("hollow", [circle_pts(176, seed=3, wobble=2.0)], 8, 3, mat_ink("hollowink", rim=0.2), y=0.18)
    glow_card("core", W, H, lambda nb: sdf_ellipse(nb, 0.25, 0.25), reach=1.45, strength=1.8 if lit else 0.55,
              alpha=0.75 if lit else 0.32, y=0.1, color="#e6f1ee", haze=0.35)
    lights_back(scale=2.0)
    render(out("deck_pad_lit.png" if lit else "deck_pad.png"))


# ====================================================================== glow pool (light behind black text)
def build_glow():
    W, H = 512, 256
    setup(W, H, SAMPLES)
    glow_card("pool", W, H, lambda nb: sdf_ellipse(nb, 0.9, 0.3), reach=0.62, strength=2.2, alpha=0.95, y=0.0, haze=0.4)
    render(out("glow_pool.png"))


# ====================================================================== launcher icon
def build_launcher():
    W = H = 512
    setup(W, H, SAMPLES, opaque=True)
    import bpy as _b
    s = _b.context.scene
    s.world.node_tree.nodes["Background"].inputs[0].default_value = hexcol("#050506")
    s.world.node_tree.nodes["Background"].inputs[1].default_value = 1.0
    # backlight glow behind where the jelly sits
    glow_card("halo", W, H, lambda nb: sdf_ellipse(nb, 0.55, 0.5), reach=1.5, strength=1.5,
              alpha=0.85, y=0.5, color="#e9efed", haze=0.3)
    mat = mat_ink("ink", rim=0.9)
    rnd = random.Random(5)
    strands = []
    for k in range(9):  # black roots rising from the bottom, framing the jelly
        x = rnd.uniform(-250, 250)
        side = -1 if x < 0 else 1
        strands.append((curl(x, -270, side * rnd.uniform(10, 60), rnd.uniform(70, 170), n=12, seed=k), rnd.uniform(5, 11), 0.9))
    roots("roots", mat, strands)
    ground = shape("ground", [rounded_rect(620, 120, 50, seed=8, wobble=8.0)], 30, 8, mat)
    ground.location.z = -2.55
    organic(ground, voxel_px=2.0, disp_px=6.0, scale=0.4, seed=8)
    lights_back(scale=2.0)
    os.makedirs(PREV, exist_ok=True)
    render(os.path.join(PREV, "launcher_bg.png"))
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
k = 2.2
h = hero.resize((round(192 * k), round(192 * k)), Image.LANCZOS)
bg.alpha_composite(h, (256 - round(96 * k), 226 - round(96 * k)))
mask = Image.new("L", bg.size, 0)
ImageDraw.Draw(mask).rounded_rectangle((8, 8, 503, 503), radius=118, fill=255)
mask = mask.filter(ImageFilter.GaussianBlur(1.2))
bg.putalpha(mask)
bg.save(sys.argv[2])
if sys.argv[4] == "1":
    for name, s in dict(mdpi=48, hdpi=72, xhdpi=96, xxhdpi=144, xxxhdpi=192).items():
        bg.resize((s, s), Image.LANCZOS).save(f"{sys.argv[3]}/mipmap-{name}/ic_launcher.png")
print("launcher ok")
'''
    res_dir = os.path.join(ROOT, "android", "app", "src", "main", "res")
    subprocess.run(["python3", "-c", code, os.path.join(ROOT, "game", "assets", "sprites", "hero_0.png"),
                    out("launcher_512.png"), res_dir, "0" if PREVIEW else "1"], check=True)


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
    "glow": build_glow,
    "launcher": build_launcher,
}

if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    os.makedirs(PREV, exist_ok=True)
    for name in (ARGS or list(BUILDERS)):
        BUILDERS[name]()
