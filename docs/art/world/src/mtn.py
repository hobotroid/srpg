"""Mountain kit (samples), at the game's own scale: one tile is one character. Cliffs in 3/4 view, after the moon's
plateaus (a wavy 1 px rim, a face of vertical lines, a soft shadow at the foot), put together the way FF6 and Zelda
build mountains.

A map gives every cell a level. Level k's region is every cell at level k or higher. In each region, a cell whose
south neighbour is lower is the region's face: the cliff wall, one cell tall. Faces of consecutive levels that sit
on top of each other make one tall face. Every other cell of the region is its top: the terrace's ground, with a rim
where it ends to the north, east or west. Pieces are drawn on a clear background and stacked level by level, so any
terrace stands on any other. Stairs, ladders, caves and waterfalls are face pieces. Ground (grass, dirt roads, water,
forest...) is painted per level with corner pieces. Bridges, trees and buildings are multi-tile things.
"""
import functools
import math

import numpy as np

import ow
from ow import (T, XS, YS, TERRAINS, blank, ellipse, erode, h, mix, over, paint, poly, scatter, shift, stipple,
                terrain)


# ---------------------------------------------------------------- more ground
def f_scree(t, img, v):
    img[stipple(600 + v, 0.03)] = t.detail
    for i, (x, y) in enumerate(scatter(601 + v * 5, 9, 3, 7)):
        w = 2 + int(h(602, v, i) * 2)
        img[y, x:x + w] = t.kw["stone"]
        img[y + 1, x:x + w] = t.line
        img[y - 1, x:x + w - 1] = t.light


terrain("scree", (210, 204, 214), (194, 188, 200), (162, 156, 176), f_scree, "line", amp=0.26,
        stone=(226, 222, 230))
terrain("pebbles", (222, 214, 196), (206, 196, 176), (176, 164, 146), f_scree, "soft", amp=0.26,
        stone=(236, 230, 216))

NP = 3          # forests and crags repeat every three tiles each way


def composite(img, mask, rgb, a):
    """Lays rgb at alpha a over img where mask is set."""
    layer = np.zeros_like(img)
    layer[mask, :3] = rgb
    layer[mask, 3] = a
    img[:] = over(img, layer)


CRAG = dict(fill=(208, 200, 214), shade=(190, 182, 198), hi=(226, 222, 232), line=(150, 142, 164),
            gap=(166, 158, 178))
CRAG_SNOW = dict(fill=(236, 240, 247), shade=(212, 220, 234), hi=(252, 253, 255), line=(156, 164, 190),
                 gap=(178, 186, 206))
ROUND = dict(fill=(172, 206, 160), shade=(152, 188, 144), hi=(196, 224, 182), line=(118, 156, 120),
             gap=(134, 170, 130), trunk=(206, 182, 160), trunk_dark=(170, 144, 124))
PINEW = dict(fill=(150, 190, 176), shade=(134, 176, 164), hi=(172, 206, 192), line=(100, 140, 132),
             gap=(116, 154, 146), trunk=(196, 172, 156), trunk_dark=(160, 134, 118), snow=(250, 251, 254),
             snow_line=(190, 204, 224))


def crown_shape(xs, ys, cx, cy, r, s):
    """A round crown: a main ball with three bumps on top."""
    parts = [(cx, cy, r)]
    for k, ang in enumerate((-150, -95, -35)):
        a = math.radians(ang + (s - 0.5) * 30)
        rr = r * (0.48 + 0.1 * ((k + int(s * 7)) % 2))
        parts.append((cx + math.cos(a) * r * 0.62, cy + math.sin(a) * r * 0.62, rr))
    M = np.zeros(xs.shape, bool)
    for (px, py, pr) in parts:
        M |= np.hypot(xs - px, ys - py) <= pr
    return M


def grid(img):
    n = img.shape[0]
    ys, xs = np.mgrid[0:n, 0:n] + 0.5
    return xs, ys


def draw_round(img, cx, cy, s, sp, key):
    """A broadleaf tree, its crown centred on (cx, cy): shadow, trunk, crown."""
    pal = sp["pal"]
    xs, ys = grid(img)
    r = 26 + 7 * s
    fy = cy + r + 9
    composite(img, ((xs - cx) / 15) ** 2 + ((ys - fy) / 4) ** 2 <= 1, (80, 104, 92), 70)
    trunk = (np.abs(xs - cx) <= 4) & (ys >= cy + r * 0.5) & (ys <= fy)
    paint(img, trunk, pal["trunk"])
    paint(img, trunk & (xs > cx + 1), pal["trunk_dark"])
    paint(img, trunk & ~erode(trunk), WOOD["line"])
    D = crown_shape(xs, ys, cx, cy, r, s)
    paint(img, D, pal["fill"])
    paint(img, D & ((xs - cx) * 0.7 + (ys - cy) * 0.7 > r * 0.25), pal["shade"])
    paint(img, D & (np.hypot(xs - (cx - r * 0.38), ys - (cy - r * 0.5)) <= r * 0.32), pal["hi"])
    for k in range(3):
        ax = cx + (h(700, *key, k, 1) - 0.5) * r
        ay = cy + (h(700, *key, k, 2) - 0.3) * r * 0.8
        ar = r * (0.2 + 0.08 * h(700, *key, k, 3))
        arc = D & (np.abs(np.hypot(xs - ax, ys - ay) - ar) < 0.6) & (ys > ay + ar * 0.2)
        paint(img, arc, pal["line"] if k == 0 else pal["shade"])
    paint(img, D & ~erode(D), pal["line"])


def draw_pine(img, cx, cy, s, sp, key):
    """A pine, its tip 44 px above (cx, cy): shadow, trunk, three tiers."""
    pal = sp["pal"]
    snowy = sp.get("snowy", False)
    xs, ys = grid(img)
    ht = 76 + 6 * s
    hw = 23 + 5 * s
    tip = cy - 44
    base = tip + ht
    fy = base + 6
    composite(img, ((xs - cx) / 16) ** 2 + ((ys - fy) / 4) ** 2 <= 1, (70, 96, 96), 70)
    trunk = (np.abs(xs - cx) <= 3) & (ys >= base - 6) & (ys <= fy)
    paint(img, trunk, pal["trunk"])
    paint(img, trunk & (xs > cx), pal["trunk_dark"])
    paint(img, trunk & ~erode(trunk), WOOD["line"])
    tiers = ((0.0, 0.42, 0.62), (0.26, 0.72, 0.84), (0.55, 1.0, 1.0))
    masks = []
    for (a, b, w) in tiers:
        ta, tb = tip + ht * a, tip + ht * b
        f = (ys - ta) / (tb - ta)
        masks.append(((f >= 0) & (f <= 1) & (np.abs(xs - cx) <= hw * w * f + 0.5), f))
    D = masks[0][0] | masks[1][0] | masks[2][0]
    paint(img, D, pal["fill"])
    paint(img, D & (xs > cx + 0.5), pal["shade"])
    paint(img, D & (xs <= cx - 0.5) & (xs > cx - 4) & (ys > tip + 3), pal["hi"])
    for tier, f in masks:
        paint(img, tier & (f > 0.92), pal["line"])
        if snowy:
            cap = tier & (f <= 0.45)
            paint(img, cap, pal["snow"])
            paint(img, cap & (xs > cx + 0.5) & (f > 0.22), mix(pal["snow"], pal["snow_line"], 0.4))
    paint(img, D & ~erode(D), pal["line"])


