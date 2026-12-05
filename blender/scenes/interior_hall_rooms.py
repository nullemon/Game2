import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..')); import bl
"""interior_hall_rooms (v8): the long hallway (z -5.5 .. -18.0, dark section past z -14.1), the guest bedroom,
Cousin 2's room, the parents' room, the stairs up to the terrace (with the stair head / mumty inside), every
room door and the fuse box. Plan + node contract: blender/LAYOUT_V8.md.

    QUICK=1 python blender/scenes/interior_hall_rooms.py      # fast
    python blender/scenes/interior_hall_rooms.py              # final (2 x 2048 lightmaps, ON + OFF)
    NOBAKE=1 / NOPREVIEW=1 / ONLY=hall,guest
"""
import math
import numpy as np
import bpy
import v8kit as V
import v8props as P
import v8art
import hd_kit as K

SCENE = V.HR
sc = bl.reset(threads=2)
bl.world(color=(0.012, 0.016, 0.026), strength=1.0)
V.OWNER = SCENE
V.LMG.update({'hall': 'hall', 'stair': 'hall', 'parents': 'hall', 'door': 'hall', '*': 'hall',
              'guest': 'bed', 'cousin2': 'bed', 'bed': 'bed'})
M = V.mats()
ART = v8art.save_all(os.path.join(bl.TEX_DIR, 'v8'))
rain = bl.image_material('win_rain', ART['v8_rain_glass'], unlit=True)
rain2 = bl.image_material('win_rain2', ART['v8_rain_glass2'], unlit=True)
posters = {k: bl.image_material(f'v8_{k}', ART[f'v8_{k}']) for k in ('poster_car', 'poster_cricket', 'poster_film')}
SPOTS = {}

# ------------------------------------------------------------------ shell
V.build_walls(SCENE)
V.build_floors(SCENE)
V.skirting(SCENE)
V.house_lights(SCENE)

# ------------------------------------------------------------------ doors (dyn, rest = closed; +rotation.y opens into the room)
V.door('door_guest', (0.775, 0, -9.10), '+z', 0.90)
V.door('door_cousin2', (0.775, 0, -10.65), '+z', 0.90)
V.door('door_parents', (0.775, 0, -14.10), '+z', 0.90)
V.door('door_storage', (-0.775, 0, -10.30), '-z', 0.90)
V.door('door_roof', (-3.05, V.YS, -18.475), '+x', 1.00, wall_t=0.15)
# casings around the open arches (dining opening, stair foot, hallway through the back wall)
for nm, ax, c, a0, a1, top in (('arch_dining', 'x', -0.775, -7.50, -5.90, 2.40), ('arch_stair', 'x', -0.775, -13.90, -12.90, 2.40)):
    for s in (-1, 1):
        o = c + s * (0.075 + 0.009)
        for e, sg in ((a0, -1), (a1, 1)):
            bl.box(f'{nm}_c{s}{e}', M['wood'], (o, (top + 0.07) / 2, e + sg * 0.035), (0.018, top + 0.07, 0.07), lm='hall')
        bl.box(f'{nm}_h{s}', M['wood'], (o, top + 0.035, (a0 + a1) / 2), (0.018, 0.07, a1 - a0 + 0.14), lm='hall')

# ------------------------------------------------------------------ stairs (15 risers, x -3.05..-1.85, rising toward -z)
S = V.STAIR
n = 15
run = (S['z0'] - S['z1']) / (n - 1)
for i in range(n):
    ztop = S['z0'] - i * run          # front edge of tread i
    y = S['rise'] * (i + 1) / n
    zb = ztop - (run if i < n - 1 else 0.60)
    bl.box(f'step{i}', M['floor'], ((S['x0'] + S['x1']) / 2, y / 2, (ztop + zb) / 2), (S['x1'] - S['x0'], y, ztop - zb), lm='hall')
    bl.box(f'nosing{i}', M['steel_lm'], ((S['x0'] + S['x1']) / 2, y - 0.004, ztop - 0.012), (S['x1'] - S['x0'], 0.01, 0.025), lm='hall')
