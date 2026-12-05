"""Draw-call reduction for the v8 interior glbs (pure python + numpy + Pillow; no Blender, no rebake).

Vertex-lit ('vc') primitives are drawn unlit as  material colour x vertex colour. We fold each material's colour into
the baked vertex colours (both COLOR_0 = power ON and COLOR_1 = power OFF) and merge all of a node's vc primitives
into ONE primitive with a shared white material ('v8_vcmerged' / '_2s' for double-sided).
  * HD glb: only flat-colour vc materials are merged (textured small props keep their maps)
  * LIGHT glb: textured vc materials are merged too, using the texture's mean colour (cheap phones)
Named/dyn nodes stay separate nodes (merging only happens inside a node). Lightmapped surfaces are untouched.

    python3 blender/v8_optimize.py interior_living interior_hall_rooms ...      (both tiers, in place, idempotent)
"""
import io, os, sys, json
import numpy as np
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import glbtool

BAKED = os.path.join(os.path.dirname(HERE), 'game', 'assets', 'baked')
CT = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
NC = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}


def acc(js, bin_, i):
    a = js['accessors'][i]
    bv = js['bufferViews'][a['bufferView']]
    dt = np.dtype(CT[a['componentType']])
    n = NC[a['type']]
    off = bv.get('byteOffset', 0) + a.get('byteOffset', 0)
    stride = bv.get('byteStride', 0)
    if stride and stride != dt.itemsize * n:
        raw = np.frombuffer(bin_, np.uint8, count=stride * a['count'], offset=off).reshape(a['count'], stride)
        arr = np.frombuffer(raw[:, :dt.itemsize * n].tobytes(), dt).reshape(a['count'], n)
    else:
        arr = np.frombuffer(bytes(bin_[off:off + a['count'] * n * dt.itemsize]), dt).reshape(a['count'], n)
    if a.get('normalized'):
        arr = arr.astype(np.float32) / np.iinfo(dt).max
    return arr


def _append(js, bin_, data, comp, typ, count, normalized=False, target=None, mn=None, mx=None):
    while len(bin_) % 4:
        bin_ += b'\0'
    bv = {'buffer': 0, 'byteOffset': len(bin_), 'byteLength': len(data)}
    if target:
        bv['target'] = target
    bin_ += data
    js['bufferViews'].append(bv)
    a = {'bufferView': len(js['bufferViews']) - 1, 'componentType': comp, 'count': count, 'type': typ}
    if normalized:
        a['normalized'] = True
    if mn is not None:
        a['min'], a['max'] = mn, mx
    js['accessors'].append(a)
    return len(js['accessors']) - 1


def _srgb_to_lin(c):
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def _tex_mean(js, bin_, tex_index, cache):
    if tex_index in cache:
        return cache[tex_index]
    src = js['textures'][tex_index]['source']
    im = js['images'][src]
    bv = js['bufferViews'][im['bufferView']]
    o = bv.get('byteOffset', 0)
    pil = Image.open(io.BytesIO(bytes(bin_[o:o + bv['byteLength']]))).convert('RGB').resize((64, 64))
    m = _srgb_to_lin(np.asarray(pil).astype(np.float32) / 255).reshape(-1, 3).mean(0)
    cache[tex_index] = m
    return m


def _merged_mat(js, double):
    name = 'v8_vcmerged_2s' if double else 'v8_vcmerged'
    for i, m in enumerate(js['materials']):
        if m.get('name') == name:
            return i
    js['materials'].append({'name': name, 'doubleSided': bool(double),
                            'pbrMetallicRoughness': {'baseColorFactor': [1, 1, 1, 1], 'metallicFactor': 0.0, 'roughnessFactor': 0.8},
                            'extras': {'kind': 'vc'}})
    return len(js['materials']) - 1


