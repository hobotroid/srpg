"""Redraw row 1 of assets/tileset.png (grass, forest, water) in the cartoon style of row 11 onward.

Cartoon pixel art: near-black outlines, flat fills with 2-3 tone cel shading, a muted palette and flat drop
shadows. Every tile keeps its grid position, meaning and edge shape:

    col 1      grass (tiles with itself)
    col 2      a clump of trees: canopy with grass margins, trunks along the bottom
    col 3-5    forest bottom edge, canopy over trunks (three variants that join each other)
    col 6      dense forest fill
    col 7      forest top edge (grass above)
    col 8, 9   a rounded hill of foliage, left and right halves
    col 10, 11 inverted point: forest bottom edge dipping to a point at their shared seam, trunks along it
    col 12, 13 forest fill with a small grass gap at their shared seam (12 right edge, 13 left edge)
    col 14     water (tiles with itself)

Columns 0, 15 (empty) and 16 (the castle) are left untouched, as is everything below row 1.

Seamless joins: grass, water and the leaf-blob lattice are periodic in 48 px, so every tile shares one
world-space texture. Each forest tile is drawn in the middle of a 3x3 context of the neighbours it is
meant to have, and only the middle is kept, so blobs that cross a seam are drawn identically on both sides.

usage: python tools/art/restyle_row1.py [in.png] [out.png]   (defaults: assets/tileset.png in place)
"""
import math
import sys

import numpy as np
from PIL import Image

T = 48

# ---- palette (muted, taken toward the row-11 sprites: the turtle's greens and browns) ----
K = (22, 26, 20)            # outline, near black like the sprites' lines
GRASS = (122, 170, 82)
GRASS_DK = (114, 162, 77)
GRASS_LT = (152, 194, 100)
GRASS_SH = (84, 122, 60)    # flat drop shadow on grass
LEAF_SH = (48, 96, 60)
LEAF = (72, 128, 72)
LEAF_LT = (112, 162, 86)
LEAF_HI = (156, 196, 108)
LEAF_LINE = (32, 62, 40)    # lines between blobs inside the canopy
UNDER = (36, 50, 34)        # the dark under the canopy
BARK_DK = (89, 62, 30)
BARK = (121, 79, 29)
BARK_LT = (171, 126, 72)
WATER_DK = (54, 100, 160)
WATER = (74, 130, 190)
WATER_LT = (124, 176, 220)
FOAM = (214, 236, 244)
WATER_LINE = (36, 70, 124)


def h(*v):
    """Deterministic hash of ints to [0, 1)."""
    x = 2166136261
    for n in v:
        x = ((x ^ (n & 0xFFFFFFFF)) * 16777619) & 0xFFFFFFFF
    x ^= x >> 13
    x = (x * 0x5BD1E995) & 0xFFFFFFFF
    x ^= x >> 15
    return x / 2**32


def canvas(w, h_, c):
    a = np.zeros((h_, w, 3), np.uint8)
    a[:] = c
    return a


# ---------------------------------------------------------------- grass
def grass_world(w, hgt):
    """Periodic (48 px) grass: flat base, a few soft darker patches, little tufts with a light tip."""
    img = canvas(w, hgt, GRASS)
    # soft patches: unions of circles, periodic
    patches = [(10, 34, 6), (15, 31, 5), (37, 11, 5), (33, 8, 4)]
    tufts = []
    for i in range(14):
        tufts.append((int(h(i, 1) * 48), int(h(i, 2) * 48), int(h(i, 3) * 3)))
    ys, xs = np.mgrid[0:hgt, 0:w]
    for px, py, r in patches:
        for ox in (-48, 0, 48, 96, 144):
            for oy in (-48, 0, 48, 96, 144):
                m = (xs - px - ox) ** 2 + (ys - py - oy) ** 2 <= r * r
                img[m] = GRASS_DK
    for tx, ty, kind in tufts:
        for ox in range(-48, w + 48, 48):
            for oy in range(-48, hgt + 48, 48):
                x, y = tx + ox, ty + oy
                # a "v" tuft: two dark blades, light tip on one
                pts_dk = [(x, y), (x - 1, y - 1), (x + 2, y), (x + 3, y - 1)]
                if kind == 1:
                    pts_dk += [(x + 1, y - 2)]
                pts_lt = [(x - 1, y - 2)] if kind != 2 else [(x + 3, y - 2)]
                for (a, b), col in [(p, (70, 118, 52)) for p in pts_dk] + [(p, GRASS_LT) for p in pts_lt]:
                    if 0 <= a < w and 0 <= b < hgt:
                        img[b, a] = col
    return img


