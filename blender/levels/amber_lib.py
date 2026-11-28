"""amber_lib -- modelling / shading toolkit for Amber Hollow (level 1).

Self-contained helpers used by blender/levels/amber.py:
  * scene / camera / sun / world / volume set-up (Cycles CPU, AgX)
  * fast mesh buffers (from_pydata) with parallel-transport tube sweeps
  * hero generators: karst spires, a colossal root-buttressed tree, broadleaf
    trees with leaf-clump crowns, ivy + hanging vines, ferns, grass, rocks,
    ruined stone architecture (arches, pillars, stairs)
  * PBR materials: bark with moss on up-facing surfaces, rock, leaves with
    translucency and per-leaf colour variation, moss, stone, water ribbon
  * whole-scene periodic wrap (linked duplicates at +-W) for seamless strips
"""
import math
import os
import random
import sys

import bpy
from mathutils import Vector, Matrix, noise

BL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BL not in sys.path:
    sys.path.insert(0, BL)
from common import NB, hexcol  # noqa: E402

UP = Vector((0, 0, 1))
H = 10.8  # frame height in Blender units (100 px / unit)


# ====================================================================== scene
def new_scene(w_px, h_px, samples=32, transparent=True, pct=100, look="AgX - Medium High Contrast"):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    s.cycles.device = "CPU"
    s.cycles.samples = samples
    s.cycles.use_adaptive_sampling = True
    s.cycles.adaptive_threshold = 0.02
    s.cycles.use_denoising = True
    s.cycles.denoiser = "OPENIMAGEDENOISE"
    s.cycles.max_bounces = 4
    s.cycles.diffuse_bounces = 2
    s.cycles.glossy_bounces = 1
    s.cycles.transmission_bounces = 2
    s.cycles.transparent_max_bounces = 8
    s.cycles.volume_bounces = 0
    s.cycles.volume_step_rate = 1.0
    s.cycles.volume_max_steps = 256
    s.cycles.caustics_reflective = False
    s.cycles.caustics_refractive = False
    s.cycles.sample_clamp_indirect = 4.0
    s.render.resolution_x = w_px
    s.render.resolution_y = h_px
    s.render.resolution_percentage = pct
    s.render.film_transparent = transparent
    s.render.image_settings.file_format = "PNG"
    s.render.image_settings.color_mode = "RGBA" if transparent else "RGB"
    s.render.image_settings.color_depth = "16"
    s.view_settings.view_transform = "AgX"
    s.view_settings.look = look
    world = bpy.data.worlds.new("World")
    s.world = world
    return s


def set_world(color, strength=0.4, top=None, bottom=None):
    """Ambient sky light. Optional vertical gradient (top/bottom colours) for
    cool-from-above / warm-bounce-from-below fill."""
    w = bpy.context.scene.world
    w.use_nodes = True
    nb = NB(w) if False else None
    nt = w.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs[1].default_value = strength
    if top is None:
        bg.inputs[0].default_value = color
    else:
        tc = nt.nodes.new("ShaderNodeTexCoord")
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(tc.outputs["Generated"], sep.inputs[0])
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].position = 0.35
        ramp.color_ramp.elements[0].color = bottom
        ramp.color_ramp.elements[1].position = 0.65
        ramp.color_ramp.elements[1].color = top
        nt.links.new(sep.outputs[2], ramp.inputs[0])
        nt.links.new(ramp.outputs[0], bg.inputs[0])
    nt.links.new(bg.outputs[0], out.inputs[0])


def strip_camera(W, tilt_deg=0.0, zc=H / 2, dist=80.0, ortho_w=None):
    cd = bpy.data.cameras.new("Cam")
    cd.type = "ORTHO"
    cd.ortho_scale = ortho_w or W
    cd.clip_start = 0.1
    cd.clip_end = 400
    cam = bpy.data.objects.new("Cam", cd)
    bpy.context.scene.collection.objects.link(cam)
    t = math.radians(tilt_deg)
    # look along +Y, pitched down by tilt; keep frame centre at (W/2, 0, zc)
    cam.rotation_euler = (math.radians(90) - t, 0, 0)
    cam.location = (W / 2, -dist * math.cos(t), zc + dist * math.sin(t))
    bpy.context.scene.camera = cam
    return cam


def sun(direction, energy=4.0, color=(1, 0.85, 0.6, 1), angle_deg=1.5, name="Sun"):
    """direction = vector the light travels along."""
    ld = bpy.data.lights.new(name, "SUN")
    ld.energy = energy
    ld.color = color[:3]
    ld.angle = math.radians(angle_deg)
    ob = bpy.data.objects.new(name, ld)
    bpy.context.scene.collection.objects.link(ob)
    d = Vector(direction).normalized()
    ob.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    return ob


def link(ob, coll=None):
    (coll or bpy.context.scene.collection).objects.link(ob)
    return ob


# ====================================================================== mesh buffers
class Buf:
    """Vertex/face accumulator -> one mesh object via from_pydata (fast)."""

    def __init__(self):
        self.v = []
        self.f = []

    def add(self, co):
        self.v.append((co[0], co[1], co[2]))
        return len(self.v) - 1

    def face(self, idx):
        self.f.append(idx)

    def __len__(self):
        return len(self.f)

    def obj(self, name, mat=None, smooth=True, coll=None):
        me = bpy.data.meshes.new(name)
        me.from_pydata(self.v, [], self.f)
        me.validate(clean_customdata=False)
        if smooth:
            me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        if mat is not None:
            me.materials.append(mat)
        ob = bpy.data.objects.new(name, me)
        return link(ob, coll)


def _perp(t):
    a = Vector((0, 1, 0)) if abs(t.y) < 0.9 else Vector((1, 0, 0))
    n = t.cross(a)
    n.normalize()
    return n


