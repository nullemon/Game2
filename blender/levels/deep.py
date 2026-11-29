"""Glowroot Deep (level key `deep`) — parallax background layers rendered with Cycles.

A vast cavern under the forest: colossal dripstone columns, root curtains from an
unseen roof, bioluminescent mushrooms (cyan-teal, a little violet), glowing veins in
the rock, still pools, and thin shafts of daylight through cracks far above.

    /tmp/claude-0/bvenv/bin/python blender/levels/deep.py                     # everything, final
    /tmp/claude-0/bvenv/bin/python blender/levels/deep.py mid --pct 50 --samples 16   # preview a layer
    /tmp/claude-0/bvenv/bin/python blender/levels/deep.py comp               # review composites only

Layers (blender/ART_SPEC.md): sky 1920x1080 opaque, far 3840, mid 6400, near 10240 (RGBA,
wrap-seamless), front 2560x420. Renders -> /tmp/claude-0/deep, WebP -> game/assets/{bg,fg}.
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
import mire_kit as K  # noqa: E402
from mire_kit import Bag, Cam, setup, sun, point, shaft_light, fog_volume, water_plane, wrap_duplicates, world_sky  # noqa: E402
import deep_kit as D  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(HERE))
BG = os.path.join(ROOT, "game", "assets", "bg")
FG = os.path.join(ROOT, "game", "assets", "fg")
SCR = "/tmp/claude-0/deep"
REVIEW = "/tmp/claude-0/review"
SIZES = dict(sky=(1920, 1080), far=(3840, 1080), mid=(6400, 1080), near=(10240, 1080), front=(2560, 420))
# daylight falls steeply from the cracks, leaning a little left and toward the camera
SHAFT_DIR = (-0.22, -0.32, -1.0)
DAY_DIR = (-0.18, 0.25, -1.0)
FILL_DIR = (0.3, 0.8, -0.35)


def light_list(lights):
    for (p, pw, col) in lights:
        point(p, pw, hexcol(col), radius=0.12)


def pnoise(x, y, W, scale, z=0.0, octaves=4):
    th = 2 * math.pi * x / W
    R = W / (2 * math.pi)
    return noise.fractal(Vector((R * math.cos(th) * scale, R * math.sin(th) * scale, y * scale + z)), 0.6, 2.0, octaves)


def periodic(width, terms, seed):
    rnd = random.Random(seed)
    comps = [(k, a, rnd.uniform(0, 2 * math.pi)) for k, a in terms]
    return lambda x: sum(a * math.sin(2 * math.pi * k * x / width + ph) for k, a, ph in comps)


def floor_field(bag, key, x0, x1, y0, y1, nx, ny, fn):
    K.heightfield(bag, key, x0, x1, y0, y1, nx, ny, fn) if hasattr(K, "heightfield") else _hf(bag, key, x0, x1, y0, y1, nx, ny, fn)


def _hf(bag, key, x0, x1, y0, y1, nx, ny, fn):
    b = bag.begin(key)
    rows = []
    for j in range(ny + 1):
        y = y0 + (y1 - y0) * j / ny
        rows.append([b.verts.new((x0 + (x1 - x0) * i / nx, y, fn(x0 + (x1 - x0) * i / nx, y))) for i in range(nx + 1)])
    for j in range(ny):
        for i in range(nx):
            b.faces.new((rows[j][i], rows[j][i + 1], rows[j + 1][i + 1], rows[j + 1][i]))
    bag.end(key, 0.5)


def wall(bag, key, x0, x1, y, z0, z1, nx, nz, W, depth=2.0, scale=0.25, seed=0.0):
    """A rough cavern wall standing in the XZ plane at depth y (displaced in y)."""
    b = bag.begin(key)
    rows = []
    for j in range(nz + 1):
        z = z0 + (z1 - z0) * j / nz
        row = []
        for i in range(nx + 1):
            x = x0 + (x1 - x0) * i / nx
            d = pnoise(x, z, W, scale, seed) * depth + pnoise(x, z, W, scale * 4, seed + 3) * depth * 0.25
            row.append(b.verts.new((x, y + d, z)))
        rows.append(row)
    for j in range(nz):
        for i in range(nx):
            b.faces.new((rows[j][i], rows[j][i + 1], rows[j + 1][i + 1], rows[j + 1][i]))
    bag.end(key, 0.5)


def env(W, fog_y=(-4, 80), dens=0.03, low=0.05, emission_strength=0.5, fog_color=D.FOG, z_floor=0.0,
        day=2.0, shaft=6.0, fill=0.25, world=0.35, top=14.0):
    world_sky(horizon="#2a4a50", zenith="#060b0e", ground="#020304", strength=world)
    key = sun(DAY_DIR, day, hexcol(D.DAY), angle=1.5, name="Day")
    key.visible_volume_scatter = False
    shaft_light(SHAFT_DIR, shaft, hexcol(D.DAY), angle=0.8)
    sun(FILL_DIR, fill, hexcol("#3c6a72"), angle=10, name="Fill")
    fog_volume("fog", -30, W + 30, fog_y[0], fog_y[1], z_floor - 0.5, top, W, color=fog_color, dens=dens, low=low,
               low_h=0.7, z_water=z_floor, patch_scale=0.3, patch_amt=0.6, aniso=0.6, emission="#173a3c",
               emission_strength=emission_strength, dens_h=5.0)


# ============================================================================ SKY (deepest cavern wall)
def build_sky(o):
    Wd, H = 19.2, 10.8
    setup(1920, 1080, samples=o.samples or 48, pct=o.pct, transparent=False, threads=o.threads, exposure=-0.1)
    cam = Cam(0)
    cam.make(Wd / 2, Wd)
    mats = D.deep_mats()
    rnd = random.Random(5)
    bag = Bag("sky")
    # far cavern wall, deep in haze, with faint vein glow
    wall(bag, "rock_far", -6, Wd + 6, 46, -3, 16, 160, 90, Wd * 2, depth=3.0, scale=0.22, seed=2)
    # distant colossal columns fading in the haze, irregularly spaced
    # near plane: dark silhouettes in front of the glowing haze; far plane: dissolving in it
    for (x, y, r) in [(2.0, 24, 1.0), (15.8, 26, 1.3),
                      (5.4, 44, 0.6), (13.6, 48, 0.7), (11.2, 40, 0.45), (15.4, 38, 0.5)]:
        D.column(bag, rnd, "rock_far", x, y, -2.0, 15, r, waist=rnd.uniform(0.3, 0.6), bend=0.3)
    # hanging dripstones from the roof region
    for i in range(26):
        x = rnd.uniform(-1, Wd + 1)
        D.stalactite(bag, rnd, "rock_far", x, rnd.uniform(30, 44), rnd.uniform(11.5, 13), rnd.uniform(1.0, 3.8),
                     rnd.uniform(0.15, 0.5))
    bag.build(mats)
    # the crack: a ragged slot of pale daylight high on the left-centre; shafts fall through haze
    D.crack_gobo("roof", -10, Wd + 10, 0, 60, 13.0, [(7.2, 30, 1.6, 4.0), (12.6, 38, 0.8, 2.4), (3.0, 40, 0.5, 1.6)], res=0.2)
    env(Wd, fog_y=(30, 62), dens=0.05, low=0.04, emission_strength=1.5, day=6.0, shaft=170.0, fill=0.35, top=13,
        fog_color="#9db8b8")
    # distant glow on the cavern floor (mushroom meadows far away) lights the haze from below
    for (x, y, pw) in [(3.0, 34, 260), (10.5, 38, 320), (16.0, 35, 240), (7.0, 42, 200)]:
        point((x, y, 0.6), pw, hexcol(D.GLOW), radius=1.2)


# ============================================================================ FAR
def build_far(o):
    W = 38.4
    setup(3840, 1080, samples=o.samples or 40, pct=o.pct, threads=o.threads, exposure=-0.15)
    cam = Cam(3.5)
    cam.make(W / 2, W)
    mats = D.deep_mats()
    rnd = random.Random(21)
    bag = Bag("far")
    fb = Bag("far_floor")
    zf = 1.9
    # rolling cavern floor with pools in the hollows
    rid = periodic(W, [(1, 0.2), (3, 0.15), (5, 0.1), (9, 0.05)], 3)
    _hf(fb, "rock_far", -30, W + 30, -30, 62, 300, 40, lambda x, y: zf - 0.25 + rid(x) + 0.25 * pnoise(x, y, W, 0.4))
    # three depth planes of columns, clustered with big gaps (not evenly spaced)
    for (x, y, r) in [(2.4, 52, 0.7), (4.0, 46, 1.1), (5.6, 55, 0.5),            # cluster A
                      (13.8, 48, 1.4), (15.6, 56, 0.6), (17.2, 44, 0.8),          # cluster B (big one)
                      (24.6, 53, 0.5), (27.0, 47, 0.9),                           # cluster C
                      (33.0, 50, 1.2), (35.6, 57, 0.6), (37.0, 45, 0.55)]:        # cluster D (wraps)
        D.column(bag, rnd, "rock_far", x, y, zf - 1.5, 15.5, r, waist=rnd.uniform(0.25, 0.6), bend=0.35)
    # stalactite fringe from the roof, varied
    for i in range(70):
        x = rnd.uniform(0, W)
        D.stalactite(bag, rnd, "rock_far", x, rnd.uniform(36, 58), rnd.uniform(11.0, 12.5), rnd.uniform(0.6, 3.6),
                     rnd.uniform(0.1, 0.45))
    # stalagmites on the floor
    for i in range(40):
        x = rnd.uniform(0, W)
        D.stalactite(bag, rnd, "rock_far", x, rnd.uniform(30, 52), zf - 0.3, rnd.uniform(0.3, 1.5), rnd.uniform(0.08, 0.3), up=True)
    # far mushroom meadows: tiny glowing clusters + their light
    lights = []
    mb = Bag("far_shrooms")
    for (x, y) in [(3.2, 34), (8.6, 38), (11.0, 31), (19.8, 36), (22.4, 32), (29.6, 37), (31.8, 33), (36.2, 35)]:
        for k in range(rnd.randint(6, 12)):
            D.shroom(mb, rnd, (x + rnd.gauss(0, 0.6), y + rnd.gauss(0, 0.5), zf - 0.2), rnd.uniform(0.12, 0.35),
                     rnd.uniform(0.06, 0.16), violet=rnd.random() < 0.25)
        lights.append(((x, y - 0.5, zf + 0.3), 9.0, D.GLOW))
    D.spores(mb, rnd, "spore", 45, 0, W, 28, 50, zf, 6, r=0.012)
    bag.build(mats)
    mb.build(mats)
    for ob in fb.build(mats).values():
        ob["no_wrap"] = True
    light_list(lights)
    water_plane("water", -30, W + 30, -30, 62, zf - 0.02, period=W, fade=(50.0, 61.0), base="#010304", rough=0.04, ripple=0.04)
    D.crack_gobo("roof", -20, W + 20, 0, 70, 14.5, [(6.5, 45, 1.0, 3.0), (15.2, 50, 1.6, 4.0), (28.4, 46, 0.8, 2.4)], res=0.25, W=W)
    env(W, fog_y=(10, 70), dens=0.04, low=0.08, emission_strength=1.6, z_floor=zf, day=4.0, shaft=110.0, fill=0.3, top=15,
        fog_color="#9db8b8")
    wrap_duplicates(W, margin=16.0)


# ============================================================================ MID
def build_mid(o):
    W = 64.0
    setup(6400, 1080, samples=o.samples or 40, pct=o.pct, threads=o.threads, exposure=-0.2)
    cam = Cam(6)
    cam.make(W / 2, W)
    mats = D.deep_mats()
    rnd = random.Random(42)
    bag = Bag("mid")
    rb = Bag("mid_roots")
    mb = Bag("mid_shrooms")
    lights = []
    zf = 1.8      # floor sits at ~36% of the frame: above the game's black ground band
    rid = periodic(W, [(2, 0.18), (3, 0.12), (7, 0.08), (13, 0.04)], 8)
    fb = Bag("mid_floor")
    _hf(fb, "rock", -30, W + 30, 6, 30, 400, 18, lambda x, y: zf - 0.35 + rid(x) + 0.35 * pnoise(x, y, W, 0.5))

    # ---------------- landmark (~40%): the root breach. The forest's roots pour through a
    # hole in the cavern roof (above frame), knot into a tangle, and shed a falling veil
    # of glowing spores into a pool.
    BX, BY = 25.6, 20.0
    for i in range(46):
        a = rnd.uniform(-1, 1)
        sx = BX + a * 3.2
        top = Vector((sx, BY + rnd.uniform(-1.5, 1.5), 10.5))
        mid_ = Vector((BX + a * 1.4 + rnd.gauss(0, 0.4), BY + rnd.uniform(-1, 1), rnd.uniform(4.8, 6.4)))
        r = rnd.uniform(0.05, 0.2) * (1.4 if abs(a) < 0.4 else 1.0)
        D.root(rb, rnd, "root_glow" if rnd.random() < 0.35 else "root", top, mid_, r, sag=0.1, wander=0.25, rootlets=2)
        if rnd.random() < 0.5:   # some keep going down toward the pool
            end = mid_ + Vector((rnd.gauss(0, 0.7), rnd.uniform(-0.5, 0.5), -rnd.uniform(0.8, 2.4)))
            D.root(rb, rnd, "root", mid_, end, r * 0.5, sag=0.1, wander=0.4, rootlets=1)
    # the knot where they tangle
    for k in range(5):
        D.rock_blob(rb, rnd, "root", (BX + rnd.gauss(0, 0.6), BY + rnd.uniform(-0.4, 0.4), rnd.uniform(5.2, 6.0)),
                    rnd.uniform(0.4, 0.8), 0.5, rnd.uniform(0.3, 0.55), rough=0.5)
    # spore veil + its light
    D.spores(mb, rnd, "spore", 340, BX - 1.3, BX + 1.3, BY - 1.0, BY + 1.0, zf, 5.2, r=0.018)
    D.spores(mb, rnd, "spore", 140, BX - 3.5, BX + 3.5, BY - 3.0, BY + 2.0, zf, 7.5, r=0.014)
    D.emissive_volume_column("sporefall", BX, BY, zf, 5.4, 1.2, strength=0.55, dens=0.15)
    lights += [((BX, BY - 1.2, 3.8), 150.0, D.GLOW), ((BX, BY - 1.2, zf + 0.4), 90.0, D.GLOW)]
    # pool under the veil and rocks around it
    for (dx, dy, s) in [(-3.4, -1.0, 1.0), (3.0, -0.6, 0.8), (-1.8, 1.8, 0.6), (4.2, 2.0, 0.7)]:
        D.rock_blob(bag, rnd, "rock", (BX + dx, BY + dy, zf), 0.9 * s, 0.7 * s, 0.5 * s)

    # ---------------- second moment (~75%): a natural stone bridge over a glowing pool
    AX, AY = 48.0, 17.0
    b = bag.begin("rock")
    arch = lambda t: Vector((AX - 4.4 + 8.8 * t, AY + 0.3 * math.sin(t * 5), zf + 0.2 + 4.0 * math.sin(math.pi * t) ** 0.75))
    pts = [arch(i / 40) for i in range(41)]
    rr = [0.42 + 0.95 * (1 - math.sin(math.pi * i / 40)) ** 2.5 for i in range(41)]
    nv = len(b.verts)
    K.tube(b, pts, rr, ring=18, bark=0.25, cap=False, seed=3.0, lobes=5, lobe_amp=0.3, lobe_decay=0.0)
    b.verts.ensure_lookup_table()
    D._jitter(b, b.verts[nv:], 0.22, 1.2, 4.0)
    bag.end("rock", 0.3)
    for i in range(16):           # dripstones hanging from the bridge's belly
        t = rnd.uniform(0.18, 0.82)
        p = arch(t)
        D.stalactite(bag, rnd, "rock", p.x, p.y - 0.1, p.z - 0.3, rnd.uniform(0.2, 1.0), rnd.uniform(0.06, 0.16))
    for i in range(14):
        t = rnd.uniform(0.15, 0.85)
        p = arch(t) - Vector((0, 0.2, 0.4))
        D.root(rb, rnd, "root", p, p + Vector((rnd.gauss(0, 0.3), 0, -rnd.uniform(0.8, 3.2))), rnd.uniform(0.02, 0.06),
               sag=0.05, wander=0.2, rootlets=1)
    D.shroom_cluster(mb, rnd, AX - 1.2, AY - 1.5, zf, s=1.3, n=12, violet=0.5, lights=lights, light_power=30)
    D.shroom_cluster(mb, rnd, AX + 2.2, AY - 2.6, zf, s=0.7, n=6, violet=0.3, lights=lights, light_power=14)

    # ---------------- columns, clustered and varied
    for (x, y, r) in [(5.0, 24, 1.3), (8.2, 28, 0.8), (14.0, 22, 0.7), (34.6, 26, 1.6), (38.2, 30, 0.6),
                      (57.4, 23, 1.1), (60.6, 29, 0.7)]:
        D.column(bag, rnd, "rock", x, y, zf - 1.2, 14.0, r, waist=rnd.uniform(0.25, 0.55), bend=0.4)
    # stalactite roof fringe & floor stalagmites
    for i in range(80):
        x = rnd.uniform(0, W)
        if abs(x - BX) < 3.5:
            continue
        D.stalactite(bag, rnd, "rock_dim", x, rnd.uniform(18, 34), rnd.uniform(10.6, 12.0), rnd.uniform(0.7, 3.0),
                     rnd.uniform(0.12, 0.45))
    for i in range(50):
        x = rnd.uniform(0, W)
        D.stalactite(bag, rnd, "rock", x, rnd.uniform(12, 30), zf - 0.3, rnd.uniform(0.3, 1.6), rnd.uniform(0.08, 0.32), up=True)
    # mushroom groves, irregular
    # groves: a few rich hero groves, small scattered ones between, some deeper (smaller, dimmer)
    for (x, y, s, n) in [(3.4, 13, 1.5, 14), (6.0, 15.5, 0.6, 4), (17.0, 12, 1.1, 9), (19.2, 24, 0.5, 5),
                         (31.5, 14, 0.8, 6), (40.0, 26, 0.45, 6), (55.6, 12, 1.6, 15), (58.4, 16, 0.6, 5),
                         (11.4, 27, 0.4, 5), (36.2, 11, 0.5, 3)]:
        D.shroom_cluster(mb, rnd, x, y, zf, s=s, n=n, violet=0.3, lights=lights, light_power=18 * s)
    D.spores(mb, rnd, "spore", 160, 0, W, 8, 30, zf, 9, r=0.014)
    D.spores(mb, rnd, "spore_v", 40, 0, W, 8, 30, zf, 7, r=0.012)
    for bg in (bag, rb, mb):
        bg.build(mats)
    for ob in fb.build(mats).values():
        ob["no_wrap"] = True
    light_list(lights)
    water_plane("water", -30, W + 30, 2, 30, zf - 0.05, period=W, fade=(20.0, 29.0), base="#010203", rough=0.03, ripple=0.05)
    D.crack_gobo("roof", -20, W + 20, 0, 60, 14.5, [(BX + 1.0, BY + 1.0, 2.4, 3.0), (9.0, 26, 0.7, 2.0),
                                                     (44.0, 24, 0.9, 2.2), (58.0, 27, 0.6, 1.6)], res=0.25, W=W)
    env(W, fog_y=(-2, 40), dens=0.026, low=0.1, emission_strength=1.0, z_floor=zf, day=4.0, shaft=110.0, fill=0.35, top=14,
        fog_color="#9db8b8")
    wrap_duplicates(W, margin=16.0)


# ============================================================================ NEAR
def build_near(o):
    W = 102.4
    setup(10240, 1080, samples=o.samples or 32, pct=o.pct, threads=o.threads, exposure=-0.35)
    cam = Cam(4)
    cam.make(W / 2, W)
    mats = D.deep_mats()
    rnd = random.Random(77)
    bag = Bag("near")
    rb = Bag("near_roots")
    mb = Bag("near_shrooms")
    lights = []
    zf = 0.6
    rid = periodic(W, [(3, 0.25), (5, 0.18), (11, 0.1), (23, 0.05)], 4)
    fb = Bag("near_floor")
    _hf(fb, "rock_dim", -30, W + 30, 1, 12, 600, 10, lambda x, y: zf - 0.2 + rid(x) + 0.3 * pnoise(x, y, W, 0.7))
    # framing columns: about one per screen, irregular, some leaning, mostly dark
    xs = [3.0, 22.5, 41.0, 49.5, 73.0, 92.0]
    for x in xs:
        r = rnd.uniform(0.7, 1.6)
        D.column(bag, rnd, "rock_dim", x + rnd.uniform(-1, 1), rnd.uniform(4.0, 6.5), zf - 1.5, 13.5, r,
                 waist=rnd.uniform(0.3, 0.7), bend=0.5)
    # root curtains from the top between columns (gaps left open for the view)
    for (x0, x1, dens) in [(6.0, 10.5, 16), (24.0, 30.0, 22), (55.0, 61.0, 18), (70.0, 74.0, 12), (90.0, 95.0, 16)]:
        for i in range(dens):
            x = rnd.uniform(x0, x1)
            top = Vector((x, rnd.uniform(3.5, 6.0), 12.0))
            end = top + Vector((rnd.gauss(0, 0.5), rnd.uniform(-0.3, 0.3), -rnd.uniform(1.0, 3.6)))
            D.root(rb, rnd, "root_glow" if rnd.random() < 0.15 else "root", top, end, rnd.uniform(0.02, 0.09),
                   sag=0.05, wander=0.25, rootlets=2)
    # stalactites hanging into the top band
    for i in range(70):
        x = rnd.uniform(0, W)
        D.stalactite(bag, rnd, "rock_dim", x, rnd.uniform(3, 8), rnd.uniform(10.8, 12.2), rnd.uniform(0.4, 2.0),
                     rnd.uniform(0.1, 0.4))
    # stones and mushroom clusters along the bottom
    for i in range(46):
        x = rnd.uniform(0, W)
        D.rock_blob(bag, rnd, "rock_dim", (x, rnd.uniform(1.5, 5), zf - 0.1), rnd.uniform(0.3, 0.9), rnd.uniform(0.3, 0.6),
                    rnd.uniform(0.2, 0.55), rough=0.35)
    for (x, s, n) in [(7.5, 0.9, 6), (17.0, 1.2, 8), (28.5, 0.7, 5), (40.0, 1.0, 7), (49.5, 0.8, 5), (61.5, 1.3, 9),
                      (73.0, 0.7, 4), (84.0, 1.1, 7), (94.0, 0.8, 6)]:
        D.shroom_cluster(mb, rnd, x, rnd.uniform(2.0, 4.0), zf, s=s, n=n, violet=0.2, lights=lights, light_power=10)
    D.spores(mb, rnd, "spore", 200, 0, W, 1, 9, zf, 9.5, r=0.016)
    for bg in (bag, rb, mb):
        bg.build(mats)
    for ob in fb.build(mats).values():
        ob["no_wrap"] = True
    light_list(lights)
    D.crack_gobo("roof", -20, W + 20, -10, 30, 14.0, [(17.0, 10, 0.8, 2.0), (43.0, 12, 0.7, 1.8), (78.0, 9, 0.9, 2.2)],
                 res=0.25, W=W)
    env(W, fog_y=(-6, 16), dens=0.02, low=0.06, emission_strength=0.35, z_floor=zf, day=0.9, shaft=5.0, fill=0.35, top=13)
    wrap_duplicates(W, margin=8.0)


# ============================================================================ FRONT
def build_front(o):
    W, H = 25.6, 4.2
    setup(2560, 420, samples=o.samples or 32, pct=o.pct, threads=o.threads, exposure=-0.3)
    cam = Cam(0)
    cam.make(W / 2, W, height=H)
    mats = D.deep_mats()
    mats["rock_dim"] = D.vein_rock_mat("front_rock", base="#0e1316", dark="#020304", vein_strength=0.6, vein_amt=0.4,
                                       moss_amt=0.3, bump=0.6)
    # front layer sits over the gameplay: mushrooms only hint at their glow
    mats["cap"] = D.cap_mat("front_cap", top="#050809", rim_strength=0.5)
    mats["cap_v"] = D.cap_mat("front_cap_v", top="#07060a", glow=D.VIOLET, rim_strength=0.4)
    mats["gills"] = D.glow_mat("front_gills", D.GLOW, 0.5)
    mats["gills_v"] = D.glow_mat("front_gills_v", D.VIOLET, 0.4, core="#cbbcff")
    rnd = random.Random(9)
    bag = Bag("front")
    mb = Bag("front_shrooms")
    rid = periodic(W, [(1, 0.18), (2, 0.15), (5, 0.1), (9, 0.05)], 2)
    _hf(bag, "rock_dim", -2, W + 2, -1, 2, 260, 6, lambda x, y: 0.45 + rid(x) + 0.15 * pnoise(x, y, W, 1.2))
    for i in range(34):
        x = rnd.uniform(0, W)
        D.rock_blob(bag, rnd, "rock_dim", (x, rnd.uniform(-0.6, 0.6), 0.5 + rid(x)), rnd.uniform(0.25, 0.75),
                    rnd.uniform(0.25, 0.5), rnd.uniform(0.2, 0.6), rough=0.4)
    b = bag.begin("rock_dim")   # solid base so the strip's bottom edge is always filled
    K.box(b, (W / 2, 0.6, -0.2), (W + 8, 3.0, 1.5))
    bag.end("rock_dim", 0.5)
    for i in range(7):
        x = rnd.uniform(0, W)
        D.stalactite(bag, rnd, "rock_dim", x, rnd.uniform(-0.4, 0.4), 0.4 + rid(x), rnd.uniform(0.3, 0.9),
                     rnd.uniform(0.12, 0.3), up=True)
    for i in range(16):
        x = rnd.uniform(0, W)
        D.shroom_cluster(mb, rnd, x, rnd.uniform(-0.6, 0.2), 0.5 + rid(x), s=rnd.uniform(0.5, 1.0), n=rnd.randint(2, 5),
                         violet=0.2)
    rb = Bag("front_roots")
    for i in range(20):
        x = rnd.uniform(0, W)
        p = Vector((x, rnd.uniform(-0.3, 0.3), 0.45 + rid(x)))
        D.root(rb, rnd, "root", p, p + Vector((rnd.uniform(-1.4, 1.4), rnd.uniform(-0.3, 0.3), rnd.uniform(0.2, 0.9))),
               rnd.uniform(0.02, 0.06), sag=-0.2, wander=0.4, rootlets=1)
    for bg in (bag, mb, rb):
        bg.build(mats)
    world_sky(horizon="#0d1618", zenith="#03060a", ground="#010203", strength=0.15)
    sun((0.0, -0.9, -0.3), 1.6, hexcol("#9fd8d2"), angle=4, name="Rim")       # cool backlight rim
    sun((0.2, 0.9, -0.5), 0.12, hexcol("#3c6a72"), angle=10, name="Fill")
    wrap_duplicates(W, margin=3.0)


# ============================================================================ post / export / review
def _load(name, pct):
    from PIL import Image
    for f in (os.path.join(SCR, f"{name}{'' if pct == 100 else '_p%d' % pct}_post.png"),
              os.path.join(SCR, f"{name}{'' if pct == 100 else '_p%d' % pct}.png")):
        if os.path.exists(f):
            im = Image.open(f).convert("RGBA")
            w, h = SIZES[name]
            return im.resize((w, h), Image.LANCZOS) if im.size != (w, h) else im
    return None


# vertical grade: keep the central band luminous, sink the top and bottom (the game's black frame)
GRADE = dict(sky=0.45, far=0.55, mid=0.5, near=0.25, front=0.0)


def postprocess(name, path):
    """Bloom on bioluminescent highlights (cool tint) + vertical grade; returns PNG path."""
    from PIL import Image, ImageFilter
    import numpy as np
    im = Image.open(path).convert("RGBA")
    a = np.asarray(im).astype(np.float32) / 255.0
    rgb, al = a[..., :3], a[..., 3:4]
    lum = rgb.max(axis=2, keepdims=True)
    thr = 0.55
    hi = np.clip((lum - thr) / (1 - thr), 0, 1) * rgb * al
    hi_im = Image.fromarray((np.clip(hi, 0, 1) * 255).astype(np.uint8))
    blo = np.zeros_like(rgb)
    scale = im.size[1] / 1080.0
    for rad, k in ((5, 0.45), (18, 0.4), (55, 0.3)):
        blo += np.asarray(hi_im.filter(ImageFilter.GaussianBlur(rad * scale))).astype(np.float32) / 255.0 * k
    blo *= np.array([0.86, 1.0, 0.97], dtype=np.float32)
    prem = rgb * al + blo
    g = GRADE.get(name, 0)
    if g:
        h = rgb.shape[0]
        v = np.linspace(0, 1, h)[:, None, None]       # 0 = top
        band = np.clip(1 - np.abs(v - 0.52) / 0.5, 0, 1) ** 0.9
        prem *= (1 - g) + g * band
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
    dst = os.path.join(FG if name == "front" else BG, f"deep_{name}.webp")
    im.save(dst, "WEBP", quality=88, method=6)
    print("[deep] exported", dst, im.size, im.mode, flush=True)


PARALLAX = dict(far=0.12, mid=0.30, near=0.55)


def compose_view(L, camX, front=True):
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
            xi = int(x)
            crop = fr.crop((max(0, -xi), 0, fr.width, 420))
            out.alpha_composite(crop, (max(0, xi), VH - 420 + 9))
            x += fr.width
    return out.convert("RGB")


def composites(pct=100):
    from PIL import Image
    L = {n: _load(n, pct) for n in SIZES}
    os.makedirs(REVIEW, exist_ok=True)
    shots = dict(a_start=0, b_breach=4300, c_between=6800, d_bridge=8600, e_end=10200)
    paths = []
    for k, cx in shots.items():
        p = os.path.join(REVIEW, f"deep_{k}.jpg")
        compose_view(L, cx).save(p, quality=90)
        paths.append(p)
    th = [Image.open(p).resize((960, 540), Image.LANCZOS) for p in paths]
    sheet = Image.new("RGB", (1920, 540 * 3), (0, 0, 0))
    for i, t in enumerate(th):
        sheet.paste(t, ((i % 2) * 960, (i // 2) * 540))
    sheet.save(os.path.join(REVIEW, "deep_sheet.jpg"), quality=88)
    print("[deep] composites:", paths, flush=True)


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
    print(f"[deep] rendered {path} in {dt:.0f}s", flush=True)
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
    os.makedirs(SCR, exist_ok=True)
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
    print("[deep] times", times, flush=True)


if __name__ == "__main__":
    main()
