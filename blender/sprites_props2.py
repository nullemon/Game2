"""Second pass: gate v2, log v2, vent, foreground occluders (flytrap/rock tweaks live in their modules)."""
import math
import random

import bpy
import bmesh
from mathutils import Vector, Matrix, noise

from sprites_lib import *  # noqa
from sprites_props import leaves_on_path, bevel  # noqa


def merge_into(bm_dst, bm_src, M=None):
    me = bpy.data.meshes.new("t")
    if M is not None:
        for v in bm_src.verts:
            v.co = M @ v.co
    bm_src.to_mesh(me)
    bm_src.free()
    bm_dst.from_mesh(me)
    bpy.data.meshes.remove(me)


def chisel(verts, rnd, centre, n_planes=6, depth=(0.75, 0.95), scale=1.0):
    """Flatten a blob against random planes -> broken, fractured facets."""
    for _ in range(n_planes):
        n = Vector((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 1))).normalized()
        dmax = max((v.co - centre).dot(n) for v in verts)
        dpl = dmax * rnd.uniform(*depth)
        for v in verts:
            dd = (v.co - centre).dot(n)
            if dd > dpl:
                v.co -= n * (dd - dpl) * 0.95


# ======================================================================== gate v2
def build_gate2(path):
    scene(384, 512, samples=96)
    rnd = random.Random(43)
    C = Vector((0, 0, 0.06))
    Ri, Ro = 1.22, 1.66
    stone = mat_stone("gst", "#101012", "#2c2c33", "#1c2a12", 1.0, 1.7, 0.9, lichen=0.4)
    bm = bmesh.new()
    off = Vector((2.3, 5.1, 1.7))
    # irregular voussoirs: varied spans, thickness, depth, each a noisy chiselled wedge
    spans, a = [], -math.pi / 2 + 0.12
    while a < 1.5 * math.pi - 0.25:
        w = rnd.uniform(0.3, 0.56)
        spans.append((a, a + w))
        a += w
    spans[-1] = (spans[-1][0], 1.5 * math.pi + 0.12)
    missing = {3}
    cracked = {1, 6, 9}
    for i, (a0, a1) in enumerate(spans):
        if i in missing:
            continue
        mid = (a0 + a1) / 2
        key = abs(mid - math.pi / 2) < (a1 - a0) / 2
        g = rnd.uniform(0.0, 0.004)
        a0, a1 = a0 + g, a1 - g
        ro = Ro + (0.16 if key else rnd.uniform(-0.07, 0.06))
        ri = Ri + (-0.05 if key else rnd.uniform(-0.04, 0.03))
        dep = 0.6 + (0.08 if key else rnd.uniform(-0.1, 0.06))
        parts = [(a0, a1)]
        if i in cracked:  # split into two pieces with a visible fissure
            m = a0 + (a1 - a0) * rnd.uniform(0.4, 0.6)
            parts = [(a0, m - 0.008), (m + 0.008, a1)]
        for (b0, b1) in parts:
            sub = bmesh.new()
            seg = 10
            rows = []
            for s_ in range(seg + 1):
                aa = b0 + (b1 - b0) * s_ / seg
                row = []
                for (r, y) in ((ri, -dep / 2), (ri, dep / 2), (ro, dep / 2), (ro, -dep / 2)):
                    row.append(sub.verts.new(Vector((math.cos(aa) * r, y, math.sin(aa) * r))))
                rows.append(row)
            for s_ in range(seg):
                for k in range(4):
                    A, B = rows[s_], rows[s_ + 1]
                    sub.faces.new((A[k], A[(k + 1) % 4], B[(k + 1) % 4], B[k]))
            sub.faces.new(list(reversed(rows[0])))
            sub.faces.new(rows[-1])
            bmesh.ops.subdivide_edges(sub, edges=sub.edges[:], cuts=4, use_grid_fill=True)
            cen = Vector((math.cos((b0 + b1) / 2) * (ri + ro) / 2, 0, math.sin((b0 + b1) / 2) * (ri + ro) / 2))
            # broken corners
            chisel(list(sub.verts), rnd, cen, n_planes=5, depth=(0.82, 0.97))
            for v in sub.verts:
                d = v.co - cen
                f = noise.fractal(v.co * 2.6 + off * (i + 1), 0.55, 2.0, 4)
                v.co += d.normalized() * f * 0.05
                v.co += Vector((noise.noise(v.co * 7 + off), noise.noise(v.co * 7 - off), noise.noise(v.co * 7 + off * 2))) * 0.012
            jr = Matrix.Rotation(rnd.uniform(-0.04, 0.04), 4, "Y")
            jt = Matrix.Translation(Vector((math.cos(mid), 0, math.sin(mid))) * rnd.uniform(-0.04, 0.03)
                                    + Vector((0, rnd.uniform(-0.08, 0.06), 0)))
            merge_into(bm, sub, Matrix.Translation(C) @ jt @ Matrix.Translation(cen) @ jr @ Matrix.Translation(-cen))
    bm.normal_update()
    ring_samp = surface_samples(bm, 1400, rnd, weight=lambda f: max(0.0, f.normal.z - 0.35) * (0.25 + max(0, noise.noise(f.calc_center_median() * 1.3))))
    go = obj("ring", bm, stone)
    subsurf(go, 1)
    # earthen mound + rubble
    mb = bmesh.new()
    blob(mb, (0, 0.1, -2.5), 1.0, 3, squash=(1.48, 0.8, 1.2), subdiv=5, rough=0.14, freq=1.8)
    for x, z, r in ((-1.35, -2.25, 0.3), (1.38, -2.3, 0.28), (-0.7, -2.38, 0.18), (0.85, -2.05, 0.2), (0.25, -2.42, 0.14)):
        vs = blob(mb, (x, -0.3, z), r, int(x * 10 + 50), squash=(1.2, 0.9, 0.8), subdiv=3, rough=0.2)
        chisel(vs, rnd, Vector((x, -0.3, z)), 4, (0.7, 0.9))
    for v in mb.verts:
        if abs(v.co.x) > 1.7:
            v.co.x = math.copysign(1.7 + (abs(v.co.x) - 1.7) * 0.2, v.co.x)
    mb.normal_update()
    samp = surface_samples(mb, 3200, rnd, weight=lambda f: max(0.0, f.normal.z - 0.15)) + ring_samp
    obj("mound", mb, mat_stone("mnd", "#080706", "#1c1814", "#1c2a12", 1.0, 1.8, 0.5))
    # keystone glyph (faint)
    rb = bmesh.new()
    kc = C + Vector((0, -0.38, Ro - 0.1))
    pts = [kc + Vector((0.065 * math.cos(t), 0, 0.065 * math.sin(t))) for t in [k * 2 * math.pi / 32 for k in range(33)]]
    tube(rb, pts, [0.008] * 33, ring=5, cap=False)
    bmesh.ops.create_icosphere(rb, subdivisions=2, radius=0.016, matrix=Matrix.Translation(kc))
    obj("runes", rb, mat_emit("grune", "#bfe8d4", 0.18))
    # roots gripping the ring: helices that wrap around the ring cross-section (front & back)
    wood = mat_bark("groot", "#0a0806", "#241b13", "#1d2a12", 0.8, 4)
    wb, lb = bmesh.new(), bmesh.new()
    rmid, rc = (Ri + Ro) / 2, 0.36
    rootpaths = []
    for a_start, a_len, turns, thick, ph in ((math.pi + 0.15, 1.5, 3.0, 0.075, 0.0), (-0.1, 1.25, 2.5, 0.06, 1.5),
                                             (1.25, 0.6, 1.5, 0.04, 0.7), (math.pi * 1.35, 0.5, 1.2, 0.045, 2.0)):
        pts, rr = [], []
        steps = 90
        for s_ in range(steps + 1):
            t = s_ / steps
            a = a_start + a_len * t
            phi = ph + turns * 2 * math.pi * t
            rd = Vector((math.cos(a), 0, math.sin(a)))
            p = C + rd * (rmid + (rc * 0.72 + 0.02 * math.sin(t * 17)) * math.cos(phi)) \
                + Vector((0, -(rc * 0.95) * math.sin(phi), 0))
            pts.append(p)
            rr.append(thick * (1 - 0.75 * t) + 0.01)
        # the root comes up out of the mound to its start
        start = pts[0]
        lead = bezier(Vector((start.x * 1.05, -0.3, -1.95)), Vector((start.x * 1.1, -0.35, -1.5)),
                      start + Vector((0, 0, -0.35)), start, 12)
        tube(wb, pts, rr, ring=7, bark=0.2, bark_f=12, seed=a_start)
        rootpaths.append(pts)
    # thin rootlets spreading over the mound
    for k in range(10):
        x = rnd.uniform(-1.3, 1.3)
        b = Vector((x, -0.55, -1.75 + rnd.uniform(-0.1, 0.1)))
        d = Vector((rnd.uniform(-0.6, 0.6), -0.1, -1)).normalized()
        pts = bezier(b, b + d * 0.2, b + d * 0.4 + Vector((rnd.uniform(-0.2, 0.2), 0, 0)), b + d * 0.65, 10)
        tube(wb, pts, [0.03 * (1 - i / 11) + 0.006 for i in range(11)], ring=6, bark=0.2)
    obj("roots", wb, wood)
    for pts in rootpaths:
        leaves_on_path(lb, rnd, pts[::2], every=0.11, size=0.08, droop=0.6)
    # hanging vines with leaves (outside of the ring + a few short ones on the inner lip)
    vines = bmesh.new()
    for k in range(9):
        a = rnd.uniform(0.25, 2.9)
        inner = k % 3 == 0
        r = (Ri + 0.02) if inner else rnd.uniform(Ro - 0.05, Ro + 0.05)
        p = C + Vector((math.cos(a) * r, -0.33, math.sin(a) * r))
        ln = rnd.uniform(0.15, 0.3) if inner else rnd.uniform(0.4, 1.1) * max(0.3, math.sin(a))
        pts = [p + Vector((0.04 * math.sin(j * 0.8 + k), 0, -ln * j / 12)) for j in range(13)]
        tube(vines, pts, [0.012 * (1 - j / 14) + 0.003 for j in range(13)], ring=5)
        leaves_on_path(lb, rnd, pts, every=0.07, size=0.07, droop=0.9)
    obj("vines", vines, mat_bark("vn", "#060504", "#141010", "#1a2410", 0.3, 8))
    strands = []
    for i in range(70):
        a = rnd.uniform(0.3, 2.85)
        r = rnd.uniform(Ri + 0.05, Ro)
        p = C + Vector((math.cos(a) * r, rnd.uniform(-0.3, -0.1), math.sin(a) * r - 0.06))
        ln = rnd.uniform(0.1, 0.45) * (1 if math.sin(a) > 0.3 else 0.4) * (0.4 if r < Ri + 0.15 else 1)
        pts = [p + Vector((0.02 * math.sin(k * 1.3 + i), 0, -ln * k / 6)) for k in range(7)]
        strands.append((pts, [0.007 * (1 - k / 7) + 0.001 for k in range(7)]))
    hair("hang", strands, mat_moss_hair("hm", "#030402", "#1a2610", "#6a7a40", 0.3, sheen=0.25))
    hair("moss", moss_strands(samp, rnd, 0.065, 0.007, tuft=6, spread=0.016),
         mat_moss_hair("gm", "#030402", "#1d2a10", "#6a7a40", 0.3, sheen=0.25))
    obj("ivy", lb, mat_leaf("ivy", "#050803", "#3a4a20", 0.22))
    rim_rig(C, 2.0, rim=0.8, fill=1.0, top=0.6)
    render(path)


