#!/usr/bin/env python3
"""Download the curated CC0 photo-scanned PBR texture library into blender/assets_pbr/.

Plain python3 + urllib/json; the only thing it downloads is image data (jpg files, or a
zip from ambientCG from which only the jpg maps are read).  Pillow is used to make the
1k copies.  The output folder is git-ignored; re-run this script to reproduce it.

    python3 blender/fetch_pbr.py                 # everything (skips files already present)
    python3 blender/fetch_pbr.py roof_tiles gravel   # only these keys
    python3 blender/fetch_pbr.py --force         # re-download
    python3 blender/fetch_pbr.py --credits       # only rewrite assets_pbr_CREDITS.md

Per key it writes  assets_pbr/<key>/{albedo,normal,rough,ao}.jpg  (2k, normal = OpenGL +Y)
plus  {albedo,normal,rough,ao}_1k.jpg  and  meta.json  (source, url, dimensions).
Maps an asset does not provide (usually AO) are simply absent.

Sources: Poly Haven (https://polyhaven.com, CC0) and ambientCG (https://ambientcg.com, CC0).
The registry with real-world tile sizes and tints lives in blender/pbr.py.
"""
import io
import json
import os
import sys
import time
import urllib.request
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'assets_pbr')
CREDITS = os.path.join(HERE, 'assets_pbr_CREDITS.md')
UA = {'User-Agent': 'pbr-library-fetch/1.0 (python urllib)'}
RES = '2k'

# key -> (source, asset id, extra options).  Chosen by eye from the thumbnails for an old
# Indian farmhouse on a monsoon night; see pbr.py for notes/tints/sizes.
#   'diffuse': Poly Haven map name to use as albedo when the asset has no 'Diffuse'
CURATED = [
    ('lime_plaster_wall',     'polyhaven', 'worn_mossy_plasterwall', {}),
    ('plaster_damp',          'polyhaven', 'white_plaster_rough_01', {}),
    ('plaster_interior',      'polyhaven', 'yellow_plaster', {}),
    ('plaster_peeling',       'polyhaven', 'white_rough_plaster', {}),
    ('laterite_stone',        'polyhaven', 'castle_brick_02_red', {}),
    ('red_brick',             'polyhaven', 'large_red_bricks', {}),
    ('clay_roof_tiles',       'polyhaven', 'roof_09', {}),
    ('teak_wood_old',         'polyhaven', 'weathered_brown_planks', {}),
    ('wood_painted_green',    'polyhaven', 'green_rough_planks', {}),
    ('wood_floor_dark',       'polyhaven', 'old_wooden_floor_02', {}),
    ('door_wood',             'polyhaven', 'wooden_garage_door', {}),
    ('kota_stone_floor',      'polyhaven', 'worn_tile_floor', {}),
    ('patterned_floor_tiles', 'polyhaven', 'dirty_tiles', {}),
    ('concrete_floor_worn',   'polyhaven', 'damaged_concrete_floor', {}),
    ('mud_wet',               'polyhaven', 'brown_mud_02', {}),
    ('mud_puddles_ground',    'polyhaven', 'brown_mud_03', {}),
    ('mud_tracks',            'polyhaven', 'muddy_tracks', {}),
    ('gravel',                'polyhaven', 'rocky_gravel', {}),
    ('grass_ground',          'polyhaven', 'sparse_grass', {}),
    ('leaves_ground',         'polyhaven', 'dry_decay_leaves', {}),
    ('bark_tree',             'polyhaven', 'bark_brown_02', {}),
    ('bark_palm',             'polyhaven', 'palm_bark', {}),
    ('rusty_iron',            'polyhaven', 'rusty_metal_04', {}),
    ('metal_painted_car',     'polyhaven', 'green_metal_rust', {}),
    ('fabric_cotton',         'polyhaven', 'fabric_pattern_05', {'diffuse': 'col_01'}),
    ('fabric_saree',          'polyhaven', 'quatrefoil_jacquard_fabric', {}),
    ('fabric_upholstery',     'polyhaven', 'velour_velvet', {}),
    ('leather_worn',          'polyhaven', 'fabric_leather_02', {}),
    ('rug_pattern',           'polyhaven', 'floral_jacquard', {}),
    ('dust_sheet_cloth',      'polyhaven', 'terlenka', {}),
    ('mirror_frame_wood',     'polyhaven', 'wood_table_worn', {}),
]

