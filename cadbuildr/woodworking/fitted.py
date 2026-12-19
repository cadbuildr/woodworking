"""Fitted furniture runs: a straight row of carcasses against one wall,
with a continuous top over the low units and knee spaces, plinths, wall
cabinets or open shelves above. A desk-and-storage wall, a media wall, a
utility run or a wardrobe wall is one :class:`FittedRun`.

Every carcass is a :class:`~.carcass.Carcass` drilled for the run's
**hardware systems** (:mod:`.systems`): ``hinges`` and ``runners`` are
system ids, so a vendor catalog (``cadbuildr-vendor-blum``,
``-hettich``, ``-hafele``, ``-accuride``) decides the boring and the SKUs
on the BOM, and swapping the vendor changes only those two ids.

Frame (the same as a kitchen's run A): the run starts at x = 0 and runs
along +X, its wall is the plane y = 0 with the room at +Y, z = 0 is the
finished floor. Place a run in a room with ``Assembly.ground(run, at=...,
rot_deg=...)``; :meth:`FittedRun.place_on` returns those arguments for a
wall given by its start point and direction.

Unit kinds:

- ``tall``: full-height storage, doors (1 or 2) and adjustable shelves;
- ``open``: full-height open shelving (no fronts);
- ``base``: a low cupboard under the top (doors, one shelf);
- ``drawers``: a low drawer pedestal under the top;
- ``knee``: an open knee space under the top (no carcass).

The top runs over every stretch of consecutive low units (``base``,
``drawers``, ``knee``); a ``tall`` or ``open`` unit ends it.

``fit_checks()`` (rules ``fitted.*``), ``cut_list()`` and ``bom()`` work as
on a :class:`~.kitchen.Kitchen`.

Desk sizes: :data:`DESK_TOP_HEIGHT` and :data:`KNEE_WIDTH_MIN` follow
EN 527-1:2011 (office work desks); :data:`ESTIMATED` lists the values that
are common practice rather than a published figure.
"""

from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence, Tuple

from cadbuildr.foundation import Assembly
from cadbuildr.foundation.checks import issue

from .board import Board
from .cutlist import cut_list as _cut_list
from .carcass import Carcass
from .kitchen.outputs import _line, carcass_hardware, finish_rows
from .kitchen.plan import Opening, _place_on_run
from .systems import hinge_system as _hinge_system
from .systems import runner_system as _runner_system

# --------------------------------------------------------------------------- #
# Sizes
# --------------------------------------------------------------------------- #

#: Fixed-height work desk top, mm (EN 527-1:2011 type C: 740).
DESK_TOP_HEIGHT = 740.0
#: Desk heights accepted without a warning (EN 527-1:2011: 740 +/- 20).
DESK_TOP_RANGE = (720.0, 760.0)
#: Clear leg-room width under a desk (EN 527-1:2011 leg room).
KNEE_WIDTH_MIN = 850.0
#: Desk top thickness and depth (common laminated / solid-wood tops).
DESK_TOP_THICKNESS = 25.0
DESK_TOP_DEPTH = 650.0
#: Unsupported top span a 25 mm board carries without a mid support.
TOP_SPAN_MAX = 1200.0
#: Longest top in one piece (laminated board / worktop stock).
TOP_STOCK_LENGTH = 3000.0
#: Carcass depths and heights.
BASE_DEPTH = 560.0
TALL_DEPTH = 560.0
WALL_DEPTH = 320.0
TALL_HEIGHT = 2100.0
WALL_HEIGHT = 720.0
PLINTH_HEIGHT = 100.0
PLINTH_SETBACK = 50.0
PLINTH_THICKNESS = 16.0
FRONT_GAP = 3.0
#: Clear height from the desk top to a wall unit's underside before the
#: run warns that it is in the way of a monitor and a seated user's head.
WALL_UNIT_CLEAR_MIN = 450.0

