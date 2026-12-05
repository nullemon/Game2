# Model Editor

A small in-browser 3D editor. Open `index.html` in a browser (Chrome/Edge/Firefox) with internet access; three.js loads from a CDN.

- **Open** or drag & drop: `.glb`, `.gltf` (select the `.gltf` together with its `.bin` and textures), `.obj`, `.fbx`, `.stl`
- **Scene list:** click to select, 👁 to hide/show
- **Move / rotate / scale:** gizmo (W / E / R) or type exact numbers
- **Hide** (H), **delete** (Del), **duplicate** (Ctrl+D), **undo/redo** (Ctrl+Z / Ctrl+Shift+Z)
- **Material:** colour tint, roughness, metalness, opacity, replace or download a texture
- **Export GLB:** saves only visible parts as `edited.glb`

If double-clicking the file doesn't load models (some browsers block modules from `file://`), serve the folder:

```bash
cd tools/model-editor && python3 -m http.server 8000
```

Then open http://localhost:8000.