# ======================================================================== log v2
def mat_endgrain(name="endgrain"):
    mat = new_mat(name)
    nb = NB(mat)
    oc = coord(nb, "Object")
    sep = nb.n("ShaderNodeSeparateXYZ")
    nb.l(oc, sep.inputs[0])
    r = nb.math("SQRT", nb.math("ADD", nb.math("MULTIPLY", sep.outputs[1], sep.outputs[1]),
                                nb.math("MULTIPLY", sep.outputs[2], sep.outputs[2])))
    n1 = noise_tex(nb, 6, 4, 0.6, oc)
    rr = nb.math("ADD", r, nb.math("MULTIPLY", n1.outputs["Fac"], 0.04))
    rings = nb.math("POWER", nb.math("ABSOLUTE", nb.math("SINE", nb.math("MULTIPLY", rr, 70))), 3)
    col = nb.mix_rgb(rings, hexcol("#2c2014"), hexcol("#120c08"))
    # dark bark rim + rotten heart
    col = nb.mix_rgb(nb.math("GREATER_THAN", r, 0.4), col, hexcol("#0a0705"))
    col = nb.mix_rgb(nb.math("LESS_THAN", rr, 0.05), col, hexcol("#060403"))
    nb.finish(principled(nb, col, 0.85, 0.2, bump_node(nb, rings, 0.3, 0.005)))
    return mat


