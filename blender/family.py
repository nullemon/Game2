"""v8 family characters (STORY_V8.md): COUSIN (16 m), SISTER (~15 f), AUNT ALKA (~50 f), COUSIN 2 (~21 m), and a
STANDING MOM (the car's Mum: same human, saree and hair, see mh.build_woman). Maharashtra, May 2016, casual clothes.

Our own code on MakeHuman CC0 DATA (blender/mh.py). Builders return an mh.Person in the A-pose rest; the scene scripts
pose it (bind = relaxed standing), skin it and add clips (blender/family_anim.py).
  boys : male_casualsuit06 (t-shirt + jeans) refitted and recoloured: t-shirt with our own print, jeans -> track pants
         (navy, two white side stripes) or knee shorts (cut + hemmed, khaki)
  girl : kurti = our own A-line tube (side slits) from under the bust to the knee + the yoke and 3/4 sleeves painted on
         the skin (as Mum's choli); churidar leggings painted on the legs; braid01 hair
  women: mh.build_woman-style saree (petticoat skirt + pallu) with their own palette / human / grey streaks
Props for clips (extra bones, scale-keyed like Dad's phone): `bag` (duffel bag hanging from the right hand) and
`ladle` (steel ladle in the right fist)."""
import os, math
import numpy as np
import mh
from mh import (Human, Rig, Person, fit, body_asset, sub_asset, tex_material, flat_material, load_img, save_img, s2l, l2s,
                blur, raster, dilate, smoothstep, noise2, recolor, tone_skin, body_posmap, lips_mask, bindi_mask, nrm, rotm,
                card_texture, hair_texture, eye_texture, decimate_asset, gen_asset, onehot, ellipsoid, ring_mesh, RACE_IN, TIERS,
                asset, arm_weight, arm_t, frame)

SUIT = 'data/clothes/male_casualsuit06/male_casualsuit06'


# ================================================================== humans

def cousin_human():
    """16, male, the joker: lanky, round cheerful face, big grin mouth"""
    return Human(gender=1, age_years=16, muscle=.40, weight=.40, height=.62, proportions=.6, race=RACE_IN,
                 details={'nose/nose-flaring-incr': .35, 'nose/nose-width1-incr': .2, 'nose/nose-point-down': .1,
                          'mouth/mouth-scale-horiz-incr': .25, 'mouth/mouth-lowerlip-volume-incr': .3, 'mouth/mouth-angles-up': .35,
                          'cheek/l-cheek-volume-incr': .2, 'cheek/r-cheek-volume-incr': .2, 'head/head-round': .3,
                          'eyebrows/eyebrows-angle-up': .25,
                          'ears/l-ear-flap-incr': .3, 'ears/r-ear-flap-incr': .3})


def cousin2_human():
    """21, male, Alka's son, relaxed: taller, a little heavier, long face"""
    return Human(gender=1, age_years=21, muscle=.5, weight=.52, height=.58, proportions=.6, race=RACE_IN,
                 details={'nose/nose-flaring-incr': .3, 'nose/nose-hump-incr': .2, 'nose/nose-width1-incr': .15,
                          'mouth/mouth-lowerlip-volume-incr': .25, 'mouth/mouth-upperlip-volume-incr': .1,
                          'eyebrows/eyebrows-trans-down': .25, 'eyes/l-eye-height2-decr': .2, 'eyes/r-eye-height2-decr': .2,
                          'head/head-oval': .4, 'chin/chin-prominent-incr': .2, 'chin/chin-width-incr': .15,
                          'cheek/l-cheek-bones-incr': .2, 'cheek/r-cheek-bones-incr': .2})


def sister_human():
    """~15, female, sensible: slim, oval face"""
    return Human(gender=0, age_years=15, muscle=.38, weight=.40, height=.64, proportions=.6, race=RACE_IN, cup=.32, firmness=.6,
                 details={'nose/nose-flaring-incr': .2, 'nose/nose-point-down': .1, 'nose/nose-width1-decr': .1,
                          'mouth/mouth-lowerlip-volume-incr': .25, 'mouth/mouth-upperlip-volume-incr': .1,
                          'head/head-oval': .45, 'chin/chin-prominent-decr': .1, 'eyes/l-eye-scale-incr': .15,
                          'eyes/r-eye-scale-incr': .15, 'eyebrows/eyebrows-angle-down': .1})


def aunt_human():
    """~50, female, warm: short, plump, round soft face"""
    return Human(gender=0, age_years=50, muscle=.40, weight=.88, height=.34, race=RACE_IN, cup=.55, firmness=.78,
                 details={'nose/nose-flaring-incr': .4, 'nose/nose-width1-incr': .25, 'nose/nose-point-down': .2,
                          'mouth/mouth-lowerlip-volume-incr': .3, 'mouth/mouth-upperlip-volume-incr': .15, 'mouth/mouth-angles-up': .2,
                          'cheek/l-cheek-volume-incr': .4, 'cheek/r-cheek-volume-incr': .4, 'head/head-round': .45,
                          'head/head-fat-incr': .3, 'neck/neck-double-incr': .35, 'chin/chin-prominent-decr': .25,
                          'eyes/l-eye-bag-incr': .3, 'eyes/r-eye-bag-incr': .3, 'head/head-age-incr': .25,
                          'stomach/stomach-pregnant-incr': .45})


# ================================================================== textures

def male_skin_texture(h, size, tone, name, stubble=0.0, moustache=0.0, src='data/skins/young_asian_male/young_lightskinned_male_diffuse3.png',
                      under=None):
    """under=(rig, srgb): paint the torso under the t-shirt (neckline .. below the waistband, arms excluded) in a dark
    shirt-lining colour, so a gap in the (decimated) tee never shows torso skin -- e.g. inside the raised sleeve at
    the armpit (checks/character_audit.py)"""
    pm = body_posmap(h, size)
    P, M = pm
    lin = tone_skin(src, tone, size, pm)
    lips = lips_mask(P)
    lum = (lin * [.2126, .7152, .0722]).sum(-1, keepdims=True)
    lin = lin * (1 - lips[..., None] * .65) + lum * np.array([1.12, .84, .8]) * .95 * lips[..., None] * .65
    n = noise2((size, size), size / 6, seed=3, octaves=2)
    if stubble:
        st = mh.stubble_mask(P) * (1 - lips)
        lin *= 1 - (stubble * st * (.55 + .45 * n))[..., None]
    if moustache:
        mm = mh.moustache_mask(P)
        lin *= 1 - (moustache * mm * (.6 + .4 * n))[..., None]
    if under is not None:
        rig, col = under
        Ph, Mh_ = raster([h.base['faces'][i] for i in h.body_faces], [h.base['fuv'][i] for i in h.body_faces], h.base['vt'], h.co, size)
        Ph = dilate(Ph, Mh_, 6)
        y, z = Ph[..., 1], Ph[..., 2]
        fr = smoothstep(rig.head['spine_03'][2] - .3, rig.head['spine_03'][2] + .5, z)
        top = rig.head['neck_01'][1] - (1.4 * fr + .9 * (1 - fr))        # well inside the tee's round neck
        bot = rig.head['pelvis'][1] - .3                                   # under the waistband
        m = smoothstep(top + .05, top - .05, y) * smoothstep(bot - .05, bot + .05, y)
        m = m * (1 - mh.arm_texel_mask(h, rig, size, .75, .95))    # whole armpit band (arm weight < .75) included
        c = s2l(np.array(col, np.float32)) * .45 * (.9 + .2 * n)[..., None]
        lin = lin * (1 - m[..., None]) + c * m[..., None]
    return save_img(l2s(lin), name)


