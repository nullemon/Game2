import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..')); import bl
"""rooftop (v8): the flat terrace on the rear extension (slab top y 3.30), parapet, stair head (mumty, outer faces;
inner faces + door_roof are in interior_hall_rooms), black water tank with `tank_lid`, `fuse_3` by the tank,
clothes lines with wet washing, puddles (kind 'puddle' -> runtime rain-ripple shader), DTH dish, tulsi pot.
The house's back wall + hip roof seen from here are the exterior scene's (unchanged)."""
import math
import bpy
import v8kit as V
import hd_kit as K

SCENE = V.RF
sc = bl.reset(threads=2)
bl.world(color=(0.020, 0.026, 0.040), strength=1.0)
V.OWNER = SCENE
V.LMG.update({'*': 'roof', 'roof': 'roof', 'door': 'roof'})
M = V.mats()
YS = V.YS
wet = bl.material('rf_concrete_wet', pbr='concrete_floor_worn', tint=(0.50, 0.50, 0.50), meters=3.0)
wet.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = 0.35
plaster = bl.material('rf_parapet', pbr='plaster_damp', tint=(0.62, 0.62, 0.58), meters=1.4)
puddle = bl.material('rf_puddle', color=(0.05, 0.06, 0.07), kind='puddle')
SPOTS = {}

# blockers: the rest of the house (for the bake) -- interior walls, slabs, mumty, + the main house back wall and hip roof
V.build_walls(SCENE)
V.build_floors(SCENE)
V.faces_obj('bk_house_back', V._blockmat(), [(-5.75, 5.75, 0, 3.75, -12.90, -12.55, ['-z', '+y']),
                                             (-5.95, 5.95, 3.72, 4.60, -12.95, -11.60, ['-z', '+y'])], blocker=True)
V.faces_obj('bk_upper', V._blockmat(), [(-5.6, 5.6, 3.3, 7.4, -3.3, 0.2, ['-z', '+y', '-x', '+x'])], blocker=True)

# ------------------------------------------------------------------ terrace floor (minus the mumty) + coping drip edge
floor_boxes = [(-3.2, 3.2, YS - 0.001, YS, -15.0, -12.90, ['+y']),
               (-1.70, 3.2, YS - 0.001, YS, -18.12, -15.0, ['+y']),
               (-1.70, 2.63, YS - 0.001, YS, -22.97, -18.12, ['+y']),
               (-2.63, -1.70, YS - 0.001, YS, -22.97, -18.55, ['+y'])]
V.faces_obj('terrace', wet, floor_boxes, lm='roof')
# landing slab in front of the mumty door (the bit that overhangs x -3.2..-2.63)
V.faces_obj('terrace_lip', wet, [(-3.2, -2.63, YS - 0.12, YS, -18.85, -18.55, ['+y', '-z', '-x'])], lm='roof')

# ------------------------------------------------------------------ parapet (0.15 thick, top 4.20) with coping
PT = 4.20
runs = [  # (x0,x1,z0,z1)
    (-3.20, -3.05, -15.00, -12.95), (3.05, 3.20, -18.12, -12.95),
    (2.48, 3.20, -18.27, -18.12), (2.48, 2.63, -22.97, -18.27), (-2.63, -2.48, -22.97, -18.85),
    (-2.63, 2.63, -22.97, -22.83), (-3.20, -2.48, -18.97, -18.85)]
pb = []
for (x0, x1, z0, z1) in runs:
    pb.append((x0, x1, YS, PT, z0, z1, ['-x', '+x', '-z', '+z']))
V.faces_obj('parapet', plaster, pb, lm='roof')
for k, (x0, x1, z0, z1) in enumerate(runs):
    bl.box(f'coping{k}', wet, ((x0 + x1) / 2, PT + 0.03, (z0 + z1) / 2), (x1 - x0 + 0.06, 0.06, z1 - z0 + 0.06), bevel=0.01, lm='roof')
