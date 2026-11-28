"""tex/rock.png: seamless, very dark rock/earth texture with moss and pebbles.

A displaced plane rendered top-down. All noise is evaluated on a 4D torus
(x,y -> cos/sin pairs; 4th coordinate = Noise/Voronoi 'W'), so it is exactly
periodic in X and Y with period T. The plane is 3x3 tiles big so displacement
shadows cross the tile border correctly; only the centre tile is rendered.
"""
import math

import bpy
import bmesh
from mathutils import Vector, Matrix

from sprites_lib import *  # noqa

T = 5.12


def torus_coords(nb, scale):
    """(vector3, w) on a flat 4D torus whose local metric matches world units * scale."""
    geo = nb.n("ShaderNodeNewGeometry")
    sep = nb.n("ShaderNodeSeparateXYZ")
    nb.l(geo.outputs["Position"], sep.inputs[0])
    R = T / (2 * math.pi)
    tx = nb.math("MULTIPLY", sep.outputs[0], 2 * math.pi / T)
    ty = nb.math("MULTIPLY", sep.outputs[1], 2 * math.pi / T)
    cx = nb.math("MULTIPLY", nb.math("COSINE", tx), R * scale)
    sx = nb.math("MULTIPLY", nb.math("SINE", tx), R * scale)
    cy = nb.math("MULTIPLY", nb.math("COSINE", ty), R * scale)
    sy = nb.math("MULTIPLY", nb.math("SINE", ty), R * scale)
    comb = nb.n("ShaderNodeCombineXYZ")
    nb.l(cx, comb.inputs[0])
    nb.l(sx, comb.inputs[1])
    nb.l(cy, comb.inputs[2])
    return comb.outputs[0], sy


def build_rock(path):
    s = scene(512, 512, samples=64, transparent=False, world=0.0)
    cam = s.camera
    cam.location = (0, 0, 20)
    cam.rotation_euler = (0, 0, 0)
    cam.data.ortho_scale = T
    # plane 3x3 tiles, finely subdivided
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=600, y_segments=600, size=1.5 * T)
    ob = obj("ground", bm, None, smooth=True)
    mat = new_mat("rock")
    nb = NB(mat)
    v1, w1 = torus_coords(nb, 1.0)
    # large slabs / cracks (voronoi), fractal rock, pebbles, moss patches
    big = None
    edge = voronoi(nb, 1.3, v1, "DISTANCE_TO_EDGE", "4D", w=w1)
    rock = noise_tex(nb, 1.6, 10, 0.62, v1, "4D", 0.3, w=w1)
    fine = noise_tex(nb, 9.0, 6, 0.6, v1, "4D", 0.0, w=w1)
    peb = voronoi(nb, 5.0, v1, "F1", "4D", w=w1)
    mossn = noise_tex(nb, 0.7, 5, 0.6, v1, "4D", 0.5, w=w1)
    cmask = nb.math("GREATER_THAN", noise_tex(nb, 0.8, 2, 0.5, v1, "4D", 0.0, w=w1).outputs["Fac"], 0.5)
    crack = nb.math("ADD", nb.math("MINIMUM", nb.math("MULTIPLY", edge.outputs["Distance"], 22.0), 1.0), nb.math("SUBTRACT", 1.0, cmask))
    crack = nb.math("MINIMUM", crack, 1.0)
    pebble = nb.math("POWER", nb.math("SUBTRACT", 1.0, nb.math("MINIMUM", nb.math("MULTIPLY", peb.outputs["Distance"], 3.2), 1.0)), 0.6)
    pebble = nb.math("MULTIPLY", pebble, nb.math("GREATER_THAN", peb.outputs["Distance"], -1.0))
    h = nb.math("ADD", nb.math("MULTIPLY", rock.outputs["Fac"], 0.7), nb.math("MULTIPLY", fine.outputs["Fac"], 0.2))
    h = nb.math("MULTIPLY", h, nb.math("POWER", crack, 0.35))
    h = nb.math("MAXIMUM", h, nb.math("MULTIPLY", pebble, 0.75))
    mossm = nb.math("SMOOTHSTEP" if False else "GREATER_THAN", mossn.outputs["Fac"], 0.56)
    mm = nb.n("ShaderNodeMapRange")
    mm.inputs["From Min"].default_value = 0.5
    mm.inputs["From Max"].default_value = 0.66
    nb.l(mossn.outputs["Fac"], mm.inputs["Value"])
    mossm = nb.math("MULTIPLY", mm.outputs[0], nb.math("SUBTRACT", 1.0, pebble))
    col = nb.ramp(h, [(0.0, hexcol("#020202")), (0.35, hexcol("#0b0a0a")), (0.7, hexcol("#1c1a1c")), (1.0, hexcol("#2a2726"))])
    col = nb.mix_rgb(nb.math("MULTIPLY", pebble, 0.6), col, hexcol("#242226"))
    col = nb.mix_rgb(mossm, col, nb.ramp(fine.outputs["Fac"], [(0.3, hexcol("#070a04")), (0.7, hexcol("#16200e"))]))
    nrm = bump_node(nb, nb.math("ADD", h, nb.math("MULTIPLY", fine.outputs["Fac"], 0.3)), 0.6, 0.02)
    nb.finish(principled(nb, col, 0.85, 0.3, nrm))
    disp = nb.n("ShaderNodeDisplacement")
    disp.inputs["Scale"].default_value = 0.12
    disp.inputs["Midlevel"].default_value = 0.4
    nb.l(h, disp.inputs["Height"])
    nb.l(disp.outputs[0], nb.out.inputs["Displacement"])
    mat.displacement_method = "BOTH"
    ob.data.materials.append(mat)
    # light: a warm-white key from the upper left at a low angle + a cool sky fill (uniform suns -> tileable)
    for d, e, c in (((0.6, -0.5, -0.6), 2.5, RIM_COL), ((-0.3, 0.4, -1.0), 0.5, FILL_COL)):
        ld = bpy.data.lights.new("s", "SUN")
        ld.energy = e
        ld.color = c[:3]
        ld.angle = math.radians(5)
        o = bpy.data.objects.new("s", ld)
        link(o)
        o.rotation_euler = Vector(d).normalized().to_track_quat("-Z", "Y").to_euler()
    tmp = SCRATCH + "/rock_raw.png"
    render(tmp)
    import numpy as np
    a = load_rgba(tmp)
    rgb = a[:, :, :3]
    # keep it a silhouette fill: map max luminance to ~0.2
    lum = rgb.mean(axis=2)
    hi = np.percentile(lum, 99.7)
    if hi > 0.2:
        rgb *= 0.2 / hi
    a[:, :, :3] = np.clip(rgb, 0, 1)
    a[:, :, 3] = 1.0
    save_rgba(a, path, alpha=False)
