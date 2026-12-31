# Building variety: shared contract (rounds 1-3 of BUILDING_VARIETY_PLAN.md)

Lead: Claude main session. Only the lead edits the map, runs the editor, the game, a build or the GPU, edits HANDOFF.md or commits. Helpers write only their own files in `Tools/Gfx/variety/` (and `Tools/Gfx/Textures/` where named) and never change existing files.

## Data that exists
- `Tools/Downtown/shells.json`: list of 1,985 buildings `{id, roof, outline}`. Metres, closed ring. Multiply by 100 for Unreal cm. Same x, y axes as Unreal. `id` = `object_id` in `Tools/Downtown/Source/footprints.json` (which has `land_coordinate`). `roof` is absolute height. Index in this list = building index `b` everywhere.
- `Tools/Downtown/district.json` -> `extension.Stone` / `.Slate`: the boxes made from them (cm). Wall floor is 5 m below the lowest ground, so ground = floor + 500 cm. See `Tools/Downtown/build.py` 170-215 and `Tools/Gfx/geo45.py` 45-75 for reading walls and their winding.
- Inner Yaletown (`district.json` -> `meshes`) is a separate, protected area. Do not touch or cover it, nor Mainland and Hamilton Streets.
- `Tools/Downtown/street_ground12.py` `RoadSurface`: road height and position. `Tools/Gfx/geo46.py` shows a finished example of generating and chunking geometry.

## buildings47.json (made by `identities.py`)
`{"types": [names], "palette": {...}, "buildings": [row per shell, same order]}`; each row:
`b, id, year (int), year_src ("city"|"near"), heritage (bool), area (gastown|chinatown|westend|core|robson|granville|coal|yaletown|other), type (0-13), wall (0-15), tint [r,g,b] sRGB 0-1, trim [r,g,b], glass [r,g,b], win (0-11), floor_h (m), ground_h (m, ground floor), bay_w (m), seed (0-1), ground (m), height (m above ground), roof_kind (string), street_sides [wall indexes facing a road within 34 m], party [wall indexes touching a neighbour, no windows], neighbours [b]`

types: 0 brick_warehouse 1 edwardian_commercial 2 stone_bank 3 wood_house 4 brick_walkup 5 midcentury_slab 6 concrete_office 7 mirrored_office 8 green_glass_condo 9 slim_modern_condo 10 retail_box 11 brick_loft 12 civic 13 parkade
walls: 0 red brick 1 brown brick 2 cream brick 3 painted brick 4 ashlar stone 5 terracotta block 6 glazed tile 7 smooth concrete 8 exposed aggregate 9 board-formed concrete 10 stucco with score lines 11 wood lap siding 12 dark metal panel 13 light metal/composite panel 14 coloured spandrel glass 15 curtain wall glass
win: 0 arched pairs 1 tall sash 2 warehouse grid 3 punched squares 4 mid-century strip 5 wide aluminium sliders 6 balcony doors 7 concrete grid deep 8 curtain wall 9 slim vertical 10 house casement 11 parkade openings

## Geometry files (`geo_*.json`, git-ignored)
`{"meshes": {"<Role>_<cx>_<cy>": {v (cm), t, n, uv, uv1.., col [[r,g,b,a]] sRGB 0-1}}, ...}`. Chunks are 960 m: `floor((centre_xy + [300000, 480000]) / 96000)`. Unreal is left-handed: a triangle's visible side is where `cross(p2-p0, p1-p0)` points. Check winding numerically against the stored normals. Everything new is visual only (no collision) unless said otherwise.
Vertex layout for anything that uses the shared building material: `uv0` = (metres along the wall, metres above ground), `uv1` = (wall, win) with win = -1 for no windows, `uv2` = (floor_h, bay_w), `uv3` = (seed, height), `uv4` = (ground_h, b), `col` = tint rgb with alpha 1 for walls and 0 for roofs.
Clearance: anything lower than 3.5 m above ground stays within 25 cm of the wall. Nothing over roads. Awnings, trees, poles and trolley wires already exist.

## Limits
Integrated GPU, 60 FPS. All three rounds together may add at most 0.6 ms. No Nanite. New roof and wall detail: at most 450,000 triangles for the whole city, split so small pieces can hide at 250-450 m. All art is original and made in code, or from the CC0 sets already in `Tools/FirstDrive/Textures/`. Real names, logos and murals are never copied. Download nothing except where a task says so.
Python: `uv run --no-project --with numpy --with scipy --with "shapely>=2.1" --with pillow python <file>`. Scripts should finish in about a minute and end with printed self-checks.
