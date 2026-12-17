"""Draw the combat idles and attacks of the six tileset creatures, place them in assets/tileset.png and
write their SpriteFrames (data/frames/*.tres) and previews (docs/art/enemies/).

Every frame is built from the creature's own pixels in the sheet: cut-out parts are moved, re-posed (rotated
RotSprite-style, so outlines stay one pixel and nothing is smoothed) or redrawn in the creature's palette.

    tvrtle             combat: a hover            attack: the screen flares, a light cone fans out and fades
    chickitten(_purple) combat: a hop (crouch, up about 10 px, land)
    dogs               combat: both weeners flaccid, then both erect
    maymum             combat: his right arm (the visible one) slowly rises into a gesture at the party;
                               the forearm and hand are redrawn as pixel art for each key pose
    flitch             combat: a gentle bob       attack: the right arm swipes; both: a new circular saw at
                               the crotch, teeth placed per frame so it spins
    moon_pig           combat: a fast scuttle back and forth on busily alternating legs

Placement: frames go into 48-px cells that are fully transparent and referenced by nothing (no region in
data/frames/*.tres or maps/*.tscn, no tile in a map's tile_map_data, no tile index in Ui/UiGraphics.cs), and
into new rows at the bottom of the sheet when those run out. Cells used only by the combat/attack
animations this script writes count as its own, so a rerun clears and refills them: running it twice gives
byte-identical files. Existing pixels never change.

usage (from the repo root): python tools/art/enemy_frames.py
"""
import base64
import math
import os
import re
import struct

import numpy as np
from PIL import Image, ImageDraw

SHEET = 'assets/tileset.png'
FRAMES_DIR = 'data/frames'
PREVIEW_DIR = 'docs/art/enemies'
T = 48
COLS = 17                      # 816 / 48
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


# ------------------------------------------------------------------------------------------------ RotSprite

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


def rotate(img, pivot, deg):
    """Rotate img about pivot (x, y) by deg, counter-clockwise as seen on screen. RotSprite: Scale2x three
    times, then each output pixel samples the 8x image at its rotated centre. Same canvas size."""
    if deg % 360 == 0:
        return img.copy()
    big = _scale2x(_scale2x(_scale2x(np.ascontiguousarray(img))))
    H, W = img.shape[:2]
    th = math.radians(deg)
    c, s = math.cos(th), math.sin(th)
    ys, xs = np.mgrid[0:H, 0:W]
    dx, dy = xs + 0.5 - pivot[0], ys + 0.5 - pivot[1]
    # screen-CCW rotation with y down: x' = x c + y s, y' = -x s + y c; invert it
    sx = dx * c - dy * s + pivot[0]
    sy = dx * s + dy * c + pivot[1]
    bx, by = np.floor(sx * 8).astype(int), np.floor(sy * 8).astype(int)
    ok = (bx >= 0) & (by >= 0) & (bx < W * 8) & (by < H * 8)
    out = np.zeros_like(img)
    out[ok] = big[by[ok], bx[ok]]
    return out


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
    still = crop(sheet, TVRTLE)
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
    still = crop(sheet, rect)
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
    still = crop(sheet, DOGS)
    flaccid, erect = still.copy(), still.copy()
    patch(flaccid, 408 - DOGS[0], 632 - DOGS[1], DOG_LEFT_FLACCID, DOG_LEFT)
    patch(erect, 452 - DOGS[0], 637 - DOGS[1], DOG_RIGHT_ERECT, DOG_RIGHT)
    return [Anim('dogs', 'combat', 2.0, True, [Frame(flaccid), Frame(erect)])]


# ---------------------------------------------------------------- Maymum

# the top edge of his forearm, which is also the outline of the thigh above it (sheet coordinates)
MAY_FOREARM_TOP = [(40, 693), (44, 695), (50, 701), (60, 706), (66, 708), (81, 708), (90, 710),
                   (98, 713), (104, 717), (108, 718)]
MAY_ELBOW = (16, 684)          # centre of the elbow, where the redrawn forearm starts
MAY_CUT = 684                  # sheet row where the upper arm ends and the redrawn elbow begins
MAY_FOREARM = 62               # elbow to wrist
MAY_HAND = 1.2                 # the hand outlines below are drawn at this scale
MAY_LIGHT, MAY_MID, MAY_DARK = (231, 221, 207, 255), (205, 192, 175, 255), (160, 150, 137, 255)


