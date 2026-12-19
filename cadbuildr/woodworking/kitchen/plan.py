"""An L-shaped or straight kitchen planned on a cabinet system, drilled
for a hardware system, checked, and listed (cut list + BOM).

World frame: the corner of the L is the origin, wall A runs along +X
(the room is at +Y), wall B along +Y (the room at +X), +Z up from the
finished floor. In an L, run A starts in the corner with a
**blind-corner** unit whose first ``blind`` mm are covered by run B; run B
starts past run A's fronts with a corner filler, so doors and drawers on
both runs open. A **straight** kitchen (a galley or kitchenette) is run A
alone (``run_b=()``): it starts at x = 0, the wall's left end.

The plan is data (:class:`Room`, :class:`Unit`, :class:`WallUnit`); the
:class:`Kitchen` assembly builds it from:

- a :class:`~.cabinets.CabinetSystem` (``"eu-frameless"``, or a vendor
  system such as ``"ikea-metod"``) for carcass sizes and articles;
- a hinge and a runner :mod:`~..systems` system (``"generic"`` or a vendor
  system such as ``"blum-clip-top-blumotion-110"``) that decides how every
  door, side and drawer is drilled, and which SKUs go on the BOM;
- appliance specs (:mod:`.appliances`) for niches and worktop cut-outs.

``kitchen.fit_checks()`` runs the fit rules (overlays and front gaps,
corner clearance, appliance niches and cut-outs, hob clearances, wall
units vs windows, services, worktop lengths); ``cut_list()`` and
``bom()`` give what to saw and what to buy, with vendor links.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence, Tuple

from cadbuildr.foundation import Assembly, Part

from ..board import Board
from ..carcass import Carcass
from ..doors import DrawerFront, box_cut
from ..systems import hinge_system as _hinge_system
from ..systems import runner_system as _runner_system
from . import standards as S
from .appliances import GENERIC_APPLIANCES, ApplianceBody, ApplianceSpec, _box
from .cabinets import CabinetSystem, cabinet_system

WALL = "#e4e2dc"
FLOOR = "#cfc8bb"
WORKTOP = "#3b3a38"
PLINTH = "#5a5856"


class KitchenError(ValueError):
    """The plan cannot be built."""


# --------------------------------------------------------------------------- #
# Plan data
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class Opening:
    """A window (or door) in a wall: ``start`` along the wall from the
    corner, ``width``, ``sill`` height above the floor, ``height``."""

    start: float
    width: float
    sill: float
    height: float


@dataclass(frozen=True)
class Service:
    """A service point: ``kind`` (water / waste / power / gas), the
    ``wall`` (``"A"``/``"B"``) and the position ``at`` along it."""

    kind: str
    wall: str
    at: float
    height: float = 300.0


@dataclass(frozen=True)
class Room:
    """The two walls of the L (lengths from the corner), the ceiling, the
    windows per wall and the service points. A straight kitchen uses wall
    A only (``wall_b=0``)."""

    wall_a: float
    wall_b: float = 0.0
    ceiling: float = 2500.0
    windows_a: Tuple[Opening, ...] = ()
    windows_b: Tuple[Opening, ...] = ()
    services: Tuple[Service, ...] = ()


UNIT_KINDS = (
    "base", "drawers", "sink", "hob", "dishwasher", "fridge", "blind-corner",
)  # fmt: skip


@dataclass(frozen=True)
class Unit:
    """One floor unit on a run.

    ``kind``: ``base`` (doors + shelf), ``drawers``, ``sink`` (doors, no
    shelf), ``hob`` (drawers under a hob), ``dishwasher`` (an integrated
    appliance, no carcass), ``fridge`` (a tall housing with an integrated
    fridge and a door above), ``blind-corner`` (first unit of run A).
    ``appliance`` overrides the generic spec of that kind.
    """

    kind: str
    width: float
    doors: int = 1
    drawers: int = 3
    tall_height: Optional[float] = None
    appliance: Optional[ApplianceSpec] = None
    label: str = ""

    def spec(self) -> Optional[ApplianceSpec]:
        if self.appliance is not None:
            return self.appliance
        return GENERIC_APPLIANCES.get(self.kind)


@dataclass(frozen=True)
class WallUnit:
    """A wall carcass at ``start`` along its wall (mm from the corner)."""

    start: float
    width: float
    height: Optional[float] = None
    doors: int = 1


@dataclass(frozen=True)
class Worktop:
    """Worktop thickness, depth, front overhang and longest stock length."""

    thickness: float = S.WORKTOP_THICKNESS
    depth: float = S.WORKTOP_DEPTH
    max_length: float = S.WORKTOP_MAX_LENGTH
    material: str = "laminate"
    bom: Optional[dict] = None


# --------------------------------------------------------------------------- #
# Placement helpers
# --------------------------------------------------------------------------- #


def _place_on_run(
    run: str, s0: float, width: float, t: float, depth: float, wall_gap: float = 0.0
) -> Tuple[List[float], float]:
    """``ground`` position and Z rotation that put a carcass (front +X,
    width along +Y from its left side's centre) on run ``run`` spanning
    ``s0 .. s0 + width`` along the wall, back ``wall_gap`` off the wall."""
    if run == "A":  # front -> +Y: rotate +90 about Z (local Y -> world -X)
        return [s0 + width - t / 2.0, depth / 2.0 + wall_gap, 0.0], 90.0
    return [depth / 2.0 + wall_gap, s0 + t / 2.0, 0.0], 0.0


def _run_box(
    run: str, s0: float, s1: float, d0: float, d1: float, z0: float, z1: float
):
    """World AABB of the span ``s0..s1`` along run ``run`` and ``d0..d1``
    out from its wall."""
    if run == "A":
        return (s0, d0, z0), (s1, d1, z1)
    return (d0, s0, z0), (d1, s1, z1)


class Block(Part):
    """An axis-aligned box in world coordinates (walls, plinths, fillers
    that are not stock: rendered context)."""

    def __init__(self, lo, hi, color: str, name: str = "block"):
        super().__init__()
        _box(self, lo, hi, name)
        self.paint(color)


# --------------------------------------------------------------------------- #
# The kitchen
# --------------------------------------------------------------------------- #


class Kitchen(Assembly):
    """An L-shaped kitchen: run A (wall A, from the corner) and run B
    (wall B), wall units, worktops with sink and hob cut-outs, plinths,
    fillers and appliances. With ``run_b=()`` it is a straight kitchen on
    wall A (no corner, no filler, no blind panel).

    Args:
        room: the walls, windows and services.
        run_a: floor units on wall A from the corner; in an L the first
            must be a ``blind-corner`` unit.
        run_b: floor units on wall B, after the corner filler; empty for a
            straight kitchen.
        wall_a / wall_b: wall units on each wall.
        cabinets: cabinet system id.
        hinges: hinge system id.
        runners: runner system id.
        worktop: worktop data.
        corner_filler: filler between run A's fronts and run B (mm).
        wall_unit_gap: worktop top to wall-unit underside.
        plinth_height: legs set to this height (within the cabinet
            system's ``plinth_range``); default the system's nominal plinth.
        hardware: model hinges, plates and runners as parts.
        show_room: draw the floor and the two walls.
    """

    def __init__(
        self,
        room: Room,
        run_a: Sequence[Unit],
        run_b: Sequence[Unit] = (),
        wall_a: Sequence[WallUnit] = (),
        wall_b: Sequence[WallUnit] = (),
        cabinets: str = "eu-frameless",
        hinges: str = "generic",
        runners: str = "generic-undermount",
        worktop: Worktop = Worktop(),
        corner_filler: float = S.CORNER_FILLER,
        wall_unit_gap: float = S.WALL_UNIT_GAP,
        plinth_height: Optional[float] = None,
        hardware: bool = True,
        show_room: bool = True,
    ):
        super().__init__()
        self.room, self.worktop = room, worktop
        self.sys: CabinetSystem = cabinet_system(cabinets).with_plinth(plinth_height)
        self.hinges, self.runners = _hinge_system(hinges), _runner_system(runners)
        self.run_a, self.run_b = list(run_a), list(run_b)
        self.wall_units = {"A": list(wall_a), "B": list(wall_b)}
        self.corner_filler = float(corner_filler)
        self.wall_unit_gap = float(wall_unit_gap)
        self.hardware = hardware
        self.straight = not self.run_b
        if not self.run_a:
            raise KitchenError("run A is empty")
        if self.straight:
            if self.wall_units["B"]:
                raise KitchenError("a straight kitchen has no wall B units")
            if any(u.kind == "blind-corner" for u in self.run_a):
                raise KitchenError("a straight kitchen has no blind-corner unit")
        elif self.run_a[0].kind != "blind-corner":
            raise KitchenError("run A of an L-shaped kitchen must start with a blind-corner unit")
        for i, u in enumerate(self.run_a + self.run_b):
            if u.kind not in UNIT_KINDS:
                raise KitchenError(f"unknown unit kind {u.kind!r}: {UNIT_KINDS}")
            if u.kind == "blind-corner" and i != 0:
                raise KitchenError("only the first unit of run A can be a blind corner")

        sys = self.sys
        t = self._carcass_thickness()
        self.t = t
        D, ft = sys.base_depth, sys.front_thickness
        self.base_depth = D
        # Cup drilling distance C that leaves front_gap between neighbours:
        # gap = 2 (t - FA), FA = C + k  =>  C = t - gap / 2 - k.
        k = self.hinges.overlay_constant["full"]
        lo, hi = self.hinges.drilling_distance
        self.C = min(max(t - sys.front_gap / 2.0 - k, lo), hi)
        self.front_overlay = self.hinges.overlay("full", self.C)

        self.z_carcass = sys.plinth_height
        self.z_worktop = sys.worktop_underside  # worktop underside
        self.z_top = self.z_worktop + worktop.thickness

        self.carcasses: List[Tuple[str, Unit, Carcass, float, float]] = []
        self.appliances: List[Tuple[str, Unit, ApplianceBody, float]] = []
        self.made: List[Any] = []  # site-made stock (always on the cut list)
        self.spans: Dict[str, List[Tuple[str, float, float, Unit]]] = {"A": [], "B": []}
        self.walls_parts: List[Any] = []

        # run A from the corner; run B after run A's fronts + filler
        self.start = {"A": 0.0, "B": D + ft + self.corner_filler}
        # run A's blind-corner door edge sits corner_filler past run B's
        # fronts: that is the clearance its door and run B's handles need
        self.blind = D + ft + self.corner_filler
        self.runs = "A" if self.straight else "AB"
        for run, units in (("A", self.run_a), ("B", self.run_b)):
            s = self.start[run]
            for u in units:
                self._unit(run, u, s)
                s += u.width
            self.spans[run].append(("end", s, s, None))
        self.end = {r: self.spans[r][-1][1] for r in "AB"}
        if not self.straight:
            self._corner_filler()
            self._blind_panel()
        self._plinths()
        self._worktops()
        for run in self.runs:
            for wu in self.wall_units[run]:
                self._wall_unit(run, wu)
        if show_room:
            self._room()

    # ------------------------------------------------------------ helpers
    def _carcass_thickness(self) -> float:
        from ..standards import CARCASS_MATERIALS
        from ..stock import SHEET_THICKNESS

        return SHEET_THICKNESS[CARCASS_MATERIALS[self.sys.material][0]]

    def _carcass(self, kind: str, width: float, height: float, **kw) -> Carcass:
        sys = self.sys
        return Carcass(
            width=width,
            height=height,
            depth=sys.depth(kind),
            kind=kind,
            material=sys.material,
            back_material=sys.back_material,
            toe_kick="none",
            hinge_system=self.hinges.id,
            runner_system=self.runners.id,
            drilling_distance=self.C,
            hardware=self.hardware,
            **kw,
        )

    @staticmethod
    def _name_drawer_parts(run: str, s0: float, c) -> None:
        """Cut-list names for the drawer boxes (``A1200_drawer2_side``...)."""
        for i, box in enumerate(c.drawers):
            tag = f"{run}{s0:.0f}_drawer{i + 1}"
            roles = ["side", "front", "side", "back"]
            for role, b in zip(roles, box.sides_all):
                b.name = f"{tag}_{role}"
                b.material = "drawer-box board"
            box.bottom.name = f"{tag}_bottom"

    def _put(
        self, run: str, s0: float, width: float, part, depth: float, z: float
    ) -> None:
        pos, rot = _place_on_run(run, s0, width, self.t, depth)
        pos[2] = z
        self.ground(part, at=pos, rot_deg=rot)

    # --------------------------------------------------------------- units
    def _unit(self, run: str, u: Unit, s0: float) -> None:
        sys = self.sys
        if u.kind == "dishwasher":
            w = float(u.width)
        else:
            w = sys.check_width(
                u.width, "corner-base" if u.kind == "blind-corner" else "base"
            )
        z = self.z_carcass
        H = sys.base_height
        spec = u.spec()
        if u.kind == "dishwasher":
            body = ApplianceBody(spec)
            body.name = f"{run}_dishwasher"
            bw, bd, bh = spec.body
            x0 = s0 + (w - bw) / 2.0
            # appliance origin = front-left-bottom; front flush with carcasses
            if run == "A":
                self.ground(body, at=[x0 + bw, sys.base_depth, 0.0], rot_deg=180.0)
            else:
                self.ground(body, at=[sys.base_depth, x0, 0.0], rot_deg=90.0)
            self.appliances.append((run, u, body, s0))
            front_h = self.z_worktop - z - 2 * self.sys.front_gap
            self._front_panel(
                run,
                s0,
                w,
                z + (H - front_h) / 2.0,
                front_h,
                f"{run}_dishwasher_front",
                kind="dishwasher",
            )
            self.spans[run].append((u.kind, s0, s0 + w, u))
            return
        if u.kind == "blind-corner":
            # run A's carcasses turn +90°: their right side is at the corner
            c = self._carcass(
                "base",
                w,
                H,
                front="doors",
                doors=1,
                shelves=1,
                blind=self.blind + self.front_overlay - self.t,
                blind_side="right",
            )
        elif u.kind == "base":
            c = self._carcass("base", w, H, front="doors", doors=u.doors, shelves=1)
        elif u.kind == "sink":
            c = self._carcass("base", w, H, front="doors", doors=u.doors, shelves=0)
        elif u.kind in ("drawers", "hob"):
            c = self._carcass(
                "base",
                w,
                H,
                front="drawers",
                drawers=u.drawers,
                shelves=0,
                overlay="full",
            )
        elif u.kind == "fridge":
            Ht = sys.height("tall", u.tall_height)
            niche = (spec.niche_height[0] + spec.niche_height[1]) / 2.0
            c = self._carcass(
                "tall",
                w,
                Ht,
                front="doors",
                doors=1,
                shelves=0,
                fixed_shelf=self.t + niche,
                doors_above_shelf=True,
            )
            self.fridge_niche = (c.inside_width, niche, sys.tall_depth)
            body = ApplianceBody(spec)
            body.name = f"{run}_fridge"
            bw, bd, bh = spec.body
            x0 = s0 + (w - bw) / 2.0
            zb = z + self.t + 1.0
            dz = sys.tall_depth - 5.0  # front of the appliance in the housing
            if run == "A":
                self.ground(body, at=[x0 + bw, dz, zb], rot_deg=180.0)
            else:
                self.ground(body, at=[dz, x0, zb], rot_deg=90.0)
            self.appliances.append((run, u, body, s0))
        else:  # pragma: no cover - guarded above
            raise KitchenError(u.kind)
        c.name = f"{run}_{u.kind}_{int(w)}"
        if u.kind == "fridge":
            # the fridge's own door carries a decor front from the bottom
            # overlay line up to a gap under the upper door
            fa = self.front_overlay
            z_lo = z + c.thickness - fa
            z_hi = z + c.opening[0] - fa - sys.front_gap
            self._front_panel(
                run, s0, w, z_lo, z_hi - z_lo, f"{run}_fridge_front", kind="fridge"
            )
        self._put(run, s0, w, c, sys.depth("tall" if u.kind == "fridge" else "base"), z)
        self.carcasses.append((run, u, c, s0, w))
        self._name_drawer_parts(run, s0, c)
        self.spans[run].append((u.kind, s0, s0 + w, u))
        if u.kind in ("hob", "sink"):
            self.appliances.append((run, u, None, s0))

    def _front_panel(
        self, run: str, s0: float, w: float, z0: float, h: float, name: str, kind: str
    ) -> None:
        """A decor front (dishwasher / fridge door panel), not hinged on the
        carcass: it is screwed to the appliance door."""
        fw = w - self.sys.front_gap
        p = DrawerFront(fw, h, "18 mm", "mdf")
        p.name = name
        D = self.base_depth
        # DrawerFront: width along X, height along +Z, thickness through Y
        sc = s0 + w / 2.0
        if run == "A":
            self.ground(p, at=[sc, D + self.sys.front_thickness / 2.0, z0])
        else:
            self.ground(
                p, at=[D + self.sys.front_thickness / 2.0, sc, z0], rot_deg=90.0
            )
        self.decor_fronts = getattr(self, "decor_fronts", []) + [(kind, fw, h, p)]

    def _wall_unit(self, run: str, wu: WallUnit) -> None:
        sys = self.sys
        w = sys.check_width(wu.width)
        h = sys.height("wall", wu.height)
        z = self.z_top + self.wall_unit_gap
        c = self._carcass("wall", w, h, front="doors", doors=wu.doors, shelves=1)
        c.name = f"{run}_wall_{int(wu.start)}"
        self._put(run, wu.start, w, c, sys.wall_depth, z)
        self.carcasses.append((run, Unit("wall", w, doors=wu.doors), c, wu.start, w))

    # -------------------------------------------------------------- fillers
    def _corner_filler(self) -> None:
        """Run B's corner filler (in its front plane) and run A's blind
        panel are what keep the two runs' fronts from colliding."""
        f = self.corner_filler
        if f <= 0:
            return
        D, ft = self.base_depth, self.sys.front_thickness
        h = self.sys.base_height
        filler = Board(f, ft, h, color="#ecebe6")
        filler.name = "corner_filler_B"
        filler.material = "front decor"
        # Board: width along X, thickness along Y, length along +Z (centred)
        self.ground(
            filler, at=[D + ft / 2.0, D + ft + f / 2.0, self.z_carcass], rot_deg=90.0
        )
        self.made.append(filler)

    def _blind_panel(self) -> None:
        """Run A's blind section, between the corner and its door, closed
        by a fixed panel in the front plane (behind run B's side)."""
        D, ft = self.base_depth, self.sys.front_thickness
        w = self.blind - self.sys.front_gap
        h = self.sys.base_height - 2 * self.sys.front_gap
        panel = Board(w, ft, h, color="#ecebe6")
        panel.name = "blind_panel_A"
        panel.material = "front decor"
        self.ground(
            panel, at=[w / 2.0, D + ft / 2.0, self.z_carcass + self.sys.front_gap]
        )
        self.made.append(panel)

    def _plinths(self) -> None:
        sys = self.sys
        ph = sys.plinth_height
        D = self.base_depth
        sb = sys.plinth_setback
        pt = S.PLINTH_BOARD_THICKNESS
        y_face = D - sb  # plinth front face
        self.plinth_parts = {}
        for run in self.runs:
            # run B's plinth starts at run A's plinth face: one returned corner
            s0 = self.start[run] if run == "A" else y_face
            s1 = self.end[run]
            L = s1 - s0
            b = Board(ph - 2.0, pt, L, color=PLINTH)
            b.name = f"plinth_{run}"
            b.material = "plinth"
            zc = 1.0 + (ph - 2.0) / 2.0
            if run == "A":
                self.ground(
                    b,
                    at=[s0, y_face - pt / 2.0, zc],
                    z_axis=(1, 0, 0),
                    x_axis=(0, 0, 1),
                )
            else:
                self.ground(
                    b,
                    at=[y_face - pt / 2.0, s0, zc],
                    z_axis=(0, 1, 0),
                    x_axis=(0, 0, 1),
                )
            self.plinth_parts[run] = (b, L)
            if sys.plinth is None:  # a bought plinth is not cut
                self.made.append(b)

    def _worktops(self) -> None:
        wt = self.worktop
        # run A's worktop stops at the first tall unit; run B's at its end
        self.worktop_parts = {}
        for run in self.runs:
            units = self.spans[run]
            s1 = self.end[run]
            for kind, a, b, u in units:
                if kind == "fridge":
                    s1 = min(s1, a)
                    break
            s0 = 0.0 if run == "A" else wt.depth
            L = s1 - s0
            top = Board(wt.depth, wt.thickness, L, color=WORKTOP)
            top.name = f"worktop_{run}"
            top.material = wt.material
            # Board local: X across (depth), Y thickness, Z along (length)
            for kind, a, b, u in units:
                if kind not in ("hob", "sink"):
                    continue
                spec = u.spec()
                cw, cd = spec.cutout
                sc = (a + b) / 2.0 - s0  # cut-out centre along the board
                front = wt.depth / 2.0 - spec.cutout_front  # +X = room side
                x0, x1 = (front - cd, front)
                box_cut(
                    top,
                    (x0, -wt.thickness, sc - cw / 2.0),
                    (x1, wt.thickness, sc + cw / 2.0),
                    f"{kind}_cutout",
                )
                self._appliance_on_top(run, u, spec, a, b)
            if run == "A":
                self.ground(
                    top,
                    at=[s0, wt.depth / 2.0, self.z_worktop + wt.thickness / 2.0],
                    z_axis=(1, 0, 0),
                    x_axis=(0, 1, 0),
                )
            else:
                self.ground(
                    top,
                    at=[wt.depth / 2.0, s0, self.z_worktop + wt.thickness / 2.0],
                    z_axis=(0, 1, 0),
                    x_axis=(1, 0, 0),
                )
            self.worktop_parts[run] = (top, s0, s1)
            self.made.append(top)

    def _appliance_on_top(
        self, run: str, u: Unit, spec: ApplianceSpec, a: float, b: float
    ) -> None:
        body = ApplianceBody(spec)
        body.name = f"{run}_{u.kind}"
        bw, bd, bh = spec.body
        cw, cd = spec.cutout
        sc = (a + b) / 2.0
        y_front = self.worktop.depth - spec.cutout_front + (bd - cd) / 2.0
        z = self.z_top
        if run == "A":  # body local +Y into the niche = world -Y
            self.ground(body, at=[sc + bw / 2.0, y_front, z], rot_deg=180.0)
        else:
            self.ground(body, at=[y_front, sc - bw / 2.0, z], rot_deg=90.0)
        self.appliances = [
            (r, uu, (body if uu is u else bb), s) for (r, uu, bb, s) in self.appliances
        ]

    def _room(self) -> None:
        r = self.room
        T = 100.0
        depth = r.wall_b if r.wall_b > 0 else self.base_depth + 1200.0
        floor = Block((-T, -T, -20.0), (r.wall_a, depth, 0.0), FLOOR, "floor")
        floor.name = "floor"
        self.ground(floor)
        wa = Block((-T, -T, 0.0), (r.wall_a, 0.0, r.ceiling), WALL, "wall_A")
        for o in r.windows_a:
            _box(
                wa,
                (o.start, -T - 1, o.sill),
                (o.start + o.width, 1.0, o.sill + o.height),
                "window",
                cut=True,
            )
        wa.name = "wall_A"
        self.ground(wa)
        self.walls_parts = [floor, wa]
        if r.wall_b <= 0:
            return
        wb = Block((-T, 0.0, 0.0), (0.0, r.wall_b, r.ceiling), WALL, "wall_B")
        for o in r.windows_b:
            _box(
                wb,
                (-T - 1, o.start, o.sill),
                (1.0, o.start + o.width, o.sill + o.height),
                "window",
                cut=True,
            )
        wb.name = "wall_B"
        self.ground(wb)
        self.walls_parts.append(wb)

    # ------------------------------------------------------------- checks
    def fit_checks(self) -> list:
        """Every fit rule, as foundation ``issue`` records."""
        from .checks import run_checks

        return run_checks(self)

    def __checks__(self):
        return self.fit_checks()

    # ------------------------------------------------------------ outputs
    def cut_list(self):
        """What to saw: every panel of made carcasses and fronts (system
        ``procurement="make"``), plus the site-made parts (worktops,
        plinths, fillers) for any system."""
        from .outputs import kitchen_cut_list

        return kitchen_cut_list(self)

    def bom(self) -> List[dict]:
        """What to buy, one row per article, with vendor links."""
        from .outputs import kitchen_bom

        return kitchen_bom(self)


__all__ = [
    "Kitchen",
    "KitchenError",
    "Opening",
    "Room",
    "Service",
    "UNIT_KINDS",
    "Unit",
    "WallUnit",
    "Worktop",
]
