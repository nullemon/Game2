"""Stormreach toolkit (on top of the Mire kit): wind-bent pines, wind-combed grass,
torn banners, sea stacks / cliff headlands, a ruined lighthouse, rain volumes.

The wind blows toward +X everywhere: trees, grass, banners and rain all lean right.
"""
import math
import random

import bpy
import bmesh
from mathutils import Vector, Matrix, noise

from common import NB, hexcol, new_mat  # noqa: F401
import mire_kit as K
from mire_kit import tube, card, lathe, box, rand_dir, tower_shell, _tc, _vec

WIND = Vector((1.0, 0.0, 0.0))


# ------------------------------------------------------------------ plants
def blade(bm, rnd, base, h, lean, w=None, kink=0.0):
    """One grass blade bent downwind; `lean` = sideways travel at the tip (fraction of h)."""
    w = w or h * rnd.uniform(0.018, 0.03)
    n = 5
    prev = None
    yo = rnd.uniform(-0.03, 0.03)
    for i in range(n + 1):
        t = i / n
        x = lean * h * (t ** 1.7) + kink * h * math.sin(t * math.pi) * 0.1
        z = h * t * (1 - 0.35 * abs(lean) * t * t)
        q = Vector(base) + Vector((x, yo, z))
        ww = w * (1 - t) ** 0.7
        if i == n:
            tip = bm.verts.new(q)
            bm.faces.new((prev[0], prev[1], tip))
        else:
            l = bm.verts.new(q + Vector((-ww, 0, 0)))
            r = bm.verts.new(q + Vector((ww, 0, 0)))
            if prev:
                bm.faces.new((prev[0], prev[1], r, l))
            prev = (l, r)


def grass_patch(bag, rnd, key, base, h, n, spread=0.5, wind=0.55, seedheads=0.15):
    b = bag.bm(key)
    for _ in range(n):
        p = Vector(base) + Vector((rnd.gauss(0, spread), rnd.uniform(-0.4, 0.4), 0))
        hh = h * rnd.uniform(0.45, 1.15)
        bag.begin(key)
        blade(b, rnd, p, hh, wind * rnd.uniform(0.55, 1.25))
        if rnd.random() < seedheads:
            # a seed head: a few tiny cards at the bent tip
            tip = p + Vector((wind * hh * 0.95, 0, hh * (1 - 0.35 * wind)))
            for k in range(4):
                card(b, tip + Vector((k * 0.02, 0, -k * 0.015)), Vector((0, -1, 0)),
                     Vector((1, 0, 0.3)).normalized(), hh * 0.06, K.LANCE, aspect=1.4)
        bag.end(key, rnd.random())


