"""Rosefall MID layer (6400x1080, parallax 0.30): the misty mirror lake with
the landmark castle-crowned cliff island (~45%), a jetty with a moored boat and
a lantern, a lone blossom islet, rocky islets with a stone lantern, a floating
island pouring a waterfall into the lake, a ruined arch standing in the water,
drifting petals, low mist and light shafts."""
import math
import random
import bpy
import bmesh
from mathutils import Vector, Matrix, noise

import rose_lib as L
import rose_rocks as R
import rose_trees as T
import rose_arch as A
from rose_lib import C, mat, z_for_row

W = 64.0
TILT = 5.0
ZW = 3.0


def fog(amount=0.1, mist=(ZW - 0.3, ZW + 1.0), y_fog=(0.0, 12.0, 0.45), lo="#b88296", hi="#6c6a9e",
        strength=0.9):
    return dict(fog_amt=amount, mist_z=mist, haze_lo=lo, haze_hi=hi, z_range=(ZW, 11.0), strength=strength,
                mist_col="#cf98a0", y_fog=y_fog)


def world(strength=1.0):
    """Sky light: warm rose/peach toward the backdrop horizon (+y, what the lake
    mirrors), cool lavender-blue from the open sky / viewer side (shadow fill)."""
    L.world_split(strength)


def water():
    bm = bmesh.new()
    vs = [bm.verts.new(v) for v in ((-8, -40, ZW), (W + 8, -40, ZW), (W + 8, 14, ZW), (-8, 14, ZW))]
    bm.faces.new(vs)
    ob = L.bm_to_obj("water", bm, smooth=False)
    ob["no_wrap"] = True
    m, sb = mat("water")
    pv, pos = sb.periodic_vec(W, zscale=1.0, yscale=9.0)
    rip = sb.noise(pv, scale=1.6, detail=6, rough=0.55, dist=0.3)
    rip2 = sb.noise(pv, scale=0.4, detail=2)
    # calm glassy patches vs breeze-rippled bands
    calm = sb.mapr(rip2, 0.4, 0.6, 0.15, 1.0)
    h = sb.m("MULTIPLY", rip, calm)
    # darker toward the viewer, picks up sky toward the horizon (fresnel does most)
    col = sb.ramp(sb.mapr(pos[1], -30, 12), [(0.0, "#0c0c18"), (1.0, "#2a2438")])
    sh = sb.bsdf(col, rough=0.025, spec=0.32, normal=sb.bump(h, 0.08, 0.2))
    from rose_rocks import aerial
    sh = aerial(sb, sh, fog_amt=0.0, y_fog=(4.0, 14.0, 0.6), haze_lo="#c48c98", haze_hi="#c48c98",
                z_range=(0, 1), strength=0.9)
    # dissolve the far edge of the lake into the far layer's mist (no hard horizon line)
    sh = sb.mixsh(sb.mapr(pos[1], 8.0, 13.5), sh, sb.transparent())
    sb.finish(sh)
    ob.data.materials.append(m)
    return ob


def mist(name, x0, x1, y0, y1, z0, z1, density, scale=0.6, cover=0.5, col="#ffe2dc", emis=0.5, xfall=None):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector(((v.co.x + 0.5) * (x1 - x0) + x0, (v.co.y + 0.5) * (y1 - y0) + y0,
                       (v.co.z + 0.5) * (z1 - z0) + z0))
    ob = L.bm_to_obj(name, bm, smooth=False)
    ob["no_wrap"] = True
    m, sb = mat(name)
    pv, pos = sb.periodic_vec(W, zscale=2.5, yscale=0.5)
    n = sb.noise(pv, scale=scale, detail=5, rough=0.6, dist=0.5)
    n2 = sb.noise(pv, scale=scale * 3.5, detail=3)
    zt = sb.mapr(pos[2], z0, z1)
    body = sb.m("SUBTRACT", sb.m("ADD", n, sb.m("MULTIPLY", n2, 0.3)), sb.m("MULTIPLY", zt, 0.6))
    d = sb.mapr(body, cover - 0.12, cover + 0.15)
    # fade in at the far edge so it reads thicker toward the horizon
    d = sb.m("MULTIPLY", d, sb.mapr(pos[1], y0, y0 + 4.0))
    d = sb.m("MULTIPLY", d, sb.mapr(zt, 0.0, 0.08))
    if xfall:
        cx, wdt = xfall
        dx = sb.m("DIVIDE", sb.m("SUBTRACT", pos[0], cx), wdt)
        d = sb.m("MULTIPLY", d, sb.m("EXPONENT", sb.m("MULTIPLY", sb.m("MULTIPLY", dx, dx), -1.0)))
    v = sb.n("ShaderNodeVolumePrincipled")
    v.inputs["Color"].default_value = C(col)
    v.inputs["Anisotropy"].default_value = 0.55
    sb.l(sb.m("MULTIPLY", d, density), v.inputs["Density"])
    v.inputs["Emission Color"].default_value = C("#9a7aa6")
    sb.l(sb.m("MULTIPLY", d, density * emis), v.inputs["Emission Strength"])
    sb.finish_vol(v.outputs[0])
    ob.data.materials.append(m)
    return ob


