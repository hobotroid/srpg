"""Render a map's TileMapLayers (source 1 = assets/tileset.png, 48 px) to a PNG, for art previews.

usage: python tools/art/render_map.py maps/mode7.tscn out.png [tileset.png] [x0 y0 w h]
"""
import base64, re, struct, sys
from PIL import Image

T = 48


def layers(path):
    txt = open(path, encoding="utf8").read()
    out = []
    for m in re.finditer(r'\[node name="([^"]+)" type="TileMapLayer"[^\]]*\]\n(.*?)(?=\n\[|\Z)', txt, re.S):
        d = re.search(r'tile_map_data = PackedByteArray\("([^"]*)"\)', m.group(2))
        cells = {}
        if d:
            b = base64.b64decode(d.group(1))
            for i in range(2, len(b), 12):
                x, y, s, ax, ay, _ = struct.unpack("<hhHHHH", b[i:i + 12])
                cells[(x, y)] = (s, ax, ay)
        out.append((m.group(1), cells))
    return out


def render(mapfile, sheet, box=None):
    ls = layers(mapfile)
    allc = [c for _, cells in ls for c in cells]
    if box:
        x0, y0, w, h = box
    else:
        x0 = min(c[0] for c in allc); y0 = min(c[1] for c in allc)
        w = max(c[0] for c in allc) - x0 + 1; h = max(c[1] for c in allc) - y0 + 1
    img = Image.new("RGBA", (w * T, h * T), (0, 0, 0, 255))
    for _, cells in ls:
        for (x, y), (s, ax, ay) in cells.items():
            if s != 1 or not (x0 <= x < x0 + w and y0 <= y < y0 + h):
                continue
            tile = sheet.crop((ax * T, ay * T, ax * T + T, ay * T + T))
            img.alpha_composite(tile, ((x - x0) * T, (y - y0) * T))
    return img


if __name__ == "__main__":
    sheet = Image.open(sys.argv[3] if len(sys.argv) > 3 else "assets/tileset.png").convert("RGBA")
    box = tuple(int(v) for v in sys.argv[4:8]) if len(sys.argv) > 7 else None
    render(sys.argv[1], sheet, box).save(sys.argv[2])
