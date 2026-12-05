#!/usr/bin/env python3
"""Rebuild the Android APK and/or Google Play App Bundle (.aab) from the game/ folder.

The original APK (exported from Pixelfork) is a WebView shell that serves assets/game/ through
WebViewAssetLoader (https://appassets.androidplatform.net/game/... -> AssetManager "game/...").
This script keeps that shell (classes.dex, resources) and
  * rewrites the binary AndroidManifest.xml: package name (default com.horror.ojgames, via a real
    AXML string-pool rewrite), versionCode, versionName, screenOrientation; the package name in
    resources.arsc is renamed too,
  * stages game/ through android/compress/compress_assets.mjs (KTX2/Basis GPU textures, meshopt geometry, leaner audio;
    cached, so only changed files are converted) into android/.tools/stage/game and packages that as assets/game/
    (--no-compress packages game/ as it is),
  * APK: zipaligns and signs it with apksigner,
  * AAB: converts the shell to a bundletool base module (aapt2 convert --output-format proto), puts the
    big *_hd.* files in an install-time asset pack when the base module would exceed Play's size limit,
    builds the bundle with bundletool and signs it with jarsigner (same key = Play upload key).
Install-time asset packs are installed as split APKs of the app, so their assets/ are merged into the
app's AssetManager and WebViewAssetLoader serves them at the same URLs as before.

    # full + lite APK
    python3 android/build_apk.py --build-tools <dir with aapt2+zipalign+apksigner> --out the-room-v8.apk
    python3 android/build_apk.py --build-tools <dir> --lite --out the-room-v8-lite.apk
    # Play bundle (+ validation: bundletool validate, build-apks universal / arm64-xxhdpi-sdk33, get-size)
    python3 android/build_apk.py --build-tools <dir> --aab the-room-v8.aab --verify

Signing key: android/release.keystore, alias 'room' (created on first run if missing).
KEEP THAT FILE SAFE and never commit it: Android only installs updates signed with the same key,
and for Play it is the upload key.
Passwords come from $APK_KS_PASS (default 'changeit-room').
bundletool: --bundletool <jar> or $BUNDLETOOL_JAR, else downloaded once to android/.tools/.
Asset stage: node 18+ and ffmpeg; `npm ci` in android/compress is run when node_modules is missing; toktx (KTX-Software 4.4.2)
is downloaded once to android/.tools/ktx/ (sha256-pinned) unless --toktx is given.
"""
import argparse, hashlib, json, os, shutil, struct, subprocess, sys, tempfile, zipfile, zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE_APK = os.path.join(ROOT, 'the-room-i-never-should-have-v1.apk')
SRC_GAME = os.path.join(ROOT, 'game')
GAME = SRC_GAME          # what gets packaged: the compressed stage (see stage_game) or game/ itself with --no-compress
COMPRESS = os.path.join(ROOT, 'android', 'compress')
import fnmatch, re
# files the game never requests at runtime (measured over a full playthrough) - keep the APK lean
KEEP_FONTS = re.compile(r'(barlow-condensed|caveat|permanent-marker|cinzel|creepster)')
EXCLUDE = ['packs/physics-3d/*', 'pixelfork/physics-3d.js', 'packs/sfx/*/files/packs/*', 'packs/sfx/*/files/casual.json', 'assets/screenshot_*',
           # v7-only scenes, letters, obsolete VO/SFX: never requested by the v8 game (measured over full playthroughs)
           'assets/baked/interior_foyer*',
           'assets/baked/interior_back*',
           'assets/ui/letter_*.png',
           'assets/audio/vo/alka_call_far.mp3',
           'assets/audio/vo/alka_hum.mp3',
           'assets/audio/vo/call_dad.mp3',
           'assets/audio/vo/car_dad_1.mp3',
           'assets/audio/vo/car_dad_2.mp3',
           'assets/audio/vo/car_dad_3.mp3',
           'assets/audio/vo/car_mum_2.mp3',
           'assets/audio/vo/child_giggle.mp3',
           'assets/audio/vo/door_alka.mp3',
           'assets/audio/vo/ending_letters.mp3',
           'assets/audio/vo/foyer_dad.mp3',
           'assets/audio/vo/gameover_alka.mp3',
           'assets/audio/vo/gate_dad.mp3',
           'assets/audio/vo/gate_open_dad.mp3',
           'assets/audio/vo/knock_you.mp3',
           'assets/audio/vo/late_behind.mp3',
           'assets/audio/vo/ledger_you.mp3',
           'assets/audio/vo/letter_1.mp3',
           'assets/audio/vo/letter_2.mp3',
           'assets/audio/vo/letter_3.mp3',
           'assets/audio/vo/lock_open_you.mp3',
           'assets/audio/vo/lock_wrong.mp3',
           'assets/audio/vo/mum_call.mp3',
           'assets/audio/vo/name_whisper.mp3',
           'assets/audio/vo/noanswer_dad.mp3',
           'assets/audio/vo/note_alka.mp3',
           'assets/audio/vo/park_dad.mp3',
           'assets/audio/vo/photo_you.mp3',
           'assets/audio/vo/radio_static_dad.mp3',
           'assets/audio/vo/radio_whisper.mp3',
           'assets/audio/vo/room_you.mp3',
           'assets/audio/vo/slam_you.mp3',
           'assets/audio/vo/window_you.mp3',
           'assets/audio/vo/you_chai.mp3',
           'assets/audio/vo/you_exit.mp3',
           'assets/audio/vo/you_letters.mp3',
           'assets/audio/vo/you_ring_inside.mp3',
           'assets/audio/sfx/clock_13.mp3',
           'assets/audio/sfx/lock_click.mp3',
           'assets/audio/sfx/phone_ring_inside.mp3',
           'assets/audio/sfx/dad_step_1.mp3',
           'assets/audio/sfx/dad_step_2.mp3',
           'assets/audio/sfx/dad_step_3.mp3',
           'assets/audio/sfx/dad_step_4.mp3',
           'assets/audio/sfx/dad_step_5.mp3',
           'assets/audio/sfx/mirror_cloth_pull.mp3',
           'assets/audio/sfx/chai_spoon_stir.mp3',
           'assets/audio/sfx/chai_steam_hiss.mp3']
