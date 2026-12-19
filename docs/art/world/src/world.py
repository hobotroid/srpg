"""world: the 20 x 20 screen world on terra. world_terrain gives the land's shape; this adds the climb (climb2) in
the middle of the north, rivers and lakes, eight towns from the town kit, the landmarks, roads with stairs and
bridges, and the plants of each region. python -I world.py [--plan]  (writes ../out/world/)."""
import sys

sys.path.insert(0, ".")
import heapq
import os
import pickle
import subprocess
import time

import numpy as np
from PIL import Image

import flora as FL
import ground  # noqa: F401  (registers the extra ground textures)
import landmarks as LM
import mtn
import ow
import sprite
import terra
import town
import world_terrain as WT
from ow import h
from world_terrain import H, W, XX, YY, ellipse, grow, n1, n2

T = 48
OUT = "../out/world"
os.makedirs(OUT, exist_ok=True)
t0 = time.time()
w = WT.build()
lev = w["lev"].astype(np.int16).copy()
reg = w["reg"].copy()
land, sea = w["land"].copy(), w["sea"].copy()
site = np.zeros((H, W), bool)               # towns and landmarks: no plants, no corner cutting
keep = np.zeros((H, W), bool)
calm = np.zeros((H, W), np.float32)
objs = []                                   # (sprite, world x px, world y px, level or None)
scr_objs = []                               # (sprite, screen x, screen y, depth)
passages = []
water = np.zeros((H, W), bool)
lava = np.zeros((H, W), bool)
ice = np.zeros((H, W), bool)

# ================================================================ the climb
with open("../out/climb2/climb2.pkl", "rb") as f:
    C = pickle.load(f)
CX, CR = WT.CLIMB_X, 80                     # the climb: columns 110-245, world rows 0-79
CW = C.lev.shape[1]
lev[:CR, CX:CX + CW] = C.lev[:CR]
reg[:CR, CX:CX + CW] = 7
land[:CR, CX:CX + CW] = True
sea[:CR, CX:CX + CW] = False
def seam(side, outer, seed, band=16):
    """Blend the climb's edge into the land beside it. Across a band of columns each column's level profile (north
    to south) morphs from the climb's edge column to the outer column by moving the row where each level ends, so
    the terraces meet on diagonals and their walls face south, where the oblique view draws them. (Blending level
    by level along a row made east- and west-facing steps, which the oblique view draws as straight vertical cuts.)"""
    col = 0 if side < 0 else CW - 1
    x_edge = CX + col
    xo = x_edge + side * band
    Lc = lev[:CR, x_edge].astype(np.int32)
    Lo = lev[:CR, xo].astype(np.int32)
    K = int(max(Lc.max(), Lo.max()))
    ks = np.arange(1, K + 1)
    yc = (Lc[None, :] >= ks[:, None]).sum(1).astype(np.float32)      # rows at or above each level
    yo = (Lo[None, :] >= ks[:, None]).sum(1).astype(np.float32)
    rows = np.arange(CR)[:, None]
    wob = 3.5 * n2(10, seed) + 1.5 * n2(4, seed + 1)
    for d in range(1, band):
        x = x_edge + side * d
        w = d / band
        w = w * w * (3 - 2 * w)
        yw = (1 - w) * yc + w * yo + 1.6 * (np.array([h(seed, int(k), x) for k in ks]) - 0.5) * 2 * (w * (1 - w) * 4)
        yw = np.minimum.accumulate(yw)                                 # higher levels never reach further south
        lev[:CR, x] = (rows < yw[None, :]).sum(1)
        reg[:CR, x] = np.where(w + 0.12 * wob[:CR, x] < 0.5, 7, outer)
    # and a little way into the climb, the outer rock shows on its last columns now and then
    for y in range(CR):
        for d in range(0, 4):
            x = x_edge - side * d
            if wob[y, x] > 1.5 + d:
                reg[y, x] = outer


seam(-1, 4, 81)
seam(1, 8, 83)
calm[:CR, CX:CX + CW] = C.calm[:CR]
keep[:CR, CX:CX + CW] = C.keep[:CR]
reg[CR:102, CX:CX + CW][reg[CR:102, CX:CX + CW] == 7] = 0
# the valley floor below the climb
yb = 102 + 5 * n1(W, 22, 83)
lev[(YY >= CR) & (YY < yb[None, :]) & (XX > 104 + 6 * n2(9, 85)) & (XX < 250 + 6 * n2(9, 86)) & land & (reg != 1)] = 0

# ================================================================ paths and strokes
def spline(pts, step=0.2):
    P = np.array(pts, float)
    P = np.vstack([P[0], P, P[-1]])
    out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        n = max(2, int(np.hypot(*(p2 - p1)) / step))
        for s in np.linspace(0, 1, n, endpoint=False):
            out.append(0.5 * (2 * p1 + (-p0 + p2) * s + (2 * p0 - 5 * p1 + 4 * p2 - p3) * s * s +
                              (-p0 + 3 * p1 - 3 * p2 + p3) * s ** 3))
    out.append(P[-2])
    return np.array(out)


def stroke(path, r):
    m = np.zeros((H, W), bool)
    for i, (x, y) in enumerate(path):
        R = r(i / max(len(path) - 1, 1)) if callable(r) else r
        x0, x1 = max(int(x - R - 1), 0), min(int(x + R + 2), W)
        y0, y1 = max(int(y - R - 1), 0), min(int(y + R + 2), H)
        if x1 <= x0 or y1 <= y0:
            continue
        ys, xs = np.mgrid[y0:y1, x0:x1]
        m[ys, xs] |= (xs + 0.5 - x) ** 2 + (ys + 0.5 - y) ** 2 <= R * R
    return m


def carve(path, r, bank=1.0, floor=None):
    """Let a river run downhill: along its path the ground under it and its banks drops to the lowest level met
    so far (to `floor`, if given)."""
    run = 99
    for i, (x, y) in enumerate(path):
        cx, cy = int(np.clip(x, 0, W - 1)), int(np.clip(y, 0, H - 1))
        run = min(run, int(lev[cy, cx])) if floor is None else floor
        R = (r(i / max(len(path) - 1, 1)) if callable(r) else r) + bank
        x0, x1 = max(int(x - R - 1), 0), min(int(x + R + 2), W)
        y0, y1 = max(int(y - R - 1), 0), min(int(y + R + 2), H)
        ys, xs = np.mgrid[y0:y1, x0:x1]
        m = ((xs + 0.5 - x) ** 2 + (ys + 0.5 - y) ** 2 <= R * R) & ~((reg[ys, xs] == 7) & (ys < CR))
        sub = lev[y0:y1, x0:x1]
        sub[m] = np.minimum(sub[m], run)


