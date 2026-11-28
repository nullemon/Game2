"""Hazards and physics props: thornwheel, boulder, crate, log, stone, flytrap, gate, lantern."""
import math
import random

import bpy
import bmesh
from mathutils import Vector, Matrix, noise

from sprites_lib import *  # noqa


# ------------------------------------------------------------------ shared materials
def mat_thorn_wood(name="thornwood"):
    """Dark bramble bark; vertices with attribute tip->1 shift to a deep red (thorn tips)."""
    mat = new_mat(name)
    nb = NB(mat)
    oc = coord(nb, "Object")
    n1 = noise_tex(nb, 14, 8, 0.65, oc, distortion=0.4)
    col = nb.ramp(n1.outputs["Fac"], [(0.3, hexcol("#050403")), (0.75, hexcol("#1a120c"))])
    at = nb.n("ShaderNodeAttribute", attribute_name="tip")
    t = nb.math("POWER", at.outputs["Fac"], 2.2)
    col = nb.mix_rgb(t, col, hexcol("#6a0c06"))
    em = nb.mix_rgb(t, hexcol("#000000"), hexcol("#ff2a10"))
    nrm = bump_node(nb, n1.outputs["Fac"], 0.4, 0.01)
    nb.finish(principled(nb, col, 0.45, 0.5, nrm, sheen=0.2, sheen_col=hexcol("#fff0dc"),
                         emis=em, emis_str=nb.math("MULTIPLY", nb.math("POWER", at.outputs["Fac"], 6), 0.35)))
    return mat


def leaves_on_path(bm, rnd, pts, every=0.12, size=0.09, width=0.35, side_bias=0.0, droop=0.4):
    """Small pointed leaves along a polyline (ivy-ish)."""
    acc = 0.0
    for i in range(1, len(pts)):
        seg = (pts[i] - pts[i - 1])
        acc += seg.length
        while acc > every:
            acc -= every
            t = seg.normalized()
            sd = 1 if rnd.random() < 0.5 + side_bias else -1
            perp = Vector((-t.z, 0, t.x)) * sd
            f = (perp * 0.8 + t * 0.3 + Vector((0, rnd.uniform(-0.6, 0.3), -droop))).normalized()
            s = size * rnd.uniform(0.6, 1.2)
            leaf_shape(bm, pts[i], f, f.cross(Vector((0, 1, 0))).normalized() if abs(f.y) < 0.9 else Vector((1, 0, 0)),
                       s, s * width, curl=rnd.uniform(-0.3, 0.3), segs=4, fold=0.2)


# ------------------------------------------------------------------ thornwheel
def build_thornwheel(path):
    scene(384, 384, samples=96)
    rnd = random.Random(21)
    wood = mat_thorn_wood()
    bm = bmesh.new()
    Rc = 1.30
    # three vines braided around the ring
    for k in range(3):
        pts, rr = [], []
        N = 240
        for i in range(N + 1):
            a = 2 * math.pi * i / N
            ph = a * 7 + k * 2 * math.pi / 3
            rad = Rc + 0.075 * math.cos(ph) + 0.015 * noise.noise(Vector((a * 3, k, 0)))
            y = 0.075 * math.sin(ph)
            pts.append(Vector((math.cos(a) * rad, y, math.sin(a) * rad)))
            rr.append(0.052 + 0.01 * math.sin(a * 5 + k))
        tube(bm, pts, rr, ring=8, bark=0.12, bark_f=9, cap=False, seed=k)
    # a thinner wandering tendril
    pts = []
    for i in range(241):
        a = 2 * math.pi * i / 240
        rad = Rc + 0.13 * math.sin(a * 11) + 0.03
        pts.append(Vector((math.cos(a) * rad, 0.1 * math.cos(a * 11), math.sin(a) * rad)))
    tube(bm, pts, [0.022] * len(pts), ring=6, bark=0.1, cap=False)
    # spokes: pairs of twisted vines, gently S-curved
    S = 5
    for s in range(S):
        a0 = 2 * math.pi * s / S + 0.3
        for k in range(2):
            pts, rr = [], []
            N = 40
            for i in range(N + 1):
                t = i / N
                r = 0.16 + (Rc - 0.16) * t
                a = a0 + 0.35 * math.sin(math.pi * t)  # swirl
                tw = t * 4 * math.pi + k * math.pi
                off = 0.035 * math.sin(math.pi * t) + 0.01
                p = Vector((math.cos(a) * r, 0, math.sin(a) * r))
                perp = Vector((-math.sin(a), 0, math.cos(a)))
                p += perp * off * math.cos(tw) + Vector((0, off * math.sin(tw), 0))
                pts.append(p)
                rr.append(0.04 - 0.015 * t)
            tube(bm, pts, rr, ring=7, bark=0.12, bark_f=10, cap=False, seed=s + k)
    # hub knot
    blob(bm, (0, 0, 0), 0.2, 4, squash=(1, 0.6, 1), subdiv=3, rough=0.35, freq=2.5)
    for k in range(6):
        a = rnd.uniform(0, 2 * math.pi)
        pts = bezier(Vector((0, 0, 0)), Vector((math.cos(a) * .25, -0.1, math.sin(a) * .25)),
                     Vector((math.cos(a + 1) * .25, -0.05, math.sin(a + 1) * .25)),
                     Vector((math.cos(a + 1.6) * .12, 0.05, math.sin(a + 1.6) * .12)), 10)
        tube(bm, pts, [0.045 - 0.003 * i for i in range(11)], ring=6, bark=0.15)
    ob = obj("wheel", bm, wood)
    add_attr(ob, "tip", [0.0] * len(ob.data.vertices))

    # thorns
    tb = bmesh.new()
    tips = []
    NT = 44
    for i in range(NT):
        a = 2 * math.pi * (i + rnd.uniform(-0.25, 0.25)) / NT
        big = i % 2 == 0
        rd = Vector((math.cos(a), 0, math.sin(a)))
        tg = Vector((-math.sin(a), 0, math.cos(a)))
        base = rd * (Rc + 0.05) + Vector((0, rnd.uniform(-0.06, 0.06), 0))
        L = rnd.uniform(0.27, 0.36) if big else rnd.uniform(0.13, 0.2)
        d = (rd + tg * 0.35 + Vector((0, rnd.uniform(-0.25, 0.25), 0))).normalized()
        thorn(tb, base, d, L, 0.065 if big else 0.04, hook=tg * 0.5, tips=tips)
        # tiny inward/side thorns
        if rnd.random() < 0.7:
            a2 = a + rnd.uniform(-0.05, 0.05)
            rd2 = Vector((math.cos(a2), 0, math.sin(a2)))
            sd = Vector((0, rnd.choice((-1, 1)), 0))
            thorn(tb, rd2 * Rc + sd * 0.06, (sd + rd2 * 0.4 + tg * 0.3).normalized(), 0.09, 0.022, tips=tips)
        if rnd.random() < 0.6:
            thorn(tb, rd * (Rc - 0.07), (-rd + tg * 0.5).normalized(), rnd.uniform(0.08, 0.13), 0.025, hook=-tg * 0.3, tips=tips)
    # thorns on the spokes
    for s in range(S):
        a0 = 2 * math.pi * s / S + 0.3
        for j in range(5):
            t = 0.25 + 0.14 * j
            r = 0.16 + (Rc - 0.16) * t
            a = a0 + 0.35 * math.sin(math.pi * t)
            p = Vector((math.cos(a) * r, 0, math.sin(a) * r))
            perp = Vector((-math.sin(a), 0, math.cos(a))) * (1 if j % 2 else -1)
            thorn(tb, p + perp * 0.03, (perp + Vector((math.cos(a), 0, math.sin(a))) * 0.4).normalized(),
                  rnd.uniform(0.08, 0.14), 0.026, tips=tips)
    to = obj("thorns", tb, wood)
    add_attr(to, "tip", tips)
    rim_rig((0, 0, 0), 1.6, rim=0.85, fill=1.0, top=0.6)
    render(path)


