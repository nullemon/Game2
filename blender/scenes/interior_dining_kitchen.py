import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..')); import bl
"""interior_dining_kitchen (v8): dining area + kitchen (x -5.425..-0.85, z -5.5..-9.6, open to the hallway at
z -5.9..-7.5) and the storage room behind it (z -9.75..-12.55, door_storage is in interior_hall_rooms).
Nodes: dining_table, plate_spot_1..4, place_stack, stove, sink, kitchen_drawer, fuse_1, calendar, grocery_shelf,
store_box_1..5, fuse_2, switch_kitchen, window_kitchen. See blender/LAYOUT_V8.md."""
import math
import bpy
import v8kit as V
import v8art
import hd_kit as K

SCENE = V.DK
sc = bl.reset(threads=2)
bl.world(color=(0.012, 0.016, 0.026), strength=1.0)
V.OWNER = SCENE
V.LMG.update({'dining': 'dining', 'storage': 'dining', 'door': 'dining', '*': 'dining'})
M = V.mats()
ART = v8art.save_all(os.path.join(bl.TEX_DIR, 'v8'))
rain = bl.image_material('win_rain', ART['v8_rain_glass'], unlit=True)
cal_m = bl.image_material('v8_calendar', ART['v8_calendar'])
SPOTS = {}

V.build_walls(SCENE)
V.build_floors(SCENE)
V.skirting(SCENE)
V.house_lights(SCENE)
LG = 'dining'


def nd(name, ob_or_list):
    """make an existing object (or join a list) into a named dyn node"""
    obs = ob_or_list if isinstance(ob_or_list, list) else [ob_or_list]
    j = bl.join(obs, name)
    j['dyn'] = name
    return j


# ------------------------------------------------------------------ dining table for 6 + chairs + place spots
TX_, TZ_ = -2.30, -6.75
V.table('dining_table', TX_, TZ_, 1.80, 0.90, lm=LG)
for k, dx in enumerate((-0.60, 0.0, 0.60)):
    V.chair(f'dchair_f{k}', TX_ + dx, TZ_ + 0.62, 0.0)          # front side, sitter faces -z
    V.chair(f'dchair_b{k}', TX_ + dx, TZ_ - 0.62, math.pi)
# oilcloth table cover
bl.box('table_cover', M['cloth2'], (TX_, 0.762, TZ_), (1.70, 0.004, 0.84), kind='vc')
# 4 marked place spots (faint mat circles) -- the plates go here
spots = [(-2.90, -6.48), (-1.70, -6.48), (-2.90, -7.02), (-1.70, -7.02)]
for i, (x, z) in enumerate(spots):
    bl.cyl(f'plate_spot_{i + 1}', M['jute'], (x, 0.766, z), 0.17, 0.004, seg=16, kind='vc', dyn=f'plate_spot_{i + 1}', pivot=(x, 0.766, z))
    SPOTS[f'plate_spot_{i + 1}'] = [x, 0.77, z]
# a water jug + pickle jar in the middle
K.lathe('jug', M['steel'], (TX_, 0.765, TZ_), [(0, 0), (0.07, 0), (0.08, 0.10), (0.06, 0.20), (0.065, 0.24), (0.0, 0.24)], seg=12, kind='vc')
bl.cyl('pickle_jar', M['glass_cup'], (TX_ + 0.3, 0.82, TZ_ + 0.05), 0.05, 0.11, seg=10, kind='vc')

