"""terra: the organic terrain renderer for the world pass.

The layout is a WORLD-space map of cell levels (one level = 48 px of cliff), terrains painted on cell corners, and
objects (sprite.Sprite). Rendering projects it in 3/4 view: a point at height z shows z px higher on screen, so a
plateau's top lands where an old screen-space layout drew it, with its walls hanging below its rims.

Contours are organic: a pixel's level is the weighted top-quantile of the four nearest cell centres (smoothstep
weights) against a noisy threshold, so jogs become curves and diagonals, corners round off and rims break up,
while nested levels stay nested and walls of several levels stay one wall. Walls are toned by the way they face
(light from the upper left), banded by rock layers, cracked, ledged with tufts, fringed at the rim and lined at the
foot, with rubble below. Plateaus cast shadows on lower ground; objects cast shadows from their Sprite meta; a
z-buffer by world row keeps terrain in front of the objects behind it. Water on a rim falls as a waterfall.
"""
import sys

sys.path.insert(0, ".")
import functools

import numpy as np
from PIL import Image

import mtn
import ow
import sprite
from ow import TERRAINS, below, edge_in, mix

T = 48
LV = 48                                   # px of wall per level
LIGHT = np.array([-0.898, -0.439])        # towards the light on the ground plane: the upper left
SUN = 1 / sprite.SV[1]                    # px of height per (2, 1) px step of a sun ray: shadows match sprites'
TERRAIN_SHADE = 0.85                      # how dark terrain shadows are, as a share of a sprite's full shadow
WATERY = ("water", "deep")

# ---------------------------------------------------------------- cliff styles (pre-tone colours)
STY = {k: dict(v) for k, v in mtn.STYLES.items()}


def _set(name, **kw):
    STY.setdefault(name, {}).update(kw)


_set("earth", period=12, keep=0.5, cracks=0.025, tuft=(176, 200, 156), fringe="grass", band=None)
_set("rock", period=19, keep=0.55, cracks=0.06, tuft=None, fringe="rock", band=None)
_set("grassrock", period=19, keep=0.55, cracks=0.06, tuft=(176, 200, 156), fringe="grass", band=None)
_set("snow", period=18, keep=0.5, cracks=0.05, tuft=(250, 252, 255), fringe="snow", band=None)
_set("mesa", top="desert", rim=(190, 150, 128), lip=(250, 236, 216), rim_shade=(226, 198, 176),
     face=(232, 196, 172), face_light=(244, 214, 192), face_dark=(214, 176, 156), crevice=(196, 156, 138),
     line=(170, 130, 116), tread=(240, 220, 198), tread_hi=(250, 236, 216), riser=(214, 186, 164),
     period=14, keep=0.85, cracks=0.03, tuft=None, fringe="sand", band=(222, 180, 158))
_set("sandstone", top="dirt", rim=(186, 160, 128), lip=(248, 236, 214), rim_shade=(224, 206, 178),
     face=(236, 214, 184), face_light=(246, 228, 202), face_dark=(218, 194, 166), crevice=(198, 172, 144),
     line=(174, 148, 124), tread=(242, 226, 200), tread_hi=(250, 238, 218), riser=(216, 196, 168),
     period=10, keep=0.45, cracks=0.04, tuft=None, fringe="sand", band=(228, 204, 174))
_set("volc", top="ash", rim=(146, 132, 148), lip=(214, 204, 212), rim_shade=(180, 168, 180),
     face=(176, 162, 176), face_light=(194, 182, 194), face_dark=(158, 144, 160), crevice=(138, 124, 142),
     line=(116, 102, 122), tread=(196, 186, 196), tread_hi=(214, 206, 214), riser=(170, 158, 172),
     period=30, keep=0.3, cracks=0.11, tuft=None, fringe="rock", band=None)
_set("chalk", top="grass", rim=(146, 170, 130), lip=(226, 238, 210), rim_shade=(184, 204, 168),
     face=(234, 232, 226), face_light=(246, 245, 240), face_dark=(214, 212, 206), crevice=(190, 188, 184),
     line=(160, 156, 156), tread=(240, 238, 232), tread_hi=(250, 249, 246), riser=(212, 208, 202),
     period=24, keep=0.4, cracks=0.05, tuft=(176, 200, 156), fringe="grass", band=None)
_set("ice", top="snow", rim=(168, 194, 222), lip=(255, 255, 255), rim_shade=(214, 230, 242),
     face=(206, 226, 242), face_light=(228, 240, 250), face_dark=(184, 206, 228), crevice=(162, 188, 216),
     line=(138, 166, 198), tread=(236, 244, 250), tread_hi=(250, 252, 255), riser=(200, 218, 234),
     period=16, keep=0.6, cracks=0.05, tuft=(250, 252, 255), fringe="snow", band=(196, 218, 238))
for _k, _f in dict(earth=(24, 13, 0.28, 0.5), rock=(30, 15, 0.85, 0.8), grassrock=(30, 15, 0.85, 0.8),
                   snow=(28, 17, 0.85, 0.8), mesa=(44, 12, 0.45, 0.45), sandstone=(38, 10, 0.45, 0.5),
                   volc=(11, 54, 0.9, 0.85), chalk=(32, 22, 0.35, 0.45), ice=(22, 30, 0.6, 0.6)).items():
    STY[_k]["facet"] = _f          # (width, height, border share, shading share) of the rock facets
for _k, _b in dict(earth=(22, 0.25, 0.45), rock=(40, 0.3, 0.55), grassrock=(40, 0.3, 0.55), snow=(40, 0.28, 0.5),
                   mesa=(48, 0.22, 0.4), sandstone=(40, 0.3, 0.45), volc=(12, 0.8, 0.8), chalk=(44, 0.2, 0.4),
                   ice=(32, 0.35, 0.5)).items():
    STY[_k]["block"] = _b          # (block width, joint share, shading share) of the rock layers
STY["volc"]["columns"] = True      # basalt: tall facets instead of layers
NAMES = list(STY)
FALL = dict(fill=(198, 224, 242), streak=(238, 247, 252), shine=(216, 235, 248), line=(150, 182, 212),
            lip=(244, 250, 253), foam=(248, 252, 255))


# ---------------------------------------------------------------- hashing and noise, anchored in world px
def hash2(ix, iy, seed=0):
    ix = np.asarray(ix, np.int64)
    iy = np.asarray(iy, np.int64)
    x = (ix * 374761393 + iy * 668265263 + (seed * 1442695041) % 4294967296) & 0xFFFFFFFF
    x = ((x ^ (x >> 13)) * 1274126177) & 0xFFFFFFFF
    x = (x ^ (x >> 16)) & 0xFFFFFFFF
    return x / 4294967296.0


def hash1(ix, seed=0):
    return hash2(ix, 7, seed)


def smooth(t):
    return t * t * (3 - 2 * t)


