"""Cut lists and stock optimisation for wood projects.

``cut_list(assembly)`` walks an assembly (nested groups included) and
groups every piece of stock — ``Beam``, ``Board``, ``Lumber``, ``Panel`` —
into identical rows (same section, length and material). Dimensions are the
rough stock before joinery (tenons and fingers are cut from that length).

``optimize_lengths(rows, stock_length=...)`` packs linear pieces onto stock
boards (first-fit decreasing with a saw kerf), the classic "how many 2.4 m
boards do I buy" question; ``format_cut_list`` renders the table as text.
Sheet-goods nesting is not here yet: panels are listed with their area.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable, Optional, Sequence

from .beam import Beam

# Lengths / sections are grouped after rounding to this many decimals.
_DECIMALS = 1


class CutListError(ValueError):
    """A cut list or stock optimisation cannot be produced."""


@dataclass(frozen=True)
class CutListRow:
    """``quantity`` identical pieces of stock.

    ``thickness`` × ``width`` is the section (thickness ≤ width), ``length``
    the rough length along the grain, ``kind`` the stock class (``Beam``,
    ``Board``, ``Lumber``, ``Panel``) and ``material`` its nominal name
    (lumber size, sheet material) when known.
    """

    item: int
    kind: str
    material: str
    thickness: float
    width: float
    length: float
    quantity: int
    edge_banding: float = 0.0  # mm of banding per piece (panels)
    names: tuple[str, ...] = field(default_factory=tuple)

    @property
    def board_length_total(self) -> float:
        """Total linear stock (mm) for this row."""
        return self.length * self.quantity

    @property
    def area(self) -> float:
        """Face area of all pieces (mm²) — the sheet-goods quantity."""
        return self.width * self.length * self.quantity


def _source(component: Any) -> Any:
    from cadbuildr.foundation.compute_functions import _SOURCE_COMPONENT_ATTR

    return getattr(component, _SOURCE_COMPONENT_ATTR, None) or component


def _walk(component: Any, seen: set[int]) -> Iterable[Any]:
    obj = _source(component)
    if id(obj) in seen:
        return
    seen.add(id(obj))
    if isinstance(obj, Beam):
        yield obj
        return
    for child in getattr(obj, "components", None) or []:
        yield from _walk(child, seen)


def stock_pieces(assembly_or_parts: Any) -> list[Beam]:
    """Every stock piece (``Beam`` and subclasses) of an assembly, or of a
    list of parts / assemblies, in tree order."""
    roots = (
        list(assembly_or_parts)
        if isinstance(assembly_or_parts, (list, tuple))
        else [assembly_or_parts]
    )
    seen: set[int] = set()
    out: list[Beam] = []
    for root in roots:
        out.extend(_walk(root, seen))
    return out


def _material(piece: Beam) -> str:
    if hasattr(piece, "size"):
        return str(piece.size)
    if hasattr(piece, "material"):
        nominal = getattr(piece, "nominal_thickness", "")
        return f"{piece.material} {nominal}".strip()
    return ""


def _name(piece: Beam) -> str:
    name = getattr(getattr(piece, "name", None), "value", None)
    return str(name) if name else type(piece).__name__


def cut_list(assembly_or_parts: Any) -> list[CutListRow]:
    """Group the stock of an assembly into identical rows, longest first."""
    groups: dict[tuple, list[Beam]] = {}
    for piece in stock_pieces(assembly_or_parts):
        thickness, width = sorted((float(piece.width), float(piece.height)))
        key = (
            type(piece).__name__,
            _material(piece),
            round(thickness, _DECIMALS),
            round(width, _DECIMALS),
            round(float(piece.length), _DECIMALS),
            round(float(getattr(piece, "edge_banding_length", lambda: 0.0)()), 1),
        )
        groups.setdefault(key, []).append(piece)
    ordered = sorted(groups.items(), key=lambda kv: (-kv[0][4], kv[0][0], kv[0][1]))
    rows = []
    for i, (key, pieces) in enumerate(ordered):
        kind, material, thickness, width, length, banding = key
        rows.append(
            CutListRow(
                item=i + 1,
                kind=kind,
                material=material,
                thickness=thickness,
                width=width,
                length=length,
                quantity=len(pieces),
                edge_banding=banding,
                names=tuple(_name(p) for p in pieces),
            )
        )
    return rows


def format_cut_list(rows: Sequence[CutListRow]) -> str:
    """The cut list as a fixed-width text table."""
    header = ("#", "Qty", "Stock", "Material", "T", "W", "L", "Banding")
    lines = [header]
    for r in rows:
        lines.append(
            (
                str(r.item),
                str(r.quantity),
                r.kind,
                r.material or "-",
                f"{r.thickness:g}",
                f"{r.width:g}",
                f"{r.length:g}",
                f"{r.edge_banding:g}" if r.edge_banding else "-",
            )
        )
    widths = [max(len(line[i]) for line in lines) for i in range(len(header))]
    return "\n".join(
        "  ".join(cell.ljust(w) for cell, w in zip(line, widths)) for line in lines
    )


@dataclass(frozen=True)
class StockBoard:
    """One stock board and the pieces cut from it (lengths in mm)."""

    stock_length: float
    cuts: tuple[float, ...]
    kerf: float

    @property
    def used(self) -> float:
        return sum(self.cuts) + self.kerf * max(len(self.cuts) - 1, 0)

    @property
    def offcut(self) -> float:
        return self.stock_length - self.used


def optimize_lengths(
    pieces: Sequence[float] | Sequence[CutListRow],
    stock_length: float = 2400.0,
    kerf: float = 3.0,
    section: Optional[tuple[float, float]] = None,
) -> list[StockBoard]:
    """Pack linear pieces onto stock boards (first-fit decreasing).

    ``pieces`` is a list of lengths, or cut-list rows (expanded by
    quantity; ``section=(thickness, width)`` keeps only the rows of that
    section, since one board only yields pieces of its own section).
    ``kerf`` is the saw blade width lost between two cuts. Raises
    ``CutListError`` when a piece is longer than the stock.
    """
    if stock_length <= 0:
        raise CutListError("stock_length must be positive")
    lengths: list[float] = []
    for p in pieces:
        if isinstance(p, CutListRow):
            if section is not None and (p.thickness, p.width) != tuple(
                round(float(s), _DECIMALS) for s in sorted(section)
            ):
                continue
            lengths.extend([p.length] * p.quantity)
        else:
            lengths.append(float(p))
    boards: list[list[float]] = []
    for length in sorted(lengths, reverse=True):
        if length > stock_length:
            raise CutListError(
                f"A {length:g} mm piece does not fit {stock_length:g} mm stock: "
                "buy longer boards or split the piece with a scarf joint"
            )
        for cuts in boards:
            used = sum(cuts) + kerf * len(cuts)
            if used + length <= stock_length + 1e-9:
                cuts.append(length)
                break
        else:
            boards.append([length])
    return [StockBoard(stock_length, tuple(c), kerf) for c in boards]