def maymum(sheet):
    still = crop(sheet, MAYMUM)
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
    C = (MAY_ELBOW[0] - ox + 0.5, MAY_ELBOW[1] - oy + 0.5)

    def mask_of(pts=None, circle=None, ellipse=None):
        im = Image.new('L', (W, H), 0)
        d = ImageDraw.Draw(im)
        if pts:
            d.polygon([(x - 0.5, y - 0.5) for x, y in pts], fill=1)
        if circle:
            (cx, cy), r = circle
            d.ellipse([cx - r - 0.5, cy - r - 0.5, cx + r - 0.5, cy + r - 0.5], fill=1)
        if ellipse:
            x0, y0, x1, y1 = ellipse
            d.ellipse([x0, y0, x1, y1], fill=1)
        return np.array(im, bool)

    def edge(m, against):
        """Pixels of m with a 4-neighbour outside `against`."""
        o = np.pad(~against, 1, constant_values=True)
        return m & (o[:-2, 1:-1] | o[2:, 1:-1] | o[1:-1, :-2] | o[1:-1, 2:])

    def arm_pose(angle, open_hand=False, tilt=0.0, duration=1.0):
        """The forearm and hand drawn fresh as pixel art: the forearm raised `angle` degrees above level,
        bent at an elbow resting on the ground beside him."""
        th = math.radians(angle)
        d = (math.cos(th), -math.sin(th))
        n = (-math.sin(th), -math.cos(th))          # the forearm's upper side
        Wr = (C[0] + MAY_FOREARM * d[0], C[1] + MAY_FOREARM * d[1])
        re, rw = 9.0, 7.0
        fore_m = mask_of([(C[0] + n[0] * re, C[1] + n[1] * re), (Wr[0] + n[0] * rw, Wr[1] + n[1] * rw),
                          (Wr[0] - n[0] * rw, Wr[1] - n[1] * rw), (C[0] - n[0] * re, C[1] - n[1] * re)],
                         circle=(C, re))
        # the hand, in its own frame from the wrist: u along the fingers, v towards the thumb side
        ht = th + math.radians(tilt)
        hd = (math.cos(ht), -math.sin(ht))
        hn = (-math.sin(ht), -math.cos(ht))

        def hp(u, v):
            u, v = u * MAY_HAND, v * MAY_HAND
            return (Wr[0] + hd[0] * u + hn[0] * v, Wr[1] + hd[1] * u + hn[1] * v)
        if open_hand:
            palm = [(-2, 6), (6, 7), (12, 6), (25, 7), (27, 4), (27, -3), (24, -6), (12, -7), (4, -7), (-2, -6)]
            thumb = [(3, 6), (8, 12), (12, 14), (14, 12), (12, 8), (9, 6)]
            lines = [((14, 3.5), (25, 3.5)), ((14, 0.5), (26, 0.5)), ((14, -2.5), (25, -2.5))]
        else:
            palm = [(-2, 6), (6, 7), (13, 6), (20, 5), (22, 2), (22, -3), (19, -6), (12, -7), (4, -7), (-2, -6)]
            thumb = [(4, 6), (9, 9), (14, 9), (15, 7), (11, 5)]
            lines = [((14, 2.5), (19, 2.0)), ((14, -0.5), (20, -0.5)), ((14, -3.5), (18, -3.5))]
        palm_m = mask_of([hp(u, v) for u, v in palm])
        thumb_m = mask_of([hp(u, v) for u, v in thumb])
        hand_m = palm_m | thumb_m
        # the elbow: the upper arm's end, rounded under it
        cap_m = mask_of(ellipse=(3.5, MAY_CUT - oy - 6.5, 28.5, MAY_CUT - oy + 6.5))
        cap_m &= py > MAY_CUT - oy - 1

        img = base.copy()
        # flesh ramp by side: the light falls on the forearm's upper side
        t = ((px - C[0]) * n[0] + (py - C[1]) * n[1])
        along = np.clip(((px - C[0]) * d[0] + (py - C[1]) * d[1]) / MAY_FOREARM, 0, 1)
        r = re + (rw - re) * along
        tn = t / r
        tone = np.where(tn > 0.45, 1, np.where(tn > -0.1, 0, np.where(tn > -0.55, 1, 2)))
        th_ = ((px - Wr[0]) * hn[0] + (py - Wr[1]) * hn[1])
        htone = np.where(th_ > 2, 0, np.where(th_ > -4, 1, 2))
        ramp = [MAY_LIGHT, MAY_MID, MAY_DARK]
        lower = cap_m | fore_m | hand_m
        img[cap_m & ~fore_m & ~hand_m] = MAY_DARK
        img[cap_m & ~fore_m & ~hand_m & (py < MAY_CUT - oy + 2)] = MAY_MID
        for k in range(3):
            img[fore_m & ~hand_m & (tone == k)] = ramp[k]
            img[hand_m & (htone == k)] = ramp[k]
        # finger creases, in the shadow tone
        crease = Image.new('L', (W, H), 0)
        cd = ImageDraw.Draw(crease)
        for p0, p1 in lines:
            a0, a1 = hp(*p0), hp(*p1)
            cd.line([(a0[0] - 0.5, a0[1] - 0.5), (a1[0] - 0.5, a1[1] - 0.5)], fill=1)
        img[np.array(crease, bool) & hand_m] = MAY_DARK
        # where the thumb lies over the palm
        img[edge(thumb_m & ~palm_m, thumb_m & ~palm_m | ~palm_m)] = MAY_DARK
        # one outline: the forearm and hand against everything but the elbow; the elbow against the ground
        front = fore_m | hand_m
        line = edge(front, front | (cap_m & (py > C[1]))) | edge(cap_m & ~front, lower | upper)
        img[line] = BLACK
        # a drop shadow under what now lies on the ground
        solid = img[..., 3] == 255
        cast = np.zeros_like(solid)
        cast[2:, :-2] = solid[:-2, 2:]
        zone = (py > MAY_CUT - oy - 2) & (px < 45)
        img[zone & cast & (img[..., 3] == 0)] = SHADOW
        return Frame(img, duration=duration)

    frames = [
        Frame(rect=MAYMUM, duration=4.0),
        arm_pose(6, duration=2.0),
        arm_pose(30, duration=2.0),
        arm_pose(36, open_hand=True, tilt=14, duration=5.0),
        arm_pose(30, duration=2.0),
        arm_pose(6, duration=2.0),
    ]
    return [Anim('maymum', 'combat', 5.0, True, frames)]


