import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..')); import bl
sys.path.insert(0, os.path.dirname(__file__))
import math
from mathutils import Vector
import characters_lib as P

PREV = os.path.join(os.path.dirname(__file__), '..', 'out', 'previews')
os.makedirs(PREV, exist_ok=True)


SH = .172      # shoulder joint half-width
SHY = 1.372


def build_dad():
    pal = P.man_palette()
    parts = []
    torso, sp = P.man_torso('dad_torso', pal, (0, .95, 0))
    parts.append(torso)
    parts += P.man_shirt_details('dad', pal, torso, sp)
    parts.append(P.tube('dad_neck', pal['skin'], [(0, 1.40, .014), (0, 1.47, .010), (0, 1.53, .0)], [.066, .062, .056], sides=10, subdiv=1))
    h, hp = P.man_head((0, 1.584, -.004), pal, pitch=.04, seg=38, rings=26, name='dad')
    parts += hp
    for s in (1, -1):
        sh = (s * (SH - .02), SHY - .03, .006)
        el = (s * .228, 1.105, .036)
        wr = (s * .243, .868, -.008)
        parts.append(P.arm(f'dad_arm{s}', pal['skin'], sh, el, wr, up=(0, 0, 1)))
        parts.append(P.sleeve(f'dad_slv{s}', pal['shirt'], (s * (SH - .006), SHY - .012, .006), el))
        parts += P.hand(f'dad_hand{s}', pal['skin'], wr, (s * .03, -1, -.05), (-s, 0, .15), grip=.45, thumb_side=s, spread=.62)
        if s < 0:
            parts.append(P.ring_band('dad_watch', pal['watch'], (s * .242, .893, -.008), (s * .06, -1, 0), .03))
    for s in (1, -1):
        pts = [(s * .088, .93, .0), (s * .096, .74, -.006), (s * .1, .50, -.014), (s * .1, .29, .004), (s * .101, .10, .012), (s * .101, .07, .014)]

        def folds(g, s=s):
            x, y, z = g
            d = .0035 * math.sin(y * 95 + x * 20) * P.smooth(.30, .12, y)
            d += .003 * math.sin(y * 75) * P.gauss(0, y - .5, 1, .05) * (z > 0)
            d += .0025 * math.sin(y * 45 + z * 30 * s) * P.smooth(.92, .8, y) * P.smooth(.58, .72, y)
            return d
        parts.append(P.leg(f'dad_leg{s}', pal['trousers'], pts, [.098, .088, .067, .061, .059, .061], folds))
        parts += P.chappal(f'dad_ft{s}', pal, (s * .102, .085, .02), (s * .14, 0, -1))
    return parts, h


def build_phone_arm(pal):
    parts = []
    sh = Vector((-(SH - .02), SHY - .03, .006))
    wr = Vector((-.118, 1.528, -.064))
    el = P.elbow(sh, wr, .285, .262, (-.45, -.55, -.7))
    parts.append(P.arm('pa_arm', pal['skin'], sh, el, wr, up=(1, 0, 0)))
    parts.append(P.sleeve('pa_slv', pal['shirt'], (-(SH - .006), SHY - .012, .006), el))
    f = Vector((.10, .84, .54)).normalized()
    parts += P.hand('pa_hand', pal['skin'], wr, f, (1, 0, -.1), grip=.4, thumb_side=-1)
    parts.append(P.ring_band('pa_watch', pal['watch'], wr - (wr - el).normalized() * .022, wr - el, .03))
    phone = bl.material('phone', color=(.012, .013, .015), kind='vc')
    screen = bl.material('phone_screen', emit=(.55, .78, 1.0), strength=1.0)
    c = Vector((-.093, 1.588, -.022))
    th = .57
    parts.append(bl.box('pa_phone', phone, tuple(c), (.0095, .152, .072), rot=(th, 0, 0), bevel=.004, uv=False))
    parts.append(bl.box('pa_screen', screen, tuple(c + Vector((.0051, 0, 0))), (.0012, .138, .064), rot=(th, 0, 0), uv=False))
    for p in parts:
        P.set_smooth(p)
    return parts, el


def main():
    bl.reset(threads=2)
    bl.world(color=(.012, .018, .034), strength=1.0)
    parts, h = build_dad()
    pal = P.man_palette()
    arm_parts, el = build_phone_arm(pal)
    import collections; cnt = collections.Counter()
    for p in parts: cnt[p.name.split("_")[1].rstrip("-0123456789")] += P.tris(p)
    print("[total]", sum(cnt.values()))
    print("[parts]", dict(cnt), flush=True)
    dad = P.join_person(parts, 'dad', 'dad', (0, 0, 0))
    arm = P.join_person(arm_parts, 'dad_arm', 'dad_arm', (-SH, SHY, .006))
    # the raised arm is toggled at runtime: it must not shadow / bounce onto the body bake
    arm.visible_shadow = False
    arm.visible_diffuse = False
    arm.visible_glossy = False
    print('[tris] dad', P.tris(dad), 'dad_arm', P.tris(arm), flush=True)
    # ---- light rig: veranda at night
    floor = bl.material('occ_floor', color=(.09, .075, .06), kind='vc')
    P.occluder('occ_floor', (0, -.05, 0), (6, .1, 6), floor)
    P.occluder('occ_roof', (0, 2.75, .6), (5, .08, 4.5), floor)
    bl.point((-1.25, 2.35, -1.35), color=(1.0, .62, .30), power=150 if not os.environ.get('LP') else float(os.environ['LP']), radius=.06, name='lamp_warm')
    bl.sun((.35, .9, 1.4), color=(.55, .66, .92), strength=.45, angle=.12, name='moon')
    bl.area((1.6, 1.4, 1.2), (1.2, 1.2), (0, 1.2, 0), color=(.45, .55, .8), power=6, name='sky_fill')
    if os.environ.get('NOPREV') != '1':
        bl.preview(os.path.join(PREV, 'characters_1.png'), (.95, 1.6, -1.75), (0, 1.3, 0), lens=34)
        if os.environ.get('CLOSE') == '1':
            bl.preview(os.path.join(PREV, 'characters_3.png'), (.35, 1.6, -.6), (0, 1.57, 0), lens=40, res=(540, 540))
    if os.environ.get('NOBAKE') == '1':
        return
    bl.bake_and_export('characters_dad')


main()
