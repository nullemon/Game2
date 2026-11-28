"""Near-layer + front-layer generators for Amber Hollow: framing trunks with
ivy, overhanging canopy masses with lianas, and lush ground cover."""
import math

from mathutils import Vector, noise

import amber_lib as L


def big_trunk(wood, ivy, rnd, x, y, r, lean=0.0, z0=-0.5, z1=12.5, ground=1.2, bend=0.0, ivy_amt=1.0,
              branch=None, leaves=None, curve=0.0, taper=0.28, flare=2.2):
    """Massive framing trunk with root flare, fluted bark, slight S-bend.
    Optional side branch (z, dir) reaching into the canopy."""
    n = 48
    pts = []
    for i in range(n + 1):
        t = i / n
        z = z0 + t * (z1 - z0)
        zg = max(z - ground, 0.0)
        pts.append(Vector((x + lean * (z - ground) + curve * zg * zg / 10 + bend * math.sin(t * math.pi), y, z)))
    off = Vector((rnd.uniform(0, 50), rnd.uniform(0, 50), 0))
    nl = 5
    lobes = [(2 * math.pi * k / nl + rnd.uniform(-0.3, 0.3), rnd.uniform(0.6, 1.2)) for k in range(nl)]

    def rf(i, t, a, p):
        zz = max(p.z - ground, 0)
        fl = 0.0
        for la, amp in lobes:
            fl += amp * max(0.0, math.cos(a - la - 0.15 * zz)) ** 8
        rr = r * (1 - taper * min(zz, 11) / 11) * (1 + fl * flare * math.exp(-zz * 1.0) + 0.5 * math.exp(-zz * 1.2))
        rr *= 1 + 0.12 * noise.noise(off + Vector((0, 0, p.z * 0.45)))
        q = Vector((math.cos(a) * 2.0, math.sin(a) * 2.0, p.z * 0.3)) + off
        bark = 0.06 * noise.fractal(q, 0.6, 2.0, 4) + 0.045 * math.sin(a * 11 + p.z * 0.7 + 0.8 * noise.noise(q))
        # knots / burls
        kn = noise.noise(Vector((math.cos(a) * 3, math.sin(a) * 3, p.z * 1.1)) + off * 2)
        bark += 0.12 * max(0.0, kn - 0.35)
        return rr * (1 + bark)

    L.sweep(wood, pts, rf, ring=72, cap=False)
    # broken branch stubs and burls breaking the silhouette
    for k in range(rnd.randint(2, 4)):
        bz = rnd.uniform(ground + 2.5, 9.5)
        side = rnd.choice((-1, 1))
        cxz = x + lean * (bz - ground) + curve * (bz - ground) ** 2 / 10 + bend * math.sin((bz - z0) / (z1 - z0) * math.pi)
        st = Vector((cxz + side * r * 0.7, y - 0.1, bz))
        d = Vector((side, rnd.uniform(-0.4, 0.1), rnd.uniform(0.5, 1.2))).normalized()
        ln = rnd.uniform(0.6, 1.5) * r
        bp = [st + d * ln * t + Vector((0, 0, 0.15 * ln * t * t)) for t in (0, 0.25, 0.5, 0.75, 1.0)]
        L.tube(wood, bp, [r * 0.14, r * 0.12, r * 0.105, r * 0.095, r * 0.085], ring=8, bark=0.25)
        if leaves is not None and rnd.random() < 0.7:
            L.clump(leaves, rnd, st + d * ln + Vector((0, 0, 0.1)), 0.35, 0.22, 40, 0.16, fine=True, aspect=0.45)
    # moss tufts / epiphytes hugging the trunk edges
    if ivy is not None:
        for k in range(int(10 * ivy_amt) + 2):
            bz = rnd.uniform(ground + 0.5, 10.5)
            side = rnd.choice((-1, 1))
            cxz = x + lean * (bz - ground) + curve * (bz - ground) ** 2 / 10 + bend * math.sin((bz - z0) / (z1 - z0) * math.pi)
            p = Vector((cxz + side * r * rnd.uniform(0.85, 1.05), y - r * 0.3, bz))
            L.clump(ivy, rnd, p, rnd.uniform(0.15, 0.35), rnd.uniform(0.1, 0.2), 35, 0.12, fine=True, aspect=0.55)
    # ivy climbing up the front face in wandering strands
    if ivy is not None and ivy_amt > 0:
        for s in range(int(9 * ivy_amt) + 1):
            a0 = rnd.uniform(-2.2, -0.9)   # front-ish side (-y)
            zc = rnd.uniform(ground - 0.2, ground + 1.0)
            ztop = rnd.uniform(4, 11)
            curvep = []
            a = a0
            z = zc
            while z < ztop:
                a += rnd.gauss(0, 0.12)
                z += 0.12
                rz = r * (1 - taper * min(max(z - ground, 0), 11) / 11)
                p = Vector((x + lean * (z - ground) + curve * max(z - ground, 0) ** 2 / 10 + rz * 1.04 * math.cos(a), y + rz * 1.04 * math.sin(a), z))
                curvep.append(p)
            L.ivy_on_curve(ivy, rnd, curvep, density=18 * ivy_amt, size=0.21, spread=0.18)
    if branch and leaves is not None:
        for (bz, dirx, ln) in branch:
            st = Vector((x + lean * (bz - ground) + curve * (bz - ground) ** 2 / 10, y, bz))
            d = Vector((dirx, -0.15, 0.55)).normalized()
            out_b, tips = [], []
            L.grow(rnd, st, d, ln, r * 0.32, 2, dict(L.OAK, seg=0.3, min_r=0.03, droop=0.12), out_b, tips)
            for pts_, rr, lv in out_b:
                L.tube(wood, pts_, rr, ring=10 - 2 * lv, bark=0.12)
            for (p, dd, rr, lv) in tips:
                cr = rnd.uniform(0.8, 1.3)
                L.clump(leaves, rnd, p + Vector((0, 0, cr * 0.2)), cr * 1.3, cr * 0.65, int((cr / 0.24) ** 2 * 10),
                        0.24, fine=True, aspect=0.45)


