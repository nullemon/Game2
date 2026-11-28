"""Lantern Mire toolkit: scene/camera, materials, architecture, ivy, swamp flora.

Coordinates: X runs along the strip, Y is depth (into the screen), Z is up.
Cameras are orthographic and pitched down by TILT degrees so that water planes
are visible; a point (x, y, z) lands at screen height  v = y*sin(T) + z*cos(T)
(units; 100 px per unit, v = 0 at the bottom edge of the frame).
"""
import math
import os
import random
import sys

import bpy
import bmesh
from mathutils import Vector, Matrix, noise
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from common import NB, hexcol, new_mat  # noqa: E402

UP = Vector((0, 0, 1))
SCRATCH = "/tmp/claude-0/mire"


# =========================================================== scene / camera
def setup(width, height, samples=32, pct=100, transparent=True, threads=3, exposure=0.0):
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
    s.cycles.glossy_bounces = 2
    s.cycles.transmission_bounces = 2
    s.cycles.transparent_max_bounces = 8
    s.cycles.volume_bounces = 0
    s.cycles.volume_biased = True
    s.cycles.volume_step_rate = 1.0
    s.cycles.caustics_reflective = False
    s.cycles.caustics_refractive = False
    s.cycles.sample_clamp_indirect = 4.0
    s.render.threads_mode = "FIXED"
    s.render.threads = threads
    s.render.resolution_x = width
    s.render.resolution_y = height
    s.render.resolution_percentage = pct
    s.render.film_transparent = transparent
    s.render.image_settings.file_format = "PNG"
    s.render.image_settings.color_mode = "RGBA" if transparent else "RGB"
    s.render.image_settings.color_depth = "8"
    s.render.dither_intensity = 1.0
    s.view_settings.view_transform = "AgX"
    s.view_settings.look = "AgX - Medium High Contrast"
    s.view_settings.exposure = exposure
    w = bpy.data.worlds.new("World")
    s.world = w
    return s


def world_sky(horizon="#3b6c78", zenith="#06121e", ground="#020608", strength=1.0):
    """Direction-dependent world: brighter misty horizon (what still water reflects)."""
    w = bpy.context.scene.world
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])  # world: generated = view dir
    rmp = nt.nodes.new("ShaderNodeValToRGB")
    els = rmp.color_ramp.elements
    els[0].position = 0.0
    els[0].color = hexcol(ground)
    els[1].position = 0.5
    els[1].color = hexcol(horizon)
    e = els.new(0.62)
    e.color = hexcol(zenith)
    els.new(1.0).color = hexcol(zenith)
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = -1
    mr.inputs["From Max"].default_value = 1
    nt.links.new(sep.outputs[2], mr.inputs["Value"])
    nt.links.new(mr.outputs[0], rmp.inputs[0])
    nt.links.new(rmp.outputs[0], bg.inputs[0])
    bg.inputs[1].default_value = strength
    nt.links.new(bg.outputs[0], out.inputs[0])


class Cam:
    def __init__(self, tilt_deg):
        self.t = math.radians(tilt_deg)
        self.s = math.sin(self.t)
        self.c = math.cos(self.t)

    def z(self, v, y):
        """World z that puts depth-y geometry at screen height v."""
        return (v - y * self.s) / self.c

    def v(self, y, z):
        return y * self.s + z * self.c

    def make(self, xc, width, height=10.8, dist=80.0):
        cd = bpy.data.cameras.new("Cam")
        cd.type = "ORTHO"
        cd.ortho_scale = width
        cd.clip_start = 0.1
        cd.clip_end = 400
        cam = bpy.data.objects.new("Cam", cd)
        bpy.context.scene.collection.objects.link(cam)
        up = Vector((0, self.s, self.c))
        fwd = Vector((0, self.c, -self.s))
        target = Vector((xc, 0, 0)) + up * (height / 2)
        cam.location = target - fwd * dist
        cam.rotation_euler = (math.pi / 2 - self.t, 0, 0)
        bpy.context.scene.camera = cam
        return cam


def sun(direction, energy, color, angle=0.6, name="Moon"):
    """direction = travel direction of the light."""
    ld = bpy.data.lights.new(name, "SUN")
    ld.energy = energy
    ld.color = color[:3]
    ld.angle = math.radians(angle)
    ob = bpy.data.objects.new(name, ld)
    bpy.context.scene.collection.objects.link(ob)
    d = Vector(direction).normalized()
    ob.rotation_euler = (-d).to_track_quat("Z", "Y").to_euler()
    return ob


def point(loc, energy, color, radius=0.05, name="Lamp", volume=True):
    ld = bpy.data.lights.new(name, "POINT")
    ld.energy = energy
    ld.color = color[:3]
    ld.shadow_soft_size = radius
    ob = bpy.data.objects.new(name, ld)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = loc
    return ob


def spot(loc, direction, energy, color, size_deg=40, blend=0.6, radius=0.05, name="Spot"):
    ld = bpy.data.lights.new(name, "SPOT")
    ld.energy = energy
    ld.color = color[:3]
    ld.spot_size = math.radians(size_deg)
    ld.spot_blend = blend
    ld.shadow_soft_size = radius
    ob = bpy.data.objects.new(name, ld)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = loc
    d = Vector(direction).normalized()
    ob.rotation_euler = (-d).to_track_quat("Z", "Y").to_euler()
    return ob


def wrap_duplicates(W, margin=6.0):
    """Linked copies at +-W of every mesh/light near the seams -> seamless wrap."""
    scn = bpy.context.scene
    for ob in list(scn.objects):
        if ob.type not in ("MESH", "LIGHT") or ob.get("no_wrap"):
            continue
        if ob.type == "LIGHT" and ob.data.type == "SUN":
            continue
        if ob.type == "MESH":
            xs = [(ob.matrix_world @ Vector(c)).x for c in ob.bound_box]
            lo, hi = min(xs), max(xs)
        else:
            lo = hi = ob.location.x
        for sh in (-W, W):
            if hi + sh < -margin or lo + sh > W + margin:
                continue
            d = ob.copy()
            d.location.x += sh
            scn.collection.objects.link(d)


# =========================================================== mesh bags
class Bag:
    """Collects geometry per material key into bmeshes, with a per-face random
    attribute 'rv' (constant per element) for shader variation."""

    def __init__(self, prefix="m"):
        self.prefix = prefix
        self.bms = {}
        self.rv = {}
        self.smooth = {}
        self._start = {}

    def bm(self, key, smooth=True):
        if key not in self.bms:
            self.bms[key] = bmesh.new()
            self.rv[key] = []
            self.smooth[key] = smooth
        return self.bms[key]

    def begin(self, key, smooth=True):
        b = self.bm(key, smooth)
        self._start[key] = len(b.faces)
        return b

    def end(self, key, val):
        b = self.bms[key]
        n = len(b.faces) - self._start.get(key, len(self.rv[key]))
        self.rv[key].extend([val] * (len(b.faces) - len(self.rv[key])))

    def build(self, mats, name=None, collection=None):
        obs = {}
        for key, b in self.bms.items():
            if len(b.faces) == 0:
                b.free()
                continue
            rv = self.rv[key]
            rv.extend([random.random()] * (len(b.faces) - len(rv)))
            me = bpy.data.meshes.new(f"{self.prefix}_{key}")
            b.to_mesh(me)
            b.free()
            attr = me.attributes.new("rv", "FLOAT", "FACE")
            attr.data.foreach_set("value", rv[:len(me.polygons)])
            if self.smooth[key]:
                me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
            ob = bpy.data.objects.new(f"{self.prefix}_{key}", me)
            (collection or bpy.context.scene.collection).objects.link(ob)
            if key in mats:
                me.materials.append(mats[key])
            obs[key] = ob
        self.bms = {}
        return obs


def jitter_verts(verts, amp, freq=1.5, seed=0.0):
    off = Vector((seed * 7.1, seed * 3.3, seed * 5.7))
    for v in verts:
        n = noise.noise_vector(v.co * freq + off)
        v.co += Vector(n) * amp


# =========================================================== materials
def _tc(nb):
    tc = nb.n("ShaderNodeTexCoord")
    return tc


def _attr(nb, name="rv"):
    a = nb.n("ShaderNodeAttribute")
    a.attribute_name = name
    a.attribute_type = "GEOMETRY"
    return a.outputs["Fac"]


def _noise(nb, vec, scale, detail=4.0, rough=0.55, dim="3D"):
    n = nb.n("ShaderNodeTexNoise")
    n.noise_dimensions = dim
    n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = detail
    n.inputs["Roughness"].default_value = rough
    nb.l(vec, n.inputs["Vector"])
    return n