# ---------------------------------------------------------------- Flitch

FL_FOREARM = [(603, 566), (618, 562), (636, 563), (648, 567), (649, 584), (634, 593), (627, 604),
              (624, 619), (596, 619), (586, 603), (588, 590), (600, 580)]
FL_ELBOW = (648, 575)
FL_SAW_CENTRE = (589, 664)     # the saw's axle, in front of the gold cloth under his belt
FL_SAW_TEETH = 16
FL_CLOTH_RIM = (560, 640, 572, 684)   # the cloth's white left rim, beside the saw
FL_CLOTH_TIP = (570, 684, 604, 693)   # x0, y0, x1, y1 of the cloth's tip below the saw
FL_SAW_STEP = 360.0 / FL_SAW_TEETH / 3      # one spin frame turns a third of a tooth
STEEL_DK, STEEL, STEEL_LT, STEEL_HI = (88, 92, 116), (146, 152, 174), (190, 196, 214), (236, 240, 250)
GOLD_HI, GOLD, GOLD_DK = (250, 230, 140), (240, 200, 80), (190, 140, 40)


def saw(w, h, centre, phase, streaks=False):
    """A circular saw blade drawn pixel by pixel: a steel disc with a groove, eight vent holes, a gold hub
    and sixteen hooked teeth. `phase` counts spin frames (FL_SAW_STEP each, clockwise on screen); the
    teeth and holes are placed for that angle, nothing is resampled. The light stays put."""
    img = canvas(w, h)
    ys, xs = np.mgrid[0:h, 0:w]
    dx, dy = xs + 0.5 - centre[0], ys + 0.5 - centre[1]
    r = np.sqrt(dx * dx + dy * dy)
    ang = np.degrees(np.arctan2(dy, dx)) % 360            # clockwise on screen
    turn = phase * FL_SAW_STEP
    R, TOOTH = 21.5, 5.0
    spacing = 360.0 / FL_SAW_TEETH
    s = ((ang - turn) % spacing) / spacing                 # 0..1 across one tooth, in the spin direction
    rim = R + np.where(s < 0.72, TOOTH * s / 0.72, 0.0)    # a ramp up to a hooked point, then a drop
    blade = r <= rim
    img[blade] = STEEL + (255,)
    # light from the upper left on the disc face
    lit = (dx * -0.6 + dy * -0.8) / np.maximum(r, 1)
    img[blade & (r <= R) & (lit > 0.35)] = STEEL_LT + (255,)
    img[blade & (r <= R) & (lit < -0.55)] = STEEL_DK + (255,)
    # the teeth: bright steel, the leading face dark
    teeth = blade & (r > R - 0.5)
    img[teeth] = STEEL + (255,)
    img[teeth & (s > 0.55)] = STEEL_DK + (255,)
    # a groove ring just inside the teeth
    img[blade & (r > R - 4.2) & (r <= R - 3.0)] = STEEL_DK + (255,)
    # vent holes turning with the blade (eight, so six frames bring them round)
    for k in range(8):
        a = math.radians(turn + k * 45 + 22.5)
        hx, hy = centre[0] + 12.5 * math.cos(a), centre[1] + 12.5 * math.sin(a)
        img[blade & ((xs + 0.5 - hx) ** 2 + (ys + 0.5 - hy) ** 2 <= 1.6 ** 2)] = (40, 42, 56, 255)
    # a fixed glint on the face
    glint = blade & (r > 8) & (r < 15) & (np.abs(ang - 215) < 14) & ((r.astype(int) % 3) != 1)
    img[glint] = STEEL_HI + (255,)
    # the hub
    img[r <= 6.5] = GOLD_DK + (255,)
    img[r <= 5.2] = GOLD + (255,)
    img[(r <= 4.5) & (lit > 0.2)] = GOLD_HI + (255,)
    img[r <= 1.6] = (40, 42, 56, 255)
    img[(r > 5.8) & (r <= 6.6)] = BLACK
    # one outline round the whole blade
    out = np.pad(~blade, 1, constant_values=True)
    img[blade & (out[:-2, 1:-1] | out[2:, 1:-1] | out[1:-1, :-2] | out[1:-1, 2:])] = BLACK
    if streaks:
        # motion: pale arcs over the face, a little ahead of the teeth each frame
        for base in (40, 220):
            a0 = (base + turn * 3) % 360
            arc = blade & (r > 15) & (r < 18.5) & (((ang - a0) % 360) < 50)
            img[arc] = lerp(STEEL_HI, STEEL_LT, 0.3) + (255,)
    return img


