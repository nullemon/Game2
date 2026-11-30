# LAYOUT_V8 — the aunt's house, v8 floor plan (contract between env-art and gameplay)

All numbers are GAME coordinates (metres, +Y up, house front faces +Z, front door at z≈0).
`wall(x,z,w,d)` = the rules.js helper (centre x,z; size w along x, d along z).
Status: BUILT (scenes in blender/scenes/interior_living.py, interior_dining_kitchen.py, interior_hall_rooms.py,
interior_room.py, rooftop.py; shared plan + bake in blender/v8kit.py). Every json also lists `nodes` (pivots) and `spots`.

## 0. Big picture

```
                      x=-5.6                 x=0                  x=+5.6
 z=+0.0   ════════════════════ front wall / front door (unchanged) ══════════════
          |                       LIVING ROOM (old foyer)                        |
          |   bookshelf  rocker  photo console        radio  jhoola  TV(right)   |
 z=-5.35  ════════════════════╗  door-width arch  ╔═══════════════════════════════
          |  DINING + KITCHEN ║   x -0.70..0.70   ║ GUEST BEDROOM (3 beds,        |
          |  (open, no door)  ║                   ║  cupboard_hide, window)       |
          |  table for 6      ║      H A L L      ║                               |
 z=-9.6   |---- partition ----║        W          ║--- partition (z -9.375) ------|
          |  STORAGE          ║        A          ║ COUSIN 2's ROOM               |
          |  store_box_1..5   ║        Y          ║ (bed, desk, posters, window)  |
 z=-12.72 ════════ house back wall (exterior box) ═╬═══════════════════════════════
                   |  STAIRS ↑ (to roof)║  dark   ║ PARENTS' ROOM |
     rear          |  x -3.05..-1.85    ║ section ║ x 0.85..3.05  |
     extension     |                    ║  fusebox║               |
 z=-18.12          ╚═════╗══════════════╝  door_room  ╚════════════╝
                         |        THE ROOM (old back room, moved back 10.5 m) |
 z=-22.97                ╚══════════════════════════════════════════╝
 ROOFTOP TERRACE = flat roof of the rear extension, slab top y = 3.30, z -12.9..-22.97
```

* The living room (old foyer) and the front door/exterior alignment are UNCHANGED, except its back-wall
  opening is narrowed from x ±1.41 to a door-width arch x ±0.70 (it now opens into the hallway).
* The main shell of the house (exterior.py box x ±5.62, z 0..-12.9) holds living, dining+kitchen, storage,
  guest bedroom, Cousin 2's room and the first 7 m of the hallway.
* A **rear extension** (flat RCC roof, newer than the house — very typical) behind the back wall,
  x ±3.2 (±2.63 for the room part), z -12.9..-22.97, holds the stairs, the parents' room, the dark end of the
  hallway and THE ROOM at the very end. Its flat roof is the ROOFTOP TERRACE.
* **THE ROOM** = the old interior_back room content (mirror, sheet, almirahs, trunk, charpai, door_room) moved
  back by **Δz = -10.5** (x unchanged). Every old back-room coordinate: z_new = z_old - 10.5.
* Hallway: x -0.70..0.70 (1.40 wide), z -5.50 → -18.0 (12.5 m), ceiling 2.95. Dark section z -14.1..-18.0.

### Changes needed outside my scenes (gameplay / lead)
1. `freeAt` bounds: `z>-12.2` → `z>-23.1` (player can now go to the back), `|x|<9.05` unchanged.
2. Remove the old interior walls from rules.js `walls` (old corridor + old back room, see §3) and use §3.
3. exterior.glb: the inside (+z) face of the house back-wall box (z=-12.6) would block the hallway. I patch the
   shipped exterior glbs (delete exactly that face; new script `blender/v8_patch.py`, idempotent) and change
   exterior.py the same way so later rebakes agree. No rebake of exterior needed.
