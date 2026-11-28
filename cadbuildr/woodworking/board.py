"""Board: flat rectangular stock (a wide, thin Beam) with face-first naming.

Slat-and-screw construction (decks, fence pickets, Adirondack chairs)
thinks in BOARDS: a broad top/bottom face you screw through, narrow
edges, and two ends. ``Board(width, thickness, length)`` maps onto
``Beam(width, height=thickness, length)`` so every joint in this
library keeps working, and adds the vocabulary that matters for flat
stock: ``top()``/``bottom()`` are the broad faces (±y), ``edge()`` the
narrow sides (±x).
"""

from __future__ import annotations

from cadbuildr.foundation.library import Color, Num, part

from cadbuildr.woodworking.beam import Beam


@part(
    category="Stock/Boards",
    name="Board",
    configurations={
        "Shelf 250×19": dict(width=250, thickness=19, length=800),
        "Deck board 140×28": dict(width=140, thickness=28, length=2400),
        "Slat 88×20": dict(width=88, thickness=20, length=470),
    },
)
class Board(Beam):
    """Flat stock: ``width`` across (X), ``thickness`` through the broad
    face (Y), ``length`` along +Z.

    Args:
        width: across the broad face.
        thickness: through the broad face (must not exceed ``width``).
        length: along +Z.
        color: paint colour (None leaves the part unpainted).
    """

    def __init__(
        self,
        width: Num(min=10, max=1200, step=1) = 140.0,
        thickness: Num(min=2, max=100, step=0.5) = 19.0,
        length: Num(min=10, max=6000, step=10) = 600.0,
        color: Color | None = "#a97c50",
    ):
        if thickness > width:
            raise ValueError(
                f"Board thickness ({thickness}) exceeds width ({width}) — "
                "swap the arguments (a Board is wide and thin) or use Beam."
            )
        super().__init__(width, thickness, length, color=color)

    @property
    def thickness(self) -> float:
        return self.height

    def top(self):
        """Broad +y face location helper (same API as ``face('py')``)."""
        return self.face("py")

    def bottom(self):
        """Broad -y face location helper (same API as ``face('ny')``)."""
        return self.face("ny")

    def edge(self, which: str = "px"):
        """Narrow side face: ``px`` or ``nx``."""
        if which not in ("px", "nx"):
            raise ValueError("Board.edge() takes 'px' or 'nx'.")
        return self.face(which)
