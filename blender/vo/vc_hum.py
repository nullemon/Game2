import torch, soundfile as sf, numpy as np, librosa, sys
torch.set_num_threads(1)
from chatterbox.vc import ChatterboxVC
vc = ChatterboxVC.from_pretrained("cpu")
src = "../vo2cache/takes/_x_hum_dia0.wav"
a, sr = sf.read(src); a = a[: int(10.5 * sr)]
sf.write("aud/hum_src.wav", a.astype(np.float32), sr)
w = vc.generate("aud/hum_src.wav", target_voice_path="/home/user/Game2/blender/vo/refs/alka.wav").squeeze().numpy()
sf.write("aud/hum_vc_alka.wav", w, vc.sr)
def f0(x, s):
    x = librosa.resample(x.astype(np.float32), orig_sr=s, target_sr=16000)
    f, _, _ = librosa.pyin(x, fmin=70, fmax=600, sr=16000, hop_length=160); return f
f1, f2 = f0(a, sr), f0(w, vc.sr); n = min(len(f1), len(f2)); m = ~np.isnan(f1[:n]) & ~np.isnan(f2[:n])
c = np.corrcoef(np.log(f1[:n][m]), np.log(f2[:n][m]))[0, 1] if m.sum() > 10 else 0
print("dur", len(w) / vc.sr, "f0 src", np.nanmedian(f1), "vc", np.nanmedian(f2), "corr", c, "voiced", np.mean(~np.isnan(f2)))