4. landscape_house.glb: palms (-2.4,-16.8) and (3.6,-15.3) and the bushes at z≈-14.4 stand where the rear
   extension now is. v8_patch.py removes vegetation triangles inside the extension footprint (+ those palms).
5. props.glb combo lock (combo_staple/hasp/lock/shackle/wheels) was placed for the old door at z -7.62:
   add **-10.5 to their z** (it is the room_lock). Watcher / alka_props positions in the old corridor too.
6. Stairs/roof are 2-storey: the player needs a y (ramp, §5) and a second wall list for the roof (§3.4).

## 1. Scenes (zone streaming)

| scene | contents | lightmap group | suggested zone |
|---|---|---|---|
| `interior_living` | living room (replaces interior_foyer) | `living` | living |
| `interior_dining_kitchen` | dining + kitchen + storage | `dining` | dining |
| `interior_hall_rooms` | hallway (whole length), guest bedroom, Cousin 2's room, parents' room, stairs, all room doors, fuse box | `hall` | hall |
| `interior_room` | THE ROOM (replaces interior_back) | `room` | room |
| `rooftop` | terrace, parapet, stair head (mumty), water tank, clothes lines, house back face | `roof` | roof |

interior_foyer / interior_back stay on disk (old v7 game still uses them) but v8 should load the new five.
Every json has `lightmaps`(=ON) / `lightmaps_hd`(=ON) as before, plus `lightmaps_on`, `lightmaps_on_hd`,
`lightmaps_off`, `lightmaps_off_hd` (same UV1, swap `material.lightMap` at the power cut).
Vertex-lit meshes carry COLOR_0 = ON and COLOR_1 = OFF (three.js attribute `color` / `color_1`): at the power
cut swap `geometry.attributes.color = geometry.attributes.color_1` (keep a ref to the ON one).
Mains-powered glow materials are named `pw_*` (tube lights, bulbs, TV, switch-board pilot LEDs): darken them
when the power is off. Window glass glows `win_*` stay (moon), lightning can boost them.
Suggested resident sets: living→[living,dining,hall]; dining→[living,dining,hall]; hall→[all interior];
room→[hall,room]; roof→[hall,roof] (+ exterior + landscape_house, which line up with the terrace).

## 2. Rooms (inner faces)

| room | x | z | floor y / ceiling | notes |
|---|---|---|---|---|
| LIVING | -5.425..5.425 | -0.20..-5.20 | 0 / 2.95 | unchanged; back opening x ±0.70, head 2.40 |
| HALLWAY | -0.70..0.70 | -5.50..-18.00 | 0 / 2.95 | dark section z -14.1..-18.0 (dead bulb, no windows) |
| DINING+KITCHEN | -5.425..-0.85 | -5.50..-9.60 | 0 / 2.95 | open to hall at z -5.90..-7.50 (no door) |
| STORAGE | -5.425..-0.85 | -9.75..-12.55 | 0 / 2.95 | door_storage in hall wall, z -10.30..-11.20 |
| GUEST BEDROOM | 0.85..5.425 | -5.50..-9.30 | 0 / 2.95 | door_guest z -8.20..-9.10; window right wall |
| COUSIN 2's ROOM | 0.85..5.425 | -9.45..-12.55 | 0 / 2.95 | door_cousin2 z -9.75..-10.65; window right wall |
| STAIR FOOT | -3.05..-0.85 | -12.90..-13.90 | 0 | open to hall at z -12.90..-13.90 |
| STAIRS | -3.05..-1.85 | -13.90..-18.00 | ramp 0→3.30 | see §5 |
| PARENTS' ROOM | 0.85..3.05 | -12.90..-18.00 | 0 / 2.95 | door_parents z -13.20..-14.10; window right wall |
| THE ROOM | -2.35..2.35 | -18.26..-22.83 | 0 / 2.95 | door_room at z -18.12, opening x ±0.67 |
| ROOFTOP | -3.05..3.05 (z>-18.12), -2.48..2.48 (z<-18.12) | -13.05..-22.83 | 3.30 | parapet top 4.20 |