def _bump(nb, height, strength, distance=0.05, normal=None):
    b = nb.n("ShaderNodeBump")
    b.inputs["Strength"].default_value = strength
    b.inputs["Distance"].default_value = distance
    nb.l(height, b.inputs["Height"])
    if normal is not None:
        nb.l(normal, b.inputs["Normal"])
    return b.outputs[0]


def _vec(nb, x, y, z):
    c = nb.n("ShaderNodeCombineXYZ")
    for i, v in enumerate((x, y, z)):
        if isinstance(v, (int, float)):
            c.inputs[i].default_value = v
        else:
            nb.l(v, c.inputs[i])
    return c.outputs[0]


def stone_mat(name, base="#6b7470", dark="#2c3433", moss="#3d5a2a", moss_amt=0.55,
              course=0.24, brick_w=0.55, bump=0.6, wet_z=None, scale=1.0, mortar=0.035):
    """Masonry: brick courses in object space (u = x + y), per-block tint,
    weathering noise, up-facing + damp moss, mortar bump."""
    mat = new_mat(name)
    nb = NB(mat)
    tc = _tc(nb)
    sep = nb.n("ShaderNodeSeparateXYZ")
    nb.l(tc.outputs["Object"], sep.inputs[0])
    u = nb.math("ADD", sep.outputs[0], nb.math("MULTIPLY", sep.outputs[1], 0.85))
    uv = _vec(nb, nb.math("MULTIPLY", u, 1.0 / scale), nb.math("MULTIPLY", sep.outputs[2], 1.0 / scale), 0)
    br = nb.n("ShaderNodeTexBrick")
    br.offset = 0.5
    br.squash = 1.0
    br.inputs["Color1"].default_value = (1, 1, 1, 1)
    br.inputs["Color2"].default_value = (0.55, 0.55, 0.55, 1)
    br.inputs["Mortar"].default_value = (0, 0, 0, 1)
    br.inputs["Scale"].default_value = 1.0
    br.inputs["Mortar Size"].default_value = mortar
    br.inputs["Mortar Smooth"].default_value = 0.6
    br.inputs["Bias"].default_value = 0.0
    br.inputs["Brick Width"].default_value = brick_w
    br.inputs["Row Height"].default_value = course
    nb.l(uv, br.inputs["Vector"])
    blocktone = nb.n("ShaderNodeSeparateColor")
    nb.l(br.outputs["Color"], blocktone.inputs[0])
    tone = blocktone.outputs[0]                                       # 0..1 per block
    mort = br.outputs["Fac"]                                          # 1 in mortar
    obj = tc.outputs["Object"]
    n1 = _noise(nb, obj, 1.6 / scale, 6, 0.6)
    n2 = _noise(nb, obj, 9.0 / scale, 4, 0.6)
    rv = _attr(nb)
    var = nb.math("ADD", nb.math("MULTIPLY", tone, 0.5), nb.math("MULTIPLY", n1.outputs["Fac"], 0.6))
    var = nb.math("ADD", var, nb.math("MULTIPLY", rv, 0.25))
    col = nb.ramp(var, [(0.3, hexcol(dark)), (0.75, hexcol(base)), (1.1, hexcol(base))])
    col = nb.mix_rgb(nb.math("MULTIPLY", mort, 0.75), col, hexcol("#141a19"))
    # streaks of grime running down
    sv = _vec(nb, nb.math("MULTIPLY", u, 6.0), nb.math("MULTIPLY", sep.outputs[2], 0.4), 0)
    st = _noise(nb, sv, 1.5, 3, 0.5)
    streak = nb.math("MULTIPLY", nb.math("SUBTRACT", st.outputs["Fac"], 0.45, clamp=True), 1.5)
    col = nb.mix_rgb(streak, col, hexcol("#1b2120"))
    # moss mask: facing up + noise + damp band
    geo = nb.n("ShaderNodeNewGeometry")
    nsep = nb.n("ShaderNodeSeparateXYZ")
    nb.l(geo.outputs["Normal"], nsep.inputs[0])
    up = nb.math("MULTIPLY", nb.math("SUBTRACT", nsep.outputs[2], 0.25, clamp=True), 2.2, clamp=True)
    mn = _noise(nb, obj, 2.4 / scale, 6, 0.65)
    patchy = nb.ramp(mn.outputs["Fac"], [(0.42, (0, 0, 0, 1)), (0.62, (1, 1, 1, 1))])
    mmask = nb.math("ADD", nb.math("MULTIPLY", up, 0.9), nb.math("MULTIPLY", patchy, 0.55 * moss_amt))
    mmask = nb.math("ADD", mmask, nb.math("MULTIPLY", mort, 0.35 * moss_amt))
    if wet_z is not None:
        damp = nb.math("LESS_THAN", sep.outputs[2], wet_z)
        mmask = nb.math("ADD", mmask, nb.math("MULTIPLY", damp, 0.4))
    mmask = nb.math("MULTIPLY", mmask, nb.math("MULTIPLY", patchy, moss_amt * 1.4), clamp=True)
    mcol = nb.mix_rgb(n2.outputs["Fac"], hexcol(moss), hexcol("#56703a"))
    col = nb.mix_rgb(mmask, col, mcol)
    p = nb.n("ShaderNodeBsdfPrincipled")
    nb.l(col, p.inputs["Base Color"])
    p.inputs["Roughness"].default_value = 0.88
    h = nb.math("ADD", nb.math("MULTIPLY", nb.math("SUBTRACT", 1.0, mort), 0.6),
                nb.math("MULTIPLY", n2.outputs["Fac"], 0.35))
    h = nb.math("ADD", h, nb.math("MULTIPLY", mmask, 0.25))
    nb.l(_bump(nb, h, bump, 0.04 * scale), p.inputs["Normal"])
    nb.finish(p.outputs[0])
    return mat


def bark_mat(name, base="#2d2a24", dark="#12110f", moss="#334a26", moss_amt=0.5):
    mat = new_mat(name)
    nb = NB(mat)
    tc = _tc(nb)
    obj = tc.outputs["Object"]
    sep = nb.n("ShaderNodeSeparateXYZ")
    nb.l(obj, sep.inputs[0])
    # vertical grooves: stretched noise
    sv = _vec(nb, nb.math("MULTIPLY", sep.outputs[0], 7.0), nb.math("MULTIPLY", sep.outputs[1], 7.0),
              nb.math("MULTIPLY", sep.outputs[2], 0.9))
    g = _noise(nb, sv, 2.5, 6, 0.6)
    n1 = _noise(nb, obj, 1.2, 4, 0.55)
    rv = _attr(nb)
    var = nb.math("ADD", nb.math("MULTIPLY", g.outputs["Fac"], 0.8), nb.math("MULTIPLY", rv, 0.25))
    col = nb.ramp(var, [(0.25, hexcol(dark)), (0.7, hexcol(base))])
    geo = nb.n("ShaderNodeNewGeometry")
    nsep = nb.n("ShaderNodeSeparateXYZ")
    nb.l(geo.outputs["Normal"], nsep.inputs[0])
    up = nb.math("MULTIPLY", nb.math("SUBTRACT", nsep.outputs[2], 0.1, clamp=True), 2.0, clamp=True)
    mm = nb.math("MULTIPLY", up, nb.ramp(n1.outputs["Fac"], [(0.4, (0, 0, 0, 1)), (0.6, (1, 1, 1, 1))]))
    mm = nb.math("MULTIPLY", mm, moss_amt * 1.6, clamp=True)
    col = nb.mix_rgb(mm, col, hexcol(moss))
    p = nb.n("ShaderNodeBsdfPrincipled")
    nb.l(col, p.inputs["Base Color"])
    p.inputs["Roughness"].default_value = 0.9
    nb.l(_bump(nb, g.outputs["Fac"], 0.8, 0.05), p.inputs["Normal"])
    nb.finish(p.outputs[0])
    return mat


def leaf_mat(name, a="#2f4a22", b="#4d6b2c", trans="#7aa043", trans_amt=0.35, rough=0.55, spec=0.4):
    mat = new_mat(name)
    nb = NB(mat)
    rv = _attr(nb)
    col = nb.ramp(rv, [(0.0, hexcol(a)), (1.0, hexcol(b))])
    p = nb.n("ShaderNodeBsdfPrincipled")
    nb.l(col, p.inputs["Base Color"])
    p.inputs["Roughness"].default_value = rough
    p.inputs["Specular IOR Level"].default_value = spec
    t = nb.n("ShaderNodeBsdfTranslucent")
    t.inputs[0].default_value = hexcol(trans)
    m = nb.n("ShaderNodeMixShader")
    m.inputs[0].default_value = trans_amt
    nb.l(p.outputs[0], m.inputs[1])
    nb.l(t.outputs[0], m.inputs[2])
    nb.finish(m.outputs[0])
    return mat


