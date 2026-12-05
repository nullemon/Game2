"""v8 house kit: the shared floor plan (LAYOUT_V8.md), wall ownership per scene, furniture helpers and the
two-state (power ON / power OFF) lightmap bake.

Every v8 interior scene builds the WHOLE house's walls/slabs: the faces it owns become exported geometry, all
other faces become bake-only blockers (ob['blocker']=True, never exported). All house lights exist in every bake,
so light spill between rooms is consistent across the zone scenes.

    import v8kit as V
    V.house(owner='interior_hall_rooms', lm={'hall': ..})   # walls / floors / ceilings / openings
    V.lights()                                               # every ON light + the moon, tagged by state
    V.bake_two('interior_hall_rooms', {'hall': 2048, 'bed': 2048})
"""
import os, sys, math, json
import numpy as np
import bpy, bmesh
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bl
import hd_kit as K

LIV, DK, HR, RM, RF = 'interior_living', 'interior_dining_kitchen', 'interior_hall_rooms', 'interior_room', 'rooftop'
YC = 2.95          # ceiling
YS = 3.30          # slab top = terrace floor
DOOR_H = 2.10
LM_SCALE_OFF = 0.5  # OFF lightmaps are encoded 3x brighter than ON (precision in the dark); runtime: lm_scale_off
VC_SCALE_OFF = 1.0

OWNER = None       # current scene
LMG = {}           # owner-room -> lightmap group for this scene
_mats = {}


# ---------------------------------------------------------------------------------------------- materials
def mats():
    """the v8 material set (shared by all v8 scenes; each scene only uses some)."""
    if _mats:
        return _mats
    M = _mats
    P = bl.material
    M['floor'] = P('v8_kota_floor', pbr='kota_stone_floor', tint=(0.78, 0.80, 0.74), meters=1.6)
    M['wall'] = P('v8_wall_offwhite', pbr='plaster_interior', tint=(0.86, 0.84, 0.78), meters=2.0)
    M['wall_blue'] = P('v8_wall_blue', pbr='plaster_interior', tint=(0.50, 0.68, 0.98), meters=2.0)
    M['wall_green'] = P('v8_wall_green', pbr='plaster_interior', tint=(0.62, 0.82, 0.60), meters=2.0)
    M['wall_peach'] = P('v8_wall_peach', pbr='plaster_interior', tint=(0.92, 0.74, 0.60), meters=2.0)
    M['wall_yellow'] = P('v8_wall_yellow', pbr='plaster_interior', tint=(0.92, 0.84, 0.56), meters=2.0)
    M['wall_damp'] = P('v8_wall_damp', pbr='plaster_damp', tint=(0.70, 0.70, 0.64), meters=1.4)
    M['ceil'] = P('v8_ceiling', pbr='plaster_damp', tint=(0.82, 0.82, 0.78), meters=2.0)
    M['wood'] = P('v8_wood', pbr='mirror_frame_wood', tint=(0.80, 0.66, 0.54), meters=0.6)
    M['wood_vc'] = P('v8_wood_vc', pbr='mirror_frame_wood', tint=(0.80, 0.66, 0.54), meters=0.6, kind='vc')
    M['door'] = P('v8_door', pbr='door_wood', tint=(0.70, 0.56, 0.44), meters=1.0)
    M['cloth'] = P('v8_cloth', pbr='fabric_cotton', tint=(0.85, 0.80, 0.78), meters=0.5, kind='vc')
    M['cloth2'] = P('v8_cloth2', pbr='fabric_saree', tint=(0.80, 0.55, 0.45), meters=0.3, kind='vc', double=True)
    M['concrete'] = P('v8_concrete', pbr='concrete_floor_worn', tint=(0.62, 0.62, 0.60), meters=3.0)
    M['metal'] = P('v8_metal', pbr='metal_painted_car', tint=(0.55, 0.58, 0.60), meters=1.0, kind='vc')
    F = K.flat
    M['steel'] = F('v8_steel', (0.48, 0.48, 0.47), rough=0.25)
    M['steel_lm'] = F('v8_steel_lm', (0.48, 0.48, 0.47), kind='lm', rough=0.3)
    M['black'] = F('v8_black', (0.025, 0.025, 0.027), rough=0.4)
    M['plastic_w'] = F('v8_plastic_white', (0.70, 0.70, 0.66), rough=0.4)
    M['plastic_r'] = F('v8_plastic_red', (0.45, 0.06, 0.05), rough=0.4)
    M['plastic_b'] = F('v8_plastic_blue', (0.08, 0.18, 0.40), rough=0.4)
    M['card'] = F('v8_cardboard', (0.46, 0.34, 0.20), rough=0.9)
    M['tin'] = P('v8_tin', pbr='metal_painted_car', tint=(0.55, 0.30, 0.25), meters=0.8, kind='vc')
    M['jute'] = F('v8_jute', (0.40, 0.32, 0.20), rough=0.95)
    M['brass'] = F('v8_brass', (0.45, 0.32, 0.12), rough=0.35)
    M['mattress'] = P('v8_mattress', pbr='fabric_cotton', tint=(0.62, 0.70, 0.82), meters=0.5, kind='vc')
    M['pillow'] = F('v8_pillow', (0.78, 0.76, 0.70), rough=0.9)
    M['glass_cup'] = F('v8_glass', (0.30, 0.33, 0.33), rough=0.05)
    M['rope'] = F('v8_rope', (0.30, 0.28, 0.24), rough=0.9)
    M['paper'] = F('v8_paper', (0.70, 0.66, 0.56), rough=0.9)
    M['food_red'] = F('v8_food_red', (0.40, 0.10, 0.04), rough=0.6)
    M['food_yel'] = F('v8_food_yel', (0.60, 0.42, 0.08), rough=0.6)
    M['green'] = F('v8_green_leaf', (0.10, 0.22, 0.06), rough=0.7)
    M['brick'] = P('v8_brick', pbr='red_brick', tint=(0.62, 0.55, 0.50), meters=2.0)
    # mains-powered glows (darken them at the power cut) -- 'pw_' prefix is the contract
    M['pw_tube'] = P('pw_tube', emit=(1.0, 0.93, 0.82), strength=6.0)
    M['pw_bulb'] = P('pw_bulb', emit=(1.0, 0.72, 0.42), strength=8.0)
    M['pw_led'] = P('pw_led', emit=(1.0, 0.20, 0.08), strength=3.0)
    M['dead_bulb'] = F('v8_dead_bulb', (0.30, 0.28, 0.24), rough=0.1)
    return M


def power_glows():
    return [m for m in bpy.data.materials if m.name.startswith('pw_')]


# ---------------------------------------------------------------------------------------------- low-level
def _bm_box(bm, x0, x1, y0, y1, z0, z1, faces):
    """add box faces (game coords) to bm; faces = subset of '+x -x +y -y +z -z'"""
    def v(x, y, z):
        return bm.verts.new(bl.gv(x, y, z))
    q = {
        '+x': [(x1, y0, z1), (x1, y0, z0), (x1, y1, z0), (x1, y1, z1)],
        '-x': [(x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (x0, y1, z0)],
        '+y': [(x0, y1, z1), (x1, y1, z1), (x1, y1, z0), (x0, y1, z0)],
        '-y': [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)],
        '+z': [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)],
        '-z': [(x1, y0, z0), (x0, y0, z0), (x0, y1, z0), (x1, y1, z0)],
    }
    for f in faces:
        bm.faces.new([v(*p) for p in q[f]])


def faces_obj(name, mat, boxes, lm=None, blocker=False, kind=None):
    """boxes: [(x0,x1,y0,y1,z0,z1, faces)] -> one mesh object"""
    bm = bmesh.new()
    for b in boxes:
        _bm_box(bm, *b)
    ob = bl._obj(name, bm, mat, lm=lm or 'main', kind=kind)
    if blocker:
        ob['blocker'] = True
    return ob


BLOCK_MAT = None


def _blockmat():
    global BLOCK_MAT
    if BLOCK_MAT is None:
        BLOCK_MAT = bl.material('v8_blocker', color=(0.35, 0.35, 0.33))
    return BLOCK_MAT


