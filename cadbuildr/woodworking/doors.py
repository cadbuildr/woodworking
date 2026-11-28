"""Doors, drawer fronts, drawer boxes and face frames.

- :class:`SlabDoor` — a banded sheet-goods door bored for 35 mm cup hinges
  (cup Ø 35 × 13 mm, screw holes on the 45/9.5 pattern [BLUM-CT]);
- :class:`ShakerDoor` — two stiles and two rails with stub tenons in a
  cope-and-stick style groove, and a floating flat panel;
- :class:`DrawerFront` — a banded slab front;
- :class:`DrawerBox` — four sides with through dovetails or dados (the
  library's own joints) and a bottom in a groove recessed for undermount
  slides (13 mm [BLUM-TAN]);
- :class:`FaceFrame` — stiles and rails, pocket-screwed or mortised.

:func:`door_size` sizes a door from the opening and the hinge overlay
(``FA = C + k − P``, :func:`~.hardware.hinge_overlay`).

Coordinates follow the stock convention (``Board``: X across, Y thickness,
Z along). Doors are drilled on their ``ny`` (inside) face.
"""

from __future__ import annotations

import math
from typing import ClassVar, Literal, Optional

from cadbuildr.foundation import Assembly, Hole, RigidJoint
from cadbuildr.foundation.checks import issue
from cadbuildr.foundation.library import Num, OneOf, assembly, part

from .board import Board
from .cuts import CUT_MARGIN
from .geometry import sub_anchor, world_point
from .hardware import HingeCupBore, hinge_overlay
from .interfaces import Joinery
from .specs import ButtSpec, DadoSpec, DovetailSpec, TenonSpec
from .standards import (
    HINGE_CUP_BORE_DEPTH,
    HINGE_CUP_DIAMETER,
    HINGE_SCREW_OFFSET,
    HINGE_SCREW_SPACING,
    UNDERMOUNT_BOTTOM_RECESS,
)
from .stock import SHEET_THICKNESS, Panel

MAPLE = "#e2c799"
CHERRY = "#a0613a"
PAINT = "#e9e6dc"

HingeSide = Literal["left", "right", "none"]


class DoorError(ValueError):
    """A door, drawer or face frame cannot be built with these inputs."""


# --------------------------------------------------------------------------- #
# Shared cut helpers (part-local axis-aligned boxes)
# --------------------------------------------------------------------------- #


def box_cut(part, lo, hi, name: str = "box_cut") -> None:
    """Cut the axis-aligned box ``lo``..``hi`` (part-local mm) out of a
    part — grooves, rabbets and notches. Straight rectangular cuts are
    exact in foundation's extents estimate, so volumes stay checkable."""
    from cadbuildr.foundation import (
        Extrusion,
        Point,
        Rectangle,
        Sketch,
        anchor_plane,
        make_anchor,
    )

    (x0, y0, z0), (x1, y1, z1) = lo, hi
    if not (x1 > x0 and y1 > y0 and z1 > z0):
        raise DoorError(f"box_cut {name}: empty box {lo} .. {hi}")
    idx = len(getattr(part, "anchors", None) or [])
    a = part.add_anchor(make_anchor(f"{name}_{idx}", (0.0, 0.0, z0)))
    s = Sketch(anchor_plane(a))
    rect = Rectangle.from_center_and_sides(
        Point(s, (x0 + x1) / 2.0, (y0 + y1) / 2.0), x1 - x0, y1 - y0
    )
    part.add_operation(Extrusion(rect, z1 - z0, 0.0, cut=True))


def hinge_count(height: float) -> int:
    """Hinges per door by height (Estimated: 2 up to 900 mm, 3 to 1600,
    4 to 2000, 5 above — the usual hinge-maker guideline for 18–19 mm
    doors of normal weight)."""
    for limit, n in ((900.0, 2), (1600.0, 3), (2000.0, 4)):
        if height <= limit:
            return n
    return 5


def hinge_positions(
    height: float, count: Optional[int] = None, end: float = 100.0
) -> list[float]:
    """Cup centres along the door height: ``end`` mm from top and bottom
    (Estimated: 80–120 mm is usual), the rest evenly between."""
    n = count or hinge_count(height)
    if n < 2:
        raise DoorError("A hinged door needs at least two hinges")
    if height < 2 * end + HINGE_CUP_DIAMETER:
        raise DoorError(
            f"Door {height:g} mm is too short for hinges {end:g} mm from its ends"
        )
    return [end + i * (height - 2 * end) / (n - 1) for i in range(n)]