# outer faces of the extension walls below the parapet (seen when you lean over)
V.faces_obj('ext_outer', plaster, [(-3.20, -3.20, 0.3, YS, -18.12, -12.95, ['-x']), (3.20, 3.20, 0.3, YS, -18.12, -12.95, ['+x']),
                                   (-2.63, -2.63, 0.3, YS, -22.97, -18.97, ['-x']), (2.63, 2.63, 0.3, YS, -22.97, -18.27, ['+x']),
                                   (-2.63, 2.63, 0.3, YS, -22.97, -22.97, ['-z'])], lm='roof')
# rain-water spouts through the parapet
for k, (x, z, dx) in enumerate(((3.2, -16.0, 1), (-2.63, -21.5, -1), (2.63, -21.0, 1))):
    bl.rod(f'spout{k}', M['plastic_w'], (x - dx * 0.1, YS + 0.05, z), (x + dx * 0.25, YS + 0.02, z), 0.04, seg=8, kind='vc')

# ------------------------------------------------------------------ mumty (stair head) outer faces + roof
mt = V.MUMTY
mx0, mx1, mz0, mz1, top = mt['x0'], mt['x1'], mt['z0'], mt['z1'], mt['top']
V.faces_obj('mumty', plaster, [
    (mx0, mx0 + 0.15, YS - 0.2, top, mz0, mz1, ['-x']),
    (mx1 - 0.15, mx1, YS, top, mz0, mz1, ['+x']),
    (mx0, mx1, YS, top, mz1 - 0.15, mz1, ['+z']),
    (mx0, -2.05, YS + 2.10, top, mz0, mz0 + 0.15, ['-z']),
    (-2.05, mx1, YS, top, mz0, mz0 + 0.15, ['-z']),
    (mx0, -3.05, YS, YS + 2.10, mz0, mz0 + 0.15, ['-z']),
    (mx0 - 0.05, mx1 + 0.05, top, top + 0.10, mz0 - 0.05, mz1 + 0.05, ['+y', '-x', '+x', '-z', '+z']),
    # door reveals
    (-3.05, -3.049, YS, YS + 2.10, mz0, mz0 + 0.15, ['+x']), (-2.051, -2.05, YS, YS + 2.10, mz0, mz0 + 0.15, ['-x']),
    (-3.05, -2.05, YS + 2.10, YS + 2.101, mz0, mz0 + 0.15, ['-y'])], lm='roof')
for k, (a, b) in enumerate((((-3.12, -2.98), (-3.12, -2.12)),)):
    pass
bl.box('mumty_door_frame_h', M['wood'], (-2.55, YS + 2.13, mz0 - 0.01), (1.12, 0.06, 0.04), lm='roof')
for x in (-3.08, -2.02):
    bl.box(f'mumty_door_frame{x}', M['wood'], (x, YS + 1.05, mz0 - 0.01), (0.05, 2.12, 0.04), lm='roof')
# bulb over the mumty door (ON state)
V.bulb('roof_bulb', (-2.55, YS + 2.35, mz0 - 0.18), 18, holder=False)
bl.box('roof_bulb_bracket', M['black'], (-2.55, YS + 2.40, mz0 - 0.09), (0.03, 0.03, 0.18), kind='vc')
# iron ladder up the mumty side (to the tank? no: to the mumty roof) + DTH dish on the mumty roof
for k in range(7):
    bl.rod(f'ladder_r{k}', M['black'], (mx1 + 0.03, YS + 0.3 + k * 0.33, -16.0), (mx1 + 0.03, YS + 0.3 + k * 0.33, -16.4), 0.012, seg=5, kind='vc')
for z in (-16.0, -16.4):
    bl.rod(f'ladder_s{z}', M['black'], (mx1 + 0.03, YS, z), (mx1 + 0.03, top + 0.4, z), 0.015, seg=5, kind='vc')
K.lathe('dth_dish', M['plastic_w'], (-2.45, top + 0.35, -16.5), [(0, 0), (0.18, 0.03), (0.30, 0.09), (0.29, 0.10), (0.17, 0.045), (0, 0.015)], seg=14, kind='vc')
dd = bpy.data.objects['dth_dish']
dd.rotation_euler = (0.9, 0, 0.3)
bl.rod('dth_pole', M['steel'], (-2.45, top + 0.1, -16.45), (-2.45, top + 0.38, -16.5), 0.02, seg=6, kind='vc')

