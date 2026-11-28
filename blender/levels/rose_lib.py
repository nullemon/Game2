"""Rosefall (level 3) modelling / shading toolkit.

Builds on blender/common.py and blender/flora.py (read-only) with:
  * a richer node builder (SB) for procedural PBR materials and volumes,
  * art-directed rock masses (cliffs, spires, floating islands) with python-side
    stratified displacement + shader bump + moss on up-facing surfaces,
  * blossom trees whose crowns are thousands of instanced flower clusters
    (Geometry Nodes) over sculpted crown shells,
  * castle/temple architecture (towers with cut windows, tiled conical roofs,
    arcades, broken walls) with ivy and spilling greenery,
  * water, waterfalls, volumetric mist and light shafts.
"""
import bpy
import bmesh
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BLDIR = os.path.dirname(HERE)
if BLDIR not in sys.path:
    sys.path.insert(0, BLDIR)

from mathutils import Vector, Matrix, noise  # noqa: E402
from common import hexcol, NB  # noqa: E402,F401
import flora  # noqa: E402,F401

ROOT = os.path.dirname(BLDIR)
SCRATCH = "/tmp/claude-0/rose"

# ------------------------------------------------------------------ palette
# Global light: low rose-gold sun from behind-right, lavender sky fill.
SUN_DIR = Vector((0.52, 0.78, 0.36)).normalized()     # direction TOWARDS the sun
SUN_COL = "#ffbe94"
# early, dim dawn: deep lavender-blue above, rose-gold only near the horizon
SKY_ZEN = "#4c5488"
SKY_MID = "#7a72a8"
SKY_LOW = "#c98fa6"
SKY_HOR = "#ffc39c"


def C(h, a=1.0):
    return hexcol(h, a)


# ------------------------------------------------------------------ scene
def setup_scene(width, height, samples=32, transparent=True, pct=100):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    s.cycles.device = "CPU"
    s.cycles.samples = samples
    s.cycles.use_adaptive_sampling = True
    s.cycles.adaptive_threshold = 0.02
    s.cycles.use_denoising = True
    s.cycles.max_bounces = 6
    s.cycles.diffuse_bounces = 2
    s.cycles.glossy_bounces = 2
    s.cycles.transmission_bounces = 4
    s.cycles.transparent_max_bounces = 24
    s.cycles.volume_bounces = 0
    s.cycles.sample_clamp_indirect = 4.0
    s.render.resolution_x = width
    s.render.resolution_y = height
    s.render.resolution_percentage = pct
    s.render.film_transparent = transparent
    s.render.use_persistent_data = True
    s.render.image_settings.file_format = "PNG"
    s.render.image_settings.color_mode = "RGBA" if transparent else "RGB"
    s.render.image_settings.color_depth = "16"
    s.view_settings.view_transform = "AgX"
    try:
        s.view_settings.look = "AgX - Medium High Contrast"
    except TypeError:
        pass
    w = bpy.data.worlds.new("World")
    s.world = w
    return s


def link(ob, coll=None):
    (coll or bpy.context.scene.collection).objects.link(ob)
    return ob


def bm_to_obj(name, bm, mat=None, smooth=True, coll=None):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    if smooth:
        me.shade_smooth() if hasattr(me, "shade_smooth") else None
        for p in me.polygons:
            p.use_smooth = True
    ob = bpy.data.objects.new(name, me)
    if mat:
        ob.data.materials.append(mat)
    return link(ob, coll)


def add_sun(direction=SUN_DIR, energy=4.0, color=SUN_COL, angle=2.0):
    ld = bpy.data.lights.new("Sun", "SUN")
    ld.energy = energy
    ld.color = C(color)[:3]
    ld.angle = math.radians(angle)
    ob = bpy.data.objects.new("Sun", ld)
    link(ob)
    # light shines along its local -Z; point -Z away from the sun
    ob.rotation_euler = (-direction).to_track_quat("-Z", "Y").to_euler()
    return ob


def strip_camera(cx, width_units, height_units=10.8, tilt_deg=0.0, cz=5.4, dist=120.0):
    """Ortho camera, 100 px/unit; the point (cx, 0, cz) is the frame centre."""
    cd = bpy.data.cameras.new("Cam")
    cd.type = "ORTHO"
    cd.ortho_scale = width_units
    cd.clip_start = 0.1
    cd.clip_end = 600
    cam = bpy.data.objects.new("Cam", cd)
    link(cam)
    t = math.radians(tilt_deg)
    cam.location = (cx, -dist * math.cos(t), cz + dist * math.sin(t))
    cam.rotation_euler = (math.radians(90) - t, 0, 0)
    bpy.context.scene.camera = cam
    return cam