def bore_hinges(
    panel, edge: str, positions: list[float], drilling_distance: float
) -> list:
    """Drill 35 mm cup bores (13 mm deep) and the two Ø 2.5 screw pilots
    of the 45/9.5 pattern [BLUM-CT] into ``panel``'s ``ny`` face, the cup
    edge ``drilling_distance`` (C) from the hinged ``edge`` (``px`` /
    ``nx``). Returns the bore anchors (+Z out of the inside face, +X
    toward the hinged edge), each carrying a ``HingeCupBore``."""
    r = HINGE_CUP_DIAMETER / 2.0
    w, t = float(panel.width), float(panel.height)
    if HINGE_CUP_BORE_DEPTH >= t - 2.0:
        raise DoorError(f"A {t:g} mm door is too thin for a 13 mm cup bore")
    if w < drilling_distance + 2 * r + HINGE_SCREW_OFFSET + 5.0:
        raise DoorError(f"A {w:g} mm wide member is too narrow for a 35 mm cup")
    sign = 1.0 if edge == "px" else -1.0
    x_cup = sign * (w / 2.0 - drilling_distance - r)
    face = panel.anchor("face_ny")  # local x = +Z, local y = -X
    bores = []
    for i, z in enumerate(positions):
        a = face.offset([z, -x_cup, 0.0], name=f"hinge_cup{i}")
        # Turn the anchor so its +X points at the hinged edge.
        a = a.rotated(-sign * math.pi / 2.0, name=f"hinge_cup{i}_x")
        panel.add_operation(Hole(anchor=a, radius=r, depth=HINGE_CUP_BORE_DEPTH))
        for sy in (-1.0, 1.0):
            pilot = a.offset(
                [-HINGE_SCREW_OFFSET, sy * HINGE_SCREW_SPACING / 2.0, 0.0],
                name=f"hinge_pilot{i}{'ab'[sy > 0]}",
            )
            panel.add_operation(Hole(anchor=pilot, radius=1.25, depth=10.0))
        panel.add_interface(HingeCupBore(d=HINGE_CUP_DIAMETER), a)
        bores.append(a)
    return bores


def door_size(
    opening_width: float,
    opening_height: float,
    overlay: str = "full",
    drilling_distance: float = 5.0,
    plate: float = 0.0,
    doors: int = 1,
    gap: float = 2.0,
) -> tuple[float, float]:
    """Door (width, height) for a frameless opening and hinge overlay.

    Overlay doors cover the opening plus FA on every side (``FA = C + k −
    P``); inset doors are the opening minus their reveal ``−FA`` all round.
    A pair splits the width with ``gap`` between the leaves (Estimated:
    2 mm, the usual minimum for 19 mm doors at factory setting
    [BLUM-CT] minimum-gap table)."""
    fa = hinge_overlay(overlay, drilling_distance, plate)
    if doors not in (1, 2):
        raise DoorError("door_size: doors must be 1 or 2")
    w = opening_width + 2.0 * fa
    h = opening_height + 2.0 * fa
    if doors == 2:
        w = (w - gap) / 2.0
    if w <= 0 or h <= 0:
        raise DoorError(f"Opening {opening_width:g} x {opening_height:g} too small")
    return w, h


# --------------------------------------------------------------------------- #
# Slab door / drawer front
# --------------------------------------------------------------------------- #

_THICKNESS = {k: SHEET_THICKNESS[k] for k in ("16 mm", "18 mm", "19 mm", '3/4" ply')}


