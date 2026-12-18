"""Draw the Ship of the Imagination's art: the ship outside, the starfield seen through the bridge's screen, the ATOMIC
ENERGY DISC and the travel star streak, and write their previews to docs/art/ship/. The bridge itself (its tiles,
console, floor display and screen picture) is drawn by bridge_art.py with this script's renderer; the two scripts
write different files, so they can run in either order.

The ship is an original drawing inspired by the dandelion-seed ship of *Cosmos* (1980): a ball of fine filaments on
a slender stalk, standing on a seed-shaped hull. Nothing is traced or copied from the show.

Style, after the game's own art (the bosses: Flitch, Maymum, the Moon Pig): black outlines, three-tone cel shading lit
from the upper left, saturated accents.

Solid shapes are modelled in 3D and rendered by a small splat renderer (surface samples projected into a depth
buffer), then shaded in three flat tones per material and outlined, so curves stay clean at 1x.

Files written (frames left to right; the script prints each file's frame size and count):
    assets/objects/ship_outside.png     the ship standing on the ground, door at its base, feet on the bottom row
    assets/objects/atomic_disc.png      48x48: frame 0 still, frames 1.. a faint glint
    assets/objects/star_streak.png      640x480 frames of stars streaking outward (loops), for the travel transition
    assets/backgrounds/ship_stars.png   a seamlessly tileable starfield, seen through the bridge's screen

Rerunnable: everything is drawn from fixed seeds, so a second run writes the same bytes.

usage (from the repo root): python tools/art/ship_art.py
"""
import math
import os
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from enemy_frames import canvas, lerp, over  # noqa: E402

T = 48
TILESET = 'assets/tileset.png'
OBJ_DIR = 'assets/objects'
BG_DIR = 'assets/backgrounds'
PREVIEW_DIR = 'docs/art/ship'
PREVIEW_BG = (104, 106, 116)        # as the enemy previews

BLACK = (0, 0, 0, 255)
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


# ================================================================================================ the bridge's view

KY, KZ = 0.72, 0.86                 # the bridge's view: ground y and height on screen

# brass trim (the disc), and the glowing lamps and displays (bridge_art.py's console)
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

def strip(frames):
    return np.concatenate(frames, axis=1)


def save_png(a, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    Image.fromarray(np.ascontiguousarray(a), 'RGBA').save(path)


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


def previews(ship, disc, stars, streak):
    """The previews of this script's art (bridge_art.py writes the bridge's beside them: neither removes the other's)."""
    moon_bg = (231, 237, 246)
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

    # the travel streak and the screen's starfield
    grid = np.concatenate([strip(streak[:4]), strip(streak[4:])], axis=0)
    save_preview(on_bg(grid, SPACE), 'star_streak.png')
    save_preview(on_bg(streak[5][160:320, 213:427], SPACE, 3), 'star_streak_3x.png')
    save_gif([on_bg(f, SPACE) for f in streak * 3], [70] * (len(streak) * 3), 'star_streak.gif')
    save_preview(on_bg(np.tile(stars, (2, 2, 1))), 'ship_stars_2x2.png')
    save_preview(on_bg(stars[:160, :213], scale=3), 'ship_stars_3x.png')


def main():
    ship = ship_outside()
    disc = atomic_disc()
    stars = ship_stars()
    streak = star_streak()

    assert 240 <= ship.shape[1] <= 384 and ship.shape[0] <= 432 and ship[-1, :, 3].any()
    assert disc[0].shape[:2] == (T, T) and 4 <= len(disc) - 1 <= 8
    for frames in (disc, streak):
        for a, b in zip(frames, frames[1:]):
            assert not np.array_equal(a, b), 'two frames in a row are the same'
    assert 6 <= len(streak) <= 10 and streak[0].shape[:2] == (STREAK_H, STREAK_W)
    assert stars.shape[0] >= 480 and stars.shape[1] >= 480
    for f in disc + [ship]:
        assert f[..., 3].any()

    out = [(OBJ_DIR + '/ship_outside.png', [ship]), (OBJ_DIR + '/atomic_disc.png', disc),
           (OBJ_DIR + '/star_streak.png', streak), (BG_DIR + '/ship_stars.png', [stars])]
    for path, frames in out:
        save_png(strip(frames), path)
        print('%-36s frame %dx%d, %d frame%s' % (path, frames[0].shape[1], frames[0].shape[0], len(frames),
                                                  '' if len(frames) == 1 else 's'))
    print('  atomic_disc: frame 0 still, frames 1-%d the glint' % (len(disc) - 1))
    previews(ship, disc, stars, streak)
    print('previews: %s/ (%d files, with bridge_art.py\'s)' % (PREVIEW_DIR, len(os.listdir(PREVIEW_DIR))))


if __name__ == '__main__':
    main()