Doorways through the house back wall (z -12.55..-12.90): hallway x -0.70..0.70 and stair foot x -3.05..-0.85
is NOT through it (stair foot starts at z -12.90).

## 3. Collision walls (rules.js form)

### 3.1 Keep (living room, unchanged)
`wall(-3.19,0,4.82,.33), wall(3.19,0,4.82,.33), wall(-5.58,-2.68,.34,5.45), wall(5.58,-2.68,.34,5.45)`
+ all living furniture boxes (`-1.34,-3.34` console, `2.99,-3.35` radio table, `-3.02,-4.41` ledger desk,
`3.30,-4.50` sofa, `-4.75,-2.75` bookshelf, `4.62,-1.83` jhoola, `-4.62,-.80` chair, `-2.05,-4.95` trunk,
`-3.75,-3.45` rocker, `1.90,-4.98` phone table).
### 3.2 Replace / remove
* REMOVE (old back of house): `wall(-3.64,-5.35,3.99,.3), wall(3.64,-5.35,3.99,.3), wall(-1.53,-6.48,.24,2.32),
  wall(1.53,-6.48,.24,2.32), wall(-1.11,-7.62,.79,.28), wall(1.11,-7.62,.79,.28), wall(-2.49,-10.04,.28,5.1),
  wall(2.49,-10.04,.28,5.1), wall(0,-12.47,5,.29), wall(-1.59,-7.62,1.85,.28), wall(1.59,-7.62,1.85,.28),
  wall(0,-11.45,1.58,.39), wall(-2.05,-10.54,.65,2.7), wall(1.93,-11.18,.67,1.93), wall(-2.06,-8.32,.50,.88),
  wall(2.03,-8.86,.62,.84)` and `roomWall=wall(0,-7.62,1.55,.28)`.
### 3.3 New ground-floor walls
```js
// living back wall with the narrowed arch (x ±0.70)
wall(-3.17,-5.35,4.94,.30), wall(3.17,-5.35,4.94,.30),
// main shell side walls behind the living room + back wall (hallway gap x ±0.70)
wall(-5.58,-9.05,.34,7.4), wall(5.58,-9.05,.34,7.4), wall(-3.16,-12.72,4.92,.36), wall(3.16,-12.72,4.92,.36),
// hallway walls, main shell (dining opening z -5.9..-7.5, storage door z -10.3..-11.2, guest door z -8.2..-9.1, cousin2 door z -9.75..-10.65)
wall(-0.775,-5.70,.15,.40), wall(-0.775,-8.55,.15,2.10), wall(-0.775,-9.925,.15,.75), wall(-0.775,-11.875,.15,1.35),
wall(0.775,-6.85,.15,2.70), wall(0.775,-9.425,.15,.65), wall(0.775,-11.60,.15,1.90),
// partitions
wall(-3.14,-9.675,4.58,.15),     // dining/kitchen | storage
wall(3.14,-9.375,4.58,.15),      // guest | cousin 2
// rear extension shell
wall(-3.125,-15.51,.15,5.30), wall(3.125,-15.51,.15,5.30), wall(-2.91,-18.12,.58,.28), wall(2.91,-18.12,.58,.28),
// hallway walls in the extension (stair-foot opening z -12.9..-13.9 left, door_parents z -13.2..-14.1 right)
wall(-0.775,-15.96,.15,4.12), wall(-1.775,-15.96,.15,4.12) /* stair side wall (rail) */, 
wall(0.775,-13.05,.15,.30), wall(0.775,-16.06,.15,3.92),
// THE ROOM (old interior_back walls, z-10.5)
wall(-1.59,-18.12,1.85,.28), wall(1.59,-18.12,1.85,.28), wall(-1.11,-18.12,.79,.28), wall(1.11,-18.12,.79,.28),
wall(-2.49,-20.54,.28,5.1), wall(2.49,-20.54,.28,5.1), wall(0,-22.97,5,.29),
// THE ROOM furniture (old, z-10.5)
wall(0,-21.95,1.58,.39), wall(-2.05,-21.04,.65,2.7), wall(1.93,-21.68,.67,1.93), wall(-2.06,-18.82,.50,.88), wall(2.03,-19.36,.62,.84),
```
`roomWall` (door_room closed) = `wall(0,-18.12,1.55,.28)`. Room doors closed = add `wall(xc,zc,…)` per §4.
Furniture boxes (new rooms) are listed with the props in §6 (box = what you collide with).
### 3.4 Roof walls (use when the player is up: y > 1.7)
```js
wall(0,-12.85,6.4,.12),                                   // house back wall (rises above the terrace)
wall(-3.125,-15.51,.15,5.3), wall(3.125,-15.51,.15,5.3),  // parapet over the extension sides
wall(-2.555,-20.55,.15,4.85), wall(2.555,-20.55,.15,4.85), wall(0,-22.97,5.26,.15), // parapet round the room part
wall(-2.84,-18.12,.72,.15), wall(2.84,-18.12,.72,.15),    // parapet steps in where the extension narrows
wall(-1.70,-16.75,.15,3.5),                               // stair head (mumty) right wall; its other walls = parapet line
wall(-2.40,-15.05,1.55,.15),                              // mumty front wall (closes the stair void at the top)
wall(1.45,-21.55,1.30,1.30),                              // water tank on its stand
```
Mumty door (door_roof) is in the mumty's back wall (z -18.55..-18.40), opening x -3.05..-2.05, y 3.30..5.40.
Roof walkable: x -3.05..3.05, z -13.0..-18.1 and x -2.48..2.48, z -18.1..-22.85, minus mumty x -3.2..-1.7, z -15.0..-18.55.

