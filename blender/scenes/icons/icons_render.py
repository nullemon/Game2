"""App-icon candidates for "The Room I Never Should Have Entered" (6 concepts), rendered with Cycles + OIDN.
Raw square renders -> blender/out/icons/raw/c<N>*.png; blender/scenes/icons/icons_comp.py grades/composites them.
Reuses the watcher (ghost) model + clips from scenes/watcher.py. Everything key sits inside the centred 66% circle.
Run: ONLY=1,2 RES=1024 SPP=160 python scenes/icons/icons_render.py"""
import sys, os
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..')); sys.path.insert(0, os.path.join(HERE, '..', '..'))
import bl, bpy, math
import numpy as np
import mh, mh_anim as A
import watcher as Wt
from mathutils import Vector

OUT = os.path.join(HERE, '..', '..', 'out', 'icons', 'raw')
os.makedirs(OUT, exist_ok=True)
RES = int(os.environ.get('RES', '1024'))
SPP = int(os.environ.get('SPP', '160'))
ONLY = [int(x) for x in os.environ.get('ONLY', '1,2,3,4,5,6').split(',')]


def G(v):
    """blender world -> game coords"""
    return np.array([v[0], v[2], -v[1]])


def bone_pos(arm, b, end='head'):
    pb = arm.pose.bones[b]
    return G(arm.matrix_world @ (pb.head if end == 'head' else pb.tail))


def eyes(shine):
    dg = bpy.context.evaluated_depsgraph_get()
    ob = shine.evaluated_get(dg)
    me = ob.to_mesh()
    v = np.array([G(ob.matrix_world @ x.co) for x in me.vertices])
    ob.to_mesh_clear()
    c = v[:, 0].mean()
    l, r = v[v[:, 0] > c].mean(0), v[v[:, 0] <= c].mean(0)
    return l, r          # game: l = larger x


def render(path, eye, look, lens=50, spp=None, transparent=False, roll=0.0, up=None):
    sc = bpy.context.scene
    sc.render.film_transparent = transparent
    cam = bpy.data.cameras.new('icam')
    cam.lens = lens
    ob = bpy.data.objects.new('icam', cam)
    sc.collection.objects.link(ob)
    ob.location = bl.gv(*eye)
    q = (bl.gv(*look) - ob.location).to_track_quat('-Z', 'Y')
    ob.rotation_euler = q.to_euler()
    if up is not None:
        from mathutils import Matrix
        zc = -(bl.gv(*look) - ob.location).normalized()
        uu = bl.gv(*up) - bl.gv(0, 0, 0)
        xc = uu.cross(zc).normalized()
        yc = zc.cross(xc)
        ob.rotation_euler = Matrix((xc, yc, zc)).transposed().to_euler()
    if roll:
        ob.rotation_euler.rotate_axis('Z', roll)
    sc.camera = ob
    sc.render.resolution_x = sc.render.resolution_y = RES
    sc.render.resolution_percentage = 100
    sc.cycles.samples = spp or SPP
    sc.cycles.use_denoising = True
    try:
        sc.cycles.denoiser = 'OPENIMAGEDENOISE'
    except Exception:
        pass
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(ob)
    sc.render.film_transparent = False
    print('[icons] wrote', path, flush=True)


class Stage:
    """temporary objects/lights for one shot; hides the base scene lights"""

    def __init__(self):
        self.objs = []
        sc = bpy.context.scene
        self.hidden = [o for o in sc.objects if (o.type == 'LIGHT' or o.name.startswith('occ_')) and not o.hide_render]
        for o in self.hidden:
            o.hide_render = True
        w = sc.world.node_tree.nodes['Background']
        w.inputs[0].default_value = (0, 0, 0, 1)

    def add(self, o):
        self.objs.append(o)
        return o

    def done(self):
        for o in self.objs:
            if o.name in bpy.data.objects:
                bpy.data.objects.remove(o, do_unlink=True)
        for o in self.hidden:
            o.hide_render = False


def mat(name, color, rough=.6, metal=0.0):
    m = mh.flat_material(name, color, rough=rough)
    if metal:
        m.node_tree.nodes['Principled BSDF'].inputs['Metallic'].default_value = metal
    return m


def slab(name, m, c, ax, ay, az, size):
    v, f = mh.box_mesh(np.asarray(c, float), np.asarray(ax, float), np.asarray(ay, float), np.asarray(az, float), size)
    o = mh.make_mesh(name, v, f, mat=m, smooth=False)
    mh._recalc(o)
    return o


# ------------------------------------------------------------------ concepts

