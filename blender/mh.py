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
            if k in ('verts', 'delete_verts', 'weights', 'shapekeys'):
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
    a = Asset(v, ob['faces'], ob['fuv'], ob['vt'], c['refs'][:n], c['w'][:n], name=c['name'], mhclo=c)
    bc = human.base['v']   # canonical (target-free) positions: masks are defined on these
    sc0 = np.ones(3)
    for ax, (ia, ib, s_) in c['scale'].items():
        sc0[ax] = abs(bc[ia, ax] - bc[ib, ax]) / s_
    a.canon = ((bc[c['refs']] * c['w'][..., None]).sum(1) + c['off'] * sc0)[:n]
    return a


def body_asset(human, faces=None):
    """The visible base body (group 'body') as an Asset (refs = identity)."""
    b = human.base
    fids = human.body_faces if faces is None else faces
    n = len(b['v'])
    ids = np.arange(n)
    a = Asset(human.co.copy(), [b['faces'][i] for i in fids], [b['fuv'][i] for i in fids], b['vt'],
              np.stack([ids] * 3, 1), np.tile([1., 0, 0], (n, 1)), name='body')
    a.canon = b['v'].copy()
    return a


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
    n = np.linalg.norm(v)
    return v / n if n > 1e-12 else np.array([0., 1., 0.])


class Rig:
    def __init__(self, human, rig='sys/rigs/standard/rig.game_engine.json',
                 weights='sys/rigs/standard/weights.game_engine.json', jaw=True):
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
        if jaw:
            self._add_jaw()
        self.reset()

    def _add_jaw(self):
        """add a `jaw` bone (child of `head`) from the MakeHuman default rig: head at the mouth joint,
        weights = the default rig's jaw + its descendants (lower lip, tongue), shared out of the others."""
        R = json.load(open(asset('sys/rigs/standard/rig.default.json')))
        Wd = json.load(open(asset('sys/rigs/standard/weights.default.json')))['weights']
        h = self.human
        # pivot at the jaw hinge (in front of the ears, above the mouth line), not at the default rig's
        # mouth joint (which sits below the lips and would slide the lower lip backward instead of opening)
        b = h.base['v']
        side = [int(np.argmin(np.linalg.norm(b - np.array([sx * .72, 6.86, .32]), axis=1))) for sx in (1, -1)]
        hinge = h.co[side].mean(0)
        self.head['jaw'] = hinge
        self.tail['jaw'] = h.co[R['jaw']['tail']['vertex_index']]
        self.parent['jaw'] = 'head'
        self.order.append('jaw')
        self.bi['jaw'] = len(self.order) - 1
        sub = {'jaw'}
        grow = True
        while grow:
            grow = False
            for n, d in R.items():
                if n not in sub and d['parent'] in sub:
                    sub.add(n)
                    grow = True
        nv = len(h.co)
        tot, jw = np.zeros(nv), np.zeros(nv)
        for b, lst in Wd.items():
            if not lst:
                continue
            a = np.array(lst)
            ix = a[:, 0].astype(int)
            np.add.at(tot, ix, a[:, 1])
            if b in sub:
                np.add.at(jw, ix, a[:, 1])
        tot[tot == 0] = 1
        jw = (jw / tot).astype(np.float32)
        # only where the game-engine rig gives the vertex to the head (not the neck/chest)
        jw *= self.W[:, self.bi['head']]
        self.W = np.concatenate([self.W * (1 - jw)[:, None], jw[:, None]], 1)

    def reset(self):
        self.R = {n: np.eye(3) for n in self.order}
        self.T = np.zeros(3)      # whole-body translation (MH dm), applied to the root bones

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
            if not p:
                M[:3, 3] += getattr(self, 'T', 0)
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


# ------------------------------------------------------------------ textures (numpy)

TEX_OUT = os.path.join(HERE, 'out', 'tex_mh')


def load_img(path, size=None):
    from PIL import Image
    im = Image.open(path)
    im = im.convert('RGBA')
    if size:
        im = im.resize((size, size), Image.LANCZOS)
    return np.asarray(im, np.float32) / 255.0


def save_img(a, name, size=None, fmt=None):
    """a: float (H,W,3|4) sRGB 0..1 -> png/jpg in out/tex_mh; returns path."""
    from PIL import Image
    os.makedirs(TEX_OUT, exist_ok=True)
    a = np.clip(a, 0, 1)
    im = Image.fromarray((a * 255 + .5).astype(np.uint8))
    if size and im.size[0] != size:
        im = im.resize((size, size), Image.LANCZOS)
    if fmt is None:
        fmt = 'png' if a.shape[2] == 4 else 'jpg'
    p = os.path.join(TEX_OUT, f'{name}.{fmt}')
    if fmt == 'jpg':
        im.convert('RGB').save(p, quality=90)
    else:
        im.save(p)
    return p


def s2l(x):
    return np.where(x <= .04045, x / 12.92, ((x + .055) / 1.055) ** 2.4)


def l2s(x):
    x = np.clip(x, 0, 1)
    return np.where(x <= .0031308, x * 12.92, 1.055 * np.power(x, 1 / 2.4) - .055)


def blur(a, r):
    """box blur (separable, repeated 2x ~ gaussian) with wrap-free edge clamping"""
    if r < 1:
        return a
    out = a.astype(np.float32)
    for _ in range(2):
        for ax in (0, 1):
            c = np.cumsum(np.pad(out, [(r + 1, r) if i == ax else (0, 0) for i in range(out.ndim)], mode='edge'), axis=ax)
            hi = np.take(c, np.arange(2 * r + 1, c.shape[ax]), axis=ax)
            lo = np.take(c, np.arange(0, c.shape[ax] - 2 * r - 1), axis=ax)
            out = (hi - lo) / (2 * r + 1)
    return out


def raster(faces, fuv, vt, attr, size, tris_only=False):
    """Rasterize a per-vertex attribute (V,C) of a mesh into its UV layout.
    -> (size,size,C) image (row 0 = top, v=1) and a validity mask."""
    C = attr.shape[1]
    img = np.zeros((size, size, C), np.float32)
    msk = np.zeros((size, size), bool)
    for f, fu in zip(faces, fuv):
        for k in range(1, len(f) - 1):
            ids = (0, k, k + 1)
            P = np.array([vt[fu[i]] for i in ids]) * [size, size]
            P[:, 1] = size - P[:, 1]
            A = np.array([attr[f[i]] for i in ids])
            x0, y0 = np.floor(P.min(0)).astype(int)
            x1, y1 = np.ceil(P.max(0)).astype(int)
            x0, y0 = max(x0, 0), max(y0, 0)
            x1, y1 = min(x1, size - 1), min(y1, size - 1)
            if x1 < x0 or y1 < y0:
                continue
            xs, ys = np.meshgrid(np.arange(x0, x1 + 1) + .5, np.arange(y0, y1 + 1) + .5)
            (ax, ay), (bx, by), (cx, cy) = P
            den = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
            if abs(den) < 1e-12:
                continue
            l0 = ((by - cy) * (xs - cx) + (cx - bx) * (ys - cy)) / den
            l1 = ((cy - ay) * (xs - cx) + (ax - cx) * (ys - cy)) / den
            l2 = 1 - l0 - l1
            e = -.02
            ins = (l0 >= e) & (l1 >= e) & (l2 >= e)
            if not ins.any():
                continue
            val = l0[..., None] * A[0] + l1[..., None] * A[1] + l2[..., None] * A[2]
            sub = img[y0:y1 + 1, x0:x1 + 1]
            sub[ins] = val[ins]
            msk[y0:y1 + 1, x0:x1 + 1] |= ins
    return img, msk


def dilate(img, msk, iters=8):
    out = img.copy()
    v = msk.copy()
    for _ in range(iters):
        acc = np.zeros_like(out)
        cnt = np.zeros(v.shape, np.float32)
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            acc += np.roll(np.roll(out * v[..., None], dy, 0), dx, 1)
            cnt += np.roll(np.roll(v.astype(np.float32), dy, 0), dx, 1)
        grow = (~v) & (cnt > 0)
        out[grow] = acc[grow] / cnt[grow][:, None]
        v = v | grow
    return out


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


def noise2(shape, scale, seed=0, octaves=3):
    """cheap value noise (H,W) in 0..1"""
    rng = np.random.default_rng(seed)
    H, W = shape
    out = np.zeros(shape, np.float32)
    amp, tot = 1.0, 0.0
    for o in range(octaves):
        s = max(1, int(scale * 2 ** o))
        g = rng.random((s + 1, s + 1)).astype(np.float32)
        from PIL import Image
        im = Image.fromarray(g).resize((W, H), Image.BICUBIC)
        out += np.asarray(im) * amp
        tot += amp
        amp *= .5
    return out / tot


# ------------------------------------------------------------------ posing helpers (MH space)

FINGERS = ('thumb', 'index', 'middle', 'ring', 'pinky')


def hand_rest(rig, s):
    """rest hand frame: (wrist, hand_dir, palm_normal) - palm normal points out of the palm."""
    H = rig.head['hand_' + s]
    hd = nrm(rig.head['middle_01_' + s] - H)
    c = rig.tail['middle_03_' + s] - rig.head['middle_01_' + s]
    d = nrm(rig.tail['middle_01_' + s] - rig.head['middle_01_' + s])
    pn = nrm(c - d * c.dot(d))
    pn = nrm(pn - hd * pn.dot(hd))
    return H, hd, pn


def two_bone(s, w, a, b, pole, maxext=.985):
    s, w, pole = (np.asarray(x, float) for x in (s, w, pole))
    d = w - s
    L = min(np.linalg.norm(d), (a + b) * maxext)
    n = nrm(d)
    x = (a * a - b * b + L * L) / (2 * L)
    hh = math.sqrt(max(a * a - x * x, 0))
    p = nrm(pole - n * pole.dot(n))
    return s + n * x + p * hh, s + n * L


def twist_angle(R, axis):
    q = mat2quat(R)
    a = nrm(axis)
    return 2 * math.atan2(float(np.dot(q[1:], a)), q[0])


def ik_arm(rig, s, wrist, pole, hand_dir, palm_n, twist_share=.6):
    """Place the arm (side s='l'/'r') so the wrist reaches `wrist` with the elbow toward `pole`
    and the hand oriented by (hand_dir, palm_n). All MH space, posed."""
    rig.fk()
    S0, E0, W0 = rig.head['upperarm_' + s], rig.head['lowerarm_' + s], rig.head['hand_' + s]
    a, b = np.linalg.norm(E0 - S0), np.linalg.norm(W0 - E0)
    sh = rig.gpos('upperarm_' + s)
    el, wr = two_bone(sh, wrist, a, b, pole)
    au0, af0 = E0 - S0, W0 - E0
    h0 = nrm(np.cross(au0, af0))
    au1, af1 = el - sh, wr - el
    h1 = np.cross(au1, af1)
    h1 = nrm(h1) if np.linalg.norm(h1) > 1e-6 else nrm(np.cross(au1, pole))
    Ru = frame(au1, h1) @ frame(au0, h0).T
    Rf = frame(af1, h1) @ frame(af0, h0).T
    _, hd0, pn0 = hand_rest(rig, s)
    Rh = frame(hand_dir, palm_n) @ frame(hd0, pn0).T
    tw = twist_angle(Rf.T @ Rh, af0)
    Rf = rotm(af1, twist_share * tw) @ Rf
    rig.set_world('upperarm_' + s, Ru)
    rig.set_world('lowerarm_' + s, Rf)
    rig.set_world('hand_' + s, Rh)
    return el


def curl(rig, s, finger, angles, spread=0.0):
    """bend a finger's three phalanges toward the palm (radians, rest frame)."""
    _, hd0, pn0 = hand_rest(rig, s)
    for k, ang in enumerate(angles):
        b = f'{finger}_0{k + 1}_{s}'
        d = nrm(rig.tail[b] - rig.head[b])
        ax = nrm(np.cross(d, pn0))
        R = rotm(ax, ang)
        if k == 0 and spread:
            R = rotm(pn0, spread) @ R
        rig.R[b] = R
    rig.fk()