def _inpaint_logo(lin, region, src_srgb):
    """remove the MakeHuman print: saturated pixels inside `region` take a blurred clean neighbourhood"""
    sat = src_srgb.max(-1) - src_srgb.min(-1)
    logo = blur(((sat > .10) & region).astype(np.float32), 2) > .05
    clean = lin.copy()
    ok = (~logo) & region
    acc = blur(clean * ok[..., None], 12)
    cnt = blur(ok.astype(np.float32), 12)[..., None]
    fill = acc / np.maximum(cnt, 1e-3)
    clean[logo] = fill[logo]
    return clean


def suit_texture(clo, rig, size, name, tee, tee_print=None, pants='track', pants_col=(.07, .08, .14), stripe=(.80, .80, .78),
                 cut=None, seed=11):
    """t-shirt + bottoms texture for the (refitted) male_casualsuit06. P/N: rest positions/normals rastered in UV."""
    src = load_img(asset(SUIT + '_diffuse.png'), size)[..., :3]
    lin = s2l(src)
    P, Mk = raster(clo.faces, clo.fuv, clo.vt, clo.v, size)
    P = dilate(P, Mk, 10)
    vn = mh.vertex_normals(clo.v, clo.faces)
    N, _ = raster(clo.faces, clo.fuv, clo.vt, vn, size)
    N = dilate(N, Mk, 10)
    vv = 1 - (np.arange(size) + .5)[:, None] / size * np.ones((1, size))
    shirt = vv > .575
    lin = _inpaint_logo(lin, shirt, src)
    n = noise2((size, size), size / 4, seed=seed, octaves=2)
    out_t = recolor(lin, tee, amount=.9, hp=18) * (.95 + .1 * n)[..., None]
    if tee_print is not None:
        m, col = tee_print(P, N, rig)
        out_t = out_t * (1 - m[..., None]) + s2l(np.array(col, np.float32)) * (.9 + .15 * n)[..., None] * m[..., None]
    # neck rib + sleeve hems a shade darker
    out_t = np.where((shirt & (P[..., 1] > rig.head['neck_01'][1] - .55) & (np.abs(P[..., 0]) < .9))[..., None], out_t * .85, out_t)
    if pants == 'shorts':
        out_p = recolor(lin, pants_col, amount=.75, hp=10)
    else:
        out_p = recolor(lin, pants_col, amount=.35, hp=8) * (.96 + .08 * n)[..., None]
    trs = ~shirt
    top = P[..., 1][trs & Mk].max() if (trs & Mk).any() else 1.0
    band = trs & (P[..., 1] > top - .38)
    out_p = np.where(band[..., None], out_p * .75, out_p)
    if pants == 'track':
        # two white stripes down the outer side seam of each leg (below the waistband)
        side = (N[..., 0] * np.sign(P[..., 0])) > .86
        leg = trs & (np.abs(P[..., 0]) > .35) & ~band
        st = leg & side
        st = blur(st.astype(np.float32), 1) > .5
        gap = leg & ((N[..., 0] * np.sign(P[..., 0])) > .975)
        sm = st & ~gap
        out_p = np.where(sm[..., None], s2l(np.array(stripe, np.float32)) * (.9 + .15 * n)[..., None], out_p)
    if cut is not None:
        # shorts: folded hem band above the cut
        for s, sx in (('l', 1), ('r', -1)):
            S, E = rig.head['thigh_' + s], rig.head['calf_' + s]
            d = E - S
            t = (P - S) @ d / d.dot(d)
            onleg = trs & ((P[..., 0] > .2) if sx > 0 else (P[..., 0] < -.2))
            out_p = np.where((onleg & (t > cut - .07))[..., None], out_p * .8, out_p)
            out_p = np.where((onleg & (np.abs(t - (cut - .07)) < .006))[..., None], out_p * .6, out_p)
    out = np.where(shirt[..., None], out_t, out_p)
    return save_img(l2s(out), name)


def print_circle_text(P, N, rig):
    """COUSIN's tee: a big white ring with a lightning bolt and two text bars on the chest (front)"""
    x, y, z = P[..., 0], P[..., 1], P[..., 2]
    front = N[..., 2] > .2
    cy = rig.head['spine_03'][1] + .2
    r = np.hypot(x, (y - cy))
    ring = (np.abs(r - .95) < .11) & front
    # bolt: a zig-zag polygon
    bx = x + .25 * (y - cy)
    bolt = (np.abs(bx - .25 * np.sign(y - cy) * .9 * (np.abs(y - cy) > .1)) < .16) & (np.abs(y - cy) < .75) & front
    bars = front & (np.abs(x) < 1.05) & ((np.abs(y - (cy - 1.45)) < .09) | (np.abs(y - (cy - 1.70)) < .06)) & (np.abs(x) < .9)
    return (ring | bolt | bars).astype(np.float32) * .95, (.86, .84, .78)


def print_stripes(P, N, rig):
    """COUSIN 2's tee: wide horizontal navy stripes (front and back), a chest pocket"""
    y = P[..., 1]
    y3 = rig.head['spine_03'][1]
    st = ((np.floor((y - y3) / .42) % 2) == 0) & (y < y3 + 1.6)
    pocket = (N[..., 2] > .3) & (P[..., 0] > .55) & (P[..., 0] < 1.45) & (y > y3 + .3) & (y < y3 + 1.3)
    m = st.astype(np.float32) * .85
    m = np.where(pocket, .3, m)
    return m, (.09, .12, .22)


def kurti_texture(size, name, base=(.30, .55, .60), motif=(.92, .90, .82), border=(.55, .12, .16), seed=17):
    """block-printed cotton: base colour with small white buti motifs on a staggered grid; contrast border at the hem
    (v=0). u wraps around the body (6 repeats), v 0 hem .. 1 top."""
    H = W = size
    v = 1 - (np.arange(H) + .5)[:, None] / H * np.ones((1, W))
    u = (np.arange(W) + .5)[None, :] / W * np.ones((H, 1))
    n = noise2((H, W), size / 3, seed=seed, octaves=1)
    out = s2l(np.array(base, np.float32)) * (.9 + .2 * n)[..., None]
    out *= (1 + .04 * np.sin(u * W * 1.1))[..., None]
    gv = v * 22
    stag = (np.floor(gv) % 2) * .5
    gu = (u * 24 + stag) % 1
    gvv = gv % 1
    d = np.hypot(gu - .5, (gvv - .5) * 1.1)
    petal = smoothstep(.20, .15, d) * (.5 + .5 * np.cos(np.arctan2(gvv - .5, gu - .5) * 5)) + smoothstep(.07, .04, d)
    petal = np.clip(petal, 0, 1)
    out = out * (1 - petal[..., None] * .85) + s2l(np.array(motif, np.float32)) * petal[..., None] * .85
    b = smoothstep(.085, .075, v)
    out = out * (1 - b[..., None]) + s2l(np.array(border, np.float32)) * (.9 + .2 * n)[..., None] * b[..., None]
    zz = smoothstep(.006, .002, np.abs(v - .068)) + smoothstep(.006, .002, np.abs(v - .018))
    out = out * (1 - zz[..., None] * .7) + s2l(np.array(motif, np.float32)) * zz[..., None] * .7
    return save_img(l2s(out), name)