def c1_face(arm, shine):
    """extreme close-up: black hollow eyes with pinpoint glints, screaming mouth, wet strands, cold key, pure black"""
    A.play(arm, 'watcher_face_close', 96)
    l, r = eyes(shine)
    m = (l + r) / 2
    fc = m + np.array([0, -.045, 0])
    fwd = nrm(np.cross(r - l, np.array([0, 1., 0])))
    if fwd[2] > 0:
        fwd = -fwd
    S = Stage()
    S.add(bl.spot(tuple(fc + fwd * .9 + np.array([-.25, .35, 0])), tuple(fc), color=(.70, .84, 1.0), power=55, angle=.55, blend=.7, radius=.05, name='i_key'))
    S.add(bl.spot(tuple(fc + fwd * .7 + np.array([.35, -.2, 0])), tuple(fc), color=(.45, .6, .85), power=8, angle=.6, blend=.8, radius=.1, name='i_fill'))
    render(os.path.join(OUT, 'c1.png'), tuple(fc + fwd * .40), tuple(fc), lens=50)
    S.done()


def c2_door(arm, shine):
    """the room door ajar: a hair-thin warm crack of light, her pale face + one hollow eye in the gap"""
    A.play(arm, 'watcher_face_close', int(os.environ.get('F2', '96')))
    l, r = eyes(shine)
    e = l if l[0] > r[0] else r             # the eye with the fewest strands across it
    S = Stage()
    dz = e[2] - .12                          # door plane just in front of her face
    gap = (e[0] - .05, e[0] + .045)
    wood = mat('i_wood', (.035, .028, .024), rough=.55)
    frame = mat('i_frame', (.05, .045, .04), rough=.5)
    S.add(bl.box('i_wall', frame, (gap[0] - .8, e[1], dz), (1.6, 3.0, .06)))
    S.add(bl.box('i_door', wood, (gap[1] + .8, e[1], dz), (1.6, 3.0, .05)))
    # door panel mouldings (subtle relief catching the cold fill)
    for k, (yy, hh) in enumerate(((e[1] + .55, .5), (e[1] - .35, .8))):
        S.add(bl.box(f'i_pan{k}', wood, (gap[1] + .42, yy, dz - .03), (.36, hh, .015)))
    # warm room light behind her, leaking through the crack
    S.add(bl.area((e[0] + .1, e[1] + .3, e[2] + 1.4), (1.2, 1.2), (e[0], e[1], e[2]), color=(1.0, .55, .22), power=120, name='i_room'))
    S.add(bl.point((e[0] - .02, e[1] + .25, e[2] + .45), color=(1.0, .5, .2), power=6, radius=.1, name='i_rim'))
    # a cold sliver on her face through the gap (from the viewer's side)
    S.add(bl.point((e[0] + .01, e[1] + .06, dz + .05), color=(.75, .86, 1.0), power=.6, radius=.01, name='i_sliver'))
    S.add(bl.area((e[0] + .5, e[1] + .4, dz - 1.2), (1.0, 1.0), (e[0] + .3, e[1], dz), color=(.35, .45, .7), power=6, name='i_fill'))
    render(os.path.join(OUT, 'c2.png'), (e[0] - .005, e[1] - .02, dz - .95), (e[0] - .005, e[1] - .02, e[2]), lens=50)
    S.done()


def c3_upside(arm, shine):
    """upside down: her face hanging into frame from the top edge, hair streaming up; deep-red underlight"""
    A.play(arm, 'watcher_face_close', int(os.environ.get('F3', '30')))
    l, r = eyes(shine)
    m = (l + r) / 2
    fc = m + np.array([0, -.04, 0])
    fwd = np.array([0, 0, -1.])
    S = Stage()
    S.add(bl.spot(tuple(fc + fwd * .8 + np.array([0, -.45, 0])), tuple(fc + np.array([0, .03, 0])), color=(.62, .78, 1.0), power=40, angle=.30, blend=.6, radius=.04, name='i_key'))
    S.add(bl.spot(tuple(fc + np.array([0, -.5, .35])), tuple(fc + np.array([0, .2, 0])), color=(1.0, .06, .04), power=30, angle=.9, blend=.8, radius=.1, name='i_red'))
    # camera rolled 180: hair (hanging down) streams up toward the top edge, chin points up
    render(os.path.join(OUT, 'c3.png'), tuple(fc + fwd * .46 + np.array([0, .01, 0])), tuple(fc + np.array([0, .0, 0])), lens=50, roll=math.pi)
    S.done()


def c4_hall(arm, shine):
    """a phone-torch cone down a black hallway, her pale figure standing in it at the far end"""
    import bpy
    A.play(arm, 'watcher_stand', 0)
    arm.location = bl.gv(0, 0, 3.0)
    bpy.context.view_layer.update()
    S = Stage()
    objs = Wt.corridor_scene()
    for o in objs:
        S.add(o)
        if o.type == 'LIGHT':
            o.data.energy *= .12
    sc = bpy.context.scene
    ob_ = sc.cycles.volume_bounces
    sc.cycles.volume_bounces = 1
    eye = (.12, 1.45, -1.3)
    tgt = (0, 1.15, 3.0)
    S.add(bl.spot((eye[0] + .05, eye[1] - .08, eye[2] + .1), tgt, color=(1.0, .86, .62), power=900, angle=.32, blend=.35, radius=.01, name='i_torch'))
    render(os.path.join(OUT, 'c4.png'), eye, (0, 1.2, 3.0), lens=55)
    sc.cycles.volume_bounces = ob_
    arm.location = bl.gv(0, 0, 0)
    S.done()


