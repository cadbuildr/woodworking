"""Standard stock: dimensional lumber and sheet goods.

What a woodworker buys, sized by the name on the rack instead of by
millimetres typed by hand:

- :class:`Lumber` — dimensional lumber by nominal size (``"2x4"`` is
  38 × 89 mm actual) or metric planed sizes (``"45x95"``). A ``Board``
  lying flat: ``width`` is the wide face, ``thickness`` the narrow one.
- :class:`Panel` — sheet goods (plywood, MDF, particleboard, OSB) by
  nominal sheet thickness, with optional edge banding recorded for the
  cut list (banding length per panel).

Both are ordinary ``Board`` subclasses, so every joint and the cut list
work on them unchanged.
"""

from __future__ import annotations

from typing import ClassVar, Literal

from cadbuildr.foundation.library import Color, Num, OneOf, part

from .board import Board

# Actual (dressed) cross-sections in mm: (thickness, width).
LUMBER_SIZES: dict[str, dict[str, float]] = {
    # US / Canada nominal softwood (S4S, kiln dried)
    "1x2": {"thickness": 19.0, "width": 38.0},
    "1x3": {"thickness": 19.0, "width": 64.0},
    "1x4": {"thickness": 19.0, "width": 89.0},
    "1x6": {"thickness": 19.0, "width": 140.0},
    "1x8": {"thickness": 19.0, "width": 184.0},
    "1x10": {"thickness": 19.0, "width": 235.0},
    "1x12": {"thickness": 19.0, "width": 286.0},
    "2x2": {"thickness": 38.0, "width": 38.0},
    "2x3": {"thickness": 38.0, "width": 64.0},
    "2x4": {"thickness": 38.0, "width": 89.0},
    "2x6": {"thickness": 38.0, "width": 140.0},
    "2x8": {"thickness": 38.0, "width": 184.0},
    "2x10": {"thickness": 38.0, "width": 235.0},
    "2x12": {"thickness": 38.0, "width": 286.0},
    "4x4": {"thickness": 89.0, "width": 89.0},
    "6x6": {"thickness": 140.0, "width": 140.0},
    # Metric planed (PAR / CLS) sizes, thickness x width
    "22x95": {"thickness": 22.0, "width": 95.0},
    "28x145": {"thickness": 28.0, "width": 145.0},
    "45x45": {"thickness": 45.0, "width": 45.0},
    "45x70": {"thickness": 45.0, "width": 70.0},
    "45x95": {"thickness": 45.0, "width": 95.0},
    "45x145": {"thickness": 45.0, "width": 145.0},
    "45x195": {"thickness": 45.0, "width": 195.0},
    "70x70": {"thickness": 70.0, "width": 70.0},
    "95x95": {"thickness": 95.0, "width": 95.0},
}

# Nominal sheet thickness -> actual mm.
SHEET_THICKNESS: dict[str, float] = {
    "3 mm": 3.0,
    "6 mm": 6.0,
    "8 mm": 8.0,
    "9 mm": 9.0,
    "12 mm": 12.0,
    "15 mm": 15.0,
    "16 mm": 16.0,
    "18 mm": 18.0,
    "19 mm": 19.0,
    "25 mm": 25.0,
    '1/4" ply': 5.2,
    '1/2" ply': 11.9,
    '3/4" ply': 18.3,
}

SHEET_MATERIALS: dict[str, str] = {
    "plywood": "#d8b98a",
    "birch plywood": "#e8d3ad",
    "mdf": "#a8865e",
    "particleboard": "#c2a477",
    "osb": "#c9a25f",
    "melamine": "#ecebe6",
}

# Sheet materials with a visible grain: their pieces keep the panel length
# (+Z) along the sheet's long side when nested (veneered ply, OSB strands).
GRAIN_MATERIALS = frozenset({"plywood", "birch plywood", "osb"})

# Full sheet sizes (width x length, mm) for stock optimisation.
SHEET_SIZES: dict[str, tuple[float, float]] = {
    "4x8 ft": (1220.0, 2440.0),
    "2500x1250": (1250.0, 2500.0),
    "2440x1220": (1220.0, 2440.0),
    "2800x2070": (2070.0, 2800.0),
}

EdgeBanding = Literal["none", "front", "long edges", "all"]