# ================================================================ rivers, lakes, the canyon, lava
main = spline([(196.0, 79.5), (195.6, 86), (193, 94), (188, 103), (180, 112), (171, 120), (163, 128),
               (157, 137), (153, 146), (149, 156), (148, 166), (150, 176), (151, 185), (148, 195), (146, 206)])
trib = spline([(61, 27), (62, 37), (66, 48), (72, 60), (80, 72), (91, 83), (105, 94), (122, 105), (139, 114),
               (155, 122), (166, 126)])
canyon = spline([(301, 46), (298, 58), (300, 72), (308, 88), (318, 103), (328, 117), (335, 130), (342, 139),
                 (352, 143)])
delta_w = spline([(150, 181), (143, 189), (137, 197), (132, 207)])
delta_e = spline([(151, 186), (159, 194), (165, 204)])
lakes = dict(mirror=ellipse(153, 146, 7, 4.5, 0.12, 91), frozen=ellipse(60, 24, 9, 4.5, 0.12, 92),
             oasis=ellipse(287, 113, 3.2, 2.2, 0.1, 93))
carve(main, 2.0)
carve(trib, 1.3)
for p in (delta_w, delta_e):
    carve(p, 1.3, floor=0)
canyon_cut = stroke(canyon, lambda s: 3.4 + 1.2 * np.sin(s * 9)) & land
lev[canyon_cut] = 0
lev[lakes["mirror"]] = 0
water |= stroke(main, lambda s: 2.0 + 0.8 * s) | stroke(trib, 1.2) | stroke(delta_w, 1.3) | stroke(delta_e, 1.1)
water |= stroke(canyon, 1.3) | lakes["mirror"] | lakes["oasis"]
ice |= lakes["frozen"]
lev[lakes["frozen"]] = lev[60 - 1, 24 - 1] if False else int(np.median(lev[lakes["frozen"]]))
crater = w["crater"]
lava |= crater
def wander(pts, amp, seed):
    """Control points pushed about a little (not the ends), so a flow bends."""
    out = [pts[0]]
    for i, (x, y) in enumerate(pts[1:-1]):
        out.append((x + amp * (h(seed, i, 0) - 0.5) * 2, y + amp * (h(seed, i, 1) - 0.5) * 2))
    return out + [pts[-1]]


lava_paths = [spline(wander([(298, 179), (298.5, 183), (300, 187), (301, 191), (303, 195), (305, 199), (307, 205)], 1.6, 501)),
              spline(wander([(302, 177), (306, 179), (310, 181), (314, 184), (319, 186), (324, 190), (328, 194), (333, 199)], 1.6, 502)),
              spline(wander([(294, 178), (291, 181), (289, 185), (286, 188), (285, 192), (283, 197)], 1.6, 503))]
for p in lava_paths:
    lava |= stroke(p, lambda s: 0.75 + 0.35 * s)
lava &= land

# ================================================================ sites: flatten, reserve, keep
_nsite = [0]


def flatten(x0, y0, w_, h_, k, margin=3, keep_sea=False):
    _nsite[0] += 1
    cx, cy = x0 + w_ / 2, y0 + h_ / 2
    q = (np.abs(XX + 0.5 - cx) / (w_ / 2 + margin)) ** 4 + (np.abs(YY + 0.5 - cy) / (h_ / 2 + margin)) ** 4
    blob = (q <= 1 + 0.35 * n2(6, 900 + _nsite[0])) & (land | (XX < 0)) & ~water
    lev[blob] = k
    r = np.zeros((H, W), bool)
    r[y0:y0 + h_, x0:x0 + w_] = True
    if keep_sea:
        r &= land
    lev[r] = k
    site[r] = True
    keep[y0 - 1:y0 + h_ + 1, x0 - 1:x0 + w_ + 1] = True
    land[r] = True
    sea[r] = False


TOWNS = [
    dict(name="Lumen", style="farm", rect=(146, 88, 30, 17), k=0, pave="dirt", plaza="well"),
    dict(name="Cosmopolis", style="castle", rect=(205, 141, 34, 21), k=3, pave="cobble", plaza="fountain"),
    dict(name="Halcyon", style="port", rect=(38, 114, 26, 22), k=0, pave="cobble", plaza="statue", keep_sea=True),
    dict(name="Sabaa", style="desert", rect=(274, 104, 26, 17), k=2, pave="flags", plaza="well"),
    dict(name="Hoarfrost", style="snow", rect=(70, 20, 24, 13), k=16, pave="pebbles", plaza="well"),
    dict(name="Elmwood", style="farm", rect=(72, 172, 22, 13), k=1, pave="dirt", plaza="statue"),
    dict(name="Cinder", style="mine", rect=(244, 155, 24, 14), k=1, pave="dirt", plaza="well"),
    dict(name="Mire", style="swamp", rect=(156, 180, 22, 14), k=0, pave="mud", plaza="lantern"),
]
for tw in TOWNS:
    flatten(*tw["rect"], tw["k"], keep_sea=tw.get("keep_sea", False))
# the castle's crag inside the capital
crag = ellipse(222, 146.5, 7, 4.2, 0.0)
lev[crag] = 5
LANDSITES = dict(library=(55, 105, 11, 8, 0), lighthouse=(27, 104, 6, 5, 4), library_ruin=(36, 146, 10, 6, 1), caracol=(58, 146, 9, 7, 5),
                 world_tree=(94, 166, 8, 6, 1), record=(316, 64, 5, 4, 9), rocket=(326, 184, 7, 6, 1),
                 crater=(320, 144, 7, 5, None), vla=(272, 95, 35, 6, 2), stones=(6, 153, 10, 8, 4),
                 obelisk=(197, 128, 4, 3, None), ruin_tower=(250, 142, 5, 4, 1), ruin_tower2=(24, 60, 5, 4, None),
                 windmill1=(130, 116, 4, 3, 3), windmill2=(191, 120, 4, 3, 3), windmill3=(236, 118, 4, 3, 2),
                 wreck=(318, 96, 5, 3, 2), dish=(36, 168, 16, 12, None), mine=(268, 152, 9, 8, 1))