def z_for_row(row, y, tilt_deg, cz=5.4):
    """World z that lands on image row `row` (0=top, 1080=bottom) at depth y."""
    t = math.radians(tilt_deg)
    v = (540 - row) / 100.0
    return (v - y * math.sin(t)) / math.cos(t) + cz


# ------------------------------------------------------------------ node builder
class SB(NB):
    """Shader builder: helpers accept floats/tuples or sockets."""

    def __init__(self, mat_or_tree, world=False):
        if world:
            tree = mat_or_tree.node_tree
            tree.nodes.clear()
            self.nt = tree
            self.out = tree.nodes.new("ShaderNodeOutputWorld")
        else:
            super().__init__(mat_or_tree)

    def v(self, sock, val):
        if isinstance(val, (int, float)):
            if sock.type in ("VECTOR", "RGBA"):
                n = len(sock.default_value)
                sock.default_value = tuple([val] * n)
            else:
                sock.default_value = val
        elif isinstance(val, (tuple, list, Vector)):
            sock.default_value = tuple(val)
        elif val is not None:
            self.l(val, sock)

    def coord(self, kind="Object"):
        tc = self.n("ShaderNodeTexCoord")
        return tc.outputs[kind]

    def geo(self, out="Position"):
        return self.n("ShaderNodeNewGeometry").outputs[out]

    def sep(self, vec):
        s = self.n("ShaderNodeSeparateXYZ")
        self.v(s.inputs[0], vec)
        return s.outputs

    def comb(self, x, y, z):
        c = self.n("ShaderNodeCombineXYZ")
        for i, a in enumerate((x, y, z)):
            self.v(c.inputs[i], a)
        return c.outputs[0]

    def m(self, op, a=None, b=None, c=None, clamp=False):
        n = self.n("ShaderNodeMath", operation=op, use_clamp=clamp)
        for i, val in enumerate((a, b, c)):
            if val is not None:
                self.v(n.inputs[i], val)
        return n.outputs[0]

    def vm(self, op, a=None, b=None, scale=None):
        n = self.n("ShaderNodeVectorMath", operation=op)
        if a is not None:
            self.v(n.inputs[0], a)
        if b is not None:
            self.v(n.inputs[1], b)
        if scale is not None:
            self.v(n.inputs[3], scale)
        return n.outputs[1] if op in ("DOT_PRODUCT", "LENGTH", "DISTANCE") else n.outputs[0]

    def mapv(self, vec, scale=(1, 1, 1), loc=(0, 0, 0), rot=(0, 0, 0)):
        mp = self.n("ShaderNodeMapping")
        self.v(mp.inputs["Vector"], vec)
        mp.inputs["Location"].default_value = loc
        mp.inputs["Rotation"].default_value = rot
        mp.inputs["Scale"].default_value = scale
        return mp.outputs[0]

    def noise(self, vec=None, scale=5.0, detail=4.0, rough=0.55, lac=2.0, dist=0.0, dims="3D",
              ntype="FBM", w=None, color=False):
        n = self.n("ShaderNodeTexNoise")
        n.noise_dimensions = dims
        n.noise_type = ntype
        if vec is not None:
            self.v(n.inputs["Vector"], vec)
        if w is not None:
            self.v(n.inputs["W"], w)
        self.v(n.inputs["Scale"], scale)
        self.v(n.inputs["Detail"], detail)
        self.v(n.inputs["Roughness"], rough)
        self.v(n.inputs["Lacunarity"], lac)
        self.v(n.inputs["Distortion"], dist)
        return n.outputs["Color" if color else "Fac"]

    def voronoi(self, vec=None, scale=5.0, feature="F1", metric="EUCLIDEAN", rand=1.0, out="Distance",
                dims="3D", detail=0.0, rough=0.5):
        n = self.n("ShaderNodeTexVoronoi")
        n.voronoi_dimensions = dims
        n.feature = feature
        n.distance = metric
        if vec is not None:
            self.v(n.inputs["Vector"], vec)
        self.v(n.inputs["Scale"], scale)
        self.v(n.inputs["Randomness"], rand)
        self.v(n.inputs["Detail"], detail)
        self.v(n.inputs["Roughness"], rough)
        return n.outputs[out]

    def wave(self, vec=None, scale=5.0, dist=4.0, detail=2.0, wtype="BANDS", direction="Z", profile="SIN"):
        n = self.n("ShaderNodeTexWave")
        n.wave_type = wtype
        if wtype == "BANDS":
            n.bands_direction = direction
        else:
            n.rings_direction = direction
        n.wave_profile = profile
        if vec is not None:
            self.v(n.inputs["Vector"], vec)
        self.v(n.inputs["Scale"], scale)
        self.v(n.inputs["Distortion"], dist)
        self.v(n.inputs["Detail"], detail)
        return n.outputs["Fac"]

    def brick(self, vec=None, scale=5.0, mortar=0.02, bw=0.5, rh=0.25, offset=0.5, squash=1.0):
        n = self.n("ShaderNodeTexBrick")
        n.offset = offset
        n.squash = squash
        if vec is not None:
            self.v(n.inputs["Vector"], vec)
        n.inputs["Color1"].default_value = (1, 1, 1, 1)
        n.inputs["Color2"].default_value = (0.6, 0.6, 0.6, 1)
        n.inputs["Mortar"].default_value = (0, 0, 0, 1)
        self.v(n.inputs["Scale"], scale)
        self.v(n.inputs["Mortar Size"], mortar)
        self.v(n.inputs["Brick Width"], bw)
        self.v(n.inputs["Row Height"], rh)
        return n.outputs["Color"], n.outputs["Fac"]

    def ramp(self, fac, stops, interp="LINEAR"):
        stops = [(p, C(c) if isinstance(c, str) else c) for p, c in stops]
        return NB.ramp(self, fac, stops, interp)

    def mapr(self, val, a0, a1, b0=0.0, b1=1.0, clamp=True, interp="LINEAR"):
        n = self.n("ShaderNodeMapRange", clamp=clamp, interpolation_type=interp)
        self.v(n.inputs["Value"], val)
        n.inputs["From Min"].default_value = a0
        n.inputs["From Max"].default_value = a1
        n.inputs["To Min"].default_value = b0
        n.inputs["To Max"].default_value = b1
        return n.outputs["Result"]

    def mix(self, fac, a, b, blend="MIX"):
        if isinstance(a, str):
            a = C(a)
        if isinstance(b, str):
            b = C(b)
        return self.mix_rgb(fac, a, b, blend)

    def mixsh(self, fac, a, b):
        n = self.n("ShaderNodeMixShader")
        self.v(n.inputs[0], fac)
        self.l(a, n.inputs[1])
        self.l(b, n.inputs[2])
        return n.outputs[0]

    def addsh(self, a, b):
        n = self.n("ShaderNodeAddShader")
        self.l(a, n.inputs[0])
        self.l(b, n.inputs[1])
        return n.outputs[0]

    def bump(self, height, strength=0.5, dist=0.05, normal=None):
        n = self.n("ShaderNodeBump")
        self.v(n.inputs["Height"], height)
        n.inputs["Strength"].default_value = strength
        n.inputs["Distance"].default_value = dist
        if normal is not None:
            self.l(normal, n.inputs["Normal"])
        return n.outputs[0]

    def hsv(self, col, h=0.5, s=1.0, v=1.0):
        n = self.n("ShaderNodeHueSaturation")
        self.v(n.inputs["Hue"], h)
        self.v(n.inputs["Saturation"], s)
        self.v(n.inputs["Value"], v)
        self.v(n.inputs["Color"], col)
        return n.outputs[0]

    def bsdf(self, base, rough=0.7, normal=None, spec=0.5, sss=0.0, sss_r=(0.3, 0.1, 0.1), alpha=None,
             trans=0.0, thin=False, emit=None, emit_str=0.0, sheen=0.0, coat=0.0):
        p = self.n("ShaderNodeBsdfPrincipled")
        self.v(p.inputs["Base Color"], C(base) if isinstance(base, str) else base)
        self.v(p.inputs["Roughness"], rough)
        self.v(p.inputs["Specular IOR Level"], spec)
        if normal is not None:
            self.l(normal, p.inputs["Normal"])
        if sss:
            self.v(p.inputs["Subsurface Weight"], sss)
            p.inputs["Subsurface Radius"].default_value = sss_r
        if alpha is not None:
            self.v(p.inputs["Alpha"], alpha)
        if trans:
            self.v(p.inputs["Transmission Weight"], trans)
        if thin:
            p.inputs["Thin Wall"].default_value = True
        if emit is not None:
            self.v(p.inputs["Emission Color"], C(emit) if isinstance(emit, str) else emit)
            self.v(p.inputs["Emission Strength"], emit_str)
        if sheen:
            p.inputs["Sheen Weight"].default_value = sheen
        if coat:
            p.inputs["Coat Weight"].default_value = coat
        return p.outputs[0]

    def translucent(self, col):
        t = self.n("ShaderNodeBsdfTranslucent")
        self.v(t.inputs[0], C(col) if isinstance(col, str) else col)
        return t.outputs[0]

    def transparent(self):
        return self.n("ShaderNodeBsdfTransparent").outputs[0]

    def emit(self, col, strength=1.0):
        return self.emission(C(col) if isinstance(col, str) else col, strength)

    def up_mask(self, lo=0.35, hi=0.75, normal=None):
        """1 where the surface faces up (moss / grass mask)."""
        nrm = normal if normal is not None else self.geo("Normal")
        z = self.sep(nrm)[2]
        return self.mapr(z, lo, hi)

    def periodic_vec(self, width, zscale=1.0, yscale=1.0):
        """World position with X wrapped on a circle of circumference `width`
        -> any 3D texture fed with it tiles exactly every `width` units in X."""
        pos = self.sep(self.geo("Position"))
        th = self.m("MULTIPLY", pos[0], 2 * math.pi / width)
        r = width / (2 * math.pi)
        cx = self.m("MULTIPLY", self.m("COSINE", th), r)
        cy = self.m("MULTIPLY", self.m("SINE", th), r)
        # fold y,z into the 3rd axis and the cylinder: y -> radius offset, z -> axis
        cyl_r = self.m("ADD", r, self.m("MULTIPLY", pos[1], yscale))
        cx = self.m("MULTIPLY", self.m("COSINE", th), cyl_r)
        cy = self.m("MULTIPLY", self.m("SINE", th), cyl_r)
        return self.comb(cx, cy, self.m("MULTIPLY", pos[2], zscale)), pos

    def finish_vol(self, vol):
        self.l(vol, self.out.inputs["Volume"])


