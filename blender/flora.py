"""Procedural modelling library for Mosswing's world.

Everything here builds real geometry into bmesh objects: swept, tapered branch
skeletons with bark noise, leaf-card canopies, pine whorls of needle fans,
grass blades, fern fronds, gilled mushrooms, displaced rocks, mangrove roots,
hanging moss and floating isles.  Generators take a `random.Random` so every
asset is reproducible from its seed.
"""
import math
import bmesh
from mathutils import Vector, Matrix, noise

UP = Vector((0, 0, 1))


# ============================================================ basic sweeps
def _perp(t):
    a = Vector((0, 1, 0)) if abs(t.y) < 0.9 else Vector((1, 0, 0))
    n = t.cross(a)
    n.normalize()
    return n


def tube(bm, pts, radii, ring=7, bark=0.12, cap=True, seed=0.0):
    """Sweep a ring along a polyline using parallel transport frames."""
    if len(pts) < 2:
        return
    rings = []
    tan = (pts[1] - pts[0]).normalized()
    nrm = _perp(tan)
    for i, p in enumerate(pts):
        if i > 0:
            nt = (pts[min(i + 1, len(pts) - 1)] - pts[i - 1]).normalized()
            axis = tan.cross(nt)
            if axis.length > 1e-6:
                ang = tan.angle(nt)
                nrm = Matrix.Rotation(ang, 3, axis.normalized()) @ nrm
            tan = nt
        bin_ = tan.cross(nrm)
        r = radii[i]
        verts = []
        for k in range(ring):
            a = 2 * math.pi * k / ring
            d = nrm * math.cos(a) + bin_ * math.sin(a)
            q = p + d * r
            # bark: lumpy radius + long vertical grooves
            b = 1.0 + bark * noise.noise(q * 6.0 + Vector((seed, 0, 0))) \
                + bark * 0.6 * math.sin(a * 3 + p.z * 1.7 + seed)
            verts.append(bm.verts.new(p + d * r * b))
        rings.append(verts)
    for i in range(len(rings) - 1):
        a, b = rings[i], rings[i + 1]
        for k in range(ring):
            bm.faces.new((a[k], a[(k + 1) % ring], b[(k + 1) % ring], b[k]))
    if cap:
        tip = bm.verts.new(pts[-1] + tan * radii[-1])
        last = rings[-1]
        for k in range(ring):
            bm.faces.new((last[k], last[(k + 1) % ring], tip))


def lumpy_blob(bm, center, radius, rnd, squash=1.0, subdiv=3, rough=0.35, freq=1.6):
    """Icosphere displaced with fractal noise -> organic rock/canopy core."""
    res = bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=1.0, matrix=Matrix.Identity(4))
    off = Vector((rnd.uniform(0, 100), rnd.uniform(0, 100), rnd.uniform(0, 100)))
    for v in res["verts"]:
        d = v.co.normalized()
        n = noise.fractal(d * freq + off, 0.6, 2.1, 4)
        v.co = center + Vector((d.x, d.y, d.z * squash)) * radius * (1 + rough * n)
    return res["verts"]


# ============================================================ leaves
def leaf_card(bm, pos, normal, up, size, shape="oval"):
    """A small flat leaf polygon facing `normal`."""
    side = normal.cross(up)
    if side.length < 1e-4:
        side = Vector((1, 0, 0))
    side.normalize()
    fwd = side.cross(normal).normalized()
    if shape == "oval":
        prof = [(0, 0), (0.28, 0.25), (0.34, 0.6), (0.18, 0.88), (0, 1.0), (-0.18, 0.88), (-0.34, 0.6), (-0.28, 0.25)]
    elif shape == "petal":
        prof = [(0, 0), (0.35, 0.35), (0.3, 0.8), (0.08, 1.0), (-0.08, 1.0), (-0.3, 0.8), (-0.35, 0.35)]
    else:  # needle / blade
        prof = [(0, 0), (0.08, 0.3), (0, 1.0), (-0.08, 0.3)]
    vs = [bm.verts.new(pos + side * (sx * size) + fwd * (sy * size)) for sx, sy in prof]
    bm.faces.new(vs)


