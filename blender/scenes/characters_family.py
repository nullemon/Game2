"""v8 family NPCs, SKINNED + ANIMATED (blender/family.py builders on MakeHuman CC0 data, blender/family_anim.py clips).
One scene per character, two tiers each (same skeleton + clips):
  characters_<name>.glb (LIGHT: proxy body, decimated clothes, 512 textures) + characters_<name>_hd.glb (HD) + .json
  names: cousin, sister, alka, cousin2, mom (the car's Mum standing, same human/saree)
Node `<name>` = armature root at the feet, facing -Z. Meshes `<name>_body` and `<name>_props` (the duffel bag on bone
`bag` and the steel ladle on bone `ladle`, both children of `hand_r`, scale-keyed: 1 in <name>_carry_bag / <name>_cook,
~0 otherwise). Bind pose = relaxed standing (vertex colours baked in it). Lip-sync bones: `head`, `jaw`.
Clips <name>_{idle,talk,walk,run,sit_idle,sit_eat,sit_floor,bed_relax,lie_sleep,laugh,wave,carry_bag,cook,point,
startled_jump,look_worried,stand_confused,run_in}: see the conventions in blender/family_anim.py.
Run: CHARS=cousin,sister TIERS=light,hd QUICK=1 python scenes/characters_family.py"""
import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..')); import bl
import math, json
import numpy as np
import mh
import mh_anim as A
import family as F
import family_anim as FA
from mh import rotm, nrm

PREV = os.path.join(os.path.dirname(__file__), '..', 'out', 'previews')
os.makedirs(PREV, exist_ok=True)
TIERS = os.environ.get('TIERS', 'light,hd').split(',')
CHARS = os.environ.get('CHARS', 'cousin,sister,alka,cousin2,mom').split(',')
KIND = dict(cousin='m', cousin2='m', sister='f', alka='f', mom='f')
PROPS = ('bag', 'ladle')


def light_rig():
    floor = bl.material('occ_floor', color=(.09, .075, .06), kind='vc')
    mh.occluder('occ_floor', (0, -.05, 0), (6, .1, 6), floor)
    mh.occluder('occ_roof', (0, 2.75, .6), (5, .08, 4.5), floor)
    bl.point((-1.25, 2.35, -1.35), color=(1.0, .62, .30), power=150, radius=.06, name='lamp_warm')
    bl.sun((.35, .9, 1.4), color=(.55, .66, .92), strength=.45, angle=.12, name='moon')
    bl.area((1.6, 1.4, 1.2), (1.2, 1.2), (0, 1.2, 0), color=(.45, .55, .8), power=6, name='sky_fill')