## 4. Doors (separate animatable nodes; all open by +rotation.y about the hinge pivot, rest = closed)

| node | pivot (hinge, y=0) | leaf spans | closed collider | notes |
|---|---|---|---|---|
| `door_storage` | (-0.775, 0, -10.30) | z -10.30..-11.20 in plane x=-0.775 | wall(-0.775,-10.75,.12,.90) | opens into storage (rotation.y>0 swings leaf toward -x) |
| `door_guest` | (0.775, 0, -9.10) | z -9.10..-8.20 | wall(0.775,-8.65,.12,.90) | opens into the bedroom |
| `door_cousin2` | (0.775, 0, -10.65) | z -10.65..-9.75 | wall(0.775,-10.20,.12,.90) | opens into the room |
| `door_parents` | (0.775, 0, -14.10) | z -14.10..-13.20 | wall(0.775,-13.65,.12,.90) | |
| `door_roof` | (-3.05, 3.30, -18.475) | x -3.05..-2.05 in plane z=-18.475 | wall(-2.55,-18.475,1.0,.12) (roof list) | mumty door to the terrace; +rotation.y swings it out (-z) |
| `door_room` | (-0.671, 0.09, -18.12) | old door, z-10.5 | wall(0,-18.12,1.55,.28) | rest = closed. "Slightly ajar" = rotation.y ≈ 0.10 |
| `room_lock` | props.glb `combo_lock` + hasp/staple, z-10.5 | | | reuse props nodes (§0.5) |
| `cupboard_hide_door_l` / `_r` | (2.85,0,-8.738) / (4.15,0,-8.738) | cupboard front (z -8.738) | | `_l` opens with **-rotation.y**, `_r` with +rotation.y (both swing out toward +z) |
| `kitchen_drawer` | (-2.75, 0.78, -9.00) | slides +z (pull 0.35) | | fuse_1 inside (separate node, move it with the drawer) |
| `fusebox_door` | (-0.595, 1.55, -14.45) hinge = vertical axis on its +z edge | | | small metal door, **-rotation.y** opens it (toward +x) |

Sign convention is the same as door_room: positive rotation.y opens the leaf away from the hallway into the room.

