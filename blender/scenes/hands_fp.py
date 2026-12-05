"""First-person hand for YOU (Om, 16): the right hand + forearm holding a 2016 smartphone with the torch on.
CAMERA SPACE: parent the node `fp_phone` to the camera (origin = the eye, -Z = view direction, +Y up, +X right); at
identity it sits low-right in a portrait view, screen toward the eye, the torch LED on the back pointing forward.
Meshes: `fp_phone_hand` (arm with slim jointed fingers + knuckle shading, dark phone case, black glass front (screen off),
thin metal rim; vertex-coloured, baked soft light with a per-vertex floor (skin ~0.085) so it reads in the dark),
`fp_phone_glow` (the torch LED on the back, kind glow), `fp_phone_flare` (torch bloom discs behind the phone at the LED,
peeking over the top edge toward the eye; kind glow: flicker/scale it with the torch). The empty bone `led` (child of `root`) sits at the torch LED, pointing forward:
attach the torch SpotLight there. Tiers: hands_fp.glb (LIGHT) / hands_fp_hd.glb (HD).
MakeHuman CC0 data via blender/mh.py (the COUSIN-like 16-year-old body, YOU's skin tone)."""
import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..')); import bl
import math
import numpy as np
import mh
import mh_anim as A
import family as F
from mh import rotm, nrm, frame

PREV = os.path.join(os.path.dirname(__file__), '..', 'out', 'previews')
TIERS = os.environ.get('TIERS', 'light,hd').split(',')
PH = (1.42, .70, .085)          # dm: a 5-inch 2016 phone (length, width, thickness)


def you_human():
    return mh.Human(gender=1, age_years=16, muscle=.42, weight=.42, height=.6, race=mh.RACE_IN)


FINGERS = ('index', 'middle', 'ring', 'pinky')


def fmask(rig, W, f, s='r'):
    return W[:, [rig.bi[f'{f}_0{k}_{s}'] for k in (1, 2, 3)]].sum(1)


def slim_fingers(rig, a, s='r', k=.78, kt=.86):
    """rest space: pull the finger verts toward their bone axes (slimmer fingers, the length kept)"""
    v = a.v.copy()
    for f in FINGERS + ('thumb',):
        w = np.clip(fmask(rig, a.W, f, s), 0, 1)
        sel = np.nonzero(w > .05)[0]
        P = v[sel]
        best, off = np.full(len(sel), 1e9), np.zeros_like(P)
        for kk in (1, 2, 3):
            b = f'{f}_0{kk}_{s}'
            A_, d = rig.head[b], rig.tail[b] - rig.head[b]
            t = (P - A_) @ d / d.dot(d)
            dist = np.linalg.norm(P - (A_ + np.clip(t, 0, 1)[:, None] * d), axis=1)
            o = P - (A_ + t[:, None] * d)
            m = dist < best
            best[m], off[m] = dist[m], o[m]
        kf = kt if f == 'thumb' else k
        v[sel] = P - off * ((1 - kf) * w[sel])[:, None]
    a.v = v


def knuckle_shade(rig, a, pos, s='r'):
    """per-vertex light multiplier: darker joint creases on the palm side, lighter knuckles + nails on the back"""
    kn = np.ones(len(a.v), np.float32)
    _, hd0, pn0 = mh.hand_rest(rig, s)
    for f in FINGERS + ('thumb',):
        w = np.clip(fmask(rig, a.W, f, s), 0, 1)
        sel = np.nonzero(w > .2)[0]
        P = a.v[sel]
        joints = [rig.head[f'{f}_0{k}_{s}'] for k in (1, 2, 3)]
        tipb = f'{f}_03_{s}'
        dd = nrm(rig.tail[tipb] - rig.head[tipb])
        side = nrm(np.cross(dd, pn0))
        up = nrm(np.cross(side, dd))         # roughly the palm side of this finger (rest)
        if up.dot(pn0) < 0:
            up = -up
        for k, J in enumerate(joints):
            r = P - J
            ax = nrm(rig.tail[f'{f}_0{k + 1}_{s}'] - J)
            along = r @ ax
            g = np.exp(-(along / .07) ** 2)
            rp = r - np.outer(along, ax)
            palm = np.clip(nrm_rows(rp) @ up, -1, 1)
            kn[sel] *= 1 - (.38 if k else .25) * g * np.clip(palm, 0, 1) * w[sel]
            kn[sel] *= 1 + .18 * g * np.clip(-palm, 0, 1) * w[sel] * (k > 0)
        # nail: back of the distal phalanx, outer half
        r = P - rig.head[tipb]
        L3 = np.linalg.norm(rig.tail[tipb] - rig.head[tipb])
        along = (r @ dd) / L3
        rp = r - np.outer(r @ dd, dd)
        back = np.clip(-(nrm_rows(rp) @ up), 0, 1)
        nail = smoothstep(.35, .6, along) * smoothstep(.55, .85, back)
        kn[sel] *= 1 + .30 * nail * w[sel]
    return kn