def bracket_fungus(bm, centre, w, d, t, tilt=0.0):
    """Half-disc shelf fungus with a rolled lip, attached at its flat back."""
    segs, rings = 18, 6
    grid = []
    for i in range(rings + 1):
        rr = i / rings
        row = []
        for k in range(segs + 1):
            a = math.pi * k / segs
            x = math.cos(a) * w * rr
            y = -math.sin(a) * d * rr
            z = t * (1 - rr ** 2) * 0.9 + (-0.25 * t * rr ** 6)
            row.append(bm.verts.new(centre + Matrix.Rotation(tilt, 3, "X") @ Vector((x, y, z))))
        grid.append(row)
    for i in range(rings):
        for k in range(segs):
            bm.faces.new((grid[i][k], grid[i][k + 1], grid[i + 1][k + 1], grid[i + 1][k]))
    # underside
    bot = []
    for k in range(segs + 1):
        a = math.pi * k / segs
        bot.append(bm.verts.new(centre + Matrix.Rotation(tilt, 3, "X") @ Vector((math.cos(a) * w * 0.95, -math.sin(a) * d * 0.95, -t * 0.35))))
    for k in range(segs):
        bm.faces.new((grid[-1][k + 1], grid[-1][k], bot[k], bot[k + 1]))
    c = bm.verts.new(centre + Vector((0, 0, -t * 0.3)))
    for k in range(segs):
        bm.faces.new((bot[k + 1], bot[k], c))


