"""landscape_house (HD pass): everything around the compound that isn't the compound or the house.

Ground z in [-35, 8.45], |x| <= 35 minus the walled yard (x in [-9.4, 9.4], z in [0.3, 8.45])
and the house footprint (x in [-8.3, 8.3], z in [-12.7, 0.3]); big trees framing the house
(tamarinds, banyan, mango, neem, rain tree), coconut / areca palms rising above the roof,
banana groves, bushes along the outside of the compound walls, grass, tree-line silhouettes.
Ground: photo-scanned composite field (wet grass, mud and leaf-litter patches, normal + roughness).
Trunks: bark PBR; palms: ringed palm bark. HD-only extras (hidden by the game in LIGHT): denser
canopy cards, twigs, dead palm fronds, more grass, weeds along the walls, leaf litter, stones.
Zone: streams with the yard/house (load while z < ~16).  No dyn nodes.
"""
import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..')); import bl
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import math
import numpy as np
import landscape_lib as L

R = np.random.default_rng(1938)
gh = L.ground_h


def materials(atlas, line):
    M = {}
    M['road'], M['field'] = L.ground_materials()
    M['bark'] = L.pbr_vc('ls_bark', 'bark_tree', tint=(.66, .62, .56), meters=1.3)
    M['palm'] = L.pbr_vc('ls_palmbark', 'bark_palm', tint=(.8, .76, .7), meters=1.1)
    M['rock'] = L.pbr_vc('ls_rock', 'concrete_floor_worn', tint=(.9, .85, .8), meters=.9)
    M['leaf'] = L.leaf_material('ls_leaves', atlas)
    M['line'] = L.leaf_material('ls_treeline', line)
    M['croton'] = L.leaf_material('ls_croton', L.make_croton())
    M['stem'] = bl.material('ls_banana_stem', color=(.24, .27, .14), kind='vc')
    M['pot'] = bl.material('ls_pot', color=(.42, .2, .11), kind='vc')
    M['soil'] = bl.material('ls_pot_soil', color=(.1, .08, .06), kind='vc')
    return M


def excluded(x, z, m=0.0):
    # v8: + the rear extension footprint (x -3.4..3.4, z -23.1..-12.85), see v8_patch.py / LAYOUT_V8.md
    return (abs(x) < 3.4 + m and -23.1 - m < z < -12.85 + m) or (abs(x) < 9.4 + m and .3 - m < z < L.SEAM_Z + m) or (abs(x) < 8.3 + m and -12.7 - m < z < .3 + m)


# leaf cards must stay out of the house / compound walls (exterior.py geometry)
L.FORBID[:] = [
    (-8.6, -5.2, -1, 4.5, -3.0, .5), (5.2, 8.6, -1, 4.5, -3.0, .5),          # side wings (+0.3 m)
    (-9.5, -8.95, -1, 2.4, -.2, 8.5), (8.95, 9.5, -1, 2.4, -.2, 8.5),        # compound side walls
    (-9.5, -1.1, -1, 2.4, 7.8, 8.45), (1.1, 9.5, -1, 2.4, 7.8, 8.45),        # front wall, pillars, railing
    (-5.92, 5.92, -1, 9.0, -13.05, .05),                                      # house body (back wall z=-12.75, sides x=+-5.62)
    (-8.6, 8.6, -1, 4.5, -13.05, -12.45),                                     # back wall line incl. wing backs
    (-3.4, 3.4, -1, 6.5, -23.1, -12.85),                                      # v8 rear extension + terrace
]


def ground(M):
    xs = sorted(set(np.round(np.concatenate([
        np.linspace(-35, -9.4, 18), [-8.3], np.linspace(-9.4, 9.4, 15)[1:-1], [8.3], np.linspace(9.4, 35, 18)]), 4)))
    zs = sorted(set(np.round(np.concatenate([
        np.linspace(-35, -12.7, 16), np.linspace(-12.7, .3, 11), np.linspace(.3, L.SEAM_Z, 7)]), 4)))
    nx = len(xs)
    verts = [(x, gh(x, z), z) for z in zs for x in xs]
    near, far = [], []
    for j in range(len(zs) - 1):
        for i in range(nx - 1):
            cx, cz = (xs[i] + xs[i + 1]) / 2, (zs[j] + zs[j + 1]) / 2
            if excluded(cx, cz):
                continue
            a = j * nx + i
            f = (a, a + nx, a + nx + 1, a + 1)
            (near if excluded(cx, cz, 3.2) else far).append(f)

    def compact(faces):
        used = sorted({k for f in faces for k in f})
        remap = {k: n for n, k in enumerate(used)}
        return [verts[k] for k in used], [tuple(remap[k] for k in f) for f in faces]
    v, f = compact(near + far)
    ob = bl.mesh('ground', M['field'], v, f, lm='ground')
    for p in ob.data.polygons:
        p.use_smooth = True