def optimize(path, flatten_textured):
    js, b = glbtool.read_glb(path)
    bin_ = bytearray(b)
    cache = {}
    before = after = 0
    for mi, mesh in enumerate(js['meshes']):
        prims = [p for p in mesh['primitives'] if p.get('attributes')]
        before += len(prims)
        groups, keep = {}, []
        for p in prims:
            m = js['materials'][p['material']] if 'material' in p else {}
            ex = m.get('extras') or {}
            pbr = m.get('pbrMetallicRoughness', {})
            textured = 'baseColorTexture' in pbr
            ok = (ex.get('kind') == 'vc' and 'COLOR_0' in p['attributes'] and 'indices' in p and m.get('name') not in ('v8_vcmerged', 'v8_vcmerged_2s')
                  and 'emissiveTexture' not in m and (flatten_textured or not textured))
            if not ok:
                keep.append(p)
                continue
            groups.setdefault(bool(m.get('doubleSided')), []).append((p, m, textured))
        new = []
        for double, lst in groups.items():
            if len(lst) == 1 and lst[0][1].get('name', '').startswith('v8_vcmerged'):
                keep.append(lst[0][0]); continue
            P, C0, C1, I = [], [], [], []
            base = 0
            for (p, m, textured) in lst:
                f = np.array((m.get('pbrMetallicRoughness', {}).get('baseColorFactor') or [1, 1, 1, 1])[:3], np.float32)
                if textured:
                    f = f * _tex_mean(js, bin_, m['pbrMetallicRoughness']['baseColorTexture']['index'], cache)
                pos = acc(js, bin_, p['attributes']['POSITION']).astype(np.float32)
                c0 = acc(js, bin_, p['attributes']['COLOR_0']).astype(np.float32)
                c1 = acc(js, bin_, p['attributes']['COLOR_1']).astype(np.float32) if 'COLOR_1' in p['attributes'] else c0
                if c0.shape[1] == 3:
                    c0 = np.concatenate([c0, np.ones((len(c0), 1), np.float32)], 1)
                if c1.shape[1] == 3:
                    c1 = np.concatenate([c1, np.ones((len(c1), 1), np.float32)], 1)
                c0 = c0.copy(); c1 = c1.copy()
                c0[:, :3] = np.clip(c0[:, :3] * f, 0, 1); c1[:, :3] = np.clip(c1[:, :3] * f, 0, 1)
                idx = acc(js, bin_, p['indices']).reshape(-1).astype(np.uint32) + base
                P.append(pos); C0.append(c0); C1.append(c1); I.append(idx)
                base += len(pos)
            P = np.concatenate(P); C0 = np.concatenate(C0); C1 = np.concatenate(C1); I = np.concatenate(I)
            pa = _append(js, bin_, P.astype(np.float32).tobytes(), 5126, 'VEC3', len(P), target=34962,
                         mn=[float(v) for v in P.min(0)], mx=[float(v) for v in P.max(0)])
            ca = _append(js, bin_, (C0 * 65535 + .5).astype(np.uint16).tobytes(), 5123, 'VEC4', len(C0), normalized=True, target=34962)
            cb = _append(js, bin_, (C1 * 65535 + .5).astype(np.uint16).tobytes(), 5123, 'VEC4', len(C1), normalized=True, target=34962)
            if base < 65536:
                ia = _append(js, bin_, I.astype(np.uint16).tobytes(), 5123, 'SCALAR', len(I), target=34963)
            else:
                ia = _append(js, bin_, I.astype(np.uint32).tobytes(), 5125, 'SCALAR', len(I), target=34963)
            new.append({'attributes': {'POSITION': pa, 'COLOR_0': ca, 'COLOR_1': cb}, 'indices': ia, 'material': _merged_mat(js, double), 'mode': 4})
        mesh['primitives'] = keep + new
        after += len(keep) + len(new)
    js['buffers'] = [{'byteLength': len(bin_)}]
    compact(js, bin_, path)
    return before, after


