"""landscape_road: everything outside the compound for z > 8.45 (the drive in).

Muddy rutted track with puddles, verges + ditches, fields to |x|=35, roadside trees,
palms, bananas, bushes, grass, wooden electricity poles with sagging wires, the street
lamp on the z=14 pole, a second bulb lamp at z=44, a broken bullock cart, a milestone,
and tree-line silhouettes at the fog limit.
Zone: streams with the road (load while z > ~-2).  No dyn nodes.
"""
import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..')); import bl
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import math
import numpy as np
from mathutils import Vector
import landscape_lib as L

R = np.random.default_rng(1401)
gh = L.ground_h
Z0, Z1 = L.SEAM_Z, 62.0


def materials(atlas, line):
    M = {}
    M['mud'] = bl.material('ls_mud', 'mud', meters=3.0, kind='lm')
    M['verge'] = bl.material('ls_verge', 'ls_verge', meters=3.0, kind='lm')
    M['grass'] = bl.material('ls_grass', 'grass', meters=4.0, kind='lm')
    M['bark'] = bl.material('ls_bark', 'ls_bark', meters=1.6, kind='vc')
    M['wood'] = bl.material('ls_wood', 'wood_dark', meters=1.2, kind='vc')
    M['iron'] = bl.material('ls_iron', 'iron', meters=.6, kind='vc')
    M['leaf'] = L.leaf_material('ls_leaves', atlas)
    M['line'] = L.leaf_material('ls_treeline', line)
    M['stone'] = bl.material('ls_stone', color=(.62, .6, .55), kind='vc')
    M['saffron'] = bl.material('ls_saffron', color=(.72, .36, .1), kind='vc')
    M['wire'] = bl.material('ls_wire', color=(.05, .05, .05), kind='vc')
    M['puddle'] = bl.material('ls_puddle', emit=(.007, .012, .019), strength=1.0)
    M['puddle_warm'] = bl.material('ls_puddle_warm', emit=(.04, .024, .012), strength=1.0)
    M['lamp'] = bl.material('ls_lamp_glass', emit=(1.0, .62, .3), strength=5.0)
    M['bulb'] = bl.material('ls_bulb', emit=(1.0, .78, .5), strength=9.0)
    return M


