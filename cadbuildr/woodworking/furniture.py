"""Furniture assemblies: cabinets by kind, a bookcase, a desk, a dining
table and chair, and a bed frame sized from real mattresses.

All of them reuse the library's joinery: carcasses are 32 mm-system
:class:`~.carcass.Carcass` es; tables, the desk, the chair and the bed are
leg-and-rail frames whose rails are mortise-and-tenoned around a closed
loop through :class:`~.interfaces.Joinery` (the same construction as
:class:`~.projects.TableFrame`). Sizes come from :mod:`.standards`
([MATTRESS], [EN527], [NEUFERT], [CAB-US]).
"""

from __future__ import annotations

import math
from typing import ClassVar, Literal

from cadbuildr.foundation import Assembly, RigidJoint
from cadbuildr.foundation.checks import issue
from cadbuildr.foundation.library import Num, OneOf, assembly

from .beam import Beam
from .board import Board
from .carcass import Carcass
from .doors import box_cut
from .interfaces import Joinery
from .projects import OAK, PINE, WALNUT, TableFrame
from .specs import ButtSpec, TenonSpec
from .standards import (
    CARCASS_MATERIALS,
    DESK_HEIGHT,
    DESK_HEIGHT_TOL,
    DINING_SEAT_HEIGHT,
    DINING_TABLE_HEIGHT,
    MATTRESS_SIZES,
    PLACE_WIDTH,
    SEAT_TO_TABLE,
)


class FurnitureError(ValueError):
    """A furniture assembly cannot be built with these inputs."""


# --------------------------------------------------------------------------- #
# Cabinets by kind
# --------------------------------------------------------------------------- #


@assembly(
    category="Cabinetry/Cabinets",
    name="Base cabinet",
    configurations={
        'US 24" door base': dict(width=610, height=876, depth=610, toe_kick="us"),
        'US 18" drawer base': dict(
            width=457, height=876, depth=610, front="drawers", drawers=4
        ),
        "EU 600 base on plinth": dict(width=600, height=870, depth=560, toe_kick="eu"),
        "EU 800 two doors": dict(
            width=800, height=870, depth=560, toe_kick="eu", doors=2
        ),
    },
)
class BaseCabinet(Carcass):
    """A base (floor) cabinet: toe kick, top stretchers, doors or drawers.

    US sizes: 34-1/2" (876 mm) high with a 4" × 3" toe kick, 24" (610 mm)
    deep [CAB-US]; EU: 870 mm carcass on a 150 mm plinth line, 560 mm deep
    (Estimated: common European kitchen sizes for a 600 mm worktop).

    Args: see :class:`~.carcass.Carcass` (``kind`` is fixed to ``base``).
    """

    def __init__(
        self,
        width: Num(min=200, max=1200, step=1) = 610.0,
        height: Num(min=600, max=1000, step=1) = 876.0,
        depth: Num(min=300, max=700, step=1) = 610.0,
        material: OneOf[CARCASS_MATERIALS] = "18 mm birch ply",
        joinery: Literal["confirmat", "minifix", "dado"] = "confirmat",
        toe_kick: Literal["us", "eu", "none"] = "us",
        shelves: int = 1,
        front: Literal["none", "doors", "drawers"] = "doors",
        doors: int = 1,
        door_style: Literal["slab", "shaker"] = "slab",
        overlay: Literal["full", "half", "inset"] = "full",
        drawers: int = 3,
        slide: Literal["ball-bearing", "undermount"] = "ball-bearing",
        hardware: bool = True,
    ):
        super().__init__(
            width,
            height,
            depth,
            "base",
            material,
            "groove",
            "6 mm ply",
            joinery,
            toe_kick,
            shelves if front == "doors" else 0,
            front,
            doors,
            door_style,
            overlay,
            drawers,
            slide,
            "dado",
            hardware,
        )