#: Values that are common practice, not a published figure.
ESTIMATED = (
    "DESK_TOP_THICKNESS", "DESK_TOP_DEPTH", "TOP_SPAN_MAX", "TOP_STOCK_LENGTH",
    "BASE_DEPTH", "TALL_DEPTH", "WALL_DEPTH", "TALL_HEIGHT", "WALL_HEIGHT",
    "PLINTH_HEIGHT", "PLINTH_SETBACK", "PLINTH_THICKNESS", "FRONT_GAP",
    "WALL_UNIT_CLEAR_MIN",
)  # fmt: skip

TOP_COLOR = "#c9a77c"
PLINTH_COLOR = "#5a5856"

#: Every rule :meth:`FittedRun.fit_checks` runs, with what it checks.
FITTED_RULES = {
    "fitted.run_length": "The run fits its wall",
    "fitted.front_gap": "Gap between fronts against the hinge's gap table",
    "fitted.desk_height": "Top height of a desk run (EN 527-1 fixed-height desk)",
    "fitted.knee": "Knee spaces wide enough to sit at (EN 527-1 leg room)",
    "fitted.top_span": "Every top span supported by a carcass or the wall end",
    "fitted.top_stock": "Each top piece fits a stock length",
    "fitted.wall_unit": "Wall units clear the top and the windows",
}


class FittedRunError(ValueError):
    """The run cannot be built as described."""


FITTED_KINDS = ("tall", "open", "base", "drawers", "knee")
_LOW = ("base", "drawers", "knee")


@dataclass(frozen=True)
class FittedUnit:
    """One unit of a fitted run (see the module docstring for ``kind``)."""

    kind: str
    width: float
    doors: int = 1
    drawers: int = 3
    shelves: int = 4
    label: str = ""


@dataclass(frozen=True)
class UpperUnit:
    """A wall carcass at ``start`` along the run: ``doors=0`` is an open
    shelf unit."""

    start: float
    width: float
    height: float = WALL_HEIGHT
    doors: int = 1
    shelves: int = 1


