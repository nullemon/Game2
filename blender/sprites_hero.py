"""The mossling hero (v2): a glowing seed-pod with big amber eyes and a samara (helicopter-seed) rotor.

Frames 0..7: the samara blade pair turns 22.5 deg per frame around the stem axis (a 180 deg
cycle = seamless loop, the pair is two-fold symmetric); frame 0 is the rest pose (blades broadside).
"""
import math
import random

import bpy
import bmesh
from mathutils import Vector, Matrix, noise

from sprites_lib import *  # noqa

BODY_R = 0.56
# eyes: (screen x, screen z, radius) -- unchanged from v1 (the user likes them)
EYES = [(0.075, 0.075, 0.135), (0.315, 0.095, 0.112)]
# (rotor yaw deg, squash, stem lean deg)
POSES = [(22.5 * k, sq, ln) for k, (sq, ln) in enumerate(
    [(0.0, 0), (0.035, -3), (0.02, -2), (-0.015, 1), (-0.03, 2), (-0.015, 2), (0.0, 1), (0.01, 0)])]


def mat_eye():
    mat = new_mat("eye")
    nb = NB(mat)
    lw = nb.n("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.35
    col = nb.ramp(lw.outputs["Facing"], [(0.0, hexcol("#fff1d6")), (0.5, hexcol("#f6d49a")), (1.0, hexcol("#8a5a26"))])
    st = nb.ramp(lw.outputs["Facing"], [(0.0, (1.7, 1.7, 1.7, 1)), (1.0, (0.5, 0.5, 0.5, 1))])
    e = nb.n("ShaderNodeEmission")
    nb.l(col, e.inputs[0])
    sep = nb.n("ShaderNodeSeparateColor")
    nb.l(st, sep.inputs[0])
    nb.l(sep.outputs[0], e.inputs[1])
    g = nb.n("ShaderNodeBsdfGlossy")
    g.inputs["Roughness"].default_value = 0.08
    nb.finish(add_shader(nb, e.outputs[0], g.outputs[0]))
    return mat


def mat_iris():
    mat = new_mat("iris")
    nb = NB(mat)
    lw = nb.n("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.4
    col = nb.ramp(lw.outputs["Facing"], [(0.0, hexcol("#d8902c")), (0.7, hexcol("#7a3e10"))])
    e = nb.emission(col, 1.1)
    nb.finish(e)
    return mat


def mat_pupil():
    mat = new_mat("pupil")
    nb = NB(mat)
    lw = nb.n("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.2
    col = nb.ramp(lw.outputs["Facing"], [(0.0, hexcol("#030202")), (0.8, hexcol("#120b04")), (1.0, hexcol("#3a2410"))])
    nb.finish(principled(nb, col, 0.12, 0.8, coat=1.0))
    return mat



def mat_pod():
    """Semi-translucent seed-pod skin: deep teal-green outside, warm amber glow from within,
    leaf-vein network + fine seed speckle in the skin, soft clear-coat highlight."""
    mat = new_mat("pod")
    nb = NB(mat)
    oc = coord(nb, "Object")
    # veins: distorted voronoi edges, two scales
    nz = noise_tex(nb, 2.0, 3, 0.5, oc)
    mixv = nb.n("ShaderNodeMix", data_type="VECTOR", clamp_factor=True)
    nb.l(oc, nb.sock(mixv.inputs, "A", "VECTOR"))
    nb.l(nz.outputs["Color"], nb.sock(mixv.inputs, "B", "VECTOR"))
    nb.sock(mixv.inputs, "Factor", "VALUE").default_value = 0.22
    vo = voronoi(nb, 6.5, nb.sock(mixv.outputs, "Result", "VECTOR"), "DISTANCE_TO_EDGE")
    vo2 = voronoi(nb, 13, nb.sock(mixv.outputs, "Result", "VECTOR"), "DISTANCE_TO_EDGE")
    v1 = nb.math("SUBTRACT", 1.0, nb.math("MINIMUM", nb.math("MULTIPLY", vo.outputs["Distance"], 34), 1.0))
    v2 = nb.math("MULTIPLY", nb.math("SUBTRACT", 1.0, nb.math("MINIMUM", nb.math("MULTIPLY", vo2.outputs["Distance"], 40), 1.0)), 0.45)
    vein = nb.math("MAXIMUM", v1, v2)
    # meridian seed-lines (like a berry/seed pod's ribs)
    sp = noise_tex(nb, 40, 2, 0.5, oc)
    speck = nb.math("GREATER_THAN", sp.outputs["Fac"], 0.66)
    lw = nb.n("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.5
    face = nb.math("SUBTRACT", 1.0, lw.outputs["Facing"])  # 1 centre -> 0 rim
    glow = nb.math("POWER", face, 2.4)
    base = nb.ramp(face, [(0.0, hexcol("#021012")), (0.6, hexcol("#0a2e2c")), (1.0, hexcol("#1d4a34"))])
    base = nb.mix_rgb(nb.math("MULTIPLY", vein, 0.5), base, hexcol("#020a0a"))
    base = nb.mix_rgb(nb.math("MULTIPLY", speck, 0.25), base, hexcol("#3a6a48"))
    em_col = nb.ramp(glow, [(0.0, hexcol("#06302e")), (0.35, hexcol("#145a4a")), (0.7, hexcol("#9a7a2a")), (1.0, hexcol("#ffb44c"))])
    em_col = nb.mix_rgb(nb.math("MULTIPLY", vein, 0.55), em_col, hexcol("#04100c"))
    em_str = nb.math("ADD", nb.math("MULTIPLY", glow, 0.75), 0.06)
    nrm = bump_node(nb, vein, 0.06, 0.01)
    p = nb.n("ShaderNodeBsdfPrincipled")
    nb.l(base, p.inputs["Base Color"])
    p.inputs["Roughness"].default_value = 0.42
    p.inputs["Subsurface Weight"].default_value = 0.6
    p.inputs["Subsurface Radius"].default_value = (0.25, 0.5, 0.35)
    p.inputs["Subsurface Scale"].default_value = 0.12
    p.inputs["Coat Weight"].default_value = 0.3
    p.inputs["Coat Roughness"].default_value = 0.25
    nb.l(nrm, p.inputs["Normal"])
    nb.l(em_col, p.inputs["Emission Color"])
    nb.l(em_str, p.inputs["Emission Strength"])
    nb.finish(p.outputs[0])
    return mat


def mat_samara(name="samara"):
    """Papery maple-key blade: translucent warm amber with fanned darker veins."""
    mat = new_mat(name)
    nb = NB(mat)
    au = nb.n("ShaderNodeAttribute", attribute_name="wu")
    av = nb.n("ShaderNodeAttribute", attribute_name="wv")
    u, v = au.outputs["Fac"], av.outputs["Fac"]
    # veins fan out from the seed: lines of constant v/u
    ratio = nb.math("DIVIDE", v, nb.math("ADD", u, 0.08))
    vl = nb.math("POWER", nb.math("ABSOLUTE", nb.math("SINE", nb.math("MULTIPLY", ratio, 22.0))), 10.0)
    lead = nb.math("LESS_THAN", v, -0.82)          # thick leading-edge vein
    vein = nb.math("MAXIMUM", nb.math("MULTIPLY", vl, 0.8), lead)
    edge = nb.math("GREATER_THAN", nb.math("ABSOLUTE", v), 0.93)
    glowc = nb.mix_rgb(nb.math("POWER", u, 0.7), hexcol("#7a5020"), hexcol("#d8a050"))
    glowc = nb.mix_rgb(vein, glowc, hexcol("#2a1608"))
    tr = translucent(nb, glowc)
    d = principled(nb, nb.mix_rgb(vein, hexcol("#2a1c0c"), hexcol("#120a04")), 0.5, 0.3, sheen=0.4, sheen_col=hexcol("#fff0dc"))
    sh = mix_shader(nb, 0.55, d, tr)
    tp = nb.n("ShaderNodeBsdfTransparent")
    sh = mix_shader(nb, nb.math("MULTIPLY", nb.math("SUBTRACT", 1.0, nb.math("MAXIMUM", vein, edge)), 0.18), sh, tp.outputs[0])
    nb.finish(sh)
    return mat


def samara_blade(name, mat, root, yaw, L=0.5, W=0.125, pitch=14, dihedral=10):
    """One maple-key blade: seed nut at the root, wing broadening outward with a rounded tip."""
    bm = bmesh.new()
    us, vs = [], []
    nu, nv = 20, 8
    grid = []
    for i in range(nu + 1):
        u = i / nu
        # outline: narrow neck by the seed, broad rounded outer two thirds
        w = W * (0.35 + 0.65 * math.sin(min(1.0, u * 1.35) * math.pi / 2)) * math.sqrt(max(0.0, 1 - max(0.0, (u - 0.72) / 0.28) ** 2))
        row = []
        for j in range(nv + 1):
            v = -1 + 2 * j / nv
            # leading edge (v=-1) nearly straight, trailing edge bulges
            off = (v * (1.15 if v > 0 else 0.55)) * w
            x = L * u
            y = off + 0.25 * W * u * u
            z = 0.02 * math.sin(math.pi * u) * (1 - v * v)  # slight camber
            row.append(bm.verts.new(Vector((x, y, z))))
            us.append(u)
            vs.append(v)
        grid.append(row)
    for i in range(nu):
        for j in range(nv):
            bm.faces.new((grid[i][j], grid[i][j + 1], grid[i + 1][j + 1], grid[i + 1][j]))
    ob = obj(name, bm, mat)
    add_attr(ob, "wu", us)
    add_attr(ob, "wv", vs)
    ob.matrix_world = Matrix.Translation(root) @ Matrix.Rotation(math.radians(yaw), 4, "Z") \
        @ Matrix.Rotation(math.radians(-dihedral), 4, "Y") @ Matrix.Rotation(math.radians(pitch), 4, "X")
    return ob


def build_pod(parent, rnd):
    objs = []
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=96, v_segments=64, radius=BODY_R)
    objs.append(obj("pod", bm, mat_pod()))
    # eyes (identical construction to v1, placed on the pod surface)
    eye_m, pup_m, iris_m = mat_eye(), mat_pupil(), mat_iris()
    hl_m = mat_emit("catch", "#fff8ec", 3.0)
    lid_m = mat_dark("lid", "#04100f", 0.4, 0.5, 0.2)
    for sx, sz, er in EYES:
        y = -math.sqrt(max(0.0, BODY_R ** 2 - sx * sx - sz * sz))
        d = Vector((sx, y, sz)).normalized()
        centre = Vector((sx, y, sz)) - d * er * 0.5
        # dark socket ring so the eye sits *in* the skin
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=40, v_segments=20, radius=er * 1.1,
                                  matrix=Matrix.Translation(centre - d * er * 0.3))
        objs.append(obj("socket", bm, lid_m))
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=40, v_segments=24, radius=er, matrix=Matrix.Translation(centre + d * er * 0.04))
        objs.append(obj("eye", bm, eye_m))
        centre = centre + d * er * 0.04
        look = Vector((0.5, -0.86, 0.1)).normalized()
        q = look.to_track_quat("Z", "Y").to_matrix().to_4x4()
        for nm, rad, depth, m in (("iris", 0.64, 0.86, iris_m), ("pupil", 0.42, 0.9, pup_m)):
            bm = bmesh.new()
            bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=16, radius=1.0)
            ob = obj(nm, bm, m)
            ob.matrix_world = Matrix.Translation(centre + look * er * depth) @ q @ Matrix.Diagonal(
                (er * rad * 0.92, er * rad, er * 0.2, 1))
            objs.append(ob)
        pc = centre + look * er
        pr = er * 0.42
        for off, rad in ((Vector((-0.55, 0, 0.55)), 0.2), (Vector((0.5, 0, -0.45)), 0.08)):
            bm = bmesh.new()
            bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=er * rad,
                                      matrix=Matrix.Translation(pc + off * pr + Vector((0, -0.05, 0))))
            objs.append(obj("hl", bm, hl_m))
    # moss cap patch at the top (around the stem)
    samp = []
    for i in range(260):
        a = rnd.uniform(0, 2 * math.pi)
        r = BODY_R * math.sqrt(rnd.random()) * 0.36 * (1 + 0.25 * math.sin(a * 5))
        z = math.sqrt(max(0.0, BODY_R ** 2 - r * r))
        p = Vector((math.cos(a) * r - 0.03, math.sin(a) * r, z))
        samp.append((p, p.normalized()))
    objs.append(hair("cap", moss_strands(samp, rnd, 0.04, 0.0055, tuft=6, spread=0.01),
                     mat_moss_hair("capm", "#030604", "#1e3414", "#88a050", 0.35, sheen=0.4)))
    lb = bmesh.new()
    for k in range(7):
        a = 2 * math.pi * k / 7 + rnd.uniform(-0.2, 0.2)
        r = BODY_R * 0.3
        z = math.sqrt(BODY_R ** 2 - r * r)
        p = Vector((math.cos(a) * r - 0.03, math.sin(a) * r, z))
        f = (p.normalized() + Vector((math.cos(a), math.sin(a), 0)) * 0.8).normalized()
        leaf_shape(lb, p, f, Vector((-math.sin(a), math.cos(a), 0)), 0.07, 0.022, curl=-0.2, segs=4, fold=0.2)
    objs.append(obj("capleaves", lb, mat_leaf("cl", "#06140c", "#6a8a40", 0.35)))
    for o in objs:
        o.parent = parent
    return objs