def draw_lump(img, cx, cy, s, sp, key):
    """A rounded rock."""
    pal = sp["pal"]
    xs, ys = grid(img)
    rx = 13 + 8 * s
    ry = rx * 0.78
    composite(img, ((xs - cx - 2) / (rx + 1)) ** 2 + ((ys - cy - ry * 0.7) / (ry * 0.5)) ** 2 <= 1, SHADOW, 60)
    q = ((xs - cx) / rx) ** 2 + ((ys - cy) / ry) ** 2
    D = q <= 1
    paint(img, D, pal["fill"])
    paint(img, D & ((xs - cx) / rx + (ys - cy) / ry > 0.55), pal["shade"])
    paint(img, D & (((xs - (cx - rx * 0.35)) / (rx * 0.42)) ** 2 + ((ys - (cy - ry * 0.4)) / (ry * 0.36)) ** 2
                    <= 1), pal["hi"])
    paint(img, D & (np.abs((xs - cx) - (ys - cy) * 0.6 - rx * 0.1) < 0.6) & (ys > cy) & (q < 0.7), pal["shade"])
    paint(img, D & ~erode(D), pal["line"])


SPEC = {
    "forest": dict(kind="round", seed=640, pal=ROUND),
    "pinewood": dict(kind="pine", seed=650, pal=PINEW),
    "snowpines": dict(kind="pine", seed=660, pal=PINEW, snowy=True),
    "crag": dict(kind="lumps", seed=670, pal=CRAG),
    "crag_snow": dict(kind="lumps", seed=680, pal=CRAG_SNOW),
}
DRAW = {"round": draw_round, "pine": draw_pine, "lumps": draw_lump}


def vertex_items(name, i, j):
    """The trees (or rocks) that stand on the pattern's grid corner (i, j), as offsets from it. Each stays within
    48 px of its corner, so the four tiles around the corner always draw it whole, or not at all."""
    sp = SPEC[name]
    sd = sp["seed"]
    i, j = i % NP, j % NP
    if sp["kind"] == "round":
        return [((h(sd, i, j, 1) - 0.5) * 10, (h(sd, i, j, 2) - 0.5) * 6 - 5, h(sd, i, j, 3))]
    if sp["kind"] == "pine":
        return [((h(sd, i, j, 1) - 0.5) * 8, 0.0, h(sd, i, j, 3))]
    return [((h(sd, i, j, k, 1) - 0.5) * 40, (h(sd, i, j, k, 2) - 0.5) * 40, h(sd, i, j, k, 3)) for k in range(3)]


def f_pattern(t, img, v):
    img[:] = overlay(t.name, (1, 1, 1, 1), v % (NP * NP))[..., :3]


for _name, _sp in SPEC.items():
    _p = _sp["pal"]
    terrain(_name, _p["fill"], _p["shade"], _p["line"], f_pattern, "pattern", amp=0.12)


@functools.lru_cache(maxsize=None)
def overlay(name, corners, v=0):
    """Any terrain's corner piece. Forests and crags take v as the tile's place in their 3x3 pattern: each grid
    corner that is in the forest has a tree, and the tile draws the trees of its own four corners."""
    t = TERRAINS[name]
    if t.edge != "pattern":
        return ow.overlay(name, corners, v)
    if not any(corners):
        return blank()
    sp = SPEC[name]
    pal = sp["pal"]
    px, py = v % NP, v // NP
    can = np.zeros((3 * T, 3 * T, 4), np.uint8)
    P = ow.M_PAD
    G = ow.corner_field(corners, t.edge_noise, t.amp)[P:-P, P:-P] >= 0.72      # the floor between the trees
    tile = can[T:2 * T, T:2 * T]
    paint(tile, G, pal["gap"])
    paint(tile, G & ~erode(G), pal["line"])
    items = []
    for (vx, vy), on in zip(((0, 0), (1, 0), (0, 1), (1, 1)), corners):
        if on:
            for k, (dx, dy, s) in enumerate(vertex_items(name, px + vx, py + vy)):
                items.append((vy * T + dy, vx * T + dx, s, (px + vx) % NP, (py + vy) % NP, k))
    for (cy, cx, s, i, j, k) in sorted(items):
        DRAW[sp["kind"]](can, cx + T, cy + T, s, sp, (i, j, k))
    return can[T:2 * T, T:2 * T].copy()


# ---------------------------------------------------------------- cliff styles
STYLES = {
    "earth": dict(top="grass", rim=(146, 170, 130), lip=(226, 238, 210), rim_shade=(184, 204, 168),
                  face=(222, 204, 184), face_light=(234, 220, 202), face_dark=(206, 186, 166),
                  crevice=(184, 162, 144), line=(156, 134, 118),
                  tread=(232, 218, 196), tread_hi=(244, 234, 216), riser=(204, 186, 164)),
    "rock": dict(top="rock", rim=(158, 150, 172), lip=(232, 228, 236), rim_shade=(194, 188, 202),
                 face=(200, 192, 208), face_light=(216, 210, 224), face_dark=(186, 178, 196),
                 crevice=(166, 158, 180), line=(140, 132, 156),
                 tread=(222, 216, 226), tread_hi=(236, 232, 240), riser=(188, 180, 198)),
    "snow": dict(top="snow", rim=(178, 190, 214), lip=(255, 255, 255), rim_shade=(220, 228, 240),
                 face=(196, 204, 222), face_light=(214, 222, 236), face_dark=(182, 190, 210),
                 crevice=(160, 168, 194), line=(136, 144, 172),
                 tread=(240, 244, 250), tread_hi=(252, 253, 255), riser=(200, 210, 228)),
}
SHADOW = (84, 92, 120)
# a rock face under a grassy top
STYLES["grassrock"] = dict(STYLES["rock"], top="grass", rim=STYLES["earth"]["rim"], lip=STYLES["earth"]["lip"],
                           rim_shade=STYLES["earth"]["rim_shade"])


def wob(seed, amp=2.6):
    """A rim's inward wobble along one 48 px side: 0..3 px, back to 0 at both corners so neighbours meet."""
    t = (np.arange(T) + 0.5) / T
    env = np.sin(np.pi * t) ** 0.8
    wave = 0.55 + 0.45 * np.sin(2 * np.pi * ((1 + int(h(seed, 3) * 2)) * t + h(seed, 1)))
    return np.round(amp * env * wave).astype(int)


def rim_edge(M, n=False, e=False, s=False, w=False):
    """M's 1 px boundary, counting the tile's border as outside only on the given sides."""
    P = np.pad(M, 1, constant_values=True)
    if n:
        P[0, :] = False
    if s:
        P[-1, :] = False
    if w:
        P[:, 0] = False
    if e:
        P[:, -1] = False
    return (P & ~erode(P))[1:-1, 1:-1]


