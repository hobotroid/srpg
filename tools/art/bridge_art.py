"""Draw the Ship of the Imagination's bridge after the bridge of *Cosmos* (1980), in the game's own style, and cut it
into the game's files. This is the long hall the user approved as a mock-up, ported as it was drawn: warm when the
ship is powered, blue and dark when it is not.

Drawn from my own geometry, modelled on the photos of the set (nothing traced or sampled):
    the hall        a tent of pale facets: tall side walls (splayed out, RPG licence) crossed by heavy ribs that lean
                    towards the screen, fine tension cables in the panels between them, a low bench at their feet
    the far wall    the end arch and a crossbeam framing a deep bevelled recess; a pale panel in it holds the screen,
                    a wide irregular hexagon (glass left clear: the picture is a sprite behind it)
    the floor       broad pale facets whose seams run to the console, a raised runway down the middle, pools of light
    the console     (object, like the bosses) a flared pedestal with a dark slanted top, a white high-backed swivel
                    chair behind it facing the screen; frame 0 dark, frames 1.. lit
    the pentagon    (object, a floor decal) black glass in a pale raised rim, a spiral galaxy in it; frame 0 dark,
                    frames 1.. lit (the galaxy twinkles)

Lighting is baked per palette: warm (powered: peach and pink) and dark (unpowered: the pale room under blue starlight,
dimmed). One geometry, two palettes: the room is drawn once as a map of colour roles. The hall is long: the door is
about a screen from the console, and the camera scrolls up the hall to it.

Files written:
    assets/tileset.png                     the bridge's tiles from y=2352 (rows 0-2351 must stay byte-identical:
                                           checked against their hash). Both rooms are cut on the 48 grid and each
                                           distinct (dim, lit) pair gets one slot: the dim set from atlas row 49, R
                                           rows of it, the lit set R rows later (lit index = dim index + R*17)
    assets/objects/ship_console.png        5 frames of 144x96: frame 0 dark, frames 1-4 lit (the lamps blink and the
                                           display runs)
    assets/objects/ship_floor_display.png  5 frames of 144x144: frame 0 dark, frames 1-4 lit (the galaxy twinkles)
    assets/backgrounds/ship_galaxy.png     the screen's picture when powered; unpowered, the screen shows the
                                           drifting starfield (ship_stars.png, from ship_art.py) at about 55%
    tools/art/bridge_layout.json           the map's cells and the objects' places, for the ship map
    maps/tileset_48grid.tres               source 1's atlas tiles for the bridge rows
    docs/art/ship/                         previews: bridge_dark*, bridge_lit*, bridge_tiles*, ship_console*,
                                           ship_floor_display*

Rerunnable: everything is drawn from fixed seeds, so a second run writes the same bytes. ship_art.py writes none of
these files, so the two scripts can run in either order.

usage (from the repo root): python tools/art/bridge_art.py           write the files, then check them
                            python tools/art/bridge_art.py --check   check the files only (writes nothing)
"""
import hashlib
import io
import json
import math
import os
import re
import sys

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ship_art import (Splat, Oblique, lambert, tones, edge_of, outline_silhouette, part_lines,  # noqa: E402
                      ship_stars, wrap_blur, on_bg, frame_strip, KY, KZ, T, BLACK, GLOW)
from enemy_frames import canvas, over  # noqa: E402

COLS = 17                           # the tileset's columns
TILESET = 'assets/tileset.png'
TILESET_H = 2352                    # the tileset's own rows; the bridge's tiles go below
TILESET_SHA = '18779fefc6b1c14a4d214527ebe9e0f5fbe0ffe839c85898cd8afcc518e77739'   # rows 0-2351, RGBA bytes
DIM_ROW = TILESET_H // T            # the dim set's first atlas row: 49
CONSOLE_PNG = 'assets/objects/ship_console.png'
FLOOR_DISPLAY_PNG = 'assets/objects/ship_floor_display.png'
GALAXY_PNG = 'assets/backgrounds/ship_galaxy.png'
STARS_PNG = 'assets/backgrounds/ship_stars.png'     # ship_art.py's; read here only to check the composite
LAYOUT = 'tools/art/bridge_layout.json'
TRES = 'maps/tileset_48grid.tres'
PREVIEW_DIR = 'docs/art/ship'

# the approved mock-up's renders (the whole room, the objects drawn in, Carl at the door), as sha256 of their RGB bytes
APPROVED = {'warm': 'f2fb091e8438737c8b6aee622661091e7e29ce33add7b95568ff2ceb3d2c00e3',     # bridge_lit_warm.png
            'dark': '4575bf249bbf842018f2118ad19e2eec36e73c474fff7913f877223ef6f42a3a'}     # bridge_dark.png

# ================================================================================================ the room's plan

TW, TH = 15, 22                      # tiles
W, H = TW * T, TH * T                # 720 x 1056
CX = W // 2
SIDE = 144                           # each side wall band, 3 tiles
BENCH = 12                           # the low bench at the foot of the side walls (part of the wall band)
TOPW = 10                            # the dark wall-top strip round the outside
FACE_Y = 264                         # the far wall meets the floor here (row 5 is half wall, half floor)
SOUTH_Y = 1032                       # the near wall's top band starts here (its row is half floor, half band)
FX0, FX1 = SIDE, W - SIDE            # the floor's left and right edges
DOOR_X0, DOOR_X1 = CX - 24, CX + 24  # the door: a gap in the near band, one tile wide

RIB_W = 17                           # a rib's width, measured down the band
RIB_RISE = 124                       # how far a rib drops between the bench and the wall top (leans to the screen)
RIB_BOW = 0.5                        # a rib's bow (0: straight)
RIB_STEP = 96                        # ribs repeat every 2 tiles
RIB_Y0 = 300                         # a rib's inner end, at the bench

SCREEN_C = (CX, 178)                 # the hexagonal screen
# the screen's corners about its centre: shallow peaks top and bottom (off-centre), slanted sides
SCREEN_PTS = [(-114, -48), (-16, -60), (116, -50), (112, 50), (18, 60), (-118, 46)]
PANEL = (CX - 140, 104, CX + 140, 250)   # the pale panel round the screen

CONSOLE_AT = (CX, 344)               # the console's model origin on the floor (room pixels)
PENT_C = (CX, 946)                   # the pentagon's centre
PENT_R = 72                          # its circumradius (plan)
CARL_AT = (CX + 30, 980)             # Carl's frame, top-left, just inside the door (in the approved renders)

# the map: the walkable floor (and the door, which is the portal); everything else collides
FLOOR_COLS, FLOOR_ROWS = range(3, 12), range(6, 21)
DOOR = (7, 21)
PLAYER_START = (336, 960)            # the leader's 48x48 frame, top-left: the tile just north of the door
PIC_BOX = (CX - 130, SCREEN_C[1] - 70, 260, 140)     # the screen's picture: x, y, w, h (it covers the glass)

# ================================================================================================ palettes

# roles: 0 clear, 1 black, 2 void, 3 wall top, 4 wall-top highlight, 10..18 the room's ramp (light to dark),
# 30..38 the far end's ramp (in both sets the far end takes the room's own ramp)
CLEARR, BLK, VOID, TOP, TOPHI = 0, 1, 2, 3, 4
R = [10 + i for i in range(9)]
E = [30 + i for i in range(9)]

# the pale room under lavender-blue starlight: the unpowered set is this, dimmed
BLUE = [(248, 248, 255), (228, 231, 247), (206, 212, 238), (178, 189, 228), (146, 162, 214),
        (112, 132, 194), (80, 100, 164), (52, 70, 130), (32, 44, 92)]


def dim(c):
    """The unpowered bridge: much darker and bluer, lit only by starlight (the room is far paler than the old one,
    so this dims harder than the old bridge did)."""
    return tuple(int(round(v)) for v in (c[0] * 0.40 + 6, c[1] * 0.42 + 8, c[2] * 0.46 + 22))


RAMPS = {
    # powered: the room under peach and pink (photos 2, 4)
    'warm': [(255, 242, 226), (250, 222, 198), (242, 198, 172), (230, 172, 146), (210, 142, 122),
             (180, 110, 100), (142, 80, 82), (102, 54, 64), (66, 34, 48)],
    'dark': [dim(c) for c in BLUE],
}
TOPS = {'warm': ((86, 46, 58), (114, 66, 76), (26, 14, 20)),
        'dark': ((28, 28, 54), (38, 38, 68), (10, 10, 20))}


def palette(mode):
    pal = np.zeros((256, 4), np.uint8)
    pal[BLK] = (0, 0, 0, 255)
    top, tophi, void = TOPS[mode]
    pal[VOID] = void + (255,)
    pal[TOP] = top + (255,)
    pal[TOPHI] = tophi + (255,)
    for i, c in enumerate(RAMPS[mode]):
        pal[R[i]] = c + (255,)
        pal[E[i]] = c + (255,)
    return pal