def excluded(rel):
    if any(fnmatch.fnmatch(rel, pat) for pat in EXCLUDE):
        return True
    return rel.startswith('packs/fonts/') and rel.endswith('.woff2') and not KEEP_FONTS.search(rel)
ORIENTATIONS = {'portrait': 1, 'landscape': 6, 'any': 4}   # 6 = sensorLandscape (either way up), 4 = sensor
DEFAULT_PACKAGE = 'com.horror.ojgames'
# files stored uncompressed (already compressed media): in the APK zip and, via BundleConfig, in Play's APKs.
# .glb is NOT here: meshopt-compressed geometry deflates another ~30-40% (the lite APK went 46.5 -> 37.5 MB);
# .ktx2 is (Basis ETC1S is already entropy-coded, UASTC lightmaps are zstd-supercompressed: deflate gains ~nothing)
STORED = ('.png', '.jpg', '.jpeg', '.webp', '.ktx2', '.woff2', '.ogg', '.mp3', '.m4a', '.arsc')
# Google Play: max compressed download size of the base module (and of each feature module) is 200 MB;
# each asset pack may be up to 1.5 GB; base + install-time asset packs together up to 4 GB.
PLAY_BASE_LIMIT_MB = 200
BUNDLETOOL_VERSION = '1.18.3'
BUNDLETOOL_URL = 'https://github.com/google/bundletool/releases/download/%s/bundletool-all-%s.jar' % ((BUNDLETOOL_VERSION,) * 2)
BUNDLETOOL_SHA256 = 'a099cfa1543f55593bc2ed16a70a7c67fe54b1747bb7301f37fdfd6d91028e29'
KS_ALIAS = 'room'

A_VERSION_CODE, A_VERSION_NAME, A_ORIENTATION = 0x0101021b, 0x0101021c, 0x0101001e
A_NAME, A_AUTHORITIES, A_TASK_AFFINITY = 0x01010003, 0x01010018, 0x01010012
PERMISSION_TAGS = ('permission', 'permission-group', 'permission-tree', 'uses-permission', 'uses-permission-sdk-23')


