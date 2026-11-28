"""Rosefall NEAR layer (10240x1080, parallax 0.55): dark framing.  Big gnarled
blossom trees at irregular intervals whose crowns overhang the top, overhanging
branches with hanging vines, mossy boulders, and a ground band of reeds,
grasses, ferns, stones and fallen petals along the bottom.  Darker values,
rose rim light from the low sun; the middle band stays open."""
import math
import random
import bpy
import bmesh
from mathutils import Vector, Matrix, noise

import rose_lib as L
import rose_rocks as R
import rose_trees as T
from rose_lib import C, mat

W = 102.4
TILT = 0.0


def fog(amount=0.0):
    # near layer: almost no aerial perspective, only a faint mist at the very bottom
    return dict(fog_amt=amount, mist_z=(-0.5, 0.8), haze_lo="#6e5a78", haze_hi="#4a4a78", z_range=(0, 10),
                strength=0.6, mist_col="#8a7090")


def ground_profile():
    """Periodic top height of the bank (units above frame bottom)."""
    prof = L.periodic_profile(W, [(3, 0.35), (5, 0.25), (8, 0.22), (13, 0.15), (21, 0.08)], 404)
    bumps = [(14.0, 2.2, 0.6), (40.5, 3.0, 0.5), (63.0, 2.4, 0.4), (86.0, 2.6, 0.6),
             (6.0, 2.0, 0.35), (31.0, 2.2, 0.3), (52.5, 2.5, 0.4), (78.0, 2.0, 0.35), (96.5, 2.0, 0.3)]

    def h(x):
        v = 1.05 + prof(x)
        for (cx, w, a) in bumps:
            for sh in (-W, 0, W):
                d = (x - cx - sh) / w
                v += a * math.exp(-d * d)
        return v
    return h


def ground(mat_, h):
    bm = bmesh.new()
    nx, ny = 1400, 10
    x0, x1 = -6.0, W + 6.0
    grid = []
    for j in range(ny + 1):
        v = j / ny
        y = -1.5 + 4.0 * v
        row = []
        for i in range(nx + 1):
            x = x0 + (x1 - x0) * i / nx
            th = 2 * math.pi * x / W
            pc = Vector((math.cos(th) * W / 6.283, math.sin(th) * W / 6.283, y))
            z = h(x) * (1.0 - 0.15 * v) + 0.18 * L.fbm(pc * 0.8, 3) - 0.3 * max(0.0, -y)
            row.append(bm.verts.new((x, y, z)))
        grid.append(row)
    for j in range(ny):
        for i in range(nx):
            bm.faces.new((grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]))
    # front skirt down below frame
    for i in range(nx):
        a, b = grid[0][i], grid[0][i + 1]
        c = bm.verts.new((b.co.x, b.co.y, -1.0))
        d = bm.verts.new((a.co.x, a.co.y, -1.0))
        bm.faces.new((d, c, b, a))
    ob = L.bm_to_obj("ground", bm, mat_)
    ob["no_wrap"] = True
    return ob


def ground_material():
    m, sb = mat("ground_near")
    p = sb.coord("Object")
    n = sb.noise(p, scale=2.5, detail=6, rough=0.6)
    col = sb.ramp(n, [(0.3, "#141a14"), (0.6, "#26341f"), (0.8, "#3a4a2a")])
    sh = sb.bsdf(col, rough=0.9, normal=sb.bump(n, 0.6, 0.05))
    sb.finish(sh)
    return m


def grass_tuft_obj(name, rnd, h, mat_, blades=14, lean=0.5):
    bm = bmesh.new()
    for _ in range(blades):
        b = Vector((rnd.gauss(0, h * 0.12), rnd.uniform(-0.1, 0.1), 0))
        L.flora.grass_blade(bm, rnd, b, h * rnd.uniform(0.5, 1.1), lean=rnd.uniform(-lean, lean),
                            width=h * rnd.uniform(0.018, 0.03))
    return L.hide_template(L.bm_to_obj(name, bm, mat_, smooth=False))


def fern_obj(name, rnd, size, mat_):
    bm = bmesh.new()
    L.flora.fern(bm, rnd, Vector((0, 0, 0)), size)
    return L.hide_template(L.bm_to_obj(name, bm, mat_, smooth=False))


def pebble_obj(name, rnd, r, mat_):
    bm = bmesh.new()
    L.flora.lumpy_blob(bm, Vector((0, 0, r * 0.3)), r, rnd, squash=0.6, subdiv=2, rough=0.25)
    return L.hide_template(L.bm_to_obj(name, bm, mat_))


def to_coll(objs, name):
    coll = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(coll)
    for o in objs:
        for c in o.users_collection:
            c.objects.unlink(o)
        coll.objects.link(o)
    return coll