def sweep(buf, pts, radius_fn, ring=8, cap=True, cap_base=False):
    """Generic loft along polyline `pts` with parallel-transport frames.
    radius_fn(i, t, ang, p) -> radius (allows lobes / bark displacement)."""
    if len(pts) < 2:
        return
    n = len(pts)
    tan = (pts[1] - pts[0]).normalized()
    nrm = _perp(tan)
    rings = []
    for i, p in enumerate(pts):
        if i > 0:
            nt = (pts[min(i + 1, n - 1)] - pts[i - 1]).normalized()
            axis = tan.cross(nt)
            if axis.length > 1e-6:
                nrm = Matrix.Rotation(tan.angle(nt), 3, axis.normalized()) @ nrm
            tan = nt
        bi = tan.cross(nrm)
        t = i / (n - 1)
        rr = []
        for k in range(ring):
            a = 2 * math.pi * k / ring
            d = nrm * math.cos(a) + bi * math.sin(a)
            rr.append(buf.add(p + d * radius_fn(i, t, a, p)))
        rings.append(rr)
    for i in range(n - 1):
        a, b = rings[i], rings[i + 1]
        for k in range(ring):
            k1 = (k + 1) % ring
            buf.face((a[k], a[k1], b[k1], b[k]))
    if cap:
        tip = buf.add(pts[-1] + tan * radius_fn(n - 1, 1.0, 0, pts[-1]) * 0.6)
        last = rings[-1]
        for k in range(ring):
            buf.face((last[k], last[(k + 1) % ring], tip))
    if cap_base:
        c = buf.add(pts[0])
        f = rings[0]
        for k in range(ring):
            buf.face((f[(k + 1) % ring], f[k], c))


def tube(buf, pts, radii, ring=8, bark=0.1, seed=0.0, cap=True):
    sd = Vector((seed * 7.1, seed * 3.3, 0))

    def rf(i, t, a, p):
        b = 1.0 + bark * noise.noise(p * 5.0 + sd) + bark * 0.5 * math.sin(a * 3 + p.z * 1.7 + seed)
        return radii[i] * b

    sweep(buf, pts, rf, ring=ring, cap=cap)


def smoothstep(e0, e1, x):
    t = max(0.0, min(1.0, (x - e0) / (e1 - e0)))
    return t * t * (3 - 2 * t)


# ====================================================================== periodic profile
def periodic_fn(W, terms, seed):
    rnd = random.Random(seed)
    comps = [(k, a, rnd.uniform(0, 2 * math.pi)) for k, a in terms]

    def f(x):
        return sum(a * math.sin(2 * math.pi * k * x / W + ph) for k, a, ph in comps)
    return f


def ground_slab(buf, W, f_top, y0, y1, z_base=-2.0, dx=0.08, rows=6, yfn=None, x0=None, x1=None):
    """Heightfield slab z = f_top(x, y) over x in [x0, x1], y in [y0, y1]."""
    x0 = 0.0 if x0 is None else x0
    x1 = W if x1 is None else x1
    nx = int((x1 - x0) / dx)
    grid = []
    for j in range(rows + 1):
        y = y0 + (y1 - y0) * j / rows
        row = []
        for i in range(nx + 1):
            x = x0 + (x1 - x0) * i / nx
            row.append(buf.add((x, y, f_top(x, y))))
        grid.append(row)
    for j in range(rows):
        for i in range(nx):
            buf.face((grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]))
    # front skirt down to z_base
    bot = [buf.add((x0 + (x1 - x0) * i / nx, y0, z_base)) for i in range(nx + 1)]
    for i in range(nx):
        buf.face((bot[i], bot[i + 1], grid[0][i + 1], grid[0][i]))


# ====================================================================== leaves
def leaf(buf, pos, nrm, up, size, aspect=0.42, fold=0.15, fine=False):
    """Kite (or 6-vert oval when fine) leaf card, slightly folded on midrib."""
    side = nrm.cross(up)
    if side.length < 1e-5:
        side = Vector((1, 0, 0))
    side.normalize()
    fwd = side.cross(nrm).normalized()
    w = size * aspect
    if fine:
        pts = [(0, 0, 0), (0.55, 0.3, -fold), (0.5, 0.65, -fold), (0, 1.0, 0), (-0.5, 0.65, -fold), (-0.55, 0.3, -fold)]
        idx = [buf.add(pos + side * (sx * w) + fwd * (sy * size) + nrm * (sz * w)) for sx, sy, sz in pts]
        buf.face((idx[0], idx[1], idx[2], idx[3]))
        buf.face((idx[0], idx[3], idx[4], idx[5]))
    else:
        a = buf.add(pos)
        b = buf.add(pos + side * w + fwd * (size * 0.42) - nrm * (w * fold))
        c = buf.add(pos + fwd * size)
        d = buf.add(pos - side * w + fwd * (size * 0.42) - nrm * (w * fold))
        buf.face((a, b, c, d))


def rand_unit(rnd):
    return Vector((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 1))).normalized()


def clump(buf, rnd, center, rx, rz, n, size, ry=None, flat_bottom=0.45, droop=0.55, fine=False,
          shell=0.22, aspect=0.42, core=False):
    """Leaf clump: leaves fill a domed ellipsoid, biased to its shell, cards point
    outward and droop -> reads as a mass with a leafy silhouette edge."""
    ry = ry or rx * 0.8
    if core:
        blob(buf, rnd, center - Vector((0, 0, rz * 0.12)), 1.0, sub=2, rough=0.25, freq=1.8,
             scale=(rx * 0.72, ry * 0.72, rz * 0.66))
    off = Vector((rnd.uniform(0, 99), rnd.uniform(0, 99), rnd.uniform(0, 99)))
    for _ in range(n):
        d = rand_unit(rnd)
        if d.z < 0:
            d.z *= flat_bottom
        lump = 1.0 + 0.32 * noise.fractal(d * 1.6 + off, 0.6, 2.0, 3)
        r = rnd.random() ** shell * lump
        if rnd.random() < 0.06:
            r = rnd.uniform(1.05, 1.3) * lump   # stray sprigs break the outline
        p = center + Vector((d.x * rx * r, d.y * ry * r, d.z * rz * r))
        out = Vector((d.x, d.y, d.z)).normalized()
        nr = (out + rand_unit(rnd) * 0.9).normalized()
        up = (out * 0.6 + Vector((0, 0, -droop)) + rand_unit(rnd) * 0.4).normalized()
        if abs(nr.dot(up)) > 0.98:
            up = Vector((0, 0, -1))
        leaf(buf, p, nr, up, size * rnd.uniform(0.7, 1.25), aspect=aspect, fine=fine)