def mat_fungus():
    mat = new_mat("fungus")
    nb = NB(mat)
    oc = coord(nb, "Object")
    geo = nb.n("ShaderNodeNewGeometry")
    sep = nb.n("ShaderNodeSeparateXYZ")
    nb.l(geo.outputs["Normal"], sep.inputs[0])
    w = nb.n("ShaderNodeTexWave")
    w.wave_type = "RINGS"
    w.inputs["Scale"].default_value = 9
    w.inputs["Distortion"].default_value = 3
    nb.l(oc, w.inputs["Vector"])
    top = nb.mix_rgb(w.outputs["Fac"], hexcol("#0e0a08"), hexcol("#2a2018"))
    col = nb.mix_rgb(nb.math("LESS_THAN", sep.outputs[2], -0.2), top, hexcol("#3a3228"))
    nb.finish(principled(nb, col, 0.7, 0.3, sheen=0.4, sheen_col=hexcol("#fff0dc")))
    return mat


def build_log2(path):
    scene(768, 128, samples=80)
    rnd = random.Random(15)
    R0 = 0.455
    L = 7.25
    N, RING = 150, 56
    bm = bmesh.new()
    rings = []
    seedv = Vector((3.1, 7.7, 1.3))
    for i in range(N + 1):
        x = -L / 2 + L * i / N
        row = []
        for k in range(RING):
            a = 2 * math.pi * k / RING
            q = Vector((x * 0.35, math.cos(a) * 1.4, math.sin(a) * 1.4))
            fur = abs(math.sin(a * 13 + 2.4 * noise.noise(q + seedv)))
            plate = abs(math.sin(x * 3.1 + 3 * noise.noise(q * 2 + seedv)))
            disp = 0.035 * fur ** 0.35 - 0.02 + 0.008 * plate ** 0.3 + 0.012 * noise.noise(q * 6)
            r = R0 * (1 + 0.025 * math.sin(x * 0.9 + 1)) + disp
            row.append(bm.verts.new(Vector((x, math.cos(a) * r, math.sin(a) * r))))
        rings.append(row)
    for i in range(N):
        for k in range(RING):
            bm.faces.new((rings[i][k], rings[i][(k + 1) % RING], rings[i + 1][(k + 1) % RING], rings[i + 1][k]))
    # broken ends: jagged splinters (vertices pushed along X by a noisy amount), then an end-grain cap
    for end, sgn in ((rings[0], -1), (rings[-1], 1)):
        for k, v in enumerate(end):
            a = 2 * math.pi * k / RING
            spl = max(0.0, noise.noise(Vector((math.cos(a) * 3, math.sin(a) * 3, sgn * 5)))) * 0.25 \
                + 0.06 * abs(math.sin(a * 7 + sgn))
            v.co.x += sgn * (spl - 0.15)
        c = bm.verts.new(Vector((end[0].co.x * 0 + sgn * (L / 2 - 0.12), 0, 0)))
        for k in range(RING):
            f = bm.faces.new((end[k], end[(k + 1) % RING], c) if sgn > 0 else (end[(k + 1) % RING], end[k], c))
            f.material_index = 1
    # branch stubs
    for x, a in ((-1.9, 0.5), (1.0, -0.35)):
        b0 = Vector((x, -0.05, 0.3))
        d = Vector((math.sin(a), -0.35, 1)).normalized()
        tube(bm, [b0, b0 + d * 0.13, b0 + d * 0.2], [0.075, 0.06, 0.05], ring=8, bark=0.1)
    bm.normal_update()
    samp = surface_samples(bm, 3000, rnd, weight=lambda f: max(0.0, f.normal.z - 0.25) * (0.35 + 0.65 * max(0, noise.noise(f.calc_center_median() * 0.9))) if f.material_index == 0 else 0)
    drape = surface_samples(bm, 260, rnd, weight=lambda f: max(0.0, -f.normal.y - 0.5) * max(0.0, f.normal.z + 0.1) * (1 if f.material_index == 0 else 0))
    lo = obj("log", bm, [mat_bark("logbark", "#0c0907", "#2c2017", "#1d2a12", 1.0, 2.0, stretch=(0.25, 1, 1), bump=0.8),
                         mat_endgrain()])
    lo.rotation_euler = (0, 0, math.radians(-8))
    hair_objs = [hair("moss", moss_strands(samp, rnd, 0.045, 0.006, tuft=5, spread=0.014),
                      mat_moss_hair("lm", "#030402", "#1a2610", "#5a6a38", 0.28, sheen=0.25)),
                 hair("drape", moss_strands(drape, rnd, 0.06, 0.005, tuft=5, spread=0.012, droop=0.8),
                      mat_moss_hair("ld", "#030402", "#1a2610", "#5a6a38", 0.28, sheen=0.25))]
    for h in hair_objs:
        h.rotation_euler = (0, 0, math.radians(-8))
    # shelf fungi on the front flank
    fb = bmesh.new()
    for (x, z, w) in ((1.55, 0.12, 0.2), (1.78, -0.02, 0.15), (1.4, -0.12, 0.13), (-2.6, 0.05, 0.12), (-2.45, -0.07, 0.09)):
        y = -math.sqrt(max(0.0, (R0 + 0.01) ** 2 - z * z))
        bracket_fungus(fb, Vector((x, y + 0.02, z)), w, w * 0.75, w * 0.22, tilt=0.15)
    fo = obj("fungi", fb, mat_fungus())
    fo.rotation_euler = (0, 0, math.radians(-8))
    for sx in (-1, 1):
        area(Vector((sx * 3.0, 2.0, 0.6)), Vector((sx * 2.0, 0, 0)), 220, size=2.0, color=RIM_COL)
        area(Vector((sx * 0.5, 2.0, 0.6)), Vector((sx * 0.5, 0, 0)), 120, size=2.0, color=RIM_COL)
    area(Vector((0, 1.0, 2.5)), Vector((0, 0, 0)), 150, size=7.0, color=RIM_COL, shape="RECTANGLE", size_y=1.0)
    area(Vector((-1.5, -4, 2.8)), Vector((0, 0, 0)), 420, size=4, color=FILL_COL)
    render(path)