# top landing (inside the mumty) z -18.0..-18.5
bl.box('landing_top', M['floor'], ((S['x0'] + S['x1']) / 2, V.YS - 0.05, -18.25), (S['x1'] - S['x0'], 0.10, 0.50), lm='hall')
# handrail on the stair side wall (steel pipe on brackets)
rail = [(-1.875, 0.95 + S['rise'] * k / 4, S['z0'] - (S['z0'] - S['z1']) * k / 4) for k in range(5)]
bl.rod('handrail', M['steel'], rail[0], rail[-1], 0.02, seg=8, kind='vc')
for k, p in enumerate(rail[1:-1]):
    bl.rod(f'rail_br{k}', M['steel'], p, (p[0] + 0.07, p[1] - 0.05, p[2]), 0.008, seg=5, kind='vc')
# mumty inner faces (stair head above the slab): x -3.05 / -1.85, back wall with the roof door, ceiling
mt = V.MUMTY
V.faces_obj('mumty_in', M['wall'], [
    (-3.05, -3.04, V.YS, mt['top'] - 0.15, -18.40, -15.15, ['+x']),
    (-1.86, -1.85, V.YS, mt['top'] - 0.15, -18.40, -15.15, ['-x']),
    (-3.05, -1.85, V.YS, mt['top'] - 0.15, -15.16, -15.15, ['-z']),
    (-2.05, -1.85, V.YS, mt['top'] - 0.15, -18.40, -18.39, ['+z']),
    (-3.05, -2.05, V.YS + 2.10, mt['top'] - 0.15, -18.40, -18.39, ['+z']),
    (-3.05, -1.85, mt['top'] - 0.161, mt['top'] - 0.16, -18.40, -15.15, ['-y']),
    # slab edge round the stair void (seen from the flight) + the strip under the mumty front wall
    (-3.05, -1.85, V.YC, V.YS, -15.006, -15.005, ['-z']),
    (-3.05, -1.85, V.YS - 0.001, V.YS, -15.15, -15.005, ['-y']),
    # slab edges along the flight sides between ceiling and slab top
    (-3.05, -3.04, V.YC, V.YS, -18.40, -15.0, ['+x']), (-1.86, -1.85, V.YC, V.YS, -18.40, -15.0, ['-x'])], lm='hall')
V.bulb('mumty_bulb', (-2.45, mt['top'] - 0.35, -16.8), 0.0, mesh=True, dead=True)

# ------------------------------------------------------------------ hallway dressing
# fuse box (left wall, dark section) with door + 3 sockets + 3 inserted fuses (hidden by the game until placed)
FB = (-0.70, 1.55, -14.60)
bl.box('fusebox', M['metal'], (FB[0] + 0.05, FB[1], FB[2]), (0.10, 0.42, 0.32), kind='vc', dyn='fusebox', pivot=FB)
bl.box('fusebox_door', M['metal'], (FB[0] + 0.105, FB[1], FB[2]), (0.012, 0.40, 0.30), kind='vc', dyn='fusebox_door', pivot=(FB[0] + 0.105, FB[1], FB[2] + 0.15))
for i, yy in enumerate((1.66, 1.55, 1.44)):
    bl.box(f'fuse_socket_{i + 1}', M['black'], (FB[0] + 0.085, yy, FB[2]), (0.03, 0.05, 0.12), kind='vc', dyn=f'fuse_socket_{i + 1}', pivot=(FB[0] + 0.085, yy, FB[2]))
    bl.box(f'fuse_in_{i + 1}', M['plastic_w'], (FB[0] + 0.095, yy, FB[2]), (0.03, 0.035, 0.09), kind='vc', dyn=f'fuse_in_{i + 1}', pivot=(FB[0] + 0.095, yy, FB[2]))
