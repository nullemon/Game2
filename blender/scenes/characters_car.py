"""Mum (passenger, saree) and the driver (Dad's body) seated in the car, SKINNED + ANIMATED
(MakeHuman-based, blender/mh.py + blender/mh_anim.py). Two tiers, same skeletons + clips:
characters_car.glb (light) / characters_car_hd.glb (HD).
Nodes (armature roots, car-local like world.js carBuild): `mum` at (-.48,.246,-.366), `driver` at
(.48,.246,-.366); meshes `mum_body`, `driver_body`. Bind pose = the seated pose (vertex colours baked in it).
Clips: mum_idle, mum_talk (head turns to the driver, right-hand gesture), driver_drive (hands on the rim,
small steering + glances), driver_talk (glances at Mum, nods, right hand off the wheel for a gesture).
Both skeletons use the same bone names; three.js GLTFLoader makes the second set unique (head_1, ...)."""
import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..')); import bl
import math
import bpy
import numpy as np
import mh
import mh_anim as A
from mh import rotm, nrm
from mh_anim import breathe, look, hips, spine

PREV = os.path.join(os.path.dirname(__file__), '..', 'out', 'previews')
os.makedirs(PREV, exist_ok=True)
TIERS = os.environ.get('TIERS', 'light,hd').split(',')
CAR = os.path.join(os.path.dirname(__file__), '..', '..', 'game', 'assets', 'baked', 'car.glb')
X, Y, Z = np.eye(3)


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


# ------------------------------------------------------------------ build

def weighted_pieces(P, pos, goff, tag, names):
    nb = len(names)
    objs, gp = [], {}
    for p in P.pieces:
        a = p.asset
        g = mh.to_game(pos[p.name], off=goff)
        gp[p.name] = g
        o = mh.make_mesh(f'{tag}_{p.name}', g, a.faces, a.fuv, a.vt, p.mat)
        if p.name == 'clothes' and tag == 'mum':
            mh._recalc(o)          # the generated saree skirt: outward normals (else the bake sees its inside)
        A.set_weights(o, A.pad_W(a.W, nb), names)
        objs.append(o)
    bodyW = A.pad_W(P.pieces[0].asset.W, nb)
    feet = bodyW[:, [names.index(b) for b in ('foot_l', 'foot_r', 'ball_l', 'ball_r')]].sum(1) > .3
    for o in mh.feet_chappals(P, gp, tag, floor=gp['body'][:, 1].min() - mh.SOLE):
        A.set_weights(o, A.near_W(gp['body'], bodyW, A.obj_verts_game(o), mask=feet), names)
        objs.append(o)
    return objs, gp, bodyW


def build_mum(tier):
    P = mh.build_woman(tier, 'mum')
    rig = P.rig
    off = mh.pose_mum(P)
    rig.fk()
    bind = A.snapshot(rig)
    pos = P.posed()
    surf = mh.fix_skirt(P, pos)
    h = P.h
    full = rig.skin(h.co, rig.W)
    tw = rig.W[:, [rig.bi[b] for b in ('pelvis', 'spine_01', 'spine_02', 'spine_03', 'neck_01', 'clavicle_l', 'clavicle_r')]].sum(1)
    tf = [f for i in h.body_faces for f in [h.base['faces'][i]] if (tw[f] > .6).all()]
    torso = mh.Surf(full, tf)
    pv, pf, pfu, puv = mh.build_pallu(rig, surf, torso=torso)
    goff = off + np.array(mh.MUM_AT)
    sp = A.Space(goff, mh.MUM_AT)
    arm = A.build_armature('mum', rig, sp)
    names = A.bone_names(rig)
    nb = len(names)
    objs, gp, bodyW = weighted_pieces(P, pos, goff, 'mum', names)
    fullW = A.pad_W(rig.W, nb)
    o = mh.make_mesh('mum_pallu', mh.to_game(pv, off=goff), pf, pfu, puv, P.saree_mat)
    A.set_weights(o, A.near_W(full, fullW, pv, k=8, mask=tw > .6), names)
    objs.append(o)
    for s in ('l', 'r'):
        w = rig.gpos('hand_' + s)
        el = rig.gpos('lowerarm_' + s)
        ax = nrm(w - el)
        for k, (col, rr) in enumerate((('gold', .30), ('red', .31), ('gold', .32))):
            m = P.gold if col == 'gold' else mh.flat_material('bangle_red', (.33, .03, .03), rough=.3)
            v, f = mh.ring_mesh(w - ax * (.25 + .09 * k), ax, rr, .025)
            ob = mh.make_mesh(f'mum_bangle{s}{k}', mh.to_game(v, off=goff), f, mat=m)
            A.set_weights(ob, A.onehot_W(len(v), names, 'lowerarm_' + s), names)
            objs.append(ob)
    body = A.finish_mesh(objs, 'mum_body', arm)
    print('[car] mum', tier, 'tris', mh.ob_tris(body), flush=True)
    return dict(P=P, rig=rig, bind=bind, sp=sp, arm=arm, body=body, off=off)


