"""Helpers for the Mosswing UI art kit, "silhouette" direction (blender/ui_art.py).

Everything is a black organic form like the game's world: 2D outlines extruded,
converted to mesh, voxel-remeshed and noise-displaced so the edges are soft and
irregular, then lit only by a thin neutral backlight rim. Glows are neutral light
cards (emission with an alpha falloff computed from a signed-distance field), so
9-slice pieces stay stretchable.

Conventions: orthographic camera looking along +Y at the XZ plane, 100 px per
Blender unit, origin at the image centre. Things behind the UI have +Y.
"""
import math
import random

import bpy
import bmesh
from mathutils import Vector, noise

from common import NB, new_mat, hexcol, add_light, mesh_object, shade_smooth, link, reset_scene, ortho_camera
import flora

PX = 0.01  # one pixel in Blender units
RIM = "#f3f1ec"      # neutral near-white rim / glow
INK = "#070707"


# ------------------------------------------------------------------ scene
def setup(w, h, samples, opaque=False):
    s = reset_scene(w, h, samples=samples, transparent=not opaque)
    s.view_settings.view_transform = "AgX"
    s.view_settings.look = "AgX - Medium High Contrast"
    s.cycles.max_bounces = 4
    s.world.node_tree.nodes["Background"].inputs[0].default_value = hexcol("#121314")
    s.world.node_tree.nodes["Background"].inputs[1].default_value = 0.12
    ortho_camera(0.0, 0.0, max(w, h) / 100.0)
    return s


def aim(ob, target):
    d = Vector(target) - ob.location
    ob.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()


def light(kind, loc, target, energy, color, size=1.0):
    ob = add_light(kind, loc, energy=energy, color=hexcol(color), size=size)
    if kind == 'AREA':
        ob.data.size = size
    aim(ob, target)
    return ob


def lights_back(scale=1.0, power=1.0):
    """Backlight only: two lights behind and above the shapes skim their edges; a
    very faint cool front fill keeps the black from going flat."""
    k = scale
    light('AREA', (-2.2 * k, 2.4 * k, 1.6 * k), (0, 0, 0), 520 * power * k * k, RIM, size=1.4 * k)
    light('AREA', (2.2 * k, 2.4 * k, 1.4 * k), (0, 0, 0), 480 * power * k * k, RIM, size=1.4 * k)
    light('AREA', (0, 2.2 * k, -2.0 * k), (0, 0, 0), 260 * power * k * k, RIM, size=1.6 * k)
    light('AREA', (0, -4.0 * k, 0.8 * k), (0, 0, 0), 18 * k * k, "#9aa4ab", size=4 * k)


# ------------------------------------------------------------------ outlines
def rounded_rect(w, h, r, seed=0, jitter=0.6, wobble=2.5, chips=0, step=5):
    """Points (x, z) of a rounded rectangle centred at 0 (sizes in px), with a
    noisy, organic edge. `chips` bites a few notches out of the edge."""
    rnd = random.Random(seed)
    w, h, r = w * PX, h * PX, r * PX
    pts = []
    corners = [(w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180), (w / 2 - r, -h / 2 + r, 270)]
    for cx, cz, a0 in corners:
        for i in range(11):
            a = math.radians(a0 + 9 * i)
            pts.append([cx + math.cos(a) * r, cz + math.sin(a) * r])
    dense = []
    for i in range(len(pts)):
        a, b = pts[i], pts[(i + 1) % len(pts)]
        n = max(1, int(math.hypot(b[0] - a[0], b[1] - a[1]) / (step * PX)))
        for k in range(n):
            t = k / n
            dense.append([a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t])
    off = rnd.uniform(0, 100)
    out = []
    for i, (x, z) in enumerate(dense):
        L = math.hypot(x, z) or 1
        d = (noise.noise(Vector((x * 2.2 + off, z * 2.2, 0))) * wobble + rnd.uniform(-1, 1) * jitter) * PX
        out.append([x + x / L * d, z + z / L * d])
    for _ in range(chips):
        i = rnd.randrange(len(out))
        width = rnd.randint(2, 4)
        for j in range(-width, width + 1):
            k = (i + j) % len(out)
            x, z = out[k]
            L = math.hypot(x, z) or 1
            depth = (width + 1 - abs(j)) * rnd.uniform(1.0, 2.0) * PX
            out[k] = [x - x / L * depth, z - z / L * depth]
    return out


def star_pts(r_out, r_in, seed=0):
    rnd = random.Random(seed)
    pts = []
    for i in range(10):
        a = math.pi / 2 + i * math.pi / 5
        r = (r_out if i % 2 == 0 else r_in) * PX * (1 + rnd.uniform(-0.04, 0.04))
        pts.append([math.cos(a) * r, math.sin(a) * r])
    return pts