# ---------------------------------------------------------------------------------------------- the plan
# Wall: axis ('x' = plane of constant x running along z, 'z' = constant z running along x), centre coord c,
# thickness t, run a0..a1 (along the other axis, a0<a1), sides: owner per side as [(a0,a1,owner,room)]
# ('lo' side = smaller coordinate), openings [(b0,b1,ybot,ytop,reveal_owner,reveal_room)].
# room keys pick the wall paint + lightmap group.
ROOM_MAT = {'hall': 'wall', 'dining': 'wall_yellow', 'storage': 'wall_damp', 'guest': 'wall_blue', 'cousin2': 'wall_green',
            'parents': 'wall_peach', 'stair': 'wall', 'out': 'wall_damp', 'living': 'wall'}

WALLS = [
    # living back wall: its living face/reveals are built by interior_living; the back faces belong to the rooms behind
    dict(n='w_livback', ax='z', c=-5.35, t=0.30, a0=-5.425, a1=5.425,
         lo=[(-5.425, -0.85, DK, 'dining'), (-0.85, 0.85, HR, 'hall'), (0.85, 5.425, HR, 'guest')],
         hi=[(-5.425, 5.425, LIV, 'living')], op=[(-0.70, 0.70, 0.0, 2.40, LIV, 'living')], skip_hi=True),
    # house back wall
    dict(n='w_back', ax='z', c=-12.725, t=0.35, a0=-5.75, a1=5.75,
         lo=[(-5.75, -3.2, None, 'out'), (-3.2, -0.85, HR, 'stair'), (-0.85, 0.85, HR, 'hall'), (0.85, 3.2, HR, 'parents'), (3.2, 5.75, None, 'out')],
         hi=[(-5.75, -5.425, None, 'out'), (-5.425, -0.85, DK, 'storage'), (-0.85, 0.85, HR, 'hall'), (0.85, 5.425, HR, 'cousin2'), (5.425, 5.75, None, 'out')],
         op=[(-0.70, 0.70, 0.0, 2.40, HR, 'hall')]),
    # main shell side walls (behind the living room)
    dict(n='w_left', ax='x', c=-5.5875, t=0.325, a0=-12.55, a1=-5.50, lo=[(-12.55, -5.5, None, 'out')],
         hi=[(-12.55, -9.6, DK, 'storage'), (-9.6, -5.5, DK, 'dining')], op=[(-8.80, -7.80, 1.00, 2.10, DK, 'dining')]),
    dict(n='w_right', ax='x', c=5.5875, t=0.325, a0=-12.55, a1=-5.50, hi=[(-12.55, -5.5, None, 'out')],
         lo=[(-12.55, -9.375, HR, 'cousin2'), (-9.375, -5.5, HR, 'guest')],
         op=[(-10.90, -9.90, 0.95, 2.10, HR, 'cousin2'), (-8.60, -7.60, 0.95, 2.10, HR, 'guest')]),
    # hallway walls (main shell)
    dict(n='w_hall_l', ax='x', c=-0.775, t=0.15, a0=-12.55, a1=-5.50,
         lo=[(-12.55, -9.675, DK, 'storage'), (-9.675, -5.5, DK, 'dining')], hi=[(-12.55, -5.5, HR, 'hall')],
         op=[(-7.50, -5.90, 0.0, 2.40, DK, 'dining'), (-11.20, -10.30, 0.0, DOOR_H, HR, 'hall')]),
    dict(n='w_hall_r', ax='x', c=0.775, t=0.15, a0=-12.55, a1=-5.50, lo=[(-12.55, -5.5, HR, 'hall')],
         hi=[(-12.55, -9.375, HR, 'cousin2'), (-9.375, -5.5, HR, 'guest')],
         op=[(-9.10, -8.20, 0.0, DOOR_H, HR, 'hall'), (-10.65, -9.75, 0.0, DOOR_H, HR, 'hall')]),
    # partitions
    dict(n='w_part_dk', ax='z', c=-9.675, t=0.15, a0=-5.425, a1=-0.85, lo=[(-5.425, -0.85, DK, 'storage')], hi=[(-5.425, -0.85, DK, 'dining')], op=[]),
    dict(n='w_part_gc', ax='z', c=-9.375, t=0.15, a0=0.85, a1=5.425, lo=[(0.85, 5.425, HR, 'cousin2')], hi=[(0.85, 5.425, HR, 'guest')], op=[]),
    # rear extension
    dict(n='w_ext_l', ax='x', c=-3.125, t=0.15, a0=-18.26, a1=-12.90, lo=[(-18.26, -12.9, None, 'out')], hi=[(-18.26, -12.9, HR, 'stair')], op=[]),
    dict(n='w_ext_r', ax='x', c=3.125, t=0.15, a0=-18.26, a1=-12.90, hi=[(-18.26, -12.9, None, 'out')], lo=[(-18.26, -12.9, HR, 'parents')],
         op=[(-16.40, -15.40, 0.95, 2.10, HR, 'parents')]),
    dict(n='w_hall_le', ax='x', c=-0.775, t=0.15, a0=-17.98, a1=-12.90, lo=[(-17.98, -13.975, None, 'stair'), (-13.975, -12.9, HR, 'stair')],
         hi=[(-17.98, -12.9, HR, 'hall')], op=[(-13.90, -12.90, 0.0, 2.40, HR, 'hall')]),
    dict(n='w_stair_side', ax='x', c=-1.775, t=0.15, a0=-17.98, a1=-14.05, lo=[(-17.98, -14.05, HR, 'stair')], hi=[(-17.98, -14.05, None, 'stair')], op=[]),
    dict(n='w_dead_front', ax='z', c=-13.975, t=0.15, a0=-1.85, a1=-0.85, lo=[(-1.85, -0.85, None, 'stair')], hi=[(-1.85, -0.85, HR, 'stair')], op=[]),
    dict(n='w_hall_re', ax='x', c=0.775, t=0.15, a0=-17.98, a1=-12.90, lo=[(-17.98, -12.9, HR, 'hall')], hi=[(-17.98, -12.9, HR, 'parents')],
         op=[(-14.10, -13.20, 0.0, DOOR_H, HR, 'hall')]),
    # bits of the room's front wall line outside the room (the room scene builds x -2.49..2.49)
    dict(n='w_roomfront_l', ax='z', c=-18.12, t=0.28, a0=-3.2, a1=-2.49, lo=[(-3.2, -2.49, None, 'out')], hi=[(-3.2, -2.49, HR, 'stair')], op=[]),
    dict(n='w_roomfront_r', ax='z', c=-18.12, t=0.28, a0=2.49, a1=3.2, lo=[(2.49, 3.2, None, 'out')], hi=[(2.49, 3.2, HR, 'parents')], op=[]),
    # the room shell as a blocker only (interior_room has the real one)
    dict(n='w_room_l', ax='x', c=-2.49, t=0.28, a0=-22.97, a1=-18.12, lo=[(-22.97, -18.12, None, 'out')], hi=[(-22.97, -18.12, None, 'out')],
         op=[(-21.80, -20.40, 0.90, 2.25, None, 'out')]),
    dict(n='w_room_r', ax='x', c=2.49, t=0.28, a0=-22.97, a1=-18.12, lo=[(-22.97, -18.12, None, 'out')], hi=[(-22.97, -18.12, None, 'out')], op=[]),
    dict(n='w_room_b', ax='z', c=-22.97, t=0.29, a0=-2.63, a1=2.63, lo=[(-2.63, 2.63, None, 'out')], hi=[(-2.63, 2.63, None, 'out')], op=[]),
    dict(n='w_room_f', ax='z', c=-18.12, t=0.28, a0=-2.49, a1=2.49, lo=[(-2.49, 2.49, None, 'out')], hi=[(-2.49, 2.49, None, 'out')],
         op=[(-0.67, 0.67, 0.0, 2.30, None, 'out')]),
]

