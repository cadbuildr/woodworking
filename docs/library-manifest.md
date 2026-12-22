# Library ribbon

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

Kitchens (`Kitchen`, `Room`, `Unit`) and hardware systems are not on the
ribbon yet. Import them from `cadbuildr.woodworking.kitchen` and
`cadbuildr.woodworking.systems`.
