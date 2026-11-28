"""Lantern Mire hero architecture: the overgrown ruined tower, the ornate
ruined archway + colonnade, and distant ruined-city pieces."""
import math
import random

import bpy
import bmesh
from mathutils import Vector, Matrix, noise

from mire_kit import (Bag, arch_pt, pointed_voussoirs, pinnacle, box, lathe, prism, arch_outline, tower_shell, stepped_top, column,
                      jitter_verts, SurfaceBVH, ivy_crawl, swamp_tree, point, tube,
                      spanish_moss, card, rand_dir, LANCE)

WARM = (1.0, 0.62, 0.26)


def apply_cutters(ob, cutters):
    """Boolean-difference a list of cutter objects into ob and bake the result."""
    coll = bpy.data.collections.new(ob.name + "_cut")
    bpy.context.scene.collection.children.link(coll)
    for c in cutters:
        coll.objects.link(c)
    mod = ob.modifiers.new("cut", "BOOLEAN")
    mod.operation = "DIFFERENCE"
    mod.operand_type = "COLLECTION"
    mod.collection = coll
    mod.solver = "EXACT"
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    old = ob.data
    ob.modifiers.remove(mod)
    ob.data = me
    for m in old.materials:
        pass
    for c in cutters:
        bpy.data.objects.remove(c)
    bpy.data.collections.remove(coll)
    return ob


def cutter_obj(pts2d, center, angle, r_in, r_out, name="cut"):
    bm = bmesh.new()
    M = Matrix.Translation(Vector(center)) @ Matrix.Rotation(angle - math.pi / 2, 4, "Z")
    prism(bm, pts2d, r_in, r_out, M)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    return bpy.data.objects.new(name, me)


