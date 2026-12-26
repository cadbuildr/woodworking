# Joinery

Joints cut the wood (pockets, shoulders, slots) and place the parts. You
never position joined parts by hand.

## Two API levels

- **`Joinery` (preferred)**: explicit sites and specs (`TenonSpec`,
  `DadoSpec`, `FingerSpec`, `MiterSpec`). `build(ground=...)` checks site
  reuse, collisions inside shared wood and loop closure.
- **One-liners** (`mortise_and_tenon(assembly, rail, leg, face="px", at=280)`):
  a single illustrative joint. They guess ends and faces and cannot close loops.
  Use `Joinery` for anything beyond one joint.

## A four-corner finger-jointed box

```python
from cadbuildr.foundation import show
from cadbuildr.woodworking import Beam, FingerSpec, Joinery

# The last corner closes the loop and is checked by foundation's loop
# closure (ClosureError if the lengths don't add up).
a, c = Beam(120, 18, 300), Beam(120, 18, 300)
b, d = Beam(120, 18, 200), Beam(120, 18, 200)
j = Joinery()
spec = FingerSpec(count=6)
j.box_corner(a.end("b").inside("ny"), b.end("a").inside("ny"), spec)
j.box_corner(b.end("b").inside("ny"), c.end("a").inside("ny"), spec)
j.box_corner(c.end("b").inside("ny"), d.end("a").inside("ny"), spec)
j.box_corner(d.end("b").inside("ny"), a.end("a").inside("ny"), spec)
show(j.build(ground=a))  # one Connection per joint (cut + place / close)
```

## Shelves in dados

```python
from cadbuildr.woodworking import Board, DadoSpec, Joinery

left, right = Board(280, 18, 900), Board(280, 18, 900)
shelf = Board(280, 18, 800 - 2 * 18 + 2 * 6)   # inner width + 2 dado depths
J = Joinery()
J.dado(shelf.end("a"), left.face("py").at(300, from_="a"), DadoSpec(depth=6))
J.dado(shelf.end("b"), right.face("ny").at(300, from_="a"), DadoSpec(depth=6))
case = J.build(ground=left)
```

`DadoSpec.depth` defaults to a third of the side. The slot runs across the
side face as wide as the shelf's thickness.

## Quick joints

The one-liners cover single joints: `mortise_and_tenon`, `dado_joint`,
`rabbet_joint`, `cross_lap`, `end_lap`, `butt_joint`, `doweled_butt`,
`mitered_butt`, `box_joint`, `through_dovetail`, `sliding_dovetail`,
`edge_joint`, `tongue_and_groove`. Pocket-hole and slat joints are in
`pocket_screw` and `screwed_overlap`.

## Planned

Half-blind and sliding dovetails on `Joinery`, bridle, haunched / wedged /
drawbored tenons, biscuits and dominos, scarf joints, hinge opening
kinematics, face-frame cabinets.