# ================================================================================================ drawing helpers

class Roles:
    """The room as a map of colour roles, drawn with PIL on an 8-bit image."""

    def __init__(self, w, h, fill=VOID):
        self.im = Image.new('L', (w, h), fill)
        self.d = ImageDraw.Draw(self.im)

    def poly(self, pts, role, outline=None):
        pts = [tuple(map(float, p)) for p in pts]
        self.d.polygon(pts, fill=role)
        if outline is not None:
            self.d.line(pts + [pts[0]], fill=outline, width=1)

    def line(self, pts, role):
        self.d.line([tuple(map(float, p)) for p in pts], fill=role, width=1)

    def rect(self, x0, y0, x1, y1, role):
        self.d.rectangle([x0, y0, x1 - 1, y1 - 1], fill=role)

    def arr(self):
        return np.array(self.im)


def screen_poly():
    return [(SCREEN_C[0] + x, SCREEN_C[1] + y) for x, y in SCREEN_PTS]


def rrect_mask(w, h, x0, y0, x1, y1, r):
    yy, xx = np.mgrid[0:h, 0:w]
    px, py = xx + 0.5, yy + 0.5
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    qx = np.abs(px - cx) - ((x1 - x0) / 2 - r)
    qy = np.abs(py - cy) - ((y1 - y0) / 2 - r)
    return np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - r < 0


# ================================================================================================ the room

def side_band(rm, left):
    """One side wall: the sloping tent wall splayed out to show its inner face, ribs leaning towards the screen
    (bowed a little, like the show's arches), cables fanning across the panels between them, a bench at its foot.
    left: the west wall (in shade); the east wall faces the light and is a tone lighter."""
    def X(x):                        # x measured from the room's left edge, mirrored for the east wall
        return x if left else W - x
    inner, outer = SIDE, TOPW
    s = 0 if left else -1            # tone shift: the east wall one lighter
    n = 24

    def curve(y0, off=0.0):
        """A rib's edge from the bench (t=0) to the wall top (t=1), off pixels down from its top edge."""
        t = np.linspace(0, 1, n)
        g = t + RIB_BOW * t * (1 - t)
        return [(X(inner + (outer - inner) * a), y0 + RIB_RISE * b + off) for a, b in zip(t, g)]
    rm.poly([(X(outer), 0), (X(inner), 0), (X(inner), SOUTH_Y), (X(outer), SOUTH_Y)], R[6 + s])
    ys = [RIB_Y0 + k * RIB_STEP for k in range(-6, (SOUTH_Y - RIB_Y0) // RIB_STEP + 2)]
    for y0 in ys:
        # the panel under this rib, split on its diagonal into two facets, cables fanning from its inner corner
        lo, hi = curve(y0, RIB_W), curve(y0 + RIB_STEP)
        p1, p3 = lo[0], hi[-1]
        rm.poly([p1] + hi, R[5 + s])
        rm.poly(lo + [p3], R[6 + s])
        p4 = lo[-1]
        for frac in (0.3, 0.62):
            rm.line([p1, (p4[0], p4[1] + frac * (p3[1] - p4[1]))], R[7 + s])
        rm.line([(p1[0], (p1[1] + hi[0][1]) / 2), (p3[0], p3[1] - 2)], R[4 + s])
    for y0 in ys:
        top, bot = curve(y0), curve(y0, RIB_W)
        rib = top + bot[::-1]
        rm.poly(rib, R[2 + s])
        # its south side face, in shade, and a lit edge along its top
        rm.poly(curve(y0, RIB_W - 5) + bot[::-1], R[4 + s])
        rm.line(curve(y0, 1), R[1 + s])
        rm.line(rib + [rib[0]], BLK)
    # the bench along the foot (below the far wall's line): a chamfer, a lit top and a face towards the floor
    b0, b1 = SIDE - BENCH, SIDE
    rm.poly([(X(b0), FACE_Y), (X(b1), FACE_Y), (X(b1), SOUTH_Y), (X(b0), SOUTH_Y)], R[2 + s])
    rm.poly([(X(b0 + 6), FACE_Y), (X(b1), FACE_Y), (X(b1), SOUTH_Y), (X(b0 + 6), SOUTH_Y)], R[3 + s])
    rm.line([(X(b0), FACE_Y), (X(b0), SOUTH_Y)], BLK)
    rm.line([(X(b0), FACE_Y), (X(b1), FACE_Y)], BLK)


def far_wall(rm):
    """The far (north) wall between the side bands: the end arch, the crossbeam, the bevelled recess, the panel and
    the screen."""
    x0, x1 = FX0, FX1
    # the tent's end above and beside the arch: the sloping ceiling seen end on, in shade
    rm.poly([(x0, 0), (x1, 0), (x1, FACE_Y), (x0, FACE_Y)], R[6])
    # ceiling ribs converging on the apex, seen end on
    for yk in (40, 96, 150):
        rm.line([(CX, TOPW), (x0, yk)], R[7])
        rm.line([(CX, TOPW), (x1 - 1, yk)], R[5])
    # the end arch: a pair of heavy ribs from the floor's corners leaning in to the crossbeam
    ax_top = 64                      # how far in the arch leans at the top
    aw = 18                          # its width
    by = 62                          # the crossbeam's top
    bh = 20                          # its height
    larch_o = [(x0, FACE_Y), (x0 + ax_top, by), (x0 + ax_top + aw, by), (x0 + aw, FACE_Y)]
    rarch_o = [(W - x, y) for x, y in larch_o]
    # the recess inside the arch (the bevel's cheeks) and the panel
    px0, py0, px1, py1 = PANEL
    ri_l = [(x0 + aw, FACE_Y - 8), (x0 + ax_top + aw, by + bh)]          # the arch's inner edge, left
    ri_r = [(W - x, y) for x, y in ri_l]
    # cheeks: left (faces east, shade), right (faces west, lit), top (faces down, deep shade), bottom (sill, lit)
    rm.poly([ri_l[1], ri_r[1], (px1, py0), (px0, py0)], E[6])
    rm.poly([ri_l[1], (px0, py0), (px0, py1), ri_l[0]], E[4])
    rm.poly([ri_r[1], ri_r[0], (px1, py1), (px1, py0)], E[2])
    rm.poly([(px0, py1), (px1, py1), ri_r[0], ri_l[0]], E[1])
    # the crease lines at the bevel's corners
    for a, b in (((px0, py0), ri_l[1]), ((px1, py0), ri_r[1]), ((px0, py1), ri_l[0]), ((px1, py1), ri_r[0])):
        rm.line([a, b], E[6])
    # the step at the wall's foot
    rm.poly([(x0 + aw, FACE_Y - 8), (x1 - aw, FACE_Y - 8), (x1 - aw, FACE_Y), (x0 + aw, FACE_Y)], E[3])
    rm.line([(x0 + aw, FACE_Y - 8), (x1 - aw, FACE_Y - 8)], E[2])
    # an outer arch, nested outside the end arch, in the shade of the ceiling
    for side in (1, -1):
        def M(p):
            return (p[0], p[1]) if side == 1 else (W - p[0], p[1])
        k = ax_top / (FACE_Y - by)
        o = [(x0, 170), (x0 + (170 - TOPW) * k, TOPW), (x0 + (170 - TOPW) * k + 13, TOPW), (x0, 170 + 13 / k)]
        o = [M(p) for p in o]
        rm.poly(o, R[4] if side == 1 else R[3])
        rm.line([o[0], o[1]], R[3] if side == 1 else R[2])
        rm.line(o + [o[0]], BLK)
    # the arch ribs: front face lit, inner side face
    for arch, front in ((larch_o, R[2]), (rarch_o, R[1])):
        rm.poly(arch, front)
    rm.line([larch_o[0], larch_o[1]], R[1])
    rm.line([(W - larch_o[0][0], larch_o[0][1]), (W - larch_o[1][0], larch_o[1][1])], R[0])
    for arch in (larch_o, rarch_o):
        rm.line(arch + [arch[0]], BLK)
    # the crossbeam: front face, a shaded underside, outlined
    beam = [(x0 + ax_top - 10, by), (x1 - ax_top + 10, by), (x1 - ax_top + 10, by + bh), (x0 + ax_top - 10, by + bh)]
    rm.poly(beam, E[1])
    rm.rect(x0 + ax_top - 10, by + bh - 5, x1 - ax_top + 11, by + bh, E[3])
    rm.line([(x0 + ax_top - 9, by + 1), (x1 - ax_top + 9, by + 1)], E[0])
    rm.line(beam + [beam[0]], BLK)
    # the panel round the screen: pale, rounded, a darker lip round the glass
    pm = rrect_mask(W, H, px0, py0, px1 + 1, py1 + 1, 7)
    a = rm.arr()
    a[pm] = E[1]
    a[pm & ~np.roll(pm, -3, axis=0)] = E[2]          # its lower edge, turning under
    a[edge_of(pm)] = BLK
    rm.im = Image.fromarray(a)
    rm.d = ImageDraw.Draw(rm.im)
    sp = screen_poly()
    lip = [(SCREEN_C[0] + x * 1.06 + (3 if x > 0 else -3), SCREEN_C[1] + y * 1.1) for x, y in SCREEN_PTS]
    rm.poly(lip, E[3])
    rm.poly(sp, CLEARR)
    rm.line(sp + [sp[0]], BLK)
    rm.line(lip + [lip[0]], E[5])


def floor(rm, lit=True):
    """Broad pale facets, seams running to the console, a raised runway, pools of light (lit only)."""
    x0, x1, y0, y1 = FX0, FX1, FACE_Y, SOUTH_Y
    cx, cy = CONSOLE_AT
    rm.poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], R[2])
    # facets fanning from the console: (from the floor's edge) tone, alternating
    run_top = 50                                   # the runway's half-width at the console
    rl_top = (cx - run_top, cy - 8)
    # two seams run from the runway's head to the walls far down the hall, on slopes of 1/2 and 1/4, and the runway
    # widens at 1/12 (whole pixels per row, so their tiles repeat where they can)
    run_bot = run_top + (y1 - rl_top[1]) // 12
    dx = rl_top[0] - x0
    rays_l = [(x0, y0 + 30), (x0, y0 + 150), (x0, rl_top[1] + 2 * dx), (x0, rl_top[1] + 4 * dx)]
    fl = [[(x0, y0), (cx - 40, y0), rl_top, rays_l[0]],
          [rays_l[0], rl_top, rays_l[1]],
          [rays_l[1], rl_top, rays_l[2]],
          [rays_l[2], rl_top, rays_l[3]],
          [rays_l[3], rl_top, (cx - run_bot, y1), (x0, y1)]]
    tl = [R[3], R[2], R[3], R[2], R[3]]
    rl_bot = (cx - run_bot, y1)
    for f, t in zip(fl, tl):
        rm.poly(f, t)
        rm.poly([(W - x, y) for x, y in f], R[2] if t == R[3] else R[1])
    # the far strip in front of the wall
    rm.poly([(cx - 40, y0), (cx + 40, y0), (cx + run_top, cy - 8), (cx - run_top, cy - 8)], R[2])
    # the runway, raised a little: lighter, a crease along its edges
    run = [rl_top, (cx + run_top, cy - 8), (cx + run_bot, y1), rl_bot]
    rm.poly(run, R[1])
    # seams: darker line, lit line beside it
    seams = [(r_, rl_top) for r_ in rays_l] + [((x0, y0), (cx - 40, y0)), ((cx - 40, y0), rl_top)]
    for a, b in seams:
        rm.line([a, b], R[4])
        rm.line([(W - a[0], a[1]), (W - b[0], b[1])], R[3])
    rm.line([rl_top, rl_bot], R[4])
    rm.line([(rl_top[0] + 1, rl_top[1]), (rl_bot[0] + 1, rl_bot[1])], R[0])
    rm.line([(W - rl_top[0], rl_top[1]), (W - rl_bot[0], rl_bot[1])], R[3])
    rm.line([(W - rl_top[0] - 1, rl_top[1]), (W - rl_bot[0] - 1, rl_bot[1])], R[0])
    rm.line([rl_top, (W - rl_top[0], rl_top[1])], R[3])
    a = rm.arr()
    yy, xx = np.mgrid[0:H, 0:W]
    on_floor = (xx >= x0) & (xx < x1) & (yy >= y0) & (yy < y1)
    # pools of light: round the console (a lighter ring, then its warm glow), and the screen's along the wall's foot
    for (rx, ry, c), to_end in (((126, 50, (cx, cy + 24)), False), ((86, 32, (cx, cy + 20)), True),
                                ((190, 30, (cx, y0)), True)) if lit else ():
        e = ((xx + 0.5 - c[0]) / rx) ** 2 + ((yy + 0.5 - c[1]) / ry) ** 2 < 1
        m = e & on_floor & (a >= R[0]) & (a <= R[8])
        a[m] = np.maximum(a[m].astype(int) - R[0] - 1, 0) + (E[0] if to_end else R[0])
    rm.im = Image.fromarray(a)
    rm.d = ImageDraw.Draw(rm.im)


