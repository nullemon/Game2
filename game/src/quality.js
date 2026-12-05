/* Graphics tier: 'light' (every phone) or 'hd' (good phones).
   Auto-detected once from the GPU, memory and CPU; the player can override it in Settings.

   HD needs: navigator.deviceMemory 8 (i.e. 8 GB+), 6+ CPU cores and a 2020+ mid/high-end GPU
   (Adreno 640+, Mali-G76+/G7xx/Immortalis, Xclipse, PowerVR BXM+, Apple). Everything else gets LIGHT. */
export function detectTier() {
  let gpu = '', maxTex = 4096;
  try {
    const c = document.createElement('canvas'), gl = c.getContext('webgl2');
    if (!gl) return { tier: 'light', reason: 'no WebGL2' };
    const ext = gl.getExtension('WEBGL_debug_renderer_info');
    gpu = String(ext ? gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER) || '');
    maxTex = gl.getParameter(gl.MAX_TEXTURE_SIZE) || 4096;
    const lose = gl.getExtension('WEBGL_lose_context'); if (lose) lose.loseContext();
  } catch (e) { return { tier: 'light', reason: 'probe failed' }; }
  const mem = navigator.deviceMemory || 4, cores = navigator.hardwareConcurrency || 4, g = gpu.toLowerCase();
  const adreno = /adreno[^\d]*(\d{3})/.exec(g), mali = /mali-g(\d+)/.exec(g);
  let strong = false;
  if (adreno) strong = +adreno[1] >= 640;
  else if (mali) strong = +mali[1] >= 76 || /mali-g7\d\d|mali-g6\d\d|mali-g7\d\b/.test(g);
  else if (/immortalis|xclipse|apple|bxm|dxt|nvidia|geforce|radeon|intel\(r\) (iris|arc)|swiftshader/.test(g)) strong = !/swiftshader/.test(g);
  else strong = false;
  const desktop = !/android|iphone|ipad|mobile/i.test(navigator.userAgent);
  /* HD peaks at ~1 GB of GPU textures at midnight (even after the HD texture cap): only phones reporting the maximum
     deviceMemory (8 = 8 GB or more) AND a strong GPU get it by default; everyone else starts in LIGHT (Settings can still switch) */
  const hd = maxTex >= 4096 && ((desktop && cores >= 4) || (strong && mem >= 8 && cores >= 6));
  return { tier: hd ? 'hd' : 'light', reason: `${gpu || 'unknown GPU'} · ${mem} GB · ${cores} cores` };
}
