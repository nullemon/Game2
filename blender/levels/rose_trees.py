"""Blossom trees, shrubs and foliage for Rosefall.

Cherry-like trees: gnarled S-curved trunk splitting into wide, near-horizontal
limbs (umbrella crown).  Crowns are sculpted shells (voxel-remeshed clumps)
covered by Geometry-Nodes instances of small blossom clusters, so every edge
of the silhouette is made of individual flowers."""
import math
import random
import bpy
import bmesh
from mathutils import Vector, Matrix, noise

import rose_lib as L
from rose_lib import C, mat

flora = L.flora


# ------------------------------------------------------------------ materials
def bark_material(name, base="#3b2d33", moss="#4f6a3a", moss_amt=0.5, fog=None, light="#6d5a5c"):
    m, sb = mat(name)
    p = sb.coord("Object")
    # cherry bark: horizontal lenticel bands + vertical fissures
    band = sb.wave(sb.mapv(p, scale=(1, 1, 1)), scale=9.0, dist=3.0, detail=2, direction="Z")
    fis = sb.noise(sb.mapv(p, scale=(14, 14, 1.5)), scale=1.0, detail=5, rough=0.6)
    n = sb.noise(p, scale=2.0, detail=4)
    col = sb.ramp(n, [(0.3, base), (0.7, light)])
    col = sb.mix(sb.m("MULTIPLY", sb.mapr(band, 0.7, 0.95), 0.4), col, "#1e1418", "MULTIPLY")
    up = sb.up_mask(0.2, 0.7)
    mn = sb.noise(p, scale=3.0, detail=4)
    mm = sb.m("MULTIPLY", up, sb.mapr(mn, 0.6 - moss_amt * 0.3, 0.65 - moss_amt * 0.25))
    col = sb.mix(mm, col, moss)
    h = sb.m("ADD", sb.m("MULTIPLY", fis, 1.0), sb.m("MULTIPLY", band, 0.25))
    sh = sb.bsdf(col, rough=0.85, normal=sb.bump(h, 0.7, 0.03), spec=0.25)
    if fog:
        from rose_rocks import aerial
        sh = aerial(sb, sh, **fog)
    sb.finish(sh)
    return m


def petal_material(name, pink="#f2b6c8", white="#fff1f2", deep="#d77d9c", fog=None, glow=0.0):
    """Thin translucent petals; per-instance colour variation (white..deep pink)."""
    m, sb = mat(name)
    rnd = sb.n("ShaderNodeObjectInfo").outputs["Random"]
    col = sb.ramp(rnd, [(0.0, white), (0.45, pink), (1.0, deep)])
    # slight darkening toward centre of each flower (uv-less: use local noise)
    p = sb.coord("Object")
    n = sb.noise(p, scale=40.0, detail=2)
    col = sb.mix(sb.m("MULTIPLY", sb.mapr(n, 0.4, 0.7), 0.25), col, deep)
    surf = sb.bsdf(col, rough=0.55, sss=0.0, spec=0.3, sheen=0.4)
    tr = sb.translucent(sb.hsv(col, 0.5, 1.15, 1.0))
    sh = sb.mixsh(0.42, surf, tr)
    if glow:
        sh = sb.addsh(sh, sb.emit(col, glow))
    if fog:
        from rose_rocks import aerial
        sh = aerial(sb, sh, **fog)
    sb.finish(sh)
    return m


def leaf_material(name, green="#5d7f3e", dark="#2f4a26", yellow="#9cb15a", fog=None, trans_col="#b9d77a",
                  trans=0.35):
    m, sb = mat(name)
    rnd = sb.n("ShaderNodeObjectInfo").outputs["Random"]
    col = sb.ramp(rnd, [(0.0, dark), (0.55, green), (1.0, yellow)])
    surf = sb.bsdf(col, rough=0.5, spec=0.35)
    tr = sb.translucent(trans_col)
    sh = sb.mixsh(trans, surf, tr)
    if fog:
        from rose_rocks import aerial
        sh = aerial(sb, sh, **fog)
    sb.finish(sh)
    return m