def patch_orientation(axml, value, attr=A_ORIENTATION):
    """Set an integer attribute (default android:screenOrientation 0x0101001e) on every element of a binary AndroidManifest.xml."""
    b = bytearray(axml)
    off, res_ids, patched = 8, [], 0
    while off < len(b):
        ctype, hsize, csize = struct.unpack_from('<HHI', b, off)
        if ctype == 0x0180:                                   # resource map: string index -> attr id
            res_ids = list(struct.unpack_from('<%dI' % ((csize - hsize) // 4), b, off + hsize))
        elif ctype == 0x0102:                                 # start element
            ext = off + hsize
            astart, asize, acount = struct.unpack_from('<HHH', b, ext + 8)
            for i in range(acount):
                a = ext + astart + i * asize
                name = struct.unpack_from('<I', b, a + 4)[0]
                if name < len(res_ids) and res_ids[name] == attr:
                    struct.pack_into('<I', b, a + 16, value)    # typedValue.data
                    patched += 1
        off += csize
    assert patched, 'attribute %#x not found in manifest' % attr
    return bytes(b)


# ---------- binary XML (AXML) string pool ----------
def _read_pool(b, off):
    ctype, hsize, csize, count, scount, flags, sstart, ststart = struct.unpack_from('<HHIIIIII', b, off)
    assert ctype == 0x0001, 'no string pool at %d' % off
    utf8 = bool(flags & 0x100)
    offs = struct.unpack_from('<%dI' % count, b, off + hsize)
    style_offs = list(struct.unpack_from('<%dI' % scount, b, off + hsize + 4 * count))
    strings = []
    for o in offs:
        p = off + sstart + o
        if utf8:
            for _ in range(2):                                # utf-16 length, then utf-8 byte length
                n = b[p]; p += 1
                if n & 0x80:
                    n = ((n & 0x7f) << 8) | b[p]; p += 1
            strings.append(bytes(b[p:p + n]).decode('utf-8'))
        else:
            n = struct.unpack_from('<H', b, p)[0]; p += 2
            if n & 0x8000:
                n = ((n & 0x7fff) << 16) | struct.unpack_from('<H', b, p)[0]; p += 2
            strings.append(bytes(b[p:p + 2 * n]).decode('utf-16-le'))
    styles = bytes(b[off + ststart:off + csize]) if scount else b''
    return dict(strings=strings, utf8=utf8, flags=flags, style_offs=style_offs, styles=styles, size=csize)


def _write_pool(p):
    def len8(n):
        return bytes([(n >> 8) | 0x80, n & 0xff]) if n > 0x7f else bytes([n])
    data, offs = bytearray(), []
    for s in p['strings']:
        offs.append(len(data))
        if p['utf8']:
            e = s.encode('utf-8')
            data += len8(len(s.encode('utf-16-le')) // 2) + len8(len(e)) + e + b'\0'
        else:
            e = s.encode('utf-16-le'); n = len(e) // 2
            data += (struct.pack('<H', n) if n < 0x8000 else struct.pack('<HH', 0x8000 | (n >> 16), n & 0xffff)) + e + b'\0\0'
    data += b'\0' * (-len(data) % 4)
    count, scount, hsize = len(p['strings']), len(p['style_offs']), 28
    sstart = hsize + 4 * count + 4 * scount
    ststart = sstart + len(data) if scount else 0
    body = struct.pack('<%dI' % count, *offs) + struct.pack('<%dI' % scount, *p['style_offs']) + bytes(data) + p['styles']
    flags = p['flags'] & ~1                                    # appended strings: pool is no longer sorted
    return struct.pack('<HHIIIIII', 1, hsize, hsize + len(body), count, scount, flags, sstart, ststart) + body


def _rename(value, old, new):
    """'<old>' / '<old>.x' -> '<new>' / '<new>.x' (also inside ';'-separated authority lists)."""
    return ';'.join(new + p[len(old):] if p == old or p.startswith(old + '.') else p for p in value.split(';'))


def rewrite_manifest_strings(axml, package, version_name):
    """Set manifest package, android:versionName and the package-derived names (provider authorities,
    permission names, taskAffinity) in a binary AndroidManifest.xml. New strings are appended to the
    string pool and the attributes are pointed at them, so nothing else that shares a string changes.
    Class names (android:name of activities etc.) are code and are left alone. Returns (axml, old_package)."""
    b = bytes(axml)
    assert struct.unpack_from('<H', b, 0)[0] == 0x0003, 'not a binary XML file'
    pool = _read_pool(b, 8)
    strs = pool['strings']
    edits, old_pkg, res_ids = [], None, []                    # (attribute offset, new string)
    off = 8
    while off < len(b):
        ctype, hsize, csize = struct.unpack_from('<HHI', b, off)
        if ctype == 0x0180:
            res_ids = list(struct.unpack_from('<%dI' % ((csize - hsize) // 4), b, off + hsize))
        elif ctype == 0x0102:
            ext = off + hsize
            tag = strs[struct.unpack_from('<I', b, ext + 4)[0]]
            astart, asize, acount = struct.unpack_from('<HHH', b, ext + 8)
            for i in range(acount):
                a = ext + astart + i * asize
                _, aname, _ = struct.unpack_from('<III', b, a)
                dtype, data = b[a + 15], struct.unpack_from('<I', b, a + 16)[0]
                rid = res_ids[aname] if aname < len(res_ids) else 0
                if tag == 'manifest' and rid == 0 and strs[aname] == 'package':
                    assert dtype == 0x03
                    old_pkg = strs[data]
                    edits.append((a, package, 'package'))
                elif rid == A_VERSION_NAME and version_name is not None:
                    assert dtype == 0x03, 'versionName is not a plain string'
                    edits.append((a, version_name, 'versionName'))
                elif dtype == 0x03 and (rid in (A_AUTHORITIES, A_TASK_AFFINITY) or (rid == A_NAME and tag in PERMISSION_TAGS)):
                    edits.append((a, data, 'derived'))       # resolved below, once old_pkg is known
        off += csize
    assert old_pkg, 'manifest package attribute not found'
    new_strings, final = {}, []
    for a, val, kind in edits:
        if kind == 'derived':
            old_val = strs[val]
            val = _rename(old_val, old_pkg, package)
            if val == old_val:
                continue
            print('  manifest: %s -> %s' % (old_val, val))
        if val not in new_strings:
            new_strings[val] = len(strs) + len(new_strings)
        final.append((a, new_strings[val]))
    pool['strings'] = strs + list(new_strings)
    new_pool = _write_pool(pool)
    delta = len(new_pool) - pool['size']
    out = bytearray(b[:8] + new_pool + b[8 + pool['size']:])
    struct.pack_into('<I', out, 4, len(out))
    for a, idx in final:                                      # rawValue and typedValue.data
        struct.pack_into('<I', out, a + delta + 8, idx)
        struct.pack_into('<I', out, a + delta + 16, idx)
    return bytes(out), old_pkg


def patch_arsc_package(arsc, package):
    """Rename the package in resources.arsc (fixed 128 x UTF-16 field of each package chunk)."""
    b = bytearray(arsc)
    ctype, hsize = struct.unpack_from('<HH', b, 0)
    assert ctype == 0x0002, 'not a resource table'
    off, n = hsize, 0
    name = package.encode('utf-16-le')
    assert len(name) < 256
    while off < len(b):
        t, h, s = struct.unpack_from('<HHI', b, off)
        if t == 0x0200:
            b[off + 12:off + 12 + 256] = name.ljust(256, b'\0')
            n += 1
        off += s
    assert n, 'no package chunk in resources.arsc'
    return bytes(b)


# ---------- inputs ----------
def write_baked_index():
    """List of baked scenes so the game doesn't have to probe for them (game/assets/baked/index.json)."""
    baked = os.path.join(SRC_GAME, 'assets', 'baked')
    if not os.path.isdir(baked):
        return
    names = sorted(f[:-5] for f in os.listdir(baked) if f.endswith('.json') and f != 'index.json'
                   and os.path.exists(os.path.join(baked, f[:-5] + '.glb'))
                   and not excluded('assets/baked/' + f[:-5] + '.glb'))
    path, text = os.path.join(baked, 'index.json'), json.dumps(names)
    try:
        old = open(path).read()
    except OSError:
        old = None
    if old != text:
        with open(path, 'w') as f:
            f.write(text)
    print('baked scenes:', names)


def stage_game(a):
    """Run the asset compressor into the stage dir; returns the folder to package."""
    if a.no_compress:
        return SRC_GAME
    if not os.path.isdir(os.path.join(COMPRESS, 'node_modules')):
        subprocess.check_call(['npm', 'ci', '--no-audit', '--no-fund'], cwd=COMPRESS)
    dst = os.path.join(os.path.abspath(a.stage_dir), 'game')
    cmd = ['node', os.path.join(COMPRESS, 'compress_assets.mjs'), '--src', SRC_GAME, '--dst', dst, '--jobs', str(a.jobs)]
    if a.lite:
        cmd.append('--light-only')               # *_hd files are not shipped: don't spend time converting them
    if a.toktx:
        cmd += ['--toktx', a.toktx]
    subprocess.check_call(cmd)
    return dst


def game_files(lite):
    """Yield (path relative to game/, bytes) for every file that ships."""
    for dirpath, dirs, files in os.walk(GAME):
        dirs.sort()
        for fn in sorted(files):
            full = os.path.join(dirpath, fn)
            rel = os.path.relpath(full, GAME).replace(os.sep, '/')
            if excluded(rel) or (lite and '_hd.' in fn):
                continue
            with open(full, 'rb') as f:
                data = f.read()
            if lite and rel.startswith('assets/baked/') and fn.endswith('.json') and fn != 'index.json':
                man = json.loads(data)
                for k in ('hd', 'lightmaps_hd', 'lightmaps_on_hd', 'lightmaps_off_hd'):
                    man.pop(k, None)
                data = json.dumps(man).encode()
            yield rel, data
    if lite:
        yield 'assets/baked/lite.json', b'{"lite":true}'


def stored(name):
    return name.lower().endswith(STORED)


# launcher icon (mipmap/ic_launcher) PNGs inside the Pixelfork shell, by density size
ICON_FILES = {'res/9w.png': 48, 'res/yn.png': 72, 'res/FS.png': 96, 'res/RJ.png': 144, 'res/o-.png': 192}


def icon_png(a, name, data):
    """Replace a launcher icon with android/icon/ic_launcher_<size>.png (same size as the shell's)."""
    size = ICON_FILES[name]
    w, h = struct.unpack('>II', data[16:24])
    assert (w, h) == (size, size), 'unexpected launcher icon size %s: %dx%d' % (name, w, h)
    path = os.path.join(a.icon_dir, 'ic_launcher_%d.png' % size)
    with open(path, 'rb') as f:
        new = f.read()
    assert new[:8] == b'\x89PNG\r\n\x1a\n' and struct.unpack('>II', new[16:24]) == (size, size), 'bad icon ' + path
    return new


def shell_entries(a):
    """The Pixelfork shell minus assets/game/ and its old signature, with manifest + resources.arsc patched."""
    out = []
    with zipfile.ZipFile(BASE_APK) as src:
        for info in src.infolist():
            n = info.filename
            if n.startswith('assets/game/') or n.startswith('META-INF/') and n.endswith(('.SF', '.RSA', '.EC', '.DSA', '.MF')):
                continue
            data = src.read(n)
            if n == 'AndroidManifest.xml':
                data = patch_orientation(data, ORIENTATIONS[a.orientation])
                data = patch_orientation(data, a.version_code, attr=A_VERSION_CODE)
                data, old_pkg = rewrite_manifest_strings(data, a.package, a.version_name)
                print('manifest: package %s -> %s, versionCode %d, versionName %s' % (old_pkg, a.package, a.version_code, a.version_name))
            elif n == 'resources.arsc':
                data = patch_arsc_package(data, a.package)
            elif n in ICON_FILES and a.icon_dir:
                data = icon_png(a, n, data)
            out.append((info, data))
    return out


def ensure_keystore(a, pw):
    if not os.path.exists(a.keystore):
        print('creating new signing key', a.keystore)
        subprocess.check_call(['keytool', '-genkeypair', '-keystore', a.keystore, '-alias', KS_ALIAS, '-keyalg', 'RSA',
                               '-keysize', '2048', '-validity', '10000', '-storepass', pw, '-keypass', pw,
                               '-dname', 'CN=The Room I Never Should Have, O=Indie'])


def tool(a, name):
    return os.path.join(a.build_tools, name)


# ---------- APK ----------
def build_apk(a, pw, shell, out):
    tmp = out + '.unsigned'
    count = 0
    with zipfile.ZipFile(tmp, 'w') as dst:
        for info, data in shell:
            zi = zipfile.ZipInfo(info.filename, date_time=info.date_time)
            zi.compress_type = info.compress_type
            zi.external_attr = info.external_attr
            dst.writestr(zi, data)
        for rel, data in game_files(a.lite):
            zi = zipfile.ZipInfo('assets/game/' + rel, date_time=(1981, 1, 1, 1, 1, 0))
            zi.compress_type = zipfile.ZIP_STORED if stored(rel) else zipfile.ZIP_DEFLATED
            dst.writestr(zi, data)
            count += 1
    print(f'packed {count} game files' + (' (LIGHT-only build)' if a.lite else ''))
    aligned = out + '.aligned'
    subprocess.check_call([tool(a, 'zipalign'), '-f', '-p', '4', tmp, aligned])
    subprocess.check_call([tool(a, 'apksigner'), 'sign', '--ks', a.keystore, '--ks-key-alias', KS_ALIAS,
                           '--ks-pass', 'pass:' + pw, '--key-pass', 'pass:' + pw, '--out', out, aligned])
    subprocess.check_call([tool(a, 'apksigner'), 'verify', out])
    os.remove(tmp)
    os.remove(aligned)
    print(subprocess.check_output([tool(a, 'aapt2'), 'dump', 'badging', out], text=True).splitlines()[0])
    print('APK ready:', out, os.path.getsize(out) // 1024, 'KB')


# ---------- AAB ----------
def bundletool_jar(a):
    jar = a.bundletool or os.environ.get('BUNDLETOOL_JAR') or os.path.join(ROOT, 'android', '.tools', 'bundletool-all-%s.jar' % BUNDLETOOL_VERSION)
    if not os.path.exists(jar):
        os.makedirs(os.path.dirname(jar), exist_ok=True)
        print('downloading', BUNDLETOOL_URL)
        subprocess.check_call(['curl', '-fsSL', '-o', jar + '.part', BUNDLETOOL_URL])
        with open(jar + '.part', 'rb') as f:
            digest = hashlib.sha256(f.read()).hexdigest()
        if digest != BUNDLETOOL_SHA256:
            os.remove(jar + '.part')
            sys.exit('bundletool download checksum mismatch: %s' % digest)
        os.rename(jar + '.part', jar)
    return jar


def bundletool(a, *args, capture=False):
    cmd = ['java', '-jar', bundletool_jar(a)] + list(args)
    if capture:
        return subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True).stdout
    subprocess.check_call(cmd)


def ks_args(a, pw):
    return ['--ks=' + a.keystore, '--ks-key-alias=' + KS_ALIAS, '--ks-pass=pass:' + pw, '--key-pass=pass:' + pw]


ASSET_PACK_MANIFEST = '''<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android"
    xmlns:dist="http://schemas.android.com/apk/distribution"
    package="%s" split="%s">
  <dist:module dist:type="asset-pack">
    <dist:fusing dist:include="true" />
    <dist:delivery><dist:install-time /></dist:delivery>
  </dist:module>
</manifest>
'''


def in_hd_pack(a, rel):
    fn = rel.rsplit('/', 1)[-1]
    return any(fnmatch.fnmatch(fn, g) for g in a.hd_pack_glob)


def build_aab(a, pw, shell, work):
    # 1. shell (manifest, resources, dex, kotlin/, META-INF extras) -> proto format
    shell_apk, proto_apk = os.path.join(work, 'shell.apk'), os.path.join(work, 'shell-proto.apk')
    with zipfile.ZipFile(shell_apk, 'w', zipfile.ZIP_DEFLATED) as z:
        for info, data in shell:
            z.writestr(info.filename, data)
    subprocess.check_call([tool(a, 'aapt2'), 'convert', '--output-format', 'proto', '-o', proto_apk, shell_apk])

    # 2. base module: manifest/ dex/ res/ resources.pb assets/ root/
    base_zip, pack_zip = os.path.join(work, 'base.zip'), os.path.join(work, a.hd_pack_name + '.zip')
    est_base = os.path.getsize(shell_apk)       # download-size estimate: gzip-like, as bundletool get-size / Play
    est_hd, n_base, n_hd = 0, 0, 0
    with zipfile.ZipFile(base_zip, 'w', zipfile.ZIP_STORED) as base, zipfile.ZipFile(pack_zip, 'w', zipfile.ZIP_STORED) as pack:
        with zipfile.ZipFile(proto_apk) as p:
            for info in p.infolist():
                n = info.filename
                if n == 'AndroidManifest.xml':
                    dst = 'manifest/AndroidManifest.xml'
                elif n == 'resources.pb' or n.startswith(('res/', 'assets/', 'lib/')):
                    dst = n
                elif re.fullmatch(r'classes\d*\.dex', n):
                    dst = 'dex/' + n
                else:
                    dst = 'root/' + n                         # kotlin/*.kotlin_builtins, META-INF/*.version ...
                base.writestr(dst, p.read(n))
        for rel, data in game_files(a.lite):
            size = len(zlib.compress(data, 6))
            if a.hd_pack != 'off' and in_hd_pack(a, rel):
                pack.writestr('assets/game/' + rel, data)
                est_hd += size; n_hd += 1
            else:
                base.writestr('assets/game/' + rel, data)
                est_base += size; n_base += 1
    mb = 1000 * 1000
    use_pack = n_hd > 0 and (a.hd_pack == 'on' or est_base + est_hd > a.base_limit_mb * mb)
    print('estimated download: base %.1f MB + HD %.1f MB (%d files) -> limit %d MB: %s' % (
        est_base / mb, est_hd / mb, n_hd, a.base_limit_mb,
        ('HD files in install-time asset pack "%s"' % a.hd_pack_name) if use_pack else 'everything in base'))
    if n_hd and not use_pack:                                 # fits: fold the HD files back into base
        with zipfile.ZipFile(base_zip, 'a', zipfile.ZIP_STORED) as base, zipfile.ZipFile(pack_zip) as pack:
            for info in pack.infolist():
                base.writestr(info.filename, pack.read(info.filename))
    modules = [base_zip]
    if use_pack:
        man_xml, man_apk = os.path.join(work, 'pack-manifest.xml'), os.path.join(work, 'pack-manifest.apk')
        with open(man_xml, 'w') as f:
            f.write(ASSET_PACK_MANIFEST % (a.package, a.hd_pack_name))
        subprocess.check_call([tool(a, 'aapt2'), 'link', '--proto-format', '--manifest', man_xml, '-o', man_apk])
        with zipfile.ZipFile(man_apk) as m, zipfile.ZipFile(pack_zip, 'a') as pack:
            pack.writestr('manifest/AndroidManifest.xml', m.read('AndroidManifest.xml'))
        modules.append(pack_zip)

    # 3. bundle config: already-compressed media stay uncompressed in the generated APKs (= STORED in build_apk)
    cfg = os.path.join(work, 'BundleConfig.json')
    with open(cfg, 'w') as f:
        json.dump({'compression': {'uncompressedGlob': ['assets/**%s' % e for e in STORED if e != '.arsc']}}, f, indent=1)
    out = a.aab
    bundletool(a, 'build-bundle', '--modules=' + ','.join(modules), '--config=' + cfg, '--output=' + out, '--overwrite')

    # 4. sign with the upload key (jarsigner, like Android Studio / Gradle do for bundles)
    subprocess.run(['jarsigner', '-keystore', a.keystore, '-storepass', pw, '-keypass', pw, '-sigalg', 'SHA256withRSA',
                    '-digestalg', 'SHA-256', out, KS_ALIAS], check=True, stdout=subprocess.DEVNULL)
    v = subprocess.run(['jarsigner', '-verify', out], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True).stdout
    assert 'jar verified.' in v, v
    print('jarsigner -verify: jar verified.')
    v = bundletool(a, 'validate', '--bundle=' + out, capture=True)
    print('bundletool validate: OK -', ', '.join(re.findall(r'^\s*((?:Feature module|Asset pack): \S+)', v, re.M)))
    print('AAB ready:', out, os.path.getsize(out) // 1024, 'KB', '(modules: %s)' % ', '.join(
        os.path.basename(m)[:-4] for m in modules))
    return use_pack


def verify_aab(a, pw, work, use_pack):
    """Generate APKs from the bundle like Play would and check them."""
    aab = a.aab
    out = {}
    print('\n== universal APK ==')
    uni = os.path.join(work, 'universal.apks')
    bundletool(a, 'build-apks', '--bundle=' + aab, '--output=' + uni, '--mode=universal', '--overwrite', *ks_args(a, pw))
    with zipfile.ZipFile(uni) as z:
        z.extract('universal.apk', work)
    apk = os.path.join(work, 'universal.apk')
    check_apk(a, apk, expect_hd=not a.lite)
    print('\n== device: arm64-v8a, xxhdpi (480 dpi), SDK 33, en-US ==')
    spec = os.path.join(work, 'device.json')
    with open(spec, 'w') as f:
        json.dump({'supportedAbis': ['arm64-v8a', 'armeabi-v7a', 'armeabi'], 'supportedLocales': ['en-US'],
                   'screenDensity': 480, 'sdkVersion': 33}, f)
    dev = os.path.join(work, 'device.apks')
    bundletool(a, 'build-apks', '--bundle=' + aab, '--output=' + dev, '--device-spec=' + spec, '--overwrite', *ks_args(a, pw))
    ddir = os.path.join(work, 'device')
    with zipfile.ZipFile(dev) as z:
        z.extractall(ddir)
    seen = set()
    for dirpath, _, files in os.walk(ddir):
        for fn in sorted(files):
            if fn.endswith('.apk'):
                p = os.path.join(dirpath, fn)
                names = zipfile.ZipFile(p).namelist()
                game = [n for n in names if n.startswith('assets/game/')]
                seen.update(game)
                pkg = re.search(r"package=\"([^\"]+)\"", subprocess.check_output(
                    [tool(a, 'aapt2'), 'dump', 'xmltree', '--file', 'AndroidManifest.xml', p], text=True))
                split = re.search(r'split="([^"]*)"', subprocess.check_output(
                    [tool(a, 'aapt2'), 'dump', 'xmltree', '--file', 'AndroidManifest.xml', p], text=True))
                print('  %-32s %8d KB  package=%s split=%s  %d game files' % (
                    os.path.relpath(p, ddir), os.path.getsize(p) // 1024, pkg and pkg.group(1),
                    split.group(1) if split else '-', len(game)))
                subprocess.check_call([tool(a, 'apksigner'), 'verify', p])
    for need in ('assets/game/index.html',):
        assert need in seen, need + ' missing from device APKs'
    if use_pack:
        assert any('_hd.' in n for n in seen), 'no HD files in device APKs'
    print('  device APK set has assets/game/index.html' + (' and HD files' if use_pack else ''))
    # get-size --modules=<asset pack> counts the base module too (its dependency): pack alone = that - base
    print('\n== compressed download sizes (bundletool get-size total) ==')
    allapks = os.path.join(work, 'all.apks')
    bundletool(a, 'build-apks', '--bundle=' + aab, '--output=' + allapks, '--overwrite', *ks_args(a, pw))
    b_dev, (b_lo, b_hi) = get_size(a, dev, 'base')[1], get_size(a, allapks, 'base')
    print('  %-10s arm64/xxhdpi/sdk33: %6.1f MB   all devices: %6.1f - %6.1f MB   (Play limit for base: %d MB)' % (
        'base', b_dev / 1e6, b_lo / 1e6, b_hi / 1e6, PLAY_BASE_LIMIT_MB))
    if use_pack:
        t_dev, (t_lo, t_hi) = get_size(a, dev, a.hd_pack_name)[1], get_size(a, allapks, a.hd_pack_name)
        print('  %-10s arm64/xxhdpi/sdk33: %6.1f MB   all devices: %6.1f - %6.1f MB   (asset pack limit 1.5 GB)' % (
            a.hd_pack_name, (t_dev - b_dev) / 1e6, (t_lo - b_lo) / 1e6, (t_hi - b_hi) / 1e6))
        print('  %-10s arm64/xxhdpi/sdk33: %6.1f MB   all devices: %6.1f - %6.1f MB' % ('TOTAL', t_dev / 1e6, t_lo / 1e6, t_hi / 1e6))


def get_size(a, apks, module):
    out = bundletool(a, 'get-size', 'total', '--apks=' + apks, '--modules=' + module, capture=True)
    lo, hi = out.strip().splitlines()[-1].split(',')
    return int(lo), int(hi)


def check_apk(a, apk, expect_hd):
    badging = subprocess.check_output([tool(a, 'aapt2'), 'dump', 'badging', apk], text=True)
    print(' ', badging.splitlines()[0])
    assert "package: name='%s'" % a.package in badging
    print(' ', subprocess.check_output([tool(a, 'apksigner'), 'verify', '--print-certs', apk], text=True).strip().replace('\n', '\n  '))
    z = zipfile.ZipFile(apk)
    infos = {i.filename: i for i in z.infolist()}
    assert 'assets/game/index.html' in infos, 'index.html missing'
    hd = [n for n in infos if n.startswith('assets/game/') and '_hd.' in n]
    if expect_hd:
        assert hd, 'HD files missing'
    media = [i for n, i in infos.items() if n.startswith('assets/game/') and stored(n)]
    deflated = [i.filename for i in media if i.compress_type != zipfile.ZIP_STORED]
    print('  %d files under assets/game/ (%d HD), %d media files, %d of them compressed %s' % (
        sum(n.startswith('assets/game/') for n in infos), len(hd), len(media), len(deflated), deflated[:3]))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--build-tools', required=True, help='Android build-tools dir (aapt2, zipalign, apksigner)')
    ap.add_argument('--out', help='APK to build (default the-room-i-never-should-have-v2.apk when --aab is not given)')
    ap.add_argument('--aab', help='also/instead build a Google Play App Bundle here')
    ap.add_argument('--lite', action='store_true', help='LIGHT graphics only (no *_hd files): small APK for cheap phones')
    ap.add_argument('--package', default=DEFAULT_PACKAGE, help='application id (default %(default)s)')
    ap.add_argument('--orientation', default='landscape', choices=list(ORIENTATIONS), help='screen orientation (default landscape)')
    ap.add_argument('--version-code', type=int, default=8, help='android:versionCode (bump every release so it installs as an update)')
    ap.add_argument('--version-name', help='android:versionName (default "<versionCode>.0")')
    ap.add_argument('--icon-dir', default=os.path.join(ROOT, 'android', 'icon'),
                    help='launcher icons ic_launcher_{48,72,96,144,192}.png ("" keeps the shell icon)')
    ap.add_argument('--keystore', default=os.path.join(ROOT, 'android', 'release.keystore'))
    ap.add_argument('--hd-pack', default='auto', choices=['auto', 'on', 'off'],
                    help='AAB: put HD files in an install-time asset pack: auto = only if the base module would exceed --base-limit-mb')
    ap.add_argument('--hd-pack-name', default='hd_assets')
    ap.add_argument('--hd-pack-glob', action='append', help='file-name glob of files for the HD pack (default *_hd.*; repeatable)')
    ap.add_argument('--base-limit-mb', type=int, default=150,
                    help='AAB, --hd-pack auto: split when the estimated compressed download of everything exceeds this many MB '
                         '(Play hard limit for the base module: %d MB; default %%(default)s leaves headroom for estimate error and growth)' % PLAY_BASE_LIMIT_MB)
    ap.add_argument('--bundletool', help='bundletool-all jar (default $BUNDLETOOL_JAR or android/.tools/, downloaded if missing)')
    ap.add_argument('--verify', action='store_true', help='AAB: build universal + arm64/xxhdpi/sdk33 APKs from it, check them, print sizes')
    ap.add_argument('--keep-work', action='store_true', help='AAB: keep the intermediate work dir')
    ap.add_argument('--no-compress', action='store_true', help='package game/ as it is (no KTX2/meshopt/audio stage)')
    ap.add_argument('--stage-dir', default=os.path.join(ROOT, 'android', '.tools', 'stage'), help='where the compressed copy of game/ is built')
    ap.add_argument('--jobs', type=int, default=min(4, os.cpu_count() or 1), help='asset stage: parallel encoder threads')
    ap.add_argument('--toktx', help='asset stage: toktx binary (default: pinned KTX-Software in android/.tools/ktx, downloaded once)')
    a = ap.parse_args()
    a.version_name = a.version_name or '%d.0' % a.version_code
    a.hd_pack_glob = a.hd_pack_glob or ['*_hd.*']
    if not re.fullmatch(r'[a-zA-Z][a-zA-Z0-9_]*(\.[a-zA-Z][a-zA-Z0-9_]*)+', a.package):
        sys.exit('invalid package name: ' + a.package)
    if not re.fullmatch(r'[a-zA-Z][a-zA-Z0-9_]*', a.hd_pack_name):
        sys.exit('asset pack name must start with a letter and contain only letters, digits and _')
    if not a.out and not a.aab:
        a.out = os.path.join(ROOT, 'the-room-i-never-should-have-v2.apk')
    pw = os.environ.get('APK_KS_PASS', 'changeit-room')

    write_baked_index()
    global GAME
    GAME = stage_game(a)
    print('packaging', GAME)
    ensure_keystore(a, pw)
    shell = shell_entries(a)
    if a.out:
        build_apk(a, pw, shell, os.path.abspath(a.out))
    if a.aab:
        a.aab = os.path.abspath(a.aab)
        work = tempfile.mkdtemp(prefix='aab-work-', dir=os.path.dirname(a.aab))
        try:
            use_pack = build_aab(a, pw, shell, work)
            if a.verify:
                verify_aab(a, pw, work, use_pack)
        finally:
            if a.keep_work:
                print('work dir kept:', work)
            else:
                shutil.rmtree(work, ignore_errors=True)


if __name__ == '__main__':
    main()