# ------------------------------------------------------------------ boulder
def build_boulder(path):
    scene(256, 256, samples=96)
    rnd = random.Random(5)
    bm = bmesh.new()
    vs = blob(bm, (0, 0, 0), 1.0, 8, squash=(1.0, 0.9, 0.97), subdiv=5, rough=0.1, freq=0.9, octaves=3)
    # facets + small chips
    for v in vs:
        d = v.co.normalized()
        f = noise.noise(d * 3.2 + Vector((9, 1, 2)))
        v.co *= 1 + 0.045 * (abs(f) * -2 + 1) + 0.015 * noise.noise(d * 12)
    # chisel: flatten the rock against a few random planes -> fractured facets
    for k in range(16):
        n = Vector((rnd.gauss(0, 1), rnd.gauss(0, 0.6), rnd.gauss(0, 1))).normalized()
        dpl = rnd.uniform(0.93, 1.0)
        for v in vs:
            dd = v.co.dot(n)
            if dd > dpl:
                v.co -= n * (dd - dpl) * 0.92
    # rescale so max silhouette radius (XZ) == 1.16
    mx = max(math.hypot(v.co.x, v.co.z) for v in vs)
    for v in vs:
        v.co *= 1.15 / mx
    bm.normal_update()
    samples = surface_samples(bm, 900, rnd, weight=lambda f: max(0.0, f.normal.z - 0.15) ** 1.5)
    obj("boulder", bm, mat_stone("bstone", "#0e0e10", "#2a2a30", "#1c2a12", 1.0, 1.6, 0.6, lichen=0.4))
    hair("moss", moss_strands(samples, rnd, 0.06, 0.006, tuft=6, spread=0.015, lean=(0, 0, 0.3)),
         mat_moss_hair("bm", "#030402", "#1d2a10", "#7a8a48", 0.3, sheen=0.3))
    rim_rig((0, 0, 0), 1.15, rim=0.85, fill=1.0, top=0.7)
    render(path)


