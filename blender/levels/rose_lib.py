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
from common import hexcol, NB, periodic_profile  # noqa: E402,F401
import flora  # noqa: E402,F401

ROOT = os.path.dirname(BLDIR)
SCRATCH = "/tmp/claude-0/rose"

# ------------------------------------------------------------------ palette
# Global light: low rose-gold sun from behind-right, lavender sky fill.
SUN_DIR = Vector((0.85, 0.22, 0.4)).normalized()     # direction TOWARDS the sun
SUN_COL = "#ffb088"
# early, dim dawn: deep lavender-blue above, rose-gold only near the horizon
SKY_ZEN = "#323a78"
SKY_MID = "#5f5596"
SKY_LOW = "#a86f98"
SKY_HOR = "#f29a7c"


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
    """fn(co, normal) -> new co (local coords).  Normals are read once up front
    (touching v.normal after moving verts recomputes all normals: O(n^2))."""
    import numpy as np
    me = ob.data
    n = len(me.vertices)
    co = np.empty(n * 3)
    nr = np.empty(n * 3)
    me.vertices.foreach_get("co", co)
    me.vertices.foreach_get("normal", nr)
    co = co.reshape(-1, 3)
    nr = nr.reshape(-1, 3)
    out = np.empty_like(co)
    for i in range(n):
        out[i] = fn(Vector(co[i]), Vector(nr[i]))
    me.vertices.foreach_set("co", out.ravel())
    me.update()


def join_objects(obs, name):
    """Join meshes via bmesh (no operator context needed)."""
    bm = bmesh.new()
    for o in obs:
        tmp = o.data.copy()
        tmp.transform(o.matrix_basis)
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
    bpy.context.view_layer.update()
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
                 tilt=0.0, cz=5.4, transparent=True, height_px=1080):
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
        s.render.resolution_y = height_px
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
    H = int(round(height_px * sc))
    ov = int(round(overlap * sc))
    acc = np.zeros((H, W + 2 * ov, 4), np.float64)
    wsum = np.zeros((H, W + 2 * ov, 1), np.float64)
    for (x, w, tmp) in pieces:
        im = np.asarray(Image.open(tmp).convert("RGBA")).astype(np.float64)
        if im.shape[0] != H:
            H = im.shape[0]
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