def palm_point(rig, s, W, verts, depth=1.0):
    """rest-space palm surface centre of hand s (from the skin vertices) -> point"""
    H, hd, pn = hand_rest(rig, s)
    wi = W[:, rig.bi['hand_' + s]]
    sel = verts[wi > .6]
    rel = sel - H
    along = rel @ hd
    L = np.linalg.norm(rig.head['middle_01_' + s] - H)
    m = (along > .25 * L) & (along < .95 * L)
    c = sel[m].mean(0)
    off = ((sel[m] - c) @ pn).max()
    return c + pn * off * depth


# ------------------------------------------------------------------ mesh utilities (asset level)

def sub_asset(a, keep_faces, name=None):
    """Asset with only the faces in keep_faces (bool mask or index list); verts compacted."""
    if isinstance(keep_faces, np.ndarray) and keep_faces.dtype == bool:
        keep_faces = np.nonzero(keep_faces)[0]
    faces = [a.faces[i] for i in keep_faces]
    fuv = [a.fuv[i] for i in keep_faces]
    used = sorted({v for f in faces for v in f})
    remap = -np.ones(len(a.v), np.int64)
    remap[used] = np.arange(len(used))
    out = Asset(a.v[used], [[int(remap[v]) for v in f] for f in faces], fuv, a.vt,
                a.refs[used], a.w[used], name=name or a.name, mhclo=a.mhclo)
    out.vmap = np.array(used)
    for k in ('W', 'extra', 'canon'):
        if hasattr(a, k):
            setattr(out, k, getattr(a, k)[used])
    return out


def vertex_normals(v, faces):
    n = np.zeros_like(v)
    for f in faces:
        p = v[f]
        c = np.zeros(3)
        for i in range(len(f)):
            c += np.cross(p[i], p[(i + 1) % len(f)])
        for i in f:
            n[i] += c
    l = np.linalg.norm(n, axis=1, keepdims=True)
    l[l == 0] = 1
    return n / l


def face_centers(v, faces):
    return np.array([v[f].mean(0) for f in faces])


def boundary_verts(faces):
    from collections import Counter
    e = Counter()
    for f in faces:
        for i in range(len(f)):
            a, b = f[i], f[(i + 1) % len(f)]
            e[(min(a, b), max(a, b))] += 1
    s = set()
    for (a, b), c in e.items():
        if c == 1:
            s.add(a)
            s.add(b)
    return s


def tri_count(faces):
    return sum(len(f) - 2 for f in faces)


# ------------------------------------------------------------------ people

class Piece:
    """one fitted/generated mesh of a person.
    asset: Asset in MH rest space (with .W bone weights after Person.add)
    mat: blender material; split: may be cut into body/left-arm parts (dad)."""

    def __init__(self, name, asset, mat, split=False):
        self.name, self.asset, self.mat, self.split = name, asset, mat, split


class Person:
    def __init__(self, human, rig):
        self.h, self.rig = human, rig
        self.pieces = []

    def add(self, name, asset, mat, split=False):
        if not hasattr(asset, 'W'):
            asset.W = self.rig.asset_weights(asset)
        p = Piece(name, asset, mat, split)
        self.pieces.append(p)
        return p

    def posed(self):
        """skin every piece with the rig's current pose -> {name: (N,3) MH-space}"""
        self.rig.fk()
        return {p.name: self.rig.skin(p.asset.v, p.asset.W) for p in self.pieces}


def body_posmap(human, size, cache=True):
    """CANONICAL (target-free base mesh) positions rasterized in the skin UV layout (H,W,3) + mask."""
    key = os.path.join(HERE, 'out', 'tex_mh', f'posmap_canon_{size}.npz')
    if cache and os.path.exists(key):
        d = np.load(key)
        return d['p'], d['m']
    b = human.base
    fids = human.body_faces
    img, m = raster([b['faces'][i] for i in fids], [b['fuv'][i] for i in fids], b['vt'], b['v'], size)
    img = dilate(img, m, 6)
    os.makedirs(os.path.dirname(key), exist_ok=True)
    np.savez_compressed(key, p=img, m=m)
    return img, m


# ------------------------------------------------------------------ texture recipes

def tone_skin(src_rel, tone, size, posmap=None):
    """Grade a MakeHuman skin albedo to `tone` (sRGB of the median skin). -> linear float image"""
    img = load_img(asset(src_rel), size)[..., :3]
    lin = s2l(img)
    if posmap is not None:
        p, m = posmap
        sel = m & (p[..., 1] > -6) & (p[..., 1] < 6.5)
        med = np.median(lin[sel], 0)
    else:
        med = np.median(lin.reshape(-1, 3), 0)
    gain = s2l(np.array(tone, np.float32)) / med
    out = lin * gain
    # keep red-ish areas (lips, nails) a touch less saturated than a pure gain gives
    lum = (out * [.2126, .7152, .0722]).sum(-1, keepdims=True)
    out = lum + (out - lum) * .92
    return out


def mask_img(rel, size):
    """grey UV mask (MPFB textures/*.jpg) as float (H,W)"""
    return load_img(asset(rel), size)[..., 0]


def recolor(lin_src, color, amount=1.0, hp=24, gamma=1.0, lo=.45, hi=1.7):
    """Keep only the shading detail of a texture (luminance / blurred luminance) and tint it."""
    lum = (lin_src * [.2126, .7152, .0722]).sum(-1)
    base = blur(lum, hp) + 1e-4
    d = np.clip(lum / base, lo, hi) ** gamma
    d = 1 + (d - 1) * amount
    return s2l(np.array(color, np.float32))[None, None] * d[..., None]


# ------------------------------------------------------------------ blender-assisted helpers

def decimate_asset(a, ratio, name='dec'):
    """Collapse-decimate an Asset in rest space (UV seams kept). Weights come from the nearest
    original vertex. Returns a new Asset with .W set when the source has .W."""
    import bpy
    me = bpy.data.meshes.new(name)
    me.from_pydata(a.v.tolist(), [], [list(f) for f in a.faces])
    uvl = me.uv_layers.new(name='UVMap')
    flat = np.array([i for f in a.fuv for i in f], np.int64)
    uvl.data.foreach_set('uv', a.vt[np.clip(flat, 0, None)].astype(np.float32).ravel())
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    md = ob.modifiers.new('dec', 'DECIMATE')
    md.ratio = ratio
    md.use_collapse_triangulate = False
    dg = bpy.context.evaluated_depsgraph_get()
    m2 = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    bpy.data.objects.remove(ob)
    bpy.data.meshes.remove(me)
    nv = len(m2.vertices)
    v = np.zeros(nv * 3)
    m2.vertices.foreach_get('co', v)
    v = v.reshape(-1, 3)
    faces = [list(p.vertices) for p in m2.polygons]
    luv = np.zeros(len(m2.loops) * 2, np.float32)
    m2.uv_layers['UVMap'].data.foreach_get('uv', luv)
    luv = luv.reshape(-1, 2).astype(np.float64)
    fuv = [list(p.loop_indices) for p in m2.polygons]
    bpy.data.meshes.remove(m2)
    # nearest original vertex
    from mathutils.kdtree import KDTree
    kd = KDTree(len(a.v))
    for i, p in enumerate(a.v):
        kd.insert(p, i)
    kd.balance()
    near = np.array([kd.find(p)[1] for p in v])
    out = Asset(v, faces, fuv, luv, a.refs[near], a.w[near], name=a.name, mhclo=a.mhclo)
    if hasattr(a, 'W'):
        out.W = a.W[near]
    for k in ('extra', 'canon'):
        if hasattr(a, k):
            setattr(out, k, getattr(a, k)[near])
    return out


def join_node(objs, name, dyn, pivot):
    """join Blender objects into one dyn node with origin at pivot (game coords)."""
    import bl
    from mathutils import Matrix
    ob = bl.join(objs, name)
    ob['kind'] = 'vc'
    ob['lm'] = 'main'
    ob['dyn'] = dyn
    me = ob.data
    me.transform(ob.matrix_world)
    ob.matrix_world = Matrix()
    pv = bl.gv(*pivot)
    me.transform(Matrix.Translation(-pv))
    ob.location = pv
    return ob


def ob_tris(ob):
    return sum(len(p.vertices) - 2 for p in ob.data.polygons)


# ================================================================== the family

RACE_IN = dict(african=.26, asian=.14, caucasian=.60)   # MakeHuman has no South-Asian preset: blend
TIERS = {
    'hd': dict(skin=2048, clo=2048, hair=1024, eye=256, card=512, eyes='high-poly', body='base', dec=None),
    'light': dict(skin=512, clo=512, hair=512, eye=128, card=256, eyes='low-poly', body='proxy', dec=.34),
}
SOLE = .014     # chappal sole thickness (m): the body stands on it

LEFT_ARM = ['upperarm_l', 'lowerarm_l', 'hand_l'] + [f'{f}_0{k}_l' for f in FINGERS for k in (1, 2, 3)]


def arm_weight(rig, W, side='l'):
    bones = [b.replace('_l', '_' + side) for b in LEFT_ARM]
    return W[:, [rig.bi[b] for b in bones]].sum(1)


def arm_t(rig, v, side='l'):
    S, E = rig.head['upperarm_' + side], rig.head['lowerarm_' + side]
    d = E - S
    return (v - S) @ d / d.dot(d)


def moustache_mask(p):
    """Dad's moustache on CANONICAL base-mesh positions (dm). p (...,3) -> 0..1"""
    x, y, z = np.abs(p[..., 0]), p[..., 1], p[..., 2]
    top = 6.828 - 1.3 * x ** 2
    bot = 6.712 - .9 * np.maximum(0, x - .10) ** 1.25
    m = smoothstep(bot - .008, bot + .016, y) * smoothstep(top + .004, top - .026, y)
    m *= smoothstep(.30, .25, x) * smoothstep(1.05, 1.2, z)
    return m


def stubble_mask(p):
    x, y, z = np.abs(p[..., 0]), p[..., 1], p[..., 2]
    m = smoothstep(7.0, 6.82, y + .2 * np.maximum(0, .4 - x)) * smoothstep(5.95, 6.15, y + .25 * (z < .9))
    m *= smoothstep(-.2, .2, z) * smoothstep(.78, .68, x * (z < .5) + x * .8 * (z >= .5))
    return m


def lips_mask(p):
    x, y, z = np.abs(p[..., 0]), p[..., 1], p[..., 2]
    e = (x / .245) ** 2 + ((y - 6.648) / .072) ** 2
    return smoothstep(1.0, .75, e) * smoothstep(1.36, 1.45, z)


def bindi_mask(p):
    x, y, z = p[..., 0], p[..., 1], p[..., 2]
    d = np.sqrt(x ** 2 + (y - 7.56) ** 2)
    return smoothstep(.042, .033, d) * (z > 1.0)


def eye_texture(size, iris=(.16, .095, .06)):
    img = load_img(asset('data/eyes/materials/brown_eye.png'), size)
    rgb = s2l(img[..., :3])
    # iris: the saturated reddish part -> darker brown; whites a touch warmer/darker
    sat = rgb.max(-1) - rgb.min(-1)
    lum = (rgb * [.2126, .7152, .0722]).sum(-1)
    irism = smoothstep(.06, .16, sat)
    newi = s2l(np.array(iris, np.float32)) * (lum / (np.median(lum[irism > .5]) + 1e-4))[..., None]
    white = rgb * np.array([.78, .72, .66])
    out = white * (1 - irism[..., None]) + newi * irism[..., None]
    return save_img(np.concatenate([l2s(out), img[..., 3:4]], -1), f'eye_{size}', fmt='png')