def wind_pine(bag, rnd, base, h, bend=0.45, r0=None, needle_key="needles", wood_key="bark", density=1.0):
    """Krummholz/flag pine: trunk arcs downwind, branches stunted on the windward
    side and streaming out leeward; foliage in flat dark needle pads."""
    B = Vector(base)
    r0 = r0 or h * 0.035
    pts, rr = [], []
    ph = rnd.uniform(0, 6)
    n = 14
    for i in range(n + 1):
        t = i / n
        x = bend * h * (t ** 1.8) * 0.6 + 0.04 * h * math.sin(t * 5 + ph) * t
        pts.append(B + Vector((x, 0.0, -0.4 + t * (h + 0.4))))
        rr.append(r0 * (1 - 0.88 * t) + 0.01)
    bag.begin(wood_key)
    tube(bag.bm(wood_key), pts, rr, ring=8, bark=0.16, seed=ph, lobes=4, lobe_amp=0.35)
    bag.end(wood_key, rnd.random())
    # whorls of branches
    whorls = int(9 * density + h * 1.2)
    for w in range(whorls):
        if rnd.random() < 0.22:
            continue                      # wind-killed gaps in the crown
        t = 0.32 + 0.66 * (w / max(1, whorls - 1)) ** 0.9 + rnd.uniform(-0.025, 0.025)
        t = max(0.2, min(0.99, t))
        idx = min(n, int(t * n))
        P = pts[idx]
        L0 = h * (0.34 * (1 - t) ** 0.8 + 0.07)
        for k in range(rnd.randint(2, 4)):
            a = rnd.uniform(-math.pi, math.pi)
            d = Vector((math.cos(a), math.sin(a) * 0.5, -0.05 + rnd.uniform(-0.1, 0.12)))
            lee = d.x > 0
            L = L0 * (rnd.uniform(0.55, 1.4) if lee else rnd.uniform(0.1, 0.4))
            d = (d + WIND * bend * 0.9 + Vector((0, 0, -0.05))).normalized()
            q = P.copy()
            bp, br = [q.copy()], [r0 * 0.25 * (1 - t) + 0.008]
            for s in range(5):
                d = (d + WIND * 0.15 + Vector((0, 0, rnd.uniform(-0.06, 0.04)))).normalized()
                q = q + d * L / 5
                bp.append(q.copy())
                br.append(br[0] * (1 - (s + 1) / 6) + 0.004)
            bag.begin(wood_key)
            tube(bag.bm(wood_key), bp, br, ring=4, bark=0.05)
            bag.end(wood_key, rnd.random())
            # needle pad: flat-ish cluster along the outer half of the branch
            nb_ = bag.bm(needle_key)
            bag.begin(needle_key)
            # needle sprays: many small cards (size independent of tree size) so big
            # trees get finer, not blobbier, foliage
            nsz = 0.09 * (h / 3.0) ** 0.3
            for s in range(2, len(bp)):
                c = bp[s - 1].lerp(bp[s], 0.5)
                cnt = int((L / 5) * 26 * density / nsz * 0.09 * 2.6) + 5
                for m in range(cnt):
                    f = rnd.random()
                    q = bp[s - 1].lerp(bp[s], f)
                    sp_ = nsz * (1.0 + 2.2 * f)            # sprays fan out toward the branch tip
                    off = Vector((rnd.gauss(0, sp_ * 0.8), rnd.gauss(0, sp_ * 0.6), rnd.gauss(0, sp_ * 0.55) + nsz * 0.3))
                    nrm = (Vector((0, -1, 0.25)) + rand_dir(rnd) * 0.45).normalized()
                    up = (d + Vector((0, 0, 0.45)) + rand_dir(rnd) * 0.4).normalized()
                    card(nb_, q + off, nrm, up, nsz * rnd.uniform(0.7, 1.4), K.LANCE, aspect=2.2)
            bag.end(needle_key, rnd.random())
    # crown tuft swept downwind
    top = pts[-1]
    nb_ = bag.bm(needle_key)
    bag.begin(needle_key)
    nsz = 0.09 * (h / 3.0) ** 0.3
    for m in range(int(30 * density * (h / 3.0) ** 0.6)):
        off = Vector((rnd.uniform(-0.05, 0.4) * h * 0.2, rnd.gauss(0, 0.05), rnd.uniform(-0.15, 0.05) * h * 0.15))
        nrm = (Vector((0, -1, 0.2)) + rand_dir(rnd) * 0.4).normalized()
        card(nb_, top + off, nrm, (WIND + Vector((0, 0, 0.6))).normalized(), nsz * rnd.uniform(0.8, 1.5), K.LANCE,
             aspect=2.4)
    bag.end(needle_key, rnd.random())
    return pts


def dead_snag(bag, rnd, base, h, key="bark"):
    """Stripped, wind-broken trunk with two or three stubs (all bent downwind)."""
    B = Vector(base)
    pts, rr = [], []
    for i in range(9):
        t = i / 8
        pts.append(B + Vector((0.25 * h * t * t, 0, -0.3 + t * (h + 0.3))))
        rr.append(h * 0.04 * (1 - 0.75 * t) + 0.01)
    bag.begin(key)
    tube(bag.bm(key), pts, rr, ring=7, bark=0.25, lobes=3, lobe_amp=0.3)
    for s in range(rnd.randint(2, 3)):
        i = rnd.randint(3, 7)
        d = Vector((rnd.uniform(0.3, 1.0), rnd.uniform(-0.3, 0.3), rnd.uniform(-0.1, 0.5))).normalized()
        L = h * rnd.uniform(0.12, 0.3)
        tube(bag.bm(key), [pts[i], pts[i] + d * L * 0.5, pts[i] + (d + WIND * 0.5).normalized() * L],
             [rr[i] * 0.45, rr[i] * 0.3, rr[i] * 0.12], ring=5, bark=0.1)
    bag.end(key, rnd.random())


