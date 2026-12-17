"""Preview images for the row-1 restyle, written to docs/art/.

usage: python tools/art/preview_row1.py old_tileset.png new_tileset.png [outdir]
  row1_old_vs_new.png   row 1, old above new, at 2x
  overworld_patch.png   a 6x4 patch of the overworld (maps/mode7.tscn) with the new tiles, at 2x
  joins.png             every forest tile among the neighbours it is meant to join, old | new, at 2x
  with_sprites.png      the new tiles next to row-11 art, at 2x
"""
import os
import sys

from PIL import Image

sys.path.insert(0, os.path.dirname(__file__))
from render_map import render  # noqa: E402

T = 48


def z(im, k=2):
    return im.resize((im.width * k, im.height * k), Image.NEAREST)


def tile(sheet, c, r=0):
    return sheet.crop((c * T, r * T, c * T + T, r * T + T))


def grid(sheet, rows):
    im = Image.new("RGBA", (len(rows[0]) * T, len(rows) * T), (255, 0, 255, 255))
    for y, row in enumerate(rows):
        for x, c in enumerate(row):
            if c is not None:
                im.alpha_composite(tile(sheet, c), (x * T, y * T))
    return im


def main():
    old = Image.open(sys.argv[1]).convert("RGBA")
    new = Image.open(sys.argv[2]).convert("RGBA")
    out = sys.argv[3] if len(sys.argv) > 3 else "docs/art"
    os.makedirs(out, exist_ok=True)

    def row(s):
        bg = Image.new("RGBA", (17 * T, T), (255, 0, 255, 255))
        bg.alpha_composite(s.crop((0, 0, 17 * T, T)))
        return bg
    both = Image.new("RGBA", (17 * T, 2 * T + 4), (40, 40, 40, 255))
    both.paste(row(old), (0, 0))
    both.paste(row(new), (0, T + 4))
    z(both).save(os.path.join(out, "row1_old_vs_new.png"))

    # the overworld's lake corner: forest row, the castle, grass and water
    z(render("maps/mode7.tscn", new, (3, 1, 6, 4))).save(os.path.join(out, "overworld_patch.png"))
    z(render("maps/mode7.tscn", new, (0, 0, 14, 12))).save(os.path.join(out, "overworld_lake.png"))

    G = 1
    scene = [
        [G, G, G, G, G, G, G, G, G, G, G, G],
        [G, 2, 2, G, G, 8, 9, G, 7, 7, 7, G],
        [G, 2, 2, G, 7, 6, 6, 7, 6, 12, 13, 6],
        [G, G, G, G, 3, 4, 5, 10, 11, 4, 5, 6],
        [G, 14, 14, 14, G, G, G, G, G, G, G, 3],
        [G, 14, 14, 14, G, G, G, G, G, G, G, G],
    ]
    a, b = grid(old, scene), grid(new, scene)
    j = Image.new("RGBA", (a.width * 2 + 8, a.height), (40, 40, 40, 255))
    j.paste(a, (0, 0))
    j.paste(b, (a.width + 8, 0))
    z(j).save(os.path.join(out, "joins.png"))

    # new tiles with sprites from row 11 on them (cat-bird, file cabinet, small people)
    s = grid(new, [[1, 1, 1, 1, 1, 1, 1, 1], [1, 1, 1, 1, 1, 1, 1, 1], [1, 1, 1, 1, 1, 1, 1, 1],
                   [3, 4, 5, 4, 1, 1, 14, 14]])
    for box, at in [((0, 480, 96, 576), (10, 20)), ((96, 480, 144, 576), (110, 30)),
                    ((240, 672, 336, 720), (170, 80)), ((240, 576, 288, 672), (230, 20)),
                    ((288, 480, 384, 576), (280, 60))]:
        s.alpha_composite(new.crop(box), at)
    z(s).save(os.path.join(out, "with_sprites.png"))


if __name__ == "__main__":
    main()
