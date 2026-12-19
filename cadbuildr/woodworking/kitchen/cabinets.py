"""Cabinet systems: the carcass size grid a kitchen is planned on.

A :class:`CabinetSystem` says which carcass sizes exist (widths, base /
wall / tall heights and depths), what they are made of, what they stand on
(legs + plinth), how big the fronts are, and, for a vendor system, which
article each carcass, front and leg is. ``procurement="make"`` systems are
cut in the shop (their panels go to the cut list); ``"buy"`` systems are
bought assembled or flat-packed (their articles go to the BOM; only
site-made parts are cut).

The generic system is the EN 1116 / ISO 3055 European frameless grid
(:mod:`.standards`). Vendor packages (``cadbuildr-vendor-ikea``...) register
theirs with :func:`register_cabinet_system`.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Any, Callable, Dict, Mapping, Optional, Tuple

from . import standards as S

BomLine = Mapping[str, Any]

#: The carcass article kinds a frame BOM line is asked for (the
#: ``cabinet_kind`` spec of :mod:`cadbuildr.stdlib.catalogs`).
ARTICLE_KINDS = ("base", "sink-base", "corner-base", "wall", "high", "appliance-high")


class CabinetSystemError(ValueError):
    """Unknown cabinet system, or a size the system does not make."""


@dataclass(frozen=True)
class CabinetSystem:
    """A carcass size grid plus what each size is (made or bought).

    Attributes:
        id / name / vendor: registry key, human name, vendor id.
        procurement: ``make`` (cut list) or ``buy`` (BOM articles).
        material / back_material: :data:`..standards.CARCASS_MATERIALS` /
            :data:`..standards.BACK_MATERIALS` keys for the modelled panels.
        widths: carcass widths on offer (mm).
        corner_widths: blind-corner carcass widths, when the system makes
            them in other widths than ``widths`` (IKEA 875 / 1275).
        base_height / base_depth: base carcass body (no plinth).
        wall_heights / wall_depth: wall carcasses.
        tall_heights / tall_depth: tall carcasses.
        plinth_height: legs + plinth under base and tall carcasses.
        plinth_range: ``(min, max)`` the legs adjust to (None: fixed).
        plinth_setback: plinth board face behind the carcass front.
        front_gap: gap between neighbouring fronts (mm).
        front_thickness: door / drawer-front thickness.
        frame: ``(kind, width, height, depth) -> BomLine`` for a bought
            carcass (None for ``make``); ``kind`` is an
            :data:`ARTICLE_KINDS` value.
        front: ``(kind, width, height) -> BomLine`` for a bought front.
        leg: BOM line of one leg; ``legs_per_carcass``.
        plinth: BOM line of a bought plinth piece (None: cut from board);
            ``plinth_length`` its length (mm).
        sources: where the grid comes from.
    """

    id: str
    name: str
    vendor: str = ""
    procurement: str = "make"
    material: str = "18 mm melamine"
    back_material: str = "8 mm melamine"
    widths: Tuple[float, ...] = S.EU_WIDTHS
    corner_widths: Tuple[float, ...] = ()
    base_height: float = S.EU_BASE_BODY_HEIGHT
    base_depth: float = S.EU_BASE_DEPTH
    wall_heights: Tuple[float, ...] = S.EU_WALL_HEIGHTS
    wall_depth: float = S.EU_WALL_DEPTH
    tall_heights: Tuple[float, ...] = S.EU_TALL_HEIGHTS
    tall_depth: float = S.EU_BASE_DEPTH
    plinth_height: float = S.EU_PLINTH_HEIGHT
    plinth_range: Optional[Tuple[float, float]] = None
    plinth_setback: float = S.EU_PLINTH_SETBACK
    front_gap: float = S.FRONT_GAP
    front_thickness: float = 18.0
    frame: Optional[Callable[[str, float, float, float], Optional[BomLine]]] = None
    front: Optional[Callable[[str, float, float], Optional[BomLine]]] = None
    leg: Optional[BomLine] = None
    legs_per_carcass: int = 4
    plinth: Optional[BomLine] = None
    plinth_length: float = 0.0
    sources: Tuple[str, ...] = ()
    notes: Mapping[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.procurement not in ("make", "buy"):
            raise CabinetSystemError(
                f"{self.id}: procurement {self.procurement!r}: make / buy"
            )

    # ------------------------------------------------------------ sizes
    def with_plinth(self, height: Optional[float]) -> "CabinetSystem":
        """This system on legs set to ``height`` mm (within ``plinth_range``)."""
        if height is None or float(height) == self.plinth_height:
            return self
        lo, hi = self.plinth_range or (self.plinth_height, self.plinth_height)
        if not lo <= float(height) <= hi:
            raise CabinetSystemError(
                f"{self.name}: plinth {height:g} mm outside the legs' {lo:g}…{hi:g} mm"
            )
        return replace(self, plinth_height=float(height))

    def check_width(self, width: float, kind: str = "base") -> float:
        """``width`` if the system makes a ``kind`` carcass that wide."""
        width = float(width)
        options = (
            self.corner_widths
            if kind == "corner-base" and self.corner_widths
            else self.widths
        )
        if width not in options:
            raise CabinetSystemError(
                f"{self.name}: no {width:g} mm wide {kind} carcass; widths {list(options)}"
            )
        return width

    def height(self, kind: str, height: Optional[float] = None) -> float:
        """Body height of a ``base`` / ``wall`` / ``tall`` carcass."""
        if kind == "base":
            if height not in (None, self.base_height):
                raise CabinetSystemError(
                    f"{self.name}: base carcasses are {self.base_height:g} mm high"
                )
            return self.base_height
        options = self.wall_heights if kind == "wall" else self.tall_heights
        if kind not in ("wall", "tall"):
            raise CabinetSystemError(f"Unknown carcass kind {kind!r}")
        if height is None:
            return max(options)
        if float(height) not in options:
            raise CabinetSystemError(
                f"{self.name}: no {height:g} mm {kind} carcass; heights {list(options)}"
            )
        return float(height)

    def depth(self, kind: str) -> float:
        if kind in ("wall", "corner-wall", "hood-wall"):
            return self.wall_depth
        if kind in ("tall", "high", "appliance-high"):
            return self.tall_depth
        return self.base_depth

    @property
    def worktop_underside(self) -> float:
        """Height of the base carcass tops above the floor."""
        return self.plinth_height + self.base_height

    def frame_bom(self, kind: str, width: float, height: float) -> Optional[BomLine]:
        if self.frame is None:
            return None
        return self.frame(kind, width, height, self.depth(kind))

    def front_bom(self, kind: str, width: float, height: float) -> Optional[BomLine]:
        if self.front is None:
            return None
        return self.front(kind, width, height)


_SYSTEMS: Dict[str, CabinetSystem] = {}


def register_cabinet_system(system: CabinetSystem) -> CabinetSystem:
    _SYSTEMS[system.id] = system
    return system


def cabinet_system(system_id: str = "eu-frameless") -> CabinetSystem:
    """The registered cabinet system ``system_id``."""
    if system_id not in _SYSTEMS:
        try:
            from cadbuildr.stdlib.catalogs.core import load_vendor_packages

            load_vendor_packages()
        except ImportError:
            pass
    try:
        return _SYSTEMS[system_id]
    except KeyError:
        raise CabinetSystemError(
            f"Unknown cabinet system {system_id!r}; registered: {sorted(_SYSTEMS)} "
            "(install the vendor package, e.g. cadbuildr-vendor-ikea)"
        ) from None


def cabinet_systems() -> Dict[str, CabinetSystem]:
    return dict(_SYSTEMS)


EU_FRAMELESS = register_cabinet_system(
    CabinetSystem(
        id="eu-frameless",
        name="European frameless kitchen (EN 1116 grid, shop-made)",
        sources=("EN 1116 / ISO 3055 coordinating sizes, see kitchen.standards",),
    )
)

__all__ = [
    "ARTICLE_KINDS",
    "BomLine",
    "CabinetSystem",
    "CabinetSystemError",
    "EU_FRAMELESS",
    "cabinet_system",
    "cabinet_systems",
    "register_cabinet_system",
]
