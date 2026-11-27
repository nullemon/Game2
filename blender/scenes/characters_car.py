"""Mum (passenger, saree) and the driver (Dad's body) seated in the car (MakeHuman-based, see
blender/mh.py). Two tiers, same nodes: characters_car.glb (light) / characters_car_hd.glb (HD).
Nodes: mum at (-.48,.246,-.366), driver at (.48,.246,-.366) (car-local, world.js carBuild).
Driver hands grip the wheel rim at node-local (+-.16,.957,-.517)."""
import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..')); import bl
import bpy
import mh

PREV = os.path.join(os.path.dirname(__file__), '..', 'out', 'previews')
os.makedirs(PREV, exist_ok=True)
TIERS = os.environ.get('TIERS', 'light,hd').split(',')
CAR = os.path.join(os.path.dirname(__file__), '..', '..', 'game', 'assets', 'baked', 'car.glb')


def light_rig():
    seat = bl.material('occ_seat', color=(.035, .03, .026), kind='vc')
    trim = bl.material('occ_trim', color=(.05, .048, .045), kind='vc')
    for x in (-1, 1):
        mh.occluder(f'occ_cush{x}', (x * .49, .645, -.30), (.56, .15, .56), seat)
        mh.occluder(f'occ_back{x}', (x * .49, .955, .165), (.56, .60, .15), seat, rot=(.13, 0, 0))
        mh.occluder(f'occ_head{x}', (x * .49, 1.38, .22), (.26, .14, .095), seat, rot=(.13, 0, 0))
        mh.occluder(f'occ_rear{x}', (x * .478, .628, 1.19), (.83, .22, .73), seat)
        mh.occluder(f'occ_door{x}', (x * .974, .677, .16), (.056, .48, 2.96), trim)
        mh.occluder(f'occ_pillar{x}', (x * .91, 1.55, -1.1), (.08, 1.3, .1), trim, rot=(-.33, 0, 0))
    mh.occluder('occ_roof', (0, 2.2, 0), (1.95, .08, 3.6), trim)
    mh.occluder('occ_floor', (0, .23, 0), (1.95, .04, 4.4), trim)
    mh.occluder('occ_dash', (0, .922, -1.215), (1.84, .225, .409), trim)
    bl.point((0, 2.06, -.62), color=(1.0, .72, .42), power=13, radius=.05, name='cabin_dome')
    for x in (-1, 1):
        bl.area((x * 1.35, 1.6, -.25), (1.4, .6), (0, 1.35, -.25), color=(.5, .6, .85), power=12, name=f'window{x}')
    bl.area((0, 1.65, -1.7), (1.6, .6), (0, 1.3, 0), color=(.45, .55, .8), power=5, name='windshield')
    bl.area((0, 1.75, 1.9), (1.4, .5), (0, 1.3, 0), color=(.45, .55, .8), power=9, name='rear_window')


def wheel_occluder():
    """bake-only steering wheel rim (curve object: Cycles sees it, glTF export skips it)"""
    import math
    from mathutils import Matrix, Vector
    import numpy as np
    cu = bpy.data.curves.new('occ_wheel_rim', 'CURVE')
    cu.dimensions = '3D'
    cu.bevel_depth = mh.RIM_R
    sp = cu.splines.new('POLY')
    c = np.array(mh.DRV_AT) + mh.WHEEL_C
    a1 = mh.nrm(np.cross(mh.WHEEL_AX, [1, 0, 0]))
    a2 = np.cross(mh.WHEEL_AX, a1)
    n = 32
    sp.points.add(n - 1)
    for i in range(n):
        t = 2 * math.pi * i / n
        p = c + (a1 * math.cos(t) + a2 * math.sin(t)) * mh.WHEEL_R
        sp.points[i].co = (*bl.gv(*p), 1)
    sp.use_cyclic_u = True
    ob = bpy.data.objects.new('occ_wheel_rim', cu)
    bpy.context.scene.collection.objects.link(ob)


def run(tier):
    bl.reset(threads=2)
    mh.reset_cache()
    bl.world(color=(.010, .014, .026), strength=1.0)
    mum, Pm, offm = mh.mum_node(tier)
    drv, Pd, offd = mh.driver_node(tier)
    light_rig()
    wheel_occluder()
    if tier == 'hd' and os.environ.get('NOPREV') != '1':
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=CAR)
        car = [o for o in bpy.data.objects if o not in before]
        for o in car:
            if o.type == 'MESH' and 'glass' in o.name.lower():
                o.hide_render = True
        bl.preview(os.path.join(PREV, 'hd_char_car_backseat.png'), (-.055, 1.58, .78), (0, 1.22, -.6), lens=19)
        bl.preview(os.path.join(PREV, 'hd_char_car_mum.png'), (-.20, 1.56, .62), (-.47, 1.3, -.32), lens=30, res=(540, 540))
        bl.preview(os.path.join(PREV, 'hd_char_car_driver.png'), (.25, 1.56, .62), (.47, 1.33, -.32), lens=30, res=(540, 540))
        for o in car:
            bpy.data.objects.remove(o)
        c = (-.48, 1.05, -.366)
        mh.qa_render(os.path.join(PREV, 'hd_char_mum_face.png'), (-.3, 1.55, -.95), (-.47, 1.42, -.40), hide=('driver',), lens=55, res=(540, 540), samples=32)
        for v, e in (('front', (-.48, 1.2, -2.1)), ('side', (-2.2, 1.1, -.45)), ('back', (-.48, 1.5, 1.3))):
            mh.qa_render(os.path.join(PREV, f'hd_char_qa_mum_{v}.png'), e, c, hide=('driver',), lens=35)
        for v, e in (('front', (.48, 1.2, -2.1)), ('side', (2.2, 1.1, -.45)), ('back', (.48, 1.5, 1.3))):
            mh.qa_render(os.path.join(PREV, f'hd_char_qa_driver_{v}.png'), e, (.48, 1.05, -.366), hide=('mum',), lens=35)
        mh.qa_render(os.path.join(PREV, 'hd_char_qa_driver_hands.png'), (.30, 1.25, -1.45), (.486, 1.1, -.80), hide=('mum',), lens=40, res=(540, 540))
        mh.qa_render(os.path.join(PREV, 'hd_char_qa_driver_face.png'), (.3, 1.5, -1.25), (.47, 1.42, -.40), hide=('mum',), lens=55, res=(540, 540))
    if os.environ.get('NOBAKE') == '1':
        return
    mh.export_tier('characters_car', tier)


for t in TIERS:
    run(t)
