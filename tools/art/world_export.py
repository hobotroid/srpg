"""Export one area of the overnight world prototype for the game (option (a) of docs/art/world/WORLD.md): the ground
picture (standing things left out, their shadows kept), a walk grid, a world-space height map for the raised-land
flight view, and every standing sprite as an object (image, anchor, footprint, height), so the game places it,
sorts it with the player and stands it up as a billboard from the airship.

The prototype (docs/art/world; its renders are not in git) must have been rendered (out/world/run_all.sh):
out/world/world.pkl, world_ground.png and world_full_info.npz. Run with that prototype's src folder importable (it holds ow.py and terra.py):

  python -I tools/art/world_export.py [NAME X0 X1 Y1] [--proto=DIR] [--out=DIR]

NAME: the area's name (default world); X0, X1: its columns in cells; Y1: its last screen row in cells (it always
starts at screen row 0). Default: world 0 356 200, the whole world. --hstep: the height map's step (default 16). --proto: the prototype folder
(default docs/art/world in this repo). --previews=DIR also writes walk.png and height.png there. Writes into --out (default assets/world/NAME): area.tres (the game's
WorldAreaData), ground_I_J.png (the ground in 8 x 4 pieces), flight.png (the
ground at half size, for the airship) and sprites/*.png. New pngs import without mipmaps: switch mipmaps on in their
.import files (sprites, flight.png) and reimport.
"""
import json
import os
import pickle
import sys
import time

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
args = [a for a in sys.argv[1:] if not a.startswith("--")]
opts = {a.split("=")[0][2:]: a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("--")}
REPO = os.path.dirname(os.path.dirname(HERE))   # the repo root (this file is tools/art/world_export.py)
PROTO = opts.get("proto", os.path.join(REPO, "docs/art/world"))
sys.path.insert(0, f"{PROTO}/src")
os.chdir(f"{PROTO}/src")                      # the prototype's modules read files relative to their own folder
import ow  # noqa: E402

Image.MAX_IMAGE_PIXELS = None
T = 48
SRC = f"{PROTO}/out/world"
CELL = 8          # walk grid cell, px
HSTEP = int(opts.get("hstep", 16))   # height map step, px (world space)
CHUNKS = (8, 4)   # the ground picture in 8 x 4 pieces (a Godot texture is at most 16384 px across)
FLIGHT_SCALE = 2  # the airship's view uses the ground at half size, in one texture
HEIGHT_SCALE = 10  # height.png stores level * 10

name = args[0] if args else "world"
cx0, cx1, cy1 = (int(a) for a in args[1:4]) if len(args) >= 4 else (0, 356, 200)
OUT = opts.get("out", os.path.join(HERE, "..", "..", "assets", "world", name))
X0, X1, Y0, Y1 = cx0 * T, cx1 * T, 0, cy1 * T
W, H = X1 - X0, Y1 - Y0
os.makedirs(f"{OUT}/sprites", exist_ok=True)
t0 = time.time()