# ======================================================================== vent
def build_vent(path):
    scene(256, 128, samples=96, cz=0.64)
    rnd = random.Random(77)
    stone = mat_stone("vst", "#0f0f11", "#2a2a30", "#1c2a12", 1.0, 2.2, 0.8, lichen=0.3)
    bm, mb = bmesh.new(), bmesh.new()
    top = 0.92
    # crater rim: ring of chiselled stones around the mouth (mouth axis = +Z, later tilted toward the camera)
    n = 14
    for k in range(n):
        a = 2 * math.pi * k / n + rnd.uniform(-0.08, 0.08)
        rr = 0.46 + rnd.uniform(-0.02, 0.03)
        c = Vector((math.cos(a) * rr * 1.2, math.sin(a) * rr, top - 0.1 + rnd.uniform(-0.04, 0.03)))
        s_ = rnd.uniform(0.12, 0.16)
        vs = blob(bm, c, s_, k + 3, squash=(1.0, 0.9, 1.2), subdiv=3, rough=0.18)
        chisel(vs, rnd, c, 4, (0.65, 0.9))
        out = Vector((math.cos(a), math.sin(a), 0))
        for v in vs:
            v.co += out * (v.co.z - c.z) * 0.4
    # cone body of stacked rock + earth
    vs = blob(mb, (0, 0, 0.05), 1.0, 9, squash=(1.15, 0.75, 0.82), subdiv=5, rough=0.1, freq=2.0)
    for v in vs:
        d = math.hypot(v.co.x / 1.2, v.co.y)
        if d < 0.44 and v.co.z > 0.4:
            v.co.z = 0.4 - (0.44 - d) * 1.2
        if v.co.z > top - 0.12:
            v.co.z = top - 0.12 + (v.co.z - top + 0.12) * 0.2
    for x, z, r in ((-0.95, 0.15, 0.17), (0.98, 0.12, 0.15), (-0.62, 0.45, 0.15), (0.66, 0.42, 0.16), (-0.25, 0.25, 0.12)):
        vv = blob(mb, (x, -0.35, z), r, int(x * 9 + 20), squash=(1.2, 0.9, 0.85), subdiv=3, rough=0.2)
        chisel(vv, rnd, Vector((x, -0.35, z)), 4, (0.7, 0.9))
    T = Matrix.Rotation(math.radians(28), 4, "X")  # tilt mouth toward camera
    for b_ in (bm, mb):
        for v in b_.verts:
            v.co = T @ v.co
            if abs(v.co.x) > 1.2:
                v.co.x = math.copysign(1.2 + (abs(v.co.x) - 1.2) * 0.15, v.co.x)
        b_.normal_update()
    samp = surface_samples(mb, 1700, rnd, weight=lambda f: max(0.0, f.normal.z - 0.3) * (1 if math.hypot(f.calc_center_median().x, f.calc_center_median().y + 0.3) > 0.55 else 0)) \
        + surface_samples(bm, 500, rnd, weight=lambda f: max(0.0, f.normal.z - 0.45))
    obj("rim", bm, stone)
    obj("mound", mb, mat_stone("vmd", "#080706", "#1a1714", "#1c2a12", 1.0, 2.0, 0.5))
    hair("moss", moss_strands(samp, rnd, 0.05, 0.006, tuft=6, spread=0.014),
         mat_moss_hair("vm", "#030402", "#1d2a10", "#6a7a40", 0.3, sheen=0.25))
    # throat: dark funnel with a soft spore glow at the bottom
    gb = bmesh.new()
    bmesh.ops.create_circle(gb, cap_ends=True, segments=32, radius=0.25,
                            matrix=Matrix.Diagonal((1.2, 1.05, 1, 1)))
    gm = new_mat("throat")
    nb = NB(gm)
    oc = coord(nb, "Object")
    vl = nb.n("ShaderNodeVectorMath", operation="LENGTH")
    nb.l(oc, vl.inputs[0])
    nz = noise_tex(nb, 14, 3, 0.5, oc)
    f = nb.math("POWER", nb.math("SUBTRACT", 1.0, nb.math("DIVIDE", vl.outputs["Value"], 0.3), clamp=True), 1.8)
    f = nb.math("MULTIPLY", f, nb.math("ADD", nb.math("MULTIPLY", nz.outputs["Fac"], 0.8), 0.6))
    nb.finish(nb.emission(hexcol("#b0e0a0"), nb.math("MULTIPLY", f, 1.4)))
    tob = obj("throat", gb, gm)
    tob.matrix_world = T @ Matrix.Translation((0, 0.06, 0.74))
    mo = bmesh.new()
    for i in range(16):
        p = Vector((rnd.gauss(0, 0.12), -0.3, top + rnd.uniform(-0.15, 0.3)))
        bmesh.ops.create_icosphere(mo, subdivisions=1, radius=rnd.uniform(0.006, 0.014), matrix=Matrix.Translation(p))
    obj("motes", mo, mat_emit("vmote", "#d8f0b0", 1.2))
    ld = bpy.data.lights.new("vl", "POINT")
    ld.energy = 1.0
    ld.color = hexcol("#a8e0a0")[:3]
    ld.shadow_soft_size = 0.15
    lo = bpy.data.objects.new("vl", ld)
    link(lo)
    lo.location = T @ Vector((0, 0, 0.55))
    rim_rig((0, 0, 0.5), 0.9, rim=0.9, fill=1.0, top=0.6, spread=1.3)
    render(path)


