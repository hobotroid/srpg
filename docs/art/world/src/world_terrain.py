"""world_terrain: the shape of the 20 x 20 screen world in world space: levels, regions, water.

World cells are 48 px. The map is W x H cells; on screen a cell at level k shows k cells higher, so the screen is
356 x 200 tiles (17088 x 9600 px). Geography (x east, y south, in cells):
  north    the climb (climb2, x 110-245) is the middle of a range: snowy highlands to its west with a frozen lake,
           a rock range to its east that falls to the desert
  west     sea cliffs of chalk in the north-west, a bay with the port, beaches; an island of standing stones offshore
  middle   the valley the climb's river runs down: farmland, a lake, the capital on a plateau
  east     the desert (rain shadow of the range): a plateau with a rim, mesas and buttes, a canyon to the east sea,
           dunes, a crater
  south    karst and forest in the south-west (a sinkhole for the great dish), the river's swampy delta, the
           volcano and its ash in the south-east, a launch pad on the coast
"""
import sys

sys.path.insert(0, ".")
import numpy as np

import terra
from ow import h

W, H = 356, 214
CLIMB_X = 110                          # the climb's left column in the world
YY, XX = np.mgrid[0:H, 0:W].astype(np.float32)


def n2(cell, seed):
    return (terra.vnoise(0, 0, W, H, cell, seed) - 0.5) * 2


def n1(length, cell, seed):
    return (terra.vnoise(0, 0, length, 1, cell, seed)[0] - 0.5) * 2


def bump(t):
    return np.clip(1 - t * t, 0, 1) ** 2


def grow(m, n=1):
    out = m.copy()
    for _ in range(n):
        g = out.copy()
        g[1:] |= out[:-1]
        g[:-1] |= out[1:]
        g[:, 1:] |= out[:, :-1]
        g[:, :-1] |= out[:, 1:]
        out = g
    return out


def dist_to(mask, maxd=60):
    """Steps (4-neighbour) from each cell to the mask, up to maxd."""
    d = np.full(mask.shape, maxd, np.int16)
    cur = mask.copy()
    d[cur] = 0
    for i in range(1, maxd):
        nxt = grow(cur, 1)
        d[nxt & ~cur] = i
        if (nxt == cur).all():
            break
        cur = nxt
    return d


def ellipse(cx, cy, rx, ry, wob=0.0, seed=0):
    r = np.hypot((XX - cx) / rx, (YY - cy) / ry)
    if wob:
        r = r + wob * n2(9, seed)
    return r <= 1