# ====================================================================== branching
def grow(rnd, start, direction, length, radius, depth, P, out_b, out_tips, level=0):
    seg = max(3, int(length / P["seg"]))
    pts = [start.copy()]
    radii = [radius]
    d = direction.normalized()
    p = start.copy()
    for i in range(seg):
        j = Vector((rnd.gauss(0, 1), rnd.gauss(0, 0.5), rnd.gauss(0, 1))) * P["wiggle"]
        d = (d + j + UP * P["photo"] - UP * P["droop"] * (level / max(1, P["depth"]))).normalized()
        p = p + d * (length / seg)
        pts.append(p.copy())
        radii.append(radius * (1 - (i + 1) / seg * (1 - P["taper"])))
    out_b.append((pts, radii, level))
    if depth <= 0 or radius < P["min_r"]:
        out_tips.append((p, d, radius, level))
        return
    nc = rnd.randint(*P["children"])
    for c in range(nc):
        t = rnd.uniform(P["child_from"], 0.95) if c < nc - 1 else 1.0
        idx = min(len(pts) - 1, max(1, int(t * seg)))
        side = 1 if (c + rnd.randint(0, 1)) % 2 == 0 else -1
        ang = side * rnd.uniform(*P["spread"])
        rot = Matrix.Rotation(ang, 3, Vector((0, 1, 0))) @ Matrix.Rotation(rnd.uniform(-0.6, 0.6), 3, Vector((1, 0, 0)))
        nd = rot @ d
        grow(rnd, pts[idx], nd, length * rnd.uniform(*P["len_ratio"]), radii[idx] * P["r_ratio"],
             depth - 1, P, out_b, out_tips, level + 1)
    if rnd.random() < 0.5:
        out_tips.append((p, d, radius, level))


OAK = dict(seg=0.25, wiggle=0.14, photo=0.05, droop=0.08, taper=0.6, depth=3, min_r=0.02,
           children=(2, 3), child_from=0.45, spread=(0.35, 0.85), len_ratio=(0.55, 0.78), r_ratio=0.62)


def broadleaf(wood, leaves, rnd, base, height, lean=0.0, spread=1.0, leaf_n=1.0, leaf_size=0.1,
              crown_w=0.55, P=None, trunk_frac=0.45, roots=True, ring=10, clumpiness=1.0, fine=False,
              bark=0.12, core=False, clump_r=(0.09, 0.15)):
    """Mature broadleaf tree: lofted trunk with root flare, branch system,
    and leaf clumps at branch tips (clumps sized so crown is varied/lumpy)."""
    P = dict(OAK, **(P or {}))
    branches, tips = [], []
    tr = height * 0.035
    d = Vector((math.sin(lean), 0, math.cos(lean)))
    grow(rnd, base - Vector((0, 0, 0.4)), d, height * trunk_frac + 0.4, tr, P["depth"],
         dict(P, spread=(0.3 * spread, 0.8 * spread)), branches, tips)
    for pts, rr, lv in branches:
        if lv == 0:
            # root flare on the trunk base
            def rf(i, t, a, p, rr=rr):
                fl = 1 + 1.4 * max(0.0, 1 - t * 4.0) ** 2 * (0.6 + 0.4 * math.cos(a * 5 + 1.3))
                return rr[i] * fl * (1 + bark * noise.noise(p * 4))
            sweep(wood, pts, rf, ring=ring + 4, cap=True)
        else:
            tube(wood, pts, rr, ring=max(5, ring - 2 * lv), bark=bark, seed=rnd.random() * 10)
    if roots:
        for i in range(rnd.randint(3, 5)):
            a = rnd.uniform(0, 2 * math.pi)
            dd = Vector((math.cos(a), math.sin(a) * 0.7, -0.25)).normalized()
            p = base + Vector((0, 0, tr * 0.8))
            pts, rr = [], []
            L = tr * rnd.uniform(5, 9)
            for k in range(7):
                pts.append(p.copy())
                rr.append(tr * 0.75 * (1 - k / 7) + 0.01)
                dd = (dd + Vector((0, 0, -0.18))).normalized()
                p = p + dd * L / 7
            tube(wood, pts, rr, ring=6, bark=0.15, seed=i)
    if leaves is not None:
        for (p, dd, r, lv) in tips:
            cr = height * rnd.uniform(*clump_r) * crown_w * 2 * clumpiness
            c = p + dd * cr * 0.35 + Vector((0, 0, cr * 0.15))
            c = c + Vector((rnd.gauss(0, cr * 0.25), rnd.gauss(0, cr * 0.3), rnd.gauss(0, cr * 0.2)))
            clump(leaves, rnd, c, cr * rnd.uniform(0.95, 1.25), cr * rnd.uniform(0.75, 1.0),
                  int(leaf_n * (cr / leaf_size) ** 2 * 2.2), leaf_size, fine=fine, core=core, flat_bottom=0.7)
    return tips


# ====================================================================== vines / ivy
def hanging_vine(buf, rnd, start, length, width=0.012, leaves=None, leaf_size=0.08, leafy=0.6, sway=0.15):
    """Catenary-ish hanging liana with optional leaves along it."""
    n = max(6, int(length / 0.12))
    pts = []
    ph = rnd.uniform(0, 6)
    for i in range(n + 1):
        t = i / n
        pts.append(start + Vector((math.sin(t * 3 + ph) * sway * t, rnd.gauss(0, 0.005), -length * t)))
    tube(buf, pts, [width * (1 - 0.5 * i / n) for i in range(n + 1)], ring=4, bark=0.0)
    if leaves is not None:
        for i in range(1, n + 1):
            if rnd.random() < leafy:
                p = pts[i]
                for _ in range(2):
                    nr = (rand_unit(rnd) + Vector((0, -0.8, 0))).normalized()
                    up = (Vector((rnd.uniform(-1, 1), 0, -0.6)) + rand_unit(rnd) * 0.3).normalized()
                    leaf(leaves, p, nr, up, leaf_size * rnd.uniform(0.6, 1.2), fine=True, aspect=0.5)
    return pts


def ivy_on_curve(leaves, rnd, pts, density=6, size=0.07, spread=0.12, toward=Vector((0, -1, 0))):
    """Scatter ivy leaves along a polyline (e.g. up a trunk front)."""
    for i in range(len(pts) - 1):
        a, b = pts[i], pts[i + 1]
        L = (b - a).length
        for _ in range(int(density * L / size * 0.2) + 1):
            p = a.lerp(b, rnd.random()) + rand_unit(rnd) * spread
            nr = (toward + rand_unit(rnd) * 0.6).normalized()
            up = (Vector((0, 0, -1)) + rand_unit(rnd) * 0.7).normalized()
            leaf(leaves, p, nr, up, size * rnd.uniform(0.6, 1.3), aspect=0.6, fine=True)


