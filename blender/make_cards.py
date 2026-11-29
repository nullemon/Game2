"""Level-select card thumbnails: composite each level's sky + far/mid/near panorama
at a nice spot into a small portrait card (assets/ui/card_<key>.webp), so the level
list never has to load full panoramas. Run with system python3 (PIL).

python3 blender/make_cards.py [key ...]
"""
import os
import sys
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BG = os.path.join(ROOT, "game", "assets", "bg")
OUT = os.path.join(ROOT, "game", "assets", "ui")
# where along each panorama (0..1 of the mid strip) the card should look
SPOT = {"amber": 0.40, "mire": 0.34, "rose": 0.46, "deep": 0.40, "storm": 0.45}
PAR = {"far": 0.12, "mid": 0.30, "near": 0.55}
W, H = 660, 760          # card size (2x of the 330x380 drawn size)


def card(key):
    sky = Image.open(os.path.join(BG, f"{key}_sky.webp")).convert("RGBA")
    k = max(W / sky.width, H / sky.height) * 1.0
    sky = sky.resize((round(sky.width * k), round(sky.height * k)), Image.LANCZOS)
    out = sky.crop(((sky.width - W) // 2, (sky.height - H) // 2, (sky.width - W) // 2 + W, (sky.height - H) // 2 + H))
    mid = Image.open(os.path.join(BG, f"{key}_mid.webp"))
    camx = SPOT.get(key, 0.4) * mid.width / PAR["mid"]   # camera x (in source px) that centres the mid strip on SPOT
    for l in ("far", "mid", "near"):
        im = Image.open(os.path.join(BG, f"{key}_{l}.webp")).convert("RGBA")
        s = (H * 1.2) / im.height
        im = im.resize((round(im.width * s), round(H * 1.2)), Image.LANCZOS)
        x = int(camx * PAR[l] * s) % im.width
        strip = Image.new("RGBA", (W, im.height), (0, 0, 0, 0))
        strip.alpha_composite(im.crop((x, 0, min(im.width, x + W), im.height)))
        if x + W > im.width:
            strip.alpha_composite(im.crop((0, 0, x + W - im.width, im.height)), (im.width - x, 0))
        out.alpha_composite(strip, (0, H - im.height))
    out.convert("RGB").save(os.path.join(OUT, f"card_{key}.webp"), quality=86, method=6)
    print("card", key)


if __name__ == "__main__":
    keys = sys.argv[1:] or [k for k in SPOT if os.path.exists(os.path.join(BG, f"{k}_near.webp"))]
    for k in keys:
        card(k)
