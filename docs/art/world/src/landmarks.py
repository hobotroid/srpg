"""Landmark kit: tall, distinct silhouettes for the overworld and the airship's Mode 7 view, each with its own
coloured accent (banners, a lamp, a gold disc...). Every function returns a sprite.Sprite (great_dish() returns a
dict of them). Drawn pre-tone, light from the upper left, NO ground shadow: the renderer casts it from the meta.

Projection (the mountain kit's 3/4 view): a point gx px east of the anchor, gz px north of it and up px above the
ground lands at (ax + gx, ay - gz - up): fronts at full height, tops at full depth. Round things (towers, domes,
dishes) get squashed elliptical tops and bases (K = 0.5).

    python -I landmarks.py        writes the contact sheets to ../out/kit/land_*.png
"""
import sys

sys.path.insert(0, ".")
import functools
import math
import os

import numpy as np
from PIL import Image, ImageDraw

import ow
import mtn
import bridge
import sprite
from ow import h, mix
from sprite import Sprite, T

K = 0.5                 # the y/x ratio of a round thing's top or base in the 3/4 view
OUT = "../out/kit"

# ---------------------------------------------------------------- palettes (pre-tone): fill, shade, hi, line
CSTONE = dict(fill=(232, 228, 226), shade=(212, 208, 210), hi=(244, 242, 241), line=(156, 150, 162),
              course=(221, 217, 218), dark=(196, 191, 198))
STONE = dict(fill=bridge.STONE["fill"], shade=bridge.STONE["shade"], hi=bridge.STONE["light"],
             line=bridge.STONE["line"], course=mix(bridge.STONE["fill"], bridge.STONE["shade"], 0.6),
             dark=bridge.STONE["dark"])
LIME = dict(fill=(240, 236, 226), shade=(220, 214, 206), hi=(250, 248, 242), line=(160, 150, 150),
            course=(230, 225, 216), dark=(204, 196, 190))                   # limestone, near white
WHITE = dict(fill=(240, 241, 245), shade=(216, 219, 230), hi=(252, 252, 254), line=(150, 156, 180),
             course=(228, 230, 238), dark=(196, 200, 218))
SLATE = dict(fill=(170, 184, 216), shade=(148, 162, 200), hi=(198, 210, 234), line=(110, 120, 160),
             course=(158, 172, 208))
CORAL = dict(fill=(240, 160, 152), shade=(218, 130, 128), hi=(250, 198, 188), line=(176, 98, 104))
GOLD = dict(fill=(242, 212, 138), shade=(224, 184, 108), hi=(252, 238, 188), line=(176, 134, 78),
            dark=(204, 160, 92))
BRASS = dict(fill=(228, 196, 142), shade=(206, 170, 118), hi=(246, 226, 182), line=(160, 124, 86),
             dark=(186, 148, 100))
WINDOW = dict(fill=(130, 136, 168), shade=(114, 118, 150), hi=(168, 184, 214), line=(102, 106, 138))
LAMP = dict(fill=(252, 222, 150), shade=(244, 196, 126), hi=(255, 246, 210), line=(196, 144, 96))
WOOD = dict(fill=mtn.WOOD["fill"], shade=mtn.WOOD["dark"], hi=mtn.WOOD["hi"], line=mtn.WOOD["line"],
            course=mix(mtn.WOOD["fill"], mtn.WOOD["dark"], 0.55), dark=mtn.WOOD["dark"])
ROCKP = dict(fill=mtn.CRAG["fill"], shade=mtn.CRAG["shade"], hi=mtn.CRAG["hi"], line=mtn.CRAG["line"],
             dark=mtn.CRAG["gap"])
MESAP = dict(fill=ow.MESA["light"], shade=ow.MESA["shade"], hi=(246, 226, 206), line=ow.MESA["line"],
             dark=ow.MESA["strata"])
VOLCP = dict(fill=ow.VOLC["light"], shade=ow.VOLC["shade"], hi=(212, 200, 208), line=ow.VOLC["line"],
             dark=ow.VOLC["strata"])
LEAFP = dict(fill=mtn.ROUND["fill"], shade=mtn.ROUND["shade"], hi=mtn.ROUND["hi"], line=mtn.ROUND["line"])
IVY = dict(fill=(168, 204, 158), shade=(146, 186, 140), hi=(192, 222, 180), line=(114, 152, 118))
SHADOW = sprite.SHADOW


# ---------------------------------------------------------------- the canvas
def wob(seed, n, step, amp):
    """Smooth 1-D noise: n values in [-amp, amp], control points every `step`."""
    k = int(n / step) + 3
    pts = np.array([h(seed, i) for i in range(k)]) * 2 - 1
    xs = np.arange(n) / step
    i0 = np.floor(xs).astype(int)
    t = xs - i0
    t = t * t * (3 - 2 * t)
    return amp * (pts[i0] * (1 - t) + pts[i0 + 1] * t)


def edge(m):
    """The mask's 1 px inner boundary (computed in its bounding box)."""
    rows, cols = np.nonzero(m.any(1))[0], np.nonzero(m.any(0))[0]
    out = np.zeros_like(m)
    if not len(rows):
        return out
    a, b = max(rows[0] - 1, 0), min(rows[-1] + 2, m.shape[0])
    c, d = max(cols[0] - 1, 0), min(cols[-1] + 2, m.shape[1])
    sub = m[a:b, c:d]
    out[a:b, c:d] = sub & ~ow.erode(sub)
    return out


def shift(m, dx, dy):
    return ow.shift(m, dx, dy, False)


class Cv:
    """An RGBA canvas with its anchor (the ground point under the object's front-centre) at (ax, ay)."""

    def __init__(self, w, h_, ax=None, ay=None):
        self.w, self.h = int(w), int(h_)
        self.ax = self.w // 2 if ax is None else int(ax)
        self.ay = self.h - 4 if ay is None else int(ay)
        self.img = np.zeros((self.h, self.w, 4), np.uint8)
        yy, xx = np.mgrid[0:self.h, 0:self.w]
        self.X = xx.astype(np.float32) + 0.5
        self.Y = yy.astype(np.float32) + 0.5

    # -- world to screen
    def sx(self, gx):
        return self.ax + gx

    def sy(self, gz, up=0):
        return self.ay - gz - up

    # -- masks (screen px)
    def _win(self, x0, y0, x1, y1):
        a, b = max(int(math.floor(y0)) - 1, 0), min(int(math.ceil(y1)) + 2, self.h)
        c, d = max(int(math.floor(x0)) - 1, 0), min(int(math.ceil(x1)) + 2, self.w)
        return a, b, c, d

    def zeros(self):
        return np.zeros((self.h, self.w), bool)

    def rect(self, x0, y0, x1, y1):
        return (self.X >= x0) & (self.X < x1) & (self.Y >= y0) & (self.Y < y1)

    def ell(self, cx, cy, rx, ry):
        m = self.zeros()
        a, b, c, d = self._win(cx - rx, cy - ry, cx + rx, cy + ry)
        if a < b and c < d:
            X, Y = self.X[a:b, c:d], self.Y[a:b, c:d]
            m[a:b, c:d] = ((X - cx) / max(rx, 0.01)) ** 2 + ((Y - cy) / max(ry, 0.01)) ** 2 <= 1
        return m

    def poly(self, pts):
        im = Image.new("L", (self.w, self.h), 0)
        ImageDraw.Draw(im).polygon([(float(x), float(y)) for x, y in pts], fill=255)
        return np.array(im) > 0

    def seg(self, x0, y0, x1, y1, w=1.0):
        """A thick line segment: pixel centres within w/2 of it."""
        m = self.zeros()
        r = w / 2
        a, b, c, d = self._win(min(x0, x1) - r, min(y0, y1) - r, max(x0, x1) + r, max(y0, y1) + r)
        if a >= b or c >= d:
            return m
        X, Y = self.X[a:b, c:d], self.Y[a:b, c:d]
        vx, vy = x1 - x0, y1 - y0
        L2 = vx * vx + vy * vy
        t = np.clip(((X - x0) * vx + (Y - y0) * vy) / L2, 0, 1) if L2 > 0 else 0
        m[a:b, c:d] = np.hypot(X - x0 - t * vx, Y - y0 - t * vy) <= r
        return m

    def polyline(self, pts, w=1.0):
        m = self.zeros()
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            m |= self.seg(x0, y0, x1, y1, w)
        return m

    # -- paint
    def put(self, m, rgb, a=255):
        self.img[m, :3] = rgb
        self.img[m, 3] = a

    def blend(self, m, rgb, a):
        layer = np.zeros_like(self.img)
        layer[m, :3] = rgb
        layer[m, 3] = a
        self.img = ow.over(self.img, layer)

    def part(self, m, pal, shade=None, hi=None, line=True):
        """A solid part: fill, the shade where `shade`, the highlight where `hi`, then its outline."""
        self.put(m, pal["fill"])
        if shade is not None:
            self.put(m & shade, pal["shade"])
        if hi is not None:
            self.put(m & hi, pal["hi"])
        if line is True:
            self.put(edge(m), pal["line"])
        elif line is not False and line is not None:
            self.put(m & line, pal["line"])
        return m

    def solid(self):
        return self.img[..., 3] > 0

    def sprite(self, name, foot=(1, 1), height=0, shadow="shear", door=None, **extra):
        """The finished Sprite, cropped to its pixels (the anchor stays inside the image)."""
        a = self.img[..., 3] > 0
        rows, cols = np.nonzero(a.any(1))[0], np.nonzero(a.any(0))[0]
        if not len(rows):
            rows, cols = np.array([self.ay]), np.array([self.ax])
        y0, y1 = min(rows[0], self.ay), max(rows[-1] + 1, self.ay + 1)
        x0, x1 = min(cols[0], self.ax), max(cols[-1] + 1, self.ax + 1)
        img = np.ascontiguousarray(self.img[y0:y1, x0:x1])
        return Sprite(img, self.ax - x0, self.ay - y0, tuple(foot), int(height), shadow, door, name, dict(extra))


def finish(sp, **kw):
    for k, v in kw.items():
        setattr(sp, k, v)
    return sp


# ---------------------------------------------------------------- building blocks
def courses(c, m, y0, step, col, joints=True, seed=0, jstep=24):
    """Faint coursed masonry inside m: a line every `step` px from y0, a few staggered joints."""
    rows = ((c.Y - y0) % step) < 1
    c.put(m & rows & ~edge(m), col)
    if joints:
        k = np.floor((c.Y - y0) / step)
        off = (k % 2) * (jstep / 2)
        j = ((c.X + off) % jstep) < 1
        keep = np.vectorize(lambda a: h(seed, int(a)) < 0.55)(np.arange(-40, 400))
        kk = np.clip(k.astype(int) + 40, 0, len(keep) - 1)
        c.put(m & j & keep[kk] & ~rows & ~edge(m) & ~shift(rows, 0, 1), col)