# ------------------------------------------------------------------ crate
def mat_wood(name, along="X", dark="#0c0907", mid="#2a1d12"):
    mat = new_mat(name)
    nb = NB(mat)
    oc = coord(nb, "Object")
    mp = nb.n("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (0.12, 1, 1) if along == "X" else (1, 1, 0.12)
    nb.l(oc, mp.inputs["Vector"])
    n1 = noise_tex(nb, 7, 8, 0.6, mp.outputs[0], distortion=1.5)
    w = nb.n("ShaderNodeTexWave")
    w.wave_type = "BANDS"
    w.bands_direction = "Z" if along == "X" else "X"
    w.inputs["Scale"].default_value = 3.0
    w.inputs["Distortion"].default_value = 9
    w.inputs["Detail"].default_value = 4
    nb.l(mp.outputs[0], w.inputs["Vector"])
    g = nb.math("MULTIPLY", n1.outputs["Fac"], nb.math("ADD", nb.math("MULTIPLY", w.outputs["Fac"], 0.5), 0.6))
    col = nb.ramp(g, [(0.15, hexcol("#030202")), (0.45, hexcol(dark)), (0.8, hexcol(mid))])
    nrm = bump_node(nb, g, 0.5, 0.012)
    nb.finish(principled(nb, col, 0.75, 0.35, nrm, sheen=0.25, sheen_col=hexcol("#fff0dc")))
    return mat


def board(bm, cx, cz, w, h, d, y0=0.0, rnd=None, rot=0.0):
    m = Matrix.Translation((cx, y0, cz)) @ Matrix.Rotation(rot, 4, "Y") @ Matrix.Diagonal((w, d, h, 1))
    bmesh.ops.create_cube(bm, size=1.0, matrix=m)


def bevel(ob, w=0.02, seg=2):
    m = ob.modifiers.new("bv", "BEVEL")
    m.width = w
    m.segments = seg
    m.limit_method = "ANGLE"
    return m


def build_crate(path):
    scene(192, 192, samples=96)
    rnd = random.Random(9)
    S = 1.76
    h = S / 2
    wh, wv = mat_wood("wh", "X"), mat_wood("wv", "Z", "#0b0806", "#251a10")
    # back box (body)
    bb = bmesh.new()
    board(bb, 0, 0, S - 0.06, S - 0.06, S * 0.9, y0=0.05)
    obj("body", bb, mat_dark("inner", "#050403"))
    # front horizontal planks with gaps (slight jitter)
    planks = bmesh.new()
    n = 4
    ph = (S - 0.3) / n
    for i in range(n):
        cz = -h + 0.15 + ph * (i + 0.5)
        board(planks, rnd.uniform(-0.01, 0.01), cz, S - 0.3, ph - 0.025, 0.12, y0=-S * 0.45, rot=rnd.uniform(-0.01, 0.01))
    po = obj("planks", planks, wh, smooth=False)
    bevel(po, 0.018)
    # frame boards
    fr = bmesh.new()
    board(fr, -h + 0.08, 0, 0.16, S, 0.16, y0=-S * 0.47)
    board(fr, h - 0.08, 0, 0.16, S, 0.16, y0=-S * 0.47)
    fo = obj("frameV", fr, wv, smooth=False)
    bevel(fo, 0.02)
    fr2 = bmesh.new()
    board(fr2, 0, h - 0.08, S - 0.32, 0.16, 0.16, y0=-S * 0.47)
    board(fr2, 0, -h + 0.08, S - 0.32, 0.16, 0.16, y0=-S * 0.47)
    # diagonal brace
    L = math.hypot(S - 0.32, S - 0.32)
    board(fr2, 0, 0, L - 0.08, 0.15, 0.1, y0=-S * 0.5, rot=-math.atan2(S - 0.32, S - 0.32))
    fo2 = obj("frameH", fr2, wh, smooth=False)
    bevel(fo2, 0.02)
    # iron corner brackets + rivets
    ir = bmesh.new()
    rv = bmesh.new()
    for sx in (-1, 1):
        for sz in (-1, 1):
            cx, cz = sx * (h - 0.13), sz * (h - 0.13)
            board(ir, cx, sz * (h - 0.04), 0.3, 0.1, 0.03, y0=-S * 0.56)
            board(ir, sx * (h - 0.04), cz, 0.1, 0.3, 0.03, y0=-S * 0.56)
            for (px, pz) in ((cx - sx * 0.07, sz * (h - 0.04)), (sx * (h - 0.04), cz - sz * 0.07), (sx * (h - 0.04), sz * (h - 0.04))):
                bmesh.ops.create_uvsphere(rv, u_segments=10, v_segments=6, radius=0.025,
                                          matrix=Matrix.Translation((px, -S * 0.56 - 0.012, pz)))
    # horizontal iron band across the middle
    board(ir, 0, 0.0, S - 0.08, 0.1, 0.03, y0=-S * 0.57)
    for i in range(7):
        bmesh.ops.create_uvsphere(rv, u_segments=10, v_segments=6, radius=0.022,
                                  matrix=Matrix.Translation((-h + 0.2 + i * (S - 0.4) / 6, -S * 0.57 - 0.02, 0)))
    io = obj("iron", ir, mat_iron(), smooth=False)
    bevel(io, 0.008)
    obj("rivets", rv, mat_iron("riv"))
    # moss on the top edge, a few tufts drooping over the front
    rnd2 = random.Random(3)
    samp = []
    for i in range(520):
        x = rnd2.uniform(-h + 0.02, h - 0.02)
        if rnd2.random() < (0.35 + 0.65 * (0.5 + 0.5 * math.sin(x * 2.3 + 1))):
            samp.append((Vector((x, rnd2.uniform(-S * 0.5, S * 0.4), h - 0.005)), Vector((0, -0.15, 1)).normalized()))
    for i in range(90):
        x = rnd2.uniform(-h * 0.9, h * 0.2)
        samp.append((Vector((x, -S * 0.53, h - rnd2.uniform(0.02, 0.18) * (1 - abs(x) / h))), Vector((0, -1, 0.3)).normalized()))
    hair("moss", moss_strands(samp, rnd2, 0.055, 0.006, tuft=6, spread=0.014, droop=0.2),
         mat_moss_hair("cm", "#030402", "#1d2a10", "#7a8a48", 0.3, sheen=0.3))
    rim_rig((0, 0, 0), 0.95, rim=0.9, fill=1.2, top=0.7)
    render(path)


# ------------------------------------------------------------------ log
def build_log(path):
    scene(768, 128, samples=64)
    rnd = random.Random(14)
    bm = bmesh.new()
    pts = [Vector((-3.7 + 7.4 * i / 80, 0, 0.012 * math.sin(i * 0.4))) for i in range(81)]
    rr = [0.455 * (1 + 0.02 * math.sin(i * 0.7)) for i in range(81)]
    rings = tube(bm, pts, rr, ring=40, bark=0.05, bark_f=3, grooves=0.025, cap=False)
    # end caps (cut faces)
    for ring_ in (rings[0], rings[-1]):
        bm.faces.new(ring_ if ring_ is rings[-1] else list(reversed(ring_)))
    # branch stubs
    for x, a in ((-1.6, 0.5), (1.1, -0.3), (2.7, 0.2)):
        b0 = Vector((x, -0.05, 0.3))
        d = Vector((math.sin(a), -0.3, 1)).normalized()
        tube(bm, [b0, b0 + d * 0.2, b0 + d * 0.3], [0.08, 0.06, 0.05], ring=8, bark=0.1)
    bm.normal_update()
    samp = surface_samples(bm, 2600, rnd, weight=lambda f: max(0.0, f.normal.z - 0.3) * (0.4 + 0.6 * max(0, noise.noise(f.calc_center_median() * 0.8))))
    # ring texture on caps via a separate material slot would be invisible side-on; keep bark only
    obj("log", bm, mat_bark("logbark", "#0b0806", "#2a1f16", "#1d2a12", 1.0, 2.0, stretch=(0.25, 1, 1)))
    hair("moss", moss_strands(samp, rnd, 0.05, 0.006, tuft=5, spread=0.014),
         mat_moss_hair("lm", "#030402", "#1d2a10", "#7a8a48", 0.3, sheen=0.3))
    # a few tiny pale mushrooms on top (accent)
    mb, cb = bmesh.new(), bmesh.new()
    for x in (-2.4, -2.28, 1.6):
        base = Vector((x, -0.15, 0.4))
        hgt = rnd.uniform(0.07, 0.11)
        tube(mb, [base, base + Vector((0.01, 0, hgt))], [0.012, 0.009], ring=6)
        bmesh.ops.create_uvsphere(cb, u_segments=12, v_segments=6, radius=0.04,
                                  matrix=Matrix.Translation(base + Vector((0.01, 0, hgt))) @ Matrix.Diagonal((1, 1, 0.45, 1)))
    obj("mstem", mb, mat_dark("ms", "#14110c"))
    obj("mcap", cb, mat_dark("mc", "#1e1812", 0.5))
    for sx in (-1, 1):
        area(Vector((sx * 3.0, 2.0, 0.6)), Vector((sx * 2.0, 0, 0)), 220, size=2.0, color=RIM_COL)
        area(Vector((sx * 0.5, 2.0, 0.6)), Vector((sx * 0.5, 0, 0)), 120, size=2.0, color=RIM_COL)
    area(Vector((0, 1.0, 2.5)), Vector((0, 0, 0)), 260, size=7.0, color=RIM_COL, shape="RECTANGLE", size_y=1.0)
    area(Vector((-1.5, -4, 2.5)), Vector((0, 0, 0)), 30, size=6, color=FILL_COL)
    render(path)


# ------------------------------------------------------------------ stone block
def build_stone(path):
    scene(256, 256, samples=96)
    rnd = random.Random(12)
    bm = bmesh.new()
    H = 1.2
    bmesh.ops.create_cube(bm, size=2 * H)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=40, use_grid_fill=True)
    off = Vector((3.3, 1.1, 7.7))
    for v in bm.verts:
        c = v.co
        # closeness to edges: how many coords are near +-H
        ex = [max(0.0, 1 - (H - abs(q)) / 0.22) for q in c]
        ex.sort()
        edge = ex[1]  # second largest -> near an edge
        corner = ex[0]
        chip = max(0.0, noise.noise(c * 2.0 + off) + 0.25) * 0.3 * edge ** 1.5 + 0.22 * corner * max(0.0, noise.noise(c * 4 + off) + 0.2)
        rough = 0.006 * noise.noise(c * 14)
        n = Vector([math.copysign(1, q) if abs(q) > H - 1e-4 else 0 for q in c])
        n = n.normalized() if n.length else c.normalized()
        v.co = c - c.normalized() * chip * 0.9 - n * chip * 0.4 + n * rough
    bm.normal_update()
    samp = surface_samples(bm, 1600, rnd, weight=lambda f: (max(0.0, f.normal.z - 0.5)) * (0.3 + max(0, noise.noise(f.calc_center_median() * 1.3 + off))))
    ob = obj("block", bm, mat_stone("blk", "#0f0f11", "#2c2c33", "#1c2a12", 0.8, 1.4, 0.7, lichen=0.3))
    # carved rune on the front face: shallow grooves with a faint glow
    rb = bmesh.new()
    strokes = [
        [(0, 0.55), (0, -0.55)],
        [(0, 0.35), (0.32, 0.6)], [(0, 0.35), (-0.32, 0.6)],
        [(0, -0.05), (0.28, 0.18)], [(0, -0.05), (-0.28, 0.18)],
        [(0, -0.45), (0.25, -0.62)], [(0, -0.45), (-0.25, -0.62)],
    ]
    ring_pts = [Vector((0.62 * math.cos(a), -H - 0.003, 0.72 * math.sin(a))) for a in [i * 2 * math.pi / 64 for i in range(65)]]
    tube(rb, ring_pts, [0.012] * 65, ring=6, cap=False)
    for s in strokes:
        pts = [Vector((x, -H - 0.003, z)) for x, z in s]
        pts = [pts[0].lerp(pts[1], t / 6) for t in range(7)]
        tube(rb, pts, [0.015] * 7, ring=6, cap=True, cap_base=True)
    for i in range(9):
        a = i * 2 * math.pi / 9
        p = Vector((0.82 * math.cos(a), -H - 0.003, 0.9 * math.sin(a)))
        bmesh.ops.create_icosphere(rb, subdivisions=1, radius=0.025, matrix=Matrix.Translation(p))
    for v in rb.verts:
        v.co.x *= 0.62
        v.co.z *= 0.62
    mat = new_mat("rune")
    nb = NB(mat)
    nb.finish(add_shader(nb, principled(nb, hexcol("#050505"), 0.9, 0.2), nb.emission(hexcol("#9fe0c8"), 0.12)))
    obj("rune", rb, mat)
    hair("moss", moss_strands(samp, rnd, 0.07, 0.007, tuft=6, spread=0.016, lean=(0, -0.2, 0)),
         mat_moss_hair("sm", "#030402", "#1d2a10", "#7a8a48", 0.3, sheen=0.3))
    rim_rig((0, 0, 0), 1.25, rim=0.9, fill=1.2, top=0.7)
    render(path)


