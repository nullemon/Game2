"""Shared helpers for the Mosswing asset scripts.

Run any script with Blender:   blender -b -P blender/build_all.py
or with the `bpy` pip module:  python blender/build_all.py
"""
import bpy
import bmesh
import math
import os
import random

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "game", "assets")


# ---------------------------------------------------------------- colours
def srgb_to_lin(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def hexcol(h, a=1.0):
    h = h.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    return (srgb_to_lin(r), srgb_to_lin(g), srgb_to_lin(b), a)


# ---------------------------------------------------------------- scene
def reset_scene(width, height, samples=48, transparent=True):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    s.cycles.device = "CPU"
    s.cycles.samples = samples
    s.cycles.use_denoising = True
    s.cycles.max_bounces = 4
    s.render.resolution_x = width
    s.render.resolution_y = height
    s.render.resolution_percentage = 100
    s.render.film_transparent = transparent
    s.render.image_settings.file_format = "PNG"
    s.render.image_settings.color_mode = "RGBA"
    s.view_settings.view_transform = "Standard"
    s.view_settings.look = "None"
    world = bpy.data.worlds.new("World")
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0, 0, 0, 1)
        bg.inputs[1].default_value = 0.0
    s.world = world
    return s


def ortho_camera(cx, cz, ortho_width, dist=60.0):
    """Camera looking along +Y at the XZ plane."""
    cam_data = bpy.data.cameras.new("Cam")
    cam_data.type = "ORTHO"
    cam_data.ortho_scale = ortho_width
    cam_data.clip_end = 500
    cam = bpy.data.objects.new("Cam", cam_data)
    bpy.context.scene.collection.objects.link(cam)
    cam.location = (cx, -dist, cz)
    cam.rotation_euler = (math.radians(90), 0, 0)
    bpy.context.scene.camera = cam
    return cam


def add_light(kind, loc, rot=(0, 0, 0), energy=3.0, color=(1, 1, 1), size=1.0):
    ld = bpy.data.lights.new(kind, kind)
    ld.energy = energy
    ld.color = color[:3]
    if kind == "SUN":
        ld.angle = math.radians(size)
    elif hasattr(ld, "shadow_soft_size"):
        ld.shadow_soft_size = size
    ob = bpy.data.objects.new(kind, ld)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = loc
    ob.rotation_euler = rot
    return ob