def branch_overhang(prefix, rnd, start, end, r0, mats, templates, vines_coll, bark, clumps=6, sag=1.0):
    """A heavy limb entering from above the frame, sagging, with blossom
    clumps along it and vines hanging down."""
    pts, rr = [], []
    n = 24
    for i in range(n + 1):
        t = i / n
        p = start.lerp(end, t)
        p.z -= sag * math.sin(math.pi * t) * (end - start).length * 0.12
        p += Vector((0, 0, 0.15 * math.sin(t * 9 + rnd.random())))
        pts.append(p)
        rr.append(r0 * (1 - 0.75 * t))
    branches = [(pts, rr)]
    tips = []
    for k in range(clumps):
        t = 0.25 + 0.75 * k / max(1, clumps - 1)
        idx = int(t * n)
        base = pts[min(idx, n)]
        d = Vector((rnd.uniform(-0.6, 0.6), rnd.uniform(-0.4, 0.2), rnd.uniform(-0.9, -0.2))).normalized()
        sub, subr = [base.copy()], [rr[min(idx, n)] * 0.5]
        q = base.copy()
        for j in range(6):
            q = q + d * rnd.uniform(0.18, 0.3)
            d = (d + Vector((0, 0, -0.15))).normalized()
            sub.append(q.copy())
            subr.append(subr[0] * (1 - (j + 1) / 7))
        branches.append((sub, subr))
        tips.append((q, d, 0.01))
        tips.append((base + Vector((0, 0, 0.3)), Vector((0, 0, 1)), 0.01))
    wood = T.build_wood(prefix + "_wood", branches, bark)
    shell = T.crown_shell(prefix + "_crown", tips, rnd, rnd.uniform(0.9, 1.2), mats["core"], squash=0.7)
    L.scatter(shell, None, density=1.0 / templates["unit"] ** 2 * 2.2, scale=(0.7, 1.4),
              offset=(-0.12, 0.1), seed=rnd.randint(0, 999), collection=templates["coll"], keep_base=False)
    # hanging vines
    bm = bmesh.new()
    for k in range(rnd.randint(7, 12)):
        t = rnd.uniform(0.1, 0.95)
        a = pts[int(t * n)] + Vector((rnd.uniform(-0.2, 0.2), rnd.uniform(-0.3, 0.1), -rr[int(t * n)]))
        Lv = rnd.uniform(0.8, 3.0)
        vp = [a + Vector((0.08 * math.sin(i * 0.8 + k), 0, -Lv * i / 10)) for i in range(11)]
        L.flora.tube(bm, vp, [0.012] * 11, ring=4, bark=0.0)
    vine = L.bm_to_obj(prefix + "_vines", bm, bark)
    L.scatter(vine, None, density=90.0, scale=(0.6, 1.2), offset=(0.0, 0.02), seed=rnd.randint(0, 99),
              collection=vines_coll)
    return wood, shell, vine


