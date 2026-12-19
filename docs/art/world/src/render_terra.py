"""Render a pickled terra.Terra in parallel chunks: python -I render_terra.py map.pkl out.png [x0 y0 x1 y1]
[--chunk N] [--workers N] [--small K] (also saves out_small.png at 1/K size and out_info.npz: level, wall, water)."""
import sys

sys.path.insert(0, ".")
import pickle
import time
from multiprocessing import Pool

import numpy as np
from PIL import Image

_T = None


def _init(path, ground_only=False):
    global _T
    import terra  # noqa: F401  (the pickle needs it)
    import ground  # noqa: F401  (registers the extra ground textures)
    with open(path, "rb") as f:
        _T = pickle.load(f)
    _T.draw_objects = not ground_only


def _job(rect):
    img, info = _T.render(*rect)
    return rect, img, info["level"], info["wall"], info["water"]


def render(path, rect=None, chunk=1536, workers=6, log=True, ground_only=False):
    import ground  # noqa: F401
    with open(path, "rb") as f:
        t = pickle.load(f)
    T = 48
    x0, y0, x1, y1 = rect or (0, 0, t.W * T, (t.H - int(t.lev[-1].max())) * T)
    rects = [(x, y, min(x + chunk, x1), min(y + chunk, y1)) for y in range(y0, y1, chunk) for x in range(x0, x1, chunk)]
    out = np.zeros((y1 - y0, x1 - x0, 4), np.uint8)
    lev = np.zeros((y1 - y0, x1 - x0), np.int16)
    wall = np.zeros((y1 - y0, x1 - x0), bool)
    water = np.zeros((y1 - y0, x1 - x0), bool)
    t0 = time.time()
    with Pool(min(workers, len(rects)), _init, (path, ground_only)) as p:
        for i, (r, img, lv, wl, wt) in enumerate(p.imap_unordered(_job, rects)):
            a, b = r[1] - y0, r[0] - x0
            out[a:a + img.shape[0], b:b + img.shape[1]] = img
            lev[a:a + img.shape[0], b:b + img.shape[1]] = lv
            wall[a:a + img.shape[0], b:b + img.shape[1]] = wl
            water[a:a + img.shape[0], b:b + img.shape[1]] = wt
            if log:
                print(f"  chunk {i + 1}/{len(rects)} {r} {time.time() - t0:.0f}s", flush=True)
    return out, dict(level=lev, wall=wall, water=water)


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    opts = {a.split("=")[0][2:]: a.split("=")[1] for a in sys.argv[1:] if a.startswith("--")}
    path, outp = args[0], args[1]
    rect = tuple(int(v) for v in args[2:6]) if len(args) >= 6 else None
    img, info = render(path, rect, int(opts.get("chunk", 1536)), int(opts.get("workers", 6)),
                       ground_only=opts.get("ground", "0") == "1")
    Image.fromarray(img).save(outp)
    np.savez_compressed(outp.replace(".png", "_info.npz"), **info)
    k = int(opts.get("small", 6))
    Image.fromarray(img).resize((img.shape[1] // k, img.shape[0] // k), Image.LANCZOS).save(outp.replace(".png", "_small.png"))
    print("saved", outp, img.shape)