def card_texture(rel, size, color, name):
    """alpha-card (brows/lashes/hair) recoloured to `color` (sRGB), alpha kept."""
    img = load_img(asset(rel), size)
    rgb = s2l(img[..., :3])
    lum = (rgb * [.2126, .7152, .0722]).sum(-1)
    d = np.clip(lum / (np.median(lum[img[..., 3] > .5]) + 1e-4), .3, 2.5) ** .5
    out = s2l(np.array(color, np.float32))[None, None] * d[..., None]
    a = img[..., 3:4]
    return save_img(np.concatenate([l2s(out), a], -1), name, fmt='png')


def hair_texture(asset_obj, rel, size, color, name, grey=0.0, grey_fn=None, seed=1):
    img = load_img(asset(rel), size)
    rgb = s2l(img[..., :3])
    lum = (rgb * [.2126, .7152, .0722]).sum(-1)
    a = img[..., 3]
    d = np.clip(lum / (np.median(lum[a > .5]) + 1e-4), .25, 3.0) ** .7
    out = s2l(np.array(color, np.float32))[None, None] * d[..., None]
    if grey > 0 and grey_fn is not None:
        P, M = raster(asset_obj.faces, asset_obj.fuv, asset_obj.vt, asset_obj.canon, size)
        P = dilate(P, M, 6)
        g = grey_fn(P) * grey
        rng = np.random.default_rng(seed)
        streak = blur((rng.random((size, size)) > .9).astype(np.float32), 1)
        g = np.clip(g * streak * .7, 0, .45)[..., None]
        out = out * (1 - g) + s2l(np.array((.55, .54, .52), np.float32)) * d[..., None] * g
    return save_img(np.concatenate([l2s(out), a[..., None]], -1), name, fmt='png')


def man_human():
    return Human(gender=1, age_years=46, muscle=.46, weight=.62, height=.42, race=RACE_IN,
                 details={'nose/nose-flaring-incr': .45, 'nose/nose-width1-incr': .25, 'nose/nose-volume-incr': .25,
                          'nose/nose-hump-incr': .25, 'nose/nose-point-down': .2,
                          'mouth/mouth-lowerlip-volume-incr': .35, 'mouth/mouth-upperlip-volume-incr': .15,
                          'eyebrows/eyebrows-trans-down': .3, 'eyebrows/eyebrows-angle-down': .2,
                          'eyes/l-eye-bag-incr': .35, 'eyes/r-eye-bag-incr': .35,
                          'eyes/l-eye-height2-decr': .15, 'eyes/r-eye-height2-decr': .15,
                          'cheek/l-cheek-bones-incr': .2, 'cheek/r-cheek-bones-incr': .2,
                          'chin/chin-width-incr': .2, 'head/head-fat-incr': .25, 'neck/neck-double-incr': .2,
                          'stomach/stomach-pregnant-incr': .28, 'head/head-age-incr': .2})


def man_skin_texture(h, size, tone=(.545, .38, .275)):
    pm = body_posmap(h, size)
    P, M = pm
    lin = tone_skin('data/skins/middleage_asian_male/middleage_lightskinned_male_diffuse2.png', tone, size, pm)
    lips = lips_mask(P)
    lum = (lin * [.2126, .7152, .0722]).sum(-1, keepdims=True)
    lipc = lum * np.array([1.12, .86, .8]) * .92          # brownish, less pink
    lin = lin * (1 - lips[..., None] * .7) + lipc * lips[..., None] * .7
    n = noise2((size, size), size / 6, seed=3, octaves=2)
    st = stubble_mask(P) * (1 - lips)
    lin *= 1 - (.30 * st * (.55 + .45 * n))[..., None]
    mm = moustache_mask(P)
    lin *= 1 - (.55 * mm)[..., None]
    return save_img(l2s(lin), f'man_skin_{size}')


def moustache_texture(h, size, seed=7):
    """RGBA in the body UV layout: dark hair where moustache_mask is set (alpha cut-out)."""
    P, M = body_posmap(h, size)
    m = moustache_mask(P)
    x, y = P[..., 0], P[..., 1]
    q = x * 1.0 - .55 * np.sign(x) * (y - 7.6)             # strands slant down and outwards
    rng = np.random.default_rng(seed)
    ph = rng.random(4096) * 6.283
    k = np.floor(q / .0085).astype(np.int64) % 4096
    strand = .5 + .5 * np.sin(q / .0085 * 6.283 + ph[k])
    fine = noise2((size, size), size / 3, seed=seed, octaves=1)
    a = m * (.72 + .28 * strand) * (.8 + .4 * fine)
    a = np.clip((a - .18) * 1.6, 0, 1)
    col = np.array([.045, .036, .03]) * (.7 + .6 * strand[..., None])
    grey = (rng.random((size, size)) > .965) & (m > .3)
    col[grey] = [.32, .31, .3]
    col[a <= 0] = [.045, .036, .03]          # flat where invisible: the png compresses far better
    return save_img(np.concatenate([col, a[..., None]], -1), f'moustache_{size}', fmt='png')


def man_clothes_texture(clo, rig, size, cut):
    src = load_img(asset('data/clothes/male_casualsuit01/male_casualsuit01_diffuse.png'), size)[..., :3]
    lin = s2l(src)
    P, M = raster(clo.faces, clo.fuv, clo.vt, clo.v, size)
    P = dilate(P, M, 10)
    u = (np.arange(size) + .5)[None, :] / size * np.ones((size, 1))
    shirt = (u < .345) | (u > .71)
    shirt_c = recolor(lin, (.505, .47, .345), amount=.85, hp=18)
    n = noise2((size, size), size / 4, seed=11, octaves=2)
    shirt_c *= (.94 + .12 * n)[..., None]
    trs = recolor(lin, (.155, .145, .135), amount=.55, hp=8)
    jy = P[..., 1][(~shirt) & M]
    belt = (~shirt) & (P[..., 1] > jy.max() - .40)
    belt_c = recolor(lin, (.13, .085, .06), amount=.8, hp=6)
    buckle = belt & (np.abs(P[..., 0]) < .32) & (P[..., 2] > .6)
    out = np.where(shirt[..., None], shirt_c, trs)
    out = np.where(belt[..., None], belt_c, out)
    out = np.where(buckle[..., None], s2l(np.array([.42, .40, .36]))[None, None] * np.ones_like(out), out)
    # half-sleeve hem: a darker folded band and a stitch line just above the cut
    for side in ('l', 'r'):
        t = arm_t(rig, P, side)
        onarm = shirt & (u > .71) & ((P[..., 0] > 1.5) if side == 'l' else (P[..., 0] < -1.5))
        band = onarm & (t > cut - .09)
        out = np.where(band[..., None], out * .82, out)
        st = onarm & (np.abs(t - (cut - .085)) < .006)
        out = np.where(st[..., None], out * .6, out)
    return save_img(l2s(out), f'man_clothes_{size}')


SLEEVE_CUT = .62     # half sleeve ends at this fraction of the upper arm (shoulder->elbow)


def build_man(tier='hd', tag='dad'):
    T = TIERS[tier]
    h = man_human()
    rig = Rig(h)
    P = Person(h, rig)
    P.tier = tier
    clo = fit('data/clothes/male_casualsuit01/male_casualsuit01.mhclo', h)
    clo.W = rig.asset_weights(clo)
    # --- half sleeves: cut both sleeves, flare the hem a little
    cut_f = np.zeros(len(clo.faces), bool)
    for s in ('l', 'r'):
        aw = arm_weight(rig, clo.W, s)
        t = arm_t(rig, clo.v, s)
        bad = (aw > .5) & (t > SLEEVE_CUT)
        cut_f |= np.array([bad[f].any() for f in clo.faces])
        S, E = rig.head['upperarm_' + s], rig.head['lowerarm_' + s]
        ax = nrm(E - S)
        fl = np.clip((t - (SLEEVE_CUT - .3)) / .3, 0, 1) * (aw > .5)
        rel = clo.v - S
        radial = rel - np.outer(rel @ ax, ax)
        rl = np.linalg.norm(radial, axis=1, keepdims=True) + 1e-6
        clo.v = clo.v + radial / rl * (fl * .07)[:, None]
    clo = sub_asset(clo, ~cut_f)
    dele = set(clo.mhclo['delete'])
    bW = rig.W
    for s in ('l', 'r'):
        aw = arm_weight(rig, bW, s)
        t = arm_t(rig, h.co, s)
        keep = np.nonzero((aw > .5) & (t > SLEEVE_CUT - .14))[0]
        dele -= set(keep.tolist())
    sk = man_skin_texture(h, T['skin'])
    skin = tex_material(f'{tag}_skin_{tier}', sk, rough=.55)
    if T['body'] == 'base':
        fids = [i for i in h.body_faces if not any(v in dele for v in h.base['faces'][i])]
        body = body_asset(h, fids)
        body = sub_asset(body, np.arange(len(body.faces)))
        body.W = bW[body.vmap]
    else:
        body = fit('data/proxymeshes/male1591/male1591.proxy', h)
        dmask = np.zeros(len(h.co), bool)
        dmask[list(dele)] = True
        vdel = dmask[body.refs].all(1)
        body = sub_asset(body, np.array([not vdel[f].all() for f in body.faces]))
    P.add('body', body, skin, split=True)
    nmap = asset('data/clothes/male_casualsuit01/male_casualsuit01_normal.png') if tier == 'hd' else None
    clotex = man_clothes_texture(clo, rig, T['clo'], SLEEVE_CUT)
    if T['dec']:
        clo = decimate_asset(clo, T['dec'], 'clo_dec')
    P.add('clothes', clo, tex_material(f'{tag}_clothes_{tier}', clotex, normal=nmap, rough=.85, double=True, spec=.15), split=True)
    hair = fit('data/hair/short04/short04.mhclo', h)
    htex = hair_texture(hair, 'data/hair/short04/short04_diffuse.png', T['hair'], (.05, .042, .036), f'man_hair_{T["hair"]}',
                        grey=1.0, grey_fn=lambda p: smoothstep(.6, .8, np.abs(p[..., 0])) * smoothstep(7.9, 7.4, p[..., 1]))
    P.add('hair', hair, tex_material(f'{tag}_hair_{tier}', htex, alpha=True, double=True, rough=.5))
    eyes = fit(f'data/eyes/{T["eyes"]}/{T["eyes"]}.mhclo', h)
    P.add('eyes', eyes, tex_material(f'{tag}_eyes_{tier}', eye_texture(T['eye']), alpha=True, rough=.2, spec=.5))
    brows = fit('data/eyebrows/eyebrow012/eyebrow012.mhclo', h)
    P.add('brows', brows, tex_material(f'{tag}_brows_{tier}', card_texture('data/eyebrows/eyebrow012/eyebrow012.png', T['card'], (.06, .05, .045), f'man_brows_{T["card"]}'),
                                      alpha=True, double=True))
    lashes = fit('data/eyelashes/eyelashes02/eyelashes02.mhclo', h)
    P.add('lashes', lashes, tex_material(f'{tag}_lashes_{tier}', card_texture('data/eyelashes/eyelashes02/eyelashes02.png', T['card'], (.04, .035, .03), f'man_lashes_{T["card"]}'),
                                        alpha=True, double=True))
    # --- moustache: a shell of the upper-lip skin faces, offset outwards, alpha-cut hair texture
    src = body
    mv = moustache_mask(src.canon)
    fm = np.array([mv[f].max() > .02 for f in src.faces])
    ms = sub_asset(src, fm, 'moustache')
    vn = vertex_normals(ms.v, ms.faces)
    mm = moustache_mask(ms.canon)
    ms.v = ms.v + vn * (.005 + .013 * np.clip(mm * 1.4, 0, 1))[:, None]
    P.add('moustache', ms, tex_material(f'{tag}_moustache_{tier}', moustache_texture(h, min(T['skin'], 1024)), alpha=True, double=True, rough=.6))
    return P


