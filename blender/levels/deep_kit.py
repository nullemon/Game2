"""Glowroot Deep toolkit: cavern geometry and bioluminescent materials.

Builds on mire_kit (scene/camera/bags/fog/two-pass alpha). Coordinates: X along the
strip, Y depth into the screen, Z up; 100 px per unit, frame 10.8 units tall.
"""
import math
import random

import bpy
import bmesh
from mathutils import Vector, Matrix, noise

from common import NB, hexcol, new_mat
import mire_kit as K

UP = Vector((0, 0, 1))

# ---------------------------------------------------------------- palette (cool, no sepia)
GLOW = "#8ff2de"       # cyan-teal bioluminescence
GLOW_CORE = "#e4fff8"
VIOLET = "#b49bff"
DAY = "#dfe8ea"        # pale daylight through cracks
FOG = "#6b9a9c"
ROCK = "#2b343b"
ROCK_DARK = "#080b0e"


# ================================================================= materials
def vein_rock_mat(name, base=ROCK, dark=ROCK_DARK, vein=GLOW, vein_strength=3.0, vein_amt=1.0,
                  scale=1.0, wet=0.0, bump=0.8, moss="#183330", moss_amt=0.35):
    """Dripstone rock: layered flowstone bands, damp sheen, teal moss in hollows,
    and thin glowing root-veins (Voronoi cell edges masked by noise)."""
    mat = new_mat(name)
    nb = NB(mat)
    tc = K._tc(nb)
    obj = tc.outputs["Object"]
    sep = nb.n("ShaderNodeSeparateXYZ")
    nb.l(obj, sep.inputs[0])
    sv = nb.n("ShaderNodeVectorMath", operation="SCALE")
    nb.l(obj, sv.inputs[0])
    sv.inputs["Scale"].default_value = 1.0 / scale
    P = sv.outputs[0]
    n1 = K._noise(nb, P, 1.4, 6, 0.62)
    n2 = K._noise(nb, P, 6.0, 4, 0.55)
    # flowstone: vertical streaks (stretched noise in z)
    st = K._vec(nb, nb.math("MULTIPLY", sep.outputs[0], 3.0 / scale), nb.math("MULTIPLY", sep.outputs[1], 3.0 / scale),
                nb.math("MULTIPLY", sep.outputs[2], 0.35 / scale))
    n3 = K._noise(nb, st, 2.5, 3, 0.5)
    tone = nb.math("ADD", nb.math("MULTIPLY", n1.outputs["Fac"], 0.6), nb.math("MULTIPLY", n3.outputs["Fac"], 0.4))
    col = nb.ramp(tone, [(0.3, hexcol(dark)), (0.62, hexcol(base)), (0.85, hexcol(base))])
    # moss in up-facing hollows
    geo = nb.n("ShaderNodeNewGeometry")
    ns = nb.n("ShaderNodeSeparateXYZ")
    nb.l(geo.outputs["Normal"], ns.inputs[0])
    m = nb.math("MULTIPLY", nb.math("MAXIMUM", ns.outputs[2], 0.0), nb.math("SUBTRACT", 0.7, n2.outputs["Fac"]))
    m = nb.math("MULTIPLY", m, moss_amt * 3.0, clamp=True)
    col = nb.mix_rgb(m, col, hexcol(moss))
    p = nb.n("ShaderNodeBsdfPrincipled")
    nb.l(col, p.inputs["Base Color"])
    rough = nb.math("SUBTRACT", 0.78, nb.math("MULTIPLY", n2.outputs["Fac"], wet))
    nb.l(rough, p.inputs["Roughness"])
    h = nb.math("ADD", n2.outputs["Fac"], nb.math("MULTIPLY", n3.outputs["Fac"], 0.6))
    nb.l(K._bump(nb, h, bump, 0.06), p.inputs["Normal"])
    if vein_amt > 0:
        vo = nb.n("ShaderNodeTexVoronoi")
        vo.feature = "DISTANCE_TO_EDGE"
        vo.inputs["Scale"].default_value = 1.1
        warp = nb.n("ShaderNodeVectorMath", operation="ADD")
        nb.l(P, warp.inputs[0])
        nb.l(n1.outputs["Color"], warp.inputs[1])
        nb.l(warp.outputs[0], vo.inputs["Vector"])
        line = nb.n("ShaderNodeMapRange")
        nb.l(vo.outputs["Distance"], line.inputs["Value"])
        line.inputs["From Min"].default_value = 0.0
        line.inputs["From Max"].default_value = 0.018
        line.inputs["To Min"].default_value = 1.0
        line.inputs["To Max"].default_value = 0.0
        mask = K._noise(nb, P, 0.45, 2, 0.5)
        mk = nb.n("ShaderNodeMapRange")
        nb.l(mask.outputs["Fac"], mk.inputs["Value"])
        mk.inputs["From Min"].default_value = 0.64
        mk.inputs["From Max"].default_value = 0.72
        v = nb.math("MULTIPLY", line.outputs[0], mk.outputs[0])
        v = nb.math("MULTIPLY", v, vein_strength * vein_amt)
        p.inputs["Emission Color"].default_value = hexcol(vein)
        nb.l(v, p.inputs["Emission Strength"])
    nb.finish(p.outputs[0])
    return mat


