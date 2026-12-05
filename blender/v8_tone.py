"""Bring the v8 power-ON bakes to the approved foyer's exposure (no rebake): per-lightmap-group scale + a soft highlight
knee on the ON lightmaps (both tiers), and the same scale on the ON vertex colours (COLOR_0) by room region.
Idempotent: the json records 'tone' once applied.     python3 blender/v8_tone.py"""
import os, sys, json
import numpy as np
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import glbtool, v8_optimize as O, v8_patch as VP

B = O.BAKED
# per group linear scale (the encoded lightmap = irradiance / lm_scale): tubes were baked too hot in the bedrooms/kitchen
K = {('interior_living', 'living'): 0.80, ('interior_dining_kitchen', 'dining'): 0.42, ('interior_hall_rooms', 'hall'): 0.75,
     ('interior_hall_rooms', 'bed'): 0.40, ('interior_room', 'room'): 1.0, ('rooftop', 'roof'): 1.0}
T, S = 0.15, 0.15          # knee: e' = e below T, T + (e-T)/(1+(e-T)/S) above


def lin(a):
    return np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)


def srgb(x):
    x = np.clip(x, 0, 1)
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * np.power(x, 1 / 2.4) - 0.055)


def tone_img(path, k):
    im = Image.open(path).convert('RGB')
    e = lin(np.asarray(im).astype(np.float32) / 255) * k
    hi = e > T
    e = np.where(hi, T + (e - T) / (1 + (e - T) / S), e)
    Image.fromarray((srgb(e) * 255 + .5).astype(np.uint8)).save(path, quality=93 if path.endswith('_hd.webp') else 92, method=6)


def region_k(scene, P):
    if scene == 'interior_hall_rooms':
        bed = (P[:, 0] > 0.85) & (P[:, 2] < -5.5) & (P[:, 2] > -12.55)
        return np.where(bed, K[(scene, 'bed')], K[(scene, 'hall')])
    g = {'interior_living': 'living', 'interior_dining_kitchen': 'dining', 'interior_room': 'room', 'rooftop': 'roof'}[scene]
    return np.full(len(P), K[(scene, g)])


def tone_vc(scene, path):
    js, b = glbtool.read_glb(path)
    bin_ = bytearray(b)
    W = VP.node_mats(js)
    done = set()
    for ni, n in enumerate(js['nodes']):
        if 'mesh' not in n:
            continue
        for p in js['meshes'][n['mesh']]['primitives']:
            a = p.get('attributes', {})
            if 'COLOR_0' not in a or a['COLOR_0'] in done:
                continue
            done.add(a['COLOR_0'])
            P = O.acc(js, bin_, a['POSITION']).astype(np.float64)
            P = P @ W[ni][:3, :3].T + W[ni][:3, 3]
            k = region_k(scene, P)
            ac = js['accessors'][a['COLOR_0']]
            c = O.acc(js, bin_, a['COLOR_0']).astype(np.float32).copy()
            c[:, :3] = np.clip(c[:, :3] * k[:, None], 0, 1)
            dt = np.dtype(O.CT[ac['componentType']])
            if ac.get('normalized'):
                data = (c * np.iinfo(dt).max + .5).astype(dt)
            else:
                data = c.astype(dt)
            bv = js['bufferViews'][ac['bufferView']]
            off = bv.get('byteOffset', 0) + ac.get('byteOffset', 0)
            assert not bv.get('byteStride') or bv['byteStride'] == data.shape[1] * dt.itemsize
            raw = data.tobytes()
            bin_[off:off + len(raw)] = raw
    glbtool.write_glb(path, js, bytes(bin_))


def tone(scene, lightmaps=True):
    """lightmaps=False: the ON lightmaps are already toned (a vertex-colour-only rebake reused them)"""
    mp = os.path.join(B, scene + '.json')
    m = json.load(open(mp))
    if m.get('tone'):
        print(scene, 'already toned'); return
    for key in (('lightmaps_on', 'lightmaps_on_hd') if lightmaps else ()):
        for grp, f in m[key].items():
            tone_img(os.path.join(B, f), K[(scene, grp)])
    for suf in ('', '_hd'):
        tone_vc(scene, os.path.join(B, f'{scene}{suf}.glb'))
    m['tone'] = {'scale': {g: K[(scene, g)] for (s, g) in K if s == scene}, 'knee': [T, S], 'applies_to': 'ON lightmaps + COLOR_0'}
    json.dump(m, open(mp, 'w'), indent=1)
    print(scene, 'toned')


if __name__ == '__main__':
    for scene in ('interior_living', 'interior_dining_kitchen', 'interior_hall_rooms', 'interior_room', 'rooftop'):
        tone(scene)