@part(
    category="Cabinetry/Doors",
    name="Slab door",
    configurations={
        "Base door 600x720": dict(width=596, height=716),
        "Wall door 400x720": dict(width=396, height=716, hinge_side="right"),
        "Tall door 600x2000": dict(width=596, height=1996),
    },
)
class SlabDoor(Panel):
    """A flat sheet-goods door, banded all round, bored for 35 mm cup
    hinges on its inside (``ny``) face [BLUM-CT].

    ``hinge_side`` is seen from the front (the ``py`` face): ``left`` bores
    along the ``px`` edge, ``right`` along ``nx``. ``bores``
    holds the cup anchors (``HingeCupBore``).

    Args:
        width: door width.
        height: door height (along +Z).
        thickness: sheet thickness (16/18/19 mm boards).
        material: sheet material.
        hinge_side: hinged edge, or ``none`` for a drawer front.
        hinges: hinge count (default from the height, :func:`hinge_count`).
        drilling_distance: C, cup edge to door edge (3–7 mm).
    """

    def __init__(
        self,
        width: Num(min=100, max=1200, step=1) = 596.0,
        height: Num(min=100, max=2600, step=1) = 716.0,
        thickness: OneOf[_THICKNESS] = "18 mm",
        material: Literal["birch plywood", "plywood", "mdf", "melamine"] = "mdf",
        hinge_side: HingeSide = "left",
        hinges: Optional[int] = None,
        drilling_distance: Num(min=3, max=7, step=0.5) = 5.0,
    ):
        super().__init__(width, height, thickness, material, "all")
        self.hinge_side = hinge_side
        self.drilling_distance = float(drilling_distance)
        hinge_overlay("full", self.drilling_distance)  # validates C
        self.bores = []
        self.hinge_heights: list[float] = []
        if hinge_side != "none":
            edge = "px" if hinge_side == "left" else "nx"
            self.hinge_heights = hinge_positions(float(height), hinges)
            self.bores = bore_hinges(
                self, edge, self.hinge_heights, self.drilling_distance
            )


@part(category="Cabinetry/Doors", name="Drawer front")
class DrawerFront(Panel):
    """A slab drawer front, banded all round (a :class:`SlabDoor` without
    hinges).

    Args:
        width: front width.
        height: front height (along +Z).
        thickness: sheet thickness.
        material: sheet material.
    """

    def __init__(
        self,
        width: Num(min=100, max=1200, step=1) = 596.0,
        height: Num(min=60, max=600, step=1) = 176.0,
        thickness: OneOf[_THICKNESS] = "18 mm",
        material: Literal["birch plywood", "plywood", "mdf", "melamine"] = "mdf",
    ):
        super().__init__(width, height, thickness, material, "all")


# --------------------------------------------------------------------------- #
# Shaker door
# --------------------------------------------------------------------------- #


