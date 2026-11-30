"""First-person hand for YOU (Om, 16): the right hand + forearm holding a 2016 smartphone with the torch on.
CAMERA SPACE: parent the node `fp_phone` to the camera (origin = the eye, -Z = view direction, +Y up, +X right); at
identity it sits low-right in a portrait view, screen toward the eye, the torch LED on the back pointing forward.
Meshes: `fp_phone_hand` (arm + phone body + metal rim; vertex-coloured, baked soft light with a ~0.085 floor so it reads in
the dark), `fp_phone_glow` (screen glow + LED, kind glow), `fp_phone_flare` (torch bloom discs behind the phone at the LED,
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
    if T['body'] == 'base':
        fids = [i for i in h.body_faces if keep[h.base['faces'][i]].all()]
        body = mh.body_asset(h, fids)
        body = mh.sub_asset(body, np.arange(len(body.faces)))
        body.W = W[body.vmap]
    else:
        body = mh.fit('data/proxymeshes/male1591/male1591.proxy', h)
        kv = keep[body.refs].all(1)
        body = mh.sub_asset(body, np.array([kv[f].all() for f in body.faces]))
    P.add('body', body, skin)
    # pose: palm toward the eye, fingers pointing to his left across the phone back, curled round its left edge
    rig.fk()
    s = 'r'
    sh = rig.gpos('upperarm_r')
    hd = nrm(np.array([1.0, .2, .1]))             # MH: +x = his left
    pn = nrm(np.array([0, -.1, -1.0]))            # palm faces back (toward his eyes)
    for f, a, sp in (('index', (.55, .8, .6), -.06), ('middle', (.6, .85, .6), 0), ('ring', (.65, .85, .6), .05),
                     ('pinky', (.7, .85, .55), .1), ('thumb', (.15, .25, .2), 0)):
        mh.curl(rig, s, f, a, spread=sp)
    wr = sh + np.array([-1.0, -.6, 3.4])
    mh.ik_arm(rig, s, wr, (-1, -.8, -.3), hd, pn, twist_share=.6)
    rig.fk()
    pos = P.posed()['body']
    c0 = F.palm_centre(P, s)
    hdw, pnw, ltw = F.hand_frame(rig, s)
    N = pnw
    td = F.thumb_dir(rig, s, c0)
    L = nrm(td - N * td.dot(N))                   # phone long axis = the thumb side (up)
    Wd = np.cross(N, L)
    c = c0 + N * (PH[2] / 2 + .05) + nrm(hdw - N * hdw.dot(N)) * .30
    # clearance against the PALM only (the fingers are meant to wrap round the edge)
    pw = W[body.vmap, rig.bi['hand_r']] if hasattr(body, 'vmap') else rig.asset_weights(body)[:, rig.bi['hand_r']]
    rel = pos - c
    inside = (np.abs(rel @ L) < PH[0] / 2 - .1) & (np.abs(rel @ Wd) < PH[1] / 2 - .1) & (pw > .6)
    if inside.any():
        pen = (rel[inside] @ N).max() + PH[2] / 2
        if pen > -.01:
            c = c + N * (pen + .01)
    # camera mapping: phone screen centre at camera (.105,-.115,-.30) m, screen normal toward the eye, top tilted away
    target_c = np.array([.075, -.12, -.31])
    n_cam = nrm(np.array([-.25, .32, 1.0]))       # game camera space: toward the eye (+Z), from below-right
    l_cam = nrm(np.array([-.12, 1.0, -.30]))
    l_cam = nrm(l_cam - n_cam * l_cam.dot(n_cam))
    w_cam = np.cross(n_cam, l_cam)
    # MH-space frame (L, Wd, N) -> game camera frame. to_game flips x,z, so build in game coords
    G = lambda v: mh.to_game(np.atleast_2d(v))[0] - mh.to_game(np.zeros((1, 3)))[0]
    Lg, Wg, Ng = nrm(G(L)), nrm(G(Wd)), nrm(G(N))
    Rm = np.stack([l_cam, np.cross(n_cam, l_cam), n_cam], 1) @ np.linalg.inv(np.stack([Lg, np.cross(Ng, Lg), Ng], 1))
    cg = mh.to_game(c[None])[0]
    xf = lambda gv: (gv - cg) @ Rm.T + target_c
    objs = []
    ob = mh.make_mesh('fp_arm', xf(mh.to_game(pos)), body.faces, body.fuv, body.vt, skin)
    objs.append(ob)
    pv, pf = mh.box_mesh(c, L, Wd, N, PH)
    case = mh.flat_material('phone_case', (.05, .052, .056), rough=.35)
    o = mh.make_mesh('fp_phone_body', xf(mh.to_game(pv)), pf, mat=case, smooth=False)
    mh._recalc(o)
    objs.append(o)
    # metal rim round the front face (reads as a phone, not a hole) + a lighter bezel line
    rim = mh.flat_material('phone_rim', (.50, .50, .52), rough=.25)
    fz = c + N * (PH[2] / 2 - .005)
    for d, ext, ax in ((L, PH[1], Wd), (-L, PH[1], Wd), (Wd, PH[0], L), (-Wd, PH[0], L)):
        half = (PH[0] if ax is Wd else PH[1]) / 2
        bv, bf = mh.box_mesh(fz + d * (half - .012), ax, np.cross(N, ax), N, (ext, .03, .02))
        o = mh.make_mesh('fp_rim', xf(mh.to_game(bv)), bf, mat=rim, smooth=False)
        mh._recalc(o)
        objs.append(o)
    # camera bump on the BACK, top (away from the player)
    cb, cf = mh.box_mesh(c - N * (PH[2] / 2 + .01) + L * (PH[0] / 2 - .17) - Wd * .12, L, Wd, N, (.16, .12, .02))
    o = mh.make_mesh('fp_phone_cam', xf(mh.to_game(cb)), cf, mat=mh.flat_material('phone_cam', (.10, .10, .11), rough=.2), smooth=False)
    mh._recalc(o)
    objs.append(o)
    hand = bl.join(objs, 'fp_phone_hand')
    hand['kind'] = 'vc'
    hand['lm'] = 'main'
    glow = []
    sv, sf = mh.box_mesh(c + N * (PH[2] / 2 + .002), L, Wd, N, (PH[0] * .88, PH[1] * .9, .004))
    scr = mh.flat_material('phone_screen_on', (0, 0, 0), emit=(.16, .22, .30), strength=1.0)
    glow.append(mh.make_mesh('fp_screen', xf(mh.to_game(sv)), sf, mat=scr, smooth=False))
    led_p = c - N * (PH[2] / 2 + .012) + L * (PH[0] / 2 - .17) + Wd * .05
    lv, lf, _ = mh.ellipsoid(led_p, .035, .035, .012, 8, 4, frame(L, Wd))
    ledm = mh.flat_material('phone_led', (1, 1, 1), emit=(1.0, .97, .9), strength=3.0)
    glow.append(mh.make_mesh('fp_led', xf(mh.to_game(lv)), lf, mat=ledm))
    gl = bl.join(glow, 'fp_phone_glow')
    gl['kind'] = 'glow'
    # torch bloom: a soft disc behind the phone at the LED, peeking over the top edge toward the eye (node fp_phone_flare)
    fl = []
    for k, (r, st) in enumerate(((.30, 1.2), (.18, 3.0))):
        hv, hf, _ = mh.ellipsoid(led_p - N * (.03 + .01 * k) + L * .08, r, r, .004, 16, 4, frame(L, Wd))
        fm = mh.flat_material(f'phone_flare{k}', (1, 1, 1), emit=(1.0, .96, .88), strength=st)
        fl.append(mh.make_mesh(f'fp_flare{k}', xf(mh.to_game(hv)), hf, mat=fm))
    flare = bl.join(fl, 'fp_phone_flare')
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
        # readable in the dark: an emissive-like floor in the baked light (~0.08 of full brightness after vc_scale x gain)
        ca = hand.data.color_attributes['Col']
        arr = np.zeros(len(ca.data) * 4, np.float32)
        ca.data.foreach_get('color', arr)
        arr = arr.reshape(-1, 4)
        arr[:, :3] = np.maximum(arr[:, :3], .085)
        ca.data.foreach_set('color', arr.ravel())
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
