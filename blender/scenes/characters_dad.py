"""Dad (MakeHuman-based, see blender/mh.py), SKINNED + ANIMATED (blender/mh_anim.py).
Two tiers, same skeleton + clips: characters_dad.glb (light: proxy body, 512 textures) and
characters_dad_hd.glb (HD).
Nodes: `dad` = armature root (node origin at the feet, facing -Z), meshes `dad_body` and `dad_phone`
(the phone is skinned to the `phone` bone, a child of `hand_l`; its scale is keyed 1 in dad_phone and
~0 in every other clip). Bind pose = the idle stance; vertex colours are baked in it.
Clips: dad_idle, dad_walk (in place), dad_talk, dad_phone, dad_wave (one-shot) + the v8 family set from
blender/family_anim.py (dad_run, dad_sit_idle, dad_sit_eat, dad_sit_floor, dad_bed_relax, dad_lie_sleep, dad_laugh, dad_carry_bag,
dad_cook, dad_point, dad_startled_jump, dad_look_worried, dad_stand_confused, dad_run_in). Mesh `dad_props` = bag + ladle on
bones `bag`/`ladle` (children of hand_r), scale-keyed like the phone."""
import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..')); import bl
import math
import numpy as np
import mh
import mh_anim as A
import family as F
import family_anim as FA
from mh import rotm, nrm

PREV = os.path.join(os.path.dirname(__file__), '..', 'out', 'previews')
os.makedirs(PREV, exist_ok=True)
TIERS = os.environ.get('TIERS', 'light,hd').split(',')
WALK_T = 1.1          # s per cycle (two steps)
WALK_V = 1.0          # m/s: the game moves the root along its path at this speed for dad_walk at 1x
X, Y, Z = np.eye(3)


def light_rig():
    floor = bl.material('occ_floor', color=(.09, .075, .06), kind='vc')
    mh.occluder('occ_floor', (0, -.05, 0), (6, .1, 6), floor)
    mh.occluder('occ_roof', (0, 2.75, .6), (5, .08, 4.5), floor)
    bl.point((-1.25, 2.35, -1.35), color=(1.0, .62, .30), power=150, radius=.06, name='lamp_warm')
    bl.sun((.35, .9, 1.4), color=(.55, .66, .92), strength=.45, angle=.12, name='moon')
    bl.area((1.6, 1.4, 1.2), (1.2, 1.2), (0, 1.2, 0), color=(.45, .55, .8), power=6, name='sky_fill')


# ------------------------------------------------------------------ build