# ====================================================================== ground cover
def grass_blade(buf, rnd, base, h, lean=None, width=None, segs=4):
    lean = rnd.uniform(-0.5, 0.5) if lean is None else lean
    w = width or h * rnd.uniform(0.025, 0.045)
    yo = rnd.uniform(-0.03, 0.03)
    prev = None
    for i in range(segs + 1):
        t = i / segs
        q = base + Vector((lean * h * t * t, yo, h * t * (1 - 0.15 * abs(lean) * t)))
        ww = w * (1 - t) ** 0.7
        if i == segs:
            tip = buf.add(q)
            buf.face((prev[0], prev[1], tip))
        else:
            l = buf.add(q + Vector((-ww, 0, 0)))
            r = buf.add(q + Vector((ww, 0, 0)))
            if prev:
                buf.face((prev[0], prev[1], r, l))
            prev = (l, r)


def fern(buf, rnd, base, size, fronds=None, droop=0.17, leaflet=0.22, facing_y=0.0):
    for f in range(fronds or rnd.randint(6, 10)):
        side = rnd.uniform(-1, 1)
        d = Vector((side * 0.95, rnd.uniform(-0.4, 0.4) + facing_y, 1.0)).normalized()
        p = base.copy()
        L = size * rnd.uniform(0.65, 1.1)
        steps = 12
        for s in range(steps):
            d = (d + Vector((side * 0.05, 0, -droop))).normalized()
            q = p + d * L / steps
            w = 0.01 * size * (1 - s / steps) + 0.002
            sd = d.cross(Vector((0, 1, 0)))
            if sd.length < 1e-4:
                sd = Vector((1, 0, 0))
            sd.normalize()
            a, b = buf.add(p + sd * w), buf.add(p - sd * w)
            c, e = buf.add(q - sd * w * 0.8), buf.add(q + sd * w * 0.8)
            buf.face((a, b, c, e))
            ll = L * leaflet * math.sin(math.pi * (s + 1.5) / (steps + 1.5)) + 0.01
            for sg in (-1, 1):
                ld = (sd * sg + d * 0.45 + Vector((0, 0, -0.25))).normalized()
                nr = (Vector((0, -1, 0)) + rand_unit(rnd) * 0.3).normalized()
                leaf(buf, q, nr, ld, ll, aspect=0.28, fine=True)
            p = q


def broad_leaf_plant(buf, rnd, base, size, n=None):
    """Hosta/taro-like rosette of big broad leaves on stalks."""
    for _ in range(n or rnd.randint(4, 7)):
        a = rnd.uniform(-1.2, 1.2)
        stalk_d = Vector((math.sin(a), rnd.uniform(-0.5, 0.3), math.cos(a))).normalized()
        L = size * rnd.uniform(0.5, 0.9)
        tip = base + stalk_d * L
        grass_blade(buf, rnd, base, L * 0.9, lean=math.sin(a) * 0.8, width=size * 0.015, segs=3)
        nr = (Vector((math.sin(a) * 0.4, -0.7, 0.5)) + rand_unit(rnd) * 0.3).normalized()
        up = (Vector((math.sin(a) * 0.8, 0, -0.4)) + rand_unit(rnd) * 0.2).normalized()
        leaf(buf, tip, nr, up, size * rnd.uniform(0.45, 0.75), aspect=0.5, fold=0.25, fine=True)


def mushroom(stem, cap, rnd, base, h, cap_r=None, lean=None):
    lean = rnd.uniform(-0.25, 0.25) if lean is None else lean
    cap_r = cap_r or h * rnd.uniform(0.35, 0.5)
    pts = [base + Vector((math.sin(lean * t * 1.5) * h * t, 0, -0.1 + t * (h + 0.1))) for t in [i / 7 for i in range(8)]]
    tube(stem, pts, [h * (0.08 - 0.02 * i / 7) for i in range(8)], ring=8, bark=0.04, cap=False)
    top = pts[-1]
    prof = [(0.0, 0.42), (0.35, 0.40), (0.65, 0.30), (0.88, 0.12), (1.0, -0.05), (0.92, -0.08), (0.6, -0.02), (0.15, 0.0)]
    segs = 18
    tilt = Matrix.Rotation(lean * 0.8, 3, Vector((0, 1, 0)))
    rings = []
    for (pr, pz) in prof:
        rings.append([cap.add(top + tilt @ Vector((math.cos(2 * math.pi * k / segs) * pr * cap_r,
                                                   math.sin(2 * math.pi * k / segs) * pr * cap_r, pz * cap_r)))
                      for k in range(segs)])
    for i in range(len(rings) - 1):
        a, b = rings[i], rings[i + 1]
        for k in range(segs):
            cap.face((a[k], b[k], b[(k + 1) % segs], a[(k + 1) % segs]))


def blob(buf, rnd, center, radius, squash=1.0, sub=3, rough=0.3, freq=1.4, scale=(1, 1, 1)):
    """Noise-displaced subdivided icosphere (rocks, moss mounds)."""
    import bmesh
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1.0)
    off = Vector((rnd.uniform(0, 99), rnd.uniform(0, 99), rnd.uniform(0, 99)))
    base = len(buf.v)
    for v in bm.verts:
        d = v.co.normalized()
        n = noise.fractal(d * freq + off, 0.6, 2.1, 5)
        buf.add(center + Vector((d.x * scale[0], d.y * scale[1], d.z * squash * scale[2])) * radius * (1 + rough * n))
    for f in bm.faces:
        buf.face(tuple(base + v.index for v in f.verts))
    bm.free()