def vegetation(M):
    leaves = L.Acc('leaves', M['leaf'], custom_uv=True)
    hd = L.Acc('leaves_hd', M['leaf'], custom_uv=True, hd=True)
    trunks = L.Acc('trunks', M['bark'])
    trunks.step = .8
    twigs = L.Acc('twigs_hd', M['bark'], hd=True)
    palms = L.Acc('palms', M['palm'])
    stems = L.Acc('banana_stems', M['stem'])
    rocks = L.Acc('rocks_hd', M['rock'], hd=True)
    big = [('tamarind', -8.0, -18.5, 1.25), ('tamarind', 10.0, -21.0, 1.1), ('banyan', -17.0, -6.5, 1.15),
           ('mango', 14.0, -2.5, 1.0), ('neem', -13.5, 3.5, 1.0), ('rain', 2.5, -27.5, 1.2),
           ('neem', 16.0, 6.0, .95), ('mango', -21, -18, 1.0), ('neem', 20, -12, 1.0)]
    for i, (k, x, z, s) in enumerate(big):
        near = math.hypot(x, z) < 19
        L.tree(k, x, z, s, 1100 + i, M['bark'], leaves, y0=gh(x, z), subdiv=1, hd=hd, twigs=twigs if near else None)
        for j in range(8 if near else 3):
            a, rr = R.uniform(0, 2 * math.pi), R.uniform(.6, 3.5)
            lx, lz = x + math.cos(a) * rr, z + math.sin(a) * rr
            if not excluded(lx, lz, .6):
                L.litter(hd, lx, lz, R.uniform(1.2, 2.2), 3100 + i * 20 + j, gh=gh)
    n = 0
    while n < 26:
        x, z = R.uniform(-33, 33), R.uniform(-33, 7)
        if math.hypot(x, z + 4) < 19 or (abs(x) < 23 and z > -25):
            continue
        L.far_tree(trunks, leaves, x, z, R.uniform(.9, 1.4), 1300 + n, y0=gh(x, z), key=R.choice(['broad', 'fine']), hd=hd)
        n += 1
    # coconut palms that rise above the roof line (ridge ~7.6 m) and frame the silhouette
    for i, (x, z, h) in enumerate([(-6.9, -14.6, 12.5), (10.3, -9.0, 11.5), (-10.7, -2.6, 12.2),
                                   (11.4, 1.6, 10.6), (-12.4, -11.5, 13.0), (7.5, -17.5, 12.0),
                                   (-14.5, 7.2, 10.5)]):
        L.palm(palms, leaves, x, z, h, 1400 + i, 'coconut', y0=gh(x, z), nuts=palms, hd=hd)
    for i, (x, z, h) in enumerate([(13.2, -14.0, 9.0), (14.0, -15.1, 8.0), (12.6, -15.9, 9.6), (-11.5, -16.5, 8.4)]):
        L.palm(palms, leaves, x, z, h, 1450 + i, 'areca', y0=gh(x, z), hd=hd)
    for i, (x, z) in enumerate([(-11.2, -4.6), (-12.1, -5.6), (-11.0, -6.6), (-12.4, -4.0),
                                (10.8, -6.2), (11.6, -7.1), (10.6, -7.9), (-10.6, 1.4), (12.0, 5.0)]):
        L.banana(stems, leaves, x, z, 1500 + i, y0=gh(x, z), hd=hd)
    # bushes hugging the outside of the compound walls and the back of the house
    spots = []
    for s in (-1, 1):
        for z in np.linspace(.8, 7.9, 6):
            spots.append((s * R.uniform(10.5, 11.0), z + R.uniform(-.4, .4), R.uniform(.9, 1.3)))
        for z in np.linspace(-11.8, -.5, 6):
            spots.append((s * R.uniform(10.2, 10.8), z + R.uniform(-.5, .5), R.uniform(.8, 1.2)))
    for x in np.linspace(-7.5, 7.5, 8):
        _b = (x + R.uniform(-.5, .5), R.uniform(-14.6, -14.2), R.uniform(.9, 1.3))
        if abs(_b[0]) > 3.6:          # v8: none inside the rear extension
            spots.append(_b)
    for k in range(18):
        x, z = R.uniform(-30, 30), R.uniform(-32, 6)
        if excluded(x, z, 1.5):
            continue
        spots.append((x, z, R.uniform(1.0, 2.0)))
    for k, (x, z, sz) in enumerate(spots):
        L.bush(leaves, x, z, sz, 1600 + k, y0=gh(x, z), key=R.choice(['bush', 'bush', 'broad']), hd=hd)
    k = 0
    while k < 300:
        x, z = R.uniform(-26, 26), R.uniform(-30, 8.3)
        if excluded(x, z, .35):
            continue
        L.grass_clump(leaves, x, z, R.uniform(.4, 1.0), 1800 + k, y0=gh(x, z))
        k += 1
    rl = np.random.default_rng(79)          # more grass around the compound (both tiers)
    k = 0
    while k < 320:
        x, z = rl.uniform(-18, 18), rl.uniform(-22, 8.3)
        if excluded(x, z, .35):
            continue
        L.grass_clump(leaves, x, z, rl.uniform(.4, 1.0), 1900 + k, y0=gh(x, z))
        k += 1
    # HD: more grass (denser close to the compound), weeds hugging the outside of the walls, stones
    rh = np.random.default_rng(78)
    k = 0
    while k < 1800:
        if rh.uniform() < .5:
            x, z = rh.uniform(-16, 16), rh.uniform(-20, 8.3)
        else:
            x, z = rh.uniform(-28, 28), rh.uniform(-32, 8.3)
        if excluded(x, z, .35):
            continue
        L.grass_clump(hd, x, z, rh.uniform(.35, .95), 7000 + k, y0=gh(x, z), n=3 if math.hypot(x, z) < 18 else 2)
        k += 1
    for k in range(160):
        side = rh.integers(4)
        if side < 2:
            x, z = (1 if side else -1) * rh.uniform(9.6, 10.2), rh.uniform(-12.4, 8.3)
            ang = math.pi / 2
        elif side == 2:
            x, z = rh.uniform(-8.6, 8.6), rh.uniform(-13.4, -12.95)
            ang = 0.0
        else:
            x, z = rh.choice([-1, 1]) * rh.uniform(9.6, 25), rh.uniform(8.0, 8.35)
            ang = 0.0
        if excluded(x, z, .15):
            continue
        L.weeds(hd, x, z, rh.uniform(.7, 1.4), rh.uniform(.25, .5), ang + rh.normal(0, .2), 7600 + k, y0=gh(x, z))
    for k in range(120):
        x, z = rh.uniform(-20, 20), rh.uniform(-25, 8.3)
        if excluded(x, z, .3):
            continue
        sz = rh.uniform(.04, .12)
        L.rock(rocks, rh, x, gh(x, z) + sz * .2, z, sz)
    tl = L.Acc('treeline', M['line'], custom_uv=True)
    L.treeline(tl, None, (-36, -34.5), (36, -34.5), 13, y0=-.2, segs=6, u0=.2)
    L.treeline(tl, None, (-44, -41), (44, -41), 19, y0=-.2, segs=6, u0=.66)
    for s in (-1, 1):
        L.treeline(tl, None, (s * 34.5, -34.5), (s * 34.5, L.SEAM_Z + .2), 12, y0=-.2, segs=8, u0=.5 if s > 0 else .9)
        L.treeline(tl, None, (s * 41, -41), (s * 41, 4), 18, y0=-.2, segs=8, u0=.29 if s > 0 else .81)
    for o in (leaves, hd, trunks, twigs, palms, stems, rocks, tl):
        o.build()


