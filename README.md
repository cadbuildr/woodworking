# cadbuildr.woodworking

## Summary

Wood joinery on CADbuildr foundation: stock (beams, boards, lumber, sheet panels), joints that cut and place the wood, a validating Joinery builder, pocket screws, furniture projects and cut lists.

## Tags

cad, python, wood, joinery, joints, furniture, cut-list, library

## Status

yellow — manifest complete; joints not yet on foundation typed interfaces

## Guidelines

- Joints consume explicit sites (`beam.end("b")`, `face.at(d, from_="a")`); never guess ends.
- Separate WHERE (sites) from WHAT (spec dataclasses with documented defaults).
- Validate interfaces as a set (`Joinery.build`): end reuse, collisions, loop closure.
- Library code places parts with joints and anchors only: no `translate` / `tf=`.
- Every configurable is decorated (`@part` / `@operation` / `@assembly`) and tested.
- Dimensions in mm; errors name the joint, the part and the fix.

## Dependencies

### Upstream

- (none)

### Downstream

- (none)

## Requirements

`cadbuildr-foundation` (PyPI). `cadbuildr-stdlib` is a dev / optional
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

## Planned

Half-blind and sliding dovetails on `Joinery`, bridle, haunched / wedged /
drawbored tenons, biscuits and dominos, scarf joints, cabinet and drawer
projects, sheet nesting.