# ======================================================================== occluders
def mat_occ(name):
    """Near-black foliage for foreground occluders: barely-there rim, no translucency glow."""
    mat = new_mat(name)
    nb = NB(mat)
    oc = coord(nb, "Object")
    n1 = noise_tex(nb, 8, 3, 0.5, oc)
    c = nb.ramp(n1.outputs["Fac"], [(0.3, hexcol("#020302")), (0.8, hexcol("#070905"))])
    d = principled(nb, c, 0.6, 0.2, sheen=0.25, sheen_col=hexcol("#fff0dc"))
    nb.finish(mix_shader(nb, 0.08, d, translucent(nb, hexcol("#2a3018"))))
    return mat


def big_leaf(bm, rnd, base, fwd, length, width, normal=None, curl=0.0, serr=0.0, droop=0.0, segs=14, rib=None):
    """Large leaf with a slightly irregular outline (serration) and a raised midrib tube."""
    fwd = Vector(fwd).normalized()
    nrm = (normal or Vector((0, -1, 0))).normalized()
    side = nrm.cross(fwd).normalized()
    seed = rnd.random() * 10
    prof = lambda t: (math.sin(math.pi * t ** 0.75) * (1 - 0.1 * t)) * (1 + serr * (abs(math.sin(t * 40 + seed)) - 0.5))  # noqa: E731
    pts = []
    for i in range(segs + 1):
        t = i / segs
        pts.append(Vector(base) + fwd * length * t + nrm * curl * length * t * t + Vector((0, 0, -droop * length * t * t)))
    prev = None
    for i, c in enumerate(pts):
        t = i / segs
        w = width * prof(t)
        sag = nrm * 0.15 * w
        if i == segs:
            tip = bm.verts.new(c)
            bm.faces.new((prev[0], prev[1], tip))
            bm.faces.new((prev[1], prev[2], tip))
        else:
            l, m, r = bm.verts.new(c - side * w + sag), bm.verts.new(c), bm.verts.new(c + side * w + sag)
            if prev:
                bm.faces.new((prev[0], prev[1], m, l))
                bm.faces.new((prev[1], prev[2], r, m))
            prev = (l, m, r)
    if rib is not None:
        tube(rib, pts[:-1], [width * 0.05 * (1 - i / segs) + 0.004 for i in range(segs)], ring=5)
    return pts


def branch(bm, pts_ctrl, r0, r1, n=30, bark=0.12, kink=0.0, seed=0.0):
    pts = bezier(*[Vector(p) for p in pts_ctrl], n)
    if kink:
        L = sum((pts[i + 1] - pts[i]).length for i in range(n))
        for i in range(1, n + 1):
            t = i / n
            q = pts[i]
            pts[i] = q + Vector((0, 0, 1)) * kink * L * (noise.noise(Vector((t * 4.0, seed, 0))) * 0.6
                                                         + 0.25 * noise.noise(Vector((t * 11.0, seed, 3))))
    tube(bm, pts, [r0 + (r1 - r0) * i / n for i in range(n + 1)], ring=8, bark=bark, bark_f=6)
    return pts