# ---------------------------------------------------------------- inside the walled yard
BLOCKERS = []     # (name, x, z, radius) for game collision


def yard_plants(M):
    """Plants inside the compound (yard zone). The yard ground itself belongs to exterior.py;
    everything here sits on y~0. Keeps clear of the path, veranda, tulsi, clothes line, Dad."""
    leaves = L.Acc('yard_leaves', M['leaf'], custom_uv=True)
    croton = L.Acc('yard_croton', M['croton'], custom_uv=True)
    hd = L.Acc('yard_leaves_hd', M['leaf'], custom_uv=True, hd=True)
    stems = L.Acc('yard_stems', M['stem'])
    stems.step = .4
    ypalm = L.Acc('yard_palm', M['palm'])
    twigs = L.Acc('yard_twigs_hd', M['bark'], hd=True)
    pot = L.Acc('yard_pots', M['pot'])
    pot.step = .12
    soil = L.Acc('yard_soil', M['soil'])
    r = np.random.default_rng(716)

    def clear(x, z, m=0.0):
        if not (-9.0 + m < x < 9.0 - m and .6 + m < z < 7.8 - m):
            return False
        if abs(x) < 1.9 + m and 2.6 - m < z < 8.2:
            return False
        if abs(x) < 5.9 + m and z < 2.75 + m:
            return False
        if math.hypot(x + 4.3, z - 5.4) < .8 + m:
            return False
        if 4.4 - m < x < 8.5 + m and 3.6 - m < z < 4.4 + m:
            return False
        if math.hypot(x - 1.45, z - 1.84) < .6 + m:
            return False
        return True

    # big mango in the left-back corner, canopy spilling over the side wall
    mx, mz = -7.45, 2.1
    L.tree('mango', mx, mz, 1.05, 2201, M['bark'], leaves, y0=0.0, subdiv=1, hd=hd, twigs=twigs)
    BLOCKERS.append(('mango', mx, mz, .34))
    # young coconut palm, front-left
    px, pz = -6.4, 7.0
    L.palm(ypalm, leaves, px, pz, 6.2, 2210, 'coconut', y0=0.0, nuts=ypalm, hd=hd, frond_scale=.72)
    BLOCKERS.append(('coconut', px, pz, .3))
    # banana clump, right-back corner
    for i, (bx, bz, h) in enumerate([(8.25, 1.35, 2.4), (7.65, .95, 1.9), (8.55, 2.15, 1.7), (7.85, 1.9, 1.3)]):
        L.banana(stems, leaves, bx, bz, 2220 + i, y0=0.0, h=h, hd=hd)
        BLOCKERS.append((f'banana{i}', bx, bz, .2))
    # crotons / low shrubs along the inner side of the front wall and the side walls
    spots = [(-8.0, 6.95, .8), (-3.0, 7.0, .75), (-2.35, 7.15, .6), (3.0, 6.95, .8), (4.3, 7.05, .7),
             (6.4, 6.9, .85), (8.0, 6.95, .75), (8.05, 5.6, .8), (8.1, 6.4, .7), (-8.1, 4.3, .75), (-8.15, 5.2, .65)]
    for k, (x, z, sz) in enumerate(spots):
        if not clear(x, z):
            continue
        key = 'bush'
        if k % 3 != 2:
            rr = np.random.default_rng(2240 + k)
            L.canopy(croton, rr, (x, sz * .45, z), (sz * .85, sz * .5, sz * .85), int(8 + sz * 7), (sz * .8, sz * 1.25),
                     'all', up_bias=.6, flat=.3)
        else:
            L.bush(leaves, x, z, sz, 2240 + k, key=key, hd=hd)
    # clay pots with small plants
    for k, (x, z, h) in enumerate([(-2.3, 7.05, .42), (2.3, 7.05, .42), (-5.4, 7.2, .5), (5.4, 7.25, .36),
                                   (8.6, 2.9, .45), (-2.4, 3.05, .38)]):
        if not clear(x, z):
            continue
        rad = h * .55
        pot.tube([(x, -.02, z), (x, .03, z), (x, h * .45, z), (x, h * .84, z), (x, h * .88, z), (x, h * .97, z), (x, h, z), (x, h * .98, z)],
                 [rad * .62, rad * .7, rad, rad * .88, rad * 1.04, rad * 1.06, rad * 1.0, rad * .92], sides=12, cap_end=False)
        soil.tube([(x, h * .86, z), (x, h * .87, z)], rad * .86, sides=10)
        rr = np.random.default_rng(2260 + k)
        if k % 2 == 0:
            L.canopy(croton, rr, (x, h + .22, z), (.3, .2, .3), 7, (.35, .5), 'all', up_bias=.8, flat=.4)
        else:
            L.canopy(leaves, rr, (x, h + .25, z), (.32, .22, .32), 7, (.4, .55), 'bush', up_bias=.8, flat=.4)
        BLOCKERS.append((f'pot{k}', x, z, round(rad + .03, 2)))
    # tall grass at the wall bases
    n = 0
    tries = 0
    while n < 46 and tries < 2000:
        tries += 1
        side = r.integers(3)
        if side == 0:
            x, z = r.uniform(-8.7, 8.7), r.uniform(7.3, 7.55)
        else:
            x, z = (1 if side == 1 else -1) * r.uniform(8.45, 8.7), r.uniform(.7, 7.6)
        if not clear(x, z, -.25):
            continue
        L.grass_clump(leaves, x, z, r.uniform(.45, .85), 2300 + n)
        n += 1
    # HD: a second row of wall-base grass + weeds
    n = 0
    tries = 0
    rh = np.random.default_rng(717)
    while n < 70 and tries < 3000:
        tries += 1
        side = rh.integers(3)
        if side == 0:
            x, z = rh.uniform(-8.7, 8.7), rh.uniform(7.25, 7.6)
        else:
            x, z = (1 if side == 1 else -1) * rh.uniform(8.4, 8.75), rh.uniform(.7, 7.6)
        if not clear(x, z, -.25):
            continue
        if n % 3 == 0:
            L.weeds(hd, x, z, rh.uniform(.5, .9), rh.uniform(.2, .35), (0 if side == 0 else math.pi / 2) + rh.normal(0, .2), 2400 + n)
        else:
            L.grass_clump(hd, x, z, rh.uniform(.35, .7), 2400 + n)
        n += 1
    for o in (leaves, hd, croton, stems, ypalm, twigs, pot, soil):
        o.build()


