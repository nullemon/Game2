"""Review composites for Rosefall: stack sky + far + mid + near (+ front) with
parallax at several camera offsets, plus a seam check and a long overview."""
import os
import sys
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
SCR = "/tmp/claude-0/rose"
REVIEW = "/tmp/claude-0/review"
PAR = {"far": 0.12, "mid": 0.30, "near": 0.55, "front": 1.3}
SIZES = {"sky": (1920, 1080), "far": (3840, 1080), "mid": (6400, 1080), "near": (10240, 1080),
         "front": (2560, 420)}


def load(layer, preview, H):
    cands = []
    if preview:
        cands.append(os.path.join(SCR, f"rose_{layer}_prev.png"))
        cands.append(os.path.join(SCR, f"rose_{layer}.png"))
    d = os.path.join(ROOT, "game", "assets", "fg" if layer == "front" else "bg")
    cands.append(os.path.join(d, f"rose_{layer}.webp"))
    cands.append(os.path.join(SCR, f"rose_{layer}.png"))
    for c in cands:
        if os.path.exists(c):
            im = Image.open(c).convert("RGBA")
            w, h = SIZES[layer]
            sc = H / 1080.0
            tw, th = int(round(w * sc)), int(round(h * sc))
            if im.size != (tw, th):
                im = im.resize((tw, th), Image.LANCZOS)
            return im
    return None


def frame(layers, X, H, VW):
    """Compose one screen at world camera offset X (in 1080-px units)."""
    sc = H / 1080.0
    out = Image.new("RGBA", (VW, H), (0, 0, 0, 255))
    sky = layers.get("sky")
    if sky is not None:
        s = sky.resize((int(round(sky.width * H / sky.height)), H), Image.LANCZOS)
        out.alpha_composite(s.crop(((s.width - VW) // 2, 0, (s.width - VW) // 2 + VW, H)) if s.width >= VW else s.resize((VW, H)))
    for name in ("far", "mid", "near", "front"):
        im = layers.get(name)
        if im is None:
            continue
        off = int(round(X * PAR[name] * sc)) % im.width
        tiled = Image.new("RGBA", (im.width * 2, im.height))
        tiled.paste(im, (0, 0))
        tiled.paste(im, (im.width, 0))
        if VW > im.width:
            continue
        crop = tiled.crop((off, 0, off + VW, im.height))
        out.alpha_composite(crop, (0, H - im.height))
    return out.convert("RGB")


def composites(preview=False, H=1080, VW=None):
    VW = VW or int(round(H * 16 / 9))
    os.makedirs(REVIEW, exist_ok=True)
    layers = {k: load(k, preview, H) for k in ("sky", "far", "mid", "near", "front")}
    # camera X offsets chosen to show the landmark moments of the mid/far/near strips
    Xs = [0, 4200, 7000, 10500, 14000, 17500]
    for i, X in enumerate(Xs):
        frame(layers, X, H, VW).save(os.path.join(REVIEW, f"rose_{i}.jpg"), quality=90)
    # contact sheet
    th = H // 3
    tw = VW // 3
    sheet = Image.new("RGB", (tw * 2, th * 3))
    for i, X in enumerate(Xs):
        im = Image.open(os.path.join(REVIEW, f"rose_{i}.jpg")).resize((tw, th), Image.LANCZOS)
        sheet.paste(im, ((i % 2) * tw, (i // 2) * th))
    sheet.save(os.path.join(REVIEW, "rose_sheet.jpg"), quality=88)
    # seam check: mid & near wrap
    for name in ("far", "mid", "near"):
        im = layers.get(name)
        if im is None:
            continue
        w = im.width
        seam = Image.new("RGBA", (min(w, 1600), im.height), (90, 80, 120, 255))
        half = seam.width // 2
        seam.alpha_composite(im.crop((w - half, 0, w, im.height)), (0, 0))
        seam.alpha_composite(im.crop((0, 0, half, im.height)), (half, 0))
        seam.convert("RGB").save(os.path.join(REVIEW, f"rose_seam_{name}.jpg"), quality=85)
    print("composites ->", REVIEW)


if __name__ == "__main__":
    composites(preview="--preview" in sys.argv, H=int(sys.argv[sys.argv.index("--h") + 1]) if "--h" in sys.argv else 1080)
