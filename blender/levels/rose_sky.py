"""Rosefall sky layer: perspective dawn sky, volumetric cumulus (analytic SDF
clouds), crepuscular haze, sun in haze, faint distant ranges, lake to horizon."""
import math
import random
import bpy
import bmesh
from mathutils import Vector, noise

import rose_lib as L
from rose_lib import C, SB, mat

CAM_POS = Vector((0, 0, 3.0))
PITCH = math.radians(5.5)
TAN_H = math.tan(math.radians(30))
TAN_V = TAN_H * 1080 / 1920
SKY_SUN = Vector((0.12, 1.0, 0.072)).normalized()


def screen_to_world(u, row, dist):
    xc = (u - 0.5) * 2 * TAN_H
    yc = (540 - row) / 540 * TAN_V
    # camera forward rotated up by PITCH
    fwd = Vector((0, math.cos(PITCH), math.sin(PITCH)))
    up = Vector((0, -math.sin(PITCH), math.cos(PITCH)))
    right = Vector((1, 0, 0))
    d = fwd + right * xc + up * yc
    return CAM_POS + d * dist


def world_shader(strength=1.0):
    w = bpy.context.scene.world
    sb = SB(w, world=True)
    d = sb.coord("Generated")
    z = sb.sep(d)[2]
    # gradient on elevation
    el = sb.mapr(z, -0.05, 0.75)
    grad = sb.ramp(el, [(0.0, "#a8708a"), (0.07, L.SKY_HOR), (0.12, "#d98a8c"), (0.22, L.SKY_LOW),
                        (0.42, L.SKY_MID), (0.8, L.SKY_ZEN)], interp="EASE")
    dot = sb.vm("DOT_PRODUCT", d, tuple(SKY_SUN))
    dotc = sb.m("MAXIMUM", dot, 0.0)
    halo = sb.m("ADD", sb.m("MULTIPLY", sb.m("POWER", dotc, 40.0), 1.2), sb.m("MULTIPLY", sb.m("POWER", dotc, 900.0), 2.5))
    wide = sb.m("MULTIPLY", sb.m("POWER", dotc, 6.0), 0.22)
    # horizon-hugging warm band, wider near the sun
    hz = sb.m("MULTIPLY", sb.mapr(z, 0.16, 0.0), sb.m("POWER", dotc, 1.5))
    glow = sb.m("ADD", sb.m("ADD", halo, wide), sb.m("MULTIPLY", hz, 0.7))
    col = sb.mix(sb.m("MINIMUM", glow, 1.0), grad, "#ffb27a", "ADD")
    disk = sb.mapr(dot, math.cos(math.radians(0.75)), math.cos(math.radians(0.6)))
    bg = sb.n("ShaderNodeBackground")
    sb.l(col, bg.inputs[0])
    bg.inputs[1].default_value = strength
    sun = sb.emit("#ffdcb0", 22.0)
    sb.finish(sb.mixsh(disk, bg.outputs[0], sun))


# --------------------------------------------------------------- clouds
def cloud_spheres(rnd, base, width, height, tiers=3, base_r=None):
    """Cumulus mass: a wide base row of overlapping domes + rising cauliflower tiers."""
    sp = []
    br = base_r or height * 0.32
    n = max(3, int(width / (br * 1.1)))
    for i in range(n):
        t = (i + 0.5) / n
        x = base.x + (t - 0.5) * width
        hump = math.sin(math.pi * t) ** 0.7
        r = br * rnd.uniform(0.75, 1.15) * (0.6 + 0.5 * hump)
        sp.append((Vector((x, base.y + rnd.uniform(-0.3, 0.3) * br, base.z + r * 0.7)), r))
    for k in range(1, tiers):
        m = max(1, int(n * (1 - k / (tiers + 0.5))))
        for j in range(m):
            t = rnd.uniform(0.2, 0.8) if m > 1 else rnd.uniform(0.4, 0.6)
            x = base.x + (t - 0.5) * width * (1 - k * 0.22)
            hump = math.sin(math.pi * t)
            r = br * rnd.uniform(0.8, 1.2) * (0.8 + 0.4 * hump) * (1 - 0.12 * k)
            z = base.z + br * 0.6 + k * (height / tiers) * hump * rnd.uniform(0.8, 1.15)
            sp.append((Vector((x, base.y + rnd.uniform(-0.4, 0.4) * br, z)), r))
    return sp