def roots_from(wood, rnd, x, y, r, ground_fn, n=5):
    for i in range(n):
        side = rnd.choice((-1, 1))
        a = rnd.uniform(0.2, 1.3) * side
        d = Vector((math.sin(a), -abs(math.cos(a)) * rnd.uniform(0.4, 1.0), 0)).normalized()
        p = Vector((x + d.x * r * 0.9, y + d.y * r * 0.9, 0))
        pts, rr = [], []
        Ln = r * rnd.uniform(2.0, 4.0)
        for k in range(10):
            t = k / 9
            p.z = ground_fn(p.x) + 0.35 * r * (1 - t) ** 2 + 0.03
            pts.append(p.copy())
            rr.append(r * 0.32 * (1 - t) + 0.03)
            d = (d + Vector((rnd.gauss(0, 0.25), rnd.gauss(0, 0.1), 0))).normalized()
            p = p + d * Ln / 9
        L.tube(wood, pts, rr, ring=8, bark=0.15, seed=i)


def canopy_mass(leaves, wood, vines, rnd, x0, x1, zlow, y=1.0, n_clumps=8, leaf=0.26, vine_n=6,
                vine_len=(0.8, 3.0), vine_leaf=0.13):
    """Overhanging canopy entering from the top: overlapping leaf clumps hung
    off a few heavy branches, with lianas dangling below."""
    span = x1 - x0
    # a heavy bough running across
    pts = []
    for i in range(14):
        t = i / 13
        pts.append(Vector((x0 + span * t, y + 0.5, zlow + 1.4 + 0.7 * math.sin(t * math.pi * 0.9 + 0.3) + rnd.gauss(0, 0.06))))
    L.tube(wood, pts, [0.18 * (1 - 0.5 * i / 13) + 0.04 for i in range(14)], ring=8, bark=0.15)
    for k in range(n_clumps):
        t = (k + rnd.uniform(0.1, 0.9)) / n_clumps
        cx = x0 + span * t
        sag = math.sin(t * math.pi)
        cz = zlow + 1.2 - 0.55 * sag + rnd.uniform(-0.7, 0.5) + (1 - sag) * 0.4
        cr = rnd.uniform(0.9, 1.6)
        L.clump(leaves, rnd, Vector((cx, y + rnd.uniform(-0.6, 0.6), cz)), cr * 1.35, cr * 0.75,
                int((cr / leaf) ** 2 * 34), leaf, flat_bottom=0.9, droop=0.75, fine=True, aspect=0.45, shell=0.4)
    for v in range(vine_n):
        sx = rnd.uniform(x0 + 0.3, x1 - 0.3)
        L.hanging_vine(vines, rnd, Vector((sx, y - 0.6, zlow + 0.9)), rnd.uniform(*vine_len), width=0.02,
                       leaves=leaves, leaf_size=vine_leaf, leafy=0.75, sway=0.18)


def ground_cover(plants, grass, caps, stems, rnd, x0, x1, gz_fn, y_range=(-1.5, 1.5), density=1.0, scale=1.0,
                 tall_fern_x=(), mush_x=()):
    x = x0
    while x < x1:
        x += rnd.uniform(0.18, 0.55) / density
        y = rnd.uniform(*y_range)
        gz = gz_fn(x)
        r = rnd.random()
        if r < 0.32:
            L.fern(plants, rnd, Vector((x, y, gz - 0.05)), rnd.uniform(0.8, 1.6) * scale, droop=0.15)
        elif r < 0.5:
            L.broad_leaf_plant(plants, rnd, Vector((x, y, gz - 0.05)), rnd.uniform(0.7, 1.3) * scale)
        else:
            for _ in range(rnd.randint(5, 14)):
                L.grass_blade(grass, rnd, Vector((x + rnd.gauss(0, 0.12), y, gz - 0.05)),
                              rnd.uniform(0.3, 0.9) * scale, lean=rnd.gauss(0, 0.35))
    for tx in tall_fern_x:
        L.fern(plants, rnd, Vector((tx, rnd.uniform(*y_range), gz_fn(tx) - 0.05)), rnd.uniform(1.6, 2.2) * scale,
               fronds=12, droop=0.15, leaflet=0.2)
    for mx in mush_x:
        for k in range(rnd.randint(2, 4)):
            xx = mx + rnd.uniform(-0.25, 0.25)
            L.mushroom(stems, caps, rnd, Vector((xx, rnd.uniform(-0.6, 0.1), gz_fn(xx) - 0.02)),
                       rnd.uniform(0.18, 0.42) * scale)