def mat(name):
    m = bpy.data.materials.new(name)
    return m, SB(m)


# ------------------------------------------------------------------ geometry utils
def apply_modifiers(ob):
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg)
    me = bpy.data.meshes.new_from_object(ev)
    old = ob.data
    ob.modifiers.clear()
    ob.data = me
    bpy.data.meshes.remove(old)
    return ob


def voxel_remesh(ob, voxel, smooth_iter=0):
    md = ob.modifiers.new("vox", "REMESH")
    md.mode = "VOXEL"
    md.voxel_size = voxel
    md.adaptivity = 0.0
    if smooth_iter:
        sm = ob.modifiers.new("sm", "SMOOTH")
        sm.iterations = smooth_iter
        sm.factor = 0.5
    apply_modifiers(ob)
    return ob


def subdivide(ob, levels=1, simple=False):
    md = ob.modifiers.new("sub", "SUBSURF")
    md.levels = levels
    md.render_levels = levels
    if simple:
        md.subdivision_type = "SIMPLE"
    apply_modifiers(ob)
    return ob


def displace_verts(ob, fn):
    """fn(co, normal) -> new co (world-ish local coords)."""
    me = ob.data
    me.calc_normals_split() if hasattr(me, "calc_normals_split") else None
    for v in me.vertices:
        v.co = fn(v.co.copy(), v.normal.copy())
    me.update()


