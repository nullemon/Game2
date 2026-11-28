"""Rosefall FAR layer (3840x1080, parallax 0.12): colossal pale spires, a
natural stone arch, a hazy massif, floating islands with roots and waterfalls,
volumetric mist at the bases."""
import math
import random
import bpy
import bmesh
from mathutils import Vector, noise

import rose_lib as L
import rose_rocks as R
import rose_trees as T
from rose_lib import C, mat

W = 38.4          # strip width in units
TILT = 0.0


def fog(amount, mist=(3.2, 5.2), lo="#c08a9c", hi="#7a72a8", strength=0.95):
    return dict(fog_amt=amount, mist_z=mist, haze_lo=lo, haze_hi=hi, z_range=(3.0, 10.5),
                strength=strength, mist_col="#d59a9e")


def massif(name, y, zbase, hmax, seed, mat_, period_terms):
    """Periodic mountain ridge with real relief (lit by the sun)."""
    prof = L.periodic_profile(W, period_terms, seed)
    bm = bmesh.new()
    nx, ny = 640, 14
    x0, x1 = -4.0, W + 4.0
    grid = []
    for j in range(ny + 1):
        v = j / ny
        row = []
        for i in range(nx + 1):
            x = x0 + (x1 - x0) * i / nx
            th = 2 * math.pi * x / W
            pc = Vector((math.cos(th) * W / 6.283, math.sin(th) * W / 6.283, v * 3 + seed))
            ridge_h = hmax * (0.55 + 0.45 * prof(x) / max(1e-3, sum(a for _, a in period_terms)))
            detail = 0.16 * hmax * (L.ridged(pc * 0.32, 4) - 0.55) + 0.1 * hmax * L.fbm(pc * 0.15, 2)
            hh = max(0.0, ridge_h + detail) * (1 - v) ** 0.8 * (0.9 + 0.1 * math.sin(v * 3))
            row.append(bm.verts.new((x, y + v * 6.0, zbase + hh)))
        grid.append(row)
    for j in range(ny):
        for i in range(nx):
            bm.faces.new((grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]))
    # skirt down to below the frame
    for i in range(nx):
        a, b = grid[0][i], grid[0][i + 1]
        c = bm.verts.new((b.co.x, b.co.y, zbase - 3))
        d = bm.verts.new((a.co.x, a.co.y, zbase - 3))
        bm.faces.new((d, c, b, a))
    ob = L.bm_to_obj(name, bm, mat_)
    ob["no_wrap"] = True
    return ob


def mist_volume(name, z0, z1, density, ycen=4.0, ydepth=16.0, col="#ffe0dc", scale=0.35, aniso=0.6,
                cover=0.45):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * (W + 30), v.co.y * ydepth + ycen, v.co.z * (z1 - z0) + (z0 + z1) / 2))
    ob = L.bm_to_obj(name, bm, smooth=False)
    ob.location.x = W / 2
    ob["no_wrap"] = True
    m, sb = mat(name)
    pv, pos = sb.periodic_vec(W, zscale=2.2, yscale=0.6)
    n = sb.noise(pv, scale=scale, detail=5, rough=0.6, dist=0.4)
    n2 = sb.noise(pv, scale=scale * 4, detail=3, rough=0.5)
    zt = sb.mapr(pos[2], z0, z1)
    # thick at the bottom, ragged wisps at the top
    body = sb.m("SUBTRACT", sb.m("ADD", n, sb.m("MULTIPLY", n2, 0.25)), sb.m("MULTIPLY", zt, 0.55))
    d = sb.mapr(body, cover - 0.15, cover + 0.12)
    v = sb.n("ShaderNodeVolumePrincipled")
    v.inputs["Color"].default_value = C(col)
    v.inputs["Anisotropy"].default_value = aniso
    sb.l(sb.m("MULTIPLY", d, density), v.inputs["Density"])
    v.inputs["Emission Color"].default_value = C("#a682a8")
    sb.l(sb.m("MULTIPLY", d, density * 0.5), v.inputs["Emission Strength"])
    sb.finish_vol(v.outputs[0])
    ob.data.materials.append(m)
    return ob


