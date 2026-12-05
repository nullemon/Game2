"""Google Play store screenshots, "phone mockup" style, matching the Scream icon + feature graphic (Cinzel, red -> black).
1920 x 1080 RGB PNGs: moody red/black gradient + a blurred, red-graded copy of the shot + mist + film grain + vignette,
a big Cinzel Black caption with a red glow and a smaller subline, and a modern Android phone held landscape (slim
bezels, punch-hole camera, side buttons, glass reflection, soft shadow, red rim glow, optional tilt) whose 20:9 screen
shows the in-game capture (cover-fit: 20:9 captures fill it exactly, others are centre-cropped).

Usage:  python scenes/icons/store_screens.py [map.json] [out_dir]
  map.json: {"CAPTION": "shot.png", ...}  or  {"CAPTION": {"shot": "shot.png", "sub": "subline", "tilt": -3}, ...}
  (order = screen order; a caption that matches a default below reuses its subline/tilt when none is given)
  default out_dir: android/store/screens  -> screen_<n>.png + preview.png
Fonts: Cinzel (SIL OFL, game/packs/fonts), static instances made by feature_graphic.cinzel() into out/icons/v2/fonts."""
import os, sys, json, math
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
REPO = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
W, H = 1920, 1080
SCR_AR = 20 / 9
SS = 2                      # phone supersampling
SCRATCH = '/tmp/claude-0/-home-user-Game2/4e99b9a6-ef58-518e-8758-26fadb8c9ccb/scratchpad'

DEFAULTS = [
    ('BASED ON A TRUE STORY', 'One night. One house. One door.', '1-true-story', -2.5),
    ('SHE IS ALWAYS SOMEWHERE', 'A ghost that roams the house on her own', '2-she-roams', 2.5),
    ('A FAMILY THAT FEELS REAL', 'Fully voiced. Until the night takes them.', '3-family', 0),
    ('SOLVE PUZZLES IN THE DARK', 'Fuses, an old radio, a locked door', '4-puzzles', -2.0),
    ("DON'T OPEN YOUR EYES", 'Three lives. Hold your breath.', '5-eyes-closed', 2.0),
    ('RUNS ON ANY PHONE', 'Offline  ·  No ads  ·  HD on powerful phones', '6-any-phone', 0),
]


def font_path(w):
    p = os.path.join(REPO, 'blender', 'out', 'icons', 'v2', 'fonts', f'cinzel-{w}.ttf')
    if not os.path.exists(p):
        import feature_graphic
        p = feature_graphic.cinzel(w)
    return p