def south_band(rm):
    rm.rect(0, SOUTH_Y, W, H, TOP)
    rm.line([(0, SOUTH_Y + 1), (W, SOUTH_Y + 1)], TOPHI)
    rm.line([(0, SOUTH_Y), (W, SOUTH_Y)], BLK)
    # the door: the floor runs on through a gap, with a threshold and two pale jambs
    rm.rect(DOOR_X0, SOUTH_Y, DOOR_X1, H, R[4])
    rm.rect(DOOR_X0, SOUTH_Y + 12, DOOR_X1, H, R[6])
    rm.rect(DOOR_X0, SOUTH_Y, DOOR_X1, SOUTH_Y + 3, R[2])
    for j0 in (DOOR_X0 - 7, DOOR_X1):
        rm.rect(j0, SOUTH_Y - 4, j0 + 7, H, R[1])
        rm.line([(j0, SOUTH_Y - 4), (j0 + 6, SOUTH_Y - 4), (j0 + 6, H), (j0, H), (j0, SOUTH_Y - 4)], BLK)


def room_roles(mode):
    rm = Roles(W, H, VOID)
    side_band(rm, True)
    side_band(rm, False)
    far_wall(rm)
    floor(rm, mode != 'dark')
    south_band(rm)
    a = rm.arr()
    # the wall top round the outside, rounded at the corners
    inside = rrect_mask(W, H, 0, 0, W, H, 22)
    inner = rrect_mask(W, H, TOPW, TOPW, W - TOPW, H, 14)
    a[~inside] = VOID
    a[inside & ~inner & (np.arange(H)[:, None] < SOUTH_Y)] = TOP
    a[edge_of(inner) & ~edge_of(inside) & (np.arange(H)[:, None] < SOUTH_Y) & inside] = TOPHI
    # black lines: wall meets floor, the room's outer edge
    yy, xx = np.mgrid[0:H, 0:W]
    a[(yy == FACE_Y - 1) & (xx >= FX0) & (xx < FX1)] = BLK
    a[((xx == FX0) | (xx == FX1 - 1)) & (yy >= FACE_Y - 1) & (yy < SOUTH_Y)] = BLK
    a[edge_of(inside)] = BLK
    return a


def colourize(roles, mode):
    return palette(mode)[roles]


# ================================================================================================ the screen's galaxy

def galaxy_field(w, h, radius, tilt, rot, seed, twist=2.6, arms=2, centre=None, flat=False):
    """Intensity of a spiral galaxy: two clumpy log-spiral arms, a disc fading out, a core. Seen at a tilt: flat=False
    tilts it in the sky (the long axis turned by rot); flat=True lays it on the floor (squashed up and down, the
    spiral turned by rot in its own plane)."""
    rng = np.random.default_rng(seed)
    cx, cy = centre if centre is not None else (w / 2, h / 2)
    yy, xx = np.mgrid[0:h, 0:w].astype(float)
    dx, dy = xx + 0.5 - cx, yy + 0.5 - cy
    cr, sr = math.cos(rot), math.sin(rot)
    if flat:
        dy = dy / tilt
        gx, gy = dx * cr + dy * sr, -dx * sr + dy * cr
    else:
        gx, gy = dx * cr + dy * sr, (-dx * sr + dy * cr) / tilt
    r = np.hypot(gx, gy) / radius
    th = np.arctan2(gy, gx)
    noise = wrap_blur(rng.normal(size=(128, 128)), 3.0)
    noise = (noise - noise.min()) / (noise.max() - noise.min())
    clump = noise[(gy * 0.9).astype(int) % 128, (gx * 0.9).astype(int) % 128]
    arm = (0.5 + 0.5 * np.cos(arms * (th - twist * np.log(r + 0.06)))) ** 2.5
    disc = np.exp(-r * 2.4) * (r < 1.05)
    core = np.exp(-(r / 0.16) ** 2)
    return np.clip(arm * disc * (0.35 + 0.95 * clump) * 1.6 + core * 1.3, 0, 2), r


