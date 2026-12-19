"""The sprite contract shared by every kit module (town, landmarks, flora) and the world renderer.

A kit function returns a Sprite: an RGBA image on a transparent background, drawn with the light from the
upper left (highlights up-left, shade down-right), and with NO ground shadow baked in. The renderer casts every
shadow from the Sprite's meta, so the whole world shares one light: shadows fall to the lower right.

Colours are authored "pre-tone", like the ow / mtn palettes: the world's last pass, ow.tone(), adds a little
saturation and darkens slightly. sheet() applies it, so a contact sheet shows the final look.
"""
import os
import sys

sys.path.insert(0, ".")
from dataclasses import dataclass, field

import numpy as np
from PIL import Image, ImageDraw

import ow

T = 48
SV = (0.45, 0.22)            # a shadow's offset per px of height: to the right and down (light from the upper left)
SHADOW = (84, 92, 120)       # the shadow tint: the cool violet grey of the cliff feet
SHADOW_A = 0.30              # its strength where it is fully in shadow
REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../../.."))  # the repo root
CARL = os.path.join(REPO, "assets/characters/carl.png")


@dataclass
class Sprite:
    img: np.ndarray          # (h, w, 4) uint8 RGBA
    ax: int                  # anchor: the ground point under the front-centre of the object, in img px
    ay: int
    foot: tuple = (1, 1)     # (w, d) tiles it blocks: centred on ax, running d tiles north (up) from ay
    height: int = 0          # px it stands above the ground: for its shadow and the Mode 7 billboard
    shadow: str = "shear"    # "shear": upright things, the silhouette sheared onto the ground
                             # "box": buildings, the footprint swept by height
                             # "flat": lies on the ground (rugs, crops, docks): no shadow
    door: int = None         # buildings: the door's tile column within the footprint, 0 = the west end
    name: str = ""
    extra: dict = field(default_factory=dict)


def shadow_mask(sp):
    """The sprite's ground shadow as (mask, x0, y0): a float32 mask in [0, 1], its top-left in px relative to the
    anchor (y grows south). None when the sprite casts no shadow."""
    if sp.shadow == "flat" or sp.height <= 0:
        return None
    sx, sy = SV
    if sp.shadow == "box":
        w, d = sp.foot
        hw, dep = w * T / 2, d * T
        dx, dy = sp.height * sx, sp.height * sy
        x0, x1 = int(np.floor(-hw)), int(np.ceil(hw + dx)) + 1
        y0, y1 = int(np.floor(-dep)), int(np.ceil(dy)) + 1
        ys, xs = np.mgrid[y0:y1, x0:x1] + 0.5
        lo = np.maximum.reduce([np.zeros_like(xs), (xs - hw) / dx, ys / dy])
        hi = np.minimum.reduce([np.ones_like(xs), (xs + hw) / dx, (ys + dep) / dy])
        return (lo <= hi).astype(np.float32), x0, y0
    a = sp.img[..., 3] > 40
    rows = range(0, min(a.shape[0], sp.ay + 1))
    top = sp.ay
    oh = int(np.ceil(top * sy)) + 2
    ow_ = a.shape[1] + int(np.ceil(top * sx)) + 2
    m = np.zeros((oh, ow_), bool)
    for r in rows:
        if not a[r].any():
            continue
        hh = sp.ay - r
        oy, ox = int(round(hh * sy)), int(round(hh * sx))
        m[oy, ox:ox + a.shape[1]] |= a[r]
    # close the little gaps the rounding leaves between rows
    m |= np.roll(m, 1, 0) & np.roll(m, -1, 0)
    return m.astype(np.float32), -sp.ax, 0


def cast(shade, sp, x, y):
    """Add the sprite's shadow to a shadow buffer (float32, max-combined so shadows never stack), anchor at x, y."""
    s = shadow_mask(sp)
    if s is None:
        return
    m, x0, y0 = s
    X, Y = x + x0, y + y0
    H, W = shade.shape
    a0, b0 = max(0, -Y), max(0, -X)
    a1, b1 = min(m.shape[0], H - Y), min(m.shape[1], W - X)
    if a1 <= a0 or b1 <= b0:
        return
    sub = shade[Y + a0:Y + a1, X + b0:X + b1]
    np.maximum(sub, m[a0:a1, b0:b1], out=sub)