# floors / ceilings: (room, owner, x0, x1, z0, z1)   (z0 < z1)
ROOMS = [
    ('dining', DK, -5.425, -0.85, -9.60, -5.50),
    ('storage', DK, -5.425, -0.85, -12.55, -9.75),
    ('hall', HR, -0.85, 0.85, -18.00, -5.50),     # (extends under the hall walls a little; walls cover it)
    ('guest', HR, 0.85, 5.425, -9.30, -5.50),
    ('cousin2', HR, 0.85, 5.425, -12.55, -9.45),
    ('stair', HR, -3.05, -0.85, -13.90, -12.90),
    ('parents', HR, 0.85, 3.05, -18.00, -12.90),
    ('room', None, -2.35, 2.35, -22.83, -18.26),
    ('living', None, -5.425, 5.425, -5.2, -0.2),
]
STAIR = dict(x0=-3.05, x1=-1.85, z0=-13.90, z1=-18.00, rise=YS)   # flight, rising toward -z
MUMTY = dict(x0=-3.20, x1=-1.70, z0=-18.55, z1=-15.00, top=5.70)


def lmg(room):
    return LMG.get(room, LMG.get('*', 'main'))


def _wall_pieces(w):
    """split the wall into solid pieces around the openings: [(b0,b1,y0,y1)] along the run"""
    a0, a1 = w['a0'], w['a1']
    cuts = sorted(w['op'], key=lambda o: o[0])
    pieces, x = [], a0
    for (b0, b1, yb, yt, *_r) in cuts:
        if b0 > x + 1e-6:
            pieces.append((x, b0, 0.0, YC))
        if yb > 1e-6:
            pieces.append((b0, b1, 0.0, yb))
        pieces.append((b0, b1, yt, YC))
        x = b1
    if a1 > x + 1e-6:
        pieces.append((x, a1, 0.0, YC))
    return pieces


def _owner_at(side, a):
    for (s0, s1, own, room) in side:
        if s0 - 1e-6 <= a <= s1 + 1e-6:
            return own, room
    return None, 'out'


def build_walls(owner, walls=WALLS, skip=()):
    """exported faces for `owner`, everything else as blockers"""
    out = {}
    walls = [w for w in walls if w['n'] not in skip]

    def add(key, box):
        out.setdefault(key, []).append(box)
    for w in walls:
        h = w['t'] / 2
        lo_c, hi_c = w['c'] - h, w['c'] + h
        # breakpoints: owner boundaries
        bps = sorted({p for s in (w['lo'], w['hi']) for (s0, s1, *_x) in s for p in (s0, s1)})
        for (b0, b1, y0, y1) in _wall_pieces(w):
            segs = [b0] + [p for p in bps if b0 + 1e-6 < p < b1 - 1e-6] + [b1]
            for sa, sb in zip(segs[:-1], segs[1:]):
                mid = (sa + sb) / 2
                for side, face_lo in (('lo', True), ('hi', False)):
                    own, room = _owner_at(w[side], mid)
                    if side == 'hi' and w.get('skip_hi'):
                        continue
                    if w['ax'] == 'x':
                        bx = (lo_c, hi_c, y0, y1, sa, sb, ['-x' if face_lo else '+x'])
                    else:
                        bx = (sa, sb, y0, y1, lo_c, hi_c, ['-z' if face_lo else '+z'])
                    add((own == owner, room), bx)
        # reveals (opening sides and soffits) + sills
        for (b0, b1, yb, yt, rown, rroom) in w['op']:
            if w['ax'] == 'x':
                caps = [(lo_c, hi_c, yb, yt, b0 - 0.0001, b0, ['+z']), (lo_c, hi_c, yb, yt, b1, b1 + 0.0001, ['-z']),
                        (lo_c, hi_c, yt, yt + 0.0001, b0, b1, ['-y'])]
                if yb > 0:
                    caps.append((lo_c, hi_c, yb - 0.0001, yb, b0, b1, ['+y']))
            else:
                caps = [(b0 - 0.0001, b0, yb, yt, lo_c, hi_c, ['+x']), (b1, b1 + 0.0001, yb, yt, lo_c, hi_c, ['-x']),
                        (b0, b1, yt, yt + 0.0001, lo_c, hi_c, ['-y'])]
                if yb > 0:
                    caps.append((b0, b1, yb - 0.0001, yb, lo_c, hi_c, ['+y']))
            if rown == owner == LIV:
                continue          # interior_living builds its own arch reveals (the foyer script)
            for c in caps:
                add((rown == owner, rroom), c)
        # wall ends are hidden (they butt into other walls); tops sit under the slab
    obs = []
    M = mats()
    for (mine, room), boxes in out.items():
        nm = f"{'w' if mine else 'bk'}_{room}_{len(obs)}"
        if mine:
            obs.append(faces_obj(nm, M[ROOM_MAT.get(room, 'wall')], boxes, lm=lmg(room)))
        else:
            obs.append(faces_obj(nm, _blockmat(), boxes, blocker=True))
    return obs


def build_floors(owner, skip=()):
    M = mats()
    for (room, own, x0, x1, z0, z1) in ROOMS:
        if room in skip:
            continue
        mine = own == owner
        if room == 'stair':
            # stair foot landing floor only; flight built by the stair builder
            pass
        f = faces_obj(f"floor_{room}" if mine else f"bkf_{room}", M['floor'] if mine else _blockmat(),
                      [(x0, x1, -0.0001, 0.0, z0, z1, ['+y'])], lm=lmg(room), blocker=not mine)
        if room == 'stair':
            continue
        faces_obj(f"ceil_{room}" if mine else f"bkc_{room}", M['ceil'] if mine else _blockmat(),
                  [(x0, x1, YC, YC + 0.0001, z0, z1, ['-y'])], lm=lmg(room), blocker=not mine)
    # stair foot + flight ceiling = open to the mumty: ceiling only over the foot landing
    own = ROOMS[5][1]
    faces_obj('ceil_stairfoot' if own == owner else 'bkc_stairfoot', M['ceil'] if own == owner else _blockmat(),
              [(-3.05, -0.85, YC, YC + 0.0001, -13.90, -12.90, ['-y'])], lm=lmg('stair'), blocker=own != owner)
    # slab + roof blockers (always), main-house roof
    faces_obj('bk_slab_ext', _blockmat(), [(-1.70, 3.2, YC + 0.001, YS - 0.004, -18.12, -12.9, ['-y', '+y']),
                                           (-3.2, -1.70, YC + 0.001, YS - 0.004, -15.0, -12.9, ['-y', '+y']),
                                           (-1.70, 2.63, YC + 0.001, YS - 0.004, -22.97, -18.12, ['-y', '+y']),
                                           (-2.63, -1.70, YC + 0.001, YS - 0.004, -22.97, -18.55, ['-y', '+y'])], blocker=True)
    # the stair head (mumty): walls + roof as blockers (inner faces are built by interior_hall_rooms, outer by rooftop)
    mx0, mx1, mz0, mz1, top = MUMTY['x0'], MUMTY['x1'], MUMTY['z0'], MUMTY['z1'], MUMTY['top']
    if owner != RF:
        faces_obj('bk_mumty', _blockmat(), [(mx0, mx0 + 0.15, YC, top, mz0, mz1, ['-x', '+x']), (mx1 - 0.15, mx1, YC, top, mz0, mz1, ['-x', '+x']),
                                        (mx0, mx1, YC, top, mz1 - 0.15, mz1, ['-z', '+z']),
                                        (mx0, mx1, top - 0.15, top, mz0, mz1, ['-y', '+y']),
                                        (mx0, -2.05, 5.40, top, mz0, mz0 + 0.15, ['-z', '+z']),
                                        (-2.05, mx1, YS, top, mz0, mz0 + 0.15, ['-z', '+z'])], blocker=True)
    faces_obj('bk_roof_main', _blockmat(), [(-5.75, 5.75, YC + 0.002, YC + 0.3, -12.9, 0.1, ['-y', '+y'])], blocker=True)
    faces_obj('bk_ground', _blockmat(), [(-9, 9, -0.30, -0.002, -25, 1, ['+y'])], blocker=True)


# ---------------------------------------------------------------------------------------------- lights
LIGHT_LIST = []   # (state, name, kind, data) -- written to the json


