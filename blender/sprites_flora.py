"""Decor flora sprites: grass strip, four silhouette trees, fern, mushroom cluster, hanging vine."""
import math
import random

import bpy
import bmesh
from mathutils import Vector, Matrix, noise

from sprites_lib import *  # noqa
import flora


# ------------------------------------------------------------------ helpers
def bms_bbox(bms):
    xs, zs = [], []
    for bm in bms:
        for v in bm.verts:
            xs.append(v.co.x)
            zs.append(v.co.z)
    return min(xs), max(xs), min(zs), max(zs)


def scale_bms(bms, k):
    for bm in bms:
        for v in bm.verts:
            v.co *= k


def hair_scale(strands, k):
    return [([p * k for p in pts], [r * k for r in rr]) for pts, rr in strands]


def mat_foliage(name="fol", col="#060a04", trans="#5a6a30", amt=0.3):
    return mat_leaf(name, col, "#34401c", 0.22)


def even(n):
    n = int(math.ceil(n))
    return n + (n % 2)


def tree_scene(bms_mats, strands_mats, target_h, margin=12, rim=1.0, samples=64):
    """Scale geometry so the top sits at target_h px, size the canvas to the bbox (bottom-centre anchor)."""
    bms = [b for b, _, _ in bms_mats]
    x0, x1, _, z1 = bms_bbox(bms)
    k = (target_h / 100.0) / z1
    scale_bms(bms, k)
    half = max(abs(x0), abs(x1)) * k
    W = even(2 * half * 100 + 2 * margin)
    H = even(target_h + margin)
    scene(W, H, samples=samples, cz=H / 200.0)
    for bm, mat, nm in bms_mats:
        o = obj(nm, bm, mat())
        if nm == "cap":
            subsurf(o, 2)
    for strands, mat, nm in strands_mats:
        hair(nm, hair_scale(strands, k), mat())
    Rr = target_h / 200.0
    rim_rig((0, 0, Rr), Rr, rim=rim, fill=1.0, top=0.6, spread=max(1.0, half / Rr))
    return W, H


