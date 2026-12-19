"""Round dining table — a 1000 mm oak top on a four-leg,
mortise-and-tenon leg-and-apron frame.

The frame is the library's `TableFrame` (legs + aprons, loop-checked); the
round top is a disc that seats on the leg tops through anchors, the same
way `TableFrame` seats its rectangular top.
"""

from cadbuildr.foundation import (
    Circle,
    Extrusion,
    Part,
    RigidJoint,
    Sketch,
    make_anchor,
    show,
)
from cadbuildr.woodworking import TableFrame

DIAMETER, TOP_T = 1000.0, 28.0
FRAME, LEG = 620.0, 55.0  # square frame under the top (outside of the legs)


class RoundTop(Part):
    def __init__(self, diameter: float, thickness: float):
        sketch = Sketch(self.xy())
        self.add_operation(Extrusion(Circle(sketch.origin, diameter / 2.0), thickness))
        self.add_anchor(make_anchor("seat", (0.0, 0.0, 0.0), z_down=True))
        self.paint("#b8864b")


table = TableFrame(
    FRAME, FRAME, 750.0 - TOP_T, leg=LEG, apron_height=90, with_top=False
)
top = RoundTop(DIAMETER, TOP_T)
centre = (
    table.legs[0]
    .anchor("end_b")
    .offset([(FRAME - LEG) / 2.0] * 2 + [0.0], name="top_centre")
)
table.add_joint(RigidJoint(parent_anchor=centre, child_anchor=top.anchor("seat")))
show(table)