def canopy(bm_core, bm_leaf, rnd, center, radius, leaves=160, leaf_size=0.12, squash=0.8,
           shape="oval", core=True):
    """Dense clump: a dark lumpy core plus leaf cards shingled over its surface
    so the silhouette edge is made of individual leaves."""
    if core:
        lumpy_blob(bm_core, center, radius * 0.62, rnd, squash=squash, subdiv=3, rough=0.3)
    for _ in range(leaves):
        d = Vector((rnd.gauss(0, 1), rnd.gauss(0, 0.6), rnd.gauss(0, 1))).normalized()
        d.z *= squash
        r = radius * (rnd.uniform(0.82, 1.12) if rnd.random() < 0.75 else rnd.uniform(0.4, 0.85))
        pos = center + d * r
        nrm = (d + Vector((rnd.uniform(-.5, .5), rnd.uniform(-.5, .5), rnd.uniform(-.5, .5)))).normalized()
        up = (d + Vector((0, 0, -0.6))).normalized()  # leaves droop outward/down
        leaf_card(bm_leaf, pos, nrm, up, leaf_size * rnd.uniform(0.7, 1.3), shape)


# ============================================================ branching trees
def grow(rnd, start, direction, length, radius, depth, P, out_branches, out_tips):
    """Recursive branch growth.  P: dict of style parameters."""
    seg = max(4, int(length / P["seg"]))
    pts = [start.copy()]
    radii = [radius]
    d = direction.normalized()
    p = start.copy()
    for i in range(seg):
        jitter = Vector((rnd.gauss(0, 1), rnd.gauss(0, 0.35), rnd.gauss(0, 1))) * P["wiggle"]
        d = (d + jitter + UP * P["photo"] + Vector((0, 0, -1)) * P["droop"] * (1 - depth / (P["depth"] + 1))).normalized()
        p = p + d * (length / seg)
        pts.append(p.copy())
        radii.append(radius * (1 - (i + 1) / seg * (1 - P["taper"])))
    out_branches.append((pts, radii))
    if depth <= 0 or radius < P["min_r"]:
        out_tips.append((p, d, radius))
        return
    n_child = rnd.randint(*P["children"])
    for c in range(n_child):
        t = rnd.uniform(P["child_from"], 1.0) if c < n_child - 1 else 1.0
        idx = min(len(pts) - 1, max(1, int(t * seg)))
        side = 1 if (c % 2 == 0) else -1
        ang = side * rnd.uniform(*P["spread"])
        rot = Matrix.Rotation(ang, 3, Vector((0, 1, 0))) @ Matrix.Rotation(rnd.uniform(-0.5, 0.5), 3, Vector((1, 0, 0)))
        nd = rot @ d
        grow(rnd, pts[idx], nd, length * rnd.uniform(*P["len_ratio"]), radii[idx] * P["r_ratio"],
             depth - 1, P, out_branches, out_tips)
    if rnd.random() < 0.6:
        out_tips.append((p, d, radius))


STYLES = {
    "oak": dict(seg=0.18, wiggle=0.16, photo=0.05, droop=0.06, taper=0.62, depth=3, min_r=0.015,
                children=(2, 3), child_from=0.45, spread=(0.35, 0.85), len_ratio=(0.55, 0.78), r_ratio=0.62),
    "blossom": dict(seg=0.16, wiggle=0.2, photo=0.02, droop=0.02, taper=0.6, depth=3, min_r=0.012,
                    children=(2, 3), child_from=0.5, spread=(0.45, 1.0), len_ratio=(0.6, 0.8), r_ratio=0.6),
    "dead": dict(seg=0.14, wiggle=0.22, photo=0.06, droop=0.0, taper=0.45, depth=4, min_r=0.008,
                 children=(2, 3), child_from=0.4, spread=(0.3, 0.9), len_ratio=(0.62, 0.85), r_ratio=0.6),
    "willow": dict(seg=0.15, wiggle=0.14, photo=0.03, droop=0.12, taper=0.55, depth=3, min_r=0.012,
                   children=(2, 3), child_from=0.4, spread=(0.4, 1.0), len_ratio=(0.6, 0.85), r_ratio=0.6),
}


def roots(bm_wood, rnd, base, radius, count=5, spread=1.0):
    for i in range(count):
        side = -1 if i % 2 else 1
        ang = side * rnd.uniform(0.6, 1.4)
        d = Vector((math.sin(ang), rnd.uniform(-0.6, 0.6), -abs(math.cos(ang)) * 0.6 - 0.15)).normalized()
        L = radius * rnd.uniform(3, 6) * spread
        pts, rr = [], []
        p = base + Vector((0, 0, radius * rnd.uniform(0.6, 1.4)))
        for k in range(6):
            pts.append(p.copy())
            rr.append(radius * 0.7 * (1 - k / 6) + 0.004)
            d = (d + Vector((0, 0, -0.25))).normalized()
            p = p + d * (L / 6)
        tube(bm_wood, pts, rr, ring=6, bark=0.1)


