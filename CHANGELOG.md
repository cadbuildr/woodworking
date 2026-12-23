# Changelog

All notable changes to `cadbuildr-woodworking` are listed here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/);
versions follow [Semantic Versioning](https://semver.org/).

## [0.6.0] - 2026-12-19

### Added
- Hardware systems (`systems`): `HingeSystem` / `RunnerSystem` registries
  that vendor catalogs fill; `Carcass(hinge_system=..., runner_system=...)`
  bores for them and each hinge, plate and runner carries its SKU's BOM line.
- Kitchens (`kitchen`): `Kitchen` (L-shaped or straight), cabinet systems,
  appliance niches, fit checks, cut list, BOM; `fit_checks_html` /
  `fit_checks_markdown` reports with `KITCHEN_RULES`.
- Fitted runs (`fitted`): `FittedRun`, `FittedUnit`, `UpperUnit` for desk,
  storage and media walls, with `fitted.*` checks, cut list and BOM.
- `report`: `checks_html` / `checks_markdown` for any `fit_checks()` list.
- Examples: `desk_wall.py`, `kitchen_l_shape.py`, `kitchen_base_cabinet.py`,
  `round_table.py`.

### Changed
- Requires `cadbuildr-foundation>=0.4,<0.5`.

## [0.5.1] - 2026-12-16

### Changed
- Requires `cadbuildr-foundation>=0.4.0,<0.5.0` (0.3 is no longer supported).
- The package description now matches the README's first sentence.

## [0.5.0] - 2026-12-14

### Added
- Kitchens: `cadbuildr.woodworking.kitchen` plans a kitchen run from a wall
  layout (`plan`), builds base, wall and tall cabinets on a cabinet system
  (`cabinets`), places appliance niches (`appliances`), checks clearances and
  worktop joints (`checks`) and writes the cut list and hardware BOM
  (`outputs`). Size grids and clearances are cited in `kitchen.standards`.
- Cabinet systems (`systems`): vendor packages (Blum, IKEA METOD) register
  their carcass and hardware systems through the stdlib catalog entry points.
- Examples: `kitchen_base_cabinet.py`, `kitchen_l_shape.py`, `round_table.py`.
- Optional extra `stdlib` (`cadbuildr-stdlib`): vendor catalogs and real
  fasteners. Without it the kitchen and cabinet code skips vendor systems.

### Changed
- Works with `cadbuildr-foundation` 0.4 (`>=0.3.0,<0.5.0`); installing it no
  longer downgrades Foundation.
- `BallBearingSlide` and `UndermountSlide` accept any length from 200 to
  900 mm. They used to accept only a fixed list of standard lengths. An
  out-of-range length now raises `HardwareError` with the text
  `Slide length 950: 200…900 mm` (undermount: `Undermount length 950: 200…900 mm`).
- `Carcass` takes the slab-door hinge count from its hinge system instead of
  the door's built-in default.
- `Carcass` has new parameters: `hinge_system` (default `"generic"`),
  `runner_system` (default: the generic runner for `slide`), `fixed_shelf`,
  `doors_above_shelf`, `blind`, `blind_side` and `drilling_distance` (default 5 mm).
- `Carcass` no longer uses `door_size`, `hinge_overlay` or `plate_setback`.
  They are still exported.
- `hardware_bom` counts a part placed for a vendor SKU under that SKU's part
  number.

### Migration
- Code that imports `door_size`, `hinge_overlay` or `plate_setback` keeps
  working. To get the same numbers for a cabinet, read its hinge system
  (`cadbuildr.woodworking.systems.hinge_system`).
- Slide lengths outside the old lists now pass. Code that matched the old
  error text must match the new one.
- Pass `runner_system=` to pick a vendor drawer runner. `slide=` still selects
  the generic runner.

## [0.4.1] - 2026-12-14

### Changed
- Works with `cadbuildr-foundation` 0.4: the pin is now `>=0.3.0,<0.5.0`,
  so installing it no longer downgrades Foundation.

## [0.4.0] - 2026-11-28

### Added
- A library manifest covering every joint, a stock catalog (`Lumber`,
  `Panel`, `Dowel`, `Board`), the `Joinery` builder with sites and specs,
  dados, `pocket_screw`, `screwed_overlap`, projects (`TableFrame`,
  `Bookshelf`, `PictureFrame`, `FingerJointBox`) and cut lists (`cut_list`,
  `format_cut_list`, `optimize_lengths`).
- `SKILL.md` with the library API for agents.
- Cabinetry on the 32 mm system: `Carcass`, `BaseCabinet`, `WallCabinet`,
  `TallCabinet`, `Bookcase` (line boring, back in a groove or rabbet, toe
  kick, shelves on pins, confirmat / Minifix / dado joints).
- Hardware: `CupHinge` (full / half / inset), `HingePlate`,
  `BallBearingSlide`, `UndermountSlide`, `ConfirmatScrew`,
  `MinifixHousing`, `MinifixBolt`, `ShelfPin`, with typed interfaces.
- Doors and drawers: `SlabDoor`, `ShakerDoor`, `DrawerFront`, `DrawerBox`
  (dovetail or dado), `FaceFrame`; `door_size`, `hinge_overlay`.
- Furniture: `Desk`, `DiningTable`, `DiningChair`, `BedFrame` (US and EU
  mattress sizes).
- Joinery: `DovetailCorner` and `Butt` interfaces, `DadoSpec.across`.
- Cut list: `nest_sheets` (guillotine nesting with grain), `edge_banding_bom`,
  `hardware_bom`; cited data tables in `standards.py`.
- CI workflow (uv, Python 3.11 / 3.12, pytest).

### Changed
- Requires `cadbuildr-foundation>=0.3.0,<0.4.0`.
- The package installs standalone: no `workspace` sources.

## [0.2.3] and earlier
- Wood joinery one-liners and the JOINERY demo site.
