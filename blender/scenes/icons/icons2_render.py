"""App icons, round 2: raw LIGHT PASSES (film transparent, one light per render) for the illustrated comp in icons2_comp.py.
-> blender/out/icons/v2/raw/<shot>_<pass>.png. Each pass is lit by one white light, so the comp can colour, weight and
posterise them freely (red rim, toxic-green rim, orange lantern underlight ...). The front hair cards are hidden on the
face shots (they read as black streaks); the comp paints its own hair strands.
Shots: scream (face_close f96, front), calm (face_close f30, front), side (f30, 3/4 from her right), figure (stand, full body).
Run: RES=1024 SPP=32 python scenes/icons/icons2_render.py"""
import sys, os
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..')); sys.path.insert(0, os.path.join(HERE, '..', '..'))
import bl, bpy
import numpy as np
import mh, mh_anim as A
import watcher as Wt
from icons_render import render, eyes, nrm, Stage
import icons_render as IR

OUT = os.path.join(HERE, '..', '..', 'out', 'icons', 'v2', 'raw')
os.makedirs(OUT, exist_ok=True)
IR.RES = int(os.environ.get('RES', '1024'))
SPP = int(os.environ.get('SPP', '32'))
ONLY = os.environ.get('ONLY', 'scream,calm,side,figure').split(',')


def passes(shot, lights, eye, look, lens=50, hair=False):
    """one render per light (others hidden); hair = show the front hair cards"""
    hob = bpy.data.objects.get('watcher_hair')
    if hob:
        hob.hide_render = not hair
    S = Stage()
    L = {k: S.add(fn()) for k, fn in lights.items()}
    for k in L:
        for k2, o in L.items():
            o.hide_render = k2 != k
        render(os.path.join(OUT, f'{shot}_{k}.png'), eye, look, lens=lens, spp=SPP, transparent=True)
    S.done()
    if hob:
        hob.hide_render = False


def face_lights(fc, fwd, side):
    up = np.array([0, 1., 0])
    T = lambda v: tuple(v)
    return {
        'key': lambda: bl.spot(T(fc + fwd * .9 + up * .45 + side * .15), T(fc), color=(1, 1, 1), power=60, angle=.6, blend=.7, radius=.08, name='p_key'),
        'rimL': lambda: bl.spot(T(fc - fwd * .45 + side * .55 + up * .15), T(fc + side * .02), color=(1, 1, 1), power=90, angle=.5, blend=.5, radius=.03, name='p_rimL'),
        'rimR': lambda: bl.spot(T(fc - fwd * .45 - side * .55 + up * .15), T(fc - side * .02), color=(1, 1, 1), power=90, angle=.5, blend=.5, radius=.03, name='p_rimR'),
        'under': lambda: bl.spot(T(fc + fwd * .55 - up * .55), T(fc + up * .03), color=(1, 1, 1), power=55, angle=.7, blend=.7, radius=.06, name='p_under'),
    }


def face_frame(arm, shine, frame):
    A.play(arm, 'watcher_face_close', frame)
    l, r = eyes(shine)
    m = (l + r) / 2
    fc = m + np.array([0, -.05, 0])
    fwd = nrm(np.cross(r - l, np.array([0, 1., 0])))
    if fwd[2] > 0:
        fwd = -fwd
    side = nrm(l - r)
    return fc, fwd, side, l, r


if __name__ == '__main__':
    bl.reset(threads=2)
    bpy.context.scene.render.fps = A.FPS
    mh.reset_cache()
    bl.world(color=(0, 0, 0), strength=0.0)
    arm, body, hair, ctx = Wt.build('hd')
    A.attach(body, arm)
    A.attach(hair, arm)
    shine = ctx['shine']
    A.attach(shine, arm)
    need = {'watcher_face_close', 'watcher_stand'}
    cl = [c for c in Wt.clips(ctx) + Wt.v8_clips(ctx) if c.name in need]
    A.bake_clips(arm, ctx['rig'], ctx['sp'], ctx['bind'], cl, extra_bones=[('hair_l',), ('hair_r',)])
    for o in bpy.context.scene.objects:
        if o.type == 'LIGHT' or o.name.startswith('occ_'):
            o.hide_render = True
    if 'scream' in ONLY:
        fc, fwd, side, l, r = face_frame(arm, shine, 96)
        passes('scream', face_lights(fc, fwd, side), tuple(fc + fwd * .52), tuple(fc), lens=50)
        A.rest(arm)
    if 'calm' in ONLY:
        fc, fwd, side, l, r = face_frame(arm, shine, 30)
        passes('calm', face_lights(fc, fwd, side), tuple(fc + fwd * .52), tuple(fc), lens=50)
        A.rest(arm)
    if 'side' in ONLY:
        fc, fwd, side, l, r = face_frame(arm, shine, 30)
        d = nrm(fwd * .8 - side * .6)
        passes('side', face_lights(fc, fwd, side), tuple(fc + d * .5), tuple(fc), lens=50)
        A.rest(arm)
    if 'figure' in ONLY:
        A.play(arm, 'watcher_stand', 0)
        T = tuple
        lights = {
            'key': lambda: bl.spot((.3, 2.2, -2.5), (0, 1.0, 0), color=(1, 1, 1), power=500, angle=.6, blend=.6, radius=.1, name='f_key'),
            'back': lambda: bl.spot((0, 1.4, 2.2), (0, 1.0, 0), color=(1, 1, 1), power=1500, angle=.7, blend=.4, radius=.05, name='f_back'),
        }
        passes('figure', lights, (0, 1.0, -3.4), (0, .92, 0), lens=50, hair=True)
        A.rest(arm)
    print('[icons2] done', flush=True)