def mangalsutra(P, full, torso, off):
    """black-bead chain with a small gold pendant, on the posed chest (MH) -> list of (verts game, faces, mat)"""
    rig = P.rig
    g = rig.gpos
    nk, sp3 = g('neck_01'), g('spine_03')
    lat, up, fw = A.chest_axes(rig, 'spine_03')
    pts = []
    for a in np.linspace(-1, 1, 15):
        side = math.sin(a * math.pi / 2)
        drop = (1 - abs(a) ** 1.6)
        pts.append(nk + lat * side * .95 - up * (.35 + 1.6 * drop) + fw * (.25 + .55 * drop) - fw * .55 * (abs(a) > .85))
    pts = np.array(pts)
    pts = torso.push(torso.snap(pts, .07), .07)
    for _ in range(2):
        pts[1:-1] = (pts[:-2] + 2 * pts[1:-1] + pts[2:]) / 4
        pts = torso.push(pts, .06)
    v, f = mh.flat_tube(pts, [fw] * len(pts), .05, .05, sides=5)
    out = [(mh.to_game(v, off=off), f, mh.flat_material('beads_black', (.012, .012, .014), rough=.25))]
    pc = pts[len(pts) // 2] - up * .12
    ev, ef, _ = mh.ellipsoid(pc, .1, .14, .04, 8, 6)
    out.append((mh.to_game(ev, off=off), ef, P.gold))
    return out


def build(name, tier):
    P = F.BUILDERS[name](tier)
    rig = P.rig
    kind = KIND[name]
    F.pose_stand(P, kind)
    bind = A.snapshot(rig)
    pos = P.posed()
    h = P.h
    full = rig.skin(h.co, rig.W)
    saree = hasattr(P, 'saree_mat')
    kurti = name == 'sister'
    if saree or kurti:
        surf = mh.fix_skirt(P, pos)
    ymin = pos['body'][:, 1].min()
    off = np.array([0, -ymin * .1 + mh.SOLE, 0])
    sp = A.Space(off, (0, 0, 0))
    # ---- props: grip point in the right palm (bind pose)
    grip = F.palm_centre(P, 'r')
    hd, pn, lt = F.hand_frame(rig, 'r')
    td = F.thumb_dir(rig, 'r', grip)
    shaft = nrm(-td + .35 * hd)
    wr = rig.gpos('hand_r')
    extra = [('bag', 'hand_r', grip, grip + np.array([0, -3.0, 0])), ('ladle', 'hand_r', grip, grip + shaft * 3.0)]
    props_names = PROPS
    if name == 'cousin2':
        lparts, fbase = F.lighter_mesh(grip, td, hd)
        extra += [('lighter', 'hand_r', grip, grip + td * 1.0), ('flame', 'lighter', fbase, fbase + td * .4)]
        props_names = PROPS + ('lighter', 'flame')
    arm = A.build_armature(name, rig, sp, extra)
    names = A.bone_names(rig, extra)
    nb = len(names)
    objs, gd = [], {}
    for p in P.pieces:
        a = p.asset
        g = mh.to_game(pos[p.name], off=off)
        gd[p.name] = g
        o = mh.make_mesh(f'{name}_{p.name}', g, a.faces, a.fuv, a.vt, p.mat)
        if p.name == 'clothes' and (saree or kurti):
            mh._recalc(o)
        A.set_weights(o, A.pad_W(a.W, nb), names)
        objs.append(o)
    bodyW = A.pad_W(P.pieces[0].asset.W, nb)
    feet = bodyW[:, [names.index(b) for b in ('foot_l', 'foot_r', 'ball_l', 'ball_r')]].sum(1) > .3
    for o in mh.feet_chappals(P, gd, name):
        A.set_weights(o, A.near_W(gd['body'], bodyW, A.obj_verts_game(o), mask=feet), names)
        objs.append(o)
    fullW = A.pad_W(rig.W, nb)
    tw = rig.W[:, [rig.bi[b] for b in ('pelvis', 'spine_01', 'spine_02', 'spine_03', 'neck_01', 'clavicle_l', 'clavicle_r')]].sum(1)
    tf = [f for i in h.body_faces for f in [h.base['faces'][i]] if (tw[f] > .6).all()]
    torso = mh.Surf(full, tf)
    if saree:
        pv, pf, pfu, puv = mh.build_pallu(rig, surf, torso=torso)
        o = mh.make_mesh(f'{name}_pallu', mh.to_game(pv, off=off), pf, pfu, puv, P.saree_mat)
        mh._recalc(o)
        A.set_weights(o, A.near_W(full, fullW, pv, k=8, mask=tw > .6), names)
        objs.append(o)
        cols = {'gold': P.gold, 'red': mh.flat_material('bangle_red', (.33, .03, .03), rough=.3),
                'green': mh.flat_material('bangle_green', (.03, .20, .06), rough=.2)}
        for s in ('l', 'r'):
            w = rig.gpos('hand_' + s)
            el = rig.gpos('lowerarm_' + s)
            ax = nrm(w - el)
            seq = [P.bangles[k % len(P.bangles)] for k in range(4 if name == 'alka' else 3)]
            for k, col in enumerate(seq):
                v, f = mh.ring_mesh(w - ax * (.22 + .085 * k), ax, .29 + .012 * k, .024)
                ob = mh.make_mesh(f'{name}_bangle{s}{k}', mh.to_game(v, off=off), f, mat=cols[col])
                A.set_weights(ob, A.onehot_W(len(v), names, 'lowerarm_' + s), names)
                objs.append(ob)
        if P.mangalsutra:
            for k, (v, f, m) in enumerate(mangalsutra(P, full, torso, off)):
                ob = mh.make_mesh(f'{name}_mangal{k}', v, f, mat=m)
                A.set_weights(ob, A.near_W(mh.to_game(full, off=off), fullW, v, k=6, mask=tw > .6), names)
                objs.append(ob)
    body = A.finish_mesh(objs, f'{name}_body', arm)
    # ---- props mesh
    bag_m = mh.flat_material('bag_navy', (.035, .05, .11), rough=.75)
    strap_m = mh.flat_material('bag_strap', (.02, .02, .022), rough=.6)
    steel = mh.flat_material('steel', (.42, .42, .43), rough=.25)
    po = []
    for k, (v, f, key) in enumerate(F.bag_mesh(grip)):
        ob = mh.make_mesh(f'{name}_bag{k}', mh.to_game(v, off=off), f, mat=bag_m if key == 'bag' else strap_m, smooth=key == 'bag')
        mh._recalc(ob)
        A.set_weights(ob, A.onehot_W(len(v), names, 'bag'), names)
        po.append(ob)
    v, f = F.ladle_mesh(grip, shaft)
    ob = mh.make_mesh(f'{name}_ladle', mh.to_game(v, off=off), f, mat=steel)
    mh._recalc(ob)
    A.set_weights(ob, A.onehot_W(len(v), names, 'ladle'), names)
    po.append(ob)
    flame = None
    if name == 'cousin2':
        red = mh.flat_material('lighter_red', (.30, .02, .02), rough=.3)
        cap = mh.flat_material('lighter_cap', (.35, .35, .36), rough=.3)
        for k, (v, f, key) in enumerate(lparts):
            ob = mh.make_mesh(f'{name}_lighter{k}', mh.to_game(v, off=off), f, mat=red if key == 'lighter' else cap, smooth=False)
            mh._recalc(ob)
            A.set_weights(ob, A.onehot_W(len(v), names, 'lighter'), names)
            po.append(ob)
        v, f = F.flame_mesh(fbase, td)
        fm = mh.flat_material('flame', (1, 1, 1), emit=(1.0, .62, .22), strength=3.0)
        ob = mh.make_mesh(f'{name}_flame', mh.to_game(v, off=off), f, mat=fm)
        A.set_weights(ob, A.onehot_W(len(v), names, 'flame'), names)
        flame = A.finish_mesh([ob], f'{name}_flame', arm, kind='glow')
        flame.visible_shadow = False
    props = A.finish_mesh(po, f'{name}_props', arm)
    props.visible_shadow = False
    # hand-frame coordinates (bind) for the cook clip
    B = np.stack([hd, pn, lt], 1)
    ctx = dict(P=P, rig=rig, bind=bind, sp=sp, off=off, kind=kind, saree=saree, props=props_names, flame=flame, lighter_local=B.T @ td,
               ground=float(ymin - mh.SOLE * 10), ladle_local=B.T @ shaft, palm_local=B.T @ (grip - wr), ladle_grip=3.0 + .38 * 1.6)
    A.restore(rig, bind)
    ctx['st'] = A.Stand(P)
    ctx['armL'] = A.ArmPose.capture(rig, 'l', (.3, 0, -1))
    ctx['armR'] = A.ArmPose.capture(rig, 'r', (-.3, 0, -1))
    ht = float(mh.to_game(pos['body'], off=off)[:, 1].max())
    print(f'[fam] {name} {tier} tris body {mh.ob_tris(body)} props {mh.ob_tris(props)} bones {nb} height {ht:.3f} m', flush=True)
    ctx['height'] = ht
    return arm, body, props, ctx


# ------------------------------------------------------------------ previews

def turnaround(name, arm, tag):
    from PIL import Image, ImageDraw
    tmpd = os.path.join(bl.WORK, 'tmp_strip')
    os.makedirs(tmpd, exist_ok=True)
    ims = []
    A.rest(arm)
    import bpy
    pr = [o for o in (bpy.data.objects.get(f'{name}_props'), bpy.data.objects.get(f'{name}_flame')) if o]
    for o in pr:
        o.hide_render = True
    for k, ang in enumerate((0, 90, 180, 270)):
        a = math.radians(ang)
        eye = (math.sin(a) * 2.9, 1.15, -math.cos(a) * 2.9)
        p = os.path.join(tmpd, f'{name}_turn{k}.png')
        mh.qa_render(p, eye, (0, .88, 0), lens=36, res=(300, 520), samples=12)
        ims.append(Image.open(p).convert('RGB'))
    p = os.path.join(tmpd, f'{name}_face.png')
    hb = arm.matrix_world @ arm.pose.bones['head'].head
    hg = (hb.x, hb.z + .03, -hb.y)
    mh.qa_render(p, (hg[0] + .12, hg[1] + .02, hg[2] - .62), hg, lens=50, res=(300, 520), samples=16)
    ims.append(Image.open(p).convert('RGB'))
    out = Image.new('RGB', (300 * len(ims), 520))
    for i, im in enumerate(ims):
        out.paste(im, (300 * i, 0))
    ImageDraw.Draw(out).text((6, 6), f'{name} ({tag})', fill=(255, 255, 0))
    out.save(os.path.join(PREV, f'v8_chars_{name}_turnaround{tag}.png'))
    for o in pr:
        o.hide_render = False


VIEW = {  # clip -> (eye, look)
    'default': ((1.3, 1.3, -2.6), (0, .9, 0)),
    'walk': ((-2.8, 1.2, -.6), (0, .9, 0)), 'run': ((-2.8, 1.2, -.6), (0, .9, 0)), 'carry_bag': ((-2.4, 1.3, -1.6), (0, .9, 0)),
    'sit_idle': ((1.5, 1.2, -2.0), (0, .75, 0)), 'sit_eat': ((1.6, 1.25, -1.6), (0, .85, -.1)),
    'sit_floor': ((1.2, 1.1, -2.0), (0, .45, -.1)), 'bed_relax': ((-1.8, 1.3, -1.6), (0, .45, -.3)),
    'lie_sleep': ((-1.6, 1.5, -.6), (0, .2, .3)), 'run_in': ((-3.2, 1.3, -1.0), (0, .9, 1.0)),
    'startled_jump': ((-2.4, 1.3, -1.6), (0, .9, .1)), 'cook': ((1.5, 1.4, -1.4), (0, 1.0, -.2)),
    'lighter': ((.7, 1.05, -1.5), (0, .75, -.15)),
}


def contact_sheet(name, arm, clips, tag, n=6, res=(170, 250)):
    from PIL import Image, ImageDraw
    rows = []
    for c in clips:
        suf = c.name[len(name) + 1:]
        eye, lk = VIEW.get(suf, VIEW['default'])
        p = os.path.join(bl.WORK, 'tmp_strip', f'{c.name}_row.png')
        A.clip_strip(p, arm, c.name, n, eye, lk, res=res, samples=6, lens=30)
        rows.append(Image.open(p).convert('RGB'))
    W = max(r.width for r in rows)
    sheet = Image.new('RGB', (W, sum(r.height for r in rows)))
    y = 0
    for r in rows:
        sheet.paste(r, (0, y))
        y += r.height
    sheet.save(os.path.join(PREV, f'v8_chars_{name}_clips{tag}.png'))


def run(name, tier):
    import bpy
    bl.reset(threads=2)
    bpy.context.scene.render.fps = A.FPS
    mh.reset_cache()
    bl.world(color=(.012, .018, .034), strength=1.0)
    arm, body, props, ctx = build(name, tier)
    light_rig()
    A.attach(body, arm)
    A.attach(props, arm)
    if ctx.get('flame') is not None:
        A.attach(ctx['flame'], arm)
    if os.environ.get('NOBAKE') != '1':
        A.bake_vc_two([body, props], arm)
    tag = '' if tier == 'hd' else '_light'
    if os.environ.get('TURN') == '1':
        turnaround(name, arm, tag)
        return
    FA.SPEED.clear()
    cl = FA.family_clips(ctx, name, skip=tuple(x for x in os.environ.get('SKIP', '').split(',') if x))
    only = os.environ.get('ONLY')
    if only:
        cl = [c for c in cl if c.name[len(name) + 1:] in only.split(',')]
    A.bake_clips(arm, ctx['rig'], ctx['sp'], ctx['bind'], cl, extra_bones=[(b,) for b in ctx['props']])
    for k in ('ik_err', 'ik_err_run'):
        if ctx.get(k):
            print(f'[fam] {name} {k} max (dm):', round(max(ctx[k]), 3), flush=True)
    if os.environ.get('NOPREV') != '1' and (tier == 'hd' or os.environ.get('PREV_LIGHT') == '1'):
        turnaround(name, arm, tag)
        contact_sheet(name, arm, cl, tag)
    if os.environ.get('NOEXPORT') == '1':
        return
    man = dict(speeds={k: v for k, v in FA.SPEED.items()}, run_in_dist=round(ctx.get('run_in_dist', 0) / 1, 3),
               height=round(ctx['height'], 3), seat=dict(chair_seat_y=ctx.get('seat_h', FA.SEAT_H), chair_hip_z=FA.SEAT_Z))
    p = A.export(f'characters_{name}', tier, [arm], extra_manifest=man)
    print(f'[fam] stats {name} {tier}', A.glb_stats(p), flush=True)


if __name__ == '__main__':
    for nm in CHARS:
        for t in TIERS:
            run(nm, t)