# ---------------------------------------------------------------- water
def water_world(w, hgt):
    img = canvas(w, hgt, WATER)
    ys, xs = np.mgrid[0:hgt, 0:w]
    # flat darker bands that sway (period 48 both ways)
    phase = ys + 3.0 * np.sin(2 * math.pi * xs / 48.0) + 2.0 * np.sin(2 * math.pi * 2 * xs / 48.0 + 1.0)
    band = np.mod(phase, 16.0)
    img[(band >= 10) & (band < 13)] = WATER_DK
    # wave crests: little arcs, foam on top, a dark line under, on a periodic staggered lattice
    crests = []
    for r in range(3):
        for c in range(2):
            cx = c * 24 + (12 if r % 2 else 0) + int(h(r, c, 7) * 6)
            cy = r * 16 + 6 + int(h(r, c, 8) * 3)
            crests.append((cx, cy, 5 + int(h(r, c, 9) * 3)))
    for cx, cy, half in crests:
        for ox in range(-48, w + 48, 48):
            for oy in range(-48, hgt + 48, 48):
                for dx in range(-half, half + 1):
                    t = dx / half
                    y = cy + oy + int(round(1.6 * t * t))      # arc: ends lower than the middle
                    x = cx + ox + dx
                    for (a, b, col) in ((x, y, FOAM), (x, y + 1, WATER_LINE)):
                        if 0 <= a < w and 0 <= b < hgt:
                            img[b, a] = col
                    if abs(dx) < half - 1 and 0 <= x < w and 0 <= y - 1 < hgt:
                        img[y - 1, x] = WATER_LT
    return img


# ---------------------------------------------------------------- forest
# Leaf blobs: a periodic lattice. Row k at y = 8k, four per row, odd rows shifted half a step.
BLOBS = []
for k in range(6):
    for j in range(4):
        bx = j * 12 + (6 if k % 2 else 0) + int(round((h(k, j, 1) - 0.5) * 4))
        by = k * 8 + int(round((h(k, j, 2) - 0.5) * 3))
        r = 8 + (1 if h(k, j, 3) > 0.5 else 0) + (1 if h(k, j, 4) > 0.85 else 0)
        BLOBS.append((bx, by, r))

G, F = "G", "F"


def shape(tid):
    """Blob-centre predicate for a tile id in local px, or None for grass."""
    if tid == G:
        return None
    if tid == F:
        return lambda x, y: True
    if tid == 2:      # clump
        return lambda x, y: 10 <= x <= 37 and 10 <= y <= 26
    if tid in (3, 4, 5):
        return lambda x, y: y <= 25
    if tid == 7:      # top edge
        return lambda x, y: y >= 10
    if tid == 8:      # hill, left half: the peak is at the right edge
        return lambda x, y: y >= 14 + 0.018 * (48 - x) ** 2
    if tid == 9:
        return lambda x, y: y >= 14 + 0.018 * x ** 2
    if tid == 10:     # inverted point, left half: the canopy dips toward the right edge
        return lambda x, y: y <= 6 + 0.5 * x
    if tid == 11:
        return lambda x, y: y <= 6 + 0.5 * (48 - x)
    if tid == 12:     # gap at the right edge, mid height
        return lambda x, y: ((x - 49) / 7.0) ** 2 + ((y - 24) / 16.0) ** 2 > 1
    if tid == 13:
        return lambda x, y: ((x + 1) / 7.0) ** 2 + ((y - 24) / 16.0) ** 2 > 1
    raise ValueError(tid)


