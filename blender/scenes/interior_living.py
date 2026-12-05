import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..')); import bl
"""interior_living (v8): the old foyer, reused (runs interior_foyer.py's build, then edits it):
* lived-in 2016 instead of abandoned: cobwebs, peeling, dropped things, dust sheets, letters, the garland and the
  lantern flames are removed; tube lights + switch board added (power ON / OFF bakes)
* back-wall opening narrowed to the hallway arch x -0.70..0.70 (head 2.40)
* CRT TV on a cabinet (right wall) with a separate `tv_screen` mesh; the portrait on the photo console becomes
  the framed `family_photo` (+ hidden `family_photo_midnight`)
Front door / windows / furniture positions are unchanged (exterior alignment). Contract: blender/LAYOUT_V8.md."""
import math
import bpy

_prev, _bake = bl.preview, bl.bake_and_export
bl.preview = lambda *a, **k: None
bl.bake_and_export = lambda *a, **k: None
SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'interior_foyer.py')
G = {'__file__': SRC, '__name__': 'foyer_build'}
_nb = os.environ.pop('NOBAKE', None)
exec(compile(open(SRC).read(), SRC, 'exec'), G)
if _nb is not None:
    os.environ['NOBAKE'] = _nb
bl.preview, bl.bake_and_export = _prev, _bake

import v8kit as V
import v8art
import hd_kit as K

SCENE = V.LIV
sc = bpy.context.scene
FM = G['M']
ZB, X0, X1 = G['ZB'], G['X0'], G['X1']
V.OWNER = SCENE
V.LMG.update({'*': 'living', 'living': 'living', 'door': 'living'})
M = V.mats()
ART = v8art.save_all(os.path.join(bl.TEX_DIR, 'v8'))


def objs(pred):
    return [o for o in list(sc.objects) if pred(o)]


def kill(obs):
    for o in obs:
        bpy.data.objects.remove(o, do_unlink=True)


# ------------------------------------------------------------------ 1. strip the abandoned dressing
DROP = ('web', 'webb', 'webj', 'webt', 'strand', 'peel', 'torch', 'battery', 'tumbler', 'bangle', 'bag', 'floorpaper', 'floorbook',
        'openbook', 'dustsheet', 'sheet_drape', 'trunk_spill', 'photo_garland', 'ghost_nail', 'letters', 'calendar', 'portrait',
        'pframe', 'lantA_flame', 'lantB_flame', 'lantC_flame')
kill(objs(lambda o: o.type == 'MESH' and any(o.name == d or o.name.startswith(d) for d in DROP)))
kill(objs(lambda o: o.type == 'LIGHT'))
kill(objs(lambda o: o.type == 'CURVE' and o.name in ('bk_bh', 'bk_cl', 'bk_cr', 'bk_ce')))
# lantern globes: unlit glass (decor; the house has electricity)
gl = K.flat('lv_lantern_glass', (0.30, 0.28, 0.22), rough=0.1)
for o in objs(lambda o: o.type == 'MESH' and o.data.materials and o.data.materials[0].name == 'fy_lantern_glass'):
    o.data.materials[0] = gl
    o['kind'] = 'vc'

# ------------------------------------------------------------------ 2. narrow the back opening to the hallway arch
kill(objs(lambda o: o.name in ('wall_bh', 'rev_top', 'floor_corr', 'skirt2', 'skirt3', 'dado2_0', 'dado3_0')
          or o.name.startswith(('wall_bl', 'wall_br', 'rev_l', 'rev_r', 'arch_c_'))))
XO, YO, ZE = 0.70, 2.40, -5.50
wall_rect, quad, trim, arch = G['wall_rect'], G['quad'], G['trim'], G['architrave']
wall_rect('wall_bl', FM['wall'], 'z', ZB, X0, -XO, 0, G['YC'], (0, 0, 1))
wall_rect('wall_br', FM['wall'], 'z', ZB, XO, X1, 0, G['YC'], (0, 0, 1))
wall_rect('wall_bh', FM['wall'], 'z', ZB, -XO, XO, YO, G['YC'], (0, 0, 1))
wall_rect('rev_l', FM['wall'], 'x', -XO, ZE, ZB, 0, YO, (1, 0, 0))
wall_rect('rev_r', FM['wall'], 'x', XO, ZE, ZB, 0, YO, (-1, 0, 0))
quad('rev_top', FM['wall'], [(-XO, YO, ZB), (XO, YO, ZB), (XO, YO, ZE), (-XO, YO, ZE)], (0, -1, 0))
quad('floor_corr', FM['floor'], [(-XO, 0, ZB), (XO, 0, ZB), (XO, 0, ZE), (-XO, 0, ZE)], (0, 1, 0))
trim('skirt_b', K.SKIRTING, 0.0, [('z', ZB, X0, -XO - 0.12, 1), ('z', ZB, XO + 0.12, X1, 1)], FM['furn'], ext=0.02)
trim('dado_bl', K.DADO, 1.05, [('z', ZB, X0, -XO - 0.14, 1)], FM['furn'], ext=0.026)
trim('dado_br', K.DADO, 1.05, [('z', ZB, XO + 0.14, X1, 1)], FM['furn'], ext=0.026)
arch('arch_c', -XO, XO, YO, ZB, 1)

