"""Cut the flight-only pictures of tall tiles whose art was drawn to lie on grass. In Mode 7 flight, tall tiles stand
up as cards (World/StandingThings.cs); a tile painted with grass behind it then shows as a green square against the
sky. These are the cut-outs the user approved (Dec 2026): the walking map keeps the tiles as they are.

    tile (2,0)   the small trees: the grass around them is cut away, and the darker grass shadow at their feet with
                 it (cut-out "B": the oval shadow under a standing thing does that job in flight)
    tile (16,0)  the castle's towers, and
    tile (16,1)  its rock: the thin green edge painted where they met the grass is taken off

Files written (48x48 each, read by StandingThings: a standing tile uses assets/standing/tile_X_Y.png when there is one):
    assets/standing/tile_2_0.png
    assets/standing/tile_16_0.png
    assets/standing/tile_16_1.png

Run from the repo root: python tools/art/standing_art.py
"""
import os
from PIL import Image

T = 48
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "assets", "standing")

# The grass tile's colours, plus the darker grass shadow drawn under the small trees.
GRASS = {(122, 170, 82), (114, 162, 77), (70, 118, 52), (152, 194, 100)}
GRASS_SHADOW = {(84, 122, 60)}


def tile(sheet, ax, ay):
    return sheet.crop((ax * T, ay * T, ax * T + T, ay * T + T))


def cut_ground(im, colours):
    """Make see-through every pixel of these colours that the tile's edge reaches through them."""
    im = im.copy()
    px = im.load()
    w, h = im.size
    edge = [(x, y) for x in range(w) for y in (0, h - 1)] + [(x, y) for y in range(h) for x in (0, w - 1)]
    seen, stack = set(), edge
    while stack:
        x, y = stack.pop()
        if (x, y) in seen or not (0 <= x < w and 0 <= y < h) or px[x, y][:3] not in colours:
            continue
        seen.add((x, y))
        stack += [(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)]
    for x, y in seen:
        px[x, y] = (0, 0, 0, 0)
    return im


def greenish(p):
    r, g, b, a = p
    return a > 0 and g > r + 25 and g > b + 25


def defringe(im, passes=2):
    """Take off the green edge: greenish pixels touching see-through (or the picture's border), twice over."""
    im = im.copy()
    px = im.load()
    w, h = im.size
    for _ in range(passes):
        kill = [(x, y) for y in range(h) for x in range(w)
                if greenish(px[x, y]) and any(not (0 <= x + dx < w and 0 <= y + dy < h) or px[x + dx, y + dy][3] == 0
                                              for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)))]
        for x, y in kill:
            px[x, y] = (0, 0, 0, 0)
    return im


def main():
    sheet = Image.open(os.path.join(ROOT, "assets", "tileset.png")).convert("RGBA")
    os.makedirs(OUT, exist_ok=True)
    cut_ground(tile(sheet, 2, 0), GRASS | GRASS_SHADOW).save(os.path.join(OUT, "tile_2_0.png"))
    # The castle is defringed as one picture, towers over rock, so the edge where they meet is judged whole.
    castle = Image.new("RGBA", (T, 2 * T))
    castle.alpha_composite(tile(sheet, 16, 0), (0, 0))
    castle.alpha_composite(tile(sheet, 16, 1), (0, T))
    castle = defringe(castle)
    castle.crop((0, 0, T, T)).save(os.path.join(OUT, "tile_16_0.png"))
    castle.crop((0, T, T, 2 * T)).save(os.path.join(OUT, "tile_16_1.png"))
    print("wrote", ", ".join(sorted(os.listdir(OUT))))


if __name__ == "__main__":
    main()