# ------------------------------------------------------------------ cloth
def banner(bag, rnd, pole_base, pole_h, cloth_key="cloth", wood_key="bark", length=1.3, height=0.55, tatter=0.45):
    """A leaning pole with a torn cloth streaming downwind (static, mid-flap)."""
    B = Vector(pole_base)
    lean = rnd.uniform(-0.04, 0.1)
    top = B + Vector((lean * pole_h, 0, pole_h))
    bag.begin(wood_key)
    tube(bag.bm(wood_key), [B - Vector((0, 0, 0.3)), B.lerp(top, 0.5) + Vector((0.02, 0, 0)), top],
         [0.05, 0.04, 0.032], ring=6, bark=0.12)
    # cross-bar
    tube(bag.bm(wood_key), [top - Vector((0.03, 0, 0.08)), top + Vector((length * 0.35, 0, -0.06))],
         [0.02, 0.016], ring=5, bark=0.05)
    bag.end(wood_key, rnd.random())
    b = bag.begin(cloth_key)
    nx, nz = 48, 18
    ph = rnd.uniform(0, 6)
    off = Vector((rnd.uniform(0, 50), rnd.uniform(0, 50), 0))
    verts = {}
    keep = {}
    for i in range(nx + 1):
        u = i / nx
        for j in range(nz + 1):
            v = j / nz
            x = u * length
            # travelling folds: bigger toward the free end, slight vertical ripple
            y = (0.22 * math.sin(u * 6.5 + ph + v * 1.4) + 0.07 * math.sin(u * 17 + v * 5 + ph)) * u
            z = -v * height * (1 - 0.55 * u) - u * u * 0.22 + 0.08 * math.sin(u * 5 + ph + v) * u
            verts[(i, j)] = b.verts.new(top + Vector((x + 0.03, y, z - 0.04)))
            # torn contour: the free end is eaten back along a smooth noisy curve
            edge = 1 - tatter * (0.35 + 0.65 * (0.5 + 0.5 * noise.fractal(Vector((v * 2.2, 0.3, ph)) + off, 0.6, 2.0, 3)))
            # long ragged strips: some rows survive further out
            strip = 0.18 * tatter * max(0.0, math.sin(v * 9 + ph * 2))
            keep[(i, j)] = u <= edge + strip
    for i in range(nx):
        for j in range(nz):
            if not (keep[(i, j)] and keep[(i + 1, j)] and keep[(i, j + 1)] and keep[(i + 1, j + 1)]):
                continue
            u, v = i / nx, j / nz
            if noise.noise(Vector((u * 5 + 11, v * 5, ph))) > 0.55 and u > 0.25:
                continue                    # a few holes worn through
            b.faces.new((verts[(i, j)], verts[(i + 1, j)], verts[(i + 1, j + 1)], verts[(i, j + 1)]))
    bag.end(cloth_key, rnd.random())


