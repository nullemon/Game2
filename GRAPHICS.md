# Graphics options: LIGHT and HD

The game ships two quality options. The **full APK** contains both; the **Lite APK** contains only LIGHT.

## LIGHT (every phone)
- Baked Blender lighting on unlit materials (no real-time lights), 1024 lightmaps, textures ≤ 512 px.
- Characters: low-poly MakeHuman bodies (~10k triangles each).
- About 60k triangles and about 40 MB of GPU textures per area.
- **Recommended:** Android 7+ with an up-to-date Android System WebView; 2 GB RAM or more; any GPU with WebGL 2 (about Adreno 5xx, Mali-G52, PowerVR GE8320 and newer).

## HD (good phones)
- The same baked lighting plus **photo-scanned PBR materials**: normal and roughness maps (CC0, Poly Haven) and 1k textures.
- **2048 lightmaps.**
- **Wet-night reflections** from an environment map.
- **MSAA anti-aliasing** and **soft bloom** around lamps and windows.
- **Extra decorative detail** that LIGHT leaves out.
- Characters: full MakeHuman bodies (~40k triangles) with 2048 skin and clothes textures.
- **Recommended:** a 2020-or-newer mid/high-end phone with **6 GB RAM** (or 4 GB with a strong GPU) and 6–8 CPU cores. GPU: Adreno 640+ (Snapdragon 765G / 855 and up), Mali-G76+ / G77 / G78 / G710+ (Dimensity 900+), Xclipse (Exynos 2200+), or Immortalis.

## How the game chooses
- **First launch:** the game reads the GPU name, RAM (`navigator.deviceMemory`), CPU cores and max texture size, then picks HD or LIGHT (`game/src/quality.js`).
- **Settings → Display → "HD graphics (powerful phones)":** switches live. Scenes reload in the new quality.
- **Safety net:** if HD stays too slow (frames above about 45 ms at the lowest render scale for about 6 s), the game drops to LIGHT and says so.

## APKs
| APK | Size | Contents |
|---|---|---|
| `the-room-i-never-should-have-v8.apk` (v8.0) | ~191 MB | LIGHT + HD (auto-detect, switch in Settings), landscape |
| `the-room-i-never-should-have-v8-lite.apk` (v8.0) | ~56 MB | landscape, LIGHT only, HD switch hidden. For cheap phones and small downloads. |

Build them with `python3 android/build_apk.py --build-tools <dir>`. Add `--lite` for the LIGHT-only APK.

## Credits
- Photo-scanned materials: Poly Haven, CC0. See `blender/assets_pbr_CREDITS.md`.
- Character bodies, skins, hair and clothes: MakeHuman, CC0. See `blender/assets_mh_CREDITS.md`.

## Orientation
The APKs run in **landscape** (either way up, `sensorLandscape`). `android/build_apk.py --orientation portrait|landscape|any` patches the Android manifest; landscape is the default.