def galaxy_image(w, h, radius, tilt, rot, seed, cols, cuts, stars=(), sky=None, star_seed=0, n_stars=0,
                 arm_dots=0, dot_cols=(), frame=0, **kw):
    """The field quantised to a few tones (below cuts[0] is empty space: transparent unless sky is given), then
    field stars anywhere and dots strewn along the arms (some dimmed each frame: a twinkle)."""
    f, r = galaxy_field(w, h, radius, tilt, rot, seed, **kw)
    img = np.zeros((h, w, 4), np.uint8)
    if sky is not None:
        img[..., :3] = sky
        img[..., 3] = 255
    idx = np.digitize(f, cuts)
    for i in range(1, len(cols) + 1):
        m = idx == i
        img[m, :3] = cols[i - 1]
        img[m, 3] = 255
    rng = np.random.default_rng(star_seed)
    for _ in range(n_stars):
        x, y = rng.integers(w), rng.integers(h)
        img[y, x, :3] = stars[rng.integers(len(stars))]
        img[y, x, 3] = 255
    if arm_dots:
        p = np.clip(f, 0, 1).ravel() ** 1.5
        p = p / p.sum()
        picks = rng.choice(w * h, size=arm_dots, replace=False, p=p)
        for i, k in enumerate(picks):
            y, x = divmod(int(k), w)
            c = dot_cols[0] if rng.random() < 0.45 else dot_cols[1]
            if (i * 7 + frame) % 4 == 0:
                c = dot_cols[2]
            img[y, x, :3] = c
            img[y, x, 3] = 255
    return img


def screen_galaxy(w=300, h=170):
    """Photo 2's picture: a big blue-white spiral, tilted, a creamy core, on deep space with stars."""
    return galaxy_image(w, h, 150, 0.58, -0.32, 7,
                        [(40, 34, 92), (78, 76, 168), (126, 146, 228), (196, 214, 255), (250, 240, 228),
                         (255, 252, 244)], [0.12, 0.3, 0.55, 0.85, 1.15, 1.35],
                        stars=[(255, 255, 255), (200, 214, 255), (255, 226, 236)], sky=(12, 10, 30), star_seed=3,
                        n_stars=160)


# ================================================================================================ the console

CON_W, CON_H = 144, 96
CON_LIT = 4


def in_poly(poly, x, y):
    """Points (x, y) inside the polygon (even-odd rule)."""
    inside = np.zeros(np.shape(x), bool)
    n = len(poly)
    for i in range(n):
        (x0, y0), (x1, y1) = poly[i - 1], poly[i]
        cross = (y0 > y) != (y1 > y)
        xi = x0 + (y - y0) * (x1 - x0) / ((y1 - y0) if y1 != y0 else 1e-9)
        inside ^= cross & (x < xi)
    return inside


def plane_poly_samples(poly, zfun, step=0.3):
    """Points inside a plan polygon, on the plane z = zfun(x, y)."""
    xs = [p[0] for p in poly]
    ys = [p[1] for p in poly]
    gx, gy = np.meshgrid(np.arange(min(xs), max(xs), step), np.arange(min(ys), max(ys), step))
    inside = in_poly(poly, gx, gy)
    x, y = gx[inside], gy[inside]
    return x, y, zfun(x, y)


def quad(sp, view, part, A, B, C, D, flip=False):
    """A bilinear patch A-B-C-D (model space), u along AB, v along AD."""
    A, B, C, D = (np.array(p, float) for p in (A, B, C, D))
    nu = int(max(np.linalg.norm(B - A), np.linalg.norm(C - D)) * 3) + 2
    nv = int(max(np.linalg.norm(D - A), np.linalg.norm(C - B)) * 3) + 2
    u = np.linspace(0, 1, nu)[None, :, None]
    v = np.linspace(0, 1, nv)[:, None, None]
    P = (1 - v) * ((1 - u) * A + u * B) + v * ((1 - u) * D + u * C)
    n = np.cross(B - A, D - A)
    n = n / np.linalg.norm(n) * (-1 if flip else 1)
    view.surface(sp, part, P, np.broadcast_to(n, P.shape), u[..., 0] * np.ones(P.shape[:2]),
                 v[..., 0] * np.ones(P.shape[:2]))


def cyl(sp, view, part, c, r, z0, z1, n=200):
    th = np.linspace(0, 2 * np.pi, n, endpoint=False)[None, :]
    z = np.linspace(z0, z1, max(4, int((z1 - z0) * 3)))[:, None]
    x, y = c[0] + r * np.cos(th) + 0 * z, c[1] + r * np.sin(th) + 0 * z
    nrm = np.stack([np.cos(th) + 0 * z, np.sin(th) + 0 * z, 0 * x], -1)
    view.surface(sp, part, np.stack([x, y, z + 0 * th], -1), nrm, np.degrees(th) + 0 * z, z + 0 * th)


def disc(sp, view, part, c, r, z, n=300):
    rr = np.sqrt(np.linspace(0, 1, n))[:, None] * r
    th = np.linspace(0, 2 * np.pi, n * 2, endpoint=False)[None, :]
    x, y = c[0] + rr * np.cos(th), c[1] + rr * np.sin(th)
    view.surface(sp, part, np.stack([x, y, np.full(x.shape, z)], -1), np.array([0, 0, 1.0]), rr / r, np.degrees(th))


# the desk's plan: the top, a wide hexagon (y towards us, the pilot's side); the pedestal's foot, inset
TOP_PLAN = [(-62, 12), (62, 12), (70, -4), (54, -20), (-54, -20), (-70, -4)]
FOOT_PLAN = [(-44, 7), (44, 7), (50, -4), (40, -15), (-40, -15), (-50, -4)]
Z_FRONT, Z_BACK = 30.0, 38.0         # the top slopes down towards the pilot
SLAB = 4.0
CHAIR_C = (0.0, 30.0)
CHAIR_FOOT_R = 11.5                  # the chair's round base


def inset(poly, d):
    """The polygon moved in by d (convex, counter-clockwise or not: uses the centroid)."""
    P = np.array(poly, float)
    n = len(P)
    out = []
    cen = P.mean(axis=0)
    for i in range(n):
        a, b, c = P[i - 1], P[i], P[(i + 1) % n]
        lines = []
        for p, q in ((a, b), (b, c)):
            e = q - p
            nrm = np.array([-e[1], e[0]]) / np.linalg.norm(e)
            if np.dot(nrm, cen - p) < 0:
                nrm = -nrm
            lines.append((p + nrm * d, e))
        (p1, e1), (p2, e2) = lines
        A = np.array([e1, -e2]).T
        s = np.linalg.solve(A, p2 - p1)
        out.append(tuple(p1 + e1 * s[0]))
    return out


def ztop(y):
    return Z_FRONT + (12 - y) / 32 * (Z_BACK - Z_FRONT)


P_TOP, P_EDGE, P_PED, P_BASE, P_POST, P_SEAT, P_BACK = range(7)


def console_splat():
    view = Oblique(CON_W / 2, 0.0)
    top_y = view.proj(0, -20, Z_BACK)[1]
    view.oy = 8 - top_y
    sp = Splat(CON_W, CON_H)
    # the dark top
    x, y, z = plane_poly_samples(TOP_PLAN, lambda x, y: ztop(y))
    nrm = np.array([0, (Z_BACK - Z_FRONT) / 32, 1.0])
    nrm /= np.linalg.norm(nrm)
    view.surface(sp, P_TOP, np.stack([x, y, z], -1), nrm, x, y)
    # the slab's edge, and the flared pedestal under it
    foot = FOOT_PLAN
    under = inset(TOP_PLAN, 2)
    n = len(TOP_PLAN)
    for i in range(n):
        a, b = TOP_PLAN[i], TOP_PLAN[(i + 1) % n]
        if a[1] < -19 and b[1] < -19:
            continue                     # the back: never seen
        ta, tb = ztop(a[1]), ztop(b[1])
        quad(sp, view, P_EDGE, (a[0], a[1], ta), (b[0], b[1], tb), (b[0], b[1], tb - SLAB), (a[0], a[1], ta - SLAB),
             flip=False)
        ua, ub, fa, fb = under[i], under[(i + 1) % n], foot[i], foot[(i + 1) % n]
        quad(sp, view, P_PED, (ua[0], ua[1], ztop(ua[1]) - SLAB), (ub[0], ub[1], ztop(ub[1]) - SLAB),
             (fb[0], fb[1], 0), (fa[0], fa[1], 0))
    # fix normals to point outwards (towards the viewer side for these faces)
    v = np.array([0, KZ, KY])
    nn = sp.normal
    flipm = (np.isin(sp.part, [P_EDGE, P_PED])) & ((nn * v).sum(-1) < 0)
    nn[flipm] *= -1
    # the chair: a round foot, a post, the seat with little arms, a tall back (seen from behind), shield-shaped
    cx, cy = CHAIR_C
    disc(sp, view, P_BASE, (cx, cy), CHAIR_FOOT_R, 2.5)
    cyl(sp, view, P_BASE, (cx, cy), CHAIR_FOOT_R, 0, 2.5)
    cyl(sp, view, P_POST, (cx, cy), 2.4, 2.5, 15)
    quad(sp, view, P_SEAT, (cx - 13, cy - 10, 19), (cx + 13, cy - 10, 19), (cx + 13, cy + 6, 19), (cx - 13, cy + 6, 19))
    quad(sp, view, P_SEAT, (cx - 13, cy + 6, 19), (cx + 13, cy + 6, 19), (cx + 13, cy + 6, 15), (cx - 13, cy + 6, 15))
    for side in (-1, 1):
        ax = cx + side * 14.5
        quad(sp, view, P_SEAT, (ax - 2, cy - 9, 27), (ax + 2, cy - 9, 27), (ax + 2, cy + 6, 27), (ax - 2, cy + 6, 27))
        quad(sp, view, P_SEAT, (ax - 2, cy + 6, 27), (ax + 2, cy + 6, 27), (ax + 2, cy + 6, 19), (ax - 2, cy + 6, 19))
        quad(sp, view, P_SEAT, (ax + side * 2, cy - 9, 27), (ax + side * 2, cy + 6, 27), (ax + side * 2, cy + 6, 19),
             (ax + side * 2, cy - 9, 19))
    zb0, zb1 = 17.0, 50.0
    s_ = np.linspace(-1, 1, 260)[None, :]
    zz = np.linspace(zb0, zb1, 200)[:, None]
    t = (zz - zb0) / (zb1 - zb0)
    half = 10.5 + 4.5 * np.sqrt(t)                                  # wider towards the top
    top = np.clip((t - 0.86) / 0.14, 0, 1)
    half = half * np.sqrt(np.clip(1 - top ** 2, 0, 1)) + 0.01       # a rounded top
    bx = cx + half * s_
    by = cy + 9 - 4.5 * s_ ** 2                                      # curved round the sitter
    nrm = np.stack([s_ * 0.55 + 0 * zz, 1 + 0 * zz + 0 * s_, 0.05 + 0 * zz + 0 * s_], -1)
    nrm /= np.linalg.norm(nrm, axis=-1, keepdims=True)
    view.surface(sp, P_BACK, np.stack([bx, by + 0 * zz, zz + 0 * s_], -1), nrm, s_ + 0 * zz, zz + 0 * s_)
    return sp, view