def girl_skin_texture(h, rig, size, tone, name, y_top, kurti=(.30, .55, .60), legging=(.80, .77, .70), sleeve_t=1.45):
    """skin + the kurti yoke/3-4 sleeves (above the tube top) + leggings, painted in the body UV layout"""
    pm = body_posmap(h, size)
    P, M = pm
    lin = tone_skin('data/skins/young_asian_female/young_lightskinned_female_diffuse3.png', tone, size, pm)
    lips = lips_mask(P)
    lum = (lin * [.2126, .7152, .0722]).sum(-1, keepdims=True)
    lin = lin * (1 - lips[..., None] * .7) + lum * np.array([1.2, .78, .76]) * .85 * lips[..., None] * .7
    x, y, z = np.abs(P[..., 0]), P[..., 1], P[..., 2]
    kj = smoothstep(.07, .02, np.abs(y - 7.24 + .25 * (x - .3) ** 2)) * smoothstep(.12, .2, x) * smoothstep(.5, .42, x) * (z > 1.0)
    lin *= 1 - (.45 * kj)[..., None]
    Ph, Mh = raster([h.base['faces'][i] for i in h.body_faces], [h.base['fuv'][i] for i in h.body_faces], h.base['vt'], h.co, size)
    Ph = dilate(Ph, Mh, 6)
    px, py, pz = Ph[..., 0], Ph[..., 1], Ph[..., 2]
    yn = rig.head['neck_01'][1]
    fr = smoothstep(rig.head['spine_03'][2] - .3, rig.head['spine_03'][2] + .5, pz)
    neck = (yn - 1.0 + .8 * px ** 2) * fr + (yn - .45 + .5 * px ** 2) * (1 - fr)
    top = smoothstep(y_top - .5, y_top - .3, py) * smoothstep(neck + .03, neck - .03, py)
    for s in ('l', 'r'):
        t = arm_t(rig, Ph, s)
        side = (px > 1.1) if s == 'l' else (px < -1.1)
        sl = smoothstep(sleeve_t + .02, sleeve_t - .02, t) * smoothstep(-.6, -.2, t)
        top = np.where(side & (t > -.2), sl, top)
    n = noise2((size, size), size / 3, seed=21, octaves=1)
    kc = s2l(np.array(kurti, np.float32)) * (.9 + .2 * n)[..., None]
    # tiny motif dots on the yoke too
    dots = smoothstep(.05, .02, np.hypot((px * 4) % 1 - .5, (py * 4) % 1 - .5) * .25)
    kc = kc * (1 - dots[..., None] * .6) + s2l(np.array((.92, .9, .82), np.float32)) * dots[..., None] * .6
    edge = smoothstep(.4, .05, np.abs(top - .5) * 8) * (top > .02)
    kc = kc * (1 - edge[..., None] * .35)
    lin = lin * (1 - top[..., None]) + kc * top[..., None]
    # under the kurti tube top: the waist band down to below the dropped (hidden) faces is painted as kurti lining, so no
    # midriff skin shows when looking down into the tube (found by blender/checks/character_audit.py)
    under = smoothstep(y_top - 1.15, y_top - .95, py) * smoothstep(y_top - .2, y_top - .4, py)
    under = under * (1 - mh.arm_texel_mask(h, rig, size))
    lin = lin * (1 - under[..., None]) + kc * .7 * under[..., None]
    # churidar leggings: hip to the ankle, bunched (darker rings) at the shin
    ank = rig.head['foot_l'][1] + .35
    hip = rig.head['pelvis'][1] + .2
    lg = smoothstep(ank - .05, ank + .05, py) * smoothstep(hip + .1, hip - .1, py)
    # not on the arms/hands: in the A-pose rest the hands hang at thigh height and used to get striped legging
    # paint on the fingers (found by blender/checks/character_audit.py)
    aw = np.maximum(arm_weight(rig, rig.W, 'l'), arm_weight(rig, rig.W, 'r'))
    fids = h.body_faces
    A_, _ = raster([h.base['faces'][i] for i in fids], [h.base['fuv'][i] for i in fids], h.base['vt'],
                   np.stack([aw, np.zeros_like(aw), np.zeros_like(aw)], 1), size)
    lg = lg * smoothstep(.45, .2, blur(A_[..., 0], 2))
    lc = s2l(np.array(legging, np.float32)) * (.9 + .15 * n)[..., None]
    ring = (np.sin((py - ank) * 26) * .5 + .5) * smoothstep(ank + 2.2, ank + .2, py)
    lc = lc * (1 - .25 * ring[..., None])
    lin = lin * (1 - lg[..., None]) + lc * lg[..., None]
    return save_img(l2s(lin), name)


SAREE_ALKA = dict(body=(.60, .40, .09), border=(.05, .20, .09), zari=(.72, .55, .24), blouse=(.06, .22, .11))


def saree_texture_pal(size, pal, name, seed=5, checks=True):
    """cotton saree (mh.saree_texture layout): field + small checks, border with zari lines"""
    H = W = size
    v = 1 - (np.arange(H) + .5)[:, None] / H * np.ones((1, W))
    u = (np.arange(W) + .5)[None, :] / W * np.ones((H, 1))
    body, border, zari = (s2l(np.array(pal[k], np.float32)) for k in ('body', 'border', 'zari'))
    out = np.ones((H, W, 3), np.float32) * body
    n = noise2((H, W), size / 2, seed=seed, octaves=1)
    out *= (.88 + .22 * n)[..., None]
    out *= (1 + .05 * np.sin(u * W * 1.2))[..., None]
    if checks:
        cu = smoothstep(.04, .0, np.abs(((u * 40) % 1) - .5) - .44)
        cv = smoothstep(.04, .0, np.abs(((v * 80) % 1) - .5) - .44)
        out *= (1 - .18 * np.clip(cu + cv, 0, 1))[..., None]
    skirt = v < .5
    d = np.where(skirt, v, np.minimum(v - .5, 1 - v))
    m = smoothstep(.075, .067, d)
    out = out * (1 - m[..., None]) + border * m[..., None] * (.9 + .2 * n)[..., None]
    z = (smoothstep(.006, .002, np.abs(d - .055)) + smoothstep(.004, .0015, np.abs(d - .02))) * m
    out = out * (1 - z[..., None] * .8) + zari * z[..., None] * .8
    return save_img(l2s(out), name)