bl.rod('fusebox_conduit', M['black'], (FB[0] + 0.03, FB[1] + 0.21, FB[2]), (FB[0] + 0.03, V.YC, FB[2]), 0.015, seg=6, kind='vc')
bl.box('meter_board', M['wood'], (FB[0] + 0.012, FB[1] + 0.05, FB[2] + 0.42), (0.024, 0.32, 0.26), lm='hall')
bl.box('meter', M['black'], (FB[0] + 0.06, FB[1] + 0.05, FB[2] + 0.42), (0.08, 0.18, 0.13), kind='vc')
# switch boards
V.switchboard('switch_hall', (0.70, 1.30, -5.75), (-1, 0, 0))
V.switchboard('switch_guest', (0.85, 1.30, -7.95), (1, 0, 0))
V.switchboard('switch_cousin2', (0.85, 1.30, -10.85), (1, 0, 0))
V.switchboard('switch_parents', (0.85, 1.30, -14.30), (1, 0, 0))
V.switchboard('switch_stair', (-1.0, 1.30, -12.92), (0, 0, -1))
# shoe rack + chappals at the hallway start, a wall clock, framed photos, calendar-free walls in the dark part
bl.box('shoe_rack', M['wood'], (-0.55, 0.30, -6.0 + 0.0), (0.28, 0.60, 0.70), lm='hall', bevel=0.008)
for k in range(3):
    bl.box(f'shoe_rack_sh{k}', M['wood_vc'], (-0.42, 0.12 + k * 0.2, -6.0), (0.02, 0.02, 0.66), kind='vc')
    for j in range(2):
        bl.box(f'shoe{k}{j}', M['black'] if (k + j) % 2 else M['plastic_b'], (-0.55, 0.16 + k * 0.2, -6.18 + j * 0.3), (0.10, 0.06, 0.25), kind='vc', bevel=0.02)
bl.cyl('clock', M['plastic_w'], (0.69, 2.15, -12.0), 0.15, 0.04, seg=16, rot=(0, 0, math.pi / 2), kind='vc')
bl.cyl('clock_face', M['paper'], (0.665, 2.15, -12.0), 0.13, 0.01, seg=16, rot=(0, 0, math.pi / 2), kind='vc')
for k, (z, y) in enumerate(((-8.6, 1.70), (-11.6, 1.55), (-16.8, 1.65))):
    bl.box(f'hframe{k}', M['wood_vc'], (-0.69, y, z), (0.02, 0.36, 0.28), kind='vc')
    bl.box(f'hpic{k}', M['paper'], (-0.678, y, z), (0.005, 0.30, 0.22), kind='vc')
# a pooja-shelf bracket with a dead diya at the dark end, a wet floor cloth
bl.box('wall_shelf', M['wood'], (0.66, 1.25, -17.3), (0.18, 0.03, 0.5), lm='hall')
K.lathe('diya', M['card'], (0.64, 1.265, -17.3), [(0.0, 0), (0.04, 0), (0.05, 0.02), (0.045, 0.025), (0.0, 0.01)], seg=8, kind='vc')
bl.box('floor_cloth', M['jute'], (0.0, 0.004, -5.75), (0.70, 0.008, 0.45), kind='vc')

# ------------------------------------------------------------------ GUEST BEDROOM (x .85..5.425, z -5.5..-9.3), blue
beds = {'bed_you': 1.70, 'bed_cousin': 2.95, 'bed_sister': 4.20}
cases = {'bed_you': ('blue', 'pinstripe'), 'bed_cousin': ('green', 'border'), 'bed_sister': ('pink', 'dots')}
for nm, x in beds.items():
    for ob in V.cot(nm, x, -6.55, pillow=cases[nm]):
        pass
    SPOTS[nm] = [x, 0.55, -6.55]
    SPOTS['luggage_spot_' + str(list(beds).index(nm) + 1)] = [x, 0.60, -7.15]
    SPOTS['under_' + nm] = [x, 0.15, -6.55]
# folded bedsheets + a towel on the cots
for k, x in enumerate((1.70, 2.95, 4.20)):
    bl.box(f'sheet_fold{k}', M['cloth'], (x, 0.62, -7.25), (0.5, 0.06, 0.30), kind='vc', bevel=0.02)
