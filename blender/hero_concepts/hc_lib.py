"""Shared rig for the Mosswing hero-concept renders.

Every concept: round body of radius R=1 at the origin, creature faces +X (screen right),
camera in front on -Y.  Common pieces: the signature eyes, the lighting rig, rotor
motion-blur helper, render + glow post.

CLI for every concept script:  python <concept>.py [idle|action] [preview|final]
"""
import math
import os
import random
import sys

import bpy
import bmesh
from mathutils import Vector, Matrix, noise

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hc_common import hexcol, NB, new_mat, link  # noqa: E402,F401
from hc_base import *  # noqa: E402,F401,F403
from hc_base import obj, area, principled, mix_shader, add_shader, noise_tex, voronoi, coord, bump_node, translucent  # noqa

OUT = "/tmp/claude-0/concepts"
R = 1.0
VIEW_W = 5.2          # world units visible across the frame
VIEW_CZ = 0.15        # frame centre height


def args():
    pose = sys.argv[1] if len(sys.argv) > 1 else "idle"
    qual = sys.argv[2] if len(sys.argv) > 2 else "preview"
    return pose, qual


# ===================================================================== scene
def scene(qual="preview", samples=None, glass=False):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    s.cycles.device = "CPU"
    px = {"final": 768, "mid": 512}.get(qual, 320)
    s.cycles.samples = samples or {"final": 128, "mid": 64}.get(qual, 40)
    s.cycles.use_denoising = True
    s.cycles.use_adaptive_sampling = True
    s.cycles.adaptive_threshold = 0.015 if qual == "final" else 0.05
    s.cycles.max_bounces = 10
    s.cycles.diffuse_bounces = 3
    s.cycles.glossy_bounces = 4
    s.cycles.transmission_bounces = 12
    s.cycles.transparent_max_bounces = 24
    s.cycles.volume_bounces = 1
    s.cycles.caustics_reflective = False
    s.cycles.caustics_refractive = False
    s.cycles.blur_glossy = 1.0
    s.render.resolution_x = px
    s.render.resolution_y = px
    s.render.resolution_percentage = 100
    s.render.film_transparent = True
    s.cycles.film_transparent_glass = glass
    s.render.filter_size = 1.3
    s.render.image_settings.file_format = "PNG"
    s.render.image_settings.color_mode = "RGBA"
    s.render.image_settings.color_depth = "16"
    s.view_settings.view_transform = "AgX"
    try:
        s.view_settings.look = "AgX - Medium High Contrast"
    except TypeError:
        pass
    s.render.threads_mode = "FIXED"
    s.render.threads = 4
    wd = bpy.data.worlds.new("World")
    wd.use_nodes = True
    bg = wd.node_tree.nodes.get("Background")
    bg.inputs[0].default_value = hexcol("#56607a")
    bg.inputs[1].default_value = 0.06
    s.world = wd
    # long-lens perspective camera straight in front (spheres still read as circles)
    cam_data = bpy.data.cameras.new("Cam")
    cam_data.lens = 135
    cam_data.sensor_width = 36
    dist = 135 / 36 * VIEW_W
    cam_data.clip_start = 1
    cam_data.clip_end = 100
    cam = bpy.data.objects.new("Cam", cam_data)
    s.collection.objects.link(cam)
    cam.location = (0, -dist, VIEW_CZ)
    cam.rotation_euler = (math.radians(90), 0, 0)
    s.camera = cam
    s.frame_set(1)
    return s


def motion_blur(shutter=0.5):
    s = bpy.context.scene
    s.render.use_motion_blur = True
    s.render.motion_blur_shutter = shutter
    s.render.motion_blur_position = "CENTER"


def spin(ob, axis_index, deg_per_frame):
    """Key a spin so motion blur smears it (render frame 1, keys at 0 and 2)."""
    base = ob.rotation_euler[axis_index]
    for f, k in ((0, -1), (1, 0), (2, 1)):
        ob.rotation_euler[axis_index] = base + math.radians(deg_per_frame) * k
        ob.keyframe_insert("rotation_euler", index=axis_index, frame=f)
    ad = ob.animation_data
    try:
        for fc in ad.action.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation = "LINEAR"
    except Exception:
        pass
    ob.rotation_euler[axis_index] = base


