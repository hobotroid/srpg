# Town kit index

Made by `src/town.py` (`python -I town.py` from `src`; numpy + Pillow). Sheets in this folder: `town_farm.png`, `town_castle.png`, `town_port.png`, `town_port_boats.png`, `town_desert.png`, `town_snow.png`, `town_swamp.png`, `town_mine.png`, `town_props.png`, `town_linear.png`.

## Conventions

- Every function returns a `sprite.Sprite`; colours are pre-tone (`sprite.sheet()` tones them).
- **Anchor** `(ax, ay)`: the middle of the footprint's south edge, on the ground (for most buildings the foot of the facade; with a porch, the porch's front edge). Facades face south: the door is on the south side, so the road or path goes along the tile row just below the anchor.
- **foot** `(w, d)` in tiles: the true base rectangle of the walls, centred on `ax`, `d` tiles north of `ay`. Use it for collision; Carl walks in front of (south of) it. Porches and swamp stilt platforms are inside it.
- **door**: the tile column of the door, counted from the footprint's west column (0). The door tile is the tile in that column on the footprint's south row; Carl enters from the tile below it.
- **height**: how far it stands up (ridge or roof top, px); it drives the cast shadow. Spires and domes reach higher: `extra['top']` is the px from the anchor to the tip where set.
- **shadow**: `box` for buildings (the footprint swept up by height: it hugs the building), `shear` for upright props, `flat` for things lying on the ground or water (no shadow). No shadow is drawn into the images.
- Hanging signs stick out about 20 px past the wall corner on the side nearest the door; leave the tile beside that corner free (or put a lamp there).
- Every function takes `style` (farm, castle, port, desert, snow, swamp, mine) and a variant `v`: palette shades, width, roof shape, windows, chimneys, flower boxes and details change with `v` and are deterministic.
- Swamp buildings stand on stilts (24 px up): their footprint is the platform; foam rings mark the water around the posts.
- Linear pieces are one tile each, anchored at the tile's bottom middle (`ax = 24`, `ay = tile bottom`), so place them like tiles; see `town_linear.png` for assembled examples.

## Functions

### `house(style='farm', v=0, size='medium')`

A home. size: small (3 x 2 tiles, one storey), medium (4 x 2, or 3 x 2 on two storeys), large (5 x 3, two storeys).

Placement: Sizes: small 3x2 (or 2x2 in the swamp), medium 3x2 two storeys or 4x2, large 5-6x3. The door's column varies with v: read sprite.door.

| catalog key | args | sprite | foot (w,d) | height | door col | shadow | image w x h |
|---|---|---|---|---|---|---|---|
| farm/house | farm, 0, small | house small 0 | 3,2 | 121 | 0 | box | 159 x 225 |
| farm/house | farm, 1, small | house small 1 | 3,2 | 115 | 1 | box | 156 x 170 |
| farm/house | farm, 2, medium | house medium 2 | 3,2 | 178 | 1 | box | 159 x 282 |
| farm/house | farm, 3, medium | house medium 3 | 4,2 | 112 | 2 | box | 204 x 174 |
| farm/house | farm, 4, large | house large 4 | 6,3 | 137 | 2 | box | 300 x 232 |
| farm/house | farm, 5, large | house large 5 | 6,3 | 144 | 2 | box | 300 x 240 |
| castle/house | castle, 0, small | townhouse small 0 | 3,2 | 172 | 1 | box | 157 x 234 |
| castle/house | castle, 1, medium | townhouse medium 1 | 4,2 | 180 | 2 | box | 204 x 234 |
| castle/house | castle, 2, large | townhouse large 2 | 5,3 | 191 | 2 | box | 252 x 282 |
| castle/house | castle, 3, medium | townhouse medium 3 | 4,2 | 174 | 1 | box | 204 x 246 |
| port/house | port, 0, small | house small 0 | 3,2 | 120 | 2 | box | 157 x 191 |
| port/house | port, 1, medium | house medium 1 | 4,2 | 78 | 1 | box | 192 x 178 |
| port/house | port, 2, large | house large 2 | 5,3 | 200 | 2 | box | 253 x 282 |
| port/house | port, 3, medium | house medium 3 | 4,2 | 110 | 1 | box | 204 x 185 |
| desert/house | desert, 0, small | house small 0 | 3,2 | 78 | 0 | box | 144 x 178 |
| desert/house | desert, 1, medium | house medium 1 | 4,2 | 82 | 1 | box | 192 x 182 |
| desert/house | desert, 2, large | house large 2 | 5,3 | 138 | 2 | box | 242 x 286 |
| desert/house | desert, 3, medium | house medium 3 | 4,2 | 78 | 2 | box | 192 x 178 |
| snow/house | snow, 0, small | house small 0 | 3,2 | 123 | 1 | box | 156 x 226 |
| snow/house | snow, 1, medium | house medium 1 | 4,2 | 131 | 2 | box | 204 x 239 |
| snow/house | snow, 2, large | house large 2 | 5,3 | 151 | 2 | box | 252 x 287 |
| snow/house | snow, 3, medium | house medium 3 | 4,2 | 130 | 2 | box | 204 x 182 |
| swamp/house | swamp, 0, small | house small 0 | 2,2 | 153 | 1 | box | 110 x 205 |
| swamp/house | swamp, 1, medium | house medium 1 | 3,2 | 151 | 1 | box | 156 x 206 |
| swamp/house | swamp, 2, large | house large 2 | 4,2 | 135 | 2 | box | 205 x 210 |
| swamp/house | swamp, 3, medium | house medium 3 | 3,2 | 141 | 1 | box | 157 x 198 |
| mine/house | mine, 0, small | house small 0 | 3,2 | 115 | 0 | box | 159 x 219 |
| mine/house | mine, 1, medium | house medium 1 | 4,2 | 131 | 1 | box | 207 x 235 |
| mine/house | mine, 2, large | house large 2 | 5,3 | 197 | 2 | box | 252 x 294 |
| mine/house | mine, 3, medium | house medium 3 | 4,2 | 117 | 2 | box | 204 x 178 |

