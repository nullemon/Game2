"""MakeHuman (CC0) character builder for the baked character scenes.

Our own code (no MakeHuman/MPFB Python is imported or executed): it reads MakeHuman DATA
files (base mesh .obj, .target.gz morph targets, .mhclo/.proxy fitting files, rig/weight
json, textures) copied into blender/assets_mh/ (gitignored, see assets_mh_CREDITS.md).

Pipeline per character:
  Human(params)        base mesh hm08 + macro targets (gender/age/muscle/weight/height/
                       proportions/ethnicity, blended the MakeHuman way) + detail targets
  fit(asset, human)    .mhclo / .proxy fitting: v = sum(w_i * base[r_i]) + offset * scale
  Rig(human)           bones from the joint-* vertex groups (rig.game_engine.json) and skin
                       weights (weights.game_engine.json); fitted assets inherit weights
                       from their 3 reference vertices
  pose()               bones rotated in rest-world frame, dual-quaternion skinning (numpy)
  to_game()            decimetres, Y-up, facing +Z  ->  metres, Y-up, facing -Z, feet at y=0
Coordinates: MH space is the base-mesh obj space (dm). Everything else in GAME space.
"""
import os, sys, gzip, json, math, shutil
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(HERE, 'assets_mh')
# where the CC0 data was downloaded (only DATA files are read from it, and only to copy them)
MH_SRC = os.environ.get('MH_SRC', '/tmp/claude-0/-home-user-Game2/4e99b9a6-ef58-518e-8758-26fadb8c9ccb/scratchpad/mh')
_ROOTS = {'sys': os.path.join(MH_SRC, 'ext', 'mpfb', 'data'), 'data': os.path.join(MH_SRC, 'data')}
_DATA_EXT = ('.obj', '.gz', '.json', '.mhclo', '.mhmat', '.proxy', '.png', '.jpg', '.mhw', '.thumb', '.bvh', '.weights')


def asset(rel):
    """Path of a MakeHuman data file inside blender/assets_mh (copied there on first use).
    rel: 'sys/<path under mpfb/data>' or 'data/<path under the asset pack>'."""
    dst = os.path.join(ASSETS, rel)
    if not os.path.exists(dst):
        root, sub = rel.split('/', 1)
        src = os.path.join(_ROOTS[root], sub)
        if not src.endswith(_DATA_EXT):
            raise ValueError('refusing to copy a non-data file: ' + rel)
        if not os.path.exists(src):
            raise FileNotFoundError(src)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copyfile(src, dst)
    return dst


# ------------------------------------------------------------------ file readers

def load_obj(path):
    """-> dict(v (N,3), vt (M,2), faces [list of vert idx], fuv [list of uv idx], fgroup [str])"""
    v, vt, faces, fuv, fgroup = [], [], [], [], []
    g = ''
    with open(path, encoding='utf-8', errors='replace') as f:
        for line in f:
            if line.startswith('v '):
                v.append([float(x) for x in line.split()[1:4]])
            elif line.startswith('vt '):
                vt.append([float(x) for x in line.split()[1:3]])
            elif line.startswith('f '):
                fi, fu = [], []
                for tok in line.split()[1:]:
                    p = tok.split('/')
                    fi.append(int(p[0]) - 1)
                    fu.append(int(p[1]) - 1 if len(p) > 1 and p[1] else -1)
                faces.append(fi)
                fuv.append(fu)
                fgroup.append(g)
            elif line.startswith('g '):
                g = line[2:].strip()
    return dict(v=np.array(v, np.float64), vt=np.array(vt, np.float64) if vt else np.zeros((0, 2)),
                faces=faces, fuv=fuv, fgroup=fgroup)


_tcache = {}


def load_target(rel):
    if rel in _tcache:
        return _tcache[rel]
    p = asset(rel)
    idx, d = [], []
    with gzip.open(p, 'rt') as f:
        for line in f:
            s = line.split()
            if len(s) == 4 and not line.startswith('#'):
                idx.append(int(s[0]))
                d.append([float(x) for x in s[1:]])
    r = (np.array(idx, np.int64), np.array(d, np.float64).reshape(-1, 3))
    _tcache[rel] = r
    return r


