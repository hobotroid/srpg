"""Pastel overworld tiles (samples): minimal, understated, after the moon and airplane tiles.

Every fill is periodic in 48 px, so a terrain joins itself. Terrain edges are corner (Wang) overlay tiles: each tile
is drawn from which of its four corners hold the terrain, on a transparent background, so the overlays stack on any
ground. A corner field (smoothstep-blended corners plus periodic noise) decides the edge; the field near a tile edge
depends only on that edge's two corners, so neighbours always meet. Rivers are side-matched tiles: a channel through
the tile centre to each connected side.
"""
import math

import numpy as np
from PIL import Image

T = 48


def h(*v):
    """Deterministic hash of ints to [0, 1)."""
    x = 2166136261
    for n in v:
        x = ((x ^ (int(n) & 0xFFFFFFFF)) * 16777619) & 0xFFFFFFFF
    x ^= x >> 13
    x = (x * 0x5BD1E995) & 0xFFFFFFFF
    x ^= x >> 15
    return x / 2**32


# ---------------------------------------------------------------- noise and masks
def pnoise(seed, cells):
    """Tileable value noise over one 48 px tile: a cells x cells lattice that wraps."""
    g = np.array([[h(seed, i, j) for i in range(cells)] for j in range(cells)])
    step = T / cells
    ys, xs = np.mgrid[0:T, 0:T] + 0.5
    fx, fy = xs / step, ys / step
    x0, y0 = np.floor(fx).astype(int), np.floor(fy).astype(int)
    tx, ty = fx - x0, fy - y0
    sx, sy = tx * tx * (3 - 2 * tx), ty * ty * (3 - 2 * ty)
    x0 %= cells
    y0 %= cells
    x1, y1 = (x0 + 1) % cells, (y0 + 1) % cells
    a, b, c, d = g[y0, x0], g[y0, x1], g[y1, x0], g[y1, x1]
    return (a * (1 - sx) + b * sx) * (1 - sy) + (c * (1 - sx) + d * sx) * sy


def fbm(seed):
    return 0.6 * pnoise(seed, 4) + 0.3 * pnoise(seed + 7, 8) + 0.1 * pnoise(seed + 13, 16)


def shift(m, dx, dy, fill=False):
    """m moved by (dx, dy); uncovered cells get fill."""
    out = np.full_like(m, fill)
    H, W = m.shape
    ys = slice(max(dy, 0), H + min(dy, 0))
    xs = slice(max(dx, 0), W + min(dx, 0))
    ys2 = slice(max(-dy, 0), H + min(-dy, 0))
    xs2 = slice(max(-dx, 0), W + min(-dx, 0))
    out[ys, xs] = m[ys2, xs2]
    return out


def erode(m, k=1, diag=False):
    for _ in range(k):
        n = m & shift(m, 1, 0, True) & shift(m, -1, 0, True) & shift(m, 0, 1, True) & shift(m, 0, -1, True)
        if diag:
            n &= shift(m, 1, 1, True) & shift(m, -1, -1, True) & shift(m, 1, -1, True) & shift(m, -1, 1, True)
        m = n
    return m


def dilate(m, k=1, diag=False):
    return ~erode(~m, k, diag)


def edge_in(m, k=1, diag=False):
    """Inside pixels within k of the outside."""
    return m & ~erode(m, k, diag)


def below(m, k):
    """Pixels with an m pixel 1..k above them."""
    out = np.zeros_like(m)
    for d in range(1, k + 1):
        out |= shift(m, 0, d, False)
    return out


def above(m, k):
    out = np.zeros_like(m)
    for d in range(1, k + 1):
        out |= shift(m, 0, -d, False)
    return out


# ---------------------------------------------------------------- tiles as RGBA arrays
def blank():
    return np.zeros((T, T, 4), np.uint8)


def paint(img, mask, color, alpha=255):
    img[mask, :3] = color
    img[mask, 3] = alpha


def over(dst, src):
    """Alpha-composite src over dst (both RGBA uint8 arrays of the same size)."""
    sa = src[..., 3:4].astype(float) / 255
    da = dst[..., 3:4].astype(float) / 255
    oa = sa + da * (1 - sa)
    rgb = (src[..., :3] * sa + dst[..., :3] * da * (1 - sa)) / np.maximum(oa, 1e-6)
    out = np.zeros_like(dst)
    out[..., :3] = np.clip(rgb + 0.5, 0, 255).astype(np.uint8)
    out[..., 3] = np.clip(oa[..., 0] * 255 + 0.5, 0, 255).astype(np.uint8)
    return out


def stamp(mask, pts, x, y):
    """Sets pts (dx, dy) offset by (x, y) in mask when all of them fit (no wrapping, so no seams)."""
    H, W = mask.shape
    if all(0 <= x + dx < W and 0 <= y + dy < H for dx, dy in pts):
        for dx, dy in pts:
            mask[y + dy, x + dx] = True
        return True
    return False


def scatter(seed, n, margin=3, min_gap=8, tries=200):
    """Up to n well-spread points inside the tile (margin from its edges)."""
    pts = []
    for i in range(tries):
        if len(pts) >= n:
            break
        x = margin + int(h(seed, i, 1) * (T - 2 * margin))
        y = margin + int(h(seed, i, 2) * (T - 2 * margin))
        if all((x - a) ** 2 + (y - b) ** 2 >= min_gap ** 2 for a, b in pts):
            pts.append((x, y))
    return pts


def stipple(seed, density):
    ys, xs = np.mgrid[0:T, 0:T]
    v = np.vectorize(lambda x, y: h(seed, x, y))(xs, ys)
    return v < density


