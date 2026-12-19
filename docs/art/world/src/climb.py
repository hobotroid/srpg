"""The 8 x 8 screen mountain climb (136 x 80 tiles), built from the mountain kit: a trail from the foothills up
earth banks, a tall rock wall with a ladder, a buttress split by a river gorge with a stone bridge, rock and snow
tiers, a cave through the mountain, and a summit with an observatory. The river runs from a summit lake down a
chain of waterfalls to the foothills."""
import heapq
import os
import sys
import time

sys.path.insert(0, ".")
import numpy as np
from PIL import Image

import ow
import mtn
import bridge
import climb_layout as CL
from mtn import MapSpec, T
from ow import h

W, H = CL.W, CL.H
lv = CL.build()
RIV, G0, G1, HW, KD, KF, RB, BX0 = CL.RIV, CL.G0, CL.G1, CL.HW, CL.KD, CL.KF, CL.RB, CL.BX0


def style(k):
    return "earth" if k <= 3 else "grassrock" if k <= 11 else "rock" if k <= 14 else "snow"


m = MapSpec(lv, {k: style(k) for k in range(1, lv.max() + 1)})
face = np.zeros((H, W), bool)
face[:-1] = lv[:-1] > lv[1:]


def stack(x, y):
    a = y
    while a > 0 and face[a - 1, x]:
        a -= 1
    b = y
    while b < H - 1 and face[b + 1, x]:
        b += 1
    return a, b


def cliff_at(x, k):
    """The rows of the cliff at column x whose top face is level k's, or None."""
    ys = np.nonzero(face[:, x] & (lv[:, x] == k))[0]
    if not len(ys):
        return None
    a, b = stack(x, ys[0])
    return (a, b) if a == ys[0] else None


NO_GO = set(range(G0 - 2, G1 + 3)) | set(range(RIV[0] - 2, RIV[-1] + 3))


def find_pass(x_want, k, width):
    """A column near x_want where a passage `width` wide can climb the cliff topped by level k."""
    for dx in sorted(range(-10, 11), key=lambda d: (abs(d), d)):
        x = x_want + dx
        cols = range(x, x + width)
        if any(c < 1 or c >= W - 1 or c in NO_GO for c in cols):
            continue
        rows = {cliff_at(c, k) for c in cols}
        if len(rows) != 1 or None in rows:
            continue
        a, b = rows.pop()
        if a < 1 or b > H - 2:
            continue
        if any(face[a - 1, c] or lv[a - 1, c] != k or face[b + 1, c] or lv[b + 1, c] != lv[b, c] - 1 for c in cols):
            continue
        if cliff_at(x - 1, k) != (a, b) or cliff_at(x + width, k) != (a, b):
            continue
        return x, a, b
    raise ValueError(f"no passage near {x_want} for level {k}")


passages = {}


def stairs(name, x_want, k, width=2):
    x, a, b = find_pass(x_want, k, width)
    m.stairs[a:b + 1, x:x + width] = True
    passages[name] = ("stairs", x, a, b, width)


def ladder(name, x_want, k):
    x, a, b = find_pass(x_want, k, 1)
    for y in range(a, b + 1):
        m.kinds[(x, y)] = ("ladder",)
    passages[name] = ("ladder", x, a, b, 1)


def cave(name, x_want, k):
    x, a, b = find_pass(x_want, k, 2)
    assert b - a >= 1
    for qx in (0, 1):
        for qy in (0, 1):
            m.kinds[(x + qx, b - 1 + qy)] = ("cave", qx, qy)
    passages[name] = ("cave", x, a, b, 2)


stairs("A", 46, 1)
stairs("B", 64, 2)
stairs("C", 34, 3)
ladder("D", 16, 7)
stairs("E", 38, 9)
stairs("F", 60, 11)
stairs("G", 96, 14)
stairs("H", 104, 16)
cave("in", 102, 18)
cave("out", 54, 21)
stairs("J", 44, 21)
cave("den", 118, 7)                     # a second cave, off the trail, in the east end of the big wall
for n, p in passages.items():
    print(n, p)

