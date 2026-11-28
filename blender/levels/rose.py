"""Rosefall (level 3) background builder.

Usage (from repo root):
    /tmp/claude-0/bvenv/bin/python blender/levels/rose.py              # all layers, final quality
    /tmp/claude-0/bvenv/bin/python blender/levels/rose.py far mid      # selected layers
    ... rose.py mid --preview                # 50% res, low samples, no export
    ... rose.py mid --pct 25 --samples 8 --x0 2000 --x1 4600   # region preview (px of the strip)
    ... rose.py composite                    # rebuild review composites only

Layers: sky far mid near front.  Finals go to game/assets/bg/rose_<layer>.webp and
game/assets/fg/rose_front.webp; review composites to /tmp/claude-0/review/rose_*.jpg.
"""
import argparse
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import bpy  # noqa: E402
import rose_lib as L  # noqa: E402

ROOT = L.ROOT
BG = os.path.join(ROOT, "game", "assets", "bg")
FG = os.path.join(ROOT, "game", "assets", "fg")
SCR = L.SCRATCH
REVIEW = "/tmp/claude-0/review"

SIZES = {"sky": (1920, 1080), "far": (3840, 1080), "mid": (6400, 1080), "near": (10240, 1080),
         "front": (2560, 420)}
FINAL_SAMPLES = {"sky": 48, "far": 40, "mid": 48, "near": 40, "front": 32}


def export_webp(png, layer):
    from PIL import Image
    im = Image.open(png)
    dst = os.path.join(FG if layer == "front" else BG, f"rose_{layer}.webp")
    if layer == "sky":
        im = im.convert("RGB")
    else:
        im = im.convert("RGBA")
    im.save(dst, "WEBP", quality=88, method=6)
    old = dst[:-5] + ".png"
    if os.path.exists(old):
        os.remove(old)
    print("exported", os.path.relpath(dst, ROOT), im.size)


def run_layer(layer, a):
    t0 = time.time()
    out = os.path.join(SCR, f"rose_{layer}{'_prev' if a.preview else ''}.png")
    os.makedirs(SCR, exist_ok=True)
    if layer == "sky":
        import rose_sky
        s = rose_sky.build(a.samples or FINAL_SAMPLES["sky"], a.pct)
        s.render.filepath = out
        bpy.ops.render.render(write_still=True)
        if a.pct < 100 and not a.preview:
            pass
    else:
        mod = __import__(f"rose_{layer}")
        s = mod.build(a.samples or FINAL_SAMPLES[layer], a.pct)
        print(f"[{layer}] scene built in {time.time() - t0:.0f}s", flush=True)
        w = SIZES[layer][0]
        rng = (a.x0, a.x1) if a.x0 is not None else None
        L.render_strip(out, w, None, a.samples or FINAL_SAMPLES[layer], pct=a.pct, x_range=rng,
                       tilt=getattr(mod, "TILT", 0.0), height_px=SIZES[layer][1],
                       chunk=getattr(mod, "CHUNK", 2560))
    print(f"[{layer}] rendered in {time.time() - t0:.0f}s -> {out}")
    if not a.preview and a.pct == 100 and a.x0 is None:
        if layer == "sky":
            from PIL import Image
            Image.open(out).convert("RGB").save(out)
        export_webp(out, layer)
    return time.time() - t0


def main():
    argv = sys.argv[1:]
    p = argparse.ArgumentParser()
    p.add_argument("layers", nargs="*", default=[])
    p.add_argument("--preview", action="store_true")
    p.add_argument("--pct", type=int, default=None)
    p.add_argument("--samples", type=int, default=None)
    p.add_argument("--x0", type=int, default=None)
    p.add_argument("--x1", type=int, default=None)
    a = p.parse_args(argv)
    if a.pct is None:
        a.pct = 50 if a.preview else 100
    if a.preview and a.samples is None:
        a.samples = 12
    layers = a.layers or ["sky", "far", "mid", "near", "front", "composite"]
    times = {}
    for layer in layers:
        if layer == "composite":
            import rose_comp
            rose_comp.composites(preview=a.preview)
            continue
        times[layer] = run_layer(layer, a)
    for k, v in times.items():
        print(f"  {k}: {v:.0f}s")


if __name__ == "__main__":
    main()