@assembly(
    category="Cabinetry/Doors",
    name="Shaker door (rail & stile)",
    configurations={
        "Base door 596x716": dict(width=596, height=716),
        "Wall door 396x716": dict(width=396, height=716, hinge_side="right"),
        "Tall door 596x1996": dict(width=596, height=1996, mid_rail=True),
    },
)
class ShakerDoor(Assembly):
    """Frame-and-panel door: two stiles, two (or three) rails with stub
    tenons in the frame groove, and a flat panel floating in that groove.

    The stiles run full height; the rails' stub tenons fill the stiles'
    groove (cope-and-stick proportions: 6.5 × 9.5 mm groove for a 6 mm
    panel). The rails close the loop through :class:`~.interfaces.Joinery`.
    The hinged stile is bored for 35 mm cups like :class:`SlabDoor`.

    Estimated: groove 6.5 wide × 9.5 deep, panel gap 1.5 mm per side in
    the groove (seasonal movement), stub tenon = groove depth − 0.5.

    Args:
        width: overall door width.
        height: overall door height.
        thickness: frame thickness.
        stile: stile width.
        rail: rail width.
        panel: panel sheet thickness.
        hinge_side: hinged stile (``left``/``right``/``none``).
        drilling_distance: C for the cup bores.
        mid_rail: add a mid rail (tall doors).
    """

    GROOVE_W: ClassVar[float] = 6.5
    GROOVE_D: ClassVar[float] = 9.5
    PANEL_GAP: ClassVar[float] = 1.5

    def __init__(
        self,
        width: Num(min=200, max=1200, step=1) = 596.0,
        height: Num(min=250, max=2600, step=1) = 716.0,
        thickness: Num(min=18, max=25, step=0.5) = 19.0,
        stile: Num(min=45, max=120, step=1) = 57.0,
        rail: Num(min=45, max=150, step=1) = 57.0,
        panel: Literal["6 mm", "9 mm", '1/4" ply'] = "6 mm",
        hinge_side: HingeSide = "left",
        drilling_distance: Num(min=3, max=7, step=0.5) = 5.0,
        mid_rail: bool = False,
    ):
        super().__init__()
        gw, gd = self.GROOVE_W, self.GROOVE_D
        if width < 2 * stile + 60 or height < 2 * rail + 60:
            raise DoorError(
                f"ShakerDoor {width:g} x {height:g}: no panel left between "
                f"{stile:g} mm stiles and {rail:g} mm rails"
            )
        self.width, self.height, self.thickness = (
            float(width),
            float(height),
            float(thickness),
        )
        self.stile_width, self.rail_width = float(stile), float(rail)
        self.stiles = [Board(stile, thickness, height, color=CHERRY) for _ in range(2)]
        rail_len = width - 2 * stile + 2 * (gd - 0.5)
        n_rails = 3 if mid_rail else 2
        self.rails = [
            Board(rail, thickness, rail_len, color=CHERRY) for _ in range(n_rails)
        ]
        # Frame grooves (full length on the stiles: the stub tenons fill them).
        sl, sr = self.stiles
        m = CUT_MARGIN
        box_cut(
            sl,
            (stile / 2 - gd, -gw / 2, -m),
            (stile / 2 + m, gw / 2, height + m),
            "groove",
        )
        box_cut(
            sr,
            (-stile / 2 - m, -gw / 2, -m),
            (-stile / 2 + gd, gw / 2, height + m),
            "groove",
        )
        bottom, top = self.rails[0], self.rails[1]
        box_cut(
            bottom,
            (rail / 2 - gd, -gw / 2, -m),
            (rail / 2 + m, gw / 2, rail_len + m),
            "groove",
        )
        box_cut(
            top,
            (-rail / 2 - m, -gw / 2, -m),
            (-rail / 2 + gd, gw / 2, rail_len + m),
            "groove",
        )
        if mid_rail:
            for sign in (1.0, -1.0):
                lo_x, hi_x = (
                    (rail / 2 - gd, rail / 2 + m)
                    if sign > 0
                    else (-rail / 2 - m, -rail / 2 + gd)
                )
                box_cut(
                    self.rails[2],
                    (lo_x, -gw / 2, -m),
                    (hi_x, gw / 2, rail_len + m),
                    "groove",
                )
        self.hinge_side = hinge_side
        self.bores = []
        if hinge_side != "none":
            # Seen from the front (+Y), the rails run from ``sl`` toward the
            # viewer's LEFT: the left-hinged stile is ``sr`` (outer edge px).
            stile_b = sr if hinge_side == "left" else sl
            edge = "px" if hinge_side == "left" else "nx"
            self.hinge_heights = hinge_positions(float(height))
            self.bores = bore_hinges(
                stile_b, edge, self.hinge_heights, float(drilling_distance)
            )
        spec = TenonSpec(width=rail, thickness=gw - 0.2, length=gd - 0.5, fit=0.1)
        heights = [rail / 2.0, height - rail / 2.0] + (
            [height / 2.0] if mid_rail else []
        )
        j = Joinery()
        for r, z in zip(self.rails, heights):
            j.mortise_and_tenon(r.end("a"), sl.face("px").at(z, from_="a"), spec)
            j.mortise_and_tenon(r.end("b"), sr.face("nx").at(z, from_="a"), spec)
        j.build(ground=sl, assembly=self)
        # Floating panel(s), centred in the stile groove.
        gap = self.PANEL_GAP
        pw = width - 2 * stile + 2 * gd - 2 * gap
        bays = (
            [(rail, height - rail)]
            if not mid_rail
            else [
                (rail, height / 2 - rail / 2),
                (height / 2 + rail / 2, height - rail),
            ]
        )
        self.panels = []
        for lo, hi in bays:
            ph = hi - lo + 2 * gd - 2 * gap
            p = Panel(pw, ph, panel, "mdf")
            seat = sl.anchor("face_px").offset(
                [(lo + hi) / 2.0, 0.0, -(gd - gap)], name="panel_seat"
            )
            mate = p.anchor("face_nx").offset([ph / 2.0, 0.0, 0.0], name="panel_edge")
            self.add_joint(RigidJoint(parent_anchor=seat, child_anchor=mate))
            self.panels.append(p)
        # Mount anchor: the door's inside-face centre, +Z out of the back,
        # +X up — the same pose as a SlabDoor's ``face_ny`` centre.
        self.mount = sub_anchor(
            self,
            sl,
            (width / 2.0 - stile / 2.0, -thickness / 2.0, height / 2.0),
            (0.0, -1.0, 0.0),
            (0.0, 0.0, 1.0),
            "mount",
        )
        self.hinge_heights = getattr(self, "hinge_heights", [])

    def __checks__(self):
        out = []
        for p in self.panels:
            if p.material not in ("mdf", "plywood", "birch plywood"):
                out.append(
                    issue(
                        "warning",
                        "woodworking.panel_movement",
                        "a solid-wood panel moves across the grain; leave more than "
                        f"{self.PANEL_GAP:g} mm in the groove",
                    )
                )
        return out