def cloud_object(name, spheres, base_z, density=0.06, soft=None, billow=None, k=None, wisp=0.5,
                 color="#ffffff", seed=0.0, flat=0.6, ambient=0.012):
    rmax = max(r for _, r in spheres)
    soft = soft or rmax * 0.09
    billow = billow or rmax * 0.55
    k = k or rmax * 0.45
    lo = Vector((min(c.x - r for c, r in spheres), min(c.y - r for c, r in spheres), base_z - rmax * 0.3))
    hi = Vector((max(c.x + r for c, r in spheres), max(c.y + r for c, r in spheres), max(c.z + r for c, r in spheres)))
    lo -= Vector((billow, billow, 0))
    hi += Vector((billow, billow, billow))
    ctr = (lo + hi) / 2
    size = hi - lo
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * size.x, v.co.y * size.y, v.co.z * size.z))
    ob = L.bm_to_obj(name, bm, smooth=False)
    ob.location = ctr
    m, sb = mat(name)
    p = sb.coord("Object")  # local = world - ctr
    d = None
    for c, r in spheres:
        cl = tuple(c - ctr)
        di = sb.m("SUBTRACT", sb.vm("DISTANCE", p, cl), r)
        d = di if d is None else sb.m("SMOOTH_MIN", d, di, k)
    # flat-ish base
    zl = sb.sep(p)[2]
    basecut = sb.m("SUBTRACT", base_z - ctr.z, zl)
    d = sb.m("SMOOTH_MAX", d, sb.m("MULTIPLY", basecut, flat), rmax * 0.3)
    # cauliflower billows: voronoi cells (bulge at cell centres)
    vd = sb.voronoi(sb.vm("ADD", p, (seed * 37.0, seed * 11.0, 0)), scale=1.0 / (rmax * 0.5))
    d = sb.m("ADD", d, sb.m("MULTIPLY", sb.m("SUBTRACT", vd, 0.45), billow))
    # fbm: medium lumps + fine edge detail in one lookup
    fn = sb.noise(sb.vm("ADD", p, (seed * 13, 0, 0)), scale=1.0 / (rmax * 0.3), detail=5, rough=0.62)
    d = sb.m("ADD", d, sb.m("MULTIPLY", sb.m("SUBTRACT", fn, 0.5), rmax * 0.45))
    dens = sb.mapr(sb.m("MULTIPLY", d, -1.0), 0.0, soft)
    # wispy erosion, stronger towards the base
    er = sb.mapr(fn, 0.5 - wisp * 0.25, 0.6)
    dens = sb.m("MULTIPLY", dens, er)
    v = sb.n("ShaderNodeVolumePrincipled")
    v.inputs["Color"].default_value = C(color)
    v.inputs["Anisotropy"].default_value = 0.55
    dd = sb.m("MULTIPLY", dens, density)
    sb.l(dd, v.inputs["Density"])
    # cheap multiple-scattering stand-in: ambient sky light inside the cloud,
    # lavender low in the cloud, warmer near the top
    zt = sb.mapr(zl, base_z - ctr.z, hi.z - ctr.z)
    amb = sb.ramp(zt, [(0.0, "#5a4f84"), (0.6, "#7a6a9c"), (1.0, "#9c7fa4")])
    sb.l(amb, v.inputs["Emission Color"])
    sb.l(sb.m("MULTIPLY", dens, ambient), v.inputs["Emission Strength"])
    sb.finish_vol(v.outputs[0])
    ob.data.materials.append(m)
    return ob