def _tag(ob, state, desc):
    ob['v8_state'] = state
    LIGHT_LIST.append({'state': state, 'name': ob.name, 'desc': desc})
    return ob


def tube(name, center, axis, facing, length=1.2, power=38, color=(1.0, 0.90, 0.78), mesh=True, owner_ok=True):
    """wall tube light: glow mesh (pw_tube) + an area light facing `facing` (unit game vector)."""
    M = mats()
    cx, cy, cz = center
    fx, fy, fz = facing
    if mesh and owner_ok:
        if axis == 'x':
            bl.box(name + '_batten', M['plastic_w'], (cx, cy, cz - fz * 0.02), (length + 0.04, 0.05, 0.04), kind='vc')
            bl.cyl(name + '_tube', M['pw_tube'], (cx, cy - 0.005, cz + fz * 0.01), 0.016, length, seg=8, rot=(0, 0, math.pi / 2))
        else:
            bl.box(name + '_batten', M['plastic_w'], (cx - fx * 0.02, cy, cz), (0.04, 0.05, length + 0.04), kind='vc')
            bl.cyl(name + '_tube', M['pw_tube'], (cx + fx * 0.01, cy - 0.005, cz), 0.016, length, seg=8, rot=(math.pi / 2, 0, 0))
    L = bl.area((cx + fx * 0.06, cy - 0.04, cz + fz * 0.06), (length, 0.08) if axis == 'x' else (0.08, length),
                (cx + fx * 2, cy - 0.9, cz + fz * 2), color=color, power=power, name=name)
    if axis == 'z':
        L.data.size, L.data.size_y = 0.08, length
    return _tag(L, 'on', f'tube light {name} at {center}, {power}W')


def bulb(name, center, power=25, color=(1.0, 0.70, 0.42), mesh=True, dead=False, holder=True):
    M = mats()
    cx, cy, cz = center
    if mesh:
        if holder:
            bl.rod(name + '_flex', M['black'], (cx, YC, cz), (cx, cy + 0.07, cz), 0.004, seg=4, kind='vc')
            bl.cyl(name + '_holder', M['plastic_w'], (cx, cy + 0.07, cz), 0.018, 0.05, seg=8, kind='vc')
        bl.sphere(name + '_glass', M['dead_bulb'] if dead else M['pw_bulb'], (cx, cy, cz), (0.03, 0.04, 0.03), seg=8, rings=6,
                  kind='vc' if dead else None)
    if dead:
        return None
    L = bl.point((cx, cy - 0.03, cz), color=color, power=power, radius=0.03, name=name)
    return _tag(L, 'on', f'bulb {name} at {center}, {power}W')


def moon(strength=0.9):
    """cold moon through the windows (both states) + dim sky"""
    s = bl.sun(direction_to=(0.55, 0.62, 0.55), color=(0.55, 0.66, 0.92), strength=strength, angle=0.06, name='moon')
    return _tag(s, 'both', f'moon sun strength {strength}')


def house_lights(owner):
    """every ON light of the house (meshes only in the owning scene)"""
    o = owner
    # hallway
    bulb('hall_bulb_1', (0, 2.62, -7.00), 30, mesh=o == HR)
    bulb('hall_bulb_2', (0, 2.62, -11.20), 30, mesh=o == HR)
    bulb('hall_bulb_3', (0, 2.62, -15.80), dead=True, mesh=o == HR)          # fused: the dark section
    bulb('stair_bulb', (-1.95, 2.62, -13.40), 14, mesh=o == HR)
    # dining + kitchen + storage
    tube('tube_dining', (-3.1, 2.45, -5.52), 'x', (0, 0, -1), power=120, owner_ok=o == DK)
    tube('tube_kitchen', (-2.0, 2.45, -9.585), 'x', (0, 0, 1), length=0.6, power=60, owner_ok=o == DK)
    bulb('bulb_stove', (-3.7, 2.3, -9.25), 15, mesh=o == DK)
    bulb('bulb_storage', (-3.0, 2.55, -11.10), 14, mesh=o == DK)
    # bedrooms
    tube('tube_guest', (0.865, 2.40, -7.2), 'z', (1, 0, 0), power=110, owner_ok=o == HR)
    tube('tube_cousin2', (3.3, 2.40, -9.465), 'x', (0, 0, -1), power=100, owner_ok=o == HR)
    bulb('desk_lamp_cousin2', (1.25, 1.12, -9.75), 8, mesh=False)
    tube('tube_parents', (0.865, 2.40, -15.9), 'z', (1, 0, 0), power=90, owner_ok=o == HR)
    # living (meshes built by interior_living)
    tube('tube_living_l', (-5.40, 2.40, -2.55), 'z', (1, 0, 0), power=130, owner_ok=o == LIV)
    tube('tube_living_r', (5.40, 2.40, -2.95), 'z', (-1, 0, 0), power=130, owner_ok=o == LIV)
    # moonlit sky outside every window (both states): soft cold fills facing in
    for nm, c, to in (('win_fill_kitchen', (-5.95, 1.6, -8.30), (-4, 1.0, -8.3)), ('win_fill_guest', (5.95, 1.6, -8.10), (4, 1.0, -8.1)),
                      ('win_fill_cousin2', (5.95, 1.6, -10.40), (4, 1.0, -10.4)), ('win_fill_parents', (3.45, 1.6, -15.90), (1.5, 1.0, -15.9)),
                      ('win_fill_room', (-2.95, 1.6, -21.25), (-1, 1.0, -21.25)),
                      ('win_fill_living_l', (-3.22, 1.6, 0.45), (-3.22, 1.0, -2)), ('win_fill_living_r', (3.22, 1.6, 0.45), (3.22, 1.0, -2))):
        a = bl.area(c, (1.0, 1.1), to, color=(0.45, 0.58, 0.92), power=30, name=nm)
        _tag(a, 'both', f'moonlit window fill {nm}')
    moon()


def set_state(state):
    """'on' | 'off': toggle lights + mains glows for bake / preview"""
    for ob in bpy.data.objects:
        st = ob.get('v8_state')
        if st in ('on', 'off'):
            ob.hide_render = st != state
    for m in power_glows():
        p = m.node_tree.nodes['Principled BSDF']
        if 'on_strength' not in m:
            m['on_strength'] = p.inputs['Emission Strength'].default_value
        p.inputs['Emission Strength'].default_value = m['on_strength'] if state == 'on' else 0.0
    w = bpy.context.scene.world
    if w:
        bg = w.node_tree.nodes['Background']
        bg.inputs[1].default_value = 1.0