# ------------------------------------------------------------------ kitchen counters (L along the left + back wall)
CT = 0.90     # counter top
# left counter x -5.425..-4.825, z -9.0..-7.4 ; back counter z -9.6..-9.0, x -5.425..-2.25
V.faces_obj('counter_left', M['brick'], [(-5.425, -4.84, 0.0, CT - 0.03, -9.0, -7.40, ['+x', '+z'])], lm=LG)
V.faces_obj('counter_back', M['brick'], [(-5.425, -2.25, 0.0, CT - 0.03, -9.585, -9.0, ['+z', '+x'])], lm=LG)
# granite / kadappa stone tops
bl.box('top_left', M['black'], (-5.12, CT - 0.015, -8.20), (0.62, 0.03, 1.62), kind='lm', lm=LG, bevel=0.004)
bl.box('top_back', M['black'], (-3.84, CT - 0.015, -9.30), (3.20, 0.03, 0.62), kind='lm', lm=LG, bevel=0.004)
# tiled dado above the counters
bl.box('tiles_back', M['plastic_w'], (-3.84, CT + 0.30, -9.58), (3.20, 0.60, 0.01), lm=LG)
bl.box('tiles_left', M['plastic_w'], (-5.42, CT + 0.30, -8.20), (0.01, 0.60, 1.60), lm=LG)
# drawer (dyn: slides +z) with fuse_1 inside, and two fixed shutters
DX, DY, DZ = -2.75, 0.78, -9.00
bl.box('kitchen_drawer', M['wood'], (DX, DY, DZ - 0.25), (0.45, 0.12, 0.50), lm=LG, dyn='kitchen_drawer', pivot=(DX, DY, DZ))
bl.box('kitchen_drawer_pull', M['steel'], (DX, DY, DZ + 0.01), (0.14, 0.02, 0.02), kind='vc', dyn='kitchen_drawer', pivot=(DX, DY, DZ))
bl.box('fuse_1', M['plastic_w'], (DX + 0.08, DY + 0.07, DZ - 0.20), (0.09, 0.03, 0.035), kind='vc', dyn='fuse_1', pivot=(DX + 0.08, DY + 0.07, DZ - 0.20))
for k in range(4):
    bl.box(f'spoon_tray{k}', M['steel'], (DX - 0.12 + k * 0.05, DY + 0.065, DZ - 0.3), (0.012, 0.01, 0.18), kind='vc')
for k, x in enumerate((-3.40, -4.10, -4.80)):
    bl.box(f'shutter{k}', M['wood'], (x, 0.42, -8.99), (0.60, 0.70, 0.02), lm=LG)
    bl.box(f'shutter_pull{k}', M['steel'], (x + 0.22, 0.65, -8.975), (0.02, 0.10, 0.015), kind='vc')
# gas stove + red cylinder under the counter + pressure cooker + kadhai
bl.box('stove', M['steel'], (-3.70, CT + 0.05, -9.30), (0.70, 0.10, 0.40), kind='vc', bevel=0.01, dyn='stove', pivot=(-3.70, CT, -9.30))
for k in (-1, 1):
    bl.cyl(f'burner{k}', M['black'], (-3.70 + k * 0.17, CT + 0.11, -9.30), 0.07, 0.02, seg=10, kind='vc')
    bl.box(f'knob{k}', M['black'], (-3.70 + k * 0.08, CT + 0.05, -9.095), (0.03, 0.03, 0.02), kind='vc')
K.lathe('cooker', M['steel'], (-3.53, CT + 0.12, -9.30), [(0, 0), (0.10, 0), (0.11, 0.02), (0.11, 0.16), (0.08, 0.17), (0.0, 0.17)], seg=12, kind='vc')
bl.cyl('cooker_weight', M['black'], (-3.53, CT + 0.32, -9.30), 0.015, 0.05, seg=6, kind='vc')
K.lathe('kadhai', M['black'], (-3.87, CT + 0.12, -9.30), [(0, 0), (0.08, 0.005), (0.14, 0.05), (0.15, 0.08), (0.145, 0.08), (0.07, 0.012), (0, 0.01)], seg=12, kind='vc')
bl.cyl('gas_cylinder', M['plastic_r'], (-3.70, 0.40, -9.28), 0.15, 0.62, seg=12, kind='vc')
bl.rod('gas_pipe', M['plastic_r'], (-3.70, 0.72, -9.28), (-3.95, CT + 0.05, -9.45), 0.008, seg=4, kind='vc')
SPOTS['stove'] = [-3.70, CT + 0.1, -9.30]
# sink in the left counter (steel basin) + tap + plate drain rack
bl.box('sink', M['steel'], (-5.10, CT - 0.08, -8.30), (0.45, 0.16, 0.50), kind='vc', dyn='sink', pivot=(-5.10, CT, -8.30))
bl.box('sink_in', M['black'], (-5.10, CT - 0.005, -8.30), (0.38, 0.01, 0.43), kind='vc')
bl.rod('tap', M['steel'], (-5.38, CT, -8.30), (-5.38, CT + 0.25, -8.30), 0.012, seg=6, kind='vc')
bl.rod('tap_spout', M['steel'], (-5.38, CT + 0.25, -8.30), (-5.20, CT + 0.22, -8.30), 0.01, seg=6, kind='vc')
SPOTS['sink'] = [-5.10, CT, -8.30]
bl.box('drain_rack', M['steel'], (-5.12, CT + 0.12, -7.70), (0.35, 0.24, 0.40), kind='vc')
for k in range(5):
    V.plate(f'rack_plate{k}', -5.12, CT + 0.03, -7.85 + k * 0.07, r=0.12)