def load_mhclo(rel):
    """Parse a .mhclo/.proxy file. -> dict(refs (N,3) int, w (N,3), off (N,3), scale [(a,b,s)x3],
    obj path, delete set, material name)"""
    p = asset(rel)
    d = os.path.dirname(rel)
    out = dict(refs=[], w=[], off=[], scale={}, delete=set(), obj=None, material=None, name='')
    mode = None
    with open(p, encoding='utf-8', errors='replace') as f:
        for line in f:
            s = line.split()
            if not s or s[0].startswith('#'):
                continue
            k = s[0]
            if mode == 'verts' and (k[0].isdigit() or k[0] == '-') and len(s) in (1, 9):
                if len(s) == 1:
                    out['refs'].append([int(s[0])] * 3)
                    out['w'].append([1, 0, 0])
                    out['off'].append([0, 0, 0])
                else:
                    out['refs'].append([int(x) for x in s[:3]])
                    out['w'].append([float(x) for x in s[3:6]])
                    out['off'].append([float(x) for x in s[6:9]])
                continue
            if mode == 'delete' and (k[0].isdigit()):
                toks = s
                i = 0
                while i < len(toks):
                    if i + 2 < len(toks) and toks[i + 1] == '-':
                        out['delete'].update(range(int(toks[i]), int(toks[i + 2]) + 1))
                        i += 3
                    else:
                        out['delete'].add(int(toks[i]))
                        i += 1
                continue
            mode = None
            if k == 'verts':
                mode = 'verts'
            elif k == 'delete_verts':
                mode = 'delete'
            elif k in ('x_scale', 'y_scale', 'z_scale'):
                out['scale']['xyz'.index(k[0])] = (int(s[1]), int(s[2]), float(s[3]))
            elif k == 'obj_file':
                out['obj'] = d + '/' + s[1]
            elif k == 'material':
                out['material'] = d + '/' + s[1]
            elif k == 'name':
                out['name'] = s[1]
    out['refs'] = np.array(out['refs'], np.int64)
    out['w'] = np.array(out['w'], np.float64)
    out['off'] = np.array(out['off'], np.float64)
    return out


# ------------------------------------------------------------------ human