def pose_man_idle(rig):
    rig.reset()
    rig.fk()
    for s, sx in (('l', 1), ('r', -1)):
        rig.rotate('clavicle_' + s, rotm((0, 0, 1), -sx * .10))
        rig.fk()
        S = rig.gpos('upperarm_' + s)
        wr = S + np.array([sx * .62, -4.72, .32])
        ik_arm(rig, s, wr, (sx * .3, 0, -1), nrm((sx * .06, -1, .14)), (-sx, 0, -.12))
        for f, a in (('index', (.22, .3, .2)), ('middle', (.28, .38, .25)), ('ring', (.34, .42, .28)),
                     ('pinky', (.42, .45, .3)), ('thumb', (.05, .25, .15))):
            curl(rig, s, f, a)
        rig.rotate('thigh_' + s, rotm((0, 0, 1), -sx * .035))
        rig.rotate('foot_' + s, rotm((0, 0, 1), sx * .035))
    rig.rotate('neck_01', rotm((1, 0, 0), .05))
    rig.fk()


# ------------------------------------------------------------------ phone pose (dad, left hand)

PHONE = (.152, .072, .0095)    # length, width, thickness (m)


def ear_point(P, pos, side='l'):
    """outermost posed point of the ear (MH space) + head-surface normal there"""
    b = P.pieces[0].asset
    c = b.canon
    sx = 1 if side == 'l' else -1
    m = (c[:, 0] * sx > .55) & (c[:, 1] > 6.9) & (c[:, 1] < 7.5) & (c[:, 2] > -.4) & (c[:, 2] < .6)
    idx = np.nonzero(m)[0]
    p = pos['body'][idx]
    i = np.argmax(p[:, 0] * sx)
    return p[i], idx


def pose_man_phone(P, phone_tilt=.85):
    """idle pose + left hand flat on the left side of the head holding a phone.
    returns phone frame (centre, L, Wd, N) in MH space (dm)."""
    rig = P.rig
    pose_man_idle(rig)
    pos = P.posed()
    ear, _ = ear_point(P, pos)
    head_c = rig.gpos('head')
    N = nrm(np.array([1.0, 0, .32]))                      # out of the head side, a bit forward
    L = nrm(np.array([0, 1.0, -phone_tilt]))              # phone long axis, bottom -> top (speaker at the ear)
    L = nrm(L - N * L.dot(N))
    Wd = np.cross(N, L)
    half_t = PHONE[2] * 10 / 2
    c = ear + N * (half_t + .02) - L * .52
    # push out until the phone's front face clears the head (skin + hair)
    face_pts = np.concatenate([pos['body'], pos['hair']])
    rel = face_pts - c
    inside = (np.abs(rel @ L) < PHONE[0] * 5 + .05) & (np.abs(rel @ Wd) < PHONE[1] * 5 + .05)
    pen = (rel[inside] @ N).max() + half_t if inside.any() else -1
    if pen > -.03:
        c = c + N * (pen + .03)
    # hand: palm on the phone back, fingers along it toward the top
    s = 'l'
    body = P.pieces[0].asset
    pr = palm_point(rig, s, body.W, body.v)
    H0, hd0, pn0 = hand_rest(rig, s)
    hand_dir = nrm(L * .92 - Wd * .15 + N * .05)
    palm_n = -N
    Rh = frame(hand_dir, palm_n) @ frame(hd0, pn0).T
    palm_target = c + N * (half_t + .03)
    wrist = palm_target - Rh @ (pr - H0)
    for f, a in (('index', (.12, .2, .1)), ('middle', (.12, .2, .1)), ('ring', (.15, .22, .12)),
                 ('pinky', (.2, .25, .15)), ('thumb', (.0, .1, .05))):
        curl(rig, s, f, a)
    # palm surface vertices (rest) -> where do they land? iterate the wrist target until the
    # posed palm centre sits on the phone back
    wi = body.W[:, rig.bi['hand_' + s]]
    rel = body.v - H0
    Lh = np.linalg.norm(rig.head['middle_01_' + s] - H0)
    along = rel @ hd0
    sel = (wi > .6) & (along > .25 * Lh) & (along < .95 * Lh) & ((rel @ pn0) > 0)
    for it in range(4):
        ik_arm(rig, s, wrist, (.55, -1, .45), hand_dir, palm_n, twist_share=.55)
        rig.fk()
        pv = rig.skin(body.v[sel], body.W[sel])
        pc = pv.mean(0)
        # palm surface height along N: the most head-ward palm verts
        d = palm_target - pc
        d_n = ((pv - palm_target) @ N).min()
        corr = d - N * d.dot(N) - N * d_n
        wrist = wrist + corr
    ik_arm(rig, s, wrist, (.55, -1, .45), hand_dir, palm_n, twist_share=.55)
    rig.fk()
    pv = rig.skin(body.v[sel], body.W[sel])
    pc = pv.mean(0)
    print('[mh] phone: palm centre off target by', np.round(pc - palm_target, 3), flush=True)
    # the phone sits under the palm (whatever the IK reached), shifted a bit toward the mouth
    lowest = ((pv - pc) @ N).min()
    c = pc + N * (lowest - half_t - .012) - L * .2
    rel = face_pts - c
    inside = (np.abs(rel @ L) < PHONE[0] * 5) & (np.abs(rel @ Wd) < PHONE[1] * 5)
    pen = (rel[inside] @ N).max() + half_t if inside.any() else -1
    print('[mh] phone vs head clearance (dm, <0 ok):', round(float(pen), 3), flush=True)
    return c, L, Wd, N


def box_mesh(c, ax, ay, az, size):
    """box vertices/faces (MH space) centred at c with axes ax, ay, az and full sizes"""
    hx, hy, hz = size[0] / 2, size[1] / 2, size[2] / 2
    vs = []
    for i in (-1, 1):
        for j in (-1, 1):
            for k in (-1, 1):
                vs.append(c + ax * hx * i + ay * hy * j + az * hz * k)
    f = [[0, 1, 3, 2], [4, 6, 7, 5], [0, 4, 5, 1], [2, 3, 7, 6], [0, 2, 6, 4], [1, 5, 7, 3]]
    return np.array(vs), f


# ------------------------------------------------------------------ chappals (game space, built on the posed feet)

def _hull2(pts):
    pts = sorted(set(map(tuple, np.round(pts, 5))))
    if len(pts) < 3:
        return np.array(pts)

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo, up = [], []
    for p in pts:
        while len(lo) >= 2 and cross(lo[-2], lo[-1], p) <= 0:
            lo.pop()
        lo.append(p)
    for p in reversed(pts):
        while len(up) >= 2 and cross(up[-2], up[-1], p) <= 0:
            up.pop()
        up.append(p)
    return np.array(lo[:-1] + up[:-1])


def flat_tube(path, nrms, w, t, sides=8):
    """flattened tube along game-space path; nrms: surface normal per point (strap lies flat on it)"""
    path = np.asarray(path)
    vs, fs = [], []
    n = len(path)
    for i in range(n):
        tg = nrm(path[min(i + 1, n - 1)] - path[max(i - 1, 0)])
        up = nrm(nrms[i] - tg * np.dot(nrms[i], tg))
        sd = np.cross(tg, up)
        for k in range(sides):
            a = 2 * math.pi * k / sides
            vs.append(path[i] + sd * math.cos(a) * w / 2 + up * math.sin(a) * t / 2)
    for i in range(n - 1):
        for k in range(sides):
            a, b = i * sides + k, i * sides + (k + 1) % sides
            fs.append([a, b, b + sides, a + sides])
    fs.append(list(range(sides))[::-1])
    fs.append([(n - 1) * sides + k for k in range(sides)])
    return np.array(vs), fs


def chappal(foot_pts, foot_nrm, floor=0.0, sole=SOLE, side=1, name='ch', sole_mat=None, strap_mat=None, heading=None):
    """foot_pts/foot_nrm: posed game-space foot vertices/normals. Returns blender objects."""
    lowy = foot_pts[:, 1].min()
    contact = foot_pts[foot_pts[:, 1] < lowy + .03]
    hull = _hull2(contact[:, [0, 2]])
    c = hull.mean(0)
    # offset the hull outward ~6 mm, smooth it
    out = []
    for i in range(len(hull)):
        d = hull[i] - c
        out.append(hull[i] + d / (np.linalg.norm(d) + 1e-9) * .006)
    out = np.array(out)
    # resample to a smooth outline (32 pts by angle)
    ang = np.arctan2(out[:, 1] - c[1], out[:, 0] - c[0])
    o = np.argsort(ang)
    ang, out = ang[o], out[o]
    A = np.linspace(-math.pi, math.pi, 33)[:-1]
    rr = np.linalg.norm(out - c, axis=1)
    rad = np.interp(A, ang, rr, period=2 * math.pi)
    rad = np.convolve(np.r_[rad[-2:], rad, rad[:2]], np.ones(5) / 5, 'valid')
    ring = np.stack([c[0] + np.cos(A) * rad, c[1] + np.sin(A) * rad], 1)
    nr = len(ring)
    vs = [[p[0], floor, p[1]] for p in ring] + [[p[0], floor + sole, p[1]] for p in ring]
    vs += [[c[0], floor, c[1]], [c[0], floor + sole, c[1]]]
    fs = []
    for i in range(nr):
        j = (i + 1) % nr
        fs.append([i, j, nr + j, nr + i])
        fs.append([2 * nr, j, i])
        fs.append([2 * nr + 1, nr + i, nr + j])
    objs = [make_mesh(name + '_sole', np.array(vs), fs, mat=sole_mat, smooth=False)]
    _recalc(objs[-1])
    # straps: V from the toe post to both sides of the forefoot
    F = heading if heading is not None else nrm(np.r_[foot_pts[np.argmax(foot_pts @ [0, 0, -1])][[0, 2]] - c, ])
    F3 = nrm(np.array([F[0], 0, F[1]])) if len(F) == 2 else nrm(F)
    Sx = np.cross(F3, [0, 1, 0])           # to the foot's right
    proj = (foot_pts - [c[0], 0, c[1]]) @ F3
    Lf0, Lf1 = proj.min(), proj.max()
    lat = (foot_pts - [c[0], 0, c[1]]) @ Sx
    def onfoot(a, l):
        """point on the foot top: along a (0 heel..1 toe), lateral l (-1..1, + = foot's right)"""
        m = np.abs(proj - (Lf0 + (Lf1 - Lf0) * a)) < .012
        cand = np.nonzero(m)[0]
        lm = lat[cand]
        x = lm.min() + (lm.max() - lm.min()) * (l + 1) / 2
        d = np.abs(lm - x)
        near = cand[d < max(.008, d.min() + .004)]
        i = near[np.argmax(foot_pts[near, 1])]
        return foot_pts[i], foot_nrm[i]
    for k, a0 in enumerate((.66,)):
        pts, ns = [], []
        for l in np.linspace(-1, 1, 9):
            p, n_ = onfoot(a0 - .03 * abs(l), l * .97)
            pts.append(p + n_ * .004)
            ns.append(n_)
        P_ = np.array(pts)
        # smooth the path, ends tucked into the sole
        for _ in range(2):
            P_[1:-1] = (P_[:-2] + 2 * P_[1:-1] + P_[2:]) / 4
        for e in (0, -1):
            P_[e][1] = floor + sole * .5
        v, f = flat_tube(P_, ns, .026, .004)
        objs.append(make_mesh(f'{name}_strap{k}', v, f, mat=strap_mat))
    return objs


def _recalc(ob):
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(ob.data)
    bm.free()


# ------------------------------------------------------------------ node assembly

def mk(name, a, verts, mask, mat):
    """blender object from the faces of Asset a selected by mask, with GAME-space verts"""
    idx = np.nonzero(mask)[0]
    sub = sub_asset(Asset(verts, a.faces, a.fuv, a.vt, a.refs, a.w), idx)
    return make_mesh(name, sub.v, sub.faces, sub.fuv, sub.vt, mat)


