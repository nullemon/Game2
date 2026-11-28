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
SUN_COL = hexcol("#ffcf8e")


def cfg(samples):
    return (50, max(8, samples // 3)) if PREVIEW else (100, samples)


def render(path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    s = bpy.context.scene
    s.render.filepath = path
    t = time.time()
    bpy.ops.render.render(write_still=True)
    dt = time.time() - t
    print(f"[amber] rendered {path} in {dt:.0f}s", flush=True)
    return dt


# ============================================================================ FAR
# to-sun direction: high right and behind -> rim light on right-facing edges,
# forward-scattered shafts toward camera
SUN_DIR = Vector((-0.70, -0.42, -0.50))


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
    pct, spp = cfg(48)
    L.new_scene(3840, 1080, spp, True, pct)
    L.strip_camera(W, tilt_deg=0.0)
    L.set_world(None, 0.22, top=hexcol("#56707e"), bottom=hexcol("#5c4c38"))
    L.sun(SUN_DIR, 4.5, SUN_COL, 1.5)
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

    vm = L.mat_volume("FarHaze", 0.06, "#f0d6a8", 0.55, falloff=(0.0, 1.4, 1.5), noise_amt=0.45,
                      noise_scale=0.3, W=W, zdecay=3.6, ydepth=(0, 45, 0.3))
    L.volume_box((W / 2, 26, 5.4), (W + 2, 56, 10.8), vm)
    L.cloud_gobo(-2, W + 2, 0, 90, 24, cell=0.5, thresh=-0.22, scale=0.16, seed=4, stretch=(1.0, 0.3))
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


# ============================================================================ export / composite
def export(png, dst, size, opaque=False):
    from PIL import Image
    im = Image.open(png)
    im = im.convert("RGB" if opaque else "RGBA")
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


def composite(tag="", xs=(0, 2200, 4600, 7800, 11000, 15000)):
    """Mimic the game: 1280x720 view, layers scaled 2/3, parallax offsets."""
    from PIL import Image
    A = os.path.join(ROOT, "game", "assets")
    VW, VH = 1280, 720
    def ld(k):
        p = os.path.join(A, LAYERS[k][0])
        return Image.open(p).convert("RGBA") if os.path.exists(p) else None
    sky, far, mid, near, front = (ld(k) for k in ("sky", "far", "mid", "near", "front"))
    os.makedirs(REVIEW, exist_ok=True)
    shots = []
    for camX in xs:
        im = Image.new("RGBA", (VW, VH), (0, 0, 0, 255))
        if sky:
            k = max(VW * 1.15 / sky.width, VH / sky.height)
            s2 = sky.resize((int(sky.width * k), int(sky.height * k)), Image.LANCZOS)
            sx = -min(s2.width - VW, camX * 0.02)
            im.alpha_composite(s2, (int(sx), (VH - s2.height) // 2)) if sx >= 0 else im.paste(s2, (int(sx), (VH - s2.height) // 2))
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
    print("[amber] composites:", shots)


BUILDERS = {"far": build_far}


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if "--comp" in sys.argv:
        composite()
        return
    todo = args or ["sky", "far", "mid", "near", "front"]
    times = {}
    for k in todo:
        times[k] = BUILDERS[k]()
        dst = os.path.join(ROOT, "game", "assets", LAYERS[k][0])
        export(f"{SCR}/{k}.png", dst, LAYERS[k][1], LAYERS[k][2])
    print("[amber] render times:", {k: round(v) for k, v in times.items()})
    composite()


if __name__ == "__main__":
    main()