def crown_core_material(name, col="#8a4f6a", dark="#3c2236", fog=None):
    """Interior shell of a crown: shadowy blossom mass seen through gaps."""
    m, sb = mat(name)
    p = sb.coord("Object")
    n = sb.noise(p, scale=6.0, detail=5)
    c = sb.ramp(n, [(0.35, dark), (0.7, col)])
    sh = sb.mixsh(0.3, sb.bsdf(c, rough=0.8, spec=0.2), sb.translucent(c))
    if fog:
        from rose_rocks import aerial
        sh = aerial(sb, sh, **fog)
    sb.finish(sh)
    return m


# ------------------------------------------------------------------ instance templates
def blossom_cluster(name, size, rnd, flowers=7, petal_mat=None, leaf_mat=None, leaves=2):
    """A small spray of 5-petal flowers (+ a couple of leaves) ~`size` across."""
    bm = bmesh.new()
    bm_l = bmesh.new()
    for f in range(flowers):
        c = Vector((rnd.gauss(0, size * 0.3), rnd.gauss(0, size * 0.3), rnd.gauss(0, size * 0.25)))
        fn = Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-0.2, 1))).normalized()
        fs = size * rnd.uniform(0.16, 0.24)
        side = fn.cross(Vector((0, 0, 1)))
        if side.length < 1e-3:
            side = Vector((1, 0, 0))
        side.normalize()
        fwd = fn.cross(side).normalized()
        ph = rnd.uniform(0, 2 * math.pi)
        cv = bm.verts.new(c + fn * fs * 0.15)
        for k in range(5):
            a0 = ph + 2 * math.pi * k / 5
            pts = []
            for (r, da) in ((0.15, -0.35), (0.75, -0.55), (1.0, -0.2), (0.92, 0.0), (1.0, 0.2), (0.75, 0.55),
                            (0.15, 0.35)):
                a = a0 + da * 0.9
                q = c + (side * math.cos(a) + fwd * math.sin(a)) * r * fs + fn * (r * r * fs * 0.25)
                pts.append(bm.verts.new(q))
            bm.faces.new([cv] + pts) if False else bm.faces.new(pts)
        bm.verts.remove(cv)
    for _ in range(leaves):
        c = Vector((rnd.gauss(0, size * 0.35), rnd.gauss(0, size * 0.35), rnd.gauss(0, size * 0.2)))
        d = Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-0.6, 0.3))).normalized()
        flora.leaf_card(bm_l, c, Vector((rnd.uniform(-.3, .3), rnd.uniform(-.3, .3), 1)).normalized(), d,
                        size * rnd.uniform(0.35, 0.5), "oval")
    ob = L.bm_to_obj(name, bm, petal_mat, smooth=False)
    if leaves and leaf_mat:
        lo = L.bm_to_obj(name + "_lv", bm_l, leaf_mat, smooth=False)
        # merge leaves into same object with second material slot
        ob.data.materials.append(leaf_mat)
        bm2 = bmesh.new()
        bm2.from_mesh(ob.data)
        n0 = len(bm2.faces)
        bm2.from_mesh(lo.data)
        bm2.faces.ensure_lookup_table()
        for i in range(n0, len(bm2.faces)):
            bm2.faces[i].material_index = 1
        bm2.to_mesh(ob.data)
        bm2.free()
        bpy.data.objects.remove(lo, do_unlink=True)
    else:
        bm_l.free()
    return L.hide_template(ob)


def leaf_spray(name, size, rnd, n=9, leaf_mat=None, shape="oval", droop=0.4):
    bm = bmesh.new()
    for _ in range(n):
        c = Vector((rnd.gauss(0, size * 0.3), rnd.gauss(0, size * 0.3), rnd.gauss(0, size * 0.2)))
        d = Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-droop - 0.4, 0.4 - droop))).normalized()
        nrm = Vector((rnd.uniform(-.4, .4), rnd.uniform(-.4, .4), 1)).normalized()
        flora.leaf_card(bm, c, nrm, d, size * rnd.uniform(0.3, 0.5), shape)
    return L.hide_template(L.bm_to_obj(name, bm, leaf_mat, smooth=False))


