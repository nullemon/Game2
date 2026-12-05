"""The Watcher: a pale, too-thin woman in a grey-white wet saree, long wet black hair hanging over her face,
bare feet. MakeHuman (CC0) female body (blender/mh.py) with thin-limb/long-neck/long-finger targets plus
extra bone-length stretching; SKINNED + ANIMATED with blender/mh_anim.py.
Outputs game/assets/baked/watcher.glb (LIGHT: proxy body, 512 textures) + watcher_hd.glb (HD) + watcher.json.
Node `watcher` = armature root at the feet, facing -Z (like Dad). Meshes: `watcher_body` (skin, saree,
eyes, teeth, back hair) and `watcher_hair` (alpha-cut front hair cards).
Clips: watcher_idle (loop), watcher_walk (loop, in place), watcher_lunge (1.0 s one-shot, root moves
forward ~0.55 m toward the camera; jaw opens, hair parts).
Bones: the usual MakeHuman game-engine rig + `jaw` (child of `head`) + `hair_l`/`hair_r` (front hair)."""
import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..')); import bl
import math
import numpy as np
import mh
import mh_anim as A
from mh import rotm, nrm, smoothstep, s2l, l2s
from mh_anim import breathe, look, hips, spine

PREV = os.path.join(os.path.dirname(__file__), '..', 'out', 'previews')
os.makedirs(PREV, exist_ok=True)
TIERS = os.environ.get('TIERS', 'light,hd').split(',')
X, Y, Z = np.eye(3)
WALK_T = 2.4                 # s per creeping cycle (two steps)
WALK_V = .36                 # m/s root speed for watcher_walk at 1x
LUNGE_Z = .55                # m the root travels forward during watcher_lunge
LUNGE_FACE_ELEV = .06        # rad: face direction during the lunge (0 = level, + = up)
HAIR_PART, HAIR_BACK = .97, .62
GLIDE_V = 1.6                # m/s root speed for watcher_glimpse_walk
TURN_V = .7 / 1.05           # m/s root speed during the 2 steps of watcher_turn_away (from 0.95 s, toward +Z)   # lunge hair sweep (aim = sideways part, -1 down, backward)
SKIN = (.66, .66, .65)       # sRGB median skin tone: pale grey
WET = os.environ.get('WET', '1') == '1'   # v8 darker/wetter look: deeper under-eyes + mouth, longer fingers, eye shine
FINGER_STRETCH = 1.42 if WET else 1.3


# ------------------------------------------------------------------ body

def watcher_human():
    d = {}
    for s in ('l', 'r'):
        d.update({f'arms/{s}-upperarm-scale-horiz-decr': 1.0, f'arms/{s}-upperarm-scale-depth-decr': 1.0,
                  f'arms/{s}-upperarm-fat-decr': 1.0, f'arms/{s}-upperarm-muscle-decr': .6,
                  f'arms/{s}-lowerarm-scale-horiz-decr': 1.0, f'arms/{s}-lowerarm-scale-depth-decr': 1.0,
                  f'arms/{s}-lowerarm-fat-decr': 1.0, f'arms/{s}-lowerarm-muscle-decr': .6,
                  f'legs/{s}-upperleg-scale-horiz-decr': .8, f'legs/{s}-upperleg-scale-depth-decr': .8,
                  f'legs/{s}-upperleg-fat-decr': 1.0, f'legs/{s}-lowerleg-scale-horiz-decr': .8,
                  f'legs/{s}-lowerleg-scale-depth-decr': .8, f'legs/{s}-lowerleg-fat-decr': 1.0,
                  f'hands/{s}-hand-fingers-length-incr': 1.0, f'hands/{s}-hand-fingers-diameter-decr': 1.0,
                  f'cheek/{s}-cheek-volume-decr': .3, f'cheek/{s}-cheek-bones-incr': .6,
                  f'eyes/{s}-eye-bag-incr': .5})
    d.update({'arms/measure-lowerarm-length-incr': .7, 'arms/measure-upperarm-length-incr': .3,
              'neck/measure-neck-height-incr': 1.0, 'neck/neck-scale-horiz-decr': .7, 'neck/neck-scale-depth-decr': .6,
              'torso/torso-scale-horiz-decr': .45, 'torso/torso-scale-depth-decr': .4, 'torso/measure-waist-circ-decr': .8,
              'torso/torso-vshape-decr': .3, 'head/head-oval': .6, 'head/head-fat-decr': .8, 'head/head-age-incr': .3,
              'chin/chin-prominent-incr': .3, 'chin/chin-width-decr': .5, 'mouth/mouth-scale-horiz-incr': .3,
              'mouth/mouth-lowerlip-volume-decr': .6, 'mouth/mouth-upperlip-volume-decr': .6, 'mouth/mouth-angles-down': .6,
              'nose/nose-width1-decr': .3, 'stomach/stomach-pregnant-decr': .8,
              'expression/units/asian/eye-left-opened-up': .55, 'expression/units/asian/eye-right-opened-up': .55})
    return mh.Human(gender=0, age_years=30, muscle=0.0, weight=0.0, height=.7, proportions=.2, race=mh.RACE_IN,
                    cup=.15, firmness=.2, details=d)


STRETCH = {'neck_01': 1.45, 'lowerarm_l': 1.08, 'lowerarm_r': 1.08, 'hand_l': 1.1, 'hand_r': 1.1,
           **{f'{f}_0{k}_{s}': FINGER_STRETCH for f in mh.FINGERS for k in (1, 2, 3) for s in 'lr' if f != 'thumb'}}


def stretch_bones(h, scales):
    """lengthen bones (neck, forearms, fingers) by moving the mesh with the bone heads (weights) and
    stretching each bone's own vertices along it. Vertices with no weight follow their nearest neighbour."""
    rig0 = mh.Rig(h, jaw=False)
    nh = {}
    for n in rig0.order:
        p = rig0.parent[n]
        nh[n] = rig0.head[n].copy() if not p else nh[p] + scales.get(p, 1.0) * (rig0.head[n] - rig0.head[p])
    co = h.co
    disp = np.zeros_like(co)
    for n in rig0.order:
        w = rig0.W[:, rig0.bi[n]]
        sel = w > 0
        if not sel.any():
            continue
        d = nrm(rig0.tail[n] - rig0.head[n])
        along = np.clip((co[sel] - rig0.head[n]) @ d, 0, None)
        disp[sel] += w[sel, None] * ((nh[n] - rig0.head[n]) + (scales.get(n, 1.0) - 1) * along[:, None] * d)
    unw = rig0.W.sum(1) == 0
    if unw.any():
        from mathutils.kdtree import KDTree
        idx = np.nonzero(~unw)[0]
        kd = KDTree(len(idx))
        for i, j in enumerate(idx):
            kd.insert(co[j], i)
        kd.balance()
        for j in np.nonzero(unw)[0]:
            disp[j] = disp[idx[kd.find(co[j])[1]]]
    h.co = co + disp
    if hasattr(h, '_jc'):
        del h._jc


# ------------------------------------------------------------------ textures

