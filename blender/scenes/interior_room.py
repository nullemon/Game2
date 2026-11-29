import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..')); import bl
"""interior_room (v8): THE ROOM = the old back room (interior_back.py build reused as is: mirror under the sheet,
apparition plane, almirahs, trunk, charpai, rug, cobwebs, door_room) moved back by DZ = -10.5 to the end of the
long hallway. The old corridor part is dropped (the v8 hallway is in interior_hall_rooms). Lantern unlit: the room
is completely dark in both states except moonlight through its window.
Nodes: door_room (pivot -0.671,0.09,-18.12), sheet (pivot 0,0,-21.95), apparition (pivot 0,0,-21.956, hidden)."""
import math
import bpy

DZ = -10.5
_prev, _bake = bl.preview, bl.bake_and_export
bl.preview = lambda *a, **k: None
bl.bake_and_export = lambda *a, **k: None
SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'interior_back.py')
G = {'__file__': SRC, '__name__': 'back_build'}
_nb = os.environ.get('NOBAKE')
os.environ['NOBAKE'] = '1'
os.environ['PREVIEW'] = '0'
exec(compile(open(SRC).read(), SRC, 'exec'), G)
if _nb is None:
    del os.environ['NOBAKE']
else:
    os.environ['NOBAKE'] = _nb
bl.preview, bl.bake_and_export = _prev, _bake

import v8kit as V
import hd_kit as K

SCENE = V.RM
sc = bpy.context.scene
V.OWNER = SCENE
V.LMG.update({'*': 'room', 'room': 'room'})
M = V.mats()


def kill(obs):
    for o in obs:
        bpy.data.objects.remove(o, do_unlink=True)


def zr(o):
    zs = [-(o.matrix_world @ v.co).y for v in o.data.vertices]
    return min(zs), max(zs)


CORR = ('cor_', 'niche', 'diya', 'incense', 'kumkum', 'photo_couple', 'photo_woman', 'photo_house', 'photo_family',
        'hall_lamp', 'hall_bracket', 'web_cor', 'room_lamp_flame')
dead = []
for o in list(sc.objects):
    if o.type == 'LIGHT' and o.name in ('hall_lamp', 'room_lamp'):
        dead.append(o)
    elif o.type == 'MESH':
        z0, z1 = zr(o)
        if o.name.startswith(CORR) or (z0 > -7.47 and not o.name.startswith(('door_', 'dw_'))) or (o.name.startswith('marigold') and z0 > -7.75):
            dead.append(o)
kill(dead)
for o in sc.objects:
    if o.type == 'MESH' and o.data.materials and o.data.materials[0].name == 'lantern_glass':
        o.data.materials[0] = K.flat('rm_lantern_glass', (0.25, 0.23, 0.18), rough=0.1)
        o['kind'] = 'vc'
for o in sc.objects:
    if o.type == 'LIGHT':
        V._tag(o, 'both', f'room moonlight {o.name}')
# move everything back (blender y = -game z)
for o in sc.objects:
    if o.parent is None:
        o.location.y -= DZ
for o in sc.objects:
    if o.type == 'MESH' and o.get('lm') in (None, 'back'):
        o['lm'] = 'room'
G['AP'].hide_render = True

# room_lock: hasp staple bar on the door frame (the brass lock itself is props.glb combo_lock moved by DZ)
V.build_walls(SCENE, skip=('w_room_l', 'w_room_r', 'w_room_b', 'w_room_f'))
V.build_floors(SCENE, skip=('room',))
V.house_lights(SCENE)

shots = [
    ('door', (0.0, 1.62, -16.6), (-0.2, 1.4, -18.12), 20, (540, 960)),
    ('mirror', (0.0, 1.62, -18.9), (0.0, 1.45, -21.95), 20, (540, 960)),
    ('left', (0.9, 1.62, -19.1), (-2.0, 1.2, -21.1), 20, (540, 960)),
]
V.previews('room', shots)
_all = [o for o in sc.objects if o.type == 'MESH' and not o.get('blocker')]
print('[room] triangles HD:', K.tris(_all), ' LIGHT:', K.tris([o for o in _all if not o.get('hd_only')]), flush=True)
if os.environ.get('NOBAKE') == '1':
    sys.exit(0)
V.bake_two(SCENE, {'room': int(os.environ.get('LM_SIZE', '2048'))}, samples=int(os.environ.get('BAKE_SPP', '128')),
           extra={'replaces': 'interior_back', 'dz': DZ})