def lights():
    L.base_lights()
    bl.point((0, 2.5, 1.5), (1, .6, .3), 25, .1, 'house_spill')
    bl.point((-1.07, 2.22, .62), (1, .6, .28), 55, .05, 'door_lamp')
    bl.point((4.2, 2.33, .6), (1, .6, .28), 30, .05, 'side_lamp')
    # lit windows (just outside the glass; the house proxy blocks anything behind it)
    bl.area((-3.29, 1.61, .42), (1.2, 1.4), (-3.29, 1.4, 3), (1, .55, .25), 45, 'win_g')
    bl.area((1.23, 4.6, .4), (.8, 1.0), (1.23, 4.3, 3), (1, .55, .25), 25, 'win_u')
    bl.point((-2.86, 3.3, 14.0), (1, .55, .25), 160, .1, 'street_lamp')


if __name__ == '__main__':
    bl.reset(threads=2)
    L.setup_render()
    atlas, line = L.make_textures()
    M = materials(atlas, line)
    ground(M)
    vegetation(M)
    yard_plants(M)
    print('[blockers]', BLOCKERS, flush=True)
    L.proxies()
    lights()
    n, per, nhd = L.tri_count()
    print('[tris] HD', n, 'LIGHT', n - nhd, per, flush=True)
    if os.environ.get('PREVIEW', '1') == '1':
        ctx = L.context_glb(['exterior', 'landscape_road']) if os.environ.get('CTX', '1') == '1' else []
        only = os.environ.get('ONLY', '1234')
        if '1' in only:
            L.preview('hd_house_1', (0, 1.62, 12), (0, 4.5, -6), lens=20)
        if '2' in only:
            L.preview('hd_house_2', (0, 1.62, 6), (-8.2, 1.9, 1.6), lens=20)
        if '3' in only:
            L.preview('hd_house_3', (0, 1.62, 8.0), (0, 1.5, 30), lens=22)
        if '4' in only:
            L.preview('hd_house_4', (-24, 4.0, 14), (-2, 5.0, -8), lens=22, res=(960, 540))
        L.drop(ctx)
    if os.environ.get('BAKE', '1') == '1':
        bl.bake_and_export('landscape_house', lm_size={'ground': 2048}, samples=None if bl.QUICK else 128)