# window above the sink
V.window('window_kitchen', 'x', -5.5875 + 0.1625, -8.30, 1.0, 1.00, 2.10, 1, rain, LG)
# steel dabbas on a wall shelf above the back counter + spice box + utensils rail
bl.box('dabba_shelf', M['wood'], (-4.40, 1.70, -9.47), (1.60, 0.03, 0.26), lm=LG)
for k in range(8):
    V.dabba(f'dabba{k}', -5.10 + k * 0.19, 1.715, -9.47, r=0.065 - 0.01 * (k % 3), h=0.14 + 0.04 * (k % 2))
bl.rod('utensil_rail', M['steel'], (-3.4, 1.35, -9.57), (-2.4, 1.35, -9.57), 0.008, seg=5, kind='vc')
for k in range(6):
    x = -3.30 + k * 0.17
    bl.rod(f'ladle{k}', M['steel'], (x, 1.35, -9.555), (x, 1.05, -9.555), 0.005, seg=4, kind='vc')
    bl.sphere(f'ladle_b{k}', M['steel'], (x, 1.04, -9.55), (0.035, 0.02, 0.035), seg=6, rings=3, kind='vc')
bl.cyl('masala_dabba', M['steel'], (-4.45, CT + 0.04, -9.25), 0.12, 0.08, seg=14, kind='vc')
# calendar on the back wall by the window (May 2016, date circled)
CAL = (-4.55, 1.70, -9.584)
V.image_quad('calendar', cal_m, [(CAL[0] - 0.16, CAL[1] - 0.24, CAL[2] + 0.004), (CAL[0] + 0.16, CAL[1] - 0.24, CAL[2] + 0.004),
                                 (CAL[0] + 0.16, CAL[1] + 0.24, CAL[2] + 0.004), (CAL[0] - 0.16, CAL[1] + 0.24, CAL[2] + 0.004)],
             lm=LG, dyn='calendar')
bl.box('calendar_nail', M['black'], (CAL[0], CAL[1] + 0.26, CAL[2] + 0.01), (0.01, 0.01, 0.02), kind='vc')
# grocery shelf (open, against the back partition, beside the counter) with jars, sacks, oil cans
ys = V.shelf_rack('grocery_shelf_rack', -1.55, -9.42, 1.10, 0.33, 1.85, n=5, mat=M['wood_vc'])
jar_mats = [M['food_red'], M['food_yel'], M['glass_cup'], M['plastic_w'], M['green']]
for i, y in enumerate(ys[1:]):
    for k in range(5):
        x = -1.98 + k * 0.21
        if (i + k) % 3 == 0:
            V.dabba(f'gjar{i}{k}', x, y + 0.01, -9.42, r=0.06, h=0.16, mat=M['steel'])
        else:
            bl.cyl(f'gjar{i}{k}', jar_mats[(i + k) % 5], (x, y + 0.09, -9.42), 0.055, 0.17, seg=8, kind='vc')
