"""Cut lists and stock optimisation for wood projects.

``cut_list(assembly)`` walks an assembly (nested groups included) and
groups every piece of stock — ``Beam``, ``Board``, ``Lumber``, ``Panel`` —
into identical rows (same section, length and material). Dimensions are the
rough stock before joinery (tenons and fingers are cut from that length).

``optimize_lengths(rows, stock_length=...)`` packs linear pieces onto stock
boards (first-fit decreasing with a saw kerf), the classic "how many 2.4 m
boards do I buy" question; ``format_cut_list`` renders the table as text.
``nest_sheets(rows, sheet=(2440, 1220))`` nests the sheet-goods rows onto
full boards (guillotine strips, grain kept along the sheet length unless
the material has none), and ``edge_banding_bom(rows)`` totals the banding
tape per material and width.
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
    edges: int = 0  # banded edges per piece
    grain: bool = True  # the length must run along the sheet's grain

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
            len(getattr(piece, "banded_edges", ()) or ()),
            bool(getattr(piece, "grain", True)),
        )
        groups.setdefault(key, []).append(piece)
    ordered = sorted(
        groups.items(), key=lambda kv: (-kv[0][4], kv[0][0], kv[0][1], kv[0][3])
    )
    rows = []
    for i, (key, pieces) in enumerate(ordered):
        kind, material, thickness, width, length, banding, edges, grain = key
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
                edges=edges,
                grain=grain,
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


# --------------------------------------------------------------------------- #
# Sheet nesting
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class Placement:
    """One piece on a sheet: lower-left corner ``(x, y)`` (x along the
    sheet length / grain), size ``length`` × ``width`` as placed, and
    whether it was turned 90° (grain across)."""

    name: str
    x: float
    y: float
    length: float
    width: float
    rotated: bool = False


@dataclass(frozen=True)
class SheetLayout:
    """One full sheet and the pieces nested on it."""

    index: int
    material: str
    sheet: tuple[float, float]  # (length, width), grain along the length
    placements: tuple[Placement, ...]
    kerf: float

    @property
    def used_area(self) -> float:
        return sum(p.length * p.width for p in self.placements)

    @property
    def utilisation(self) -> float:
        return self.used_area / (self.sheet[0] * self.sheet[1])


def nest_sheets(
    rows: Sequence[CutListRow],
    sheet: tuple[float, float] = (2440.0, 1220.0),
    kerf: float = 4.0,
    trim: float = 10.0,
) -> list[SheetLayout]:
    """Nest the ``Panel`` rows of a cut list onto full sheets.

    Guillotine strip packing, the way a panel saw works: rip the sheet
    into strips across its width, cross-cut each strip into pieces. A
    piece's length (its grain direction, +Z of a ``Panel``) runs along
    the sheet length (2440 mm, the face-veneer grain); pieces of
    grain-less materials (MDF, particleboard, plain melamine) may turn
    90° when that fits better. ``kerf`` is the saw blade, ``trim`` the
    factory edge cut off each side.

    One list per material and thickness (rows group by both). Raises
    :class:`CutListError` for a piece larger than the trimmed sheet.
    """
    L, W = float(max(sheet)), float(min(sheet))
    uL, uW = L - 2 * trim, W - 2 * trim
    if uL <= 0 or uW <= 0:
        raise CutListError("sheet too small after trimming")
    by_material: dict[str, list[tuple[str, float, float, bool]]] = {}
    for r in rows:
        if r.kind not in ("Panel", "SlabDoor", "DrawerFront"):
            continue
        key = r.material or f"{r.kind} {r.thickness:g} mm"
        for i in range(r.quantity):
            name = r.names[i] if i < len(r.names) else f"item{r.item}"
            by_material.setdefault(key, []).append((name, r.length, r.width, r.grain))
    layouts: list[SheetLayout] = []
    for material, pieces in by_material.items():
        # Orient every piece: grain pieces keep length along the sheet.
        oriented = []
        for name, length, width, grain in pieces:
            fits = length <= uL + 1e-9 and width <= uW + 1e-9
            turned = width <= uL + 1e-9 and length <= uW + 1e-9
            if fits:
                oriented.append((name, length, width, False))
            elif turned and not grain:
                oriented.append((name, width, length, True))
            else:
                raise CutListError(
                    f"{name} ({length:g} x {width:g}) does not fit a {L:g} x {W:g} "
                    f"sheet{' with the grain along it' if grain and turned else ''}"
                )
        # Strips by piece width, widest first (first-fit decreasing).
        oriented.sort(key=lambda p: (-p[2], -p[1]))
        sheets: list[list[dict]] = []  # each strip: {y, width, used, items}
        for name, length, width, turned in oriented:
            placed = False
            for strips in sheets:
                for s in strips:
                    if width <= s["width"] + 1e-9 and s["used"] + length <= uL + 1e-9:
                        s["items"].append(
                            Placement(
                                name, trim + s["used"], s["y"], length, width, turned
                            )
                        )
                        s["used"] += length + kerf
                        placed = True
                        break
                if placed:
                    break
                y_next = trim + sum(s["width"] + kerf for s in strips)
                if y_next + width <= W - trim + 1e-9:
                    strips.append(
                        {
                            "y": y_next,
                            "width": width,
                            "used": length + kerf,
                            "items": [
                                Placement(name, trim, y_next, length, width, turned)
                            ],
                        }
                    )
                    placed = True
                    break
            if not placed:
                sheets.append(
                    [
                        {
                            "y": trim,
                            "width": width,
                            "used": length + kerf,
                            "items": [
                                Placement(name, trim, trim, length, width, turned)
                            ],
                        }
                    ]
                )
        for strips in sheets:
            layouts.append(
                SheetLayout(
                    index=len(layouts) + 1,
                    material=material,
                    sheet=(L, W),
                    placements=tuple(p for s in strips for p in s["items"]),
                    kerf=kerf,
                )
            )
    return layouts


def format_sheets(layouts: Sequence[SheetLayout]) -> str:
    """A text summary: one line per sheet, then its pieces."""
    lines = []
    for s in layouts:
        lines.append(
            f"Sheet {s.index}: {s.material}, {s.sheet[0]:g} x {s.sheet[1]:g}, {100 * s.utilisation:.0f}% used"
        )
        for p in s.placements:
            turn = " (turned)" if p.rotated else ""
            lines.append(
                f"  {p.name}: {p.length:g} x {p.width:g} at ({p.x:g}, {p.y:g}){turn}"
            )
    return "\n".join(lines)


# --------------------------------------------------------------------------- #
# Edge banding
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class BandingLine:
    """Banding tape to buy: ``material`` tape ``width`` mm wide (board
    thickness + oversize), ``length`` mm in total over ``edges`` edges,
    trim allowance included."""

    material: str
    width: float
    length: float
    edges: int

    @property
    def metres(self) -> float:
        return self.length / 1000.0


def edge_banding_bom(
    rows: Sequence[CutListRow], roll: Optional[float] = None
) -> list[BandingLine]:
    """Edge-banding tape per material and tape width.

    Each banded edge gets its length plus ``EDGE_BAND_TRIM`` (25 mm,
    trimmed flush after pressing); tape is ``EDGE_BAND_OVERSIZE`` (4 mm)
    wider than the board (22 mm tape on 18 mm board) — see
    :mod:`.standards` (Estimated). ``roll`` rounds each line up to whole
    rolls of that length (mm)."""
    from .standards import EDGE_BAND_OVERSIZE, EDGE_BAND_TRIM

    totals: dict[tuple[str, float], list[float]] = {}
    for r in rows:
        if not r.edge_banding:
            continue
        key = (r.material or r.kind, r.thickness + EDGE_BAND_OVERSIZE)
        acc = totals.setdefault(key, [0.0, 0])
        acc[0] += (r.edge_banding + EDGE_BAND_TRIM * r.edges) * r.quantity
        acc[1] += r.edges * r.quantity
    out = []
    for (material, width), (length, edges) in sorted(totals.items()):
        if roll:
            import math

            length = math.ceil(length / roll) * roll
        out.append(BandingLine(material, width, length, int(edges)))
    return out


def hardware_bom(assembly_or_parts: Any) -> dict[str, int]:
    """Count the hardware parts of an assembly by part class (hinges,
    plates, slides, shelf pins, confirmats, Minifix cams and bolts); parts
    placed for a vendor SKU (``catalog_bom``) count under that SKU."""
    from .hardware import (
        BallBearingSlide,
        ConfirmatScrew,
        CupHinge,
        HingePlate,
        MinifixBolt,
        MinifixHousing,
        ShelfPin,
        UndermountSlide,
    )

    kinds = (
        BallBearingSlide,
        ConfirmatScrew,
        CupHinge,
        HingePlate,
        MinifixBolt,
        MinifixHousing,
        ShelfPin,
        UndermountSlide,
    )
    counts: dict[str, int] = {}
    seen: set[int] = set()

    def walk(c: Any) -> None:
        obj = _source(c)
        if id(obj) in seen:
            return
        seen.add(id(obj))
        if isinstance(obj, kinds):
            if getattr(obj, "billed_with_pair", False):
                return  # sold with its pair, counted once on the other part
            name = type(obj).__name__
            if isinstance(obj, (CupHinge,)):
                name = f"CupHinge ({obj.overlay} overlay)"
            cat = getattr(obj, "catalog_bom", None)
            if cat:  # a vendor SKU: count it under its part number
                name = f"{cat.get('part_number')} {cat.get('designation', '')}".strip()
            counts[name] = counts.get(name, 0) + 1
            return
        for child in getattr(obj, "components", None) or []:
            walk(child)

    roots = (
        list(assembly_or_parts)
        if isinstance(assembly_or_parts, (list, tuple))
        else [assembly_or_parts]
    )
    for root in roots:
        walk(root)
    return dict(sorted(counts.items()))