# ---------------------------------------------------------------- marks
TUFT = [(0, 0), (1, 1), (2, 0)]                                   # v
TUFT2 = [(0, 0), (1, 1), (2, 0), (3, 1), (4, 0)]                  # vv
WAVE = [(0, 1), (1, 0), (2, 0), (3, 0), (4, 1)]                   # a small arc
WAVE_L = [(0, 1), (1, 0), (2, 0), (3, 0), (4, 0), (5, 1)]
DUNE = [(0, 2), (1, 1), (2, 1), (3, 0), (4, 0), (5, 0), (6, 0), (7, 1), (8, 1), (9, 2)]
DUNE_S = [(0, 1), (1, 0), (2, 0), (3, 0), (4, 0), (5, 1)]
PLUS = [(1, 0), (0, 1), (1, 1), (2, 1), (1, 2)]
PEBBLE = [(0, 0), (1, 0)]
DOT = [(0, 0)]


def marks(seed, n, pattern, margin=3, min_gap=9):
    m = np.zeros((T, T), bool)
    for x, y in scatter(seed, n, margin, min_gap):
        stamp(m, pattern, x, y)
    return m


# ---------------------------------------------------------------- terrains
def mix(a, b, t):
    return tuple(int(round(x + (y - x) * t)) for x, y in zip(a, b))


KS = 1.4          # saturation scale: "still pastel, a notch less"


def tone(img):
    """The final colour pass: a little more saturated, a little darker; near-white stays white. Hue is kept."""
    a = np.asarray(img).astype(float) / 255
    rgb = a[..., :3]
    V = rgb.max(-1, keepdims=True)
    out = np.clip(V - (V - rgb) * KS, 0, 1)
    out *= 0.95 + 0.05 * V ** 6
    res = np.asarray(img).copy()
    res[..., :3] = np.clip(out * 255 + 0.5, 0, 255).astype(np.uint8)
    return res


class Terrain:
    def __init__(self, name, base, detail, line, fill, edge, amp=0.32, seed=0, **kw):
        self.name, self.base, self.detail, self.line = name, base, detail, line
        self.light = kw.pop("light", None) or mix(base, (255, 255, 255), 0.4)
        self.fill_fn, self.edge, self.amp = fill, edge, amp
        self.noise = fbm(1000 + seed)
        # edges: mostly broad waves (like the moon's plateau outline), a little finer wobble
        self.edge_noise = 0.7 * pnoise(2000 + seed, 3) + 0.3 * pnoise(2100 + seed, 6)
        self.kw = kw
        self._fills = {}

    def fill(self, variant=0):
        """The terrain's full 48 px texture (RGB); variant 0 is the one its edge tiles use."""
        if variant not in self._fills:
            img = np.zeros((T, T, 3), np.uint8)
            img[:] = self.base
            self.fill_fn(self, img, variant)
            self._fills[variant] = img
        return self._fills[variant]


def f_grass(t, img, v):
    img[stipple(11 + v, 0.016)] = t.detail
    img[stipple(12 + v, 0.010)] = t.light
    img[marks(20 + v * 31, 6, TUFT, 3, 10)] = t.detail
    img[marks(40 + v * 31, 2, TUFT2, 4, 12)] = t.detail
    img[marks(50 + v * 31, 3, TUFT, 3, 11) & (img[..., 0] == t.base[0])] = t.light


def f_meadow(t, img, v):
    f_grass(t, img, v)
    for i, (x, y) in enumerate(scatter(60 + v * 17, 5, 4, 10)):
        c = t.kw["flowers"][int(h(61 + v, i) * len(t.kw["flowers"]))]
        m = np.zeros((T, T), bool)
        if stamp(m, [(1, 0), (0, 1), (2, 1), (1, 2)], x, y):
            img[m] = c
            img[y + 1, x + 1] = t.kw["heart"]


def f_sand(t, img, v):
    img[stipple(70 + v, 0.022)] = t.detail
    img[stipple(71 + v, 0.012)] = t.light
    for x, y in scatter(80 + v * 13, 3, 4, 12):
        img[y, x:x + 2] = t.line
        img[y - 1, x:x + 2] = t.light
    img[marks(82 + v * 13, 2, WAVE, 5, 14)] = t.detail


def f_desert(t, img, v):
    img[stipple(90 + v, 0.012)] = t.detail
    for i, (x, y) in enumerate(scatter(95 + v * 7, 1 + (v % 2), 6, 22)):
        m = np.zeros((T, T), bool)
        pat = DUNE if h(96 + v, i) < 0.6 else DUNE_S
        if stamp(m, pat, x - 4, y):
            img[m] = t.line
            img[shift(m, 0, 1) & ~m] = t.detail   # a soft lee shadow under the crest


def f_snow(t, img, v):
    img[stipple(110 + v, 0.014)] = t.detail
    for i, (x, y) in enumerate(scatter(115 + v * 7, 2, 6, 18)):
        m = np.zeros((T, T), bool)
        if stamp(m, DUNE_S, x - 3, y):
            img[m] = t.detail
    img[marks(118 + v * 5, 1, PLUS, 4, 14)] = t.kw["sparkle"]


def f_ice(t, img, v):
    img[stipple(130 + v, 0.006)] = t.detail
    # two long cracks, one pixel wide, a light pixel beside each
    for i in range(2):
        x = 6 + int(h(131 + v, i) * 30)
        y = 6 + int(h(132 + v, i) * 30)
        dx = 1 if h(133 + v, i) < 0.5 else -1
        for s in range(10 + int(h(134 + v, i) * 6)):
            if 0 <= x < T and 0 <= y < T:
                img[y, x] = t.line
                if 0 <= y - 1:
                    img[y - 1, x] = t.kw["shine"]
            x += dx if h(135 + v, i, s) < 0.7 else 0
            y += 1 if h(136 + v, i, s) < 0.45 else 0


