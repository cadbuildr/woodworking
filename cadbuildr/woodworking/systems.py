"""Hardware systems: the hinge and runner data a carcass is drilled from.

A carcass does not hard-code one hinge or one drawer runner. It asks a
**hardware system** for the numbers that decide the machining: the cup
bore and its drilling-distance range, the overlay constant per arm crank,
how many hinges a door of a given height needs, where the mounting-plate
holes go on the side panel, the runner lengths, the drawer-width deduction
and the runner's fixing holes on the 32 mm line.

The generic systems below are built from :mod:`.standards` and keep the
library's historic behaviour (``hinge_system="generic"``). Vendor catalog
packages (``cadbuildr-vendor-blum``...) register their own systems with
:func:`register_hinge_system` / :func:`register_runner_system`, built from
their published SKU data; each system also returns the vendor's BOM line
(:func:`cadbuildr.stdlib.catalogs.bom_for` shape) for the exact SKU it
chose, so the BOM names the part the panel was drilled for.

The geometry of the hinge, plate and runner *parts* stays the 35 mm cup /
32 mm system parts of :mod:`.hardware`: a system that is not a 35 mm cup
on the 45/9.5 pattern is rejected (it needs its own part classes first).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Dict, Mapping, Optional, Sequence, Tuple

from .standards import (
    BALL_SLIDE_LENGTHS,
    BALL_SLIDE_SETBACK,
    BALL_SLIDE_SIDE_SPACE,
    HINGE_CUP_BORE_DEPTH,
    HINGE_CUP_DIAMETER,
    HINGE_DRILLING_DISTANCE,
    HINGE_OVERLAY_CONSTANT,
    HINGE_PLATE_HEIGHTS,
    HINGE_PLATE_SETBACK,
    HINGE_SCREW_OFFSET,
    HINGE_SCREW_SPACING,
    SYSTEM32_PITCH,
    UNDERMOUNT_BOTTOM_RECESS,
    UNDERMOUNT_LENGTHS,
    UNDERMOUNT_MAX_SIDE,
    UNDERMOUNT_TOP_CLEARANCE,
    UNDERMOUNT_WIDTH_DEDUCTION,
)

BomLine = Mapping[str, Any]


class HardwareSystemError(ValueError):
    """A hardware system is unknown, or cannot do what was asked of it."""


#: Hinges per door by door height (mm), for 18–19 mm doors of normal
#: weight (Estimated: the usual hinge-maker guideline; vendor systems
#: replace it with their published chart).
GENERIC_HINGE_COUNT: Tuple[Tuple[float, int], ...] = (
    (900.0, 2),
    (1600.0, 3),
    (2000.0, 4),
    (2400.0, 5),
)


@dataclass(frozen=True)
class HingeSystem:
    """A concealed cup-hinge system: what the door and the side panel are
    drilled for, and the SKU behind each choice.

    Attributes:
        id: registry key (``"generic"``, ``"blum-clip-top-blumotion-110"``).
        name: human name for reports.
        vendor: vendor id (``""`` for the generic system).
        opening_deg: opening angle.
        cup_diameter / cup_depth: cup bore Ø and drilling depth (mm).
        screw_spacing / screw_offset: the boring pattern (45/9.5).
        drilling_distance: allowed C range (cup edge to door edge), mm.
        overlay_constant: ``FA = C + k - P`` constant per arm crank.
        plate_heights: mounting-plate heights (distance P) on offer, mm.
        plate_setback: plate screw line from the carcass front edge, mm.
        plate_holes: plate fixing holes on the side panel, as offsets
            (mm) along the side's height from the hinge axis height;
            ``()`` = plate screwed without pre-drilling.
        plate_hole_diameter / plate_hole_depth: those holes (mm).
        hinge_count: ``((max door height, hinges), ...)``, ascending.
        hinges: overlay -> BOM line of the hinge SKU.
        plates: plate height -> BOM line of the plate SKU.
        min_gap: ``(front thickness, drilling distance C) -> smallest gap``
            (mm) between two fronts, from the vendor's gap table; None
            when the table has no value (the kitchen checks then use
            :data:`.kitchen.standards.MIN_FRONT_GAP`).
        sources: where the numbers come from.
    """

    id: str
    name: str
    vendor: str = ""
    opening_deg: float = 110.0
    cup_diameter: float = HINGE_CUP_DIAMETER
    cup_depth: float = HINGE_CUP_BORE_DEPTH
    screw_spacing: float = HINGE_SCREW_SPACING
    screw_offset: float = HINGE_SCREW_OFFSET
    drilling_distance: Tuple[float, float] = HINGE_DRILLING_DISTANCE
    overlay_constant: Mapping[str, float] = field(
        default_factory=lambda: dict(HINGE_OVERLAY_CONSTANT)
    )
    plate_heights: Tuple[float, ...] = HINGE_PLATE_HEIGHTS
    plate_setback: float = HINGE_PLATE_SETBACK
    plate_holes: Tuple[float, ...] = ()
    plate_hole_diameter: float = 5.0
    plate_hole_depth: float = 12.0
    hinge_count: Tuple[Tuple[float, int], ...] = GENERIC_HINGE_COUNT
    hinges: Mapping[str, BomLine] = field(default_factory=dict)
    plates: Mapping[float, BomLine] = field(default_factory=dict)
    min_gap: Optional[Callable[[float, float], Optional[float]]] = None
    sources: Tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if (
            abs(self.cup_diameter - HINGE_CUP_DIAMETER) > 1e-6
            or abs(self.screw_spacing - HINGE_SCREW_SPACING) > 1e-6
            or abs(self.screw_offset - HINGE_SCREW_OFFSET) > 1e-6
        ):
            raise HardwareSystemError(
                f"{self.id}: only 35 mm cups on the 45/9.5 pattern are modelled "
                f"(got Ø{self.cup_diameter:g}, {self.screw_spacing:g}/"
                f"{self.screw_offset:g})"
            )
        for overlay in self.hinges:
            if overlay not in self.overlay_constant:
                raise HardwareSystemError(
                    f"{self.id}: hinge SKU for overlay {overlay!r} but no overlay constant"
                )

    # ------------------------------------------------------------ choices
    def count(self, door_height: float) -> int:
        """Hinges for a door ``door_height`` mm tall."""
        for limit, n in self.hinge_count:
            if door_height <= limit:
                return n
        raise HardwareSystemError(
            f"{self.id}: no hinge count published for a {door_height:g} mm door "
            f"(chart ends at {self.hinge_count[-1][0]:g} mm)"
        )

    def overlay(self, kind: str, drilling_distance: float, plate: float = 0.0) -> float:
        """Front overlay FA (mm) for an arm ``kind`` (full / half / inset)."""
        if kind not in self.overlay_constant:
            raise HardwareSystemError(
                f"{self.id}: no {kind!r} arm; offers {sorted(self.overlay_constant)}"
            )
        lo, hi = self.drilling_distance
        if not lo <= drilling_distance <= hi:
            raise HardwareSystemError(
                f"{self.id}: drilling distance C={drilling_distance:g} outside "
                f"{lo:g}…{hi:g} mm"
            )
        if plate not in self.plate_heights:
            raise HardwareSystemError(
                f"{self.id}: no {plate:g} mm plate; offers {self.plate_heights}"
            )
        return drilling_distance + self.overlay_constant[kind] - plate

    def hinge_bom(self, kind: str) -> Optional[BomLine]:
        """BOM line of the hinge SKU for an arm ``kind`` (None: generic)."""
        if self.hinges and kind not in self.hinges:
            raise HardwareSystemError(
                f"{self.id}: no hinge SKU for {kind!r}; offers {sorted(self.hinges)}"
            )
        return self.hinges.get(kind)

    def plate_bom(self, height: float) -> Optional[BomLine]:
        """BOM line of the mounting plate SKU of ``height`` mm."""
        if self.plates and height not in self.plates:
            raise HardwareSystemError(
                f"{self.id}: no plate SKU of {height:g} mm; offers {sorted(self.plates)}"
            )
        return self.plates.get(height)


@dataclass(frozen=True)
class RunnerSystem:
    """A drawer-runner system: lengths, the box-width rule, clearances and
    the cabinet-member fixing holes, with the SKU per length.

    Attributes:
        id / name / vendor: as :class:`HingeSystem`.
        kind: ``undermount`` or ``ball-bearing`` (selects the runner part).
        lengths: nominal runner lengths (mm, = drawer box length).
        width_deduction: undermount: inside drawer width = opening − this;
            ball-bearing: side space per side.
        max_side: thickest drawer side the runner takes (mm).
        bottom_recess: drawer bottom recess above the side's lower edge.
        top_clearance: minimum space above the drawer side.
        min_depth_extra: cabinet inside depth needed beyond the length.
        load_kg: dynamic load rating.
        holes: cabinet-member fixing holes as (distance from the carcass
            front edge, height above the runner's bottom edge) in mm, per
            length: ``length -> ((x, z), ...)``; a missing length uses the
            rule in ``hole_rule``.
        hole_rule: fallback ``length -> holes`` (generic: 32 mm system).
        hole_diameter / hole_depth: the side-panel holes.
        runners: length -> BOM line (one pair).
        sources: where the numbers come from.
    """

    id: str
    name: str
    kind: str
    lengths: Tuple[float, ...]
    vendor: str = ""
    width_deduction: float = UNDERMOUNT_WIDTH_DEDUCTION
    max_side: float = UNDERMOUNT_MAX_SIDE
    bottom_recess: float = UNDERMOUNT_BOTTOM_RECESS
    top_clearance: float = UNDERMOUNT_TOP_CLEARANCE
    min_depth_extra: float = 10.0
    load_kg: Optional[float] = None
    holes: Mapping[float, Tuple[Tuple[float, float], ...]] = field(default_factory=dict)
    hole_rule: Optional[Callable[[float], Sequence[Tuple[float, float]]]] = None
    hole_diameter: float = 5.0
    hole_depth: float = 12.0
    runners: Mapping[float, BomLine] = field(default_factory=dict)
    sources: Tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if self.kind not in ("undermount", "ball-bearing"):
            raise HardwareSystemError(
                f"{self.id}: runner kind {self.kind!r}: undermount / ball-bearing"
            )
        if not self.lengths:
            raise HardwareSystemError(f"{self.id}: no runner lengths")

    def length_for(self, inside_depth: float) -> float:
        """Longest runner that fits ``inside_depth`` mm (front to back)."""
        fitting = [
            length
            for length in self.lengths
            if length + self.min_depth_extra <= inside_depth
        ]
        if not fitting:
            raise HardwareSystemError(
                f"{self.id}: no runner fits {inside_depth:g} mm inside depth "
                f"(shortest {min(self.lengths):g} + {self.min_depth_extra:g})"
            )
        return max(fitting)

    def box_width(self, opening: float, side_thickness: float) -> float:
        """Outside drawer-box width for a cabinet ``opening`` (mm)."""
        if self.kind == "ball-bearing":
            return opening - 2.0 * self.width_deduction
        if side_thickness > self.max_side:
            raise HardwareSystemError(
                f"{self.id}: drawer sides up to {self.max_side:g} mm "
                f"(got {side_thickness:g})"
            )
        return opening - self.width_deduction + 2.0 * side_thickness

    def fixing_holes(self, length: float) -> Tuple[Tuple[float, float], ...]:
        """Side-panel holes for one runner of ``length`` mm."""
        if length in self.holes:
            return tuple(self.holes[length])
        if self.hole_rule is not None:
            return tuple(self.hole_rule(length))
        return ()

    def runner_bom(self, length: float) -> Optional[BomLine]:
        if self.runners and length not in self.runners:
            raise HardwareSystemError(
                f"{self.id}: no runner SKU of {length:g} mm; offers {sorted(self.runners)}"
            )
        return self.runners.get(length)


def system32_holes(
    first: float = BALL_SLIDE_SETBACK, z: float = 0.0, spacing: int = 4
) -> Callable[[float], Sequence[Tuple[float, float]]]:
    """Hole rule on the 32 mm line: the first hole ``first`` mm from the
    front, then every ``spacing`` × 32 mm while 20 mm short of the end."""

    def rule(length: float) -> Sequence[Tuple[float, float]]:
        out, x = [], first
        while x <= length - 20.0:
            out.append((x, z))
            x += SYSTEM32_PITCH * spacing
        return out

    return rule


# --------------------------------------------------------------------------- #
# Registry
# --------------------------------------------------------------------------- #

_HINGES: Dict[str, HingeSystem] = {}
_RUNNERS: Dict[str, RunnerSystem] = {}


def register_hinge_system(system: HingeSystem) -> HingeSystem:
    _HINGES[system.id] = system
    return system


def register_runner_system(system: RunnerSystem) -> RunnerSystem:
    _RUNNERS[system.id] = system
    return system


def _load_vendors() -> None:
    """Vendor packages register their systems on import; catalogs found
    through the stdlib catalog entry points are imported lazily here."""
    try:
        from cadbuildr.stdlib.catalogs.core import load_vendor_packages
    except ImportError:  # stdlib is optional
        return
    load_vendor_packages()


def hinge_system(system_id: str = "generic") -> HingeSystem:
    """The registered hinge system ``system_id``."""
    if system_id not in _HINGES:
        _load_vendors()
    try:
        return _HINGES[system_id]
    except KeyError:
        raise HardwareSystemError(
            f"Unknown hinge system {system_id!r}; registered: {sorted(_HINGES)} "
            "(install the vendor package, e.g. cadbuildr-vendor-blum)"
        ) from None


def runner_system(system_id: str = "generic-undermount") -> RunnerSystem:
    """The registered runner system ``system_id``."""
    if system_id not in _RUNNERS:
        _load_vendors()
    try:
        return _RUNNERS[system_id]
    except KeyError:
        raise HardwareSystemError(
            f"Unknown runner system {system_id!r}; registered: {sorted(_RUNNERS)} "
            "(install the vendor package, e.g. cadbuildr-vendor-blum)"
        ) from None


def hinge_systems() -> Dict[str, HingeSystem]:
    _load_vendors()
    return dict(_HINGES)


def runner_systems() -> Dict[str, RunnerSystem]:
    _load_vendors()
    return dict(_RUNNERS)


GENERIC_HINGES = register_hinge_system(
    HingeSystem(
        id="generic",
        name="35 mm cup hinge, 110° (Blum CLIP top compatible)",
        sources=("standards [BLUM-CT]",),
    )
)
GENERIC_UNDERMOUNT = register_runner_system(
    RunnerSystem(
        id="generic-undermount",
        name="Undermount runner (Blum TANDEM 563H compatible)",
        kind="undermount",
        lengths=UNDERMOUNT_LENGTHS,
        sources=("standards [BLUM-TAN]",),
    )
)
GENERIC_BALL_BEARING = register_runner_system(
    RunnerSystem(
        id="generic-ball-bearing",
        name="Side-mount ball-bearing slide (Accuride 3832E compatible)",
        kind="ball-bearing",
        lengths=BALL_SLIDE_LENGTHS,
        width_deduction=BALL_SLIDE_SIDE_SPACE,
        max_side=40.0,
        bottom_recess=0.0,
        top_clearance=0.0,
        hole_rule=system32_holes(),
        sources=("standards [ACC-3832]",),
    )
)

__all__ = [
    "BomLine",
    "GENERIC_BALL_BEARING",
    "GENERIC_HINGES",
    "GENERIC_HINGE_COUNT",
    "GENERIC_UNDERMOUNT",
    "HardwareSystemError",
    "HingeSystem",
    "RunnerSystem",
    "hinge_system",
    "hinge_systems",
    "register_hinge_system",
    "register_runner_system",
    "runner_system",
    "runner_systems",
    "system32_holes",
]