def feet_chappals(P, pos_game, tag, floor=0.0):
    body = P.pieces[0].asset
    v = pos_game['body']
    vn = vertex_normals(v, body.faces)
    sole = flat_material('chappal_sole', (.045, .032, .024), rough=.7)
    strap = flat_material('chappal_strap', (.075, .045, .028), rough=.55)
    objs = []
    for s, side in (('l', -1), ('r', 1)):     # game: left foot at -x
        w = body.W[:, P.rig.bi['foot_' + s]] + body.W[:, P.rig.bi['ball_' + s]]
        m = w > .5
        rig = P.rig
        hd = rig.gpos('ball_' + s, 'tail') - rig.gpos('foot_' + s)
        hd = to_game(hd[None])[0] - to_game(np.zeros((1, 3)))[0]
        objs += chappal(v[m], vn[m], floor=floor, side=side, name=f'{tag}_ch{s}', sole_mat=sole, strap_mat=strap,
                        heading=nrm(np.array([hd[0], 0, hd[2]])))
    return objs


def phone_objs(c, L, Wd, N, off, name='phone'):
    """phone in the left hand: body + screen (screen faces the head = -N). MH-space frame -> game"""
    body_m = flat_material('phone', (.012, .013, .015), rough=.35)
    scr_m = flat_material('phone_screen', (0, 0, 0), emit=(.55, .78, 1.0), strength=1.0)
    v, f = box_mesh(c, L, Wd, N, (PHONE[0] * 10, PHONE[1] * 10, PHONE[2] * 10))
    o1 = make_mesh(name, to_game(v, off=off), f, mat=body_m, smooth=False)
    _recalc(o1)
    sc = c - N * (PHONE[2] * 5 + .004)
    v, f = box_mesh(sc, L, Wd, N, (PHONE[0] * 9.2, PHONE[1] * 8.8, .006))
    o2 = make_mesh(name + '_screen', to_game(v, off=off), f, mat=scr_m, smooth=False)
    _recalc(o2)
    return [o1, o2]


DAD_ARM_PIVOT = (-.172, 1.372, .006)


def dad_nodes(tier, report=None):
    """builds dad, dad_arm_down, dad_arm in the current blender scene. -> (dad, arm_down, arm_up, info)"""
    P = build_man(tier, 'dad')
    pose_man_idle(P.rig)
    down = P.posed()
    ymin = down['body'][:, 1].min()
    off = np.array([0, -ymin * .1 + SOLE, 0])
    sh_idle = to_game(P.rig.gpos('upperarm_l')[None], off=off)[0]
    pc, L, Wd, N = pose_man_phone(P)
    up = P.posed()
    body_objs, ad, au = [], [], []
    gdown = {}
    for p in P.pieces:
        a = p.asset
        gd = to_game(down[p.name], off=off)
        gdown[p.name] = gd
        if p.split:
            gu = to_game(up[p.name], off=off)
            aw = arm_weight(P.rig, a.W, 'l')
            farm = np.array([aw[f].mean() > .5 for f in a.faces])
            if (~farm).any():
                body_objs.append(mk(f'dad_{p.name}', a, gd, ~farm, p.mat))
            if farm.any():
                ad.append(mk(f'dad_ad_{p.name}', a, gd, farm, p.mat))
                fb = smoothstep(.5, .92, aw)
                ad_v = gd + (gu - gd) * fb[:, None]
                au.append(mk(f'dad_au_{p.name}', a, ad_v, farm, p.mat))
        else:
            body_objs.append(make_mesh(f'dad_{p.name}', gd, a.faces, a.fuv, a.vt, p.mat))
    body_objs += feet_chappals(P, gdown, 'dad')
    au += phone_objs(pc, L, Wd, N, off)
    dad = join_node(body_objs, 'dad', 'dad', (0, 0, 0))
    armd = join_node(ad, 'dad_arm_down', 'dad_arm_down', DAD_ARM_PIVOT)
    arm = join_node(au, 'dad_arm', 'dad_arm', DAD_ARM_PIVOT)
    for o in (arm, armd):
        o.visible_shadow = False
        o.visible_diffuse = False
        o.visible_glossy = False
    info = dict(shoulder_idle=sh_idle.round(3).tolist(), tris=dict(dad=ob_tris(dad), dad_arm=ob_tris(arm), dad_arm_down=ob_tris(armd)),
                height=float(to_game(down['body'], off=off)[:, 1].max()))
    print('[mh] dad', tier, info, flush=True)
    return dad, armd, arm, P, info


def occluder(name, center, size, mat=None, rot=None):
    """bake-only occluder: metaball cube (Cycles renders it, the glTF exporter skips it)"""
    import bpy, bl
    mb = bpy.data.metaballs.new(name)
    mb.resolution = .05
    mb.render_resolution = .04
    el = mb.elements.new(type='CUBE')
    el.radius = .03
    el.size_x, el.size_y, el.size_z = size[0] / 2, size[2] / 2, size[1] / 2
    ob = bpy.data.objects.new(name, mb)
    ob.location = bl.gv(*center)
    if rot is not None:
        ob.rotation_euler = bl.grot(*rot).to_euler()
    bpy.context.scene.collection.objects.link(ob)
    if mat is not None:
        mb.materials.append(mat)
    return ob


def qa_render(path, eye, look, hide=(), lens=35, res=(480, 640), samples=16, bright=True):
    """evenly lit inspection render (hides lights/occluders and objects named in hide)"""
    import bpy, bl
    sc = bpy.context.scene
    w = sc.world.node_tree.nodes['Background']
    old = tuple(w.inputs[0].default_value), w.inputs[1].default_value
    if bright:
        w.inputs[0].default_value = (.4, .4, .42, 1)
        w.inputs[1].default_value = 1.0
    hidden = []
    for o in sc.objects:
        if o.name in hide or o.name.startswith('occ_') or (bright and o.type == 'LIGHT'):
            if not o.hide_render:
                o.hide_render = True
                hidden.append(o)
    try:
        bl.preview(path, eye, look, lens=lens, res=res, samples=samples)
    finally:
        for o in hidden:
            o.hide_render = False
        w.inputs[0].default_value = old[0]
        w.inputs[1].default_value = old[1]


# ------------------------------------------------------------------ seated poses (car)

def body_part_mask(P, bones, thr=.5):
    b = P.pieces[0].asset
    return b.W[:, [P.rig.bi[x] for x in bones]].sum(1) > thr


def pose_seated_legs(rig, a, shin=.22, spread=.06, splay=.05):
    """thighs pitched forward by a (rad), shins tilted forward by `shin` from vertical, feet flat"""
    for s, sx in (('l', 1), ('r', -1)):
        rig.R['thigh_' + s] = rotm((0, 0, 1), sx * spread) @ rotm((1, 0, 0), -a)
        b = a - shin
        rig.R['calf_' + s] = rotm((1, 0, 0), b)
        rig.R['foot_' + s] = rotm((0, 1, 0), sx * splay) @ rotm((1, 0, 0), shin)
    rig.fk()


def fit_seat(P, seat_y, floor_y, hip_z, lean, shin=.22, spread=.06, extra=None):
    """search the thigh pitch so the feet reach the floor while the buttocks rest on the seat.
    returns game offset (node-local). extra(rig) applies the upper-body pose."""
    rig = P.rig
    h = P.h
    ids = h.group_verts('body')

    class _B:
        pass
    body = _B()
    body.v, body.W = h.co[ids], rig.W[ids]
    bsum = lambda names: body.W[:, [rig.bi[x] for x in names]].sum(1)
    lower = ~(bsum(['pelvis', 'thigh_l', 'thigh_r']) > .5)
    feet = bsum(['foot_l', 'foot_r', 'ball_l', 'ball_r']) > .5
    best = None
    for a in np.linspace(.85, 1.75, 37):
        rig.reset()
        pose_seated_legs(rig, a, shin, spread)
        rig.rotate('spine_01', rotm((1, 0, 0), -lean))
        rig.fk()
        v = rig.skin(body.v, body.W)
        butt = v[~lower][:, 1].min()
        foot = v[feet][:, 1].min()
        err = abs((foot - butt) * .1 - (floor_y - seat_y))
        if best is None or err < best[0]:
            best = (err, a, butt)
    err, a, butt = best
    rig.reset()
    pose_seated_legs(rig, a, shin, spread)
    rig.rotate('spine_01', rotm((1, 0, 0), -lean))
    rig.fk()
    if extra:
        extra(rig)
    hip = (rig.gpos('thigh_l') + rig.gpos('thigh_r')) / 2
    g0 = to_game(np.array([[0, butt, 0], hip]))
    off = np.array([-g0[1, 0], seat_y - g0[0, 1], hip_z - g0[1, 2]])
    print(f'[mh] seat fit: thigh pitch {a:.2f} rad, foot/floor err {err * 100:.1f} cm', flush=True)
    return off, a


def to_mh(g, off):
    g = np.asarray(g, float) - off
    return np.array([-g[0], g[1], -g[2]]) * 10


WHEEL_C = np.array([.006, .870, -.488])        # driver-node-local wheel centre (car.py / world.js)
WHEEL_AX = nrm(np.array([0, .315, .949]))      # wheel axis, toward the driver
WHEEL_R, RIM_R = .183, .027


def rim_dist(p):
    """distance (m) of game points from the rim tube centre-line"""
    g = p - WHEEL_C
    h = g @ WHEEL_AX
    inpl = g - np.outer(h, WHEEL_AX)
    return np.hypot(np.linalg.norm(inpl, axis=1) - WHEEL_R, h)


GRIP = (1.05, 1.35, .85)


def pose_driver(P, lean=.12, hip_z=.10):
    rig = P.rig
    off, a = fit_seat(P, seat_y=.445, floor_y=.004, hip_z=hip_z, lean=lean, shin=.12, spread=.07)
    body = P.pieces[0].asset
    rig.rotate('neck_01', rotm((1, 0, 0), lean * .6))
    rig.fk()
    # slide the whole driver along z so the wheel grips are within a comfortable reach
    a_ = np.linalg.norm(rig.head['lowerarm_l'] - rig.head['upperarm_l']) + np.linalg.norm(rig.head['hand_l'] - rig.head['lowerarm_l'])
    R = .84 * a_ * .1
    dzs = []
    for s, sx in (('r', 1), ('l', -1)):
        radial = nrm(np.array([sx * .866, .474, -.157]))
        wt = WHEEL_C + radial * (WHEEL_R + .03) + WHEEL_AX * .07
        S = to_game(rig.gpos('upperarm_' + s)[None], off=off)[0]
        dx, dy = S[0] - wt[0], S[1] - wt[1]
        dzs.append(wt[2] + math.sqrt(max(R * R - dx * dx - dy * dy, .01)) - S[2])
    off = off + np.array([0, 0, np.mean(dzs)])
    print(f'[mh] driver slid {np.mean(dzs) * 100:.1f} cm along z (hip z {hip_z + np.mean(dzs):.3f})', flush=True)
    grip_wheel(P, off, 0.0, verbose=True)
    return off


