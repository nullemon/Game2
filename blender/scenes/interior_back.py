import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..')); import bl
"""interior_back: the hall corridor (z -5.38 .. -7.62) and the back room (z -7.62 .. -12.49).

Moving parts (contract with the game):
  door_room   back-room door, pivot (-.671,.09,-7.62), closed at rest, opens by +Y rotation
  sheet       dust sheet over the mirror, pivot (0,0,-11.45)
  apparition  unlit painted plane in the mirror glass, pivot (0,0,-11.456) (hidden in game until the reveal)
"""
import math
import numpy as np
import bmesh
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import interior_back_art as ART

LM = 'back'
sc = bl.reset(threads=2)
bl.world(color=(0.0, 0.0, 0.0), strength=0.0)
art = ART.save_all(bl.TEX_DIR)

# ------------------------------------------------------------------ materials
# HD: 12 photo-scanned PBR sets (floor, corridor wall x2, room wall x2, structural teak, carved teak,
# dust-sheet cotton, rug, brick, tin, saree); small hardware / props stay flat colours.
import hd_tex as HT
import hd_kit as K
import textures as TX
M = bl.material
COR_LO, COR_UP = HT.corridor_walls()
ROOM_LO, ROOM_UP = HT.room_walls()
floor = K.hdmat('floor_tiles', HT.athangudi(variant='back'), meters=.92)
pl_cor = K.hdmat('plaster_corridor', COR_UP, meters=2.0)
pl_cor_lo = K.hdmat('plaster_corridor_lo', COR_LO, meters=2.0)
pl_room = K.hdmat('plaster_room', ROOM_UP, meters=2.0)
pl_room_lo = K.hdmat('plaster_room_lo', ROOM_LO, meters=2.0)
LOWER = {pl_cor: pl_cor_lo, pl_room: pl_room_lo}
beam = M('beam', pbr='teak_wood_old', tint=(.56, .44, .37), meters=1.8)
beam_z = K.hdmat('beam_z', HT.rotated('teak_wood_old', (.56, .44, .37)), meters=1.8)   # grain along z
backing = M('ceiling_backing', color=(.03, .022, .016))
teak = M('teak', pbr='mirror_frame_wood', tint=(.92, .80, .72), meters=.55)
teak_vc = M('teak_vc', pbr='mirror_frame_wood', tint=(.92, .80, .72), meters=.55, kind='vc')
iron = M('iron', tex='iron', meters=.6)
iron_vc = M('iron_vc', tex='iron', meters=.4, kind='vc')
brass = M('brass', color=(.42, .30, .12), kind='vc')
brass_lm = M('brass_lm', color=(.42, .30, .12))
dark = M('dark', color=(.012, .011, .010))
gouge = M('gouge', color=(.035, .022, .015))
rawwood = M('raw_wood', color=(.46, .33, .22))
sheet_m = M('sheet', pbr='dust_sheet_cloth', tint=(.80, .77, .70), kind='vc', double=True)
rug_m = K.hdmat('rug', HT.rug_set('back', TX.rug_dhurrie(1024), (8, 11)), meters=1.0, double=True)
brick = M('brick', pbr='red_brick', tint=(.60, .53, .50))
rope = M('rope', color=(.24, .20, .14), kind='vc')
tin = M('tin_trunk', pbr='metal_painted_car', tint=(.62, .72, .66), kind='vc')
niche_paint = M('niche_paint', color=(.55, .38, .12))
kumkum = M('kumkum', color=(.40, .04, .03), kind='vc')
marigold = M('marigold', color=(.40, .19, .03), kind='vc')
bottle = M('bottle', color=(.05, .09, .07), kind='vc')
paper = M('old_paper', color=(.42, .37, .28), kind='vc')
sari = M('sari', pbr='fabric_saree', tint=(.78, .62, .58), kind='vc', double=True)
glass_shard = M('glass_shard', color=(.30, .32, .32), kind='vc')
cob = M('cobweb', alpha_tex=art['cobweb'], kind='vc', double=True)
lamp_glass = M('lantern_glass', emit=(1.0, .55, .22), strength=2.0)
flame = M('lantern_flame', emit=(1.0, .72, .38), strength=14.0)
night = M('window_night', emit=(.10, .14, .20), strength=.6)
for _m, _r in ((brass, .35), (brass_lm, .35), (glass_shard, .08)):
    _m.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = _r
photos = bl.image_material('photos', art['photos'])
glass = bl.image_material('mirror_glass', art['glass'], unlit=True, strength=1.0)
appar = bl.image_material('apparition', art['apparition'], unlit=True, strength=1.0)

def B(name, mat, c, s, **kw):
    """box; plaster boxes that span y=1.0 are split there into the lower / upper wall materials
    (height-aware textures: rising damp below, streaks and soot above)."""
    if mat in LOWER:
        y0, y1 = c[1] - s[1] / 2, c[1] + s[1] / 2
        if y1 <= 1.0 + 1e-6:
            mat = LOWER[mat]
        elif y0 < 1.0 - 1e-6:
            bl.box(name + '_lo', LOWER[mat], (c[0], (y0 + 1.0) / 2, c[2]), (s[0], 1.0 - y0, s[2]), lm=LM, **kw)
            c, s = (c[0], (1.0 + y1) / 2, c[2]), (s[0], y1 - 1.0, s[2])
    return bl.box(name, mat, c, s, lm=LM, **kw)


R = lambda name, mat, a, b, r, **kw: bl.rod(name, mat, a, b, r, lm=LM, **kw)
CY = lambda name, mat, c, r, h, **kw: bl.cyl(name, mat, c, r, h, lm=LM, **kw)
S = lambda name, mat, c, r, **kw: bl.sphere(name, mat, c, r, lm=LM, **kw)


def MESH(name, mat, verts, faces, **kw):
    return bl.mesh(name, mat, verts, faces, lm=LM, **kw)