# ---------------------------------------------------------------------------------------------- pieces
def door(name, hinge, along, width, height=DOOR_H, thick=0.04, wall_t=0.15, owner_ok=True, casing=True, mat=None):
    """flush panelled door leaf (dyn=name, pivot = hinge on the wall centre line, y=0) filling the opening.
    along = direction from the hinge to the latch edge ('+z','-z','+x','-x'). Flat casings on both wall faces."""
    if not owner_ok:
        return []
    M = mats()
    mat = mat or M['door']
    hx, hy, hz = hinge
    d = {'+z': (0, 1), '-z': (0, -1), '+x': (1, 0), '-x': (-1, 0)}[along]
    cx, cz = hx + d[0] * width / 2, hz + d[1] * width / 2
    lg = LMG.get('door', 'main')
    kw = dict(dyn=name, pivot=(hx, hy, hz), lm=lg)
    parts = []
    W = width - 0.012
    if d[0]:
        parts.append(bl.box(name + '_leaf', mat, (cx, hy + height / 2, hz), (W, height - 0.012, thick), bevel=0.005, **kw))
    else:
        parts.append(bl.box(name + '_leaf', mat, (hx, hy + height / 2, cz), (thick, height - 0.012, W), bevel=0.005, **kw))
    for s in (-1, 1):
        off = s * (thick / 2 + 0.005)
        for (yy, hh) in ((0.50, 0.62), (1.40, 0.92)):
            if d[0]:
                parts.append(bl.box(f'{name}_pan{s}{yy}', mat, (cx, hy + yy, hz + off), (width - 0.26, hh, 0.012), **kw))
            else:
                parts.append(bl.box(f'{name}_pan{s}{yy}', mat, (hx + off, hy + yy, cz), (0.012, hh, width - 0.26), **kw))
        lx, lz = hx + d[0] * (width - 0.10), hz + d[1] * (width - 0.10)
        if d[0]:
            parts.append(bl.box(f'{name}_handle{s}', M['brass'], (lx, hy + 1.0, hz + s * (thick / 2 + 0.03)), (0.11, 0.022, 0.022), **dict(kw, kind='vc')))
        else:
            parts.append(bl.box(f'{name}_handle{s}', M['brass'], (hx + s * (thick / 2 + 0.03), hy + 1.0, lz), (0.022, 0.022, 0.11), **dict(kw, kind='vc')))
    for p in parts:
        p.visible_shadow = False
        p.visible_diffuse = False
    if casing:
        cw, ct = 0.07, 0.018
        for s in (-1, 1):
            o = s * (wall_t / 2 + ct / 2)
            for e in (0, width):
                ex, ez = hx + d[0] * (e + (-cw / 2 if e == 0 else cw / 2)), hz + d[1] * (e + (-cw / 2 if e == 0 else cw / 2))
                if d[0]:
                    bl.box(f'{name}_cas{s}{e}', M['wood'], (ex, hy + (height + cw) / 2, hz + o), (cw, height + cw, ct), lm=lg)
                else:
                    bl.box(f'{name}_cas{s}{e}', M['wood'], (hx + o, hy + (height + cw) / 2, ez), (ct, height + cw, cw), lm=lg)
            if d[0]:
                bl.box(f'{name}_cashead{s}', M['wood'], (cx, hy + height + cw / 2, hz + o), (width + 2 * cw, cw, ct), lm=lg)
            else:
                bl.box(f'{name}_cashead{s}', M['wood'], (hx + o, hy + height + cw / 2, cz), (ct, cw, width + 2 * cw), lm=lg)
    return parts


def window(name, ax, c, a_c, width, y0, y1, inward, glass_mat, lm, latch=True):
    """window in a wall: ax 'x' (wall plane x=c, run along z, centre a_c) ; inward = +1/-1 room side.
    Wooden frame + 2 casements + iron bars + glass (glow, shadow-less so the moon gets in) + latch node."""
    M = mats()
    h = y1 - y0
    ym = (y0 + y1) / 2
    fz = c + inward * 0.02     # frame plane, a little inside the reveal

    def B(nm, mat, ctr_along, ctr_y, along_sz, y_sz, depth, off=0.0, **kw):
        if ax == 'x':
            return bl.box(nm, mat, (fz + inward * off, ctr_y, ctr_along), (depth, y_sz, along_sz), lm=lm, **kw)
        return bl.box(nm, mat, (ctr_along, ctr_y, fz + inward * off), (along_sz, y_sz, depth), lm=lm, **kw)
    fw = 0.06
    B(name + '_fl', M['wood'], a_c - width / 2 + fw / 2, ym, fw, h, 0.08)
    B(name + '_fr', M['wood'], a_c + width / 2 - fw / 2, ym, fw, h, 0.08)
    B(name + '_ft', M['wood'], a_c, y1 - fw / 2, width, fw, 0.08)
    B(name + '_fb', M['wood'], a_c, y0 + fw / 2, width, fw, 0.10)
    B(name + '_fm', M['wood'], a_c, ym, 0.05, h - 2 * fw, 0.07)
    for k in (-1, 1):
        B(f'{name}_rail{k}', M['wood'], a_c + k * width / 4, ym, 0.03, h - 2 * fw, 0.035, off=0.02, kind='vc')
        B(f'{name}_mid{k}', M['wood'], a_c + k * width / 4, ym + 0.05, width / 2 - 0.1, 0.03, 0.035, off=0.02, kind='vc')
    # iron bars outside the glass
    n = max(3, int(width / 0.13))
    for i in range(n):
        a = a_c - width / 2 + (i + 0.5) * width / n
        if ax == 'x':
            bl.rod(f'{name}_bar{i}', M['black'], (c - inward * 0.06, y0 + 0.03, a), (c - inward * 0.06, y1 - 0.03, a), 0.007, seg=5, kind='vc', lm=lm)
        else:
            bl.rod(f'{name}_bar{i}', M['black'], (a, y0 + 0.03, c - inward * 0.06), (a, y1 - 0.03, c - inward * 0.06), 0.007, seg=5, kind='vc', lm=lm)
    # glass
    if ax == 'x':
        g = bl.box(name + '_glass', glass_mat, (c - inward * 0.005, ym, a_c), (0.004, h - 0.08, width - 0.08), lm=lm)
    else:
        g = bl.box(name + '_glass', glass_mat, (a_c, ym, c - inward * 0.005), (width - 0.08, h - 0.08, 0.004), lm=lm)
    g.visible_shadow = False
    g.visible_diffuse = False
    g['dyn'] = name            # the glass is its own node (lightning flash / reflections)
    if latch:
        lx = (fz + inward * 0.05) if ax == 'x' else a_c
        lz = a_c if ax == 'x' else (fz + inward * 0.05)
        sz = (0.02, 0.02, 0.12) if ax == 'x' else (0.12, 0.02, 0.02)
        bl.box(name + '_latch', M['brass'], (lx, ym + 0.05, lz), sz, kind='vc', dyn=name + '_latch', pivot=(lx, ym + 0.05, lz))
    # sill
    B(name + '_sill', M['wood'], a_c, y0 - 0.02, width + 0.12, 0.04, 0.16, off=0.06)
    return g


def switchboard(name, center, facing, owner_ok=True, n=4):
    """square modular switch board with n rocker switches + a red pilot LED (pw_led)"""
    if not owner_ok:
        return
    M = mats()
    cx, cy, cz = center
    fx, _, fz = facing
    if abs(fx) > 0:
        bl.box(name, M['plastic_w'], (cx + fx * 0.012, cy, cz), (0.024, 0.20, 0.14), kind='vc', dyn=name, pivot=(cx, cy, cz))
        for i in range(n):
            bl.box(f'{name}_sw{i}', M['plastic_w'], (cx + fx * 0.028, cy + 0.04, cz - 0.045 + i * 0.03), (0.01, 0.04, 0.02), kind='vc')
        bl.box(name + '_led', M['pw_led'], (cx + fx * 0.026, cy - 0.05, cz + 0.04), (0.006, 0.008, 0.008))
    else:
        bl.box(name, M['plastic_w'], (cx, cy, cz + fz * 0.012), (0.14, 0.20, 0.024), kind='vc', dyn=name, pivot=(cx, cy, cz))
        for i in range(n):
            bl.box(f'{name}_sw{i}', M['plastic_w'], (cx - 0.045 + i * 0.03, cy + 0.04, cz + fz * 0.028), (0.02, 0.04, 0.01), kind='vc')
        bl.box(name + '_led', M['pw_led'], (cx + 0.04, cy - 0.05, cz + fz * 0.026), (0.008, 0.008, 0.006))


def skirting(owner, walls=WALLS, h=0.09, t=0.012):
    """painted cement skirting strip along every owned wall face (except across openings)"""
    M = mats()
    boxes = {}
    for w in walls:
        hh = w['t'] / 2
        for side, sgn in (('lo', -1), ('hi', 1)):
            if side == 'hi' and w.get('skip_hi'):
                continue
            face = w['c'] + sgn * hh
            for (s0, s1, own, room) in w[side]:
                if own != owner:
                    continue
                # subtract floor-level openings
                spans = [(s0, s1)]
                for (b0, b1, yb, *_r) in w['op']:
                    if yb > 0.01:
                        continue
                    ns = []
                    for (p, q) in spans:
                        if b1 <= p or b0 >= q:
                            ns.append((p, q))
                        else:
                            if b0 > p:
                                ns.append((p, b0))
                            if b1 < q:
                                ns.append((b1, q))
                    spans = ns
                for (p, q) in spans:
                    if q - p < 0.02:
                        continue
                    if w['ax'] == 'x':
                        bx = (face + sgn * t if sgn < 0 else face, face if sgn < 0 else face + t, 0, h, p, q, ['-x' if sgn < 0 else '+x', '+y'])
                        if sgn < 0:
                            bx = (face - t, face, 0, h, p, q, ['-x', '+y'])
                    else:
                        bx = (p, q, 0, h, face - t, face, ['-z', '+y']) if sgn < 0 else (p, q, 0, h, face, face + t, ['+z', '+y'])
                    boxes.setdefault(room, []).append(bx)
    for room, bxs in boxes.items():
        faces_obj(f'skirt_{room}', M['floor'], bxs, lm=lmg(room))