### `inn(style='farm', v=0)`

The inn: two storeys, a bed on its sign, flowers at the windows, a lantern by the door.

Placement: Double door, lantern, bed sign on the corner nearest the door.

| catalog key | args | sprite | foot (w,d) | height | door col | shadow | image w x h |
|---|---|---|---|---|---|---|---|
| farm/inn | farm, 0 | inn 0 | 5,3 | 203 | 2 | box | 264 x 294 |
| farm/inn | farm, 1 | inn 1 | 6,3 | 201 | 3 | box | 312 x 298 |
| castle/inn | castle, 0 | inn 0 | 5,3 | 203 | 2 | box | 264 x 298 |
| castle/inn | castle, 1 | inn 1 | 6,3 | 191 | 3 | box | 312 x 285 |
| port/inn | port, 0 | inn 0 | 5,3 | 197 | 1 | box | 266 x 278 |
| port/inn | port, 1 | inn 1 | 6,3 | 203 | 2 | box | 313 x 299 |
| desert/inn | desert, 0 | inn 0 | 5,3 | 138 | 2 | box | 259 x 286 |
| desert/inn | desert, 1 | inn 1 | 6,3 | 134 | 3 | box | 307 x 282 |
| snow/inn | snow, 0 | inn 0 | 5,3 | 200 | 3 | box | 264 x 276 |
| snow/inn | snow, 1 | inn 1 | 6,3 | 201 | 2 | box | 313 x 329 |
| swamp/inn | swamp, 0 | inn 0 | 5,3 | 220 | 3 | box | 264 x 299 |
| swamp/inn | swamp, 1 | inn 1 | 6,3 | 228 | 2 | box | 313 x 307 |
| mine/inn | mine, 0 | inn 0 | 5,3 | 203 | 3 | box | 264 x 282 |
| mine/inn | mine, 1 | inn 1 | 6,3 | 192 | 2 | box | 313 x 278 |

### `item_shop(style='farm', v=0)`

The item shop: a display window under a striped awning, a potion flask on its sign, goods outside.

Placement: Display window with an awning and a goods table; potion-flask sign.

| catalog key | args | sprite | foot (w,d) | height | door col | shadow | image w x h |
|---|---|---|---|---|---|---|---|
| farm/item_shop | farm, 0 | item shop 0 | 4,2 | 120 | 1 | box | 217 x 189 |
| farm/item_shop | farm, 1 | item shop 1 | 4,2 | 118 | 2 | box | 216 x 187 |
| castle/item_shop | castle, 0 | item shop 0 | 4,2 | 116 | 1 | box | 217 x 178 |
| castle/item_shop | castle, 1 | item shop 1 | 4,2 | 119 | 2 | box | 216 x 187 |
| port/item_shop | port, 0 | item shop 0 | 4,2 | 119 | 1 | box | 217 x 192 |
| port/item_shop | port, 1 | item shop 1 | 4,2 | 120 | 2 | box | 216 x 187 |
| desert/item_shop | desert, 0 | item shop 0 | 4,2 | 82 | 1 | box | 211 x 182 |
| desert/item_shop | desert, 1 | item shop 1 | 4,2 | 82 | 2 | box | 210 x 182 |
| snow/item_shop | snow, 0 | item shop 0 | 4,2 | 128 | 1 | box | 217 x 236 |
| snow/item_shop | snow, 1 | item shop 1 | 4,2 | 128 | 2 | box | 216 x 180 |
| swamp/item_shop | swamp, 0 | item shop 0 | 4,2 | 152 | 1 | box | 217 x 227 |
| swamp/item_shop | swamp, 1 | item shop 1 | 4,2 | 139 | 2 | box | 216 x 202 |
| mine/item_shop | mine, 0 | item shop 0 | 4,2 | 116 | 1 | box | 217 x 191 |
| mine/item_shop | mine, 1 | item shop 1 | 4,2 | 117 | 2 | box | 216 x 191 |

### `weapon_shop(style='farm', v=0)`

The weapon shop: a stone-footed workshop, a sword on its sign, a rack of spears and swords outside.

Placement: Weapon rack by the door; sword sign. Farm towns have separate weapon and armour shops.

