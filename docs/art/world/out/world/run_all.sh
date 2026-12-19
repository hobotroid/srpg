#!/bin/sh
# the whole world: build + full render, then the ground-only render for Mode 7
cd "$(dirname "$0")/../../src"
python -I world.py > ../out/world/render.log 2>&1 || exit 1
python -I render_terra.py ../out/world/world.pkl ../out/world/world_ground.png 0 0 17088 9600 --chunk=1632 --workers=8 --small=8 --ground=1 > ../out/world/render_ground.log 2>&1