# ------------------------------------------------------------------ water tank (black ribbed Sintex) on a brick stand
TX_, TZ_ = 1.45, -21.55
V.faces_obj('tank_stand', M['brick'], [(TX_ - 0.62, TX_ + 0.62, YS, YS + 0.55, TZ_ - 0.62, TZ_ + 0.62, ['+y', '-x', '+x', '-z', '+z'])], lm='roof')
prof = [(0.0, 0.0), (0.55, 0.0)]
for k in range(5):
    y = 0.05 + k * 0.2
    prof += [(0.56, y), (0.585, y + 0.05), (0.56, y + 0.1)]
prof += [(0.55, 1.05), (0.45, 1.12), (0.22, 1.16), (0.0, 1.16)]
K.lathe('water_tank', M['black'], (TX_, YS + 0.55, TZ_), prof, seg=20, kind='vc')
bpy.data.objects['water_tank']['dyn'] = 'water_tank'
tl = K.lathe('tank_lid', M['black'], (TX_, YS + 0.55 + 1.16, TZ_), [(0.0, 0.0), (0.21, 0.0), (0.21, 0.05), (0.18, 0.07), (0.0, 0.07)], seg=14, kind='vc')
tl['dyn'] = 'tank_lid'
tl.visible_shadow = False
bl.rod('tank_pipe', M['plastic_w'], (TX_ - 0.5, YS + 0.65, TZ_ + 0.2), (TX_ - 0.9, YS + 0.65, TZ_ + 0.2), 0.03, seg=8, kind='vc')
bl.rod('tank_pipe2', M['plastic_w'], (TX_ - 0.9, YS + 0.65, TZ_ + 0.2), (TX_ - 0.9, YS - 0.1, TZ_ + 0.2), 0.03, seg=8, kind='vc')
bl.rod('tank_overflow', M['plastic_w'], (TX_ + 0.45, YS + 1.5, TZ_), (TX_ + 1.05, YS + 1.4, TZ_), 0.02, seg=6, kind='vc')
FX = (0.75, YS + 0.02, -21.10)
bl.box('fuse_3', M['plastic_w'], FX, (0.09, 0.03, 0.035), rot=(0, 0.6, 0), kind='vc', dyn='fuse_3', pivot=FX)
SPOTS.update({'water_tank': [TX_, YS + 1.1, TZ_], 'tank_lid': [TX_, YS + 1.75, TZ_], 'fuse_3': list(FX)})

# ------------------------------------------------------------------ clothes lines: 4 iron poles, 3 wires, wet washing
P = [(-1.0, -13.6), (2.8, -13.6), (-1.0, -17.4), (2.8, -17.4)]
for k, (x, z) in enumerate(P):
    bl.rod(f'cl_pole{k}', M['steel'], (x, YS, z), (x, YS + 1.95, z), 0.022, seg=6, kind='vc')
    bl.rod(f'cl_arm{k}', M['steel'], (x - 0.3, YS + 1.95, z), (x + 0.3, YS + 1.95, z), 0.015, seg=5, kind='vc')
wires = []
for k, dx in enumerate((-0.28, 0.0, 0.28)):
    for (x, za, zb) in ((-1.0, -13.6, -17.4), (2.8, -13.6, -17.4)):
        a, b = (x + dx, YS + 1.95, za), (x + dx, YS + 1.95, zb)
        K.strand(f'wire{k}{x}', M['rope'], a, b, sag=0.06, r=0.004, n=6, kind='vc', lm='roof')
        wires.append((a, b))
import random
R = random.Random(16)
cloth_mats = [M['cloth'], M['cloth2'], bl.material('rf_cloth_b', pbr='fabric_cotton', tint=(0.35, 0.45, 0.70), meters=0.5, kind='vc', double=True),
              bl.material('rf_cloth_g', pbr='fabric_saree', tint=(0.40, 0.65, 0.40), meters=0.3, kind='vc', double=True)]