# The 3x3 neighbourhood each forest tile is drawn in (row-major, middle = the tile).
CONTEXT = {
    2: [[2, 2, 2], [2, 2, 2], [2, 2, 2]],
    3: [[F, F, F], [5, 3, 4], [G, G, G]],
    4: [[F, F, F], [3, 4, 5], [G, G, G]],
    5: [[F, F, F], [4, 5, 3], [G, G, G]],
    6: [[F, F, F], [F, F, F], [F, F, F]],
    7: [[G, G, G], [7, 7, 7], [F, F, F]],
    8: [[G, G, G], [G, 8, 9], [F, F, F]],
    9: [[G, G, G], [8, 9, G], [F, F, F]],
    10: [[F, F, F], [4, 10, 11], [G, G, G]],
    11: [[F, F, F], [10, 11, 4], [G, G, G]],
    12: [[F, F, F], [F, 12, 13], [F, F, F]],
    13: [[F, F, F], [12, 13, F], [F, F, F]],
}
TRUNKED = {2, 3, 4, 5, 10, 11}
# tile id -> (cx, cy, rx, ry) of a grass hole in local px
CUT = {12: (48, 24, 5.5, 15), 13: (0, 24, 5.5, 15)}


def draw_blob(img, owner, cx, cy, r, ysz, xsz):
    x0, x1 = max(0, cx - r - 1), min(xsz, cx + r + 2)
    y0, y1 = max(0, cy - r - 1), min(ysz, cy + r + 2)
    if x0 >= x1 or y0 >= y1:
        return
    ys, xs = np.mgrid[y0:y1, x0:x1]
    d2 = (xs - cx) ** 2 + (ys - cy) ** 2
    disc = d2 <= r * r + r * 0.6
    inner = d2 <= (r - 1) ** 2 + (r - 1) * 0.6
    # cel shading by offset discs: light crescent upper-left, shadow crescent lower-right
    not_lit = (xs - cx - 3) ** 2 + (ys - cy - 3) ** 2 <= (r - 1) ** 2
    shaded = ~((xs - cx + 2) ** 2 + (ys - cy + 3) ** 2 <= (r - 1) ** 2)
    hi = (xs - cx + r * 0.42) ** 2 + (ys - cy + r * 0.45) ** 2 <= 2.2
    sub = img[y0:y1, x0:x1]
    own = owner[y0:y1, x0:x1]
    sub[disc] = LEAF_LINE
    sub[inner] = LEAF
    sub[inner & ~not_lit] = LEAF_LT
    sub[inner & shaded] = LEAF_SH
    sub[inner & hi] = LEAF_HI
    own[disc] = 1


