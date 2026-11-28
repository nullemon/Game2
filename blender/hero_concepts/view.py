"""Composite wip renders on a dark backdrop side by side for review: python view.py out.png a.png b.png ..."""
import sys
from PIL import Image
ims = [Image.open(p).convert("RGBA") for p in sys.argv[2:]]
h = max(i.height for i in ims)
W = sum(i.width for i in ims)
bg = Image.new("RGBA", (W, h), (22, 24, 30, 255))
x = 0
for i in ims:
    bg.alpha_composite(i, (x, 0)); x += i.width
bg.convert("RGB").save(sys.argv[1])
