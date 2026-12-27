---
name: cadbuildr-woodworking
description: "Covers cadbuildr.woodworking: stock, joinery (tenons, dados, miters, dovetails), cabinets, furniture, kitchens, cut lists. Read before any wood build."
---

# cadbuildr-woodworking

Beams + real joinery (mortise & tenon, dados, laps, miters, dovetails,
pocket screws) on top of `cadbuildr.foundation`. Joints CUT the wood
(pockets, shoulders, slots) and PLACE the components — you never position
joined parts by hand.

## Quick start

`pip install cadbuildr-woodworking`

```python
from cadbuildr.foundation import show
from cadbuildr.woodworking import (
    Beam, Board, Lumber, Panel, Joinery,        # stock + the joinery API
    TableFrame, Bookshelf, Carcass,             # ready-made projects
    screwed_overlap, pocket_screw, cut_list, format_cut_list,
)

table = TableFrame(length=1200, width=700, height=740)
print(format_cut_list(cut_list(table)))   # rows: qty, section, length
show(table)
```

Gotchas:

- `face(...).at(dist, from_="a")`: `from_` is required.
- Nominal lumber is not actual size: `Lumber("2x4", 2400)`, never
  `Beam(50.8, 101.6, …)`.
- One placement per component: joints place parts; never `translate()` a
  joined part. Two tenons into one post at one height collide: stagger them.
- Instantiate / `J.build(...)` in Python first (if it raises, the viewer
  shows nothing), then `show(...)` and count legs, rails and shelves.

## Ready-made projects: tables, shelves, frames, boxes

Configurable assemblies built only from joinery — instantiate, tweak the
inputs, `show(...)`. Read their source (`cadbuildr/woodworking/projects.py`)
as the worked pattern for anything similar.

| Want | Use |
|---|---|
| table, desk, stool, side table (4 legs + aprons + top) | `TableFrame(length, width, height, leg, apron_height, with_top=True)` |
| bookcase, shelf unit, cubby | `Bookshelf(height, width, depth, shelves=4)` (shelves in dados) |
| picture / mirror frame | `PictureFrame(outer_width, outer_height, moulding, depth)` (45° miters) |
| box, drawer box, toolbox sides | `FingerJointBox(length, width, height, thickness, fingers)` |

## Stock: buy-by-name sizes

- `Beam(width, height, length)` — any rectangular section.
- `Board(width, thickness, length)` — flat stock (`top()`/`bottom()`/`edge()`).
- `Lumber("2x4", 2400)` — dimensional lumber by nominal name (US dressed
  sizes: 2x4 = 38 × 89 mm; metric `"45x95"`). A Board lying flat.
- `Panel(width, length, thickness="18 mm", material="plywood",
  edge_banding="front")` — sheet goods (`'3/4" ply'`, `"mdf"`, …).
- `Dowel(diameter, length)` — pins (`DOWEL_SIZES`: `"8x40"`…).

## Beam ends and faces

`Beam(width, height, length)` — length runs along local **z**.

- Ends: `beam.end("a")` (z=0) and `beam.end("b")` (z=length).
- Faces: `beam.face("px" | "nx" | "py" | "ny")` — the four long sides.
- A face location: `beam.face("px").at(dist, from_="a")` — `from_` is
  **required** ("a" or "b": which end you measure `dist` from).

## Joinery: one-liners vs `Joinery`, by joint count

1. **One-liners** (`from cadbuildr.woodworking import mortise_and_tenon,
   cross_lap, end_lap`) — for a SINGLE illustrative joint:
   `mortise_and_tenon(assembly, tenon_beam, mortise_beam, face="px", at=550)`.
   They guess orientations and cannot express closed frames. Do not build
   multi-joint structures with them.
2. **`Joinery`** — the real API for anything with 2+ joints:

```python
leg  = Beam(40, 40, 450)
rail = Beam(30, 55, 340)

J = Joinery()
# tenon end -> mortise face location; the joint cuts AND places both.
J.mortise_and_tenon(rail.end("a"), leg.face("px").at(380, from_="a"))
frame = J.build(ground=leg)   # validates + returns the Assembly
show(frame)
```