# ---------------------------------------------------------------- water
yy, xx = np.mgrid[0:H, 0:W]
summit = lv.max()
lake = ((((xx - 85.5) / 5.2) ** 2 + ((yy - 5.0) / 3.2) ** 2) <= 1) & (lv == summit) & ~face
river = np.zeros((H, W), bool)
river[6:, RIV[0]:RIV[-1] + 1] = True
water = lake | river
deck = np.zeros((H, W), bool)
deck[RB + 2:RB + 5, BX0:BX0 + 14] = True
wet = water & ~deck

# ---------------------------------------------------------------- walking, for laying the trail
obs_x, obs_y = 58, 7                    # the observatory's door: the bottom middle of its 6 x 6 tiles
walk = ~face.copy()
walk[obs_y - 5:obs_y + 1, obs_x - 3:obs_x + 3] = False
walk[obs_y, obs_x] = True
wl = lv.copy()
walk |= deck
wl[deck] = KD
passage = m.stairs.copy()
for (x, y), kd in m.kinds.items():
    if kd[0] == "ladder":
        passage[y, x] = True
edge = np.zeros((H, W), float)
for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
    nb = np.roll(np.roll(wl, dy, 0), dx, 1)
    edge += (nb != wl) | np.roll(np.roll(face, dy, 0), dx, 1)
edge = np.minimum(edge, 1) * 3


def grow(mask, n=1):
    out = mask.copy()
    for _ in range(n):
        g = out.copy()
        g[1:] |= out[:-1]
        g[:-1] |= out[1:]
        g[:, 1:] |= out[:, :-1]
        g[:, :-1] |= out[:, 1:]
        out = g
    return out


near_wet = grow(wet, 2)


def can_step(x, y, nx, ny):
    ta = walk[y, x] and not wet[y, x]
    tb = walk[ny, nx] and not wet[ny, nx]
    pa, pb = passage[y, x], passage[ny, nx]
    if ta and tb:
        return wl[y, x] == wl[ny, nx]
    if pa and pb:
        return True
    if ny == y:
        return False
    (ux, uy), (lx, ly) = ((x, y), (nx, ny)) if ny > y else ((nx, ny), (x, y))
    if passage[ly, lx] and not passage[uy, ux]:
        return walk[uy, ux] and wl[uy, ux] == lv[ly, lx]
    if passage[uy, ux] and not passage[ly, lx]:
        return walk[ly, lx] and not wet[ly, lx] and lv[ly, lx] == lv[uy, ux] - 1
    return False


def route(a, b):
    dirs = ((1, 0), (-1, 0), (0, 1), (0, -1))
    best = {(a[0], a[1], -1): 0}
    prev = {}
    pq = [(0, a[0], a[1], -1)]
    while pq:
        d, x, y, di = heapq.heappop(pq)
        if d > best.get((x, y, di), 1e18):
            continue
        if (x, y) == b:
            out = [(x, y)]
            st = (x, y, di)
            while st in prev:
                st = prev[st]
                out.append(st[:2])
            return out[::-1]
        for nd, (dx, dy) in enumerate(dirs):
            nx, ny = x + dx, y + dy
            if not (0 <= nx < W and 0 <= ny < H) or not can_step(x, y, nx, ny):
                continue
            c = 1 + (4 if di not in (-1, nd) else 0) + edge[ny, nx] + (2 if near_wet[ny, nx] else 0)
            if d + c < best.get((nx, ny, nd), 1e18):
                best[(nx, ny, nd)] = d + c
                prev[(nx, ny, nd)] = (x, y, di)
                heapq.heappush(pq, (d + c, nx, ny, nd))
    raise ValueError(f"no route {a} -> {b}")


def foot(n):
    kind, x, a, b, w = passages[n]
    return (x, b + 1)


def head(n):
    kind, x, a, b, w = passages[n]
    return (x, a - 1)


