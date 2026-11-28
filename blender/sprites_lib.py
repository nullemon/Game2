"""Shared helpers for Mosswing gameplay sprites (see sprites.py).

Conventions: 100 px per Blender unit, orthographic camera on -Y looking +Y,
so the image plane is XZ (x right, z up).  Every sprite is lit as a dark
silhouette by two warm-white area lights *behind* the object (rim on both
sides), a weak top-back kicker and a very weak front fill that only reveals
low-value surface detail.
"""
import math
import os
import random

import bpy
import bmesh
from mathutils import Vector, Matrix, noise

import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import hexcol, NB, new_mat, link, mesh_object, shade_smooth  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPR_DIR = os.path.join(ROOT, "game", "assets", "sprites")
TEX_DIR = os.path.join(ROOT, "game", "assets", "tex")
SCRATCH = "/tmp/claude-0/sprites"
PPU = 100.0
UP = Vector((0, 0, 1))
RIM_COL = hexcol("#fff0dc")
FILL_COL = hexcol("#c9d4e6")

# global quality switch (set by sprites.py from the CLI)
Q = dict(scale=1.0, samples=1.0)


# ===================================================================== scene
def scene(w, h, samples=64, cx=0.0, cz=0.0, look="AgX - Medium High Contrast", transparent=True,
          world=0.015, world_col="#8a90a0"):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    s.cycles.device = "CPU"
    s.cycles.samples = max(8, int(samples * Q["samples"]))
    s.cycles.use_denoising = True
    s.cycles.max_bounces = 6
    s.cycles.transmission_bounces = 6
    s.cycles.volume_bounces = 0
    s.cycles.use_adaptive_sampling = True
    s.cycles.adaptive_threshold = 0.02
    s.render.resolution_x = w
    s.render.resolution_y = h
    s.render.resolution_percentage = int(100 * Q["scale"])
    s.render.film_transparent = transparent
    s.render.filter_size = 1.2
    s.render.image_settings.file_format = "PNG"
    s.render.image_settings.color_mode = "RGBA"
    s.render.image_settings.color_depth = "8"
    s.view_settings.view_transform = "AgX"
    try:
        s.view_settings.look = look
    except TypeError:
        pass
    s.render.threads_mode = "FIXED"
    s.render.threads = 4
    wd = bpy.data.worlds.new("World")
    wd.use_nodes = True
    bg = wd.node_tree.nodes.get("Background")
    bg.inputs[0].default_value = hexcol(world_col)
    bg.inputs[1].default_value = world
    s.world = wd
    cam_data = bpy.data.cameras.new("Cam")
    cam_data.type = "ORTHO"
    cam_data.ortho_scale = max(w, h) / PPU
    cam_data.clip_start = 0.1
    cam_data.clip_end = 200
    cam = bpy.data.objects.new("Cam", cam_data)
    s.collection.objects.link(cam)
    cam.location = (cx, -50, cz)
    cam.rotation_euler = (math.radians(90), 0, 0)
    s.camera = cam
    return s


def area(loc, target, energy, size=1.0, color=RIM_COL, shape="DISK", size_y=None):
    ld = bpy.data.lights.new("A", "AREA")
    ld.energy = energy
    ld.color = color[:3]
    ld.shape = shape
    ld.size = size
    if size_y is not None:
        ld.size_y = size_y
    ob = bpy.data.objects.new("A", ld)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = loc
    d = Vector(target) - Vector(loc)
    ob.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    return ob