# ===================================================================== lights
def lights(key=1.0, rim=1.0, rim_col="#ffe0b0", rim2_col=None, fill=1.0, fill_col="#9fb0d0",
           key_col="#fff3e2", top=1.0):
    """Key from front-top-left, two strong rims from behind, cool fill from low front."""
    out = []
    out.append(area((-3.2, -5.0, 4.2), (0, 0, 0), 160 * key, size=1.2, color=hexcol(key_col)))
    rc2 = rim2_col or rim_col
    out.append(area((3.6, 3.2, 1.6), (0, 0, 0.1), 900 * rim, size=1.4, color=hexcol(rim_col)))
    out.append(area((-3.8, 3.0, 2.4), (0, 0, 0.1), 700 * rim, size=1.4, color=hexcol(rc2)))
    if top:
        out.append(area((0.4, 2.0, 4.5), (0, 0, 0), 380 * top, size=1.8, color=hexcol(rim_col)))
    if fill:
        f = area((1.5, -5.0, -3.2), (0, 0, 0), 90 * fill, size=7.0, color=hexcol(fill_col))
        f.data.specular_factor = 0.15
        out.append(f)
    return out


# ===================================================================== eyes
EYES = [(0.03, 0.12, 0.30), (0.54, 0.15, 0.26)]


