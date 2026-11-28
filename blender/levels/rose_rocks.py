"""Rock masses for Rosefall: cliff spires, floating islands (with hanging drips,
roots, waterfalls), mossy outcrops.  Python-side stratified displacement on a
dense lathe mesh + shader bump/moss/cavity materials."""
import math
import random
import bpy
import bmesh
from mathutils import Vector, noise

import rose_lib as L
from rose_lib import C, mat


# ------------------------------------------------------------------ materials
def aerial(sb, shader, fog_amt=0.0, mist_z=(None, None), haze_lo="#b48aa0", haze_hi="#7c7aa8",
           z_range=(0.0, 10.0), strength=1.0, mist_col="#d7a3a6", y_fog=None):
    """Matte-painting aerial perspective: blend toward a height-graded haze
    colour; extra milky mist near the base (mist_z = (z_full, z_clear))."""
    pos = sb.sep(sb.geo("Position"))
    zc = sb.mapr(pos[2], z_range[0], z_range[1])
    hcol = sb.ramp(zc, [(0.0, haze_lo), (1.0, haze_hi)], interp="EASE")
    fog = fog_amt
    if y_fog:
        fog = sb.m("ADD", fog, sb.mapr(pos[1], y_fog[0], y_fog[1], 0.0, y_fog[2]))
    if mist_z[0] is not None:
        mz = sb.mapr(pos[2], mist_z[0], mist_z[1], 1.0, 0.0, interp="SMOOTHSTEP")
        # break the mist line with noise so it never reads as a flat band
        nz = sb.noise(sb.mapv(sb.geo("Position"), scale=(0.35, 0.35, 1.2)), scale=1.0, detail=3)
        mz = sb.m("MULTIPLY", mz, sb.mapr(nz, 0.3, 0.6, 0.55, 1.0))
        hcol = sb.mix(mz, hcol, mist_col)
        fog = sb.m("MAXIMUM", fog if not isinstance(fog, (int, float)) else fog, mz) if not isinstance(fog, (int, float)) \
            else sb.m("MAXIMUM", mz, fog)
    if isinstance(fog, (int, float)) and fog <= 0:
        return shader
    e = sb.emit(hcol, strength)
    return sb.mixsh(sb.m("MINIMUM", fog, 1.0) if not isinstance(fog, (int, float)) else fog, shader, e)


def rock_material(name, base="#a89aa4", dark="#5e5068", moss="#5f7d45", moss_amt=0.6, strata=True,
                  fog=None, scale=1.0, lichen="#c9b39c"):
    """Pale limestone: vertical rain streaks, faint strata, cavity darkening,
    lichen blotches and moss on ledges/tops."""
    m, sb = mat(name)
    p = sb.coord("Object")
    ps = sb.vm("SCALE", p, scale=1.0 / scale)
    n1 = sb.noise(ps, scale=0.7, detail=5, rough=0.6)
    n2 = sb.noise(ps, scale=4.0, detail=4, rough=0.55)
    streak = sb.noise(sb.mapv(ps, scale=(7.0, 7.0, 0.35)), scale=1.0, detail=5, rough=0.6)
    col = sb.ramp(n1, [(0.25, dark), (0.5, base), (0.72, base), (0.88, lichen)])
    col = sb.mix(sb.m("MULTIPLY", sb.mapr(streak, 0.45, 0.75), 0.55), col, dark, "MULTIPLY")
    if strata:
        st = sb.wave(sb.mapv(ps, scale=(0.3, 0.3, 1.0)), scale=1.6, dist=5.0, detail=3, direction="Z")
        stn = sb.noise(ps, scale=0.5, detail=2)
        col = sb.mix(sb.m("MULTIPLY", sb.mapr(st, 0.75, 1.0), sb.mapr(stn, 0.45, 0.65, 0.0, 0.2)), col, dark,
                     "MULTIPLY")
    pt = sb.n("ShaderNodeNewGeometry").outputs["Pointiness"]
    cav = sb.mapr(pt, 0.44, 0.53, 1.0, 0.0)
    col = sb.mix(sb.m("MULTIPLY", cav, 0.7), col, "#3a3048", "MULTIPLY")
    up = sb.up_mask(0.3, 0.75)
    mn = sb.noise(ps, scale=2.2, detail=5, rough=0.6)
    mm = sb.m("MULTIPLY", up, sb.mapr(mn, 0.58 - moss_amt * 0.3, 0.64 - moss_amt * 0.25))
    hang = sb.noise(sb.mapv(ps, scale=(4.0, 4.0, 0.5)), scale=1.4, detail=3)
    mm = sb.m("MAXIMUM", mm, sb.m("MULTIPLY", sb.mapr(hang, 0.66, 0.72), moss_amt * 0.7))
    mcol = sb.ramp(n2, [(0.3, "#34502e"), (0.6, moss), (0.85, "#8ea860")])
    col = sb.mix(mm, col, mcol)
    h = sb.m("ADD", sb.m("MULTIPLY", n2, 0.5), sb.m("MULTIPLY", streak, 0.8))
    h = sb.m("ADD", h, sb.m("MULTIPLY", mm, 0.5))
    nrm = sb.bump(h, 0.55, 0.08 * scale)
    sh = sb.bsdf(col, rough=sb.mapr(mm, 0, 1, 0.8, 0.95), normal=nrm, spec=0.3)
    if fog:
        sh = aerial(sb, sh, **fog)
    sb.finish(sh)
    return m