def con_palettes(mode):
    ramp = RAMPS[mode]                   # the console stands in its own pool of light
    white = [ramp[5], ramp[3], ramp[1], (255, 255, 255) if mode != 'dark' else ramp[0]]
    glass = {'warm': [(28, 16, 26), (46, 28, 40), (70, 46, 60), (108, 78, 92)],
             'dark': [(10, 10, 22), (18, 19, 36), (28, 30, 52), (44, 48, 76)]}[mode]
    metal = [ramp[7], ramp[5], ramp[3]]
    return white, glass, metal


def console_frames(mode):
    """The console's frames for this lighting: 'dark' -> [the dark frame]; 'warm' -> the lit frames."""
    sp, view = console_splat()
    lit = lambert(sp.normal)
    white, glass, metal = con_palettes(mode)
    ramp = RAMPS[mode]
    ped = [ramp[5], ramp[4], ramp[3], ramp[1]]
    rim = [ramp[4], ramp[2], ramp[1], ramp[0]]
    on = mode != 'dark'
    frames = []
    for f in (range(1, CON_LIT + 1) if on else [0]):
        img = canvas(CON_W, CON_H)
        m = sp.part == P_PED
        img[m] = tones(lit[m], ped, (0.15, 0.3, 0.5))
        m = sp.part == P_EDGE
        img[m] = tones(lit[m], rim, (0.1, 0.4, 0.6))
        top = sp.part == P_TOP
        img[top] = glass[1] + (255,)
        x, y = sp.u, sp.v
        # a faint sheen across the glass towards the back, and the top's lit back edge
        img[top & (y < -16)] = glass[2] + (255,)
        # controls
        disp = top & (np.abs(x) < 15) & (y > -15) & (y < 5)
        bank_l = top & (x > -54) & (x < -20) & (y > -12) & (y < 6)
        bank_r = top & (x < 54) & (x > 20) & (y > -12) & (y < 6)
        rng = np.random.default_rng(5 + f)
        if on:
            g = GLOW['teal']
            img[disp] = g[1] + (255,)
            wave = np.abs((y + 5) - 5 * np.sin((x / 15 * 2 + f / CON_LIT) * np.pi)) < 1.2
            img[disp & wave] = g[3] + (255,)
            img[disp & (np.abs(y + 5) < 0.5) & ~wave] = g[2] + (255,)
            for bank, cols in ((bank_l, ('amber', 'rose', 'green')), (bank_r, ('rose', 'amber', 'teal'))):
                for row, c in zip((-8, -2, 3), cols):
                    for k in range(5):
                        x0 = (-50 if bank is bank_l else 24) + k * 6
                        b = bank & (x >= x0) & (x < x0 + 4) & (np.abs(y - row) < 1.6)
                        blink = rng.random() < 0.75
                        img[b] = (GLOW[c][2] if blink else GLOW[c][1]) + (255,)
            # a row of lamps along the top's front edge
            img[top & (y > 8.5) & (np.abs(((x + 70) % 8) - 4) < 1.2)] = GLOW['amber'][3] + (255,)
        else:
            img[disp] = glass[0] + (255,)
            img[disp & (y < -12)] = glass[2] + (255,)
            for bank in (bank_l, bank_r):
                img[bank & ((np.floor((x + 60) / 6) % 1 == 0)) & (np.abs(((x + 60) % 6) - 2) < 2) &
                    ((np.abs(y + 8) < 1.6) | (np.abs(y + 2) < 1.6) | (np.abs(y - 3) < 1.6))] = glass[2] + (255,)
            img[top & (y > 8.5) & (np.abs(((x + 70) % 8) - 4) < 1.2)] = glass[2] + (255,)
        img[edge_of(disp)] = BLACK
        # the chair
        m = sp.part == P_BASE
        img[m] = tones(lit[m], metal, (0.2, 0.6))
        m = sp.part == P_POST
        img[m] = tones(lit[m], metal, (0.3, 0.6))
        for p in (P_SEAT, P_BACK):
            m = sp.part == p
            img[m] = tones(lit[m], white, (0.12, 0.4, 0.66))
        outline_silhouette(img)
        part_lines(img, sp, [P_TOP, P_EDGE, P_PED, P_BASE, P_POST, P_SEAT, P_BACK], gap=1.5)
        frames.append(img)
    return frames, view


def console_blockers():
    """The console's blockers in room pixels, (x, y, w, h), as plan boxes on the floor (z = 0) projected into the room and
    rounded outwards to whole pixels: the desk's, as wide as its overhanging top (so nobody stands under a wing, where he
    would be drawn behind the desk), and the chair's, reaching up to the desk's foot (so nobody slips between them)."""
    def box(xs, ys):
        x0, x1 = CONSOLE_AT[0] + min(xs), CONSOLE_AT[0] + max(xs)
        y0, y1 = CONSOLE_AT[1] + min(ys) * KY, CONSOLE_AT[1] + max(ys) * KY
        x0, y0, x1, y1 = math.floor(x0), math.floor(y0), math.ceil(x1), math.ceil(y1)
        return (x0, y0, x1 - x0, y1 - y0)
    desk_foot = max(p[1] for p in FOOT_PLAN)
    desk = box([p[0] for p in TOP_PLAN], [p[1] for p in FOOT_PLAN])
    cx, cy = CHAIR_C
    chair = box([cx - CHAIR_FOOT_R, cx + CHAIR_FOOT_R], [desk_foot, cy + CHAIR_FOOT_R])
    return [desk, chair]


# ================================================================================================ the pentagon

PENT_W, PENT_H = 144, 144
PENT_LIT = 4
RIM = 9.0
RIM_H = 6.0


def pent_pts(r):
    """Plan corners, a point towards us (south), the flat side towards the console."""
    return [(r * math.sin(math.radians(a)), r * math.cos(math.radians(a))) for a in (0, 72, 144, 216, 288)]