def build(samples=32, pct=100):
    s = L.setup_scene(2560, 1080, samples, transparent=True, pct=pct)
    L.world_split(0.55)
    L.strip_camera(W / 2, 25.6, tilt_deg=TILT)
    L.add_sun(energy=12.0)
    rnd = random.Random(505)

    # ------------- materials (dark values, rim-lit)
    bark = T.bark_material("bark_near", base="#32262c", light="#5e4a50", moss="#34482a", moss_amt=0.6)
    pet = T.petal_material("petal_near", pink="#e6a6c6", white="#f6dde8", deep="#b57098", glow=0.0)
    pet_fall = T.petal_material("petal_fall", pink="#a87890", white="#c8a0b4", deep="#8a6078", glow=0.0)
    core = T.crown_core_material("core_near", col="#7a4064", dark="#341c30")
    lf = T.leaf_material("leaf_near", green="#3f5a30", dark="#1a2618", yellow="#5f7438", trans_col="#9ab860")
    grass_m = T.leaf_material("grass_near", green="#33482a", dark="#141c12", yellow="#566a34", trans_col="#a6c070",
                              trans=0.3)
    rockm = R.rock_material("rock_near", base="#5e5868", dark="#1e1a26", moss="#2f4428", moss_amt=0.7,
                            lichen="#7a7068", scale=0.7)
    tmats = {"bark": bark, "core": core}
    tm = [T.blossom_cluster(f"bcl_near{k}", 0.34, rnd, flowers=9, petal_mat=pet, leaf_mat=lf, leaves=2)
          for k in range(6)]
    templates = {"coll": to_coll(tm, "tmpl_near"), "unit": 0.34}
    vines = to_coll([T.leaf_spray(f"vine_lf{k}", 0.14, rnd, n=6, leaf_mat=lf, droop=0.8) for k in range(3)],
                    "vines_near")
    shrubs = to_coll([T.leaf_spray(f"shrub_near{k}", 0.3, rnd, n=14, leaf_mat=lf, droop=0.3) for k in range(3)],
                     "shrubs_near")
    grass = to_coll([grass_tuft_obj(f"tuft{k}", rnd, rnd.uniform(0.35, 0.8), grass_m, blades=16) for k in range(5)] +
                    [fern_obj(f"fern{k}", rnd, rnd.uniform(0.6, 1.0), lf) for k in range(3)], "grass_near")
    reeds = to_coll([grass_tuft_obj(f"reed{k}", rnd, rnd.uniform(1.0, 1.7), grass_m, blades=10, lean=0.25)
                     for k in range(3)], "reeds_near")
    pebbles = to_coll([pebble_obj(f"peb{k}", rnd, rnd.uniform(0.06, 0.16), rockm) for k in range(4)], "peb_near")

    # ------------- ground band
    h = ground_profile()
    g = ground(ground_material(), h)
    L.scatter(g, None, density=26.0, scale=(0.6, 1.3), offset=(-0.02, 0.0), seed=3, up_min=0.3,
              collection=grass, rot_rand=(0.25, 0.25, 6.283))
    L.scatter(g, None, density=3.0, scale=(0.7, 1.3), offset=(-0.02, 0.0), seed=5, up_min=0.3,
              noise_mask=(0.35, 0.55), collection=reeds, rot_rand=(0.15, 0.15, 6.283))

    # ------------- mossy boulders
    for (nm, x, y, hh, w) in (("boulder_a", 14.2, 0.6, 2.9, 2.6), ("boulder_b", 40.3, 0.4, 2.3, 3.4),
                              ("boulder_c", 63.2, 0.5, 2.0, 2.3), ("boulder_d", 86.3, 0.6, 2.6, 2.8),
                              ("boulder_e", 16.2, -0.3, 1.3, 1.4), ("boulder_f", 42.6, -0.4, 1.1, 1.2)):
        o = R.outcrop(nm, x, y, -0.6, hh + 0.6, w, rnd, mat_=rockm, depth_ratio=0.8,
                      prof=[(0.0, 1.0), (0.45, 1.05), (0.8, 0.85), (1.0, 0.6)])
        L.scatter(o, None, density=40.0, scale=(0.6, 1.3), offset=(-0.02, 0.03), seed=rnd.randint(0, 99), up_min=0.45,
                  noise_mask=(0.9, 0.4), collection=shrubs)
        L.scatter(o, None, density=30.0, scale=(0.5, 1.0), offset=(-0.01, 0.0), seed=rnd.randint(0, 99), up_min=0.55,
                  collection=grass, rot_rand=(0.2, 0.2, 6.283))

    # ------------- hero blossom trees (irregular spacing, crowns overhang the top)
    trees = [  # x, height, lean, spread
        (5.6, 17.0, 0.1, 1.15),
        (30.6, 15.5, -0.18, 1.0),
        (51.4, 18.0, 0.06, 1.2),
        (55.6, 14.0, 0.3, 0.8),
        (77.8, 16.5, -0.1, 1.1),
        (96.8, 15.0, 0.22, 1.0),
    ]
    for i, (x, ht, lean, sp) in enumerate(trees):
        base = Vector((x, 1.0, h(x) - 0.25))
        T.blossom_tree(f"ntree{i}", rnd, base, ht, tmats, templates, spread=sp, lean=lean, density=1.8,
                       clump=ht * 0.095, inst_scale=(0.7, 1.5), limbs=(3, 5), droop=0.06, min_tip_z=9.0,
                       core_visible=False)
    # ------------- overhanging limbs and vines between the trees
    for i, (sx, ex, ez) in enumerate(((17.0, 23.5, 9.8), (64.5, 70.0, 9.9), (86.0, 90.5, 10.0))):
        branch_overhang(f"limb{i}", rnd, Vector((sx, 0.5, 12.2)), Vector((ex, 0.2, ez)), 0.2, tmats, templates,
                        vines, bark, clumps=4, sag=0.6)

    # ------------- fallen petals on the ground
    bm = bmesh.new()
    for _ in range(2200):
        x = rnd.uniform(0, W)
        p = Vector((x, rnd.uniform(-1.4, 0.6), 0))
        p.z = h(x) + 0.02
        L.flora.leaf_card(bm, p, Vector((rnd.uniform(-.3, .3), rnd.uniform(-.3, .3), 1)).normalized(),
                          Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), 0)).normalized(), rnd.uniform(0.05, 0.08),
                          "petal")
    # a few drifting in the air near the trees
    for (cx, _, _, _) in trees:
        for _ in range(40):
            p = Vector((cx + rnd.gauss(0, 3), rnd.uniform(-1.5, 0), rnd.uniform(2.5, 9.5)))
            L.flora.leaf_card(bm, p, Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-1, 1))).normalized(),
                              Vector((rnd.uniform(-1, 1), 0, rnd.uniform(-1, 1))).normalized(), rnd.uniform(0.05, 0.08),
                              "petal")
    L.bm_to_obj("petals_near", bm, pet_fall, smooth=False)
    L.wrap_duplicates(W, margin=8.0)
    return s