# ------------------------------------------------------------------ grass strip
def build_grass(path):
    W = 10.24
    pad = 64
    scene(1024 + 2 * pad, 128, samples=64, cx=W / 2, cz=0.0)
    rnd = random.Random(61)
    blades = bmesh.new()
    soil = bmesh.new()
    z0 = -0.48
    # soil band (bottom 16 px solid) with a lumpy top edge that grass hides
    for c in range(3):
        bmesh.ops.create_cube(soil, size=1.0, matrix=Matrix.Translation((W / 2 + (c - 1) * W, 0, -0.6)) @ Matrix.Diagonal((W + 0.02, 1.0, 0.3, 1)))
    for i in range(160):
        x = rnd.uniform(0, W)
        for c in (-1, 0, 1):
            bmesh.ops.create_icosphere(soil, subdivisions=2, radius=rnd.uniform(0.04, 0.1),
                                       matrix=Matrix.Translation((x + c * W, rnd.uniform(-0.2, 0.2), z0 + 0.01)) @ Matrix.Diagonal((1.6, 1, 0.6, 1)))

    def blade(bm, x, h, lean, w):
        n = 5
        prev = None
        y = rnd.uniform(-0.25, 0.25)
        for i in range(n + 1):
            t = i / n
            q = Vector((x + lean * h * t * t, y, z0 - 0.02 + h * t))
            ww = w * (1 - t) ** 0.9
            if i == n:
                tip = bm.verts.new(q)
                bm.faces.new((prev[0], prev[1], tip))
            else:
                l = bm.verts.new(q + Vector((-ww, 0, 0)))
                r = bm.verts.new(q + Vector((ww, 0, 0)))
                if prev:
                    bm.faces.new((prev[0], prev[1], r, l))
                prev = (l, r)

    # density varies along the strip (clumps), heights mostly low with taller accents
    items = []
    for i in range(1900):
        x = rnd.uniform(0, W)
        dens = 0.55 + 0.45 * math.sin(2 * math.pi * x / W * 3 + 1) * math.sin(2 * math.pi * x / W * 7)
        if rnd.random() > 0.45 + 0.55 * dens:
            continue
        h = rnd.uniform(0.12, 0.4) if rnd.random() < 0.8 else rnd.uniform(0.4, 0.95)
        items.append((x, h, rnd.uniform(-0.45, 0.45), h * rnd.uniform(0.035, 0.06)))
    for x, h, lean, w in items:
        for c in (-1, 0, 1):
            blade(blades, x + c * W, h, lean, w)
    # small ferns and clover-ish leaves
    leaves = bmesh.new()
    for i in range(14):
        x = rnd.uniform(0, W)
        s = rnd.uniform(0.35, 0.6)
        tmp = bmesh.new()
        flora.fern(tmp, random.Random(i), Vector((0, 0, z0)), s)
        for c in (-1, 0, 1):
            m = Matrix.Translation((x + c * W, 0, 0))
            for f in tmp.faces:
                vs = [leaves.verts.new(m @ v.co) for v in f.verts]
                leaves.faces.new(vs)
        tmp.free()
    for i in range(80):
        x = rnd.uniform(0, W)
        p = Vector((x, rnd.uniform(-0.2, 0.1), z0 + rnd.uniform(0.0, 0.1)))
        for c in (-1, 0, 1):
            for k in range(3):
                a = rnd.uniform(-1.2, 1.2)
                f = Vector((math.sin(a), 0, math.cos(a)))
                leaf_shape(leaves, p + Vector((c * W, 0, 0)), f, Vector((f.z, 0, -f.x)), 0.08, 0.04, segs=3)
    obj("soil", soil, mat_stone("soil", "#060505", "#141210", "#10160a", 0.5, 3, 0.3))
    obj("blades", blades, mat_foliage("gb", "#050804", "#4a5a28", 0.3), smooth=False)
    obj("ferns", leaves, mat_foliage("gf", "#050804", "#4a5a28", 0.3), smooth=False)
    # uniform lighting along X: back suns from left and right + weak top fill
    for sx in (-1, 1):
        ld = bpy.data.lights.new("s", "SUN")
        ld.energy = 3.2
        ld.color = RIM_COL[:3]
        ld.angle = math.radians(4)
        o = bpy.data.objects.new("s", ld)
        link(o)
        d = Vector((-sx * 0.8, -0.9, -0.35)).normalized()  # light travels toward camera
        o.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    ld = bpy.data.lights.new("f", "SUN")
    ld.energy = 0.25
    ld.color = FILL_COL[:3]
    o = bpy.data.objects.new("f", ld)
    link(o)
    o.rotation_euler = Vector((0.3, 0.7, -0.6)).normalized().to_track_quat("-Z", "Y").to_euler()
    tmp = SCRATCH + "/grass_wide.png"
    render(tmp)
    a = load_rgba(tmp)
    s = int(pad * Q["scale"])
    a = a[:, s:a.shape[1] - s]
    # force the bottom 16 px to solid soil (exactly opaque)
    hb = int(16 * Q["scale"])
    a[-hb:, :, 3] = 1.0
    save_rgba(a, path)