# --------------------------------------------------------------------------- #
# Drawer box
# --------------------------------------------------------------------------- #


@assembly(
    category="Cabinetry/Drawers",
    name="Drawer box",
    configurations={
        "Dovetailed 500x450x150": dict(
            width=500, depth=450, height=150, joinery="dovetail"
        ),
        "Dadoed 500x450x120": dict(width=500, depth=450, height=120, joinery="dado"),
        "Deep pot drawer": dict(width=760, depth=500, height=250, joinery="dovetail"),
    },
)
class DrawerBox(Assembly):
    """A drawer box: two sides, a front and a back, a 6 mm bottom in a
    groove.

    ``joinery="dovetail"`` joins the corners with through dovetails, tails
    on the sides (:class:`~.interfaces.DovetailCorner`); ``"dado"`` houses
    the front and back in dados across the sides
    (:class:`~.interfaces.Dado`). The bottom groove sits ``bottom_recess``
    above the bottom edges — 13 mm leaves room for undermount runners
    [BLUM-TAN]. Box frame: +X up, the sides along Z.

    Estimated: groove 6.5 × 6 mm, front/back set 8 mm in from the side
    ends in the dado version, tails one per ~50 mm of height.

    Args:
        width: outside width.
        depth: outside depth (front to back).
        height: side height.
        side_thickness: stock for all four sides.
        bottom: bottom sheet thickness.
        joinery: ``dovetail`` or ``dado``.
        bottom_recess: groove's lower edge above the bottom of the sides.
    """

    GROOVE_W: ClassVar[float] = 6.5
    GROOVE_D: ClassVar[float] = 6.0
    DADO_INSET: ClassVar[float] = 8.0

    def __init__(
        self,
        width: Num(min=120, max=1200, step=1) = 500.0,
        depth: Num(min=150, max=800, step=1) = 450.0,
        height: Num(min=50, max=400, step=1) = 150.0,
        side_thickness: Num(min=10, max=20, step=0.5) = 15.0,
        bottom: Literal["6 mm", '1/4" ply', "9 mm"] = "6 mm",
        joinery: Literal["dovetail", "dado"] = "dovetail",
        bottom_recess: Num(min=6, max=30, step=0.5) = UNDERMOUNT_BOTTOM_RECESS,
    ):
        super().__init__()
        t = float(side_thickness)
        h = float(height)
        gw, gd = self.GROOVE_W, self.GROOVE_D
        if gd >= t - 4.0:
            raise DoorError(
                f"DrawerBox: {t:g} mm sides are too thin for a {gd:g} mm groove"
            )
        if bottom_recess + gw >= h - 20.0:
            raise DoorError(
                f"DrawerBox: {h:g} mm sides leave no room above the bottom groove"
            )
        if joinery not in ("dovetail", "dado"):
            raise DoorError(f"DrawerBox joinery {joinery!r}: dovetail or dado")
        self.width, self.depth, self.height = float(width), float(depth), h
        self.side_thickness, self.joinery = t, joinery
        m = CUT_MARGIN
        j = Joinery()
        if joinery == "dovetail":
            lengths = (depth, width, depth, width)
            self.sides_all = [Board(h, t, length, color=MAPLE) for length in lengths]
            count = max(2, round(h / 50.0))
            for i, (p, q) in enumerate(
                zip(self.sides_all, self.sides_all[1:] + self.sides_all[:1])
            ):
                tails = "a" if i % 2 == 0 else "b"  # tails on the sides
                j.dovetail(
                    p.end("b").inside("ny"),
                    q.end("a").inside("ny"),
                    DovetailSpec(count=count, tails=tails),
                )
            inner_w, inner_d = width - 2 * t, depth - 2 * t
            ground = self.sides_all[0]
        else:
            dd = t / 2.0
            spec = DadoSpec(depth=dd)
            span = width - 2 * t + 2 * dd
            sides = [Board(h, t, depth, color=MAPLE) for _ in range(2)]
            front, back = Board(h, t, span, color=MAPLE), Board(h, t, span, color=MAPLE)
            self.sides_all = [sides[0], front, sides[1], back]
            at_f = t / 2.0 + self.DADO_INSET
            sl, sr = sides
            j.dado(front.end("b"), sl.face("py").at(at_f, from_="b"), spec)
            j.dado(front.end("a"), sr.face("ny").at(at_f, from_="b"), spec)
            j.dado(back.end("b"), sl.face("py").at(at_f, from_="a"), spec)
            j.dado(back.end("a"), sr.face("ny").at(at_f, from_="a"), spec)
            inner_w = width - 2 * t
            inner_d = depth - 2 * (self.DADO_INSET + t)
            ground = sl
        j.build(ground=ground, assembly=self)
        self.sides = [self.sides_all[0], self.sides_all[2]]
        self.front, self.back = self.sides_all[1], self.sides_all[3]
        # Bottom groove on every inside face, ``bottom_recess`` above the
        # bottom edge (local -X: every member's +X is the box's up). Which
        # broad face is inside follows from where the member was placed.
        x0 = -h / 2.0 + bottom_recess
        centre = self._centre()
        for b in self.sides_all:
            sign = self._inside_sign(b, centre)
            ylo, yhi = (
                (-t / 2 - m, -t / 2 + gd) if sign < 0 else (t / 2 - gd, t / 2 + m)
            )
            box_cut(
                b, (x0, ylo, -m), (x0 + gw, yhi, float(b.length) + m), "bottom_groove"
            )
        # Bottom, seated in the left side's groove.
        self.bottom = Panel(
            inner_w + 2 * gd - 1.0, inner_d + 2 * gd - 1.0, bottom, "plywood"
        )
        left = self.sides_all[0]
        face = "ny" if self._inside_sign(left, centre) < 0 else "py"
        y_local = -(x0 + gw / 2.0) if face == "ny" else (x0 + gw / 2.0)
        seat = left.anchor(f"face_{face}").offset(
            [float(left.length) / 2.0, y_local, -(gd - 0.5)], name="bottom_seat"
        )
        mate = self.bottom.anchor("face_nx").offset(
            [float(self.bottom.length) / 2.0, 0.0, 0.0], name="bottom_edge"
        )
        self.add_joint(RigidJoint(parent_anchor=seat, child_anchor=mate))
        self.bottom_recess = float(bottom_recess)
        # Mount anchor: bottom edge of the box front, centred, +Z out of the
        # front, +X up (the box's front plane is the sides' front ends).
        right = self.sides_all[2]
        y_mid = (
            world_point(self, left, (0, 0, 0))[1]
            + world_point(self, right, (0, 0, 0))[1]
        ) / 2.0
        self.mount = sub_anchor(
            self,
            left,
            (-h / 2.0, y_mid, float(left.length)),
            (0.0, 0.0, 1.0),
            (1.0, 0.0, 0.0),
            "mount",
        )

    def _centre(self):
        import numpy as np

        pts = [
            world_point(self, b, (0.0, 0.0, float(b.length) / 2.0))
            for b in self.sides_all
        ]
        return np.mean(pts, axis=0)

    def _inside_sign(self, board, centre) -> float:
        """+1 when the member's +Y face looks into the box, else -1."""
        import numpy as np

        mid = world_point(self, board, (0.0, 0.0, float(board.length) / 2.0))
        up = world_point(self, board, (0.0, 1.0, float(board.length) / 2.0)) - mid
        return 1.0 if float(np.dot(up, centre - mid)) > 0 else -1.0

    def __checks__(self):
        out = []
        if self.bottom_recess < UNDERMOUNT_BOTTOM_RECESS:
            out.append(
                issue(
                    "info",
                    "woodworking.drawer_recess",
                    f"bottom recess {self.bottom_recess:g} mm: undermount runners "
                    f"need {UNDERMOUNT_BOTTOM_RECESS:g} mm under the bottom",
                )
            )
        if self.side_thickness > 16.0:
            out.append(
                issue(
                    "info",
                    "woodworking.drawer_sides",
                    f"{self.side_thickness:g} mm sides: undermount runners take 16 mm at most",
                )
            )
        return out


