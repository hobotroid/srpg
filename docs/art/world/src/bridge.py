"""A stone arch bridge kit at the game's scale. The bridge runs east-west across a gorge; it is drawn as one layer
whose every part sits on the 48 px grid and repeats with the arches, so it cuts into a small set of tiles that build
bridges of any length: an end on solid ground, an abutment pier against the gorge wall, arches four tiles wide, piers
two tiles wide (dry, or standing in the river with a cutwater), lamp posts over the piers and end posts at the ends.

Layer rows (11 tiles): 0-1 lamps and end posts over the north parapet, 1.5-2.25 the north parapet, 2.25-4.25 the
deck you walk on, 4.25-5 the south parapet, 5-10 the bridge's south face (arches and piers, five tiles down to the
gorge floor), 10-11 the piers' feet in the river.
"""
import math
import sys

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, ".")
import ow
from ow import T, h, mix, over
import mtn

STONE = dict(fill=(228, 220, 208), light=(241, 236, 227), shade=(214, 204, 192), dark=(196, 185, 174),
             line=(170, 158, 148), deep=(132, 122, 120), coping=(244, 240, 233))
PAVE = dict(fill=(222, 215, 203), light=(231, 226, 216), shade=(214, 206, 193), line=(199, 190, 177))
GLASS = (250, 234, 180)
SHADOW = mtn.SHADOW
FOAM = mtn.WATER["foam"]
FOAM_LINE = mtn.WATER["foam_line"]

# layer y (px) of each part
POST_N, COPE_N, FACE_N = 80, 72, 84            # north parapet: coping top 72-84, face 84-108
DECK0, DECK1 = 108, 204
COPE_S, FACE_S = 204, 216                      # south parapet: coping top 204-216, face 216-240
FACE0, FLOOR = 240, 480                        # the south face, down to the gorge floor
CROWN, R, RING = 280, 96, 14                   # the arches: intrados top, radius, ring thickness
SPRING = CROWN + R
UNDER = 336                                    # from here down, the arch shows the floor under the bridge