def f_water(t, img, v):
    img[stipple(140 + v, 0.008)] = t.detail
    img[marks(141 + v * 11, 4, WAVE, 4, 11)] = t.kw["shine"]
    img[marks(142 + v * 11, 3, WAVE_L, 4, 12)] = t.detail


def f_deep(t, img, v):
    img[marks(150 + v * 11, 2, WAVE, 5, 16)] = t.detail


def f_swamp(t, img, v):
    img[stipple(160 + v, 0.015)] = t.detail
    n = 0.7 * pnoise(161, 4) + 0.3 * pnoise(162, 8)
    pool = n > np.quantile(n, 0.84)
    img[pool] = t.kw["pool"]
    img[pool & below(~pool, 2)] = t.kw["pool_line"]      # the bank's shadow on the water
    img[pool & ~erode(pool)] = t.kw["pool_rim"]
    for i, (x, y) in enumerate(scatter(166 + v * 5, 2, 4, 12)):
        if pool[y, x]:
            m = np.zeros((T, T), bool)
            if stamp(m, [(0, 0), (1, 0), (-1, 1), (0, 1), (1, 1), (2, 1), (0, 2), (1, 2)], x, y):
                img[m] = t.kw["pad"]           # a lily pad
        else:
            m = np.zeros((T, T), bool)
            if stamp(m, [(0, 1), (0, 2), (0, 3), (2, 0), (2, 1), (2, 2), (2, 3), (4, 2), (4, 3)], x, y):
                img[m] = t.line                 # reeds


def f_ash(t, img, v):
    img[stipple(170 + v, 0.03)] = t.detail
    img[marks(171 + v * 7, 2, PEBBLE, 4, 14)] = t.line
    for x, y in scatter(172 + v * 7, 1, 6, 14):
        img[y, x] = t.kw["ember"]


def periodic_voronoi(seed, n):
    pts = [(h(seed, i, 1) * T, h(seed, i, 2) * T) for i in range(n)]
    ys, xs = np.mgrid[0:T, 0:T] + 0.5
    d1 = np.full((T, T), 1e9)
    d2 = np.full((T, T), 1e9)
    for px, py in pts:
        for ox in (-T, 0, T):
            for oy in (-T, 0, T):
                d = np.hypot(xs - px - ox, ys - py - oy)
                d2 = np.where(d < d1, d1, np.minimum(d2, d))
                d1 = np.minimum(d1, d)
    return d2 - d1


def f_magma(t, img, v):
    img[stipple(180 + v, 0.02)] = t.detail
    gap = periodic_voronoi(181, 4)
    crack = gap < 0.8
    img[crack] = t.kw["glow"]
    img[shift(crack, 0, 1, False) & ~crack] = t.line   # a dark lip under each crack


def f_lava(t, img, v):
    """Slow flow streaks: broken wavy lines, periodic across the tile's width, kept off its top and bottom."""
    xs = np.arange(T)
    for i, y0 in enumerate((9, 22, 36)):
        amp = 2 + 2 * h(190, i)
        ph = h(191, i) * 2 * math.pi
        k = 1 if i != 1 else 2
        ys = np.round(y0 + amp * np.sin(2 * math.pi * k * xs / T + ph)).astype(int)
        gap0 = int(h(192, i) * T)
        for x in xs:
            if (x - gap0) % T < 9:
                continue                                   # a break in the streak
            img[ys[x], x] = t.kw["shine"]
            img[ys[x] + 1, x] = t.detail
    for x, y in scatter(193 + v * 5, 2, 6, 16):
        img[y, x:x + 3] = t.kw["crust"]
        img[y + 1, x:x + 3] = t.line


def f_dirt(t, img, v):
    img[stipple(200 + v, 0.028)] = t.detail
    img[stipple(202 + v, 0.014)] = t.light
    for x, y in scatter(201 + v * 3, 4, 4, 11):
        img[y, x:x + 2] = t.line
        img[y - 1, x:x + 2] = t.light


def f_rock(t, img, v):
    img[stipple(210 + v, 0.024)] = t.detail
    img[stipple(212 + v, 0.012)] = t.light
    img[marks(211 + v * 3, 2, [(0, 0), (1, 0), (2, 0), (3, 1), (4, 1)], 4, 13)] = t.line
    for x, y in scatter(213 + v * 3, 3, 4, 12):
        img[y, x:x + 3] = t.line
        img[y - 1, x:x + 3] = t.light


TERRAINS = {}


def terrain(name, *a, **kw):
    TERRAINS[name] = Terrain(name, *a, seed=len(TERRAINS), **kw)


terrain("grass", (206, 224, 186), (188, 208, 168), (168, 192, 150), f_grass, "line")
terrain("meadow", (212, 228, 188), (192, 212, 170), (170, 194, 152), f_meadow, "soft",
        flowers=[(244, 214, 222), (246, 238, 196), (250, 250, 247)], heart=(240, 210, 150))
terrain("sand", (243, 234, 212), (228, 216, 190), (214, 200, 172), f_sand, "line")
terrain("desert", (241, 225, 194), (226, 207, 172), (214, 191, 156), f_desert, "line")
terrain("snow", (243, 246, 250), (223, 230, 239), (208, 217, 230), f_snow, "raised", sparkle=(255, 255, 255))
terrain("ice", (220, 236, 244), (204, 223, 236), (186, 208, 226), f_ice, "line", shine=(244, 250, 253))
terrain("water", (186, 213, 234), (170, 199, 226), (154, 186, 216), f_water, "water", shine=(226, 239, 248),
        foam=(236, 244, 250))
terrain("deep", (168, 198, 228), (156, 187, 220), (150, 180, 214), f_deep, "soft")
terrain("swamp", (198, 208, 174), (184, 196, 162), (156, 174, 138), f_swamp, "soft",
        pool=(184, 206, 200), pool_line=(170, 194, 190), pool_rim=(160, 184, 176), pad=(170, 200, 160))