def compact(js, bin_, path):
    """drop meshes / accessors / bufferViews / images / textures / materials nothing references any more, repack"""
    # meshes no node uses any more (absorb() pops the mesh of emptied nodes) would keep their accessors alive
    used_mesh = sorted({n['mesh'] for n in js['nodes'] if 'mesh' in n})
    if len(used_mesh) < len(js['meshes']):
        mesh_map = {o: n for n, o in enumerate(used_mesh)}
        js['meshes'] = [js['meshes'][o] for o in used_mesh]
        for n in js['nodes']:
            if 'mesh' in n:
                n['mesh'] = mesh_map[n['mesh']]
    used_acc = set()
    for me in js['meshes']:
        for pr in me['primitives']:
            used_acc.update(pr.get('attributes', {}).values())
            if 'indices' in pr:
                used_acc.add(pr['indices'])
            for tg in pr.get('targets', []):
                used_acc.update(tg.values())
    for sk in js.get('skins', []):
        if 'inverseBindMatrices' in sk:
            used_acc.add(sk['inverseBindMatrices'])
    for an in js.get('animations', []):
        for sm in an.get('samplers', []):
            used_acc.update([sm['input'], sm['output']])
    # materials
    used_mat = sorted({pr['material'] for me in js['meshes'] for pr in me['primitives'] if 'material' in pr})
    mat_map = {o: n for n, o in enumerate(used_mat)}
    js['materials'] = [js['materials'][o] for o in used_mat]
    for me in js['meshes']:
        for pr in me['primitives']:
            if 'material' in pr:
                pr['material'] = mat_map[pr['material']]
    # textures / images
    used_tex = set()

    def walk(o):
        if isinstance(o, dict):
            if 'index' in o and isinstance(o['index'], int) and set(o) <= {'index', 'texCoord', 'extensions', 'scale', 'strength', 'extras'}:
                used_tex.add(o['index'])
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(js['materials'])
    tex = js.get('textures', [])
    used_img = sorted({tex[t]['source'] for t in used_tex})
    tex_map = {o: n for n, o in enumerate(sorted(used_tex))}
    img_map = {o: n for n, o in enumerate(used_img)}

    def fix(o):
        if isinstance(o, dict):
            if 'index' in o and isinstance(o['index'], int) and set(o) <= {'index', 'texCoord', 'extensions', 'scale', 'strength', 'extras'}:
                o['index'] = tex_map[o['index']]
            for v in o.values():
                fix(v)
        elif isinstance(o, list):
            for v in o:
                fix(v)
    fix(js['materials'])
    new_tex = []
    for o in sorted(used_tex):
        t = dict(tex[o]); t['source'] = img_map[t['source']]; new_tex.append(t)
    # rebuild buffer
    acc_list = js['accessors']
    acc_map, new_acc = {}, []
    for i, a in enumerate(acc_list):
        if i in used_acc:
            acc_map[i] = len(new_acc); new_acc.append(dict(a))
    view_ids = sorted({a['bufferView'] for a in new_acc if 'bufferView' in a} | {js['images'][o]['bufferView'] for o in used_img})
    nb, vmap, nviews = bytearray(), {}, []
    for vi in view_ids:
        bv = js['bufferViews'][vi]
        o = bv.get('byteOffset', 0)
        while len(nb) % 4:
            nb += b'\0'
        nbv = dict(bv); nbv['byteOffset'] = len(nb); nbv['buffer'] = 0
        nb += bin_[o:o + bv['byteLength']]
        vmap[vi] = len(nviews); nviews.append(nbv)
    for a in new_acc:
        if 'bufferView' in a:
            a['bufferView'] = vmap[a['bufferView']]
    new_img = []
    for o in used_img:
        im = dict(js['images'][o]); im['bufferView'] = vmap[im['bufferView']]; new_img.append(im)
    for me in js['meshes']:
        for pr in me['primitives']:
            if 'attributes' in pr:
                pr['attributes'] = {k: acc_map[v] for k, v in pr['attributes'].items()}
            if 'indices' in pr:
                pr['indices'] = acc_map[pr['indices']]
            if 'targets' in pr:
                pr['targets'] = [{k: acc_map[v] for k, v in tg.items()} for tg in pr['targets']]
    for sk in js.get('skins', []):
        if 'inverseBindMatrices' in sk:
            sk['inverseBindMatrices'] = acc_map[sk['inverseBindMatrices']]
    for an in js.get('animations', []):
        for sm in an.get('samplers', []):
            sm['input'], sm['output'] = acc_map[sm['input']], acc_map[sm['output']]
    js['accessors'], js['bufferViews'], js['images'], js['textures'] = new_acc, nviews, new_img, new_tex
    if not new_img:
        for k in ('images', 'textures', 'samplers'):
            js.pop(k, None)
    js['buffers'] = [{'byteLength': len(nb)}]
    glbtool.write_glb(path, js, bytes(nb))


def calls(path):
    js, _ = glbtool.read_glb(path)
    return sum(len([p for p in js['meshes'][n['mesh']]['primitives'] if p.get('attributes')]) for n in js['nodes'] if 'mesh' in n)


def run(scene):
    out = {}
    for suf, flat in (('_hd', False), ('', True)):
        p = os.path.join(BAKED, f'{scene}{suf}.glb')
        b0 = calls(p)
        optimize(p, flat)
        out['HD' if suf else 'LIGHT'] = (b0, calls(p))
    mp = os.path.join(BAKED, f'{scene}.json')
    if os.path.exists(mp):
        m = json.load(open(mp))
        m['draw_calls'] = {k: v[1] for k, v in out.items()}
        json.dump(m, open(mp, 'w'), indent=1)
    return out




# ---------------------------------------------------------------------------------------------- absorb static nodes
ABSORB = ('switch_', 'plate_spot_', 'window_', 'fuse_socket_', 'sink', 'stove', 'vc_', 'glow_')


def _mat_kind(js, p):
    m = js['materials'][p['material']] if 'material' in p else {}
    return (m.get('extras') or {}).get('kind')