def nrm_rows(x):
    return x / np.maximum(np.linalg.norm(x, axis=1, keepdims=True), 1e-9)


def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def build(tier):
    import bpy
    T = mh.TIERS[tier]
    h = you_human()
    rig = mh.Rig(h)
    P = mh.Person(h, rig)
    sk = F.male_skin_texture(h, T['skin'], (.55, .385, .275), f'you_skin_{T["skin"]}')
    skin = mh.tex_material(f'you_skin_{tier}', sk, rough=.55)
    W = rig.W
    aw = mh.arm_weight(rig, W, 'r') - W[:, rig.bi['upperarm_r']]
    keep = aw > .45
    # both tiers use the base-mesh hand (the proxy's fingers are mittens; the whole arm is only ~2k tris)
    fids = [i for i in h.body_faces if keep[h.base['faces'][i]].all()]
    body = mh.body_asset(h, fids)
    body = mh.sub_asset(body, np.arange(len(body.faces)))
    body.W = W[body.vmap]
    slim_fingers(rig, body)
    P.add('body', body, skin)
    # pose: palm toward the eye, the phone lying in the fingers; the fingers run behind it and curl round its left edge,
    # the thumb on the right edge
    rig.fk()
    s = 'r'
    sh = rig.gpos('upperarm_r')
    hd = nrm(np.array([1.0, .2, .1]))             # MH: +x = his left
    pn = nrm(np.array([0, -.1, -1.0]))            # palm faces back (toward his eyes)
    wr = sh + np.array([-1.0, -.6, 3.4])
    mh.ik_arm(rig, s, wr, (-1, -.8, -.3), hd, pn, twist_share=.6)
    rig.fk()
    c0 = F.palm_centre(P, s)
    hdw, pnw, ltw = F.hand_frame(rig, s)
    N = pnw
    td = F.thumb_dir(rig, s, c0)
    L = nrm(td - N * td.dot(N))                   # phone long axis = the thumb side (up)
    D = nrm(hdw - N * hdw.dot(N) - L * hdw.dot(L))   # across the phone, toward the fingertips
    Wd = np.cross(N, L)
    # phone placement: its left edge (finger side) at the middle finger's middle joint, centre a bit above the palm
    pip = rig.gpos('middle_02_r')
    e = (pip - c0) @ D
    c = c0 + D * (e - PH[1] / 2 - .06) + L * .22 + N * (PH[2] / 2 + .10)
    pos = P.posed()['body']
    pw = body.W[:, rig.bi['hand_r']]
    rel = pos - c
    inside = (np.abs(rel @ L) < PH[0] / 2) & (np.abs(rel @ D) < PH[1] / 2) & (pw > .5)
    if inside.any():
        pen = (rel[inside] @ -N).min()
        c = c + N * max(0.0, PH[2] / 2 + .02 - pen)
    half = np.array([PH[0] / 2, PH[1] / 2, PH[2] / 2]) + .015

    def penetration(v):
        r = v - c
        q = np.abs(np.stack([r @ L, r @ D, r @ N], 1))
        d = half[None] - q
        ins = (d > 0).all(1)
        return d[ins].min(1).sum() if ins.any() else 0.0

    # per finger: a small search over the three joint curls -> fingertip just past the left edge, level with the front
    for f in FINGERS:
        idx = np.nonzero(fmask(rig, body.W, f) > .3)[0]
        Wf = body.W[idx]
        tipb = f'{f}_03_r'
        tip_i = idx[np.argmax((body.v[idx] - rig.head[tipb]) @ nrm(rig.tail[tipb] - rig.head[tipb]))]
        best = None
        sp = dict(index=.03, middle=0, ring=-.03, pinky=-.05)[f]
        for a1 in np.linspace(-.1, 1.1, 13):
            for a2 in np.linspace(.2, 1.9, 15):
                for rr in (.5, .7, .9):
                    mh.curl(rig, s, f, (a1, a2, a2 * rr), spread=sp)
                    v = rig.skin(body.v[idx], Wf)
                    tip = rig.skin(body.v[tip_i:tip_i + 1], body.W[tip_i:tip_i + 1])[0]
                    r = tip - c
                    tgt_d, tgt_n = PH[1] / 2 + .07, PH[2] / 2 + .04
                    cost = (r @ D - tgt_d) ** 2 + (r @ N - tgt_n) ** 2 + 40 * penetration(v) + .02 * abs(rr - .7)
                    if best is None or cost < best[0]:
                        best = (cost, a1, a2, rr)
        _, a1, a2, rr = best
        mh.curl(rig, s, f, (a1, a2, a2 * rr), spread=sp)
        print(f'[fp] {f}: curls {a1:.2f} {a2:.2f} {a2 * rr:.2f} cost {best[0]:.3f}', flush=True)
    # thumb: aimed up along the right edge, its tip over the front bezel at the top corner
    idx = np.nonzero(body.W[:, [rig.bi['thumb_02_r'], rig.bi['thumb_03_r']]].sum(1) > .5)[0]   # the free part of the thumb
    Wt = body.W[idx]
    tb = 'thumb_03_r'
    tip_i = idx[np.argmax((body.v[idx] - rig.head[tb]) @ nrm(rig.tail[tb] - rig.head[tb]))]
    best = None

    def rot_between(u, v):
        u, v = nrm(u), nrm(v)
        ax = np.cross(u, v)
        sn = np.linalg.norm(ax)
        if sn < 1e-8:
            return np.eye(3)
        return rotm(ax / sn, math.atan2(sn, u.dot(v)))

    for tgt_d, tgt_n in ((-.27, .13), (-.22, .13), (-.32, .12), (-.40, .06)):
        for tl in (.2, .4, .55, .65):
            target = c + D * tgt_d + N * tgt_n + L * tl
            for a2 in np.linspace(0, 1.4, 8):
                for a3 in np.linspace(0, 1.2, 5):
                    mh.curl(rig, s, 'thumb', (0, a2, a3))
                    for _ in range(4):
                        base = rig.gpos('thumb_01_r')
                        tip = rig.skin(body.v[tip_i:tip_i + 1], body.W[tip_i:tip_i + 1])[0]
                        rig.set_world('thumb_01_r', rot_between(tip - base, target - base) @ rig.grot('thumb_01_r'))
                    v = rig.skin(body.v[idx], Wt)
                    tip = rig.skin(body.v[tip_i:tip_i + 1], body.W[tip_i:tip_i + 1])[0]
                    cost = np.sum((tip - target) ** 2) + 40 * penetration(v) + 4 * max(0, (tip - c) @ L - .62) ** 2
                    if best is None or cost < best[0]:
                        best = (cost, a2, a3, target, rig.R['thumb_01_r'].copy())
                        r = tip - c
                        bres = (r @ L, r @ D, r @ N)
    cost_, a2, a3, target, R1 = best
    mh.curl(rig, s, 'thumb', (0, a2, a3))
    rig.R['thumb_01_r'] = R1
    rig.fk()
    print('[fp] thumb tip rel phone (L, D, N):', np.round(bres, 3), f'curls {a2:.2f} {a3:.2f} cost {cost_:.3f}', flush=True)
    rig.fk()
    pos = P.posed()['body']
    print('[fp] hand/phone penetration (dm, summed):', round(float(penetration(pos)), 3), flush=True)
    kn = knuckle_shade(rig, body, pos)
    # camera mapping: phone screen centre at camera (.075,-.12,-.31) m, screen normal toward the eye, top tilted away
    target_c = np.array([.075, -.12, -.31])
    n_cam = nrm(np.array([-.25, .32, 1.0]))       # game camera space: toward the eye (+Z), from below-right
    l_cam = nrm(np.array([-.12, 1.0, -.30]))
    l_cam = nrm(l_cam - n_cam * l_cam.dot(n_cam))
    G = lambda v: mh.to_game(np.atleast_2d(v))[0] - mh.to_game(np.zeros((1, 3)))[0]
    Lg, Ng = nrm(G(L)), nrm(G(N))
    Rm = np.stack([l_cam, np.cross(n_cam, l_cam), n_cam], 1) @ np.linalg.inv(np.stack([Lg, np.cross(Ng, Lg), Ng], 1))
    cg = mh.to_game(c[None])[0]
    xf = lambda gv: (gv - cg) @ Rm.T + target_c
    objs = []

    def tag(o, flr, kn_v=None):
        """per-vertex light floor (readable in the dark) + knuckle multiplier, applied after the bake"""
        n = len(o.data.vertices)
        a1 = o.data.attributes.new('flr', 'FLOAT', 'POINT')
        a1.data.foreach_set('value', np.full(n, flr, np.float32))
        a2 = o.data.attributes.new('knm', 'FLOAT', 'POINT')
        a2.data.foreach_set('value', (np.ones(n, np.float32) if kn_v is None else kn_v.astype(np.float32)) - 1.0)
        return o

    ob = mh.make_mesh('fp_arm', xf(mh.to_game(pos)), body.faces, body.fuv, body.vt, skin)
    objs.append(tag(ob, .085, kn))
    # phone: dark back + sides (case), black glass front (screen off: the torch app runs with the display dimmed)
    pv, pf = mh.box_mesh(c, L, Wd, N, PH)
    case = mh.flat_material('phone_case', (.045, .047, .05), rough=.35)
    o = mh.make_mesh('fp_phone_body', xf(mh.to_game(pv)), pf, mat=case, smooth=False)
    mh._recalc(o)
    objs.append(tag(o, .05))
    glass = mh.flat_material('phone_glass', (.008, .009, .011), rough=.45)
    glass.node_tree.nodes['Principled BSDF'].inputs['Specular IOR Level'].default_value = .15
    gv_, gf = mh.box_mesh(c + N * (PH[2] / 2 + .002), L, Wd, N, (PH[0] - .05, PH[1] - .05, .004))
    o = mh.make_mesh('fp_phone_glass', xf(mh.to_game(gv_)), gf, mat=glass, smooth=False)
    mh._recalc(o)
    objs.append(tag(o, .04))
    # thin metal rim round the front face: a soft edge highlight, not a frame
    rim = mh.flat_material('phone_rim', (.24, .24, .25), rough=.3)
    fz = c + N * (PH[2] / 2 - .005)
    for d, ext, ax in ((L, PH[1], Wd), (-L, PH[1], Wd), (Wd, PH[0], L), (-Wd, PH[0], L)):
        hf = (PH[0] if ax is Wd else PH[1]) / 2
        bv, bf = mh.box_mesh(fz + d * (hf - .008), ax, np.cross(N, ax), N, (ext, .018, .014))
        o = mh.make_mesh('fp_rim', xf(mh.to_game(bv)), bf, mat=rim, smooth=False)
        mh._recalc(o)
        objs.append(tag(o, .07))
    # camera bump on the BACK, top (away from the player)
    cb, cf = mh.box_mesh(c - N * (PH[2] / 2 + .01) + L * (PH[0] / 2 - .17) - Wd * .12, L, Wd, N, (.16, .12, .02))
    o = mh.make_mesh('fp_phone_cam', xf(mh.to_game(cb)), cf, mat=mh.flat_material('phone_cam', (.10, .10, .11), rough=.2), smooth=False)
    mh._recalc(o)
    objs.append(tag(o, .05))
    hand = bl.join(objs, 'fp_phone_hand')
    hand['kind'] = 'vc'
    hand['lm'] = 'main'
    # glow: the torch LED only (on the back, top)
    led_p = c - N * (PH[2] / 2 + .012) + L * (PH[0] / 2 - .17) + Wd * .05
    lv, lf, _ = mh.ellipsoid(led_p, .035, .035, .012, 8, 4, frame(L, Wd))
    ledm = mh.flat_material('phone_led', (1, 1, 1), emit=(1.0, .97, .9), strength=3.0)
    gl = mh.make_mesh('fp_led', xf(mh.to_game(lv)), lf, mat=ledm)
    gl = bl.join([gl], 'fp_phone_glow')
    gl['kind'] = 'glow'
    # torch bloom: a soft disc behind the phone at the LED, peeking over the top edge toward the eye (node fp_phone_flare)
    hv, hf, _ = mh.ellipsoid(led_p - N * .03 + L * .06, .16, .16, .004, 16, 4, frame(L, Wd))
    fm = mh.flat_material('phone_flare0', (1, 1, 1), emit=(1.0, .96, .88), strength=2.0)
    flare = bl.join([mh.make_mesh('fp_flare0', xf(mh.to_game(hv)), hf, mat=fm)], 'fp_phone_flare')
    flare['kind'] = 'glow'
    led_g = xf(mh.to_game(led_p[None]))[0]
    fwd = -n_cam
    return hand, gl, flare, led_g, fwd