# ------------------------------------------------------------------ lathe masses
def lathe(radius_fn, z0, z1, rings=80, segs=96, cap_top=True, cap_bot=True):
    """radius_fn(theta, t) -> (rx, ry) with t in [0,1] from z0 to z1."""
    bm = bmesh.new()
    grid = []
    for i in range(rings + 1):
        t = i / rings
        z = z0 + (z1 - z0) * t
        row = []
        for j in range(segs):
            th = 2 * math.pi * j / segs
            rx, ry = radius_fn(th, t)
            row.append(bm.verts.new((math.cos(th) * rx, math.sin(th) * ry, z)))
        grid.append(row)
    for i in range(rings):
        for j in range(segs):
            a, b = grid[i][j], grid[i][(j + 1) % segs]
            c, d = grid[i + 1][(j + 1) % segs], grid[i + 1][j]
            bm.faces.new((a, b, c, d))
    if cap_bot:
        bm.faces.new(list(reversed(grid[0])))
    if cap_top:
        bm.faces.new(grid[-1])
    return bm


def _strata(rnd, height, hmin=0.25, hmax=0.8, amp=0.12):
    """Random stepped strata: list of (z_top, factor)."""
    out = []
    z = 0.0
    while z < height:
        z += rnd.uniform(hmin, hmax)
        out.append((z, 1.0 + rnd.uniform(-amp, amp)))
    return out


def _step(strata, z, soft=0.06):
    for k, (zt, f) in enumerate(strata):
        if z <= zt:
            nxt = strata[k + 1][1] if k + 1 < len(strata) else f
            a = max(0.0, min(1.0, (z - (zt - soft)) / soft))
            return f * (1 - a) + nxt * a
    return strata[-1][1]


def _blocky(th, seed, sq=3.0, wob=0.18, nlobes=5):
    """Irregular, slightly squarish cross-section multiplier."""
    c, s_ = math.cos(th), math.sin(th)
    se = (abs(c) ** sq + abs(s_) ** sq) ** (-1.0 / sq)  # superellipse
    n = noise.noise(Vector((c * 1.3 + seed, s_ * 1.3, seed * 0.3)))
    return se * (1.0 + wob * n)


def spire(name, x, y, base_z, height, width, rnd, depth_ratio=0.7, lean=0.0, mat_=None,
          strata_amp=0.12, flute=0.1, crown=None, coll=None, grooves=4, top_round=0.12):
    """Colossal pillar: blocky section, stepped strata ledges, deep vertical
    cracks, slight taper, rounded-off vegetated top."""
    seed = rnd.uniform(0, 100)
    prof = crown or [(0.0, 1.3), (0.1, 1.0), (0.45, 0.8), (0.8, 0.62), (1.0, 0.5)]
    strata = _strata(rnd, height, 0.22 * width, 0.7 * width, strata_amp)
    gro = [(rnd.uniform(0, 2 * math.pi), rnd.uniform(0.05, 0.14), rnd.uniform(0.08, 0.2)) for _ in range(grooves)]
    sq = rnd.uniform(2.2, 3.5)

    def pr(t):
        for k in range(len(prof) - 1):
            if prof[k][0] <= t <= prof[k + 1][0]:
                a = (t - prof[k][0]) / (prof[k + 1][0] - prof[k][0])
                a = a * a * (3 - 2 * a)
                return prof[k][1] * (1 - a) + prof[k + 1][1] * a
        return prof[-1][1]

    def rf(th, t):
        z = t * height
        r = width * 0.5 * pr(t) * _step(strata, z) * _blocky(th, seed, sq)
        for (g, w, dpt) in gro:
            dth = math.atan2(math.sin(th - g), math.cos(th - g))
            r *= 1.0 - dpt * math.exp(-(dth / w) ** 2)
        # round off the top edge
        tt = (z - (height - top_round * width)) / (top_round * width)
        if tt > 0:
            r *= math.sqrt(max(0.0, 1 - min(1.0, tt) ** 2)) * 0.9 + 0.1 * (1 - min(1.0, tt))
        return r, r * depth_ratio

    rings = max(60, int(height / (0.025 * width) ))
    bm = lathe(rf, 0.0, height, rings=min(rings, 260), segs=96)
    ob = L.bm_to_obj(name, bm, mat_, coll=coll)

    def disp(co, nrm):
        t = max(0.0, min(1.0, co.z / height))
        q = Vector((co.x / width, co.y / width, co.z / width))
        n_big = L.fbm(Vector((q.x * 1.2 + seed, q.y * 1.2, q.z * 0.6)), 3)
        n_fl = L.ridged(Vector((q.x * 9.0 + seed, q.y * 9.0, q.z * 0.35)), 3)
        n_fine = L.fbm(Vector((q.x * 6 + seed, q.y * 6, q.z * 6)), 3)
        h = width * (0.10 * n_big + flute * 1.8 * (n_fl - 0.55) + 0.025 * n_fine)
        horiz = Vector((nrm.x, nrm.y, 0.0))
        new = co + horiz * h
        new.x += lean * co.z * co.z / height
        return new

    L.displace_verts(ob, disp)
    ob.location = (x, y, base_z)
    return ob