def vnoise(x0, y0, w, h, cell, seed):
    """Value noise in [0, 1) over the px rect, lattice every `cell` px, smoothstep interpolation."""
    xs = (np.arange(x0, x0 + w) + 0.5) / cell
    ys = (np.arange(y0, y0 + h) + 0.5) / cell
    ix = np.floor(xs).astype(np.int64)
    iy = np.floor(ys).astype(np.int64)
    sx = smooth(xs - ix)
    sy = smooth(ys - iy)
    gx = np.arange(ix[0], ix[-1] + 2)
    gy = np.arange(iy[0], iy[-1] + 2)
    G = hash2(gx[None, :], gy[:, None], seed)
    a = G[:, ix - gx[0]] * (1 - sx) + G[:, ix - gx[0] + 1] * sx
    return (a[iy - gy[0]] * (1 - sy)[:, None] + a[iy - gy[0] + 1] * sy[:, None]).astype(np.float32)


def vnoise_pts(xs, ys, cell, seed):
    u = (np.asarray(xs, float) + 0.5) / cell
    v = (np.asarray(ys, float) + 0.5) / cell
    i, j = np.floor(u).astype(np.int64), np.floor(v).astype(np.int64)
    su, sv = smooth(u - i), smooth(v - j)
    a = hash2(i, j, seed) * (1 - su) + hash2(i + 1, j, seed) * su
    b = hash2(i, j + 1, seed) * (1 - su) + hash2(i + 1, j + 1, seed) * su
    return a * (1 - sv) + b * sv


NOISE = ((0.14, 170, 11), (0.13, 61, 12), (0.07, 19, 13))
NOISE_GAIN = 1.6                          # contour noise is measured against the half-tile grid
FINE = 24                                 # the level grid after corner cutting: half a tile
WARP = ((30, 300, 31), (9, 90, 33))       # (amplitude px, lattice px, seed): bends walls on a large scale


def contour_noise(x0, y0, w, h):
    n = np.zeros((h, w), np.float32)
    for amp, cell, seed in NOISE:
        n += amp * (vnoise(x0, y0, w, h, cell, seed) - 0.5) * 2
    n -= np.clip((vnoise(x0, y0, w, h, 15, 14) - 0.80) * 2.6, 0, None)      # bites out of rims
    n += np.clip((vnoise(x0, y0, w, h, 23, 15) - 0.82) * 2.0, 0, None)      # little outcrops
    return n


def contour_noise_pts(xs, ys):
    n = 0
    for amp, cell, seed in NOISE:
        n = n + amp * (vnoise_pts(xs, ys, cell, seed) - 0.5) * 2
    n = n - np.clip((vnoise_pts(xs, ys, 15, 14) - 0.80) * 2.6, 0, None)
    n = n + np.clip((vnoise_pts(xs, ys, 23, 15) - 0.82) * 2.0, 0, None)
    return n


def facets(gx, z, sx, sz, seed):
    """Voronoi rock facets on a wall, in (world x, height) px: for each point the nearest and second nearest seed
    distances (in facet units), the nearest seed's id, and the offset from it (in facet units, z up)."""
    cx = np.floor(gx / sx).astype(np.int64)
    cz = np.floor(z / sz).astype(np.int64)
    d1 = np.full(gx.shape, 9.0)
    d2 = np.full(gx.shape, 9.0)
    fid = np.zeros(gx.shape, np.int64)
    ox_ = np.zeros(gx.shape)
    oz_ = np.zeros(gx.shape)
    for ox in (-1, 0, 1):
        for oz in (-1, 0, 1):
            ix, iz = cx + ox, cz + oz
            px = (ix + 0.12 + 0.76 * hash2(ix, iz, seed)) * sx
            pz = (iz + 0.12 + 0.76 * hash2(ix, iz, seed + 1)) * sz
            ddx, ddz = (gx - px) / sx, (z - pz) / sz
            d = np.hypot(ddx, ddz)
            closer = d < d1
            d2 = np.where(closer, d1, np.minimum(d2, d))
            d1 = np.where(closer, d, d1)
            fid = np.where(closer, ix * 7919 + iz * 104729, fid)
            ox_ = np.where(closer, ddx, ox_)
            oz_ = np.where(closer, ddz, oz_)
    return d1, d2, fid, ox_, -oz_ * -1


def clean_levels(Hl, r=2):
    """Drop slivers and specks narrower than 2r+1 px from every level, and fill nicks as narrow (an opening and a
    closing per level; both keep nested levels nested)."""
    ks = np.unique(Hl)
    if len(ks) <= 1:
        return Hl
    out = np.full_like(Hl, ks[0])
    for k in ks[1:]:
        m = Hl >= k
        m = ow.dilate(ow.erode(m, r), r)
        m = ow.erode(ow.dilate(m, r), r)
        out[m] = k
    return out


def box_blur(a, r):
    k = 2 * r + 1
    p = np.pad(a, r, mode="edge")
    c = np.pad(np.cumsum(np.cumsum(p, 0, dtype=np.float64), 1), ((1, 0), (1, 0)))
    return ((c[k:, k:] - c[:-k, k:] - c[k:, :-k] + c[:-k, :-k]) / (k * k)).astype(np.float32)


# ---------------------------------------------------------------- fields
def _corners(arr, X0, Y0, w, h, centre=True):
    """The four neighbours' values and smoothstep weights for every px of a rect: cell centres (centre=True) or
    cell corners / vertices (centre=False)."""
    off = 0.5 if centre else 0.0
    u = (np.arange(X0, X0 + w) + 0.5) / T - off
    v = (np.arange(Y0, Y0 + h) + 0.5) / T - off
    i0 = np.floor(u).astype(np.int64)
    j0 = np.floor(v).astype(np.int64)
    su = smooth(u - i0).astype(np.float32)
    sv = smooth(v - j0).astype(np.float32)
    Hc, Wc = arr.shape
    ia, ib = np.clip(i0, 0, Wc - 1), np.clip(i0 + 1, 0, Wc - 1)
    ja, jb = np.clip(j0, 0, Hc - 1), np.clip(j0 + 1, 0, Hc - 1)
    ra, rb = arr[ja], arr[jb]
    vals = (ra[:, ia], ra[:, ib], rb[:, ia], rb[:, ib])
    wts = (np.outer(1 - sv, 1 - su), np.outer(1 - sv, su), np.outer(sv, 1 - su), np.outer(sv, su))
    return vals, wts


def interp(arr, X0, Y0, w, h, centre=True):
    vals, wts = _corners(arr, X0, Y0, w, h, centre)
    return sum(a.astype(np.float32) * b for a, b in zip(vals, wts))


def chamfer(L, calm, passes=((0.8, 101, True), (0.42, 102, True), (0.5, 103, False))):
    """Corner cutting on the half-tile grid: convex corners are cut (a second pass cuts some again) and some concave
    corners are filled, so plateaus get diagonal and rounded corners of a half to a whole tile. Calm cells
    (passages, bridges) keep theirs."""
    H2, W2 = L.shape
    jj, ii = np.mgrid[0:H2, 0:W2]
    still = calm >= 0.5
    for p, seed, conv in passes:
        P = np.pad(L, 1, mode="edge")
        n, s, w, e = P[:-2, 1:-1], P[2:, 1:-1], P[1:-1, :-2], P[1:-1, 2:]
        if conv:
            v = np.maximum(np.where(n < L, n, -999), np.where(s < L, s, -999))
            hz = np.maximum(np.where(w < L, w, -999), np.where(e < L, e, -999))
            m = (v > -999) & (hz > -999)
            tgt = np.maximum(v, hz)
        else:
            v = np.minimum(np.where(n > L, n, 999), np.where(s > L, s, 999))
            hz = np.minimum(np.where(w > L, w, 999), np.where(e > L, e, 999))
            m = (v < 999) & (hz < 999)
            tgt = np.minimum(v, hz)
        m &= (hash2(ii, jj, seed) < p) & ~still
        L = np.where(m, tgt, L)
    return L.astype(np.int16)