def render(path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    bpy.context.scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    print("rendered", os.path.relpath(path, ROOT))


def link(ob):
    bpy.context.scene.collection.objects.link(ob)
    return ob


def mesh_object(name, bm):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    return link(ob)


def shade_smooth(ob):
    for p in ob.data.polygons:
        p.use_smooth = True


# ---------------------------------------------------------------- node helpers
class NB:
    """Tiny node-builder to keep material code readable."""

    def __init__(self, mat):
        mat.use_nodes = True
        self.nt = mat.node_tree
        self.nt.nodes.clear()
        self.out = self.nt.nodes.new("ShaderNodeOutputMaterial")

    def n(self, kind, **props):
        node = self.nt.nodes.new(kind)
        for k, v in props.items():
            setattr(node, k, v)
        return node

    def l(self, a, b):
        self.nt.links.new(a, b)

    @staticmethod
    def sock(sockets, name, typ=None):
        for s in sockets:
            if s.name == name and (typ is None or s.type == typ) and getattr(s, "enabled", True):
                return s
        for s in sockets:
            if s.name == name and (typ is None or s.type == typ):
                return s
        raise KeyError(name)

    def math(self, op, a=None, b=None, clamp=False):
        m = self.n("ShaderNodeMath", operation=op, use_clamp=clamp)
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                m.inputs[i].default_value = v
            else:
                self.l(v, m.inputs[i])
        return m.outputs[0]

    def mix_rgb(self, fac, a, b, blend="MIX"):
        m = self.n("ShaderNodeMix", data_type="RGBA", blend_type=blend, clamp_factor=True)
        self._set(self.sock(m.inputs, "Factor", "VALUE"), fac)
        self._set(self.sock(m.inputs, "A", "RGBA"), a)
        self._set(self.sock(m.inputs, "B", "RGBA"), b)
        return self.sock(m.outputs, "Result", "RGBA")

    def _set(self, sock, v):
        if isinstance(v, (int, float, tuple, list)):
            sock.default_value = v
        else:
            self.l(v, sock)

    def ramp(self, fac, stops, interp="LINEAR"):
        r = self.n("ShaderNodeValToRGB")
        r.color_ramp.interpolation = interp
        els = r.color_ramp.elements
        while len(els) > 1:
            els.remove(els[-1])
        els[0].position = stops[0][0]
        els[0].color = stops[0][1]
        for pos, col in stops[1:]:
            e = els.new(pos)
            e.color = col
        self._set(r.inputs[0], fac)
        return r.outputs[0]

    def emission(self, color, strength=1.0):
        e = self.n("ShaderNodeEmission")
        self._set(e.inputs[0], color)
        self._set(e.inputs[1], strength)
        return e.outputs[0]

    def finish(self, shader):
        self.l(shader, self.out.inputs[0])


def new_mat(name):
    return bpy.data.materials.new(name)


def principled(name, color, rough=0.6, emit=None, emit_strength=0.0, metallic=0.0, subsurface=0.0):
    mat = new_mat(name)
    nb = NB(mat)
    p = nb.n("ShaderNodeBsdfPrincipled")
    p.inputs["Base Color"].default_value = color
    p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metallic
    if subsurface:
        p.inputs["Subsurface Weight"].default_value = subsurface
    if emit is not None:
        p.inputs["Emission Color"].default_value = emit
        p.inputs["Emission Strength"].default_value = emit_strength
    nb.finish(p.outputs[0])
    return mat


def emissive(name, color, strength=1.0):
    mat = new_mat(name)
    nb = NB(mat)
    nb.finish(nb.emission(color, strength))
    return mat


def periodic_noise(nb, width, scale=1.0, detail=4.0, roughness=0.55, zscale=1.0):
    """Noise that tiles seamlessly along world X with period `width`.

    X is wrapped onto a circle so the texture repeats exactly every `width` units.
    """
    tc = nb.n("ShaderNodeNewGeometry")
    sep = nb.n("ShaderNodeSeparateXYZ")
    nb.l(tc.outputs["Position"], sep.inputs[0])
    theta = nb.math("MULTIPLY", sep.outputs[0], 2 * math.pi / width)
    radius = width / (2 * math.pi)
    cx = nb.math("MULTIPLY", nb.math("COSINE", theta), radius)
    cy = nb.math("MULTIPLY", nb.math("SINE", theta), radius)
    cz = nb.math("MULTIPLY", sep.outputs[2], zscale)
    comb = nb.n("ShaderNodeCombineXYZ")
    nb.l(cx, comb.inputs[0])
    nb.l(cy, comb.inputs[1])
    nb.l(cz, comb.inputs[2])
    noise = nb.n("ShaderNodeTexNoise")
    noise.noise_dimensions = "3D"
    noise.inputs["Scale"].default_value = scale
    noise.inputs["Detail"].default_value = detail
    noise.inputs["Roughness"].default_value = roughness
    nb.l(comb.outputs[0], noise.inputs["Vector"])
    return noise.outputs["Fac"], sep


# ---------------------------------------------------------------- geometry helpers
def profile_polygon(name, xs_fn, x0, x1, base_z, steps=400, z_offset_y=0.0):
    """Flat filled silhouette in XZ plane: from base_z up to xs_fn(x)."""
    bm = bmesh.new()
    top = []
    bot = []
    for i in range(steps + 1):
        x = x0 + (x1 - x0) * i / steps
        top.append(bm.verts.new((x, z_offset_y, xs_fn(x))))
        bot.append(bm.verts.new((x, z_offset_y, base_z)))
    for i in range(steps):
        bm.faces.new((bot[i], bot[i + 1], top[i + 1], top[i]))
    return mesh_object(name, bm)


def periodic_profile(width, terms, seed):
    """Sum of sines with integer periods over `width` -> seamless ridge line."""
    rnd = random.Random(seed)
    comps = [(k, amp, rnd.uniform(0, 2 * math.pi)) for k, amp in terms]

    def f(x):
        return sum(a * math.sin(2 * math.pi * k * x / width + ph) for k, a, ph in comps)

    return f