def mat_eyeball(name="eyeball"):
    """Sclera + amber iris + pupil computed in the eye object's local space (+Z = gaze)."""
    mat = new_mat(name)
    nb = NB(mat)
    oc = coord(nb, "Object")
    sep = nb.n("ShaderNodeSeparateXYZ")
    nb.l(oc, sep.inputs[0])
    x, y, z = sep.outputs[0], sep.outputs[1], sep.outputs[2]
    r = nb.math("SQRT", nb.math("ADD", nb.math("MULTIPLY", x, x), nb.math("MULTIPLY", y, y)))
    front = nb.math("GREATER_THAN", z, 0.0)
    r = nb.math("ADD", r, nb.math("MULTIPLY", nb.math("SUBTRACT", 1.0, front), 5.0))  # back half: r big
    ang = nb.n("ShaderNodeMath", operation="ARCTAN2")
    nb.l(y, ang.inputs[0])
    nb.l(x, ang.inputs[1])
    # radial striations
    stri = nb.n("ShaderNodeTexNoise")
    stri.noise_dimensions = "2D"
    stri.inputs["Scale"].default_value = 1.0
    stri.inputs["Detail"].default_value = 3
    comb = nb.n("ShaderNodeCombineXYZ")
    nb.l(nb.math("MULTIPLY", ang.outputs[0], 7.0), comb.inputs[0])
    nb.l(nb.math("MULTIPLY", r, 2.0), comb.inputs[1])
    nb.l(comb.outputs[0], stri.inputs["Vector"])
    s_ = stri.outputs["Fac"]
    IR, PR = 0.66, 0.33
    iris_t = nb.math("DIVIDE", nb.math("SUBTRACT", r, PR), IR - PR)  # 0 at pupil edge .. 1 at limbus
    # caustic: lower half of the iris brighter (light enters from above, pools below)
    low = nb.math("MULTIPLY", nb.math("SUBTRACT", 0.0, y), 1.2)
    iris_c = nb.ramp(iris_t, [(0.0, hexcol("#ffb43a")), (0.45, hexcol("#f08a1c")),
                              (0.82, hexcol("#b0480c")), (1.0, hexcol("#3a1606"))])
    iris_c = nb.mix_rgb(nb.math("MULTIPLY", nb.math("MAXIMUM", low, 0.0), 0.7), iris_c, hexcol("#ffd070"))
    iris_c = nb.mix_rgb(nb.math("MULTIPLY", s_, 0.45), iris_c, hexcol("#5a2408"), "MULTIPLY")
    pupil_c = hexcol("#080403")
    sclera_c = nb.ramp(r, [(0.0, hexcol("#ffffff")), (0.85, hexcol("#fbf4ea")), (1.0, hexcol("#d9c9b6"))])
    aa = 0.025
    mr = nb.n("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = IR - aa
    mr.inputs["From Max"].default_value = IR + aa
    mr.inputs["To Min"].default_value = 1.0
    mr.inputs["To Max"].default_value = 0.0
    nb.l(r, mr.inputs["Value"])
    m_iris = mr.outputs[0]
    mp = nb.n("ShaderNodeMapRange")
    mp.inputs["From Min"].default_value = PR - aa
    mp.inputs["From Max"].default_value = PR + aa
    mp.inputs["To Min"].default_value = 1.0
    mp.inputs["To Max"].default_value = 0.0
    nb.l(r, mp.inputs["Value"])
    m_pup = mp.outputs[0]
    col = nb.mix_rgb(m_iris, sclera_c, iris_c)
    col = nb.mix_rgb(m_pup, col, pupil_c)
    # emission: sclera faint (reads in the dark), iris glows warm, pupil none
    em = nb.math("ADD", nb.math("MULTIPLY", nb.math("SUBTRACT", 1.0, m_iris), 0.32),
                 nb.math("MULTIPLY", nb.math("SUBTRACT", m_iris, m_pup), 0.95))
    p = nb.n("ShaderNodeBsdfPrincipled")
    nb.l(col, p.inputs["Base Color"])
    p.inputs["Roughness"].default_value = 0.35
    p.inputs["Subsurface Weight"].default_value = 0.25
    p.inputs["Subsurface Radius"].default_value = (0.3, 0.15, 0.1)
    p.inputs["Subsurface Scale"].default_value = 0.05
    p.inputs["Coat Weight"].default_value = 1.0
    p.inputs["Coat Roughness"].default_value = 0.04
    p.inputs["Coat IOR"].default_value = 1.45
    nb.l(col, p.inputs["Emission Color"])
    nb.l(em, p.inputs["Emission Strength"])
    nb.finish(p.outputs[0])
    return mat


def eyes(look=(0.5, -0.85, 0.12), lid_col="#0a0806", lid=True, body_r=R, embed=0.36, pupil_scale=1.0,
         lid_rough=0.5, lid_mat=None, offset=(0, 0, 0), lid_rho=1.1, lid_k=0.5):
    """The signature Mosswing eyes on a body of radius body_r centred at origin."""
    out = []
    em = mat_eyeball()
    hl = new_mat("eyehl")
    nb = NB(hl)
    nb.finish(nb.emission(hexcol("#fffaf0"), 9.0))
    if lid and lid_mat is None:
        lid_mat = new_mat("lid")
        nb = NB(lid_mat)
        nb.finish(principled(nb, hexcol(lid_col), max(lid_rough, 0.45), 0.35))
    lk = Vector(look).normalized()
    q = lk.to_track_quat("Z", "Y").to_matrix().to_4x4()
    off = Vector(offset)
    for sx, sz, er in EYES:
        sx *= body_r
        sz *= body_r
        er *= body_r
        y = -math.sqrt(max(0.0, body_r ** 2 - sx * sx - sz * sz))
        p = Vector((sx, y, sz))
        d = p.normalized()
        c = p - d * er * embed + off
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=64, v_segments=40, radius=1.0)
        # cornea bulge
        for v in bm.verts:
            if v.co.z > 0.7:
                t = (v.co.z - 0.7) / 0.3
                v.co *= 1.0 + 0.07 * t * t
        ob = obj("eye", bm, em)
        ob.matrix_world = Matrix.Translation(c) @ q @ Matrix.Scale(er, 4)
        ob.visible_glossy = False   # no smeary eye reflections on glossy bodies
        out.append(ob)
        if lid:
            bm = bmesh.new()
            bmesh.ops.create_uvsphere(bm, u_segments=48, v_segments=24, radius=er * lid_rho,
                                      matrix=Matrix.Translation(c - d * er * lid_k))
            out.append(obj("lid", bm, lid_mat))
        # catch-lights: one bold, one tiny, upper-left of the pupil in screen space
        front = c + lk * er * 1.04
        for o2, rr in ((Vector((-0.30, 0, 0.32)), 0.17), (Vector((0.26, 0, -0.26)), 0.075)):
            bm = bmesh.new()
            bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=10, radius=er * rr,
                                      matrix=Matrix.Translation(front + o2 * er + Vector((0, -0.02, 0))))
            h = obj("hl", bm, hl)
            h.visible_shadow = False
            h.visible_glossy = False
            out.append(h)
    return out


