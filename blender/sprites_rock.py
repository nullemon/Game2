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
    torus_coords.ty = ty
    return comb.outputs[0], sy


def build_rock(path):
    s = scene(512, 512, samples=64, transparent=False, world=0.0)
    cam = s.camera
    cam.location = (0, 0, 20)
    cam.rotation_euler = (0, 0, 0)
    cam.data.ortho_scale = T
    # plane 3x3 tiles, finely subdivided
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=450, y_segments=450, size=1.5 * T)
    ob = obj("ground", bm, None, smooth=True)
    mat = new_mat("rock")
    nb = NB(mat)
    v1, w1 = torus_coords(nb, 1.0)
    ty = torus_coords.ty
    # domain warp (periodic, because the warp noise is itself evaluated on the torus)
    wn = noise_tex(nb, 0.9, 3, 0.5, v1, "4D", 0.0, w=w1)
    vw = nb.n("ShaderNodeVectorMath", operation="ADD")
    nb.l(v1, vw.inputs[0])
    sc = nb.n("ShaderNodeVectorMath", operation="SCALE")
    nb.l(wn.outputs["Color"], sc.inputs[0])
    sc.inputs["Scale"].default_value = 0.7
    nb.l(sc.outputs[0], vw.inputs[1])
    v2 = vw.outputs[0]
    w2 = nb.math("ADD", w1, nb.math("MULTIPLY", wn.outputs["Fac"], 0.7))
    rock = noise_tex(nb, 1.4, 10, 0.62, v2, "4D", 0.4, w=w2)
    fine = noise_tex(nb, 9.0, 6, 0.6, v1, "4D", 0.0, w=w1)
    # organic strata: wavy bands along Y (integer frequency on the torus angle -> tiles)
    band = nb.math("SINE", nb.math("ADD", nb.math("MULTIPLY", ty, 7.0), nb.math("MULTIPLY", wn.outputs["Fac"], 9.0)))
    strata = nb.math("POWER", nb.math("ABSOLUTE", band), 0.5)
    # sparse irregular cracks
    edge = voronoi(nb, 1.1, v2, "DISTANCE_TO_EDGE", "4D", w=w2)
    cm = noise_tex(nb, 1.1, 2, 0.5, v1, "4D", 0.0, w=w1)
    cmask = nb.math("MULTIPLY", nb.math("GREATER_THAN", cm.outputs["Fac"], 0.6), 0.6)
    crack = nb.math("SUBTRACT", 1.0, nb.math("MULTIPLY", nb.math("SUBTRACT", 1.0, nb.math("MINIMUM", nb.math("MULTIPLY", edge.outputs["Distance"], 70.0), 1.0)), cmask))
    # pebbles of varied size, only in some cells
    peb = voronoi(nb, 8.0, v2, "F1", "4D", w=w2)
    sepc = nb.n("ShaderNodeSeparateColor")
    nb.l(peb.outputs["Color"], sepc.inputs[0])
    rsz = sepc.outputs[0]
    pr = nb.math("ADD", 0.12, nb.math("MULTIPLY", rsz, 0.16))
    pebble = nb.math("POWER", nb.math("MAXIMUM", nb.math("SUBTRACT", 1.0, nb.math("DIVIDE", peb.outputs["Distance"], pr)), 0.0), 0.5)
    pebble = nb.math("MULTIPLY", pebble, nb.math("GREATER_THAN", sepc.outputs[1], 0.4))
    h = nb.math("ADD", nb.math("MULTIPLY", rock.outputs["Fac"], 0.6), nb.math("MULTIPLY", fine.outputs["Fac"], 0.15))
    h = nb.math("ADD", h, nb.math("MULTIPLY", strata, 0.18))
    h = nb.math("MULTIPLY", h, nb.math("POWER", crack, 0.5))
    h = nb.math("MAXIMUM", h, nb.math("MULTIPLY", pebble, 0.85))
    mossn = noise_tex(nb, 0.7, 5, 0.6, v2, "4D", 0.5, w=w2)
    mm = nb.n("ShaderNodeMapRange")
    mm.inputs["From Min"].default_value = 0.52
    mm.inputs["From Max"].default_value = 0.68
    nb.l(mossn.outputs["Fac"], mm.inputs["Value"])
    mossm = nb.math("MULTIPLY", mm.outputs[0], nb.math("SUBTRACT", 1.0, pebble))
    col = nb.ramp(h, [(0.0, hexcol("#020202")), (0.35, hexcol("#0b0a0a")), (0.7, hexcol("#1c1a1c")), (1.0, hexcol("#2a2726"))])
    col = nb.mix_rgb(nb.math("MULTIPLY", strata, 0.25), col, hexcol("#16120f"))
    col = nb.mix_rgb(nb.math("MULTIPLY", pebble, 0.6), col, nb.mix_rgb(rsz, hexcol("#1e1c20"), hexcol("#2a2622")))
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
    rock_post(tmp, path)


POST = r"""
import sys
import numpy as np
from PIL import Image
a = np.asarray(Image.open(sys.argv[1]).convert("RGB")).astype(np.float64) / 255.0
lum = a.mean(axis=2)
hi = np.percentile(lum, 99.8)
a = a / max(hi, 1e-4)              # 0..~1 relative
a = np.clip(a, 0, 1.15) ** 1.35     # deepen the darks
a = 0.10 * (a / (1 + 0.15 * a))     # soft shoulder so nothing exceeds ~10 %
Image.fromarray(np.clip(a * 255 + 0.5, 0, 255).astype(np.uint8), "RGB").save(sys.argv[2])
print("rock: max %.3f mean %.3f" % (a.mean(axis=2).max(), a.mean()))
"""


def rock_post(raw, path):
    """Brightness remap with PIL (system python3): max ~10 %, deep darks; keeps tiling (pointwise op)."""
    import subprocess
    subprocess.run(["python3", "-c", POST, raw, path], check=True)