@assembly(
    category="Cabinetry/Cabinets",
    name="Wall cabinet",
    configurations={
        'US 30" x 12"': dict(width=762, height=762, depth=305, doors=2),
        "EU 600 x 720": dict(width=600, height=720, depth=320),
        "EU 400 x 720 shaker": dict(
            width=400, height=720, depth=320, door_style="shaker"
        ),
    },
)
class WallCabinet(Carcass):
    """A wall (upper) cabinet: full top and bottom, no kick, doors.

    US: 12" (305 mm) deep [CAB-US]; EU 320 mm deep × 720 mm (Estimated:
    common European wall units).

    Args: see :class:`~.carcass.Carcass` (``kind`` is fixed to ``wall``).
    """

    def __init__(
        self,
        width: Num(min=200, max=1200, step=1) = 600.0,
        height: Num(min=300, max=1200, step=1) = 720.0,
        depth: Num(min=250, max=450, step=1) = 320.0,
        material: OneOf[CARCASS_MATERIALS] = "18 mm birch ply",
        joinery: Literal["confirmat", "minifix", "dado"] = "confirmat",
        shelves: int = 1,
        doors: int = 1,
        door_style: Literal["slab", "shaker"] = "slab",
        overlay: Literal["full", "half", "inset"] = "full",
        hardware: bool = True,
    ):
        super().__init__(
            width,
            height,
            depth,
            "wall",
            material,
            "groove",
            "6 mm ply",
            joinery,
            "none",
            shelves,
            "doors",
            doors,
            door_style,
            overlay,
            1,
            "ball-bearing",
            "dado",
            hardware,
        )


@assembly(
    category="Cabinetry/Cabinets",
    name="Tall cabinet",
    configurations={
        'US 84" pantry': dict(width=610, height=2134, depth=610),
        "EU 600 x 2100": dict(width=600, height=2100, depth=560, toe_kick="eu"),
    },
)
class TallCabinet(Carcass):
    """A tall (pantry / larder) cabinet: toe kick, full top, a fixed mid
    shelf for rigidity, adjustable shelves and a full-height door (four or
    five hinges from :func:`~.doors.hinge_count`).

    Args: see :class:`~.carcass.Carcass` (``kind`` is fixed to ``tall``).
    """

    def __init__(
        self,
        width: Num(min=300, max=1000, step=1) = 600.0,
        height: Num(min=1500, max=2600, step=1) = 2100.0,
        depth: Num(min=300, max=700, step=1) = 580.0,
        material: OneOf[CARCASS_MATERIALS] = "18 mm birch ply",
        joinery: Literal["confirmat", "minifix", "dado"] = "confirmat",
        toe_kick: Literal["us", "eu", "none"] = "us",
        shelves: int = 3,
        door_style: Literal["slab", "shaker"] = "slab",
        hardware: bool = True,
    ):
        super().__init__(
            width,
            height,
            depth,
            "tall",
            material,
            "groove",
            "6 mm ply",
            joinery,
            toe_kick,
            shelves,
            "doors",
            1,
            door_style,
            "full",
            1,
            "ball-bearing",
            "dado",
            hardware,
        )


@assembly(
    category="Furniture/Storage",
    name="Bookcase (32 mm system)",
    configurations={
        "Bookcase 800x2000x300": dict(width=800, height=2000, depth=300, shelves=4),
        "Low bookcase 800x900": dict(width=800, height=900, depth=300, shelves=1),
        "Melamine 600x1800": dict(
            width=600, height=1800, depth=280, material="16 mm melamine", shelves=4
        ),
    },
)
class Bookcase(Carcass):
    """An open bookcase on the 32 mm system: plinth, full top, a fixed
    mid shelf (tall cases), adjustable shelves on pins, a 6 mm back in a
    groove, no doors.

    Args:
        width: outside width (keep the shelf span under ~800 mm).
        height: outside height (plinth included).
        depth: side depth.
        shelves: adjustable shelves.
        material: carcass sheet.
        joinery: ``confirmat``, ``minifix`` or ``dado``.
    """

    def __init__(
        self,
        width: Num(min=300, max=1200, step=1) = 800.0,
        height: Num(min=600, max=2400, step=1) = 2000.0,
        depth: Num(min=200, max=450, step=1) = 300.0,
        shelves: int = 4,
        material: OneOf[CARCASS_MATERIALS] = "18 mm birch ply",
        joinery: Literal["confirmat", "minifix", "dado"] = "confirmat",
        hardware: bool = True,
    ):
        kind = "tall" if height >= 1500 else "wall"
        super().__init__(
            width,
            height,
            depth,
            kind,
            material,
            "groove",
            "6 mm ply",
            joinery,
            "us" if kind == "tall" else "none",
            shelves,
            "none",
            1,
            "slab",
            "full",
            1,
            "ball-bearing",
            "dado",
            hardware,
        )