for name, (x0, y0, w_, h_, k) in LANDSITES.items():
    if k is None:
        site[y0:y0 + h_, x0:x0 + w_] = True
        keep[y0:y0 + h_, x0:x0 + w_] = True
    else:
        flatten(x0, y0, w_, h_, k, margin=2)
# the oasis pool sits in Sabaa; the Chankillo ridge stays as it is
water |= lakes["oasis"]
lev[lakes["oasis"]] = 2
ry_ = np.clip((YY - 91) / 34, 0, 1)
ridge = (np.abs(XX - 266 + 0.5 * n2(9, 232)) <= 1 + 1.2 * np.sqrt(np.sin(np.pi * ry_)) * (0.5 + 0.5 * (n2(7, 231) > -0.2))) \
    & (YY >= 91) & (YY < 126) & land
lev[ridge] = 4
site[(np.abs(XX - 266) <= 1) & (YY >= 92) & (YY < 124)] = True
keep[(np.abs(XX - 266) <= 2) & (YY >= 91) & (YY < 125)] = True
water &= ~(crater)
lava &= ~site
sea = ~land
water_all = water | sea

# the chalk coast's cliffs stay chalk a little way inland, so one cliff doesn't change rock halfway along
near2 = WT.dist_to(reg == 2, 16) <= 10
reg[(reg == 0) & near2 & (lev >= 2) & (XX < 90 + 6 * n2(12, 241))] = 2

# ================================================================ styles
def by_level(*bands):
    out = []
    for name, top in bands:
        out += [name] * (top + 1 - len(out))
    return out + [bands[-1][0]] * 4


MOUNTAIN = by_level(("earth", 3), ("grassrock", 11), ("rock", 14), ("snow", 24))
STYLES = {0: MOUNTAIN,
          1: by_level(("mesa", 24)),
          2: by_level(("earth", 0), ("chalk", 24)),
          3: by_level(("volc", 24)),
          4: MOUNTAIN,
          5: by_level(("earth", 24)),
          6: by_level(("sandstone", 24)),
          7: list(C.styles[0]) + [C.styles[0][-1]] * 4,
          8: MOUNTAIN}

# ================================================================ towns
TOWN_FN = dict(house=town.house, inn=town.inn, item_shop=town.item_shop, weapon_shop=town.weapon_shop,
               armor_shop=town.armor_shop, magic_shop=town.magic_shop, tavern=town.tavern, church=town.church,
               elder_house=town.elder_house, barn=town.barn, smith=town.smith, library=town.library,
               warehouse=town.warehouse, temple=town.temple)
PLAN = {
    "farm": ["inn", "item_shop", "church", "elder_house", "barn", "smith", "tavern", "house", "house", "house",
             "house", "barn", "house", "house", "house", "house"],
    "castle": ["inn", "item_shop", "weapon_shop", "armor_shop", "magic_shop", "tavern", "church", "library",
               "house", "house", "house", "house", "house", "house", "house", "house", "house"],
    "port": ["inn", "item_shop", "tavern", "warehouse", "church", "smith", "warehouse", "house", "house", "house",
             "house", "house", "house"],
    "desert": ["inn", "item_shop", "temple", "smith", "tavern", "magic_shop", "house", "house", "house", "house",
               "house", "house"],
    "snow": ["inn", "item_shop", "church", "elder_house", "smith", "house", "house", "house", "house", "house"],
    "mine": ["inn", "item_shop", "smith", "tavern", "warehouse", "house", "house", "house", "house", "house"],
    "swamp": ["inn", "item_shop", "church", "house", "house", "house", "house", "house"],
}
roads_vertex = {}                           # (vy, vx) -> (terrain, level)
town_gates = {}