MAPS = ('albedo', 'normal', 'rough', 'ao')


def get(url, tries=3):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=180) as r:
                return r.read()
        except Exception as e:  # noqa: BLE001 - retry any network error
            if i == tries - 1:
                raise
            print(f'    retry {url}: {e}')
            time.sleep(2 + 3 * i)


def get_json(url):
    return json.loads(get(url).decode('utf-8'))


def is_jpeg(data):
    return data[:3] == b'\xff\xd8\xff'


# ---------------------------------------------------------------- Poly Haven
def polyhaven_sources(asset_id, opts):
    """-> (dict map->url, meta dict)"""
    files = get_json(f'https://api.polyhaven.com/files/{asset_id}')
    info = get_json(f'https://api.polyhaven.com/info/{asset_id}')

    def url(name):
        m = files.get(name, {}).get(RES, {}).get('jpg')
        return m['url'] if m else None

    urls = {
        'albedo': url(opts.get('diffuse', 'Diffuse')) or url('Diffuse') or url('diff'),
        'normal': url('nor_gl'),
        'rough': url('Rough') or url('rough'),
        'ao': url('AO') or url('ao'),
    }
    meta = {
        'source': 'Poly Haven',
        'page': f'https://polyhaven.com/a/{asset_id}',
        'name': info.get('name', asset_id),
        'authors': info.get('authors', {}),
        'dimensions_mm': info.get('dimensions'),
        'license': 'CC0 1.0',
        'files': urls,
    }
    return urls, meta


def fetch_polyhaven(key, asset_id, opts, dest, force):
    urls, meta = polyhaven_sources(asset_id, opts)
    got = {}
    for m in MAPS:
        path = os.path.join(dest, f'{m}.jpg')
        if urls[m] is None:
            got[m] = None
            continue
        if force or not os.path.exists(path):
            data = get(urls[m])
            if not is_jpeg(data):
                raise RuntimeError(f'{key}: {urls[m]} is not a jpeg')
            with open(path, 'wb') as f:
                f.write(data)
        got[m] = path
    return got, meta


# ---------------------------------------------------------------- ambientCG
ACG_SUFFIX = {'albedo': '_Color.jpg', 'normal': '_NormalGL.jpg',
              'rough': '_Roughness.jpg', 'ao': '_AmbientOcclusion.jpg'}


def fetch_ambientcg(key, asset_id, opts, dest, force):
    if not force and all(os.path.exists(os.path.join(dest, f'{m}.jpg')) for m in ('albedo', 'normal')):
        meta_p = os.path.join(dest, 'meta.json')
        meta = json.load(open(meta_p)) if os.path.exists(meta_p) else {}
        return {m: (os.path.join(dest, f'{m}.jpg') if os.path.exists(os.path.join(dest, f'{m}.jpg')) else None)
                for m in MAPS}, meta
    d = get_json(f'https://ambientcg.com/api/v2/full_json?id={asset_id}&include=downloadData')
    a = d['foundAssets'][0]
    dl = None
    for folder in (a.get('downloadFolders') or {}).values():
        for z in folder['downloadFiletypeCategories'].get('zip', {}).get('downloads', []):
            if z.get('attribute') == f'{RES.upper()}-JPG':
                dl = z['fullDownloadPath']
    if not dl:
        raise RuntimeError(f'{key}: no {RES} jpg zip for {asset_id}')
    zf = zipfile.ZipFile(io.BytesIO(get(dl)))
    got = {m: None for m in MAPS}
    for name in zf.namelist():
        base = os.path.basename(name)
        if not base.lower().endswith('.jpg'):
            continue  # only the jpg maps are read; nothing else is extracted
        for m, suf in ACG_SUFFIX.items():
            if base.endswith(suf):
                data = zf.read(name)
                if not is_jpeg(data):
                    raise RuntimeError(f'{key}: {base} is not a jpeg')
                path = os.path.join(dest, f'{m}.jpg')  # our own file name, never the zip's path
                with open(path, 'wb') as f:
                    f.write(data)
                got[m] = path
    dims = None
    if a.get('dimensionX'):
        dims = [a['dimensionX'] * 10, a['dimensionY'] * 10]  # cm -> mm
    meta = {'source': 'ambientCG', 'page': f'https://ambientcg.com/view?id={asset_id}',
            'name': a.get('displayName', asset_id), 'authors': {'ambientCG (Lennart Demes)': 'All'},
            'dimensions_mm': dims, 'license': 'CC0 1.0', 'files': {'zip': dl}}
    return got, meta


