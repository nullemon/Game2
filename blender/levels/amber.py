"""Amber Hollow (level 1) -- background art, modelled + lit + rendered in Cycles.

    /tmp/claude-0/bvenv/bin/python blender/levels/amber.py              # all layers, final quality
    /tmp/claude-0/bvenv/bin/python blender/levels/amber.py far mid      # selected layers
    ... --preview      50 % resolution, low samples (iteration)
    ... --comp         only rebuild the review composites from existing outputs

Layers (ART_SPEC.md contract):
  game/assets/bg/amber_sky.webp   1920x1080  opaque
  game/assets/bg/amber_far.webp   3840x1080  RGBA, wraps
  game/assets/bg/amber_mid.webp   6400x1080  RGBA, wraps
  game/assets/bg/amber_near.webp 10240x1080  RGBA, wraps
  game/assets/fg/amber_front.webp 2560x420   RGBA, tiles
"""
import math
import os
import random
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import amber_lib as L  # noqa: E402
from amber_lib import Buf, hexcol, Vector  # noqa: E402
import bpy  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(HERE))
SCR = "/tmp/claude-0/amber"
REVIEW = "/tmp/claude-0/review"
H = 10.8
PREVIEW = "--preview" in sys.argv

# sun from upper-right, behind the scene, travelling toward camera / down-left
SUN_COL = hexcol("#ffdaa2")