# ===================================================================== geometry helpers
def sphere(name, mat, r=R, seg=128, rings=96, loc=(0, 0, 0), scale=(1, 1, 1)):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=rings, radius=r)
    ob = obj(name, bm, mat)
    ob.location = loc
    ob.scale = scale
    return ob


def parent_all(objs, parent):
    bpy.context.view_layer.update()
    for o in objs:
        mw = o.matrix_world.copy()
        o.parent = parent
        o.matrix_parent_inverse = parent.matrix_world.inverted()
        o.matrix_world = mw


def empty(name, loc=(0, 0, 0)):
    e = bpy.data.objects.new(name, None)
    link(e)
    e.location = loc
    return e


def emit_mat(name, col, strength):
    m = new_mat(name)
    nb = NB(m)
    nb.finish(nb.emission(hexcol(col), strength))
    return m


# ===================================================================== render + post
def render_raw(path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    s = bpy.context.scene
    s.render.filepath = path
    bpy.ops.render.render(write_still=True)
    print("  ->", path, flush=True)


def glow_post(src, dst, strength=0.55, radius=0.035, threshold=0.55):
    """Soft bloom around bright pixels; extends alpha so the glow survives compositing."""
    import numpy as np
    from PIL import Image, ImageFilter
    im = Image.open(src)
    a = np.asarray(im).astype(np.float32)
    if a.max() > 255:
        a /= 65535.0
    else:
        a /= 255.0
    rgb, al = a[..., :3], a[..., 3:4]
    lum = rgb.max(axis=2, keepdims=True)
    bright = np.clip((lum - threshold) / (1 - threshold), 0, 1) * rgb * al
    h, w = rgb.shape[:2]
    glow = np.zeros_like(rgb)
    for rr, wt in ((radius * 0.25, 0.5), (radius, 0.35), (radius * 3, 0.25)):
        im8 = Image.fromarray((np.clip(bright, 0, 1) * 255).astype(np.uint8))
        b = np.asarray(im8.filter(ImageFilter.GaussianBlur(rr * w))).astype(np.float32) / 255.0
        glow += b * wt
    glow *= strength
    # premultiplied over: colour = rgb*al + glow ; alpha = al + glowlum*(1-al)
    gl = glow.max(axis=2, keepdims=True)
    out_a = np.clip(al + gl * (1 - al), 0, 1)
    pm = rgb * al + glow
    out_rgb = np.where(out_a > 1e-4, pm / np.maximum(out_a, 1e-4), 0)
    out = np.concatenate([np.clip(out_rgb, 0, 1), out_a], axis=2)
    Image.fromarray((out * 255 + 0.5).astype(np.uint8), "RGBA").save(dst)
    print("  glow ->", dst, flush=True)


def finish(name, pose, qual, glow=0.55, threshold=0.55):
    tag = "" if pose == "idle" else "_action"
    if qual == "final":
        raw = f"{OUT}/raw/{name}{tag}.png"
        dst = f"{OUT}/{name}{tag}.png"
    else:
        raw = f"{OUT}/wip/{name}{tag}_raw.png"
        dst = f"{OUT}/wip/{name}{tag}.png"
    render_raw(raw)
    glow_post(raw, dst, glow, threshold=threshold)
