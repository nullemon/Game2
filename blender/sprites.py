"""Mosswing gameplay sprites, modelled + rendered in Cycles.

usage: python blender/sprites.py [names...] [--preview] [--sheet] [--out DIR]
  names: hero, hero_dead, thornwheel, boulder, crate, log, stone, flytrap, gate, lantern,
         orbs, grass, trees, fern, mushroom, vine, rock   (default: all, then contact sheet)
"""
import os
import sys
import subprocess
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sprites_lib as L  # noqa: E402

args = [a for a in sys.argv[1:]]
if "--preview" in args:
    L.Q["samples"] = 0.35
OUT = L.SPR_DIR
if "--out" in args:
    OUT = args[args.index("--out") + 1]
    args.remove(OUT)
TEX = L.TEX_DIR if OUT == L.SPR_DIR else OUT
names = [a for a in args if not a.startswith("--")]
frames = None
for a in list(names):
    if a.startswith("hero:"):
        frames = [int(x) for x in a[5:].split(",")]
        names[names.index(a)] = "hero"


def P(n):
    return os.path.join(OUT, n)


def job_hero():
    import sprites_hero as H
    for f in (frames if frames is not None else range(8)):
        H.build_hero(f, P(f"hero_{f}.png"))


def job_hero_dead():
    import sprites_hero as H
    H.build_dead(P("hero_dead.png"))


JOBS = {"hero": job_hero, "hero_dead": job_hero_dead}
try:
    import sprites_props as SP
    JOBS.update(SP.jobs(P, lambda n: os.path.join(TEX, n)))
except ImportError as e:
    print("props not available:", e)

if __name__ == "__main__":
    todo = names or list(JOBS)
    for n in todo:
        t = time.time()
        print("==", n, flush=True)
        JOBS[n]()
        print(f"   {n}: {time.time() - t:.0f}s", flush=True)
    if "--sheet" in args or not names:
        subprocess.run(["python3", os.path.join(os.path.dirname(os.path.abspath(__file__)), "sprites_sheet.py"), OUT, TEX])