bl.box('oil_can', M['tin'], (-1.80, 0.20, -9.40), (0.24, 0.32, 0.24), kind='vc')
bl.sphere('rice_sack', M['jute'], (-1.25, 0.22, -9.36), (0.22, 0.22, 0.17), seg=10, rings=6, kind='vc')
bl.box('grocery_shelf', M['wood'], (-1.55, 1.86, -9.42), (1.14, 0.03, 0.35), lm=LG, dyn='grocery_shelf', pivot=(-1.55, 1.0, -9.42))
# the place stack (pickup source): 4 plates, 4 spoons, 4 glasses on the counter end by the table
PS = (-2.55, CT, -9.25)
pl = [V.plate(f'ps_plate{k}', PS[0], PS[1] + k * 0.02, PS[2]) for k in range(4)]
nd('place_stack', pl)
for k in range(4):
    nd(f'stack_glass_{k + 1}', [V.glass_tumbler(f'sg{k}', PS[0] + 0.25 + (k % 2) * 0.08, PS[1], PS[2] - 0.05 + (k // 2) * 0.09)])
    nd(f'stack_spoon_{k + 1}', V.spoon(f'ss{k}', PS[0] - 0.22, PS[1] + 0.002 + k * 0.006, PS[2] + 0.02, yaw=0.1 * k))
SPOTS['place_stack'] = list(PS)
# fridge (2016: a single-door fridge by the opening)
bl.box('fridge', M['plastic_w'], (-1.20, 0.80, -8.55), (0.58, 1.60, 0.62), kind='vc', bevel=0.03)
bl.box('fridge_handle', M['steel'], (-0.95, 1.10, -8.235), (0.03, 0.35, 0.02), kind='vc')
bl.box('fridge_led', M['pw_led'], (-1.0, 1.50, -8.236), (0.01, 0.01, 0.004))
V.switchboard('switch_kitchen', (-0.88, 1.30, -7.70), (-1, 0, 0))
# a dish of cut onions, a steel thali by the stove (Alka is cooking)
V.plate('thali_stove', -3.20, CT, -9.30, r=0.16)
for k in range(5):
    bl.sphere(f'onion{k}', M['food_red'], (-3.22 + 0.04 * math.cos(k), CT + 0.03, -9.30 + 0.04 * math.sin(k)), (0.03, 0.025, 0.03), seg=6, rings=4, kind='vc')

# ------------------------------------------------------------------ STORAGE (x -5.425..-0.85, z -9.75..-12.55)
LG2 = 'dining'
# store_box_1: carton stack
nd('store_box_1', [V.carton('sb1a', -1.45, 0.0, -12.20, (0.55, 0.40, 0.45)), V.carton('sb1b', -1.42, 0.40, -12.22, (0.48, 0.32, 0.40), rot=0.2),
                   V.carton('sb1c', -1.48, 0.72, -12.18, (0.40, 0.25, 0.35), rot=-0.15)])
# store_box_2: painted tin trunk
tr = [bl.box('sb2', M['tin'], (-2.70, 0.22, -12.25), (0.85, 0.44, 0.50), kind='vc', bevel=0.02),
      bl.box('sb2_lid', M['tin'], (-2.70, 0.46, -12.25), (0.87, 0.05, 0.52), kind='vc', bevel=0.01),
      bl.box('sb2_hasp', M['brass'], (-2.70, 0.40, -11.995), (0.05, 0.08, 0.01), kind='vc')]
nd('store_box_2', tr)
# store_box_3: steel rack against the back wall with a box on top; fuse_2 on its middle shelf
ys = V.shelf_rack('rack_store', -3.95, -12.30, 1.00, 0.40, 1.80, n=4)
nd('store_box_3', [V.carton('sb3', -3.95, ys[-1] + 0.01, -12.30, (0.50, 0.30, 0.35), mat=M['plastic_b'])])
for k, y in enumerate(ys[:-1]):
    for j in range(3):
        V.carton(f'rack_junk{k}{j}', -4.30 + j * 0.33, y + 0.01, -12.30, (0.25, 0.18 + 0.05 * ((k + j) % 2), 0.30), rot=0.1 * j)
bl.box('fuse_2', M['plastic_w'], (-3.95, ys[1] + 0.03, -12.12), (0.09, 0.03, 0.035), kind='vc', dyn='fuse_2', pivot=(-3.95, ys[1] + 0.03, -12.12))
SPOTS['fuse_2'] = [-3.95, ys[1] + 0.03, -12.12]
# store_box_4: wooden crate on a wall shelf (left wall)
bl.box('store_shelf_l', M['wood'], (-5.20, 0.75, -11.20), (0.45, 0.04, 1.40), lm=LG2)
for z in (-10.55, -11.85):
    bl.box(f'store_shelf_br{z}', M['wood_vc'], (-5.20, 0.37, z), (0.40, 0.74, 0.04), kind='vc')
nd('store_box_4', [bl.box('sb4', M['wood_vc'], (-5.15, 0.95, -11.40), (0.40, 0.36, 0.55), kind='vc', bevel=0.01)])
for k in range(3):
    bl.box(f'sb4_slat{k}', M['wood_vc'], (-4.945, 0.85 + k * 0.1, -11.40), (0.01, 0.05, 0.56), kind='vc')
bl.box('old_radio_box', M['card'], (-5.15, 0.95, -10.75), (0.38, 0.35, 0.40), kind='vc', bevel=0.005)
# store_box_5: jute sack + cane basket (the charger)
nd('store_box_5', [bl.sphere('sb5_sack', M['jute'], (-4.90, 0.28, -10.20), (0.28, 0.28, 0.24), seg=12, rings=7, kind='vc'),
                   K.lathe('sb5_basket', M['card'], (-4.45, 0.0, -10.05), [(0.0, 0), (0.16, 0), (0.22, 0.25), (0.20, 0.26), (0.14, 0.02), (0, 0.02)], seg=12, kind='vc')])
for k, (x, z) in enumerate(((-1.6, -10.0), (-2.0, -10.3), (-1.3, -10.5))):
    pass
# rolled mattresses, a broken chair, old cooler, buckets
bl.cyl('rolled_mattress', M['mattress'], (-3.30, 0.18, -10.05), 0.18, 0.90, seg=10, rot=(0, 0, math.pi / 2), kind='vc')
bl.box('air_cooler', M['plastic_w'], (-1.30, 0.55, -10.10), (0.50, 1.10, 0.40), kind='vc', bevel=0.03)
bl.cyl('bucket_s', M['plastic_b'], (-2.10, 0.17, -11.50), 0.15, 0.34, seg=10, r2=0.13, kind='vc')
V.chair('broken_chair', -2.00, -10.30, 2.2)
for k in range(4):
    V.carton(f'floor_box{k}', -4.40 + k * 0.30, 0.0, -11.85 + 0.15 * (k % 2), (0.28, 0.22, 0.30), rot=0.3 * k)
SPOTS.update({'store_box_1': [-1.45, 0.45, -12.20], 'store_box_2': [-2.70, 0.35, -12.25], 'store_box_3': [-3.95, 1.2, -12.30],
              'store_box_4': [-5.05, 0.80, -11.40], 'store_box_5': [-4.90, 0.40, -10.20], 'fuse_1': [DX + 0.08, DY + 0.07, DZ - 0.20],
              'calendar': list(CAL)})
# cobweb-free but dusty: dust boxes on the floor done; a bare bulb is in V.house_lights

# ------------------------------------------------------------------ previews + bake
shots = [
    ('dining', (-0.4, 1.62, -5.7), (-3.0, 0.8, -8.4), 18, (540, 960)),
    ('kitchen', (-2.2, 1.62, -7.2), (-4.3, 1.1, -9.5), 18, (540, 960)),
    ('storage', (-1.1, 1.62, -10.4), (-3.7, 0.7, -12.4), 18, (540, 960)),
]
V.previews('dining_kitchen', shots)
_all = [o for o in sc.objects if o.type == 'MESH' and not o.get('blocker')]
print('[dining_kitchen] triangles HD:', K.tris(_all), flush=True)
if os.environ.get('NOBAKE') == '1':
    sys.exit(0)
V.bake_two(SCENE, {'dining': int(os.environ.get('LM_SIZE', '2048'))}, samples=int(os.environ.get('BAKE_SPP', '128')), extra={'spots': SPOTS})
