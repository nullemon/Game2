#!/usr/bin/env python3
"""Rebuild the Android APK from the game/ folder.

The original APK (exported from Pixelfork) is a WebView shell that serves assets/game/.
This script keeps that shell (manifest, classes.dex, resources) and replaces assets/game/
with the current game/ folder, then zipaligns and signs it.

    python3 android/build_apk.py --build-tools <dir with zipalign+apksigner> [--out the-room-v2.apk]

Signing key: android/release.keystore (created on first run if missing).
KEEP THAT FILE SAFE and never commit it: Android only installs updates signed with the same key.
Passwords come from $APK_KS_PASS (default 'changeit-room').
"""
import argparse, json, os, subprocess, sys, zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE_APK = os.path.join(ROOT, 'the-room-i-never-should-have-v1.apk')
GAME = os.path.join(ROOT, 'game')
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
           'assets/audio/sfx/door_knock.mp3',
           'assets/audio/sfx/door_knock_hesitant.mp3',
           'assets/audio/sfx/door_handle_rattle.mp3',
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


def patch_orientation(axml, value, attr=0x0101001e):
    """Set an integer attribute (default android:screenOrientation 0x0101001e) on every element of a binary AndroidManifest.xml."""
    import struct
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


STORED = ('.png', '.jpg', '.jpeg', '.webp', '.glb', '.woff2', '.ogg', '.mp3', '.m4a', '.arsc')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--build-tools', required=True)
    ap.add_argument('--out', default=os.path.join(ROOT, 'the-room-i-never-should-have-v2.apk'))
    ap.add_argument('--lite', action='store_true', help='LIGHT graphics only (no *_hd files): small APK for cheap phones')
    ap.add_argument('--orientation', default='landscape', choices=list(ORIENTATIONS), help='screen orientation (default landscape)')
    ap.add_argument('--version-code', type=int, default=8, help='android:versionCode (bump every release so it installs as an update)')
    ap.add_argument('--keystore', default=os.path.join(ROOT, 'android', 'release.keystore'))
    a = ap.parse_args()
    pw = os.environ.get('APK_KS_PASS', 'changeit-room')

    # list of baked scenes so the game doesn't have to probe for them
    baked = os.path.join(GAME, 'assets', 'baked')
    if os.path.isdir(baked):
        names = sorted(f[:-5] for f in os.listdir(baked) if f.endswith('.json') and f != 'index.json'
                       and os.path.exists(os.path.join(baked, f[:-5] + '.glb'))
                       and not excluded('assets/baked/' + f[:-5] + '.glb'))
        with open(os.path.join(baked, 'index.json'), 'w') as f:
            json.dump(names, f)
        print('baked scenes:', names)

    tmp = a.out + '.unsigned'
    with zipfile.ZipFile(BASE_APK) as src, zipfile.ZipFile(tmp, 'w') as dst:
        for info in src.infolist():
            if info.filename.startswith('assets/game/') or info.filename.startswith('META-INF/') and info.filename.endswith(('.SF', '.RSA', '.MF')):
                continue
            data = src.read(info.filename)
            if info.filename == 'AndroidManifest.xml':
                data = patch_orientation(data, ORIENTATIONS[a.orientation])
                data = patch_orientation(data, a.version_code, attr=0x0101021b)   # android:versionCode
                old = '\x031.1'.encode('utf-16-le')                                 # versionName "1.1" in the UTF-16 string pool
                new = ('\x03' + (str(a.version_code) + '.0')[:3].ljust(3, '0')).encode('utf-16-le')
                assert data.count(old) == 1, 'versionName "1.1" not found once'
                data = data.replace(old, new)                                     # same length: "8.0" for versionCode 8
            zi = zipfile.ZipInfo(info.filename, date_time=info.date_time)
            zi.compress_type = info.compress_type
            zi.external_attr = info.external_attr
            dst.writestr(zi, data)
        count = 0
        for dirpath, _, files in os.walk(GAME):
            for fn in sorted(files):
                full = os.path.join(dirpath, fn)
                rel = os.path.relpath(full, GAME).replace(os.sep, '/')
                if excluded(rel) or (a.lite and '_hd.' in fn):
                    continue
                arc = 'assets/game/' + rel
                zi = zipfile.ZipInfo(arc, date_time=(1981, 1, 1, 1, 1, 0))
                zi.compress_type = zipfile.ZIP_STORED if fn.lower().endswith(STORED) else zipfile.ZIP_DEFLATED
                with open(full, 'rb') as f:
                    data = f.read()
                if a.lite and rel.startswith('assets/baked/') and fn.endswith('.json') and fn != 'index.json':
                    man = json.loads(data)
                    for k in ('hd', 'lightmaps_hd', 'lightmaps_on_hd', 'lightmaps_off_hd'):
                        man.pop(k, None)
                    data = json.dumps(man).encode()
                dst.writestr(zi, data)
                count += 1
    if a.lite:
        with zipfile.ZipFile(tmp, 'a') as dst:
            zi = zipfile.ZipInfo('assets/game/assets/baked/lite.json', date_time=(1981, 1, 1, 1, 1, 0))
            zi.compress_type = zipfile.ZIP_DEFLATED
            dst.writestr(zi, '{"lite":true}')
    print(f'packed {count} game files' + (' (LIGHT-only build)' if a.lite else ''))

    bt = a.build_tools
    aligned = a.out + '.aligned'
    subprocess.check_call([os.path.join(bt, 'zipalign'), '-f', '-p', '4', tmp, aligned])
    if not os.path.exists(a.keystore):
        print('creating new signing key', a.keystore)
        subprocess.check_call(['keytool', '-genkeypair', '-keystore', a.keystore, '-alias', 'room', '-keyalg', 'RSA',
                               '-keysize', '2048', '-validity', '10000', '-storepass', pw, '-keypass', pw,
                               '-dname', 'CN=The Room I Never Should Have, O=Indie'])
    subprocess.check_call([os.path.join(bt, 'apksigner'), 'sign', '--ks', a.keystore, '--ks-key-alias', 'room',
                           '--ks-pass', 'pass:' + pw, '--key-pass', 'pass:' + pw, '--out', a.out, aligned])
    subprocess.check_call([os.path.join(bt, 'apksigner'), 'verify', a.out])
    os.remove(tmp)
    os.remove(aligned)
    print('APK ready:', a.out, os.path.getsize(a.out) // 1024, 'KB')


if __name__ == '__main__':
    main()