def orient(ob, desired):
    """Flip faces whose normal points away from desired(game_center) (a game-space vector)."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    mw = ob.matrix_world
    flip = []
    for f in bm.faces:
        c = mw @ f.calc_center_median()
        d = desired((c.x, c.z, -c.y))
        n = mw.to_3x3() @ f.normal
        if n.dot(bl.gv(*d)) < 0:
            flip.append(f)
    if flip:
        bmesh.ops.reverse_faces(bm, faces=flip)
    bm.to_mesh(ob.data)
    bm.free()
    bl.world_uv(ob)
    return ob


def strip_mesh(name, mat, rows, closed=False, **kw):
    """Grid mesh from a list of rows of game points (all rows same length)."""
    verts, faces = [], []
    n = len(rows[0])
    for r in rows:
        verts += list(r)
    for j in range(len(rows) - 1):
        for i in range(n - 1):
            a = j * n + i
            faces.append((a, a + 1, a + n + 1, a + n))
    return MESH(name, mat, verts, faces, **kw)


# ================================================================== CORRIDOR (z -5.38 .. -7.62)
Z0, Z1 = -5.38, -7.62
B('cor_floor', floor, (0, .023, -6.50), (3.06, .08, 2.24))
B('cor_ceiling', backing, (0, 3.02, -6.50), (3.06, .14, 2.24))
for i, z in enumerate((-5.78, -6.50, -7.22)):
    B(f'cor_beam{i}', beam, (0, 2.848, z), (2.82, .17, .15), bevel=.016)
K.planks('cor_boards', beam_z, -1.41, 1.41, -7.49, -5.38, 2.95, board=.16, along='z', seed=21, lm=LM)
for sgn in (-1, 1):   # timber wall plates the beams bear on
    B(f'cor_plate{sgn}', beam_z, (sgn * 1.385, 2.87, -6.435), (.05, .16, 2.11), bevel=.008)
# left wall (plain) and right wall (with the shrine niche at z -6.75)
B('cor_wall_l', pl_cor, (-1.53, 1.5, -6.4925), (.24, 3.0, 2.225))
NZ0, NZ1, NY0, NY1 = -6.55, -6.95, 1.05, 1.74
B('cor_wall_r_a', pl_cor, (1.53, 1.5, (Z0 + .005 + NZ0) / 2), (.24, 3.0, NZ0 - (Z0 + .005)))
B('cor_wall_r_b', pl_cor, (1.53, 1.5, (NZ1 + Z1 + .015) / 2), (.24, 3.0, (NZ1 - Z1 - .015)))
B('cor_wall_r_lo', pl_cor, (1.53, NY0 / 2, (NZ0 + NZ1) / 2), (.24, NY0, .40))
B('cor_wall_r_hi', pl_cor, (1.53, (NY1 + 3.0) / 2, (NZ0 + NZ1) / 2), (.24, 3.0 - NY1, .40))
B('niche_back', niche_paint, (1.605, (NY0 + NY1) / 2, (NZ0 + NZ1) / 2), (.09, NY1 - NY0, .40))
# cusped arch plate closing the top of the niche
arc = []
for k in range(17):
    t = k / 16
    z = NZ0 + (NZ1 - NZ0) * t
    yv = NY1 - .14 + .14 * math.sin(math.pi * t) ** .55 + .018 * abs(math.sin(math.pi * t * 4))
    arc.append((z, min(yv, NY1 - .004)))
rows_front = [[(1.41, a[1], a[0]) for a in arc], [(1.41, NY1, a[0]) for a in arc]]
o = strip_mesh('niche_arch_front', pl_cor, rows_front)
orient(o, lambda c: (-1, 0, 0))
o = strip_mesh('niche_arch_soffit', pl_cor, [[(1.41, a[1], a[0]) for a in arc], [(1.56, a[1], a[0]) for a in arc]])
orient(o, lambda c: (0, -1, 0))
# carved wooden niche frame + sill
B('niche_sill', teak, (1.395, NY0 - .02, (NZ0 + NZ1) / 2), (.07, .04, .52), bevel=.008)
for s_, z in (('a', NZ0 + .025), ('b', NZ1 - .025)):
    B(f'niche_jamb_{s_}', teak, (1.40, (NY0 + NY1) / 2 + .02, z), (.03, NY1 - NY0 + .04, .05), bevel=.006)
B('niche_head', teak, (1.40, NY1 + .03, (NZ0 + NZ1) / 2), (.035, .06, .54), bevel=.008)
S('niche_finial', brass_lm, (1.39, NY1 + .085, (NZ0 + NZ1) / 2), (.022, .03, .022), seg=8, rings=6)
# shrine contents: faded deity print, burnt-out diya, incense ash, wilted marigolds, kumkum
B('niche_print_frame', brass_lm, (1.545, 1.40, -6.75), (.02, .27, .21))
B('niche_print', M('deity_print', color=(.36, .12, .06)), (1.533, 1.40, -6.75), (.006, .22, .16))
S('niche_print_halo', M('print_halo', color=(.55, .36, .10)), (1.529, 1.45, -6.75), (.004, .045, .045), seg=10, rings=6)
CY('diya', brass, (1.47, NY0 + .018, -6.69), .035, .03, seg=10, r2=.045)
S('diya_wick', dark, (1.47, NY0 + .036, -6.665), (.006, .004, .012), seg=6, rings=4)
CY('incense_stand', brass, (1.50, NY0 + .01, -6.84), .02, .02, seg=8)
for k in range(3):
    R(f'incense{k}', dark, (1.50, NY0 + .02, -6.84), (1.50 + .02 * (k - 1), NY0 + .17 - .03 * k, -6.84 + .015 * k), .0025, seg=4)
B('kumkum_smear', kumkum, (1.556, 1.18, -6.66), (.004, .06, .03), rot=(0.3, 0, 0))
for k in range(19):   # wilted marigold garland drooping across the niche front
    t = k / 18
    z = NZ0 + .02 + (NZ1 - NZ0 - .04) * t
    yv = NY1 - .05 - .17 * math.sin(math.pi * t)
    S(f'marigold{k}', marigold, (1.395 - .01 * math.sin(math.pi * t), yv, z), .021 + .004 * math.sin(k * 2.7), seg=6, rings=4)
# picture rail, skirting, cornice
def trim(tag, profile, y, runs, mat, ext=0.0, W=(0, 1, 0), **kw):
    """runs: (axis, coord, a0, a1, inward sign, extend a0?, extend a1?) -> swept profile along the wall."""
    for i, (ax, co, a0, a1, sg, e0, e1) in enumerate(runs):
        a0 -= ext * e0
        a1 += ext * e1
        if ax == 'x':
            p0, p1, inward = (co, y, a0), (co, y, a1), np.array((sg, 0, 0.))
        else:
            p0, p1, inward = (a0, y, co), (a1, y, co), np.array((0, 0, sg * 1.))
        T = K._n(np.array(p1) - np.array(p0))
        flip = float(np.dot(np.cross(T, np.array(W, float)), inward)) < 0
        K.sweep(f'{tag}{i}', mat, [p0, p1], profile, W, flip=flip, lm=LM, **kw)


# corridor: skirting, picture rail (the photos hang from it); the niche interrupts neither
trim('cor_skirt', K.SKIRTING, 0.063, [('x', -1.41, -7.49, -5.38, 1, 1, 0), ('x', 1.41, -7.49, -5.38, -1, 1, 0),
                                    ('z', -7.49, -1.41, -.93, 1, 1, 0), ('z', -7.49, .93, 1.41, 1, 0, 1)], teak, ext=.02)
trim('cor_rail', K.PICTURE_RAIL, 2.28, [('x', -1.41, -7.49, -5.38, 1, 1, 0), ('x', 1.41, -7.49, -5.38, -1, 1, 0)], teak, ext=.024)

# framed photographs hanging by strings from the picture rail
def photo(name, x, y, z, w, h, cell, sgn, tilt=0.0):
    """Frame on a wall at x (sgn=-1 left wall facing +x, +1 right wall facing -x), crooked by tilt.
    cell: (u0, v0) of the 2x2 photo atlas, v from the image bottom."""
    ca, sa = math.cos(tilt), math.sin(tilt)
    P = lambda dy, dz, dx: (x - sgn * dx, y + dy * ca - dz * sa, z + dy * sa + dz * ca)
    B(name + '_back', teak, P(0, 0, .012), (.02, h, w), rot=(tilt, 0, 0))
    fw = .035
    for k, (dy, dz, sy, sz) in enumerate(((h / 2 - fw / 2, 0, fw, w), (-h / 2 + fw / 2, 0, fw, w), (0, w / 2 - fw / 2, h, fw), (0, -w / 2 + fw / 2, h, fw))):
        B(f'{name}_f{k}', teak, P(dy, dz, .03), (.025, sy, sz), rot=(tilt, 0, 0), bevel=.008)
    iw, ih = w - 2 * fw, h - 2 * fw
    ob = MESH(name + '_img', photos, [P(dy, dz, .024) for dy, dz in ((-ih / 2, -iw / 2), (-ih / 2, iw / 2), (ih / 2, iw / 2), (ih / 2, -iw / 2))], [(0, 1, 2, 3)])
    orient(ob, lambda c: (-sgn, 0, 0))
    u0, v0 = cell

    def fn(gx, gy, gz):
        py = (gy - y) * ca + (gz - z) * sa
        pz = -(gy - y) * sa + (gz - z) * ca
        uu = (.5 - pz / iw) if sgn < 0 else (.5 + pz / iw)
        return (u0 + .02 + .46 * uu, v0 + .02 + .46 * (py / ih + .5))
    bl.set_uv(ob, fn)
    for dzs in (-1, 1):
        R(f'{name}_str{dzs}', rope, (x - sgn * .02, 2.26, z), P(h / 2 - .01, dzs * w * .3, .03), .0025, seg=4)


photo('photo_couple', -1.41, 1.66, -5.86, .30, .38, (0, .5), -1)
photo('photo_woman', -1.41, 1.62, -6.48, .26, .34, (.5, .5), -1, tilt=.14)
photo('photo_house', -1.41, 1.70, -7.12, .36, .30, (0, 0), -1)
photo('photo_family', 1.41, 1.68, -5.92, .34, .30, (.5, 0), 1, tilt=-.05)

# hall lantern on a wrought-iron bracket, left corridor wall
def lantern(tag, x, y, z, s):
    B(f'{tag}_base', iron, (x, y - .18 * s, z), (.23 * s, .068 * s, .23 * s), bevel=.006)
    B(f'{tag}_top', iron, (x, y + .135 * s, z), (.22 * s, .044 * s, .22 * s), bevel=.005)
    S(f'{tag}_dome', iron_vc, (x, y + .16 * s, z), (.10 * s, .075 * s, .10 * s), seg=12, rings=6)
    R(f'{tag}_chimney', iron_vc, (x, y + .2 * s, z), (x, y + .30 * s, z), .022 * s, seg=8)
    for i in (-1, 1):
        for j in (-1, 1):
            R(f'{tag}_post{i}{j}', iron_vc, (x + i * .092 * s, y - .17 * s, z + j * .092 * s), (x + i * .092 * s, y + .14 * s, z + j * .092 * s), .011 * s, seg=6)
    g = B(f'{tag}_glass', lamp_glass, (x, y - .025 * s, z), (.17 * s, .268 * s, .17 * s))
    f = S(f'{tag}_flame', flame, (x, y - .045 * s, z), (.022 * s, .05 * s, .022 * s), seg=8, rings=6)
    CY(f'{tag}_font', brass, (x, y - .125 * s, z), .05 * s, .06 * s, seg=10)
    for o_ in (g, f):
        o_.visible_shadow = False
    return y + .30 * s


HX, HY, HZ, HS = -1.285, 2.06, -6.21, .72
top = lantern('hall_lamp', HX, HY, HZ, HS)
B('hall_bracket_plate', iron, (-1.40, top + .02, HZ), (.016, .18, .07), bevel=.004)
R('hall_bracket_arm', iron_vc, (-1.40, top + .06, HZ), (HX, top + .06, HZ), .011, seg=6)
R('hall_bracket_brace', iron_vc, (-1.40, top - .06, HZ), (HX + .03, top + .06, HZ), .008, seg=6)
R('hall_bracket_hook', iron_vc, (HX, top + .06, HZ), (HX, top, HZ), .007, seg=6)

# ================================================================== DOOR WALL (z -7.62)
for sgn in (-1, 1):
    xc = sgn * 1.58
    B(f'dw_cor{sgn}', pl_cor, (xc, 1.5, -7.56), (1.81, 3.0, .14))
    B(f'dw_room{sgn}', pl_room, (xc, 1.5, -7.70), (1.81, 3.0, .14))
    B(f'door_jamb{sgn}', teak, (sgn * .74, 1.19, -7.63), (.14, 2.22, .34), bevel=.01)
B('dw_above_cor', pl_cor, (0, 2.73, -7.56), (1.36, .54, .14))
B('dw_above_room', pl_room, (0, 2.73, -7.70), (1.36, .54, .14))
B('door_lintel', teak, (0, 2.38, -7.63), (1.62, .16, .36), bevel=.012)
# carved casing, corridor side (frieze, crown with dentils, lotus rosettes, a carved lotus at the centre)
K.casing('door_arch', teak, teak_vc, -.70, .70, 2.33, -7.49, 1, dentils=True, lm=LM)
K.hd(K.rosette('door_arch_lotus', teak_vc, (0, 2.505, -7.49 + .034), (0, 0, 1), (1, 0, 0), .06, petals=12, h=.016, kind='vc', lm=LM))
# plain casing, room side
K.casing('door_arch_r', teak, teak_vc, -.70, .70, 2.33, -7.77, -1, head=False, lm=LM)
B('door_threshold', teak, (0, .075, -7.63), (1.36, .03, .36), bevel=.008)

# ------------------------------------------------------------------ dyn: door_room
PV = (-.671, .09, -7.62)
DW, DH = 1.342, 2.21
D = lambda name, mat, c, s, **kw: bl.box(name, mat, c, s, lm=LM, dyn='door_room', pivot=PV, **kw)
door_parts = []
x0, x1, yb, yt, zc = -.671, .671, .09, .09 + DH, -7.62
door_parts.append(D('door_core', teak, (0, (yb + yt) / 2, zc), (DW - .02, DH - .02, .07)))
door_parts.append(D('door_stile_l', teak, (x0 + .065, (yb + yt) / 2, zc), (.13, DH, .106), bevel=.006))
door_parts.append(D('door_stile_r', teak, (x1 - .065, (yb + yt) / 2, zc), (.13, DH, .106), bevel=.006))
door_parts.append(D('door_muntin', teak, (0, (yb + yt) / 2, zc), (.10, DH - .2, .10), bevel=.006))
rails = ((yb, yb + .24), (1.05, 1.25), (yt - .16, yt))
for k, (a, b) in enumerate(rails):
    door_parts.append(D(f'door_rail{k}', teak, (0, (a + b) / 2, zc), (DW - .02, b - a, .106), bevel=.006))
panels = []
for (px0, px1) in ((x0 + .13, -.05), (.05, x1 - .13)):
    for (py0, py1) in ((yb + .24, 1.05), (1.25, yt - .16)):
        panels.append((px0, px1, py0, py1))
        cx, cy = (px0 + px1) / 2, (py0 + py1) / 2
        w, h = px1 - px0, py1 - py0
        door_parts.append(D(f'door_field{len(panels)}', teak, (cx, cy, zc), (w - .07, h - .07, .088), bevel=.022))
        for side in (-1, 1):   # applied bolection moulding around each opening (mitred sweep)
            z = zc + side * .053
            rect = [(px0, py0, z), (px1, py0, z), (px1, py1, z), (px0, py1, z)]
            door_parts.append(K.sweep('door_mould', teak, rect, K.PANEL_MOULD, (0, 0, side), flip=side > 0, closed=True,
                                      lm=LM, dyn='door_room', pivot=PV))
            if py0 > 1.2:   # carved lotus boss on the upper fields
                door_parts.append(D('door_diamond', teak, (cx, cy + .05, zc + side * .047), (.10, .10, .006), rot=(0, 0, math.pi / 4)))
                door_parts.append(K.rosette('door_boss', teak, (cx, cy + .05, zc + side * .049), (0, 0, side), (1, 0, 0), .058,
                                            petals=8, h=.016, rings=5, lm=LM, dyn='door_room', pivot=PV))
# brass studs where rails cross stiles and muntin
for (yy0, yy1) in rails:
    for xx in (x0 + .065, 0, x1 - .065):
        for side in (-1, 1):
            door_parts.append(bl.sphere('door_stud', brass_lm, (xx, (yy0 + yy1) / 2, zc + side * .053), (.013, .013, .008), seg=8, rings=4,
                                        lm=LM, dyn='door_room', pivot=PV))
# iron strap hinges + knuckles, latch, ring, keyhole
for hy in (.32, 2.06):
    for side in (-1, 1):
        door_parts.append(D('door_hinge', iron, (x0 + .21, hy, zc + side * .056), (.40, .05, .008), bevel=.003))
        door_parts.append(D('door_hinge_end', iron, (x0 + .41, hy, zc + side * .056), (.05, .08, .008), bevel=.003))
    door_parts.append(bl.cyl('door_knuckle', iron, (x0 - .005, hy, zc), .02, .14, seg=8, lm=LM, dyn='door_room', pivot=PV))
LX, LY = x0 + DW * .86, yb + DH * .452
for side in (-1, 1):
    door_parts.append(D('door_latch_plate', iron, (LX, LY, zc + side * .056), (.10, .24, .008), bevel=.003))
    door_parts.append(bl.sphere('door_knob', brass_lm, (LX, LY + .04, zc + side * .075), (.028, .028, .025), seg=10, rings=6, lm=LM, dyn='door_room', pivot=PV))
    door_parts.append(D('door_keyhole', dark, (LX, LY - .06, zc + side * .0605), (.012, .03, .002)))
door_parts.append(D('door_bolt', iron, (LX + .03, LY + .14, zc + .062), (.16, .025, .02), bevel=.004))
for k in range(8):   # drop ring under the knob (corridor side)
    a0, a1 = 2 * math.pi * k / 8, 2 * math.pi * (k + 1) / 8
    r = .045
    door_parts.append(bl.rod('door_ring', iron, (LX + r * math.sin(a0), LY - .01 - r * (1 - math.cos(a0)), zc + .075),
                             (LX + r * math.sin(a1), LY - .01 - r * (1 - math.cos(a1)), zc + .075), .006, seg=5, lm=LM, dyn='door_room', pivot=PV))
# three claw gouges on the corridor face of the upper-left field (like door(..., marked=true))
zf = zc + .044 + .0012
for k in range(3):
    ax, ay = -.20 + k * .052, 1.74 + k * .02
    bx, by = ax - .085, ay + .25
    L = math.hypot(bx - ax, by - ay)
    ang = math.atan2(by - ay, bx - ax) - math.pi / 2
    cx, cy = (ax + bx) / 2, (ay + by) / 2
    door_parts.append(D('door_gouge', gouge, (cx, cy, zf), (.010 - k * .001, L, .003), rot=(0, 0, ang)))
    for e in (-1, 1):
        ox, oy = math.cos(ang) * .0085 * e, math.sin(ang) * .0085 * e
        door_parts.append(D('door_splinter', rawwood, (cx + ox, cy + oy, zf - .0004), (.004, L * .92, .003), rot=(0, 0, ang)))
door = bl.join(door_parts, 'door_room')

# ================================================================== BACK ROOM (z -7.62 .. -12.49)
B('room_floor', floor, (0, .022, -10.06), (4.72, .08, 4.86))
B('room_ceiling', backing, (0, 3.02, -10.06), (5.0, .14, 4.86))
B('room_mainbeam', beam_z, (0, 2.735, -10.06), (.24, .25, 4.70), bevel=.022)
JOISTS = (-8.30, -9.46, -10.60, -11.72)
for i, z in enumerate(JOISTS):
    B(f'room_joist{i}', beam, (0, 2.858, z), (4.70, .16, .14), bevel=.016)
K.planks('room_boards', beam_z, -2.355, 2.355, -12.35, -7.77, 2.95, board=.17, along='z', joints=(-10.0,), seed=31, lm=LM)
for sgn in (-1, 1):   # wall plates under the joist ends
    B(f'room_plate{sgn}', beam_z, (sgn * 2.325, 2.84, -10.06), (.06, .18, 4.58), bevel=.01)
# the main beam bears on carved brackets at both end walls
for zz, sz in ((-7.77, -1), (-12.35, 1)):
    out = [(0, 0), (0.40, 0), (0.40, -0.03), (0.34, -0.05), (0.28, -0.08), (0.22, -0.13), (0.15, -0.17), (0.08, -0.20), (0.0, -0.21)]
    K.prism(f'room_corbel{zz}', beam, out, (0, 2.61, zz), (0, 0, sz), (0, 1, 0), .20, lm=LM)
# walls: left wall has a small barred window high up at z -10.6
WZ0, WZ1, WY0, WY1 = -10.32, -10.88, 2.12, 2.62
B('room_wall_l_a', pl_room, (-2.50, 1.5, (-7.77 + WZ0) / 2), (.29, 3.0, WZ0 - (-7.77) if False else (-7.77 - WZ0)))
B('room_wall_l_b', pl_room, (-2.50, 1.5, (WZ1 - 12.35) / 2), (.29, 3.0, WZ1 + 12.35))
B('room_wall_l_lo', pl_room, (-2.50, WY0 / 2, (WZ0 + WZ1) / 2), (.29, WY0, WZ0 - WZ1))
B('room_wall_l_hi', pl_room, (-2.50, (WY1 + 3.0) / 2, (WZ0 + WZ1) / 2), (.29, 3.0 - WY1, WZ0 - WZ1))
B('room_wall_r', pl_room, (2.50, 1.5, -10.06), (.29, 3.0, 5.17))
B('room_wall_back', pl_room, (0, 1.5, -12.49), (5.0, 3.0, .28))
# window: deep reveal, teak frame, iron bars, broken shutter, night beyond
B('win_sill', teak, (-2.40, WY0 + .015, (WZ0 + WZ1) / 2), (.34, .03, WZ0 - WZ1 + .08), bevel=.006)
for k, z in enumerate((WZ0 - .02, WZ1 + .02)):
    B(f'win_post{k}', teak, (-2.46, (WY0 + WY1) / 2, z), (.10, WY1 - WY0, .04))
B('win_head', teak, (-2.46, WY1 - .02, (WZ0 + WZ1) / 2), (.10, .04, WZ0 - WZ1))
for k in range(5):
    z = WZ0 - .06 - k * (WZ0 - WZ1 - .12) / 4
    R(f'win_bar{k}', iron_vc, (-2.45, WY0 + .02, z), (-2.45, WY1 - .03, z), .011, seg=6)
B('win_shutter', teak, (-2.78, (WY0 + WY1) / 2, WZ0 + .16), (.025, WY1 - WY0 - .04, .28), rot=(0, -1.1, 0))
night_pl = MESH('win_night', night, [(-2.95, WY0 - .3, WZ0 + .4), (-2.95, WY0 - .3, WZ1 - .4), (-2.95, WY1 + .3, WZ1 - .4), (-2.95, WY1 + .3, WZ0 + .4)], [(0, 1, 2, 3)])
orient(night_pl, lambda c: (1, 0, 0))
night_pl.visible_shadow = False
# skirting + cornice
trim('room_skirt', K.SKIRTING, 0.062, [('x', -2.355, -12.35, -7.77, 1, 1, 1), ('x', 2.355, -12.35, -7.77, -1, 1, 1),
                                       ('z', -12.35, -2.355, 2.355, 1, 1, 1), ('z', -7.77, -2.355, -.80, -1, 1, 0),
                                       ('z', -7.77, .80, 2.355, -1, 0, 1)], teak, ext=.02)
trim('room_cornice', K.CORNICE, 2.95, [('z', -12.35, -2.355, 2.355, 1, 0, 0), ('z', -7.77, -2.355, 2.355, -1, 0, 0)], pl_room)

# ------------------------------------------------------------------ dressing table + tall mirror (target 'mirror')
TX_, TZ, TW, TD = 0.0, -11.46, 1.59, .38
TOP = .898
B('dt_top', teak, (0, TOP - .024, TZ), (TW, .048, TD + .02), bevel=.01)
B('dt_apron', teak, (0, .77, TZ), (TW - .10, .16, TD - .04))
for k, x in enumerate((-.38, .38)):
    B(f'dt_drawer{k}', teak, (x, .77, TZ + TD / 2 - .015), (.64, .12, .02), bevel=.006)
    S(f'dt_knob{k}', brass, (x, .77, TZ + TD / 2 + .008), (.02, .02, .018), seg=8, rings=6)
for i in (-1, 1):
    for j in (-1, 1):
        K.turned_leg(f'dt_leg{i}{j}', teak_vc, (i * .73, .062, TZ + j * .155), .64, r=.036, seg=10, style=1, kind='vc', lm=LM)
B('dt_shelf', teak, (0, .20, TZ), (1.46, .025, .30))
# mirror frame (glass x +-.44, y .944..2.162; front of frame z -11.44)
GZ = -11.50
B('mir_stile_l', teak, (-.485, 1.554, GZ), (.09, 1.312, .12), bevel=.012)
B('mir_stile_r', teak, (.485, 1.554, GZ), (.09, 1.312, .12), bevel=.012)
B('mir_rail_t', teak, (0, 2.20, GZ), (1.06, .09, .12), bevel=.012)
B('mir_rail_b', teak, (0, .921, GZ), (1.06, .046, .12), bevel=.008)
B('mir_backboard', teak, (0, 1.56, -11.565), (1.02, 1.36, .015))
crest_top = [(x, 2.245 + .17 * (1 - (x / .53) ** 2) ** .8 + .02 * math.cos(x * 30) * (1 - abs(x) / .53), GZ + .03) for x in np.linspace(-.53, .53, 23)]
o = strip_mesh('mir_crest_f', teak, [[(x, 2.245, z) for x, y, z in crest_top], crest_top])
orient(o, lambda c: (0, 0, 1))
o = strip_mesh('mir_crest_b', teak, [[(x, 2.245, GZ - .03) for x, y, z in crest_top], [(x, y, GZ - .03) for x, y, z in crest_top]])
orient(o, lambda c: (0, 0, -1))
o = strip_mesh('mir_crest_t', teak, [crest_top, [(x, y, GZ - .03) for x, y, z in crest_top]])
orient(o, lambda c: (0, 1, 0))
S('mir_crest_knob', teak_vc, (0, 2.45, GZ), (.035, .045, .035), seg=10, rings=6)
for i in (-1, 1):   # turned side posts with finials, swivel pins
    x = i * .60
    K.lathe(f'mir_post{i}', teak_vc, (x, TOP, GZ), [(.03, 0), (.03, .06), (.022, .09), (.02, .40), (.026, .52), (.02, .64),
                                                   (.02, .98), (.026, 1.10), (.02, 1.22), (.024, 1.38)], seg=10, kind='vc', lm=LM)
    for yy in (1.02, 1.60, 2.18):
        S(f'mir_post_bead{i}{yy}', teak_vc, (x, yy, GZ), (.036, .03, .036), seg=10, rings=5)
    S(f'mir_finial{i}', teak_vc, (x, 2.32, GZ), (.034, .05, .034), seg=10, rings=6)
    B(f'mir_post_foot{i}', teak, (x, TOP + .03, GZ), (.10, .06, .12), bevel=.008)
    R(f'mir_pin{i}', brass, (i * .53, 1.56, GZ), (i * .575, 1.56, GZ), .012, seg=8)
# the glass: unlit dark old mirror (static). Slightly larger than the opening.
gl_ob = MESH('mirror_glass', glass, [(-.45, .935, -11.4625), (.45, .935, -11.4625), (.45, 2.17, -11.4625), (-.45, 2.17, -11.4625)], [(0, 1, 2, 3)])
orient(gl_ob, lambda c: (0, 0, 1))
bl.set_uv(gl_ob, lambda x, y, z: ((x + .45) / .90, (y - .935) / 1.235))
# small things on the table ends
B('dt_comb', M('horn', color=(.10, .07, .05), kind='vc'), (-.72, TOP + .006, -11.58), (.14, .012, .04), rot=(0, .4, 0))

# ------------------------------------------------------------------ dyn: apparition (unlit painted plane in the glass)
AP = bl.mesh('apparition', appar, [(-.44, .944, -11.446), (.44, .944, -11.446), (.44, 2.162, -11.446), (-.44, 2.162, -11.446)], [(0, 1, 2, 3)],
             lm=LM, dyn='apparition', pivot=(0, 0, -11.456))
orient(AP, lambda c: (0, 0, 1))
bl.set_uv(AP, lambda x, y, z: ((x + .44) / .88, (y - .944) / 1.218))

# ------------------------------------------------------------------ dyn: sheet (draped dust cloth)
def chaikin(pts, it=3):
    for _ in range(it):
        out = [pts[0]]
        for a, b in zip(pts[:-1], pts[1:]):
            out += [(.75 * a[0] + .25 * b[0], .75 * a[1] + .25 * b[1]), (.25 * a[0] + .75 * b[0], .25 * a[1] + .75 * b[1])]
        out.append(pts[-1])
        pts = out
    return pts


NU, NS = 64, 84
rows = []
u_s = np.linspace(0, 1, NU)
prof_cache = []
for u in u_s:
    xn = (u - .5) * 2                    # -1..1
    ax = abs(xn)
    ytop = 2.47 - .10 * ax ** 2 - (.22 * (ax - .97) / .03 if ax > .97 else 0) + .05 * math.exp(-(xn * .65 / .07) ** 2) + .03 * math.exp(-((ax * .65 - .6) / .05) ** 2)
    yb = 1.92 + .10 * math.sin(u * 9.1) - .25 * ax ** 3
    spill = .03 + .24 * math.exp(-((u - .40) / .20) ** 2) + .13 * math.exp(-((u - .84) / .09) ** 2) + .02 * math.sin(u * 23)
    pts = [(yb, -11.632), (ytop - .07, -11.632), (ytop, -11.585), (ytop + .002, -11.47), (ytop - .08, -11.412),
           (1.45, -11.40), (1.02, -11.375), (.914, -11.345), (.912, -11.29), (.905, -11.236), (.86, -11.230), (.40, -11.230)]
    pts = chaikin(pts, 3)
    seg = [math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(pts[:-1], pts[1:])]
    cum = np.concatenate([[0], np.cumsum(seg)])
    # length up to the table front edge
    i_edge = min(range(len(pts)), key=lambda i: abs(pts[i][1] + 11.236) + abs(pts[i][0] - .90))
    Lend = cum[i_edge] + spill
    ss = np.linspace(0, Lend, NS)
    ys = np.interp(ss, cum, [p[0] for p in pts])
    zs = np.interp(ss, cum, [p[1] for p in pts])
    prof_cache.append((ss, ys, zs, cum, pts))
verts = []
for iu, u in enumerate(u_s):
    ss, ys, zs, cum, pts = prof_cache[iu]
    ax = abs((u - .5) * 2)
    for k in range(NS):
        s_ = ss[k]
        k0, k1 = max(k - 1, 0), min(k + 1, NS - 1)
        ty, tz = ys[k1] - ys[k0], zs[k1] - zs[k0]
        tl = math.hypot(ty, tz) + 1e-9
        ny, nz = tz / tl, -ty / tl            # outward normal of the profile
        y, z = ys[k], zs[k]
        # phase: back -> top -> front -> table -> over the edge
        if z < -11.58:
            region, amp = 'back', .020
        elif y > 2.30 and z < -11.44:
            region, amp = 'top', .006
        elif z < -11.39:
            region, amp = 'front', .012 + .07 * min(1, max(0, (2.35 - y) / 1.35)) ** .8
        elif y > .89:
            region, amp = 'table', .045
        else:
            region, amp = 'edge', .040
        uw = u + .05 * math.sin(s_ * 2.3 + u * 4.0) + .03 * math.sin(s_ * 5.1 - u * 7.0)   # folds wander and merge
        g = (.50 * math.sin(2 * math.pi * 2.3 * uw + 1.3 + .8 * s_) + .32 * math.sin(2 * math.pi * 5.2 * uw + 2.0 + 2.1 * s_)
             + .18 * math.sin(2 * math.pi * 11.3 * uw + 4.0 * s_))
        if region == 'front':   # tension folds radiating down from the two top corners
            corner = math.exp(-((ax - .85) / .18) ** 2) * math.exp(-((2.40 - y) / .35) ** 2)
            g = g * (1 - corner) + corner * math.sin((ax * 6 + (2.4 - y) * 8))
        if region == 'table':
            g = .6 * g + .4 * math.sin(s_ * 38 + u * 6)
        f = ((g + 1) / 2) ** 1.7
        disp = amp * f
        W = 1.31 + .17 * min(1, max(0, (2.3 - y) / 1.3)) ** 1.5 if region in ('front', 'table', 'edge') else 1.31
        x = (u - .5) * W
        # side edges wrap back around the posts on the front fall
        verts.append((x, y + ny * disp, z + nz * disp))
faces = []
for iu in range(NU - 1):
    for k in range(NS - 1):
        a = iu * NS + k
        faces.append((a, a + NS, a + NS + 1, a + 1))
sheet = bl.mesh('sheet', sheet_m, verts, faces, lm=LM, dyn='sheet', pivot=(0, 0, -11.45))
orient(sheet, lambda c: (0, .3, 1) if c[2] > -11.58 else (0, 0, -1))

# ------------------------------------------------------------------ left: long low almirah (-2.05,-10.54), lantern hanging above
AX, AZ, AWX, AL = -2.05, -10.54, .63, 2.66
B('alm_plinth', teak, (AX + .01, .055, AZ), (AWX - .02, .11, AL - .04))
B('alm_body', teak, (AX, .70, AZ), (AWX, 1.18, AL))
B('alm_top', teak, (AX + .02, 1.315, AZ), (AWX + .06, .05, AL + .06), bevel=.012)
FX = AX + AWX / 2
for k in range(6):
    z = AZ + AL / 2 - .03 - (k + .5) * (AL - .06) / 6
    dw_ = (AL - .06) / 6 - .02
    B(f'alm_door{k}', teak, (FX + .008, .70, z), (.016, 1.05, dw_), bevel=.005)
    B(f'alm_panel{k}', teak, (FX + .02, .70, z), (.014, .82, dw_ - .10), bevel=.012)
    if k % 2 == 0:
        S(f'alm_knob{k}', brass, (FX + .035, .78, z - dw_ / 2 + .04), (.014, .014, .014), seg=8, rings=5)
    else:
        B(f'alm_lock{k}', brass, (FX + .03, .80, z + dw_ / 2 - .03), (.006, .07, .035))
# things on top: brass pots, a stack of ledgers, folded cloth, a photo lying face-down
for k, (z, r, h) in enumerate(((-9.55, .09, .20), (-9.85, .065, .14), (-11.70, .075, .26))):
    S(f'alm_pot{k}', brass, (AX - .02, 1.34 + h * .45, z), (r, h * .45, r), seg=12, rings=7)
    CY(f'alm_pot_neck{k}', brass, (AX - .02, 1.34 + h * .95, z), r * .5, h * .14, seg=10, r2=r * .62)
CY('alm_bottle1', bottle, (AX + .08, 1.40, -11.38), .022, .12, seg=8)
CY('alm_bottle1_neck', bottle, (AX + .08, 1.475, -11.38), .008, .04, seg=6)
CY('alm_bottle2', bottle, (AX - .06, 1.38, -11.45), .03, .08, seg=8)
for k in range(4):
    B(f'alm_book{k}', M('ledger', color=(.20 - .03 * k, .10, .07), kind='vc'), (AX + .03 * math.sin(k), 1.36 + k * .045, -10.55 + .02 * k), (.26 - .02 * k, .045, .36 - .03 * k), rot=(0, .15 * k - .2, 0), bevel=.006)
B('alm_cloth', sheet_m, (AX, 1.37, -11.15), (.38, .06, .34), bevel=.02)
B('alm_photo_down', teak, (AX + .05, 1.35, -11.02), (.24, .02, .30), rot=(0, .5, 0), bevel=.004)

# room lantern hanging on a chain from the joist at z -9.46
RX, RY, RZ, RS = -1.80, 1.74, -9.46, .63
top = lantern('room_lamp', RX, RY, RZ, RS)
B('room_lamp_hook', iron, (RX, 2.80 - .01, RZ), (.04, .04, .16))
y = 2.79
k = 0
while y > top + .02:
    s_ = (.012, .05, .03) if k % 2 == 0 else (.03, .05, .012)
    B(f'chain{k}', iron_vc, (RX, y - .025, RZ), s_)
    y -= .045
    k += 1

# ------------------------------------------------------------------ right: tall almirah (1.93,-11.18), one door ajar with a sari spilling out
WX, WZ, WWX, WL, WH = 1.96, -11.18, .70, 1.93, 2.22
FXW = WX - WWX / 2      # front face x (faces -x)
B('war_plinth', teak, (WX, .07, WZ), (WWX - .03, .14, WL - .03))
B('war_body', teak, (WX + .03, 1.18, WZ), (WWX - .06, 2.08, WL))
B('war_crown', teak, (WX - .02, 2.30, WZ), (WWX + .06, .10, WL + .08), bevel=.015)
B('war_crown2', teak, (WX - .03, 2.38, WZ), (WWX + .02, .06, WL + .02), bevel=.012)
B('war_crest', teak, (FXW - .01, 2.47, WZ), (.04, .14, .9), bevel=.012)
S('war_crest_boss', teak_vc, (FXW - .03, 2.47, WZ), (.02, .05, .08), seg=10, rings=5)
WD = WL / 2 - .02
# door 1 (toward the back wall) closed
z1c = WZ - WL / 4
B('war_door_a', teak, (FXW + .045, 1.18, z1c), (.03, 1.96, WD), bevel=.006)
for yy, hh in ((.68, .70), (1.62, .90)):
    B(f'war_door_a_p{yy}', teak, (FXW + .025, yy, z1c), (.02, hh, WD - .16), bevel=.02)
# door 2 (toward the room) ajar by ~16 degrees, hinged at its front edge z = WZ+WL/2
hinge_z = WZ + WL / 2 - .01
a = .28
cz = hinge_z - WD / 2 * math.cos(a)
cx = FXW + .045 - WD / 2 * math.sin(a)
B('war_door_b', teak, (cx, 1.18, cz), (.03, 1.96, WD), rot=(0, a, 0), bevel=.006)
for yy, hh in ((.68, .70), (1.62, .90)):
    B(f'war_door_b_p{yy}', teak, (cx - .02 * math.cos(a), yy, cz + .02 * math.sin(a)), (.02, hh, WD - .16), rot=(0, a, 0), bevel=.02)
B('war_dark_inside', dark, (FXW + .053, 1.18, WZ + WL / 4 - .02), (.004, 1.94, WD - .02))   # QA: was coplanar with the almirah body front (z-fight in the ajar door gap)
B('war_handle_a', brass, (FXW + .02, 1.20, WZ - .06), (.012, .14, .02))
B('war_keyplate', brass, (FXW + .025, 1.10, WZ - .06), (.006, .06, .03))
# a pale sari slipping out of the gap and pooling on the floor
gz = WZ + .03
sari_rows = []
for k in range(14):
    t = k / 13
    y = 1.55 - 1.48 * t ** .9
    xo = FXW + .05 - .10 * t ** 1.5 - .05 * math.sin(t * 3)
    sari_rows.append([(xo - .03 * math.sin(t * 5 + i), max(y + .02 * math.sin(i * 1.7 + t * 6), .07), gz - .14 * i / 3 * (1 - .4 * t) + .12 * t)
                      for i in range(4)])
pool = [[(FXW - .15 - .07 * j, .072 + .012 * math.sin(i * 1.9 + j), gz + .12 - .2 * i / 3 + .04 * j) for i in range(4)] for j in range(1, 4)]
sari_ob = strip_mesh('sari', sari, sari_rows + pool)

# ------------------------------------------------------------------ front-left: painted tin trunk with a rolled mattress
TKX, TKZ = -2.06, -8.32
B('trunk', tin, (TKX, .25, TKZ), (.48, .38, .86), bevel=.01)
B('trunk_lid_box', tin, (TKX, .465, TKZ), (.50, .05, .88), bevel=.012)
for i in (-1, 1):
    for j in (-1, 1):
        B(f'trunk_cap{i}{j}', brass, (TKX + i * .23, .25, TKZ + j * .42), (.05, .40, .05), bevel=.005)
B('trunk_hasp', brass, (TKX + .245, .40, TKZ), (.01, .08, .05))
B('trunk_band', iron_vc, (TKX, .25, TKZ), (.49, .03, .87))
CY('bedroll', sheet_m, (TKX, .60, TKZ - .05), .13, .74, rot=(math.pi / 2, 0, 0), seg=14)
for k in (-.25, .2):
    CY(f'bedroll_tie{k}', rope, (TKX, .60, TKZ - .05 + k), .135, .025, rot=(math.pi / 2, 0, 0), seg=14)

# ------------------------------------------------------------------ front-right: old charpai standing on end, leaning on the right wall
CPZ, CPW, CPL, tilt = -8.86, .80, 1.84, .16
base_x = 1.78
def cp(t, s, off=0.0):
    """point on the charpai plane: t 0..1 along its length (up), s -.5...5 across (z), off normal (toward wall)"""
    return (base_x + CPL * t * math.sin(tilt) + off * math.cos(tilt), .06 + CPL * t * math.cos(tilt) - off * math.sin(tilt), CPZ + s * CPW)
for s in (-.5, .5):
    R(f'cp_rail{s}', teak_vc, cp(0, s), cp(1, s), .03, seg=8)
for t in (.02, .98):
    R(f'cp_end{t}', teak_vc, cp(t, -.53), cp(t, .53), .026, seg=8)
for t in (0, 1):
    for s in (-.5, .5):
        R(f'cp_leg{t}{s}', teak_vc, cp(t, s), cp(t, s, .26), .04, seg=8, r2=.03)
for k in range(13):     # diagonal webbing, a few strands snapped and hanging
    for d in (-1, 1):
        t0 = -.25 + k * .11
        p0 = cp(min(max(t0, 0), 1), -.5 * d)
        p1 = cp(min(max(t0 + .45, 0), 1), .5 * d)
        if k in (4, 9) and d == 1:
            p1 = (p0[0] - .02, p0[1] - .35, p0[2] + .1 * d)
        R(f'cp_web{k}{d}', rope, p0, p1, .008, seg=4)

# ------------------------------------------------------------------ rug with a curled corner (custom UV over the whole rug)
RGX, RGZ, RGW, RGD = 0, -10.03, 1.91, 2.70
nx_, nz_ = 14, 20
rv = []
for j in range(nz_ + 1):
    for i in range(nx_ + 1):
        x = RGX - RGW / 2 + RGW * i / nx_
        z = RGZ + RGD / 2 - RGD * j / nz_
        y = .067 + .004 * math.sin(i * 1.3 + j * .7)
        dc = math.hypot(x - (RGX - RGW / 2), z - (RGZ + RGD / 2))
        if dc < .38:
            lift = (1 - dc / .38) ** 2
            y += .10 * lift
            x += .04 * lift
            z -= .04 * lift
        rv.append((x, y, z))
rf = []
for j in range(nz_):
    for i in range(nx_):
        a_ = j * (nx_ + 1) + i
        rf.append((a_, a_ + 1, a_ + nx_ + 2, a_ + nx_ + 1))
rug = MESH('rug', rug_m, rv, rf)
orient(rug, lambda c: (0, 1, 0))
bl.set_uv(rug, lambda x, y, z: ((x - (RGX - RGW / 2)) / RGW, (z - (RGZ - RGD / 2)) / RGD))

# ------------------------------------------------------------------ cobwebs (alpha cut-out, corner anchored)
def web(name, O, A, C):
    ob = bl.mesh(name, cob, [O, A, C], [(0, 1, 2)], lm=LM)
    me = ob.data
    uvl = me.uv_layers['UVMap'].data
    poly = me.polygons[0]
    for li, uvv in zip(poly.loop_indices, ((0, 1), (1, 1), (0, 0))):
        uvl[li].uv = uvv
    return ob


TOPY = 2.94
web('web_bl', (-2.33, TOPY - .02, -12.32), (-2.33, TOPY - .02, -11.62), (-1.80, 2.30, -12.32))
web('web_br', (2.33, TOPY - .02, -12.32), (1.70, TOPY - .02, -12.32), (2.33, 2.20, -11.80))
web('web_fl', (-2.33, TOPY - .02, -7.80), (-1.60, TOPY - .02, -7.80), (-2.33, 2.35, -8.40))
web('web_beam', (1.20, 2.79, -10.53), (1.90, 2.79, -10.53), (1.20, 2.40, -10.20))
web('web_war', (2.30, 2.44, -12.14), (2.30, 2.44, -11.60), (1.95, 2.95, -12.30))
web('web_win', (-2.35, WY1 + .02, WZ1 - .02), (-2.35, WY1 + .02, WZ1 + .40), (-2.35, WY0 + .1, WZ1 - .02))
web('web_cor', (-1.39, TOPY - .02, -7.47), (-1.39, TOPY - .02, -6.90), (-.90, 2.40, -7.47))
web('web_cor2', (1.39, 2.80, -5.45), (1.39, 2.80, -6.00), (1.0, 2.30, -5.45))
web('web_mirror', (.62, 2.33, -11.55), (.62, 2.33, -12.32), (1.30, 1.30, -12.32))
web('web_alm', (-2.34, 1.34, -11.90), (-2.34, 1.95, -11.90), (-1.80, 1.34, -11.90))

# extra webs + loose strands (HD)
K.hd(web('web_dt', (-.70, .10, -11.30), (-.70, .62, -11.30), (-.20, .10, -11.30)))
K.hd(web('web_chain', (RX + .02, 2.78, RZ), (RX + .5, 2.78, RZ), (RX + .02, 2.30, RZ)))
K.hd(web('web_cp', (2.33, .10, -9.30), (2.33, .70, -9.30), (1.95, .10, -9.30)))
for k, (a, b) in enumerate((((-2.3, 2.6, -9.0), (-1.80, 2.78, -9.46)), ((0.0, 2.61, -11.0), (0.6, 2.75, -10.6)),
                            ((.60, 2.32, -11.5), (1.62, 2.40, -11.4)), ((-1.38, 2.6, -5.6), (-0.6, 2.77, -5.78)))):
    K.hd(K.strand(f'strand{k}', M('dust_strand', color=(.5, .5, .47), kind='vc'), a, b, sag=.06, kind='vc', lm=LM))

# ------------------------------------------------------------------ chipped plaster patches showing brick (HD)
for k, (c, N, R_) in enumerate((((-1.41, .55, -5.95), (1, 0, 0), .22), ((1.41, 2.48, -7.15), (-1, 0, 0), .15),
                                 ((1.12, .48, -7.49), (0, 0, 1), .14), ((-2.355, .72, -9.05), (1, 0, 0), .30),
                                 ((-1.5, 2.30, -12.35), (0, 0, 1), .25), ((2.355, 2.50, -9.1), (-1, 0, 0), .20),
                                 ((1.0, .45, -12.35), (0, 0, 1), .19))):
    wm = (pl_cor if c[2] > -7.6 else pl_room)
    if c[1] < 1.0:
        wm = LOWER[wm]
    K.hd(K.peel(f'peel{k}', wm, brick, c, N, R_, seed=60 + k, lm=LM))

# ------------------------------------------------------------------ what was left (HD): a photo knocked off the almirah,
# its glass broken across the rug, letters slid off the ledger stack
K.hd(B('fallen_photo', teak, (-1.42, .075, -10.95), (.24, .022, .30), rot=(0, .9, 0), bevel=.004))
sr = np.random.default_rng(9)
for k in range(9):
    cx_, cz_ = -1.05 + sr.uniform(-.25, .35), -10.85 + sr.uniform(-.3, .3)
    a0 = sr.uniform(0, 6.3); r0 = sr.uniform(.015, .04)
    K.hd(MESH(f'shard{k}', glass_shard, [(cx_ + r0 * math.cos(a0 + q * 2.2 + sr.uniform(-.3, .3)), .0715 + .002 * q, cz_ + r0 * math.sin(a0 + q * 2.2)) for q in range(3)],
              [(0, 1, 2)], kind='vc'))
for k in range(4):
    a0 = sr.uniform(0, 3)
    x_, z_ = -1.75 + sr.uniform(-.1, .1), -10.2 + k * .22 + sr.uniform(-.05, .05)
    pts = [(x_ + dx * math.cos(a0) - dz * math.sin(a0), .064 + .0015 * k, z_ + dx * math.sin(a0) + dz * math.cos(a0))
           for dx, dz in ((-.08, -.11), (.08, -.11), (.08, .11), (-.08, .11))]
    K.hd(MESH(f'letter{k}', paper, pts, [(0, 1, 2, 3)], kind='vc'))

# ------------------------------------------------------------------ lights (all baked)
LH = bl.point((HX, HY - .045 * HS, HZ), color=(1.0, .60, .30), power=32, radius=.04, name='hall_lamp')
LR = bl.point((RX, RY - .045 * RS, RZ), color=(1.0, .54, .26), power=40, radius=.04, name='room_lamp')
WIN = bl.spot((-3.9, 3.6, -10.75), (1.6, .95, -10.75), color=(.55, .68, 1.0), power=480, angle=.5, blend=.35, radius=.03, name='window_moon')
WFILL = bl.area((-2.62, 2.37, -10.6), (.5, .45), (1.0, 1.0, -10.6), color=(.5, .62, .9), power=14, name='window_fill')

# ------------------------------------------------------------------ previews (player's eye, 1.62 m)
OUT = os.path.join(bl.WORK, 'previews')
os.makedirs(OUT, exist_ok=True)
ONLY = os.environ.get('ONLY')
_PV = os.environ.get('PREVIEW', '1') == '1'
_spp = int(os.environ.get('PREVIEW_SPP', '0')) or None


def shot(n, eye, look, lens, res=(540, 960)):
    if _PV and (not ONLY or n in ONLY.split(',')):
        bl.preview(os.path.join(OUT, f'hd_back_{n}.png'), eye, look, lens=lens, res=res, samples=_spp)


AP.hide_render = True
shot('corridor', (0, 1.62, -5.2), (-.45, 1.6, -7.62), 19)              # corridor toward the marked door
shot('door', (.25, 1.62, -6.55), (-.25, 1.55, -7.62), 22)               # the carved, clawed door close up
shot('mirror', (0, 1.62, -8.4), (0, 1.45, -11.45), 20)                  # back room toward the covered mirror
shot('room', (-1.2, 1.75, -8.05), (1.2, 1.05, -11.3), 16, (960, 540))
shot('left', (.9, 1.62, -8.6), (-2.0, 1.2, -10.6), 20)                  # almirah, window, lantern
AP.hide_render = False
sheet.hide_render = True
shot('apparition', (0, 1.553, -10.30), (0, 1.553, -11.456), 30)         # the apparition straight on
sheet.hide_render = False
AP.hide_render = True       # never bake light from / shadows of the apparition

_all = [o for o in sc.objects if o.type == 'MESH']
print('[tris] HD:', K.tris(_all), ' LIGHT:', K.tris([o for o in _all if not o.get('hd_only')]), flush=True)
if os.environ.get('NOBAKE') != '1':
    bl.bake_and_export('interior_back', lm_size={LM: int(os.environ.get('LM_SIZE', '2048'))}, samples=int(os.environ.get('SAMPLES', '160')))
    for o in sc.objects:
        if o.type == 'MESH' and (o.get('dyn') or o.get('hd_only')):
            print('  node', o.name, o.get('kind'), o.get('dyn'), o.get('hd_only'), tuple(round(v, 3) for v in (o.location.x, o.location.z, -o.location.y)), flush=True)