# ------------------------------------------------------------------ trees
def mat_cap(name="cap"):
    """Dark mushroom cap; the underside (gills) glows faintly teal-gold."""
    mat = new_mat(name)
    nb = NB(mat)
    oc = coord(nb, "Object")
    geo = nb.n("ShaderNodeNewGeometry")
    sep = nb.n("ShaderNodeSeparateXYZ")
    nb.l(geo.outputs["Normal"], sep.inputs[0])
    under = nb.math("GREATER_THAN", nb.math("MULTIPLY", sep.outputs[2], -1.0), 0.25)
    n1 = noise_tex(nb, 6, 6, 0.6, oc)
    v = voronoi(nb, 9, oc)
    spots = nb.math("LESS_THAN", v.outputs["Distance"], 0.12)
    col = nb.ramp(n1.outputs["Fac"], [(0.3, hexcol("#060405")), (0.8, hexcol("#1c1418"))])
    col = nb.mix_rgb(nb.math("MULTIPLY", spots, 0.6), col, hexcol("#3a3024"))
    up = nb.math("GREATER_THAN", sep.outputs[2], 0.3)
    spot_em = nb.math("MULTIPLY", spots, up)
    w = nb.n("ShaderNodeTexWave")
    w.wave_type = "RINGS"
    w.inputs["Scale"].default_value = 30
    nb.l(oc, w.inputs["Vector"])
    gills = nb.math("MULTIPLY", w.outputs["Fac"], under)
    em = nb.mix_rgb(nb.math("MAXIMUM", nb.math("MULTIPLY", gills, 0.6), nb.math("MULTIPLY", spot_em, 0.6)), hexcol("#000000"), hexcol("#7ad0b0"))
    nb.finish(principled(nb, col, 0.75, 0.2, bump_node(nb, n1.outputs["Fac"], 0.3, 0.02), sheen=0.3,
                         sheen_col=hexcol("#fff0dc"), emis=em, emis_str=0.25))
    return mat


