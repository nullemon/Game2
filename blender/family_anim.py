"""Shared clip library for the v8 family (and Dad): one set of procedural clips for any standing MakeHuman character
built by blender/family.py or characters_dad.py (same game-engine skeleton + `jaw`, extra prop bones `bag`/`ladle`).

Conventions (node = armature root at the bind feet, facing -Z in game; the game moves/turns the node):
  * in-place locomotion: <p>_walk, <p>_run, <p>_carry_bag loop in place; the game moves the root at the speed in SPEED.
  * <p>_run_in is a one-shot with ROOT MOTION: it starts RUN_IN_DIST m behind the node (+Z) and ends standing at the
    node, panting. Place the node where they should stop, facing the way they run.
  * chair clips (<p>_sit_idle, <p>_sit_eat): seat top at node-local y=SEAT_H, the hips over node z=+SEAT_Z (chair seat
    centre ~ (0, .46, +.12)); the table edge for sit_eat at z≈-.25, plate centre (≈+.07, .76, -.42).
  * <p>_sit_floor: cross-legged ON the node's floor (y=0). <p>_bed_relax: sitting on a bed/mattress top = node y=0,
    hips at node z=0, legs out toward -Z, reclined against a pillow/headboard at z≈+.35.
  * <p>_lie_sleep: on the back on a mattress whose top is node y=0, pelvis at z=0, head toward +Z (~+.75 m), feet -Z.
  * <p>_cook: stove pot centre at node (+.08, .95, -.45) (stirring with a steel ladle in the right hand).
  * one-shots (play once, clamp): <p>_wave, <p>_startled_jump (root ends .25 m back, +Z), <p>_run_in.
MH space: dm, +Y up, +Z = the character's forward, +X = her/his LEFT (game x = -MH x)."""
import math
import numpy as np
import mh
import mh_anim as A
from mh import rotm, nrm, frame, two_bone
from mh_anim import breathe, look, hips, spine

X, Y, Z = np.eye(3)
SEAT_H = .46          # m: chair seat top
SEAT_Z = .10          # m: hip joints behind the node (+Z) when seated on the chair
RUN_IN_DIST = 3.2     # m: run_in starts this far behind the node
SPEED = {}            # filled per clip name: m/s root speed for in-place loops


def fr(x):
    """durations on whole frames (loops close exactly)"""
    return round(x * A.FPS) / A.FPS


def jaw(rig, a):
    rig.fk()
    lat, up, fw = A.chest_axes(rig, 'head')
    A.wrot(rig, 'jaw', lat, a)


def ik_leg_pole(rig, s, ankle, foot_R, pole, maxext=.999):
    """A.ik_leg with an explicit knee pole direction (MH world)"""
    rig.fk()
    H0, K0, A0 = rig.head['thigh_' + s], rig.head['calf_' + s], rig.head['foot_' + s]
    a, b = np.linalg.norm(K0 - H0), np.linalg.norm(A0 - K0)
    hip = rig.gpos('thigh_' + s)
    knee, ank = two_bone(hip, ankle, a, b, np.asarray(pole, float), maxext)
    au0, af0 = K0 - H0, A0 - K0
    au1, af1 = knee - hip, ank - knee
    h0 = np.array([1., 0, 0])
    c = np.cross(au1, af1)
    if np.linalg.norm(c) < 1e-6:
        c = np.cross(au1, pole)
    h1 = nrm(c)
    rig.set_world('thigh_' + s, frame(au1, h1) @ frame(au0, h0).T)
    rig.set_world('calf_' + s, frame(af1, h1) @ frame(af0, h0).T)
    rig.set_world('foot_' + s, foot_R)
    return np.linalg.norm(ank - ankle)


def snap(rig):
    return {k: v.copy() for k, v in rig.R.items()}, rig.T.copy()


def put(rig, p):
    rig.R = {k: v.copy() for k, v in p[0].items()}
    rig.T = p[1].copy()
    rig.fk()


def mix(rig, pa, pb, w):
    """blend two full poses (local rotations slerped, root translation lerped)"""
    w = min(max(w, 0.0), 1.0)
    if w <= 0:
        return put(rig, pa)
    if w >= 1:
        return put(rig, pb)
    rig.R = {k: A.slerp_m(pa[0][k], pb[0][k], w) for k in pa[0]}
    rig.T = pa[1] * (1 - w) + pb[1] * w
    rig.fk()