# ------------------------------------------------------------------ 3. TV cabinet + CRT (right wall), screen = own node
TVX, TVZ = 5.08, -3.55
bl.box('tv_cabinet', FM['furn'], (5.13, 0.30, TVZ), (0.55, 0.60, 1.15), bevel=0.01, lm='living')
for k in (-1, 1):
    bl.box(f'tv_cab_door{k}', FM['furn'], (4.85, 0.30, TVZ + k * 0.28), (0.012, 0.48, 0.52), lm='living')
    bl.box(f'tv_cab_knob{k}', M['brass'], (4.84, 0.40, TVZ + k * 0.05), (0.02, 0.05, 0.02), kind='vc')
bl.box('tv_doily', M['cloth'], (5.12, 0.605, TVZ), (0.50, 0.006, 0.80), kind='vc')
# CRT body: front bezel + tapering back (screen faces -x)
bl.box('tv', M['black'], (5.03, 0.83, TVZ), (0.36, 0.44, 0.58), kind='vc', bevel=0.02, dyn='tv', pivot=(5.03, 0.61, TVZ))
V.faces_obj('tv_back', M['black'], [(5.21, 5.38, 0.67, 0.99, TVZ - 0.20, TVZ + 0.20, ['+x', '+y', '-z', '+z'])], kind='vc')
bl.box('tv_bezel_low', M['plastic_w'], (4.846, 0.65, TVZ), (0.01, 0.06, 0.56), kind='vc')
tvoff = bl.image_material('tv_screen', ART['v8_tv_off'], unlit=True)
sx = 4.843
V.image_quad('tv_screen', tvoff, [(sx, 0.69, TVZ + 0.23), (sx, 0.69, TVZ - 0.23), (sx, 1.03, TVZ - 0.23), (sx, 1.03, TVZ + 0.23)],
             lm='living', dyn='tv_screen')
bl.box('tv_led', M['pw_led'], (4.845, 0.64, TVZ - 0.22), (0.004, 0.008, 0.008))
bl.box('set_top_box', M['black'], (5.10, 0.635, TVZ + 0.42), (0.25, 0.05, 0.20), kind='vc')
bl.rod('tv_antenna_l', M['steel'], (5.10, 1.05, TVZ), (5.15, 1.40, TVZ - 0.20), 0.004, seg=4, kind='vc')
bl.rod('tv_antenna_r', M['steel'], (5.10, 1.05, TVZ), (5.15, 1.40, TVZ + 0.20), 0.004, seg=4, kind='vc')
bl.box('remote', M['black'], (4.95, 0.612, TVZ - 0.38), (0.15, 0.02, 0.05), rot=(0, 0.3, 0), kind='vc')
# CRT screen material is read by the game: map = tv_off image; swap to v8_tv_static.webp for static

# ------------------------------------------------------------------ 4. family photo on the photo console
top = max((o.matrix_world @ v.co).z for o in objs(lambda o: o.name == 'pcon_top') for v in o.data.vertices)
PX, PZ, W_, H_, T_ = -1.10, -3.32, 0.46, 0.34, 0.16
ct, st = math.cos(T_), math.sin(T_)


def tilt(dx, dy, dz):     # frame plane leaning back by T_
    return (PX + dx, top + 0.02 + dy * ct, PZ - dy * st + dz)


fr = []
for nm, (cx, cy, w, h) in {'t': (0, H_ - 0.02, W_, 0.04), 'b': (0, 0.02, W_, 0.04), 'l': (-W_ / 2 + 0.02, H_ / 2, 0.04, H_), 'r': (W_ / 2 - 0.02, H_ / 2, 0.04, H_)}.items():
    c = tilt(cx, cy, 0)
    fr.append(bl.box('fphoto_frame_' + nm, M['wood_vc'], c, (w, h, 0.025), rot=(-T_, 0, 0), kind='vc'))
