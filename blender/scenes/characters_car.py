import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..')); import bl
sys.path.insert(0, os.path.dirname(__file__))
import math
from mathutils import Vector
import characters_lib as P

PREV = os.path.join(os.path.dirname(__file__), '..', 'out', 'previews')
os.makedirs(PREV, exist_ok=True)

MUM_AT = (-.48, .246, -.366)      # node positions inside the car group (world.js)
DRV_AT = (.48, .246, -.366)
WHEEL = Vector((.006, .870, -.488))   # steering wheel centre relative to the driver node


def vert_up(t):
    """per-point 'up' hint for seated leg tubes: horizontal parts use +y, vertical ones -z."""
    return Vector((0, 1 - t, -t))


# ------------------------------------------------------------------ mum (saree)

def mum_palette():
    return dict(
        saree=P.M('saree', 0x76624f),
        saree_d=P.M('saree_fold', 0x76624f, .78),
        border=P.M('saree_border', 0x8e6a3a),
        blouse=P.M('blouse', 0x5b3a30),
        skin=P.M('skin_f', 0x986e52),
        lip=P.M('lip_f', 0x6a3b33),
        hair=P.M('hair_f', 0x2b2421),
        iris=P.M('iris', 0x120d0b),
        white=P.M('eyewhite', 0xb8ab98, .7),
        gold=P.M('gold', 0xa8823e),
        bangle=P.M('bangle_red', 0x8a2f25),
        jasmine=P.M('jasmine', 0xe0dccb),
        sole=P.M('sole', 0x2a221c),
        strap=P.M('strap_f', 0x5a3a26),
    )


FEM_TORSO = [
    (-.07, .186, .118, .132, 0), (0, .176, .112, .122, 0), (.08, .150, .098, .104, 0),
    (.16, .148, .104, .100, -.004), (.24, .156, .122, .100, -.012), (.31, .160, .112, .100, -.006),
    (.37, .168, .092, .096, 0), (.405, .160, .080, .084, .004), (.43, .122, .064, .068, .006),
    (.447, .072, .051, .055, .008), (.453, .056, .046, .050, .008)]