def ruined_tower(mats, rnd, C, scale=1.0, lit=(1, 2), light_power=60.0, ivy_amt=1.0, top_tree=True):
    """C = base centre (on its rock). Returns dict(objects, lights, windows)."""
    C = Vector(C)
    s = scale
    bag = Bag("tower")
    tw = bag.bm("stone")
    # (r_bottom, r_top, z0, z1, wall)
    tiers = [
        (1.42 * s, 1.24 * s, 0.0, 1.95 * s),
        (1.10 * s, 1.07 * s, 2.13 * s, 3.62 * s),
        (0.98 * s, 0.96 * s, 3.80 * s, 5.10 * s),
        (0.86 * s, 0.85 * s, 5.26 * s, 6.55 * s),
    ]
    wall = 0.2 * s
    # tiers 0..2 as tapered shells (use top_fn None); tier 3 broken
    for i, (rb, rt, z0, z1) in enumerate(tiers):
        top_fn = None
        if i == 3:
            ph = rnd.uniform(0, 6)

            def top_fn(a, z1=z1, ph=ph):
                # high on the left/back, collapsed down to the right-front
                n = 0.5 + 0.5 * math.sin(a + 2.2) + 0.15 * math.sin(a * 4 + ph) + 0.08 * math.sin(a * 9 + ph * 2)
                h = z1 - 1.05 * s * max(0.0, min(1.0, n))
                return C.z + math.floor((h) / (0.22 * s)) * 0.22 * s
        segs = 44
        nz = max(3, int((z1 - z0) / (0.22 * s)))
        c = Vector((C.x, C.y, C.z))
        # tapered: build with r_out at bottom then scale verts linearly
        start = len(tw.verts)
        tower_shell(tw, c, rb, wall, C.z + z0, C.z + z1, segs=segs,
                    top_fn=(lambda a, f=top_fn: f(a)) if top_fn else None, rnoise=0.012, seed=i * 3.3, nz=nz)
        tw.verts.ensure_lookup_table()
        for v in tw.verts[start:]:
            t = (v.co.z - C.z - z0) / (z1 - z0)
            k = (rb + (rt - rb) * t) / rb
            d = Vector((v.co.x - C.x, v.co.y - C.y, 0))
            v.co.x = C.x + d.x * k
            v.co.y = C.y + d.y * k
        # floor disc inside (blocks light between storeys)
        lathe(tw, (C.x, C.y, C.z + z0 + 0.02), [(rb - wall * 0.9, 0.0), (rb - wall * 0.9, 0.12 * s)], segs=24,
              cap_top=True, cap_bot=True)
        # cornice band above each tier (except the broken top)
        if i < 3:
            zc = C.z + z1
            r = rt
            prof = [(r * 0.99, -0.02 * s), (r + 0.07 * s, 0.0), (r + 0.1 * s, 0.05 * s), (r + 0.16 * s, 0.1 * s),
                    (r + 0.17 * s, 0.16 * s), (r * 0.95, 0.18 * s)]
            # cornice broken into arcs with gaps
            gaps = sorted(rnd.uniform(0, 2 * math.pi) for _ in range(2 + i))
            a = 0.0
            arcs = []
            for g in gaps:
                if g - a > 0.4:
                    arcs.append((a, g - rnd.uniform(0.1, 0.35)))
                a = g
            arcs.append((a, 2 * math.pi - 0.05))
            for (a0, a1) in arcs:
                if a1 - a0 < 0.2:
                    continue
                n = max(3, int((a1 - a0) / (2 * math.pi) * 40))
                rings = lathe(tw, (C.x, C.y, zc), prof, segs=n, a0=a0, a1=a1)
                # cap ends
                tw.faces.new([rg[0] for rg in rings])
                tw.faces.new([rg[-1] for rg in reversed(rings)])
            if i == 1:
                # corbels under the cornice
                for k in range(22):
                    a = 2 * math.pi * k / 22
                    p = Vector((C.x + math.cos(a) * (r + 0.06 * s), C.y + math.sin(a) * (r + 0.06 * s),
                                zc - 0.12 * s))
                    box(tw, p, (0.09 * s, 0.14 * s, 0.2 * s), rot_z=a)
    # stair turret on the right with a conical slate roof (partly broken)
    ta = 0.12
    tc = C + Vector((math.cos(ta) * 1.1 * s, math.sin(ta) * 1.1 * s, 0))
    tr = 0.42 * s
    tz0, tz1 = 0.9 * s, 7.05 * s
    start = len(tw.verts)
    tower_shell(tw, tc + Vector((0, 0, 0)), tr, 0.08 * s, C.z + tz0, C.z + tz1, segs=24, rnoise=0.015, seed=9.0)
    # corbelled base (cone) under the turret
    lathe(tw, (tc.x, tc.y, C.z + tz0), [(0.05 * s, -0.7 * s), (tr * 0.6, -0.4 * s), (tr * 1.02, 0.0)], segs=24)
    # machicolation ring + roof
    lathe(tw, (tc.x, tc.y, C.z + tz1), [(tr, -0.25 * s), (tr + 0.1 * s, -0.05 * s), (tr + 0.12 * s, 0.08 * s),
                                         (tr * 0.9, 0.1 * s)], segs=24)
    for k in range(14):
        a = 2 * math.pi * k / 14
        box(tw, (tc.x + math.cos(a) * (tr + 0.05 * s), tc.y + math.sin(a) * (tr + 0.05 * s), C.z + tz1 - 0.3 * s),
            (0.07 * s, 0.09 * s, 0.14 * s), rot_z=a)
    rb_ = bag.bm("roof")
    hole0 = -math.pi / 2 - 1.2
    lathe(rb_, (tc.x, tc.y, C.z + tz1 + 0.05 * s), [(tr + 0.2 * s, 0.0), (tr + 0.14 * s, 0.12 * s), (tr * 0.55, 0.75 * s),
                                                  (0.07 * s, 1.45 * s), (0.0, 1.6 * s)],
          segs=26, a0=hole0 + 0.9, a1=hole0 + 2 * math.pi, rfun=lambda a, z: 1 + 0.03 * math.sin(a * 5) * (1 - z))
    lathe(tw, (tc.x + 0.02 * s, tc.y, C.z + tz1 + 1.55 * s), [(0.03 * s, 0), (0.06 * s, 0.1 * s), (0.02 * s, 0.35 * s),
                                                            (0.0, 0.45 * s)], segs=6)
    # rafters showing in the hole
    for k in range(4):
        a = hole0 + 0.12 + 0.22 * k
        p0 = Vector((tc.x + math.cos(a) * (tr + 0.15 * s), tc.y + math.sin(a) * (tr + 0.15 * s), C.z + tz1 + 0.07 * s))
        p1 = Vector((tc.x, tc.y, C.z + tz1 + 1.5 * s))
        L = 1.0 if k in (0, 2) else rnd.uniform(0.4, 0.7)
        tube(bag.bm("wood"), [p0, p0.lerp(p1, L * 0.5), p0.lerp(p1, L)], [0.025 * s] * 3, ring=4, bark=0.0)
    # buttresses at the foot
    for a in (-math.pi / 2 - 1.05, -math.pi / 2 + 0.55, math.pi - 0.2):
        for j, (h, d, w) in enumerate(((1.5, 0.55, 0.36), (0.75, 0.85, 0.34))):
            p = C + Vector((math.cos(a) * (1.4 * s + d * s * 0.5 - 0.1 * s), math.sin(a) * (1.4 * s + d * s * 0.5 - 0.1 * s),
                            h * s / 2 - 0.3 * s))
            vs = box(tw, p, (d * s, w * s, h * s + 0.6 * s), rot_z=a)
            jitter_verts(vs, 0.02 * s, 2, a + j)
    # string course mouldings at the tower foot (plinth)
    lathe(tw, (C.x, C.y, C.z), [(1.55 * s, -0.4 * s), (1.55 * s, 0.25 * s), (1.47 * s, 0.32 * s),
                                (1.42 * s, 0.35 * s)], segs=44)
    obs = bag.build(mats, name="tower")
    tower = obs["stone"]

    # ----- openings
    windows = []
    cutters = []
    # door (front, half-drowned)
    cutters.append(cutter_obj(arch_outline(0.78 * s, 0.75 * s, pointed=0.25, z0=-0.3 * s),
                              C + Vector((0, 0, 0.0)), -math.pi / 2 - 0.1, 1.0 * s, 1.7 * s))
    wdefs = [
        # (tier index, angle, width, spring height above tier base, z off, lit)
        (1, -math.pi / 2 - 0.42, 0.34 * s, 0.42 * s, 0.38 * s, 1 in lit),
        (1, -0.62, 0.3 * s, 0.38 * s, 0.45 * s, False),
        (1, math.pi + 0.3, 0.3 * s, 0.38 * s, 0.45 * s, False),
        (2, -math.pi / 2 + 0.12, 0.42 * s, 0.5 * s, 0.32 * s, 2 in lit),
        (2, -math.pi / 2 - 1.2, 0.26 * s, 0.34 * s, 0.4 * s, False),
        (2, 0.95, 0.26 * s, 0.34 * s, 0.4 * s, False),
        (3, -math.pi / 2 - 0.55, 0.26 * s, 0.32 * s, 0.25 * s, False),
        (0, -math.pi / 2 + 0.75, 0.22 * s, 0.3 * s, 1.05 * s, 0 in lit),
    ]
    for (ti, ang, w, hs, zo, is_lit) in wdefs:
        rb, rt, z0, z1 = tiers[ti]
        base = C + Vector((0, 0, z0 + zo))
        cutters.append(cutter_obj(arch_outline(w, hs, pointed=0.35, z0=0.0), base, ang, rb * 0.55, rb + 0.4 * s))
        windows.append((ti, ang, w, hs, base, is_lit, rb))
    apply_cutters(tower, cutters)

    # ----- window furniture: sill, mullion, glow panes, lights
    fb = Bag("towerwin")
    lights = []
    for (ti, ang, w, hs, base, is_lit, rb) in windows:
        rd = Vector((math.cos(ang), math.sin(ang), 0))
        sd = Vector((-math.sin(ang), math.cos(ang), 0))
        rot = Matrix.Rotation(ang - math.pi / 2, 3, "Z")
        rwin = rb * 0.97
        b = fb.begin("stone")
        # sill
        box(b, base + rd * rwin + Vector((0, 0, -0.03 * s)), (w + 0.12 * s, 0.32 * s, 0.07 * s), rot=rot)
        fb.end("stone", rnd.random())
        if w > 0.3 * s:
            b = fb.begin("iron")
            # mullion + transom
            box(b, base + rd * (rwin - 0.08 * s) + Vector((0, 0, (hs + w * 0.4) / 2)),
                (0.035 * s, 0.05 * s, hs + w * 0.45), rot=rot)
            box(b, base + rd * (rwin - 0.08 * s) + Vector((0, 0, hs * 0.62)), (w, 0.05 * s, 0.03 * s), rot=rot)
            fb.end("iron", 0.5)
        if is_lit:
            b = fb.begin("glow")
            # warm pane deep inside the window (back of a shutter-less room)
            pts = arch_outline(w * 0.95, hs, pointed=0.35, z0=0.0)
            M = Matrix.Translation(base + rd * (rb - wall * 2.0)) @ Matrix.Rotation(ang - math.pi / 2, 4, "Z")
            vs = [b.verts.new(M @ Vector((x, 0, z))) for x, z in pts]
            b.faces.new(vs)
            fb.end("glow", rnd.random())
            lights.append(point(base + rd * (rb - wall * 3.2) + Vector((0, 0, hs * 0.6)), light_power,
                                WARM, radius=0.12 * s, name="TowerLamp"))
            lights.append(point(base + rd * (rb + 0.1 * s) + Vector((0, 0, hs * 0.5)), light_power * 0.03,
                                WARM, radius=0.2 * s, name="TowerSpill"))
    wobs = fb.build(mats)

    # ----- timber beams poking out of the broken top
    tb = Bag("towertop")
    zt = C.z + tiers[3][3]
    for k in range(5):
        a = rnd.uniform(-0.6, 2.4)
        p0 = C + Vector((math.cos(a) * 0.3 * s, math.sin(a) * 0.3 * s, tiers[3][3] - 0.75 * s + rnd.uniform(0, 0.4) * s))
        d = Vector((math.cos(a), math.sin(a) * 0.6, rnd.uniform(0.2, 0.9))).normalized()
        L = rnd.uniform(0.8, 1.6) * s
        b = tb.begin("wood")
        pts = [p0 + d * L * t / 4 + Vector((0, 0, -0.05 * math.sin(t))) for t in range(5)]
        tube(b, pts, [0.032 * s] * 4 + [0.022 * s], ring=4, bark=0.15, cap=True, seed=k)
        tb.end("wood", rnd.random())
    tobs = tb.build(mats)

    # ----- ivy
    surf = SurfaceBVH([tower] + list(wobs.values()))
    ib = Bag("towerivy")
    if ivy_amt > 0:
        # climbing strands from the base, mostly on the left/front
        for k in range(int(16 * ivy_amt)):
            a = rnd.uniform(-math.pi / 2 - 1.5, -math.pi / 2 + 0.9)
            st = C + Vector((math.cos(a) * 1.5 * s, math.sin(a) * 1.5 * s, rnd.uniform(0.0, 0.6) * s))
            ivy_crawl(ib, rnd, surf, st, steps=int(rnd.uniform(25, 70) * ivy_amt), step=0.07 * s, up_bias=0.7,
                      leaf=0.11 * s, density=2.6, branch=0.1, wander=0.45, max_gap=0.5 * s)
        # curtains from cornices and the broken top
        drops = []
        for i in range(3):
            rb, rt, z0, z1 = tiers[i]
            for k in range(int(8 * ivy_amt)):
                a = rnd.gauss(-math.pi / 2 - 0.9, 0.7) if rnd.random() < 0.7 else rnd.uniform(-math.pi, 0.3)
                drops.append((a, rt + 0.2 * s, z1 + 0.18 * s, rnd.uniform(0.6, 1.9) * s))
        for k in range(int(14 * ivy_amt)):
            a = rnd.uniform(-math.pi - 0.3, 0.6)
            f = tiers[3]
            drops.append((a, f[1] + 0.05 * s, f[3] - 0.25 * s, rnd.uniform(1.0, 3.2) * s))
        for (a, r, z, L) in drops:
            st = C + Vector((math.cos(a) * r, math.sin(a) * r, z))
            ivy_crawl(ib, rnd, surf, st, steps=int(L / (0.07 * s)), step=0.07 * s, leaf=0.115 * s, density=3.2,
                      branch=0.12, hang=True, off=0.05 * s)
    iobs = ib.build(mats)

    # ----- small tree + moss crowning the ruin
    cobs = {}
    if top_tree:
        cb = Bag("towercrown")
        swamp_tree(cb, rnd, C + Vector((-0.25 * s, 0.1, tiers[3][3] - 0.85 * s)), 2.6 * s, lean=-0.25, moss=1.2,
                   leaves=1.3, r0=0.07 * s, trunk_frac=0.35, leaf_size=0.07 * s, buttress=0.5,
                   style=dict(spread=(0.7, 1.4), droop=0.18))
        cobs = cb.build(mats)
    return dict(tower=tower, windows=wobs, top=tobs, ivy=iobs, crown=cobs, lights=lights, tiers=tiers)