# ---------------------------------------------------------------------------------------------- furniture
def cot(name, cx, cz, w=0.90, L=1.95, h=0.50, along='z', mattress=True, clear=0.38, pillow=('blue', 'pinstripe')):
    """wooden single cot: 4 legs, side rails at `clear` above the floor (hide underneath), plank deck, mattress, pillow
    (pillow = (palette, style) of its cotton case, see v8props.pillow)"""
    import v8props as P
    M = mats()
    lw, lz = (w, L) if along == 'z' else (L, w)
    obs = []
    for sx in (-1, 1):
        for sz in (-1, 1):
            obs.append(bl.box(f'{name}_leg{sx}{sz}', M['wood_vc'], (cx + sx * (lw / 2 - 0.03), (h - 0.08) / 2, cz + sz * (lz / 2 - 0.03)),
                              (0.055, h - 0.08, 0.055), kind='vc', bevel=0.006))
    ry = clear + 0.04
    obs.append(bl.box(name + '_frame', M['wood'], (cx, ry, cz), (lw, 0.08, lz), bevel=0.01, lm=lmg('bed')))
    if along == 'z':
        obs.append(bl.box(name + '_head', M['wood'], (cx, h + 0.25, cz + lz / 2 - 0.03), (lw, 0.40, 0.05), bevel=0.01, lm=lmg('bed')))
    else:
        obs.append(bl.box(name + '_head', M['wood'], (cx + lw / 2 - 0.03, h + 0.25, cz), (0.05, 0.40, lz), bevel=0.01, lm=lmg('bed')))
    if mattress:
        mt = bl.box(name + '_mattress', M['mattress'], (cx, ry + 0.04 + 0.07, cz), (lw - 0.04, 0.14, lz - 0.06), bevel=0.04, kind='vc')
        obs.append(mt)
        po = (cx, ry + 0.175, cz + (lz / 2 - 0.25)) if along == 'z' else (cx + lw / 2 - 0.25, ry + 0.175, cz)
        pw = min(0.62, (lw if along == 'z' else lz) - 0.30)
        obs += P.pillow(name + '_pillow', po, L=pw, W=0.36, T=0.13, yaw=0.0 if along == 'z' else math.pi / 2,
                        tilt=(0.0, 0.03), pal=pillow[0], style=pillow[1], seed=len(name))
    return obs


def table(name, cx, cz, w, d, h=0.76, mat=None, top_t=0.035, lm=None):
    M = mats()
    mat = mat or M['wood']
    bl.box(name + '_top', mat, (cx, h - top_t / 2, cz), (w, top_t, d), bevel=0.008, lm=lm or 'main')
    for sx in (-1, 1):
        for sz in (-1, 1):
            bl.box(f'{name}_leg{sx}{sz}', M['wood_vc'], (cx + sx * (w / 2 - 0.05), (h - top_t) / 2, cz + sz * (d / 2 - 0.05)), (0.05, h - top_t, 0.05), kind='vc')
    bl.box(name + '_apron', M['wood_vc'], (cx, h - top_t - 0.05, cz), (w - 0.1, 0.08, d - 0.1), kind='vc')


def chair(name, cx, cz, yaw, mat=None):
    """simple wooden dining chair; yaw = direction the sitter faces (radians, 0 = -z)"""
    M = mats()
    mat = mat or M['wood_vc']
    s = 0.42
    c, sn = math.cos(yaw), math.sin(yaw)

    def P(lx, lz):  # local (x right, z forward=-facing) -> world
        return (cx + lx * c + lz * sn, cz - lx * sn + lz * c)
    for lx in (-1, 1):
        for lz in (-1, 1):
            x, z = P(lx * (s / 2 - 0.03), lz * (s / 2 - 0.03))
            hh = 0.45 if lz < 0 else 0.92
            bl.box(f'{name}_leg{lx}{lz}', mat, (x, hh / 2, z), (0.035, hh, 0.035), kind='vc')
    bl.box(name + '_seat', mat, (cx, 0.46, cz), (s, 0.03, s), rot=(0, yaw, 0), kind='vc', bevel=0.005)
    x, z = P(0, s / 2 - 0.03)
    bl.box(name + '_back', mat, (x, 0.78, z), (s - 0.04, 0.16, 0.025), rot=(0, yaw, 0), kind='vc', bevel=0.005)
    x, z = P(0, s / 2 - 0.03)
    bl.box(name + '_back2', mat, (x, 0.60, z), (s - 0.04, 0.04, 0.02), rot=(0, yaw, 0), kind='vc')


def shelf_rack(name, cx, cz, w, d, h, n=4, mat=None, along='x', lm=None):
    """open steel/wood shelf rack: 4 posts + n shelves"""
    M = mats()
    mat = mat or M['metal']
    lw, ld = (w, d) if along == 'x' else (d, w)
    for sx in (-1, 1):
        for sz in (-1, 1):
            bl.box(f'{name}_post{sx}{sz}', mat, (cx + sx * (lw / 2 - 0.015), h / 2, cz + sz * (ld / 2 - 0.015)), (0.03, h, 0.03), kind='vc')
    ys = [0.08 + i * (h - 0.12) / (n - 1) for i in range(n)]
    for i, y in enumerate(ys):
        bl.box(f'{name}_sh{i}', mat, (cx, y, cz), (lw, 0.02, ld), kind='vc')
    return ys


def dabba(name, x, y, z, r=0.06, h=0.12, mat=None, seg=10):
    M = mats()
    mat = mat or M['steel']
    bl.cyl(name, mat, (x, y + h / 2, z), r, h, seg=seg, kind='vc')
    bl.cyl(name + '_lid', mat, (x, y + h + 0.008, z), r + 0.004, 0.016, seg=seg, kind='vc')


def plate(name, x, y, z, r=0.14, mat=None, **kw):
    """steel thali (smooth, rolled rim, fake-reflection bands: v8props)"""
    import v8props as P
    return P.thali(name, (x, y, z), r=r, seg=28, **kw)


def glass_tumbler(name, x, y, z, mat=None, **kw):
    """Indian steel tumbler (v8props)"""
    import v8props as P
    return P.tumbler(name, (x, y, z), seg=24, **kw)


def spoon(name, x, y, z, yaw=0.0, **kw):
    M = mats()
    c, s = math.cos(yaw), math.sin(yaw)
    a = (x - 0.08 * s, y + 0.004, z - 0.08 * c)
    b = (x + 0.06 * s, y + 0.004, z + 0.06 * c)
    o = [bl.rod(name, M['steel'], a, b, 0.004, seg=4, kind='vc', **kw)]
    o.append(bl.sphere(name + '_bowl', M['steel'], (x + 0.085 * s, y + 0.006, z + 0.085 * c), (0.02, 0.006, 0.028), seg=6, rings=3,
                       rot=(0, yaw, 0), kind='vc', **kw))
    return o


def carton(name, x, y, z, s, rot=0.0, mat=None, **kw):
    M = mats()
    ob = bl.box(name, mat or M['card'], (x, y + s[1] / 2, z), s, rot=(0, rot, 0), kind='vc', bevel=0.004, **kw)
    return ob