class FittedRun(Assembly):
    """A straight fitted run of carcasses on one wall.

    Args:
        units: the floor units from the run's left end.
        upper_units: wall carcasses (``UpperUnit``) above the top.
        wall: the wall's length (checks the run fits); 0 skips the check.
        windows: windows in that wall (``kitchen.Opening``), for the checks.
        top_height: top of the top above the floor (desk height).
        top_thickness / top_depth: the top board.
        tall_height: height of ``tall`` and ``open`` units incl. plinth.
        upper_bottom: floor to the underside of the wall cabinets.
        material: carcass sheet (``CARCASS_MATERIALS``).
        hinges / runners: hardware-system ids.
        hardware: model hinges, plates and runners as parts.
        desk: the run is a desk (checks the top height and knee spaces).
    """

    def __init__(
        self,
        units: Sequence[FittedUnit],
        upper_units: Sequence[UpperUnit] = (),
        wall: float = 0.0,
        windows: Sequence[Opening] = (),
        top_height: float = DESK_TOP_HEIGHT,
        top_thickness: float = DESK_TOP_THICKNESS,
        top_depth: float = DESK_TOP_DEPTH,
        tall_height: float = TALL_HEIGHT,
        upper_bottom: float = 1450.0,
        material: str = "18 mm birch ply",
        hinges: str = "generic",
        runners: str = "generic-undermount",
        hardware: bool = True,
        desk: bool = True,
        name: str = "fitted_run",
    ):
        super().__init__()
        self.name.value = name
        if not units:
            raise FittedRunError("a fitted run needs at least one unit")
        for u in units:
            if u.kind not in FITTED_KINDS:
                raise FittedRunError(f"unknown unit kind {u.kind!r}: {FITTED_KINDS}")
            if u.width <= 0:
                raise FittedRunError(f"unit width must be > 0, got {u.width!r}")
        self.units = list(units)
        self.upper_units = list(upper_units)
        self.wall, self.windows = float(wall), list(windows)
        self.top_height, self.top_thickness = float(top_height), float(top_thickness)
        self.top_depth = float(top_depth)
        self.tall_height = float(tall_height)
        self.upper_bottom = float(upper_bottom)
        self.material, self.hardware, self.desk = material, hardware, desk
        self.hinges, self.runners = _hinge_system(hinges), _runner_system(runners)
        self.t = self._thickness()
        # cup drilling distance C that leaves FRONT_GAP between neighbours
        k = self.hinges.overlay_constant["full"]
        lo, hi = self.hinges.drilling_distance
        self.C = min(max(self.t - FRONT_GAP / 2.0 - k, lo), hi)
        self.front_overlay = self.hinges.overlay("full", self.C)
        self.low_height = self.top_height - self.top_thickness - PLINTH_HEIGHT
        if self.low_height < 300:
            raise FittedRunError(
                f"top at {top_height:g} leaves {self.low_height:g} mm for the low "
                "carcasses: raise the top"
            )

        self.carcasses: List[Tuple[FittedUnit, Carcass, float, float]] = []
        self.spans: List[Tuple[str, float, float, FittedUnit]] = []
        self.made: List[Any] = []
        self.tops: List[Tuple[Board, float, float]] = []
        s = 0.0
        for u in self.units:
            self._unit(u, s)
            self.spans.append((u.kind, s, s + u.width, u))
            s += u.width
        self.length = s
        self._tops()
        for wc in self.upper_units:
            self._upper_unit(wc)

    # ------------------------------------------------------------ helpers
    def _thickness(self) -> float:
        from .standards import CARCASS_MATERIALS
        from .stock import SHEET_THICKNESS

        return SHEET_THICKNESS[CARCASS_MATERIALS[self.material][0]]

    def _carcass(self, kind: str, width: float, height: float, depth: float, **kw):
        return Carcass(
            width=width,
            height=height,
            depth=depth,
            kind=kind,
            material=self.material,
            toe_kick="none",
            hinge_system=self.hinges.id,
            runner_system=self.runners.id,
            drilling_distance=self.C,
            hardware=self.hardware,
            **kw,
        )

    def _put(self, s0: float, width: float, part, depth: float, z: float) -> None:
        pos, rot = _place_on_run("A", s0, width, self.t, depth)
        pos[2] = z
        self.ground(part, at=pos, rot_deg=rot)

    def _plinth(self, s0: float, width: float, depth: float) -> None:
        b = Board(PLINTH_HEIGHT - 2.0, PLINTH_THICKNESS, width, color=PLINTH_COLOR)
        b.name = f"plinth_{s0:.0f}"
        b.material = "plinth"
        y = depth - PLINTH_SETBACK - PLINTH_THICKNESS / 2.0
        self.ground(
            b,
            at=[s0, y, 1.0 + (PLINTH_HEIGHT - 2.0) / 2.0],
            z_axis=(1, 0, 0),
            x_axis=(0, 0, 1),
        )
        self.made.append(b)

    # --------------------------------------------------------------- units
    def _unit(self, u: FittedUnit, s0: float) -> None:
        w = float(u.width)
        if u.kind == "knee":
            return
        if u.kind in ("tall", "open"):
            h = self.tall_height - PLINTH_HEIGHT
            front = "doors" if u.kind == "tall" else "none"
            c = self._carcass(
                "tall", w, h, TALL_DEPTH, front=front, doors=u.doors,
                shelves=u.shelves,
            )  # fmt: skip
            depth = TALL_DEPTH
        elif u.kind == "base":
            c = self._carcass(
                "base", w, self.low_height, BASE_DEPTH, front="doors",
                doors=u.doors, shelves=1,
            )  # fmt: skip
            depth = BASE_DEPTH
        else:  # drawers
            c = self._carcass(
                "base", w, self.low_height, BASE_DEPTH, front="drawers",
                drawers=u.drawers, shelves=0, overlay="full",
            )  # fmt: skip
            depth = BASE_DEPTH
        c.name = f"{u.label or u.kind}_{int(s0)}"
        self._put(s0, w, c, depth, PLINTH_HEIGHT)
        self._plinth(s0, w, depth)
        self.carcasses.append((u, c, s0, w))
        for i, box in enumerate(c.drawers):
            tag = f"{u.kind}{s0:.0f}_drawer{i + 1}"
            for role, b in zip(["side", "front", "side", "back"], box.sides_all):
                b.name = f"{tag}_{role}"
                b.material = "drawer-box board"
            box.bottom.name = f"{tag}_bottom"

    def _upper_unit(self, wc: UpperUnit) -> None:
        front = "doors" if wc.doors else "none"
        c = self._carcass(
            "wall", wc.width, wc.height, WALL_DEPTH, front=front,
            doors=max(wc.doors, 1), shelves=wc.shelves,
        )  # fmt: skip
        c.name = f"wall_{int(wc.start)}"
        self._put(wc.start, wc.width, c, WALL_DEPTH, self.upper_bottom)
        u = FittedUnit("wall", wc.width, doors=wc.doors, shelves=wc.shelves)
        self.carcasses.append((u, c, wc.start, wc.width))

    def low_stretches(self) -> List[Tuple[float, float]]:
        """(start, end) of each stretch of consecutive low units: one top each."""
        out: List[Tuple[float, float]] = []
        cur = None
        for kind, a, b, _ in self.spans:
            if kind in _LOW:
                cur = (cur[0], b) if cur else (a, b)
            elif cur:
                out.append(cur)
                cur = None
        if cur:
            out.append(cur)
        return out

    def _tops(self) -> None:
        z = self.top_height - self.top_thickness / 2.0
        for i, (s0, s1) in enumerate(self.low_stretches()):
            top = Board(self.top_depth, self.top_thickness, s1 - s0, color=TOP_COLOR)
            top.name = f"top_{i + 1}"
            top.material = "desk top"
            self.ground(
                top,
                at=[s0, self.top_depth / 2.0, z],
                z_axis=(1, 0, 0),
                x_axis=(0, 1, 0),
            )
            self.tops.append((top, s0, s1))
            self.made.append(top)

    # ---------------------------------------------------------- placement
    @staticmethod
    def place_on(start: Tuple[float, float, float], direction: Tuple[float, float]):
        """``ground`` keyword arguments that put the run's left end at
        ``start`` (on the wall face, floor level) running along the unit
        vector ``direction`` (x, y), the room to its left."""
        dx, dy = direction
        return dict(at=list(start), z_axis=(0.0, 0.0, 1.0), x_axis=(dx, dy, 0.0))

    # ------------------------------------------------------------- checks
    def fit_checks(self) -> list:
        """Every ``fitted.*`` rule, as foundation ``issue`` records."""
        out: list = []
        if self.wall > 0 and self.length > self.wall + 1e-6:
            out.append(issue(
                "error", "fitted.run_length",
                f"the run is {self.length:g} mm, the wall {self.wall:g} mm",
                fix="drop or narrow a unit",
            ))  # fmt: skip
        gap = 2.0 * (self.t - self.front_overlay)
        min_gap = (
            self.hinges.min_gap(18.0, self.C) if self.hinges.min_gap else None
        ) or 1.5
        if gap < min_gap - 1e-6:
            out.append(issue(
                "error", "fitted.front_gap",
                f"{gap:g} mm between fronts (< {min_gap:g}, {self.hinges.name})",
                fix="lower the cup drilling distance or use thicker sides",
            ))  # fmt: skip
        has_knee = any(u.kind == "knee" for u in self.units)
        if self.desk and has_knee:
            lo, hi = DESK_TOP_RANGE
            if not lo <= self.top_height <= hi:
                out.append(issue(
                    "warning", "fitted.desk_height",
                    f"desk top at {self.top_height:g} mm (EN 527-1: {lo:g}..{hi:g})",
                ))  # fmt: skip
        spans = self.spans
        for i, (kind, a, b, u) in enumerate(spans):
            if kind != "knee":
                continue
            if self.desk and b - a < KNEE_WIDTH_MIN:
                out.append(issue(
                    "warning", "fitted.knee",
                    f"knee space at {a:g} is {b - a:g} mm wide "
                    f"(< {KNEE_WIDTH_MIN:g}, EN 527-1 leg room)",
                ))  # fmt: skip
            left = spans[i - 1][0] if i > 0 else None
            right = spans[i + 1][0] if i + 1 < len(spans) else None
            ends = [n for n in (left, right) if n is None or n == "knee"]
            if ends:
                out.append(issue(
                    "error", "fitted.top_span",
                    f"knee space at {a:g} has no carcass on "
                    f"{'both sides' if len(ends) == 2 else 'one side'}: the top "
                    "is unsupported there",
                    fix="put a pedestal or a tall unit at each end of a knee space, "
                    "or fix a wall batten under the top",
                ))  # fmt: skip
            if b - a > TOP_SPAN_MAX:
                out.append(issue(
                    "warning", "fitted.top_span",
                    f"{b - a:g} mm knee span > {TOP_SPAN_MAX:g} for a "
                    f"{self.top_thickness:g} mm top: add a steel stiffener or a leg",
                ))  # fmt: skip
        for top, s0, s1 in self.tops:
            if s1 - s0 > TOP_STOCK_LENGTH:
                out.append(issue(
                    "warning", "fitted.top_stock",
                    f"top at {s0:g} is {s1 - s0:g} mm, longer than "
                    f"{TOP_STOCK_LENGTH:g} stock: needs a joint",
                ))  # fmt: skip
        for wc in self.upper_units:
            clear = self.upper_bottom - self.top_height
            over_low = any(
                wc.start < b and wc.start + wc.width > a for a, b in self.low_stretches()
            )
            if over_low and clear < WALL_UNIT_CLEAR_MIN:
                out.append(issue(
                    "warning", "fitted.wall_unit",
                    f"wall unit at {wc.start:g} is {clear:g} mm above the top "
                    f"(< {WALL_UNIT_CLEAR_MIN:g})",
                ))  # fmt: skip
            if wc.start + wc.width > self.length + 1e-6 and self.wall > 0:
                if wc.start + wc.width > self.wall + 1e-6:
                    out.append(issue(
                        "error", "fitted.run_length",
                        f"wall unit at {wc.start:g} runs past the wall end",
                    ))  # fmt: skip
            for o in self.windows:
                if wc.start < o.start + o.width and wc.start + wc.width > o.start:
                    z0, z1 = self.upper_bottom, self.upper_bottom + wc.height
                    if z0 < o.sill + o.height and z1 > o.sill:
                        out.append(issue(
                            "error", "fitted.wall_unit",
                            f"wall unit at {wc.start:g} covers the window "
                            f"{o.start:g}..{o.start + o.width:g}",
                        ))  # fmt: skip
        for kind, a, b, u in spans:
            if kind in ("tall", "open"):
                for o in self.windows:
                    if a < o.start + o.width and b > o.start:
                        out.append(issue(
                            "error", "fitted.wall_unit",
                            f"{kind} unit at {a:g} stands in front of the window "
                            f"{o.start:g}..{o.start + o.width:g}",
                        ))  # fmt: skip
            elif kind in _LOW:
                for o in self.windows:
                    if a < o.start + o.width and b > o.start and o.sill < self.top_height:
                        out.append(issue(
                            "error", "fitted.wall_unit",
                            f"window sill {o.sill:g} below the top {self.top_height:g}",
                        ))  # fmt: skip
        return out

    def __checks__(self):
        return self.fit_checks()

    # ------------------------------------------------------------ outputs
    def cut_list(self):
        """Every panel to saw: the carcasses (with their fronts and drawer
        boxes), the tops and the plinths."""
        return _cut_list([c for _, c, _, _ in self.carcasses] + self.made)

    def bom(self) -> List[dict]:
        """What to buy: the hinges, plates and runners of the run's hardware
        systems (vendor part numbers and links), shelf pins, connectors."""
        rows: "OrderedDict[str, dict]" = OrderedDict()
        for _, c, _, _ in self.carcasses:
            carcass_hardware(rows, c)
        return finish_rows(rows)


__all__ = [
    "DESK_TOP_HEIGHT",
    "DESK_TOP_RANGE",
    "ESTIMATED",
    "FITTED_KINDS",
    "FITTED_RULES",
    "FittedRun",
    "FittedRunError",
    "FittedUnit",
    "KNEE_WIDTH_MIN",
    "UpperUnit",
]