def build_town(tw):
    x0, y0, tw_, th_ = tw["rect"]
    k, style = tw["k"], tw["style"]
    pave = tw["pave"]
    xm = x0 + tw_ // 2
    streets = list(range(y0 + 5, y0 + th_ - 1, 7))
    if not streets or streets[-1] < y0 + th_ - 4:
        streets.append(y0 + th_ - 2)
    tw["streets"] = streets
    reserved = ~land
    if tw["name"] == "Cosmopolis":
        reserved |= grow(crag, 1)
    # streets: an east-west street under each row of houses, the main street north from the south gate
    street = np.zeros((H, W), bool)
    for s in streets:
        street[s, x0:x0 + tw_] = True
    street[y0:y0 + th_, xm - 1:xm + 1] = True
    py = streets[len(streets) // 2] if len(streets) > 1 else streets[0]
    plaza = np.zeros((H, W), bool)
    plaza[py - 3:py + 2, xm - 5:xm + 5] = True
    plaza &= ~reserved
    street &= ~reserved
    ground_name = {"dirt": "dirt", "cobble": "cobble", "flags": "flags", "pebbles": "pebbles", "mud": "mud"}[pave]
    paints.append((ground_name, street | plaza, [k], 0.0))
    if pave in ("cobble", "flags"):
        paints.append(("flags", plaza, [k], 0.0))
    # buildings along the north side of each street, the plan's order from the south gate inward
    plan = list(PLAN[style])
    order = sorted(streets, reverse=True)
    v = 0
    for s in order:
        x = x0 + 1
        while x < x0 + tw_ - 2 and plan:
            kind = plan[0]
            fn = TOWN_FN[kind]
            if kind == "house":
                sp = fn(style, v, ("small", "medium", "large")[int(h(700, x, s) * 3)])
            else:
                sp = fn(style, v % 2)
            fw, fd = sp.foot
            cells = np.zeros((H, W), bool)
            cells[s - fd:s, x:x + fw] = True
            gap = cells | grow(cells, 1) & False
            if x + fw > x0 + tw_ - 1 or (cells & (street | plaza | reserved)).any() or s - fd < y0:
                x += 1
                continue
            objs.append((sp, (x + fw / 2) * T, s * T - 1, k))
            site_b[s - fd:s, x:x + fw] = True
            plan.pop(0)
            v += 1
            # a prop or two in the gap
            gx = x + fw
            if gx < x0 + tw_ - 1 and not (street[s - 1, gx] or plaza[s - 1, gx] or reserved[s - 1, gx]):
                r = h(701, gx, s)
                prop = (town.lamp_post(style, v) if r < 0.3 else town.barrels(style, v) if r < 0.5 else
                        town.crates(style, v) if r < 0.65 else town.bench(style, v) if r < 0.8 else None)
                if prop is not None:
                    objs.append((prop, gx * T + 24, s * T - 4, k))
            x += fw + 1 + int(h(702, x, s) * 2)
    # the plaza's centrepiece, stalls, lamps; the signpost and lamps at the gate
    piece = dict(well=town.well, fountain=town.fountain, statue=town.statue,
                 lantern=lambda st, v: town.lantern_post(st, v))[tw["plaza"]](style, 0)
    objs.append((piece, xm * T, (py) * T, k))
    for i, dx in enumerate((-4, 4)):
        objs.append((town.market_stall(style, i) if style != "desert" else town.bazaar_stall(style, i),
                     (xm + dx) * T, (py - 1) * T, k))
    objs.append((town.notice_board(style, 0), (xm + 3) * T, (py + 1) * T + 40, k))
    gy = y0 + th_
    objs.append((town.signpost(style, 0), (xm + 2) * T, gy * T - 6, k))
    for dx in (-2, 2):
        objs.append((town.lamp_post(style, dx > 0), (xm + dx) * T, (gy - 1) * T + 30, k))
    if style == "port":
        for i, s_ in enumerate(streets):
            idx = np.nonzero(land[s_, x0 - 14:x0 + tw_])[0]
            if not len(idx) or idx[0] == 0:
                continue
            xa = x0 - 14 + idx[0]
            L = 6 + (i % 2) * 3
            for j in range(1, L + 1):
                objs.append((town.pier("end_w" if j == L else "ew", "port", j), (xa - j) * T + 24, s_ * T + 47, 0))
            objs.append((town.sailboat("port", i) if i != 1 else town.rowboat("port", i), (xa - L + 2) * T, (s_ - 1) * T + 36, 0))
            objs.append((town.rowboat("port", i + 1), (xa - 3) * T + 10, (s_ + 1) * T + 40, 0))
            if land[s_ - 1, xa + 1] and not site_b[s_ - 1, xa + 1]:
                objs.append((town.nets("port", i), (xa + 1) * T + 24, (s_ - 1) * T + 40, 0))
            if land[s_ + 1, xa + 2]:
                objs.append((town.fish_rack("port", i), (xa + 2) * T + 24, (s_ + 1) * T + 40, 0))
    yard = np.zeros((H, W), bool)
    yard[y0:y0 + th_, x0:x0 + tw_] = True
    yard &= ~grow(street | plaza | reserved, 1) & ~grow(site_b, 1)
    ys_, xs_ = np.nonzero(yard)
    for x, y in zip(xs_, ys_):
        r = h(710, x, y)
        if r > 0.07:
            continue
        q = int(h(711, x, y) * 3)
        sp = dict(farm=lambda: FL.fruit_tree(q) if r < 0.03 else FL.broadleaf(q, 1, False) if r < 0.05 else FL.flowers(q),
                  castle=lambda: FL.cypress(q) if r < 0.03 else FL.broadleaf(q, 0, False),
                  port=lambda: FL.broadleaf(q, 1, False) if r < 0.04 else FL.bush(q, 0),
                  desert=lambda: FL.palm(q, 1) if r < 0.05 else FL.barrel_cactus(q),
                  snow=lambda: FL.pine(q, 1, True),
                  mine=lambda: FL.pine(q, 0, False) if r < 0.04 else FL.rubble(q, "rock"),
                  swamp=lambda: FL.cypress(q) if r < 0.04 else FL.reeds(q))[style]()
        objs.append((sp, (x + 0.5) * T + (h(712, x, y) - 0.5) * 16, (y + 0.7) * T, k))
    town_gates[tw["name"]] = dict(s=(xm, y0 + th_), n=(xm, y0 - 1), w=(x0 - 1, streets[-1]), e=(x0 + tw_, streets[-1]))
    return street, plaza


paints = []                                 # (terrain, cell mask, levels or None)
site_b = np.zeros((H, W), bool)             # building footprints
town_streets = np.zeros((H, W), bool)
for tw in TOWNS:
    st_, pl_ = build_town(tw)
    town_streets |= st_ | pl_

def capital_wall(tw):
    x0, y0, tw_, th_ = tw["rect"]
    k, xm = tw["k"], x0 + tw_ // 2
    xW, xE, yN, yS = x0 - 2, x0 + tw_ + 1, y0 - 2, y0 + th_ + 1
    gate_rows = {tw["streets"][-1]}
    on = lambda x, y: lev[y, x] == k and lev[y - 1, x] == k
    def piece(kind, x, y):
        objs.append((town.town_wall(kind, "castle", 0), x * T + 24, y * T + 47, k))
        site_b[y, x] = True
        keep[y - 1:y + 2, x - 1:x + 2] = True
    for x in range(xW, xE + 1):                       # the south front
        if xm - 1 <= x <= xm + 1:
            continue
        if on(x, yS):
            piece("tower" if x in (xW, xE, xm - 2, xm + 2) else "ew", x, yS)
    objs.append((town.town_wall("gate", "castle", 0), xm * T + 24, yS * T + 47, k))
    keep[yS - 1:yS + 2, xm - 2:xm + 3] = True
    for x in (xW, xE):                                # the side runs, open where the lowest street comes through
        for y in range(yN, yS):
            if y in gate_rows:
                continue
            if on(x, y):
                piece("tower" if y in (yN, min(gate_rows) - 1, max(gate_rows) + 1) else "ns", x, y)


capital_wall(TOWNS[1])
def fence_line(x0, y0, x1, y1, style="farm", fn=town.fence):
    for x in range(x0, x1 + 1):
        objs.append((fn("ew", style, 0), x * T + 24, y1 * T - 1, None))
    for y in range(y0, y1):
        objs.append((fn("ns", style, 0), x0 * T + 24, y * T + 47, None))
        objs.append((fn("ns", style, 0), x1 * T + 24, y * T + 47, None))


# ================================================================ landmarks
def place(sp, cx, cy, k=None, dy=0):
    objs.append((sp, cx * T, cy * T + dy, k))


place(LM.castle(), 222, 150, 5)
place(LM.orrery(), 230, 158, 3)
place(LM.lighthouse(), 30, 108, 4)
place(LM.library(), 60.5, 112, 0, dy=-2)
place(LM.library(ruined=True), 41, 151, 1)
place(LM.caracol(), 62, 152, 5)
place(LM.world_tree(), 98, 171, 1)
place(LM.golden_record(), 318, 67, 9)
place(LM.rocket(), 329, 189, 1)
place(LM.meteorite(), 323, 147, 1)
place(LM.obelisk(), 199, 130, None)
place(LM.ruined_tower(0), 252, 145, 1)
place(LM.ruined_tower(1), 27, 63, None)
place(LM.rocket_wreck(), 320, 98, 2)
for i, (x, y) in enumerate(((132, 118), (193, 122), (238, 120))):
    place(LM.windmill(i), x, y, int(lev[y, x]))
for i, x in enumerate(range(276, 306, 6)):            # the VLA along its railway
    place(LM.radio_dish(i % 3), x, 97, 2)
for x in range(272, 307):
    objs.append((LM.rail(0), x * T + 24, 99 * T + 47, 2))
for i, y in enumerate(range(94, 123, 2)):            # Chankillo: thirteen towers along the ridge
    if i < 13:
        place(LM.chankillo_tower(i), 266, y, 4, dy=24)
for i in range(12):                                   # the stone ring on its island
    a = i / 12 * 2 * np.pi
    place(LM.standing_stone(i), 11 + 3.6 * np.cos(a), 157 + 2.6 * np.sin(a), 4)
place(LM.trilithon(0), 11, 160, 4)
dish = LM.great_dish()
for part in ("bowl", "tower_n", "platform", "tower_w", "tower_e"):
    sp = dish[part]
    dx, dy = sp.extra["offset"]
    objs.append((sp, 44 * T + dx, 179 * T + dy, 1))
lev[ellipse(44, 174, 8.5, 6.5, 0.05)] = 1
site[ellipse(44, 174, 9, 7)] = True
for i, (x, y) in enumerate(((247, 150), (258, 141), (280, 150), (240, 160), (276, 140), (262, 133), (300, 150))):
    place(LM.hoodoo(i % 4), x, y, None)
for i, (x, y) in enumerate(((15, 72), (12, 88), (17, 99), (345, 64), (348, 116), (20, 184), (343, 168))):
    place(LM.sea_stack(i % 3), x, y, 0)
place(LM.smoke_plume(0), 298, 176, 9)
place(town.headframe("mine", 0), 273, 156, 1)
place(town.water_tower("mine", 0), 270, 155, 1)
for x in range(266, 277):
    objs.append((town.rail("mine", x, "ew"), x * T + 24, 158 * T + 47, 1))
place(town.ore_cart("mine", 0), 275.5, 159, 1)
place(town.ore_cart("mine", 1), 268.5, 159, 1)
place(town.crates("mine", 3), 276, 155, 1)

# ================================================================ roads
lev_road = lev.copy()
near_wall = np.zeros((H, W), bool)
for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
    near_wall |= np.roll(np.roll(lev, dy, 0), dx, 1) != lev
blocked = sea | site_b | (site & ~town_streets) | ((reg == 7) & (YY < CR)) | lava
for tw in TOWNS:
    x0, y0, tw_, th_ = tw["rect"]
    blocked[y0:y0 + th_, x0:x0 + tw_] = True
road = np.zeros((H, W), bool)
stairs = []


def step_cost(c, n):
    if blocked[n[1], n[0]]:
        return None
    d = int(lev[n[1], n[0]]) - int(lev[c[1], c[0]])
    wet = water_all[n[1], n[0]]
    base = 1.0 + (14 if wet else 0) + (1.5 if near_wall[n[1], n[0]] else 0) - (0.5 if road[n[1], n[0]] else 0)
    if d == 0:
        return base
    if c[0] != n[0] or abs(d) > 3:
        return None
    x = n[0]
    up_y = c[1] if (n[1] > c[1]) == (d < 0) else n[1]
    if lev[up_y, x - 1] != lev[up_y, x]:
        return None
    lo_y = up_y + 1 if lev[min(up_y + 1, H - 1), x] < lev[up_y, x] else up_y - 1
    if lev[lo_y, x - 1] != lev[lo_y, x]:
        return None
    return base + 22 + 8 * abs(d)


def route(a, b):
    best = {a: 0.0}
    prev = {}
    pq = [(0.0, 0.0, a)]
    while pq:
        f, g, c = heapq.heappop(pq)
        if c == b:
            break
        if g > best.get(c, 1e18):
            continue
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            n = (c[0] + dx, c[1] + dy)
            if not (1 <= n[0] < W - 1 and 1 <= n[1] < H - 1):
                continue
            sc = step_cost(c, n) if n != b else 1.0
            if sc is None:
                continue
            ng = g + sc
            if ng < best.get(n, 1e18):
                best[n] = ng
                prev[n] = c
                heapq.heappush(pq, (ng + abs(n[0] - b[0]) + abs(n[1] - b[1]), ng, n))
    if b not in prev:
        print("  no road", a, b)
        return []
    out = [b]
    while out[-1] != a:
        out.append(prev[out[-1]])
    return out[::-1]


G = town_gates
LINKS = [(G["Lumen"]["n"], (156, 81)), (G["Lumen"]["e"], G["Cosmopolis"]["w"]), (G["Lumen"]["w"], G["Halcyon"]["e"]),
         (G["Halcyon"]["s"], G["Elmwood"]["n"]), (G["Halcyon"]["n"], G["Hoarfrost"]["s"]),
         (G["Cosmopolis"]["e"], G["Sabaa"]["w"]), (G["Sabaa"]["s"], G["Cinder"]["n"]),
         (G["Cinder"]["w"], G["Cosmopolis"]["s"]), (G["Cosmopolis"]["s"], G["Mire"]["n"]),
         (G["Elmwood"]["e"], G["Mire"]["n"]), (G["Lumen"]["s"], (199, 131))]
road_paths = []
for a, b in LINKS:
    p = route(a, b)
    road_paths.append(p)
    for (x, y) in p:
        road[y, x] = True
    print(f"  road {a} -> {b}: {len(p)} cells")

# stairs on the south-facing walls the roads climb; bridges where they cross water
bridges = []
for p in road_paths:
    for c, n in zip(p, p[1:]):
        if c[0] == n[0] and lev[c[1], c[0]] != lev[n[1], n[0]]:
            up, lo = (c, n) if lev[c[1], c[0]] > lev[n[1], n[0]] else (n, c)
            if lo[1] == up[1] + 1:          # the upper cell is north: a face we see
                stairs.append((up[0], up[1], int(lev[up[1], up[0]]), int(lev[lo[1], lo[0]])))
    run = []
    for c in p + [None]:
        if c is not None and water_all[c[1], c[0]]:
            run.append(c)
        elif run:
            bridges.append(run)
            run = []
for (x, y, ka, kb) in set(stairs):
    st = STYLES[int(reg[y, x])][ka]
    passages.append(("stairs", (x - 1) * T, (y + 1 - ka) * T, (x + 1) * T, (y + 1 - kb) * T, st, None))
    calm[y - 1:y + 3, x - 2:x + 2] = 1
    keep[y - 1:y + 3, x - 2:x + 2] = True


def plank_bridge(n, ns):
    """A timber footbridge n tiles long, east-west or north-south, a little above the water."""
    Wd = mtn.WOOD
    if not ns:
        L = n * T + 24
        img = np.zeros((70, L, 4), np.uint8)
        img[22:52, :, :3] = Wd["fill"]
        for x in range(0, L, 8):
            img[22:52, x, :3] = Wd["dark"]
        img[52:58, :, :3] = Wd["dark"]
        img[22, :, :3] = Wd["line"]
        img[57, :, :3] = Wd["line"]
        for x in range(4, L, 24):
            img[8:22, x:x + 4, :3] = Wd["fill"]
            img[36:52, x:x + 4, :3] = Wd["fill"]
            img[58:68, x:x + 4, :3] = Wd["dark"]
        img[10:13, :, :3] = Wd["fill"]
        img[38:41, :, :3] = Wd["fill"]
        img[13, :, :3] = Wd["line"]
        img[41, :, :3] = Wd["line"]
        img[..., 3] = (img[..., :3].sum(-1) > 0) * 255
        return sprite.Sprite(img, L // 2, 57, foot=(n, 1), height=0, shadow="flat", name="bridge")
    Lh = n * T + 30
    img = np.zeros((Lh, 44, 4), np.uint8)
    img[:, 6:38, :3] = Wd["fill"]
    for y in range(0, Lh, 7):
        img[y, 6:38, :3] = Wd["dark"]
    img[:, 6, :3] = Wd["line"]
    img[:, 37, :3] = Wd["line"]
    for y in range(6, Lh, 24):
        img[y:y + 12, 2:6, :3] = Wd["fill"]
        img[y:y + 12, 38:42, :3] = Wd["fill"]
    img[:, 3, :3] = Wd["dark"]
    img[:, 40, :3] = Wd["dark"]
    img[..., 3] = (img[..., :3].sum(-1) > 0) * 255
    return sprite.Sprite(img, 22, Lh - 8, foot=(1, n), height=0, shadow="flat", name="bridge")


for run in bridges:
    xs = [c[0] for c in run]
    ys = [c[1] for c in run]
    k = int(min(lev[y, x] for x, y in run))
    if max(ys) - min(ys) >= max(xs) - min(xs):
        sp = plank_bridge(max(ys) - min(ys) + 2, True)
        objs.append((sp, xs[0] * T + 24, (max(ys) + 1) * T + 10, k))
    else:
        sp = plank_bridge(max(xs) - min(xs) + 2, False)
        objs.append((sp, (min(xs) + max(xs) + 1) / 2 * T, ys[0] * T + 42, k))
road_dry = road & ~water_all

# ================================================================ ground cover
dsea = WT.dist_to(sea, 30)
open_ = land & ~site & ~road & ~water & ~lava & ~ice
beach = land & (dsea <= 2) & (lev == 0) & ~np.isin(reg, (2, 3)) & ~site
paints += [("sand", beach, [0]), ("wetsand", beach & (dsea <= 1), [0])]
paints.append(("ash", land & (dsea <= 2) & (lev == 0) & (reg == 3), [0]))
meadow = open_ & (n2(13, 201) > 0.35) & np.isin(reg, (0, 2, 7, 8))
paints.append(("meadow", meadow, None))
fields = np.zeros((H, W), bool)
FIELD_KINDS = ("wheat", "crops", "plowed")
rng = np.random.default_rng(5)
for (fx0, fy0, fx1, fy1) in ((128, 92, 146, 112), (176, 90, 190, 112), (140, 106, 176, 124), (190, 132, 212, 142),
                             (236, 160, 246, 170), (60, 160, 72, 170)):
    y = fy0
    while y < fy1:
        hh = int(rng.integers(3, 6))
        x = fx0
        while x < fx1:
            ww = int(rng.integers(4, 9))
            cells = np.zeros((H, W), bool)
            cells[y:y + hh - 1, x:x + ww - 1] = True
            cells &= open_ & (lev == lev[min(y + 1, H - 1), min(x + 1, W - 1)])
            if cells.sum() > 6 and h(800, x, y) < 0.8:
                paints.append((FIELD_KINDS[int(h(801, x, y) * 3)], cells, None))
                fields |= cells
                if h(802, x, y) < 0.4:
                    fy = y + hh - 2
                    for fx in range(x, x + ww - 1):
                        if cells[fy, fx]:
                            kind = "gate" if fx == x + 2 else "ew"
                            objs.append((town.fence(kind, "farm", 0), fx * T + 24, fy * T + 47, int(lev[fy, fx])))
            x += ww
        y += hh
def opened(m):
    """No specks: a patch must hold a 3 x 3 block somewhere to stay (isolated cells read as stray squares)."""
    return grow(~grow(~m, 1), 1) & m


paints.append(("tundra", opened(open_ & (reg == 4) & (lev >= 4) & (lev <= 9) & (n2(11, 202) > -0.2)), None))
paints.append(("dunes", open_ & (reg == 1) & (lev == 2) & (XX > 296 + 10 * n2(22, 209)) & (n2(24, 203) > -0.5), [2]))
# the desert's edge: dry steppe on the green side, in tongues
steppe = open_ & (reg == 0) & (WT.dist_to(reg == 1, 12) <= 5 + 3.5 * n2(8, 210)) & (lev <= 3)
paints.append(("steppe", steppe, None))
paints.append(("pebbles", opened(open_ & (reg == 1) & (n2(9, 204) > 0.45)), None))
paints.append(("cracked", opened(open_ & (reg == 6) & (n2(12, 205) > -0.25)), None))
paints.append(("swamp", land & (reg == 5) & ~site_b, None))
paints.append(("mud", opened(open_ & (reg == 5) & (n2(7, 206) > 0.3)), None))
paints.append(("magma", open_ & (reg == 3) & (lev >= 7), None))
paints.append(("scree", opened(open_ & (reg == 8) & (n2(8, 207) > 0.4)), None))
paints.append(("rock", opened(open_ & (reg == 1) & (lev >= 4) & (n2(6, 208) > 0.55)), None))

# ================================================================ plants and stones
def jitter(seed, x, y, a=22):
    return (h(seed, x, y) - 0.5) * a, (h(seed + 1, x, y) - 0.5) * a


busy = site | site_b | grow(road, 1) | grow(water_all, 1) | lava | ice | fields | grow(town_streets, 1)
cover = open_ & ~busy
dens = (n2(16, 301) + 0.5 * n2(6, 302)) / 1.5
cells = []


def plant(mask, pick, seed, p):
    ys, xs = np.nonzero(mask)
    for x, y in zip(xs, ys):
        if h(seed, x, y) > p:
            continue
        sp = pick(x, y)
        if sp is None:
            continue
        jx, jy = jitter(seed + 2, x, y)
        cells.append((sp, (x + 0.5) * T + jx, (y + 0.5) * T + jy + 10, int(lev[y, x])))


temperate = cover & np.isin(reg, (0, 2, 8)) & (lev <= 6)
forest = temperate & ((dens > 0.28) | ((XX < 112 + 10 * n2(16, 701)) & (YY > 136 + 6 * n2(14, 702)) & (dens > -0.25)))
forest &= ~steppe
# autumn in soft patches: most trees turned in the middle of a patch, fewer towards its edge, the odd one anywhere
# (a hard threshold cut thin orange worms and rings where a patch met the forest's edge)
pa = np.clip((n2(36, 303) - 0.15) / 0.6, 0, 1) ** 1.5 * 0.85 + 0.03
autumn = terra.hash2(XX, YY, 305) < pa
plant(forest, lambda x, y: FL.broadleaf(int(h(310, x, y) * 3), 1 + (h(311, x, y) < 0.55), bool(autumn[y, x])), 309, 0.85)
plant(temperate & ~forest & ~steppe, lambda x, y: FL.broadleaf(int(h(312, x, y) * 3), int(h(313, x, y) * 3), bool(autumn[y, x]))
      if h(314, x, y) < 0.6 else FL.bush(int(h(315, x, y) * 4), int(h(316, x, y) * 2)), 317, 0.06)
plant(temperate & ~forest & ~steppe, lambda x, y: FL.flowers(int(h(318, x, y) * 4)), 319, 0.05)
# the steppe: shrubs, tumbleweed and the odd stunted tree
plant(steppe & cover, lambda x, y: FL.shrub(int(h(375, x, y) * 3)) if h(376, x, y) < 0.6 else
      FL.tumbleweed(int(h(377, x, y) * 2)) if h(376, x, y) < 0.8 else FL.broadleaf(int(h(378, x, y) * 3), 0, True), 379, 0.07)
pinezone = cover & ((reg == 4) | (reg == 8) | ((reg == 0) & (lev >= 7)))
pine_f = pinezone & (dens > 0.05) & (lev <= 13)
plant(pine_f, lambda x, y: FL.pine(int(h(320, x, y) * 6), int(h(321, x, y) < 0.6), lev[y, x] >= 8), 322, 0.8)
plant(pinezone & ~pine_f, lambda x, y: FL.pine(int(h(323, x, y) * 6), 0, lev[y, x] >= 8) if h(324, x, y) < 0.5 else
      (FL.snowy_rock(int(h(325, x, y) * 3)) if lev[y, x] >= 8 else FL.rubble(int(h(326, x, y) * 5), "rock")), 327, 0.07)
plant(cover & (reg == 4) & (lev >= 10), lambda x, y: FL.ice_spikes(int(h(328, x, y) * 3)) if h(329, x, y) < 0.3 else
      FL.frozen_tree(int(h(330, x, y) * 3)), 331, 0.03)
desert = cover & (reg == 1)
plant(desert, lambda x, y: [FL.saguaro, FL.barrel_cactus, FL.shrub, FL.desert_rock, FL.tumbleweed, FL.bones]
      [min(int(h(340, x, y) * 6.4), 5)](int(h(341, x, y) * 4)), 342, 0.05)
plant(cover & (reg == 6), lambda x, y: [FL.shrub, FL.desert_rock, FL.bones, FL.charred_tree, FL.ribs]
      [min(int(h(343, x, y) * 5.2), 4)](int(h(344, x, y) * 3)), 345, 0.045)
plant(cover & (reg == 3), lambda x, y: [FL.charred_tree, FL.volcanic_rock, FL.fumarole, FL.lava_rock]
      [int(h(346, x, y) * 4)](int(h(347, x, y) * 3)), 348, 0.06)
swampy = land & (reg == 5) & ~site_b & ~grow(road, 1) & ~site & ~grow(town_streets, 1)
plant(swampy & ~water, lambda x, y: FL.cypress(int(h(350, x, y) * 3)) if h(351, x, y) < 0.55 else
      FL.reeds(int(h(352, x, y) * 3)), 353, 0.3)
plant(swampy & water, lambda x, y: [FL.mangrove, FL.lilypads, FL.snag, FL.lilypads][int(h(354, x, y) * 4)]
      (int(h(355, x, y) * 3)), 356, 0.18)
coastal = land & (dsea <= 3) & (lev == 0) & ~busy
plant(coastal & np.isin(reg, (0, 5)) & (YY > 110 + 8 * n2(15, 730)), lambda x, y: FL.palm(int(h(360, x, y) * 4), int(h(361, x, y) * 2)), 362, 0.09)
plant(coastal, lambda x, y: [FL.beach_rock, FL.driftwood, FL.shells][int(h(363, x, y) * 3)](int(h(364, x, y) * 3)), 365, 0.05)
plant(cover & (reg == 2) & (lev >= 3), lambda x, y: FL.bush(int(h(366, x, y) * 4), 0), 367, 0.04)
oasis_ring = grow(lakes["oasis"], 2) & ~lakes["oasis"] & ~site_b
plant(oasis_ring, lambda x, y: FL.palm(int(h(368, x, y) * 4), 1), 369, 0.5)
plant(grow(water, 1) & ~water & cover & np.isin(reg, (0, 5)), lambda x, y: FL.reeds(int(h(370, x, y) * 3)), 371, 0.08)
plant(land & (reg == 0) & ~busy & grow(fields, 1) & ~fields, lambda x, y: FL.fruit_tree(int(h(372, x, y) * 3))
      if h(373, x, y) < 0.5 else FL.sunflowers(int(h(374, x, y) * 3)), 375, 0.12)
for (x, y) in ((136, 100), (183, 104), (160, 116)):
    place(FL.scarecrow(int(x) % 3), x, y, None)
plant(fields, lambda x, y: FL.pumpkins(int(h(376, x, y) * 3)), 377, 0.015)
plant(cover & (reg == 8) & (lev >= 8), lambda x, y: FL.rubble(int(h(378, x, y) * 5), "snow" if lev[y, x] >= 14 else "rock"), 379, 0.05)
plant(cover & np.isin(reg, (1, 6)) & near_wall, lambda x, y: FL.rubble(int(h(380, x, y) * 5), "mesa"), 381, 0.1)
plant(cover & (reg == 3) & near_wall, lambda x, y: FL.rubble(int(h(382, x, y) * 5), "volc"), 383, 0.1)
plant(land & (reg == 2) & (lev == 0) & ~busy & (dsea <= 4), lambda x, y: FL.beach_rock(int(h(384, x, y) * 3)), 385, 0.06)
place(FL.shipwreck(0), 36, 141, 0)
place(FL.snowman(1), 66, 33, None)

# ================================================================ assemble the map
t = terra.Terra(W, H)
t.lev = lev
t.region = reg
t.styles = STYLES
t.calm = calm
t.keep = keep
VW_, VH_ = W + 1, H + 1


def corners(m):
    v = np.zeros((VH_, VW_), bool)
    v[:-1, :-1] |= m
    v[1:, :-1] |= m
    v[:-1, 1:] |= m
    v[1:, 1:] |= m
    return v


# how much each ground's edge wanders (fields and streets keep straight edges)
WOBBLE = dict(steppe=0.45, sand=0.35, wetsand=0.35, ash=0.35, meadow=0.45, tundra=0.45, dunes=0.4, pebbles=0.45, cracked=0.45,
              swamp=0.35, mud=0.45, magma=0.4, scree=0.45, rock=0.4)
for name, m, lv_, *rest in paints:
    if not m.any():
        continue
    wob = rest[0] if rest else WOBBLE.get(name, 0.0)
    if lv_ is None:
        for k in np.unique(lev[m]):
            t.paint(name, corners(m & (lev == k)), levels=[int(k)], wobble=wob)
    else:
        t.paint(name, corners(m), levels=lv_, wobble=wob)
# the climb's own paints, moved into place
for name, vm, lvset, wob in C.paints:
    v = np.zeros((VH_, VW_), bool)
    v[:CR + 1, CX:CX + CW + 1] = vm[:CR + 1]
    t.paint(name, v, levels=None if lvset is None else sorted(lvset), wobble=wob)
# roads
for k in np.unique(lev[road_dry]):
    t.paint("dirt", corners(road_dry & (lev == k)), levels=[int(k)], wobble=0.12)
# water over everything: the sea (deep further out), rivers, lakes; ice; lava
def paint_levels(name, m, wob=0.0):
    """Paint on each level only the cells of that level, so water never spills onto a higher bank's rim (which
    would turn the bank's wall into a waterfall)."""
    for k in np.unique(lev[m]):
        t.paint(name, corners(m & (lev == k)), levels=[int(k)], wobble=wob)


paint_levels("water", water_all, 0.2)
paint_levels("deep", sea & (WT.dist_to(land, 12) >= 5), 0.45)
paint_levels("ice", ice, 0.3)
paint_levels("lava", lava, 0.45)
t.passages = [p for p in passages] + [(k_, x0 + CX * T, y0, x1 + CX * T, y1, st, a) for (k_, x0, y0, x1, y1, st, a)
                                       in C.passages]

# objects: the world's, checked against the ground they stand on, then the climb's
n_obj = len(objs)
allo = objs + cells
xs = np.array([o[1] for o in allo], float)
ys = np.array([o[2] for o in allo], float)
lv_at = t.level_at(xs, ys)
ok = np.ones(len(allo), bool)
for dx, dy in ((-12, 0), (12, 0), (0, 6)):
    ok &= t.level_at(xs + dx, ys + dy) == lv_at
kept = 0
for i, (o, good, k_at) in enumerate(zip(allo, ok, lv_at)):
    sp, x, y, k = o
    if i >= n_obj:                          # plants and stones: only on even ground, at the level they were meant for
        if k != k_at or not good:
            continue
    elif k is None:
        if not good:
            continue
        k = int(k_at)
    t.add(sp, x, y, level=k)
    kept += 1
for o in C.objects:
    sp, x, y, mode, depth = o
    if sp.name == "carl":
        continue
    if mode == "screen":
        sp.extra["upright"] = True                  # the stone bridge: no shadow, but sorted with the things round it
        t.add_screen(sp, x + CX * T, y, depth)
    else:
        t.add(sp, x + CX * T, y, level=mode)
for name, (cx, cy) in dict(lumen=(160, 100), climb=(156, 82), cosmo=(222, 160), sabaa=(287, 118)).items():
    t.add(sprite.carl(0), cx * T + 24, cy * T + 30)
print(f"objects: {kept} of {len(allo)} world + {len(C.objects)} climb; paints {len(t.paints)}; "
      f"passages {len(t.passages)}; {time.time() - t0:.0f}s")

with open(f"{OUT}/world.pkl", "wb") as f:
    pickle.dump(t, f, protocol=pickle.HIGHEST_PROTOCOL)
np.save(f"{OUT}/world_lev.npy", lev)

# a quick map: levels shaded by region, water, roads, sites
pal = np.array([(150, 200, 130), (230, 210, 160), (220, 220, 210), (200, 150, 150), (235, 240, 250),
                (160, 180, 140), (210, 190, 170), (170, 170, 200), (180, 170, 190)], np.float32)
img = pal[reg] * (0.5 + 0.5 * np.clip(lev / 20, 0, 1))[..., None]
img[water_all] = (120, 160, 220)
img[lava] = (240, 120, 60)
img[road] = (120, 90, 60)
img[site_b] = (90, 60, 90)
img[near_wall & land] *= 0.8
Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).resize((W * 3, H * 3), Image.NEAREST).save(f"{OUT}/plan.png")
if "--plan" in sys.argv:
    sys.exit()
subprocess.run([sys.executable, "-I", "render_terra.py", f"{OUT}/world.pkl", f"{OUT}/world_full.png", "0", "0",
                str(W * T), str(200 * T), "--chunk=1632", "--workers=8", "--small=8"], check=True)
