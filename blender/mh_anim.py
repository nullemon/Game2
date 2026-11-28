"""Skinned + animated characters for the game (our own code; reads only MakeHuman DATA via mh.py).

How it works
  * The character is built and posed exactly as before (mh.py, numpy rig in MakeHuman space, dual-
    quaternion skinning). That posed shape is the BIND pose: the mesh is baked (vertex colours) and
    exported in it, and the Blender armature's rest pose is the same pose. So the baked light matches
    the bind pose and every clip is a (small) delta from it.
  * Clips are functions clip(rig, t) that set the numpy rig (rotations rig.R + body translation rig.T,
    IK helpers below). They are sampled at FPS and written as Blender actions (one NLA track each),
    exported by the glTF exporter as named animations.
  * Space: MH (dm, +Z forward, +X = the character's left) -> game (m, facing -Z) -> Blender (Z up).

Bone frames (Blender rolls): Y runs along the bone and local +X = the character's LEFT for every bone
that is not itself sideways (clavicles: Z forward). So rotating `head` about local +X nods it DOWN
(chin to chest), and rotating `jaw` about local +X OPENS the mouth (chin down/back); `head` about local
+Y turns it toward the character's left.
"""
import os, math, json
import numpy as np
import mh
from mh import rotm, nrm, frame, two_bone

FPS = 30
Q = np.array([[-1., 0, 0], [0, 0, 1], [0, 1, 0]])      # MH axes -> Blender axes (with the 0.1 scale)


# ------------------------------------------------------------------ spaces

class Space:
    """MH (dm) -> armature-local Blender metres. off_game: the game offset passed to mh.to_game
    (incl. the node position); node: the node (armature object) position in game coords."""

    def __init__(self, off_game, node):
        self.off = np.asarray(off_game, float)
        self.node = np.asarray(node, float)
        g = self.off - self.node
        self.o = np.array([g[0], -g[2], g[1]])
        self.K = np.eye(4)
        self.K[:3, :3] = .1 * Q
        self.K[:3, 3] = self.o
        self.Ki = np.linalg.inv(self.K)

    def p(self, v):
        """MH points (N,3) or (3,) -> armature-local blender coords"""
        v = np.asarray(v, float)
        return v @ (.1 * Q).T + self.o

    def mat(self, E):
        """MH affine delta (4x4) -> armature-space affine delta"""
        return self.K @ E @ self.Ki


def snapshot(rig):
    return {k: v.copy() for k, v in rig.R.items()}, rig.T.copy()


def restore(rig, snap):
    R, T = snap
    rig.R = {k: v.copy() for k, v in R.items()}
    rig.T = T.copy()
    rig.fk()


# ------------------------------------------------------------------ pose helpers (MH space, posed)

def wrot(rig, bone, axis, ang):
    """rotate a bone (and its children) about its head by `ang` around a WORLD axis"""
    if abs(ang) < 1e-9:
        return
    rig.fk()
    rig.set_world(bone, rotm(axis, ang) @ rig.grot(bone))


def chest_axes(rig, bone='spine_03'):
    """(lateral(+x = left), up, forward) of a posed bone frame (rest axes carried by the bone)"""
    R = rig.grot(bone)
    return R @ [1, 0, 0], R @ [0, 1, 0], R @ [0, 0, 1]


def ik_leg(rig, s, ankle, foot_R, maxext=.999):
    """leg s ('l'/'r'): ankle (posed MH) reached with the knee forward; foot world rotation foot_R"""
    rig.fk()
    H0, K0, A0 = rig.head['thigh_' + s], rig.head['calf_' + s], rig.head['foot_' + s]
    a, b = np.linalg.norm(K0 - H0), np.linalg.norm(A0 - K0)
    hip = rig.gpos('thigh_' + s)
    lat, up, fw = chest_axes(rig, 'pelvis')
    fwf = foot_R @ np.array([0, 0, 1.])
    pole = nrm(fw + fwf)
    knee, ank = two_bone(hip, ankle, a, b, pole, maxext)
    au0, af0 = K0 - H0, A0 - K0
    au1, af1 = knee - hip, ank - knee
    latf = nrm(np.cross([0, 1, 0], fwf))          # foot's lateral (x when facing +z)
    h0 = np.array([1., 0, 0])
    c = np.cross(au1, af1)
    h1 = nrm(c + latf * np.linalg.norm(au1) * np.linalg.norm(af1) * .06)
    rig.set_world('thigh_' + s, frame(au1, h1) @ frame(au0, h0).T)
    rig.set_world('calf_' + s, frame(af1, h1) @ frame(af0, h0).T)
    rig.set_world('foot_' + s, foot_R)
    return np.linalg.norm(ank - ankle)