# cupboard_hide: wooden almirah on the back partition (hollow inside, doors dyn)
CX, CZ, CW, CD, CH = 3.50, -9.0, 1.30, 0.55, 2.0
cz0 = -9.30          # back face on the partition
V.faces_obj('cupboard_hide', M['wood'], [
    (CX - CW / 2, CX + CW / 2, 0.0, CH, cz0, cz0 + CD, ['+y', '-x', '+x']),
    (CX - CW / 2 + 0.02, CX + CW / 2 - 0.02, 0.05, CH - 0.02, cz0 + 0.01, cz0 + CD - 0.02, ['-y']),   # inside top
], lm='bed')
V.faces_obj('cupboard_hide_in', M['wood'], [
    (CX - CW / 2 + 0.02, CX + CW / 2 - 0.02, 0.05, CH - 0.02, cz0 + 0.01, cz0 + CD, ['+x', '-x', '+z', '+y']),
], lm='bed')
bl.rod('cupboard_rail', M['steel'], (CX - CW / 2 + 0.05, 1.75, cz0 + 0.30), (CX + CW / 2 - 0.05, 1.75, cz0 + 0.30), 0.01, seg=6, kind='vc')
for k in range(4):
    bl.box(f'hung_cloth{k}', M['cloth2'], (CX - 0.45 + k * 0.12, 1.30, cz0 + 0.30), (0.02, 0.85, 0.42), rot=(0, 0.2 * (k - 1.5), 0), kind='vc')
for s, hx in ((-1, CX - CW / 2), (1, CX + CW / 2)):
    nm = 'cupboard_hide_door_l' if s < 0 else 'cupboard_hide_door_r'
    dz = cz0 + CD + 0.012
    bl.box(nm, M['wood'], (hx - s * CW / 4, CH / 2 + 0.02, dz), (CW / 2 - 0.01, CH - 0.06, 0.024), bevel=0.004, lm='bed', dyn=nm, pivot=(hx, 0, dz))
    bl.box(nm + '_knob', M['brass'], (hx - s * (CW / 2 - 0.07), 1.05, dz + 0.02), (0.02, 0.10, 0.02), kind='vc', dyn=nm, pivot=(hx, 0, dz))
    for o in (bpy.data.objects[nm], bpy.data.objects[nm + '_knob']):
        o.visible_shadow = False
SPOTS['cupboard_hide_inside'] = [CX, 0.0, -9.02]
# window (right wall) + latch, curtains rod
V.window('window_guest', 'x', 5.5875 - 0.1625, -8.10, 1.0, 0.95, 2.10, -1, rain, 'bed')
bl.rod('curtain_rod_g', M['steel'], (5.36, 2.22, -7.45), (5.36, 2.22, -8.75), 0.01, seg=6, kind='vc')
for k, z in enumerate((-7.50, -8.70)):
    bl.box(f'curtain_g{k}', M['cloth2'], (5.34, 1.55, z), (0.03, 1.35, 0.22), kind='vc')
# luggage corner: an empty plastic stool, a mirror, wall hooks with a towel
bl.cyl('stool_g', M['plastic_r'], (5.05, 0.22, -5.85), 0.17, 0.44, seg=12, r2=0.14, kind='vc')
bl.box('mirror_g', M['glass_cup'], (5.41, 1.55, -6.3), (0.01, 0.45, 0.32), kind='vc')
bl.box('mirror_g_frame', M['wood_vc'], (5.415, 1.55, -6.3), (0.012, 0.5, 0.37), kind='vc')
for k in range(3):
    bl.rod(f'hook_g{k}', M['steel'], (0.86, 1.80, -6.0 - k * 0.25), (0.92, 1.84, -6.0 - k * 0.25), 0.006, seg=4, kind='vc')
bl.box('towel_g', M['cloth'], (0.90, 1.55, -6.25), (0.02, 0.50, 0.30), kind='vc')