class Kit:
    """per-character references (bind pose) shared by the clips"""

    def __init__(self, ctx):
        self.ctx = ctx
        self.P, self.rig, self.bind = ctx['P'], ctx['rig'], ctx['bind']
        self.fem = ctx.get('kind') == 'f'
        self.saree = ctx.get('saree', False)
        rig = self.rig
        A.restore(rig, self.bind)
        self.st = ctx.get('st') or A.Stand(self.P)
        self.armL = ctx.get('armL') or A.ArmPose.capture(rig, 'l', (.3, 0, -1))
        self.armR = ctx.get('armR') or A.ArmPose.capture(rig, 'r', (-.3, 0, -1))
        self.ground = ctx['ground']          # MH y of the game floor
        # measurements on the full base mesh (identical for both tiers, incl. parts hidden under clothes)
        h = self.P.h
        ids = h.group_verts('body')
        self.bv, self.bW = h.co[ids], rig.W[ids]
        bsum = lambda names: self.bW[:, [rig.bi[x] for x in names]].sum(1)
        self.m_seat = bsum(['pelvis', 'thigh_l', 'thigh_r']) > .5
        self.m_butt = bsum(['pelvis']) > .45
        self.m_feet = bsum(['foot_l', 'foot_r', 'ball_l', 'ball_r']) > .5
        self.m_torso = bsum(['pelvis', 'spine_01', 'spine_02', 'spine_03']) > .5
        self.m_back = bsum(['pelvis', 'spine_01', 'spine_02', 'spine_03', 'neck_01', 'head', 'clavicle_l', 'clavicle_r']) > .5
        self.mouth_rest = self._mouth()
        self.arm_len = (np.linalg.norm(rig.head['lowerarm_r'] - rig.head['upperarm_r']) +
                        np.linalg.norm(rig.head['hand_r'] - rig.head['lowerarm_r']))
        self.cache = {}

    def _mouth(self):
        h = self.P.h
        b = h.base['v']
        i = int(np.argmin(np.linalg.norm(b - np.array([0, 6.66, 1.45]), axis=1)))
        return h.co[i].copy()

    def mouth(self, rig):
        rig.fk()
        D = rig.D['head']
        return D[:3, :3] @ self.mouth_rest + D[:3, 3]

    def skin_sel(self, rig, m):
        rig.fk()
        return rig.skin(self.bv[m], self.bW[m])

    def open_hand(self, s, k=1.0):
        rig = self.rig
        return {f: A.curl_R(rig, s, f, [x * k for x in a]) for f, a in
                (('index', (.10, .14, .08)), ('middle', (.12, .16, .1)), ('ring', (.16, .2, .12)),
                 ('pinky', (.2, .24, .14)), ('thumb', (.0, .12, .08)))}

    def fist(self, s, k=1.0):
        rig = self.rig
        return {f: A.curl_R(rig, s, f, [x * k for x in a]) for f, a in
                (('index', (.95, 1.25, .8)), ('middle', (1.0, 1.3, .8)), ('ring', (1.05, 1.3, .8)),
                 ('pinky', (1.1, 1.3, .8)), ('thumb', (.25, .5, .45)))}

    def point_hand(self, s):
        rig = self.rig
        c = self.fist(s)
        c['index'] = A.curl_R(rig, s, 'index', (.02, .04, .02))
        c['thumb'] = A.curl_R(rig, s, 'thumb', (.3, .35, .2))
        return c

    def grip(self, s, k=1.0):
        rig = self.rig
        return {f: A.curl_R(rig, s, f, [x * k for x in a]) for f, a in
                (('index', (.8, 1.0, .7)), ('middle', (.85, 1.05, .7)), ('ring', (.9, 1.05, .7)),
                 ('pinky', (.95, 1.05, .7)), ('thumb', (.3, .45, .35)))}

    # ---------------------------------------------------------- seated (chair)
    def legs_sit(self, rig, a, shin=.15, spread=.07, splay=.06):
        for s, sx in (('l', 1), ('r', -1)):
            rig.R['thigh_' + s] = rotm(Z, sx * spread) @ rotm(X, -a)
            rig.R['calf_' + s] = rotm(X, a - shin)
            rig.R['foot_' + s] = rotm(Y, sx * splay) @ rotm(X, shin)
            rig.R['ball_' + s] = np.eye(3)
        rig.fk()

    def chair(self, rig, lean=.05):
        """put the rig (restored to bind) into the chair pose: legs + root translation. returns nothing."""
        key = ('chair', round(lean, 3))
        if key not in self.cache:
            best = None
            seat = (SEAT_H - mh.SOLE * 0) * 10
            # thighs level (1.48 rad), feet flat on the floor; the seat height follows from the legs. Short legs (seat
            # below MIN_SEAT): the buttocks go to MIN_SEAT and the thighs slope down until the feet reach the floor.
            MIN_SEAT = 4.0
            def meas(a):
                A.restore(rig, self.bind)
                self.legs_sit(rig, a)
                A.wrot(rig, 'spine_01', X, -lean)
                v = self.skin_sel(rig, self.m_butt | self.m_feet)
                ms = self.m_butt[self.m_butt | self.m_feet]
                return v[ms][:, 1].min(), v[~ms][:, 1].min()
            a = 1.48
            butt, foot = meas(a)
            dy = self.ground + mh.SOLE * 10 - foot
            if butt + dy - self.ground < MIN_SEAT:
                best = None
                for a_ in np.linspace(1.48, 1.0, 25):
                    b_, f_ = meas(a_)
                    d_ = self.ground + MIN_SEAT - b_
                    hover = f_ + d_ - (self.ground + mh.SOLE * 10)
                    if best is None or abs(hover) < abs(best[0]):
                        best = (hover, a_, b_, d_)
                    if hover <= .05:
                        break
                hover, a, butt, dy = best
            A.restore(rig, self.bind)
            self.legs_sit(rig, a)
            hip = (rig.gpos('thigh_l') + rig.gpos('thigh_r')) / 2
            T = np.array([0, dy, -SEAT_Z * 10 - hip[2]])
            self.cache[key] = (a, T)
            self.seat_h = (butt + dy - self.ground) / 10
            self.ctx['seat_h'] = round(float(self.seat_h), 3)
            print(f'[fam] chair: thigh pitch {a:.2f}, seat (lowest buttock) at {self.seat_h:.3f} m', flush=True)
        a, T = self.cache[key]
        self.legs_sit(rig, a)
        rig.T = rig.T + T
        rig.fk()
        A.wrot(rig, 'spine_01', X, -lean)

    def hands_on_thighs(self, rig, k=.6, sides='lr', lift=0.0):
        """palms down on the thighs (k = fraction hip->knee)"""
        rig.fk()
        for s, sx in (('l', 1), ('r', -1)):
            if s not in sides:
                continue
            hip, knee = rig.gpos('thigh_' + s), rig.gpos('calf_' + s)
            q = hip + (knee - hip) * k
            hd = nrm(np.array([-sx * .25, -.15, 1.0]))
            pn = nrm(np.array([sx * .15, -1, .05]))
            wr = q + np.array([sx * .15, .95 + lift, -.75])
            A.apply_world(rig, s, A.ArmPose(wr, hd, pn, np.array([sx * .9, -.3, -1]), self.open_hand(s, 1.6)))

    # ---------------------------------------------------------- generic root fits
    def lift_to(self, rig, mask, y_target, z_target=None, zref='pelvis'):
        """translate the whole body so the lowest point of `mask` verts sits at MH y_target (and `zref` bone at z)"""
        v = self.skin_sel(rig, mask)
        dy = y_target - v[:, 1].min()
        dz = 0.0 if z_target is None else z_target - rig.gpos(zref)[2]
        rig.T = rig.T + np.array([0, dy, dz])
        rig.fk()
        return np.array([0, dy, dz])


# ======================================================================== clips