class ArmPose:
    """an arm target relative to the shoulder, in the chest frame (so it follows the torso)."""

    def __init__(self, rel, hd, pn, pole, curls=None):
        self.rel, self.hd, self.pn, self.pole = (np.asarray(x, float) for x in (rel, hd, pn, pole))
        self.curls = curls or {}

    @staticmethod
    def capture(rig, s, pole, chest='spine_03'):
        rig.fk()
        Rc = rig.grot(chest)
        sh = rig.gpos('upperarm_' + s)
        wr = rig.gpos('hand_' + s)
        _, hd0, pn0 = mh.hand_rest(rig, s)
        Rh = rig.grot('hand_' + s)
        curls = {}
        for f in mh.FINGERS:
            curls[f] = [rig.R[f'{f}_0{k}_{s}'].copy() for k in (1, 2, 3)]
        return ArmPose(Rc.T @ (wr - sh), Rc.T @ (Rh @ hd0), Rc.T @ (Rh @ pn0), Rc.T @ np.asarray(pole, float), curls)

    def offset(self, d=None, rot=None, curls=None, pole=None):
        """copy with rel += d (chest frame dm), hand frame rotated by rot (3x3 chest frame)"""
        a = ArmPose(self.rel + (0 if d is None else np.asarray(d, float)), self.hd, self.pn, self.pole if pole is None else pole, dict(self.curls))
        if rot is not None:
            a.hd, a.pn = rot @ a.hd, rot @ a.pn
        if curls:
            a.curls.update(curls)
        return a


def blend_arm(a, b, w):
    """interpolate two ArmPoses (w 0..1)"""
    hd = nrm(a.hd * (1 - w) + b.hd * w)
    pn = a.pn * (1 - w) + b.pn * w
    pn = nrm(pn - hd * pn.dot(hd))
    curls = {}
    for f in a.curls:
        if f in b.curls:
            curls[f] = [slerp_m(x, y, w) for x, y in zip(a.curls[f], b.curls[f])]
        else:
            curls[f] = a.curls[f]
    return ArmPose(a.rel * (1 - w) + b.rel * w, hd, pn, nrm(a.pole * (1 - w) + b.pole * w), curls)


def apply_arm(rig, s, A, chest='spine_03', twist_share=.6):
    rig.fk()
    Rc = rig.grot(chest)
    sh = rig.gpos('upperarm_' + s)
    for f, Rs in A.curls.items():
        for k, R in enumerate(Rs):
            rig.R[f'{f}_0{k + 1}_{s}'] = R.copy() if not callable(R) else R
    mh.ik_arm(rig, s, sh + Rc @ A.rel, Rc @ A.pole, Rc @ A.hd, Rc @ A.pn, twist_share=twist_share)
    rig.fk()


def curl_R(rig, s, finger, angles, spread=0.0):
    """rest-frame rotations of a finger curl (as mh.curl) without applying them"""
    _, hd0, pn0 = mh.hand_rest(rig, s)
    out = []
    for k, ang in enumerate(angles):
        b = f'{finger}_0{k + 1}_{s}'
        d = nrm(rig.tail[b] - rig.head[b])
        ax = nrm(np.cross(d, pn0))
        R = rotm(ax, ang)
        if k == 0 and spread:
            R = rotm(pn0, spread) @ R
        out.append(R)
    return out


def mat2q(m):
    return mh.mat2quat(m)


def q2mat(q):
    w, x, y, z = q / np.linalg.norm(q)
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def slerp_m(A, B, w):
    qa, qb = mat2q(A), mat2q(B)
    if np.dot(qa, qb) < 0:
        qb = -qb
    d = np.dot(qa, qb)
    if d > .9995:
        q = qa * (1 - w) + qb * w
    else:
        th = math.acos(min(1, d))
        q = (math.sin((1 - w) * th) * qa + math.sin(w * th) * qb) / math.sin(th)
    return q2mat(q)


# ------------------------------------------------------------------ curves