def build(samples=32, pct=100):
    s = L.setup_scene(2560, 1080, samples, transparent=True, pct=pct)
    s.cycles.volume_step_rate = 2.0
    s.cycles.volume_max_steps = 128
    world = s.world
    sb = L.SB(world, world=True)
    d = sb.coord("Generated")
    z = sb.sep(d)[2]
    bg = sb.n("ShaderNodeBackground")
    sb.l(sb.ramp(sb.mapr(z, -0.2, 0.8), [(0.0, "#8a6a8a"), (0.35, "#c08ca0"), (1.0, "#5c5a98")]), bg.inputs[0])
    bg.inputs[1].default_value = 0.9
    sb.finish(bg.outputs[0])
    L.strip_camera(W / 2, 25.6, tilt_deg=TILT)
    L.add_sun(energy=4.5)
    rnd = random.Random(31)

    # --- distant massif (two ranges) ---------------------------------------
    m_back = R.rock_material("massif_back", base="#9d90a8", dark="#6c6488", moss_amt=0.2, strata=False,
                             fog=fog(0.78, mist=(3.0, 6.5), lo="#d79ea6", hi="#8f86b8"), scale=2.0)
    massif("massif_back", 30.0, 3.4, 4.2, 3, m_back, [(1, 1.0), (2, 0.7), (3, 0.5), (5, 0.35), (8, 0.2)])
    m_mid = R.rock_material("massif_mid", base="#a796a6", dark="#665878", moss_amt=0.4,
                            fog=fog(0.55, mist=(3.0, 5.8), lo="#cf93a0", hi="#7f78ad"), scale=1.5)
    massif("massif_mid", 20.0, 3.2, 2.6, 8, m_mid, [(2, 1.0), (3, 0.6), (4, 0.5), (7, 0.3), (11, 0.15)])

    # --- spire cluster A (left third): three colossal fluted spires -------------
    mA = R.rock_material("spireA", base="#bfb0a6", dark="#5a5070", moss_amt=0.55,
                         fog=fog(0.55, mist=(3.4, 6.8)), scale=1.0)
    mA2 = R.rock_material("spireA2", base="#b5a8a4", dark="#5a5272", moss_amt=0.5,
                          fog=fog(0.66, mist=(3.4, 7.0)), scale=1.0)
    spires = [
        # x, y, base_z, height, width, mat, lean
        (8.6, 10.0, 2.6, 7.6, 2.6, mA, 0.05),
        (10.9, 12.5, 2.8, 5.2, 1.9, mA2, -0.08),
        (6.4, 13.0, 2.8, 4.6, 1.7, mA2, 0.1),
        (12.6, 9.0, 2.6, 3.4, 1.3, mA, -0.04),
        # cluster B (right): twin spires joined by a natural arch
        (26.0, 11.0, 2.6, 6.6, 2.2, mA, -0.05),
        (30.4, 11.5, 2.6, 6.0, 2.0, mA, 0.06),
        (32.6, 14.0, 2.8, 3.9, 1.5, mA2, 0.0),
        (23.4, 14.0, 2.8, 3.3, 1.4, mA2, 0.05),
        # lone needle near the seam
        (37.2, 12.0, 2.6, 4.4, 1.2, mA2, 0.07),
    ]
    for i, (x, y, bz, h, w, m_, lean) in enumerate(spires):
        R.spire(f"spire{i}", x, y, bz, h, w, rnd, lean=lean, mat_=m_, depth_ratio=0.75)
    # natural arch between spires 4 and 5
    arch_m = mA
    bm = bmesh.new()
    pts, rr = [], []
    for i in range(25):
        t = i / 24
        x = 26.3 + (30.1 - 26.3) * t
        zz = 2.6 + 5.0 + 1.0 * math.sin(math.pi * t) - 0.15 * math.sin(math.pi * t * 3)
        pts.append(Vector((x, 11.2, zz)))
        rr.append(0.42 + 0.35 * (abs(t - 0.5) * 2) ** 2)
    L.flora.tube(bm, pts, rr, ring=14, bark=0.18, seed=3)
    arch = L.bm_to_obj("arch", bm, arch_m)
    L.subdivide(arch, 1)
    R_ = 0.0

    def adisp(co, nrm):
        return co + nrm * (0.18 * L.fbm(co * 1.3, 4) + 0.05 * L.ridged(co * 4.0, 2))
    L.displace_verts(arch, adisp)

    # --- crowns of greenery on spire tops: small blossom trees + shrubs -------
    tmpl_coll = bpy.data.collections.new("tmpl_far")
    s.collection.children.link(tmpl_coll)
    pet = T.petal_material("petal_far", pink="#f0aac2", white="#ffe6ec", deep="#d77fa0",
                           fog=fog(0.45, mist=(3.4, 5.6)), glow=0.1)
    lf = T.leaf_material("leaf_far", green="#5e7c48", dark="#38503a", fog=fog(0.5, mist=(3.4, 5.6)))
    for k in range(4):
        o = T.blossom_cluster(f"bcl_far{k}", 0.16, rnd, flowers=6, petal_mat=pet, leaf_mat=lf, leaves=1)
        for c in o.users_collection:
            c.objects.unlink(o)
        tmpl_coll.objects.link(o)
    templates = {"coll": tmpl_coll, "unit": 0.16}
    bark = T.bark_material("bark_far", base="#3d3040", fog=fog(0.55, mist=(3.4, 5.6)))
    core = T.crown_core_material("core_far", col="#c27a98", dark="#7a4a6a", fog=fog(0.5, mist=(3.4, 5.6)))
    mats = {"bark": bark, "core": core}
    shrub_m = T.crown_core_material("shrub_far", col="#5b7a49", dark="#2f4434", fog=fog(0.55, mist=(3.4, 5.6)))

    def topz(ob):
        bb = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
        return max(v.z for v in bb)

    # shrubs clinging to ledges and tops of every spire / the arch
    shr_coll = bpy.data.collections.new("shrubs_far")
    s.collection.children.link(shr_coll)
    for k in range(3):
        o = T.leaf_spray(f"shrub_far{k}", 0.2, rnd, n=14, leaf_mat=lf, droop=0.2)
        for c in o.users_collection:
            c.objects.unlink(o)
        shr_coll.objects.link(o)
    for ob in [o for o in s.objects if o.name.startswith("spire") or o.name == "arch"]:
        L.scatter(ob, None, density=60.0, scale=(0.5, 1.3), offset=(-0.02, 0.03), seed=rnd.randint(0, 99),
                  up_min=0.55, noise_mask=(1.5, 0.42), collection=shr_coll)

    # trees on a few spire tops
    for (i, dx, h, sp) in ((0, -0.2, 1.3, 1.0), (4, 0.1, 1.1, 0.9), (5, -0.15, 0.9, 1.1), (1, 0.0, 0.8, 1.0)):
        ob = bpy.data.objects[f"spire{i}"]
        x, y = ob.location.x + dx, ob.location.y - 0.4
        zt = topz(ob) - 0.25
        T.blossom_tree(f"ftree{i}", rnd, Vector((x, y, zt)), h, mats, templates, spread=sp,
                       lean=rnd.uniform(-0.2, 0.2), density=1.0, inst_scale=(0.6, 1.2))

    # --- floating islands -----------------------------------------------------
    mI = R.rock_material("isle_far", base="#c0ada4", dark="#5a4b6a", moss_amt=0.7,
                         fog=fog(0.42, mist=(3.4, 5.6)), scale=0.6)
    root_m = T.bark_material("roots_far", base="#4b3a48", moss="#5e7a48", fog=fog(0.5, mist=(3.4, 5.6)))
    wf_m = R.waterfall_material("wf_far")
    isles = [
        # x, y, z(top), R, depth, trees, waterfall
        (19.2, 6.0, 8.1, 1.9, 3.6, [(-0.6, 1.0), (0.5, 0.75)], (0.95, 0.35, 5.5)),
        (3.4, 7.0, 9.0, 1.05, 2.0, [(0.1, 0.8)], None),
        (34.4, 7.5, 7.0, 0.8, 1.5, [(0.0, 0.6)], (0.5, 0.12, 2.8)),
        (15.6, 9.0, 9.9, 0.42, 0.9, [], None),
        (22.9, 9.0, 10.2, 0.32, 0.7, [], None),
    ]
    for k, (x, y, zt, r, dep, trees, wf) in enumerate(isles):
        ob = R.floating_island(f"isle{k}", x, y, zt, r, rnd, depth=dep, mat_=mI, lobes=rnd.randint(3, 6))
        L.scatter(ob, None, density=140.0, scale=(0.5, 1.2), offset=(-0.02, 0.02), seed=k, up_min=0.4,
                  collection=shr_coll)
        bm = bmesh.new()
        anchors = [Vector((x + rnd.uniform(-0.75, 0.75) * r, y - rnd.uniform(0.1, 0.6) * r,
                           zt - rnd.uniform(0.2, 0.7) * dep)) for _ in range(int(6 + 10 * r))]
        R.hanging_roots(bm, rnd, anchors, length=(0.3 * r, 1.4 * r), r0=0.025 + 0.015 * r)
        L.bm_to_obj(f"roots{k}", bm, root_m)
        for (dx, h) in trees:
            T.blossom_tree(f"itree{k}_{dx}", rnd, Vector((x + dx * r, y - 0.2, zt + 0.02)), h * r * 1.2,
                           mats, templates, spread=1.1, lean=rnd.uniform(-0.15, 0.15), density=1.0,
                           inst_scale=(0.6, 1.2))
        # grassy fringe hanging over the rim
        if wf:
            fx, fw, drop = wf
            R.waterfall(f"wf{k}", Vector((x + fx * r, y - 0.55 * r, zt - 0.05)), fw, drop, rnd, wf_m, arc=0.15)

    # --- mist ----------------------------------------------------------------
    mist_volume("mist_low", 2.0, 5.4, 0.07, ycen=6.0, ydepth=10.0, scale=0.45, cover=0.5)
    L.wrap_duplicates(W * 1.0, margin=6.0)
    return s