def rim_rig(c=(0, 0, 0), R=1.0, rim=1.0, fill=1.0, top=1.0, warm=RIM_COL, spread=1.0, low=0.0):
    """Two back area lights (left/right), a top-back kicker and a weak front fill.
    Energies scale with R^2 so the look is size independent."""
    c = Vector(c)
    k = R * R
    out = []
    for sx, zz in ((-1, 0.55), (1, 0.35)):
        loc = c + Vector((sx * 2.4 * R * spread, 2.3 * R, (zz - low) * R))
        out.append(area(loc, c, 140 * k * rim, size=0.9 * R, color=warm))
    if top:
        out.append(area(c + Vector((0.2 * R, 1.6 * R, 2.6 * R)), c, 70 * k * top, size=1.2 * R, color=warm))
    if fill:
        out.append(area(c + Vector((-1.6 * R, -3.2 * R, 2.4 * R)), c, 220 * k * fill, size=3 * R, color=FILL_COL))
    return out


def render(path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    bpy.context.scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    print("  ->", path, flush=True)


# ===================================================================== meshes
def obj(name, bm, mat=None, smooth=True):
    ob = mesh_object(name, bm)
    if smooth:
        shade_smooth(ob)
    if mat is not None:
        if isinstance(mat, (list, tuple)):
            for m in mat:
                ob.data.materials.append(m)
        else:
            ob.data.materials.append(mat)
    return ob


def add_attr(ob, name, values, domain="POINT"):
    a = ob.data.attributes.new(name, "FLOAT", domain)
    a.data.foreach_set("value", values)


def subsurf(ob, levels=1):
    m = ob.modifiers.new("ss", "SUBSURF")
    m.levels = levels
    m.render_levels = levels
    return m


def _perp(t):
    a = Vector((0, 1, 0)) if abs(t.y) < 0.9 else Vector((1, 0, 0))
    n = t.cross(a)
    n.normalize()
    return n


def tube(bm, pts, radii, ring=8, bark=0.0, bark_f=6.0, grooves=0.0, cap=True, seed=0.0, cap_base=False,
         twist=0.0, flat=1.0):
    """Sweep a ring along a polyline (parallel transport). Returns list of rings."""
    if len(pts) < 2:
        return []
    pts = [Vector(p) for p in pts]
    rings = []
    tan = (pts[1] - pts[0]).normalized()
    nrm = _perp(tan)
    for i, p in enumerate(pts):
        if i > 0:
            nt = (pts[min(i + 1, len(pts) - 1)] - pts[i - 1]).normalized()
            axis = tan.cross(nt)
            if axis.length > 1e-6:
                nrm = Matrix.Rotation(tan.angle(nt), 3, axis.normalized()) @ nrm
            tan = nt
        bin_ = tan.cross(nrm)
        r = radii[i]
        verts = []
        for k in range(ring):
            a = 2 * math.pi * k / ring + twist * i
            d = nrm * math.cos(a) + bin_ * math.sin(a) * flat
            q = p + d * r
            b = 1.0
            if bark:
                b += bark * noise.noise(q * bark_f + Vector((seed, seed * 0.3, 0)))
            if grooves:
                b += grooves * math.sin(a * 5 + p.length * 2.1 + seed)
            verts.append(bm.verts.new(p + d * r * b))
        rings.append(verts)
    for i in range(len(rings) - 1):
        a, b = rings[i], rings[i + 1]
        for k in range(ring):
            bm.faces.new((a[k], a[(k + 1) % ring], b[(k + 1) % ring], b[k]))
    if cap:
        tip = bm.verts.new(pts[-1] + tan * radii[-1] * 0.6)
        last = rings[-1]
        for k in range(ring):
            bm.faces.new((last[k], last[(k + 1) % ring], tip))
    if cap_base:
        t0 = (pts[1] - pts[0]).normalized()
        tip = bm.verts.new(pts[0] - t0 * radii[0] * 0.3)
        first = rings[0]
        for k in range(ring):
            bm.faces.new((first[(k + 1) % ring], first[k], tip))
    return rings


def bezier(p0, p1, p2, p3, n):
    out = []
    for i in range(n + 1):
        t = i / n
        u = 1 - t
        out.append(p0 * u ** 3 + p1 * 3 * u * u * t + p2 * 3 * u * t * t + p3 * t ** 3)
    return out


def blob(bm, center, radius, seed, squash=(1, 1, 1), subdiv=4, rough=0.25, freq=1.4, octaves=4):
    res = bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=1.0, matrix=Matrix.Identity(4))
    off = Vector((seed * 3.1, seed * 1.7, seed * 2.3))
    for v in res["verts"]:
        d = v.co.normalized()
        n = noise.fractal(d * freq + off, 0.55, 2.1, octaves)
        v.co = Vector(center) + Vector((d.x * squash[0], d.y * squash[1], d.z * squash[2])) * radius * (1 + rough * n)
    return res["verts"]