# ===================================================================== ARCHWAY
def ruined_archway(mats, rnd, C, s=1.0, ivy_amt=1.0, key="stone2"):
    """Gothic portal: piers with colonnettes and pinnacles, three receding
    orders of pointed voussoirs, tracery in the arch head, a steep gable,
    and a ruined arcade receding to the right."""
    C = Vector(C)
    bag = Bag("arch")
    r, e = 1.2 * s, 0.5 * s
    spring = 2.75 * s
    pw, pd = 0.85 * s, 1.0 * s
    half = r + pw
    o1, o2, o3 = 0.3 * s, 0.24 * s, 0.13 * s
    apex = lambda add: math.sqrt((r + e + add) ** 2 - e * e)
    wall_top = spring + apex(o1 + o2 + o3) + 0.25 * s
    P = Vector((C.x, C.y, C.z + spring))
    # ---- piers (stepped plinth, shaft, impost) + colonnettes
    for side in (-1, 1):
        cx = C.x + side * (r + pw / 2)
        b = bag.begin(key)
        box(b, (cx, C.y, C.z + 0.22 * s), (pw + 0.3 * s, pd + 0.3 * s, 0.44 * s))
        box(b, (cx, C.y, C.z + 0.5 * s), (pw + 0.16 * s, pd + 0.16 * s, 0.12 * s))
        top = wall_top if side < 0 else spring + 1.3 * s
        box(b, (cx, C.y, C.z + (0.55 * s + top) / 2), (pw, pd, top - 0.55 * s))
        box(b, (cx, C.y, C.z + spring - 0.04 * s), (pw + 0.14 * s, pd + 0.14 * s, 0.09 * s))
        # buttress stepping out on the outside
        box(b, (cx + side * (pw / 2 + 0.18 * s), C.y + 0.1 * s, C.z + 1.1 * s), (0.36 * s, pd * 0.8, 2.2 * s))
        vs = box(b, (cx + side * (pw / 2 + 0.12 * s), C.y + 0.1 * s, C.z + 2.35 * s), (0.25 * s, pd * 0.7, 0.4 * s),
                 rot=Matrix.Rotation(side * 0.5, 3, "Y"))
        bag.end(key, rnd.random())
        for k, dx in enumerate((0.0, 0.22)):
            column(bag, rnd, key, (C.x + side * (r + 0.07 * s + dx * s), C.y - pd / 2 - 0.02 * s + k * 0.12 * s,
                                   C.z + 0.5 * s), spring - 0.4 * s, 0.075 * s, plinth=False, flutes=0)
    # ---- arch orders (right side upper blocks missing in the outer orders)
    pointed_voussoirs(bag, rnd, key, P, r, e, o1, pd, n=17, missing=(), keystone=1.1)
    pointed_voussoirs(bag, rnd, key, P, r, e + 0.0, o1 + o2, pd * 0.7, n=21, missing={4, 5}, ymove=-0.12 * s)
    # hood moulding: thin projecting ring in front
    rr = r + o1 + o2 * 0.95
    pointed_voussoirs(bag, rnd, key, P, rr, e, o3, 0.22 * s, n=27, missing={3, 4, 5, 6}, gap=0.004,
                      keystone=1.0, ymove=-pd * 0.42, jit=0.006)
    # ---- tracery in the arch head: rose ring + central mullion + two lancets (right one broken)
    az = apex(0)
    rc = Vector((C.x, C.y, P.z + az * 0.52))
    b = bag.begin(key)
    rose_r = 0.42 * s
    lathe_ring = []
    segs = 20
    for k in range(segs):
        if 3 <= k <= 6:
            continue  # broken piece of the rose
        a0, a1 = 2 * math.pi * k / segs, 2 * math.pi * (k + 1) / segs
        pts = []
        for j in range(3):
            a = a0 + (a1 - a0) * j / 2
            pts.append((math.cos(a) * rose_r, math.sin(a) * rose_r))
        for j in range(2, -1, -1):
            a = a0 + (a1 - a0) * j / 2
            pts.append((math.cos(a) * (rose_r + 0.08 * s), math.sin(a) * (rose_r + 0.08 * s)))
        prism(b, [(rc.x + x, rc.z + z) for x, z in pts], rc.y - 0.08 * s, rc.y + 0.08 * s)
    # foils (cusps) inside the rose: three small circles
    for q in range(3):
        a = math.pi / 2 + q * 2 * math.pi / 3
        cc = rc + Vector((math.cos(a) * rose_r * 0.45, 0, math.sin(a) * rose_r * 0.45))
        if q == 2:
            continue
        pts = []
        for j in range(14):
            aa = 2 * math.pi * j / 14
            pts.append((math.cos(aa) * 0.2 * s, math.sin(aa) * 0.2 * s))
        ptsi = [(x * 0.72, z * 0.72) for x, z in reversed(pts)]
        # ring as 14 small blocks
        for j in range(14):
            j2 = (j + 1) % 14
            quad = [pts[j], pts[j2], (pts[j2][0] * 0.72, pts[j2][1] * 0.72), (pts[j][0] * 0.72, pts[j][1] * 0.72)]
            prism(b, [(cc.x + x, cc.z + z) for x, z in quad], rc.y - 0.06 * s, rc.y + 0.06 * s)
    # central mullion
    box(b, (C.x, C.y, P.z + (az * 0.52 - rose_r) / 2 - 0.0 * s), (0.11 * s, 0.16 * s, az * 0.52 - rose_r + 0.1 * s))
    bag.end(key, 0.4)
    # sub-lancets under the rose
    for side in (-1,):
        cx = C.x + side * r * 0.5
        pointed_voussoirs(bag, rnd, key, (cx, C.y, P.z - 0.05 * s), r * 0.5 - 0.06 * s, 0.22 * s, 0.09 * s,
                          0.14 * s, n=9, keystone=1.0, gap=0.0, jit=0.004)
    pointed_voussoirs(bag, rnd, key, (C.x + r * 0.5, C.y, P.z - 0.05 * s), r * 0.5 - 0.06 * s, 0.22 * s,
                      0.09 * s, 0.14 * s, n=9, missing={4, 5, 6, 7, 8}, keystone=1.0, gap=0.0, jit=0.004)
    # ---- wall / spandrels around the arch (right part collapsed, stepped)
    ro = o1 + o2
    arc = [arch_pt(t / 24, r, e, ro) for t in range(25)]       # right springer -> apex -> left springer
    left = [(x, z) for (x, z) in arc if x <= 0.0]
    b = bag.begin(key)
    pts = [(-half, 0.0), (-half, wall_top - spring), (0.0, wall_top - spring)] + \
        [(x, z) for (x, z) in left if x > -r - ro + 1e-4][1:] + [(-r - ro, 0.0)]
    pts = [(x, z) for (x, z) in pts]
    prism(b, [(C.x + x, P.z + z) for x, z in pts], C.y - pd * 0.3, C.y + pd * 0.45)
    right = [(x, z) for (x, z) in arc if x >= 0.0]
    cut = [p for p in right if p[1] < apex(ro) * 0.55]
    hi = cut[-1][1]
    pts = [(r + ro, 0.0), (half, 0.0), (half, 1.3 * s), (half - 0.32 * s, 1.3 * s), (half - 0.32 * s, 1.55 * s),
           (cut[-1][0] + 0.25 * s, 1.55 * s), (cut[-1][0] + 0.25 * s, hi)] + list(reversed(cut))[:-1]
    prism(b, [(C.x + x, P.z + z) for x, z in pts], C.y - pd * 0.3, C.y + pd * 0.45)
    bag.end(key, rnd.random())
    # ---- gable (wimperg) over the arch: left half intact with coping, right broken
    gz0 = wall_top - 0.7 * s
    gz1 = wall_top + 1.7 * s
    gw = half - 0.1 * s
    b = bag.begin(key)
    gpts = [(-gw, gz0), (0.0, gz0), (0.0, gz1)]
    prism(b, [(C.x + x, C.z + z) for x, z in gpts], C.y - pd * 0.48, C.y - pd * 0.2)
    gpts = [(0.0, gz0), (gw * 0.55, gz0), (gw * 0.55, gz0 + 0.3 * s), (gw * 0.3, gz0 + 0.3 * s),
            (gw * 0.3, gz0 + 0.85 * s), (0.08 * s, gz0 + 0.85 * s), (0.0, gz1 - 0.35 * s)]
    prism(b, [(C.x + x, C.z + z) for x, z in gpts], C.y - pd * 0.48, C.y - pd * 0.2)
    # coping blocks with crockets along the left slope
    n = 8
    for k in range(n):
        t0, t1 = k / n, (k + 1) / n - 0.01
        x0, z0 = -gw + gw * t0, gz0 + (gz1 - gz0) * t0
        x1, z1 = -gw + gw * t1, gz0 + (gz1 - gz0) * t1
        mx, mz = (x0 + x1) / 2, (z0 + z1) / 2
        ang = math.atan2(z1 - z0, x1 - x0)
        box(b, (C.x + mx, C.y - pd * 0.34, C.z + mz + 0.05 * s), (math.hypot(x1 - x0, z1 - z0), 0.4 * s, 0.13 * s),
            rot=Matrix.Rotation(-ang, 3, "Y"))
        vs = box(b, (C.x + mx - 0.04 * s, C.y - pd * 0.34, C.z + mz + 0.17 * s), (0.12 * s, 0.14 * s, 0.14 * s))
        jitter_verts(vs, 0.04 * s, 6, k)
    # finial on the apex
    lathe(b, (C.x, C.y - pd * 0.34, C.z + gz1 - 0.05 * s), [(0.08 * s, 0), (0.16 * s, 0.12 * s), (0.05 * s, 0.3 * s),
                                                          (0.12 * s, 0.38 * s), (0.0, 0.55 * s)], segs=8)
    # blind trefoil carving in the gable: a recessed small pointed niche
    bag.end(key, 0.7)
    # ---- pinnacles on the piers
    pinnacle(bag, rnd, key, (C.x - half + pw / 2, C.y, C.z + wall_top), 0.5 * s, 2.3 * s)
    pinnacle(bag, rnd, key, (C.x + half - pw / 2, C.y, C.z + spring + 1.3 * s), 0.5 * s, 2.3 * s, broken=True)
    # ---- platform / steps
    b = bag.begin(key)
    for k in range(3):
        vs = box(b, (C.x + 0.4 * s, C.y + 0.3 * s, C.z - 0.12 * s - k * 0.17 * s),
                 (2 * half + 1.6 * s + k * 0.8 * s, pd + 1.2 * s + k * 0.7 * s, 0.18 * s))
        jitter_verts(vs, 0.03 * s, 1.0, k)
    bag.end(key, 0.6)
    # fallen blocks
    for k in range(8):
        b = bag.begin(key)
        p = Vector((C.x + rnd.uniform(0.8, 3.4) * s, C.y + rnd.uniform(-1.6, 0.4) * s, C.z + rnd.uniform(-0.2, 0.0) * s))
        vs = box(b, p, (rnd.uniform(0.25, 0.5) * s, rnd.uniform(0.25, 0.45) * s, rnd.uniform(0.2, 0.3) * s),
                 rot=Matrix.Rotation(rnd.uniform(-0.5, 0.5), 3, "Y") @ Matrix.Rotation(rnd.uniform(0, 3), 3, "Z"))
        jitter_verts(vs, 0.03 * s, 3.0, k)
        bag.end(key, rnd.random())
    # ---- ruined arcade receding to the right
    bays = [(0.0, 2.55, True, True), (1.55, 2.5, True, True), (3.1, 2.45, True, False), (4.6, 1.3, False, False),
            (6.0, 2.4, True, False)]
    x0 = C.x + half + 0.75 * s
    tops = []
    for k, (dx, h, whole, arch_next) in enumerate(bays):
        bx = x0 + dx * s
        by = C.y + (0.5 + 0.38 * k) * s
        hh = h * s
        if whole:
            column(bag, rnd, key, (bx, by, C.z - 0.1 * s), hh, 0.12 * s, flutes=0)
        else:
            column(bag, rnd, key, (bx, by, C.z - 0.1 * s), hh + 0.3 * s, 0.12 * s, broken=hh, flutes=0)
        tops.append((bx, by, C.z - 0.1 * s + hh))
        if arch_next and k + 1 < len(bays):
            span = (bays[k + 1][0] - dx) * s
            ax = bx + span / 2
            pointed_voussoirs(bag, rnd, key, (ax, by + 0.19 * s, C.z - 0.1 * s + hh + 0.1 * s), span / 2 - 0.05 * s,
                              0.25 * s, 0.17 * s, 0.32 * s, n=11, keystone=1.1, missing=() if k < 1 else {7, 8, 9, 10})
            if k == 0:
                b = bag.begin(key)
                # wall above the first bay arch, ragged top
                ap = math.sqrt((span / 2 - 0.05 * s + 0.25 * s + 0.17 * s) ** 2 - (0.25 * s) ** 2)
                zz = C.z - 0.1 * s + hh + 0.1 * s
                wpts = [(bx - 0.1 * s, zz), (bx - 0.1 * s, zz + ap + 0.35 * s), (bx + span * 0.35, zz + ap + 0.5 * s),
                        (bx + span * 0.6, zz + ap + 0.2 * s), (bx + span + 0.05 * s, zz + ap - 0.1 * s),
                        (bx + span + 0.05 * s, zz)]
                prism(b, wpts, by + 0.32 * s, by + 0.48 * s)
                bag.end(key, 0.5)
    # a fallen column leaning against the last standing one
    b = bag.begin(key)
    fx = x0 + 5.3 * s
    lathe(b, (0, 0, 0), [(0.12 * s, 0), (0.12 * s, 2.3 * s)], segs=14, cap_top=True, cap_bot=True)
    bag.end(key, 0.3)
    obs = bag.build(mats)
    arch = obs[key]
    # place the fallen column: it was built at origin into the same mesh -> move its verts
    me = arch.data
    import numpy as np
    co = np.zeros(len(me.vertices) * 3)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    n_fall = 14 * 2
    tail = co[-n_fall:]
    M = Matrix.Translation((fx - 0.9 * s, C.y + 2.0 * s, C.z - 0.15 * s)) @ Matrix.Rotation(-0.95, 4, "Y")
    for i in range(len(tail)):
        tail[i] = M @ Vector(tail[i])
    co[-n_fall:] = tail
    me.vertices.foreach_set("co", co.ravel())
    me.update()
    # ---- ivy curtains and climbers
    surf = SurfaceBVH([arch])
    ib = Bag("archivy")
    if ivy_amt:
        for k in range(int(26 * ivy_amt)):
            t = rnd.uniform(0.45, 1.0) if rnd.random() < 0.75 else rnd.uniform(0.0, 0.45)
            x, z = arch_pt(t, r, e, o1 + o2 + o3)
            st = Vector((C.x + x, C.y - pd * 0.55, P.z + z + 0.04 * s))
            ivy_crawl(ib, rnd, surf, st, steps=int(rnd.uniform(8, 40)), step=0.07 * s, leaf=0.1 * s,
                      density=2.6, branch=0.06, hang=True, off=0.05 * s)
        for k in range(int(12 * ivy_amt)):
            st = Vector((C.x - half + rnd.uniform(0, pw), C.y - pd / 2 - 0.08 * s, C.z + wall_top - rnd.uniform(0, 0.3)))
            ivy_crawl(ib, rnd, surf, st, steps=int(rnd.uniform(15, 55)), step=0.07 * s, leaf=0.1 * s,
                      density=2.6, branch=0.06, hang=True, off=0.05 * s)
        for k in range(int(12 * ivy_amt)):
            side = -1 if rnd.random() < 0.7 else 1
            st = Vector((C.x + side * (r + pw * rnd.uniform(0, 1.2)), C.y - pd / 2 - 0.05 * s, C.z + rnd.uniform(0.3, 0.8) * s))
            ivy_crawl(ib, rnd, surf, st, steps=int(rnd.uniform(20, 60)), step=0.07 * s, up_bias=0.8,
                      leaf=0.09 * s, density=2.0, branch=0.12, max_gap=0.5 * s)
        for (bx, by, tz) in tops:
            for q in range(2):
                st = Vector((bx + rnd.uniform(-0.1, 0.1), by - 0.2 * s, tz + 0.05))
                ivy_crawl(ib, rnd, surf, st, steps=int(rnd.uniform(8, 30)), step=0.07 * s, leaf=0.09 * s,
                          density=2.4, branch=0.05, hang=True, off=0.04 * s)
    iobs = ib.build(mats)
    tb = Bag("archtree")
    swamp_tree(tb, rnd, (C.x - half + 0.3 * s, C.y + 0.2 * s, C.z + wall_top - 0.2 * s), 2.0 * s, lean=-0.35, moss=1.2,
               leaves=1.4, r0=0.06 * s, trunk_frac=0.3, leaf_size=0.07 * s, buttress=0.4,
               style=dict(spread=(0.6, 1.3), droop=0.2))
    tobs = tb.build(mats)
    return dict(arch=arch, ivy=iobs, tree=tobs, spring=spring, wall_top=wall_top, half=half, gable=gz1)