terrain("ash", (206, 198, 202), (190, 182, 188), (168, 160, 168), f_ash, "soft", ember=(240, 168, 140))
terrain("magma", (176, 162, 172), (164, 150, 162), (146, 132, 146), f_magma, "line", glow=(244, 178, 148))
terrain("lava", (246, 186, 154), (238, 170, 140), (150, 136, 148), f_lava, "lava", amp=0.28,
        shine=(252, 220, 180), crust=(176, 162, 172), rim=(176, 162, 172), glow=(252, 212, 176))
terrain("dirt", (230, 216, 190), (216, 200, 172), (200, 182, 154), f_dirt, "line", amp=0.22)
terrain("rock", (210, 204, 214), (196, 190, 202), (176, 170, 186), f_rock, "line")


# ---------------------------------------------------------------- corner overlay tiles
M_PAD = 4


def corner_field(corners, noise, amp):
    tl, tr, bl, br = corners
    n = T + 2 * M_PAD
    idx = np.arange(n) - M_PAD
    u = np.clip((idx + 0.5) / T, 0, 1)
    s = u * u * (3 - 2 * u)
    sx, sy = s[None, :], s[:, None]
    f = (tl * (1 - sx) + tr * sx) * (1 - sy) + (bl * (1 - sx) + br * sx) * sy
    N = noise[np.ix_(idx % T, idx % T)]
    return f + amp * (N - 0.5) * 2


def overlay(name, corners, variant=0):
    """The terrain's tile with these corners (tl, tr, bl, br as 0/1) on a transparent background."""
    t = TERRAINS[name]
    if all(corners):
        img = blank()
        img[..., :3] = t.fill(variant)
        img[..., 3] = 255
        return img
    if not any(corners):
        return blank()
    F = corner_field(corners, t.edge_noise, t.amp)
    M = F >= 0.5
    n = T + 2 * M_PAD
    tex = t.fill(0)[np.ix_((np.arange(n) - M_PAD) % T, (np.arange(n) - M_PAD) % T)]
    img = np.zeros((n, n, 4), np.uint8)
    img[M, :3] = tex[M]
    img[M, 3] = 255
    e = t.edge
    if e == "line":
        paint(img, edge_in(M), t.line)
    elif e == "raised":
        paint(img, edge_in(M), t.line)
        sh = ~M & below(M, 2)
        paint(img, sh, (150, 166, 196), 70)
    elif e == "water":
        paint(img, M & below(~M, 3), t.detail)          # the bank's shadow on the water
        paint(img, edge_in(M), t.kw["foam"])
    elif e == "soft":
        ys, xs = np.mgrid[0:n, 0:n]
        band = edge_in(M, 2)
        img[band & ((xs + ys) % 2 == 0), 3] = 0          # dithered: deep water fades into the shallows
        img[edge_in(M, 1), 3] = 0
    elif e == "lava":
        rim = edge_in(M, 2)
        paint(img, rim, t.kw["rim"])
        paint(img, edge_in(M, 1), t.line)
        paint(img, edge_in(M, 3) & ~rim, t.kw["glow"])
    return img[M_PAD:-M_PAD, M_PAD:-M_PAD]


# ---------------------------------------------------------------- maps of corners
def corners_at(grid, x, y):
    """grid: vertex booleans (rows+1 x cols+1); the corners of cell (x, y)."""
    return (int(grid[y][x]), int(grid[y][x + 1]), int(grid[y + 1][x]), int(grid[y + 1][x + 1]))


def to_image(arr):
    return Image.fromarray(arr, "RGBA")


terrain("steppe", (226, 226, 186), (212, 212, 170), (196, 194, 152), f_grass, "soft")


# ---------------------------------------------------------------- shapes
from PIL import ImageDraw  # noqa: E402

YS, XS = np.mgrid[0:T, 0:T]


def poly(points, size=T):
    im = Image.new("L", (size, size), 0)
    ImageDraw.Draw(im).polygon(points, fill=255)
    return np.array(im) > 0


def ellipse(box, size=T):
    im = Image.new("L", (size, size), 0)
    ImageDraw.Draw(im).ellipse(box, fill=255)
    return np.array(im) > 0


def shadow_ellipse(img, box, rgba=(110, 130, 110, 60)):
    m = ellipse(box, img.shape[0])
    sh = np.zeros_like(img)
    paint(sh, m, rgba[:3], rgba[3])
    return over(img, sh)


ROCK = dict(light=(224, 219, 230), shade=(202, 196, 212), line=(158, 152, 174), strata=(188, 182, 200),
            snow=(249, 250, 253), snow_shade=(228, 233, 244))
MESA = dict(light=(238, 212, 188), shade=(222, 192, 170), line=(180, 150, 132), strata=(208, 178, 156),
            snow=None, snow_shade=None)
VOLC = dict(light=(196, 182, 190), shade=(178, 164, 174), line=(142, 128, 142), strata=(166, 152, 164),
            snow=None, snow_shade=None)
GROUND_SHADOW = (120, 128, 140, 55)


