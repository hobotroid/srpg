"""views: what to look at in the morning, from the full render (world_full.png) and the ground-only render for Mode 7
(world_ground.png): an overview with the screen grid and the names of places, game-size screens, a tiled pan/zoom
viewer (viewer.html), and Mode 7 postcards from the airship like the game's flight screen.
python -I views.py [overview] [screens] [tiles] [postcards]   (no argument: all four)"""
import sys

sys.path.insert(0, ".")
import json
import math
import os
import pickle
import time

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

Image.MAX_IMAGE_PIXELS = None
T = 48
OUT = "../out/world"
SW, SH = 853, 480                                   # one game screen in map px
lev = np.load(f"{OUT}/world_lev.npy")

# name, kind, world cell (x, y): the label sits where that cell's top is drawn
PLACES = [
    ("Lumen", "town", 160.5, 97), ("Cosmopolis", "town", 222, 155), ("Halcyon", "town", 50, 126),
    ("Sabaa", "town", 287, 112), ("Hoarfrost", "town", 82, 27), ("Elmwood", "town", 83, 179),
    ("Cinder", "town", 256, 162), ("Mire", "town", 167, 187), ("mine", "land", 272, 157),
    ("the climb (summit)", "land", 168, 26), ("trailhead", "land", 156, 81), ("lighthouse", "land", 30, 107),
    ("Library", "land", 60.5, 111), ("ruined library", "land", 41, 150), ("Caracol", "land", 62, 151),
    ("world tree", "land", 98, 170), ("golden record mesa", "land", 318, 66), ("rocket gantry", "land", 329, 188),
    ("meteor crater", "land", 323, 147), ("obelisk", "land", 199, 130), ("Very Large Array", "land", 290, 98),
    ("Chankillo", "land", 266, 107), ("standing stones", "land", 11, 157), ("great dish", "land", 44, 177),
    ("volcano", "land", 298, 176), ("Mirror Lake", "land", 153, 146), ("frozen lake", "land", 60, 24),
    ("canyon", "land", 328, 118), ("rocket wreck", "land", 320, 97), ("ruined tower", "land", 252, 144),
    ("old watchtower", "land", 27, 62), ("swamp", "land", 152, 196), ("dunes", "land", 318, 130),
    ("wasteland", "land", 262, 176), ("snow highlands", "land", 40, 40), ("rock range", "land", 300, 22),
    ("chalk cliffs", "land", 30, 80), ("farmland", "land", 156, 112), ("karst", "land", 30, 186),
    ("shipwreck", "land", 36, 140), ("windmill hill", "land", 132, 117),
]


def at(x, y):
    """Map px (screen px of the render) of the top of world cell (x, y)."""
    k = int(lev[min(int(y), lev.shape[0] - 1), min(int(x), lev.shape[1] - 1)])
    return x * T, (y - k) * T


