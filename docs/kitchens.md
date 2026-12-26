# Kitchens

`cadbuildr.woodworking.kitchen` plans an L-shaped or straight kitchen from a
room, with one or two runs of units, wall units, worktops with sink and hob cut-outs, plinths,
a corner filler and a blind panel. Carcasses are bored for the chosen
hardware. `fit_checks()` checks the result, and `cut_list()` and `bom()`
give the outputs.

```python
from cadbuildr.woodworking.kitchen import Kitchen, Room, Unit

k = Kitchen(
    Room(wall_a=3600, wall_b=2800),
    [Unit("blind-corner", 1000), Unit("hob", 600), Unit("fridge", 600)],
    [Unit("dishwasher", 600), Unit("sink", 800, doors=2)],
)
k.fit_checks(); k.cut_list(); k.bom()
```

A straight kitchen has one run and no blind corner:

```python
galley = Kitchen(Room(wall_a=2400), [Unit("sink", 600), Unit("drawers", 600)])
```

## The room

`Room(wall_a, wall_b=0, ceiling=2500, windows_a=(), windows_b=(), services=())`
takes wall lengths in mm from the corner.

- `Opening(start, width, sill, height)`: a window or door, `start` measured
  along the wall from the corner.
- `Service(kind, wall, at, height=300)`: `kind` is `water`, `waste`, `power`
  or `gas`; `wall` is `"A"` or `"B"`.

## The runs

- In an L-shaped kitchen, `run_a` starts in the corner and must begin with
  `Unit("blind-corner", w)`, and `run_b` follows the corner filler.
- In a straight kitchen, `run_a` starts at the left end of wall A and `run_b`
  is left out.
- A `Unit(kind, width, doors=1, drawers=3, tall_height=None, appliance=None, label="")`
  is one floor unit. Kinds: `base`, `drawers`, `sink`, `hob` (drawers under a
  hob), `dishwasher` (an integrated appliance with no carcass), `fridge` (a
  tall housing with an integrated fridge), `blind-corner`.
- `wall_a` and `wall_b` take `WallUnit(start, width, height=None, doors=1)` lists.

`Kitchen(room, run_a, run_b=(), wall_a=(), wall_b=(), cabinets="eu-frameless",
hinges="generic", runners="generic-undermount", worktop=Worktop(), ...)`.
`cabinets` is a cabinet system id, `hinges` and `runners` are hardware system
ids (see [Hardware systems](hardware-systems.md)).

## Checks and outputs

- `fit_checks()` returns issues for run lengths, front gaps (vendor gap
  table), the corner, appliance niches, cut-outs, hob clearances, windows,
  services and worktop stock. Errors name the fix to make.
- `cut_list()` lists every panel of the made carcasses and fronts, plus the
  site-made worktops, plinths and fillers.
- `bom()` lists one row per article with vendor part numbers and links.

Each planning value in `kitchen.standards` carries its source (EN 1116, IKEA,
nobilia, Bosch, Liebherr, NKBA and others). Values that are not sourced are
listed in `ESTIMATED`.

The full example is [`examples/kitchen_l_shape.py`](../examples/kitchen_l_shape.py).
A single base cabinet is in [`examples/kitchen_base_cabinet.py`](../examples/kitchen_base_cabinet.py).

Kitchens are not on the Woodworking ribbon yet. Import them from
`cadbuildr.woodworking.kitchen`.