def build_driver(tier):
    P = mh.build_man(tier, 'drv')
    rig = P.rig
    off = mh.pose_driver(P)
    rig.fk()
    bind = A.snapshot(rig)
    pos = P.posed()
    goff = off + np.array(mh.DRV_AT)
    sp = A.Space(goff, mh.DRV_AT)
    arm = A.build_armature('driver', rig, sp)
    names = A.bone_names(rig)
    objs, gp, bodyW = weighted_pieces(P, pos, goff, 'driver', names)
    body = A.finish_mesh(objs, 'driver_body', arm)
    print('[car] driver', tier, 'tris', mh.ob_tris(body), flush=True)
    return dict(P=P, rig=rig, bind=bind, sp=sp, arm=arm, body=body, off=off)


# ------------------------------------------------------------------ clips

def open_hand(rig, s, k=1.0):
    return {f: A.curl_R(rig, s, f, [x * k for x in a]) for f, a in
            (('index', (.10, .14, .08)), ('middle', (.12, .16, .1)), ('ring', (.16, .2, .12)),
             ('pinky', (.2, .24, .14)), ('thumb', (.0, .12, .08)))}


def mum_clips(M):
    rig0 = M['rig']
    poles = {'l': np.array([.9, -.3, -1]), 'r': np.array([-.9, -.3, -1])}
    rest_w = {s: A.arm_world(rig0, s, poles[s]) for s in 'lr'}
    restc = {s: A.ArmPose.capture(rig0, s, poles[s]) for s in 'lr'}
    # right hand gesture (chest frame): lifted off the lap, palm up, opening toward the driver
    gest = A.ArmPose(restc['r'].rel + np.array([.55, 1.5, .9]), nrm((.3, .15, 1)), nrm((-.35, 1, .15)), poles['r'], open_hand(rig0, 'r'))
    gest2 = gest.offset(d=(-.35, .25, .15), rot=rotm(Z, -.25))

    def hands(rig, kR=0.0, g=None):
        for s in 'lr':
            Aw = rest_w[s]
            if s == 'r' and kR > 0:
                Aw = A.blend_arm(rest_w['r'], A.to_world(rig, 'r', g), kR)
            A.apply_world(rig, s, Aw)

    TI = 6.0

    def idle(rig, t):
        sway = .012 * math.sin(2 * math.pi * t / TI * 2) + .008 * A.loop_noise(t, TI, 2, 1.3)
        spine(rig, roll=sway, pitch=.01 * A.loop_noise(t, TI, 4, .5))
        breathe(rig, t, TI / 1.5, 1.0)
        out = A.keys(t, [(0, 0), (1.6, 0), (2.3, 1), (3.7, 1), (4.5, 0)], TI)     # uneasy look out of her window
        look(rig, yaw=.62 * out + .05 * A.loop_noise(t, TI, 9, .5), pitch=-.05 * out + .03 * A.loop_noise(t, TI, 5, .4),
             roll=.04 * out, neck_share=.45)
        spine(rig, yaw=.10 * out, share=(0, .3, .7))
        hands(rig)

    TT = 4.4

    def talk(rig, t):
        turn = A.keys(t, [(0, .75), (2.0, .8), (3.4, .65)], TT) * 1.35
        spine(rig, yaw=-.14 * turn, roll=.01 * math.sin(2 * math.pi * t / TT), share=(0, .3, .7))
        breathe(rig, t, TT / 1.5, 1.2)
        nod = A.keys(t, [(0, 0), (.5, .08), (.8, 0), (1.6, .1), (1.9, .01), (2.8, .06), (3.1, -.02), (3.8, .04)], TT)
        look(rig, yaw=-.52 * turn, pitch=nod - .02, roll=-.05 * turn, neck_share=.45)
        kR = A.keys(t, [(0, 0), (.6, 0), (1.1, 1), (2.6, 1), (3.3, 0)], TT)
        g = A.arm_keys(t, [(0, gest), (1.1, gest), (1.8, gest2), (2.5, gest)], TT)
        hands(rig, kR, g)

    return [A.Clip('mum_idle', TI, idle), A.Clip('mum_talk', TT, talk)]