def build(tier):
    P = mh.build_man(tier, 'dad')
    rig = P.rig
    mh.pose_man_idle(rig)
    bind = A.snapshot(rig)
    down = P.posed()
    ymin = down['body'][:, 1].min()
    off = np.array([0, -ymin * .1 + mh.SOLE, 0])
    D_bind = {k: v.copy() for k, v in rig.fk().items()}
    st = A.Stand(P)
    armL = A.ArmPose.capture(rig, 'l', (.3, 0, -1))
    armR = A.ArmPose.capture(rig, 'r', (-.3, 0, -1))
    # --- phone pose (left hand at the ear), expressed relative to the head
    pc, L, Wd, N = mh.pose_man_phone(P)
    rig.fk()
    phone_snap = A.snapshot(rig)
    Dh = rig.D['head']
    Rh = rig.grot('hand_l')
    _, hd0, pn0 = mh.hand_rest(rig, 'l')
    inv_head = np.linalg.inv(Dh)
    ph = dict(wr=(inv_head @ np.r_[rig.gpos('hand_l'), 1])[:3], hd=Dh[:3, :3].T @ (Rh @ hd0), pn=Dh[:3, :3].T @ (Rh @ pn0),
              curls={f: [rig.R[f'{f}_0{k}_l'].copy() for k in (1, 2, 3)] for f in mh.FINGERS})
    # phone mesh carried back to the bind pose by the hand
    M = D_bind['hand_l'] @ np.linalg.inv(rig.D['hand_l'])
    c_b, L_b, W_b, N_b = M[:3, :3] @ pc + M[:3, 3], M[:3, :3] @ L, M[:3, :3] @ Wd, M[:3, :3] @ N
    A.restore(rig, bind)
    sp = A.Space(off, (0, 0, 0))
    # v8 props in the right hand (bag, ladle; see blender/family.py)
    grip = F.palm_centre(P, 'r')
    hdr, pnr, ltr = F.hand_frame(rig, 'r')
    shaft = nrm(-F.thumb_dir(rig, 'r', grip) + .35 * hdr)
    wr_r = rig.gpos('hand_r')
    extra = [('phone', 'hand_l', c_b, c_b + L_b * .8), ('bag', 'hand_r', grip, grip + np.array([0, -3.0, 0])),
             ('ladle', 'hand_r', grip, grip + shaft * 3.0)]
    arm = A.build_armature('dad', rig, sp, extra)
    names = A.bone_names(rig, extra)
    nb = len(names)
    # --- meshes in the bind pose, weighted
    objs = []
    gd = {}
    for p in P.pieces:
        a = p.asset
        g = mh.to_game(down[p.name], off=off)
        gd[p.name] = g
        o = mh.make_mesh(f'dad_{p.name}', g, a.faces, a.fuv, a.vt, p.mat)
        A.set_weights(o, A.pad_W(a.W, nb), names)
        objs.append(o)
    bodyW = A.pad_W(P.pieces[0].asset.W, nb)
    feet = bodyW[:, [names.index(b) for b in ('foot_l', 'foot_r', 'ball_l', 'ball_r')]].sum(1) > .3
    for o in mh.feet_chappals(P, gd, 'dad'):
        A.set_weights(o, A.near_W(gd['body'], bodyW, A.obj_verts_game(o), mask=feet), names)
        objs.append(o)
    body = A.finish_mesh(objs, 'dad_body', arm)
    po = mh.phone_objs(c_b, L_b, W_b, N_b, off)
    for o in po:
        A.set_weights(o, A.onehot_W(len(o.data.vertices), names, 'phone'), names)
    phone = A.finish_mesh(po, 'dad_phone', arm)
    phone.visible_shadow = False
    pr = []
    bag_m = mh.flat_material('bag_navy', (.035, .05, .11), rough=.75)
    strap_m = mh.flat_material('bag_strap', (.02, .02, .022), rough=.6)
    for k, (v, f, key) in enumerate(F.bag_mesh(grip)):
        ob = mh.make_mesh(f'dad_bag{k}', mh.to_game(v, off=off), f, mat=bag_m if key == 'bag' else strap_m, smooth=key == 'bag')
        mh._recalc(ob)
        A.set_weights(ob, A.onehot_W(len(v), names, 'bag'), names)
        pr.append(ob)
    v, f = F.ladle_mesh(grip, shaft)
    ob = mh.make_mesh('dad_ladle', mh.to_game(v, off=off), f, mat=mh.flat_material('steel', (.42, .42, .43), rough=.25))
    mh._recalc(ob)
    A.set_weights(ob, A.onehot_W(len(v), names, 'ladle'), names)
    pr.append(ob)
    props = A.finish_mesh(pr, 'dad_props', arm)
    props.visible_shadow = False
    B = np.stack([hdr, pnr, ltr], 1)
    ctx = dict(P=P, rig=rig, bind=bind, st=st, armL=armL, armR=armR, ph=ph, phone_snap=phone_snap, off=off, props=('bag', 'ladle', 'phone'),
               kind='m', ground=float(ymin - mh.SOLE * 10), ladle_local=B.T @ shaft, palm_local=B.T @ (grip - wr_r), ladle_grip=3.0 + .38 * 1.6,
               props_ob=props)
    print('[dad]', tier, 'tris body', mh.ob_tris(body), 'phone', mh.ob_tris(phone), 'bones', nb, flush=True)
    return arm, body, phone, sp, ctx


# ------------------------------------------------------------------ clips

from mh_anim import breathe, look, hips, spine