def grip_wheel(P, off, steer=0.0, sides=(('r', 1), ('l', -1)), verbose=False, iters=5):
    """both hands grip the wheel rim (wheel turned by `steer` rad about its axis, + = counter-clockwise
    seen by the driver). Uses the rig's current torso pose."""
    rig = P.rig
    body = P.pieces[0].asset
    rig.fk()
    for s, sx in sides:         # game +x = person's right
        radial = rotm(WHEEL_AX, steer) @ nrm(np.array([sx * .866, .474, -.157]))
        grip = WHEEL_C + radial * WHEEL_R
        tang = np.cross(WHEEL_AX, radial)
        # palm on the outer side of the rim, fingers over the front, thumb inside
        palm_t = grip + WHEEL_AX * (RIM_R + .008) - radial * .042
        hd_g = nrm(radial * 1.0 + WHEEL_AX * .15 - tang * sx * .15)
        pn_g = nrm(-WHEEL_AX)
        Mh = lambda v: np.array([-v[0], v[1], -v[2]])
        hand_dir, palm_n = Mh(hd_g), Mh(pn_g)
        H0, hd0, pn0 = hand_rest(rig, s)
        pr = palm_point(rig, s, body.W, body.v)
        Rh = frame(hand_dir, palm_n) @ frame(hd0, pn0).T
        wrist = to_mh(palm_t, off) - Rh @ (pr - H0)
        sel = (body.W[:, rig.bi['hand_' + s]] > .6)
        knuck_t = to_mh(grip + WHEEL_AX * (RIM_R + .011) + radial * .006, off)
        for it in range(iters):
            ik_arm(rig, s, wrist, (-sx * 1.0, -.8, -.4), hand_dir, palm_n, twist_share=.5)
            K = (rig.gpos(f'index_01_{s}') + rig.gpos(f'pinky_01_{s}')) / 2
            err = knuck_t - K
            wrist = wrist + err
        ik_arm(rig, s, wrist, (-sx * 1.0, -.8, -.4), hand_dir, palm_n, twist_share=.5)
        # a firm grip: fingers wrap the rim from behind, over its outer edge to the front
        fsel = body.W[:, [rig.bi[f'{f}_0{k}_{s}'] for f in FINGERS[1:] for k in (2, 3)]].sum(1) > .4
        best = GRIP
        for f, m in (('index', 1.0), ('middle', 1.05), ('ring', 1.1), ('pinky', 1.15)):
            curl(rig, s, f, (GRIP[0] * m, GRIP[1] * m, GRIP[2]))
        curl(rig, s, 'thumb', (.25, .55, .45))
        if verbose:
            hv = to_game(rig.skin(body.v[sel | fsel], body.W[sel | fsel]), off=off)
            print(f'[mh] driver hand {s}: grip {best}, min rim dist {rim_dist(hv).min() * 100:.1f} cm '
                  f'(tube r {RIM_R * 100:.1f}), palm err {np.linalg.norm(err) * 10:.1f} cm', flush=True)
    rig.fk()


MUM_AT = (-.48, .246, -.366)      # node positions inside the car group (world.js)
DRV_AT = (.48, .246, -.366)


def person_node(P, pos, off, name, pivot, extra_objs=()):
    objs = []
    gp = {}
    for p in P.pieces:
        a = p.asset
        g = to_game(pos[p.name], off=off)
        gp[p.name] = g
        objs.append(make_mesh(f'{name}_{p.name}', g, a.faces, a.fuv, a.vt, p.mat))
    objs += feet_chappals(P, gp, name, floor=min(gp['body'][:, 1].min() - SOLE, 1e9))
    objs += list(extra_objs)
    ob = join_node(objs, name, name, pivot)
    return ob, gp


def driver_node(tier):
    P = build_man(tier, 'drv')
    off = pose_driver(P)
    pos = P.posed()
    ob, gp = person_node(P, pos, off + np.array(DRV_AT), 'driver', DRV_AT)
    print('[mh] driver', tier, 'tris', ob_tris(ob), flush=True)
    return ob, P, off


# ================================================================== Mum

def woman_human():
    return Human(gender=0, age_years=42, muscle=.42, weight=.62, height=.36, race=RACE_IN, cup=.52, firmness=.78,
                 details={'nose/nose-flaring-incr': .35, 'nose/nose-width1-incr': .15, 'nose/nose-point-down': .15,
                          'mouth/mouth-lowerlip-volume-incr': .3, 'mouth/mouth-upperlip-volume-incr': .2,
                          'cheek/l-cheek-volume-incr': .25, 'cheek/r-cheek-volume-incr': .25,
                          'eyes/l-eye-height2-decr': .1, 'eyes/r-eye-height2-decr': .1,
                          'chin/chin-prominent-decr': .2, 'head/head-round': .25,
                          'stomach/stomach-pregnant-incr': .3})


SAREE = dict(body=(.115, .275, .265), border=(.43, .075, .085), zari=(.74, .56, .26), blouse=(.40, .07, .08))


def saree_texture(size, seed=5):
    """bottom half (v<.5): skirt fabric, border at the hem (v=0). top half: pallu, borders on both edges,
    u: along the cloth (tiles)."""
    H = W = size
    v = 1 - (np.arange(H) + .5)[:, None] / H * np.ones((1, W))
    u = (np.arange(W) + .5)[None, :] / W * np.ones((H, 1))
    body = s2l(np.array(SAREE['body'], np.float32))
    border = s2l(np.array(SAREE['border'], np.float32))
    zari = s2l(np.array(SAREE['zari'], np.float32))
    out = np.ones((H, W, 3), np.float32) * body
    # weave: fine thread noise + slight warp/weft lines
    n = noise2((H, W), size / 2, seed=seed, octaves=1)
    out *= (.9 + .2 * n)[..., None]
    out *= (1 + .05 * np.sin(u * W * 1.2))[..., None]
    # butti dots (small gold motifs) on the field
    gu, gv = (u * 16) % 1, (v * 32) % 1
    stag = ((np.floor(v * 32) % 2) * .5)
    gu = (u * 16 + stag) % 1
    dot = smoothstep(.09, .05, np.hypot(gu - .5, (gv - .5) * .5))
    out = out * (1 - dot[..., None] * .8) + zari * dot[..., None] * .8

    def band(d, w):     # d: distance from the cloth edge (0..), w: border width
        m = smoothstep(w + .004, w - .004, d)
        z1 = smoothstep(.006, .002, np.abs(d - w * .82))
        z2 = smoothstep(.004, .0015, np.abs(d - w * .3))
        # small zari triangles along the inner edge
        tri = (np.abs(((u * 40) % 1) - .5) * 2 * w * .25 > (d - w * .55)) & (d > w * .55) & (d < w * .78)
        return m, np.clip(z1 + z2 + tri, 0, 1)
    skirt = v < .5
    pallu = ~skirt
    d_sk = v                                  # hem at v=0
    d_pa = np.minimum(v - .5, 1 - v)          # both pallu edges
    d = np.where(skirt, d_sk, d_pa)
    m, z = band(d, .085)
    out = out * (1 - m[..., None]) + border * m[..., None] * (.9 + .2 * n)[..., None]
    out = out * (1 - (z * m)[..., None]) + zari * (z * m)[..., None]
    # a thin line between halves (never visible: UVs stay inside one half)
    return save_img(l2s(out), f'saree_{size}')


def woman_skin_texture(h, rig, size, tone=(.585, .415, .305)):
    pm = body_posmap(h, size)
    P, M = pm
    lin = tone_skin('data/skins/middleage_asian_female/middleage_lightskinned_female_diffuse2.png', tone, size, pm)
    lips = lips_mask(P)
    lum = (lin * [.2126, .7152, .0722]).sum(-1, keepdims=True)
    lipc = lum * np.array([1.25, .72, .72]) * .78
    lin = lin * (1 - lips[..., None] * .8) + lipc * lips[..., None] * .8
    b = bindi_mask(P)
    lin = lin * (1 - b[..., None]) + s2l(np.array([.55, .03, .04]))[None, None] * b[..., None]
    # kajal: darken the lash line
    x, y, z = np.abs(P[..., 0]), P[..., 1], P[..., 2]
    kj = smoothstep(.07, .02, np.abs(y - 7.24 + .25 * (x - .3) ** 2)) * smoothstep(.12, .2, x) * smoothstep(.5, .42, x) * (z > 1.0)
    lin *= 1 - (.5 * kj)[..., None]
    # blouse painted on the skin (tight fitted choli): own-human rest positions for the shape
    Ph, Mh = raster([h.base['faces'][i] for i in h.body_faces], [h.base['fuv'][i] for i in h.body_faces], h.base['vt'], h.co, size)
    Ph = dilate(Ph, Mh, 6)
    bm = blouse_mask(h, rig, Ph)
    n = noise2((size, size), size / 3, seed=21, octaves=1)
    bc = s2l(np.array(SAREE['blouse'], np.float32)) * (.88 + .24 * n)[..., None]
    um = blouse_under_mask(h, rig, Ph)                     # no midriff skin inside the waistband (audit)
    lin = lin * (1 - um[..., None]) + bc * .7 * um[..., None]
    # hem / neckline piping in zari
    edge = smoothstep(.35, .05, np.abs(bm - .5) * 8) * (bm > .02)
    bc = bc * (1 - edge[..., None] * .6) + s2l(np.array(SAREE['zari'], np.float32)) * edge[..., None] * .6
    lin = lin * (1 - bm[..., None]) + bc * bm[..., None]
    return save_img(l2s(lin), f'woman_skin_{size}')


def blouse_mask(h, rig, p):
    """choli on the woman's own rest positions (dm). p (...,3)"""
    x, y, z = p[..., 0], p[..., 1], p[..., 2]
    W = rig.W
    yn = rig.head['neck_01'][1]
    ys = rig.head['spine_03'][1]
    bottom = rig.head['spine_01'][1] + .02                        # modest: down past the lower ribs to the saree waist (no midriff)
    fr = smoothstep(rig.head['spine_03'][2] - .3, rig.head['spine_03'][2] + .5, z)
    neck = (yn - .95 + .9 * x ** 2) * fr + (yn - .5 + .5 * x ** 2) * (1 - fr)
    m = smoothstep(bottom - .03, bottom + .03, y) * smoothstep(neck + .03, neck - .03, y)
    # elbow-length sleeves on the arm texels only (arm = skin weights, not 'beside the arm axis': in the A-pose rest
    # the hanging arm is beside the waist/hips and the old position test left the side waist bare)
    am = arm_texel_mask(h, rig, p.shape[0]) if p.ndim == 3 else 0.0
    sl = np.zeros_like(m)
    for s in ('l', 'r'):
        t = arm_t(rig, p, s)
        side = (x > 0) if s == 'l' else (x <= 0)
        sl = np.where(side, smoothstep(.97, .91, t) * smoothstep(-.6, -.2, t), sl)
    m = m * (1 - am) + sl * am
    return np.clip(m, 0, 1)


def blouse_under_mask(h, rig, p):
    """the body just below the choli hem, down under the skirt's waistband: painted as cloth (blouse/petticoat) so no
    midriff skin shows when the waist is seen from above or the skirt top gapes (sitting, lying, bending).
    Covers a 12 cm band below the blouse hem (all round, incl. the side hips under the waistband); arms excluded."""
    x, y = p[..., 0], p[..., 1]
    bottom = rig.head['spine_01'][1] + .02
    m = smoothstep(bottom - 1.3, bottom - 1.1, y) * smoothstep(bottom + .06, bottom - .02, y)
    return np.clip(m * (1 - arm_texel_mask(h, rig, p.shape[0])), 0, 1)


def arm_texel_mask(h, rig, size, lo=.2, hi=.45):
    """1 on the arm/hand texels of the body skin texture (from the arm bone weights, rasterised in UV space).
    (A position test such as 'beside the arm axis' also hits the hips/thighs: in the A-pose rest the arms hang
    alongside them -- that left the side hips bare under the saree waistband; found by checks/character_audit.py)"""
    aw = np.maximum(arm_weight(rig, rig.W, 'l'), arm_weight(rig, rig.W, 'r'))
    fids = h.body_faces
    A_, M_ = raster([h.base['faces'][i] for i in fids], [h.base['fuv'][i] for i in fids], h.base['vt'],
                    np.stack([aw, np.zeros_like(aw), np.zeros_like(aw)], 1), size)
    A_ = dilate(A_, M_, 8)              # into the UV padding too (else paint bleeds round the arm/hand island edges)
    return smoothstep(lo, hi, blur(A_[..., 0], 2))


