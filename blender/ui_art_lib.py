"""Helpers for the Mosswing UI art kit (blender/ui_art.py).

Conventions: orthographic camera looking along +Y at the XZ plane, 100 px per
Blender unit, origin at the image centre. Shapes are 2D curves (extruded and
bevelled) so their edges read as carved, with hand-jittered outlines.
"""
import math
import random

import bpy
import bmesh
from mathutils import Vector, Matrix, noise

from common import NB, new_mat, hexcol, add_light, mesh_object, shade_smooth, link, reset_scene, ortho_camera
import flora

PX = 0.01  # one pixel in Blender units


# ------------------------------------------------------------------ scene
def setup(w, h, samples):
    s = reset_scene(w, h, samples=samples, transparent=True)
    s.view_settings.view_transform = "AgX"
    s.view_settings.look = "AgX - Medium High Contrast"
    s.cycles.max_bounces = 6
    s.world.node_tree.nodes["Background"].inputs[0].default_value = hexcol("#2a2119")
    s.world.node_tree.nodes["Background"].inputs[1].default_value = 0.22
    ortho_camera(0.0, 0.0, w / 100.0)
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


def lights_carved(warm=1.0, key="#ffdcaa", rim="#ffc98a", fill="#8fa3b0", scale=1.0):
    """Grazing key from above-front (lights bevels and moss), warm side rims from
    behind, and a faint cool front fill so the dark bodies keep some form."""
    k = scale
    light('AREA', (0, -1.3 * k, 3.4 * k), (0, 0, 0), 560 * warm * k * k, key, size=2.2 * k)   # grazing: lights top bevels
    light('AREA', (-3.0 * k, 0.8 * k, 1.4 * k), (0, 0, 0), 330 * warm * k * k, rim, size=1.4 * k)
    light('AREA', (3.0 * k, 0.8 * k, 1.2 * k), (0, 0, 0), 300 * warm * k * k, rim, size=1.4 * k)
    light('AREA', (0, -4.0 * k, -0.8 * k), (0, 0, 0), 45 * k * k, fill, size=4 * k)


# ------------------------------------------------------------------ outlines
def rounded_rect(w, h, r, seed=0, jitter=0.6, wobble=1.4, chips=0, n_per=10):
    """Points (x, z) of a rounded rectangle centred at 0, sizes in px; jittered so
    the outline reads as hand-carved. `chips` cuts a few small notches."""
    rnd = random.Random(seed)
    w, h, r = w * PX, h * PX, r * PX
    pts = []
    corners = [(w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180), (w / 2 - r, -h / 2 + r, 270)]
    for cx, cz, a0 in corners:
        for i in range(n_per + 1):
            a = math.radians(a0 + 90 * i / n_per)
            pts.append([cx + math.cos(a) * r, cz + math.sin(a) * r])
    # densify straight runs
    dense = []
    for i in range(len(pts)):
        a, b = pts[i], pts[(i + 1) % len(pts)]
        seg = math.hypot(b[0] - a[0], b[1] - a[1])
        n = max(1, int(seg / (6 * PX)))
        for k in range(n):
            t = k / n
            dense.append([a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t])
    off = rnd.uniform(0, 100)
    out = []
    for i, (x, z) in enumerate(dense):
        nx, nz = x, z
        L = math.hypot(nx, nz) or 1
        d = (noise.noise(Vector((x * 3 + off, z * 3, 0))) * wobble + rnd.uniform(-1, 1) * jitter) * PX
        out.append([x + nx / L * d, z + nz / L * d])
    for _ in range(chips):
        i = rnd.randrange(len(out))
        for j in range(-2, 3):
            k = (i + j) % len(out)
            x, z = out[k]
            L = math.hypot(x, z) or 1
            depth = (3 - abs(j)) * rnd.uniform(1.0, 2.2) * PX
            out[k] = [x - x / L * depth, z - z / L * depth]
    return out