def clips(ctx):
    st, armL, armR, ph = ctx['st'], ctx['armL'], ctx['armR'], ctx['ph']
    rig0 = ctx['rig']

    def open_hand(s, k=1.0):
        return {f: A.curl_R(rig0, s, f, [x * k for x in a]) for f, a in
                (('index', (.10, .14, .08)), ('middle', (.12, .16, .1)), ('ring', (.16, .2, .12)),
                 ('pinky', (.2, .24, .14)), ('thumb', (.0, .12, .08)))}

    # ---------------- idle: weight shift + breathing + small looks (4.0 s loop)
    TI = 4.0

    def idle(rig, t):
        w = math.sin(2 * math.pi * t / TI)
        w2 = math.sin(4 * math.pi * t / TI + .6)
        hips(rig, shift=(.28 * w, -.06 * abs(w) - .02, .03 * w2), roll=.035 * w, yaw=.02 * w2)
        spine(rig, roll=-.05 * w, yaw=-.02 * w2, pitch=.01 * w2)
        breathe(rig, t, TI)
        look(rig, yaw=.10 * A.loop_noise(t, TI, 3, .5) + .04 * w, pitch=.04 * A.loop_noise(t, TI, 7, .6), roll=.03 * w)
        A.apply_arm(rig, 'l', armL.offset(d=(0, 0, .08 * w2)))
        A.apply_arm(rig, 'r', armR.offset(d=(0, 0, -.08 * w2)))
        st.legs(rig)

    # ---------------- walk: in place, 1.1 s, stride = WALK_V * WALK_T
    stride = WALK_V * WALK_T * 10

    def walk(rig, t):
        p = (t / WALK_T) % 1.0
        c, s2 = math.cos(2 * math.pi * p), math.sin(2 * math.pi * p)
        bob = -.20 * math.cos(4 * math.pi * p - .5)
        hips(rig, shift=(.16 * math.sin(2 * math.pi * p - .3), -.52 + bob, .0), yaw=-.10 * c, roll=.045 * s2, pitch=.04)
        spine(rig, yaw=.20 * c, roll=-.05 * s2, pitch=.03)
        lat, up, fw = A.chest_axes(rig, 'spine_03')
        # head stays level and looks ahead
        rig.fk()
        A.wrot(rig, 'neck_01', up, -.08 * c)
        rig.set_world('head', rotm(X, .03 + .02 * math.cos(4 * math.pi * p)) @ st.headR)
        ank, fR, bR = A.walk_feet(st, p, stride, step_w=.85, lift=.85)
        ctx.setdefault('ik_err', []).append(st.legs(rig, ank, fR, bR))
        for s, sx, arm0 in (('l', 1, armL), ('r', -1, armR)):
            q = 2 * math.pi * (p - .04) + (0 if s == 'l' else math.pi)
            fwd = -math.cos(q)                      # +1 = arm forward (opposite leg)
            a = .30 * fwd - .04
            Rx = rotm(X, -a)
            fwn = max(0, fwd)
            rel = Rx @ (arm0.rel + np.array([0, .25, .45]) * fwn)
            A.apply_arm(rig, s, A.ArmPose(rel, Rx @ arm0.hd, Rx @ arm0.pn, arm0.pole, arm0.curls))

    # ---------------- talk: gestures + nods (4.8 s loop)
    TT = 4.8
    gR1 = A.ArmPose((-.85, -3.0, 2.5), nrm((-.25, -.2, 1)), nrm((.35, 1, .1)), (-.4, -.6, -1), open_hand('r'))
    gR2 = A.ArmPose((-1.55, -3.2, 2.1), nrm((-.65, -.15, 1)), nrm((.05, 1, .15)), (-.5, -.6, -1), open_hand('r', .6))
    gL1 = A.ArmPose((.8, -3.5, 2.0), nrm((.3, -.25, 1)), nrm((-.35, 1, .1)), (.4, -.6, -1), open_hand('l'))
    rest_R = armR.offset(d=(0, .15, .25))
    rest_L = armL.offset(d=(0, .1, .2))

    def talk(rig, t):
        w = math.sin(2 * math.pi * t / TT)
        hips(rig, shift=(.15 * w, -.03, 0), roll=.02 * w)
        spine(rig, roll=-.03 * w, yaw=A.keys(t, [(0, 0), (1.2, -.06), (2.4, .02), (3.4, .07), (4.2, 0)], TT))
        breathe(rig, t, TT / 2, .7)
        nod = A.keys(t, [(0, 0), (.55, .02), (.75, .12), (1.0, .02), (1.45, .10), (1.75, 0), (2.3, .08), (2.6, -.02),
                         (3.3, .09), (3.6, 0), (4.3, .03)], TT)
        yaw = A.keys(t, [(0, 0), (1.0, -.08), (2.2, .05), (3.0, .10), (4.0, -.02)], TT)
        look(rig, yaw=yaw, pitch=nod, roll=.04 * w)
        A.apply_arm(rig, 'r', A.arm_keys(t, [(0, armR), (.5, rest_R), (.9, gR1), (1.5, gR2), (2.05, gR1), (2.7, rest_R),
                                              (3.4, gR1.offset(d=(0, -.2, -.2))), (4.2, armR)], TT))
        A.apply_arm(rig, 'l', A.arm_keys(t, [(0, armL), (1.0, rest_L), (2.4, rest_L), (2.9, gL1), (3.6, gL1.offset(d=(.3, .1, .1))),
                                              (4.3, armL)], TT))
        st.legs(rig)

    # ---------------- phone: hand at the ear, anxious weight shifts, turning, a small step out and back (4.0 s)
    TP = 4.0
    psnap = ctx['phone_snap']
    gRp = A.ArmPose((-1.2, -2.6, 2.2), nrm((-.4, .1, 1)), nrm((.2, 1, .2)), (-.5, -.6, -1), open_hand('r', .8))

    def phone(rig, t):
        A.restore(rig, psnap)
        w = math.sin(2 * math.pi * t / TP)
        turn = A.keys(t, [(0, 0), (.8, 0), (1.3, -.22), (2.6, -.22), (3.1, 0)], TP)
        hips(rig, shift=(.22 * w, -.08 + -.04 * abs(w), 0), roll=.03 * w, yaw=turn * .6)
        spine(rig, roll=-.04 * w, yaw=turn * .4 + .04 * A.loop_noise(t, TP, 5, .7), pitch=.03)
        breathe(rig, t, TP / 2, 1.2)
        look(rig, yaw=.12 * A.loop_noise(t, TP, 11, .5), pitch=.10 + .05 * A.loop_noise(t, TP, 13, .6), roll=.08)
        rig.fk()
        Dh = rig.D['head']
        sh = rig.gpos('upperarm_l')
        for f, Rs in ph['curls'].items():
            for k, R in enumerate(Rs):
                rig.R[f'{f}_0{k + 1}_l'] = R.copy()
        mh.ik_arm(rig, 'l', Dh[:3, :3] @ ph['wr'] + Dh[:3, 3], (.55, -1, .45), Dh[:3, :3] @ ph['hd'], Dh[:3, :3] @ ph['pn'], twist_share=.55)
        A.apply_arm(rig, 'r', A.arm_keys(t, [(0, armR), (1.6, armR), (2.0, gRp), (2.35, gRp.offset(d=(-.2, -.4, .2))),
                                              (2.8, armR.offset(d=(0, 0, .2))), (3.4, armR)], TP))
        # feet: the right foot steps out and turns with the body, then back
        ank, fR = dict(st.ank), dict(st.footR)
        k_out = A.keys(t, [(0, 0), (.9, 0), (1.35, 1), (2.6, 1), (3.05, 0)], TP)
        lift = .5 * math.sin(math.pi * min(1, max(0, (t - .9) / .45))) + .5 * math.sin(math.pi * min(1, max(0, (t - 2.6) / .45)))
        Ry = rotm(Y, -.35 * k_out)
        ank['r'] = st.ank['r'] + np.array([-.55, lift, .9]) * k_out + np.array([0, lift * (1 - k_out), 0])
        fR['r'] = Ry @ st.footR['r']
        st.legs(rig, ank, fR)

    # ---------------- wave: Indian "come here" beckon, palm down, fingers scooping (one-shot 2.8 s)
    TW = 2.8
    up = A.ArmPose((-1.0, -.6, 4.4), nrm((-.15, -.05, 1)), nrm((.1, -1, 0)), (-.6, -.7, -.6), open_hand('r', .5))

    def wave(rig, t):
        k = A.keys(t, [(0, 0), (.45, 1), (2.2, 1), (2.8, 0)])
        spine(rig, yaw=-.08 * k, pitch=-.02 * k)
        hips(rig, shift=(-.1 * k, -.02 * k, 0))
        look(rig, yaw=-.12 * k, pitch=-.04 * k + .06 * A.keys(t, [(0, 0), (.4, 1), (.7, 0), (1.3, 1), (1.6, 0)]))
        breathe(rig, t, TW, .6)
        # beckon cycles: fingers curl in + wrist flexes down, 3 times between 0.5 and 2.1 s
        b = 0.0
        if .5 < t < 2.15:
            b = .5 - .5 * math.cos(2 * math.pi * (t - .5) / .55)
        pose = up.offset(rot=rotm(X, .55 * b), curls={f: A.curl_R(rig0, 'r', f, (.25 + 1.0 * b, .35 + .9 * b, .2 + .6 * b))
                                                     for f in ('index', 'middle', 'ring', 'pinky')})
        A.apply_arm(rig, 'r', A.blend_arm(armR, pose, k))
        A.apply_arm(rig, 'l', armL)
        st.legs(rig)

    def phone_scale(name):
        return lambda t, rig=None: {'phone': 1.0 if name == 'dad_phone' else .001, 'bag': .001, 'ladle': .001}

    out = [A.Clip('dad_idle', TI, idle), A.Clip('dad_walk', WALK_T, walk), A.Clip('dad_talk', TT, talk),
           A.Clip('dad_phone', TP, phone), A.Clip('dad_wave', TW, wave, loop=False)]
    for c in out:
        c.extra = phone_scale(c.name)
    return out