# ceiling fans (dyn, spin when the power is on)
def fan(name, x, z, lm):
    y = V.YC
    bl.rod(name + '_rod', M['plastic_w'], (x, y, z), (x, y - 0.35, z), 0.012, seg=6, kind='vc')
    bl.cyl(name + '_canopy', M['plastic_w'], (x, y - 0.03, z), 0.06, 0.06, seg=10, kind='vc')
    bl.cyl(name, M['plastic_w'], (x, y - 0.40, z), 0.10, 0.09, seg=12, kind='vc', dyn=name, pivot=(x, y - 0.40, z))
    for k in range(3):
        a = k * 2 * math.pi / 3
        bl.box(f'{name}_blade{k}', M['plastic_w'], (x + math.cos(a) * 0.42, y - 0.42, z + math.sin(a) * 0.42), (0.62, 0.008, 0.11),
               rot=(0, -a, 0.06), kind='vc', dyn=name, pivot=(x, y - 0.40, z))


fan('fan_guest', 3.1, -7.3, 'bed')
fan('fan_cousin2', 3.1, -11.0, 'bed')
fan('fan_parents', 1.95, -15.8, 'hall')

# ------------------------------------------------------------------ COUSIN 2's ROOM (x .85..5.425, z -9.45..-12.55), green
for ob in V.cot('bed_cousin2', 4.33, -11.88, w=1.15, L=1.95, along='x', clear=0.30, pillow=('grey', 'pinstripe')):
    pass
bl.box('bed_cousin2_blanket', M['cloth2'], (4.2, 0.63, -11.80), (1.3, 0.05, 1.0), kind='vc', bevel=0.02)
SPOTS['bed_cousin2'] = [4.33, 0.55, -11.88]
SPOTS['lighter_spot'] = [3.6, 0.55, -11.55]
# desk + chair + lamp + books + laptop/phone charger
V.table('desk_cousin2', 1.70, -9.85, 1.10, 0.55, lm='bed')
V.chair('desk_chair', 1.70, -10.45, math.pi)
bl.cyl('desk_lamp_base', M['black'], (1.25, 0.79, -9.70), 0.07, 0.03, seg=10, kind='vc')
bl.rod('desk_lamp_arm', M['black'], (1.25, 0.80, -9.70), (1.25, 1.12, -9.78), 0.008, seg=5, kind='vc')
bl.cyl('desk_lamp_shade', M['plastic_b'], (1.25, 1.12, -9.78), 0.08, 0.10, seg=10, r2=0.04, kind='vc')
for k in range(5):
    bl.box(f'book_c{k}', [M['plastic_r'], M['plastic_b'], M['paper'], M['green'], M['tin']][k], (1.9 + k * 0.045, 0.88, -9.68), (0.035, 0.20, 0.16), kind='vc')
bl.box('laptop', M['black'], (1.75, 0.78, -9.95), (0.34, 0.02, 0.24), kind='vc')
# posters
V.poster('poster_car', 5.42, 1.65, -11.2, 0.45, 0.64, (-1, 0, 0), posters['poster_car'])
V.poster('poster_cricket', 3.6, 1.70, -12.54, 0.45, 0.64, (0, 0, 1), posters['poster_cricket'])
V.poster('poster_film', 0.86, 1.70, -12.0, 0.42, 0.60, (1, 0, 0), posters['poster_film'])
V.window('window_cousin2', 'x', 5.5875 - 0.1625, -10.40, 1.0, 0.95, 2.10, -1, rain2, 'bed')
# clothes over a plastic chair, a cricket bat, a bag
V.chair('plastic_chair', 1.25, -12.05, 0.4, mat=M['plastic_w'])
bl.box('clothes_c', M['cloth2'], (1.25, 0.60, -12.05), (0.40, 0.08, 0.40), rot=(0, 0.4, 0), kind='vc', bevel=0.02)
bl.box('bat', M['wood_vc'], (2.30, 0.42, -12.45), (0.10, 0.84, 0.04), rot=(0, 0, 0.15), kind='vc')
# Cousin 2's cricket kit bag on the floor by the bat (was a faceted blue blob)
P.kit_bag('bag_c', (2.86, 0.0, -12.28), yaw=0.06)

