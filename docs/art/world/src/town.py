"""Town kit: buildings and props for the overworld's towns, at the game's scale (a tile is 48 px, Carl is a tile
tall), in the world's 3/4 view: screen y = ground y - height, so facades face south (the viewer) and roofs are seen
from above at a steep angle, like FF6 and Chrono Trigger.

Every function returns a sprite.Sprite (the contract in sprite.py): no ground shadow in the image, light from the
upper left, colours pre-tone.
  Buildings: shadow "box", foot = (w, d) = the walls' true base in tiles (centred on the anchor, running d tiles
  north from it), anchor = the middle of the facade's foot, door = the door's tile column (0 = the west end),
  height = the eaves-to-ridge top of the main roof (a steeple or tower's own top is in extra["top"]).
  Props: "shear" for upright things, "box" for low wide things (foot = their base), "flat" for things on the ground.
Seven regional styles: farm, castle, port, desert, snow, swamp, mine. Every building takes a variant v (int).
"""
import math
import sys

sys.path.insert(0, ".")
import numpy as np
from PIL import Image, ImageDraw

import ow
from ow import h, mix
import sprite
from sprite import Sprite

T = 48
SHADOW = sprite.SHADOW
WHITE = (255, 255, 255)
STYLES = ("farm", "castle", "port", "desert", "snow", "swamp", "mine")


# ================================================================== colour
def dk(c, k=0.88, sat=1.1):
    """c darker by k, a touch more saturated (same hue)."""
    c = np.asarray(c, float)
    m = c.mean()
    c = (m + (c - m) * sat) * k
    return tuple(int(v) for v in np.clip(np.round(c), 0, 255))


def lt(c, k=0.45):
    return mix(c, WHITE, k)


def mat(fill, shade=None, hi=None, line=None, **kw):
    """A material: fill, shade, hi and a 1 px line, all one hue."""
    d = dict(fill=tuple(fill), shade=tuple(shade) if shade else dk(fill, 0.9),
             hi=tuple(hi) if hi else lt(fill, 0.45), line=tuple(line) if line else dk(fill, 0.66, 1.25))
    d.update(kw)
    return d


def pick(seq, *key):
    return seq[int(h(*key) * len(seq)) % len(seq)]


# shared materials
WOOD = mat((214, 190, 162), (196, 170, 142), (232, 214, 190), (146, 120, 100))
DARKWOOD = mat((190, 158, 132), (172, 140, 116), (210, 184, 158), (132, 104, 86))
GREYWOOD = mat((206, 196, 184), (188, 178, 166), (226, 220, 210), (140, 130, 122))
IRON = mat((150, 148, 164), (128, 126, 144), (186, 186, 200), (96, 94, 112))
BRASS = mat((236, 206, 140), (214, 180, 116), (250, 234, 190), (168, 134, 84))
STONE = mat((218, 212, 206), (200, 194, 190), (234, 230, 226), (158, 150, 150))
LSTONE = mat((222, 216, 230), (204, 198, 214), (238, 234, 242), (152, 146, 170))   # lilac grey
GLASS = (172, 198, 226)
GLASS_HI = (212, 230, 244)
GLOW = (250, 234, 180)
DOORWAY = (100, 92, 114)                        # an open doorway's dark (the observatory's door)
LEAFC = mat((176, 206, 162), (156, 190, 146), (200, 226, 188), (116, 152, 118))
FLOWERS = [(244, 176, 190), (246, 226, 150), (252, 250, 246), (206, 186, 236), (246, 190, 150)]
SNOWM = mat((248, 250, 253), (224, 232, 244), (255, 255, 255), (178, 192, 218))
WATERC = mat((186, 213, 234), (170, 199, 226), (226, 239, 248), (150, 182, 212))


# ================================================================== canvas
class Cv:
    """An RGBA canvas with mask helpers. Boxes are half-open: [x0, x1) x [y0, y1)."""

    def __init__(self, w, h_):
        self.W, self.H = int(w), int(h_)
        self.a = np.zeros((self.H, self.W, 4), np.uint8)
        self.Y, self.X = np.mgrid[0:self.H, 0:self.W]

    def put(self, m, c, a=255):
        self.a[m, :3] = c[:3]
        self.a[m, 3] = a

    def tint(self, m, c=SHADOW, a=60):
        """c at alpha a over what is already drawn (a soft shadow on a surface)."""
        m = m & (self.a[..., 3] > 0)
        k = a / 255
        self.a[m, :3] = np.clip(self.a[m, :3] * (1 - k) + np.array(c) * k + 0.5, 0, 255).astype(np.uint8)

    def box(self, x0, y0, x1, y1):
        m = np.zeros((self.H, self.W), bool)
        x0, x1, y0, y1 = int(round(x0)), int(round(x1)), int(round(y0)), int(round(y1))
        m[max(y0, 0):max(y1, 0), max(x0, 0):max(x1, 0)] = True
        return m

    def poly(self, pts):
        im = Image.new("L", (self.W, self.H), 0)
        ImageDraw.Draw(im).polygon([(float(x), float(y)) for x, y in pts], fill=255)
        return np.asarray(im) > 0

    def ell(self, cx, cy, rx, ry):
        return ((self.X + 0.5 - cx) / rx) ** 2 + ((self.Y + 0.5 - cy) / ry) ** 2 <= 1

    def seg(self, x0, y0, x1, y1, w=1):
        im = Image.new("L", (self.W, self.H), 0)
        ImageDraw.Draw(im).line([(x0, y0), (x1, y1)], fill=255, width=w)
        return np.asarray(im) > 0

    def solid(self):
        return self.a[..., 3] > 0


def edge(m):
    return m & ~ow.erode(m)


def top_of(m):
    return m & ~ow.shift(m, 0, 1, False)


def bot_of(m):
    return m & ~ow.shift(m, 0, -1, False)


def left_of(m):
    return m & ~ow.shift(m, 1, 0, False)


def right_of(m):
    return m & ~ow.shift(m, -1, 0, False)


def shape(cv, m, mt, hi=True, sh=True, line=True, shade_from=None):
    """A lit solid: fill, a hi rim up-left inside the outline, a shade rim down-right, the outline.
    shade_from: x from which the solid is in shade (a cylinder's or a box's right side)."""
    cv.put(m, mt["fill"])
    if shade_from is not None:
        cv.put(m & (cv.X >= shade_from), mt["shade"])
    inner = ow.erode(m)
    if hi:
        cv.put(inner & (top_of(inner) | left_of(inner)) & ~(cv.X >= (shade_from if shade_from is not None else 1e9)),
               mt["hi"])
    if sh:
        cv.put(inner & (bot_of(inner) | right_of(inner)), mt["shade"])
    if line:
        cv.put(edge(m), mt["line"])


def finish(cv, ax, ay, foot, height, shadow="box", door=None, name="", extra=None):
    """Crop the canvas to what is drawn (keeping the anchor and footprint inside) and make the Sprite."""
    a = cv.a
    ys, xs = np.nonzero(a[..., 3])
    y0, y1 = int(ys.min()), max(int(ys.max()) + 1, ay + 1)
    x0, x1 = int(xs.min()), int(xs.max()) + 1
    hw = int(foot[0] * T / 2)
    X0, X1 = min(x0, ax - hw), max(x1, ax + hw)          # the image spans the footprint too
    img = np.zeros((y1 - y0, X1 - X0, 4), np.uint8)
    yc = min(y1, a.shape[0])
    img[:yc - y0, x0 - X0:x1 - X0] = a[y0:yc, x0:x1]
    return Sprite(img, ax - X0, ay - y0, tuple(foot), int(height), shadow, door, name, extra or {})


# ================================================================== icons for hanging signs (o: outline)
ICONS = {
    "bed": (["o............",
             "o............",
             "o.ww.........",
             "oowwbbbbbbbbo",
             "oaaaaaaaaaaao",
             "oaaaaaaaaaaao",
             "ooooooooooooo",
             "o...........o"],
            dict(o=(150, 116, 100), w=(252, 250, 246), b=(244, 196, 204), a=(226, 150, 166))),
    "potion": (["...ooo...",
                "...occ...",
                "....o....",
                "...ogo...",
                "..oggho..",
                ".ogllllo.",
                "olllllllo",
                "ollllllho",
                "olllllllo",
                ".olllllo.",
                "..ooooo.."],
               dict(o=(110, 120, 150), c=(214, 180, 140), g=(226, 238, 248), h=(250, 252, 255),
                    l=(232, 132, 156))),
    "sword": (["....o....",
               "...oso...",
               "...oso...",
               "...oso...",
               "...oso...",
               "...oso...",
               "...oso...",
               "...oso...",
               "ooggggoo.",
               ".oogggoo.",
               "....b....",
               "....b....",
               "...ogo..."],
              dict(o=(112, 116, 140), s=(232, 236, 246), g=(232, 196, 120), b=(170, 120, 100))),
    "shield": (["ooooooooooo",
                "oaaaaobbbbo",
                "oaaaaobbbbo",
                "oaaaaobbbbo",
                "oaaaaobbbbo",
                ".oaaaobbbo.",
                ".oaaaobbbo.",
                "..oaaobbo..",
                "...oaobo...",
                "....ooo...."],
               dict(o=(112, 116, 140), a=(150, 176, 222), b=(240, 230, 210))),
    "star": ([".....o.....",
              "....oso....",
              "....oso....",
              "ooooosooooo",
              ".osssssssso",
              "..osssssso.",
              "..osssssso.",
              ".ossooossso",
              ".osoo.oosso",
              "oo.......oo"],
             dict(o=(128, 108, 170), s=(250, 228, 150))),
    "mug": (["..wwwwww...",
             ".wwwwwwww..",
             ".oaaaaaao..",
             ".oaaaaaaooo",
             ".oaaaaaao.o",
             ".oaaaaaao.o",
             ".oaaaaaaooo",
             ".oaaaaaao..",
             ".oooooooo.."],
            dict(o=(150, 116, 100), w=(252, 250, 246), a=(240, 200, 120))),
    "anvil": (["ooooooooo...",
               "oaaaaaaaoooo",
               "oaaaaaaaaaao",
               ".ooaaaaaooo.",
               "...oaaao....",
               "...oaaao....",
               "..oaaaaao...",
               ".ooooooooo.."],
              dict(o=(104, 104, 124), a=(176, 178, 196))),
    "sun": (["....o....",
             ".o..o..o.",
             "..ooooo..",
             "..oyyyo..",
             "ooyyyyyoo",
             "..oyyyo..",
             "..ooooo..",
             ".o..o..o.",
             "....o...."],
            dict(o=(200, 150, 80), y=(250, 222, 140))),
    "sun_big": (["......o......",
                 "..o...o...o..",
                 "...o..o..o...",
                 "....ooooo....",
                 "...oyyyyyo...",
                 "oooyyyhyyyooo",
                 "...oyyyyyo...",
                 "....ooooo....",
                 "...o..o..o...",
                 "..o...o...o..",
                 "......o......"],
                dict(o=(206, 150, 76), y=(250, 220, 132), h=(254, 244, 200))),
    "star_big": ([".....o.....",
                  "....oyo....",
                  "....oyo....",
                  "oooooyooooo",
                  "oyyyyyyyyyo",
                  ".oyyyyyyyo.",
                  "..oyyyyyo..",
                  ".oyyyoyyyo.",
                  ".oyyo.oyyo.",
                  "oyoo...ooyo",
                  "oo.......oo"],
                 dict(o=(206, 150, 76), y=(250, 224, 140))),
    "fish": (["...........",
              "..oooo...oo",
              ".oaaaaoooao",
              "oaeaaaaaao.",
              "oaaaaaaaaao",
              ".oaaaaoooao",
              "..oooo...oo"],
             dict(o=(96, 124, 150), a=(170, 206, 226), e=(60, 70, 90))),
    "book": (["ooooooooooo",
              "oaaaaoaaaao",
              "oawwaoawwao",
              "oaaaaoaaaao",
              "oawwaoawwao",
              "oaaaaoaaaao",
              "ooooooooooo"],
             dict(o=(116, 100, 150), a=(250, 246, 236), w=(170, 160, 196))),
}


def icon(cv, name, cx, cy):
    rows, pal = ICONS[name]
    hh, ww = len(rows), max(len(r) for r in rows)
    x0, y0 = int(round(cx - ww / 2)), int(round(cy - hh / 2))
    for j, r in enumerate(rows):
        for i, ch in enumerate(r):
            if ch != "." and 0 <= y0 + j < cv.H and 0 <= x0 + i < cv.W:
                cv.a[y0 + j, x0 + i, :3] = pal[ch]
                cv.a[y0 + j, x0 + i, 3] = 255