def ellipsoid(c, rx, ry, rz, nu=16, nv=10, R=np.eye(3)):
    """lat-long ellipsoid around c (axes from R columns). -> verts, faces, (u,v) per vert (0..1)"""
    vs, uv = [], []
    for j in range(nv + 1):
        th = math.pi * j / nv
        for i in range(nu + 1):
            ph = 2 * math.pi * i / nu
            d = np.array([math.sin(th) * math.cos(ph) * rx, math.cos(th) * ry, math.sin(th) * math.sin(ph) * rz])
            vs.append(c + R @ d)
            uv.append((i / nu, 1 - j / nv))
    fs = []
    for j in range(nv):
        for i in range(nu):
            a = j * (nu + 1) + i
            fs.append([a, a + 1, a + nu + 2, a + nu + 1])
    return np.array(vs), fs, np.array(uv)


def gen_asset(v, faces, uv, W, name, canon=None):
    """Asset from generated geometry with per-corner uv = per-vertex uv"""
    a = Asset(np.asarray(v, float), [list(f) for f in faces], [list(f) for f in faces], np.asarray(uv, float),
              np.zeros((len(v), 3), np.int64), np.zeros((len(v), 3)), name=name)
    a.W = W.astype(np.float32)
    a.canon = canon if canon is not None else a.v.copy()
    return a


def onehot(rig, n, bone):
    W = np.zeros((n, len(rig.order)), np.float32)
    W[:, rig.bi[bone]] = 1
    return W


def nearest_weights(rig, src_v, src_W, pts, k=6):
    from mathutils.kdtree import KDTree
    kd = KDTree(len(src_v))
    for i, p in enumerate(src_v):
        kd.insert(p, i)
    kd.balance()
    W = np.zeros((len(pts), src_W.shape[1]), np.float32)
    for i, p in enumerate(pts):
        res = kd.find_n(p, k)
        ws = np.array([1 / (d + .05) for _, _, d in res])
        W[i] = (src_W[[j for _, j, _ in res]] * ws[:, None]).sum(0) / ws.sum()
    return W


def build_skirt(h, rig, nseg=48, nring=24, flare=(.10, .20), pleat_amp=.055, hem=None):
    """saree lower drape (petticoat + pleats) in rest space, skinned from the nearest body verts"""
    ids = h.group_verts('body')
    bv = h.co[ids]
    bW = rig.W[ids]
    noarm = (arm_weight(rig, bW, 'l') < .25) & (arm_weight(rig, bW, 'r') < .25)
    bv, bW = bv[noarm], bW[noarm]
    y_w = rig.head['spine_01'][1] + .15
    y_h = rig.head['foot_l'][1] - .30 if hem is None else hem
    flare0, flare1 = flare
    A = np.linspace(-math.pi, math.pi, nseg + 1)[:-1]
    vs, uv = [], []
    for j in range(nring + 1):
        t = j / nring                                  # 0 waist .. 1 hem
        y = y_w + (y_h - y_w) * t
        sl = bv[np.abs(bv[:, 1] - y) < .2]
        hull = _hull2(sl[:, [0, 2]])
        c = hull.mean(0)
        ang = np.arctan2(hull[:, 1] - c[1], hull[:, 0] - c[0])
        rr = np.linalg.norm(hull - c, axis=1)
        o = np.argsort(ang)
        # polar radius of the hull polygon at each angle (sample the edges densely)
        P2 = hull[o]
        dense = []
        for i in range(len(P2)):
            for s in np.linspace(0, 1, 8, endpoint=False):
                dense.append(P2[i] + (P2[(i + 1) % len(P2)] - P2[i]) * s)
        dense = np.array(dense)
        da = np.arctan2(dense[:, 1] - c[1], dense[:, 0] - c[0])
        dr = np.linalg.norm(dense - c, axis=1)
        oo = np.argsort(da)
        rad = np.interp(A, da[oo], dr[oo], period=2 * math.pi)
        front = np.cos(A - math.pi / 2)                # +z is the front (angle pi/2)
        flare = flare0 + flare1 * t ** 1.3
        pleat = np.where(front > .55, pleat_amp * (.3 + t) * np.sin(A * 26) * smoothstep(.55, .75, front), 0)
        rad = rad + flare + pleat + .04 * t * np.clip(front, 0, 1)
        cz = c[1] + .05 * t
        for i, a in enumerate(A):
            vs.append([c[0] + math.cos(a) * rad[i], y, cz + math.sin(a) * rad[i]])
    vs = np.array(vs)
    fs = []
    for j in range(nring):
        for i in range(nseg):
            a, b = j * nseg + i, j * nseg + (i + 1) % nseg
            fs.append([a, a + nseg, b + nseg, b])
    # uv: separate corners at the seam -> use per-corner uv list
    uvs, fuv = [], []
    for j in range(nring):
        for i in range(nseg):
            idx = []
            for (jj, ii) in ((j, i), (j + 1, i), (j + 1, i + 1), (j, i + 1)):
                uvs.append((ii / nseg * 6, .02 + .46 * (1 - jj / nring)))
                idx.append(len(uvs) - 1)
            fuv.append(idx)
    W = nearest_weights(rig, bv, bW, vs)
    a = Asset(vs, fs, fuv, np.array(uvs), np.zeros((len(vs), 3), np.int64), np.zeros((len(vs), 3)), name='skirt')
    a.W = W
    a.canon = vs.copy()
    return a, y_w, y_h


class Surf:
    """posed body surface for snapping (KD-tree on vertices + vertex normals)"""

    def __init__(self, v, faces):
        from mathutils.kdtree import KDTree
        self.v = v
        self.n = vertex_normals(v, faces)
        self.kd = KDTree(len(v))
        for i, p in enumerate(v):
            self.kd.insert(p, i)
        self.kd.balance()

    def push(self, p, off, k=4):
        """move points p outside the surface by at least `off` (dm)"""
        out = p.copy()
        for i, q in enumerate(p):
            for co, j, d in self.kd.find_n(q, k):
                n = self.n[j]
                dd = np.dot(out[i] - self.v[j], n)
                if dd < off:
                    out[i] = out[i] + n * (off - dd)
        return out

    def snap(self, p, off):
        out = p.copy()
        for i, q in enumerate(p):
            co, j, d = self.kd.find(q)
            out[i] = self.v[j] + self.n[j] * off
        return out


def catmull(pts, n):
    pts = np.asarray(pts, float)
    P = np.vstack([pts[0] * 2 - pts[1], pts, pts[-1] * 2 - pts[-2]])
    out = []
    seg = len(pts) - 1
    for k in range(n):
        t = k / (n - 1) * seg
        i = min(int(t), seg - 1)
        u = t - i
        p0, p1, p2, p3 = P[i], P[i + 1], P[i + 2], P[i + 3]
        out.append(.5 * ((2 * p1) + (-p0 + p2) * u + (2 * p0 - 5 * p1 + 4 * p2 - p3) * u * u + (-p0 + 3 * p1 - 3 * p2 + p3) * u ** 3))
    return np.array(out)


def build_pallu(rig, surf, n=34, cols=11, torso=None):
    """pallu over the LEFT shoulder: from the right hip, across the chest, over the shoulder,
    down the back. posed MH space. -> verts, faces, fuv, vt"""
    g = rig.gpos
    nk = g('neck_01')
    shL = g('upperarm_l')
    sp3 = g('spine_03')
    sp1 = g('spine_01')
    up = nrm(nk - sp1)
    fw = nrm(np.cross(nrm(g('upperarm_l') - g('upperarm_r')), up))   # MH: +x left, -> forward
    left = nrm(shL - g('upperarm_r'))
    top = nk * .45 + shL * .55 + up * .25
    guides = [sp1 - left * 1.05 + fw * 1.2 + up * .25,
              sp3 - left * .35 + fw * 1.4 + up * .3,
              sp3 + left * .55 + fw * 1.5 + up * 1.7,
              top + fw * .55 + up * .1,
              top + up * .45,
              top - fw * .9 + up * .1,
              sp3 + left * .7 - fw * 1.5 + up * 1.2,
              sp1 + left * .5 - fw * 1.6 + up * .6,
              sp1 + left * .3 - fw * 1.7 - up * .6]
    path = catmull(guides, n)
    path = surf.push((torso or surf).snap(path, .25), .25)
    for _ in range(3):
        path[1:-1] = (path[:-2] + 2 * path[1:-1] + path[2:]) / 4
        path = surf.push(path, .2)
    L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]
    t = L / L[-1]
    # width: wide on the front, gathered on the shoulder, wide down the back
    sh_t = t[np.argmax(path @ up)]
    width = 3.4 - 2.2 * np.exp(-((t - sh_t) / .1) ** 2) + .3 * smoothstep(sh_t, 1, t)   # wide over the chest (covers the front)
    vs = []
    for i in range(n):
        tg = nrm(path[min(i + 1, n - 1)] - path[max(i - 1, 0)])
        S_ = torso or surf
        co, j, d = S_.kd.find(path[i])
        nn = S_.n[j]
        sd = nrm(np.cross(tg, nn))
        if np.dot(sd, left) < 0:
            sd = -sd
        lb = nrm(left - tg * np.dot(left, tg))
        bl_ = smoothstep(sh_t + .02, sh_t + .15, t[i])
        sd = nrm(sd * (1 - bl_) + lb * bl_)
        for k in range(cols):
            s = k / (cols - 1) * 2 - 1
            pleat = .035 * math.sin(s * math.pi * 3.5) * (1 + 2 * math.exp(-((t[i] - sh_t) / .12) ** 2))
            vs.append(path[i] + sd * s * width[i] / 2 + nn * pleat)
    vs = np.array(vs)
    vs = surf.push(vs, .14)
    # relax
    G = vs.reshape(n, cols, 3)
    for _ in range(2):
        G[1:-1] = (G[:-2] + 2 * G[1:-1] + G[2:]) / 4
    vs = surf.push(G.reshape(-1, 3), .12)
    fs, fuv, uvs = [], [], []
    for i in range(n - 1):
        for k in range(cols - 1):
            a = i * cols + k
            fs.append([a, a + cols, a + cols + 1, a + 1])
    for i in range(n):
        for k in range(cols):
            uvs.append((L[i] / 6.0, .5 + .02 + .46 * k / (cols - 1)))
    return vs, fs, [list(f) for f in fs], np.array(uvs)


def ring_mesh(c, axis, r, thick, n=16, m=6):
    """torus (bangle) around axis"""
    axis = nrm(axis)
    a1 = nrm(np.cross(axis, [0, 1, 0] if abs(axis[1]) < .9 else [1, 0, 0]))
    a2 = np.cross(axis, a1)
    vs = []
    for i in range(n):
        ph = 2 * math.pi * i / n
        d = a1 * math.cos(ph) + a2 * math.sin(ph)
        for j in range(m):
            th = 2 * math.pi * j / m
            vs.append(c + d * (r + thick * math.cos(th)) + axis * thick * 1.4 * math.sin(th))
    fs = []
    for i in range(n):
        for j in range(m):
            a, b = i * m + j, ((i + 1) % n) * m + j
            fs.append([a, b, ((i + 1) % n) * m + (j + 1) % m, i * m + (j + 1) % m])
    return np.array(vs), fs