# ------------------------------------------------------------------ skeleton
def cherry_skeleton(rnd, base, height, spread=1.0, lean=0.0, limbs=(3, 4), droop=0.0, flat=1.0):
    """Returns (branches, tips): branches = [(pts, radii)], tips = [(pos, dir, r)]."""
    branches, tips = [], []
    trunk_r = height * 0.05
    trunk_h = height * rnd.uniform(0.32, 0.42)
    # S-curved trunk
    pts, rr = [], []
    n = 14
    ph = rnd.uniform(0, 6)
    for i in range(n + 1):
        t = i / n
        x = lean * height * 0.35 * t + math.sin(t * 3.0 + ph) * height * 0.035 * t
        flare = 1.0 + 1.3 * max(0.0, 0.18 - t) / 0.18
        pts.append(base + Vector((x, 0, -0.3 + t * (trunk_h + 0.3))))
        rr.append(trunk_r * (1 - 0.35 * t) * flare)
    branches.append((pts, rr))
    top = pts[-1]
    nl = rnd.randint(*limbs)
    for k in range(nl):
        # fan limbs from left to right, wide and fairly flat
        f = (k + 0.5) / nl - 0.5
        ang = f * 2.4 * spread + rnd.uniform(-0.15, 0.15) + lean * 0.5
        d = Vector((math.sin(ang), rnd.uniform(-0.45, 0.45), math.cos(ang) * (0.9 if flat >= 1 else flat)))
        start_t = rnd.uniform(0.75, 1.0)
        idx = int(start_t * n)
        _limb(rnd, pts[idx], d, height * rnd.uniform(0.38, 0.52) * (0.85 + 0.3 * abs(f)), rr[idx] * 0.68, 3,
              branches, tips, droop)
    return branches, tips


def _limb(rnd, start, d, length, radius, depth, branches, tips, droop):
    seg = max(5, int(length / 0.12))
    pts, rr = [start.copy()], [radius]
    p = start.copy()
    d = d.normalized()
    for i in range(seg):
        j = Vector((rnd.gauss(0, 1), rnd.gauss(0, 0.4), rnd.gauss(0, 1))) * 0.2
        d = (d + j + Vector((0, 0, 0.06 - droop * (i / seg)))).normalized()
        p = p + d * (length / seg)
        pts.append(p.copy())
        rr.append(radius * (1 - 0.55 * (i + 1) / seg))
    branches.append((pts, rr))
    if depth <= 0 or radius < 0.01:
        tips.append((p, d, radius))
        return
    for c in range(rnd.randint(2, 3)):
        t = rnd.uniform(0.45, 1.0)
        idx = min(seg, max(1, int(t * seg)))
        side = 1 if c % 2 == 0 else -1
        rot = Matrix.Rotation(side * rnd.uniform(0.35, 0.8), 3, Vector((0, 1, 0))) @ \
            Matrix.Rotation(rnd.uniform(-0.6, 0.6), 3, Vector((1, 0, 0)))
        _limb(rnd, pts[idx], rot @ d, length * rnd.uniform(0.5, 0.72), rr[idx] * 0.68, depth - 1, branches,
              tips, droop)
    tips.append((p, d, radius))


def build_wood(name, branches, mat_, coll=None, bark=0.14):
    bm = bmesh.new()
    for pts, rr in branches:
        ring = 10 if rr[0] > 0.12 else (7 if rr[0] > 0.04 else 5)
        flora.tube(bm, pts, rr, ring=ring, bark=bark, seed=random.random() * 10)
    return L.bm_to_obj(name, bm, mat_, coll=coll)