def floating_island(name, x, y, z, R, rnd, depth=None, mat_=None, lobes=3, top_rough=0.06, coll=None,
                    depth_ratio=0.7):
    """Grassy top slab with a stepped, tapering, multi-drip underside: one main
    inverted spire + secondary hanging spikes, voxel-merged and eroded."""
    depth = depth or R * 1.7
    seed = rnd.uniform(0, 100)
    parts = []

    def carrot(cx, cy, top_z, rr, dd, p_exp, nm):
        strata = _strata(rnd, dd, 0.08 * R, 0.3 * R, 0.1)
        sq = rnd.uniform(1.8, 2.8)
        sd = rnd.uniform(0, 50)

        def rf(th, t):
            u = 1 - t
            zz = u * dd
            taper = (1 - u) ** p_exp
            rim = 1.0 if t < 0.96 else 1.0 - 0.25 * ((t - 0.96) / 0.04) ** 2
            r = rr * max(0.015, taper) * _step(strata, zz) * _blocky(th, sd, sq, 0.22) * rim
            return r, r * depth_ratio

        bm = lathe(rf, -dd, 0.0, rings=60, segs=64)
        o = L.bm_to_obj(nm, bm)
        o.location = (cx, cy, top_z)
        return o

    parts.append(carrot(0, 0, 0, R, depth, rnd.uniform(0.9, 1.3), name + "_c0"))
    for k in range(lobes):
        ang = rnd.uniform(0, 2 * math.pi)
        off = R * rnd.uniform(0.25, 0.55)
        rr = R * rnd.uniform(0.3, 0.5)
        top_z = -R * rnd.uniform(0.05, 0.25)
        parts.append(carrot(math.cos(ang) * off, math.sin(ang) * off * depth_ratio, top_z, rr,
                            depth * rnd.uniform(0.35, 0.7), rnd.uniform(0.8, 1.3), name + f"_c{k + 1}"))
    ob = L.join_objects(parts, name)
    L.voxel_remesh(ob, R * 0.022)

    def disp(co, nrm):
        q = co / R
        u = max(0.0, min(1.0, -co.z / depth))
        if co.z > -0.06 * R and nrm.z > 0.4:
            return co + Vector((0, 0, top_rough * R * L.fbm(Vector((q.x * 2 + seed, q.y * 2, 0)), 3)))
        n_big = L.fbm(Vector((q.x * 1.4 + seed, q.y * 1.4, q.z * 0.9)), 3)
        n_fl = L.ridged(Vector((q.x * 6 + seed, q.y * 6, q.z * 0.6)), 3)
        n_fine = L.fbm(q * 7 + Vector((seed, 0, 0)), 2)
        h = R * (0.08 * n_big + 0.07 * (n_fl - 0.55) + 0.02 * n_fine) * (0.4 + 0.6 * u)
        return co + Vector((nrm.x, nrm.y, min(0.0, nrm.z) * 0.3)) * h

    L.displace_verts(ob, disp)
    if mat_:
        ob.data.materials.append(mat_)
    for pg in ob.data.polygons:
        pg.use_smooth = True
    ob.location = (x, y, z)
    return ob