class Human:
    """MakeHuman hm08 base mesh with macro + detail targets.
    params: gender 0..1 (1 male), age_years, muscle 0..1, weight 0..1, height 0..1,
            proportions 0..1, race dict(african, asian, caucasian) summing to 1,
            cup, firmness (female), details: dict(target_rel_path -> weight)"""

    _base = None

    def __init__(self, gender=1.0, age_years=45, muscle=.5, weight=.5, height=.5, proportions=.5,
                 race=None, cup=.5, firmness=.5, details=None):
        if Human._base is None:
            Human._base = load_obj(asset('sys/3dobjs/base.obj'))
        b = Human._base
        self.base = b
        self.co = b['v'].copy()
        race = race or dict(african=1 / 3, asian=1 / 3, caucasian=1 / 3)
        if age_years < 25:
            age = .1875 + (age_years - 11) / (25 - 11) * (.5 - .1875) if age_years >= 11 else age_years / 11 * .1875
        else:
            age = .5 + (age_years - 25) / (90 - 25) * .5
        self.age = age

        def two(v, lo, mid, hi):   # value 0..1 -> weights of low/average/high variants
            return {lo: max(0., 1 - 2 * v), hi: max(0., 2 * v - 1), mid: 1 - max(0., 1 - 2 * v) - max(0., 2 * v - 1)}
        G = {'female': 1 - gender, 'male': gender}
        if age < .5:
            old = 0.
            baby = max(0., 1 - age * 5.333)
            young = max(0., (age - .1875) * 3.2)
            child = max(0., min(1., 5.333 * age) - young)
        else:
            child = baby = 0.
            old = max(0., age * 2 - 1)
            young = 1 - old
        A = dict(baby=baby, child=child, young=young, old=old)
        Mu = two(muscle, 'minmuscle', 'averagemuscle', 'maxmuscle')
        W = two(weight, 'minweight', 'averageweight', 'maxweight')
        H = {'minheight': max(0., 1 - 2 * height), 'maxheight': max(0., 2 * height - 1)}
        P = {'uncommonproportions': max(0., 1 - 2 * proportions), 'idealproportions': max(0., 2 * proportions - 1)}
        Cu = two(cup, 'mincup', 'averagecup', 'maxcup')
        Fi = two(firmness, 'minfirmness', 'averagefirmness', 'maxfirmness')
        md = 'sys/targets/macrodetails/'
        T = []
        for g, gw in G.items():
            for a, aw in A.items():
                if gw * aw < 1e-6:
                    continue
                for r, rw in race.items():
                    T.append((f'{md}{r}-{g}-{a}.target.gz', rw * gw * aw))
                for m, mw in Mu.items():
                    for w, ww in W.items():
                        base_w = gw * aw * mw * ww
                        if base_w < 1e-6:
                            continue
                        T.append((f'{md}universal-{g}-{a}-{m}-{w}.target.gz', base_w))
                        for h, hw in H.items():
                            T.append((f'{md}height/{g}-{a}-{m}-{w}-{h}.target.gz', base_w * hw))
                        for p, pw in P.items():
                            T.append((f'{md}proportions/{g}-{a}-{m}-{w}-{p}.target.gz', base_w * pw))
                        if g == 'female':
                            for c, cw in Cu.items():
                                for fi, fw in Fi.items():
                                    if c == 'averagecup' and fi == 'averagefirmness':
                                        continue
                                    T.append((f'sys/targets/breast/{g}-{a}-{m}-{w}-{c}-{fi}.target.gz', base_w * cw * fw))
        for rel, wt in (details or {}).items():
            T.append(('sys/targets/' + rel + '.target.gz', wt))
        for rel, wt in T:
            if abs(wt) < 1e-5:
                continue
            idx, d = load_target(rel)
            self.co[idx] += d * wt
        self.body_faces = [i for i, g in enumerate(b['fgroup']) if g == 'body']

    def group_verts(self, name):
        b = self.base
        s = set()
        for f, g in zip(b['faces'], b['fgroup']):
            if g == name:
                s.update(f)
        return np.array(sorted(s), np.int64)

    def joint(self, name):
        if not hasattr(self, '_jc'):
            self._jc = {}
            b = self.base
            acc = {}
            for f, g in zip(b['faces'], b['fgroup']):
                if g.startswith('joint-'):
                    acc.setdefault(g, set()).update(f)
            self._jverts = {g: np.array(sorted(s)) for g, s in acc.items()}
        if name not in self._jc:
            self._jc[name] = self.co[self._jverts[name]].mean(0)
        return self._jc[name]


# ------------------------------------------------------------------ fitting

class Asset:
    """A fitted mesh: v (N,3 MH space), faces, fuv, vt, refs/w (for weights), meta."""

    def __init__(self, v, faces, fuv, vt, refs, w, name='', mhclo=None):
        self.v, self.faces, self.fuv, self.vt = v, faces, fuv, vt
        self.refs, self.w = refs, w
        self.name = name
        self.mhclo = mhclo


def fit(rel, human):
    """Fit a .mhclo/.proxy to the human. rel: path of the .mhclo/.proxy (asset rel path)."""
    c = load_mhclo(rel)
    ob = load_obj(asset(c['obj']))
    co = human.co
    sc = np.ones(3)
    for ax, (a, b, s) in c['scale'].items():
        sc[ax] = abs(co[a, ax] - co[b, ax]) / s
    v = (co[c['refs']] * c['w'][..., None]).sum(1) + c['off'] * sc
    n = len(ob['v'])
    if len(v) != n:
        print(f'[mh] warning {rel}: {len(v)} fit verts vs {n} obj verts', flush=True)
        v = v[:n]
    return Asset(v, ob['faces'], ob['fuv'], ob['vt'], c['refs'][:n], c['w'][:n], name=c['name'], mhclo=c)


def body_asset(human, faces=None):
    """The visible base body (group 'body') as an Asset (refs = identity)."""
    b = human.base
    fids = human.body_faces if faces is None else faces
    n = len(b['v'])
    ids = np.arange(n)
    return Asset(human.co.copy(), [b['faces'][i] for i in fids], [b['fuv'][i] for i in fids], b['vt'],
                 np.stack([ids] * 3, 1), np.tile([1., 0, 0], (n, 1)), name='body')