# --------------------------------------------------------------------------- #
# Face frame
# --------------------------------------------------------------------------- #


@assembly(
    category="Cabinetry/Face frames",
    name="Face frame",
    configurations={
        "Base 600x720": dict(width=600, height=720, mid_rails=()),
        "Base, drawer over door": dict(width=600, height=720, mid_rails=(560,)),
        "Wall 760x760": dict(width=760, height=760, joinery="mortise"),
    },
)
class FaceFrame(Assembly):
    """A face frame: full-height stiles and rails between them, butted and
    pocket-screwed from the back (``joinery="pocket"``) or mortised
    (``"mortise"``). Mid rails divide drawer and door openings.

    Estimated: stiles and rails 38 mm (1-1/2") wide, 19 mm thick —
    the usual North-American face-frame stock; bottom rail as wide as
    the others.

    Args:
        width: outside width.
        height: outside height.
        stile: stile width.
        rail: rail width.
        thickness: stock thickness.
        mid_rails: heights (mm from the bottom) of mid-rail centres.
        joinery: ``pocket`` or ``mortise``.
    """

    def __init__(
        self,
        width: Num(min=150, max=2400, step=1) = 600.0,
        height: Num(min=150, max=2400, step=1) = 720.0,
        stile: Num(min=25, max=100, step=1) = 38.0,
        rail: Num(min=25, max=150, step=1) = 38.0,
        thickness: Num(min=16, max=25, step=0.5) = 19.0,
        mid_rails: tuple = (),
        joinery: Literal["pocket", "mortise"] = "pocket",
    ):
        super().__init__()
        if width <= 2 * stile + 50 or height <= 2 * rail + 50:
            raise DoorError(f"FaceFrame {width:g} x {height:g}: no opening left")
        for z in mid_rails:
            if not 2 * rail < z < height - 2 * rail:
                raise DoorError(
                    f"FaceFrame: mid rail at {z:g} mm collides with an end rail"
                )
        self.width, self.height, self.joinery = float(width), float(height), joinery
        self.stiles = [Board(stile, thickness, height, color=MAPLE) for _ in range(2)]
        heights = [rail / 2.0, height - rail / 2.0, *[float(z) for z in mid_rails]]
        if joinery == "mortise":
            tenon = min(25.0, stile * 0.6)
            span = width - 2 * stile + 2 * tenon
        else:
            span = width - 2 * stile
        self.rails = [Board(rail, thickness, span, color=MAPLE) for _ in heights]
        sl, sr = self.stiles
        j = Joinery()
        for r, z in zip(self.rails, heights):
            if joinery == "mortise":
                spec = TenonSpec(thickness=thickness / 3.0, length=tenon, shoulder=6.0)
                j.mortise_and_tenon(r.end("a"), sl.face("px").at(z, from_="a"), spec)
                j.mortise_and_tenon(r.end("b"), sr.face("nx").at(z, from_="a"), spec)
            else:
                # Rails join end a on the left stile, so their +Y faces the
                # back of the frame: the pockets go in py.
                spec = ButtSpec(
                    cross=False, fastener="pocket", count=2, pocket_face="py"
                )
                j.butt(r.end("a"), sl.face("px").at(z, from_="a"), spec)
                j.butt(r.end("b"), sr.face("nx").at(z, from_="a"), spec)
        j.build(ground=sl, assembly=self)


__all__ = [
    "DoorError",
    "DrawerBox",
    "DrawerFront",
    "FaceFrame",
    "ShakerDoor",
    "SlabDoor",
    "bore_hinges",
    "box_cut",
    "door_size",
    "hinge_count",
    "hinge_positions",
]
