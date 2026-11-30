"""Draw the v8 floor plan (blender/out/previews/v8_plan_overhead.png) from the same data v8kit builds from.
Runs without Blender:  python3 blender/v8_plan.py"""
import os, sys, re, ast
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(HERE, 'v8kit.py')).read()


def grab(name):
    i = src.index(f'\n{name} = [')
    j = src.index('\n]\n', i)
    return src[i + len(name) + 4:j + 2]


env = {'LIV': 'LIV', 'DK': 'DK', 'HR': 'HR', 'RM': 'RM', 'RF': 'RF', 'DOOR_H': 2.10, 'None': None}
WALLS = eval('[' + grab('WALLS').split('[', 1)[1], {'dict': dict}, env)
ROOMS = eval('[' + grab('ROOMS').split('[', 1)[1], {}, env)

S = 44                       # px per metre
X0, X1, Z0, Z1 = -6.6, 6.6, 1.2, -24.0
W, H = int((X1 - X0) * S) + 340, int((Z0 - Z1) * S) + 40
img = Image.new('RGB', (W, H), (246, 244, 238))
d = ImageDraw.Draw(img)
try:
    F = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 11)
    FB = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 13)
except Exception:
    F = FB = ImageFont.load_default()


def P(x, z):
    return (20 + (x - X0) * S, 20 + (Z0 - z) * S)


def rect(x0, x1, z0, z1, **kw):
    a, b = P(min(x0, x1), max(z0, z1)), P(max(x0, x1), min(z0, z1))
    d.rectangle([a, b], **kw)


COL = {'living': (236, 224, 200), 'dining': (244, 232, 180), 'storage': (215, 210, 200), 'hall': (230, 230, 226), 'guest': (200, 218, 240),
       'cousin2': (206, 232, 200), 'stair': (225, 225, 225), 'parents': (244, 214, 196), 'room': (190, 180, 176)}
for (room, own, x0, x1, z0, z1) in ROOMS:
    rect(x0, x1, z0, z1, fill=COL.get(room, (230, 230, 230)))
rect(-0.85, 0.85, -18.0, -14.1, fill=(150, 150, 160))                    # dark section
rect(-3.05, -1.85, -18.0, -13.9, fill=(210, 205, 200))
for i in range(15):
    z = -13.9 - 0.293 * i
    d.line([P(-3.05, z), P(-1.85, z)], fill=(150, 150, 150))
rect(-3.2, -1.70, -18.55, -15.0, outline=(90, 90, 160), width=2)          # mumty (roof level)
# walls
for w in WALLS:
    h = w['t'] / 2
    segs, a = [], w['a0']
    for (b0, b1, yb, *_r) in sorted(w['op'], key=lambda o: o[0]):
        if yb < 0.01:
            segs.append((a, b0)); a = b1
    segs.append((a, w['a1']))
    for (p, q) in segs:
        if q - p < 1e-3:
            continue
        if w['ax'] == 'x':
            rect(w['c'] - h, w['c'] + h, p, q, fill=(40, 40, 40))
        else:
            rect(p, q, w['c'] - h, w['c'] + h, fill=(40, 40, 40))
    for (b0, b1, yb, *_r) in w['op']:
        if yb > 0.01:     # windows
            if w['ax'] == 'x':
                rect(w['c'] - h, w['c'] + h, b0, b1, fill=(120, 170, 230))
            else:
                rect(b0, b1, w['c'] - h, w['c'] + h, fill=(120, 170, 230))
# living shell (exterior walls of the old foyer)
for (x0, x1, z0, z1) in ((-5.75, 5.75, 0.17, -0.17), (-5.75, -5.425, 0.0, -5.5), (5.425, 5.75, 0.0, -5.5)):
    rect(x0, x1, z0, z1, fill=(40, 40, 40))
rect(-0.75, 0.75, 0.17, -0.17, fill=(160, 110, 70))
for x in (-3.22, 3.22):
    rect(x - 0.9, x + 0.9, 0.12, -0.12, fill=(120, 170, 230))
# doors (swing arcs)
DOORS = [('door_guest', 0.775, -9.10, 1), ('door_cousin2', 0.775, -10.65, 1), ('door_parents', 0.775, -14.10, 1), ('door_storage', -0.775, -10.30, -1)]
for (n, x, z, sg) in DOORS:
    cx, cz = P(x, z)
    r = 0.9 * S
    if sg > 0:
        d.arc([cx - r, cz - r, cx + r, cz + r], 270, 360, fill=(160, 90, 40), width=2)
        d.line([P(x, z), P(x + 0.9, z)], fill=(160, 90, 40), width=3)
    else:
        d.arc([cx - r, cz - r, cx + r, cz + r], 180, 270, fill=(160, 90, 40), width=2)
        d.line([P(x, z), P(x - 0.9, z)], fill=(160, 90, 40), width=3)