def woman_skin_texture_pal(h, rig, size, tone, pal, name, src, bindi=True, kajal=.5):
    pm = body_posmap(h, size)
    P, M = pm
    lin = tone_skin(src, tone, size, pm)
    lips = lips_mask(P)
    lum = (lin * [.2126, .7152, .0722]).sum(-1, keepdims=True)
    lin = lin * (1 - lips[..., None] * .8) + lum * np.array([1.2, .74, .72]) * .78 * lips[..., None] * .8
    if bindi:
        b = bindi_mask(P)
        lin = lin * (1 - b[..., None]) + s2l(np.array([.55, .03, .04]))[None, None] * b[..., None]
    x, y, z = np.abs(P[..., 0]), P[..., 1], P[..., 2]
    kj = smoothstep(.07, .02, np.abs(y - 7.24 + .25 * (x - .3) ** 2)) * smoothstep(.12, .2, x) * smoothstep(.5, .42, x) * (z > 1.0)
    lin *= 1 - (kajal * kj)[..., None]
    Ph, Mh = raster([h.base['faces'][i] for i in h.body_faces], [h.base['fuv'][i] for i in h.body_faces], h.base['vt'], h.co, size)
    Ph = dilate(Ph, Mh, 6)
    bm = mh.blouse_mask(h, rig, Ph)
    n = noise2((size, size), size / 3, seed=21, octaves=1)
    bc = s2l(np.array(pal['blouse'], np.float32)) * (.88 + .24 * n)[..., None]
    um = mh.blouse_under_mask(h, rig, Ph)                  # no midriff skin inside the waistband (audit)
    lin = lin * (1 - um[..., None]) + bc * .7 * um[..., None]
    edge = smoothstep(.35, .05, np.abs(bm - .5) * 8) * (bm > .02)
    bc = bc * (1 - edge[..., None] * .6) + s2l(np.array(pal['zari'], np.float32)) * edge[..., None] * .6
    lin = lin * (1 - bm[..., None]) + bc * bm[..., None]
    return save_img(l2s(lin), name)


# ================================================================== geometry helpers

def leg_t(rig, v, s):
    S, E = rig.head['thigh_' + s], rig.head['calf_' + s]
    d = E - S
    return (v - S) @ d / d.dot(d)


def leg_weight(rig, W, s):
    return W[:, [rig.bi[b + '_' + s] for b in ('thigh', 'calf', 'foot', 'ball')]].sum(1)


def build_tube(h, rig, y_top, y_bot, nseg=48, nring=20, flare=(.06, .30), pleat=0.0, push=.10, slit_y=None, uv_rep=6):
    """kurti tube (rest space): convex-hull loft of the torso/legs (arms excluded) from y_top down to y_bot, A-line flare,
    side slits below slit_y. -> Asset with W (nearest body weights) + per-vertex ring index"""
    ids = h.group_verts('body')
    bv, bW = h.co[ids], rig.W[ids]
    noarm = (arm_weight(rig, bW, 'l') < .2) & (arm_weight(rig, bW, 'r') < .2)
    bv, bW = bv[noarm], bW[noarm]
    A = np.linspace(-math.pi, math.pi, nseg + 1)[:-1]
    vs = []
    for j in range(nring + 1):
        t = j / nring
        y = y_top + (y_bot - y_top) * t
        sl = bv[np.abs(bv[:, 1] - y) < .2]
        hull = mh._hull2(sl[:, [0, 2]])
        c = hull.mean(0)
        P2 = hull
        dense = []
        for i in range(len(P2)):
            for s in np.linspace(0, 1, 8, endpoint=False):
                dense.append(P2[i] + (P2[(i + 1) % len(P2)] - P2[i]) * s)
        dense = np.array(dense)
        da = np.arctan2(dense[:, 1] - c[1], dense[:, 0] - c[0])
        dr = np.linalg.norm(dense - c, axis=1)
        oo = np.argsort(da)
        rad = np.interp(A, da[oo], dr[oo], period=2 * math.pi)
        rad = rad + push + flare[0] + flare[1] * t ** 1.4
        if pleat:
            rad = rad + pleat * t * np.sin(A * 18)
        for i, a in enumerate(A):
            vs.append([c[0] + math.cos(a) * rad[i], y, c[1] + math.sin(a) * rad[i]])
    vs = np.array(vs)
    fs, uvs, fuv = [], [], []
    side = np.abs(np.cos(A))           # 1 at the sides (x axis)
    for j in range(nring):
        yj = y_top + (y_bot - y_top) * (j + .5) / nring
        for i in range(nseg):
            if slit_y is not None and yj < slit_y and side[i] > .985 and abs(np.cos(A[(i + 1) % nseg])) > .9:
                continue
            a, b = j * nseg + i, j * nseg + (i + 1) % nseg
            fs.append([a, a + nseg, b + nseg, b])
            idx = []
            for (jj, ii) in ((j, i), (j + 1, i), (j + 1, i + 1), (j, i + 1)):
                uvs.append((ii / nseg * uv_rep, 1 - jj / nring))
                idx.append(len(uvs) - 1)
            fuv.append(idx)
    W = mh.nearest_weights(rig, bv, bW, vs)
    a = mh.Asset(vs, fs, fuv, np.array(uvs), np.zeros((len(vs), 3), np.int64), np.zeros((len(vs), 3)), name='kurti')
    a.W = W
    a.canon = vs.copy()
    return a


def smooth_ring_weights(a, nseg, ramp=.45, start=0.0):
    """blend each ring's weights toward the ring average (cloth hangs between the legs instead of tearing)"""
    nr = len(a.v) // nseg
    W = a.W.reshape(nr, nseg, -1)
    avg = W.mean(1, keepdims=True)
    tt = np.clip((np.arange(nr) / (nr - 1) - start) / max(1e-3, 1 - start), 0, 1)[:, None, None]
    a.W = (W * (1 - ramp * tt) + avg * ramp * tt).reshape(-1, W.shape[-1]).astype(np.float32)


def add_face_kit(P, tier, tag, brows='eyebrow011', lashes='eyelashes03', brow_col=(.05, .04, .035), eye_iris=(.16, .095, .06)):
    h = P.h
    T = TIERS[tier]
    eyes = fit(f'data/eyes/{T["eyes"]}/{T["eyes"]}.mhclo', h)
    P.add('eyes', eyes, tex_material(f'{tag}_eyes_{tier}', eye_texture(T['eye'], eye_iris), alpha=True, rough=.2, spec=.5))
    b = fit(f'data/eyebrows/{brows}/{brows}.mhclo', h)
    P.add('brows', b, tex_material(f'{tag}_brows_{tier}', card_texture(f'data/eyebrows/{brows}/{brows}.png', T['card'], brow_col, f'{tag}_brows_{T["card"]}'),
                                  alpha=True, double=True))
    l = fit(f'data/eyelashes/{lashes}/{lashes}.mhclo', h)
    P.add('lashes', l, tex_material(f'{tag}_lashes_{tier}', card_texture(f'data/eyelashes/{lashes}/{lashes}.png', T['card'], (.03, .025, .02), f'{tag}_lashes_{T["card"]}'),
                                   alpha=True, double=True))


