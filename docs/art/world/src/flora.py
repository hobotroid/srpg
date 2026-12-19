"""Plant and biome-prop kit: families with variants and sizes, at the game's scale (a tile is 48 px, Carl is one tile
tall). Every function returns a sprite.Sprite drawn pre-tone with the light from the upper left and no ground
shadow; upright things cast a "shear" shadow, things lying on the ground are "flat".

Every function is cached (functools.lru_cache): the world places thousands of plants, so the same (v, size...)
returns the same Sprite object - treat it as read-only. v is any int: it picks proportions, shades and details.

    python -I flora.py        writes the contact sheets to ../out/kit/flora_*.png
"""
import sys

sys.path.insert(0, ".")
import functools
import math
import os

import numpy as np

import ow
import mtn
import sprite
import landmarks as L
from landmarks import Cv, edge, wob, shift, cyl_shade, cyl_hi
from ow import h, mix
from sprite import T

cache = functools.lru_cache(maxsize=None)
OUT = L.OUT

# ---------------------------------------------------------------- palettes (pre-tone)
LEAF = dict(fill=mtn.ROUND["fill"], shade=mtn.ROUND["shade"], hi=mtn.ROUND["hi"], line=mtn.ROUND["line"])
LEAF2 = dict(fill=(184, 212, 162), shade=(164, 196, 148), hi=(206, 228, 184), line=(126, 160, 120))
LEAF3 = dict(fill=(162, 200, 164), shade=(142, 184, 150), hi=(188, 218, 184), line=(108, 148, 122))
AUTUMN = [dict(fill=(242, 198, 150), shade=(228, 174, 132), hi=(250, 220, 182), line=(184, 128, 100)),
          dict(fill=(238, 172, 150), shade=(222, 148, 132), hi=(248, 200, 180), line=(176, 108, 100)),
          dict(fill=(240, 220, 150), shade=(226, 200, 128), hi=(250, 236, 184), line=(180, 150, 96))]
BARK = dict(fill=mtn.ROUND["trunk"], shade=mtn.ROUND["trunk_dark"], hi=(222, 202, 182), line=mtn.WOOD["line"])
PINEP = dict(fill=mtn.PINEW["fill"], shade=mtn.PINEW["shade"], hi=mtn.PINEW["hi"], line=mtn.PINEW["line"],
             snow=mtn.PINEW["snow"], snow_line=mtn.PINEW["snow_line"])
PBARK = dict(fill=mtn.PINEW["trunk"], shade=mtn.PINEW["trunk_dark"], hi=(214, 194, 178), line=mtn.WOOD["line"])
CACTUS = dict(fill=(178, 210, 170), shade=(156, 194, 152), hi=(204, 228, 194), line=(122, 160, 126))
SAGE = dict(fill=(196, 206, 176), shade=(178, 190, 160), hi=(216, 224, 198), line=(140, 150, 124))
DRY = dict(fill=(224, 200, 162), shade=(204, 178, 142), hi=(238, 220, 188), line=(170, 140, 110))
BONE = dict(fill=(244, 238, 226), shade=(224, 216, 202), hi=(252, 250, 244), line=(170, 158, 146))
MOSS = dict(fill=(200, 210, 190), shade=(180, 192, 172), hi=(220, 228, 210), line=(150, 162, 144))
SWAMPL = dict(fill=(156, 188, 150), shade=(138, 172, 136), hi=(180, 206, 168), line=(104, 138, 110))
REED = dict(fill=(190, 206, 150), shade=(168, 188, 132), hi=(212, 224, 176), line=(130, 150, 104))
CATTAIL = (170, 132, 112)
PAD = dict(fill=(168, 204, 160), shade=(148, 188, 146), hi=(194, 222, 182), line=(112, 150, 118))
ICE = dict(fill=(214, 236, 246), shade=(186, 214, 234), hi=(244, 251, 254), line=(132, 168, 200))
SNOW = dict(fill=(246, 248, 252), shade=(222, 230, 242), hi=(255, 255, 255), line=(170, 182, 208))
FROST = dict(fill=(214, 222, 238), shade=(190, 200, 222), hi=(238, 242, 250), line=(140, 150, 182))
CHAR = dict(fill=(132, 122, 134), shade=(112, 104, 118), hi=(160, 150, 160), line=(88, 80, 96))
EMBER = (250, 172, 130)
GLOW = dict(fill=(248, 176, 136), hi=(252, 222, 176))
SULFUR = dict(fill=(240, 228, 150), shade=(224, 208, 128), hi=(250, 242, 190), line=(186, 168, 96))
DRIFT = dict(fill=(222, 214, 206), shade=(200, 192, 186), hi=(238, 234, 228), line=(156, 146, 144))
SHIPW = dict(fill=(200, 172, 146), shade=(176, 148, 126), hi=(220, 196, 172), line=(136, 110, 96))
STRAW = dict(fill=(240, 220, 160), shade=(222, 198, 138), hi=(250, 236, 190), line=(180, 152, 96))
PUMPKIN = dict(fill=(246, 186, 128), shade=(232, 162, 110), hi=(252, 214, 166), line=(186, 120, 84))
SUN = dict(fill=(248, 222, 120), shade=(236, 200, 96), hi=(252, 238, 170), line=(190, 150, 70))
FRUITS = [(236, 132, 128), (246, 178, 110), (236, 222, 128)]
SHADEOF = lambda c_, k=0.18: mix(c_, (90, 90, 120), k)

RUBBLE = {
    "rock": dict(fill=mtn.CRAG["fill"], shade=mtn.CRAG["shade"], hi=mtn.CRAG["hi"], line=mtn.CRAG["line"]),
    "earth": dict(fill=(222, 204, 184), shade=(204, 184, 164), hi=(234, 220, 202), line=(160, 138, 120)),
    "mesa": dict(fill=ow.MESA["light"], shade=ow.MESA["shade"], hi=(246, 226, 206), line=ow.MESA["line"]),
    "snow": dict(fill=mtn.CRAG_SNOW["fill"], shade=mtn.CRAG_SNOW["shade"], hi=mtn.CRAG_SNOW["hi"],
                 line=mtn.CRAG_SNOW["line"]),
    "volc": dict(fill=ow.VOLC["light"], shade=ow.VOLC["shade"], hi=(212, 200, 208), line=ow.VOLC["line"]),
}


def out(c, name, foot=(1, 1), height=0, shadow="shear"):
    return c.sprite(name, foot=foot, height=height, shadow=shadow)


# ---------------------------------------------------------------- shared shapes
def crown(c, cx, cy, r, seed, pal, lobes=4, squash=0.92, arcs=2, hi=True):
    """A round leafy crown: a ball with bumps, shaded lower right, a highlight upper left, a couple of leaf arcs."""
    D = c.ell(cx, cy, r, r * squash)
    for k in range(lobes):
        a = math.radians(-170 + 160 * (k + 0.5) / lobes + (h(seed, k) - 0.5) * 30)
        rr = r * (0.42 + 0.14 * h(seed, k, 1))
        D |= c.ell(cx + math.cos(a) * r * 0.66, cy + math.sin(a) * r * 0.62 * squash, rr, rr * 0.95)
    c.put(D, pal["fill"])
    c.put(D & ((c.X - cx) * 0.62 + (c.Y - cy) * 0.78 > r * 0.22), pal["shade"])
    if hi:
        c.put(D & c.ell(cx - r * 0.36, cy - r * 0.46, r * 0.32, r * 0.24), pal["hi"])
    for k in range(arcs):
        ax = cx + (h(seed, 50, k) - 0.5) * r
        ay = cy + (h(seed, 51, k) - 0.2) * r * 0.6
        ar = r * (0.22 + 0.08 * h(seed, 52, k))
        arc = D & (np.abs(np.hypot(c.X - ax, c.Y - ay) - ar) < 0.6) & (c.Y > ay + ar * 0.2) & ~edge(D)
        c.put(arc, pal["line"] if k == 0 else pal["shade"])
    c.put(edge(D), pal["line"])
    return D


def trunk(c, cx, y0, y1, w, pal=BARK, flare=0.0):
    t = np.clip((c.Y - y0) / max(y1 - y0, 1), 0, 1)
    m = (np.abs(c.X - cx) <= w / 2 + flare * t ** 3) & (c.Y >= y0) & (c.Y <= y1)
    c.part(m, pal, c.X > cx + w * 0.15, None)
    return m