def splash(name, x, y, r):
    """Spray/mist plume where a waterfall meets the lake."""
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * r * 1.6 + x, v.co.y * r + y, v.co.z * r * 1.1 + ZW + r * 0.5))
    ob = L.bm_to_obj(name, bm, smooth=False)
    m, sb = mat(name)
    p = sb.coord("Object")
    rel = sb.vm("DIVIDE", sb.vm("SUBTRACT", p, (x, y, ZW)), (r * 1.6, r, r * 1.6))
    dist = sb.vm("LENGTH", rel)
    n = sb.noise(p, scale=3.0 / r, detail=4, rough=0.6)
    d = sb.m("MULTIPLY", sb.mapr(dist, 1.0, 0.2), sb.mapr(n, 0.35, 0.65))
    v = sb.n("ShaderNodeVolumePrincipled")
    v.inputs["Color"].default_value = C("#fff0ee")
    v.inputs["Anisotropy"].default_value = 0.4
    sb.l(sb.m("MULTIPLY", d, 3.0), v.inputs["Density"])
    v.inputs["Emission Color"].default_value = C("#b49ab8")
    sb.l(sb.m("MULTIPLY", d, 0.6), v.inputs["Emission Strength"])
    sb.finish_vol(v.outputs[0])
    ob.data.materials.append(m)
    return ob


def shafts(name, cx, wdt, density=0.02):
    """Soft-edged atmospheric volume around the landmark so its towers and the
    floating rock cast visible light shafts."""
    x0, x1 = cx - wdt * 3.0, cx + wdt * 3.0
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector(((v.co.x + 0.5) * (x1 - x0) + x0, (v.co.y + 0.5) * 16 - 4, (v.co.z + 0.5) * 9 + ZW))
    ob = L.bm_to_obj(name, bm, smooth=False)
    ob["no_wrap"] = True
    m, sb = mat(name)
    pos = sb.sep(sb.geo("Position"))
    dx = sb.m("DIVIDE", sb.m("SUBTRACT", pos[0], cx), wdt)
    fx = sb.m("EXPONENT", sb.m("MULTIPLY", sb.m("MULTIPLY", dx, dx), -1.0))
    fz = sb.m("MULTIPLY", sb.mapr(pos[2], ZW, ZW + 1.5), sb.mapr(pos[2], ZW + 9, ZW + 5))
    d = sb.m("MULTIPLY", fx, fz)
    v = sb.n("ShaderNodeVolumePrincipled")
    v.inputs["Color"].default_value = C("#ffd8c8")
    v.inputs["Anisotropy"].default_value = 0.6
    sb.l(sb.m("MULTIPLY", d, density), v.inputs["Density"])
    sb.finish_vol(v.outputs[0])
    ob.data.materials.append(m)
    return ob