# ------------------------------------------------------------------ flytrap
def mat_trap(name="trap"):
    """Outer skin near-black green; inner (backfacing) surface a dim glowing crimson."""
    mat = new_mat(name)
    nb = NB(mat)
    oc = coord(nb, "Object")
    n1 = noise_tex(nb, 20, 6, 0.6, oc)
    geo = nb.n("ShaderNodeNewGeometry")
    outc = nb.ramp(n1.outputs["Fac"], [(0.3, hexcol("#040603")), (0.8, hexcol("#121a0a"))])
    outer = principled(nb, outc, 0.4, 0.5, bump_node(nb, n1.outputs["Fac"], 0.3, 0.01), sheen=0.3, sheen_col=hexcol("#fff0dc"))
    v = voronoi(nb, 40, oc)
    dots = nb.math("LESS_THAN", v.outputs["Distance"], 0.18)
    inc = nb.mix_rgb(dots, hexcol("#5a0f10"), hexcol("#a8381c"))
    inner = principled(nb, inc, 0.35, 0.5, emis=nb.mix_rgb(dots, hexcol("#8a1a14"), hexcol("#ff7a40")), emis_str=0.55)
    nb.finish(mix_shader(nb, geo.outputs["Backfacing"], outer, inner))
    return mat


def jaw(bm, L, W, H, sign, teeth_bm, teeth_tips, rnd, open_deg, head_rot, centre, teeth=True):
    """One clam-shell lobe. Local frame: hinge at origin, extends +X, depth Y, bulges sign*Z."""
    R = Matrix.Translation(centre) @ head_rot @ Matrix.Rotation(math.radians(open_deg * sign), 4, "Y").inverted()
    nu, nv = 18, 16
    grid = []
    for i in range(nu + 1):
        a = math.pi * i / nu  # around the rim, 0..pi (from -Y side to +Y side via the tip)
        row = []
        for j in range(nv + 1):
            t = j / nv  # 0 = rim, 1 = crown
            rx = L * 0.5 * (1 - math.cos(a * 1.0)) * 1.0
            ry = -W * math.cos(a) * 0 + 0
            # rim ellipse point
            px = L * (0.5 + 0.5 * math.sin(a - math.pi / 2) * -1) if False else L * 0.5 * (1 + math.cos(math.pi - a) * -1 * -1)
            px = L * 0.5 - L * 0.5 * math.cos(a) * -1
            py = W * math.cos(a) * -1
            # shrink toward the midline (y->0) as we rise to the crown
            k = math.sin(t * math.pi / 2)
            q = Vector((px, py * (1 - k), sign * H * math.sin(t * math.pi / 2) * math.sin(a) ** 0.6))
            row.append(bm.verts.new(R @ q))
        grid.append(row)
    for i in range(nu):
        for j in range(nv):
            f = (grid[i][j], grid[i + 1][j], grid[i + 1][j + 1], grid[i][j + 1])
            bm.faces.new(f if sign > 0 else tuple(reversed(f)))
    if teeth:
        n = 22
        for i in range(1, n):
            a = math.pi * i / n
            px = L * 0.5 + L * 0.5 * math.cos(a)
            py = -W * math.cos(a) * 0 + W * math.sin(a) * 0  # (rim lies on y=W*cos)
            px = L * 0.5 - L * 0.5 * math.cos(a) * -1
            base = Vector((L * 0.5 - L * 0.5 * math.cos(a) * -1, -W * math.cos(a), 0))
            outward = Vector((math.sin(a) * 0.0 + (base.x - L * 0.5) / (L * 0.5), base.y / W, 0)).normalized()
            d = (outward * 0.55 + Vector((0, 0, -sign * 0.9))).normalized() if False else (outward * 0.8 + Vector((0, 0, sign * 0.25))).normalized()
            ln = (0.16 + 0.06 * math.sin(a)) * rnd.uniform(0.85, 1.1)
            hook = Vector((0, 0, -sign * 1.6))
            b0 = R @ base
            d0 = (R.to_3x3() @ d).normalized()
            hk = R.to_3x3() @ hook
            thorn(teeth_bm, b0, d0, ln, 0.016, hook=hk, ring=5, tips=teeth_tips)