# --------------------------------------------------------------------------- #
# Tables
# --------------------------------------------------------------------------- #


@assembly(
    category="Furniture/Tables",
    name="Desk",
    configurations={
        "Desk 1200x600": dict(length=1200, width=600),
        "Desk 1600x800": dict(length=1600, width=800),
        "Writing desk 1000x550": dict(length=1000, width=550, apron_height=70),
    },
)
class Desk(TableFrame):
    """A leg-and-apron desk at the EN 527-1 fixed height (740 mm, top
    included) [EN527]: the legs are the desk height minus the top, the
    aprons kept narrow for knee room, mortise-and-tenoned all round.

    ``__checks__`` reports a height outside 740 ± 20 mm and knee room
    under the aprons below 600 mm (Estimated: thigh clearance for an adult
    on a 450 mm seat).

    Args:
        length: desk length (outside of the legs).
        width: desk depth (outside of the legs).
        height: overall height, top included.
        leg: square leg section.
        apron_height: apron width (vertical).
        top_thickness: top thickness.
        overhang: top overhang on every side.
    """

    KNEE_ROOM: ClassVar[float] = 600.0

    def __init__(
        self,
        length: Num(min=600, max=2400, step=10) = 1200.0,
        width: Num(min=400, max=1000, step=10) = 600.0,
        height: Num(min=600, max=900, step=5) = DESK_HEIGHT,
        leg: Num(min=30, max=80, step=1) = 45.0,
        apron_height: Num(min=50, max=150, step=1) = 80.0,
        top_thickness: Num(min=18, max=40, step=1) = 25.0,
        overhang: Num(min=0, max=100, step=5) = 20.0,
    ):
        super().__init__(
            length,
            width,
            height - top_thickness,
            leg,
            apron_height,
            22.0,
            True,
            top_thickness,
            overhang,
        )
        self.overall_height = float(height)
        self.knee_room = float(height) - top_thickness - apron_height

    def __checks__(self):
        out = []
        if abs(self.overall_height - DESK_HEIGHT) > DESK_HEIGHT_TOL:
            out.append(
                issue(
                    "warning",
                    "furniture.desk_height",
                    f"desk height {self.overall_height:g} mm is outside EN 527-1's "
                    f"{DESK_HEIGHT:g} ± {DESK_HEIGHT_TOL:g} mm",
                )
            )
        if self.knee_room < self.KNEE_ROOM:
            out.append(
                issue(
                    "warning",
                    "furniture.knee_room",
                    f"{self.knee_room:g} mm under the aprons (< {self.KNEE_ROOM:g})",
                    fix="narrow the aprons",
                )
            )
        return out