## 5. Stairs (ground → roof)
* Stair foot landing: x -3.05..-0.85, z -12.90..-13.90, y 0 (enter from the hallway, turn left).
* Flight: x -3.05..-1.85, rising toward -z: `y = 3.30 * clamp((-13.90 - z) / 4.10, 0, 1)` for z in -13.90..-18.00
  (15 risers of 0.22 m, 14 treads of 0.293 m; steep, typical village stair).
* Top landing (inside the mumty): x -3.05..-1.85, z -18.00..-18.40, y 3.30; door_roof at z -18.475.
* Real steps: tread i (0..14) top y = 0.22*(i+1), front edge z = -13.90 - 0.293*i (the ramp formula is the smooth fit).
* Floor switch: use the roof wall list (§3.4) while y > 1.7 or the player is on the top landing / terrace.
* Headroom: the flight is open above (mumty roof y 5.70) from z -15.0 on.

## 6. Interactables / named nodes (position = node pivot, y = height of the thing you look at)

### Living (`interior_living`)
| node | pos | notes |
|---|---|---|
| `tv` | (5.08, 0.62, -3.55) | CRT on a wooden TV cabinet against the right wall, screen faces -x. collider wall(5.15,-3.55,.6,1.2) |
| `tv_screen` | (4.80, 1.00, -3.55) | separate mesh (glass, faces -x), swap material/map for static; black when off |
| `family_photo_day` | (-1.10, 1.23, -3.30) | framed family photo on the photo console (replaces the portrait); unlit image, **7 people** (one back-row figure turned away, blurred) |
| `family_photo_night` | same (0.5 mm in front) | the game must hide it until midnight (it is visible in the glb); the same 7 + **an 8th** pale figure close to the camera. Show it at midnight |
| `radio` | (2.82, 1.0, -3.2) | old radio stays on the radio table (props.glb radio_* controls) |
| `switch_living` | (0.85, 1.30, -5.18) | switch board right of the arch (pw_ LED) |
| `window_living_l` / `_r` | (-3.22,1.6,-0.1) / (3.22,1.6,-0.1) | existing front windows (see-through) |
| `jhoola`, sofa, rocker | unchanged | |

### Dining + kitchen (`interior_dining_kitchen`)
| node | pos | notes |
|---|---|---|
| `dining_table` | (-2.30, 0.76, -6.75) | 1.80 x 0.90, 6 chairs; collider wall(-2.30,-6.75,2.4,1.9) incl chairs |
| `plate_spot_1..4` | (-2.90,0.765,-6.48) (-1.70,0.765,-6.48) (-2.90,0.765,-7.02) (-1.70,0.765,-7.02) | marked place spots (faint circle decal) |
| `place_stack` | (-1.30, 0.93, -9.25) | stack of 4 plates + spoons + glasses on the counter end (pickup source) |
| `stove` | (-3.70, 0.92, -9.30) | 2-burner gas stove on the back counter, cylinder below |
| `sink` | (-5.10, 0.90, -8.30) | steel sink in the left counter (plate drop target) |
| `kitchen_drawer` | (-2.75, 0.78, -9.05) | drawer, `fuse_1` inside at (-2.75,0.74,-9.20) |
| `calendar` | (-4.55, 1.70, -9.585) | May 2016 wall calendar, one date circled (unique image; date = **19**) |
| `grocery_shelf` | (-1.55, 1.0, -9.42) | open shelf, steel dabbas, jars |
| `switch_kitchen` | (-0.88, 1.30, -7.70) | |
| `window_kitchen` | (-5.425, 1.55, -8.30) | above the sink |
| counters collider | wall(-5.125,-8.30,.60,2.6), wall(-3.85,-9.30,3.25,.60), wall(-1.55,-9.42,1.1,.36) |
### Storage (same scene)
| node | pos | notes |
|---|---|---|
| `store_box_1` | (-1.45, 0.45, -12.20) | cardboard cartons (stack) |
| `store_box_2` | (-2.70, 0.35, -12.25) | tin trunk |
| `store_box_3` | (-3.95, 1.20, -12.30) | steel shelf rack (top shelf box) |
| `store_box_4` | (-5.05, 0.80, -11.40) | wooden crate on a shelf, left wall |
| `store_box_5` | (-4.90, 0.40, -10.20) | jute sack + basket (the charger box) |
| `fuse_2` | (-3.95, 0.80, -12.32) | on the rack's middle shelf |
| colliders | wall(-1.45,-12.2,.6,.6), wall(-2.7,-12.25,.9,.55), wall(-3.95,-12.3,1.0,.45), wall(-5.1,-11.2,.6,1.4), wall(-4.9,-10.2,.6,.6) |