def absorb(path):
    """move the unlit (vc / glow) geometry of static-ish nodes into one node; the named nodes stay (as empties)
    so the game still finds their positions. Lightmapped primitives and the latches never move."""
    import v8_patch as VP
    js, b = glbtool.read_glb(path)
    bin_ = bytearray(b)
    W = VP.node_mats(js)
    cand = [i for i, n in enumerate(js['nodes']) if 'mesh' in n and n.get('name', '').startswith(ABSORB)
            and not n['name'].endswith('_latch') and not (n.get('extras') or {}).get('hd_only')]
    tgt = next((i for i in cand if js['nodes'][i]['name'].startswith('vc_')), None)
    if tgt is None or len(cand) < 2:
        return
    Tinv = np.linalg.inv(W[tgt])
    tmesh = js['meshes'][js['nodes'][tgt]['mesh']]
    for i in cand:
        if i == tgt:
            continue
        n = js['nodes'][i]
        me = js['meshes'][n['mesh']]
        stay = []
        M = Tinv @ W[i]
        for p in me['primitives']:
            if not p.get('attributes') or _mat_kind(js, p) not in ('vc', 'glow') or 'indices' not in p:
                stay.append(p); continue
            pos = acc(js, bin_, p['attributes']['POSITION']).astype(np.float64)
            pos = (pos @ M[:3, :3].T + M[:3, 3]).astype(np.float32)
            attrs = {k: v for k, v in p['attributes'].items() if k not in ('NORMAL', 'TANGENT', 'POSITION')}
            attrs['POSITION'] = _append(js, bin_, pos.tobytes(), 5126, 'VEC3', len(pos), target=34962,
                                        mn=[float(v) for v in pos.min(0)], mx=[float(v) for v in pos.max(0)])
            q = dict(p); q['attributes'] = attrs
            tmesh['primitives'].append(q)
        if stay:
            me['primitives'] = stay
        else:
            n.pop('mesh')
    # merge same-material primitives with identical attribute sets inside the target
    groups = {}
    for p in tmesh['primitives']:
        key = (p.get('material'), tuple(sorted(p['attributes'])), 'indices' in p)
        groups.setdefault(key, []).append(p)
    out = []
    for (mat, keys, has_i), lst in groups.items():
        if len(lst) == 1 or not has_i:
            out += lst; continue
        cols = {k: [] for k in keys}
        I, base = [], 0
        for p in lst:
            arrs = {k: acc(js, bin_, p['attributes'][k]) for k in keys}
            for k in keys:
                cols[k].append(arrs[k].astype(np.float32))
            I.append(acc(js, bin_, p['indices']).reshape(-1).astype(np.uint32) + base)
            base += len(arrs['POSITION'])
        attrs = {}
        for k in keys:
            a = np.concatenate(cols[k])
            if k.startswith('COLOR'):
                if a.shape[1] == 3:
                    a = np.concatenate([a, np.ones((len(a), 1), np.float32)], 1)
                attrs[k] = _append(js, bin_, (np.clip(a, 0, 1) * 65535 + .5).astype(np.uint16).tobytes(), 5123, 'VEC4', len(a), normalized=True, target=34962)
            else:
                typ = {1: 'SCALAR', 2: 'VEC2', 3: 'VEC3', 4: 'VEC4'}[a.shape[1]]
                kw = dict(mn=[float(v) for v in a.min(0)], mx=[float(v) for v in a.max(0)]) if k == 'POSITION' else {}
                attrs[k] = _append(js, bin_, a.astype(np.float32).tobytes(), 5126, typ, len(a), target=34962, **kw)
        I = np.concatenate(I)
        ia = _append(js, bin_, (I.astype(np.uint16) if base < 65536 else I).tobytes(), 5123 if base < 65536 else 5125, 'SCALAR', len(I), target=34963)
        out.append({'attributes': attrs, 'indices': ia, 'material': mat, 'mode': 4})
    tmesh['primitives'] = out
    js['buffers'] = [{'byteLength': len(bin_)}]
    compact(js, bin_, path)


def run_all(scene):
    r = run(scene)
    for suf in ('_hd', ''):
        absorb(os.path.join(BAKED, f'{scene}{suf}.glb'))
    res = {'HD': calls(os.path.join(BAKED, f'{scene}_hd.glb')), 'LIGHT': calls(os.path.join(BAKED, f'{scene}.glb'))}
    mp = os.path.join(BAKED, f'{scene}.json')
    m = json.load(open(mp)); m['draw_calls'] = res; json.dump(m, open(mp, 'w'), indent=1)
    return res


if __name__ == '__main__':
    for s in sys.argv[1:]:
        print(s, run_all(s))