def build_flytrap(path, shut=False):
    scene(256, 256, samples=96)
    rnd = random.Random(31)
    head_c = Vector((-0.04, 0, 0.16))
    head_rot = Matrix.Rotation(math.radians(-28), 4, "X") @ Matrix.Rotation(math.radians(-14), 4, "Y")
    skin = mat_trap()
    bm = bmesh.new()
    tb = bmesh.new()
    tips = []
    L, W, Hh = 0.98, 0.48, 0.34
    op = 6 if shut else 38
    hinge = head_c + Vector((-0.5, 0, 0))
    jaw(bm, L, W, Hh, 1, tb, tips, rnd, op, head_rot, hinge)
    jaw(bm, L, W, Hh, -1, tb, tips, rnd, op, head_rot, hinge)
    obj("jaws", bm, skin)
    to = obj("teeth", tb, mat_thorn_wood("teeth"))
    add_attr(to, "tip", [t * 0.6 for t in tips])
    # stem from the base up into the hinge
    sb = bmesh.new()
    base = Vector((0, 0.05, -1.24))
    pts = bezier(base, base + Vector((0.18, 0, 0.5)), hinge + Vector((-0.35, 0, -0.55)), hinge + Vector((0.02, 0, 0.0)), 24)
    tube(sb, pts, [0.075 - 0.03 * (i / 24) for i in range(25)], ring=10, bark=0.08, bark_f=8)
    # a leaf collar + base leaves (long, serrated-looking blades)
    lb = bmesh.new()
    for k, (a, ln) in enumerate(((-1.2, 0.55), (1.15, 0.6), (-0.55, 0.42), (0.6, 0.45), (-1.45, 0.4), (1.45, 0.38))):
        f = Vector((math.sin(a), rnd.uniform(-0.4, 0.4), math.cos(a))).normalized()
        leaf_shape(lb, base + Vector((0, 0, 0.02)), f, Vector((f.z, 0, -f.x)), ln, ln * 0.18, curl=-0.35, normal=Vector((-f.z * 0 - math.copysign(0.2, a), -1, 0)).normalized(), segs=8, fold=0.3)
    for a in (-0.9, 0.9):
        p = pts[10]
        f = Vector((math.sin(a), -0.2, math.cos(a))).normalized()
        leaf_shape(lb, p, f, Vector((f.z, 0, -f.x)), 0.22, 0.06, curl=-0.2, segs=6, fold=0.2)
    obj("stem", sb, mat_bark("stemb", "#060805", "#18200d", "#1d2a12", 0.0, 6, stretch=(1, 1, 3), bump=0.3))
    obj("leaves", lb, mat_leaf("tl", "#070b04", "#6a7a38", 0.3))
    # interior glow light (soft) when open
    if not shut:
        ld = bpy.data.lights.new("in", "POINT")
        ld.energy = 2.0
        ld.color = hexcol("#ff6a3a")[:3]
        ld.shadow_soft_size = 0.2
        lo = bpy.data.objects.new("in", ld)
        link(lo)
        lo.location = head_c + Vector((0, -0.15, 0))
    rim_rig((0, 0, -0.1), 1.2, rim=0.9, fill=1.0, top=0.7)
    render(path)