def leaf_shape(bm, base, fwd, side, length, width, prof=None, curl=0.0, normal=None, segs=6, fold=0.0):
    """Leaf polygon strip: base->tip along fwd, width along side; optional curl
    (bend along normal) and midrib fold. Returns created verts."""
    fwd = Vector(fwd).normalized()
    side = Vector(side).normalized()
    nrm = normal or fwd.cross(side).normalized()
    if prof is None:
        prof = lambda t: math.sin(math.pi * t ** 0.8) * (1 - 0.15 * t)  # noqa: E731
    prev = None
    vs_all = []
    for i in range(segs + 1):
        t = i / segs
        w = width * prof(t)
        c = Vector(base) + fwd * length * t + nrm * curl * length * t * t
        if i == segs:
            tip = bm.verts.new(c)
            if prev:
                bm.faces.new((prev[0], prev[1], tip))
                bm.faces.new((prev[1], prev[2], tip))
            vs_all.append(tip)
        else:
            l = bm.verts.new(c - side * w + nrm * fold * w)
            m = bm.verts.new(c)
            r = bm.verts.new(c + side * w + nrm * fold * w)
            if prev:
                bm.faces.new((prev[0], prev[1], m, l))
                bm.faces.new((prev[1], prev[2], r, m))
            prev = (l, m, r)
            vs_all += [l, m, r]
    return vs_all


# ===================================================================== hair
def hair(name, strands, mat, shape=None):
    """strands: list of (points[list[Vector]], radii[list[float]])."""
    hc = bpy.data.hair_curves.new(name)
    hc.add_curves([len(p) for p, _ in strands])
    pos = []
    rad = []
    for p, r in strands:
        for q, rr in zip(p, r):
            pos += [q[0], q[1], q[2]]
            rad.append(rr)
    hc.attributes["position"].data.foreach_set("vector", pos)
    ra = hc.attributes.get("radius") or hc.attributes.new("radius", "FLOAT", "POINT")
    ra.data.foreach_set("value", rad)
    hc.materials.append(mat)
    ob = bpy.data.objects.new(name, hc)
    link(ob)
    return ob


def strand(root, direction, length, r0, r1=0.0, n=5, bend=Vector((0, 0, 0)), curl=0.0, rnd=None):
    pts, rr = [], []
    p = Vector(root)
    d = Vector(direction).normalized()
    for i in range(n):
        t = i / (n - 1)
        pts.append(p.copy())
        rr.append(r0 + (r1 - r0) * t)
        d = (d + bend * (1.0 / n)).normalized()
        if curl and rnd:
            d = (d + Vector((rnd.gauss(0, curl), rnd.gauss(0, curl), rnd.gauss(0, curl)))).normalized()
        p = p + d * (length / (n - 1))
    return pts, rr


# ===================================================================== materials
def bump_node(nb, height, strength=0.4, dist=0.02, normal=None):
    b = nb.n("ShaderNodeBump")
    b.inputs["Strength"].default_value = strength
    b.inputs["Distance"].default_value = dist
    nb.l(height, b.inputs["Height"])
    if normal is not None:
        nb.l(normal, b.inputs["Normal"])
    return b.outputs[0]