def smooth(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


def arr(im):
    return np.asarray(im).astype(np.float32) / 255


def img(a):
    return Image.fromarray((np.clip(a, 0, 1) * 255 + .5).astype(np.uint8))


def cover(im, w, h, fy=.5):
    """scale + centre-crop im to exactly w x h (fy: vertical crop anchor)"""
    s = max(w / im.width, h / im.height)
    nw, nh = math.ceil(im.width * s), math.ceil(im.height * s)
    im = im.resize((nw, nh), Image.LANCZOS)
    x0, y0 = (nw - w) // 2, int((nh - h) * fy)
    return im.crop((x0, y0, x0 + w, y0 + h))


def noise(seed, scales=((40, .5), (110, .3), (260, .2))):
    rng = np.random.default_rng(seed)
    out = np.zeros((H, W), np.float32)
    for s, a in scales:
        n = rng.random((max(2, H // s), max(2, W // s))).astype(np.float32)
        out += np.asarray(Image.fromarray((n * 255).astype(np.uint8)).resize((W, H), Image.BICUBIC)).astype(np.float32) / 255 * a
    return out


def background(shot, seed):
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    d = np.hypot((xx - W * .5) / W, (yy - H * .62) / H * 1.1)
    t = smooth(.0, .75, d)[..., None]
    bg = np.array([.62, .05, .07]) * (1 - t) + np.array([.03, .0, .005]) * t
    # the shot itself, huge + blurred + graded red, as a faint backdrop
    b = arr(cover(shot.convert('RGB'), W, H).filter(ImageFilter.GaussianBlur(28)))
    l = b.mean(-1, keepdims=True)
    b = l * np.array([1.0, .25, .22]) * 1.3
    bg = bg * .75 + b * .45
    # mist: low drifting fog, brighter toward the bottom
    m = smooth(.45, .9, noise(seed)) * smooth(.25, 1.0, yy / H)
    bg = bg + m[..., None] * np.array([.30, .16, .17]) * .55
    # vignette + grain
    r = np.hypot((xx - W / 2) / W, (yy - H / 2) / H)
    bg = bg * (1 - .7 * smooth(.32, .78, r))[..., None]
    bg = bg + np.random.default_rng(seed).normal(0, .018, (H, W, 1)).astype(np.float32)
    return bg


def phone(shot, scr_w):
    """RGBA phone (supersampled by SS) held landscape; returns (image, screen box) at SS scale"""
    sw, sh = int(scr_w * SS), int(scr_w / SCR_AR * SS)
    bz = int(16 * SS)                    # slim bezel
    fr = int(5 * SS)                     # metal frame
    bw, bh = sw + 2 * (bz + fr), sh + 2 * (bz + fr)
    pad = int(60 * SS)
    Wp, Hp = bw + 2 * pad, bh + 2 * pad
    out = Image.new('RGBA', (Wp, Hp), (0, 0, 0, 0))
    d = ImageDraw.Draw(out)
    x0, y0 = pad, pad
    R = int(58 * SS)
    # side buttons on the top long edge (volume rocker + power), drawn first so the frame overlaps them
    for (bx, blen) in ((.62, .16), (.84, .07)):
        d.rounded_rectangle((x0 + bw * bx, y0 - 5 * SS, x0 + bw * (bx + blen), y0 + 6 * SS), radius=3 * SS, fill=(58, 58, 64, 255))
    # metal frame: a vertical gradient (lit top edge), then the black glass body
    fm = Image.new('L', (Wp, Hp), 0)
    ImageDraw.Draw(fm).rounded_rectangle((x0, y0, x0 + bw, y0 + bh), radius=R, fill=255)
    g = np.linspace(0, 1, Hp)[:, None]
    metal = (np.array([150, 150, 160]) * (1 - g[..., None]) * .9 + np.array([40, 40, 46]) * g[..., None]) * np.ones((1, Wp, 1))
    mim = Image.fromarray(metal.astype(np.uint8)).convert('RGBA')
    mim.putalpha(fm)
    out.alpha_composite(mim)
    d = ImageDraw.Draw(out)
    d.rounded_rectangle((x0 + fr, y0 + fr, x0 + bw - fr, y0 + bh - fr), radius=R - fr, fill=(6, 6, 8, 255))
    # the screen (rounded corners, slightly smaller radius)
    sx, sy = x0 + fr + bz, y0 + fr + bz
    scr = cover(shot.convert('RGB'), sw, sh).convert('RGBA')
    sm = Image.new('L', (sw, sh), 0)
    ImageDraw.Draw(sm).rounded_rectangle((0, 0, sw - 1, sh - 1), radius=int(R * .62), fill=255)
    out.paste(scr, (sx, sy), sm)
    # punch-hole camera (left short edge when held landscape)
    cr = int(9 * SS)
    cx, cy = sx + int(26 * SS), sy + sh // 2
    d.ellipse((cx - cr, cy - cr, cx + cr, cy + cr), fill=(2, 2, 3, 255))
    d.ellipse((cx - cr * .45, cy - cr * .55, cx - cr * .05, cy - cr * .15), fill=(40, 46, 70, 255))
    # glass reflection: a soft diagonal sheen over the screen + a thin bright edge highlight on the glass
    yy, xx = np.mgrid[0:sh, 0:sw].astype(np.float32)
    u = (xx / sw) * .55 + (yy / sh) * .45
    sheen = (smooth(.18, .30, u) * smooth(.52, .36, u)) * .10 + smooth(.0, .9, 1 - yy / sh) * .03
    shl = Image.fromarray((np.clip(sheen, 0, 1) * 255).astype(np.uint8))
    white = Image.new('RGBA', (sw, sh), (255, 255, 255, 0))
    white.putalpha(Image.fromarray(np.minimum(np.asarray(shl), np.asarray(sm)).astype(np.uint8)))
    out.alpha_composite(white, (sx, sy))
    d.rounded_rectangle((x0 + fr * .5, y0 + fr * .5, x0 + bw - fr * .5, y0 + bh - fr * .5), radius=R, outline=(210, 210, 220, 120), width=max(1, SS))
    return out, (sx, sy, sw, sh), (x0, y0, bw, bh)


def text_block(caption, sub):
    """caption + subline as an RGBA layer (W x H), with red glow and a dark ink edge"""
    lay = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    f9 = font_path(900)
    s = 104
    while s > 40 and ImageFont.truetype(f9, s).getlength(caption) > W - 220:
        s -= 2
    f = ImageFont.truetype(f9, s)
    tw = f.getlength(caption)
    bb = f.getbbox(caption)
    y = 58
    d.text(((W - tw) / 2, y - bb[1]), caption, font=f, fill=(248, 242, 234, 255))
    fs = ImageFont.truetype(font_path(600), 54)
    sw_ = fs.getlength(sub)
    sb = fs.getbbox(sub)
    y2 = y + (bb[3] - bb[1]) + 26
    d.text(((W - sw_) / 2, y2 - sb[1]), sub, font=fs, fill=(255, 150, 130, 255))
    a = lay.split()[3]
    glow = Image.new('RGBA', (W, H), (255, 30, 20, 0))
    glow.putalpha(a.filter(ImageFilter.MaxFilter(7)).filter(ImageFilter.GaussianBlur(16)).point(lambda v: int(v * .8)))
    ink = Image.new('RGBA', (W, H), (8, 0, 0, 0))
    ink.putalpha(a.filter(ImageFilter.MaxFilter(5)))
    out = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    out.alpha_composite(glow)
    out.alpha_composite(ink)
    out.alpha_composite(lay)
    return out, y2 + (sb[3] - sb[1])


def screen(caption, sub, shot_path, tilt=0.0, seed=1):
    shot = Image.open(shot_path).convert('RGB')
    base = img(background(shot, seed)).convert('RGBA')
    txt, text_bottom = text_block(caption, sub)
    # phone: as large as fits under the text
    top = text_bottom + 44
    avail_h = H - top - 46
    scr_w = min(1460, (avail_h - 2 * 21) * SCR_AR)
    ph, sbox, body = phone(shot, scr_w)
    # red rim glow + soft shadow from the body silhouette
    a = ph.split()[3]
    rim = Image.new('RGBA', ph.size, (255, 40, 24, 0))
    rim.putalpha(a.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(22 * SS)).point(lambda v: int(v * .85)))
    shadow = Image.new('RGBA', ph.size, (0, 0, 0, 0))
    sh_a = a.filter(ImageFilter.GaussianBlur(26 * SS)).point(lambda v: int(v * .8))
    shadow.putalpha(sh_a)
    layer = Image.new('RGBA', ph.size, (0, 0, 0, 0))
    layer.alpha_composite(shadow, (0, int(26 * SS)))
    layer.alpha_composite(rim)
    layer.alpha_composite(ph)
    if tilt:
        layer = layer.rotate(tilt, resample=Image.BICUBIC, expand=True)
    layer = layer.resize((layer.width // SS, layer.height // SS), Image.LANCZOS)
    cy = top + avail_h / 2
    base.alpha_composite(layer, (int(W / 2 - layer.width / 2), int(cy - layer.height / 2)))
    base.alpha_composite(txt)
    out = base.convert('RGB').filter(ImageFilter.UnsharpMask(1.2, 30, 2))
    return out


def load_map(path):
    if path is None:
        store = os.path.join(SCRATCH, 'gp', 'storeshots')
        m = {}
        for cap, sub, key, tilt in DEFAULTS:
            p = os.path.join(store, key + '.png')
            m[cap] = {'shot': p, 'sub': sub, 'tilt': tilt}
        return m
    with open(path) as f:
        return json.load(f)


def main():
    mp = load_map(sys.argv[1] if len(sys.argv) > 1 and sys.argv[1] != '-' else None)
    out_dir = sys.argv[2] if len(sys.argv) > 2 else os.path.join(REPO, 'android', 'store', 'screens')
    os.makedirs(out_dir, exist_ok=True)
    dflt = {c: (s, t) for c, s, _, t in DEFAULTS}
    outs = []
    for i, (cap, v) in enumerate(mp.items(), 1):
        if isinstance(v, str):
            v = {'shot': v}
        sub = v.get('sub', dflt.get(cap, ('', 0))[0])
        tilt = v.get('tilt', dflt.get(cap, ('', 0))[1])
        im = screen(cap, sub, v['shot'], tilt, seed=i)
        p = os.path.join(out_dir, f'screen_{i}.png')
        im.save(p)
        outs.append(im)
        print('screen', i, cap, '<-', v['shot'], im.size, os.path.getsize(p) // 1024, 'KB', flush=True)
    # preview: 3 x 2 grid at 1/3 size + one row at store-thumbnail size (~ 300 px wide)
    tw, th = 640, 360
    pv = Image.new('RGB', (3 * tw + 4 * 20, 2 * th + 3 * 20 + 60 + 169 + 40), (18, 18, 22))
    d = ImageDraw.Draw(pv)
    f = ImageFont.truetype(font_path(600), 22)
    for i, im in enumerate(outs):
        r_, c_ = divmod(i, 3)
        pv.paste(im.resize((tw, th), Image.LANCZOS), (20 + c_ * (tw + 20), 20 + r_ * (th + 20)))
    y = 20 + 2 * (th + 20) + 10
    d.text((20, y), 'at store-thumbnail size (300 px wide):', font=f, fill=(220, 220, 228))
    for i, im in enumerate(outs):
        pv.paste(im.resize((300, 169), Image.LANCZOS), (20 + i * 316, y + 40))
    pv.save(os.path.join(out_dir, 'preview.png'))
    print('preview', pv.size)


# ---------------------------------------------------------------- portrait (vertical) store screenshots, 1080 x 1920
def text_lines(lines, sub, width, y, cap_max=112, sub_size=50):
    """centred multi-line caption + subline as an RGBA layer (width x H); returns (layer, bottom y)"""
    lay = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    f9 = font_path(900)
    s = cap_max
    while s > 40 and max(ImageFont.truetype(f9, s).getlength(l) for l in lines) > width - 120:
        s -= 2
    f = ImageFont.truetype(f9, s)
    for l in lines:
        bb = f.getbbox(l)
        d.text(((W - f.getlength(l)) / 2, y - bb[1]), l, font=f, fill=(248, 242, 234, 255))
        y += (bb[3] - bb[1]) + int(s * .32)
    y += 10
    if sub:
        fs_ = sub_size
        while fs_ > 24 and ImageFont.truetype(font_path(600), fs_).getlength(sub) > width - 100:
            fs_ -= 2
        fs = ImageFont.truetype(font_path(600), fs_)
        sb = fs.getbbox(sub)
        d.text(((W - fs.getlength(sub)) / 2, y - sb[1]), sub, font=fs, fill=(255, 150, 130, 255))
        y += sb[3] - sb[1]
    a = lay.split()[3]
    glow = Image.new('RGBA', (W, H), (255, 30, 20, 0))
    glow.putalpha(a.filter(ImageFilter.MaxFilter(7)).filter(ImageFilter.GaussianBlur(16)).point(lambda v: int(v * .8)))
    ink = Image.new('RGBA', (W, H), (8, 0, 0, 0))
    ink.putalpha(a.filter(ImageFilter.MaxFilter(5)))
    out = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    for l_ in (glow, ink, lay):
        out.alpha_composite(l_)
    return out, y


def split_caption(cap):
    w = cap.split()
    best = min(range(1, len(w)), key=lambda k: abs(len(' '.join(w[:k])) - len(' '.join(w[k:])))) if len(w) > 1 else 1
    return [' '.join(w[:best]), ' '.join(w[best:])] if len(w) > 1 else [cap]


def phone_layer(shot, scr_w, tilt):
    ph, _, _ = phone(shot, scr_w)
    a = ph.split()[3]
    rim = Image.new('RGBA', ph.size, (255, 40, 24, 0))
    rim.putalpha(a.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(22 * SS)).point(lambda v: int(v * .85)))
    shadow = Image.new('RGBA', ph.size, (0, 0, 0, 0))
    shadow.putalpha(a.filter(ImageFilter.GaussianBlur(26 * SS)).point(lambda v: int(v * .8)))
    layer = Image.new('RGBA', ph.size, (0, 0, 0, 0))
    layer.alpha_composite(shadow, (0, int(26 * SS)))
    layer.alpha_composite(rim)
    layer.alpha_composite(ph)
    if tilt:
        layer = layer.rotate(tilt, resample=Image.BICUBIC, expand=True)
    return layer.resize((layer.width // SS, layer.height // SS), Image.LANCZOS)


def screen_portrait(caption, sub, shot_path, tilt=0.0, seed=1):
    """1080 x 1920: two-line caption on top, a big landscape phone, a close-up of the moment, and the game's logo"""
    global W, H
    W0, H0 = W, H
    W, H = 1080, 1920
    try:
        shot = Image.open(shot_path).convert('RGB')
        base = img(background(shot, seed)).convert('RGBA')
        txt, tb = text_lines(split_caption(caption), sub, W, 96)
        # close-up of the moment, cut out of the same shot: a torn-photo style panel behind the phone
        cw, ch = 900, 640
        crop = shot.crop((int(shot.width * .27), int(shot.height * .22), int(shot.width * .73), int(shot.height * .745)))  # subject, no HUD/subtitles
        crop = cover(crop, cw, ch).convert('RGB')
        c = arr(crop)
        c = c * .82 + c.mean(-1, keepdims=True) * np.array([.25, .05, .05]) * .5
        yy, xx = np.mgrid[0:ch, 0:cw].astype(np.float32)
        fade = smooth(.0, .16, yy / ch) * smooth(1.0, .7, yy / ch) * smooth(.0, .08, xx / cw) * smooth(1.0, .92, xx / cw)
        pan = img(c).convert('RGBA')
        pan.putalpha(Image.fromarray((fade * 235).astype(np.uint8)))
        py = 1060
        base.alpha_composite(pan, ((W - cw) // 2, py))
        # the phone, overlapping the top of the close-up
        layer = phone_layer(shot, 960, tilt)
        cy = tb + 70 + layer.height / 2 - 40
        base.alpha_composite(layer, (int(W / 2 - layer.width / 2), int(cy - layer.height / 2)))
        base.alpha_composite(txt)
        # logo at the bottom: icon + title
        icon = Image.open(os.path.join(REPO, 'android', 'store', 'play_icon_512.png')).convert('RGBA').resize((132, 132), Image.LANCZOS)
        m = Image.new('L', icon.size, 0)
        ImageDraw.Draw(m).rounded_rectangle((0, 0, 131, 131), radius=30, fill=255)
        icon.putalpha(m)
        ft = ImageFont.truetype(font_path(900), 50)
        fs = ImageFont.truetype(font_path(600), 30)
        t1, t2 = 'THE ROOM', 'I NEVER SHOULD HAVE ENTERED'
        tw = max(ft.getlength(t1), fs.getlength(t2))
        total = 132 + 28 + tw
        x = (W - total) / 2
        y = H - 132 - 86
        base.alpha_composite(icon, (int(x), int(y)))
        lg, _ = Image.new('RGBA', (W, H), (0, 0, 0, 0)), None
        d = ImageDraw.Draw(lg)
        d.text((x + 160, y + 14), t1, font=ft, fill=(248, 242, 234, 255))
        d.text((x + 160, y + 82), t2, font=fs, fill=(255, 150, 130, 255))
        gl = Image.new('RGBA', (W, H), (255, 30, 20, 0))
        gl.putalpha(lg.split()[3].filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(12)).point(lambda v: int(v * .7)))
        base.alpha_composite(gl)
        base.alpha_composite(lg)
        return base.convert('RGB').filter(ImageFilter.UnsharpMask(1.2, 30, 2))
    finally:
        W, H = W0, H0


def main_portrait():
    mp = load_map(None)
    out_dir = os.path.join(REPO, 'android', 'store', 'screens_vertical')
    os.makedirs(out_dir, exist_ok=True)
    outs = []
    for i, (cap, v) in enumerate(mp.items(), 1):
        im = screen_portrait(cap, v['sub'], v['shot'], v['tilt'] * .8, seed=i)
        p = os.path.join(out_dir, f'screen_v{i}.png')
        im.save(p)
        outs.append(im)
        print('vertical', i, cap, im.size, os.path.getsize(p) // 1024, 'KB', flush=True)
    tw, th = 360, 640
    pv = Image.new('RGB', (6 * tw + 7 * 16, th + 32), (18, 18, 22))
    for i, im in enumerate(outs):
        pv.paste(im.resize((tw, th), Image.LANCZOS), (16 + i * (tw + 16), 16))
    pv.save(os.path.join(out_dir, 'preview_vertical.png'))


if __name__ == '__main__':
    main_portrait() if '--vertical' in sys.argv else main()