def mountain(v=0, pal=ROCK, snowline=11, size=T, scale=1.0):
    """A peak filling the tile's width: a lit left face, a shaded right face, a jagged snowcap, a soft shadow."""
    S = size
    img = np.zeros((S, S, 4), np.uint8)
    k = S / T
    ax = int((21 + h(300, v) * 7) * k)
    ay = int((3 + h(301, v) * 10) * k)
    base = S - 4
    pts = [(0, base), (int((6 + h(302, v) * 4) * k), int(36 * k)), (int(12 * k), int((26 + h(303, v) * 4) * k)),
           (ax - int(5 * k), ay + int(7 * k)), (ax, ay), (ax + int(4 * k), ay + int(5 * k)),
           (ax + int(9 * k), ay + int(12 * k)), (int(36 * k), int((25 + h(304, v) * 4) * k)),
           (int(41 * k), int(34 * k)), (S - 1, base)]
    img = shadow_ellipse(img, (int(2 * k), base - int(3 * k), S - int(3 * k), S - 1), GROUND_SHADOW)
    M = poly(pts, S)
    ys, xs = np.mgrid[0:S, 0:S]
    ridge = ax + (ys - ay) * 0.22
    shade = M & (xs > ridge)
    paint(img, M & ~shade, pal["light"])
    paint(img, shade, pal["shade"])
    # strata: a few short lines on the faces
    for i in range(int(3 * k) + 1):
        y = int((ay + 12 * k + h(305, v, i) * (base - ay - 16 * k)))
        x0 = int(4 * k + h(306, v, i) * (S - 18 * k))
        ln = int((4 + h(307, v, i) * 5) * k)
        for x in range(x0, x0 + ln):
            yy = y + (x - x0) // 3
            if 0 <= yy < S and 0 <= x < S and M[yy, x] and not edge_in(M)[yy, x]:
                img[yy, x, :3] = pal["strata"]
    if pal["snow"]:
        zig = (np.abs(((xs // int(3 * k + 1)) % 2) * 2 - 1) * k * 1.5).astype(int)
        cap = M & (ys < ay + snowline * k + zig)
        paint(img, cap & ~shade, pal["snow"])
        paint(img, cap & shade, pal["snow_shade"])
    paint(img, edge_in(M), pal["line"])
    paint(img, M & ~ridge_line(M, ridge, ays=ay) & False, pal["line"])
    return img


def ridge_line(M, ridge, ays):
    return np.zeros_like(M)


def volcano(v=0):
    pal = VOLC
    img = blank()
    img = shadow_ellipse(img, (2, 41, 45, 47), GROUND_SHADOW)
    pts = [(0, 44), (7, 34), (13, 22), (17, 13), (31, 13), (35, 22), (41, 34), (47, 44)]
    M = poly(pts)
    shade = M & (XS > 26 + (YS - 13) * 0.25)
    paint(img, M & ~shade, pal["light"])
    paint(img, shade, pal["shade"])
    crater = ellipse((17, 10, 31, 16))
    paint(img, crater, pal["line"])
    paint(img, erode(crater), (246, 186, 154))
    paint(img, erode(crater) & (YS <= 12), (252, 220, 180))
    # a lava streak down the lit face
    streak = np.zeros((T, T), bool)
    for y in range(15, 40):
        x = int(round(20 - (y - 15) * 0.28 + math.sin(y / 3.0) * 0.8))
        streak[y, x:x + 2] = True
    paint(img, streak & M, (246, 186, 154))
    paint(img, streak & M & ~shift(streak, 1, 0, False), (252, 220, 180))
    paint(img, edge_in(M) & ~crater, pal["line"])
    # a small puff of smoke
    for (cx, cy, r) in ((24, 6, 3), (28, 3, 2), (20, 4, 2)):
        m = ellipse((cx - r, cy - r, cx + r, cy + r))
        paint(img, m, (238, 234, 240))
        paint(img, edge_in(m) & (YS >= cy), (214, 208, 218))
    return img


def mesa(v=0, pal=MESA):
    """A flat-topped butte, banded."""
    img = blank()
    img = shadow_ellipse(img, (2, 41, 45, 47), (150, 130, 110, 55))
    top = 15 + int(h(390, v) * 6)
    pts = [(1, 44), (5, 38), (8, top + 4), (11, top), (36, top), (39, top + 3), (42, 37), (46, 44)]
    M = poly(pts)
    paint(img, M, pal["light"])
    paint(img, M & (XS > 30 + (YS - top) * 0.3), pal["shade"])
    cap = M & (YS <= top + 2)
    paint(img, cap, (246, 226, 206))
    for i, y in enumerate(range(top + 8, 44, 7)):
        paint(img, M & (YS == y) & ~edge_in(M), pal["strata"])
    paint(img, edge_in(M), pal["line"])
    return img


def hill(v=0, pal=None):
    pal = pal or dict(light=(200, 220, 180), shade=(186, 208, 168), line=(166, 190, 148))
    img = blank()
    img = shadow_ellipse(img, (3, 40, 44, 47), (120, 150, 110, 50))
    M = ellipse((2, 14 + int(h(320, v) * 6), 45, 70)) & (YS <= 43)
    paint(img, M, pal["light"])
    paint(img, M & (XS > 30 - (YS - 30) * 0.4) & (YS > 22), pal["shade"])
    paint(img, edge_in(M) & (YS < 43), pal["line"])
    for x, y in [(14, 28), (26, 24), (20, 35)]:
        m = np.zeros((T, T), bool)
        if stamp(m, TUFT, x, y) and M[y, x]:
            img[m, :3] = pal["line"]
    return img


LEAF = dict(fill=(178, 210, 170), shade=(160, 196, 156), hi=(200, 228, 192), line=(134, 168, 136),
            trunk=(204, 180, 160), trunk_line=(162, 136, 120))
PINE = dict(fill=(158, 196, 184), shade=(142, 182, 172), hi=(180, 212, 200), line=(112, 150, 142),
            trunk=(196, 172, 156), trunk_line=(156, 130, 116), snow=(248, 250, 253))
DEAD = dict(line=(150, 136, 146), fill=(184, 170, 178))


def tree_at(img, cx, by, r, pal=LEAF):
    """A round tree whose trunk foot is at (cx, by), canopy radius r."""
    img = shadow_ellipse(img, (cx - r, by - 2, cx + r, by + 2), (110, 140, 110, 60))
    t = blank()
    trunk = (XS >= cx - 1) & (XS <= cx + 1) & (YS >= by - r) & (YS <= by)
    paint(t, trunk, pal["trunk"])
    paint(t, edge_in(trunk), pal["trunk_line"])
    cy = by - r - 3
    can = ellipse((cx - r, cy - r, cx + r, cy + r))
    paint(t, can, pal["fill"])
    paint(t, can & ~shift(can, -3, -3, False), pal["shade"])       # the lower right, away from the light
    hi = ellipse((cx - r + 2, cy - r + 2, cx - 1, cy - 1)) & can & ~shift(can, 2, 2, False) & False
    paint(t, can & ellipse((cx - r + 3, cy - r + 3, cx - r + 7, cy - r + 6)), pal["hi"])
    paint(t, edge_in(can), pal["line"])
    return over(img, t)


def trees(v=0, n=3):
    img = blank()
    spots = {
        3: [(15, 24, 8), (34, 26, 8), (24, 42, 9)],
        2: [(16, 30, 9), (33, 40, 9)],
        4: [(13, 22, 7), (35, 20, 7), (23, 34, 8), (40, 42, 7)],
        1: [(24, 40, 11)],
    }[n]
    for i, (cx, by, r) in enumerate(spots):
        cx += int((h(330, v, i) - 0.5) * 4)
        img = tree_at(img, cx, by, r)
    return img


def pine_at(img, cx, by, height=26, snowy=False, pal=PINE):
    img = shadow_ellipse(img, (cx - 7, by - 2, cx + 7, by + 2), (110, 140, 130, 60))
    t = blank()
    trunk = (XS >= cx - 1) & (XS <= cx) & (YS >= by - 4) & (YS <= by)
    paint(t, trunk, pal["trunk"])
    top = by - height
    M = np.zeros((T, T), bool)
    tiers = 3
    for i in range(tiers):
        ty = top + i * (height - 4) // tiers
        w = 4 + i * 3
        M |= poly([(cx, ty), (cx - w, ty + 9), (cx + w, ty + 9)])
    paint(t, M, pal["fill"])
    paint(t, M & (XS > cx), pal["shade"])
    if snowy:
        cap = M & below(~M, 2)
        paint(t, cap, pal["snow"])
    paint(t, edge_in(M), pal["line"])
    paint(t, edge_in(trunk) & ~M, pal["trunk_line"])
    return over(img, t)


def pines(v=0, snowy=False, n=3):
    img = blank()
    spots = {3: [(14, 26, 22), (33, 24, 22), (24, 44, 26)], 2: [(15, 34, 26), (33, 44, 26)], 1: [(24, 44, 34)]}[n]
    for i, (cx, by, ht) in enumerate(spots):
        img = pine_at(img, cx + int((h(340, v, i) - 0.5) * 4), by, ht, snowy)
    return img


def cactus(v=0):
    img = blank()
    pal = dict(fill=(186, 214, 178), shade=(170, 200, 164), hi=(206, 230, 198), line=(140, 172, 140))
    cx, by = 22 + int(h(350, v) * 5), 40
    img = shadow_ellipse(img, (cx - 7, by - 2, cx + 8, by + 3), (150, 130, 100, 60))
    M = ellipse((cx - 3, by - 24, cx + 3, by - 16)) | ((XS >= cx - 3) & (XS <= cx + 3) & (YS >= by - 20) & (YS <= by))
    ly = by - 13 + int(h(351, v) * 4)
    M |= (XS >= cx - 9) & (XS <= cx - 3) & (YS >= ly) & (YS <= ly + 3)
    M |= ellipse((cx - 10, ly - 9, cx - 6, ly + 2))
    ry = by - 17 + int(h(352, v) * 4)
    M |= (XS >= cx + 3) & (XS <= cx + 9) & (YS >= ry + 2) & (YS <= ry + 5)
    M |= ellipse((cx + 6, ry - 6, cx + 10, ry + 4))
    paint(img, M, pal["fill"])
    paint(img, M & (XS > cx + 1) & ~((XS > cx + 3) & (YS < ry + 6)), pal["shade"])
    paint(img, M & (XS == cx - 1) & (YS > by - 22) & (YS < by - 2), pal["hi"])
    paint(img, edge_in(M), pal["line"])
    return img


def palm(v=0):
    img = blank()
    bx, by = 20 + int(h(360, v) * 6), 43
    img = shadow_ellipse(img, (bx - 9, by - 2, bx + 9, by + 2), (110, 130, 110, 60))
    t = blank()
    trunk = np.zeros((T, T), bool)
    tx = bx
    for i in range(20):
        y = by - i
        x = int(round(bx + (i / 20) ** 2 * 6))
        trunk[y, x - 1:x + 2] = True
        tx = x
    ty = by - 20
    paint(t, trunk, (214, 192, 168))
    paint(t, trunk & ((YS % 3) == 0), (188, 164, 142))
    leaves = np.zeros((T, T), bool)
    for ang in (-170, -130, -60, -20, 25, -95):
        a = math.radians(ang)
        pts = []
        for s in range(13):
            px = tx + math.cos(a) * s
            py = ty + math.sin(a) * s * 0.7 + (s * s) * 0.06
            pts.append((px, py))
        for i, (px, py) in enumerate(pts):
            w = 1.6 if 2 < i < 10 else 0.9
            leaves |= ((XS - px) ** 2 + (YS - py) ** 2) <= w * w
    paint(t, leaves, LEAF["fill"])
    paint(t, leaves & (YS > ty + 1), LEAF["shade"])
    paint(t, edge_in(leaves), LEAF["line"])
    paint(t, edge_in(trunk) & ~leaves, (176, 150, 128))
    return over(img, t)


def rocks(v=0, pal=None):
    pal = pal or dict(fill=(218, 212, 222), shade=(200, 194, 208), line=(164, 158, 176), hi=(234, 230, 238))
    img = blank()
    for i, (cx, cy, rw, rh) in enumerate([(18, 32, 7, 5), (30, 36, 5, 4), (24, 24, 4, 3)][: 2 + (v % 2)]):
        cx += int((h(370, v, i) - 0.5) * 6)
        img = shadow_ellipse(img, (cx - rw, cy + rh - 2, cx + rw + 1, cy + rh + 2), GROUND_SHADOW)
        t = blank()
        M = ellipse((cx - rw, cy - rh, cx + rw, cy + rh))
        paint(t, M, pal["fill"])
        paint(t, M & ~shift(M, -2, -2, False), pal["shade"])
        paint(t, M & ellipse((cx - rw + 2, cy - rh + 1, cx - 1, cy - 1)) & ~edge_in(M), pal["hi"])
        paint(t, edge_in(M), pal["line"])
        img = over(img, t)
    return img


def dead_tree(v=0):
    img = blank()
    cx, by = 23 + int(h(380, v) * 4), 42
    img = shadow_ellipse(img, (cx - 6, by - 2, cx + 6, by + 2), GROUND_SHADOW)
    t = blank()
    M = (XS >= cx - 1) & (XS <= cx + 1) & (YS >= by - 22) & (YS <= by)
    for (x0, y0, dx, dy, n) in [(cx, by - 14, -1, -1, 7), (cx, by - 18, 1, -1, 6), (cx - 4, by - 18, -1, -2, 3),
                                (cx + 4, by - 22, 1, -1, 3), (cx, by - 22, 0, -1, 4)]:
        x, y = x0, y0
        for i in range(n):
            M[y, x] = True
            M[y, x + 1] = True
            x += dx if i % abs(dy) == 0 else 0
            y += -1 if dy < 0 else 0
    paint(t, M, DEAD["fill"])
    paint(t, edge_in(M) & (XS > cx), DEAD["line"])
    return over(img, t)


# ---------------------------------------------------------------- side-matched channels (rivers, paths)
def channel_mask(sides, half, wobble=0.0):
    """sides (n, e, s, w) as 0/1: a channel half-width `half` from the centre to each connected side. A straight
    channel meanders by `wobble` px (signed), back to the centre at both tile edges so neighbours meet."""
    n, e, s, w = sides
    c = T / 2
    ys, xs = YS + 0.5, XS + 0.5
    if wobble and sides in ((1, 0, 1, 0), (0, 1, 0, 1)):
        if sides == (1, 0, 1, 0):
            return np.abs(xs - (c + wobble * np.sin(np.pi * ys / T))) <= half
        return np.abs(ys - (c + wobble * np.sin(np.pi * xs / T))) <= half
    conn = [d for d, f in zip("nesw", sides) if f]
    M = np.zeros((T, T), bool)
    corner = {("n", "e"): (T, 0), ("e", "s"): (T, T), ("s", "w"): (0, T), ("n", "w"): (0, 0)}
    arcs = [(a, b) for (a, b) in corner if a in conn and b in conn]
    straight = {"n": (np.abs(xs - c) <= half) & (ys <= c), "s": (np.abs(xs - c) <= half) & (ys >= c),
                "e": (np.abs(ys - c) <= half) & (xs >= c), "w": (np.abs(ys - c) <= half) & (xs <= c)}
    if len(conn) == 2 and len(arcs) == 1:
        (a, b), = arcs
        px, py = corner[(a, b)]
        return np.abs(np.hypot(xs - px, ys - py) - c) <= half
    for d in conn:
        M |= straight[d]
    if len(conn) >= 3:
        # round the junction's inner corners: a small fillet where two arms meet
        r = 5
        for (a, b) in arcs:
            px = c + (half + r) * (1 if "e" in (a, b) else -1)
            py = c + (half + r) * (1 if "s" in (a, b) else -1)
            box = (np.abs(xs - px) <= r) & (np.abs(ys - py) <= r)
            M |= box & (np.hypot(xs - px, ys - py) > r) & \
                (np.sign(xs - px) == -np.sign(px - c)) & (np.sign(ys - py) == -np.sign(py - c))
    if len(conn) <= 1:
        r = half + (3 if not conn else 0)
        M |= np.hypot(xs - c, ys - c) <= r
    return M


def river(sides, wobble=0.0):
    t = TERRAINS["water"]
    M = channel_mask(sides, 11, wobble)
    img = blank()
    paint(img, M, (0, 0, 0))
    img[M, :3] = t.fill(0)[M]
    paint(img, M & below(~M, 3) & ~edge_in(M), t.detail)    # the bank's shadow on the water
    # no foam where the channel leaves the tile: an edge pixel on the tile border with the channel continuing
    foam = edge_in(M)
    for d, f in zip("nesw", sides):
        if f:
            if d == "n": foam[0, :] &= ~M[0, :]
            if d == "s": foam[-1, :] &= ~M[-1, :]
            if d == "e": foam[:, -1] &= ~M[:, -1]
            if d == "w": foam[:, 0] &= ~M[:, 0]
    # the border rows are "outside" only for sides that aren't connected; edge_in treats the tile edge as inside
    border = np.zeros((T, T), bool)
    if not sides[0]: border[0, :] = True
    if not sides[2]: border[-1, :] = True
    if not sides[1]: border[:, -1] = True
    if not sides[3]: border[:, 0] = True
    foam |= M & border
    paint(img, foam, t.kw["foam"])
    return img


def path(sides, wobble=0.0):
    t = TERRAINS["dirt"]
    M = channel_mask(sides, 6, wobble)
    img = blank()
    img[M, :3] = t.fill(0)[M]
    img[M, 3] = 255
    border = np.zeros((T, T), bool)
    if not sides[0]: border[0, :] = True
    if not sides[2]: border[-1, :] = True
    if not sides[1]: border[:, -1] = True
    if not sides[3]: border[:, 0] = True
    e = edge_in(M)
    for d, f, sl in zip("nesw", sides, [(0, slice(None)), (slice(None), -1), (-1, slice(None)), (slice(None), 0)]):
        if f:
            e[sl] &= ~M[sl]
    paint(img, (e | (M & border)), t.line)
    return img


def bridge(horizontal=True):
    """Planks across a north-south river (horizontal=True: the way runs east-west)."""
    img = blank()
    deck = (XS >= 6) & (XS <= 41) & (YS >= 17) & (YS <= 30)
    sh = blank()
    paint(sh, (XS >= 8) & (XS <= 41) & (YS >= 31) & (YS <= 33), (90, 110, 140), 60)
    img = over(img, sh)
    paint(img, deck, (228, 210, 184))
    paint(img, deck & (XS % 4 == 1), (212, 192, 166))
    paint(img, deck & ((YS == 17) | (YS == 30)), (186, 162, 138))
    paint(img, deck & ((XS == 6) | (XS == 41)), (186, 162, 138))
    for x in (7, 23, 39):
        paint(img, (XS >= x) & (XS <= x + 2) & (YS >= 14) & (YS <= 17), (196, 172, 148))
        paint(img, (XS >= x) & (XS <= x + 2) & (YS == 14), (176, 150, 126))
    if not horizontal:
        img = np.ascontiguousarray(np.transpose(img, (1, 0, 2)))
    return img


def lava_flow(sides, wobble=0.0):
    """A narrow lava stream: crusted banks, the lava's flow lines inside."""
    t = TERRAINS["lava"]
    M = channel_mask(sides, 8, wobble)
    img = blank()
    img[M, :3] = t.fill(0)[M]
    img[M, 3] = 255
    border = np.zeros((T, T), bool)
    for d, f, sl in zip("nesw", sides, [(0, slice(None)), (slice(None), -1), (-1, slice(None)), (slice(None), 0)]):
        if not f:
            border[sl] = True
    def edge(k):
        e = edge_in(M, k)
        for d, f, sl in zip("nesw", sides, [(0, slice(None)), (slice(None), -1), (-1, slice(None)), (slice(None), 0)]):
            if f:
                pass
        return e
    # edges against the tile border don't count where the stream continues: rebuild with a padded mask
    P = np.pad(M, 3, mode="constant")
    for d, f in zip("nesw", sides):
        if f:
            if d == "n": P[:3, 3:-3] = M[0:1, :]
            if d == "s": P[-3:, 3:-3] = M[-1:, :]
            if d == "e": P[3:-3, -3:] = M[:, -1:]
            if d == "w": P[3:-3, :3] = M[:, :1]
    rim = edge_in(P, 2)[3:-3, 3:-3] & M
    glow = edge_in(P, 3)[3:-3, 3:-3] & M & ~rim
    line = edge_in(P, 1)[3:-3, 3:-3] & M
    paint(img, rim, t.kw["rim"])
    paint(img, line, t.line)
    paint(img, glow, t.kw["glow"])
    return img


def big_volcano():
    """A 2x2 volcano: 96 px, cut into four tiles (tl, tr, bl, br)."""
    S = 2 * T
    ys, xs = np.mgrid[0:S, 0:S]
    img = np.zeros((S, S, 4), np.uint8)
    pal = VOLC
    img = shadow_ellipse(img, (4, 84, 92, 95), GROUND_SHADOW)
    pts = [(1, 90), (10, 76), (20, 58), (28, 40), (35, 28), (61, 28), (68, 40), (76, 58), (86, 76), (95, 90)]
    M = poly(pts, S)
    shade = M & (xs > 52 + (ys - 28) * 0.3)
    paint(img, M & ~shade, pal["light"])
    paint(img, shade, pal["shade"])
    for i, y in enumerate((48, 62, 74)):
        x0 = 24 + i * 9
        for x in range(x0, x0 + 9):
            yy = y + (x - x0) // 4
            img[yy, x, :3] = pal["strata"]
    crater = ellipse((34, 22, 62, 34), S)
    inner = erode(crater)
    paint(img, crater, pal["line"])
    paint(img, inner, (246, 186, 154))
    paint(img, inner & (ys <= 26), (252, 220, 180))
    streak = np.zeros((S, S), bool)
    for y in range(33, 92):
        x = int(round(42 - (y - 33) * 0.32 + np.sin(y / 4.0) * 1.2))
        streak[y, x:x + 3] = True
    paint(img, streak & M, (246, 186, 154))
    paint(img, streak & M & ~shift(streak, 1, 0, False), (252, 220, 180))
    paint(img, streak & M & ~shift(streak, -1, 0, False), (236, 164, 136))
    paint(img, edge_in(M) & ~crater, pal["line"])
    # the streak spills off the cone into a stream leaving the bottom-left tile at its centre
    spill = lava_flow((1, 0, 1, 0))
    rows = slice(T - 10, T)
    img[T + 38:2 * T, :T] = over(img[T + 38:2 * T, :T], spill[rows])
    for (cx, cy, r) in ((48, 14, 6), (56, 8, 4), (41, 9, 4), (50, 3, 3)):
        m = ellipse((cx - r, cy - r, cx + r, cy + r), S)
        paint(img, m, (238, 234, 240))
        paint(img, edge_in(m) & (ys >= cy), (214, 208, 218))
    return [img[:T, :T], img[:T, T:], img[T:, :T], img[T:, T:]]


def big_mountain(v=0):
    img = mountain(v, ROCK, snowline=11, size=2 * T)
    return [img[:T, :T], img[:T, T:], img[T:, :T], img[T:, T:]]