def build_mum():
    pal = mum_palette()
    parts = []
    pelvis, lean = (0, .572, .11), .08
    torso = P.loft('mum_torso', pal['blouse'], FEM_TORSO, pelvis, lean, seg=24, subdiv=1)
    sp = P.spine(pelvis, lean)
    cl, sl = math.cos(lean), math.sin(lean)
    base = Vector(pelvis)

    def hof(g):
        d = Vector(g) - base
        return d.y * cl + d.z * sl
    P.paint(torso, pal['skin'], lambda g: .06 < hof(g) < .15)
    P.paint(torso, pal['saree'], lambda g: hof(g) <= .06)
    parts.append(torso)
    top = sp(.453)
    parts.append(P.tube('mum_neck', pal['skin'], [top + Vector((0, -.04, .0)), top + Vector((0, .05, -.012)), top + Vector((0, .11, -.022))],
                        [.056, .053, .049], sides=10, subdiv=1))
    # head + hair: pulled back into a low bun with a jasmine string
    h = P.Head(top + Vector((0, .148, -.026)), rx=.070, ry=.101, rz=.093, pitch=-.02, female=True, age=.6, yaw=.10)
    parts += P.face_parts(h, 'mum', pal, seg=36, rings=24, moustache=False, ears=False)
    parts.append(h.shell('mum_hair', pal['hair'], P.female_mask, P.female_thick, 36, 24))
    bun_c = h.w((0, -.050, .104))
    R = h.R
    parts.append(P.ellip('mum_bun', pal['hair'], bun_c, R @ Vector((.046, 0, 0)), R @ Vector((0, .037, .008)), R @ Vector((0, -.008, .030)), 14, 9))
    # strands wrapped around the bun (arcs lying on its surface)
    for k in range(4):
        a0 = -1.2 + k * .8
        pts = []
        for t in (-1.3, -.65, 0, .65, 1.3):
            pts.append(bun_c + R @ Vector((.047 * math.sin(t) * math.cos(a0 * .3), .038 * math.cos(t) * math.sin(a0) * .9,
                                           .031 * math.cos(t) * math.cos(a0) + .002)))
        parts.append(P.tube(f'mum_twist{k}', pal['hair'], pts, [.004, .007, .008, .007, .004], sides=5, subdiv=0))
    for i in range(9):
        a = math.pi * (.08 + .84 * i / 8)
        p = bun_c + R @ Vector((.050 * math.cos(a), .039 * math.sin(a) + .002, -.004))
        parts.append(P.ellip(f'mum_jas{i}', pal['jasmine'], p, (.0085, 0, 0), (0, .0085, 0), (0, 0, .0085), 6, 4))
    for s in (-1, 1):   # earrings below the hair
        e = h.pt((s, -.22, .1), out=.004)
        parts.append(P.ellip(f'mum_ear{s}', pal['gold'], e, (.007, 0, 0), (0, .011, 0), (0, 0, .007), 8, 5))
    # lap: the saree wraps both thighs, then falls in pleats to the feet
    lap = [(0, .56, .12), (0, .575, -.02), (0, .585, -.24), (0, .55, -.36), (0, .40, -.41), (0, .20, -.425), (0, .045, -.41)]
    ups = [vert_up(t) for t in (0, 0, 0, .5, 1, 1, 1)]
    lr = [(.19, .11), (.20, .095), (.19, .085), (.18, .08), (.165, .072), (.168, .068), (.18, .06)]
    skirt = P.tube('mum_lap', pal['saree'], lap, lr, sides=14, up=ups, subdiv=1, cap_round=.2)

    def pleats(g):
        x, y, z = g
        d = .006 * math.sin(x * 95) * P.smooth(.5, .3, y) * (z < -.36)
        d += .004 * math.sin(x * 60 + z * 40) * P.smooth(.53, .6, y) * (z < .0)
        return d
    P.displace(skirt, pleats)
    parts.append(skirt)
    # arms: blouse sleeves to mid upper arm, hands resting on the thighs (placed on the lap surface)
    def lap_y(x, z):
        r = P.surf(skirt, (x, 1.2, z), (0, -1, 0))
        return r[0].y if r else .66
    mum_hands = []
    for s in (1, -1):
        sh = sp(.375, .0, s * .135)
        wx, wz = s * .10, -.085
        fx, fz = -s * .25, -.96
        y0 = lap_y(wx, wz)
        y1 = lap_y(wx + fx * .13, wz + fz * .13)
        wr = Vector((wx, y0 + .020, wz))
        f = Vector((fx, (y1 - y0) / .13, fz)).normalized()
        el = P.elbow(sh, wr, .27, .245, (s * .5, -.6, .6))
        parts.append(P.arm(f'mum_arm{s}', pal['skin'], sh, el, wr, r=(.041, .036, .030, .024)))
        parts.append(P.sleeve(f'mum_slv{s}', pal['blouse'], sh + Vector((s * .012, .012, 0)), el, frac=.55, r0=.048, r1=.046))
        hp = P.hand(f'mum_hand{s}', pal['skin'], wr, f, (0, -1, 0), grip=.12, thumb_side=-s, size=.92, thumb_in=.1, thumb_out=.5)
        mum_hands += hp
        parts += hp
        for k in range(2):
            parts.append(P.ring_band(f'mum_bng{s}{k}', pal['bangle'] if k == 0 else pal['gold'],
                                     wr - (wr - el).normalized() * (.018 + .011 * k), wr - el, .029, thick=.0035, sides=4))
    if os.environ.get('QA') == '1':
        below = tot = 0
        for hp_ in mum_hands:
            for v in hp_.data.vertices:
                g = (v.co.x, v.co.z, -v.co.y)
                tot += 1
                if g[1] < lap_y(g[0], g[2]) - .002:
                    below += 1
        print(f'[qa] mum hand verts inside the lap: {below}/{tot}', flush=True)
    for s in (1, -1):
        parts += P.chappal(f'mum_ft{s}', {'skin': pal['skin'], 'sole': pal['sole'], 'strap': pal['strap']},
                           (s * .085, .085, -.44), (s * .1, 0, -1), length=.285, floor=.006)
    # pallu: from the right hip across the chest, over the left shoulder, down the back
    parts += pallu(torso, sp, lean, pal)
    return parts, h


def _onbody(torso, sp, h, x, side, out=.007):
    """surface point of the torso at spine height h, lateral x, from the front (side=-1) or back (+1)."""
    o = sp(h, side * .6, x)
    t = sp(h, 0, x)
    r = P.surf(torso, tuple(o), tuple(t - o))
    if not r:
        return t, (o - t).normalized()
    return r[0] + r[1] * out, r[1]


