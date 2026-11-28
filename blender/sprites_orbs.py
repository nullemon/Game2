"""Power-up orbs: refractive glass bubbles with a glowing modelled symbol inside."""
import math
import random

import bpy
import bmesh
from mathutils import Vector, Matrix

from sprites_lib import *  # noqa

R = 0.6
KINDS = {
    "clone": "#ffc85a",
    "grow": "#8ae86a",
    "shrink": "#b48cff",
    "fast": "#62e0f0",
    "slow": "#ff8aa8",
}


def mat_glass(col):
    mat = new_mat("glass")
    nb = NB(mat)
    lw = nb.n("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.25
    g = nb.n("ShaderNodeBsdfGlass")
    g.inputs["IOR"].default_value = 1.33
    g.inputs["Roughness"].default_value = 0.02
    g.inputs["Color"].default_value = (0.55, 0.58, 0.6, 1)
    # coloured fresnel rim glow (soft)
    em = nb.emission(nb.mix_rgb(lw.outputs["Fresnel"], hexcol("#000000"), hexcol(col)), 0.9)
    # faint iridescent film: thin-film-ish tint by facing
    nb.finish(add_shader(nb, g.outputs[0], em))
    return mat


def mat_inner(col, dens=0.9, em=1.1):
    """Soft volumetric glow filling the bubble, brightest in the middle."""
    mat = new_mat("vol")
    nb = NB(mat)
    oc = coord(nb, "Object")
    vl = nb.n("ShaderNodeVectorMath", operation="LENGTH")
    nb.l(oc, vl.inputs[0])
    f = nb.math("POWER", nb.math("SUBTRACT", 1.0, nb.math("DIVIDE", vl.outputs["Value"], R * 0.92), clamp=True), 2.6)
    e = nb.n("ShaderNodeEmission")
    e.inputs[0].default_value = hexcol(col)
    nb.l(nb.math("MULTIPLY", f, em), e.inputs[1])
    nb.l(e.outputs[0], nb.out.inputs["Volume"])
    return mat


def mat_symbol(col, strength=1.8):
    mat = new_mat("sym")
    nb = NB(mat)
    lw = nb.n("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.4
    c = nb.mix_rgb(nb.math("ADD", nb.math("MULTIPLY", lw.outputs["Facing"], 0.3), 0.65), hexcol("#fff4e0"), hexcol(col))
    nb.finish(nb.emission(c, strength))
    return mat


def seedling(bm, c, s):
    """Tiny moss-seed creature: round body + sprout leaf."""
    bmesh.ops.create_uvsphere(bm, u_segments=20, v_segments=12, radius=s, matrix=Matrix.Translation(c))
    tip = c + Vector((0.02 * s, 0, s * 1.7))
    tube(bm, [c + Vector((0, 0, s * 0.8)), c + Vector((0, 0, s * 1.3)), tip], [s * 0.12] * 3, ring=6)
    leaf_shape(bm, tip, Vector((1, 0, 0.5)), Vector((-0.5, 0, 1)), s * 0.9, s * 0.3, normal=Vector((0, -1, 0)), segs=4)
    leaf_shape(bm, tip, Vector((-1, 0, 0.6)), Vector((0.6, 0, 1)), s * 0.7, s * 0.25, normal=Vector((0, -1, 0)), segs=4)


def symbol(kind, bm):
    if kind == "clone":
        for (x, z, s) in ((-0.2, -0.12, 0.1), (0.2, -0.12, 0.1), (0.0, 0.16, 0.12)):
            seedling(bm, Vector((x, 0, z)), s)
    elif kind == "grow":
        stem = bezier(Vector((0, 0, -0.36)), Vector((0.06, 0, -0.1)), Vector((-0.05, 0, 0.1)), Vector((0.0, 0, 0.3)), 14)
        tube(bm, stem, [0.028 - 0.012 * i / 14 for i in range(15)], ring=8)
        for (t, sd, L) in ((5, 1, 0.22), (8, -1, 0.2), (11, 1, 0.16), (14, -1, 0.12)):
            p = stem[t]
            f = Vector((sd * 1.0, 0, 0.7)).normalized()
            leaf_shape(bm, p, f, Vector((-f.z, 0, f.x)), L, L * 0.38, curl=0.2,
                       normal=Vector((0, -1, 0)), segs=6, fold=0.15)
        # expansion chevrons
        for k, r in enumerate((0.42, 0.48)):
            for sd in (-1, 1):
                a0 = math.radians(60 if sd > 0 else 120)
                pts = [Vector((math.cos(a0 + d) * r, 0, math.sin(a0 + d) * r)) for d in [x * 0.08 for x in range(-3, 4)]]
                tube(bm, pts, [0.012] * len(pts), ring=5, cap=True, cap_base=True)
    elif kind == "shrink":
        bmesh.ops.create_uvsphere(bm, u_segments=20, v_segments=12, radius=0.08,
                                  matrix=Matrix.Translation((0, 0, 0)) @ Matrix.Diagonal((0.8, 0.8, 1.15, 1)))
        tube(bm, [Vector((0, 0, 0.08)), Vector((0.02, 0, 0.13))], [0.012, 0.006], ring=5)
        # two rings of seeds contracting toward the centre
        for r, sz, n in ((0.42, 0.035, 10), (0.27, 0.025, 8)):
            for k in range(n):
                a = 2 * math.pi * (k + 0.5 * (r < 0.3)) / n
                bmesh.ops.create_icosphere(bm, subdivisions=2, radius=sz,
                                           matrix=Matrix.Translation((math.cos(a) * r, 0, math.sin(a) * r)))
    elif kind == "fast":
        # feather: curved rachis + barbs
        rach = bezier(Vector((-0.3, 0, -0.3)), Vector((-0.1, 0, -0.05)), Vector((0.1, 0, 0.15)), Vector((0.32, 0, 0.32)), 20)
        tube(bm, rach, [0.018 - 0.012 * i / 20 for i in range(21)], ring=6)
        for i in range(3, 20):
            p = rach[i]
            t = (rach[i] - rach[i - 1]).normalized()
            n = Vector((-t.z, 0, t.x))
            L = 0.14 * math.sin(math.pi * (i - 2) / 18) + 0.03
            for sd in (-1, 1):
                d = (n * sd + t * 0.9).normalized()
                tube(bm, [p, p + d * L * 0.5 + t * 0.01, p + d * L], [0.009, 0.007, 0.002], ring=4)
        # two slim wind streaks
        for (z0, L0) in ((-0.32, 0.5), (0.36, 0.38)):
            pts = [Vector((-0.4 + L0 * t, 0, z0 + 0.05 * math.sin(t * math.pi * 1.5))) for t in [i / 16 for i in range(17)]]
            tube(bm, pts, [0.004 + 0.012 * math.sin(math.pi * i / 16) for i in range(17)], ring=5)
    elif kind == "slow":
        # snail-shell spiral (logarithmic), thick tube
        pts, rr = [], []
        for i in range(120):
            a = i / 119 * 3.2 * math.pi
            r = 0.34 * math.exp(-0.17 * a)
            pts.append(Vector((math.cos(a) * r, -0.02 * a, math.sin(a) * r)))
            rr.append(0.05 * math.exp(-0.15 * a) + 0.005)
        tube(bm, pts, rr, ring=10, cap=True, cap_base=True)
        # small hourglass dots beneath
        for z in (-0.44,):
            pass


def build_orb(kind, path):
    col = KINDS[kind]
    s = scene(160, 160, samples=160)
    s.cycles.film_transparent_roughness = 0.1
    s.cycles.transmission_bounces = 12
    s.cycles.max_bounces = 12
    s.cycles.volume_bounces = 1
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=64, v_segments=40, radius=R)
    obj("bubble", bm, mat_glass(col))
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=48, v_segments=30, radius=R * 0.93)
    vo = obj("inner", bm, mat_inner(col))
    vo.visible_shadow = False
    bm = bmesh.new()
    symbol(kind, bm)
    so = obj("symbol", bm, mat_symbol(col))
    so.rotation_euler = (0, 0, math.radians(-12))
    # tiny bubbles / motes
    rnd = random.Random(len(kind))
    mb = bmesh.new()
    for i in range(14):
        d = Vector((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 1))).normalized()
        bmesh.ops.create_icosphere(mb, subdivisions=2, radius=rnd.uniform(0.006, 0.016),
                                   matrix=Matrix.Translation(d * rnd.uniform(0.25, 0.5)))
    obj("motes", mb, mat_emit("mote", col, 1.5))
    # lights: back rims + a soft window highlight from the top-left front
    rim_rig((0, 0, 0), 0.6, rim=0.8, fill=0.0, top=0.5)
    area((-1.1, -2.2, 1.4), (0, 0, 0), 40, size=0.5, color=hexcol("#fff6ea"), shape="RECTANGLE", size_y=0.35)
    area((1.4, -2.0, -1.2), (0, 0, 0), 6, size=1.0, color=hexcol(col))
    render(path)


def build_all(P):
    for k in KINDS:
        build_orb(k, P(f"orb_{k}.png"))