def build():
    # ------------------------------------------------------------ land and sea
    xw = 25 + 7 * n1(H, 34, 1) + 3 * n1(H, 9, 2)
    yv = np.arange(H, dtype=np.float32)
    xw += 15 * bump((yv - 128) / 11)                    # the port's bay
    xw -= 6 * bump((yv - 108) / 6)                      # the lighthouse headland
    ys = 195 + 5 * n1(W, 34, 3) + 2 * n1(W, 9, 4)
    xv = np.arange(W, dtype=np.float32)
    ys -= 7 * bump((xv - 150) / 16)                     # the river mouth
    ys += 6 * bump((xv - 298) / 30)                     # the volcano's headland
    ys -= 8 * bump((xv - 60) / 12)                      # a cove below the karst
    xe = 339 + 6 * n1(H, 34, 5) + 2 * n1(H, 9, 6)
    xe -= 10 * bump((yv - 140) / 8)                     # the canyon's mouth
    # the coast lines, bent in two dimensions so they make real bays and headlands rather than wiggles
    cwx = 9 * n2(34, 71) + 3.5 * n2(11, 72) + 1.2 * n2(4, 73)
    cwy = 9 * n2(34, 74) + 3.5 * n2(11, 75) + 1.2 * n2(4, 76)
    Xc, Yc = XX + cwx, YY + cwy
    xw_c = np.interp(np.clip(Yc, 0, H - 1), yv, xw)
    ys_c = np.interp(np.clip(Xc, 0, W - 1), xv, ys)
    xe_c = np.interp(np.clip(Yc, 0, H - 1), yv, xe)
    land = (Xc > xw_c) & (Yc < ys_c) & (Xc < xe_c)
    # keep the coastal sites on land, the stones' island apart
    for (cx, cy, rx, ry) in ((29, 106, 7, 5), (329, 187, 9, 6), (168, 188, 12, 6), (50, 126, 9, 9)):
        land |= ellipse(cx, cy, rx, ry, 0.15, int(cx) + 3)
    land &= ~(ellipse(11, 157, 13, 10) & ~ellipse(11, 157, 7.5, 6))
    # islets off the west and east coasts
    for i, (cx, cy, rx, ry) in enumerate(((9, 68, 3, 2.2), (5, 94, 4, 3), (16, 121, 2.2, 1.8), (345, 182, 3.5, 2.5),
                                          (351, 34, 2.5, 4), (338, 160, 2, 1.6), (230, 194, 3, 1.8))):
        land |= ellipse(cx, cy, rx, ry, 0.2, 80 + i)
    stones_isle = ellipse(11, 157, 7, 5.5, 0.15, 21)
    palm_isle = ellipse(236, 206, 5, 3.5, 0.15, 22)
    east_isle = ellipse(350, 96, 4, 6, 0.15, 23)
    land |= stones_isle | palm_isle | east_isle
    # sea that the warp cut off from the ocean becomes land (inland water is placed on purpose, as lakes)
    ocean = ~land & ((XX == 0) | (XX == W - 1) | (YY == H - 1))
    while True:
        nxt = grow(ocean, 1) & ~land
        if (nxt == ocean).all():
            break
        ocean = nxt
    land = ~ocean
    sea = ~land
    dsea = dist_to(sea, 40)

    # ------------------------------------------------------------ regions (biomes), with wandering borders
    wx = 17 * n2(64, 11) + 5 * n2(15, 13) + 2.5 * n2(6, 15)
    wy = 17 * n2(64, 12) + 5 * n2(15, 14) + 2.5 * n2(6, 16)
    X, Y = XX + wx, YY + wy
    reg = np.zeros((H, W), np.uint8)                    # 0 temperate
    reg[(X < CLIMB_X + 2) & (Y < 64)] = 4               # snow highlands
    reg[(X > 244) & (Y < 58)] = 8                       # the rock range east of the climb
    # the desert's west edge meanders more than the other borders: bays of sand and tongues of grass, so the
    # escarpment never runs straight north-south for long (an east- or west-facing step is a straight cut)
    dwarp = 9 * n2(26, 17) + 4 * n2(9, 18) - 3
    desert = (X + dwarp > 252) & (Y > 52) & (Y < 156)
    reg[desert] = 1
    volc = np.hypot(X - 298, (Y - 176) * 1.15) < 36
    reg[(X > 236) & (Y >= 140) & ~volc] = 6             # wasteland
    reg[volc] = 3
    reg[np.hypot((X - 152) / 30, (Y - 190) / 11) < 1] = 5   # the delta's swamp
    reg[(X < 70) & (Y > 52) & (Y < 112)] = 2            # chalk coast
    reg[stones_isle] = 2
    reg[:, CLIMB_X:CLIMB_X + 136][:102] = 7             # the climb keeps its own styles

    # ------------------------------------------------------------ levels
    lev = np.zeros((H, W), np.float32)
    lev[land] = 1
    lev[land & (dsea <= 4 + 3 * (n2(20, 31) > 0))] = 0  # coastal lowland and beaches
    # farmland uplands north of the valley and low hills
    up = (Y > 98) & (Y < 122) & (X > 118) & (X < 245) & (n2(30, 32) > -0.1)
    lev[up & land] = 2
    for (cx, cy, rx, ry, k) in ((132, 118, 6, 4, 3), (193, 122, 5, 3.5, 3), (102, 132, 9, 6, 2), (238, 120, 7, 5, 2)):
        lev[ellipse(cx, cy, rx, ry, 0.2, int(cx))] = k
    # the capital's plateau, and the castle's crag on it
    lev[ellipse(222, 152, 15, 10, 0.12, 41)] = 3
    lev[ellipse(222, 147, 6.5, 4.5, 0.08, 42)] = 5
    # snow highlands: terraces stepping down to the south and the sea, two levels a step
    hd = np.hypot(np.maximum(0, X - 104) * 0.0 + np.maximum(0, 42 - X) * 0.9, np.maximum(0, Y - 26))
    hi = np.clip(16 - 2 * np.floor((hd + 3 * n2(14, 43)) / 7), 0, 16)    # as high as the climb's top
    m = reg == 4
    lev[m] = np.maximum(lev[m], hi[m])
    # chalk sea cliffs on the north-west coast
    m = (reg == 2) & land & ~stones_isle
    lev[m] = np.maximum(lev[m], np.clip(5 - np.floor((X[m] - 40) / 9), 3, 5))
    lev[stones_isle] = 4
    # the rock range east of the climb: high by the climb, falling east and south
    rd = np.maximum(0, X - 250) * 0.10 + np.maximum(0, Y - 18) * 0.28
    rr = np.clip(16 - np.floor(rd + 1.5 * n2(12, 44)), 2, 18)
    m = reg == 8
    lev[m] = rr[m]
    for (cx, cy, k) in ((268, 8, 19), (300, 14, 17), (322, 6, 16)):
        lev[ellipse(cx, cy, 5, 4, 0.25, cx)] = k
    # the desert: a plateau with a rim, mesas and buttes
    m = reg == 1
    lev[m] = 2
    for i, (cx, cy, rx, ry, k) in enumerate(((272, 82, 9, 6, 5), (318, 66, 7, 5, 6), (300, 128, 6, 4, 4),
                                               (330, 112, 4, 7, 5), (281, 146, 7, 3, 3), (258, 120, 3, 3, 4),
                                               (312, 92, 2.5, 2.5, 6), (292, 60, 2, 2, 5), (339, 74, 3, 2, 4))):
        mm = ellipse(cx, cy, rx, ry, 0.22, 50 + i) & m
        lev[mm] = k
        lev[ellipse(cx, cy, rx * 0.55, ry * 0.55, 0.3, 60 + i) & mm] = k + 2   # a cap rock on the bigger ones
    lev[ellipse(318, 66, 3, 2.2, 0.2, 69)] = 9          # the record's mesa: only the airship gets up there
    # the crater: a ring and a bowl
    ring = ellipse(323, 146, 7, 5.5) & ~ellipse(323, 146, 4.6, 3.6)
    lev[ring] = 3
    lev[ellipse(323, 146, 4.6, 3.6)] = 1
    # the Chankillo ridge
    lev[(np.abs(X - 266) < 1.6) & (Y > 92) & (Y < 124)] = 4
    # the volcano: rough terraces round a crater
    vr = np.hypot(XX - 298, (YY - 176) * 1.15) + 2.5 * n2(8, 45)
    cone = np.clip(11 - np.floor(vr / 3.2), 0, 11)
    m = reg == 3
    lev[m] = np.maximum(lev[m], cone[m])
    crater = np.hypot(XX - 298, (YY - 176) * 1.15) < 3.2
    lev[crater] = 9
    # wasteland: low benches
    m = reg == 6
    lev[m] = np.maximum(lev[m], 1 + (n2(16, 46)[m] > 0.25))
    # the karst in the south-west, with its sinkhole
    karst = ellipse(44, 176, 16, 11, 0.18, 47) & land
    lev[karst] = 3
    lev[ellipse(44, 176, 7.5, 5.5, 0.08, 48)] = 1
    # the forest hills
    for (cx, cy, rx, ry, k) in ((86, 160, 10, 6, 2), (60, 150, 7, 4, 3), (100, 182, 6, 4, 2)):
        lev[ellipse(cx, cy, rx, ry, 0.2, cx + 7)] = np.maximum(lev[ellipse(cx, cy, rx, ry, 0.2, cx + 7)], k)
    lev[ellipse(62, 149, 3.5, 2.5, 0.1, 71)] = 5        # the caracol's hill

    lev = np.where(land, lev, 0).astype(np.int16)
    return dict(lev=lev, reg=reg, land=land, sea=sea, dsea=dsea, crater=crater, karst=karst)


def chars(lev):
    return "\n".join("".join("0123456789abcdefghijklmnopqrstu"[v] for v in row) for row in lev)


if __name__ == "__main__":
    from PIL import Image
    w = build()
    lev, reg = w["lev"], w["reg"]
    pal = np.array([(150, 200, 130), (230, 210, 160), (220, 220, 210), (200, 150, 150), (235, 240, 250),
                    (160, 180, 140), (210, 190, 170), (170, 170, 200), (180, 170, 190)], np.float32)
    img = pal[reg] * (0.55 + 0.45 * np.clip(lev / 20, 0, 1))[..., None]
    img[w["sea"]] = (120, 160, 220)
    Image.fromarray(img.astype(np.uint8)).resize((W * 3, H * 3), Image.NEAREST).save("../out/world/terrain_map.png")
    print("max level", lev.max())