for i, (a, b) in enumerate(wires):
    z = a[2] - 0.3
    while z > b[2] + 0.4:
        L = R.uniform(0.35, 0.9)
        h = R.uniform(0.45, 1.05) if R.random() > 0.2 else 1.6
        x = a[0]
        # a cloth hanging over the wire: thin double-sided sheet, slightly swung (wet: heavy, straight)
        t = (a[2] - z) / (a[2] - b[2])
        y = a[1] - 0.06 * 4 * t * (1 - t)
        ob = bl.box(f'cloth{i}_{z:.2f}', R.choice(cloth_mats), (x + R.uniform(-0.02, 0.02), y - h / 2, z - L / 2), (0.012, h, L),
                    rot=(R.uniform(-0.05, 0.05), 0, 0), kind='vc')
        z -= L + R.uniform(0.05, 0.35)
# pegs omitted (tiny); a plastic bucket with a mug, a tulsi pot, a broken plastic chair, potted plants
bl.cyl('rf_bucket', M['plastic_b'], (-1.6, YS + 0.17, -20.2), 0.16, 0.34, seg=12, r2=0.13, kind='vc')
bl.cyl('rf_bucket_water', bl.material('rf_water', color=(0.03, 0.04, 0.05), kind='puddle'), (-1.6, YS + 0.31, -20.2), 0.15, 0.005, seg=12)
K.lathe('tulsi_pot', M['brick'], (2.25, YS, -13.40), [(0, 0), (0.18, 0), (0.22, 0.30), (0.25, 0.34), (0.0, 0.34)], seg=10, kind='vc')
for k in range(6):
    a = k * 1.05
    bl.sphere(f'tulsi{k}', M['green'], (2.25 + 0.08 * math.cos(a), YS + 0.48 + 0.05 * (k % 2), -13.40 + 0.08 * math.sin(a)), (0.09, 0.12, 0.09), seg=6, rings=4, kind='vc')
V.chair('rf_chair', 0.8, -19.3, 2.6, mat=M['plastic_w'])
for k, (x, z) in enumerate(((-2.1, -22.3), (2.1, -22.3), (2.95, -13.3))):
    K.lathe(f'plant_pot{k}', M['card'], (x, YS, z), [(0, 0), (0.12, 0), (0.16, 0.22), (0.0, 0.22)], seg=8, kind='vc')
    bl.sphere(f'plant{k}', M['green'], (x, YS + 0.38, z), (0.2, 0.22, 0.2), seg=8, rings=5, kind='vc')

# ------------------------------------------------------------------ puddles (runtime ripple shader; not baked)
for k, (x, z, rx, rz) in enumerate(((0.5, -15.5, 1.1, 0.7), (-0.8, -19.8, 0.8, 0.5), (1.9, -18.6, 0.6, 0.9), (-0.2, -13.6, 0.5, 0.35),
                                     (0.9, -22.2, 0.9, 0.35))):
    bl.cyl(f'puddle{k}', puddle, (x, YS + 0.003, z), 1.0, 0.002, seg=20, rot=None)
    ob = bpy.data.objects[f'puddle{k}']
    ob.scale = (rx, rz, 1)

V.house_lights(SCENE)
shots = [
    ('terrace', (-2.55, YS + 1.62, -19.2), (1.2, YS + 0.6, -14.0), 18, (540, 960)),
    ('tank', (-0.6, YS + 1.62, -17.5), (1.45, YS + 0.9, -21.6), 20, (540, 960)),
    ('mumty', (1.2, YS + 1.62, -21.0), (-2.5, YS + 1.3, -17.5), 20, (540, 960)),
]
V.previews('rooftop', shots)
_all = [o for o in sc.objects if o.type == 'MESH' and not o.get('blocker')]
print('[rooftop] triangles HD:', K.tris(_all), flush=True)
if os.environ.get('NOBAKE') == '1':
    sys.exit(0)
V.bake_two(SCENE, {'roof': int(os.environ.get('LM_SIZE', '2048'))}, samples=int(os.environ.get('BAKE_SPP', '128')), extra={'spots': SPOTS})
