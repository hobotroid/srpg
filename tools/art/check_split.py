"""Check the tileset split changed nothing on screen.

    python tools/art/check_split.py [BASE=afea3bf]

For every animation frame of data/frames/*.tres, and both character portraits, renders the image the game draws (the
AtlasTexture region of its atlas PNG; filter_clip means nothing outside the region shows) at BASE, read with
`git show`, and in the working tree, and compares them. Animation names, frame order, durations, speeds and loop flags
must match too. Two fully transparent pixels count as equal: Godot's import rewrites their colour.
Also checks the tileset itself: it is 816 wide and at least 2352 high, in whole 48-px rows (rows from y=2352 down are
new tiles, such as the ship's bridge, and are not checked here); within its first 2352 rows every "used" cell (a map
tile, an AtlasTexture over tileset.png outside data/frames, a tile index in code or data) is byte-identical to BASE;
every other cell that changed is now fully transparent, was covered by a character frame or portrait at BASE, and is
not used.
Exits non-zero on any difference.
"""
import base64
import io
import os
import re
import struct
import subprocess
import sys

import numpy as np
from PIL import Image

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
FRAME_STEMS = ['carl', 'phillip_lasko', 'townsman', 'joshua', 'file_ghost', 'tvrtle', 'chickitten',
               'chickitten_purple', 'dogs', 'maymum', 'flitch', 'moon_pig']
PORTRAITS = {'carl': (432, 2160, 150, 150), 'phillip_lasko': (624, 2160, 150, 150)}


def git_show(base, path):
    return subprocess.run(['git', '-c', 'safe.directory=*', 'show', f'{base}:{path}'], cwd=ROOT, check=True,
                          stdout=subprocess.PIPE).stdout


class Source:
    """Reads files at BASE (git show) or from the working tree."""

    def __init__(self, base=None):
        self.base = base
        self._images = {}

    def text(self, path):
        if self.base:
            return git_show(self.base, path).decode('utf-8')
        with open(os.path.join(ROOT, path), encoding='utf-8') as f:
            return f.read()

    def image(self, path):
        if path not in self._images:
            data = git_show(self.base, path) if self.base else open(os.path.join(ROOT, path), 'rb').read()
            self._images[path] = np.array(Image.open(io.BytesIO(data)).convert('RGBA'))
        return self._images[path]


def res_path(res):
    return res[len('res://'):]


def ext_resources(text):
    return {m.group(2): res_path(m.group(1)) for m in
            re.finditer(r'\[ext_resource [^\]]*?path="([^"]+)"[^\]]*?id="([^"]+)"\]', text)}


def crop(src, atlas_path, rect):
    x, y, w, h = rect
    sheet = src.image(atlas_path)
    assert 0 <= x and 0 <= y and x + w <= sheet.shape[1] and y + h <= sheet.shape[0], (atlas_path, rect)
    return sheet[y:y + h, x:x + w]


def frames_of(src, stem):
    """{anim: (props, [image, ...])} for data/frames/<stem>.tres."""
    text = src.text(f'data/frames/{stem}.tres')
    ext = ext_resources(text)
    subs = {}
    for m in re.finditer(r'\[sub_resource type="AtlasTexture" id="([^"]+)"\]\n(.*?)(?=\n\[|\Z)', text, re.S):
        body = m.group(2)
        atlas = re.search(r'atlas = ExtResource\("([^"]+)"\)', body).group(1)
        region = tuple(int(float(v)) for v in re.search(r'region = Rect2\(([^)]*)\)', body).group(1).split(','))
        assert 'filter_clip = true' in body, f'{stem}: {m.group(1)} lacks filter_clip'
        subs[m.group(1)] = crop(src, ext[atlas], region)
    out = {}
    anims = re.search(r'animations = \[(.*)\]', text, re.S).group(1)
    for m in re.finditer(r'\{\s*"frames": \[(.*?)\],\s*"loop": (\w+),\s*"name": &"([^"]+)",\s*"speed": ([\d.]+)\s*\}',
                         anims, re.S):
        items = re.findall(r'"duration": ([\d.]+),\s*"texture": SubResource\("([^"]+)"\)', m.group(1))
        props = (m.group(2), float(m.group(4)), tuple(float(d) for d, _ in items))
        out[m.group(3)] = (props, [subs[i] for _, i in items])
    return out


def portrait_of(src, stem):
    if src.base:
        return crop(src, 'assets/tileset.png', PORTRAITS[stem])
    text = src.text(f'data/characters/{stem}.tres')
    ext = ext_resources(text)
    return src.image(ext[re.search(r'Portrait = ExtResource\("([^"]+)"\)', text).group(1)])


