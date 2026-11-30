"""v8 house: surgical patches of already-baked glbs so the rear extension fits (pure python + numpy, no Blender).

    python3 blender/v8_patch.py            # patch in place (idempotent), prints what was removed
    python3 blender/v8_patch.py --dry      # only count

* exterior(.glb/_hd.glb): delete the inward (+z) face of the house back-wall box at z = -12.60 (it would block the
  hallway, which now runs through the back wall into the rear extension). The outer face (z -12.90, seen from the
  terrace) stays. exterior.py has the same change for future rebakes (V8_BACKDOOR).
* landscape_house(.glb/_hd.glb): delete vegetation / litter / ground triangles inside the rear-extension footprint
  (x -3.4..3.4, z -23.1..-12.85, y < 6.5), plus the two coconut palms standing in it ((-2.4,-16.8), (3.6,-15.3)) and the
  mango (-2.5,-21.0) whose canopy filled the room.
Triangles are removed by rewriting index buffers (shorter accessors), nothing else changes (lightmaps stay valid).
"""
import os, sys, struct, json
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import glbtool

BAKED = os.path.join(os.path.dirname(HERE), 'game', 'assets', 'baked')
CT = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
NC = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}


def acc_array(js, bin_, i):
    a = js['accessors'][i]
    bv = js['bufferViews'][a['bufferView']]
    dt = np.dtype(CT[a['componentType']])
    n = NC[a['type']]
    off = bv.get('byteOffset', 0) + a.get('byteOffset', 0)
    stride = bv.get('byteStride', 0)
    if stride and stride != dt.itemsize * n:
        raw = np.frombuffer(bin_, np.uint8, count=stride * a['count'], offset=off).reshape(a['count'], stride)
        return np.frombuffer(raw[:, :dt.itemsize * n].tobytes(), dt).reshape(a['count'], n)
    return np.frombuffer(bin_, dt, count=a['count'] * n, offset=off).reshape(a['count'], n)


def quat_mat(q):
    x, y, z, w = q
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def node_mats(js):
    out = {}

    def local(nd):
        if 'matrix' in nd:
            return np.array(nd['matrix'], float).reshape(4, 4).T
        M = np.eye(4)
        S = np.diag(nd.get('scale', [1, 1, 1]))
        R = quat_mat(nd.get('rotation', [0, 0, 0, 1]))
        M[:3, :3] = R @ S
        M[:3, 3] = nd.get('translation', [0, 0, 0])
        return M

    def walk(i, P):
        nd = js['nodes'][i]
        W = P @ local(nd)
        out[i] = W
        for c in nd.get('children', []):
            walk(c, W)
    for sc in js.get('scenes', []):
        for r in sc['nodes']:
            walk(r, np.eye(4))
    return out


def patch(path, kill_fn, dry=False):
    js, bin_ = glbtool.read_glb(path)
    bin_ = bytearray(bin_)
    mats = node_mats(js)
    removed = 0
    done = set()
    for ni, nd in enumerate(js['nodes']):
        if 'mesh' not in nd:
            continue
        W = mats.get(ni)
        if W is None:
            continue
        for pr in js['meshes'][nd['mesh']]['primitives']:
            if 'indices' not in pr or 'POSITION' not in pr['attributes'] or pr['indices'] in done:
                continue
            P = acc_array(js, bin_, pr['attributes']['POSITION']).astype(float)
            Pw = P @ W[:3, :3].T + W[:3, 3]
            ia = js['accessors'][pr['indices']]
            idx = acc_array(js, bin_, pr['indices']).reshape(-1, 3)
            tri = Pw[idx]                      # (n,3,3)
            kill = kill_fn(tri)
            k = int(kill.sum())
            if not k:
                continue
            removed += k
            done.add(pr['indices'])
            if dry:
                continue
            keep = idx[~kill].reshape(-1)
            bv = js['bufferViews'][ia['bufferView']]
            off = bv.get('byteOffset', 0) + ia.get('byteOffset', 0)
            dt = np.dtype(CT[ia['componentType']])
            data = keep.astype(dt).tobytes()
            bin_[off:off + len(data)] = data
            ia['count'] = int(keep.size)
            ia.pop('max', None); ia.pop('min', None)
    if removed and not dry:
        glbtool.write_glb(path, js, bytes(bin_))
    return removed


def k_exterior(tri):
    z = tri[..., 2]
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    return (np.abs(z + 12.60).max(1) < 0.02) & (np.abs(tri[..., 0]).max(1) < 5.8) & (n[:, 2] > 0)


def k_landscape(tri):
    x, y, z = tri[..., 0], tri[..., 1], tri[..., 2]
    foot = (x.min(1) > -3.4) & (x.max(1) < 3.4) & (z.min(1) > -23.1) & (z.max(1) < -12.85) & (y.max(1) < 6.5)
    c = tri.mean(1)
    k = foot
    for (px, pz, r_trunk, r_crown, ycrown) in ((-2.4, -16.8, 0.7, 3.4, 7.5), (3.6, -15.3, 0.7, 3.4, 7.5), (-2.5, -21.0, 4.2, 4.2, -9)):
        d = np.hypot(c[:, 0] - px, c[:, 2] - pz)
        k = k | (d < r_trunk) | ((d < r_crown) & (c[:, 1] > ycrown))
    return k


if __name__ == '__main__':
    dry = '--dry' in sys.argv
    for base, fn in (('exterior', k_exterior), ('landscape_house', k_landscape)):
        for suf in ('', '_hd'):
            p = os.path.join(BAKED, f'{base}{suf}.glb')
            if os.path.exists(p):
                print(p, 'triangles removed:', patch(p, fn, dry))
