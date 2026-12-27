# cadbuildr-woodworking

Design wood pieces and kitchens on CADbuildr Foundation: the joints cut and place the wood, the cabinets are drilled for real hardware, and you get the boards and parts to buy.

## Install

```bash
pip install cadbuildr-woodworking
pip install "cadbuildr-woodworking[stdlib]"   # vendor cabinet systems and real fasteners
```

`cadbuildr-foundation` 0.4 is installed with the package.
The `stdlib` extra adds `cadbuildr-stdlib`. Without it, cabinets and kitchens
use the generic hardware systems and skip the vendor ones.

## Example

```python
from cadbuildr.foundation import show
from cadbuildr.woodworking import BaseCabinet, cut_list, edge_banding_bom, hardware_bom, nest_sheets

cab = BaseCabinet(width=600, height=870, depth=560, toe_kick="eu", front="drawers", drawers=3)
rows = cut_list(cab)
print(len(nest_sheets(rows, sheet=(2440, 1220))), "sheets")   # grain kept along 2440
print(edge_banding_bom(rows), hardware_bom(cab))
show(cab)
```

## What's included

| Family | Import from `cadbuildr.woodworking` | Main items |
|---|---|---|
| Stock | `Beam`, `Board`, `Lumber`, `Panel` (3–25 mm, 16/18/19 mm, US ply actuals; ply, MDF, melamine), `Dowel` | ALSC PS 20, EN 336 |
| Joinery | `Joinery` with mortise & tenon, dado, box corner, miter, **dovetail**, **butt** (confirmat / Minifix / pocket) | — |
| Carcasses | `Carcass`, `BaseCabinet`, `WallCabinet`, `TallCabinet`, `Bookcase`: line boring Ø5 × 12 on 32 mm, 37 mm setback; back in groove / rabbet; toe kick; shelves on pins | 32 mm system; US base 34-1/2" × 24", kick 4" × 3" |
| Hinges | `CupHinge` (full / half / inset), `HingePlate` (0/3/6/9): cup Ø35 × 13, boring 45/9.5, overlay `C + k − P` | Blum CLIP top 110° tables (compatible) |
| Slides | `BallBearingSlide` (45.7 high, 12.7 per side, 250–700), `UndermountSlide` (opening − 42, 13 mm recess) | Accuride 3832E, Blum TANDEM 563H (compatible) |
| Connectors | `ConfirmatScrew` 7×50, `MinifixHousing` Ø15 × 12.5 at B = 24, `MinifixBolt`, `ShelfPin` 5 mm | Häfele (compatible) |
| Doors & drawers | `SlabDoor`, `ShakerDoor`, `DrawerFront`, `DrawerBox` (dovetail / dado), `FaceFrame` (pocket / mortise), `door_size` | — |
| Timber framing | `Framework`, `Timber`, `Face`, `Peg`: members at any angle, tenons, housings, scarfs, curved braces, pegs, `cut_list()` | — |
| Furniture | `Desk` (740 mm), `DiningTable` (600 mm per seat), `DiningChair` (450 seat), `BedFrame` (twin…king, EU 90–180 × 200) | EN 527-1, Neufert, mattress sizes |
| Projects | `TableFrame`, `Bookshelf`, `PictureFrame`, `FingerJointBox` | — |
| Cut list | `cut_list`, `optimize_lengths`, `nest_sheets` (2440 × 1220, grain), `edge_banding_bom`, `hardware_bom` | — |

Every source is listed in `cadbuildr/woodworking/standards.py`.

## Requirements

`cadbuildr-foundation` 0.3 (PyPI). `cadbuildr-stdlib` is a dev / optional
dependency: its `WoodScrew` is what `screwed_overlap` and `pocket_screw`
usually drive. The JOINERY demo site in `github-io/` runs every snippet of
`github-io/src/examples.json` (tested by `tests/test_demo_examples.py`).
Used by the `joinery-chair` and `playground` projects (PyPI dependency).

## Usage

```python
from cadbuildr.foundation import show
from cadbuildr.woodworking import Beam, FingerSpec, Joinery, TenonSpec

# A four-corner finger-jointed box — the last corner closes the loop and is
# checked by foundation's loop closure (ClosureError if the lengths don't add up).
a, c = Beam(120, 18, 300), Beam(120, 18, 300)
b, d = Beam(120, 18, 200), Beam(120, 18, 200)
j = Joinery()
spec = FingerSpec(count=6)
j.box_corner(a.end("b").inside("ny"), b.end("a").inside("ny"), spec)
j.box_corner(b.end("b").inside("ny"), c.end("a").inside("ny"), spec)
j.box_corner(c.end("b").inside("ny"), d.end("a").inside("ny"), spec)
j.box_corner(d.end("b").inside("ny"), a.end("a").inside("ny"), spec)
show(j.build(ground=a))  # validate -> one Connection per joint (cut + place / close)
```

Whole projects are configurable assemblies:

```python
from cadbuildr.foundation import show
from cadbuildr.woodworking import Bookshelf, TableFrame, cut_list, format_cut_list

table = TableFrame(length=1200, width=700, height=740)   # or a named configuration
print(format_cut_list(cut_list(table)))
show(Bookshelf(height=1800, width=800, depth=280, shelves=5))
```

## Library manifest

`python -m cadbuildr.foundation.library manifest cadbuildr.woodworking` lists
every item, grouped on the Woodworking ribbon:

| Section | Items |
|---|---|
| Stock | `Beam`, `Board`, `Lumber` (`"2x4"`, `"45x95"`…), `Panel` (plywood/MDF/…, edge banding), `Dowel` |
| Joinery | site operations `joinery_mortise_and_tenon`, `joinery_dado`, `joinery_box_corner`, `joinery_miter` (sites are picked, specs are object forms) |
| Quick joints | the one-liners: `mortise_and_tenon`, `dado_joint`, `rabbet_joint`, `cross_lap`, `end_lap`, `butt_joint`, `doweled_butt`, `mitered_butt`, `box_joint`, `through_dovetail`, `sliding_dovetail`, `edge_joint`, `tongue_and_groove` |
| Fastening | `screwed_overlap` (slat construction), `pocket_screw` (pocket-hole joinery) |
| Projects | `TableFrame` (dining / coffee / side table, stool), `Bookshelf`, `PictureFrame`, `FingerJointBox` |
| Cabinetry | `Carcass`, `BaseCabinet`, `WallCabinet`, `TallCabinet`, `Bookcase` |
| Doors & drawers | `SlabDoor`, `ShakerDoor`, `DrawerFront`, `DrawerBox`, `FaceFrame` |
| Hardware | `CupHinge`, `HingePlate`, `BallBearingSlide`, `UndermountSlide`, `ConfirmatScrew`, `MinifixHousing`, `MinifixBolt`, `ShelfPin` |
| Furniture | `Desk`, `DiningTable`, `DiningChair`, `BedFrame` |

## Two API levels

- **`Joinery` (preferred)** — explicit sites and specs (`TenonSpec`,
  `DadoSpec`, `FingerSpec`, `MiterSpec`); `build(ground=...)` checks site
  reuse, collisions inside shared wood and loop closure.
- **One-liners** (`mortise_and_tenon(assembly, rail, leg, face="px", at=280)`)
  — a single illustrative joint; they guess ends and cannot close loops.

## Cut lists

`cut_list(assembly)` groups every `Beam`/`Board`/`Lumber`/`Panel` into rows
(section × length × material, edge banding for panels);
`optimize_lengths(rows, stock_length=2400, kerf=3, section=(38, 89))` packs
the pieces onto stock boards.

## Cabinetry

All carcass hardware is drilled where the datasheet puts it: shelf-pin rows
37 mm in on the 32 mm grid, hinge plates on the 37 mm line, cup bores
22.5 mm from the door edge at C = 5. Each hinge arm closes a kinematic
loop on its mounting plate, so a wrong overlay, crank or setback raises
instead of leaving a floating hinge.

```python
from cadbuildr.woodworking import Carcass, DrawerBox, ShakerDoor
Carcass(kind="wall", width=800, height=720, depth=320, doors=2, door_style="shaker", overlay="inset")
DrawerBox(500, 450, 150, joinery="dovetail")
```

### Hardware systems

A carcass is bored for a **hardware system**, not a hard-coded hinge
(`cadbuildr.woodworking.systems`): `Carcass(hinge_system=..., runner_system=...)`.
The system decides the cup position (drilling distance C), the hinge count per
door height, the mounting-plate holes on the side, the runner length for the
inside depth, the drawer-box width and the runner fixing holes, and each placed
part carries the vendor SKU's BOM line. The generic systems (`generic`,
`generic-undermount`, `generic-ball-bearing`) are built from `standards`;
vendor catalogs register their own (`cadbuildr-vendor-blum`,
`cadbuildr-vendor-hettich`, `cadbuildr-vendor-hafele`,
`cadbuildr-vendor-accuride`). Swapping the vendor of a design changes only the
two system ids.

## Timber framing

`Framework` is for frames, trusses and chairs, where members meet at any angle
or are sawn to a curve. Everything is drawn in the coordinates of the finished
frame, so a joint is described once and cuts both members.

```python
from cadbuildr.foundation import show
from cadbuildr.woodworking import Face, Framework

fr = Framework()
front = Face((0, 0, 0), (1, 0, 0), (0, 0, 1))        # u across, v up
post = fr.timber("post", front, [(-90, 0), (90, 0), (90, 2400), (-90, 2400)], 180, along=(0, 1))
beam = fr.timber("beam", front, [(90, 2000), (1500, 2000), (1500, 2200), (90, 2200)], 160)

end = front.sub((90, 2100), (0, 1), (-1, 0))         # u up the shoulder, v into the post
fr.tenon(beam, post, end, [(-70, 0), (70, 0), (70, 120), (-70, 120)], 45,
         pegs=[(-35, 55), (35, 55)], span=(-90, 90), joint="beam tenon")

show(fr.build(post))
print(fr.cut_list())
```