def build_woman(tier='hd', tag='mum'):
    T = TIERS[tier]
    h = woman_human()
    rig = Rig(h)
    P = Person(h, rig)
    P.tier = tier
    P.nseg = 48 if tier == 'hd' else 32
    skirt, y_w, y_h = build_skirt(h, rig, nseg=P.nseg, nring=24 if tier == 'hd' else 16)
    # body faces fully inside the saree are dropped (legs between waist and ankle)
    bW = rig.W
    aw = np.maximum(arm_weight(rig, bW, 'l'), arm_weight(rig, bW, 'r'))
    hidden = (h.co[:, 1] < y_w - .25) & (h.co[:, 1] > y_h + .45) & (aw < .2)
    sk = woman_skin_texture(h, rig, T['skin'])
    skin = tex_material(f'{tag}_skin_{tier}', sk, rough=.55)
    if T['body'] == 'base':
        fids = [i for i in h.body_faces if not hidden[h.base['faces'][i]].all()]
        body = body_asset(h, fids)
        body = sub_asset(body, np.arange(len(body.faces)))
        body.W = bW[body.vmap]
    else:
        body = fit('data/proxymeshes/female1605/female1605.proxy', h)
        vh = hidden[body.refs].all(1)
        body = sub_asset(body, np.array([not vh[f].all() for f in body.faces]))
    P.add('body', body, skin)
    sar = tex_material(f'{tag}_saree_{tier}', saree_texture(T['clo']), rough=.7, double=True, spec=.2)
    P.saree_mat = sar
    if T['dec']:
        pass
    P.add('clothes', skirt, sar)
    # hair: ponytail01 with the tail removed + a low bun with a jasmine string
    hair = fit('data/hair/ponytail01/ponytail01.mhclo', h)
    c = hair.canon
    tail = (c[:, 1] < 7.0) | (c[:, 2] < -.86)
    tf = np.array([tail[f].any() for f in hair.faces])
    tuv = np.array([hair.vt[u] for i in np.nonzero(tf)[0] for u in hair.fuv[i]])
    hair = sub_asset(hair, ~tf)
    if T['dec']:
        hair.W = rig.asset_weights(hair)
        hair = decimate_asset(hair, .6, 'hair_dec')
    htex = hair_texture(hair, 'data/hair/ponytail01/ponytail01_diffuse.png', T['hair'], (.04, .034, .03), f'woman_hair_{T["hair"]}')
    hm = tex_material(f'{tag}_hair_{tier}', htex, alpha=True, double=True, rough=.5)
    P.add('hair', hair, hm)
    hc = rig.head['head']
    # bun: low on the back of the head (ponytail gather point), in the woman's own rest space
    gather = h.co[np.argmin(np.where(c[:, 1] > 7.0, c[:, 2], 9))] if False else None
    back = h.co[h.group_verts('body')]
    hb = back[(back[:, 1] > hc[1] + .2) & (back[:, 1] < hc[1] + 1.0)]
    zb = hb[:, 2].min()
    bc = np.array([0, hc[1] + .25, zb - .30])
    R = rotm((1, 0, 0), .5)
    bv, bf, buv = ellipsoid(bc, .52, .44, .36, 18, 12, R)
    # coil: spiral ridges
    rel = bv - bc
    ang = np.arctan2(rel[:, 1], rel[:, 0])
    rr = np.linalg.norm(rel, axis=1)
    bv = bc + rel * (1 + .07 * np.sin(ang * 3 + rr * 18))[:, None]
    u0, v0 = tuv.min(0)
    u1, v1 = tuv.max(0)
    buv = np.stack([u0 + (u1 - u0) * (.15 + .7 * buv[:, 0]), v0 + (v1 - v0) * (.2 + .6 * buv[:, 1])], 1)
    P.add('bun', gen_asset(bv, bf, buv, onehot(rig, len(bv), 'head'), 'bun'), hm)
    # jasmine gajra: two rows of buds in an arc around the lower half of the bun
    jv, jf = [], []
    for row in (0, 1):
        for i in range(22):
            a = math.radians(-165 + 150 * i / 21 + row * 3.5)          # around the bun, lower half
            d = R @ np.array([math.cos(a) * .54, math.sin(a) * .46 - .02, -.10 + row * .12])
            p = bc + d * 1.0
            ev, ef, _ = ellipsoid(p, .034, .034, .06, 6 if tier == 'hd' else 4, 4 if tier == 'hd' else 3, frame(nrm(d), [0, 0, 1]))
            jf += [[x + len(jv) for x in f] for f in ef]
            jv += list(ev)
    jv = np.array(jv)
    jm = flat_material('jasmine', (.80, .78, .68), rough=.6)
    P.add('jasmine', gen_asset(jv, jf, np.zeros((len(jv), 2)), onehot(rig, len(jv), 'head'), 'jasmine'), jm)
    gold = flat_material('gold', (.55, .38, .12), rough=.3)
    P.gold = gold
    # earrings (studs + small jhumka bell) and a nose stud on the left nostril, canonical positions
    bcan = h.base['v']
    jew_v, jew_f = [], []
    for sx in (1, -1):
        ear = (bcan[:, 0] * sx > .6) & (bcan[:, 1] > 6.5) & (bcan[:, 1] < 7.4) & (np.abs(bcan[:, 2]) < .5)
        idx = np.nonzero(ear)[0]
        lobe = idx[np.argmin(bcan[idx, 1])]
        p = h.co[lobe] + np.array([sx * .03, -.02, 0])
        for (pc, r) in ((p, .05), (p + [0, -.16, 0], .07)):
            ev, ef, _ = ellipsoid(pc, r, r * (1.2 if r > .06 else 1), r, 8, 6)
            jew_f += [[x + len(jew_v) for x in f] for f in ef]
            jew_v += list(ev)
    nose = np.argmin(np.linalg.norm(bcan - [.15, 6.92, 1.47], axis=1))
    ev, ef, _ = ellipsoid(h.co[nose] + [.015, 0, .01], .025, .025, .025, 6, 4)
    jew_f += [[x + len(jew_v) for x in f] for f in ef]
    jew_v += list(ev)
    jew_v = np.array(jew_v)
    P.add('jewels', gen_asset(jew_v, jew_f, np.zeros((len(jew_v), 2)), onehot(rig, len(jew_v), 'head'), 'jewels'), gold)
    eyes = fit(f'data/eyes/{T["eyes"]}/{T["eyes"]}.mhclo', h)
    P.add('eyes', eyes, tex_material(f'{tag}_eyes_{tier}', eye_texture(T['eye']), alpha=True, rough=.2, spec=.5))
    brows = fit('data/eyebrows/eyebrow011/eyebrow011.mhclo', h)
    P.add('brows', brows, tex_material(f'{tag}_brows_{tier}', card_texture('data/eyebrows/eyebrow011/eyebrow011.png', T['card'], (.05, .04, .035), f'woman_brows_{T["card"]}'),
                                      alpha=True, double=True))
    lashes = fit('data/eyelashes/eyelashes03/eyelashes03.mhclo', h)
    P.add('lashes', lashes, tex_material(f'{tag}_lashes_{tier}', card_texture('data/eyelashes/eyelashes03/eyelashes03.png', T['card'], (.03, .025, .02), f'woman_lashes_{T["card"]}'),
                                        alpha=True, double=True))
    return P


def pose_mum(P, lean=.14, hip_z=.16):
    rig = P.rig
    off, a = fit_seat(P, seat_y=.445, floor_y=.004, hip_z=hip_z, lean=lean, shin=.10, spread=.035)
    rig.rotate('neck_01', rotm((1, 0, 0), lean * .7))
    rig.rotate('head', rotm((0, 1, 0), .08))
    rig.fk()
    pos = P.posed()
    sk = pos['clothes']
    body = P.pieces[0].asset
    pr_cache = {}
    for s, sx in (('l', 1), ('r', -1)):          # MH: left = +x
        hip, knee = rig.gpos('thigh_' + s), rig.gpos('calf_' + s)
        q = hip + (knee - hip) * .62
        near = sk[np.hypot(sk[:, 0] - q[0], sk[:, 2] - q[2]) < .5]
        top = near[:, 1].max() if len(near) else q[1] + .7
        palm_t = np.array([q[0] - sx * .05, top + .05, q[2]])
        hand_dir = nrm(np.array([-sx * .25, -.12, 1.0]))
        palm_n = nrm(np.array([sx * .1, -1, .05]))
        H0, hd0, pn0 = hand_rest(rig, s)
        pr = palm_point(rig, s, body.W, body.v)
        Rh = frame(hand_dir, palm_n) @ frame(hd0, pn0).T
        wrist = palm_t - Rh @ (pr - H0)
        oh = np.eye(len(rig.order))[rig.bi['hand_' + s]][None]
        for f, c in (('index', (.15, .25, .15)), ('middle', (.18, .28, .18)), ('ring', (.2, .3, .2)),
                     ('pinky', (.25, .32, .2)), ('thumb', (.05, .12, .1))):
            curl(rig, s, f, c)
        for it in range(5):
            ik_arm(rig, s, wrist, (sx * .9, -.3, -1), hand_dir, palm_n, twist_share=.5)
            pp = rig.skin(np.array([pr]), oh)[0]
            wrist = wrist + (palm_t - pp)
        ik_arm(rig, s, wrist, (sx * .9, -.3, -1), hand_dir, palm_n, twist_share=.5)
    rig.fk()
    return off


def fix_skirt(P, pos):
    """push the posed saree out of the posed body (incl. hidden legs) and relax it"""
    h, rig = P.h, P.rig
    full = rig.skin(h.co, rig.W)
    surf = Surf(full, [h.base['faces'][i] for i in h.body_faces])
    sk = pos['clothes']
    nseg = P.nseg
    for it in range(3):
        sk = surf.push(sk, .09)
        G = sk.reshape(-1, nseg, 3)
        G[1:-1] = G[1:-1] * .5 + (G[:-2] + G[2:] + np.roll(G[1:-1], 1, 1) + np.roll(G[1:-1], -1, 1)) * .125
        sk = G.reshape(-1, 3)
    pos['clothes'] = surf.push(sk, .08)
    return surf


def mum_node(tier):
    P = build_woman(tier, 'mum')
    off = pose_mum(P)
    pos = P.posed()
    surf = fix_skirt(P, pos)
    rig = P.rig
    # pallu over the left shoulder (posed space, snapped to the posed body + saree)
    h = P.h
    full = rig.skin(h.co, rig.W)
    tw = rig.W[:, [rig.bi[b] for b in ('pelvis', 'spine_01', 'spine_02', 'spine_03', 'neck_01', 'clavicle_l', 'clavicle_r')]].sum(1)
    tf = [f for i in h.body_faces for f in [h.base['faces'][i]] if (tw[f] > .6).all()]
    torso = Surf(full, tf)
    pv, pf, pfu, puv = build_pallu(rig, surf, torso=torso)
    extra = [make_mesh('mum_pallu', to_game(pv, off=off + np.array(MUM_AT)), pf, pfu, puv, P.saree_mat)]
    # bangles on both wrists
    for s in ('l', 'r'):
        w = rig.gpos('hand_' + s)
        el = rig.gpos('lowerarm_' + s)
        ax = nrm(w - el)
        for k, (col, rr) in enumerate((('gold', .30), ('red', .31), ('gold', .32))):
            m = P.gold if col == 'gold' else flat_material('bangle_red', (.33, .03, .03), rough=.3)
            v, f = ring_mesh(w - ax * (.25 + .09 * k), ax, rr, .025)
            extra.append(make_mesh(f'mum_bangle{s}{k}', to_game(v, off=off + np.array(MUM_AT)), f, mat=m))
    ob, gp = person_node(P, pos, off + np.array(MUM_AT), 'mum', MUM_AT, extra)
    print('[mh] mum', tier, 'tris', ob_tris(ob), flush=True)
    return ob, P, off


def export_tier(scene, tier):
    """bl.bake_and_export now writes <name>_hd.glb (full) + <name>.glb (lightened copy) itself.
    Our two tiers have different GEOMETRY, so: LIGHT run -> <scene>.glb (+ manifest);
    HD run -> exported under a temp name, its full-res file renamed to <scene>_hd.glb."""
    import bl
    G = bl.GAME_DIR
    if tier == 'light':
        bl.bake_and_export(scene)
        return
    tmp = scene + '_hdtmp'
    bl.bake_and_export(tmp)
    os.replace(os.path.join(G, tmp + '_hd.glb'), os.path.join(G, scene + '_hd.glb'))
    for f in (tmp + '.glb', tmp + '.json'):
        p = os.path.join(G, f)
        if os.path.exists(p):
            os.remove(p)
    mj = os.path.join(G, scene + '.json')
    if os.path.exists(mj):
        m = json.load(open(mj))
        m['hd'] = scene + '_hd.glb'
        json.dump(m, open(mj, 'w'), indent=1)
    print(f'[export] HD tier -> {scene}_hd.glb', flush=True)