# ------------------------------------------------------------------ previews

def previews(arm, tier):
    import bpy
    tag = '' if tier == 'hd' else '_light'
    views = {'front': ((.9, 1.35, -2.6), (0, .95, 0)), 'side': ((-2.8, 1.2, -.3), (0, .9, 0))}
    for clip, n in (('dad_idle', 6), ('dad_walk', 8), ('dad_talk', 8), ('dad_phone', 8), ('dad_wave', 8)):
        for v, (e, l) in views.items():
            if clip in ('dad_idle',) and v == 'side':
                continue
            A.clip_strip(os.path.join(PREV, f'anim_{clip}_{v}{tag}.png'), arm, clip, n, e, l, res=(200, 340), samples=8, lens=32)


def run(tier):
    import bpy
    bl.reset(threads=2)
    bpy.context.scene.render.fps = A.FPS
    mh.reset_cache()
    bl.world(color=(.012, .018, .034), strength=1.0)
    arm, body, phone, sp, ctx = build(tier)
    light_rig()
    A.attach(body, arm)
    A.attach(phone, arm)
    A.attach(ctx['props_ob'], arm)
    if os.environ.get('NOBAKE') != '1':
        A.bake_vc_two([body, phone, ctx['props_ob']], arm)
    cl = clips(ctx)
    A.restore(ctx['rig'], ctx['bind'])
    FA.SPEED.clear()
    fam = FA.family_clips(ctx, 'dad', skip=('idle', 'walk', 'talk', 'wave'))
    rep = A.bake_clips(arm, ctx['rig'], sp, ctx['bind'], cl + fam, extra_bones=[('phone',), ('bag',), ('ladle',)])
    if ctx.get('ik_err'):
        print('[dad] walk leg IK max miss (dm):', round(max(ctx['ik_err']), 3), flush=True)
    if os.environ.get('NOPREV') != '1' and (tier == 'hd' or os.environ.get('PREV_LIGHT') == '1'):
        previews(arm, tier)
    if os.environ.get('NOEXPORT') == '1':
        return
    if os.environ.get('NOPREV') != '1' and (tier == 'hd' or os.environ.get('PREV_LIGHT') == '1'):
        sys.path.insert(0, os.path.dirname(__file__))
        import characters_family as CF
        CF.turnaround('dad', arm, '' if tier == 'hd' else '_light')
        CF.contact_sheet('dad', arm, fam, '' if tier == 'hd' else '_light')
    man = dict(speeds=dict(FA.SPEED, dad_walk=WALK_V), run_in_dist=round(ctx.get('run_in_dist', 0), 3),
               seat=dict(chair_seat_y=ctx.get('seat_h', FA.SEAT_H), chair_hip_z=FA.SEAT_Z))
    p = A.export('characters_dad', tier, [arm], extra_manifest=man)
    print('[dad] stats', tier, A.glb_stats(p), flush=True)


if __name__ == '__main__':
    for t in TIERS:
        run(t)