def build_tree(kind, path):
    rnd = random.Random({"a": 101, "b": 202, "c": 303, "d": 404}[kind])
    wood, core, leaf, moss, cap = (bmesh.new() for _ in range(5))
    bark = lambda: mat_bark("bark" + kind, "#090706", "#211a14", "#1a2410", 0.7, 2.5, stretch=(1, 1, 3))  # noqa: E731
    fol = lambda: mat_foliage("fol" + kind)  # noqa: E731
    strands = []
    if kind == "a":  # gnarled oak: wide, low, heavy limbs
        for sd in range(101, 160):
            for b in (wood, core, leaf):
                b.clear()
            rr_ = random.Random(sd)
            flora.broadleaf_tree(wood, core, leaf, rr_, Vector((0, 0, 0)), 6.0, style="oak", leaf_density=2.6,
                                 leaf_size=0.11, clump_scale=1.05)
            x0, x1, _, z1 = bms_bbox([wood, core, leaf])
            if 2 * max(-x0, x1) / z1 < 1.12 and abs(x0 + x1) < 0.25 * z1:
                break
        print("   oak seed", sd)
        H = 620
    elif kind == "b":  # tall pine
        flora.pine_tree(wood, leaf, rnd, Vector((0, 0, 0)), 7.0)
        H = 700
    elif kind == "c":  # twisted dead tree with hanging moss
        flora.dead_tree(wood, None, rnd, Vector((0, 0, 0)), 5.6, moss=False)
        wood.normal_update()
        for p, n in surface_samples(wood, 70, rnd, weight=lambda f: max(0.0, -f.normal.z - 0.2) * (1 if f.calc_center_median().z > 1.5 else 0)):
            L = rnd.uniform(0.3, 1.3)
            for k in range(rnd.randint(6, 14)):
                q = p + Vector((rnd.gauss(0, 0.03), rnd.gauss(0, 0.03), 0))
                LL = L * rnd.uniform(0.4, 1.0)
                pts = [q + Vector((0.03 * math.sin(j * 0.9 + k), 0, -LL * j / 7)) for j in range(8)]
                strands.append((pts, [0.009 * (1 - j / 8) + 0.002 for j in range(8)]))
        H = 560
    else:  # mushroom tree
        pts, rr = [], []
        for i in range(30):
            t = i / 29
            pts.append(Vector((0.35 * math.sin(t * 3.4) * t, 0.1 * math.sin(t * 5), -0.2 + t * 4.2)))
            rr.append(0.32 * (1 - 0.55 * t) + 0.12 * (1 - t) ** 6)
        tube(wood, pts, rr, ring=14, bark=0.16, bark_f=3, grooves=0.06)
        flora.roots(wood, rnd, Vector((0, 0, 0)), 0.3, count=6, spread=0.9)
        top = pts[-1]
        # big cap (lathe) and two side caps on branching stalks
        def cap_at(c, r, tilt):
            prof = [(0.0, 0.42), (0.35, 0.40), (0.65, 0.30), (0.88, 0.12), (1.0, -0.05), (0.92, -0.1), (0.6, -0.06), (0.15, -0.02)]
            segs = 48
            rings = []
            T = Matrix.Rotation(tilt, 3, "Y")
            for pr, pz in prof:
                ring = []
                for k in range(segs):
                    a = 2 * math.pi * k / segs
                    wob = 1 + 0.06 * math.sin(a * 5 + r) + 0.03 * math.sin(a * 11)
                    v = Vector((math.cos(a) * pr * r * wob, math.sin(a) * pr * r * wob, pz * r * (1 + 0.1 * math.sin(a * 3))))
                    ring.append(cap.verts.new(c + T @ v))
                rings.append(ring)
            for i in range(len(rings) - 1):
                for k in range(segs):
                    a_, b_ = rings[i], rings[i + 1]
                    cap.faces.new((a_[k], b_[k], b_[(k + 1) % segs], a_[(k + 1) % segs]))
            # hanging strands from the rim
            for k in range(int(r * 30)):
                a = rnd.uniform(0, 2 * math.pi)
                p = c + T @ Vector((math.cos(a) * r * 0.95, math.sin(a) * r * 0.95, -0.06 * r))
                L = rnd.uniform(0.1, 0.6) * r
                strands.append(([p + Vector((0.01 * math.sin(j + k), 0, -L * j / 5)) for j in range(6)],
                                [0.006 * (1 - j / 6) + 0.0015 for j in range(6)]))
        cap_at(top + Vector((0, 0, -0.1)), 1.9, 0.08)
        for sd, h, ln, r in ((-1, 1.9, 1.3, 0.75), (1, 2.6, 1.0, 0.55)):
            b0 = pts[int(h / 4.2 * 29)]
            d = Vector((sd * 0.9, 0, 0.6)).normalized()
            bp = bezier(b0, b0 + d * ln * 0.4, b0 + d * ln * 0.8 + Vector((0, 0, 0.3)), b0 + d * ln + Vector((0, 0, 0.5)), 10)
            tube(wood, bp, [0.13 * (1 - 0.5 * i / 10) for i in range(11)], ring=8, bark=0.15)
            cap_at(bp[-1], r, sd * 0.25)
        # small mushrooms at the base
        pass
        H = 470
    bms = [(wood, bark, "wood")]
    if len(core.verts):
        bms.append((core, lambda: mat_dark("core" + kind, "#040503", 0.9, 0.2, 0.1), "core"))
    if len(leaf.verts):
        bms.append((leaf, fol, "leaves"))
    if len(moss.verts):
        bms.append((moss, lambda: mat_foliage("moss" + kind, "#070a05", "#6a7a40", 0.4), "moss"))
    if len(cap.verts):
        bms.append((cap, mat_cap, "cap"))
    sm = [(strands, lambda: mat_moss_hair("hs" + kind, "#030402", "#1a2610", "#7a8a48", 0.35, sheen=0.3), "hang")] if strands else []
    tree_scene(bms, sm, H)
    render(path)


def build_trees(P):
    for k in "abcd":
        build_tree(k, P(f"decor_tree_{k}.png"))