def poster(name, x, y, z, w, h, facing, img_mat):
    fx, _, fz = facing
    if abs(fx) > 0:
        pts = [(x, y - h / 2, z + w / 2 * fx), (x, y - h / 2, z - w / 2 * fx), (x, y + h / 2, z - w / 2 * fx), (x, y + h / 2, z + w / 2 * fx)]
    else:
        pts = [(x - w / 2 * fz, y - h / 2, z), (x + w / 2 * fz, y - h / 2, z), (x + w / 2 * fz, y + h / 2, z), (x - w / 2 * fz, y + h / 2, z)]
    ob = bl.mesh(name, img_mat, pts, [(0, 1, 2, 3)], uv=False, lm=lmg('*'))
    me = ob.data
    if 'UVMap' not in me.uv_layers:
        me.uv_layers.new(name='UVMap')
    uv = me.uv_layers['UVMap'].data
    for li, lp in enumerate(me.loops):
        uv[li].uv = [(0, 0), (1, 0), (1, 1), (0, 1)][lp.vertex_index]
    return ob


def image_quad(name, mat, pts, lm='main', **kw):
    """quad through 4 game points bl, br, tr, tl (seen from the front) with the full image mapped"""
    ob = bl.mesh(name, mat, pts, [(0, 1, 2, 3)], uv=False, lm=lm, **kw)
    me = ob.data
    if 'UVMap' not in me.uv_layers:
        me.uv_layers.new(name='UVMap')
    uv = me.uv_layers['UVMap'].data
    for li, lp in enumerate(me.loops):
        uv[li].uv = [(0, 0), (1, 0), (1, 1), (0, 1)][lp.vertex_index]
    return ob


# ---------------------------------------------------------------------------------------------- two-state bake
def _encode_srgb(x):
    x = np.clip(x, 0, 1)
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * np.power(x, 1 / 2.4) - 0.055)


def _smooth_props_vc(o, arr):
    """v8props faces (face attribute 'v8p' = 1) are dense grids: a corner-domain vertex-colour bake at 32 spp gives every
    corner its own noisy sample (blotchy triangles). Average the corners per vertex, then two light Laplacian passes
    over the prop's edges. arr = (n_loops, 4) colours, modified in place. Other vc geometry is left untouched."""
    me = o.data
    if 'v8p' not in me.attributes:
        return
    npoly, nloop = len(me.polygons), len(me.loops)
    flag = np.zeros(npoly, np.int32)
    me.attributes['v8p'].data.foreach_get('value', flag)
    if not flag.any():
        return
    tot = np.zeros(npoly, np.int32)
    me.polygons.foreach_get('loop_total', tot)
    lv = np.zeros(nloop, np.int32)
    me.loops.foreach_get('vertex_index', lv)
    mask = np.repeat(flag, tot) > 0
    nv = len(me.vertices)
    acc = np.zeros((nv, 3)); cnt = np.zeros(nv)
    np.add.at(acc, lv[mask], arr[mask, :3]); np.add.at(cnt, lv[mask], 1)
    used = cnt > 0
    col = np.zeros((nv, 3)); col[used] = acc[used] / cnt[used, None]
    ev = np.zeros(len(me.edges) * 2, np.int32)
    me.edges.foreach_get('vertices', ev)
    ev = ev.reshape(-1, 2)
    ev = ev[used[ev[:, 0]] & used[ev[:, 1]]]
    for _ in range(2):
        s = np.zeros((nv, 3)); c = np.zeros(nv)
        np.add.at(s, ev[:, 0], col[ev[:, 1]]); np.add.at(c, ev[:, 0], 1)
        np.add.at(s, ev[:, 1], col[ev[:, 0]]); np.add.at(c, ev[:, 1], 1)
        k = used & (c > 0)
        col[k] = .5 * col[k] + .5 * s[k] / c[k, None]
    arr[mask, :3] = col[lv[mask]]