def occ_scene(W, H, anchor):
    cz = -H / 200.0 if anchor == "top" else H / 200.0
    s = scene(W, H, samples=48, cz=cz)
    s.render.filter_size = 0.9
    return s


def occ_lights(c, R):
    rim_rig(c, R, rim=0.35, fill=0.12, top=0.25, spread=1.2)


def leafy_twig(bm, rib, rnd, pts, n_leaves, size, droop=0.6, normal_jitter=0.3):
    for j in range(n_leaves):
        i = int((j + 0.5) / n_leaves * (len(pts) - 2)) + 1
        p = pts[i]
        t = (pts[i + 1] - pts[i - 1]).normalized()
        sd = 1 if j % 2 else -1
        perp = Vector((-t.z, 0, t.x)) * sd
        f = (perp * 0.8 + t * 0.5 + Vector((0, 0, -droop))).normalized()
        nrm = Vector((rnd.gauss(0, normal_jitter), -1, rnd.gauss(0, normal_jitter)))
        tube(bm, [p, p + f * size * 0.15], [0.012, 0.008], ring=5)
        big_leaf(bm, rnd, p + f * size * 0.15, f, size * rnd.uniform(0.8, 1.15), size * 0.26, normal=nrm,
                 curl=rnd.uniform(-0.15, 0.15), serr=0.08, droop=0.1, rib=rib)


