"""Tileable textures for interior_foyer. Registered into textures.LIBRARY on import
(kept in this file so concurrent edits of textures.py by other scenes cannot drop them)."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import numpy as np
import textures as TX
from textures import fbm, blur, colorize


def foyer_lime(n=512, seed=31):
    """Foyer wall, ONE tile = 3 m tall (use meters=3 so v = y/3 from the floor):
    faded teal oil-paint dado below ~1.05 m, warm lime plaster above, rising damp
    tide marks, salt bloom, rain streaks from the ceiling and soot near the top."""
    y = (1 - (np.arange(n)[:, None] + .5) / n) * 3.0 * np.ones((1, n))
    big = fbm(n, seed, 3.4)
    mid = fbm(n, seed + 1, 2.2)
    fine = fbm(n, seed + 2, .9)
    t = .5 * big + .3 * mid + .2 * fine
    lime = colorize(t, (0, (150, 128, 98)), (.45, (196, 174, 138)), (1, (222, 204, 170)))
    paint = colorize(t, (0, (52, 72, 66)), (.5, (74, 98, 90)), (1, (98, 122, 110)))
    flake = blur((fbm(n, seed + 3, 2.4) > .70).astype(np.float32), 1)
    paint = paint * (1 - flake[..., None]) + lime * .8 * flake[..., None]
    dado = (y < 1.05).astype(np.float32)
    img = lime * (1 - dado[..., None]) + paint * dado[..., None]
    tl = fbm(n, seed + 5, 3.8)
    tide = 1.15 + .75 * tl[n // 3:n // 3 + 1, :] ** 1.2 + (tl - .5) * .25
    below = np.clip((tide - y) / .45, 0, 1) * (.55 + .45 * big)
    damp = np.array([.30, .30, .22])
    img = img * (1 - .5 * below[..., None]) + damp * .4 * below[..., None] * (.6 + .4 * mid[..., None])
    salt = np.exp(-((y - tide) / .04) ** 2) * (.4 + .6 * fine)
    img = img + np.array([.16, .15, .12]) * salt[..., None] * .5
    brown = np.exp(-((y - tide + .07) / .07) ** 2) * (.5 + .5 * mid)
    img = img * (1 - .22 * brown[..., None])
    mould = np.clip((fbm(n, seed + 10, 2.6) - .55) * 3, 0, 1) * np.clip((tide + .2 - y) / .6, 0, 1)
    img = img * (1 - .35 * mould[..., None])
    st = fbm(n, seed + 7, 2.0, aniso=(1, 24))
    streak = np.clip((st - .62) * 4, 0, 1) * np.clip((y - 1.2) / 1.6, 0, 1)
    img = img * (1 - .30 * streak[..., None])
    soot = np.clip((y - 2.35) / .6, 0, 1) ** 1.5 * (.6 + .4 * big)
    img = img * (1 - .45 * soot[..., None])
    cracks = (np.abs(fbm(n, seed + 8, 3.0) - .5) < .004) & (y > 1.1)
    img[cracks] *= .65
    return np.clip(img * (.93 + .12 * fine[..., None]), 0, 1)


def foyer_rug(n=512, seed=37):
    """Worn runner rug. meters=1.2 on a rug centred at x=0, ~1.14 m wide:
    u = 0 (tile edge) is the centre line; the border sits at |u| ~ .34-.44."""
    yy, xx = np.mgrid[0:n, 0:n] / n
    du = np.minimum(xx, 1 - xx)
    v = yy
    red = np.array([112, 36, 30]) / 255
    navy = np.array([32, 38, 52]) / 255
    ivory = np.array([186, 166, 128]) / 255
    ochre = np.array([170, 118, 52]) / 255
    img = np.empty((n, n, 3), np.float32)
    img[:] = red
    lv = (v * 2) % 1 - .5
    dd = np.abs(du) / .30 + np.abs(lv) / .45
    img[(dd < 1.0) & (dd > .82)] = ivory
    img[(dd < .82) & (dd > .62)] = navy
    img[dd < .30] = ochre
    img[(dd < .18)] = navy
    small = (np.abs(((du * 8) % 1) - .5) + np.abs(((v * 16) % 1) - .5)) < .18
    img[small & (dd > 1.05) & (du < .33)] = ochre * .8
    b1 = (du > .335) & (du < .35)
    b2 = (du > .35) & (du < .425)
    b3 = (du > .425) & (du < .44)
    img[b1 | b3] = ivory
    img[b2] = navy
    zig = np.abs(((v * 24) % 1) - .5) * .06 + .365
    img[b2 & (np.abs(du - zig) < .010)] = ochre
    img[du >= .44] = red * .75
    wear = fbm(n, seed, 2.2) * .6 + fbm(n, seed + 1, .8) * .4
    path = np.clip(1 - du / .32, 0, 1) ** .8
    worn = np.clip((wear * .9 + path * .55 - .75) * 3, 0, 1)
    warp = np.array([132, 112, 84]) / 255
    img = img * (1 - worn[..., None] * .7) + warp * worn[..., None] * .7
    pile = fbm(n, seed + 2, .3)
    img = img * (.80 + .3 * pile[..., None])
    dirt = fbm(n, seed + 3, 3.0)
    img = img * (.72 + .35 * dirt[..., None])
    return np.clip(img * .92, 0, 1)


TX.LIBRARY.setdefault('foyer_lime', lambda: foyer_lime(512))
TX.LIBRARY.setdefault('foyer_rug', lambda: foyer_rug(512))
