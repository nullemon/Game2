"""MOSSWING wordmark: dark carved letters grown over with moss, grass and vines,
backlit like the game's silhouettes. The "O" is left open: the jelly hero is
composited into it afterwards (see logo_compose.py), so the logo has a face.

Run:  /tmp/claude-0/bvenv/bin/python blender/logo.py [font.ttf] [out.png]
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *  # noqa
import bmesh
from mathutils import Vector, Matrix, noise
import flora

FONT = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1].endswith('.ttf') else '/tmp/claude-0/logo/Rakkas.ttf'
OUTP = sys.argv[2] if len(sys.argv) > 2 else '/tmp/claude-0/logo/letters.png'
W, H = int(os.environ.get("LW", 2400)), int(os.environ.get("LH", 760))

s = reset_scene(W, H, samples=int(os.environ.get("LS", 64)), transparent=True)
s.view_settings.view_transform = "AgX"
s.view_settings.look = "AgX - Medium High Contrast"


def word(txt, x):
    cu = bpy.data.curves.new(txt, 'FONT')
    cu.body = txt
    cu.font = bpy.data.fonts.load(FONT)
    cu.size = 1.0
    cu.extrude = 0.09
    cu.bevel_depth = 0.012
    cu.bevel_resolution = 2
    ob = bpy.data.objects.new(txt, cu)
    bpy.context.scene.collection.objects.link(ob)
    ob.rotation_euler = (math.radians(90), 0, 0)
    ob.location = (x, 0, 0)
    bpy.context.view_layer.objects.active = ob
    for o in bpy.context.scene.objects:
        o.select_set(o == ob)
    bpy.ops.object.convert(target='MESH')
    return bpy.context.view_layer.objects.active


def width(ob):
    xs = [(ob.matrix_world @ v.co).x for v in ob.data.vertices]
    return min(xs), max(xs)


# Hand-set letters: each glyph its own object with a slight tilt and baseline shift.
# "M", a gap for the jelly O, then "SSWING".
JIT = {"M": (-3, 0.0), "S": (4, 0.025), "S2": (-2, -0.01), "W": (2, 0.015), "I": (-4, 0.0), "N": (3, 0.02), "G": (-3, -0.015)}
letters = []
x = 0.0
for i, ch in enumerate("MSSWING"):
    key = "S2" if (ch == "S" and i == 2) else ch
    ob = word(ch, x)
    rz, dz = JIT[key]
    ob.location.z += dz
    ob.rotation_euler = (math.radians(90), math.radians(rz), 0)
    bpy.context.view_layer.update()
    x0, x1 = width(ob)
    ob.location.x += x - x0
    bpy.context.view_layer.update()
    x0, x1 = width(ob)
    letters.append(ob)
    x = x1 + (0.78 if i == 0 else 0.035)
    if i == 0:
        mx1 = x1
gap = 0.78
total0, total1 = width(letters[0])[0], width(letters[-1])[1]
cx = (total0 + total1) / 2
m, rest = letters[0], letters[1]

# letter material: near-black bark/stone with moss creeping over the tops and a warm rim
mat = new_mat("letters")
nb = NB(mat)
geo = nb.n("ShaderNodeNewGeometry")
sep = nb.n("ShaderNodeSeparateXYZ")
nb.l(geo.outputs["Normal"], sep.inputs[0])
tex = nb.n("ShaderNodeTexNoise")
tex.inputs["Scale"].default_value = 18.0
tex.inputs["Detail"].default_value = 8.0
nb.l(geo.outputs["Position"], tex.inputs["Vector"])
moss_mask = nb.math("MULTIPLY", nb.math("MAXIMUM", sep.outputs[2], 0.0), 1.6)
moss_mask = nb.math("MULTIPLY", moss_mask, nb.math("ADD", tex.outputs["Fac"], 0.2), clamp=True)
base = nb.mix_rgb(tex.outputs["Fac"], hexcol("#0b0908"), hexcol("#1a1410"))
col = nb.mix_rgb(moss_mask, base, hexcol("#2b3a16"))
p = nb.n("ShaderNodeBsdfPrincipled")
nb.l(col, p.inputs["Base Color"])
p.inputs["Roughness"].default_value = 0.78
bump = nb.n("ShaderNodeBump")
bump.inputs["Strength"].default_value = 0.35
nb.l(tex.outputs["Fac"], bump.inputs["Height"])
nb.l(bump.outputs["Normal"], p.inputs["Normal"])
nb.finish(p.outputs[0])
for ob in letters:
    ob.data.materials.append(mat)
    shade_smooth(ob)

# growth: grass tufts and leaves on up-facing faces, hanging moss and roots from undersides
rnd = random.Random(7)
green, leaves, moss = bmesh.new(), bmesh.new(), bmesh.new()
for ob in letters:
    mw = ob.matrix_world
    for f in ob.data.polygons:
        n = (mw.to_3x3() @ f.normal).normalized()
        c = mw @ f.center
        if n.z > 0.75 and c.y < 0.02 and rnd.random() < 0.55:
            for _ in range(rnd.randint(2, 6)):
                flora.grass_blade(green, rnd, c + Vector((rnd.uniform(-0.04, 0.04), rnd.uniform(-0.05, 0.0), -0.005)),
                                  rnd.uniform(0.03, 0.11), lean=rnd.uniform(-0.6, 0.6))
            if rnd.random() < 0.25:
                flora.leaf_card(leaves, c + Vector((0, -0.03, 0.01)), Vector((rnd.uniform(-.4, .4), -1, rnd.uniform(0, .6))).normalized(),
                                Vector((rnd.uniform(-1, 1), 0, 1)).normalized(), rnd.uniform(0.03, 0.06), "oval")
        if n.z < -0.75 and c.z < 0.05 and rnd.random() < 0.02:
            flora.hanging_moss(moss, rnd, c + Vector((0, -0.05, 0)), rnd.uniform(0.05, 0.16))

# a vine that weaves along the baseline and climbs the W and G
pts = []
for i in range(90):
    t = i / 89
    x = total0 - 0.1 + (total1 - total0 + 0.2) * t
    z = 0.02 + 0.05 * math.sin(t * 19) + 0.03 * noise.noise(Vector((t * 6, 0, 0)))
    pts.append(Vector((x, -0.1, z)))
flora.tube(leaves, pts, [0.012] * len(pts), ring=5, bark=0.1, cap=False)
for i in range(0, len(pts), 2):
    if rnd.random() < 0.75:
        flora.leaf_card(leaves, pts[i] + Vector((0, -0.01, 0)), Vector((rnd.uniform(-.3, .3), -1, rnd.uniform(-.3, .3))).normalized(),
                        Vector((rnd.uniform(-1, 1), 0, rnd.uniform(-0.2, 1))).normalized(), rnd.uniform(0.035, 0.065), "oval")

for bm, nm, base_hex, trans in ((green, "grass", "#1f2a12", "#8fa858"), (leaves, "leaves", "#1d2612", "#6f7f3e"),
                                (moss, "moss", "#2a3318", "#b8c88a")):
    ob = mesh_object(nm, bm)
    shade_smooth(ob)
    mt = new_mat(nm)
    n2 = NB(mt)
    pr = n2.n("ShaderNodeBsdfPrincipled")
    pr.inputs["Base Color"].default_value = hexcol(base_hex)
    pr.inputs["Roughness"].default_value = 0.7
    tr = n2.n("ShaderNodeBsdfTranslucent")
    tr.inputs[0].default_value = hexcol(trans)
    mx = n2.n("ShaderNodeMixShader")
    mx.inputs[0].default_value = 0.35
    n2.l(pr.outputs[0], mx.inputs[1])
    n2.l(tr.outputs[0], mx.inputs[2])
    n2.finish(mx.outputs[0])
    ob.data.materials.append(mt)

# lights: warm backlight rims from both sides, faint cool front fill, a top light for the moss
add_light("AREA", (cx - 2.2, 2.5, 1.2), rot=(math.radians(-62), 0, math.radians(-35)), energy=2600, color=hexcol("#ffd59a"), size=1.6)
add_light("AREA", (cx + 2.2, 2.5, 1.0), rot=(math.radians(-62), 0, math.radians(35)), energy=2400, color=hexcol("#ffe2b8"), size=1.6)
add_light("AREA", (cx, -4.0, 2.5), rot=(math.radians(55), 0, 0), energy=60, color=hexcol("#9ab3c0"), size=4)
add_light("AREA", (cx, 0.0, 3.0), rot=(0, 0, 0), energy=120, color=hexcol("#ffe9c8"), size=3)
s.world.node_tree.nodes["Background"].inputs[0].default_value = hexcol("#2a221c")
s.world.node_tree.nodes["Background"].inputs[1].default_value = 0.25

span = total1 - total0
ortho_camera(cx, 0.26, span * 1.12)

# where the jelly goes (written for the compositor): O centre in image pixels
ow = span * 1.12
px_per_unit = W / ow
o_cx = (mx1 + gap / 2 - (cx - ow / 2)) * px_per_unit
o_cy = H / 2 - (0.33 - 0.26) * px_per_unit
with open(os.path.splitext(OUTP)[0] + '.json', 'w') as fh:
    fh.write('{"ocx": %.1f, "ocy": %.1f, "cap": %.1f}' % (o_cx, o_cy, 0.72 * px_per_unit))
render(OUTP)