legs = [((46, H - 1), foot("A")), (head("A"), foot("B")), (head("B"), foot("C")), (head("C"), foot("D")),
        (head("D"), foot("E")), (head("E"), foot("F")), (head("F"), (74, RB + 3)), ((74, RB + 3), foot("G")), (head("G"), foot("H")),
        (head("H"), foot("in")), (foot("out"), foot("J")), (head("J"), (obs_x, obs_y + 1))]
trail = set()
for a, b in legs:
    trail.update(route(a, b))
trail_m = np.zeros((H, W), bool)
for (x, y) in trail:
    trail_m[y, x] = True
trail_m &= ~passage & ~face & ~deck
# the path itself runs along tile corners: each trail cell's top-right corner, so it is one tile wide and centred
# on the two-wide stairs and caves; it reaches up to each stair's top, flares to the ladder's cell, and meets the
# bridge's deck along its middle
vpath = np.zeros((H + 1, W + 1), bool)
vlev = np.zeros((H + 1, W + 1), int)


def vput(vy, vx, k):
    vpath[vy, vx] = True
    vlev[vy, vx] = k


for (x, y) in trail:
    if trail_m[y, x]:
        vput(y, x + 1, wl[y, x])
for n, (kind, x, a, b, w) in passages.items():
    if n == "den":
        continue
    if kind == "ladder":
        for (cy, k) in ((a - 1, lv[a - 1, x]), (b + 1, lv[b + 1, x])):
            for vy in (cy, cy + 1):
                for vx in (x, x + 1):
                    vput(vy, vx, k)
    elif kind == "stairs":
        vput(a, x + 1, lv[a - 1, x])
for vx in list(range(BX0 - 4, BX0 + 1)) + list(range(BX0 + 14, BX0 + 19)):
    for vy in (RB + 3, RB + 4):
        if not vpath[vy - 1:vy + 2, vx].any() or vx in (BX0, BX0 + 14):
            pass
        vput(vy, vx, KD)

# ---------------------------------------------------------------- ground cover
def blobs(seed, scale=7.0, thresh=0.55):
    gh, gw = int(H / scale) + 3, int(W / scale) + 3
    g = np.array([[h(seed, i, j) for j in range(gw)] for i in range(gh)])
    fy, fx = np.mgrid[0:H, 0:W] / scale
    i0, j0 = fy.astype(int), fx.astype(int)
    ty, tx = fy - i0, fx - j0
    ty, tx = ty * ty * (3 - 2 * ty), tx * tx * (3 - 2 * tx)
    v = (g[i0, j0] * (1 - tx) + g[i0, j0 + 1] * tx) * (1 - ty) + (g[i0 + 1, j0] * (1 - tx) + g[i0 + 1, j0 + 1] * tx) * ty
    return v > thresh


top = walk & ~deck & ~face
rimish = np.zeros((H, W), bool)
rimish[:-1] |= face[1:]                 # a row from a cliff's top
rimish[1:] |= face[:-1]                 # a row from a cliff's foot
sides = np.zeros((H, W), bool)
sides[:, 1:] |= lv[:, 1:] != lv[:, :-1]
sides[:, :-1] |= lv[:, :-1] != lv[:, 1:]
under_bridge = np.zeros((H, W), bool)
under_bridge[RB - 1:RB + 12, BX0 - 1:BX0 + 15] = True
gorge = np.zeros((H, W), bool)
gorge[HW:, G0:G1 + 1] = lv[HW:, G0:G1 + 1] <= KD
keep_clear = grow(trail_m, 2) | grow(wet, 2) | rimish | sides | grow(passage, 2) | under_bridge | gorge
cover = top & ~keep_clear
forest = cover & blobs(31, 8, 0.50) & (lv <= 7)
pines = cover & blobs(37, 7, 0.56) & (lv >= 8) & (lv <= 14)
snowp = cover & blobs(41, 6, 0.58) & (lv >= 15) & (lv <= 18)
meadow = top & ~grow(wet, 1) & ~trail_m & blobs(43, 5, 0.6) & (lv <= 3) & ~forest
scree = top & ~grow(wet, 1) & ~grow(trail_m, 1) & blobs(47, 4, 0.62) & (lv >= 12) & (lv <= 14)
summit_open = np.zeros((H, W), bool)
summit_open[0:12, 44:80] = True
crag = cover & blobs(53, 4, 0.70) & (lv >= 12) & (lv <= 14) & ~pines
crag_s = cover & blobs(59, 4, 0.72) & (lv >= 15) & ~snowp & ~summit_open
ice = top & ~grow(wet, 1) & ~grow(trail_m, 2) & blobs(61, 4, 0.72) & (lv >= 16)
ice &= ~summit_open
pebbles = (gorge & top) | (grow(wet, 1) & top & (lv >= 12))
pebbles &= ~wet
path_low = ("v", vpath & (vlev <= 11), vlev)
path_high = ("v", vpath & (vlev >= 12), vlev)
m.paint = [
    ("meadow", meadow),
    ("scree", scree),
    ("ice", ice),
    ("pebbles", pebbles),
    ("pebbles", path_high),
    ("dirt", path_low),
    ("forest", forest),
    ("pinewood", pines),
    ("snowpines", snowp),
    ("crag", crag),
    ("crag_snow", crag_s),
    ("water", wet),
]

