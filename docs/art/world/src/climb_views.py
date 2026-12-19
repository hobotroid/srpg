"""Views of the rendered climb: a quarter-scale overview with the screen grid, the same with the route's steps
numbered, and game-size screens (853 x 480, shown at 1.5x like the game window)."""
import sys
sys.path.insert(0, ".")
import numpy as np
from PIL import Image, ImageDraw, ImageFont

T = 48
img = Image.open("climb_full.png").convert("RGB")
W, H = img.size
q = img.resize((W // 4, H // 4), Image.BOX)
a = np.array(q)
sw, sh = 17 * T // 4, 10 * T // 4            # one screen: 17 x 10 tiles
for x in range(sw, a.shape[1], sw):
    a[:, x] = (a[:, x] * 0.6 + np.array([255, 255, 255]) * 0.4).astype(np.uint8)
for y in range(sh, a.shape[0], sh):
    a[y, :] = (a[y, :] * 0.6 + np.array([255, 255, 255]) * 0.4).astype(np.uint8)
Image.fromarray(a).save("climb_overview.png")

# the route's steps
steps = [
    (46, 76, "start"), (46, 73, "1"), (64, 68, "2"), (34, 60, "3"), (15, 43, "4 ladder"), (38, 47, "5"),
    (60, 43, "6"), (85, 43, "7 bridge"), (96, 30, "8"), (104, 18, "9"), (102, 12, "10 cave"),
    (54, 12, "11 cave"), (44, 8, "12"), (58, 4, "summit"),
]
im = Image.fromarray(a.copy())
d = ImageDraw.Draw(im)
try:
    font = ImageFont.truetype("arialbd.ttf", 15)
except OSError:
    font = ImageFont.load_default()
for (x, y, label) in steps:
    cx, cy = (x + 0.5) * T / 4, (y + 0.5) * T / 4
    d.ellipse((cx - 7, cy - 7, cx + 7, cy + 7), outline=(200, 40, 60), width=3)
    tw = d.textlength(label, font=font)
    tx, ty = cx + 10, cy - 9
    d.rectangle((tx - 2, ty, tx + tw + 2, ty + 18), fill=(255, 255, 255))
    d.text((tx, ty), label, fill=(200, 40, 60), font=font)
im.save("climb_route.png")


def screen(name, cx, cy):
    x0 = int(min(max((cx + 0.5) * T - 426, 0), W - 853))
    y0 = int(min(max((cy + 0.5) * T - 240, 0), H - 480))
    img.crop((x0, y0, x0 + 853, y0 + 480)).resize((1280, 720), Image.NEAREST).save(f"climb_{name}.png")


for arg in sys.argv[1:]:
    name, cx, cy = arg.split(":")
    screen(name, float(cx), float(cy))
print("ok", a.shape)