# ------------------------------------------------------------------ rock forms
def crag(bag, rnd, key, base, rx, ry, h, segs=28, rough=0.22, top_round=0.18, lean=0.0, seed=None, jag=0.12,
         strata=0.08, nz=None):
    """Sea stack / cliff headland: near-vertical eroded walls with horizontal strata
    notches, a serrated broken top. Rock noise is evaluated in world-scale
    coordinates (so wide headlands are as rugged as thin stacks)."""
    B = Vector(base)
    sd = seed if seed is not None else rnd.uniform(0, 99)
    nz = nz or max(8, int(h * 7))
    segs = max(segs, int((rx + ry) * 9))
    b = bag.begin(key)
    rings = []
    # tops per angle: serrated, quantised a little (broken blocks)
    def top_at(a):
        tj = noise.fractal(Vector((math.cos(a) * rx * 0.9 + sd, math.sin(a) * ry * 0.9, 7.7)), 0.7, 2.2, 4)
        hh = h * (1 + jag * tj) - h * top_round * (0.5 + 0.5 * math.sin(a * 2 + sd)) * 0.4
        return hh
    tops = [top_at(2 * math.pi * k / segs) for k in range(segs)]
    for j in range(nz + 1):
        t = j / nz
        ring = []
        for k in range(segs):
            a = 2 * math.pi * k / segs
            z = -1.2 + (tops[k] + 1.2) * t
            co, si = math.cos(a), math.sin(a)
            wp = Vector((co * rx * 1.3 + sd, si * ry * 1.3, z * 1.1))
            n1 = noise.fractal(wp, 0.62, 2.1, 5)
            rid = noise.ridged_multi_fractal(wp * 1.7, 0.9, 2.0, 4, 1.0, 2.0) * 0.12
            band = math.sin(z * 7.0 / max(0.3, h) * 3.0 + sd)
            notch = strata * max(0.0, band - 0.55) * 2.2
            shoulder = 1.0 - 0.35 * max(0.0, (t - 0.86) / 0.14) ** 2     # slight rounding at the very top
            r = (1 + rough * n1 - rid - notch) * shoulder
            ring.append(b.verts.new(B + Vector((co * rx * r + lean * max(0.0, z), si * ry * r, z))))
        rings.append(ring)
    for j in range(nz):
        for k in range(segs):
            k2 = (k + 1) % segs
            b.faces.new((rings[j][k], rings[j][k2], rings[j + 1][k2], rings[j + 1][k]))
    # cap: fan to a jittered centre slightly below the rim
    c = B + Vector((lean * h, 0, sum(tops) / segs - h * 0.04))
    cv = b.verts.new(c)
    for k in range(segs):
        b.faces.new((rings[-1][k], rings[-1][(k + 1) % segs], cv))
    bag.end(key, rnd.random())