def family_clips(ctx, p, skip=()):
    """all v8 NPC clips for the character `p` (clip name prefix). skip: clip suffixes not to make (e.g. Dad keeps his own
    idle/walk/talk/wave)."""
    K = Kit(ctx)
    rig0 = K.rig
    st, armL, armR = K.st, K.armL, K.armR
    fem, saree = K.fem, K.saree
    out = []
    props = ctx.get('props', ())

    def add(name, dur, fn, loop=True, prop=None, speed=None, hair=None):
        if name in skip:
            return
        full = f'{p}_{name}'
        c = A.Clip(full, dur, fn, loop=loop)

        def extra(t, rig, prop=prop):
            d = {b: (dict(s=1.0) if b == prop or (prop == 'lighter' and b == 'flame') else .001) for b in props}
            if prop == 'bag' and 'bag' in props:
                sw = ctx.get('_bag_sway', 0.0)
                d['bag'] = dict(s=1.0, aim_mh=np.array([.05, -1, sw]), follow=0.0)
            return d
        c.extra = extra if props else None
        if speed is not None:
            SPEED[full] = speed
        out.append(c)

    # ------------------------------------------------------------------ idle (4 s)
    TI = 4.0
    hw = .7 if fem else 1.0

    def idle(rig, t):
        w = math.sin(2 * math.pi * t / TI)
        w2 = math.sin(4 * math.pi * t / TI + .6)
        hips(rig, shift=(.28 * w * hw, -.06 * abs(w) - .02, .03 * w2), roll=.035 * w * hw, yaw=.02 * w2)
        spine(rig, roll=-.05 * w * hw, yaw=-.02 * w2, pitch=.01 * w2)
        breathe(rig, t, TI)
        look(rig, yaw=.10 * A.loop_noise(t, TI, 3, .5) + .04 * w, pitch=.04 * A.loop_noise(t, TI, 7, .6), roll=.03 * w)
        A.apply_arm(rig, 'l', armL.offset(d=(0, 0, .08 * w2)))
        A.apply_arm(rig, 'r', armR.offset(d=(0, 0, -.08 * w2)))
        st.legs(rig)
    add('idle', TI, idle)

    # ------------------------------------------------------------------ talk (4.8 s) with jaw
    TT = 4.8
    gR1 = A.ArmPose((-.85, -3.0, 2.5), nrm((-.25, -.2, 1)), nrm((.35, 1, .1)), (-.4, -.6, -1), K.open_hand('r'))
    gR2 = A.ArmPose((-1.55, -3.2, 2.1), nrm((-.65, -.15, 1)), nrm((.05, 1, .15)), (-.5, -.6, -1), K.open_hand('r', .6))
    gL1 = A.ArmPose((.8, -3.5, 2.0), nrm((.3, -.25, 1)), nrm((-.35, 1, .1)), (.4, -.6, -1), K.open_hand('l'))
    rest_R = armR.offset(d=(0, .15, .25))
    rest_L = armL.offset(d=(0, .1, .2))

    def talk_jaw(t, T, gaps=()):
        s = .5 + .5 * math.sin(t * 13.0) * math.sin(t * 5.3 + 1.0)
        on = 1.0
        for a, b in gaps:
            if a <= t % T <= b:
                on = 0.0
        return (.03 + .16 * max(0.0, s) ** 1.5) * on

    def talk(rig, t):
        w = math.sin(2 * math.pi * t / TT)
        hips(rig, shift=(.15 * w * hw, -.03, 0), roll=.02 * w)
        spine(rig, roll=-.03 * w, yaw=A.keys(t, [(0, 0), (1.2, -.06), (2.4, .02), (3.4, .07), (4.2, 0)], TT))
        breathe(rig, t, TT / 2, .7)
        nod = A.keys(t, [(0, 0), (.55, .02), (.75, .12), (1.0, .02), (1.45, .10), (1.75, 0), (2.3, .08), (2.6, -.02),
                         (3.3, .09), (3.6, 0), (4.3, .03)], TT)
        yaw = A.keys(t, [(0, 0), (1.0, -.08), (2.2, .05), (3.0, .10), (4.0, -.02)], TT)
        look(rig, yaw=yaw, pitch=nod, roll=.04 * w)
        jaw(rig, talk_jaw(t, TT, ((2.05, 2.35), (4.45, 4.8))))
        A.apply_arm(rig, 'r', A.arm_keys(t, [(0, armR), (.5, rest_R), (.9, gR1), (1.5, gR2), (2.05, gR1), (2.7, rest_R),
                                              (3.4, gR1.offset(d=(0, -.2, -.2))), (4.2, armR)], TT))
        A.apply_arm(rig, 'l', A.arm_keys(t, [(0, armL), (1.0, rest_L), (2.4, rest_L), (2.9, gL1), (3.6, gL1.offset(d=(.3, .1, .1))),
                                              (4.3, armL)], TT))
        st.legs(rig)
    add('talk', TT, talk)

    # ------------------------------------------------------------------ walk (in place)
    WT, WV = (fr(1.07), .9) if fem else (fr(1.1), 1.0)
    w_stride = WV * WT * 10
    w_step = .7 if saree else (.8 if fem else .85)
    w_lift = .55 if saree else .85

    def walk_pose(rig, t, armfn=None, lean=(0, 0), period=WT, stride=w_stride, bobk=1.0):
        ph = (t / period) % 1.0
        c, s2 = math.cos(2 * math.pi * ph), math.sin(2 * math.pi * ph)
        bob = -.20 * math.cos(4 * math.pi * ph - .5) * bobk
        hips(rig, shift=(.16 * math.sin(2 * math.pi * ph - .3) * hw, -.52 + bob, .0), yaw=-.10 * c, roll=.045 * s2 + lean[0], pitch=.04)
        spine(rig, yaw=.20 * c, roll=-.05 * s2 - lean[0] * 1.6 + lean[1], pitch=.03)
        lat, up, fw = A.chest_axes(rig, 'spine_03')
        rig.fk()
        A.wrot(rig, 'neck_01', up, -.08 * c)
        rig.set_world('head', rotm(X, .03 + .02 * math.cos(4 * math.pi * ph)) @ st.headR)
        ank, fR, bR = A.walk_feet(st, ph, stride, step_w=w_step, lift=w_lift)
        ctx.setdefault('ik_err', []).append(st.legs(rig, ank, fR, bR))
        for s, arm0 in (('l', armL), ('r', armR)):
            if armfn and armfn(rig, s, ph):
                continue
            q = 2 * math.pi * (ph - .04) + (0 if s == 'l' else math.pi)
            fwd = -math.cos(q)
            a = (.22 if saree else .30) * fwd - .04
            Rx = rotm(X, -a)
            fwn = max(0, fwd)
            rel = Rx @ (arm0.rel + np.array([0, .25, .45]) * fwn)
            A.apply_arm(rig, s, A.ArmPose(rel, Rx @ arm0.hd, Rx @ arm0.pn, arm0.pole, arm0.curls))
        return ph

    def walk(rig, t):
        walk_pose(rig, t)
    add('walk', WT, walk, speed=WV)

    # ------------------------------------------------------------------ run (in place)
    RT, RV = (fr(.73), 2.9) if fem else (fr(.7), 3.3)
    if saree:
        RT, RV = fr(.7), 2.4
    r_stride = RV * RT * 10
    r_fw = A.ArmPose((0, 0, 0), Z, Y, (0, 0, -1))

    def run_arm(s, k):
        """k: +1 forward, -1 back. elbow ~90 deg, loose fists"""
        sx = 1 if s == 'l' else -1
        f = A.ArmPose((sx * .2, -1.5, 2.6), nrm((-sx * .45, .55, .7)), nrm((-sx * .8, -.2, -.3)), (sx * .3, -.4, -1), K.fist(s, .55))
        b = A.ArmPose((sx * .75, -2.9, -1.3), nrm((-sx * .1, .2, 1)), nrm((-sx * .9, 0, .1)), (sx * .2, .3, -1), K.fist(s, .55))
        return A.blend_arm(b, f, (k + 1) / 2)

    def run_pose(rig, t, period=RT, stride=r_stride, lean=.16, amp=1.0, bobk=1.0):
        ph = (t / period) % 1.0
        c, s2 = math.cos(2 * math.pi * ph), math.sin(2 * math.pi * ph)
        bob = .32 * math.cos(4 * math.pi * ph - .9) * bobk
        hips(rig, shift=(.10 * math.sin(2 * math.pi * ph - .3), -1.15 + bob, 0), yaw=-.14 * c * amp, roll=.04 * s2, pitch=lean * .6)
        spine(rig, yaw=.24 * c * amp, roll=-.03 * s2, pitch=lean)
        rig.fk()
        lat, up, fw = A.chest_axes(rig, 'spine_03')
        A.wrot(rig, 'neck_01', up, -.12 * c * amp)
        rig.fk()
        rig.set_world('head', rotm(X, -.02 + .03 * math.cos(4 * math.pi * ph)) @ st.headR)
        ank, fR, bR = A.walk_feet(st, ph, stride, stance=.36, step_w=.85 if not saree else .7, lift=2.4 if not saree else 1.2,
                                  heel_up=.7, toe_up=.15)
        ctx.setdefault('ik_err_run', []).append(st.legs(rig, ank, fR, bR))
        for s in 'lr':
            q = 2 * math.pi * (ph - .06) + (0 if s == 'l' else math.pi)
            A.apply_arm(rig, s, run_arm(s, -math.cos(q) * amp))
        return ph

    def run(rig, t):
        run_pose(rig, t)
        jaw(rig, .10 + .04 * math.sin(4 * math.pi * t / RT))
    add('run', RT, run, speed=RV)

    # ------------------------------------------------------------------ sit_idle (chair, 6 s)
    TS = 6.0

    def sit_idle(rig, t):
        K.chair(rig, lean=.02)
        w = math.sin(2 * math.pi * t / TS)
        spine(rig, roll=.015 * w, pitch=.03 + .02 * A.loop_noise(t, TS, 4, .5))
        breathe(rig, t, TS / 1.5)
        gl = A.keys(t, [(0, 0), (1.5, 0), (2.0, 1), (3.0, 1), (3.5, 0)], TS)
        look(rig, yaw=.45 * gl + .06 * A.loop_noise(t, TS, 9, .5), pitch=.05 * A.loop_noise(t, TS, 5, .4) - .03 * gl, roll=.03 * w)
        K.hands_on_thighs(rig, .62)
    add('sit_idle', TS, sit_idle)

    # ------------------------------------------------------------------ sit_eat (chair, 4 s): right hand plate -> mouth
    TE = 4.0

    def plate_pt():
        return np.array([-.7, K.ground + (K.seat_h + .30) * 10 + .15, 4.2])   # just above the plate (table top = seat + .30 m)

    def sit_eat(rig, t):
        K.chair(rig, lean=.0)
        hips(rig, shift=(0, 0, .6))
        spine(rig, pitch=.20 + .03 * math.sin(2 * math.pi * t / TE))
        breathe(rig, t, TE / 2, .6)
        up = A.keys(t, [(0, 0), (1.1, 0), (1.75, 1), (2.15, 1), (2.8, 0)], TE)       # hand at the mouth
        dip = A.keys(t, [(0, .06), (1.3, .06), (1.8, .16), (2.1, .14), (2.6, .02), (4.0, .06)])
        look(rig, pitch=.32 - .25 * up + dip * .5, yaw=.05 * A.loop_noise(t, TE, 3, .6), neck_share=.4)
        chew = (A.keys(t, [(0, 1), (.9, 1), (1.2, 0), (2.1, 0), (2.3, 1), (4.0, 1)]) * (.5 + .5 * math.sin(t * 2 * math.pi * 1.6)) * .12
                + .25 * A.keys(t, [(0, 0), (1.55, 0), (1.8, 1), (2.05, .8), (2.2, 0), (4, 0)]))
        jaw(rig, chew)
        rig.fk()
        # right hand: at the plate (fingers mixing rice), up to the mouth, back
        mix_ = .4 * math.sin(t * 2 * math.pi * 1.3)
        pl = plate_pt() + np.array([mix_ * .5, 0, .3 * math.cos(t * 2 * math.pi * 1.3)])
        m = K.mouth(rig)
        hd_pl = nrm(np.array([.35, -.55, 1]))
        pn_pl = nrm(np.array([-.2, -1, -.4]))
        hd_m = nrm(np.array([.55, .55, -.6]))
        pn_m = nrm(np.array([.3, .5, .8]))
        wr_pl = pl - hd_pl * 1.35 + np.array([0, .35, 0])
        wr_m = m + np.array([-.45, -.85, 1.25]) - hd_m * .5
        w = up
        mid = (wr_pl + wr_m) / 2 + np.array([-.3, .6, .6])
        if w < .5:
            wr = wr_pl + (mid - wr_pl) * A.ss(2 * w)
        else:
            wr = mid + (wr_m - mid) * A.ss(2 * w - 1)
        hd = nrm(hd_pl * (1 - w) + hd_m * w)
        pn = nrm(pn_pl * (1 - w) + pn_m * w)
        c = K.grip('r', .55 + .2 * w)
        A.apply_world(rig, 'r', A.ArmPose(wr, hd, pn, np.array([-1, -.4, -.6]), c))
        # left hand resting on the table edge beside the plate
        rig.fk()
        lw = np.array([1.9, K.ground + (K.seat_h + .30) * 10 + .2, 2.2])
        A.apply_world(rig, 'l', A.ArmPose(lw, nrm(np.array([-.45, -.1, 1])), nrm(np.array([.1, -1, .1])), np.array([1, -.3, -.6]), K.open_hand('l', 1.5)))
    add('sit_eat', TE, sit_eat)

    # ------------------------------------------------------------------ sit_floor (cross-legged, 6 s)
    TF = 6.0

    def floor_legs(rig):
        """cross-legged (sukhasana): thighs out wide and low, knees near the floor, each shin crossing in front of the
        body with its ankle tucked under the OPPOSITE knee; soles turned up/back"""
        rig.fk()
        g = K.ground
        for s, sx in (('l', 1), ('r', -1)):
            H = rig.gpos('thigh_' + s)
            a_ = np.linalg.norm(rig.head['calf_' + s] - rig.head['thigh_' + s])
            b_ = np.linalg.norm(rig.head['foot_' + s] - rig.head['calf_' + s])
            # knee: out to the side and forward, low (about a hand above the floor)
            kd = nrm(np.array([sx * .68, 0, .73]))
            ky = g + 1.15
            kh = math.sqrt(max(a_ ** 2 - (ky - H[1]) ** 2, .01))
            knee = np.array([H[0] + kd[0] * kh, ky, H[2] + kd[2] * kh])
            # ankle: from the knee in toward the middle and slightly forward, resting on the floor/other shin
            ay = g + (.55 if s == 'l' else .95)          # the left shin lies in front/under, the right one over it
            ad = nrm(np.array([-sx * 1.0, 0, .12 if s == 'l' else -.05]))
            ah = math.sqrt(max(b_ ** 2 - (ay - ky) ** 2, .01))
            ank = knee + np.array([ad[0] * ah, ay - ky, ad[2] * ah])
            # (the right foot lies over the left shin: a little less roll, or its ankle skin stretched > x3 on the
            # longer-legged cousin2 -- checks/character_audit.py)
            fR = rotm(Y, -sx * 1.45) @ rotm(Z, sx * (.85 if s == 'l' else .65)) @ st.footR[s]
            ik_leg_pole(rig, s, ank, fR, knee - (H + ank) / 2)
            if s == 'r':
                # less pointed (dorsiflex about the ankle hinge): the fully pointed right foot stretched the front-of-
                # ankle skin > x3 on the longer-legged cousin2 (checks/character_audit.py)
                rig.fk()
                kn_, an_, bl_ = rig.gpos('calf_r'), rig.gpos('foot_r'), rig.gpos('ball_r')
                hinge = np.cross(nrm(an_ - kn_), nrm(bl_ - an_))
                if np.linalg.norm(hinge) > 1e-6:
                    rig.set_world('foot_r', rotm(nrm(hinge), .6) @ fR)

    def floor_base(rig):
        if 'floor' not in K.cache:
            A.restore(rig, K.bind)
            hips(rig, shift=(0, -7.6, 0))
            floor_legs(rig)
            K.lift_to(rig, K.m_seat & (K.bv[:, 1] < rig.head['pelvis'][1] + .5), K.ground + .15, 0.0)
            K.cache['floor'] = rig.T.copy()
        rig.T = K.cache['floor'].copy()
        rig.fk()
        floor_legs(rig)

    def sit_floor(rig, t):
        floor_base(rig)
        w = math.sin(2 * math.pi * t / TF)
        spine(rig, pitch=.10 + .02 * w, roll=.02 * w, yaw=.03 * A.loop_noise(t, TF, 2, .5))
        breathe(rig, t, TF / 1.5)
        gl = A.keys(t, [(0, 0), (2.0, 0), (2.6, 1), (3.6, 1), (4.2, 0)], TF)
        look(rig, yaw=-.4 * gl + .05 * A.loop_noise(t, TF, 8, .5), pitch=-.05 + .04 * A.loop_noise(t, TF, 6, .4))
        rig.fk()
        for s, sx in (('l', 1), ('r', -1)):
            # palms resting on the thighs half-way to the knees, fingers pointing in toward the lap, elbows relaxed
            H, kn = rig.gpos('thigh_' + s), rig.gpos('calf_' + s)
            hd = nrm(np.array([-sx * .55, -.30, .75]))
            q = H + (kn - H) * .55 + np.array([0, .85, 0])
            wr = q - hd * .70
            A.apply_world(rig, s, A.ArmPose(wr, hd, nrm(np.array([sx * .15, -1, .1])), np.array([sx * .6, -.6, -.3]),
                                            K.open_hand(s, 1.5)))
    add('sit_floor', TF, sit_floor)

    # ------------------------------------------------------------------ bed_relax (6 s): reclined on a bed, hand behind head
    TB = 6.0
    RECL = .62

    def bed_base(rig):
        rig.R['Root'] = rotm(X, -RECL) @ rig.R['Root']
        rig.fk()
        for s, sx in (('l', 1), ('r', -1)):
            rig.R['thigh_' + s] = rotm(Z, sx * .05) @ rotm(X, -(math.pi / 2 - RECL) + .06)
            rig.R['calf_' + s] = rotm(X, .10)
            rig.R['foot_' + s] = rotm(Y, sx * .25) @ rotm(X, .25)
        rig.fk()
        if 'bed' not in K.cache:
            T0 = rig.T.copy()
            K.lift_to(rig, K.m_seat, K.ground, 0.0)
            K.cache['bed'] = rig.T - T0
            rig.T = T0
        rig.T = rig.T + K.cache['bed']
        rig.fk()

    def bed_relax(rig, t):
        bed_base(rig)
        breathe(rig, t, TB / 1.4, 1.1)
        spine(rig, pitch=.06, roll=.02 * math.sin(2 * math.pi * t / TB))
        gl = A.keys(t, [(0, 0), (2.5, 0), (3.1, 1), (4.3, 1), (4.9, 0)], TB)
        look(rig, yaw=.35 * gl + .04 * A.loop_noise(t, TB, 5, .5), pitch=.22 + .03 * A.loop_noise(t, TB, 7, .4), roll=-.05)
        rig.fk()
        hc = rig.gpos('head')
        lat, up, fw = A.chest_axes(rig, 'spine_03')
        # right hand behind the head (elbow out), left hand on the belly
        wr = hc - fw * 1.0 - lat * .2 + up * .2
        A.apply_world(rig, 'r', A.ArmPose(wr, nrm(lat * .9 + up * .2), nrm(fw * 1 + lat * .1), -lat * 1 + up * .5 - fw * .2, K.open_hand('r', 1.3)))
        rig.fk()
        bel = rig.gpos('spine_01') + fw * 1.4 + up * .3
        tap = .08 * max(0, math.sin(2 * math.pi * t / 1.5)) * A.keys(t, [(0, 0), (4.5, 0), (5.0, 1), (6, 0)])
        A.apply_world(rig, 'l', A.ArmPose(bel + lat * .6 - fw * .2 + up * tap, nrm(-lat + up * .1), nrm(-fw), lat * 1 - up * .4, K.open_hand('l', 1.4)))
        # ankles waggle
        f = .12 * math.sin(2 * math.pi * t / 2.0) * A.keys(t, [(0, 1), (2, 1), (2.5, 0), (5.5, 0), (6, 1)])
        A.wrot(rig, 'foot_l', lat, f)
        A.wrot(rig, 'foot_r', lat, -f)
    add('bed_relax', TB, bed_relax)

    # ------------------------------------------------------------------ lie_sleep (5 s): on the back on a mattress
    TLs = 5.0

    def lie_base(rig):
        rig.R['Root'] = rotm(X, -math.pi / 2) @ rig.R['Root']
        rig.fk()
        for s, sx in (('l', 1), ('r', -1)):
            rig.R['thigh_' + s] = rotm(Z, sx * .06) @ rotm(X, -.06)
            rig.R['calf_' + s] = rotm(X, .10)
            rig.R['foot_' + s] = rotm(Y, sx * .45) @ rotm(X, .35)
        rig.fk()
        if 'lie' not in K.cache:
            T0 = rig.T.copy()
            K.lift_to(rig, K.m_back, K.ground, 0.0)
            K.cache['lie'] = rig.T - T0
            rig.T = T0
        rig.T = rig.T + K.cache['lie']
        rig.fk()

    def lie_sleep(rig, t):
        lie_base(rig)
        b = math.sin(2 * math.pi * t / TLs)
        breathe(rig, t, TLs, 2.2)
        lat, up, fw = A.chest_axes(rig, 'spine_02')
        A.wrot(rig, 'spine_02', lat, -.012 * b)
        look(rig, pitch=.28, roll=.30, yaw=.25, neck_share=.5)
        jaw(rig, .05 + .02 * b)
        rig.fk()
        lat, up, fw = A.chest_axes(rig, 'spine_03')
        bel = rig.gpos('spine_02') + fw * 1.35
        A.apply_world(rig, 'l', A.ArmPose(bel + lat * .1 + fw * .1 * b * .2, nrm(-lat * 1 - up * .2), nrm(-fw), lat * 1 - up * .3 + fw * .2, K.open_hand('l', 1.6)))
        rig.fk()
        sh = rig.gpos('upperarm_r')
        A.apply_world(rig, 'r', A.ArmPose(sh - up * 5.0 - lat * .9 + fw * .15, nrm(-up), nrm(-fw * .2 - lat * 1), -lat * .3 + fw * .8, K.open_hand('r', 1.8)))
    add('lie_sleep', TLs, lie_sleep)

    # ------------------------------------------------------------------ laugh (3.2 s)
    TLa = 3.2
    belly_R = A.ArmPose((.2, -4.2, 2.0), nrm((.9, .1, .3)), nrm((-.2, 0, -1)), (-.6, -.5, -1), K.open_hand('r', 1.3))
    slap_L = A.ArmPose((.75, -4.6, 1.3), nrm((-.1, -.4, 1)), nrm((-.3, -1, .2)), (.4, -.5, -1), K.open_hand('l', .8))

    def laugh(rig, t):
        burst = A.keys(t, [(0, .3), (.2, 1), (1.0, 1), (1.4, .55), (1.6, 1), (2.6, .9), (3.2, .3)], TLa)
        shake = math.sin(t * 2 * math.pi * 6.5) * burst
        back = A.keys(t, [(0, .2), (.3, -.25), (1.1, -.2), (1.5, .35), (1.9, .25), (2.6, -.1), (3.2, .2)], TLa)
        hips(rig, shift=(.1 * math.sin(2 * math.pi * t / TLa), -.15 - .08 * abs(shake), 0))
        spine(rig, pitch=back * .5 + .03 * shake, roll=.02 * shake)
        breathe(rig, t, .3, 1.0 * burst)
        look(rig, pitch=back * .7 + .04 * shake, yaw=.1 * math.sin(2 * math.pi * t / TLa), roll=.05 * shake)
        jaw(rig, .16 + .16 * burst * (.6 + .4 * abs(math.sin(t * 2 * math.pi * 3.2))))
        rig.fk()
        A.apply_arm(rig, 'r', A.blend_arm(armR, belly_R.offset(d=(0, .1 * shake, 0)), A.keys(t, [(0, .8), (.3, 1), (2.8, 1), (3.2, .8)], TLa)))
        slap = A.keys(t, [(0, 0), (1.45, 0), (1.6, 1), (1.72, .4), (1.86, 1), (2.1, 0)], TLa)
        A.apply_arm(rig, 'l', A.blend_arm(armL.offset(d=(0, .1 * shake, .3)), slap_L, slap))
        st.legs(rig)
    add('laugh', TLa, laugh)

    # ------------------------------------------------------------------ wave hello (2.4 s one-shot)
    TW = 2.4
    wave_up = A.ArmPose((-1.9, 1.0, 1.4), nrm((-.25, 1, .15)), nrm((.05, .1, 1)), (-1, -.6, -.4), K.open_hand('r', .3))

    def wave(rig, t):
        k = A.keys(t, [(0, 0), (.35, 1), (1.95, 1), (2.4, 0)])
        spine(rig, yaw=-.06 * k, roll=.04 * k)
        hips(rig, shift=(-.12 * k, -.02 * k, 0))
        look(rig, yaw=-.06 * k, pitch=-.05 * k, roll=.05 * k)
        breathe(rig, t, TW, .6)
        sw = math.sin(2 * math.pi * (t - .35) / .5) * A.keys(t, [(0, 0), (.4, 1), (1.85, 1), (2.1, 0)])
        lat, upc, fwc = np.eye(3)
        pose = wave_up.offset(d=(.35 * sw, -.05 * abs(sw), 0), rot=rotm(Z, -.38 * sw))
        A.apply_arm(rig, 'r', A.blend_arm(armR, pose, k))
        A.apply_arm(rig, 'l', armL)
        jaw(rig, .1 * k * max(0, math.sin(t * 9)))
        st.legs(rig)
    add('wave', TW, wave, loop=False)

    # ------------------------------------------------------------------ carry_bag (walk with a duffel in the right hand)
    CT, CV = (fr(1.17), .85) if fem else (fr(1.17), .9)
    c_stride = CV * CT * 10

    def carry_arm(rig, s, ph):
        if s != 'r':
            return False
        rig.fk()
        sh = rig.gpos('upperarm_r')
        lat, up, fw = A.chest_axes(rig, 'spine_03')
        sw = .25 * math.sin(2 * math.pi * ph + .6)
        ctx['_bag_sway'] = .12 * math.sin(2 * math.pi * ph + 1.4)
        wr = sh + np.array([-1.05, -K.arm_len * .955, .35 + sw * .3])
        A.apply_world(rig, 'r', A.ArmPose(wr, nrm(np.array([-.12, -1, .1])), nrm(np.array([.9, 0, .2])), np.array([-.4, 0, -1]), K.grip('r')))
        return True

    def carry_bag(rig, t):
        walk_pose(rig, t, armfn=carry_arm, lean=(.05, 0), period=CT, stride=c_stride, bobk=.8)
        rig.fk()
        lat, up, fw = A.chest_axes(rig, 'spine_03')
        A.wrot(rig, 'clavicle_r', fw, .05)
    add('carry_bag', CT, carry_bag, prop='bag', speed=CV)

    # ------------------------------------------------------------------ cook: stirring at the stove (3 s)
    TC = 3.0
    pot = np.array([-.8, K.ground + 9.5, 4.5])            # pot centre (game (+.08,.95,-.45))
    shaft_local = ctx.get('ladle_local')                   # ladle shaft in the right hand frame (hd, pn, lat) coords

    def cook(rig, t):
        hips(rig, shift=(.08 * math.sin(2 * math.pi * t / TC), -.06, .25))
        spine(rig, pitch=.16, yaw=-.04)
        breathe(rig, t, TC / 1.2, .6)
        gl = A.keys(t, [(0, 0), (1.6, 0), (1.9, 1), (2.5, 1), (2.8, 0)], TC)
        look(rig, pitch=.42 - .3 * gl, yaw=-.05 + .35 * gl, neck_share=.4)
        rig.fk()
        a = 2 * math.pi * t / (TC / 2)                     # two stirs per loop
        tip = pot + np.array([.55 * math.cos(a), .2, .45 * math.sin(a)])
        # hand orientation: fist, thumb up-ish, ladle down into the pot (shaft = -up)
        hd = nrm(np.array([.55, -.35, .75]))
        want = nrm(np.array([.12 * math.cos(a), -1, .1 * math.sin(a)]))
        if shaft_local is not None:
            # choose the palm normal around hd so the ladle shaft points along `want`
            best = None
            for ang in np.linspace(-math.pi, math.pi, 72, endpoint=False):
                b1 = nrm(np.cross(hd, [0, 1, 0]))
                b2 = np.cross(hd, b1)
                pn = nrm(b1 * math.cos(ang) + b2 * math.sin(ang))
                lt = np.cross(hd, pn)
                d = shaft_local[0] * hd + shaft_local[1] * pn + shaft_local[2] * lt
                sc = d @ want
                if best is None or sc > best[0]:
                    best = (sc, pn, d)
            pn, d = best[1], best[2]
            hd2 = nrm(hd + (want - d) * .0)
        else:
            pn = nrm(np.array([.9, .1, .2]))
            d = want
        grip_off = ctx.get('ladle_grip', 3.0)               # fist centre -> bowl bottom distance (dm)
        fist = tip - d * grip_off
        pl = ctx.get('palm_local', (.75, 0, 0))
        wr = fist - (pl[0] * hd + pl[1] * pn + pl[2] * np.cross(hd, pn))
        A.apply_world(rig, 'r', A.ArmPose(wr, hd, pn, np.array([-1, -.6, -.5]), K.grip('r')))
        rig.fk()
        lw = pot + np.array([2.3, .05, -.2])
        A.apply_world(rig, 'l', A.ArmPose(lw, nrm(np.array([-.8, -.2, .5])), nrm(np.array([.2, -1, .1])), np.array([1, -.3, -.6]), K.grip('l', .7)))
        jaw(rig, .04 * gl)
        st.legs(rig)
    add('cook', TC, cook, prop='ladle')

    # ------------------------------------------------------------------ point (3 s loop): pointing ahead, held
    TPo = 3.0
    pnt = A.ArmPose((-1.0, .3, 6.2), nrm((-.12, .05, 1)), nrm((.95, -.1, .1)), (-1, -.4, -.3), K.point_hand('r'))

    def point(rig, t):
        jab = A.keys(t, [(0, 0), (.6, 0), (.75, 1), (.95, 0), (1.9, 0), (2.05, 1), (2.25, 0)], TPo)
        hips(rig, shift=(-.1, -.04, .1 + .1 * jab))
        spine(rig, yaw=-.10, pitch=.03 + .03 * jab)
        breathe(rig, t, TPo / 1.5, .8)
        look(rig, yaw=-.08, pitch=-.05 + .03 * jab, roll=.02)
        A.apply_arm(rig, 'r', pnt.offset(d=(0, -.15 * jab, .25 * jab)))
        A.apply_arm(rig, 'l', armL.offset(d=(0, 0, .15)))
        jaw(rig, talk_jaw(t, TPo, ((1.2, 1.9),)) * .8)
        st.legs(rig)
    add('point', TPo, point)

    # ------------------------------------------------------------------ startled_jump (1.4 s one-shot): flinch, hop back, tense
    TJ = 1.4
    guardR = A.ArmPose((-.6, -1.4, 2.4), nrm((-.1, .7, .6)), nrm((.3, -.2, -1)), (-.6, -.8, -.6), K.open_hand('r', .4))
    guardL = A.ArmPose((.7, -1.6, 2.2), nrm((.15, .7, .6)), nrm((-.3, -.2, -1)), (.6, -.8, -.6), K.open_hand('l', .4))

    def startled(rig, t):
        hop = A.keys(t, [(0, 0), (.07, -.25), (.22, .55), (.36, .1), (.5, -.55), (.8, -.42), (1.4, -.38)])
        back = A.keys(t, [(0, 0), (.08, 0), (.42, 1), (1.4, 1)]) * -2.5
        hips(rig, shift=(0, hop, back), pitch=A.keys(t, [(0, 0), (.1, -.10), (.4, .10), (1.4, .08)]))
        spine(rig, pitch=A.keys(t, [(0, 0), (.1, -.12), (.45, .10), (1.4, .06)]))
        trem = .02 * math.sin(t * 2 * math.pi * 9) * (t > .5)
        look(rig, pitch=A.keys(t, [(0, 0), (.1, -.18), (.5, .02), (1.4, 0)]) + trem, yaw=trem, roll=trem)
        jaw(rig, A.keys(t, [(0, 0), (.08, .3), (.4, .22), (1.4, .1)]))
        rig.fk()
        A.wrot(rig, 'clavicle_l', A.chest_axes(rig, 'spine_03')[2], .10 * A.keys(t, [(0, 0), (.1, 1), (.6, .5), (1.4, .4)]))
        A.wrot(rig, 'clavicle_r', A.chest_axes(rig, 'spine_03')[2], -.10 * A.keys(t, [(0, 0), (.1, 1), (.6, .5), (1.4, .4)]))
        g = A.keys(t, [(0, 0), (.06, 0), (.22, 1), (1.4, 1)])
        A.apply_arm(rig, 'r', A.blend_arm(armR, guardR.offset(d=(0, trem * 5, 0)), g))
        A.apply_arm(rig, 'l', A.blend_arm(armL, guardL.offset(d=(0, -trem * 5, 0)), A.keys(t, [(0, 0), (.09, 0), (.26, 1), (1.4, 1)])))
        # feet: both leave the ground at the hop, land further back, apart
        air = max(0.0, math.sin(math.pi * min(1, max(0, (t - .12) / .3)))) * .9
        ank, fR = dict(st.ank), dict(st.footR)
        for s, sx in (('l', 1), ('r', -1)):
            ank[s] = st.ank[s] + np.array([sx * .5 * A.ss(min(1, t / .45)), air, back * (1.0 if s == 'l' else .85)])
        st.legs(rig, ank, fR)
    add('startled_jump', TJ, startled, loop=False)

    # ------------------------------------------------------------------ look_worried (5 s): searching around, hands at the chest
    TWo = 5.0
    clasp = {'l': A.ArmPose((-.2, -3.0, 2.4), nrm((-.9, .3, .3)), nrm((-.2, 0, -1)), (.5, -.6, -1), K.grip('l', .6)),
             'r': A.ArmPose((.25, -3.15, 2.5), nrm((.9, .3, .3)), nrm((.2, 0, -1)), (-.5, -.6, -1), K.grip('r', .6))}

    def look_worried(rig, t):
        w = math.sin(2 * math.pi * t / TWo)
        hips(rig, shift=(.2 * w * hw, -.08, -.05), roll=.03 * w)
        spine(rig, pitch=.09, roll=-.03 * w, yaw=.08 * A.keys(t, [(0, 0), (1.3, -1), (2.6, 1), (4.0, .3)], TWo))
        breathe(rig, t, 1.6, 1.3)
        yaw = A.keys(t, [(0, 0), (.4, -.55), (1.3, -.6), (1.7, .1), (2.3, .65), (3.1, .6), (3.6, 0), (4.2, -.15)], TWo)
        look(rig, yaw=yaw, pitch=A.keys(t, [(0, -.05), (1.5, .05), (2.3, -.12), (3.6, .1)], TWo), roll=-.04 * yaw)
        jaw(rig, .04 + .03 * A.loop_noise(t, TWo, 4, .7))
        for s in 'lr':
            A.apply_arm(rig, s, clasp[s].offset(d=(0, .1 * math.sin(2 * math.pi * t / 1.6), 0)))
        st.legs(rig)
    add('look_worried', TWo, look_worried)

    # ------------------------------------------------------------------ stand_confused (4 s): head tilt, palm-up "what?"
    TCo = 4.0
    what = A.ArmPose((-1.6, -3.2, 2.4), nrm((-.35, -.05, 1)), nrm((.1, 1, .1)), (-.5, -.6, -1), K.open_hand('r', .5))

    def confused(rig, t):
        w = math.sin(2 * math.pi * t / TCo)
        hips(rig, shift=(-.12 + .06 * w, -.03, 0), roll=-.02)
        shrug = A.keys(t, [(0, 0), (1.2, 0), (1.5, 1), (1.9, 1), (2.3, 0)], TCo)
        spine(rig, pitch=.02, roll=.02 * w)
        breathe(rig, t, TCo / 1.4, .7)
        tilt = A.keys(t, [(0, .16), (1.4, .24), (2.5, .2), (3.5, .13)], TCo)
        shake = .07 * math.sin(2 * math.pi * (t - 2.4) / .55) * A.keys(t, [(0, 0), (2.4, 0), (2.6, 1), (3.3, 1), (3.5, 0)], TCo)
        look(rig, roll=tilt, pitch=-.03 + .06 * shrug, yaw=shake + .05)
        rig.fk()
        fw = A.chest_axes(rig, 'spine_03')[2]
        A.wrot(rig, 'clavicle_l', fw, .09 * shrug)
        A.wrot(rig, 'clavicle_r', fw, -.09 * shrug)
        k = A.keys(t, [(0, .2), (1.0, .2), (1.4, 1), (2.3, 1), (2.9, .2)], TCo)
        A.apply_arm(rig, 'r', A.blend_arm(armR, what, k))
        A.apply_arm(rig, 'l', armL.offset(d=(.1, .2 * shrug, .2 * shrug)))
        jaw(rig, .05 + .06 * shrug)
        st.legs(rig)
    add('stand_confused', TCo, confused)

    # ------------------------------------------------------------------ lighter (COUSIN 2, 6 s): sitting, a lit lighter by his face
    if 'lighter' in props:
        TLi = 6.0
        lt_local = ctx['lighter_local']

        def hand_for(dir_local, hd, want):
            best = None
            b1 = nrm(np.cross(hd, [0, 1, 0]) if abs(hd[1]) < .9 else np.cross(hd, [1, 0, 0]))
            b2 = np.cross(hd, b1)
            for ang in np.linspace(-math.pi, math.pi, 90, endpoint=False):
                pn = nrm(b1 * math.cos(ang) + b2 * math.sin(ang))
                lt = np.cross(hd, pn)
                d = dir_local[0] * hd + dir_local[1] * pn + dir_local[2] * lt
                sc = d @ want
                if best is None or sc > best[0]:
                    best = (sc, pn)
            return best[1]

        def lighter(rig, t):
            floor_base(rig)
            w = math.sin(2 * math.pi * t / TLi)
            spine(rig, pitch=.16 + .02 * w, yaw=.04 * A.loop_noise(t, TLi, 2, .5))
            breathe(rig, t, TLi / 1.5)
            look(rig, yaw=-.08 + .12 * A.loop_noise(t, TLi, 8, .4), pitch=.08 + .04 * A.loop_noise(t, TLi, 6, .4))
            jaw(rig, talk_jaw(t, TLi, ((1.6, 2.4), (4.4, 4.9))) * .9)
            rig.fk()
            hc = rig.gpos('head')
            lat, up, fw = A.chest_axes(rig, 'spine_03')
            sway = .1 * math.sin(2 * math.pi * t / 3.0)
            fist = hc - lat * (.8 + sway) - up * 1.6 + fw * 2.3
            hd = nrm(lat * .8 + fw * .6 - up * .1)
            pn = hand_for(lt_local, hd, np.array([0, 1., 0]))
            pl = ctx.get('palm_local', (.75, 0, 0))
            wr = fist - (pl[0] * hd + pl[1] * pn + pl[2] * np.cross(hd, pn))
            A.apply_world(rig, 'r', A.ArmPose(wr, hd, pn, nrm(-lat - up * .6 - fw * .2), K.grip('r', .9)))
            rig.fk()
            kn = rig.gpos('calf_l')
            A.apply_world(rig, 'l', A.ArmPose(kn + np.array([-.5, 1.05, -.6]), nrm(np.array([-.5, -.35, 1])), nrm(np.array([.2, -1, .1])),
                                            np.array([1, -.2, -.5]), K.open_hand('l', 1.7)))
        add('lighter', TLi, lighter, prop='lighter')

    # ------------------------------------------------------------------ run_in (3.2 s one-shot, root motion): arrive hurriedly
    TR = 3.2
    T_RUN = 1.45                      # running (decelerating), then two braking steps, then panting
    T_STOP = 2.0
    v0, v1 = RV * .85, RV * .35
    # distance covered while running at the eased speed, then the stop
    ts = np.linspace(0, T_RUN, 200)
    vs = v0 + (v1 - v0) * ts / T_RUN
    dist_run = float(np.trapezoid(vs, ts)) if hasattr(np, 'trapezoid') else float(np.trapz(vs, ts))
    stop_d = .45
    total = dist_run + stop_d
    RUN_IN = {'dist': total}

    def run_phase(t):
        """phase of the run cycle (cycles) at time t (the cadence slows with the speed, stride fixed)"""
        tt = min(t, T_RUN)
        d = v0 * tt + (v1 - v0) * tt * tt / (2 * T_RUN)
        return d / (r_stride / 10)

    pose_end = {}

    def stand_pant(rig, t):
        hips(rig, shift=(0, -.25, .15), pitch=.10)
        spine(rig, pitch=.18 + .03 * math.sin(t * 2 * math.pi * 1.6))
        breathe(rig, t, .62, 2.2)
        look(rig, yaw=.35 * A.keys(t, [(2.0, 0), (2.4, -1), (2.8, .6), (3.2, .4)]), pitch=-.05)
        jaw(rig, .14 + .06 * math.sin(t * 2 * math.pi * 1.6))
        A.apply_arm(rig, 'l', armL.offset(d=(0, .3, .5)))
        A.apply_arm(rig, 'r', armR.offset(d=(0, .3, .5)))
        st.legs(rig)

    def run_in(rig, t):
        d_now = min(total, (v0 * min(t, T_RUN) + (v1 - v0) * min(t, T_RUN) ** 2 / (2 * T_RUN)) + stop_d * A.ss((t - T_RUN) / (T_STOP - T_RUN)))
        zoff = -(total - d_now) * 10                          # MH z: behind = negative
        if t <= T_RUN:
            A.restore(rig, K.bind)
            run_pose(rig, run_phase(t) * RT, amp=1.0 - .3 * t / T_RUN)
            jaw(rig, .12)
        else:
            A.restore(rig, K.bind)
            run_pose(rig, run_phase(T_RUN) * RT, amp=.7)
            pa = snap(rig)
            A.restore(rig, K.bind)
            stand_pant(rig, t)
            pb = snap(rig)
            mix(rig, pa, pb, A.ss((t - T_RUN) / (T_STOP - T_RUN)))
        rig.T = rig.T + np.array([0, 0, zoff])
        rig.fk()
    add('run_in', TR, run_in, loop=False)
    ctx['run_in_dist'] = total
    return out