def root_mat(name, base="#1c1f1d", dark="#070807", glow=None, glow_strength=0.0):
    """Wet dark roots; optional faint bioluminescent streaks along them."""
    mat = new_mat(name)
    nb = NB(mat)
    tc = K._tc(nb)
    rv = K._attr(nb)
    n = K._noise(nb, tc.outputs["Object"], 9.0, 4, 0.6)
    t = nb.math("ADD", nb.math("MULTIPLY", n.outputs["Fac"], 0.7), nb.math("MULTIPLY", rv, 0.3))
    col = nb.ramp(t, [(0.25, hexcol(dark)), (0.75, hexcol(base))])
    p = nb.n("ShaderNodeBsdfPrincipled")
    nb.l(col, p.inputs["Base Color"])
    p.inputs["Roughness"].default_value = 0.45
    nb.l(K._bump(nb, n.outputs["Fac"], 0.5, 0.02), p.inputs["Normal"])
    if glow:
        sp = nb.n("ShaderNodeSeparateXYZ")
        nb.l(tc.outputs["Object"], sp.inputs[0])
        str_ = K._noise(nb, K._vec(nb, nb.math("MULTIPLY", sp.outputs[0], 4), nb.math("MULTIPLY", sp.outputs[1], 4),
                                   nb.math("MULTIPLY", sp.outputs[2], 0.6)), 3.0, 2, 0.5)
        mr = nb.n("ShaderNodeMapRange")
        nb.l(str_.outputs["Fac"], mr.inputs["Value"])
        mr.inputs["From Min"].default_value = 0.58
        mr.inputs["From Max"].default_value = 0.7
        e = nb.math("MULTIPLY", nb.math("MULTIPLY", mr.outputs[0], nb.math("GREATER_THAN", rv, 0.55)), glow_strength)
        p.inputs["Emission Color"].default_value = hexcol(glow)
        nb.l(e, p.inputs["Emission Strength"])
    nb.finish(p.outputs[0])
    return mat