# ------------------------------------------------------------------ gate
def build_gate(path):
    scene(384, 512, samples=80)
    rnd = random.Random(41)
    C = Vector((0, 0, 0.06))
    Ri, Ro = 1.24, 1.66
    stone = mat_stone("gst", "#0e0e10", "#2a2a31", "#1c2a12", 1.0, 1.5, 0.7, lichen=0.35)
    bm = bmesh.new()
    n = 15
    gap = 0.018
    broken = {4}
    for i in range(n):
        if i in broken:
            continue
        a0 = 2 * math.pi * i / n + gap - math.pi / 2 + math.pi / n
        a1 = 2 * math.pi * (i + 1) / n - gap - math.pi / 2 + math.pi / n
        key = (i == (n // 2) + 0) if False else False
        ro = Ro + (0.1 if abs(((a0 + a1) / 2) - math.pi / 2) < 0.2 else 0) + rnd.uniform(-0.03, 0.03)
        ri = Ri + rnd.uniform(-0.02, 0.02)
        dep = 0.5
        seg = 8
        vs = []
        for s in range(seg + 1):
            a = a0 + (a1 - a0) * s / seg
            for r in (ri, ro):
                for y in (-dep / 2, dep / 2):
                    vs.append((Vector((math.cos(a) * r, y, math.sin(a) * r)) + C))
        # build as a lofted box
        ring_v = []
        for s in range(seg + 1):
            ring_v.append([bm.verts.new(vs[s * 4 + k]) for k in (0, 1, 3, 2)])  # ri-front, ri-back, ro-back, ro-front
        for s in range(seg):
            for k in range(4):
                a, b = ring_v[s], ring_v[s + 1]
                bm.faces.new((a[k], a[(k + 1) % 4], b[(k + 1) % 4], b[k]))
        bm.faces.new(list(reversed(ring_v[0])))
        bm.faces.new(ring_v[-1])
    # pillars/base: two stacked plinths each side + a stepped threshold
    for sx in (-1, 1):
        for j, (w, hgt, z) in enumerate(((0.62, 0.5, -1.62), (0.7, 0.42, -2.08))):
            m = Matrix.Translation((sx * 1.42 + rnd.uniform(-0.02, 0.02), 0, z)) @ Matrix.Diagonal((w, 0.6 + j * 0.06, hgt, 1))
            bmesh.ops.create_cube(bm, size=1.0, matrix=m)
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((0, 0.05, -2.42)) @ Matrix.Diagonal((3.6, 0.8, 0.28, 1)))
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((0, 0.0, -2.2)) @ Matrix.Diagonal((2.3, 0.7, 0.18, 1)))
    # subdivide + roughen everything (chipped stone)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=4, use_grid_fill=True)
    off = Vector((2, 5, 1))
    for v in bm.verts:
        v.co += Vector((noise.noise(v.co * 3 + off), noise.noise(v.co * 3 + off * 2), noise.noise(v.co * 3 + off * 3))) * 0.035
    bm.normal_update()
    samp = surface_samples(bm, 2600, rnd, weight=lambda f: max(0.0, f.normal.z - 0.35) * (0.3 + max(0, noise.noise(f.calc_center_median() * 1.1))))
    go = obj("ring", bm, stone)
    bevel(go, 0.03, 2)
    # fallen voussoir fragment near the base (right)
    fb = bmesh.new()
    blob(fb, (1.55, -0.3, -2.33), 0.18, 6, squash=(1.3, 1, 0.7), subdiv=2, rough=0.2)
    obj("frag", fb, stone)
    # faint runes on the stones (inner face of the ring, facing camera)
    rb = bmesh.new()
    for i in range(n):
        if i in broken:
            continue
        a = 2 * math.pi * (i + 0.5) / n - math.pi / 2 + math.pi / n
        r = (Ri + Ro) / 2
        p = C + Vector((math.cos(a) * r, -0.26, math.sin(a) * r))
        t = Vector((-math.sin(a), 0, math.cos(a)))
        rd = Vector((math.cos(a), 0, math.sin(a)))
        glyph = rnd.choice([[(-1, 0), (1, 0)], [(0, -1), (0, 1)], [(-1, -1), (0, 1), (1, -1)], [(-1, 1), (0, -1), (1, 1)]])
        pts = [p + t * gx * 0.07 + rd * gz * 0.09 for gx, gz in glyph]
        dense = []
        for k in range(len(pts) - 1):
            dense += [pts[k].lerp(pts[k + 1], s / 4) for s in range(5)]
        tube(rb, dense, [0.011] * len(dense), ring=5, cap=True, cap_base=True)
    obj("runes", rb, mat_emit("grune", "#bfe8d4", 0.45))
    # roots: thick gnarled roots climbing from the base around both sides of the ring
    wood = mat_bark("groot", "#090705", "#221a12", "#1d2a12", 0.8, 4)
    wb = bmesh.new()
    lb = bmesh.new()
    rootpaths = []
    for sx, a_end, thick in ((-1, 2.25, 0.085), (-1, 1.75, 0.05), (1, 0.55, 0.075), (1, 1.1, 0.045)):
        pts, rr = [], []
        start_a = math.pi if sx < 0 else 0.0
        steps = 40
        a_end_abs = a_end if sx > 0 else a_end
        for s in range(steps + 1):
            t = s / steps
            if t < 0.3:  # climb up the pillar
                tt = t / 0.3
                p = Vector((sx * (1.72 + 0.05 * math.sin(tt * 6)), -0.32, -2.3 + tt * 2.3)) + C * 0
            else:
                tt = (t - 0.3) / 0.7
                a = (start_a + (a_end_abs - start_a) * tt)
                r = Ro + 0.02 + 0.06 * math.sin(tt * 9 + sx)
                p = C + Vector((math.cos(a) * r, -0.32 + 0.12 * math.sin(tt * 7), math.sin(a) * r))
            pts.append(p)
            rr.append(thick * (1 - 0.75 * t) + 0.01)
        # smooth junction
        rootpaths.append(pts)
        tube(wb, pts, rr, ring=7, bark=0.2, bark_f=12, seed=sx)
    # base root flare
    for k in range(9):
        sx = rnd.choice((-1, 1))
        b = Vector((sx * rnd.uniform(1.0, 1.85), -0.35, rnd.uniform(-1.9, -1.4)))
        d = Vector((sx * rnd.uniform(0.2, 1.0), rnd.uniform(-0.4, 0), -1)).normalized()
        pts = [b, b + d * 0.3 + Vector((0, 0, 0.05)), b + d * 0.6, Vector((b.x + d.x * 0.8, b.y, -2.56))]
        pts = bezier(*pts, 10)
        tube(wb, pts, [0.05 * (1 - 0.6 * i / 10) for i in range(11)], ring=6, bark=0.2, bark_f=12)
        rootpaths.append(pts)
    obj("roots", wb, wood)
    for pts in rootpaths:
        leaves_on_path(lb, rnd, pts, every=0.09, size=0.085, droop=0.6)
    # hanging moss curtains from the arch top and ivy strands
    strands = []
    for i in range(60):
        a = rnd.uniform(0.35, 2.8)
        if 4 * 2 * math.pi / 15 - math.pi / 2 < a < 5 * 2 * math.pi / 15 - math.pi / 2 + 0.2:
            continue
        r = rnd.uniform(Ri - 0.02, Ro)
        p = C + Vector((math.cos(a) * r, rnd.uniform(-0.3, -0.1), math.sin(a) * r - 0.05))
        ln = rnd.uniform(0.15, 0.55) * (1 if math.sin(a) > 0.3 else 0.4)
        # keep the portal interior clear: inner-edge strands are short
        if r < Ri + 0.12:
            ln *= 0.35
        pts = [p + Vector((0.02 * math.sin(k * 1.3 + i), 0, -ln * k / 6)) for k in range(7)]
        strands.append((pts, [0.008 * (1 - k / 7) + 0.001 for k in range(7)]))
    hair("hang", strands, mat_moss_hair("hm", "#030402", "#1a2610", "#7a8a48", 0.35, sheen=0.3))
    hair("moss", moss_strands(samp, rnd, 0.07, 0.007, tuft=6, spread=0.016),
         mat_moss_hair("gm", "#030402", "#1d2a10", "#7a8a48", 0.3, sheen=0.3))
    obj("ivy", lb, mat_leaf("ivy", "#060904", "#5a6a30", 0.3))
    rim_rig(C, 2.0, rim=0.8, fill=1.0, top=0.6)
    render(path)


