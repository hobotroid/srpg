"""ground: the world pass's extra ground textures, registered beside ow's (wheat, crops, plowed, cobble, flags,
cracked, mud, tundra, wetsand) plus dunes, which are drawn in world space rather than tiled."""
import sys

sys.path.insert(0, ".")
import numpy as np

import ow
import terra
from ow import T, h, marks, mix, scatter, stipple, terrain, TUFT, WAVE


def f_rows(t, img, v):
    """Field rows running east-west: a furrow line and a lit ridge, every 6 px; stalks and gaps vary."""
    for y in range(1 + v % 3, T, 6):
        img[y] = t.detail
        img[y - 1] = t.light
        for x in range(0, T, 2):
            if h(500 + v, x, y) < 0.18:
                img[y - 1, x] = t.base
            if h(501 + v, x, y) < 0.10:
                img[max(y - 3, 0), x] = t.line
    img[stipple(502 + v, 0.006)] = t.light


def f_crops(t, img, v):
    """Rows of round plants running north-south."""
    img[stipple(510 + v, 0.012)] = t.detail
    for x in range(3 + v % 2, T, 8):
        img[:, x] = t.detail
        for y in range(2 + (x // 8) % 3, T, 6):
            cx = x + int((h(511 + v, x, y) - 0.5) * 2)
            for dx, dy, c in ((0, 0, t.kw["leaf"]), (1, 0, t.kw["leaf"]), (0, -1, t.kw["leaf_hi"]),
                              (1, -1, t.kw["leaf"]), (-1, 0, t.kw["leaf"]), (0, 1, t.line)):
                if 0 <= cx + dx < T and 0 <= y + dy < T:
                    img[y + dy, cx + dx] = c


def f_plowed(t, img, v):
    for y in range(2 + v % 2, T, 4):
        img[y] = t.detail
        img[(y + 1) % T] = t.light
        for x in range(T):
            if h(520 + v, x, y) < 0.08:
                img[y, x] = t.line
    img[stipple(521 + v, 0.01)] = t.line


def f_cobble(t, img, v):
    """Rounded cobbles in loose courses."""
    img[:] = t.base
    for r, y0 in enumerate(range(0, T, 8)):
        x = -int(h(530 + v, r) * 8)
        while x < T:
            w = 7 + int(h(531 + v, r, x) * 5)
            x0, x1 = max(x, 0), min(x + w, T)
            c = mix(t.base, t.light if h(532 + v, r, x) < 0.4 else t.detail, 0.6)
            img[y0 + 1:y0 + 7, x0:x1] = c
            img[y0 + 1, x0:x1] = mix(c, (255, 255, 255), 0.35)
            if x1 - 1 >= 0:
                img[y0 + 1:y0 + 8, x1 - 1] = t.line
            x += w
        img[min(y0 + 7, T - 1), :] = t.line


def f_flags(t, img, v):
    """Big flagstones, 16 x 12 to 24 x 16, joints in a lighter mortar."""
    img[:] = t.base
    y = 0
    r = 0
    while y < T:
        hh = 12 + int(h(540 + v, r) * 5)
        x = -int(h(541 + v, r) * 16)
        while x < T:
            w = 16 + int(h(542 + v, r, x) * 9)
            c = mix(t.base, t.detail if h(543 + v, r, x) < 0.5 else t.light, 0.5)
            img[y:min(y + hh, T), max(x, 0):min(x + w, T)] = c
            if 0 <= x < T:
                img[y:min(y + hh, T), x] = t.line
            x += w
        img[min(y, T - 1), :] = t.line
        img[min(y + 1, T - 1), :] = mix(t.base, (255, 255, 255), 0.4)
        y += hh
        r += 1


def f_cracked(t, img, v):
    img[stipple(550 + v, 0.014)] = t.detail
    rng = np.random.default_rng(551 + v)
    for _ in range(4):
        x, y = rng.integers(0, T, 2)
        ang = rng.uniform(0, 6.28)
        for _ in range(rng.integers(8, 20)):
            img[int(y) % T, int(x) % T] = t.line
            ang += rng.uniform(-0.7, 0.7)
            x, y = x + np.cos(ang), y + np.sin(ang)
    img[marks(552 + v * 7, 2, WAVE, 4, 12)] = t.light


def f_mud(t, img, v):
    img[stipple(560 + v, 0.02)] = t.detail
    for x, y in scatter(561 + v * 5, 2, 8, 16):
        yy, xx = np.mgrid[0:T, 0:T]
        m = ((xx - x) / 6.0) ** 2 + ((yy - y) / 3.0) ** 2 <= 1
        img[m] = t.kw["pool"]
        img[m & (((xx - x) / 6.0) ** 2 + ((yy - y + 1) / 3.0) ** 2 > 1)] = t.line
        img[y - 1, x - 2:x] = t.kw["shine"]


def f_tundra(t, img, v):
    img[stipple(570 + v, 0.02)] = t.detail
    for x, y in scatter(571 + v * 3, 4, 4, 10):
        img[y, x - 1:x + 2] = t.kw["grass"]
        img[y - 1, x] = t.kw["grass"]
    img[marks(572 + v * 3, 3, TUFT, 3, 10)] = t.kw["grass"]


def f_wetsand(t, img, v):
    img[stipple(580 + v, 0.02)] = t.detail
    img[marks(581 + v * 9, 3, WAVE, 5, 12)] = t.light


terrain("wheat", (238, 224, 166), (222, 204, 144), (198, 178, 122), f_rows, "line", amp=0.08)
terrain("crops", (204, 210, 164), (190, 196, 150), (150, 166, 120), f_crops, "line", amp=0.08,
        leaf=(160, 196, 140), leaf_hi=(196, 224, 170))
terrain("plowed", (216, 194, 164), (198, 174, 144), (176, 152, 124), f_plowed, "line", amp=0.08)
terrain("cobble", (222, 216, 214), (206, 200, 200), (176, 168, 172), f_cobble, "line", amp=0.12)
terrain("flags", (232, 226, 218), (218, 210, 202), (190, 180, 176), f_flags, "line", amp=0.1)
terrain("cracked", (228, 210, 186), (214, 194, 168), (190, 168, 144), f_cracked, "soft", amp=0.3)
terrain("mud", (192, 186, 160), (178, 172, 148), (150, 146, 124), f_mud, "soft", amp=0.3,
        pool=(176, 186, 176), shine=(214, 224, 220))
terrain("tundra", (226, 232, 226), (210, 220, 214), (186, 198, 190), f_tundra, "soft", amp=0.3,
        grass=(182, 200, 170))
terrain("wetsand", (230, 220, 196), (216, 204, 178), (200, 186, 160), f_wetsand, "soft", amp=0.2)
terrain("dunes", (243, 230, 200), (228, 212, 180), (212, 194, 160), f_wetsand, "soft", amp=0.3)


def dunes(x0, y0, w, h_):
    """Dune fields in world px: crests wander roughly north-south; the windward (west) slopes catch the light,
    the lee slopes fall into shade; a light line marks each crest."""
    t = ow.TERRAINS["dunes"]
    X = np.arange(x0, x0 + w, dtype=np.float32)[None, :]
    Y = np.arange(y0, y0 + h_, dtype=np.float32)[:, None]
    # a constant spacing, the wander all in the warp (dividing world x by a varying spacing drew rings)
    warp = (90 * (terra.vnoise(x0, y0, w, h_, 330, 71) - 0.5) + 30 * (terra.vnoise(x0, y0, w, h_, 110, 72) - 0.5)
            + 170 * (terra.vnoise(x0, y0, w, h_, 900, 73) - 0.5))
    s = (X + 0.35 * Y + warp) / 84.0
    f = s - np.floor(s)
    col = np.empty((h_, w, 3), np.uint8)
    col[:] = t.base
    lit = f < 0.55
    col[lit] = mix(t.base, (255, 255, 255), 0.25)
    col[(f >= 0.55) & (f < 0.78)] = t.base
    col[f >= 0.78] = t.detail
    col[(f >= 0.775) & (f < 0.79)] = mix(t.base, (255, 255, 255), 0.55)
    sp = terra.hash2(np.arange(x0, x0 + w)[None, :], np.arange(y0, y0 + h_)[:, None], 74) < 0.012
    col[sp] = t.line
    return col


terra.PROC["dunes"] = dunes