def broadleaf_tree(bm_wood, bm_core, bm_leaf, rnd, base, height, style="oak", leaf_shape="oval",
                   leaf_density=1.0, leaf_size=None, clump_scale=1.0, with_roots=True):
    P = STYLES[style]
    branches, tips = [], []
    trunk_r = height * 0.045
    trunk_len = height * rnd.uniform(0.38, 0.5)
    lean = rnd.uniform(-0.18, 0.18)
    d = Vector((math.sin(lean), 0, math.cos(lean)))
    grow(rnd, base - Vector((0, 0, 0.35)), d, trunk_len + 0.35, trunk_r, P["depth"],
         dict(P, len_ratio=(0.55, 0.8)), branches, tips)
    for pts, rr in branches:
        tube(bm_wood, pts, rr, ring=8 if rr[0] > 0.05 else 5, bark=0.14, seed=rnd.random() * 10)
    if with_roots:
        roots(bm_wood, rnd, base, trunk_r, count=rnd.randint(3, 6))
    if bm_leaf is None:
        return tips
    ls = leaf_size or height * 0.036
    for (p, dd, r) in tips:
        cr = height * rnd.uniform(0.12, 0.17) * clump_scale
        canopy(bm_core, bm_leaf, rnd, p + dd * cr * 0.3, cr, leaves=int(300 * leaf_density),
               leaf_size=ls, squash=0.75, shape=leaf_shape)
    return tips


def pine_tree(bm_wood, bm_leaf, rnd, base, height, sparse=False):
    """Trunk + whorls of drooping branches, each a fishbone of needle blades."""
    r0 = height * 0.03
    pts, rr = [], []
    lean = rnd.uniform(-0.05, 0.05)
    for i in range(12):
        t = i / 11
        pts.append(base + Vector((math.sin(lean) * t * height + rnd.gauss(0, 0.01), 0, -0.3 + t * (height + 0.3))))
        rr.append(r0 * (1 - t * 0.92))
    tube(bm_wood, pts, rr, ring=7, bark=0.1)
    roots(bm_wood, rnd, base, r0, count=3, spread=0.7)
    whorls = int(height * (4.0 if not sparse else 2.4))
    for w in range(whorls):
        t = 0.18 + 0.8 * (w / whorls) ** 0.9
        z = base.z + t * height
        cx = base.x + math.sin(lean) * t * height
        L = height * 0.3 * (1 - t) ** 0.85 + height * 0.04
        for b in range(rnd.randint(5, 7)):
            az = rnd.uniform(0, 2 * math.pi)
            dirv = Vector((math.cos(az), math.sin(az) * 0.6, -0.15 - 0.3 * rnd.random())).normalized()
            p = Vector((cx, base.y, z))
            bp = [p.copy()]
            br = [r0 * 0.25 * (1 - t) + 0.006]
            steps = 5
            for s in range(steps):
                dirv = (dirv + Vector((0, 0, -0.12))).normalized()
                p = p + dirv * L / steps
                bp.append(p.copy())
                br.append(br[0] * (1 - (s + 1) / steps) + 0.003)
            tube(bm_wood, bp, br, ring=4, bark=0.0)
            # needles: blades fanning off both sides, drooping
            for s in range(1, len(bp)):
                for side in (-1, 1):
                    for k in range(4):
                        q = bp[s - 1].lerp(bp[s], k / 4)
                        tng = (bp[s] - bp[s - 1]).normalized()
                        sidev = tng.cross(UP).normalized() * side
                        nd = (sidev * 0.7 + tng * 0.5 + Vector((0, 0, -0.55))).normalized()
                        nl = L * 0.45 * (1 - s / (len(bp) + 1)) + 0.04
                        nrm = nd.cross(tng).normalized()
                        if nrm.length < 1e-3:
                            nrm = Vector((0, -1, 0))
                        leaf_card(bm_leaf, q, nrm, nd, nl, "needle")
    # top spike
    leaf_card(bm_leaf, pts[-1] - Vector((0, 0, 0.05)), Vector((0, -1, 0)), UP, height * 0.08, "needle")