def noise_tex(nb, scale, detail=6, rough=0.6, vec=None, dim="3D", distortion=0.0, w=None):
    t = nb.n("ShaderNodeTexNoise")
    t.noise_dimensions = dim
    t.inputs["Scale"].default_value = scale
    t.inputs["Detail"].default_value = detail
    t.inputs["Roughness"].default_value = rough
    t.inputs["Distortion"].default_value = distortion
    if vec is not None:
        nb.l(vec, t.inputs["Vector"])
    if w is not None:
        nb._set(t.inputs["W"], w)
    return t


def voronoi(nb, scale, vec=None, feature="F1", dim="3D", rand=1.0, w=None):
    t = nb.n("ShaderNodeTexVoronoi")
    t.voronoi_dimensions = dim
    t.feature = feature
    t.inputs["Scale"].default_value = scale
    t.inputs["Randomness"].default_value = rand
    if vec is not None:
        nb.l(vec, t.inputs["Vector"])
    if w is not None:
        nb._set(t.inputs["W"], w)
    return t


def coord(nb, kind="Object"):
    tc = nb.n("ShaderNodeTexCoord")
    return tc.outputs[kind]


def up_mask(nb, lo=0.35, hi=0.8, noise_out=None, amt=0.35):
    """1 on up-facing surfaces (world normal Z), broken up by noise."""
    geo = nb.n("ShaderNodeNewGeometry")
    sep = nb.n("ShaderNodeSeparateXYZ")
    nb.l(geo.outputs["Normal"], sep.inputs[0])
    z = sep.outputs[2]
    if noise_out is not None:
        z = nb.math("ADD", z, nb.math("MULTIPLY", nb.math("SUBTRACT", noise_out, 0.5), amt))
    mr = nb.n("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = lo
    mr.inputs["From Max"].default_value = hi
    nb.l(z, mr.inputs["Value"])
    return mr.outputs[0]


def principled(nb, base, rough=0.6, spec=0.5, normal=None, sheen=0.0, sheen_col=None, coat=0.0,
               trans=0.0, sss=0.0, emis=None, emis_str=0.0, metallic=0.0, alpha=None):
    p = nb.n("ShaderNodeBsdfPrincipled")
    nb._set(p.inputs["Base Color"], base)
    nb._set(p.inputs["Roughness"], rough)
    p.inputs["Specular IOR Level"].default_value = spec
    nb._set(p.inputs["Metallic"], metallic)
    if normal is not None:
        nb.l(normal, p.inputs["Normal"])
    if sheen:
        p.inputs["Sheen Weight"].default_value = sheen
        p.inputs["Sheen Tint"].default_value = sheen_col or (1, 1, 1, 1)
    if coat:
        p.inputs["Coat Weight"].default_value = coat
        p.inputs["Coat Roughness"].default_value = 0.22
    if trans:
        nb._set(p.inputs["Transmission Weight"], trans)
    if sss:
        p.inputs["Subsurface Weight"].default_value = sss
    if emis is not None:
        nb._set(p.inputs["Emission Color"], emis)
        nb._set(p.inputs["Emission Strength"], emis_str)
    if alpha is not None:
        nb._set(p.inputs["Alpha"], alpha)
    return p.outputs[0]


def mix_shader(nb, fac, a, b):
    m = nb.n("ShaderNodeMixShader")
    nb._set(m.inputs[0], fac)
    nb.l(a, m.inputs[1])
    nb.l(b, m.inputs[2])
    return m.outputs[0]


def add_shader(nb, a, b):
    m = nb.n("ShaderNodeAddShader")
    nb.l(a, m.inputs[0])
    nb.l(b, m.inputs[1])
    return m.outputs[0]


def translucent(nb, col):
    t = nb.n("ShaderNodeBsdfTranslucent")
    nb._set(t.inputs[0], col)
    return t.outputs[0]


def mat_bark(name="bark", dark="#0d0a08", mid="#2a2118", moss="#1d2a12", moss_amt=1.0, scale=3.0,
             stretch=(1, 1, 4), bump=0.6, rough=0.85):
    """Very dark fibrous bark (streaked along object Z unless stretch says otherwise) with moss on top."""
    mat = new_mat(name)
    nb = NB(mat)
    oc = coord(nb, "Object")
    mp = nb.n("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = stretch
    nb.l(oc, mp.inputs["Vector"])
    n1 = noise_tex(nb, scale * 3, 8, 0.65, mp.outputs[0], distortion=0.6)
    v1 = voronoi(nb, scale * 4, mp.outputs[0], "DISTANCE_TO_EDGE")
    cr = nb.math("MULTIPLY", nb.math("POWER", v1.outputs["Distance"], 0.4), n1.outputs["Fac"])
    col = nb.ramp(cr, [(0.0, hexcol(dark)), (0.6, hexcol(dark)), (1.0, hexcol(mid))])
    n2 = noise_tex(nb, scale * 1.5, 4, 0.6, oc)
    if moss_amt:
        m = up_mask(nb, 0.25, 0.75, n2.outputs["Fac"], 0.9)
        m = nb.math("MULTIPLY", m, moss_amt, clamp=True)
        mcol = nb.ramp(n1.outputs["Fac"], [(0.3, hexcol("#070a04")), (0.75, hexcol(moss))])
        col = nb.mix_rgb(m, col, mcol)
    nrm = bump_node(nb, cr, bump, 0.03)
    sh = principled(nb, col, rough, 0.3, nrm, sheen=0.25, sheen_col=hexcol("#d8d0c0"))
    nb.finish(sh)
    return mat


def mat_stone(name="stone", dark="#0c0c0d", mid="#24242a", moss="#1b2a12", moss_amt=1.0, scale=2.0, bump=0.5,
              lichen=0.0):
    mat = new_mat(name)
    nb = NB(mat)
    oc = coord(nb, "Object")
    n1 = noise_tex(nb, scale * 2.5, 10, 0.62, oc, distortion=0.2)
    # sparse, irregular cracks: distorted voronoi edges, only where a mask noise allows
    nd = noise_tex(nb, scale * 0.8, 3, 0.5, oc)
    mixv = nb.n("ShaderNodeMix", data_type="VECTOR", clamp_factor=True)
    nb.l(oc, nb.sock(mixv.inputs, "A", "VECTOR"))
    nb.l(nd.outputs["Color"], nb.sock(mixv.inputs, "B", "VECTOR"))
    nb.sock(mixv.inputs, "Factor", "VALUE").default_value = 0.35
    v1 = voronoi(nb, scale * 0.9, nb.sock(mixv.outputs, "Result", "VECTOR"), "DISTANCE_TO_EDGE")
    cm = noise_tex(nb, scale * 0.7, 2, 0.5, oc)
    cmask = nb.math("GREATER_THAN", cm.outputs["Fac"], 0.52)
    cr = nb.math("SUBTRACT", 1.0, nb.math("MINIMUM", nb.math("MULTIPLY", v1.outputs["Distance"], 30), 1))
    cracks = nb.math("SUBTRACT", 1.0, nb.math("MULTIPLY", cr, cmask))
    # strata/grain: stretched noise
    mp = nb.n("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1, 1, 5)
    nb.l(oc, mp.inputs["Vector"])
    gr = noise_tex(nb, scale * 2, 6, 0.6, mp.outputs[0])
    hh = nb.math("ADD", nb.math("MULTIPLY", n1.outputs["Fac"], 0.75), nb.math("MULTIPLY", gr.outputs["Fac"], 0.3))
    h = nb.math("MULTIPLY", hh, cracks)
    col = nb.ramp(h, [(0.0, hexcol("#050505")), (0.4, hexcol(dark)), (0.85, hexcol(mid))])
    n2 = noise_tex(nb, scale * 1.2, 5, 0.6, oc)
    if lichen:
        l = noise_tex(nb, scale * 9, 3, 0.5, oc)
        lm = nb.math("GREATER_THAN", l.outputs["Fac"], 0.68)
        col = nb.mix_rgb(nb.math("MULTIPLY", lm, lichen), col, hexcol("#3a3c30"))
    if moss_amt:
        m = up_mask(nb, 0.2, 0.7, n2.outputs["Fac"], 1.0)
        m = nb.math("MULTIPLY", m, moss_amt, clamp=True)
        mcol = nb.ramp(n1.outputs["Fac"], [(0.3, hexcol("#070a04")), (0.8, hexcol(moss))])
        col = nb.mix_rgb(m, col, mcol)
    nrm = bump_node(nb, h, bump, 0.03)
    nb.finish(principled(nb, col, 0.8, 0.35, nrm, sheen=0.15, sheen_col=hexcol("#c0c8d0")))
    return mat


def mat_moss_hair(name="mosshair", root="#050703", tip="#2a3a14", trans="#5a7a2a", trans_amt=0.35,
                  sheen=0.0):
    """For hair curves: dark roots -> mossy tips, a little translucency so backlit fibres glow."""
    mat = new_mat(name)
    nb = NB(mat)
    ci = nb.n("ShaderNodeHairInfo")
    rnd = ci.outputs["Random"]
    t = nb.math("ADD", nb.math("POWER", ci.outputs["Intercept"], 1.5), nb.math("MULTIPLY", rnd, 0.25))
    col = nb.ramp(t, [(0.0, hexcol(root)), (1.0, hexcol(tip))])
    d = principled(nb, col, 0.55, 0.4, sheen=sheen, sheen_col=hexcol("#fff0dc"))
    tr = translucent(nb, nb.mix_rgb(ci.outputs["Intercept"], hexcol("#000000"), hexcol(trans)))
    nb.finish(mix_shader(nb, trans_amt, d, tr))
    return mat


def mat_leaf(name="leaf", col="#0b1006", trans="#4a6420", trans_amt=0.3, vein=True, rough=0.5, edge=None):
    mat = new_mat(name)
    nb = NB(mat)
    oc = coord(nb, "Object")
    n1 = noise_tex(nb, 30, 3, 0.5, oc)
    c = nb.ramp(n1.outputs["Fac"], [(0.3, hexcol(col)), (0.8, hexcol("#141a0a"))])
    nrm = bump_node(nb, n1.outputs["Fac"], 0.2, 0.01)
    d = principled(nb, c, rough + 0.15, 0.25, nrm, sheen=0.3, sheen_col=hexcol("#fff0dc"))
    tr = translucent(nb, hexcol(trans))
    nb.finish(mix_shader(nb, trans_amt, d, tr))
    return mat


def mat_dark(name="dark", col="#0a0a0a", rough=0.6, spec=0.4, sheen=0.2):
    mat = new_mat(name)
    nb = NB(mat)
    nb.finish(principled(nb, hexcol(col), rough, spec, sheen=sheen, sheen_col=hexcol("#fff0dc")))
    return mat


def mat_emit(name, col, strength=4.0):
    mat = new_mat(name)
    nb = NB(mat)
    nb.finish(nb.emission(hexcol(col), strength))
    return mat


def mat_iron(name="iron"):
    mat = new_mat(name)
    nb = NB(mat)
    oc = coord(nb, "Object")
    n1 = noise_tex(nb, 18, 8, 0.7, oc)
    col = nb.ramp(n1.outputs["Fac"], [(0.35, hexcol("#0b0b0c")), (0.6, hexcol("#1c1712")), (0.75, hexcol("#2e1d10"))])
    nrm = bump_node(nb, n1.outputs["Fac"], 0.35, 0.01)
    nb.finish(principled(nb, col, 0.55, 0.5, nrm, metallic=0.85))
    return mat


# ===================================================================== image post (numpy + bpy)
def load_rgba(path):
    import numpy as np
    img = bpy.data.images.load(path, check_existing=False)
    w, h = img.size
    a = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(a)
    bpy.data.images.remove(img)
    return a.reshape(h, w, 4)[::-1].copy()  # top-down rows


def save_rgba(arr, path, alpha=True):
    import numpy as np
    h, w = arr.shape[:2]
    img = bpy.data.images.new("out", w, h, alpha=alpha)
    img.alpha_mode = "STRAIGHT"
    a = np.ascontiguousarray(arr[::-1]).astype(np.float32)
    if a.shape[2] == 3:
        a = np.concatenate([a, np.ones((h, w, 1), np.float32)], axis=2)
    img.pixels.foreach_set(a.ravel())
    img.filepath_raw = path
    img.file_format = "PNG"
    bpy.context.scene.render.image_settings.color_mode = "RGBA" if alpha else "RGB"
    img.save(filepath=path)
    bpy.data.images.remove(img)
    print("  ->", path, flush=True)


# ===================================================================== surface scatter
def surface_samples(bm, n, rnd, weight=None):
    """Area-weighted random points on bm faces -> list of (point, normal). weight(face)->float."""
    bm.faces.ensure_lookup_table()
    faces = list(bm.faces)
    ws = []
    for f in faces:
        w = f.calc_area()
        if weight:
            w *= max(0.0, weight(f))
        ws.append(w)
    tot = sum(ws)
    if tot <= 0:
        return []
    out = []
    acc = []
    s = 0
    for w in ws:
        s += w
        acc.append(s)
    import bisect
    for _ in range(n):
        i = bisect.bisect_left(acc, rnd.uniform(0, tot))
        f = faces[min(i, len(faces) - 1)]
        vs = [v.co for v in f.verts]
        a, b = rnd.random(), rnd.random()
        if a + b > 1:
            a, b = 1 - a, 1 - b
        p = vs[0] + (vs[1] - vs[0]) * a + (vs[2] - vs[0]) * b
        out.append((p.copy(), f.normal.copy()))
    return out


def moss_strands(samples, rnd, length=0.05, r0=0.006, tuft=7, spread=0.012, droop=0.0, lean=(0, 0, 0)):
    """Tufty moss from surface samples (point, normal)."""
    out = []
    lean = Vector(lean)
    for p, nrm in samples:
        L = length * rnd.uniform(0.5, 1.3)
        tipd = (nrm + lean + Vector((rnd.gauss(0, .3), rnd.gauss(0, .3), rnd.gauss(0, .3)))).normalized()
        tip = p + tipd * L
        for k in range(tuft):
            off = Vector((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 1)))
            off -= nrm * off.dot(nrm)
            rt = p + off * spread - nrm * 0.004
            tp = tip + off * spread * 0.3 + Vector((0, 0, -droop * L))
            mid = rt.lerp(tp, 0.5) + off * spread * 0.5
            out.append((bezier(rt, rt.lerp(mid, .6), mid, tp, 3), [r0, r0 * 0.8, r0 * 0.45, r0 * 0.1]))
    return out


def thorn(bm, base, direction, length, r0, hook=Vector((0, 0, 0)), ring=6, tips=None):
    """Curved conical thorn. Appends per-vertex 0..1 'tip' values into `tips`."""
    d = Vector(direction).normalized()
    pts = []
    rr = []
    n = 5
    p = Vector(base)
    for i in range(n + 1):
        t = i / n
        pts.append(p.copy())
        rr.append(r0 * (1 - t) ** 1.2 + 0.0015)
        d = (d + Vector(hook) * (1.0 / n)).normalized()
        p = p + d * length / n
    nv0 = len(bm.verts)
    tube(bm, pts, rr, ring=ring, cap=True, cap_base=True)
    if tips is not None:
        for i in range(n + 1):
            tips += [i / n] * ring
        tips += [1.0, 0.0]
    return pts[-1]