# ---------------------------------------------------------------- ground
g = Image.open(f"{SRC}/world_ground.png").convert("RGB").crop((X0, Y0, X1, Y1))
CW, CH = -(-W // CHUNKS[0]), -(-H // CHUNKS[1])
for f in os.listdir(OUT):
    if f.startswith("ground") and f.endswith(".png"):
        os.remove(f"{OUT}/{f}")
for j in range(CHUNKS[1]):
    for i in range(CHUNKS[0]):
        g.crop((i * CW, j * CH, min(W, (i + 1) * CW), min(H, (j + 1) * CH))).save(f"{OUT}/ground_{i}_{j}.png")
g.resize((W // FLIGHT_SCALE, H // FLIGHT_SCALE), Image.BOX).save(f"{OUT}/flight.png")
del g
print(f"ground {W}x{H} in {CHUNKS[0]}x{CHUNKS[1]} chunks of {CW}x{CH}: {time.time() - t0:.0f}s")

info = np.load(f"{SRC}/world_full_info.npz")
L = info["level"][Y0:Y1, X0:X1].astype(np.int16)
WALL = info["wall"][Y0:Y1, X0:X1]
WATER = info["water"][Y0:Y1, X0:X1]

with open(f"{SRC}/world.pkl", "rb") as fh:
    terra = pickle.load(fh)
objs = terra.resolve()

# ---------------------------------------------------------------- walk grid (screen px, as the player sees the map)
gh, gw = H // CELL, W // CELL


def cells(a):
    return a[:gh * CELL, :gw * CELL].reshape(gh, CELL, gw, CELL)


wall_f = cells(WALL).mean(axis=(1, 3))
water_f = cells(WATER).mean(axis=(1, 3))
# a cell whose open ground spans two levels sits on a rim: the drop north of a plateau (a 3/4 view draws no wall
# there) or an east/west edge; it blocks like a wall
lmin = cells(np.where(WALL, 999, L)).min(axis=(1, 3))
lmax = cells(np.where(WALL, -999, L)).max(axis=(1, 3))
rim = (lmax > -999) & (lmin < 999) & (lmax != lmin)
wet = water_f > 0.4
blocked = (wall_f > 0.25) | wet | rim
# stairs and ladders cross the walls; plank bridges cross the water
opened = np.zeros_like(blocked)
for kind, px0, py0, px1, py1, *_ in terra.passages:
    if kind not in ("stairs", "ladder"):
        continue
    a0, a1 = max(0, (int(py0) - Y0) // CELL - 1), min(gh, (int(py1) - Y0) // CELL + 1)
    b0, b1 = max(0, (int(px0) - X0) // CELL + 1), min(gw, (int(px1) - X0) // CELL - 1)
    if a1 > a0 and b1 > b0:
        opened[a0:a1, b0:b1] = True                  # the stair's own sides stay solid
for sp, ox, oy, depth in objs:
    if sp.name != "bridge":
        continue
    ys, xs = np.nonzero(sp.img[..., 3] > 40)
    if not len(ys):
        continue
    px0, px1 = ox - sp.ax + xs.min(), ox - sp.ax + xs.max() + 1
    py0, py1 = oy - sp.ay + ys.min(), oy - sp.ay + ys.max() + 1
    if px1 - px0 >= py1 - py0:                       # east-west: walk along its deck, not off its sides
        a0, a1 = max(0, (py0 - Y0) // CELL + 2), min(gh, (py1 - Y0) // CELL - 1)
        b0, b1 = max(0, (px0 - X0) // CELL - 1), min(gw, (px1 - X0) // CELL + 2)
    else:
        a0, a1 = max(0, (py0 - Y0) // CELL - 1), min(gh, (py1 - Y0) // CELL + 2)
        b0, b1 = max(0, (px0 - X0) // CELL + 1), min(gw, (px1 - X0) // CELL - 1)
    if a1 > a0 and b1 > b0:
        opened[a0:a1, b0:b1] = True
blocked &= ~opened

# ---------------------------------------------------------------- standing things
sprites, index, placed = [], {}, []
for sp, ox, oy, depth in objs:
    if sp.name == "carl" or sp.shadow == "flat" or sp.extra.get("upright"):
        continue                                     # lying flat or drawn into the ground already
    if not (X0 <= ox < X1 and Y0 <= oy < Y1):
        continue
    si = index.get(id(sp))
    if si is None:
        a = ow.tone(sp.img.copy())
        a[..., 3] = sp.img[..., 3]
        si = index[id(sp)] = len(sprites)
        fn = f"s{si:04d}.png"
        Image.fromarray(a).save(f"{OUT}/sprites/{fn}")
        sprites.append(dict(file=fn, name=sp.name, ax=int(sp.ax), ay=int(sp.ay),
                            foot=[int(sp.foot[0]), int(sp.foot[1])], height=int(sp.height), shadow=sp.shadow,
                            door=None if sp.door is None else int(sp.door)))
    placed.append([si, int(ox - X0), int(oy - Y0), int(depth - Y0)])
placed.sort(key=lambda o: o[2])

PREVIEW = opts.get("previews")                  # a folder for walk.png and height.png, outside the game
if PREVIEW:
    os.makedirs(PREVIEW, exist_ok=True)
    Image.fromarray(np.where(blocked, 255, 0).astype(np.uint8)).save(f"{PREVIEW}/walk.png")
print(f"walk grid {gw}x{gh}, {blocked.mean():.0%} blocked: {time.time() - t0:.0f}s")

# ---------------------------------------------------------------- height map (world space, for the raised land)
# a top pixel at screen (x, s) with level k is the ground at world (x, s + 48 k); ground hidden behind a rise to its
# south takes the height met last coming from the north (as the prototype's views.height_map)
kmax = int(L.max())
step = 2
Ls, Ws = L[::step, ::step], WALL[::step, ::step]
hs, ws = Ls.shape
hw = np.full((hs + T * kmax // step + 2, ws), -1, np.int16)
for sy in range(hs):
    xs = np.nonzero(~Ws[sy])[0]
    wy = sy + (T // step) * Ls[sy, xs].astype(np.int32)
    hw[wy, xs] = Ls[sy, xs]
rows = np.arange(hw.shape[0])[:, None]
idx = np.where(hw >= 0, rows, 0)
np.maximum.accumulate(idx, axis=0, out=idx)
hw = np.take_along_axis(hw, idx, axis=0)
hw[hw < 0] = 0
k = HSTEP // step
hm = hw[::k, ::k]
# a 3x3 median drops single-sample spikes and pits (specks of the organic contours) that would stand up as pillars
pad = np.pad(hm, 1, mode="edge")
hm = np.median(np.stack([pad[a:a + hm.shape[0], b:b + hm.shape[1]] for a in range(3) for b in range(3)]), axis=0)
hm = hm.astype(np.int16)
if PREVIEW:
    Image.fromarray((hm * HEIGHT_SCALE).astype(np.uint8)).save(f"{PREVIEW}/height.png")
print(f"height map {hm.shape[1]}x{hm.shape[0]} (step {HSTEP}, max level {kmax}): {time.time() - t0:.0f}s")

# ---------------------------------------------------------------- the game's resource (World/WorldAreaData.cs)
import base64  # noqa: E402

res = f"res://assets/world/{name}"
lines = ['[gd_resource type="Resource" script_class="WorldAreaData" format=4]', "",
         '[ext_resource type="Script" path="res://World/WorldAreaData.cs" id="1_script"]',
         f'[ext_resource type="Texture2D" path="{res}/flight.png" id="2_flight"]']
for j in range(CHUNKS[1]):
    for i in range(CHUNKS[0]):
        lines.append(f'[ext_resource type="Texture2D" path="{res}/ground_{i}_{j}.png" id="g{i}_{j}"]')
for i, s_ in enumerate(sprites):
    lines.append(f'[ext_resource type="Texture2D" path="{res}/sprites/{s_["file"]}" id="s{i}"]')
meta = []
for s_ in sprites:
    meta += [s_["ax"], s_["ay"], s_["foot"][0], s_["foot"][1], s_["height"], 1 if s_["shadow"] == "box" else 0]


def ints(a):
    return "PackedInt32Array(" + ", ".join(str(int(v)) for v in a) + ")"


def b64(a):
    return 'PackedByteArray("' + base64.b64encode(np.ascontiguousarray(a, np.uint8).tobytes()).decode() + '")'


lines += ["", "[resource]", 'script = ExtResource("1_script")', 'Flight = ExtResource("2_flight")',
          "Chunks = Array[Texture2D]([" + ", ".join(f'ExtResource("g{i}_{j}")' for j in range(CHUNKS[1]) for i in range(CHUNKS[0])) + "])",
          f"ChunkCount = Vector2i({CHUNKS[0]}, {CHUNKS[1]})", f"ChunkSize = Vector2i({CW}, {CH})",
          f"Size = Vector2i({W}, {H})", f"Cell = {CELL}", f"WalkSize = Vector2i({gw}, {gh})",
          "Walk = " + b64(np.where(blocked, 1, 0)), f"HStep = {HSTEP}", f"HeightSize = Vector2i({hm.shape[1]}, {hm.shape[0]})",
          "Height = " + b64(hm * HEIGHT_SCALE), f"HeightScale = {HEIGHT_SCALE}", f"LevelPx = {T}",
          "Sprites = Array[Texture2D]([" + ", ".join(f'ExtResource("s{i}")' for i in range(len(sprites))) + "])",
          "SpriteMeta = " + ints(meta),
          "SpriteNames = PackedStringArray(" + ", ".join(json.dumps(s_["name"]) for s_ in sprites) + ")",
          "Objects = " + ints([v for o in placed for v in o]), ""]
with open(f"{OUT}/area.tres", "w", encoding="utf8", newline="\n") as f:
    f.write("\n".join(lines))
print(f"{OUT}/area.tres: {len(placed)} objects, {len(sprites)} sprites: {time.time() - t0:.0f}s")