def pallu(torso, sp, lean, pal):
    pts, wid, nrms = [], [], []
    # front: diagonal from right hip to left shoulder
    for t, hw in ((0, .07), (.25, .075), (.5, .08), (.75, .075), (1, .07)):
        hh = lerp_(.06, .40, t)
        x = lerp_(.10, -.10, t)
        p_, n_ = _onbody(torso, sp, hh, x, -1, .010)
        pts.append(p_)
        nrms.append(n_)
        wid.append(hw)
    # over the shoulder: cast down from above
    o = sp(.62, .0, -.118)
    r = P.surf(torso, tuple(o), tuple(sp(.30, .0, -.118) - o))
    pts.append((r[0] + r[1] * .018) if r else sp(.45, 0, -.118))
    nrms.append(r[1] if r else Vector((0, 1, 0)))
    wid.append(.065)
    # back: falls and widens
    for t, hw in ((.0, .085), (.33, .11), (.66, .13), (1, .14)):
        hh = lerp_(.40, .02, t)
        x = lerp_(-.09, -.05, t)
        p_, n_ = _onbody(torso, sp, hh, x, 1, .010 + .006 * t)
        pts.append(p_)
        nrms.append(n_)
        wid.append(hw)
    # side vectors perpendicular to the path, tangent to the body
    sides = []
    n = len(pts)
    for i in range(n):
        tng = (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized()
        # body normal from the ray cast (averaged with neighbours): the strip lies flat on the body
        nrm = (nrms[max(i - 1, 0)] + nrms[i] * 2 + nrms[min(i + 1, n - 1)]).normalized()
        sd = tng.cross(nrm)
        sd = (sd - nrm * sd.dot(nrm)).normalized()
        sides.append(sd * wid[i])
    rb = P.ribbon('mum_pallu', pal['saree'], pts, sides, cols=5, thick=.005, subdiv=1, border=pal['border'], border_side=1)

    def folds(g):
        x, y, z = g
        return .004 * math.sin(x * 70 + y * 25)
    P.displace(rb, folds)
    return [rb]


def lerp_(a, b, t):
    return a + (b - a) * t


# ------------------------------------------------------------------ driver (dad, seated)

DRV_TORSO = [(-.06, .182, .128, .120, 0)] + P.MAN_TORSO[1:]


def drv_grip_hand(name, mat, grip, radial, axis, tang, palm_c, wr):
    """Hand closed around the steering-wheel rim (tube r .027): palm behind the rim,
    four fingers wrapping over its outer edge to the front, thumb along the inner side."""
    parts = []
    pf = (grip - wr).normalized()
    parts.append(P.ellip(name + '_palm', mat, palm_c, tang * .042, pf * .048, axis * .017, 10, 7))
    parts.append(P.tube(name + '_wrist', mat, [wr, palm_c - pf * .03], [(.028, .021), (.034, .02)], sides=8, subdiv=0,
                        up=axis))
    R = .027 + .0095
    for i, o in enumerate((-.028, -.0095, .0095, .027)):
        c = grip + tang * o
        span = (190, 205, 205, 185)[i]
        pts = [c + (axis * math.cos(math.radians(a)) + radial * math.sin(math.radians(a))) * R
               for a in (20, 20 + span * .33, 20 + span * .66, 20 + span)]
        pts[0] = pts[0] + axis * .012 - radial * .012      # knuckle sits on the palm
        parts.append(P.tube(f'{name}_f{i}', mat, pts, [.0098, .0092, .0085, .0072], sides=6, subdiv=0, cap_round=.9))
    c = grip - tang * .038
    pts = [palm_c - tang * .03 - pf * .01]
    for a in (-10, -60, -110):
        pts.append(c + (axis * math.cos(math.radians(a)) + radial * math.sin(math.radians(a))) * (R + .002))
    parts.append(P.tube(name + '_th', mat, pts, [.013, .0115, .0100, .0085], sides=6, subdiv=0, cap_round=.9))
    return [P.set_smooth(p) for p in parts]


def build_driver():
    pal = P.man_palette()
    parts = []
    pelvis, lean = (0, .565, .07), .07
    torso, sp = P.man_torso('drv_torso', pal, pelvis, lean, sections=DRV_TORSO, seated=True)
    parts.append(torso)
    parts += P.man_shirt_details('drv', pal, torso, sp, xs_y=(.40, .31, .22, .13, .04), pocket=True)
    top = sp(.494)
    parts.append(P.tube('drv_neck', pal['skin'], [top + Vector((0, -.045, .004)), top + Vector((0, .03, -.002)), top + Vector((0, .088, -.012))],
                        [.066, .062, .056], sides=10, subdiv=1))
    h, hp = P.man_head(top + Vector((0, .136, -.012)), pal, pitch=.02, yaw=-.04, seg=36, rings=24, name='drv')
    parts += hp
    for s in (1, -1):
        sh = sp(.40, .0, s * .152)
        radial = Vector((s * .866, .474, -.157))          # wheel-plane direction to the 10/2 o'clock grip
        axis = Vector((0, .315, .949))                     # wheel axis, toward the driver
        grip = WHEEL + radial * .183                       # = (+-.16, .96, -.52) node-local
        tang = axis.cross(radial).normalized()
        palm_c = grip + axis * .043 - radial * .022
        wr = grip + axis * .060 - radial * .082 + Vector((0, -.012, 0))
        el = P.elbow(sh, wr, .285, .262, (s * .7, -.7, .2))
        parts.append(P.arm(f'drv_arm{s}', pal['skin'], sh, el, wr))
        parts.append(P.sleeve(f'drv_slv{s}', pal['shirt'], sh + Vector((s * .014, .018, 0)), el))
        hp = drv_grip_hand(f'drv_hand{s}', pal['skin'], grip, radial, axis, tang, palm_c, wr)
        parts += hp
        if os.environ.get('QA') == '1':
            # rim clearance: distance of every hand vertex to the rim tube centre-line (tube r .027)
            import math as _m
            bad = tot = 0
            for o in hp:
                for v in o.data.vertices:
                    g = Vector((v.co.x, v.co.z, -v.co.y)) - WHEEL
                    hgt = g.dot(axis)
                    inpl = g - axis * hgt
                    d = _m.hypot(inpl.length - .183, hgt)
                    tot += 1
                    bad += d < .024
            print(f'[qa] driver hand {s}: grip {tuple(round(c, 3) for c in grip)}, verts inside rim {bad}/{tot}', flush=True)
        if s < 0:
            parts.append(P.ring_band('drv_watch', pal['watch'], wr - (wr - el).normalized() * .022, wr - el, .03))
    for s in (1, -1):
        pts = [(s * .088, .555, .08), (s * .095, .57, -.06), (s * .105, .585, -.30), (s * .11, .55, -.375),
               (s * .115, .35, -.43), (s * .12, .12, -.45), (s * .12, .09, -.452)]
        ups = [vert_up(t) for t in (0, 0, 0, .5, 1, 1, 1)]
        rr = [.098, .09, .068, .062, .057, .056, .058]
        lg = P.tube(f'drv_leg{s}', pal['trousers'], pts, rr, sides=10, up=ups, subdiv=1, cap_round=.3)

        def folds(g, s=s):
            x, y, z = g
            d = .0035 * math.sin(z * 80 + x * 30) * P.smooth(-.05, -.25, z) * (y > .5)
            d += .003 * math.sin(y * 90) * P.smooth(.25, .12, y)
            return d
        P.displace(lg, folds)
        parts.append(lg)
        parts += P.chappal(f'drv_ft{s}', pal, (s * .12, .09, -.44), (s * .08, 0, -1), floor=.006)
    return parts, h


# ------------------------------------------------------------------ scene

def main():
    bl.reset(threads=2)
    bl.world(color=(.010, .014, .026), strength=1.0)
    mp, mh = build_mum()
    dp, dh = build_driver()
    mum = P.join_person(mp, 'mum', 'mum', MUM_AT, offset=MUM_AT)
    drv = P.join_person(dp, 'driver', 'driver', DRV_AT, offset=DRV_AT)
    print('[tris] mum', P.tris(mum), 'driver', P.tris(drv), flush=True)
    # ---- bake-only cabin occluders (same boxes as world.js carBuild)
    seat = bl.material('occ_seat', color=(.035, .03, .026), kind='vc')
    trim = bl.material('occ_trim', color=(.05, .048, .045), kind='vc')
    for x in (-1, 1):
        P.occluder(f'occ_cush{x}', (x * .483, .631, -.28), (.64, .16, .575), seat)
        P.occluder(f'occ_back{x}', (x * .483, .92, .140), (.658, .641, .177), seat, rot=(-.14, 0, 0))
        P.occluder(f'occ_head{x}', (x * .48, 1.211, .169), (.32, .19, .15), seat)
        P.occluder(f'occ_rear{x}', (x * .478, .628, 1.19), (.83, .22, .73), seat)
        P.occluder(f'occ_door{x}', (x * .974, .677, .16), (.056, .48, 2.96), trim)
        P.occluder(f'occ_pillar{x}', (x * .91, 1.55, -1.1), (.08, 1.3, .1), trim, rot=(-.33, 0, 0))
    P.occluder('occ_roof', (0, 2.2, 0), (1.95, .08, 3.6), trim)
    P.occluder('occ_floor', (0, .23, 0), (1.95, .04, 4.4), trim)
    P.occluder('occ_dash', (0, .922, -1.215), (1.84, .225, .409), trim)
    P.bake_only_ring('occ_wheel_rim', (.486, 1.116, -.854), .183, .027, rot=(-.32, 0, 0)).data.materials.append(trim)
    P.occluder('occ_wheel_hub', (.486, 1.115, -.853), (.10, .10, .04), trim, rot=(-.32, 0, 0))
    # ---- light rig: dim warm dome light above-front, faint cool light through the windows
    bl.point((0, 2.06, -.62), color=(1.0, .72, .42), power=float(os.environ.get('CP', 13)), radius=.05, name='cabin_dome')
    for x in (-1, 1):
        bl.area((x * 1.35, 1.6, -.25), (1.4, .6), (0, 1.35, -.25), color=(.5, .6, .85), power=float(os.environ.get('WP', 12)), name=f'window{x}')
    bl.area((0, 1.65, -1.7), (1.6, .6), (0, 1.3, 0), color=(.45, .55, .8), power=5, name='windshield')
    bl.area((0, 1.75, 1.9), (1.4, .5), (0, 1.3, 0), color=(.45, .55, .8), power=9, name='rear_window')
    if os.environ.get('QA') == '1':
        import bpy
        qw = P.bake_only_ring('qa_wheel', (.486, 1.116, -.854), .183, .027, rot=(-.32, 0, 0))
        for who, at, out in (('mum', MUM_AT, -1), ('driver', DRV_AT, 1)):
            c = Vector(at) + Vector((0, .8, 0))
            other = 'driver' if who == 'mum' else 'mum'
            views = {'front': (c + Vector((0, .15, -1.7)), c), 'side': (c + Vector((out * 1.7, .1, -.1)), c),
                     'inner': (c + Vector((-out * 1.7, .1, -.1)), c), 'back': (c + Vector((0, .45, 1.6)), c + Vector((0, .1, 0)))}
            for v, (e, l) in views.items():
                P.qa_render(os.path.join(PREV, f'char_qa_{who}_{v}.png'), tuple(e), tuple(l), hide=(other,), lens=35)
            P.qa_render(os.path.join(PREV, f'char_qa_{who}_headback.png'), tuple(c + Vector((out * .25, .55, .6))),
                        tuple(c + Vector((0, .42, 0))), hide=(other,), lens=45, res=(540, 540))
        P.qa_render(os.path.join(PREV, 'char_qa_driver_hands.png'), (.75, 1.45, -.2), (.486, 1.12, -.80), hide=('mum',), lens=40, res=(540, 540))
        P.qa_render(os.path.join(PREV, 'char_qa_driver_hands2.png'), (.30, 1.25, -1.45), (.486, 1.1, -.80), hide=('mum',), lens=40, res=(540, 540))
        P.qa_render(os.path.join(PREV, 'char_qa_mum_hands.png'), (-.30, 1.35, -1.05), (-.48, .9, -.47), hide=('driver',), lens=40, res=(540, 540))
        bpy.data.objects.remove(qw)
    if os.environ.get('NOPREV') != '1':
        bl.preview(os.path.join(PREV, 'characters_2.png'), (-.055, 1.58, .78), (0, 1.22, -.6), lens=19)
        bl.preview(os.path.join(PREV, 'characters_4.png'), (-.20, 1.56, .62), (-.47, 1.3, -.32), lens=30, res=(540, 540))
        if os.environ.get('DBG') == '1':
            bl.preview(os.path.join(PREV, 'dbg_drv.png'), (.25, 1.56, .62), (.47, 1.33, -.32), lens=30, res=(540, 540))
        if os.environ.get('SIDE') == '1':
            for o in bpy_objects():
                if o.name.startswith('occ_door') or o.name.startswith('occ_pillar'):
                    o.hide_render = True
            bl.preview(os.path.join(PREV, 'dbg_side.png'), (2.6, 1.3, -.6), (0, 1.0, -.5), lens=30, res=(720, 540))
            bl.preview(os.path.join(PREV, 'dbg_front.png'), (.3, 1.25, -1.9), (0, 1.0, -.3), lens=24, res=(720, 540))
            for o in bpy_objects():
                o.hide_render = False
    if os.environ.get('NOBAKE') == '1':
        return
    bl.bake_and_export('characters_car')


def bpy_objects():
    import bpy
    return list(bpy.context.scene.objects)


main()