@assembly(
    category="Furniture/Tables",
    name="Dining table",
    configurations={
        "4 seats 1200x800": dict(seats=4, width=800),
        "6 seats 1800x900": dict(seats=6),
        "8 seats 2400x1000": dict(seats=8, width=1000, leg=70, apron_height=110),
    },
)
class DiningTable(TableFrame):
    """A dining table sized by its seats: 600 mm of table edge per diner
    along both long sides, plus 300 mm at each end, 750 mm high with the
    top [NEUFERT]; legs and aprons mortise-and-tenoned around the loop.

    Args:
        seats: diners (even: half per long side).
        width: table width (outside of the legs).
        height: overall height, top included.
        leg: square leg section.
        apron_height: apron width.
        top_thickness: top thickness.
    """

    def __init__(
        self,
        seats: int = 6,
        width: Num(min=600, max=1200, step=10) = 900.0,
        height: Num(min=700, max=800, step=5) = DINING_TABLE_HEIGHT,
        leg: Num(min=40, max=100, step=1) = 60.0,
        apron_height: Num(min=60, max=150, step=1) = 100.0,
        top_thickness: Num(min=20, max=50, step=1) = 30.0,
    ):
        if seats < 2 or seats % 2:
            raise FurnitureError(f"DiningTable seats {seats}: an even number from 2")
        overhang = 30.0
        top_len = seats // 2 * PLACE_WIDTH
        length = top_len - 2 * overhang
        width = float(width) - 2 * overhang
        super().__init__(
            length,
            width,
            height - top_thickness,
            leg,
            apron_height,
            25.0,
            True,
            top_thickness,
            overhang,
        )
        self.seats = seats
        self.top_length = top_len
        self.overall_height = float(height)