# ------------------------------------------------------------------ lantern
def build_lantern(path):
    scene(128, 256, samples=96)
    rnd = random.Random(51)
    wood = mat_bark("post", "#0b0806", "#2a1f16", "#1d2a12", 0.6, 5, stretch=(1, 1, 0.3))
    bm = bmesh.new()
    post = bezier(Vector((0.02, 0, -1.34)), Vector((-0.06, 0, -0.5)), Vector((-0.42, 0, 0.2)), Vector((-0.34, 0, 1.08)), 30)
    tube(bm, post, [0.085 - 0.03 * i / 30 for i in range(31)], ring=10, bark=0.12, bark_f=7, grooves=0.04)
    arm = bezier(Vector((-0.42, 0, 0.98)), Vector((-0.3, 0, 1.2)), Vector((-0.05, 0, 1.22)), Vector((0.2, 0, 1.13)), 16)
    tube(bm, arm, [0.05 - 0.02 * i / 16 for i in range(17)], ring=8, bark=0.12, bark_f=8)
    # root flare at the base
    for a in (-1.2, -0.5, 0.6, 1.3):
        b = Vector((0.02, 0, -1.12))
        d = Vector((math.sin(a), 0.1, -0.5)).normalized()
        tube(bm, bezier(b, b + d * 0.1, b + d * 0.2 + Vector((0, 0, -0.08)), b + Vector((d.x * 0.32, 0, -0.24)), 8),
             [0.05 * (1 - i / 9) + 0.01 for i in range(9)], ring=6, bark=0.15)
    # a little side twig with leaves
    tw = bezier(Vector((-0.2, 0, -0.1)), Vector((-0.3, 0, 0.0)), Vector((-0.45, 0, 0.05)), Vector((-0.55, 0, 0.18)), 8)
    tube(bm, tw, [0.02 - 0.012 * i / 8 for i in range(9)], ring=6)
    obj("post", bm, wood)
    lb = bmesh.new()
    leaves_on_path(lb, rnd, tw, every=0.07, size=0.08, droop=0.2)
    ivy = [Vector((0.02 - 0.05 * math.sin(t * 9), -0.09, -1.25 + t * 1.6)) + Vector((-0.4 * t * t, 0, 0)) for t in [i / 30 for i in range(31)]]
    leaves_on_path(lb, rnd, ivy, every=0.08, size=0.07, droop=0.5)
    obj("leaves", lb, mat_leaf("ll", "#060904", "#5a6a30", 0.3))
    # lantern: iron cage, glass, glowing wick
    C = Vector((0.0, 0, 0.80))
    ir = bmesh.new()
    # hook + ring
    tube(ir, [Vector((0.0, 0, 1.15)), Vector((0.0, 0, 1.08)), Vector((0, 0, 1.03))], [0.012] * 3, ring=6)
    ring_pts = [C + Vector((0.05 * math.cos(a), 0, 0.28 + 0.05 * math.sin(a))) for a in [i * 2 * math.pi / 16 for i in range(17)]]
    tube(ir, ring_pts, [0.01] * 17, ring=5, cap=False)
    # roof (cone) and base
    bmesh.ops.create_cone(ir, cap_ends=True, segments=6, radius1=0.2, radius2=0.03, depth=0.12,
                          matrix=Matrix.Translation(C + Vector((0, 0, 0.19))))
    bmesh.ops.create_cone(ir, cap_ends=True, segments=6, radius1=0.15, radius2=0.18, depth=0.06,
                          matrix=Matrix.Translation(C + Vector((0, 0, -0.2))))
    bmesh.ops.create_cone(ir, cap_ends=True, segments=6, radius1=0.05, radius2=0.12, depth=0.05,
                          matrix=Matrix.Translation(C + Vector((0, 0, -0.255))))
    # corner bars
    for k in range(6):
        a = k * math.pi / 3 + math.pi / 6
        p0 = C + Vector((math.cos(a) * 0.155, math.sin(a) * 0.155, -0.18))
        p1 = C + Vector((math.cos(a) * 0.175, math.sin(a) * 0.175, 0.14))
        tube(ir, [p0, p0.lerp(p1, 0.5) + Vector((math.cos(a) * 0.01, math.sin(a) * 0.01, 0)), p1], [0.011] * 3, ring=5)
    io = obj("iron", ir, mat_iron("liron"), smooth=False)
    # glass: hexagonal frustum, slightly frosted warm glass
    gb = bmesh.new()
    bmesh.ops.create_cone(gb, cap_ends=False, segments=6, radius1=0.15, radius2=0.17, depth=0.32,
                          matrix=Matrix.Translation(C + Vector((0, 0, -0.02))) @ Matrix.Rotation(math.pi / 6, 4, "Z"))
    gm = new_mat("glass")
    nb = NB(gm)
    lw = nb.n("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.4
    gl = principled(nb, hexcol("#ffd9a0"), 0.25, 0.5, trans=1.0)
    gl_em = nb.emission(nb.ramp(lw.outputs["Facing"], [(0.0, hexcol("#ffcf86")), (1.0, hexcol("#a8501c"))]), 0.9)
    nb.finish(add_shader(nb, gl, gl_em))
    go = obj("glass", gb, gm)
    # wick flame / glowing seed inside
    fb = bmesh.new()
    bmesh.ops.create_uvsphere(fb, u_segments=16, v_segments=10, radius=0.055,
                              matrix=Matrix.Translation(C + Vector((0, 0, -0.02))) @ Matrix.Diagonal((0.8, 0.8, 1.35, 1)))
    obj("flame", fb, mat_emit("flame", "#fff0c8", 4.0))
    ld = bpy.data.lights.new("lamp", "POINT")
    ld.energy = 3.5
    ld.color = hexcol("#ffb860")[:3]
    ld.shadow_soft_size = 0.05
    lo = bpy.data.objects.new("lamp", ld)
    link(lo)
    lo.location = C
    bpy.context.scene.cycles.transparent_max_bounces = 8
    rim_rig((0, 0, 0), 1.0, rim=0.7, fill=1.0, top=0.5)
    render(path)


def jobs(P, T):
    import sprites_orbs as O
    import sprites_flora as F
    import sprites_rock as RK
    return {
        "thornwheel": lambda: build_thornwheel(P("thornwheel.png")),
        "boulder": lambda: build_boulder(P("boulder.png")),
        "crate": lambda: build_crate(P("crate.png")),
        "log": lambda: build_log(P("log.png")),
        "stone": lambda: build_stone(P("stone.png")),
        "flytrap": lambda: (build_flytrap(P("flytrap_open.png")), build_flytrap(P("flytrap_shut.png"), True)),
        "gate": lambda: build_gate(P("gate.png")),
        "lantern": lambda: build_lantern(P("lantern.png")),
        "orbs": lambda: O.build_all(P),
        "grass": lambda: F.build_grass(P("grass_strip.png")),
        "trees": lambda: F.build_trees(P),
        "fern": lambda: F.build_fern(P("decor_fern.png")),
        "mushroom": lambda: F.build_mushrooms(P("decor_mushroom.png")),
        "vine": lambda: F.build_vine(P("decor_vine.png")),
        "rock": lambda: RK.build_rock(T("rock.png")),
    }