| catalog key | args | sprite | foot (w,d) | height | door col | shadow | image w x h |
|---|---|---|---|---|---|---|---|
| farm/weapon_shop | farm, 0 | weapon shop 0 | 4,2 | 128 | 1 | box | 218 x 201 |
| farm/weapon_shop | farm, 1 | weapon shop 1 | 4,2 | 126 | 2 | box | 216 x 199 |

### `armor_shop(style='farm', v=0)`

The armour shop: a shield on its sign, an armour stand by the door.

Placement: Armour stand by the door; shield sign.

| catalog key | args | sprite | foot (w,d) | height | door col | shadow | image w x h |
|---|---|---|---|---|---|---|---|
| farm/armor_shop | farm, 0 | armour shop 0 | 4,2 | 129 | 2 | box | 216 x 195 |
| farm/armor_shop | farm, 1 | armour shop 1 | 4,2 | 127 | 1 | box | 218 x 179 |

### `magic_shop(style='farm', v=0)`

The star-chart shop (magic): a little observatory dome on the roof, a star window, a star on its sign.

Placement: The star-chart shop: an observatory dome with a telescope on the roof; star sign.

| catalog key | args | sprite | foot (w,d) | height | door col | shadow | image w x h |
|---|---|---|---|---|---|---|---|
| farm/magic_shop | farm, 0 | star charts 0 | 4,3 | 144 | 1 | box | 217 x 228 |
| farm/magic_shop | farm, 1 | star charts 1 | 4,3 | 153 | 2 | box | 216 x 237 |

### `tavern(style='farm', v=0)`

The tavern: wide and low, warm lit windows, a mug on its sign, barrels and a bench outside.

Placement: Lit windows, barrels, mug sign.

| catalog key | args | sprite | foot (w,d) | height | door col | shadow | image w x h |
|---|---|---|---|---|---|---|---|
| farm/tavern | farm, 0 | tavern 0 | 5,3 | 146 | 3 | box | 264 x 241 |
| farm/tavern | farm, 1 | tavern 1 | 5,3 | 209 | 2 | box | 264 x 305 |

### `church(style='farm', v=0)`

The chapel: a gable to the street, an arched double door, tall windows, a bell tower on the ridge with the sun (or a star) on its spire.

Placement: Farm/castle/mine: chapel with a belfry and spire (sun or star, no cross); desert: domed temple; port: whitewashed chapel with a blue dome; snow: log lodge shrine; swamp: shrine on stilts. extra['top'] = px from the anchor to the spire/dome tip.

| catalog key | args | sprite | foot (w,d) | height | door col | shadow | image w x h |
|---|---|---|---|---|---|---|---|
| farm/church | farm, 0 | chapel 0 | 3,3 | 140 | 1 | box | 159 x 292 |
| farm/church | farm, 1 | chapel 1 | 5,3 | 158 | 2 | box | 255 x 310 |
| castle/church | castle, 0 | chapel 0 | 5,3 | 158 | 2 | box | 255 x 310 |
| castle/church | castle, 1 | chapel 1 | 5,3 | 158 | 2 | box | 255 x 310 |
| port/church | port, 0 | chapel 0 | 3,2 | 98 | 1 | box | 144 x 204 |
| port/church | port, 1 | chapel 1 | 3,2 | 98 | 1 | box | 144 x 204 |
| desert/church | desert, 0 | temple 0 | 5,3 | 100 | 2 | box | 240 x 248 |
| desert/church | desert, 1 | temple 1 | 5,3 | 100 | 2 | box | 240 x 248 |
| snow/church | snow, 0 | lodge shrine 0 | 5,3 | 206 | 2 | box | 255 x 348 |
| snow/church | snow, 1 | lodge shrine 1 | 5,3 | 206 | 2 | box | 255 x 348 |
| swamp/church | swamp, 0 | stilt shrine 0 | 3,2 | 158 | 1 | box | 166 x 262 |
| swamp/church | swamp, 1 | stilt shrine 1 | 3,2 | 158 | 1 | box | 166 x 262 |
| mine/church | mine, 0 | chapel 0 | 3,3 | 140 | 1 | box | 159 x 292 |
| mine/church | mine, 1 | chapel 1 | 5,3 | 158 | 2 | box | 255 x 310 |

### `elder_house(style='farm', v=0)`

The elder's house: the biggest home, two storeys behind a porch.

Placement: Two storeys with a porch (24 px deep) across the front: the porch is inside the footprint.

| catalog key | args | sprite | foot (w,d) | height | door col | shadow | image w x h |
|---|---|---|---|---|---|---|---|
| farm/elder_house | farm, 0 | elder house 0 | 6,3 | 195 | 2 | box | 301 x 304 |
| farm/elder_house | farm, 1 | elder house 1 | 6,3 | 185 | 3 | box | 301 x 289 |

### `barn(style='farm', v=0)`

A barn: board walls, a gambrel (or plain) gable to the front, a big double door with braces, a hay loft.