# ------------------------------------------------------------------ rig + skinning

def rotm(axis, ang):
    a = np.asarray(axis, np.float64)
    a = a / (np.linalg.norm(a) + 1e-12)
    x, y, z = a
    c, s = math.cos(ang), math.sin(ang)
    C = 1 - c
    return np.array([[c + x * x * C, x * y * C - z * s, x * z * C + y * s],
                     [y * x * C + z * s, c + y * y * C, y * z * C - x * s],
                     [z * x * C - y * s, z * y * C + x * s, c + z * z * C]])


def align(a, b):
    """minimal rotation taking direction a to direction b"""
    a = np.asarray(a, float) / np.linalg.norm(a)
    b = np.asarray(b, float) / np.linalg.norm(b)
    v = np.cross(a, b)
    s = np.linalg.norm(v)
    c = float(np.dot(a, b))
    if s < 1e-9:
        if c > 0:
            return np.eye(3)
        p = np.cross(a, [1, 0, 0])
        if np.linalg.norm(p) < 1e-6:
            p = np.cross(a, [0, 1, 0])
        return rotm(p, math.pi)
    return rotm(v, math.atan2(s, c))


def frame(x, y):
    """orthonormal frame (columns) with first axis x and second axis close to y"""
    x = np.asarray(x, float) / np.linalg.norm(x)
    y = np.asarray(y, float) - x * np.dot(x, y)
    y = y / np.linalg.norm(y)
    return np.stack([x, y, np.cross(x, y)], 1)


def nrm(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v)


class Rig:
    def __init__(self, human, rig='sys/rigs/standard/rig.game_engine.json',
                 weights='sys/rigs/standard/weights.game_engine.json'):
        self.human = human
        R = json.load(open(asset(rig)))
        self.names = list(R.keys())
        # parents first
        order, seen = [], set()

        def visit(n):
            if n in seen:
                return
            p = R[n]['parent']
            if p:
                visit(p)
            seen.add(n)
            order.append(n)
        for n in self.names:
            visit(n)
        self.order = order
        self.parent = {n: R[n]['parent'] for n in order}
        self.head, self.tail = {}, {}
        for n in order:
            for end, store in (('head', self.head), ('tail', self.tail)):
                e = R[n][end]
                if e['strategy'] == 'CUBE':
                    store[n] = human.joint(e['cube_name'])
                elif e['strategy'] == 'MEAN':
                    store[n] = human.co[e['vertex_indices']].mean(0)
                else:
                    store[n] = human.co[e['vertex_index']]
        self.bi = {n: i for i, n in enumerate(order)}
        Wj = json.load(open(asset(weights)))['weights']
        nv = len(human.co)
        self.W = np.zeros((nv, len(order)), np.float32)
        for b, lst in Wj.items():
            if b not in self.bi or not lst:
                continue
            a = np.array(lst)
            self.W[a[:, 0].astype(int), self.bi[b]] = a[:, 1]
        s = self.W.sum(1, keepdims=True)
        s[s == 0] = 1
        self.W /= s
        self.reset()

    def reset(self):
        self.R = {n: np.eye(3) for n in self.order}

    def rotate(self, bone, R):
        """rotate a bone (in the rest-world frame, applied before its parents' rotations)"""
        self.R[bone] = np.asarray(R) @ self.R[bone]

    def fk(self):
        """global delta transforms (4x4) for every bone."""
        D = {}
        for n in self.order:
            h = self.head[n]
            M = np.eye(4)
            M[:3, :3] = self.R[n]
            M[:3, 3] = h - self.R[n] @ h
            p = self.parent[n]
            D[n] = (D[p] @ M) if p else M
        self.D = D
        return D

    def gpos(self, bone, end='head', local=None):
        """posed MH position of a bone's head/tail (or of a rest point carried by the bone)"""
        D = self.D[bone]
        p = local if local is not None else (self.head[bone] if end == 'head' else self.tail[bone])
        return D[:3, :3] @ p + D[:3, 3]

    def grot(self, bone):
        return self.D[bone][:3, :3]

    def set_world(self, bone, Rw):
        """make the bone's total (world) rotation equal Rw, given its parents' current pose."""
        p = self.parent[bone]
        Rp = self.D[p][:3, :3] if p else np.eye(3)
        self.R[bone] = Rp.T @ Rw
        self.fk()

    def asset_weights(self, a):
        W = np.zeros((len(a.v), self.W.shape[1]), np.float32)
        for k in range(3):
            W += self.W[a.refs[:, k]] * np.clip(a.w[:, k:k + 1], 0, None).astype(np.float32)
        s = W.sum(1, keepdims=True)
        s[s == 0] = 1
        return W / s

    def skin(self, v, W):
        """dual-quaternion skinning of rest points v (N,3) with weights W (N,B)."""
        D = self.D
        B = len(self.order)
        Q = np.zeros((B, 4))
        T = np.zeros((B, 3))
        for n in self.order:
            i = self.bi[n]
            Q[i] = mat2quat(D[n][:3, :3])
            T[i] = D[n][:3, 3]
        # dual part: qd = 0.5 * t * q
        Qd = 0.5 * qmul(np.concatenate([np.zeros((B, 1)), T], 1), Q)
        piv = Q[np.argmax(W, 1)]
        sgn = np.sign((Q[None] * piv[:, None]).sum(-1))       # N,B
        sgn[sgn == 0] = 1
        Wx = W * sgn
        q0 = Wx @ Q
        qd = Wx @ Qd
        ln = np.linalg.norm(q0, axis=1, keepdims=True)
        q0 /= ln
        qd /= ln
        w, x = q0[:, :1], q0[:, 1:]
        t = 2 * (w * qd[:, 1:] - qd[:, :1] * x + np.cross(x, qd[:, 1:]))
        # rotate v by q0
        uv = np.cross(x, v)
        uuv = np.cross(x, uv)
        vr = v + 2 * (w * uv + uuv)
        return vr + t