# ------------------------------------------------------------------ small decor
def build_fern(path):
    rnd = random.Random(71)
    leaf = bmesh.new()
    # a big fern made of arching fronds with many paired pinnae
    for f in range(7):
        side = (f - 3) / 3.0
        d = Vector((side * 1.1 + rnd.gauss(0, 0.1), rnd.uniform(-0.4, 0.4), 1.0)).normalized()
        p = Vector((rnd.gauss(0, 0.04), 0, 0))
        L = rnd.uniform(1.4, 1.9) * (1 - 0.25 * abs(side))
        steps = 18
        for s in range(steps):
            d = (d + Vector((side * 0.05, 0, -0.11))).normalized()
            q = p + d * L / steps
            w = 0.014 * (1 - s / steps) + 0.003
            sd = d.cross(Vector((0, 1, 0))).normalized()
            a, b = leaf.verts.new(p + sd * w), leaf.verts.new(p - sd * w)
            c, e = leaf.verts.new(q - sd * w), leaf.verts.new(q + sd * w)
            leaf.faces.new((a, b, c, e))
            if s > 1:
                ll = L * 0.12 * math.sin(math.pi * (s + 1) / (steps + 1)) ** 0.8 + 0.015
                for sg in (-1, 1):
                    ld = (sd * sg + d * 0.45 + Vector((0, 0, -0.15))).normalized()
                    leaf_shape(leaf, q, ld, ld.cross(Vector((0, 1, 0))).normalized(), ll, ll * 0.2, curl=-0.25,
                               normal=Vector((0, -1, 0)), segs=4, fold=0.2)
            p = q
    # fiddleheads
    stem = bmesh.new()
    for x in (-0.12, 0.15):
        pts = []
        for i in range(40):
            t = i / 39
            if t < 0.5:
                pts.append(Vector((x + 0.05 * t, -0.1, t * 1.1)))
            else:
                a = (t - 0.5) * 2 * 2.2 * math.pi
                r = 0.1 * (1 - (t - 0.5) * 1.6)
                pts.append(Vector((x + 0.025 + 0.1 - math.cos(a) * r, -0.1, 0.55 + math.sin(a) * r)))
        tube(stem, pts, [0.018 - 0.01 * i / 39 for i in range(40)], ring=6)
    x0, x1, _, z1 = bms_bbox([leaf, stem])
    k = min(2.4 / (2 * max(abs(x0), abs(x1))), 1.88 / z1)
    scale_bms([leaf, stem], k)
    scene(256, 200, samples=64, cz=1.0)
    obj("fern", leaf, mat_foliage("ff", "#050804", "#5a6a30", 0.35), smooth=False)
    obj("fh", stem, mat_foliage("fs", "#050804", "#5a6a30", 0.2))
    rim_rig((0, 0, 0.9), 1.0, rim=1.0, fill=1.0, top=0.6, spread=1.2)
    render(path)


def build_mushrooms(path):
    rnd = random.Random(81)
    stem, cap = bmesh.new(), bmesh.new()
    spec = [(-0.45, 0.0, 0.9, 0.42, 0.18), (0.25, 0.1, 1.35, 0.55, -0.12), (0.7, -0.2, 0.55, 0.28, -0.3),
            (-0.05, -0.3, 0.45, 0.22, 0.25), (-0.8, -0.1, 0.35, 0.18, 0.35)]
    for x, y, h, r, lean in spec:
        flora.mushroom(stem, cap, rnd, Vector((x, y, 0)), h, cap_r=r, lean=lean)
    # moss mound at the base
    mound = bmesh.new()
    blob(mound, (0, 0, -0.1), 0.9, 3, squash=(1.2, 0.6, 0.25), subdiv=3, rough=0.2)
    mound.normal_update()
    samp = surface_samples(mound, 700, rnd, weight=lambda f: max(0.0, f.normal.z))
    x0, x1, _, z1 = bms_bbox([stem, cap])
    k = min(1.8 / (2 * max(abs(x0), abs(x1), 0.9 * 1.2 * 1.25)), 1.9 / z1)
    scale_bms([stem, cap, mound], k)
    samp = [(p * k, n) for p, n in samp]
    scene(200, 200, samples=80, cz=1.0)
    obj("stems", stem, mat_dark("mst", "#0d0b09", 0.6, 0.3, 0.3))
    subsurf(obj("caps", cap, mat_cap("mcap")), 2)
    obj("mound", mound, mat_stone("mnd", "#050504", "#121210", "#1a2410", 1.0, 3, 0.3))
    hair("moss", moss_strands(samp, rnd, 0.05, 0.006, tuft=6, spread=0.014),
         mat_moss_hair("mm", "#030402", "#1d2a10", "#7a8a48", 0.3, sheen=0.3))
    rim_rig((0, 0, 0.8), 0.95, rim=1.0, fill=1.0, top=0.6)
    render(path)