def studs(h, sizes=((.045, 0),), nose=False):
    """earring studs/jhumkas at both lobes (+ nose stud) in the human's rest space -> (v, f)"""
    bcan = h.base['v']
    jv, jf = [], []
    for sx in (1, -1):
        ear = (bcan[:, 0] * sx > .6) & (bcan[:, 1] > 6.5) & (bcan[:, 1] < 7.4) & (np.abs(bcan[:, 2]) < .5)
        idx = np.nonzero(ear)[0]
        lobe = idx[np.argmin(bcan[idx, 1])]
        p = h.co[lobe] + np.array([sx * .03, -.02, 0])
        for r, dy in sizes:
            ev, ef, _ = ellipsoid(p + [0, dy, 0], r, r * (1.2 if r > .06 else 1), r, 8, 6)
            jf += [[x + len(jv) for x in f] for f in ef]
            jv += list(ev)
    if nose:
        i = np.argmin(np.linalg.norm(bcan - [.15, 6.92, 1.47], axis=1))
        ev, ef, _ = ellipsoid(h.co[i] + [.015, 0, .01], .025, .025, .025, 6, 4)
        jf += [[x + len(jv) for x in f] for f in ef]
        jv += list(ev)
    return np.array(jv), jf


# ================================================================== builders

def build_boy(tier, tag, human, tone, tee, tee_print, pants, pants_col, hair_rel, hair_col=(.035, .03, .026),
              stubble=0.0, moustache=0.0, brows='eyebrow012', shorts_cut=.92, moustache_shell=True):
    T = TIERS[tier]
    h = human
    rig = Rig(h)
    P = Person(h, rig)
    P.tier = tier
    clo = fit(SUIT + '.mhclo', h)
    clo.W = rig.asset_weights(clo)
    dele = set(clo.mhclo['delete'])
    cut = None
    if pants == 'shorts':
        cut = shorts_cut
        cut_f = np.zeros(len(clo.faces), bool)
        for s in ('l', 'r'):
            lw = leg_weight(rig, clo.W, s)
            t = leg_t(rig, clo.v, s)
            bad = (lw > .5) & (t > cut)
            # a face goes only when ALL its corners are below the cut: with .any() one long inner-thigh triangle that
            # crossed the cut line left a notch in the hem with thigh skin showing (checks/character_audit.py)
            cut_f |= np.array([bad[f].all() for f in clo.faces])
            S, E = rig.head['thigh_' + s], rig.head['calf_' + s]
            ax = nrm(E - S)
            fl = np.clip((t - (cut - .35)) / .35, 0, 1) * (lw > .5)
            rel = clo.v - S
            radial = rel - np.outer(rel @ ax, ax)
            rl = np.linalg.norm(radial, axis=1, keepdims=True) + 1e-6
            clo.v = clo.v + radial / rl * (fl * .14)[:, None]      # flared hem clears the thigh when sitting
        clo = sub_asset(clo, ~cut_f)
        for s in ('l', 'r'):
            lw = leg_weight(rig, rig.W, s)
            t = leg_t(rig, h.co, s)
            # thigh skin kept only ~3.5 cm up inside the hem (was .16: it z-fought through the hem when seated)
            dele -= set(np.nonzero((lw > .5) & (t > cut - .08))[0].tolist())
    sk = male_skin_texture(h, T['skin'], tone, f'{tag}_skin_{T["skin"]}', stubble=stubble, moustache=moustache, under=(rig, tee))
    skin = tex_material(f'{tag}_skin_{tier}', sk, rough=.55)
    if T['body'] == 'base':
        fids = [i for i in h.body_faces if not any(v in dele for v in h.base['faces'][i])]
        body = body_asset(h, fids)
        body = sub_asset(body, np.arange(len(body.faces)))
        body.W = rig.W[body.vmap]
    else:
        body = fit('data/proxymeshes/male1591/male1591.proxy', h)
        dmask = np.zeros(len(h.co), bool)
        dmask[list(dele)] = True
        # as aggressive as the HD rule (a base face goes if ANY corner is under the garment): a proxy vertex goes if
        # any of its base refs does. With .all() skin stayed under the tee and showed through the decimated sleeve
        # at the armpit when the arm is raised (bed_relax; checks/character_audit.py)
        vdel = dmask[body.refs].any(1)
        body = sub_asset(body, np.array([not vdel[f].all() for f in body.faces]))
    P.add('body', body, skin)
    ctex = suit_texture(clo, rig, T['clo'], f'{tag}_clothes_{T["clo"]}', tee, tee_print, pants, pants_col, cut=cut)
    nmap = asset(SUIT + '_normal.png') if tier == 'hd' else None
    if T['dec']:
        clo = decimate_asset(clo, T['dec'] * 1.15, 'clo_dec')
    P.add('clothes', clo, tex_material(f'{tag}_clothes_{tier}', ctex, normal=nmap, rough=.85, double=True, spec=.15))
    hair = fit(f'data/hair/{hair_rel}/{hair_rel}.mhclo', h)
    if T['dec']:
        hair.W = rig.asset_weights(hair)
        hair = decimate_asset(hair, .6, 'hair_dec')
    hsrc = f'data/hair/{hair_rel}/{hair_rel}_diffuse.png'
    htex = hair_texture(hair, hsrc, T['hair'], hair_col, f'{tag}_hair_{T["hair"]}')
    P.add('hair', hair, tex_material(f'{tag}_hair_{tier}', htex, alpha=True, double=True, rough=.5))
    add_face_kit(P, tier, tag, brows=brows, lashes='eyelashes02', brow_col=(.045, .038, .032))
    if moustache and moustache_shell:
        src = body
        mv = mh.moustache_mask(src.canon)
        fm = np.array([mv[f].max() > .02 for f in src.faces])
        ms = sub_asset(src, fm, 'moustache')
        vn = mh.vertex_normals(ms.v, ms.faces)
        mm = mh.moustache_mask(ms.canon)
        ms.v = ms.v + vn * (.004 + .008 * np.clip(mm * 1.4, 0, 1))[:, None]
        mt = mh.moustache_texture(h, min(T['skin'], 1024), seed=9)
        P.add('moustache', ms, tex_material(f'{tag}_moustache_{tier}', mt, alpha=True, double=True, rough=.6))
    return P


def build_cousin(tier):
    return build_boy(tier, 'cousin', cousin_human(), tone=(.55, .385, .275), tee=(.62, .09, .07), tee_print=print_circle_text,
                     pants='track', pants_col=(.055, .065, .13), hair_rel='short02', hair_col=(.03, .026, .023), brows='eyebrow012')


