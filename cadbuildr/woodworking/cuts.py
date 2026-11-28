"""Cut helpers shared by every joint: rectangular pockets and tenon shoulders.

Public so projects can cut matching geometry where no joint applies — e.g.
the far end of a rail that a loop-closing connection does not cut for them
(``joinery-chair``). Every helper sketches on an anchor's plane and cuts
INTO the part (along the anchor's -Z).
"""

from __future__ import annotations

from typing import Any

from cadbuildr.foundation import Extrusion, Point, Rectangle, Sketch, anchor_plane

# Cuts extend slightly past the stock surfaces so coincident faces don't
# leave zero-thickness slivers.
CUT_MARGIN = 0.5


def pocket_cut(anchor: Any, size_x: float, size_y: float, depth: float) -> Extrusion:
    """A rectangular cut sketched on the anchor plane, going into the part."""
    sketch = Sketch(anchor_plane(anchor))
    pocket = Rectangle.from_center_and_sides(sketch.origin, size_x, size_y)
    return Extrusion(pocket, 0.0, -depth, cut=True)


def shoulder_cuts(
    end_anchor: Any,
    stock_w: float,
    stock_h: float,
    tenon_w: float,
    tenon_h: float,
    depth: float,
) -> list[Extrusion]:
    """Four strip cuts around the tenon on the beam end plane."""
    sketch = Sketch(anchor_plane(end_anchor))
    strip_x = (stock_w - tenon_w) / 2.0
    strip_y = (stock_h - tenon_h) / 2.0
    cuts = []
    if strip_x > 0:
        for side in (1.0, -1.0):
            center = Point(
                sketch, side * (tenon_w / 2.0 + strip_x / 2.0 + CUT_MARGIN / 2.0), 0.0
            )
            rect = Rectangle.from_center_and_sides(
                center, strip_x + CUT_MARGIN, stock_h + 2 * CUT_MARGIN
            )
            cuts.append(Extrusion(rect, 0.0, -depth, cut=True))
    if strip_y > 0:
        for side in (1.0, -1.0):
            center = Point(
                sketch, 0.0, side * (tenon_h / 2.0 + strip_y / 2.0 + CUT_MARGIN / 2.0)
            )
            rect = Rectangle.from_center_and_sides(
                center, tenon_w, strip_y + CUT_MARGIN
            )
            cuts.append(Extrusion(rect, 0.0, -depth, cut=True))
    return cuts


def offset_pocket_cut(
    anchor: Any,
    center: tuple[float, float],
    size_x: float,
    size_y: float,
    depth: float,
) -> Extrusion:
    """Rectangular cut on the anchor plane at an off-center position."""
    sketch = Sketch(anchor_plane(anchor))
    rect = Rectangle.from_center_and_sides(
        Point(sketch, center[0], center[1]), size_x, size_y
    )
    return Extrusion(rect, 0.0, -depth, cut=True)