# ====================================================================== karst spire
def spire(buf, rnd, base, height, r0, lean=0.0, rings=110, seg=44, terraces=5, depth_squash=0.8,
          flare=0.25, crag=1.0):
    """Tall vertical karst pillar: craggy noise-carved walls with strata
    notches, vertical erosion grooves, overhang shelves and a jagged broken
    crown (per-angle top height).  Returns (top centre, list of crown points)."""
    ox = Vector((rnd.uniform(0, 99), rnd.uniform(0, 99), rnd.uniform(0, 99)))
    ph = rnd.random()
    # per-angle crown height (jagged)
    tops = []
    for k in range(seg):
        a = 2 * math.pi * k / seg
        q = Vector((math.cos(a) * 1.4, math.sin(a) * 1.4, 0)) + ox
        n = noise.fractal(q, 0.7, 2.3, 4)
        tops.append(1.0 - crag * (0.06 + 0.08 * n) - crag * 0.05 * abs(math.sin(a * 2.0 + ph * 6)))
    rows = []
    centres = []
    for i in range(rings + 1):
        t = i / rings
        prof = 1 + flare * (1 - t) ** 3
        prof *= 1 - 0.12 * t
        prof *= 1 + 0.28 * crag * noise.fractal(ox + Vector((0, 0, t * height * 0.35)), 0.5, 2.0, 3)
        fr = (t * terraces + ph) % 1.0
        prof *= 1 - 0.10 * smoothstep(0.82, 1.0, fr) + 0.04 * smoothstep(0.0, 0.1, fr) * (1 - smoothstep(0.1, 0.3, fr))
        cx = base.x + lean * height * t ** 2 + 0.25 * r0 * noise.noise(ox * 2 + Vector((0, 0, t * 2.5)))
        centres.append(cx)
        row = []
        for k in range(seg):
            a = 2 * math.pi * k / seg
            zt = tops[k]
            tt = t * zt
            z = base.z + tt * height
            close = smoothstep(zt - 0.04, zt, tt) if t > 0.9 else 0.0
            dv = Vector((math.cos(a), math.sin(a), 0))
            q = Vector((math.cos(a) * 1.2, math.sin(a) * 1.2, 0)) + ox
            g = noise.ridged_multi_fractal(Vector((q.x * 2.2, q.y * 2.2, z * 0.09)) + ox, 0.9, 2.1, 4, 1.0, 2.0)
            n2 = noise.fractal(Vector((q.x * 1.5, q.y * 1.5, z * 0.7)), 0.6, 2.2, 5)
            n3 = noise.noise(Vector((q.x * 4, q.y * 4, z * 1.8)))
            rr = r0 * prof * (1 + crag * (0.10 * g + 0.16 * n2 + 0.05 * n3)) * (1 - 0.55 * close)
            row.append(buf.add((cx + dv.x * rr, base.y + dv.y * rr * depth_squash, z)))
        rows.append(row)
    for i in range(rings):
        a, b = rows[i], rows[i + 1]
        for k in range(seg):
            k1 = (k + 1) % seg
            buf.face((a[k], a[k1], b[k1], b[k]))
    ztop = base.z + height * (sum(tops) / seg - 0.02)
    tip = buf.add((centres[-1], base.y, ztop))
    for k in range(seg):
        buf.face((rows[-1][k], rows[-1][(k + 1) % seg], tip))
    crown = [Vector(buf.v[rows[-1][k]]) for k in range(0, seg, 2)]
    return Vector((centres[-1], base.y, ztop)), crown


# ====================================================================== architecture
def box(buf, center, size, rot_y=0.0, rot_z=0.0, bevel_noise=0.0, rnd=None):
    """Oriented box (8 verts). rot_y tilts in the picture plane."""
    hx, hy, hz = size[0] / 2, size[1] / 2, size[2] / 2
    M = Matrix.Rotation(rot_z, 3, "Z") @ Matrix.Rotation(rot_y, 3, "Y")
    idx = []
    for sx in (-1, 1):
        for sy in (-1, 1):
            for sz in (-1, 1):
                j = Vector((0, 0, 0))
                if bevel_noise and rnd:
                    j = rand_unit(rnd) * bevel_noise
                idx.append(buf.add(center + M @ Vector((sx * hx, sy * hy, sz * hz)) + j))
    # index = sx*4 + sy*2 + sz  (0/1)
    def I(x, y, z):
        return idx[x * 4 + y * 2 + z]
    for f in ((I(0, 0, 0), I(1, 0, 0), I(1, 0, 1), I(0, 0, 1)),   # front (-y)
              (I(1, 1, 0), I(0, 1, 0), I(0, 1, 1), I(1, 1, 1)),   # back
              (I(0, 1, 0), I(0, 0, 0), I(0, 0, 1), I(0, 1, 1)),   # left
              (I(1, 0, 0), I(1, 1, 0), I(1, 1, 1), I(1, 0, 1)),   # right
              (I(0, 0, 1), I(1, 0, 1), I(1, 1, 1), I(0, 1, 1)),   # top
              (I(0, 1, 0), I(1, 1, 0), I(1, 0, 0), I(0, 0, 0))):  # bottom
        buf.face(f)


def stone_block(buf, rnd, center, size, rot_y=0.0, chip=0.06, sub=2):
    """Weathered stone block: subdivided box with eroded, rounded corners."""
    import bmesh
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=sub, use_grid_fill=True)
    off = Vector((rnd.uniform(0, 99), rnd.uniform(0, 99), 0))
    M = Matrix.Rotation(rot_y, 3, "Y")
    base = len(buf.v)
    for v in bm.verts:
        c = v.co
        # round corners: blend toward sphere a bit
        sph = c.normalized() * 0.5 * math.sqrt(3) * 0.62
        c2 = c.lerp(sph, 0.18)
        q = Vector((c2.x * size[0], c2.y * size[1], c2.z * size[2]))
        n = noise.fractal(q * 3 + off, 0.6, 2.0, 3)
        q = q * (1 + chip * n)
        buf.add(center + M @ q)
    for f in bm.faces:
        buf.face(tuple(base + v.index for v in f.verts))
    bm.free()


def column(buf, rnd, base, height, r, drums=4, ring=16, broken_top=True, flutes=12):
    """Fluted column made of drums with slight offsets; jagged broken top."""
    hd = height / drums
    for d in range(drums):
        z0 = base.z + d * hd
        off = Vector((rnd.uniform(-0.03, 0.03) * r, 0, 0))
        last = d == drums - 1
        pts = [Vector((base.x, base.y, z0 + 0.01)) + off, Vector((base.x, base.y, z0 + hd - 0.01)) + off]
        nn = Vector((rnd.uniform(0, 50), 0, 0))

        def rf(i, t, a, p, last=last):
            fl = 1 - 0.05 * max(0.0, math.cos(a * flutes)) ** 2
            return r * fl * (1 + 0.04 * noise.noise(p * 6 + nn))
        sub = [pts[0].lerp(pts[1], k / 6) for k in range(7)]
        if last and broken_top:
            # jagged: fake by tapering the last ring unevenly
            def rf2(i, t, a, p):
                return rf(i, t, a, p) * (1 - 0.0 * t)
            sweep(buf, sub, rf2, ring=ring, cap=True)
        else:
            sweep(buf, sub, rf, ring=ring, cap=True, cap_base=True)