def matte_mat(name, col, rough=0.8, emit=None, emit_strength=0.0):
    mat = new_mat(name)
    nb = NB(mat)
    p = nb.n("ShaderNodeBsdfPrincipled")
    rv = _attr(nb)
    c = nb.mix_rgb(nb.math("MULTIPLY", rv, 0.5), hexcol(col), hexcol("#000000"))
    nb.l(c, p.inputs["Base Color"])
    p.inputs["Roughness"].default_value = rough
    if emit:
        p.inputs["Emission Color"].default_value = hexcol(emit)
        p.inputs["Emission Strength"].default_value = emit_strength
    nb.finish(p.outputs[0])
    return mat


def glow_mat(name, col="#ffc46b", strength=6.0, core="#fff1cf"):
    """Emissive with a hotter core variation per face (window panes, lantern glass)."""
    mat = new_mat(name)
    nb = NB(mat)
    rv = _attr(nb)
    c = nb.mix_rgb(rv, hexcol(col), hexcol(core))
    nb.finish(nb.emission(c, strength))
    return mat


def water_mat(name, base="#010304", rough=0.06, ripple=0.12, ripple_scale=1.2, period=None):
    mat = new_mat(name)
    nb = NB(mat)
    tc = _tc(nb)
    sep = nb.n("ShaderNodeSeparateXYZ")
    nb.l(tc.outputs["Object"], sep.inputs[0])
    # anisotropic ripples: stretched along X (seen at a grazing angle); periodic in X if `period`
    if period:
        th = nb.math("MULTIPLY", sep.outputs[0], 2 * math.pi / period)
        R = period / (2 * math.pi)
        cx = nb.math("MULTIPLY", nb.math("COSINE", th), R)
        cy = nb.math("MULTIPLY", nb.math("SINE", th), R)
        rv = _vec(nb, nb.math("MULTIPLY", cx, 0.35), nb.math("MULTIPLY", cy, 0.35), sep.outputs[1])
        pv = _vec(nb, cx, cy, sep.outputs[1])
    else:
        rv = _vec(nb, nb.math("MULTIPLY", sep.outputs[0], 0.35), sep.outputs[1], 0)
        pv = tc.outputs["Object"]
    n = _noise(nb, rv, ripple_scale, 3, 0.5)
    n2 = _noise(nb, pv, 0.25, 2, 0.5)
    p = nb.n("ShaderNodeBsdfPrincipled")
    p.inputs["Base Color"].default_value = hexcol(base)
    p.inputs["IOR"].default_value = 1.33
    rr = nb.math("ADD", rough, nb.math("MULTIPLY", n2.outputs["Fac"], rough * 1.5))
    nb.l(rr, p.inputs["Roughness"])
    nb.l(_bump(nb, n.outputs["Fac"], ripple, 0.1), p.inputs["Normal"])
    nb.finish(p.outputs[0])
    return mat