def pentagon_frames(mode):
    """The floor display's frames for this lighting: 'dark' -> [the dark frame]; 'warm' -> the lit frames."""
    view = Oblique(PENT_W / 2, PENT_H / 2)
    sp = Splat(PENT_W, PENT_H)
    outer, inner = pent_pts(PENT_R), pent_pts(PENT_R - RIM / math.cos(math.radians(36)))
    # rim top
    x, y, z = plane_poly_samples(outer, lambda x, y: np.full(x.shape, RIM_H))
    view.surface(sp, 0, np.stack([x, y, z], -1), np.array([0, 0, 1.0]), x, y)
    # the rim's outer faces
    for i in range(5):
        a, b = outer[i], outer[(i + 1) % 5]
        e = np.array(b) - np.array(a)
        nrm = np.array([e[1], -e[0], 0.0])
        mid = (np.array(a) + np.array(b)) / 2
        if np.dot(nrm[:2], mid) < 0:
            nrm = -nrm
        quad(sp, view, 1, (a[0], a[1], RIM_H), (b[0], b[1], RIM_H), (b[0], b[1], 0), (a[0], a[1], 0))
        sel = sp.part == 1
        sp.normal[sel & ((sp.normal * nrm).sum(-1) < 0)] *= -1
    lit = lambert(sp.normal)
    ramp = RAMPS[mode]
    rim_pal = [ramp[5], ramp[3], ramp[2], ramp[1]]
    # the glass: points of the plan inside the inner pentagon, flat at a little under the rim
    gx, gy = np.meshgrid(np.arange(PENT_W) + 0.5, np.arange(PENT_H) + 0.5)
    mx, my = gx - view.cx, (gy - view.oy + (RIM_H - 1.5) * KZ) / KY        # back to plan (on the glass)
    glass = in_poly(inner, mx, my)
    rimtop = (sp.part == 0) & ~glass
    side = sp.part == 1
    glass_col = {'warm': (16, 10, 18), 'dark': (8, 8, 16)}[mode]
    frames = []
    on = mode != 'dark'
    for f in (range(1, PENT_LIT + 1) if on else [0]):
        img = canvas(PENT_W, PENT_H)
        img[side] = tones(lit[side], rim_pal, (0.15, 0.35, 0.6))
        img[rimtop] = tones(lit[rimtop], rim_pal, (0.15, 0.35, 0.6))
        img[glass] = glass_col + (255,)
        if on:
            # the galaxy lying flat in the glass, its arms a faint glow strewn with silver dots, a white core
            gal = galaxy_image(PENT_W, PENT_H, 60, KY, 0.9, 11,
                               [(28, 32, 58), (58, 64, 104), (150, 158, 204), (236, 240, 255), (255, 255, 255)],
                               [0.12, 0.32, 0.7, 1.0, 1.2],
                               stars=[(150, 158, 204), (210, 216, 240)], star_seed=4, n_stars=40, arm_dots=230,
                               dot_cols=[(255, 255, 255), (200, 210, 246), (96, 104, 150)], frame=f,
                               centre=(view.cx, view.oy - (RIM_H - 1.5) * KZ + 4), flat=True, twist=3.0)
            m = glass & (gal[..., 3] > 0)
            img[m] = gal[m]
        else:
            # the screen's starlight caught in the dead glass: two faint diagonal sheens
            band = mx * 0.9 + my * 0.55
            img[glass & (np.abs(band + 18) < 5)] = (22, 24, 42, 255)
            img[glass & (np.abs(band + 4) < 2)] = (22, 24, 42, 255)
        img[edge_of(glass)] = BLACK
        outline_silhouette(img)
        up = np.zeros_like(side)
        up[1:] = rimtop[:-1]
        img[side & up] = BLACK                       # the rim's edge over its riser
        frames.append(img)
    return frames, view


# ================================================================================================ the tiles

def cell(room, c, r):
    return room[r * T:(r + 1) * T, c * T:(c + 1) * T]