### Hallway (`interior_hall_rooms`)
| node | pos | notes |
|---|---|---|
| `fusebox` | (-0.69, 1.55, -14.60) | grey metal box on the left wall, faces +x; `fusebox_door` hinge on its +z edge |
| `fuse_socket_1..3` | (-0.665, 1.62/1.52/1.42, -14.60) | sockets (empty / filled = toggle the `fuse_in_N` nodes) |
| `fuse_in_1..3` | same | inserted fuse meshes, hidden by default |
| `hall_bulb_1` | (0, 2.62, -7.00) | lit (pw_bulb material, merged mesh, not a separate node) |
| `hall_bulb_2` | (0, 2.62, -11.20) | lit (pw_bulb, merged) |
| `hall_bulb_3` | (0, 2.62, -15.80) | DEAD bulb (dark section, never lit; merged) |
| `switch_hall` | (0.69, 1.30, -5.70) | |
### Guest bedroom
| node | pos | notes |
|---|---|---|
| `bed_you` / `bed_cousin` / `bed_sister` | (1.70,0.45,-6.55) (2.95,0.45,-6.55) (4.20,0.45,-6.55) | wooden single cots 0.90x1.95, top 0.50, **0.38 m clear under** (hide under). heads at the front wall |
| `luggage_spot_1..3` | (1.70,0.55,-7.15) (2.95,0.55,-7.15) (4.20,0.55,-7.15) | foot end of each bed |
| `cupboard_hide` | (3.50, 1.0, -9.00) | wooden almirah 1.30 x 2.0 x 0.55 on the back partition, hollow inside 1.26 x 0.53 (player stands at (3.5,-9.02), doors close in front); doors `cupboard_hide_door_l/_r` |
| `window_guest` | (5.425, 1.50, -8.10) | rain-streaked glass (opaque glow), `window_guest_latch` (closed) at (5.36,1.50,-8.10) |
| `switch_guest` | (0.86, 1.30, -7.95) | |
| under-bed hide spots | (1.70,-6.55) (2.95,-6.55) (4.20,-6.55) at y 0.15 | |
| colliders | beds are NOT walls (you hide under them): use soft colliders wall(x,-6.55,.9,1.95) only when standing; cupboard wall(3.5,-9.0,1.3,.55) |
### Cousin 2's room
| node | pos | notes |
|---|---|---|
| `bed_cousin2` | (4.30, 0.50, -11.85) | single bed along the back wall (x 3.35..5.30, z -11.30..-12.45), Cousin 2 lies here |
| `desk_cousin2` | (1.70, 0.76, -9.85) | desk + chair against the partition, lamp, books, phone charger |
| `posters` | back wall + right wall | 3 posters (car, cricket, film) |
| `window_cousin2` | (5.425, 1.50, -10.40) | rain-streaked glass, `window_cousin2_latch` |
| `switch_cousin2` | (0.86, 1.30, -10.85) | |
| `lighter_spot` | (3.6, 0.52, -11.55) | where Cousin 2 sits/lights the lighter |
| colliders | wall(4.33,-11.88,1.95,1.15), wall(1.7,-9.85,1.1,.55) |
### Parents' room
| node | pos | notes |
|---|---|---|
| `bed_parents` | (2.25, 0.5, -15.90) | double bed 1.50 x 1.95 against right wall |
| `almirah_parents` | (1.40, 1.0, -17.65) | steel Godrej almirah |
| `window_parents` | (3.05, 1.50, -15.90) | |
| `switch_parents` | (0.86, 1.30, -14.30) | |
| colliders | wall(2.30,-15.9,1.5,1.95), wall(1.40,-17.68,.9,.55) |
### THE ROOM (`interior_room`) — old back-room nodes, z-10.5
`door_room` (pivot -0.671,0.09,-18.12), `sheet` (pivot 0,0,-21.95), `apparition` (pivot 0,0,-21.956),
mirror target (0,-21.40), room window on its left wall (x -2.35, z -21.25).
### Rooftop (`rooftop`)
| node | pos | notes |
|---|---|---|
| `water_tank` | (1.45, 4.40, -21.55) | black Sintex tank r 0.55 on a brick stand (top y ~5.0) |
| `tank_lid` | (1.45, 5.02, -21.55) | lid, lifts / rotates off |
| `fuse_3` | (0.75, 3.32, -21.10) | on the terrace floor by the tank stand |
| `clothes_line` | poles at (-1.0,-13.6) (2.8,-13.6) (-1.0,-17.4) (2.8,-17.4) | wet clothes hanging (vc) |
| `door_roof` | §4 | |