def circle_pts(r, n=72, seed=0, jitter=0.5, wobble=2.0):
    rnd = random.Random(seed)
    off = rnd.uniform(0, 50)
    pts = []
    for i in range(n):
        a = 2 * math.pi * i / n
        rr = r * PX + (noise.noise(Vector((math.cos(a) * 2 + off, math.sin(a) * 2, 0))) * wobble + rnd.uniform(-1, 1) * jitter) * PX
        pts.append([math.cos(a) * rr, math.sin(a) * rr])
    return pts


def shape(name, loops, depth_px, bevel_px, mat=None, bres=4, y=0.0):
    """Extruded, bevelled 2D curve facing the camera (nested loops become holes)."""
    cu = bpy.data.curves.new(name, 'CURVE')
    cu.dimensions = '2D'
    cu.fill_mode = 'BOTH'
    cu.extrude = max(0.0, depth_px * PX / 2 - bevel_px * PX)
    cu.bevel_depth = bevel_px * PX
    cu.bevel_resolution = bres
    for loop in loops:
        sp = cu.splines.new('POLY')
        sp.points.add(len(loop) - 1)
        for i, (x, z) in enumerate(loop):
            sp.points[i].co = (x, z, 0, 1)
        sp.use_cyclic_u = True
    ob = bpy.data.objects.new(name, cu)
    link(ob)
    ob.rotation_euler = (math.pi / 2, 0, 0)
    ob.location = (0, y, 0)
    if mat:
        ob.data.materials.append(mat)
    return ob


def to_mesh(ob):
    bpy.context.view_layer.objects.active = ob
    for o in bpy.context.scene.objects:
        o.select_set(o == ob)
    bpy.ops.object.convert(target='MESH')
    return bpy.context.view_layer.objects.active


def organic(ob, voxel_px=1.2, disp_px=3.0, scale=0.22, seed=0, smooth=0.5):
    """Soft, irregular silhouette edge: voxel remesh + low-frequency noise + smooth."""
    if ob.type != 'MESH':
        ob = to_mesh(ob)
    rm = ob.modifiers.new("remesh", "REMESH")
    rm.mode = "VOXEL"
    rm.voxel_size = voxel_px * PX
    tex = bpy.data.textures.new(f"org{seed}", "CLOUDS")
    tex.noise_scale = scale
    tex.noise_depth = 3
    dp = ob.modifiers.new("disp", "DISPLACE")
    dp.texture = tex
    dp.texture_coords = 'GLOBAL'
    dp.strength = disp_px * PX
    sm = ob.modifiers.new("smooth", "SMOOTH")
    sm.factor = smooth
    sm.iterations = 3
    shade_smooth(ob)
    return ob


def tendril(bm, pts_px, r0_px, r1_px=0.8, ring=7, y=0.0):
    """A thin root (tapered sweep) through pixel-space points."""
    pts = [Vector((x * PX, y, z * PX)) for x, z in pts_px]
    n = len(pts)
    radii = [(r0_px + (r1_px - r0_px) * (i / (n - 1))) * PX for i in range(n)]
    flora.tube(bm, pts, radii, ring=ring, bark=0.08, cap=True)


def curl(x, z, dx, dz, n=10, wind=1.6, seed=0):
    """Pixel-space points of a tendril that hangs/reaches along (dx, dz) and curls at the tip."""
    rnd = random.Random(seed)
    pts = []
    L = math.hypot(dx, dz)
    ux, uz = dx / L, dz / L
    nx, nz = -uz, ux
    side = 1 if rnd.random() < 0.5 else -1
    for i in range(n + 1):
        t = i / n
        bend = side * (t ** 2.2) * wind * L * 0.18
        wav = math.sin(t * 5 + seed) * L * 0.04
        pts.append((x + ux * L * t + nx * (bend + wav), z + uz * L * t + nz * (bend + wav)))
    # tip curl
    tx, tz = pts[-1]
    r = L * 0.06
    for j in range(1, 6):
        a = j * 0.9
        pts.append((tx + nx * side * r * (1 - math.cos(a)) + ux * r * math.sin(a), tz + nz * side * r * (1 - math.cos(a)) + uz * r * math.sin(a)))
    return pts


def finish_bm(name, bm, mat):
    if not len(bm.verts):
        bm.free()
        return None
    ob = mesh_object(name, bm)
    shade_smooth(ob)
    ob.data.materials.append(mat)
    return ob