def cirrus(name, ctr, size, density=0.004, seed=1.0):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * size.x, v.co.y * size.y, v.co.z * size.z))
    ob = L.bm_to_obj(name, bm, smooth=False)
    ob.location = ctr
    m, sb = mat(name)
    p = sb.coord("Object")
    ps = sb.mapv(p, scale=(1 / 900, 1 / 260, 1 / 30), rot=(0, 0, 0.25))
    n = sb.noise(ps, scale=1.0, detail=6, rough=0.62, dist=0.6, w=seed, dims="4D")
    n2 = sb.noise(sb.mapv(p, scale=(1 / 220, 1 / 220, 1 / 40)), scale=1.0, detail=3, w=seed + 3, dims="4D")
    dens = sb.m("MULTIPLY", sb.mapr(n, 0.52, 0.72), sb.mapr(n2, 0.4, 0.65))
    zl = sb.sep(p)[2]
    prof = sb.mapr(sb.m("ABSOLUTE", zl), size.z * 0.5, 0.0)
    v = sb.n("ShaderNodeVolumePrincipled")
    v.inputs["Color"].default_value = C("#ffffff")
    v.inputs["Anisotropy"].default_value = 0.5
    sb.l(sb.m("MULTIPLY", sb.m("MULTIPLY", dens, prof), density), v.inputs["Density"])
    sb.finish_vol(v.outputs[0])
    ob.data.materials.append(m)
    return ob


