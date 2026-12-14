# Changelog

All notable changes to `cadbuildr-woodworking` are listed here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/);
versions follow [Semantic Versioning](https://semver.org/).

## [0.4.1] - 2026-12-14

### Changed
- Works with `cadbuildr-foundation` 0.4: the pin is now `>=0.3.0,<0.5.0`,
  so installing it no longer downgrades Foundation (stdlib dev pin `<0.7.0`).

## [0.4.0] - 2026-11-28

### Added
- Nov-27 refactor: library manifest for
  every joint, stock catalog (`Lumber`, `Panel`, `Dowel`, `Board`), the
  `Joinery` builder with sites and specs, dados, `pocket_screw`,
  `screwed_overlap`, projects (`TableFrame`, `Bookshelf`, `PictureFrame`,
  `FingerJointBox`) and cut lists (`cut_list`, `format_cut_list`,
  `optimize_lengths`).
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