# ------------------------------------------------------------------ materials
def mat_ink(name, rim=0.6, rim_pow=4.0, inner=0.0):
    """Near-black, slightly satin; a thin neutral fresnel rim so the silhouette reads
    on dark scenes. `inner` adds a very faint lift on the face (hover states)."""
    mat = new_mat(name)
    nb = NB(mat)
    p = nb.n("ShaderNodeBsdfPrincipled")
    p.inputs["Base Color"].default_value = hexcol(INK)
    p.inputs["Roughness"].default_value = 0.55
    lw = nb.n("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.3
    edge = nb.math("POWER", lw.outputs["Facing"], rim_pow)          # Facing: 0 = toward camera, 1 = grazing edge
    strength = nb.math("ADD", nb.math("MULTIPLY", edge, rim), inner)
    p.inputs["Emission Color"].default_value = hexcol(RIM)
    nb.l(strength, p.inputs["Emission Strength"])
    nb.finish(p.outputs[0])
    return mat


def mat_white(name, emit=1.4):
    """Soft-white inlay that glows faintly (icon symbols, eyes)."""
    mat = new_mat(name)
    nb = NB(mat)
    p = nb.n("ShaderNodeBsdfPrincipled")
    p.inputs["Base Color"].default_value = hexcol("#f2f1ec")
    p.inputs["Roughness"].default_value = 0.5
    p.inputs["Emission Color"].default_value = hexcol("#f2f1ec")
    p.inputs["Emission Strength"].default_value = emit
    nb.finish(p.outputs[0])
    return mat


def _xz(nb):
    geo = nb.n("ShaderNodeNewGeometry")
    sep = nb.n("ShaderNodeSeparateXYZ")
    nb.l(geo.outputs["Position"], sep.inputs[0])
    return sep.outputs[0], sep.outputs[2]


def _length(nb, a, b):
    return nb.math("SQRT", nb.math("ADD", nb.math("MULTIPLY", a, a), nb.math("MULTIPLY", b, b)))


def sdf_rect(nb, hw, hh, r):
    """Signed distance (units) to a rounded rect of half-size hw, hh, corner r."""
    x, z = _xz(nb)
    qx = nb.math("SUBTRACT", nb.math("ABSOLUTE", x), hw - r)
    qz = nb.math("SUBTRACT", nb.math("ABSOLUTE", z), hh - r)
    outside = _length(nb, nb.math("MAXIMUM", qx, 0.0), nb.math("MAXIMUM", qz, 0.0))
    inside = nb.math("MINIMUM", nb.math("MAXIMUM", qx, qz), 0.0)
    return nb.math("SUBTRACT", nb.math("ADD", outside, inside), r)


def sdf_ellipse(nb, a, b):
    x, z = _xz(nb)
    # approximate distance in units: normalised ellipse distance scaled by the smaller radius
    return nb.math("MULTIPLY", nb.math("SUBTRACT", _length(nb, nb.math("DIVIDE", x, a), nb.math("DIVIDE", z, b)), 1.0), min(a, b))


def _falloff(nb, d, reach):
    mr = nb.n("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP")
    nb.l(d, mr.inputs["Value"])
    mr.inputs["From Min"].default_value = 0.0
    mr.inputs["From Max"].default_value = reach
    mr.inputs["To Min"].default_value = 1.0
    mr.inputs["To Max"].default_value = 0.0
    return mr.outputs["Result"]


def glow_card(name, w_px, h_px, field, reach, strength, alpha, y=0.3, color=RIM, haze=0.0):
    """A camera-facing light card: emission whose alpha follows a falloff of a
    distance field. field(nb) -> distance node (units); 'ring' fields use abs()."""
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=0.5)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    ob = bpy.data.objects.new(name, me)
    link(ob)
    ob.rotation_euler = (math.pi / 2, 0, 0)
    ob.scale = (w_px * PX, h_px * PX, 1)
    ob.location = (0, y, 0)
    mat = new_mat(name)
    nb = NB(mat)
    d = field(nb)
    f = _falloff(nb, nb.math("MAXIMUM", d, 0.0), reach)
    f = nb.math("POWER", f, 1.6)
    if haze:
        tex = nb.n("ShaderNodeTexNoise")
        tex.inputs["Scale"].default_value = 3.0
        tex.inputs["Detail"].default_value = 4.0
        geo = nb.n("ShaderNodeNewGeometry")
        nb.l(geo.outputs["Position"], tex.inputs["Vector"])
        f = nb.math("MULTIPLY", f, nb.math("ADD", 1.0 - haze, nb.math("MULTIPLY", tex.outputs["Fac"], haze * 1.4)))
    a = nb.math("MULTIPLY", f, alpha, clamp=True)
    em = nb.emission(hexcol(color), strength)
    tr = nb.n("ShaderNodeBsdfTransparent")
    mx = nb.n("ShaderNodeMixShader")
    nb.l(a, mx.inputs[0])
    nb.l(tr.outputs[0], mx.inputs[1])
    nb.l(em, mx.inputs[2])
    nb.finish(mx.outputs[0])
    me.materials.append(mat)
    ob.visible_shadow = False
    return ob