def driver_clips(D, qa):
    P, off = D['P'], D['off']
    rig0 = D['rig']
    body = P.pieces[0].asset
    hsel = {s: body.W[:, [rig0.bi[b] for b in rig0.order if b.endswith('_' + s) and
                           b.split('_')[0] in ('hand', 'index', 'middle', 'ring', 'pinky', 'thumb')]].sum(1) > .3 for s in 'lr'}
    poleR = np.array([-1.0, -.8, -.4])
    Mh = lambda v: np.array([-v[0], v[1], -v[2]])
    # gesture target in driver-node-local game coords: above the wheel hub, palm up, open toward Mum
    gest_w = dict(wr=mh.to_mh(np.array([.03, 1.10, -.29]), off), hd=Mh(nrm(np.array([-.55, .2, -1]))),
                  pn=Mh(nrm(np.array([-.4, 1, .15]))))

    def rim_check(rig, sides='lr'):
        rig.fk()
        for s in sides:
            hv = mh.to_game(rig.skin(body.v[hsel[s]], body.W[hsel[s]]), off=off)
            qa.append(float(mh.rim_dist(hv).min()))

    def steer_of(t, T):
        return .045 * math.sin(2 * math.pi * t / T) + .02 * math.sin(4 * math.pi * t / T + 1.1)

    TD = 6.0

    def drive(rig, t):
        spine(rig, roll=.012 * math.sin(2 * math.pi * t / TD * 2), pitch=.008 * A.loop_noise(t, TD, 3, .6))
        breathe(rig, t, TD / 1.5, .8)
        mirror = A.keys(t, [(0, 0), (1.9, 0), (2.25, 1), (2.9, 1), (3.25, 0)], TD)
        side = A.keys(t, [(0, 0), (4.1, 0), (4.45, 1), (4.9, 1), (5.3, 0)], TD)
        look(rig, yaw=.42 * mirror - .55 * side + .04 * A.loop_noise(t, TD, 6, .5),
             pitch=-.16 * mirror + .02 * A.loop_noise(t, TD, 8, .5), neck_share=.4)
        mh.grip_wheel(P, off, steer_of(t, TD), iters=3)
        rim_check(rig)

    TT = 4.4

    def talk(rig, t):
        spine(rig, roll=.01 * math.sin(2 * math.pi * t / TT), yaw=.05 * A.keys(t, [(0, 0), (1.0, 1), (2.6, 1), (3.4, 0)], TT))
        breathe(rig, t, TT / 1.5, 1.0)
        at_mum = A.keys(t, [(0, 0), (.4, 1), (1.3, 1), (1.7, .1), (2.6, .1), (3.0, .9), (3.7, .9), (4.1, 0)], TT)
        nod = A.keys(t, [(0, 0), (.7, .09), (1.0, 0), (2.0, .06), (2.3, 0), (3.3, .08), (3.6, 0)], TT)
        look(rig, yaw=.50 * at_mum, pitch=nod, roll=.03 * at_mum, neck_share=.4)
        mh.grip_wheel(P, off, steer_of(t, TT) * .5, iters=3)
        rim_check(rig, 'l')
        kR = A.keys(t, [(0, 0), (1.5, 0), (1.85, .25), (2.1, 1), (2.9, 1), (3.25, .25), (3.55, 0)], TT)
        if kR > 0:
            grip = A.arm_world(rig, 'r', poleR)
            # leave the rim toward the driver first (never through the wheel)
            g = A.ArmPose(gest_w['wr'], gest_w['hd'], gest_w['pn'], np.array([-1, -.8, -.5]), open_hand(rig, 'r', .8))
            lifted = A.ArmPose(grip.rel + np.array([-.1, .25, -.9]), grip.hd, grip.pn, grip.pole, open_hand(rig, 'r', 1.4))
            if kR < .25:
                Aw = A.blend_arm(grip, lifted, kR / .25)
            else:
                Aw = A.blend_arm(lifted, g, (kR - .25) / .75)
            A.apply_world(rig, 'r', Aw)
        else:
            rim_check(rig, 'r')

    return [A.Clip('driver_drive', TD, drive), A.Clip('driver_talk', TT, talk)], steer_of