def fog_volume(name, x0, x1, y0, y1, z0, z1, W, color="#9fc3cc", dens=0.03, low=0.08,
               low_h=1.2, z_water=0.0, patch_scale=0.35, patch_amt=0.9, aniso=0.55,
               streak=True, emission=None, emission_strength=0.0, dens_h=4.0):
    """Box volume: thin base haze + dense low mist hugging z_water, with
    seamless (periodic in X, period W) patchy noise so mist forms banks."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((x0 if v.co.x < 0 else x1, y0 if v.co.y < 0 else y1, z0 if v.co.z < 0 else z1))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    ob["no_wrap"] = True
    bpy.context.scene.collection.objects.link(ob)
    mat = new_mat(name)
    nb = NB(mat)
    tc = _tc(nb)
    sep = nb.n("ShaderNodeSeparateXYZ")
    nb.l(tc.outputs["Object"], sep.inputs[0])
    th = nb.math("MULTIPLY", sep.outputs[0], 2 * math.pi / W)
    R = W / (2 * math.pi)
    # periodic coords: (R cos, R sin) for x; z stretched (flat banks); y as 4th dim
    pv = _vec(nb, nb.math("MULTIPLY", nb.math("COSINE", th), R), nb.math("MULTIPLY", nb.math("SINE", th), R),
              nb.math("MULTIPLY", sep.outputs[2], 3.2 if streak else 1.0))
    n = nb.n("ShaderNodeTexNoise")
    n.noise_dimensions = "4D"
    n.inputs["Scale"].default_value = patch_scale
    n.inputs["Detail"].default_value = 4
    n.inputs["Roughness"].default_value = 0.6
    nb.l(pv, n.inputs["Vector"])
    nb.l(nb.math("MULTIPLY", sep.outputs[1], patch_scale * 0.8), n.inputs["W"])
    patch = nb.ramp(n.outputs["Fac"], [(0.35, (1 - patch_amt,) * 3 + (1,)), (0.65, (1, 1, 1, 1)),
                                       (0.8, (1.6, 1.6, 1.6, 1))])
    hz = nb.math("SUBTRACT", sep.outputs[2], z_water)
    lowm = nb.math("EXPONENT", nb.math("MULTIPLY", nb.math("MAXIMUM", hz, 0.0), -1.0 / low_h))
    hif = nb.math("EXPONENT", nb.math("MULTIPLY", nb.math("MAXIMUM", hz, 0.0), -1.0 / dens_h))
    d = nb.math("ADD", nb.math("MULTIPLY", hif, dens), nb.math("MULTIPLY", lowm, low))
    d = nb.math("MULTIPLY", d, patch)
    d = nb.math("MULTIPLY", d, nb.math("GREATER_THAN", hz, -0.02))  # no fog under water
    v = nb.n("ShaderNodeVolumePrincipled")
    v.inputs["Color"].default_value = hexcol(color)
    v.inputs["Anisotropy"].default_value = aniso
    nb.l(d, v.inputs["Density"])
    if emission:
        # ambient sky-glow of the mist, proportional to density (aerial perspective)
        v.inputs["Emission Color"].default_value = hexcol(emission)
        nb.l(nb.math("MULTIPLY", d, emission_strength), v.inputs["Emission Strength"])
    nb.l(v.outputs[0], nb.out.inputs["Volume"])
    me.materials.append(mat)
    return ob


# =========================================================== geometry: basics
def box(bm, center, size, rot_z=0.0, rot=None):
    m = Matrix.Translation(Vector(center))
    if rot is not None:
        m = m @ rot.to_4x4()
    elif rot_z:
        m = m @ Matrix.Rotation(rot_z, 4, "Z")
    m = m @ Matrix.Diagonal((size[0], size[1], size[2], 1))
    return bmesh.ops.create_cube(bm, size=1.0, matrix=m)["verts"]


def lathe(bm, base, prof, segs=24, a0=0.0, a1=2 * math.pi, rfun=None, cap_top=False, cap_bot=False):
    """Revolve profile [(r, z)] about the vertical axis through base."""
    full = abs((a1 - a0) - 2 * math.pi) < 1e-6
    n_a = segs if full else segs + 1
    rings = []
    for (r, z) in prof:
        ring = []
        for k in range(n_a):
            a = a0 + (a1 - a0) * k / segs
            rr = r * (rfun(a, z) if rfun else 1.0)
            ring.append(bm.verts.new(Vector(base) + Vector((math.cos(a) * rr, math.sin(a) * rr, z))))
        rings.append(ring)
    for i in range(len(rings) - 1):
        A, B = rings[i], rings[i + 1]
        for k in range(segs):
            k2 = (k + 1) % n_a
            bm.faces.new((A[k], A[k2], B[k2], B[k]))
    if full and cap_top:
        bm.faces.new(list(reversed(rings[-1])))
    if full and cap_bot:
        bm.faces.new(rings[0])
    return rings


def prism(bm, pts2d, y0, y1, xform=None):
    """Extrude a 2-D polygon (x, z) between depths y0..y1 (closed solid)."""
    xform = xform or Matrix.Identity(4)
    f = [bm.verts.new(xform @ Vector((x, y0, z))) for x, z in pts2d]
    b = [bm.verts.new(xform @ Vector((x, y1, z))) for x, z in pts2d]
    n = len(pts2d)
    bm.faces.new(f)
    bm.faces.new(list(reversed(b)))
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((f[j], f[i], b[i], b[j]))
    return f + b


def arch_pt(t, r, e, add=0.0):
    """Point on a two-centred (pointed) arch of half-span r; e = centre offset
    (0 -> semicircle). t: 0 = right springer, 0.5 = apex, 1 = left springer.
    `add` offsets the radius (outer rings share the same centres)."""
    R = r + e + add
    tt = t if t <= 0.5 else 1 - t
    thmax = math.acos(max(-1.0, min(1.0, e / R)))
    th = tt / 0.5 * thmax
    x = -e + R * math.cos(th)
    z = R * math.sin(th)
    return (x if t <= 0.5 else -x, z)


def arch_outline(w, h_spring, n=16, pointed=0.0, z0=0.0):
    """Window/door outline: rectangle up to spring height + pointed arch."""
    r = w / 2
    e = pointed * w
    pts = [(-r, z0), (r, z0)]
    for i in range(n + 1):
        x, z = arch_pt(i / n, r, e)
        pts.append((x, z0 + h_spring + z))
    return pts


def pointed_voussoirs(bag, rnd, key, center, r, e, thick, depth, n=15, missing=(), gap=0.01,
                      keystone=1.15, sag=None, ymove=0.0, jit=0.012):
    """Arch ring of individual wedge blocks on a pointed arch."""
    c = Vector(center)
    for i in range(n):
        if i in missing:
            continue
        ta = i / n + gap
        tb = (i + 1) / n - gap
        th = thick * (keystone if i == n // 2 else 1.0) * rnd.uniform(0.95, 1.06)
        k = 3
        inner = [arch_pt(ta + (tb - ta) * j / k, r, e) for j in range(k + 1)]
        outer = [arch_pt(ta + (tb - ta) * j / k, r, e, th) for j in range(k, -1, -1)]
        M = Matrix.Translation(c + Vector((0, ymove, 0)))
        if sag and i in sag:
            dz, rot = sag[i]
            M = M @ Matrix.Translation((0, 0, dz)) @ Matrix.Rotation(rot, 4, "Y")
        b = bag.begin(key)
        vs = prism(b, inner + outer, -depth / 2, depth / 2, M)
        jitter_verts(vs, jit, 4.0, i + c.x)
        bag.end(key, rnd.random())


def pinnacle(bag, rnd, key, base, w, h, broken=False):
    """Gothic pinnacle: square shaft with gablets + tall 4-sided spire, finial."""
    b = bag.begin(key)
    B = Vector(base)
    box(b, B + Vector((0, 0, h * 0.2)), (w, w, h * 0.4))
    box(b, B + Vector((0, 0, h * 0.41)), (w * 1.18, w * 1.18, h * 0.03))
    if not broken:
        lathe(b, B + Vector((0, 0, h * 0.42)), [(w * 0.62, 0), (w * 0.05, h * 0.55), (0.0, h * 0.58)], segs=4,
              a0=math.pi / 4, a1=math.pi / 4 + 2 * math.pi, cap_bot=True)
        # crockets: little leaf knobs up the spire edges
        for j in range(1, 5):
            t = j / 5.5
            for q in range(4):
                a = math.pi / 4 + q * math.pi / 2
                rr = w * 0.62 * (1 - t) + 0.02
                p = B + Vector((math.cos(a) * rr, math.sin(a) * rr, h * 0.42 + h * 0.55 * t))
                vs = box(b, p, (w * 0.14, w * 0.14, w * 0.14))
                jitter_verts(vs, w * 0.04, 6, j * 4 + q)
        lathe(b, B + Vector((0, 0, h * 0.98)), [(0.0, 0), (w * 0.12, w * 0.1), (w * 0.08, w * 0.25), (0, w * 0.3)],
              segs=6)
    else:
        vs = lathe(b, B + Vector((0, 0, h * 0.42)), [(w * 0.62, 0), (w * 0.35, h * 0.22)], segs=4,
                   a0=math.pi / 4, a1=math.pi / 4 + 2 * math.pi, cap_bot=True, cap_top=True)
    bag.end(key, rnd.random())


def tube(bm, pts, radii, ring=8, bark=0.1, cap=True, seed=0.0, lobes=0, lobe_amp=0.0, lobe_decay=6.0):
    """Swept tube with bark noise and optional buttress lobes near the base."""
    if len(pts) < 2:
        return
    rings = []
    tan = (pts[1] - pts[0]).normalized()
    a_ = Vector((0, 1, 0)) if abs(tan.y) < 0.9 else Vector((1, 0, 0))
    nrm = tan.cross(a_).normalized()
    L = sum((pts[i + 1] - pts[i]).length for i in range(len(pts) - 1)) or 1
    acc = 0.0
    for i, p in enumerate(pts):
        if i > 0:
            acc += (pts[i] - pts[i - 1]).length
            nt = (pts[min(i + 1, len(pts) - 1)] - pts[i - 1]).normalized()
            axis = tan.cross(nt)
            if axis.length > 1e-6:
                nrm = Matrix.Rotation(tan.angle(nt), 3, axis.normalized()) @ nrm
            tan = nt
        bin_ = tan.cross(nrm)
        t = acc / L
        verts = []
        for k in range(ring):
            a = 2 * math.pi * k / ring
            d = nrm * math.cos(a) + bin_ * math.sin(a)
            q = p + d * radii[i]
            b = 1.0 + bark * noise.noise(q * 5.0 + Vector((seed, 0, 0))) \
                + bark * 0.5 * math.sin(a * 3 + p.z * 1.7 + seed)
            if lobes:
                b *= 1 + lobe_amp * max(0.0, math.cos(a * lobes + seed)) ** 2 * math.exp(-t * lobe_decay)
            verts.append(bm.verts.new(p + d * radii[i] * b))
        rings.append(verts)
    for i in range(len(rings) - 1):
        A, B = rings[i], rings[i + 1]
        for k in range(ring):
            bm.faces.new((A[k], A[(k + 1) % ring], B[(k + 1) % ring], B[k]))
    if cap:
        tip = bm.verts.new(pts[-1] + tan * radii[-1] * 0.8)
        for k in range(ring):
            bm.faces.new((rings[-1][k], rings[-1][(k + 1) % ring], tip))


def bezier_pts(p0, p1, p2, p3, n):
    out = []
    for i in range(n + 1):
        t = i / n
        a = (1 - t) ** 3
        b = 3 * (1 - t) ** 2 * t
        c = 3 * (1 - t) * t * t
        d = t ** 3
        out.append(p0 * a + p1 * b + p2 * c + p3 * d)
    return out


# =========================================================== leaves / cards
IVY = [(0, 0), (0.22, 0.08), (0.48, 0.3), (0.34, 0.42), (0.36, 0.64), (0.14, 0.7), (0, 1.0),
       (-0.14, 0.7), (-0.36, 0.64), (-0.34, 0.42), (-0.48, 0.3), (-0.22, 0.08)]
OVAL = [(0, 0), (0.28, 0.25), (0.34, 0.6), (0.18, 0.88), (0, 1.0), (-0.18, 0.88), (-0.34, 0.6), (-0.28, 0.25)]
LANCE = [(0, 0), (0.12, 0.2), (0.14, 0.55), (0.06, 0.85), (0, 1.0), (-0.06, 0.85), (-0.14, 0.55), (-0.12, 0.2)]
BLADE = [(0, 0), (0.08, 0.3), (0, 1.0), (-0.08, 0.3)]


def card(bm, pos, normal, up, size, prof=OVAL, aspect=1.0, cup=0.0):
    side = up.cross(normal)
    if side.length < 1e-4:
        side = Vector((1, 0, 0))
    side.normalize()
    fwd = normal.cross(side).normalized()
    vs = []
    for sx, sy in prof:
        q = pos + side * (sx * size * aspect) + fwd * (sy * size) + normal * (cup * size * (sx * sx) * 2)
        vs.append(bm.verts.new(q))
    try:
        return bm.faces.new(vs)
    except ValueError:
        return None


def rand_dir(rnd, sy=1.0):
    return Vector((rnd.gauss(0, 1), rnd.gauss(0, 1) * sy, rnd.gauss(0, 1))).normalized()


# =========================================================== ivy
class SurfaceBVH:
    def __init__(self, obs):
        bm = bmesh.new()
        dg = bpy.context.evaluated_depsgraph_get()
        for ob in obs:
            me = ob.evaluated_get(dg).to_mesh()
            tmp = bmesh.new()
            tmp.from_mesh(me)
            tmp.transform(ob.matrix_world)
            me2 = bpy.data.meshes.new("tmp")
            tmp.to_mesh(me2)
            tmp.free()
            bm.from_mesh(me2)
            bpy.data.meshes.remove(me2)
            ob.evaluated_get(dg).to_mesh_clear()
        self.tree = BVHTree.FromBMesh(bm)
        bm.free()

    def nearest(self, p):
        return self.tree.find_nearest(p)

    def ray(self, o, d, dist=10):
        return self.tree.ray_cast(o, d, dist)


def ivy_crawl(bag, rnd, surf, start, steps=40, step=0.08, up_bias=0.5, leaf=0.09, density=1.4,
              branch=0.08, depth=0, wander=0.5, stem_key="ivystem", leaf_key="ivy", face_cam=0.45,
              hang=False, max_gap=0.35, off=0.025):
    """Grow an ivy strand over `surf` (SurfaceBVH). Hanging strands fall with
    gravity and only hug the wall when they touch it."""
    p = Vector(start)
    d = Vector((rnd.uniform(-1, 1), 0, -1.0 if hang else 1.0)).normalized()
    pts = []
    radii = []
    lb = bag.bm(leaf_key)
    for i in range(steps):
        loc, nrm, _, dist = surf.nearest(p)
        if loc is None:
            break
        if not hang:
            if dist > max_gap:
                break
            p = loc + nrm * off
        else:
            if dist < off:
                p = loc + nrm * off
        pts.append(p.copy())
        radii.append(0.012 * (1 - i / steps) + 0.004)
        n_here = nrm if (loc is not None and dist < 0.3) else Vector((0, -1, 0))
        k = int(density + rnd.random())
        for _ in range(k):
            ln = (n_here * (1 - face_cam) + Vector((0, -1, 0)) * face_cam + rand_dir(rnd) * 0.45).normalized()
            lu = (Vector((0, 0, -1)) * 0.6 + rand_dir(rnd)).normalized()
            if abs(lu.dot(ln)) > 0.95:
                lu = Vector((1, 0, 0))
            pos = p + n_here * rnd.uniform(0.0, 0.05) + rand_dir(rnd) * leaf * 0.5
            sz = leaf * rnd.uniform(0.6, 1.25) * (1.0 if not hang else (0.75 + 0.5 * (1 - i / steps)))
            bag.begin(leaf_key)
            card(lb, pos, ln, lu, sz, IVY, cup=0.08)
            bag.end(leaf_key, rnd.random())
        # direction update
        if hang:
            g = Vector((0, 0, -1))
            d = (d * 0.6 + g * 0.6 + Vector((rnd.gauss(0, 1), rnd.gauss(0, 0.3), 0)) * 0.18).normalized()
        else:
            tang = d - nrm * d.dot(nrm)
            upt = UP - nrm * UP.dot(nrm)
            d = (tang * 0.8 + upt * up_bias + rand_dir(rnd) * wander).normalized()
        p = p + d * step * rnd.uniform(0.7, 1.2)
        if depth < 2 and rnd.random() < branch:
            ivy_crawl(bag, rnd, surf, p, int(steps * 0.5), step, up_bias, leaf * 0.9, density, branch * 0.6,
                      depth + 1, wander, stem_key, leaf_key, face_cam, hang, max_gap, off)
    if len(pts) > 2:
        tube(bag.bm(stem_key), pts, radii, ring=4, bark=0.0, cap=False)


# =========================================================== hanging moss
def spanish_moss(bm, rnd, start, length, strands=None, width=0.035, sway=0.08):
    """Clump of thin ragged ribbons hanging from a branch."""
    strands = strands or rnd.randint(6, 14)
    for s in range(strands):
        p0 = Vector(start) + Vector((rnd.gauss(0, width * 1.5), rnd.gauss(0, width), rnd.uniform(-0.03, 0.02)))
        L = length * rnd.uniform(0.35, 1.0)
        n = max(4, int(L / 0.07))
        ph = rnd.uniform(0, 6.28)
        w0 = width * rnd.uniform(0.25, 0.7)
        prev = None
        side = Vector((math.cos(rnd.uniform(-0.6, 0.6)), math.sin(rnd.uniform(-0.6, 0.6)), 0))
        for i in range(n + 1):
            t = i / n
            q = p0 + Vector((math.sin(t * 4.0 + ph) * sway * t, 0, -L * t))
            w = w0 * (1 - t) ** 0.6 * (0.6 + 0.4 * abs(math.sin(t * 17 + ph))) + 0.003
            l = bm.verts.new(q - side * w)
            r = bm.verts.new(q + side * w)
            if prev:
                bm.faces.new((prev[0], prev[1], r, l))
            prev = (l, r)


# =========================================================== trees
TREE_STYLE = dict(seg=0.22, wiggle=0.2, photo=-0.02, droop=0.1, taper=0.5, depth=3, min_r=0.012,
                  children=(1, 3), child_from=0.35, spread=(0.5, 1.2), len_ratio=(0.5, 0.8), r_ratio=0.6)


def grow(rnd, start, direction, length, radius, depth, P, out_branches, out_tips):
    seg = max(3, int(length / P["seg"]))
    pts = [start.copy()]
    radii = [radius]
    d = direction.normalized()
    p = start.copy()
    for i in range(seg):
        jit = Vector((rnd.gauss(0, 1), rnd.gauss(0, 0.35), rnd.gauss(0, 1))) * P["wiggle"]
        d = (d + jit + UP * P["photo"] + Vector((0, 0, -1)) * P["droop"] * (1 - depth / (P["depth"] + 1))).normalized()
        p = p + d * (length / seg)
        pts.append(p.copy())
        radii.append(radius * (1 - (i + 1) / seg * (1 - P["taper"])))
    out_branches.append((pts, radii, depth))
    if depth <= 0 or radius < P["min_r"]:
        out_tips.append((p, d, radius))
        return
    n_child = rnd.randint(*P["children"])
    for c in range(n_child):
        t = rnd.uniform(P["child_from"], 1.0) if c < n_child - 1 else 1.0
        idx = min(len(pts) - 1, max(1, int(t * seg)))
        side = 1 if (c % 2 == 0) else -1
        if rnd.random() < 0.3:
            side = -side
        ang = side * rnd.uniform(*P["spread"])
        rot = Matrix.Rotation(ang, 3, Vector((0, 1, 0))) @ Matrix.Rotation(rnd.uniform(-0.4, 0.4), 3, Vector((1, 0, 0)))
        grow(rnd, pts[idx], rot @ d, length * rnd.uniform(*P["len_ratio"]), radii[idx] * P["r_ratio"],
             depth - 1, P, out_branches, out_tips)
    if rnd.random() < 0.5:
        out_tips.append((p, d, radius))


def swamp_tree(bag, rnd, base, height, lean=0.0, moss=1.0, leaves=1.0, stilts=0, style=None,
               wood="bark", moss_key="moss", leaf_key="treeleaf", trunk_frac=0.45, r0=None,
               leaf_size=None, moss_len=1.0, buttress=0.9, moss_w=None, moss_minz=-1e9):
    """Gnarled swamp cypress / mangrove: buttressed flaring trunk, optional
    arching stilt roots into the water, crooked sideways boughs, sparse leaf
    sprays, and lots of hanging moss."""
    P = dict(TREE_STYLE, **(style or {}))
    base = Vector(base)
    r0 = r0 or height * 0.05
    bw = bag.bm(wood)
    # trunk as an explicit crooked spline
    tl = height * trunk_frac
    n = 10
    pts, rr = [], []
    ph = rnd.uniform(0, 6)
    for i in range(n + 1):
        t = i / n
        x = math.sin(lean) * tl * t + math.sin(t * 3.2 + ph) * height * 0.025
        pts.append(base + Vector((x, math.sin(t * 2.1 + ph) * 0.1, -0.4 + t * (tl + 0.4))))
        rr.append(r0 * (1 + 1.3 * math.exp(-t * 7)) * (1 - 0.35 * t))
    bag.begin(wood)
    tube(bw, pts, rr, ring=12, bark=0.12, seed=ph, lobes=5, lobe_amp=buttress, cap=False)
    bag.end(wood, rnd.random())
    branches, tips = [], []
    top = pts[-1]
    d0 = (pts[-1] - pts[-3]).normalized()
    for k in range(rnd.randint(3, 4)):
        side = 1 if k % 2 == 0 else -1
        ang = side * rnd.uniform(0.5, 1.15)
        sd = (Matrix.Rotation(ang, 3, Vector((0, 1, 0))) @ d0)
        sd.y += rnd.uniform(-0.4, 0.4)
        start = pts[rnd.randint(n - 3, n)]
        grow(rnd, start, sd, height * rnd.uniform(0.28, 0.42), rr[-1] * 0.75, P["depth"], P, branches, tips)
    for bp, br, dep in branches:
        bag.begin(wood)
        tube(bw, bp, br, ring=7 if br[0] > 0.05 else 4, bark=0.15, seed=rnd.random() * 9)
        bag.end(wood, rnd.random())
    # stilt roots
    for i in range(stilts):
        side = -1 if i % 2 else 1
        h0 = rnd.uniform(0.04, 0.13) * height
        p = base + Vector((0, 0, h0))
        dd = Vector((side * rnd.uniform(0.5, 1.0), rnd.uniform(-0.6, 0.6), rnd.uniform(-0.25, 0.15))).normalized()
        rp, rrr = [], []
        rad = r0 * rnd.uniform(0.25, 0.4)
        stepl = height * rnd.uniform(0.022, 0.036)
        for k in range(12):
            rp.append(p.copy())
            rrr.append(rad * (1 - 0.4 * k / 12))
            dd = (dd + Vector((0, 0, -0.22))).normalized()
            p = p + dd * stepl
            if p.z < base.z - 0.3:
                break
        rp.append(p + Vector((0, 0, -0.3)))
        rrr.append(rad * 0.5)
        bag.begin(wood)
        tube(bw, rp, rrr, ring=6, bark=0.12, seed=i)
        bag.end(wood, rnd.random())
    # leaf sprays (sparse, drooping) at tips
    if leaves > 0:
        lb = bag.bm(leaf_key)
        ls = leaf_size or height * 0.03
        for (p, d, r) in tips:
            for _ in range(int(30 * leaves)):
                q = p + Vector((rnd.gauss(0, 1), rnd.gauss(0, 0.6), rnd.gauss(0, 0.5))) * height * 0.04
                q.z -= abs(rnd.gauss(0, 1)) * height * 0.03
                nrm = (Vector((0, -1, 0)) * 0.4 + rand_dir(rnd)).normalized()
                bag.begin(leaf_key)
                card(lb, q, nrm, (Vector((0, 0, -1)) + rand_dir(rnd) * 0.6).normalized(), ls * rnd.uniform(0.6, 1.3),
                     LANCE, aspect=1.4)
                bag.end(leaf_key, rnd.random())
    # hanging moss along boughs
    if moss > 0:
        mb = bag.bm(moss_key)
        for bp, br, dep in branches:
            for j in range(1, len(bp), 2):
                if rnd.random() < 0.45 * moss and br[j] < r0 * 0.9 and bp[j].z > moss_minz:
                    bag.begin(moss_key)
                    spanish_moss(mb, rnd, bp[j] - Vector((0, 0, br[j] * 0.6)),
                                 height * rnd.uniform(0.06, 0.22) * moss_len, width=moss_w or height * 0.0045,
                                 strands=rnd.randint(8, 18))
                    bag.end(moss_key, rnd.random())
    return pts, branches, tips


# =========================================================== reeds / water plants
def reed(bm, rnd, base, h, lean=None, w=None, bend=0.25):
    lean = rnd.uniform(-0.3, 0.3) if lean is None else lean
    w = w or h * rnd.uniform(0.012, 0.022)
    n = 6
    prev = None
    sd = Vector((math.cos(rnd.uniform(-0.8, 0.8)), math.sin(rnd.uniform(-0.8, 0.8)), 0))
    for i in range(n + 1):
        t = i / n
        q = Vector(base) + Vector((lean * h * t + bend * lean * h * t * t, 0, h * t - bend * abs(lean) * h * t ** 3))
        ww = w * (1 - t) ** 0.7 + 0.001
        if i == n:
            tip = bm.verts.new(q)
            bm.faces.new((prev[0], prev[1], tip))
        else:
            l, r = bm.verts.new(q - sd * ww), bm.verts.new(q + sd * ww)
            if prev:
                bm.faces.new((prev[0], prev[1], r, l))
            prev = (l, r)


def cattail(bag, rnd, base, h, stem_key="reed", head_key="cattail"):
    lean = rnd.uniform(-0.12, 0.12)
    pts = [Vector(base) + Vector((lean * h * (i / 6) ** 1.5, 0, h * i / 6)) for i in range(7)]
    tube(bag.bm(stem_key), pts, [h * 0.008] * 7, ring=4, bark=0.0, cap=True)
    t0 = pts[-2] + (pts[-1] - pts[-2]) * 0.1
    hp = [t0 + (pts[-1] - pts[-2]).normalized() * h * 0.11 * i / 4 for i in range(5)]
    bag.begin(head_key)
    tube(bag.bm(head_key), hp, [h * 0.022, h * 0.03, h * 0.03, h * 0.028, h * 0.012], ring=7, bark=0.05, cap=True)
    bag.end(head_key, rnd.random())


def reed_clump(bag, rnd, base, h, n=20, spread=0.4, cattails=2, key="reed"):
    bm = bag.bm(key)
    for _ in range(n):
        b = Vector(base) + Vector((rnd.gauss(0, spread), rnd.gauss(0, spread * 0.6), -0.05))
        bag.begin(key)
        reed(bm, rnd, b, h * rnd.uniform(0.45, 1.0), lean=rnd.gauss(0, 0.18) + (b.x - base[0]) * 0.25)
        bag.end(key, rnd.random())
    for _ in range(cattails):
        b = Vector(base) + Vector((rnd.gauss(0, spread * 0.5), rnd.gauss(0, spread * 0.3), -0.05))
        cattail(bag, rnd, b, h * rnd.uniform(0.85, 1.2))


def lily_pad(bm, rnd, center, r, segs=18):
    c = Vector(center)
    notch = rnd.uniform(0, 6.28)
    vs = [bm.verts.new(c)]
    ring = []
    for k in range(segs + 1):
        a = notch + 0.25 + (2 * math.pi - 0.5) * k / segs
        rr = r * (1 + 0.05 * math.sin(a * 5))
        ring.append(bm.verts.new(c + Vector((math.cos(a) * rr, math.sin(a) * rr * 0.98, 0.004 * math.sin(a * 3)))))
    for k in range(segs):
        bm.faces.new((vs[0], ring[k], ring[k + 1]))


# =========================================================== architecture
def tower_shell(bm, center, r_out, wall, z0, z1, segs=40, top_fn=None, rnoise=0.02, seed=0.0, nz=None):
    """Cylindrical masonry shell between z0..z1 with a broken (stepped) top
    given by top_fn(angle) -> height, real wall thickness at the break."""
    c = Vector((center[0], center[1], 0.0))
    nz = nz or max(2, int((z1 - z0) / 0.25))
    tops = [min(z1, top_fn(2 * math.pi * k / segs)) if top_fn else z1 for k in range(segs)]
    outer, inner = [], []
    for k in range(segs):
        a = 2 * math.pi * k / segs
        co, si = math.cos(a), math.sin(a)
        oc, ic = [], []
        for j in range(nz + 1):
            z = z0 + (tops[k] - z0) * j / nz
            rn = 1 + rnoise * noise.noise(Vector((co * 2, si * 2, z * 1.3 + seed)))
            oc.append(bm.verts.new(c + Vector((co * r_out * rn, si * r_out * rn, z))))
            ic.append(bm.verts.new(c + Vector((co * (r_out - wall), si * (r_out - wall), z))))
        outer.append(oc)
        inner.append(ic)
    for k in range(segs):
        k2 = (k + 1) % segs
        for j in range(nz):
            bm.faces.new((outer[k][j], outer[k2][j], outer[k2][j + 1], outer[k][j + 1]))
            bm.faces.new((inner[k][j + 1], inner[k2][j + 1], inner[k2][j], inner[k][j]))
        bm.faces.new((outer[k][nz], outer[k2][nz], inner[k2][nz], inner[k][nz]))
        bm.faces.new((inner[k][0], inner[k2][0], outer[k2][0], outer[k][0]))


def stepped_top(rnd, base_h, drop, course=0.24, lumps=3, seed=0.0, keep=(0.0, 0.0)):
    """Broken top profile: smooth noisy height quantised to stone courses."""
    ph = [rnd.uniform(0, 6.28) for _ in range(3)]

    def f(a):
        n = (0.5 * math.sin(a * 1 + ph[0]) + 0.3 * math.sin(a * lumps + ph[1]) + 0.2 * math.sin(a * 7 + ph[2]))
        h = base_h - drop * (0.5 - 0.5 * n)
        return math.floor(h / course) * course
    return f


def column(bag, rnd, key, base, h, r, broken=None, flutes=12, cap=True, plinth=True):
    """Classical column: plinth, torus base, fluted shaft, capital; optional
    broken (slanted, jagged) top."""
    b = bag.begin(key)
    B = Vector(base)
    if plinth:
        box(b, B + Vector((0, 0, r * 0.35)), (r * 2.7, r * 2.7, r * 0.7))
        lathe(b, B + Vector((0, 0, r * 0.7)), [(r * 1.25, 0), (r * 1.3, r * 0.15), (r * 1.15, r * 0.32),
                                                (r * 1.05, r * 0.45)], segs=20, cap_top=False, cap_bot=True)
        z = r * 1.15
    else:
        z = 0
    shaft_h = h - z - (r * 1.2 if (cap and broken is None) else 0)
    top = shaft_h if broken is None else broken
    nseg = max(3, int(top / 0.3))
    prof = []
    for i in range(nseg + 1):
        t = i / nseg
        prof.append((r * (1.0 - 0.12 * t + 0.04 * math.sin(t * 3.1)), z + top * t))
    lathe(b, B, prof, segs=24, rfun=lambda a, zz: 1 + 0.04 * math.cos(a * flutes), cap_top=True)
    if broken is not None:
        # jagged crown chunk to break the clean cut
        vs = box(b, B + Vector((rnd.uniform(-0.3, 0.3) * r, 0, z + top + r * 0.12)), (r * 1.4, r * 1.6, r * 0.5),
                 rot=Matrix.Rotation(rnd.uniform(-0.4, 0.4), 3, "Y") @ Matrix.Rotation(rnd.uniform(0, 1), 3, "Z"))
        jitter_verts(vs, r * 0.25, 3.0, rnd.random() * 10)
    elif cap:
        zc = z + shaft_h
        lathe(b, B, [(r * 0.95, zc), (r * 1.1, zc + r * 0.15), (r * 1.15, zc + r * 0.35), (r * 1.45, zc + r * 0.75),
                     (r * 1.5, zc + r * 0.85)], segs=20)
        box(b, B + Vector((0, 0, zc + r * 1.0)), (r * 3.0, r * 3.0, r * 0.35))
    bag.end(key, rnd.random())


def balustrade(bag, rnd, key, x0, x1, y, z, h=0.9, spacing=0.26, broken=(), rail_d=0.3):
    """Stone balustrade: plinth rail, lathe-turned vase balusters, top rail.
    `broken` = list of (xa, xb) gaps (top rail missing, balusters fallen)."""
    def in_gap(x):
        return any(a <= x <= b for a, b in broken)
    b = bag.begin(key)
    L = x1 - x0
    box(b, ((x0 + x1) / 2, y, z + 0.09), (L, rail_d * 1.15, 0.18))
    prof = [(0.06, 0), (0.075, 0.03), (0.05, 0.08), (0.06, 0.16), (0.1, 0.32), (0.105, 0.42), (0.07, 0.55),
            (0.045, 0.62), (0.06, 0.66), (0.075, 0.7)]
    k = int(L / spacing)
    for i in range(k + 1):
        x = x0 + spacing * 0.5 + i * spacing
        if x > x1 - spacing * 0.3:
            break
        if in_gap(x) and rnd.random() < 0.75:
            continue
        sc = (h - 0.32) / 0.7
        lathe(b, (x, y, z + 0.18), [(r * sc, zz * sc) for r, zz in prof], segs=12, cap_top=True)
    # top rail in pieces around gaps
    segs = [(x0, x1)]
    for ga, gb in broken:
        new = []
        for a, bb in segs:
            if gb <= a or ga >= bb:
                new.append((a, bb))
            else:
                if ga > a:
                    new.append((a, ga))
                if gb < bb:
                    new.append((gb, bb))
        segs = new
    for a, bb in segs:
        vs = box(b, ((a + bb) / 2, y, z + h - 0.07), (bb - a, rail_d, 0.14))
        jitter_verts(vs, 0.01, 3, a)
        box(b, ((a + bb) / 2, y, z + h + 0.01), (bb - a - 0.02, rail_d * 0.8, 0.04))
    bag.end(key, rnd.random())


# =========================================================== environment pieces
def water_plane(name, x0, x1, y0, y1, z, fade=None, base="#010304", rough=0.05, ripple=0.1, period=None):
    bm = bmesh.new()
    vs = [bm.verts.new((x0, y0, z)), bm.verts.new((x1, y0, z)), bm.verts.new((x1, y1, z)), bm.verts.new((x0, y1, z))]
    bm.faces.new(vs)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    ob["no_wrap"] = True
    bpy.context.scene.collection.objects.link(ob)
    mat = water_mat(name, base=base, rough=rough, ripple=ripple, period=period)
    if fade:
        nt = mat.node_tree
        out = [n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"][0]
        surf = out.inputs["Surface"].links[0].from_socket
        tc = nt.nodes.new("ShaderNodeTexCoord")
        sp = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(tc.outputs["Object"], sp.inputs[0])
        mr = nt.nodes.new("ShaderNodeMapRange")
        mr.inputs["From Min"].default_value = fade[0]
        mr.inputs["From Max"].default_value = fade[1]
        nt.links.new(sp.outputs[1], mr.inputs["Value"])
        tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        mx = nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(mr.outputs[0], mx.inputs[0])
        nt.links.new(surf, mx.inputs[1])
        nt.links.new(tr.outputs[0], mx.inputs[2])
        nt.links.new(mx.outputs[0], out.inputs["Surface"])
    me.materials.append(mat)
    return ob


def gobo(name, x0, x1, y0, y1, z, W, scale=0.25, th=0.5, stretch=2.5):
    """Invisible cloud-shadow plane high above: breaks the moonlight into shafts."""
    bm = bmesh.new()
    vs = [bm.verts.new((x0, y0, z)), bm.verts.new((x1, y0, z)), bm.verts.new((x1, y1, z)), bm.verts.new((x0, y1, z))]
    bm.faces.new(vs)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    ob["no_wrap"] = True
    ob.visible_camera = False
    ob.visible_glossy = False
    ob.visible_diffuse = False
    ob.visible_transmission = False
    bpy.context.scene.collection.objects.link(ob)
    mat = new_mat(name)
    nb = NB(mat)
    tc = _tc(nb)
    sep = nb.n("ShaderNodeSeparateXYZ")
    nb.l(tc.outputs["Object"], sep.inputs[0])
    thx = nb.math("MULTIPLY", sep.outputs[0], 2 * math.pi / W)
    R = W / (2 * math.pi)
    pv = _vec(nb, nb.math("MULTIPLY", nb.math("COSINE", thx), R / stretch),
              nb.math("MULTIPLY", nb.math("SINE", thx), R / stretch), sep.outputs[1])
    n = _noise(nb, pv, scale, 5, 0.6)
    m = nb.n("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP")
    nb.l(n.outputs["Fac"], m.inputs["Value"])
    m.inputs["From Min"].default_value = th - 0.03
    m.inputs["From Max"].default_value = th + 0.03
    tr = nb.n("ShaderNodeBsdfTransparent")
    df = nb.n("ShaderNodeBsdfDiffuse")
    df.inputs[0].default_value = (0, 0, 0, 1)
    mx = nb.n("ShaderNodeMixShader")
    nb.l(m.outputs[0], mx.inputs[0])
    nb.l(tr.outputs[0], mx.inputs[1])
    nb.l(df.outputs[0], mx.inputs[2])
    nb.finish(mx.outputs[0])
    me.materials.append(mat)
    return ob


def islet(bag, rnd, key, center, rx, ry, h, subdiv=3, rough=0.3):
    """Low rocky mound rising from the water (flattened, noise-displaced)."""
    b = bag.begin(key)
    res = bmesh.ops.create_icosphere(b, subdivisions=subdiv, radius=1.0)
    off = Vector((rnd.uniform(0, 99), rnd.uniform(0, 99), rnd.uniform(0, 99)))
    c = Vector(center)
    for v in res["verts"]:
        d = v.co.copy()
        n = noise.fractal(d * 1.8 + off, 0.6, 2.0, 5)
        z = d.z * h if d.z > 0 else d.z * h * 0.4
        v.co = c + Vector((d.x * rx * (1 + rough * n), d.y * ry * (1 + rough * n), z * (1 + rough * 1.5 * n)))
    bag.end(key, rnd.random())


def fireflies(bag, rnd, key, n, x0, x1, y0, y1, z0, z1, r=0.018):
    b = bag.bm(key)
    for _ in range(n):
        p = Vector((rnd.uniform(x0, x1), rnd.uniform(y0, y1), rnd.uniform(z0, z1)))
        bag.begin(key)
        bmesh.ops.create_icosphere(b, subdivisions=1, radius=r * rnd.uniform(0.6, 1.4), matrix=Matrix.Translation(p))
        bag.end(key, rnd.random())


def hide_from(ob, camera=None, glossy=None, shadow=None):
    if camera is not None:
        ob.visible_camera = camera
    if glossy is not None:
        ob.visible_glossy = glossy
    if shadow is not None:
        ob.visible_shadow = shadow


def lantern(bag, rnd, pos, s=1.0, iron="iron", glass="lampglow", hang=True):
    """Hexagonal iron lantern (cap, ring, cage bars, glowing glass core).
    pos = top hook point. Returns the centre of the flame."""
    P = Vector(pos)
    b = bag.begin(iron)
    # hook ring
    lathe(b, P + Vector((0, 0, -0.04 * s)), [(0.03 * s, -0.01 * s), (0.035 * s, 0.0), (0.03 * s, 0.01 * s)], segs=8)
    top = P + Vector((0, 0, -0.06 * s))
    # cap: little roof with flared rim
    lathe(b, top, [(0.0, 0.0), (0.03 * s, -0.01 * s), (0.11 * s, -0.08 * s), (0.15 * s, -0.11 * s),
                   (0.12 * s, -0.12 * s)], segs=6)
    zc = top.z - 0.12 * s
    hgt = 0.24 * s
    for k in range(6):
        a = 2 * math.pi * k / 6 + math.pi / 6
        p = Vector((P.x + math.cos(a) * 0.1 * s, P.y + math.sin(a) * 0.1 * s, zc - hgt / 2))
        box(b, p, (0.016 * s, 0.016 * s, hgt))
    lathe(b, Vector((P.x, P.y, zc - hgt)), [(0.12 * s, 0.0), (0.12 * s, 0.025 * s), (0.04 * s, -0.04 * s),
                                           (0.0, -0.06 * s)], segs=6)
    bag.end(iron, 0.3)
    g = bag.begin(glass)
    lathe(g, Vector((P.x, P.y, zc - hgt + 0.01 * s)), [(0.075 * s, 0.0), (0.085 * s, hgt * 0.5), (0.075 * s, hgt - 0.02 * s)],
          segs=6, cap_top=True, cap_bot=True)
    bag.end(glass, rnd.random())
    return Vector((P.x, P.y, zc - hgt * 0.5))


def chain(bag, a, b, n=None, key="iron", r=0.008):
    a, b = Vector(a), Vector(b)
    n = n or max(2, int((a - b).length / 0.05))
    pts = []
    for i in range(n + 1):
        t = i / n
        p = a.lerp(b, t)
        p.z -= math.sin(t * math.pi) * 0.02 * (a - b).length
        pts.append(p)
    tube(bag.bm(key), pts, [r] * len(pts), ring=4, bark=0.0, cap=False)


def _camera_bg(value):
    """Make camera rays see a constant background (other rays keep the world)."""
    w = bpy.context.scene.world
    nt = w.node_tree
    out = [n for n in nt.nodes if n.type == "OUTPUT_WORLD"][0]
    lk = out.inputs["Surface"].links
    src = lk[0].from_socket if lk else None
    lp = nt.nodes.new("ShaderNodeLightPath")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs[0].default_value = (value, value, value, 1)
    bg.inputs[1].default_value = 1.0
    mx = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(lp.outputs["Is Camera Ray"], mx.inputs[0])
    if src is not None:
        nt.links.new(src, mx.inputs[1])
    nt.links.new(bg.outputs[0], mx.inputs[2])
    nt.links.new(mx.outputs[0], out.inputs["Surface"])
    return mx


def _save_exr(path):
    r = bpy.context.scene.render
    r.image_settings.file_format = "OPEN_EXR"
    r.image_settings.color_depth = "32"
    r.image_settings.color_mode = "RGBA"
    r.filepath = path
    bpy.ops.render.render(write_still=True)


def _read_exr(path):
    import numpy as np
    im = bpy.data.images.load(path)
    w, h = im.size
    px = np.empty(w * h * 4, dtype=np.float32)
    im.pixels.foreach_get(px)
    bpy.data.images.remove(im)
    return px.reshape(h, w, 4), w, h


def render_clean_alpha(out_png, alpha_samples=12):
    """Two-pass render for RGBA layers with volumetrics.
    A: opaque render over a black camera background (OIDN-denoised premultiplied colour).
    B: transmittance-only render (white camera background, black surfaces,
       absorption-only volumes, no lights) -> smooth, noise-free alpha.
    Combined straight colour is view-transformed (AgX) by Blender on save."""
    import numpy as np
    s = bpy.context.scene
    tmp = out_png[:-4]
    vs = (s.view_settings.view_transform, s.view_settings.look, s.view_settings.exposure)
    s.render.film_transparent = False
    _camera_bg(0.0)
    t0 = time.time()
    _save_exr(tmp + "_A.exr")
    tA = time.time() - t0
    # ---- pass B: transmittance
    black = bpy.data.materials.new("__black")
    black.use_nodes = True
    nt = black.node_tree
    nt.nodes.clear()
    o = nt.nodes.new("ShaderNodeOutputMaterial")
    e = nt.nodes.new("ShaderNodeEmission")
    e.inputs[1].default_value = 0.0
    nt.links.new(e.outputs[0], o.inputs["Surface"])
    done = {}
    for mat in list(bpy.data.materials):
        if mat == black or not mat.use_nodes:
            continue
        nt = mat.node_tree
        outs = [n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"]
        if not outs:
            continue
        out = outs[0]
        # volume -> pure absorption with the same density
        vl = out.inputs["Volume"].links
        if vl:
            vnode = vl[0].from_node
            if vnode.type == "PRINCIPLED_VOLUME":
                ab = nt.nodes.new("ShaderNodeVolumeAbsorption")
                ab.inputs["Color"].default_value = (0, 0, 0, 1)
                dl = vnode.inputs["Density"].links
                if dl:
                    nt.links.new(dl[0].from_socket, ab.inputs["Density"])
                else:
                    ab.inputs["Density"].default_value = vnode.inputs["Density"].default_value
                nt.links.new(ab.outputs[0], out.inputs["Volume"])
        sl = out.inputs["Surface"].links
        if sl:
            src = sl[0].from_socket
            em = nt.nodes.new("ShaderNodeEmission")
            em.inputs[1].default_value = 0.0
            if src.node.type == "MIX_SHADER" and src.node.inputs[2].links and \
                    src.node.inputs[2].links[0].from_node.type == "BSDF_TRANSPARENT":
                # keep transparency masks (water fade, gobo is camera-invisible anyway)
                nt.links.new(em.outputs[0], src.node.inputs[1])
            else:
                nt.links.new(em.outputs[0], out.inputs["Surface"])
    for ob in s.objects:
        if ob.type == "LIGHT":
            ob.data.energy = 0.0
    w = s.world.node_tree
    for n in list(w.nodes):
        if n.type == "BACKGROUND" and n.inputs[0].default_value[0] == 0.0 and n.inputs[1].default_value == 1.0:
            n.inputs[0].default_value = (1, 1, 1, 1)
    sm = (s.cycles.samples, s.cycles.use_denoising, s.cycles.use_adaptive_sampling)
    s.cycles.samples = alpha_samples
    s.cycles.use_denoising = False
    s.cycles.use_adaptive_sampling = False
    t0 = time.time()
    _save_exr(tmp + "_B.exr")
    tB = time.time() - t0
    s.cycles.samples, s.cycles.use_denoising, s.cycles.use_adaptive_sampling = sm
    A, wd, ht = _read_exr(tmp + "_A.exr")
    B, _, _ = _read_exr(tmp + "_B.exr")
    T = np.clip(B[..., :3].mean(axis=2), 0.0, 1.0)
    al = 1.0 - T
    al[al < 0.003] = 0.0
    rgb = A[..., :3] / np.maximum(al, 1e-3)[..., None]
    rgb[al <= 0] = 0
    res = np.concatenate([rgb, al[..., None]], axis=2).astype(np.float32)
    img = bpy.data.images.new("__comb", wd, ht, alpha=True, float_buffer=True)
    img.alpha_mode = "STRAIGHT"
    img.pixels.foreach_set(res.ravel())
    s.render.image_settings.file_format = "PNG"
    s.render.image_settings.color_mode = "RGBA"
    s.render.image_settings.color_depth = "8"
    s.view_settings.view_transform, s.view_settings.look, s.view_settings.exposure = vs
    img.save_render(out_png, scene=s)
    bpy.data.images.remove(img)
    print(f"[mire] two-pass: colour {tA:.0f}s, alpha {tB:.0f}s", flush=True)
    return tA + tB


import time  # noqa: E402


def shaft_light(direction, energy, color, angle=0.4, name="ShaftLight"):
    """A sun that only scatters in the volume (travels toward the camera so the
    mist lights up by forward scattering) -> visible moon shafts without
    changing how surfaces are lit."""
    ob = sun(direction, energy, color, angle=angle, name=name)
    ob.visible_diffuse = False
    ob.visible_glossy = False
    ob.visible_transmission = False
    try:
        ob.visible_volume_scatter = True
    except Exception:
        pass
    return ob