def ss(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


def ease(t, t0, t1):
    return ss((t - t0) / (t1 - t0)) if t1 > t0 else float(t >= t1)


def keys(t, ks, loop=None):
    """smooth (cosine-eased) interpolation of [(time, value), ...]; values may be numbers or arrays.
    loop: period (the first key is repeated at t0+period)."""
    if loop:
        t = (t - ks[0][0]) % loop + ks[0][0]
        ks = list(ks) + [(ks[0][0] + loop, ks[0][1])]
    if t <= ks[0][0]:
        return np.asarray(ks[0][1], float) if not np.isscalar(ks[0][1]) else ks[0][1]
    for (ta, va), (tb, vb) in zip(ks[:-1], ks[1:]):
        if t <= tb:
            w = ss((t - ta) / (tb - ta)) if tb > ta else 1
            if np.isscalar(va):
                return va + (vb - va) * w
            return np.asarray(va, float) + (np.asarray(vb, float) - np.asarray(va, float)) * w
    return ks[-1][1]


def cat_keys(t, ks, loop):
    """Catmull-Rom (C1, through the keys) periodic interpolation of scalar/array keys"""
    n = len(ks)
    tt = (t - ks[0][0]) % loop + ks[0][0]
    T = [k[0] for k in ks] + [ks[0][0] + loop]
    V = [np.asarray(k[1], float) for k in ks]
    for i in range(n):
        if tt <= T[i + 1]:
            p0, p1, p2, p3 = V[(i - 1) % n], V[i], V[(i + 1) % n], V[(i + 2) % n]
            u = (tt - T[i]) / (T[i + 1] - T[i])
            return .5 * ((2 * p1) + (-p0 + p2) * u + (2 * p0 - 5 * p1 + 4 * p2 - p3) * u * u + (-p0 + 3 * p1 - 3 * p2 + p3) * u ** 3)
    return V[0]


def noise1(t, seed, freq=1.0, octaves=2):
    """smooth 1D value noise in -1..1"""
    out, amp, tot = 0.0, 1.0, 0.0
    for o in range(octaves):
        x = t * freq * (2 ** o) + seed * 17.13 + o * 3.7
        i = math.floor(x)
        f = x - i
        h = lambda n: (math.sin(n * 127.1 + seed * 311.7) * 43758.5453) % 1.0
        a, b = h(i), h(i + 1)
        out += (a + (b - a) * (f * f * (3 - 2 * f)) - .5) * 2 * amp
        tot += amp
        amp *= .5
    return out / tot


def loop_noise(t, period, seed, freq=1.0):
    """periodic smooth noise (cross-faded so the clip loops seamlessly)"""
    w = t / period
    return noise1(t, seed, freq) * (1 - w) + noise1(t - period, seed, freq) * w


# ------------------------------------------------------------------ Blender: armature, weights, clips

def bone_names(rig, extra=()):
    return list(rig.order) + [e[0] for e in extra]


def build_armature(name, rig, sp, extra=()):
    """armature object `name` at the node position, rest = the rig's CURRENT (bind) pose.
    extra: [(bone, parent, head_mh, tail_mh)] extra bones in posed MH space (e.g. the phone)."""
    import bpy, bl
    from mathutils import Vector
    D = rig.fk()
    arm = bpy.data.armatures.new(name + '_rig')
    ob = bpy.data.objects.new(name, arm)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = bl.gv(*sp.node)
    bpy.context.view_layer.objects.active = ob
    for o in bpy.context.selected_objects:
        o.select_set(False)
    ob.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    eb = {}
    fwd = Vector(sp.p(np.array([0, 0, 1.])) - sp.p(np.zeros(3))).normalized()
    upv = Vector(sp.p(np.array([0, 1., 0])) - sp.p(np.zeros(3))).normalized()
    latv = Vector(sp.p(np.array([1., 0, 0])) - sp.p(np.zeros(3))).normalized()     # character's left
    items = []
    for n in rig.order:
        Dn = D[n]
        h = Dn[:3, :3] @ rig.head[n] + Dn[:3, 3]
        t = Dn[:3, :3] @ rig.tail[n] + Dn[:3, 3]
        if np.linalg.norm(t - h) < 1e-3:
            t = h + Dn[:3, :3] @ np.array([0, .3, 0])
        items.append((n, rig.parent[n], h, t))
    items += list(extra)
    for n, p, h, t in items:
        b = arm.edit_bones.new(n)
        b.head = Vector(sp.p(h))
        b.tail = Vector(sp.p(t))
        d = (b.tail - b.head).normalized()
        if abs(d.dot(latv)) < .7:
            b.align_roll(latv.cross(d))           # local X = the character's left (see module doc)
        else:
            b.align_roll(fwd if abs(d.dot(fwd)) < .7 else upv)
        b.use_deform = True
        eb[n] = b
    for n, p, h, t in items:
        if p:
            eb[n].parent = eb[p]
            eb[n].use_connect = False
    bpy.ops.object.mode_set(mode='OBJECT')
    for pb in ob.pose.bones:
        pb.rotation_mode = 'QUATERNION'
    ob['dyn'] = name
    return ob


def set_weights(ob, W, names, nmax=4):
    """vertex groups from weights W (N, B); keeps the nmax largest per vertex, normalised"""
    W = np.asarray(W, np.float32).copy()
    if W.shape[1] > nmax:
        idx = np.argsort(-W, 1)[:, nmax:]
        np.put_along_axis(W, idx, 0, 1)
    W[W < .01] = 0
    s = W.sum(1, keepdims=True)
    s[s == 0] = 1
    W /= s
    for bi, n in enumerate(names[:W.shape[1]]):
        col = W[:, bi]
        nz = np.nonzero(col)[0]
        if not len(nz):
            continue
        vg = ob.vertex_groups.get(n) or ob.vertex_groups.new(name=n)
        q = np.round(col[nz] * 200) / 200
        for val in np.unique(q):
            sel = nz[q == val]
            vg.add(sel.tolist(), float(val), 'REPLACE')


def pad_W(W, nb):
    W = np.asarray(W, np.float32)
    if W.shape[1] < nb:
        W = np.concatenate([W, np.zeros((len(W), nb - W.shape[1]), np.float32)], 1)
    return W


def onehot_W(n, names, bone):
    W = np.zeros((n, len(names)), np.float32)
    W[:, names.index(bone)] = 1
    return W


def near_W(src_v, src_W, pts, k=6, mask=None):
    """weights for pts from the nearest source vertices (game or MH coords, both consistent)"""
    from mathutils.kdtree import KDTree
    if mask is not None:
        src_v, src_W = src_v[mask], src_W[mask]
    kd = KDTree(len(src_v))
    for i, p in enumerate(src_v):
        kd.insert(p, i)
    kd.balance()
    W = np.zeros((len(pts), src_W.shape[1]), np.float32)
    for i, p in enumerate(pts):
        res = kd.find_n(p, k)
        ws = np.array([1 / (d + .005) for _, _, d in res])
        W[i] = (src_W[[j for _, j, _ in res]] * ws[:, None]).sum(0) / ws.sum()
    return W


def obj_verts_game(ob):
    """object vertices in GAME coords (world)"""
    me = ob.data
    v = np.zeros(len(me.vertices) * 3)
    me.vertices.foreach_get('co', v)
    v = v.reshape(-1, 3)
    M = np.array(ob.matrix_world)
    v = v @ M[:3, :3].T + M[:3, 3]
    return np.stack([v[:, 0], v[:, 2], -v[:, 1]], 1)


def finish_mesh(objs, name, arm, kind='vc'):
    """join weighted objects into one mesh, origin at the armature (node) position"""
    import bl
    from mathutils import Matrix
    ob = bl.join(objs, name)
    me = ob.data
    me.transform(ob.matrix_world)
    ob.matrix_world = Matrix()
    me.transform(Matrix.Translation(-arm.location))
    ob.location = arm.location
    ob['kind'] = kind
    ob['lm'] = 'main'
    return ob


def attach(mesh_ob, arm):
    """parent a mesh to the armature (identity offset) and add the Armature modifier"""
    from mathutils import Matrix
    mesh_ob.parent = arm
    mesh_ob.matrix_parent_inverse = Matrix()
    mesh_ob.matrix_basis = Matrix()
    md = mesh_ob.modifiers.new('Armature', 'ARMATURE')
    md.object = arm
    md.use_deform_preserve_volume = False


class Clip:
    def __init__(self, name, dur, fn, loop=True, extra=None):
        """fn(rig, t) poses the rig. extra(t) -> {bone: scale} for extra bones"""
        self.name, self.dur, self.fn, self.loop, self.extra = name, dur, fn, loop, extra


def bake_clips(arm, rig, sp, bind, clips, extra_bones=(), root_loc=('Root',)):
    """sample the clips into actions (one NLA track each) on the armature object."""
    import bpy
    restore(rig, bind)
    Dbind = {k: v.copy() for k, v in rig.fk().items()}
    Dinv = {k: np.linalg.inv(v) for k, v in Dbind.items()}
    names = []

    def _visit(b):
        names.append(b.name)
        for c in b.children:
            _visit(c)
    for b in arm.data.bones:
        if b.parent is None:
            _visit(b)
    Mrest = {b.name: np.array(b.matrix_local) for b in arm.data.bones}
    par = {b.name: (b.parent.name if b.parent else None) for b in arm.data.bones}
    Lrest_inv = {n: np.linalg.inv(np.linalg.inv(Mrest[par[n]]) @ Mrest[n]) if par[n] else np.linalg.inv(Mrest[n]) for n in names}
    extra_names = {e[0] for e in extra_bones}
    ad = arm.animation_data_create()
    report = {}
    for c in clips:
        nf = int(round(c.dur * FPS))
        frames = list(range(nf + 1))
        data = {n: dict(q=[], l=[], s=[]) for n in names}
        for f in frames:
            t = f / FPS
            if c.loop and f == nf:
                t = 0.0           # exact loop closure
            restore(rig, bind)
            c.fn(rig, min(t, c.dur))
            D = rig.fk()
            P = {}
            ex = c.extra(t, rig) if c.extra else {}
            for n in names:
                if n in extra_names:
                    pp = par[n]
                    spec = ex.get(n, 1.0)
                    if not isinstance(spec, dict):
                        spec = dict(s=spec)
                    sc = spec.get('s', 1.0)
                    carried = P[pp] @ (np.linalg.inv(Mrest[pp]) @ Mrest[n])
                    Pn = carried
                    if 'aim_mh' in spec:
                        yc = nrm(carried[:3, 1])
                        aim = nrm(Q @ np.asarray(spec['aim_mh'], float))
                        fo = spec.get('follow', 0.0)          # 0 = fully aimed, 1 = carried by the parent
                        aim = nrm(aim * (1 - fo) + yc * fo)
                        Rm = np.eye(4)
                        Rm[:3, :3] = mh.align(yc, aim)
                        Th = np.eye(4)
                        Th[:3, 3] = carried[:3, 3]
                        Pn = Th @ Rm @ np.linalg.inv(Th) @ carried
                    P[n] = Pn @ np.diag([sc, sc, sc, 1.0])
                    B = Lrest_inv[n] @ np.linalg.inv(P[pp]) @ Pn
                    q = mat2q(B[:3, :3])
                    if data[n]['q'] and np.dot(q, data[n]['q'][-1]) < 0:
                        q = -q
                    data[n]['q'].append(q)
                    data[n]['l'].append(np.zeros(3))
                    data[n]['s'].append(np.array([sc, sc, sc]))
                    continue
                E = sp.mat(D[n] @ Dinv[n])
                P[n] = E @ Mrest[n]
                pp = par[n]
                B = Lrest_inv[n] @ (np.linalg.inv(P[pp]) @ P[n] if pp else P[n])
                q = mat2q(B[:3, :3])
                if data[n]['q'] and np.dot(q, data[n]['q'][-1]) < 0:
                    q = -q
                data[n]['q'].append(q)
                data[n]['l'].append(B[:3, 3].copy())
                data[n]['s'].append(np.ones(3))
        drift = max(np.abs(np.array(data[n]['l'])).max() for n in names if n not in root_loc)
        if drift > 1e-3:
            print(f'[anim] WARNING {c.name}: non-root bone translation {drift:.4f} m (dropped)', flush=True)
        act = bpy.data.actions.new(c.name)
        act.use_fake_user = True
        ad.action = act
        xs = np.array(frames, np.float32)
        for n in names:
            pb = f'pose.bones["{n}"]'
            qs = np.array(data[n]['q'])
            chans = [('rotation_quaternion', qs, 4)]
            if n in root_loc:
                chans.append(('location', np.array(data[n]['l']), 3))
            if n in extra_names:
                chans.append(('scale', np.array(data[n]['s']), 3))
            for path, arr, k in chans:
                for i in range(k):
                    fc = act.fcurve_ensure_for_datablock(arm, f'{pb}.{path}', index=i)
                    fc.keyframe_points.add(len(xs))
                    co = np.stack([xs, arr[:, i].astype(np.float32)], 1).ravel()
                    fc.keyframe_points.foreach_set('co', co)
                    fc.keyframe_points.foreach_set('interpolation', [1] * len(xs))   # LINEAR
                    fc.update()
        tr = ad.nla_tracks.new()
        tr.name = c.name
        st = tr.strips.new(c.name, 0, act)
        tr.mute = True
        ad.action = None
        report[c.name] = round(nf / FPS, 3)
        print(f'[anim] {arm.name}: {c.name} {nf} frames ({nf / FPS:.2f} s)', flush=True)
    restore(rig, bind)
    return report


def play(arm, clip_name, frame):
    """pose the armature to a clip frame (for previews)"""
    import bpy
    ad = arm.animation_data
    act = bpy.data.actions[clip_name]
    ad.action = act
    try:
        if ad.action_slot is None and len(act.slots):
            ad.action_slot = act.slots[0]
    except Exception:
        pass
    for tr in ad.nla_tracks:
        tr.mute = True
    bpy.context.scene.frame_set(int(frame))


def rest(arm):
    import bpy
    if arm.animation_data:
        arm.animation_data.action = None
    for pb in arm.pose.bones:
        pb.rotation_quaternion = (1, 0, 0, 0)
        pb.location = (0, 0, 0)
        pb.scale = (1, 1, 1)
    bpy.context.view_layer.update()


# ------------------------------------------------------------------ bake + export

def bake_vc(meshes, samples=None):
    """Cycles diffuse bake to vertex colours (rest/bind pose), scaled like bl.bake_and_export."""
    import bpy, bl
    sc = bpy.context.scene
    if samples:
        sc.cycles.samples = samples
    if bl.QUICK:
        sc.cycles.samples = min(sc.cycles.samples, 16)
    sc.render.bake.use_pass_direct = True
    sc.render.bake.use_pass_indirect = True
    sc.render.bake.use_pass_color = False
    sc.cycles.bake_type = 'DIFFUSE'
    for o in meshes:
        me = o.data
        ca = me.color_attributes.get('Col') or me.color_attributes.new('Col', 'FLOAT_COLOR', 'CORNER')
        me.color_attributes.active_color = ca
    bl._select(meshes)
    print(f'[bake] vertex colours: {[o.name for o in meshes]} {sc.cycles.samples} spp', flush=True)
    bpy.ops.object.bake(type='DIFFUSE', target='VERTEX_COLORS', use_clear=True)
    for o in meshes:
        ca = o.data.color_attributes['Col']
        arr = np.zeros(len(ca.data) * 4, np.float32)
        ca.data.foreach_get('color', arr)
        arr = arr.reshape(-1, 4)
        arr[:, :3] = np.clip(arr[:, :3] / bl.VC_SCALE, 0, 1)
        arr[:, 3] = 1
        ca.data.foreach_set('color', arr.ravel())


def export(scene, tier, arms, extra_manifest=None):
    """export the armatures (+ their meshes, skins, clips). LIGHT -> <scene>.glb (lightened: no normals,
    textures <= 512) + <scene>.json; HD -> <scene>_hd.glb (normals kept)."""
    import bpy, bl, glbtool
    G = bl.GAME_DIR
    os.makedirs(G, exist_ok=True)
    objs = []
    for a in arms:
        rest(a)
        objs.append(a)
        objs += [c for c in a.children if c.type == 'MESH']
    for o in objs:
        if o.type == 'MESH':
            vc_to_point(o)
    bl._select(objs)
    tmp = os.path.join(G, f'{scene}_tmp_{tier}.glb')
    kw = dict(filepath=tmp, export_format='GLB', use_selection=True, export_extras=True,
              export_normals=True, export_tangents=False, export_apply=False, export_texcoords=True,
              export_materials='EXPORT', export_image_format='JPEG', export_yup=True, export_cameras=False,
              export_lights=False, export_skins=True, export_influence_nb=4, export_animations=True,
              export_animation_mode='ACTIONS', export_force_sampling=True, export_optimize_animation_size=True,
              export_def_bones=False, export_leaf_bone=False, export_rest_position_armature=True,
              export_morph=False)
    try:
        bpy.ops.export_scene.gltf(**kw, export_vertex_color='ACTIVE', export_all_vertex_colors=False)
    except TypeError:
        bpy.ops.export_scene.gltf(**kw)
    if tier == 'light':
        dst = os.path.join(G, f'{scene}.glb')
        glbtool.lighten(tmp, dst, bl.LIGHT_TEX)
        os.remove(tmp)
        man = {'scene': scene, 'lm_scale': bl.LM_SCALE, 'vc_scale': bl.VC_SCALE, 'lightmaps': {}, 'hd': f'{scene}_hd.glb'}
        if extra_manifest:
            man.update(extra_manifest)
        with open(os.path.join(G, f'{scene}.json'), 'w') as f:
            json.dump(man, f, indent=1)
    else:
        dst = os.path.join(G, f'{scene}_hd.glb')
        os.replace(tmp, dst)
    print(f'[export] {dst} ({os.path.getsize(dst) // 1024} KB)', flush=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(bl.WORK, f'{scene}_{tier}.blend'))
    return dst


def vc_to_point(o):
    """per-corner baked colours -> per-vertex (averaged): avoids splitting every vertex at export"""
    me = o.data
    ca = me.color_attributes.get('Col')
    if ca is None or ca.domain == 'POINT':
        return
    c = np.zeros(len(ca.data) * 4, np.float32)
    ca.data.foreach_get('color', c)
    c = c.reshape(-1, 4)
    li = np.zeros(len(me.loops), np.int64)
    me.loops.foreach_get('vertex_index', li)
    acc = np.zeros((len(me.vertices), 4), np.float64)
    np.add.at(acc, li, c)
    cnt = np.bincount(li, minlength=len(me.vertices))[:, None]
    acc = (acc / np.maximum(cnt, 1)).astype(np.float32)
    me.color_attributes.remove(ca)
    na = me.color_attributes.new('Col', 'FLOAT_COLOR', 'POINT')
    na.data.foreach_set('color', acc.ravel())
    me.color_attributes.active_color = na
    try:
        me.color_attributes.render_color_index = me.color_attributes.active_color_index
    except Exception:
        pass


def glb_stats(path):
    import glbtool
    js, _ = glbtool.read_glb(path)
    tris = 0
    for m in js['meshes']:
        for p in m['primitives']:
            if 'indices' in p:
                tris += js['accessors'][p['indices']]['count'] // 3
    anims = {}
    for a in js.get('animations', []):
        mx = 0
        for s in a['samplers']:
            mx = max(mx, js['accessors'][s['input']].get('max', [0])[0])
        anims[a['name']] = round(mx, 3)
    joints = [len(s['joints']) for s in js.get('skins', [])]
    imgs = len(js.get('images', []))
    return dict(tris=tris, anims=anims, joints=joints, images=imgs, kb=os.path.getsize(path) // 1024)


# ------------------------------------------------------------------ preview renders

def clip_strip(path, arm, clip, nframes, eye, look, hide=(), res=(240, 380), samples=10, lens=35, label=True):
    """render nframes evenly over a clip and paste them side by side"""
    import bpy, bl
    from PIL import Image, ImageDraw
    act = bpy.data.actions[clip]
    f0, f1 = act.frame_range
    tmpd = os.path.join(bl.WORK, 'tmp_strip')
    os.makedirs(tmpd, exist_ok=True)
    ims = []
    for i in range(nframes):
        f = round(f0 + (f1 - f0) * i / max(1, nframes - (1 if clip_loops(clip) else 1)))
        f = min(f, int(f1))
        play(arm, clip, f)
        p = os.path.join(tmpd, f'{clip}_{i}.png')
        mh.qa_render(p, eye, look, hide=hide, lens=lens, res=res, samples=samples)
        im = Image.open(p).convert('RGB')
        if label:
            d = ImageDraw.Draw(im)
            d.text((6, 6), f'{clip} f{f} {f / FPS:.2f}s', fill=(255, 255, 255))
        ims.append(im)
    W = sum(i.width for i in ims)
    out = Image.new('RGB', (W, ims[0].height))
    x = 0
    for im in ims:
        out.paste(im, (x, 0))
        x += im.width
    out.save(path)
    rest(arm)
    return path


def clip_loops(name):
    return True


# ================================================================== standing characters (dad, watcher)

def arm_keys(t, ks, loop=None):
    """eased interpolation of [(time, ArmPose), ...]"""
    if loop:
        t = (t - ks[0][0]) % loop + ks[0][0]
        ks = list(ks) + [(ks[0][0] + loop, ks[0][1])]
    if t <= ks[0][0]:
        return ks[0][1]
    for (ta, a), (tb, b) in zip(ks[:-1], ks[1:]):
        if t <= tb:
            return blend_arm(a, b, ss((t - ta) / (tb - ta)) if tb > ta else 1)
    return ks[-1][1]


class Stand:
    """bind-pose references of a standing character for clips (feet planted by leg IK)."""

    def __init__(self, P):
        rig = P.rig
        rig.fk()
        self.rig = rig
        self.ank = {s: rig.gpos('foot_' + s).copy() for s in 'lr'}
        self.footR = {s: rig.grot('foot_' + s).copy() for s in 'lr'}
        self.ballR = {s: rig.grot('ball_' + s).copy() for s in 'lr'}
        self.headR = rig.grot('head').copy()
        self.neckR = rig.grot('neck_01').copy()
        body = P.pieces[0].asset
        pos = rig.skin(body.v, body.W)
        self.ground = None
        self.heel, self.ballp = {}, {}
        for s in 'lr':
            w = body.W[:, [rig.bi['foot_' + s], rig.bi['ball_' + s]]].sum(1)
            fv = pos[w > .5]
            g = fv[:, 1].min()
            self.ground = g if self.ground is None else min(self.ground, g)
            low = fv[fv[:, 1] < g + .25]
            self.heel[s] = np.array([self.ank[s][0], g, low[:, 2].min() + .15])
            bp = rig.gpos('ball_' + s)
            self.ballp[s] = np.array([bp[0], g, bp[2]])

    def legs(self, rig, ank=None, footR=None, ballR=None):
        err = 0
        for s in 'lr':
            a = self.ank[s] if ank is None or s not in ank else ank[s]
            fr = self.footR[s] if footR is None or s not in footR else footR[s]
            err = max(err, ik_leg(rig, s, a, fr))
            if ballR is not None and s in ballR:
                rig.set_world('ball_' + s, ballR[s])
        return err

    def foot_at(self, s, track_z, phi, lift=0.0, dx=0.0, yaw=0.0):
        """foot placement for walking: heel ground track z (dm, rel. to bind heel), pitch phi (+ toe up,
        pivot heel; - heel up, pivot ball), extra lift. -> (ankle, foot world R, ball world R)"""
        Ry = rotm((0, 1, 0), yaw)
        lat = Ry @ np.array([1., 0, 0])
        R = rotm(lat, -phi) @ Ry
        sh = np.array([dx, 0, track_z])
        heel, ball, ank = self.heel[s] + sh, self.ballp[s] + sh, self.ank[s] + sh
        piv = heel if phi >= 0 else ball
        # yaw about the bind heel, then pitch about the pivot
        c = heel
        ank_y = c + Ry @ (ank - c)
        piv_y = c + Ry @ (piv - c)
        ank_p = piv_y + rotm(lat, -phi) @ (ank_y - piv_y)
        ank_p = ank_p + np.array([0, lift, 0])
        fR = R @ self.footR[s]
        bR = (Ry @ self.ballR[s]) if phi < 0 else fR @ np.linalg.inv(self.footR[s]) @ self.ballR[s]
        return ank_p, fR, bR


def hermite(p0, p1, m0, m1, u):
    u2, u3 = u * u, u * u * u
    return (2 * u3 - 3 * u2 + 1) * p0 + (u3 - 2 * u2 + u) * m0 + (-2 * u3 + 3 * u2) * p1 + (u3 - u2) * m1


def walk_feet(st, p, stride, stance=.6, step_w=1.0, lift=.9, heel_up=.45, toe_up=.25, jerk=None):
    """foot targets for a walk cycle phase p (0..1, left heel strike at 0), stride = cycle length (dm).
    returns dicts ank, footR, ballR + per-foot info"""
    ank, fR, bR = {}, {}, {}
    for s, ph0 in (('l', 0.0), ('r', .5)):
        q = (p - ph0) % 1.0
        dx = (st.ank[s][0]) * (step_w - 1)
        z0, z1 = stride * stance / 2, -stride * stance / 2
        if q < stance:
            z = z0 + (z1 - z0) * q / stance
            if q < .08:
                phi = toe_up * (1 - ss(q / .08))
            elif q < stance - .22:
                phi = 0.0
            else:
                phi = -heel_up * ss((q - (stance - .22)) / .22)
            lf = 0.0
        else:
            u = (q - stance) / (1 - stance)
            v = (z1 - z0) / stance                       # ground speed per phase unit (negative)
            z = hermite(z1, z0, v * (1 - stance) * .6, v * (1 - stance), u)
            if u < .5:
                phi = -heel_up * (1 - ss(u / .5)) - .15 * math.sin(math.pi * u)
            else:
                phi = toe_up * ss((u - .5) / .5) - .15 * math.sin(math.pi * u)
            lf = lift * math.sin(math.pi * u) ** .8 * (1 - .35 * u)
        a, f, b = st.foot_at(s, z, phi, lf, dx)
        ank[s], fR[s], bR[s] = a, f, b
    return ank, fR, bR


# ------------------------------------------------------------------ bake with a 'limbs free' pose for the arms

ARM_GROUPS = ('upperarm', 'lowerarm', 'hand', 'thumb', 'index', 'middle', 'ring', 'pinky')


def _read_vc(o):
    ca = o.data.color_attributes['Col']
    a = np.zeros(len(ca.data) * 4, np.float32)
    ca.data.foreach_get('color', a)
    return a.reshape(-1, 4)


def _arm_w(o):
    """per-loop arm weight of a mesh object (sum of the arm vertex groups)"""
    me = o.data
    idx = {vg.index for vg in o.vertex_groups if vg.name.split('_0')[0].rsplit('_', 1)[0] in ARM_GROUPS
           or vg.name.rsplit('_', 1)[0] in ARM_GROUPS}
    vw = np.zeros(len(me.vertices), np.float32)
    for v in me.vertices:
        for g in v.groups:
            if g.group in idx:
                vw[v.index] += g.weight
    li = np.zeros(len(me.loops), np.int64)
    me.loops.foreach_get('vertex_index', li)
    return np.clip(vw[li], 0, 1)


def pose_arms_out(arm, angle=.55, sides=('l', 'r'), elbow=.25):
    """pose the armature with the arms lifted sideways (away from the body), for baking"""
    import bpy
    from mathutils import Matrix, Vector
    rest(arm)
    bpy.context.view_layer.update()
    fwd = Vector((0, 1, 0))     # character forward in Blender coords (game -Z)
    cx = arm.pose.bones['spine_03'].head.x
    for s in sides:
        pb = arm.pose.bones['upperarm_' + s]
        h = pb.head.copy()
        best = None
        for sg in (1, -1):
            R = Matrix.Translation(h) @ Matrix.Rotation(sg * angle, 4, fwd) @ Matrix.Translation(-h)
            d = abs((R @ pb.tail).x - cx)
            if best is None or d > best[0]:
                best = (d, R)
        pb.matrix = best[1] @ pb.matrix
        bpy.context.view_layer.update()
        pl = arm.pose.bones['lowerarm_' + s]
        h = pl.head.copy()
        lat = (pl.tail - pl.head).cross(fwd).normalized()
        best = None
        for sg in (1, -1):
            R = Matrix.Translation(h) @ Matrix.Rotation(sg * elbow, 4, lat) @ Matrix.Translation(-h)
            d = (R @ pl.tail).y
            if best is None or d > best[0]:
                best = (d, R)
        pl.matrix = best[1] @ pl.matrix
        bpy.context.view_layer.update()


def bake_vc_two(meshes, arm, samples=None, angle=.55, flat=.45):
    """bake vertex colours in the bind pose, and again with the arms lifted away from the body; the
    arms take the second bake (no torso occlusion baked into the inner arms, which the clips expose)."""
    bake_vc(meshes, samples)
    c_bind = {o.name: _read_vc(o) for o in meshes}
    pose_arms_out(arm, angle)
    bake_vc(meshes, samples)
    c_out = {o.name: _read_vc(o) for o in meshes}
    rest(arm)
    for o in meshes:
        w = _arm_w(o)[:, None]
        a, b = c_bind[o.name], c_out[o.name]
        m = np.maximum(a, b * .92)
        sel = w[:, 0] > .5
        if sel.any():
            # limbs move through the light at runtime: soften their baked direction (toward a bright-ish average)
            ref = np.percentile(m[sel, :3], 70, axis=0)
            m[:, :3] = m[:, :3] * (1 - flat) + ref * flat
        c = a * (1 - w) + m * w
        c[:, 3] = 1
        o.data.color_attributes['Col'].data.foreach_set('color', c.ravel())


# ------------------------------------------------------------------ body-language helpers

X_, Y_, Z_ = np.eye(3)


def breathe(rig, t, period, amp=1.0):
    b = math.sin(2 * math.pi * t / period)
    lat, up, fw = chest_axes(rig, 'spine_02')
    wrot(rig, 'spine_03', lat, -.018 * amp * b)
    wrot(rig, 'clavicle_l', fw, .022 * amp * (b + 1) / 2)
    wrot(rig, 'clavicle_r', fw, -.022 * amp * (b + 1) / 2)


def look(rig, yaw=0.0, pitch=0.0, roll=0.0, neck_share=.35):
    """turn the head (and some neck) by yaw (+ = to the character's left), pitch (+ = down)"""
    for b, sh in (('neck_01', neck_share), ('head', 1 - neck_share)):
        lat, up, fw = chest_axes(rig, 'spine_03')
        wrot(rig, b, up, yaw * sh)
        lat, up, fw = chest_axes(rig, b)
        wrot(rig, b, lat, pitch * sh)
        wrot(rig, b, fw, roll * sh)


def hips(rig, shift=(0, 0, 0), yaw=0.0, roll=0.0, pitch=0.0):
    rig.T = rig.T + np.asarray(shift, float)
    rig.fk()
    wrot(rig, 'pelvis', Y_, yaw)
    wrot(rig, 'pelvis', Z_, roll)
    wrot(rig, 'pelvis', X_, pitch)


def spine(rig, yaw=0.0, roll=0.0, pitch=0.0, share=(.3, .3, .4)):
    for b, s in zip(('spine_01', 'spine_02', 'spine_03'), share):
        lat, up, fw = chest_axes(rig, b)
        wrot(rig, b, up, yaw * s)
        wrot(rig, b, fw, roll * s)
        wrot(rig, b, lat, pitch * s)




def arm_world(rig, s, pole):
    """the arm's current pose as a WORLD ArmPose (rel = wrist position)"""
    rig.fk()
    _, hd0, pn0 = mh.hand_rest(rig, s)
    Rh = rig.grot('hand_' + s)
    curls = {f: [rig.R[f'{f}_0{k}_{s}'].copy() for k in (1, 2, 3)] for f in mh.FINGERS}
    return ArmPose(rig.gpos('hand_' + s), Rh @ hd0, Rh @ pn0, pole, curls)


def to_world(rig, s, Ac, chest='spine_03'):
    """chest-relative ArmPose -> world ArmPose at the current pose"""
    rig.fk()
    Rc = rig.grot(chest)
    sh = rig.gpos('upperarm_' + s)
    return ArmPose(sh + Rc @ Ac.rel, Rc @ Ac.hd, Rc @ Ac.pn, Rc @ Ac.pole, Ac.curls)


def apply_world(rig, s, Aw, twist_share=.5):
    for f, Rs in Aw.curls.items():
        for k, R in enumerate(Rs):
            rig.R[f'{f}_0{k + 1}_{s}'] = R.copy()
    mh.ik_arm(rig, s, Aw.rel, Aw.pole, Aw.hd, Aw.pn, twist_share=twist_share)
    rig.fk()