def join_objects(obs, name):
    """Join meshes via bmesh (no operator context needed)."""
    bm = bmesh.new()
    for o in obs:
        tmp = o.data.copy()
        tmp.transform(o.matrix_world)
        bm.from_mesh(tmp)
        bpy.data.meshes.remove(tmp)
    for o in obs:
        bpy.data.objects.remove(o, do_unlink=True)
    return bm_to_obj(name, bm)


def blob_cluster(name, spheres, subdiv=3):
    """Union of displaced icospheres (center, radius, squash) -> one remeshable mesh."""
    bm = bmesh.new()
    for (c, r, sq) in spheres:
        res = bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=1.0)
        for v in res["verts"]:
            v.co = Vector(c) + Vector((v.co.x * r, v.co.y * r, v.co.z * r * sq))
    return bm_to_obj(name, bm)


def fbm(p, octaves=5, lac=2.0, gain=0.5):
    a, f, s = 1.0, 1.0, 0.0
    for _ in range(octaves):
        s += a * noise.noise(p * f)
        a *= gain
        f *= lac
    return s


def ridged(p, octaves=5, lac=2.1, gain=0.5):
    a, f, s = 1.0, 1.0, 0.0
    for _ in range(octaves):
        n = 1.0 - abs(noise.noise(p * f))
        s += a * n * n
        a *= gain
        f *= lac
    return s