def star_pts(r_out, r_in, seed=0, jitter=0.5):
    rnd = random.Random(seed)
    pts = []
    for i in range(10):
        a = math.pi / 2 + i * math.pi / 5
        r = (r_out if i % 2 == 0 else r_in) * PX * (1 + rnd.uniform(-1, 1) * jitter * 0.02)
        pts.append([math.cos(a) * r, math.sin(a) * r])
    return pts


def circle_pts(r, n=64, seed=0, jitter=0.5, wobble=1.0):
    rnd = random.Random(seed)
    off = rnd.uniform(0, 50)
    pts = []
    for i in range(n):
        a = 2 * math.pi * i / n
        rr = r * PX + (noise.noise(Vector((math.cos(a) * 2 + off, math.sin(a) * 2, 0))) * wobble + rnd.uniform(-1, 1) * jitter) * PX
        pts.append([math.cos(a) * rr, math.sin(a) * rr])
    return pts


def shape(name, loops, depth_px, bevel_px, mat=None, bres=4, y=0.0):
    """Extruded, bevelled 2D curve facing the camera. loops: list of point lists
    (nested loops become holes). depth_px = full thickness."""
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


# ------------------------------------------------------------------ materials
def mat_wood(name, base="#1a120c", hi="#3a2818", rough=0.78, bump=0.55, scale=1.0, grain_dir='X'):
    m = new_mat(name)
    nb = NB(m)
    tc = nb.n("ShaderNodeTexCoord")
    mp = nb.n("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1.0 * scale, 6.0 * scale, 1.0) if grain_dir == 'X' else (6.0 * scale, 1.0 * scale, 1.0)
    nb.l(tc.outputs["Object"], mp.inputs["Vector"])
    wave = nb.n("ShaderNodeTexWave")
    wave.wave_type = 'BANDS'
    wave.bands_direction = 'Y' if grain_dir == 'X' else 'X'
    wave.inputs["Scale"].default_value = 2.5
    wave.inputs["Distortion"].default_value = 7.0
    wave.inputs["Detail"].default_value = 6.0
    wave.inputs["Detail Roughness"].default_value = 0.6
    nb.l(mp.outputs["Vector"], wave.inputs["Vector"])
    nz = nb.n("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 9.0
    nz.inputs["Detail"].default_value = 8.0
    nb.l(tc.outputs["Object"], nz.inputs["Vector"])
    f = nb.math("MULTIPLY", nb.math("ADD", wave.outputs["Fac"], nz.outputs["Fac"]), 0.5)
    col = nb.ramp(f, [(0.25, hexcol(base)), (0.75, hexcol(hi))])
    p = nb.n("ShaderNodeBsdfPrincipled")
    nb.l(col, p.inputs["Base Color"])
    p.inputs["Roughness"].default_value = rough
    b = nb.n("ShaderNodeBump")
    b.inputs["Strength"].default_value = bump
    b.inputs["Distance"].default_value = 0.02
    nb.l(f, b.inputs["Height"])
    nb.l(b.outputs["Normal"], p.inputs["Normal"])
    nb.finish(p.outputs[0])
    return m


def mat_stone(name, base="#151312", hi="#2c2824", cracks=0.0, crack_scale=1.6, moss=0.0, rough=0.85):
    """Stone with noise mottling, optional voronoi cracks and moss on up-facing bevels."""
    m = new_mat(name)
    nb = NB(m)
    tc = nb.n("ShaderNodeTexCoord")
    nz = nb.n("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 6.0
    nz.inputs["Detail"].default_value = 10.0
    nz.inputs["Roughness"].default_value = 0.62
    nb.l(tc.outputs["Object"], nz.inputs["Vector"])
    col = nb.ramp(nz.outputs["Fac"], [(0.3, hexcol(base)), (0.7, hexcol(hi))])
    height = nz.outputs["Fac"]
    if cracks > 0:
        vo = nb.n("ShaderNodeTexVoronoi")
        vo.feature = 'DISTANCE_TO_EDGE'
        vo.inputs["Scale"].default_value = crack_scale
        dn = nb.n("ShaderNodeTexNoise")
        dn.inputs["Scale"].default_value = 3.0
        dn.inputs["Detail"].default_value = 4.0
        mix = nb.n("ShaderNodeVectorMath", operation='MULTIPLY_ADD')
        nb.l(dn.outputs["Color"], mix.inputs[0])
        mix.inputs[1].default_value = (0.25, 0.25, 0.25)
        nb.l(tc.outputs["Object"], mix.inputs[2])
        nb.l(mix.outputs[0], vo.inputs["Vector"])
        crack = nb.math("SUBTRACT", 1.0, nb.math("MULTIPLY", vo.outputs["Distance"], 28.0, clamp=True))
        crack = nb.math("MULTIPLY", crack, cracks)
        col = nb.mix_rgb(crack, col, hexcol("#020202"))
        height = nb.math("SUBTRACT", height, nb.math("MULTIPLY", crack, 0.8))
    if moss > 0:
        geo = nb.n("ShaderNodeNewGeometry")
        sep = nb.n("ShaderNodeSeparateXYZ")
        nb.l(geo.outputs["Normal"], sep.inputs[0])
        mn = nb.n("ShaderNodeTexNoise")
        mn.inputs["Scale"].default_value = 14.0
        mn.inputs["Detail"].default_value = 6.0
        nb.l(tc.outputs["Object"], mn.inputs["Vector"])
        mm = nb.math("MULTIPLY", nb.math("MAXIMUM", sep.outputs[2], 0.0), nb.math("ADD", mn.outputs["Fac"], 0.1))
        mm = nb.math("MULTIPLY", mm, 1.8 * moss, clamp=True)
        col = nb.mix_rgb(mm, col, hexcol("#33421b"))
    p = nb.n("ShaderNodeBsdfPrincipled")
    nb.l(col, p.inputs["Base Color"])
    p.inputs["Roughness"].default_value = rough
    b = nb.n("ShaderNodeBump")
    b.inputs["Strength"].default_value = 0.6
    b.inputs["Distance"].default_value = 0.03
    nb.l(height, b.inputs["Height"])
    nb.l(b.outputs["Normal"], p.inputs["Normal"])
    nb.finish(p.outputs[0])
    return m


def mat_gold(name, wear=0.4):
    m = new_mat(name)
    nb = NB(m)
    tc = nb.n("ShaderNodeTexCoord")
    nz = nb.n("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 18.0
    nz.inputs["Detail"].default_value = 8.0
    nb.l(tc.outputs["Object"], nz.inputs["Vector"])
    col = nb.ramp(nz.outputs["Fac"], [(0.35, hexcol("#8a5a1c")), (0.65, hexcol("#e7b45a"))])
    p = nb.n("ShaderNodeBsdfPrincipled")
    nb.l(col, p.inputs["Base Color"])
    p.inputs["Metallic"].default_value = 1.0
    r = nb.math("ADD", 0.28, nb.math("MULTIPLY", nz.outputs["Fac"], wear))
    nb.l(r, p.inputs["Roughness"])
    b = nb.n("ShaderNodeBump")
    b.inputs["Strength"].default_value = 0.25
    nb.l(nz.outputs["Fac"], b.inputs["Height"])
    nb.l(b.outputs["Normal"], p.inputs["Normal"])
    nb.finish(p.outputs[0])
    return m


def mat_cream(name, emit=0.25):
    """Parchment/bone inlay, slightly self-lit so it reads on dark discs."""
    m = new_mat(name)
    nb = NB(m)
    tc = nb.n("ShaderNodeTexCoord")
    nz = nb.n("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 30.0
    nz.inputs["Detail"].default_value = 6.0
    nb.l(tc.outputs["Object"], nz.inputs["Vector"])
    col = nb.ramp(nz.outputs["Fac"], [(0.35, hexcol("#c9b38e")), (0.7, hexcol("#f3e6c9"))])
    p = nb.n("ShaderNodeBsdfPrincipled")
    nb.l(col, p.inputs["Base Color"])
    p.inputs["Roughness"].default_value = 0.6
    nb.l(col, p.inputs["Emission Color"])
    p.inputs["Emission Strength"].default_value = emit
    b = nb.n("ShaderNodeBump")
    b.inputs["Strength"].default_value = 0.3
    nb.l(nz.outputs["Fac"], b.inputs["Height"])
    nb.l(b.outputs["Normal"], p.inputs["Normal"])
    nb.finish(p.outputs[0])
    return m


def mat_plant(name, base="#1f2a12", trans="#8fa858", mix=0.35):
    m = new_mat(name)
    nb = NB(m)
    pr = nb.n("ShaderNodeBsdfPrincipled")
    pr.inputs["Base Color"].default_value = hexcol(base)
    pr.inputs["Roughness"].default_value = 0.7
    tr = nb.n("ShaderNodeBsdfTranslucent")
    tr.inputs[0].default_value = hexcol(trans)
    mx = nb.n("ShaderNodeMixShader")
    mx.inputs[0].default_value = mix
    nb.l(pr.outputs[0], mx.inputs[1])
    nb.l(tr.outputs[0], mx.inputs[2])
    nb.finish(mx.outputs[0])
    return m


def mat_glow(name, color, strength):
    m = new_mat(name)
    nb = NB(m)
    nb.finish(nb.emission(hexcol(color), strength))
    return m


# ------------------------------------------------------------------ growth
def tufts(bm, rnd, x_px, z_px, count, h_px=(6, 16), spread_px=10, y=-0.02):
    """Small grass tufts at a point (pixel coords, origin centre)."""
    for _ in range(count):
        base = Vector(((x_px + rnd.gauss(0, spread_px * 0.4)) * PX, y + rnd.uniform(-0.03, 0.0), (z_px - 1.5) * PX))
        flora.grass_blade(bm, rnd, base, rnd.uniform(*h_px) * PX, lean=rnd.uniform(-0.7, 0.7))


def leaves_at(bm, rnd, x_px, z_px, count, size_px=(5, 9), y=-0.05):
    for _ in range(count):
        p = Vector(((x_px + rnd.uniform(-6, 6)) * PX, y, (z_px + rnd.uniform(-4, 4)) * PX))
        flora.leaf_card(bm, p, Vector((rnd.uniform(-.4, .4), -1, rnd.uniform(-.3, .5))).normalized(),
                        Vector((rnd.uniform(-1, 1), 0, rnd.uniform(-0.3, 1))).normalized(), rnd.uniform(*size_px) * PX, "oval")


def vine(bm_wood, bm_leaf, rnd, pts_px, r_px=1.6, leaf_every=2, y=-0.06, leaf_size=(5, 9)):
    pts = [Vector((x * PX, y, z * PX)) for x, z in pts_px]
    flora.tube(bm_wood, pts, [r_px * PX * (1 - 0.4 * i / len(pts)) for i in range(len(pts))], ring=5, bark=0.1, cap=True)
    for i in range(1, len(pts), leaf_every):
        if rnd.random() < 0.8:
            flora.leaf_card(bm_leaf, pts[i] + Vector((0, -0.01, 0)), Vector((rnd.uniform(-.3, .3), -1, rnd.uniform(-.3, .3))).normalized(),
                            Vector((rnd.uniform(-1, 1), 0, rnd.uniform(-0.2, 1))).normalized(), rnd.uniform(*leaf_size) * PX, "oval")


def finish_bm(name, bm, mat):
    if not len(bm.verts):
        bm.free()
        return None
    ob = mesh_object(name, bm)
    shade_smooth(ob)
    ob.data.materials.append(mat)
    return ob