`J.build(ground=<beam>)` anchors that beam at the origin, checks the
joints as a set (site reuse, overlapping wood), then adds each joint as
one foundation `Connection` (rigid mate + cuts on both beams) and returns
the `Assembly`. A joint between two beams that are already placed (the
fourth corner of a box) closes a loop: it only cuts, and foundation checks
the beams actually meet (`ClosureError`, a `LoopClosureError`).
Other joints on `J`: `dado`, `box_corner`, `miter`, and specs
(`TenonSpec`, `DadoSpec`, `MiterSpec`, `FingerSpec`) as the optional
`spec=` argument.

### A member between two posts = two joints, the second closes a loop

```python
legs = [Beam(45, 45, 720) for _ in range(2)]
apron = Board(90, 22, 700 - 2 * 45 + 2 * 16)   # inner span + 2 tenon lengths
J = Joinery()
spec = TenonSpec(length=16)
J.mortise_and_tenon(apron.end("a"), legs[0].face("px").at(675, from_="a"), spec)
J.mortise_and_tenon(apron.end("b"), legs[1].face("nx").at(675, from_="a"), spec)
frame = J.build(ground=legs[0])   # apron placed by joint 1, leg 2 by joint 2
```

The apron's local X (a Board's width) runs along the leg — use a Board
`(apron_height, apron_thickness, length)` and it stands upright. Four
aprons around four legs close a loop: see `TableFrame`.

### Shelves in dados

```python
left, right = Board(280, 18, 900), Board(280, 18, 900)
shelf = Board(280, 18, 800 - 2 * 18 + 2 * 6)   # inner width + 2 dado depths
J = Joinery()
J.dado(shelf.end("a"), left.face("py").at(300, from_="a"), DadoSpec(depth=6))
J.dado(shelf.end("b"), right.face("ny").at(300, from_="a"), DadoSpec(depth=6))
case = J.build(ground=left)
```

`DadoSpec.depth` defaults to a third of the side; the slot runs across the
side face as wide as the shelf's `thickness`. Both sides stand the same
way up whichever shelf end you use.

## Timber frames, trusses and curved furniture

`Beam` and `Joinery` are for square sticks at right angles. For rafters,
braces, raked legs or curved parts use `Framework` (`cadbuildr.woodworking.timber`):

1. Draw each member with `fr.timber(label, face, outline, width)` in the
   coordinates of the finished frame. An outline point may carry a third value,
   the bulge of the arc to the next point; `bow(p, q, target, bulge)` signs it.
2. Cut each joint once: `fr.tenon(male, female, face, outline, thickness,
   pegs=..., span=...)`. On `face`, `v = 0` is the shoulder and `v > 0` goes into
   the female member. Never cut a tenon and its mortise separately.
3. For a housing or notch, call `female.cut(...)` and then `fr.mate(...)`.
4. Pass `ease=radius` to round a member's long edges; its joints stay crisp.
5. `fr.build(ground_member)` places everything and checks the loops.

Pegs that share a post must sit at different heights or be `blind`.

## Placement rules (the validators WILL catch you)

- **One placement per component.** A component is positioned by at most
  one joint (or one `add_component` for the ground). Never `translate()`
  a beam that a joint places — that raises
  `Component ... is already placed`.
- **Stagger meeting rails.** Two tenons entering the SAME post from
  adjacent faces at the SAME height overlap inside the wood and raise
  `JointCollisionError`. Offset their heights by at least the rail
  height (e.g. side rails 60–80&nbsp;mm below front/back rails).
- `translate([x, y, z])` (foundation-wide) takes ONE list argument — and
  you only ever use it on unjoined, hand-placed parts.
- Plan a frame like a chairmaker: posts first, pick ONE ground post,
  rails join posts at explicit heights measured `from_="a"` (the floor).