def paving(c, m, pal, seed=0, sw=24, sh=12):
    """Flagstones seen from above inside m: staggered slabs, faint joints, a few slabs a shade darker."""
    k = np.floor(c.Y / sh).astype(int)
    off = (k % 2) * (sw // 2)
    j = np.floor((c.X + off) / sw).astype(int)
    v = (np.abs(j * 7919 + k * 104729 + seed * 31) % 97) / 97.0
    inner = m & ~edge(m)
    c.put(inner & (v < 0.14), pal.get("course", pal["shade"]))
    c.put(inner & ((((c.Y) % sh) < 1) | ((((c.X + off) % sw) < 1) & (v < 0.75))), pal.get("course", pal["shade"]))


def round_courses(c, m, cx, base_y, r, step, col, top_y):
    """Masonry courses curving round a cylinder."""
    dx = np.clip((c.X - cx) / r, -1, 1)
    bow = r * K * np.sqrt(1 - dx * dx)
    yy = c.Y - bow
    lines = (((base_y - yy) % step) < 1) & (c.Y > top_y + 3)
    c.put(m & lines & ~edge(m), col)


def cyl_shade(c, cx, r, f=0.36):
    return c.X > cx + r * f


def cyl_hi(c, cx, r):
    return (c.X > cx - r * 0.7) & (c.X < cx - r * 0.44)


def cylinder(c, cx, base_y, r, hgt, pal, top=True, top_col=None, courses_step=0, seed=0):
    """An upright cylinder: its base ellipse centred on (cx, base_y)."""
    ty = base_y - hgt
    body = c.rect(cx - r, ty, cx + r, base_y) | (c.ell(cx, base_y, r, r * K) & (c.Y >= base_y))
    m = body | (c.ell(cx, ty, r, r * K) if top else body)
    c.part(m, pal, cyl_shade(c, cx, r), cyl_hi(c, cx, r))
    if courses_step:
        round_courses(c, m, cx, base_y, r, courses_step, pal.get("course", pal["shade"]), ty)
    if top:
        tm = c.ell(cx, ty, r, r * K)
        c.put(tm, top_col or pal["hi"])
        c.put(edge(tm), pal["line"])
    return m


def cone(c, cx, base_y, r, hgt, pal, rings=2, ry=None):
    """A conical roof standing on the ellipse (cx, base_y, r, r K)."""
    ry = r * K if ry is None else ry
    apex = base_y - hgt
    m = c.poly([(cx - r, base_y), (cx + r, base_y), (cx, apex)]) | (c.ell(cx, base_y, r, ry) & (c.Y >= base_y))
    t = np.clip((c.Y - apex) / hgt, 0, 1)
    shade = (c.X - cx) > t * r * 0.22
    hi = ((c.X - cx) < -t * r * 0.40) & ((c.X - cx) > -t * r * 0.70)
    c.part(m, pal, shade, hi)
    for i in range(rings):
        f = (i + 1) / (rings + 1)
        y = apex + hgt * f
        arc = c.ell(cx, y, r * f, ry * f) & ~c.ell(cx, y, r * f - 1, ry * f - 1) & (c.Y > y)
        c.put(arc & m & ~edge(m), pal.get("course", pal["line"]))
    return m


def window(c, x, y, w, hh, arch=True, lit=False):
    """A window or slit, its bottom-left at (x, y)."""
    m = c.rect(x, y - hh + (w / 2 if arch else 0), x + w, y)
    if arch:
        m |= c.ell(x + w / 2, y - hh + w / 2, w / 2, w / 2)
    pal = LAMP if lit else WINDOW
    c.put(m, pal["fill"])
    c.put(m & (c.X < x + w / 2 - 0.2) & (c.Y < y - hh + w), pal["hi"] if lit else pal["shade"])
    c.put(edge(m), pal["line"])
    return m


def pennant(c, x, top, pole, length, pal=CORAL, seed=0, width=7, dirn=1):
    """A pole `pole` px tall standing at (x, top) with a waving pennant flying from its head."""
    c.put(c.rect(x, top - pole, x + 1, top + 1), (120, 112, 128))
    c.put(c.ell(x + 0.5, top - pole - 1, 1.6, 1.6), GOLD["fill"])
    y0 = top - pole + 1
    ph = h(seed, 1) * 6.28
    up, lo = [], []
    for s in range(0, length + 1):
        f = s / length
        wv = 1.6 * math.sin(ph + f * 5.0) * f
        wd = width * (1 - f) + 0.6
        up.append((x + 1 + dirn * s, y0 + wv))
        lo.append((x + 1 + dirn * s, y0 + wv + wd))
    m = c.poly(up + lo[::-1])
    waves = np.zeros_like(m)
    for s in range(0, length, 2):
        f = s / length
        if math.sin(ph + f * 5.0 + 1.2) > 0.3:
            waves |= c.rect(x + 1 + dirn * s - (1 if dirn < 0 else 0), y0 - 3, x + 2 + dirn * s, y0 + width + 4)
    c.part(m, pal, waves, None)
    return m


def banner(c, x, y, w, hh, pal=CORAL, trim=GOLD, emblem=True):
    """A hanging banner from a rod at (x, y): a swallowtail bottom, a gold rod and star."""
    m = c.poly([(x, y), (x + w, y), (x + w, y + hh), (x + w / 2, y + hh - w * 0.45), (x, y + hh)])
    c.part(m, pal, c.X > x + w * 0.68, c.X < x + w * 0.28)
    rod = c.rect(x - 2, y - 2, x + w + 2, y + 1)
    c.part(rod, trim)
    c.put(m & (c.Y >= y + 3) & (c.Y < y + 4) & ~edge(m), trim["fill"])
    if emblem:
        cx, cy = x + w / 2, y + hh * 0.42
        star = c.poly(star_pts(cx, cy, w * 0.30, w * 0.13, 5, -math.pi / 2))
        c.put(star, trim["hi"])
        c.put(edge(star) & ~c.ell(cx, cy, 1.2, 1.2), trim["fill"])
    return m


def star_pts(cx, cy, r1, r2, n, a0=0.0):
    pts = []
    for i in range(2 * n):
        r = r1 if i % 2 == 0 else r2
        a = a0 + i * math.pi / n
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def merlons(c, x0, x1, y, mw, mh, gap, pal, top=3):
    """Crenellations standing on the row y, from x0 to x1."""
    n = max(int((x1 - x0 + gap) // (mw + gap)), 1)
    span = n * mw + (n - 1) * gap
    s = x0 + (x1 - x0 - span) / 2
    out = c.zeros()
    for i in range(n):
        a = s + i * (mw + gap)
        f = c.rect(a, y - mh, a + mw, y)
        t = c.rect(a, y - mh - top, a + mw, y - mh)
        c.part(f | t, pal, c.X > a + mw - 2.5, t)
        c.put(c.rect(a, y - mh, a + mw, y - mh + 1) & ~edge(f | t), pal["shade"])
        out |= f | t
    return out


def wall_ew(c, gx0, gx1, gz, up, thick, pal, mer=(8, 10, 6), seed=0, base_up=0):
    """An east-west curtain wall: its south face from base_up to up, its walk on top, crenellations."""
    x0, x1 = c.sx(gx0), c.sx(gx1)
    yb, yt = c.sy(gz, base_up), c.sy(gz, up)
    face = c.rect(x0, yt, x1, yb)
    walk = c.rect(x0, yt - thick, x1, yt)
    c.part(face, pal, c.X > x1 - 3)
    courses(c, face, yb, 12, pal["course"], seed=seed)
    c.part(walk, pal, None, walk)
    c.put(c.rect(x0, yt - 1, x1, yt) & ~edge(walk), pal["shade"])
    c.put(c.rect(x0 + 1, yt, x1 - 1, yt + 2), pal["dark"])               # the walk's lip shades the face
    if mer:
        merlons(c, x0, x1, yt, mer[0], mer[1], mer[2], pal)
    return face | walk


def wall_ns(c, gx, gz0, gz1, up, thick, pal, outer=-1):
    """A north-south wall: seen from above, a strip of wall walk with merlons on its outer edge."""
    x0, x1 = c.sx(gx - thick / 2), c.sx(gx + thick / 2)
    y0, y1 = c.sy(gz1, up), c.sy(gz0, up)
    walk = c.rect(x0, y0, x1, y1)
    c.part(walk, pal, None, walk)
    mx = x0 if outer < 0 else x1 - 6
    y = y0 + 4
    while y < y1 - 10:
        f = c.rect(mx, y + 6, mx + 6, y + 13)
        t = c.rect(mx, y, mx + 6, y + 6)
        c.part(f | t, pal, f, t)
        y += 16
    return walk


def round_tower(c, gx, gz, r, up, pal, roof=SLATE, roof_h=0, flag=None, seed=0, slits=2, band=True,
                lit=False, base_up=0):
    """A round tower: masonry, slits, a corbelled band, a conical roof (roof_h > 0) or crenellations, a pennant."""
    cx, by = c.sx(gx), c.sy(gz, base_up)
    hgt = up - base_up
    ty = by - hgt
    body = cylinder(c, cx, by, r, hgt, pal, top=False, courses_step=12, seed=seed)
    for i in range(slits):
        wy = by - hgt * (0.30 + 0.34 * i) + (h(seed, i) - 0.5) * 8
        wx = cx - r * 0.45 + (h(seed, i, 2) - 0.5) * r * 0.5
        window(c, wx, wy, 5 if not lit else 7, 13 if not lit else 15, lit=lit and i == slits - 1)
    if band:
        b = c.rect(cx - r - 3, ty - 4, cx + r + 3, ty + 5) | (c.ell(cx, ty + 5, r + 3, (r + 3) * K) & (c.Y >= ty + 5))
        c.part(b, pal, cyl_shade(c, cx, r + 3), cyl_hi(c, cx, r + 3))
        for x in np.arange(cx - r, cx + r, 6):
            dx = (x + 1.5 - cx) / (r + 3)
            yy = ty + 5 + (r + 3) * K * math.sqrt(max(0, 1 - dx * dx))
            c.put(c.rect(x, yy - 1, x + 3, yy + 3) & ~b, pal["shade"])
            c.put(c.rect(x, yy + 2, x + 3, yy + 3) & ~b, pal["line"])
    if roof_h:
        rr = r + 6
        m = cone(c, cx, ty - 3, rr, roof_h, roof, rings=2)
        apex = ty - 3 - roof_h
        if flag:
            pennant(c, cx, apex + 2, flag[0], flag[1], flag[2] if len(flag) > 2 else CORAL, seed=seed)
        return body | m
    # crenellated top
    top = c.ell(cx, ty - 4, r + 3, (r + 3) * K)
    c.part(top, pal, None, None)
    c.put(c.ell(cx, ty - 4, r - 1, (r - 1) * K), pal["dark"])
    for k in range(-3, 4):
        x = cx + k * (r + 3) / 3.6
        dx = (x - cx) / (r + 3)
        yy = ty - 4 + (r + 3) * K * math.sqrt(max(0, 1 - dx * dx))
        merl = c.rect(x - 3, yy - 9, x + 3, yy + 1)
        c.part(merl, pal, c.X > x + 1, c.Y < yy - 7)
    return body


# ---------------------------------------------------------------- 1. the castle
def castle():
    """The capital's castle: a crenellated curtain wall with a gatehouse, four round towers with slate cones and
    coral pennants, a keep with a hipped roof and a tall central tower. Footprint 9 x 6, ~500 px tall."""
    c = Cv(500, 560, 250, 540)
    P, R = CSTONE, SLATE
    # the courtyard: a lawn and a paved way to the keep
    yard = c.rect(c.sx(-206), c.sy(258), c.sx(206), c.sy(14))
    c.put(yard, (214, 226, 196))
    c.put(yard & ((c.X + c.Y * 0.0) % 11 < 1) & ((c.Y % 7) < 1), (196, 212, 180))
    way = c.rect(c.sx(-24), c.sy(150), c.sx(24), c.sy(14))
    c.put(way, (226, 220, 210))
    c.put(way & ((c.Y % 12) < 1), (210, 204, 196))
    # back towers and the back wall
    for s in (-1, 1):
        round_tower(c, s * 184, 252, 30, 120, P, R, 66, flag=(18, 22), seed=10 + s)
    wall_ew(c, -160, 160, 254, 96, 14, P, seed=3)
    # side walls (seen from above)
    wall_ns(c, -205, 40, 236, 92, 20, P, outer=-1)
    wall_ns(c, 205, 40, 236, 92, 20, P, outer=1)
    # little trees in the side yards
    for s in (-1, 1):
        tx, ty = c.sx(s * 150), c.sy(178)
        crown = c.ell(tx, ty - 16, 13, 12) | c.ell(tx - 7, ty - 22, 8, 7) | c.ell(tx + 6, ty - 24, 8, 7)
        trunk = c.rect(tx - 2, ty - 8, tx + 2, ty + 2)
        c.part(trunk, WOOD, c.X > tx)
        c.part(crown, LEAFP, (c.X - tx) * 0.7 + (c.Y - ty + 16) * 0.7 > 5, c.ell(tx - 6, ty - 24, 4, 3))
    # the keep: a block with a hipped slate roof
    kx0, kx1, kz, kup = -104, 104, 140, 132
    front = c.rect(c.sx(kx0), c.sy(kz, kup), c.sx(kx1), c.sy(kz))
    c.part(front, P, c.X > c.sx(kx1) - 26)
    courses(c, front, c.sy(kz), 12, P["course"], seed=5)
    # buttresses
    for gx in (-104, -40, 40, 104):
        b = c.rect(c.sx(gx) - 5, c.sy(kz, kup - 10), c.sx(gx) + 5, c.sy(kz))
        c.part(b, P, c.X > c.sx(gx) + 1, c.X < c.sx(gx) - 3)
    eave = c.sy(kz, kup)
    ridge_y = c.sy(kz + 44, kup + 52)
    roof = c.poly([(c.sx(kx0 - 8), eave + 2), (c.sx(kx1 + 8), eave + 2), (c.sx(kx1 - 50), ridge_y),
                   (c.sx(kx0 + 50), ridge_y)])
    hip_l = c.poly([(c.sx(kx0 - 8), eave + 2), (c.sx(kx0 + 50), ridge_y), (c.sx(kx0 + 10), ridge_y + 30)])
    hip_r = c.poly([(c.sx(kx1 + 8), eave + 2), (c.sx(kx1 - 50), ridge_y), (c.sx(kx1 - 10), ridge_y + 30)])
    c.part(roof, R, hip_r, hip_l)
    for i in range(1, 5):
        y = eave + 2 - (eave + 2 - ridge_y) * i / 5
        c.put(roof & (np.abs(c.Y - y) < 0.5) & ~edge(roof), R["course"])
    c.put(c.seg(c.sx(kx0 - 8), eave + 2, c.sx(kx0 + 50), ridge_y, 1.2) & roof, R["line"])
    c.put(c.seg(c.sx(kx1 + 8), eave + 2, c.sx(kx1 - 50), ridge_y, 1.2) & roof, R["line"])
    eave_m = c.rect(c.sx(kx0 - 10), eave, c.sx(kx1 + 10), eave + 5)
    c.part(eave_m, P, c.X > c.sx(kx1) - 20, eave_m & (c.Y < eave + 2))
    # dormers on the roof
    for gx in (-58, 58):
        dx, dy = c.sx(gx), eave - 22
        d = c.rect(dx - 8, dy - 12, dx + 8, dy + 6)
        c.part(d, P, c.X > dx + 4)
        window(c, dx - 3, dy + 4, 6, 12, lit=True)
        dr = c.poly([(dx - 11, dy - 11), (dx + 11, dy - 11), (dx, dy - 24)])
        c.part(dr, R, c.X > dx + 1)
    # the keep's windows: a rose window between lit windows
    wy = c.sy(kz, 64)
    for gx in (-78, -58, 52, 72):
        window(c, c.sx(gx), wy + 14, 8, 26, lit=(gx in (-58, 52)))
    for gx in (-78, -58, 52, 72):
        window(c, c.sx(gx), c.sy(kz, 112) + 16, 8, 18, lit=False)
    rose = c.ell(c.sx(0), c.sy(kz, 86), 17, 17)
    c.part(rose, P, None, None)
    rg = c.ell(c.sx(0), c.sy(kz, 86), 13, 13)
    c.put(rg, WINDOW["fill"])
    c.put(rg & (c.Y < c.sy(kz, 86)) & (c.X < c.sx(0)), WINDOW["shade"])
    st = c.poly(star_pts(c.sx(0), c.sy(kz, 86), 11, 4.5, 8, -math.pi / 2))
    c.put(st, GOLD["fill"])
    c.put(edge(st), GOLD["line"])
    c.put(c.ell(c.sx(0), c.sy(kz, 86), 2.5, 2.5), GOLD["hi"])
    c.put(edge(rg), WINDOW["line"])
    # the keep's tall tower, out of the roof's ridge
    round_tower(c, 0, 186, 26, 236, P, R, 84, flag=(26, 34), seed=20, slits=2, lit=True, base_up=150)
    # the front wall and gatehouse
    wall_ew(c, -156, -54, 0, 100, 16, P, seed=7)
    wall_ew(c, 54, 156, 0, 100, 16, P, seed=8)
    for gx in (-118, -90, 86, 114):
        window(c, c.sx(gx), c.sy(0, 38), 4, 16, arch=False)
    gh = wall_ew(c, -54, 54, 8, 136, 22, P, mer=(9, 12, 7), seed=9)
    # turrets on the gatehouse corners
    for s in (-1, 1):
        round_tower(c, s * 50, 12, 13, 172, P, R, 40, flag=None, seed=30 + s, slits=1, band=True, base_up=100)
    # the gate: an arch of voussoirs, wooden doors, a banner either side
    gx0, gx1, gtop = c.sx(-26), c.sx(26), c.sy(8, 76)
    arch_out = c.rect(gx0 - 6, gtop + 26, gx1 + 6, c.sy(8)) | c.ell(c.sx(0), gtop + 26, 32, 32)
    arch_out &= c.Y < c.sy(8)
    c.part(arch_out, P, None, arch_out & (c.Y < gtop + 26))
    ang = np.arctan2(c.Y - (gtop + 26), c.X - c.sx(0))
    vous = arch_out & (np.mod(ang, math.pi / 7) < 0.06) & (c.Y < gtop + 26)
    c.put(vous, P["line"])
    gate = (c.rect(gx0, gtop + 26, gx1, c.sy(8)) | c.ell(c.sx(0), gtop + 26, 26, 26)) & (c.Y < c.sy(8))
    c.part(gate, WOOD, c.X > c.sx(0) + 8, c.X < gx0 + 4)
    c.put(gate & (np.abs(c.X - c.sx(0)) < 0.6), WOOD["line"])
    for y in (c.sy(8, 18), c.sy(8, 44)):
        c.put(gate & (np.abs(c.Y - y) < 1.5), (150, 140, 150))
    for s in (-1, 1):
        c.put(c.ell(c.sx(s * 6), c.sy(8, 30), 2, 2), GOLD["fill"])
    key = c.poly([(c.sx(-5), gtop - 6), (c.sx(5), gtop - 6), (c.sx(3), gtop + 4), (c.sx(-3), gtop + 4)])
    c.part(key, P, None, key)
    for s in (-1, 1):
        banner(c, c.sx(s * 40) - 7, c.sy(8, 120), 14, 46)
    # front towers
    for s in (-1, 1):
        round_tower(c, s * 180, 20, 36, 170, P, R, 92, flag=(22, 28), seed=40 + s, slits=3)
    return c.sprite("castle", foot=(9, 6), height=130, shadow="box", door=4)


# ---------------------------------------------------------------- 2. the lighthouse
def lighthouse():
    """A Pharos: a square tier, an octagonal tier, a round lantern with a warm lamp and a gilded figure, on a
    stepped square base. Footprint 2 x 2, ~360 px tall."""
    c = Cv(200, 400, 100, 392)
    P = LIME
    # the stepped base (2 x 2 tiles)
    for i, (hw, up0, up1, gz) in enumerate(((48, 0, 10, 0), (42, 10, 18, 6))):
        f = c.rect(c.sx(-hw), c.sy(gz, up1), c.sx(hw), c.sy(gz, up0))
        t = c.rect(c.sx(-hw), c.sy(gz + 88 - 2 * gz, up1), c.sx(hw), c.sy(gz, up1))
        c.part(t, P, None, t)
        c.part(f, P, c.X > c.sx(hw) - 10)
    # the square tier, tapering
    z0, up0, hgt = 16, 18, 150
    yb, yt = c.sy(z0, up0), c.sy(z0, up0 + hgt)
    w0, w1 = 34, 28
    sq = c.poly([(c.sx(-w0), yb), (c.sx(w0), yb), (c.sx(w1), yt), (c.sx(-w1), yt)])
    c.part(sq, P, c.X > c.sx(0) + 14 + (c.Y - yt) * (w0 - w1) / hgt)
    courses(c, sq, yb, 14, P["course"], seed=50, jstep=20)
    for i in range(3):
        y = yb - 30 - i * 42
        window(c, c.sx(-4), y, 8, 16, lit=False)
        for s in (-1, 1):
            window(c, c.sx(s * 18) - 2, y + 4, 4, 9, arch=False)
    door = c.rect(c.sx(-7), yb - 22, c.sx(7), yb) | c.ell(c.sx(0), yb - 22, 7, 7)
    c.part(door, WOOD, c.X > c.sx(2))
    # gallery 1
    gal = c.rect(c.sx(-34), yt - 8, c.sx(34), yt + 2)
    c.part(gal, P, c.X > c.sx(24), gal & (c.Y < yt - 5))
    for x in range(-30, 31, 6):
        c.put(c.rect(c.sx(x), yt - 6, c.sx(x) + 1, yt), P["line"])
    # the octagonal tier
    ob, ot = yt - 8, yt - 8 - 96
    o0, o1 = 24, 21
    octm = c.poly([(c.sx(-o0), ob), (c.sx(o0), ob), (c.sx(o1), ot), (c.sx(-o1), ot)])
    t = (c.Y - ot) / (ob - ot)
    half = o1 + (o0 - o1) * t
    left = c.X < c.sx(0) - half * 0.42
    right = c.X > c.sx(0) + half * 0.42
    c.part(octm, P, right, left)
    c.put(octm & (np.abs(c.X - (c.sx(0) - half * 0.42)) < 0.5), P["course"])
    c.put(octm & (np.abs(c.X - (c.sx(0) + half * 0.42)) < 0.5), P["line"])
    for i in range(2):
        window(c, c.sx(-3), ob - 24 - i * 40, 6, 14)
    # gallery 2
    g2 = c.rect(c.sx(-27), ot - 6, c.sx(27), ot + 2)
    c.part(g2, P, c.X > c.sx(18), g2 & (c.Y < ot - 3))
    for x in range(-24, 25, 6):
        c.put(c.rect(c.sx(x), ot - 4, c.sx(x) + 1, ot), P["line"])
    # the lantern: a round tier with arched openings, the lamp inside
    lb, lt_ = ot - 6, ot - 6 - 42
    cyl = cylinder(c, c.sx(0), lb, 16, 42, P, top=False)
    for k, x in enumerate((-12, -3, 6)):
        op = c.rect(c.sx(x), lt_ + 12, c.sx(x) + 6, lb - 6) | c.ell(c.sx(x) + 3, lt_ + 12, 3, 3)
        c.put(op, LAMP["fill"])
        c.put(op & (c.Y < lt_ + 18), LAMP["hi"])
        c.put(op & (c.X >= c.sx(x) + 4), LAMP["shade"])
    # rays of light
    lyc = (lt_ + lb) / 2 + 2
    for s in (-1, 1):
        for k, (ang, ln) in enumerate(((-0.28, 20), (0.0, 30), (0.28, 20))):
            x0 = c.sx(s * 19)
            x1 = x0 + s * ln * math.cos(ang)
            y1 = lyc + ln * math.sin(ang)
            c.blend(c.seg(x0, lyc, x1, y1, 2.2) & ~c.solid(), LAMP["hi"], 220)
    # the cupola and the gilded figure
    dome = c.ell(c.sx(0), lt_, 19, 15) & (c.Y <= lt_ + 1)
    c.part(dome, P, (c.X - c.sx(0)) * 0.8 - (c.Y - lt_) * 0.6 > 6, c.ell(c.sx(-7), lt_ - 8, 5, 3))
    rim = c.rect(c.sx(-21), lt_ - 1, c.sx(21), lt_ + 3)
    c.part(rim, P, c.X > c.sx(12))
    fy = lt_ - 15
    fig = (c.ell(c.sx(0), fy - 18, 3, 3) | c.poly([(c.sx(-4), fy), (c.sx(4), fy), (c.sx(2), fy - 15),
                                                     (c.sx(-2), fy - 15)])
           | c.seg(c.sx(1), fy - 12, c.sx(7), fy - 22, 2))
    c.part(fig, GOLD, c.X > c.sx(1))
    c.put(c.rect(c.sx(-5), fy, c.sx(5), fy + 2), P["line"])
    return c.sprite("lighthouse", foot=(2, 2), height=340, shadow="shear")


# ---------------------------------------------------------------- a tiny 3D renderer for curved machines
# The same 3/4 view: x east, y north, z up (px); a point lands at (ax + x, ay - z - K y). Surfaces are splatted as
# dense points into a z-buffer and lit in three flat tones.
TOCAM = np.array([0.0, -1.0, K]) / math.hypot(1.0, K)
LIGHT3 = np.array([-0.55, -0.5, 0.67])
LIGHT3 = LIGHT3 / np.linalg.norm(LIGHT3)


def tones(lam, pal, hi_at=0.78, lo_at=0.40):
    out = np.empty(lam.shape + (3,), np.uint8)
    out[:] = pal["fill"]
    out[lam > hi_at] = pal["hi"]
    out[lam < lo_at] = pal["shade"]
    return out


class ZBuf:
    def __init__(self, c):
        self.c = c
        self.near = np.full(c.h * c.w, -1e9, np.float32)
        self.col = np.zeros((c.h * c.w, 3), np.uint8)
        self.lab = np.zeros(c.h * c.w, np.int16)

    def splat(self, P, rgb, lab):
        c = self.c
        sx = c.ax + P[:, 0]
        sy = c.ay - P[:, 2] - K * P[:, 1]
        near = (-P[:, 1] + K * P[:, 2]).astype(np.float32)
        ix, iy = np.floor(sx).astype(int), np.floor(sy).astype(int)
        ok = (ix >= 0) & (ix < c.w) & (iy >= 0) & (iy < c.h)
        ix, iy, near, rgb = ix[ok], iy[ok], near[ok], rgb[ok]
        lab = lab[ok] if np.ndim(lab) else np.full(len(ix), lab, np.int16)
        pid = iy * c.w + ix
        order = np.lexsort((-near, pid))
        ps = pid[order]
        first = np.ones(len(ps), bool)
        first[1:] = ps[1:] != ps[:-1]
        sel = order[first]
        win = near[sel] > self.near[pid[sel]]
        idx = pid[sel][win]
        self.near[idx] = near[sel][win]
        self.col[idx] = rgb[sel][win]
        self.lab[idx] = lab[sel][win]

    def commit(self, lines):
        """Paint onto the canvas; lines: label -> outline colour (each label's region is outlined)."""
        c = self.c
        L = self.lab.reshape(c.h, c.w)
        m = L > 0
        c.put(m, (0, 0, 0))
        c.img[..., :3][m] = self.col.reshape(c.h, c.w, 3)[m]
        for lab, col in lines.items():
            r = L == lab
            if r.any():
                c.put(edge(r), col)
        return L


def frame(axis):
    a = np.asarray(axis, float)
    a = a / np.linalg.norm(a)
    up = np.array([0.0, 0.0, 1.0])
    e1 = np.cross(up, a)
    if np.linalg.norm(e1) < 1e-6:
        e1 = np.array([1.0, 0.0, 0.0])
    e1 /= np.linalg.norm(e1)
    e2 = np.cross(a, e1)
    return a, e1, e2


def dish3d(zb, C, az, el, R, F, pal_in, pal_back, lab_in=1, lab_back=2, rings=(0.5, 0.82), ribs=8, step=0.4):
    """A paraboloid dish, vertex C, pointing at azimuth az (0 = north, 90 = east) and elevation el (degrees)."""
    A, E = math.radians(az), math.radians(el)
    a, e1, e2 = frame((math.cos(E) * math.sin(A), math.cos(E) * math.cos(A), math.sin(E)))
    g = np.arange(-R, R + step, step)
    U, W = np.meshgrid(g, g)
    rr = np.hypot(U, W)
    ok = rr <= R
    U, W, rr = U[ok], W[ok], rr[ok]
    q = (U * U + W * W) / (4 * F)
    P = C + U[:, None] * e1 + W[:, None] * e2 + q[:, None] * a
    N = a[None, :] - (U / (2 * F))[:, None] * e1 - (W / (2 * F))[:, None] * e2
    N /= np.linalg.norm(N, axis=1, keepdims=True)
    front = N @ TOCAM > 0
    Nv = np.where(front[:, None], N, -N)
    lam = Nv @ LIGHT3
    col = np.where(front[:, None], tones(lam, pal_in, 0.80, 0.42), tones(lam, pal_back, 0.70, 0.35))
    phi = np.arctan2(W, U)
    ring = np.zeros(len(rr), bool)
    for f in rings:
        ring |= np.abs(rr - f * R) < 0.45
    col[ring & front] = pal_in.get("course", pal_in["shade"])
    if ribs:
        rib = (np.abs(((phi / (2 * math.pi / ribs)) + 0.5) % 1 - 0.5) * (2 * math.pi / ribs) * rr < 0.5) & (rr > 6)
        col[rib & ~front] = pal_back["line"]
        col[(rr < 9) & ~front] = pal_back["shade"]
    zb.splat(P, col, np.where(front, lab_in, lab_back).astype(np.int16))
    return a, e1, e2


def rod3d(zb, p0, p1, rgb, lab, w=1.0):
    """A thin rod between two 3D points."""
    p0, p1 = np.asarray(p0, float), np.asarray(p1, float)
    n = int(np.linalg.norm(p1 - p0) / 0.25) + 2
    t = np.linspace(0, 1, n)[:, None]
    base = p0 + (p1 - p0) * t
    offs = [(0, 0, 0), (w * 0.6, 0, 0), (0, 0, w * 0.6), (w * 0.6, 0, w * 0.6)]
    P = np.concatenate([base + np.array(o) for o in offs])
    zb.splat(P, np.tile(np.array(rgb, np.uint8), (len(P), 1)), lab)


def disc3d(zb, C, normal, r, pal, lab, step=0.35):
    a, e1, e2 = frame(normal)
    g = np.arange(-r, r + step, step)
    U, W = np.meshgrid(g, g)
    ok = np.hypot(U, W) <= r
    P = np.asarray(C, float) + U[ok][:, None] * e1 + W[ok][:, None] * e2
    nv = a if a @ TOCAM > 0 else -a
    lam = float(nv @ LIGHT3)
    col = tones(np.full(len(P), lam), pal)
    zb.splat(P, col, lab)


def cone3d(zb, base, axis, r, length, pal, lab, step=0.35):
    a, e1, e2 = frame(axis)
    n_t = int(length / step) + 2
    t = np.linspace(0, 1, n_t)
    th = np.linspace(0, 2 * math.pi, int(2 * math.pi * r / step) + 8, endpoint=False)
    T_, TH = np.meshgrid(t, th)
    T_, TH = T_.ravel(), TH.ravel()
    rad = r * (1 - T_)
    P = np.asarray(base, float) + (T_ * length)[:, None] * a + (rad * np.cos(TH))[:, None] * e1 + \
        (rad * np.sin(TH))[:, None] * e2
    N = np.cos(TH)[:, None] * e1 + np.sin(TH)[:, None] * e2 + (r / length) * a
    N /= np.linalg.norm(N, axis=1, keepdims=True)
    lam = N @ LIGHT3
    zb.splat(P, tones(lam, pal, 0.72, 0.30), lab)


# ---------------------------------------------------------------- 3. windmills
TEAL = dict(fill=(150, 202, 196), shade=(126, 182, 178), hi=(184, 222, 214), line=(90, 140, 140),
            course=(138, 192, 186))
CANVAS = dict(fill=(244, 236, 220), shade=(226, 216, 198), hi=(252, 248, 238), line=(170, 150, 128))
BRICK = dict(fill=(226, 196, 182), shade=(206, 174, 162), hi=(240, 216, 204), line=(166, 130, 122),
             course=(214, 182, 170), dark=(196, 164, 152))


def sails(c, hx, hy, L, a0, seed=0, furl=()):
    """Four sails on a hub at (hx, hy), facing the viewer; furl: arms with bare lattice."""
    for k in range(4):
        a = a0 + k * math.pi / 2
        d = np.array([math.cos(a), math.sin(a)])
        n = np.array([-math.sin(a), math.cos(a)])
        p = lambda s, w: (hx + d[0] * s + n[0] * w, hy + d[1] * s + n[1] * w)
        W0, s0 = 15, 14
        frame_m = c.poly([p(s0, 0), p(L, 0), p(L, W0), p(s0, W0)])
        if k in furl:
            bars = c.zeros()
            for s in np.arange(s0, L + 1, 8):
                bars |= c.seg(*p(s, 0), *p(s, W0), 1.2)
            bars |= c.seg(*p(s0, W0), *p(L, W0), 1.4) | c.seg(*p(s0, W0 / 2), *p(L, W0 / 2), 1.0)
            c.put(bars, WOOD["shade"])
            cloth = c.seg(*p(s0, 2), *p(L - 2, 2), 3.2)
            c.part(cloth, CANVAS, None, None)
        else:
            cloth = c.poly([p(s0 + 1, 1.5), p(L - 1, 1.5), p(L - 1, W0 - 0.5), p(s0 + 1, W0 - 0.5)])
            c.part(frame_m, CANVAS, None, None)
            sh = c.zeros()
            for s in np.arange(s0 + 8, L, 8):
                sh |= c.seg(*p(s, 0.5), *p(s, W0), 1.0)
            c.put(sh & frame_m, CANVAS["line"])
            c.put(c.seg(*p(s0, W0 * 0.55), *p(L, W0 * 0.55), 1.0) & frame_m, CANVAS["shade"])
        stock = c.seg(*p(4, 0), *p(L + 3, 0), 3.0)
        c.part(stock, WOOD, None, None)
    hub = c.ell(hx, hy, 6, 6)
    c.part(hub, WOOD, (c.X - hx) + (c.Y - hy) > 2, c.ell(hx - 2, hy - 2, 2, 2))
    c.put(c.ell(hx, hy, 1.5, 1.5), WOOD["line"])


def frustum(c, cx, by, r0, r1, hgt, pal, courses_step=0, octo=False):
    ty = by - hgt
    m = c.poly([(cx - r0, by), (cx + r0, by), (cx + r1, ty), (cx - r1, ty)]) | \
        (c.ell(cx, by, r0, r0 * K) & (c.Y >= by))
    t = np.clip((by - c.Y) / hgt, 0, 1)
    rr = r0 + (r1 - r0) * t
    if octo:
        left = c.X < cx - rr * 0.42
        right = c.X > cx + rr * 0.42
        c.part(m, pal, right, left)
        c.put(m & (np.abs(c.X - (cx - rr * 0.42)) < 0.5), pal["course"])
        c.put(m & (np.abs(c.X - (cx + rr * 0.42)) < 0.5), pal["line"])
    else:
        c.part(m, pal, c.X > cx + rr * 0.36, (c.X > cx - rr * 0.7) & (c.X < cx - rr * 0.44))
    if courses_step:
        dx = np.clip((c.X - cx) / np.maximum(rr, 1), -1, 1)
        yy = c.Y - rr * K * np.sqrt(1 - dx * dx) * (0.0 if octo else 1.0)
        lines = (((by - yy) % courses_step) < 1) & (c.Y > ty + 2)
        c.put(m & lines & ~edge(m), pal["course"])
    return m


def windmill(v=0):
    """A tower mill: v even, a stone tower with a teal cap; v odd, a timber smock mill on a brick base with a
    stage. Four sails face the viewer. Footprint 2 x 2, ~210 px tall."""
    c = Cv(250, 280, 125, 272)
    cx = c.sx(0)
    a0 = math.radians(18 + 31 * v + h(1200, v) * 10)
    if v % 2 == 0:
        by = c.ay - 16
        body = frustum(c, cx, by, 34, 25, 132, STONE, courses_step=11)
        ty = by - 132
        door = c.rect(cx - 8, by - 20, cx + 8, by + 13) | c.ell(cx, by - 20, 8, 8)
        door &= c.Y < by + 14
        c.part(door, WOOD, c.X > cx + 3)
        for y, x in ((by - 58, cx - 13), (by - 96, cx - 4)):
            window(c, x, y, 7, 14)
        cap = cone(c, cx, ty - 2, 31, 40, TEAL, rings=1)
        c.put(c.ell(cx, ty - 44, 3.5, 3.5), GOLD["fill"])
        c.put(edge(c.ell(cx, ty - 44, 3.5, 3.5)), GOLD["line"])
        band = c.rect(cx - 29, ty - 4, cx + 29, ty + 2)
        c.part(band, WOOD, c.X > cx + 14)
        hx, hy = cx + 1, ty - 8
        furl = ()
        L = 98
    else:
        by = c.ay - 16
        base = frustum(c, cx, by, 36, 34, 34, BRICK, courses_step=8)
        c.put(base & (((c.X - cx) % 12) < 1) & (((by - c.Y) % 16) < 8) & ~edge(base), BRICK["course"])
        door = c.rect(cx - 8, by - 24, cx + 8, by + 14) & (c.Y < by + 15)
        c.part(door, WOOD, c.X > cx + 3)
        # the stage: a balcony round the tower (its deck behind the body, its railing in front)
        sy_ = by - 40
        deck = c.ell(cx, sy_, 46, 46 * K)
        c.part(deck, WOOD, c.Y > sy_ + 8, c.Y < sy_ - 14)
        c.put(deck & (((c.X - cx) % 7) < 1) & ~edge(deck), WOOD["course"])
        body = frustum(c, cx, by - 34, 31, 20, 104, WOOD, courses_step=7, octo=True)
        ty = by - 34 - 104
        window(c, cx - 4, by - 92, 8, 12, arch=False)
        rail = c.zeros()
        for k in range(-5, 6):
            x = cx + k * 8.4
            dx = (x - cx) / 46
            yy = sy_ + 46 * K * math.sqrt(max(0, 1 - dx * dx))
            rail |= c.rect(x, yy - 12, x + 1.6, yy)
        rail |= c.ell(cx, sy_ - 11, 46, 46 * K) & ~c.ell(cx, sy_ - 11, 45, 45 * K - 1) & (c.Y > sy_ - 11)
        c.put(rail, WOOD["line"])
        cap = c.poly([(cx - 28, ty + 2), (cx + 28, ty + 2), (cx + 22, ty - 18), (cx + 6, ty - 30), (cx - 6, ty - 30),
                      (cx - 22, ty - 18)])
        c.part(cap, TEAL, c.X > cx + 8, c.X < cx - 12)
        c.put(c.rect(cx - 28, ty - 1, cx + 28, ty + 2) & cap, TEAL["line"])
        hx, hy = cx + 1, ty - 10
        furl = (1, 3)
        L = 92
    sails(c, hx, hy, L, a0, seed=v, furl=furl)
    return c.sprite(f"windmill{v}", foot=(2, 2), height=200, shadow="shear")


# ---------------------------------------------------------------- 4. radio dishes (a Very Large Array)
DISH = dict(fill=(240, 242, 246), shade=(206, 212, 226), hi=(252, 252, 254), line=(146, 154, 180),
            course=(222, 226, 236))
DISHB = dict(fill=(224, 228, 238), shade=(198, 204, 220), hi=(238, 240, 246), line=(160, 168, 192))
CONCRETE = dict(fill=(226, 224, 220), shade=(208, 204, 202), hi=(238, 236, 232), line=(156, 150, 152),
                course=(216, 212, 210), dark=(196, 192, 192))
BEACON = (236, 104, 100)


def radio_dish(v=0):
    """A white dish on an alt-az pedestal; v turns and tilts it (0: up to the south-west, 1: near the zenith,
    2: away to the north-east, its back truss showing). Footprint 2 x 2, ~170 px tall."""
    az, el = [(205, 48), (160, 80), (35, 38)][v % 3]
    az += (h(1300, v) - 0.5) * 16
    c = Cv(220, 230, 110, 222)
    cx = c.sx(0)
    # the pad and the pedestal
    pad = c.rect(cx - 34, c.ay - 5, cx + 34, c.ay)
    padt = c.rect(cx - 34, c.ay - 40, cx + 34, c.ay - 5)
    c.part(padt, CONCRETE, None, padt & (c.Y < c.ay - 37))
    c.put(padt & (((c.X - cx) % 17) < 1) & ~edge(padt), CONCRETE["course"])
    c.part(pad, CONCRETE, c.X > cx + 24)
    by = c.ay - 24
    ped = frustum(c, cx, by, 15, 11, 58, WHITE)
    alid = c.rect(cx - 24, by - 76, cx + 24, by - 56)
    c.part(alid, WHITE, c.X > cx + 12, alid & (c.Y < by - 72))
    for s in (-1, 1):
        arm = c.poly([(cx + s * 24, by - 56), (cx + s * 16, by - 56), (cx + s * 12, by - 92), (cx + s * 18, by - 92)])
        c.part(arm, WHITE, arm if s > 0 else None)
    c.put(c.rect(cx - 3, by - 40, cx + 3, by - 32), DISHB["shade"])
    # the dish, its quadripod and subreflector, the feed horn
    zb = ZBuf(c)
    R, F = 56, 44
    C = np.array([0.0, 26.0, 98.0 + 0 * by])
    a, e1, e2 = dish3d(zb, C, az, el, R, F, DISH, DISHB)
    q = R * R / (4 * F)
    focus = C + a * F * 0.92
    for k in range(4):
        ang = math.pi / 4 + k * math.pi / 2
        rim = C + (math.cos(ang) * e1 + math.sin(ang) * e2) * R * 0.9 + a * q * 0.81
        rod3d(zb, rim, focus, DISHB["shade"], 3, 1.1)
    disc3d(zb, focus + a * 1.5, a, 7, DISHB, 4)
    cone3d(zb, C + a * 2, a, 7, 22, DISH, 5)
    zb.commit({1: DISH["line"], 2: DISHB["line"], 4: DISHB["line"], 5: DISH["line"]})
    # the beacon on the subreflector
    sx_, sy_ = c.ax + focus[0] + a[0] * 4, c.ay - focus[2] - K * focus[1] - a[2] * 4
    c.put(c.ell(sx_, sy_ - 1, 2.2, 2.2), BEACON)
    c.put(c.rect(sx_ - 1, sy_ - 3, sx_, sy_ - 2), (250, 200, 196))
    return c.sprite(f"radio_dish{v}", foot=(2, 2), height=165, shadow="shear")


BALLAST = dict(fill=(222, 214, 200), shade=(204, 194, 178), hi=(236, 230, 218), line=(180, 168, 150))
STEEL = dict(fill=(196, 200, 214), shade=(168, 172, 190), hi=(232, 234, 242), line=(130, 134, 156))


@functools.lru_cache(maxsize=None)
def rail(v=0):
    """A flat track tile (the dish transporters' rails): v 0 east-west, 1 north-south, 2 a junction (east-west
    with a spur running north), 3 a buffer stop at the east end."""
    c = Cv(T, T, T // 2, T - 1)
    hor = v != 1
    def bed(c, x0, y0, x1, y1, horiz):
        m = c.rect(x0, y0, x1, y1)
        c.put(m, BALLAST["fill"])
        st = np.vectorize(lambda a, b: h(1400, a, b))(np.floor(c.X).astype(int), np.floor(c.Y).astype(int))
        c.put(m & (st < 0.10), BALLAST["shade"])
        c.put(m & (st > 0.94), BALLAST["hi"])
        c.put(m & ((c.Y < y0 + 1) | (c.Y >= y1 - 1)) if horiz else m & ((c.X < x0 + 1) | (c.X >= x1 - 1)),
              BALLAST["line"])
        if horiz:
            for x in range(int(x0) + 3, int(x1), 8):
                s = c.rect(x, y0 + 2, x + 4, y1 - 2)
                c.part(s, WOOD, c.Y > y1 - 5, c.Y < y0 + 3)
            for y in (y0 + 7, y1 - 9):
                r_ = c.rect(x0, y, x1, y + 2)
                c.put(r_, STEEL["fill"])
                c.put(r_ & (c.Y < y + 1), STEEL["hi"])
                c.put(c.rect(x0, y + 2, x1, y + 3), STEEL["line"])
        else:
            for y in range(int(y0) + 3, int(y1), 8):
                s = c.rect(x0 + 2, y, x1 - 2, y + 4)
                c.part(s, WOOD, c.X > x1 - 5, c.X < x0 + 3)
            for x in (x0 + 7, x1 - 9):
                r_ = c.rect(x, y0, x + 2, y1)
                c.put(r_, STEEL["fill"])
                c.put(r_ & (c.X < x + 1), STEEL["hi"])
                c.put(c.rect(x + 2, y0, x + 3, y1), STEEL["line"])
    if v == 1:
        bed(c, 11, 0, 37, T, False)
    else:
        if v == 2:
            bed(c, 11, 0, 37, 24, False)
        bed(c, 0, 11, T if v != 3 else 40, 37, True)
        if v == 3:
            stop = c.rect(34, 12, 42, 36)
            c.part(stop, CORAL, c.X > 39, c.X < 36)
            c.put(c.rect(34, 20, 42, 22), WHITE["fill"])
    # a whole tile, uncropped: anchor at its bottom-centre, so tiles butt together on the grid
    return Sprite(np.ascontiguousarray(c.img), T // 2, T - 1, (1, 1), 0, "flat", None, f"rail{v}", {})


# ---------------------------------------------------------------- 5. the great dish
MESH = dict(fill=(210, 218, 230), shade=(188, 198, 216), hi=(230, 236, 244), line=(140, 150, 176),
            course=(198, 208, 222))
JUNGLE = dict(fill=(170, 206, 162), shade=(148, 188, 146), hi=(194, 222, 182), line=(112, 152, 120))
ORANGE = dict(fill=(246, 176, 128), shade=(228, 150, 108), hi=(252, 206, 170), line=(180, 110, 86))
CABLE = (122, 120, 140)


def great_dish():
    """An Arecibo-style radio telescope in a sinkhole: a dict of Sprites, back to front: 'bowl' (flat, 10 x 7
    tiles), 'tower_n', 'platform' (the suspended triangle, its azimuth arm and dome, and the cables), 'tower_w',
    'tower_e' (~290 px). Each part's anchor is its own ground point (so it sorts and casts its shadow right), and
    extra['offset'] = (dx, dy) says where that anchor goes relative to the dish's anchor, the bowl's front-centre:
    place every part at (x + dx, y + dy)."""
    RX, RY = 206, 128
    OX, OY = 34, 30                  # the sinkhole's slopes round the dish
    Wd, Hd = 2 * (RX + OX) + 8, 2 * (RY + OY) + 8
    c = Cv(Wd, Hd, Wd // 2, Hd - 4)
    cx, cy = c.ax, c.ay - (RY + OY)              # the dish's centre (ground)
    ring = c.ell(cx, cy, RX + OX, RY + OY)
    dshift = 9
    inner = c.ell(cx, cy + dshift, RX + 3, RY + 3)
    c.put(ring, JUNGLE["fill"])
    # the slopes into the sinkhole: lit on the far and east sides, shaded on the west
    c.put(ring & ~c.ell(cx + 10, cy + 16, RX + OX, RY + OY), JUNGLE["shade"])
    c.put(ring & ~c.ell(cx - 14, cy - 2, RX + OX, RY + OY) & (c.Y > cy - RY * 0.3), JUNGLE["hi"])
    for i in range(70):
        ang = h(1500, i) * 2 * math.pi
        fr = 0.25 + 0.75 * h(1501, i)
        bx = cx + math.cos(ang) * (RX + 6 + (OX - 8) * fr)
        by_ = cy + math.sin(ang) * (RY + 6 + (OY - 8) * fr) + dshift * 0.5
        r = 3.5 + h(1502, i) * 4.5
        b = c.ell(bx, by_, r, r * 0.8) & ring & ~inner
        c.put(b, JUNGLE["fill"])
        c.put(b & ((c.X - bx) + (c.Y - by_) > 1), JUNGLE["shade"])
        c.put(b & c.ell(bx - r * 0.35, by_ - r * 0.35, r * 0.4, r * 0.3), JUNGLE["hi"])
        c.put(edge(b) & ((c.X - bx) + (c.Y - by_) > r * 0.6), JUNGLE["line"])
    c.put(edge(ring), JUNGLE["line"])
    # the dish: a mesh of panels, the rim's shade on its far west side, light on its near east side
    dish = c.ell(cx, cy + dshift, RX, RY)
    c.put(dish, MESH["fill"])
    c.put(dish & ~c.ell(cx + 26, cy + dshift + 18, RX, RY), MESH["shade"])
    c.put(dish & ~c.ell(cx - 14, cy + dshift - 10, RX, RY), MESH["hi"])
    for f in (0.22, 0.44, 0.66, 0.86):
        ringm = c.ell(cx + 8 * (1 - f), cy + dshift + 6 * (1 - f), RX * f, RY * f)
        c.put(edge(ringm) & dish, MESH["course"])
    for k in range(24):
        ang = k * math.pi / 12
        f0 = 0.22 if k % 2 == 0 else 0.44
        c.put(c.seg(cx + 8 * (1 - f0) + math.cos(ang) * RX * f0, cy + dshift + 6 * (1 - f0) + math.sin(ang) * RY * f0,
                    cx + math.cos(ang) * RX, cy + dshift + math.sin(ang) * RY, 1.0) & dish, MESH["course"])
    c.put(edge(dish), MESH["line"])
    c.put(edge(c.ell(cx, cy + dshift, RX * 0.1, RY * 0.1)), MESH["line"])
    bowl = c.sprite("great_dish_bowl", foot=(10, 7), height=0, shadow="flat")
    bowl.extra["offset"] = (0, 0)
    parts = {"bowl": bowl}
    # where things stand, relative to the bowl's anchor
    ccy = -(RY + OY)
    centre = (0, ccy)
    towers = {"tower_n": (0, ccy - int((RY + OY) * 0.98)),
              "tower_w": (-int((RX + OX * 0.6) * 0.87), ccy + int((RY + OY) * 0.5)),
              "tower_e": (int((RX + OX * 0.6) * 0.87), ccy + int((RY + OY) * 0.5))}
    TH = 292
    for name, (dx, dy) in towers.items():
        t = Cv(70, TH + 40, 35, TH + 32)
        x = t.sx(0)
        col = t.poly([(x - 11, t.ay), (x + 11, t.ay), (x + 6, t.ay - TH), (x - 6, t.ay - TH)])
        t.part(col, CONCRETE, t.X > x + 2, (t.X < x - 3) & (t.X > x - 7))
        for y in range(t.ay - 36, t.ay - TH + 40, -40):
            band = col & (t.Y >= y) & (t.Y < y + 3)
            t.put(band & ~edge(col), CONCRETE["shade"])
            t.put(col & (np.abs(t.Y - y - 3) < 0.5) & ~edge(col), CONCRETE["line"])
        for i in range(5):
            y0 = t.ay - TH + i * 8
            b = col & (t.Y >= y0) & (t.Y < y0 + 8)
            if i % 2 == 0:
                t.put(b & ~edge(col), ORANGE["fill"])
                t.put(b & (t.X > x + 2) & ~edge(col), ORANGE["shade"])
                t.put(b & (t.X < x - 3) & ~edge(col), ORANGE["hi"])
        cap = t.rect(x - 10, t.ay - TH - 6, x + 10, t.ay - TH + 1)
        t.part(cap, CONCRETE, t.X > x + 5, cap & (t.Y < t.ay - TH - 4))
        t.put(t.rect(x - 1, t.ay - TH - 13, x + 1, t.ay - TH - 6), CABLE)
        t.put(t.ell(x, t.ay - TH - 14, 2.4, 2.4), BEACON)
        foot = t.rect(x - 15, t.ay - 8, x + 15, t.ay)
        t.part(foot, CONCRETE, t.X > x + 8, foot & (t.Y < t.ay - 6))
        sp = t.sprite(f"great_dish_{name}", foot=(1, 1), height=TH, shadow="shear")
        sp.extra["offset"] = (dx, dy)
        parts[name] = sp
    # the platform: a triangular truss hanging PH over the dish's centre, cables up to the towers' tops
    PH = 178
    pw = Cv(2 * RX + 80, 2 * RY + TH + 120, RX + 40, 0)
    pw.ay = pw.h - 60
    px, py = pw.ax, pw.ay - PH
    S = 62                                            # the triangle's corners, in plan, from its centre
    corners = {"tower_n": (0, S), "tower_w": (-S * 0.87, -S * 0.5), "tower_e": (S * 0.87, -S * 0.5)}
    tri = {k: (px + gx, py - gz) for k, (gx, gz) in corners.items()}
    cables = pw.zeros()
    for name, (dx, dy) in towers.items():
        tx = pw.ax + dx - centre[0]
        ty = pw.ay + (dy - centre[1]) - TH - 4
        vx, vy = tri[name]
        for o in (-1, 0, 1):
            cables |= pw.seg(tx + o * 2, ty + 1, vx + o * 5, vy + 2, 1.0)
    pw.put(cables, CABLE)
    # the azimuth arm: a curved truss under the deck; the gregorian dome at its east end
    arm = pw.zeros()
    for k in range(-7, 7):
        f0, f1 = k / 7, (k + 1) / 7
        x0, x1 = px + 70 * f0, px + 70 * f1
        y0, y1 = py + 40 - 22 * (1 - f0 * f0), py + 40 - 22 * (1 - f1 * f1)
        arm |= pw.seg(x0, y0, x1, y1, 3.0) | pw.seg(x0, y0 + 8, x1, y1 + 8, 2.0)
        arm |= pw.seg(x0, y0 + (0 if k % 2 else 8), x1, y1 + (8 if k % 2 else 0), 1.0)
    pw.put(arm, STEEL["fill"])
    pw.put(edge(arm), STEEL["line"])
    dx_, dy_ = px + 44, py + 44
    dome = pw.ell(dx_, dy_ + 10, 17, 16)
    pw.part(dome, WHITE, (pw.X - dx_) * 0.7 + (pw.Y - dy_ - 10) * 0.7 > 4, pw.ell(dx_ - 6, dy_ + 4, 5, 4))
    pw.put(pw.rect(dx_ - 7, dy_ - 8, dx_ + 7, dy_ - 5), STEEL["line"])
    # the deck (seen from above) and its truss sides
    N, Wc, E = tri["tower_n"], tri["tower_w"], tri["tower_e"]
    dep = 12
    sides = pw.poly([Wc, E, (E[0], E[1] + dep), (Wc[0], Wc[1] + dep)])
    sides |= pw.poly([N, E, (E[0], E[1] + dep), (N[0], N[1] + dep)]) & (pw.X > N[0])
    sides |= pw.poly([N, Wc, (Wc[0], Wc[1] + dep), (N[0], N[1] + dep)]) & (pw.X < N[0])
    pw.put(sides, STEEL["shade"])
    zig = pw.zeros()
    for i in range(16):
        f = i / 16
        x = Wc[0] + (E[0] - Wc[0]) * f
        zig |= pw.seg(x, Wc[1] + (1 if i % 2 else dep - 1), x + (E[0] - Wc[0]) / 16, Wc[1] + (dep - 1 if i % 2 else 1),
                      1.0)
    pw.put(zig & sides, STEEL["line"])
    pw.put(edge(sides), STEEL["line"])
    deck = pw.poly([N, Wc, E])
    hole = pw.poly([(N[0], N[1] + 18), (Wc[0] + 16, Wc[1] - 8), (E[0] - 16, E[1] - 8)])
    pw.part(deck & ~hole, STEEL, None, pw.X < px - 10)
    pw.put(edge(hole) & deck, STEEL["line"])
    rad = pw.zeros()
    for v in (N, Wc, E):
        rad |= pw.seg(px, py + 2, v[0], v[1], 1.0)
    pw.put(rad & hole, STEEL["line"])
    house = pw.rect(px - 11, py - 6, px + 11, py + 8)
    pw.part(house, WHITE, pw.X > px + 5, house & (pw.Y < py - 3))
    plat = pw.sprite("great_dish_platform", foot=(0, 0), height=PH, shadow="shear")
    plat.extra["offset"] = centre
    parts["platform"] = plat
    return {k: parts[k] for k in ("bowl", "tower_n", "platform", "tower_w", "tower_e")}


def compose(parts, path, bg="grass", margin=60):
    """A contact sheet of a multi-part landmark: the parts placed at their offsets, shadows cast, toned."""
    b = parts["bowl"] if "bowl" in parts else list(parts.values())[0]
    xs, ys = [], []
    for sp in parts.values():
        dx, dy = sp.extra.get("offset", (0, 0))
        xs += [dx - sp.ax, dx - sp.ax + sp.img.shape[1]]
        ys += [dy - sp.ay, dy - sp.ay + sp.img.shape[0] + int(sp.height * sprite.SV[1])]
    W = int(math.ceil((max(xs) - min(xs) + 2 * margin + T + margin) / T) * T)
    Hh = int(math.ceil((max(ys) - min(ys) + 2 * margin) / T) * T)
    ax = T + 2 * margin - min(xs)
    ay = margin - min(ys)
    ax = int(round(ax / T) * T)
    ay = int(round(ay / T) * T)
    img = sprite.ground(bg, W, Hh)
    shade = np.zeros((Hh, W), np.float32)
    places = [(sp, ax + sp.extra.get("offset", (0, 0))[0], ay + sp.extra.get("offset", (0, 0))[1])
              for sp in parts.values()]
    me = sprite.carl()
    places.append((me, margin // 2 + 24, ay))
    for sp, x, y in places:
        sprite.cast(shade, sp, x, y)
    img = sprite.apply_shade(img, shade)
    for sp, x, y in places:
        sprite.paste(img, sp, x, y)
    img[..., :3] = ow.tone(img)[..., :3]
    Image.fromarray(img, "RGBA").convert("RGB").save(path)
    return W, Hh


# ---------------------------------------------------------------- 6. the rocket
RUST = dict(fill=(228, 140, 122), shade=(204, 116, 104), hi=(244, 174, 156), line=(160, 88, 86))
SLATED = dict(fill=(124, 128, 154), shade=(108, 112, 140), hi=(150, 156, 180), line=(96, 98, 126))
SKY = dict(fill=(170, 202, 232), shade=(148, 182, 218), hi=(200, 222, 242), line=(108, 136, 176))


def lattice(c, x0, x1, y0, y1, pal, step=22, w=3, back=0):
    """A lattice tower face from y1 (bottom) up to y0: posts, girders, X braces; `back` px up, its back face."""
    out = c.zeros()
    for (dy, col) in ((back, pal["shade"]), (0, pal["fill"])) if back else ((0, pal["fill"]),):
        m = c.rect(x0, y0 - dy, x0 + w, y1 - dy) | c.rect(x1 - w, y0 - dy, x1, y1 - dy)
        ys = list(np.arange(y1 - dy, y0 - dy, -step)) + [y0 - dy + 2]
        for y in ys:
            m |= c.rect(x0, y - 2, x1, y)
        for ya, yb in zip(ys, ys[1:]):
            m |= c.seg(x0 + w, ya - 2, x1 - w, yb, 1.0) | c.seg(x1 - w, ya - 2, x0 + w, yb, 1.0)
        c.put(m, col)
        if dy == 0:
            c.put(m & (c.X < x0 + 1), pal["hi"])
            c.put(m & (c.X >= x1 - 1), pal["line"])
            c.put(m & shift(~m, 0, -1) & (c.Y > y0), pal["line"])
        out |= m
    return out


def rocket():
    """A white three-stage rocket on its mount on a square pad, beside a rust-red lattice gantry with swing arms
    and a hammerhead crane. Footprint 3 x 3, ~390 px tall."""
    c = Cv(250, 470, 118, 462)
    # the pad
    top = c.rect(c.sx(-72), c.sy(128, 10), c.sx(72), c.sy(0, 10))
    front = c.rect(c.sx(-72), c.sy(0, 10), c.sx(72), c.sy(0))
    c.part(top, CONCRETE, None, None)
    c.put(top & ((((c.X - c.sx(-72)) % 36) < 1) | (((c.Y - c.sy(128, 10)) % 32) < 1)) & ~edge(top),
          CONCRETE["course"])
    ring = c.ell(c.sx(-22), c.sy(64, 10), 44, 30) & ~c.ell(c.sx(-22), c.sy(64, 10), 41, 27)
    c.put(ring & top, GOLD["shade"])
    c.part(front, CONCRETE, c.X > c.sx(60))
    trench = c.rect(c.sx(-38), c.sy(0, 9), c.sx(-6), c.sy(0, 1))
    c.put(trench, SLATED["fill"])
    c.put(trench & (c.Y < c.sy(0, 6)), SLATED["shade"])
    # the gantry: its back face first
    gx0, gx1 = c.sx(28), c.sx(66)
    gb = c.sy(70, 10)
    GT = 372
    lattice(c, gx0, gx1, gb - GT, gb, RUST, step=24, back=30)
    # the mount (mobile launcher) under the rocket
    rx, rb = c.sx(-22), c.sy(52, 44)
    mt = c.rect(rx - 30, c.sy(78, 44), rx + 30, c.sy(52, 44))
    mf = c.rect(rx - 30, c.sy(52, 44), rx + 30, c.sy(52, 10))
    c.part(mt, CONCRETE, None, mt)
    c.part(mf, CONCRETE, c.X > rx + 18)
    c.put(c.rect(rx - 12, c.sy(52, 30), rx + 12, c.sy(52, 10)), SLATED["fill"])
    c.put(c.rect(rx - 12, c.sy(52, 30), rx + 12, c.sy(52, 26)), SLATED["shade"])
    # the rocket
    r = 17
    b0 = c.sy(64, 44)
    def band(y0, y1, rr, pal):
        m = c.rect(rx - rr, y1, rx + rr, y0)
        c.part(m, pal, cyl_shade(c, rx, rr), cyl_hi(c, rx, rr))
        return m
    # engine skirt and fins
    for s in (-1, 1):
        fin = c.poly([(rx + s * 13, b0 - 36), (rx + s * 27, b0 - 2), (rx + s * 27, b0 + 3), (rx + s * 13, b0 + 3)])
        c.part(fin, WHITE, fin if s > 0 else None)
    s1 = band(b0, b0 - 124, r, WHITE)
    skirt = c.poly([(rx - r - 3, b0 + 3), (rx + r + 3, b0 + 3), (rx + r, b0 - 12), (rx - r, b0 - 12)])
    c.part(skirt, WHITE, cyl_shade(c, rx, r), cyl_hi(c, rx, r))
    finf = c.poly([(rx - 3, b0 - 30), (rx + 3, b0 - 30), (rx + 4, b0 + 5), (rx - 4, b0 + 5)])
    c.part(finf, WHITE, c.X > rx + 1)
    for (y0, y1, x0, x1) in ((b0 - 12, b0 - 34, rx - r, rx - 6), (b0 - 96, b0 - 120, rx + 6, rx + r)):
        m = c.rect(x0, y1, x1, y0) & s1 & ~edge(s1)
        c.put(m, SLATED["fill"] if x0 < rx else SLATED["shade"])
    flag = c.rect(rx - 9, b0 - 76, rx - 1, b0 - 70)
    c.put(flag, SKY["fill"])
    c.put(c.rect(rx - 9, b0 - 76, rx - 5, b0 - 73), CORAL["fill"])
    band(b0 - 124, b0 - 133, r, SLATED)
    s2 = band(b0 - 133, b0 - 210, r, WHITE)
    c.put(c.rect(rx - r + 1, b0 - 150, rx + r - 1, b0 - 149), WHITE["course"])
    band(b0 - 210, b0 - 216, r, SLATED)
    taper = c.poly([(rx - r, b0 - 216), (rx + r, b0 - 216), (rx + 14, b0 - 228), (rx - 14, b0 - 228)])
    c.part(taper, WHITE, cyl_shade(c, rx, 15), cyl_hi(c, rx, 15))
    s3 = band(b0 - 228, b0 - 270, 14, WHITE)
    c.put(c.rect(rx + 3, b0 - 262, rx + 14, b0 - 240) & s3 & ~edge(s3), SLATED["shade"])
    band(b0 - 270, b0 - 275, 14, SLATED)
    capsule = c.poly([(rx - 14, b0 - 275), (rx + 14, b0 - 275), (rx + 5, b0 - 300), (rx - 5, b0 - 300)])
    c.part(capsule, WHITE, (c.X > rx + 3), (c.X < rx - 6) & (c.X > rx - 10))
    tw = c.zeros()
    for k in range(4):
        y0, y1 = b0 - 300 - k * 7, b0 - 307 - k * 7
        tw |= c.seg(rx - 3, y0, rx + 3, y1, 1.0) | c.seg(rx + 3, y0, rx - 3, y1, 1.0)
    tw |= c.rect(rx - 3, b0 - 328, rx - 2, b0 - 300) | c.rect(rx + 2, b0 - 328, rx + 3, b0 - 300)
    c.put(tw, SLATED["fill"])
    tip = c.poly([(rx - 3, b0 - 328), (rx + 3, b0 - 328), (rx, b0 - 340)])
    c.part(tip, CORAL, c.X > rx)
    # the gantry's front face, swing arms, the crane
    lattice(c, gx0, gx1, gb - GT, gb, RUST, step=24)
    for y, room in ((b0 - 122, False), (b0 - 206, False), (b0 - 282, True)):
        arm = c.rect(rx + r - 2, y - 7, gx0 + 2, y - 5) | c.rect(rx + r - 2, y - 1, gx0 + 2, y + 1)
        for x in range(int(rx + r), int(gx0), 6):
            arm |= c.seg(x, y - 5, x + 3, y - 1, 1.0)
        c.put(arm, RUST["fill"])
        c.put(arm & (c.Y >= y), RUST["line"])
        if room:
            wr = c.rect(rx + 6, y - 16, rx + 26, y + 1)
            c.part(wr, WHITE, c.X > rx + 20, wr & (c.Y < y - 13))
            window(c, rx + 10, y - 4, 5, 6, arch=False)
    hammer = c.rect(rx - 30, gb - GT - 10, gx1 + 10, gb - GT - 4)
    for x in range(int(rx - 30), int(gx1 + 10), 6):
        hammer |= c.seg(x, gb - GT - 4, x + 3, gb - GT - 10, 1.0)
    hammer |= c.rect(rx - 30, gb - GT - 4, gx1 + 10, gb - GT - 2)
    c.put(hammer, RUST["fill"])
    c.put(hammer & (c.Y > gb - GT - 4), RUST["line"])
    cab = c.rect(gx0 + 4, gb - GT - 22, gx0 + 22, gb - GT - 10)
    c.part(cab, WHITE, c.X > gx0 + 16)
    c.put(c.rect(rx - 26, gb - GT - 2, rx - 25, gb - GT + 30), SLATED["line"])
    c.put(c.rect(rx - 28, gb - GT + 30, rx - 23, gb - GT + 34), SLATED["fill"])
    c.put(c.ell(gx1 - 4, gb - GT - 26, 2.5, 2.5), BEACON)
    c.put(c.rect(gx1 - 5, gb - GT - 24, gx1 - 3, gb - GT - 10), RUST["line"])
    return c.sprite("rocket", foot=(3, 3), height=360, shadow="shear")


def rocket_wreck():
    """A derelict rocket stage half buried in a dune, leaning, its paint faded, a panel torn off its ribs.
    Footprint 2 x 2, ~150 px tall."""
    c = Cv(230, 220, 116, 214)
    th = math.radians(28)                       # leaning to the west
    ux, uy = -math.sin(th), -math.cos(th)       # up the rocket's axis (screen)
    wx, wy = math.cos(th), -math.sin(th)        # across it, to the east
    x0, y0 = c.sx(12), c.ay - 30                # where the axis enters the sand
    r, L = 19, 150
    U = (c.X - x0) * ux + (c.Y - y0) * uy
    Wd = (c.X - x0) * wx + (c.Y - y0) * wy
    FADE = dict(fill=(232, 228, 222), shade=(210, 204, 200), hi=(244, 242, 238), line=(150, 140, 146),
                course=(218, 212, 206))
    body = (np.abs(Wd) <= r) & (U >= -20) & (U <= L - 30)
    nose = (U > L - 30) & (U <= L) & (np.abs(Wd) <= r * (L - U) / 30 + 0.5)
    m = body | nose
    c.part(m, FADE, Wd > r * 0.35, (Wd < -r * 0.45) & (Wd > -r * 0.75))
    for u in (24, 62, 96):
        c.put(m & (np.abs(U - u) < 0.6) & ~edge(m), FADE["line"])
    rust_ = c.zeros()
    for i in range(4):
        uu, ww = 10 + h(1600, i) * 90, (h(1601, i) - 0.5) * 2 * r * 0.7
        rust_ |= (np.abs(Wd - ww) < 1.6 + i % 2) & (U > uu) & (U < uu + 14 + h(1602, i) * 18)
    c.put(rust_ & m & ~edge(m), (220, 184, 164))
    c.put(rust_ & m & ~edge(m) & (Wd > r * 0.35), (204, 166, 150))
    hole = (U > 34) & (U < 58) & (Wd > -4) & (Wd < 14)
    c.put(m & hole, SLATED["shade"])
    for u in (40, 47, 54):
        c.put(m & hole & (np.abs(U - u) < 0.7), FADE["shade"])
    c.put(m & edge(m & hole), FADE["line"])
    band = m & (U > 70) & (U < 78)
    c.put(band & ~edge(m), SLATED["fill"])
    fin = c.poly([(x0 - ux * 0 + wx * r, y0 + wy * r), (x0 + wx * (r + 22) + ux * 4, y0 + wy * (r + 22) + uy * 4),
                  (x0 + wx * (r + 18) + ux * 30, y0 + wy * (r + 18) + uy * 30), (x0 + wx * r + ux * 34, y0 + wy * r + uy * 34)])
    c.part(fin, FADE, fin)
    # the dune round its foot
    dune = c.poly([(c.sx(-96), c.ay), (c.sx(-60), c.ay - 22), (c.sx(-10), c.ay - 40), (c.sx(30), c.ay - 44),
                   (c.sx(70), c.ay - 26), (c.sx(100), c.ay)]) | c.ell(c.sx(0), c.ay - 4, 98, 10)
    dune &= c.Y <= c.ay
    SANDP = dict(fill=(240, 226, 198), shade=(226, 208, 176), hi=(248, 238, 218), line=(204, 184, 150))
    c.put(dune, SANDP["fill"])
    c.put(dune & (c.X > c.sx(28) + (c.ay - c.Y) * 0.4), SANDP["shade"])
    c.put(dune & (c.X < c.sx(-20) - (c.ay - c.Y) * 0.6) & (c.Y < c.ay - 6), SANDP["hi"])
    c.put(edge(dune) & (c.Y < c.ay - 2), SANDP["line"])
    for i in range(5):
        x = c.sx(-70 + i * 32 + h(1601, i) * 10)
        y = c.ay - 6 - h(1602, i) * 10
        c.put(c.rect(x, y, x + 5, y + 1) & dune, SANDP["shade"])
    return c.sprite("rocket_wreck", foot=(2, 2), height=140, shadow="shear")


# ---------------------------------------------------------------- 7. standing stones
SARSEN = dict(fill=(216, 210, 208), shade=(196, 190, 192), hi=(232, 228, 226), line=(148, 140, 148),
              dark=(180, 172, 178))
LICHEN = [(214, 224, 176), (232, 224, 168), (204, 216, 190)]


def slab(c, cx, base, w, hgt, seed, lean=0.0, depth=10, pal=SARSEN):
    """A rough upright slab: its front face, a narrow top, a shaded east edge, lichen, a crack."""
    n = 40
    ys = np.linspace(0, 1, n)
    lw = wob(seed, n, 9, 2.5)
    rw = wob(seed + 1, n, 9, 2.5)
    pts_l = [(cx - w / 2 + lw[i] + lean * hgt * f - 2 * f, base - hgt * f) for i, f in enumerate(ys)]
    pts_r = [(cx + w / 2 + rw[i] + lean * hgt * f - 1 * f, base - hgt * f) for i, f in enumerate(ys)]
    tl, tr = pts_l[-1], pts_r[-1]
    bump = h(seed, 9) * 8
    topc = [(tl[0] + 4, tl[1] - 4 - bump * 0.3), ((tl[0] + tr[0]) / 2, tl[1] - 6 - bump), (tr[0] - 4, tr[1] - 3)]
    m = c.poly(pts_l + topc + pts_r[::-1])
    m &= c.Y <= base + 1
    tops = m & ~shift(m, 0, depth)
    side = m & ~shift(m, -6, 0)
    c.part(m, pal, side, tops)
    c.put(tops & shift(~tops & m, 0, -1), pal["dark"])
    for i in range(4):
        lx = cx + (h(seed, 20, i) - 0.5) * w * 0.7 + lean * hgt * 0.3
        ly = base - hgt * (0.2 + 0.6 * h(seed, 21, i))
        r = 2 + h(seed, 22, i) * 3
        lm = c.ell(lx, ly, r, r * 0.8) & m & ~edge(m) & ~side
        c.put(lm, LICHEN[i % 3])
    cx0 = cx + (h(seed, 30) - 0.5) * w * 0.4
    crack = c.polyline([(cx0, base - hgt * 0.75), (cx0 + 3, base - hgt * 0.6), (cx0 + 1, base - hgt * 0.45)], 1.0)
    c.put(crack & m & ~edge(m), pal["line"])
    return m


def standing_stone(v=0):
    """A standing stone for a ring: v 0 tall and narrow, 1 broad and squat, 2 leaning. ~1 tile wide, 75-115 px."""
    w, hgt, lean = [(30, 108, 0.0), (46, 76, 0.0), (32, 94, 0.12)][v % 3]
    w += (h(1700, v) - 0.5) * 6
    hgt += (h(1701, v) - 0.5) * 10
    c = Cv(90, 150, 45, 144)
    slab(c, c.sx(0), c.ay, w, hgt, 1710 + v, lean)
    return c.sprite(f"standing_stone{v}", foot=(1, 1), height=int(hgt), shadow="shear")


def trilithon(v=0):
    """Two uprights and a lintel. ~2.5 tiles wide, ~125 px tall; walk-through: the gap between the uprights is a
    tile wide (foot is (3, 1); the world can leave its middle column open)."""
    c = Cv(160, 170, 80, 164)
    for s in (-1, 1):
        slab(c, c.sx(s * 36), c.ay, 34, 104, 1720 + s + v * 7, 0.0)
    lin = c.poly([(c.sx(-62), c.ay - 104), (c.sx(64), c.ay - 101), (c.sx(62), c.ay - 122), (c.sx(-60), c.ay - 124)])
    topl = c.poly([(c.sx(-60), c.ay - 124), (c.sx(62), c.ay - 122), (c.sx(58), c.ay - 131), (c.sx(-56), c.ay - 132)])
    c.part(lin, SARSEN, c.X > c.sx(54))
    c.part(topl, SARSEN, None, topl)
    for i in range(3):
        lx = c.sx(-40 + i * 34 + h(1730, i) * 10)
        c.put(c.ell(lx, c.ay - 114, 3, 2) & lin & ~edge(lin), LICHEN[i % 3])
    c.put(c.rect(c.sx(-48), c.ay - 104, c.sx(-26), c.ay - 101), SARSEN["dark"])
    c.put(c.rect(c.sx(26), c.ay - 103, c.sx(48), c.ay - 100), SARSEN["dark"])
    return c.sprite(f"trilithon{v}", foot=(3, 1), height=128, shadow="shear")


# ---------------------------------------------------------------- 8. Chankillo's towers
ADOBE = dict(fill=(234, 216, 192), shade=(214, 192, 170), hi=(246, 234, 216), line=(168, 142, 122),
             course=(224, 204, 180), dark=(200, 178, 156))
OCHRE = dict(fill=(226, 172, 120), shade=(206, 150, 104), hi=(240, 200, 156), line=(164, 112, 80))


def chankillo_tower(v=0):
    """One of the thirteen towers on Chankillo's ridge: a squat, slightly tapering stone block with a stair up its
    front and a notched parapet, an ochre frieze. v changes its height, width, stair side and notches; set them in
    a row a tile or so apart. Footprint 1 x 1, 60-95 px."""
    hg = 50 + int(h(1800, v) * 28)
    w = 42 + int(h(1801, v) * 8)
    side = 1 if h(1802, v) < 0.5 else -1
    c = Cv(90, 150, 45, 144)
    by = c.ay
    x0, x1 = c.sx(-w / 2), c.sx(w / 2)
    face = c.poly([(x0, by), (x1, by), (x1 - 3, by - hg), (x0 + 3, by - hg)])
    top = c.rect(x0 + 3, by - hg - 16, x1 - 3, by - hg)
    c.part(face, ADOBE, c.X > x1 - 9)
    courses(c, face, by, 8, ADOBE["course"], seed=1810 + v, jstep=12)
    c.part(top, ADOBE, None, top)
    paving(c, top, ADOBE, seed=v, sw=12, sh=6)
    fr = c.rect(x0 + 3, by - hg, x1 - 3, by - hg + 4)
    c.put(fr, OCHRE["fill"])
    c.put(fr & (c.X > x1 - 10), OCHRE["shade"])
    # the parapet: merlons along the front edge, a notch or two
    nn = 3 + int(h(1803, v) * 2)
    mw = (w - 6) / (2 * nn - 1)
    for i in range(nn):
        a_ = x0 + 3 + i * 2 * mw
        mm = c.rect(a_, by - hg - 9, a_ + mw, by - hg)
        tt = c.rect(a_, by - hg - 12, a_ + mw, by - hg - 9)
        c.part(mm | tt, ADOBE, c.X > a_ + mw - 2, tt)
    # the stair, a third of the front, climbing to the top
    sw = 14
    sx0 = x0 + 5 if side < 0 else x1 - 5 - sw
    st = c.rect(sx0, by - hg, sx0 + sw, by + 1)
    k = (by - c.Y) % 7
    c.put(st, ADOBE["hi"])
    c.put(st & (k < 3), ADOBE["fill"])
    c.put(st & (k < 1), ADOBE["line"])
    c.put(st & ((c.X < sx0 + 1) | (c.X >= sx0 + sw - 1)), ADOBE["line"])
    c.put(st & (c.X >= sx0 + sw - 4) & (c.X < sx0 + sw - 1) & (k >= 1), ADOBE["shade"])
    for i in range(3):
        rx_ = c.sx((h(1804, v, i) - 0.5) * 60)
        if abs(rx_ - c.sx(0)) > w / 2 - 2:
            sto = c.ell(rx_, by - 2, 3 + h(1805, v, i) * 2, 2.5)
            c.part(sto, ADOBE, c.X > rx_, None)
    return c.sprite(f"chankillo{v}", foot=(1, 1), height=hg + 12, shadow="shear")


# ---------------------------------------------------------------- 9. the caracol
JADE = dict(fill=(150, 204, 186), shade=(126, 186, 170), hi=(184, 224, 208), line=(88, 142, 128))


def block(c, gx0, gx1, gz0, gz1, up0, up1, pal, shade_w=0, seed=0, courses_step=0, top_hi=True):
    """A box: its south face and its top (the 3/4 view shows no sides)."""
    x0, x1 = c.sx(gx0), c.sx(gx1)
    face = c.rect(x0, c.sy(gz0, up1), x1, c.sy(gz0, up0))
    top = c.rect(x0, c.sy(gz1, up1), x1, c.sy(gz0, up1))
    c.part(top, pal, None, top if top_hi else None)
    if top_hi == "paved":
        c.put(top & ~edge(top), pal["fill"])
        paving(c, top, pal, seed)
    c.part(face, pal, (c.X >= x1 - shade_w) if shade_w else None)
    if courses_step:
        courses(c, face, c.sy(gz0, up0), courses_step, pal["course"], seed=seed, jstep=courses_step * 2)
    c.put(c.rect(x0 + 1, c.sy(gz0, up1), x1 - 1, c.sy(gz0, up1) + 1) & ~edge(face), pal["shade"])
    return face, top


def stairs(c, gx0, gx1, gz0, up0, up1, pal, step=6):
    """A flight of steps climbing north from gz0 at up0 to the level up1 (drawn as treads and risers)."""
    n = int((up1 - up0) / step)
    x0, x1 = c.sx(gx0), c.sx(gx1)
    y_bot, y_top = c.sy(gz0, up0), c.sy(gz0 + (up1 - up0), up1)
    m = c.rect(x0, y_top, x1, y_bot)
    k = np.floor((y_bot - c.Y) / ((y_bot - y_top) / max(n, 1)))
    f = ((y_bot - c.Y) / ((y_bot - y_top) / max(n, 1))) - k
    c.put(m, pal["hi"])
    c.put(m & (f < 0.45), pal["fill"])
    c.put(m & (f < 0.12), pal["line"])
    c.put(m & ((c.X < x0 + 1) | (c.X >= x1 - 1)), pal["line"])
    c.put(m & (c.X >= x1 - 4) & (c.X < x1 - 1), pal["shade"])
    return m


def caracol():
    """A Maya observatory: a two-tier platform with stairs, a round tower with window slots and a jade frieze, a
    dome and a small top chamber. Footprint 6 x 5, ~240 px tall."""
    c = Cv(320, 470, 160, 462)
    P = LIME
    block(c, -140, 140, 0, 214, 0, 38, P, shade_w=26, seed=1, courses_step=10, top_hi="paved")
    c.put(c.rect(c.sx(-140), c.sy(0, 38), c.sx(140), c.sy(0, 34)), JADE["fill"])
    c.put(c.rect(c.sx(116), c.sy(0, 38), c.sx(140), c.sy(0, 34)), JADE["shade"])
    stairs(c, -34, 34, -6, 0, 38, P)
    block(c, -104, 104, 52, 200, 38, 76, P, shade_w=18, seed=2, courses_step=10, top_hi="paved")
    c.put(c.rect(c.sx(-96), c.sy(60, 76), c.sx(96), c.sy(60, 72)), JADE["fill"])
    stairs(c, -24, 24, 14, 38, 76, P)
    # the tower
    cx, by = c.sx(0), c.sy(120, 76)
    rt = 54
    cylinder(c, cx, by, rt, 84, P, top=False, courses_step=9)
    for x in (-38, -10, 20):
        window(c, cx + x, by - 26, 10, 26, arch=False)
    fr = c.rect(cx - rt - 2, by - 98, cx + rt + 2, by - 82) | (c.ell(cx, by - 82, rt + 2, (rt + 2) * K) & (c.Y >= by - 82))
    c.part(fr, JADE, cyl_shade(c, cx, rt + 2), cyl_hi(c, cx, rt + 2))
    for k in range(-5, 6):
        x = cx + k * 9.5
        dx = (x - cx) / (rt + 2)
        yy = by - 90 + (rt + 2) * K * math.sqrt(max(0, 1 - dx * dx))
        c.put(c.rect(x - 2, yy - 3, x + 2, yy + 1) & fr & ~edge(fr), JADE["hi"] if k < 2 else JADE["fill"])
    dome = c.ell(cx, by - 98, rt - 2, 44) & (c.Y <= by - 98)
    c.part(dome, P, (c.X - cx) * 0.8 - (c.Y - (by - 98)) * 0.5 > 20, c.ell(cx - 20, by - 124, 12, 8))
    for k in (-1, 1):
        rib = dome & (np.abs(c.X - (cx + k * 26 * np.sqrt(np.clip(1 - ((by - 98 - c.Y) / 44) ** 2, 0, 1)))) < 0.6)
        c.put(rib & ~edge(dome), P["course"])
    # the top chamber, its window aimed at the sky
    ch = c.rect(cx - 16, by - 160, cx + 16, by - 134)
    c.part(ch, P, c.X > cx + 8)
    c.part(c.rect(cx - 19, by - 164, cx + 19, by - 159), P, c.X > cx + 12, None)
    window(c, cx - 5, by - 140, 7, 16)
    for (x, y) in ((-112, 20), (102, 30), (-80, 150), (76, 168)):
        t = c.rect(c.sx(x), c.sy(y, 38) - 2, c.sx(x) + 1, c.sy(y, 38))
        c.put(t | c.rect(c.sx(x) + 2, c.sy(y, 38) - 3, c.sx(x) + 3, c.sy(y, 38)), (178, 204, 160))
    return c.sprite("caracol", foot=(6, 5), height=220, shadow="box", door=2)


# ---------------------------------------------------------------- 10. the library of Alexandria
TERRA = dict(fill=(238, 190, 168), shade=(220, 168, 150), hi=(247, 212, 194), line=(176, 120, 108),
             course=(228, 176, 156))
LAPIS = dict(fill=(150, 170, 220), shade=(130, 150, 204), hi=(182, 198, 236), line=(98, 112, 168))


def column(c, cx, base, hgt, r, pal, broken=0, seed=0):
    """A fluted column with a base and a capital; broken: px snapped off the top (a jagged break)."""
    top = base - hgt
    shaft_top = top + 8 if not broken else top + broken
    sh = c.rect(cx - r, shaft_top, cx + r, base - 5)
    if broken:
        jag = wob(seed, int(2 * r + 4), 3, 4)
        cols = np.clip((c.X - (cx - r)).astype(int), 0, len(jag) - 1)
        sh &= c.Y >= shaft_top + jag[cols] + 2
    c.part(sh, pal, cyl_shade(c, cx, r, 0.3), cyl_hi(c, cx, r))
    for f in (-0.5, 0.0, 0.5):
        c.put(sh & (np.abs(c.X - (cx + f * r)) < 0.5) & ~edge(sh), pal["course"])
    b = c.rect(cx - r - 3, base - 5, cx + r + 3, base)
    c.part(b, pal, c.X > cx + r - 1, b & (c.Y < base - 3))
    if not broken:
        cap = c.rect(cx - r - 4, top + 2, cx + r + 4, top + 8)
        c.part(cap, pal, c.X > cx + r, cap & (c.Y < top + 4))
        ab = c.rect(cx - r - 5, top - 1, cx + r + 5, top + 3)
        c.part(ab, pal, c.X > cx + r + 1)
    return sh


def library(ruined=False):
    """The Library of Alexandria: three steps, eight columns, a lapis frieze and tympanum under a terracotta gable,
    the hall's bronze doors in the portico's shade. ruined: the roof gone, columns snapped, drums on the steps, ivy.
    Footprint 8 x 4, ~200 px tall."""
    c = Cv(420, 420, 210, 412)
    P = LIME
    W2 = 186
    # the hall behind the portico (seen above the columns when ruined; its doors in shade)
    hall_up = 150 if not ruined else 96
    for i, (hw, up0, up1) in enumerate(((W2 + 6, 0, 7), (W2, 7, 14), (W2 - 6, 14, 21))):
        block(c, -hw, hw, i * 7, 170, up0, up1, P, shade_w=12, top_hi="paved", seed=1890 + i)
    if ruined:
        # the hall's broken back and side walls round its paved floor
        bw = c.rect(c.sx(-W2 + 24), c.sy(150, 70), c.sx(W2 - 24), c.sy(150, 21))
        jag = wob(1902, c.w, 9, 12)
        bw &= c.Y >= c.sy(150, 70) + 12 + jag[np.clip(c.X.astype(int), 0, c.w - 1)]
        c.part(bw, P, c.X > c.sx(W2 - 40))
        courses(c, bw, c.sy(150, 21), 12, P["course"], seed=1903)
        for s in (-1, 1):
            sw_ = c.rect(c.sx(s * (W2 - 30)) - 7, c.sy(150, 21 + 40), c.sx(s * (W2 - 30)) + 7, c.sy(44, 21 + 40))
            sw_ &= c.Y >= c.sy(150, 61) + (c.X - c.sx(s * (W2 - 30))) * 0 + 30 * (h(1904, s) > 0.5) * (c.Y < c.sy(100, 61))
            c.part(sw_, P, None, sw_)
        for i in range(10):
            gx = (h(1905, i) - 0.5) * 2 * (W2 - 50)
            gz = 60 + h(1906, i) * 80
            x, y = c.sx(gx), c.sy(gz, 21)
            if h(1907, i) < 0.5:
                st = c.ell(x, y, 5, 3)
                c.part(st, P, (c.X > x + 1), None)
            else:
                c.put(c.rect(x, y - 2, x + 1, y) | c.rect(x + 2, y - 3, x + 3, y), (178, 204, 160))
    hall = c.rect(c.sx(-W2 + 24), c.sy(44, hall_up), c.sx(W2 - 24), c.sy(44, 21))
    if ruined:
        jag = wob(1900, c.w, 7, 14)
        hall &= c.Y >= c.sy(44, hall_up) + 14 + jag[np.clip(c.X.astype(int), 0, c.w - 1)]
    c.part(hall, P, None)
    c.put(hall & (c.Y > c.sy(44, hall_up) + (0 if ruined else 0)), P["shade"])
    courses(c, hall, c.sy(44, 21), 12, P["dark"], seed=1901)
    c.put(edge(hall), P["line"])
    door = c.rect(c.sx(-22), c.sy(44, 92), c.sx(22), c.sy(44, 21))
    c.part(door, BRASS, c.X > c.sx(10), c.X < c.sx(-16))
    c.put(door & (np.abs(c.X - c.sx(0)) < 0.6), BRASS["line"])
    for y in (c.sy(44, 50), c.sy(44, 72)):
        c.put(door & (np.abs(c.Y - y) < 0.6), BRASS["dark"])
    for gx in (-120, 104):
        if not ruined:
            window(c, c.sx(gx), c.sy(44, 70), 14, 30, arch=False)
    if not ruined:
        # the gable roof: its two slopes back from the pediment
        apex_up, eave_up, dep = 190, 154, 116
        L = c.poly([(c.sx(-W2 - 6), c.sy(0, eave_up)), (c.sx(0), c.sy(0, apex_up)), (c.sx(0), c.sy(dep, apex_up)),
                    (c.sx(-W2 - 6), c.sy(dep, eave_up))])
        R = c.poly([(c.sx(W2 + 6), c.sy(0, eave_up)), (c.sx(0), c.sy(0, apex_up)), (c.sx(0), c.sy(dep, apex_up)),
                    (c.sx(W2 + 6), c.sy(dep, eave_up))])
        c.part(L, TERRA, None, None)
        c.part(R, TERRA, R, None)
        for k in range(1, 16):
            x = c.sx(-W2 - 6) + k * (W2 + 6) / 8
            c.put((L | R) & (np.abs(c.X - x) < 0.6) & ~edge(L) & ~edge(R),
                  TERRA["course"] if x < c.sx(0) else TERRA["line"])
        for k in range(1, 4):
            y = c.sy(dep * k / 4, eave_up)
            c.put(L & (np.abs(c.Y - (y - (c.X - c.sx(-W2 - 6)) * (apex_up - eave_up) / (W2 + 6))) < 0.6) & ~edge(L),
                  TERRA["course"])
            c.put(R & (np.abs(c.Y - (y - (c.sx(W2 + 6) - c.X) * (apex_up - eave_up) / (W2 + 6))) < 0.6) & ~edge(R),
                  TERRA["line"])
        c.put(c.seg(c.sx(0), c.sy(0, apex_up), c.sx(0), c.sy(dep, apex_up), 2.0), TERRA["hi"])
    # columns
    n = 8
    span = 2 * (W2 - 16)
    broken = {1: 70, 4: 40, 6: 999} if ruined else {}
    for i in range(n):
        gx = -W2 + 16 + i * span / (n - 1)
        b = broken.get(i, 0)
        if b == 999:
            base = c.rect(c.sx(gx) - 10, c.sy(10, 26), c.sx(gx) + 10, c.sy(10, 21))
            c.part(base, P, c.X > c.sx(gx) + 6)
            continue
        column(c, c.sx(gx), c.sy(10, 21), 110, 7, P, broken=b, seed=1910 + i)
    if not ruined:
        # entablature: architrave, frieze, cornice; the pediment
        y0 = c.sy(10, 131)
        arch_ = c.rect(c.sx(-W2 - 2), y0 - 8, c.sx(W2 + 2), y0)
        c.part(arch_, P, c.X > c.sx(W2 - 14))
        fr = c.rect(c.sx(-W2 - 2), y0 - 20, c.sx(W2 + 2), y0 - 8)
        c.part(fr, LAPIS, c.X > c.sx(W2 - 14))
        for x in np.arange(c.sx(-W2 + 8), c.sx(W2), 16):
            tg = c.rect(x, y0 - 19, x + 5, y0 - 9)
            c.put(tg, P["fill"])
            c.put(tg & (c.X >= x + 2) & (c.X < x + 3), P["shade"])
            c.put(c.ell(x + 10.5, y0 - 14, 1.6, 1.6), GOLD["fill"])
        corn = c.rect(c.sx(-W2 - 8), y0 - 26, c.sx(W2 + 8), y0 - 20)
        c.part(corn, P, c.X > c.sx(W2 - 8), corn & (c.Y < y0 - 24))
        ped = c.poly([(c.sx(-W2 - 8), y0 - 26), (c.sx(W2 + 8), y0 - 26), (c.sx(0), y0 - 72)])
        c.part(ped, P, None)
        tym = c.poly([(c.sx(-W2 + 14), y0 - 30), (c.sx(W2 - 14), y0 - 30), (c.sx(0), y0 - 64)])
        c.part(tym, LAPIS, c.X > c.sx(60))
        sun = c.ell(c.sx(0), y0 - 42, 9, 9)
        c.part(sun, GOLD, (c.X - c.sx(0)) + (c.Y - (y0 - 42)) > 3, c.ell(c.sx(-3), y0 - 45, 3, 2))
        for k in range(8):
            a = k * math.pi / 4 + math.pi / 8
            if math.sin(a) < 0.3:
                c.put(c.seg(c.sx(0) + 11 * math.cos(a), y0 - 42 + 11 * math.sin(a), c.sx(0) + 17 * math.cos(a),
                            y0 - 42 + 17 * math.sin(a), 1.4) & tym & ~edge(tym), GOLD["fill"])
        for (x, y) in ((c.sx(0), y0 - 74), (c.sx(-W2 - 4), y0 - 28), (c.sx(W2 + 4), y0 - 28)):
            ac = c.poly([(x - 6, y + 2), (x + 6, y + 2), (x, y - 9)])
            c.part(ac, GOLD, c.X > x)
    else:
        # what's left of the entablature over the first three columns; drums on the steps; ivy
        y0 = c.sy(10, 131)
        x1 = c.sx(-W2 + 16 + 0 * span / (n - 1)) - 10
        x2 = c.sx(-W2 + 16 + 2 * span / (n - 1)) + 18
        jag = wob(1920, c.w, 5, 4)
        ent = c.rect(x1, y0 - 20, x2, y0) & (c.X < x2 - 6 + jag[np.clip(c.Y.astype(int), 0, c.w - 1)] * 2)
        c.part(ent, P, c.X > x2 - 14)
        c.put(c.rect(x1, y0 - 20, x2, y0 - 8) & ent & ~edge(ent), LAPIS["fill"])
        for (gx, gz, rot) in ((58, -10, 0), (90, -16, 1), (-60, -20, 0), (140, -4, 1)):
            x, y = c.sx(gx), c.sy(gz, 8 if gz > -12 else 0)
            if rot:
                d = c.rect(x - 12, y - 9, x + 12, y)
                c.part(d, P, d & (c.Y > y - 3), d & (c.Y < y - 6))
                c.put(c.rect(x - 4, y - 9, x - 3, y), P["course"])
            else:
                d = c.ell(x, y - 6, 9, 6)
                c.part(d, P, (c.X - x) + (c.Y - y) > 0, c.ell(x - 3, y - 8, 3, 2))
                c.put(edge(c.ell(x, y - 6, 4, 2.5)), P["course"])
        for (x, y, n_) in ((c.sx(-W2 + 16 + 1 * span / 7), c.sy(10, 60), 9), (c.sx(W2 - 40), c.sy(44, 60), 12),
                           (c.sx(-W2 + 30), c.sy(44, 80), 8)):
            for k in range(n_):
                lx = x + (h(1930, x, k) - 0.5) * 16
                ly = y + k * 4 + (h(1931, x, k) - 0.5) * 4
                lm = c.ell(lx, ly, 2.6, 2.2)
                c.put(lm, IVY["fill"] if k % 3 else IVY["shade"])
                c.put(c.rect(lx, ly + 1, lx + 1, ly + 2), IVY["line"])
    name = "library_ruined" if ruined else "library"
    return c.sprite(name, foot=(8, 4), height=110 if ruined else 170, shadow="box", door=4)


# ---------------------------------------------------------------- 11. the golden record
def golden_record():
    """The Voyager record as a monument: a gold disc on edge in a stone cradle on a plinth, its label etched with
    the pulsar map. Footprint 2 x 1, ~210 px tall."""
    c = Cv(170, 240, 85, 232)
    P = LIME
    block(c, -50, 50, 0, 44, 0, 24, P, shade_w=12, courses_step=8)
    block(c, -42, 42, 10, 34, 24, 32, P, shade_w=10)
    cx, cy = c.sx(0), c.sy(22, 32) - 76
    R = 74
    rim = c.ell(cx + 4, cy + 2, R, R * 0.96)
    disc = c.ell(cx, cy, R, R * 0.96)
    c.put(rim & ~disc, GOLD["dark"])
    c.put(edge(rim) & ~disc, GOLD["line"])
    c.part(disc, GOLD, None, None)
    rr = np.hypot((c.X - cx) / R, (c.Y - cy) / (R * 0.96))
    c.put(disc & (rr > 0.86) & (rr < 0.93) & ((c.X - cx) + (c.Y - cy) < -10), GOLD["hi"])
    c.put(disc & (rr > 0.80) & (rr < 0.88) & ((c.X - cx) + (c.Y - cy) > 30), GOLD["shade"])
    for f in (0.42, 0.58, 0.72):
        c.put(disc & (np.abs(rr - f) < 0.007), GOLD["shade"])
    lab = disc & (rr < 0.30)
    c.put(lab, GOLD["hi"])
    c.put(c.ell(cx, cy, 2.2, 2.2), GOLD["line"])
    px, py = cx - 9, cy + 2
    for k in range(10):
        a = h(2000, k) * 2 * math.pi
        ln = 6 + h(2001, k) * 13
        c.put(c.seg(px, py, px + ln * math.cos(a), py + ln * math.sin(a), 1.0) & lab, GOLD["dark"])
    c.put(c.ell(cx + 10, cy - 11, 2.4, 2.4) & ~c.ell(cx + 10, cy - 11, 1.2, 1.2), GOLD["dark"])
    c.put(c.ell(cx + 16, cy - 11, 2.4, 2.4) & ~c.ell(cx + 16, cy - 11, 1.2, 1.2), GOLD["dark"])
    c.put(edge(disc), GOLD["line"])
    # the stone cradle holding its lower edge
    for s in (-1, 1):
        cr = c.poly([(cx + s * 30, c.sy(22, 32)), (cx + s * 56, c.sy(22, 32)), (cx + s * 64, cy + 34),
                     (cx + s * 50, cy + 28)])
        c.part(cr, P, cr if s > 0 else None, None)
    c.put(c.rect(cx - 30, c.sy(22, 32) - 4, cx + 30, c.sy(22, 32)), P["shade"])
    plaque = c.rect(cx - 20, c.sy(0, 19), cx + 20, c.sy(0, 7))
    c.part(plaque, BRASS, c.X > cx + 14)
    for y in (c.sy(0, 15), c.sy(0, 11)):
        c.put(c.rect(cx - 15, y, cx + 15, y + 1), BRASS["line"])
    return c.sprite("golden_record", foot=(2, 1), height=200, shadow="shear")


# ---------------------------------------------------------------- 12. the world tree
BARK = dict(fill=(206, 182, 162), shade=(178, 152, 134), hi=(224, 204, 186), line=(140, 116, 100))
CROWN = dict(fill=(170, 206, 160), shade=(148, 188, 144), hi=(198, 226, 184), line=(114, 154, 118))
BLOSSOM = [(248, 208, 220), (246, 190, 206), (252, 228, 234)]


def world_tree():
    """A giant broadleaf: buttress roots, a massive trunk forking into the crown, a crown of many lobes (about 5 x 4
    tiles) dotted with pink blossom. Footprint 2 x 2 (the trunk), ~400 px tall."""
    c = Cv(300, 440, 150, 432)
    cx = c.sx(0)
    # roots and trunk
    tr = c.poly([(cx - 66, c.ay), (cx - 40, c.ay - 30), (cx - 32, c.ay - 80), (cx - 30, c.ay - 150), (cx + 30, c.ay - 150),
                 (cx + 34, c.ay - 80), (cx + 44, c.ay - 30), (cx + 70, c.ay)])
    for (dx, sgn) in ((-80, -1), (-30, -1), (34, 1), (84, 1)):
        tr |= c.poly([(cx + dx * 0.35, c.ay - 40), (cx + dx + sgn * 10, c.ay + 1), (cx + dx - sgn * 14, c.ay + 1)])
    for (x0, y0, x1, y1, w) in ((cx - 12, c.ay - 140, cx - 80, c.ay - 214, 20), (cx + 10, c.ay - 140, cx + 78, c.ay - 220, 18),
                                (cx, c.ay - 140, cx + 6, c.ay - 250, 22)):
        tr |= c.seg(x0, y0, x1, y1, w)
    tr &= c.Y <= c.ay + 1
    c.part(tr, BARK, c.X > cx + 12 + (c.ay - c.Y) * 0.03, (c.X > cx - 26) & (c.X < cx - 16))
    for (x, y0, y1) in ((cx - 6, c.ay - 130, c.ay - 80), (cx + 16, c.ay - 104, c.ay - 50), (cx - 20, c.ay - 70, c.ay - 24),
                        (cx + 4, c.ay - 60, c.ay - 20)):
        c.put(c.seg(x, y0, x + 2, y1, 1.0) & tr & ~edge(tr), BARK["line"])
    hollow = c.ell(cx - 4, c.ay - 62, 9, 14)
    c.put(hollow, BARK["line"])
    c.put(hollow & (c.Y > c.ay - 58), (120, 98, 88))
    # the crown: lobes round a big dome
    ccx, ccy = cx, c.ay - 272
    lobes = [(0, 0, 78), (-70, 20, 52), (72, 18, 54), (-36, -58, 50), (34, -62, 52), (0, -92, 40), (-98, -18, 40),
             (100, -14, 40), (-58, 62, 44), (54, 64, 46), (0, 52, 50), (-112, 42, 32), (112, 44, 32), (-70, -82, 30),
             (72, -86, 30)]
    D = c.zeros()
    lob_masks = []
    for i, (dx, dy, r) in enumerate(lobes):
        x = ccx + dx + (h(2100, i) - 0.5) * 8
        y = ccy + dy + (h(2101, i) - 0.5) * 8
        r = r + (h(2102, i) - 0.5) * 8
        m = c.ell(x, y, r, r * 0.92)
        lob_masks.append((m, x, y, r))
        D |= m
    c.put(D, CROWN["fill"])
    glob = (c.X - ccx) * 0.62 + (c.Y - ccy) * 0.78 > 34
    c.put(D & glob, CROWN["shade"])
    # each lobe's own lower-right rim shaded, its upper-left lit: the crown reads as clumps
    order = sorted(range(len(lob_masks)), key=lambda i: lob_masks[i][2])
    for i in order:
        m, x, y, r = lob_masks[i]
        if (x - ccx) * 0.62 + (y - ccy) * 0.78 < 20:
            c.put(m & c.ell(x - r * 0.34, y - r * 0.40, r * 0.34, r * 0.22) & ~glob, CROWN["hi"])
        if y > ccy - 40:
            arc = (np.abs(np.hypot(c.X - x, (c.Y - y) / 0.92) - r * 0.97) < 0.7) & (c.Y > y + r * 0.35) & \
                  (np.abs(c.X - x) < r * 0.6)
            c.put(arc & D & ~edge(D), CROWN["line"] if not glob[int(min(y, c.h - 1)), int(x)] else CROWN["line"])
    for k in range(0):
        ax_ = ccx + (h(2110, k, 1) - 0.5) * 220
        ay_ = ccy + (h(2110, k, 2) - 0.4) * 160
        ar = 8 + h(2110, k, 3) * 6
        arc = D & (np.abs(np.hypot(c.X - ax_, c.Y - ay_) - ar) < 0.6) & (c.Y > ay_ + ar * 0.3)
        c.put(arc & ~edge(D), CROWN["line"] if k % 2 else CROWN["shade"])
    c.put(edge(D), CROWN["line"])
    # blossom
    for i in range(70):
        x = ccx + (h(2120, i, 1) - 0.5) * 250
        y = ccy + (h(2120, i, 2) - 0.5) * 230
        if not (0 <= int(y) < c.h and 0 <= int(x) < c.w) or not D[int(y), int(x)] or edge(D)[int(y), int(x)]:
            continue
        col = BLOSSOM[i % 3]
        bl = c.ell(x, y, 2.2, 2.0) & D & ~edge(D)
        c.put(bl, col)
        c.put(c.rect(x, y, x + 1, y + 1) & D, (228, 160, 176))
    return c.sprite("world_tree", foot=(2, 2), height=400, shadow="shear")


# ---------------------------------------------------------------- 13. ruined towers
GREYSTONE = dict(fill=(222, 218, 222), shade=(202, 198, 206), hi=(236, 234, 238), line=(146, 140, 156),
                 course=(211, 207, 213), dark=(176, 170, 184))


def rubble_pile(c, cx, by, w, n, pal, seed):
    for i in range(n):
        x = cx + (h(seed, i, 1) - 0.5) * w
        y = by - h(seed, i, 2) * 10 * (1 - abs(x - cx) / (w / 2 + 1))
        rx = 4 + h(seed, i, 3) * 6
        ry = rx * (0.55 + 0.2 * h(seed, i, 4))
        st = c.ell(x, y - ry, rx, ry)
        c.part(st, pal, (c.X - x) * 0.7 + (c.Y - y + ry) * 0.7 > rx * 0.3, c.ell(x - rx * 0.35, y - ry * 1.4, rx * 0.4, ry * 0.35))


def ivy_on(c, m, x0, x1, y0, y1, seed, density=0.5):
    """Ivy climbing a wall: leafy blobs in a band, kept on the wall's pixels."""
    for i in range(int((x1 - x0) * (y1 - y0) / 60 * density)):
        x = x0 + h(seed, i, 1) * (x1 - x0)
        y = y0 + h(seed, i, 2) * (y1 - y0)
        f = (y - y0) / max(y1 - y0, 1)
        if h(seed, i, 3) > 0.35 + 0.6 * f:
            continue
        lm = c.ell(x, y, 2.8, 2.4) & m
        c.put(lm, IVY["fill"] if h(seed, i, 4) < 0.6 else IVY["shade"])
        c.put(lm & (c.Y > y + 1) & (c.X > x), IVY["line"])


def ruined_tower(v=0):
    """A broken stone tower: v even, round with a slanting jagged break that shows its inside; v odd, square with
    one corner left standing. Ivy, empty windows, rubble at its foot. Footprint 3 x 3, 220-270 px."""
    P = GREYSTONE
    c = Cv(200, 330, 100, 322)
    cx = c.sx(0)
    if v % 2 == 0:
        r = 46
        by = c.ay - 24
        hb = 250 + int(h(2200, v) * 20)
        jag_b = wob(2201 + v, c.w, 6, 6)
        jag_f = wob(2202 + v, c.w, 5, 8)
        xi = np.clip(c.X.astype(int), 0, c.w - 1)
        top_b = by - hb + (c.X - cx) * 0.55 + jag_b[xi]
        top_f = by - hb + 60 + (c.X - cx) * 0.95 + jag_f[xi]
        body = (c.rect(cx - r, 0, cx + r, by) | (c.ell(cx, by, r, r * K) & (c.Y >= by))) & (c.Y >= top_b)
        c.part(body, P, cyl_shade(c, cx, r), cyl_hi(c, cx, r))
        round_courses(c, body, cx, by, r, 12, P["course"], 0)
        inside = body & (c.Y < top_f + r * K * np.sqrt(np.clip(1 - ((c.X - cx) / r) ** 2, 0, 1)) * 0.0) & \
            (np.abs(c.X - cx) < r - 5)
        c.put(inside, P["dark"])
        c.put(inside & (c.X > cx + 6), P["line"])
        for y in range(int(by - hb), int(by), 14):
            c.put(inside & (np.abs(c.Y - y) < 0.5), P["shade"])
        lip = body & (c.Y >= top_f) & (c.Y < top_f + 3) & (np.abs(c.X - cx) < r - 1)
        c.put(lip, P["hi"])
        c.put(edge(body), P["line"])
        c.put(body & (np.abs(c.Y - top_f) < 0.6) & (np.abs(c.X - cx) < r - 1), P["line"])
        for (x, y, w_, hh) in ((-24, 70, 12, 26), (6, 150, 12, 26), (-14, 210, 10, 20)):
            if c.Y[int(by - y), 0] > top_f[int(by - y), int(cx + x)] + 4:
                window(c, cx + x, by - y, w_, hh)
        door = c.rect(cx - 11, by - 34, cx + 11, by + r * K - 2) | c.ell(cx, by - 34, 11, 11)
        door &= body
        c.put(door, WINDOW["fill"])
        c.put(edge(door), WINDOW["line"])
        ivy_on(c, body, cx - r, cx - r + 34, by - 160, by + 10, 2210 + v, 0.9)
    else:
        w = 86
        by = c.ay - 30
        x0, x1 = cx - w / 2, cx + w / 2
        hb = 240
        xi = np.clip(c.X.astype(int), 0, c.w - 1)
        jag = wob(2220 + v, c.w, 5, 7)
        topy = by - hb + np.clip((c.X - x0) * 1.6, 0, 200) * (c.X > x0 + 22) + jag[xi]
        face = c.rect(x0, 0, x1, by) & (c.Y >= topy)
        c.part(face, P, c.X > x1 - 16)
        courses(c, face, by, 12, P["course"], seed=2221 + v)
        topm = face & (c.Y < topy + 14) & (c.X > x0 + 24)
        c.put(topm & ~edge(face), P["dark"])
        c.put(face & (np.abs(c.Y - topy - 14) < 0.6) & (c.X > x0 + 24), P["line"])
        cap = c.rect(x0, by - hb - 8, x0 + 22, by - hb + 2)
        c.part(cap, P, None, cap)
        for (x, y) in ((x0 + 8, by - 170), (x0 + 50, by - 96), (x0 + 16, by - 60)):
            if face[int(y) - 20, int(x) + 3]:
                window(c, x, y, 11, 24)
        door = c.rect(cx - 12, by - 40, cx + 12, by) | c.ell(cx, by - 40, 12, 12)
        c.put(door & face, WINDOW["fill"])
        c.put(edge(door & face), WINDOW["line"])
        ivy_on(c, face, x1 - 40, x1, by - 120, by, 2230 + v, 0.9)
    rubble_pile(c, cx + 20, c.ay, 120, 14, P, 2240 + v)
    return c.sprite(f"ruined_tower{v}", foot=(3, 3), height=240, shadow="shear")


# ---------------------------------------------------------------- 14. hoodoos and sea stacks
CAPROCK = dict(fill=(222, 214, 210), shade=(200, 192, 192), hi=(236, 232, 228), line=(160, 146, 146))
BAND = (244, 222, 202)


def spire(c, cx, by, hgt, w0, seed, pal=MESAP, cap=None, neck=0.35, lean=0.0, bands=True):
    """A badlands spire: a wavy, necked column of banded rock under a harder cap."""
    n = int(hgt) + 1
    t = np.linspace(0, 1, n)
    prof = (1 - 0.45 * t) * (1 - neck * np.exp(-((t - 0.78) / 0.12) ** 2))
    hl = w0 * prof * (1 + 0.22 * wob(seed, n, 13, 1.0) + 0.08 * wob(seed + 7, n, 5, 1.0))
    hr = w0 * prof * (1 + 0.22 * wob(seed + 1, n, 15, 1.0) + 0.08 * wob(seed + 8, n, 4, 1.0))
    half = (hl + hr) / 2
    off = lean * hgt * t ** 1.5 + wob(seed + 3, n, 40, 3.0)
    yi = np.clip((by - c.Y).astype(int), 0, n - 1)
    inside = (c.Y <= by) & (c.Y >= by - hgt) & (c.X >= cx + off[yi] - hl[yi]) & (c.X <= cx + off[yi] + hr[yi])
    c.part(inside, pal, c.X > cx + off[yi] + half[yi] * 0.3, (c.X < cx + off[yi] - half[yi] * 0.45) &
           (c.X > cx + off[yi] - half[yi] * 0.75))
    if bands:
        for k, y in enumerate(range(int(by - 12), int(by - hgt + 8), -17)):
            yy = y + (h(seed, 40, k) - 0.5) * 6
            tilt = (h(seed, 41, k) - 0.5) * 0.12
            ln = inside & (np.abs(c.Y - yy - (c.X - cx) * tilt) < 0.6) & ~edge(inside)
            ln &= (c.X - cx) * (1 if h(seed, 42, k) < 0.5 else -1) < half[yi] * (0.2 + 0.8 * h(seed, 43, k))
            c.put(ln, pal["dark"])
            band = inside & (c.Y - yy - (c.X - cx) * tilt >= -3) & (c.Y - yy - (c.X - cx) * tilt < -1) & ~edge(inside)
            c.put(band & (c.X <= cx + off[yi] + half[yi] * 0.3) & (k % 2 == 0), BAND)
    if cap:
        cw, ch = cap
        tx = cx + off[-1]
        ty = by - hgt
        cm = c.poly([(tx - cw, ty + ch * 0.3), (tx - cw + 3, ty - ch * 0.6), (tx - cw * 0.2, ty - ch),
                     (tx + cw * 0.6, ty - ch * 0.85), (tx + cw + 2, ty - ch * 0.2), (tx + cw, ty + ch * 0.35)])
        cm &= c.Y <= ty + ch * 0.45
        c.part(cm, CAPROCK, (c.X - tx) * 0.5 + (c.Y - ty) > 2, c.ell(tx - cw * 0.35, ty - ch * 0.75, cw * 0.4, ch * 0.3))
        c.put(cm & (np.abs(c.Y - (ty + ch * 0.2)) < 0.5) & ~edge(cm), CAPROCK["shade"])
    return inside


def hoodoo(v=0):
    """Badlands rock spires (MESA palette, banded, caprocked): v 0 a single 300 px needle, 1 a twin of 190 and 150,
    2 a squat 120 px toadstool, 3 a 240 px stack with a balanced rock. Footprint 1 x 1 to 2 x 1."""
    v = v % 4
    c = Cv(160, 340, 80, 334)
    cx, by = c.sx(0), c.ay
    if v == 0:
        spire(c, cx, by, 290, 24, 2300, cap=(17, 10), neck=0.45, lean=0.03)
        hgt, foot = 300, (1, 1)
    elif v == 1:
        spire(c, cx + 22, by, 150, 20, 2310, cap=(14, 8), neck=0.4, lean=0.06)
        spire(c, cx - 14, by, 190, 24, 2311, cap=(16, 9), neck=0.35, lean=-0.04)
        hgt, foot = 195, (2, 1)
    elif v == 2:
        spire(c, cx, by, 92, 26, 2320, cap=(34, 15), neck=0.55)
        hgt, foot = 120, (1, 1)
    else:
        spire(c, cx, by, 200, 22, 2330, cap=(15, 8), neck=0.4, lean=-0.02)
        b = c.ell(cx - 3, by - 220, 16, 13)
        c.part(b, CAPROCK, (c.X - cx) + (c.Y - (by - 220)) > 2, c.ell(cx - 9, by - 226, 5, 3))
        hgt, foot = 240, (1, 1)
    # a skirt of fallen bits at the foot
    for i in range(5):
        x = cx + (h(2340, v, i) - 0.5) * 60
        st = c.ell(x, by - 2, 3 + h(2341, v, i) * 3, 2.5)
        c.part(st, MESAP, c.X > x, None)
    return c.sprite(f"hoodoo{v}", foot=foot, height=hgt, shadow="shear")


GUANO = (248, 248, 244)
FOAM = mtn.WATER["foam"]


def sea_stack(v=0):
    """A rock pillar in the sea: banded cliff faces, a grassy top, gull streaks, a ring of foam at the waterline.
    v 0 a tall needle (~200 px), 1 a broad table (~120 px), 2 a stack pierced by an arch. Stands on water."""
    v = v % 3
    P = ROCKP
    c = Cv(190, 260, 95, 250)
    cx, by = c.sx(0), c.ay - 8
    w, hgt = [(30, 196), (62, 112), (54, 150)][v]
    n = hgt + 1
    t = np.linspace(0, 1, n)
    wl = w * (1 - 0.18 * t) + wob(2400 + v, n, 18, 4.0)
    wr = w * (1 - 0.22 * t) + wob(2401 + v, n, 18, 4.0)
    yi = np.clip((by - c.Y).astype(int), 0, n - 1)
    body = (c.Y <= by + 6) & (c.Y >= by - hgt) & (c.X >= cx - wl[yi]) & (c.X <= cx + wr[yi])
    tz = by - hgt
    topm = c.ell(cx + (wr[-1] - wl[-1]) / 2, tz, (wl[-1] + wr[-1]) / 2, 10)
    body |= topm
    if v == 2:
        arch = (c.ell(cx + 4, by - 40, 20, 26) | c.rect(cx - 16, by - 40, cx + 24, by + 8)) & (c.Y <= by + 8)
        body &= ~arch
    c.part(body, P, c.X > cx + wr[yi] * 0.35, (c.X < cx - wl[yi] * 0.5) & (c.X > cx - wl[yi] * 0.8))
    for i, x in enumerate(np.linspace(cx - w * 0.6, cx + w * 0.6, 5)):
        xx = x + (h(2402, v, i) - 0.5) * 6
        b0 = by - hgt * h(2403, v, i) * 0.8
        cr = c.seg(xx, b0, xx + (h(2404, v, i) - 0.5) * 4, b0 - 20 - h(2405, v, i) * 30, 1.0) & body & ~edge(body)
        c.put(cr, P["dark"])
        c.put(shift(cr, 1, 0) & body & ~cr & ~edge(body), P["hi"])
    for y in range(int(by - 18), int(tz + 12), -22):
        c.put(body & (np.abs(c.Y - y - (c.X - cx) * 0.08) < 0.6) & ~edge(body), P["dark"])
    if v == 2:
        rim = edge(arch) & ~body & c.ell(cx + 4, by - 40, 22, 28)
        c.put(c.ell(cx + 4, by - 40, 20, 26) & (c.Y <= by + 8) & c.ell(cx + 4, by - 40, 20, 26) & ~arch, P["line"])
    # the grassy top and its overhang
    gtop = topm | (body & (c.Y < tz + 8))
    c.put(gtop, JUNGLE["fill"])
    c.put(gtop & (c.X > cx + wr[-1] * 0.4), JUNGLE["shade"])
    c.put(gtop & c.ell(cx - wl[-1] * 0.3, tz - 3, wl[-1] * 0.4, 3), JUNGLE["hi"])
    for i in range(int(w / 6)):
        x = cx - wl[-1] + 4 + i * 6 + h(2406, v, i) * 3
        c.put(c.rect(x, tz + 6, x + 1.5, tz + 9 + h(2407, v, i) * 6) & body, JUNGLE["shade"])
    c.put(edge(gtop) & (c.Y < tz + 2), JUNGLE["line"])
    for i in range(4):
        x = cx + (h(2408, v, i) - 0.5) * w * 1.2
        y0 = tz + 10 + h(2409, v, i) * 30
        st = c.rect(x, y0, x + 2, y0 + 10 + h(2410, v, i) * 24) & body & ~edge(body)
        c.put(st, GUANO)
    c.put(edge(body) & ~gtop, P["line"])
    # foam where it meets the sea
    fo = c.zeros()
    for k in range(-7, 8):
        x = cx + k * (w + 14) / 7
        fo |= c.ell(x, by + 6 + abs(k) * 0.3, 4 + (k % 2), 3)
    fo &= ~body
    c.put(fo, FOAM)
    c.put(fo & (c.Y > by + 7), mtn.WATER["foam_line"])
    return c.sprite(f"sea_stack{v}", foot=(2, 2) if v else (1, 1), height=hgt, shadow="shear")


# ---------------------------------------------------------------- 15. smoke, a meteorite, an orrery, an obelisk
SMOKE = dict(fill=(234, 230, 238), shade=(212, 206, 220), hi=(246, 244, 250), line=(188, 180, 198))


def smoke_plume(v=0):
    """A volcano's smoke: soft puffs rising from the anchor (the crater), widening and drifting east. v 0 a tall
    column (~330 px), 1 bent over by the wind (~220 px), 2 a thin wisp (~160 px). Flat: no shadow."""
    v = v % 3
    c = Cv(330, 420, 100, 412)
    hgt, drift, w0, w1, n = [(320, 60, 10, 46, 16), (210, 150, 9, 40, 13), (150, 30, 6, 20, 10)][v]
    D = c.zeros()
    puffs = []
    for i in range(n):
        f = i / (n - 1)
        x = c.sx(0) + drift * f ** 1.6 + (h(2500, v, i) - 0.5) * 10 * f
        y = c.ay - 8 - hgt * (f ** (0.9 if v != 1 else 0.7))
        r = w0 + (w1 - w0) * f + (h(2501, v, i) - 0.5) * 6
        m = c.ell(x, y, r, r * 0.86)
        puffs.append((m, x, y, r))
        D |= m
    c.put(D, SMOKE["fill"])
    # the column's own east side in shade: each row against the nearest puff's centre
    xs_ = np.array([p[1] for p in puffs])
    ys_ = np.array([p[2] for p in puffs])
    rs_ = np.array([p[3] for p in puffs])
    rowc = np.interp(c.Y[:, 0], ys_[::-1], xs_[::-1])
    rowr = np.interp(c.Y[:, 0], ys_[::-1], rs_[::-1])
    c.put(D & (c.X > rowc[:, None] + rowr[:, None] * 0.25), SMOKE["shade"])
    for m, x, y, r in puffs[1::3]:
        c.put(m & c.ell(x - r * 0.38, y - r * 0.42, r * 0.34, r * 0.22) & ~(c.X > rowc[:, None]), SMOKE["hi"])
    for m, x, y, r in puffs[2::3]:
        arc = (np.abs(np.hypot(c.X - x, (c.Y - y) / 0.86) - r) < 0.7) & (c.Y > y + r * 0.3) & D & ~edge(D)
        c.put(arc, SMOKE["line"])
    c.put(edge(D), SMOKE["line"])
    top = c.Y < c.ay - hgt * 0.75
    c.img[..., 3] = np.where(D & top, 215, c.img[..., 3])
    return c.sprite(f"smoke_plume{v}", foot=(0, 0), height=0, shadow="flat")


IRON = dict(fill=(156, 150, 170), shade=(132, 126, 148), hi=(188, 184, 204), line=(98, 92, 118))
EARTH = dict(fill=(222, 204, 178), shade=(204, 184, 158), hi=(236, 222, 200), line=(178, 156, 132))


def meteorite():
    """A fallen iron meteorite in its little crater: a pitted, faintly iridescent lump on a ring of thrown-up earth.
    Footprint 2 x 2, ~70 px tall."""
    c = Cv(150, 120, 75, 112)
    cx, by = c.sx(0), c.ay - 30
    ring = c.ell(cx, by, 66, 30)
    c.part(ring, EARTH, None, c.ell(cx - 14, by - 12, 40, 12) & ~c.ell(cx - 6, by - 4, 50, 22))
    pit = c.ell(cx + 2, by + 2, 50, 21)
    c.put(pit, EARTH["shade"])
    c.put(pit & ~c.ell(cx + 10, by + 8, 50, 21), EARTH["line"])
    for i in range(10):
        a = h(2600, i) * 2 * math.pi
        x, y = cx + math.cos(a) * 70, by + math.sin(a) * 33
        st = c.ell(x, y, 3 + h(2601, i) * 2, 2)
        c.part(st, EARTH, c.X > x, None)
    rk = c.zeros()
    for (dx, dy, rx, ry) in ((0, -22, 34, 26), (-18, -14, 20, 16), (20, -12, 20, 16), (-4, -40, 20, 14)):
        rk |= c.ell(cx + dx, by + dy, rx, ry)
    rk &= c.Y <= by + 6
    c.part(rk, IRON, (c.X - cx) * 0.6 + (c.Y - by + 24) * 0.8 > 8, c.ell(cx - 14, by - 44, 10, 6))
    for i in range(9):
        x = cx + (h(2602, i) - 0.5) * 50
        y = by - 6 - h(2603, i) * 40
        if rk[int(y), int(x)]:
            d = c.ell(x, y, 3 + h(2604, i) * 2, 2.4) & rk & ~edge(rk)
            c.put(d, IRON["shade"])
            c.put(d & ~shift(d, 0, -1), IRON["hi"])
    for (x, y, col) in ((cx - 18, by - 38, (196, 210, 236)), (cx - 6, by - 50, (214, 200, 236)),
                        (cx - 24, by - 26, (200, 226, 226))):
        c.put(c.rect(x, y, x + 3, y + 1) | c.rect(x + 1, y - 1, x + 2, y + 2), col)
    return c.sprite("meteorite", foot=(2, 2), height=70, shadow="shear")


PLANETS = [((214, 206, 200), 3.0), ((244, 226, 180), 4.0), ((150, 190, 236), 4.6), ((236, 160, 140), 3.6),
           ((236, 214, 170), 6.0)]


def orrery():
    """A brass orrery on a stone pedestal: a gold sun on its column, planets on arms over elliptical tracks, Saturn
    ringed. Footprint 2 x 2, ~160 px tall."""
    c = Cv(170, 200, 85, 194)
    P = LIME
    cx = c.sx(0)
    block(c, -28, 28, 6, 40, 0, 10, P, shade_w=8)
    ped = c.poly([(cx - 16, c.sy(14, 10)), (cx + 16, c.sy(14, 10)), (cx + 12, c.sy(14, 62)), (cx - 12, c.sy(14, 62))])
    c.part(ped, P, c.X > cx + 8, c.X < cx - 10)
    cap = c.rect(cx - 20, c.sy(14, 68), cx + 20, c.sy(14, 62))
    c.part(cap, P, c.X > cx + 12, cap & (c.Y < c.sy(14, 66)))
    sy0 = c.sy(30, 118)
    col = c.rect(cx - 2, sy0, cx + 2, c.sy(14, 68))
    c.part(col, BRASS, c.X > cx)
    base_g = c.ell(cx, c.sy(14, 70), 14, 6)
    c.part(base_g, BRASS, c.X > cx + 6, None)
    radii = [24, 36, 50, 62, 76]
    angs = [200, 320, 250, 20, 140]
    for i, (rr, ang) in enumerate(zip(radii, angs)):
        trk = c.ell(cx, sy0, rr, rr * K) & ~c.ell(cx, sy0, rr - 1, rr * K - 1)
        c.put(trk & (c.Y < sy0), mix(BRASS["fill"], (236, 232, 226), 0.35))
    for i, (rr, ang) in enumerate(zip(radii, angs)):
        a = math.radians(ang)
        px, py = cx + rr * math.cos(a), sy0 + rr * K * math.sin(a)
        if py < sy0:
            c.put(c.seg(cx, sy0 - 3, px, py - 6, 1.2), BRASS["line"])
            c.put(c.rect(px - 0.5, py - 6, px + 0.5, py), BRASS["line"])
            colr, pr = PLANETS[i]
            pl = c.ell(px, py - 6 - pr, pr, pr)
            c.put(pl, colr)
            c.put(pl & ((c.X - px) + (c.Y - py + 6 + pr) > pr * 0.4), mix(colr, (120, 120, 150), 0.25))
            c.put(edge(pl), mix(colr, (90, 90, 120), 0.5))
            if i == 4:
                rg = c.ell(px, py - 6 - pr, pr * 2.1, pr * 0.7) & ~c.ell(px, py - 6 - pr, pr * 1.5, pr * 0.42)
                c.put(rg & ~(pl & (c.Y < py - 6 - pr)), BRASS["hi"])
    sun = c.ell(cx, sy0 - 12, 12, 12)
    c.part(sun, GOLD, (c.X - cx) * 0.7 + (c.Y - sy0 + 12) * 0.7 > 3, c.ell(cx - 4, sy0 - 16, 4, 3))
    for i, (rr, ang) in enumerate(zip(radii, angs)):
        trk = c.ell(cx, sy0, rr, rr * K) & ~c.ell(cx, sy0, rr - 1, rr * K - 1)
        c.put(trk & (c.Y >= sy0), mix(BRASS["hi"], (236, 232, 226), 0.2))
        a = math.radians(ang)
        px, py = cx + rr * math.cos(a), sy0 + rr * K * math.sin(a)
        if py >= sy0:
            c.put(c.seg(cx, sy0 - 3, px, py - 6, 1.2), BRASS["line"])
            c.put(c.rect(px - 0.5, py - 6, px + 0.5, py), BRASS["line"])
            colr, pr = PLANETS[i]
            pl = c.ell(px, py - 6 - pr, pr, pr)
            c.put(pl, colr)
            c.put(pl & ((c.X - px) + (c.Y - py + 6 + pr) > pr * 0.4), mix(colr, (120, 120, 150), 0.25))
            c.put(edge(pl), mix(colr, (90, 90, 120), 0.5))
            if i == 2:
                mo = c.ell(px + 7, py - 12, 1.6, 1.6)
                c.put(mo, (236, 236, 240))
    return c.sprite("orrery", foot=(2, 2), height=150, shadow="shear")


def obelisk():
    """A memorial obelisk: a stepped base, a tapering shaft, a gilded pyramidion, a bronze plaque at eye level.
    Footprint 2 x 2, ~210 px tall."""
    c = Cv(120, 260, 60, 252)
    P = LIME
    cx = c.sx(0)
    block(c, -40, 40, 0, 64, 0, 8, P, shade_w=10, top_hi="paved", seed=3)
    block(c, -28, 28, 12, 52, 8, 18, P, shade_w=8)
    sb, st = c.sy(22, 18), c.sy(22, 196)
    shaft = c.poly([(cx - 15, sb), (cx + 15, sb), (cx + 10, st), (cx - 10, st)])
    t = np.clip((sb - c.Y) / (sb - st), 0, 1)
    c.part(shaft, P, c.X > cx + 5 - 2 * t, (c.X < cx - 10 + 4 * t) & (c.X > cx - 13 + 3 * t))
    pyr = c.poly([(cx - 10, st), (cx + 10, st), (cx, st - 18)])
    c.part(pyr, GOLD, c.X > cx, None)
    plaque = c.rect(cx - 9, sb - 44, cx + 9, sb - 24)
    c.part(plaque, BRASS, c.X > cx + 5, plaque & (c.Y < sb - 42))
    for y in (sb - 38, sb - 34, sb - 30):
        c.put(c.rect(cx - 6, y, cx + 6 - (y % 3) * 2, y + 1), BRASS["line"])
    star = c.poly(star_pts(cx, sb - 80, 5, 2.2, 5, -math.pi / 2))
    c.put(star & shaft, P["course"])
    c.put(edge(star) & shaft, P["line"])
    return c.sprite("obelisk", foot=(2, 2), height=205, shadow="shear")


# ---------------------------------------------------------------- the catalogue and the sheets
# every landmark is deterministic: cache them (a call returns the same Sprite: treat it as read-only)
for _n in ("castle", "lighthouse", "windmill", "radio_dish", "great_dish", "rocket", "rocket_wreck",
           "standing_stone", "trilithon", "chankillo_tower", "caracol", "library", "golden_record", "world_tree",
           "ruined_tower", "hoodoo", "sea_stack", "smoke_plume", "meteorite", "orrery", "obelisk"):
    globals()[_n] = functools.lru_cache(maxsize=None)(globals()[_n])


def catalog():
    """name -> example Sprites. great_dish is a dict of parts (see its docstring); here its parts are listed."""
    gd = great_dish()
    return {
        "castle": [castle()],
        "lighthouse": [lighthouse()],
        "windmill": [windmill(v) for v in range(2)],
        "radio_dish": [radio_dish(v) for v in range(3)],
        "rail": [rail(v) for v in range(4)],
        "great_dish": [gd[k] for k in gd],
        "rocket": [rocket()],
        "rocket_wreck": [rocket_wreck()],
        "standing_stone": [standing_stone(v) for v in range(3)],
        "trilithon": [trilithon()],
        "chankillo_tower": [chankillo_tower(v) for v in range(13)],
        "caracol": [caracol()],
        "library": [library(), library(ruined=True)],
        "golden_record": [golden_record()],
        "world_tree": [world_tree()],
        "ruined_tower": [ruined_tower(v) for v in range(2)],
        "hoodoo": [hoodoo(v) for v in range(4)],
        "sea_stack": [sea_stack(v) for v in range(3)],
        "smoke_plume": [smoke_plume(v) for v in range(3)],
        "meteorite": [meteorite()],
        "orrery": [orrery()],
        "obelisk": [obelisk()],
    }


SHEETS = [
    ("land_1.png", "grass", lambda: [castle(), lighthouse()], 3),
    ("land_2.png", "grass", lambda: [windmill(0), windmill(1), radio_dish(0), radio_dish(1), radio_dish(2),
                                     rail(0), rail(1), rail(2), rail(3)], 5),
    ("land_4.png", "desert", lambda: [rocket(), rocket_wreck()] + [chankillo_tower(v) for v in range(6)], 4),
    ("land_5.png", "grass", lambda: [standing_stone(v) for v in range(3)] + [trilithon(0)] +
     [standing_stone(v) for v in range(3, 6)], 8),
    ("land_6.png", "grass", lambda: [caracol(), golden_record(), world_tree()], 3),
    ("land_7.png", "sand", lambda: [library(), library(ruined=True)], 2),
    ("land_8.png", "grass", lambda: [ruined_tower(0), ruined_tower(1), orrery(), obelisk(), meteorite()], 5),
    ("land_9.png", "desert", lambda: [hoodoo(v) for v in range(4)], 4),
    ("land_10.png", "water", lambda: [sea_stack(v) for v in range(3)], 3),
    ("land_11.png", "ash", lambda: [smoke_plume(v) for v in range(3)], 3),
]


def main(only=None):
    os.makedirs(OUT, exist_ok=True)
    import time
    if not only or "land_3.png" in only:
        print("land_3.png", compose(great_dish(), os.path.join(OUT, "land_3.png"), "grass"))
    for name, bg, fn, per in SHEETS:
        if only and name not in only:
            continue
        t0 = time.time()
        sps = fn()
        t1 = time.time()
        size = sprite.sheet(sps, os.path.join(OUT, name), bg=bg, per_row=per)
        print(name, size, f"{(t1 - t0) / max(len(sps), 1):.2f}s/sprite")


if __name__ == "__main__":
    main(sys.argv[1:])