d.line([P(-0.671, -18.12), P(-0.55, -18.95)], fill=(200, 40, 40), width=3)     # door_room (ajar)
# furniture / nodes
NODES = {
    'TV': (5.08, -3.55), 'photo': (-1.10, -3.32), 'sofa': (3.3, -4.5), 'radio': (2.82, -3.2), 'jhoola': (4.62, -1.83), 'rocker': (-3.75, -3.45),
    'table6': (-2.30, -6.75), 'stove': (-3.70, -9.30), 'sink': (-5.10, -8.30), 'calendar': (-4.55, -9.55), 'drawer/fuse_1': (-2.75, -9.0),
    'shelf': (-1.55, -9.42), 'fridge': (-1.2, -8.55),
    'box1': (-1.45, -12.2), 'box2': (-2.7, -12.25), 'box3/fuse_2': (-3.95, -12.3), 'box4': (-5.05, -11.4), 'box5': (-4.9, -10.2),
    'bed_you': (1.70, -6.55), 'bed_cousin': (2.95, -6.55), 'bed_sister': (4.20, -6.55), 'cupboard_hide': (3.5, -9.0),
    'bed_cousin2': (4.33, -11.88), 'desk': (1.7, -9.85), 'bed_parents': (2.27, -15.9), 'almirah': (1.4, -17.68),
    'fusebox': (-0.62, -14.6), 'mirror': (0, -21.95), 'tank/fuse_3 (roof)': (1.45, -21.55),
}
for k, (x, z) in NODES.items():
    cx, cz = P(x, z)
    d.ellipse([cx - 4, cz - 4, cx + 4, cz + 4], fill=(200, 30, 30))
    d.text((cx + 6, cz - 7), k, fill=(90, 20, 20), font=F)
# waypoints
WP = {'L0': (0, -1.2), 'L1': (-3, -2), 'L2': (2.9, -2.1), 'L4': (4.2, -3.4), 'L3': (0, -4.6), 'H0': (0, -5.8), 'D0': (-1.4, -6.7), 'D1': (-2.3, -8.0),
      'D2': (-3.8, -6.2), 'K0': (-3.7, -8.6), 'K1': (-4.5, -7.7), 'H1': (0, -8.65), 'G0': (1.6, -8.3), 'G1': (2.3, -7.75), 'G2': (3.9, -7.9),
      'H2': (0, -10.4), 'S0': (-1.6, -10.75), 'S1': (-3.4, -11.2), 'C0': (1.6, -10.2), 'C1': (3.2, -10.6), 'H3': (0, -12.7), 'SF0': (-1.8, -13.4),
      'ST0': (-2.45, -14.1), 'ST1': (-2.45, -18.2), 'P0': (1.6, -13.65), 'P1': (1.4, -15.9), 'H4': (0, -15.8), 'H5': (0, -17.6), 'RM0': (0, -19.0),
      'RM1': (0, -20.6)}
ED = 'L0-L1 L0-L2 L0-L3 L1-L2 L2-L4 L4-L3 L3-H0 H0-H1 H0-D0 D0-D1 D0-D2 D1-D2 D1-K0 K0-K1 H1-G0 G0-G1 G0-G2 G1-G2 H1-H2 H2-S0 S0-S1 H2-C0 C0-C1 H2-H3 H3-SF0 SF0-ST0 ST0-ST1 H3-P0 P0-P1 H3-H4 H4-H5 H5-RM0 RM0-RM1'
for e in ED.split():
    a, b = e.split('-')
    d.line([P(*WP[a]), P(*WP[b])], fill=(40, 120, 60), width=1)
for k, (x, z) in WP.items():
    cx, cz = P(x, z)
    d.rectangle([cx - 3, cz - 3, cx + 3, cz + 3], fill=(40, 120, 60))
    d.text((cx - 8, cz + 3), k, fill=(30, 90, 40), font=F)
# room labels
for (t, x, z) in (('LIVING', -0.5, -1.9), ('DINING + KITCHEN', -4.9, -5.9), ('STORAGE', -4.9, -10.0), ('GUEST', 1.0, -5.75), ('COUSIN 2', 1.0, -11.0),
                  ('HALLWAY', -0.62, -9.4), ('STAIRS up', -3.0, -13.2), ('PARENTS', 0.95, -17.5), ('THE ROOM', -0.9, -22.3), ('dark section', -0.8, -14.3)):
    d.text(P(x, z), t, fill=(20, 20, 60), font=FB)
# scale + legend
lx = 20 + (X1 - X0) * S + 20
for i, (c, t) in enumerate((((40, 40, 40), 'wall'), ((120, 170, 230), 'window'), ((160, 90, 40), 'door (dyn)'), ((200, 30, 30), 'node / interactable'),
                             ((40, 120, 60), 'waypoint graph'), ((150, 150, 160), 'dark section'), ((90, 90, 160), 'mumty (roof level)'))):
    d.rectangle([lx, 30 + i * 22, lx + 14, 44 + i * 22], fill=c)
    d.text((lx + 20, 30 + i * 22), t, fill=(0, 0, 0), font=F)
d.text((lx, 200), 'v8 house plan (game coords)\nx right, z up the page = +z\n1 grid = 1 m\nterrace = roof of the rear\nextension, y 3.30', fill=(0, 0, 0), font=F)
for x in range(-6, 7):
    d.line([P(x, Z0), P(x, Z0 - 0.15)], fill=(120, 120, 120))
    d.text(P(x - 0.1, Z0 + 0.05), str(x), fill=(80, 80, 80), font=F)
for z in range(0, -24, -1):
    d.line([P(X0, z), P(X0 + 0.15, z)], fill=(120, 120, 120))
    d.text(P(X0 + 0.2, z + 0.1), str(z), fill=(80, 80, 80), font=F)
out = os.path.join(HERE, 'out', 'previews', 'v8_plan_overhead.png')
img.save(out)
print(out, img.size)
