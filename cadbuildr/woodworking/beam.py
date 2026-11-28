"""Rectangular timber beam with joinery anchors."""

from __future__ import annotations

import numpy as np

from cadbuildr.foundation import (
    Circle,
    Extrusion,
    Part,
    Rectangle,
    Sketch,
    make_anchor,
)
from cadbuildr.foundation.library import Color, Num, part
from cadbuildr.foundation.math_utils import rotation_matrix_to_quaternion


def _face_quaternion(z_axis, x_axis):
    """Quaternion of a frame with the given local Z (outward normal) and X."""
    z = np.array(z_axis, dtype=float)
    x = np.array(x_axis, dtype=float)
    y = np.cross(z, x)
    return rotation_matrix_to_quaternion(np.column_stack([x, y, z]))


@part(
    category="Stock/Timber",
    name="Beam",
    configurations={
        "Table leg 45×45": dict(width=45, height=45, length=720),
        "Apron 22×90": dict(width=22, height=90, length=600),
        "Post 90×90": dict(width=90, height=90, length=2400),
    },
)
class Beam(Part):
    """A timber beam: cross-section ``width`` (X) × ``height`` (Y), extruded
    along +Z for ``length``.

    Joinery anchors (+Z = outward normal, X = clocking):

    - ``end_a`` / ``end_b`` — the two end faces (Z=0 / Z=length).
    - ``face_px`` / ``face_nx`` / ``face_py`` / ``face_ny`` — the four side
      faces, positioned at the beam start with the anchor X axis running along
      the beam, so ``beam.anchor("face_px").offset([at, 0, 0])`` is the point
      ``at`` millimeters down the beam on that face.
    """

    def __init__(
        self,
        width: Num(min=5, max=400, step=1) = 45.0,
        height: Num(min=5, max=400, step=1) = 45.0,
        length: Num(min=10, max=6000, step=10) = 600.0,
        color: Color | None = "#a97c50",
    ):
        """Args:
        width: cross-section along X.
        height: cross-section along Y.
        length: along +Z.
        color: paint colour (None leaves the part unpainted).
        """
        super().__init__()
        if min(width, height, length) <= 0:
            raise ValueError("Beam dimensions must be positive")
        self.width = width
        self.height = height
        self.length = length

        sketch = Sketch(self.xy())
        section = Rectangle.from_center_and_sides(sketch.origin, width, height)
        self.add_operation(Extrusion(section, length))

        self.add_anchor(make_anchor("end_a", (0.0, 0.0, 0.0), z_down=True))
        self.add_anchor(make_anchor("end_b", (0.0, 0.0, length)))

        along = (0.0, 0.0, 1.0)
        for name, normal, position in (
            ("face_px", (1.0, 0.0, 0.0), (width / 2.0, 0.0, 0.0)),
            ("face_nx", (-1.0, 0.0, 0.0), (-width / 2.0, 0.0, 0.0)),
            ("face_py", (0.0, 1.0, 0.0), (0.0, height / 2.0, 0.0)),
            ("face_ny", (0.0, -1.0, 0.0), (0.0, -height / 2.0, 0.0)),
        ):
            self.add_anchor(
                make_anchor(name, position, quaternion=_face_quaternion(normal, along))
            )

        if color is not None:
            self.paint(color)

    def face_thickness(self, face: str) -> float:
        """Material thickness behind a side face (drilling/mortising depth cap)."""
        if face in ("px", "nx"):
            return self.width
        if face in ("py", "ny"):
            return self.height
        raise ValueError(f"Unknown face '{face}': expected px/nx/py/ny")

    def end(self, which: str):
        """Precise end selection for joinery interfaces: ``beam.end("b")``."""
        from .sites import EndSite

        return EndSite(beam=self, which=which)

    def face(self, which: str):
        """Precise face selection: ``beam.face("px").at(280, from_="a")``."""
        from .sites import FaceSite

        return FaceSite(beam=self, which=which)


# Fluted dowel pins (DIN 68150 style): "<diameter>x<length>" in mm.
DOWEL_SIZES: dict[str, dict[str, float]] = {
    "6x30": {"diameter": 6.0, "length": 30.0},
    "8x30": {"diameter": 8.0, "length": 30.0},
    "8x40": {"diameter": 8.0, "length": 40.0},
    "10x40": {"diameter": 10.0, "length": 40.0},
    "10x50": {"diameter": 10.0, "length": 50.0},
    "12x60": {"diameter": 12.0, "length": 60.0},
}


@part(
    category="Hardware/Dowels",
    name="Dowel pin",
    configurations={k: dict(v) for k, v in DOWEL_SIZES.items()},
)
class Dowel(Part):
    """A cylindrical dowel pin. Its ``mid`` anchor (at half length, mate axis
    along the pin) drops onto a hole anchor so the pin spans the interface.

    Args:
        diameter: pin diameter (rule of thumb: about a third of the stock
            thickness).
        length: pin length; half of it goes into each piece.
        color: paint colour.
    """

    def __init__(
        self,
        diameter: Num(min=3, max=25, step=1) = 8.0,
        length: Num(min=10, max=120, step=1) = 40.0,
        color: Color = "#c9a36a",
    ):
        if diameter <= 0 or length <= 0:
            raise ValueError(
                f"Dowel diameter and length must be positive "
                f"(got {diameter:g} x {length:g})"
            )
        self.diameter = float(diameter)
        self.length = float(length)

        sketch = Sketch(self.xy())
        self.add_operation(
            Extrusion(Circle(sketch.origin, self.diameter / 2.0), self.length)
        )
        self.add_anchor(make_anchor("mid", (0.0, 0.0, self.length / 2.0), z_down=True))
        self.paint(color)
