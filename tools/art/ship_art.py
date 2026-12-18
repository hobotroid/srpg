"""Draw the Ship of the Imagination's art: the ship outside, its bridge tiles, console, window starfield, the
ATOMIC ENERGY DISC and the travel star streak, and write their previews to docs/art/ship/.

The ship is an original drawing inspired by the dandelion-seed ship of *Cosmos* (1980): a ball of fine filaments on
a slender stalk, standing on a seed-shaped hull. Nothing is traced or copied from the show.

Style, after the game's own art:
    big pieces (ship, console, disc)  the bosses (Flitch, Maymum, the Moon Pig): black outlines, three-tone cel shading
                                      lit from the upper left, saturated accents
    bridge tiles                      the moon and airplane tiles: muted colours, clean rounded shapes, quiet texture,
                                      black lines where wall meets floor

Solid shapes are modelled in 3D and rendered by a small splat renderer (surface samples projected into a depth
buffer), then shaded in three flat tones per material and outlined, so curves stay clean at 1x.

Files written (frames left to right; the script prints each file's frame size and count):
    assets/objects/ship_outside.png     the ship standing on the ground, door at its base, feet on the bottom row
    assets/objects/ship_console.png     frame 0 dark (in the dim bridge's colours), frames 1.. lit (a slow glow)
    assets/objects/atomic_disc.png      48x48: frame 0 still, frames 1.. a faint glint
    assets/objects/star_streak.png      640x480 frames of stars streaking outward (loops), for the travel transition
    assets/backgrounds/ship_stars.png   a seamlessly tileable starfield, seen through the bridge window
    assets/tileset.png                  bridge tiles appended from y=2352 in 48-px rows; the lighting is baked: the dim
                                        set first, the lit set LIT_OFFSET tiles later (rows 0-2351 must stay
                                        byte-identical: checked against their hash)

Rerunnable: everything is drawn from fixed seeds, so a second run writes the same bytes.

usage (from the repo root): python tools/art/ship_art.py
"""
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from enemy_frames import canvas, lerp, over  # noqa: E402

T = 48
COLS = 17
TILESET = 'assets/tileset.png'
TILESET_H = 2352                    # the tileset's own rows; the bridge tiles go below
OBJ_DIR = 'assets/objects'
BG_DIR = 'assets/backgrounds'
PREVIEW_DIR = 'docs/art/ship'
PREVIEW_BG = (104, 106, 116)        # as the enemy previews

BLACK = (0, 0, 0, 255)
CLEAR = (0, 0, 0, 0)
SHADOW = (0, 0, 0, 153)             # the sprites' flat drop shadow
LIGHT = np.array([-0.55, 0.45, 0.70])   # towards the light: up, to the left and a little towards us, as the bosses
LIGHT = LIGHT / np.linalg.norm(LIGHT)


# ================================================================================================ the renderer

class Splat:
    """A depth buffer for surfaces given as dense samples. Each sample carries a part id, a normal and two surface
    parameters (u, v); the nearest sample in a pixel wins. Screen y runs down; larger depth is nearer to us."""

    def __init__(self, w, h):
        self.w, self.h = w, h
        self.depth = np.full((h, w), -1e9)
        self.part = np.full((h, w), -1, np.int32)
        self.normal = np.zeros((h, w, 3))
        self.u = np.zeros((h, w))
        self.v = np.zeros((h, w))

    def add(self, part, sx, sy, depth, normal, u, v):
        shape = np.broadcast(sx, sy, depth).shape
        sx, sy, depth = (np.ravel(np.broadcast_to(a, shape)) for a in (sx, sy, depth))
        normal = np.reshape(np.broadcast_to(normal, shape + (3,)), (-1, 3))
        u, v = (np.ravel(np.broadcast_to(a, shape)) for a in (u, v))
        ix, iy = np.floor(sx).astype(int), np.floor(sy).astype(int)
        ok = (ix >= 0) & (iy >= 0) & (ix < self.w) & (iy < self.h)
        ix, iy, depth, normal, u, v = ix[ok], iy[ok], depth[ok], normal[ok], u[ok], v[ok]
        flat = iy * self.w + ix
        order = np.lexsort((depth, flat))              # by pixel, then nearest last
        flat, depth, normal, u, v = flat[order], depth[order], normal[order], u[order], v[order]
        last = np.ones(len(flat), bool)
        last[:-1] = flat[1:] != flat[:-1]
        flat, depth, normal, u, v = flat[last], depth[last], normal[last], u[last], v[last]
        d = self.depth.reshape(-1)
        win = depth > d[flat]
        flat = flat[win]
        d[flat] = depth[win]
        self.part.reshape(-1)[flat] = part
        self.normal.reshape(-1, 3)[flat] = normal[win]
        self.u.reshape(-1)[flat] = u[win]
        self.v.reshape(-1)[flat] = v[win]


def _grow(m, k=1):
    """m grown by k pixels (8-neighbour)."""
    for _ in range(k):
        p = np.pad(m, 1)
        g = m.copy()
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                g |= p[1 + dy:1 + dy + m.shape[0], 1 + dx:1 + dx + m.shape[1]]
        m = g
    return m


def lambert(n, light=LIGHT):
    return np.clip((n * light).sum(axis=-1), 0, 1)


def tones(value, palette, cuts):
    """Pick palette[i] for value by thresholds cuts (ascending): below cuts[0] -> palette[0], ..."""
    idx = np.zeros(value.shape, int)
    for c in cuts:
        idx += value >= c
    pal = np.array([p if len(p) == 4 else tuple(p) + (255,) for p in palette], np.uint8)
    return pal[idx]


def n4(mask):
    p = np.pad(mask, 1)
    return p[:-2, 1:-1], p[2:, 1:-1], p[1:-1, :-2], p[1:-1, 2:]


def edge_of(mask):
    """Pixels of mask with a 4-neighbour outside it."""
    up, dn, lf, rt = n4(mask)
    return mask & ~(up & dn & lf & rt)


def outline_silhouette(img, colour=BLACK):
    """Make the opaque edge of img's silhouette one pixel of colour (on the shape's own edge pixels)."""
    a = img[..., 3] == 255
    img[edge_of(a)] = colour
    return img


def part_lines(img, sp, parts, colour=BLACK, gap=6.0):
    """Black line where one of parts meets a farther surface (a depth step of more than gap): on the near side."""
    h, w = sp.part.shape
    near = np.isin(sp.part, parts)
    line = np.zeros((h, w), bool)
    for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        nb_part = np.full((h, w), -1)
        nb_depth = np.full((h, w), -1e9)
        ys = slice(max(0, dy), h + min(0, dy))
        yd = slice(max(0, -dy), h + min(0, -dy))
        xs = slice(max(0, dx), w + min(0, dx))
        xd = slice(max(0, -dx), w + min(0, -dx))
        nb_part[yd, xd] = sp.part[ys, xs]
        nb_depth[yd, xd] = sp.depth[ys, xs]
        line |= near & (nb_part != sp.part) & (nb_part >= 0) & (sp.depth - nb_depth > gap)
    img[line] = colour
    return img


# ================================================================================================ the ship outside

SHIP_W = 336                    # 7 cells
SHIP_H = 432                    # 9 cells
TILT = 0.36                     # radians the view looks down from level
CT, ST = math.cos(TILT), math.sin(TILT)

# palette: an ivory hull and filaments with lavender shade (Flitch's skin), bronze for the seed-hull and legs
IVORY = [(98, 88, 120), (150, 142, 170), (204, 198, 216), (240, 236, 244)]
FIL = [(92, 84, 116), (152, 144, 174), (224, 220, 236), (252, 250, 255)]
BRONZE = [(92, 52, 28), (146, 92, 44), (196, 140, 70), (232, 190, 110)]
DARK_BRONZE = [(52, 30, 20), (84, 52, 30), (118, 76, 40)]
GOLD = [(139, 90, 18), (211, 161, 62), (237, 208, 71), (255, 244, 170)]
DOOR = [(40, 34, 52), (66, 58, 84), (96, 88, 118)]