def c5_keyhole(arm, shine):
    """an old brass keyhole; her eye fills it from the other side. Two passes: the plate (transparent hole) + the eye"""
    import bpy
    hid = [o for o in bpy.context.scene.objects if o.type == 'MESH' and o.name.startswith('watcher')]
    for o in hid:
        o.hide_render = True
    S = Stage()
    brass = mat('i_brass', (.62, .42, .17), rough=.32, metal=1.0)
    wood = mat('i_wood2', (.03, .022, .018), rough=.6)
    z0 = 0.0
    # escutcheon plate: a rounded oval with a raised rim, the door wood behind; both cut by the keyhole
    bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=1.0, depth=.06, location=(0, 0, 0))
    plate = bpy.context.active_object
    plate.name = 'i_plate'
    plate.scale = (.30, .44, 1)
    plate.rotation_euler = (math.pi / 2, 0, 0)     # face -Y (blender) = toward the camera at game -Z
    plate.location = bl.gv(0, 0, z0)
    bev = plate.modifiers.new('bev', 'BEVEL')
    bev.width, bev.segments = .012, 3
    plate.data.materials.append(brass)
    S.add(plate)
    bpy.ops.mesh.primitive_torus_add(major_radius=1.0, minor_radius=.035, major_segments=96, minor_segments=12, location=(0, 0, 0))
    rim = bpy.context.active_object
    rim.name = 'i_rim'
    rim.scale = (.27, .41, 1)
    rim.rotation_euler = (math.pi / 2, 0, 0)
    rim.location = bl.gv(0, 0, z0 - .035)
    rim.data.materials.append(brass)
    S.add(rim)
    door = bl.box('i_doorw', wood, (0, 0, z0 + .06), (2.5, 2.5, .06))
    S.add(door)
    # cutter: a circle on top + a flared slot below
    bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=.072, depth=.6, location=bl.gv(0, .055, z0))
    ca = bpy.context.active_object
    ca.rotation_euler = (math.pi / 2, 0, 0)
    bpy.ops.mesh.primitive_cube_add(size=1, location=bl.gv(0, -.07, z0))
    cb = bpy.context.active_object
    cb.scale = (.055, .6, .19)            # blender (x, y=depth, z=up)
    # cone along blender z (game y): wide end at the bottom
    for o in (ca, cb):
        o.hide_render = True
    bpy.context.view_layer.update()
    for tgt in (plate, door, rim):
        for k, cu in enumerate((ca, cb)):
            md = tgt.modifiers.new(f'cut{k}', 'BOOLEAN')
            md.object = cu
            md.operation = 'DIFFERENCE'
            md.solver = 'EXACT'
    S.add(ca), S.add(cb)
    S.add(bl.area((-.55, .55, -.55), (.4, .4), (0, 0, 0), color=(1.0, .78, .5), power=9, name='i_warm'))
    S.add(bl.area((.6, -.3, -.6), (.8, .8), (0, 0, 0), color=(.35, .45, .75), power=4, name='i_cold'))
    render(os.path.join(OUT, 'c5_plate.png'), (0, 0, -.72), (0, 0, 0), lens=60, transparent=True)
    S.done()
    for o in hid:
        o.hide_render = False
    # the eye behind the hole: her right eye, very close, lit cold from the keyhole side
    A.play(arm, 'watcher_face_close', 96)
    l, r = eyes(shine)
    e = l if l[0] > r[0] else r
    S = Stage()
    S.add(bl.spot(tuple(e + np.array([.02, .08, -.5])), tuple(e), color=(.75, .86, 1.0), power=6, angle=.35, blend=.6, radius=.02, name='i_ekey'))
    render(os.path.join(OUT, 'c5_eye.png'), tuple(e + np.array([0, -.005, -.17])), tuple(e + np.array([0, -.005, 0])), lens=50)
    S.done()