def cap_mat(name, top="#152a2c", glow=GLOW, rim_strength=2.5):
    """Mushroom cap: dark translucent top that glows from inside toward its rim."""
    mat = new_mat(name)
    nb = NB(mat)
    rv = K._attr(nb)
    lw = nb.n("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.4
    p = nb.n("ShaderNodeBsdfPrincipled")
    p.inputs["Base Color"].default_value = hexcol(top)
    p.inputs["Roughness"].default_value = 0.35
    p.inputs["Subsurface Weight"].default_value = 0.4
    p.inputs["Subsurface Radius"].default_value = (0.3, 0.6, 0.55)
    p.inputs["Emission Color"].default_value = hexcol(glow)
    e = nb.math("MULTIPLY", nb.math("POWER", lw.outputs["Facing"], 2.0), rim_strength)
    nb.l(nb.math("MULTIPLY", e, nb.math("ADD", 0.6, nb.math("MULTIPLY", rv, 0.8))), p.inputs["Emission Strength"])
    nb.finish(p.outputs[0])
    return mat


def glow_mat(name, col=GLOW, strength=6.0, core=GLOW_CORE):
    return K.glow_mat(name, col=col, strength=strength, core=core)


def deep_mats():
    return dict(
        rock=vein_rock_mat("rock", base="#3a4750", dark="#0c1115", vein_strength=2.5),
        rock_far=vein_rock_mat("rock_far", base="#3b4a54", dark="#121a20", vein_strength=1.5, vein_amt=0.5, moss_amt=0.15, bump=0.5),
        rock_dim=vein_rock_mat("rock_dim", base="#232c33", dark="#05070a", vein_strength=1.5, vein_amt=0.6, moss_amt=0.5),
        root=root_mat("root"),
        root_glow=root_mat("root_glow", glow=GLOW, glow_strength=3.0),
        cap=cap_mat("cap"),
        cap_v=cap_mat("cap_v", top="#1c1730", glow=VIOLET, rim_strength=2.2),
        gills=glow_mat("gills", GLOW, 5.0),
        gills_v=glow_mat("gills_v", VIOLET, 4.0, core="#efe6ff"),
        stem=K.matte_mat("stem", "#1a2224", rough=0.5, emit=GLOW, emit_strength=0.05),
        spore=glow_mat("spore", "#b8fff0", 9.0, core="#ffffff"),
        spore_v=glow_mat("spore_v", "#cbbcff", 7.0, core="#ffffff"),
        dark=K.matte_mat("dark", "#040506", rough=0.9),
    )


# ================================================================= geometry
def _jitter(bm, verts, amp, freq, seed):
    off = Vector((seed * 7.1, seed * 3.3, seed * 5.7))
    for v in verts:
        v.co += Vector(noise.noise_vector(v.co * freq + off)) * amp


def column(bag, rnd, key, x, y, z0, z1, r, waist=0.45, flare=1.6, bend=0.25, ring=18, strands=None):
    """Dripstone column: stalactite and stalagmite fused. Built from 2-4 intertwined
    strands (curtains of flowstone), flared at floor and roof, pinched waist,
    ridged by flowstone rings, heavily noise-displaced."""
    strands = strands or rnd.randint(2, 4)
    ph0 = rnd.uniform(0, 6.28)
    wz = rnd.uniform(0.35, 0.65)            # where the waist sits
    for sidx in range(strands):
        b = bag.begin(key)
        n = 34
        pts, rr = [], []
        ph = ph0 + sidx * 2.1
        main = sidx == 0
        rs = r * (1.0 if main else rnd.uniform(0.35, 0.6))
        ox = 0 if main else rnd.uniform(-0.7, 0.7) * r
        oy = 0 if main else rnd.uniform(-0.5, 0.5) * r
        for i in range(n + 1):
            t = i / n
            z = z0 + (z1 - z0) * t
            sway = math.sin(t * 2.6 + ph) * bend * r + noise.noise(Vector((t * 3, ph, 0))) * r * 0.35
            # side strands spiral round the main trunk and merge near floor and roof
            merge = math.sin(math.pi * t) ** 0.7
            sx = ox * merge + (0 if main else math.cos(t * 4 + ph) * r * 0.3 * merge)
            pts.append(Vector((x + sway + sx, y + oy * merge, z)))
            d = abs(t - wz) / max(wz, 1 - wz)
            prof = waist + (1 - waist) * d ** 1.6 + flare * (math.exp(-t * 7) + math.exp(-(1 - t) * 6))
            ridge = 1 + 0.16 * noise.noise(Vector((t * 18, ph, 2))) + 0.08 * math.sin(t * 60 + ph)
            rr.append(rs * prof * ridge)
        nv = len(b.verts)
        K.tube(b, pts, rr, ring=ring, bark=0.22, cap=False, seed=ph, lobes=7, lobe_amp=0.35, lobe_decay=0.0)
        b.verts.ensure_lookup_table()
        _jitter(b, b.verts[nv:], rs * 0.32, 1.1 / max(rs, 0.1), ph)
        _jitter(b, b.verts[nv:], rs * 0.08, 5.0 / max(rs, 0.1), ph + 3)
        bag.end(key, rnd.random())


def stalactite(bag, rnd, key, x, y, z_top, L, r, ring=10, up=False):
    """Hanging (or with up=True standing) tapering dripstone with a slight curve."""
    b = bag.begin(key)
    n = 14
    pts, rr = [], []
    ph = rnd.uniform(0, 6.28)
    sgn = 1 if up else -1
    for i in range(n + 1):
        t = i / n
        pts.append(Vector((x + math.sin(t * 1.7 + ph) * L * 0.05, y, z_top + sgn * L * t)))
        rr.append(r * (1 - t) ** 1.25 + r * 0.03)
    nv = len(b.verts)
    K.tube(b, pts, rr, ring=ring, bark=0.12, cap=True, seed=ph)
    b.verts.ensure_lookup_table()
    _jitter(b, b.verts[nv:], r * 0.12, 1.5 / max(r, 0.05), ph)
    bag.end(key, rnd.random())


def root(bag, rnd, key, start, end, r, sag=0.3, wander=0.4, ring=7, n=18, rootlets=2):
    """A hanging/creeping root from start to end, bulging and twisting, with
    thinner rootlets peeling off."""
    b = bag.begin(key)
    s, e = Vector(start), Vector(end)
    d = e - s
    side = Vector((rnd.uniform(-1, 1), rnd.uniform(-0.4, 0.4), 0)) * d.length * wander
    p1 = s + d * 0.33 + side + Vector((0, 0, -d.length * sag * 0.3))
    p2 = s + d * 0.66 - side * 0.6
    pts = K.bezier_pts(s, p1, p2, e, n)
    rr = [r * (1 - 0.8 * (i / n)) * (1 + 0.15 * math.sin(i * 1.3 + r * 50)) + 0.006 for i in range(n + 1)]
    K.tube(b, pts, rr, ring=ring, bark=0.18, cap=True, seed=rnd.uniform(0, 9))
    bag.end(key, rnd.random())
    for _ in range(rootlets):
        k = rnd.randint(3, n - 3)
        q = pts[k]
        L = d.length * rnd.uniform(0.15, 0.4)
        e2 = q + Vector((rnd.uniform(-0.6, 0.6) * L, rnd.uniform(-0.2, 0.2) * L, -L))
        if rr[k] > 0.012:
            root(bag, rnd, key, q, e2, rr[k] * 0.45, sag=0.2, wander=0.5, ring=5, n=10, rootlets=0)


def lathe(bm, base, prof, segs=28, wob=0.06, seed=0.0):
    """Revolve profile [(r, z)] around +Z at base; slight irregular wobble."""
    rings = []
    for (pr, pz) in prof:
        ring = []
        for k in range(segs):
            a = 2 * math.pi * k / segs
            w = 1 + wob * math.sin(a * 3 + seed) + wob * 0.5 * math.sin(a * 7 + seed * 2)
            ring.append(bm.verts.new(Vector(base) + Vector((math.cos(a) * pr * w, math.sin(a) * pr * w, pz))))
        rings.append(ring)
    for i in range(len(rings) - 1):
        A, B = rings[i], rings[i + 1]
        for k in range(segs):
            bm.faces.new((A[k], B[k], B[(k + 1) % segs], A[(k + 1) % segs]))
    return rings


def shroom(bag, rnd, base, h, cap_r, violet=False, lean=None):
    """Glowing mushroom: curved stem, domed translucent cap, glowing gill disc."""
    lean = rnd.uniform(-0.3, 0.3) if lean is None else lean
    base = Vector(base)
    pts, rr = [], []
    for i in range(9):
        t = i / 8
        pts.append(base + Vector((math.sin(lean * t * 1.4) * h * t, 0, -0.05 + t * (h + 0.05))))
        rr.append(h * 0.055 * (1.35 - 0.45 * t) + 0.004)
    b = bag.begin("stem")
    K.tube(b, pts, rr, ring=10, bark=0.06, cap=False)
    bag.end("stem", rnd.random())
    top = pts[-1]
    tilt = Matrix.Rotation(lean * 0.7, 3, Vector((0, 1, 0)))
    ck = "cap_v" if violet else "cap"
    b = bag.begin(ck)
    seed = rnd.uniform(0, 9)
    flat = rnd.uniform(0.6, 1.2)
    prof = [(0.0, 0.42 * flat), (0.3, 0.4 * flat), (0.62, 0.3 * flat), (0.86, 0.14 * flat), (1.0, -0.02), (0.96, -0.07)]
    rings = lathe(b, (0, 0, 0), [(pr * cap_r, pz * cap_r) for pr, pz in prof], seed=seed)
    for ring in rings:
        for v in ring:
            v.co = top + tilt @ v.co
    bag.end(ck, rnd.random())
    gk = "gills_v" if violet else "gills"
    b = bag.begin(gk)
    rings = lathe(b, (0, 0, 0), [(0.95 * cap_r, -0.06 * cap_r), (0.12 * cap_r, 0.02 * cap_r)], seed=seed)
    for ring in rings:
        for v in ring:
            v.co = top + tilt @ v.co
    bag.end(gk, rnd.random())
    return top + tilt @ Vector((0, 0, -0.05 * cap_r))


def shroom_cluster(bag, rnd, x, y, z, s=1.0, n=None, violet=0.2, lights=None, light_power=6.0):
    n = n or rnd.randint(3, 7)
    big = rnd.uniform(0.7, 1.0) * s
    for i in range(n):
        h = big * (1.0 if i == 0 else rnd.uniform(0.25, 0.7))
        p = (x + rnd.gauss(0, 0.25 * s), y + rnd.gauss(0, 0.2 * s), z)
        c = shroom(bag, rnd, p, h, h * rnd.uniform(0.45, 0.7), violet=rnd.random() < violet)
        if lights is not None and i == 0:
            lights.append((c - Vector((0, 0, 0.08 * s)), light_power * s, VIOLET if False else GLOW))


def spores(bag, rnd, key, n, x0, x1, y0, y1, z0, z1, r=0.012):
    K.fireflies(bag, rnd, key, n, x0, x1, y0, y1, z0, z1, r=r)


def rock_blob(bag, rnd, key, center, rx, ry, rz, rough=0.3, subdiv=3):
    b = bag.begin(key)
    res = bmesh.ops.create_icosphere(b, subdivisions=subdiv, radius=1.0)
    off = Vector((rnd.uniform(0, 99), rnd.uniform(0, 99), rnd.uniform(0, 99)))
    c = Vector(center)
    for v in res["verts"]:
        d = v.co.copy()
        nn = noise.fractal(d * 1.6 + off, 0.6, 2.0, 5)
        v.co = c + Vector((d.x * rx, d.y * ry, d.z * rz)) * (1 + rough * nn)
    bag.end(key, rnd.random())


def crack_gobo(name, x0, x1, y0, y1, z, cracks, res=0.25, W=None):
    """Opaque cavern roof (shadow only) with a few jagged openings: list of
    (cx, cy, rx, ry). Light only gets through the openings -> shafts."""
    bm = bmesh.new()
    nx = int((x1 - x0) / res)
    ny = int((y1 - y0) / res)
    rows = [[bm.verts.new((x0 + i * res, y0 + j * res, z)) for i in range(nx + 1)] for j in range(ny + 1)]
    for j in range(ny):
        for i in range(nx):
            cx = x0 + (i + 0.5) * res
            cy = y0 + (j + 0.5) * res
            open_ = False
            for (ax, ay, rx, ry) in cracks:
                for sh in ((0, W, -W) if W else (0,)):
                    dx = (cx - ax - sh) / rx
                    dy = (cy - ay) / ry
                    d = dx * dx + dy * dy
                    if d < 1.6:
                        nn = noise.noise(Vector((cx * 1.3, cy * 1.3, 0.5)))
                        if d < 0.55 + 0.5 * nn:
                            open_ = True
            if not open_:
                bm.faces.new((rows[j][i], rows[j][i + 1], rows[j + 1][i + 1], rows[j + 1][i]))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    ob["no_wrap"] = True
    ob.visible_camera = False
    ob.visible_glossy = False
    ob.visible_transmission = False
    bpy.context.scene.collection.objects.link(ob)
    me.materials.append(K.matte_mat(name + "_m", "#000000", rough=1.0))
    return ob


def emissive_volume_column(name, x, y, z0, z1, r, color=GLOW, strength=0.6, dens=0.0):
    """Soft glowing haze column (the spore-fall's light) — emission only."""
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=20, radius1=r * 1.4, radius2=r * 0.7, depth=z1 - z0,
                          matrix=Matrix.Translation((x, y, (z0 + z1) / 2)))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new("fog_" + name, me)
    bpy.context.scene.collection.objects.link(ob)
    mat = new_mat(name)
    nb = NB(mat)
    tc = K._tc(nb)
    sp = nb.n("ShaderNodeSeparateXYZ")
    nb.l(tc.outputs["Object"], sp.inputs[0])
    rr = nb.math("SQRT", nb.math("ADD", nb.math("POWER", nb.math("SUBTRACT", sp.outputs[0], x), 2),
                                 nb.math("POWER", nb.math("SUBTRACT", sp.outputs[1], y), 2)))
    fall = nb.math("POWER", nb.math("SUBTRACT", 1.0, nb.math("DIVIDE", rr, r * 1.4), clamp=True), 2.0)
    n = K._noise(nb, K._vec(nb, sp.outputs[0], sp.outputs[1], nb.math("MULTIPLY", sp.outputs[2], 0.25)), 2.0, 3, 0.5)
    k = nb.math("MULTIPLY", fall, nb.math("ADD", 0.4, n.outputs["Fac"]))
    v = nb.n("ShaderNodeVolumePrincipled")
    v.inputs["Color"].default_value = hexcol(color)
    nb.l(nb.math("MULTIPLY", k, dens), v.inputs["Density"])
    v.inputs["Emission Color"].default_value = hexcol(color)
    nb.l(nb.math("MULTIPLY", k, strength), v.inputs["Emission Strength"])
    nb.l(v.outputs[0], nb.out.inputs["Volume"])
    me.materials.append(mat)
    return ob
