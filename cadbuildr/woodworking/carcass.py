"""Frameless (32 mm system) cabinet carcasses and the cabinets built on them.

A carcass is two sides, a bottom, a top (a panel, or two stretchers on
base cabinets), a back in a groove or a rabbet, an optional toe kick, and
adjustable shelves on 5 mm pins in line-bored holes:

- line boring: Ø 5 × 12 mm holes on 32 mm centres, the front row 37 mm
  from the front edge, the rear row on the same 32 mm grid [S32];
- joints: :class:`~.interfaces.Butt` interfaces fastened with 7 × 50
  confirmat screws [HAF-CONF] or Minifix 15 cams [HAF-MF15], or dados;
  the second side closes the loop through :class:`~.interfaces.Joinery`;
- materials with their real thicknesses (:data:`~.standards.CARCASS_MATERIALS`).

World frame of every carcass: +X to the front, +Y to the right, +Z up; the
left side is the grounded part. Fronts: hinged doors (slab or shaker, full
overlay / half overlay / inset on 35 mm cup hinges [BLUM-CT]) or drawers
on ball-bearing [ACC-3832] or undermount [BLUM-TAN] slides. Each hinge's
arm closes a loop on its mounting plate, so the overlay arithmetic is
checked by the geometry itself.
"""

from __future__ import annotations

import math
from typing import Any, ClassVar, Literal

from cadbuildr.foundation import Assembly, Connection, Hole, RigidJoint
from cadbuildr.foundation.checks import issue
from cadbuildr.foundation.interfaces import RodHole
from cadbuildr.foundation.library import Num, OneOf, assembly

from .cuts import CUT_MARGIN
from .doors import (
    DrawerBox,
    DrawerFront,
    ShakerDoor,
    SlabDoor,
    box_cut,
    hinge_positions,
)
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
from .interfaces import Butt, Joinery
from .specs import ButtSpec, DadoSpec
from .standards import (
    HINGE_OVERLAY_CONSTANT,
    BACK_MATERIALS,
    CARCASS_MATERIALS,
    SHELF_PIN_HOLE_DEPTH,
    SHELF_PIN_HOLE_DIAMETER,
    SYSTEM32_PITCH,
    SYSTEM32_SETBACK,
    TOE_KICK,
)
from .stock import SHEET_THICKNESS, Panel
from .systems import HardwareSystemError
from .systems import hinge_system as _hinge_system
from .systems import runner_system as _runner_system


class CarcassError(ValueError):
    """A carcass cannot be built with these inputs."""


Joint = Literal["confirmat", "minifix", "dado"]
Back = Literal["groove", "rabbet", "none"]
Front = Literal["none", "doors", "drawers"]


def line_bore(
    panel: Panel,
    face: str,
    rows: list[float],
    z_lo: float,
    z_hi: float,
    pitch: float = SYSTEM32_PITCH,
) -> dict[tuple[int, int], Any]:
    """Line-bore ``panel``'s ``face`` (``py``/``ny``) for shelf pins:
    Ø 5 × 12 mm holes [S32] in vertical rows at panel-local X positions
    ``rows``, every ``pitch`` mm from ``z_lo`` up to ``z_hi``.

    Returns ``{(row, k): anchor}`` — each hole entry anchor (+Z out of
    the face) carries a ``RodHole(d=5)`` interface for a :class:`ShelfPin`.
    """
    if face not in ("py", "ny"):
        raise CarcassError("line_bore: shelf pins go in a broad face (py / ny)")
    if SHELF_PIN_HOLE_DEPTH >= float(panel.height) - 3.0:
        raise CarcassError(
            f"line_bore: a {panel.height:g} mm panel is too thin for 12 mm holes"
        )
    base = panel.anchor(f"face_{face}")
    sign = 1.0 if face == "py" else -1.0  # face local y = ±X
    holes: dict[tuple[int, int], Any] = {}
    n = int(math.floor((z_hi - z_lo) / pitch + 1e-9)) + 1
    for r, x in enumerate(rows):
        for k in range(n):
            z = z_lo + k * pitch
            a = base.offset([z, sign * x, 0.0], name=f"pin_{face}_{r}_{k}")
            panel.add_operation(
                Hole(
                    anchor=a,
                    radius=SHELF_PIN_HOLE_DIAMETER / 2.0,
                    depth=SHELF_PIN_HOLE_DEPTH,
                )
            )
            panel.add_interface(RodHole(d=SHELF_PIN_HOLE_DIAMETER), a)
            holes[(r, k)] = a
    return holes