def mat2quat(m):
    t = np.trace(m)
    if t > 0:
        s = math.sqrt(t + 1) * 2
        return np.array([.25 * s, (m[2, 1] - m[1, 2]) / s, (m[0, 2] - m[2, 0]) / s, (m[1, 0] - m[0, 1]) / s])
    if m[0, 0] > m[1, 1] and m[0, 0] > m[2, 2]:
        s = math.sqrt(1 + m[0, 0] - m[1, 1] - m[2, 2]) * 2
        return np.array([(m[2, 1] - m[1, 2]) / s, .25 * s, (m[0, 1] + m[1, 0]) / s, (m[0, 2] + m[2, 0]) / s])
    if m[1, 1] > m[2, 2]:
        s = math.sqrt(1 + m[1, 1] - m[0, 0] - m[2, 2]) * 2
        return np.array([(m[0, 2] - m[2, 0]) / s, (m[0, 1] + m[1, 0]) / s, .25 * s, (m[1, 2] + m[2, 1]) / s])
    s = math.sqrt(1 + m[2, 2] - m[0, 0] - m[1, 1]) * 2
    return np.array([(m[1, 0] - m[0, 1]) / s, (m[0, 2] + m[2, 0]) / s, (m[1, 2] + m[2, 1]) / s, .25 * s])


def qmul(a, b):
    w1, x1, y1, z1 = a[..., 0], a[..., 1], a[..., 2], a[..., 3]
    w2, x2, y2, z2 = b[..., 0], b[..., 1], b[..., 2], b[..., 3]
    return np.stack([w1 * w2 - x1 * x2 - y1 * y2 - z1 * z2,
                     w1 * x2 + x1 * w2 + y1 * z2 - z1 * y2,
                     w1 * y2 - x1 * z2 + y1 * w2 + z1 * x2,
                     w1 * z2 + x1 * y2 - y1 * x2 + z1 * w2], -1)


# ------------------------------------------------------------------ game space + blender objects

def to_game(v, s=1.0, off=(0, 0, 0)):
    """MH obj space (dm, facing +Z) -> game space (m, facing -Z)."""
    g = np.empty_like(v)
    g[:, 0] = -v[:, 0]
    g[:, 1] = v[:, 1]
    g[:, 2] = -v[:, 2]
    return g * (0.1 * s) + np.asarray(off)