def sign(cv, x, y, name, side=1, board=None, arm=14):
    """A hanging shop sign. (x, y): where its bracket meets the wall; the board (about 20 px) hangs from the arm,
    side=+1 to the right of that point, -1 to the left."""
    board = board or mat((236, 216, 184), line=(150, 120, 98))
    ax1 = x + side * arm
    lo, hi_ = min(x, ax1), max(x, ax1)
    cv.put(cv.box(lo, y, hi_ + 1, y + 2), IRON["line"])
    cv.put(cv.seg(x, y + 7, x + side * 6, y + 1), IRON["line"])
    cx = x + side * (arm - 9 + 11 * 0) if False else (x + side * (arm // 2 + 2))
    rows, _ = ICONS[name]
    bw = max(20, max(len(r) for r in rows) + 7)
    bh = max(17, len(rows) + 7)
    bx0 = int(round(cx - bw / 2))
    by0 = y + 6
    for chx in (bx0 + 3, bx0 + bw - 4):
        cv.put(cv.box(chx, y + 2, chx + 1, by0), IRON["line"])
    b = cv.box(bx0, by0, bx0 + bw, by0 + bh)
    cv.put(b, board["fill"])
    cv.put(cv.box(bx0 + 1, by0 + 1, bx0 + bw - 1, by0 + 2), board["hi"])
    cv.put(cv.box(bx0 + bw - 2, by0 + 2, bx0 + bw - 1, by0 + bh - 1), board["shade"])
    cv.put(edge(b), board["line"])
    icon(cv, name, bx0 + bw / 2, by0 + bh / 2 + 0.5)
    return bx0, by0, bx0 + bw, by0 + bh


# ================================================================== the building engine
class Bld:
    """A building in the world's 3/4 view: screen y = ground y - z. The footprint is w x d tiles; the facade stands
    on the footprint's south edge (porch px further north when there is a porch), wall_h px tall; the roof covers
    the footprint. x0, x1: the walls' span; fy: the facade's foot row (exclusive); yw: the wall's top row."""

    def __init__(self, w, d, wall_h, porch=0, mx=40, top=None, below=16, seed=0, lift=0):
        self.w, self.d, self.wall_h = w, d, wall_h
        self.W, self.D = w * T, d * T
        self.porch = porch
        self.lift = lift
        top = top if top is not None else wall_h + lift + self.D + 120
        self.cv = Cv(self.W + 2 * mx, top + below)
        self.x0, self.x1 = mx, mx + self.W
        self.ay = top
        self.ax = mx + self.W // 2
        self.fy = top - porch
        self.fb = self.fy - lift              # the walls' foot (above the ground on stilts)
        self.yw = self.fb - wall_h
        self.Db = self.D - porch
        self.seed = seed
        self.ridge_z = wall_h + lift
        self.top_y = self.yw
        self.extra = {}

    def col_x(self, c):
        """The centre x of tile column c."""
        return self.x0 + c * T + T // 2

    def done(self, name, door_x=None, shadow="box"):
        door = None if door_x is None else int((door_x - self.x0) // T)
        self.extra.setdefault("top", int(self.ay - self.top_y))
        return finish(self.cv, self.ax, self.ay, (self.w, self.d), self.ridge_z, shadow, door, name, self.extra)


# ------------------------------------------------------------------ walls
def walls(b, mt, kind="plaster", plinth=None, ph=6, x0=None, x1=None, y0=None, y1=None, seed=0, **kw):
    """The facade: a wall of mt from yw to fy, textured by kind, on a plinth."""
    cv = b.cv
    x0 = b.x0 if x0 is None else x0
    x1 = b.x1 if x1 is None else x1
    y0 = b.yw if y0 is None else y0
    y1 = b.fb if y1 is None else y1
    m = cv.box(x0, y0, x1, y1)
    cv.put(m, mt["fill"])
    TEX[kind](b, cv, m, mt, x0, y0, x1, y1, seed, **kw)
    if plinth is not None and ph:
        p = cv.box(x0, y1 - ph, x1, y1)
        cv.put(p, plinth["fill"])
        cv.put(p & (cv.Y == y1 - ph), plinth["hi"])
        for i in range(int((x1 - x0) / 13)):
            jx = x0 + 6 + int(h(seed, 77, i) * (x1 - x0 - 12))
            if h(seed, 78, i) < 0.5:
                cv.put(cv.box(jx, y1 - ph + 1, jx + 1, y1 - 1), plinth["shade"])
        cv.put(p & (cv.Y == y1 - 1), plinth["line"])
    cv.put(m & ((cv.X == x0) | (cv.X == x1 - 1)), mt["line"])
    cv.put(m & (cv.Y == y1 - 1), (plinth or mt)["line"])
    return m


def tex_plaster(b, cv, m, mt, x0, y0, x1, y1, seed, **kw):
    """Plain render, a few faint patches where it has worn."""
    for i in range(int((x1 - x0) * (y1 - y0) / 2600) + 1):
        px = x0 + 6 + int(h(seed, 10, i) * (x1 - x0 - 16))
        py = y0 + 10 + int(h(seed, 11, i) * max(y1 - y0 - 24, 1))
        ln = 3 + int(h(seed, 12, i) * 4)
        cv.put(cv.box(px, py, px + ln, py + 1) & m, mt["shade"])
        if h(seed, 13, i) < 0.5:
            cv.put(cv.box(px + 1, py + 1, px + ln - 1, py + 2) & m, mt["shade"])


def tex_planks(b, cv, m, mt, x0, y0, x1, y1, seed, step=7, **kw):
    """Horizontal clapboard: a seam every step px, a few butt joints."""
    for k, y in enumerate(range(y1 - step, y0, -step)):
        cv.put(m & (cv.Y == y), mt["shade"])
        cv.put(m & (cv.Y == y + 1), mt["hi"]) if kw.get("lap") else None
        if h(seed, 20, k) < 0.6:
            jx = x0 + 8 + int(h(seed, 21, k) * (x1 - x0 - 16))
            cv.put(cv.box(jx, y - step + 1, jx + 1, y) & m, mt["shade"])


def tex_boards(b, cv, m, mt, x0, y0, x1, y1, seed, step=8, **kw):
    """Vertical boards: a seam every step px, a few boards a shade lighter, knots."""
    for k, x in enumerate(range(x0 + step, x1 - 1, step)):
        cv.put(m & (cv.X == x), mt["shade"])
        if h(seed, 30, k) < 0.25:
            cv.put(m & (cv.X > x) & (cv.X < x + step) & (cv.Y > y0 + 2), mt.get("fill2", mt["hi"]))
        if h(seed, 31, k) < 0.3:
            ky = y0 + 10 + int(h(seed, 32, k) * max(y1 - y0 - 20, 1))
            cv.put(cv.box(x + 3, ky, x + 5, ky + 1) & m, mt["shade"])


def tex_timber(b, cv, m, mt, x0, y0, x1, y1, seed, beam=None, floors=(), braces=(), posts=None, **kw):
    """Timber frame over plaster: sill, top plate, posts at the tile lines and corners, floor beams, braces in
    the empty panels (braces: list of (x0, x1, y0, y1, kind) panels)."""
    tex_plaster(b, cv, m, mt, x0, y0, x1, y1, seed)
    bm = beam or DARKWOOD
    ph = kw.get("ph", 6)
    sill = y1 - ph - 4
    rails = [(sill, 4), (y0 + 3, 4)] + [(fy, 5) for fy in floors]
    for (bx0, bx1, by0, by1, k) in braces:
        if k == "x" or k == "/":
            cv.put(cv.seg(bx0 + 1, by1 - 1, bx1 - 2, by0, 3) & m, bm["fill"])
        if k == "x" or k == "\\":
            cv.put(cv.seg(bx0 + 1, by0, bx1 - 2, by1 - 1, 3) & m, bm["fill"])
        if k == "v":
            mx_ = (bx0 + bx1) // 2
            cv.put(cv.seg(bx0 + 1, by0, mx_, by1 - 1, 3) & m, bm["fill"])
            cv.put(cv.seg(mx_, by1 - 1, bx1 - 2, by0, 3) & m, bm["fill"])
    for (ry, rh) in rails:
        cv.put(cv.box(x0, ry, x1, ry + rh) & m, bm["fill"])
        cv.put(cv.box(x0, ry + rh - 1, x1, ry + rh) & m, bm["shade"])
    for px in (posts if posts is not None else []):
        cv.put(cv.box(px - 2, y0, px + 2, sill) & m, bm["fill"])
        cv.put(cv.box(px + 1, y0, px + 2, sill) & m, bm["shade"])
    cv.put(cv.box(x0, y0, x0 + 4, sill + 4) & m, bm["fill"])
    cv.put(cv.box(x1 - 4, y0, x1, sill + 4) & m, bm["fill"])
    cv.put(cv.box(x1 - 2, y0, x1, sill + 4) & m, bm["shade"])


def tex_stone(b, cv, m, mt, x0, y0, x1, y1, seed, course=10, block=(16, 30), quoins=True, **kw):
    """Coursed stone: a joint line per course, staggered joints, a few blocks lighter or darker, corner quoins."""
    y = y1
    k = 0
    while y > y0 + 2:
        ya = max(y - course, y0)
        cv.put(m & (cv.Y == ya), mt["shade"])
        x = x0 + int(h(seed, 40, k) * block[0])
        j = 0
        while x < x1:
            wdt = block[0] + int(h(seed, 41, k, j) * (block[1] - block[0]))
            r = h(seed, 42, k, j)
            if r < 0.14:
                cv.put(cv.box(x + 1, ya + 1, x + wdt, y) & m, mt["hi"])
            elif r > 0.9:
                cv.put(cv.box(x + 1, ya + 1, x + wdt, y) & m, mt["shade"])
            cv.put(cv.box(x, ya + 1, x + 1, y) & m, mt["shade"])
            x += wdt
            j += 1
        y = ya
        k += 1
    if quoins:
        for k, y in enumerate(range(y1 - course, y0 - course, -course)):
            ln = 12 if k % 2 else 7
            for (qa, qb) in ((x0, x0 + ln), (x1 - ln, x1)):
                q = cv.box(qa, max(y, y0), qb, y + course) & m
                cv.put(q, mt["hi"])
                cv.put(q & (cv.Y == y + course - 1), mt["shade"])
                cv.put(q & ((cv.X == qb - 1) & (qa == x0) | (cv.X == qa) & (qb == x1)), mt["shade"])


def tex_brick(b, cv, m, mt, x0, y0, x1, y1, seed, course=6, brick=14, **kw):
    """Brick: faint coursing everywhere, the joints drawn only in patches so it stays quiet."""
    for k, y in enumerate(range(y1 - course, y0, -course)):
        off = (k % 2) * (brick // 2)
        band = cv.box(x0, y, x1, y + 1) & m
        cv.put(band, mt["shade"])
        for x in range(x0 + off, x1, brick):
            if h(seed, 50, k, x // brick) < 0.55:
                cv.put(cv.box(x, y + 1, x + 1, y + course) & m, mt["shade"])
            if h(seed, 51, k, x // brick) < 0.07:
                cv.put(cv.box(x + 1, y + 1, x + brick, y + course) & m, mt["hi"])
            elif h(seed, 52, k, x // brick) < 0.06:
                cv.put(cv.box(x + 1, y + 1, x + brick, y + course) & m, mt["shade"])


def tex_logs(b, cv, m, mt, x0, y0, x1, y1, seed, log=10, ends=None, **kw):
    """Stacked logs: a light top, a shaded underside, the joint, and round log ends past both corners."""
    for k, y in enumerate(range(y1 - log, y0 - log, -log)):
        ya = max(y, y0)
        cv.put(cv.box(x0, ya, x1, ya + 1) & m, mt["hi"])
        cv.put(cv.box(x0, y + log - 3, x1, y + log - 1) & m, mt["shade"])
        cv.put(cv.box(x0, y + log - 1, x1, y + log) & m, mt["line"])
        for i in range(2):
            if h(seed, 60, k, i) < 0.45:
                kx = x0 + 10 + int(h(seed, 61, k, i) * (x1 - x0 - 20))
                cv.put(cv.box(kx, y + 4, kx + 3, y + 5) & m, mt["shade"])
        if ends is not None and y >= y0:
            for ex in (x0 - 3, x1 + 3):
                e = cv.ell(ex, y + log / 2, log / 2 + 0.5, log / 2 + 0.5)
                cv.put(e, ends["fill"])
                cv.put(e & cv.ell(ex - 1, y + log / 2 - 1, 2.2, 2.2), ends["hi"])
                cv.put(edge(e), ends["line"])


def tex_adobe(b, cv, m, mt, x0, y0, x1, y1, seed, **kw):
    """Smooth adobe: a few cracks and worn patches."""
    tex_plaster(b, cv, m, mt, x0, y0, x1, y1, seed)
    for i in range(2):
        cx = x0 + 12 + int(h(seed, 70, i) * (x1 - x0 - 24))
        cy = y0 + 14 + int(h(seed, 71, i) * max(y1 - y0 - 30, 1))
        pts = [(cx, cy), (cx + 2, cy + 3), (cx + 1, cy + 6), (cx + 3, cy + 9)]
        for (a, c) in zip(pts, pts[1:]):
            cv.put(cv.seg(a[0], a[1], c[0], c[1]) & m, mt["shade"])


def tex_none(b, cv, m, mt, *a, **kw):
    pass


TEX = dict(plaster=tex_plaster, planks=tex_planks, boards=tex_boards, timber=tex_timber, stone=tex_stone,
           brick=tex_brick, logs=tex_logs, adobe=tex_adobe, none=tex_none)


def eave_shadow(b, y, x0=None, x1=None, n=4, a=56):
    """The soft shadow an overhang casts on the wall below it."""
    x0 = b.x0 if x0 is None else x0
    x1 = b.x1 if x1 is None else x1
    b.cv.tint(b.cv.box(x0, y, x1, y + n), SHADOW, a)


# ------------------------------------------------------------------ openings
def door(b, cx, dw=32, dh=44, kind="plank", col=None, trim=None, step=True, fy=None, knob=True):
    """A door standing on the facade's foot. kind: plank | arch | double | panel | open | arch_open."""
    cv = b.cv
    col = col or DARKWOOD
    trim = trim or WOOD
    fy = b.fb if fy is None else fy
    x0 = int(round(cx - dw / 2))
    x1 = x0 + dw
    y1, y0 = fy, fy - dh
    arch = kind in ("arch", "arch_open", "double_arch")
    def opening(a, bx0, bx1, by0):
        m = cv.box(bx0, by0, bx1, y1)
        if a:
            r = (bx1 - bx0) / 2
            m = (cv.box(bx0, by0 + r, bx1, y1)) | (cv.ell((bx0 + bx1) / 2, by0 + r, r, r) & (cv.Y < by0 + r))
        return m
    fr = opening(arch, x0 - 3, x1 + 3, y0 - 3)
    cv.put(fr, trim["fill"])
    cv.put(fr & top_of(fr) | fr & left_of(fr), trim["hi"])
    cv.put(edge(fr), trim["line"])
    leaf = opening(arch, x0, x1, y0)
    if kind in ("open", "arch_open"):
        cv.put(leaf, DOORWAY)
        cv.put(leaf & (cv.Y >= y1 - 6), mix(DOORWAY, (140, 130, 150), 0.5))
        cv.put(edge(leaf) & ~(cv.Y >= y1 - 1), trim["line"])
    else:
        cv.put(leaf, col["fill"])
        if kind in ("plank", "arch"):
            for x in range(x0 + dw // 4, x1 - 2, max(dw // 4, 5)):
                cv.put(leaf & (cv.X == x), col["shade"])
            cv.put(leaf & (cv.Y == y0 + (dh // 3 if not arch else dh // 2)), col["shade"])
            cv.put(leaf & (cv.Y == y1 - 8), col["shade"])
        elif kind in ("double", "double_arch"):
            cv.put(leaf & (cv.X == (x0 + x1) // 2), col["line"])
            for (px0, px1) in ((x0 + 3, (x0 + x1) // 2 - 3), ((x0 + x1) // 2 + 3, x1 - 3)):
                for (py0, py1) in ((y0 + (dw // 2 if arch else 4), y0 + dh // 2 - 2), (y0 + dh // 2 + 2, y1 - 5)):
                    p = cv.box(px0, py0, px1, py1) & leaf
                    cv.put(edge(p), col["shade"])
        elif kind == "panel":
            for (py0, py1) in ((y0 + 4, y0 + dh // 2 - 2), (y0 + dh // 2 + 2, y1 - 5)):
                p = cv.box(x0 + 4, py0, x1 - 4, py1)
                cv.put(edge(p), col["shade"])
                cv.put(p & top_of(p) & ~edge(p), col["hi"]) if False else None
        cv.put(leaf & left_of(leaf) & ~(cv.Y < y0 + 2), col["hi"])
        cv.put(edge(leaf), col["line"])
        if knob:
            kx = x1 - 6 if kind not in ("double", "double_arch") else (x0 + x1) // 2 + 3
            ky = y0 + int(dh * 0.56)
            cv.put(cv.box(kx, ky, kx + 2, ky + 2), BRASS["fill"])
            cv.put(cv.box(kx + 1, ky + 1, kx + 2, ky + 2), BRASS["line"])
            if kind in ("double", "double_arch"):
                cv.put(cv.box(kx - 6, ky, kx - 4, ky + 2), BRASS["fill"])
    if step:
        s = cv.box(x0 - 5, y1 - 2, x1 + 5, y1 + 4)
        cv.put(s, STONE["fill"])
        cv.put(s & (cv.Y <= y1 - 1), STONE["hi"])
        cv.put(s & (cv.Y >= y1 + 2), STONE["shade"])
        cv.put(edge(s) & (cv.Y >= y1), STONE["line"])
        cv.put(edge(s) & ((cv.X == x0 - 5) | (cv.X == x1 + 4)), STONE["line"])
    return x0, y0, x1, y1


def window(b, cx, cy, ww=16, wh=18, kind="cross", trim=None, shutters=None, flowers=None, sill=True, seed=0,
           lit=False):
    """A window centred on (cx, cy). kind: cross | four | arch | round | tall | plain | slit.
    shutters: a material, or None. flowers: True for a flower box."""
    cv = b.cv
    trim = trim or mat((248, 244, 236), line=(170, 160, 150))
    x0, y0 = int(round(cx - ww / 2)), int(round(cy - wh / 2))
    x1, y1 = x0 + ww, y0 + wh
    if kind == "round":
        r = ww / 2
        fr = cv.ell(cx, cy, r + 2, r + 2)
        gl = cv.ell(cx, cy, r, r)
    elif kind in ("arch", "tall"):
        r = ww / 2
        fr = cv.box(x0 - 2, y0 + r, x1 + 2, y1 + 2) | (cv.ell(cx, y0 + r, r + 2, r + 2) & (cv.Y < y0 + r))
        gl = cv.box(x0, y0 + r, x1, y1) | (cv.ell(cx, y0 + r, r, r) & (cv.Y < y0 + r))
    else:
        fr = cv.box(x0 - 2, y0 - 2, x1 + 2, y1 + 2)
        gl = cv.box(x0, y0, x1, y1)
    if shutters is not None and kind not in ("round",):
        sw = max(ww // 2 - 1, 6)
        for (sx0, sx1) in ((x0 - 2 - sw, x0 - 2), (x1 + 2, x1 + 2 + sw)):
            s = cv.box(sx0, y0 - 2, sx1, y1 + 2)
            cv.put(s, shutters["fill"])
            for yy in range(y0 + 1, y1 + 1, 4):
                cv.put(s & (cv.Y == yy) & (cv.X > sx0) & (cv.X < sx1 - 1), shutters["shade"])
            cv.put(edge(s), shutters["line"])
    cv.put(fr, trim["fill"])
    cv.put(edge(fr), trim["line"])
    cv.put(gl, GLOW if lit else GLASS)
    if not lit:
        streak = gl & ((cv.X - x0) + (cv.Y - y0) < min(ww, wh) * 0.55) & ((cv.X - x0) + (cv.Y - y0) > 2)
        cv.put(streak, GLASS_HI)
        cv.put(gl & ((cv.X - x0) + (cv.Y - y0) >= min(ww, wh) * 0.55 + 3) &
               ((cv.X - x0) + (cv.Y - y0) < min(ww, wh) * 0.55 + 5), GLASS_HI)
    if kind in ("cross", "four", "tall", "arch"):
        cv.put(gl & (np.abs(cv.X + 0.5 - cx) < 1), trim["fill"])
    if kind in ("cross", "four"):
        cv.put(gl & (cv.Y == (y0 + y1) // 2), trim["fill"])
    if kind == "tall":
        cv.put(gl & (cv.Y == y0 + int(wh * 0.55)), trim["fill"])
    if kind == "round":
        cv.put(gl & ((np.abs(cv.X + 0.5 - cx) < 1) | (np.abs(cv.Y + 0.5 - cy) < 1)), trim["fill"])
    cv.put(gl & top_of(gl), dk(GLASS, 0.86))
    if sill and kind not in ("round",):
        s = cv.box(x0 - 3, y1 + 2, x1 + 3, y1 + 4)
        cv.put(s, trim["fill"])
        cv.put(s & (cv.Y == y1 + 3), trim["line"])
        cv.put(s & ((cv.X == x0 - 3) | (cv.X == x1 + 2)), trim["line"])
    if flowers:
        fb = cv.box(x0 - 3, y1 + 4, x1 + 3, y1 + 9)
        cv.put(fb, WOOD["fill"])
        cv.put(fb & (cv.Y == y1 + 4), WOOD["hi"])
        cv.put(edge(fb) & (cv.Y > y1 + 4), WOOD["line"])
        for i, x in enumerate(range(x0 - 2, x1 + 2, 3)):
            yy = y1 + 1 + int(h(seed, 90, i) * 2)
            cv.put(cv.box(x, yy + 1, x + 2, y1 + 4), LEAFC["shade"])
            c = flowers if isinstance(flowers, tuple) else pick(FLOWERS, seed, 91, i % 2)
            cv.put(cv.box(x, yy, x + 2, yy + 1), c)
            if h(seed, 92, i) < 0.5:
                cv.put(cv.box(x + 1, yy - 1, x + 2, yy), c)
    return x0, y0, x1, y1


# ------------------------------------------------------------------ roofs
def roof_rows(cv, m, mt, kind, x0, y_bot, y_top, seed, vertical=False, x_eave=None):
    """Courses on a roof slope. Horizontal courses run up from the eave at y_bot; vertical=True: courses parallel
    to a side eave at x_eave (front-gable slopes)."""
    if kind == "flat":
        return
    if kind == "tin":
        if vertical:
            for y in range(y_top, y_bot):
                if (y - y_top) % 4 == 0:
                    cv.put(m & (cv.Y == y), mt["hi"])
                elif (y - y_top) % 4 == 2:
                    cv.put(m & (cv.Y == y), mt["shade"])
        else:
            for x in range(cv.W):
                if (x - x0) % 4 == 0:
                    cv.put(m & (cv.X == x), mt["hi"])
                elif (x - x0) % 4 == 2:
                    cv.put(m & (cv.X == x), mt["shade"])
            for k, y in enumerate(range(y_bot - 30, y_top, -34)):
                cv.put(m & (cv.Y == y), mt["line"])
                cv.put(m & (cv.Y == y + 1), mt["hi"])
        for i in range(3):
            rx = x0 + 10 + int(h(seed, 130, i) * 200)
            ry = y_top + 8 + int(h(seed, 131, i) * max(y_bot - y_top - 16, 1))
            rust = cv.ell(rx, ry, 5 + h(seed, 132, i) * 6, 3 + h(seed, 133, i) * 3) & m
            cv.put(rust, mt.get("rust", (226, 178, 150)))
        return
    step = {"tile": 7, "slate": 6, "shingle": 6, "thatch": 9, "reed": 8}.get(kind, 7)
    if not vertical:
        for k, y in enumerate(range(y_bot - step, y_top, -step)):
            if kind == "thatch" or kind == "reed":
                wav = (np.sin((cv.X + h(seed, 100, k) * 40) / 5.0) * 1.2).round().astype(int)
                cv.put(m & (cv.Y == y + wav), mt["shade"])
                for i in range(int(cv.W / 9)):
                    sx = int(h(seed, 101, k, i) * cv.W)
                    if h(seed, 102, k, i) < 0.55:
                        cv.put(m & (cv.X == sx) & (cv.Y > y - step + 2) & (cv.Y < y - 1), mt["shade"])
            else:
                cv.put(m & (cv.Y == y), mt["hi"])
                cv.put(m & (cv.Y == y + 1), mt["shade"]) if kind == "slate" else None
                jw = {"tile": 9, "slate": 11, "shingle": 8}[kind]
                off = (k % 2) * (jw // 2)
                for x in range(x0 + off, cv.W, jw):
                    if h(seed, 103, k, x // jw) < (0.35 if kind == "tile" else 0.5):
                        cv.put(m & (cv.X == x) & (cv.Y > y - step + 1) & (cv.Y < y), mt["shade"])
    else:
        xe = x_eave
        sgn = 1 if xe < x0 else -1          # the courses step from the eave toward the ridge
        for k in range(1, 40):
            x = xe + sgn * k * step
            if not (m & (cv.X == x)).any():
                if k > 3:
                    break
                continue
            if kind == "thatch" or kind == "reed":
                cv.put(m & (cv.X == x), mt["shade"])
            else:
                cv.put(m & (cv.X == x), mt["hi"])
                jh = 10
                for y in range(0, cv.H, jh):
                    if h(seed, 104, k, y // jh) < 0.35:
                        cv.put(m & (cv.Y == y + (k % 2) * 5) & (cv.X > min(x, x - sgn * step)) &
                               (cv.X < max(x, x - sgn * step)), mt["shade"])


def roof_patches(cv, m, mt, kind, seed, n=None):
    """A few tiles a shade off, or a little moss on thatch: so no two roofs are stamped."""
    ys, xs = np.nonzero(ow.erode(m, 3))
    if len(ys) == 0:
        return
    n = n if n is not None else 2 + int(h(seed, 120) * 3)
    for i in range(n):
        j = int(h(seed, 121, i) * len(ys))
        x, y = xs[j], ys[j]
        if kind in ("thatch", "reed"):
            c = mix(mt["fill"], (178, 200, 150), 0.45)
            p = cv.ell(x, y, 4 + h(seed, 122, i) * 4, 2 + h(seed, 123, i) * 1.5) & m
            cv.put(p, c)
            cv.put(bot_of(p), mix(mt["shade"], (150, 176, 130), 0.4))
        elif kind in ("tile", "slate", "shingle"):
            wd = {"tile": 9, "slate": 11, "shingle": 8}[kind]
            c = mix(mt["fill"], mt["hi"] if h(seed, 124, i) < 0.5 else mt["shade"], 0.6)
            p = cv.box(x, y, x + wd - 1, y + 5) & m & ~(cv.Y % 7 == 0)
            cv.put(p, c)


def eave_edge(cv, m, mt, kind, y_e, x0, x1, seed):
    """The front edge of a roof slope: its thickness, scalloped tile ends, or a ragged thatch fringe."""
    band = m & (cv.Y >= y_e - 3) & (cv.Y < y_e)
    if kind in ("thatch", "reed"):
        cv.put(band, mt["fill"])
        for x in range(int(x0), int(x1)):
            d = int(h(seed, 110, x // 2) * 2.2)
            cv.put(cv.box(x, y_e - 1, x + 1, y_e + d), mt["shade"])
            cv.put(cv.box(x, y_e + d, x + 1, y_e + d + 1), mt["line"])
        cv.put(m & (cv.Y == y_e - 4), mt["hi"])
    elif kind == "tile":
        cv.put(band, mt["shade"])
        for x in range(int(x0), int(x1)):
            p = (x - int(x0)) % 7
            bump = 1 if p in (2, 3, 4) else 0
            cv.put(cv.box(x, y_e - 3, x + 1, y_e + bump), mt["fill"] if p in (1, 2, 3) else mt["shade"])
            cv.put(cv.box(x, y_e + bump, x + 1, y_e + bump + 1), mt["line"])
            if p == 0:
                cv.put(cv.box(x, y_e - 3, x + 1, y_e + 1), mt["line"])
    else:
        cv.put(band, mt["shade"])
        cv.put(m & (cv.Y == y_e - 3), mt["hi"])
        cv.put(cv.box(x0, y_e - 1, x1, y_e), mt["line"])


def roof_gable(b, mt, kind="tile", rise=40, oh=6, drop=4, hip=False, seed=0, ends=True):
    """A roof whose ridge runs east-west: the front slope faces the viewer, the back slope shows as a lit strip
    above the ridge (when the roof is not too steep). hip=True: hipped ends (west lit, east shaded)."""
    cv = b.cv
    X0, X1 = b.x0 - oh, b.x1 + oh
    yef = b.yw + drop
    yr = int(round(b.yw - b.Db / 2 - rise))
    yeb = b.yw - b.Db - drop + 2
    b.ridge_z = b.lift + b.wall_h + rise
    b.top_y = min(yr, yeb)
    b.roof = dict(X0=X0, X1=X1, yef=yef, yr=yr, yeb=yeb, kind="gable", rise=rise)
    if hip:
        inset = min(b.Db / 2 + oh, (X1 - X0) / 2 - 2)
        RL, RR = (X0 + inset, yr), (X1 - inset, yr)
        back = cv.poly([(X0, yeb), (X1, yeb), RR, RL]) & (cv.Y < yr) if yeb < yr else None
        left = cv.poly([(X0, yef), RL, (X0, yeb if yeb < yr else yr)])
        right = cv.poly([(X1, yef), RR, (X1, yeb if yeb < yr else yr)])
        front = cv.poly([(X0, yef), (X1, yef), RR, RL])
        if back is not None:
            cv.put(back, mt["hi"])
            cv.put(edge(back), mt["line"])
        cv.put(left, mt["hi"])
        roof_rows(cv, left, dict(mt, hi=lt(mt["hi"], 0.3), shade=mt["fill"]), kind, X0, yef, yeb, seed + 5,
                  vertical=True, x_eave=X0 - 1)
        cv.put(edge(left), mt["line"])
        cv.put(right, mt["shade"])
        roof_rows(cv, right, dict(mt, hi=mt["fill"], shade=dk(mt["shade"], 0.95)), kind, X0, yef, yeb, seed + 6,
                  vertical=True, x_eave=X1 + 1)
        cv.put(edge(right), mt["line"])
        cv.put(front, mt["fill"])
        roof_patches(cv, front, mt, kind, seed)
        roof_rows(cv, front, mt, kind, X0, yef, yr, seed)
        eave_edge(cv, front | left | right, mt, kind, yef, X0, X1, seed)
        cv.put(edge(front) & (cv.Y < yef - 1), mt["line"])
        cv.put(cv.seg(RL[0], RL[1], RR[0], RR[1]), mt["line"])
        m_all = front | left | right | (back if back is not None else False)
    else:
        front = cv.box(X0, yr, X1, yef)
        if yeb < yr:
            back = cv.box(X0, yeb, X1, yr + 1)
            cv.put(back, mt["hi"])
            if kind in ("thatch", "reed"):
                roof_rows(cv, back, dict(mt, shade=mt["fill"]), kind, X0, yr, yeb, seed + 3)
            cv.put(edge(back), mt["line"])
        cv.put(front, mt["fill"])
        roof_patches(cv, front, mt, kind, seed)
        roof_rows(cv, front, mt, kind, X0, yef, yr, seed)
        eave_edge(cv, front, mt, kind, yef, X0, X1, seed)
        if ends:
            # the bargeboards at the gable ends: a lit west end, a shaded east end
            cv.put(front & (cv.X <= X0 + 2), mt["hi"])
            cv.put(front & (cv.X >= X1 - 3), mt["shade"])
        cv.put(edge(front), mt["line"])
        cv.put(cv.box(X0, yr, X1, yr + 2), mt["line"] if kind not in ("thatch", "reed") else mt["shade"])
        if kind in ("thatch", "reed"):
            # a thatch ridge: a capping roll with a zigzag
            cap = cv.box(X0 + 2, yr - 3, X1 - 2, yr + 4)
            cv.put(cap, mt["shade"])
            cv.put(cap & (cv.Y == yr - 3), mt["fill"])
            zz = cap & (((cv.X // 3) % 2 == 0) & (cv.Y == yr + 3) | ((cv.X // 3) % 2 == 1) & (cv.Y == yr + 2))
            cv.put(zz, mt["line"])
            cv.put(edge(cap), mt["line"])
        m_all = front | (back if yeb < yr else False)
    b.roof_mask = m_all
    return m_all


def roof_front_gable(b, mt, kind="tile", rise=56, oh=6, seed=0, gable_mat=None, gable_kind="boards", barge=None):
    """A roof whose ridge runs north-south: the gable faces the viewer, the west slope lit, the east one shaded."""
    cv = b.cv
    cx = (b.x0 + b.x1) / 2
    hw = b.W / 2
    A = (cx, b.yw - rise)
    s = rise / hw
    EL = (b.x0 - oh, b.yw + oh * s)
    ER = (b.x1 + oh, b.yw + oh * s)
    Dd = b.Db + 4
    b.ridge_z = b.lift + b.wall_h + rise
    b.top_y = A[1] - Dd
    b.roof = dict(kind="front", A=A, EL=EL, ER=ER, Dd=Dd, rise=rise)
    # the gable wall
    g = cv.poly([(b.x0, b.yw + 1), (cx, A[1] + 2), (b.x1 - 1, b.yw + 1)])
    gm = gable_mat or WOOD
    cv.put(g, gm["fill"])
    if gable_kind == "boards":
        for x in range(b.x0 + 6, b.x1, 7):
            cv.put(g & (cv.X == x), gm["shade"])
    elif gable_kind == "planks":
        for y in range(b.yw - 6, int(A[1]), -6):
            cv.put(g & (cv.Y == y), gm["shade"])
    left = cv.poly([EL, A, (A[0], A[1] - Dd), (EL[0], EL[1] - Dd)])
    right = cv.poly([A, ER, (ER[0], ER[1] - Dd), (A[0], A[1] - Dd)])
    cv.put(left, mt["hi"] if kind != "tin" else mt["fill"])
    roof_rows(cv, left, dict(mt, hi=lt(mt["hi"], 0.3), shade=mt["fill"]), kind, cx, EL[1], A[1] - Dd, seed,
              vertical=True, x_eave=EL[0] - 1)
    cv.put(right, mt["shade"])
    roof_rows(cv, right, dict(mt, hi=mt["fill"], shade=dk(mt["shade"], 0.94)), kind, cx, ER[1], A[1] - Dd,
              seed + 1, vertical=True, x_eave=ER[0] + 1)
    cv.put(edge(left), mt["line"])
    cv.put(edge(right), mt["line"])
    # bargeboards along the gable's front edge
    bg = barge or WOOD
    bb = cv.seg(EL[0], EL[1], A[0], A[1], 4) | cv.seg(A[0], A[1], ER[0], ER[1], 4)
    bb = bb | cv.seg(EL[0], EL[1] + 1, A[0], A[1] + 1, 4) | cv.seg(A[0], A[1] + 1, ER[0], ER[1] + 1, 4)
    cv.put(bb, bg["fill"])
    cv.put(bb & (cv.X > cx), bg["shade"])
    cv.put(edge(bb), bg["line"])
    b.gable = g
    b.roof_mask = left | right | bb
    return g


def roof_flat(b, mt, parapet=6, seed=0, rim=None):
    """A flat roof behind a parapet: the parapet's face continues the facade; the roof's surface shows above it."""
    cv = b.cv
    rim = rim or mt
    top = b.yw - b.Db
    surf = cv.box(b.x0, top, b.x1, b.yw)
    cv.put(surf, mt["hi"])
    for i in range(3):
        px = b.x0 + 10 + int(h(seed, 140, i) * (b.W - 30))
        py = top + 10 + int(h(seed, 141, i) * max(b.Db - 24, 1))
        cv.put(cv.box(px, py, px + 6, py + 1), mt["fill"])
    # the back parapet's inner face, the side parapets' tops
    cv.put(cv.box(b.x0, top - parapet, b.x1, top + 2), rim["fill"])
    cv.put(cv.box(b.x0, top - parapet, b.x1, top - parapet + 2), rim["hi"])
    cv.put(cv.box(b.x0 + 3, top - parapet + 2, b.x1 - 3, top + 2), rim["shade"])
    cv.put(cv.box(b.x0, top - parapet, b.x0 + 4, b.yw), rim["hi"])
    cv.put(cv.box(b.x1 - 4, top - parapet, b.x1, b.yw), rim["shade"])
    cv.put(cv.box(b.x0 + 4, top + 2, b.x1 - 4, top + 5), dk(mt["hi"], 0.93))     # the parapet's shadow
    cv.put(cv.box(b.x0 + 4, top + 2, b.x0 + 7, b.yw - parapet), dk(mt["hi"], 0.95))
    whole = cv.box(b.x0, top - parapet, b.x1, b.yw)
    cv.put(edge(whole), rim["line"])
    cv.put(cv.box(b.x0 + 4, top + 1, b.x1 - 4, top + 2), rim["line"])
    cv.put(cv.box(b.x0 + 3, top + 2, b.x0 + 4, b.yw - parapet), rim["line"])
    cv.put(cv.box(b.x1 - 4, top + 2, b.x1 - 3, b.yw - parapet), rim["line"])
    b.ridge_z = b.lift + b.wall_h + parapet
    b.top_y = top - parapet
    b.roof = dict(kind="flat", top=top)
    b.roof_mask = whole
    return whole


def roof_y_at(b, x):
    """Screen y of the roof's surface line just below the ridge at x (where a chimney meets it)."""
    r = b.roof
    if r["kind"] == "gable":
        return r["yr"] + 10
    if r["kind"] == "front":
        A, EL = r["A"], r["EL"]
        cx = A[0]
        t = abs(x - cx) / (cx - EL[0])
        return A[1] + t * (EL[1] - A[1]) - r["Dd"] * 0.45
    return r["top"] + 12


def chimney(b, x, mt=None, tall=16, wd=12, seed=0, smoke=False):
    """A chimney standing on the roof at x: its front face, its top seen from above with the flue."""
    cv = b.cv
    mt = mt or mat((222, 184, 166), line=(160, 118, 104))
    base = int(roof_y_at(b, x))
    top = int(min(b.roof.get("yr", base - 10), base - 12) - tall)
    x0 = int(x - wd / 2)
    body = cv.box(x0, top + 5, x0 + wd, base)
    cv.put(body, mt["fill"])
    cv.put(body & (cv.X >= x0 + wd - 4), mt["shade"])
    for k, y in enumerate(range(top + 10, base, 5)):
        cv.put(body & (cv.Y == y), mt["shade"])
        jx = x0 + (3 if k % 2 else 7)
        cv.put(body & (cv.X == jx) & (cv.Y > y - 5) & (cv.Y < y), mt["shade"])
    cv.put(edge(body), mt["line"])
    capm = cv.box(x0 - 2, top, x0 + wd + 2, top + 6)
    cv.put(capm, mt["hi"])
    cv.put(capm & (cv.Y == top + 5), mt["line"])
    cv.put(cv.box(x0 + 1, top + 1, x0 + wd - 1, top + 4), dk(mt["line"], 0.75))
    cv.put(edge(capm), mt["line"])
    b.top_y = min(b.top_y, top)
    if smoke:
        puff(cv, x + 2, top - 4, seed)
    return top


def puff(cv, x, y, seed=0, n=4):
    """A small wisp of chimney smoke drifting up and to the right."""
    for i in range(n):
        cx = x + i * 3 + (h(seed, 150, i) - 0.5) * 3
        cy = y - i * 7
        r = 2.4 + i * 0.9
        m = cv.ell(cx, cy, r, r * 0.85)
        cv.put(m, (242, 240, 246))
        cv.put(m & ~cv.ell(cx - 0.8, cy - 0.8, r, r * 0.85), (218, 214, 228))


def dormer(b, cx, mt_roof, mt_wall, kind="tile", seed=0, ww=22):
    """A small gabled dormer window on an east-west roof's front slope."""
    cv = b.cv
    r = b.roof
    yb = int((r["yef"] + r["yr"]) / 2 + 6)
    wh = 18
    x0 = int(cx - ww / 2)
    wall = cv.box(x0, yb - wh, x0 + ww, yb)
    cv.put(wall, mt_wall["fill"])
    cv.put(edge(wall), mt_wall["line"])
    window(b, cx, yb - wh / 2 + 1, 10, 10, "cross", sill=False)
    rf = cv.poly([(x0 - 4, yb - wh + 3), (cx, yb - wh - 12), (x0 + ww + 4, yb - wh + 3)])
    cv.put(rf, mt_roof["fill"])
    cv.put(rf & (cv.X > cx), mt_roof["shade"])
    cv.put(rf & (cv.X < cx) & (cv.Y > yb - wh - 4), mt_roof["hi"])
    cv.put(edge(rf), mt_roof["line"])
    cv.tint(cv.box(x0 + ww, yb - wh + 2, x0 + ww + 4, yb + 2) & b.roof_mask, SHADOW, 60)


def awning(b, x0, x1, y, depth=14, cols=((236, 150, 150), (250, 246, 238)), stripe=8, valance=True):
    """A striped cloth awning on the facade from x0 to x1, fixed at row y, sloping out toward the viewer."""
    cv = b.cv
    m = cv.poly([(x0, y), (x1, y), (x1 + 3, y + depth), (x0 - 3, y + depth)])
    for k, x in enumerate(range(x0 - 3, x1 + 4, stripe)):
        c = cols[k % len(cols)]
        cv.put(m & (cv.X >= x) & (cv.X < x + stripe), c)
    if valance:
        val = cv.box(x0 - 3, y + depth, x1 + 4, y + depth + 4)
        for k, x in enumerate(range(x0 - 3, x1 + 4, stripe)):
            c = cols[k % len(cols)]
            sc = val & (cv.X >= x) & (cv.X < x + stripe)
            sc &= ~((cv.Y == y + depth + 3) & ((cv.X == x) | (cv.X == x + stripe - 1)))
            cv.put(sc, dk(c, 0.92))
        m = m | val
    cv.put(m & (cv.Y == y), dk(cols[0], 0.8))
    cv.put(edge(m) & (cv.Y > y), dk(cols[0], 0.7, 1.2))
    cv.tint(cv.box(x0, y + depth + (5 if valance else 1), x1, y + depth + (10 if valance else 6)), SHADOW, 50)
    return m


def flower_patch(cv, x0, x1, y, seed=0, cols=None):
    """A strip of flowers and leaves at the foot of a wall."""
    cols = cols or FLOWERS
    for i, x in enumerate(range(int(x0), int(x1), 3)):
        hh = 3 + int(h(seed, 160, i) * 4)
        cv.put(cv.box(x, y - hh, x + 2, y), LEAFC["fill"])
        cv.put(cv.box(x + 1, y - hh + 1, x + 2, y), LEAFC["shade"])
        if h(seed, 161, i) < 0.6:
            c = pick(cols, seed, 162, i)
            cv.put(cv.box(x, y - hh - 1, x + 2, y - hh + 1), c)
    cv.put(cv.box(int(x0), y - 1, int(x1), y), LEAFC["line"])


def bush(cv, cx, by, r, seed=0, pal=LEAFC):
    """A small round shrub standing at (cx, by)."""
    m = cv.ell(cx, by - r * 0.8, r, r * 0.8) | cv.ell(cx - r * 0.5, by - r * 0.6, r * 0.6, r * 0.6) | \
        cv.ell(cx + r * 0.5, by - r * 0.55, r * 0.65, r * 0.6)
    cv.put(m, pal["fill"])
    cv.put(m & ((cv.X - cx) * 0.7 + (cv.Y - (by - r * 0.7)) * 0.7 > r * 0.25), pal["shade"])
    cv.put(m & cv.ell(cx - r * 0.35, by - r * 1.05, r * 0.35, r * 0.25), pal["hi"])
    cv.put(edge(m), pal["line"])


def roof_front(b, mt, kind="tile", rise=56, oh=6, seed=0, gable_mat=None, gable_kind="boards", barge=None,
               gambrel=False):
    """A roof whose ridge runs north-south: the gable faces the viewer, the west slopes lit, the east ones
    shaded; gambrel=True: a barn's two-pitch profile."""
    cv = b.cv
    cx = (b.x0 + b.x1) / 2
    hw = b.W / 2 + oh
    if gambrel:
        kx = hw * 0.6
        pts = [(cx - hw, b.yw + 5), (cx - kx, b.yw - rise * 0.64), (cx, b.yw - rise),
               (cx + kx, b.yw - rise * 0.64), (cx + hw, b.yw + 5)]
    else:
        s = rise / (b.W / 2)
        pts = [(cx - hw, b.yw + oh * s), (cx, b.yw - rise), (cx + hw, b.yw + oh * s)]
    Dd = b.Db + 4
    b.ridge_z = b.lift + b.wall_h + rise
    b.top_y = b.yw - rise - Dd
    A = (cx, b.yw - rise)
    b.roof = dict(kind="front", A=A, EL=pts[0], ER=pts[-1], Dd=Dd, rise=rise, pts=pts)
    # the gable wall under the bargeboards
    inner = [(p[0], p[1] + 2) for p in pts[1:-1]]
    g = cv.poly([(b.x0, b.yw + 1)] + inner + [(b.x1 - 1, b.yw + 1)])
    gm = gable_mat or WOOD
    cv.put(g, gm["fill"])
    if gable_kind == "boards":
        for x in range(b.x0 + 6, b.x1, 7):
            cv.put(g & (cv.X == x), gm["shade"])
    elif gable_kind == "planks":
        for y in range(b.yw - 6, int(A[1]), -6):
            cv.put(g & (cv.Y == y), gm["shade"])
    elif gable_kind in TEX and gable_kind != "timber":
        TEX[gable_kind](b, cv, g, gm, b.x0, int(A[1]), b.x1, b.yw, seed + 9)
    faces = []
    n = len(pts) - 1
    for i, (p, q) in enumerate(zip(pts, pts[1:])):
        f = cv.poly([p, q, (q[0], q[1] - Dd), (p[0], p[1] - Dd)])
        left = q[0] <= cx + 0.5
        if left:
            col = mt["hi"] if (i == n // 2 - 1 or not gambrel) else mt["fill"]
            sub = dict(mt, hi=lt(mt["hi"], 0.3), shade=mt["fill"]) if col == mt["hi"] else mt
            xe = p[0] - 1
        else:
            col = mt["shade"] if (i == n // 2 or not gambrel) else dk(mt["shade"], 0.95)
            sub = dict(mt, hi=mt["fill"], shade=dk(mt["shade"], 0.93))
            xe = q[0] + 1
        cv.put(f, col if kind != "tin" else (mt["fill"] if left else mt["shade"]))
        roof_rows(cv, f, sub, kind, cx, int(max(p[1], q[1])), int(min(p[1], q[1]) - Dd), seed + i,
                  vertical=True, x_eave=xe)
        faces.append(f)
    for f in faces:
        cv.put(edge(f), mt["line"])
    bg = barge or WOOD
    bb = np.zeros((cv.H, cv.W), bool)
    for (p, q) in zip(pts, pts[1:]):
        bb |= cv.seg(p[0], p[1], q[0], q[1], 4) | cv.seg(p[0], p[1] + 1, q[0], q[1] + 1, 4)
    cv.put(bb, bg["fill"])
    cv.put(bb & (cv.X > cx), bg["shade"])
    cv.put(edge(bb), bg["line"])
    b.gable = g
    m = bb.copy()
    for f in faces:
        m |= f
    b.roof_mask = m
    return g


def snow_on(b, depth=None, seed=0, icicles=True):
    """Snow lying on the roof: everything but a strip at the eaves, with a soft lumpy edge and icicles."""
    cv = b.cv
    rm = b.roof_mask
    r = b.roof
    sm = rm.copy()
    if r["kind"] == "gable":
        yef = r["yef"]
        wav = (np.sin((cv.X + seed * 7) / 6.0) * 1.5 + np.sin((cv.X + seed * 3) / 2.3) * 0.8).round().astype(int)
        X0, X1 = r["X0"], r["X1"]
        sm &= cv.Y < (yef - 6 + wav)
        sm &= (cv.X > X0 + 2) & (cv.X < X1 - 3)
        top = int(min(r["yr"], r["yeb"]))
        cv.put(sm, SNOWM["fill"])
        cv.put(sm & (cv.Y < top + (yef - top) * 0.35), SNOWM["hi"])
        for i in range(4 + int(h(seed, 175) * 3)):
            y = top + 10 + int(h(seed, 172, i) * max(yef - top - 24, 1))
            x0 = X0 + 8 + int(h(seed, 173, i) * max(X1 - X0 - 50, 1))
            ln = 10 + int(h(seed, 174, i) * 26)
            cv.put(sm & (cv.Y == y) & (cv.X >= x0) & (cv.X < x0 + ln), SNOWM["shade"])
            cv.put(sm & (cv.Y == y - 1) & (cv.X >= x0 + 2) & (cv.X < x0 + ln - 2), SNOWM["hi"])
        cv.put(sm & (cv.X >= X1 - 9), SNOWM["shade"])
        cv.put(sm & (cv.X <= X0 + 4), SNOWM["hi"])
        lo = bot_of(sm)
        cv.put(lo, SNOWM["line"])
        cv.put(ow.shift(lo, 0, -1, False) & sm, SNOWM["shade"])
        cv.put(top_of(sm), SNOWM["line"])
        if icicles:
            for i, x in enumerate(range(int(r["X0"]) + 3, int(r["X1"]) - 3, 5)):
                if h(seed, 170, i) < 0.55:
                    ln = 2 + int(h(seed, 171, i) * 5)
                    cv.put(cv.box(x, yef, x + 1, yef + ln), (214, 230, 246))
                    cv.put(cv.box(x, yef, x + 1, yef + 1), SNOWM["line"])
    elif r["kind"] == "front":
        pts = r["pts"]
        # snow on each face, off its outer edge and front bargeboard
        cx = pts[len(pts) // 2][0]
        sm &= ~ow.dilate(b.roof_mask & ~ow.erode(b.roof_mask, 3), 1)
        cv.put(sm & (cv.X <= cx), SNOWM["fill"])
        cv.put(sm & (cv.X > cx), SNOWM["shade"])
        cv.put(edge(sm), SNOWM["line"])
    elif r["kind"] == "flat":
        cv.put(sm & (cv.Y > r["top"] + 1) & (cv.Y < b.yw - 6), SNOWM["fill"])
    return sm


# ================================================================== small attached details
def barrel_at(cv, cx, by, r=7, ht=16, mt=None):
    """A barrel standing at (cx, by): its front, hoops, its lid seen from above."""
    mt = mt or WOOD
    body = cv.box(cx - r, by - ht, cx + r + 1, by) | cv.ell(cx + 0.5, by - ht, r + 0.5, 2.5) | \
        cv.ell(cx + 0.5, by - 1, r + 0.5, 2)
    cv.put(body, mt["fill"])
    cv.put(body & (cv.X >= cx + r * 0.45), mt["shade"])
    cv.put(body & (cv.X <= cx - r + 2), mt["hi"])
    for hy in (by - ht + 4, by - 5):
        cv.put(body & (np.abs(cv.Y - hy - 0.0) < 1) & (cv.Y >= hy) & (cv.Y < hy + 2), IRON["fill"])
    lid = cv.ell(cx + 0.5, by - ht, r - 0.5, 2.2)
    cv.put(lid, mt["hi"])
    cv.put(edge(body), mt["line"])
    cv.put(edge(lid) & (cv.Y > by - ht), mt["shade"])


def crate_at(cv, cx, by, s=14, mt=None, top=5):
    """A wooden crate standing at (cx, by): its front with a brace, its top seen from above."""
    mt = mt or WOOD
    x0 = int(cx - s / 2)
    f = cv.box(x0, by - s, x0 + s, by)
    t = cv.box(x0, by - s - top, x0 + s, by - s)
    cv.put(f, mt["fill"])
    cv.put(f & (cv.X == x0 + 1), mt["hi"])
    cv.put(cv.seg(x0 + 1, by - 2, x0 + s - 2, by - s + 1, 2) & f, mt["shade"])
    cv.put(f & ((cv.Y == by - s) | (cv.Y == by - 3)), mt["shade"])
    cv.put(t, mt["hi"])
    cv.put(t & (cv.Y == by - s - top + 2), mt["fill"])
    cv.put(edge(f | t), mt["line"])
    cv.put((f | t) & (cv.Y == by - s) , mt["line"])


def sack_at(cv, cx, by, r=6, mt=None):
    mt = mt or mat((232, 220, 192), line=(170, 150, 120))
    m = cv.ell(cx, by - r, r, r) | cv.ell(cx, by - r * 1.6, r * 0.75, r * 0.9)
    m &= cv.Y < by
    cv.put(m, mt["fill"])
    cv.put(m & (cv.X > cx + r * 0.3), mt["shade"])
    cv.put(m & cv.ell(cx - r * 0.35, by - r * 1.2, r * 0.3, r * 0.45), mt["hi"])
    tie = cv.box(cx - 2, by - int(r * 2.3), cx + 2, by - int(r * 2.3) + 2)
    cv.put(tie, mt["line"])
    cv.put(edge(m), mt["line"])


def bench_at(cv, cx, by, wd=30, mt=None):
    """A plank bench against a wall: seat seen from above, its front, two legs."""
    mt = mt or WOOD
    x0 = int(cx - wd / 2)
    seat = cv.box(x0, by - 13, x0 + wd, by - 8)
    cv.put(seat, mt["hi"])
    cv.put(seat & (cv.Y >= by - 10), mt["fill"])
    cv.put(edge(seat), mt["line"])
    for lx in (x0 + 3, x0 + wd - 6):
        leg = cv.box(lx, by - 8, lx + 3, by)
        cv.put(leg, mt["shade"])
        cv.put(edge(leg), mt["line"])


def lantern_at(cv, x, y, side=1):
    """A wall lantern: a little bracket and a glowing box."""
    cv.put(cv.box(min(x, x + side * 5), y, max(x, x + side * 5) + 1, y + 1), IRON["line"])
    lx = x + side * 5
    g = cv.box(lx - 3, y + 2, lx + 4, y + 10)
    cv.put(g, GLOW)
    cv.put(g & (cv.X >= lx + 2), mix(GLOW, (230, 200, 150), 0.5))
    cv.put(edge(g) | (g & (cv.X == lx)), IRON["line"])
    cap = cv.box(lx - 4, y + 1, lx + 5, y + 3)
    cv.put(cap, IRON["fill"])
    cv.put(edge(cap), IRON["line"])


def woodstack_at(cv, x0, by, wd=26, rows=3, mt=None):
    """Split logs stacked against a wall: round ends in rows."""
    mt = mt or mat((222, 196, 160), line=(160, 128, 100))
    for r_ in range(rows):
        y = by - 4 - r_ * 6
        for k in range(int(wd / 7) - (r_ % 2)):
            cx = x0 + 4 + k * 7 + (r_ % 2) * 3.5
            e = cv.ell(cx, y, 3.6, 3.2)
            cv.put(e, mt["fill"])
            cv.put(e & cv.ell(cx - 0.5, y - 0.5, 1.4, 1.2), mt["hi"])
            cv.put(edge(e), mt["line"])


def foot_details(b, st, R, avoid, n=2):
    """A few things at the foot of the walls: a bench, a barrel, flowers, a shrub, stacked wood."""
    cv = b.cv
    slots = [("l", b.x0 + 4, b.x0 + 34), ("r", b.x1 - 34, b.x1 - 4)]
    used = 0
    for i, (side, a, c) in enumerate(slots):
        if any(not (c < p or a > q) for (p, q) in avoid):
            continue
        if used >= n or R(200, i) < 0.3 or not st.get("foot", True):
            continue
        kind = pick(st.get("foot", ["barrel", "bench", "flowers", "bush", "wood", "crate"]), int(R(201, i) * 1e6))
        cx = (a + c) // 2
        if kind == "barrel":
            barrel_at(cv, cx, b.fy + 1)
        elif kind == "bench":
            bench_at(cv, cx, b.fy + 1)
        elif kind == "flowers":
            flower_patch(cv, a, c, b.fy + 1, int(R(202, i) * 999))
        elif kind == "bush":
            bush(cv, cx, b.fy + 2, 9, int(R(203, i) * 999))
        elif kind == "wood":
            woodstack_at(cv, a + 2, b.fy + 1)
        elif kind == "crate":
            crate_at(cv, cx - 4, b.fy + 1)
            if R(204, i) < 0.5:
                sack_at(cv, cx + 9, b.fy + 1)
        used += 1


# ================================================================== regional styles
THATCH = mat((232, 214, 164), (214, 192, 142), (244, 232, 196), (170, 146, 104))
THATCH_OLD = mat((224, 212, 174), (206, 192, 154), (238, 230, 200), (160, 144, 112))
TERRA = mat((234, 176, 150), (218, 156, 132), (246, 204, 184), (176, 118, 100))
TERRA2 = mat((238, 188, 150), (222, 168, 132), (248, 212, 184), (180, 128, 98))
TIMBER = mat((188, 154, 128), (170, 138, 114), (208, 180, 154), (132, 104, 86))
SIGNBOARD = mat((236, 216, 184), line=(150, 120, 98))

S = {}
S["farm"] = dict(
    walls=[mat((244, 236, 216)), mat((246, 236, 200)), mat((246, 226, 214)), mat((236, 238, 226)),
           mat((242, 232, 222)), mat((232, 236, 214))],
    wall_kinds=["timber", "timber", "plaster", "timber", "plaster"],
    lower=[STONE, mat((226, 216, 200))], lower_kind="stone",
    beam=TIMBER, plinth=STONE,
    roofs=[("thatch", THATCH), ("thatch", THATCH_OLD), ("tile", TERRA), ("tile", TERRA2)],
    shapes=["gable", "gable", "hip", "front"],
    doors=[DARKWOOD, mat((172, 196, 168)), mat((166, 184, 214)), mat((222, 168, 158)), TIMBER],
    door_kinds=["plank", "plank", "arch", "panel"],
    trim=mat((250, 246, 238), line=(172, 160, 146)),
    shutters=[mat((184, 208, 176)), mat((178, 198, 226)), mat((232, 188, 180)), None, None],
    win_kinds=["cross", "cross", "four"],
    chimney=mat((222, 186, 168), line=(160, 120, 104)), chimney_thatch=STONE,
    gable=WOOD, gable_kind="boards", barge=TIMBER, sign=SIGNBOARD,
    foot=["barrel", "bench", "flowers", "bush", "wood", "flowers"],
)


def _sid(*names):
    return sum((i + 1) * ord(c) for i, c in enumerate("/".join(names))) % 100003


def _build(style, v, w, d, storeys=1, role="house", **o):
    """The shared assembler: walls, openings, roof, chimneys and details, all picked from the style by v."""
    st = S[style]
    sid = _sid(style, role)
    o = dict(st.get("build", {}), **o)

    def R(*k):
        return h(sid, v, *k)

    wall_mt = o.get("wall") or pick(st["walls"], sid, v, 1)
    wall_kind = o.get("wall_kind") or pick(st["wall_kinds"], sid, v, 2)
    roof_kind, roof_mt = o.get("roof") or pick(st["roofs"], sid, v, 3)
    shape = o.get("shape") or pick(st["shapes"], sid, v, 4)
    if shape == "front" and w > 4 and not o.get("shape"):
        shape = "gable"
    if shape == "flat" and roof_kind != "flat":
        roof_mt = st.get("flat_roof", wall_mt)
    if storeys == 1:
        wall_h = o.get("wall_h") or (68 + 4 * int(R(5) * 3))
        g_h = wall_h
    else:
        wall_h = o.get("wall_h") or (124 + 4 * int(R(5) * 3))
        g_h = 66
    b = Bld(w, d, wall_h, porch=o.get("porch", 0), seed=sid + v, lift=o.get("lift", 0))
    b.style, b.st, b.R = style, st, R
    # door and windows
    dc = o.get("door_col")
    if dc is None:
        dc = {1: [0], 2: [0, 1], 3: [1, 1, 0, 2], 4: [1, 2], 5: [2, 2, 1, 3], 6: [2, 3], 7: [3]}[w]
        dc = pick(dc, sid, v, 6)
    dcx = b.col_x(dc) + o.get("door_dx", 0)
    win_p = o.get("win_p", 0.85)
    gcols = [c for c in range(w) if c != dc and (R(7, c) < win_p or w <= 3)]
    if not gcols and w > 1:
        gcols = [c for c in range(w) if c != dc][:1]
    ucols = [c for c in range(w) if R(8, c) < 0.88] if storeys == 2 else []
    if storeys == 2 and len(ucols) < 2:
        ucols = list(range(w))[::2]
    wk = o.get("win_kind") or pick(st["win_kinds"], sid, v, 9)
    shut = o.get("shutters", pick(st["shutters"], sid, v, 10))
    flowers = o.get("flowers", R(11) < st.get("flower_p", 0.45))
    lower = storeys == 2 and o.get("lower", R(12) < 0.35) and st.get("lower")
    # the walls, with braces in the empty timber panels
    sill = b.fb - 6 - 4
    floor_y = b.fb - g_h
    braces = []
    bk = pick(["/", "\\", "x", "v"], sid, v, 13)
    for c in range(w):
        px0, px1 = b.x0 + c * T + 3, b.x0 + (c + 1) * T - 2
        if c not in gcols and c != dc and storeys == 1:
            braces.append((px0, px1, b.yw + 7, sill, bk))
        if c not in gcols and c != dc and storeys == 2 and not lower:
            braces.append((px0, px1, floor_y + 5, sill, bk))
        if storeys == 2 and c not in ucols:
            braces.append((px0, px1, b.yw + 7, floor_y, bk))
    posts = [b.x0 + c * T for c in range(1, w)]
    kw = dict(beam=st.get("beam"), floors=[floor_y] if storeys == 2 else [], braces=braces, posts=posts)
    walls(b, wall_mt, wall_kind, plinth=st.get("plinth"), seed=sid + v, **kw)
    if lower:
        lm = pick(st["lower"], sid, v, 14)
        walls(b, lm, st.get("lower_kind", "stone"), plinth=None, y0=floor_y + 4, seed=sid + v + 1, quoins=False)
        cv = b.cv
        band = cv.box(b.x0 - 2, floor_y, b.x1 + 2, floor_y + 5)
        cv.put(band, (st.get("beam") or lm)["fill"])
        cv.put(band & (cv.Y == floor_y + 4), (st.get("beam") or lm)["shade"])
        cv.put(edge(band), (st.get("beam") or lm)["line"])
    elif storeys == 2 and wall_kind not in ("timber",):
        cv = b.cv
        band = cv.box(b.x0 - 1, floor_y, b.x1 + 1, floor_y + 4)
        cv.put(band, wall_mt["hi"])
        cv.put(band & (cv.Y == floor_y + 3), wall_mt["shade"])
        cv.put(edge(band), wall_mt["line"])
    b.dc, b.dcx, b.gcols, b.ucols, b.floor_y = dc, dcx, gcols, ucols, floor_y
    # openings
    dk_ = o.get("door_kind") or pick(st["door_kinds"], sid, v, 15)
    dm = o.get("door_mat") or pick(st["doors"], sid, v, 16)
    dwid = o.get("door_w", 32 if dk_ not in ("double", "double_arch") else 38)
    door(b, dcx, dwid, o.get("door_h", 44), dk_, dm, trim=st.get("door_trim", st.get("beam") or WOOD))
    trim = st["trim"]
    lit = o.get("lit", False)
    for c in gcols:
        ww = 16 if wk != "four" else 20
        window(b, b.col_x(c), b.fb - 34, ww, 18, wk, trim, shut, flowers, seed=sid + v + c, lit=lit)
    for c in ucols:
        ww = 16 if wk != "four" else 20
        window(b, b.col_x(c), floor_y - 28, ww, 18, wk, trim, shut, flowers and R(17, c) < 0.6,
               seed=sid + v + 10 + c, lit=lit)
    # the roof
    eave_shadow(b, b.yw + 4)
    rise = o.get("rise")
    if shape in ("gable", "hip"):
        rise = rise or int(b.Db / 2 - 9 + R(18) * 10 + (5 if roof_kind == "thatch" else 0) + st.get("steep", 0))
        roof_gable(b, roof_mt, roof_kind, rise, hip=(shape == "hip"), seed=sid + v)
    elif shape in ("front", "gambrel"):
        rise = rise or int(b.W / 2 * (0.55 + R(18) * 0.2 + st.get("steep", 0) / 100))
        roof_front(b, roof_mt, roof_kind, rise, seed=sid + v, gable_mat=o.get("gable") or st.get("gable"),
                   gable_kind=st.get("gable_kind", "boards"), barge=st.get("barge"), gambrel=(shape == "gambrel"))
        # a little round window in the gable
        if R(19) < 0.6:
            window(b, b.ax, b.yw - rise * 0.42, 10, 10, "round", trim)
    elif shape == "flat":
        roof_flat(b, roof_mt, parapet=o.get("parapet", 6), seed=sid + v, rim=st.get("rim") or wall_mt)
    b.shape, b.rise, b.roof_kind, b.roof_mt, b.wall_mt = shape, rise, roof_kind, roof_mt, wall_mt
    if st.get("roof_hook"):
        st["roof_hook"](b)
    # dormers on a long gable roof
    if shape == "gable" and w >= 4 and roof_kind != "tin" and R(20) < o.get("dormer_p", 0.4):
        for c in ([1, w - 2] if w >= 5 and R(21) < 0.5 else [pick(range(w), sid, v, 22)]):
            dormer(b, b.col_x(c), roof_mt, wall_mt if wall_kind != "timber" else wall_mt, roof_kind, seed=sid + v)
            b.dormer_cols = getattr(b, "dormer_cols", []) + [c]
    # chimneys
    if o.get("chimney", R(23) < st.get("chimney_p", 0.75)) and shape != "flat":
        cm = st.get("chimney_thatch") if roof_kind == "thatch" else st.get("chimney")
        dcols = getattr(b, "dormer_cols", [])
        cands = [c for c in range(w) if c not in dcols] or [0]
        c = pick(cands, sid, v, 24)
        x = b.col_x(c) + int((R(25) - 0.5) * 16)
        if shape == "front":
            x = b.ax + (b.W * 0.22 if R(26) < 0.5 else -b.W * 0.22)
        chimney(b, x, cm, tall=12 + int(R(27) * 10) + st.get("chimney_tall", 0), seed=sid + v,
                smoke=o.get("smoke", st.get("smoke", False)), wd=st.get("chimney_w", 12))
    if st.get("hook"):
        st["hook"](b)
    return b


def _sign_for(b, name, side=None):
    """Hang the shop's sign from the facade's corner nearest the door."""
    if side is None:
        side = -1 if b.dcx < b.ax else 1
    x = b.x0 if side < 0 else b.x1 - 1
    y = max(b.yw + 12, b.fb - 64) if b.wall_h < 100 else b.floor_y - 2
    sign(b.cv, x, y, name, side, b.st.get("sign"))


# ================================================================== attached features
def porch(b, roof_mt, roof_kind="shingle", z_wall=82, z_eave=72, post_mt=None, rail=True, seed=0):
    """A porch across the facade: a plank deck in front of it, posts, a railing, a lean-to roof."""
    cv = b.cv
    pm = post_mt or WOOD
    X0, X1 = b.x0 - 4, b.x1 + 4
    ay, fy = b.ay, b.fy
    deck = cv.box(X0 + 2, fy - 5, X1 - 2, ay - 5)
    cv.put(deck, WOOD["fill"])
    for x in range(X0 + 9, X1 - 2, 8):
        cv.put(deck & (cv.X == x), WOOD["shade"])
    front = cv.box(X0 + 2, ay - 5, X1 - 2, ay)
    cv.put(front, WOOD["shade"])
    cv.put(front & (cv.Y == ay - 5), WOOD["hi"])
    cv.put(edge(deck | front), WOOD["line"])
    cv.tint(cv.box(b.x0, fy - 5, b.x1, fy - 1), SHADOW, 50)
    # steps down from the door
    sx0, sx1 = b.dcx - 22, b.dcx + 22
    for k, yy in enumerate((ay - 3, ay + 1)):
        s = cv.box(sx0 - 3 * k, yy - 2, sx1 + 3 * k, yy + 3)
        cv.put(s, WOOD["fill"])
        cv.put(s & (cv.Y == yy - 2), WOOD["hi"])
        cv.put(edge(s), WOOD["line"])
    # the roof: a band from the wall down to the posts
    yt, yb = fy - z_wall, ay + 3 - z_eave
    rm = cv.box(X0, yt, X1, yb)
    # posts
    n = max(2, b.w)
    pxs = [int(X0 + 5 + i * (X1 - X0 - 12) / (n - 1)) for i in range(n)]
    for px in pxs:
        p = cv.box(px - 2, yb, px + 3, ay - 5)
        cv.put(p, pm["fill"])
        cv.put(p & (cv.X == px + 2), pm["shade"])
        cv.put(edge(p), pm["line"])
    if rail:
        ry = ay - 5 - 18
        for (a, c) in zip(pxs, pxs[1:]):
            if a < b.dcx < c:
                continue
            r_ = cv.box(a + 3, ry, c - 2, ry + 3)
            cv.put(r_, pm["hi"])
            cv.put(edge(r_), pm["line"])
            for x in range(a + 7, c - 3, 6):
                bal = cv.box(x, ry + 3, x + 2, ay - 5)
                cv.put(bal, pm["fill"])
                cv.put(bal & (cv.X == x + 1), pm["shade"])
    cv.put(rm, roof_mt["fill"])
    roof_rows(cv, rm, roof_mt, roof_kind, X0, yb, yt, seed + 77)
    eave_edge(cv, rm, roof_mt, roof_kind, yb, X0, X1, seed + 78)
    cv.put(rm & (cv.X <= X0 + 2), roof_mt["hi"])
    cv.put(rm & (cv.X >= X1 - 3), roof_mt["shade"])
    cv.put(edge(rm), roof_mt["line"])
    cv.put(cv.box(X0, yt, X1, yt + 1), roof_mt["line"])
    cv.tint(cv.box(b.x0, yb + 1, b.x1, yb + 6) & ~cv.box(0, ay - 5, cv.W, cv.H), SHADOW, 46)


def rack_at(cv, cx, by, seed=0):
    """A weapon rack: two posts and a rail, spears and swords leaning on it."""
    x0, x1 = cx - 16, cx + 16
    for px in (x0, x1 - 3):
        p = cv.box(px, by - 30, px + 3, by)
        cv.put(p, DARKWOOD["fill"])
        cv.put(edge(p), DARKWOOD["line"])
    rail = cv.box(x0 - 1, by - 26, x1 + 1, by - 23)
    cv.put(rail, DARKWOOD["hi"])
    cv.put(edge(rail), DARKWOOD["line"])
    for i, x in enumerate(range(x0 + 5, x1 - 3, 6)):
        kind = i % 3
        top = by - 40 + int(h(seed, 180, i) * 6)
        if kind == 0:                                     # a spear
            cv.put(cv.box(x, top + 6, x + 1, by - 1), WOOD["line"])
            tip = cv.poly([(x - 2, top + 6), (x + 0.5, top), (x + 3, top + 6)])
            cv.put(tip, IRON["hi"])
            cv.put(edge(tip), IRON["line"])
        else:                                             # a sword, point down
            bl = cv.box(x - 1, top + 9, x + 2, by - 2)
            cv.put(bl, (232, 236, 246))
            cv.put(edge(bl), IRON["line"])
            cv.put(cv.box(x - 3, top + 7, x + 4, top + 9), BRASS["fill"])
            cv.put(cv.box(x, top + 1, x + 1, top + 7), DARKWOOD["line"])


def armour_at(cv, cx, by):
    """An armour stand: a post on a foot, a breastplate, a helmet."""
    p = cv.box(cx - 1, by - 38, cx + 2, by)
    cv.put(p, DARKWOOD["fill"])
    foot = cv.box(cx - 7, by - 3, cx + 8, by)
    cv.put(foot, DARKWOOD["fill"])
    cv.put(edge(foot), DARKWOOD["line"])
    pl = cv.poly([(cx - 9, by - 34), (cx + 10, by - 34), (cx + 8, by - 18), (cx + 1, by - 14), (cx - 7, by - 18)])
    steel = mat((214, 218, 232), (192, 196, 214), (240, 242, 250), (120, 124, 150))
    cv.put(pl, steel["fill"])
    cv.put(pl & (cv.X > cx + 3), steel["shade"])
    cv.put(pl & (cv.X < cx - 4) & (cv.Y < by - 27), steel["hi"])
    cv.put(edge(pl), steel["line"])
    hm = cv.ell(cx + 0.5, by - 38, 6, 5.5) & (cv.Y < by - 35)
    hm |= cv.box(cx - 5, by - 38, cx + 7, by - 35)
    cv.put(hm, steel["fill"])
    cv.put(hm & (cv.X > cx + 2), steel["shade"])
    cv.put(cv.box(cx - 3, by - 38, cx + 5, by - 37), steel["line"])
    cv.put(edge(hm), steel["line"])
    plume = cv.ell(cx + 1, by - 46, 2.5, 3)
    cv.put(plume, (236, 150, 160))
    cv.put(edge(plume), (184, 104, 116))


def turret_dome(b, cx, base_y, r=16, drum=14, mt=None, dome=None, seed=0):
    """A little observatory on the roof: a round drum, a dome with a slit, a brass telescope."""
    cv = b.cv
    mt = mt or mat((236, 232, 240), line=(150, 144, 164))
    dome = dome or mat((176, 178, 222), (156, 158, 206), (206, 208, 238), (108, 108, 160))
    d0 = cv.box(cx - r, base_y - drum, cx + r + 1, base_y) | cv.ell(cx + 0.5, base_y, r + 0.5, 4)
    cv.put(d0, mt["fill"])
    cv.put(d0 & (cv.X > cx + r * 0.4), mt["shade"])
    cv.put(edge(d0), mt["line"])
    top = base_y - drum
    dm = cv.ell(cx + 0.5, top, r + 2, r + 1) & (cv.Y <= top)
    cv.put(dm, dome["fill"])
    cv.put(dm & (cv.X > cx + 4 - (top - cv.Y) * 0.3), dome["shade"])
    cv.put(dm & cv.ell(cx - r * 0.4, top - r * 0.55, r * 0.35, r * 0.25), dome["hi"])
    slit = dm & (cv.X >= cx - 1) & (cv.X <= cx + 4) & (cv.Y < top - 1)
    cv.put(slit, (92, 90, 132))
    tube = cv.seg(cx + 2, top - r * 0.55, cx + r + 6, top - r - 6, 4)
    cv.put(tube, BRASS["fill"])
    cv.put(edge(tube), BRASS["line"])
    cv.put(edge(dm), dome["line"])
    cv.put(cv.box(cx - r - 2, top, cx + r + 4, top + 2), mt["line"])
    b.top_y = min(b.top_y, int(top - r - 8))


def star_window(b, cx, cy, r=9, trim=None):
    """A round window with a star in its glass."""
    window(b, cx, cy, 2 * r, 2 * r, "round", trim)
    cv = b.cv
    pts = []
    for k in range(10):
        a = -math.pi / 2 + k * math.pi / 5
        rr = r * 0.78 if k % 2 == 0 else r * 0.33
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    st_ = cv.poly(pts)
    cv.put(st_, (250, 228, 150))
    cv.put(edge(st_), (210, 170, 90))


def belfry(b, cx, base, bw=14, bh=34, spire=48, mt=None, roof_mt=None, emblem="sun", s=0.9, roof_kind="tile"):
    """A bell tower astride the ridge at screen row base: its foot follows the roof's slopes (s px per px), an
    arched opening with a bell, a spire, the emblem on its tip."""
    cv = b.cv
    mt = mt or WOOD
    roof_mt = roof_mt or TERRA
    top = base - bh
    s = min(s, 0.55)
    body = cv.box(cx - bw, top, cx + bw + 1, base + bw * s + 2) & (cv.Y < base + np.abs(cv.X + 0.5 - cx) * s)
    cv.put(body, mt["fill"])
    cv.put(body & (cv.X > cx + bw - 5), mt["shade"])
    cv.put(body & (cv.X <= cx - bw + 1), mt["hi"])
    op = (cv.box(cx - 6, top + 12, cx + 7, top + 26)) | (cv.ell(cx + 0.5, top + 12, 6.5, 6.5) & (cv.Y < top + 12))
    cv.put(op, DOORWAY)
    bell = cv.ell(cx + 0.5, top + 15, 4, 4) | cv.box(cx - 4, top + 15, cx + 5, top + 20)
    cv.put(bell & op, BRASS["fill"])
    cv.put(bell & op & (cv.X > cx + 1), BRASS["shade"])
    cv.put(edge(op), mt["line"])
    cv.put(edge(body), mt["line"])
    ledge = cv.box(cx - bw - 2, top - 3, cx + bw + 3, top + 1)
    cv.put(ledge, mt["hi"])
    cv.put(edge(ledge), mt["line"])
    sp = cv.poly([(cx - bw - 3, top - 2), (cx + 0.5, top - 2 - spire), (cx + bw + 4, top - 2)])
    cv.put(sp, roof_mt["hi"])
    cv.put(sp & (cv.X > cx), roof_mt["shade"])
    for y in range(top - 8, top - spire, -7):
        cv.put(sp & (cv.Y == y), roof_mt["fill"] if True else None)
    cv.put(edge(sp), roof_mt["line"])
    tip = top - 2 - spire
    cv.put(cv.box(cx, tip - 8, cx + 1, tip + 1), IRON["line"])
    icon(cv, emblem, cx + 0.5, tip - 13)
    cv.tint(cv.box(cx + bw + 1, base - 4, cx + bw + 7, base + bw * s + 4) & b.roof_mask, SHADOW, 50)
    b.top_y = min(b.top_y, tip - 19)
    b.extra["top"] = int(b.ay - (tip - 19))


# ================================================================== buildings (every style)
def house(style="farm", v=0, size="medium"):
    """A home. size: small (3 x 2 tiles, one storey), medium (4 x 2, or 3 x 2 on two storeys), large (5 x 3,
    two storeys)."""
    if style in HOUSES:
        return HOUSES[style](v, size)
    sid = _sid(style, "house", size)
    if size == "small":
        w, d, n = 3, 2, 1
    elif size == "medium":
        w, d, n = (3, 2, 2) if h(sid, v, 1) < 0.35 else (4, 2, 1)
    else:
        w, d, n = (5, 3, 2) if h(sid, v, 1) < 0.7 else (6, 3, 1)
    b = _build(style, v * 3 + {"small": 0, "medium": 1, "large": 2}[size], w, d, n, role="house")
    foot_details(b, b.st, b.R, [(b.dcx - 24, b.dcx + 24)])
    return b.done(f"house {size} {v}", b.dcx)


def inn(style="farm", v=0):
    """The inn: two storeys, a bed on its sign, flowers at the windows, a lantern by the door."""
    if style in INNS:
        return INNS[style](v)
    w = 5 if v % 2 == 0 else 6
    b = _build(style, v, w, 3, 2, role="inn", flowers=True, door_kind="double", dormer_p=0.0)
    lantern_at(b.cv, b.dcx + 24, b.fb - 50, 1)
    foot_details(b, b.st, b.R, [(b.dcx - 30, b.dcx + 34)], n=2)
    _sign_for(b, "bed")
    return b.done(f"inn {v}", b.dcx)


def item_shop(style="farm", v=0):
    """The item shop: a display window under a striped awning, a potion flask on its sign, goods outside."""
    if style in ITEMS:
        return ITEMS[style](v)
    st = S[style]
    sid = _sid(style, "item")
    dc = 1 if v % 2 == 0 else 2
    wc = dc + 1 if dc == 1 else dc - 1
    b = _build(style, v, 4, 2, 1, role="item", door_col=dc, wall_h=76, win_p=0.0, flowers=False,
               shape=pick(["gable", "hip", "gable"], sid, v, 1) if "gable" in st["shapes"] else None)
    cx = b.col_x(wc)
    window(b, cx, b.fb - 32, 34, 20, "four", st["trim"], None, False, seed=v)
    cols = pick([((236, 150, 150), (250, 246, 238)), ((150, 196, 210), (250, 246, 238)),
                 ((240, 200, 120), (250, 246, 238))], sid, v, 2)
    awning(b, cx - 24, cx + 24, b.fb - 58, 12, cols)
    # goods on a little table under the awning
    tb = b.cv.box(cx - 18, b.fy - 10, cx + 18, b.fy - 6)
    b.cv.put(tb, WOOD["hi"])
    b.cv.put(edge(tb), WOOD["line"])
    for i in range(5):
        gx = cx - 14 + i * 7
        c = pick(FLOWERS + [(232, 132, 156), (150, 200, 190)], sid, v, 3, i)
        g = b.cv.ell(gx, b.fy - 13, 3, 3)
        b.cv.put(g, c)
        b.cv.put(edge(g), dk(c, 0.72, 1.2))
    for lx in (cx - 16, cx + 14):
        b.cv.put(b.cv.box(lx, b.fy - 6, lx + 2, b.fy + 1), WOOD["line"])
    other = 0 if wc > dc else 3
    sx = b.col_x(other)
    crate_at(b.cv, sx - 6, b.fy + 1)
    sack_at(b.cv, sx + 10, b.fy + 1)
    _sign_for(b, "potion")
    return b.done(f"item shop {v}", b.dcx)


def weapon_shop(style="farm", v=0):
    """The weapon shop: a stone-footed workshop, a sword on its sign, a rack of spears and swords outside."""
    if style in SMITHS:
        return SMITHS[style](v, "weapon")
    sid = _sid(style, "weapon")
    dc = 1 if v % 2 == 0 else 2
    b = _build(style, v, 4, 2, 1, role="weapon", door_col=dc, wall_h=76, wall_kind=pick(["timber", "stone"], sid, v),
               wall=pick([STONE, S[style]["walls"][0]], sid, v, 1) if True else None, flowers=False, shutters=None)
    rx = b.col_x(3 if dc == 1 else 0)
    rack_at(b.cv, rx, b.fy + 1, v)
    _sign_for(b, "sword", side=-1 if dc == 1 else 1)
    return b.done(f"weapon shop {v}", b.dcx)


def armor_shop(style="farm", v=0):
    """The armour shop: a shield on its sign, an armour stand by the door."""
    if style in SMITHS:
        return SMITHS[style](v, "armor")
    sid = _sid(style, "armor")
    dc = 2 if v % 2 == 0 else 1
    b = _build(style, v, 4, 2, 1, role="armor", door_col=dc, wall_h=76, flowers=False)
    ax_ = b.col_x(0 if dc == 2 else 3)
    armour_at(b.cv, ax_, b.fy + 1)
    _sign_for(b, "shield")
    return b.done(f"armour shop {v}", b.dcx)


def magic_shop(style="farm", v=0):
    """The star-chart shop (magic): a little observatory dome on the roof, a star window, a star on its sign."""
    if style in MAGICS:
        return MAGICS[style](v)
    sid = _sid(style, "magic")
    indigo = mat((150, 150, 206), line=(92, 92, 146))
    dc = 1 if v % 2 == 0 else 2
    b = _build(style, v, 4, 3, 1, role="magic", door_col=dc, wall_h=76, door_mat=indigo, door_kind="arch",
               shape="gable", chimney=False, dormer_p=0.0, win_kind="arch",
               shutters=None, flowers=False)
    sx = b.col_x(3 if dc == 1 else 0)
    r = b.roof
    turret_dome(b, sx, r["yr"] + 34, r=21, drum=14, seed=v)
    _sign_for(b, "star")
    return b.done(f"star charts {v}", b.dcx)


def tavern(style="farm", v=0):
    """The tavern: wide and low, warm lit windows, a mug on its sign, barrels and a bench outside."""
    if style in TAVERNS:
        return TAVERNS[style](v)
    w = 5
    b = _build(style, v, w, 3, 1 if v % 2 == 0 else 2, role="tavern", wall_h=80 if v % 2 == 0 else None, lit=True,
               door_kind="double", flowers=False)
    left = b.dcx > b.ax
    bx = b.x0 + 22 if left else b.x1 - 22
    barrel_at(b.cv, bx - 8, b.fy + 1)
    barrel_at(b.cv, bx + 8, b.fy + 1)
    barrel_at(b.cv, bx, b.fy - 13, ht=12)
    lantern_at(b.cv, b.dcx - 26, b.fb - 50, -1)
    _sign_for(b, "mug")
    return b.done(f"tavern {v}", b.dcx)


def elder_house(style="farm", v=0):
    """The elder's house: the biggest home, two storeys behind a porch."""
    if style in ELDERS:
        return ELDERS[style](v)
    st = S[style]
    b = _build(style, v, 6, 3, 2, role="elder", porch=24, flowers=True, door_kind="double", dormer_p=0.7,
               shape=pick(["hip", "gable"], _sid(style, "elder"), v))
    rk, rm = b.roof_kind, b.roof_mt
    porch(b, rm, rk if rk != "thatch" else "shingle", seed=v)
    return b.done(f"elder house {v}", b.dcx)


def church(style="farm", v=0):
    """The chapel: a gable to the street, an arched double door, tall windows, a bell tower on the ridge with the
    sun (or a star) on its spire."""
    if style in CHURCHES:
        return CHURCHES[style](v)
    st = S[style]
    sid = _sid(style, "church")
    w = st.get("church_w", 3 if v % 2 == 0 else 5)
    d = 3
    wall_mt = pick(st.get("church_walls", [mat((246, 242, 232)), mat((240, 238, 232)), STONE]), sid, v, 1)
    kind = st.get("church_kind") or ("plaster" if wall_mt is not STONE else "stone")
    roof_kind, roof_mt = pick(st.get("church_roofs", [("tile", TERRA), ("slate", SLATE), ("tile", TERRA2)]),
                              sid, v, 2)
    b = Bld(w, d, 84, seed=sid + v)
    b.st = st
    dcx = b.ax
    b.dcx = dcx
    walls(b, wall_mt, kind, plinth=st.get("plinth") or STONE, seed=sid + v)
    door(b, dcx, 36, 48, "double_arch", pick([DARKWOOD, mat((176, 186, 220))], sid, v, 3),
         trim=st.get("church_trim", STONE))
    for c in range(w):
        if b.col_x(c) != dcx:
            window(b, b.col_x(c), b.fb - 44, 12, 30, "tall", st["trim"], None, False)
    eave_shadow(b, b.yw + 4)
    rise = int(b.W / 2 * (0.78 if w == 3 else 0.62))
    roof_front(b, roof_mt, roof_kind, rise, seed=sid + v, gable_mat=wall_mt,
               gable_kind="none" if kind != "planks" else "planks", barge=st.get("church_trim", STONE))
    star_window(b, b.ax, b.yw - rise * 0.38, 9 if w == 3 else 11)
    A = b.roof["A"]
    s = rise / (b.W / 2)
    belfry(b, b.ax, A[1] - 22, bw=13 if w == 3 else 16, bh=36, spire=60 if w == 3 else 70, mt=wall_mt,
           roof_mt=roof_mt, emblem="sun_big" if v % 3 != 2 else "star_big", s=s, roof_kind=roof_kind)
    flower_patch(b.cv, b.x0 + 4, b.dcx - 26, b.fy + 1, sid + v)
    flower_patch(b.cv, b.dcx + 26, b.x1 - 4, b.fy + 1, sid + v + 1)
    b.dcx = dcx
    return b.done(f"chapel {v}", dcx)


def barn(style="farm", v=0):
    """A barn: board walls, a gambrel (or plain) gable to the front, a big double door with braces, a hay loft."""
    sid = _sid(style, "barn")
    w, d = 5, 3
    wall_mt = pick([mat((228, 166, 152), line=(164, 106, 96)), mat((236, 214, 170)), GREYWOOD,
                    mat((216, 168, 150))], sid, v, 1)
    trim = mat((250, 246, 238), line=(170, 160, 150))
    roof_kind, roof_mt = pick([("shingle", mat((178, 184, 204))), ("tile", TERRA), ("thatch", THATCH),
                               ("shingle", mat((196, 170, 156)))], sid, v, 2)
    gambrel = v % 2 == 0
    b = Bld(w, d, 76, seed=sid + v)
    b.st = S.get(style, S["farm"])
    cv = b.cv
    walls(b, wall_mt, "boards", plinth=STONE, seed=sid + v)
    # the big door: two leaves with white braces
    dw, dh = 64, 58
    x0, x1 = b.ax - dw // 2, b.ax + dw // 2
    fr = cv.box(x0 - 3, b.fb - dh - 3, x1 + 3, b.fb)
    cv.put(fr, trim["fill"])
    cv.put(edge(fr), trim["line"])
    for (a, c) in ((x0, b.ax), (b.ax, x1)):
        leaf = cv.box(a, b.fb - dh, c, b.fb)
        cv.put(leaf, dk(wall_mt["fill"], 0.94))
        for x in range(a + 6, c, 6):
            cv.put(leaf & (cv.X == x), wall_mt["shade"])
        br = cv.seg(a + 1, b.fb - dh + 1, c - 2, b.fb - 2, 3) | cv.seg(a + 1, b.fb - 2, c - 2, b.fb - dh + 1, 3)
        br |= edge(leaf) | ow.erode(edge(leaf), 0)
        cv.put(br & leaf, trim["fill"])
        cv.put(edge(leaf), trim["line"])
    cv.put(cv.box(b.ax, b.fb - dh, b.ax + 1, b.fb), trim["line"])
    for c in (0, w - 1):
        window(b, b.col_x(c), b.fb - 40, 16, 16, "cross", trim, None, False)
    eave_shadow(b, b.yw + 4)
    rise = int(b.W / 2 * (0.95 if gambrel else 0.75))
    roof_front(b, roof_mt, roof_kind, rise, seed=sid + v, gable_mat=wall_mt, gable_kind="boards", barge=trim,
               gambrel=gambrel)
    # the hay loft door, hay, the hoist beam
    ly = b.yw - int(rise * 0.25)
    loft = cv.box(b.ax - 13, ly - 24, b.ax + 13, ly)
    cv.put(loft, DOORWAY)
    hay = cv.poly([(b.ax - 13, ly), (b.ax - 10, ly - 9), (b.ax - 3, ly - 12), (b.ax + 6, ly - 10), (b.ax + 13, ly - 6),
                   (b.ax + 13, ly)])
    cv.put(hay & loft, THATCH["fill"])
    for x in range(b.ax - 11, b.ax + 12, 3):
        cv.put(hay & loft & (cv.X == x) & (cv.Y > ly - 9), THATCH["shade"])
    lf = cv.box(b.ax - 15, ly - 26, b.ax + 15, ly + 1)
    cv.put(edge(lf), trim["fill"])
    cv.put(edge(lf | ow.dilate(lf)) & ~lf, trim["line"])
    beam = cv.box(b.ax - 3, ly - 34, b.ax + 3, ly - 28)
    cv.put(beam, DARKWOOD["fill"])
    cv.put(edge(beam), DARKWOOD["line"])
    cv.put(cv.box(b.ax, ly - 28, b.ax + 1, ly - 18), IRON["line"])
    # a weathervane on the front of the ridge
    A = b.roof["A"]
    cv.put(cv.box(int(A[0]), int(A[1]) - 16, int(A[0]) + 1, int(A[1])), IRON["line"])
    icon(cv, "star", A[0] + 0.5, A[1] - 21)
    b.top_y = min(b.top_y, int(A[1]) - 27)
    # hay bales by the wall
    side = b.x1 - 20 if h(sid, v, 5) < 0.5 else b.x0 + 20
    hay_bale_at(cv, side - 9, b.fy + 1)
    hay_bale_at(cv, side + 9, b.fy + 1)
    if h(sid, v, 6) < 0.6:
        hay_bale_at(cv, side, b.fy - 12)
    b.dcx = b.ax
    return b.done(f"barn {v}", b.ax)


def hay_bale_at(cv, cx, by, wd=18, ht=13):
    m = cv.box(cx - wd // 2, by - ht, cx + wd // 2, by)
    top = cv.box(cx - wd // 2, by - ht - 5, cx + wd // 2, by - ht)
    cv.put(m, THATCH["fill"])
    cv.put(top, THATCH["hi"])
    cv.put(m & (cv.X >= cx + wd // 2 - 5), THATCH["shade"])
    for x in range(cx - wd // 2 + 3, cx + wd // 2, 4):
        cv.put(m & (cv.X == x) & (cv.Y > by - ht + 2), THATCH["shade"])
    cv.put(m & ((cv.Y == by - ht + 3) | (cv.Y == by - 4)), THATCH["line"])
    cv.put(edge(m | top), THATCH["line"])


SLATE = mat((160, 178, 208), (142, 160, 192), (188, 202, 226), (106, 120, 156))
HOUSES, INNS, ITEMS, SMITHS, MAGICS, TAVERNS, ELDERS, CHURCHES = {}, {}, {}, {}, {}, {}, {}, {}


# ================================================================== props
def _prop(w, h_, below=6):
    cv = Cv(w, h_ + below)
    return cv, w // 2, h_


def cylinder(cv, cx, by, r, ht, mt, ry=None, top_mt=None):
    """An upright cylinder standing at (cx, by) seen in the 3/4 view: a round top, a front face shaded right."""
    ry = ry or r
    cy = by - ry
    top = cv.ell(cx, cy - ht, r, ry)
    body = (cv.box(cx - r, cy - ht, cx + r, cy) | cv.ell(cx, cy, r, ry)) & (cv.Y >= cy - ht)
    face = body & ~top
    cv.put(face, mt["fill"])
    cv.put(face & (cv.X >= cx + r * 0.45), mt["shade"])
    cv.put(face & (cv.X <= cx - r * 0.7), mt["hi"])
    tm = top_mt or mt
    cv.put(top, tm["hi"])
    cv.put(edge(body | top), mt["line"])
    cv.put(edge(top) & (cv.Y > cy - ht), mt["line"])
    return top, face


def well(style="farm", v=0):
    """A stone well with a little roof, a crank and a bucket."""
    cv, ax, ay = _prop(72, 96)
    st = S.get(style, S["farm"])
    stone = LSTONE if style == "castle" else STONE
    cx = ax
    r, ht = 19, 16
    top, face = cylinder(cv, cx, ay, r, ht, stone)
    for k, y in enumerate(range(ay - 6, ay - r - ht, -6)):
        off = (k % 2) * 5
        cv.put(face & (cv.Y == y), stone["shade"])
        for x in range(cx - r + off, cx + r, 10):
            cv.put(face & (cv.X == x) & (cv.Y > y) & (cv.Y < y + 6), stone["shade"])
    cy = ay - r - ht
    water = cv.ell(cx, cy, r - 5, r - 5)
    cv.put(water, (128, 150, 186))
    cv.put(water & (cv.Y < cy - (r - 5) + 3), (96, 110, 150))
    cv.put(edge(cv.ell(cx, cy, r - 4, r - 4)) & ~water, stone["line"])
    roof_mt = pick(st["roofs"], _sid(style, "well"), v)[1] if "roofs" in st else TERRA
    pt = cy - 30
    for px in (cx - r + 3, cx + r - 6):
        p = cv.box(px, pt, px + 3, cy + 4)
        cv.put(p, DARKWOOD["fill"])
        cv.put(edge(p), DARKWOOD["line"])
    ax_ = cv.box(cx - r + 6, pt + 10, cx + r - 6, pt + 12)
    cv.put(ax_, DARKWOOD["shade"])
    cv.put(cv.box(cx + r - 4, pt + 9, cx + r + 2, pt + 11), IRON["line"])
    cv.put(cv.box(cx + r + 1, pt + 9, cx + r + 3, pt + 16), IRON["line"])
    cv.put(cv.box(cx - 1, pt + 12, cx, cy - 6), (170, 150, 130))
    bk = cv.poly([(cx - 5, cy - 8), (cx + 5, cy - 8), (cx + 4, cy - 1), (cx - 4, cy - 1)])
    cv.put(bk, WOOD["fill"])
    cv.put(bk & (cv.X > cx + 1), WOOD["shade"])
    cv.put(edge(bk), WOOD["line"])
    rf = cv.poly([(cx - r - 5, pt + 2), (cx - r + 4, pt - 13), (cx + r - 4, pt - 13), (cx + r + 5, pt + 2)])
    cv.put(rf, roof_mt["fill"])
    cv.put(rf & (cv.Y < pt - 7), roof_mt["hi"])
    cv.put(rf & (cv.X > cx + r - 2), roof_mt["shade"])
    cv.put(rf & (cv.Y == pt - 3), roof_mt["shade"])
    cv.put(edge(rf), roof_mt["line"])
    return finish(cv, ax, ay, (1, 1), 62, "shear", name=f"well {v}")


def fountain(style="farm", v=0):
    """A round fountain two tiles across: a stone basin, a pedestal with a bowl, a jet of water."""
    cv, ax, ay = _prop(112, 150)
    stone = LSTONE if style in ("castle",) else (mat((240, 238, 232)) if style in ("port", "desert") else STONE)
    cx, R_, rim = ax, 44, 12
    cy = ay - R_ - 2
    top = cv.ell(cx, cy - rim, R_, R_ * 0.92)
    body = (cv.box(cx - R_, cy - rim, cx + R_, cy) | cv.ell(cx, cy, R_, R_ * 0.92)) & (cv.Y >= cy - rim)
    face = body & ~top
    cv.put(face, stone["fill"])
    cv.put(face & (cv.X >= cx + R_ * 0.5), stone["shade"])
    for x in range(cx - R_ + 9, cx + R_, 11):
        cv.put(face & (cv.X == x), stone["shade"])
    cv.put(top, stone["hi"])
    inner = cv.ell(cx, cy - rim, R_ - 6, R_ * 0.92 - 6)
    cv.put(inner, WATERC["fill"])
    cv.put(inner & (cv.Y < cy - rim - (R_ * 0.92 - 6) + 5), WATERC["shade"])
    for i in range(6):
        wx = cx - 26 + int(h(_sid(style, "ft"), v, i) * 50)
        wy = cy - rim - 18 + int(h(_sid(style, "ft"), v, i, 1) * 30)
        if inner[wy, wx] and inner[wy, wx + 4]:
            cv.put(cv.box(wx, wy, wx + 5, wy + 1), WATERC["hi"])
    cv.put(edge(body | top), stone["line"])
    cv.put(edge(inner), stone["line"])
    # the pedestal and its bowl
    pc = cy - rim
    ped = cv.box(cx - 5, pc - 34, cx + 6, pc + 2)
    cv.put(ped, stone["fill"])
    cv.put(ped & (cv.X >= cx + 2), stone["shade"])
    cv.put(edge(ped), stone["line"])
    ring = cv.ell(cx + 0.5, pc + 2, 9, 4) & ~cv.ell(cx + 0.5, pc + 1, 8, 3)
    cv.put(ring, WATERC["hi"])
    bowl = cv.ell(cx + 0.5, pc - 36, 16, 5) | (cv.ell(cx + 0.5, pc - 36, 16, 10) & (cv.Y > pc - 36))
    bowl &= cv.Y < pc - 28
    cv.put(bowl, stone["fill"])
    cv.put(bowl & (cv.X > cx + 6), stone["shade"])
    bw = cv.ell(cx + 0.5, pc - 36, 13, 3.5)
    cv.put(bw, WATERC["fill"])
    cv.put(edge(bowl), stone["line"])
    # the jet: a spout, a crown of drops, falls from the bowl's lip
    jet = cv.box(cx - 1, pc - 52, cx + 2, pc - 36)
    cv.put(jet, WATERC["hi"])
    cv.put(edge(jet) & (cv.X == cx + 1), WATERC["fill"])
    for k, (dx, dy) in enumerate(((-5, -54), (5, -54), (-8, -49), (8, -49), (0, -56))):
        cv.put(cv.box(cx + dx, pc + dy, cx + dx + 2, pc + dy + 2), WATERC["hi"])
    for sx in (cx - 15, cx + 15):
        f = cv.box(sx, pc - 32, sx + 2, pc - 4)
        cv.put(f, WATERC["hi"])
        cv.put(f & (cv.Y % 5 == 0), WATERC["fill"])
    return finish(cv, ax, ay, (2, 2), 0, "flat", name=f"fountain {v}")


def statue(style="farm", v=0):
    """A statue on a plinth. Even v: an astronomer raising a telescope; odd v: an armillary sphere."""
    cv, ax, ay = _prop(64, 120)
    stone = LSTONE if style == "castle" else mat((232, 228, 222), line=(150, 144, 146))
    bronze = mat((178, 206, 196), (156, 190, 180), (206, 228, 220), (104, 140, 132))   # verdigris
    cx = ax
    # the plinth: a base step, the block, a cap, its top seen from above
    for (w_, y0, y1, m_) in ((15, ay - 6, ay, "shade"), (12, ay - 30, ay - 6, "fill"), (14, ay - 34, ay - 30, "hi")):
        bx = cv.box(cx - w_, y0, cx + w_ + 1, y1)
        cv.put(bx, stone[m_])
        cv.put(bx & (cv.X >= cx + w_ - 3), stone["shade"])
        cv.put(edge(bx), stone["line"])
    topf = cv.box(cx - 14, ay - 42, cx + 15, ay - 34)
    cv.put(topf, stone["hi"])
    cv.put(edge(topf), stone["line"])
    plq = cv.box(cx - 7, ay - 24, cx + 8, ay - 14)
    cv.put(plq, BRASS["fill"])
    cv.put(edge(plq), BRASS["line"])
    cv.put(cv.box(cx - 4, ay - 20, cx + 5, ay - 19), BRASS["line"])
    base = ay - 38
    if v % 2 == 0:
        robe = cv.poly([(cx - 9, base), (cx - 6, base - 26), (cx + 6, base - 26), (cx + 9, base)])
        cv.put(robe, bronze["fill"])
        cv.put(robe & (cv.X > cx + 2), bronze["shade"])
        cv.put(robe & (cv.X == cx - 1) & (cv.Y > base - 20), bronze["shade"])
        cv.put(edge(robe), bronze["line"])
        head = cv.ell(cx + 0.5, base - 31, 4.5, 5)
        cv.put(head, bronze["fill"])
        cv.put(head & (cv.X > cx + 1), bronze["shade"])
        cv.put(edge(head), bronze["line"])
        arm = cv.seg(cx + 4, base - 22, cx + 11, base - 34, 3)
        cv.put(arm, bronze["fill"])
        tube = cv.seg(cx + 7, base - 33, cx + 19, base - 45, 4)
        cv.put(tube, bronze["hi"])
        cv.put(edge(tube | arm), bronze["line"])
        cv.put(cv.seg(cx - 4, base - 22, cx - 11, base - 14, 3), bronze["fill"])
        top_y = base - 48
    else:
        col = cv.box(cx - 2, base - 12, cx + 3, base)
        cv.put(col, bronze["shade"])
        cv.put(edge(col), bronze["line"])
        sc = base - 26
        globe = cv.ell(cx + 0.5, sc, 5, 5)
        cv.put(globe, (236, 214, 150))
        cv.put(globe & (cv.X > cx + 1), (216, 190, 124))
        cv.put(edge(globe), (170, 140, 80))
        for (rx, ry, rot) in ((14, 14, 0), (14, 5, 0.0), (5, 14, 0), (13, 6, 0.6)):
            ys, xs = cv.Y + 0.5 - sc, cv.X + 0.5 - (cx + 0.5)
            c_, s_ = math.cos(rot), math.sin(rot)
            u, w_ = xs * c_ + ys * s_, -xs * s_ + ys * c_
            ringm = np.abs((u / rx) ** 2 + (w_ / ry) ** 2 - 1) < 0.16
            cv.put(ringm, bronze["fill"])
            cv.put(ringm & (cv.X > cx + 4) & (cv.Y > sc), bronze["shade"])
        cv.put(cv.seg(cx - 12, sc + 12, cx + 13, sc - 13, 1), bronze["line"])
        top_y = base - 42
    return finish(cv, ax, ay, (1, 1), ay - top_y, "shear", name=f"statue {v}")


STALL_GOODS = ["fruit", "bread", "fish", "pots", "cloth", "veg"]


def market_stall(style="farm", v=0):
    """A market stall two tiles wide: a counter of goods under a striped awning on posts."""
    cv, ax, ay = _prop(110, 96)
    sid = _sid(style, "stall")
    cols = pick([((236, 150, 150), (250, 246, 238)), ((150, 196, 210), (250, 246, 238)),
                 ((240, 200, 120), (250, 246, 238)), ((176, 206, 162), (250, 246, 238)),
                 ((206, 176, 226), (250, 246, 238))], sid, v, 1)
    goods = STALL_GOODS[v % len(STALL_GOODS)]
    x0, x1 = ax - 46, ax + 46
    # back posts, the counter, the goods, front posts, the awning
    for px in (x0 + 2, x1 - 5):
        p = cv.box(px, ay - 74, px + 3, ay - 22)
        cv.put(p, WOOD["shade"])
        cv.put(edge(p), WOOD["line"])
    top = cv.box(x0, ay - 30, x1, ay - 20)
    front = cv.box(x0, ay - 20, x1, ay)
    cv.put(top, WOOD["hi"])
    cv.put(front, WOOD["fill"])
    for x in range(x0 + 8, x1, 8):
        cv.put(front & (cv.X == x), WOOD["shade"])
    cloth = cv.box(x0 + 1, ay - 20, x1 - 1, ay - 12)
    cv.put(cloth, cols[0])
    for x in range(x0 + 1, x1, 6):
        cv.put(cv.box(x + 2, ay - 13, x + 5, ay - 11), cols[0])
    cv.put(bot_of(cloth), dk(cols[0], 0.8))
    cv.put(edge(top | front), WOOD["line"])
    for i in range(12):
        gx = x0 + 6 + i * 7 + int(h(sid, v, 2, i) * 2)
        gy = ay - 27 - int(h(sid, v, 3, i) * 3)
        if goods in ("fruit", "veg"):
            c = pick([(240, 150, 150), (246, 206, 120), (176, 210, 150), (236, 180, 120)] if goods == "fruit" else
                     [(246, 190, 130), (180, 210, 150), (226, 160, 170), (240, 226, 170)], sid, v, 4, i)
            for (dx, dy) in ((0, 0), (3, -2)) if i % 3 else ((0, 0),):
                g = cv.ell(gx + dx, gy + dy, 3, 2.6)
                cv.put(g, c)
                cv.put(g & (cv.X > gx + dx), dk(c, 0.9))
                cv.put(edge(g), dk(c, 0.7, 1.2))
        elif goods == "bread":
            g = cv.ell(gx + 1, gy, 4, 2.5)
            cv.put(g, (236, 200, 150))
            cv.put(g & (cv.Y < gy - 1), (246, 222, 180))
            cv.put(edge(g), (176, 136, 100))
        elif goods == "fish":
            g = cv.ell(gx + 1, gy, 4.5, 1.8)
            cv.put(g, (190, 214, 230))
            cv.put(edge(g), (120, 146, 170))
        elif goods == "pots":
            if i % 2 == 0:
                g = cv.ell(gx + 2, gy - 1, 4, 4) | cv.box(gx, gy - 7, gx + 4, gy - 3)
                cv.put(g, (226, 170, 140))
                cv.put(g & (cv.X > gx + 2), (206, 150, 124))
                cv.put(edge(g), (160, 110, 90))
        elif goods == "cloth":
            if i % 2 == 0:
                c = pick([(206, 186, 236), (246, 190, 190), (180, 214, 224), (246, 226, 160)], sid, v, 5, i)
                g = cv.box(gx, gy - 4, gx + 8, gy + 3)
                cv.put(g, c)
                cv.put(g & (cv.Y == gy - 4), lt(c, 0.4))
                cv.put(edge(g), dk(c, 0.7, 1.2))
    for px in (x0 + 1, x1 - 4):
        p = cv.box(px, ay - 66, px + 3, ay)
        cv.put(p, WOOD["fill"])
        cv.put(p & (cv.X == px + 2), WOOD["shade"])
        cv.put(edge(p), WOOD["line"])
    aw = cv.poly([(x0 - 2, ay - 84), (x1 + 2, ay - 84), (x1 + 6, ay - 66), (x0 - 6, ay - 66)])
    for k, x in enumerate(range(x0 - 6, x1 + 7, 8)):
        cv.put(aw & (cv.X >= x) & (cv.X < x + 8), cols[k % 2])
    val = cv.box(x0 - 6, ay - 66, x1 + 7, ay - 62)
    for k, x in enumerate(range(x0 - 6, x1 + 7, 8)):
        sc = val & (cv.X >= x) & (cv.X < x + 8) & ~((cv.Y == ay - 63) & ((cv.X == x) | (cv.X == x + 7)))
        cv.put(sc, dk(cols[k % 2], 0.92))
    cv.put(edge(aw | val), dk(cols[0], 0.7, 1.2))
    cv.put(aw & (cv.Y == ay - 84), lt(cols[0], 0.3))
    return finish(cv, ax, ay, (2, 1), 44, "box", name=f"stall {goods}")


def notice_board(style="farm", v=0):
    """A notice board on two posts with a little roof, papers pinned to it."""
    cv, ax, ay = _prop(56, 76)
    sid = _sid(style, "notice")
    x0, x1 = ax - 20, ax + 20
    for px in (x0 + 2, x1 - 5):
        p = cv.box(px, ay - 62, px + 3, ay)
        cv.put(p, DARKWOOD["fill"])
        cv.put(edge(p), DARKWOOD["line"])
    bd = cv.box(x0, ay - 54, x1, ay - 26)
    cv.put(bd, WOOD["fill"])
    cv.put(bd & (cv.X >= x1 - 3), WOOD["shade"])
    cv.put(edge(bd), WOOD["line"])
    for i in range(5):
        px = x0 + 3 + int(h(sid, v, i) * 26)
        py = ay - 51 + int(h(sid, v, i, 1) * 14)
        pw, ph = 7 + int(h(sid, v, i, 2) * 4), 8 + int(h(sid, v, i, 3) * 4)
        pp = cv.box(px, py, min(px + pw, x1 - 2), min(py + ph, ay - 28))
        c = pick([(252, 250, 244), (250, 240, 214), (236, 244, 250)], sid, v, i, 4)
        cv.put(pp, c)
        for yy in range(py + 3, py + ph - 1, 2):
            cv.put(pp & (cv.Y == yy) & (cv.X > px) & (cv.X < px + pw - 2), (190, 186, 196))
        cv.put(cv.box(px + pw // 2, py, px + pw // 2 + 1, py + 1), (220, 120, 120))
    rf = cv.poly([(x0 - 5, ay - 54), (x0 + 1, ay - 64), (x1 - 1, ay - 64), (x1 + 5, ay - 54)])
    cv.put(rf, TERRA["fill"])
    cv.put(rf & (cv.Y < ay - 60), TERRA["hi"])
    cv.put(edge(rf), TERRA["line"])
    return finish(cv, ax, ay, (1, 1), 64, "shear", name="notice board")


def lamp_post(style="farm", v=0):
    """A lamp post: a wooden post with a hanging lantern (farm, swamp, snow, mine) or an iron one (castle, port,
    desert)."""
    cv, ax, ay = _prop(40, 84)
    iron = style in ("castle", "port", "desert")
    if iron:
        p = cv.box(ax - 1, ay - 58, ax + 2, ay)
        cv.put(p, IRON["fill"])
        cv.put(p & (cv.X == ax + 1), IRON["shade"])
        base = cv.box(ax - 4, ay - 8, ax + 5, ay)
        cv.put(base, IRON["fill"])
        cv.put(edge(base), IRON["line"])
        cv.put(edge(p), IRON["line"])
        lt_ = cv.poly([(ax - 5, ay - 70), (ax + 6, ay - 70), (ax + 4, ay - 58), (ax - 3, ay - 58)])
        cv.put(lt_, GLOW)
        cv.put(lt_ & (cv.X > ax + 1), mix(GLOW, (230, 200, 150), 0.5))
        cv.put(edge(lt_) | (lt_ & (cv.X == ax)), IRON["line"])
        cap = cv.poly([(ax - 7, ay - 70), (ax + 0.5, ay - 77), (ax + 8, ay - 70)])
        cv.put(cap, IRON["fill"])
        cv.put(edge(cap), IRON["line"])
        cv.put(cv.box(ax, ay - 81, ax + 1, ay - 77), IRON["line"])
        top = 81
    else:
        p = cv.box(ax - 2, ay - 64, ax + 2, ay)
        cv.put(p, DARKWOOD["fill"])
        cv.put(p & (cv.X == ax + 1), DARKWOOD["shade"])
        cv.put(edge(p), DARKWOOD["line"])
        arm = cv.box(ax - 2, ay - 64, ax + 14, ay - 61)
        cv.put(arm, DARKWOOD["fill"])
        cv.put(edge(arm), DARKWOOD["line"])
        cv.put(cv.seg(ax + 1, ay - 54, ax + 8, ay - 61), DARKWOOD["line"])
        cv.put(cv.box(ax + 10, ay - 61, ax + 11, ay - 57), IRON["line"])
        g = cv.box(ax + 7, ay - 55, ax + 15, ay - 45)
        cv.put(g, GLOW)
        cv.put(g & (cv.X >= ax + 12), mix(GLOW, (230, 200, 150), 0.5))
        cv.put(edge(g) | (g & (cv.X == ax + 11)), IRON["line"])
        cap = cv.box(ax + 6, ay - 57, ax + 16, ay - 54)
        cv.put(cap, IRON["fill"])
        cv.put(edge(cap), IRON["line"])
        top = 65
    return finish(cv, ax, ay, (1, 1), top, "shear", name="lamp post")


def bench(style="farm", v=0):
    """A wooden bench with a back."""
    cv, ax, ay = _prop(52, 30)
    wd = 40
    x0 = ax - wd // 2
    mt = WOOD if style != "castle" else GREYWOOD
    for lx in (x0 + 3, x0 + wd - 6):
        leg = cv.box(lx, ay - 26, lx + 3, ay)
        cv.put(leg, mt["shade"])
        cv.put(edge(leg), mt["line"])
    for y in (ay - 25, ay - 19):
        sl = cv.box(x0, y, x0 + wd, y + 4)
        cv.put(sl, mt["fill"])
        cv.put(sl & (cv.Y == y), mt["hi"])
        cv.put(edge(sl), mt["line"])
    seat = cv.box(x0 - 1, ay - 12, x0 + wd + 1, ay - 7)
    cv.put(seat, mt["hi"])
    cv.put(seat & (cv.Y >= ay - 9), mt["fill"])
    cv.put(edge(seat), mt["line"])
    return finish(cv, ax, ay, (1, 1), 26, "shear", name="bench")


def flower_bed(style="farm", v=0, w=2):
    """A planted bed lying on the ground: a border, soil, rows of flowers. w tiles long."""
    W_ = w * T - 6
    cv, ax, ay = _prop(W_ + 6, 44, below=2)
    sid = _sid(style, "bed")
    x0, x1 = ax - W_ // 2, ax + W_ // 2
    bd = cv.box(x0, ay - 38, x1, ay)
    cv.put(bd, (204, 176, 150))
    inner = cv.box(x0 + 4, ay - 34, x1 - 4, ay - 4)
    cv.put(inner, (186, 156, 132))
    cv.put(edge(bd), (150, 122, 102))
    cv.put(bd & ~inner & (cv.Y >= ay - 4), (184, 156, 130))
    cv.put(edge(inner), (166, 136, 114))
    palette = [pick(FLOWERS, sid, v, k) for k in range(3)]
    for row, y in enumerate(range(ay - 29, ay - 6, 8)):
        for k, x in enumerate(range(x0 + 8, x1 - 6, 7)):
            if h(sid, v, row, k, 1) < 0.12:
                continue
            c = palette[(row + (h(sid, v, row, k) < 0.25)) % 3]
            xx = x + (row % 2) * 3 + int((h(sid, v, row, k, 2) - 0.5) * 3)
            y = y + (1 if h(sid, v, row, k, 3) < 0.3 else 0) - (1 if h(sid, v, row, k, 3) > 0.8 else 0)
            leaves = cv.ell(xx + 1, y + 2, 3.5, 2.5)
            cv.put(leaves, LEAFC["fill"])
            cv.put(leaves & (cv.Y > y + 2), LEAFC["shade"])
            fl = cv.box(xx, y - 1, xx + 3, y + 2)
            cv.put(fl, c)
            cv.put(cv.box(xx + 1, y, xx + 2, y + 1), lt(c, 0.5) if c != (252, 250, 246) else (240, 210, 150))
    return finish(cv, ax, ay, (w, 1), 0, "flat", name="flower bed")


def crates(style="farm", v=0):
    """Two or three wooden crates, stacked."""
    cv, ax, ay = _prop(48, 50)
    mt = pick([WOOD, mat((220, 200, 170)), GREYWOOD], _sid(style, "crates"), v)
    crate_at(cv, ax - 8, ay, 16, mt)
    crate_at(cv, ax + 9, ay, 14, mt)
    if v % 2 == 0:
        crate_at(cv, ax - 6, ay - 21, 14, mt)
    return finish(cv, ax, ay, (1, 1), 40 if v % 2 == 0 else 20, "shear", name="crates")


def barrels(style="farm", v=0):
    """Two or three barrels."""
    cv, ax, ay = _prop(48, 44)
    barrel_at(cv, ax - 8, ay, 7, 17)
    barrel_at(cv, ax + 8, ay, 7, 17)
    if v % 2 == 0:
        barrel_at(cv, ax, ay - 16, 7, 14)
    return finish(cv, ax, ay, (1, 1), 34 if v % 2 == 0 else 20, "shear", name="barrels")


def sacks(style="farm", v=0):
    """Three or four grain sacks slumped together."""
    cv, ax, ay = _prop(48, 34)
    for (dx, dy, r) in ((-10, 0, 7), (3, 0, 8), (15, 0, 6), (-3, -11, 7))[: 3 + v % 2]:
        sack_at(cv, ax + dx, ay + dy, r)
    return finish(cv, ax, ay, (1, 1), 20, "shear", name="sacks")


def cart(style="farm", v=0):
    """A two-wheeled hand cart seen from the side, loaded with hay, sacks or pumpkins."""
    cv, ax, ay = _prop(96, 60)
    sid = _sid(style, "cart")
    load = ["hay", "sacks", "pumpkins", "empty"][v % 4]
    x0, x1 = ax - 30, ax + 30
    # handles to the left
    cv.put(cv.seg(x0 - 14, ay - 14, x0 + 2, ay - 20, 3), WOOD["fill"])
    cv.put(edge(cv.seg(x0 - 14, ay - 14, x0 + 2, ay - 20, 3)), WOOD["line"])
    box_ = cv.box(x0, ay - 36, x1, ay - 16)
    if load == "hay":
        hay = cv.ell(ax, ay - 36, 30, 12) & (cv.Y < ay - 30)
        cv.put(hay, THATCH["fill"])
        cv.put(hay & (cv.Y < ay - 42), THATCH["hi"])
        for x in range(x0 + 3, x1, 4):
            cv.put(hay & (cv.X == x) & (cv.Y > ay - 44 + (x % 3)), THATCH["shade"])
        cv.put(edge(hay), THATCH["line"])
    elif load == "sacks":
        for dx in (-18, -6, 6, 18):
            sack_at(cv, ax + dx, ay - 31, 6)
    elif load == "pumpkins":
        for dx in (-17, -3, 11):
            pm = cv.ell(ax + dx, ay - 38, 7, 5.5)
            cv.put(pm, (242, 184, 128))
            cv.put(pm & (cv.X > ax + dx + 2), (226, 164, 112))
            cv.put(pm & (np.abs(cv.X - (ax + dx)) < 1), (226, 164, 112))
            cv.put(edge(pm), (178, 122, 86))
            cv.put(cv.box(ax + dx, ay - 45, ax + dx + 2, ay - 42), LEAFC["line"])
    cv.put(box_, WOOD["fill"])
    for y in (ay - 30, ay - 23):
        cv.put(box_ & (cv.Y == y), WOOD["shade"])
    cv.put(box_ & (cv.Y == ay - 36), WOOD["hi"])
    cv.put(edge(box_), WOOD["line"])
    for px in (x0 + 2, x1 - 5):
        cv.put(cv.box(px, ay - 40, px + 3, ay - 16), WOOD["shade"])
    wc, wr = ax + 4, 13
    wheel = cv.ell(wc, ay - wr, wr, wr) & ~cv.ell(wc, ay - wr, wr - 3, wr - 3)
    cv.put(wheel, DARKWOOD["fill"])
    cv.put(edge(cv.ell(wc, ay - wr, wr, wr)), DARKWOOD["line"])
    for k in range(4):
        a = k * math.pi / 4
        cv.put(cv.seg(wc - math.cos(a) * (wr - 2), ay - wr - math.sin(a) * (wr - 2),
                      wc + math.cos(a) * (wr - 2), ay - wr + math.sin(a) * (wr - 2), 1), DARKWOOD["line"])
    hub = cv.ell(wc, ay - wr, 2.5, 2.5)
    cv.put(hub, IRON["fill"])
    leg = cv.box(x0 - 2, ay - 16, x0 + 1, ay)
    cv.put(leg, WOOD["shade"])
    cv.put(edge(leg), WOOD["line"])
    return finish(cv, ax, ay, (2, 1), 40, "shear", name=f"cart {load}")


def laundry_line(style="farm", v=0):
    """Two posts two tiles apart, a sagging line, washing hung out to dry."""
    cv, ax, ay = _prop(110, 64)
    sid = _sid(style, "laundry")
    x0, x1 = ax - 46, ax + 46
    for px in (x0, x1 - 3):
        p = cv.box(px, ay - 56, px + 3, ay)
        cv.put(p, WOOD["fill"])
        cv.put(edge(p), WOOD["line"])
        cv.put(cv.box(px - 3, ay - 56, px + 6, ay - 53), WOOD["fill"])
    ly = lambda x: ay - 54 + 6 * (1 - ((x - ax) / 46.0) ** 2)
    for x in range(x0 + 3, x1 - 3):
        cv.put(cv.box(x, int(ly(x)), x + 1, int(ly(x)) + 1), (170, 160, 160))
    x = x0 + 7
    i = 0
    while x < x1 - 14:
        kind = pick(["shirt", "sheet", "sock", "shirt", "towel"], sid, v, i)
        c = pick([(246, 196, 196), (186, 210, 236), (250, 248, 240), (246, 230, 170), (196, 222, 186),
                  (214, 196, 236)], sid, v, i, 1)
        y = int(ly(x + 6))
        if kind == "shirt":
            m = cv.poly([(x, y), (x + 14, y), (x + 15, y + 6), (x + 12, y + 6), (x + 12, y + 17), (x + 2, y + 17),
                         (x + 2, y + 6), (x - 1, y + 6)])
            wd = 16
        elif kind == "sheet":
            m = cv.box(x, y, x + 20, y + 24)
            wd = 21
        elif kind == "towel":
            m = cv.box(x, y, x + 10, y + 15)
            wd = 11
        else:
            m = cv.box(x, y, x + 4, y + 9) | cv.box(x, y + 6, x + 7, y + 10)
            wd = 8
        cv.put(m, c)
        cv.put(m & (cv.X >= x + wd - 4), dk(c, 0.92))
        cv.put(m & (cv.Y == y), (150, 140, 140))
        cv.put(edge(m), dk(c, 0.7, 1.2))
        x += wd + 3
        i += 1
    return finish(cv, ax, ay, (2, 1), 56, "shear", name="laundry line")


def woodpile(style="farm", v=0):
    """Split logs stacked in a pyramid, a chopping block with an axe."""
    cv, ax, ay = _prop(64, 44)
    woodstack_at(cv, ax - 24, ay, 36, 4 if v % 2 == 0 else 3)
    stump = cv.box(ax + 16, ay - 12, ax + 28, ay) | cv.ell(ax + 22, ay - 12, 6, 2.5)
    cv.put(stump, WOOD["fill"])
    cv.put(cv.ell(ax + 22, ay - 12, 5, 2), (232, 214, 186))
    cv.put(edge(stump), WOOD["line"])
    cv.put(cv.seg(ax + 20, ay - 13, ax + 27, ay - 25, 2), DARKWOOD["fill"])
    hd = cv.poly([(ax + 24, ay - 29), (ax + 31, ay - 27), (ax + 29, ay - 21)])
    cv.put(hd, IRON["hi"])
    cv.put(edge(hd), IRON["line"])
    return finish(cv, ax, ay, (1, 1), 26, "shear", name="woodpile")


def haystack(style="farm", v=0):
    """A round stack of hay: straight sides, a domed top with a pole through it, a skirt of loose hay."""
    cv, ax, ay = _prop(60, 70)
    sid = _sid(style, "hay")
    r = 21 + int(h(sid, v) * 4)
    side_h = 18 + int(h(sid, v, 1) * 6)
    base = cv.box(ax - r, ay - 6 - side_h, ax + r + 1, ay - 6) | cv.ell(ax + 0.5, ay - 6, r + 0.5, 6)
    cap = cv.ell(ax + 0.5, ay - 6 - side_h, r + 0.5, r * 1.05) & (cv.Y <= ay - 6 - side_h)
    hm = (base | cap) & (cv.Y < ay)
    pole = cv.box(ax, ay - 6 - side_h - int(r * 1.05) - 10, ax + 2, ay - 6 - side_h - int(r * 1.05) + 4)
    cv.put(hm, THATCH["fill"])
    cv.put(hm & (cv.X > ax + r * 0.45), THATCH["shade"])
    cv.put(cap & (cv.X < ax - r * 0.2) & (cv.Y < ay - 6 - side_h - 4), THATCH["hi"])
    # the band where the dome meets the sides, and a few combed strands
    band = hm & (np.abs(cv.Y - (ay - 6 - side_h)) <= 1)
    cv.put(band, THATCH["shade"])
    for i in range(16):
        sx = ax - r + 3 + int(h(sid, v, i, 2) * (2 * r - 6))
        sy = ay - 6 - side_h - int(r * 0.9) + int(h(sid, v, i, 3) * (side_h + r * 0.8))
        if hm[sy, sx] and hm[min(sy + 4, cv.H - 1), sx]:
            cv.put(cv.box(sx, sy, sx + 1, sy + 4), THATCH["shade"] if sx < ax + r * 0.45 else THATCH["line"])
    cv.put(edge(hm), THATCH["line"])
    # loose hay at its foot
    for i in range(7):
        sx = ax - r - 3 + int(h(sid, v, i, 4) * (2 * r + 6))
        cv.put(cv.seg(sx, ay - 1, sx + (2 if i % 2 else -2), ay - 4), THATCH["hi"])
    cv.put(pole, DARKWOOD["fill"])
    cv.put(edge(pole), DARKWOOD["line"])
    return finish(cv, ax, ay, (1, 1), 6 + side_h + int(r * 1.05), "shear", name="haystack")


def signpost(style="farm", v=0):
    """A signpost with two arrow boards."""
    cv, ax, ay = _prop(56, 64)
    p = cv.box(ax - 2, ay - 56, ax + 2, ay)
    cv.put(p, DARKWOOD["fill"])
    cv.put(p & (cv.X == ax + 1), DARKWOOD["shade"])
    cv.put(edge(p), DARKWOOD["line"])
    for k, (y, d) in enumerate(((ay - 52, 1), (ay - 38, -1))):
        if v % 2 == 1 and k == 1:
            d = 1
        x0 = ax - 4 if d > 0 else ax - 22
        x1 = ax + 22 if d > 0 else ax + 4
        pts = [(x0, y), (x1 - 5 if d > 0 else x1, y), (x1 if d > 0 else x1, y + 5), (x1 - 5 if d > 0 else x1, y + 10),
               (x0, y + 10)] if d > 0 else [(x0 + 5, y), (x1, y), (x1, y + 10), (x0 + 5, y + 10), (x0, y + 5)]
        bd = cv.poly(pts)
        cv.put(bd, WOOD["fill"])
        cv.put(bd & (cv.Y == y + 1), WOOD["hi"])
        cv.put(cv.box(x0 + 5, y + 4, x1 - 6, y + 5) & bd, WOOD["shade"])
        cv.put(cv.box(x0 + 7, y + 7, x1 - 9, y + 8) & bd, WOOD["shade"])
        cv.put(edge(bd), WOOD["line"])
    cv.put(cv.box(ax - 3, ay - 58, ax + 3, ay - 55), DARKWOOD["line"])
    return finish(cv, ax, ay, (1, 1), 58, "shear", name="signpost")


# ================================================================== the other regions
SLATE2 = mat((146, 164, 200), (130, 148, 186), (176, 192, 220), (96, 110, 148))
SLATE3 = mat((172, 182, 214), (154, 164, 200), (198, 206, 230), (112, 120, 160))
TEAL_TILE = mat((150, 206, 200), (130, 190, 186), (186, 228, 222), (90, 146, 144))
BLUE_TILE = mat((156, 188, 228), (138, 170, 214), (190, 212, 240), (98, 128, 172))
WHITEWASH = mat((248, 248, 244), (232, 234, 236), (255, 255, 255), (168, 174, 186))
ADOBE = mat((236, 208, 172), (220, 190, 154), (246, 228, 202), (178, 142, 112))
SANDST = mat((240, 222, 188), (224, 204, 170), (250, 238, 214), (184, 158, 124))
ROSE_ADOBE = mat((238, 204, 184), (222, 184, 166), (248, 226, 212), (180, 138, 122))
LOGS = mat((208, 172, 140), (188, 152, 122), (226, 198, 168), (140, 108, 86))
LOG_ENDS = mat((234, 212, 180), (216, 190, 158), (246, 232, 208), (160, 128, 100))
REED = mat((210, 210, 156), (192, 192, 138), (228, 228, 186), (146, 146, 102))
SWAMPWOOD = mat((200, 196, 172), (182, 178, 156), (220, 216, 196), (130, 126, 112))
BRICK = mat((224, 168, 148), (208, 150, 132), (240, 196, 180), (166, 110, 96))
TIN = mat((198, 206, 218), (178, 186, 202), (224, 230, 238), (126, 134, 156), rust=(228, 184, 156))
PINEWOOD = mat((222, 200, 168), (204, 180, 148), (238, 222, 196), (152, 124, 98))


def _snow_roof(b):
    snow_on(b, seed=b.seed)


def _stilts(b):
    """Swamp: the house stands on posts in the water, a ladder up to a little landing at its door."""
    cv = b.cv
    lift = b.lift
    for k, x in enumerate(range(b.x0 + 6, b.x1, max(24, (b.W - 12) // max(b.w, 1)))):
        if x > b.x1 - 6:
            break
        p = cv.box(x - 3, b.fb, x + 3, b.fy + 2)
        cv.put(p, SWAMPWOOD["shade"])
        cv.put(p & (cv.X == x - 3), SWAMPWOOD["fill"])
        cv.put(edge(p), SWAMPWOOD["line"])
        ring = cv.ell(x, b.fy + 2, 7, 2.4) & ~cv.ell(x, b.fy + 1.5, 5, 1.6)
        cv.put(ring, (236, 244, 250))
    for x in (b.x1 - 3,):
        p = cv.box(x - 3, b.fb, x + 3, b.fy + 2)
        cv.put(p, SWAMPWOOD["shade"])
        cv.put(edge(p), SWAMPWOOD["line"])
    beam = cv.box(b.x0 - 2, b.fb, b.x1 + 2, b.fb + 5)
    cv.put(beam, SWAMPWOOD["fill"])
    cv.put(beam & (cv.Y == b.fb + 4), SWAMPWOOD["shade"])
    cv.put(edge(beam), SWAMPWOOD["line"])
    # a ladder from the door down to the water
    lx0, lx1 = b.dcx - 10, b.dcx + 10
    for x in (lx0, lx1 - 3):
        r_ = cv.box(x, b.fb - 2, x + 3, b.fy + 4)
        cv.put(r_, WOOD["fill"])
        cv.put(edge(r_), WOOD["line"])
    for y in range(b.fb + 4, b.fy + 2, 6):
        cv.put(cv.box(lx0 + 3, y, lx1 - 3, y + 2), WOOD["hi"])
        cv.put(cv.box(lx0 + 3, y + 2, lx1 - 3, y + 3), WOOD["line"])
    lantern_at(cv, b.dcx + 22, b.fb - 50, 1)


def _vigas(b):
    """Desert: beam ends poking through the wall under the parapet, a striped awning or cloth at the door,
    jars by the wall, a ladder to the roof."""
    cv = b.cv
    R = b.R
    y = b.yw + 7
    for k, x in enumerate(range(b.x0 + 10, b.x1 - 6, 20)):
        vb = cv.box(x, y, x + 5, y + 4)
        cv.put(vb, DARKWOOD["fill"])
        cv.put(vb & (cv.X == x + 4), DARKWOOD["shade"])
        cv.put(edge(vb), DARKWOOD["line"])
        cv.tint(cv.box(x + 1, y + 4, x + 6, y + 7), SHADOW, 50)
    cols = pick([((236, 150, 150), (250, 236, 200)), ((130, 196, 190), (250, 240, 214)),
                 ((240, 196, 110), (236, 150, 150)), ((176, 160, 220), (250, 240, 214))], b.seed, 300)
    if R(301) < 0.6:
        awning(b, b.dcx - 26, b.dcx + 26, b.fb - 62, 12, cols, stripe=7)
    if R(302) < 0.7:
        side = b.x0 + 14 if b.dcx > b.ax else b.x1 - 14
        for k, dx in enumerate((-6, 6)):
            jar = cv.ell(side + dx, b.fy - 7, 6, 7) | cv.box(side + dx - 2, b.fy - 16, side + dx + 3, b.fy - 12)
            c = pick([(226, 170, 140), (230, 196, 150), (150, 196, 200)], b.seed, 303, k)
            cv.put(jar, c)
            cv.put(jar & (cv.X > side + dx + 1), dk(c, 0.9))
            cv.put(edge(jar), dk(c, 0.68, 1.2))
    if b.shape == "flat":
        top = b.roof["top"]
        wm = getattr(b, "wall_mt", ADOBE)
        # faint cracks in the roof's render
        for k in range(3):
            px = b.x0 + 12 + int(R(306, k) * (b.W - 30))
            py = top + 12 + int(R(307, k) * max(b.Db - 30, 1))
            cv.put(cv.seg(px, py, px + 5, py + 2) | cv.seg(px + 5, py + 2, px + 9, py + 1), wm["fill"])
        # a stair hut onto the roof
        if R(308) < 0.75 and b.W >= 144:
            hx = b.x0 + 26 + int(R(309) * (b.W - 70))
            hy = top + 26
            hut = cv.box(hx - 14, hy - 16, hx + 15, hy + 6)
            cv.put(hut, wm["fill"])
            cv.put(hut & (cv.X > hx + 9), wm["shade"])
            cv.put(edge(hut), wm["line"])
            ht = cv.box(hx - 14, hy - 24, hx + 15, hy - 16)
            cv.put(ht, wm["hi"])
            cv.put(edge(ht), wm["line"])
            dr = cv.box(hx - 5, hy - 10, hx + 6, hy + 6) | cv.ell(hx + 0.5, hy - 10, 5.5, 5)
            cv.put(dr & (cv.Y < hy + 6), DOORWAY)
            cv.tint(cv.box(hx + 15, hy - 14, hx + 21, hy + 8), SHADOW, 50)
        # jars along the parapet
        for k in range(1 + int(R(310) * 3)):
            px = b.x0 + 12 + int(R(311, k) * (b.W - 26))
            py = b.yw - 10 - int(R(312, k) * 8)
            c = pick([(226, 170, 140), (150, 196, 200), (236, 206, 150)], b.seed, 313, k)
            pot = cv.ell(px, py, 4.5, 4.5) | cv.box(px - 2, py - 7, px + 3, py - 3)
            cv.put(pot, c)
            cv.put(pot & (cv.X > px + 1), dk(c, 0.9))
            cv.put(edge(pot), dk(c, 0.68, 1.2))
        # a rug hung over the front parapet
        if R(314) < 0.5:
            rx = b.x0 + 20 + int(R(315) * (b.W - 60))
            c1, c2 = pick([((226, 140, 150), (246, 214, 150)), ((140, 170, 214), (246, 230, 200)),
                           ((176, 150, 214), (240, 200, 140))], b.seed, 316)
            rug = cv.box(rx, b.yw - 8, rx + 22, b.yw + 14)
            cv.put(rug, c1)
            cv.put(rug & ((cv.Y == b.yw + 2) | (cv.Y == b.yw + 8)), c2)
            cv.put(rug & ((cv.X == rx + 3) | (cv.X == rx + 18)), c2)
            for x in range(rx + 1, rx + 22, 2):
                cv.put(cv.box(x, b.yw + 14, x + 1, b.yw + 16), c2)
            cv.put(edge(rug), dk(c1, 0.7, 1.2))


def _false_front(b):
    """Mining town: a tall board false front over the gable, with a cornice and a name board."""
    if b.R(320) < 0.4 or b.shape not in ("front", "gable"):
        return
    cv = b.cv
    F = int(b.rise * 0.9) + 10 if b.shape == "front" else 34
    m = cv.box(b.x0, b.yw - F, b.x1, b.yw + 4)
    mt = b.wall_mt
    cv.put(m, mt["fill"])
    tex_planks(b, cv, m, mt, b.x0, b.yw - F, b.x1, b.yw + 4, b.seed + 5)
    cv.put(edge(m), mt["line"])
    cor = cv.box(b.x0 - 4, b.yw - F - 6, b.x1 + 4, b.yw - F)
    cv.put(cor, mt["hi"])
    cv.put(cor & (cv.Y == b.yw - F + -2), mt["shade"])
    cv.put(edge(cor), mt["line"])
    for x in range(b.x0 + 4, b.x1 - 4, 16):
        br = cv.box(x, b.yw - F, x + 3, b.yw - F + 4)
        cv.put(br, mt["shade"])
    nb = cv.box(b.ax - 34, b.yw - F + 8, b.ax + 34, b.yw - F + 22)
    cv.put(nb, (240, 230, 206))
    cv.put(edge(nb), (150, 120, 98))
    for k, x in enumerate(range(b.ax - 28, b.ax + 26, 6)):
        if b.R(321, k) < 0.75:
            cv.put(cv.box(x, b.yw - F + 13, x + 4, b.yw - F + 17), (150, 120, 110))
    eave_shadow(b, b.yw + 4)
    b.top_y = min(b.top_y, b.yw - F - 6)


S["castle"] = dict(
    walls=[LSTONE, mat((240, 236, 244)), mat((236, 232, 226)), mat((232, 228, 240))],
    wall_kinds=["stone", "plaster", "timber", "stone"],
    lower=[LSTONE], lower_kind="stone",
    beam=mat((178, 162, 174), line=(122, 106, 120)), plinth=LSTONE,
    roofs=[("slate", SLATE), ("slate", SLATE2), ("slate", SLATE3)],
    shapes=["gable", "hip", "front", "gable"],
    doors=[mat((150, 162, 204)), DARKWOOD, mat((190, 150, 172))],
    door_kinds=["arch", "double_arch", "panel"],
    trim=mat((238, 234, 244), line=(150, 144, 170)),
    shutters=[mat((170, 184, 222)), None, mat((206, 176, 200))],
    win_kinds=["arch", "cross", "tall"],
    chimney=LSTONE, chimney_thatch=LSTONE, door_trim=LSTONE,
    gable=mat((240, 236, 244)), gable_kind="plaster", barge=LSTONE,
    sign=mat((236, 230, 244), line=(130, 120, 160)), flower_p=0.35,
    church_walls=[LSTONE], church_kind="stone", church_roofs=[("slate", SLATE2), ("slate", SLATE)], church_w=5,
    church_trim=LSTONE,
    foot=["flowers", "bush", "barrel", "flowers"],
)
S["port"] = dict(
    walls=[WHITEWASH, mat((246, 244, 236)), mat((244, 246, 250)), mat((248, 240, 232))],
    wall_kinds=["plaster"], plinth=mat((176, 200, 230)),
    roofs=[("tile", TEAL_TILE), ("tile", BLUE_TILE), ("tile", TERRA)],
    shapes=["hip", "gable", "hip", "flat"],
    doors=[mat((120, 186, 184)), mat((128, 160, 212)), DARKWOOD],
    door_kinds=["arch", "arch", "plank"],
    trim=mat((250, 250, 248), line=(166, 174, 190)),
    shutters=[mat((150, 190, 228)), mat((140, 200, 196)), None],
    win_kinds=["arch", "cross"],
    chimney=WHITEWASH, chimney_thatch=WHITEWASH, door_trim=WHITEWASH, beam=None,
    gable=WHITEWASH, gable_kind="plaster", barge=WHITEWASH, sign=mat((240, 248, 250), line=(100, 140, 170)),
    foot=["crate", "barrel", "flowers", "bush"], rim=WHITEWASH, flower_p=0.55,
    flat_roof=mat((236, 234, 226), hi=(240, 238, 230)),
)
S["desert"] = dict(
    walls=[ADOBE, SANDST, ROSE_ADOBE],
    wall_kinds=["adobe"], plinth=None,
    roofs=[("flat", SANDST), ("flat", ADOBE)],
    shapes=["flat"],
    doors=[mat((130, 190, 190)), mat((150, 160, 214)), DARKWOOD],
    door_kinds=["arch", "arch_open", "plank"],
    trim=mat((246, 234, 212), line=(180, 150, 120)),
    shutters=[mat((140, 196, 196)), None, None],
    win_kinds=["arch", "arch", "plain"],
    chimney=ADOBE, chimney_p=0.0, door_trim=SANDST, beam=None,
    sign=mat((248, 236, 210), line=(170, 130, 100)), hook=_vigas, flower_p=0.0,
    foot=["crate", "flowers"],
)
S["snow"] = dict(
    walls=[LOGS, mat((200, 168, 142), (182, 150, 124), (220, 194, 168), (136, 106, 86))],
    wall_kinds=["logs"], plinth=STONE,
    roofs=[("shingle", mat((176, 160, 158))), ("shingle", mat((166, 164, 182)))],
    shapes=["gable", "gable", "front"],
    doors=[DARKWOOD, mat((196, 132, 124)), mat((140, 160, 196))],
    door_kinds=["plank", "plank", "arch"],
    trim=mat((236, 220, 196), line=(150, 120, 98)),
    shutters=[mat((206, 140, 132)), mat((150, 172, 204)), None],
    win_kinds=["cross", "four"],
    chimney=STONE, chimney_thatch=STONE, chimney_tall=8, chimney_w=16, smoke=True, steep=12,
    door_trim=PINEWOOD, beam=None, gable=LOGS, gable_kind="planks", barge=PINEWOOD,
    sign=mat((236, 220, 196), line=(140, 110, 90)), roof_hook=_snow_roof, flower_p=0.0,
    foot=["wood", "wood", "barrel"], build=dict(lit=True),
)
S["swamp"] = dict(
    walls=[SWAMPWOOD, REED, mat((206, 200, 180))],
    wall_kinds=["boards", "planks"], plinth=None,
    roofs=[("reed", REED), ("thatch", THATCH_OLD)],
    shapes=["gable", "hip", "front"],
    doors=[GREYWOOD, DARKWOOD],
    door_kinds=["plank"],
    trim=SWAMPWOOD, shutters=[None, GREYWOOD],
    win_kinds=["cross", "plain"],
    chimney=STONE, chimney_thatch=STONE, chimney_p=0.3, door_trim=SWAMPWOOD, beam=None,
    gable=SWAMPWOOD, gable_kind="boards", barge=SWAMPWOOD, sign=mat((226, 220, 196), line=(130, 126, 100)),
    hook=_stilts, build=dict(lift=24), flower_p=0.0, foot=[],
)
S["mine"] = dict(
    walls=[BRICK, GREYWOOD, mat((222, 204, 180)), mat((214, 176, 160))],
    wall_kinds=["brick", "planks", "planks", "brick"], plinth=STONE,
    roofs=[("tin", TIN), ("tin", TIN), ("shingle", mat((188, 172, 164)))],
    shapes=["gable", "front", "front"],
    doors=[GREYWOOD, DARKWOOD, mat((190, 140, 126))],
    door_kinds=["plank", "panel"],
    trim=mat((238, 228, 212), line=(150, 130, 112)),
    shutters=[None, None, GREYWOOD],
    win_kinds=["cross", "four"],
    chimney=BRICK, chimney_thatch=BRICK, door_trim=GREYWOOD, beam=None,
    gable=GREYWOOD, gable_kind="boards", barge=GREYWOOD, sign=mat((238, 228, 212), line=(140, 116, 98)),
    hook=_false_front, flower_p=0.0, foot=["barrel", "crate", "wood"],
    church_walls=[mat((238, 230, 214)), GREYWOOD], church_kind="planks",
    church_roofs=[("tin", TIN), ("shingle", mat((188, 172, 164)))], church_trim=GREYWOOD,
)


def _house_sized(style, v, size, n_big=2):
    sid = _sid(style, "house", size)
    if size == "small":
        w, d, n = 3, 2, 1
    elif size == "medium":
        w, d, n = 4, 2, 1
    else:
        w, d, n = 5, 3, n_big
    return w, d, n


def _house_castle(v, size):
    """Capital townhouses: two storeys, often stone below and plaster or timber above."""
    w, d = {"small": (3, 2), "medium": (4, 2), "large": (5, 3)}[size]
    b = _build("castle", v * 3 + len(size), w, d, 2, role="house", lower=h(_sid("castle", size), v) < 0.6)
    if h(_sid("castle", size), v, 2) < 0.5:
        banner_on(b, b.x0 + 14 if b.dcx > b.ax else b.x1 - 14, b.floor_y - 44, v)
    foot_details(b, b.st, b.R, [(b.dcx - 24, b.dcx + 24)])
    return b.done(f"townhouse {size} {v}", b.dcx)


def _house_generic(style):
    def f(v, size):
        w, d, n = _house_sized(style, v, size, 2 if style not in ("snow", "swamp", "desert") else 1)
        if style == "swamp":
            w, d = {"small": (2, 2), "medium": (3, 2), "large": (4, 2)}[size]
        if style == "desert" and size == "large":
            n = 2
        b = _build(style, v * 3 + len(size), w, d, n, role="house")
        foot_details(b, b.st, b.R, [(b.dcx - 24, b.dcx + 24)])
        return b.done(f"house {size} {v}", b.dcx)
    return f


for _st in ("port", "desert", "snow", "swamp", "mine"):
    HOUSES[_st] = _house_generic(_st)
HOUSES["castle"] = _house_castle


def banner_on(b, x, y, v=0, cols=None):
    """A long banner hanging on a facade from a short pole: a star on it."""
    cv = b.cv
    cols = cols or pick([((226, 150, 162), (250, 222, 150)), ((150, 170, 222), (250, 222, 150)),
                         ((176, 150, 214), (250, 232, 170))], 777, v)
    pole = cv.box(x - 9, y, x + 10, y + 2)
    cv.put(pole, BRASS["line"])
    bn = cv.poly([(x - 7, y + 2), (x + 8, y + 2), (x + 8, y + 36), (x + 0.5, y + 30), (x - 7, y + 36)])
    cv.put(bn, cols[0])
    cv.put(bn & (cv.X >= x + 5), dk(cols[0], 0.9))
    cv.put(bn & ((cv.X == x - 5) | (cv.X == x + 6)) & (cv.Y < y + 30), cols[1])
    cv.put(edge(bn), dk(cols[0], 0.68, 1.2))
    icon(cv, "star", x + 0.5, y + 14)


def smith(style="farm", v=0):
    """The smithy (weapons and armour together): an anvil on its sign, a forge chimney that smokes, a rack of
    blades and an armour stand outside."""
    return SMITHS.get(style, _smith)(v, "smith", style)


def _smith(v, kind="smith", style="farm"):
    sid = _sid(style, "smith")
    st = S[style]
    dc = 1 if v % 2 == 0 else 3
    w = 5
    b = _build(style, v, w, 2 if style != "castle" else 3, 1 if style != "castle" else 2, role="smith", door_col=dc,
               wall_h=80 if style != "castle" else None, flowers=False, shutters=None, chimney=False,
               door_kind="open" if style in ("mine", "desert", "farm") else "double", door_w=36,
               shape=None if style in ("desert",) else ("gable" if b_shape_ok(style) else None), win_p=0.6)
    cv = b.cv
    # a wide forge chimney that smokes
    if b.shape != "flat":
        cx_ = b.col_x(w - 1 if dc < 2 else 0)
        chimney(b, cx_, st.get("chimney") or BRICK, tall=24, wd=18, seed=v, smoke=True)
    else:
        top = b.roof["top"]
        cx_ = b.col_x(w - 1 if dc < 2 else 0)
        stack = cv.box(cx_ - 8, top - 18, cx_ + 8, top + 22)
        cv.put(stack, b.wall_mt["fill"])
        cv.put(stack & (cv.X > cx_ + 3), b.wall_mt["shade"])
        cv.put(edge(stack), b.wall_mt["line"])
        cv.put(cv.box(cx_ - 6, top - 18, cx_ + 6, top - 14), (120, 104, 110))
        puff(cv, cx_ + 2, top - 22, v)
        b.top_y = min(b.top_y, top - 50)
    # the forge's glow in the doorway, an anvil, the rack and an armour stand
    other = b.col_x(w - 1 if dc < 2 else 0)
    rack_at(cv, other - 10, b.fy + 1, v)
    armour_at(cv, b.col_x(2), b.fy + 1) if dc != 2 else None
    an = cv.poly([(b.dcx + 26, b.fy - 13), (b.dcx + 44, b.fy - 13), (b.dcx + 40, b.fy - 9), (b.dcx + 37, b.fy - 9),
                  (b.dcx + 38, b.fy - 3), (b.dcx + 41, b.fy), (b.dcx + 29, b.fy), (b.dcx + 32, b.fy - 3),
                  (b.dcx + 33, b.fy - 9), (b.dcx + 28, b.fy - 9)])
    cv.put(an, IRON["fill"])
    cv.put(an & (cv.Y < b.fy - 11), IRON["hi"])
    cv.put(edge(an), IRON["line"])
    _sign_for(b, "anvil")
    return b.done(f"smithy {v}", b.dcx)


def b_shape_ok(style):
    return style not in ("desert",)


def library(style="castle", v=0):
    """The capital's library: a wide stone hall, tall arched windows, a columned porch, a book on its sign, a
    little observatory dome on the roof."""
    sid = _sid(style, "library")
    st = S[style]
    w, d = 6, 3
    b = Bld(w, d, 96, seed=sid + v)
    b.st = st
    cv = b.cv
    b.dcx = b.col_x(2) + (T // 2 if v % 2 else 0)
    b.dcx = b.col_x(3)
    walls(b, LSTONE, "stone", plinth=LSTONE, seed=sid + v)
    door(b, b.dcx, 38, 52, "double_arch", mat((150, 162, 204)), trim=LSTONE)
    for c in range(w):
        if c != 3:
            window(b, b.col_x(c), b.fb - 52, 14, 40, "tall", st["trim"], None, False)
    eave_shadow(b, b.yw + 4)
    roof_gable(b, SLATE2, "slate", int(b.Db / 2 - 4), hip=True, seed=sid + v)
    turret_dome(b, b.col_x(1), b.roof["yr"] + 30, r=20, drum=14, dome=SLATE3)
    # columns along the front
    for c in range(w + 1):
        x = b.x0 + c * T - (2 if c == w else 0)
        if abs(x - b.dcx) < 26:
            continue
        col = cv.box(x - 4, b.yw + 8, x + 4, b.fb - 4)
        cv.put(col, LSTONE["hi"])
        cv.put(col & (cv.X >= x + 1), LSTONE["fill"])
        cv.put(col & (cv.X >= x + 3), LSTONE["shade"])
        cv.put(edge(col), LSTONE["line"])
        for (y0, y1) in ((b.yw + 6, b.yw + 10), (b.fb - 6, b.fb - 2)):
            cap = cv.box(x - 6, y0, x + 6, y1)
            cv.put(cap, LSTONE["hi"])
            cv.put(edge(cap), LSTONE["line"])
    _sign = sign(cv, b.dcx + 26, b.fb - 70, "book", 1, st.get("sign"))
    banner_on(b, b.x0 + 24, b.yw + 14, v)
    banner_on(b, b.x1 - 24, b.yw + 14, v + 1)
    return b.done(f"library {v}", b.dcx)


def warehouse(style="port", v=0):
    """A harbour warehouse: wide board walls, a big sliding door, a hoist beam, crates stacked outside."""
    sid = _sid(style, "warehouse")
    w, d = 6, 3
    wall_mt = pick([GREYWOOD, mat((224, 214, 196)), mat((210, 214, 220))], sid, v)
    b = Bld(w, d, 92, seed=sid + v)
    b.st = S[style]
    cv = b.cv
    walls(b, wall_mt, "boards", plinth=STONE, seed=sid + v)
    b.dcx = b.col_x(2) + T // 2 if v % 2 == 0 else b.col_x(3) + T // 2
    b.dcx = b.col_x(2 if v % 2 == 0 else 3)
    dx0, dx1 = b.dcx - 34, b.dcx + 34
    fr = cv.box(dx0 - 3, b.fb - 66, dx1 + 3, b.fb)
    cv.put(fr, WOOD["fill"])
    cv.put(edge(fr), WOOD["line"])
    dr = cv.box(dx0, b.fb - 63, dx1, b.fb)
    cv.put(dr, DOORWAY)
    leaf = cv.box(dx0 + 22, b.fb - 63, dx1, b.fb)
    cv.put(leaf, dk(wall_mt["fill"], 0.92))
    for x in range(dx0 + 28, dx1, 6):
        cv.put(leaf & (cv.X == x), wall_mt["shade"])
    cv.put(cv.seg(dx0 + 23, b.fb - 2, dx1 - 2, b.fb - 62, 3) & leaf, wall_mt["hi"])
    cv.put(edge(leaf), wall_mt["line"])
    rail = cv.box(dx0 - 4, b.fb - 68, dx1 + 30, b.fb - 65)
    cv.put(rail, IRON["fill"])
    cv.put(edge(rail), IRON["line"])
    for c in range(w):
        if abs(b.col_x(c) - b.dcx) > 40:
            window(b, b.col_x(c), b.fb - 70, 14, 12, "cross", S["port"]["trim"], None, False)
    eave_shadow(b, b.yw + 4)
    roof_kind, roof_mt = pick([("tile", TERRA), ("tile", TEAL_TILE), ("tile", BLUE_TILE)], sid, v, 1)
    roof_gable(b, roof_mt, roof_kind, int(b.Db / 2 - 2), seed=sid + v)
    # hoist beam and a dangling hook
    hb = cv.box(b.dcx - 3, b.yw - 6, b.dcx + 4, b.yw + 10)
    cv.put(hb, DARKWOOD["fill"])
    cv.put(edge(hb), DARKWOOD["line"])
    cv.put(cv.box(b.dcx, b.yw + 10, b.dcx + 1, b.yw + 24), (150, 140, 130))
    cv.put(cv.box(b.dcx - 2, b.yw + 24, b.dcx + 3, b.yw + 27), IRON["line"])
    for k, x in enumerate((b.x0 + 18, b.x0 + 34) if v % 2 else (b.x1 - 34, b.x1 - 18)):
        crate_at(cv, x, b.fy + 1, 15)
    if v % 2:
        crate_at(cv, b.x0 + 26, b.fy - 19, 14)
    else:
        barrel_at(cv, b.x1 - 26, b.fy - 16, 7, 13)
    sign(cv, b.x1 - 1 if v % 2 == 0 else b.x0, b.fb - 64, "fish", 1 if v % 2 == 0 else -1, S["port"]["sign"])
    return b.done(f"warehouse {v}", b.dcx)


def dome(cv, cx, base, r, ry=None, mt=None, drum=10, drum_mt=None, finial="sun_big"):
    """A dome on a round drum, standing on a flat roof at screen row base: lit upper left, shaded right."""
    mt = mt or mat((150, 206, 204), line=(88, 140, 140))
    drum_mt = drum_mt or WHITEWASH
    ry = ry or r * 0.95
    d0 = cv.box(cx - r + 2, base - drum, cx + r - 1, base) | cv.ell(cx, base, r - 2, 3)
    cv.put(d0, drum_mt["fill"])
    cv.put(d0 & (cv.X > cx + r * 0.45), drum_mt["shade"])
    for k in range(-2, 3):
        ax_ = cx + k * r * 0.38
        win = cv.box(ax_ - 2, base - drum + 3, ax_ + 2, base - 2)
        cv.put(win, (120, 120, 150))
    cv.put(edge(d0), drum_mt["line"])
    top = base - drum
    dm = cv.ell(cx, top, r, ry) & (cv.Y <= top)
    cv.put(dm, mt["fill"])
    cv.put(dm & (cv.X > cx + r * 0.25 - (top - cv.Y) * 0.2), mt["shade"])
    cv.put(dm & cv.ell(cx - r * 0.38, top - ry * 0.55, r * 0.28, ry * 0.2), mt["hi"])
    for k in (-0.55, 0.0, 0.55):
        rib = dm & (np.abs(cv.X + 0.5 - (cx + k * r * np.sqrt(np.clip(1 - ((top - cv.Y) / ry) ** 2, 0, 1)))) < 0.7)
        cv.put(rib, mt["shade"] if k <= 0 else mt["line"])
    cv.put(edge(dm), mt["line"])
    cv.put(cv.box(cx - r, top, cx + r + 1, top + 2), drum_mt["line"])
    tip = int(top - ry)
    cv.put(cv.box(int(cx), tip - 8, int(cx) + 1, tip + 1), BRASS["line"])
    icon(cv, finial, cx + 0.5, tip - 13)
    return tip - 19


def _temple_desert(v):
    """The oasis temple: a sandstone hall, a great dome, an arched porch, the sun on the dome's tip."""
    sid = _sid("desert", "temple")
    w, d = 5, 3
    b = Bld(w, d, 92, seed=sid + v)
    b.st = S["desert"]
    b.R = lambda *k: h(sid, v, *k)
    b.shape = "flat"
    cv = b.cv
    b.dcx = b.ax
    walls(b, SANDST, "adobe", seed=sid + v)
    # an arcade of three arches; the middle one is the door
    for k, x in enumerate((b.ax - 64, b.ax, b.ax + 64)):
        if x == b.ax:
            door(b, x, 40, 60, "arch_open", trim=SANDST, step=True)
        else:
            window(b, x, b.fb - 46, 22, 40, "arch", S["desert"]["trim"])
    roof_flat(b, SANDST, parapet=8, seed=sid + v, rim=SANDST)
    for x in range(b.x0 + 4, b.x1 - 4, 12):
        cv.put(cv.box(x, b.yw - 12, x + 6, b.yw - 8), SANDST["hi"])
        cv.put(edge(cv.box(x, b.yw - 12, x + 6, b.yw - 7)), SANDST["line"])
    _vigas(b)
    top = b.roof["top"]
    dm_mt = pick([mat((150, 206, 204), line=(88, 140, 140)), mat((246, 242, 234), line=(170, 160, 150)),
                  mat((236, 200, 120), line=(170, 130, 70))], sid, v)
    tip = dome(cv, b.ax, top + b.Db // 2 + 16, 62, 56, dm_mt, drum=18, drum_mt=SANDST)
    for x in (b.x0 + 16, b.x1 - 16):
        t_ = dome(cv, x, b.yw - 4, 13, 13, dm_mt, drum=26, drum_mt=SANDST, finial="star")
    b.top_y = min(b.top_y, tip)
    b.extra["top"] = int(b.ay - tip)
    b.ridge_z = 100
    return b.done(f"temple {v}", b.dcx)


def _chapel_port(v):
    """The port's chapel: a white cube with a blue dome and a bell wall with two bells."""
    sid = _sid("port", "chapel")
    w, d = 3, 2
    b = Bld(w, d, 92, seed=sid + v)
    b.st = S["port"]
    cv = b.cv
    b.dcx = b.ax
    walls(b, WHITEWASH, "plaster", plinth=S["port"]["plinth"], seed=sid + v)
    door(b, b.ax, 34, 50, "double_arch", mat((128, 160, 212)), trim=WHITEWASH)
    star_window(b, b.ax, b.fb - 72, 7)
    roof_flat(b, mat((236, 234, 226), hi=(240, 238, 230)), parapet=6, seed=sid + v, rim=WHITEWASH)
    top = b.roof["top"]
    dm_mt = pick([mat((140, 176, 226), line=(84, 110, 160)), mat((140, 206, 200), line=(84, 140, 136))], sid, v)
    tip = dome(cv, b.ax + 6, top + b.Db // 2 + 12, 40, 40, dm_mt, drum=14, drum_mt=WHITEWASH)
    # the bell wall at the front edge
    bw = cv.poly([(b.x0 + 8, b.yw + 2), (b.x0 + 8, b.yw - 30), (b.x0 + 20, b.yw - 42), (b.x0 + 36, b.yw - 42),
                  (b.x0 + 48, b.yw - 30), (b.x0 + 48, b.yw + 2)])
    cv.put(bw, WHITEWASH["fill"])
    cv.put(bw & (cv.X > b.x0 + 42), WHITEWASH["shade"])
    op = cv.box(b.x0 + 22, b.yw - 26, b.x0 + 34, b.yw - 12) | cv.ell(b.x0 + 28, b.yw - 26, 6, 6)
    cv.put(op, DOORWAY)
    bell = cv.ell(b.x0 + 28, b.yw - 22, 4, 4) | cv.box(b.x0 + 24, b.yw - 22, b.x0 + 33, b.yw - 17)
    cv.put(bell & op, BRASS["fill"])
    cv.put(edge(bw), WHITEWASH["line"])
    icon(cv, "sun", b.x0 + 28.5, b.yw - 49)
    b.top_y = min(b.top_y, tip)
    b.extra["top"] = int(b.ay - tip)
    flower_patch(cv, b.x0 + 4, b.ax - 26, b.fy + 1, sid + v)
    return b.done(f"chapel {v}", b.dcx)


def _shrine_snow(v):
    """The northern lodge shrine: a log hall with a steep snowy gable, the sun carved on it, lanterns."""
    sid = _sid("snow", "shrine")
    b = _build("snow", v, 5, 3, 1, role="shrine", shape="front", door_col=2, door_kind="double", wall_h=80,
               rise=int(2.5 * T * 1.05), win_kind="cross", chimney=False)
    cv = b.cv
    A = b.roof["A"]
    icon(cv, "sun_big", b.ax + 0.5, b.yw - 34)
    lantern_at(cv, b.dcx - 26, b.fb - 52, -1)
    lantern_at(cv, b.dcx + 26, b.fb - 52, 1)
    return b.done(f"lodge shrine {v}", b.dcx)


def _shrine_swamp(v):
    """The delta shrine: a small hut on stilts with a tall reed cone, spirit lanterns, the sun on its tip."""
    sid = _sid("swamp", "shrine")
    b = _build("swamp", v, 3, 2, 1, role="shrine", shape="front", door_col=1, wall_h=70, chimney=False,
               rise=64, roof=("reed", REED))
    cv = b.cv
    A = b.roof["A"]
    cv.put(cv.box(int(A[0]), int(A[1]) - 12, int(A[0]) + 1, int(A[1])), DARKWOOD["line"])
    icon(cv, "sun_big", A[0] + 0.5, A[1] - 18)
    b.top_y = min(b.top_y, int(A[1]) - 26)
    for x in (b.x0 - 2, b.x1 + 1):
        lantern_at(cv, x, b.fb - 46, -1 if x < b.ax else 1)
    return b.done(f"stilt shrine {v}", b.dcx)


CHURCHES["desert"] = _temple_desert
CHURCHES["port"] = _chapel_port
CHURCHES["snow"] = _shrine_snow
CHURCHES["swamp"] = _shrine_swamp


def temple(style="desert", v=0):
    """Alias of church() for the regions whose holy place is a temple or shrine."""
    return church(style, v)


# ================================================================== regional props
def banner(style="castle", v=0):
    """A banner on a tall pole: a pennant with a star."""
    cv, ax, ay = _prop(40, 116)
    cols = pick([((226, 150, 162), (250, 222, 150)), ((150, 170, 222), (250, 222, 150)),
                 ((176, 150, 214), (250, 232, 170))], 778, v)
    p = cv.box(ax - 1, ay - 104, ax + 2, ay)
    cv.put(p, IRON["fill"])
    cv.put(edge(p), IRON["line"])
    base = cv.box(ax - 5, ay - 6, ax + 6, ay)
    cv.put(base, LSTONE["fill"])
    cv.put(edge(base), LSTONE["line"])
    ball = cv.ell(ax + 0.5, ay - 106, 3, 3)
    cv.put(ball, BRASS["fill"])
    cv.put(edge(ball), BRASS["line"])
    arm = cv.box(ax - 12, ay - 100, ax + 13, ay - 98)
    cv.put(arm, IRON["line"])
    bn = cv.poly([(ax - 11, ay - 98), (ax + 12, ay - 98), (ax + 12, ay - 52), (ax + 0.5, ay - 60), (ax - 11, ay - 52)])
    cv.put(bn, cols[0])
    cv.put(bn & (cv.X >= ax + 8), dk(cols[0], 0.9))
    cv.put(bn & ((cv.X == ax - 9) | (cv.X == ax + 10)) & (cv.Y < ay - 60), cols[1])
    cv.put(edge(bn), dk(cols[0], 0.68, 1.2))
    icon(cv, "star_big", ax + 0.5, ay - 82)
    return finish(cv, ax, ay, (1, 1), 108, "shear", name="banner")


def guard_post(style="castle", v=0):
    """A sentry box: a little stone booth with a slate roof, a halberd leaning by it."""
    cv, ax, ay = _prop(64, 104)
    b0 = cv.box(ax - 18, ay - 64, ax + 19, ay)
    cv.put(b0, LSTONE["fill"])
    tex_stone(None, cv, b0, LSTONE, ax - 18, ay - 64, ax + 19, ay, 5, course=9, block=(12, 20))
    op = cv.box(ax - 10, ay - 44, ax + 11, ay) | cv.ell(ax + 0.5, ay - 44, 10.5, 10)
    cv.put(op, DOORWAY)
    cv.put(op & (cv.Y >= ay - 5), mix(DOORWAY, (150, 140, 160), 0.5))
    cv.put(edge(op), LSTONE["line"])
    cv.put(edge(b0), LSTONE["line"])
    rf = cv.poly([(ax - 23, ay - 62), (ax + 0.5, ay - 88), (ax + 24, ay - 62)])
    cv.put(rf, SLATE["fill"])
    cv.put(rf & (cv.X > ax), SLATE["shade"])
    cv.put(rf & (cv.X < ax) & (cv.Y > ay - 70), SLATE["hi"])
    cv.put(edge(rf), SLATE["line"])
    cv.put(cv.box(ax, ay - 96, ax + 1, ay - 88), IRON["line"])
    icon(cv, "star", ax + 0.5, ay - 99)
    cv.put(cv.seg(ax + 24, ay, ax + 27, ay - 62, 2), DARKWOOD["fill"])
    hb = cv.poly([(ax + 23, ay - 70), (ax + 31, ay - 64), (ax + 26, ay - 58)])
    cv.put(hb, IRON["hi"])
    cv.put(edge(hb), IRON["line"])
    return finish(cv, ax, ay, (1, 1), 88, "shear", name="guard post")


def fish_rack(style="port", v=0):
    """A drying rack: two A-frames, a pole, fish hung in a row."""
    cv, ax, ay = _prop(96, 60)
    x0, x1 = ax - 40, ax + 40
    for px in (x0, x1):
        for dx in (-6, 6):
            cv.put(cv.seg(px, ay - 50, px + dx, ay, 2), WOOD["fill"])
        cv.put(edge(cv.seg(px - 6, ay, px, ay - 50, 2) | cv.seg(px, ay - 50, px + 6, ay, 2)), WOOD["line"])
    pole = cv.box(x0 - 2, ay - 50, x1 + 3, ay - 47)
    cv.put(pole, WOOD["hi"])
    cv.put(edge(pole), WOOD["line"])
    for k, x in enumerate(range(x0 + 6, x1 - 2, 7)):
        ln = 14 + int(h(_sid(style, "fish"), v, k) * 6)
        f = cv.ell(x + 1, ay - 47 + ln / 2 + 2, 2.6, ln / 2)
        tail = cv.poly([(x - 2, ay - 46 + ln + 2), (x + 4, ay - 46 + ln + 2), (x + 1, ay - 47 + ln - 1)])
        c = pick([(196, 214, 230), (214, 206, 220), (226, 206, 190)], _sid(style, "fish"), v, k, 1)
        cv.put(f | tail, c)
        cv.put((f | tail) & (cv.X > x + 1), dk(c, 0.9))
        cv.put(edge(f | tail), dk(c, 0.66, 1.2))
        cv.put(cv.box(x + 1, ay - 47, x + 2, ay - 45), (150, 140, 130))
    return finish(cv, ax, ay, (2, 1), 50, "shear", name="fish rack")


def nets(style="port", v=0):
    """Fishing nets hung over a pole to dry, floats along their edge."""
    cv, ax, ay = _prop(80, 56)
    x0, x1 = ax - 32, ax + 32
    for px in (x0, x1 - 3):
        p = cv.box(px, ay - 48, px + 3, ay)
        cv.put(p, WOOD["fill"])
        cv.put(edge(p), WOOD["line"])
    net = cv.poly([(x0 + 3, ay - 46), (x1 - 3, ay - 46), (x1 - 6, ay - 18), (ax + 10, ay - 10), (ax - 8, ay - 14),
                   (x0 + 6, ay - 20)])
    netc = mat((176, 196, 200), line=(110, 136, 146))
    mesh = net & (((cv.X + cv.Y) % 5 == 0) | ((cv.X - cv.Y) % 5 == 0))
    cv.put(mesh, netc["fill"])
    cv.put(edge(net), netc["line"])
    for k, x in enumerate(range(x0 + 8, x1 - 6, 9)):
        yb = ay - 18 + int(4 * math.sin(k))
        if net[yb - 2, x]:
            fl = cv.ell(x, yb - 2, 2.5, 2)
            cv.put(fl, (240, 170, 150))
            cv.put(edge(fl), (180, 110, 100))
    pole = cv.box(x0 - 2, ay - 48, x1 + 2, ay - 45)
    cv.put(pole, WOOD["hi"])
    cv.put(edge(pole), WOOD["line"])
    return finish(cv, ax, ay, (2, 1), 48, "shear", name="nets")


def rowboat(style="port", v=0):
    """A rowboat afloat, seen from above at the steep 3/4 angle: hull, thwarts, oars. Lies on water (flat)."""
    cv, ax, ay = _prop(112, 52, below=4)
    sid = _sid(style, "rowboat")
    hull_c = pick([mat((236, 222, 196)), mat((206, 226, 236)), mat((240, 206, 196)), mat((214, 236, 214))], sid, v)
    cx, cy = ax, ay - 20
    outer = cv.ell(cx, cy, 42, 15) & (cv.X < cx + 36) | cv.poly([(cx + 30, cy - 13), (cx + 50, cy), (cx + 30, cy + 13)])
    side = outer & ~ow.shift(outer, 0, 4, False)
    hull = outer | ow.shift(outer, 0, 4, False)
    cv.put(hull, hull_c["shade"])
    cv.put(outer, hull_c["fill"])
    inner = ow.erode(outer, 4)
    cv.put(inner, WOOD["fill"])
    for x in range(cx - 36, cx + 46, 6):
        cv.put(inner & (cv.X == x), WOOD["shade"])
    for tx in (cx - 14, cx + 12):
        th = inner & (cv.X >= tx) & (cv.X < tx + 5)
        cv.put(th, WOOD["hi"])
        cv.put(edge(th), WOOD["line"])
    cv.put(edge(outer), hull_c["line"])
    cv.put(bot_of(hull), hull_c["line"])
    cv.put(edge(inner), WOOD["line"])
    for sgn in (-1, 1):
        oar = cv.seg(cx - 4, cy + sgn * 4, cx - 24, cy + sgn * 24, 2)
        cv.put(oar, WOOD["hi"])
        blade = cv.ell(cx - 26, cy + sgn * 26, 4, 2.5)
        cv.put(blade, WOOD["fill"])
        cv.put(edge(oar | blade), WOOD["line"])
    ring = cv.ell(cx, cy + 6, 50, 17) & ~cv.ell(cx, cy + 5, 47, 15) & (cv.Y > cy + 8)
    cv.put(ring, (236, 244, 250))
    return finish(cv, ax, ay, (2, 1), 0, "flat", name="rowboat")


def sailboat(style="port", v=0):
    """A small sailing boat afloat: a hull, a mast, a triangular sail. Lies on water (flat)."""
    cv, ax, ay = _prop(140, 150, below=4)
    sid = _sid(style, "sail")
    hull_c = pick([mat((206, 226, 236)), mat((240, 214, 196)), mat((236, 236, 228))], sid, v)
    sail_c = pick([mat((250, 248, 240), line=(170, 170, 180)), mat((246, 222, 200)), mat((236, 200, 200))], sid, v, 1)
    cx, cy = ax, ay - 22
    deck = cv.ell(cx, cy, 56, 17) & (cv.X < cx + 44) | cv.poly([(cx + 38, cy - 15), (cx + 64, cy), (cx + 38, cy + 15)])
    hull = deck | ow.shift(deck, 0, 7, False)
    cv.put(hull, hull_c["shade"])
    cv.put(hull & ~deck & (cv.Y > cy + 10), hull_c["fill"])
    cv.put(deck, WOOD["hi"])
    for y in range(cy - 14, cy + 16, 5):
        cv.put(ow.erode(deck, 2) & (cv.Y == y), WOOD["fill"])
    cabin = cv.box(cx - 34, cy - 10, cx - 12, cy + 6)
    cv.put(cabin, hull_c["fill"])
    cv.put(cabin & (cv.Y < cy - 6), hull_c["hi"])
    cv.put(edge(cabin), hull_c["line"])
    cv.put(edge(hull), hull_c["line"])
    cv.put(edge(deck) & (cv.Y > cy), hull_c["line"])
    mx = cx + 4
    mast = cv.box(mx, cy - 110, mx + 3, cy + 2)
    cv.put(mast, DARKWOOD["fill"])
    cv.put(edge(mast), DARKWOOD["line"])
    sail = cv.poly([(mx + 4, cy - 106), (mx + 50, cy - 14), (mx + 4, cy - 10)])
    cv.put(sail, sail_c["fill"])
    cv.put(sail & (cv.X > mx + 24), sail_c["shade"])
    for y in range(cy - 90, cy - 12, 16):
        cv.put(sail & (cv.Y == y), sail_c["shade"])
    cv.put(edge(sail), sail_c["line"])
    jib = cv.poly([(mx - 2, cy - 96), (mx - 2, cy - 14), (mx - 38, cy - 14)])
    cv.put(jib, sail_c["hi"])
    cv.put(edge(jib), sail_c["line"])
    boom = cv.box(mx + 2, cy - 12, mx + 52, cy - 9)
    cv.put(boom, DARKWOOD["fill"])
    cv.put(edge(boom), DARKWOOD["line"])
    flag = cv.poly([(mx + 3, cy - 112), (mx + 16, cy - 108), (mx + 3, cy - 104)])
    cv.put(flag, (236, 150, 160))
    cv.put(edge(flag), (180, 104, 116))
    ring = cv.ell(cx + 4, cy + 10, 66, 19) & ~cv.ell(cx + 4, cy + 9, 63, 17) & (cv.Y > cy + 12)
    cv.put(ring, (236, 244, 250))
    return finish(cv, ax, ay, (3, 1), 0, "flat", name="sailboat")


def tent(style="desert", v=0):
    """A nomad tent: striped cloth over poles, its front flap open."""
    cv, ax, ay = _prop(120, 96)
    sid = _sid(style, "tent")
    cols = pick([((240, 214, 170), (226, 150, 150)), ((236, 226, 206), (150, 186, 206)),
                 ((240, 222, 186), (190, 160, 214))], sid, v)
    W2 = 48
    # the tent's body: a ridge tent with its gable to the front, the roof seen going back
    A = (ax, ay - 64)
    left = cv.poly([(ax - W2 - 6, ay - 4), A, (A[0], A[1] - 30), (ax - W2 - 6, ay - 34)])
    right = cv.poly([A, (ax + W2 + 6, ay - 4), (ax + W2 + 6, ay - 34), (A[0], A[1] - 30)])
    for m_, k in ((left, 0.0), (right, 1.0)):
        for i, x in enumerate(range(ax - W2 - 6, ax + W2 + 8, 9)):
            c = cols[i % 2]
            c = c if k == 0 else dk(c, 0.9)
            cv.put(m_ & (cv.X >= x) & (cv.X < x + 9), c)
        cv.put(edge(m_), dk(cols[0], 0.62, 1.3))
    front = cv.poly([(ax - W2, ay), A, (ax + W2, ay)])
    cv.put(front, cols[0])
    cv.put(front & (cv.X > ax), dk(cols[0], 0.94))
    op = cv.poly([(ax - 16, ay), (ax, ay - 46), (ax + 16, ay)])
    cv.put(op, DOORWAY)
    flap = cv.poly([(ax - 16, ay), (ax, ay - 46), (ax - 26, ay - 2)])
    cv.put(flap, cols[1])
    cv.put(edge(flap), dk(cols[1], 0.66, 1.2))
    cv.put(edge(front), dk(cols[0], 0.62, 1.3))
    cv.put(cv.box(ax, ay - 74, ax + 1, ay - 63), DARKWOOD["line"])
    pen = cv.poly([(ax + 1, ay - 74), (ax + 10, ay - 71), (ax + 1, ay - 68)])
    cv.put(pen, cols[1])
    for sx in (ax - W2 - 4, ax + W2 + 4):
        cv.put(cv.seg(sx, ay - 3, sx + (-8 if sx < ax else 8), ay + 1), (170, 150, 120))
    return finish(cv, ax, ay, (2, 2), 64, "shear", name="tent")


def bazaar_stall(style="desert", v=0):
    """A bazaar stall: rugs and pots under a bright cloth awning on poles."""
    sp = market_stall(style, v + 3)
    sp.name = "bazaar stall"
    return sp


def sled(style="snow", v=0):
    """A wooden sled with curled runners, a bundle of wood on it."""
    cv, ax, ay = _prop(72, 32)
    x0, x1 = ax - 26, ax + 26
    run = cv.box(x0, ay - 3, x1, ay)
    curl = cv.ell(x1, ay - 7, 6, 6) & ~cv.ell(x1, ay - 7, 3, 3) & ((cv.X > x1) | (cv.Y > ay - 7))
    cv.put(run | curl, PINEWOOD["shade"])
    cv.put(edge(run | curl), PINEWOOD["line"])
    for x in (x0 + 6, x1 - 10):
        cv.put(cv.box(x, ay - 10, x + 3, ay - 3), PINEWOOD["fill"])
    deck = cv.box(x0 - 2, ay - 14, x1 + 2, ay - 9)
    cv.put(deck, PINEWOOD["hi"])
    cv.put(edge(deck), PINEWOOD["line"])
    if v % 2 == 0:
        woodstack_at(cv, x0 + 6, ay - 13, 34, 2)
    else:
        sack_at(cv, ax - 8, ay - 13, 6)
        sack_at(cv, ax + 6, ay - 13, 6)
    rope = cv.seg(x0 - 2, ay - 12, x0 - 12, ay - 4)
    cv.put(rope, (180, 160, 140))
    return finish(cv, ax, ay, (1, 1), 22, "shear", name="sled")


def lantern_post(style="swamp", v=0):
    """A crooked pole with paper lanterns, standing in the shallows or on a bank."""
    cv, ax, ay = _prop(48, 96)
    pole = cv.seg(ax, ay, ax + 3, ay - 80, 3)
    cv.put(pole, SWAMPWOOD["fill"])
    cv.put(edge(pole), SWAMPWOOD["line"])
    arm = cv.seg(ax + 2, ay - 74, ax + 18, ay - 78, 2)
    cv.put(arm, SWAMPWOOD["fill"])
    cv.put(edge(arm), SWAMPWOOD["line"])
    for (lx, ly, c) in ((ax + 15, ay - 72, (250, 214, 170)), (ax + 2, ay - 50, (246, 196, 190))):
        cv.put(cv.box(lx, ly - 4, lx + 1, ly), SWAMPWOOD["line"])
        lm = cv.ell(lx + 0.5, ly + 5, 5, 6)
        cv.put(lm, c)
        cv.put(lm & (cv.X > lx + 2), dk(c, 0.92))
        cv.put(lm & ((cv.Y == ly + 3) | (cv.Y == ly + 7)), dk(c, 0.86))
        cv.put(edge(lm), dk(c, 0.7, 1.2))
        cv.put(cv.box(lx - 1, ly - 1, lx + 2, ly + 1), DARKWOOD["fill"])
    ring = cv.ell(ax + 1, ay, 8, 2.5) & ~cv.ell(ax + 1, ay - 0.5, 6, 1.6)
    cv.put(ring, (236, 244, 250))
    return finish(cv, ax, ay, (1, 1), 82, "shear", name="lantern post")


def ore_cart(style="mine", v=0):
    """A mine cart on its wheels, heaped with ore."""
    cv, ax, ay = _prop(56, 44)
    x0, x1 = ax - 20, ax + 20
    body = cv.poly([(x0 - 2, ay - 26), (x1 + 2, ay - 26), (x1 - 2, ay - 8), (x0 + 2, ay - 8)])
    cv.put(body, IRON["fill"])
    cv.put(body & (cv.X > x1 - 8), IRON["shade"])
    cv.put(body & (cv.Y == ay - 25), IRON["hi"])
    for x in (x0 + 6, ax, x1 - 6):
        cv.put(body & (cv.X == x), IRON["shade"])
    cv.put(edge(body), IRON["line"])
    ore = cv.ell(ax, ay - 26, 19, 7) & (cv.Y < ay - 25)
    cv.put(ore, (196, 180, 190))
    for i in range(7):
        gx = ax - 14 + int(h(_sid(style, "ore"), v, i) * 28)
        gy = ay - 30 + int(h(_sid(style, "ore"), v, i, 1) * 4)
        c = pick([(236, 206, 140), (150, 200, 220), (214, 200, 210)], _sid(style, "ore"), v, i, 2)
        cv.put(cv.box(gx, gy, gx + 3, gy + 2), c)
    cv.put(edge(ore) & (cv.Y < ay - 26), (150, 136, 150))
    for wx in (x0 + 7, x1 - 7):
        wh = cv.ell(wx, ay - 6, 5.5, 5.5)
        cv.put(wh, DARKWOOD["fill"] if False else IRON["shade"])
        cv.put(cv.ell(wx, ay - 6, 2, 2), IRON["hi"])
        cv.put(edge(wh), IRON["line"])
    return finish(cv, ax, ay, (1, 1), 34, "shear", name="ore cart")


def rail(style="mine", v=0, kind="ew"):
    """A piece of mine rail lying on the ground, one tile: kind ew | ns | end_e | end_w. Tiles seamlessly."""
    cv = Cv(T, T)
    if kind in ("ew", "end_e", "end_w"):
        x0 = 4 if kind == "end_w" else 0
        x1 = T - 4 if kind == "end_e" else T
        for x in range(x0 + 4, x1, 12):
            tie = cv.box(x, 18, x + 6, 36)
            cv.put(tie, WOOD["fill"])
            cv.put(tie & (cv.X == x + 5), WOOD["shade"])
            cv.put(edge(tie), WOOD["line"])
        for y in (21, 31):
            r_ = cv.box(x0, y, x1, y + 3)
            cv.put(r_, IRON["fill"])
            cv.put(r_ & (cv.Y == y), IRON["hi"])
            cv.put(r_ & (cv.Y == y + 2), IRON["line"])
        if kind != "ew":
            bx = x0 if kind == "end_w" else x1 - 4
            stop = cv.box(bx, 16, bx + 4, 38)
            cv.put(stop, DARKWOOD["fill"])
            cv.put(edge(stop), DARKWOOD["line"])
    else:
        for y in range(4, T, 12):
            tie = cv.box(14, y, 34, y + 5)
            cv.put(tie, WOOD["fill"])
            cv.put(tie & (cv.Y == y + 4), WOOD["shade"])
            cv.put(edge(tie) & ~((cv.Y == 0) | (cv.Y == T - 1)), WOOD["line"])
        for x in (17, 28):
            r_ = cv.box(x, 0, x + 3, T)
            cv.put(r_, IRON["fill"])
            cv.put(r_ & (cv.X == x), IRON["hi"])
            cv.put(r_ & (cv.X == x + 2), IRON["line"])
    sp = Sprite(cv.a.copy(), T // 2, T, (1, 1), 0, "flat", None, f"rail {kind}")
    return sp


def headframe(style="mine", v=0):
    """The mine's headframe: a tall timber A-frame over the shaft with the hoist's wheel on top, the shaft house
    at its foot. Two tiles wide, about five tall."""
    cv, ax, ay = _prop(150, 260)
    W2 = 40
    top = ay - 220
    wood = PINEWOOD
    # the back legs, the front legs, braces
    legs = []
    for (bx, tx) in ((ax - W2, ax - 10), (ax + W2, ax + 10)):
        legs.append(cv.seg(bx, ay - 40, tx, top + 14, 5))
    for k, y in enumerate(range(ay - 70, top + 20, -36)):
        t = (ay - 40 - y) / (ay - 40 - top - 14)
        xa = ax - W2 + (W2 - 10) * t
        xb = ax + W2 - (W2 - 10) * t
        cv.put(cv.box(int(xa), y, int(xb) + 1, y + 4), wood["fill"])
        cv.put(edge(cv.box(int(xa), y, int(xb) + 1, y + 4)), wood["line"])
        if k < 4:
            y2 = y - 36
            t2 = (ay - 40 - y2) / (ay - 40 - top - 14)
            xa2, xb2 = ax - W2 + (W2 - 10) * t2, ax + W2 - (W2 - 10) * t2
            for (p0, p1) in (((xa, y), (xb2, y2)), ((xb, y), (xa2, y2))):
                br = cv.seg(p0[0], p0[1], p1[0], p1[1], 2)
                cv.put(br, wood["shade"])
    for lg in legs:
        cv.put(lg, wood["fill"])
        cv.put(edge(lg), wood["line"])
    # the sheave wheel at the top
    wc = (ax, top + 4)
    wheel = cv.ell(wc[0], wc[1], 16, 16) & ~cv.ell(wc[0], wc[1], 12, 12)
    cv.put(wheel, IRON["fill"])
    cv.put(edge(cv.ell(wc[0], wc[1], 16, 16)) | edge(cv.ell(wc[0], wc[1], 12, 12)), IRON["line"])
    for k in range(4):
        a = k * math.pi / 4
        cv.put(cv.seg(wc[0] - math.cos(a) * 12, wc[1] - math.sin(a) * 12, wc[0] + math.cos(a) * 12,
                      wc[1] + math.sin(a) * 12), IRON["line"])
    cv.put(cv.ell(wc[0], wc[1], 3, 3), IRON["hi"])
    plat = cv.box(ax - 20, top + 16, ax + 21, top + 21)
    cv.put(plat, wood["hi"])
    cv.put(edge(plat), wood["line"])
    cv.put(cv.box(ax + 15, top + 4, ax + 16, ay - 40), (150, 140, 130))
    # the shaft house at the foot
    hb = cv.box(ax - 46, ay - 44, ax + 47, ay)
    cv.put(hb, GREYWOOD["fill"])
    tex_planks(None, cv, hb, GREYWOOD, ax - 46, ay - 44, ax + 47, ay, 3)
    cv.put(edge(hb), GREYWOOD["line"])
    dr = cv.box(ax - 12, ay - 34, ax + 13, ay)
    cv.put(dr, DOORWAY)
    cv.put(edge(dr), GREYWOOD["line"])
    rf = cv.poly([(ax - 52, ay - 40), (ax - 44, ay - 56), (ax + 45, ay - 56), (ax + 53, ay - 40)])
    cv.put(rf, TIN["fill"])
    for x in range(ax - 50, ax + 53, 4):
        cv.put(rf & (cv.X == x), TIN["hi"])
        cv.put(rf & (cv.X == x + 2), TIN["shade"])
    cv.put(edge(rf), TIN["line"])
    cv.put(cv.box(ax - 46, ay - 40, ax + 47, ay - 36), dk(GREYWOOD["fill"], 0.85))
    lantern_at(cv, ax + 18, ay - 34, 1)
    return finish(cv, ax, ay, (2, 2), 230, "shear", name="headframe", extra=dict(top=232))


def water_tower(style="mine", v=0):
    """A water tower: a banded wooden tank with a conical cap on four splayed legs. About four tiles tall."""
    cv, ax, ay = _prop(100, 196)
    wood = PINEWOOD
    tank_b, tank_t = ay - 108, ay - 160
    for (bx, tx) in ((ax - 34, ax - 24), (ax + 34, ax + 24), (ax - 14, ax - 10), (ax + 14, ax + 10)):
        lg = cv.seg(bx, ay, tx, tank_b + 4, 4)
        cv.put(lg, wood["fill"] if abs(bx - ax) > 20 else wood["shade"])
        cv.put(edge(lg), wood["line"])
    for y in (ay - 36, ay - 74):
        t = (ay - y) / (ay - tank_b - 4)
        xa, xb = ax - 34 + 10 * t, ax + 34 - 10 * t
        br = cv.box(int(xa), y, int(xb) + 1, y + 3)
        cv.put(br, wood["hi"])
        cv.put(edge(br), wood["line"])
        cv.put(cv.seg(xa, y, xb, y - 36, 2) & (cv.Y > y - 38), wood["shade"])
    r = 32
    tank = cv.box(ax - r, tank_t, ax + r + 1, tank_b) | cv.ell(ax + 0.5, tank_b, r + 0.5, 5)
    cv.put(tank, wood["fill"])
    for x in range(ax - r + 5, ax + r, 6):
        cv.put(tank & (cv.X == x), wood["shade"])
    cv.put(tank & (cv.X > ax + r * 0.45), wood["shade"])
    cv.put(tank & (cv.X < ax - r + 4), wood["hi"])
    for y in (tank_t + 10, tank_b - 12):
        band = tank & (cv.Y >= y) & (cv.Y < y + 3)
        cv.put(band, IRON["fill"])
        cv.put(band & (cv.Y == y + 2), IRON["line"])
    cv.put(edge(tank), wood["line"])
    cap = cv.poly([(ax - r - 5, tank_t + 2), (ax + 0.5, tank_t - 26), (ax + r + 6, tank_t + 2)])
    cv.put(cap, TIN["fill"])
    cv.put(cap & (cv.X > ax), TIN["shade"])
    cv.put(cap & (cv.X < ax) & (cv.Y > tank_t - 8), TIN["hi"])
    cv.put(edge(cap), TIN["line"])
    sp = cv.box(ax + r - 2, tank_b - 6, ax + r + 14, tank_b - 2)
    cv.put(sp, IRON["fill"])
    cv.put(edge(sp), IRON["line"])
    cv.put(cv.box(ax + r + 10, tank_b - 2, ax + r + 14, tank_b + 30), IRON["shade"])
    cv.put(cv.box(ax, tank_t - 34, ax + 1, tank_t - 25), IRON["line"])
    return finish(cv, ax, ay, (2, 2), 190, "shear", name="water tower")


# ================================================================== linear pieces (48 px grid, seamless)
# Every piece is one tile (the gate and the town gate are wider), anchored at its tile's bottom middle. East-west
# runs stand on their tile's south edge; north-south runs run up the tile's middle (fence, hedge) or fill the tile
# (town wall, pier). Corners are named by their arms: "ne" has an arm north and an arm east.
def _tile(up=0, wide=1):
    """A canvas one tile (or wide tiles) across, with room for up px above the tile."""
    cv = Cv(T * wide, T + up)
    return cv, up


def _fence_rails(cv, x0, x1, gy, wood):
    """The two rails of an east-west fence between x0 and x1, standing on ground line gy."""
    for (z, hgt) in ((9, 3), (19, 3)):
        r_ = cv.box(x0, gy - z - hgt, x1, gy - z)
        cv.put(r_, wood["fill"])
        cv.put(r_ & (cv.Y == gy - z - hgt), wood["hi"])
        cv.put(r_ & (cv.Y == gy - z - 1), wood["line"])


def _fence_post(cv, x, gy, wood, tall=26, w=5):
    p = cv.box(x - w // 2, gy - tall, x - w // 2 + w, gy + 1)
    cv.put(p, wood["fill"])
    cv.put(p & (cv.X == x - w // 2 + w - 2), wood["shade"])
    cv.put(p & (cv.Y <= gy - tall + 1), wood["hi"])
    cv.put(edge(p), wood["line"])


def _fence_ns(cv, cx, g0, g1, wood):
    """A north-south fence's rails seen from the south: one band up the line x = cx, from ground y g0 to g1 (the
    rails at 9-22 px high, so the band runs from g0 - 22 to g1 - 9)."""
    band = cv.box(cx - 2, g0 - 22, cx + 2, g1 - 9)
    cv.put(band, wood["fill"])
    cv.put(band & (cv.X == cx - 2), wood["hi"])
    cv.put(band & (cv.X == cx + 1), wood["shade"])
    cv.put(cv.box(cx - 3, g0 - 22, cx - 2, g1 - 9) | cv.box(cx + 2, g0 - 22, cx + 3, g1 - 9), wood["line"])


def fence(kind="ew", style="farm", v=0):
    """A wooden fence piece, one tile: ew | ns | ne | nw | se | sw (corners, named by their two arms) | end_e |
    end_w | gate (east-west: two tall posts, the leaf swung open inward; Carl walks through it).
    East-west fences stand on the tile's south edge; north-south fences run up the tile's middle (x = 24); a corner
    post stands at the tile's bottom middle. Posts are 48 px apart."""
    wood = PINEWOOD if style == "snow" else (GREYWOOD if style in ("swamp", "mine") else WOOD)
    up = 34
    cv, oy = _tile(up)
    top_g = oy                              # ground y of the tile's north edge
    gy = oy + T - 2                         # the east-west line, just inside the tile's south edge
    cx = T // 2
    if kind in ("ew", "end_e", "end_w"):
        x0 = cx if kind == "end_w" else 0
        x1 = cx + 1 if kind == "end_e" else T
        _fence_rails(cv, x0, x1, gy, wood)
        _fence_post(cv, cx if kind != "ew" else 3, gy, wood)
    elif kind == "gate":
        for x in (4, T - 5):
            _fence_post(cv, x, gy, wood, 32, 6)
            cap = cv.box(x - 4, gy - 35, x + 4, gy - 32)
            cv.put(cap, wood["hi"])
            cv.put(edge(cap), wood["line"])
        # the leaf, hinged on the east post and swung open 45 degrees into the yard: a parallelogram
        hx, ln = T - 8, 24
        for z in (6, 15, 24):
            cv.put(cv.seg(hx, gy - z, hx - ln * 0.7, gy - z - ln * 0.7, 2), wood["fill"])
        for k in (0, 1):
            xx, yy = hx - ln * 0.7 * k, gy - ln * 0.7 * k
            cv.put(cv.box(int(xx) - 1, int(yy) - 25, int(xx) + 2, int(yy) - 5), wood["fill"])
        cv.put(cv.seg(hx, gy - 6, hx - ln * 0.7, gy - 24 - ln * 0.7, 1), wood["shade"])
        leaf = np.zeros((cv.H, cv.W), bool)
        for z in (6, 15, 24):
            leaf |= cv.seg(hx, gy - z, hx - ln * 0.7, gy - z - ln * 0.7, 2)
        cv.put(edge(leaf), wood["line"])
    else:
        arms = set(kind)
        if kind == "ns":
            _fence_ns(cv, cx, top_g, gy + 2, wood)
            _fence_post(cv, cx, top_g + T // 2, wood)
        else:
            if "n" in arms:
                _fence_ns(cv, cx, top_g, gy, wood)
            if "e" in arms:
                _fence_rails(cv, cx, T, gy, wood)
            if "w" in arms:
                _fence_rails(cv, 0, cx + 1, gy, wood)
            if "s" in arms:
                _fence_ns(cv, cx, gy, gy + 2, wood)
            _fence_post(cv, cx, gy, wood, 28, 6)
    flat = kind in ("ns",)
    return Sprite(cv.a.copy(), T // 2, oy + T, (1, 1), 0 if flat else 24,
                  "flat" if flat else "shear", None, f"fence {kind}")


HEDGE = mat((168, 204, 156), (148, 188, 140), (196, 226, 182), (104, 146, 108))


def hedge(kind="ew", style="farm", v=0):
    """A clipped hedge, one tile: ew | ns | ne | nw | se | sw (corners by their arms) | end_e | end_w.
    28 px tall, 20 px thick. East-west hedges stand along the tile's south edge, north-south ones up its middle."""
    up = 40
    cv, oy = _tile(up)
    hgt, th = 28, 20
    gy = oy + T                              # the front face's foot (the tile's south edge)
    cx = T // 2
    hm = HEDGE
    xs, ys = cv.X + 0.5, cv.Y + 0.5
    wob_top = 1.6 * np.cos(2 * math.pi * xs / 16) + 0.8 * np.cos(2 * math.pi * xs / 12 + 1)
    wob_side = 1.4 * np.cos(2 * math.pi * ys / 16) + 0.7 * np.cos(2 * math.pi * ys / 12 + 2)
    # the east-west part's ground band: y in [gy - th, gy); its top seen at -hgt, its face below that
    def ew(x0, x1):
        top = (cv.Y >= gy - th - hgt + wob_top) & (cv.Y < gy - hgt) & (cv.X >= x0) & (cv.X < x1)
        face = (cv.Y >= gy - hgt) & (cv.Y < gy) & (cv.X >= x0) & (cv.X < x1)
        return top, face
    def ns(g0, g1):
        # ground band x in [cx - th/2, cx + th/2), y in [g0, g1): its top seen at -hgt
        return (np.abs(xs - cx) <= th / 2 + wob_side) & (cv.Y >= g0 - hgt) & (cv.Y < g1 - hgt)
    top = np.zeros((cv.H, cv.W), bool)
    face = np.zeros((cv.H, cv.W), bool)
    if kind in ("ew", "end_e", "end_w"):
        x0 = cx - th // 2 if kind == "end_w" else 0
        x1 = cx + th // 2 if kind == "end_e" else T
        t, f = ew(x0, x1)
        top |= t
        face |= f
    elif kind == "ns":
        top |= ns(oy, gy + hgt)          # runs on through the tile below, whose own top covers it
    else:
        x0 = 0 if "w" in kind else cx - th // 2
        x1 = T if "e" in kind else cx + th // 2
        t, f = ew(x0, x1)
        top |= t
        face |= f
        if "n" in kind:
            top |= ns(oy, gy - th // 2)
        if "s" in kind:
            top |= ns(gy - th, gy + hgt)
    face &= ~top
    cv.put(top, hm["hi"])
    # leafy clumps: a few darker dabs on the top, lighter on the face
    rng = (cv.X * 7 + cv.Y * 13) % 29
    cv.put(top & (rng == 0), hm["fill"])
    cv.put(top & ow.shift(top, 0, 1, False) & ~ow.shift(top, 0, -1, False), hm["hi"])
    cv.put(face, hm["fill"])
    cv.put(face & ((cv.X * 5 + cv.Y * 11) % 23 == 0), hm["shade"])
    cv.put(face & (cv.Y >= gy - 4), hm["shade"])
    cv.put(face & (cv.Y < gy - hgt + 2), hm["hi"])
    if kind == "ns" or (len(kind) == 2 and ("n" in kind or "s" in kind)):
        side = top & (np.abs(xs - cx) <= th / 2 + wob_side) & (xs > cx + th / 2 - 4 + wob_side)
        cv.put(side & ~face, hm["fill"])
    whole = top | face
    e = edge(whole)
    # no outline where the hedge runs on into the next tile
    if kind in ("ew", "end_e") or (len(kind) == 2 and "w" in kind):
        e &= ~(cv.X == 0)
    if kind in ("ew", "end_w") or (len(kind) == 2 and "e" in kind):
        e &= ~(cv.X == T - 1)
    if kind == "ns" or (len(kind) == 2 and "n" in kind):
        e &= ~(cv.Y == 0)
    if kind == "ns" or (len(kind) == 2 and "s" in kind):
        e &= ~(cv.Y >= gy - 1) | face
    cv.put(e, hm["line"])
    cv.put(top & face, hm["line"])
    cv.put(bot_of(top) & ow.shift(face, 0, -1, False), hm["line"])
    flat = kind == "ns"
    return Sprite(cv.a.copy(), T // 2, gy, (1, 1), 0 if flat else hgt, "flat" if flat else "shear", None,
                  f"hedge {kind}")


WALLH = 96
WALKC = mat((228, 222, 234), (212, 206, 222), (240, 236, 244), (150, 140, 170))


def _merlon_row(cv, x0, x1, base, st, step=24, mw=14, mh=12, deep=6, x_off=4):
    """Merlons standing on an east-west edge whose screen line is `base`."""
    for x in range(x0 + x_off, x1, step):
        if x + mw > x1:
            break
        face = cv.box(x, base - mh, x + mw, base)
        topm = cv.box(x, base - mh - deep, x + mw, base - mh)
        cv.put(face, st["fill"])
        cv.put(face & (cv.X >= x + mw - 3), st["shade"])
        cv.put(topm, st["hi"])
        cv.put(edge(face | topm), st["line"])
        cv.put(face & (cv.Y == base - mh), st["line"])


def town_wall(kind="ew", style="castle", v=0):
    """The capital's stone wall, one tile thick and 96 px tall, its wall-walk crenellated: ew | ns | tower (a
    round tower for corners and ends, taller, with a slate cone) | gate (three tiles wide: an arch with a raised
    portcullis under a gatehouse). The front face stands on the tile's south edge; a north-south run's pieces
    each draw their top and their south face, so with y-sorting a run shows one walk and, at its south end,
    one face."""
    st = LSTONE
    if kind == "gate":
        return _wall_gate(v)
    if kind == "tower":
        return _wall_tower(v)
    up = WALLH + 26
    cv, oy = _tile(up)
    gy = oy + T
    if kind == "ew":
        face = cv.box(0, gy - WALLH, T, gy)
        cv.put(face, st["fill"])
        tex_stone(None, cv, face, st, 0, gy - WALLH, T, gy, 11 + v, course=12, block=(24, 24), quoins=False)
        cv.put(face & (cv.Y >= gy - 2), st["shade"])
        cv.put(face & (cv.Y == gy - 1), st["line"])
        walk = cv.box(0, gy - WALLH - T, T, gy - WALLH)
        cv.put(walk, WALKC["fill"])
        cv.put(walk & (cv.Y < gy - WALLH - T + 10), WALKC["shade"])
        cv.put(walk & (cv.X == T - 1) & (cv.Y > gy - WALLH - T + 10), WALKC["shade"])
        cv.put(walk & (cv.Y == gy - WALLH - T + 10), WALKC["line"])
        _merlon_row(cv, 0, T, gy - WALLH - T + 10, st, mh=8, deep=4)
        _merlon_row(cv, 0, T, gy - WALLH + 2, st)
        cv.put(cv.box(0, gy - WALLH + 2, T, gy - WALLH + 4), st["shade"])
        return Sprite(cv.a.copy(), T // 2, gy, (1, 1), WALLH, "box", None, "wall ew")
    # ns: the walk (seen 96 px up), its parapets east and west, and the south face
    walk = cv.box(0, oy - WALLH, T, gy - WALLH)
    cv.put(walk, WALKC["fill"])
    cv.put(walk & (cv.Y % 24 == 23), WALKC["shade"])
    for (x0, x1, c) in ((0, 9, st["hi"]), (T - 9, T, st["hi"])):
        par = cv.box(x0, oy - WALLH - 8, x1, gy - WALLH - 8)
        cv.put(par, c)
        cv.put(par & ((cv.Y - oy) % 24 >= 16), st["fill"] if x0 == 0 else st["shade"])
        cv.put(par & ((cv.Y - oy) % 24 == 15), st["line"])
        cv.put(cv.box(x0, oy - WALLH - 8, x0 + 1, gy - WALLH) | cv.box(x1 - 1, oy - WALLH - 8, x1, gy - WALLH),
               st["line"])
    cv.put(cv.box(9, oy - WALLH, 11, gy - WALLH), WALKC["shade"])
    face = cv.box(0, gy - WALLH, T, gy)
    cv.put(face, st["fill"])
    tex_stone(None, cv, face, st, 0, gy - WALLH, T, gy, 13 + v, course=12, block=(24, 24), quoins=False)
    cv.put(face & (cv.X >= T - 6), st["shade"])
    cv.put(edge(face), st["line"])
    _merlon_row(cv, 0, T, gy - WALLH + 2, st, step=39, mw=9, x_off=0)
    return Sprite(cv.a.copy(), T // 2, gy, (1, 1), WALLH, "box", None, "wall ns")


def _wall_tower(v=0):
    st = LSTONE
    r, H_ = 30, WALLH + 30
    cv = Cv(T + 24, T + H_ + 110)
    cx, gy = (T + 24) // 2, T + H_ + 110
    yc = gy - T // 2                           # the tower's centre stands on the tile's centre
    body = (cv.box(cx - r, yc - H_ - r // 2, cx + r + 1, yc)) | cv.ell(cx + 0.5, yc, r + 0.5, r * 0.5)
    cv.put(body, st["fill"])
    tex_stone(None, cv, body, st, cx - r, yc - H_ - r, cx + r + 1, yc + r, 21 + v, course=12, block=(14, 20),
              quoins=False)
    cv.put(body & (cv.X > cx + r * 0.5), st["shade"])
    cv.put(body & (cv.X > cx + r * 0.5) & ((cv.Y - yc) % 12 == 0), dk(st["shade"], 0.94))
    cv.put(body & (cv.X < cx - r + 5), st["hi"])
    for sy in (yc - H_ + 18, yc - 46):
        slit = cv.box(cx - 2, sy, cx + 2, sy + 14)
        cv.put(slit, DOORWAY)
    cv.put(edge(body), st["line"])
    ty = yc - H_ - r // 2
    ring = cv.ell(cx + 0.5, ty, r + 3.5, r * 0.5 + 2) | cv.box(cx - r - 3, ty, cx + r + 4, ty + 8)
    cv.put(ring, st["fill"])
    cv.put(ring & (cv.X > cx + r * 0.5), st["shade"])
    cv.put(edge(ring), st["line"])
    for k in range(-2, 3):
        mx = cx + k * 13
        mf = cv.box(mx - 4, ty - 4 + abs(k) * 2, mx + 5, ty + 8)
        cv.put(mf, st["fill"] if k <= 0 else st["shade"])
        cv.put(edge(mf), st["line"])
    cone = cv.poly([(cx - r - 2, ty - 2), (cx + 0.5, ty - 56), (cx + r + 3, ty - 2)])
    cv.put(cone, SLATE["hi"])
    cv.put(cone & (cv.X > cx - 6), SLATE["fill"])
    cv.put(cone & (cv.X > cx + 8), SLATE["shade"])
    for y in range(ty - 8, ty - 52, -7):
        cv.put(cone & (cv.Y == y), SLATE["line"] if False else dk(SLATE["fill"], 0.92))
    cv.put(edge(cone), SLATE["line"])
    cv.put(cv.box(cx, ty - 68, cx + 1, ty - 55), IRON["line"])
    fl = cv.poly([(cx + 1, ty - 68), (cx + 13, ty - 64), (cx + 1, ty - 60)])
    cv.put(fl, (226, 150, 162))
    cv.put(edge(fl), (170, 100, 116))
    return finish(cv, cx, gy, (1, 1), H_, "box", name="wall tower", extra=dict(top=gy - (ty - 68)))


def _wall_gate(v=0):
    """The town gate: three tiles of wall with a round arch and a raised portcullis, a gatehouse above with
    banners. The middle tile is the way through (door column 1)."""
    W_ = 3 * T
    gh = WALLH + 24                         # the gatehouse stands a little above the wall
    up = gh + T + 30
    cv = Cv(W_, T + up)
    gy = T + up
    st = LSTONE
    walk = cv.box(0, gy - gh - T, W_, gy - gh)
    cv.put(walk, WALKC["fill"])
    cv.put(walk & (cv.Y < gy - gh - T + 10), WALKC["shade"])
    cv.put(walk & (cv.Y == gy - gh - T + 10), WALKC["line"])
    _merlon_row(cv, 0, W_, gy - gh - T + 10, st, mh=8, deep=4)
    face = cv.box(0, gy - gh, W_, gy)
    cv.put(face, st["fill"])
    tex_stone(None, cv, face, st, 0, gy - gh, W_, gy, 31 + v, course=12, block=(20, 28), quoins=True)
    cv.put(face & (cv.X >= W_ - 6), st["shade"])
    cx = W_ // 2
    r = 24
    arch = (cv.box(cx - r, gy - 60, cx + r + 1, gy)) | cv.ell(cx + 0.5, gy - 60, r + 0.5, r)
    ring = (cv.box(cx - r - 6, gy - 60, cx + r + 7, gy)) | cv.ell(cx + 0.5, gy - 60, r + 6.5, r + 6)
    cv.put(ring & ~arch, st["hi"])
    cv.put((ring & ~arch) & (cv.X > cx + r - 2), st["fill"])
    cv.put(edge(ring) & (cv.Y < gy - 1), st["line"])
    cv.put(arch, DOORWAY)
    cv.put(arch & (cv.Y >= gy - 8), mix(DOORWAY, (170, 160, 176), 0.55))
    # the portcullis, raised: its lower bars and spikes hang in the arch's crown
    pc = arch & (cv.Y < gy - 58)
    cv.put(pc & ((cv.X - cx) % 7 == 0), IRON["shade"])
    cv.put(pc & ((cv.Y - gy) % 8 == 0), IRON["shade"])
    for x in range(cx - 21, cx + 22, 7):
        cv.put(cv.box(x, gy - 58, x + 1, gy - 53), IRON["line"])
    cv.put(edge(arch) & (cv.Y < gy - 1), st["line"])
    cv.put(cv.box(0, gy - gh + 2, W_, gy - gh + 4), st["shade"])
    _merlon_row(cv, 0, W_, gy - gh + 2, st)
    cv.put(edge(face) & (cv.Y > gy - gh + 1), st["line"])
    for x in (cx - 46, cx + 46):
        bar = cv.box(x - 9, gy - gh + 12, x + 10, gy - gh + 14)
        cv.put(bar, BRASS["line"])
        bn = cv.poly([(x - 7, gy - gh + 14), (x + 8, gy - gh + 14), (x + 8, gy - gh + 50), (x + 0.5, gy - gh + 44),
                      (x - 7, gy - gh + 50)])
        c = pick([(226, 150, 162), (150, 170, 222)], 881, v)
        cv.put(bn, c)
        cv.put(bn & (cv.X >= x + 5), dk(c, 0.9))
        cv.put(edge(bn), dk(c, 0.66, 1.2))
        icon(cv, "star", x + 0.5, gy - gh + 26)
    lantern_at(cv, cx - r - 12, gy - 52, -1)
    lantern_at(cv, cx + r + 12, gy - 52, 1)
    return Sprite(cv.a.copy(), W_ // 2, gy, (3, 1), gh, "box", 1, "town gate")


PIER = mat((222, 204, 178), (204, 184, 156), (238, 224, 202), (150, 126, 104))


def _ripple(cv, x, y):
    ring = cv.ell(x, y, 6, 2) & ~cv.ell(x, y - 0.5, 4, 1.2)
    cv.put(ring, (236, 244, 250))


def _pier_post(cv, x, top, wy):
    p = cv.box(x - 2, top, x + 3, wy + 1)
    cv.put(p, PIER["shade"])
    cv.put(p & (cv.X == x + 2), PIER["line"])
    cv.put(edge(p), PIER["line"])
    _ripple(cv, x + 0.5, wy)


def pier(kind="ew", style="port", v=0):
    """A wooden pier or boardwalk on posts in the water, its deck 8 px above the water, one tile:
    ew | ns | cross (a full square, for corners, T and X joins) | end_e | end_w | end_s (the seaward end of a
    north-south pier). North-south piers are 36 px wide in the tile's middle; east-west boardwalks fill the tile.
    Lies flat (no shadow)."""
    up = 10
    cv, oy = _tile(up)
    z = 8
    wy = oy + T                    # the water line at the tile's south edge
    pm = PIER
    sd = _sid("pier", kind) + v
    if kind in ("ew", "end_e", "end_w", "cross"):
        x0 = 6 if kind == "end_w" else 0
        x1 = T - 6 if kind == "end_e" else T
        deck = cv.box(x0, oy - z, x1, wy - 6 - z)
        cv.put(deck, pm["fill"])
        if kind == "cross":
            for y in range(oy - z, wy - 6 - z):
                if (y - oy + z) % 8 == 7:
                    cv.put(deck & (cv.Y == y), pm["shade"])
        else:
            for x in range(x0, x1):
                if x % 8 == 7:
                    cv.put(deck & (cv.X == x), pm["shade"])
                elif x % 8 == 3 and h(sd, x // 8) < 0.35:
                    y = oy + 4 + int(h(sd, x // 8, 1) * 24) - z
                    cv.put(deck & (cv.X == x) & (cv.Y >= y) & (cv.Y < y + 3), pm["shade"])
        beam = cv.box(x0, wy - 6 - z, x1, wy - z)
        cv.put(beam, pm["shade"])
        cv.put(beam & (cv.Y == wy - 6 - z), pm["hi"])
        cv.put(beam & (cv.Y == wy - z - 1), pm["line"])
        posts = {"ew": [4, 28], "cross": [4, T - 5], "end_e": [4, x1 - 4], "end_w": [x0 + 3, 28]}[kind]
        for px in posts:
            _pier_post(cv, px, wy - z - 6, wy)
        if kind in ("end_e", "end_w"):
            ex = x0 if kind == "end_w" else x1 - 1
            cv.put(cv.box(ex, oy - z, ex + 1, wy - z), pm["line"])
            bx = x0 + 6 if kind == "end_w" else x1 - 12
            bol = cv.box(bx, oy + 4 - z, bx + 6, oy + 14 - z)
            cv.put(bol, IRON["fill"])
            cv.put(bol & (cv.Y == oy + 4 - z), IRON["hi"])
            cv.put(edge(bol), IRON["line"])
    else:
        x0, x1 = 6, T - 6
        y1 = wy - 6 - z
        deck = cv.box(x0, 0, x1, y1 if kind == "end_s" else wy - z)
        cv.put(deck, pm["fill"])
        for y in range(0, wy):
            if (y - oy) % 8 == 7:
                cv.put(deck & (cv.Y == y), pm["shade"])
        cv.put(deck & (cv.X == x0), pm["line"])
        cv.put(deck & (cv.X == x1 - 1), pm["line"])
        cv.put(deck & (cv.X == x1 - 2), pm["shade"])
        for px in (x0 + 1, x1 - 3):
            _pier_post(cv, px, wy - z - 2 if kind == "ns" else wy - z, wy)
        if kind == "end_s":
            beam = cv.box(x0, y1, x1, wy - z)
            cv.put(beam, pm["shade"])
            cv.put(beam & (cv.Y == y1), pm["hi"])
            cv.put(edge(beam), pm["line"])
            for bx in (x0 + 3, x1 - 9):
                bol = cv.box(bx, y1 - 12, bx + 6, y1 - 2)
                cv.put(bol, IRON["fill"])
                cv.put(bol & (cv.Y == y1 - 12), IRON["hi"])
                cv.put(edge(bol), IRON["line"])
    return Sprite(cv.a.copy(), T // 2, oy + T, (1, 1), 0, "flat", None, f"pier {kind}")


# ================================================================== sheets
def grid_scene(W, H, places, path, bg="grass", patches=(), labels=()):
    """Render pieces placed on the tile grid: places = [(sprite, tile x, tile y)] with the piece's footprint's
    south-west tile at (tile x, tile y); patches = [(terrain, x0, y0, x1, y1)] in tiles; shadows cast and toned
    like sprite.sheet()."""
    img = sprite.ground(bg, W * T, H * T)
    for (name, x0, y0, x1, y1) in patches:
        img[y0 * T:y1 * T, x0 * T:x1 * T] = sprite.ground(name, (x1 - x0) * T, (y1 - y0) * T)
    grid = np.zeros(img.shape[:2], bool)
    grid[::T, :] = True
    grid[:, ::T] = True
    img[grid, :3] = (img[grid, :3] * 0.95).astype(np.uint8)
    shade = np.zeros(img.shape[:2], np.float32)
    pl = []
    for (sp, tx, ty) in places:
        x = int(tx * T + sp.foot[0] * T / 2)
        y = (ty + 1) * T
        pl.append((sp, x, y))
    for sp, x, y in pl:
        sprite.cast(shade, sp, x, y)
    img = sprite.apply_shade(img, shade)
    for sp, x, y in sorted(pl, key=lambda p: p[2]):
        sprite.paste(img, sp, x, y)
    img[..., :3] = ow.tone(img)[..., :3]
    im = Image.fromarray(img, "RGBA").convert("RGB")
    d = ImageDraw.Draw(im)
    for (txt, tx, ty) in labels:
        d.text((tx * T + 2, ty * T + 2), txt, fill=(80, 80, 100))
    im.save(path)
    return im.size


def linear_sheet(path):
    """Every linear piece on its own (top left), then put together: a fenced pen with a gate, a hedged garden,
    a stretch of the town wall with its towers, a north-south run and the gate, and a pier and a boardwalk."""
    places, labels = [], []
    rows = [("fence", fence, ["ew", "ns", "ne", "nw", "se", "sw", "end_e", "end_w", "gate"], 2),
            ("hedge", hedge, ["ew", "ns", "ne", "nw", "se", "sw", "end_e", "end_w"], 5),
            ("pier", pier, ["ew", "ns", "cross", "end_e", "end_w", "end_s"], 8)]
    for (nm, fn, kinds, y) in rows:
        labels.append((nm, 0, y - 1))
        for i, k in enumerate(kinds):
            places.append((fn(k), 1 + 2 * i, y))
            labels.append((k, 1 + 2 * i, y + 1))
    # a fenced pen: its fence line runs on the tiles' south edges and up their middles
    ox, oy = 21, 1
    labels.append(("fenced pen with gate", ox, oy - 1))
    pen = {(0, 0): "se", (5, 0): "sw", (0, 4): "ne", (5, 4): "nw"}
    for i in range(1, 5):
        pen[(i, 0)] = "ew"
        pen[(i, 4)] = "gate" if i == 2 else "ew"
    for j in range(1, 4):
        pen[(0, j)] = "ns"
        pen[(5, j)] = "ns"
    for (i, j), k in pen.items():
        places.append((fence(k), ox + i, oy + j))
    places.append((haystack("farm", 0), ox + 3, oy + 2))
    # a hedged garden with a gap to walk in
    ox, oy = 21, 8
    labels.append(("hedged garden", ox, oy - 1))
    hg = {(0, 0): "se", (5, 0): "sw", (0, 3): "ne", (5, 3): "nw", (1, 3): "ew", (2, 3): "end_e", (4, 3): "end_w"}
    for i in range(1, 5):
        hg[(i, 0)] = "ew"
    for j in range(1, 3):
        hg[(0, j)] = "ns"
        hg[(5, j)] = "ns"
    for (i, j), k in hg.items():
        places.append((hedge(k), ox + i, oy + j))
    places.append((flower_bed("farm", 1, 2), ox + 1, oy + 2))
    places.append((fountain("farm", 0), ox + 3, oy + 2)) if False else None
    places.append((bench("farm", 0), ox + 4, oy + 1))
    # the town wall: towers at the corners, runs, the gate, a run going north on each side
    ox, oy = 1, 22
    labels.append(("town wall: tower, ew, gate (3 tiles), ns", ox, 12))
    seq = ["tower", "ew", "ew", "gate", None, None, "ew", "ew", "tower"]
    for i, k in enumerate(seq):
        if k:
            places.append((town_wall(k, v=i), ox + i, oy))
    for x in (ox, ox + 8):
        for j in range(1, 5):
            places.append((town_wall("ns", v=j), x, oy - j))
        places.append((town_wall("tower", v=x), x, oy - 5))
    for (txt, tx, ty) in (("tower", ox, oy + 1), ("ew", ox + 1, oy + 1), ("gate", ox + 4, oy + 1),
                          ("ns", ox + 8, oy - 2)):
        labels.append((txt, tx, ty))
    # a pier and a boardwalk over the water
    ox, oy = 15, 15
    labels.append(("pier (ns, cross, end_s) and boardwalk (ew, end_e, end_w)", ox, 13))
    for j in range(0, 6):
        places.append((pier("ns", v=j) if j != 3 else pier("cross"), ox + 5, oy + j))
    places.append((pier("end_s"), ox + 5, oy + 6))
    places.append((pier("end_w"), ox + 1, oy + 3))
    for i in range(2, 5):
        places.append((pier("ew", v=i), ox + i, oy + 3))
    for i in range(6, 9):
        places.append((pier("ew", v=i), ox + i, oy + 3))
    places.append((pier("end_e"), ox + 9, oy + 3))
    places.append((rowboat("port", 1), ox + 7, oy + 5))
    places.append((sailboat("port", 0), ox + 1, oy + 7))
    patches = [("water", 0, 7, 13, 10), ("sand", 14, 13, 30, 15), ("water", 14, 15, 30, 26)]
    return grid_scene(30, 26, places, path, "grass", patches, labels)


# ================================================================== catalog, sheets, index
OTHER = ("castle", "port", "desert", "snow", "swamp", "mine")
BG = dict(farm="grass", castle="grass", port="sand", desert="desert", snow="snow", swamp="swamp", mine="dirt")


def _specs():
    """(catalog key, function, list of argument tuples): what catalog() makes, in sheet order."""
    sp = [("farm/house", house, [("farm", 0, "small"), ("farm", 1, "small"), ("farm", 2, "medium"),
                                  ("farm", 3, "medium"), ("farm", 4, "large"), ("farm", 5, "large")]),
          ("farm/inn", inn, [("farm", 0), ("farm", 1)]),
          ("farm/item_shop", item_shop, [("farm", 0), ("farm", 1)]),
          ("farm/weapon_shop", weapon_shop, [("farm", 0), ("farm", 1)]),
          ("farm/armor_shop", armor_shop, [("farm", 0), ("farm", 1)]),
          ("farm/magic_shop", magic_shop, [("farm", 0), ("farm", 1)]),
          ("farm/tavern", tavern, [("farm", 0), ("farm", 1)]),
          ("farm/church", church, [("farm", 0), ("farm", 1)]),
          ("farm/elder_house", elder_house, [("farm", 0), ("farm", 1)]),
          ("farm/barn", barn, [("farm", 0), ("farm", 1)])]
    for st in OTHER:
        sp += [(f"{st}/house", house, [(st, 0, "small"), (st, 1, "medium"), (st, 2, "large"), (st, 3, "medium")]),
               (f"{st}/inn", inn, [(st, 0), (st, 1)]),
               (f"{st}/item_shop", item_shop, [(st, 0), (st, 1)]),
               (f"{st}/smith", smith, [(st, 0), (st, 1)]),
               (f"{st}/church", church, [(st, 0), (st, 1)])]
        sp += {"castle": [("castle/library", library, [("castle", 0), ("castle", 1)]),
                          ("castle/banner", banner, [("castle", 0), ("castle", 1), ("castle", 2)]),
                          ("castle/guard_post", guard_post, [("castle", 0)])],
               "port": [("port/warehouse", warehouse, [("port", 0), ("port", 1)]),
                        ("port/fish_rack", fish_rack, [("port", 0), ("port", 1)]),
                        ("port/nets", nets, [("port", 0)]),
                        ("port/rowboat", rowboat, [("port", 0), ("port", 1), ("port", 2)]),
                        ("port/sailboat", sailboat, [("port", 0), ("port", 1), ("port", 2)])],
               "desert": [("desert/tent", tent, [("desert", 0), ("desert", 1), ("desert", 2)]),
                          ("desert/bazaar_stall", bazaar_stall, [("desert", 0), ("desert", 1), ("desert", 2)])],
               "snow": [("snow/sled", sled, [("snow", 0), ("snow", 1)]),
                        ("snow/woodpile", woodpile, [("snow", 0), ("snow", 1)])],
               "swamp": [("swamp/lantern_post", lantern_post, [("swamp", 0)])],
               "mine": [("mine/headframe", headframe, [("mine", 0)]),
                        ("mine/water_tower", water_tower, [("mine", 0)]),
                        ("mine/ore_cart", ore_cart, [("mine", 0), ("mine", 1)]),
                        ("mine/rail", rail, [("mine", 0, k) for k in ("ew", "ns", "end_e", "end_w")])]}[st]
    for fn in (well, fountain, statue, market_stall, notice_board, lamp_post, bench, flower_bed, crates, barrels,
               sacks, cart, laundry_line, woodpile, haystack, signpost):
        args = [("farm", 0), ("farm", 1), ("farm", 2)]
        if fn is lamp_post:
            args = [("farm", 0), ("castle", 0), ("snow", 1)]
        if fn is statue:
            args = [("farm", 0), ("farm", 1)]
        if fn is market_stall:
            args = [("farm", v) for v in range(6)]
        if fn is cart:
            args = [("farm", v) for v in range(4)]
        sp.append((f"props/{fn.__name__}", fn, args))
    sp += [("linear/fence", fence, [(k,) for k in ("ew", "ns", "ne", "nw", "se", "sw", "end_e", "end_w", "gate")]),
           ("linear/hedge", hedge, [(k,) for k in ("ew", "ns", "ne", "nw", "se", "sw", "end_e", "end_w")]),
           ("linear/town_wall", town_wall, [(k,) for k in ("ew", "ns", "tower", "gate")]),
           ("linear/pier", pier, [(k,) for k in ("ew", "ns", "cross", "end_e", "end_w", "end_s")])]
    return sp


def catalog():
    """name -> list of example Sprites (several variants each), e.g. "farm/house", "port/sailboat",
    "props/well", "linear/fence". Takes about half a minute."""
    return {key: [fn(*a) for a in args] for key, fn, args in _specs()}


def write_sheets(cat, out):
    """The contact sheets, from a catalog."""
    import os
    os.makedirs(out, exist_ok=True)
    done = []
    def put(name, sprites, bg, per_row=6):
        # sheet() snaps anchors to half tiles without counting it in the sheet's width: give each sprite 24 px of
        # slack on its right so nothing is cut off
        import copy
        padded = []
        for s_ in sprites:
            c = copy.copy(s_)
            c.img = np.pad(s_.img, ((0, 0), (0, 24), (0, 0)))
            padded.append(c)
        p = os.path.join(out, name)
        sprite.sheet(padded, p, bg=bg, per_row=per_row)
        done.append(p)
    put("town_farm.png", [s for k, v in cat.items() if k.startswith("farm/") for s in v], "grass", 5)
    for st in OTHER:
        sps = [s for k, v in cat.items() if k.startswith(st + "/") and k not in ("port/rowboat", "port/sailboat")
               for s in v]
        put(f"town_{st}.png", sps, BG[st], 5)
    put("town_port_boats.png", cat["port/rowboat"] + cat["port/sailboat"], "water", 3)
    put("town_props.png", [s for k, v in cat.items() if k.startswith("props/") for s in v], "grass", 9)
    p = os.path.join(out, "town_linear.png")
    linear_sheet(p)
    done.append(p)
    return done


NOTES = {
    "house": "Sizes: small 3x2 (or 2x2 in the swamp), medium 3x2 two storeys or 4x2, large 5-6x3. The door's "
             "column varies with v: read sprite.door.",
    "inn": "Double door, lantern, bed sign on the corner nearest the door.",
    "item_shop": "Display window with an awning and a goods table; potion-flask sign.",
    "weapon_shop": "Weapon rack by the door; sword sign. Farm towns have separate weapon and armour shops.",
    "armor_shop": "Armour stand by the door; shield sign.",
    "smith": "The regions' combined weapons-and-armour shop: forge chimney (smoking), rack, armour stand, anvil; "
             "anvil sign.",
    "magic_shop": "The star-chart shop: an observatory dome with a telescope on the roof; star sign.",
    "tavern": "Lit windows, barrels, mug sign.",
    "church": "Farm/castle/mine: chapel with a belfry and spire (sun or star, no cross); desert: domed temple; "
              "port: whitewashed chapel with a blue dome; snow: log lodge shrine; swamp: shrine on stilts. "
              "extra['top'] = px from the anchor to the spire/dome tip.",
    "elder_house": "Two storeys with a porch (24 px deep) across the front: the porch is inside the footprint.",
    "barn": "Big double door (two tiles' worth) - the door column is the opening's middle.",
    "library": "Castle library: columns, tall windows, an observatory turret; book sign.",
    "warehouse": "Port warehouse: sliding door, hoist beam; fish sign.",
    "headframe": "Two tiles wide, about five tall; the shaft house's door is at its foot (south).",
    "water_tower": "About four tiles tall; place it at the edge of town so it doesn't hide doors.",
    "rowboat": "Lies on water; flat shadow (none). Anchor at the hull's south side.",
    "sailboat": "Lies on water; the mast stands up about two tiles but the sprite casts no shadow (flat).",
    "fence": "Tiles seamlessly: east-west pieces on the tile's south edge, north-south up its middle, corner "
             "posts at the tile's bottom middle. Corners are named by their arms (se = the north-west corner of "
             "a pen). gate: walkable.",
    "hedge": "Tiles seamlessly like the fence: 28 px tall, 20 px thick. Leave a gap (end_e / end_w) to walk in.",
    "town_wall": "One tile thick, 96 px tall, wall-walk with merlons. ew pieces stand on the tile's south edge. "
                 "A north-south run: every piece draws its walk and its south face; y-sorted, the run shows one "
                 "walk and one face at its south end. tower: round, for corners and ends. gate: 3 tiles, the "
                 "middle tile is the way through.",
    "pier": "Flat, no shadow; the deck stands 8 px above the water. cross for corners and T joins. A north-south "
            "pier is 36 px wide, an east-west boardwalk fills its tile.",
    "rail": "Flat, one tile; ew rails run along the tile's middle.",
    "fountain": "Flat (no cast shadow) - its basin is round; 2x2.",
    "flower_bed": "Flat, w tiles wide (default 2).",
    "market_stall": "Box shadow, 2x1; goods vary with v (fruit, bread, fish, pots, cloth, vegetables).",
    "lamp_post": "Wooden post with a hanging lantern (farm, swamp, snow, mine) or an iron lamp (castle, port, "
                 "desert).",
}


def write_index(cat, path):
    import inspect
    lines = ["# Town kit index", "",
             "Made by `src/town.py` (`python -I town.py` from `src`; numpy + Pillow). Sheets in this folder: "
             "`town_farm.png`, `town_castle.png`, `town_port.png`, `town_port_boats.png`, `town_desert.png`, "
             "`town_snow.png`, `town_swamp.png`, `town_mine.png`, `town_props.png`, `town_linear.png`.", "",
             "## Conventions", "",
             "- Every function returns a `sprite.Sprite`; colours are pre-tone (`sprite.sheet()` tones them).",
             "- **Anchor** `(ax, ay)`: the middle of the footprint's south edge, on the ground (for most buildings "
             "the foot of the facade; with a porch, the porch's front edge). Facades face south: the door is on "
             "the south side, so the road or path goes along the tile row just below the anchor.",
             "- **foot** `(w, d)` in tiles: the true base rectangle of the walls, centred on `ax`, `d` tiles north "
             "of `ay`. Use it for collision; Carl walks in front of (south of) it. Porches and swamp stilt "
             "platforms are inside it.",
             "- **door**: the tile column of the door, counted from the footprint's west column (0). The door tile "
             "is the tile in that column on the footprint's south row; Carl enters from the tile below it.",
             "- **height**: how far it stands up (ridge or roof top, px); it drives the cast shadow. Spires and "
             "domes reach higher: `extra['top']` is the px from the anchor to the tip where set.",
             "- **shadow**: `box` for buildings (the footprint swept up by height: it hugs the building), `shear` "
             "for upright props, `flat` for things lying on the ground or water (no shadow). No shadow is drawn "
             "into the images.",
             "- Hanging signs stick out about 20 px past the wall corner on the side nearest the door; leave the "
             "tile beside that corner free (or put a lamp there).",
             "- Every function takes `style` (farm, castle, port, desert, snow, swamp, mine) and a variant `v`: "
             "palette shades, width, roof shape, windows, chimneys, flower boxes and details change with `v` "
             "and are deterministic.",
             "- Swamp buildings stand on stilts (24 px up): their footprint is the platform; foam rings mark the "
             "water around the posts.",
             "- Linear pieces are one tile each, anchored at the tile's bottom middle (`ax = 24`, `ay = tile "
             "bottom`), so place them like tiles; see `town_linear.png` for assembled examples.",
             "", "## Functions", ""]
    groups = {}
    for key, fn, args in _specs():
        groups.setdefault(fn, []).append((key, args))
    for fn, uses in groups.items():
        doc = (inspect.getdoc(fn) or "").split("\n\n")[0].replace("\n", " ")
        lines += [f"### `{fn.__name__}{inspect.signature(fn)}`", "", doc, ""]
        if fn.__name__ in NOTES:
            lines += ["Placement: " + NOTES[fn.__name__], ""]
        lines += ["| catalog key | args | sprite | foot (w,d) | height | door col | shadow | image w x h |",
                  "|---|---|---|---|---|---|---|---|"]
        for key, args in uses:
            for a, s in zip(args, cat[key]):
                lines.append(f"| {key} | {', '.join(map(str, a))} | {s.name} | {s.foot[0]},{s.foot[1]} | "
                             f"{s.height} | {'' if s.door is None else s.door} | {s.shadow} | "
                             f"{s.img.shape[1]} x {s.img.shape[0]} |")
        lines.append("")
    open(path, "w", encoding="utf-8").write("\n".join(lines))
    return path


if __name__ == "__main__":
    import os
    import time
    t0 = time.time()
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "out", "kit")
    cat = catalog()
    print("catalog", sum(len(v) for v in cat.values()), "sprites", round(time.time() - t0, 1), "s")
    for p in write_sheets(cat, out):
        print(os.path.normpath(p))
    print(os.path.normpath(write_index(cat, os.path.join(out, "town_index.md"))))
    print("done", round(time.time() - t0, 1), "s")