@assembly(
    category="Furniture/Seating",
    name="Dining chair",
    configurations={
        "Dining chair": dict(),
        "Counter stool back": dict(seat_height=650, back_height=1050, table_height=920),
    },
)
class DiningChair(Assembly):
    """A frame chair: four legs (the rear two run up into the back),
    four seat rails, a crest rail and a lower back rail between the rear
    legs, and two side stretchers — all mortise and tenon, the seat rails
    closing a loop like :class:`~.projects.TableFrame`, the back rails and
    stretchers closing more loops on placed legs. A solid seat sits on
    the front legs and rails, notched round the rear legs.

    Seat height 450 mm [NEUFERT]; ``__checks__`` reports a seat that is
    not 270–320 mm below a table set with ``table_height``.

    Estimated: 38 mm legs, 70 mm seat rails, 450 × 430 mm seat, 900 mm
    back height, 18 mm seat.

    Args:
        seat_height: top of the seat above the floor.
        back_height: top of the rear legs.
        width: seat width (outside of the legs).
        depth: seat depth (outside of the legs).
        leg: square leg section.
        rail: seat rail width.
        seat_thickness: seat board.
        table_height: table the chair goes with (for the check).
    """

    def __init__(
        self,
        seat_height: Num(min=350, max=800, step=5) = DINING_SEAT_HEIGHT,
        back_height: Num(min=700, max=1200, step=5) = 900.0,
        width: Num(min=350, max=600, step=5) = 450.0,
        depth: Num(min=350, max=550, step=5) = 430.0,
        leg: Num(min=30, max=50, step=1) = 38.0,
        rail: Num(min=50, max=100, step=1) = 70.0,
        seat_thickness: Num(min=12, max=40, step=1) = 18.0,
        table_height: Num(min=600, max=1100, step=5) = DINING_TABLE_HEIGHT,
    ):
        super().__init__()
        if back_height <= seat_height + 200:
            raise FurnitureError(
                "DiningChair: back_height must clear the seat by 200 mm"
            )
        self.seat_height, self.back_height = float(seat_height), float(back_height)
        self.table_height = float(table_height)
        rail_t = 20.0
        front_h = seat_height - seat_thickness
        tenon_t = rail_t / 2.0
        tenon_len = min(leg / 2.0 - tenon_t / 2.0 - 1.0, 0.6 * leg)
        spec = TenonSpec(length=tenon_len, thickness=tenon_t, shoulder=6.0)
        # legs: 0 front-left, 1 front-right, 2 rear-right, 3 rear-left.
        self.legs = [
            Beam(leg, leg, h, color=WALNUT)
            for h in (front_h, front_h, back_height, back_height)
        ]
        span_x = width - 2 * leg + 2 * tenon_len
        span_y = depth - 2 * leg + 2 * tenon_len
        self.seat_rails = [
            Board(rail, rail_t, s, color=WALNUT)
            for s in (span_x, span_y, span_x, span_y)
        ]
        faces = (("px", "nx"), ("py", "ny"), ("nx", "px"), ("ny", "py"))
        at = front_h - rail / 2.0
        j = Joinery()
        for i, r in enumerate(self.seat_rails):
            leave, enter = faces[i]
            j.mortise_and_tenon(
                r.end("a"), self.legs[i].face(leave).at(at, from_="a"), spec
            )
            j.mortise_and_tenon(
                r.end("b"), self.legs[(i + 1) % 4].face(enter).at(at, from_="a"), spec
            )
        # Back: crest rail near the top, a lower back rail above the seat.
        self.back_rails = [Board(w, rail_t, span_x, color=WALNUT) for w in (80.0, 50.0)]
        for r, z in zip(self.back_rails, (back_height - 50.0, seat_height + 180.0)):
            j.mortise_and_tenon(
                r.end("a"), self.legs[2].face("nx").at(z, from_="a"), spec
            )
            j.mortise_and_tenon(
                r.end("b"), self.legs[3].face("px").at(z, from_="a"), spec
            )
        # Side stretchers 150 mm up (Estimated).
        self.stretchers = [Board(30.0, rail_t, span_y, color=WALNUT) for _ in range(2)]
        j.mortise_and_tenon(
            self.stretchers[0].end("a"),
            self.legs[1].face("py").at(150.0, from_="a"),
            spec,
        )
        j.mortise_and_tenon(
            self.stretchers[0].end("b"),
            self.legs[2].face("ny").at(150.0, from_="a"),
            spec,
        )
        j.mortise_and_tenon(
            self.stretchers[1].end("a"),
            self.legs[3].face("ny").at(150.0, from_="a"),
            spec,
        )
        j.mortise_and_tenon(
            self.stretchers[1].end("b"),
            self.legs[0].face("py").at(150.0, from_="a"),
            spec,
        )
        j.build(ground=self.legs[0], assembly=self)
        # Seat, notched round the rear legs (seat local X = world Y, Z = world X).
        self.seat = Board(depth, seat_thickness, width, color=OAK)
        m = 0.5
        for z0, z1 in ((-m, leg), (width - leg, width + m)):
            box_cut(
                self.seat,
                (depth / 2.0 - leg, -seat_thickness / 2.0 - m, z0),
                (depth / 2.0 + m, seat_thickness / 2.0 + m, z1),
                "leg_notch",
            )
        centre = (
            self.legs[0]
            .anchor("end_b")
            .offset([(width - leg) / 2.0, (depth - leg) / 2.0, 0.0], name="seat_centre")
        )
        under = self.seat.anchor("face_ny").offset(
            [width / 2.0, 0.0, 0.0], name="seat_under"
        )
        self.add_joint(RigidJoint(parent_anchor=centre, child_anchor=under))

    def __checks__(self):
        lo, hi = SEAT_TO_TABLE
        gap = self.table_height - self.seat_height
        if not lo <= gap <= hi:
            return [
                issue(
                    "warning",
                    "furniture.seat_table",
                    f"seat {self.seat_height:g} mm is {gap:g} mm below a "
                    f"{self.table_height:g} mm table (comfortable {lo:g}–{hi:g})",
                )
            ]
        return []


# --------------------------------------------------------------------------- #
# Bed frame
# --------------------------------------------------------------------------- #