# ---------------------------------------------------------------- things
taken = grow(trail_m, 1) | grow(wet, 1) | forest | pines | snowp | crag | crag_s | rimish | grow(passage, 1) | \
    under_bridge | gorge
taken[obs_y - 6:obs_y + 2, obs_x - 4:obs_x + 4] = True


def place(x, y, im, w=1, hgt=1):
    m.add(x, y, im)
    taken[max(y - hgt, 0):y + 2, max(x - w, 0):x + w + 1] = True


def ok(x, y, w=1):
    if not (2 <= x < W - 2 and 3 <= y < H - 1):
        return False
    box = (slice(y - 1, y + 1), slice(x - w, x + w + 1))
    return top[y, x] and not taken[box].any() and (lv[box] == lv[y, x]).all() and not face[box].any()


for i in range(1400):
    x = 2 + int(h(71, i, 1) * (W - 4))
    y = 3 + int(h(71, i, 2) * (H - 4))
    if not ok(x, y):
        continue
    k = lv[y, x]
    r = h(71, i, 3)
    if k <= 7 and r < 0.30:
        place(x, y, mtn.big_tree(i % 5), 1, 2)
    elif 8 <= k <= 14 and r < 0.30:
        place(x, y, mtn.big_pine(i % 5), 1, 2)
    elif k >= 15 and r < 0.22:
        place(x, y, mtn.big_pine(i % 5, True), 1, 2)
    elif r > 0.93:
        place(x, y, mtn.rock_big(i % 3, k >= 15), 1, 1)
    elif r > 0.86:
        place(x, y, mtn.boulder(i % 3))
m.add(obs_x, obs_y, mtn.observatory())
m.add(68, 3, mtn.cairn())
m.add(43, H - 3, mtn.signpost())
m.add(BX0 - 2, RB + 4, mtn.signpost())
m.add(BX0, RB, bridge.stone_bridge(2, wet=(0,)), z=(RB + 11) * T, anchor="topleft")

print("check:", m.check()[:8])
print(CL.chars(lv, {**{(x, y): "#" for (x, y) in trail if not deck[y, x]}}))
if "--plan" in sys.argv:
    sys.exit()
t0 = time.time()
img = m.render()
print("render", round(time.time() - t0, 1), "s", img.shape)

REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../../.."))  # the repo root
carl = np.array(Image.open(os.path.join(REPO, "assets/characters/carl.png")).convert("RGBA"))
fr = carl[:, 0:48]
spots = {"trailhead": (46, H - 4), "wall": (passages["D"][1], passages["D"][3] + 2), "bridge": (85, RB + 3),
         "summit": (obs_x + 3, obs_y + 2)}
for (cx, cy) in spots.values():
    a, b = cx * T, (cy + 1) * T - 52
    img[b:b + 48, a:a + 48] = ow.over(img[b:b + 48, a:a + 48], fr)
Image.fromarray(img, "RGBA").save("climb_full.png")
np.save("climb_lv.npy", lv)
print("saved")