def fine_corners(L2, X, Y):
    """The four half-tile cells around each (warped) point, and their smoothstep weights."""
    u = (X + 0.5) / FINE - 0.5
    v = (Y + 0.5) / FINE - 0.5
    i0 = np.floor(u).astype(np.int32)
    j0 = np.floor(v).astype(np.int32)
    su = smooth(u - i0).astype(np.float32)
    sv = smooth(v - j0).astype(np.float32)
    H2, W2 = L2.shape
    ia, ib = np.clip(i0, 0, W2 - 1), np.clip(i0 + 1, 0, W2 - 1)
    ja, jb = np.clip(j0, 0, H2 - 1), np.clip(j0 + 1, 0, H2 - 1)
    vals = (L2[ja, ia], L2[ja, ib], L2[jb, ia], L2[jb, ib])
    wts = ((1 - su) * (1 - sv), su * (1 - sv), (1 - su) * sv, su * sv)
    return vals, wts


def interp_pts(arr, xs, ys):
    u, v = (xs + 0.5) / T - 0.5, (ys + 0.5) / T - 0.5
    i0, j0 = np.floor(u).astype(np.int64), np.floor(v).astype(np.int64)
    su, sv = smooth(u - i0), smooth(v - j0)
    Hc, Wc = arr.shape
    ia, ib = np.clip(i0, 0, Wc - 1), np.clip(i0 + 1, 0, Wc - 1)
    ja, jb = np.clip(j0, 0, Hc - 1), np.clip(j0 + 1, 0, Hc - 1)
    return (arr[ja, ia] * (1 - su) * (1 - sv) + arr[ja, ib] * su * (1 - sv) + arr[jb, ia] * (1 - su) * sv +
            arr[jb, ib] * su * sv)


def quantile_level(vals, wts, noise):
    """The organic level: the highest of the four levels whose weight-from-the-top reaches 0.5 - noise."""
    thr = 0.5 - noise
    out = np.minimum(np.minimum(vals[0], vals[1]), np.minimum(vals[2], vals[3]))
    for a in range(4):
        Wa = sum(wts[b] * (vals[b] >= vals[a]) for b in range(4))
        out = np.where(Wa >= thr, np.maximum(out, vals[a]), out)
    return out


def sun_shadow(Hp, mmax):
    """max over m >= 1 of H(p - m(2, 1)) - SUN*m: the height a sun ray from p must clear."""
    S = Hp.astype(np.float32)
    m = 1
    while m <= mmax:
        sh = np.full_like(S, -1e9)
        if m < S.shape[0] and 2 * m < S.shape[1]:
            sh[m:, 2 * m:] = S[:-m, :-2 * m] - SUN * m
        S = np.maximum(S, sh)
        m *= 2
    S1 = np.full_like(S, -1e9)
    S1[1:, 2:] = S[:-1, :-2] - SUN
    return S1


def project(Hv, Y0, s0, s1):
    """Oblique projection of world rows Y0.. (heights Hv in px) onto screen rows s0..s1: for every screen px the
    most southern world row whose projection reaches it (-1: none), plus f (each row's screen y) and g (f's
    running minimum from the south)."""
    h, w = Hv.shape
    f = (np.arange(Y0, Y0 + h, dtype=np.int32)[:, None] - Hv).astype(np.int32)
    g = np.minimum.accumulate(f[::-1], axis=0)[::-1]
    gT = np.ascontiguousarray(g.T)
    S = np.arange(s0, s1, dtype=np.int32)
    src = np.empty((w, s1 - s0), np.int32)
    for x in range(w):
        src[x] = np.searchsorted(gT[x], S, side="right") - 1
    return src.T, f, g


def side_width(drop):
    return np.where(drop < 2, 0, np.minimum(6 + 2 * (drop - 2), 12))


# ---------------------------------------------------------------- small stamps
@functools.lru_cache(maxsize=None)
def stone(style, r, v):
    """A lumpy stone of radius ~r px in a cliff style's colours (RGBA), lit from the upper left."""
    st = STY[style]
    n = 2 * r + 5
    ys, xs = np.mgrid[0:n, 0:n] + 0.5
    c = n / 2
    ang = np.arctan2(ys - c, xs - c)
    rr = r * (1 + 0.16 * np.sin(3 * ang + 6.28 * ow.h(900, v)) + 0.09 * np.sin(5 * ang + 6.28 * ow.h(901, v)))
    M = np.hypot(xs - c, (ys - c) * 1.3) <= rr + 0.3
    img = np.zeros((n, n, 4), np.uint8)
    img[M, :3] = st["face"]
    img[M & ((xs - c) + (ys - c) * 1.3 < -r * 0.3), :3] = st["face_light"]
    img[M & ((xs - c) * 0.6 + (ys - c) > r * 0.35), :3] = st["crevice"]
    img[edge_in(M), :3] = st["line"]
    img[M, 3] = 255
    return img


@functools.lru_cache(maxsize=None)
def fills(name):
    return np.stack([TERRAINS[name].fill(v) for v in range(4)])


PROC = {}                                         # terrains drawn in world space, not tiled: name -> f(x0, y0, w, h)


def texture(name, x0, y0, w, h, seed=0):
    """A terrain's texture over a world px rect, each 48 px cell taking one of four variants."""
    if name in PROC:
        return PROC[name](x0, y0, w, h)
    F = fills(name)
    xs = np.arange(x0, x0 + w)
    ys = np.arange(y0, y0 + h)
    cx, cy = np.floor_divide(xs, T), np.floor_divide(ys, T)
    var = (hash2(cx[None, :], cy[:, None], 300 + seed) * 4).astype(np.int64)
    return F[var, (ys % T)[:, None], (xs % T)[None, :]]


# ---------------------------------------------------------------- the map
_SHADOWS = {}                                     # id(sprite) -> (its shadow mask, the sprite, kept alive)