## Error → fix

| Error | Fix |
|---|---|
| `FaceSite.at() missing ... 'from_'` | add `from_="a"` (or `"b"`) to `.at(...)` |
| `Component 'partN' is already placed` | remove the `translate()`/duplicate joint on that beam; joints own placement |
| `JointCollisionError: ... occupy overlapping wood` | stagger the two joints' heights on that post |
| `ClosureError: ... closes a kinematic loop but its anchors do not meet` | the beam lengths around a closed frame don't add up — fix the lengths, not the joints |
| `Dado depth ... would pierce the wall` | `DadoSpec(depth=...)` under half the side thickness |
| `Dado: shelf ... would overhang the side` | shelf `width` must be ≤ the side's depth |
| `pocket_screw: ... too thin for a pocket hole` | stock under 12 mm: glue + pins, a biscuit, or a dado instead |
| `CutListError: A ... mm piece does not fit` | longer `stock_length`, or split the member (scarf joint) |
| `Part.translate() takes 2 positional arguments` | pass one list: `translate([x, y, z])` |

## Slat construction: Board + screwed_overlap + WoodScrew

Decks, fences, and Adirondack-style chairs are BOARDS screwed onto
rails, not mortised. The toolkit:

```python
from cadbuildr.stdlib.fasteners import WoodScrew
from cadbuildr.woodworking import Board, screwed_overlap

rail = Board(70, 32, 520)     # Board(width, thickness, length)
slat = Board(88, 20, 470)
assembly.add_component(rail)  # or place it via another joint
screwed_overlap(assembly, slat, rail, at_board=60, at_rail=90,
                screw_factory=lambda: WoodScrew("8", 32))
```

- One crossing per call, returned as one `Connection`: countersunk
  clearance holes through the board, pilots into the rail, real screws
  placed. A row of `n_screws=2` centered on the crossing along the rail
  (`n_screws=1` for a single screw, `screw_pitch=` for the spacing).
- **A board spanning several rails**: `join=True` (default) on the
  FIRST crossing places it; every other crossing gets `join=False`
  (a joint-less connection: holes + screws only) — the one-placement
  rule applies here too.
- `rail_face` picks which rail face the board seats on (`px/nx/py/ny` —
  the face normal points where the board will lie); `flip=True`
  reverses which way the board runs from the crossing. Placement is
  frame-relative: when a render comes out mirrored or hanging downward,
  flip/face are the two knobs — check with a screenshot, don't guess
  twice.
- `Board(width, thickness, length)` is flat stock (a wide thin Beam):
  `top()`/`bottom()` are the broad faces, `edge()` the narrow sides.

## Pocket screws (face frames, carcasses, quick furniture)

```python
from cadbuildr.stdlib.fasteners import WoodScrew
from cadbuildr.woodworking import Board, pocket_screw, pocket_screw_length

stile, rail = Board(50, 19, 600), Board(50, 19, 300)
assembly.add_component(stile)
pocket_screw(assembly, rail, stile, face="px", at=300, end="a",
             screw_factory=lambda: WoodScrew("8", pocket_screw_length(19)))
```

Places the rail's end against the stile face (`join=True`), cuts the
stepped pockets in the rail's hidden face (`pocket_face="ny"`), the pilots
exit the end grain at mid-thickness, and one screw per pocket goes in.
Omit `screw_factory` for holes only.

## Cut list and buying stock

```python
from cadbuildr.woodworking import cut_list, format_cut_list, optimize_lengths
rows = cut_list(assembly)                 # walks nested groups too
print(format_cut_list(rows))              # #, Qty, Stock, Material, T, W, L, Banding
boards = optimize_lengths(rows, stock_length=2400, kerf=3, section=(38, 89))
print(len(boards), "boards of 2.4 m 2x4")
```

Lengths are rough stock (tenons included). Panels report edge-banding mm.

## Cabinets and furniture (32 mm system)

Start from these before hand-building a cabinet: they line-bore, groove,
drill every fastener and hang the fronts on real hardware.

