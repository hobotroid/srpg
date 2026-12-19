"""The 8 x 8 screen climb's ground: hand-placed cliff lines. Each tier is (its levels, [(from column, row)]):
the row is where the tier's lowest level ends (its cliff's foot is the row below); the tier's higher levels
stack one row further north each. A row of -1 means the tier isn't there."""
import numpy as np

W, H = 136, 80
# (levels, row at the west edge, the central cliff line, row at the east edge). The central lines are placed by
# hand; the flanks step down to the edges in four steps. A higher tier steps a column before the one below it,
# so every terrace stays connected and the cliffs' corners line up along the ridges.
TIERS = [
    ((1,), 63, [(71, 30), (73, 43), (71, 51), (72, 62), (73, 76), (72, 89), (71, 100)], 63),
    ((2,), 56, [(65, 31), (66, 38), (67, 54), (68, 62), (69, 70), (68, 80), (67, 93)], 56),
    ((3,), 49, [(60, 32), (61, 40), (62, 52), (63, 60), (64, 70), (64, 80), (63, 92)], 49),
    ((4, 5, 6, 7), 42, [(55, 33), (57, 40), (58, 52), (59, 60), (61, 72), (60, 92)], 43),
    ((8, 9), 33, [(48, 34), (50, 44), (51, 56), (52, 66), (54, 72), (53, 92)], 35),
    ((10, 11), 25, [(41, 35), (43, 44), (44, 56), (45, 66), (49, 72), (48, 92)], 27),
    ((12, 13, 14), 14, [(32, 36), (34, 44), (33, 66), (31, 72)], 15),
    ((15, 16), 3, [(23, 37), (25, 42), (26, 56), (25, 66), (24, 76)], 5),
    ((17, 18), -10, [(15, 38), (19, 48), (20, 60), (19, 72), (18, 80)], -8),
    ((19, 20, 21), -20, [(6, 39), (9, 42), (13, 50), (14, 62), (13, 76), (12, 92)], -20),
]
WEST = (6, 14, 22, 30)                  # the west flank's steps, for the lowest tier
EAST = (130, 122, 114, 106)             # the east flank's steps, for the lowest tier


def tier_rows(r, west, central, east):
    """Row per column for tier r (0 = the lowest)."""
    s = np.full(W, -100)
    c0 = WEST[-1] + r
    c1 = EAST[-1] - r
    w_first = central[0][1]
    for i, (row, x) in enumerate(central):
        x1 = central[i + 1][1] if i + 1 < len(central) else c1
        s[max(x, c0):x1] = row
    s[c0:max(w_first, c0)] = central[0][0]
    # the flanks: four steps from the central line's end row to the edge's
    for i in range(4):
        t = (i + 1) / 4
        xa = WEST[3 - i - 1] + r if i < 3 else 0
        xb = WEST[3 - i] + r
        s[xa:xb] = round(central[0][0] + (west - central[0][0]) * t)
        xa = EAST[3 - i] - r
        xb = EAST[3 - i - 1] - r if i < 3 else W
        s[xa:xb] = round(central[-1][0] + (east - central[-1][0]) * t)
    return np.where(s < 0, -1, s)


RIV = list(range(84, 88))               # the river's columns
G0, G1 = 80, 91                         # the gorge's columns
HW, KD, KF = 34, 11, 6                  # the gorge's head wall top row, the bridge deck's level, the gorge floor's
RB = HW + 6                             # the bridge layer's top row; its deck is rows RB+2 .. RB+4
BX0 = G0 - 1                            # the bridge's west end column (14 columns for 2 arches)


def build():
    S = {}
    prev = None
    for r, (levels, west, central, east) in enumerate(TIERS):
        low = tier_rows(r, west, central, east)
        if prev is not None:
            bad = (low >= 0) & (low > S[prev] - 3)
            assert not bad.any(), (levels, np.nonzero(bad)[0])
        for i, k in enumerate(levels):
            S[k] = np.where(low >= 0, low - i, -1)
        prev = levels[-1]
    ys = np.arange(H)[:, None]
    lv = np.zeros((H, W), int)
    for k, s in S.items():
        lv += (ys <= s[None, :]).astype(int)
    # the gorge: a head wall stepping down from the deck's level, then the floor
    for x in range(G0, G1 + 1):
        for i in range(5):
            lv[HW + i, x] = min(lv[HW + i, x], KD - i)
        lv[HW + 5:, x] = np.minimum(lv[HW + 5:, x], KF)
    return lv


def chars(lv, marks=None):
    D = "0123456789abcdefghijklmnopqrstuvwxyz"
    out = ["    " + "".join(str((x // 10) % 10) if x % 10 == 0 else " " for x in range(W))]
    for y in range(H):
        row = [D[v] for v in lv[y]]
        if marks:
            for (x, yy), c in marks.items():
                if yy == y:
                    row[x] = c
        out.append(f"{y:>3} " + "".join(row))
    return "\n".join(out)


def pockets(lv):
    """Connected pieces of each level's walkable top, biggest first: (level, size, a cell in it)."""
    face = np.zeros_like(lv, bool)
    face[:-1] = lv[:-1] > lv[1:]
    seen = np.zeros_like(lv, bool)
    out = []
    for y0 in range(H):
        for x0 in range(W):
            if seen[y0, x0] or face[y0, x0]:
                continue
            k, n, todo = lv[y0, x0], 0, [(x0, y0)]
            seen[y0, x0] = True
            while todo:
                x, y = todo.pop()
                n += 1
                for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                    if 0 <= nx < W and 0 <= ny < H and not seen[ny, nx] and not face[ny, nx] and lv[ny, nx] == k:
                        seen[ny, nx] = True
                        todo.append((nx, ny))
            out.append((int(k), n, (x0, y0)))
    return sorted(out, key=lambda t: (t[0], -t[1]))


if __name__ == "__main__":
    lv = build()
    print(chars(lv))
    for k, n, c in pockets(lv):
        print(k, n, c)