def make_mesh(name, verts, faces, fuv=None, vt=None, mat=None, fmat=None, mats=None, smooth=True):
    """Blender mesh object from GAME-space verts. faces: index lists; fuv/vt: per-corner UVs.
    mats: list of materials with fmat per-face material index (or a single mat)."""
    import bpy
    me = bpy.data.meshes.new(name)
    bv = np.stack([verts[:, 0], -verts[:, 2], verts[:, 1]], 1)
    # flip winding: the mirror in to_game (x and z negated = rotation) keeps handedness, so no flip
    me.from_pydata(bv.tolist(), [], [list(f) for f in faces])
    me.validate(clean_customdata=False)
    if fuv is not None and vt is not None and len(vt):
        uvl = me.uv_layers.new(name='UVMap')
        flat = np.array([i for f in fuv for i in f], np.int64)
        uv = vt[np.clip(flat, 0, None)]
        if len(uv) == len(uvl.data):
            uvl.data.foreach_set('uv', uv.astype(np.float32).ravel())
    else:
        me.uv_layers.new(name='UVMap')
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    if mats is None:
        mats = [mat] if mat is not None else []
    for m in mats:
        me.materials.append(m)
    if fmat is not None and len(me.polygons) == len(fmat):
        me.polygons.foreach_set('material_index', np.asarray(fmat, np.int32))
    me.polygons.foreach_set('use_smooth', [smooth] * len(me.polygons))
    ob['kind'] = 'vc'
    ob['lm'] = 'main'
    return ob


_matcache = {}


def tex_material(name, img, alpha=False, normal=None, rough=.6, double=False, kind='vc', spec=.3):
    """Principled material with a unique image texture (path). alpha: use the image alpha as
    cut-out. normal: optional normal-map image path."""
    import bpy
    if name in _matcache:
        return _matcache[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes['Principled BSDF']
    p.inputs['Roughness'].default_value = rough
    try:
        p.inputs['Specular IOR Level'].default_value = spec
    except Exception:
        pass
    it = nt.nodes.new('ShaderNodeTexImage')
    it.name = 'BaseTex'
    it.image = bpy.data.images.load(img, check_existing=True)
    uv = nt.nodes.new('ShaderNodeUVMap')
    uv.uv_map = 'UVMap'
    nt.links.new(uv.outputs['UV'], it.inputs['Vector'])
    nt.links.new(it.outputs['Color'], p.inputs['Base Color'])
    if alpha:
        nt.links.new(it.outputs['Alpha'], p.inputs['Alpha'])
        try:
            m.blend_method = 'CLIP'
            m.alpha_threshold = .45
        except Exception:
            pass
    if normal:
        nm = nt.nodes.new('ShaderNodeTexImage')
        nm.image = bpy.data.images.load(normal, check_existing=True)
        nm.image.colorspace_settings.name = 'Non-Color'
        nt.links.new(uv.outputs['UV'], nm.inputs['Vector'])
        nn = nt.nodes.new('ShaderNodeNormalMap')
        nn.uv_map = 'UVMap'
        nt.links.new(nm.outputs['Color'], nn.inputs['Color'])
        nt.links.new(nn.outputs['Normal'], p.inputs['Normal'])
    m.use_backface_culling = not double
    m['kind'] = kind
    m['meters'] = 1.0
    m['double'] = bool(double)
    _matcache[name] = m
    return m


def flat_material(name, color, kind='vc', rough=.6, emit=None, strength=1.0):
    import bpy
    if name in _matcache:
        return _matcache[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes['Principled BSDF']
    p.inputs['Base Color'].default_value = (*color, 1)
    p.inputs['Roughness'].default_value = rough
    if emit is not None:
        p.inputs['Emission Color'].default_value = (*emit, 1)
        p.inputs['Emission Strength'].default_value = strength
        p.inputs['Base Color'].default_value = (0, 0, 0, 1)
        kind = 'glow'
    m['kind'] = kind
    m['meters'] = 1.0
    m['double'] = False
    _matcache[name] = m
    return m


def reset_cache():
    _matcache.clear()