# ------------------------------------------------------------------ PARENTS' ROOM (x .85..3.05, z -12.9..-18.0), peach
# double bed against the right wall
BX, BZ = 2.27, -15.90
V.faces_obj('bed_parents', M['wood'], [(BX - 0.76, BX + 0.76, 0.05, 0.40, BZ - 0.98, BZ + 0.98, ['+x', '-x', '+z', '-z', '+y'])], lm='hall')
bl.box('bed_parents_head', M['wood'], (BX, 0.70, BZ - 0.99), (1.52, 0.70, 0.05), bevel=0.01, lm='hall')
bl.box('bed_parents_mattress', M['mattress'], (BX, 0.49, BZ + 0.03), (1.46, 0.18, 1.88), bevel=0.04, kind='vc')
bl.box('bed_parents_sheet', M['cloth2'], (BX, 0.585, BZ + 0.35), (1.50, 0.03, 1.15), kind='vc')
for k in (-1, 1):
    P.pillow(f'pillow_p{k}', (BX + k * 0.36, 0.583, BZ - 0.70), L=0.60, W=0.38, T=0.14, yaw=k * 0.04, tilt=(-0.05, 0.0), pal='floral', style='dots', seed=3 + k)
SPOTS['bed_parents'] = [BX, 0.5, BZ]
# steel almirah (Godrej), dressing table with a mirror, suitcases on top of the almirah
bl.box('almirah_parents', M['metal'], (1.40, 0.95, -17.68), (0.90, 1.90, 0.55), kind='vc', bevel=0.01)
bl.box('almirah_line', M['black'], (1.40, 0.95, -17.40), (0.006, 1.80, 0.004), kind='vc')
bl.box('suitcase_p', M['tin'], (1.40, 2.00, -17.68), (0.70, 0.20, 0.45), kind='vc', bevel=0.02)
V.table('dresser', 1.20, -13.40, 0.70, 0.40, h=0.72, lm='hall')
bl.box('dresser_mirror', M['glass_cup'], (1.20, 1.30, -13.215), (0.50, 0.70, 0.01), kind='vc')
for k in range(4):
    bl.cyl(f'bottle_p{k}', [M['plastic_r'], M['plastic_w'], M['glass_cup'], M['plastic_b']][k], (1.0 + k * 0.12, 0.79, -13.45), 0.025, 0.12, seg=8, kind='vc')
V.window('window_parents', 'x', 3.125 - 0.075, -15.90, 1.0, 0.95, 2.10, -1, rain, 'hall')
bl.box('saree_hang', M['cloth2'], (2.98, 1.35, -14.3), (0.03, 1.1, 0.5), kind='vc')

# ------------------------------------------------------------------ previews
shots = [
    ('hall', (0.0, 1.62, -5.9), (0.0, 1.30, -14.0), 20, (540, 960)),
    ('hall_dark', (0.0, 1.62, -12.2), (0.0, 1.25, -18.2), 22, (540, 960)),
    ('guest', (1.20, 1.62, -8.9), (3.8, 0.80, -6.2), 18, (540, 960)),
    ('cupboard', (2.0, 1.62, -6.9), (3.6, 1.0, -9.3), 20, (540, 960)),
    ('cousin2', (1.10, 1.62, -9.9), (4.6, 0.8, -12.0), 18, (540, 960)),
    ('parents', (1.10, 1.62, -13.6), (2.2, 0.7, -17.3), 18, (540, 960)),
    ('stairs', (-2.45, 1.62, -13.15), (-2.45, 2.75, -17.8), 18, (540, 960)),
]
V.previews('hall_rooms', shots)
_all = [o for o in sc.objects if o.type == 'MESH' and not o.get('blocker')]
print('[hall_rooms] triangles HD:', K.tris(_all), ' LIGHT:', K.tris([o for o in _all if not o.get('hd_only')]), flush=True)
if os.environ.get('NOBAKE') == '1':
    sys.exit(0)
V.bake_two(SCENE, {'hall': int(os.environ.get('LM_SIZE', '2048')), 'bed': int(os.environ.get('LM_SIZE', '2048'))},
           samples=int(os.environ.get('BAKE_SPP', '128')), extra={'spots': SPOTS})