## 7. Lights baked (so runtime glows/flicker match)
ON (evening): one warm-white tube light per room (5000K-ish warm, on the wall above the door or centre),
hallway bulbs 1 and 2 (warm 2700K), bulb 3 dead; living: 2 tube lights + the table lamp; kitchen tube + small bulb over
the stove; moonlight through all windows; THE ROOM unlit (door closed) except moon through its window.
OFF (midnight): no mains light at all; moonlight (cold, low) through windows; faint sky through the arch/doors.
Exact positions are listed in each scene json under `"lights"` once baked.

## 8. Waypoint graph (NPC walking + ghost roaming), y = 0 unless noted
```
id      x      z      links
L0     0.00   -1.20   L1 L2 L3          living, inside the front door
L1    -3.00   -2.00   L0 L2             living left (bookshelf/rocker)
L2     2.90   -2.10   L0 L1 L4          living right (radio/jhoola)
L4     4.20   -3.40   L2 L3             TV / sofa
L3     0.00   -4.60   L0 L2 H0          in front of the arch
H0     0.00   -5.80   L3 H1 D0          hallway start
D0    -1.40   -6.70   H0 D1 D2          dining entrance
D1    -2.30   -8.00   D0 D2 K0          beside the table (kitchen side)
D2    -3.80   -6.20   D0 D1             far end of the table
K0    -3.70   -8.60   D1 K1             at the stove
K1    -4.50   -7.70   K0                at the sink
H1     0.00   -8.65   H0 G0 H2          guest door
G0     1.60   -8.30   H1 G1 G2          inside the guest door
G1     2.30   -7.75   G0 G2             between beds (foot ends)
G2     3.90   -7.90   G0 G1             window / cupboard
H2     0.00   -10.40  H1 S0 C0 H3       storage + cousin2 doors
S0    -1.60   -10.75  H2 S1             inside storage
S1    -3.40   -11.20  S0                storage centre
C0     1.60   -10.20  H2 C1             inside cousin2 door
C1     3.20   -10.60  C0                cousin2 room centre (by the bed)
H3     0.00   -12.70  H2 SF0 P0 H4      through the back wall
SF0   -1.80   -13.40  H3 ST0            stair foot
ST0   -2.45   -14.10  SF0 ST1           bottom of the flight (y 0.05)
ST1   -2.45   -18.20  ST0 R0            top landing (y 3.30)
P0     1.60   -13.65  H3 P1             inside parents' door
P1     1.40   -15.90  P0                beside the parents' bed
H4     0.00   -15.80  H3 H5             DARK SECTION middle
H5     0.00   -17.60  H4 RM0            in front of door_room
RM0    0.00   -19.00  H5 RM1            inside the room door
RM1    0.00   -20.60  RM0               room centre (mirror ahead)
R0    -2.55   -19.10  ST1 R1 R2         roof, outside the mumty door (y 3.30)
R1     0.50   -20.40  R0 R2             by the tank
R2     0.80   -14.40  R0 R1             under the clothes lines
```
Ghost-only spots (y as given):
* ceiling crawl (y 2.90, belly to the ceiling): hallway (0,-7.6) (0,-9.9) (0,-12.2) (0,-14.6) (0,-16.9);
  corners: living (-5.2,-0.4) (5.2,-5.0); guest (5.2,-5.7) above bed_sister; cousin2 (0.95,-12.4);
  room (2.2,-22.7) (-2.2,-18.4).
