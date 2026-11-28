"""Specimen sheet: renders every flora generator side by side (for look-dev)."""
import sys, os, random, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import bmesh
from mathutils import Vector, Matrix
import flora

def lit_mat(name, base, trans=None, rough=0.75):
    mat = new_mat(name); nb = NB(mat)
    p = nb.n("ShaderNodeBsdfPrincipled")
    p.inputs["Base Color"].default_value = base
    p.inputs["Roughness"].default_value = rough
    sh = p.outputs[0]
    if trans:
        t = nb.n("ShaderNodeBsdfTranslucent"); t.inputs[0].default_value = trans
        m = nb.n("ShaderNodeMixShader"); m.inputs[0].default_value = 0.5
        nb.l(sh, m.inputs[1]); nb.l(t.outputs[0], m.inputs[2]); sh = m.outputs[0]
    nb.finish(sh); return mat

out = sys.argv[-1] if sys.argv[-1].endswith('.png') else '/tmp/claude-0/look/sheet.png'
s = reset_scene(2400, 900, samples=32, transparent=False)
s.world.node_tree.nodes["Background"].inputs[0].default_value = hexcol("#e9a46c")
s.world.node_tree.nodes["Background"].inputs[1].default_value = 0.6
ortho_camera(12, 4.2, 24)
add_light("SUN", (0, 10, 10), rot=(math.radians(-60), 0, math.radians(15)), energy=5, color=hexcol("#ffd59a"), size=3)
wood, core, leaf, moss, cap = (bmesh.new() for _ in range(5))
rnd = random.Random(3)
flora.broadleaf_tree(wood, core, leaf, rnd, Vector((2, 0, 0.5)), 6.5)
flora.pine_tree(wood, leaf, rnd, Vector((6, 0, 0.5)), 6.5)
flora.dead_tree(wood, moss, rnd, Vector((10, 0, 0.5)), 6)
flora.mangrove(wood, core, leaf, rnd, Vector((14, 0, 0.5)), 6)
flora.broadleaf_tree(wood, core, leaf, rnd, Vector((18.5, 0, 0.5)), 6, style="blossom", leaf_shape="petal")
flora.fern(leaf, rnd, Vector((21.5, 0, 0.5)), 1.6)
flora.mushroom(wood, cap, rnd, Vector((23, 0, 0.5)), 1.6)
for i in range(300): flora.grass_blade(leaf, rnd, Vector((rnd.uniform(0,24), rnd.uniform(-1,1), 0.45)), rnd.uniform(0.2,0.6))
ground = bmesh.new(); bmesh.ops.create_cube(ground, size=1, matrix=Matrix.Translation((12,0,0)) @ Matrix.Diagonal((26,4,1,1)))
from mathutils import Matrix
for bm, nm, m in ((wood,"wood",lit_mat("w",hexcol("#3a2530"))),(core,"core",lit_mat("c",hexcol("#3d2a2a"))),
                  (leaf,"leaf",lit_mat("l",hexcol("#4a3a2a"),hexcol("#ffb36b"))),(moss,"moss",lit_mat("m",hexcol("#556644"),hexcol("#c8e08a"))),
                  (cap,"cap",lit_mat("cap",hexcol("#6b3040"),hexcol("#ff8a6b"))),(ground,"g",lit_mat("g",hexcol("#2a1a20")))):
    ob = mesh_object(nm, bm); shade_smooth(ob); ob.data.materials.append(m)
render(out)