# ===================================================================== DISTANT CITY
def spire_tower(bag, rnd, key, base, w, h, spire=1.0, broken=False, roof_key=None, lit=None, dome=False):
    """Square tower in stages with corner buttresses, belfry openings (cut as
    dark recesses) and a tall needle spire (or a broken stump)."""
    B = Vector(base)
    b = bag.begin(key)
    stages = 3
    z = 0.0
    ww = w
    for i in range(stages):
        hh = h * (0.42, 0.33, 0.25)[i]
        box(b, B + Vector((0, 0, z + hh / 2)), (ww, ww, hh))
        # string course
        box(b, B + Vector((0, 0, z + hh)), (ww * 1.1, ww * 1.1, h * 0.015))
        # corner buttresses (lower stages)
        if i < 2:
            for sx in (-1, 1):
                vs = box(b, B + Vector((sx * ww * 0.5, -ww * 0.5, z + hh * 0.45)), (ww * 0.16, ww * 0.16, hh * 0.9))
        z += hh
        ww *= 0.86
    if broken:
        vs = box(b, B + Vector((ww * 0.2, 0, z + h * 0.05)), (ww * 0.7, ww * 0.9, h * 0.12),
                 rot=Matrix.Rotation(0.3, 3, "Y"))
        jitter_verts(vs, ww * 0.12, 3, B.x)
    elif dome:
        lathe(b, B + Vector((0, 0, z)), [(ww * 0.55, 0), (ww * 0.58, h * 0.04)] +
              [(ww * 0.58 * math.cos(a), h * 0.04 + ww * 0.75 * math.sin(a)) for a in (0.4, 0.8, 1.2, 1.45)] +
              [(ww * 0.06, h * 0.04 + ww * 0.78), (0.0, h * 0.04 + ww * 1.3)], segs=12, cap_bot=True)
    else:
        # corner pinnacles + spire
        for sx in (-1, 1):
            for sy in (-1, 1):
                lathe(b, B + Vector((sx * ww * 0.45, sy * ww * 0.45, z)), [(ww * 0.09, 0), (0.0, h * 0.14 * spire)], segs=4,
                      cap_bot=True)
        lathe(b, B + Vector((0, 0, z)), [(ww * 0.56, 0), (ww * 0.44, h * 0.07), (ww * 0.2, h * 0.32 * spire), (0.0, h * 0.5 * spire)], segs=8,
              a0=math.pi / 8, a1=math.pi / 8 + 2 * math.pi, cap_bot=True)
    bag.end(key, rnd.random())
    # belfry openings: recessed dark arches on the front face
    ob = bag.begin("void")
    z_b = h * 0.42 + h * 0.33 * 0.35
    for sx in ((-0.22, 0.22) if w > 0.5 else (0.0,)):
        pts = arch_outline(w * 0.18, h * 0.1, pointed=0.3, z0=0.0)
        prism(ob, [(B.x + sx * w + x, B.z + z_b + zz) for x, zz in pts], B.y - w * 0.43 - 0.02, B.y - w * 0.4)
    bag.end("void", 0.0)
    if lit:
        gb = bag.begin("glow")
        pts = arch_outline(w * 0.13, h * 0.045, pointed=0.3, z0=0.0)
        zz0 = h * lit
        prism(gb, [(B.x + x, B.z + zz0 + zz) for x, zz in pts], B.y - w * 0.52, B.y - w * 0.5)
        bag.end("glow", rnd.random())
        return B + Vector((0, -w * 0.6, zz0 + h * 0.06))
    return None