def treeline(name, y, z, hmax, mat_):
    """Distant far-shore tree line (periodic) at the lake horizon."""
    prof = L.periodic_profile(W, [(3, 1.0), (5, 0.6), (9, 0.4), (17, 0.25)], 77)
    bm = bmesh.new()
    n = 1600
    top, bot = [], []
    for i in range(n + 1):
        x = -6 + (W + 12) * i / n
        th = 2 * math.pi * x / W
        bumps = abs(math.sin(x * 9.0 + 3 * noise.noise(Vector((math.cos(th) * 5, math.sin(th) * 5, 1)))))
        h = hmax * max(0.0, 0.35 + 0.4 * prof(x) / 2.25) * (0.75 + 0.25 * bumps ** 0.5)
        top.append(bm.verts.new((x, y, z + h)))
        bot.append(bm.verts.new((x, y, z - 0.3)))
    for i in range(n):
        bm.faces.new((bot[i], bot[i + 1], top[i + 1], top[i]))
    ob = L.bm_to_obj(name, bm, mat_, smooth=False)
    ob["no_wrap"] = True
    return ob


def reflection_proxies(rnd):
    """Pale spire / island silhouettes far behind the lake, visible only to
    glossy rays, so the mirror-lake reflects the distant landscape."""
    m, sb = mat("proxy")
    sb.finish(sb.mixsh(0.5, sb.bsdf("#8a7c9a", rough=0.9), sb.emit("#a88aa6", 0.8)))
    for (x, w, h) in ((8.0, 2.4, 6.5), (11.0, 1.8, 4.6), (26.5, 2.2, 6.0), (30.5, 2.0, 5.5), (37.5, 1.3, 4.0),
                      (47.0, 2.0, 5.2), (58.0, 2.6, 7.0), (61.0, 1.5, 4.2)):
        o = R.spire(f"proxy{x}", x, 22.0, ZW - 1.0, h, w, rnd, mat_=m, depth_ratio=0.6)
        o.visible_camera = False
        o.visible_shadow = False
        o.visible_diffuse = False
        o.visible_volume_scatter = False
        o.visible_transmission = False


def stone_lantern(prefix, x, y, z, s, mats):
    parts = []
    parts.append(A.box(prefix + "_base", (x, y, z + 0.1 * s), (0.35 * s, 0.35 * s, 0.2 * s), mat_=mats["stone"]))
    parts.append(A.box(prefix + "_post", (x, y, z + 0.45 * s), (0.14 * s, 0.14 * s, 0.5 * s), mat_=mats["stone"]))
    parts.append(A.box(prefix + "_light", (x, y, z + 0.8 * s), (0.24 * s, 0.24 * s, 0.22 * s), mat_=mats["stone"]))
    parts.append(A.box(prefix + "_glow", (x, y - 0.01, z + 0.8 * s), (0.12 * s, 0.26 * s, 0.1 * s),
                       mat_=mats["window_warm"]))
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=4, radius1=0.3 * s, radius2=0.02 * s, depth=0.22 * s,
                          matrix=Matrix.Translation((x, y, z + 1.02 * s)) @ Matrix.Rotation(math.pi / 4, 4, "Z"))
    parts.append(L.bm_to_obj(prefix + "_cap", bm, mats["stone"], smooth=False))
    lt = bpy.data.lights.new(prefix + "_pl", "POINT")
    lt.energy = 4.0 * s
    lt.color = C("#ffa860")[:3]
    lt.shadow_soft_size = 0.05
    lo = bpy.data.objects.new(prefix + "_pl", lt)
    L.link(lo)
    lo.location = (x, y - 0.2 * s, z + 0.8 * s)
    return parts


