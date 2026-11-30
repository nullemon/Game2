"""First-person hand for YOU (Om, 16): the right hand + forearm holding a 2016 smartphone with the torch on.
CAMERA SPACE: parent the node `fp_phone` to the camera (origin = the eye, -Z = view direction, +Y up, +X right); at
identity it sits low-right in a portrait view, screen toward the eye, the torch LED on the back pointing forward.
Meshes: `fp_phone_hand` (arm + phone body; vertex-coloured, baked soft light), `fp_phone_glow` (screen glow + LED, kind
glow: the game can dim/flicker it). The empty bone `led` (child of `root`) sits at the torch LED, pointing forward:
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
    # pose: forearm forward/up, palm toward the eye, fingers up-left around the phone
    rig.fk()
    s = 'r'
    sh = rig.gpos('upperarm_r')
    hd = nrm(np.array([.25, 1.0, .15]))           # MH: +x = his left
    pn = nrm(np.array([0, -.15, -1.0]))           # palm faces back (toward his eyes)
    for f, a, sp in (('index', (.25, .35, .25), -.05), ('middle', (.3, .4, .3), 0), ('ring', (.38, .45, .3), .05),
                     ('pinky', (.45, .5, .3), .1), ('thumb', (.1, .35, .3), 0)):
        mh.curl(rig, s, f, a, spread=sp)
    wr = sh + np.array([-.2, -.6, 3.6])
    mh.ik_arm(rig, s, wr, (-1, -.8, -.3), hd, pn, twist_share=.6)
    rig.fk()
    pos = P.posed()['body']
    c0 = F.palm_centre(P, s)
    hdw, pnw, ltw = F.hand_frame(rig, s)
    # phone on the palm (screen toward the eye = +pn), long axis along the fingers, raised so the top clears them
    N = pnw
    L = nrm(hdw - N * hdw.dot(N))
    Wd = np.cross(N, L)
    hand_pts = pos[W[body.vmap if hasattr(body, 'vmap') else np.arange(len(pos)), rig.bi['hand_r']] > -1] if False else pos
    c = c0 + N * (PH[2] / 2 + .06) + L * .35
    # clearance: push the phone out until no hand vertex is in front of its back face (fingers stay behind it)
    rel = pos - c
    inside = (np.abs(rel @ L) < PH[0] / 2) & (np.abs(rel @ Wd) < PH[1] / 2)
    if inside.any():
        pen = (rel[inside] @ N).max() + PH[2] / 2
        if pen > -.02:
            c = c + N * (pen + .02)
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
    case = mh.flat_material('phone_case', (.015, .016, .018), rough=.35)
    o = mh.make_mesh('fp_phone_body', xf(mh.to_game(pv)), pf, mat=case, smooth=False)
    mh._recalc(o)
    objs.append(o)
    # camera bump on the back, top
    cb, cf = mh.box_mesh(c - N * (PH[2] / 2 + .01) + L * (PH[0] / 2 - .17) - Wd * .12, L, Wd, N, (.16, .12, .02))
    o = mh.make_mesh('fp_phone_cam', xf(mh.to_game(cb)), cf, mat=mh.flat_material('phone_cam', (.04, .04, .045), rough=.2), smooth=False)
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
    for o in (hand, gl):
        mh._recalc(o) if o is gl else None
    led_g = xf(mh.to_game(led_p[None]))[0]
    fwd = -n_cam
    return hand, gl, led_g, fwd


def run(tier):
    import bpy
    from mathutils import Vector, Matrix
    bl.reset(threads=2)
    mh.reset_cache()
    bl.world(color=(.02, .022, .03), strength=1.0)
    hand, gl, led, fwd = build(tier)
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
    for o, kind in ((hand, 'vc'), (gl, 'glow')):
        vg = o.vertex_groups.new(name='root')
        vg.add(list(range(len(o.data.vertices))), 1.0, 'REPLACE')
        o['kind'] = kind
        A.attach(o, ob)
    # bake: a soft key from the screen/torch side + dim ambient
    bl.area((.15, -.05, -.05), (.3, .3), (.105, -.115, -.30), color=(.75, .82, 1.0), power=1.2, name='screen_spill')
    bl.area((-.6, .6, .2), (1, 1), (.1, -.1, -.3), color=(.5, .55, .7), power=4, name='room_fill')
    if os.environ.get('NOBAKE') != '1':
        A.bake_vc([hand])
    if tier == 'hd' or os.environ.get('PREV_LIGHT') == '1':
        tag = '' if tier == 'hd' else '_light'
        bl.preview(os.path.join(PREV, f'v8_chars_fp_phone_view{tag}.png'), (0, 0, 0), (0, -.05, -1), lens=22, res=(540, 960), samples=32)
        mh.qa_render(os.path.join(PREV, f'v8_chars_fp_phone_side{tag}.png'), (.45, .05, -.1), (.1, -.1, -.3), lens=40, res=(540, 540), samples=16)
    p = A.export('hands_fp', tier, [ob], extra_manifest=dict(led_bone='led', space='camera: parent fp_phone to the camera'))
    print('[fp] stats', tier, A.glb_stats(p), 'led', np.round(led, 3).tolist(), flush=True)


if __name__ == '__main__':
    for t in TIERS:
        run(t)