def rock(c, cx, by, rx, ry, pal, seed, snow=None, cracks=1):
    """A rounded, slightly lumpy rock sitting on the row by."""
    m = c.ell(cx, by - ry, rx, ry)
    m |= c.ell(cx - rx * 0.35 + (h(seed, 1) - 0.5) * 4, by - ry * 1.25, rx * 0.6, ry * 0.7)
    m &= c.Y <= by
    c.part(m, pal, (c.X - cx) / rx + (c.Y - (by - ry)) / ry > 0.45,
           c.ell(cx - rx * 0.38, by - ry * 1.45, rx * 0.36, ry * 0.3))
    for k in range(cracks):
        x0 = cx + (h(seed, 2, k) - 0.3) * rx * 0.6
        y0 = by - ry * (1.2 + 0.4 * h(seed, 3, k))
        cr = c.polyline([(x0, y0), (x0 + 2, y0 + 3), (x0 + 1, y0 + 6)], 1.0) & m & ~edge(m)
        c.put(cr, pal["line"])
    if snow:
        cap = m & ~shift(m, 0, max(int(ry * 0.55), 3)) & (c.Y < by - ry * 0.6)
        c.put(cap, snow["fill"])
        c.put(cap & (c.X > cx + rx * 0.3), snow["shade"])
        c.put(edge(m) & cap, snow["line"])
    return m