# ------------------------------------------------------------------ architecture
def lighthouse(bag, rnd, base, s=1.0, key="stone", iron="iron", glow="ember", void="void"):
    """Ruined lighthouse: tapering masonry shaft with a broken top, half a gallery
    with a few railing posts, a skeletal lantern cage, and a dying ember inside.
    Returns the ember position."""
    B = Vector(base)
    H = 5.6 * s
    r0, r1 = 0.78 * s, 0.52 * s
    ph = rnd.uniform(0, 6)
    b = bag.begin(key)
    # broken top: one side higher (lee side survived), stepped by stone courses
    def top(a):
        hh = H - 0.55 * s * (0.5 + 0.5 * math.sin(a + ph)) - 0.35 * s * max(0, math.sin(a * 2 + ph * 1.7))
        return B.z + math.floor(hh / (0.18 * s)) * 0.18 * s
    before = set(b.verts)
    tower_shell(b, B, r0, 0.14 * s, B.z - 0.6, B.z + H, segs=36, top_fn=top, rnoise=0.025, seed=ph, nz=26)
    # taper (only the shaft just built; the bag may already hold other masonry)
    for v in b.verts:
        if v in before:
            continue
        t = max(0.0, min(1.0, (v.co.z - B.z) / H))
        k = 1 - (1 - r1 / r0) * t
        d = Vector((v.co.x - B.x, v.co.y - B.y, 0))
        v.co.x = B.x + d.x * k
        v.co.y = B.y + d.y * k
    # base plinth
    lathe(b, B + Vector((0, 0, -0.6)), [(r0 * 1.25, 0), (r0 * 1.22, 0.75 * s), (r0 * 1.02, 0.85 * s), (r0 * 0.9, 0.86 * s)],
          segs=28, rfun=lambda a, z: 1 + 0.03 * noise.noise(Vector((math.cos(a) * 3, math.sin(a) * 3, z * 4 + ph))))
    bag.end(key, rnd.random())
    # gallery: a cantilevered ledge on the surviving half + broken railing
    tmin = min(top(2 * math.pi * k / 36) for k in range(36))
    zg = tmin - 0.12 * s - B.z          # relative to the base (everything below adds B)
    rg = r1 * 1.0 + 0.06 * s
    b = bag.begin(key)
    lathe(b, B + Vector((0, 0, zg)), [(rg * 0.95, -0.06 * s), (rg * 1.55, -0.02 * s), (rg * 1.6, 0.05 * s),
                                     (rg * 0.95, 0.07 * s)], segs=20, a0=ph + 0.6, a1=ph + 3.4)
    bag.end(key, rnd.random())
    ib = bag.bm(iron)
    bag.begin(iron)
    for k in range(13):
        a = ph + 0.6 + 2.8 * k / 12
        if rnd.random() < 0.3:
            continue
        p = B + Vector((math.cos(a) * rg * 1.5, math.sin(a) * rg * 1.5, zg + 0.05 * s))
        hgt = 0.45 * s * rnd.uniform(0.6, 1.0)
        tilt = Vector((rnd.uniform(-0.1, 0.25), 0, 1)).normalized()
        tube(ib, [p, p + tilt * hgt], [0.012 * s, 0.01 * s], ring=4, bark=0.0)
    # rail
    rail = [B + Vector((math.cos(ph + 0.9 + 1.4 * t) * rg * 1.5, math.sin(ph + 0.9 + 1.4 * t) * rg * 1.5,
                        zg + 0.42 * s - 0.12 * s * t * t)) for t in [i / 10 for i in range(11)]]
    tube(ib, rail, [0.01 * s] * len(rail), ring=4, bark=0.0, cap=False)
    # lantern cage remnants on the high side
    cage_c = Vector((B.x, B.y, tmin - 0.02 * s))
    for k in range(8):
        if k in (2, 5):
            continue
        a = 2 * math.pi * k / 8 + 0.3
        p0 = cage_c + Vector((math.cos(a) * r1 * 0.6, math.sin(a) * r1 * 0.6, 0))
        hh = 0.95 * s * (1.0 if k not in (1, 6) else rnd.uniform(0.35, 0.6))
        p1 = p0 + Vector((math.cos(a) * 0.05 * s + rnd.uniform(-0.05, 0.12) * s, 0, hh))
        tube(ib, [p0, p1], [0.02 * s, 0.016 * s], ring=4, bark=0.0)
    # a bent hoop of the dome frame
    arc = [cage_c + Vector((math.cos(t) * r1 * 0.6, 0.0, 0.95 * s + math.sin(t) * 0.35 * s)) for t in
           [math.pi * i / 10 for i in range(0, 7)]]
    tube(ib, arc, [0.014 * s] * len(arc), ring=4, bark=0.0, cap=False)
    bag.end(iron, rnd.random())
    # the ember: a small glowing brazier inside the cage
    em = cage_c + Vector((0, 0, 0.18 * s))
    gb = bag.begin(glow)
    bmesh.ops.create_icosphere(gb, subdivisions=2, radius=0.09 * s, matrix=Matrix.Translation(em))
    bag.end(glow, 0.5)
    b = bag.begin(iron)
    lathe(b, em - Vector((0, 0, 0.12 * s)), [(0.0, 0), (0.18 * s, 0.02 * s), (0.2 * s, 0.1 * s), (0.17 * s, 0.12 * s)],
          segs=12)
    bag.end(iron, rnd.random())
    # slit windows (dark recesses) spiralling up
    vb = bag.begin(void)
    for k in range(5):
        z = 0.8 * s + k * 0.8 * s
        if B.z + z > tmin - 0.4 * s:
            break
        a = -math.pi / 2 + 0.25 * k + rnd.uniform(-0.1, 0.1)
        t = z / H
        rr = r0 * (1 - (1 - r1 / r0) * t)
        c = B + Vector((math.cos(a) * rr * 1.005, math.sin(a) * rr * 1.005, z))
        box(vb, c, (0.09 * s, 0.05 * s, 0.32 * s), rot_z=a)
    bag.end(void, 0.5)
    # door
    b = bag.begin(void)
    box(b, B + Vector((0.0, -r0 * 1.0, 0.45 * s)), (0.34 * s, 0.08 * s, 0.8 * s))
    bag.end(void, 0.5)
    return em