def stones(X, Y, pal, sw, ch, seed):
    """Coursed blocks: sw x ch px, every other course offset by half a block, the pattern repeating every 288 px
    across (so it repeats with the arches) and every 48 px down."""
    k = Y // ch
    off = (k % 2) * (sw // 2)
    j = (X + off) // sw
    tab = np.array([[h(seed, a, b) for b in range(4)] for a in range(12)])
    v = tab[j % 12, k % 4]
    out = np.empty(X.shape + (3,), np.uint8)
    out[:] = pal["fill"]
    out[v < 0.16] = pal["shade"]
    out[v > 0.93] = pal["light"]
    yy, xx = Y % ch, (X + off) % sw
    out[(yy == 0) & (v > 0.5)] = mix(pal["fill"], pal["light"], 0.6)
    out[(yy == ch - 1) | (xx == sw - 1)] = pal["line"]
    return out


def flags(X, Y, y0, seed):
    """Flagstones seen from above: 48 x 24 slabs, every other row offset by half a slab, faint joints."""
    k = (Y - y0) // 24
    off = (k % 2) * 24
    j = (X + off) // 48
    tab = np.array([[h(seed, a, b) for b in range(4)] for a in range(6)])
    v = tab[j % 6, k % 4]
    out = np.empty(X.shape + (3,), np.uint8)
    out[:] = PAVE["fill"]
    out[v < 0.2] = PAVE["shade"]
    out[v > 0.85] = PAVE["light"]
    yy, xx = (Y - y0) % 24, (X + off) % 48
    out[(yy == 23) | (xx == 47)] = PAVE["line"]
    out[(yy == 0) & (xx < 47)] = mix(PAVE["fill"], PAVE["light"], 0.7)
    # a few chips and cracks
    chip = (np.vectorize(lambda a, b: h(seed + 1, a, b))(j % 6, k % 4) < 0.35) & (xx == 30 + (k % 3) * 4) & \
        (yy >= 8) & (yy < 12)
    out[chip] = PAVE["line"]
    return out


def polymask(shape, pts):
    im = Image.new("L", (shape[1], shape[0]), 0)
    ImageDraw.Draw(im).polygon(pts, fill=255)
    return np.array(im) > 0


def put(img, mask, rgb, a=255):
    img[mask, :3] = rgb
    img[mask, 3] = a


def blend(img, mask, rgb, a):
    layer = np.zeros_like(img)
    layer[mask, :3] = rgb
    layer[mask, 3] = a
    img[:] = over(img, layer)


def box(X, Y, x0, x1, y0, y1):
    return (X >= x0) & (X < x1) & (Y >= y0) & (Y < y1)


def outline(m):
    return m & ~ow.erode(m)


def lamp(img, X, Y, cx, base):
    """A lamp post standing on a parapet's coping: a block, a shaft, a lantern with a little roof."""
    b = box(X, Y, cx - 8, cx + 8, base - 5, base)
    put(img, b, STONE["shade"])
    put(img, outline(b), STONE["line"])
    s = box(X, Y, cx - 4, cx + 4, base - 27, base - 5)
    put(img, s, STONE["fill"])
    put(img, s & (X == cx - 3), STONE["light"])
    put(img, s & (X >= cx + 2), STONE["shade"])
    put(img, outline(s), STONE["line"])
    lt = box(X, Y, cx - 6, cx + 6, base - 39, base - 27)
    put(img, lt, GLASS)
    put(img, lt & (X >= cx + 2), mix(GLASS, (230, 200, 150), 0.5))
    put(img, outline(lt) | (lt & (X == cx)), STONE["deep"])
    roof = polymask(img.shape[:2], [(cx - 8, base - 39), (cx + 7, base - 39), (cx + 2, base - 45), (cx - 3, base - 45)])
    put(img, roof, STONE["dark"])
    put(img, outline(roof), STONE["deep"])
    put(img, box(X, Y, cx - 1, cx + 1, base - 48, base - 45), STONE["deep"])


def end_post(img, X, Y, cx, base):
    """A tall square post with a cap and a ball, where the parapet ends."""
    b = box(X, Y, cx - 11, cx + 11, base - 40, base)
    put(img, b, STONE["fill"])
    put(img, b & (X < cx - 8), STONE["light"])
    put(img, b & (X >= cx + 7), STONE["shade"])
    put(img, b & ((Y - (base - 40)) % 12 == 11), STONE["line"])
    put(img, outline(b), STONE["line"])
    cap = box(X, Y, cx - 13, cx + 13, base - 46, base - 40)
    put(img, cap, STONE["coping"])
    put(img, cap & (Y == base - 41), STONE["shade"])
    put(img, outline(cap), STONE["line"])
    ball = np.hypot(X + 0.5 - cx, Y + 0.5 - (base - 52)) <= 6.5
    put(img, ball, STONE["fill"])
    put(img, ball & (np.hypot(X + 0.5 - (cx - 2), Y + 0.5 - (base - 54)) <= 2.5), STONE["coping"])
    put(img, ball & (X + 0.5 - cx + Y + 0.5 - (base - 52) > 4), STONE["shade"])
    put(img, outline(ball), STONE["line"])


def parapet(img, X, Y, x0, x1, cope, face):
    """A parapet: its coping seen from above (12 px), then its face (24 px)."""
    c = box(X, Y, x0, x1, cope, cope + 12)
    put(img, c, STONE["coping"])
    put(img, c & ((X % 48) == 47), STONE["shade"])
    put(img, c & (Y == cope + 11), STONE["light"])
    f = box(X, Y, x0, x1, face, face + 24)
    st = stones(X, Y, STONE, 24, 12, 920)
    img[f, :3] = st[f]
    img[f, 3] = 255
    put(img, f & (Y == face), STONE["line"])
    put(img, f & (Y == face + 1), STONE["shade"])
    put(img, (c | f) & ((X == x0) | (X == x1 - 1)), STONE["line"])
    put(img, box(X, Y, x0, x1, cope, cope + 1), STONE["line"])


def ivy(img, x0, x1, y0, seed):
    """Ivy hanging from the string course."""
    pal = mtn.ROUND
    for i, x in enumerate(range(x0, x1, 5)):
        ln = int(10 + h(seed, i) * 46 * math.sin(math.pi * (x - x0) / max(x1 - x0, 1)) ** 0.6)
        for k, y in enumerate(range(y0, y0 + ln, 4)):
            cx = x + int((h(seed, i, k) - 0.5) * 4)
            ys, xs = np.mgrid[y - 4:y + 5, cx - 4:cx + 5]
            m = np.hypot(xs - cx, ys - y) <= 2.6
            ok = (ys >= 0) & (ys < img.shape[0]) & (xs >= 0) & (xs < img.shape[1])
            yy, xx = ys[m & ok], xs[m & ok]
            img[yy, xx, :3] = pal["fill"] if (i + k) % 3 else pal["shade"]
            img[yy, xx, 3] = 255
            if 0 <= y + 2 < img.shape[0] and 0 <= cx < img.shape[1]:
                img[y + 2, cx, :3] = pal["line"]


def stone_bridge(n=4, wet=(), ivy_on=()):
    """A bridge of n arches: 6n + 2 tiles long, 11 tall. wet: the piers (0..n-2) that stand in the river."""
    cols = 6 * n + 2
    Wp, Hp = cols * T, 11 * T
    img = np.zeros((Hp, Wp, 4), np.uint8)
    Y, X = np.mgrid[0:Hp, 0:Wp]
    face_x0, face_x1 = T, Wp - T
    arches = [96 + 288 * k for k in range(n)]
    piers = [(288 + 288 * k, 384 + 288 * k) for k in range(n - 1)]
    abuts = [(T, 2 * T), (Wp - 2 * T, Wp - T)]

    # the south face: one stone wall from the deck down to the floor
    F = box(X, Y, face_x0, face_x1, FACE0, FLOOR)
    st = stones(X, Y, STONE, 24, 12, 910)
    img[F, :3] = st[F]
    img[F, 3] = 255
    # quoins down the piers' edges, and the imposts the arches spring from
    for (a, b) in piers + abuts:
        for k in range((FACE0 + 6) // 12, FLOOR // 12):
            y0 = k * 12
            ln = 20 if k % 2 else 12
            for (qa, qb, side) in ((a, a + ln, a > T), (b - ln, b, b < Wp - T)):
                if not side:
                    continue
                q = box(X, Y, qa, qb, y0, y0 + 12)
                put(img, q, STONE["light"])
                put(img, q & ((Y == y0 + 11) | (X == qb - 1) | (X == qa)), STONE["line"])
        imp = box(X, Y, a, b, SPRING - 7, SPRING)
        put(img, imp, STONE["coping"])
        put(img, imp & (Y == SPRING - 1), STONE["line"])
        put(img, imp & (Y == SPRING - 7), STONE["line"])
        put(img, box(X, Y, a, b, SPRING, SPRING + 2), STONE["shade"])
    # the arches
    for a in arches:
        acx = a + R
        dx, dy = X + 0.5 - acx, Y + 0.5 - SPRING
        r = np.hypot(dx, dy)
        th = np.arctan2(-dy, dx)
        upper = dy <= 0
        opening = ((r < R) & upper) | ((np.abs(dx) < R) & ~upper & (Y < FLOOR))
        step = math.pi / 19
        idx = np.floor(th / step)
        joint = ((th - idx * step) * r < 1.1)
        ring = (r >= R) & (r < R + RING) & upper
        key = (idx == 9) & (r >= R) & (r < R + RING + 7) & upper
        put(img, ring, STONE["fill"])
        put(img, ring & (r < R + 2), STONE["light"])
        put(img, key, STONE["coping"])
        put(img, (ring | key) & joint, STONE["line"])
        put(img, outline(ring | key) & ~(r < R + 0.8), STONE["line"])
        soffit = (r >= R - 9) & (r < R) & upper
        put(img, soffit, STONE["dark"])
        put(img, soffit & joint, STONE["line"])
        put(img, soffit & (r >= R - 1), STONE["deep"])
        hole = opening & ~soffit
        img[hole, :3] = SHADOW
        img[hole, 3] = 92
        img[hole & (r < R - 9) & (r >= R - 17) & upper, 3] = 120
    # the string course under the south parapet
    sc = box(X, Y, face_x0 - 4, face_x1 + 4, FACE0, FACE0 + 6)
    put(img, sc, STONE["coping"])
    put(img, sc & (Y == FACE0), STONE["light"])
    put(img, sc & (Y == FACE0 + 5), STONE["line"])
    put(img, sc & ((X == face_x0 - 4) | (X == face_x1 + 3)), STONE["line"])
    blend(img, box(X, Y, face_x0, face_x1, FACE0 + 6, FACE0 + 8) & (img[..., 3] == 255), SHADOW, 60)
    # where the face meets the gorge walls
    put(img, box(X, Y, face_x0, face_x0 + 1, FACE0 + 6, FLOOR), STONE["deep"])
    put(img, box(X, Y, face_x1 - 1, face_x1, FACE0 + 6, FLOOR), STONE["deep"])
    # the piers' feet
    for i, (a, b) in enumerate(piers):
        cx = (a + b) // 2
        if i in wet:
            top = polymask(img.shape[:2], [(a, 450), (b - 1, 450), (cx, 479)])
            left = polymask(img.shape[:2], [(a, 450), (cx, 479), (cx, 509), (a, 480)])
            right = polymask(img.shape[:2], [(cx, 479), (b - 1, 450), (b - 1, 480), (cx, 509)])
            put(img, left, STONE["fill"])
            put(img, left & ((Y - 450 - (X - a) * 29 / 48) % 12 < 1), STONE["line"])
            put(img, right, STONE["shade"])
            put(img, right & ((Y - 479 + (X - cx) * 29 / 48) % 12 < 1), STONE["line"])
            put(img, top, STONE["light"])
            put(img, outline(top) | outline(left) | outline(right), STONE["line"])
            put(img, box(X, Y, cx, cx + 1, 479, 509), STONE["line"])
            fo = np.zeros(img.shape[:2], bool)
            for t in np.linspace(0, 1, 9):
                for (p0, p1) in (((a - 3, 482), (cx, 512)), ((cx, 512), (b + 2, 482))):
                    fx = p0[0] + (p1[0] - p0[0]) * t
                    fy = p0[1] + (p1[1] - p0[1]) * t
                    fo |= np.hypot(X + 0.5 - fx, Y + 0.5 - fy) <= 3.2 + 1.2 * ((t * 8) % 2)
            for s in (-1, 1):
                for k in range(6):
                    fx = cx + s * (6 + k * 7)
                    fy = 512 + k * 3
                    fo |= np.hypot((X + 0.5 - fx) / 2.2, Y + 0.5 - fy) <= 1.3
            for (fx0, fx1) in ((a - 14, a - 4), (b + 3, b + 13)):
                fo |= box(X, Y, fx0, fx1, 487, 488)
            fo &= ~(left | right | top)
            put(img, fo, FOAM)
            put(img, fo & ~np.roll(fo, -1, 0) & (Y > 486), FOAM_LINE)
        else:
            pl = box(X, Y, a - 4, b + 4, 468, FLOOR)
            put(img, pl, STONE["shade"])
            put(img, pl & (Y < 472), STONE["coping"])
            put(img, outline(pl), STONE["line"])
            blend(img, box(X, Y, a - 2, b + 3, FLOOR, FLOOR + 5), SHADOW, 60)
    for i in ivy_on:
        a, b = piers[i]
        ivy(img, a - 30, b + 30, FACE0 + 6, 960 + i)
    # the deck, its parapets, and the lamps
    d = box(X, Y, 0, Wp, DECK0, DECK1)
    pv = flags(X, Y, DECK0, 930)
    img[d, :3] = pv[d]
    img[d, 3] = 255
    put(img, d & ((X == 0) | (X == Wp - 1)), PAVE["line"])
    blend(img, box(X, Y, 24, Wp - 24, DECK0, DECK0 + 8), SHADOW, 46)
    parapet(img, X, Y, 24, Wp - 24, COPE_N, FACE_N)
    parapet(img, X, Y, 24, Wp - 24, COPE_S, FACE_S)
    for (a, b) in piers:
        lamp(img, X, Y, (a + b) // 2, POST_N)
        lamp(img, X, Y, (a + b) // 2, COPE_S + 8)
    for cx in (24, Wp - 24):
        end_post(img, X, Y, cx, POST_N)
        end_post(img, X, Y, cx, COPE_S + 8)
    return img


def tiles_of(img):
    """The layer's non-empty 48 px tiles, as {bytes: (tile, first (col, row))}."""
    out = {}
    for r in range(img.shape[0] // T):
        for c in range(img.shape[1] // T):
            t = img[r * T:(r + 1) * T, c * T:(c + 1) * T]
            if t[..., 3].any():
                out.setdefault(t.tobytes(), (t, (c, r)))
    return out