def build_rotor(yaw, lean):
    stem_m = mat_bark("stem", "#0b0a05", "#2a2412", "#1d2a12", 0.0, 8, bump=0.2)
    bm = bmesh.new()
    base = Vector((-0.03, 0, BODY_R - 0.02))
    rot = Matrix.Rotation(math.radians(lean), 3, "Y")
    top = base + rot @ Vector((0.015, 0, 0.15))
    pts = bezier(base, base + rot @ Vector((0, 0, 0.07)), top - rot @ Vector((0.01, 0, 0.05)), top, 8)
    tube(bm, pts, [0.022 - 0.01 * i / 8 for i in range(9)], ring=8, cap=True)
    # the two seed nuts (samara seeds) at the hub
    sm = mat_pod_nut()
    nb_ = bmesh.new()
    for k in (0, 1):
        a = math.radians(yaw + 180 * k)
        c = top + Vector((math.cos(a) * 0.045, math.sin(a) * 0.045, 0.0))
        bmesh.ops.create_uvsphere(nb_, u_segments=16, v_segments=10, radius=0.042,
                                  matrix=Matrix.Translation(c) @ Matrix.Rotation(a, 4, "Z") @ Matrix.Diagonal((1.35, 0.8, 0.75, 1)))
    obj("stem", bm, stem_m)
    obj("nuts", nb_, sm)
    m = mat_samara()
    for k in (0, 1):
        a = yaw + 180 * k
        r = top + Vector((math.cos(math.radians(a)) * 0.07, math.sin(math.radians(a)) * 0.07, 0.0))
        samara_blade(f"blade{k}", m, r, a, pitch=16, dihedral=12)