@functools.lru_cache(maxsize=None)
def top_piece(style, n, w, e, nwi, nei, v, ws=0, es=0):
    """A terrace's ground: the style's ground texture, with a rim on the north, west and east sides that end.
    ws/es: where the terrace drops far to the west/east, that many px of its side wall show inside the edge."""
    st = STYLES[style]
    tex = TERRAINS[st["top"]].fill(v % 2)
    M = np.ones((T, T), bool)
    if n:
        M &= YS >= wob(500 + v)[None, :]
    if w:
        M &= XS >= ws + wob(510 + v)[:, None]
    if e:
        M &= XS <= T - 1 - es - wob(520 + v)[:, None]
    r = 6
    if n and w:
        M &= ~((XS < r) & (YS < r) & ((XS + 0.5 - r) ** 2 + (YS + 0.5 - r) ** 2 > r * r))
    if n and e:
        M &= ~((XS > T - 1 - r) & (YS < r) & ((XS + 0.5 - (T - r)) ** 2 + (YS + 0.5 - r) ** 2 > r * r))
    img = blank()
    img[M, :3] = tex[M]
    img[M, 3] = 255
    top0 = wob(500 + v)[None, :] if n else 0
    for (side, wd, col, edge_x) in ((w, ws, st["face_light"], 0), (e, es, st["face_dark"], T - 1)):
        if not (side and wd):
            continue
        S = ~M & (YS >= top0) & ((XS < T // 2) if edge_x == 0 else (XS >= T // 2))
        paint(img, S, col)
        paint(img, S & (XS == edge_x), st["line"])
        mid = edge_x + (wd // 2 if edge_x == 0 else -(wd // 2))
        paint(img, S & (XS == mid) & ((YS + 7 * v) % 16 < 9), st["crevice"])
        paint(img, S & (np.abs(XS - mid) <= 2) & ((YS + 5 * v) % 23 == 0), st["crevice"])
    line = rim_edge(M, n=n, e=e, w=w)
    nz, wz, ez = YS < 5, XS < 5, XS > T - 6
    lip = M & ~line & (shift(line & nz, 0, 1) | shift(line & wz, 1, 0))
    shd = M & ~line & ~lip & shift(line & ez, -1, 0)
    paint(img, line, st["rim"])
    paint(img, lip, st["lip"])
    paint(img, shd, st["rim_shade"])
    if nwi:
        img[0, 0, :3] = st["rim"]
        img[1, 0, :3] = st["lip"]
        img[0, 1, :3] = st["lip"]
    if nei:
        img[0, T - 1, :3] = st["rim"]
        img[1, T - 1, :3] = st["lip"]
        img[0, T - 2, :3] = st["rim_shade"]
    return img


FOOT = 40      # where a face meets the ground below it, in a cell with the foot


def foot_row(v):
    t = (np.arange(T) + 0.5) / T
    return FOOT + np.round(1.6 * np.sin(np.pi * t) ** 0.8 * np.sin(2 * np.pi * (2 * t + h(530, v)))).astype(int)


def crevices(v):
    xs = []
    for i in range(16):
        x = 5 + int(h(540, v, i) * 38)
        if all(abs(x - a) >= 8 for a in xs):
            xs.append(x)
        if len(xs) >= 4:
            break
    return sorted(xs)


def fringe(st, img, x0=0, x1=T, v=0):
    """The terrace's edge over the face's top: grass hangs over, snow lips with icicles, rock has a light lip."""
    top = st["top"]
    if top == "grass":
        g = TERRAINS["grass"]
        for x in range(x0, x1):
            d = 2 + int(h(570, v, x // 2) * 3)
            if h(571, v, x) < 0.18:
                d += 1
            img[0:d, x, :3] = g.base
            img[0:d, x, 3] = 255
            img[d, x, :3] = st["rim"]
            if 0 < d - 1 and h(572, v, x) < 0.25:
                img[d - 1, x, :3] = g.detail
    elif top == "snow":
        s = TERRAINS["snow"]
        for x in range(x0, x1):
            d = 3 + int(round(1.5 + 1.5 * math.sin(2 * math.pi * (x / 16 + h(575, v)))))
            img[0:d, x, :3] = s.base
            img[0:d, x, 3] = 255
            img[d, x, :3] = st["rim"]
            if h(576, v, x) < 0.12 and x0 + 1 < x < x1 - 2:
                ln = 2 + int(h(577, v, x) * 3)
                img[d + 1:d + 1 + ln, x, :3] = (214, 230, 244)
    else:
        for x in range(x0, x1):
            d = 1 + int(h(573, v, x // 3) * 2.5)
            img[0:d, x, :3] = st["lip"]
            img[0:d, x, 3] = 255
            img[d, x, :3] = st["rim"]


# where the water's bank crosses a tile's top or bottom edge (corner pairs left/right): from ow's corner field
WATER_IN_FROM = 25      # corners (0, 1): water from this x
WATER_IN_TO = 23        # corners (1, 0): water up to this x


@functools.lru_cache(maxsize=None)
def face_piece(style, rim, foot, lend, rend, v, kind="plain", arg=None):
    """One cell of cliff face. rim: the face's top edge is here (else the face above carries on); foot: the face
    meets the ground here (else it carries on below); lend/rend: the face ends at this side.
    kind: plain | stairs (arg: cheek left, cheek right) | ladder | cave (arg: (qx, qy) in its 2x2 mouth) |
    fall (arg: the river's corners at the top of the face, left and right)."""
    st = STYLES[style]
    img = blank()
    fr = foot_row(v) if foot else np.full(T, T, int)
    body = YS < fr[None, :]
    paint(img, body, st["face"])
    top0 = 0
    if rim:
        top0 = 4
        paint(img, body & (YS >= 2) & (YS < 7), st["face_dark"])        # the shade under the overhang
    else:
        paint(img, body & (YS == 0) & (XS % 7 < 4), st["face_dark"])     # a faint seam between stacked faces
    for i, x in enumerate(crevices(v)):
        col = np.full(T, x)
        j = int(h(550, v, i) * T)
        col[j:] += 1 if h(551, v, i) < 0.5 else -1
        b0 = int(h(552, v, i) * T)
        b1 = b0 + 2 + int(h(553, v, i) * 4)
        for y in range(top0, T):
            cx = col[y]
            if not body[y, cx] or b0 <= y < b1:
                continue
            img[y, cx, :3] = st["crevice"]
            img[y, cx + 1, :3] = st["face_light"]
            if h(554, v, i, y // 3) < 0.7:
                img[y, cx + 2, :3] = st["face_light"]
            img[y, cx - 1, :3] = st["face_dark"]
    for i in range(2):
        y = 10 + int(h(560, v, i) * 24)
        x = 3 + int(h(561, v, i) * 34)
        for k in range(4 + int(h(562, v, i) * 5)):
            xx = x + k
            if xx < T - 2 and body[y, xx] and body[y + 1, xx]:
                img[y, xx, :3] = st["crevice"]
                img[y - 1, xx, :3] = st["face_light"]
    if foot:
        # the foot: a dark line where the wall meets the ground, a few fallen stones, a soft shadow on the ground
        for x in range(T):
            img[fr[x] - 1, x, :3] = st["line"]
            for k, a in ((0, 96), (1, 96), (2, 80), (3, 48), (4, 48), (5, 30)):
                if fr[x] + k < T:
                    img[fr[x] + k, x] = (*SHADOW, a)
        for i, x in enumerate(scatter(580 + v, 3, 5, 12)):
            sx = x[0]
            if 3 <= sx <= T - 6:
                y = fr[sx] - 2
                img[y:y + 2, sx:sx + 3, :3] = st["face_light"]
                img[y + 2, sx:sx + 3, :3] = st["line"]
                img[y + 2, sx:sx + 3, 3] = 255
                img[y:y + 2, sx + 3, :3] = st["crevice"]
    if rim:
        fringe(st, img, v=v)
    if lend:
        paint(img, body & (XS == 0), st["line"])
        paint(img, body & (XS == 1) & (YS >= 3), st["face_light"])
    if rend:
        paint(img, body & (XS == T - 1), st["line"])
        paint(img, body & (XS == T - 2) & (YS >= 3), st["face_dark"])
    if kind == "stairs":
        stairs_into(st, img, rim, foot, fr, *arg)
    elif kind == "ladder":
        ladder_onto(img, rim, foot)
    elif kind == "cave":
        cave_into(st, img, *arg)
    elif kind == "fall":
        fall_onto(img, rim, foot, v, *arg)
    return img


def stairs_into(st, img, rim, foot, fr, lch, rch):
    """Steps cut into the face. Wide stairs are several cells: cheeks only at the two outer ends."""
    x0 = 7 if lch else 0
    x1 = 40 if rch else T - 1
    bottom = FOOT if foot else T
    for y in range(0, bottom):
        p = y % 8
        c = st["tread"] if p < 4 else st["tread_hi"] if p == 4 else st["riser"] if p < 7 else st["line"]
        img[y, x0:x1 + 1, :3] = c
        img[y, x0:x1 + 1, 3] = 255
        if lch:
            img[y, x0 + 1:x0 + 4, :3] = mix(c, (90, 90, 120), 0.12)       # the left wall's shade on the steps
    if lch:
        img[0:bottom, x0, :3] = st["line"]
    if rch:
        img[0:bottom, x1, :3] = st["line"]
    if foot:
        a, b = (x0 + 1 if lch else 0), (x1 if rch else T)
        img[FOOT:T, a:b, 3] = 0                                           # the stairs reach the ground: no shadow
        img[FOOT - 1, a:b, :3] = st["line"]


WOOD = dict(fill=(214, 190, 162), dark=(176, 150, 126), line=(140, 116, 98), hi=(232, 212, 186),
            plank2=(204, 178, 150), plank3=(222, 200, 172))


def ladder_onto(img, rim, foot):
    """A ladder about as wide as a character, leaning on the face."""
    bottom = FOOT if foot else T
    L, R = 11, 35
    sh = blank()
    for x in (L, R):
        paint(sh, (XS == x + 2) & (YS < bottom), SHADOW, 60)
    for y in range(3, bottom, 6):
        paint(sh, (YS == y + 2) & (XS >= L + 2) & (XS <= R + 1), SHADOW, 50)
    img[:] = over(img, sh)
    for y in range(3, bottom, 6):
        img[y, L + 2:R, :3] = WOOD["fill"]
        img[y + 1, L + 2:R, :3] = WOOD["dark"]
    for x in (L, R):
        img[0:bottom, x, :3] = WOOD["fill"]
        img[0:bottom, x + 1, :3] = WOOD["dark"]
        img[0:bottom, x:x + 2, 3] = 255
    if rim:
        for x in (L, R):
            img[0:2, x - 1:x + 3, :3] = WOOD["line"]
    if foot:
        for x in (L, R):
            img[FOOT - 1:FOOT + 1, x:x + 2, :3] = WOOD["line"]
            img[FOOT - 1:FOOT + 1, x:x + 2, 3] = 255


CAVE = dict(deep=(84, 76, 98), mid=(100, 92, 114), floor=(126, 118, 138))


def cave_into(st, img, qx, qy):
    """A cave mouth two cells wide, cut into a face two cells tall: (qx, qy) is this cell's place in it."""
    cx, r = T, 34                    # in the 2x2 frame: centred on the shared edge
    top = 26                         # the arch's top, in the 2x2 frame; the opening is about 1.3 tiles tall
    ys, xs = YS + 0.5 + qy * T, XS + 0.5 + qx * T
    spring = top + r
    arch = (((ys >= spring) & (np.abs(xs - cx) <= r)) | (np.hypot(xs - cx, ys - spring) <= r)) & (ys < T + FOOT + 3)
    paint(img, arch, CAVE["deep"])
    paint(img, arch & (ys >= T + FOOT - 12), CAVE["mid"])
    paint(img, arch & (ys >= T + FOOT - 4), CAVE["floor"])
    edge = arch & ~erode(arch)
    # the arch's own edge (the frame's outer border isn't an edge)
    inner = np.zeros_like(arch)
    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        ys2, xs2 = ys + dy, xs + dx
        out2 = ~((((ys2 >= spring) & (np.abs(xs2 - cx) <= r)) | (np.hypot(xs2 - cx, ys2 - spring) <= r)) &
                 (ys2 < T + FOOT + 3))
        inner |= arch & out2
    paint(img, inner & (ys < T + FOOT), st["line"])
    under = arch & ~inner & (np.hypot(xs - cx, ys - spring) > r - 3) & (ys < spring)
    paint(img, under, mix(CAVE["deep"], (0, 0, 0), 0.15))
    if qy == 1:
        img[FOOT:T, :, 3] = np.where(arch[FOOT:T, :], 255, img[FOOT:T, :, 3])
        for (sx, sy) in ((int(cx - r) - 3 - qx * T, FOOT - 3), (int(cx + r) - qx * T, FOOT - 2)):
            if 0 <= sx < T - 4:
                img[sy:sy + 2, sx:sx + 5, :3] = st["face_light"]
                img[sy + 2, sx:sx + 5, :3] = st["line"]
                img[sy:sy + 3, sx:sx + 5, 3] = 255
    if st["top"] == "snow":
        for x in range(T):
            gx = x + qx * T + 0.5
            if abs(gx - cx) < r - 3 and x % 3 == 0:
                y = int(spring - math.sqrt(max(r * r - (gx - cx) ** 2, 0)) - qy * T) + 1
                if 0 <= y < T - 4:
                    img[y:y + 2 + (x % 2), x, :3] = (214, 230, 244)


WATER = dict(fill=(198, 224, 242), streak=(238, 247, 252), shine=(216, 235, 248), line=(150, 182, 212),
             foam=(246, 250, 253), foam_line=(196, 220, 238))


def fall_span(tl, tr):
    if tl and tr:
        return 0, T - 1
    if tr:
        return WATER_IN_FROM, T - 1
    return 0, WATER_IN_TO


def fall_onto(img, rim, foot, v, tl, tr):
    """The river falls down the face: its banks drop straight from where they meet the face's top."""
    x0, x1 = fall_span(tl, tr)
    band = (XS >= x0) & (XS <= x1)
    paint(img, band, WATER["fill"])
    for x in range(x0, x1 + 1):
        if h(590, x) < 0.45:
            per = 24 if h(591, x) < 0.5 else 48
            ph = int(h(592, x) * per)
            ln = 5 + int(h(593, x) * (per - 8))
            col = WATER["streak"] if h(594, x) < 0.5 else WATER["shine"]
            for y in range(T):
                if (y + ph) % per < ln:
                    img[y, x, :3] = col
    if not tl:
        paint(img, XS == x0, WATER["line"])
        paint(img, XS == x0 + 1, WATER["shine"])
    if not tr:
        paint(img, XS == x1, WATER["line"])
        paint(img, XS == x1 - 1, WATER["shine"])
    if rim:
        lip = band & (YS <= 2 + ((XS // 3) % 2))
        paint(img, lip, WATER["foam"])
        paint(img, band & (YS == 3 + ((XS // 3) % 2)), WATER["foam_line"])
    if foot:
        splash = np.zeros((T, T), bool)
        for i in range(-1, 9):
            cx = i * 6 + 3 + (h(595, v, i) - 0.5) * 3
            cy = FOOT - 1 + (i % 3) * 2
            splash |= np.hypot(XS + 0.5 - cx, YS + 0.5 - cy) <= 3.5 + (i % 2)
        splash |= YS >= FOOT + 3
        a = max(x0 - (0 if tl else 3), 0)
        b = min(x1 + (0 if tr else 3), T - 1)
        splash &= (XS >= a) & (XS <= b)
        paint(img, splash, WATER["foam"])
        paint(img, splash & ~erode(splash) & (YS < T - 1) & (YS > FOOT - 6), WATER["foam_line"])


@functools.lru_cache(maxsize=None)
def foam(tl, tr):
    """Foam on the water where a fall lands: the top of the cell under a fall's foot."""
    x0, x1 = fall_span(tl, tr)
    img = blank()
    fo = np.zeros((T, T), bool)
    for i in range(-1, 9):
        cx = i * 6 + 2 + h(596, i) * 3
        cy = 2 + (i % 3) * 3
        fo |= np.hypot(XS + 0.5 - cx, YS + 0.5 - cy) <= 3 + (i % 2)
    for i in range(5):
        cx = 4 + h(597, i) * 40
        cy = 14 + h(598, i) * 26
        fo |= np.abs(np.hypot(XS + 0.5 - cx, YS + 0.5 - cy) - (2 + h(599, i) * 2)) < 0.6
    a = max(x0 - (0 if tl else 3), 0)
    b = min(x1 + (0 if tr else 3), T - 1)
    fo &= (XS >= a) & (XS <= b)
    paint(img, fo, WATER["foam"])
    paint(img, fo & (YS < 12) & ~shift(fo, 0, -1, False), WATER["foam_line"])
    return img


# ---------------------------------------------------------------- bridges: built from columns of tiles
def plank_deck(img, x0, x1, y0, y1, seed=0):
    """Planks running north-south (across the way), each 8 px wide."""
    for x in range(x0, x1):
        k = (x - x0) // 8
        c = (WOOD["fill"], WOOD["plank2"], WOOD["plank3"])[int(h(800 + seed, k) * 3)]
        img[y0:y1, x, :3] = c
        img[y0:y1, x, 3] = 255
        if (x - x0) % 8 == 7:
            img[y0:y1, x, :3] = WOOD["dark"]
        if (x - x0) % 8 in (2, 5):
            for yy in (y0 + 3, y1 - 4):
                img[yy, x, :3] = WOOD["line"]
        if h(801 + seed, k) < 0.25 and (x - x0) % 8 == 3:
            yy = y0 + int(h(802 + seed, k) * (y1 - y0 - 10)) + 5
            img[yy:yy + 3, x, :3] = WOOD["dark"]


def railing(img, x0, x1, y_base, posts, seed=0, h_=22):
    """A railing standing on the row y_base: a top rail, a mid rail, posts at the given x."""
    rail_y = y_base - h_
    img[rail_y:rail_y + 3, x0:x1, :3] = WOOD["fill"]
    img[rail_y, x0:x1, :3] = WOOD["hi"]
    img[rail_y + 3, x0:x1, :3] = WOOD["line"]
    img[rail_y:rail_y + 4, x0:x1, 3] = 255
    my = y_base - 10
    img[my:my + 2, x0:x1, :3] = WOOD["dark"]
    img[my + 2, x0:x1, :3] = WOOD["line"]
    img[my:my + 3, x0:x1, 3] = 255
    for px in posts:
        img[rail_y - 2:y_base + 1, px:px + 4, :3] = WOOD["dark"]
        img[rail_y - 2:y_base + 1, px, :3] = WOOD["hi"]
        img[rail_y - 2:y_base + 1, px + 3, :3] = WOOD["line"]
        img[rail_y - 3, px:px + 4, :3] = WOOD["line"]
        img[rail_y - 3:y_base + 1, px:px + 4, 3] = 255


def trestle_bridge(cols, deck_rows=2, drop=3, water=True):
    """An east-west timber bridge: cols tiles long, a deck deck_rows tiles wide, standing on legs drop tiles tall.
    Built column by column from five kinds of tile column: end (west), post, span, ..., end (east)."""
    W = cols * T
    Hh = (1 + deck_rows + drop) * T
    img = np.zeros((Hh, W, 4), np.uint8)
    deck0 = T
    deck1 = T + deck_rows * T              # the deck's south edge
    floor = deck1 + drop * T                # where the legs stand
    # the shadow on the ground or water below
    sh = np.zeros_like(img)
    sy0 = max(floor - deck_rows * T + 6, deck1 + 10)
    sh[sy0:min(floor + 8, Hh), 12:W - 12] = (*SHADOW, 50)
    img = over(sh, img) if False else sh
    # legs: one under every second column, X braces between them
    posts = [x * T + 21 for x in range(1, cols - 1, 2)]
    for px in posts:
        img[deck1:floor, px:px + 7, :3] = WOOD["dark"]
        img[deck1:floor, px:px + 2, :3] = WOOD["fill"]
        img[deck1:floor, px + 6, :3] = WOOD["line"]
        img[deck1:floor, px:px + 7, 3] = 255
        img[floor - 3:floor + 1, px - 2:px + 9, :3] = WOOD["line"]
        img[floor - 3:floor + 1, px - 2:px + 9, 3] = 255
        if water:
            ring = np.zeros((Hh, W), bool)
            yy, xx = np.mgrid[0:Hh, 0:W]
            ring = (np.abs(((xx - px - 3) / 9.0) ** 2 + ((yy - floor - 1) / 3.0) ** 2 - 1) < 0.35)
            img[ring] = (*WATER["foam"], 255)
    for a, b in zip(posts, posts[1:]):
        for (y0, y1) in ((deck1 + 10, deck1 + 10 + min(drop * T - 30, 70)),):
            n = max(b - a - 7, 1)
            for k in range(n):
                x = a + 7 + k
                t = k / n
                for yy in (int(y0 + t * (y1 - y0)), int(y1 - t * (y1 - y0))):
                    img[yy:yy + 3, x, :3] = WOOD["fill"]
                    img[yy + 3, x, :3] = WOOD["line"]
                    img[yy:yy + 4, x, 3] = 255
        mid = deck1 + (drop * T) // 2 + 14
        img[mid:mid + 4, a + 7:b, :3] = WOOD["dark"]
        img[mid, a + 7:b, :3] = WOOD["fill"]
        img[mid + 4, a + 7:b, :3] = WOOD["line"]
        img[mid:mid + 5, a + 7:b, 3] = 255
    # the deck, its front beam, the railings
    plank_deck(img, 0, W, deck0, deck1)
    img[deck0:deck0 + 2, :, :3] = WOOD["line"]
    img[deck1:deck1 + 7, :, :3] = WOOD["dark"]
    img[deck1, :, :3] = WOOD["hi"]
    img[deck1 + 7, :, :3] = WOOD["line"]
    img[deck1:deck1 + 8, :, 3] = 255
    rposts = [x * T + 21 for x in range(0, cols)] + [W - 6]
    railing(img, 0, W, deck0 + 2, [p for p in rposts if p < W - 4])
    railing(img, 0, W, deck1, [p for p in rposts if p < W - 4])
    # heavy end posts
    for px in (0, W - 7):
        for yb in (deck0 + 2, deck1):
            img[yb - 30:yb + 2, px:px + 7, :3] = WOOD["dark"]
            img[yb - 30:yb + 2, px + 1, :3] = WOOD["hi"]
            img[yb - 30:yb + 2, px + 6, :3] = WOOD["line"]
            img[yb - 31, px:px + 7, :3] = WOOD["line"]
            img[yb - 31:yb + 2, px:px + 7, 3] = 255
    return img


ROPE = (156, 130, 108)


def rope_bridge(cols, drop=3):
    """An east-west rope bridge: one tile of planks between two hand ropes, with no legs: its shadow falls on the
    floor drop tiles below."""
    W = cols * T
    Hh = (2 + drop) * T + 12
    img = np.zeros((Hh, W, 4), np.uint8)
    deck0, deck1 = T + 6, 2 * T - 2
    sy = deck0 + drop * T
    img[sy:sy + (deck1 - deck0), 20:W - 20] = (*SHADOW, 46)
    for x in range(0, W):
        if (x // 8) % 1 == 0:
            pass
    plank_deck(img, 4, W - 4, deck0, deck1, seed=9)
    for x in range(4, W - 4):
        if (x - 4) % 8 == 7:
            img[deck0:deck1, x, 3] = 0           # gaps between the planks: you can see down
    img[deck0 + 3:deck0 + 5, 4:W - 4, :3] = ROPE
    img[deck1 - 5:deck1 - 3, 4:W - 4, :3] = ROPE
    img[deck0 + 3:deck0 + 5, 4:W - 4, 3] = 255
    img[deck1 - 5:deck1 - 3, 4:W - 4, 3] = 255
    for (yb, ytop) in ((deck0, deck0 - 22), (deck1, deck1 - 22)):
        img[ytop:ytop + 2, 0:W, :3] = ROPE
        img[ytop + 2, 0:W, :3] = WOOD["line"]
        img[ytop:ytop + 3, 0:W, 3] = 255
        for x in range(10, W - 6, 16):
            img[ytop + 2:yb, x, :3] = ROPE
            img[ytop + 2:yb, x, 3] = 255
    for px in (0, W - 8):
        for yb in (deck0 + 2, deck1):
            img[yb - 32:yb + 3, px:px + 8, :3] = WOOD["dark"]
            img[yb - 32:yb + 3, px + 1:px + 3, :3] = WOOD["hi"]
            img[yb - 32:yb + 3, px + 7, :3] = WOOD["line"]
            img[yb - 33, px:px + 8, :3] = WOOD["line"]
            img[yb - 33:yb + 3, px:px + 8, 3] = 255
    return img


# ---------------------------------------------------------------- things at the game's scale
def shadow_blob(img, box, a=60):
    m = ellipse(box, img.shape[0]) if img.shape[0] == img.shape[1] else None
    ys, xs = np.mgrid[0:img.shape[0], 0:img.shape[1]] + 0.5
    x0, y0, x1, y1 = box
    m = (((xs - (x0 + x1) / 2) / ((x1 - x0) / 2)) ** 2 + ((ys - (y0 + y1) / 2) / ((y1 - y0) / 2)) ** 2) <= 1
    sh = np.zeros_like(img)
    sh[m] = (80, 100, 96, a)
    return over(img, sh)


def big_tree(v=0):
    """A broadleaf tree two tiles wide and three tall (its trunk stands on the bottom-middle)."""
    Wd, Ht = 2 * T, 3 * T
    img = np.zeros((Ht, Wd, 4), np.uint8)
    img = shadow_blob(img, (14, Ht - 16, Wd - 10, Ht - 2))
    ys, xs = np.mgrid[0:Ht, 0:Wd] + 0.5
    t = np.zeros_like(img)
    tx = Wd / 2 + (h(710, v) - 0.5) * 6
    trunk = (np.abs(xs - tx) <= 5 + np.maximum(0, ys - (Ht - 16)) * 0.5) & (ys >= 84) & (ys <= Ht - 6)
    t[trunk] = (*ROUND["trunk"], 255)
    t[trunk & (xs > tx + 1)] = (*ROUND["trunk_dark"], 255)
    t[trunk & ~erode(trunk)] = (*WOOD["line"], 255)
    t[trunk & (np.abs(xs - tx + 1) < 0.6) & (ys > 96) & (ys < 112)] = (*WOOD["line"], 255)
    img = over(img, t)
    t = np.zeros_like(img)
    s = h(711, v)
    D = np.zeros((Ht, Wd), bool)
    blobs = [(Wd / 2, 58, 38), (Wd / 2 - 22, 66, 22), (Wd / 2 + 22, 64, 22), (Wd / 2 - 10, 32, 22),
             (Wd / 2 + 14, 34, 20), (Wd / 2, 80, 24)]
    for i, (bx, by, br) in enumerate(blobs):
        bx += (h(712, v, i) - 0.5) * 6
        by += (h(713, v, i) - 0.5) * 6
        D |= np.hypot(xs - bx, ys - by) <= br
    t[D] = (*ROUND["fill"], 255)
    t[D & ((xs - Wd / 2) * 0.6 + (ys - 58) * 0.8 > 14)] = (*ROUND["shade"], 255)
    t[D & (np.hypot(xs - (Wd / 2 - 16), ys - 34) <= 12)] = (*ROUND["hi"], 255)
    t[D & (np.hypot(xs - (Wd / 2 + 6), ys - 22) <= 6)] = (*ROUND["hi"], 255)
    for k in range(7):
        ax = Wd / 2 + (h(714, v, k, 1) - 0.5) * 60
        ay = 40 + h(714, v, k, 2) * 44
        ar = 6 + h(714, v, k, 3) * 4
        arc = D & (np.abs(np.hypot(xs - ax, ys - ay) - ar) < 0.6) & (ys > ay + ar * 0.2)
        t[arc] = (*(ROUND["line"] if k % 3 == 0 else ROUND["shade"]), 255)
    t[D & ~erode(D)] = (*ROUND["line"], 255)
    return over(img, t)


def big_pine(v=0, snowy=False):
    """A pine one and a half tiles wide and three tall, in a 2x3 tile frame."""
    Wd, Ht = 2 * T, 3 * T
    img = np.zeros((Ht, Wd, 4), np.uint8)
    img = shadow_blob(img, (24, Ht - 14, Wd - 20, Ht - 3))
    ys, xs = np.mgrid[0:Ht, 0:Wd] + 0.5
    cx = Wd / 2 + (h(720, v) - 0.5) * 4
    t = np.zeros_like(img)
    trunk = (np.abs(xs - cx) <= 4) & (ys >= Ht - 30) & (ys <= Ht - 6)
    t[trunk] = (*PINEW["trunk"], 255)
    t[trunk & (xs > cx)] = (*PINEW["trunk_dark"], 255)
    t[trunk & ~erode(trunk)] = (*WOOD["line"], 255)
    D = np.zeros((Ht, Wd), bool)
    tiers = [(6, 40, 14), (24, 66, 22), (44, 94, 30), (66, 120, 36)]
    for (a, b, w) in tiers:
        f = (ys - a) / (b - a)
        D |= (f >= 0) & (f <= 1) & (np.abs(xs - cx) <= w * f + 0.5)
    t[D] = (*PINEW["fill"], 255)
    t[D & (xs > cx + 0.5)] = (*PINEW["shade"], 255)
    t[D & (xs <= cx - 0.5) & (xs > cx - 5)] = (*PINEW["hi"], 255)
    for (a, b, w) in tiers:
        f = (ys - a) / (b - a)
        tier = D & (f >= 0) & (f <= 1) & (np.abs(xs - cx) <= w * f + 0.5)
        t[tier & (f > 0.93)] = (*PINEW["line"], 255)
        if snowy:
            cap = tier & (f <= 0.42)
            t[cap] = (*PINEW["snow"], 255)
            t[cap & (xs > cx + 0.5) & (f > 0.2)] = (*mix(PINEW["snow"], PINEW["snow_line"], 0.45), 255)
            drip = tier & (f > 0.42) & (f < 0.5) & ((xs.astype(int) % 5) < 2)
            t[drip] = (*PINEW["snow"], 255)
    t[D & ~erode(D)] = (*(PINEW["snow_line"] if snowy else PINEW["line"]), 255)
    t[D & ~erode(D) & (ys > 100)] = (*PINEW["line"], 255)
    return over(img, t)


def rock_big(v=0, snowy=False):
    """A boulder two tiles wide, a tile and a half tall."""
    Wd, Ht = 2 * T, 2 * T
    img = np.zeros((Ht, Wd, 4), np.uint8)
    img = shadow_blob(img, (6, Ht - 22, Wd - 4, Ht - 4))
    ys, xs = np.mgrid[0:Ht, 0:Wd] + 0.5
    pal = CRAG_SNOW if snowy else CRAG
    t = np.zeros_like(img)
    D = np.zeros((Ht, Wd), bool)
    for i, (bx, by, rx, ry) in enumerate([(44, 56, 38, 30), (68, 66, 24, 20), (26, 68, 22, 18)]):
        bx += (h(730, v, i) - 0.5) * 8
        D |= ((xs - bx) / rx) ** 2 + ((ys - by) / ry) ** 2 <= 1
    D &= ys < Ht - 10
    t[D] = (*pal["fill"], 255)
    t[D & ((xs - 48) * 0.5 + (ys - 56) > 10)] = (*pal["shade"], 255)
    t[D & (((xs - 34) / 14) ** 2 + ((ys - 44) / 9) ** 2 <= 1)] = (*pal["hi"], 255)
    for (x0, y0, ln, dx) in ((40, 50, 14, 1), (60, 62, 10, -1), (30, 70, 8, 1)):
        for k in range(ln):
            yy, xx = y0 + k, x0 + (k // 2) * dx
            if D[yy, xx]:
                t[yy, xx] = (*pal["line"], 255)
    if snowy:
        cap = D & ~shift(D, 0, 10, False)
        t[cap] = (*CRAG_SNOW["hi"], 255)
    t[D & ~erode(D)] = (*pal["line"], 255)
    return over(img, t)


def boulder(v=0):
    img = blank()
    img = ow.shadow_ellipse(img, (6, 34, 42, 44), ow.GROUND_SHADOW)
    t = blank()
    M = ellipse((7, 14, 40, 41))
    paint(t, M, CRAG["fill"])
    paint(t, M & ~shift(M, -4, -4, False), CRAG["shade"])
    paint(t, M & ellipse((12, 18, 24, 27)), CRAG["hi"])
    for (x0, y0, ln) in ((22, 22, 6), (16, 32, 5)):
        for k in range(ln):
            t[y0 + k // 2, x0 + k, :3] = CRAG["line"]
    paint(t, M & ~erode(M), CRAG["line"])
    return over(img, t)


def cairn(v=0):
    img = blank()
    img = ow.shadow_ellipse(img, (12, 38, 36, 45), ow.GROUND_SHADOW)
    t = blank()
    for (cx, cy, rx, ry) in ((24, 38, 11, 5), (23, 31, 9, 4), (25, 25, 7, 4), (24, 19, 5, 3)):
        M = ellipse((cx - rx, cy - ry, cx + rx, cy + ry))
        paint(t, M, CRAG["fill"])
        paint(t, M & (YS > cy), CRAG["shade"])
        paint(t, M & ~erode(M), CRAG["line"])
    paint(t, (XS == 25) & (YS >= 4) & (YS <= 17), WOOD["line"])
    flag = poly([(26, 4), (37, 7), (26, 11)])
    paint(t, flag, (240, 176, 168))
    paint(t, flag & ~erode(flag), (198, 132, 128))
    return over(img, t)


def signpost(v=0):
    img = blank()
    img = ow.shadow_ellipse(img, (16, 40, 32, 45), ow.GROUND_SHADOW)
    t = blank()
    paint(t, (XS >= 23) & (XS <= 25) & (YS >= 18) & (YS <= 43), WOOD["dark"])
    paint(t, (XS == 23) & (YS >= 18) & (YS <= 43), WOOD["fill"])
    board = (XS >= 12) & (XS <= 36) & (YS >= 12) & (YS <= 22)
    paint(t, board, WOOD["fill"])
    paint(t, board & ~erode(board), WOOD["line"])
    paint(t, (YS == 16) & (XS >= 16) & (XS <= 31), WOOD["dark"])
    paint(t, (YS == 19) & (XS >= 16) & (XS <= 27), WOOD["dark"])
    return over(img, t)


def observatory():
    """A domed observatory six tiles wide and six tall; its door is a tile wide."""
    S = 6 * T
    ys, xs = np.mgrid[0:S, 0:S] + 0.5
    img = np.zeros((S, S, 4), np.uint8)
    img = shadow_blob(img, (30, S - 40, S - 22, S - 4), 70)
    wall_c, wall_s, wall_l = (238, 234, 230), (218, 214, 210), (150, 144, 150)
    dome_c, dome_s, dome_h = (226, 230, 240), (204, 210, 226), (244, 246, 251)
    cx = S / 2
    wall = (np.abs(xs - cx) <= 104) & (ys >= 132) & (ys <= S - 22)
    paint(img, wall, wall_c)
    paint(img, wall & (xs > cx + 50), wall_s)
    for y in range(150, S - 22, 14):
        paint(img, wall & (np.abs(ys - y) < 0.6), (226, 222, 220))
    paint(img, wall & ~erode(wall), wall_l)
    band = (np.abs(xs - cx) <= 108) & (ys >= 126) & (ys <= 138)
    paint(img, band, (206, 202, 214))
    paint(img, band & ~erode(band), wall_l)
    door = ((np.abs(xs - cx) <= 22) & (ys >= S - 92) & (ys <= S - 22)) | (np.hypot(xs - cx, ys - (S - 92)) <= 22)
    door &= ys <= S - 22
    paint(img, door, CAVE["mid"])
    paint(img, door & (np.abs(xs - cx) < 0.6), CAVE["deep"])
    paint(img, door & ~erode(door), wall_l)
    paint(img, (np.abs(xs - cx) <= 30) & (ys >= S - 22) & (ys <= S - 12), (214, 208, 214))
    paint(img, (np.abs(xs - cx) <= 30) & (np.abs(ys - (S - 22)) < 0.6), wall_l)
    for wx in (cx - 66, cx + 66):
        win = (np.abs(xs - wx) <= 10) & (np.abs(ys - 190) <= 16)
        paint(img, win, (176, 200, 226))
        paint(img, win & (ys < 182), (206, 224, 240))
        paint(img, win & ~erode(win), wall_l)
    dome = (((xs - cx) / 112) ** 2 + ((ys - 132) / 104) ** 2 <= 1) & (ys <= 132)
    paint(img, dome, dome_c)
    paint(img, dome & (xs > cx + 40 - (132 - ys) * 0.35), dome_s)
    paint(img, dome & (np.hypot((xs - (cx - 44)) / 30, (ys - 70) / 22) <= 1), dome_h)
    for k in (-60, 60):
        rib = dome & (np.abs(xs - (cx + k * (1 - ((132 - ys) / 104) ** 2) ** 0.5)) < 0.7)
        paint(img, rib, (196, 202, 218))
    slit = dome & (np.abs(xs - (cx + 6)) <= 14) & (ys <= 124)
    paint(img, slit, (112, 118, 148))
    tube = (np.abs((ys - 70) + (xs - (cx + 10)) * 0.75) <= 8) & (xs >= cx - 2) & (xs <= cx + 56) & (ys <= 86)
    paint(img, tube, (210, 204, 218))
    paint(img, tube & (ys > 70 - (xs - (cx + 10)) * 0.75 + 3), (190, 184, 202))
    paint(img, tube & ~erode(tube), (140, 134, 156))
    paint(img, dome & ~erode(dome), wall_l)
    return img


def side_width(drop):
    """How much of a side wall shows where a terrace drops this many levels to the east or west."""
    return 0 if drop < 2 else min(6 + 2 * (drop - 2), 12)


# ---------------------------------------------------------------- the renderer
class MapSpec:
    """A map to render: levels, painted ground, special face pieces and things."""

    def __init__(self, lv, styles, base="grass"):
        self.lv = np.asarray(lv)
        self.H, self.W = self.lv.shape
        self.styles = styles            # level -> style name
        self.base = base
        self.paint = []                 # (terrain, bool cell mask), bottom to top; a cell paints at its own level
        self.stairs = np.zeros((self.H, self.W), bool)
        self.kinds = {}                 # (x, y) -> ('ladder',) | ('cave', qx, qy) on face cells
        self.sprites = []               # (x px, y px, RGBA image, z): bridges, trees, buildings
        self.cells = {}                 # (x, y) -> RGBA tile drawn over the cell's top

    def face(self, x, y):
        if not (0 <= x < self.W and 0 <= y < self.H - 1):
            return False
        return self.lv[y, x] > self.lv[y + 1, x]

    def top_of(self, k, x, y):
        """Is (x, y) a top cell of level k's region? Off the map, the region carries on."""
        x = min(max(x, 0), self.W - 1)
        y = min(max(y, 0), self.H - 1)
        return self.lv[y, x] >= k and not (self.face(x, y) and self.lv[y, x] == k)

    def check(self):
        bad = []
        for y in range(self.H - 1):
            for x in range(self.W):
                if self.lv[y, x] > self.lv[y + 1, x] + 1:
                    bad.append(("drop", x, y))
                if self.face(x, y) and y > 0 and self.lv[y - 1, x] < self.lv[y, x]:
                    bad.append(("bare face", x, y))
        return bad

    def stack_top(self, x, y):
        while y > 0 and self.face(x, y - 1):
            y -= 1
        return y

    def piece(self, k, x, y):
        st = self.styles[k]
        if self.face(x, y) and self.lv[y, x] == k:
            rim = not self.face(x, y - 1)
            foot = not self.face(x, y + 1)
            lend = x > 0 and not self.face(x - 1, y)
            rend = x < self.W - 1 and not self.face(x + 1, y)
            kind, arg = "plain", None
            ty = self.stack_top(x, y)
            g = self.water.get(int(self.lv[ty, x]))
            if self.stairs[y, x]:
                kind = "stairs"
                arg = (not (x > 0 and self.stairs[y, x - 1]), not (x < self.W - 1 and self.stairs[y, x + 1]))
            elif g is not None and (g[ty, x] or g[ty, x + 1]):
                kind, arg = "fall", (bool(g[ty, x]), bool(g[ty, x + 1]))
            elif (x, y) in self.kinds:
                kind, arg = self.kinds[(x, y)][0], self.kinds[(x, y)][1:] or None
            return face_piece(st, rim, foot, lend, rend, int(h(900, x) * 4), kind, arg)
        n = y > 0 and self.lv[y - 1, x] < k
        w = not self.top_of(k, x - 1, y)
        e = not self.top_of(k, x + 1, y)
        nwi = (not n and not w and y > 0 and x > 0 and self.lv[y - 1, x - 1] < k)
        nei = (not n and not e and y > 0 and x < self.W - 1 and self.lv[y - 1, x + 1] < k)
        ws = side_width(k - self.lv[y, x - 1]) if w and x > 0 else 0
        es = side_width(k - self.lv[y, x + 1]) if e and x < self.W - 1 else 0
        return top_piece(st, n, w, e, nwi, nei, int(h(901, x, y) * 4), ws, es)

    def grids(self):
        H, W = self.H, self.W
        out = []
        self.water = {}
        for name, mask in self.paint:
            if isinstance(mask, tuple):         # ("v", vertex mask, vertex level): painted on grid corners
                _, vm, vl = mask
                for k in np.unique(vl[vm]):
                    out.append((name, int(k), vm & (vl == k)))
                continue
            for k in np.unique(self.lv[mask]):
                g = np.zeros((H + 1, W + 1), bool)
                ys, xs = np.nonzero(mask & (self.lv == k))
                for yy, xx in zip(ys, xs):
                    if self.top_of(k, xx, yy):
                        g[yy:yy + 2, xx:xx + 2] = True
                out.append((name, int(k), g))
                if name == "water":
                    self.water[int(k)] = self.water.get(int(k), np.zeros_like(g)) | g
        return out

    def render(self, x0=0, y0=0, x1=None, y1=None):
        x1 = self.W if x1 is None else x1
        y1 = self.H if y1 is None else y1
        grids = self.grids()
        by_k = {}
        for name, kk, g in grids:
            by_k.setdefault(kk, []).append((name, g))
        out = np.zeros(((y1 - y0) * T, (x1 - x0) * T, 4), np.uint8)
        base = TERRAINS[self.base]
        P = np.pad(self.lv, 1, mode="edge")
        for y in range(y0, y1):
            for x in range(x0, x1):
                Lc = self.lv[y, x]
                img = blank()
                img[..., :3] = base.fill(int(h(902, x, y) * 2))
                img[..., 3] = 255
                # nothing under the lowest level among the cell and its neighbours can show
                k0 = int(P[y:y + 3, x:x + 3].min())
                for k in range(k0, Lc + 1):
                    if k > 0:
                        img = over(img, self.piece(k, x, y))
                    if not self.top_of(k, x, y):
                        continue
                    for name, g in by_k.get(k, ()):
                        c = (int(g[y, x]), int(g[y, x + 1]), int(g[y + 1, x]), int(g[y + 1, x + 1]))
                        if any(c):
                            if TERRAINS[name].edge == "pattern":
                                v = (x % NP) + NP * (y % NP)
                            else:
                                v = int(h(903, x, y) * 2) if all(c) else 0
                            img = over(img, overlay(name, c, v))
                    # foam where a fall lands
                    if y > 0 and self.face(x, y - 1) and self.lv[y - 1, x] == k + 1:
                        ty = self.stack_top(x, y - 1)
                        g = self.water.get(int(self.lv[ty, x]))
                        if g is not None and (g[ty, x] or g[ty, x + 1]) and not self.stairs[y - 1, x]:
                            img = over(img, foam(bool(g[ty, x]), bool(g[ty, x + 1])))
                if (x, y) in self.cells:
                    img = over(img, self.cells[(x, y)])
                out[(y - y0) * T:(y - y0 + 1) * T, (x - x0) * T:(x - x0 + 1) * T] = img
        # things, back to front
        for (sx, sy, im, z) in sorted(self.sprites, key=lambda s: s[3]):
            ox, oy = sx - x0 * T, sy - y0 * T
            hh, ww = im.shape[:2]
            a0, b0 = max(oy, 0), max(ox, 0)
            a1, b1 = min(oy + hh, out.shape[0]), min(ox + ww, out.shape[1])
            if a0 >= a1 or b0 >= b1:
                continue
            out[a0:a1, b0:b1] = over(out[a0:a1, b0:b1], im[a0 - oy:a1 - oy, b0 - ox:b1 - ox])
        for r in range(0, out.shape[0], 480):
            out[r:r + 480] = ow.tone(out[r:r + 480])
        return out

    def add(self, x, y, im, z=None, anchor="bottom"):
        """Places a multi-tile thing with its bottom-middle on cell (x, y)'s bottom-middle (or its top-left on the
        cell's top-left with anchor='topleft')."""
        hh, ww = im.shape[:2]
        if anchor == "bottom":
            px = x * T + T // 2 - ww // 2
            py = (y + 1) * T - hh
        else:
            px, py = x * T, y * T
        self.sprites.append((px, py, im, (py + hh) if z is None else z))