def build_cousin2(tier):
    return build_boy(tier, 'cousin2', cousin2_human(), tone=(.52, .36, .255), tee=(.62, .64, .60), tee_print=print_stripes,
                     pants='shorts', pants_col=(.36, .31, .22), hair_rel='short04', hair_col=(.032, .027, .024),
                     stubble=.4, moustache=.45, brows='eyebrow012', moustache_shell=False)


SIS = dict(kurti=(.25, .50, .58), motif=(.92, .90, .82), border=(.55, .12, .18), legging=(.80, .77, .70))


def pull_back_fringe(P, lift=.22, clear=.05):
    """the braid01 side-swept fringe hangs over the right eye: squash every hair vertex in front of the face that hangs
    below the hairline up into a band just under it (swept back off the forehead), then push it out of the skull"""
    h, rig = P.h, P.rig
    pc = {p.name: p.asset for p in P.pieces}
    hair, eyes, brows = pc['hair'], pc['eyes'], pc['brows']
    ev = eyes.v
    eyc = ev.mean(0)
    brow_top = brows.v[:, 1].max()
    hl = brow_top + .42                         # hairline height
    v = hair.v.copy()
    front = smoothstep(eyc[2] - 1.0, eyc[2] - .45, v[:, 2]) * smoothstep(1.45, 1.0, np.abs(v[:, 0] - eyc[0]))
    low = v[:, 1] < hl
    k = front * low
    ny = hl - (hl - v[:, 1]) * lift
    v[:, 1] = v[:, 1] * (1 - k) + ny * k
    hs = np.nonzero(rig.W[:, rig.bi['head']] > .5)[0]
    remap = {int(x): i for i, x in enumerate(hs)}
    hf = [[remap[x] for x in h.base['faces'][i]] for i in h.body_faces if all(x in remap for x in h.base['faces'][i])]
    surf = mh.Surf(h.co[hs], hf)
    moved = k > .01
    v[moved] = surf.push(v[moved], clear)
    print(f'[fam] fringe: {int(moved.sum())} hair verts pulled up above y={hl:.2f} (eyes at {eyc[1]:.2f})', flush=True)
    hair.v = v