def forest_tile(tid, grass, prev_variant=0):
    W = 3 * T
    img = grass.copy()
    owner = np.zeros((W, W), np.uint8)
    ctx = CONTEXT[tid]
    # centres from every cell's lattice, kept by that cell's shape; draw top to bottom
    blobs = []
    for cy_ in range(3):
        for cx_ in range(3):
            f = shape(ctx[cy_][cx_])
            if f is None:
                continue
            for bx, by, r in BLOBS:
                for ox in (-T, 0, T):          # lattice blobs near the cell edge, from the wrapped lattice
                    for oy in (-T, 0, T):
                        lx, ly = bx + ox, by + oy
                        if 0 <= lx < T and 0 <= ly < T and f(lx, ly):
                            blobs.append((ly + cy_ * T, lx + cx_ * T, r))
    blobs = sorted(set(blobs))
    # first pass: canopy mask, to find each column's canopy bottom for trunks
    mask = np.zeros((W, W), np.uint8)
    tmp = img.copy()
    for by, bx, r in blobs:
        draw_blob(tmp, mask, bx, by, r, W, W)

    tile_mask = mask[T:2 * T, T:2 * T]
    out = img[T:2 * T, T:2 * T].copy()

    if tid in TRUNKED:
        cols = [x for x in range(T) if tile_mask[:, x].any()]
        bottom = {x: int(np.nonzero(tile_mask[:, x])[0].max()) for x in cols}
        ground = {x: min(45, bottom[x] + 11) for x in cols}
        # flat drop shadow on the grass under the trees, offset right
        for x in range(T):
            src = [s for s in (x - 2, x - 1, x) if s in ground]
            if not src:
                continue
            g = ground[src[-1]]
            for y in range(g - 2, min(T, g + 3)):
                out[y, x] = GRASS_SH
        # dark under-canopy, then trunks in front of it
        for x in cols:
            if x in (cols[0], cols[-1]):
                continue
            for y in range(bottom[x] - 4, ground[x] - 1):
                out[y, x] = UNDER
        n = 0
        x = cols[0] + 3 + int(h(tid, 99) * 3)
        while x <= cols[-1] - 4:
            wdt = 5 + (1 if h(tid, n, 5) > 0.5 else 0)
            mid = min(range(x, x + wdt), key=lambda c: ground.get(c, 99))
            base = ground.get(mid, 45) + int(h(tid, n, 6) * 2)
            top = bottom.get(mid, 30) - 6
            for y in range(top, min(T, base + 1)):
                flare = 1 if y >= base - 1 else 0
                xa, xb = x - flare, x + wdt - 1 + flare
                for xx in range(xa, xb + 1):
                    if not (0 <= xx < T):
                        continue
                    if xx in (xa, xb) or y == base:
                        out[y, xx] = K
                    elif xx == xa + 1:
                        out[y, xx] = BARK_LT
                    elif xx == xb - 1:
                        out[y, xx] = BARK_DK
                    else:
                        out[y, xx] = BARK
            x += wdt + 1 + int(h(tid, n, 7) * 3)
            n += 1

    # second pass: the canopy over everything
    canopy = img.copy()
    m2 = np.zeros((W, W), np.uint8)
    for by, bx, r in blobs:
        draw_blob(canopy, m2, bx, by, r, W, W)
    # silhouette outline against grass: near black
    full = m2.astype(bool)
    # cut-outs (the 12/13 grass gap): canopy cleared inside an ellipse centred on their shared seam
    for cy_ in range(3):
        for cx_ in range(3):
            c = CUT.get(ctx[cy_][cx_])
            if c:
                ys, xs = np.mgrid[0:T, 0:T]
                hole = ((xs - c[0]) / c[2]) ** 2 + ((ys - c[1]) / c[3]) ** 2 <= 1
                full[cy_ * T:(cy_ + 1) * T, cx_ * T:(cx_ + 1) * T] &= ~hole
    edge = full & ~(np.roll(full, 1, 0) & np.roll(full, -1, 0) & np.roll(full, 1, 1) & np.roll(full, -1, 1))
    canopy[edge] = K
    cm = full[T:2 * T, T:2 * T]
    out[cm] = canopy[T:2 * T, T:2 * T][cm]
    return out


def build(sheet):
    a = np.array(sheet.convert("RGBA"))
    W = 3 * T
    grass = grass_world(W, W)
    water = water_world(T, T)
    tiles = {1: grass[T:2 * T, T:2 * T], 14: water}
    for tid in CONTEXT:
        tiles[tid] = forest_tile(tid, grass)
    tiles[6] = forest_tile(6, grass)
    for tid, rgb in tiles.items():
        a[0:T, tid * T:(tid + 1) * T, :3] = rgb
        a[0:T, tid * T:(tid + 1) * T, 3] = 255
    return Image.fromarray(a, "RGBA")


if __name__ == "__main__":
    src = sys.argv[1] if len(sys.argv) > 1 else "assets/tileset.png"
    dst = sys.argv[2] if len(sys.argv) > 2 else src
    build(Image.open(src)).save(dst)