def system32_rows(depth: float, back_front: float) -> list[float]:
    """Panel-local X of the two line-boring rows: 37 mm from the front
    edge, and the deepest row on the same 32 mm grid that stays 37 mm in
    front of the back (``back_front`` = X of the back's front face)."""
    front = depth / 2.0 - SYSTEM32_SETBACK
    k = math.floor((front - (back_front + SYSTEM32_SETBACK)) / SYSTEM32_PITCH)
    if k < 1:
        raise CarcassError(f"Carcass depth {depth:g} leaves no room for two 32 mm rows")
    return [front, front - k * SYSTEM32_PITCH]


@assembly(
    category="Cabinetry/Carcasses",
    name="Carcass (32 mm system)",
    configurations={
        "Base 600": dict(width=600, height=876, depth=580, kind="base"),
        "Wall 600": dict(width=600, height=720, depth=320, kind="wall"),
        "Tall 600": dict(width=600, height=2100, depth=580, kind="tall"),
    },
)
class Carcass(Assembly):
    """A frameless cabinet carcass on the 32 mm system.

    Two sides (front edges banded) with line-bored shelf-pin rows [S32],
    a bottom and a top butted between them (confirmat / Minifix) or
    housed in dados, a back in a groove (18 mm in from the back edge) or
    a rabbet, an optional toe-kick notch with a kick board, adjustable
    shelves on :class:`~.hardware.ShelfPin` s, and a front: hinged doors
    or drawers.

    ``kind`` sets the construction: ``base`` (toe kick, two 100 mm top
    stretchers), ``wall`` (full top, no kick) or ``tall`` (kick, full top,
    a fixed mid shelf). Overall sizes include the kick.

    Estimated: back groove 18 mm from the back edge, 8 mm deep, back
    0.5 mm clear in it; base stretchers 100 mm wide; shelves 1 mm clear of
    each side and 2 mm behind the front.

    Args:
        width: outside width.
        height: outside height (toe kick included).
        depth: side depth (front edge to back edge).
        kind: ``base`` / ``wall`` / ``tall``.
        material: carcass sheet (sets the thickness).
        back: ``groove``, ``rabbet`` or ``none``.
        back_material: back sheet.
        joinery: ``confirmat``, ``minifix`` or ``dado``.
        toe_kick: ``us`` (102 × 76 mm), ``eu`` (150 × 60 plinth) or ``none``.
        shelves: adjustable shelves (on pins).
        front: ``none``, ``doors`` or ``drawers``.
        doors: one or two doors.
        door_style: ``slab`` or ``shaker``.
        overlay: ``full``, ``half`` or ``inset`` hinges.
        drawers: number of equal drawers (``front="drawers"``).
        slide: ``ball-bearing`` or ``undermount``.
        drawer_joinery: ``dovetail`` or ``dado``.
        hardware: place screws / cams / pins / hinges / slides as parts.
        hinge_system: registered :class:`~.systems.HingeSystem` the doors
            and sides are drilled for (``generic``, or a vendor system
            such as ``blum-clip-top-blumotion-110``).
        runner_system: registered :class:`~.systems.RunnerSystem` for the
            drawers; empty = the generic system of ``slide``. A vendor
            system's kind overrides ``slide``.
        fixed_shelf: height (mm, from the carcass bottom edge) of a fixed
            shelf's underside; ``-1`` = automatic (tall: mid height on the
            32 mm grid, others: none), ``0`` = none. An appliance housing
            sets it to the top of its niche.
        doors_above_shelf: hang the doors / drawers only in the opening
            above the fixed shelf (the niche below stays open for an
            integrated appliance).
        blind: blind-corner width (mm) from the left side's inner face
            that the neighbouring run covers; the single door then hangs
            on the other side over the rest of the opening.
        blind_side: which side (``left`` = the grounded side at Y = 0)
            the blind section starts from.
        drilling_distance: hinge cup drilling distance C (mm), inside the
            hinge system's range; with the overlay it sets the gap
            between neighbouring fronts (gap = 2 × (side − overlay)).
    """

    GROOVE_SETBACK: ClassVar[float] = 18.0
    GROOVE_DEPTH: ClassVar[float] = 8.0
    STRETCHER: ClassVar[float] = 100.0
    SHELF_GAP: ClassVar[float] = 1.0
    REVEAL: ClassVar[float] = 2.0

    def __init__(
        self,
        width: Num(min=200, max=1200, step=1) = 600.0,
        height: Num(min=300, max=2600, step=1) = 876.0,
        depth: Num(min=250, max=800, step=1) = 580.0,
        kind: Literal["base", "wall", "tall"] = "base",
        material: OneOf[CARCASS_MATERIALS] = "18 mm birch ply",
        back: Back = "groove",
        back_material: OneOf[BACK_MATERIALS] = "6 mm ply",
        joinery: Joint = "confirmat",
        toe_kick: Literal["us", "eu", "none"] = "us",
        shelves: int = 1,
        front: Front = "doors",
        doors: int = 1,
        door_style: Literal["slab", "shaker"] = "slab",
        overlay: Literal["full", "half", "inset"] = "full",
        drawers: int = 3,
        slide: Literal["ball-bearing", "undermount"] = "ball-bearing",
        drawer_joinery: Literal["dovetail", "dado"] = "dado",
        hardware: bool = True,
        hinge_system: str = "generic",
        runner_system: str = "",
        fixed_shelf: float = -1.0,
        doors_above_shelf: bool = False,
        blind: float = 0.0,
        blind_side: Literal["left", "right"] = "left",
        drilling_distance: float = 5.0,
    ):
        super().__init__()
        if material not in CARCASS_MATERIALS:
            raise CarcassError(
                f"Unknown carcass material {material!r}: {list(CARCASS_MATERIALS)}"
            )
        if back_material not in BACK_MATERIALS:
            raise CarcassError(
                f"Unknown back material {back_material!r}: {list(BACK_MATERIALS)}"
            )
        if kind not in ("base", "wall", "tall"):
            raise CarcassError(f"Unknown carcass kind {kind!r}")
        if kind == "wall":
            toe_kick = "none"
        t_key, mat = CARCASS_MATERIALS[material]
        t = SHEET_THICKNESS[t_key]
        bt_key, bmat = BACK_MATERIALS[back_material]
        bt = SHEET_THICKNESS[bt_key]
        W, H, D = float(width), float(height), float(depth)
        Wi = W - 2 * t
        kick_h, kick_set = TOE_KICK.get(toe_kick, (0.0, 0.0))
        if Wi < 100:
            raise CarcassError(f"Carcass width {W:g} leaves {Wi:g} mm inside")
        if H - kick_h < 4 * t + 100:
            raise CarcassError(
                f"Carcass height {H:g} is too low for a {kick_h:g} mm kick"
            )
        if joinery == "minifix" and t < 16:
            raise CarcassError("Minifix 15 needs 16 mm+ panels")
        self.width, self.height, self.depth, self.kind = W, H, D, kind
        self.thickness, self.inside_width, self.material = t, Wi, material
        self.kick = (kick_h, kick_set)
        self.joinery, self.back_kind = joinery, back
        self.hinge_sys = _hinge_system(hinge_system)
        if runner_system:
            self.runner_sys = _runner_system(runner_system)
        else:
            self.runner_sys = _runner_system(
                "generic-undermount"
                if slide == "undermount"
                else "generic-ball-bearing"
            )
        m = CUT_MARGIN
        gs, gd = self.GROOVE_SETBACK, min(self.GROOVE_DEPTH, t / 2.0)
        bw = bt + 0.5

        # ---- panels ---------------------------------------------------------
        L = Panel(D, H, t_key, mat, "front")
        R = Panel(D, H, t_key, mat, "front")
        self.sides = [L, R]
        L.name, R.name = "side_left", "side_right"
        if back == "rabbet":
            x_bf = -D / 2.0 + bt  # front face of the back
            hz_depth = D - bw
        elif back == "groove":
            x_bf = -D / 2.0 + gs + bw
            hz_depth = D
        else:
            x_bf = -D / 2.0
            hz_depth = D
        shift = (D - hz_depth) / 2.0  # keep shortened panels flush at the front
        dado_d = t / 3.0
        hz_len = Wi + (2 * dado_d if joinery == "dado" else 0.0)
        bottom = Panel(hz_depth, hz_len, t_key, mat, "front")
        bottom.name = "bottom"
        self.bottom = bottom
        if kind == "base":
            self.top = None
            # Stretchers are always butted (two in one through dado would
            # share the slot): confirmat / Minifix, full inside width.
            self.stretchers = [Panel(self.STRETCHER, Wi, t_key, mat) for _ in range(2)]
            for s, n in zip(self.stretchers, ("stretcher_front", "stretcher_back")):
                s.name = n
        else:
            self.top = Panel(hz_depth, hz_len, t_key, mat, "front")
            self.top.name = "top"
            self.stretchers = []
        self.fixed_shelf = None
        want_fixed = (kind == "tall") if fixed_shelf < 0 else fixed_shelf > 0
        if want_fixed:
            self.fixed_shelf = Panel(hz_depth, hz_len, t_key, mat, "front")
            self.fixed_shelf.name = "fixed_shelf"
        self.kick_board = None
        if kick_h:
            # 0.5 mm short of the bottom: a dado slot is 0.2 mm wider than the
            # bottom, and the board must not claim the same wood.
            self.kick_board = Panel(kick_h - 0.5, Wi, t_key, mat)
            self.kick_board.name = "toe_kick"

        # ---- machining before joinery ----------------------------------------
        z_bot = kick_h + t / 2.0  # bottom panel centre height
        z_top = H - t / 2.0
        for side, inner in ((L, 1.0), (R, -1.0)):
            ylo, yhi = (
                (t / 2 - gd, t / 2 + m) if inner > 0 else (-t / 2 - m, -t / 2 + gd)
            )
            if back == "groove":
                box_cut(
                    side,
                    (-D / 2 + gs, ylo, kick_h),
                    (-D / 2 + gs + bw, yhi, H + m),
                    "back_groove",
                )
            elif back == "rabbet":
                box_cut(
                    side,
                    (-D / 2 - m, ylo, kick_h),
                    (-D / 2 + bw, yhi, H + m),
                    "back_rabbet",
                )
            if kick_h:
                box_cut(
                    side,
                    (D / 2 - kick_set, -t / 2 - m, -m),
                    (D / 2 + m, t / 2 + m, kick_h),
                    "toe_kick",
                )
        if back == "groove":
            # Horizontal panels: +Y up, +X front (joined end b on the left).
            for p, up in ((bottom, 1.0), (self.top, -1.0)):
                if p is None:
                    continue
                ylo, yhi = (
                    (t / 2 - gd, t / 2 + m) if up > 0 else (-t / 2 - m, -t / 2 + gd)
                )
                x0 = -hz_depth / 2 + gs - shift
                box_cut(p, (x0, ylo, -m), (x0 + bw, yhi, hz_len + m), "back_groove")

        # ---- line boring -----------------------------------------------------
        self.shelf_count = int(shelves)
        self.pin_holes: dict = {}
        open_lo = kick_h + t
        open_hi = (H - t) if kind != "base" else H - t
        rows = system32_rows(D, x_bf)
        z_lo = open_lo + 2 * SYSTEM32_PITCH
        z_hi = open_hi - 2 * SYSTEM32_PITCH
        if self.fixed_shelf is not None:
            if fixed_shelf > 0:
                z_fixed = float(fixed_shelf)
                if not open_lo < z_fixed < open_hi - t:
                    raise CarcassError(
                        f"fixed shelf at {z_fixed:g} mm is outside the carcass "
                        f"opening {open_lo:g}…{open_hi - t:g}"
                    )
            else:
                z_fixed = (
                    round((open_lo + (open_hi - open_lo) / 2.0) / SYSTEM32_PITCH)
                    * SYSTEM32_PITCH
                )
            self.fixed_shelf_z = z_fixed
        if z_hi > z_lo:
            for side, face in ((L, "py"), (R, "ny")):
                self.pin_holes[face] = line_bore(side, face, rows, z_lo, z_hi)
        self.rows = rows
        self.back_front = x_bf
        self.hole_heights = (
            []
            if z_hi <= z_lo
            else [
                z_lo + k * SYSTEM32_PITCH
                for k in range(int((z_hi - z_lo) // SYSTEM32_PITCH) + 1)
            ]
        )

        # ---- hardware drilling on the sides (before joinery: a part's
        # geometry is snapshotted when it is added to the assembly) -------
        self.opening = (kick_h + t, (H - t), Wi)
        self.blind = float(blind)
        if blind_side not in ("left", "right"):
            raise CarcassError("blind_side: left / right")
        self.blind_side = blind_side
        self.drilling_distance = float(drilling_distance)
        if self.blind:
            if front != "doors" or int(doors) != 1:
                raise CarcassError("a blind carcass takes one door")
            if not 0 < self.blind < Wi - 150.0:
                raise CarcassError(
                    f"blind {self.blind:g} mm leaves less than 150 mm of opening"
                )
        if doors_above_shelf:
            if self.fixed_shelf is None:
                raise CarcassError("doors_above_shelf needs a fixed shelf")
            self.opening = (self.fixed_shelf_z + t, H - t, Wi)
        self.side_holes: list[tuple[str, float, float, float]] = []
        self._plan = None
        if front == "doors":
            self._plan = self._plan_doors(int(doors), door_style, overlay)
        elif front == "drawers":
            self._plan = self._plan_drawers(int(drawers), overlay)
        elif front != "none":
            raise CarcassError(f"Unknown front {front!r}: none / doors / drawers")
        if hardware:
            self._drill_sides()

        # ---- joinery ---------------------------------------------------------
        j = Joinery()
        self.butts: list[Butt] = []

        def join(
            panel: Panel,
            z: float,
            across: float = 0.0,
            cross: bool = True,
            housed: bool = True,
        ) -> None:
            if joinery == "dado" and cross and housed:
                j.dado(
                    panel.end("b"),
                    L.face("py").at(z, from_="a"),
                    DadoSpec(depth=dado_d, across=across),
                )
                j.dado(
                    panel.end("a"),
                    R.face("ny").at(z, from_="a"),
                    DadoSpec(depth=dado_d, across=-across),
                )
                return
            fastener = joinery if joinery != "dado" else "confirmat"
            for end, side, face, sign in (("b", L, "py", 1.0), ("a", R, "ny", -1.0)):
                spec = ButtSpec(
                    cross=cross,
                    across=sign * across,
                    fastener=fastener,
                    pocket_face="py",
                )
                self.butts.append(
                    j.butt(panel.end(end), side.face(face).at(z, from_="a"), spec)
                )

        join(bottom, z_bot, shift)
        if self.top is not None:
            join(self.top, z_top, shift)
        for s, a in zip(
            self.stretchers, (D / 2 - self.STRETCHER / 2, x_bf + self.STRETCHER / 2)
        ):
            join(s, z_top, a, housed=False)
        if self.fixed_shelf is not None:
            join(self.fixed_shelf, z_fixed + t / 2.0, shift)
            self.hole_heights = [
                z for z in self.hole_heights if abs(z - z_fixed) > 2 * SYSTEM32_PITCH
            ]
        if self.kick_board is not None:
            # Upright between the sides, its face on the toe-kick line.
            join(
                self.kick_board,
                (kick_h - 0.5) / 2.0,
                D / 2 - kick_set - t / 2.0,
                cross=False,
            )
        j.build(ground=L, assembly=self)

        # ---- back ------------------------------------------------------------
        self.back = None
        if back != "none":
            depth_in = gd if back == "groove" else gd
            bw_panel = Wi + 2 * depth_in - 1.0
            z_lo_b = kick_h + (t - gd if back == "groove" else 0.0)
            if back == "groove":
                z_hi_b = (H - t + gd) if self.top is not None else H
            else:
                z_hi_b = H
            hb = z_hi_b - z_lo_b - 1.0
            self.back = Panel(bw_panel, hb, bt_key, bmat)
            self.back.name = "back"
            x_c = (-D / 2 + gs + bw / 2) if back == "groove" else (-D / 2 + bt / 2)
            seat = L.anchor("face_py").offset(
                [(z_lo_b + z_hi_b) / 2.0, x_c, -(depth_in - 0.5)], name="back_seat"
            )
            mate = self.back.anchor("face_nx").offset(
                [hb / 2.0, 0.0, 0.0], name="back_edge"
            )
            self.add_joint(RigidJoint(parent_anchor=seat, child_anchor=mate))

        # ---- adjustable shelves on pins ---------------------------------------
        self.shelves: list[Panel] = []
        self.pins: list[ShelfPin] = []
        if self.shelf_count and self.hole_heights:
            n_h = len(self.hole_heights)
            if self.shelf_count >= n_h:
                raise CarcassError(
                    f"{self.shelf_count} shelves do not fit {n_h} hole heights"
                )
            ks = sorted(
                {
                    round((i + 1) * (n_h - 1) / (self.shelf_count + 1))
                    for i in range(self.shelf_count)
                }
            )
            front_x = D / 2 - 2.0
            back_x = x_bf + 2.0
            sd = front_x - back_x
            sl = Wi - 2 * self.SHELF_GAP
            pin = ShelfPin()
            for k in ks:
                z_hole = self.hole_heights[k]
                shelf = Panel(sd, sl, t_key, mat, "front")
                shelf.name = f"shelf_{len(self.shelves) + 1}"
                z_c = z_hole + pin.support_radius + t / 2.0
                seat = (
                    L.anchor("face_py")
                    .offset(
                        [z_c, (front_x + back_x) / 2.0, self.SHELF_GAP],
                        name="shelf_seat",
                    )
                    .rotated(math.pi / 2.0, name="shelf_cross")
                )
                self.add_joint(
                    RigidJoint(parent_anchor=seat, child_anchor=shelf.anchor("end_b"))
                )
                self.shelves.append(shelf)
                if hardware:
                    for face in ("py", "ny"):
                        holes = self.pin_holes[face]
                        kk = int(round((z_hole - z_lo) / SYSTEM32_PITCH))
                        for r in range(len(rows)):
                            p = ShelfPin()
                            self.add_joint(
                                RigidJoint(
                                    parent_anchor=holes[(r, kk)],
                                    child_anchor=p.anchor("seat"),
                                )
                            )
                            self.pins.append(p)

        # ---- knock-down hardware ----------------------------------------------
        self.screws: list = []
        if hardware and joinery != "dado":
            for b in self.butts:
                if b.spec.fastener == "confirmat":
                    for s in b.fastener_seats():
                        screw = ConfirmatScrew(50)
                        self.add_joint(
                            RigidJoint(
                                parent_anchor=s, child_anchor=screw.anchor("head_seat")
                            )
                        )
                        self.screws.append(screw)
                elif b.spec.fastener == "minifix":
                    for i, s in enumerate(b.fastener_seats()):
                        cam = MinifixHousing()
                        seat = (
                            s
                            if b.end.which == "b"
                            else s.rotated(math.pi, name=f"mf_clock{i}")
                        )
                        self.add_joint(
                            RigidJoint(
                                parent_anchor=seat, child_anchor=cam.anchor("seat")
                            )
                        )
                        x, y = b.face_point(b.us[i])
                        hole = b.face.anchor().offset(
                            [x, y, 0.0], name=f"mf_bolt_seat{i}"
                        )
                        bolt = MinifixBolt(24)
                        self.add_joint(
                            RigidJoint(
                                parent_anchor=hole, child_anchor=bolt.anchor("seat")
                            )
                        )
                        self.screws += [cam, bolt]

        # ---- front -------------------------------------------------------------
        self.doors: list = []
        self.hinges: list = []
        self.plates: list = []
        self.drawers: list = []
        self.drawer_fronts: list = []
        self.slides: list = []
        if front == "doors":
            self._hang_doors(int(doors), door_style, overlay, hardware)
        elif front == "drawers":
            self._fit_drawers(int(drawers), drawer_joinery, overlay, hardware)

    # ------------------------------------------------------------------ doors
    def _front_anchor(self, z: float, y: float, inset: float, name: str):
        """Anchor on the carcass front plane at height ``z``, world Y ``y``,
        ``inset`` mm behind the front edges: +Z to the front, +X up (on
        the left side's front edge, whose local y is −Y)."""
        return self.sides[0].anchor("face_px").offset([z, -y, -inset], name=name)

    def _plan_doors(self, n: int, style: str, overlay: str) -> dict:
        """Door sizes, hinge heights and the side-panel plate holes, from
        the hinge system (pure numbers: nothing is placed yet)."""
        if n not in (1, 2):
            raise CarcassError("doors must be 1 or 2")
        hs = self.hinge_sys
        if hs.overlay_constant.get(overlay) != HINGE_OVERLAY_CONSTANT.get(overlay):
            raise HardwareSystemError(
                f"{hs.id}: the {overlay} arm crank differs from the modelled "
                "CupHinge; add a hinge part for it first"
            )
        C = self.drilling_distance
        fa = hs.overlay(overlay, C, 0.0)
        z0, z1, Wi = self.opening
        Wi = Wi - self.blind
        dw, dh = Wi + 2.0 * fa, (z1 - z0) + 2.0 * fa
        if n == 2:
            dw = (dw - self.REVEAL) / 2.0
        if dw <= 0 or dh <= 0:
            raise CarcassError(f"Opening {Wi:g} x {z1 - z0:g} too small")
        door_t = 18.0 if style == "slab" else 19.0
        count = hs.count(dh) if style == "slab" else None
        heights = hinge_positions(dh, count)
        z_c = (z0 + z1) / 2.0
        sides = [self._single_hinge_side()] if n == 1 else ["left", "right"]
        x_line = self.depth / 2.0 - (
            hs.plate_setback + (door_t + 1.5 if overlay == "inset" else 0.0)
        )
        for hinge_side in sides:
            face = "py" if hinge_side == "left" else "ny"
            for zh in heights:
                z_h = z_c - dh / 2.0 + zh
                for dz in hs.plate_holes:
                    self.side_holes.append(
                        (
                            face,
                            x_line,
                            z_h + dz,
                            hs.plate_hole_diameter,
                            hs.plate_hole_depth,
                        )
                    )
        return dict(
            n=n,
            style=style,
            overlay=overlay,
            C=C,
            fa=fa,
            dw=dw,
            dh=dh,
            door_t=door_t,
            count=count,
            x_line=x_line,
        )

    def _plan_drawers(self, n: int, overlay: str) -> dict:
        """Drawer bays, runner length and the runner fixing holes, from the
        runner system (pure numbers)."""
        if n < 1:
            raise CarcassError("drawers must be at least 1")
        rs = self.runner_sys
        z0, z1, Wi = self.opening
        fa = self.hinge_sys.overlay(overlay, self.drilling_distance)
        front_t = 18.0
        inset = front_t if overlay == "inset" else 0.0
        usable = self.depth / 2.0 - inset - self.back_front
        try:
            sl = rs.length_for(usable)
        except HardwareSystemError as e:
            raise CarcassError(str(e)) from None
        pitch = (z1 - z0) / n
        x_front = self.depth / 2.0 - inset
        bays = []
        for i in range(n):
            bay_lo = z0 + i * pitch
            box_h = max(min(pitch - 40.0, 250.0), 60.0)
            z_box = bay_lo + (15.0 if rs.kind == "ball-bearing" else 20.0)
            z_s = z_box + box_h / 2.0 if rs.kind == "ball-bearing" else z_box
            bays.append((z_box, box_h, z_s))
            for face in ("py", "ny"):
                for hx, hz in rs.fixing_holes(sl):
                    self.side_holes.append(
                        (face, x_front - hx, z_s + hz, rs.hole_diameter, rs.hole_depth)
                    )
        return dict(
            n=n, fa=fa, front_t=front_t, inset=inset, sl=sl, x_front=x_front, bays=bays
        )

    def _single_hinge_side(self) -> str:
        """A single door hangs on the left side, or on the side away from
        a blind section."""
        if self.blind and self.blind_side == "left":
            return "right"
        return "left"

    def _drill_sides(self) -> None:
        """Bore the hinge-plate / runner fixing holes the hardware system
        asks for into the side panels' inner faces."""
        L, R = self.sides
        for k, (face, x, z, d, depth) in enumerate(self.side_holes):
            side = L if face == "py" else R
            sign = 1.0 if face == "py" else -1.0
            a = side.anchor(f"face_{face}").offset(
                [z, sign * x, 0.0], name=f"hw_hole_{face}_{k}"
            )
            side.add_operation(Hole(anchor=a, radius=d / 2.0, depth=depth))

    def _hang_doors(self, n: int, style: str, overlay: str, hardware: bool) -> None:
        p = self._plan
        t = self.thickness
        z0, z1, Wi = self.opening
        C, fa, dw, dh = p["C"], p["fa"], p["dw"], p["dh"]
        door_t = p["door_t"]
        inset = door_t if overlay == "inset" else 0.0
        L, R = self.sides
        z_c = (z0 + z1) / 2.0
        shift = self.blind if self.blind_side == "left" else 0.0
        y_left = t / 2.0 + shift - fa  # world Y of the first leaf's left edge
        leaves = (
            [(self._single_hinge_side(), y_left)]
            if n == 1
            else [("left", y_left), ("right", y_left + dw + self.REVEAL)]
        )
        hs = self.hinge_sys
        for i, (hinge_side, y_edge) in enumerate(leaves):
            y_c = y_edge + dw / 2.0
            parent = self._front_anchor(z_c, y_c, inset, f"door{i}_seat")
            if style == "slab":
                door = SlabDoor(dw, dh, "18 mm", "mdf", hinge_side, p["count"], C)
                child = door.anchor("face_ny").offset(
                    [dh / 2.0, 0.0, 0.0], name=f"door{i}_back"
                )
            else:
                door = ShakerDoor(
                    dw, dh, door_t, hinge_side=hinge_side, drilling_distance=C
                )
                child = door.mount
            door.name = f"door_{i + 1}"
            self.add_joint(RigidJoint(parent_anchor=parent, child_anchor=child))
            self.doors.append(door)
            if not hardware:
                continue
            side, face, sign = (
                (L, "py", 1.0) if hinge_side == "left" else (R, "ny", -1.0)
            )
            x_line = p["x_line"]
            for k, bore in enumerate(door.bores):
                hinge = CupHinge(overlay)
                hinge.catalog_bom = hs.hinge_bom(overlay)
                self.add_joint(
                    RigidJoint(parent_anchor=bore, child_anchor=hinge.anchor("cup"))
                )
                z_h = z_c - dh / 2.0 + door.hinge_heights[k]
                plate = HingePlate(0.0)
                plate.catalog_bom = hs.plate_bom(0.0)
                pa = side.anchor(f"face_{face}").offset(
                    [z_h, sign * x_line, 0.0], name=f"plate{i}_{k}"
                )
                # Plate +X to the front: the face's local y is ±X of the side.
                pa = pa.rotated(sign * math.pi / 2.0, name=f"plate{i}_{k}_x")
                self.add_joint(
                    RigidJoint(parent_anchor=pa, child_anchor=plate.anchor("side"))
                )
                # The arm must land on the plate: a loop foundation checks, so
                # a wrong overlay / setback / crank raises instead of floating.
                self.add_connection(
                    Connection(
                        joint=RigidJoint(
                            parent_anchor=plate.anchor("seat"),
                            child_anchor=hinge.anchor("arm_seat"),
                        )
                    )
                )
                self.hinges.append(hinge)
                self.plates.append(plate)

    # ---------------------------------------------------------------- drawers
    def _fit_drawers(self, n: int, joinery: str, overlay: str, hardware: bool) -> None:
        p = self._plan
        rs = self.runner_sys
        slide = rs.kind
        t = self.thickness
        z0, z1, Wi = self.opening
        L, R = self.sides
        fa, inset = p["fa"], p["inset"]
        fronts_h = (z1 - z0) + 2 * fa
        fh = (fronts_h - (n - 1) * self.REVEAL) / n
        fw = Wi + 2 * fa
        side_t = min(15.0, rs.max_side)
        box_w = rs.box_width(Wi, side_t)
        sl = p["sl"]
        self.slide_length = sl
        x_front = p["x_front"]
        y_mid = t / 2.0 + Wi / 2.0
        for i in range(n):
            z_box, box_h, z_s = p["bays"][i]
            box = DrawerBox(box_w, sl, box_h, side_t, "6 mm", joinery)
            box.name = f"drawer_{i + 1}"
            # The box hangs from its mount: bottom edge of its front, centred.
            mount = (
                self.sides[0]
                .anchor("face_px")
                .offset([z_box, -y_mid, -inset], name=f"drawer{i}_seat")
            )
            mount = mount.rotated(math.pi, axis=[1.0, 0.0, 0.0], name=f"drawer{i}_in")
            self.add_joint(RigidJoint(parent_anchor=mount, child_anchor=box.mount))
            self.drawers.append(box)
            if hardware:
                for side, face, sign, hand in (
                    (L, "py", 1.0, "left"),
                    (R, "ny", -1.0, "right"),
                ):
                    if slide == "ball-bearing":
                        part = BallBearingSlide(sl)
                    else:
                        part = UndermountSlide(sl, hand)
                    line = rs.runner_bom(sl)
                    if hand == "right":  # a runner SKU is a pair: bill it once
                        part.catalog_bom = line
                    elif line is not None:
                        part.billed_with_pair = True
                    a = side.anchor(f"face_{face}").offset(
                        [z_s, sign * x_front, 0.0], name=f"slide{i}{face}"
                    )
                    # Slide +Z runs back: turn the anchor's x (up) onto -X.
                    a = a.rotated(-sign * math.pi / 2.0, name=f"slide{i}{face}_run")
                    self.add_joint(
                        RigidJoint(parent_anchor=a, child_anchor=part.anchor("cabinet"))
                    )
                    self.slides.append(part)
            front = DrawerFront(fw, fh, "18 mm", "mdf")
            front.name = f"drawer_front_{i + 1}"
            zf = z0 - fa + i * (fh + self.REVEAL) + fh / 2.0
            y_c = t / 2.0 - fa + fw / 2.0
            child = front.anchor("face_ny").offset(
                [fh / 2.0, 0.0, 0.0], name=f"dfront{i}_back"
            )
            self.add_joint(
                RigidJoint(
                    parent_anchor=self._front_anchor(zf, y_c, inset, f"dfront{i}"),
                    child_anchor=child,
                )
            )
            self.drawer_fronts.append(front)

    # ---------------------------------------------------------------- checks
    def __checks__(self):
        out = []
        span = self.inside_width
        if self.shelves and span > 800.0:
            out.append(
                issue(
                    "warning",
                    "woodworking.shelf_sag",
                    f"{span:g} mm shelf span in {self.thickness:g} mm board will sag "
                    "under books (Estimated limit 800 mm): add a fixed shelf or a divider",
                    fix="split the cabinet or use a thicker / edged shelf",
                )
            )
        if self.joinery == "dado" and "melamine" in self.material:
            out.append(
                issue(
                    "warning",
                    "woodworking.melamine_dado",
                    "dados in melamine chip out and glue poorly; use confirmat or Minifix",
                )
            )
        return out
