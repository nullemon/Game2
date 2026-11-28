"""Lantern Mire hero architecture: the overgrown ruined tower, the ornate
ruined archway + colonnade, and distant ruined-city pieces."""
import math
import random

import bpy
import bmesh
from mathutils import Vector, Matrix, noise

from mire_kit import (Bag, box, lathe, prism, arch_outline, tower_shell, stepped_top, column,
                      voussoir_arch, jitter_verts, SurfaceBVH, ivy_crawl, swamp_tree, point, tube,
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
        (1, -0.25, 0.3 * s, 0.38 * s, 0.45 * s, False),
        (1, math.pi + 0.3, 0.3 * s, 0.38 * s, 0.45 * s, False),
        (2, -math.pi / 2 + 0.12, 0.42 * s, 0.5 * s, 0.32 * s, 2 in lit),
        (2, -math.pi / 2 - 1.2, 0.26 * s, 0.34 * s, 0.4 * s, False),
        (2, 0.4, 0.26 * s, 0.34 * s, 0.4 * s, False),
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
            lights.append(point(base + rd * (rb + 0.1 * s) + Vector((0, 0, hs * 0.5)), light_power * 0.08,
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
        tube(b, pts, [0.05 * s] * 4 + [0.035 * s], ring=4, bark=0.15, cap=True, seed=k)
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
                      leaf=0.085 * s, density=1.8, branch=0.1, wander=0.45, max_gap=0.5 * s)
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
            ivy_crawl(ib, rnd, surf, st, steps=int(L / (0.07 * s)), step=0.07 * s, leaf=0.085 * s, density=2.4,
                      branch=0.05, hang=True, off=0.05 * s)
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
def ruined_archway(mats, rnd, C, s=1.0, ivy_amt=1.0):
    """Monumental archway: two piers with attached columns, double archivolt of
    voussoirs, spandrels, broken attic; right side partly collapsed."""
    C = Vector(C)
    bag = Bag("arch")
    key = "stone2"
    pw, pd = 0.78 * s, 0.9 * s           # pier width/depth
    ri, ro = 1.32 * s, 1.78 * s          # arch radii
    spring = 3.05 * s
    half = ri + pw                         # outer half width
    attic = spring + ro + 0.55 * s
    # piers
    for side in (-1, 1):
        cx = C.x + side * (ri + pw / 2)
        b = bag.begin(key)
        box(b, (cx, C.y, C.z + 0.25 * s), (pw + 0.22 * s, pd + 0.22 * s, 0.5 * s))           # plinth
        box(b, (cx, C.y, C.z + 0.55 * s), (pw + 0.12 * s, pd + 0.12 * s, 0.12 * s))
        ph = spring - 0.6 * s if side < 0 else spring - 0.6 * s
        vs = box(b, (cx, C.y, C.z + 0.6 * s + ph / 2), (pw, pd, ph))
        # impost moulding
        box(b, (cx, C.y, C.z + spring - 0.05 * s), (pw + 0.16 * s, pd + 0.16 * s, 0.1 * s))
        box(b, (cx, C.y, C.z + spring + 0.03 * s), (pw + 0.24 * s, pd + 0.22 * s, 0.07 * s))
        bag.end(key, rnd.random())
        # attached columns on the front face of each pier
        column(bag, rnd, key, (cx + side * pw * 0.62, C.y - pd * 0.55, C.z + 0.5 * s), spring - 0.5 * s,
               0.15 * s, plinth=True)
    # arch: inner voussoir ring + thinner moulded archivolt; right side broken
    voussoir_arch(bag, rnd, key, (C.x, C.y, C.z + spring), ri, ro, pd, n=17, missing={13, 14},
                  drop={12: (-0.03 * s, 0.04)}, keystone=1.12)
    voussoir_arch(bag, rnd, key, (C.x, C.y - pd * 0.5 - 0.04 * s, C.z + spring), ro + 0.02 * s, ro + 0.2 * s,
                  0.14 * s, n=26, missing={18, 19, 20, 21, 22}, keystone=1.0, gap=0.006)
    # spandrels: left full, right broken & stepped
    for side in (-1, 1):
        pts = []
        steps = 10
        if side < 0:
            outer_x = -half
            pts.append((outer_x, spring))
            pts.append((outer_x, attic))
            pts.append((0.0, attic))
            pts.append((0.0, spring + ro))
            for i in range(1, steps):
                a = math.pi / 2 + (math.pi / 2) * i / steps
                pts.append((math.cos(a) * ro, spring + math.sin(a) * ro))
            pts.append((-ro, spring))
        else:
            # broken: stepped jagged top descending to the right
            pts.append((ro, spring))
            for i in range(1, steps):
                a = (math.pi / 2) * (1 - i / steps) * 0 + (math.pi / 2) * i / steps
                pass
            pts = [(ro, spring)]
            arc = [(math.cos(a) * ro, spring + math.sin(a) * ro) for a in
                   [(math.pi / 2) * (1 - i / steps) for i in range(steps + 1)]][::-1]
            # arc from (ro, spring) up to (0, spring+ro): keep only up to ~55deg (collapsed above)
            arc = [(math.cos(a) * ro, spring + math.sin(a) * ro) for a in [0.0, 0.15, 0.3, 0.45, 0.62]]
            pts = list(reversed(arc))  # from top-of-break down to spring
            pts = [(half, spring), (half, spring + 1.0 * s), (half - 0.3 * s, spring + 1.0 * s),
                   (half - 0.3 * s, spring + 1.25 * s), (half - 0.62 * s, spring + 1.25 * s),
                   (half - 0.62 * s, spring + 1.5 * s), (arc[-1][0] + 0.12 * s, spring + 1.5 * s)]
            pts += list(reversed(arc))
            pts.append((ro, spring))
        b = bag.begin(key)
        prism(b, [(C.x + x, C.z + z) for x, z in pts], C.y - pd / 2 + 0.04 * s, C.y + pd / 2 - 0.04 * s)
        bag.end(key, rnd.random())
    # attic cornice (left 2/3 only) + broken entablature blocks
    b = bag.begin(key)
    box(b, (C.x - half * 0.38, C.y, attic + 0.08 * s + C.z), (half * 1.3, pd + 0.24 * s, 0.16 * s))
    box(b, (C.x - half * 0.4, C.y, attic + 0.22 * s + C.z), (half * 1.24, pd + 0.1 * s, 0.14 * s))
    vs = box(b, (C.x - half * 0.7, C.y, attic + 0.5 * s + C.z), (half * 0.55, pd * 0.8, 0.42 * s))
    jitter_verts(vs, 0.03 * s, 2.0, 3)
    bag.end(key, 0.3)
    # fallen voussoirs / blocks at the foot (in the water) on the right
    for k in range(7):
        b = bag.begin(key)
        p = Vector((C.x + rnd.uniform(0.6, 3.2) * s, C.y + rnd.uniform(-1.4, 0.6) * s, C.z + rnd.uniform(-0.15, 0.05) * s))
        vs = box(b, p, (rnd.uniform(0.3, 0.55) * s, rnd.uniform(0.3, 0.5) * s, rnd.uniform(0.22, 0.34) * s),
                 rot=Matrix.Rotation(rnd.uniform(-0.5, 0.5), 3, "Y") @ Matrix.Rotation(rnd.uniform(0, 3), 3, "Z"))
        jitter_verts(vs, 0.03 * s, 3.0, k)
        bag.end(key, rnd.random())
    # stepped platform the arch stands on
    b = bag.begin(key)
    for k in range(3):
        box(b, (C.x, C.y + 0.1 * s, C.z - 0.15 * s - k * 0.18 * s), (2 * half + 0.8 * s + k * 0.7 * s,
                                                                      pd + 0.9 * s + k * 0.6 * s, 0.2 * s))
    bag.end(key, 0.6)
    # colonnade receding to the right behind the arch
    cols = []
    for k, (dx, dy, h, br) in enumerate([(3.15, 1.0, 3.6, None), (4.25, 1.4, 3.6, None), (5.35, 1.8, 3.6, 2.4),
                                          (6.45, 2.2, 3.6, 1.1), (7.5, 2.6, 3.6, None)]):
        base = (C.x + dx * s, C.y + dy * s, C.z - 0.1 * s)
        column(bag, rnd, key, base, h * s, 0.17 * s, broken=None if br is None else br * s)
        cols.append((base, h * s, br))
    # architrave over the first two columns (and a fragment over the last)
    b = bag.begin(key)
    xa, xb = C.x + 3.0 * s, C.x + 4.45 * s
    vs = box(b, ((xa + xb) / 2, C.y + 1.2 * s, C.z + 3.6 * s + 0.12 * s), (xb - xa + 0.3 * s, 0.4 * s, 0.26 * s),
             rot=Matrix.Rotation(-0.02, 3, "Y"))
    jitter_verts(vs, 0.02 * s, 2, 5)
    box(b, ((xa + xb) / 2 - 0.05 * s, C.y + 1.2 * s, C.z + 3.6 * s + 0.31 * s), (xb - xa + 0.1 * s, 0.46 * s, 0.12 * s))
    vs = box(b, (C.x + 7.7 * s, C.y + 2.6 * s, C.z + 3.6 * s + 0.12 * s), (0.9 * s, 0.4 * s, 0.26 * s),
             rot=Matrix.Rotation(0.12, 3, "Y"))
    jitter_verts(vs, 0.02 * s, 2, 6)
    # wall stub linking pier to colonnade
    vs = box(b, (C.x + half + 0.45 * s, C.y + 0.5 * s, C.z + 0.8 * s), (0.9 * s, 0.4 * s, 1.6 * s))
    jitter_verts(vs, 0.04 * s, 1.2, 7)
    bag.end(key, 0.5)
    obs = bag.build(mats)
    arch = obs[key]
    # ivy
    surf = SurfaceBVH([arch])
    ib = Bag("archivy")
    if ivy_amt:
        for k in range(int(22 * ivy_amt)):
            x = rnd.uniform(-half - 0.2 * s, half * 0.3)
            st = C + Vector((x, -pd / 2 - 0.12 * s, attic - rnd.uniform(0, 0.3) * s))
            if x > -ri and x < ri:
                st = C + Vector((x, -pd / 2 - 0.1 * s, spring + math.sqrt(max(0, ro * ro - x * x)) + 0.05 * s))
            ivy_crawl(ib, rnd, surf, st, steps=int(rnd.uniform(10, 45)), step=0.07 * s, leaf=0.085 * s,
                      density=2.4, branch=0.05, hang=True, off=0.05 * s)
        for k in range(int(10 * ivy_amt)):
            side = -1 if rnd.random() < 0.7 else 1
            st = C + Vector((side * (ri + pw * rnd.uniform(0, 1)), -pd / 2 - 0.05 * s, rnd.uniform(0.3, 0.8) * s))
            ivy_crawl(ib, rnd, surf, st, steps=int(rnd.uniform(20, 60)), step=0.07 * s, up_bias=0.8,
                      leaf=0.08 * s, density=1.8, branch=0.12, max_gap=0.5 * s)
        for (base, h, br) in cols:
            top = (br or h) - 0.1 * s
            st = Vector(base) + Vector((0, -0.2 * s, top))
            ivy_crawl(ib, rnd, surf, st, steps=int(rnd.uniform(10, 40)), step=0.07 * s, leaf=0.08 * s,
                      density=2.2, branch=0.05, hang=True, off=0.04 * s)
    iobs = ib.build(mats)
    # small tree on the attic
    tb = Bag("archtree")
    swamp_tree(tb, rnd, C + Vector((-half * 0.75, 0, attic + 0.6 * s)), 2.2 * s, lean=0.2, moss=1.0,
               leaves=1.4, r0=0.06 * s, trunk_frac=0.3, leaf_size=0.07 * s, buttress=0.4,
               style=dict(spread=(0.6, 1.3), droop=0.2))
    tobs = tb.build(mats)
    return dict(arch=arch, ivy=iobs, tree=tobs, spring=spring, attic=attic, half=half)