def mat_pod_nut():
    mat = new_mat("nut")
    nb = NB(mat)
    lw = nb.n("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.4
    face = nb.math("SUBTRACT", 1.0, lw.outputs["Facing"])
    col = nb.ramp(face, [(0.0, hexcol("#0a1a12")), (1.0, hexcol("#3a4a20"))])
    nb.finish(principled(nb, col, 0.4, 0.5, sss=0.4, emis=hexcol("#c07a28"), emis_str=nb.math("MULTIPLY", nb.math("POWER", face, 2), 0.35), coat=0.5))
    return mat


def hero_lights():
    rim_rig((0, 0, 0), 0.56, rim=0.7, fill=0.8, top=0.6)
    # soft key from front-top-left for the specular highlight on the pod
    area((-1.2, -2.0, 1.6), (0, 0, 0), 14, size=0.8, color=hexcol("#fff2e0"))


def build_hero(frame, path):
    yaw, sq, lean = POSES[frame]
    scene(192, 192, samples=128)
    rnd = random.Random(7)
    body = bpy.data.objects.new("body", None)
    link(body)
    body.scale = (1 - sq * 0.6, 1 - sq * 0.6, 1 + sq)
    build_pod(body, rnd)
    build_rotor(yaw, lean)
    # rotor rides on top of the (squashed) pod
    for o in bpy.data.objects:
        if o.name.startswith(("stem", "nuts", "blade")):
            o.location.z += BODY_R * sq
    hero_lights()
    render(path)


def build_dead(path):
    """A burst of glowing pod-shell fragments, seed motes and a torn samara blade."""
    scene(192, 192, samples=128)
    rnd = random.Random(11)
    pod = mat_pod()
    bm = bmesh.new()
    for i in range(22):
        d = Vector((rnd.gauss(0, 1), rnd.gauss(0, 0.5), rnd.gauss(0, 1))).normalized()
        r = rnd.uniform(0.18, 0.62)
        c = d * r
        s = rnd.uniform(0.05, 0.11) * (1.15 - r * 0.6)
        # curved shell shard: a small spherical cap patch
        n = 5
        frame = d.to_track_quat("Z", "Y").to_matrix()
        grid = []
        for a in range(n + 1):
            row = []
            for b in range(n + 1):
                x = (a / n - 0.5) * 2
                y = (b / n - 0.5) * 2
                if abs(x) + abs(y) * 0.7 > 1.25 + 0.2 * noise.noise(Vector((x, y, i))):
                    x *= 0.6
                    y *= 0.6
                z = -0.25 * (x * x + y * y)
                row.append(bm.verts.new(c + frame @ Vector((x * s, y * s, z * s))))
            grid.append(row)
        for a in range(n):
            for b in range(n):
                bm.faces.new((grid[a][b], grid[a + 1][b], grid[a + 1][b + 1], grid[a][b + 1]))
    obj("shards", bm, pod)
    samara_blade("b1", mat_samara(), Vector((-0.45, 0.1, 0.35)), 200, L=0.36, pitch=40, dihedral=-25)
    sp = bmesh.new()
    for i in range(70):
        d = Vector((rnd.gauss(0, 1), rnd.gauss(0, 0.4), rnd.gauss(0, 1))).normalized()
        c = d * rnd.uniform(0.1, 0.88)
        bmesh.ops.create_icosphere(sp, subdivisions=2, radius=rnd.uniform(0.008, 0.026), matrix=Matrix.Translation(c))
    obj("motes", sp, mat_emit("mote", "#ffc670", 3.0))
    sp2 = bmesh.new()
    for i in range(30):
        d = Vector((rnd.gauss(0, 1), rnd.gauss(0, 0.4), rnd.gauss(0, 1))).normalized()
        bmesh.ops.create_icosphere(sp2, subdivisions=2, radius=rnd.uniform(0.01, 0.022), matrix=Matrix.Translation(d * rnd.uniform(0.2, 0.8)))
    obj("motes2", sp2, mat_emit("mote2", "#7adcc0", 2.0))
    hero_lights()
    render(path)