def build(samples=32, pct=100):
    s = L.setup_scene(2560, 1080, samples, transparent=True, pct=pct)
    s.cycles.volume_step_rate = 2.0
    s.cycles.volume_max_steps = 160
    world()
    L.strip_camera(W / 2, 25.6, tilt_deg=TILT)
    L.add_sun(energy=9.0)
    rnd = random.Random(77)

    # ---------------- materials
    rockm = R.rock_material("rock_mid", base="#aea8b0", dark="#4e4866", moss_amt=0.7, fog=fog(0.08), scale=0.8)
    rockm_far = R.rock_material("rock_mid_far", base="#b4a6a4", dark="#5a5070", moss_amt=0.6, fog=fog(0.2),
                                scale=0.8)
    stone_cache = {}
    st_fog = fog(0.1)

    def stone_cyl(r):
        k = round(r, 2)
        if k not in stone_cache:
            stone_cache[k] = A.stone_material(f"stone_cyl_{k}", cyl_r=r, fog=st_fog, scale=0.32)
        return stone_cache[k]

    mats = dict(stone=A.stone_material("stone_mid", fog=st_fog, scale=0.32), stone_cyl=stone_cyl,
                roof=A.roof_material("roof_mid", fog=st_fog), window=A.window_material("win"),
                window_warm=A.window_material("win_warm", warm=True),
                metal=A.wood_material("metal", base="#3a3440", fog=st_fog),
                wood=A.wood_material("wood_mid", base="#4a3a36", fog=fog(0.05)))
    pet = T.petal_material("petal_mid", pink="#f2bcd0", white="#fff0f4", deep="#d690b0", fog=fog(0.12), glow=0.06)
    pet_loose = T.petal_material("petal_loose", pink="#f6d0dc", white="#fff4f6", deep="#f0c0d0", fog=fog(0.2),
                                 glow=0.15)
    lf = T.leaf_material("leaf_mid", green="#5f8442", dark="#33502e", fog=fog(0.08))
    bark = T.bark_material("bark_mid", base="#3e2f38", fog=fog(0.06))
    core = T.crown_core_material("core_mid", col="#c98aa6", dark="#6e4462", fog=fog(0.12))
    tmpl = bpy.data.collections.new("tmpl_mid")
    s.collection.children.link(tmpl)
    for k in range(5):
        o = T.blossom_cluster(f"bcl_mid{k}", 0.13, rnd, flowers=7, petal_mat=pet, leaf_mat=lf, leaves=1 + k % 2)
        for c in o.users_collection:
            c.objects.unlink(o)
        tmpl.objects.link(o)
    templates = {"coll": tmpl, "unit": 0.13}
    tmats = {"bark": bark, "core": core}
    shr = bpy.data.collections.new("shrubs_mid")
    s.collection.children.link(shr)
    for k in range(4):
        o = T.leaf_spray(f"shrub_mid{k}", 0.16, rnd, n=12, leaf_mat=lf, droop=0.3)
        for c in o.users_collection:
            c.objects.unlink(o)
        shr.objects.link(o)
    ivy = bpy.data.collections.new("ivy_mid")
    s.collection.children.link(ivy)
    ivym = T.leaf_material("ivy_mid", green="#4f7a3c", dark="#2a4228", yellow="#7f9a4c", fog=fog(0.08))
    for k in range(3):
        o = T.leaf_spray(f"ivy_mid{k}", 0.09, rnd, n=8, leaf_mat=ivym, droop=0.6)
        for c in o.users_collection:
            c.objects.unlink(o)
        ivy.objects.link(o)

    def greenery(ob, dens=90, ivy_d=0.0, seed=0, up=0.45, ivy_mask=0.48):
        if dens:
            L.scatter(ob, None, density=dens, scale=(0.5, 1.2), offset=(-0.01, 0.02), seed=seed, up_min=up,
                      noise_mask=(1.2, 0.4), collection=shr)
        if ivy_d:
            md = L.scatter(ob, None, density=ivy_d, scale=(0.6, 1.3), offset=(0.0, 0.02), seed=seed + 7,
                           noise_mask=(1.6, ivy_mask), collection=ivy)

    def tree(name, x, y, z, h, **kw):
        w, sh, tips = T.blossom_tree(name, rnd, Vector((x, y, z)), h, tmats, templates, **kw)
        return w, sh

    # ---------------- water, far shore, mist
    water()
    shore_m, sb = mat("shore")
    sh_ = sb.bsdf("#5a5a78", rough=0.9)
    sb.finish(sb.mixsh(0.72, sh_, sb.emit("#c08e9e", 0.85)))
    reflection_proxies(rnd)

    # ---------------- 1. lone blossom islet (x~5)
    o = R.outcrop("islet_a", 5.0, 0.5, ZW - 0.7, 2.4, 1.6, rnd, mat_=rockm, depth_ratio=0.7)
    greenery(o, 70, seed=1)
    tree("tree_islet", 5.1, 0.3, ZW + 0.75, 2.9, spread=1.0, lean=0.15, density=1.0)
    bm = bmesh.new()
    for k in range(5):
        T.reeds(bm, rnd, Vector((3.7 + k * 0.6 + rnd.uniform(-.2, .2), -0.4, ZW - 0.05)), 0.5, n=10, width=0.012)
    L.bm_to_obj("reeds_a", bm, lf)

    # ---------------- 2. jetty, boat, bank tree (x~10-16)
    o = R.outcrop("bank", 10.0, -1.5, ZW - 0.6, 3.4, 1.1, rnd, mat_=rockm, depth_ratio=0.8,
                  prof=[(0.0, 1.0), (0.5, 0.95), (1.0, 0.7)])
    greenery(o, 110, seed=2)
    A.jetty("jetty", 11.2, 15.6, -1.9, ZW, ZW + 0.36, rnd, mats["wood"], y_depth=0.85)
    A.rowboat("boat", 14.3, -3.0, ZW - 0.02, 1.7, rnd, mats["wood"], rot=0.12)
    bm = bmesh.new()
    L.flora.tube(bm, [Vector((14.0, -2.2, ZW + 0.4)), Vector((14.15, -2.6, ZW + 0.1)), Vector((14.0, -2.9, ZW + 0.08))],
                 [0.008] * 3, ring=4, bark=0.0)
    L.bm_to_obj("rope", bm, mats["wood"])
    # lantern post at the jetty end
    bm = bmesh.new()
    L.flora.tube(bm, [Vector((15.55, -1.5, ZW + 0.3)), Vector((15.55, -1.5, ZW + 1.25)),
                      Vector((15.55, -1.5, ZW + 1.32))], [0.035, 0.03, 0.03], ring=6, bark=0.1)
    L.flora.tube(bm, [Vector((15.55, -1.5, ZW + 1.25)), Vector((15.8, -1.5, ZW + 1.28))], [0.015, 0.012],
                 ring=4, bark=0.0)
    L.bm_to_obj("lantern_post", bm, mats["wood"])
    A.box("lantern", (15.8, -1.5, ZW + 1.12), (0.09, 0.09, 0.14), mat_=mats["window_warm"])
    lt = bpy.data.lights.new("lantern_pl", "POINT")
    lt.energy = 6.0
    lt.color = C("#ffa860")[:3]
    lo = bpy.data.objects.new("lantern_pl", lt)
    L.link(lo)
    lo.location = (15.8, -1.7, ZW + 1.1)
    tree("tree_bank", 9.3, -0.9, ZW + 0.45, 3.6, spread=1.2, lean=0.35, density=1.0)
    bm = bmesh.new()
    for k in range(9):
        T.reeds(bm, rnd, Vector((8.2 + k * 0.45 + rnd.uniform(-.2, .2), -3.0, ZW - 0.05)), 0.55, n=9, width=0.012)
    L.bm_to_obj("reeds_b", bm, lf)

    # ---------------- 3. LANDMARK: castle cliff island (x~29)
    # a crag of overlapping fluted pillars stepping up to the keep, on a wide
    # flared apron rising out of the water
    crags = [  # name, x, y, top_z, width, depth_ratio, profile
        ("crag_apron", 29.2, 5.6, 4.25, 12.5, 0.45, [(0.0, 1.12), (0.5, 1.0), (1.0, 0.86)]),
        ("crag_keep", 28.6, 4.7, 6.65, 3.6, 0.8, [(0.0, 1.35), (0.35, 1.05), (0.8, 0.9), (1.0, 0.82)]),
        ("crag_hall", 31.3, 5.5, 6.45, 3.4, 0.8, [(0.0, 1.3), (0.4, 1.0), (1.0, 0.85)]),
        ("crag_turret", 26.1, 3.9, 6.05, 2.6, 0.85, [(0.0, 1.4), (0.4, 1.0), (1.0, 0.8)]),
        ("crag_broken", 33.9, 4.8, 5.45, 2.5, 0.85, [(0.0, 1.35), (0.4, 1.0), (1.0, 0.78)]),
        ("crag_bastion", 23.6, 3.0, 4.85, 2.6, 0.85, [(0.0, 1.4), (0.5, 1.0), (1.0, 0.8)]),
    ]
    for (nm, x, y, top, w, dr, prf) in crags:
        base = ZW - 1.2
        o = R.spire(nm, x, y, base, top - base, w, rnd, depth_ratio=dr, mat_=rockm, strata_amp=0.1,
                    flute=0.1, grooves=5, top_round=0.08, crown=prf)
        greenery(o, 130, seed=rnd.randint(0, 99), up=0.5)
    parts = []
    parts += A.tower("keep", 28.55, 4.75, 6.6, 0.52, 2.15, rnd, mats, roof_h=1.3, windows=3, warm_window=1)
    parts += A.tower("tw2", 31.5, 5.7, 6.4, 0.42, 1.45, rnd, mats, roof_h=0.95, windows=2, warm_window=0)
    parts += A.tower("turret", 26.0, 3.9, 6.0, 0.3, 1.05, rnd, mats, roof_h=0.72, windows=1)
    parts += A.tower("tw_broken", 34.0, 4.9, 5.4, 0.38, 1.1, rnd, mats, windows=1, broken=True)
    parts.append(A.wall("wall_kt", 26.3, 28.0, 3.75, 6.0, 0.6, 0.24, rnd, mats, arches=2, arch_w=0.36,
                        broken=0.3, z_end=6.6))
    parts.append(A.wall("wall_kh", 29.1, 31.1, 4.55, 6.6, 0.62, 0.24, rnd, mats, arches=3, arch_w=0.34,
                        broken=0.35, z_end=6.4))
    parts.append(A.wall("wall_hb", 31.95, 33.65, 4.6, 6.4, 0.5, 0.22, rnd, mats, arches=1, arch_w=0.3,
                        broken=0.6, z_end=5.4))
    parts += A.gable_hall("hall", 30.4, 6.3, 6.4, 1.15, 1.15, rnd, mats, depth=1.3)
    parts.append(A.wall("bastion", 22.6, 25.8, 2.4, 4.85, 0.5, 0.24, rnd, mats, arches=2, arch_w=0.36,
                        broken=0.45, z_end=6.0))
    for o in parts:
        if o.data.materials and o.data.materials[0].name.startswith("stone"):
            greenery(o, 0, ivy_d=300, seed=rnd.randint(0, 99), ivy_mask=0.48)
    tree("tree_court", 29.9, 5.2, 6.6, 1.7, spread=1.0, lean=0.25, density=1.0)
    tree("tree_lump", 23.5, 2.7, 4.85, 1.6, spread=1.1, lean=-0.3, density=1.0)
    tree("tree_lumpr", 34.6, 4.4, 5.4, 1.3, spread=1.0, lean=0.35, density=1.0)
    # ivy curtains spilling over the crag edges below the walls
    bm = bmesh.new()
    for (x0, x1, y, ztop, n, lmax) in ((26.9, 29.9, 3.15, 6.55, 16, 2.2), (30.2, 32.1, 4.05, 6.4, 10, 1.8),
                                        (25.3, 26.7, 2.75, 5.95, 7, 1.5), (22.9, 24.3, 1.85, 4.8, 7, 1.2),
                                        (33.3, 34.5, 3.65, 5.35, 6, 1.4)):
        for k in range(n):
            x = x0 + (x1 - x0) * (k + rnd.random()) / n
            Lv = lmax * rnd.uniform(0.35, 1.0)
            ph = rnd.uniform(0, 6)
            pts = [Vector((x + 0.04 * math.sin(i * 0.9 + ph), y - 0.05 - 0.02 * i, ztop - Lv * i / 12)) for i in range(13)]
            L.flora.tube(bm, pts, [0.012 * (1 - i / 14) + 0.004 for i in range(13)], ring=4, bark=0.0)
    cur = L.bm_to_obj("ivy_curtains", bm, bark)
    L.scatter(cur, None, density=260.0, scale=(0.7, 1.4), offset=(0.0, 0.015), seed=33, collection=ivy)
    wfm = R.waterfall_material("wf_mid")
    # main fall pours from the notch between hall crag and broken-tower crag
    R.waterfall("wf_castle", Vector((32.75, 3.6, 5.85)), 0.38, 5.85 - ZW + 0.2, rnd, wfm, arc=0.35, spread=0.7)
    R.waterfall("wf_lump", Vector((24.55, 1.7, 4.7)), 0.18, 4.7 - ZW + 0.2, rnd, wfm, arc=0.2, spread=0.8)
    splash("splash_castle", 32.75, 3.0, 0.9)
    splash("splash_lump", 24.55, 1.4, 0.5)
    splash("splash_fisle", 52.8, 4.5, 0.8)
    # floating rock fragment beside the castle
    fr = R.floating_island("frag", 36.2, 6.5, 8.7, 0.75, rnd, depth=1.5, mat_=rockm, lobes=2)
    greenery(fr, 160, seed=9, up=0.4)
    bm = bmesh.new()
    R.hanging_roots(bm, rnd, [Vector((36.2 + rnd.uniform(-.5, .5), 6.2, 8.4 - rnd.uniform(0, 0.8))) for _ in range(9)],
                    length=(0.5, 1.6), r0=0.025)
    L.bm_to_obj("frag_roots", bm, bark)
    tree("tree_frag", 36.1, 6.4, 8.72, 1.2, spread=1.0, lean=0.1, density=1.0)

    # ---------------- 4. rocky islets with stone lantern (x~40-46)
    for (nm, x, y, h, w) in (("isl_b", 40.6, -0.8, 0.9, 1.7), ("isl_c", 42.8, 1.6, 1.7, 1.5),
                             ("isl_d", 45.4, -2.4, 0.45, 1.0), ("isl_e", 47.0, 2.5, 0.8, 1.2)):
        o = R.spire(nm, x, y, ZW - 0.6, h + 0.6, w, rnd, depth_ratio=0.75, mat_=rockm, strata_amp=0.16,
                    flute=0.12, grooves=4, top_round=0.4, lean=rnd.uniform(-0.15, 0.15),
                    crown=[(0.0, 1.2), (0.35, 1.05), (0.7, 0.85), (1.0, 0.45)])
        greenery(o, 70, seed=rnd.randint(0, 99), up=0.5)
        for k in range(2):
            bx = x + rnd.choice((-1, 1)) * w * rnd.uniform(0.45, 0.7)
            b = R.spire(nm + f"_b{k}", bx, y - rnd.uniform(0.2, 0.6), ZW - 0.4, rnd.uniform(0.5, 0.8),
                        w * rnd.uniform(0.25, 0.4), rnd, depth_ratio=0.8, mat_=rockm, top_round=0.6,
                        crown=[(0.0, 1.1), (0.6, 0.9), (1.0, 0.4)])
    tree("tree_islc", 42.9, 1.3, ZW + 1.7, 2.3, spread=0.9, lean=-0.2, density=1.0)
    stone_lantern("slant", 40.5, -1.0, ZW + 0.85, 0.55, mats)
    bm = bmesh.new()
    for k in range(6):
        T.reeds(bm, rnd, Vector((39.6 + k * 0.5, -1.6, ZW - 0.05)), 0.45, n=8, width=0.011)
    L.bm_to_obj("reeds_c", bm, lf)

    # ---------------- 5. floating island with waterfall into the lake (x~51.5)
    fi = R.floating_island("fisle", 51.6, 6.0, 8.3, 1.75, rnd, depth=3.0, mat_=rockm, lobes=3)
    greenery(fi, 150, seed=11, up=0.4)
    bm = bmesh.new()
    R.hanging_roots(bm, rnd, [Vector((51.6 + rnd.uniform(-1.3, 1.3), 5.6, 8.0 - rnd.uniform(0, 2.2))) for _ in range(20)],
                    length=(0.6, 2.4), r0=0.035)
    L.bm_to_obj("fisle_roots", bm, bark)
    tree("tree_fisle", 51.2, 5.9, 8.34, 2.6, spread=1.1, lean=-0.15, density=1.0)
    R.waterfall("wf_fisle", Vector((52.7, 4.9, 8.2)), 0.34, 8.2 - ZW + 0.2, rnd, wfm, arc=0.15, spread=0.9)

    # ---------------- 6. ruined arch standing in the lake (x~57.5)
    arch_stone = A.stone_material("arch_stone", base="#c4b6ac", fog=fog(0.12), scale=0.3, moss_amt=0.7)
    arch_parts = A.stone_arch("lake_arch", 57.6, 1.5, ZW - 0.6, 1.7, 2.6, rnd, dict(mats, stone=arch_stone))
    for o in arch_parts:
        greenery(o, 60, ivy_d=90, seed=rnd.randint(0, 99), up=0.6, ivy_mask=0.6)
    o = R.outcrop("arch_rubble", 58.9, 0.6, ZW - 0.5, 0.75, 1.1, rnd, mat_=rockm)
    greenery(o, 120, seed=21)

    # ---------------- petals: drifting in the air and floating on the water
    bm = bmesh.new()
    for (cx, cy, cz, spread, n) in ((5.0, 0.0, ZW + 2.5, 2.5, 120), (9.5, -1.0, ZW + 2.8, 3.0, 160),
                                    (30.0, 4.0, 8.0, 3.0, 80), (43.0, 1.0, ZW + 2.0, 2.5, 90),
                                    (51.4, 5.5, 8.8, 2.5, 90)):
        for _ in range(n):
            p = Vector((cx + rnd.gauss(0, spread), cy + rnd.uniform(-2, 0), cz + rnd.gauss(0, spread * 0.5)))
            p.z = max(p.z, ZW + 0.05)
            L.flora.leaf_card(bm, p, Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-1, 1))).normalized(),
                              Vector((rnd.uniform(-1, 1), 0, rnd.uniform(-1, 1))).normalized(),
                              rnd.uniform(0.025, 0.04), "petal")
    for (cx, cy, n) in ((5.5, -1.0, 140), (10.0, -2.5, 200), (43.0, 0.0, 120), (30.0, 2.5, 80)):
        for _ in range(n):
            p = Vector((cx + rnd.gauss(0, 1.6), cy + rnd.gauss(0, 1.2), ZW + 0.004))
            L.flora.leaf_card(bm, p, Vector((0, 0, 1)), Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), 0)).normalized(),
                              rnd.uniform(0.025, 0.04), "petal")
    L.bm_to_obj("petals", bm, pet_loose, smooth=False)

    # ---------------- atmosphere
    mist("mist_lake", -8, W + 8, -1.0, 13.0, ZW - 0.1, ZW + 1.3, 0.15, scale=0.5, cover=0.55)
    mist("mist_falls", 20.0, 40.0, 0.5, 6.0, ZW - 0.1, ZW + 2.2, 0.8, scale=1.2, cover=0.45, xfall=(30.5, 3.0))
    # painted-style light shafts slanting with the sun, behind and in front of the landmark
    L.light_beams("beams_back", [(36.6, 11.6, 10.5, 0.5, 1.7, 0.32), (35.2, 11.6, 11.0, 0.3, 1.1, 0.22),
                                 (39.2, 11.6, 12.5, 0.8, 2.4, 0.28), (33.6, 11.6, 9.5, 0.25, 0.9, 0.18),
                                 (56.2, 11.6, 10.0, 0.4, 1.5, 0.22), (58.8, 11.6, 11.5, 0.6, 2.0, 0.18),
                                 (10.0, 11.6, 9.0, 0.4, 1.4, 0.14)], y=8.0, seed=1, strength=1.3)
    L.light_beams("beams_front", [(41.2, 11.6, 13.0, 0.6, 2.6, 0.1), (44.2, 11.6, 14.0, 0.4, 1.8, 0.08),
                                  (24.0, 11.6, 9.0, 0.3, 1.2, 0.08)], y=-1.0, seed=2)
    L.wrap_duplicates(W, margin=6.0)
    return s
