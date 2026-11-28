"""Rosefall FRONT layer (2560x420 tiling, parallax 1.3): near-black silhouette
of grass, ferns, broad leaves, a few blossom sprigs and fallen petals, with a
faint warm-pink rim from the low sun behind."""
import math
import random
import bpy
import bmesh
from mathutils import Vector

import rose_lib as L
import rose_trees as T
from rose_lib import C, mat

W = 25.6
TILT = 0.0
CHUNK = 2560


def dark_material(name, base="#050407", rim="#4a2a36", trans=0.2):
    m, sb = mat(name)
    rnd = sb.n("ShaderNodeObjectInfo").outputs["Random"]
    col = sb.mix(rnd, base, "#0c0a0e")
    surf = sb.bsdf(col, rough=0.45, spec=0.5)
    tr = sb.translucent(rim)
    sh = sb.mixsh(trans, surf, tr)
    sb.finish(sh)
    return m


def build(samples=32, pct=100):
    s = L.setup_scene(2560, 420, samples, transparent=True, pct=pct)
    L.world_split(0.12)
    cam = L.strip_camera(W / 2, 25.6, tilt_deg=TILT, cz=2.1)
    L.add_sun(Vector((0.45, 0.85, 0.3)).normalized(), energy=3.0, color="#ffb39a", angle=4)
    rnd = random.Random(909)
    blade_m = dark_material("front_blades", trans=0.3)
    leaf_m = dark_material("front_leaves", trans=0.2)
    pet_m = dark_material("front_petals", base="#0e080b", rim="#5a3040", trans=0.3)
    ground_m = dark_material("front_ground", trans=0.0)

    prof = L.periodic_profile(W, [(2, 0.12), (3, 0.1), (5, 0.08), (9, 0.05)], 12)

    def gz(x):
        return 0.45 + prof(x)

    # mound
    bm = bmesh.new()
    n = 600
    top, bot = [], []
    for i in range(n + 1):
        x = -3 + (W + 6) * i / n
        top.append(bm.verts.new((x, 0.0, gz(x))))
        bot.append(bm.verts.new((x, 0.0, -0.5)))
    for i in range(n):
        bm.faces.new((bot[i], bot[i + 1], top[i + 1], top[i]))
    g = L.bm_to_obj("front_ground", bm, ground_m, smooth=False)
    g["no_wrap"] = True

    # density envelope: clumps (tall) and low gaps so the top edge is lively
    clumps = [(1.5, 1.6), (5.2, 0.9), (8.8, 1.4), (12.6, 0.7), (15.4, 1.8), (19.7, 1.0), (23.3, 1.3)]

    def env(x):
        v = 0.35
        for (cx, a) in clumps:
            for sh in (-W, 0, W):
                d = (x - cx - sh) / 1.1
                v += a * math.exp(-d * d)
        return v

    bm = bmesh.new()
    for _ in range(2600):
        x = rnd.uniform(0, W)
        e = env(x)
        hh = rnd.uniform(0.25, 1.0) * e * 1.4 + 0.15
        L.flora.grass_blade(bm, rnd, Vector((x, rnd.uniform(-0.6, 0.6), gz(x) - 0.05)), hh,
                            lean=rnd.uniform(-0.7, 0.7), width=0.025 + 0.02 * rnd.random())
    L.bm_to_obj("front_grass", bm, blade_m, smooth=False)
    # ferns and broad leaves at the clumps
    bm = bmesh.new()
    for (cx, a) in clumps:
        for k in range(int(2 + a * 2)):
            x = cx + rnd.gauss(0, 0.8)
            L.flora.fern(bm, rnd, Vector((x, rnd.uniform(-0.4, 0.4), gz(x) - 0.05)), rnd.uniform(0.9, 1.6) * (0.6 + 0.4 * a))
        for k in range(int(1 + a * 2)):
            x = cx + rnd.gauss(0, 0.9)
            base = Vector((x, rnd.uniform(-0.3, 0.3), gz(x) - 0.05))
            # broad arching leaf on a stalk
            d = Vector((rnd.uniform(-0.8, 0.8), 0, 1)).normalized()
            stalk = [base]
            p = base.copy()
            for j in range(6):
                d = (d + Vector((0.08 * (1 if d.x > 0 else -1), 0, -0.12))).normalized()
                p = p + d * 0.12 * (0.7 + a * 0.3)
                stalk.append(p.copy())
            L.flora.tube(bm, stalk, [0.02] * len(stalk), ring=4, bark=0.0)
            L.flora.leaf_card(bm, stalk[-1], Vector((0, -1, 0.2)).normalized(), d, rnd.uniform(0.35, 0.6) * (0.7 + 0.3 * a),
                              "oval")
    L.bm_to_obj("front_ferns", bm, leaf_m, smooth=False)
    # blossom sprigs: thin arching stems with small flower clusters
    bm = bmesh.new()
    bmp = bmesh.new()
    for k in range(9):
        x = rnd.uniform(0, W)
        base = Vector((x, rnd.uniform(-0.2, 0.2), gz(x)))
        d = Vector((rnd.uniform(-0.5, 0.5), 0, 1)).normalized()
        pts = [base]
        p = base.copy()
        Ls = rnd.uniform(1.0, 1.9)
        for j in range(10):
            d = (d + Vector((rnd.uniform(-0.1, 0.1), 0, -0.05))).normalized()
            p = p + d * Ls / 10
            pts.append(p.copy())
        L.flora.tube(bm, pts, [0.018 * (1 - j / 11) + 0.004 for j in range(11)], ring=4, bark=0.0)
        for j in range(4, 11, 2):
            for f in range(5):
                c = pts[j] + Vector((rnd.gauss(0, 0.06), rnd.gauss(0, 0.05), rnd.gauss(0, 0.06)))
                for pk in range(5):
                    a = 2 * math.pi * pk / 5 + rnd.random()
                    L.flora.leaf_card(bmp, c, Vector((0, -1, 0)), Vector((math.cos(a), 0, math.sin(a))), 0.045, "petal")
    L.bm_to_obj("front_stems", bm, leaf_m, smooth=False)
    # fallen + drifting petals
    for _ in range(260):
        x = rnd.uniform(0, W)
        z = gz(x) + rnd.uniform(0.0, 0.08) if rnd.random() < 0.75 else rnd.uniform(1.6, 3.8)
        L.flora.leaf_card(bmp, Vector((x, rnd.uniform(-0.6, 0.0), z)),
                          Vector((rnd.uniform(-1, 1), -1, rnd.uniform(-1, 1))).normalized(),
                          Vector((rnd.uniform(-1, 1), 0, rnd.uniform(-1, 1))).normalized(), rnd.uniform(0.05, 0.09), "petal")
    L.bm_to_obj("front_petals", bmp, pet_m, smooth=False)
    L.wrap_duplicates(W, margin=3.0)
    return s