# ------------------------------------------------------------------ geometry-nodes scatter
def _gn_new(name):
    ng = bpy.data.node_groups.new(name, "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    gi = ng.nodes.new("NodeGroupInput")
    go = ng.nodes.new("NodeGroupOutput")
    return ng, gi, go


def scatter(target, inst_obj, density=50.0, scale=(0.7, 1.3), offset=(-0.02, 0.05), seed=0,
            keep_base=True, up_min=None, noise_mask=None, align=0.0, rot_rand=(6.283, 6.283, 6.283),
            z_range=None, collection=None):
    """Add a GN modifier on `target`: instances of inst_obj (or a random pick from
    `collection`) distributed over its faces.
    noise_mask = (scale, threshold) keeps points where noise(pos*scale) > threshold.
    up_min keeps faces whose normal.z > up_min.  z_range=(z0,z1) local z limits."""
    ng, gi, go = _gn_new("scatter_" + target.name)
    N = ng.nodes
    lk = ng.links.new
    dist = N.new("GeometryNodeDistributePointsOnFaces")
    dist.distribute_method = "RANDOM"
    lk(gi.outputs[0], dist.inputs["Mesh"])
    dist.inputs["Density"].default_value = density
    dist.inputs["Seed"].default_value = seed
    sel = None

    def AND(a, b):
        if a is None:
            return b
        bn = N.new("FunctionNodeBooleanMath")
        bn.operation = "AND"
        lk(a, bn.inputs[0])
        lk(b, bn.inputs[1])
        return bn.outputs[0]

    pos = N.new("GeometryNodeInputPosition").outputs[0]
    nrm = N.new("GeometryNodeInputNormal").outputs[0]
    if up_min is not None:
        sx = N.new("ShaderNodeSeparateXYZ")
        lk(nrm, sx.inputs[0])
        cmp = N.new("FunctionNodeCompare")
        cmp.data_type = "FLOAT"
        cmp.operation = "GREATER_THAN"
        lk(sx.outputs[2], cmp.inputs[0])
        cmp.inputs[1].default_value = up_min
        sel = AND(sel, cmp.outputs[0])
    if noise_mask is not None:
        nt = N.new("ShaderNodeTexNoise")
        nt.inputs["Scale"].default_value = noise_mask[0]
        nt.inputs["Detail"].default_value = 3.0
        lk(pos, nt.inputs["Vector"])
        cmp = N.new("FunctionNodeCompare")
        cmp.data_type = "FLOAT"
        cmp.operation = "GREATER_THAN"
        lk(nt.outputs["Fac"], cmp.inputs[0])
        cmp.inputs[1].default_value = noise_mask[1]
        sel = AND(sel, cmp.outputs[0])
    if z_range is not None:
        sz = N.new("ShaderNodeSeparateXYZ")
        lk(pos, sz.inputs[0])
        for op, val in (("GREATER_THAN", z_range[0]), ("LESS_THAN", z_range[1])):
            cmp = N.new("FunctionNodeCompare")
            cmp.data_type = "FLOAT"
            cmp.operation = op
            lk(sz.outputs[2], cmp.inputs[0])
            cmp.inputs[1].default_value = val
            sel = AND(sel, cmp.outputs[0])
    if sel is not None:
        lk(sel, dist.inputs["Selection"])
    # push points along normal randomly
    rv = N.new("FunctionNodeRandomValue")
    rv.data_type = "FLOAT"
    rv.inputs["Min"].default_value = offset[0]
    rv.inputs["Max"].default_value = offset[1]
    rv.inputs["Seed"].default_value = seed + 1
    vm = N.new("ShaderNodeVectorMath")
    vm.operation = "SCALE"
    lk(dist.outputs["Normal"], vm.inputs[0])
    lk(rv.outputs["Value"], vm.inputs["Scale"])
    sp = N.new("GeometryNodeSetPosition")
    lk(dist.outputs["Points"], sp.inputs["Geometry"])
    lk(vm.outputs[0], sp.inputs["Offset"])
    iop = N.new("GeometryNodeInstanceOnPoints")
    lk(sp.outputs[0], iop.inputs["Points"])
    if collection is not None:
        ci = N.new("GeometryNodeCollectionInfo")
        ci.inputs["Collection"].default_value = collection
        ci.inputs["Separate Children"].default_value = True
        ci.inputs["Reset Children"].default_value = True
        lk(ci.outputs[0], iop.inputs["Instance"])
        iop.inputs["Pick Instance"].default_value = True
        ri = N.new("FunctionNodeRandomValue")
        ri.data_type = "INT"
        ri.inputs["Min"].default_value = 0
        ri.inputs["Max"].default_value = 1000
        ri.inputs["Seed"].default_value = seed + 5
        lk(ri.outputs["Value"], iop.inputs["Instance Index"])
    else:
        oi = N.new("GeometryNodeObjectInfo")
        oi.inputs["Object"].default_value = inst_obj
        oi.inputs["As Instance"].default_value = True
        lk(oi.outputs["Geometry"], iop.inputs["Instance"])
    rr = N.new("FunctionNodeRandomValue")
    rr.data_type = "FLOAT_VECTOR"
    rr.inputs[0].default_value = (0, 0, 0)
    rr.inputs[1].default_value = rot_rand
    rr.inputs["Seed"].default_value = seed + 2
    if align > 0:
        al = N.new("FunctionNodeAlignRotationToVector")
        al.axis = "Z"
        lk(rr.outputs[0], al.inputs["Rotation"])
        al.inputs["Factor"].default_value = align
        lk(dist.outputs["Normal"], al.inputs["Vector"])
        lk(al.outputs[0], iop.inputs["Rotation"])
    else:
        lk(rr.outputs[0], iop.inputs["Rotation"])
    rs = N.new("FunctionNodeRandomValue")
    rs.data_type = "FLOAT"
    rs.inputs["Min"].default_value = scale[0]
    rs.inputs["Max"].default_value = scale[1]
    rs.inputs["Seed"].default_value = seed + 3
    lk(rs.outputs["Value"], iop.inputs["Scale"])
    out = iop.outputs[0]
    if keep_base:
        j = N.new("GeometryNodeJoinGeometry")
        lk(gi.outputs[0], j.inputs[0])
        lk(iop.outputs[0], j.inputs[0])
        out = j.outputs[0]
    lk(out, go.inputs[0])
    md = target.modifiers.new("scatter", "NODES")
    md.node_group = ng
    return md


def hide_template(ob):
    """Keep instance templates out of the render (they live far below)."""
    ob.location = (0, 0, -1000)
    ob.hide_render = True
    ob["no_wrap"] = True
    return ob


def world_split(strength=0.7, warm_lo="#e19a90", warm_mid="#b47e9e", cool_lo="#7c78b0", cool_hi="#3a4282",
                zen="#2e3672"):
    w = bpy.context.scene.world
    sb = SB(w, world=True)
    d = sb.coord("Generated")
    dx, dy, dz = sb.sep(d)
    el = sb.mapr(dz, -0.15, 0.8)
    warm = sb.ramp(el, [(0.0, "#6a5276"), (0.17, warm_lo), (0.3, warm_mid), (0.55, "#5e5a98"), (1.0, zen)],
                   interp="EASE")
    cool = sb.ramp(el, [(0.0, "#3c3654"), (0.2, cool_lo), (0.5, cool_hi), (1.0, zen)], interp="EASE")
    f = sb.mapr(dy, -0.1, 0.75)
    col = sb.mix(f, cool, warm)
    bg = sb.n("ShaderNodeBackground")
    sb.l(col, bg.inputs[0])
    bg.inputs[1].default_value = strength
    sb.finish(bg.outputs[0])


# ------------------------------------------------------------------ painted light beams
def light_beams(name, beams, color="#ffc0a0", y=0.0, angle_deg=None, seed=0, strength=1.0):
    """Soft volumetric-looking shafts as cards (no volume / alpha noise).
    beams: list of (x_top, z_top, length, width_top, width_bot, alpha).
    Direction follows the sun as projected on screen (down-left)."""
    import bmesh as _bm
    d = Vector((-SUN_DIR.x, 0.0, -SUN_DIR.z)).normalized() if angle_deg is None else \
        Vector((-math.cos(math.radians(angle_deg)), 0, -math.sin(math.radians(angle_deg))))
    perp = Vector((-d.z, 0, d.x))
    m = bpy.data.materials.new(name)
    sb = SB(m)
    uv = sb.sep(sb.coord("UV"))
    du = sb.m("DIVIDE", sb.m("SUBTRACT", uv[0], 0.5), 0.2)
    across = sb.m("EXPONENT", sb.m("MULTIPLY", sb.m("MULTIPLY", du, du), -1.0))
    along = sb.m("MULTIPLY", sb.mapr(uv[1], 0.0, 0.3, 0.0, 1.0, interp="SMOOTHSTEP"),
                 sb.mapr(uv[1], 1.0, 0.35, 0.0, 1.0, interp="SMOOTHSTEP"))
    pos = sb.geo("Position")
    streak = sb.noise(sb.mapv(pos, scale=(4.0, 4.0, 0.25)), scale=1.0, detail=2, w=seed, dims="4D")
    at = sb.n("ShaderNodeAttribute")
    at.attribute_type = "OBJECT"
    at.attribute_name = "beam_a"
    a = sb.m("MULTIPLY", sb.m("MULTIPLY", across, along), sb.m("MULTIPLY", at.outputs["Fac"], 1.5))
    a = sb.m("MULTIPLY", a, sb.mapr(streak, 0.3, 0.7, 0.5, 1.0))
    sh = sb.mixsh(a, sb.transparent(), sb.emit(color, strength))
    sb.finish(sh)
    obs = []
    for k, (x, z, ln, w0, w1, a_) in enumerate(beams):
        bm = _bm.new()
        uvl = bm.loops.layers.uv.new("UVMap")
        p0 = Vector((x, y, z))
        p1 = p0 + d * ln
        vs = [bm.verts.new(p0 - perp * w0 / 2), bm.verts.new(p0 + perp * w0 / 2),
              bm.verts.new(p1 + perp * w1 / 2), bm.verts.new(p1 - perp * w1 / 2)]
        f = bm.faces.new(vs)
        for lp, uvv in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
            lp[uvl].uv = uvv
        ob = bm_to_obj(f"{name}{k}", bm, m, smooth=False)
        ob["beam_a"] = a_
        ob.visible_shadow = False
        ob.visible_diffuse = False
        ob.visible_glossy = False
        obs.append(ob)
    return obs