def build_vine(path):
    rnd = random.Random(91)
    wood, leaf = bmesh.new(), bmesh.new()
    # main vine hangs from y=0 down ~4.9 units, swaying gently; a second thinner strand twines it
    main = []
    for i in range(80):
        t = i / 79
        main.append(Vector((0.18 * math.sin(t * 5.5) * t + 0.05 * math.sin(t * 17), 0.05 * math.cos(t * 6), 0.1 - t * 4.95)))
    tube(wood, main, [0.045 * (1 - 0.7 * i / 79) + 0.008 for i in range(80)], ring=7, bark=0.15, bark_f=10)
    twin = [p + Vector((0.035 * math.sin(i * 0.55), 0.035 * math.cos(i * 0.55), 0)) for i, p in enumerate(main[:60])]
    tube(wood, twin, [0.016] * len(twin), ring=5, bark=0.1)
    # side tendrils with curls
    for j in range(6):
        i0 = 10 + j * 10
        p0 = main[i0]
        sd = 1 if j % 2 else -1
        pts = []
        for s in range(20):
            t = s / 19
            a = t * 2.5 * math.pi * 0.6
            pts.append(p0 + Vector((sd * (0.25 * t + 0.05 * math.sin(a * 2)), 0, -0.35 * t)))
        tube(wood, pts, [0.014 * (1 - t / 20) + 0.004 for t in range(20)], ring=5)
        leaves_on_path_v(leaf, rnd, pts, 0.12, 0.17)
    leaves_on_path_v(leaf, rnd, main, 0.11, 0.26)
    scene(128, 512, samples=64, cz=-2.56)
    obj("vine", wood, mat_bark("vb", "#080605", "#1e1712", "#1a2410", 0.4, 6, stretch=(1, 1, 3), bump=0.3))
    obj("leaves", leaf, mat_foliage("vl", "#050804", "#5a6a30", 0.35))
    rim_rig((0, 0, -2.5), 1.6, rim=0.9, fill=1.0, top=0.5, spread=0.6)
    render(path)


def leaves_on_path_v(bm, rnd, pts, every, size):
    """Heart-shaped ivy leaves on short petioles, alternating sides, hanging down."""
    acc = 0.0
    sd = 1
    for i in range(1, len(pts)):
        seg = pts[i] - pts[i - 1]
        acc += seg.length
        if acc < every:
            continue
        acc = 0.0
        sd = -sd
        s = size * rnd.uniform(0.7, 1.15) * (0.6 + 0.4 * (1 - i / len(pts)))
        p = pts[i]
        pet = p + Vector((sd * s * 0.35, -0.03, -s * 0.05))
        tube(bm, [p, pet], [0.006, 0.004], ring=4)
        f = Vector((sd * rnd.uniform(0.3, 0.8), rnd.uniform(-0.5, 0.1), -1)).normalized()
        side = Vector((-f.z, 0, f.x)).normalized()
        leaf_shape(bm, pet, f, side, s, s * 0.32, curl=0.15,
                   normal=Vector((0, -1, 0.1)).normalized(), segs=7, fold=0.25)