# ====================================================================== wrap
def wrap_scene(W, keep=("Cam",)):
    """Linked duplicates of every mesh object at +-W -> exactly periodic strip."""
    sc = bpy.context.scene
    obs = [o for o in sc.objects if o.type == "MESH" and not o.get("no_wrap")]
    for o in obs:
        for s in (-1, 1):
            c = o.copy()
            c.location.x += s * W
            sc.collection.objects.link(c)


# ====================================================================== materials
def _bsdf(nb):
    return nb.n("ShaderNodeBsdfPrincipled")


def _geo(nb):
    return nb.n("ShaderNodeNewGeometry")


def _noise(nb, vec, scale, detail=4.0, rough=0.55, dims="3D", lac=2.0):
    t = nb.n("ShaderNodeTexNoise")
    t.noise_dimensions = dims
    t.inputs["Scale"].default_value = scale
    t.inputs["Detail"].default_value = detail
    t.inputs["Roughness"].default_value = rough
    t.inputs["Lacunarity"].default_value = lac
    if vec is not None:
        nb.l(vec, t.inputs["Vector"])
    return t


def _scaled_pos(nb, sx, sy, sz):
    g = _geo(nb)
    v = nb.n("ShaderNodeVectorMath", operation="MULTIPLY")
    nb.l(g.outputs["Position"], v.inputs[0])
    v.inputs[1].default_value = (sx, sy, sz)
    return v.outputs[0]


def _bump(nb, height, strength=0.5, dist=0.05, normal=None):
    b = nb.n("ShaderNodeBump")
    b.inputs["Strength"].default_value = strength
    b.inputs["Distance"].default_value = dist
    nb.l(height, b.inputs["Height"])
    if normal is not None:
        nb.l(normal, b.inputs["Normal"])
    return b.outputs[0]


def _up_mask(nb, lo=0.25, hi=0.7, noise_amt=0.35, noise_scale=3.0):
    """Moss mask: up-facing normals, broken up with noise."""
    g = _geo(nb)
    sep = nb.n("ShaderNodeSeparateXYZ")
    nb.l(g.outputs["Normal"], sep.inputs[0])
    nz = _noise(nb, None, noise_scale, 5, 0.6)
    v = nb.math("ADD", sep.outputs[2], nb.math("MULTIPLY", nb.math("SUBTRACT", nz.outputs["Fac"], 0.5), noise_amt * 2))
    mr = nb.n("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP")
    nb.l(v, mr.inputs["Value"])
    mr.inputs["From Min"].default_value = lo
    mr.inputs["From Max"].default_value = hi
    return mr.outputs[0]


def mat_bark(name, dark="#2a2119", light="#6b5a47", moss="#4f6b2c", moss_amt=1.0, bump=0.6,
             streak=(6.0, 6.0, 0.6), moss_lo=0.1, moss_hi=0.65, rough=0.85, moss_light="#9aa84a"):
    m = bpy.data.materials.new(name)
    nb = NB(m)
    p = _bsdf(nb)
    sp = _scaled_pos(nb, *streak)
    n1 = _noise(nb, sp, 1.0, 8, 0.62)
    vor = nb.n("ShaderNodeTexVoronoi")
    vor.feature = "DISTANCE_TO_EDGE"
    vor.inputs["Scale"].default_value = 1.2
    nb.l(sp, vor.inputs["Vector"])
    col = nb.ramp(n1.outputs["Fac"], [(0.3, hexcol(dark)), (0.7, hexcol(light))])
    cracks = nb.ramp(vor.outputs["Distance"], [(0.0, (0.25, 0.25, 0.25, 1)), (0.12, (1, 1, 1, 1))])
    col = nb.mix_rgb(1.0, col, cracks, "MULTIPLY")
    mask = _up_mask(nb, moss_lo, moss_hi, 0.45, 2.2)
    mask = nb.math("MULTIPLY", mask, moss_amt, clamp=True)
    mn = _noise(nb, None, 14, 6, 0.6)
    mcol = nb.ramp(mn.outputs["Fac"], [(0.35, hexcol(moss)), (0.75, hexcol(moss_light))])
    col = nb.mix_rgb(mask, col, mcol)
    nb.l(col, p.inputs["Base Color"])
    p.inputs["Roughness"].default_value = rough
    h = nb.math("ADD", n1.outputs["Fac"], nb.math("MULTIPLY", vor.outputs["Distance"], 0.6))
    nb.l(_bump(nb, h, bump, 0.08), p.inputs["Normal"])
    nb.finish(p.outputs[0])
    return m


def mat_rock(name, dark="#4a4640", light="#a89a86", moss="#56702e", moss_amt=1.0, bump=0.7,
             moss_lo=0.15, moss_hi=0.55, strata=0.6, moss_light="#a3ad55", scale=1.0):
    m = bpy.data.materials.new(name)
    nb = NB(m)
    p = _bsdf(nb)
    sp = _scaled_pos(nb, 0.8 * scale, 0.8 * scale, 2.5 * scale)     # horizontal strata
    n1 = _noise(nb, sp, 1.5, 8, 0.6)
    sp2 = _scaled_pos(nb, 1.2 * scale, 1.2 * scale, 0.25 * scale)   # vertical streaks
    n2 = _noise(nb, sp2, 2.0, 6, 0.65)
    mixn = nb.math("ADD", nb.math("MULTIPLY", n1.outputs["Fac"], strata), nb.math("MULTIPLY", n2.outputs["Fac"], 1 - strata))
    col = nb.ramp(mixn, [(0.35, hexcol(dark)), (0.65, hexcol(light))])
    mask = _up_mask(nb, moss_lo, moss_hi, 0.5, 1.5 * scale)
    mask = nb.math("MULTIPLY", mask, moss_amt, clamp=True)
    mn = _noise(nb, None, 6 * scale, 6, 0.6)
    mcol = nb.ramp(mn.outputs["Fac"], [(0.3, hexcol(moss)), (0.8, hexcol(moss_light))])
    col = nb.mix_rgb(mask, col, mcol)
    nb.l(col, p.inputs["Base Color"])
    p.inputs["Roughness"].default_value = 0.9
    fine = _noise(nb, None, 18 * scale, 6, 0.65)
    h = nb.math("ADD", mixn, nb.math("MULTIPLY", fine.outputs["Fac"], 0.3))
    nb.l(_bump(nb, h, bump, 0.15), p.inputs["Normal"])
    nb.finish(p.outputs[0])
    return m