@assembly(
    category="Furniture/Beds",
    name="Bed frame",
    configurations={name: dict(mattress=name) for name in MATTRESS_SIZES},
)
class BedFrame(Assembly):
    """A platform bed frame for a standard mattress [MATTRESS]: four
    posts (the head posts taller, with a head rail), side, head and foot
    rails mortise-and-tenoned around the loop, ledger strips on the side
    rails, slats across, and — over 1300 mm wide — a centre rail butted
    between the head and foot rails with a support leg.

    The opening is the mattress plus ``clearance`` (Estimated: 10 mm in
    width and length so the mattress drops in); slats 70 × 19 mm at most
    70 mm apart (Estimated: the usual limit for foam mattresses).

    Args:
        mattress: mattress size name.
        post: square post section.
        rail_height: side rail width (vertical).
        rail_thickness: rail thickness.
        rail_top: top of the side rails above the floor.
        headboard: head post height.
        clearance: opening oversize (mm, total).
    """

    SLAT_W: ClassVar[float] = 70.0
    SLAT_T: ClassVar[float] = 19.0
    MAX_GAP: ClassVar[float] = 70.0
    LEDGER: ClassVar[tuple] = (38.0, 19.0)

    def __init__(
        self,
        mattress: OneOf[MATTRESS_SIZES] = "Queen (US)",
        post: Num(min=50, max=120, step=1) = 70.0,
        rail_height: Num(min=100, max=250, step=1) = 150.0,
        rail_thickness: Num(min=19, max=45, step=1) = 28.0,
        rail_top: Num(min=200, max=600, step=5) = 350.0,
        headboard: Num(min=500, max=1500, step=10) = 1000.0,
        clearance: Num(min=0, max=40, step=1) = 10.0,
    ):
        super().__init__()
        if mattress not in MATTRESS_SIZES:
            raise FurnitureError(
                f"Unknown mattress {mattress!r}: {list(MATTRESS_SIZES)}"
            )
        mw, ml = MATTRESS_SIZES[mattress]
        self.mattress, self.mattress_size = mattress, (mw, ml)
        iw, il = mw + clearance, ml + clearance  # opening between rails
        self.opening = (iw, il)
        foot_h = rail_top + 50.0
        if headboard <= foot_h:
            raise FurnitureError(
                "BedFrame: headboard must be taller than the foot posts"
            )
        rt = float(rail_thickness)
        tenon_t = rt / 2.0
        tenon_len = min(post / 2.0 - tenon_t / 2.0 - 1.0, 0.6 * post)
        spec = TenonSpec(length=tenon_len, thickness=tenon_t, shoulder=10.0)
        # posts: 0 foot-left, 1 foot-right, 2 head-right, 3 head-left; X across, Y along.
        self.posts = [
            Beam(post, post, h, color=OAK)
            for h in (foot_h, foot_h, headboard, headboard)
        ]
        # Rails are centred on the posts; their inside faces bound the
        # opening, so the post centres sit ``opening + rail thickness`` apart.
        span_w = iw + rt - post + 2 * tenon_len
        span_l = il + rt - post + 2 * tenon_len
        self.rails = [
            Board(rail_height, rt, s, color=PINE)
            for s in (span_w, span_l, span_w, span_l)
        ]
        faces = (("px", "nx"), ("py", "ny"), ("nx", "px"), ("ny", "py"))
        at = rail_top - rail_height / 2.0
        j = Joinery()
        for i, r in enumerate(self.rails):
            leave, enter = faces[i]
            j.mortise_and_tenon(
                r.end("a"), self.posts[i].face(leave).at(at, from_="a"), spec
            )
            j.mortise_and_tenon(
                r.end("b"), self.posts[(i + 1) % 4].face(enter).at(at, from_="a"), spec
            )
        self.head_rail = Board(120.0, rt, span_w, color=PINE)
        j.mortise_and_tenon(
            self.head_rail.end("a"),
            self.posts[2].face("nx").at(headboard - 90.0, from_="a"),
            spec,
        )
        j.mortise_and_tenon(
            self.head_rail.end("b"),
            self.posts[3].face("px").at(headboard - 90.0, from_="a"),
            spec,
        )
        foot_rail, side_r, head_low, side_l = self.rails
        self.side_rails = [side_l, side_r]
        # Every rail's +Y faces out of the bed (the loop's fold), +X is up:
        # the inside faces are ``ny``, whose local y is down.
        led_h, led_t = self.LEDGER
        self.ledger_top = rail_top - rail_height + led_h
        self.centre_rail = None
        self.centre_leg = None
        if iw > 1300.0:
            cr_h = 90.0
            self.centre_rail = Beam(45.0, cr_h, il, color=PINE)
            drop = at - (self.ledger_top - cr_h / 2.0)
            # The head rail runs the other way round the loop: clock that
            # site 180° (which also turns its across axis over).
            for end, rail_, clock in (("a", foot_rail, 0.0), ("b", head_low, 180.0)):
                site = (
                    rail_.face("ny")
                    .at(float(rail_.length) / 2.0, from_="a")
                    .clocked(clock)
                )
                j.butt(
                    self.centre_rail.end(end),
                    site,
                    ButtSpec(cross=False, across=drop if not clock else -drop),
                )
        j.build(ground=self.posts[0], assembly=self)
        if self.centre_rail is not None:
            # A support leg under the middle of the centre rail (its -Y is up).
            leg_h = self.ledger_top - 90.0
            self.centre_leg = Beam(45.0, 45.0, leg_h, color=OAK)
            seat = self.centre_rail.anchor("face_py").offset(
                [il / 2.0, 0.0, 0.0], name="centre_leg_seat"
            )
            self.add_joint(
                RigidJoint(
                    parent_anchor=seat, child_anchor=self.centre_leg.anchor("end_b")
                )
            )
        # Ledger strips on the side rails' inside faces, along the bottom edge.
        self.ledgers = []
        for rail_ in (side_l, side_r):
            ledger = Board(led_h, led_t, il - 2.0, color=PINE)
            seat = rail_.anchor("face_ny").offset(
                [float(rail_.length) / 2.0, rail_height / 2.0 - led_h / 2.0, 0.0],
                name="ledger_seat",
            )
            mate = ledger.anchor("face_ny").offset(
                [float(ledger.length) / 2.0, 0.0, 0.0], name="ledger_back"
            )
            self.add_joint(RigidJoint(parent_anchor=seat, child_anchor=mate))
            self.ledgers.append(ledger)
        # Slats across, resting on the ledgers (and the centre rail), 2 mm
        # clear of each side rail.
        usable = il - 2.0
        n = max(2, math.ceil((usable + self.MAX_GAP) / (self.SLAT_W + self.MAX_GAP)))
        self.slat_gap = (usable - n * self.SLAT_W) / (n - 1)
        slat_len = iw - 4.0
        dz = (
            self.ledger_top + self.SLAT_T / 2.0 - at
        )  # slat centre above the rail centre
        self.slats = []
        x0 = (float(side_l.length) - usable) / 2.0
        for k in range(n):
            z = x0 + self.SLAT_W / 2.0 + k * (self.SLAT_W + self.slat_gap)
            slat = Board(self.SLAT_W, self.SLAT_T, slat_len, color=PINE)
            seat = side_l.anchor("face_ny").offset([z, -dz, 2.0], name=f"slat_seat{k}")
            self.add_joint(
                RigidJoint(parent_anchor=seat, child_anchor=slat.anchor("end_a"))
            )
            self.slats.append(slat)

    def __checks__(self):
        mw, ml = self.mattress_size
        iw, il = self.opening
        out = []
        if iw < mw or il < ml:
            out.append(
                issue(
                    "error",
                    "furniture.mattress_fit",
                    f"opening {iw:g} x {il:g} is smaller than the {self.mattress} mattress",
                )
            )
        if self.slat_gap > self.MAX_GAP + 1e-6:
            out.append(
                issue(
                    "warning",
                    "furniture.slat_gap",
                    f"slats {self.slat_gap:.0f} mm apart",
                )
            )
        return out