# ---------------------------------------------------------------- main
def make_1k(path):
    from PIL import Image
    out = path[:-4] + '_1k.jpg'
    im = Image.open(path)
    if im.mode not in ('RGB', 'L'):
        im = im.convert('RGB')
    w, h = im.size
    s = 1024 / max(w, h)
    im = im.resize((max(1, round(w * s)), max(1, round(h * s))), Image.LANCZOS)
    im.save(out, quality=90, optimize=True)


def write_credits():
    lines = ['# PBR texture library: credits',
             '',
             'Every texture in `blender/assets_pbr/` is **CC0 1.0 (public domain)**. They come',
             'from Poly Haven (https://polyhaven.com/license) and ambientCG',
             '(https://docs.ambientcg.com/license/). Credit is not required, but we give it anyway.',
             'Run `python3 blender/fetch_pbr.py` to download them (the folder is not in git).',
             '',
             '| key | asset | source | authors | licence |',
             '|---|---|---|---|---|']
    for key, src, aid, _ in CURATED:
        mp = os.path.join(OUT, key, 'meta.json')
        meta = json.load(open(mp)) if os.path.exists(mp) else {}
        page = meta.get('page') or (f'https://polyhaven.com/a/{aid}' if src == 'polyhaven'
                                    else f'https://ambientcg.com/view?id={aid}')
        authors = ', '.join(meta.get('authors', {}).keys()) or '-'
        lines.append(f'| `{key}` | {meta.get("name", aid)} (`{aid}`) | [{page}]({page}) | {authors} | CC0 1.0 |')
    with open(CREDITS, 'w') as f:
        f.write('\n'.join(lines) + '\n')
    print('wrote', CREDITS)


def main(argv):
    force = '--force' in argv
    if '--credits' in argv:
        write_credits()
        return 0
    want = [a for a in argv if not a.startswith('--')]
    os.makedirs(OUT, exist_ok=True)
    failed = []
    for key, src, aid, opts in CURATED:
        if want and key not in want:
            continue
        dest = os.path.join(OUT, key)
        os.makedirs(dest, exist_ok=True)
        print(f'{key:24s} <- {src}:{aid}')
        try:
            fn = fetch_polyhaven if src == 'polyhaven' else fetch_ambientcg
            got, meta = fn(key, aid, opts, dest, force)
            for m, p in got.items():
                if p and (force or not os.path.exists(p[:-4] + '_1k.jpg')):
                    make_1k(p)
            meta['key'] = key
            meta['maps'] = sorted(m for m, p in got.items() if p)
            with open(os.path.join(dest, 'meta.json'), 'w') as f:
                json.dump(meta, f, indent=1)
            print('    maps:', ', '.join(meta['maps']))
        except Exception as e:  # noqa: BLE001
            print(f'    FAILED: {e}')
            failed.append(key)
    write_credits()
    total = 0
    for root, _, files in os.walk(OUT):
        total += sum(os.path.getsize(os.path.join(root, f)) for f in files)
    print(f'library size: {total / 1e6:.1f} MB')
    if failed:
        print('failed:', ' '.join(failed))
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