| Want | Use |
|---|---|
| kitchen base / wall / pantry cabinet | `BaseCabinet(...)`, `WallCabinet(...)`, `TallCabinet(...)` (presets: US 24", EU 600…) |
| any carcass | `Carcass(width, height, depth, kind="base"/"wall"/"tall", material="18 mm birch ply", back="groove"/"rabbet"/"none", joinery="confirmat"/"minifix"/"dado", toe_kick="us"/"eu"/"none", shelves=1, front="doors"/"drawers"/"none", hinge_system=..., runner_system=...)` |
| doors | `front="doors", doors=1/2, door_style="slab"/"shaker", overlay="full"/"half"/"inset"` (slab hinge count comes from the hinge system) |
| drawers | `front="drawers", drawers=3, slide="ball-bearing"/"undermount", drawer_joinery="dovetail"/"dado", runner_system=...` |
| open bookcase | `Bookcase(width, height, depth, shelves=4)` |
| desk / dining table / chair | `Desk(length, width)` (740 mm), `DiningTable(seats=6)`, `DiningChair()` |
| bed | `BedFrame("Queen (US)")`, `BedFrame("EU 160x200")` — opening = mattress + 10 mm |
| loose parts | `SlabDoor`, `ShakerDoor`, `DrawerBox`, `DrawerFront`, `FaceFrame`, `CupHinge`, `HingePlate`, `BallBearingSlide`, `UndermountSlide`, `ConfirmatScrew`, `MinifixHousing`, `MinifixBolt`, `ShelfPin` |

Sizing helpers: `hinge_overlay(overlay, C=5, plate=0)` (FA = C + 11 / 1.5 / −7 − P),
`door_size(opening_w, opening_h, overlay, doors=1)`,
`slide_clearance("ball-bearing", opening, side_t)` (opening − 25.4) or
`"undermount"` (inside = opening − 42). `Carcass` does not call
`door_size`, `hinge_overlay` or `plate_setback` any more: it reads its hinge
and runner systems (see vendor hardware below). Data and sources:
`cadbuildr.woodworking.standards`.

Carcass frame: +X front, +Y right, +Z up, left side grounded. Parts by role:
`cab.sides`, `.bottom`, `.top`, `.stretchers`, `.back`, `.kick_board`,
`.shelves`, `.pins`, `.doors`, `.hinges`, `.plates`, `.drawers`,
`.drawer_fronts`, `.slides`, `.screws`.

Carcass joints by hand: `j.butt(panel.end("b"), side.face("py").at(z, from_="a"), ButtSpec(fastener="confirmat"))`
(`cross=False` runs the board along the face; `across=` shifts it toward the
front). Dovetails: `j.dovetail(a.end("b").inside("ny"), b.end("a").inside("ny"), DovetailSpec(count=3, slope=1/8, tails="a"))`.

Buying list:

```python
from cadbuildr.woodworking import cut_list, nest_sheets, format_sheets, edge_banding_bom, hardware_bom
rows = cut_list(cab)
print(format_sheets(nest_sheets(rows, sheet=(2440, 1220), kerf=4)))  # grain along 2440 for ply
edge_banding_bom(rows)   # tape per material: thickness + 4 mm wide, +25 mm per edge
hardware_bom(cab)        # {"CupHinge (full overlay)": 2, "ShelfPin": 4, ...}
```

Errors: `CarcassError`, `DoorError`, `HardwareError`, `FurnitureError`
(bad sizes / options), `JointCollisionError` (two joints on the same wood),
`ClosureError` (a hinge arm that misses its plate, rails that do not meet).

## Kitchens, fitted runs and vendor hardware

```python
from cadbuildr.woodworking.kitchen import Kitchen, Room, Unit, WallUnit
k = Kitchen(
    Room(wall_a=3600, wall_b=2800),                       # walls: lengths from the corner
    [Unit("blind-corner", 1000), Unit("hob", 600), Unit("fridge", 600)],   # run A, from the corner
    [Unit("dishwasher", 600), Unit("sink", 800, doors=2)],                 # run B, after the corner filler
    wall_a=[WallUnit(1000, 600)],                         # optional wall units: WallUnit(start, width)
    cabinets="eu-frameless", hinges="generic", runners="generic-undermount",
)
k.fit_checks(); k.cut_list(); k.bom()
```

- L-shaped: run A starts in the corner with `Unit("blind-corner", w)`.
  Straight (galley / kitchenette): leave out `run_b`, no blind corner:
  `Kitchen(Room(wall_a=2400), [Unit("sink", 600), Unit("drawers", 600)])`.
- Unit kinds: `base`, `drawers`, `sink`, `hob`, `dishwasher`, `fridge`,
  `blind-corner`.
- `Room(wall_a, wall_b=0, ceiling=2500, windows_a=(), windows_b=(), services=())`:
  wall lengths in mm from the corner; `Opening(start, width, sill, height)`
  and `Service(kind, wall, at)` describe windows and water / waste / power.
- `wall_a` / `wall_b` of `Kitchen` take `WallUnit(start, width)` lists, not
  lengths.

Desk / storage / media wall → `FittedRun([FittedUnit(kind, width), ...],
upper_units=[UpperUnit(start, width, height, doors)], hinges=..., runners=...)`;
kinds `tall`, `open`, `base`, `drawers`, `knee` (open space under the top).
Put a carcass at each end of a knee space (`fitted.top_span`).

Hardware: pass hardware-system ids to `Carcass(hinge_system=..., runner_system=...)`,
`Kitchen(hinges=..., runners=...)` or `FittedRun(hinges=..., runners=...)`.
The generic ids always work. Vendor ids (`blum-clip-top-blumotion-110`,
`hettich-sensys-8645i-110`, `hafele-metalla-510-110`; runners
`blum-tandem-560h`, `hettich-actro-5d-40`, `hafele-matrix-um-a30-sc`,
`accuride-3832e`...) need that vendor's package installed and imported.
Swapping vendors = changing those ids; build one swapped variant in the
project's tests.

`fit_checks()` returns issues, each with a `fix`: fix them before showing a
design. Reports: `cadbuildr.woodworking.report.checks_html(checks, title, rules=...)`.

## Hierarchical assemblies: one subassembly per functional group

Anything with 5+ parts must read like the object in the part tree —
`chair → back / seat / legs`, not 60 flat siblings:

```python
back = Assembly(name="back")          # self-contained group
back.add_component(rear_left)         # group's grounded root
screwed_overlap(back, rail, rear_left, ...)   # internal joints only

chair = Assembly(name="chair")
chair.add_component(back)             # no tf: groups share the chair frame

seat = Assembly(name="seat")
seat.add_component(stringer, tf={"translation": [x, y, z],
                                 "rotation": [w, x, y, z]})  # named pose
chair.add_component(seat)

# Fasten group→group with screws ONLY (no placement) at the top:
screwed_overlap(chair, stringer, rear_left, ..., join=False)
```

- A group is SELF-CONTAINED: its placement joints reference only its
  own parts. Roots that a joint can't reach get a **named pose
  constant** via `add_component(part, tf=...)`.
- Group→group fastening = top-level `join=False` crossings (screws +
  bores, no placement). Bridge parts (front legs, arms) also live at
  the top level — their joints may reference parts INSIDE an already
  placed group.
- ORDER MATTERS: `chair.add_component(group)` BEFORE any top-level
  joint that references the group's parts (anchor frames must chain).
- Full worked example: `examples/adirondack_chair.py` in this package.

## Cutting geometry no joint makes

`pocket_cut`, `offset_pocket_cut`, `shoulder_cuts` and `CUT_MARGIN` are
the cut helpers every joint uses (sketch on an anchor's plane, cut into
the part). Use them — not your own extrusions — when a part needs a
matching cut a joint doesn't make, so the shapes stay in sync.
