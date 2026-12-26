# Cabinetry

Carcasses are built on the 32 mm system. Every hinge plate, shelf pin row,
cup bore and runner hole is drilled where the datasheet puts it. Each hinge
arm closes a kinematic loop on its mounting plate, so a wrong overlay, crank
or setback raises instead of leaving a floating hinge.

- Shelf-pin rows sit 37 mm in on the 32 mm grid.
- Hinge plates sit on the 37 mm line.
- Cup bores sit 22.5 mm from the door edge at C = 5 (the default drilling distance).

```python
from cadbuildr.woodworking import Carcass, DrawerBox, ShakerDoor

Carcass(kind="wall", width=800, height=720, depth=320, doors=2,
        door_style="shaker", overlay="inset")
DrawerBox(500, 450, 150, joinery="dovetail")
```

## Carcass parameters

The common ones: `kind` (`base`, `wall`, `tall`), `material`, `back`
(`groove`, `rabbet`, `none`), `joinery` (`confirmat`, `minifix`, `dado`),
`toe_kick` (`us`, `eu`, `none`), `shelves`, `front` (`doors`, `drawers`,
`none`), `doors`, `door_style`, `overlay`, `drawers`, `slide`,
`drawer_joinery`, `hardware`.

For hardware systems, corner units and appliance housings:

| Parameter | Default | What it does |
|---|---|---|
| `hinge_system` | `"generic"` | the hinge system the doors and sides are drilled for |
| `runner_system` | the generic runner for `slide` | the drawer runner system |
| `fixed_shelf` | `-1` (automatic) | height of a fixed shelf's underside; `0` for none |
| `doors_above_shelf` | `False` | hang the fronts only above the fixed shelf (an integrated appliance sits below) |
| `blind` | `0` | blind-corner width (mm) that the neighbouring run covers; takes one door |
| `blind_side` | `"left"` | the side the blind section starts from |
| `drilling_distance` | `5` mm | hinge cup drilling distance C, within the hinge system's range |

Hardware system ids are described in [Hardware systems](hardware-systems.md).

## Parts and joints

Carcass frame: +X front, +Y right, +Z up, left side grounded. Parts by role:
`cab.sides`, `.bottom`, `.top`, `.stretchers`, `.back`, `.kick_board`,
`.shelves`, `.pins`, `.doors`, `.hinges`, `.plates`, `.drawers`,
`.drawer_fronts`, `.slides`, `.screws`.

Carcass joints by hand:

```python
j.butt(panel.end("b"), side.face("py").at(z, from_="a"), ButtSpec(fastener="confirmat"))
j.dovetail(a.end("b").inside("ny"), b.end("a").inside("ny"), DovetailSpec(count=3, slope=1/8, tails="a"))
```

`cross=False` runs the board along the face; `across=` shifts it toward the
front.

## Sizing helpers

- `hinge_overlay(overlay, C=5, plate=0)`: FA = C + 11 / 1.5 / −7 − P for
  full / half / inset.
- `door_size(opening_width, opening_height, overlay, ...)`: door size for an opening.
- `slide_clearance("ball-bearing", opening, side_t)`: opening − 25.4, or
  `"undermount"`: inside = opening − 42.

`Carcass` does not call `door_size`, `hinge_overlay` or `plate_setback`. It
reads its hinge and runner systems instead.

## Furniture

- `Desk(length, width)`: 740 mm high.
- `DiningTable(seats=6)`: 600 mm per seat.
- `DiningChair()`: 450 mm seat.
- `BedFrame("Queen (US)")`, `BedFrame("EU 160x200")`: the opening is the
  mattress plus 10 mm.

## Errors

`CarcassError`, `DoorError`, `HardwareError` and `FurnitureError` for bad
sizes and options. `JointCollisionError` means two joints use the same wood.
`ClosureError` means a hinge arm misses its plate or rails do not meet.

Sources for every value are in `cadbuildr/woodworking/standards.py`.
