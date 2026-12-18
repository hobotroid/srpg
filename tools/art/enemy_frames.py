"""Draw the combat idles and attacks of the six tileset creatures, write their sheets and
 their SpriteFrames (data/frames/*.tres) and previews (docs/art/enemies/).

Every frame is built from the creature's own pixels in the sheet: cut-out parts are moved, re-posed or redrawn
in the creature's palette. Cut-outs turn by majority vote over a 4x upscale (rotate_majority) and get a clean
one-pixel outline (clean_cutout), so nothing is smoothed and every colour is the source's own. (The one
exceptions are Flitch's whirr and claws: the whirr's streaks lighten his saw's gold, its blur trails the saw's
teeth, and its swooshes and his claw slashes are white edged with lavender, fading.)

    tvrtle             combat: a hover            attack: the screen flares, a light cone fans out and fades
    chickitten(_purple) combat: a hop (crouch, up about 10 px, land)
    dogs               combat: both weeners flaccid, then both erect
    maymum             combat: his right arm (the visible one) slowly rises into a gesture at the party;
                               the painted forearm and hand turn about a drawn elbow, at a few held angles
    flitch             combat: an eased bob       attack: he raises his claw up beside him, then slashes
                               down across the front of his body (he faces us, turned a little to our left):
                               the whole arm moves, the upper arm turning at the shoulder and the forearm and
                               hand at the elbow, and the claws leave three slashes over his chest; both: his
                               gold saw turns on
                               its own axle in his crotch, its teeth running out from under his belt, down the
                               near edge in front of his thigh (which shows between them), round the bottom and
                               on out of sight into his body; the far edge stays as drawn (slowly, whirring, in
                               the idle; revving up, whirring harder and with a blur, in the attack)
    moon_pig           combat: a fast scuttle back and forth on busily alternating legs

Sheets: each creature gets its own assets/characters/<id>.png, written whole every run. It holds the frames of
the animations this script does not draw (standard, dead...) first, copied from wherever their regions point
when it runs, then the drawn combat/attack frames; every distinct image once, packed left to right in rows at
most 1024 px wide. The source stills it draws from are crops of the old tileset, kept in tools/art/sources/<id>.png,
one PNG per creature, so running it twice changes nothing.

usage (from the repo root): python tools/art/enemy_frames.py
"""
import math
import os
import re

import numpy as np
from PIL import Image, ImageDraw

FRAMES_DIR = 'data/frames'
PREVIEW_DIR = 'docs/art/enemies'
T = 48
OWN_ANIMS = ('combat', 'attack')
PREVIEW_BG = (104, 106, 116)
PREVIEW_SCALE = 2

SHADOW = (0, 0, 0, 153)        # the sheet's flat drop shadow
BLACK = (0, 0, 0, 255)


# ------------------------------------------------------------------------------------------------ basics

def crop(sheet, rect):
    x, y, w, h = rect
    return sheet[y:y + h, x:x + w].copy()


def canvas(w, h):
    return np.zeros((h, w, 4), np.uint8)


