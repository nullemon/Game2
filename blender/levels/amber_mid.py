"""Hero generators for the Amber Hollow mid layer: the colossal ancient tree
and the mossy ruins (broken arch, columns, stair swallowed by roots)."""
import math
import random

from mathutils import Vector, noise

import amber_lib as L

GIANT = dict(seg=0.28, wiggle=0.09, photo=0.035, droop=0.07, taper=0.45, depth=3, min_r=0.035,
             children=(2, 3), child_from=0.35, spread=(0.35, 0.8), len_ratio=(0.5, 0.72), r_ratio=0.62)


def giant_tree(wood, leaves, vines, rnd, x0, y0, z0, trunk_h=2.6, R0=1.1, limbs=None, leaf_size=0.13,
               leaf_n=11.0, ground=None):
    """Colossal ancient tree: twisted, fluted, root-buttressed trunk; a few
    massive limbs splitting into a broad layered crown of leaf clumps with
    gaps between masses (for god rays)."""
    n = 64
    pts = [Vector((x0 + 0.25 * math.sin(i / n * 2.4), y0, z0 - 1.5 + i / n * (trunk_h + 1.5))) for i in range(n + 1)]
    nl = 7
    lobes = [(2 * math.pi * k / nl + rnd.uniform(-0.25, 0.25), rnd.uniform(0.7, 1.25)) for k in range(nl)]
    off = Vector((rnd.uniform(0, 50), rnd.uniform(0, 50), 0))

    def rf(i, t, a, p):
        z = max(p.z - z0, -0.5)
        h = max(z, 0) / trunk_h
        r = R0 * (1.0 - 0.18 * h)
        fl = 0.0
        for la, amp in lobes:
            ang = a - la - 0.8 * h
            c = max(0.0, math.cos(ang)) ** 12
            fl += amp * c
        fl *= 2.4 * math.exp(-max(z, 0) * 1.05)
        r *= 1 + fl + 0.45 * math.exp(-max(z, 0) * 1.4) + 0.25 * h ** 3
        q = Vector((math.cos(a) * 2.0, math.sin(a) * 2.0, p.z * 0.35)) + off
        bark = 0.05 * noise.fractal(q, 0.6, 2.0, 4) + 0.025 * math.sin(a * 22 + p.z * 0.9 + 0.6 * noise.noise(q * 2))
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
    limbs = limbs or [(-80, -0.15, 5.0, 0.55), (-56, 0.35, 4.0, 0.6), (-24, -0.35, 2.9, 0.5),
                      (14, 0.3, 3.0, 0.55), (48, -0.2, 3.9, 0.58), (76, 0.35, 4.8, 0.5), (-4, 0.6, 2.6, 0.45)]
    branches, tips = [], []
    for ang, dy, ln, r in limbs:
        a = math.radians(ang)
        d = Vector((math.sin(a), dy, math.cos(a)))
        st = top + Vector((math.sin(a) * 0.3, 0, -0.9))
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
    for (p, d, r, lv) in tips:
        cr = rnd.uniform(1.0, 1.7)
        c = p + d * cr * 0.3 + Vector((0, 0, cr * 0.2))
        L.clump(leaves, rnd, c, cr * rnd.uniform(1.1, 1.45), cr * rnd.uniform(0.55, 0.75),
                int(leaf_n * (cr / leaf_size) ** 2 * 2.0), leaf_size, flat_bottom=0.35, shell=0.3, core=False)
    for pts_, rr, lv in branches:
        if lv >= 2 and rnd.random() < 0.6:
            p = pts_[len(pts_) // 2]
            cr = rnd.uniform(0.6, 1.0)
            L.clump(leaves, rnd, p + Vector((0, 0, cr * 0.3)), cr * 1.2, cr * 0.6,
                    int(leaf_n * (cr / leaf_size) ** 2 * 1.6), leaf_size, flat_bottom=0.35, shell=0.3, core=False)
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
    L.masonry(stone, rnd, wx0, wx1, ay + 0.15, gz - 0.1, wtop, course=0.4, depth=0.55, missing=0.08)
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
    for j in range(7):
        side = rnd.uniform(-1, 1)
        rp, rr = [], []
        p = Vector((ax + R * 0.5 + side * 0.4, ay + 0.2, gz + 1.4))
        d = Vector((side * 0.5, -0.8, -0.35)).normalized()
        for k in range(16):
            rp.append(p.copy())
            rr.append(0.12 * (1 - k / 16) + 0.02)
            d = (d + Vector((rnd.gauss(0, 0.15), -0.06, -0.06))).normalized()
            p = p + d * 0.32
            # hug the stone surfaces: keep above stair profile
            k_step = max(0, min(5, int((ay - 0.55 - p.y) / 0.42 + 0.5)))
            floor = gz + 0.55 - k_step * 0.11 + 0.02 if abs(p.x - ax) < R + 0.2 and p.y < ay - 0.3 else gz + 0.02
            if p.z < floor + 0.05:
                p.z = floor + 0.05
        L.tube(wood, rp, rr, ring=6, bark=0.18, seed=j)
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
