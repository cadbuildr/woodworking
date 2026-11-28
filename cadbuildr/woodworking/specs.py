"""Joint specs: WHAT an interface cuts, separated from WHERE it lands.

Every dimension a woodworker would put on a joint drawing is a named field
with visible resolution rules — no arithmetic buried in function bodies.
``resolve(...)`` turns the user's partial spec plus the two sites into a
fully-dimensioned, validated record.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from .sites import EndSite, FaceSite


@dataclass(frozen=True)
class ResolvedTenon:
    """A fully-dimensioned tenon: what actually gets cut."""

    width: float  # across the tenon beam's local X
    thickness: float  # across the tenon beam's local Y
    length: float  # how deep the tenon enters the mortise beam
    fit: float
    through: bool


@dataclass(frozen=True)
class TenonSpec:
    """Mortise & tenon dimensions.

    Give either explicit ``width``/``thickness`` or a uniform ``shoulder``;
    unset values fall back to documented rules:

    - ``shoulder`` default: a quarter of the smaller tenon-beam cross dimension
    - ``length`` default: 60% of the mortise beam's thickness behind the face
      (the full thickness when ``through=True``)
    """

    width: Optional[float] = None
    thickness: Optional[float] = None
    length: Optional[float] = None
    shoulder: Optional[float] = None
    fit: float = 0.2
    through: bool = False

    def resolve(self, tenon: EndSite, mortise: FaceSite) -> ResolvedTenon:
        beam = tenon.beam
        wall = mortise.thickness

        shoulder = self.shoulder
        if shoulder is None:
            shoulder = min(beam.width, beam.height) / 4.0
        width = self.width if self.width is not None else beam.width - 2.0 * shoulder
        thickness = (
            self.thickness
            if self.thickness is not None
            else beam.height - 2.0 * shoulder
        )
        if width <= 0 or thickness <= 0:
            raise ValueError(
                f"TenonSpec on {tenon.label}: no tenon material left "
                f"(width={width:g}, thickness={thickness:g})"
            )
        if width > beam.width or thickness > beam.height:
            raise ValueError(
                f"TenonSpec on {tenon.label}: tenon {width:g}×{thickness:g} exceeds "
                f"the beam cross-section {beam.width:g}×{beam.height:g}"
            )

        length = self.length
        if length is None:
            length = wall if self.through else 0.6 * wall
        if self.through:
            if length > wall:
                raise ValueError(
                    f"Through tenon length {length:g} exceeds the mortise wall "
                    f"{wall:g} (the tenon would protrude)"
                )
        elif length >= wall:
            raise ValueError(
                f"Tenon length {length:g} would pierce the mortise beam "
                f"(wall {wall:g}); use through=True for an exposed tenon"
            )
        if length > beam.length:
            raise ValueError(
                f"Tenon length {length:g} exceeds the tenon beam length {beam.length:g}"
            )
        return ResolvedTenon(
            width=float(width),
            thickness=float(thickness),
            length=float(length),
            fit=float(self.fit),
            through=bool(self.through),
        )


@dataclass(frozen=True)
class FingerSpec:
    """Box (finger) corner dimensions.

    ``count`` is the total number of segments across the shared width; odd
    counts look traditional. The board named first in the interface keeps the
    outermost (even-indexed) fingers.
    """

    count: int = 5
    fit: float = 0.15

    def __post_init__(self) -> None:
        if self.count < 2:
            raise ValueError("FingerSpec.count must be at least 2")


@dataclass(frozen=True)
class MiterSpec:
    """Mitered corner parameters (45° across the beam thickness)."""

    fit: float = 0.0


@dataclass(frozen=True)
class ResolvedDado:
    """A fully-dimensioned dado: what actually gets cut."""

    width: float  # slot width along the wall (shelf thickness + fit)
    depth: float  # into the wall
    span: float  # across the wall face (through dado: the whole face)
    fit: float
    across: float = 0.0  # shelf shifted across the face (face-local +Y)


@dataclass(frozen=True)
class DadoSpec:
    """Dado (housing) dimensions: a slot across a wall's face that houses
    a shelf's whole end.

    - ``depth`` default: a third of the wall thickness (the classic rule —
      deep enough to carry the shelf, shallow enough to keep the side
      strong). Must stay below the wall thickness.
    - ``fit`` is added to the slot width (glue clearance).
    - ``across`` shifts the shelf across the face (face-local +Y) inside
      the through slot — a shortened bottom kept flush at the front.

    The shelf's thickness is its local Y (``Board.thickness``); the slot
    runs across the wall face, through both edges.
    """

    depth: Optional[float] = None
    fit: float = 0.2
    across: float = 0.0

    def resolve(self, shelf: EndSite, wall: FaceSite) -> ResolvedDado:
        wall_t = wall.thickness
        depth = self.depth if self.depth is not None else wall_t / 3.0
        if depth <= 0:
            raise ValueError(f"DadoSpec on {wall.label}: depth must be positive")
        if depth >= wall_t:
            raise ValueError(
                f"Dado depth {depth:g} would pierce the wall {wall.label} "
                f"(thickness {wall_t:g}); keep it under half the wall"
            )
        beam = wall.beam
        span = beam.height if wall.which in ("px", "nx") else beam.width
        if shelf.beam.width + 2.0 * abs(self.across) > span + 1e-6:
            raise ValueError(
                f"Dado: shelf {shelf.label} is {shelf.beam.width:g} wide but the "
                f"wall face {wall.label} is only {span:g} across — the shelf "
                "would overhang the side"
            )
        return ResolvedDado(
            width=float(shelf.beam.height + self.fit),
            depth=float(depth),
            span=float(span),
            fit=float(self.fit),
            across=float(self.across),
        )


@dataclass(frozen=True)
class DovetailSpec:
    """Through-dovetail corner dimensions.

    - ``count``: number of tails across the shared width (half pins at both
      edges, so ``count`` tails and ``count + 1`` pins).
    - ``slope``: flank slope as run per rise — ``1/8`` (≈7.1°) is the
      classic hardwood ratio, ``1/6`` (≈9.5°) softwood. Woodworking
      practice, e.g. R. Hoadley / Fine Woodworking dovetail guides.
    - ``pin_ratio``: narrowest pin width (at the tail board's inside face)
      as a fraction of the tail pitch; the tails take the rest.
    - ``tails``: which site of the interface carries the tails (``"a"`` or
      ``"b"``); drawer boxes put tails on the sides.
    - ``fit``: clearance added to every socket flank (mm).
    """

    count: int = 3
    slope: float = 1.0 / 8.0
    pin_ratio: float = 0.3
    tails: str = "a"
    fit: float = 0.1

    def __post_init__(self) -> None:
        if self.count < 1:
            raise ValueError("DovetailSpec.count must be at least 1")
        if not 1.0 / 12.0 <= self.slope <= 1.0 / 4.0:
            raise ValueError(
                f"DovetailSpec.slope {self.slope:g} is outside 1:12 … 1:4 "
                "(1:8 hardwood, 1:6 softwood)"
            )
        if not 0.1 <= self.pin_ratio <= 0.6:
            raise ValueError("DovetailSpec.pin_ratio must be between 0.1 and 0.6")
        if self.tails not in ("a", "b"):
            raise ValueError("DovetailSpec.tails must be 'a' or 'b'")


@dataclass(frozen=True)
class ButtSpec:
    """A butt joint (end against a face) and the knock-down fastener that
    holds it — the 32 mm-system carcass joint.

    - ``cross``: ``True`` lays the end board's width ACROSS the face (a
      shelf or bottom between two sides); ``False`` runs it ALONG the face
      (a rail between two stiles, a toe kick).
    - ``across``: shifts the end board across the face from the face
      centre (mm, face-local +Y); used to keep a shortened bottom flush
      with the front edge.
    - ``fastener``: ``"none"``, ``"confirmat"`` (7×50 one-piece connector),
      ``"minifix"`` (15 mm cam + bolt) or ``"pocket"`` (pocket screws).
    - ``count``: fasteners across the end board (default: one per started
      ``max_spacing``, at least two).
    - ``edge_distance``: first/last fastener from the end board's edges.
    """

    cross: bool = True
    across: float = 0.0
    fastener: str = "none"
    count: Optional[int] = None
    edge_distance: float = 50.0
    max_spacing: float = 250.0
    pocket_face: str = "ny"

    def __post_init__(self) -> None:
        if self.fastener not in ("none", "confirmat", "minifix", "pocket"):
            raise ValueError(
                f"ButtSpec.fastener {self.fastener!r}: choose none / confirmat / "
                "minifix / pocket"
            )
        if self.count is not None and self.count < 1:
            raise ValueError("ButtSpec.count must be at least 1")
        if self.pocket_face not in ("py", "ny"):
            raise ValueError("ButtSpec.pocket_face must be 'py' or 'ny'")