Placement: Big double door (two tiles' worth) - the door column is the opening's middle.

| catalog key | args | sprite | foot (w,d) | height | door col | shadow | image w x h |
|---|---|---|---|---|---|---|---|
| farm/barn | farm, 0 | barn 0 | 5,3 | 190 | 2 | box | 257 x 339 |
| farm/barn | farm, 1 | barn 1 | 5,3 | 166 | 2 | box | 255 x 315 |

### `smith(style='farm', v=0)`

The smithy (weapons and armour together): an anvil on its sign, a forge chimney that smokes, a rack of blades and an armour stand outside.

Placement: The regions' combined weapons-and-armour shop: forge chimney (smoking), rack, armour stand, anvil; anvil sign.

| catalog key | args | sprite | foot (w,d) | height | door col | shadow | image w x h |
|---|---|---|---|---|---|---|---|
| castle/smith | castle, 0 | smithy 0 | 5,3 | 197 | 1 | box | 265 x 328 |
| castle/smith | castle, 1 | smithy 1 | 5,3 | 195 | 3 | box | 264 x 326 |
| port/smith | port, 0 | smithy 0 | 5,2 | 122 | 1 | box | 265 x 229 |
| port/smith | port, 1 | smithy 1 | 5,2 | 126 | 3 | box | 264 x 233 |
| desert/smith | desert, 0 | smithy 0 | 5,2 | 86 | 1 | box | 259 x 227 |
| desert/smith | desert, 1 | smithy 1 | 5,2 | 86 | 3 | box | 261 x 227 |
| snow/smith | snow, 0 | smithy 0 | 5,2 | 132 | 1 | box | 265 x 239 |
| snow/smith | snow, 1 | smithy 1 | 5,2 | 131 | 3 | box | 264 x 238 |
| swamp/smith | swamp, 0 | smithy 0 | 5,2 | 146 | 1 | box | 265 x 253 |
| swamp/smith | swamp, 1 | smithy 1 | 5,2 | 152 | 3 | box | 264 x 259 |
| mine/smith | mine, 0 | smithy 0 | 5,2 | 119 | 1 | box | 265 x 226 |
| mine/smith | mine, 1 | smithy 1 | 5,2 | 123 | 3 | box | 264 x 230 |

### `library(style='castle', v=0)`

The capital's library: a wide stone hall, tall arched windows, a columned porch, a book on its sign, a little observatory dome on the roof.

Placement: Castle library: columns, tall windows, an observatory turret; book sign.

| catalog key | args | sprite | foot (w,d) | height | door col | shadow | image w x h |
|---|---|---|---|---|---|---|---|
| castle/library | castle, 0 | library 0 | 6,3 | 164 | 3 | box | 301 x 251 |
| castle/library | castle, 1 | library 1 | 6,3 | 164 | 3 | box | 301 x 251 |

### `banner(style='castle', v=0)`

A banner on a tall pole: a pennant with a star.

| catalog key | args | sprite | foot (w,d) | height | door col | shadow | image w x h |
|---|---|---|---|---|---|---|---|
| castle/banner | castle, 0 | banner | 1,1 | 108 |  | shear | 48 x 110 |
| castle/banner | castle, 1 | banner | 1,1 | 108 |  | shear | 48 x 110 |
| castle/banner | castle, 2 | banner | 1,1 | 108 |  | shear | 48 x 110 |

### `guard_post(style='castle', v=0)`

A sentry box: a little stone booth with a slate roof, a halberd leaning by it.

| catalog key | args | sprite | foot (w,d) | height | door col | shadow | image w x h |
|---|---|---|---|---|---|---|---|
| castle/guard_post | castle, 0 | guard post | 1,1 | 88 |  | shear | 56 x 105 |

### `warehouse(style='port', v=0)`

A harbour warehouse: wide board walls, a big sliding door, a hoist beam, crates stacked outside.

Placement: Port warehouse: sliding door, hoist beam; fish sign.

| catalog key | args | sprite | foot (w,d) | height | door col | shadow | image w x h |
|---|---|---|---|---|---|---|---|
| port/warehouse | port, 0 | warehouse 0 | 6,3 | 162 | 2 | box | 312 x 239 |
| port/warehouse | port, 1 | warehouse 1 | 6,3 | 162 | 3 | box | 313 x 239 |

### `fish_rack(style='port', v=0)`

A drying rack: two A-frames, a pole, fish hung in a row.

| catalog key | args | sprite | foot (w,d) | height | door col | shadow | image w x h |
|---|---|---|---|---|---|---|---|
| port/fish_rack | port, 0 | fish rack | 2,1 | 50 |  | shear | 96 x 51 |
| port/fish_rack | port, 1 | fish rack | 2,1 | 50 |  | shear | 96 x 51 |

### `nets(style='port', v=0)`

Fishing nets hung over a pole to dry, floats along their edge.

| catalog key | args | sprite | foot (w,d) | height | door col | shadow | image w x h |
|---|---|---|---|---|---|---|---|
| port/nets | port, 0 | nets | 2,1 | 48 |  | shear | 96 x 49 |

### `rowboat(style='port', v=0)`

A rowboat afloat, seen from above at the steep 3/4 angle: hull, thwarts, oars. Lies on water (flat).

Placement: Lies on water; flat shadow (none). Anchor at the hull's south side.

| catalog key | args | sprite | foot (w,d) | height | door col | shadow | image w x h |
|---|---|---|---|---|---|---|---|
| port/rowboat | port, 0 | rowboat | 2,1 | 0 |  | flat | 100 x 52 |
| port/rowboat | port, 1 | rowboat | 2,1 | 0 |  | flat | 100 x 52 |
| port/rowboat | port, 2 | rowboat | 2,1 | 0 |  | flat | 100 x 52 |

### `sailboat(style='port', v=0)`

A small sailing boat afloat: a hull, a mast, a triangular sail. Lies on water (flat).

Placement: Lies on water; the mast stands up about two tiles but the sprite casts no shadow (flat).

| catalog key | args | sprite | foot (w,d) | height | door col | shadow | image w x h |
|---|---|---|---|---|---|---|---|
| port/sailboat | port, 0 | sailboat | 3,1 | 0 |  | flat | 144 x 138 |
| port/sailboat | port, 1 | sailboat | 3,1 | 0 |  | flat | 144 x 138 |
| port/sailboat | port, 2 | sailboat | 3,1 | 0 |  | flat | 144 x 138 |

### `tent(style='desert', v=0)`

A nomad tent: striped cloth over poles, its front flap open.

| catalog key | args | sprite | foot (w,d) | height | door col | shadow | image w x h |
|---|---|---|---|---|---|---|---|
| desert/tent | desert, 0 | tent | 2,2 | 64 |  | shear | 120 x 96 |
| desert/tent | desert, 1 | tent | 2,2 | 64 |  | shear | 120 x 96 |
| desert/tent | desert, 2 | tent | 2,2 | 64 |  | shear | 120 x 96 |

### `bazaar_stall(style='desert', v=0)`

A bazaar stall: rugs and pots under a bright cloth awning on poles.

| catalog key | args | sprite | foot (w,d) | height | door col | shadow | image w x h |
|---|---|---|---|---|---|---|---|
| desert/bazaar_stall | desert, 0 | bazaar stall | 2,1 | 44 |  | box | 105 x 85 |
| desert/bazaar_stall | desert, 1 | bazaar stall | 2,1 | 44 |  | box | 105 x 85 |
| desert/bazaar_stall | desert, 2 | bazaar stall | 2,1 | 44 |  | box | 105 x 85 |

### `sled(style='snow', v=0)`

A wooden sled with curled runners, a bundle of wood on it.

| catalog key | args | sprite | foot (w,d) | height | door col | shadow | image w x h |
|---|---|---|---|---|---|---|---|
| snow/sled | snow, 0 | sled | 1,1 | 22 |  | shear | 68 x 27 |
| snow/sled | snow, 1 | sled | 1,1 | 22 |  | shear | 68 x 29 |

### `woodpile(style='farm', v=0)`

Split logs stacked in a pyramid, a chopping block with an axe.

| catalog key | args | sprite | foot (w,d) | height | door col | shadow | image w x h |
|---|---|---|---|---|---|---|---|
| snow/woodpile | snow, 0 | woodpile | 1,1 | 26 |  | shear | 56 x 30 |
| snow/woodpile | snow, 1 | woodpile | 1,1 | 26 |  | shear | 56 x 30 |
| props/woodpile | farm, 0 | woodpile | 1,1 | 26 |  | shear | 56 x 30 |
| props/woodpile | farm, 1 | woodpile | 1,1 | 26 |  | shear | 56 x 30 |
| props/woodpile | farm, 2 | woodpile | 1,1 | 26 |  | shear | 56 x 30 |

### `lantern_post(style='swamp', v=0)`

A crooked pole with paper lanterns, standing in the shallows or on a bank.

| catalog key | args | sprite | foot (w,d) | height | door col | shadow | image w x h |
|---|---|---|---|---|---|---|---|
| swamp/lantern_post | swamp, 0 | lantern post | 1,1 | 82 |  | shear | 48 x 82 |

### `headframe(style='mine', v=0)`

The mine's headframe: a tall timber A-frame over the shaft with the hoist's wheel on top, the shaft house at its foot. Two tiles wide, about five tall.

Placement: Two tiles wide, about five tall; the shaft house's door is at its foot (south).

| catalog key | args | sprite | foot (w,d) | height | door col | shadow | image w x h |
|---|---|---|---|---|---|---|---|
| mine/headframe | mine, 0 | headframe | 2,2 | 230 |  | shear | 106 x 233 |

### `water_tower(style='mine', v=0)`

A water tower: a banded wooden tank with a conical cap on four splayed legs. About four tiles tall.

Placement: About four tiles tall; place it at the edge of town so it doesn't hide doors.

| catalog key | args | sprite | foot (w,d) | height | door col | shadow | image w x h |
|---|---|---|---|---|---|---|---|
| mine/water_tower | mine, 0 | water tower | 2,2 | 190 |  | shear | 96 x 195 |

### `ore_cart(style='mine', v=0)`

A mine cart on its wheels, heaped with ore.

| catalog key | args | sprite | foot (w,d) | height | door col | shadow | image w x h |
|---|---|---|---|---|---|---|---|
| mine/ore_cart | mine, 0 | ore cart | 1,1 | 34 |  | shear | 48 x 34 |
| mine/ore_cart | mine, 1 | ore cart | 1,1 | 34 |  | shear | 48 x 34 |

### `rail(style='mine', v=0, kind='ew')`

A piece of mine rail lying on the ground, one tile: kind ew | ns | end_e | end_w. Tiles seamlessly.

Placement: Flat, one tile; ew rails run along the tile's middle.

| catalog key | args | sprite | foot (w,d) | height | door col | shadow | image w x h |
|---|---|---|---|---|---|---|---|
| mine/rail | mine, 0, ew | rail ew | 1,1 | 0 |  | flat | 48 x 48 |
| mine/rail | mine, 0, ns | rail ns | 1,1 | 0 |  | flat | 48 x 48 |
| mine/rail | mine, 0, end_e | rail end_e | 1,1 | 0 |  | flat | 48 x 48 |
| mine/rail | mine, 0, end_w | rail end_w | 1,1 | 0 |  | flat | 48 x 48 |

### `well(style='farm', v=0)`

A stone well with a little roof, a crank and a bucket.

| catalog key | args | sprite | foot (w,d) | height | door col | shadow | image w x h |
|---|---|---|---|---|---|---|---|
| props/well | farm, 0 | well 0 | 1,1 | 62 |  | shear | 49 x 79 |
| props/well | farm, 1 | well 1 | 1,1 | 62 |  | shear | 49 x 79 |
| props/well | farm, 2 | well 2 | 1,1 | 62 |  | shear | 49 x 79 |

### `fountain(style='farm', v=0)`

A round fountain two tiles across: a stone basin, a pedestal with a bowl, a jet of water.

Placement: Flat (no cast shadow) - its basin is round; 2x2.

| catalog key | args | sprite | foot (w,d) | height | door col | shadow | image w x h |
|---|---|---|---|---|---|---|---|
| props/fountain | farm, 0 | fountain 0 | 2,2 | 0 |  | flat | 96 x 115 |
| props/fountain | farm, 1 | fountain 1 | 2,2 | 0 |  | flat | 96 x 115 |
| props/fountain | farm, 2 | fountain 2 | 2,2 | 0 |  | flat | 96 x 115 |

### `statue(style='farm', v=0)`

A statue on a plinth. Even v: an astronomer raising a telescope; odd v: an armillary sphere.

| catalog key | args | sprite | foot (w,d) | height | door col | shadow | image w x h |
|---|---|---|---|---|---|---|---|
| props/statue | farm, 0 | statue 0 | 1,1 | 86 |  | shear | 48 x 85 |
| props/statue | farm, 1 | statue 1 | 1,1 | 80 |  | shear | 48 x 80 |

### `market_stall(style='farm', v=0)`

A market stall two tiles wide: a counter of goods under a striped awning on posts.

Placement: Box shadow, 2x1; goods vary with v (fruit, bread, fish, pots, cloth, vegetables).

| catalog key | args | sprite | foot (w,d) | height | door col | shadow | image w x h |
|---|---|---|---|---|---|---|---|
| props/market_stall | farm, 0 | stall fruit | 2,1 | 44 |  | box | 105 x 85 |
| props/market_stall | farm, 1 | stall bread | 2,1 | 44 |  | box | 105 x 85 |
| props/market_stall | farm, 2 | stall fish | 2,1 | 44 |  | box | 105 x 85 |
| props/market_stall | farm, 3 | stall pots | 2,1 | 44 |  | box | 105 x 85 |
| props/market_stall | farm, 4 | stall cloth | 2,1 | 44 |  | box | 105 x 85 |
| props/market_stall | farm, 5 | stall veg | 2,1 | 44 |  | box | 105 x 85 |

### `notice_board(style='farm', v=0)`

A notice board on two posts with a little roof, papers pinned to it.

| catalog key | args | sprite | foot (w,d) | height | door col | shadow | image w x h |
|---|---|---|---|---|---|---|---|
| props/notice_board | farm, 0 | notice board | 1,1 | 64 |  | shear | 51 x 65 |
| props/notice_board | farm, 1 | notice board | 1,1 | 64 |  | shear | 51 x 65 |
| props/notice_board | farm, 2 | notice board | 1,1 | 64 |  | shear | 51 x 65 |

### `lamp_post(style='farm', v=0)`

A lamp post: a wooden post with a hanging lantern (farm, swamp, snow, mine) or an iron one (castle, port, desert).

Placement: Wooden post with a hanging lantern (farm, swamp, snow, mine) or an iron lamp (castle, port, desert).

| catalog key | args | sprite | foot (w,d) | height | door col | shadow | image w x h |
|---|---|---|---|---|---|---|---|
| props/lamp_post | farm, 0 | lamp post | 1,1 | 65 |  | shear | 48 x 65 |
| props/lamp_post | castle, 0 | lamp post | 1,1 | 81 |  | shear | 48 x 82 |
| props/lamp_post | snow, 1 | lamp post | 1,1 | 65 |  | shear | 48 x 65 |

### `bench(style='farm', v=0)`

A wooden bench with a back.

| catalog key | args | sprite | foot (w,d) | height | door col | shadow | image w x h |
|---|---|---|---|---|---|---|---|
| props/bench | farm, 0 | bench | 1,1 | 26 |  | shear | 48 x 27 |
| props/bench | farm, 1 | bench | 1,1 | 26 |  | shear | 48 x 27 |
| props/bench | farm, 2 | bench | 1,1 | 26 |  | shear | 48 x 27 |

### `flower_bed(style='farm', v=0, w=2)`

A planted bed lying on the ground: a border, soil, rows of flowers. w tiles long.

Placement: Flat, w tiles wide (default 2).

| catalog key | args | sprite | foot (w,d) | height | door col | shadow | image w x h |
|---|---|---|---|---|---|---|---|
| props/flower_bed | farm, 0 | flower bed | 2,1 | 0 |  | flat | 96 x 39 |
| props/flower_bed | farm, 1 | flower bed | 2,1 | 0 |  | flat | 96 x 39 |
| props/flower_bed | farm, 2 | flower bed | 2,1 | 0 |  | flat | 96 x 39 |

### `crates(style='farm', v=0)`

Two or three wooden crates, stacked.

| catalog key | args | sprite | foot (w,d) | height | door col | shadow | image w x h |
|---|---|---|---|---|---|---|---|
| props/crates | farm, 0 | crates | 1,1 | 40 |  | shear | 48 x 41 |
| props/crates | farm, 1 | crates | 1,1 | 20 |  | shear | 48 x 22 |
| props/crates | farm, 2 | crates | 1,1 | 40 |  | shear | 48 x 41 |

### `barrels(style='farm', v=0)`

Two or three barrels.

| catalog key | args | sprite | foot (w,d) | height | door col | shadow | image w x h |
|---|---|---|---|---|---|---|---|
| props/barrels | farm, 0 | barrels | 1,1 | 34 |  | shear | 48 x 34 |
| props/barrels | farm, 1 | barrels | 1,1 | 20 |  | shear | 48 x 21 |
| props/barrels | farm, 2 | barrels | 1,1 | 34 |  | shear | 48 x 34 |

### `sacks(style='farm', v=0)`

Three or four grain sacks slumped together.

| catalog key | args | sprite | foot (w,d) | height | door col | shadow | image w x h |
|---|---|---|---|---|---|---|---|
| props/sacks | farm, 0 | sacks | 1,1 | 20 |  | shear | 48 x 21 |
| props/sacks | farm, 1 | sacks | 1,1 | 20 |  | shear | 48 x 29 |
| props/sacks | farm, 2 | sacks | 1,1 | 20 |  | shear | 48 x 21 |

### `cart(style='farm', v=0)`

A two-wheeled hand cart seen from the side, loaded with hay, sacks or pumpkins.

| catalog key | args | sprite | foot (w,d) | height | door col | shadow | image w x h |
|---|---|---|---|---|---|---|---|
| props/cart | farm, 0 | cart hay | 2,1 | 40 |  | shear | 96 x 49 |
| props/cart | farm, 1 | cart sacks | 2,1 | 40 |  | shear | 96 x 47 |
| props/cart | farm, 2 | cart pumpkins | 2,1 | 40 |  | shear | 96 x 46 |
| props/cart | farm, 3 | cart empty | 2,1 | 40 |  | shear | 96 x 41 |

### `laundry_line(style='farm', v=0)`

Two posts two tiles apart, a sagging line, washing hung out to dry.

| catalog key | args | sprite | foot (w,d) | height | door col | shadow | image w x h |
|---|---|---|---|---|---|---|---|
| props/laundry_line | farm, 0 | laundry line | 2,1 | 56 |  | shear | 98 x 57 |
| props/laundry_line | farm, 1 | laundry line | 2,1 | 56 |  | shear | 98 x 57 |
| props/laundry_line | farm, 2 | laundry line | 2,1 | 56 |  | shear | 98 x 57 |

### `haystack(style='farm', v=0)`

A round stack of hay: straight sides, a domed top with a pole through it, a skirt of loose hay.

| catalog key | args | sprite | foot (w,d) | height | door col | shadow | image w x h |
|---|---|---|---|---|---|---|---|
| props/haystack | farm, 0 | haystack | 1,1 | 50 |  | shear | 49 x 61 |
| props/haystack | farm, 1 | haystack | 1,1 | 49 |  | shear | 48 x 60 |
| props/haystack | farm, 2 | haystack | 1,1 | 53 |  | shear | 49 x 64 |

### `signpost(style='farm', v=0)`

A signpost with two arrow boards.

| catalog key | args | sprite | foot (w,d) | height | door col | shadow | image w x h |
|---|---|---|---|---|---|---|---|
| props/signpost | farm, 0 | signpost | 1,1 | 58 |  | shear | 48 x 59 |
| props/signpost | farm, 1 | signpost | 1,1 | 58 |  | shear | 48 x 59 |
| props/signpost | farm, 2 | signpost | 1,1 | 58 |  | shear | 48 x 59 |

### `fence(kind='ew', style='farm', v=0)`

A wooden fence piece, one tile: ew | ns | ne | nw | se | sw (corners, named by their two arms) | end_e | end_w | gate (east-west: two tall posts, the leaf swung open inward; Carl walks through it). East-west fences stand on the tile's south edge; north-south fences run up the tile's middle (x = 24); a corner post stands at the tile's bottom middle. Posts are 48 px apart.

Placement: Tiles seamlessly: east-west pieces on the tile's south edge, north-south up its middle, corner posts at the tile's bottom middle. Corners are named by their arms (se = the north-west corner of a pen). gate: walkable.

| catalog key | args | sprite | foot (w,d) | height | door col | shadow | image w x h |
|---|---|---|---|---|---|---|---|
| linear/fence | ew | fence ew | 1,1 | 24 |  | shear | 48 x 82 |
| linear/fence | ns | fence ns | 1,1 | 0 |  | flat | 48 x 82 |
| linear/fence | ne | fence ne | 1,1 | 24 |  | shear | 48 x 82 |
| linear/fence | nw | fence nw | 1,1 | 24 |  | shear | 48 x 82 |
| linear/fence | se | fence se | 1,1 | 24 |  | shear | 48 x 82 |
| linear/fence | sw | fence sw | 1,1 | 24 |  | shear | 48 x 82 |
| linear/fence | end_e | fence end_e | 1,1 | 24 |  | shear | 48 x 82 |
| linear/fence | end_w | fence end_w | 1,1 | 24 |  | shear | 48 x 82 |
| linear/fence | gate | fence gate | 1,1 | 24 |  | shear | 48 x 82 |

### `hedge(kind='ew', style='farm', v=0)`

A clipped hedge, one tile: ew | ns | ne | nw | se | sw (corners by their arms) | end_e | end_w. 28 px tall, 20 px thick. East-west hedges stand along the tile's south edge, north-south ones up its middle.

Placement: Tiles seamlessly like the fence: 28 px tall, 20 px thick. Leave a gap (end_e / end_w) to walk in.

| catalog key | args | sprite | foot (w,d) | height | door col | shadow | image w x h |
|---|---|---|---|---|---|---|---|
| linear/hedge | ew | hedge ew | 1,1 | 28 |  | shear | 48 x 88 |
| linear/hedge | ns | hedge ns | 1,1 | 0 |  | flat | 48 x 88 |
| linear/hedge | ne | hedge ne | 1,1 | 28 |  | shear | 48 x 88 |
| linear/hedge | nw | hedge nw | 1,1 | 28 |  | shear | 48 x 88 |
| linear/hedge | se | hedge se | 1,1 | 28 |  | shear | 48 x 88 |
| linear/hedge | sw | hedge sw | 1,1 | 28 |  | shear | 48 x 88 |
| linear/hedge | end_e | hedge end_e | 1,1 | 28 |  | shear | 48 x 88 |
| linear/hedge | end_w | hedge end_w | 1,1 | 28 |  | shear | 48 x 88 |

### `town_wall(kind='ew', style='castle', v=0)`

The capital's stone wall, one tile thick and 96 px tall, its wall-walk crenellated: ew | ns | tower (a round tower for corners and ends, taller, with a slate cone) | gate (three tiles wide: an arch with a raised portcullis under a gatehouse). The front face stands on the tile's south edge; a north-south run's pieces each draw their top and their south face, so with y-sorting a run shows one walk and, at its south end, one face.

Placement: One tile thick, 96 px tall, wall-walk with merlons. ew pieces stand on the tile's south edge. A north-south run: every piece draws its walk and its south face; y-sorted, the run shows one walk and one face at its south end. tower: round, for corners and ends. gate: 3 tiles, the middle tile is the way through.

| catalog key | args | sprite | foot (w,d) | height | door col | shadow | image w x h |
|---|---|---|---|---|---|---|---|
| linear/town_wall | ew | wall ew | 1,1 | 96 |  | box | 48 x 170 |
| linear/town_wall | ns | wall ns | 1,1 | 96 |  | box | 48 x 170 |
| linear/town_wall | tower | wall tower | 1,1 | 126 |  | box | 67 x 234 |
| linear/town_wall | gate | town gate | 3,1 | 120 | 1 | box | 144 x 246 |

### `pier(kind='ew', style='port', v=0)`

A wooden pier or boardwalk on posts in the water, its deck 8 px above the water, one tile: ew | ns | cross (a full square, for corners, T and X joins) | end_e | end_w | end_s (the seaward end of a north-south pier). North-south piers are 36 px wide in the tile's middle; east-west boardwalks fill the tile. Lies flat (no shadow).

Placement: Flat, no shadow; the deck stands 8 px above the water. cross for corners and T joins. A north-south pier is 36 px wide, an east-west boardwalk fills its tile.

| catalog key | args | sprite | foot (w,d) | height | door col | shadow | image w x h |
|---|---|---|---|---|---|---|---|
| linear/pier | ew | pier ew | 1,1 | 0 |  | flat | 48 x 58 |
| linear/pier | ns | pier ns | 1,1 | 0 |  | flat | 48 x 58 |
| linear/pier | cross | pier cross | 1,1 | 0 |  | flat | 48 x 58 |
| linear/pier | end_e | pier end_e | 1,1 | 0 |  | flat | 48 x 58 |
| linear/pier | end_w | pier end_w | 1,1 | 0 |  | flat | 48 x 58 |
| linear/pier | end_s | pier end_s | 1,1 | 0 |  | flat | 48 x 58 |