def round_tower(bag, rnd, key, base, r, h, roof=True, broken=False, roof_key="roof"):
    B = Vector(base)
    b = bag.begin(key)
    if broken:
        ph = rnd.uniform(0, 6)
        top = lambda a: B.z + h - h * 0.25 * (0.5 + 0.5 * math.sin(a + ph)) * (0.6 + 0.4 * math.sin(a * 3 + ph))
        tower_shell(b, B, r, r * 0.18, B.z, B.z + h, segs=20, top_fn=top, rnoise=0.02, nz=4)
    else:
        lathe(b, B, [(r * 1.05, 0), (r, h * 0.1), (r * 0.97, h)], segs=16)
        lathe(b, B + Vector((0, 0, h)), [(r * 0.97, 0), (r * 1.12, h * 0.03), (r * 1.12, h * 0.07), (r * 0.9, h * 0.08)],
              segs=16)
    bag.end(key, rnd.random())
    if roof and not broken:
        rb = bag.begin(roof_key)
        lathe(rb, B + Vector((0, 0, h + h * 0.07)), [(r * 1.18, 0), (r * 0.5, h * 0.25), (0.0, h * 0.6)], segs=12,
              cap_bot=True)
        bag.end(roof_key, rnd.random())


def cathedral(bag, rnd, key, base, s=1.0, roof_key="roof"):
    """Ruined cathedral: nave with clerestory and flying buttresses, a partly
    collapsed roof (bare ribs), twin west towers — one spired, one broken."""
    B = Vector(base)
    L, Wn, Hn = 6.0 * s, 1.6 * s, 2.6 * s
    b = bag.begin(key)
    # nave walls (along X), aisle walls lower
    box(b, B + Vector((L / 2, 0, Hn / 2)), (L, Wn, Hn))
    box(b, B + Vector((L / 2, 0, Hn * 0.3)), (L, Wn * 1.8, Hn * 0.6))
    # flying buttresses
    for i in range(6):
        x = B.x + 0.5 * s + i * L / 6
        for sy in (-1,):
            box(b, Vector((x, B.y + sy * Wn * 1.05, B.z + Hn * 0.45)), (0.18 * s, 0.25 * s, Hn * 0.9))
            vs = box(b, Vector((x, B.y + sy * Wn * 0.75, B.z + Hn * 0.82)), (0.09 * s, 0.6 * s, 0.09 * s),
                     rot=Matrix.Rotation(-0.6, 3, "X"))
            lathe(b, Vector((x, B.y + sy * Wn * 1.05, B.z + Hn * 0.9)), [(0.07 * s, 0), (0.0, 0.45 * s)], segs=4,
                  cap_bot=True)
    bag.end(key, rnd.random())
    # roof: intact gable over the east third, bare ribs over the rest
    rb = bag.begin(roof_key)
    x0, x1 = B.x + L * 0.62, B.x + L
    prism(rb, [(-Wn * 0.6, 0), (Wn * 0.6, 0), (0, Hn * 0.45)], 0, 1,
          Matrix.Translation((x1, B.y, B.z + Hn)) @ Matrix.Rotation(math.pi / 2, 4, "Z") @
          Matrix.Diagonal((1, x1 - x0, 1, 1)))
    bag.end(roof_key, rnd.random())
    wb = bag.begin("wood")
    for i in range(9):
        x = B.x + 1.6 * s + i * 0.3 * s
        if rnd.random() < 0.3:
            continue
        pts = [Vector((x, B.y - Wn * 0.55, B.z + Hn)), Vector((x, B.y, B.z + Hn + Hn * 0.45)),
               Vector((x, B.y + Wn * 0.55, B.z + Hn))]
        if rnd.random() < 0.4:
            pts = pts[:2]
        tube(wb, pts, [0.03 * s] * len(pts), ring=4, bark=0.0)
    bag.end("wood", 0.5)
    # west towers
    spire_tower(bag, rnd, key, (B.x - 0.5 * s, B.y - 0.2 * s, B.z), 1.0 * s, 4.6 * s, spire=1.1)
    spire_tower(bag, rnd, key, (B.x - 0.5 * s, B.y + 1.4 * s, B.z), 1.0 * s, 3.8 * s, broken=True)
    # crossing tower stump
    round_tower(bag, rnd, key, (B.x + L * 0.55, B.y, B.z + Hn), 0.55 * s, 1.0 * s, broken=True)