@part(
    category="Stock/Lumber",
    name="Dimensional lumber",
    standard="ALSC PS 20 (US nominal) / EN 336 (metric)",
)
class Lumber(Board):
    """Dimensional lumber by its nominal name, lying flat like a board.

    ``Lumber("2x4", 2400)`` is a 38 × 89 mm stud 2.4 m long. The wide face
    is the ``top()``/``bottom()`` (±Y), the narrow faces are ``edge()``.

    Args:
        size: nominal size; US names (``"2x4"``) use dressed sizes, metric
            names are thickness × width in mm.
        length: along +Z.
        color: paint colour (None leaves the part unpainted).
    """

    SIZES: ClassVar[dict] = LUMBER_SIZES

    def __init__(
        self,
        size: OneOf[LUMBER_SIZES] = "2x4",
        length: Num(min=50, max=6000, step=10) = 2400.0,
        color: Color | None = "#d9bc88",
    ):
        if size not in self.SIZES:
            raise ValueError(
                f"Unknown lumber size {size!r}: choose one of {sorted(self.SIZES)}"
            )
        dims = self.SIZES[size]
        super().__init__(dims["width"], dims["thickness"], length, color=color)
        self.size = size


@part(
    category="Stock/Sheet goods",
    name="Sheet panel",
    configurations={
        "Cabinet side": dict(
            width=560, length=720, thickness="18 mm", edge_banding="front"
        ),
        "Cabinet back": dict(width=600, length=720, thickness="6 mm"),
        "Shelf": dict(width=300, length=800, thickness="18 mm", edge_banding="front"),
    },
)
class Panel(Board):
    """A panel cut from sheet goods (plywood, MDF, particleboard, OSB).

    Geometrically a ``Board`` (``width`` across, ``length`` along +Z,
    thickness through ±Y), sized by the nominal sheet thickness. Edge
    banding is recorded (``banded_edges``, ``edge_banding_length()``) for
    the cut list; the geometry stays the core panel.

    Args:
        width: panel width (across).
        length: panel length (along +Z; grain direction for veneered ply).
        thickness: nominal sheet thickness.
        material: sheet material (sets the colour).
        edge_banding: which edges get banding — ``front`` (the +X long
            edge), ``long edges`` (both long edges) or ``all`` four.
    """

    THICKNESS: ClassVar[dict] = SHEET_THICKNESS
    MATERIALS: ClassVar[dict] = SHEET_MATERIALS

    def __init__(
        self,
        width: Num(min=20, max=2800, step=1) = 600.0,
        length: Num(min=20, max=2800, step=1) = 800.0,
        thickness: OneOf[SHEET_THICKNESS] = "18 mm",
        material: Literal[
            "plywood", "birch plywood", "mdf", "particleboard", "osb", "melamine"
        ] = "plywood",
        edge_banding: EdgeBanding = "none",
    ):
        if thickness not in self.THICKNESS:
            raise ValueError(
                f"Unknown sheet thickness {thickness!r}: choose one of "
                f"{list(self.THICKNESS)}"
            )
        if material not in self.MATERIALS:
            raise ValueError(
                f"Unknown sheet material {material!r}: choose one of "
                f"{list(self.MATERIALS)}"
            )
        banded = {
            "none": (),
            "front": ("px",),
            "long edges": ("px", "nx"),
            "all": ("px", "nx", "end_a", "end_b"),
        }
        if edge_banding not in banded:
            raise ValueError(
                f"Unknown edge_banding {edge_banding!r}: choose one of {list(banded)}"
            )
        t = self.THICKNESS[thickness]
        if t > width:
            raise ValueError(
                f"Panel width {width:g} is thinner than the sheet ({t:g} mm)"
            )
        super().__init__(width, t, length, color=self.MATERIALS[material])
        # Set after the Part init (it resets instance state).
        self.nominal_thickness = thickness
        self.material = material
        self.banded_edges: tuple[str, ...] = banded[edge_banding]

    @property
    def grain(self) -> bool:
        """True when the face has a grain that must run along the panel
        length (+Z); MDF, particleboard and plain melamine may rotate."""
        return self.material in GRAIN_MATERIALS

    def edge_banding_length(self) -> float:
        """Total banding length (mm) for the banded edges of this panel."""
        total = 0.0
        for edge in self.banded_edges:
            total += self.length if edge in ("px", "nx") else self.width
        return total