def apply_shade(img, shade, strength=SHADOW_A, rgb=SHADOW):
    """Tint an RGB(A) image towards the shadow colour where the shadow buffer is set."""
    k = (shade * strength)[..., None]
    out = img.copy()
    out[..., :3] = np.clip(img[..., :3] * (1 - k) + np.array(rgb) * k + 0.5, 0, 255).astype(np.uint8)
    return out


def paste(dst, sp, x, y):
    """Composite the sprite onto dst (RGBA) with its anchor at x, y."""
    X, Y = x - sp.ax, y - sp.ay
    h, w = sp.img.shape[:2]
    H, W = dst.shape[:2]
    a0, b0 = max(0, -Y), max(0, -X)
    a1, b1 = min(h, H - Y), min(w, W - X)
    if a1 <= a0 or b1 <= b0:
        return
    dst[Y + a0:Y + a1, X + b0:X + b1] = ow.over(dst[Y + a0:Y + a1, X + b0:X + b1], sp.img[a0:a1, b0:b1])


def carl(frame=0):
    """Carl, 48 x 48, facing the viewer: a Sprite standing on his tile's bottom edge."""
    im = np.array(Image.open(CARL).convert("RGBA"))[:, frame * 48:(frame + 1) * 48]
    return Sprite(im, 24, 46, (1, 1), 44, "shear", name="carl")


def ground(name, w, h, v=0):
    """A w x h px patch of an ow terrain, tiled."""
    f = ow.TERRAINS[name].fill(v)
    reps = (h // T + 1, w // T + 1, 1)
    out = np.tile(f, reps)[:h, :w]
    img = np.zeros((h, w, 4), np.uint8)
    img[..., :3] = out
    img[..., 3] = 255
    return img


def sheet(sprites, path, bg="grass", per_row=6, pad=36, scale=1, carl_too=True, labels=True):
    """A contact sheet: rows of sprites on a terrain with Carl for scale, shadows cast, toned, saved to path.
    Grid lines every 48 px are drawn faintly so footprints can be checked."""
    rows = [sprites[i:i + per_row] for i in range(0, len(sprites), per_row)]
    me = carl()
    row_h, widths = [], []
    for row in rows:
        up = max([sp.ay for sp in row] + [me.ay]) + 24
        down = max([sp.img.shape[0] - sp.ay for sp in row] + [T]) + int(max(sp.height for sp in row) * SV[1]) + 30
        row_h.append((up, down))
        widths.append(sum(sp.img.shape[1] + pad for sp in row) + (T + pad if carl_too else 0) + pad)
    W = int(np.ceil(max(widths) / T) * T)
    H = int(np.ceil(sum(u + d for u, d in row_h) / T) * T)
    img = ground(bg, W, H)
    grid = np.zeros((H, W), bool)
    grid[::T, :] = True
    grid[:, ::T] = True
    img[grid, :3] = (img[grid, :3] * 0.94).astype(np.uint8)
    shade = np.zeros((H, W), np.float32)
    places, y = [], 0
    for row, (up, down) in zip(rows, row_h):
        base = int(round((y + up) / T) * T)
        x = pad
        if carl_too:
            places.append((me, x + 24, base))
            x += T + pad
        for sp in row:
            x = int(np.ceil((x + sp.ax) / (T / 2)) * (T / 2)) - sp.ax       # anchors on half-tile lines
            places.append((sp, x + sp.ax, base))
            x += sp.img.shape[1] + pad
        y += up + down
    for sp, x, b in places:
        cast(shade, sp, x, b)
    img = apply_shade(img, shade)
    for sp, x, b in sorted(places, key=lambda p: p[2]):
        paste(img, sp, x, b)
    img[..., :3] = ow.tone(img)[..., :3]
    im = Image.fromarray(img, "RGBA").convert("RGB")
    if labels:
        d = ImageDraw.Draw(im)
        for sp, x, b in places:
            if sp.name and sp.name != "carl":
                d.text((x - sp.ax + 2, b + 4), sp.name, fill=(90, 90, 110))
    if scale != 1:
        im = im.resize((im.width * scale, im.height * scale), Image.NEAREST)
    im.save(path)
    return im.size
