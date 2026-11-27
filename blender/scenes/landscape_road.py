"""landscape_road (HD pass): everything outside the compound for z > 8.45 (the drive in).

Rutted laterite mud track (photo-scanned composite: wet ruts, puddly patches, gravel shoulders,
grass verge) with real ruts / pothole rims in the geometry and runtime puddles, fields to |x|=35,
roadside trees (bark PBR), coconut / areca palms (ringed palm bark), torn banana leaves, bushes,
dense grass, weeds and leaf litter (HD), wooden electricity poles with porcelain insulators and
sagging wires, the street lantern on the z=14 pole, a bulb lamp at z=44, a broken bullock cart,
a painted milestone, a stake-and-wire fence, two layers of tree-line silhouettes.
Zone: streams with the road (load while z > ~-2).  No dyn nodes.
Objects tagged hd_only are decorative extras the game hides in the LIGHT tier.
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
CAR = (2.87, 14.95)          # where the car parks (keep clear of props / grass)


def materials(atlas, line):
    M = {}
    M['road'], M['field'] = L.ground_materials()
    M['bark'] = L.pbr_vc('ls_bark', 'bark_tree', tint=(.66, .62, .56), meters=1.3)
    M['palm'] = L.pbr_vc('ls_palmbark', 'bark_palm', tint=(.8, .76, .7), meters=1.1)
    M['wood_v'] = L.albedo_vc('ls_wood_pole', 'teak_wood_old', tint=(.62, .58, .54), meters=1.4, rot90=True)
    M['wood'] = L.albedo_vc('ls_wood', 'teak_wood_old', tint=(.7, .6, .5), meters=1.2)
    M['iron'] = L.pbr_vc('ls_iron', 'rusty_iron', tint=(.42, .36, .33), meters=.8)
    M['rock'] = L.pbr_vc('ls_rock', 'concrete_floor_worn', tint=(.9, .85, .8), meters=.9)
    M['leaf'] = L.leaf_material('ls_leaves', atlas)
    M['line'] = L.leaf_material('ls_treeline', line)
    M['porcelain'] = bl.material('ls_porcelain', color=(.58, .52, .44), kind='vc')
    M['stem'] = bl.material('ls_banana_stem', color=(.24, .27, .14), kind='vc')
    M['wire'] = bl.material('ls_wire', color=(.05, .05, .05), kind='vc')
    M['mile'] = bl.image_material('ls_milestone', L.HT.milestone_tex(os.path.join(L.TEX, 'ls_hd_milestone.jpg')), kind='vc', double=True)
    M['puddle'] = L.puddle_material()
    M['lamp'] = bl.material('ls_lamp_glass', emit=(1.0, .62, .3), strength=5.0)
    M['bulb'] = bl.material('ls_bulb', emit=(1.0, .78, .5), strength=9.0)
    return M


# ---------------------------------------------------------------- ground
U_COLS = [0, .16, .33, .5, .62, .72, .82, .93, 1.1, 1.35, 1.6, 1.85, 2.1, 2.35, 2.65, 2.95, 3.25, 3.6, 4.2, 5.0, 6.0]
F_COLS = [8.0, 11.0, 15.0, 20.0, 26.0, 35.0]


def _rows():
    zs, z = [Z0], Z0
    while z < Z1 - 1e-6:
        z = min(Z1, z + (.25 if z < 26 else .4 if z < 44 else .6))
        zs.append(round(z, 4))
    return zs


def _orient(verts, f):
    a, b, c = (Vector(verts[i]) for i in f[:3])
    n = (b - a).cross(c - a)
    return f if n.y >= 0 else tuple(reversed(f))


def ground(M):
    """One rutted strip (|u| <= 6 m from the wandering centre line, composite road material with
    across-the-road UVs) + coarse fields to |x| = 35 stitched to it without cracks."""
    zs = _rows()
    us = sorted({-u for u in U_COLS} | set(U_COLS))
    nu = len(us)
    verts = []
    for z in zs:
        rc = L.road_center(z)
        for u in us:
            verts.append((rc + u, gh(rc + u, z), z))
    faces = []
    for j in range(len(zs) - 1):
        for i in range(nu - 1):
            a = j * nu + i
            faces.append(_orient(verts, (a, a + nu, a + nu + 1, a + 1)))
    ob = bl.mesh('road_strip', M['road'], verts, faces, lm='ground')
    bl.set_uv(ob, lambda x, y, z: ((x - L.road_center(z)) / L.HT.ROAD_W + .5, z / L.HT.ROAD_L))
    for p in ob.data.polygons:
        p.use_smooth = True
    # fields, one per side
    zc = list(np.linspace(Z0, Z1, int(round(Z1 - Z0)) + 1))
    for s in (-1, 1):
        fv, ff = [], []
        edge = []                    # strip edge (fine rows) at |u| = 6
        for z in zs:
            rc = L.road_center(z)
            edge.append(len(fv))
            fv.append((rc + s * 6.0, gh(rc + s * 6.0, z), z))
        grid = []
        for z in zc:
            rc = L.road_center(z)
            row = []
            for u in F_COLS:
                x = s * u + rc * (35 - u) / 29
                row.append(len(fv))
                fv.append((x, gh(x, z), z))
            grid.append(row)
        for j in range(len(zc) - 1):
            for i in range(len(F_COLS) - 1):
                ff.append(_orient(fv, (grid[j][i], grid[j + 1][i], grid[j + 1][i + 1], grid[j][i + 1])))
        # stitch fine edge to the first coarse column (marching along z)
        A = edge
        B = [row[0] for row in grid]
        i = k = 0
        while i < len(A) - 1 or k < len(B) - 1:
            if k >= len(B) - 1 or (i < len(A) - 1 and fv[A[i + 1]][2] <= fv[B[k + 1]][2]):
                ff.append(_orient(fv, (A[i], A[i + 1], B[k])))
                i += 1
            else:
                ff.append(_orient(fv, (A[i], B[k + 1], B[k])))
                k += 1
        fo = bl.mesh(f'field{s}', M['field'], fv, ff, lm='ground')
        for p in fo.data.polygons:
            p.use_smooth = True


def puddles(M):
    acc = L.Acc('puddles', M['puddle'])

    def flat(x, z, w, l, fill=.01, channel=False, n=14):
        """Ragged n-gon of water `fill` above the lowest ground inside it (never above its rim),
        so the shoreline is mostly the terrain contour (ground hides the edges)."""
        pts = []
        for k in range(n):
            ang = k * 2 * math.pi / n + R.uniform(-.1, .1)
            rr = R.uniform(.82, 1.12)
            pts.append((x + math.cos(ang) * w * rr, z + math.sin(ang) * l * rr))
        rim = min(gh(px, pz) for px, pz in pts)
        bottom = min(gh(x + dx * w, z + dz * l) for dx in (-.5, 0, .5) for dz in (-.5, 0, .5))
        lvl = bottom + fill if channel else min(bottom + fill, rim - .004)
        if lvl - bottom < .004:
            return False
        acc.add([(px, lvl, pz) for px, pz in pts], [tuple(range(n))])
        return True
    for (px, pz, pw, pl, pd) in L.POTHOLES:
        x = L.road_center(pz) + px
        flat(x, pz, pw * 1.25, pl * 1.25, fill=pd * R.uniform(.45, .75))
    # long thin puddles lying in the wheel ruts
    z = Z0 + 1.6
    while z < Z1 - 2:
        ln = R.uniform(.6, 2.6)
        for side in (-1, 1):
            if R.uniform() < .6:
                zc = z + R.uniform(0, 1.5)
                x = L.road_center(zc) + side * .72
                flat(x, zc, .24, ln / 2, fill=R.uniform(.012, .024), channel=True, n=16)
        z += ln + R.uniform(.8, 3.2)
    # standing water in the roadside ditches
    for side in (-1, 1):
        z = 19.5
        while z < Z1 - 1:
            ln = R.uniform(2.5, 6)
            zc = z + ln / 2
            x = L.road_center(zc) + side * 3.15
            flat(x, zc, .6, ln / 2, fill=R.uniform(.07, .12), channel=True, n=16)
            z += ln + R.uniform(1.5, 5)
    acc.build()


# ---------------------------------------------------------------- poles, wires, lamps
POLES = [14.0, 29.0, 44.0, 59.0]
PX = -3.1


def pole_top(z):
    return Vector((PX - .14, gh(PX, z) + 5.6, z))


def catenary(acc, a, b, sag, n=16, r=.011, sides=3):
    a, b = Vector(a), Vector(b)
    pts = []
    for i in range(n + 1):
        t = i / n
        p = a.lerp(b, t)
        p.y -= sag * 4 * t * (1 - t)
        pts.append(p)
    acc.tube(pts, r, sides=sides, cap_end=False)


def insulator(acc, base, h=.16):
    """Pin-type porcelain insulator: stacked skirts."""
    b = Vector(base)
    acc.tube([b, b + Vector((0, h * .25, 0)), b + Vector((0, h * .3, 0)), b + Vector((0, h * .55, 0)),
              b + Vector((0, h * .6, 0)), b + Vector((0, h * .85, 0)), b + Vector((0, h, 0))],
             [.022, .05, .036, .044, .03, .034, .018], sides=6)


def poles(M):
    wood = L.Acc('poles', M['wood_v'])
    wood.step = .4
    arm = L.Acc('pole_arms', M['wood'])
    iron = L.Acc('pole_iron', M['iron'])
    ironhd = L.Acc('pole_iron_hd', M['iron'], hd=True)
    stone = L.Acc('insulators', M['porcelain'])
    wire = L.Acc('wires', M['wire'])
    wirehd = L.Acc('wires_hd', M['wire'], hd=True)
    glass = L.Acc('lamp_glass', M['lamp'])
    bulb = L.Acc('lamp_bulb', M['bulb'])
    arms = {}
    for z in POLES:
        y0 = gh(PX, z)
        top = pole_top(z)
        wood.tube([(PX, y0 - .4, z), (PX, y0 + .05, z), (PX - .07, y0 + 2.8, z), tuple(top), tuple(top + Vector((0, .04, 0)))],
                  [.13, .125, .108, .088, .07], sides=10)
        # rotted, darker base ring where the pole meets the mud
        ay = y0 + 4.95
        ax = PX - .14 * 4.95 / 5.6
        arm.box((ax, ay, z), (1.1, .1, .1))
        for dx in (-.24, .24):          # angle braces (flat iron straps)
            iron.tube([(ax + dx * 1.7, ay - .03, z + .06), (ax, ay - .5, z + .07)], .012, sides=4)
            iron.tube([(ax + dx * 1.7, ay - .03, z - .06), (ax, ay - .5, z - .07)], .012, sides=4)
        pts = []
        for dx in (-.46, .46, -.16):
            iron.tube([(ax + dx, ay + .045, z), (ax + dx, ay + .09, z)], .012, sides=4)    # pin
            insulator(stone, (ax + dx, ay + .07, z))
            pts.append(Vector((ax + dx, ay + .23, z)))
        insulator(stone, top + Vector((0, .02, 0)), .15)
        pts.append(top + Vector((0, .16, 0)))
        arms[z] = pts
        # HD: through-bolts, a clamp band, a painted number plate, a step bolt pair, a tin cap
        for dx in (-.3, .3):
            ironhd.tube([(ax + dx, ay, z - .08), (ax + dx, ay, z + .08)], .009, sides=4)
        ironhd.tube([(ax + .005, ay - .55, z - .005), (ax + .005, ay - .5, z - .005)], .095, sides=10, cap_end=False)
        ironhd.box((PX + .012, y0 + 2.3, z + .118), (.12, .16, .008))
        for k in range(4):
            yy = y0 + 2.6 + k * .45
            sd = 1 if k % 2 else -1
            ironhd.tube([(PX - .02, yy, z), (PX - .02 + sd * .2, yy, z + .03)], .008, sides=3)
        ironhd.tube([top + Vector((0, .02, 0)), top + Vector((0, .05, 0))], .1, sides=8)
    for z0, z1 in zip(POLES[:-1], POLES[1:]):
        for a, b in zip(arms[z0], arms[z1]):
            catenary(wire, a, b, R.uniform(.5, .75), n=18)
        # HD: a creeper hanging from one of the wires
    # service drop from the z=14 pole to the house (upper front wall, left side)
    catenary(wire, arms[14.0][0], (-4.6, 4.95, .14), .45, n=22)
    arm.box((-4.6, 4.95, .2), (.12, .12, .12))      # little wall bracket at the end
    # stay (guy) wire on the terminal pole + anchor
    tp = pole_top(14.0)
    wire.tube([tp + Vector((0, -.3, 0)), (PX - .2, gh(PX, 11.4) + .1, 11.4)], .009, sides=3, cap_end=False)
    arm.box((PX - .2, gh(PX, 11.4) + .05, 11.4), (.14, .12, .14))
    ironhd.tube([(PX - .2, gh(PX, 11.4) + .05, 11.4), (PX - .2, gh(PX, 11.4) + .3, 11.4)], .012, sides=4)
    # HD: earthing wire running down the z=14 pole + tie loops on the wires
    wirehd.tube([(PX + .1, gh(PX, 14) - .05, 14.0), (PX + .07, gh(PX, 14) + 3.0, 14.0), (PX - .02, gh(PX, 14) + 5.0, 14.0)],
                .006, sides=3, cap_end=False)

    # --- street lamp on the z=14 pole: iron bracket with a scroll + lantern (glass is a glow)
    z = 14.0
    lx, ly = -2.86, 3.48
    iron.tube([(-3.06, 3.98, z), (-2.95, 3.99, z), (lx, 3.93, z), (lx, 3.78, z)], .014, sides=5)
    iron.tube([(-3.06, 3.62, z), (-2.95, 3.85, z)], .01, sides=4)
    sc = [(-3.04, 3.66, z)]
    for k in range(1, 12):           # HD scroll under the arm
        t = k / 11 * 1.7 * math.pi
        rr = .07 * (1 - k / 14)
        sc.append((-2.97 + math.cos(t + math.pi) * rr, 3.82 + math.sin(t + math.pi) * rr, z))
    ironhd.tube(sc, .006, sides=3)
    ironhd.tube([(-3.06, 3.98, z - .06), (-3.06, 3.98, z + .06)], .055, sides=8, cap_end=False)   # clamp band
    s = .72
    iron.box((lx, ly - .18 * s, z), (.23 * s, .068 * s, .23 * s))
    iron.tube([(lx, ly - .22 * s, z), (lx, ly - .3 * s, z)], [.04 * s, .01], sides=6)              # drip finial
    iron.box((lx, ly + .135 * s, z), (.24 * s, .044 * s, .24 * s))
    iron.tube([(lx, ly + .155 * s, z), (lx, ly + .25 * s, z), (lx, ly + .3 * s, z)], [.13 * s, .07 * s, .015], sides=4)
    iron.tube([(lx, ly + .29 * s, z), (lx, 3.78, z)], .012, sides=4)
    for i in (-1, 1):
        for j in (-1, 1):
            iron.box((lx + i * .088 * s, ly - .015 * s, z + j * .088 * s), (.014 * s, .31 * s, .014 * s))
            ironhd.box((lx + i * .088 * s, ly - .015 * s, z), (.008 * s, .3 * s, .008 * s))         # mullions
            ironhd.box((lx, ly - .015 * s, z + j * .088 * s), (.008 * s, .3 * s, .008 * s))
    ironhd.box((lx, ly + .1 * s, z), (.2 * s, .012 * s, .2 * s))
    for k in range(4):                 # vent holes ring (little caps)
        a = k * math.pi / 2 + math.pi / 4
        ironhd.box((lx + math.cos(a) * .06 * s, ly + .22 * s, z + math.sin(a) * .06 * s), (.03 * s, .02 * s, .03 * s))
    glass.box((lx, ly - .025 * s, z), (.17 * s, .268 * s, .17 * s))
    # --- second, plainer lamp at z=44: bare bulb under a tin shade
    z = 44.0
    y0 = gh(PX, z)
    by = y0 + 4.25
    iron.tube([(PX - .1, by + .25, z), (-2.75, by + .26, z), (-2.52, by + .12, z)], .016, sides=5)
    iron.tube([(-2.52, by + .12, z), (-2.52, by + .04, z), (-2.52, by - .06, z)], [.03, .12, .2], sides=12, cap_end=False)
    ironhd.tube([(-2.52, by + .02, z), (-2.52, by - .03, z)], .035, sides=6)          # holder
    bulb.box((-2.52, by - .07, z), (.06, .08, .06))
    for o in (wood, arm, iron, ironhd, stone, wire, wirehd, glass, bulb):
        o.build()
    return [(-2.86, 3.3, 14.0), (-2.52, by - .12, 44.0)]


# ---------------------------------------------------------------- props
def obox(acc, a, b, w, t, up=Vector((0, 1, 0))):
    """Board from a to b, width w (sideways), thickness t (roughly along up)."""
    a, b = Vector(a), Vector(b)
    d = (b - a).normalized()
    sd = d.cross(up).normalized()
    nu = sd.cross(d).normalized()
    vs = []
    for e in (a, b):
        for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            vs.append(e + sd * i * w / 2 + nu * j * t / 2)
    f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    acc.add(vs, f)


def cart(M, cx, z0, yaw):
    """Broken bullock cart lying tipped on its axle stub in the grass, one wheel off."""
    wood = L.Acc('cart', M['wood'])
    iron = L.Acc('cart_iron', M['iron'])
    hdw = L.Acc('cart_hd', M['wood'], hd=True)
    hdi = L.Acc('cart_iron_hd', M['iron'], hd=True)
    c, s = math.cos(yaw), math.sin(yaw)
    base = gh(cx, z0)

    def P(x, dz, dy=0.0):
        y = .49 + .527 * x - .15 * dz + dy
        return (cx + x * c - dz * s, base + y, z0 + x * s + dz * c)

    for sx in (-1, 1):       # side beams converging into the pole (shaft)
        wood.tube([P(sx * .55, -1.25), P(sx * .3, .9), P(sx * .1, 2.6)], [.055, .05, .04], sides=6)
    for k in range(12):      # deck planks
        dz = -1.1 + k * .17
        if k in (3, 8):
            continue                          # missing planks
        a, b = Vector(P(-.58, dz, .055)), Vector(P(.58, dz, .055))
        if k == 10:
            b = a.lerp(b, .6)                 # snapped plank
        obox(wood, a, b, .14, .035)
    for sx in (-1, 1):
        stk = [-1.1, -.8, -.5, -.2, .1, .4, .7]
        for dz in stk:
            if sx < 0 and dz in (-.5, .4):
                continue
            hgt = .5 if not (sx > 0 and dz == .1) else .22
            wood.tube([P(sx * .55, dz, .03), P(sx * .55, dz, hgt)], [.026, .02], sides=5)
        wood.tube([P(sx * .55, -1.1, .5), P(sx * .55, .7, .5)], .03, sides=5)
        # HD: woven side rails + rope lashings
        for dz in stk[:-1]:
            hdw.tube([P(sx * .55, dz, .3), P(sx * .55, dz + .3, .32)], .009, sides=3)
    wood.tube([P(-.62, 2.45, .05), P(.62, 2.45, .05)], .055, sides=6)   # yoke on the ground
    for sx in (-.45, .45):
        hdw.tube([P(sx, 2.45, .05), P(sx, 2.45, .3), P(sx * 1.05, 2.4, .32)], .02, sides=4)   # yoke pegs
    hub = Vector(P(.85, 0))
    hub.y = base + .7
    ax = Vector((c, 0, s))
    iron.tube([Vector(P(-.6, 0, -.1)), hub - ax * .06], .045, sides=6)

    def wheel(center, n_ax, rad=.7, spokes=12, broken=(5,)):
        n_ax = Vector(n_ax).normalized()
        a = Vector((0, 1, 0)) if abs(n_ax.y) < .9 else Vector((1, 0, 0))
        e1 = n_ax.cross(a).normalized()
        e2 = n_ax.cross(e1).normalized()
        ring = [center + (e1 * math.cos(t) + e2 * math.sin(t)) * rad for t in np.linspace(0, 2 * math.pi, 25)]
        wood.tube(ring, .055, sides=5, cap_end=False)              # felloes
        ring2 = [center + (e1 * math.cos(t) + e2 * math.sin(t)) * (rad + .05) for t in np.linspace(0, 2 * math.pi, 25)]
        iron.tube(ring2, .02, sides=4, cap_end=False)              # iron tyre
        for k in range(spokes):
            t = k * 2 * math.pi / spokes + .2
            if k in broken:
                d = e1 * math.cos(t) + e2 * math.sin(t)
                wood.tube([center + d * .14, center + d * rad * .45], .024, sides=4)
                continue
            d = e1 * math.cos(t) + e2 * math.sin(t)
            wood.tube([center + d * .12, center + d * rad * .55, center + d * rad], [.03, .025, .022], sides=5)
        wood.tube([center - n_ax * .2, center - n_ax * .1, center + n_ax * .1, center + n_ax * .2], [.08, .13, .13, .08], sides=10)
        iron.tube([center - n_ax * .21, center - n_ax * .17], .085, sides=10)
        iron.tube([center + n_ax * .17, center + n_ax * .21], .085, sides=10)
        for k in range(16):               # HD: felloe joint nails / tyre bolts
            t = k * 2 * math.pi / 16
            p = center + (e1 * math.cos(t) + e2 * math.sin(t)) * (rad + .02)
            hdi.tube([p - n_ax * .045, p + n_ax * .045], .009, sides=3)
    wheel(hub, ax)
    lw = Vector((cx - 1.9 * c - .7 * s, 0, z0 - 1.9 * s + .7 * c))
    lw.y = gh(lw.x, lw.z) + .08
    wheel(lw, (.15, 1, .1), broken=(2, 3, 9))
    # loose planks and a broken spoke in the grass
    for k in range(3):
        p = Vector((cx + R.uniform(-1.5, 1.5), 0, z0 + R.uniform(1, 2.5)))
        p.y = gh(p.x, p.z) + .03
        a = R.uniform(0, math.pi)
        d = Vector((math.cos(a), .03, math.sin(a))) * R.uniform(.4, .6)
        obox(wood, p - d, p + d, .13, .03)
    for o in (wood, iron, hdw, hdi):
        o.build()


def fence(M):
    """Leaning split stakes with two strands of slack barbed wire along a field edge."""
    wood = L.Acc('fence', M['wood_v'])
    wire = L.Acc('fence_wire', M['wire'])
    barbs = L.Acc('fence_barbs', M['wire'], hd=True)
    for side, z0, z1 in ((1, 30.0, 49.0), (-1, 49.5, 61.0)):
        prev = None
        z = z0
        while z < z1:
            x = L.road_center(z) + side * 5.3 + R.normal(0, .06)
            y = gh(x, z)
            h = R.uniform(1.0, 1.3)
            top = (x + R.normal(0, .07), y + h, z + R.normal(0, .05))
            wood.tube([(x, y - .2, z), (x, y + h * .5, z), top], [.05, .043, .032], sides=6)
            if prev is not None and R.uniform() > .12:
                for f in (.45, .85):
                    a = Vector(prev[0]).lerp(Vector(prev[1]), f)
                    b = Vector((x, y - .2, z)).lerp(Vector(top), f)
                    catenary(wire, a, b, R.uniform(.03, .12), n=6, r=.006)
                    for k in range(1, 9):       # barbs every ~25 cm
                        t = k / 9
                        p = a.lerp(b, t)
                        p.y -= .08 * 4 * t * (1 - t)
                        q = Vector((R.normal(), R.normal(), R.normal())).normalized() * .03
                        barbs.tube([p - q, p + q], .004, sides=3, cap_end=False)
            prev = ((x, y - .2, z), top)
            z += R.uniform(2.2, 2.8)
    wood.build()
    wire.build()
    barbs.build()


def milestone(M, x, z):
    """Classic Indian roadside milestone: rounded-top slab, saffron cap, black lettering."""
    st = L.Acc('milestone', M['rock'])
    face = L.Acc('milestone_face', M['mile'], custom_uv=True)
    y = gh(x, z)
    w, d, hb = .44, .16, .42        # width (along the road), thickness (across), straight part height
    # painted body: straight part + half-disc top, extruded along x (faces the road)
    prof = [(-w / 2, 0)] + [(-w / 2, hb)] + [(-w / 2 * math.cos(t), hb + w / 2 * math.sin(t)) for t in np.linspace(.2, math.pi - .2, 9)] + [(w / 2, hb), (w / 2, 0)]
    vs, fs, uvs = [], [], []
    H = hb + w / 2
    for sx in (-1, 1):
        o = len(vs)
        for (pz, py) in prof:
            vs.append((x + sx * d / 2, y - .02 + py, z + pz))
            uvs.append(((pz / w + .5) if sx > 0 else (.5 - pz / w), py / H))
        n = len(prof)
        fs.append(tuple(o + k for k in (range(n) if sx < 0 else range(n - 1, -1, -1))))
    n = len(prof)
    for k in range(n - 1):
        fs.append((k, k + 1, n + k + 1, n + k))
    face.add(vs, [tuple(f) for f in fs], uvs)
    # sides: own vertices, mapped to the clean margin of the painted texture
    sv, su, sf = [], [], []
    for k, (pz, py) in enumerate(prof):
        for sx in (-1, 1):
            sv.append((x + sx * d / 2, y - .02 + py, z + pz))
            su.append((.03 + .01 * (sx > 0), py / H))
    for k in range(n - 1):
        a = 2 * k
        sf.append((a, a + 2, a + 3, a + 1))
    face.add(sv, sf, su)
    st.box((x, y - .04, z), (.3, .12, .6))        # stone footing
    st.build()
    face.build()


# ---------------------------------------------------------------- vegetation
def vegetation(M):
    leaves = L.Acc('leaves', M['leaf'], custom_uv=True)
    hd = L.Acc('leaves_hd', M['leaf'], custom_uv=True, hd=True)
    trunks = L.Acc('trunks', M['bark'])
    trunks.step = .8
    twigs = L.Acc('twigs_hd', M['bark'], hd=True)
    palms = L.Acc('palms', M['palm'])
    palms.step = .9
    stems = L.Acc('banana_stems', M['stem'])
    rocks = L.Acc('rocks_hd', M['rock'], hd=True)
    big = [('mango', -4.5, 11.4, 1.08), ('neem', 5.5, 10.3, 1.1),
           ('rain', -7.2, 22.5, 1.0), ('mango', 6.6, 26.0, .95), ('neem', -5.9, 34.6, 1.0),
           ('rain', 7.4, 39.5, 1.05), ('mango', -6.6, 45.5, 1.0), ('neem', 6.9, 51.5, 1.0),
           ('rain', -7.6, 57.5, 1.0),
           ('rain', 15, 18, 1.1), ('mango', -13.5, 27, 1.0), ('neem', 15.5, 33, .95),
           ('tamarind', -16.5, 13.5, .85), ('mango', 13, 47, 1.0), ('neem', -14.5, 52, 1.0)]
    for i, (k, x, z, s) in enumerate(big):
        near = abs(x) < 9 and z < 36
        L.tree(k, x, z, s, 100 + i, M['bark'], leaves, y0=gh(x, z), subdiv=1, hd=hd, twigs=twigs if near else None)
        # leaf litter + a few stones under the near trees
        for j in range(10 if near else 4):
            a, rr = R.uniform(0, 2 * math.pi), R.uniform(.6, 3.2)
            lx, lz = x + math.cos(a) * rr, z + math.sin(a) * rr
            if abs(lx - L.road_center(lz)) > 2.4:
                L.litter(hd, lx, lz, R.uniform(1.2, 2.0), 3000 + i * 20 + j, gh=gh)
    n = 0
    while n < 24:
        x = R.choice([-1, 1]) * R.uniform(19, 33)
        z = R.uniform(10, 63)
        L.far_tree(trunks, leaves, x, z, R.uniform(.9, 1.4), 300 + n, y0=gh(x, z), key=R.choice(['broad', 'fine']), hd=hd)
        n += 1
    for i, (x, z, h) in enumerate([(9.8, 13.5, 10.5), (-10.4, 18.5, 11.5), (11.5, 29, 12), (-11.2, 38, 10),
                                   (10.8, 52, 11), (-10, 47.5, 12.5), (-17.5, 30, 11), (18, 41.5, 12.5),
                                   (-21, 20, 11), (22, 57, 12)]):
        L.palm(palms, leaves, x, z, h, 400 + i, 'coconut', y0=gh(x, z), nuts=palms, hd=hd)
    for i, (x, z, h) in enumerate([(8.3, 21.0, 8.2), (9.0, 22.2, 9.0), (7.8, 22.8, 7.4), (-9.4, 60, 8.6)]):
        L.palm(palms, leaves, x, z, h, 450 + i, 'areca', y0=gh(x, z), hd=hd)
    for i, (x, z) in enumerate([(-10.2, 10.9), (-11.1, 12.1), (-9.9, 13.3), (-11.6, 10.4),
                                (8.6, 35.0), (9.4, 36.2), (8.2, 36.9), (-8.6, 41.0), (-9.3, 42.3),
                                (7.4, 57.0), (8.2, 58.1), (-12.5, 24.5), (-13.3, 25.4)]):
        L.banana(stems, leaves, x, z, 500 + i, y0=gh(x, z), hd=hd)
    # bushes along the verges and field edges
    k = 0
    while k < 44:
        z = R.uniform(9, 61)
        u = R.choice([-1, 1]) * R.uniform(4.2, 8.5)
        x = L.road_center(z) + u
        if z < 15.6 and abs(x) < 9.3:
            continue
        L.bush(leaves, x, z, R.uniform(.7, 1.6), 600 + k, y0=gh(x, z), key=R.choice(['bush', 'bush', 'broad']), hd=hd)
        k += 1
    for k in range(14):
        x, z = R.choice([-1, 1]) * R.uniform(10, 30), R.uniform(10, 62)
        L.bush(leaves, x, z, R.uniform(1.0, 2.0), 700 + k, y0=gh(x, z), hd=hd)

    def grass_spot(rng, hd_pass):
        z = rng.uniform(8.7, 61.5)
        x = rng.uniform(-24, 24) if rng.uniform() < .65 else L.road_center(z) + rng.choice([-1, 1]) * rng.uniform(1.9, 4.6)
        u = x - L.road_center(z)
        h = rng.uniform(.4, 1.0)
        if abs(u) < 1.95:
            if abs(u) > .25 or rng.uniform() > .3:
                return None
            h = rng.uniform(.18, .3)                   # tufts on the centre hump
        if 1.4 < x < 4.4 and 12.0 < z < 18.0:
            return None                                # where the car parks
        if abs(abs(u) - 3.2) < .5 and z > 18:
            h *= 1.3
        return x, z, h
    k = 0
    while k < 640:
        g = grass_spot(R, False)
        if g:
            L.grass_clump(leaves, g[0], g[1], g[2], 800 + k, y0=gh(g[0], g[1]))
            k += 1
    # HD: twice the grass, weeds along the verges and ditches, stones on the shoulders
    rh = np.random.default_rng(77)
    k = 0
    while k < 1100:
        g = grass_spot(rh, True)
        if g:
            L.grass_clump(hd, g[0], g[1], g[2] * rh.uniform(.7, 1.1), 5000 + k, y0=gh(g[0], g[1]), n=2 if abs(g[0]) > 12 else 3)
            k += 1
    for k in range(260):
        z = rh.uniform(9.0, 60)
        s = rh.choice([-1, 1])
        u = s * rh.uniform(2.4, 5.6)
        x = L.road_center(z) + u
        if 1.4 < x < 4.6 and 12.0 < z < 18.0:
            continue
        L.weeds(hd, x, z, rh.uniform(.6, 1.3), rh.uniform(.2, .4), rh.uniform(-.3, .3) + math.pi / 2, 6000 + k, y0=gh(x, z))
    for k in range(150):
        z = rh.uniform(9.0, 61)
        u = rh.choice([-1, 1]) * rh.uniform(1.6, 2.7) if rh.uniform() < .8 else rh.uniform(-1.4, 1.4)
        x = L.road_center(z) + u
        if 1.4 < x < 4.6 and 12.0 < z < 18.0:
            continue
        sz = rh.uniform(.03, .09) if rh.uniform() < .85 else rh.uniform(.1, .18)
        L.rock(rocks, rh, x, gh(x, z) + sz * .2, z, sz)
    tl = L.Acc('treeline', M['line'], custom_uv=True)
    L.treeline(tl, None, (-36, 66), (36, 66), 13, y0=gh(0, 62) - .6, segs=6)
    L.treeline(tl, None, (-44, 74), (44, 74), 19, y0=gh(0, 62) - .6, segs=6, u0=.43)
    for s in (-1, 1):
        L.treeline(tl, None, (s * 34.5, 8.6), (s * 34.5, 66), 12, y0=-.2, segs=8, u0=.37 if s > 0 else .71)
        L.treeline(tl, None, (s * 41, 4), (s * 41, 74), 18, y0=-.2, segs=8, u0=.13 if s > 0 else .58)
    for o in (leaves, hd, trunks, twigs, palms, stems, rocks, tl):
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
    n, per, nhd = L.tri_count()
    print('[tris] HD', n, 'LIGHT', n - nhd, per, flush=True)
    if os.environ.get('PREVIEW', '1') == '1':
        ctx = L.context_glb(['exterior', 'landscape_house']) if os.environ.get('CTX', '1') == '1' else []
        only = os.environ.get('ONLY', '1234')
        if '1' in only:
            L.preview('hd_road_1', (0, 1.58, 40), (0, 1.3, 20), lens=22)
        if '2' in only:
            L.preview('hd_road_2', (0, 1.62, 9), (0, 1.5, 30), lens=22)
        if '3' in only:
            L.preview('hd_road_3', (-1.6, 1.62, 12.6), (-3.0, 2.6, 15.5), lens=22)
        if '4' in only:
            L.preview('hd_road_4', (3.6, 1.62, 31.5), (6.1, .6, 27.2), lens=24)
        L.drop(ctx)
    if os.environ.get('BAKE', '1') == '1':
        bl.bake_and_export('landscape_road', lm_size={'ground': 2048}, samples=None if bl.QUICK else 128)