def build_occluder(kind, path):
    rnd = random.Random(500 + ord(kind))
    wood, leaf, rib = bmesh.new(), bmesh.new(), bmesh.new()
    if kind == "a":  # hanging leafy branch, 900x500, top anchored
        W, H, anchor = 900, 500, "top"
        main = branch(wood, [(-3.9, 0, 0.6), (-2.6, 0, -0.6), (1.0, 0, -2.0), (3.9, 0, -2.1)], 0.16, 0.03, n=40, kink=0.03, seed=1.0)
        leafy_twig(wood, rib, rnd, main[6:], 14, 0.72)
        for i0, ln, sd in ((9, 1.3, -1), (16, 1.0, 1), (23, 1.5, -1), (30, 0.9, 1), (35, 0.7, -1)):
            p = main[i0]
            sub = branch(wood, [p, p + Vector((0.3, 0, -0.4 * ln)), p + Vector((0.6 * sd + 0.4, 0, -0.9 * ln)),
                                p + Vector((0.8 * sd + 0.6, 0, -1.4 * ln))], 0.05, 0.012, n=16)
            leafy_twig(wood, rib, rnd, sub, 9, 0.58, droop=0.9)
        centre = Vector((0, 0, -2.5))
    elif kind == "b":  # one big fern frond, 700x600, bottom anchored
        W, H, anchor = 700, 600, "bottom"
        pts = bezier(Vector((-2.6, 0, -0.2)), Vector((-2.0, 0, 3.4)), Vector((1.4, 0, 6.2)), Vector((3.2, 0, 3.4)), 60)
        tube(wood, pts, [0.06 * (1 - i / 61) + 0.008 for i in range(61)], ring=7)
        for i in range(4, 60, 2):
            p = pts[i]
            t = (pts[i + 1] - pts[i - 1]).normalized()
            n = Vector((-t.z, 0, t.x))
            Lp = 1.25 * math.sin(math.pi * (i - 2) / 60) ** 0.8 + 0.08
            for sd in (-1, 1):
                f = (n * sd + t * 0.55 + Vector((0, 0, -0.25))).normalized()
                q = bezier(p, p + f * Lp * 0.4, p + f * Lp * 0.75 + Vector((0, 0, -0.08 * Lp)), p + f * Lp + Vector((0, 0, -0.2 * Lp)), 8)
                tube(wood, q, [0.012 * (1 - k / 9) + 0.003 for k in range(9)], ring=4)
                # pinnules along each pinna
                for k in range(1, 8, 2):
                    qa = q[k]
                    tt = (q[k + 1] - q[k - 1]).normalized()
                    nn = Vector((-tt.z, 0, tt.x))
                    pl = Lp * 0.2 * (1 - k / 9) + 0.03
                    for s2 in (-1, 1):
                        ff = (nn * s2 + tt * 0.6).normalized()
                        leaf_shape(leaf, qa, ff, Vector((-ff.z, 0, ff.x)), pl, pl * 0.32, normal=Vector((0, -1, 0)), segs=3)
        centre = Vector((0, 0, 3.0))
    elif kind == "c":  # tangle of hanging roots, 600x700, top anchored
        W, H, anchor = 600, 700, "top"
        for k in range(26):
            x0 = rnd.uniform(-2.4, 2.4)
            ln = rnd.uniform(2.5, 6.6)
            r0 = rnd.uniform(0.03, 0.11)
            pts = []
            ph = rnd.uniform(0, 6)
            sway = rnd.uniform(0.1, 0.45)
            fq = rnd.uniform(3, 6)
            drift = rnd.random() * 0.4 * (1 if x0 < 0 else -1)
            for i in range(41):
                t = i / 40
                x = x0 + sway * math.sin(t * fq + ph) * t + drift * t * t
                pts.append(Vector((max(-2.8, min(2.8, x)), rnd.uniform(-0.2, 0.2) * 0 + 0.3 * math.sin(t * 5 + ph), 0.3 - ln * t)))
            rr = [r0 * (1 - 0.85 * i / 40) + 0.006 for i in range(41)]
            tube(wood, pts, rr, ring=7, bark=0.2, bark_f=9, seed=k)
            if rnd.random() < 0.6:  # curling tip / side rootlet
                j = rnd.randint(15, 35)
                p = pts[j]
                sd = rnd.choice((-1, 1))
                q = [p + Vector((sd * 0.25 * math.sin(a), 0, -0.35 * a)) for a in [m / 10 * 1.6 for m in range(11)]]
                tube(wood, q, [rr[j] * 0.5 * (1 - m / 11) + 0.004 for m in range(11)], ring=5)
        # a few hairy tufts / moss clumps on the roots
        for k in range(10):
            x = rnd.uniform(-2.2, 2.2)
            z = rnd.uniform(-5, -0.5)
            for m in range(12):
                f = Vector((rnd.gauss(0, 1), 0, -abs(rnd.gauss(0, 1)) - 0.5)).normalized()
                leaf_shape(leaf, Vector((x, 0, z)), f, Vector((-f.z, 0, f.x)), rnd.uniform(0.08, 0.2), 0.02, normal=Vector((0, -1, 0)), segs=3)
        centre = Vector((0, 0, -3.5))
    elif kind == "d":  # cluster of broad leaves, 800x600, bottom anchored
        W, H, anchor = 800, 600, "bottom"
        # fan of broad pointed leaves on long petioles (taro / hosta-like)
        specs = [(-54, 3.0, 1.1), (-36, 4.2, 1.35), (-16, 4.9, 1.5), (5, 5.2, 1.55), (25, 4.7, 1.45),
                 (44, 3.9, 1.3), (60, 2.9, 1.05), (-28, 2.5, 0.95), (14, 2.9, 1.0)]
        for ang, h, size in specs:
            ar = math.radians(ang)
            base = Vector((rnd.uniform(-0.25, 0.25), 0, -0.2))
            d = Vector((math.sin(ar * 0.55), 0, math.cos(ar * 0.55)))
            tipp = base + Vector((math.sin(ar) * h * 0.55, 0, math.cos(ar) * h * 0.62))
            pet = bezier(base, base + d * h * 0.3, tipp - Vector((math.sin(ar), 0, math.cos(ar))) * 0.4, tipp, 16)
            tube(wood, pet, [0.06 * (1 - i / 17) + 0.022 for i in range(17)], ring=7)
            f = Vector((math.sin(ar * 1.3), 0, math.cos(ar * 1.3) * 0.6 - 0.2)).normalized()
            big_leaf(leaf, rnd, tipp, f, size * 1.75, size * 0.62, normal=Vector((rnd.gauss(0, 0.2), -1, rnd.gauss(0, 0.15))),
                     curl=0.05, serr=0.0, droop=0.22, segs=18, rib=rib)
        centre = Vector((0, 0, 3.0))
    else:  # thin twig with a few leaves, 900x400, top anchored
        W, H, anchor = 900, 400, "top"
        main = branch(wood, [(3.6, 0, 0.6), (2.4, 0, -0.6), (-0.6, 0, -1.8), (-4.0, 0, -1.7)], 0.05, 0.01, n=40, bark=0.15, kink=0.04, seed=4.0)
        for i0, sd in ((10, 1), (18, -1), (27, 1)):
            p = main[i0]
            sub = branch(wood, [p, p + Vector((-0.3, 0, -0.25 * sd)), p + Vector((-0.6, 0, -0.5 * sd - 0.2)),
                                p + Vector((-0.9, 0, -0.55 * sd - 0.5))], 0.018, 0.006, n=12, bark=0.1)
            leafy_twig(wood, rib, rnd, sub, 3, 0.55, droop=0.7)
        leafy_twig(wood, rib, rnd, main[22:], 4, 0.6, droop=0.8)
        centre = Vector((0, 0, -1.4))
    occ_scene(W, H, anchor)
    m = mat_occ("occ" + kind)
    obj("wood", wood, m)
    obj("leaf", leaf, m)
    obj("rib", rib, m)
    occ_lights(centre, max(W, H) / 200.0)
    render(path)


def build_occluders(P):
    for k in "abcde":
        build_occluder(k, P(f"occluder_{k}.png"))