def mat_leaf(name, dark="#2e4a1c", light="#6f8a32", trans="#c9b24a", trans_amt=0.45, rough=0.55,
             spec=0.4, hue_var=0.06, edge_gold=None):
    """Leaf: per-leaf (Random Per Island) colour variation + translucency so
    backlit leaves glow gold-green."""
    m = bpy.data.materials.new(name)
    nb = NB(m)
    g = _geo(nb)
    r = g.outputs["Random Per Island"]
    col = nb.ramp(r, [(0.0, hexcol(dark)), (0.55, hexcol(light if not edge_gold else light)),
                      (1.0, hexcol(edge_gold or light))])
    # large-scale variation so crowns are not uniform
    big = _noise(nb, None, 0.35, 3, 0.5)
    hs = nb.n("ShaderNodeHueSaturation")
    nb.l(col, hs.inputs["Color"])
    nb.l(nb.math("ADD", nb.math("MULTIPLY", nb.math("SUBTRACT", big.outputs["Fac"], 0.5), hue_var * 2), 0.5), hs.inputs["Hue"])
    p = _bsdf(nb)
    nb.l(hs.outputs[0], p.inputs["Base Color"])
    p.inputs["Roughness"].default_value = rough
    p.inputs["Specular IOR Level"].default_value = spec
    t = nb.n("ShaderNodeBsdfTranslucent")
    tc = nb.mix_rgb(0.5, hs.outputs[0], hexcol(trans), "MULTIPLY")
    tc2 = nb.mix_rgb(0.6, tc, hexcol(trans))
    nb.l(tc2, t.inputs["Color"])
    mx = nb.n("ShaderNodeMixShader")
    mx.inputs[0].default_value = trans_amt
    nb.l(p.outputs[0], mx.inputs[1])
    nb.l(t.outputs[0], mx.inputs[2])
    nb.finish(mx.outputs[0])
    return m


def mat_simple(name, color, rough=0.8, trans=None, trans_amt=0.3, emit=None, emit_strength=0.0, rand_var=0.0,
               color2=None):
    m = bpy.data.materials.new(name)
    nb = NB(m)
    p = _bsdf(nb)
    if color2 is not None:
        g = _geo(nb)
        c = nb.ramp(g.outputs["Random Per Island"], [(0.0, hexcol(color)), (1.0, hexcol(color2))])
        nb.l(c, p.inputs["Base Color"])
    else:
        p.inputs["Base Color"].default_value = hexcol(color)
    p.inputs["Roughness"].default_value = rough
    if emit:
        p.inputs["Emission Color"].default_value = hexcol(emit)
        p.inputs["Emission Strength"].default_value = emit_strength
    sh = p.outputs[0]
    if trans:
        t = nb.n("ShaderNodeBsdfTranslucent")
        t.inputs[0].default_value = hexcol(trans)
        mx = nb.n("ShaderNodeMixShader")
        mx.inputs[0].default_value = trans_amt
        nb.l(sh, mx.inputs[1])
        nb.l(t.outputs[0], mx.inputs[2])
        sh = mx.outputs[0]
    nb.finish(sh)
    return m


def mat_stone(name, dark="#5a554c", light="#b3a68e", moss="#4e6a2a", moss_amt=1.0, moss_light="#9aa64c"):
    return mat_rock(name, dark, light, moss, moss_amt, bump=0.5, moss_lo=0.05, moss_hi=0.5, strata=0.3,
                    moss_light=moss_light, scale=2.5)


def mat_volume(name, density, color="#ffe6c4", aniso=0.6, falloff=None, noise_amt=0.0, noise_scale=0.25,
               W=None, absorption=None, zfloor=0.0, zdecay=None, ydepth=None):
    """Principled volume. falloff=(z0, height, boost) adds exp(-(z-z0)/height)*boost
    mist pooling. noise_amt adds X-periodic noise banks (period W)."""
    m = bpy.data.materials.new(name)
    nb = NB(m)
    pv = nb.n("ShaderNodeVolumePrincipled")
    pv.inputs["Color"].default_value = hexcol(color)
    pv.inputs["Anisotropy"].default_value = aniso
    if absorption:
        pv.inputs["Absorption Color"].default_value = hexcol(absorption)
    dens = None
    g = _geo(nb)
    sep = nb.n("ShaderNodeSeparateXYZ")
    nb.l(g.outputs["Position"], sep.inputs[0])
    if falloff:
        z0, hh, boost = falloff
        e = nb.math("EXPONENT", nb.math("MULTIPLY", nb.math("SUBTRACT", sep.outputs[2], z0), -1.0 / hh))
        dens = nb.math("ADD", nb.math("MULTIPLY", nb.math("MINIMUM", e, 4.0), boost * density), density)
    if zdecay:
        e = nb.math("EXPONENT", nb.math("MULTIPLY", sep.outputs[2], -1.0 / zdecay))
        dens = nb.math("MULTIPLY", dens if dens is not None else density, nb.math("MINIMUM", e, 3.0))
    if ydepth:
        # density ramps up with distance from camera: (y - y0) / span clamped
        y0, span, lo = ydepth
        f = nb.math("ADD", nb.math("MULTIPLY", nb.math("MINIMUM", nb.math("MAXIMUM", nb.math("SUBTRACT", sep.outputs[1], y0), 0.0), span), (1 - lo) / span), lo)
        dens = nb.math("MULTIPLY", dens if dens is not None else density, f)
    if noise_amt and W:
        th = nb.math("MULTIPLY", sep.outputs[0], 2 * math.pi / W)
        R = W / (2 * math.pi)
        comb = nb.n("ShaderNodeCombineXYZ")
        nb.l(nb.math("MULTIPLY", nb.math("COSINE", th), R), comb.inputs[0])
        nb.l(nb.math("ADD", nb.math("MULTIPLY", nb.math("SINE", th), R), nb.math("MULTIPLY", sep.outputs[1], 0.7)), comb.inputs[1])
        nb.l(nb.math("MULTIPLY", sep.outputs[2], 2.2), comb.inputs[2])
        nz = _noise(nb, comb.outputs[0], noise_scale, 3, 0.5)
        f = nb.n("ShaderNodeMapRange")
        nb.l(nz.outputs["Fac"], f.inputs["Value"])
        f.inputs["From Min"].default_value = 0.35
        f.inputs["From Max"].default_value = 0.7
        f.inputs["To Min"].default_value = 1 - noise_amt
        f.inputs["To Max"].default_value = 1 + noise_amt
        dens = nb.math("MULTIPLY", dens if dens is not None else density, f.outputs[0])
    if dens is None:
        pv.inputs["Density"].default_value = density
    else:
        nb.l(dens, pv.inputs["Density"])
    nb.l(pv.outputs[0], nb.out.inputs["Volume"])
    return m