def bake_two(scene_name, lm_size, samples=128, denoise=2, margin=0.004, extra=None, previews=None):
    """Bake every lm group TWICE on the same UV1 (power on / power off) and vertex colours into COLOR_0 (on) /
    COLOR_1 (off); export HD + LIGHT glbs and the manifest. Objects with ob['blocker'] only occlude."""
    from PIL import Image
    import glbtool
    sc = bpy.context.scene
    sc.cycles.samples = min(samples, 16) if bl.QUICK else samples
    os.makedirs(bl.GAME_DIR, exist_ok=True)
    meshes = [o for o in sc.objects if o.type == 'MESH']
    for o in meshes:
        if o.modifiers:
            bl.apply_mods(o)
    blockers = [o for o in meshes if o.get('blocker')]
    for o in blockers:
        o['kind'] = 'blocker'
    # one node per dyn name (the game takes the first node per name): join the parts, lightmapped part first;
    # dyn nodes built at the world origin get a bottom-centre pivot
    dyns = {}
    for o in meshes:
        if o.get('dyn') and not o.get('blocker'):
            dyns.setdefault(o['dyn'], []).append(o)
    for dn, objs in dyns.items():
        if all(o.location.length < 1e-6 and o.rotation_euler[0] == 0 and o.rotation_euler[2] == 0 for o in objs):
            pts = [o.matrix_world @ v.co for o in objs for v in o.data.vertices]
            if pts:
                c = Vector(((min(p.x for p in pts) + max(p.x for p in pts)) / 2, (min(p.y for p in pts) + max(p.y for p in pts)) / 2,
                            min(p.z for p in pts)))
                for o in objs:
                    o.data.transform(Matrix.Translation(-(c - o.location)))
                    o.location = c
        if len(objs) > 1:
            objs.sort(key=lambda o: 0 if o.get('kind') == 'lm' else 1)
            vis = objs[0].visible_shadow, objs[0].visible_diffuse
            j = bl.join(objs, dn)
            j['dyn'] = dn
            j.visible_shadow, j.visible_diffuse = vis
    meshes = [o for o in sc.objects if o.type == 'MESH']
    # join static geometry per (kind, group, hd_only)
    buckets = {}
    for o in meshes:
        if o.get('dyn') or o.get('blocker'):
            continue
        buckets.setdefault((o['kind'], o.get('lm', 'main'), bool(o.get('hd_only'))), []).append(o)
    for (kind, grp, hdo), objs in buckets.items():
        j = bl.join(objs, f'{kind}_{grp}' + ('_hdonly' if hdo else ''))
        if hdo:
            j['hd_only'] = True
    meshes = [o for o in sc.objects if o.type == 'MESH' and not o.get('blocker')]
    sc.render.bake.use_pass_direct = True
    sc.render.bake.use_pass_indirect = True
    sc.render.bake.use_pass_color = False
    sc.render.bake.margin = 6
    sc.cycles.bake_type = 'DIFFUSE'
    groups = {}
    for o in meshes:
        if o['kind'] == 'lm':
            groups.setdefault(o.get('lm', 'main'), []).append(o)
    for grp, objs in groups.items():
        bl._lightmap_uv(objs, margin)
    vcs = [o for o in meshes if o['kind'] == 'vc']
    for o in vcs:
        me = o.data
        for nm in ('Col', 'Col_off'):
            if nm not in me.color_attributes:
                me.color_attributes.new(nm, 'FLOAT_COLOR', 'CORNER')
    man = {'scene': scene_name, 'lm_scale': bl.LM_SCALE, 'vc_scale': bl.VC_SCALE, 'lm_scale_off': LM_SCALE_OFF,
           'vc_scale_off': VC_SCALE_OFF, 'lightmaps': {}, 'lightmaps_hd': {},
           'lightmaps_on': {}, 'lightmaps_on_hd': {}, 'lightmaps_off': {}, 'lightmaps_off_hd': {},
           'vertex_colors': {'COLOR_0': 'on', 'COLOR_1': 'off'}}
    vc_store = {}
    # REUSE_LM=1: only the vertex-lit props changed (lightmapped geometry and its UV1 pack are identical to the shipped
    # bake - compare the new TEXCOORD_1 with the shipped glb): keep the shipped (already toned) lightmaps, bake vertex colours only
    reuse = os.environ.get('REUSE_LM') == '1'
    if reuse:
        old = json.load(open(os.path.join(bl.GAME_DIR, f'{scene_name}.json')))
        for k in ('lightmaps_on', 'lightmaps_on_hd', 'lightmaps_off', 'lightmaps_off_hd'):
            man[k] = dict(old[k])
        print(f'[bake] {scene_name}: REUSE_LM - keeping the shipped lightmaps', flush=True)
    for state in ('on', 'off'):
        set_state(state)
        scale = bl.LM_SCALE if state == 'on' else LM_SCALE_OFF
        for grp, objs in ({} if reuse else groups).items():
            size = lm_size if not isinstance(lm_size, dict) else lm_size.get(grp, 1024)
            if bl.QUICK:
                size = min(size, 512)
            img = bpy.data.images.new(f'lm_{grp}_{state}', size, size, float_buffer=True, alpha=True)
            img.generated_color = (0, 0, 0, 0)
            for o in objs:
                o.data.uv_layers.active = o.data.uv_layers['Lightmap']
                for m in o.data.materials:
                    nt = m.node_tree
                    n = nt.nodes.get('BakeTarget') or nt.nodes.new('ShaderNodeTexImage')
                    n.name = 'BakeTarget'
                    n.image = img
                    nt.nodes.active = n
            bl._select(objs)
            print(f'[bake] {scene_name} {state} lightmap {grp}: {len(objs)} objects, {size}px, {sc.cycles.samples} spp', flush=True)
            bpy.ops.object.bake(type='DIFFUSE', target='IMAGE_TEXTURES', use_clear=True, margin=6)
            px = np.array(img.pixels[:], np.float32).reshape(size, size, 4)
            valid = px[..., 3] > 0.5
            rgb = bl._dilate_blur(px[..., :3], valid, 12)
            import oidn
            dn = oidn.denoise(rgb, hdr=True)
            if dn is not None:
                rgb = np.where(valid[..., None], dn, rgb)
                rgb = bl._denoise(rgb, valid, 1)
            else:
                rgb = bl._denoise(rgb, valid, denoise)
            rgb = bl._dilate_blur(np.where(valid[..., None], rgb, 0), valid, 8)
            enc = _encode_srgb(rgb / scale)[::-1]
            full = Image.fromarray((enc * 255 + .5).astype(np.uint8))
            fn_hd, fn = f'{scene_name}_lm_{grp}_{state}_hd.webp', f'{scene_name}_lm_{grp}_{state}.webp'
            full.save(os.path.join(bl.GAME_DIR, fn_hd), quality=93, method=6)
            lite = full if size <= bl.LIGHT_LM else full.resize((bl.LIGHT_LM, bl.LIGHT_LM), Image.LANCZOS)
            lite.save(os.path.join(bl.GAME_DIR, fn), quality=92, method=6)
            man[f'lightmaps_{state}'][grp] = fn
            man[f'lightmaps_{state}_hd'][grp] = fn_hd
            for o in objs:
                for m in o.data.materials:
                    nt = m.node_tree
                    if 'BakeTarget' in nt.nodes:
                        nt.nodes.remove(nt.nodes['BakeTarget'])
            bpy.data.images.remove(img)
        if vcs:
            nm = 'Col' if state == 'on' else 'Col_off'
            for o in vcs:
                o.data.color_attributes.active_color = o.data.color_attributes[nm]
            bl._select(vcs)
            print(f'[bake] {scene_name} {state} vertex colours: {len(vcs)} objects', flush=True)
            bpy.ops.object.bake(type='DIFFUSE', target='VERTEX_COLORS', use_clear=True)
            vs = bl.VC_SCALE if state == 'on' else VC_SCALE_OFF
            for o in vcs:
                ca = o.data.color_attributes[nm]
                arr = np.empty(len(ca.data) * 4, np.float32)
                ca.data.foreach_get('color', arr)
                arr = arr.reshape(-1, 4)
                arr[:, :3] = np.clip(arr[:, :3] / vs, 0, 1)
                arr[:, 3] = 1
                _smooth_props_vc(o, arr)
                ca.data.foreach_set('color', arr.ravel())
    set_state('on')
    man['lightmaps'] = dict(man['lightmaps_on'])
    man['lightmaps_hd'] = dict(man['lightmaps_on_hd'])
    for o in meshes:
        if o['kind'] == 'lm':
            o.data.uv_layers.active = o.data.uv_layers['UVMap']
            o['lightmap'] = o.get('lm', 'main')
    for o in vcs:
        me = o.data
        if 'v8p' in me.attributes:                  # bake-only marker (see _smooth_props_vc), not exported
            me.attributes.remove(me.attributes['v8p'])
        # COLOR_0 must be the ON set: keep 'Col' first in the list and active
        me.color_attributes.active_color = me.color_attributes['Col']
        try:
            me.color_attributes.render_color_index = list(me.color_attributes).index(me.color_attributes['Col'])
        except Exception:
            pass
    # delete blockers before export
    for o in [o for o in sc.objects if o.get('blocker')]:
        bpy.data.objects.remove(o, do_unlink=True)
    meshes = [o for o in sc.objects if o.type == 'MESH']
    bl._select(meshes)
    path_hd = os.path.join(bl.GAME_DIR, f'{scene_name}_hd.glb')
    path = os.path.join(bl.GAME_DIR, f'{scene_name}.glb')
    bpy.ops.export_scene.gltf(filepath=path_hd, export_format='GLB', use_selection=True, export_extras=True,
                              export_normals=True, export_tangents=True, export_apply=True, export_texcoords=True,
                              export_materials='EXPORT', export_image_format='JPEG', export_yup=True, export_cameras=False,
                              export_lights=False, export_vertex_color='ACTIVE', export_all_vertex_colors=True)
    keep = [o.name for o in meshes if o.get('hd_only') and o['kind'] == 'lm']
    glbtool.lighten(path_hd, path, bl.LIGHT_TEX, keep)
    man['hd'] = f'{scene_name}_hd.glb'
    man['lights'] = LIGHT_LIST
    nodes = {}
    for o in meshes:
        if o.get('dyn'):
            nodes.setdefault(o['dyn'], [round(o.location.x, 3), round(o.location.z, 3), round(-o.location.y, 3)])
    man['nodes'] = nodes
    if extra:
        man.update(extra)
    tris = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in meshes)
    tris_l = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in meshes if not o.get('hd_only') or o.name in keep)
    man['tris'] = {'hd': tris, 'light': tris_l}
    with open(os.path.join(bl.GAME_DIR, f'{scene_name}.json'), 'w') as f:
        json.dump(man, f, indent=1)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(bl.WORK, f'{scene_name}.blend'))
    import v8_optimize                      # fold vc material colours into the vertex colours + merge (draw calls)
    man['draw_calls'] = v8_optimize.run_all(scene_name)
    import v8_tone                          # ON exposure matched to the approved foyer (+ highlight knee)
    v8_tone.tone(scene_name, lightmaps=not reuse)
    print(f'[export] {path} ({os.path.getsize(path) // 1024} KB) + HD {os.path.getsize(path_hd) // 1024} KB, tris HD {tris} LIGHT {tris_l}', flush=True)
    return man


def previews(scene_tag, shots, states=('on', 'off'), spp=None):
    """shots: [(name, eye, look, lens, res)] -> blender/out/previews/v8_<scene_tag>_<name>_<state>.png"""
    out = os.path.join(bl.WORK, 'previews')
    os.makedirs(out, exist_ok=True)
    only = os.environ.get('ONLY')
    sc = bpy.context.scene
    if os.environ.get('NOPREVIEW') == '1':
        return
    for st in states:
        set_state(st)
        # previews: exposure lifted for the OFF state so the moonlit room reads (the game is darker still)
        sc.view_settings.exposure = 0.0 if st == 'on' else 2.0
        for (n, eye, look, lens, res) in shots:
            if only and n not in only.split(','):
                continue
            bl.preview(os.path.join(out, f'v8_{scene_tag}_{n}_{st}.png'), eye, look, lens=lens, res=res,
                       samples=spp or int(os.environ.get('PREVIEW_SPP', '0')) or None)
    sc.view_settings.exposure = 0.0
    set_state('on')


def hide_blockers_for_camera():
    """blockers stay in the bake but must not show in the preview renders as walls... they ARE walls, keep them;
    only make the blocker material look like plaster (they stand in for the other scenes' walls)."""
    pass