def same_image(a, b):
    if a.shape != b.shape:
        return False
    clear = (a[..., 3] == 0) & (b[..., 3] == 0)
    return bool(np.all((a == b).all(axis=-1) | clear))


# ------------------------------------------------------------------------------------------------ tileset cells

T = 48
COLS = 17
TILESET = 'assets/tileset.png'
TILESET_H = 2352                # the tileset's own rows; anything below is new tiles


def files(src, exts):
    """Tracked files with these extensions, at BASE or in the working tree."""
    cmd = ['git', '-c', 'safe.directory=*'] + (['ls-tree', '-r', '--name-only', src.base] if src.base else ['ls-files'])
    out = subprocess.run(cmd, cwd=ROOT, check=True, stdout=subprocess.PIPE).stdout.decode('utf-8').split('\n')
    return [f for f in out if f.endswith(exts) and not f.startswith(('.claude/', '.godot/'))]


def cells_of_rect(x, y, w, h):
    """The (col, row) of every 48-px cell the rect touches."""
    return {(cx, cy) for cx in range(x // T, (x + w - 1) // T + 1) for cy in range(y // T, (y + h - 1) // T + 1)}


def cells_of_tile(index, w=T, h=T):
    return cells_of_rect((index % COLS) * T, (index // COLS) * T, w, h)


def ints(text):
    return [int(v) for v in re.findall(r'-?\d+', text)]


def used_cells(src):
    """{(col, row): why} for every cell something other than a character's frames draws from tileset.png."""
    used = {}

    def add(cells, why):
        for c in cells:
            used.setdefault(c, why)

    for path in files(src, ('.tscn', '.tres')):
        if path.startswith('data/frames/'):
            continue
        text = src.text(path)
        ext = ext_resources(text)
        # map TileMapLayers: source 1 of the two tilesets is tileset.png at 48 px
        for m in re.finditer(r'\[node name="[^"]+" type="TileMapLayer"[^\]]*\]\n(.*?)(?=\n\[|\Z)', text, re.S):
            d = re.search(r'tile_map_data = PackedByteArray\("([^"]*)"\)', m.group(1))
            if d:
                b = base64.b64decode(d.group(1))
                for i in range(2, len(b), 12):
                    _x, _y, source, ax, ay, _alt = struct.unpack('<hhHHHH', b[i:i + 12])
                    if source == 1:
                        add({(ax, ay)}, path + ' TileMapLayer')
        # AtlasTexture regions over tileset.png
        for m in re.finditer(r'\[sub_resource type="AtlasTexture" id="[^"]+"\]\n(.*?)(?=\n\[|\Z)', text, re.S):
            a = re.search(r'atlas = ExtResource\("([^"]+)"\)', m.group(1))
            if a and ext.get(a.group(1)) == TILESET:
                x, y, w, h = ints(re.search(r'region = Rect2\(([^)]*)\)', m.group(1)).group(1))
                add(cells_of_rect(x, y, w, h), path + ' AtlasTexture')
    # tile numbers in code
    def code(path, pattern, kind):
        m = re.search(pattern, src.text(path), re.S)
        assert m, (path, pattern)
        return ints(m.group(1)) if kind == 'ints' else m

    for i in code('Ui/UiGraphics.cs', r'PointerFrames = \{([^}]*)\}', 'ints'):
        add(cells_of_tile(i), 'UiGraphics.PointerFrames')
    add(cells_of_tile(code('Ui/UiGraphics.cs', r'BarCapTile = (\d+)', 'ints')[0]), 'UiGraphics.BarCapTile')
    add(cells_of_tile(code('Combat/CombatScreen.cs', r'PointerTile = (\d+)', 'ints')[0]), 'CombatScreen.PointerTile')
    for i in code('Combat/CombatScreen.cs', r'SelectorTiles = \{([^}]*)\}', 'ints'):
        add(cells_of_tile(i), 'CombatScreen.SelectorTiles')
    add(cells_of_tile(code('Combat/CombatantView.cs', r'HitTile = (\d+)', 'ints')[0]), 'CombatantView.HitTile')
    for i in code('Combat/CombatantView.cs', r'GhostTiles = \{([^}]*)\}', 'ints'):
        add(cells_of_tile(i, T, 2 * T), 'CombatantView.GhostTiles')
    for name in ('ClosedTile', 'OpenTile'):
        add(cells_of_tile(code('World/Objects/BoxObject.cs', name + r' = (\d+)', 'ints')[0]), 'BoxObject.' + name)
    for name in ('AirshipRegion', 'ShadowRegion'):
        x, y, w, h = code('World/FlightScreen.cs', name + r' = new\(([^)]*)\)', 'ints')
        add(cells_of_rect(x, y, w, h), 'FlightScreen.' + name)
    for path in files(src, ('.tres',)):
        if path.startswith('data/items/'):
            text = src.text(path)
            for m in re.finditer(r'^Index = (\d+)$(.*?)(?=^Index = |\Z)', text, re.S | re.M):
                s = re.search(r'^Size = Vector2i\((\d+), (\d+)\)$', m.group(2), re.M)
                w, h = (int(s.group(1)), int(s.group(2))) if s else (T, T)
                add(cells_of_tile(int(m.group(1)), w, h), path + ' Index')
            for m in re.finditer(r'^Icon(Small|Big) = (\d+)$', text, re.M):
                add(cells_of_tile(int(m.group(2))), path + ' Icon' + m.group(1))
    return used


def character_cells(src):
    """Cells any data/frames region or either portrait rect covers, within the first TILESET_H rows."""
    cells = set()
    for stem in FRAME_STEMS:
        text = src.text(f'data/frames/{stem}.tres')
        for m in re.finditer(r'region = Rect2\(([^)]*)\)', text):
            cells |= cells_of_rect(*ints(m.group(1)))
    for rect in PORTRAITS.values():
        cells |= cells_of_rect(*rect)
    return {c for c in cells if c[1] * T < TILESET_H}


def cell(img, c):
    return img[c[1] * T:(c[1] + 1) * T, c[0] * T:(c[0] + 1) * T]


def check_tileset(old, new, bad):
    a, b = old.image(TILESET), new.image(TILESET)
    if b.shape[1] != COLS * T or b.shape[0] < TILESET_H or b.shape[0] % T:
        bad.append(f'tileset is {b.shape[1]}x{b.shape[0]}, not {COLS * T} wide and at least {TILESET_H} high in '
                   f'{T}-px rows')
        return
    own = TILESET_H // T

    def within(cells):
        return {c: why for c, why in cells.items() if c[1] < own}

    used = within(used_cells(new))
    used_old = within(used_cells(old))
    if set(used) != set(used_old):
        bad.append(f'used cells differ between BASE and now: {sorted(set(used) ^ set(used_old))}')
    covered = character_cells(old)
    changed = cleared = 0
    for cy in range(TILESET_H // T):
        for cx in range(COLS):
            x, y = cell(a, (cx, cy)), cell(b, (cx, cy))
            if (cx, cy) in used:
                if not np.array_equal(x, y):
                    bad.append(f'used cell {(cx, cy)} ({used[(cx, cy)]}) changed')
            elif not np.array_equal(x, y):
                changed += 1
                if (cx, cy) not in covered:
                    bad.append(f'cell {(cx, cy)} changed but no character art covered it')
                elif np.any(y):
                    bad.append(f'cell {(cx, cy)} changed but is not fully transparent (0,0,0,0)')
                else:
                    cleared += 1
    print(f'tileset: {b.shape[1]}x{b.shape[0]}; in rows 0-{TILESET_H - 1}: used cells {len(used)} (identical to BASE); '
          f'character cells {len(covered)}; changed {changed}, cleared to transparent {cleared}')


def main():
    base = sys.argv[1] if len(sys.argv) > 1 else 'afea3bf'
    old, new = Source(base), Source()
    total = good = 0
    bad = []
    for stem in FRAME_STEMS:
        a, b = frames_of(old, stem), frames_of(new, stem)
        if list(a) != list(b):
            bad.append(f'{stem}: animations {list(a)} != {list(b)}')
            continue
        for anim in a:
            (pa, fa), (pb, fb) = a[anim], b[anim]
            if pa != pb or len(fa) != len(fb):
                bad.append(f'{stem}/{anim}: loop/speed/durations/frame count differ: {pa} {len(fa)} vs {pb} {len(fb)}')
            for i, (x, y) in enumerate(zip(fa, fb)):
                total += 1
                if same_image(x, y):
                    good += 1
                else:
                    bad.append(f'{stem}/{anim}/{i}: pixels differ')
    pgood = 0
    for stem in PORTRAITS:
        if same_image(portrait_of(old, stem), portrait_of(new, stem)):
            pgood += 1
        else:
            bad.append(f'{stem} portrait: pixels differ')
    if total == 0:
        bad.append('no frames were compared')
    if pgood != len(PORTRAITS) or len(PORTRAITS) != 2:
        bad.append(f'portraits identical {pgood}, expected 2')
    check_tileset(old, new, bad)
    for line in bad:
        print('FAIL:', line)
    print(f'frames identical: {good}/{total}, portraits identical: {pgood}/{len(PORTRAITS)}')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
