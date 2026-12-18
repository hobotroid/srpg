"""Writes the bridge's map data into maps/ship.tscn from tools/art/bridge_layout.json (written by bridge_art.py).

It rewrites these and nothing else, so it can be rerun any time:
  - the root's PixelSize (the hall's size in pixels);
  - the positions of the PlayerStart, Console, FloorDisplay and ScreenPicture nodes (the Console and FloorDisplay nodes sit at
    their sort line: ConsoleObject.Lift below the picture's top, FloorDisplay.SortLift above it);
  - the tile_map_data of the Floor and Collidable layers (every cell on the dim tile, since GameMap.ApplyShipLighting
    swaps it for the lit twin while the ship is powered).
Godot's format: a uint16 version (0), then 12 bytes per cell: int16 col, int16 row, uint16 source (1), uint16 atlas x,
uint16 atlas y, uint16 alternative (0).

usage: python tools/art/bridge_map.py        (run from the project root)
"""
import base64
import json
import re
import struct
import sys

LAYOUT = 'tools/art/bridge_layout.json'
SCENE = 'maps/ship.tscn'


def pack(cells):
    data = struct.pack('<H', 0)
    for col, row, ax, ay in cells:
        data += struct.pack('<hhHHHH', col, row, 1, ax, ay, 0)
    return base64.b64encode(data).decode('ascii')


def layer_line(text, layer, cells):
    """text with the tile_map_data line of the TileMapLayer node `layer` replaced."""
    pat = re.compile(r'(\[node name="%s" type="TileMapLayer"[^\]]*\]\n)tile_map_data = PackedByteArray\("[^"]*"\)' % layer)
    new, n = pat.subn(lambda m: m.group(1) + 'tile_map_data = PackedByteArray("%s")' % pack(cells), text)
    if n != 1:
        sys.exit('%s: layer %s not found' % (SCENE, layer))
    return new


CONSOLE_LIFT = 16        # ConsoleObject.Lift
FLOOR_DISPLAY_SORT_LIFT = 48   # FloorDisplay.SortLift


def node_position(text, name, x, y):
    """text with the position line of the node `name` set to (x, y)."""
    pat = re.compile(r'(\[node name="%s" type="Node2D"[^\]]*\]\n)position = Vector2\(-?\d+, -?\d+\)' % name)
    new, n = pat.subn(lambda m: m.group(1) + 'position = Vector2(%d, %d)' % (x, y), text)
    if n != 1:
        sys.exit('%s: node %s not found' % (SCENE, name))
    return new


def main():
    lay = json.load(open(LAYOUT, encoding='utf8'))
    text = open(SCENE, encoding='utf8', newline='').read()
    crlf = '\r\n' in text
    text = text.replace('\r\n', '\n')
    w, h = lay['pixel_size']
    text, n = re.subn(r'^PixelSize = Vector2i\(\d+, \d+\)$', 'PixelSize = Vector2i(%d, %d)' % (w, h), text, flags=re.M)
    if n != 1:
        sys.exit('%s: PixelSize line not found' % SCENE)
    text = node_position(text, 'PlayerStart', *lay['player_start'])
    cx, cy = lay['console']['pos']
    text = node_position(text, 'Console', cx, cy + CONSOLE_LIFT)
    fx, fy = lay['floor_display']['pos']
    text = node_position(text, 'FloorDisplay', fx, fy - FLOOR_DISPLAY_SORT_LIFT)
    text = node_position(text, 'ScreenPicture', *lay['screen_picture']['pos'])
    text = layer_line(text, 'Floor', lay['floor'])
    text = layer_line(text, 'Collidable', lay['collidable'])
    if crlf:
        text = text.replace('\n', '\r\n')
    open(SCENE, 'w', encoding='utf8', newline='').write(text)
    print('%s: %dx%d, %d floor cells, %d collidable cells' % (SCENE, w, h, len(lay['floor']), len(lay['collidable'])))


if __name__ == '__main__':
    main()