def crown_shell(name, tips, rnd, clump_r, mat_=None, voxel=None, squash=0.62, coll=None, extra=None,
                min_depth_tip=0.0):
    """Clumps around branch tips (wider than tall, flat-bottomed), remeshed into
    one shell and displaced so the outline is lobed, never spherical."""
    sph = []
    for (p, d, r) in tips:
        cr = clump_r * rnd.uniform(0.7, 1.15)
        c = p + d * cr * 0.25 + Vector((0, 0, cr * 0.15))
        sph.append((c, cr, squash * rnd.uniform(0.85, 1.15)))
        if rnd.random() < 0.5:
            c2 = c + Vector((rnd.uniform(-1, 1) * cr * 0.7, rnd.uniform(-0.4, 0.4) * cr, rnd.uniform(-0.1, 0.5) * cr))
            sph.append((c2, cr * rnd.uniform(0.5, 0.75), squash))
    if extra:
        sph += extra
    ob = L.blob_cluster(name, sph, subdiv=3)
    if coll:
        for c in ob.users_collection:
            c.objects.unlink(ob)
        coll.objects.link(ob)
    L.voxel_remesh(ob, voxel or clump_r * 0.12)
    seed = rnd.uniform(0, 100)

    def disp(co, nrm):
        q = co / clump_r
        h = clump_r * (0.22 * (L.fbm(q * 1.3 + Vector((seed, 0, 0)), 3)) +
                       0.12 * (L.ridged(q * 3.0 + Vector((0, seed, 0)), 2) - 0.5))
        # flatten / pull in the underside (cherry crowns are flat-bottomed)
        if nrm.z < -0.3:
            h -= clump_r * 0.12 * (-nrm.z)
        return co + nrm * h

    L.displace_verts(ob, disp)
    if mat_:
        ob.data.materials.append(mat_)
    for pgn in ob.data.polygons:
        pgn.use_smooth = True
    return ob


def blossom_tree(prefix, rnd, base, height, mats, templates, spread=1.0, lean=0.0, density=1.0,
                 clump=None, coll=None, limbs=(3, 4), droop=0.05, inst_scale=(0.7, 1.4), leafy=0.0,
                 core_visible=True, wrap_ok=True, min_tip_z=None):
    """mats: dict(bark, core); templates: collection of blossom clusters."""
    branches, tips = cherry_skeleton(rnd, base, height, spread, lean, limbs, droop)
    wood = build_wood(prefix + "_wood", branches, mats["bark"], coll)
    # choose crown tips: outer tips only
    tips = [t for t in tips if t[2] < height * 0.03]
    if min_tip_z is not None:
        tips = [t for t in tips if t[0].z > min_tip_z] or tips
    cr = clump or height * 0.13
    shell = crown_shell(prefix + "_crown", tips, rnd, cr, mats["core"], coll=coll)
    area = sum(p.area for p in shell.data.polygons)
    # instances per unit area tuned to cover the shell
    L.scatter(shell, None, density=density * 1.0 / (templates["unit"] ** 2) * 1.3, scale=inst_scale,
              offset=(-cr * 0.12, cr * 0.1), seed=rnd.randint(0, 999), collection=templates["coll"],
              keep_base=core_visible)
    shell["area"] = area
    return wood, shell, tips


# ------------------------------------------------------------------ ground cover
def reeds(bm, rnd, base, height, n=12, width=0.02, lean=0.25):
    for _ in range(n):
        b = base + Vector((rnd.gauss(0, height * 0.12), rnd.uniform(-0.3, 0.3), 0))
        flora.grass_blade(bm, rnd, b, height * rnd.uniform(0.55, 1.1), lean=rnd.uniform(-lean, lean),
                          width=width * rnd.uniform(0.7, 1.3))


def cattail(bm_stem, bm_head, rnd, base, height):
    lean = rnd.uniform(-0.12, 0.12)
    pts = [base + Vector((lean * height * (i / 6) ** 2, 0, height * i / 6)) for i in range(7)]
    flora.tube(bm_stem, pts, [0.012] * 7, ring=4, bark=0.0)
    top = pts[-1]
    hp = [top - Vector((0, 0, height * 0.22)) + Vector((lean * 0.1 * i, 0, height * 0.035 * i)) for i in range(5)]
    flora.tube(bm_head, hp, [0.03, 0.035, 0.035, 0.032, 0.02], ring=6, bark=0.05)