def build_sister(tier):
    T = TIERS[tier]
    tag = 'sister'
    h = sister_human()
    rig = Rig(h)
    P = Person(h, rig)
    P.tier = tier
    y_top = rig.head['upperarm_l'][1] - .75          # just under the armpit
    y_bot = rig.head['calf_l'][1] + .25              # at the knee
    slit = rig.head['pelvis'][1] - .35
    P.nseg = 48 if tier == 'hd' else 32
    kur = build_tube(h, rig, y_top, y_bot, nseg=P.nseg, nring=22 if tier == 'hd' else 14, flare=(.05, .42), slit_y=slit)
    smooth_ring_weights(kur, P.nseg, ramp=.35, start=.35)
    P.kurti_rows = (22 if tier == 'hd' else 14) + 1
    # body faces fully inside the kurti (torso between the tube top and the hip) are dropped
    aw = np.maximum(arm_weight(rig, rig.W, 'l'), arm_weight(rig, rig.W, 'r'))
    hidden = (h.co[:, 1] < y_top - .6) & (h.co[:, 1] > slit + .2) & (aw < .2)
    sk = girl_skin_texture(h, rig, T['skin'], (.57, .40, .29), f'{tag}_skin_{T["skin"]}', y_top,
                           kurti=SIS['kurti'], legging=SIS['legging'])
    skin = tex_material(f'{tag}_skin_{tier}', sk, rough=.55)
    if T['body'] == 'base':
        fids = [i for i in h.body_faces if not hidden[h.base['faces'][i]].all()]
        body = body_asset(h, fids)
        body = sub_asset(body, np.arange(len(body.faces)))
        body.W = rig.W[body.vmap]
    else:
        body = fit('data/proxymeshes/female1605/female1605.proxy', h)
        vh = hidden[body.refs].all(1)
        body = sub_asset(body, np.array([not vh[f].all() for f in body.faces]))
    P.add('body', body, skin)
    km = tex_material(f'{tag}_kurti_{tier}', kurti_texture(T['clo'] // 2, f'{tag}_kurti_{T["clo"] // 2}', SIS['kurti'], SIS['motif'], SIS['border']),
                      rough=.8, double=True, spec=.15)
    P.add('clothes', kur, km)
    hair = fit('data/hair/braid01/braid01.mhclo', h)
    if T['dec']:
        hair.W = rig.asset_weights(hair)
        hair = decimate_asset(hair, .55, 'hair_dec')
    hair.W = rig.asset_weights(hair)
    # the braid below the skull lies on the back: share its weight with the spine
    hy = rig.head['head'][1]
    k = smoothstep(hy - .3, hy - 1.8, hair.v[:, 1]).astype(np.float32)
    sw = np.zeros_like(hair.W)
    sw[:, rig.bi['neck_01']] = .3
    sw[:, rig.bi['spine_03']] = .7
    hair.W = hair.W * (1 - k[:, None]) + sw * k[:, None]
    htex = hair_texture(hair, 'data/hair/braid01/braid01_diffuse.png', T['hair'], (.032, .027, .024), f'{tag}_hair_{T["hair"]}')
    P.add('hair', hair, tex_material(f'{tag}_hair_{tier}', htex, alpha=True, double=True, rough=.45))
    jv, jf = studs(h, ((.035, 0),))
    P.add('jewels', gen_asset(jv, jf, np.zeros((len(jv), 2)), onehot(rig, len(jv), 'head'), 'jewels'),
          flat_material('gold', (.55, .38, .12), rough=.3))
    add_face_kit(P, tier, tag, brows='eyebrow011', lashes='eyelashes03')
    pull_back_fringe(P)
    return P


def skirt_follow_weights(a, rig, nseg, start=.12):
    """saree skirt that stays CLOSED between the legs: below the hips each ring vertex is skinned to the pelvis plus
    BOTH thighs (and a little of the calves near the hem), the left/right share blending smoothly across the front and
    back centre lines, so the cloth stretches between the legs instead of following one leg each (the split)."""
    nr = len(a.v) // nseg
    V = a.v.reshape(nr, nseg, 3)
    W0 = a.W.reshape(nr, nseg, -1)
    out = np.zeros_like(W0)
    bi = rig.bi
    for j in range(nr):
        t = j / (nr - 1)
        k = float(smoothstep(start, start + .25, t))
        x = V[j, :, 0] - V[j, :, 0].mean()
        xr = np.abs(x).max()
        wl = smoothstep(-.5 * xr, .5 * xr, x)            # +x = her left
        g = .30 + .50 * t                                  # leg share grows toward the hem
        cf = .28 * float(smoothstep(.6, 1.0, t))           # of which the calves near the hem
        P = np.zeros_like(W0[j])
        P[:, bi['pelvis']] = 1 - g
        for s, ws in (('l', wl), ('r', 1 - wl)):
            P[:, bi['thigh_' + s]] = g * (1 - cf) * ws
            P[:, bi['calf_' + s]] = g * cf * ws
        out[j] = W0[j] * (1 - k) + P * k
    a.W = (out / out.sum(-1, keepdims=True)).reshape(-1, a.W.shape[-1]).astype(np.float32)


def build_saree_woman(tier, tag, human, pal, tone, skin_src, hair_grey=0.0, bun_scale=1.0, mangalsutra=True, bangles=('green', 'gold')):
    """mh.build_woman with its own human, palette and textures (standing bind: hem at the ankles)"""
    T = TIERS[tier]
    h = human
    rig = Rig(h)
    P = Person(h, rig)
    P.tier = tier
    P.nseg = 48 if tier == 'hd' else 32
    nring = 24 if tier == 'hd' else 16
    skirt, y_w, y_h = mh.build_skirt(h, rig, nseg=P.nseg, nring=nring, flare=(.08, .17), hem=rig.head['foot_l'][1] - .12)
    skirt_follow_weights(skirt, rig, P.nseg)
    aw = np.maximum(arm_weight(rig, rig.W, 'l'), arm_weight(rig, rig.W, 'r'))
    hidden = (h.co[:, 1] < y_w - .25) & (h.co[:, 1] > y_h + .45) & (aw < .2)
    sk = woman_skin_texture_pal(h, rig, T['skin'], tone, pal, f'{tag}_skin_{T["skin"]}', skin_src)
    skin = tex_material(f'{tag}_skin_{tier}', sk, rough=.55)
    # below the hips a face is dropped as soon as ONE corner is hidden: the long faces of the LIGHT proxy otherwise
    # kept the calf up to mid-shin and it poked out behind the hem when walking (blender/checks/character_audit.py)
    legs = h.co[:, 1] < y_w - .6
    if T['body'] == 'base':
        fids = [i for i in h.body_faces if not (hidden[h.base['faces'][i]].all() or
                                                (hidden[h.base['faces'][i]].any() and legs[h.base['faces'][i]].all()))]
        body = body_asset(h, fids)
        body = sub_asset(body, np.arange(len(body.faces)))
        body.W = rig.W[body.vmap]
    else:
        body = fit('data/proxymeshes/female1605/female1605.proxy', h)
        vh = hidden[body.refs].all(1)
        vl = legs[body.refs].all(1)
        body = sub_asset(body, np.array([not (vh[f].all() or (vh[f].any() and vl[f].all())) for f in body.faces]))
    P.add('body', body, skin)
    sar = tex_material(f'{tag}_saree_{tier}', saree_texture_pal(T['clo'], pal, f'{tag}_saree_{T["clo"]}'), rough=.75, double=True, spec=.15)
    P.saree_mat = sar
    P.add('clothes', skirt, sar)
    hair = fit('data/hair/ponytail01/ponytail01.mhclo', h)
    c = hair.canon
    tail = (c[:, 1] < 7.0) | (c[:, 2] < -.86)
    tf = np.array([tail[f].any() for f in hair.faces])
    tuv = np.array([hair.vt[u] for i in np.nonzero(tf)[0] for u in hair.fuv[i]])
    hair = sub_asset(hair, ~tf)
    if T['dec']:
        hair.W = rig.asset_weights(hair)
        hair = decimate_asset(hair, .6, 'hair_dec')
    gfn = (lambda p: smoothstep(.3, .7, np.abs(p[..., 0])) * .6 + smoothstep(7.6, 8.0, p[..., 1]) * .5) if hair_grey else None
    htex = hair_texture(hair, 'data/hair/ponytail01/ponytail01_diffuse.png', T['hair'], (.04, .034, .03), f'{tag}_hair_{T["hair"]}',
                        grey=hair_grey, grey_fn=gfn, seed=5)
    hm = tex_material(f'{tag}_hair_{tier}', htex, alpha=True, double=True, rough=.5)
    P.add('hair', hair, hm)
    hc = rig.head['head']
    back = h.co[h.group_verts('body')]
    hb = back[(back[:, 1] > hc[1] + .2) & (back[:, 1] < hc[1] + 1.0)]
    zb = hb[:, 2].min()
    bc = np.array([0, hc[1] + .25, zb - .30 * bun_scale])
    R = rotm((1, 0, 0), .5)
    bv, bf, buv = ellipsoid(bc, .52 * bun_scale, .44 * bun_scale, .36 * bun_scale, 18, 12, R)
    rel = bv - bc
    ang = np.arctan2(rel[:, 1], rel[:, 0])
    rr = np.linalg.norm(rel, axis=1)
    bv = bc + rel * (1 + .07 * np.sin(ang * 3 + rr * 18))[:, None]
    u0, v0 = tuv.min(0)
    u1, v1 = tuv.max(0)
    buv = np.stack([u0 + (u1 - u0) * (.15 + .7 * buv[:, 0]), v0 + (v1 - v0) * (.2 + .6 * buv[:, 1])], 1)
    P.add('bun', gen_asset(bv, bf, buv, onehot(rig, len(bv), 'head'), 'bun'), hm)
    gold = flat_material('gold', (.55, .38, .12), rough=.3)
    P.gold = gold
    jv, jf = studs(h, ((.05, 0), (.07, -.16)), nose=True)
    P.add('jewels', gen_asset(jv, jf, np.zeros((len(jv), 2)), onehot(rig, len(jv), 'head'), 'jewels'), gold)
    P.bangles = bangles
    P.mangalsutra = mangalsutra
    add_face_kit(P, tier, tag, brows='eyebrow011', lashes='eyelashes03')
    return P


def build_alka(tier):
    return build_saree_woman(tier, 'alka', aunt_human(), SAREE_ALKA, (.56, .39, .28),
                             'data/skins/middleage_asian_female/middleage_lightskinned_female_diffuse2.png', hair_grey=1.8, bun_scale=1.05)


def build_mom(tier):
    """the car's Mum standing: same human (mh.woman_human), saree palette (mh.SAREE) and look"""
    return build_saree_woman(tier, 'mom', mh.woman_human(), mh.SAREE, (.585, .415, .305),
                             'data/skins/middleage_asian_female/middleage_lightskinned_female_diffuse2.png', bangles=('gold', 'red'))


BUILDERS = dict(cousin=build_cousin, sister=build_sister, alka=build_alka, cousin2=build_cousin2, mom=build_mom)


# ================================================================== bind pose

def pose_stand(P, kind='m'):
    """relaxed standing bind pose (Dad's mh.pose_man_idle; women: arms a little closer, feet together)"""
    rig = P.rig
    rig.reset()
    rig.fk()
    fem = kind == 'f'
    for s, sx in (('l', 1), ('r', -1)):
        rig.rotate('clavicle_' + s, rotm((0, 0, 1), -sx * (.08 if fem else .10)))
        rig.fk()
        S = rig.gpos('upperarm_' + s)
        L = (np.linalg.norm(rig.head['lowerarm_' + s] - rig.head['upperarm_' + s]) +
             np.linalg.norm(rig.head['hand_' + s] - rig.head['lowerarm_' + s]))
        wr = S + np.array([sx * (.55 if fem else .62), -L * .955, .38])
        mh.ik_arm(rig, s, wr, (sx * .3, 0, -1), nrm((sx * .06, -1, .14)), (-sx, 0, -.12))
        for f, a in (('index', (.22, .3, .2)), ('middle', (.28, .38, .25)), ('ring', (.34, .42, .28)),
                     ('pinky', (.42, .45, .3)), ('thumb', (.05, .25, .15))):
            mh.curl(rig, s, f, a)
        rig.rotate('thigh_' + s, rotm((0, 0, 1), -sx * (.015 if fem else .035)))
        rig.rotate('foot_' + s, rotm((0, 0, 1), sx * (.015 if fem else .035)))
    rig.rotate('neck_01', rotm((1, 0, 0), .05))
    rig.fk()


# ================================================================== props (posed MH space, bind pose)

def hand_frame(rig, s):
    rig.fk()
    _, hd0, pn0 = mh.hand_rest(rig, s)
    Rh = rig.grot('hand_' + s)
    hd, pn = Rh @ hd0, Rh @ pn0
    return hd, pn, np.cross(hd, pn)


def palm_centre(P, s):
    rig = P.rig
    body = P.pieces[0].asset
    pr = mh.palm_point(rig, s, body.W, body.v, depth=.3)
    oh = np.zeros((1, len(rig.order)), np.float32)
    oh[0, rig.bi['hand_' + s]] = 1
    return rig.skin(pr[None], oh)[0]


def thumb_dir(rig, s, centre):
    hd, pn, lat = hand_frame(rig, s)
    th = rig.gpos('thumb_01_' + s)
    d = th - centre
    d = d - hd * d.dot(hd) - pn * d.dot(pn)
    return nrm(d)


def box_v(c, ax, ay, az, size, bev=.0):
    v, f = mh.box_mesh(c, ax, ay, az, size)
    return v, f


def bag_mesh(grip, length=4.6, w=2.2, hgt=2.4, drop=1.0):
    """duffel bag hanging below `grip` (MH dm): body a rounded box (long axis = MH z), two handle straps, end panels.
    -> list of (verts, faces, material key)"""
    out = []
    top = grip - np.array([0, drop, 0])
    c = top - np.array([0, hgt / 2, 0])
    # rounded body: a squashed cylinder along z
    n, m = 16, 6
    vs, fs = [], []
    for j in range(m + 1):
        z = -length / 2 + length * j / m
        for i in range(n):
            a = 2 * math.pi * i / n
            r = 1 - .08 * (abs(2 * j / m - 1) ** 4)
            vs.append(c + [math.cos(a) * w / 2 * r, math.sin(a) * hgt / 2 * r, z])
    for j in range(m):
        for i in range(n):
            a, b = j * n + i, j * n + (i + 1) % n
            fs.append([a, b, b + n, a + n])
    k = len(vs)
    vs.append(c + [0, 0, -length / 2])
    vs.append(c + [0, 0, length / 2])
    for i in range(n):
        fs.append([k, (i + 1) % n, i])
        fs.append([k + 1, m * n + i, m * n + (i + 1) % n])
    out.append((np.array(vs), fs, 'bag'))
    # zip stripe on top + handle straps (two arcs from the bag top to the grip)
    for dz in (-.35, .35):
        pts = []
        for t in np.linspace(0, 1, 7):
            zz = dz * 2.4 * (1 - t) + dz * .08 * t
            pts.append(np.array([0, top[1] + (grip[1] - top[1]) * math.sin(t * math.pi / 2), grip[2] + zz]))
        pts = np.array(pts)
        tv, tf = mh.flat_tube(pts, [np.array([1., 0, 0])] * len(pts), .32, .06, sides=6)
        out.append((tv, tf, 'strap'))
    sv, sf = mh.box_mesh(c + [0, hgt / 2 - .02, 0], np.array([1., 0, 0]), np.array([0, 1., 0]), np.array([0, 0, 1.]), (.35, .08, length * .8))
    out.append((sv, sf, 'strap'))
    return out


def ladle_mesh(grip, shaft_dir, back=.7, length=3.0, bowl_r=.38):
    """steel ladle: shaft through the fist (handle end `back` dm behind the grip), bowl at the far end"""
    d = nrm(shaft_dir)
    a1 = nrm(np.cross(d, [0, 0, 1.]) if abs(d[2]) < .9 else np.cross(d, [1., 0, 0]))
    a2 = np.cross(d, a1)
    vs, fs = [], []
    n = 6
    p0, p1 = grip - d * back, grip + d * length
    for k, (p, r) in enumerate(((p0, .07), (p0 + d * .05, .085), (p1 - d * .1, .045), (p1, .04))):
        for i in range(n):
            a = 2 * math.pi * i / n
            vs.append(p + (a1 * math.cos(a) + a2 * math.sin(a)) * r)
    for k in range(3):
        for i in range(n):
            a, b = k * n + i, k * n + (i + 1) % n
            fs.append([a, b, b + n, a + n])
    fs.append(list(range(n))[::-1])
    # bowl: lower hemisphere around the shaft end, opening toward -a2 (along the shaft's 'up')
    bc = p1 + d * bowl_r * .9
    bv, bf, _ = ellipsoid(bc, bowl_r, bowl_r * .7, bowl_r, 10, 6, frame(a1, d))
    k = len(vs)
    vs += list(bv)
    fs += [[x + k for x in f] for f in bf]
    return np.array(vs), fs


LIGHTER = (.24, .13, .72)      # dm: width, depth, height of a cheap 2016 plastic lighter


def lighter_mesh(grip, up, side):
    """plastic lighter standing in the fist (body along `up` from just below the grip), steel cap + wheel on top.
    -> [(verts, faces, key)], flame base point"""
    up = nrm(up)
    side = nrm(side - up * side.dot(up))
    dep = np.cross(up, side)
    w, d, hgt = LIGHTER
    c = grip + up * (hgt * .5 - .35)
    out = []
    v, f = mh.box_mesh(c, side, up, dep, (w, hgt, d))
    out.append((v, f, 'lighter'))
    top = c + up * (hgt * .5 + .06)
    v, f = mh.box_mesh(top, side, up, dep, (w * .95, .12, d * .95))
    out.append((v, f, 'cap'))
    flame_base = top + up * .1
    return out, flame_base


def flame_mesh(base, up):
    """teardrop flame (glow), ~3 cm tall"""
    up = nrm(up)
    v, f, _ = ellipsoid(base + up * .16, .075, .18, .075, 8, 6, frame(np.cross(up, [0, 0, 1.]) if abs(up[2]) < .9 else np.array([1., 0, 0]), up))
    rel = v - base
    h = rel @ up
    taper = np.clip(1 - (h - .16) / .2, .25, 1.0)
    v = base + (rel - np.outer(h, up)) * np.where(h > .16, taper, 1.0)[:, None] + np.outer(h * 1.15, up)
    return v, f