def watcher_skin_texture(h, rig, size):
    pm = mh.body_posmap(h, size)
    P, M = pm
    lin = mh.tone_skin('data/skins/young_asian_female/young_lightskinned_female_diffuse3.png', SKIN, size, pm)
    lum = (lin * [.2126, .7152, .0722]).sum(-1, keepdims=True)
    lin = lum + (lin - lum) * .22                                  # almost no colour left
    lin = lin * (np.array([.84, .99, .98]) if WET else np.array([.95, .98, 1.04]))   # cold, blue-green (v8 restyle)
    x, y, z = np.abs(P[..., 0]), P[..., 1], P[..., 2]
    n1 = mh.noise2((size, size), size / 8, seed=31, octaves=3)
    n2 = mh.noise2((size, size), size / 20, seed=32, octaves=2)
    lin *= (.86 + .22 * n1)[..., None]                             # blotchy, dead skin
    # dark, sunken eye sockets
    e = ((x - .31) / .36) ** 2 + ((y - 7.22) / .27) ** 2
    sock = mh.smoothstep(1.3, .15, e) * mh.smoothstep(.5, .8, z)
    lin *= (1 - .8 * sock)[..., None]
    if WET:
        # v8 restyle: big black hollow pits, smudged outward into dark rings
        e2 = ((x - .31) / .50) ** 2 + ((y - 7.16) / .42) ** 2
        pit = mh.smoothstep(1.45, .2, e2) * mh.smoothstep(.4, .8, z)
        smudge = mh.blur(pit, max(1, size // 160)) * (.85 + .3 * n1)
        lin *= (1 - .97 * np.clip(smudge * 1.25, 0, 1))[..., None]
        # sunken cheeks: a soft shadow under the cheekbones
        ck = ((x - .52) / .22) ** 2 + ((y - 6.78) / .22) ** 2
        lin *= (1 - .32 * mh.smoothstep(1.2, .1, ck) * mh.smoothstep(.4, .9, z))[..., None]
    lin = lin * (1 - sock[..., None] * .5) + sock[..., None] * .5 * lin * np.array([.85, .78, .95])
    # bruise-dark lips, mouth corners
    lips = mh.lips_mask(P)
    lin = lin * (1 - lips[..., None] * .6) + lum * np.array([.62, .5, .6]) * lips[..., None] * .6
    if WET:
        # v8: hollow, bruised under-eyes; near-black lips with dark wet streaks running down from the mouth corners
        ue = ((x - .33) / .34) ** 2 + ((y - 6.98) / .15) ** 2
        under = mh.smoothstep(1.25, .1, ue) * mh.smoothstep(.5, .8, z)
        lin *= (1 - .62 * under)[..., None]
        lin = lin * (1 - under[..., None] * .3) + under[..., None] * .3 * lin * np.array([.75, .6, .85])
        lin *= (1 - .93 * lips)[..., None]
        streak = mh.smoothstep(.05, .0, np.abs(x - .24 - .04 * (6.62 - y))) * mh.smoothstep(6.68, 6.6, y) * mh.smoothstep(6.05, 6.35, y)
        lin *= (1 - .55 * streak * (z > .9))[..., None]
    try:
        inner = mh.mask_img('sys/textures/mpfb_inside-mouth.jpg', size)
        inner = inner * (x < .45) * (y > 6.2) * (y < 7.0)
        lin = lin * (1 - inner[..., None]) + np.array([.012, .006, .007]) * inner[..., None]
    except Exception:
        pass
    for nm in ('mpfb_fingernails.jpg', 'mpfb_toenails.jpg'):
        try:
            m = mh.mask_img('sys/textures/' + nm, size)
            lin = lin * (1 - m[..., None] * .8) + np.array([.05, .05, .055]) * m[..., None] * .8
        except Exception:
            pass
    # veins: thin branching ridges of a noise field, on the temples, neck, chest, arms and hands
    rng = np.random.default_rng(7)
    vn = mh.noise2((size, size), size / 18, seed=41, octaves=3)
    ridge = mh.smoothstep(.016, .0, np.abs(vn - .5)) * mh.smoothstep(.4, .7, mh.noise2((size, size), size / 40, seed=42, octaves=1))
    region = np.clip(mh.smoothstep(6.2, 5.6, y) * mh.smoothstep(3.0, 4.0, y) +           # neck/chest/upper arms
                     mh.smoothstep(.55, .8, x) * mh.smoothstep(7.1, 7.4, y) * mh.smoothstep(8.0, 7.6, y) +  # temples
                     mh.smoothstep(2.2, 3.0, x), 0, 1)                                     # arms/hands
    vein = ridge * region
    vk = .55 if not WET else .62
    if WET:
        vein = np.clip(vein + ridge * mh.smoothstep(6.6, 6.9, y) * mh.smoothstep(7.9, 7.5, y) * mh.smoothstep(.35, .6, x) * .7, 0, 1)
    lin = lin * (1 - vein[..., None] * vk) + vein[..., None] * vk * lin * np.array([.40, .5, .62])
    # dirty, wet feet and shins
    dirt = mh.smoothstep(1.4, .4, y) * (.6 + .4 * n2)
    lin = lin * (1 - dirt[..., None] * .55) + dirt[..., None] * .55 * np.array([.06, .055, .05])
    # wet off-white blouse painted on the skin (as Mum's choli), clinging, darker where soaked
    Ph, Mh_ = mh.raster([h.base['faces'][i] for i in h.body_faces], [h.base['fuv'][i] for i in h.body_faces], h.base['vt'], h.co, size)
    Ph = mh.dilate(Ph, Mh_, 6)
    wet = mh.noise2((size, size), size / 10, seed=51, octaves=2)
    if WET:
        # v8 restyle: the nightgown's high neck + long sleeves (to the wrist) painted on the skin, above the gown tube
        bm = gown_top_mask(h, rig, Ph, size)
        bc = gown_cloth(size, wet, n2)
        # read as cloth, not skin: creases across the sleeves/chest, darker seams at the collar and cuffs
        cre = .5 + .5 * np.sin(Ph[..., 1] * 9.0 + 3.0 * mh.noise2((size, size), size / 10, seed=81, octaves=2) + Ph[..., 0] * 2.0)
        bc = bc * (.80 + .2 * cre)[..., None]
        edge = mh.smoothstep(.45, .1, np.abs(bm - .5) * 6) * (bm > .03)
        bc = bc * (1 - .5 * edge)[..., None]
        lin = lin * (1 - bm[..., None]) + bc * bm[..., None]
    else:
        bm = mh.blouse_mask(h, rig, Ph)
        bc = s2l(np.array((.40, .41, .41), np.float32)) * (.7 + .4 * wet)[..., None]
        lin = lin * (1 - bm[..., None] * .9) + bc * bm[..., None] * .9
    return mh.save_img(l2s(lin), f'watcher_skin_{size}')


GOWN = (.88, .88, .86)       # sRGB near-white cotton (the brightest thing in a dark corridor)


def gown_cloth(size, wet, n2, seed=71):
    """off-white cotton, dirty and creased, darker where soaked (linear)"""
    base = s2l(np.array(GOWN, np.float32))
    cr = mh.noise2((size, size // 6), size / 48, seed=seed, octaves=2)
    from PIL import Image
    cr = np.asarray(Image.fromarray(cr).resize((size, size), Image.BICUBIC))
    out = base * (.92 + .1 * wet)[..., None] * (1 - .12 * mh.smoothstep(.5, .75, cr))[..., None]
    return out * np.array([.97, .985, 1.0])          # faintly blue-grey


def build_sleeve(h, rig, s, nseg=16, nring=12):
    """long loose sleeve (rest space) from the shoulder to just past the wrist, flaring at the cuff; weights from the
    nearest arm vertices"""
    ids = h.group_verts('body')
    v, W = h.co[ids], rig.W[ids]
    aw = mh.arm_weight(rig, W, s)
    sel = aw > .5
    av, aW = v[sel], W[sel]
    S, E, Wr = rig.head['upperarm_' + s], rig.head['lowerarm_' + s], rig.head['hand_' + s]
    path = [S + (E - S) * t for t in np.linspace(.05, 1, nring // 2)] + [E + (Wr - E) * t for t in np.linspace(.15, 1.12, nring - nring // 2)]
    vs, uvs, fuv, fs = [], [], [], []
    for j, c in enumerate(path):
        d = nrm((E - S) if j < nring // 2 else (Wr - E))
        a1 = nrm(np.cross(d, [0, 0, 1.]))
        a2 = np.cross(d, a1)
        rel = av - c
        along = rel @ d
        near = np.abs(along) < .35
        rad = np.percentile(np.linalg.norm(rel[near] - np.outer(along[near], d), axis=1), 92) if near.sum() > 8 else .45
        t = j / (len(path) - 1)
        rad = rad + .12 + .2 * mh.smoothstep(.45, 1.0, t)
        for i in range(nseg):
            a = 2 * math.pi * i / nseg
            vs.append(c + (a1 * math.cos(a) + a2 * math.sin(a)) * rad * (1 + .05 * math.sin(a * 5 + j)))
    vs = np.array(vs)
    for j in range(len(path) - 1):
        for i in range(nseg):
            a, b = j * nseg + i, j * nseg + (i + 1) % nseg
            fs.append([a, a + nseg, b + nseg, b])
            idx = []
            for jj, ii in ((j, i), (j + 1, i), (j + 1, i + 1), (j, i + 1)):
                uvs.append((ii / nseg, .5 + .45 * (1 - jj / (len(path) - 1))))
                idx.append(len(uvs) - 1)
            fuv.append(idx)
    Ws = mh.nearest_weights(rig, av, aW, vs)
    a = mh.Asset(vs, fs, fuv, np.array(uvs), np.zeros((len(vs), 3), np.int64), np.zeros((len(vs), 3)), name='sleeve_' + s)
    a.W = Ws
    a.canon = vs.copy()
    return a


def gown_top_mask(h, rig, Ph, size):
    """skin painted as gown: everything below the mid-neck except the hands, face and the hidden legs"""
    W = rig.W
    hw = W[:, [rig.bi[b] for b in rig.order if b.split('_')[0] in ('hand', 'thumb', 'index', 'middle', 'ring', 'pinky')]].sum(1)
    hd = W[:, rig.bi['head']] + W[:, rig.bi['jaw']]
    fids = h.body_faces
    A_, _ = mh.raster([h.base['faces'][i] for i in fids], [h.base['fuv'][i] for i in fids], h.base['vt'],
                      np.stack([hw, hd, np.zeros_like(hw)], 1), size)
    hw_r, hd_r = mh.blur(A_[..., 0], 2), mh.blur(A_[..., 1], 2)
    y = Ph[..., 1]
    collar = rig.head['neck_01'][1] + .42
    m = mh.smoothstep(collar + .03, collar - .03, y) * mh.smoothstep(.55, .3, hw_r) * mh.smoothstep(.5, .25, hd_r)
    return np.clip(m, 0, 1)


def gown_texture(size, v_sash, seed=9):
    """the nightgown tube: u around the body (tiles), v 1 top .. 0 hem. creases, grime and wet stains rising from the
    hem, a cloth sash at v_sash"""
    H = W = size
    v = 1 - (np.arange(H) + .5)[:, None] / H * np.ones((1, W))
    u = (np.arange(W) + .5)[None, :] / W * np.ones((H, 1))
    wet = mh.noise2((H, W), size / 6, seed=seed, octaves=2)
    n2 = mh.noise2((H, W), size / 12, seed=seed + 1, octaves=3)
    out = gown_cloth(size, wet, n2)
    out *= (1 + .05 * np.sin(u * W * 1.3))[..., None]
    # long vertical folds
    fold = .5 + .5 * np.sin(u * 2 * np.pi * 9 + 2.0 * n2)
    fold2 = .5 + .5 * np.sin(u * 2 * np.pi * 23 + 3.0 * n2 + v * 4)
    out *= (.76 + .2 * fold + .06 * fold2)[..., None]
    # a little grime only toward the lower half
    stain = mh.smoothstep(.62, .78, mh.noise2((H, W), size / 14, seed=seed + 3, octaves=3)) * mh.smoothstep(.55, .15, v)
    out = out * (1 - stain[..., None] * .3) + stain[..., None] * .3 * s2l(np.array((.32, .30, .25), np.float32))
    # sash: a grey-beige cloth band with a darker edge
    sb = mh.smoothstep(.028, .022, np.abs(v - v_sash))
    sc = s2l(np.array((.42, .40, .35), np.float32)) * (.8 + .3 * wet)[..., None]
    out = out * (1 - sb[..., None]) + sc * sb[..., None]
    out *= (1 - .35 * mh.smoothstep(.004, .0, np.abs(np.abs(v - v_sash) - .025)))[..., None]
    # wet, muddy hem soaking upward (ragged)
    mud = mh.smoothstep(.20, .0, v + .07 * n2 - .03 * wet)
    out = out * (1 - mud[..., None] * .8) + mud[..., None] * .8 * s2l(np.array((.15, .14, .12), np.float32)) * (.7 + .6 * n2)[..., None]
    soak = mh.smoothstep(.42, .1, v + .1 * wet) * .35
    out *= (1 - soak)[..., None]
    return mh.save_img(l2s(out), f'watcher_gown_{size}')


def saree_texture(size, seed=9):
    """grey-white wet saree: bottom half skirt (hem at v=0, muddy), top half pallu; faded grey border"""
    H = W = size
    v = 1 - (np.arange(H) + .5)[:, None] / H * np.ones((1, W))
    u = (np.arange(W) + .5)[None, :] / W * np.ones((H, 1))
    base = s2l(np.array((.64, .64, .61), np.float32))
    n = mh.noise2((H, W), size / 3, seed=seed, octaves=2)
    n2 = mh.noise2((H, W), size / 12, seed=seed + 1, octaves=3)
    out = np.ones((H, W, 3), np.float32) * base
    out *= (.82 + .3 * n)[..., None]
    out *= (1 + .05 * np.sin(u * W * 1.3))[..., None]                  # weave
    # wet streaks running down (vertical in the cloth), darker translucent patches
    streak = mh.noise2((H, W // 8), size / 64, seed=seed + 2, octaves=2)
    from PIL import Image
    streak = np.asarray(Image.fromarray(streak).resize((W, H), Image.BICUBIC))
    out *= (1 - .35 * mh.smoothstep(.45, .8, streak * .6 + n2 * .4))[..., None]
    skirt = v < .5
    d = np.where(skirt, v, np.minimum(v - .5, 1 - v))
    border = mh.smoothstep(.06, .055, d) * (d > .012)
    out = out * (1 - border[..., None] * .5) + border[..., None] * .5 * s2l(np.array((.33, .34, .36), np.float32))
    # mud and water soaking up from the hem
    mud = np.where(skirt, mh.smoothstep(.22, .0, v + .06 * n2), 0)
    out = out * (1 - mud[..., None] * .8) + mud[..., None] * .8 * s2l(np.array((.16, .14, .12), np.float32)) * (.7 + .6 * n2)[..., None]
    return mh.save_img(l2s(out), f'watcher_saree_{size}')


def eye_texture(size):
    img = mh.load_img(mh.asset('data/eyes/materials/ice_eye.png'), size)
    rgb = s2l(img[..., :3])
    lum = (rgb * [.2126, .7152, .0722]).sum(-1)
    sat = rgb.max(-1) - rgb.min(-1)
    iris = mh.smoothstep(.04, .12, sat)
    H = img.shape[0]
    yy, xx = np.mgrid[0:H, 0:H] / H
    # pale clouded iris, pinprick pupil, grey-yellow whites with red veins
    milky = np.array([.55, .57, .58]) * (.8 + .4 * lum[..., None])
    white = np.array([.55, .52, .42]) * (.85 + .3 * lum[..., None])
    rng = np.random.default_rng(3)
    vein = mh.smoothstep(.012, 0, np.abs(mh.noise2((H, H), H / 10, seed=61, octaves=3) - .5)) * (1 - iris)
    white = white * (1 - vein[..., None] * .6) + np.array([.35, .05, .04]) * vein[..., None] * .6
    out = white * (1 - iris[..., None]) + milky * iris[..., None]
    pup = lum < np.percentile(lum[iris > .5], 3) if (iris > .5).any() else np.zeros_like(lum, bool)
    out[pup] = [.02, .02, .02]
    if WET:
        # v8 restyle: black voids; only a tiny pale pupil barely visible inside (the glint is watcher_eyeshine)
        r = np.hypot(xx - .5, yy - .5)
        ctr = mh.smoothstep(.035, .015, np.hypot(xx - (xx * (iris > .5)).sum() / max(1, (iris > .5).sum()),
                                                 yy - (yy * (iris > .5)).sum() / max(1, (iris > .5).sum())))
        out = np.ones_like(out) * np.array([.010, .011, .012]) * (.8 + .4 * lum[..., None])
        out = out * (1 - ctr[..., None] * .5) + np.array([.12, .13, .13]) * ctr[..., None] * .5
    return mh.save_img(np.concatenate([l2s(out), img[..., 3:4]], -1), f'watcher_eye_{size}', fmt='png')


def strand_texture(w=512, h=1024, seed=5):
    """RGBA wet-hair strand atlas: 4 columns of clumped strands; v=1 root (top), v=0 tip"""
    rng = np.random.default_rng(seed)
    a = np.zeros((h, w), np.float32)
    col = np.zeros((h, w, 3), np.float32)
    cw = w // 4
    vv = np.arange(h)[:, None] / h                 # 0 top (root) .. 1 bottom (tip)
    for c in range(4):
        nclump = rng.integers(3, 6)
        centers = np.sort(rng.uniform(.12, .88, nclump)) * cw
        for k in range(int(cw * 1.1)):
            x0 = rng.uniform(4, cw - 4)
            cc = centers[np.argmin(np.abs(centers - x0))]
            length = rng.uniform(.7, 1.0)
            wav = rng.uniform(0, 6.28)
            pull = np.clip(vv ** .7, 0, 1) * rng.uniform(.6, .95)            # wet clumping toward the tip
            xs = x0 + (cc - x0) * pull + 1.5 * np.sin(vv * rng.uniform(6, 14) + wav)
            xi = np.clip(np.round(xs).astype(int), 0, cw - 1)[:, 0] + c * cw
            ys = np.arange(h)
            m = vv[:, 0] < length
            fade = np.clip((length - vv[:, 0]) / (.3 if WET else .12), 0, 1)
            val = fade * rng.uniform(.7, 1.0)
            for dx, f in ((0, 1.0), (1, .55), (-1, .35)):
                xx = np.clip(xi + dx, c * cw, c * cw + cw - 1)
                a[ys[m], xx[m]] = np.maximum(a[ys[m], xx[m]], val[m] * f)
                col[ys[m], xx[m]] += rng.uniform(.4, 1.0) * f * .3
    col = np.clip(col, 0, 1)
    lin = np.array([.018, .017, .02]) * (1 + 1.8 * col)          # black, faint wet highlights
    rgba = np.concatenate([l2s(lin), np.clip(a * 1.3, 0, 1)[..., None]], -1)
    return mh.save_img(rgba, f'watcher_strands_{w}', fmt='png')


# ------------------------------------------------------------------ build

def build_body(tier):
    T = mh.TIERS[tier]
    h = watcher_human()
    stretch_bones(h, STRETCH)
    rig = mh.Rig(h)
    P = mh.Person(h, rig)
    P.tier = tier
    P.nseg = 40 if tier == 'hd' else 28
    if WET:
        import family as F
        y_w = rig.head['upperarm_l'][1] - .75                       # gown tube top (under the arms)
        y_h = rig.head['foot_l'][1] - .12
        y_sash = rig.head['spine_01'][1] + .25
        skirt = F.build_tube(h, rig, y_w, y_h, nseg=P.nseg, nring=26 if tier == 'hd' else 16, flare=(.05, .26), pleat=.035, uv_rep=4)
        P.v_sash = 1 - (y_w - y_sash) / (y_w - y_h)
        P.y_sash = y_sash
        y_w = y_w + .25                                              # (hidden-body test below)
    else:
        skirt, y_w, y_h = mh.build_skirt(h, rig, nseg=P.nseg, nring=26 if tier == 'hd' else 16, flare=(.05, .10), pleat_amp=.03,
                                         hem=rig.head['foot_l'][1] - .05)
    # wet cloth clings and sags: ragged hem (drips), slight inward pull at the knees
    nr = len(skirt.v) // P.nseg
    G = skirt.v.reshape(nr, P.nseg, 3)
    rng = np.random.default_rng(4)
    G[-1, :, 1] -= rng.uniform(0, .35, P.nseg) * (rng.random(P.nseg) > .5)
    skirt.v = G.reshape(-1, 3)
    # smoother skirt weights (the cloth hangs between the legs instead of tearing)
    W = skirt.W.reshape(nr, P.nseg, -1)
    avg = W.mean(1, keepdims=True)
    tt = (np.arange(nr) / (nr - 1))[:, None, None]
    skirt.W = (W * (1 - .45 * tt) + avg * .45 * tt).reshape(-1, W.shape[-1])
    bW = rig.W
    aw = np.maximum(mh.arm_weight(rig, bW, 'l'), mh.arm_weight(rig, bW, 'r'))
    hidden = (h.co[:, 1] < y_w - .25 - (.6 if WET else 0)) & (h.co[:, 1] > rig.head['foot_l'][1] + .45) & (aw < .2)
    if WET:
        # the WET body is painted as gown everywhere below the collar (gown_top_mask), so keep the legs: in the
        # wall/ceiling crawl the knees splay out of the gown tube and, with the legs deleted, the feet floated
        # detached ~20 cm beyond the hem (character_audit 'detached parts')
        hidden[:] = False
    skin = mh.tex_material(f'watcher_skin_{tier}', watcher_skin_texture(h, rig, T['skin']), rough=.4)
    if T['body'] == 'base':
        fids = [i for i in h.body_faces if not hidden[h.base['faces'][i]].all()]
        body = mh.body_asset(h, fids)
        body = mh.sub_asset(body, np.arange(len(body.faces)))
        body.W = bW[body.vmap]
    else:
        body = mh.fit('data/proxymeshes/female1605/female1605.proxy', h)
        vh = hidden[body.refs].all(1)
        body = mh.sub_asset(body, np.array([not vh[f].all() for f in body.faces]))
    P.add('body', body, skin)
    if WET:
        sar = mh.tex_material(f'watcher_gown_{tier}', gown_texture(T['clo'], P.v_sash), rough=.5, double=True, spec=.3)
    else:
        sar = mh.tex_material(f'watcher_saree_{tier}', saree_texture(T['clo']), rough=.35, double=True, spec=.4)
    P.saree_mat = sar
    P.add('clothes', skirt, sar)
    if WET:
        # cloth sash at the waist: a short band just outside the gown
        sash = F.build_tube(h, rig, P.y_sash + .2, P.y_sash - .2, nseg=P.nseg, nring=2, flare=(.13, 0), push=.12, uv_rep=4)
        sash.vt = np.stack([sash.vt[:, 0], P.v_sash + (sash.vt[:, 1] - .5) * .04], 1)
        P.add('sash', sash, sar)
        # bodice with a high neck (tube top -> mid-neck) and long loose sleeves: real cloth over the painted gown
        y_col = rig.head['neck_01'][1] + .45
        bod = F.build_tube(h, rig, y_col, y_w - .25 - .1, nseg=P.nseg, nring=6 if tier == 'hd' else 4, flare=(.0, .02), push=.07, uv_rep=4)
        v0 = min(.97, P.v_sash + .05)
        bod.vt = np.stack([bod.vt[:, 0], v0 + bod.vt[:, 1] * (.995 - v0)], 1)
        P.add('bodice', bod, sar)
        for s_ in ('l', 'r'):
            sl = build_sleeve(h, rig, s_, nseg=16 if tier == 'hd' else 10, nring=12 if tier == 'hd' else 7)
            sl.vt = np.stack([sl.vt[:, 0], v0 + (sl.vt[:, 1] - .5) / .45 * (.995 - v0)], 1)
            P.add('sleeve_' + s_, sl, sar)
    # long wet black hair down the back
    hair = mh.fit('data/hair/long01/long01.mhclo', h)
    if T['dec']:
        hair.W = rig.asset_weights(hair)
        hair = mh.decimate_asset(hair, .55, 'hair_dec')
    hair.W = rig.asset_weights(hair)
    # below the skull the hair lies on the neck/back: share its weight with the spine
    hy = rig.head['head'][1]
    k = smoothstep(hy + .2, hy - 1.6, hair.v[:, 1]).astype(np.float32)
    sw = np.zeros_like(hair.W)
    sw[:, rig.bi['neck_01']] = .35
    sw[:, rig.bi['spine_03']] = .65
    hair.W = hair.W * (1 - k[:, None]) + sw * k[:, None]
    htex = mh.hair_texture(hair, 'data/hair/long01/long01_diffuse.png', T['hair'], (.02, .019, .022), f'watcher_hair_{T["hair"]}')
    hm = mh.tex_material(f'watcher_hair_{tier}', htex, alpha=True, double=True, rough=.25)
    P.add('hair', hair, hm)
    eyes = mh.fit(f'data/eyes/{T["eyes"]}/{T["eyes"]}.mhclo', h)
    P.add('eyes', eyes, mh.tex_material(f'watcher_eyes_{tier}', eye_texture(T['eye']), alpha=True, rough=.6 if WET else .1, spec=.1 if WET else .6))
    lashes = mh.fit('data/eyelashes/eyelashes03/eyelashes03.mhclo', h)
    if os.environ.get('NOLASH') != '1':
      P.add('lashes', lashes, mh.tex_material(f'watcher_lashes_{tier}', mh.card_texture('data/eyelashes/eyelashes03/eyelashes03.png', T['card'], (.02, .02, .02), f'watcher_lashes_{T["card"]}'),
                                           alpha=True, double=True))
    teeth = mh.fit('data/teeth/teeth_base/teeth_base.mhclo', h)
    teeth.W = rig.asset_weights(teeth)
    teeth = mh.decimate_asset(teeth, .25 if tier == 'light' else .6, 'teeth_dec')
    timg = mh.load_img(mh.asset('data/teeth/teeth_base/teeth.png'), 256)
    tl = s2l(timg[..., :3])
    tl = (tl * [.2126, .7152, .0722]).sum(-1, keepdims=True) * np.array([.8, .74, .58])     # grey-yellow, no pink gums
    P.add('teeth', teeth, mh.tex_material(f'watcher_teeth_{tier}', mh.save_img(l2s(tl), 'watcher_teeth_256'), rough=.3))
    # dark mouth cavity (upper half on the head, lower half on the jaw: it opens with the jaw)
    jc = rig.head['jaw']
    cv, cf, cuv = mh.ellipsoid(jc + np.array([0, -.06, -.26]), .15, .14, .22, 10, 8)
    cw_ = np.zeros((len(cv), len(rig.order)), np.float32)
    lowj = cv[:, 1] < jc[1] - .05
    cw_[lowj, rig.bi['jaw']] = 1
    cw_[~lowj, rig.bi['head']] = 1
    P.add('mouth', mh.gen_asset(cv, cf, cuv * 0, cw_, 'mouth'), mh.flat_material('watcher_mouth', (.003, .002, .002), rough=1.0))
    return P


def pose_watcher(rig):
    """bind pose: slumped, head hanging down and tilted, long arms hanging a little forward"""
    rig.reset()
    rig.fk()
    for s, sx in (('l', 1), ('r', -1)):
        rig.rotate('clavicle_' + s, rotm((0, 0, 1), -sx * (.20 if WET else .16)) @ rotm((0, 1, 0), sx * (.18 if WET else .10)))
    rig.fk()
    A.wrot(rig, 'spine_01', X, .03)
    A.wrot(rig, 'spine_02', X, .07)
    A.wrot(rig, 'spine_03', X, .15 if WET else .10)
    lat, up, fw = A.chest_axes(rig, 'spine_03')
    A.wrot(rig, 'neck_01', lat, .22)
    lat, up, fw = A.chest_axes(rig, 'neck_01')
    A.wrot(rig, 'head', lat, .30 if WET else .38)
    A.wrot(rig, 'head', fw, -.52 if WET else -.16)          # tilted toward her right shoulder (v8: hard, ~30 deg)
    A.wrot(rig, 'head', up, .06)
    for s, sx in (('l', 1), ('r', -1)):
        rig.fk()
        S = rig.gpos('upperarm_' + s)
        L = (np.linalg.norm(rig.head['lowerarm_' + s] - rig.head['upperarm_' + s]) +
             np.linalg.norm(rig.head['hand_' + s] - rig.head['lowerarm_' + s]))
        wr = S + np.array([sx * .42, -L * .975, .75])
        mh.ik_arm(rig, s, wr, (sx * .2, 0, -1), nrm((sx * .04, -1, .12)), (-sx, 0, -.05))
        for f, a, sp_ in (('index', (.10, .18, .25), -.05), ('middle', (.16, .24, .3), 0), ('ring', (.24, .3, .32), .03),
                          ('pinky', (.32, .36, .3), .08), ('thumb', (.05, .12, .1), 0)):
            mh.curl(rig, s, f, a, spread=sp_ * sx)
        rig.rotate('thigh_' + s, rotm((0, 0, 1), sx * .02))
        rig.rotate('foot_' + s, rotm((0, 1, 0), sx * .12) @ rotm((0, 0, 1), -sx * .02))
    rig.fk()


def hairline_roots(h, rig, n, elev=(.55, .45), spread=1.25):
    """canonical scalp points along the front hairline -> base vertex indices"""
    b = h.base['v']
    ids = h.group_verts('body')
    hv = b[ids]
    c = np.array([0, 7.35, .05])
    out = []
    for i in range(n):
        a = -spread + 2 * spread * i / (n - 1)
        e = elev[0] - (elev[0] - elev[1]) * abs(a) / spread
        d = np.array([math.sin(a) * math.cos(e), math.sin(e), math.cos(a) * math.cos(e)])
        rel = hv - c
        sc = rel @ d - .35 * np.linalg.norm(rel - np.outer(rel @ d, d), axis=1)
        out.append(ids[np.argmax(sc)])
    return np.array(out)


def build_front_hair(P, tier, full, surf):
    """alpha-card curtain of wet strands hanging from the front hairline in front of the face (posed MH space).
    -> verts, faces, uv, per-vertex t (0 root .. 1 tip), side (+1 her left, -1 right)"""
    h, rig = P.h, P.rig
    rng = np.random.default_rng(11)
    layers = ((.10, 15, 1.0), (.28, 12, .93)) if tier == 'hd' else ((.12, 9, 1.0), (.30, 7, .93))
    if WET:   # v8: more, thinner, tapered wet strands, a parting in the middle so both eyes show
        layers = ((.08, 30, 1.0), (.18, 24, .96), (.30, 18, .9)) if tier == 'hd' else ((.10, 16, 1.0), (.26, 12, .94))
    nseg = 14 if tier == 'hd' else 9
    vs, fs, uv, tt, side = [], [], [], [], []
    hc = rig.gpos('head')
    down = np.array([0, -1.0, 0])

    def card(pts, wdir, width, taper, ucol, uspan, sgn_side, twist=0.0, phase=0.0):
        """one alpha card along pts; the cross direction twists along the length (no flat ribbons)"""
        base = len(vs)
        npt = len(pts)
        c0 = nrm(wdir - down * wdir.dot(down))
        for k in range(npt):
            t = k / (npt - 1)
            w = width * (1 - taper * t ** 1.3) * (1 + .15 * math.sin(k * 1.7 + phase))
            cross = rotm(down, twist * t) @ c0
            for sg in (-1, 1):
                vs.append(pts[k] + cross * sg * w / 2)
                uv.append(((ucol + .5 + .5 * sg * uspan) / 4, 1 - t * .98))
                tt.append(t)
                side.append(sgn_side)
        for k in range(npt - 1):
            a_ = base + 2 * k
            fs.append([a_, a_ + 1, a_ + 3, a_ + 2])

    def path(p0, out, wdir, length, n, push, wave=0.0, drift=0.0, bulge=0.0, ph=0.0):
        """root on the scalp, then hanging down past the face with a lateral S-wave, a sideways drift (strands cross
        their neighbours) and a slight forward bulge; kept clear of the head surface"""
        lat = nrm(wdir - down * wdir.dot(down))
        pts = [p0 - out * .03]
        p = p0 + out * .05 + np.array([0, -.15, 0])
        pts.append(p)
        for k in range(n):
            t = (k + 1) / n
            p = p + down * (length / n) + out * .03 * (1 - k / n)
            off = lat * (wave * math.sin(t * 5.5 + ph) * t + drift * t * t) + out * bulge * math.sin(t * math.pi)
            pts.append(p + off)
        pts = np.array(pts)
        pts[1] = surf.push(pts[1:2], .05)[0]
        pts[2:] = surf.push(pts[2:], push + .08)
        for _ in range(2):
            pts[2:-1] = (pts[1:-2] + 2 * pts[2:-1] + pts[3:]) / 4
            pts[2:] = surf.push(pts[2:], push + .06)
        return pts

    for li, (push, n, lenk) in enumerate(layers):
        sp_ = 1.2 - .15 * li
        roots = hairline_roots(h, rig, n, spread=sp_)
        R = full[roots]
        for i in range(n):
            a_i = -sp_ + 2 * sp_ * i / (n - 1)
            if WET and abs(a_i) < .55:
                continue
            p0 = R[i]
            nb = R[min(i + 1, n - 1)] - R[max(i - 1, 0)]
            wdir = nrm(nb)
            out = nrm(p0 - hc)
            length = ((7.6 if WET else 6.2) + rng.uniform(-.6, .8)) * lenk
            width = (np.linalg.norm(nb) * .5 * 1.45 + .05) * (.62 if WET else 1)
            if WET:
                pts = path(p0, out, wdir, length, nseg, push, wave=rng.uniform(.05, .14), drift=rng.uniform(-.25, .25),
                           bulge=rng.uniform(0, .12), ph=rng.uniform(0, 6.28))
                card(pts, wdir, width, .8, rng.integers(0, 4), .96, 1 if p0[0] > 0 else -1, twist=rng.uniform(-.9, .9), phase=i)
            else:
                pts = path(p0, out, wdir, length, nseg, push)
                card(pts, wdir, width, .45, rng.integers(0, 4), .96, 1 if p0[0] > 0 else -1, phase=i)
    if WET:
        # fine wet strands: many thin, tapered cards that wave, cross over their neighbours and twist; every other one
        # is an X-cross (a second card at 90 deg) so a clump reads round, not flat, at face distance (0.45 m)
        nf, fseg = (46, 10) if tier == 'hd' else (16, 7)
        roots = hairline_roots(h, rig, nf * 2, spread=1.15)
        R = full[roots]
        made = 0
        for i in rng.permutation(nf * 2):
            a_i = -1.15 + 2.3 * i / (nf * 2 - 1)
            if abs(a_i) < .5 or made >= nf:
                continue
            made += 1
            p0 = R[i]
            nb = R[min(i + 1, nf * 2 - 1)] - R[max(i - 1, 0)]
            wdir = nrm(nb)
            out = nrm(p0 - hc)
            sx = 1 if p0[0] > 0 else -1
            length = rng.uniform(5.5, 8.8)
            # drift toward the outside mostly (keeps the parting open), some cross inward a little
            pts = path(p0, out, wdir, length, fseg, rng.uniform(.04, .34), wave=rng.uniform(.08, .22),
                       drift=sx * rng.uniform(-.15, .45) * (1 if wdir[0] * sx >= 0 else -1), bulge=rng.uniform(.02, .2),
                       ph=rng.uniform(0, 6.28))
            w = rng.uniform(.07, .13)
            col = rng.integers(0, 4)
            tw = rng.uniform(-1.4, 1.4)
            card(pts, wdir, w, .85, col, .35, sx, twist=tw, phase=i)
            if made % 2 == 0:
                card(pts, out, w * .85, .85, (col + 1) % 4, .3, sx, twist=tw, phase=i + 1)
    return np.array(vs), fs, np.array(uv), np.array(tt), np.array(side)


def build(tier):
    P = build_body(tier)
    rig = P.rig
    pose_watcher(rig)
    bind = A.snapshot(rig)
    pos = P.posed()
    surf = mh.fix_skirt(P, pos)
    for k_, d_ in (('sash', .2), ('bodice', .09), ('sleeve_l', .1), ('sleeve_r', .1)):
        if k_ in pos:
            pos[k_] = surf.push(pos[k_], d_)
    h = P.h
    full = rig.skin(h.co, rig.W)
    ymin = pos['body'][:, 1].min()
    off = np.array([0, -ymin * .1, 0])
    tw = rig.W[:, [rig.bi[b] for b in ('pelvis', 'spine_01', 'spine_02', 'spine_03', 'neck_01', 'clavicle_l', 'clavicle_r')]].sum(1)
    tf = [f for i in h.body_faces for f in [h.base['faces'][i]] if (tw[f] > .6).all()]
    torso = mh.Surf(full, tf)
    if not WET:
        pv, pf, pfu, puv = mh.build_pallu(rig, surf, torso=torso)
    # head surface (incl. the back hair) for the front-hair cards to clear
    hs_ids = np.nonzero(rig.W[:, rig.bi['head']] + rig.W[:, rig.bi['neck_01']] > .3)[0]
    hsurf = mh.Surf(full, [f for i in h.body_faces for f in [h.base['faces'][i]] if all(rig.W[v, rig.bi['head']] + rig.W[v, rig.bi['neck_01']] + rig.W[v, rig.bi['spine_03']] > .3 for v in f)])
    fv, ff, fuv, ft, fside = build_front_hair(P, tier, full, hsurf)
    sp = A.Space(off, (0, 0, 0))
    hb = {}
    for s, sx in (('l', 1), ('r', -1)):
        r = fv[(ft == 0) & (fside == sx)].mean(0)
        hb[s] = (r, r + np.array([0, -3.0, 0]))
    extra = [('hair_l', 'head', *hb['l']), ('hair_r', 'head', *hb['r'])]
    arm = A.build_armature('watcher', rig, sp, extra)
    names = A.bone_names(rig, extra)
    nb = len(names)
    objs = []
    for p in P.pieces:
        a = p.asset
        g = mh.to_game(pos[p.name], off=off)
        o = mh.make_mesh(f'watcher_{p.name}', g, a.faces, a.fuv, a.vt, p.mat)
        if p.name in ('clothes', 'sash', 'bodice', 'sleeve_l', 'sleeve_r'):
            mh._recalc(o)
        A.set_weights(o, A.pad_W(a.W, nb), names)
        objs.append(o)
        print('[watcher] piece', p.name, mh.ob_tris(o), flush=True)
    fullW = A.pad_W(rig.W, nb)
    if not WET:
        o = mh.make_mesh('watcher_pallu', mh.to_game(pv, off=off), pf, pfu, puv, P.saree_mat)
        mh._recalc(o)
        A.set_weights(o, A.near_W(full, fullW, pv, k=8, mask=tw > .6), names)
        objs.append(o)
    body = A.finish_mesh(objs, 'watcher_body', arm)
    # front hair: root on the head, the rest on the side's hair bone (it hangs + parts)
    Wh = np.zeros((len(fv), nb), np.float32)
    k = smoothstep(.1, .38, ft).astype(np.float32)
    low = smoothstep(.45, 1.0, ft).astype(np.float32) * .45     # lowest strands lie on the chest
    Wh[:, names.index('head')] = 1 - k
    Wh[fside > 0, names.index('hair_l')] = (k * (1 - low))[fside > 0]
    Wh[fside < 0, names.index('hair_r')] = (k * (1 - low))[fside < 0]
    Wh[:, names.index('spine_03')] += k * low * .7
    Wh[:, names.index('neck_01')] += k * low * .3
    smat = mh.tex_material(f'watcher_strands_{tier}', strand_texture(512 if tier == 'hd' else 256, 1024 if tier == 'hd' else 512),
                           alpha=True, double=True, rough=.2)
    ho = mh.make_mesh('watcher_hair', mh.to_game(fv, off=off), ff, ff, fuv, smat)
    A.set_weights(ho, Wh, names)
    hair = A.finish_mesh([ho], 'watcher_hair', arm)
    # v8 eye shine: two tiny emissive catchlights on the corneas (skinned to the head) -> node `watcher_eyeshine`
    shine = None
    if WET:
        ev = pos['eyes']
        fwd = rig.grot('head') @ np.array([0, 0, 1.])
        hup = rig.grot('head') @ np.array([0, 1., 0])
        sv, sf = [], []
        for sx in (1, -1):
            e = ev[(ev[:, 0] - rig.gpos('head')[0]) * sx > 0]
            c = e.mean(0)
            r = np.percentile(np.linalg.norm(e - c, axis=1), 90)
            pc = c + fwd * (r * 1.02) + hup * r * .22 + np.cross(hup, fwd) * r * .12
            vv, ff, _ = mh.ellipsoid(pc, r * .11, r * .11, r * .04, 8, 4, mh.frame(np.cross(hup, fwd), hup))
            sf += [[x + len(sv) for x in f] for f in ff]
            sv += list(vv)
        sv = np.array(sv)
        sm = mh.flat_material('watcher_eyeshine', (1, 1, 1), emit=(.85, .92, 1.0), strength=3.0)
        so = mh.make_mesh('watcher_eyeshine', mh.to_game(sv, off=off), sf, mat=sm)
        A.set_weights(so, A.onehot_W(len(sv), names, 'head'), names)
        shine = A.finish_mesh([so], 'watcher_eyeshine', arm, kind='glow')
        shine.visible_shadow = False
    ctx = dict(P=P, rig=rig, bind=bind, sp=sp, off=off, st=A.Stand(P), hb=hb, shine=shine, ground=float(ymin))
    ctx['armL'] = A.ArmPose.capture(rig, 'l', (.2, 0, -1))
    ctx['armR'] = A.ArmPose.capture(rig, 'r', (-.2, 0, -1))
    print('[watcher]', tier, 'tris body', mh.ob_tris(body), 'hair', mh.ob_tris(hair), 'bones', nb,
          'height', round(float(mh.to_game(pos['body'], off=off)[:, 1].max()), 3), flush=True)
    return arm, body, hair, ctx


def light_rig():
    floor = bl.material('occ_floor', color=(.06, .06, .065), kind='vc')
    mh.occluder('occ_floor', (0, -.05, 0), (6, .1, 6), floor)
    bl.sun((-.4, 1.0, -1.1), color=(.62, .70, .82), strength=.75, angle=.25, name='cold_key')
    bl.area((.9, 1.0, -1.6), (1.4, 1.4), (0, 1.2, 0), color=(.55, .62, .75), power=14, name='cold_fill')
    bl.area((0, 2.2, 1.6), (1.5, .8), (0, 1.4, 0), color=(.6, .68, .8), power=20, name='rim')


# ------------------------------------------------------------------ clips

def clips(ctx):
    st, armL, armR, hb = ctx['st'], ctx['armL'], ctx['armR'], ctx['hb']
    rig0 = ctx['rig']

    def claw(s, k=1.0):
        return {f: A.curl_R(rig0, s, f, (a * k, b * k, c * k), spread=sp * (1 if s == 'l' else -1)) for f, a, b, c, sp in
                (('index', .05, .45, .55, -.18), ('middle', .08, .5, .6, -.05), ('ring', .12, .55, .6, .08),
                 ('pinky', .15, .6, .6, .2), ('thumb', -.1, .3, .4, 0))}

    def hang(part=0.0, fwd=0.0, sway=0.0, follow=0.0):
        """hair bones hang under gravity (never swing back into the face); part > 0 swings both halves out
        to the sides (the reveal), fwd > 0 lifts them forward, away from the face"""
        def f(t, rig):
            out = {}
            for s, sx in (('l', 1), ('r', -1)):
                d = np.array([sx * part + sway, -1, max(fwd, 0.0)])
                out['hair_' + s] = dict(aim_mh=d, follow=follow)
            return out
        return f

    # ---------------- idle (6 s): slow sway, the head rolls much too far, then jerks back
    TI = 6.0

    def idle(rig, t):
        w = math.sin(2 * math.pi * t / TI)
        hips(rig, shift=(.22 * w, -.03, .05 * math.sin(4 * math.pi * t / TI)), roll=.03 * w, yaw=.03 * math.sin(2 * math.pi * t / TI + 1))
        spine(rig, roll=-.05 * w, pitch=.02 * math.sin(4 * math.pi * t / TI))
        breathe(rig, t, 1.5, .8)                                        # shallow, quick
        roll = A.keys(t, [(0, 0), (.6, 0), (2.6, -.80), (3.5, -.86), (3.62, -.45), (3.9, -.52), (5.4, .06), (6.0, 0)]) * (.42 if WET else 1)
        tremor = .025 * math.sin(t * 41) * A.keys(t, [(0, 0), (2.4, 0), (2.8, 1), (3.5, 1), (3.7, 0)])
        look(rig, yaw=.12 * math.sin(2 * math.pi * t / TI) + tremor, pitch=.05 * A.loop_noise(t, TI, 3, .4) - .1 * (roll < -.5) * (-roll - .5),
             roll=roll + tremor, neck_share=.5)
        twitch = A.keys(t, [(0, 0), (1.5, 0), (1.56, 1), (1.7, 0), (4.4, 0), (4.45, 1), (4.62, 0)])
        for s, a0 in (('l', armL), ('r', armR)):
            c = dict(a0.curls)
            if s == 'r':
                c['index'] = A.curl_R(rig0, s, 'index', (.10 + .5 * twitch, .18 + .6 * twitch, .25 + .4 * twitch))
                c['middle'] = A.curl_R(rig0, s, 'middle', (.16 + .3 * twitch, .24 + .5 * twitch, .3))
            A.apply_arm(rig, s, A.ArmPose(a0.rel + np.array([0, 0, .1 * w * (1 if s == 'l' else -1)]), a0.hd, a0.pn, a0.pole, c))
        st.legs(rig)

    # ---------------- walk: slow creeping steps (2.4 s cycle), hunched, arms dangling, stutter frames
    stride = WALK_V * WALK_T * 10

    def warp(t):
        """time warp with holds (stutter): every .6 s hold ~.1 s then catch up; periodic over WALK_T"""
        seg = .6
        k = math.floor(t / seg)
        u = t - k * seg
        if u < .1:
            u2 = 0.0 if k % 2 == 0 else u * .3
        elif u < .2:
            u2 = (u - .1) / .1 * .2 if k % 2 == 0 else .03 + (u - .1) / .1 * .17
        else:
            u2 = u
        return k * seg + u2

    def walk(rig, t):
        p = (warp(t) / WALK_T) % 1.0
        c, s2 = math.cos(2 * math.pi * p), math.sin(2 * math.pi * p)
        bob = -.12 * math.cos(4 * math.pi * p - .4)
        hips(rig, shift=(.22 * math.sin(2 * math.pi * p - .4), -.95 + bob, -.25), yaw=-.06 * c, roll=.06 * s2, pitch=.10)
        spine(rig, yaw=.10 * c, roll=-.08 * s2, pitch=.16)
        look(rig, yaw=-.05 * c + .02 * math.sin(t * 23) * (p % .5 < .08), pitch=.12, roll=-.18 + .05 * s2, neck_share=.5)
        ank, fR, bR = A.walk_feet(st, p, stride, step_w=.7, lift=.28, heel_up=.25, toe_up=.08, stance=.66)
        ctx.setdefault('ik_err', []).append(st.legs(rig, ank, fR, bR))
        for s, arm0 in (('l', armL), ('r', armR)):
            q = 2 * math.pi * (p - .12) + (0 if s == 'l' else math.pi)
            a = .14 * -math.cos(q) - .10                   # dangling, lagging pendulum, a little forward
            Rx = rotm(X, -a)
            A.apply_arm(rig, s, A.ArmPose(Rx @ (arm0.rel + np.array([0, .1, .3])), Rx @ arm0.hd, Rx @ arm0.pn, arm0.pole, arm0.curls))

    # ---------------- lunge (1.0 s): anticipation, head snaps up, hair parts, arms rise, mouth gapes
    TL = 1.0
    reachL = A.ArmPose((.35, 2.4, 5.6), nrm((.1, .35, 1)), nrm((.1, -1, .25)), (.6, -.7, -.5), claw('l'))
    reachR = A.ArmPose((-.35, 2.8, 5.7), nrm((-.1, .4, 1)), nrm((-.1, -1, .25)), (-.6, -.7, -.5), claw('r'))

    def lunge(rig, t):
        fw_k = A.keys(t, [(0, 0), (.18, -.04), (.55, 1.0), (1.0, 1.03)])
        dip = A.keys(t, [(0, 0), (.16, -.35), (.4, -.55), (.6, -.75), (1.0, -.72)])
        hips(rig, shift=(0, dip, LUNGE_Z * 10 * fw_k), pitch=.18 * max(0, fw_k))
        spine(rig, pitch=A.keys(t, [(0, 0), (.16, .12), (.45, .05), (.7, .14), (1.0, .14)]))
        snap = A.keys(t, [(0, 0), (.17, -.08), (.27, 1.0), (.33, .92), (1.0, 1.0)])
        jit = .03 * math.sin(t * 57) * (t > .3)
        look(rig, pitch=-.30 * snap + .05 * (1 - snap) + jit, roll=.08 * snap - .04 + jit, yaw=.06 * math.sin(t * 31) * (t > .45), neck_share=.55)
        # the snap ends with the FACE toward the camera (level, a touch up), whatever the torso pitch:
        # measure the head's facing elevation and correct the head bone toward LUNGE_FACE_ELEV
        rig.fk()
        f = rig.grot('head') @ np.array([0, 0, 1.])
        elev = math.asin(max(-1, min(1, f[1])))
        lat, up, fw = A.chest_axes(rig, 'head')
        A.wrot(rig, 'head', lat, -(LUNGE_FACE_ELEV - elev) * snap)
        jaw = A.keys(t, [(0, 0), (.25, 0), (.42, .80), (.7, .88), (1.0, .84)]) + .03 * math.sin(t * 47) * (t > .45)
        rig.fk()
        lat, up, fw = A.chest_axes(rig, 'head')
        A.wrot(rig, 'jaw', lat, jaw)
        ka = A.keys(t, [(0, 0), (.22, 0), (.58, 1), (1.0, 1)])
        for s, a0, r in (('l', armL, reachL), ('r', armR, reachR)):
            kk = ka if s == 'r' else A.keys(t, [(0, 0), (.27, 0), (.62, 1), (1.0, 1)])
            A.apply_arm(rig, s, A.blend_arm(a0, r, kk))
        # left foot planted, right foot steps forward under her
        step = A.keys(t, [(0, 0), (.3, 0), (.6, 1), (1, 1)])
        lift = .9 * math.sin(math.pi * min(1, max(0, (t - .3) / .3)))
        ank, fR = dict(st.ank), dict(st.footR)
        ank['r'] = st.ank['r'] + np.array([.1, lift, LUNGE_Z * 10 * .95]) * np.array([step, 1, step])
        ank['l'] = st.ank['l'] + np.array([0, 0, LUNGE_Z * 10 * .35 * step])
        st.legs(rig, ank, fR)

    def lunge_hair(t, rig):
        # the reveal: both halves swept aside and back past the cheeks (clear eyes + mouth from ~0.3 s)
        part = A.keys(t, [(0, 0), (.2, .05), (.34, HAIR_PART), (.5, HAIR_PART * .92), (1.0, HAIR_PART * .95)])
        back = A.keys(t, [(0, 0), (.2, 0), (.34, HAIR_BACK), (1.0, HAIR_BACK * .9)])
        out = {}
        for s_, sx in (('l', 1), ('r', -1)):
            out['hair_' + s_] = dict(aim_mh=np.array([sx * part, -1, -back]), follow=0.0)
        return out

    HP, HS = (.5, -.04) if WET else (0, 0)            # v8: parted (face visible), heavier over her right side

    def walk_hair(t, rig):
        p = (warp(t) / WALK_T) % 1.0
        return hang(HP, .12, HS + .08 * math.sin(2 * math.pi * p))(t, rig)

    def idle_hair(t, rig):
        return hang(HP, .03, HS + .05 * math.sin(2 * math.pi * t / TI))(t, rig)

    def hair(part=0.0, back=0.0, sway=0.0, follow=0.0):
        out = {}
        for s_, sx in (('l', 1), ('r', -1)):
            out['hair_' + s_] = dict(aim_mh=np.array([sx * part + sway, -1, -back]), follow=follow)
        return out

    def twitch_curls(a0, s, t, times, amt=1.0):
        """fingers flick (curl in/out) around the given times"""
        k = 0.0
        for t0 in times:
            k = max(k, A.keys(t, [(t0 - .06, 0), (t0, 1), (t0 + .14, .3), (t0 + .3, 0)]) if t0 - .06 <= t <= t0 + .3 else 0)
        c = dict(a0.curls)
        if k > 0:
            for f, (a, b, d) in (('index', (.10, .18, .25)), ('middle', (.16, .24, .3)), ('ring', (.24, .3, .32))):
                c[f] = A.curl_R(rig0, s, f, (a + .55 * k * amt, b + .7 * k * amt, d + .5 * k * amt))
        return c

    # ---------------- peek (3.0 s): hidden behind a doorframe edge on her LEFT, the left hand curls round
    # the edge, she leans her head and shoulder out past it (head tilted far over), holds, snaps back
    TP = 3.0
    grip = A.ArmPose((2.1, .6, 2.4), nrm((.15, .55, 1)), nrm((-1, .1, -.1)), (.8, -.4, -.6), claw('l', .9))

    def peek(rig, t):
        k = A.keys(t, [(0, 0), (.35, 0), (1.15, 1), (2.15, 1), (2.45, .15), (2.6, 0), (3.0, 0)])
        trem = .015 * math.sin(t * 37) * (1.2 < t < 2.2)
        hips(rig, shift=(1.1 * k, -.12 * k, 0), roll=-.05 * k)
        spine(rig, roll=-.42 * k, pitch=.04 * k, yaw=.10 * k, share=(.2, .35, .45))
        look(rig, roll=-.45 * k + trem, yaw=-.30 * k + trem, pitch=-.42 * k + .05, neck_share=.5)
        kh = A.keys(t, [(0, 0), (.15, 0), (.6, 1), (2.3, 1), (2.7, 0)])
        A.apply_arm(rig, 'l', A.blend_arm(armL, grip, kh))
        A.apply_arm(rig, 'r', A.ArmPose(armR.rel, armR.hd, armR.pn, armR.pole, twitch_curls(armR, 'r', t, (1.6,))))
        st.legs(rig)

    def peek_hair(t, rig):
        k = A.keys(t, [(0, 0), (.35, 0), (1.15, 1), (2.15, 1), (2.6, 0)])
        return hair(part=.3 * k, back=.55 * k, sway=.85 * k)

    # ---------------- stand (6 s loop): dead still, a slow head tilt, fingers twitch
    TS = 6.0

    def stand(rig, t):
        tilt = A.keys(t, [(0, 0), (1.0, 0), (3.6, .62), (4.4, .62), (5.6, 0)], TS) * (.4 if WET else 1)
        jerk = A.keys(t, [(0, 0), (3.9, 0), (3.95, .08), (4.1, 0)], TS)
        look(rig, roll=-tilt - jerk, pitch=-.32 * min(1, tilt / .3) + .03, yaw=.04 * tilt, neck_share=.45)
        breathe(rig, t, 3.0, .25)
        for s, a0, tw in (('l', armL, (2.2, 5.1)), ('r', armR, (.8, 3.3, 3.45))):
            A.apply_arm(rig, s, A.ArmPose(a0.rel, a0.hd, a0.pn, a0.pole, twitch_curls(a0, s, t, tw)))
        st.legs(rig)

    def stand_hair(t, rig):
        tilt = A.keys(t, [(0, 0), (1.0, 0), (3.6, .62), (4.4, .62), (5.6, 0)], TS)
        return hair(part=(.5 if WET else .42) + .1 * tilt, back=.42, sway=-.3 * tilt + (HS if WET else 0))

    # ---------------- turn away (2.0 s): turns her back (180 deg, two shuffling steps), then 2 steps away
    TT_ = 2.0
    TURN_STRIDE = 7.0            # dm per 2 steps
    TURN_WT = 1.05               # s for those two steps
    c0 = rig0.head['Root'].copy()

    def turn(rig, t):
        yaw = math.pi * A.keys(t, [(0, 0), (.12, 0), (.85, 1), (2.0, 1)])
        yl = math.pi * A.keys(t, [(0, 0), (.45, 0), (.8, 1), (2.0, 1)])       # left foot follows
        yr = math.pi * A.keys(t, [(0, 0), (.15, 0), (.5, 1), (2.0, 1)])       # right foot leads
        rig.R['Root'] = rotm(Y, yaw) @ rig.R['Root']
        rig.fk()
        hips(rig, shift=(0, -.15 - .1 * A.keys(t, [(0, 0), (.3, 1), (.9, 1), (1.0, 0)]), 0), pitch=.06)
        spine(rig, pitch=.10, yaw=-.15 * math.sin(math.pi * min(1, t / .85)))
        look(rig, pitch=.15, roll=.12, yaw=.35 * math.sin(math.pi * min(1, t / .9)), neck_share=.5)
        ank, fR, bR = {}, {}, {}
        for s_, ya, t0 in (('l', yl, .45), ('r', yr, .15)):
            Ry = rotm(Y, ya)
            lift = .45 * math.sin(math.pi * min(1, max(0, (t - t0) / .35)))
            ank[s_] = c0 + Ry @ (st.ank[s_] - c0) + np.array([0, lift, 0])
            fR[s_] = Ry @ st.footR[s_]
            bR[s_] = Ry @ st.ballR[s_]
        w = A.keys(t, [(0, 0), (.85, 0), (1.0, 1), (2.0, 1)])
        if w > 0:
            p = max(0.0, (t - .95) / TURN_WT) % 1.0
            wa, wf, wb = A.walk_feet(st, p, TURN_STRIDE, step_w=.75, lift=.4, heel_up=.3, toe_up=.1, stance=.62)
            Rt = rotm(Y, math.pi)
            for s_ in 'lr':
                ank[s_] = ank[s_] * (1 - w) + (c0 + Rt @ (wa[s_] - c0)) * w
                fR[s_] = A.slerp_m(fR[s_], Rt @ wf[s_], w)
                bR[s_] = A.slerp_m(bR[s_], Rt @ wb[s_], w)
        st.legs(rig, ank, fR, bR)
        for s_, a0 in (('l', armL), ('r', armR)):
            A.apply_arm(rig, s_, a0)

    def turn_hair(t, rig):
        return hair(sway=.0, back=.1)

    # ---------------- glimpse walk (1.6 s loop = 2 cycles): fast, gliding, the upper body does not bob
    GT = .8
    GSTRIDE = GLIDE_V * GT * 10

    def glide(rig, t):
        p = (t / GT) % 1.0
        hips(rig, shift=(0, -.55, -.1), pitch=.05)
        spine(rig, pitch=.04, roll=.0)
        rig.fk()
        rig.set_world('head', rotm(X, .25) @ rotm(Z, .12) @ st.headR)
        ank, fR, bR = A.walk_feet(st, p, GSTRIDE, step_w=.7, lift=.18, heel_up=.12, toe_up=.04, stance=.55)
        ctx.setdefault('ik_err_g', []).append(st.legs(rig, ank, fR, bR))
        for s_, a0 in (('l', armL), ('r', armR)):
            A.apply_arm(rig, s_, A.ArmPose(rotm(X, .08) @ a0.rel, a0.hd, a0.pn, a0.pole, a0.curls))

    def glide_hair(t, rig):
        return hair(back=.35)

    # ---------------- crouch (4.0 s loop): squatting in a corner, arms round the knees, rocking
    TC = 4.0

    def crouch(rig, t):
        r = math.sin(2 * math.pi * t / (TC / 2))
        hips(rig, shift=(0, -5.0, -1.3 + .25 * r), pitch=.12 + .06 * r)
        spine(rig, pitch=.22 + .10 * r)
        twitch = A.keys(t, [(0, 0), (2.9, 0), (2.96, 1), (3.15, 0)])
        look(rig, pitch=-.15 + .08 * r, roll=-.35 - .15 * twitch, yaw=.1 * twitch, neck_share=.5)
        ank, fR = dict(st.ank), dict(st.footR)
        for s_, sx in (('l', 1), ('r', -1)):
            ank[s_] = st.ank[s_] + np.array([sx * .25, 0, .9])
        st.legs(rig, ank, fR)
        rig.fk()
        for s_, sx in (('l', 1), ('r', -1)):
            kn = rig.gpos('calf_' + s_)
            Rc = rig.grot('spine_03')
            sh = rig.gpos('upperarm_' + s_)
            wr = kn + np.array([-sx * .55, -.15, .9])
            A.apply_arm(rig, s_, A.ArmPose(Rc.T @ (wr - sh), Rc.T @ nrm(np.array([-sx, -.3, .2])), Rc.T @ nrm(np.array([0, -.2, -1])),
                                           Rc.T @ np.array([sx * 1.0, -.2, -.6]), twitch_curls(armL if s_ == 'l' else armR, s_, t, (1.4,) if s_ == 'r' else ())))

    def crouch_hair(t, rig):
        return hair(part=.3, back=.3)

    return [A.Clip('watcher_idle', TI, idle, extra=idle_hair), A.Clip('watcher_walk', WALK_T, walk, extra=walk_hair),
            A.Clip('watcher_lunge', TL, lunge, loop=False, extra=lunge_hair),
            A.Clip('watcher_peek', TP, peek, loop=False, extra=peek_hair),
            A.Clip('watcher_stand', TS, stand, extra=stand_hair),
            A.Clip('watcher_turn_away', TT_, turn, loop=False, extra=turn_hair),
            A.Clip('watcher_glimpse_walk', 2 * GT, glide, extra=glide_hair),
            A.Clip('watcher_crouch', TC, crouch, extra=crouch_hair)]


# ------------------------------------------------------------------ v8 clips (STORY_V8: much scarier)

CRAWL_T = 1.6                # s per crawl cycle (ceiling / wall)
CRAWL_V = .55                # m/s root speed of watcher_ceiling_crawl / watcher_wall_crawl
CHASE_T = 1.2                # s: two jerky run cycles
CHASE_V = 3.2                # m/s root speed of watcher_chase_run
DRAG_T = 2.4                 # s per drag cycle (one pull per arm)
DRAG_V = .45                 # m/s root speed of watcher_floor_drag
V8_SPEED = {'watcher_ceiling_crawl': CRAWL_V, 'watcher_wall_crawl': CRAWL_V, 'watcher_chase_run': CHASE_V,
            'watcher_floor_drag': DRAG_V}


def v8_clips(ctx):
    import family_anim as FA
    st, armL, armR = ctx['st'], ctx['armL'], ctx['armR']
    rig0 = ctx['rig']
    g = ctx['ground']

    def claw(s, k=1.0):
        return {f: A.curl_R(rig0, s, f, (a * k, b * k, c * k), spread=sp * (1 if s == 'l' else -1)) for f, a, b, c, sp in
                (('index', .05, .45, .55, -.18), ('middle', .08, .5, .6, -.05), ('ring', .12, .55, .6, .08),
                 ('pinky', .15, .6, .6, .2), ('thumb', -.1, .3, .4, 0))}

    def splay(s, k=1.0):
        """fingers spread flat (on a surface), tips curling slightly: long spider fingers"""
        return {f: A.curl_R(rig0, s, f, (-.15 * k, .12 * k, .25 * k), spread=sp * k * (1 if s == 'l' else -1)) for f, sp in
                (('index', -.28), ('middle', -.08), ('ring', .12), ('pinky', .3), ('thumb', 0))}

    def hair(part=0.0, back=0.0, sway=0.0, down=None):
        out = {}
        for s_, sx in (('l', 1), ('r', -1)):
            d = np.array([sx * part + sway, -1, -back]) if down is None else np.asarray(down, float) + np.array([sx * part, 0, 0])
            out['hair_' + s_] = dict(aim_mh=d, follow=0.0)
        return out

    def stutter(t, period, seed=3):
        """jerky time: holds and lurches (periodic)"""
        n = 6
        u = (t % period) / period * n
        k = math.floor(u)
        f = u - k
        hold = .35 + .3 * ((math.sin(k * 12.9898 + seed) * 43758.5453) % 1.0)
        f2 = 0.0 if f < hold else A.ss((f - hold) / (1 - hold)) ** .7
        return (math.floor(t / period) * n + k + f2) / n * period

    # ---------------------------------------------------------- crawl on a surface (floor / ceiling / wall)
    def crawl_pose(rig, t, n, f, O, period, speed, head):
        """spider crawl on hands and feet on the plane through O with normal n (toward her body), travelling along f.
        elbows up and backward, knees out: limbs bent the wrong way. head(rig, t) turns the head."""
        n, f = nrm(n), nrm(f)
        l = np.cross(n, f)                       # her left (MH +x when n=+Y, f=+Z)
        tt = stutter(t, period)
        ph = (tt / period) % 1.0
        beta = .18
        hd_ = nrm(f * math.cos(beta) - n * math.sin(beta))
        belly = nrm(-n * math.cos(beta) - f * math.sin(beta))
        Rb = mh.frame(hd_, belly) @ mh.frame(Y, Z).T
        rig.R['Root'] = Rb @ rig.R['Root']
        rig.fk()
        bob = .25 * math.sin(4 * math.pi * ph)
        pel = O + n * (4.4 + bob) - f * 2.0
        rig.T = rig.T + (pel - rig.gpos('pelvis'))
        rig.fk()
        A.wrot(rig, 'pelvis', hd_, .12 * math.sin(2 * math.pi * ph))
        spine(rig, yaw=.18 * math.sin(2 * math.pi * ph), roll=.1 * math.cos(2 * math.pi * ph), pitch=-.10)
        stride = speed * period * 10
        rig.fk()
        hipc = (rig.gpos('thigh_l') + rig.gpos('thigh_r')) / 2
        shc = (rig.gpos('upperarm_l') + rig.gpos('upperarm_r')) / 2

        def contact(base, ph0, spread, side):
            q = (ph - ph0) % 1.0
            stance = .62
            if q < stance:
                u = q / stance
                df, lift = stride / 2 - stride * u, 0.0
            else:
                u = (q - stance) / (1 - stance)
                df = -stride / 2 + stride * A.ss(u)
                lift = 1.3 * math.sin(math.pi * u) ** .7
            p = base + f * df + l * side * spread
            p = p - n * np.dot(p - O, n)         # on the plane
            return p, lift
        for s, sx, ph0 in (('l', 1, 0.0), ('r', -1, .5)):
            # feet (diagonal pairs with the opposite hands)
            p, lift = contact(hipc + f * .3, ph0 + .5, 2.3, sx)
            ank = p + n * (.75 + lift)
            fR = mh.frame(nrm(f * .7 + l * sx * .7), n) @ mh.frame(Z, Y).T
            FA.ik_leg_pole(rig, s, ank, fR, nrm(l * sx * 1.0 + n * .9 + f * .2))
        rig.fk()
        for s, sx, ph0 in (('l', 1, 0.0), ('r', -1, .5)):
            p, lift = contact(shc + f * 3.0, ph0, 2.8, sx)
            hd = nrm(f * .75 + l * sx * .55 - n * .1)
            wr = p - hd * 1.05 + n * (.35 + lift)
            A.apply_world(rig, s, A.ArmPose(wr, hd, -n, nrm(l * sx * .55 + n * 1.0 - f * .7), splay(s)))
        rig.fk()
        head(rig, t, ph)
        return ph

    def ceiling(rig, t):
        O = np.array([0, g, 0])

        def head(rig, t, ph):
            # the head twisted round (far too far) so the face looks DOWN at you, small jerks
            jit = .04 * math.sin(t * 29) * (math.sin(t * 3.1) > .6)
            look(rig, yaw=2.55 + jit, pitch=-.25 + .1 * math.sin(2 * math.pi * ph), roll=.15, neck_share=.45)
            FA.jaw(rig, .25 + .15 * max(0, math.sin(t * 1.7)))
        crawl_pose(rig, t, -Y, Z, O, CRAWL_T, CRAWL_V, head)

    def wall(rig, t):
        O = np.array([0, g, 0])

        def head(rig, t, ph):
            # head-first down the wall: the head bent back so the face turns out into the room
            jit = .05 * math.sin(t * 31) * (math.sin(t * 2.3) > .5)
            look(rig, pitch=-1.25 + jit, roll=.35 + .08 * math.sin(2 * math.pi * ph), yaw=.2, neck_share=.5)
            FA.jaw(rig, .2 + .15 * max(0, math.sin(t * 2.1)))
        crawl_pose(rig, t, Z, -Y, O + np.array([0, 12.0, 0]), CRAWL_T, CRAWL_V, head)

    # ---------------------------------------------------------- chase run: fast, jerky, arms forward
    c_stride = CHASE_V * (CHASE_T / 2) * 10
    reachL = A.ArmPose((.6, .4, 5.3), nrm((.1, .1, 1)), nrm((.15, -1, .2)), (.8, -.8, -.4), claw('l', .8))
    reachR = A.ArmPose((-.6, .1, 5.4), nrm((-.1, .1, 1)), nrm((-.15, -1, .2)), (-.8, -.8, -.4), claw('r', .8))

    def chase(rig, t):
        tt = stutter(t, CHASE_T / 2, seed=7) * .35 + t * .65       # mostly steady (feet must not slide) + lurches
        ph = (tt / (CHASE_T / 2)) % 1.0
        c, s2 = math.cos(2 * math.pi * ph), math.sin(2 * math.pi * ph)
        bob = .35 * math.cos(4 * math.pi * ph - .9)
        hips(rig, shift=(.15 * s2, -1.35 + bob, .3), yaw=-.18 * c, roll=.08 * s2, pitch=.22)
        spine(rig, yaw=.12 * c, roll=-.10 * s2, pitch=.36)
        jit = .06 * math.sin(t * 37) * (math.sin(t * 5.3) > .3)
        look(rig, pitch=-.55 + .05 * math.cos(4 * math.pi * ph), roll=.22 + jit, yaw=jit, neck_share=.55)
        rig.fk()
        f = rig.grot('head') @ np.array([0, 0, 1.])
        elev = math.asin(max(-1, min(1, f[1])))
        lat, up, fw = A.chest_axes(rig, 'head')
        A.wrot(rig, 'head', lat, -(0.05 - elev))
        FA.jaw(rig, .55 + .1 * math.sin(t * 19))
        ank, fR, bR = A.walk_feet(st, ph, c_stride, stance=.34, step_w=.85, lift=2.2, heel_up=.7, toe_up=.12)
        ctx.setdefault('ik_err_chase', []).append(st.legs(rig, ank, fR, bR))
        for s_, a0, k0 in (('l', reachL, 0), ('r', reachR, math.pi)):
            sw = math.sin(2 * math.pi * ph + k0)
            A.apply_arm(rig, s_, a0.offset(d=(0, .5 * sw, .6 * sw)))

    # ---------------------------------------------------------- head snap (1.6 s one-shot): face turned away, then SNAP to you
    def level_face(rig, k, elev_t=0.0):
        rig.fk()
        f = rig.grot('head') @ np.array([0, 0, 1.])
        elev = math.asin(max(-1, min(1, f[1])))
        lat, up, fw = A.chest_axes(rig, 'head')
        A.wrot(rig, 'head', lat, -(elev_t - elev) * k)

    def head_snap(rig, t):
        snap = A.keys(t, [(0, 0), (.72, 0), (.80, 1.12), (.88, .96), (.98, 1.0), (1.6, 1.0)])
        trem = .012 * math.sin(t * 43) * (t < .72) + .02 * math.sin(t * 61) * (t > .8)
        breathe(rig, t, 1.6, .4)
        look(rig, yaw=-1.62 * (1 - snap) + trem, pitch=.15 * (1 - snap), roll=-.1 * (1 - snap) + .14 * snap + trem, neck_share=.3)
        level_face(rig, snap)
        FA.jaw(rig, A.keys(t, [(0, 0), (.95, 0), (1.6, .35)]))
        for s_, a0 in (('l', armL), ('r', armR)):
            A.apply_arm(rig, s_, a0)
        st.legs(rig)

    def head_snap_hair(t, rig):
        snap = A.keys(t, [(0, 0), (.72, 0), (.85, 1), (1.6, 1)])
        return hair(part=.35 + .55 * snap, back=.2 + .4 * snap, sway=.3 * (1 - snap))

    # ---------------------------------------------------------- face close (3.2 s one-shot): face filling the frame, mouth opening
    def face_close(rig, t):
        lean = A.keys(t, [(0, .85), (3.2, 1.0)])
        hips(rig, shift=(0, -.3, .6 * lean), pitch=.06)
        spine(rig, pitch=.16 * lean)
        breathe(rig, t, 2.2, .3)
        trem = .01 * math.sin(t * 47) + .015 * math.sin(t * 13)
        tilt = A.keys(t, [(0, .05), (1.5, .2), (3.2, .32)])
        look(rig, roll=tilt + trem, yaw=.05 * math.sin(t * .9) + trem, neck_share=.5)
        level_face(rig, 1.0, .04)
        FA.jaw(rig, A.keys(t, [(0, .02), (.6, .05), (2.6, .78), (3.2, .9)]) + .02 * math.sin(t * 23) * (t > 1.5))
        for s_, a0 in (('l', armL), ('r', armR)):
            A.apply_arm(rig, s_, a0)
        st.legs(rig)

    def face_close_hair(t, rig):
        return hair(part=1.0, back=.7, sway=.06)

    # ---------------------------------------------------------- reach (2.6 s one-shot): an arm reaching out of the dark to you
    reach_pose = A.ArmPose((-.2, 1.2, 6.4), nrm((0, -.05, 1)), nrm((-.1, -1, -.1)), (-.9, -.7, -.3), splay('r', 1.0))
    reach_claw = reach_pose.offset(d=(0, -.2, .1), curls=claw('r', 1.1))

    def reach(rig, t):
        k = A.keys(t, [(0, 0), (.3, 0), (1.9, 1), (2.6, 1)])
        cl = A.keys(t, [(0, 0), (1.9, 0), (2.3, 1), (2.6, 1)])
        hips(rig, shift=(-.1 * k, -.3 * k, .9 * k), pitch=.08 * k)
        spine(rig, pitch=.18 * k, yaw=.12 * k)
        breathe(rig, t, 1.8, .5)
        look(rig, roll=-.2 - .1 * k, pitch=.1 - .45 * k, yaw=-.05, neck_share=.5)
        FA.jaw(rig, .1 + .25 * cl)
        A.apply_arm(rig, 'r', A.blend_arm(A.blend_arm(armR, reach_pose, k), reach_claw, cl))
        A.apply_arm(rig, 'l', armL.offset(curls=claw('l', .5 + .5 * k)))
        ank = dict(st.ank)
        ank['r'] = st.ank['r'] + np.array([0, .6 * math.sin(math.pi * min(1, max(0, (t - .5) / .6))), 2.5 * A.ss((t - .5) / .6)])
        st.legs(rig, ank)

    def reach_hair(t, rig):
        k = A.keys(t, [(0, 0), (.3, 0), (1.9, 1), (2.6, 1)])
        return hair(part=.3 + .45 * k, back=.2 + .3 * k, sway=.15 * k)

    # ---------------------------------------------------------- bed lean (5 s loop): over the sleeper's face, looking straight down
    TBL = 5.0

    def bed_lean(rig, t):
        b = math.sin(2 * math.pi * t / TBL)
        hips(rig, shift=(0, -4.6, -1.0), pitch=.35)
        spine(rig, pitch=1.05 + .03 * b)
        breathe(rig, t, 2.5, .6)
        tilt = A.keys(t, [(0, -.1), (1.6, -.32), (2.2, -.28), (3.6, .12), (5.0, -.1)])
        look(rig, pitch=.35, roll=tilt + .01 * math.sin(t * 41), neck_share=.4)
        rig.fk()
        f = rig.grot('head') @ np.array([0, 0, 1.])
        lat, up, fw = A.chest_axes(rig, 'head')
        # face straight down (head forward axis -> -Y)
        ang = math.atan2(f[2], -f[1])
        A.wrot(rig, 'head', lat, ang * .9)
        FA.jaw(rig, .12 + .05 * b)
        # kneeling: knees on the floor, feet behind
        ank, fR = dict(st.ank), dict(st.footR)
        for s_, sx in (('l', 1), ('r', -1)):
            ank[s_] = np.array([st.ank[s_][0] + sx * .6, g + .7, st.ank[s_][2] - 3.2])
            fR[s_] = rotm(X, 1.3) @ st.footR[s_]
            FA.ik_leg_pole(rig, s_, ank[s_], fR[s_], np.array([sx * .3, 0, 1]))
        rig.fk()
        # right hand: fingertips down to the sleeper's face (the touch), left hand planted on the mattress
        hc = rig.gpos('head')
        ft = np.array([hc[0] - .6, g + 2.6, hc[2] + .4])
        touch = .3 * A.keys(t, [(0, 0), (1.8, 0), (2.6, 1), (3.6, 1), (4.4, 0)], TBL)
        hdR = nrm(np.array([.2, -1, .4]))
        A.apply_world(rig, 'r', A.ArmPose(ft - hdR * 2.0 + np.array([0, -touch * 3, 0]), hdR, nrm(np.array([.3, .1, -1])),
                                          np.array([-1, .6, -.2]), splay('r', .6)))
        A.apply_world(rig, 'l', A.ArmPose(np.array([hc[0] + 3.0, g + 1.5, hc[2] - .5]), nrm(np.array([.3, -1, .5])),
                                          nrm(np.array([0, -.3, 1])), np.array([1, .6, -.3]), claw('l', .5)))

    def bed_lean_hair(t, rig):
        return hair(part=.30, down=(0, -1, .05))

    # ---------------------------------------------------------- floor drag (2.4 s loop): dragging herself on her belly
    def drag(rig, t):
        rig.R['Root'] = rotm(X, math.pi / 2 - .12) @ rig.R['Root']
        rig.fk()
        if 'drag_T' not in ctx:
            T0 = rig.T.copy()
            hc = ctx['P'].h
            ids = hc.group_verts('body')
            W = rig0.W[ids]
            m = W[:, [rig0.bi[x] for x in ('pelvis', 'spine_01', 'spine_02', 'thigh_l', 'thigh_r')]].sum(1) > .5
            v = rig.skin(hc.co[ids][m], W[m])
            rig.T = rig.T + np.array([0, g + .2 - v[:, 1].min(), -rig.gpos('pelvis')[2]])
            ctx['drag_T'] = rig.T - T0
            rig.T = T0
        rig.T = rig.T + ctx['drag_T']
        rig.fk()
        ph = (t / DRAG_T) % 1.0
        surge = math.sin(2 * math.pi * ph * 2)
        rig.T = rig.T + np.array([0, .15 * max(0, surge), .25 * surge])
        rig.fk()
        spine(rig, pitch=-.32 - .06 * surge, roll=.12 * math.sin(2 * math.pi * ph), yaw=.15 * math.sin(2 * math.pi * ph))
        look(rig, pitch=-.85 + .05 * surge, roll=.2 + .04 * math.sin(t * 29) * (math.sin(t * 2.7) > .5), neck_share=.5)
        FA.jaw(rig, .35 + .2 * max(0, -surge))
        # legs: dragged, limp, toes down
        for s_, sx in (('l', 1), ('r', -1)):
            rig.R['thigh_' + s_] = rotm(Z, sx * (.12 + .05 * math.sin(2 * math.pi * ph + sx))) @ rig.R['thigh_' + s_]
            rig.R['calf_' + s_] = rotm(X, .25 + .15 * max(0, math.sin(2 * math.pi * ph + (0 if sx > 0 else math.pi))))
            rig.R['foot_' + s_] = rotm(X, -.9)
        rig.fk()
        stride = DRAG_V * DRAG_T * 10
        shc = (rig.gpos('upperarm_l') + rig.gpos('upperarm_r')) / 2
        for s_, sx, ph0 in (('l', 1, 0.0), ('r', -1, .5)):
            q = (ph - ph0) % 1.0
            reach_f = .35
            front, backz = shc[2] + 5.2, shc[2] + 5.2 - stride * (1 - reach_f)
            if q < reach_f:
                u = A.ss(q / reach_f)
                z = backz + (front - backz) * u
                lift = 1.6 * math.sin(math.pi * u)
            else:
                z = front - DRAG_V * 10 * (q - reach_f) * DRAG_T
                lift = 0.0
            p = np.array([shc[0] + sx * 1.6, g, z])
            hd = nrm(np.array([sx * .25, -.1, 1]))
            A.apply_world(rig, s_, A.ArmPose(p - hd * 1.1 + np.array([0, .35 + lift, 0]), hd, np.array([0, -1., 0]),
                                             np.array([sx * 1, .8, -.3]), splay(s_, .8) if q >= reach_f else claw(s_, .7)))

    def drag_hair(t, rig):
        return hair(part=.35, down=(0, -1, .3))

    return [A.Clip('watcher_ceiling_crawl', CRAWL_T, ceiling, extra=lambda t, rig: hair(part=.25, down=(0, -1, 0))),
            A.Clip('watcher_wall_crawl', CRAWL_T, wall, extra=lambda t, rig: hair(part=.3, down=(0, -1, .25))),
            A.Clip('watcher_chase_run', CHASE_T, chase, extra=lambda t, rig: hair(part=.5, back=.9)),
            A.Clip('watcher_head_snap', 1.6, head_snap, loop=False, extra=head_snap_hair),
            A.Clip('watcher_face_close', 3.2, face_close, loop=False, extra=face_close_hair),
            A.Clip('watcher_reach', 2.6, reach, loop=False, extra=reach_hair),
            A.Clip('watcher_bed_lean', TBL, bed_lean, extra=bed_lean_hair),
            A.Clip('watcher_floor_drag', DRAG_T, drag, extra=drag_hair)]


# ------------------------------------------------------------------ previews

def previews(arm, tier):
    import bpy
    tag = '' if tier == 'hd' else '_light'
    for clip, n in (('watcher_idle', 7), ('watcher_walk', 8), ('watcher_lunge', 8), ('watcher_peek', 7), ('watcher_stand', 7),
                    ('watcher_turn_away', 7), ('watcher_glimpse_walk', 7), ('watcher_crouch', 7)):
        A.clip_strip(os.path.join(PREV, f'anim_{clip}_front{tag}.png'), arm, clip, n, (.5, 1.45, -3.0), (0, .95, 0), res=(200, 340), samples=10, lens=32)
        A.clip_strip(os.path.join(PREV, f'anim_{clip}_side{tag}.png'), arm, clip, n, (-3.2, 1.2, -.6), (0, .9, -.3), res=(200, 340), samples=10, lens=30)
    from PIL import Image
    rows = [Image.open(os.path.join(PREV, f'anim_{c}_front{tag}.png')) for c in
            ('watcher_peek', 'watcher_stand', 'watcher_turn_away', 'watcher_glimpse_walk', 'watcher_crouch')]
    sheet = Image.new('RGB', (max(r.width for r in rows), sum(r.height for r in rows)))
    y = 0
    for r in rows:
        sheet.paste(r, (0, y))
        y += r.height
    sheet.save(os.path.join(PREV, f'anim_watcher_v7_sheet{tag}.png'))
    for c, f, e, l in (('watcher_peek', 48, (0, 1.6, -1.3), (-.15, 1.5, 0)), ('watcher_stand', 120, (0, 1.65, -1.1), (0, 1.55, 0)),
                       ('watcher_crouch', 30, (.3, .8, -1.6), (0, .5, 0))):
        A.play(arm, c, f)
        mh.qa_render(os.path.join(PREV, f'anim_{c}_face{tag}.png'), e, l, lens=35, res=(360, 420), samples=16)
    # key poses: face close-ups (the jumpscare frame) and a full-body still in the baked light
    lunge_check(arm, os.path.join(PREV, f'anim_watcher_lunge_headcam{tag}.png'))
    lunge_check(arm, os.path.join(PREV, f'anim_watcher_lunge_headcam_wide{tag}.png'), dist=1.1)
    if tier == 'hd':
        face_flash(arm)
    A.play(arm, 'watcher_lunge', 24)
    mh.qa_render(os.path.join(PREV, f'anim_watcher_lunge_face{tag}.png'), (0, 1.7, -1.45), (0, 1.62, -.5), lens=40, res=(540, 540), samples=24)
    A.play(arm, 'watcher_lunge', 30)
    bl.preview(os.path.join(PREV, f'anim_watcher_lunge_end{tag}.png'), (0, 1.55, -1.6), (0, 1.5, -.4), lens=30, res=(540, 760), samples=48)
    A.play(arm, 'watcher_idle', 80)
    bl.preview(os.path.join(PREV, f'anim_watcher_idle_key{tag}.png'), (.6, 1.5, -2.6), (0, 1.05, 0), lens=34, res=(540, 860), samples=48)
    A.rest(arm)
    mh.qa_render(os.path.join(PREV, f'anim_watcher_face{tag}.png'), (.0, 1.55, -.75), (0, 1.55, 0), lens=45, res=(540, 540), samples=24)
    bpy.data.objects['watcher_hair'].hide_render = True
    mh.qa_render(os.path.join(PREV, f'anim_watcher_face_nohair{tag}.png'), (.0, 1.55, -.75), (0, 1.55, 0), lens=45, res=(540, 540), samples=24)
    bpy.data.objects['watcher_hair'].hide_render = False


V8_VIEWS = {
    'watcher_ceiling_crawl': ((-1.6, -1.9, -2.2), (0, -.55, 0)),     # node at the ceiling: looking up from below
    'watcher_wall_crawl': ((-2.2, 1.2, -2.8), (0, 1.3, -.3)),
    'watcher_chase_run': ((-3.0, 1.2, -.8), (0, .9, 0)),
    'watcher_head_snap': ((.3, 1.6, -1.8), (0, 1.45, 0)),
    'watcher_face_close': ((.0, 1.55, -1.2), (0, 1.5, -.1)),
    'watcher_reach': ((-1.6, 1.5, -2.6), (0, 1.2, -.4)),
    'watcher_bed_lean': ((-2.2, 1.2, -1.6), (0, .55, -.3)),
    'watcher_floor_drag': ((-2.4, 1.0, -1.6), (0, .25, -.2)),
}


def torch_shot(path, eye, look_at, res=(540, 760), lens=30, samples=48, power=60):
    """a dark room lit only by a torch-like spot from the camera (cold-white phone LED)"""
    import bpy
    sc = bpy.context.scene
    w = sc.world.node_tree.nodes['Background']
    old = tuple(w.inputs[0].default_value), w.inputs[1].default_value
    w.inputs[0].default_value = (.002, .0025, .004, 1)
    hidden = [o for o in sc.objects if o.type == 'LIGHT' or o.name.startswith('occ_')]
    for o in hidden:
        o.hide_render = True
    e = np.array(eye)
    lights = [bl.spot(tuple(e + [.08, -.06, 0]), tuple(look_at), color=(.86, .92, 1.0), power=power, angle=.75, blend=.55, radius=.01, name='torch')]
    bl.preview(path, eye, look_at, lens=lens, res=res, samples=samples)
    for o in lights:
        bpy.data.objects.remove(o)
    for o in hidden:
        o.hide_render = False
    w.inputs[0].default_value, w.inputs[1].default_value = old[0], old[1]


def head_world(arm):
    import bpy
    bpy.context.view_layer.update()
    hb = arm.matrix_world @ arm.pose.bones['head'].head
    return np.array([hb.x, hb.z, -hb.y])


def v8_previews(arm, tier):
    from PIL import Image
    tag = '' if tier == 'hd' else '_light'
    rows = []
    for c, (e, l) in V8_VIEWS.items():
        p = os.path.join(bl.WORK, 'tmp_strip', f'{c}_v8row.png')
        A.clip_strip(p, arm, c, 6, e, l, res=(190, 270), samples=8, lens=30)
        rows.append(Image.open(p).convert('RGB'))
    sheet = Image.new('RGB', (max(r.width for r in rows), sum(r.height for r in rows)))
    y = 0
    for r in rows:
        sheet.paste(r, (0, y))
        y += r.height
    sheet.save(os.path.join(PREV, f'v8_chars_watcher_clips{tag}.png'))
    # torch-lit close-ups (the game's framings)
    shots = []
    A.play(arm, 'watcher_face_close', 96)
    h = head_world(arm)
    shots.append(('face_close_045m', h + [0, .02, -.45], h + [0, .02, 0], 34))
    A.play(arm, 'watcher_head_snap', 47)
    h = head_world(arm)
    shots.append(('head_snap_end', h + [.05, 0, -.9], h, 34))
    for name, eye, lk, lens in shots[:1]:
        pass
    out = []
    for clip, f, fn in (('watcher_face_close', 96, lambda h: (h + [0, .03, -.45], h + [0, .03, 0], 34)),
                        ('watcher_face_close', 30, lambda h: (h + [0, .03, -.6], h + [0, .03, 0], 30)),
                        ('watcher_head_snap', 47, lambda h: (h + [.05, 0, -.9], h, 34)),
                        ('watcher_bed_lean', 60, lambda h: (np.array([h[0] + .04, .22, h[2] - .12]), h + [0, -.12, -.02], 28)),
                        ('watcher_reach', 77, lambda h: (np.array([0, 1.6, -1.75]), np.array([0, 1.4, -.4]), 30)),
                        ('watcher_ceiling_crawl', 20, lambda h: (np.array([.1, -1.15, -1.7]), np.array([0, -.5, -.2]), 26))):
        A.play(arm, clip, f)
        h = head_world(arm)
        e, l, lens = fn(h)
        p = os.path.join(PREV, f'v8_chars_watcher_torch_{clip[8:]}_{f}{tag}.png')
        torch_shot(p, tuple(e), tuple(l), res=(540, 540) if 'face' in clip or 'snap' in clip else (540, 760), lens=lens,
                   samples=24 if bl.QUICK else 64, power=25 if 'face' in clip or 'bed' in clip else 60)
        out.append(p)
    A.rest(arm)
    print('[watcher] v8 previews', out, flush=True)
    # where the face ends up (node-local game coords) for camera placement
    for clip, f in (('watcher_face_close', 96), ('watcher_head_snap', 47), ('watcher_bed_lean', 0), ('watcher_reach', 77)):
        A.play(arm, clip, f)
        print(f'[watcher] head bone at {clip} f{f}:', np.round(head_world(arm), 3).tolist(), flush=True)
    A.rest(arm)


def _brick_material():
    import bpy
    m = bpy.data.materials.get('cor_brick')
    if m:
        return m
    m = bpy.data.materials.new('cor_brick')
    m['kind'] = 'vc'
    m['meters'] = 1.0
    m['double'] = False
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes['Principled BSDF']
    b = nt.nodes.new('ShaderNodeTexBrick')
    b.inputs['Color1'].default_value = (.055, .045, .04, 1)
    b.inputs['Color2'].default_value = (.035, .03, .028, 1)
    b.inputs['Mortar'].default_value = (.018, .017, .016, 1)
    b.inputs['Scale'].default_value = 9.0
    b.inputs['Mortar Size'].default_value = .015
    tc = nt.nodes.new('ShaderNodeTexCoord')
    nt.links.new(tc.outputs['Object'], b.inputs['Vector'])
    nt.links.new(b.outputs['Color'], p.inputs['Base Color'])
    bump = nt.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = .35
    nt.links.new(b.outputs['Fac'], bump.inputs['Height'])
    nt.links.new(bump.outputs['Normal'], p.inputs['Normal'])
    p.inputs['Roughness'].default_value = .65
    return m


def corridor_scene():
    """dark brick corridor (x ±.95, toward +Z behind her), a barred window high on the back wall: cold blue-teal
    backlight from above, soft mist. returns the created objects (remove after rendering)"""
    import bpy
    objs = []
    br = _brick_material()
    fl = mh.flat_material('cor_floor', (.02, .021, .022), rough=.35)
    for nm, c, sz in (('cor_wall_l', (-1.0, 1.6, 1.5), (.1, 3.4, 9)), ('cor_wall_r', (1.0, 1.6, 1.5), (.1, 3.4, 9)),
                      ('cor_back', (0, 1.6, 4.2), (2.1, 3.4, .1)), ('cor_ceil', (0, 3.3, 1.5), (2.1, .1, 9)),
                      ('cor_floor', (0, -.05, 1.5), (2.1, .1, 9))):
        o = bl.box(nm, fl if 'floor' in nm or 'ceil' in nm else br, c, sz)
        objs.append(o)
    # barred window high in the back wall: an opening with bars, a cold sky light outside
    for i in range(6):
        objs.append(bl.box(f'cor_bar{i}', fl, (-.3 + .12 * i, 2.75, 4.1), (.025, .7, .03)))
    win = bl.area((0, 2.8, 4.6), (.75, .7), (0, .9, -.6), color=(.42, .66, .80), power=420, name='cor_window')
    top = bl.area((0, 3.15, .4), (.6, 1.2), (0, 0, .2), color=(.40, .60, .75), power=18, name='cor_top')
    key = bl.area((.25, 3.15, -.9), (.7, .7), (0, 1.45, 0), color=(.45, .66, .78), power=55, name='cor_key')
    objs += [win, top, key]
    # mist
    mist = bl.box('cor_mist', fl, (0, 1.6, 1.5), (1.95, 3.3, 8.8))
    me = bpy.data.materials.new('cor_mist_vol')
    me.use_nodes = True
    nt = me.node_tree
    nt.nodes.remove(nt.nodes['Principled BSDF'])
    v = nt.nodes.new('ShaderNodeVolumePrincipled')
    v.inputs['Density'].default_value = .055
    v.inputs['Color'].default_value = (.55, .72, .78, 1)
    v.inputs['Anisotropy'].default_value = .45
    nt.links.new(v.outputs['Volume'], nt.nodes['Material Output'].inputs['Volume'])
    mist.data.materials.clear()
    mist.data.materials.append(me)
    objs.append(mist)
    return objs


def corridor_shot(arm, path, clip, frame, eye, look_at, res=(540, 760), lens=30, samples=96, torch=0.0):
    import bpy
    sc = bpy.context.scene
    if clip:
        A.play(arm, clip, frame)
    else:
        A.rest(arm)
    w = sc.world.node_tree.nodes['Background']
    old = tuple(w.inputs[0].default_value), w.inputs[1].default_value
    w.inputs[0].default_value = (.001, .0015, .002, 1)
    hidden = [o for o in sc.objects if (o.type == 'LIGHT' or o.name.startswith('occ_')) and not o.hide_render]
    for o in hidden:
        o.hide_render = True
    objs = corridor_scene()
    if torch:
        e = np.array(eye)
        objs.append(bl.spot(tuple(e + [.08, -.06, 0]), tuple(look_at), color=(.86, .92, 1.0), power=torch, angle=.7, blend=.6, radius=.01, name='cor_torch'))
    old_bounces = sc.cycles.volume_bounces
    sc.cycles.volume_bounces = 1
    try:
        bl.preview(path, eye, look_at, lens=lens, res=res, samples=samples if not bl.QUICK else 24)
    finally:
        for o in objs:
            bpy.data.objects.remove(o, do_unlink=True)
        for o in hidden:
            o.hide_render = False
        w.inputs[0].default_value, w.inputs[1].default_value = old[0], old[1]
        sc.cycles.volume_bounces = old_bounces
        A.rest(arm)


def restyle_previews(arm, tier):
    tag = '' if tier == 'hd' else '_light'
    outs = []
    for nm, clip, f, eye, lk, lens, torch in (
            ('full', 'watcher_stand', 100, (.15, 1.45, -3.4), (0, 1.15, 0), 30, 0),
            ('idle', 'watcher_idle', 80, (.5, 1.5, -2.2), (0, 1.35, 0), 32, 0),
            ('face_torch', 'watcher_face_close', 96, None, None, 34, 20),
            ('lunge_torch', 'watcher_lunge', 18, (0, 1.62, -1.75), (0, 1.5, -.4), 34, 30)):
        if eye is None:
            A.play(arm, clip, f)
            h = head_world(arm)
            eye, lk = tuple(h + [0, .03, -.45]), tuple(h + [0, .03, 0])
        p = os.path.join(PREV, f'v8_ghost_{nm}{tag}.png')
        corridor_shot(arm, p, clip, f, eye, lk, res=(540, 540) if 'torch' in nm else (540, 760), lens=lens, torch=torch)
        outs.append(p)
    print('[watcher] restyle previews', outs, flush=True)
    return outs


def head_cam(arm, dist=.45, up=.09):
    """game-like jumpscare framing: camera `dist` m in front (-Z) of the head bone, looking at it"""
    import bpy
    bpy.context.view_layer.update()
    hb = arm.matrix_world @ arm.pose.bones['head'].head
    g = np.array([hb.x, hb.z, -hb.y]) + np.array([0, up, 0])
    return tuple(g + np.array([0, .02, -dist])), tuple(g)


def lunge_check(arm, path, times=(.2, .3, .4, .6, .8, 1.0), dist=.45, lens=24, res=(260, 300), samples=10):
    from PIL import Image, ImageDraw
    ims = []
    for t in times:
        A.play(arm, 'watcher_lunge', round(t * A.FPS))
        eye, look_ = head_cam(arm, dist)
        p = os.path.join(bl.WORK, 'tmp_strip', f'lc_{t:.1f}.png')
        os.makedirs(os.path.dirname(p), exist_ok=True)
        mh.qa_render(p, eye, look_, lens=lens, res=res, samples=samples)
        im = Image.open(p).convert('RGB')
        ImageDraw.Draw(im).text((6, 6), f'lunge {t:.1f}s cam {dist} m', fill=(255, 40, 40))
        ims.append(im)
    out = Image.new('RGB', (res[0] * len(ims), res[1]))
    for i, im in enumerate(ims):
        out.paste(im, (i * res[0], 0))
    out.save(path)
    A.rest(arm)


SCARES = os.path.join(os.path.dirname(__file__), '..', '..', 'game', 'assets', 'scares')


def face_flash(arm, t=.42, path=None):
    """standalone 1024x1024 face close-up for the 2D face-flash scare: cold harsh key, black background,
    edges faded to black, eyes pushed toward overexposure"""
    import bpy
    from PIL import Image, ImageFilter
    path = path or os.path.join(SCARES, 'watcher_face.png')
    os.makedirs(os.path.dirname(path), exist_ok=True)
    sc = bpy.context.scene
    A.play(arm, 'watcher_lunge', round(t * A.FPS))
    eye, look_ = head_cam(arm, .58, up=.0)
    w = sc.world.node_tree.nodes['Background']
    old = tuple(w.inputs[0].default_value), w.inputs[1].default_value
    w.inputs[0].default_value = (.004, .005, .007, 1)
    hidden = [o for o in sc.objects if o.type == 'LIGHT' or o.name.startswith('occ_')]
    for o in hidden:
        o.hide_render = True
    c = np.array(look_)
    lights = [bl.spot(tuple(c + [.06, .22, -.62]), tuple(c), color=(.72, .84, 1.0), power=45, angle=.7, blend=.35, radius=.02, name='flash_key'),
              bl.point(tuple(c + [-.35, .05, -.3]), color=(.55, .65, .85), power=4, radius=.05, name='flash_fill'),
              bl.point(tuple(c + [0, .25, .35]), color=(.6, .7, .9), power=12, radius=.05, name='flash_rim')]
    tmp = os.path.join(bl.WORK, 'tmp_strip', 'face_flash_raw.png')
    bl.preview(tmp, eye, look_, lens=42, res=(1024, 1024), samples=96)
    for o in lights:
        bpy.data.objects.remove(o)
    for o in hidden:
        o.hide_render = False
    w.inputs[0].default_value, w.inputs[1].default_value = old[0], old[1]
    im = np.asarray(Image.open(tmp).convert('RGB'), np.float32) / 255
    lum = im.mean(-1, keepdims=True)
    im = np.clip(im * 1.25 + np.clip(lum - .45, 0, 1) ** 1.2 * 1.6, 0, 1)     # harsh, highlights blow out
    im = lum * .35 + im * .65                                                 # nearly monochrome, cold
    im *= np.array([.92, .97, 1.06])
    H = im.shape[0]
    yy, xx = np.mgrid[0:H, 0:H] / (H - 1) - .5
    r = np.sqrt(xx ** 2 + (yy * 1.1) ** 2)
    vig = np.clip(1 - mh.smoothstep(.26, .5, r), 0, 1)[..., None]
    im = np.clip(im * vig, 0, 1)
    Image.fromarray((im * 255 + .5).astype(np.uint8)).save(path)
    A.rest(arm)
    print('[watcher] face flash ->', path, flush=True)


def face_only(tier):
    """quick look at the face (debug): FACE=1"""
    import bpy
    bl.reset(threads=2)
    bpy.context.scene.render.fps = A.FPS
    mh.reset_cache()
    bl.world(color=(.028, .032, .042), strength=1.0)
    arm, body, hair, ctx = build(tier)
    A.attach(body, arm)
    A.attach(hair, arm)
    A.bake_clips(arm, ctx['rig'], ctx['sp'], ctx['bind'], clips(ctx), extra_bones=[('hair_l',), ('hair_r',)])
    lunge_check(arm, os.path.join(PREV, 'anim_watcher_lunge_headcam.png'))
    lunge_check(arm, os.path.join(PREV, 'anim_watcher_lunge_headcam_wide.png'), dist=1.1)
    if os.environ.get('FLASH') == '1':
        face_flash(arm)
    return
    for clip, f, eye, look_ in (('watcher_lunge', 30, (0, 1.55, -1.6), (0, 1.5, -.4)), ('watcher_lunge', 12, (1.2, 1.5, -2.0), (0, 1.4, -.2)),
                                ('watcher_idle', 95, (.4, 1.5, -2.2), (0, 1.3, 0)), ('watcher_walk', 30, (1.6, 1.5, -1.8), (0, 1.3, 0))):
        A.play(arm, clip, f)
        mh.qa_render(os.path.join(PREV, f'dbg_{clip}_{f}.png'), eye, look_, lens=35, res=(300, 400), samples=10)
    hair.hide_render = True
    mh.qa_render(os.path.join(PREV, 'dbg_watcher_face.png'), (.0, 1.72, -.7), (0, 1.66, 0), lens=45, res=(400, 400), samples=12)
    hair.hide_render = False
    A.play(arm, 'watcher_lunge', 24)
    mh.qa_render(os.path.join(PREV, 'dbg_watcher_lunge_face.png'), (0, 1.7, -1.45), (0, 1.62, -.5), lens=40, res=(400, 400), samples=12)


def run(tier):
    import bpy
    bl.reset(threads=2)
    bpy.context.scene.render.fps = A.FPS
    mh.reset_cache()
    bl.world(color=(.028, .032, .042), strength=1.0)
    arm, body, hair, ctx = build(tier)
    light_rig()
    A.attach(body, arm)
    A.attach(hair, arm)
    if os.environ.get('NOBAKE') != '1':
        A.bake_vc_two([body, hair], arm, angle=.5)
    if ctx.get('shine') is not None:
        A.attach(ctx['shine'], arm)
    cl = clips(ctx) + v8_clips(ctx)
    A.bake_clips(arm, ctx['rig'], ctx['sp'], ctx['bind'], cl, extra_bones=[('hair_l',), ('hair_r',)])
    if ctx.get('ik_err'):
        print('[watcher] walk leg IK max miss (dm):', round(max(ctx['ik_err']), 3), flush=True)
    for k in ('ik_err_chase',):
        if ctx.get(k):
            print(f'[watcher] {k} max (dm):', round(max(ctx[k]), 3), flush=True)
    if os.environ.get('NOPREV') != '1' and (tier == 'hd' or os.environ.get('PREV_LIGHT') == '1'):
        if os.environ.get('V8ONLY') != '1':
            previews(arm, tier)
        if os.environ.get('RESTYLE_ONLY') != '1':
            v8_previews(arm, tier)
        restyle_previews(arm, tier)
        if os.environ.get('V8ONLY') == '1' and tier == 'hd':
            # the essentials of the legacy previews: inspection face, lunge face, and the 2D scare face flash
            import bpy
            face_flash(arm)
            A.play(arm, 'watcher_lunge', 24)
            mh.qa_render(os.path.join(PREV, 'anim_watcher_lunge_face.png'), (0, 1.7, -1.45), (0, 1.62, -.5), lens=40, res=(540, 540), samples=24)
            A.rest(arm)
            mh.qa_render(os.path.join(PREV, 'anim_watcher_face.png'), (.0, 1.55, -.75), (0, 1.55, 0), lens=45, res=(540, 540), samples=24)
    if os.environ.get('NOEXPORT') == '1':
        return
    p = A.export('watcher', tier, [arm], extra_manifest=dict(speeds=V8_SPEED, ceiling='node origin = ceiling plane (body hangs below)',
                                                             wall='node origin = floor at the wall foot; wall plane = node z=0, room toward -Z'))
    print('[watcher] stats', tier, A.glb_stats(p), flush=True)


if __name__ == '__main__':
    for t in TIERS:
        face_only(t) if os.environ.get('FACE') == '1' else run(t)