def cfg(samples):
    return (50, max(8, samples // 3)) if PREVIEW else (100, samples)


def render(path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    s = bpy.context.scene
    reg = os.environ.get("AMBER_REGION")
    if reg:   # iterate on a window of the strip: AMBER_REGION=x0,x1 (Blender units)
        x0, x1 = map(float, reg.split(","))
        cam = s.camera
        full = cam.data.ortho_scale
        s.render.resolution_x = int(s.render.resolution_x * (x1 - x0) / full)
        cam.data.ortho_scale = max(x1 - x0, H * (x1 - x0) / (x1 - x0) if (x1 - x0) > H else H)
        cam.location.x = (x0 + x1) / 2
        path = path.replace(".png", "_region.png")
    s.render.filepath = path
    t = time.time()
    bpy.ops.render.render(write_still=True)
    dt = time.time() - t
    print(f"[amber] rendered {path} in {dt:.0f}s", flush=True)
    return dt


# ============================================================================ SKY
def build_sky():
    pct, spp = cfg(40)
    s = L.new_scene(1920, 1080, spp, False, pct, look="AgX - Punchy")
    s.cycles.volume_bounces = 1
    s.cycles.volume_max_steps = 160
    cd = bpy.data.cameras.new("SkyCam")
    cd.lens = 24
    cd.clip_end = 3000
    cam = bpy.data.objects.new("SkyCam", cd)
    s.collection.objects.link(cam)
    cam.location = (0, 0, 2)
    cam.rotation_euler = (math.radians(90 + 9), 0, 0)
    s.camera = cam
    to_sun = Vector((0.30, 1.0, 0.035)).normalized()
    L.sun(-to_sun, 6.0, hexcol("#ffc883"), 3.0)
    # world: dusky teal-grey zenith -> warm cream-gold horizon + haze-diffused sun glow
    w = s.world
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    nb = L.NB.__new__(L.NB)
    nb.nt = nt
    out = nt.nodes.new("ShaderNodeOutputWorld")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    zz = nb.math("DIVIDE", nb.math("ADD", sep.outputs[2], 0.12), 1.12)
    P = lambda z: (z + 0.12) / 1.12
    grad = nb.ramp(zz, [
        (0.0, hexcol("#4e4438")), (P(-0.03), hexcol("#a8845c")), (P(0.0), hexcol("#dcb682")),
        (P(0.025), hexcol("#e9c690")), (P(0.08), hexcol("#c49c72")),
        (P(0.18), hexcol("#7f786c")), (P(0.32), hexcol("#4b5d68")), (P(0.55), hexcol("#2e3e4c")), (1.0, hexcol("#1c2430"))])
    dp = nt.nodes.new("ShaderNodeVectorMath")
    dp.operation = "DOT_PRODUCT"
    nt.links.new(tc.outputs["Generated"], dp.inputs[0])
    dp.inputs[1].default_value = tuple(to_sun)
    d = dp.outputs["Value"]
    g1 = nb.math("POWER", nb.math("MAXIMUM", d, 0.0), 600.0)    # tight core
    g2 = nb.math("POWER", nb.math("MAXIMUM", d, 0.0), 40.0)     # halo
    g3 = nb.math("POWER", nb.math("MAXIMUM", d, 0.0), 6.0)      # broad warm wash
    glow = nb.math("ADD", nb.math("ADD", nb.math("MULTIPLY", g1, 6.0), nb.math("MULTIPLY", g2, 1.4)),
                   nb.math("MULTIPLY", g3, 0.6))
    col = nb.mix_rgb(nb.math("MINIMUM", glow, 1.0), grad, hexcol("#ffe2a8"), "ADD")
    bg = nt.nodes.new("ShaderNodeBackground")
    nt.links.new(col, bg.inputs[0])
    bg.inputs[1].default_value = 0.9
    nt.links.new(bg.outputs[0], out.inputs[0])

    # cloud deck: stratocumulus banks, lit from below by the low sun
    m = bpy.data.materials.new("Clouds")
    cb = L.NB(m)
    g = cb.n("ShaderNodeNewGeometry")
    sp = cb.n("ShaderNodeVectorMath", operation="MULTIPLY")
    cb.l(g.outputs["Position"], sp.inputs[0])
    sp.inputs[1].default_value = (0.010, 0.006, 0.03)
    n1 = L._noise(cb, sp.outputs[0], 1.0, 8, 0.58, lac=2.2)
    warp = cb.n("ShaderNodeVectorMath", operation="MULTIPLY")
    cb.l(g.outputs["Position"], warp.inputs[0])
    warp.inputs[1].default_value = (0.002, 0.0015, 0.0)
    n0 = L._noise(cb, warp.outputs[0], 1.0, 2, 0.5)
    sepz = cb.n("ShaderNodeSeparateXYZ")
    cb.l(g.outputs["Position"], sepz.inputs[0])
    # vertical profile inside the slab: flat-ish base, rounded tops
    zp = cb.n("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP")
    cb.l(sepz.outputs[2], zp.inputs["Value"])
    zp.inputs["From Min"].default_value = 36
    zp.inputs["From Max"].default_value = 62
    prof = cb.math("MULTIPLY", cb.math("SUBTRACT", 1.0, zp.outputs[0]), 1.0)
    cov = cb.math("ADD", cb.math("MULTIPLY", n0.outputs["Fac"], 0.7), 0.0)
    dens = cb.math("SUBTRACT", cb.math("ADD", n1.outputs["Fac"], cb.math("MULTIPLY", cov, 0.55)),
                   cb.math("ADD", 0.645, cb.math("MULTIPLY", cb.math("SUBTRACT", 1.0, prof), 0.4)))
    hfp = cb.n("ShaderNodeVectorMath", operation="MULTIPLY")
    cb.l(g.outputs["Position"], hfp.inputs[0])
    hfp.inputs[1].default_value = (0.05, 0.03, 0.12)
    hf = L._noise(cb, hfp.outputs[0], 1.0, 6, 0.6)
    dens = cb.math("SUBTRACT", dens, cb.math("MULTIPLY", hf.outputs["Fac"], 0.08))
    dens = cb.math("MULTIPLY", cb.math("MAXIMUM", dens, 0.0), 5.0)
    bottom = cb.n("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP")
    cb.l(sepz.outputs[2], bottom.inputs["Value"])
    bottom.inputs["From Min"].default_value = 30
    bottom.inputs["From Max"].default_value = 37
    dens = cb.math("MULTIPLY", dens, bottom.outputs[0])
    pv = cb.n("ShaderNodeVolumePrincipled")
    pv.inputs["Color"].default_value = hexcol("#dfe3e8")
    pv.inputs["Anisotropy"].default_value = 0.5
    cb.l(dens, pv.inputs["Density"])
    cb.l(pv.outputs[0], cb.out.inputs["Volume"])
    me = bpy.data.meshes.new("CloudBox")
    x0, x1, y0, y1, z0, z1 = -900, 900, 30, 1400, 30, 64
    v = [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
    me.from_pydata(v, [], [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
    me.materials.append(m)
    s.collection.objects.link(bpy.data.objects.new("Clouds", me))
    # light atmospheric haze near the horizon (gives the sun a soft veil)
    hz = L.mat_volume("SkyHaze", 0.0016, "#f6dcae", 0.75, zdecay=14.0)
    me2 = bpy.data.meshes.new("HazeBox")
    v = [(x, y, z) for x in (-900, 900) for y in (5, 1400) for z in (-5, 29)]
    me2.from_pydata(v, [], [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
    me2.materials.append(hz)
    s.collection.objects.link(bpy.data.objects.new("Haze", me2))
    # a loose skein of distant birds
    birds = Buf()
    rb = random.Random(5)
    for i in range(9):
        p = Vector((-16 + i * 2.0 + rb.uniform(-1.0, 1.0), 95, 14 + i * 0.45 + rb.uniform(-1.0, 1.0)))
        span = rb.uniform(0.9, 1.3)
        flap = rb.uniform(-0.25, 0.35)
        pts = [p + Vector((-span, 0, span * flap)), p + Vector((-span * 0.45, 0, span * 0.12)), p,
               p + Vector((span * 0.45, 0, span * 0.12)), p + Vector((span, 0, span * flap))]
        L.tube(birds, pts, [0.03, 0.06, 0.08, 0.06, 0.03], ring=4, bark=0, cap=False)
    birds.obj("Birds", L.mat_simple("BirdM", "#2a2622", 0.9))
    return render(f"{SCR}/sky.png")


# ============================================================================ FAR
# to-sun direction: high right and behind -> rim light on right-facing edges,
# forward-scattered shafts toward camera
SUN_DIR = Vector((-0.60, -0.65, -0.45))
SUN_MID = Vector((-0.35, -0.80, -0.50))   # steeper for the forest shafts


def far_vegetation(leaves, wood, rnd, crown, top, r, scale=1.0):
    """Bushy tree crowns along a spire's broken top + a few lone pines."""
    for p in crown:
        if rnd.random() < 0.75:
            q = p.lerp(top, rnd.uniform(0.0, 0.3)) + Vector((0, 0, rnd.uniform(0.0, 0.12)))
            s = rnd.uniform(0.18, 0.42) * scale
            L.clump(leaves, rnd, q + Vector((0, 0, s * 0.3)), s, s * 0.55, int(60 * scale), 0.06 * scale)
    for _ in range(rnd.randint(1, 4)):
        p = top + Vector((rnd.uniform(-0.7, 0.7) * r, rnd.uniform(-0.4, 0.3) * r, -0.05))
        h = rnd.uniform(0.6, 1.3) * scale
        L.tube(wood, [p, p + Vector((rnd.gauss(0, 0.03), 0, h))], [0.025 * scale, 0.006], ring=5, bark=0)
        for j in range(7):
            t = j / 7
            L.clump(leaves, rnd, p + Vector((0, 0, h * (0.3 + 0.68 * t))), (0.2 * (1 - t) + 0.04) * scale,
                    0.06 * scale, int(18 * scale), 0.055 * scale)


def ledge_shrubs(leaves, rnd, x, y, z, h, r, lean, n):
    for k in range(n):
        tz = rnd.uniform(0.25, 0.92)
        side = rnd.choice((-1, 1, 1))
        p = Vector((x + side * r * rnd.uniform(0.8, 1.05) + lean * h * tz ** 2, y - r * 0.55, z + tz * h))
        L.clump(leaves, rnd, p, rnd.uniform(0.12, 0.3), rnd.uniform(0.06, 0.13), 22, 0.055)
        if rnd.random() < 0.5:   # trailing vine curtain below the shrub
            for v in range(rnd.randint(2, 5)):
                st = p + Vector((rnd.uniform(-0.15, 0.15), -0.05, 0))
                ln = rnd.uniform(0.3, 1.2)
                for j in range(int(ln / 0.07)):
                    L.leaf(leaves, st + Vector((rnd.gauss(0, 0.02), 0, -j * 0.07)), Vector((0, -1, 0)),
                           Vector((0, 0, -1)), 0.06, aspect=0.5)


def build_far():
    W = 38.4
    pct, spp = cfg(32)
    L.new_scene(3840, 1080, spp, True, pct)
    L.strip_camera(W, tilt_deg=0.0)
    bpy.context.scene.view_settings.exposure = 0.7
    bpy.context.scene.view_settings.look = "AgX - Punchy"
    L.set_world(None, 0.3, top=hexcol("#56707e"), bottom=hexcol("#6c5a40"))
    L.sun(SUN_DIR, 12.0, hexcol("#ffc878"), 1.5)
    rnd = random.Random(11)
    rock, wood, leaves = Buf(), Buf(), Buf()
    # hand-placed spire clusters: list of (x, y, base z, height, radius, lean, terraces, crag)
    spires = [
        # A -- colossal hero (85% of frame) with a companion, a leaner and small ones
        (5.4, 11, -1.6, 10.9, 1.45, -0.012, 6, 1.0),
        (7.3, 14, -1.5, 7.2, 0.95, 0.03, 4, 1.15),
        (3.1, 22, -1.2, 4.6, 0.7, -0.03, 3, 1.2),
        (9.1, 27, -1.0, 5.8, 0.55, 0.075, 4, 1.0),
        (1.2, 40, -1.0, 7.4, 1.2, 0.0, 4, 0.9),
        # quiet gap: a lone needle and a ghost
        (14.6, 31, -1.0, 5.2, 0.36, 0.06, 6, 0.8),
        (12.4, 46, -1.0, 4.4, 0.9, 0.0, 3, 0.8),
        # B -- waterfall giant + leaning tower + small foot spires
        (22.0, 10, -2.0, 10.6, 1.6, 0.0, 6, 1.0),
        (24.6, 18, -1.5, 8.1, 0.9, -0.06, 5, 1.1),
        (20.0, 29, -1.0, 6.2, 0.8, 0.03, 4, 1.0),
        (26.8, 34, -1.0, 4.6, 0.7, -0.02, 3, 1.1),
        (18.4, 15, -1.5, 3.4, 0.75, 0.04, 3, 1.3),
        # big distant mesa ghost in the second gap
        (30.4, 47, -1.0, 8.2, 2.0, 0.0, 5, 0.7),
        # C -- modest right group
        (34.4, 15, -1.5, 6.4, 0.95, -0.04, 5, 1.1),
        (36.3, 24, -1.0, 4.0, 0.65, 0.05, 3, 1.2),
        (33.0, 31, -1.0, 5.3, 0.6, 0.02, 4, 1.0),
    ]
    for (x, y, z, h, r, lean, ter, crag) in spires:
        top, crown = L.spire(rock, rnd, Vector((x, y, z)), h, r, lean=lean, terraces=ter,
                             rings=int(70 + h * 10), seg=44, crag=crag)
        far_vegetation(leaves, wood, rnd, crown, top, r, 1.0 if y < 40 else 1.4)
        if y < 40:
            ledge_shrubs(leaves, rnd, x, y, z, h, r, lean, int(h * 1.3))
    rf = L.periodic_fn(W, [(2, 0.35), (5, 0.25), (11, 0.12), (23, 0.05)], 3)
    ground = Buf()
    L.ground_slab(ground, W, lambda x, y: 0.4 + rf(x) + (y - 20) * 0.02, 6, 50, z_base=-3, dx=0.15, rows=8,
                  x0=-0.3, x1=W + 0.3)
    # distant forest line on the ground
    for i in range(260):
        x = rnd.uniform(0, W)
        y = rnd.uniform(20, 46)
        s = rnd.uniform(0.25, 0.6)
        L.clump(leaves, rnd, Vector((x, y, 0.5 + rf(x) + (y - 20) * 0.02 + s * 0.4)), s, s * 0.8, 30, 0.08)

    m_rock = L.mat_rock("FarRock", dark="#34332f", light="#8a7c68", moss="#3f5426", moss_light="#7f8a3c",
                        moss_amt=1.0, bump=0.9, moss_lo=0.25, moss_hi=0.65, strata=0.45)
    rock.obj("Spires", m_rock)
    ground.obj("FarGround", L.mat_simple("FarGnd", "#323b1f", 0.9))
    wood.obj("FarWood", L.mat_simple("FarWoodM", "#2a2418"))
    leaves.obj("FarLeaves", L.mat_leaf("FarLeaf", "#24361a", "#4f6326", "#c0a040", 0.35))

    # waterfall: ribbon from a notch in the hero spire's crown, broadening into spray
    wf = Buf()
    x0, y0 = 22.0 + 1.2, 10 - 1.3
    n = 50
    for i in range(n + 1):
        t = i / n
        z = 7.2 - t * 8.2
        w = 0.05 + 0.18 * t ** 1.3
        xo = x0 + 0.18 * t ** 1.5 + 0.02 * math.sin(t * 11)
        wf.add((xo - w, y0 - t * 0.5, z))
        wf.add((xo + w, y0 - t * 0.5, z))
    for i in range(n):
        wf.face((2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2))
    wf.obj("Waterfall", mat_waterfall(), smooth=False)
    mist = Buf()
    L.blob(mist, rnd, Vector((x0 + 0.2, y0 - 1.0, 0.2)), 1.5, squash=0.6, sub=3, rough=0.25)
    ob = mist.obj("FallMist", L.mat_volume("FallMistV", 0.22, "#eee4d2", 0.3))
    ob["no_wrap"] = True

    vm = L.mat_volume("FarHaze", 0.05, "#ffd690", 0.55, falloff=(0.0, 1.2, 2.5), noise_amt=0.45,
                      noise_scale=0.3, W=W, zdecay=4.0, ydepth=(4, 44, 0.35))
    L.volume_box((W / 2, 26, 5.4), (W + 2, 56, 10.8), vm)
    L.cloud_gobo(-2, W + 2, 0, 90, 24, cell=0.5, thresh=-0.33, scale=0.16, seed=4, stretch=(1.0, 0.3))
    L.wrap_scene(W)
    return render(f"{SCR}/far.png")


def mat_waterfall():
    m = bpy.data.materials.new("Waterfall")
    nb = L.NB(m)
    sp = L._scaled_pos(nb, 14, 14, 0.6)
    n = L._noise(nb, sp, 3, 6, 0.6)
    c = nb.ramp(n.outputs["Fac"], [(0.4, (0, 0, 0, 1)), (0.7, (0.85, 0.85, 0.85, 1))])
    em = nb.emission(hexcol("#f6e6c8"), 0.55)
    tr = nb.n("ShaderNodeBsdfTransparent")
    mx = nb.n("ShaderNodeMixShader")
    nb.l(c, mx.inputs[0])
    nb.l(tr.outputs[0], mx.inputs[1])
    nb.l(em, mx.inputs[2])
    nb.finish(mx.outputs[0])
    return m


# ============================================================================ MID
def wrapd(x, c, W):
    return ((x - c + W / 2) % W) - W / 2


def build_mid():
    import amber_mid as M
    W = 64.0
    pct, spp = cfg(32)
    L.new_scene(6400, 1080, spp, True, pct)
    L.strip_camera(W, tilt_deg=3.0)
    s = bpy.context.scene
    s.view_settings.exposure = 0.8
    s.view_settings.look = "AgX - Punchy"
    L.set_world(None, 0.55, top=hexcol("#3a6c86"), bottom=hexcol("#3a4a30"))
    L.sun(SUN_MID, 10.0, hexcol("#ffc878"), 1.0)
    # warm front fill (no haze contribution): reveals moss, bark and leaf detail in the lit band
    ff = L.sun(Vector((-0.35, 0.75, -0.55)), 1.5, hexcol("#ffd890"), 3.0, name="FrontFill")
    ff.visible_volume_scatter = False
    rnd = random.Random(23)
    rf = L.periodic_fn(W, [(1, 0.25), (3, 0.3), (7, 0.15), (13, 0.07), (29, 0.03)], 5)

    def ground(x, y):
        k = math.exp(-(wrapd(x, 26.0, W) / 4.5) ** 2) * 0.55 + math.exp(-(wrapd(x, 47.0, W) / 5.0) ** 2) * 0.3
        return 1.75 + rf(x) + k - max(0.0, y - 10) * 0.25

    wood, leaves, vines, stone, gnd, grass, bleaf = Buf(), Buf(), Buf(), Buf(), Buf(), Buf(), Buf()
    L.ground_slab(gnd, W, ground, -2.0, 18, z_base=-2, dx=0.1, rows=16, x0=-0.2, x1=W + 0.2)

    # --- the colossal tree (40 %)
    M.colossal_tree(wood, leaves, vines, rnd, 25.6, 6.0, min(ground(25.6 + d * 0.5, 6.0 + e) for d in range(-7, 8) for e in (-2, 0, 2)) - 0.05,
                 ground=ground)
    for i in range(14):   # undergrowth hugging the giant's root flare
        x = 25.6 + rnd.uniform(-4.5, 4.5)
        y = rnd.uniform(1.5, 4.0)
        L.fern(bleaf, rnd, Vector((x, y, ground(x, y) - 0.05)), rnd.uniform(0.5, 0.9))
        if i % 2:
            s_ = rnd.uniform(0.3, 0.6)
            L.clump(leaves, rnd, Vector((x, y + 0.5, ground(x, y) + s_ * 0.3)), s_ * 1.4, s_ * 0.7,
                    int((s_ / 0.11) ** 2 * 14), 0.11)
    # --- ruins (74 %)
    M.arch_ruin(stone, wood, leaves, vines, rnd, 47.2, 4.5, ground(47.2, 4.5))

    # --- the forest: hand-placed mature trees (x, y, height, lean, crown width, leaf size)
    trees = [
        (2.4, 8, 8.6, 0.04, 0.75), (8.0, 6.0, 6.2, 0.1, 0.75),
        (41.8, 8, 5.6, -0.12, 0.75),
        (57.4, 9, 9.6, -0.05, 0.72), (61.6, 14, 6.4, 0.06, 0.7),
    ]
    for x, y, h, lean, cw in trees:
        far = y > 20
        L.broadleaf(wood, leaves, rnd, Vector((x, y, ground(x, y))), h, lean=lean, crown_w=cw,
                    leaf_size=0.13 if not far else 0.16, leaf_n=9 if not far else 6, ring=12 if not far else 8,
                    bark=0.14, clump_r=(0.1, 0.16))
    # undergrowth bushes, irregular
    for i in range(90):
        x = rnd.uniform(0, W)
        if abs(wrapd(x, 47.2, W)) < 2.2:
            continue
        y = rnd.uniform(1, 14)
        s = rnd.uniform(0.3, 0.9) * (1.3 if rnd.random() < 0.2 else 1)
        L.clump(leaves, rnd, Vector((x, y, ground(x, y) + s * 0.35)), s * 1.3, s * 0.7, int((s / 0.11) ** 2 * 14), 0.11)
    # boulders
    for i in range(26):
        x = rnd.uniform(0, W)
        y = rnd.uniform(0, 12)
        r = rnd.uniform(0.2, 0.6)
        L.blob(stone, rnd, Vector((x, y, ground(x, y) + r * 0.1)), r, squash=0.6, sub=3, rough=0.35)
    # meadows of tall grass: density varies along the strip
    def gdens(x):
        m = 0.35
        for c, w, a in ((15.5, 2.6, 1.0), (40.0, 3.2, 1.0), (47.2, 3.0, 0.6), (20.0, 3, 0.5), (33, 3, 0.5), (1.0, 3, 0.5)):
            m += a * math.exp(-(wrapd(x, c, W) / w) ** 2)
        return m
    xs = 0.0
    while xs < W:
        xs += rnd.expovariate(140 * gdens(xs))
        y = rnd.uniform(-0.5, 7)
        hh = rnd.uniform(0.25, 0.75) * (0.6 + 0.6 * gdens(xs))
        L.grass_blade(grass, rnd, Vector((xs, y, ground(xs, y) - 0.05)), hh, lean=rnd.gauss(-0.15, 0.3))
    # wildflowers catching the light in the meadows
    pet, cen, stm = Buf(), Buf(), Buf()
    for i in range(420):
        x = rnd.uniform(0, W)
        if rnd.random() > gdens(x) / 1.4:
            continue
        y = rnd.uniform(-0.5, 5)
        L.flower(pet, cen, stm, rnd, Vector((x, y, ground(x, y) - 0.05)), rnd.uniform(0.25, 0.6), rnd.uniform(0.06, 0.1))
    pet.obj("MidPetals", L.mat_simple("MidPetalM", "#f4efe0", 0.5, trans="#fff0c0", trans_amt=0.45, color2="#f6dca0"))
    cen.obj("MidFlowerC", L.mat_simple("MidFlowerCM", "#e0a820", 0.6))
    stm.obj("MidStems", L.mat_simple("MidStemM", "#3f5a28", 0.7))
    # mid-strip ferns / broad leaves near the trees
    for i in range(60):
        x = rnd.uniform(0, W)
        y = rnd.uniform(0, 8)
        L.fern(bleaf, rnd, Vector((x, y, ground(x, y))), rnd.uniform(0.35, 0.7))

    m_bark = L.mat_bark("MidBark", dark="#2b241c", light="#6e604e", moss="#3f5a22", moss_light="#879a3e",
                        moss_lo=0.0, moss_hi=0.55, bump=0.8, streak=(3.0, 3.0, 0.35))
    m_leaf = L.mat_leaf("MidLeaf", dark="#173424", light="#33663a", trans="#b8c454", trans_amt=0.4,
                        edge_gold="#5f7a34")
    wood.obj("MidWood", m_bark)
    leaves.obj("MidLeaves", m_leaf)
    vines.obj("MidVines", L.mat_simple("MidVine", "#3a3a22", 0.8))
    stone.obj("MidStone", L.mat_stone("MidStoneM", dark="#4d4a42", light="#a59a84", moss="#435f24",
                                      moss_light="#8fa040"))
    gnd.obj("MidGround", L.mat_rock("MidGnd", dark="#0f170c", light="#1f2c16", moss="#24381c", moss_amt=0.6,
                                     bump=0.3, scale=2.0))
    grass.obj("MidGrass", L.mat_simple("MidGrassM", "#3f5a28", 0.7, trans="#c0b850", trans_amt=0.4,
                                       color2="#6f7a36"))
    bleaf.obj("MidFern", L.mat_leaf("MidFernM", dark="#24391a", light="#4d6a2a", trans="#c0b040", trans_amt=0.4))

    vm = L.mat_volume("MidHaze", 0.05, "#ffd488", 0.7, falloff=(2.0, 0.7, 2.5), noise_amt=0.5,
                      noise_scale=0.25, W=W, zdecay=6.0)
    L.volume_box((W / 2, 9, 6.0), (W + 2, 26, 14), vm)
    rim = L.sun(Vector((-0.6, -0.75, -0.25)), 6.0, hexcol("#ffc580"), 2.0, name="RimMid")
    rim.visible_volume_scatter = False
    holes = [L.beam_hole((47.2, 4.5, 4.5), -SUN_MID, 18, 1.6), L.beam_hole((44.0, 3.0, 2.5), -SUN_MID, 18, 1.0),
             L.beam_hole((24.0, 4.0, 3.0), -SUN_MID, 18, 2.5), L.beam_hole((15.0, 3.0, 2.5), -SUN_MID, 18, 1.4)]
    L.cloud_gobo(-8, W + 8, -10, 60, 18, cell=0.3, thresh=-0.22, scale=0.3, seed=9, stretch=(1.0, 0.6),
                 holes=holes)
    L.wrap_scene(W)
    return render(f"{SCR}/mid.png")


# ============================================================================ NEAR
RIM_DIR = Vector((-0.55, -0.80, -0.20))   # low back-light that slips under the canopy gobo


def build_near():
    import amber_near as N
    W = 102.4
    pct, spp = cfg(40)
    L.new_scene(10240, 1080, spp, True, pct)
    L.strip_camera(W, tilt_deg=0.0)
    L.set_world(None, 0.14, top=hexcol("#30627a"), bottom=hexcol("#1a2a22"))
    L.sun(SUN_MID, 3.5, SUN_COL, 1.0, name="Dapple")
    L.sun(RIM_DIR, 10.0, hexcol("#ffc27a"), 2.0, name="Rim")
    rnd = random.Random(37)
    gf = L.periodic_fn(W, [(3, 0.25), (7, 0.2), (13, 0.12), (31, 0.06), (61, 0.03)], 8)

    def gz(x):
        return 1.15 + gf(x)

    wood, ivy, leaves, vines, plants, grass, caps, stems, rocks, gnd = (Buf() for _ in range(10))
    L.ground_slab(gnd, W, lambda x, y: gz(x) + max(0, y - 1.5) * 0.1, -4, 6, z_base=-2, dx=0.06, rows=6,
                  x0=-0.2, x1=W + 0.2)
    # framing trunks, ~one per screen, each with its own character:
    # (x, y, radius, lean, curve, bend, branches[(z, dir, len)], ivy)
    trunks = [
        (4.0, 1.6, 1.55, 0.03, 0.05, 0.2, [(8.0, 1, 3.6)], 1.3),          # massive ivy-clad oak
        (20.5, 2.4, 0.85, -0.10, -0.06, 0.0, None, 0.6),                  # leaning, curving left
        (24.6, 4.2, 0.42, 0.04, 0.02, 0.0, None, 0.3),                    # slim companion behind
        (41.5, 1.2, 2.0, 0.0, 0.03, 0.15, [(8.6, -1, 3.4), (7.6, 1, 3.0)], 1.0),  # gnarled giant
        (60.8, 2.0, 1.05, 0.07, 0.05, -0.25, [(8.8, 1, 2.6)], 0.9),
        (78.2, 1.5, 1.45, -0.03, -0.04, 0.0, [(8.4, -1, 3.2)], 1.2),
        (93.6, 2.6, 0.7, 0.16, 0.04, 0.0, None, 0.7),                     # strongly leaning
    ]
    for (x, y, r, lean, curve, bend, br, ivy_amt) in trunks:
        N.big_trunk(wood, ivy, rnd, x, y, r, lean=lean, curve=curve, bend=bend, ground=gz(x), branch=br,
                    leaves=leaves, ivy_amt=ivy_amt)
        N.roots_from(wood, rnd, x, y, r, gz, n=6 if r > 0.9 else 3)
    # overhanging canopy masses entering from the top (x0, x1, zlow, vines)
    for (x0, x1, zl, nv, cl) in ((-1.5, 8.5, 8.4, 9, 7), (36.5, 46.0, 8.6, 10, 8), (74.5, 81.5, 8.9, 7, 5)):
        N.canopy_mass(leaves, wood, vines, rnd, x0, x1, zl, y=rnd.uniform(0.5, 2.5), n_clumps=cl, vine_n=nv,
                      vine_len=(0.8, 3.4))
    # sparse leafy lianas dropping in from the unseen canopy above (keeps the top edge organic)
    for vx in (13.0, 15.2, 29.5, 31.0, 52.0, 55.5, 67.0, 69.4, 86.0, 88.3, 99.0):
        for k in range(rnd.randint(1, 3)):
            L.hanging_vine(vines, rnd, Vector((vx + rnd.uniform(-0.6, 0.6), 1.0, 11.4)), rnd.uniform(1.0, 2.8),
                           width=0.018, leaves=leaves, leaf_size=0.14, leafy=0.8, sway=0.15)
    # ground cover
    N.ground_cover(plants, grass, caps, stems, rnd, 0, W, gz, y_range=(-2.5, 1.5), density=1.8,
                   tall_fern_x=(1.0, 12.5, 23.0, 36.0, 52.5, 57.0, 69.0, 79.5, 90.0, 99.0),
                   mush_x=(6.2, 22.0, 43.9, 62.4, 80.1))
    for i in range(34):
        x = rnd.uniform(0, W)
        r = rnd.uniform(0.25, 0.8)
        L.blob(rocks, rnd, Vector((x, rnd.uniform(-1.5, 2.0), gz(x) + r * 0.05)), r, squash=0.55, sub=3, rough=0.35)

    # clusters of white wildflowers glowing in the backlight
    pet, cen, stm = Buf(), Buf(), Buf()
    for cx in (9.5, 16.0, 33.5, 50.5, 55.0, 70.0, 87.5, 100.0):
        for k in range(rnd.randint(3, 6)):
            x = cx + rnd.uniform(-1.0, 1.0)
            L.flower(pet, cen, stm, rnd, Vector((x, rnd.uniform(-1.5, 0.5), gz(x) - 0.05)), rnd.uniform(0.5, 1.1),
                     rnd.uniform(0.14, 0.24))
    pet.obj("NearPetals", L.mat_simple("NearPetalM", "#cfc8b4", 0.5, trans="#ffe6b0", trans_amt=0.5))
    cen.obj("NearFlowerC", L.mat_simple("NearFlowerCM", "#a07418", 0.6))
    stm.obj("NearStems", L.mat_simple("NearStemM2", "#1a2a12", 0.7))
    m_bark = L.mat_bark("NearBark", dark="#1e1a15", light="#4f4436", moss="#26381a", moss_light="#5d6e2c",
                        moss_lo=-0.2, moss_hi=0.5, bump=1.0, streak=(2.5, 2.5, 0.3))
    m_leaf = L.mat_leaf("NearLeaf", dark="#0b1a10", light="#1d3a1e", trans="#7a8a30", trans_amt=0.4,
                        edge_gold="#3c5222", hue_var=0.04)
    wood.obj("NearWood", m_bark)
    ivy.obj("NearIvy", L.mat_leaf("NearIvyM", dark="#15230f", light="#34481c", trans="#a08a30", trans_amt=0.45))
    leaves.obj("NearLeaves", m_leaf)
    vines.obj("NearVines", L.mat_simple("NearVine", "#1d1a12", 0.8))
    plants.obj("NearPlants", L.mat_leaf("NearPlantM", dark="#0a160c", light="#1c3016", trans="#5e6e26", trans_amt=0.35))
    grass.obj("NearGrass", L.mat_simple("NearGrassM", "#16220e", 0.7, trans="#6a6a28", trans_amt=0.35, color2="#26341a"))
    caps.obj("NearCaps", L.mat_simple("NearCapM", "#5a3a22", 0.5, trans="#e0a060", trans_amt=0.4, color2="#7a4a26"))
    stems.obj("NearStems", L.mat_simple("NearStemM", "#5c5446", 0.6))
    rocks.obj("NearRocks", L.mat_rock("NearRockM", dark="#1c1b18", light="#433e35", moss="#22361a", moss_light="#4f602a",
                                      moss_lo=0.0, moss_hi=0.5))
    gnd.obj("NearGround", L.mat_simple("NearGnd", "#10120c", 0.95))
    vm = L.mat_volume("NearHaze", 0.0035, "#eedcc0", 0.6, falloff=(1.0, 0.6, 3.0), noise_amt=0.6, noise_scale=0.3, W=W)
    L.volume_box((W / 2, 1.0, 5.4), (W + 2, 10, 12), vm)
    L.cloud_gobo(-8, W + 8, -10, 14, 16, cell=0.25, thresh=0.05, scale=0.5, seed=21, stretch=(1.0, 0.7))
    L.wrap_scene(W)
    return render(f"{SCR}/near.png")


# ============================================================================ FRONT
def build_front():
    import amber_near as N
    W = 25.6
    pct, spp = cfg(32)
    L.new_scene(2560, 420, spp, True, pct)
    L.strip_camera(W, tilt_deg=0.0, zc=2.1)
    L.set_world(None, 0.05, top=hexcol("#3e5a66"), bottom=hexcol("#20201a"))
    L.sun(RIM_DIR, 3.0, hexcol("#ffc27a"), 2.0, name="Rim")
    rnd = random.Random(51)
    gf = L.periodic_fn(W, [(2, 0.12), (5, 0.1), (11, 0.06), (23, 0.03)], 12)

    def gz(x):
        return 0.55 + gf(x)

    plants, grass, caps, stems, gnd, rocks = (Buf() for _ in range(6))
    L.ground_slab(gnd, W, lambda x, y: gz(x), -3, 3, z_base=-1, dx=0.05, rows=3, x0=-0.2, x1=W + 0.2)
    N.ground_cover(plants, grass, caps, stems, rnd, 0, W, gz, y_range=(-1.5, 1.0), density=1.6, scale=1.0,
                   tall_fern_x=(2.2, 9.8, 17.4, 22.6), mush_x=(6.1, 14.3, 20.2))
    for i in range(10):
        x = rnd.uniform(0, W)
        r = rnd.uniform(0.2, 0.5)
        L.blob(rocks, rnd, Vector((x, rnd.uniform(-1, 1), gz(x))), r, squash=0.5, sub=3, rough=0.35)
    dark = L.mat_leaf("FrontLeaf", dark="#070906", light="#121a0c", trans="#6a5420", trans_amt=0.35, hue_var=0.02)
    plants.obj("FrontPlants", dark)
    grass.obj("FrontGrass", L.mat_simple("FrontGrassM", "#0b0f07", 0.7, trans="#5a4a1c", trans_amt=0.3))
    caps.obj("FrontCaps", L.mat_simple("FrontCapM", "#1e120b", 0.5, trans="#a06a3a", trans_amt=0.3))
    stems.obj("FrontStems", L.mat_simple("FrontStemM", "#1a1712", 0.6))
    gnd.obj("FrontGround", L.mat_simple("FrontGnd", "#050504", 0.95))
    rocks.obj("FrontRocks", L.mat_simple("FrontRockM", "#0c0c0a", 0.9))
    L.wrap_scene(W)
    return render(f"{SCR}/front.png")


# ============================================================================ export / composite
GRADE = {  # (top factor, band start, band end, bottom factor): painterly vertical value falloff
    "sky": (0.62, 0.30, 0.72, 0.8),
    "far": (0.7, 0.28, 0.75, 0.75),
    "mid": (0.62, 0.30, 0.70, 0.5),
}


def grade(im, key):
    """Darken RGB toward the top and bottom edges (glow concentrated in the central band)."""
    if key not in GRADE:
        return im
    import numpy as np
    from PIL import Image
    top, b0, b1, bot = GRADE[key]
    a = np.asarray(im).astype(np.float32)
    h = a.shape[0]
    y = (np.arange(h) + 0.5) / h
    f = np.ones(h, np.float32)
    up = y < b0
    t = y[up] / b0
    f[up] = top + (1 - top) * (t * t * (3 - 2 * t))
    dn = y > b1
    t = (1 - y[dn]) / (1 - b1)
    f[dn] = bot + (1 - bot) * (t * t * (3 - 2 * t))
    a[..., :3] *= f[:, None, None]
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), im.mode)


def export(png, dst, size, opaque=False, key=None):
    from PIL import Image
    im = Image.open(png)
    im = im.convert("RGB" if opaque else "RGBA")
    im = grade(im, key)
    if im.size != size:
        im = im.resize(size, Image.LANCZOS)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    im.save(dst, "WEBP", quality=88, method=6)
    old = os.path.splitext(dst)[0] + ".png"
    if os.path.exists(old):
        os.remove(old)
    print("[amber] wrote", dst, im.size)


LAYERS = {
    "sky": ("bg/amber_sky.webp", (1920, 1080), True),
    "far": ("bg/amber_far.webp", (3840, 1080), False),
    "mid": ("bg/amber_mid.webp", (6400, 1080), False),
    "near": ("bg/amber_near.webp", (10240, 1080), False),
    "front": ("fg/amber_front.webp", (2560, 420), False),
}


def composite(tag="", xs=(0, 2200, 4600, 7800, 11000, 15000), scratch=False):
    """Mimic the game: 1280x720 view, layers scaled 2/3, parallax offsets."""
    from PIL import Image
    A = os.path.join(ROOT, "game", "assets")
    VW, VH = 1280, 720
    def ld(k):
        p = f"{SCR}/{k}.png" if scratch else os.path.join(A, LAYERS[k][0])
        if not os.path.exists(p):
            return None
        im = Image.open(p).convert("RGBA")
        return grade(im, k) if scratch else im
    sky, far, mid, near, front = (ld(k) for k in ("sky", "far", "mid", "near", "front"))
    os.makedirs(REVIEW, exist_ok=True)
    shots = []
    for camX in xs:
        im = Image.new("RGBA", (VW, VH), (0, 0, 0, 255))
        if sky:
            k = max(VW * 1.15 / sky.width, VH / sky.height)
            s2 = sky.resize((int(sky.width * k), int(sky.height * k)), Image.LANCZOS)
            sx = -min(s2.width - VW, camX * 0.02)
            im.paste(s2, (int(sx), (VH - s2.height) // 2))
        for lay, par in ((far, 0.12), (mid, 0.3), (near, 0.55)):
            if lay is None:
                continue
            kk = VH / lay.height
            l2 = lay.resize((int(lay.width * kk), VH), Image.LANCZOS)
            tw = l2.width
            x = -((camX * par) % tw)
            while x < VW:
                tmp = Image.new("RGBA", (VW, VH), (0, 0, 0, 0))
                tmp.paste(l2, (int(x), 0))
                im.alpha_composite(tmp)
                x += tw
        if front:
            h = 280
            kk = h / front.height
            f2 = front.resize((int(front.width * kk), h), Image.LANCZOS)
            x = -((camX * 1.3) % f2.width)
            while x < VW:
                tmp = Image.new("RGBA", (VW, VH), (0, 0, 0, 0))
                tmp.paste(f2, (int(x), VH - h + 6))
                im.alpha_composite(tmp)
                x += f2.width
        p = f"{REVIEW}/amber{tag}_{camX:05d}.jpg"
        im.convert("RGB").save(p, quality=90)
        shots.append(p)
    # contact sheet
    th = [Image.open(p).resize((640, 360)) for p in shots]
    sheet = Image.new("RGB", (1280, 360 * ((len(th) + 1) // 2)))
    for i, t in enumerate(th):
        sheet.paste(t, ((i % 2) * 640, (i // 2) * 360))
    sheet.save(f"{REVIEW}/amber{tag}_sheet.jpg", quality=88)
    # wrap-seam check: right edge of each strip followed by its left edge
    rows = []
    for lay in (far, mid, near, front):
        if lay is None:
            continue
        w, h = lay.size
        k = 540 / h
        pair = Image.new("RGBA", (1280, 540), (40, 50, 60, 255))
        a = lay.crop((w - int(640 / k), 0, w, h)).resize((640, 540))
        b = lay.crop((0, 0, int(640 / k), h)).resize((640, 540))
        pair.alpha_composite(a, (0, 0))
        pair.alpha_composite(b, (640, 0))
        rows.append(pair)
    if rows:
        seam = Image.new("RGB", (1280, 540 * len(rows)))
        for i, r in enumerate(rows):
            seam.paste(r.convert("RGB"), (0, 540 * i))
        seam.save(f"{REVIEW}/amber{tag}_seams.jpg", quality=85)
    print("[amber] composites:", shots)


BUILDERS = {"sky": build_sky, "far": build_far, "mid": build_mid, "near": build_near, "front": build_front}


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if "--comp" in sys.argv:
        composite("_wip" if "--scratch" in sys.argv else "", scratch="--scratch" in sys.argv)
        return
    todo = args or ["sky", "far", "mid", "near", "front"]
    times = {}
    for k in todo:
        times[k] = BUILDERS[k]()
        dst = os.path.join(ROOT, "game", "assets", LAYERS[k][0])
        export(f"{SCR}/{k}.png", dst, LAYERS[k][1], LAYERS[k][2], key=k)
    print("[amber] render times:", {k: round(v) for k, v in times.items()})
    composite()


if __name__ == "__main__":
    main()