* peek edges (stand just behind the jamb, lean out): dining opening jamb (-0.85,-5.95) and (-0.85,-7.45);
  door_storage jamb (-0.85,-11.2); door_guest jamb (0.85,-8.2); door_cousin2 jamb (0.85,-9.75);
  door_parents jamb (0.85,-13.2); stair foot corner (-0.85,-12.95); door_room edge (0.67,-18.2);
  living arch (±0.72,-5.25); mumty door (-2.0,-18.6, y 3.3).
* dark-section stand spots (seen in torchlight at the far end): (0,-17.4) (0.3,-16.2).
* reflections: TV screen (4.80,1.0,-3.55) normal -x; guest window (5.42,1.5,-8.1) normal -x.

## 9. Runtime notes (as built)
* Lightmap groups: living `living`; dining+kitchen+storage `dining`; hallway/stairs/parents/doors `hall`; guest +
  Cousin 2 `bed`; THE ROOM `room`; terrace `roof`. Add all but `roof` to baked.js' `sheltered` list (it lists
  'foyer','back' today).
* Power cut: per scene swap `lightMap` to `lightmaps_off[_hd][group]` and set `lightMapIntensity = PI * lm_scale_off *
  gain` (lm_scale_off = 0.5: the OFF maps are stored 3x brighter for precision). Vertex-lit meshes: use attribute
  `color_1` and `vc_scale_off` (1.0) instead of `color` / `vc_scale` (3.0). Darken every material named `pw_*`.
  Fans (`fan_guest`, `fan_cousin2`, `fan_parents`) spin about +Y only while the power is on.
* Window glass nodes (`window_guest`, `window_cousin2`, `window_parents`, `window_kitchen`) are unlit rain-streaked
  images (materials `win_rain*`): boost them on lightning; they are opaque (the exterior has no side windows).
* `tv_screen`: unlit image material named `tv_screen` (map = dark screen). For static, swap its map to
  `blender/out/tex/v8/v8_tv_static.png` (or procedural noise). `tv` = the CRT body node.
* `family_photo_day` / `family_photo_night`: unlit image planes at the same place (night 0.5 mm in front, hide it
  until the midnight beat). Day = 7 people, night = 8. Calendar: circled date **19** (May 2016, image `v8_calendar.png`).
* Doors are baked as if open (their leaves cast no shadow), so they look right open or closed.
* Old props/alka_props/watcher placements that referenced the old corridor/back room move by Δz = -10.5;
  props.glb `photo_alt` (old portrait overlay) is obsolete in v8 (the portrait is now the family photo).
* Draw calls (LIGHT / HD, after blender/v8_optimize.py): living 22/36, dining_kitchen 35/40, hall_rooms 48/53,
  room 29/37, rooftop 13/16. Vertex-lit props share one white material (`v8_vcmerged`, `_2s` double-sided) with the
  albedo folded into COLOR_0 / COLOR_1. The geometry of `switch_*`, `plate_spot_*`, window glass, `fuse_socket_*`,
  `sink`, `stove` lives in the merged static mesh: those nodes still exist (empties) for their positions, but
  hiding/moving them does nothing. Interactive nodes (doors, drawers, fuses, fuse_in_*, store boxes, place stack,
  glasses/spoons, tv/tv_screen, family photos, calendar, cupboard doors, latches, fans, tank_lid...) are untouched.