class Ship:
    """The ship in model space: x right, y towards us, z up, the axis at x = y = 0 on the ground."""
    POD_Z0, POD_Z1 = 22.0, 132.0        # the seed-hull, bottom and top
    POD_R = 60.0
    HUB_Z = 288.0                        # the top of the stalk, where the filaments meet
    FIL_LEN = 128.0
    LEG_AT = (25.0, 155.0, 270.0)        # the legs' angles round the axis, degrees (90 = towards us)
    DOOR_HALF = 15.0                     # degrees either side of the front
    DOOR_Z = (30.0, 82.0)

    def __init__(self):
        self.cx = SHIP_W / 2
        self.base = 0.0                  # screen y of the ground under the axis; set to put the feet on the bottom row

    def proj(self, x, y, z):
        return self.cx + x, self.base - z * CT + y * ST, y * CT + z * ST

    # ---- the seed-hull: a surface of revolution, fat below and tapering up into the stalk
    def pod_r(self, z):
        t = np.clip((z - self.POD_Z0) / (self.POD_Z1 - self.POD_Z0), 0, 1)
        # rounded bottom, widest at about a third, a long taper to the stalk's collar
        r = np.where(t < 0.32, np.sqrt(np.clip(1 - ((0.32 - t) / 0.32) ** 2, 0, 1)),
                     1 - np.clip((t - 0.32) / 0.68, 0, 1) ** 1.6 * 0.86)
        return self.POD_R * r

    def revolve(self, sp, part, z0, z1, rfun, nz=900, nth=900, extra=None):
        z = np.linspace(z0, z1, nz)[:, None]
        th = np.linspace(0, 2 * np.pi, nth, endpoint=False)[None, :]
        r = rfun(z)
        dz = 0.01
        drdz = (rfun(z + dz) - rfun(z - dz)) / (2 * dz)
        x, y = r * np.cos(th), r * np.sin(th)
        nx, ny, nzz = np.cos(th) * np.ones_like(z), np.sin(th) * np.ones_like(z), -drdz * np.ones_like(th)
        n = np.stack([nx, ny, nzz], -1)
        n /= np.linalg.norm(n, axis=-1, keepdims=True)
        sx, sy, d = self.proj(x, y, z * np.ones_like(th))
        u = np.degrees(th) * np.ones_like(z)
        v = z * np.ones_like(th)
        sp.add(part, sx, sy, d, n, u, v)

    def cylinder(self, sp, part, p0, p1, r0, r1, n_len=400, n_th=120):
        """A tapered cylinder from p0 to p1 (model space), radii r0, r1."""
        p0, p1 = np.array(p0, float), np.array(p1, float)
        axis = p1 - p0
        length = np.linalg.norm(axis)
        a = axis / length
        ref = np.array([0, 0, 1.0]) if abs(a[2]) < 0.9 else np.array([1.0, 0, 0])
        e1 = np.cross(a, ref)
        e1 /= np.linalg.norm(e1)
        e2 = np.cross(a, e1)
        t = np.linspace(0, 1, n_len)[:, None]
        th = np.linspace(0, 2 * np.pi, n_th, endpoint=False)[None, :]
        r = r0 + (r1 - r0) * t
        ring = np.cos(th)[..., None] * e1 + np.sin(th)[..., None] * e2          # (1, nth, 3)
        pts = p0 + (t * length)[..., None] * a + r[..., None] * ring
        slope = (r0 - r1) / length
        n = ring + slope * a
        n /= np.linalg.norm(n, axis=-1, keepdims=True)
        sx, sy, d = self.proj(pts[..., 0], pts[..., 1], pts[..., 2])
        sp.add(part, sx, sy, d, n, t * np.ones_like(th), np.degrees(th) * np.ones_like(t))

    def disc_solid(self, sp, part, centre, r, h, n=500):
        """A flat round pad: top face and rim."""
        cx, cy, cz = centre
        rr = np.sqrt(np.linspace(0, 1, n))[:, None] * r
        th = np.linspace(0, 2 * np.pi, n, endpoint=False)[None, :]
        x, y = cx + rr * np.cos(th), cy + rr * np.sin(th)
        z = np.full(x.shape, cz + h)
        sx, sy, d = self.proj(x, y, z)
        sp.add(part, sx, sy, d, np.broadcast_to([0, 0, 1.0], x.shape + (3,)), rr / r, np.degrees(th))
        zz = np.linspace(cz, cz + h, max(4, int(h * 3)))[:, None]
        th = np.linspace(0, 2 * np.pi, n * 2, endpoint=False)[None, :]
        x, y = cx + r * np.cos(th) * np.ones_like(zz), cy + r * np.sin(th) * np.ones_like(zz)
        sx, sy, d = self.proj(x, y, zz * np.ones_like(th))
        nrm = np.stack([np.cos(th) * np.ones_like(zz), np.sin(th) * np.ones_like(zz), np.zeros(x.shape)], -1)
        sp.add(part, sx, sy, d, nrm, np.ones(x.shape) * 1.01, np.degrees(th) * np.ones_like(zz))

    def sphere(self, sp, part, centre, r, n=500):
        th = np.linspace(0, 2 * np.pi, n, endpoint=False)[None, :]
        ph = np.linspace(0, np.pi, n // 2)[:, None]
        nrm = np.stack([np.sin(ph) * np.cos(th), np.sin(ph) * np.sin(th), np.cos(ph) * np.ones_like(th)], -1)
        pts = np.array(centre) + r * nrm
        sx, sy, d = self.proj(pts[..., 0], pts[..., 1], pts[..., 2])
        sp.add(part, sx, sy, d, nrm, np.degrees(ph) * np.ones_like(th), np.degrees(th) * np.ones_like(ph))

    # ---- the filaments: fine bristles from the hub, ending in little tufts, over the top two thirds of a ball
    def filaments(self, rng):
        out = []
        n = 150
        i = np.arange(n) + 0.5
        polar = np.arccos(1 - 2 * i / n)                   # 0 = straight up
        az = np.pi * (1 + 5 ** 0.5) * i
        keep = polar < np.radians(122)
        for p, a in zip(polar[keep], az[keep]):
            p += rng.uniform(-0.03, 0.03)
            a += rng.uniform(-0.05, 0.05)
            d = np.array([np.sin(p) * np.cos(a), np.sin(p) * np.sin(a), np.cos(p)])
            length = self.FIL_LEN * rng.uniform(0.94, 1.04)
            out.append((d, length))
        return out


def ship_outside():
    ship = Ship()
    rng = np.random.default_rng(1980)
    # first pass: find where the lowest foot lands, so it sits on the bottom row
    ship.base = 0.0
    feet = []
    for deg in Ship.LEG_AT:
        th = math.radians(deg)
        rf = Ship.POD_R + 34
        feet.append((rf * math.cos(th), rf * math.sin(th)))
    pad_r = 11.0
    low = max(ship.proj(fx, fy + pad_r, 0)[1] for fx, fy in feet)
    ship.base = (SHIP_H - 1) - low + 0.4

    sp = Splat(SHIP_W, SHIP_H)
    P_POD, P_STALK, P_COLLAR, P_HUB, P_LEG, P_PAD, P_RAMP = range(7)

    ship.revolve(sp, P_POD, Ship.POD_Z0, Ship.POD_Z1, ship.pod_r)
    # the stalk, slightly tapered, with a collar where it leaves the hull
    def stalk_r(z):
        return 7.0 - (z - Ship.POD_Z1) / (Ship.HUB_Z - Ship.POD_Z1) * 2.5
    ship.revolve(sp, P_STALK, Ship.POD_Z1 - 4, Ship.HUB_Z, stalk_r, nz=1400, nth=200)
    ship.revolve(sp, P_COLLAR, Ship.POD_Z1 - 14, Ship.POD_Z1 + 2,
                 lambda z: 9.0 + 3.0 * np.sin(np.clip((z - Ship.POD_Z1 + 14) / 16, 0, 1) * np.pi), nz=200, nth=300)
    ship.sphere(sp, P_HUB, (0, 0, Ship.HUB_Z), 11.0)
    # legs: from low on the hull out and down to round pads
    for deg, (fx, fy) in zip(Ship.LEG_AT, feet):
        th = math.radians(deg)
        z0 = Ship.POD_Z0 + 22
        r0 = float(ship.pod_r(np.array(z0))) - 4
        ship.cylinder(sp, P_LEG, (r0 * math.cos(th), r0 * math.sin(th), z0), (fx, fy, 5), 4.2, 3.0)
        ship.disc_solid(sp, P_PAD, (fx, fy, 0), pad_r, 4.0)
    # the ramp: from the door's sill down to the ground in front
    sill_z = Ship.DOOR_Z[0]
    r_sill = float(ship.pod_r(np.array(sill_z)))
    s = np.linspace(0, 1, 300)[:, None]
    w = np.linspace(-1, 1, 160)[None, :]
    half = 12.0
    y = r_sill - 4 + s * 30
    z = sill_z * (1 - s) + 1.5
    x = w * half * np.ones_like(s)
    sx, sy, d = ship.proj(x, y * np.ones_like(w), z * np.ones_like(w))
    n = np.broadcast_to(np.array([0, sill_z, 30.0]) / math.hypot(sill_z, 30), x.shape + (3,))
    sp.add(P_RAMP, sx, sy, d, n, s * np.ones_like(w), w * np.ones_like(s))

    img = canvas(SHIP_W, SHIP_H)
    lit = lambert(sp.normal)
    pod = sp.part == P_POD
    img[pod] = tones(lit[pod], BRONZE, (0.28, 0.55, 0.86))
    for part, pal in ((P_STALK, IVORY), (P_COLLAR, GOLD), (P_HUB, GOLD), (P_LEG, BRONZE), (P_PAD, DARK_BRONZE),
                      (P_RAMP, DARK_BRONZE)):
        m = sp.part == part
        cuts = (0.28, 0.55, 0.86) if len(pal) == 4 else (0.3, 0.62)
        img[m] = tones(lit[m], pal, cuts)

    # the hull's ribs, as on a seed, and the door
    th, z = sp.u, sp.v
    rel = (th - 90 + 180) % 360 - 180                       # degrees from the front
    # embossed: a dark groove with a lit edge on the side towards the light
    ribd = ((th + 9) % 36) - 18
    away = np.abs(rel) > Ship.DOOR_HALF + 4
    rib = pod & (np.abs(ribd) < 0.9) & away
    ridge = pod & (ribd > -2.6) & (ribd <= -0.9) & away & (lit > 0.2)
    img[ridge] = tones(np.minimum(lit[ridge] + 0.3, 1), BRONZE, (0.28, 0.55, 0.86))
    img[rib] = tones(lit[rib] * 0.55, BRONZE, (0.28, 0.55, 0.86))
    # a round porthole above the door
    arc = np.radians(rel) * ship.pod_r(z)
    port = pod & (np.hypot(arc, z - 104) < 7.5)
    img[port] = DOOR[1] + (255,)
    img[port & (np.hypot(arc + 2.5, z - 106.5) < 3)] = DOOR[2] + (255,)
    ring = pod & ~port & (np.hypot(arc, z - 104) < 10)
    img[ring] = tones(lit[ring], GOLD, (0.28, 0.55, 0.86))
    img[edge_of(port)] = BLACK
    img[edge_of(ring | port) & ~port] = BLACK
    zd0, zd1 = Ship.DOOR_Z
    arch_c = zd1 - Ship.DOOR_HALF * 1.0
    in_door = pod & (np.abs(rel) < Ship.DOOR_HALF) & (z > zd0) & (
        (z < arch_c) | ((rel / Ship.DOOR_HALF) ** 2 + ((z - arch_c) / (zd1 - arch_c)) ** 2 < 1))
    frame = pod & ~in_door & (np.abs(rel) < Ship.DOOR_HALF + 4) & (z > zd0 - 3) & (
        (z < arch_c) | ((rel / (Ship.DOOR_HALF + 4)) ** 2 + ((z - arch_c) / (zd1 - arch_c + 4)) ** 2 < 1))
    img[frame] = tones(lit[frame], GOLD, (0.28, 0.55, 0.86))
    img[in_door] = tones(lit[in_door], DOOR, (0.3, 0.62))
    img[edge_of(in_door)] = BLACK
    img[edge_of(frame | in_door) & ~in_door] = BLACK
    seam = in_door & (np.abs(rel) < 0.8)
    img[seam] = BLACK
    ramp = sp.part == P_RAMP
    tread = ramp & (np.abs((sp.u * 5) % 1 - 0.5) > 0.38) & (sp.u > 0.08)
    img[tread] = DARK_BRONZE[0] + (255,)

    outline_silhouette(img)
    part_lines(img, sp, [P_POD, P_STALK, P_COLLAR, P_HUB, P_LEG, P_PAD, P_RAMP])

    # the filaments, back to front, each a light line with a dark edge below it
    hub = np.array([0, 0, Ship.HUB_Z])
    fils = ship.filaments(rng)
    fils.sort(key=lambda f: f[0][1] * CT + f[0][2] * ST)
    for d, length in fils:
        facing = d[1] * CT + d[2] * ST                      # -1 away from us .. 1 towards us
        shade = lambert(d[None, :])[0] * 0.5 + 0.5 * (facing + 1) / 2
        k = 0 if facing < -0.35 else (1 if facing < 0.25 else 2)      # behind, beside, in front of the hub
        core = FIL[k + (1 if shade > 0.6 else 0)]
        edge = (None, FIL[0], FIL[1])[k]                              # a darker edge under the nearer ones
        draw_filament(img, sp, ship, hub + d * 13, hub + d * length, d, core, edge)
    # a flat drop shadow on the ground under the hull, as the sprites have
    yy, xx = np.mgrid[0:SHIP_H, 0:SHIP_W]
    gx, gy = xx + 0.5 - ship.cx, (yy + 0.5 - ship.base) / ST
    shadow = (gx / 74) ** 2 + ((gy - 6) / 62) ** 2 < 1
    img[shadow & (img[..., 3] == 0)] = SHADOW
    return img


def draw_filament(img, sp, ship, p0, p1, d, core, edge):
    """A bristle from p0 to p1 with a small tuft at its tip, depth-tested against the solids."""
    def line(a, b, colour, dark):
        n = int(np.linalg.norm(b - a) * 3) + 2
        t = np.linspace(0, 1, n)[:, None]
        pts = a + (b - a) * t
        sx, sy, dd = ship.proj(pts[:, 0], pts[:, 1], pts[:, 2])
        ix, iy = np.floor(sx).astype(int), np.floor(sy).astype(int)
        for x, y, z in zip(ix, iy, dd):
            if 0 <= x < SHIP_W and 0 <= y < SHIP_H and z > sp.depth[y, x] - 2:
                img[y, x] = colour + (255,)
                if dark is not None and y + 1 < SHIP_H and img[y + 1, x, 3] == 0:
                    img[y + 1, x] = dark + (255,)
    line(p0, p1, core, edge)
    # the tuft: a few barbs fanning out around the bristle's direction
    ref = np.array([0, 0, 1.0]) if abs(d[2]) < 0.9 else np.array([1.0, 0, 0])
    e1 = np.cross(d, ref)
    e1 /= np.linalg.norm(e1)
    e2 = np.cross(d, e1)
    for k in range(6):
        a = k * 2 * np.pi / 6 + 0.4
        b = d * 0.55 + 0.84 * (np.cos(a) * e1 + np.sin(a) * e2)
        line(p1, p1 + b * 6.5, core, None)


# ================================================================================================ the console

CON_W, CON_H = 240, 96             # 5 cells wide
CON_FRAMES_LIT = 4                  # lit frames: a slow glow, panels and buttons pulsing out of step
KY, KZ = 0.72, 0.86                 # the bridge's view: ground y and height on screen

# a dark-bronze cabinet (the hull's own bronze, darker), panels of dark glass, brass trim
CAB = [(36, 24, 22), (62, 40, 30), (92, 60, 40), (128, 88, 56)]
CAB_FACE = [(30, 22, 24), (50, 34, 30), (74, 50, 38)]
GLASS_OFF = [(20, 22, 34), (34, 38, 56), (58, 64, 88)]
BRASS = [(110, 70, 18), (180, 132, 52), (226, 190, 92), (252, 236, 168)]
GLOW = {'amber': [(150, 80, 20), (232, 150, 52), (255, 206, 110), (255, 246, 214)],
        'teal': [(20, 92, 104), (52, 170, 176), (130, 232, 222), (226, 255, 248)],
        'rose': [(110, 30, 70), (210, 80, 130), (250, 150, 190), (255, 228, 240)],
        'green': [(40, 96, 40), (100, 180, 80), (176, 232, 130), (236, 255, 214)]}


class Oblique:
    """The bridge's 3/4 view: model x right, y towards us on the floor, z up."""

    def __init__(self, cx, oy):
        self.cx, self.oy = cx, oy

    def proj(self, x, y, z):
        return self.cx + x, self.oy + y * KY - z * KZ, y * KZ + z * KY

    def surface(self, sp, part, pts, nrm, u, v):
        sx, sy, d = self.proj(pts[..., 0], pts[..., 1], pts[..., 2])
        sp.add(part, sx, sy, d, nrm, u, v)


class Console:
    """A curved desk: a ring sector round the pilot (who stands south of it, at the ring's centre), its top sloping
    down towards the pilot, panels set into the slope."""
    RC = 175.0                      # ring centre, south of the desk
    RI, RO = 150.0, 182.0           # inner (the pilot's side) and outer radius
    TH = 40.0                       # degrees either side of north
    ZF, ZB = 30.0, 44.0             # height of the top at the front and back edges

    def __init__(self):
        self.view = Oblique(CON_W / 2, 0.0)
        # put the back of the middle near the top and the front of the ends on the bottom row
        top = self.view.proj(0, self.RC - self.RO, self.ZB)[1]
        self.view.oy = 9 - top

    def at(self, r, phi, z):
        ph = np.radians(phi)
        return np.stack(np.broadcast_arrays(r * np.sin(ph), self.RC - r * np.cos(ph), z), -1)

    def ztop(self, r):
        return self.ZF + (r - self.RI) / (self.RO - self.RI) * (self.ZB - self.ZF)

    def render(self):
        sp = Splat(CON_W, CON_H)
        v = self.view
        n = 700
        phi = np.linspace(-self.TH, self.TH, n)[None, :]
        ph = np.radians(phi)
        er = np.stack(np.broadcast_arrays(np.sin(ph), -np.cos(ph), 0 * ph), -1)
        ephi = np.stack(np.broadcast_arrays(np.cos(ph), np.sin(ph), 0 * ph), -1)
        # top: sloping down towards the pilot
        r = np.linspace(self.RI, self.RO, 120)[:, None]
        b = (self.ZB - self.ZF) / (self.RO - self.RI)
        nrm = -b * er + np.array([0, 0, 1.0])
        nrm = np.broadcast_to(nrm / np.linalg.norm(nrm, axis=-1, keepdims=True), r.shape[:1] + phi.shape[1:] + (3,))
        v.surface(sp, 0, self.at(r, phi, self.ztop(r)), nrm, phi + 0 * r, r + 0 * phi)
        # the front, facing the pilot
        z = np.linspace(0, self.ZF, 90)[:, None]
        v.surface(sp, 1, self.at(self.RI, phi, z), np.broadcast_to(-er, z.shape[:1] + phi.shape[1:] + (3,)),
                  phi + 0 * z, z + 0 * phi)
        # the back (mostly hidden) and the two ends
        z = np.linspace(0, self.ZB, 90)[:, None]
        v.surface(sp, 2, self.at(self.RO, phi, z), np.broadcast_to(er, z.shape[:1] + phi.shape[1:] + (3,)),
                  phi + 0 * z, z + 0 * phi)
        for side in (-1, 1):
            p = side * self.TH
            rr = np.linspace(self.RI, self.RO, 120)[:, None]
            t = np.linspace(0, 1, 120)[None, :]
            zz = t * self.ztop(rr)
            e = np.array([math.cos(math.radians(p)), math.sin(math.radians(p)), 0]) * side
            v.surface(sp, 3, self.at(rr, p, zz), np.broadcast_to(e, zz.shape + (3,)), rr + 0 * t, zz)
        return sp


def ship_console():
    """Frame 0 dark; frames 1..CON_FRAMES_LIT lit."""
    con = Console()
    sp = con.render()
    lit = lambert(sp.normal)
    top, front, ends = sp.part == 0, sp.part == 1, sp.part == 3
    phi, r = sp.u, sp.v

    # panels set into the slope: a wide middle screen, then three either side, getting narrower
    panels = [(-4.6, 4.6, 'teal')]
    edges = [(5.6, 13.6, 'amber'), (14.6, 21.6, 'rose'), (22.6, 28.6, 'green'), (29.6, 34.6, 'amber')]
    for a0, a1, c in edges:
        panels += [(a0, a1, c), (-a1, -a0, c)]
    r0, r1 = con.RI + 6, con.RO - 7

    frames = []
    for f in range(1 + CON_FRAMES_LIT):
        on = f > 0
        img = canvas(CON_W, CON_H)
        img[top] = tones(lit[top], CAB, (0.3, 0.6, 0.88))
        img[front] = tones(lit[front], CAB_FACE, (0.28, 0.55))
        img[ends] = tones(lit[ends], CAB_FACE, (0.28, 0.55))
        # brass trim along the top's front edge
        trim = top & (r < con.RI + 2.5)
        img[trim] = tones(lit[trim], BRASS, (0.3, 0.6, 0.88))
        for i, (a0, a1, c) in enumerate(panels):
            m = top & (phi > a0) & (phi < a1) & (r > r0) & (r < r1)
            if not m.any():
                continue
            if not on:
                img[m] = GLASS_OFF[1] + (255,)
                # a faint reflection along the panel's upper edge
                img[m & (r > r1 - 3)] = GLASS_OFF[2] + (255,)
            else:
                pal = GLOW[c]
                fr = f - 1
                a = (phi - a0) / (a1 - a0)                  # across the panel, 0..1
                b = (r - r0) / (r1 - r0)                    # front (nearest the pilot) to back, 0..1
                img[m] = pal[1] + (255,)
                if i == 0:
                    # the middle screen: a wave running across it
                    wave = 0.5 + 0.28 * np.sin(2 * np.pi * (1.5 * a + fr / CON_FRAMES_LIT))
                    img[m & (np.abs(b - wave) < 0.11)] = pal[3] + (255,)
                    img[m & (np.abs(b - 0.5) < 0.04) & (np.abs(b - wave) >= 0.11)] = pal[2] + (255,)
                else:
                    # readouts: three bars whose lengths change from frame to frame
                    rng = np.random.default_rng(i * 31 + fr)
                    for row in (0.22, 0.5, 0.78):
                        length = rng.uniform(0.3, 0.95)
                        bar = m & (np.abs(b - row) < 0.1) & (a > 0.12) & (a < length)
                        img[bar] = pal[2] + (255,)
                    img[m & (a > 0.12) & (a < 0.24) & (np.abs(b - 0.78) < 0.1)] = pal[3] + (255,)
                # a faint glow spilling onto the cabinet round the panel
                halo = top & ~m & _grow(m, 2)
                if halo.any():
                    img[halo] = np.array([lerp(tuple(int(q) for q in px[:3]), pal[1], 0.35) + (255,)
                                          for px in img[halo]], np.uint8)
            img[edge_of(m)] = BLACK
        # rows of small buttons along the front edge, between the trim and the panels
        for k in range(-15, 16):
            if k == 0:
                continue
            a = k * 2.35
            bm = top & (np.abs(phi - a) < 0.55) & (r > con.RI + 3.2) & (r < con.RI + 5.6)
            if not bm.any():
                continue
            c = ['amber', 'teal', 'rose', 'green'][(k * 7) % 4]
            if not on:
                img[bm] = CAB[0] + (255,)
            else:
                blink = ((k * 5 + f) % 4) != 0
                img[bm] = (GLOW[c][2] if blink else GLOW[c][1]) + (255,)
        # the front: panel seams, a row of small lamps between them, and a kick plate at the floor
        seam = front & (np.abs(((phi + 5) % 10) - 5) < 0.3)
        img[seam] = CAB_FACE[0] + (255,)
        for k in range(-4, 4):
            a = k * 10 + 5
            lamp = front & (np.abs(phi - a) < 1.3) & (sp.v > 15) & (sp.v < 19)
            if not lamp.any():
                continue
            if not on:
                img[lamp] = CAB[0] + (255,)
            else:
                c = 'amber' if k % 2 else 'teal'
                img[lamp] = (GLOW[c][2] if (k + f) % 3 else GLOW[c][1]) + (255,)
        kick = front & (sp.v < 4)
        img[kick] = CAB[0] + (255,)
        outline_silhouette(img)
        part_lines(img, sp, [0, 1, 3], gap=1.5)
        if not on:
            # the unpowered console stands in the dim bridge: its colours dimmed as the bridge tiles are
            solid = img[..., 3] == 255
            img[solid, :3] = np.array([dim_colour(tuple(int(q) for q in px)) if tuple(px) != (0, 0, 0) else (0, 0, 0)
                                       for px in img[solid, :3]], np.uint8)
        frames.append(img)
    return frames


# ================================================================================================ the disc

DISC_GLINT = ((1, 0), (2, 0), (3, 0), (3, 1), (2, 0), (1, 0))   # each glint frame (1..): arm length, diagonal sparks
DISC_R, DISC_H = 16.0, 4.0
DISC_FACE = [(26, 34, 40), (40, 52, 60), (60, 76, 86)]
ATOM = [(60, 120, 40), (149, 197, 97), (210, 244, 150), (250, 255, 220)]


def atomic_disc():
    """A thick brass-rimmed disc lying on the ground, an atom on its dark face. Frame 0 still, then a glint."""
    view = Oblique(24, 0)
    view.oy = 30 + 0.5
    sp = Splat(T, T)
    n = 400
    rr = np.sqrt(np.linspace(0, 1, n))[:, None] * DISC_R
    th = np.linspace(0, 2 * np.pi, n * 2, endpoint=False)[None, :]
    x, y = rr * np.cos(th), rr * np.sin(th)
    z = np.full(x.shape, DISC_H)
    view.surface(sp, 0, np.stack([x, y, z], -1), np.array([0, 0, 1.0]), x, y)
    zz = np.linspace(0, DISC_H, 30)[:, None]
    x, y = DISC_R * np.cos(th) + 0 * zz, DISC_R * np.sin(th) + 0 * zz
    nrm = np.stack([np.cos(th) + 0 * zz, np.sin(th) + 0 * zz, 0 * x], -1)
    view.surface(sp, 1, np.stack([x, y, zz + 0 * th], -1), nrm, np.degrees(th) + 0 * zz, zz + 0 * th)

    lit = lambert(sp.normal)
    top, rim = sp.part == 0, sp.part == 1
    base = canvas(T, T)
    # the flat drop shadow
    yy, xx = np.mgrid[0:T, 0:T]
    sh = ((xx + 0.5 - 25) / (DISC_R + 2)) ** 2 + ((yy + 0.5 - view.oy - 1.5) / ((DISC_R + 2) * KY)) ** 2 < 1
    base[sh] = SHADOW
    u, v = sp.u, sp.v                                   # model x, y on the face
    rad = np.hypot(u, v)
    base[top] = BRASS[2] + (255,)
    base[top & (rad > DISC_R - 2.2) & (u + v * 0.6 > 4)] = BRASS[1] + (255,)
    face = top & (rad < DISC_R - 3)
    base[face] = DISC_FACE[1] + (255,)
    base[face & (u - v * 0.8 < -6)] = DISC_FACE[2] + (255,)
    base[edge_of(face)] = BLACK
    # the atom: three orbits and a nucleus, flat on the face
    t = np.linspace(0, 2 * np.pi, 600, endpoint=False)
    electrons = []
    for k in range(3):
        a = math.radians(90 + 60 * k)
        eu, ev = 10.5 * np.cos(t), 3.9 * np.sin(t)
        pu, pv = eu * math.cos(a) - ev * math.sin(a), eu * math.sin(a) + ev * math.cos(a)
        sx, sy, _ = view.proj(pu, pv, DISC_H)
        base[np.floor(sy).astype(int), np.floor(sx).astype(int)] = ATOM[1] + (255,)
        te = [0.6, 2.6, 4.4][k]
        electrons.append(view.proj(10.5 * math.cos(te) * math.cos(a) - 3.9 * math.sin(te) * math.sin(a),
                                   10.5 * math.cos(te) * math.sin(a) + 3.9 * math.sin(te) * math.cos(a), DISC_H))
    for ex, ey, _ in electrons:
        base[int(ey), int(ex)] = ATOM[3] + (255,)
    nuc = face & (rad < 3.0)
    base[nuc] = ATOM[2] + (255,)
    base[face & (np.hypot(u + 0.9, v + 0.9) < 1.0)] = ATOM[3] + (255,)
    base[rim] = tones(lit[rim], BRASS, (0.25, 0.5, 0.85))[..., :]
    base[rim & (np.abs(((u + 7.5) % 15) - 7.5) < 1.2)] = BRASS[0] + (255,)    # notches round the edge
    outline_silhouette(base)
    part_lines(base, sp, [0, 1], gap=1.0)

    frames = [base]
    # the glint: a small four-point twinkle where the lit upper-left rim meets the dark face, so it shows on both
    edge = (DISC_R - 3) * 0.72
    gx, gy, _ = view.proj(-edge, -edge, DISC_H)
    for size, sparks in DISC_GLINT:
        img = base.copy()
        cx, cy = int(round(gx)), int(round(gy))
        img[cy, cx] = (255, 255, 240, 255)
        for d in range(1, size + 1):
            c = (255, 255, 240, 255) if d < size else (255, 246, 200, 255)
            for ox, oy in ((d, 0), (-d, 0), (0, d), (0, -d)):
                if d == size and size == 3 and oy == 0 and abs(ox) == 3:
                    continue
                img[cy + oy, cx + ox] = c
        for ox, oy in ((1, 1), (-1, 1), (1, -1), (-1, -1)) if sparks else ():
            img[cy + oy, cx + ox] = (255, 250, 220, 255)
        frames.append(img)
    return frames


# ================================================================================================ the bridge tiles

# The bridge is a rounded room in the airplane's manner: thick walls drawn as bands (a dark wall-top strip outside,
# a lighter face inside), a black line where wall meets floor. The north wall is a two-tile-high face holding the
# door and the great window; the corners are rounded. The tiles are cut from a template room drawn whole, so every
# join matches; each repeated tile must come out the same wherever it is cut (asserted).
#
#   template (13 x 11):  row 0-2  NW | door | N | window L, S, M, S, M, S, R | N N | NE     (S: a window strut;
#                                 the door is two tiles high, under a plain wall tile)
#                        row 3    NW low (the floor's rounded corner) | floor ... | NE low
#                        row 4-9  W | floor (a lamp in some) ... | E
#                        row 10   SW | S ... | SE

RW, RH = 13, 11
DOOR_COL = 1
WIN_COLS = (3, 9)                   # the window's first and last column
STRUT_COLS = (4, 6, 8)
LAMP_FLOORS = ((6, 5), (6, 7))      # (col, row) of the template's floor lamps
DARK_W = 10                         # the wall-top strip
SIDE_W = 27                         # side band, to the floor's edge
FACE_H = 144                        # the north face, three tiles high
SOUTH_H = 22                        # the south band (wall top only)
R_OUT, R_FLOOR = 22, 20             # corner radii: the room's outer edge, the floor

LIT_COLOURS = {
    'void': (18, 16, 26), 'top': (60, 54, 76), 'top_hi': (78, 72, 96),
    'face': (122, 112, 140), 'face_hi': (146, 136, 164), 'seam': (104, 96, 124), 'base': (90, 82, 108),
    'floor': (74, 76, 100), 'floor_seam': (60, 62, 84), 'floor_hi': (86, 88, 114),
    'lamp_off': (44, 40, 58), 'lamp_off_hi': (70, 66, 88),
}


def dim_colour(c):
    """The unpowered bridge: darker and bluer, lit only by the stars."""
    return tuple(int(round(v)) for v in (c[0] * 0.56 + 4, c[1] * 0.58 + 6, c[2] * 0.62 + 16))


def rrect_sdf(px, py, x0, y0, x1, y1, r):
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    qx = np.abs(px - cx) - ((x1 - x0) / 2 - r)
    qy = np.abs(py - cy) - ((y1 - y0) / 2 - r)
    return np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - r


def bridge_room(lit, w=RW, h=RH):
    """The template room, w x h tiles, lit or dim. Glass is fully transparent."""
    W, H = w * T, h * T
    col = LIT_COLOURS if lit else {k: dim_colour(v) for k, v in LIT_COLOURS.items()}
    brass = BRASS if lit else [dim_colour(c) for c in BRASS]

    def rgba(c):
        return np.array(tuple(c) + (255,), np.uint8)

    yy, xx = np.mgrid[0:H, 0:W]
    px, py = xx + 0.5, yy + 0.5
    outer = rrect_sdf(px, py, 0, 0, W, H, R_OUT)
    floor_y1 = H - SOUTH_H - 1
    floor = rrect_sdf(px, py, SIDE_W, FACE_H, W - SIDE_W, floor_y1, R_FLOOR) < 0
    inside = outer < 0
    img = np.zeros((H, W, 4), np.uint8)
    img[~inside] = rgba(col['void'])
    wall = inside & ~floor
    top = wall & (outer > -DARK_W)
    south = wall & (yy >= floor_y1)
    img[wall] = rgba(col['face'])
    img[top | south] = rgba(col['top'])
    img[top & (outer > -2) & (outer < -1)] = rgba(col['top_hi'])
    faces = wall & ~top & ~south
    # the north face: a highlight under the wall top, seams between its panels
    img[faces & (yy == DARK_W)] = rgba(col['face_hi'])
    seam = faces & (yy < FACE_H) & (xx % T == 0) & (yy > DARK_W)
    img[seam] = rgba(col['seam'])
    # a skirting along every foot of the walls
    near_floor = _grow(floor, 5) & faces
    img[near_floor] = rgba(col['base'])
    # black lines: wall meets floor, and the room's outer edge
    img[edge_of(wall) & wall & _grow(floor, 1)] = BLACK
    img[edge_of(inside)] = BLACK

    # the floor: square panels with a darker seam and a faint bevel
    f = floor
    img[f] = rgba(col['floor'])
    img[f & ((xx % T == 1) | (yy % T == 1))] = rgba(col['floor_hi'])
    img[f & ((xx % T == 0) | (yy % T == 0))] = rgba(col['floor_seam'])

    # lamps along the side bands, like the airplane's portholes
    lamp_pal = GLOW['amber']
    for row in range(FACE_H // T + 1, h - 1):
        for cx in (SIDE_W - 9.5, W - SIDE_W + 9.5):
            cy = row * T + 24
            e = ((px - cx) / 3.6) ** 2 + ((py - cy) / 8.2) ** 2
            m = e < 1
            if lit:
                img[m] = rgba(lamp_pal[2])
                img[(((px - cx) / 2.0) ** 2 + ((py - cy) / 5.5) ** 2) < 1] = rgba(lamp_pal[3])
                ring = (e >= 1) & (e < 1.9) & faces
                img[ring] = rgba(lerp(col['face'], lamp_pal[2], 0.35))
            else:
                img[m] = rgba(col['lamp_off'])
                img[m & (py < cy - 3) & (px < cx)] = rgba(col['lamp_off_hi'])
            img[edge_of(m)] = BLACK

    # the floor lamps: round insets
    for c, r in LAMP_FLOORS:
        cx, cy = c * T + 24, r * T + 24
        e = ((px - cx) / 7.5) ** 2 + ((py - cy) / 5.0) ** 2
        m = e < 1
        if lit:
            img[(e >= 1) & (e < 2.4) & f] = rgba(lerp(col['floor'], lamp_pal[2], 0.25))
            img[m] = rgba(lamp_pal[2])
            img[(((px - cx) / 4.5) ** 2 + ((py - cy) / 2.6) ** 2) < 1] = rgba(lamp_pal[3])
        else:
            img[m] = rgba(col['lamp_off'])
            img[m & (py < cy - 1.5) & (px < cx + 1)] = rgba(col['lamp_off_hi'])
        img[edge_of(m)] = BLACK

    # the door: an arched hatch in the north face, with a lamp above it
    dx0, dx1 = DOOR_COL * T + 7, DOOR_COL * T + 41
    dtop = FACE_H - 66
    dcx, dr = (dx0 + dx1) / 2, (dx1 - dx0) / 2
    def arch(pad):
        return ((px > dx0 - pad) & (px < dx1 + pad) & (py < FACE_H - 1) &
                ((py > dtop + dr) | (np.hypot(px - dcx, py - (dtop + dr)) < dr + pad)))
    frame, door = arch(3), arch(0)
    img[frame & ~door] = rgba(brass[2])
    img[frame & ~door & (px > dcx)] = rgba(brass[1])
    img[door] = rgba(lerp(col['top'], col['face'], 0.25))
    img[door & (px < dcx) & (px > dx0 + 2)] = rgba(lerp(col['top'], col['face'], 0.45))
    img[door & (np.abs(px - dcx) < 0.6)] = BLACK
    port = door & (np.hypot(px - dcx, py - (dtop + dr + 4)) < 6)
    img[port] = rgba(GLOW['teal'][1] if lit else col['lamp_off'])
    img[port & (px < dcx - 1) & (py < dtop + dr + 3)] = rgba(GLOW['teal'][3] if lit else col['lamp_off_hi'])
    img[edge_of(port)] = BLACK
    img[edge_of(frame) & frame] = BLACK
    img[edge_of(door)] = BLACK
    lamp = np.hypot((px - dcx) / 1.6, py - (dtop - 9.5)) < 2.6
    img[lamp] = rgba(GLOW['green'][2] if lit else col['lamp_off'])
    img[edge_of(lamp)] = BLACK

    # the great window: a brass frame, struts, and glass that is not there
    wx0, wx1 = WIN_COLS[0] * T + 8, (WIN_COLS[1] + 1) * T - 8
    wy0, wy1 = 22, FACE_H - 14
    glass = rrect_sdf(px, py, wx0, wy0, wx1, wy1, 22) < 0
    rim = (rrect_sdf(px, py, wx0 - 4, wy0 - 4, wx1 + 4, wy1 + 5, 25) < 0) & ~glass
    img[rim] = rgba(brass[2])
    img[rim & (py > wy1 - 1)] = rgba(brass[1])
    img[rim & (py < wy0 - 1) & (py > wy0 - 3)] = rgba(brass[3])
    strut = np.zeros_like(glass)
    for c in STRUT_COLS:
        sx = c * T + 24
        strut |= glass & (np.abs(px - sx) < 2.6)
    panes = glass & ~strut
    img[strut] = rgba(brass[2])
    img[strut & (px > np.floor(px / T) * T + 24.5)] = rgba(brass[1])
    img[edge_of(rim | glass) & (rim | glass)] = BLACK
    img[edge_of(panes) & ~panes] = BLACK
    img[panes] = CLEAR
    return img


FACE_ROWS = ('top', 'mid', 'face')
BRIDGE_TILES = (['nw_' + r for r in FACE_ROWS] + ['nw_low'] + ['n_' + r for r in FACE_ROWS] +
                ['door_mid', 'door_face'] +
                ['%s_%s' % (n, r) for n in ('window_l', 'window', 'window_strut', 'window_r') for r in FACE_ROWS] +
                ['ne_' + r for r in FACE_ROWS] + ['ne_low', 'w', 'e', 'floor', 'floor_lamp', 'sw', 's', 'se', 'void'])
# lit tile = dim tile + LIT_OFFSET
LIT_OFFSET = 2 * COLS


def template_layout(w=RW, h=RH):
    """{(col, row): tile name} for the template room."""
    lay = {}
    for c in range(w):
        if c == 0:
            n = 'nw'
        elif c == w - 1:
            n = 'ne'
        elif c == DOOR_COL:
            n = 'door'
        elif c == WIN_COLS[0]:
            n = 'window_l'
        elif c == WIN_COLS[1]:
            n = 'window_r'
        elif WIN_COLS[0] < c < WIN_COLS[1]:
            n = 'window_strut' if c in STRUT_COLS else 'window'
        else:
            n = 'n'
        for r, part in enumerate(FACE_ROWS):
            lay[(c, r)] = 'n_top' if (n, part) == ('door', 'top') else n + '_' + part
    low = len(FACE_ROWS)
    for r in range(low, h):
        for c in range(w):
            if r == h - 1:
                n = 'sw' if c == 0 else 'se' if c == w - 1 else 's'
            elif c == 0:
                n = 'nw_low' if r == low else 'w'
            elif c == w - 1:
                n = 'ne_low' if r == low else 'e'
            else:
                n = 'floor_lamp' if (c, r) in LAMP_FLOORS else 'floor'
            lay[(c, r)] = n
    return lay


def bridge_tiles():
    """{name: (dim 48x48, lit 48x48)}, cut from the template room, every copy of a tile checked to be the same."""
    lay = template_layout()
    out = {}
    for lit in (False, True):
        room = bridge_room(lit)
        seen = {}
        for (c, r), name in lay.items():
            tile = room[r * T:(r + 1) * T, c * T:(c + 1) * T]
            if name in seen:
                assert np.array_equal(seen[name], tile), f'{name} differs at {(c, r)}'
            else:
                seen[name] = tile.copy()
        seen['void'] = room[0:T, 0:T].copy()
        seen['void'][:] = np.array(tuple(LIT_COLOURS['void'] if lit else dim_colour(LIT_COLOURS['void'])) + (255,))
        for name in BRIDGE_TILES:
            out.setdefault(name, [None, None])[int(lit)] = seen[name]
    # a bigger room cuts the same tiles: the straight walls repeat
    big = bridge_room(True, RW + 4, RH + 3)
    for (c, r), name in template_layout(RW + 4, RH + 3).items():
        if name in ('w', 'e', 'floor', 's', 'n_top', 'n_mid', 'n_face', 'sw', 'se', 'nw_low', 'ne_low', 'ne_top',
                    'ne_mid', 'ne_face'):
            if (c, r) in LAMP_FLOORS:
                continue
            tile = big[r * T:(r + 1) * T, c * T:(c + 1) * T]
            assert np.array_equal(tile, out[name][1]), f'{name} differs in a bigger room at {(c, r)}'
    return out


# ================================================================================================ the starfield

STARS_W = STARS_H = 480
SPACE = (12, 13, 30)
NEBULA = [(12, 13, 30), (17, 16, 38), (22, 19, 46), (28, 22, 54)]       # deep space to a faint violet haze
NEBULA_TEAL = [(14, 19, 37)]
STAR_COLOURS = [(255, 255, 255), (214, 226, 255), (255, 236, 200), (255, 214, 226)]


def wrap_blur(noise, sigma):
    """Gaussian blur that wraps round both edges (through the FFT), so the result tiles."""
    h, w = noise.shape
    fy = np.fft.fftfreq(h)[:, None]
    fx = np.fft.fftfreq(w)[None, :]
    g = np.exp(-2 * (np.pi * sigma) ** 2 * (fx ** 2 + fy ** 2))
    return np.real(np.fft.ifft2(np.fft.fft2(noise) * g))


def ship_stars():
    rng = np.random.default_rng(1980_09_28)
    h, w = STARS_H, STARS_W
    img = np.zeros((h, w, 4), np.uint8)
    img[..., 3] = 255
    # two hazes, quantised to a few quiet tones
    violet = wrap_blur(rng.normal(size=(h, w)), 46) + 0.35 * wrap_blur(rng.normal(size=(h, w)), 10)
    violet = (violet - violet.mean()) / violet.std()
    teal = wrap_blur(rng.normal(size=(h, w)), 30)
    teal = (teal - teal.mean()) / teal.std()
    img[..., :3] = SPACE
    for i, cut in enumerate((0.7, 1.3, 1.9)):
        img[violet > cut, :3] = NEBULA[i + 1]
    img[(teal > 1.3) & (violet < 0.7), :3] = NEBULA_TEAL[0]

    def put(x, y, c, a=1.0):
        x, y = x % w, y % h
        base = img[y, x, :3].astype(float)
        img[y, x, :3] = np.round(base + (np.array(c) - base) * a).astype(np.uint8)

    # faint dust, then dim stars, then bright ones, then a few that sparkle (all wrapped round the edges)
    for _ in range(900):
        put(rng.integers(w), rng.integers(h), STAR_COLOURS[rng.integers(4)], rng.uniform(0.18, 0.4))
    for _ in range(260):
        put(rng.integers(w), rng.integers(h), STAR_COLOURS[rng.integers(4)], rng.uniform(0.5, 0.85))
    for _ in range(70):
        x, y, c = rng.integers(w), rng.integers(h), STAR_COLOURS[rng.integers(4)]
        put(x, y, c)
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            put(x + dx, y + dy, c, 0.35)
    for _ in range(12):
        x, y, c = rng.integers(w), rng.integers(h), STAR_COLOURS[rng.integers(3)]
        put(x, y, (255, 255, 255))
        for d in (1, 2):
            for dx, dy in ((d, 0), (-d, 0), (0, d), (0, -d)):
                put(x + dx, y + dy, c, 0.9 if d == 1 else 0.45)
        for dx, dy in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
            put(x + dx, y + dy, c, 0.2)
    return img


# ================================================================================================ the star streak

STREAK_W, STREAK_H = 640, 480
STREAK_FRAMES = 8
STREAK_STARS = 260


def star_streak():
    """Stars rushing outward from the middle of the screen, each a line brightening towards its head. The frames loop:
    a star that leaves the screen comes back near the middle. Transparent between the stars."""
    rng = np.random.default_rng(1980)
    cx, cy = STREAK_W / 2, STREAK_H / 2
    r_min, r_max = 6.0, 430.0
    stars = [(rng.uniform(0, 2 * np.pi), rng.uniform(0, 1), STAR_COLOURS[rng.integers(4)], rng.uniform(0.7, 1.0))
             for _ in range(STREAK_STARS)]
    frames = []
    for f in range(STREAK_FRAMES):
        a = np.zeros((STREAK_H, STREAK_W))
        rgb = np.zeros((STREAK_H, STREAK_W, 3))
        for ang, phase, colour, peak in stars:
            u = (phase + f / STREAK_FRAMES) % 1.0
            head = r_min * (r_max / r_min) ** u
            tail = head * (1 - (0.1 + 0.42 * u))
            n = int((head - tail) * 2) + 2
            t = np.linspace(0, 1, n)
            r = tail + (head - tail) * t
            x = np.floor(cx + r * np.cos(ang)).astype(int)
            y = np.floor(cy + r * np.sin(ang)).astype(int)
            alpha = peak * min(1.0, 0.25 + 1.2 * u) * t ** 1.5
            ok = (x >= 0) & (y >= 0) & (x < STREAK_W) & (y < STREAK_H)
            for xi, yi, al in zip(x[ok], y[ok], alpha[ok]):
                if al > a[yi, xi]:
                    a[yi, xi] = al
                    rgb[yi, xi] = colour if al > 0.6 else lerp(colour, (150, 180, 255), 0.5)
        img = np.zeros((STREAK_H, STREAK_W, 4), np.uint8)
        img[..., :3] = rgb.astype(np.uint8)
        img[..., 3] = np.round(a * 255).astype(np.uint8)
        frames.append(img)
    return frames


# ================================================================================================ files

TILESET_SHA = '18779fefc6b1c14a4d214527ebe9e0f5fbe0ffe839c85898cd8afcc518e77739'   # rows 0-2351, RGBA bytes
BRIDGE_ROWS = 4                     # dim tiles in the first two new rows, lit ones in the next two


def strip(frames):
    return np.concatenate(frames, axis=1)


def save_png(a, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    Image.fromarray(np.ascontiguousarray(a), 'RGBA').save(path)


def tile_index(i):
    """The tileset index of new tile slot i (0 is the first cell at y=2352)."""
    return TILESET_H // T * COLS + i


def write_tileset(tiles):
    import hashlib
    sheet = np.array(Image.open(TILESET).convert('RGBA'))
    assert sheet.shape[1] == COLS * T and sheet.shape[0] >= TILESET_H and sheet.shape[0] % T == 0, sheet.shape
    head = np.ascontiguousarray(sheet[:TILESET_H])
    assert hashlib.sha256(head.tobytes()).hexdigest() == TILESET_SHA, "the tileset's own rows 0-2351 have changed"
    rows = np.zeros((BRIDGE_ROWS * T, COLS * T, 4), np.uint8)
    for i, name in enumerate(BRIDGE_TILES):
        for lit, slot in ((0, i), (1, i + LIT_OFFSET)):
            r, c = divmod(slot, COLS)
            rows[r * T:(r + 1) * T, c * T:(c + 1) * T] = tiles[name][lit]
    out = np.concatenate([head, rows])
    save_png(out, TILESET)
    back = np.array(Image.open(TILESET).convert('RGBA'))
    assert np.array_equal(back[:TILESET_H], head) and np.array_equal(back, out)
    return out


# ================================================================================================ previews

def on_bg(a, bg=PREVIEW_BG, scale=1):
    im = Image.new('RGBA', (a.shape[1], a.shape[0]), tuple(bg) + (255,))
    im.alpha_composite(Image.fromarray(np.ascontiguousarray(a), 'RGBA'))
    im = im.convert('RGB')
    return im.resize((im.width * scale, im.height * scale), Image.NEAREST) if scale != 1 else im


def save_preview(im, name):
    os.makedirs(PREVIEW_DIR, exist_ok=True)
    im.save(os.path.join(PREVIEW_DIR, name), optimize=False)


def save_gif(ims, durations, name):
    pal = [im.quantize(colors=255, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE) for im in ims]
    pal[0].save(os.path.join(PREVIEW_DIR, name), save_all=True, append_images=pal[1:], loop=0,
                duration=[int(d) for d in durations], disposal=1, optimize=False)


def frame_strip(frames, bg, scale, gap=4):
    """The frames side by side; bg is one colour, or one per frame."""
    w, h = frames[0].shape[1], frames[0].shape[0]
    bgs = bg if isinstance(bg, list) else [bg] * len(frames)
    out = Image.new('RGB', ((w + gap) * len(frames) * scale - gap * scale, h * scale), (236, 236, 236))
    for i, f in enumerate(frames):
        out.paste(on_bg(f, bgs[i], scale), (i * (w + gap) * scale, 0))
    return out


def carl():
    return np.array(Image.open('assets/characters/carl.png').convert('RGBA'))[0:T, 0:T]


def map_ground(mapfile, box, size):
    from render_map import render
    sheet = Image.open(TILESET).convert('RGBA')
    g = np.array(render(mapfile, sheet, box))
    return g[:size[1], :size[0]].copy()


def label(im, text, xy, fill=(255, 255, 255), shadow=(0, 0, 0)):
    from PIL import ImageFont
    d = ImageDraw.Draw(im)
    font = ImageFont.load_default()
    d.text((xy[0] + 1, xy[1] + 1), text, fill=shadow, font=font)
    d.text(xy, text, fill=fill, font=font)


def bridge_mockup(tiles, stars, console, lit, drift=0, with_carl=True):
    """The template room assembled from the cut tiles, the starfield behind, the console before the window."""
    lay = template_layout()
    W, H = RW * T, RH * T
    img = np.tile(stars, (H // STARS_H + 2, W // STARS_W + 2, 1))
    img = img[drift:drift + H, drift // 2:drift // 2 + W].copy()
    for (c, r), name in lay.items():
        over(img, tiles[name][int(lit)], c * T, r * T)
    over(img, console, CONSOLE_AT[0], CONSOLE_AT[1])
    if with_carl:
        c = carl()
        over(img, c, 6 * T, 5 * T + 6)
    return img


CONSOLE_AT = (6 * T + 24 - CON_W // 2, 3 * T + 4)      # the mock-up's console, centred under the window


def previews(ship, console, disc, stars, streak, tiles, sheet):
    for old in os.listdir(PREVIEW_DIR) if os.path.isdir(PREVIEW_DIR) else []:
        os.remove(os.path.join(PREVIEW_DIR, old))
    moon_bg, grass_bg, floor_bg = (231, 237, 246), (122, 170, 82), LIT_COLOURS['floor']

    # the ship outside: alone, then standing on the moon and on the overworld beside Carl
    save_preview(on_bg(ship), 'ship_outside.png')
    save_preview(on_bg(ship, scale=3), 'ship_outside_3x.png')
    for name, mapfile, box in (('ship_on_moon', 'maps/moon.tscn', (0, 8, 14, 10)),
                               ('ship_on_overworld', 'maps/mode7.tscn', (17, 1, 14, 10))):
        g = map_ground(mapfile, box, (640, 480))
        x0, y0 = 320 - SHIP_W // 2, 476 - SHIP_H
        over(g, ship, x0, y0)
        over(g, carl(), x0 + SHIP_W // 2 + 112, 476 - T)
        save_preview(on_bg(g), name + '.png')
        save_preview(on_bg(g[300:480, 160:480], scale=3), name + '_3x.png')
        save_preview(on_bg(g[40:220, 160:480], scale=3), name + '_top_3x.png')

    # the console: dark, then lit; a gif of it coming on and glowing
    floors = [dim_colour(floor_bg)] + [floor_bg] * CON_FRAMES_LIT       # the dark console stands in the dim bridge
    save_preview(frame_strip(console, floors, 1), 'ship_console.png')
    save_preview(frame_strip(console, floors, 3), 'ship_console_3x.png')
    seq = [console[0]] + console[1:] * 4
    save_gif([on_bg(f, dim_colour(floor_bg) if f is console[0] else floor_bg, 2) for f in seq],
             [1200] + [250] * (len(seq) - 1), 'ship_console.gif')

    # the disc: still, then the glint; on the moon, with Carl for scale
    save_preview(frame_strip(disc, moon_bg, 1), 'atomic_disc.png')
    save_preview(frame_strip(disc, moon_bg, 3), 'atomic_disc_3x.png')
    seq = [disc[0]] + disc[1:]
    save_gif([on_bg(f, moon_bg, 4) for f in seq], [1600] + [90] * (len(seq) - 1), 'atomic_disc.gif')
    g = map_ground('maps/moon.tscn', (0, 9, 6, 4), (288, 192))
    scenes = []
    for f in disc:
        s = g.copy()
        over(s, f, 168, 96)
        over(s, carl(), 72, 84)
        scenes.append(s)
    save_preview(on_bg(scenes[0]), 'disc_on_moon.png')
    save_preview(on_bg(scenes[3], scale=3), 'disc_on_moon_3x.png')
    save_gif([on_bg(s, scale=2) for s in [scenes[0]] + scenes[1:]], [1600] + [90] * (len(scenes) - 1),
             'disc_on_moon.gif')

    # the travel streak and the window's starfield
    grid = np.concatenate([strip(streak[:4]), strip(streak[4:])], axis=0)
    save_preview(on_bg(grid, SPACE), 'star_streak.png')
    save_preview(on_bg(streak[5][160:320, 213:427], SPACE, 3), 'star_streak_3x.png')
    save_gif([on_bg(f, SPACE) for f in streak * 3], [70] * (len(streak) * 3), 'star_streak.gif')
    save_preview(on_bg(np.tile(stars, (2, 2, 1))), 'ship_stars_2x2.png')
    save_preview(on_bg(stars[:160, :213], scale=3), 'ship_stars_3x.png')

    # the new tileset rows, labelled with their indices
    rows = sheet[TILESET_H:]
    for scale, name in ((1, 'bridge_tiles.png'), (3, 'bridge_tiles_3x.png')):
        im = on_bg(rows, (240, 0, 240), scale)
        if scale == 3:
            for i, tname in enumerate(BRIDGE_TILES):
                for slot in (i, i + LIT_OFFSET):
                    r, c = divmod(slot, COLS)
                    label(im, '%d' % tile_index(slot), (c * T * 3 + 3, r * T * 3 + 2))
                    label(im, tname, (c * T * 3 + 3, r * T * 3 + 130))
        save_preview(im, name)

    # the bridge, assembled from the tiles: dark (console dark), lit (console glowing); gifs with the stars drifting
    for lit, name in ((False, 'bridge_dark'), (True, 'bridge_lit')):
        img = bridge_mockup(tiles, stars, console[1 if lit else 0], lit)
        save_preview(on_bg(img), name + '.png')
        save_preview(on_bg(img[0:288, 0:528], scale=3), name + '_3x.png')
        ims = []
        for k in range(16):
            con = console[1 + k % CON_FRAMES_LIT] if lit else console[0]
            ims.append(on_bg(bridge_mockup(tiles, stars, con, lit, drift=k)))
        save_gif(ims, [180] * len(ims), name + '.gif')


def main():
    ship = ship_outside()
    console = ship_console()
    disc = atomic_disc()
    stars = ship_stars()
    streak = star_streak()
    tiles = bridge_tiles()

    assert 240 <= ship.shape[1] <= 384 and ship.shape[0] <= 432 and ship[-1, :, 3].any()
    assert CON_W % T == 0 and 2 <= CON_FRAMES_LIT <= 4
    assert disc[0].shape[:2] == (T, T) and 4 <= len(disc) - 1 <= 8
    for frames in (console, disc, streak):
        for a, b in zip(frames, frames[1:]):
            assert not np.array_equal(a, b), 'two frames in a row are the same'
    assert 6 <= len(streak) <= 10 and streak[0].shape[:2] == (STREAK_H, STREAK_W)
    assert stars.shape[0] >= 480 and stars.shape[1] >= 480
    for name in BRIDGE_TILES:
        if name.startswith('window'):
            for t in tiles[name]:
                a = t[..., 3]
                assert ((a == 0) | (a == 255)).all(), name     # the glass is fully clear; nothing half-there
    for f in console + disc + [ship]:
        assert f[..., 3].any()

    out = [(OBJ_DIR + '/ship_outside.png', [ship]), (OBJ_DIR + '/ship_console.png', console),
           (OBJ_DIR + '/atomic_disc.png', disc), (OBJ_DIR + '/star_streak.png', streak),
           (BG_DIR + '/ship_stars.png', [stars])]
    for path, frames in out:
        save_png(strip(frames), path)
        print('%-36s frame %dx%d, %d frame%s' % (path, frames[0].shape[1], frames[0].shape[0], len(frames),
                                                  '' if len(frames) == 1 else 's'))
    print('  ship_console: frame 0 dark, frames 1-%d lit' % CON_FRAMES_LIT)
    print('  atomic_disc: frame 0 still, frames 1-%d the glint' % (len(disc) - 1))
    sheet = write_tileset(tiles)
    print('%-36s %dx%d (bridge tiles from y=%d; lighting baked: lit index = dim index + %d)'
          % (TILESET, sheet.shape[1], sheet.shape[0], TILESET_H, LIT_OFFSET))
    for i, name in enumerate(BRIDGE_TILES):
        d, l = tile_index(i), tile_index(i + LIT_OFFSET)
        print('  %-18s dim %4d (atlas %2d,%2d)   lit %4d (atlas %2d,%2d)'
              % (name, d, d % COLS, d // COLS, l, l % COLS, l // COLS))
    previews(ship, console, disc, stars, streak, tiles, sheet)
    print('previews: %s/ (%d files)' % (PREVIEW_DIR, len(os.listdir(PREVIEW_DIR))))


if __name__ == '__main__':
    main()