# ------------------------------------------------------------------ previews

def previews(M, D, tier):
    tag = '' if tier == 'hd' else '_light'
    hide_d = tuple(o.name for o in (D['arm'], D['body']))
    hide_m = tuple(o.name for o in (M['arm'], M['body']))
    for clip, n in (('mum_idle', 7), ('mum_talk', 7)):
        A.clip_strip(os.path.join(PREV, f'anim_{clip}_front{tag}.png'), M['arm'], clip, n, (-.3, 1.45, -1.5), (-.48, 1.1, -.35),
                     hide=hide_d, res=(220, 300), samples=8, lens=30)
    for clip, n in (('driver_drive', 7), ('driver_talk', 7)):
        A.clip_strip(os.path.join(PREV, f'anim_{clip}_front{tag}.png'), D['arm'], clip, n, (.3, 1.45, -1.5), (.48, 1.1, -.35),
                     hide=hide_m, res=(220, 300), samples=8, lens=30)
        A.clip_strip(os.path.join(PREV, f'anim_{clip}_hands{tag}.png'), D['arm'], clip, n, (.2, 1.3, -1.25), (.49, 1.02, -.75),
                     hide=hide_m, res=(220, 220), samples=8, lens=40)


def run(tier):
    bl.reset(threads=2)
    bpy.context.scene.render.fps = A.FPS
    mh.reset_cache()
    bl.world(color=(.010, .014, .026), strength=1.0)
    M = build_mum(tier)
    D = build_driver(tier)
    light_rig()
    wheel_occluder()
    for C in (M, D):
        A.attach(C['body'], C['arm'])
    if os.environ.get('NOBAKE') != '1':
        A.bake_vc([M['body'], D['body']])
    qa = []
    rep = A.bake_clips(M['arm'], M['rig'], M['sp'], M['bind'], mum_clips(M))
    dcl, steer = driver_clips(D, qa)
    rep.update(A.bake_clips(D['arm'], D['rig'], D['sp'], D['bind'], dcl))
    print(f'[car] driver hands: min distance of hand skin from the rim centre-line over all frames: '
          f'{min(qa) * 100:.1f} cm (rim tube radius {mh.RIM_R * 100:.1f} cm)', flush=True)
    print('[car] driver_drive steering (rad) at 0,1,..6 s:', [round(steer(t, 6.0), 3) for t in range(7)], flush=True)
    if os.environ.get('NOPREV') != '1' and (tier == 'hd' or os.environ.get('PREV_LIGHT') == '1'):
        previews(M, D, tier)
    if os.environ.get('NOEXPORT') == '1':
        return
    p = A.export('characters_car', tier, [M['arm'], D['arm']])
    print('[car] stats', tier, A.glb_stats(p), flush=True)


if __name__ == '__main__':
    for t in TIERS:
        run(t)