def outcrop(name, x, y, z, w, h, rnd, mat_=None, coll=None, depth_ratio=0.8, prof=None):
    """Chunky lakeside/near-ground rock, flat-ish top, overhanging fluted sides."""
    return spire(name, x, y, z, h, w, rnd, depth_ratio=depth_ratio, mat_=mat_, strata_amp=0.08,
                 flute=0.08, crown=prof or [(0.0, 1.0), (0.4, 1.02), (0.75, 0.95), (1.0, 0.85)],
                 coll=coll, top_round=0.35)


# ------------------------------------------------------------------ roots / waterfalls
def hanging_roots(bm, rnd, anchor_pts, length=(1.0, 3.0), r0=0.05, sway=0.25):
    """Gravity-drooping root tendrils with forks."""
    for a in anchor_pts:
        Lr = rnd.uniform(*length)
        pts, rr = [], []
        p = Vector(a)
        d = Vector((rnd.uniform(-0.4, 0.4), rnd.uniform(-0.2, 0.2), -1)).normalized()
        n = max(6, int(Lr / 0.12))
        ph = rnd.uniform(0, 6)
        for i in range(n + 1):
            t = i / n
            pts.append(p.copy())
            rr.append(r0 * (1 - t) ** 1.3 + 0.006)
            d = (d + Vector((math.sin(t * 7 + ph) * sway * 0.3, 0, -0.35))).normalized()
            p = p + d * (Lr / n)
        L.flora.tube(bm, pts, rr, ring=5, bark=0.15, seed=ph)
        if rnd.random() < 0.5 and n > 8:
            k = rnd.randint(n // 3, 2 * n // 3)
            hanging_roots(bm, rnd, [pts[k]], (Lr * 0.25, Lr * 0.5), rr[k] * 0.7, sway)


def waterfall_material(name, fog=None):
    m, sb = mat(name)
    p = sb.coord("Object")
    streak = sb.noise(sb.mapv(p, scale=(9.0, 9.0, 0.35)), scale=2.0, detail=6, rough=0.6)
    streak2 = sb.noise(sb.mapv(p, scale=(25.0, 25.0, 0.8)), scale=2.0, detail=3)
    uv = sb.coord("UV")
    u = sb.sep(uv)
    en = sb.noise(sb.mapv(p, scale=(3.0, 3.0, 0.8)), scale=2.0, detail=3)
    ue = sb.m("ADD", u[0], sb.m("MULTIPLY", sb.m("SUBTRACT", en, 0.5), 0.35))
    edge = sb.m("MULTIPLY", sb.mapr(ue, 0.05, 0.3), sb.mapr(ue, 0.95, 0.7))
    fade = sb.mapr(u[1], 1.0, 0.65)  # fade at the bottom into mist (v=1 bottom)
    a = sb.m("MULTIPLY", sb.mapr(sb.m("ADD", streak, sb.m("MULTIPLY", streak2, 0.4)), 0.45, 0.8), edge)
    a = sb.m("MULTIPLY", a, fade)
    a = sb.m("MULTIPLY", sb.m("ADD", a, sb.m("MULTIPLY", edge, 0.15)), 1.0)
    col = sb.mix(sb.mapr(streak, 0.4, 0.8), "#a7a8c8", "#fff2ee")
    sh = sb.bsdf(col, rough=0.35, sss=0.0, emit=col, emit_str=0.12)
    sh = sb.mixsh(sb.m("MINIMUM", a, 1.0), sb.transparent(), sh)
    sb.finish(sh)
    m.blend_method = "HASHED" if hasattr(m, "blend_method") else None
    return m


def waterfall(name, top, width, drop, rnd, mat_=None, spread=0.35, arc=0.5, coll=None):
    """Curved ribbon spilling over an edge: arcs out then falls, widening."""
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    nv = 40
    nu = 6
    rows = []
    for i in range(nv + 1):
        t = i / nv
        # arc forward (towards -y / camera) then drop
        out = arc * (1 - (1 - min(1, t * 4)) ** 2)
        z = -drop * t ** 1.15
        w = width * (1 + spread * t)
        row = []
        for j in range(nu + 1):
            s = j / nu - 0.5
            wob = 0.04 * width * noise.noise(Vector((s * 3, t * 6, 0.5)))
            row.append(bm.verts.new((top.x + s * w + wob, top.y - out, top.z + z)))
        rows.append(row)
    for i in range(nv):
        for j in range(nu):
            f = bm.faces.new((rows[i][j], rows[i][j + 1], rows[i + 1][j + 1], rows[i + 1][j]))
            for lp, (uu, vv) in zip(f.loops, ((j / nu, i / nv), ((j + 1) / nu, i / nv),
                                              ((j + 1) / nu, (i + 1) / nv), (j / nu, (i + 1) / nv))):
                lp[uvl].uv = (uu, vv)
    return L.bm_to_obj(name, bm, mat_, smooth=True, coll=coll)
