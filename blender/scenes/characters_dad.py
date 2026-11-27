"""Dad on the veranda (MakeHuman-based, see blender/mh.py). Two tiers, same nodes:
   characters_dad.glb (light: proxy body, 512 textures) and characters_dad_hd.glb (HD).
Nodes: dad (pivot 0,0,0), dad_arm_down / dad_arm (pivot = his left shoulder, -.172,1.372,.006;
exactly one of the two is shown at runtime). Lighting baked to vertex colours ('vc')."""
import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..')); import bl
import mh

PREV = os.path.join(os.path.dirname(__file__), '..', 'out', 'previews')
os.makedirs(PREV, exist_ok=True)
TIERS = os.environ.get('TIERS', 'light,hd').split(',')


def light_rig():
    floor = bl.material('occ_floor', color=(.09, .075, .06), kind='vc')
    mh.occluder('occ_floor', (0, -.05, 0), (6, .1, 6), floor)
    mh.occluder('occ_roof', (0, 2.75, .6), (5, .08, 4.5), floor)
    bl.point((-1.25, 2.35, -1.35), color=(1.0, .62, .30), power=150, radius=.06, name='lamp_warm')
    bl.sun((.35, .9, 1.4), color=(.55, .66, .92), strength=.45, angle=.12, name='moon')
    bl.area((1.6, 1.4, 1.2), (1.2, 1.2), (0, 1.2, 0), color=(.45, .55, .8), power=6, name='sky_fill')


def run(tier):
    bl.reset(threads=2)
    mh.reset_cache()
    bl.world(color=(.012, .018, .034), strength=1.0)
    dad, armd, arm, P, info = mh.dad_nodes(tier)
    light_rig()
    if tier == 'hd' and os.environ.get('NOPREV') != '1':
        armd.hide_render = True
        bl.preview(os.path.join(PREV, 'hd_char_dad_phone.png'), (.95, 1.6, -1.75), (0, 1.3, 0), lens=34)
        mh.qa_render(os.path.join(PREV, 'hd_char_dad_face.png'), (.28, 1.62, -.5), (0, 1.57, 0), lens=55, res=(540, 540), samples=32)
        mh.qa_render(os.path.join(PREV, 'hd_char_dad_phone_close.png'), (-.55, 1.62, -.45), (-.05, 1.55, 0), lens=50, res=(540, 540), samples=32)
        armd.hide_render = False
        arm.hide_render = True
        bl.preview(os.path.join(PREV, 'hd_char_dad_front.png'), (.9, 1.55, -1.8), (0, 1.0, 0), lens=30)
        for v, e in (('front', (0, 1.2, -2.6)), ('left', (-2.6, 1.2, 0)), ('back', (0, 1.2, 2.6))):
            mh.qa_render(os.path.join(PREV, f'hd_char_qa_dad_idle_{v}.png'), e, (0, .9, 0), lens=35)
        arm.hide_render = False
        armd.hide_render = True
        for v, e in (('front', (0, 1.2, -2.6)), ('left', (-2.6, 1.2, 0)), ('back', (0, 1.2, 2.6))):
            mh.qa_render(os.path.join(PREV, f'hd_char_qa_dad_call_{v}.png'), e, (0, .9, 0), lens=35)
        armd.hide_render = False
        mh.qa_render(os.path.join(PREV, 'hd_char_qa_dad_feet.png'), (.4, .45, -.7), (0, .05, 0), hide=('dad_arm',), lens=40, res=(540, 540))
    if os.environ.get('NOBAKE') == '1':
        return
    mh.export_tier('characters_dad', tier)


for t in TIERS:
    run(t)