def viaduct(bag, rnd, key, x0, x1, y, z_base, z_deck, bays=4, depth=0.75, broken=(), pier_w=0.55):
    """Tall masonry viaduct: tapered piers, round arches with spandrel walls, a deck
    with a parapet. `broken` = indices of collapsed bays (their arch, spandrels and
    deck are gone; the neighbouring ends are left ragged)."""
    span = (x1 - x0) / bays
    b = bag.begin(key)
    xs = [x0 + i * span for i in range(bays + 1)]
    r = (span - pier_w) / 2
    spring = z_deck - 0.55 - r
    for i, xp in enumerate(xs):
        left_gone = (i - 1) in broken
        right_gone = i in broken
        top = spring + (0.0 if not (left_gone and right_gone) else -rnd.uniform(1.0, 2.5))
        # tapered pier with a plinth step and a little batter
        for (zz0, zz1, w0, w1) in ((z_base, z_base + 1.0, pier_w * 1.5, pier_w * 1.4),
                                   (z_base + 1.0, top, pier_w * 1.25, pier_w)):
            pts = [(xp - w0 / 2, zz0), (xp + w0 / 2, zz0), (xp + w1 / 2, zz1), (xp - w1 / 2, zz1)]
            K.prism(b, pts, y - depth / 2, y + depth / 2)
    for i in range(bays):
        if i in broken:
            continue
        xa, xb = xs[i] + pier_w / 2, xs[i + 1] - pier_w / 2
        xc = (xa + xb) / 2
        n = 10
        arc = [(xc - r * math.cos(math.pi * k / (2 * n)), spring + r * math.sin(math.pi * k / (2 * n))) for k in range(n + 1)]
        arcR = [(xc + r * math.cos(math.pi * k / (2 * n)), spring + r * math.sin(math.pi * k / (2 * n))) for k in range(n + 1)]
        zt = z_deck
        left = [(xa - pier_w / 2, spring), (xa, spring)] + arc[1:] + [(xc, zt), (xa - pier_w / 2, zt)]
        right = [(xc, zt)] + list(reversed(arcR))[:-1] + [(xb, spring), (xb + pier_w / 2, spring), (xb + pier_w / 2, zt)]
        K.prism(b, left, y - depth / 2, y + depth / 2)
        K.prism(b, right, y - depth / 2, y + depth / 2)
        # voussoir ring standing slightly proud of the face
        for k in range(0, 2 * n, 2):
            a0, a1 = math.pi - math.pi * k / (2 * n), math.pi - math.pi * (k + 1.6) / (2 * n)
            p = [(xc + r * math.cos(a0), spring + r * math.sin(a0)), (xc + (r + 0.18) * math.cos(a0), spring + (r + 0.18) * math.sin(a0)),
                 (xc + (r + 0.18) * math.cos(a1), spring + (r + 0.18) * math.sin(a1)), (xc + r * math.cos(a1), spring + r * math.sin(a1))]
            K.prism(b, p, y - depth / 2 - 0.04, y + depth / 2 + 0.04)
        # deck + a low continuous parapet, broken down in places
        K.box(b, ((xs[i] + xs[i + 1]) / 2, y, z_deck + 0.08), (span + 0.02, depth * 1.15, 0.16))
        segs_ = 9
        for q in range(segs_):
            hq = 0.22 + 0.1 * noise.noise(Vector((xs[i] * 0.3 + q * 0.25, y, 1.7)))
            xq = xs[i] + span * (q + 0.5) / segs_
            K.box(b, (xq, y - depth * 0.45, z_deck + 0.16 + hq / 2), (span / segs_ * 1.01, 0.16, hq))
    # ragged ends of the collapse: stones still clinging to the surviving deck ends
    # (only where a broken bay meets a standing one), stepping down like torn masonry
    for i in broken:
        for (j, xe, sg) in ((i - 1, xs[i], 1), (i + 1, xs[i + 1], -1)):
            if j < 0 or j >= bays or j in broken:
                continue
            for k in range(4):
                w_ = rnd.uniform(0.2, 0.45)
                vs = K.box(b, (xe + sg * rnd.uniform(0.1, 0.45), y + rnd.uniform(-0.15, 0.15),
                               z_deck - rnd.uniform(0.05, 0.6)), (w_, depth * 0.85, rnd.uniform(0.15, 0.3)),
                           rot_z=rnd.uniform(-0.25, 0.25))
                K.jitter_verts(vs, 0.05, 3, xe + k)
    bag.end(key, rnd.random())


def broken_wall(bag, rnd, key, x0, x1, y, z, h, depth=0.35):
    """A stretch of ruined curtain wall with a stepped, gap-toothed top."""
    b = bag.begin(key)
    n = int((x1 - x0) / 0.3)
    for i in range(n):
        xa = x0 + i * (x1 - x0) / n
        hh = h * (0.35 + 0.65 * (0.5 + 0.5 * noise.noise(Vector((xa * 0.7, y, 3.3)))))
        hh = math.floor(hh / 0.2) * 0.2
        if hh < 0.25:
            continue
        box(b, (xa + (x1 - x0) / n / 2, y, z + hh / 2 - 0.2), ((x1 - x0) / n * 1.02, depth, hh + 0.4))
    bag.end(key, rnd.random())


