"""MOSSWING wordmark, silhouette direction: black organic letters with a thin
neutral backlight rim, a few curling roots and moss strands growing from the
letter bottoms and two small leaf sprigs on top (asymmetric, hand-placed).

  /tmp/claude-0/bvenv/bin/python blender/logo_silhouette.py [out.png] [height_px]
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *  # noqa
import bmesh
from mathutils import Vector
import flora
from ui_art_lib import curl, mat_ink

FONT = "/tmp/claude-0/style/TitanOne.ttf"
OUTP = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "game", "assets", "ui", "logo.png")
HPX = int(sys.argv[2]) if len(sys.argv) > 2 else 640

s = reset_scene(64, 64, samples=int(os.environ.get("GS", 64)), transparent=True)
s.view_settings.view_transform = "AgX"
s.view_settings.look = "AgX - Medium High Contrast"

cu = bpy.data.curves.new("t", "FONT")
cu.body = "MOSSWING"
cu.font = bpy.data.fonts.load(FONT)
cu.size = 1.0
cu.align_x = "CENTER"
cu.extrude = 0.06
cu.bevel_depth = 0.004
ob = bpy.data.objects.new("t", cu)
bpy.context.scene.collection.objects.link(ob)
ob.rotation_euler = (math.radians(90), 0, 0)
bpy.context.view_layer.objects.active = ob
for o in bpy.context.scene.objects:
    o.select_set(o == ob)
bpy.ops.object.convert(target="MESH")
ob = bpy.context.view_layer.objects.active
bpy.context.view_layer.update()
mw = ob.matrix_world
verts = [mw @ v.co for v in ob.data.vertices]
x0, x1 = min(v.x for v in verts), max(v.x for v in verts)
z0, z1 = min(v.z for v in verts), max(v.z for v in verts)

rm = ob.modifiers.new("r", "REMESH"); rm.mode = "VOXEL"; rm.voxel_size = 0.007
tex = bpy.data.textures.new("n", "CLOUDS"); tex.noise_scale = 0.08
dp = ob.modifiers.new("d", "DISPLACE"); dp.texture = tex; dp.strength = 0.022
sm = ob.modifiers.new("s", "SMOOTH"); sm.factor = 0.5; sm.iterations = 3
ink = mat_ink("ink", rim=0.9, rim_pow=3.5)
ob.data.materials.append(ink)

# bottom/top contact points of the letters (faces on the baseline / cap line)
bottoms, tops = [], []
for f in ob.data.polygons:
    c = mw @ f.center
    n = mw.to_3x3() @ f.normal
    if n.z < -0.8 and c.z < z0 + 0.03:
        bottoms.append(c)
    if n.z > 0.8 and c.z > z1 - 0.03:
        tops.append(c)
rnd = random.Random(19)
bm = bmesh.new()
U = 100.0   # curl() works in "pixels": use 1 unit = 100 px


def pick(points, x):
    return min(points, key=lambda p: abs(p.x - x))


# hand-picked, uneven positions along the word (fraction of width, max length, strands)
span = x1 - x0


def root(bx, bz, L, seed, r0=0.022):
    pts = curl(bx * U, bz * U + 2, rnd.uniform(-8, 8), -L * U, n=16, seed=seed, wind=rnd.uniform(0.5, 1.1))
    pts = pts[:-3]   # keep a soft bend, not a hook
    flora.tube(bm, [Vector((x / U, -0.01, z / U)) for x, z in pts],
               [r0 * (1 - i / len(pts)) ** 0.8 + 0.0015 for i in range(len(pts))], ring=8, bark=0.08)
    return pts


for frac, L, n in ((0.03, 0.55, 2), (0.12, 0.2, 1), (0.26, 0.42, 2), (0.37, 0.14, 1), (0.49, 0.3, 2),
                   (0.63, 0.62, 3), (0.71, 0.18, 1), (0.84, 0.36, 2), (0.95, 0.5, 2)):
    b = pick(bottoms, x0 + span * frac)
    for k in range(n):
        pts = root(b.x + rnd.uniform(-0.03, 0.03), b.z, L * rnd.uniform(0.45, 1.0), int(frac * 1000) + k, r0=rnd.uniform(0.014, 0.026))
        # side branch off the longest strand
        if k == 0 and L > 0.2:
            px, pz = pts[len(pts) // 3]
            root(px / U, pz / U, L * 0.35, int(frac * 777), r0=0.008)
        if False:
            for (px, pz) in pts[4:12:4]:
                flora.leaf_card(bm, Vector((px / U, -0.04, pz / U)), Vector((0, -1, 0)),
                                Vector((rnd.uniform(-1, 1), 0, -0.3)).normalized(), rnd.uniform(0.04, 0.065), "oval")
    if rnd.random() < 0.5:
        flora.hanging_moss(bm, rnd, Vector((b.x + 0.04, -0.01, b.z + 0.01)), L * 0.6)
# two sprigs on top: a curved stem with a few leaves
for frac in (0.2, 0.78):
    t = pick(tops, x0 + span * frac)
    pts = curl(t.x * U, t.z * U - 2, rnd.uniform(-5, 5), 20, n=10, seed=int(frac * 50), wind=0.9)[:-3]
    flora.tube(bm, [Vector((x / U, -0.02, z / U)) for x, z in pts], [0.008 * (1 - i / len(pts)) + 0.002 for i in range(len(pts))], ring=6, bark=0.0)
    for k in range(4):
        px, pz = pts[min(len(pts) - 1, 2 + k * 2)]
        flora.leaf_card(bm, Vector((px / U, -0.04, pz / U)), Vector((0, -1, 0)),
                        Vector(((-1) ** k * rnd.uniform(0.5, 1), 0, 0.8)).normalized(), rnd.uniform(0.05, 0.08), "oval")
growth = mesh_object("growth", bm)
shade_smooth(growth)
growth.data.materials.append(ink)

cx = (x0 + x1) / 2
add_light("AREA", (cx - 1.8, 2.5, 1.2), rot=(math.radians(-70), 0, math.radians(-30)), energy=1100, color=(1, 0.98, 0.95), size=1.6)
add_light("AREA", (cx + 1.8, 2.5, 1.2), rot=(math.radians(-70), 0, math.radians(30)), energy=1100, color=(1, 0.98, 0.95), size=1.6)
s.world.node_tree.nodes["Background"].inputs[0].default_value = hexcol("#202428")
s.world.node_tree.nodes["Background"].inputs[1].default_value = 0.2

top, bot = z1 + 0.16, z0 - 0.66
wz = span + 0.4
s.render.resolution_y = HPX
s.render.resolution_x = round(wz * HPX / (top - bot))
ortho_camera(cx, (top + bot) / 2, wz)
render(OUTP + ".raw.png")