def volume_box(center, size, mat, name="Haze"):
    me = bpy.data.meshes.new(name)
    cx, cy, cz = center
    sx, sy, sz = size[0] / 2, size[1] / 2, size[2] / 2
    v = [(cx + a * sx, cy + b * sy, cz + c * sz) for a in (-1, 1) for b in (-1, 1) for c in (-1, 1)]
    f = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    me.from_pydata(v, [], f)
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    ob["no_wrap"] = True
    return link(ob)


def gobo(buf_fn, name="Gobo"):
    """Occluder invisible to the camera (still casts shadows in the volume)."""
    b = Buf()
    buf_fn(b)
    m = mat_simple(name + "M", "#101010")
    ob = b.obj(name, m, smooth=False)
    ob.visible_camera = False
    ob.visible_diffuse = False
    ob.visible_glossy = False
    ob.visible_transmission = False
    return ob


def hide_from_camera(ob):
    ob.visible_camera = False
    return ob


def beam_hole(target, to_sun, zg, r):
    """Gobo hole that sends a beam onto `target` (x, y, z)."""
    t = Vector(target)
    s = Vector(to_sun).normalized()
    p = t + s * ((zg - t.z) / s.z)
    return (p.x, p.y, r)


def cloud_gobo(x0, x1, y0, y1, z, cell=0.5, thresh=0.1, scale=0.18, seed=1, name="CloudGobo", stretch=(1.0, 1.0),
               holes=()):
    """Holey horizontal plane above the frame, invisible to camera: sunlight
    falling through its holes becomes god-ray shafts in the volume."""
    rnd = random.Random(seed)
    off = Vector((rnd.uniform(0, 99), rnd.uniform(0, 99), rnd.uniform(0, 99)))

    def fill(b):
        nx = int((x1 - x0) / cell)
        ny = int((y1 - y0) / cell)
        for i in range(nx):
            for j in range(ny):
                x = x0 + (i + 0.5) * cell
                y = y0 + (j + 0.5) * cell
                n = noise.fractal(Vector((x * scale * stretch[0], y * scale * stretch[1], 0)) + off, 0.6, 2.0, 4)
                if n > thresh:
                    continue
                if any((x - hx) ** 2 + (y - hy) ** 2 < hr * hr for hx, hy, hr in holes):
                    continue
                q = [b.add((x0 + i * cell, y0 + j * cell, z)), b.add((x0 + (i + 1) * cell, y0 + j * cell, z)),
                     b.add((x0 + (i + 1) * cell, y0 + (j + 1) * cell, z)), b.add((x0 + i * cell, y0 + (j + 1) * cell, z))]
                b.face(q)
    return gobo(fill, name)


def masonry(buf, rnd, x0, x1, y, z0, top_fn, course=0.42, depth=0.62, wmin=0.4, wmax=0.85, missing=0.05,
            jitter=0.025, chip=0.09):
    """Coursed ashlar masonry between x0..x1 with an irregular broken top
    (top_fn(x) -> top z) and staggered joints."""
    k = 0
    while True:
        zc = z0 + k * course
        if zc > max(top_fn(x0), top_fn(x1), top_fn((x0 + x1) / 2)) + course:
            break
        x = x0 - (rnd.uniform(0, wmax) if k % 2 else 0.0)
        while x < x1:
            w = rnd.uniform(wmin, wmax)
            a, b = max(x, x0), min(x + w, x1)
            if b - a > 0.12:
                xm = (a + b) / 2
                if zc + course * 0.5 < top_fn(xm) and rnd.random() > missing:
                    hh = course * rnd.uniform(0.9, 0.98)
                    stone_block(buf, rnd, Vector((xm + rnd.gauss(0, jitter), y + rnd.gauss(0, jitter), zc + course / 2)),
                                ((b - a) * 0.97, depth * rnd.uniform(0.92, 1.05), hh), rot_y=rnd.gauss(0, 0.025),
                                chip=chip)
            x += w
        k += 1


def flower(petals_buf, centre_buf, stem_buf, rnd, base, h, r, n_pet=None, facing=None):
    """Daisy-like wildflower: thin stem, ring of slightly cupped petals, domed centre."""
    lean = rnd.uniform(-0.25, 0.25)
    top = base + Vector((lean * h, 0, h))
    grass_blade(stem_buf, rnd, base, h, lean=lean, width=r * 0.06, segs=3)
    nrm = (facing or Vector((rnd.uniform(-0.3, 0.3), -0.75, 0.6))).normalized()
    side = nrm.cross(Vector((0, 0, 1)))
    if side.length < 1e-4:
        side = Vector((1, 0, 0))
    side.normalize()
    up = side.cross(nrm).normalized()
    n_pet = n_pet or rnd.randint(9, 14)
    for k in range(n_pet):
        a = 2 * math.pi * k / n_pet + rnd.uniform(-0.1, 0.1)
        d = (side * math.cos(a) + up * math.sin(a)).normalized()
        dd = (d - nrm * 0.25).normalized()        # slight cup
        leaf(petals_buf, top + d * r * 0.12, nrm, dd, r * rnd.uniform(0.85, 1.05), aspect=0.32, fold=0.1, fine=True)
    blob(centre_buf, rnd, top + nrm * r * 0.03, r * 0.2, squash=0.6, sub=1, rough=0.2)