def dead_tree(bm_wood, bm_moss, rnd, base, height, moss=True):
    branches, tips = [], []
    grow(rnd, base - Vector((0, 0, 0.3)), Vector((rnd.uniform(-0.15, 0.15), 0, 1)), height * 0.5 + 0.3,
         height * 0.05, 4, STYLES["dead"], branches, tips)
    for pts, rr in branches:
        tube(bm_wood, pts, rr, ring=7 if rr[0] > 0.04 else 4, bark=0.18, seed=rnd.random() * 9)
    roots(bm_wood, rnd, base, height * 0.05, count=rnd.randint(4, 6))
    if moss and bm_moss is not None:
        for pts, rr in branches:
            if rr[0] < 0.08 and rnd.random() < 0.55:
                hang = pts[len(pts) // 2]
                hanging_moss(bm_moss, rnd, hang, rnd.uniform(0.3, 1.1) * height * 0.25)


def mangrove(bm_wood, bm_core, bm_leaf, rnd, base, height):
    """Trunk raised on arching stilt roots, sparse ragged canopy."""
    trunk_base = base + Vector((0, 0, height * 0.25))
    for i in range(rnd.randint(6, 9)):
        side = -1 if i % 2 else 1
        p = trunk_base + Vector((0, 0, rnd.uniform(0.0, 0.15) * height))
        d = Vector((side * rnd.uniform(0.6, 1.0), rnd.uniform(-0.4, 0.4), rnd.uniform(0.0, 0.35))).normalized()
        pts, rr = [], []
        r0 = height * rnd.uniform(0.012, 0.022)
        n = 9
        step = height * rnd.uniform(0.05, 0.08)
        for k in range(n):
            pts.append(p.copy())
            rr.append(r0 * (1 - 0.5 * k / n))
            d = (d + Vector((0, 0, -0.28))).normalized()
            p = p + d * step
            if p.z < base.z - 0.3:
                break
        pts.append(p + Vector((0, 0, -0.3)))
        rr.append(r0 * 0.5)
        tube(bm_wood, pts, rr, ring=6, bark=0.12, seed=i)
    broadleaf_tree(bm_wood, bm_core, bm_leaf, rnd, trunk_base, height * 0.8, style="willow",
                   leaf_density=0.6, clump_scale=0.8, with_roots=False)


def hanging_moss(bm, rnd, start, length):
    """A few thin ragged strands hanging straight down."""
    for s in range(rnd.randint(2, 5)):
        p = start + Vector((rnd.uniform(-0.06, 0.06), rnd.uniform(-0.06, 0.06), 0))
        L = length * rnd.uniform(0.5, 1.0)
        n = 6
        prev_l = prev_r = None
        for i in range(n + 1):
            t = i / n
            w = 0.035 * (1 - t) + 0.004
            q = p + Vector((math.sin(t * 5 + s) * 0.03, 0, -L * t))
            l = bm.verts.new(q + Vector((-w, 0, 0)))
            r = bm.verts.new(q + Vector((w, 0, 0)))
            if prev_l:
                bm.faces.new((prev_l, prev_r, r, l))
            prev_l, prev_r = l, r


# ============================================================ ground cover
def grass_blade(bm, rnd, base, height, lean=None, width=None):
    lean = rnd.uniform(-0.6, 0.6) if lean is None else lean
    width = width or height * rnd.uniform(0.04, 0.07)
    n = 4
    prev = None
    yoff = Vector((0, rnd.uniform(-0.02, 0.02), 0))
    for i in range(n + 1):
        t = i / n
        x = lean * height * t * t
        q = base + Vector((x, 0, height * t)) + yoff
        w = width * (1 - t) ** 0.8
        if i == n:
            tip = bm.verts.new(q)
            bm.faces.new((prev[0], prev[1], tip))
        else:
            l = bm.verts.new(q + Vector((-w, 0, 0)))
            r = bm.verts.new(q + Vector((w, 0, 0)))
            if prev:
                bm.faces.new((prev[0], prev[1], r, l))
            prev = (l, r)


def grass_tuft(bm, rnd, base, height, blades=12):
    for _ in range(blades):
        b = base + Vector((rnd.gauss(0, height * 0.15), rnd.uniform(-0.2, 0.2), 0))
        grass_blade(bm, rnd, b, height * rnd.uniform(0.5, 1.1))


def fern(bm, rnd, base, size):
    """Arcing fronds with paired leaflets."""
    for f in range(rnd.randint(5, 8)):
        side = rnd.uniform(-1, 1)
        d = Vector((side * 0.9, rnd.uniform(-0.3, 0.3), 1.0)).normalized()
        p = base.copy()
        L = size * rnd.uniform(0.7, 1.1)
        steps = 10
        for s in range(steps):
            d = (d + Vector((side * 0.06, 0, -0.17))).normalized()
            q = p + d * L / steps
            # rachis
            w = 0.012 * size * (1 - s / steps) + 0.002
            sd = d.cross(Vector((0, 1, 0))).normalized()
            a, b = bm.verts.new(p + sd * w), bm.verts.new(p - sd * w)
            c, e = bm.verts.new(q - sd * w * 0.8), bm.verts.new(q + sd * w * 0.8)
            bm.faces.new((a, b, c, e))
            ll = L * 0.22 * math.sin(math.pi * (s + 1) / (steps + 1)) + 0.01
            for sg in (-1, 1):
                ld = (sd * sg + d * 0.5 + Vector((0, 0, -0.2))).normalized()
                leaf_card(bm, q, Vector((0, -1, 0)), ld, ll, "oval")
            p = q


def mushroom(bm_stem, bm_cap, rnd, base, height, cap_r=None, lean=None):
    lean = rnd.uniform(-0.25, 0.25) if lean is None else lean
    cap_r = cap_r or height * rnd.uniform(0.35, 0.5)
    pts, rr = [], []
    for i in range(10):
        t = i / 9
        pts.append(base + Vector((math.sin(lean * t * 1.5) * height * t, 0, -0.2 + t * (height + 0.2))))
        rr.append(height * (0.075 - 0.02 * t) * (1.4 if i == 0 else 1))
    tube(bm_stem, pts, rr, ring=10, bark=0.05, cap=False)
    top = pts[-1]
    # cap via lathe: profile (r, z) revolved
    prof = [(0.0, 0.42), (0.35, 0.40), (0.65, 0.30), (0.88, 0.12), (1.0, -0.05), (0.92, -0.08),
            (0.6, -0.02), (0.15, 0.0)]
    segs = 28
    rings = []
    tilt = Matrix.Rotation(lean * 0.8, 3, Vector((0, 1, 0)))
    for (pr, pz) in prof:
        ring = []
        for k in range(segs):
            a = 2 * math.pi * k / segs
            wob = 1 + 0.05 * math.sin(a * 5 + pr * 3)
            v = Vector((math.cos(a) * pr * cap_r * wob, math.sin(a) * pr * cap_r * wob, pz * cap_r))
            ring.append(bm_cap.verts.new(top + tilt @ v))
        rings.append(ring)
    for i in range(len(rings) - 1):
        for k in range(segs):
            a, b = rings[i], rings[i + 1]
            bm_cap.faces.new((a[k], b[k], b[(k + 1) % segs], a[(k + 1) % segs]))
    return top + tilt @ Vector((0, 0, -0.05 * cap_r)), cap_r


def rock(bm, rnd, center, r, squash=0.7):
    lumpy_blob(bm, center, r, rnd, squash=squash, subdiv=3, rough=0.32, freq=1.3)


def floating_isle(bm_rock, bm_wood, bm_core, bm_leaf, bm_root, rnd, center, r, leaf_shape="oval"):
    # top slab + long jagged underside cone, both noise-displaced
    lumpy_blob(bm_rock, center, r, rnd, squash=0.32, subdiv=3, rough=0.2)
    res = bmesh.ops.create_cone(bm_rock, cap_ends=False, segments=16, radius1=r * 0.95, radius2=0.02,
                                depth=r * 1.6, matrix=Matrix.Translation(center + Vector((0, 0, -r * 0.8)))
                                @ Matrix.Rotation(math.pi, 4, "X"))
    off = Vector((rnd.random() * 50, 0, 0))
    for v in res["verts"]:
        v.co += Vector((noise.noise(v.co * 2 + off) * r * 0.2, 0, noise.noise(v.co * 3 + off) * r * 0.15))
    for _ in range(rnd.randint(4, 8)):
        start = center + Vector((rnd.uniform(-0.6, 0.6) * r, rnd.uniform(-0.3, 0.3) * r, -r * rnd.uniform(0.2, 0.9)))
        hanging_moss(bm_root, rnd, start, r * rnd.uniform(0.6, 1.6))
    for _ in range(rnd.randint(1, 3)):
        b = center + Vector((rnd.uniform(-0.55, 0.55) * r, 0, r * 0.22))
        broadleaf_tree(bm_wood, bm_core, bm_leaf, rnd, b, r * rnd.uniform(0.9, 1.5), style="blossom",
                       leaf_shape=leaf_shape, leaf_density=0.7, with_roots=False)
    for _ in range(14):
        grass_blade(bm_leaf, rnd, center + Vector((rnd.uniform(-0.8, 0.8) * r, -r * 0.3, r * 0.2)), r * 0.15)