def over(dst, src, dx=0, dy=0):
    """Alpha-composite src onto dst at (dx, dy), clipped. Shadow on shadow does not darken twice."""
    h, w = src.shape[:2]
    H, W = dst.shape[:2]
    x0, y0, x1, y1 = max(0, dx), max(0, dy), min(W, dx + w), min(H, dy + h)
    if x0 >= x1 or y0 >= y1:
        return dst
    s = src[y0 - dy:y1 - dy, x0 - dx:x1 - dx].astype(np.int32)
    d = dst[y0:y1, x0:x1].astype(np.int32)
    sa, da = s[..., 3:4], d[..., 3:4]
    oa = sa + da * (255 - sa) // 255
    rgb = np.where(oa > 0, (s[..., :3] * sa + d[..., :3] * da * (255 - sa) // 255) // np.maximum(oa, 1), 0)
    out = np.concatenate([rgb, oa], axis=2)
    # opaque source pixels replace exactly; semi-transparent shadow over shadow keeps the stronger one
    opaque = (sa[..., 0] == 255)
    out[opaque] = s[opaque]
    both_shadow = (sa[..., 0] > 0) & (sa[..., 0] < 255) & (da[..., 0] > 0) & (da[..., 0] < 255) & \
        (s[..., :3].sum(axis=2) == 0) & (d[..., :3].sum(axis=2) == 0)
    out[both_shadow] = np.where(s[both_shadow][:, 3:4] > d[both_shadow][:, 3:4], s[both_shadow], d[both_shadow])
    out[sa[..., 0] == 0] = d[sa[..., 0] == 0]
    dst[y0:y1, x0:x1] = out.astype(np.uint8)
    return dst


def poly_mask(shape, pts):
    img = Image.new('L', (shape[1], shape[0]), 0)
    ImageDraw.Draw(img).polygon([tuple(p) for p in pts], fill=1)
    return np.array(img, bool)


def is_shadow(a):
    return (a[..., 3] > 0) & (a[..., 3] < 255) & (a[..., :3].sum(axis=2) == 0)


def lerp(c0, c1, t):
    return tuple(int(round(a + (b - a) * t)) for a, b in zip(c0, c1))


# ------------------------------------------------------------------------------------------------ Scale2x

def _scale2x(a):
    """EPX/Scale2x on an RGBA array (pixels compared exactly)."""
    p = a.view(np.uint32)[..., 0]
    P = np.pad(p, 1, mode='edge')
    E = P[1:-1, 1:-1]
    B, H, D, F = P[:-2, 1:-1], P[2:, 1:-1], P[1:-1, :-2], P[1:-1, 2:]
    e0 = np.where((D == B) & (B != F) & (D != H), D, E)
    e1 = np.where((B == F) & (B != D) & (F != H), F, E)
    e2 = np.where((D == H) & (D != B) & (H != F), D, E)
    e3 = np.where((H == F) & (D != H) & (B != F), F, E)
    out = np.empty((p.shape[0] * 2, p.shape[1] * 2), np.uint32)
    out[0::2, 0::2], out[0::2, 1::2], out[1::2, 0::2], out[1::2, 1::2] = e0, e1, e2, e3
    return out.view(np.uint8).reshape(out.shape[0], out.shape[1], 4)


# ------------------------------------------------------------------------------------------------ inpaint

def inpaint(img, hole, outline=True):
    """Fill hole pixels from their neighbours, ring by ring (most common non-outline neighbour colour,
    transparency included). Then any filled opaque pixel touching transparency becomes outline."""
    img = img.copy()
    hole = hole.copy()
    H, W = hole.shape
    filled = np.zeros_like(hole)
    while hole.any():
        ys, xs = np.nonzero(hole)
        updates = []
        for y, x in zip(ys, xs):
            counts = {}
            for ddy in (-1, 0, 1):
                for ddx in (-1, 0, 1):
                    ny, nx = y + ddy, x + ddx
                    if (ddy or ddx) and 0 <= ny < H and 0 <= nx < W and not hole[ny, nx]:
                        px = tuple(int(v) for v in img[ny, nx])
                        if px[3] == 0:
                            px = (0, 0, 0, 0)
                        if px == BLACK:
                            continue
                        counts[px] = counts.get(px, 0) + (2 if ddx == 0 or ddy == 0 else 1)
            if counts:
                best = max(sorted(counts), key=lambda k: counts[k])
                updates.append((y, x, best))
        if not updates:   # only outline around: use it
            for y, x in zip(ys, xs):
                img[y, x] = BLACK
            break
        for y, x, px in updates:
            img[y, x] = px
            hole[y, x] = False
            filled[y, x] = True
    if outline:
        a = img[..., 3]
        trans = np.pad(a == 0, 1, constant_values=True)
        near = trans[:-2, 1:-1] | trans[2:, 1:-1] | trans[1:-1, :-2] | trans[1:-1, 2:]
        fix = filled & (a == 255) & near
        img[fix] = BLACK
    return img


# ------------------------------------------------------------------------------------------------ cut-outs

def rotate_majority(img, pivot, deg, k=4):
    """Rotate a cut-out about pivot by deg (counter-clockwise on screen) without smearing: upscale 4x
    (Scale2x twice), rotate the 4x image by nearest sampling, then give each output pixel the colour most
    of its 4x4 samples have. Every colour is one of the source's own."""
    if deg % 360 == 0:
        return img.copy()
    big = _scale2x(_scale2x(np.ascontiguousarray(img)))
    H, W = img.shape[:2]
    th = math.radians(deg)
    c, s = math.cos(th), math.sin(th)
    ys, xs = np.mgrid[0:H * k, 0:W * k]
    dx, dy = (xs + 0.5) / k - pivot[0], (ys + 0.5) / k - pivot[1]
    sx = dx * c - dy * s + pivot[0]
    sy = dx * s + dy * c + pivot[1]
    bx, by = np.floor(sx * k).astype(int), np.floor(sy * k).astype(int)
    ok = (bx >= 0) & (by >= 0) & (bx < W * k) & (by < H * k)
    flat = big.view(np.uint32)[..., 0]
    hi = np.zeros((H * k, W * k), np.uint32)
    hi[ok] = flat[by[ok], bx[ok]]
    hi[(hi >> 24) == 0] = 0                       # one transparent value
    blocks = hi.reshape(H, k, W, k).transpose(0, 2, 1, 3).reshape(H, W, k * k)
    blocks = np.sort(blocks, axis=2)
    counts = (blocks[..., :, None] == blocks[..., None, :]).sum(axis=3).astype(float)
    counts[blocks == 0] -= 0.5                    # a tie goes to the opaque colour
    pick = np.take_along_axis(blocks, counts.argmax(axis=2)[..., None], axis=2)[..., 0]
    return np.ascontiguousarray(pick).view(np.uint8).reshape(H, W, 4)


def _n4(m):
    p = np.pad(m, 1)
    return p[:-2, 1:-1].astype(int) + p[2:, 1:-1] + p[1:-1, :-2] + p[1:-1, 2:]


def clean_cutout(img):
    """Tidy a rotated cut-out: drop lone speckles, make the silhouette's edge one black pixel, and fold any
    second line of outline just inside it back into the colours around it."""
    img = img.copy()
    S = img[..., 3] == 255
    for _ in range(2):
        S &= _n4(S) >= 2
    img[~S] = 0
    edge = S & (_n4(~S) > 0)
    # an outline pixel stuck to the inside of the edge is a doubled outline
    black = S & (img[..., :3].astype(int).sum(axis=2) < 40)
    fix = black & ~edge & (_n4(edge) > 0)
    for y, x in zip(*np.nonzero(fix)):
        counts = {}
        for ddy in (-1, 0, 1):
            for ddx in (-1, 0, 1):
                ny, nx = y + ddy, x + ddx
                if 0 <= ny < S.shape[0] and 0 <= nx < S.shape[1] and S[ny, nx] and not edge[ny, nx] \
                        and not fix[ny, nx]:
                    px = tuple(int(v) for v in img[ny, nx])
                    counts[px] = counts.get(px, 0) + 1
        if counts:
            img[y, x] = max(sorted(counts), key=lambda q: counts[q])
    img[edge] = BLACK
    return img


# ------------------------------------------------------------------------------------------------ patches

def patch(img, x0, y0, rows, legend):
    for j, row in enumerate(rows):
        for i, ch in enumerate(row):
            if ch != '?':
                img[y0 + j, x0 + i] = legend[ch]


# ================================================================================================ creatures

TVRTLE = (288, 480, 144, 96)
CHICK = (0, 480, 96, 96)
CHICK_PURPLE = (288, 576, 96, 96)
DOGS = (384, 576, 96, 96)
MAYMUM = (0, 576, 240, 192)
FLITCH = (480, 480, 240, 288)
MOON_PIG = (432, 336, 192, 96)


class Frame:
    def __init__(self, img=None, rect=None, duration=1.0):
        self.img, self.rect, self.duration = img, rect, duration


class Anim:
    def __init__(self, cid, name, fps, loop, frames):
        self.cid, self.name, self.fps, self.loop, self.frames = cid, name, fps, loop, frames


# ---------------------------------------------------------------- TVrtle

def tvrtle(sheet):
    still = sheet.copy()
    # the screen: the colour bars inside the set's front face
    box = np.zeros(still.shape[:2], bool)
    box[36:54, 74:96] = True
    rgb = still[..., :3].astype(int)
    sat = rgb.max(axis=2) - rgb.min(axis=2)
    screen = box & (still[..., 3] == 255) & ((sat > 40) | (rgb.min(axis=2) > 235))

    SINK = 4              # the hover dips this far below the still's height
    W, H = 240, 96
    LIGHT = (255, 250, 214)
    ground = still.copy()
    ground[~is_shadow(still)] = 0

    def shadow_for(d):
        """The ground shadow, a little wider when the turtle hovers lower."""
        s = ground.copy()
        k = d // 2 + (1 if d >= 3 else 0)
        if k:
            for y in range(s.shape[0]):
                xs = np.nonzero(s[y, :, 3])[0]
                if len(xs):
                    lo, hi = xs.min(), xs.max()
                    s[y, max(0, lo - k):lo] = s[y, lo]
                    s[y, hi + 1:hi + 1 + k] = s[y, hi]
        return s
    APEX_X = 94

    def screen_lit(t):
        img = still.copy()
        img[is_shadow(still)] = 0
        for y, x in zip(*np.nonzero(screen)):
            img[y, x, :3] = lerp(tuple(int(v) for v in img[y, x, :3]), LIGHT, t)
        return img

    def cone(length, alpha, phase):
        """The broadcast: three nested wedges from the screen, with scan lines rolling through."""
        c = np.zeros((H, W, 4), np.uint8)
        end = APEX_X + int(round((W - 1 - APEX_X) * length))
        if end <= APEX_X + 1:
            return c
        ys, xs = np.mgrid[0:H, 0:W]
        u = (xs - APEX_X) / (W - 1 - APEX_X)
        inside = (xs > APEX_X) & (xs <= end)

        def wedge(top0, bot0, top1, bot1):
            top = top0 + (top1 - top0) * u
            bot = bot0 + (bot1 - bot0) * u
            return inside & (ys >= np.floor(top)) & (ys <= np.ceil(bot))
        outer = wedge(37, 52, 4, 91)
        mid = wedge(39, 50, 16, 79)
        core = wedge(42, 47, 32, 62)
        a = np.zeros((H, W), float)
        a[outer] = 70
        a[mid] = 115
        a[core] = 165
        scan = ((ys + phase) % 4 == 0) & outer
        a[scan] += 45
        # the far end thins out in two steps, so the cone reads as fading with distance
        a[inside & (xs > end - 18)] *= 0.7
        a[inside & (xs > end - 8)] *= 0.6
        a *= alpha
        c[..., :3] = LIGHT
        c[..., 3] = np.clip(a, 0, 255).astype(np.uint8)
        c[c[..., 3] == 0] = 0
        return c

    def frame(d, lit=0.0, length=0.0, alpha=0.0, phase=0, w=W, duration=1.0):
        """The turtle (and its broadcast) d px below the still's height, over its shadow."""
        img = canvas(w, H + SINK)
        over(img, shadow_for(d))
        fly = canvas(W, H)
        over(fly, screen_lit(lit))
        over(fly, cone(length, alpha, phase))
        over(img, fly[:, :w], 0, d)
        return Frame(img, duration=duration)

    # the hover: eased at the top and bottom
    hover = [frame(d, w=TVRTLE[2]) for d in (0, 0, 1, 3, 4, 4, 3, 1)]
    attack = [
        frame(0, 0.55),
        frame(1, 1.0),
        frame(2, 1.0, 0.4, 0.85, 0),
        frame(2, 1.0, 1.0, 1.0, 1),
        frame(2, 1.0, 1.0, 1.0, 3),
        frame(1, 0.8, 1.0, 0.55, 2),
        frame(0, 0.4, 1.0, 0.25, 0),
    ]
    return [Anim('tvrtle', 'combat', 7.0, True, hover),
            Anim('tvrtle', 'attack', 10.0, False, attack)]


# ---------------------------------------------------------------- Chickittens

def chickitten(sheet, cid, rect):
    still = sheet.copy()
    shadow = still.copy()
    shadow[~is_shadow(still)] = 0
    # the feet stood on the shadow: fill the shadow in under them, row by row
    for y in range(shadow.shape[0]):
        xs = np.nonzero(shadow[y, :, 3])[0]
        if len(xs):
            gap = (shadow[y, xs.min():xs.max() + 1, 3] == 0)
            shadow[y, xs.min():xs.max() + 1][gap] = SHADOW
    bird = still.copy()
    bird[is_shadow(still)] = 0
    LEG_TOP = 78          # rows above this are the body; below, the legs
    LIFT = 12             # canvas headroom for the hop
    W, H = 96, 96 + LIFT

    def shrunk_shadow(k):
        s = shadow.copy()
        if k <= 0:
            return s
        for y in range(s.shape[0]):
            xs = np.nonzero(s[y, :, 3])[0]
            if len(xs):
                s[y, xs.min():min(xs.min() + k, xs.max() + 1)] = 0
                s[y, max(xs.max() + 1 - k, xs.min()):xs.max() + 1] = 0
        return s

    def frame(up, crouch=0, duration=1.0):
        img = canvas(W, H)
        over(img, shrunk_shadow(up // 2), 0, LIFT)
        if crouch:
            legs = bird.copy()
            legs[:LEG_TOP] = 0
            body = bird.copy()
            body[LEG_TOP:] = 0
            over(img, legs, 0, LIFT)
            over(img, body, 0, LIFT + crouch)
        else:
            over(img, bird, 0, LIFT - up)
        return Frame(img, duration=duration)

    frames = [frame(0, duration=2.0), frame(0, crouch=2), frame(6), frame(10), frame(5), frame(0, crouch=2)]
    return [Anim(cid, 'combat', 8.0, True, frames)]


# ---------------------------------------------------------------- Weener Weeners

DOG_LEFT = {'A': (214, 189, 123, 255), 'B': BLACK, 'C': (177, 95, 0, 255), 'D': (218, 117, 0, 255),
            'E': (229, 209, 158, 255), 'F': (54, 52, 50, 255), 'G': (116, 111, 106, 255),
            'H': (93, 88, 82, 255), 'I': (199, 155, 106, 255), 'J': (227, 175, 116, 255),
            'K': (132, 85, 126, 255), 'L': (159, 110, 153, 255)}
# left weener (drawn erect in the sheet), redrawn hanging: rows 632-640 of x 408..427
DOG_LEFT_FLACCID = [
    'AAAAABGHHFFHBAAAAAAB',
    'EAAAABFHFFIJBAAAAAAB',
    'EAAAABHFFFIJBAAAAAAB',
    'EAAAAABCDCIJBAAAAAAB',
    'EAAAAABCDCIJBAAAAAAB',
    'EAAAAABCDDCJBAAAAAAB',
    'EAAAAABCDDCJBAAAAAAB',
    'EAAAAABCDDCKLBAAAAAB',
    'EAAAAABCDDCLLBAAAAAB',
    'EAAAAABCDDDCCBAAAAAB',
]
DOG_RIGHT = {'A': (229, 209, 158, 255), 'B': (214, 189, 123, 255), 'C': BLACK, 'D': (177, 95, 0, 255),
             'E': (218, 117, 0, 255), 'F': (54, 52, 50, 255), 'G': (116, 111, 106, 255),
             'H': (93, 88, 82, 255), 'I': (199, 155, 106, 255), 'J': (227, 175, 116, 255),
             'K': (159, 110, 153, 255), 'L': (132, 85, 126, 255)}
# right weener (drawn hanging in the sheet), redrawn erect: rows 637-645 of x 452..469
DOG_RIGHT_ERECT = [
    'AABBBBCFGFHFCBBBBB',
    'AAABBBCHGFIJJCBBBB',
    'AAABBBCDFFCIJJCBBB',
    'AAABBBCDDEECIJJCBB',
    'AAABBBCDDEEDCLKCBB',
    'AAABBBCDDEEDCCCBBB',
    'AAABBBCDDEEDCBBBBB',
    'AAABBBCDDEEDCBBBBB',
    'AAABBBBCDEEEDCBBBB',
]


def dogs(sheet):
    still = sheet.copy()
    flaccid, erect = still.copy(), still.copy()
    patch(flaccid, 408 - DOGS[0], 632 - DOGS[1], DOG_LEFT_FLACCID, DOG_LEFT)
    patch(erect, 452 - DOGS[0], 637 - DOGS[1], DOG_RIGHT_ERECT, DOG_RIGHT)
    return [Anim('dogs', 'combat', 2.0, True, [Frame(flaccid), Frame(erect)])]


# ---------------------------------------------------------------- Maymum

# the top edge of his forearm, which is also the outline of the thigh above it (sheet coordinates)
MAY_FOREARM_TOP = [(40, 693), (44, 695), (50, 701), (60, 706), (66, 708), (81, 708), (90, 710),
                   (98, 713), (104, 717), (108, 718)]
MAY_ELBOW = (16, 684)          # centre of the elbow
MAY_WRIST = (79, 712)          # sets the forearm's axis
MAY_CUT = 684                  # sheet row where the upper arm ends and the drawn elbow begins
MAY_ROUND_FROM = 8             # px along the forearm from the elbow where its cut-out is rounded off
MAY_LIGHT, MAY_MID, MAY_DARK = (231, 221, 207, 255), (205, 192, 175, 255), (160, 150, 137, 255)


def maymum(sheet):
    still = sheet.copy()
    ox, oy = MAYMUM[0], MAYMUM[1]
    H, W = still.shape[:2]
    top = [(x - ox, y - oy) for x, y in MAY_FOREARM_TOP]

    def line_y(x):
        for (x0, y0), (x1, y1) in zip(top, top[1:]):
            if x0 <= x <= x1:
                return y0 + (y1 - y0) * (x - x0) / max(1, x1 - x0)
        return None

    # the forearm: below the gap between arm and torso, and below the forearm's top edge
    fore = np.zeros((H, W), bool)       # pixels of the forearm piece (top edge included)
    gone = np.zeros((H, W), bool)       # pixels cleared from the body (top edge kept: it outlines the thigh)
    sh = is_shadow(still)
    for y in range(684 - oy, H):
        for x in range(0, top[-1][0] + 1):
            ly = line_y(x)
            if ly is None:   # left of the forearm's top edge: the elbow, up to the torso's outline
                if y > top[0][1]:
                    fore[y, x] = gone[y, x] = True
                    continue
                gap = [i for i in range(20, 42) if sh[y, i]]
                limit = (max(gap) if gap else 36)
                if x <= limit:
                    fore[y, x] = gone[y, x] = True
            else:
                if y >= int(round(ly)):
                    fore[y, x] = True
                if y > int(round(ly)):
                    gone[y, x] = True
    base = still.copy()
    base[gone] = 0
    # the thigh now meets the ground along the forearm's old top edge: give it a short shadow
    for x in range(top[0][0], top[-1][0] + 1):
        ly = int(round(line_y(x)))
        for y in range(ly + 1, min(H, ly + 5)):
            if base[y, x, 3] == 0:
                base[y, x] = SHADOW
    # the gap between arm and torso had ground showing through: keep it as shadow down to the thigh
    for y in range(684 - oy, top[0][1] - oy + 1):
        for x in range(20, 42):
            if sh[y, x] and base[y, x, 3] == 0:
                base[y, x] = SHADOW
    upper = (base[..., 3] == 255) & (np.arange(H)[:, None] < MAY_CUT - oy) & (np.arange(W)[None, :] <= 30)

    ys, xs = np.mgrid[0:H, 0:W]
    px, py = xs + 0.5, ys + 0.5

    # the painted forearm and hand as one cut-out, its elbow end rounded off by extruding the forearm's
    # cross-section, so it turns about a clean joint
    piece = still.copy()
    piece[~fore | sh] = 0
    E = (MAY_ELBOW[0] - ox + 0.5, MAY_ELBOW[1] - oy + 0.5)
    Wr = (MAY_WRIST[0] - ox + 0.5, MAY_WRIST[1] - oy + 0.5)
    L = math.hypot(Wr[0] - E[0], Wr[1] - E[1])
    d0 = ((Wr[0] - E[0]) / L, (Wr[1] - E[1]) / L)
    n0 = (-d0[1], d0[0])
    u = (px - E[0]) * d0[0] + (py - E[1]) * d0[1]
    v = (px - E[0]) * n0[0] + (py - E[1]) * n0[1]
    U0 = MAY_ROUND_FROM
    piece[u < U0] = 0
    sect = []
    for vv in range(-14, 15):
        sx, sy = E[0] + U0 * d0[0] + vv * n0[0], E[1] + U0 * d0[1] + vv * n0[1]
        col = piece[int(sy), int(sx)] if 0 <= int(sy) < H and 0 <= int(sx) < W else None
        if col is not None and col[3] == 255:
            sect.append((vv, col.copy()))
    vmin, vmax = min(t[0] for t in sect), max(t[0] for t in sect)
    vc, rr = (vmin + vmax) / 2.0, (vmax - vmin) / 2.0 + 0.5
    by_v = dict((t[0], t[1]) for t in sect)
    end = (u < U0) & ((U0 - u) ** 2 + (v - vc) ** 2 <= rr ** 2)
    for y, x in zip(*np.nonzero(end)):
        vv = int(round(v[y, x]))
        vv = min(max(vv, vmin), vmax)
        while vv not in by_v:
            vv += 1 if vv < vc else -1
        piece[y, x] = by_v[vv]
    P = (E[0] + U0 * d0[0] + vc * n0[0], E[1] + U0 * d0[1] + vc * n0[1])    # the joint's centre

    # the upper arm's end: a rounded elbow under the joint, outlined against the ground
    cap_im = Image.new('L', (W, H), 0)
    ImageDraw.Draw(cap_im).ellipse((3.5, MAY_CUT - oy - 6.5, 28.5, MAY_CUT - oy + 6.5), fill=1)
    cap_m = np.array(cap_im, bool) & (py > MAY_CUT - oy - 1)

    def edge(m, against):
        o = np.pad(~against, 1, constant_values=True)
        return m & (o[:-2, 1:-1] | o[2:, 1:-1] | o[1:-1, :-2] | o[1:-1, 2:])

    def pose(deg, duration=1.0):
        if deg == 0:
            return Frame(rect=MAYMUM, duration=duration)
        img = base.copy()
        img[cap_m] = MAY_DARK
        img[cap_m & (py < MAY_CUT - oy + 2)] = MAY_MID
        img[edge(cap_m, cap_m | upper)] = BLACK
        raw = rotate_majority(piece, P, deg)
        arm = clean_cutout(raw)
        # no outline where the forearm's rounded end lies on the elbow below the joint: one arm, one line
        seam = (arm[..., 3] == 255) & cap_m & (py > P[1] + 1) & \
            (arm[..., :3].astype(int).sum(axis=2) < 40)
        inner = arm.copy()
        for y, x in zip(*np.nonzero(seam)):
            nb = [tuple(int(c) for c in arm[y + dy_, x + dx_]) for dy_, dx_ in ((-1, 0), (0, 1), (0, -1), (1, 0))
                  if 0 <= y + dy_ < H and 0 <= x + dx_ < W and arm[y + dy_, x + dx_, 3] == 255
                  and arm[y + dy_, x + dx_, :3].astype(int).sum() >= 40]
            inner[y, x] = max(sorted(set(nb)), key=nb.count) if nb else MAY_DARK
        over(img, inner)
        # a drop shadow under what now lies on the ground by the elbow
        solid = img[..., 3] == 255
        cast = np.zeros_like(solid)
        cast[2:, :-2] = solid[:-2, 2:]
        zone = (py > MAY_CUT - oy - 2) & (px < 45)
        img[zone & cast & (img[..., 3] == 0)] = SHADOW
        return Frame(img, duration=duration)

    # few key angles, held: a slow, relaxed raise towards the party, a small gesture, then down
    frames = [
        pose(0, duration=4.0),
        pose(18, duration=2.0),
        pose(36, duration=2.0),
        pose(50, duration=3.0),
        pose(56, duration=2.0),
        pose(50, duration=2.0),
        pose(36, duration=2.0),
        pose(18, duration=2.0),
    ]
    return [Anim('maymum', 'combat', 5.0, True, frames)]


# ---------------------------------------------------------------- Flitch

# The arm on the party's side, as drawn: the upper arm runs right from his shoulder (under the bronze strap)
# to the elbow; the forearm folds back from the elbow, through its bronze bracer and red wristband, to the
# hand clawing at his chest, in front of the upper arm. In the swipe the upper arm turns about the shoulder
# (FL_SHOULDER: its root is a ball of radius FL_SHOULDER_R there, under the strap) and the forearm and hand
# about the elbow (FL_ELBOW). FL_UPPER and FL_FORE bound the two as drawn (sheet coordinates); FL_UPPER_END
# adds the upper arm's end, hidden behind the elbow at rest, which grows from the arm's own colours; FL_SIDE
# is his torso, its side closed where his hand covered it.
FL_UPPER = [(592, 543), (612, 545), (642, 548), (660, 553), (650, 556), (645, 560), (640, 564), (634, 568),
            (631, 571), (617, 571), (615, 577), (608, 578), (600, 570), (598, 560), (593, 550)]
FL_UPPER_END = [(592, 543), (612, 545), (642, 548), (652, 552), (658, 556), (661, 562), (659, 569),
                (652, 573), (640, 573), (631, 571), (617, 571), (615, 577), (608, 578), (600, 570),
                (598, 560), (593, 550)]
FL_FORE = [(655, 551), (663, 553), (668, 558), (668, 573), (659, 579), (646, 581), (640, 588), (632, 594),
           (626, 606), (622, 616), (608, 616), (595, 608), (590, 596), (590, 589), (598, 584), (604, 580),
           (605, 575), (613, 568), (617, 568), (631, 571), (634, 568), (640, 564), (645, 560), (650, 556)]
FL_SIDE = [(560, 566), (607, 566), (607, 571), (606, 576), (605, 580), (606, 586), (608, 594), (610, 602),
           (611, 608), (612, 613), (612, 640), (560, 640)]
FL_STRAP_RIGHT = 612              # the shoulder strap's bronze lies left of this column
FL_SHOULDER = (604.5, 557.5)
FL_SHOULDER_R = 12.5
FL_ELBOW = (651.5, 563.5)
FL_FORE_AT = 214.0                # the forearm's direction at rest, degrees counter-clockwise from the right,
FL_UPPER_AT = math.degrees(math.atan2(FL_SHOULDER[1] - FL_ELBOW[1], FL_ELBOW[0] - FL_SHOULDER[0]))  # and the upper's
FL_FLESH = [(230, 226, 241), (195, 190, 206), (138, 130, 154)]
FL_BRONZE = [(217, 175, 89), (169, 152, 62), (139, 90, 18)]
FL_BAND = [(246, 96, 55), (217, 47, 0), (163, 43, 10), (149, 197, 97), (237, 208, 71), (211, 161, 62)]
# The swipe, one entry per frame at 24 fps: the arm (None: as drawn; else the upper arm's and the forearm's
# directions, in degrees counter-clockwise from the right, and whether the forearm is mirrored, so the hand leads
# with its claws), the claw slashes (from and to angle round FL_CLAW_CENTRE, in degrees clockwise from the right;
# widest px; strength) and how hard the saw runs. He faces us, turned a little to our left, and this is his near
# arm: he raises his claw up and out to our right and holds it, then slashes down across the front of his body to
# his hip on our left, the slashes trailing over his chest; he holds there while they shrink away (solid, so they
# leave no blended colours on him), and brings his hand back to his chest.
FL_SWIPE = [
    (None, None, 0.4), (None, None, 0.45),
    ((358.7, 168, False), None, 0.5), ((358.7, 118, False), None, 0.6),
    ((353.2, 64.8, False), None, 0.7), ((353.2, 64.8, False), None, 0.75),
    ((347.5, 58.2, False), None, 0.8), ((347.5, 58.2, False), None, 0.85),
    ((249.8, 225.5, True), (21.2, 65.6, 8, 1.0), 1.0),
    ((235.4, 235.8, True), (27.9, 65.6, 7, 1.0), 1.0),
    ((249.8, 225.5, True), (39.0, 65.6, 6, 1.0), 1.0),
    ((249.8, 225.5, True), (48.7, 65.6, 4, 1.0), 0.95),
    ((249.8, 225.5, True), (56.7, 65.6, 3, 1.0), 0.9),
    ((249.8, 225.5, True), None, 0.85),
    ((288.7, 199.0, True), None, 0.75), ((319.6, 198.2, False), None, 0.65), ((338.2, 204.9, False), None, 0.55),
    (None, None, 0.45), (None, None, 0.4),
]
FL_CLAW_CENTRE = (428.8, 402.6)   # the slashes' arc (sheet coordinates), from his raised claw bowing out over his
FL_CLAW_R = 269.4                 # ... chest to his claw at his hip
FL_CLAW_GAPS = (-7, 0, 7)         # the three slashes' offsets from that arc, px
FL_CLAW_STAGGER = 0.06            # ... and along it, as a share of its length
FL_CLAW_HEAD = 0.8                # where along a slash it is widest
# His saw is a gold disc mounted in his crotch, seen nearly edge-on, its top running up under his belt. It
# turns on its own axle: its teeth travel along the rim, out from under the belt's rivet row at the top left,
# down the near (left, lit) edge in front of his left thigh, round the bottom in the air between his legs and
# up the far edge, which is sunk in his body: there, from FL_HIDDEN_FROM on, the teeth run on out of sight and
# the far edge stays as drawn. FL_RIM traces the rim through the tooth tips in that order (sheet
# coordinates); FL_RIM_CLOSE closes the outline out of sight, inside the belt and torso.
FL_RIM = [(583, 617), (581, 621), (579.6, 624.6), (577, 626.9), (573, 628.1), (569.4, 629.6), (567.6, 632),
          (567.1, 636), (568, 639), (567, 647), (566, 657), (566, 670), (568, 675), (574, 681), (575, 688),
          (578, 691), (583, 692), (590, 691), (596, 690), (598, 687), (601, 682), (605, 679.6), (608.6, 677.4),
          (609.8, 674.6), (608.2, 670.6), (605, 666.5), (602, 662), (599, 655), (599, 648), (600, 640),
          (600.5, 634), (601, 626)]
FL_RIM_CLOSE = [(606, 622), (606, 606), (578, 606), (578, 614)]
FL_HIDDEN_FROM = (610, 676)       # where the far rim goes into his right thigh
# the belt, in front of the disc: its rivet row and everything above, and below that, everything from the
# disc's right-hand edge on (row: the belt's first column)
FL_BELT_ROW = 623
FL_BELT_RIGHT = {624: 585, 625: 587, 626: 589, 627: 590, 628: 591, 629: 592, 630: 593, 631: 594, 632: 596,
                 633: 597, 634: 597, 635: 597, 636: 597, 637: 598, 638: 598, 639: 598, 640: 598}
FL_AXLE = (588.0, 656.0)          # the disc's centre and foreshortened radii, to space the teeth round it
FL_DISC = (22.0, 36.0)
FL_TEETH = 12                     # teeth round the whole disc
FL_TOOTH_DEPTH = 6.0              # px from a tooth's tip to the bottom of its gullet
FL_NEAR = (98.0, 300.0)           # the near rim's disc angles (0 the far side, 90 the bottom, 180 the near)
FL_NEAR_BAND = 2                  # the near rim's band: white where it faces the light, dark gold elsewhere
FL_FAR_BAND = 5                   # the far rim's dark gold band
FL_LIGHT = (-0.8, -0.6)           # towards the light: up and to the left, as the face's glints have it
FL_LIT = 0.45                     # how squarely a stretch of the near rim must face the light to be lit
FL_FAR_LIT = 0.2                  # ... and of the far rim, for a tooth's upper face to catch a little
FL_STREAK_EVERY = 2               # teeth from one whirr streak to the next along the rim
FL_GOLD, FL_GOLD_DK, FL_WHITE = (237, 208, 71, 255), (211, 161, 62, 255), (255, 255, 255, 255)
# the whirr's streaks lighten the face: (head, tail) over each of its golds
FL_STREAK = {FL_GOLD: (lerp(FL_GOLD, FL_WHITE, 0.8), lerp(FL_GOLD, FL_WHITE, 0.45)),
             FL_GOLD_DK: (lerp(FL_GOLD_DK, FL_WHITE, 0.65), lerp(FL_GOLD_DK, FL_WHITE, 0.35))}
FL_SMEAR_NEAR = lerp(FL_GOLD, FL_WHITE, 0.35)     # the teeth's blur trailing into the near rim's gullets
FL_AIR = 9                        # px out from the tip line the air below the saw can whirr
FL_ARC_EVERY = 2                  # teeth from one whirr arc in the air to the next
FL_SWOOSH_EDGE = (214, 206, 246)  # a swoosh's outer edge: the swipe's lavender


def _layers(m):
    """Distance in from the edge of mask m (0 on its edge pixels), by 4-neighbour steps."""
    d = np.full(m.shape, 99, int)
    cur = m & (_n4(~m) > 0)
    rest = m.copy()
    k = 0
    while cur.any():
        d[cur] = k
        rest &= ~cur
        cur = rest & (_n4(cur) > 0)
        k += 1
    return d


def _grow8(m):
    """m grown by one pixel in all eight directions."""
    g = m.copy()
    g[1:] |= m[:-1]
    g[:-1] |= m[1:]
    g[:, 1:] |= g[:, :-1].copy()
    g[:, :-1] |= g[:, 1:].copy()
    return g


def _smooth(a, sigma):
    r = int(3 * sigma + 0.5)
    t = np.arange(-r, r + 1)
    ker = np.exp(-t ** 2 / (2 * sigma ** 2))
    ker /= ker.sum()
    a = np.apply_along_axis(lambda v: np.convolve(v, ker, mode='same'), 0, a)
    return np.apply_along_axis(lambda v: np.convolve(v, ker, mode='same'), 1, a)


def _fl_notch(f):
    """How far in from the tip line the rim lies, f of the way along one tooth in the direction of travel: a
    rounded gullet, the back ramping out to a short flat tip that leads, then the steep cutting face."""
    g, tip = 0.16, 0.10
    out = np.empty_like(f)
    a = f < g
    out[a] = FL_TOOTH_DEPTH * (1 - 0.3 * (f[a] / g) ** 2)
    b = (f >= g) & (f < 1 - tip)
    out[b] = FL_TOOTH_DEPTH * 0.7 * (1 - (f[b] - g) / (1 - tip - g)) ** 1.15
    out[f >= 1 - tip] = 0
    return out


class FlitchSaw:
    """Flitch's saw at any spin, drawn over his still (or a re-posed copy of it) in the still's coordinates."""

    def __init__(self, still, origin):
        ox, oy = origin
        H, W = still.shape[:2]
        ys, xs = np.mgrid[0:H, 0:W]
        gx, gy = xs + ox, ys + oy
        front = gy <= FL_BELT_ROW
        for row, col in FL_BELT_RIGHT.items():
            front |= (gy == row) & (gx >= col)
        envelope = poly_mask((H, W), [(x - ox, y - oy) for x, y in FL_RIM + FL_RIM_CLOSE])
        # the rim densely sampled (pixel centres), each sample's disc angle, and how many teeth along it is
        rim = [(x - ox + 0.5, y - oy + 0.5) for x, y in FL_RIM]
        samp = []
        for (x0, y0), (x1, y1) in zip(rim, rim[1:]):
            n = max(1, int(math.hypot(x1 - x0, y1 - y0) * 6))
            samp += [(x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n) for i in range(n)]
        samp = np.array(samp + [rim[-1]])
        cx, cy = FL_AXLE[0] - ox, FL_AXLE[1] - oy
        theta = np.degrees(np.unwrap(np.arctan2((samp[:, 1] - cy) / FL_DISC[1], (samp[:, 0] - cx) / FL_DISC[0])))
        along = (theta[0] - theta) / (360.0 / FL_TEETH)
        assert np.all(np.diff(along) > -1e-6), 'FL_RIM must wind one way round the axle'
        # for every pixel in and just round the disc: its distance in from the tip line, and its nearest
        # stretch of rim's place along the rim (in teeth) and disc angle
        zone = envelope.copy()
        for _ in range(2):
            zone |= _n4(zone) > 0
        zy, zx = np.nonzero(zone)
        d = np.hypot(xs[zy, zx][:, None] + 0.5 - samp[None, :, 0], ys[zy, zx][:, None] + 0.5 - samp[None, :, 1])
        nearest = d.argmin(axis=1)
        self.dist = np.full((H, W), -1.0)
        self.dist[zy, zx] = d[np.arange(len(zy)), nearest]
        self.dist[~envelope] = -1.0
        self.along = np.zeros((H, W))
        self.along[zy, zx] = along[nearest]
        ang = np.zeros((H, W))
        ang[zy, zx] = theta[nearest] % 360
        self.near = (ang > FL_NEAR[0]) & (ang < FL_NEAR[1])

        def is_c(c):
            return np.all(still == np.array(c, np.uint8), axis=2)

        white, gold, gold_dk, black = is_c(FL_WHITE), is_c(FL_GOLD), is_c(FL_GOLD_DK), is_c(BLACK)
        # the blade as drawn, wherever it reaches: its gold and white, flooded out from inside the new outline
        # (the belt's rivets are islands of their own), and the black lines in and round it
        near4 = envelope.copy()
        for _ in range(4):
            near4 |= _n4(near4) > 0
        sawc = (white | gold | gold_dk) & near4 & ~front
        old = sawc & envelope
        while True:
            grown = old | (_grow8(old) & sawc)
            if (grown == old).all():
                break
            old = grown
        drawn = old | (black & _grow8(old) & near4 & ~front)
        self.redraw = (envelope | drawn) & ~front
        # its face, away from the rim: the gold, the dark gold shading and the two glints (white well inside
        # the blade), with the rim's lines (the outline, the white band and the dark gold squeezed between
        # black) grown over from them
        self.glint = white & drawn & (_layers(drawn) >= 4)
        rim_dk = np.zeros((H, W), bool)
        for y in range(H):
            x = 0
            while x < W:
                if not gold_dk[y, x]:
                    x += 1
                    continue
                x1 = x
                while x1 < W and gold_dk[y, x1]:
                    x1 += 1
                if 0 < x and x1 < W and black[y, x - 1] and black[y, x1] and x1 - x <= 3:
                    rim_dk[y, x:x1] = True
                x = x1
        keep = envelope & ~front & (gold | self.glint | (gold_dk & ~rim_dk))
        by, bx = np.nonzero(zone)
        self.box = (slice(by.min() - 2, by.max() + 3), slice(bx.min() - 2, bx.max() + 3))
        self.face = still.copy()
        self.face[self.box] = inpaint(still[self.box], ~keep[self.box], outline=False)
        # what shows through a gullet: his body as drawn (thigh and belt in the drawn gullets), grown in where
        # the blade covered it, and the gap between his legs; never the rivets' gold and white
        self.behind = inpaint(still, drawn | (near4 & (white | gold | gold_dk)))
        self.front, self.envelope, self.drawn = front, envelope, drawn
        # the far rim from where it goes into his right thigh: its teeth are out of sight, the blade there as
        # drawn
        hy, hx = FL_HIDDEN_FROM[1] - oy, FL_HIDDEN_FROM[0] - ox
        self.hidden = zone & (self.along >= self.along[hy, hx])
        outside = ~envelope & ~front
        static = np.where(self.redraw[..., None], self.behind, still)
        alpha = static[..., 3]
        # the air round the free rim (reached through air only), with each pixel's distance out from the tip
        # line and place along the rim
        open_air = outside & (alpha == 0)
        reach = envelope & ~front & (_n4(open_air) > 0)
        for _ in range(FL_AIR):
            reach |= (_n4(reach) > 0) & open_air
        self.air = reach & open_air
        ay, ax = np.nonzero(self.air)
        d = np.hypot(ax[:, None] + 0.5 - samp[None, :, 0], ay[:, None] + 0.5 - samp[None, :, 1])
        nearest = d.argmin(axis=1)
        self.air_dist = np.zeros((H, W))
        self.air_dist[ay, ax] = d[np.arange(len(ay)), nearest]
        self.air_along = np.zeros((H, W))
        self.air_along[ay, ax] = along[nearest]
        self.light = np.array(FL_LIGHT) / math.hypot(*FL_LIGHT)

    def disc(self, phase):
        """The saw's pixels with its teeth `phase` teeth along (the hidden far edge as drawn)."""
        return ((self.envelope & ~self.hidden & (self.dist >= _fl_notch((self.along - phase) % 1.0)))
                | (self.hidden & self.drawn))

    def facing(self, m):
        """How squarely each pixel's nearest stretch of m's outline faces the light (-1 .. 1)."""
        b = np.zeros(m.shape)
        b[self.box] = _smooth(m[self.box].astype(float), 1.3)
        dy, dx = np.gradient(b)
        return -(dx * self.light[0] + dy * self.light[1]) / (np.hypot(dx, dy) + 1e-9)

    def draw(self, img, phase, streaks=(), streak_len=0.0, smear=0.0, speed=0.0, arcs=(), arc_rate=1.0):
        """img with the saw `phase` teeth round. The whirr: streaks are the depths (px in from the tips) of light
        streaks along the face that run with the teeth, one every FL_STREAK_EVERY teeth and streak_len of that
        long; smear is how strongly the teeth's gold trails into the gullets they leave, turning `speed` teeth
        a frame; arcs are (px out from the tips, length, width, strength) of white crescents swooshing round
        the free rim in the air below it, one every FL_ARC_EVERY teeth, running arc_rate times as fast as the
        teeth."""
        m = self.disc(phase)
        k = _layers(m)
        fac = self.facing(m)
        out = img.copy()
        out[self.redraw] = self.behind[self.redraw]
        vis = m & ~self.front
        out[vis] = self.face[vis]
        near, far = vis & self.near, vis & ~self.near
        band = near & (k >= 1) & (k <= FL_NEAR_BAND)
        out[band & (fac > FL_LIT)] = FL_WHITE
        out[band & (fac <= FL_LIT)] = FL_GOLD_DK
        out[near & (k == FL_NEAR_BAND + 1)] = BLACK
        out[far & (k >= 1) & (k <= FL_FAR_BAND)] = FL_GOLD_DK
        out[far & (k == 1) & (fac > FL_FAR_LIT)] = FL_GOLD
        out[far & (k == 1) & (fac > FL_FAR_LIT + 0.25)] = FL_WHITE
        out[vis & (k == 0)] = BLACK
        on_face = vis & (k > max(FL_NEAR_BAND + 1, FL_FAR_BAND)) & ~self.glint
        for j, depth in enumerate(streaks):
            pos = ((self.along - phase) / FL_STREAK_EVERY - j / len(streaks)) % 1.0
            on = on_face & (np.abs(self.dist - depth) < 0.5) & (pos < streak_len)
            head = on & (pos >= 0.55 * streak_len)          # the leading end is the brightest
            for under_c, (hi, lo) in FL_STREAK.items():
                under = np.all(out == np.array(under_c, np.uint8), axis=2)
                out[on & under & ~head] = lo
                out[head & under] = hi
        if smear > 0 and speed > 0:
            cover = sum(self.disc(phase - speed * t).astype(float) for t in (0.25, 0.5, 0.75, 1.0)) / 4
            trail = (cover > 0) & ~m & self.redraw
            blur = canvas(out.shape[1], out.shape[0])
            blur[trail & self.near] = FL_SMEAR_NEAR
            blur[trail & ~self.near] = FL_GOLD_DK
            blur[trail, 3] = np.round(255 * smear * cover[trail]).astype(np.uint8)
            over(out, blur)
        if arcs:
            whirr = canvas(out.shape[1], out.shape[0])
            for j, (off, length, width, strength) in enumerate(arcs):
                t = ((self.air_along - phase * arc_rate) / FL_ARC_EVERY - j / len(arcs)) % 1.0 / length
                live = self.air & (t < 1)
                w = 1 + (width - 1) * np.sin(np.pi * np.clip(t, 0, 1)) ** 0.8   # thickest midway
                on = live & (self.air_dist >= off - 0.5) & (self.air_dist < off - 0.5 + w)
                edge = on & (self.air_dist >= off + w - 1.5) & (w >= 2)       # its outer edge, lavender
                a = np.round(255 * strength * np.clip(0.3 + 0.7 * t, 0, 1)).astype(np.uint8)  # the head leads
                for mask, rgb in ((on & ~edge, (255, 255, 255)), (edge, FL_SWOOSH_EDGE)):
                    stronger = mask & (a > whirr[..., 3])
                    whirr[stronger, :3] = rgb
                    whirr[stronger, 3] = a[stronger]
            over(out, whirr)
        return out


def _fl_grow(img, hole):
    """Grow img's own colours (opaque, not outline) into hole, ring by ring: each pixel takes the colour most of
    its filled neighbours have (edge neighbours count double)."""
    img, hole = img.copy(), hole.copy()
    H, W = hole.shape
    while hole.any():
        updates = []
        for y, x in zip(*np.nonzero(hole)):
            counts = {}
            for ddy in (-1, 0, 1):
                for ddx in (-1, 0, 1):
                    ny, nx = y + ddy, x + ddx
                    if (ddy or ddx) and 0 <= ny < H and 0 <= nx < W and not hole[ny, nx] \
                            and img[ny, nx, 3] == 255 and int(img[ny, nx, :3].astype(int).sum()) >= 40:
                        px = tuple(int(v) for v in img[ny, nx])
                        counts[px] = counts.get(px, 0) + (2 if ddx == 0 or ddy == 0 else 1)
            if counts:
                updates.append((y, x, max(sorted(counts), key=lambda k: counts[k])))
        if not updates:
            break
        for y, x, px in updates:
            img[y, x] = px
            hole[y, x] = False
    return img


def _turn_point(p, pivot, deg):
    """p turned deg counter-clockwise (on screen) about pivot."""
    th = math.radians(deg)
    x, y = p[0] - pivot[0], p[1] - pivot[1]
    return (pivot[0] + x * math.cos(th) + y * math.sin(th), pivot[1] - x * math.sin(th) + y * math.cos(th))


def _fl_place(piece, pivot, deg, to, mirror=False):
    """A cut-out (on its canvas) mirrored left to right about pivot if asked, turned deg counter-clockwise about
    it and moved so pivot lands on `to` (to the nearest pixel), with a clean outline. Same canvas."""
    ys, xs = np.nonzero(piece[..., 3])
    reach = int(math.ceil(np.hypot(xs + 0.5 - pivot[0], ys + 0.5 - pivot[1]).max())) + 3
    x0, y0 = int(math.floor(pivot[0])) - reach, int(math.floor(pivot[1])) - reach
    size = 2 * reach + 2
    box = over(canvas(size, size), piece, -x0, -y0)
    px, py = pivot[0] - x0, pivot[1] - y0
    if mirror:
        box = np.ascontiguousarray(box[:, ::-1])
        px = size - px
    turned = clean_cutout(rotate_majority(box, (px, py), deg))
    return over(np.zeros_like(piece), turned, int(round(to[0] - px)), int(round(to[1] - py)))


def _fl_claws(img, centre, a0, a1, width, strength):
    """Three claw slashes side by side along arcs round centre, from angle a0 to a1 (degrees clockwise from
    the right): each grows from a point to `width` px near its head and closes to a point; white edged with
    the swipe's lavender, at `strength` opacity."""
    H, W = img.shape[:2]
    ys, xs = np.mgrid[0:H, 0:W]
    r = np.hypot(xs + 0.5 - centre[0], ys + 0.5 - centre[1])
    ang = np.degrees(np.arctan2(ys + 0.5 - centre[1], xs + 0.5 - centre[0]))
    t = ((ang - a0 + 540) % 360 - 180) / (a1 - a0)          # 0 at a0, 1 at a1
    a = int(round(255 * strength))
    layer = np.zeros_like(img)
    for k, gap in enumerate(FL_CLAW_GAPS):
        tk = t + (k - 1) * FL_CLAW_STAGGER
        w = width * np.where(tk < FL_CLAW_HEAD, np.clip(tk / FL_CLAW_HEAD, 0, 1) ** 0.9,
                             np.clip((1 - tk) / (1 - FL_CLAW_HEAD), 0, 1) ** 0.5)
        d = np.abs(r - (FL_CLAW_R + gap))
        on = (tk >= 0) & (tk <= 1) & (d <= w / 2) & (w >= 0.6)
        core = on & (d <= w / 2 - 1)
        layer[on & ~core] = FL_SWOOSH_EDGE + (a,)
        layer[core] = (255, 255, 255, a)
    return over(img, layer)


def flitch(sheet):
    still = sheet.copy()
    ox, oy = FLITCH[0], FLITCH[1]
    H0, W0 = still.shape[:2]
    saw = FlitchSaw(still, (ox, oy))

    def rel(pts):
        return [(x - ox, y - oy) for x, y in pts]

    WIDE = 288

    def on_canvas(img, w, dy):
        c = canvas(w, H0)
        over(c, img, 0, dy)
        return c

    # ---- the arm on the party's side, in two cut-outs: the upper arm (its root a ball round the shoulder, its
    # end grown under the elbow) and the forearm with its bracer, wristband and hand; and his body without it
    opaque = still[..., 3] == 255
    blackpx = (still[..., :3].astype(int).sum(axis=2) < 40) & opaque

    def colours(cs):
        return np.any([np.all(still[..., :3] == np.array(c, np.uint8), axis=2) for c in cs], axis=0) & opaque

    flesh, bronze, band = colours(FL_FLESH), colours(FL_BRONZE), colours(FL_BAND)
    ys, xs = np.mgrid[0:H0, 0:W0]
    strap = bronze & (xs + ox < FL_STRAP_RIGHT)
    fore_zone, upper_zone = poly_mask(still.shape, rel(FL_FORE)), poly_mask(still.shape, rel(FL_UPPER))
    fore_fill = fore_zone & (flesh | bronze | band) & ~strap
    upper_fill = upper_zone & flesh & ~fore_fill
    fore = fore_fill | (fore_zone & blackpx & (_n4(fore_fill) > 0) & ~upper_fill)
    upper = upper_fill | (upper_zone & blackpx & (_n4(upper_fill) > 0) & ~fore)
    # outline and bronze of the arm the zones miss: right of his body, above his tail
    stray = opaque & (xs + ox >= 615) & (ys + oy < 600) & ~(upper | fore)
    fore |= stray & ((ys + oy >= 566) | (xs + ox >= 640))
    upper |= stray & ~fore

    shoulder = (FL_SHOULDER[0] - ox, FL_SHOULDER[1] - oy)
    elbow = (FL_ELBOW[0] - ox, FL_ELBOW[1] - oy)
    ball = (xs + 0.5 - shoulder[0]) ** 2 + (ys + 0.5 - shoulder[1]) ** 2 <= FL_SHOULDER_R ** 2
    shape = ((poly_mask(still.shape, rel(FL_UPPER_END)) | upper) & (xs + 0.5 >= shoulder[0])) | ball
    upper_img = still.copy()
    upper_img[~(upper & shape) | blackpx] = 0            # its outline is redrawn round its new shape
    upper_img = _fl_grow(upper_img, shape & (upper_img[..., 3] == 0))
    upper_img[~shape] = 0
    upper_piece = clean_cutout(on_canvas(upper_img, WIDE, 0))
    fore_piece = on_canvas(np.where(fore[..., None], still, 0).astype(np.uint8), WIDE, 0)
    strap_line = blackpx & (_n4(strap) > 0) & ~upper & ~fore & (xs + ox < 610) & (ys + oy < 582)
    strap_piece = on_canvas(np.where((strap | strap_line)[..., None], still, 0).astype(np.uint8), WIDE, 0)
    side = poly_mask(still.shape, rel(FL_SIDE))
    armless = still.copy()
    armless[(upper | fore) & ~side] = 0
    armless = inpaint(armless, (upper | fore) & side)

    # ---- combat: an eased bob, the saw idling round a sixth of a tooth a frame (two teeth a loop), whirring:
    # light streaks on its face and swooshes in the air below it (three times as fast, so they too loop)
    bob = []
    for i in range(12):
        lift = int(round(2 - 2 * math.cos(2 * math.pi * i / 12)))
        spun = saw.draw(still, i / 6, streaks=(8, 14), streak_len=0.45,
                        arcs=((2, 0.6, 3, 1.0), (6, 0.45, 2, 0.75)), arc_rate=3.0)
        bob.append(Frame(on_canvas(spun, W0, -lift)))

    # ---- attack: the swipe (FL_SWIPE), while the saw revs up into it (rev: how hard it runs) and runs down
    # after it. At rest the arm is the still's own; posed, the upper arm turns about the shoulder (the strap
    # over its root), and the forearm, in front, follows the elbow round.
    claw_centre = (FL_CLAW_CENTRE[0] - ox, FL_CLAW_CENTRE[1] - oy)
    attack = []
    phase = 0.0
    upper_len = math.hypot(elbow[0] - shoulder[0], elbow[1] - shoulder[1])
    for arm, claws, rev in FL_SWIPE:
        speed = 0.1 + 0.28 * rev
        phase += speed
        at_rest = arm is None
        # (the swooshes run half as fast again as the teeth: any faster and at full rev they would seem to
        # jump back)
        body = saw.draw(still if at_rest else armless, phase, streaks=(7, 11, 15) if rev >= 0.8 else (8, 14),
                        streak_len=0.3 + 0.3 * rev, smear=0.55 * rev, speed=speed,
                        arcs=((2, 0.5 + 0.25 * rev, 2 + 2 * rev, 1.0), (6, 0.4 + 0.2 * rev, 2 + rev, 0.6 + 0.3 * rev)),
                        arc_rate=1.5)
        img = on_canvas(body, WIDE, 0)
        hand = None
        if not at_rest:
            upper_dir, fore_dir, mirror = arm
            over(img, _fl_place(upper_piece, shoulder, upper_dir - FL_UPPER_AT, shoulder))
            over(img, strap_piece)
            th = math.radians(upper_dir)
            at = (shoulder[0] + upper_len * math.cos(th), shoulder[1] - upper_len * math.sin(th))
            hand = _fl_place(fore_piece, elbow, fore_dir - (180 - FL_FORE_AT if mirror else FL_FORE_AT), at, mirror)
        if claws:                   # the slashes, behind the forearm and hand that made them
            _fl_claws(img, claw_centre, *claws)
        if hand is not None:
            over(img, hand)
        attack.append(Frame(img))
    return [Anim('flitch', 'combat', 12.0, True, bob),
            Anim('flitch', 'attack', 24.0, False, attack)]


# ---------------------------------------------------------------- Moon Pig

PIG_LEG = {'A': BLACK, 'D': (241, 189, 129, 255), 'E': (182, 140, 90, 255), 'F': (252, 224, 191, 255)}
PIG_NUB = [          # one of the little legs, toe down
    '.AAAAA.',
    'AFFDDEA',
    'AFDDDEA',
    'ADDDDEA',
    'ADDDDEA',
    'ADDDEEA',
    'AEDDEEA',
    '.AEEEA.',
    '..AAA..',
]
PIG_FRONT = [        # a front leg: the narrow toes under the snout
    '.AAAA.',
    'AFFDEA',
    'AFDDEA',
    'ADDDEA',
    'ADDDEA',
    'ADDDEA',
    'ADDEEA',
    'AEDEEA',
    '.AEEA.',
    '..AA..',
]
PIG_BELLY_FROM = 418        # sheet row where the legs start to show under the body


def moon_pig(sheet):
    still = sheet.copy()
    ox, oy = MOON_PIG[0], MOON_PIG[1]
    H0, W0 = still.shape[:2]
    rgb = still[..., :3].astype(int)
    a = still[..., 3]
    leg_col = (a == 255) & (rgb[..., 0] > rgb[..., 2] + 40)        # the peach toes
    # body: everything but the legs, their outlines and the shadow
    lp = np.pad(leg_col, 2)
    near_leg = np.zeros_like(leg_col)
    for ddy in range(-2, 3):
        for ddx in range(-2, 3):
            near_leg |= lp[2 + ddy:2 + ddy + H0, 2 + ddx:2 + ddx + W0]
    body_c = (rgb[..., 0] > 150) & (a == 255) & ~leg_col               # pig white and its grey shade
    body = still.copy()
    body[is_shadow(still)] = 0
    drop = leg_col | (near_leg & ~body_c & (rgb.sum(axis=2) < 40))
    drop[:PIG_BELLY_FROM - oy] = False
    body[drop] = 0
    # close the belly: under each column's lowest body pixel, one outline pixel
    for x in range(W0):
        col = np.nonzero(body[:, x, 3] == 255)[0]
        if not len(col):
            continue
        yb = col.max()
        if yb >= PIG_BELLY_FROM - oy - 2 and yb + 1 < H0 and tuple(body[yb, x]) != BLACK:
            body[yb + 1, x] = BLACK

    LEGS = [462, 476, 492, 508, 526, 543]       # sheet x (centres) of the little legs, back to front
    FRONT = [565, 572, 578, 583]                # the front toes, under the snout
    EXTRA = 6
    W, H = W0, H0 + EXTRA

    def leg_layer(phase):
        lay = canvas(W, H)
        for i, lx in enumerate(LEGS + FRONT):
            front = lx in FRONT
            spr = PIG_FRONT if front else PIG_NUB
            w = len(spr[0])
            down = (i + phase) % 2 == 0
            x = lx - ox - w // 2 + (2 if down else -1)
            y = (85 if front else 88) - (0 if down else 3)
            p = canvas(w, len(spr))
            patch(p, 0, 0, spr, {**PIG_LEG, '.': (0, 0, 0, 0)})
            over(lay, p, x, y)
        return lay

    def shadow_layer():
        lay = canvas(W, H)
        im = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(im).ellipse([8, H - 13, 172, H - 2], fill=SHADOW)
        return np.array(im)

    def frame(dx, phase, bump):
        img = canvas(W, H)
        sh = shadow_layer()
        over(img, sh, dx, 0)
        over(img, leg_layer(phase), dx, 0)
        over(img, body, dx, -bump)
        return Frame(img)

    offsets = [0, 3, 6, 8, 6, 3]
    frames = [frame(dx, i % 2, i % 2) for i, dx in enumerate(offsets)]
    return [Anim('moon_pig', 'combat', 12.0, True, frames)]


# ================================================================================================ sheets

SHEET_W = 1024                 # a creature's sheet is at most this wide
SOURCES_DIR = 'tools/art/sources'
SHEETS_DIR = 'assets/characters'
HEADER = '[gd_resource type="SpriteFrames" format=3]'


def key_of(img):
    return img.tobytes() + bytes(str(img.shape), 'ascii')


def pack(imgs):
    """Shelf-pack images left to right in rows at most SHEET_W wide, in the order given. Returns the sheet and
    each image's rect."""
    rects, x, y, rowh, wide = [], 0, 0, 0, 0
    for img in imgs:
        h, w = img.shape[:2]
        if x and x + w > SHEET_W:
            x, y, rowh = 0, y + rowh, 0
        rects.append((x, y, w, h))
        x += w
        rowh = max(rowh, h)
        wide = max(wide, x)
    sheet = np.zeros((y + rowh, wide, 4), np.uint8)
    for img, (x, y, w, h) in zip(imgs, rects):
        sheet[y:y + h, x:x + w] = img
    return sheet, rects


def read_tres(path):
    """The parts of a SpriteFrames file this script keeps: header, ext resource, every animation except the ones
    it writes, and the sub-resources those use, each with the pixels its region currently shows."""
    text = open(path, encoding='utf-8').read()
    header = text.split('\n', 1)[0]
    ext = re.search(r'^\[ext_resource [^\n]*\]$', text, re.M).group(0)
    ext_id = re.search(r'id="([^"]+)"', ext).group(1)
    atlas = np.array(Image.open(re.search(r'path="res://([^"]+)"', ext).group(1)).convert('RGBA'))
    subs = {}
    for m in re.finditer(r'(\[sub_resource type="AtlasTexture" id="([^"]+)"\]\n(?:[^\n\[][^\n]*\n?)*)', text):
        subs[m.group(2)] = m.group(1).rstrip('\n')
    anims = []
    for m in re.finditer(r'\{\n"frames": \[(.*?)\],\n"loop": (\w+),\n"name": &"([^"]+)",\n"speed": ([0-9.]+)\n\}',
                         text, re.S):
        frames = [(float(d), sid) for d, sid in
                  re.findall(r'"duration": ([0-9.]+),\n"texture": SubResource\("([^"]+)"\)', m.group(1))]
        anims.append({'name': m.group(3), 'loop': m.group(2), 'speed': m.group(4), 'frames': frames})
    kept = sorted((an for an in anims if an['name'] not in OWN_ANIMS), key=lambda a: a['name'])
    order = []                                  # kept sub ids in order of first use
    for an in kept:
        for _, sid in an['frames']:
            if sid not in order:
                order.append(sid)
    pixels = {}
    for sid in order:
        x, y, w, h = (int(float(v)) for v in re.search(r'region = Rect2\(([^)]*)\)', subs[sid]).group(1).split(','))
        pixels[sid] = crop(atlas, (x, y, w, h))
    return header, ext_id, kept, {sid: subs[sid] for sid in order}, order, pixels


def fmt_float(v):
    s = repr(float(v))
    return s


def write_tres(path, cid, sheet_path, new_anims, parsed, kept_rect):
    """Rewrite a SpriteFrames file: keep its header and every animation except the ones this script writes, point
    every AtlasTexture at the creature's sheet, then add the new animations."""
    header, ext_id, kept, kept_subs, order, _ = parsed
    ext = '[ext_resource type="Texture2D" path="res://%s" id="%s"]' % (sheet_path, ext_id)
    out_subs = []
    for sid in order:
        body = re.sub(r'region = Rect2\([^)]*\)', 'region = Rect2(%d, %d, %d, %d)' % kept_rect[sid], kept_subs[sid])
        out_subs.append((sid, body))
    out_anims = list(kept)

    def sub(rect, tag):
        sid = 'AtlasTexture_%s' % tag
        out_subs.append((sid, '[sub_resource type="AtlasTexture" id="%s"]\natlas = ExtResource("%s")\n'
                              'region = Rect2(%d, %d, %d, %d)\nfilter_clip = true' % ((sid, ext_id) + tuple(rect))))
        return sid

    for an in new_anims:
        frames = []
        seen = {}
        for i, f in enumerate(an.frames):
            if f.rect not in seen:
                seen[f.rect] = sub(f.rect, '%s_%s_%d' % (cid, an.name, len(seen)))
            frames.append((f.duration, seen[f.rect]))
        out_anims.append({'name': an.name, 'loop': 'true' if an.loop else 'false',
                          'speed': fmt_float(an.fps), 'frames': frames})
    out_anims.sort(key=lambda a: a['name'])

    lines = [header, '', ext, '']
    for _, body in out_subs:
        lines += [body, '']
    lines.append('[resource]')
    parts = []
    for an in out_anims:
        fr = ', '.join('{\n"duration": %s,\n"texture": SubResource("%s")\n}' % (fmt_float(d), sid)
                       for d, sid in an['frames'])
        parts.append('{\n"frames": [%s],\n"loop": %s,\n"name": &"%s",\n"speed": %s\n}'
                     % (fr, an['loop'], an['name'], an['speed']))
    lines.append('animations = [' + ', '.join(parts) + ']')
    data = '\n'.join(lines) + '\n'
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(data)


# ================================================================================================ previews

def preview(an):
    s = PREVIEW_SCALE
    imgs = [f.img for f in an.frames]
    w, h = imgs[0].shape[1], imgs[0].shape[0]
    gap = 6

    def on_bg(a):
        bg = Image.new('RGBA', (a.shape[1], a.shape[0]), PREVIEW_BG + (255,))
        bg.alpha_composite(Image.fromarray(a, 'RGBA'))
        return bg.convert('RGB').resize((a.shape[1] * s, a.shape[0] * s), Image.NEAREST)

    # the strip: each distinct frame once, in order
    distinct = []
    for f, a in zip(an.frames, imgs):
        if not distinct or distinct[-1][0] != f.rect:
            distinct.append((f.rect, a))
    strip = Image.new('RGB', ((w + gap) * s * len(distinct) - gap * s, h * s), (236, 236, 236))
    for i, (_, a) in enumerate(distinct):
        strip.paste(on_bg(a), (i * (w + gap) * s, 0))
    base = os.path.join(PREVIEW_DIR, '%s-%s' % (an.cid, an.name))
    strip.save(base + '.png', optimize=False)

    # the gif at the animation's real speed; a one-shot attack first shows the creature at rest
    seq = [(on_bg(a), f.duration / an.fps) for f, a in zip(an.frames, imgs)]
    if not an.loop and an.still is not None:
        rest = canvas(w, h)
        over(rest, an.still)
        seq.insert(0, (on_bg(rest), 0.8))
        seq[-1] = (seq[-1][0], seq[-1][1] + 0.2)
    pal = [im.quantize(colors=255, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE) for im, _ in seq]
    pal[0].save(base + '.gif', save_all=True, append_images=pal[1:], loop=0,
                duration=[int(round(d * 1000)) for _, d in seq], disposal=1, optimize=False)


# ================================================================================================ main

STILLS = {'tvrtle': TVRTLE, 'chickitten': CHICK, 'chickitten_purple': CHICK_PURPLE, 'dogs': DOGS,
          'maymum': MAYMUM, 'flitch': FLITCH, 'moon_pig': MOON_PIG}


def main():
    """Per creature: read its source still (tools/art/sources/<id>.png), draw its animations, and write
    assets/characters/<id>.png (the frames of the animations it keeps, then the new ones) and its .tres."""
    os.makedirs(PREVIEW_DIR, exist_ok=True)
    os.makedirs(SHEETS_DIR, exist_ok=True)
    draw = {'tvrtle': lambda src: tvrtle(src),
            'chickitten': lambda src: chickitten(src, 'chickitten', CHICK),
            'chickitten_purple': lambda src: chickitten(src, 'chickitten_purple', CHICK_PURPLE),
            'dogs': lambda src: dogs(src), 'maymum': lambda src: maymum(src),
            'flitch': lambda src: flitch(src), 'moon_pig': lambda src: moon_pig(src)}
    for cid, rect in STILLS.items():
        src = np.array(Image.open(os.path.join(SOURCES_DIR, cid + '.png')).convert('RGBA'))
        assert src.shape[:2] == (rect[3], rect[2]), (cid, src.shape)
        anims = draw[cid](src)
        for an in anims:
            an.still = src
            sizes = {(f.img.shape[1], f.img.shape[0]) for f in an.frames if f.img is not None}
            assert len(sizes) <= 1, (cid, an.name, sizes)
            for f in an.frames:
                if f.img is None:
                    f.img = src.copy()          # a frame that shows the still as it is
            assert len({(f.img.shape[1], f.img.shape[0]) for f in an.frames}) == 1, (cid, an.name)

        path = os.path.join(FRAMES_DIR, cid + '.tres')
        parsed = read_tres(path)
        # every distinct image once, in order of first use: the kept animations' frames, then the drawn ones
        uniq = {}
        for sid in parsed[4]:
            uniq.setdefault(key_of(parsed[5][sid]), parsed[5][sid])
        for an in anims:
            for f in an.frames:
                uniq.setdefault(key_of(f.img), f.img)
        keys = list(uniq)
        sheet, rects = pack([uniq[k] for k in keys])
        where = dict(zip(keys, rects))
        for an in anims:
            for f in an.frames:
                f.rect = where[key_of(f.img)]
        kept_rect = {sid: where[key_of(parsed[5][sid])] for sid in parsed[4]}

        sheet_path = '%s/%s.png' % (SHEETS_DIR, cid)
        Image.fromarray(sheet, 'RGBA').save(sheet_path)
        write_tres(path, cid, sheet_path, anims, parsed, kept_rect)
        for an in anims:
            preview(an)
        print('%s: sheet %dx%d, %d images' % (cid, sheet.shape[1], sheet.shape[0], len(keys)))
        for an in anims:
            print('  %-7s %2d frames  %5.2f fps  %s' % (an.name, len(an.frames), an.fps,
                                                       sorted({f.rect for f in an.frames})))


if __name__ == '__main__':
    main()