def slab_clouds(name, ctr, size, cell=150.0, stretch=2.0, density=0.03, coverage=0.5, macro=2500.0,
                seed=0.0, color="#ffe4d8"):
    """Flat cloud deck: cellular clumps under a large-scale coverage mask; flat
    bases, rounded tops.  Seen in perspective it foreshortens toward the horizon."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * size.x, v.co.y * size.y, v.co.z * size.z))
    ob = L.bm_to_obj(name, bm, smooth=False)
    ob.location = ctr
    m, sb = mat(name)
    p = sb.coord("Object")
    mac = sb.noise(sb.mapv(p, scale=(1 / (macro * 1.6), 1 / macro, 0)), scale=1.0, detail=2, w=seed, dims="4D")
    cov = sb.mapr(mac, coverage, coverage + 0.14)
    cl = sb.noise(sb.mapv(p, scale=(1 / (cell * stretch), 1 / cell, 1 / (cell * 0.7))), scale=1.0, detail=6,
                  rough=0.6, w=seed + 2, dims="4D")
    zt = sb.mapr(sb.sep(p)[2], -size.z / 2, size.z / 2)
    body = sb.m("SUBTRACT", sb.m("MULTIPLY", cl, cov), sb.m("MULTIPLY", zt, 0.35))
    dens = sb.mapr(body, 0.28, 0.42)
    dens = sb.m("MULTIPLY", dens, sb.mapr(zt, 0.0, 0.15))
    v = sb.n("ShaderNodeVolumePrincipled")
    v.inputs["Color"].default_value = C(color)
    v.inputs["Anisotropy"].default_value = 0.6
    sb.l(sb.m("MULTIPLY", dens, density), v.inputs["Density"])
    sb.l(sb.ramp(zt, [(0.0, "#3a3466"), (1.0, "#6a5a8e")]), v.inputs["Emission Color"])
    sb.l(sb.m("MULTIPLY", dens, density * 0.25), v.inputs["Emission Strength"])
    sb.finish_vol(v.outputs[0])
    ob.data.materials.append(m)
    return ob


def haze_volume(density=0.0007, H=140.0):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * 6000, v.co.y * 5200 + 2600 - 2, v.co.z * 1600 + 795))
    ob = L.bm_to_obj("haze", bm, smooth=False)
    m, sb = mat("haze")
    z = sb.sep(sb.geo("Position"))[2]
    fall = sb.m("EXPONENT", sb.m("DIVIDE", sb.m("MULTIPLY", sb.m("MAXIMUM", z, 0.0), -1.0), H))
    v = sb.n("ShaderNodeVolumePrincipled")
    v.inputs["Color"].default_value = C("#ffe6dc")
    v.inputs["Anisotropy"].default_value = 0.72
    sb.l(sb.m("MULTIPLY", fall, density), v.inputs["Density"])
    sb.finish_vol(v.outputs[0])
    ob.data.materials.append(m)
    return ob


def far_ranges():
    """Very distant pale ranges on the horizon (just shapes in haze)."""
    rnd = random.Random(5)
    for k, (dist, hmax, seed) in enumerate(((3400, 150, 1.0), (2600, 95, 7.0))):
        bm = bmesh.new()
        n = 400
        top, bot = [], []
        for i in range(n + 1):
            x = -2600 + 5200 * i / n
            h = hmax * (0.35 + 0.65 * max(0.0, noise.noise(Vector((x / 700, seed, 0)))) +
                        0.25 * ridge(x / 160 + seed))
            h *= 0.5 + 0.5 * (1 + math.sin(x / 900 + seed)) / 2
            top.append(bm.verts.new((x, dist + rnd.uniform(-5, 5), h)))
            bot.append(bm.verts.new((x, dist, -20)))
        for i in range(n):
            bm.faces.new((bot[i], bot[i + 1], top[i + 1], top[i]))
        m, sb = mat(f"range{k}")
        sh = sb.bsdf("#6e6890" if k == 0 else "#5d5a80", rough=0.9)
        sb.finish(sb.mixsh(0.72 if k == 0 else 0.6, sh, sb.emit("#c79aaa" if k == 0 else "#a985a2", 0.8)))
        L.bm_to_obj(f"range{k}", bm, m, smooth=False)


def ridge(x):
    return 1.0 - abs(noise.noise(Vector((x, 0.3, 0.7))))


def lake():
    bm = bmesh.new()
    s = 6000
    vs = [bm.verts.new(v) for v in ((-s, -10, 0), (s, -10, 0), (s, 5000, 0), (-s, 5000, 0))]
    bm.faces.new(vs)
    m, sb = mat("lake")
    p = sb.geo("Position")
    rip = sb.noise(sb.mapv(p, scale=(0.02, 0.25, 1)), scale=1.0, detail=4, rough=0.5)
    sb.finish(sb.bsdf("#1a1a2c", rough=0.04, spec=0.6, normal=sb.bump(rip, 0.12, 1.0)))
    L.bm_to_obj("lake", bm, m, smooth=False)


def build(samples=64, pct=100):
    s = L.setup_scene(1920, 1080, samples, transparent=False, pct=pct)
    s.cycles.volume_bounces = 0
    s.cycles.volume_step_rate = 2.0
    s.cycles.volume_max_steps = 256
    world_shader(0.75)
    cd = bpy.data.cameras.new("Cam")
    cd.lens_unit = "FOV"
    cd.sensor_fit = "HORIZONTAL"
    cd.angle = math.radians(60)
    cd.clip_end = 20000
    cam = bpy.data.objects.new("Cam", cd)
    L.link(cam)
    cam.location = CAM_POS
    cam.rotation_euler = (math.radians(90) + PITCH, 0, 0)
    s.camera = cam
    L.add_sun(SKY_SUN, energy=7.0, color=L.SUN_COL, angle=1.2)

    rnd = random.Random(11)
    # distant towering cumulus on the right horizon, sunward flank lit rose-gold
    clouds = []
    b = screen_to_world(0.84, 700, 7200)
    b.z = 60
    sp = cloud_spheres(rnd, b, 2300, 3000, tiers=8, base_r=340)
    clouds.append(cloud_object("cu_tower", sp, b.z, density=0.014, seed=2.0, wisp=0.6, color="#ffe6da",
                               ambient=0.006))
    # lower cumulus bank left of the sun
    b = screen_to_world(0.2, 700, 8000)
    b.z = 80
    sp = cloud_spheres(rnd, b, 3000, 900, tiers=3, base_r=380)
    clouds.append(cloud_object("cu_left", sp, b.z, density=0.012, seed=5.0, wisp=0.8, color="#ffe6da",
                               ambient=0.006))
    # altocumulus deck across the upper sky (pink undersides near the sun)
    clouds.append(slab_clouds("alto", Vector((0, 6400, 860)), Vector((22000, 9600, 100)), cell=120, stretch=1.7,
                              density=0.014, coverage=0.5, macro=2600, seed=1.0))
    # thin low streaks crossing the sun
    clouds.append(slab_clouds("streaks", Vector((0, 9000, 400)), Vector((30000, 9000, 30)), cell=260, stretch=7.0,
                              density=0.012, coverage=0.5, macro=3000, seed=4.0))
    # cheat key light (light-linked to clouds only): rose-gold from the right/front
    # so the cloud flanks read lit while the visible sun stays low behind them
    cc = bpy.data.collections.new("clouds")
    s.collection.children.link(cc)
    for o in clouds:
        for c in o.users_collection:
            c.objects.unlink(o)
        cc.objects.link(o)
    key = L.add_sun(Vector((0.75, -0.45, 0.32)).normalized(), energy=3.0, color="#ffb08c", angle=3)
    key.light_linking.receiver_collection = cc
    far_ranges()
    lake()
    return s