def font(size, bold=True):
    for name in (("arialbd.ttf" if bold else "arial.ttf"), "DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default()


# ------------------------------------------------------------------ overview
def overview():
    ov = Image.open(f"{OUT}/world_full_small.png").convert("RGB")     # 1/8 scale
    k = 8
    ov.save(f"{OUT}/overview.png")
    a = np.array(ov).astype(np.float32)
    for i in range(1, 21):
        x = int(round(i * SW / k))
        if x < a.shape[1]:
            a[:, x] = a[:, x] * 0.55 + 255 * 0.45
        y = int(round(i * SH / k))
        if y < a.shape[0]:
            a[y, :] = a[y, :] * 0.55 + 255 * 0.45
    im = Image.fromarray(a.astype(np.uint8))
    d = ImageDraw.Draw(im)
    f_town, f_land = font(17), font(12)
    for name, kind, x, y in PLACES:
        px, py = at(x, y)
        cx, cy = px / k, py / k
        f = f_town if kind == "town" else f_land
        tw = d.textlength(name, font=f)
        th = 20 if kind == "town" else 14
        if kind == "town":
            d.ellipse((cx - 5, cy - 5, cx + 5, cy + 5), fill=(190, 40, 60), outline=(255, 255, 255), width=2)
        else:
            d.ellipse((cx - 3, cy - 3, cx + 3, cy + 3), fill=(40, 60, 120), outline=(255, 255, 255))
        tx, ty = cx + 8, cy - th / 2
        d.rounded_rectangle((tx - 3, ty - 1, tx + tw + 3, ty + th), 4, fill=(255, 255, 255))
        d.text((tx, ty), name, fill=(150, 30, 50) if kind == "town" else (40, 50, 90), font=f)
    for i in range(20):                              # screen numbers along the edges
        d.text((i * SW / k + 3, 2), str(i + 1), fill=(255, 255, 255), font=font(11))
        d.text((2, i * SH / k + 2), chr(65 + i), fill=(255, 255, 255), font=font(11))
    im.save(f"{OUT}/overview_labeled.png")
    print("overview", im.size)


# ------------------------------------------------------------------ game-size screens
SCREENS = [("lumen", 160.5, 97), ("lumen_fields", 140, 108), ("cosmopolis_gate", 222, 158), ("castle", 222, 149),
           ("halcyon_docks", 44, 126), ("library", 60, 112), ("lighthouse", 30, 107), ("sabaa", 287, 113),
           ("vla", 290, 98), ("chankillo", 266, 108), ("record_mesa", 318, 66), ("hoarfrost", 82, 27),
           ("elmwood", 83, 179), ("world_tree", 98, 170), ("cinder", 256, 162), ("mire", 167, 187), ("mine", 271, 157),
           ("volcano", 298, 180), ("lava_falls", 305, 190), ("crater", 323, 147), ("dish", 44, 177),
           ("stones", 11, 157), ("caracol", 62, 151), ("canyon", 322, 110), ("climb_foot", 9400, 3150, "px"),
           ("chalk_cliffs", 1100, 5000, "px"), ("snow_terraces", 50, 45), ("rock_range", 290, 30), ("delta", 7100, 8800, "px"),
           ("mirror_lake", 153, 146), ("rocket", 329, 188), ("wasteland", 262, 178), ("dunes", 318, 130)]


def screens():
    full = Image.open(f"{OUT}/world_full.png").convert("RGB")
    os.makedirs(f"{OUT}/screens", exist_ok=True)
    for name, x, y, *unit in SCREENS:
        px, py = (x, y) if unit == ["px"] else at(x, y)            # world cell, or map px
        x0 = int(min(max(px - SW / 2, 0), full.width - SW))
        y0 = int(min(max(py - SH / 2, 0), full.height - SH))
        full.crop((x0, y0, x0 + SW, y0 + SH)).resize((1280, 720), Image.NEAREST).save(f"{OUT}/screens/{name}.png")
    print("screens", len(SCREENS))


# ------------------------------------------------------------------ the tiled viewer
TILE = 512


def tiles():
    img = Image.open(f"{OUT}/world_full.png").convert("RGB")
    W0, H0 = img.size
    levels = []
    for z in range(6):
        if z:
            img = img.resize((max(1, img.width // 2), max(1, img.height // 2)), Image.BOX)
        d = f"{OUT}/tiles/{z}"
        os.makedirs(d, exist_ok=True)
        nx, ny = math.ceil(img.width / TILE), math.ceil(img.height / TILE)
        for ty in range(ny):
            for tx in range(nx):
                img.crop((tx * TILE, ty * TILE, min((tx + 1) * TILE, img.width), min((ty + 1) * TILE, img.height))) \
                    .save(f"{d}/{tx}_{ty}.webp", quality=90, method=4)
        levels.append(dict(z=z, w=img.width, h=img.height, nx=nx, ny=ny))
        print("  tiles z", z, nx, "x", ny)
    places = [dict(name=n, kind=k, x=at(x, y)[0], y=at(x, y)[1]) for n, k, x, y in PLACES]
    meta = dict(w=W0, h=H0, tile=TILE, levels=levels, screen=[SW, SH], places=places)
    html = VIEWER.replace("__META__", json.dumps(meta))
    with open(f"{OUT}/viewer.html", "w", encoding="utf-8") as f:
        f.write(html)
    print("viewer", W0, H0)


VIEWER = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>Saganrpg world (first pass)</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
html,body{margin:0;height:100%;overflow:hidden;background:#20262e;font:13px/1.35 system-ui,Segoe UI,sans-serif;color:#e8ecf0}
canvas{display:block;cursor:grab;touch-action:none}
canvas.drag{cursor:grabbing}
#panel{position:absolute;top:10px;left:10px;width:230px;max-height:calc(100% - 20px);overflow:auto;background:rgba(24,30,38,.88);
border-radius:8px;padding:10px 12px;box-shadow:0 2px 12px rgba(0,0,0,.35)}
#panel h1{font-size:15px;margin:0 0 4px}
#panel p{margin:4px 0 8px;color:#b8c2cc}
#panel button{background:#3a4654;color:#eef;border:0;border-radius:5px;padding:4px 8px;margin:2px 2px 2px 0;cursor:pointer;font:inherit}
#panel button:hover{background:#4d5d70}
#panel ul{list-style:none;margin:6px 0 0;padding:0}
#panel li{padding:2px 4px;border-radius:4px;cursor:pointer}
#panel li:hover{background:#3a4654}
#panel li.town{font-weight:600;color:#ffd0d6}
#status{position:absolute;right:10px;bottom:10px;background:rgba(24,30,38,.85);border-radius:6px;padding:5px 9px;color:#cfd8e0}
#hide{position:absolute;top:10px;left:250px}
</style></head><body>
<canvas id="c"></canvas>
<div id="panel"><h1>Saganrpg world, first pass</h1>
<p>Drag to pan, wheel to zoom. <b>1</b> = one game pixel per screen pixel; <b>G</b> screen grid (853 x 480), <b>L</b> names.</p>
<div><button id="fit">Whole map</button><button id="one">1:1</button><button id="game">Game size</button>
<button id="grid">Grid</button><button id="names">Names</button></div>
<ul id="list"></ul></div>
<div id="status"></div>
<script>
const M = __META__;
const cv = document.getElementById('c'), cx = cv.getContext('2d');
let W = 0, H = 0, dpr = 1, scale = 0.1, ox = 0, oy = 0, grid = false, names = true;
const cache = new Map();
function tile(z, x, y) {
  const k = z + '/' + x + '_' + y;
  let im = cache.get(k);
  if (!im) { im = new Image(); im.onload = draw; im.src = 'tiles/' + k + '.webp'; cache.set(k, im); }
  return im.complete && im.naturalWidth ? im : null;
}
function resize() {
  dpr = window.devicePixelRatio || 1; W = innerWidth; H = innerHeight;
  cv.width = W * dpr; cv.height = H * dpr; cv.style.width = W + 'px'; cv.style.height = H + 'px'; draw();
}
function clampView() {
  const vw = W / scale, vh = H / scale;
  ox = vw >= M.w ? (M.w - vw) / 2 : Math.min(Math.max(ox, 0), M.w - vw);
  oy = vh >= M.h ? (M.h - vh) / 2 : Math.min(Math.max(oy, 0), M.h - vh);
}
function drawLevel(L, needAll) {
  const f = 2 ** L.z, ts = M.tile * f;
  const x0 = Math.max(0, Math.floor(ox / ts)), y0 = Math.max(0, Math.floor(oy / ts));
  const x1 = Math.min(L.nx - 1, Math.floor((ox + W / scale) / ts)), y1 = Math.min(L.ny - 1, Math.floor((oy + H / scale) / ts));
  let ok = true;
  for (let ty = y0; ty <= y1; ty++) for (let tx = x0; tx <= x1; tx++) {
    const im = tile(L.z, tx, ty);
    if (!im) { ok = false; continue; }
    const sx = (tx * ts - ox) * scale, sy = (ty * ts - oy) * scale;
    cx.drawImage(im, sx, sy, im.naturalWidth * f * scale + 0.5, im.naturalHeight * f * scale + 0.5);
  }
  return ok;
}
let pending = false;
function draw() {
  if (pending) return; pending = true;
  requestAnimationFrame(() => {
    pending = false; clampView();
    cx.setTransform(dpr, 0, 0, dpr, 0, 0);
    cx.fillStyle = '#5d86b8'; cx.fillRect(0, 0, W, H);
    const want = Math.max(0, Math.min(M.levels.length - 1, Math.floor(-Math.log2(scale * dpr))));
    cx.imageSmoothingEnabled = scale * dpr < 1;
    drawLevel(M.levels[M.levels.length - 1]);
    for (let z = Math.min(want + 2, M.levels.length - 2); z > want; z--) drawLevel(M.levels[z]);
    drawLevel(M.levels[want]);
    if (grid) {
      cx.strokeStyle = 'rgba(255,255,255,.55)'; cx.lineWidth = 1; cx.beginPath();
      for (let i = 0; i <= 20; i++) {
        const x = Math.round((i * M.screen[0] - ox) * scale) + .5, y = Math.round((i * M.screen[1] - oy) * scale) + .5;
        cx.moveTo(x, 0); cx.lineTo(x, H); cx.moveTo(0, y); cx.lineTo(W, y);
      }
      cx.stroke();
    }
    if (names) {
      for (const p of M.places) {
        const x = (p.x - ox) * scale, y = (p.y - oy) * scale;
        if (x < -200 || y < -50 || x > W + 50 || y > H + 50) continue;
        const town = p.kind === 'town';
        cx.font = (town ? '600 14px' : '12px') + ' system-ui,Segoe UI,sans-serif';
        const tw = cx.measureText(p.name).width;
        cx.fillStyle = town ? '#c0283c' : '#28406e';
        cx.beginPath(); cx.arc(x, y, town ? 5 : 3.5, 0, 7); cx.fill();
        cx.fillStyle = 'rgba(255,255,255,.88)'; cx.fillRect(x + 7, y - 9, tw + 8, 18);
        cx.fillStyle = town ? '#8c1c2c' : '#22304e'; cx.fillText(p.name, x + 11, y + 4.5);
      }
    }
    document.getElementById('status').textContent =
      (scale >= 1 ? scale.toFixed(2) + ' : 1' : '1 : ' + (1 / scale).toFixed(1)) +
      '   screen ' + (Math.floor((ox + W / 2 / scale) / M.screen[0]) + 1) + String.fromCharCode(65 + Math.floor((oy + H / 2 / scale) / M.screen[1]));
  });
}
function zoomAt(f, sx, sy) {
  const mx = ox + sx / scale, my = oy + sy / scale;
  scale = Math.min(6, Math.max(Math.min(W / M.w, H / M.h) * 0.9, scale * f));
  ox = mx - sx / scale; oy = my - sy / scale; draw();
}
function goTo(x, y, s) { scale = s; ox = x - W / 2 / s; oy = y - H / 2 / s; draw(); }
cv.addEventListener('wheel', e => { e.preventDefault(); zoomAt(Math.exp(-e.deltaY * 0.0015), e.offsetX, e.offsetY); }, {passive: false});
let drag = null;
cv.addEventListener('pointerdown', e => { drag = {x: e.clientX, y: e.clientY, ox, oy}; cv.setPointerCapture(e.pointerId); cv.classList.add('drag'); });
cv.addEventListener('pointermove', e => { if (!drag) return; ox = drag.ox - (e.clientX - drag.x) / scale; oy = drag.oy - (e.clientY - drag.y) / scale; draw(); });
cv.addEventListener('pointerup', () => { drag = null; cv.classList.remove('drag'); });
cv.addEventListener('dblclick', e => zoomAt(2, e.offsetX, e.offsetY));
addEventListener('keydown', e => {
  const step = 200 / scale;
  if (e.key === 'g' || e.key === 'G') { grid = !grid; draw(); }
  else if (e.key === 'l' || e.key === 'L') { names = !names; draw(); }
  else if (e.key === '1') goTo(ox + W / 2 / scale, oy + H / 2 / scale, 1);
  else if (e.key === '+' || e.key === '=') zoomAt(1.25, W / 2, H / 2);
  else if (e.key === '-') zoomAt(0.8, W / 2, H / 2);
  else if (e.key.startsWith('Arrow')) {
    if (e.key === 'ArrowLeft') ox -= step; if (e.key === 'ArrowRight') ox += step;
    if (e.key === 'ArrowUp') oy -= step; if (e.key === 'ArrowDown') oy += step; draw();
  }
});
document.getElementById('fit').onclick = () => goTo(M.w / 2, M.h / 2, Math.min(W / M.w, H / M.h) * 0.98);
document.getElementById('one').onclick = () => goTo(ox + W / 2 / scale, oy + H / 2 / scale, 1);
document.getElementById('game').onclick = () => goTo(ox + W / 2 / scale, oy + H / 2 / scale, Math.min(W / M.screen[0], H / M.screen[1]));
document.getElementById('grid').onclick = () => { grid = !grid; draw(); };
document.getElementById('names').onclick = () => { names = !names; draw(); };
const list = document.getElementById('list');
for (const p of M.places.slice().sort((a, b) => (a.kind === 'town' ? 0 : 1) - (b.kind === 'town' ? 0 : 1) || a.name.localeCompare(b.name))) {
  const li = document.createElement('li'); li.textContent = p.name; li.className = p.kind;
  li.onclick = () => goTo(p.x, p.y, 1); list.appendChild(li);
}
addEventListener('resize', resize);
resize(); goTo(M.w / 2, M.h / 2, Math.min(W / M.w, H / M.h) * 0.98);
</script></body></html>
"""


# ------------------------------------------------------------------ Mode 7 postcards
FOV, PITCH, BEHIND, ABOVE = 60.0, 20.0, 200.0, 40.0        # the game's flight camera (World/FlightScreen.cs)
PW, PH = 853, 480                                   # the game's view, shown at 1.5x (1280 x 720)
SKY_TOP, SKY_LOW = np.array((128, 170, 216.0)), np.array((214, 228, 236.0))
SEA = np.array((112, 158, 206.0))
REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../../.."))  # the repo root
TILESET = os.path.join(REPO, "assets/tileset.png")

# name, ship at world cell (x, y), heading in degrees (0 north, 90 east), altitude (game: 100 to 400)
POSTCARDS = [
    ("capital", 222, 176, 0, 160), ("climb", 168, 112, 0, 320), ("lumen", 150, 112, 20, 120),
    ("port", 22, 142, 38, 170), ("desert_vla", 262, 104, 75, 140), ("volcano", 276, 190, 70, 220),
    ("highlands", 100, 42, 305, 200), ("dish", 52, 198, 340, 220), ("stones", 21, 164, 300, 320),
    ("canyon", 342, 150, 340, 200), ("chankillo", 260, 108, 95, 200), ("delta", 160, 203, 330, 150),
]


def _mips(img):
    out = [img.astype(np.float32)]
    while min(out[-1].shape[:2]) > 64 and len(out) < 8:
        a = out[-1]
        h2, w2 = a.shape[0] // 2 * 2, a.shape[1] // 2 * 2
        a = a[:h2, :w2]
        out.append((a[0::2, 0::2] + a[1::2, 0::2] + a[0::2, 1::2] + a[1::2, 1::2]) / 4)
    return out


def _bilinear(img, x, y):
    h, w = img.shape[:2]
    x = np.clip(x - 0.5, 0, w - 1.001)
    y = np.clip(y - 0.5, 0, h - 1.001)
    x0, y0 = x.astype(np.int32), y.astype(np.int32)
    fx, fy = (x - x0)[..., None], (y - y0)[..., None]
    a, b = img[y0, x0], img[y0, x0 + 1]
    c, d = img[y0 + 1, x0], img[y0 + 1, x0 + 1]
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy


def _camera(sx, sy, heading, alt):
    h, p = math.radians(heading), math.radians(PITCH)
    back = BEHIND + alt
    C = np.array([sx - back * math.sin(h), alt + ABOVE, sy + back * math.cos(h)])
    f = np.array([math.sin(h) * math.cos(p), -math.sin(p), -math.cos(h) * math.cos(p)])
    r = np.cross(f, [0, 1, 0])
    r /= np.linalg.norm(r)
    u = np.cross(r, f)
    return C, f, r, u


def _fog(dist):
    return np.clip((dist - 1400) / 11000, 0, 1) ** 1.1 * 0.8


def postcard(name, mips, objs, ship, shadow, wx, wy, heading, alt):
    sx, sy = at(wx, wy)
    C, f, r, u = _camera(sx, sy, heading, alt)
    th = math.tan(math.radians(FOV / 2))
    foc = (PH / 2) / th
    jj, ii = np.mgrid[0:PH, 0:PW].astype(np.float32)
    px = (ii + 0.5 - PW / 2) / foc
    py = (PH / 2 - jj - 0.5) / foc
    D = f[None, None, :] + px[..., None] * r[None, None, :] + py[..., None] * u[None, None, :]
    frame = np.zeros((PH, PW, 3), np.float32)
    # sky: a gradient, brightest at the horizon, a few soft clouds
    hz = np.clip(D[..., 1] / np.linalg.norm(D, axis=-1), 0, 1) ** 0.6
    frame[:] = SKY_LOW * (1 - hz[..., None]) + SKY_TOP * hz[..., None]
    ground = D[..., 1] < -1e-4
    t = np.where(ground, -C[1] / np.minimum(D[..., 1], -1e-4), 0)
    U = C[0] + t * D[..., 0]
    V = C[2] + t * D[..., 2]
    dist = t * np.linalg.norm(D, axis=-1)
    # footprint of a pixel on the ground: the geometric mean of the two axes picks the mip
    dUi, dVi = np.gradient(U, axis=1), np.gradient(V, axis=1)
    dUj, dVj = np.gradient(U, axis=0), np.gradient(V, axis=0)
    fp = np.sqrt(np.hypot(dUi, dVi) * np.hypot(dUj, dVj))
    mip = np.clip(np.round(np.log2(np.maximum(fp, 1e-3))), 0, len(mips) - 1).astype(np.int8)
    Hm, Wm = mips[0].shape[:2]
    col = np.zeros((PH, PW, 3), np.float32)
    inside = ground & (U >= 0) & (V >= 0) & (U < Wm) & (V < Hm)
    for m in range(len(mips)):
        sel = inside & (mip == m)
        if sel.any():
            k = 2 ** m
            col[sel] = _bilinear(mips[m], U[sel] / k, V[sel] / k)
    col[ground & ~inside] = SEA
    fg = _fog(dist)[..., None]
    gcol = col * (1 - fg) + SKY_LOW * fg
    frame[ground] = gcol[ground]
    out = Image.fromarray(np.clip(frame + 0.5, 0, 255).astype(np.uint8)).convert("RGBA")
    # the airship's shadow on the ground (a flat quad) and the standing things, far to near
    items = []
    for sp, ox, oy, depth in objs:
        if sp.shadow == "flat":
            continue
        qx, qz = ox - C[0], oy - C[2]
        zc = qx * f[0] - C[1] * f[1] + qz * f[2]
        if zc < 40 or zc > 16000:
            continue
        xc = qx * r[0] - C[1] * r[1] + qz * r[2]
        if abs(xc) > zc * th * PW / PH * 1.3 + 400:
            continue
        items.append((zc, sp, ox, oy))
    items.sort(key=lambda o: -o[0])
    for zc, sp, ox, oy in items:
        s = foc / zc
        qx, qz = ox - C[0], oy - C[2]
        xc = qx * r[0] - C[1] * r[1] + qz * r[2]
        yc = qx * u[0] - C[1] * u[1] + qz * u[2]
        bx, by = PW / 2 + xc * s, PH / 2 - yc * s
        w_, h_ = sp.img.shape[1], sp.img.shape[0]
        W2, H2 = max(1, int(round(w_ * s))), max(1, int(round(h_ * s)))
        x0, y0 = int(round(bx - sp.ax * s)), int(round(by - sp.ay * s))
        if x0 > PW or y0 > PH or x0 + W2 < 0 or y0 + H2 < 0 or W2 * H2 < 2:
            continue
        im = _toned(sp).resize((W2, H2), Image.LANCZOS if s < 1 else Image.NEAREST)
        fgv = float(_fog(np.array(zc)))
        if fgv > 0.01:
            a = np.array(im).astype(np.float32)
            a[..., :3] = a[..., :3] * (1 - fgv) + SKY_LOW * fgv
            im = Image.fromarray(a.astype(np.uint8))
        _paste(out, im, x0, y0)
    # the airship: its shadow flat on the ground under it, the ship centred on its altitude
    for (img, lift) in ((shadow, 0.0), (ship, alt)):
        qx, qz = sx - C[0], sy - C[2]
        qy = lift - C[1]
        zc = qx * f[0] + qy * f[1] + qz * f[2]
        xc = qx * r[0] + qy * r[1] + qz * r[2]
        yc = qx * u[0] + qy * u[1] + qz * u[2]
        s = foc / zc
        bx, by = PW / 2 + xc * s, PH / 2 - yc * s
        W2, H2 = int(48 * s), int(48 * s * (0.45 if lift == 0 else 1))
        im = img.resize((W2, H2), Image.NEAREST)
        if lift == 0:
            a = np.array(im)
            a[..., 3] = (a[..., 3] * 0.35).astype(np.uint8)
            im = Image.fromarray(a)
        _paste(out, im, int(bx - W2 / 2), int(by - H2 / 2))
    out = out.convert("RGB").resize((PW * 3 // 2, PH * 3 // 2), Image.NEAREST)
    out.save(f"{OUT}/postcards/{name}.png")
    return out


_TONED = {}


def _toned(sp):
    """The sprite as the render shows it: its colours go through the same final tone as the map."""
    im = _TONED.get(id(sp))
    if im is None:
        import ow
        a = ow.tone(sp.img.copy())
        a[..., 3] = sp.img[..., 3]
        im = _TONED[id(sp)] = Image.fromarray(a)
    return im


def _paste(dst, im, x0, y0):
    a0, b0 = max(0, -y0), max(0, -x0)
    a1, b1 = min(im.height, dst.height - y0), min(im.width, dst.width - x0)
    if a1 <= a0 or b1 <= b0:
        return
    dst.alpha_composite(im.crop((b0, a0, b1, a1)), (x0 + b0, y0 + a0))


# ------------------------------------------------------------------ Mode 7 with relief (what the level map allows)
def height_map(step=2):
    """World-space ground height (px) at `step` px resolution, from the render's per-pixel level: a top pixel at
    screen (x, s) with level k is the ground at world (x, s + 48 k). Ground hidden behind a rise to its south takes
    the height met last coming from the north."""
    info = np.load(f"{OUT}/world_full_info.npz")
    L, Wl = info["level"][::step, ::step], info["wall"][::step, ::step]
    hs, ws = L.shape
    kmax = int(L.max())
    hw = np.full((hs + 48 * kmax // step + 2, ws), -1, np.int16)
    for sy in range(hs):
        xs = np.nonzero(~Wl[sy])[0]
        wy = sy + (48 // step) * L[sy, xs].astype(np.int32)
        hw[wy, xs] = L[sy, xs]
    rows = np.arange(hw.shape[0])[:, None]
    idx = np.where(hw >= 0, rows, 0)
    np.maximum.accumulate(idx, axis=0, out=idx)
    hw = np.take_along_axis(hw, idx, axis=0)
    hw[hw < 0] = 0
    # for the sides the oblique map never drew: per screen pixel, the next wall pixel at or below it, and for a
    # wall pixel the last row of its run (the foot of that wall)
    nw = np.empty((hs, ws), np.int16)
    re = np.empty((hs, ws), np.int16)
    nxt = np.full(ws, hs, np.int16)
    end = np.zeros(ws, np.int16)
    none = np.zeros(ws, bool)
    for s_ in range(hs - 1, -1, -1):
        w = Wl[s_]
        end = np.where(w & (Wl[s_ + 1] if s_ + 1 < hs else none), end, s_).astype(np.int16)
        nxt = np.where(w, s_, nxt).astype(np.int16)
        nw[s_], re[s_] = nxt, end
    return hw.astype(np.float32) * T, step, (nw, re)


def relief_postcard(name, mips, objs, ship, shadow, hw, hstep, wx, wy, heading, alt, wallidx=None):
    """A ray-marched view over the height map: cliffs, mesas and the climb stand up; colours come from the
    oblique render, where a world point (x, y) at height z is drawn at (x, y - z), so walls facing south get
    their own rock. Standing things are billboards hidden by the ground in front of them."""
    Hm, Wm = mips[0].shape[:2]
    gx, gy = wx * T, wy * T                                   # the ship over world cell (wx, wy)
    hmax = float(hw.max())

    def ground_h(x, y):
        xi = np.clip((x / hstep).astype(np.int32), 0, hw.shape[1] - 1)
        yi = np.clip((y / hstep).astype(np.int32), 0, hw.shape[0] - 1)
        out = hw[yi, xi]
        return np.where((x < 0) | (y < 0) | (x >= Wm) | (y >= hw.shape[0] * hstep), 0, out)

    base = float(ground_h(np.array([gx]), np.array([gy]))[0])
    h_, p_ = math.radians(heading), math.radians(PITCH)
    back = BEHIND + alt
    C = np.array([gx - back * math.sin(h_), base + alt + ABOVE, gy + back * math.cos(h_)])
    f = np.array([math.sin(h_) * math.cos(p_), -math.sin(p_), -math.cos(h_) * math.cos(p_)])
    r = np.cross(f, [0, 1, 0])
    r /= np.linalg.norm(r)
    u = np.cross(r, f)
    th = math.tan(math.radians(FOV / 2))
    foc = (PH / 2) / th
    jj, ii = np.mgrid[0:PH, 0:PW].astype(np.float32)
    px = ((ii + 0.5 - PW / 2) / foc).ravel()
    py = ((PH / 2 - jj - 0.5) / foc).ravel()
    D = f[None, :] + px[:, None] * r[None, :] + py[:, None] * u[None, :]
    dh = np.hypot(D[:, 0], D[:, 2])
    Dn = D / dh[:, None]                                      # one unit of horizontal travel per s
    N = PW * PH
    hit_s = np.full(N, np.inf, np.float32)
    act = np.arange(N)
    s_prev, s = 0.0, 8.0
    SMAX = 15000.0
    while act.size and s < SMAX:
        x = C[0] + s * Dn[act, 0]
        y = C[2] + s * Dn[act, 2]
        z = C[1] + s * Dn[act, 1]
        hit = z <= ground_h(x, y)
        if hit.any():
            a = act[hit]
            lo, hi = np.full(a.size, s_prev, np.float32), np.full(a.size, s, np.float32)
            for _ in range(6):
                mid = (lo + hi) / 2
                xm, ym, zm = C[0] + mid * Dn[a, 0], C[2] + mid * Dn[a, 2], C[1] + mid * Dn[a, 1]
                below = zm <= ground_h(xm, ym)
                hi = np.where(below, mid, hi)
                lo = np.where(below, lo, mid)
            hit_s[a] = hi
        keep_ = ~hit & ~((Dn[act, 1] >= 0) & (z > hmax))
        act = act[keep_]
        s_prev, s = s, s + max(3.0, s * 0.006)
    ground = np.isfinite(hit_s)
    sh = np.where(ground, hit_s, 0)
    X = C[0] + sh * Dn[:, 0]
    Y = C[2] + sh * Dn[:, 2]
    Z = np.minimum(C[1] + sh * Dn[:, 1], ground_h(X, Y))
    dist = sh * np.linalg.norm(Dn, axis=1)
    zc = (X - C[0]) * f[0] + (Z - C[1]) * f[1] + (Y - C[2]) * f[2]
    zbuf = np.where(ground, zc, np.inf).reshape(PH, PW)
    # colours: the oblique render at (x, y - z), from the mip that suits the distance
    u_, v_ = X, Y - Z
    # sides the oblique map never drew (facing east, west or north) take the rock of the same rise's south face at
    # the same depth below the rim, and a shade for the way they face
    fshade = None
    if wallidx is not None:
        topz = ground_h(X, Y)
        side = ground & (topz - Z > 6)
        d = 6.0
        gxh = ground_h(X + d, Y) - ground_h(X - d, Y)
        gyh = ground_h(X, Y + d) - ground_h(X, Y - d)
        side &= ~(gyh < -0.5 * np.abs(gxh))                   # faces dropping south are drawn already
        if side.any():
            nw, re = wallidx
            hs_ = nw.shape[0]
            ew = np.abs(gxh) > np.abs(gyh)
            # an east or west side runs north-south: sample one column of the south face just inside the rise
            # (snapped, so neighbouring rays agree and the side shows the face's layers, not streaks)
            xi = np.where(side & ew, np.round(X / 24) * 24 + 10 * np.sign(gxh), X)
            xs_ = np.clip((xi / hstep).astype(np.int32), 0, nw.shape[1] - 1)
            s0 = np.clip(((Y - topz) / hstep).astype(np.int32), 0, hs_ - 1)
            r0 = nw[s0, xs_].astype(np.int32)
            found = side & (r0 < hs_)
            foot = re[np.minimum(r0, hs_ - 1), xs_].astype(np.float32)
            rr = np.minimum(r0 + (topz - Z) / hstep, foot)
            u_ = np.where(found, xi, u_)
            v_ = np.where(found, rr * hstep, v_)
            fshade = np.ones(N, np.float32)
            fshade[side] = np.where(gxh[side] > 0, 0.97, 0.8)               # west faces catch the light
            fshade[side & (gyh > np.abs(gxh))] = 0.74                         # north faces
    mip = np.clip(np.round(np.log2(np.maximum(dist / foc * 1.6, 1e-3))), 0, len(mips) - 1).astype(np.int8)
    col = np.zeros((N, 3), np.float32)
    inside = ground & (u_ >= 0) & (u_ < Wm) & (v_ < Hm) & (v_ >= -T * 30)
    for m in range(len(mips)):
        sel = inside & (mip == m)
        if sel.any():
            k = 2 ** m
            col[sel] = _bilinear(mips[m], u_[sel] / k, np.maximum(v_[sel], 0) / k)
    col[ground & ~inside] = SEA
    if fshade is not None:
        col *= fshade[:, None]
    hz = np.clip(D[:, 1] / np.linalg.norm(D, axis=1), 0, 1) ** 0.6
    sky = SKY_LOW[None, :] * (1 - hz[:, None]) + SKY_TOP[None, :] * hz[:, None]
    fg = _fog(dist)[:, None]
    frame = np.where(ground[:, None], col * (1 - fg) + SKY_LOW[None, :] * fg, sky).reshape(PH, PW, 3)
    # standing things, far to near, each hidden where the ground is nearer
    items = []
    for sp, ox, oy, depth in objs:
        if sp.shadow == "flat":
            continue
        bz = float(depth - oy)
        q = np.array([ox - C[0], bz - C[1], depth - C[2]])
        z_ = q @ f
        if z_ < 30 or z_ > SMAX:
            continue
        x_ = q @ r
        if abs(x_) > z_ * th * PW / PH * 1.2 + 400:
            continue
        items.append((z_, sp, x_, q @ u))
    items.sort(key=lambda o: -o[0])
    for z_, sp, x_, y_ in items:
        sc = foc / z_
        bx, by = PW / 2 + x_ * sc, PH / 2 - y_ * sc
        w2, h2 = max(1, int(round(sp.img.shape[1] * sc))), max(1, int(round(sp.img.shape[0] * sc)))
        x0, y0 = int(round(bx - sp.ax * sc)), int(round(by - sp.ay * sc))
        a0, b0 = max(0, -y0), max(0, -x0)
        a1, b1 = min(h2, PH - y0), min(w2, PW - x0)
        if a1 <= a0 or b1 <= b0 or w2 * h2 < 2:
            continue
        im = np.array(_toned(sp).resize((w2, h2), Image.LANCZOS if sc < 1 else Image.NEAREST)).astype(np.float32)
        im = im[a0:a1, b0:b1]
        vis = (z_ < zbuf[y0 + a0:y0 + a1, x0 + b0:x0 + b1] + 40).astype(np.float32)
        al = im[..., 3] / 255 * vis
        fgv = float(_fog(np.array(z_)))
        rgb = im[..., :3] * (1 - fgv) + SKY_LOW * fgv
        reg = frame[y0 + a0:y0 + a1, x0 + b0:x0 + b1]
        reg[:] = reg * (1 - al[..., None]) + rgb * al[..., None]
    out = Image.fromarray(np.clip(frame + 0.5, 0, 255).astype(np.uint8)).convert("RGBA")
    for (img, lift) in ((shadow, None), (ship, base + alt)):
        z_up = base if lift is None else lift
        q = np.array([gx - C[0], z_up - C[1], gy - C[2]])
        sc = foc / (q @ f)
        bx, by = PW / 2 + (q @ r) * sc, PH / 2 - (q @ u) * sc
        W2, H2 = int(48 * sc), int(48 * sc * (0.45 if lift is None else 1))
        im = img.resize((max(W2, 1), max(H2, 1)), Image.NEAREST)
        if lift is None:
            a = np.array(im)
            a[..., 3] = (a[..., 3] * 0.35).astype(np.uint8)
            im = Image.fromarray(a)
        _paste(out, im, int(bx - W2 / 2), int(by - H2 / 2))
    out = out.convert("RGB").resize((PW * 3 // 2, PH * 3 // 2), Image.NEAREST)
    out.save(f"{OUT}/postcards/relief_{name}.png")
    return out


def postcards():
    t0 = time.time()
    g = np.array(Image.open(f"{OUT}/world_ground.png").convert("RGB"))
    mips = _mips(g)
    del g
    with open(f"{OUT}/world.pkl", "rb") as fh:
        tt = pickle.load(fh)
    objs = tt.resolve()
    ts = Image.open(TILESET).convert("RGBA")
    ship = ts.crop((0, 384, 48, 432))
    shadow = ts.crop((0, 432, 48, 480))
    os.makedirs(f"{OUT}/postcards", exist_ok=True)
    hw, hstep, widx = height_map()
    print(f"  height map {hw.shape} {time.time() - t0:.0f}s")
    cards, reliefs = [], []
    for name, x, y, hd, alt in POSTCARDS:
        cards.append(postcard(name, mips, objs, ship, shadow, x, y, hd, alt))
        reliefs.append(relief_postcard(name, mips, objs, ship, shadow, hw, hstep, x, y, hd, alt, widx))
        print(f"  postcard {name} {time.time() - t0:.0f}s")
    _sheet(cards, "sheet_flat")
    _sheet(reliefs, "sheet_relief")


def _sheet(cards, name):
    n = len(cards)
    cols = 3
    sheet = Image.new("RGB", (cols * 640 + (cols + 1) * 8, math.ceil(n / cols) * 368 + 8), (30, 34, 40))
    for i, c in enumerate(cards):
        sheet.paste(c.resize((640, 360), Image.LANCZOS), (8 + (i % cols) * 648, 8 + (i // cols) * 368))
    sheet.save(f"{OUT}/postcards/{name}.png")


if __name__ == "__main__":
    what = sys.argv[1:] or ["overview", "screens", "tiles", "postcards"]
    for w_ in what:
        globals()[w_]()