def aqueduct(bag, rnd, key, x0, x1, y, z, h, span=1.4, depth=0.5, tiers=2, gaps=(), ruin_fn=None):
    """Two-tier arcade bridge; `gaps` = list of (xa, xb) collapsed stretches."""
    def gapped(x):
        return any(a <= x <= b for a, b in gaps)
    n = int((x1 - x0) / span)
    th = h / tiers
    for t in range(tiers):
        zz = z + t * th
        sp = span / (1 + t)
        m = int((x1 - x0) / sp)
        for i in range(m):
            xa = x0 + i * sp
            xc = xa + sp / 2
            if gapped(xc):
                continue
            b = bag.begin(key)
            pw = sp * 0.22
            box(b, (xa + pw / 2, y, zz + th * 0.35), (pw, depth, th * 0.7))
            if not gapped(xa + sp) and i == m - 1:
                box(b, (xa + sp - pw / 2, y, zz + th * 0.35), (pw, depth, th * 0.7))
            # arch spandrel block with arch hole: approximate with voussoirs + top deck
            bag.end(key, rnd.random())
            pointed_voussoirs(bag, rnd, key, (xc + pw / 2 - pw / 2, y, zz + th * 0.7 - (sp / 2 - pw / 2) * 0.1),
                              sp / 2 - pw / 2, 0.0, th * 0.12, depth, n=7, keystone=1.0, gap=0.0, jit=0.0)
            b = bag.begin(key)
            box(b, (xc, y, zz + th - th * 0.06), (sp, depth * 1.05, th * 0.12))
            # fill spandrels
            box(b, (xa + pw * 0.9, y, zz + th * 0.84), (pw * 1.4, depth * 0.95, th * 0.2))
            bag.end(key, rnd.random())
    # ragged ends at gaps
    for a, bb in gaps:
        for xe, sgn in ((a, -1), (bb, 1)):
            b = bag.begin(key)
            for k in range(4):
                vs = box(b, (xe + sgn * rnd.uniform(0, 0.25), y, z + h * rnd.uniform(0.5, 1.0)),
                         (0.25, depth, rnd.uniform(0.1, 0.3)))
                jitter_verts(vs, 0.05, 3, xe + k)
            bag.end(key, rnd.random())


def house(bag, rnd, key, base, w, d, h, roof_key="roof", ruined=False):
    B = Vector(base)
    b = bag.begin(key)
    box(b, B + Vector((0, 0, h / 2)), (w, d, h))
    bag.end(key, rnd.random())
    rb = bag.begin(roof_key)
    if ruined:
        prism(rb, [(-w * 0.55, 0), (w * 0.1, 0), (-w * 0.05, h * 0.55)], B.y - d * 0.55, B.y + d * 0.55,
              Matrix.Translation((B.x, 0, B.z + h)))
    else:
        prism(rb, [(-w * 0.58, 0), (w * 0.58, 0), (0, h * 0.7)], B.y - d * 0.55, B.y + d * 0.55,
              Matrix.Translation((B.x, 0, B.z + h)))
    bag.end(roof_key, rnd.random())
