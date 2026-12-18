"""One-off: move the five characters that still draw from assets/tileset.png out of it, then trim and clear it.

    python tools/art/split_characters.py [BASE=afea3bf]

1. carl, phillip_lasko, townsman, joshua and file_ghost each get assets/characters/<stem>.png, holding every distinct
   image their data/frames/<stem>.tres regions show (in order of first use, a rect keeps its full size, identical
   pixels stored once, packed by enemy_frames.pack like the seven generated creatures), and their .tres is rewritten
   to cut from it. Animations, frame order, durations, sub-resource ids and filter_clip stay as they were.
2. assets/tileset.png is cleared and cropped: every cell that character art covered at BASE (any data/frames region
   of the 12 files, either portrait rect) and that nothing else uses (check_split.used_cells) becomes fully
   transparent (0,0,0,0), and the sheet is cropped to 816x2352 (the rows below it are old generator output).
Running it again changes nothing: a .tres that no longer points at the tileset is left alone, the cells to clear
are read from BASE, and clearing a cleared cell or cropping a cropped sheet is a no-op.
"""
import os
import re
import subprocess
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import check_split as cs                      # noqa: E402  (used cells, character cells)
from enemy_frames import key_of, pack         # noqa: E402  (one layout rule for all 12 sheets)

ROOT = cs.ROOT
MOVING = ['carl', 'phillip_lasko', 'townsman', 'joshua', 'file_ghost']
T = cs.T


def move(stem):
    """Pack the frames of data/frames/<stem>.tres into assets/characters/<stem>.png. False if already moved."""
    path = os.path.join(ROOT, 'data', 'frames', stem + '.tres')
    text = open(path, encoding='utf-8').read()
    ext = re.search(r'^\[ext_resource [^\n]*path="res://([^"]+)"[^\n]*\]$', text, re.M)
    if ext.group(1) != cs.TILESET:
        return False
    tileset = np.array(Image.open(os.path.join(ROOT, cs.TILESET)).convert('RGBA'))
    ext_id = re.search(r'id="([^"]+)"', ext.group(0)).group(1)
    subs = {}
    for m in re.finditer(r'\[sub_resource type="AtlasTexture" id="([^"]+)"\]\n(.*?)(?=\n\[|\Z)', text, re.S):
        assert f'atlas = ExtResource("{ext_id}")' in m.group(2) and 'filter_clip = true' in m.group(2), (stem, m.group(1))
        x, y, w, h = cs.ints(re.search(r'region = Rect2\(([^)]*)\)', m.group(2)).group(1))
        subs[m.group(1)] = tileset[y:y + h, x:x + w].copy()
    order = []                                        # sub-resource ids in order of first use by the animations
    for sid in re.findall(r'"texture": SubResource\("([^"]+)"\)', text):
        if sid not in order:
            order.append(sid)
    assert sorted(order) == sorted(subs), (stem, 'unused or missing sub-resources')
    uniq = {}
    for sid in order:
        uniq.setdefault(key_of(subs[sid]), subs[sid])
    keys = list(uniq)
    sheet, rects = pack([uniq[k] for k in keys])
    where = dict(zip(keys, rects))
    out = os.path.join(ROOT, 'assets', 'characters', stem + '.png')
    os.makedirs(os.path.dirname(out), exist_ok=True)
    Image.fromarray(sheet, 'RGBA').save(out)

    def repoint(m):
        x, y, w, h = where[key_of(subs[m.group(1)])]
        return m.group(0)[:m.start(2) - m.start(0)] + f'region = Rect2({x}, {y}, {w}, {h})' + m.group(0)[m.end(2) - m.start(0):]

    text = re.sub(r'\[sub_resource type="AtlasTexture" id="([^"]+)"\]\n.*?(region = Rect2\([^)]*\))', repoint, text,
                  flags=re.S)
    text = text.replace(ext.group(0), ext.group(0).replace(cs.TILESET, f'assets/characters/{stem}.png'))
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)
    print(f'{stem}: sheet {sheet.shape[1]}x{sheet.shape[0]}, {len(keys)} images for {len(order)} frame textures')
    return True


def clear_tileset(base):
    used = cs.used_cells(cs.Source())
    covered = cs.character_cells(cs.Source(base))
    clear = sorted(covered - set(used))
    path = os.path.join(ROOT, cs.TILESET)
    img = np.array(Image.open(path).convert('RGBA'))
    img = img[:cs.TILESET_H]
    assert img.shape[:2] == (cs.TILESET_H, cs.COLS * T), img.shape
    for cx, cy in clear:
        img[cy * T:(cy + 1) * T, cx * T:(cx + 1) * T] = 0
    Image.fromarray(img, 'RGBA').save(path)
    print(f'tileset: {len(used)} used cells kept, {len(covered)} character cells at BASE, {len(clear)} to clear; '
          f'now {img.shape[1]}x{img.shape[0]}')


def main():
    base = sys.argv[1] if len(sys.argv) > 1 else 'afea3bf'
    for stem in MOVING:
        if not move(stem):
            print(f'{stem}: already moved')
    clear_tileset(base)


if __name__ == '__main__':
    main()
