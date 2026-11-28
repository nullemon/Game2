"""Hero generators for the Amber Hollow mid layer: the colossal ancient tree
and the mossy ruins (broken arch, columns, stair swallowed by roots)."""
import math
import random

from mathutils import Vector, noise

import amber_lib as L

GIANT = dict(seg=0.3, wiggle=0.08, photo=0.05, droop=0.03, taper=0.45, depth=3, min_r=0.035,
             children=(2, 3), child_from=0.35, spread=(0.35, 0.8), len_ratio=(0.5, 0.72), r_ratio=0.62)


def giant_tree(wood, leaves, vines, rnd, x0, y0, z0, trunk_h=3.4, R0=2.0, limbs=None, leaf_size=0.13,
               leaf_n=11.0, ground=None):
    """Colossal ancient tree: twisted, fluted, root-buttressed trunk; a few
    massive limbs splitting into a broad layered crown of leaf clumps with
    gaps between masses (for god rays)."""
    n = 64
    pts = [Vector((x0 + 0.25 * math.sin(i / n * 2.4), y0, z0 - 0.5 + i / n * (trunk_h + 0.5))) for i in range(n + 1)]
    nl = 7
    lobes = [(2 * math.pi * k / nl + rnd.uniform(-0.25, 0.25), rnd.uniform(0.7, 1.25)) for k in range(nl)]
    # fins pointing at the camera read as a flat ledge: tame them
    lobes = [(la, amp * (0.45 if math.sin(la) < -0.6 else 1.0)) for la, amp in lobes]
    off = Vector((rnd.uniform(0, 50), rnd.uniform(0, 50), 0))

    def rf(i, t, a, p):
        zr = p.z - z0
        z = max(zr, -0.5)
        h = max(z, 0) / trunk_h
        r = R0 * (1.0 - 0.22 * h)
        fl = 0.0
        for la, amp in lobes:
            ang = a - la - 0.8 * h
            c = max(0.0, math.cos(ang)) ** 12
            fl += amp * c
        fl *= 1.6 * (math.exp(-zr * 0.7) if zr >= 0 else math.exp(zr * 0.9))
        r *= 1 + fl + 0.45 * math.exp(-max(z, 0) * 1.4) + 0.25 * h ** 3
        q = Vector((math.cos(a) * 2.0, math.sin(a) * 2.0, p.z * 0.35)) + off
        bark = 0.06 * math.sin(a * 7 + p.z * 1.3 + 1.5 * noise.noise(q * 0.7)) + 0.05 * noise.fractal(q, 0.6, 2.0, 4) + (0.025 + 0.04 * math.exp(-max(z, 0) * 0.8)) * math.sin(a * 22 + p.z * 0.9 + 0.6 * noise.noise(q * 2))
        bark += 0.04 * noise.noise(Vector((math.cos(a) * 6, math.sin(a) * 6, p.z * 2.5)) + off)  # burls
        return r * (1 + bark)

    L.sweep(wood, pts, rf, ring=128, cap=True)
    top = pts[-1]
    # surface roots snaking from the buttress fins
    for la, amp in lobes:
        d = Vector((math.cos(la), math.sin(la) * 0.8, 0)).normalized()
        if abs(d.y) > 0.85:
            continue
        p = Vector((x0, y0, z0)) + d * R0 * (1 + 2.0 * amp) + Vector((0, 0, 0.1))
        rp, rr = [], []
        Lr = rnd.uniform(2.0, 4.0)
        for k in range(12):
            t = k / 11
            gz = ground(p.x, p.y) if ground else z0
            p.z = gz + 0.12 * (1 - t) + 0.02
            rp.append(p.copy())
            rr.append(0.3 * amp * (1 - t) ** 1.2 + 0.03)
            d = (d + Vector((rnd.gauss(0, 0.3), rnd.gauss(0, 0.15), 0))).normalized()
            p = p + d * Lr / 11
        L.tube(wood, rp, rr, ring=8, bark=0.15, seed=la)
    # main limbs
    limbs = limbs or [(-80, -0.2, 8.2, 1.05), (-60, 0.45, 6.2, 1.15), (-34, -0.45, 4.2, 0.95),
                      (-6, 0.5, 3.0, 0.85), (22, -0.35, 4.2, 0.95), (52, 0.4, 6.4, 1.15), (78, -0.2, 8.0, 1.05)]
    branches, tips = [], []
    for ang, dy, ln, r in limbs:
        a = math.radians(ang)
        d = Vector((math.sin(a), dy, math.cos(a)))
        st = top + Vector((math.sin(a) * 0.6, 0, -1.2))
        L.grow(rnd, st, d, ln, r, 3, GIANT, branches, tips, 0)
    for pts_, rr, lv in branches:
        L.tube(wood, pts_, rr, ring=max(6, 14 - 3 * lv), bark=0.12, seed=rnd.random() * 9)
        # hanging moss / lianas from thicker branches
        if lv <= 2 and vines is not None and rnd.random() < 0.8:
            for _ in range(rnd.randint(1, 4)):
                hp = pts_[rnd.randint(0, len(pts_) - 1)]
                L.hanging_vine(vines, rnd, hp, rnd.uniform(0.4, 2.6), width=0.012, leaves=leaves,
                               leaf_size=0.07, leafy=0.5, sway=0.08)
    # crown: clumps at tips, plus secondary clumps along outer branches
    zmin = z0 + trunk_h + 0.6
    goff = Vector((rnd.uniform(0, 50), rnd.uniform(0, 50), rnd.uniform(0, 50)))
    for (p, d, r, lv) in tips:
        low = p.z < zmin
        # crown-scale noise opens windows in the canopy for the god rays
        if not low and noise.noise(p * 0.45 + goff) > 0.15:
            continue
        cr = rnd.uniform(0.55, 0.9) if low else rnd.uniform(1.0, 1.6)
        c = p + d * cr * 0.3 + Vector((0, 0, cr * 0.2))
        c = c + Vector((rnd.gauss(0, 0.3), rnd.gauss(0, 0.4), rnd.gauss(0, 0.25)))
        L.clump(leaves, rnd, c, cr * rnd.uniform(1.0, 1.3), cr * rnd.uniform(0.7, 0.9),
                int(leaf_n * (cr / leaf_size) ** 2 * 2.0), leaf_size, flat_bottom=0.55, shell=0.3, core=False)
    for pts_, rr, lv in branches:
        if lv >= 2 and rnd.random() < 0.6 and pts_[len(pts_) // 2].z > zmin + 0.5:
            p = pts_[len(pts_) // 2]
            cr = rnd.uniform(0.6, 1.0)
            L.clump(leaves, rnd, p + Vector((0, 0, cr * 0.3)), cr * 1.2, cr * 0.6,
                    int(leaf_n * (cr / leaf_size) ** 2 * 1.6), leaf_size, flat_bottom=0.55, shell=0.3, core=False)
    return tips


def arch_ruin(stone, wood, leaves, vines, rnd, ax, ay, gz, R=2.0, broken_from=40):
    """Broken round arch on two piers, a ruined wall stub, columns, a fallen
    column and a stair descending toward the camera, half swallowed by roots."""
    zs = gz + 3.0
    bs = 0.5
    # piers (coursed masonry, slightly ruined)
    for sx in (-1, 1):
        px = ax + sx * (R + 0.25)
        L.masonry(stone, rnd, px - 0.4, px + 0.4, ay, gz - 0.1, lambda x: zs + 0.1, course=bs, wmin=0.38, wmax=0.8,
                  missing=0.0)
    # impost caps
    for sx in (-1, 1):
        L.stone_block(stone, rnd, Vector((ax + sx * (R + 0.25), ay, zs + 0.06)), (0.8, 0.75, 0.16), chip=0.05)
    # voussoirs
    N = 15
    for k in range(N):
        th = math.pi - (k + 0.5) / N * math.pi
        deg = math.degrees(th)
        if deg < broken_from:
            continue
        rr = R + 0.25
        c = Vector((ax + rr * math.cos(th), ay, zs + 0.14 + rr * math.sin(th)))
        ky = 1.12 if k == N // 2 else 1.0
        L.stone_block(stone, rnd, c + L.rand_unit(rnd) * 0.012, (0.46 * ky, 0.64, 0.52 * ky),
                      rot_y=-(th + math.pi / 2), chip=0.07)
    # fallen voussoirs on the ground right of the arch
    for k in range(3):
        L.stone_block(stone, rnd, Vector((ax + R + 0.9 + k * 0.5, ay - 0.6 - k * 0.3, gz + 0.12)),
                      (0.34, 0.6, 0.48), rot_y=rnd.uniform(-1.4, 1.4), chip=0.1)
    # ruined wall running left from the arch, broken irregular top
    wx1 = ax - R - 0.65
    wx0 = wx1 - 3.6
    def wtop(x):
        t = (x - wx0) / (wx1 - wx0)
        return (gz + 0.5 + 2.3 * math.sin(min(1.0, t * 1.15) * math.pi * 0.55) ** 1.5 * (1 - 0.55 * max(0.0, t - 0.55) / 0.45)
                + 0.5 * noise.noise(Vector((x * 1.3, 3.3, 0))) + 0.25 * noise.noise(Vector((x * 4.1, 1.1, 0))))
    L.masonry(stone, rnd, wx0, wx1, ay + 0.15, gz - 0.1, wtop, course=0.4, depth=0.55, missing=0.03)
    # rubble at the wall foot
    for k in range(9):
        L.stone_block(stone, rnd, Vector((rnd.uniform(wx0 - 0.6, wx1), ay - rnd.uniform(0.6, 1.6), gz + 0.08)),
                      (rnd.uniform(0.25, 0.5), 0.35, rnd.uniform(0.2, 0.35)), rot_y=rnd.uniform(-0.6, 0.6), chip=0.15)
    # stair toward camera
    for k in range(6):
        w = 2 * R + 0.4 - k * 0.05
        L.stone_block(stone, rnd, Vector((ax + rnd.uniform(-0.05, 0.05), ay - 0.55 - k * 0.42, gz - 0.25 + 0.55 - k * 0.11)),
                      (w, 0.5, 0.5), rot_y=rnd.uniform(-0.02, 0.02), chip=0.06, sub=3)
    # columns: tall broken one left, short stump right, fallen one
    L.column(stone, rnd, Vector((ax - R - 4.4, ay - 0.4, gz - 0.1)), 3.6, 0.3, drums=5)
    L.stone_block(stone, rnd, Vector((ax - R - 4.4, ay - 0.4, gz + 0.05)), (0.85, 0.85, 0.28), chip=0.05)
    L.column(stone, rnd, Vector((ax + R + 3.2, ay + 0.5, gz - 0.1)), 1.5, 0.32, drums=2)
    for k in range(3):
        p0 = Vector((ax + R + 4.4 + k * 0.9, ay - 1.2 + k * 0.25, gz + 0.22))
        p1 = p0 + Vector((0.82, 0.22, 0.0))
        sub = [p0.lerp(p1, j / 5) for j in range(6)]
        L.sweep(stone, sub, lambda i, t, a, p: 0.3 * (1 - 0.05 * max(0.0, math.cos(a * 12)) ** 2), ring=16,
                cap=True, cap_base=True)
    # strangler tree behind the arch whose roots pour over the stair
    tx, ty = ax + 4.4, ay + 3.4
    L.broadleaf(wood, leaves, rnd, Vector((tx, ty, gz + 0.3)), 8.5, lean=0.05, leaf_size=0.13, leaf_n=9,
                crown_w=0.7, ring=12, bark=0.14)
    # ivy draping the arch and piers
    for k in range(40):
        th = rnd.uniform(math.radians(broken_from + 6), math.pi)
        rr = R + 0.25
        p = Vector((ax + rr * math.cos(th), ay - 0.34, zs + 0.14 + rr * math.sin(th)))
        L.hanging_vine(vines, rnd, p, rnd.uniform(0.2, 1.6), width=0.008, leaves=leaves, leaf_size=0.07,
                       leafy=0.85, sway=0.04)
    for k in range(120):
        th = rnd.uniform(math.radians(broken_from), math.pi)
        rr = R + 0.25 + rnd.uniform(0.15, 0.35)
        p = Vector((ax + rr * math.cos(th), ay + rnd.uniform(-0.35, 0.3), zs + 0.14 + rr * math.sin(th)))
        L.clump(leaves, rnd, p, 0.18, 0.1, 10, 0.07)


def bezier(p0, p1, p2, p3, n):
    out = []
    for i in range(n + 1):
        t = i / n
        u = 1 - t
        out.append(p0 * u ** 3 + p1 * 3 * u * u * t + p2 * 3 * u * t * t + p3 * t ** 3)
    return out


def colossal_tree(wood, leaves, vines, rnd, x0, y0, z0, trunk_h=3.8, R0=1.8, span=10.5, crown_h=4.0,
                  leaf_size=0.13, leaf_n=11.0, ground=None):
    """Art-directed colossal tree: a gnarled, twisted, buttressed trunk; seven
    hand-shaped limbs sweeping out to a broad domed crown (explicit end points),
    secondary branching for texture, and leaf masses filling the dome envelope
    with windows left open for god rays."""
    n = 60
    pts = [Vector((x0 + 0.2 * math.sin(i / n * 2.4), y0, z0 - 0.6 + i / n * (trunk_h + 0.6))) for i in range(n + 1)]
    nl = 7
    lobes = [(2 * math.pi * k / nl + rnd.uniform(-0.25, 0.25), rnd.uniform(0.7, 1.2)) for k in range(nl)]
    lobes = [(la, amp * (0.5 if math.sin(la) < -0.6 else 1.0)) for la, amp in lobes]
    off = Vector((rnd.uniform(0, 50), rnd.uniform(0, 50), 0))

    def rf(i, t, a, p):
        zr = p.z - z0
        z = max(zr, 0.0)
        h = z / trunk_h
        r = R0 * (1.0 - 0.2 * h + 0.35 * h ** 4)          # flares again into the limbs
        fl = 0.0
        for la, amp in lobes:
            fl += amp * max(0.0, math.cos(a - la - 0.9 * h)) ** 10
        fl *= 1.25 * (math.exp(-zr * 0.75) if zr >= 0 else math.exp(zr * 1.5))
        r *= 1 + fl + 0.35 * math.exp(-z * 1.2)
        q = Vector((math.cos(a) * 2.0, math.sin(a) * 2.0, p.z * 0.35)) + off
        bark = 0.07 * math.sin(a * 7 + p.z * 1.4 + 1.5 * noise.noise(q * 0.7))   # twisted fluting
        bark += 0.05 * noise.fractal(q, 0.6, 2.0, 4)
        kn = noise.noise(Vector((math.cos(a) * 3, math.sin(a) * 3, p.z * 1.1)) + off * 2)
        bark += 0.15 * max(0.0, kn - 0.35)                    # burls
        return r * (1 + bark)

    L.sweep(wood, pts, rf, ring=128, cap=True)
    top = pts[-1]
    # surface roots from the fins
    for la, amp in lobes:
        d = Vector((math.cos(la), math.sin(la) * 0.7, 0)).normalized()
        if math.sin(la) < -0.75:
            continue
        p = Vector((x0, y0, z0)) + d * R0 * (1.6 + 0.4 * amp)
        rp, rr = [], []
        Lr = rnd.uniform(2.5, 4.5)
        for k in range(14):
            t = k / 13
            gz = ground(p.x, p.y) if ground else z0
            p.z = gz + 0.18 * (1 - t) + 0.02
            rp.append(p.copy())
            rr.append(0.42 * amp * (1 - t) ** 1.2 + 0.04)
            d = (d + Vector((rnd.gauss(0, 0.3), rnd.gauss(0, 0.15), 0))).normalized()
            p = p + d * Lr / 13
        L.tube(wood, rp, rr, ring=9, bark=0.15, seed=la)
    # limbs: (end dx, end dz, y offset, base radius)
    ends = [(-span, 2.3, -0.6, 0.85), (-span * 0.72, 3.5, 0.9, 0.95), (-span * 0.36, 4.2, -0.9, 0.8),
            (span * 0.05, 4.45, 0.7, 0.75), (span * 0.4, 4.15, -0.8, 0.8), (span * 0.74, 3.4, 0.8, 0.95),
            (span, 2.2, -0.5, 0.85)]
    goff = Vector((rnd.uniform(0, 50), rnd.uniform(0, 50), rnd.uniform(0, 50)))
    branches, tips = [], []
    limb_pts = []
    for (dx, dz, dy, r) in ends:
        p0 = top + Vector((dx * 0.04, 0, -1.0))
        p3 = top + Vector((dx, dy, dz))
        # sweep outward low first, then rise (oak-like elbow)
        p1 = top + Vector((dx * 0.35, dy * 0.3, 0.25 + 0.15 * dz))
        p2 = top + Vector((dx * 0.7, dy * 0.8, dz * 0.55))
        lp = bezier(p0, p1, p2, p3, 22)
        for i in range(len(lp)):
            lp[i] += Vector((rnd.gauss(0, 0.06), rnd.gauss(0, 0.06), rnd.gauss(0, 0.06)))
        rr = [r * (1 - 0.8 * (i / 22)) + 0.06 for i in range(23)]
        L.tube(wood, lp, rr, ring=12, bark=0.14, seed=dx)
        limb_pts.append(lp)
        # secondary branches off the outer 2/3 of the limb
        for k in range(rnd.randint(4, 6)):
            i = rnd.randint(7, 21)
            d = (lp[min(i + 1, 22)] - lp[i]).normalized()
            side = Vector((rnd.uniform(-1, 1), rnd.uniform(-0.8, 0.8), rnd.uniform(-0.3, 0.35))).normalized()
            nd = (d * 0.5 + side).normalized()
            L.grow(rnd, lp[i], nd, rnd.uniform(1.4, 2.6), rr[i] * 0.55, 1,
                   dict(GIANT, seg=0.25, min_r=0.02), branches, tips, 1)
        tips.append((lp[-1], (lp[-1] - lp[-2]).normalized(), rr[-1], 1))
        # lianas
        for _ in range(rnd.randint(2, 5)):
            hp = lp[rnd.randint(6, 20)]
            L.hanging_vine(vines, rnd, hp, rnd.uniform(0.6, 3.2), width=0.014, leaves=leaves, leaf_size=0.08,
                           leafy=0.5, sway=0.08)
    for pts_, rr_, lv in branches:
        L.tube(wood, pts_, rr_, ring=6, bark=0.12, seed=rnd.random() * 9)
    # leaf masses: at every tip + along limbs, kept inside a dome envelope
    def envelope(x):
        u = (x - x0) / (span * 1.15)
        return top.z + crown_h * math.sqrt(max(0.0, 1 - u * u)) * (0.85 + 0.3 * noise.noise(Vector((x * 0.45, 7.7, 0.0)))) + 0.3

    def mass(c, cr):
        if noise.noise(c * 0.5 + goff) > 0.12:      # windows in the crown for the rays
            return
        c = c.copy()
        c.z = min(c.z, envelope(c.x) - cr * 0.5)
        L.clump(leaves, rnd, c, cr * rnd.uniform(1.1, 1.4), cr * rnd.uniform(0.65, 0.85),
                int(leaf_n * (cr / leaf_size) ** 2 * 2.0), leaf_size, flat_bottom=0.55, shell=0.3)
    for (p, d, r, lv) in tips:
        c = p + Vector((0, 0, 0.3))
        c.z = min(c.z, envelope(c.x) - 0.4)
        cr = rnd.uniform(0.8, 1.3)
        L.clump(leaves, rnd, c, cr * rnd.uniform(1.1, 1.4), cr * rnd.uniform(0.65, 0.85),
                int(leaf_n * (cr / leaf_size) ** 2 * 2.0), leaf_size, flat_bottom=0.55, shell=0.3)
    for lp in limb_pts:
        for i in (12,):     # a heavy mass sagging under each limb breaks the underside
            c = lp[i] + Vector((rnd.gauss(0, 0.3), rnd.gauss(0, 0.5), -rnd.uniform(0.1, 0.5)))
            cr = rnd.uniform(0.6, 1.0)
            L.clump(leaves, rnd, c, cr * 1.3, cr * 0.8, int(leaf_n * (cr / leaf_size) ** 2 * 1.6), leaf_size,
                    flat_bottom=0.9, shell=0.3, droop=0.8)
        for i in (16, 21):
            mass(lp[i] + Vector((rnd.gauss(0, 0.3), rnd.gauss(0, 0.4), rnd.uniform(0.5, 1.0))), rnd.uniform(1.0, 1.6))