def run(tier):
    import bpy
    from mathutils import Vector, Matrix
    bl.reset(threads=2)
    mh.reset_cache()
    bl.world(color=(.02, .022, .03), strength=1.0)
    hand, gl, flare, led, fwd = build(tier)
    # armature `fp_phone` with bones root + led (for attaching the torch light)
    arm = bpy.data.armatures.new('fp_phone_rig')
    ob = bpy.data.objects.new('fp_phone', arm)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    r = arm.edit_bones.new('root')
    r.head, r.tail = Vector((0, 0, 0)), Vector((0, .05, 0))
    b = arm.edit_bones.new('led')
    b.head = bl.gv(*led)
    b.tail = bl.gv(*(led + fwd * .05))
    b.parent = r
    bpy.ops.object.mode_set(mode='OBJECT')
    ob['dyn'] = 'fp_phone'
    for o, kind in ((hand, 'vc'), (gl, 'glow'), (flare, 'glow')):
        vg = o.vertex_groups.new(name='root')
        vg.add(list(range(len(o.data.vertices))), 1.0, 'REPLACE')
        o['kind'] = kind
        A.attach(o, ob)
    # bake: a soft key from the screen/torch side + dim ambient
    bl.area((.15, -.05, -.05), (.3, .3), (.105, -.115, -.30), color=(.75, .82, 1.0), power=1.2, name='screen_spill')
    bl.area((-.6, .6, .2), (1, 1), (.1, -.1, -.3), color=(.5, .55, .7), power=4, name='room_fill')
    if os.environ.get('NOBAKE') != '1':
        A.bake_vc([hand])
        # readable in the dark: a per-vertex floor in the baked light (skin ~0.085: ~0.08 of full brightness after
        # vc_scale x gain), then the knuckle/crease multiplier
        me = hand.data
        ca = me.color_attributes['Col']
        arr = np.zeros(len(ca.data) * 4, np.float32)
        ca.data.foreach_get('color', arr)
        arr = arr.reshape(-1, 4)
        lv = np.zeros(len(me.loops), np.int64)
        me.loops.foreach_get('vertex_index', lv)
        fl = np.zeros(len(me.vertices), np.float32)
        me.attributes['flr'].data.foreach_get('value', fl)
        km = np.zeros(len(me.vertices), np.float32)
        me.attributes['knm'].data.foreach_get('value', km)
        if ca.domain == 'POINT':
            lv = np.arange(len(me.vertices))
        arr[:, :3] = np.clip(np.maximum(arr[:, :3], fl[lv, None]) * (1 + km[lv, None]), 0, 1)
        ca.data.foreach_set('color', arr.ravel())
    for k in ('flr', 'knm'):
        if k in hand.data.attributes:
            hand.data.attributes.remove(hand.data.attributes[k])
    if tier == 'hd' or os.environ.get('PREV_LIGHT') == '1':
        tag = '' if tier == 'hd' else '_light'
        moon = bl.area((-.4, .5, .3), (.6, .6), (.07, -.1, -.3), color=(.5, .6, .85), power=.6, name='prev_moon')
        bl.preview(os.path.join(PREV, f'v8_chars_fp_phone_view{tag}.png'), (0, 0, 0), (0, -.05, -1), lens=22, res=(540, 960), samples=32)
        bpy.data.objects.remove(moon)
        mh.qa_render(os.path.join(PREV, f'v8_chars_fp_phone_side{tag}.png'), (.45, .05, -.1), (.1, -.1, -.3), lens=40, res=(540, 540), samples=16)
    p = A.export('hands_fp', tier, [ob], extra_manifest=dict(led_bone='led', space='camera: parent fp_phone to the camera'))
    print('[fp] stats', tier, A.glb_stats(p), 'led', np.round(led, 3).tolist(), flush=True)


if __name__ == '__main__':
    for t in TIERS:
        run(t)