bl.box('fphoto_back', M['wood_vc'], tilt(0, H_ / 2, -0.012), (W_ - 0.04, H_ - 0.04, 0.006), rot=(-T_, 0, 0), kind='vc')
bl.rod('fphoto_stand', M['wood_vc'], tilt(0, H_ * 0.6, -0.015), (PX, top + 0.02, PZ - 0.16), 0.006, seg=4, kind='vc')
pm = bl.image_material('family_photo_day', ART['v8_family_photo_day'], unlit=True)
pm2 = bl.image_material('family_photo_night', ART['v8_family_photo_night'], unlit=True)
iw, ih = W_ - 0.08, H_ - 0.08
for nm, mt, off in (('family_photo_day', pm, 0.0135), ('family_photo_night', pm2, 0.0140)):
    q = [tilt(-iw / 2, 0.04, off), tilt(iw / 2, 0.04, off), tilt(iw / 2, 0.04 + ih, off), tilt(-iw / 2, 0.04 + ih, off)]
    ob = V.image_quad(nm, mt, q, lm='living', dyn=nm)
# glass over it (glossy, thin)
PHOTO_POS = tilt(0, H_ / 2, 0.02)

# ------------------------------------------------------------------ 5. lived-in bits: newspaper on the sofa, cushions, slippers
# the foyer's faceted cushion spheres -> two block-printed cotton cushions leaning on the sofa back (v8props)
import v8props as P
kill(objs(lambda o: o.name in ('cushion1', 'cushion2', 'cushion3')))
P.cushion('cushion_l', (2.80, 0.645, -4.60), S=0.42, T=0.15, rot=(math.pi / 2 - 0.30, 0.16, 0.07), pal='indigo', seed=1)
P.cushion('cushion_r', (3.74, 0.635, -4.60), S=0.40, T=0.15, rot=(math.pi / 2 - 0.36, -0.12, -0.09), pal='madder', seed=2)
bl.box('newspaper', M['paper'], (3.0, 0.47, -4.45), (0.45, 0.01, 0.32), rot=(0, 0.3, 0), kind='vc')
bl.box('mobile_charger_lv', M['plastic_w'], (2.6, 0.80, -3.40), (0.05, 0.03, 0.08), kind='vc')
V.switchboard('switch_living', (0.90, 1.30, -5.235), (0, 0, 1))

# ------------------------------------------------------------------ 6. house walls (blockers) + lights
for o in sc.objects:
    if o.type == 'MESH' and o.get('lm') in ('foyer', 'foyer_noshadow'):
        o['lm'] = 'living'
V.build_walls(SCENE)
V.build_floors(SCENE, skip=('living',))
V.house_lights(SCENE)
for o in sc.objects:
    if o.type == 'MESH' and o.get('lm') == 'main' and not o.get('blocker'):
        o['lm'] = 'living'

SPOTS = {'tv': [TVX, 0.85, TVZ], 'tv_screen': [sx, 0.86, TVZ], 'family_photo_day': [round(PHOTO_POS[0], 3), round(PHOTO_POS[1], 3), round(PHOTO_POS[2], 3)],
         'switch_living': [0.90, 1.30, -5.235], 'radio': [2.82, 1.0, -3.2]}
shots = [
    ('door', (0.05, 1.62, -0.35), (-0.3, 1.15, -4.6), 18, (540, 960)),
    ('tv', (1.6, 1.62, -2.0), (5.0, 0.9, -3.8), 20, (540, 960)),
    ('photo', (-0.75, 1.62, -2.25), (-1.10, 1.10, -3.35), 26, (540, 960)),
    ('arch', (0.3, 1.62, -1.0), (0.0, 1.2, -6.5), 20, (540, 960)),
]
V.previews('living', shots)
_all = [o for o in sc.objects if o.type == 'MESH' and not o.get('blocker')]
print('[living] triangles HD:', K.tris(_all), ' LIGHT:', K.tris([o for o in _all if not o.get('hd_only')]), flush=True)
if os.environ.get('NOBAKE') == '1':
    sys.exit(0)
V.bake_two(SCENE, {'living': int(os.environ.get('LM_SIZE', '2048'))}, samples=int(os.environ.get('BAKE_SPP', '128')), denoise=3,
           extra={'spots': SPOTS, 'replaces': 'interior_foyer'})
