"""Check the tileset split changed nothing on screen.

    python tools/art/check_split.py [BASE=afea3bf]

For every animation frame of data/frames/*.tres, and both character portraits, renders the image the game draws (the
AtlasTexture region of its atlas PNG; filter_clip means nothing outside the region shows) at BASE, read with
`git show`, and in the working tree, and compares them. Animation names, frame order, durations, speeds and loop flags
must match too. Two fully transparent pixels count as equal: Godot's import rewrites their colour.
Exits non-zero on any difference.
"""
import io
import os
import re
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
    for line in bad:
        print('FAIL:', line)
    print(f'frames identical: {good}/{total}, portraits identical: {pgood}/{len(PORTRAITS)}')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
