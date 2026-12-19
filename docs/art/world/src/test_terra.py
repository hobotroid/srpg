"""A small test scene for terra: jogged plateaus, a stacked terrace, a mesa, a river over rims into a lake."""
import sys, time
sys.path.insert(0, ".")
import numpy as np
from PIL import Image
import terra, mtn, sprite, ow
from terra import T

W, H = 44, 30
t = terra.Terra(W, H)
L = t.lev
# a level-1 bank with jogs, a level-2 terrace on part of it, a level-3 knoll
for x in range(W):
    L[: 16 + (x // 6) % 3 - (1 if 20 <= x < 26 else 0), x] = 1
for x in range(2, 30):
    L[: 10 + (x // 5) % 2 + (2 if x > 22 else 0), x] = 2
L[:5, 6:16] = 3
L[4:7, 8:13] = 3
# a mesa in its own region
t.region[18:27, 30:40] = 1
L[20:25, 31:38] = 4
L[19:21, 33:36] = 4
t.styles = {0: lambda k: "earth" if k <= 1 else "grassrock", 1: lambda k: "mesa" if k else "earth"}
# the river: from the top down the middle, over both rims, into a lake
vm = np.zeros((H + 1, W + 1), bool)
for y in range(0, 23):
    cx = 17 + int(round(1.6 * np.sin(y / 3.0)))
    vm[y, cx:cx + 3] = True
vm[22:28, 12:25] = True
vm[24:27, 10:27] = True
t.paint("water", vm)
dv = np.zeros_like(vm); dv[24:27, 15:22] = True
t.paint("deep", dv)
sand = np.zeros_like(vm); sand[23:29, 9:28] = True; sand &= ~vm
t.paint("sand", sand)
desert = np.zeros_like(vm); desert[19:28, 29:41] = True
t.paint("desert", desert, wobble=0.25)
rng = np.random.default_rng(3)
for i in range(40):
    x, y = rng.integers(1, W - 1), rng.integers(1, H - 1)
    if vm[y, x] or vm[y, x + 1] or L[y, x] == 4 or 18 <= y <= 28 and 28 <= x:
        continue
    im = mtn.big_tree(i) if L[y, x] < 2 else mtn.big_pine(i)
    t.add(sprite.Sprite(im, 48, im.shape[0] - 8, (1, 1), 120, "shear"), x * T + 24, y * T + 40)
t0 = time.time()
img, info = t.render(0, 0, W * T, (H - 2) * T)
print("render", round(time.time() - t0, 1), "s", img.shape)
Image.fromarray(img).save("../out/test_terra.png")
Image.fromarray(img[0:720, 0:1280]).save("../out/test_terra_a.png")
Image.fromarray(img[560:1280, 700:1980]).save("../out/test_terra_b.png")