def flitch(sheet):
    still = crop(sheet, FLITCH)
    ox, oy = FLITCH[0], FLITCH[1]
    H0, W0 = still.shape[:2]

    def rel(pts):
        return [(x - ox, y - oy) for x, y in pts]

    rgb = still[..., :3].astype(int)
    blackpx = (rgb.sum(axis=2) < 40) & (still[..., 3] == 255)
    saw_centre = (FL_SAW_CENTRE[0] - ox + 0.5, FL_SAW_CENTRE[1] - oy + 0.5)

    def with_saw(img, phase, streaks=False):
        """The saw on its mount: a steel strut from the belt to the hub, the blade in front."""
        img = img.copy()
        # the cloth's tip used to hang below where the saw now sits: trim it, the gap between his legs shows
        tip = np.zeros(img.shape[:2], bool)
        tip[FL_CLOTH_TIP[1] - oy:FL_CLOTH_TIP[3] - oy, FL_CLOTH_TIP[0] - ox:FL_CLOTH_TIP[2] - ox] = True
        cr = img[..., :3].astype(int)
        cloth = (cr[..., 0] > cr[..., 2] + 60) | (cr.min(axis=2) > 235) | (cr.sum(axis=2) < 40)
        img[tip & cloth & (img[..., 3] == 255)] = 0
        # and its white rim, left of the saw, becomes thigh
        rim = np.zeros(img.shape[:2], bool)
        rim[FL_CLOTH_RIM[1] - oy:FL_CLOTH_RIM[3] - oy, FL_CLOTH_RIM[0] - ox:FL_CLOTH_RIM[2] - ox] = True
        img = inpaint(img, rim & (cr.min(axis=2) > 235) & (img[..., 3] == 255), outline=False)
        cx, cy = int(saw_centre[0]), int(saw_centre[1])
        strut = canvas(img.shape[1], img.shape[0])
        strut[cy - 32:cy, cx - 2:cx + 3] = BLACK
        strut[cy - 31:cy, cx - 1:cx + 2] = STEEL + (255,)
        strut[cy - 31:cy, cx - 1] = STEEL_LT + (255,)
        over(img, strut)
        over(img, saw(img.shape[1], img.shape[0], saw_centre, phase, streaks))
        return img

    # ---- the swiping forearm (the arm on the party's side)
    fore_zone = poly_mask(still.shape, rel(FL_FOREARM))
    navy = (rgb[..., 2] > rgb[..., 0] + 15) & (rgb.sum(axis=2) < 300)
    limb = fore_zone & (still[..., 3] == 255) & ~navy & ~blackpx
    lp = np.pad(limb, 1)
    near = np.zeros_like(limb)
    for ddy in (-1, 0, 1):
        for ddx in (-1, 0, 1):
            near |= lp[1 + ddy:1 + ddy + H0, 1 + ddx:1 + ddx + W0]
    fore_mask = limb | (fore_zone & blackpx & near)
    forearm = still.copy()
    forearm[~fore_mask] = 0
    elbow = (FL_ELBOW[0] - ox + 0.5, FL_ELBOW[1] - oy + 0.5)
    # keep the elbow itself in place
    ys, xs = np.mgrid[0:H0, 0:W0]
    joint = (xs + 0.5 - elbow[0]) ** 2 + (ys + 0.5 - elbow[1]) ** 2 <= 7 ** 2
    armless = inpaint(still, fore_mask & ~joint)

    WIDE = 288
    LIFT = 0

    def on_canvas(img, w, dy):
        c = canvas(w, H0)
        over(c, img, 0, dy)
        return c

    # ---- combat: a gentle bob, eased, the saw idling round slowly
    bob = [Frame(on_canvas(with_saw(still, i), W0, -d)) for i, d in enumerate((0, 1, 3, 4, 3, 1))]

    # ---- attack
    def slash(img, start, end, fade):
        """A white crescent along the hand's path, swept from angle start to end around the elbow."""
        if fade <= 0:
            return img
        c = canvas(img.shape[1], img.shape[0])
        hand0 = (-46.0, 30.0)          # hand relative to the elbow in the still pose
        r0 = math.hypot(*hand0)
        steps = 60
        outer, inner = [], []
        for i in range(steps + 1):
            t = i / steps
            deg = start + (end - start) * t
            th = math.radians(deg)
            hx = hand0[0] * math.cos(th) + hand0[1] * math.sin(th)
            hy = -hand0[0] * math.sin(th) + hand0[1] * math.cos(th)
            u = math.hypot(hx, hy)
            nx, ny = hx / u, hy / u
            width = 1 + 7 * math.sin(math.pi * t) ** 0.8
            ro = r0 + 12
            outer.append((elbow[0] + nx * ro, elbow[1] + LIFT + ny * ro))
            inner.append((elbow[0] + nx * (ro - width), elbow[1] + LIFT + ny * (ro - width)))
        im = Image.new('RGBA', (c.shape[1], c.shape[0]), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.polygon(outer + inner[::-1], fill=(214, 206, 246, int(255 * fade)))
        # a white core one step inside the edge
        core_o = [(elbow[0] + (x - elbow[0]) * 0.985, elbow[1] + LIFT + (y - elbow[1] - LIFT) * 0.985)
                  for x, y in outer]
        core_i = [(elbow[0] + (x - elbow[0]) * 1.01, elbow[1] + LIFT + (y - elbow[1] - LIFT) * 1.01)
                  for x, y in inner]
        d.polygon(core_o[5:-5] + core_i[5:-5][::-1], fill=(255, 255, 255, int(255 * fade)))
        over(img, np.array(im))
        return img

    def attack_frame(arm_deg, spin, blur, arc=None, fade=1.0):
        body = with_saw(armless, spin, streaks=blur >= 0.8)
        over(body, rotate(forearm, elbow, arm_deg))
        img = on_canvas(body, WIDE, LIFT)
        if arc:
            slash(img, arc[0], arc[1], fade)
        return Frame(img)

    attack = [
        attack_frame(-20, 0, 0.5),
        attack_frame(-55, 1, 1.0),
        attack_frame(-70, 2, 1.0),
        attack_frame(40, 3, 1.0),
        attack_frame(115, 4, 1.0, arc=(55, 115)),
        attack_frame(135, 5, 1.0, arc=(85, 135), fade=0.55),
        attack_frame(80, 6, 0.8),
        attack_frame(25, 7, 0.4),
    ]
    return [Anim('flitch', 'combat', 6.0, True, bob),
            Anim('flitch', 'attack', 12.0, False, attack)]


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
    still = crop(sheet, MOON_PIG)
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


# ================================================================================================ sheet

def tres_regions(path):
    """{anim name: [region rect, ...]} and the set of all rects of a SpriteFrames file."""
    text = open(path, encoding='utf-8').read()
    subs = {m.group(1): tuple(int(float(v)) for v in m.group(2).split(','))
            for m in re.finditer(r'\[sub_resource type="AtlasTexture" id="([^"]+)"\][^\[]*?region = Rect2\(([^)]*)\)',
                                 text)}
    anims = {}
    for m in re.finditer(r'"frames": \[(.*?)\],\s*"loop": \w+,\s*"name": &"([^"]+)"', text, re.S):
        ids = re.findall(r'SubResource\("([^"]+)"\)', m.group(1))
        anims[m.group(2)] = [subs[i] for i in ids if i in subs]
    return anims, set(subs.values())


def cells_of(rect):
    x, y, w, h = rect
    return {(r, c) for r in range(y // T, (y + h - 1) // T + 1) for c in range(x // T, (x + w - 1) // T + 1)}


def tilemap_cells(text, tileset_sources):
    out = set()
    for m in re.finditer(r'tile_map_data = PackedByteArray\("([^"]*)"\)', text):
        data = base64.b64decode(m.group(1))
        for i in range(2, len(data) - 11, 12):
            _, _, src, ax, ay, _ = struct.unpack('<hhHHHH', data[i:i + 12])
            if src in tileset_sources:
                out.add((ay, ax))
    return out


def referenced_cells(own_ids):
    """Cells some other resource uses, and cells only this script's animations use."""
    used, own = set(), set()
    for name in sorted(os.listdir(FRAMES_DIR)):
        if not name.endswith('.tres'):
            continue
        anims, _ = tres_regions(os.path.join(FRAMES_DIR, name))
        for anim, rects in anims.items():
            mine = name[:-5] in own_ids and anim in OWN_ANIMS
            for r in rects:
                (own if mine else used).update(cells_of(r))
    # tile sets: which of their sources is tileset.png
    sources = {}
    for ts in ('maps/tileset_48grid.tres', 'maps/tileset_24grid.tres'):
        t = open(ts, encoding='utf-8').read()
        ext = dict(re.findall(r'\[ext_resource type="Texture2D" path="([^"]+)" id="([^"]+)"\]', t))
        sheet_id = {v: k for k, v in ext.items()}
        atlas = {m.group(1): m.group(2) for m in
                 re.finditer(r'\[sub_resource type="TileSetAtlasSource" id="([^"]+)"\]\s*texture = ExtResource\("([^"]+)"\)', t)}
        srcs = set()
        for n, sid in re.findall(r'sources/(\d+) = SubResource\("([^"]+)"\)', t):
            if sheet_id.get(atlas.get(sid)) == 'res://' + SHEET:
                srcs.add(int(n))
        sources['res://' + ts] = srcs
    for name in sorted(os.listdir('maps')):
        if not name.endswith('.tscn'):
            continue
        text = open(os.path.join('maps', name), encoding='utf-8').read()
        for m in re.finditer(r'^region = Rect2\(([^)]*)\)', text, re.M):
            used |= cells_of(tuple(int(float(v)) for v in m.group(1).split(',')))
        ts = re.findall(r'\[ext_resource type="TileSet" path="([^"]+)"', text)
        srcs = set()
        for p in ts:
            srcs |= sources.get(p, set())
        used |= tilemap_cells(text, srcs)
    ui = open('Ui/UiGraphics.cs', encoding='utf-8').read()
    for n in re.findall(r'const int \w*Tile\w* = (\d+)', ui):
        used.add((int(n) // COLS, int(n) % COLS))
    return used, own - used


def allocate(sheet, used, own, sizes):
    """Place blocks of (w, h) cells; returns the grown sheet and each block's top-left cell."""
    H = sheet.shape[0]
    rows = H // T
    for r, c in own:
        sheet[r * T:(r + 1) * T, c * T:(c + 1) * T] = 0
    # the sheet may shrink back to the last row anything still uses
    alpha = sheet[..., 3].reshape(rows, T, COLS, T).max(axis=(1, 3)) > 0
    last = max([r for r in range(rows) if alpha[r].any()] + [r for r, _ in used])
    free = {(r, c) for r in range(rows) for c in range(COLS) if not alpha[r, c] and (r, c) not in used}
    placed = {}
    total_rows = last + 1
    for key, (bw, bh) in sizes:
        spot = None
        r = 0
        while spot is None:
            for c in range(COLS - bw + 1):
                if all((rr, cc) in free or rr >= total_rows
                       for rr in range(r, r + bh) for cc in range(c, c + bw)):
                    spot = (r, c)
                    break
            r += 1
        r, c = spot
        for rr in range(r, r + bh):
            for cc in range(c, c + bw):
                free.discard((rr, cc))
                if rr >= total_rows:
                    # a new row: all its other cells are free
                    for k in range(total_rows, rr + 1):
                        for c2 in range(COLS):
                            free.add((k, c2))
                    total_rows = rr + 1
                    free.discard((rr, cc))
        placed[key] = spot
    out = np.zeros((total_rows * T, sheet.shape[1], 4), np.uint8)
    keep = min(sheet.shape[0], out.shape[0])
    out[:keep] = sheet[:keep]
    return out, placed


# ================================================================================================ .tres

HEADER = '[gd_resource type="SpriteFrames" format=3]'


def fmt_float(v):
    s = repr(float(v))
    return s


def write_tres(path, cid, new_anims):
    """Rewrite a SpriteFrames file: keep its header, ext resource and every animation except the ones
    this script writes (and the sub-resources those keep), then add the new animations."""
    if os.path.exists(path):
        text = open(path, encoding='utf-8').read()
        header = text.split('\n', 1)[0]
        ext = re.search(r'^\[ext_resource [^\n]*\]$', text, re.M).group(0)
        ext_id = re.search(r'id="([^"]+)"', ext).group(1)
        subs = {}
        for m in re.finditer(r'(\[sub_resource type="AtlasTexture" id="([^"]+)"\]\n(?:[^\n\[][^\n]*\n?)*)', text):
            subs[m.group(2)] = m.group(1).rstrip('\n')
        anims = []
        for m in re.finditer(r'\{\n"frames": \[(.*?)\],\n"loop": (\w+),\n"name": &"([^"]+)",\n"speed": ([0-9.]+)\n\}',
                             text, re.S):
            frames = [(float(d), sid) for d, sid in
                      re.findall(r'"duration": ([0-9.]+),\n"texture": SubResource\("([^"]+)"\)', m.group(1))]
            anims.append({'name': m.group(3), 'loop': m.group(2), 'speed': m.group(4), 'frames': frames})
        kept = [an for an in anims if an['name'] not in OWN_ANIMS]
        kept_ids = {sid for an in kept for _, sid in an['frames']}
        kept_subs = [(sid, body) for sid, body in subs.items() if sid in kept_ids]
    else:
        header, ext_id = HEADER, '1_tiles'
        ext = '[ext_resource type="Texture2D" path="res://%s" id="%s"]' % (SHEET, ext_id)
        kept, kept_subs = None, []

    out_subs = list(kept_subs)
    out_anims = [] if kept is None else list(kept)

    def sub(rect, tag):
        sid = 'AtlasTexture_%s' % tag
        out_subs.append((sid, '[sub_resource type="AtlasTexture" id="%s"]\natlas = ExtResource("%s")\n'
                              'region = Rect2(%d, %d, %d, %d)\nfilter_clip = true' % ((sid, ext_id) + tuple(rect))))
        return sid

    if kept is None:
        # a new creature: standard and dead are its still
        still = new_anims[0].still
        for name in ('dead', 'standard'):
            out_anims.append({'name': name, 'loop': 'true', 'speed': '5.0',
                              'frames': [(1.0, sub(still, '%s_%s' % (cid, name)))]})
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

def preview(an, sheet):
    s = PREVIEW_SCALE
    imgs = [crop(sheet, f.rect) for f in an.frames]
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
        over(rest, crop(sheet, an.still))
        seq.insert(0, (on_bg(rest), 0.8))
        seq[-1] = (seq[-1][0], seq[-1][1] + 0.2)
    pal = [im.quantize(colors=255, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE) for im, _ in seq]
    pal[0].save(base + '.gif', save_all=True, append_images=pal[1:], loop=0,
                duration=[int(round(d * 1000)) for _, d in seq], disposal=1, optimize=False)


# ================================================================================================ main

STILLS = {'tvrtle': TVRTLE, 'chickitten': CHICK, 'chickitten_purple': CHICK_PURPLE, 'dogs': DOGS,
          'maymum': MAYMUM, 'flitch': FLITCH, 'moon_pig': MOON_PIG}


def main():
    sheet = np.array(Image.open(SHEET).convert('RGBA'))
    assert sheet.shape[1] == COLS * T
    used, own = referenced_cells(set(STILLS))
    # the stills themselves are never this script's to clear
    for r in STILLS.values():
        own -= cells_of(r)
    for r, c in own:
        sheet[r * T:(r + 1) * T, c * T:(c + 1) * T] = 0

    anims = (tvrtle(sheet) + chickitten(sheet, 'chickitten', CHICK)
             + chickitten(sheet, 'chickitten_purple', CHICK_PURPLE) + dogs(sheet) + maymum(sheet)
             + flitch(sheet) + moon_pig(sheet))
    for an in anims:
        an.still = STILLS[an.cid]
        sizes = {(f.img.shape[1], f.img.shape[0]) for f in an.frames if f.img is not None}
        assert len(sizes) <= 1, (an.cid, an.name, sizes)
        if sizes and any(f.rect for f in an.frames):
            assert sizes == {(an.still[2], an.still[3])}, (an.cid, an.name)

    # every distinct drawn frame gets a block of cells; biggest first, then in drawing order
    uniq = {}
    for an in anims:
        for f in an.frames:
            if f.img is not None:
                k = f.img.tobytes() + bytes(str(f.img.shape), 'ascii')
                uniq.setdefault(k, f.img)
    keys = list(uniq)
    order = sorted(range(len(keys)), key=lambda i: (-(math.ceil(uniq[keys[i]].shape[1] / T)
                                                      * math.ceil(uniq[keys[i]].shape[0] / T)), i))
    sizes = [(i, (math.ceil(uniq[keys[i]].shape[1] / T), math.ceil(uniq[keys[i]].shape[0] / T))) for i in order]
    sheet, placed = allocate(sheet, used, own, sizes)
    rects = {}
    for i, k in enumerate(keys):
        r, c = placed[i]
        img = uniq[k]
        sheet[r * T:r * T + img.shape[0], c * T:c * T + img.shape[1]] = img
        rects[k] = (c * T, r * T, img.shape[1], img.shape[0])
    for an in anims:
        for f in an.frames:
            if f.img is not None:
                f.rect = rects[f.img.tobytes() + bytes(str(f.img.shape), 'ascii')]

    Image.fromarray(sheet, 'RGBA').save(SHEET)

    by_id = {}
    for an in anims:
        by_id.setdefault(an.cid, []).append(an)
    for cid, ans in by_id.items():
        write_tres(os.path.join(FRAMES_DIR, cid + '.tres'), cid, ans)

    os.makedirs(PREVIEW_DIR, exist_ok=True)
    for an in anims:
        preview(an, sheet)
    print('sheet %dx%d, %d frames placed' % (sheet.shape[1], sheet.shape[0], len(keys)))
    for an in anims:
        print('  %-18s %-7s %2d frames  %5.2f fps  %s' % (an.cid, an.name, len(an.frames), an.fps,
                                                          sorted({f.rect for f in an.frames})))


if __name__ == '__main__':
    main()