# ---------------------------------------------------------------- ground
def ground(M):
    def road_h(x, z):
        return gh(x, z)

    def verge_h(x, z):
        return gh(x, z) - .025 * (1 - L.sstep(2.55, 2.85, abs(x)))

    def field_h(x, z):
        return gh(x, z) - .035 * (1 - L.sstep(5.3, 6.6, abs(x)))
    nz = int(round((Z1 - Z0) / .4))
    bl.grid('road', M['mud'], -2.6, Z0, 2.6, Z1, 26, nz, height=road_h, lm='ground')
    for s in (-1, 1):
        a, b = sorted((s * 2.3, s * 5.4))
        bl.grid(f'verge{s}', M['verge'], a, Z0, b, Z1, 8, nz // 2, height=verge_h, lm='ground')
        a, b = sorted((s * 5.0, s * 35.0))
        bl.grid(f'field{s}', M['grass'], a, Z0, b, Z1, 15, 27, height=field_h, lm='ground')


def puddles(M):
    acc = L.Acc('puddles', M['puddle'])
    warm = L.Acc('puddles_warm', M['puddle_warm'])

    def flat(a, x, z, w, l, fill=.01, channel=False):
        """10-gon of water filled `fill` above the lowest ground inside it (never above its
        rim), so the shoreline is mostly the terrain contour (ground hides the edges)."""
        pts = []
        for k in range(10):
            ang = k * math.pi / 5 + R.uniform(-.12, .12)
            pts.append((x + math.cos(ang) * w * R.uniform(.9, 1.1), z + math.sin(ang) * l * R.uniform(.9, 1.1)))
        rim = min(gh(px, pz) for px, pz in pts)
        bottom = min(gh(x + dx * w, z + dz * l) for dx in (-.5, 0, .5) for dz in (-.5, 0, .5))
        lvl = bottom + fill if channel else min(bottom + fill, rim - .004)
        if lvl - bottom < .004:
            return False
        a.add([(px, lvl, pz) for px, pz in pts], [tuple(range(10))])
        return True
    for (px, pz, pw, pl, pd) in L.POTHOLES:
        x = L.road_center(pz) + px
        a = warm if abs(pz - 14) < 4.5 else acc
        flat(a, x, pz, pw * 1.2, pl * 1.2, fill=pd * R.uniform(.4, .7))
    # long thin puddles lying in the wheel ruts
    z = Z0 + 1.6
    while z < Z1 - 2:
        ln = R.uniform(.6, 2.6)
        for side in (-1, 1):
            if R.uniform() < .55:
                zc = z + R.uniform(0, 1.5)
                x = L.road_center(zc) + side * .72
                a = warm if abs(zc - 14) < 4.5 else acc
                flat(a, x, zc, .26, ln / 2, fill=R.uniform(.01, .02), channel=True)
        z += ln + R.uniform(.8, 3.5)
    # standing water in the roadside ditches
    for side in (-1, 1):
        z = 19.5
        while z < Z1 - 1:
            ln = R.uniform(2.5, 6)
            zc = z + ln / 2
            x = L.road_center(zc) + side * 3.6
            flat(acc, x, zc, .75, ln / 2, fill=R.uniform(.06, .11), channel=True)
            z += ln + R.uniform(1.5, 5)
    acc.build()
    warm.build()


# ---------------------------------------------------------------- poles, wires, lamps
POLES = [14.0, 29.0, 44.0, 59.0]
PX = -3.1


def pole_top(z):
    return Vector((PX - .14, gh(PX, z) + 5.6, z))


def catenary(acc, a, b, sag, n=12, r=.011):
    a, b = Vector(a), Vector(b)
    pts = []
    for i in range(n + 1):
        t = i / n
        p = a.lerp(b, t)
        p.y -= sag * 4 * t * (1 - t)
        pts.append(p)
    acc.tube(pts, r, sides=3, cap_end=False)


def poles(M):
    wood = L.Acc('poles', M['wood'])
    wood.step = .4
    iron = L.Acc('pole_iron', M['iron'])
    stone = L.Acc('insulators', M['stone'])
    wire = L.Acc('wires', M['wire'])
    glass = L.Acc('lamp_glass', M['lamp'])
    bulb = L.Acc('lamp_bulb', M['bulb'])
    arms = {}
    for z in POLES:
        y0 = gh(PX, z)
        top = pole_top(z)
        wood.tube([(PX, y0 - .4, z), (PX - .07, y0 + 2.8, z), tuple(top)], [.12, .105, .085], sides=8)
        ay = y0 + 4.95
        ax = PX - .14 * 4.95 / 5.6
        wood.box((ax, ay, z), (1.05, .09, .1))
        for dx in (-.24, .24):          # angle braces
            wood.tube([(ax + dx * 1.7, ay - .02, z), (ax, ay - .45, z)], .025, sides=4)
        pts = []
        for dx in (-.42, .42):
            stone.tube([(ax + dx, ay + .045, z), (ax + dx, ay + .1, z), (ax + dx, ay + .14, z)], [.03, .04, .02], sides=6)
            pts.append(Vector((ax + dx, ay + .14, z)))
        stone.tube([top + Vector((0, -.05, 0)), top + Vector((0, .08, 0))], .035, sides=6)
        pts.append(top + Vector((0, .08, 0)))
        arms[z] = pts
    for z0, z1 in zip(POLES[:-1], POLES[1:]):
        for a, b in zip(arms[z0], arms[z1]):
            catenary(wire, a, b, R.uniform(.5, .7))
    # service drop from the z=14 pole to the house (upper front wall, left side)
    catenary(wire, arms[14.0][0], (-4.6, 4.95, .14), .45, n=16)
    wood.box((-4.6, 4.95, .2), (.12, .12, .12))      # little wall bracket at the end
    # stay (guy) wire on the terminal pole
    tp = pole_top(14.0)
    wire.tube([tp + Vector((0, -.3, 0)), (PX - .2, gh(PX, 11.4) + .1, 11.4)], .009, sides=3, cap_end=False)
    wood.box((PX - .2, gh(PX, 11.4) + .05, 11.4), (.12, .1, .12))

    # --- street lamp on the z=14 pole: iron bracket + lantern (glass is a glow)
    z = 14.0
    lx, ly = -2.86, 3.48
    iron.tube([(-3.06, 3.98, z), (-2.95, 3.99, z), (lx, 3.93, z), (lx, 3.78, z)], .014, sides=4)
    iron.tube([(-3.06, 3.62, z), (-2.95, 3.85, z)], .01, sides=3)
    s = .72
    iron.box((lx, ly - .18 * s, z), (.23 * s, .068 * s, .23 * s))
    iron.box((lx, ly + .135 * s, z), (.22 * s, .044 * s, .22 * s))
    iron.tube([(lx, ly + .155 * s, z), (lx, ly + .25 * s, z), (lx, ly + .3 * s, z)], [.12 * s, .07 * s, .015], sides=4)
    iron.tube([(lx, ly + .29 * s, z), (lx, 3.78, z)], .012, sides=4)
    for i in (-1, 1):
        for j in (-1, 1):
            iron.box((lx + i * .088 * s, ly - .015 * s, z + j * .088 * s), (.012 * s, .31 * s, .012 * s))
    glass.box((lx, ly - .025 * s, z), (.17 * s, .268 * s, .17 * s))
    # --- second, plainer lamp at z=44: bare bulb under a tin shade
    z = 44.0
    y0 = gh(PX, z)
    by = y0 + 4.25
    iron.tube([(PX - .1, by + .25, z), (-2.75, by + .26, z), (-2.52, by + .12, z)], .016, sides=4)
    iron.tube([(-2.52, by + .12, z), (-2.52, by + .04, z), (-2.52, by - .06, z)], [.03, .12, .2], sides=8, cap_end=False)
    bulb.box((-2.52, by - .07, z), (.06, .08, .06))
    for o in (wood, iron, stone, wire, glass, bulb):
        o.build()
    return [(-2.86, 3.3, 14.0), (-2.52, by - .12, 44.0)]


# ---------------------------------------------------------------- props
def cart(M, cx, z0, yaw):
    wood = L.Acc('cart', M['wood'])
    iron = L.Acc('cart_iron', M['iron'])
    c, s = math.cos(yaw), math.sin(yaw)
    base = gh(cx, z0)

    def P(x, dz, dy=0.0):
        y = .49 + .527 * x - .15 * dz + dy
        return (cx + x * c - dz * s, base + y, z0 + x * s + dz * c)

    for sx in (-1, 1):
        wood.tube([P(sx * .55, -1.25), P(sx * .3, .9), P(sx * .1, 2.6)], .05, sides=5)
    for k in range(10):
        dz = -1.05 + k * .2
        if k in (3, 7):
            continue                          # missing planks
        wood.tube([P(-.55, dz, .05), P(.55, dz, .05)], .04, sides=4)
    for sx in (-1, 1):
        stk = [-1.1, -.8, -.5, -.2, .1, .4, .7]
        for dz in stk:
            if sx < 0 and dz in (-.5, .4):
                continue
            hgt = .5 if not (sx > 0 and dz == .1) else .22
            wood.tube([P(sx * .55, dz, .03), P(sx * .55, dz, hgt)], .022, sides=4)
        wood.tube([P(sx * .55, -1.1, .5), P(sx * .55, .7, .5)], .028, sides=4)
    wood.tube([P(-.62, 2.45, .05), P(.62, 2.45, .05)], .055, sides=5)   # yoke on the ground
    # axle and the remaining (right) wheel
    hub = Vector(P(.85, 0)) + Vector((0, .0, 0))
    hub.y = base + .7
    ax = Vector((c, 0, s))
    wood.tube([Vector(P(-.6, 0, -.1)), hub - ax * .06], .05, sides=5)

    def wheel(center, n_ax, rad=.7):
        n_ax = Vector(n_ax).normalized()
        a = Vector((0, 1, 0)) if abs(n_ax.y) < .9 else Vector((1, 0, 0))
        e1 = n_ax.cross(a).normalized()
        e2 = n_ax.cross(e1).normalized()
        ring = [center + (e1 * math.cos(t) + e2 * math.sin(t)) * rad for t in np.linspace(0, 2 * math.pi, 15)]
        wood.tube(ring, .05, sides=4, cap_end=False)
        ring2 = [center + (e1 * math.cos(t) + e2 * math.sin(t)) * (rad + .045) for t in np.linspace(0, 2 * math.pi, 15)]
        iron.tube(ring2, .022, sides=3, cap_end=False)
        for k in range(8):
            t = k * math.pi / 4 + .2
            if k == 5:
                continue                          # one broken spoke
            wood.tube([center, center + (e1 * math.cos(t) + e2 * math.sin(t)) * rad], .025, sides=4)
        wood.tube([center - n_ax * .16, center + n_ax * .16], .11, sides=8)
    wheel(hub, ax)
    lw = Vector((cx - 1.9 * c - .7 * s, 0, z0 - 1.9 * s + .7 * c))
    lw.y = gh(lw.x, lw.z) + .07
    wheel(lw, (.15, 1, .1))
    # a couple of loose planks in the grass
    for k in range(2):
        p = Vector((cx + R.uniform(-1.5, 1.5), 0, z0 + R.uniform(1, 2.5)))
        p.y = gh(p.x, p.z) + .03
        a = R.uniform(0, math.pi)
        d = Vector((math.cos(a), .03, math.sin(a))) * .55
        wood.tube([p - d, p + d], .04, sides=4)
    wood.build()
    iron.build()


def fence(M):
    """Leaning wooden stakes with two strands of slack wire along a field edge."""
    wood = L.Acc('fence', M['wood'])
    wire = L.Acc('fence_wire', M['wire'])
    for side, z0, z1 in ((1, 30.0, 49.0), (-1, 49.5, 61.0)):
        prev = None
        z = z0
        while z < z1:
            x = L.road_center(z) + side * 5.3 + R.normal(0, .06)
            y = gh(x, z)
            h = R.uniform(1.0, 1.3)
            top = (x + R.normal(0, .07), y + h, z + R.normal(0, .05))
            wood.tube([(x, y - .2, z), top], [.045, .035], sides=4)
            if prev is not None and R.uniform() > .12:
                for f in (.45, .85):
                    a = Vector(prev[0]).lerp(Vector(prev[1]), f)
                    b = Vector((x, y - .2, z)).lerp(Vector(top), f)
                    catenary(wire, a, b, R.uniform(.03, .12), n=4, r=.006)
            prev = ((x, y - .2, z), top)
            z += R.uniform(2.2, 2.8)
    wood.build()
    wire.build()


def milestone(M, x, z):
    st = L.Acc('milestone', M['stone'])
    top = L.Acc('milestone_top', M['saffron'])
    y = gh(x, z)
    st.box((x, y + .22, z), (.16, .6, .44), rot=(0, 0, .04))
    top.tube([(x - .085, y + .52, z), (x + .085, y + .52, z)], .22, sides=12)
    st.box((x, y - .02, z), (.26, .1, .56))
    st.build()
    top.build()


# ---------------------------------------------------------------- vegetation
def vegetation(M):
    leaves = L.Acc('leaves', M['leaf'], custom_uv=True)
    trunks = L.Acc('trunks', M['bark'])
    trunks.step = .8
    big = [('mango', -4.5, 11.4, 1.08), ('neem', 5.5, 10.3, 1.1),
           ('rain', -7.2, 22.5, 1.0), ('mango', 6.6, 26.0, .95), ('neem', -5.9, 34.6, 1.0),
           ('rain', 7.4, 39.5, 1.05), ('mango', -6.6, 45.5, 1.0), ('neem', 6.9, 51.5, 1.0),
           ('rain', -7.6, 57.5, 1.0),
           ('rain', 15, 18, 1.1), ('mango', -13.5, 27, 1.0), ('neem', 15.5, 33, .95),
           ('tamarind', -16.5, 13.5, .85), ('mango', 13, 47, 1.0), ('neem', -14.5, 52, 1.0)]
    for i, (k, x, z, s) in enumerate(big):
        L.tree(k, x, z, s, 100 + i, M['bark'], leaves, y0=gh(x, z), subdiv=1)
    # cheap distant trees
    n = 0
    while n < 24:
        x = R.choice([-1, 1]) * R.uniform(19, 33)
        z = R.uniform(10, 63)
        L.far_tree(trunks, leaves, x, z, R.uniform(.9, 1.4), 300 + n, y0=gh(x, z), key=R.choice(['broad', 'fine']))
        n += 1
    # palms
    for i, (x, z, h) in enumerate([(9.8, 13.5, 10.5), (-10.4, 18.5, 11.5), (11.5, 29, 12), (-11.2, 38, 10),
                                   (10.8, 52, 11), (-10, 47.5, 12.5), (-17.5, 30, 11), (18, 41.5, 12.5),
                                   (-21, 20, 11), (22, 57, 12)]):
        L.palm(trunks, leaves, x, z, h, 400 + i, 'coconut', y0=gh(x, z), nuts=trunks)
    for i, (x, z, h) in enumerate([(8.3, 21.0, 8.2), (9.0, 22.2, 9.0), (7.8, 22.8, 7.4), (-9.4, 60, 8.6)]):
        L.palm(trunks, leaves, x, z, h, 450 + i, 'areca', y0=gh(x, z))
    # bananas
    stems = trunks
    for i, (x, z) in enumerate([(-10.2, 10.9), (-11.1, 12.1), (-9.9, 13.3), (-11.6, 10.4),
                                (8.6, 35.0), (9.4, 36.2), (8.2, 36.9), (-8.6, 41.0), (-9.3, 42.3),
                                (7.4, 57.0), (8.2, 58.1), (-12.5, 24.5), (-13.3, 25.4)]):
        L.banana(stems, leaves, x, z, 500 + i, y0=gh(x, z))
    # bushes along the verges and field edges
    k = 0
    while k < 44:
        z = R.uniform(9, 61)
        u = R.choice([-1, 1]) * R.uniform(4.2, 8.5)
        x = L.road_center(z) + u
        if z < 15.6 and abs(x) < 9.3:
            continue
        L.bush(leaves, x, z, R.uniform(.7, 1.6), 600 + k, y0=gh(x, z), key=R.choice(['bush', 'bush', 'broad']))
        k += 1
    for k in range(14):
        x, z = R.choice([-1, 1]) * R.uniform(10, 30), R.uniform(10, 62)
        L.bush(leaves, x, z, R.uniform(1.0, 2.0), 700 + k, y0=gh(x, z))
    # grass clumps
    k = 0
    while k < 620:
        z = R.uniform(8.7, 61.5)
        x = R.uniform(-24, 24) if R.uniform() < .7 else L.road_center(z) + R.choice([-1, 1]) * R.uniform(1.9, 4.4)
        u = x - L.road_center(z)
        h = R.uniform(.4, 1.0)
        if abs(u) < 1.95:
            if abs(u) > .25 or R.uniform() > .25:
                continue
            h = R.uniform(.18, .3)                   # tufts on the centre hump
        if 1.4 < x < 4.4 and 12.0 < z < 18.0:
            continue                                 # where the car parks
        if abs(abs(u) - 3.6) < .5 and z > 18:
            h *= 1.3
        L.grass_clump(leaves, x, z, h, 800 + k, y0=gh(x, z))
        k += 1
    # distant tree-line silhouettes at the fog limit
    tl = L.Acc('treeline', M['line'], custom_uv=True)
    L.treeline(tl, None, (-36, 66), (36, 66), 13, y0=gh(0, 62) - .6, segs=6)
    for s in (-1, 1):
        L.treeline(tl, None, (s * 34.5, 8.6), (s * 34.5, 66), 12, y0=-.2, segs=8, u0=.37 if s > 0 else .71)
    for o in (leaves, trunks, tl):
        o.build()


def lights(lamps):
    L.base_lights()
    # same street-lamp light as exterior.py so both bakes agree
    bl.point(lamps[0], (1, .55, .25), 160, .1, 'street_lamp')
    bl.point(lamps[1], (1, .7, .4), 90, .06, 'bulb_lamp_44')
    # house front lights (spill is mostly blocked by the compound proxy, kept for consistency)
    bl.point((-1.07, 2.22, .62), (1, .6, .28), 55, .05, 'door_lamp')
    bl.point((4.2, 2.33, .6), (1, .6, .28), 30, .05, 'side_lamp')


if __name__ == '__main__':
    bl.reset(threads=2)
    L.setup_render()
    atlas, line = L.make_textures()
    M = materials(atlas, line)
    ground(M)
    puddles(M)
    lamps = poles(M)
    cart(M, 6.1, 27.2, .5)
    milestone(M, L.road_center(36.5) + 2.95, 36.5)
    fence(M)
    vegetation(M)
    L.proxies()
    lights(lamps)
    n, per = L.tri_count()
    print('[tris]', n, per, flush=True)
    if os.environ.get('PREVIEW', '1') == '1':
        L.preview('landscape_road_1', (0, 1.58, 40), (0, 1.3, 20), lens=22)
        L.preview('landscape_road_2', (0, 1.62, 9), (0, 1.5, 30), lens=22)
        if os.environ.get('WIDE'):
            L.preview('landscape_road_3', (.6, 4.2, 12.5), (0, .6, 34), lens=22, res=(960, 540))
    if os.environ.get('BAKE', '1') == '1':
        bl.bake_and_export('landscape_road', lm_size={'ground': 1024}, samples=None if bl.QUICK else 128)