# ------------------------------------------------------------------ rain
def rain_volume(name, x0, x1, y0, y1, z0, z1, W, slant=0.32, dens=0.05, streak_scale=6.0, curtain_scale=0.08,
                curtain_amt=0.85, color="#b9c7cf", emission="#5a6f7c", emission_strength=0.4):
    """Slanting rain: fine streak noise along the fall direction (x + slant*z, so it
    stays periodic in x) gated by large drifting curtains. Name starts with 'fog'
    so the renderer uses the clean-alpha path."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((x0 if v.co.x < 0 else x1, y0 if v.co.y < 0 else y1, z0 if v.co.z < 0 else z1))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    ob["no_wrap"] = True
    bpy.context.scene.collection.objects.link(ob)
    mat = new_mat(name)
    nb = NB(mat)
    tc = _tc(nb)
    sep = nb.n("ShaderNodeSeparateXYZ")
    nb.l(tc.outputs["Object"], sep.inputs[0])
    X, Y, Z = sep.outputs[0], sep.outputs[1], sep.outputs[2]
    R = W / (2 * math.pi)
    # coordinate along the rain: u = x + slant*z (rain falls toward +x as it descends)
    u = nb.math("ADD", X, nb.math("MULTIPLY", Z, slant))
    th = nb.math("MULTIPLY", u, 2 * math.pi / W)
    cx = nb.math("MULTIPLY", nb.math("COSINE", th), R)
    cy = nb.math("MULTIPLY", nb.math("SINE", th), R)
    # fine streaks: high frequency across the fall line, very low along it
    sv = _vec(nb, nb.math("MULTIPLY", cx, streak_scale), nb.math("MULTIPLY", cy, streak_scale),
              nb.math("MULTIPLY", Z, 0.35))
    sn = nb.n("ShaderNodeTexNoise")
    sn.noise_dimensions = "4D"
    sn.inputs["Scale"].default_value = 1.0
    sn.inputs["Detail"].default_value = 2
    nb.l(sv, sn.inputs["Vector"])
    nb.l(nb.math("MULTIPLY", Y, 2.0), sn.inputs["W"])
    streak = nb.n("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP")
    nb.l(sn.outputs["Fac"], streak.inputs["Value"])
    streak.inputs["From Min"].default_value = 0.56
    streak.inputs["From Max"].default_value = 0.7
    # curtains: big soft sheets drifting across
    cv = _vec(nb, nb.math("MULTIPLY", cx, curtain_scale), nb.math("MULTIPLY", cy, curtain_scale),
              nb.math("MULTIPLY", Z, 0.05))
    cn = nb.n("ShaderNodeTexNoise")
    cn.noise_dimensions = "4D"
    cn.inputs["Scale"].default_value = 1.0
    cn.inputs["Detail"].default_value = 3
    nb.l(cv, cn.inputs["Vector"])
    nb.l(nb.math("MULTIPLY", Y, 0.05), cn.inputs["W"])
    cur = nb.ramp(cn.outputs["Fac"], [(0.4, (1 - curtain_amt,) * 3 + (1,)), (0.62, (1, 1, 1, 1))])
    curs = nb.n("ShaderNodeSeparateColor")
    nb.l(cur, curs.inputs[0])
    d = nb.math("MULTIPLY", nb.math("ADD", nb.math("MULTIPLY", streak.outputs[0], 1.0), 0.18), curs.outputs[0])
    d = nb.math("MULTIPLY", d, dens)
    v = nb.n("ShaderNodeVolumePrincipled")
    v.inputs["Color"].default_value = hexcol(color)
    v.inputs["Anisotropy"].default_value = 0.55
    nb.l(d, v.inputs["Density"])
    v.inputs["Emission Color"].default_value = hexcol(emission)
    nb.l(nb.math("MULTIPLY", d, emission_strength), v.inputs["Emission Strength"])
    nb.l(v.outputs[0], nb.out.inputs["Volume"])
    me.materials.append(mat)
    return ob