# ---------------------------------------------------------------- temperate
@cache
def broadleaf(v=0, size=1, autumn=False):
    """A broadleaf tree: size 0 (~1.4 tiles tall), 1 (~2.4), 2 (~3.4). autumn: orange, red or gold crowns."""
    r, th, tw = [(19, 18, 5), (31, 30, 8), (43, 44, 11)][size]
    r += int((h(3000, v, size) - 0.5) * r * 0.2)
    pal = AUTUMN[v % 3] if autumn else (LEAF, LEAF2, LEAF3)[v % 3]
    W, Hh = 2 * r + 24, int(r * 1.9 + th + 16)
    c = Cv(W, Hh, W // 2, Hh - 4)
    cx = c.sx(0) + (h(3001, v) - 0.5) * 4
    cy = c.ay - th - r * 0.82
    trunk(c, cx, cy + r * 0.4, c.ay, tw, flare=tw * 0.4)
    if size >= 1:
        for s in (-1, 1):
            c.put(c.seg(cx, cy + r * 0.55, cx + s * r * 0.45, cy + r * 0.2, 3 if size == 1 else 4), BARK["shade"])
    crown(c, cx, cy, r, 3010 + v * 7 + size, pal, lobes=3 + size, arcs=1 + size)
    if autumn and size:
        for i in range(2 + size):
            x = cx + (h(3002, v, i) - 0.5) * r * 2.4
            c.put(c.rect(x, c.ay - 1 - h(3003, v, i) * 4, x + 2, c.ay), pal["shade"])
    return out(c, f"broadleaf{v}s{size}" + ("a" if autumn else ""), (1, 1), int(Hh - 8))


@cache
def bush(v=0, size=0):
    """A round bush: size 0 (~half a tile), 1 (~a tile); odd v has berries or blossom."""
    r = (11, 18)[size] + int(h(3100, v) * 3)
    c = Cv(2 * r + 12, int(2 * r + 10), r + 6, int(2 * r + 6))
    pal = (LEAF, LEAF2, LEAF3)[v % 3]
    cx, cy = c.sx(0), c.ay - r * 0.85
    D = crown(c, cx, cy, r, 3110 + v, pal, lobes=3, squash=0.85, arcs=1)
    if v % 2:
        col = [(236, 132, 140), (246, 210, 224), (180, 170, 226)][v // 2 % 3]
        for i in range(4 + size * 3):
            x = cx + (h(3101, v, i) - 0.5) * r * 1.5
            y = cy + (h(3102, v, i) - 0.6) * r * 1.2
            if D[int(y), int(x)] and not edge(D)[int(y), int(x)]:
                c.put(c.rect(x, y, x + 2, y + 2) & D, col)
    return out(c, f"bush{v}s{size}", (1, 1), int(2 * r))


@cache
def flowers(v=0):
    """A clump of wild flowers (pink, gold, white or lilac), tiny: flat."""
    cols = [((244, 196, 210), (230, 160, 180)), ((248, 226, 150), (230, 196, 110)), ((250, 250, 246), (220, 220, 214)),
            ((214, 196, 240), (184, 162, 222))][v % 4]
    c = Cv(40, 24, 20, 22)
    for i in range(7):
        x = c.sx((h(3200, v, i) - 0.5) * 28)
        y = c.ay - 3 - h(3201, v, i) * 10
        c.put(c.rect(x, y, x + 1, c.ay - 1 - h(3202, v, i) * 3), LEAF["shade"])
        f = c.rect(x - 1, y - 1, x + 2, y + 2) & ~c.rect(x - 1, y - 1, x, y) & ~c.rect(x + 1, y + 1, x + 2, y + 2)
        c.put(c.rect(x - 1, y, x + 2, y + 1) | c.rect(x, y - 1, x + 1, y + 2), cols[0])
        c.put(c.rect(x, y, x + 1, y + 1), (240, 210, 150) if v % 4 != 1 else (214, 160, 110))
    for i in range(4):
        x = c.sx((h(3203, v, i) - 0.5) * 30)
        c.put(c.rect(x, c.ay - 3, x + 1, c.ay) | c.rect(x + 2, c.ay - 4, x + 3, c.ay), LEAF["line"])
    return out(c, f"flowers{v}", (0, 0), 0, "flat")


@cache
def stump(v=0):
    """A tree stump with its rings, roots and a sprig."""
    c = Cv(48, 40, 24, 36)
    r = 10 + int(h(3300, v) * 4)
    cx, by = c.sx(0), c.ay - 3
    body = c.rect(cx - r, by - 12, cx + r, by) | (c.ell(cx, by, r, r * 0.45) & (c.Y >= by))
    for s in (-1, 1):
        body |= c.poly([(cx + s * (r - 3), by - 6), (cx + s * (r + 6), by + 3), (cx + s * (r - 2), by + 4)])
    c.part(body, BARK, cyl_shade(c, cx, r), cyl_hi(c, cx, r))
    top = c.ell(cx, by - 12, r, r * 0.45)
    c.part(top, dict(fill=(232, 212, 186), shade=(218, 194, 166), hi=(242, 228, 206), line=BARK["line"]))
    c.put(edge(c.ell(cx, by - 12, r * 0.55, r * 0.25)), (210, 186, 160))
    c.put(c.rect(cx, by - 13, cx + 1, by - 12), (200, 174, 150))
    if v % 2:
        c.put(c.seg(cx - r + 2, by - 10, cx - r - 3, by - 18, 1.0), LEAF["line"])
        c.put(c.ell(cx - r - 4, by - 19, 2.5, 2), LEAF["fill"])
    return out(c, f"stump{v}", (1, 1), 14)


@cache
def log(v=0):
    """A fallen log lying east-west: bark, a cut end with rings, a mossy patch, a branch stub."""
    ln = 54 + int(h(3400, v) * 22)
    r = 8 + int(h(3401, v) * 3)
    c = Cv(ln + 20, 2 * r + 14, 10 + ln // 2, 2 * r + 10)
    x0, x1 = c.sx(-ln / 2), c.sx(ln / 2)
    cy = c.ay - r - 1
    body = c.rect(x0, cy - r, x1, cy + r) | c.ell(x0, cy, r * 0.45, r)
    c.part(body, BARK, c.Y > cy + r * 0.35, (c.Y < cy - r * 0.35) & (c.Y > cy - r * 0.75))
    for x in range(int(x0) + 6, int(x1) - 3, 9):
        c.put(c.rect(x, cy - r * 0.2, x + 4, cy + 0.5 - r * 0.2 + 1) & body & ~edge(body), BARK["line"])
    end = c.ell(x1, cy, r * 0.45, r)
    c.part(end, dict(fill=(232, 212, 186), shade=(218, 194, 166), hi=(242, 228, 206), line=BARK["line"]))
    c.put(edge(c.ell(x1, cy, r * 0.2, r * 0.5)), (210, 186, 160))
    moss = c.ell(c.sx(-ln * 0.15), cy - r + 2, ln * 0.18, 3) & body
    c.put(moss, LEAF["fill"])
    c.put(moss & (c.Y > cy - r + 3), LEAF["shade"])
    stub = c.seg(c.sx(ln * 0.1), cy - r + 2, c.sx(ln * 0.1) + 6, cy - r - 6, 3.0)
    c.part(stub, BARK, None, None)
    return out(c, f"log{v}", (2, 1), 2 * r)


# ---------------------------------------------------------------- pines
@cache
def pine(v=0, size=1, snowy=False):
    """A pine: size 0 (~1 x 2 tiles), 1 (~2 x 3 tiles, like mtn.big_pine). snowy: snow on each tier. v varies the
    width, the number of tiers and how they sit, so a stand of pines doesn't look stamped."""
    Hh, hw = [(92, 22), (138, 34)][size]
    Hh += int((h(3500, v, size) - 0.5) * 14)
    hw = int(hw * (0.84 + 0.3 * h(3502, v, size)))
    c = Cv(2 * hw + 18, Hh + 8, hw + 9, Hh + 4)
    cx = c.sx(0) + (h(3501, v) - 0.5) * 3
    tip = c.ay - Hh + 2
    base = c.ay - Hh * (0.13 + 0.07 * h(3505, v, size))
    trunk(c, cx, base - 8, c.ay, 6 if size else 4, PBARK)
    n = 3 + size + (v % 2)
    tiers = []
    for i in range(n):
        a_ = i / (n + 0.6)
        b_ = (i + 1.6) / (n + 0.6)
        w = (0.45 + 0.55 * (i + 1) / n) * (0.9 + 0.2 * h(3504, v, size, i))
        dx = 0 if i == 0 else (h(3503, v, size, i) - 0.5) * 3
        tiers.append((tip + (base - tip) * a_, tip + (base - tip) * b_, hw * w, cx + dx))
    D = c.zeros()
    masks = []
    for (a_, b_, w, x) in tiers:
        f = (c.Y - a_) / (b_ - a_)
        m = (f >= 0) & (f <= 1) & (np.abs(c.X - x) <= w * f + 0.5)
        masks.append((m, f, x))
        D |= m
    c.put(D, PINEP["fill"])
    for m, f, x in masks:
        c.put(m & (c.X > x + 0.5), PINEP["shade"])
        c.put(m & (c.X <= x - 0.5) & (c.X > x - 4), PINEP["hi"])
    for m, f, x in masks:
        c.put(m & (f > 0.92), PINEP["line"])
        if snowy:
            cap = m & (f <= 0.42)
            c.put(cap, PINEP["snow"])
            c.put(cap & (c.X > x + 0.5) & (f > 0.2), mix(PINEP["snow"], PINEP["snow_line"], 0.45))
            drip = m & (f > 0.42) & (f < 0.52) & ((c.X.astype(int) % 5) < 2)
            c.put(drip, PINEP["snow"])
    c.put(edge(D), PINEP["snow_line"] if snowy else PINEP["line"])
    c.put(edge(D) & (c.Y > base - 20), PINEP["line"])
    return out(c, f"pine{v}s{size}" + ("w" if snowy else ""), (1, 1), Hh)


# ---------------------------------------------------------------- desert
@cache
def saguaro(v=0):
    """A saguaro: a ribbed column with one to three upturned arms, ~1.8-2.6 tiles tall."""
    Hh = 86 + int(h(3600, v) * 38)
    c = Cv(70, Hh + 10, 35, Hh + 6)
    cx = c.sx(0)
    r = 7
    M = c.rect(cx - r, c.ay - Hh + r, cx + r, c.ay) | c.ell(cx, c.ay - Hh + r, r, r)
    arms = [(-1, 0.42, 22), (1, 0.55, 18), (1, 0.30, 14)][: 1 + v % 3]
    for (s, f, ah) in arms:
        y = c.ay - Hh * f
        ax_ = cx + s * 16
        M |= c.seg(cx, y, ax_, y, 9.0) | c.seg(ax_, y, ax_, y - ah, 9.0) | c.ell(ax_, y - ah, 4.5, 4.5)
    c.part(M, CACTUS, None, None)
    sh = M & (c.X > cx + 2)
    for (s, f, ah) in arms:
        ax_ = cx + s * 16
        sh = (sh & ~((np.abs(c.X - ax_) < 6) & (c.Y < c.ay - Hh * f + 4))) | \
             (M & (c.X > ax_ + 1.5) & (np.abs(c.X - ax_) < 6) & (c.Y < c.ay - Hh * f + 4))
    c.put(sh & ~edge(M), CACTUS["shade"])
    c.put(M & (np.abs(c.X - (cx - 3)) < 0.6) & ~edge(M) & (c.Y > c.ay - Hh + 6), CACTUS["hi"])
    c.put(M & (np.abs(c.X - (cx + 4)) < 0.6) & ~edge(M) & (c.Y > c.ay - Hh + 6), CACTUS["line"])
    c.put(edge(M), CACTUS["line"])
    if v % 2:
        for dx in (-3, 0, 3):
            c.put(c.ell(cx + dx, c.ay - Hh + 1, 1.6, 1.6), (250, 244, 230))
    return out(c, f"saguaro{v}", (1, 1), Hh)


@cache
def barrel_cactus(v=0):
    """A squat ribbed barrel cactus with a crown of flowers."""
    r = 10 + int(h(3700, v) * 4)
    c = Cv(2 * r + 12, 2 * r + 20, r + 6, 2 * r + 16)
    cx, by = c.sx(0), c.ay - 2
    M = c.ell(cx, by - r * 0.95, r, r * 1.05) & (c.Y <= by)
    c.part(M, CACTUS, cyl_shade(c, cx, r, 0.3), None)
    for f in (-0.6, -0.2, 0.2, 0.6):
        c.put(M & (np.abs(c.X - cx - f * r * np.sqrt(np.clip(1 - ((c.Y - by + r) / r) ** 2, 0, 1))) < 0.6) & ~edge(M),
              CACTUS["line"] if f > 0 else CACTUS["hi"])
    col = [(246, 196, 120), (244, 168, 180), (248, 232, 140)][v % 3]
    for k in range(5):
        x = cx - 6 + k * 3
        c.put(c.ell(x, by - 2 * r - 1 + abs(k - 2) * 0.6, 1.8, 1.8), col)
    return out(c, f"barrel_cactus{v}", (1, 1), 2 * r + 4)


@cache
def shrub(v=0):
    """A dry desert shrub: a scraggly grey-green tuft on twigs."""
    c = Cv(48, 40, 24, 37)
    cx, by = c.sx(0), c.ay - 1
    for k in range(5):
        a = math.radians(-150 + k * 30 + (h(3800, v, k) - 0.5) * 20)
        c.put(c.seg(cx, by, cx + math.cos(a) * 14, by + math.sin(a) * 14, 1.0), DRY["line"])
    D = c.zeros()
    for k in range(7):
        x = cx + (h(3801, v, k) - 0.5) * 30
        y = by - 10 - h(3802, v, k) * 12
        D |= c.ell(x, y, 5 + h(3803, v, k) * 3, 4)
    c.put(D, SAGE["fill"])
    c.put(D & ((c.X - cx) * 0.6 + (c.Y - by + 14) * 0.8 > 3), SAGE["shade"])
    c.put(D & ((c.X + c.Y * 2) % 7 < 1) & ~edge(D), SAGE["hi"])
    c.put(edge(D), SAGE["line"])
    return out(c, f"shrub{v}", (1, 1), 26)


@cache
def tumbleweed(v=0):
    """A tumbleweed: a loose ball of looping twigs."""
    r = 11 + int(h(3900, v) * 5)
    c = Cv(2 * r + 8, 2 * r + 8, r + 4, 2 * r + 5)
    cx, cy = c.sx(0), c.ay - r - 1
    m = c.zeros()
    for k in range(9):
        a = h(3901, v, k) * 6.28
        rr = r * (0.4 + 0.5 * h(3902, v, k))
        ox, oy = math.cos(a) * (r - rr) * 0.8, math.sin(a) * (r - rr) * 0.8
        m |= c.ell(cx + ox, cy + oy, rr, rr * 0.8) & ~c.ell(cx + ox, cy + oy, rr - 1.1, rr * 0.8 - 1.1)
    m &= c.ell(cx, cy, r, r)
    c.put(m, DRY["fill"])
    c.put(m & ((c.X - cx) + (c.Y - cy) > r * 0.4), DRY["line"])
    c.put(m & ((c.X - cx) + (c.Y - cy) < -r * 0.6), DRY["hi"])
    return out(c, f"tumbleweed{v}", (0, 0), 2 * r)


@cache
def bones(v=0):
    """Bleached bones on the ground (flat): v 0 a horned skull, 1 scattered long bones, 2 a spine."""
    v = v % 3
    c = Cv(64, 36, 32, 32)
    cx, cy = c.sx(0), c.ay - 12
    if v == 0:
        sk = c.ell(cx, cy, 9, 7) | c.poly([(cx - 6, cy + 2), (cx + 6, cy + 2), (cx + 3, cy + 13), (cx - 3, cy + 13)])
        c.part(sk, BONE, c.X > cx + 3, c.ell(cx - 3, cy - 3, 3, 2))
        for s in (-1, 1):
            horn = c.polyline([(cx + s * 7, cy - 2), (cx + s * 16, cy - 4), (cx + s * 21, cy - 10)], 3.0)
            c.part(horn, BONE, None, None)
            c.put(c.ell(cx + s * 4, cy, 2, 2), BONE["line"])
        c.put(c.rect(cx - 2, cy + 8, cx - 1, cy + 10) | c.rect(cx + 1, cy + 8, cx + 2, cy + 10), BONE["line"])
    elif v == 1:
        for k in range(3):
            x0 = cx - 22 + k * 15
            y0 = cy - 4 + h(4000, k) * 10
            a = (h(4001, k) - 0.5) * 1.4
            x1, y1 = x0 + 18 * math.cos(a), y0 + 18 * math.sin(a)
            b = c.seg(x0, y0, x1, y1, 2.5) | c.ell(x0, y0, 2.5, 2.5) | c.ell(x1, y1, 2.5, 2.5)
            c.part(b, BONE, c.Y > (y0 + y1) / 2 + 1, None)
    else:
        for k in range(8):
            x = cx - 26 + k * 7
            y = cy + math.sin(k * 0.7) * 3
            vb = c.ell(x, y, 3, 2.5)
            c.part(vb, BONE, c.Y > y + 1, None)
            c.put(c.seg(x, y - 2, x - 1, y - 7, 1.4) | c.seg(x, y + 2, x - 1, y + 7, 1.4), BONE["shade"])
    return out(c, f"bones{v}", (0, 0), 0, "flat")


@cache
def desert_rock(v=0):
    """Sandstone rocks (the mesa palette): one big, a smaller one beside it."""
    pal = RUBBLE["mesa"]
    c = Cv(60, 46, 30, 42)
    rx = 13 + h(4100, v) * 6
    rock(c, c.sx(-3), c.ay - 1, rx, rx * 0.72, pal, 4101 + v)
    if v % 2 == 0:
        rock(c, c.sx(16), c.ay, 6 + h(4102, v) * 3, 5, pal, 4103 + v, cracks=0)
    return out(c, f"desert_rock{v}", (1, 1), 22)


@cache
def palm(v=0, size=1):
    """A palm for oases and beaches: a curved ringed trunk, arched fronds, coconuts. size 0 ~2 tiles, 1 ~3 tiles."""
    Hh = (92, 136)[size] + int(h(4200, v) * 12)
    lean = (1 if v % 2 else -1) * (10 + h(4201, v) * 10)
    c = Cv(130, Hh + 36, 65, Hh + 32)
    bx, by = c.sx(0), c.ay - 1
    tr = c.zeros()
    pts = []
    for i in range(int(Hh) + 1):
        f = i / Hh
        x = bx + lean * f * f
        y = by - i
        pts.append((x, y))
        tr |= c.rect(x - 3.5 + f * 1.2, y, x + 3.5 - f * 1.2, y + 1)
    c.part(tr, DRY, c.X > np.interp(-c.Y[:, :1], [-by, -(by - Hh)], [bx, bx + lean]) + 0.5, None)
    for i in range(4, int(Hh), 6):
        x, y = pts[i]
        c.put(c.rect(x - 3, y, x + 3, y + 1) & tr, DRY["line"])
    tx, ty = pts[-1]
    fr = c.zeros()
    frs = c.zeros()
    for k, ang in enumerate((-165, -130, -95, -55, -15, 20, 160, 195)):
        a = math.radians(ang + (h(4202, v, k) - 0.5) * 16)
        ln = 34 + h(4203, v, k) * 14 + size * 6
        prev = (tx, ty)
        for s in range(1, int(ln)):
            px = tx + math.cos(a) * s
            py = ty + math.sin(a) * s * 0.75 + (s * s) * 0.018 * (1 if math.sin(a) > -0.9 else 0.4)
            w = 2.6 * math.sin(math.pi * s / ln) + 0.6
            seg = c.seg(prev[0], prev[1], px, py, 1.0 + w)
            fr |= seg
            if s % 3 == 0:
                c_ = (px - prev[0], py - prev[1])
                frs |= c.seg(px, py, px - c_[1] * 2.4, py + c_[0] * 2.4 + 2.5, 1.0)
            prev = (px, py)
    c.put(fr | frs, LEAF2["fill"])
    c.put((fr | frs) & (c.Y > ty + 2), LEAF2["shade"])
    c.put(edge(fr | frs), LEAF2["line"])
    for k in range(3):
        c.part(c.ell(tx - 3 + k * 3, ty + 4 + (k % 2), 2.6, 2.6), DRY, None, None)
    return out(c, f"palm{v}s{size}", (1, 1), Hh + 10)


# ---------------------------------------------------------------- swamp
@cache
def cypress(v=0):
    """A bald cypress: a flared, buttressed trunk with knees, flat-topped tiers of dark crown, Spanish moss."""
    Hh = 120 + int(h(4300, v) * 30)
    c = Cv(110, Hh + 10, 55, Hh + 6)
    cx, by = c.sx(0), c.ay - 2
    tr = c.poly([(cx - 18, by), (cx - 7, by - 24), (cx - 5, by - Hh + 30), (cx + 5, by - Hh + 30), (cx + 7, by - 24),
                 (cx + 19, by)])
    c.part(tr, BARK, c.X > cx + 2, (c.X > cx - 6) & (c.X < cx - 3))
    for k in range(3):
        kx = cx + (-30, 26, 38)[k] + h(4301, v, k) * 4
        knee = c.poly([(kx - 3, by + 2), (kx + 3, by + 2), (kx + 1, by - 7), (kx - 1, by - 7)])
        c.part(knee, BARK, c.X > kx, None)
    tiers = [(by - Hh + 40, 30), (by - Hh + 22, 36), (by - Hh + 6, 24)]
    D = c.zeros()
    for i, (y, w) in enumerate(tiers):
        w += (h(4302, v, i) - 0.5) * 10
        x = cx + (h(4303, v, i) - 0.5) * 12
        D |= c.ell(x, y, w, 10) | c.ell(x - w * 0.4, y - 5, w * 0.5, 7) | c.ell(x + w * 0.45, y - 3, w * 0.45, 6)
    c.put(D, SWAMPL["fill"])
    c.put(D & ((c.X - cx) * 0.5 + (c.Y - (by - Hh + 24)) > 6), SWAMPL["shade"])
    for i, (y, w) in enumerate(tiers):
        c.put(D & c.ell(cx - w * 0.45, y - 6, w * 0.3, 3), SWAMPL["hi"])
    c.put(edge(D), SWAMPL["line"])
    for k in range(9):
        x = cx + (h(4304, v, k) - 0.5) * 70
        y0 = by - Hh + 14 + h(4305, v, k) * 34
        if not D[int(y0), int(x)]:
            continue
        ln = 10 + h(4306, v, k) * 18
        strand = c.rect(x, y0, x + 1.2, y0 + ln) | c.rect(x + 1, y0 + 2, x + 2.2, y0 + ln * 0.7)
        c.put(strand, MOSS["fill"])
        c.put(strand & (c.Y > y0 + ln * 0.6), MOSS["shade"])
    return out(c, f"cypress{v}", (1, 1), Hh)


@cache
def mangrove(v=0):
    """A mangrove: a low, wide crown on a tangle of arching prop roots standing in water."""
    c = Cv(110, 100, 55, 94)
    cx, by = c.sx(0), c.ay - 4
    roots = c.zeros()
    for k in range(7):
        x0 = cx + (k - 3) * 11 + (h(4400, v, k) - 0.5) * 6
        top = (cx + (k - 3) * 3, by - 30)
        roots |= c.polyline([(x0, by), (x0 + (top[0] - x0) * 0.3, by - 22), top], 2.4)
    roots |= c.rect(cx - 3, by - 52, cx + 3, by - 26)
    c.part(roots, BARK, None, None)
    crown(c, cx, by - 62, 30, 4410 + v, SWAMPL, lobes=5, squash=0.7, arcs=2)
    ring = c.zeros()
    for k in range(-4, 5):
        ring |= c.ell(cx + k * 10, by + 1, 5, 2) & ~c.ell(cx + k * 10, by + 1, 3.6, 1)
    c.put(ring & ~roots, L.FOAM)
    return out(c, f"mangrove{v}", (2, 1), 92)


@cache
def reeds(v=0):
    """A clump of reeds and cattails."""
    c = Cv(48, 64, 24, 60)
    by = c.ay - 1
    for k in range(9):
        x = c.sx((h(4500, v, k) - 0.5) * 34)
        ht = 26 + h(4501, v, k) * 28
        bend = (h(4502, v, k) - 0.5) * 8
        st = c.polyline([(x, by), (x + bend * 0.3, by - ht * 0.6), (x + bend, by - ht)], 1.6)
        c.put(st, REED["fill"] if k % 3 else REED["shade"])
        c.put(st & (c.X > x + bend * 0.5 + 0.5), REED["line"])
        if k % 3 == 0:
            ct = c.ell(x + bend, by - ht - 2, 1.8, 5)
            c.put(ct, CATTAIL)
            c.put(ct & (c.X > x + bend), SHADEOF(CATTAIL))
    for k in range(3):
        x = c.sx((h(4503, v, k) - 0.5) * 30)
        c.put(c.polyline([(x, by), (x - 6, by - 12), (x - 12, by - 14)], 2.0), REED["hi"])
    return out(c, f"reeds{v}", (0, 0), 50)


@cache
def lilypads(v=0):
    """Lily pads on water (flat), one with a pink flower."""
    c = Cv(64, 40, 32, 36)
    for k in range(3 + v % 3):
        x = c.sx((h(4600, v, k) - 0.5) * 44)
        y = c.ay - 6 - h(4601, v, k) * 22
        r = 5 + h(4602, v, k) * 4
        a = h(4603, v, k) * 6.28
        pad = c.ell(x, y, r, r * 0.6) & ~c.poly([(x, y), (x + math.cos(a) * r * 2, y + math.sin(a) * r * 1.2),
                                                   (x + math.cos(a + 0.5) * r * 2, y + math.sin(a + 0.5) * r * 1.2)])
        c.part(pad, PAD, c.Y > y + r * 0.25, c.ell(x - r * 0.4, y - r * 0.2, r * 0.3, r * 0.15))
        if k == 0 and v % 2 == 0:
            fl = c.ell(x + 1, y - 2, 3, 2.4)
            c.put(fl, (248, 204, 216))
            c.put(c.rect(x, y - 4, x + 2, y - 2), (252, 232, 238))
            c.put(c.rect(x + 1, y - 2, x + 2, y - 1), (240, 210, 150))
    return out(c, f"lilypads{v}", (0, 0), 0, "flat")


@cache
def snag(v=0):
    """A dead tree standing in water: a broken trunk, bare limbs, ripples round its foot."""
    Hh = 70 + int(h(4700, v) * 30)
    c = Cv(70, Hh + 14, 35, Hh + 8)
    cx, by = c.sx(0), c.ay - 4
    m = c.poly([(cx - 6, by), (cx + 6, by), (cx + 4, by - Hh), (cx - 1, by - Hh - 6), (cx - 4, by - Hh + 2)])
    for k in range(3):
        y = by - Hh * (0.45 + 0.18 * k)
        s = -1 if (k + v) % 2 else 1
        m |= c.polyline([(cx, y), (cx + s * 12, y - 8), (cx + s * 16, y - 16 - 4 * k)], 2.6 - k * 0.4)
    c.part(m, DRIFT, c.X > cx + 1, None)
    rip = c.ell(cx, by + 1, 14, 4) & ~c.ell(cx, by + 1, 12.5, 2.8)
    rip |= c.ell(cx, by + 2, 22, 6) & ~c.ell(cx, by + 2, 20.6, 4.8) & (c.X > cx)
    c.put(rip & ~m, L.FOAM)
    return out(c, f"snag{v}", (1, 1), Hh)


# ---------------------------------------------------------------- snow
@cache
def snowy_rock(v=0):
    """A grey rock under a cap of snow."""
    c = Cv(64, 52, 32, 48)
    rx = 14 + h(4800, v) * 8
    rock(c, c.sx(0), c.ay - 1, rx, rx * 0.75, RUBBLE["rock"], 4801 + v, snow=SNOW)
    if v % 2:
        rock(c, c.sx(rx + 4), c.ay, 6, 5, RUBBLE["rock"], 4802 + v, snow=SNOW, cracks=0)
    return out(c, f"snowy_rock{v}", (1, 1), int(rx * 1.5))


@cache
def ice_spikes(v=0):
    """A cluster of ice crystals: tall faceted spikes, lit faces left, shade right."""
    c = Cv(70, 100, 35, 96)
    by = c.ay - 2
    n = 3 + v % 3
    for k in sorted(range(n), key=lambda k: -h(4900, v, k)):
        x = c.sx((h(4901, v, k) - 0.5) * 36)
        ht = 34 + h(4902, v, k) * 50
        w = 6 + h(4903, v, k) * 5
        tilt = (h(4904, v, k) - 0.5) * 14
        sp = c.poly([(x - w, by), (x + w, by), (x + w * 0.6 + tilt, by - ht * 0.8), (x + tilt, by - ht),
                     (x - w * 0.6 + tilt, by - ht * 0.8)])
        c.part(sp, ICE, c.X > x + tilt * 0.5 + 1, (c.X < x - w * 0.3 + tilt * 0.4) & (c.X > x - w * 0.8))
        c.put(c.seg(x + tilt * 0.4, by - 4, x + tilt, by - ht + 4, 1.0) & sp & ~edge(sp), ICE["hi"])
    return out(c, f"ice_spikes{v}", (1, 1), 80)


@cache
def frozen_tree(v=0):
    """A bare tree rimed with frost, snow along its limbs."""
    Hh = 80 + int(h(5000, v) * 20)
    c = Cv(90, Hh + 10, 45, Hh + 6)
    cx, by = c.sx(0), c.ay - 1
    m = c.poly([(cx - 5, by), (cx + 5, by), (cx + 3, by - Hh * 0.6), (cx - 3, by - Hh * 0.6)])
    limbs = []
    for k in range(6):
        y = by - Hh * (0.35 + 0.1 * k)
        s = -1 if (k + v) % 2 else 1
        ln = 16 + h(5001, v, k) * 14 - k
        pts = [(cx, y), (cx + s * ln * 0.6, y - ln * 0.5), (cx + s * ln, y - ln * 0.9)]
        m |= c.polyline(pts, 3.0 - k * 0.3)
        limbs.append(pts)
    m |= c.seg(cx, by - Hh * 0.6, cx + 2, by - Hh, 2.4)
    c.part(m, FROST, c.X > cx + 2, None)
    cap = m & ~shift(m, 0, 2)
    c.put(cap, SNOW["fill"])
    return out(c, f"frozen_tree{v}", (1, 1), Hh)


@cache
def snowman(v=0):
    """A snowman: three balls, coal eyes, a carrot nose, stick arms, a coral scarf (and a hat when v is odd)."""
    c = Cv(56, 70, 28, 66)
    cx, by = c.sx(0), c.ay - 1
    for (y, r) in ((by - 12, 13), (by - 32, 10), (by - 48, 8)):
        b = c.ell(cx, y, r, r * 0.95)
        c.part(b, SNOW, (c.X - cx) * 0.7 + (c.Y - y) * 0.7 > r * 0.35, c.ell(cx - r * 0.4, y - r * 0.4, r * 0.3, r * 0.25))
    for s in (-1, 1):
        c.put(c.polyline([(cx + s * 9, by - 34), (cx + s * 18, by - 40), (cx + s * 21, by - 46)], 1.4), BARK["line"])
    c.put(c.rect(cx - 4, by - 51, cx - 2, by - 49) | c.rect(cx + 2, by - 51, cx + 4, by - 49), (90, 86, 104))
    c.put(c.poly([(cx, by - 48), (cx + 8, by - 46), (cx, by - 45)]), (246, 168, 110))
    sc = c.rect(cx - 9, by - 41, cx + 9, by - 37) | c.rect(cx + 3, by - 39, cx + 7, by - 28)
    c.part(sc, L.CORAL, c.X > cx + 5, None)
    for y in (by - 30, by - 22, by - 14):
        c.put(c.ell(cx, y, 1.4, 1.4), (90, 86, 104))
    if v % 2:
        hat = c.rect(cx - 6, by - 66, cx + 6, by - 54) | c.rect(cx - 9, by - 56, cx + 9, by - 53)
        c.part(hat, L.SLATED, c.X > cx + 3, None)
    return out(c, f"snowman{v}", (1, 1), 64 if v % 2 else 56)


# ---------------------------------------------------------------- wasteland and volcanic
@cache
def charred_tree(v=0):
    """A burnt tree: a charcoal trunk, snapped limbs, a few embers still glowing."""
    Hh = 70 + int(h(5100, v) * 30)
    c = Cv(80, Hh + 10, 40, Hh + 6)
    cx, by = c.sx(0), c.ay - 1
    m = c.poly([(cx - 6, by), (cx + 6, by), (cx + 3, by - Hh), (cx - 2, by - Hh + 6)])
    for k in range(3):
        y = by - Hh * (0.45 + 0.17 * k)
        s = -1 if (k + v) % 2 else 1
        m |= c.polyline([(cx, y), (cx + s * 10, y - 8), (cx + s * 14, y - 18)], 3.0 - k * 0.5)
    c.part(m, CHAR, c.X > cx + 1, (c.X < cx - 2) & (c.X > cx - 4))
    for k in range(4):
        y = by - 6 - h(5101, v, k) * Hh * 0.6
        x = cx + (h(5102, v, k) - 0.5) * 6
        if m[int(y), int(x)]:
            c.put(c.rect(x, y, x + 2, y + 1), EMBER)
    return out(c, f"charred_tree{v}", (1, 1), Hh)


@cache
def volcanic_rock(v=0):
    """An angular, pitted basalt rock (the VOLC palette)."""
    pal = RUBBLE["volc"]
    c = Cv(64, 52, 32, 48)
    cx, by = c.sx(0), c.ay - 1
    w, ht = 18 + h(5200, v) * 8, 18 + h(5201, v) * 12
    m = c.poly([(cx - w, by), (cx - w * 0.8, by - ht * 0.6), (cx - w * 0.2, by - ht), (cx + w * 0.4, by - ht * 0.9),
                (cx + w, by - ht * 0.4), (cx + w * 0.9, by)])
    c.part(m, pal, c.X > cx + w * 0.2 + (c.Y - by) * -0.2, c.poly([(cx - w * 0.8, by - ht * 0.6), (cx - w * 0.2, by - ht),
                                                                      (cx, by - ht * 0.6)]))
    for k in range(6):
        x = cx + (h(5202, v, k) - 0.5) * w * 1.4
        y = by - 3 - h(5203, v, k) * ht * 0.7
        c.put(c.rect(x, y, x + 2, y + 1) & m & ~edge(m), pal["line"])
    return out(c, f"volcanic_rock{v}", (1, 1), int(ht))


@cache
def fumarole(v=0):
    """A steam vent: a crusted mound with yellow sulphur round its mouth and a rising wisp."""
    c = Cv(64, 110, 32, 104)
    cx, by = c.sx(0), c.ay - 2
    pal = RUBBLE["volc"]
    mound = c.ell(cx, by, 24, 12) & (c.Y <= by + 3)
    c.part(mound, pal, (c.X - cx) > 6, c.ell(cx - 10, by - 6, 6, 3))
    crust = c.ell(cx, by - 7, 10, 4)
    c.part(crust, SULFUR, c.X > cx + 4, None)
    c.put(c.ell(cx, by - 7, 5, 2), pal["line"])
    D = c.zeros()
    for k in range(7):
        f = k / 6
        x = cx + 2 + 14 * f * f + (h(5300, v, k) - 0.5) * 4
        y = by - 12 - 70 * f
        r = 4 + 8 * f
        D |= c.ell(x, y, r, r * 0.85)
    c.put(D, L.SMOKE["hi"])
    c.put(D & (c.X > cx + 6) & (c.Y > by - 60), L.SMOKE["fill"])
    c.put(edge(D), L.SMOKE["shade"])
    c.img[..., 3] = np.where(D & (c.Y < by - 50), 200, c.img[..., 3])
    return out(c, f"fumarole{v}", (1, 1), 20)


@cache
def lava_rock(v=0):
    """A dark lava boulder split by glowing cracks."""
    pal = dict(fill=(166, 150, 162), shade=(148, 132, 146), hi=(190, 176, 186), line=(116, 102, 118))
    c = Cv(64, 50, 32, 46)
    rx = 16 + h(5400, v) * 6
    m = rock(c, c.sx(0), c.ay - 1, rx, rx * 0.7, pal, 5401 + v, cracks=0)
    cr = c.zeros()
    for k in range(2 + v % 2):
        x0 = c.sx((h(5402, v, k) - 0.5) * rx)
        y0 = c.ay - 3
        pts = [(x0, y0)]
        for s in range(4):
            x0 += (h(5403, v, k, s) - 0.5) * 8
            y0 -= 4 + h(5404, v, k, s) * 3
            pts.append((x0, y0))
        cr |= c.polyline(pts, 1.6)
    cr &= m & ~edge(m)
    c.put(cr, GLOW["fill"])
    c.put(cr & ~shift(cr, 1, 0), GLOW["hi"])
    return out(c, f"lava_rock{v}", (1, 1), 22)


@cache
def ribs(v=0):
    """A giant beast's ribs curving out of the ground in a row (a curiosity): bone white, 3-5 ribs rising from a
    half-buried spine, their tips hooked over. ~3 x 2 tiles, ~110 px tall."""
    n = 3 + v % 3
    c = Cv(70 + n * 34, 140, 30 + n * 17, 134)
    by = c.ay - 2
    for k in range(n):
        x = c.sx((k - (n - 1) / 2) * 32)
        ht = 100 - abs(k - (n - 1) / 2) * 14 + h(5500, v, k) * 10
        w = 30 + h(5501, v, k) * 8
        rib = c.zeros()
        prev = None
        for s in range(41):
            f = s / 40
            a = math.pi * 0.95 * f
            px = x - w * 0.5 + w * (1 - math.cos(a)) * 0.55
            py = by - ht * math.sin(min(a, math.pi / 2)) - (0 if a < math.pi / 2 else -ht * 0.35 * (math.cos(a) ** 2))
            if prev is not None:
                rib |= c.seg(prev[0], prev[1], px, py, 7.5 * (1 - 0.65 * f) + 1)
            prev = (px, py)
        rib &= c.Y <= by
        c.part(rib, BONE, (c.X > x + 2) | (c.Y > by - ht * 0.5) & (c.X > x - w * 0.5 + 3), None)
    for k in range(n * 3 + 2):
        x = c.sx(-(n - 1) * 16 - 18 + k * 11)
        vb = c.ell(x, by - 2, 5, 3.5) & (c.Y <= by)
        c.part(vb, BONE, c.Y > by - 2, None)
    return out(c, f"ribs{v}", (3, 2), 104)


# ---------------------------------------------------------------- coast
@cache
def driftwood(v=0):
    """A bleached log on the sand (flat)."""
    c = Cv(70, 30, 35, 26)
    ln = 44 + h(5600, v) * 16
    a = (h(5601, v) - 0.5) * 0.5
    x0, y0 = c.sx(-ln / 2 * math.cos(a)), c.ay - 10 - ln / 2 * math.sin(a)
    x1, y1 = c.sx(ln / 2 * math.cos(a)), c.ay - 10 + ln / 2 * math.sin(a)
    m = c.seg(x0, y0, x1, y1, 6.0) | c.seg((x0 + x1) / 2, (y0 + y1) / 2, (x0 + x1) / 2 + 8, (y0 + y1) / 2 - 9, 2.6)
    c.part(m, DRIFT, c.Y > (y0 + y1) / 2 + 1, None)
    c.put(c.seg(x0 + 6, y0 + 1, x1 - 8, y1 + 1, 1.0) & m & ~edge(m), DRIFT["shade"])
    return out(c, f"driftwood{v}", (0, 0), 0, "flat")


@cache
def shells(v=0):
    """Shells and a starfish on the sand (flat)."""
    c = Cv(48, 30, 24, 26)
    for k in range(3):
        x = c.sx((h(5700, v, k) - 0.5) * 30)
        y = c.ay - 4 - h(5701, v, k) * 16
        kind = (k + v) % 3
        if kind == 0:
            s = c.ell(x, y, 4, 3) & (c.Y < y + 2)
            c.part(s, dict(fill=(248, 214, 210), shade=(236, 190, 188), hi=(252, 234, 232), line=(196, 150, 150)), None, None)
            c.put(c.seg(x, y + 1, x - 2, y - 2, 1.0) | c.seg(x, y + 1, x + 2, y - 2, 1.0), (220, 170, 170))
        elif kind == 1:
            s = c.ell(x, y, 3.5, 3)
            c.part(s, dict(fill=(246, 236, 214), shade=(230, 216, 190), hi=(252, 248, 236), line=(190, 170, 140)), None, None)
            c.put(c.rect(x - 1, y - 1, x + 1, y), (214, 196, 166))
        else:
            st = c.poly(L.star_pts(x, y, 5, 2, 5, -math.pi / 2))
            c.part(st, L.CORAL, None, None)
    return out(c, f"shells{v}", (0, 0), 0, "flat")


@cache
def beach_rock(v=0):
    """Rounded grey shore rocks, darker where the waves wet them, a strand of weed."""
    c = Cv(64, 46, 32, 42)
    pal = RUBBLE["rock"]
    rx = 14 + h(5800, v) * 7
    m = rock(c, c.sx(-2), c.ay - 1, rx, rx * 0.65, pal, 5801 + v)
    c.put(m & (c.Y > c.ay - 6) & ~edge(m), pal["shade"])
    if v % 2 == 0:
        rock(c, c.sx(rx + 2), c.ay, 6, 5, pal, 5802 + v, cracks=0)
    c.put(c.polyline([(c.sx(-8), c.ay - 3), (c.sx(-4), c.ay - 6), (c.sx(2), c.ay - 4)], 1.6), SWAMPL["shade"])
    return out(c, f"beach_rock{v}", (1, 1), 20)


@cache
def shipwreck(v=0):
    """A wrecked ship on the shore: a hull heeled over and half sunk in the sand, its ribs bare at the stern, a
    snapped mast with a rag of sail. ~5 x 3 tiles, ~120 px tall."""
    c = Cv(260, 170, 130, 162)
    cx, by = c.sx(0), c.ay - 6
    hull = c.poly([(cx - 118, by - 30), (cx - 96, by - 6), (cx + 60, by), (cx + 104, by - 10), (cx + 116, by - 40),
                   (cx + 100, by - 52), (cx - 60, by - 54), (cx - 104, by - 50)])
    deck = c.poly([(cx - 104, by - 50), (cx - 60, by - 54), (cx + 100, by - 52), (cx + 90, by - 66), (cx - 70, by - 70),
                   (cx - 110, by - 60)])
    c.part(deck, WOODL, None, deck)
    for k in range(10):
        x = cx - 96 + k * 19
        c.put(c.seg(x, by - 52 - 0.02 * (x - cx), x + 6, by - 68 + 0.0 * x, 1.0) & deck & ~edge(deck), WOODL["shade"])
    c.part(hull, SHIPW, c.Y > by - 20, (c.Y < by - 44) & (c.Y > by - 50))
    for y in (by - 42, by - 32, by - 22, by - 12):
        c.put(hull & (np.abs(c.Y - y - (c.X - cx) * 0.03) < 0.6) & ~edge(hull), SHIPW["line"])
    hole = c.poly([(cx + 40, by - 48), (cx + 98, by - 44), (cx + 92, by - 10), (cx + 56, by - 6)])
    c.put(hull & hole, L.SLATED["shade"])
    for k in range(5):
        x = cx + 50 + k * 10
        c.put(c.seg(x, by - 50, x + 2, by - 4, 3.0) & hole & hull, SHIPW["fill"])
        c.put(c.seg(x + 1.5, by - 50, x + 3.5, by - 4, 1.0) & hole & hull, SHIPW["line"])
    c.put(edge(hull & ~hole) & hole, SHIPW["line"])
    mast = c.seg(cx - 20, by - 62, cx - 44, by - 150, 5.0)
    c.part(mast, SHIPW, None, None)
    c.put(c.seg(cx - 30, by - 100, cx - 70, by - 108, 2.0), SHIPW["line"])
    rag = c.poly([(cx - 66, by - 106), (cx - 40, by - 102), (cx - 44, by - 82), (cx - 52, by - 88), (cx - 62, by - 78)])
    c.part(rag, dict(fill=(244, 236, 220), shade=(226, 216, 198), hi=(252, 248, 238), line=(176, 160, 140)),
           c.X > c.sx(-50), None)
    sand = c.poly([(cx - 128, by + 6), (cx - 90, by - 12), (cx - 30, by - 8), (cx + 30, by - 4), (cx + 80, by - 6),
                   (cx + 126, by + 6)]) & (c.Y <= c.ay)
    c.part(sand, dict(fill=(242, 230, 206), shade=(228, 214, 188), hi=(248, 240, 224), line=(212, 196, 168)),
           c.X > c.sx(60), None)
    return out(c, "shipwreck", (5, 3), 110)


WOODL = dict(fill=mtn.WOOD["plank3"], shade=mtn.WOOD["plank2"], hi=mtn.WOOD["hi"], line=mtn.WOOD["line"])


# ---------------------------------------------------------------- farm
@cache
def fruit_tree(v=0):
    """An orchard tree: a short trunk, a round crown hung with apples, oranges or pears."""
    c = Cv(84, 100, 42, 96)
    cx = c.sx(0)
    r = 24 + int(h(5900, v) * 5)
    cy = c.ay - 22 - r * 0.8
    trunk(c, cx, cy + r * 0.4, c.ay, 6, flare=2)
    D = crown(c, cx, cy, r, 5910 + v, (LEAF, LEAF2, LEAF3)[v % 3], lobes=4, arcs=1)
    col = FRUITS[v % 3]
    for i in range(9):
        x = cx + (h(5901, v, i) - 0.5) * r * 1.6
        y = cy + (h(5902, v, i) - 0.45) * r * 1.4
        if 0 <= int(y) < c.h and D[int(y), int(x)] and not edge(D)[int(y), int(x)]:
            f = c.ell(x, y, 2.2, 2.2)
            c.put(f, col)
            c.put(f & (c.X > x) & (c.Y > y), SHADEOF(col))
            c.put(c.rect(x - 1, y - 2, x, y - 1), mix(col, (255, 255, 255), 0.5))
    return out(c, f"fruit_tree{v}", (1, 1), 80)


@cache
def scarecrow(v=0):
    """A scarecrow: a cross of poles, a patched coat, straw at the cuffs, a sack face under a straw hat."""
    c = Cv(64, 84, 32, 80)
    cx, by = c.sx(0), c.ay - 1
    c.part(c.rect(cx - 1.5, by - 60, cx + 1.5, by), WOODL, c.X > cx, None)
    c.part(c.rect(cx - 22, by - 52, cx + 22, by - 49), WOODL, c.Y > by - 50, None)
    coat_col = [L.SKY, L.CORAL, L.TEAL][v % 3]
    coat = c.poly([(cx - 18, by - 53), (cx + 18, by - 53), (cx + 12, by - 26), (cx - 12, by - 26)])
    c.part(coat, coat_col, c.X > cx + 6, None)
    patch = c.rect(cx - 8, by - 42, cx - 3, by - 37)
    c.part(patch, STRAW if v % 2 else L.GOLD, None, None)
    for s in (-1, 1):
        c.put(c.poly([(cx + s * 18, by - 54), (cx + s * 24, by - 52), (cx + s * 22, by - 47), (cx + s * 18, by - 49)]),
              STRAW["fill"])
        c.put(c.rect(cx + s * 4 - 1, by - 26, cx + s * 4 + 1, by - 20), STRAW["shade"])
    head = c.ell(cx, by - 60, 7, 7)
    c.part(head, dict(fill=(232, 214, 184), shade=(214, 194, 164), hi=(242, 230, 208), line=(170, 146, 116)),
           c.X > cx + 3, None)
    c.put(c.rect(cx - 3, by - 62, cx - 1, by - 60) | c.rect(cx + 2, by - 62, cx + 4, by - 60), (120, 104, 96))
    c.put(c.rect(cx - 3, by - 57, cx + 3, by - 56), (150, 126, 110))
    hat = c.ell(cx, by - 66, 13, 3.5) | c.poly([(cx - 6, by - 66), (cx + 6, by - 66), (cx + 4, by - 74), (cx - 4, by - 74)])
    c.part(hat, STRAW, c.X > cx + 3, None)
    c.put(c.rect(cx - 6, by - 68, cx + 6, by - 66), L.CORAL["fill"])
    return out(c, f"scarecrow{v}", (1, 1), 74)


@cache
def sunflowers(v=0):
    """A clump of three or four tall sunflowers turned to the light."""
    c = Cv(56, 90, 28, 86)
    by = c.ay - 1
    n = 3 + v % 2
    for k in range(n):
        x = c.sx((k - (n - 1) / 2) * 11 + (h(6000, v, k) - 0.5) * 4)
        ht = 52 + h(6001, v, k) * 22
        c.put(c.rect(x - 1, by - ht, x + 1, by), LEAF["shade"])
        for s, yy in ((-1, by - ht * 0.45), (1, by - ht * 0.65)):
            lf = c.ell(x + s * 5, yy, 5, 2.4)
            c.part(lf, LEAF, c.Y > yy, None)
        fx, fy = x - 1, by - ht
        pet = c.ell(fx, fy, 7, 6.4)
        c.part(pet, SUN, (c.X - fx) * 0.7 + (c.Y - fy) * 0.7 > 2, None)
        for a in range(8):
            ang = a * math.pi / 4
            c.put(c.rect(fx + math.cos(ang) * 5, fy + math.sin(ang) * 5, fx + math.cos(ang) * 5 + 1,
                         fy + math.sin(ang) * 5 + 1) & pet, SUN["line"])
        ctr = c.ell(fx, fy, 3.4, 3.2)
        c.put(ctr, (168, 128, 104))
        c.put(ctr & (c.X < fx) & (c.Y < fy), (196, 156, 126))
    return out(c, f"sunflowers{v}", (1, 1), 76)


@cache
def corn_row(v=0):
    """One tile of tall corn (stalks, ribbon leaves, tassels, an ear or two): tile them side by side."""
    c = Cv(T, 86, T // 2, 82)
    by = c.ay - 1
    for k in range(4):
        x = 4 + k * 12 + (h(6100, v, k) - 0.5) * 3
        ht = 62 + h(6101, v, k) * 14
        c.put(c.rect(x - 1, by - ht, x + 1, by), REED["shade"])
        c.put(c.rect(x - 1, by - ht, x, by), REED["fill"])
        for j in range(4):
            y = by - ht * (0.25 + 0.17 * j)
            s = -1 if (j + k) % 2 else 1
            lf = c.polyline([(x, y), (x + s * 6, y - 4), (x + s * 10, y + 1)], 2.2)
            c.put(lf, LEAF2["fill"] if s < 0 else LEAF2["shade"])
            c.put(edge(lf) & (c.Y > y), LEAF2["line"])
        c.put(c.polyline([(x, by - ht), (x - 3, by - ht - 6)], 1.0) | c.polyline([(x, by - ht), (x + 3, by - ht - 5)], 1.0),
              STRAW["fill"])
        if (k + v) % 2:
            ear = c.ell(x + 3, by - ht * 0.45, 2, 4.5)
            c.part(ear, STRAW, c.X > x + 3, None)
    return out(c, f"corn_row{v}", (1, 1), 76)


@cache
def pumpkins(v=0):
    """A few ribbed pumpkins among their leaves and a curling vine (flat)."""
    c = Cv(64, 36, 32, 32)
    for k in range(2 + v % 2):
        x = c.sx(-14 + k * 16 + (h(6200, v, k) - 0.5) * 4)
        y = c.ay - 8 - h(6201, v, k) * 6
        r = 7 + h(6202, v, k) * 3
        lf = c.ell(x - r * 0.8, y - r * 0.5, r * 0.7, r * 0.45)
        c.part(lf, LEAF, c.Y > y - r * 0.4, None)
        p = c.ell(x, y, r, r * 0.75)
        c.part(p, PUMPKIN, (c.X - x) * 0.7 + (c.Y - y) * 0.7 > r * 0.3, c.ell(x - r * 0.4, y - r * 0.35, r * 0.25, r * 0.2))
        for f in (-0.45, 0.0, 0.45):
            c.put(p & (np.abs(c.X - x - f * r) < 0.5) & ~edge(p), PUMPKIN["line"])
        c.put(c.rect(x - 1, y - r * 0.75 - 3, x + 1, y - r * 0.75 + 1), LEAF["line"])
    c.put(c.polyline([(c.sx(-26), c.ay - 3), (c.sx(-10), c.ay - 1), (c.sx(10), c.ay - 3), (c.sx(24), c.ay - 1)], 1.2),
          LEAF["shade"])
    return out(c, f"pumpkins{v}", (0, 0), 0, "flat")


# ---------------------------------------------------------------- rubble
@cache
def rubble(v=0, palette="rock"):
    """Loose stones for cliff feet and ruins: v 0 a few pebbles, 1 a cluster of small stones, 2 a pile, 3 a talus
    fan ~1.5 tiles wide, 4 two boulders and their chips (v cycles, higher v changes the seed). palette: rock,
    earth, mesa, snow, volc."""
    pal = RUBBLE[palette]
    kind = v % 5
    seed = 6300 + v * 13 + sum(map(ord, palette))
    W, Hh = [(40, 20), (48, 28), (64, 40), (100, 48), (72, 48)][kind]
    c = Cv(W, Hh, W // 2, Hh - 3)
    stones = []
    if kind == 0:
        for i in range(4):
            stones.append(((h(seed, i, 1) - 0.5) * 30, h(seed, i, 2) * 8, 2 + h(seed, i, 3) * 2))
    elif kind == 1:
        for i in range(7):
            stones.append(((h(seed, i, 1) - 0.5) * 36, h(seed, i, 2) * 10, 3 + h(seed, i, 3) * 3))
    elif kind == 2:
        for i in range(12):
            f = h(seed, i, 2)
            stones.append(((h(seed, i, 1) - 0.5) * 50 * (1 - f * 0.6), f * 20, 3.5 + h(seed, i, 3) * 4))
    elif kind == 3:
        for i in range(40):
            f = h(seed, i, 2) ** 0.8
            stones.append(((h(seed, i, 1) - 0.5) * 84 * (1 - f * 0.75), f * 26, 3 + h(seed, i, 3) * 5 * (1 - f * 0.5)))
    else:
        stones = [(-12, 4, 11), (12, 2, 8)] + [((h(seed, i, 1) - 0.5) * 60, h(seed, i, 2) * 6, 2 + h(seed, i, 3) * 2)
                                               for i in range(6)]
    for (dx, up, r) in sorted(stones, key=lambda s: -s[1]):
        x, y = c.sx(dx), c.ay - up
        ry = r * (0.6 + 0.15 * h(seed, int(dx * 10), 4))
        st = c.ell(x, y - ry, r, ry) & (c.Y <= y)
        c.part(st, pal, (c.X - x) / r + (c.Y - y + ry) / ry > 0.5, c.ell(x - r * 0.35, y - ry * 1.45, r * 0.35, ry * 0.3)
               if r > 3 else None)
        if palette == "snow" and r > 4:
            cap = st & ~shift(st, 0, 2) & ~edge(st)
            c.put(cap, SNOW["fill"])
    return out(c, f"rubble{v}_{palette}", (1, 1) if kind < 3 else (2, 1), [6, 8, 16, 22, 20][kind])


# ---------------------------------------------------------------- the catalogue and the sheets
def catalog():
    return {
        "broadleaf": [broadleaf(v, s) for s in range(3) for v in range(3)] + [broadleaf(v, s, True) for s in range(3)
                                                                             for v in range(3)],
        "bush": [bush(v, s) for s in range(2) for v in range(4)],
        "flowers": [flowers(v) for v in range(4)],
        "stump": [stump(v) for v in range(2)],
        "log": [log(v) for v in range(2)],
        "pine": [pine(v, s, w) for w in (False, True) for s in range(2) for v in range(3)],
        "saguaro": [saguaro(v) for v in range(4)],
        "barrel_cactus": [barrel_cactus(v) for v in range(3)],
        "shrub": [shrub(v) for v in range(3)],
        "tumbleweed": [tumbleweed(v) for v in range(2)],
        "bones": [bones(v) for v in range(3)],
        "desert_rock": [desert_rock(v) for v in range(3)],
        "palm": [palm(v, s) for s in range(2) for v in range(2)],
        "cypress": [cypress(v) for v in range(2)],
        "mangrove": [mangrove(v) for v in range(2)],
        "reeds": [reeds(v) for v in range(3)],
        "lilypads": [lilypads(v) for v in range(3)],
        "snag": [snag(v) for v in range(2)],
        "snowy_rock": [snowy_rock(v) for v in range(3)],
        "ice_spikes": [ice_spikes(v) for v in range(3)],
        "frozen_tree": [frozen_tree(v) for v in range(2)],
        "snowman": [snowman(v) for v in range(2)],
        "charred_tree": [charred_tree(v) for v in range(3)],
        "volcanic_rock": [volcanic_rock(v) for v in range(3)],
        "fumarole": [fumarole(v) for v in range(2)],
        "lava_rock": [lava_rock(v) for v in range(2)],
        "ribs": [ribs(v) for v in range(2)],
        "driftwood": [driftwood(v) for v in range(2)],
        "shells": [shells(v) for v in range(3)],
        "beach_rock": [beach_rock(v) for v in range(3)],
        "shipwreck": [shipwreck()],
        "fruit_tree": [fruit_tree(v) for v in range(3)],
        "scarecrow": [scarecrow(v) for v in range(3)],
        "sunflowers": [sunflowers(v) for v in range(2)],
        "corn_row": [corn_row(v) for v in range(3)],
        "pumpkins": [pumpkins(v) for v in range(2)],
        "rubble": [rubble(v, p) for p in RUBBLE for v in range(5)],
    }


SHEETS = [
    ("flora_temperate.png", "grass", lambda: [broadleaf(v, s) for s in range(3) for v in range(3)] +
     [broadleaf(v, s, True) for s in (1, 2) for v in range(3)] + [bush(v, s) for s in range(2) for v in range(4)] +
     [flowers(v) for v in range(4)] + [stump(0), stump(1), log(0), log(1)], 9),
    ("flora_pine.png", "grass", lambda: [pine(v, s) for s in range(2) for v in range(3)], 6),
    ("flora_desert.png", "desert", lambda: [saguaro(v) for v in range(4)] + [barrel_cactus(v) for v in range(3)] +
     [shrub(v) for v in range(3)] + [tumbleweed(v) for v in range(2)] + [bones(v) for v in range(3)] +
     [desert_rock(v) for v in range(3)] + [palm(v, s) for s in range(2) for v in range(2)], 7),
    ("flora_swamp.png", "swamp", lambda: [cypress(v) for v in range(2)] + [mangrove(v) for v in range(2)] +
     [reeds(v) for v in range(3)] + [lilypads(v) for v in range(3)] + [snag(v) for v in range(2)], 6),
    ("flora_snow.png", "snow", lambda: [pine(v, s, True) for s in range(2) for v in range(3)] +
     [snowy_rock(v) for v in range(3)] + [ice_spikes(v) for v in range(3)] + [frozen_tree(v) for v in range(2)] +
     [snowman(v) for v in range(2)], 6),
    ("flora_volcanic.png", "ash", lambda: [charred_tree(v) for v in range(3)] + [volcanic_rock(v) for v in range(3)] +
     [fumarole(v) for v in range(2)] + [lava_rock(v) for v in range(2)] + [ribs(v) for v in range(2)], 7),
    ("flora_coast.png", "sand", lambda: [driftwood(v) for v in range(2)] + [shells(v) for v in range(3)] +
     [beach_rock(v) for v in range(3)] + [palm(v, 0) for v in range(2)] + [shipwreck()], 6),
    ("flora_farm.png", "dirt", lambda: [fruit_tree(v) for v in range(3)] + [scarecrow(v) for v in range(3)] +
     [sunflowers(v) for v in range(2)] + [corn_row(v) for v in range(3)] + [pumpkins(v) for v in range(2)], 7),
    ("flora_rubble.png", "dirt", lambda: [rubble(v, p) for p in RUBBLE for v in range(5)], 5),
]


def main(only=None):
    os.makedirs(OUT, exist_ok=True)
    import time
    for name, bg, fn, per in SHEETS:
        if only and name not in only:
            continue
        t0 = time.time()
        sps = fn()
        t1 = time.time()
        size = sprite.sheet(sps, os.path.join(OUT, name), bg=bg, per_row=per)
        print(name, size, f"{(t1 - t0) / max(len(sps), 1) * 1000:.0f} ms/sprite")


if __name__ == "__main__":
    main(sys.argv[1:])