def c6_hand(arm, shine, body):
    """a pale long-fingered hand curling round the edge of the door from the dark gap; deep-red light from the room"""
    import bpy
    A.play(arm, 'watcher_reach', 77)
    bpy.context.view_layer.update()
    s = os.environ.get('HAND', 'l')
    K = np.mean([bone_pos(arm, f'{f}_02_{s}') for f in ('index', 'middle', 'ring', 'pinky')], 0)
    W = bone_pos(arm, f'hand_{s}')
    El = bone_pos(arm, f'lowerarm_{s}')
    T = np.mean([bone_pos(arm, f'{f}_03_{s}', 'tail') for f in ('index', 'middle', 'ring', 'pinky')], 0)
    v = nrm(K - El)                          # from the elbow out to the knuckles: the camera looks back along it
    a = (El - W) - v * (El - W).dot(v)
    a = nrm(a) if np.linalg.norm(a) > 1e-3 else nrm(np.cross(v, [0, 1, 0]))
    ed = nrm(np.cross(v, a))
    S = Stage()
    # only her skin reads here: the gown and hair are held out (pure black)
    ho = bpy.data.materials.get('i_holdout') or bpy.data.materials.new('i_holdout')
    ho.use_nodes = True
    nt = ho.node_tree
    if 'Holdout' not in nt.nodes:
        for n_ in list(nt.nodes):
            if n_.type != 'OUTPUT_MATERIAL':
                nt.nodes.remove(n_)
        hn = nt.nodes.new('ShaderNodeHoldout')
        hn.name = 'Holdout'
        nt.links.new(hn.outputs[0], nt.nodes['Material Output'].inputs['Surface'])
    swapped = []
    for ob in bpy.context.scene.objects:
        if ob.type == 'MESH' and ob.name.startswith('watcher'):
            for sl in ob.material_slots:
                if sl.material and any(k in sl.material.name for k in ('gown', 'hair', 'strands', 'saree')):
                    swapped.append((sl, sl.material))
                    sl.material = ho
    wood = mat('i_wood3', (.10, .085, .075), rough=.4)
    th = .045
    # the door: its edge runs past the wrist, its leaf covers the arm side, its front face just behind the hand
    S.add(slab('i_door6', wood, W - v * (.03 + th / 2) + a * (.62 - .015), a, ed, v, (1.24, 2.6, th)))
    # a worn pale edge on the door leaf, right where her fingers come round it
    S.add(slab('i_edge', mat('i_edgem', (.30, .28, .26), rough=.35), W - v * (.03 + th / 2) - a * .012, a, ed, v, (.012, 2.6, th + .004)))
    S.add(bl.area(tuple(W + v * .5 + a * .5 + ed * .4), (.6, .6), tuple(W + a * .3), color=(.45, .55, .85), power=4, name='i_graze'))
    # the dark room beyond the gap: a far wall washed deep red
    S.add(slab('i_back', mat('i_backw', (.08, .02, .02), rough=.8), W - v * .9 - a * .6, a, ed, v, (2.4, 2.6, .05)))
    S.add(bl.area(tuple(W - v * .45 - a * .5), (.6, .9), tuple(W - v * .9 - a * .6), color=(1.0, .03, .02), power=10, name='i_red'))
    S.add(bl.point(tuple(W - v * .12 - a * .15), color=(1.0, .04, .02), power=1.5, radius=.05, name='i_redrim'))
    hc = (W + T) / 2
    cam = hc + v * .42 + ed * .02
    S.add(bl.spot(tuple(hc + v * .8 + ed * .25 - a * .2), tuple(hc), color=(.72, .84, 1.0), power=14, angle=.3, blend=.7, radius=.03, name='i_key'))
    K, Bd, Nd, E = hc, a, v, ed
    print('[icons] c6 K', np.round(K, 3), 'E', np.round(E, 2), 'B', np.round(Bd, 2), 'N', np.round(Nd, 2), flush=True)
    render(os.path.join(OUT, 'c6.png'), tuple(cam), tuple(hc - a * .03), lens=50, up=tuple(ed))
    for sl, m_ in swapped:
        sl.material = m_
    S.done()


def nrm(v):
    return v / np.linalg.norm(v)


if __name__ == '__main__':
    bl.reset(threads=2)
    bpy.context.scene.render.fps = A.FPS
    mh.reset_cache()
    bl.world(color=(0, 0, 0), strength=1.0)
    arm, body, hair, ctx = Wt.build('hd')
    A.attach(body, arm)
    A.attach(hair, arm)
    shine = ctx['shine']
    A.attach(shine, arm)
    need = {'watcher_face_close', 'watcher_stand', 'watcher_reach'}
    cl = [c for c in Wt.clips(ctx) + Wt.v8_clips(ctx) if c.name in need]
    A.bake_clips(arm, ctx['rig'], ctx['sp'], ctx['bind'], cl, extra_bones=[('hair_l',), ('hair_r',)])
    for i in ONLY:
        fn = {1: c1_face, 2: c2_door, 3: c3_upside, 4: c4_hall, 5: c5_keyhole, 6: c6_hand}[i]
        if i == 6:
            fn(arm, shine, body)
        else:
            fn(arm, shine)
        A.rest(arm)