# ------------------------------------------------------------------ wrap-around
def wrap_duplicates(width, margin=10.0, objs=None):
    """Linked-duplicate every object within `margin` of the strip ends at +-width."""
    objs = objs if objs is not None else [o for o in bpy.context.scene.objects
                                          if o.type in ("MESH", "CURVE") and not o.get("no_wrap")]
    made = []
    dg = bpy.context.evaluated_depsgraph_get()
    for o in objs:
        if o.get("no_wrap"):
            continue
        bb = [o.matrix_world @ Vector(c) for c in o.bound_box]
        x0 = min(v.x for v in bb)
        x1 = max(v.x for v in bb)
        for sh in (-width, width):
            if (x1 + sh) > -margin and (x0 + sh) < width + margin:
                d = o.copy()
                d.location.x += sh
                d["no_wrap"] = True
                for coll in o.users_collection:
                    coll.objects.link(d)
                made.append(d)
    return made


# ------------------------------------------------------------------ rendering
def render_strip(path_png, total_w, cx_of, samples, pct=100, chunk=2560, overlap=64, x_range=None,
                 tilt=0.0, cz=5.4, transparent=True):
    """Render a long ortho strip in chunks with overlap, stitch with cross-fade."""
    from PIL import Image
    import numpy as np
    s = bpy.context.scene
    cam = s.camera
    s.cycles.samples = samples
    x0, x1 = x_range if x_range else (0, total_w)
    pieces = []
    x = x0
    while x < x1:
        w = min(chunk, x1 - x)
        L = x - overlap
        R = x + w + overlap
        wpx = R - L
        s.render.resolution_x = wpx
        s.render.resolution_y = 1080
        s.render.resolution_percentage = pct
        cam.data.ortho_scale = wpx / 100.0
        t = math.radians(tilt)
        cam.location.x = (L + R) / 200.0
        tmp = os.path.join(SCRATCH, "chunks", os.path.basename(path_png) + f".{x}.png")
        os.makedirs(os.path.dirname(tmp), exist_ok=True)
        s.render.filepath = tmp
        bpy.ops.render.render(write_still=True)
        pieces.append((x, w, tmp))
        x += w
    sc = pct / 100.0
    W = int(round((x1 - x0) * sc))
    H = int(round(1080 * sc))
    ov = int(round(overlap * sc))
    acc = np.zeros((H, W + 2 * ov, 4), np.float64)
    wsum = np.zeros((H, W + 2 * ov, 1), np.float64)
    for (x, w, tmp) in pieces:
        im = np.asarray(Image.open(tmp).convert("RGBA")).astype(np.float64)
        pw = im.shape[1]
        ramp = np.ones(pw)
        f = 2 * ov
        if f > 0:
            ramp[:f] = np.linspace(0, 1, f)
            ramp[-f:] = np.minimum(ramp[-f:], np.linspace(1, 0, f))
        if x == x0:
            ramp[:f] = 1
        if x + w >= x1:
            ramp[-f:] = 1
        ox = int(round((x - x0) * sc))
        # premultiply for blending
        pre = im.copy()
        pre[..., :3] *= im[..., 3:4] / 255.0
        acc[:, ox:ox + pw] += pre * ramp[None, :, None]
        wsum[:, ox:ox + pw] += ramp[None, :, None]
    acc /= np.maximum(wsum, 1e-6)
    out = acc[:, ov:ov + W]
    a = out[..., 3:4]
    rgb = np.where(a > 0.5, out[..., :3] / np.maximum(a, 1e-6) * 255.0, 0)
    res = np.concatenate([np.clip(rgb, 0, 255), a], axis=2).astype(np.uint8)
    img = Image.fromarray(res, "RGBA")
    if not transparent:
        img = img.convert("RGB")
    img.save(path_png)
    return img
