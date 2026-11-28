"""Style board: the same words rendered in three distinct lettering directions so the
look can be chosen before the full UI is rebuilt.

  A silhouette  - black organic letters like the game's world, roots and drips, thin backlit rim
  B glow        - dark smoked glass letters with a soft inner bioluminescent glow (like the jelly)
  C quiet       - plain, neutral off-white letters with a little depth, no ornament

Run: /tmp/claude-0/bvenv/bin/python blender/styleboard.py <style> <text> <font.ttf> <out.png> [height]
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

style, text, font_path, out = sys.argv[1:5]
HPX = int(sys.argv[5]) if len(sys.argv) > 5 else 220

s = reset_scene(64, 64, samples=int(os.environ.get("GS", 48)), transparent=True)
s.view_settings.view_transform = "AgX"
s.view_settings.look = "AgX - Medium High Contrast"

cu = bpy.data.curves.new("t", "FONT")
cu.body = text
cu.font = bpy.data.fonts.load(font_path)
cu.size = 1.0
cu.align_x = "CENTER"
cu.extrude = {"silhouette": 0.06, "glow": 0.08, "quiet": 0.03}[style]
cu.bevel_depth = {"silhouette": 0.004, "glow": 0.03, "quiet": 0.012}[style]
cu.bevel_resolution = 4
ob = bpy.data.objects.new("t", cu)
bpy.context.scene.collection.objects.link(ob)
ob.rotation_euler = (math.radians(90), 0, 0)
bpy.context.view_layer.objects.active = ob
for o in bpy.context.scene.objects:
    o.select_set(o == ob)
bpy.ops.object.convert(target="MESH")
ob = bpy.context.view_layer.objects.active
bpy.context.view_layer.update()
xs = [(ob.matrix_world @ v.co).x for v in ob.data.vertices]
zs = [(ob.matrix_world @ v.co).z for v in ob.data.vertices]
x0, x1, z0, z1 = min(xs), max(xs), min(zs), max(zs)

if style == "silhouette":
    # organic, slightly melted edges + roots and drips hanging from the letters
    rm = ob.modifiers.new("r", "REMESH"); rm.mode = "VOXEL"; rm.voxel_size = 0.008
    tex = bpy.data.textures.new("n", "CLOUDS"); tex.noise_scale = 0.07
    dp = ob.modifiers.new("d", "DISPLACE"); dp.texture = tex; dp.strength = 0.03
    sm = ob.modifiers.new("s", "SMOOTH"); sm.factor = 0.5; sm.iterations = 3
    m = new_mat("ink"); nb = NB(m)
    p = nb.n("ShaderNodeBsdfPrincipled"); p.inputs["Base Color"].default_value = hexcol("#050505"); p.inputs["Roughness"].default_value = 0.6
    nb.finish(p.outputs[0]); ob.data.materials.append(m)
    rnd = random.Random(len(text))
    bm = bmesh.new()
    for f in ob.data.polygons:
        c = ob.matrix_world @ f.center
        n = (ob.matrix_world.to_3x3() @ f.normal)
        if n.z < -0.8 and c.z < z0 + 0.05 and rnd.random() < 0.012:
            L = rnd.uniform(0.08, 0.32)
            pts = [c + Vector((math.sin(k * 0.9 + c.x * 7) * 0.02, 0, -L * k / 6)) for k in range(7)]
            flora.tube(bm, pts, [0.018 * (1 - k / 7) + 0.003 for k in range(7)], ring=6, bark=0.0, cap=True)
        if n.z > 0.8 and c.z > z1 - 0.05 and rnd.random() < 0.006:
            for _ in range(rnd.randint(1, 3)):
                flora.grass_blade(bm, rnd, c + Vector((rnd.uniform(-.02, .02), 0, -0.01)), rnd.uniform(0.05, 0.12), lean=rnd.uniform(-.7, .7))
    extra = mesh_object("roots", bm); extra.data.materials.append(m)
    add_light("AREA", ((x0 + x1) / 2 - 1.5, 2.5, 1.2), rot=(math.radians(-70), 0, math.radians(-30)), energy=900, color=(1, 0.96, 0.9), size=1.5)
    add_light("AREA", ((x0 + x1) / 2 + 1.5, 2.5, 1.2), rot=(math.radians(-70), 0, math.radians(30)), energy=900, color=(1, 0.96, 0.9), size=1.5)
elif style == "glow":
    m = new_mat("glass"); nb = NB(m)
    p = nb.n("ShaderNodeBsdfPrincipled")
    p.inputs["Base Color"].default_value = hexcol("#0b1216")
    p.inputs["Roughness"].default_value = 0.12
    p.inputs["Coat Weight"].default_value = 1.0
    geo = nb.n("ShaderNodeLayerWeight"); geo.inputs["Blend"].default_value = 0.35
    # glow strongest in the letter's core, fading toward the bevelled rim
    core = nb.math("POWER", nb.math("SUBTRACT", 1.0, geo.outputs["Facing"]), 3.0)
    p.inputs["Emission Color"].default_value = hexcol("#bfeee6")
    nb.l(nb.math("MULTIPLY", core, 2.2), p.inputs["Emission Strength"])
    nb.finish(p.outputs[0]); ob.data.materials.append(m)
    add_light("AREA", ((x0 + x1) / 2, -3, 2.5), rot=(math.radians(50), 0, 0), energy=500, color=(0.85, 0.95, 1.0), size=3)
    add_light("AREA", ((x0 + x1) / 2, 2.5, 1.0), rot=(math.radians(-70), 0, 0), energy=700, color=(0.7, 1.0, 0.95), size=3)
else:  # quiet
    m = new_mat("paper"); nb = NB(m)
    p = nb.n("ShaderNodeBsdfPrincipled"); p.inputs["Base Color"].default_value = hexcol("#f1f0ec"); p.inputs["Roughness"].default_value = 0.85
    tex = nb.n("ShaderNodeTexNoise"); tex.inputs["Scale"].default_value = 60
    bump = nb.n("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.08
    nb.l(tex.outputs["Fac"], bump.inputs["Height"]); nb.l(bump.outputs["Normal"], p.inputs["Normal"])
    nb.finish(p.outputs[0]); ob.data.materials.append(m)
    add_light("AREA", ((x0 + x1) / 2 - 2, -4, 3), rot=(math.radians(50), 0, math.radians(-25)), energy=700, color=(1, 1, 1), size=6)

# soft shadow catcher behind the letters
bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=1.0)
me = bpy.data.meshes.new("c"); bm.to_mesh(me); sc = bpy.data.objects.new("c", me); bpy.context.scene.collection.objects.link(sc)
sc.scale = (x1 - x0 + 2, 3, 1); sc.rotation_euler = (math.radians(90), 0, 0); sc.location = ((x0 + x1) / 2, 0.08, (z0 + z1) / 2)
sc.is_shadow_catcher = style == "quiet"
if style != "quiet":
    sc.hide_render = True
s.world.node_tree.nodes["Background"].inputs[0].default_value = hexcol("#202428")
s.world.node_tree.nodes["Background"].inputs[1].default_value = 0.25

pad_top = 0.12 if style != "silhouette" else 0.12
pad_bot = 0.12 if style != "silhouette" else 0.38
hz = (z1 + pad_top) - (z0 - pad_bot)
wz = (x1 - x0) + 0.4
ppu = HPX / hz
s.render.resolution_x = round(wz * ppu)
s.render.resolution_y = HPX
ortho_camera((x0 + x1) / 2, ((z1 + pad_top) + (z0 - pad_bot)) / 2, wz)
render(out)