- `Timber`: `grow`, `cut`, `bore`, `chamfer`, all in frame coordinates;
  `ease=4` rounds the long edges and leaves the joints crisp.
- `Framework.mate` records a joint whose cuts are made by hand, such as a housing.
- `brace_outline` and `scarf_outlines` in `cadbuildr.woodworking.timber` draw
  curved braces and keyed scarfs.
- `Framework.pulled_apart` saws a joint out of the frame and spreads it open.
- Each joint has its own mark, so a member only mates with its own neighbour,
  and `build` checks every closed loop.

## Kitchens

`cadbuildr.woodworking.kitchen` plans an L-shaped or a straight kitchen from a
room (walls, windows, water / waste points) and runs of units (blind corner,
drawers, hob, sink, dishwasher, tall fridge housing) on a **cabinet system**
(`eu-frameless` here, `ikea-metod` in `cadbuildr-vendor-ikea`): carcasses
bored for the chosen hardware, worktops with sink / hob cut-outs, plinths,
corner filler and blind panel, wall units. `Kitchen.fit_checks()` checks run
lengths, front gaps (vendor gap table), the corner, appliance niches,
cut-outs, hob clearances, windows, services, worktop stock; `cut_list()` and
`bom()` (vendor part numbers and links) are the outputs, and
`fit_checks_html` / `fit_checks_markdown` turn the checks into a report.
Every planning value in `kitchen.standards` carries its source (EN 1116,
IKEA, nobilia, Bosch, Liebherr, NKBA...) or is listed in `ESTIMATED`.

```python
from cadbuildr.woodworking.kitchen import Kitchen, Room, Unit
l_shape = Kitchen(Room(wall_a=3600, wall_b=2800),
                  [Unit("blind-corner", 1000), Unit("hob", 600), Unit("fridge", 600)],
                  [Unit("dishwasher", 600), Unit("sink", 800, doors=2)])
galley = Kitchen(Room(wall_a=2400), [Unit("sink", 600), Unit("drawers", 600)])
galley.fit_checks(); galley.cut_list(); galley.bom()
```

`examples/kitchen_l_shape.py` is the full generic example;
`cadbuildr-vendor-ikea`'s `examples/l_kitchen_metod_blum.py` the same kitchen
on IKEA METOD frames with Blum hardware.

## Fitted runs

`FittedRun` is a straight run of carcasses against one wall with one
continuous top over the low units: a desk-and-storage wall, a media wall, a
utility run. Units are `FittedUnit("tall" | "open" | "base" | "drawers" |
"knee", width)`; `UpperUnit(start, width, height, doors)` hangs wall
cabinets or open shelves above. Every carcass is bored for the run's
`hinges=` / `runners=` systems. `fit_checks()` (rules in `FITTED_RULES`)
checks the run length, front gaps, the desk height and knee spaces
(EN 527-1), unsupported top spans, top stock lengths and the wall units
against the top and the windows; `cut_list()` and `bom()` as for a kitchen.

```python
from cadbuildr.woodworking import FittedRun, FittedUnit, UpperUnit
desk = FittedRun([FittedUnit("tall", 600), FittedUnit("drawers", 450),
                  FittedUnit("knee", 1100), FittedUnit("drawers", 450)],
                 upper_units=[UpperUnit(1050, 600, 400, doors=0)],
                 hinges="blum-clip-top-blumotion-110", runners="blum-tandem-560h")
```

Frame: the run starts at x = 0 along +X, its wall is y = 0 with the room at
+Y, z = 0 the floor; `FittedRun.place_on(start, direction)` gives the
`ground` arguments for any wall. `examples/desk_wall.py` is a full desk wall.

## Learn more

- API reference for agents: [`SKILL.md`](SKILL.md)
- Guides:
  - [Joinery](docs/joinery.md): the `Joinery` builder and the one-liner joints
  - [Cabinetry](docs/cabinetry.md): carcasses, doors, drawers and furniture
  - [Hardware systems](docs/hardware-systems.md): the hinge and runner data cabinets are drilled from
  - [Kitchens](docs/kitchens.md): planning a kitchen run, its checks and outputs
  - [Cut lists](docs/cut-lists.md): boards, sheets, edge banding and hardware
  - [Library ribbon](docs/library-manifest.md): the Woodworking ribbon, grouped by section
- Examples:
  - [`examples/adirondack_chair.py`](examples/adirondack_chair.py): a slat chair with screwed boards
  - [`examples/kitchen_base_cabinet.py`](examples/kitchen_base_cabinet.py): an EU 800 mm base cabinet with its cut list
  - [`examples/kitchen_l_shape.py`](examples/kitchen_l_shape.py): an L-shaped kitchen with fit checks, cut list and BOM
  - [`examples/round_table.py`](examples/round_table.py): a round oak table on a mortise-and-tenon frame

## Planned

Half-blind and sliding dovetails on `Joinery`, bridle, haunched / wedged /
drawbored tenons, biscuits and dominos, scarf joints, hinge opening
kinematics, face-frame cabinets.