def cut_pairs(dark, warm):
    """Cut both rooms on the 48 grid. Each distinct (dim, lit) pair gets one slot, in reading order. Returns the
    slots [(dim tile, lit tile)], {(col, row): slot} and the rows per set."""
    slots, slot_of, cells = [], {}, {}
    for r in range(TH):
        for c in range(TW):
            d, lt = cell(dark, c, r), cell(warm, c, r)
            key = (d.tobytes(), lt.tobytes())
            if key not in slot_of:
                slot_of[key] = len(slots)
                slots.append((d.copy(), lt.copy()))
            cells[(c, r)] = slot_of[key]
    return slots, cells, -(-len(slots) // COLS)


def atlas(slot, rows, lit=False):
    """The atlas coords of a slot's dim tile (or its lit twin, rows later)."""
    return slot % COLS, DIM_ROW + slot // COLS + (rows if lit else 0)


def tileset_head():
    sheet = np.array(Image.open(TILESET).convert('RGBA'))
    assert sheet.shape[1] == COLS * T and sheet.shape[0] >= TILESET_H and sheet.shape[0] % T == 0, sheet.shape
    head = np.ascontiguousarray(sheet[:TILESET_H])
    assert hashlib.sha256(head.tobytes()).hexdigest() == TILESET_SHA, "the tileset's own rows 0-2351 have changed"
    return head


def tileset(slots, rows):
    """The tileset: its own rows, then the dim set (rows rows), then the lit set; slots past the last are clear."""
    bridge = np.zeros((2 * rows * T, COLS * T, 4), np.uint8)
    for i, (d, lt) in enumerate(slots):
        for tile, lit in ((d, False), (lt, True)):
            ax, ay = atlas(i, rows, lit)
            ay -= DIM_ROW
            bridge[ay * T:(ay + 1) * T, ax * T:(ax + 1) * T] = tile
    return np.concatenate([tileset_head(), bridge])


def reassemble(layout, sheet, lit):
    """The room put back together from the tileset's tiles, as the map lays them (dim coords, or lit = rows later)."""
    rows = layout['rows_per_set']
    room = np.zeros((H, W, 4), np.uint8)
    for c, r, ax, ay in layout['floor'] + layout['collidable']:
        ay += rows if lit else 0
        room[r * T:(r + 1) * T, c * T:(c + 1) * T] = sheet[ay * T:(ay + 1) * T, ax * T:(ax + 1) * T]
    return room


# ================================================================================================ the layout

def walkable(c, r):
    return (c in FLOOR_COLS and r in FLOOR_ROWS) or (c, r) == DOOR


def layout(cells, rows, con_at, pent_at):
    """What the ship map needs: its cells (dim atlas coords) on the Floor and Collidable layers, the door, the
    objects' places and the screen picture's, and where the party starts."""
    floor_cells, coll = [], []
    for r in range(TH):
        for c in range(TW):
            ax, ay = atlas(cells[(c, r)], rows)
            (floor_cells if walkable(c, r) else coll).append([c, r, ax, ay])
    rel = [[x - con_at[0], y - con_at[1], w, h] for x, y, w, h in console_blockers()]
    return {
        'size_tiles': [TW, TH],
        'pixel_size': [W, H],
        'dim_row': DIM_ROW,
        'rows_per_set': rows,
        'door': list(DOOR),
        'player_start': list(PLAYER_START),
        'console': {'pos': list(con_at), 'frame': [CON_W, CON_H], 'blockers': rel},
        'floor_display': {'pos': list(pent_at), 'frame': [PENT_W, PENT_H]},
        'screen_picture': {'pos': list(PIC_BOX[:2]), 'size': list(PIC_BOX[2:])},
        'floor': floor_cells,
        'collidable': coll,
    }


def layout_json(lay):
    """The layout as JSON, one cell to a line."""
    out = []
    for k, v in lay.items():
        if k in ('floor', 'collidable'):
            out.append('  %s: [\n%s\n  ]' % (json.dumps(k), ',\n'.join('    ' + json.dumps(x) for x in v)))
        else:
            out.append('  %s: %s' % (json.dumps(k), json.dumps(v)))
    return '{\n' + ',\n'.join(out) + '\n}\n'


TILE_LINE = re.compile(r'^(\d+):(\d+)/')


def source1_block(text):
    """(lines, start, end): the text's lines, and the line indexes of the TileSet's atlas source over
    assets/tileset.png on the 48 grid, from its texture line to the next section header."""
    ext = re.search(r'\[ext_resource type="Texture2D" path="res://assets/tileset\.png" id="([^"]+)"\]', text)
    assert ext, TRES + ': no ext_resource for assets/tileset.png'
    lines = text.split('\n')
    start = lines.index('texture = ExtResource("%s")' % ext.group(1))
    assert lines[start + 1] == 'texture_region_size = Vector2i(48, 48)', lines[start + 1]
    end = next(i for i in range(start, len(lines)) if lines[i].startswith('['))
    return lines, start, end


def tres_text(text, rows):
    """The TileSet with source 1 listing a tile for every cell of the bridge rows (atlas rows 49 to 49 + 2*rows - 1,
    all columns) and none below them; every other line kept as it is."""
    lines, start, end = source1_block(text.replace('\r\n', '\n'))
    body = [ln for ln in lines[start:end]
            if not (TILE_LINE.match(ln) and int(TILE_LINE.match(ln).group(2)) >= DIM_ROW)]
    blank = 0
    while body and body[-1] == '':
        body.pop()
        blank += 1
    body += ['%d:%d/0 = 0' % (c, r) for r in range(DIM_ROW, DIM_ROW + 2 * rows) for c in range(COLS)]
    return '\n'.join(lines[:start] + body + [''] * blank + lines[end:])


def tres_rows(text):
    """{row: [cols]} of source 1's tiles from the bridge rows down."""
    lines, start, end = source1_block(text.replace('\r\n', '\n'))
    out = {}
    for ln in lines[start:end]:
        m = TILE_LINE.match(ln)
        if m and int(m.group(2)) >= DIM_ROW and ln.endswith('/0 = 0'):
            out.setdefault(int(m.group(2)), []).append(int(m.group(1)))
    return out


# ================================================================================================ the composite

def carl_back():
    sheet = np.array(Image.open('assets/characters/carl.png').convert('RGBA'))
    return sheet[0:T, 10 * T:11 * T]


def screen_picture(mode, stars, galaxy, drift=0):
    """What shows through the screen: the drifting starfield, dimmed, when dark; the galaxy over it when lit."""
    sx0, sy0, w, h = PIC_BOX
    pic = np.tile(stars, (2, 2, 1))[drift:drift + h, drift // 2:drift // 2 + w].copy()
    if mode == 'dark':
        pic[..., :3] = (pic[..., :3].astype(int) * 0.55).astype(np.uint8)
    else:
        over(pic, galaxy)
    return pic, (sx0, sy0)


def compose(mode, room, stars, galaxy, con, pent, lay, with_carl=True, drift=0):
    """The bridge as the game draws it: the screen's picture, the room's tiles over it, the floor display, the
    console, and Carl at the door."""
    img = np.zeros((H, W, 4), np.uint8)
    pic, (sx, sy) = screen_picture(mode, stars, galaxy, drift)
    over(img, pic, sx, sy)
    over(img, room)
    over(img, pent, *lay['floor_display']['pos'])
    over(img, con, *lay['console']['pos'])
    if with_carl:
        over(img, carl_back(), *CARL_AT)
    return img


def to_rgb(a, bg):
    im = Image.new('RGBA', (a.shape[1], a.shape[0]), tuple(bg) + (255,))
    im.alpha_composite(Image.fromarray(np.ascontiguousarray(a), 'RGBA'))
    return im.convert('RGB')


def frames_of(sheet, w):
    return [sheet[:, i * w:(i + 1) * w] for i in range(sheet.shape[1] // w)]


# ================================================================================================ files

def png(a):
    buf = io.BytesIO()
    Image.fromarray(np.ascontiguousarray(a), 'RGBA').save(buf, 'PNG')
    return buf.getvalue()


def png_rgb(im):
    buf = io.BytesIO()
    im.save(buf, 'PNG', optimize=False)
    return buf.getvalue()


def gif(ims, durations):
    pal = [im.quantize(colors=255, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE) for im in ims]
    buf = io.BytesIO()
    pal[0].save(buf, 'GIF', save_all=True, append_images=pal[1:], loop=0, duration=[int(d) for d in durations],
                disposal=1, optimize=False)
    return buf.getvalue()


def label(im, text, xy, fill=(255, 255, 255), shadow=(0, 0, 0)):
    from PIL import ImageFont
    d = ImageDraw.Draw(im)
    font = ImageFont.load_default()
    d.text((xy[0] + 1, xy[1] + 1), text, fill=shadow, font=font)
    d.text(xy, text, fill=fill, font=font)


def strip(frames):
    return np.concatenate(frames, axis=1)


def previews(sheet, lay, con, pent, galaxy):
    """{path: bytes}: the bridge whole (as the game assembles it from these files), the tiles, and the objects."""
    out = {}

    def put(name, data):
        out[PREVIEW_DIR + '/' + name] = data
    stars = ship_stars()
    rows = lay['rows_per_set']
    for mode, name in (('dark', 'bridge_dark'), ('warm', 'bridge_lit')):
        lit = mode == 'warm'
        room = reassemble(lay, sheet, lit)
        bg = TOPS[mode][2]
        whole = to_rgb(compose(mode, room, stars, galaxy, con[1 if lit else 0], pent[1 if lit else 0], lay), bg)
        put(name + '.png', png_rgb(whole))
        put(name + '_3x.png', png_rgb(whole.resize((W * 3, H * 3), Image.NEAREST)))
        ims = []
        for k in range(16):
            f = 1 + k % CON_LIT if lit else 0
            ims.append(to_rgb(compose(mode, room, stars, galaxy, con[f], pent[f], lay, drift=k), bg))
        put(name + '.gif', gif(ims, [180] * len(ims)))
    # the bridge's tileset rows: the dim set, then the lit set; labelled with their indices at 3x
    bridge = sheet[TILESET_H:]
    used = {tuple(a[2:]) for a in lay['floor'] + lay['collidable']}
    put('bridge_tiles.png', png_rgb(on_bg(bridge, (240, 0, 240))))
    im = on_bg(bridge, (240, 0, 240), 3)
    for ax, ay in sorted(used):
        for y in (ay, ay + rows):
            label(im, '%d' % (y * COLS + ax), (ax * T * 3 + 3, (y - DIM_ROW) * T * 3 + 2))
    put('bridge_tiles_3x.png', png_rgb(im))
    # the objects: dark (on the dark floor), then lit (on the warm floor); gifs of them coming on
    for name, frames in (('ship_console', con), ('ship_floor_display', pent)):
        floors = [RAMPS['dark'][2]] + [RAMPS['warm'][2]] * (len(frames) - 1)
        put(name + '.png', png_rgb(frame_strip(frames, floors, 1)))
        put(name + '_3x.png', png_rgb(frame_strip(frames, floors, 3)))
        seq = [0] + list(range(1, len(frames))) * 4
        put(name + '.gif', gif([on_bg(frames[i], floors[i], 2) for i in seq], [1200] + [250] * (len(seq) - 1)))
    return out


def generate():
    """Everything this script writes, drawn afresh: ({path: bytes}, info). Text is LF."""
    rooms = {mode: colourize(room_roles(mode), mode) for mode in ('dark', 'warm')}
    slots, cells, rows = cut_pairs(rooms['dark'], rooms['warm'])
    sheet = tileset(slots, rows)
    (dark_con,), cv = console_frames('dark')
    lit_con, _ = console_frames('warm')
    (dark_pent,), pv = pentagon_frames('dark')
    lit_pent, _ = pentagon_frames('warm')
    con, pent = [dark_con] + lit_con, [dark_pent] + lit_pent
    con_at = (int(CONSOLE_AT[0] - cv.cx), int(CONSOLE_AT[1] - cv.oy))
    pent_at = (int(PENT_C[0] - pv.cx), int(PENT_C[1] - pv.oy))
    galaxy = screen_galaxy(*PIC_BOX[2:])
    lay = layout(cells, rows, con_at, pent_at)
    with open(TRES, encoding='utf8', newline='') as f:
        tres = f.read()
    out = {TILESET: png(sheet), CONSOLE_PNG: png(strip(con)), FLOOR_DISPLAY_PNG: png(strip(pent)),
           GALAXY_PNG: png(galaxy), LAYOUT: layout_json(lay).encode(), TRES: tres_text(tres, rows).encode()}
    out.update(previews(sheet, lay, con, pent, galaxy))
    return out, {'rooms': rooms, 'pairs': len(slots), 'rows': rows, 'sheet': sheet, 'layout': lay}


TEXT = ('.json', '.tres')


def on_disk(path):
    """The file's bytes (text with LF line ends, as git's autocrlf may have checked it out CRLF), or None."""
    if not os.path.exists(path):
        return None
    with open(path, 'rb') as f:
        data = f.read()
    return data.replace(b'\r\n', b'\n') if path.endswith(TEXT) else data


# ================================================================================================ the checks

def check():
    """Check the files on disk; print each check's result. True if all pass."""
    ok = True
    drawn = {mode: colourize(room_roles(mode), mode) for mode in ('dark', 'warm')}
    slots, cells, rows = cut_pairs(drawn['dark'], drawn['warm'])

    def run(name, fn):
        nonlocal ok
        try:
            note = fn()
            print('PASS %s%s' % (name, ': ' + note if note else ''))
        except Exception as e:                       # report every check, whatever stops one
            ok = False
            print('FAIL %s: %s: %s' % (name, type(e).__name__, e))

    def files():
        with open(LAYOUT, encoding='utf8') as f:
            lay = json.load(f)
        return lay, np.array(Image.open(TILESET).convert('RGBA'))

    def a_rooms():
        lay, sheet = files()
        seen = [(c, r) for c, r, _, _ in lay['floor'] + lay['collidable']]
        assert sorted(seen) == sorted((c, r) for r in range(TH) for c in range(TW)), \
            'the layout does not list every cell of the %dx%d room exactly once' % (TW, TH)
        for mode, lit in (('dark', False), ('warm', True)):
            room = reassemble(lay, sheet, lit)
            diff = int((room != drawn[mode]).any(axis=-1).sum())
            assert diff == 0, 'the %s room from the tiles differs from the drawn room in %d pixels' % (mode, diff)
        return 'the dark and warm rooms reassembled from the tileset equal the drawn rooms (%d cells)' % len(seen)

    def b_head():
        sheet = np.array(Image.open(TILESET).convert('RGBA'))
        got = hashlib.sha256(np.ascontiguousarray(sheet[:TILESET_H]).tobytes()).hexdigest()
        assert got == TILESET_SHA, 'rows 0-%d hash to %s, not %s' % (TILESET_H - 1, got[:12], TILESET_SHA[:12])
        return 'rows 0-%d hash to %s...' % (TILESET_H - 1, TILESET_SHA[:12])

    def c_slots():
        lay, sheet = files()
        assert lay['dim_row'] == DIM_ROW and lay['rows_per_set'] == rows, \
            'layout dim_row %s, rows_per_set %s; want %d, %d' % (lay['dim_row'], lay['rows_per_set'], DIM_ROW, rows)
        assert sheet.shape == (TILESET_H + 2 * rows * T, COLS * T, 4), 'tileset is %s' % (sheet.shape[:2],)

        def tile(ax, ay):
            return sheet[ay * T:(ay + 1) * T, ax * T:(ax + 1) * T]
        pair_at = {}
        for c, r, ax, ay in lay['floor'] + lay['collidable']:
            assert 0 <= ax < COLS and DIM_ROW <= ay < DIM_ROW + rows, 'cell %s: dim tile %s outside the dim set' % (
                (c, r), (ax, ay))
            d, lt = tile(ax, ay), tile(ax, ay + rows)
            assert np.array_equal(d, cell(drawn['dark'], c, r)), 'cell %s: dim tile %s is not its dark tile' % (
                (c, r), (ax, ay))
            assert np.array_equal(lt, cell(drawn['warm'], c, r)), 'cell %s: tile %s (dim + %d rows) is not its lit ' \
                'tile' % ((c, r), (ax, ay + rows), rows)
            pair_at[(ax, ay)] = (d.tobytes(), lt.tobytes())
        assert len(set(pair_at.values())) == len(pair_at) == len(slots), \
            '%d slots used for %d distinct pairs' % (len(pair_at), len(slots))
        used = {(ay - DIM_ROW) * COLS + ax for ax, ay in pair_at}
        assert used == set(range(len(slots))), 'the slots used are not 0-%d' % (len(slots) - 1)
        for i in range(len(slots), rows * COLS):
            for lit in (False, True):
                assert not tile(*atlas(i, rows, lit))[..., 3].any(), 'unused slot %d is not clear' % i
        with open(TRES, encoding='utf8', newline='') as f:
            listed = tres_rows(f.read())
        want = {r: list(range(COLS)) for r in range(DIM_ROW, DIM_ROW + 2 * rows)}
        assert listed == want, '%s: source 1 lists bridge rows %s, not %d-%d' % (
            TRES, sorted(listed), DIM_ROW, DIM_ROW + 2 * rows - 1)
        return '%d (dim, lit) pairs, one slot each: dim at index i, lit at i + %d*17 = i + %d; R = %d' % (
            len(slots), rows, rows * COLS, rows)

    def d_rerun():
        gen1, _ = generate()
        gen2, _ = generate()
        same = [p for p in gen1 if gen1[p] != gen2[p]]
        assert not same, 'two runs differ in %s' % same
        stale = [p for p, data in gen1.items() if on_disk(p) != data]
        assert not stale, 'a run would change %s' % stale
        return 'two runs write the same bytes, and they are the files on disk (%d files)' % len(gen1)

    def e_approved():
        lay, sheet = files()
        stars = np.array(Image.open(STARS_PNG).convert('RGBA'))
        galaxy = np.array(Image.open(GALAXY_PNG).convert('RGBA'))
        con = frames_of(np.array(Image.open(CONSOLE_PNG).convert('RGBA')), CON_W)
        pent = frames_of(np.array(Image.open(FLOOR_DISPLAY_PNG).convert('RGBA')), PENT_W)
        for mode, f in (('dark', 0), ('warm', 1)):
            img = compose(mode, reassemble(lay, sheet, mode == 'warm'), stars, galaxy, con[f], pent[f], lay)
            got = hashlib.sha256(np.ascontiguousarray(np.array(to_rgb(img, TOPS[mode][2]))).tobytes()).hexdigest()
            assert got == APPROVED[mode], 'the %s composite is not the approved render' % mode
        return 'tiles + screen picture + floor display + console + Carl reproduce both approved renders'

    def f_layout():
        lay, sheet = files()
        assert lay['size_tiles'] == [TW, TH] and lay['door'] == [7, 21], (lay['size_tiles'], lay['door'])
        fl = {(c, r) for c, r, _, _ in lay['floor']}
        assert fl == {(c, r) for c in range(3, 12) for r in range(6, 21)} | {(7, 21)}, 'walkable cells'
        assert lay['console'] == {'pos': [288, 288], 'frame': [144, 96],
                                  'blockers': [[2, 45, 140, 17], [60, 61, 24, 25]]}, lay['console']
        assert lay['floor_display'] == {'pos': [288, 874], 'frame': [144, 144]}, lay['floor_display']
        px, py = lay['player_start']
        assert (px % T, py % T) == (0, 0) and (px // T, py // T) == (7, 20), lay['player_start']
        # the tiles are clear only in the screen's glass (x 242-476, y 118-238: cols 5-9, rows 2-4), the picture
        # covers it, and no pixel is half-there
        sx, sy, sw, sh = lay['screen_picture']['pos'] + lay['screen_picture']['size']
        for lit in (False, True):
            room = reassemble(lay, sheet, lit)
            assert set(np.unique(room[..., 3])) <= {0, 255}, 'half-transparent pixels in the tiles'
            ys, xs = np.nonzero(room[..., 3] == 0)
            box = (xs.min(), xs.max() + 1, ys.min(), ys.max() + 1)
            assert 242 <= box[0] and box[1] <= 476 and 118 <= box[2] and box[3] <= 238, 'clear pixels in %s' % (box,)
            assert box[0] // T == 5 and (box[1] - 1) // T == 9 and box[2] // T == 2 and (box[3] - 1) // T == 4, box
            assert sx <= box[0] and box[1] <= sx + sw and sy <= box[2] and box[3] <= sy + sh, 'picture'
            assert len(xs) > 15000, 'only %d clear pixels' % len(xs)       # the glass is about 23000
        # the objects: 5 frames each, frame 0 dark, no two frames in a row the same
        for path, (w, h) in ((CONSOLE_PNG, (CON_W, CON_H)), (FLOOR_DISPLAY_PNG, (PENT_W, PENT_H))):
            a = np.array(Image.open(path).convert('RGBA'))
            assert a.shape[:2] == (h, 5 * w), '%s is %s' % (path, a.shape[:2])
            fr = frames_of(a, w)
            assert all(not np.array_equal(p, q) for p, q in zip(fr, fr[1:])), path + ': two frames in a row the same'
        g = np.array(Image.open(GALAXY_PNG).convert('RGBA'))
        assert g.shape[:2] == (sh, sw) and (g[..., 3] == 255).all(), 'galaxy %s' % (g.shape[:2],)
        return 'walkable floor, door, console and its blockers, floor display, screen, player start as specified'

    for name, fn in (('(a) rooms from the tiles', a_rooms), ('(b) tileset rows 0-2351', b_head),
                     ('(c) one slot per (dim, lit) pair', c_slots), ('(d) a second run', d_rerun),
                     ('(e) the approved renders', e_approved), ('(f) the layout', f_layout)):
        run(name, fn)
    print('all checks pass' if ok else 'CHECKS FAILED')
    return ok


# ================================================================================================ main

def main():
    if '--check' in sys.argv[1:]:
        sys.exit(0 if check() else 1)
    out, info = generate()
    written = []
    for path, data in out.items():
        if on_disk(path) != data:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, 'wb') as f:
                f.write(data)
            written.append(path)
    lay, rows = info['layout'], info['rows']
    print('room %dx%d tiles (%dx%d px); %d (dim, lit) tile pairs -> R = %d rows per set'
          % (TW, TH, W, H, info['pairs'], rows))
    print('%-38s %dx%d: dim set atlas rows %d-%d, lit set rows %d-%d (lit index = dim index + %d)'
          % (TILESET, info['sheet'].shape[1], info['sheet'].shape[0], DIM_ROW, DIM_ROW + rows - 1, DIM_ROW + rows,
             DIM_ROW + 2 * rows - 1, rows * COLS))
    print('%-38s frame %dx%d, 5 frames (0 dark, 1-4 lit), at %s; blockers %s'
          % (CONSOLE_PNG, CON_W, CON_H, lay['console']['pos'], lay['console']['blockers']))
    print('%-38s frame %dx%d, 5 frames (0 dark, 1-4 lit), at %s'
          % (FLOOR_DISPLAY_PNG, PENT_W, PENT_H, lay['floor_display']['pos']))
    print('%-38s %dx%d at %s' % (GALAXY_PNG, PIC_BOX[2], PIC_BOX[3], lay['screen_picture']['pos']))
    print('%-38s door %s, player start %s, %d floor + %d collidable cells'
          % (LAYOUT, lay['door'], lay['player_start'], len(lay['floor']), len(lay['collidable'])))
    print('wrote %d of %d files%s' % (len(written), len(out), ''.join('\n  ' + p for p in written)))
    sys.exit(0 if check() else 1)


if __name__ == '__main__':
    main()