class Terra:
    def __init__(self, W, H):
        self.W, self.H = W, H
        self.lev = np.zeros((H, W), np.int16)
        self.region = np.zeros((H, W), np.uint8)
        self.styles = {0: (lambda k: "earth")}        # region -> style name for a level
        self.paints = []                              # (terrain, vertex mask (H+1, W+1), levels or None, wobble)
        self.calm = np.zeros((H, W), np.float32)      # 1: no contour noise (passages, bridges)
        self.objects = []                             # [sprite, x, y, mode, depth]
        self.passages = []                            # (kind, x0, y0, x1, y1, style, arg) in screen px
        self.rubble = 1.0
        self._resolved = None

    # ----- building
    def paint(self, name, vmask, levels=None, wobble=0.0):
        """Paint a terrain on cell corners (a (H+1, W+1) bool mask), optionally only on the given levels."""
        self.paints.append((name, np.asarray(vmask, bool), None if levels is None else set(levels), wobble))

    def add(self, sp, x, y, level=None):
        """An object with its anchor at world px (x, y), standing on the ground there."""
        self.objects.append([sp, int(x), int(y), level, int(y)])
        self._resolved = None

    def add_screen(self, sp, sx, sy, depth):
        """An object placed in screen px (from a screen-space layout) with its depth (world px row) for the z-test."""
        self.objects.append([sp, int(sx), int(sy), "screen", int(depth)])
        self._resolved = None

    def lut(self):
        K = int(self.lev.max()) + 1
        R = int(self.region.max()) + 1
        out = np.zeros((R, K), np.int16)
        for r in range(R):
            fn = self.styles.get(r, self.styles[0])
            for k in range(K):
                name = fn[min(k, len(fn) - 1)] if isinstance(fn, (list, tuple)) else fn(k)
                out[r, k] = NAMES.index(name)
        return out

    def level_at(self, xs, ys):
        """The organic level at world px points (vectorised), as rendered."""
        xs = np.asarray(xs, float)
        ys = np.asarray(ys, float)
        calm = np.clip(interp_pts(self.calm, xs, ys), 0, 1)
        noise = contour_noise_pts(xs, ys) * NOISE_GAIN * (1 - calm)
        dx = sum(a * (vnoise_pts(xs, ys, c, sd) - 0.5) * 2 for a, c, sd in WARP) * (1 - calm)
        dy = sum(a * (vnoise_pts(xs, ys, c, sd + 1) - 0.5) * 2 for a, c, sd in WARP) * (1 - calm)
        vals, wts = fine_corners(self.fine(), xs + dx, ys + dy)
        return quantile_level(vals, wts, noise)

    def fine(self):
        keep = getattr(self, "keep", None)
        key = (int(self.lev.sum()), float(self.calm.sum()), self.lev.shape, None if keep is None else int(keep.sum()))
        if getattr(self, "_fine_key", None) != key:
            still = self.calm + (0 if keep is None else keep.astype(np.float32))
            L1 = chamfer(self.lev.astype(np.int16), still, ((0.4, 111, True), (0.3, 112, False)))
            L2 = np.repeat(np.repeat(L1, 2, 0), 2, 1)
            C2 = np.repeat(np.repeat(self.calm, 2, 0), 2, 1)
            self._fine, self._fine_key = chamfer(L2, C2), key
        return self._fine

    def resolve(self):
        if self._resolved is not None:
            return self._resolved
        out = []
        world = [o for o in self.objects if o[3] != "screen"]
        if world:
            xs = np.array([o[1] for o in world])
            ys = np.array([o[2] for o in world])
            lv = self.level_at(xs, ys)
            for o, k in zip(world, lv):
                k = o[3] if o[3] is not None else int(k)
                out.append((o[0], o[1], o[2] - k * LV, o[4]))
        out += [(o[0], o[1], o[2], o[4]) for o in self.objects if o[3] == "screen"]
        self._resolved = out
        return out

    # ----- ground colours
    def ground(self, x0, y0, w, h, Hl, sty):
        col = np.zeros((h, w, 3), np.uint8)
        for si in np.unique(sty):
            m = sty == si
            col[m] = texture(STY[NAMES[si]]["top"], x0, y0, w, h)[m]
        water = np.zeros((h, w), bool)
        lava = np.zeros((h, w), bool)
        for name, vm, lvset, wobble in self.paints:
            c0, c1 = max(0, x0 // T - 1), min(vm.shape[1], (x0 + w) // T + 3)
            r0, r1 = max(0, y0 // T - 1), min(vm.shape[0], (y0 + h) // T + 3)
            if c1 <= c0 or r1 <= r0:
                continue
            sub = vm[r0:r1, c0:c1]
            if not sub.any():
                continue
            rr, cc = np.nonzero(sub)
            # the px rect the painted corners can reach
            px0 = max(x0, (c0 + cc.min() - 1) * T)
            px1 = min(x0 + w, (c0 + cc.max() + 1) * T + 1)
            py0 = max(y0, (r0 + rr.min() - 1) * T)
            py1 = min(y0 + h, (r0 + rr.max() + 1) * T + 1)
            if px1 <= px0 or py1 <= py0:
                continue
            a0, a1, b0, b1 = py0 - y0, py1 - y0, px0 - x0, px1 - x0
            t = TERRAINS[name]
            F = interp(vm.astype(np.float32), px0, py0, b1 - b0, a1 - a0, centre=False)
            N = t.edge_noise[(np.arange(py0, py1) % T)[:, None], (np.arange(px0, px1) % T)[None, :]]
            F += t.amp * (N - 0.5) * 2
            if wobble:
                F += wobble * (vnoise(px0, py0, b1 - b0, a1 - a0, 150, 21) - 0.5) * 2
            M = F >= 0.5
            if lvset is not None:
                M &= np.isin(Hl[a0:a1, b0:b1], list(lvset))
            if not M.any():
                continue
            C = col[a0:a1, b0:b1]
            tex = texture(name, px0, py0, b1 - b0, a1 - a0, seed=len(name))
            e = t.edge
            if e == "soft":
                ys, xs = np.mgrid[py0:py1, px0:px1]
                Mp = M & ~edge_in(M, 1) & ~(edge_in(M, 2) & ((xs + ys) % 2 == 0))
                C[Mp] = tex[Mp]
            else:
                C[M] = tex[M]
            if e in ("line", "raised"):
                C[edge_in(M)] = t.line
            if e == "raised":
                sh = ~M & below(M, 2)
                C[sh] = (C[sh] * 0.75 + np.array((150, 166, 196)) * 0.25).astype(np.uint8)
            elif e == "water":
                C[M & below(~M, 3)] = t.detail
                C[edge_in(M)] = t.kw["foam"]
            elif e == "lava":
                rim = edge_in(M, 2)
                C[edge_in(M, 3) & ~rim] = t.kw["glow"]
                C[rim] = t.kw["rim"]
                C[edge_in(M, 1)] = t.line
            W_ = water[a0:a1, b0:b1]
            L_ = lava[a0:a1, b0:b1]
            if name in WATERY:
                W_ |= M
                L_ &= ~M
            elif name == "lava":
                L_ |= M
                W_ &= ~M
            else:
                W_ &= ~M
                L_ &= ~M
        # broad, gentle light and dark patches so big fields don't read as one flat tile
        var = 1 + 0.035 * (vnoise(x0, y0, w, h, 380, 22) - 0.5) * 2
        var = np.where(water | lava, 1.0, var)
        col = np.clip(col * var[..., None], 0, 255).astype(np.uint8)
        return col, water, lava

    # ----- rendering
    def render(self, sx0, sy0, sx1, sy1):
        """The screen px rect [sx0, sx1) x [sy0, sy1) as RGBA (toned), plus per-px level and wall maps."""
        w, h = sx1 - sx0, sy1 - sy0
        K = int(self.lev.max())
        lut = self.lut()
        # world rows that can reach this rect lie between sy0 and sy1 + (highest level nearby) * LV
        c0, c1 = max(0, (sx0 - 480) // T), min(self.W, sx1 // T + 2)
        r0, r1 = max(0, sy0 // T - 1), min(self.H, (sy1 + K * LV) // T + 2)
        kmax = int(self.lev[r0:r1, c0:c1].max()) if r1 > r0 and c1 > c0 else 0
        BX0, BY0 = sx0 - 480, sy0 - 256
        BX1, BY1 = sx1 + 24, sy1 + kmax * LV + 24
        bw, bh = BX1 - BX0, BY1 - BY0
        still = 1 - np.clip(interp(self.calm, BX0, BY0, bw, bh), 0, 1) if self.calm.any() else 1
        noise = contour_noise(BX0, BY0, bw, bh) * NOISE_GAIN * still
        dx = sum(a * (vnoise(BX0, BY0, bw, bh, c, sd) - 0.5) * 2 for a, c, sd in WARP) * still
        X = np.arange(BX0, BX0 + bw, dtype=np.float32)[None, :] + dx
        del dx
        dy = sum(a * (vnoise(BX0, BY0, bw, bh, c, sd + 1) - 0.5) * 2 for a, c, sd in WARP) * still
        Y = np.arange(BY0, BY0 + bh, dtype=np.float32)[:, None] + dy
        del dy
        vals, wts = fine_corners(self.fine(), X, Y)
        del X, Y
        Hl = clean_levels(quantile_level(vals, wts, noise).astype(np.int32))
        del vals, wts, noise
        Hp = Hl * LV
        sunS = sun_shadow(Hp, int(kmax * LV / SUN) + 2)
        sun = sunS > Hp + 2
        del sunS
        Hb = box_blur(Hp.astype(np.float32), 4)
        gy, gx = np.gradient(Hb)
        gn = np.hypot(gx, gy) + 1e-6
        nx, ny = -gx / gn, -gy / gn
        del Hb, gy, gx, gn
        # the visible part: columns of this rect (2 px margin), world rows from sy0 - 2 down
        M2 = 2
        vx0, vy0 = sx0 - M2 - BX0, sy0 - M2 - BY0
        VW = w + 2 * M2
        Hv = Hp[vy0:, vx0:vx0 + VW]
        Hlv = Hl[vy0:, vx0:vx0 + VW]
        Yv0 = sy0 - M2
        src, f, g = project(Hv, Yv0, sy0 - M2, sy1 + M2)
        R, C_ = src.shape
        valid = src >= 0
        src = np.maximum(src, 0)
        XX = np.broadcast_to(np.arange(VW)[None, :], (R, VW))
        SS = np.arange(sy0 - M2, sy1 + M2, dtype=np.int32)[:, None]
        fs = f[src, XX]
        wall = valid & (fs < SS)
        dw = (SS - fs).astype(np.int32)
        srcn = np.minimum(src + 1, Hv.shape[0] - 1)
        gnext = np.where(src + 1 < Hv.shape[0], g[srcn, XX], 1 << 30)
        db = (gnext - 1 - SS).astype(np.int32)
        Hr = Hv[src, XX]
        z = Hr - dw
        bi, bj = src + vy0, XX + vx0
        sun_s = sun[bi, bj]
        nxs, nys = nx[bi, bj], ny[bi, bj]
        gxs = np.arange(sx0 - M2, sx1 + M2)[None, :] + np.zeros((R, 1), np.int64)      # global x
        # styles per world px of the visible rect
        ycell = np.clip((np.arange(Yv0, Yv0 + Hv.shape[0])) // T, 0, self.H - 1)
        xcell = np.clip((np.arange(sx0 - M2, sx1 + M2)) // T, 0, self.W - 1)
        regv = self.region[ycell][:, xcell]
        styv = lut[regv, np.clip(Hlv, 0, lut.shape[1] - 1)]
        ground, water, lava = self.ground(sx0 - M2, Yv0, VW, Hv.shape[0], Hlv, styv)
        out = ground[src, XX].astype(np.int16)
        sty = styv[src, XX]
        water_s = water[src, XX] & valid
        lava_s = lava[src, XX] & valid
        top = valid & ~wall
        lfall = wall & lava_s
        fall = wall & (water_s | lava_s)
        rock = wall & ~fall
        lab = np.where(valid, Hr, -10000)
        lit = nxs * LIGHT[0] + nys * LIGHT[1]
        tone = np.where(lit > 0.1, 0, np.where(lit <= -0.65, 2, 1))
        rows = np.arange(R)[:, None]
        last_wall = np.maximum.accumulate(np.where(wall, rows, -10000), axis=0)
        dsw = rows - last_wall
        last_fall = np.maximum.accumulate(np.where(fall, rows, -10000), axis=0)
        dsf = rows - last_fall
        shade = np.zeros((R, VW), np.float32)

        def put(mask, colr):
            out[mask] = colr

        # ---- rock walls: facets of rock (lit up-left), layers, cracks, a broken rim, a talus foot
        for si in np.unique(sty[rock]) if rock.any() else []:
            st = STY[NAMES[si]]
            m = rock & (sty == si)
            ii = np.nonzero(m)
            gx1, z1, t1 = gxs[ii], z[ii], tone[ii]
            ramp = np.array([mix(st["face_light"], (255, 255, 255), 0.35), st["face_light"], st["face"],
                             st["face_dark"], st["crevice"]], np.int16)
            P = st["period"]
            jit = 2.5 * (vnoise(sx0 - M2, 0, VW, 1, 37, 51)[0] - 0.5) * 2
            idx = t1 + 1
            if st.get("columns"):
                fx, fz, fb, fs_ = st["facet"]
                d1, d2, fid, dxn, dzn = facets(gx1, z1, fx, fz, 80 + int(si))
                fh = hash1(fid, 81)
                idx = idx + np.where(fh < 0.22 * fs_, 1, 0) - np.where(fh > 1 - 0.14 * fs_, 1, 0)
                idx = idx - (((-dxn * 0.6 + dzn * 0.8) > 0.30) & (hash1(fid, 82) < fs_))
                idx = idx + (((dxn * 0.55 - dzn * 0.85) > 0.30) & (hash1(fid, 83) < fs_))
                joint = ((d2 - d1) < 0.11) & (hash1(fid, 84) < fb)
            else:
                # layers of rock, each broken into blocks of uneven width; some joints show, blocks round off
                fx, fb, fs_ = st["block"]
                band = np.floor((z1 + jit[ii[1]] + 4 * np.sin(z1 / 23.0 + 2.1 * si)) / P).astype(np.int64)
                u = gx1 + hash1(band, 81) * fx * 7

                def edge_at(cc):
                    return (cc + 0.7 * (hash2(cc, band, 82) - 0.5)) * fx

                c = np.floor(u / fx).astype(np.int64)
                blk = c - (u < edge_at(c)) + (u >= edge_at(c + 1))
                lo, hi = edge_at(blk), edge_at(blk + 1)
                pos = (u - lo) / np.maximum(hi - lo, 1)
                bh_ = hash2(blk, band, 83)
                idx = idx + (bh_ < 0.22 * fs_) - (bh_ > 1 - 0.16 * fs_)
                idx = idx - ((pos < 0.2) & (hash2(blk, band, 84) < fs_)) + ((pos > 0.8) & (hash2(blk, band, 85) < fs_))
                joint = ((u - lo) < 1) & (hash2(blk, band, 86) < fb)
            idx = np.where(joint, 4, np.clip(idx, 0, 3))
            out[ii] = ramp[idx]
            zb = z + jit[None, :] + 4 * np.sin(z / 23.0 + 2.1 * si)
            band_i = np.floor(zb / P).astype(np.int64)
            if st["band"] is not None:
                bm = m & (band_i % 2 == 1)
                for tn, key, k in ((0, "face_light", 0.55), (1, "face", 0.65), (2, "face_dark", 0.55)):
                    put(bm & (tone == tn) & ~(out == st["crevice"]).all(-1), mix(st[key], st["band"], k))
            frac = zb - band_i * P
            keep = hash2(gxs // 9, band_i, 52) < st["keep"]
            tall = (dw + db) >= 40
            lines = m & (frac < 1) & keep & tall & (db > 1)
            put(lines, st["crevice"])
            keep_above = hash2(gxs // 9, np.floor((zb - 1) / P).astype(np.int64), 52) < st["keep"]
            lips = m & (frac >= 1) & (frac < 2) & keep_above & tall & (db > 1) & ~lines
            put(lips & (tone != 0), st["face_light"])
            if st["tuft"] is not None:
                tq = hash2(gxs, band_i, 53)
                tuft = m & (frac >= 2) & (frac < 3) & keep_above & tall & (tq < (0.5 if st["fringe"] == "snow" else 0.13))
                put(tuft, st["tuft"])
            # a few long cracks
            cr = hash1(gxs, 31) < st["cracks"] * 0.4
            cr &= ~(hash1(gxs - 1, 31) < st["cracks"] * 0.4)
            span = hash2(gxs, np.floor((z + 97 * hash1(gxs, 32)) / 30).astype(np.int64), 33) < 0.45
            fr_m = m & cr & span & (db > 2)
            put(fr_m, st["crevice"])
            put(ow.shift(fr_m, 1, 0) & m & (tone != 0), st["face_light"])
            # talus: debris heaped against the foot of the wall, higher at the foot of tall walls
            drop_px = dw + db + 1
            tal = np.clip((vnoise(sx0 - M2, 9, VW, 1, 29, 54)[0] - 0.40) * 34, 0, 16)[None, :]
            turn = np.clip((np.abs(nxs) - 0.3) / 0.6, 0, 1)
            th = (tal * np.clip(drop_px / 110.0, 0.25, 1.6) + turn * drop_px * 0.5 *
                  (0.6 + 0.4 * vnoise(sx0 - M2, 19, VW, 1, 23, 56)[0][None, :])).astype(np.int32)
            tz = m & (db < th)
            if tz.any():
                c = hash2(gxs // 3, (SS + gxs % 3) // 3, 55)
                put(tz & (c < 0.3), st["face_light"])
                put(tz & (c >= 0.3) & (c < 0.72), st["face"])
                put(tz & (c >= 0.72), st["face_dark"])
                put(tz & (c >= 0.93), st["crevice"])
                put(m & (db == th) & (th > 0), st["face_light"])
                put(m & (db == th + 1) & (th > 0), st["crevice"])
            # the rim: overhanging ground, the rim line, the shade under the overhang
            kind = st["fringe"]
            if kind == "grass":
                fd = 2 + (hash1(gxs // 2, 570) * 3).astype(np.int32) + (hash1(gxs, 571) < 0.18)
            elif kind == "snow":
                fd = 3 + np.round(1.5 + 1.5 * np.sin(2 * np.pi * (gxs / 16 + hash1(gxs // 64, 575)))).astype(np.int32)
            elif kind == "sand":
                fd = 1 + (hash1(gxs // 3, 573) * 2.2).astype(np.int32)
            else:
                fd = 1 + (hash1(gxs // 3, 573) * 2.5).astype(np.int32)
            under = m & (dw >= fd + 2) & (dw <= fd + 3 + (hash1(gxs // 5, 574) * 3).astype(np.int32)) & (db > th)
            put(under & (tone != 2), st["face_dark"])
            over_ = m & (dw <= fd)
            out[over_] = ground[src[over_], XX[over_]]
            put(m & (dw == fd + 1), st["rim"])
            if kind == "snow":
                ic = m & (dw > fd + 1) & (dw <= fd + 1 + (2 + hash1(gxs, 577) * 3).astype(np.int32)) & (hash1(gxs, 576) < 0.12)
                put(ic, (214, 230, 244))
            # the foot: a dark line where the wall (or its talus) meets the ground
            put(m & (db == 0), st["line"])
        # wall ends: where a wall stops beside ground, or another wall's rim is far above or below
        fsw = np.where(wall, fs, -100000)
        same_l = ow.shift(wall, 1, 0) & (np.abs(ow.shift(fsw, 1, 0, -100000) - fsw) <= 10)
        same_r = ow.shift(wall, -1, 0) & (np.abs(ow.shift(fsw, -1, 0, -100000) - fsw) <= 10)
        for si in np.unique(sty[rock]) if rock.any() else []:
            st = STY[NAMES[si]]
            m = rock & (sty == si) & (db > 0)
            le, re = m & ~same_l, m & ~same_r
            put(le, st["line"])
            put(ow.shift(le, 1, 0) & m & ~re, st["face_light"])
            put(re, st["line"])
            put(ow.shift(re, -1, 0) & m & ~le, st["face_dark"])
        # ---- waterfalls
        if fall.any():
            out[fall] = FALL["fill"]
            colw = gxs // 2
            streak = (hash1(colw, 41) < 0.42) & ~(hash2(colw, (z + 7 * colw) // 9, 42) < 0.2)
            put(fall & streak, FALL["streak"])
            put(fall & ~streak & (hash2(gxs, z // 5, 43) < 0.08), FALL["shine"])
            put(fall & (dw <= 2), FALL["lip"])
            put(fall & (db <= 3), FALL["foam"])
            fl = fall & ~(ow.shift(fall, 1, 0)) | fall & ~(ow.shift(fall, -1, 0))
            put(fl & (db > 3), FALL["line"])
        if lfall.any():
            LV_ = TERRAINS["lava"]
            out[lfall] = LV_.base
            colw = gxs // 3
            streak = (hash1(colw, 45) < 0.4) & ~(hash2(colw, (z + 5 * colw) // 11, 46) < 0.25)
            put(lfall & streak, LV_.kw["shine"])
            put(lfall & ~streak & (hash2(gxs, z // 6, 47) < 0.1), LV_.kw["glow"])
            put(lfall & (db <= 3), LV_.kw["glow"])
            fl = lfall & ~(ow.shift(lfall, 1, 0)) | lfall & ~(ow.shift(lfall, -1, 0))
            put(fl & (db > 2), LV_.kw["crust"])
        # ---- top surfaces: rims on the north, west and east edges of each level
        labU = ow.shift(lab, 0, 1, -10000)
        labL = ow.shift(lab, 1, 0, -10000)
        labR = ow.shift(lab, -1, 0, -10000)
        topd = top & ~water_s
        north = topd & (labU < lab - 4) & (labU > -10000)
        westr = topd & (labL < lab - 4) & (labL > -10000)
        eastr = topd & (labR < lab - 4) & (labR > -10000)
        for si in np.unique(sty[topd]) if topd.any() else []:
            st = STY[NAMES[si]]
            ms = topd & (sty == si)
            vert = np.abs(nxs) > 0.75
            wsE = np.where(eastr & ms & vert, side_width((lab - labR) // LV), 0)
            wsW = np.where(westr & ms & vert, side_width((lab - labL) // LV), 0)
            stripE = np.zeros_like(ms)
            stripW = np.zeros_like(ms)
            innerE = np.zeros_like(ms)
            innerW = np.zeros_like(ms)
            for k in range(13):
                stripE |= ow.shift(wsE > k, -k, 0)
                stripW |= ow.shift(wsW > k, k, 0)
                innerE |= ow.shift((wsE == k) & (wsE > 0), -k, 0)
                innerW |= ow.shift((wsW == k) & (wsW > 0), k, 0)
            stripE &= ms
            stripW &= ms
            put(ms & north, st["rim"])
            put(ow.shift(ms & north, 0, 1) & ms & ~north, st["lip"])
            put(ms & westr & ~stripW, st["rim"])
            put(ow.shift(ms & westr & (wsW == 0), 1, 0) & ms & ~westr, st["lip"])
            put(ms & eastr & ~stripE, st["rim"])
            put(ow.shift(ms & eastr & (wsE == 0), -1, 0) & ms & ~eastr, st["rim_shade"])
            put(stripE, st["face_dark"])
            put(stripW, st["face_light"])
            put(stripE & (hash2(gxs, (SS + 0 * gxs) // 16, 61) < 0.25) & ow.shift(stripE, 1, 0) & ow.shift(stripE, -1, 0), st["crevice"])
            put(stripW & (hash2(gxs, (SS + 0 * gxs) // 16, 62) < 0.25) & ow.shift(stripW, 1, 0) & ow.shift(stripW, -1, 0), st["crevice"])
            put(ms & eastr & stripE, st["line"])
            put(ms & westr & stripW, st["line"])
            put(innerE & ms & ~stripE, st["rim"])
            put(innerW & ms & ~stripW, st["rim"])
        # ---- water at the foot of walls and falls
        put(top & water_s & (dsw >= 1) & (dsw <= 2) & ~(dsf <= 12), FALL["foam"])
        fz = top & water_s & (dsf >= 1) & (dsf <= 12)
        put(fz & (hash2(gxs // 2, rows // 2 + 0 * gxs, 44) < 0.62 - dsf * 0.045), FALL["foam"])
        # ---- passages: stairs, ladders, caves (screen px)
        for kind, px0, py0, px1, py1, stname, arg in self.passages:
            a0, a1 = max(0, py0 - (sy0 - M2)), min(R, py1 - (sy0 - M2))
            b0, b1 = max(0, px0 - (sx0 - M2)), min(VW, px1 - (sx0 - M2))
            if a1 <= a0 or b1 <= b0:
                continue
            self._passage(out, kind, STY[stname], px0 - (sx0 - M2), py0 - (sy0 - M2), px1 - (sx0 - M2),
                          py1 - (sy0 - M2), a0, a1, b0, b1, arg, wall, dsw)
        # ---- shadows: terrain, the foot of walls, objects
        shade = np.where(valid & (sun_s & top | sun_s & wall), TERRAIN_SHADE, 0).astype(np.float32)
        ao = np.array([0, 0.9, 0.7, 0.5, 0.34, 0.2, 0.1], np.float32)
        near = top & (dsw >= 1) & (dsw <= 6)
        shade[near] = np.maximum(shade[near], ao[dsw[near]])
        objs = self.resolve()
        mine = []
        for sp, ox, oy, depth in objs:
            hgt, wid = sp.img.shape[:2]
            ext = int(sp.height * sprite.SV[0]) + 8
            if ox - sp.ax - 8 > sx1 + M2 or ox - sp.ax + wid + ext < sx0 - M2:
                continue
            if oy - sp.ay > sy1 + M2 + 8 or oy + (hgt - sp.ay) + int(sp.height * sprite.SV[1]) + 8 < sy0 - M2:
                continue
            mine.append((sp, ox - (sx0 - M2), oy - (sy0 - M2), depth))
        Wy = np.where(valid, Yv0 + src, -(1 << 30))
        for sp, lx, ly, depth in mine:
            sm = _SHADOWS.get(id(sp))
            if sm is None:
                sm = _SHADOWS[id(sp)] = (sprite.shadow_mask(sp), sp)
            sm = sm[0]
            if sm is None:
                continue
            msk, mx0, my0 = sm
            X, Y = lx + mx0, ly + my0
            a0, b0 = max(0, -Y), max(0, -X)
            a1, b1 = min(msk.shape[0], R - Y), min(msk.shape[1], VW - X)
            if a1 <= a0 or b1 <= b0:
                continue
            base = depth - (ly + sy0 - M2)          # the object's ground height in px
            ok = (Wy[Y + a0:Y + a1, X + b0:X + b1] >= depth - 30) & (lab[Y + a0:Y + a1, X + b0:X + b1] <= base + 8)
            sub = shade[Y + a0:Y + a1, X + b0:X + b1]
            np.maximum(sub, msk[a0:a1, b0:b1] * ok, out=sub)
        # rubble at the feet of walls (deterministic in world px, so chunks agree)
        rub = []
        if self.rubble:
            foot = rock & (db == 0) & ow.shift(top, 0, -1, False)
            fr_, fc_ = np.nonzero(foot)
            if len(fr_):
                gx_ = gxs[fr_, fc_]
                gy_ = SS[fr_, 0]
                drop = (Hr[fr_, fc_] - np.maximum(lab[np.minimum(fr_ + 1, R - 1), fc_], 0)) // LV
                p = np.minimum(0.025 + 0.012 * drop, 0.09) * self.rubble
                pick = hash2(gx_, gy_, 71) < p
                for r_, c_, gx1, gy1, d_ in zip(fr_[pick], fc_[pick], gx_[pick], gy_[pick], drop[pick]):
                    q = hash2(gx1, gy1, 72)
                    big = hash2(gx1, gy1, 73) < min(0.08 + 0.05 * d_, 0.4)
                    rad = (3 + int(q * 3)) if big else (1 + int(q * 2.4))
                    off = int(hash2(gx1, gy1, 74) * (3 + 2 * d_))
                    rub.append((r_ + 1 + off, c_, NAMES[sty[r_, c_]], rad, int(hash2(gx1, gy1, 75) * 6)))
        # flat things lie on the ground: drawn under the shadows
        for sp, lx, ly, depth in sorted(mine, key=lambda o: o[3]):
            if sp.shadow != "flat" or sp.extra.get("upright"):
                continue
            hgt, wid = sp.img.shape[:2]
            y0_, x0_ = ly - sp.ay, lx - sp.ax
            a0, b0 = max(0, -y0_), max(0, -x0_)
            a1, b1 = min(hgt, R - y0_), min(wid, VW - x0_)
            if a1 <= a0 or b1 <= b0:
                continue
            al = sp.img[a0:a1, b0:b1, 3:4].astype(np.float32) / 255
            al = al * (Wy[y0_ + a0:y0_ + a1, x0_ + b0:x0_ + b1] <= depth + 8)[..., None]
            reg = out[y0_ + a0:y0_ + a1, x0_ + b0:x0_ + b1]
            reg[:] = (reg * (1 - al) + sp.img[a0:a1, b0:b1, :3] * al + 0.5).astype(np.int16)
        # apply shadows, then rubble and objects
        k = (shade * sprite.SHADOW_A)[..., None]
        res = out.astype(np.float32) * (1 - k) + np.array(sprite.SHADOW, np.float32) * k
        for r_, c_, stn, rad, v in rub:
            st_img = stone(stn, rad, v)
            n = st_img.shape[0]
            y0_, x0_ = r_ - n // 2 - 1, c_ - n // 2
            a0, b0 = max(0, -y0_), max(0, -x0_)
            a1, b1 = min(n, R - y0_), min(n, VW - x0_)
            if a1 <= a0 or b1 <= b0:
                continue
            region = top[y0_ + a0:y0_ + a1, x0_ + b0:x0_ + b1] | rock[y0_ + a0:y0_ + a1, x0_ + b0:x0_ + b1]
            al = (st_img[a0:a1, b0:b1, 3] > 0) & region
            res[y0_ + a0:y0_ + a1, x0_ + b0:x0_ + b1][al] = st_img[a0:a1, b0:b1, :3][al]
        upright = getattr(self, "draw_objects", True)     # False: the ground picture for Mode 7 (shadows stay)
        for sp, lx, ly, depth in sorted(mine, key=lambda o: o[3]):
            tall_flat = sp.extra.get("upright", False)      # no shadow but stands up (the climb's stone bridge)
            if (sp.shadow == "flat" and not tall_flat) or not (upright or tall_flat):
                continue
            hgt, wid = sp.img.shape[:2]
            y0_, x0_ = ly - sp.ay, lx - sp.ax
            a0, b0 = max(0, -y0_), max(0, -x0_)
            a1, b1 = min(hgt, R - y0_), min(wid, VW - x0_)
            if a1 <= a0 or b1 <= b0:
                continue
            al = sp.img[a0:a1, b0:b1, 3:4].astype(np.float32) / 255
            vis = (Wy[y0_ + a0:y0_ + a1, x0_ + b0:x0_ + b1] <= depth + 8)[..., None]
            al = al * vis
            reg = res[y0_ + a0:y0_ + a1, x0_ + b0:x0_ + b1]
            reg[:] = reg * (1 - al) + sp.img[a0:a1, b0:b1, :3] * al
        img = np.zeros((R, VW, 4), np.uint8)
        img[..., :3] = np.clip(res + 0.5, 0, 255).astype(np.uint8)
        img[..., 3] = 255
        img = img[M2:R - M2, M2:VW - M2]
        img = ow.tone(img)
        info = dict(level=(np.where(valid, Hr, 0) // LV)[M2:R - M2, M2:VW - M2].astype(np.int16),
                    wall=wall[M2:R - M2, M2:VW - M2], water=water_s[M2:R - M2, M2:VW - M2])
        return img, info

    def _passage(self, out, kind, st, x0, y0, x1, y1, a0, a1, b0, b1, arg, wall, dsw):
        """Stairs, a ladder or a cave mouth drawn over the wall in a screen rect (local px)."""
        if kind == "stairs":
            for r in range(a0, a1):
                p = (r - y0) % 8
                c = st["tread"] if p < 4 else st["tread_hi"] if p == 4 else st["riser"] if p < 7 else st["line"]
                out[r, b0:b1] = c
                if b0 == x0:
                    out[r, x0 + 1:x0 + 4] = mix(c, (90, 90, 120), 0.12)
            if b0 == x0:
                out[a0:a1, x0] = st["line"]
            if b1 == x1:
                out[a0:a1, x1 - 1] = st["line"]
        elif kind == "ladder":
            W_ = mtn.WOOD
            for rail in (x0 + 11, x0 + 35):
                if b0 <= rail < b1 - 2:
                    out[a0:a1, rail:rail + 3] = W_["fill"]
                    out[a0:a1, rail + 2] = W_["dark"]
                    out[a0:a1, rail - 1] = W_["line"]
                    out[a0:a1, rail + 3] = W_["line"]
            for r in range(a0, a1):
                if (r - y0) % 9 == 4:
                    out[r, max(b0, x0 + 14):min(b1, x0 + 35)] = W_["fill"]
                    out[min(r + 1, a1 - 1), max(b0, x0 + 14):min(b1, x0 + 35)] = W_["line"]
        elif kind == "cave":
            ys, xs = np.mgrid[a0:a1, b0:b1]
            cx, top_, bot = (x0 + x1) / 2, y0, y1
            r = (x1 - x0) / 2
            mouth = (((xs + 0.5 - cx) / r) ** 2 + ((ys + 0.5 - (top_ + r)) / r) ** 2 <= 1) | \
                    ((ys >= top_ + r) & (np.abs(xs + 0.5 - cx) <= r))
            reg = out[a0:a1, b0:b1]
            reg[mouth] = mtn.CAVE["deep"]
            inner = mouth & ~edge_in(mouth, 4)
            reg[mouth & ~inner] = mtn.CAVE["mid"]
            reg[mouth & (ys >= bot - 6)] = mtn.CAVE["floor"]
            reg[edge_in(mouth) & (ys < bot - 1)] = st["line"]


# ---------------------------------------------------------------- converting a screen-space layout
def screen_to_world(lv):
    """A screen-space level map (faces stacked one level per row, as mtn.MapSpec) -> a world-space level map, its
    row offset (world row = screen row + level), and a mask of screen top cells."""
    Hs, Ws = lv.shape
    face = np.zeros_like(lv, bool)
    face[:-1] = lv[1:] < lv[:-1]
    K = int(lv.max())
    lw = np.full((Hs + K + 1, Ws), -1, np.int16)
    ys, xs = np.nonzero(~face)
    lw[ys + lv[ys, xs], xs] = lv[ys, xs]
    # fill the hidden ground behind plateaus from the north, and the top rows from below
    for x in range(Ws):
        col = lw[:, x]
        good = np.nonzero(col >= 0)[0]
        if not len(good):
            col[:] = 0
            continue
        col[:good[0]] = col[good[0]]
        last = col[good[0]]
        for y in range(good[0], len(col)):
            if col[y] < 0:
                col[y] = last
            else:
                last = col[y]
    return lw, ~face
