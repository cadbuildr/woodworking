"""Cabinet hardware: 35 mm cup hinges and plates, drawer slides, knock-down
fittings and shelf pins.

The parts carry the dimensions that decide how a cabinet is drilled and
sized: cup bore and boring pattern, overlay per hinge variant, slide height
and side space, connector bores. Datasheets are cited per class (keys refer
to :mod:`.standards`); values that are not on a datasheet are listed under
``Estimated:``. Brands are named only for compatibility.

Every part ships typed interfaces (foundation ``Interface`` types) on its
anchors and the matching :func:`mate_rule`, so ``assembly.connect(a, b)``
mates a hinge cup into a door bore, a hinge arm onto its mounting plate,
a shelf pin into a 5 mm hole, a confirmat head into its countersink.
"""

from __future__ import annotations

import math
from typing import ClassVar, Literal

from cadbuildr.foundation import (
    Axis,
    CompactPolygon,
    Extrusion,
    Hole,
    Lathe,
    Line,
    Part,
    Point,
    Sketch,
    anchor_plane,
    make_anchor,
)
from cadbuildr.foundation.interfaces import (
    Interface,
    PlaneFace,
    RodEnd,
    ScrewHead,
    mate_rule,
)
from cadbuildr.foundation.library import Num, OneOf, part

from .standards import (
    BALL_SLIDE_HEIGHT,
    BALL_SLIDE_SIDE_SPACE,
    CONFIRMAT,
    HINGE_CUP_DIAMETER,
    HINGE_DRILLING_DISTANCE,
    HINGE_OVERLAY_CONSTANT,
    HINGE_PLATE_HEIGHTS,
    HINGE_SCREW_OFFSET,
    HINGE_SCREW_SPACING,
    MINIFIX,
    SHELF_PIN_HOLE_DIAMETER,
    SYSTEM32_PITCH,
    UNDERMOUNT_BOTTOM_RECESS,
    UNDERMOUNT_LENGTHS,
)

STEEL = "#b8bcc2"
ZINC = "#9ea3a8"
BRASS = "#c8a74e"
PLASTIC = "#e6e6e1"


class HardwareError(ValueError):
    """A hardware part cannot be made with these inputs."""


# --------------------------------------------------------------------------- #
# Interfaces + mate rules
# --------------------------------------------------------------------------- #


class HingeCupBore(Interface):
    """A 35 mm hinge cup bore in a door (+Z out of the door's inside face,
    +X toward the hinged door edge)."""

    PARAMS = ("d",)
    ROLE = "female"


class HingeCup(Interface):
    """The cup of a concealed hinge (+Z into the cup, +X toward the arm)."""

    PARAMS = ("d",)
    ROLE = "male"


class HingePlateSeat(Interface):
    """Top of a hinge mounting plate's rib, where the arm clips on (+Z out
    of the plate, +X toward the cabinet front)."""

    PARAMS = ("system",)
    ROLE = "female"


class HingeArmSeat(Interface):
    """Underside of a hinge arm's channel (mates a ``HingePlateSeat``)."""

    PARAMS = ("system",)
    ROLE = "male"


class SlideMount(Interface):
    """Mounting face of a drawer-slide member (+Z out of the member)."""

    PARAMS = ("kind",)
    ROLE = "neutral"


@mate_rule(HingeCup, HingeCupBore, equal=["d"])
def _cup_in_bore(cup, bore, ctx):  # noqa: D401 - rule body
    return None


@mate_rule(HingeArmSeat, HingePlateSeat, equal=["system"])
def _arm_on_plate(arm, plate, ctx):
    return None


@mate_rule(SlideMount, PlaneFace)
def _slide_on_face(slide, face, ctx):
    return None


def _lathe(part: Part, points: list[tuple[float, float]]) -> None:
    """Revolve a closed (r, z) profile about the part's Z axis."""
    s = Sketch(part.xz())
    s.pencil.move_to(*points[0])
    for p in points[1:]:
        s.pencil.line_to(*p)
    shape = s.pencil.close()
    lo = min(z for _, z in points)
    hi = max(z for _, z in points)
    part.add_operation(Lathe(shape, Axis(Line(Point(s, 0, lo), Point(s, 0, hi)))))


def _prism(
    plane, coords: list[float], start: float, end: float, cut=False, bulges=None
):
    """Extrude a compact polygon (flat xy list) between two offsets."""
    sketch = Sketch(plane)
    shape = CompactPolygon(sketch=sketch, coords=coords, bulges=bulges)
    return Extrusion(shape, end, start, cut=cut)


def _rect(x0: float, y0: float, x1: float, y1: float) -> list[float]:
    return [x0, y0, x1, y0, x1, y1, x0, y1]


# --------------------------------------------------------------------------- #
# Shelf pin
# --------------------------------------------------------------------------- #


class CatalogBom:
    """Mixin: a hardware part placed for a vendor SKU carries that SKU's
    BOM line (``catalog_bom``, the :func:`cadbuildr.stdlib.catalogs.bom_for`
    mapping) and hands it to ``cadbuildr-bom`` through ``__bom__``. A
    part sold with another (the left runner of a runner pair) sets
    ``billed_with_pair`` and stays off the BOM."""

    catalog_bom = None
    billed_with_pair = False

    def __bom__(self):
        if self.billed_with_pair:
            return {"exclude": True}
        return dict(self.catalog_bom) if self.catalog_bom else None


@part(category="Hardware/Shelf supports", name="Shelf pin 5 mm")
class ShelfPin(Part):
    """A 5 mm shelf pin for 32 mm-system line boring [S32].

    Shank Ø 5 mm into the Ø 5 hole, a collar against the panel face, and a
    Ø 5 support the shelf rests on. Axis +Z; the ``seat`` anchor sits on
    the collar's back face (+Z of the anchor into the hole); the shelf
    bears on the support's top line, ``support_radius`` above the axis.

    Estimated: shank length 8 mm, collar Ø 7 × 1.5 mm, support length
    9 mm (typical plain steel pins).

    Args:
        finish: ``"zinc"`` or ``"brass"``.
    """

    SHANK: ClassVar[float] = 8.0
    COLLAR_D: ClassVar[float] = 7.0
    COLLAR_T: ClassVar[float] = 1.5
    SUPPORT: ClassVar[float] = 9.0

    def __init__(self, finish: Literal["zinc", "brass"] = "zinc"):
        super().__init__()
        r = SHELF_PIN_HOLE_DIAMETER / 2.0
        rc = self.COLLAR_D / 2.0
        s, c, u = self.SHANK, self.COLLAR_T, self.SUPPORT
        # z = 0 at the collar's back face; chamfered tips at both ends.
        _lathe(
            self,
            [
                (0.0, -s),
                (r - 0.4, -s),
                (r, -s + 0.4),
                (r, 0.0),
                (rc, 0.0),
                (rc, c),
                (r, c),
                (r, c + u - 0.5),
                (r - 0.5, c + u),
                (0.0, c + u),
            ],
        )
        self.diameter = SHELF_PIN_HOLE_DIAMETER
        self.support_radius = r
        self.support_from_face = c + u / 2.0
        seat = self.add_anchor(make_anchor("seat", (0.0, 0.0, 0.0), z_down=True))
        self.add_interface(RodEnd(d=SHELF_PIN_HOLE_DIAMETER), seat)
        self.paint(BRASS if finish == "brass" else ZINC)

    def volume_mm3(self) -> float:
        """Solid volume (mm³): shank + collar + support, chamfers included."""
        r = SHELF_PIN_HOLE_DIAMETER / 2.0
        rc = self.COLLAR_D / 2.0

        def cone(h, r1, r2):
            return math.pi * h / 3.0 * (r1 * r1 + r1 * r2 + r2 * r2)

        return (
            math.pi * r * r * (self.SHANK - 0.4)
            + cone(0.4, r - 0.4, r)
            + math.pi * rc * rc * self.COLLAR_T
            + math.pi * r * r * (self.SUPPORT - 0.5)
            + cone(0.5, r, r - 0.5)
        )


# --------------------------------------------------------------------------- #
# Confirmat screw
# --------------------------------------------------------------------------- #


@part(category="Hardware/Connectors", name="Confirmat screw 7x50")
class ConfirmatScrew(Part):
    """One-piece confirmat connector 7 × 50 mm (Häfele 264.4x compatible)
    [HAF-CONF]: thread Ø 7 for a Ø 5 hole in the panel edge, countersunk
    head, SW4 hex socket.

    The thread is cosmetic (annular rings between the core and major
    diameters at the thread pitch, not a helix). Tip at z = 0, head top at
    z = ``length``; ``head_seat`` (z down the shank) lands on the
    countersink, as stdlib screws do.

    Estimated: core Ø 4.5 mm, pitch 3 mm, smooth shank Ø 6.4 × 11 mm under
    the head, head Ø 10 mm (90° countersink), socket depth 3.5 mm.

    Args:
        length: overall length (50 is the carcass size; 40/60/70 exist).
    """

    CORE: ClassVar[float] = 4.5
    PITCH: ClassVar[float] = 3.0
    SHANK_D: ClassVar[float] = 6.4
    SHANK_L: ClassVar[float] = 11.0

    def __init__(self, length: OneOf[{"40": 40, "50": 50, "60": 60, "70": 70}] = 50):
        super().__init__()
        length = float(length)
        if length not in (40.0, 50.0, 60.0, 70.0):
            raise HardwareError(f"Confirmat length {length:g}: choose 40/50/60/70")
        d = CONFIRMAT["thread"]
        dk = CONFIRMAT["head"]
        k = (dk - self.SHANK_D) / 2.0  # 90° countersink height
        z_shank = length - k - self.SHANK_L
        pts: list[tuple[float, float]] = [(0.0, 0.0), (self.CORE / 2.0, 0.0)]
        z = 0.5
        while z + self.PITCH <= z_shank:
            pts += [(d / 2.0, z + self.PITCH / 2.0), (self.CORE / 2.0, z + self.PITCH)]
            z += self.PITCH
        pts += [
            (self.SHANK_D / 2.0, z_shank),
            (self.SHANK_D / 2.0, length - k),
            (dk / 2.0, length),
            (0.0, length),
        ]
        _lathe(self, pts)
        top = self.add_anchor(make_anchor("head_top", (0.0, 0.0, length)))
        hexagon = [
            v
            for i in range(6)
            for v in (
                CONFIRMAT["hex"] / math.sqrt(3.0) * math.cos(math.pi / 3.0 * i),
                CONFIRMAT["hex"] / math.sqrt(3.0) * math.sin(math.pi / 3.0 * i),
            )
        ]
        self.add_operation(_prism(anchor_plane(top), hexagon, -3.5, 0.0, cut=True))
        self.length = length
        self.body_radius = d / 2.0
        self.body_height = length
        self.head_radius = dk / 2.0
        self.head_height = k
        self.fastener_size = f"confirmat 7x{length:g}"
        head = self.add_anchor(
            make_anchor("head_seat", (0.0, 0.0, length), z_down=True)
        )
        self.add_anchor(make_anchor("tip", (0.0, 0.0, 0.0), z_down=True))
        self.add_interface(ScrewHead(size="confirmat 7", length=length), head)
        self.paint("#2b2b2b")


# --------------------------------------------------------------------------- #
# Minifix 15 cam + bolt
# --------------------------------------------------------------------------- #


@part(category="Hardware/Connectors", name="Minifix 15 cam housing")
class MinifixHousing(Part):
    """Cam housing Ø 15 mm for 16 mm+ panels (Häfele Minifix 15
    compatible) [HAF-MF15]: sits in a Ø 15 × 12.5 bore, top flush with the
    panel face; a window on +X takes the bolt head, which the cam pulls in.

    ``seat`` (top face centre, +Z down into the housing) lands on the bore
    entry; its +X points at the bolt (toward the panel edge).

    Estimated: housing height 12 mm, cavity Ø 11 × 9 mm, window 8 × 8 mm,
    drive slot 8 × 1.2 × 2 mm (cam-curve inside not modelled).
    """

    HEIGHT: ClassVar[float] = 12.0

    def __init__(self):
        super().__init__()
        r = MINIFIX["housing_diameter"] / 2.0
        h = self.HEIGHT
        self.add_operation(Extrusion(_circle(Sketch(self.xy()), r), h))
        # Cavity from the bottom for the cam curve and the bolt head.
        self.add_operation(
            Extrusion(_circle(Sketch(self.xy()), 5.5), 9.0, 0.0, cut=True)
        )
        # Window on +X for the bolt head, into the cavity.
        self.add_operation(
            _prism(self.yz(), _rect(-4.0, 0.5, 4.0, 8.5), 0.0, r + 0.5, cut=True)
        )
        top = self.add_anchor(make_anchor("top", (0.0, 0.0, h)))
        self.add_operation(
            _prism(anchor_plane(top), _rect(-4.0, -0.6, 4.0, 0.6), -2.0, 0.0, cut=True)
        )
        self.add_anchor(make_anchor("seat", (0.0, 0.0, h), z_down=True))
        self.paint(ZINC)


@part(category="Hardware/Connectors", name="Minifix bolt (screw-in)")
class MinifixBolt(Part):
    """Screw-in connecting bolt for the Minifix 15 housing at drilling
    distance B (24 or 34 mm) [HAF-MF15].

    Axis +Z from the side panel face (z = 0) into the joined panel's
    edge: thread in the side (z < 0), shank in the Ø 8 cross bore, a
    neck and a ball head centred at z = B inside the housing. ``seat``
    sits on the side face (+Z of the anchor into the side).

    Estimated: thread Ø 6 (core 4.5) × 11 mm, shank Ø 7, neck Ø 5,
    head Ø 7.2.

    Args:
        distance: drilling distance B.
    """

    def __init__(self, distance: Literal[24, 34] = 24):
        super().__init__()
        b = float(distance)
        if b not in (24.0, 34.0):
            raise HardwareError(f"Minifix drilling distance {b:g}: choose 24 or 34")
        thread = MINIFIX["bolt_screw_depth"]
        pts = [(0.0, -thread), (2.25, -thread)]
        z = -thread + 0.5
        while z + 1.5 <= -0.5:
            pts += [(3.0, z + 0.75), (2.25, z + 1.5)]
            z += 1.5
        pts += [
            (3.5, 0.0),
            (3.5, b - 5.0),
            (2.5, b - 3.6),
            (2.5, b - 2.2),
            (3.6, b - 1.2),
            (3.6, b + 1.2),
            (2.5, b + 2.4),
            (0.0, b + 2.4),
        ]
        _lathe(self, pts)
        self.distance = b
        self.add_anchor(make_anchor("seat", (0.0, 0.0, 0.0), z_down=True))
        self.paint(ZINC)


def _circle(sketch, r):
    from cadbuildr.foundation import Circle

    return Circle(sketch.origin, r)


# --------------------------------------------------------------------------- #
# Concealed cup hinge + mounting plate
# --------------------------------------------------------------------------- #

Overlay = Literal["full", "half", "inset"]

PLATE_RIB = 10.0  # mounting plate rib height above the side face (P = 0)


def hinge_overlay(
    overlay: str, drilling_distance: float = 5.0, plate: float = 0.0
) -> float:
    """Front overlay FA (mm) of a 110° cup hinge: ``FA = C + k − P`` with
    k = 11 (full overlay, straight arm), 1.5 (half overlay, 9.5 mm crank)
    or −7 (inset, 18 mm crank) — the [BLUM-CT] overlay tables. Negative
    values are the reveal of an inset door."""
    if overlay not in HINGE_OVERLAY_CONSTANT:
        raise HardwareError(f"Unknown overlay {overlay!r}: full / half / inset")
    lo, hi = HINGE_DRILLING_DISTANCE
    if not lo <= drilling_distance <= hi:
        raise HardwareError(
            f"Cup drilling distance C={drilling_distance:g} mm is outside the "
            f"hinge's {lo:g}…{hi:g} mm range"
        )
    if plate not in HINGE_PLATE_HEIGHTS:
        raise HardwareError(
            f"Mounting plate {plate:g} mm: choose {HINGE_PLATE_HEIGHTS}"
        )
    return drilling_distance + HINGE_OVERLAY_CONSTANT[overlay] - plate


def plate_setback(overlay: str, door_thickness: float = 18.0) -> float:
    """Mounting-plate screw line from the carcass front edge (mm): 37 mm,
    and for inset doors set back by the door thickness + 1.5 [BLUM-CT]."""
    from .standards import HINGE_INSET_PLATE_SETBACK_EXTRA, HINGE_PLATE_SETBACK

    if overlay == "inset":
        return HINGE_PLATE_SETBACK + door_thickness + HINGE_INSET_PLATE_SETBACK_EXTRA
    return HINGE_PLATE_SETBACK


@part(
    category="Hardware/Hinges",
    name="Cup hinge 35 mm (110°)",
    configurations={
        "Full overlay": dict(overlay="full"),
        "Half overlay": dict(overlay="half"),
        "Inset": dict(overlay="inset"),
    },
)
class CupHinge(CatalogBom, Part):
    """Concealed 110° hinge with a 35 mm cup (Blum CLIP top 110°
    compatible), modelled closed [BLUM-CT].

    Local frame: origin at the cup centre on the door's inside face, +Z
    away from the door (into the cabinet), +X toward the hinged door
    edge. The cup (hollow, open toward +Z) sits in the 13 mm bore; the
    flange with the 45/9.5 screw lugs lies on the door; the stamped arm
    (a U-channel, open toward the side panel) runs back to the mounting
    plate. Its crank follows the overlay: the arm seat lies at
    ``x = 17.5 − k − 10`` (k from :func:`hinge_overlay`), 37 mm back
    (38.5 inset) — so a door on these hinges overlays the side by
    ``C + k − P`` exactly as the overlay table says.

    Anchors / interfaces: ``cup`` (``HingeCup``), ``arm_seat``
    (``HingeArmSeat``).

    Estimated: cup depth 11.5 mm and wall 1 mm, flange 52 × 12 × 1.5 mm,
    arm channel 16 mm wide, 1.5 mm steel, plate rib 10 mm.

    Args:
        overlay: ``full`` (straight arm), ``half`` (9.5 mm crank) or
            ``inset`` (18 mm crank).
    """

    CUP_DEPTH: ClassVar[float] = 11.5
    WALL: ClassVar[float] = 1.0
    ARM_W: ClassVar[float] = 16.0
    STEEL_T: ClassVar[float] = 1.5

    def __init__(self, overlay: Overlay = "full"):
        super().__init__()
        if overlay not in HINGE_OVERLAY_CONSTANT:
            raise HardwareError(f"Unknown overlay {overlay!r}: full / half / inset")
        self.overlay = overlay
        k = HINGE_OVERLAY_CONSTANT[overlay]
        r = HINGE_CUP_DIAMETER / 2.0
        self.seat_x = r - k - PLATE_RIB
        self.seat_z = 37.0 + (1.5 if overlay == "inset" else 0.0)
        # Cup: a hollow cylinder hanging into the bore (z < 0), open at +Z.
        _lathe(
            self,
            [
                (0.0, -self.CUP_DEPTH),
                (r - 1.0, -self.CUP_DEPTH),
                (r, -self.CUP_DEPTH + 1.0),
                (r, 0.0),
                (r - self.WALL, 0.0),
                (r - self.WALL, -self.CUP_DEPTH + self.WALL),
                (0.0, -self.CUP_DEPTH + self.WALL),
            ],
        )
        # Flange on the door face along the 45/9.5 screw line (away from the edge).
        xs = -HINGE_SCREW_OFFSET
        face = self.add_anchor(make_anchor("flange_base", (0.0, 0.0, 0.0)))
        flange = [xs - 6.0, -26.0, xs + 6.0, -26.0, xs + 6.0, 26.0, xs - 6.0, 26.0]
        self.add_operation(_prism(anchor_plane(face), flange, 0.0, self.STEEL_T))
        lugs = self.add_anchor(make_anchor("lugs", (0.0, 0.0, self.STEEL_T)))
        for sy in (-1.0, 1.0):
            hole = lugs.offset(
                [xs, sy * HINGE_SCREW_SPACING / 2.0, 0.0], name=f"lug{int(sy)}"
            )
            self.add_operation(Hole(anchor=hole, radius=2.0, depth=self.STEEL_T + 0.5))
        # Arm: the side view (x, z) of a cranked strip, extruded across Y
        # (the xz sketch plane maps sketch (x, y) to hinge (X, Z)).
        x1 = self.seat_x
        z_end = self.seat_z + 22.0
        web = [
            -6.0,
            0.0,
            6.0,
            0.0,
            6.0,
            6.0,
            x1 + 1.0,
            18.0,
            x1 + 1.0,
            z_end,
            x1 - self.STEEL_T,
            z_end,
            x1 - self.STEEL_T,
            20.0,
            -6.0,
            8.0,
        ]
        w2 = self.ARM_W / 2.0
        self.add_operation(_prism(self.xz(), web, -w2, w2))
        # U-channel: hollow the strip beside the seat, leaving two 1.5 mm
        # flanges; the plate rib slides in from +X.
        chan = _rect(x1 - 0.01, 21.0, x1 + 1.5, z_end + 1.0)
        self.add_operation(
            _prism(self.xz(), chan, -(w2 - self.STEEL_T), w2 - self.STEEL_T, cut=True)
        )
        cup = self.add_anchor(make_anchor("cup", (0.0, 0.0, 0.0), z_down=True))
        self.add_interface(HingeCup(d=HINGE_CUP_DIAMETER), cup)
        # Arm seat: +Z of the anchor out of the channel floor (toward the
        # plate, -X of the hinge), anchor X toward the door (hinge -Z).
        seat = self.add_anchor(
            make_anchor(
                "arm_seat",
                (x1, 0.0, self.seat_z),
                z_axis=(1.0, 0.0, 0.0),
                x_axis=(0.0, 0.0, -1.0),
            )
        )
        self.add_interface(HingeArmSeat(system="clip 35"), seat)
        self.paint(STEEL)


@part(
    category="Hardware/Hinges",
    name="Hinge mounting plate",
    configurations={f"{p:g} mm": dict(height=p) for p in HINGE_PLATE_HEIGHTS},
)
class HingePlate(CatalogBom, Part):
    """Cruciform mounting plate for 35 mm cup hinges (Blum CLIP
    compatible) [BLUM-CT]: two wings screwed to the cabinet side on the
    37 mm line, 32 mm apart [S32], and a rib the hinge arm clips over.

    Local frame: origin on the side face at the screw line, +Z out of the
    side, +X toward the cabinet front, Y along the screw line (vertical).
    ``side`` lands on the side panel (``PlaneFace``); ``seat`` is the rib
    top at ``PLATE_RIB + height`` (``HingePlateSeat``).

    Estimated: wings 44 × 12 × 2 mm, rib 12 wide × 40 long, screw holes
    Ø 4.

    Args:
        height: plate distance P (0/3/6/9 mm): each mm reduces the door
            overlay by one.
    """

    def __init__(self, height: OneOf[{f"{p:g}": p for p in HINGE_PLATE_HEIGHTS}] = 0.0):
        super().__init__()
        height = float(height)
        if height not in HINGE_PLATE_HEIGHTS:
            raise HardwareError(
                f"Mounting plate {height:g} mm: choose {HINGE_PLATE_HEIGHTS}"
            )
        self.height = height
        top_z = PLATE_RIB + height
        base = self.add_anchor(make_anchor("base", (0.0, 0.0, 0.0)))
        half = SYSTEM32_PITCH / 2.0 + 6.0
        self.add_operation(
            _prism(anchor_plane(base), _rect(-6.0, -half, 6.0, half), 0.0, 2.0)
        )
        self.add_operation(
            _prism(anchor_plane(base), _rect(-30.0, -5.8, 10.0, 5.8), 0.0, top_z)
        )
        wing = self.add_anchor(make_anchor("wing_top", (0.0, 0.0, 2.0)))
        for sy in (-1.0, 1.0):
            hole = wing.offset(
                [0.0, sy * SYSTEM32_PITCH / 2.0, 0.0], name=f"plate_hole{int(sy)}"
            )
            self.add_operation(Hole(anchor=hole, radius=2.0, depth=2.5))
        side = self.add_anchor(make_anchor("side", (0.0, 0.0, 0.0), z_down=True))
        self.add_interface(PlaneFace(name="hinge plate base"), side)
        seat = self.add_anchor(make_anchor("seat", (0.0, 0.0, top_z)))
        self.add_interface(HingePlateSeat(system="clip 35"), seat)
        self.paint(STEEL)


# --------------------------------------------------------------------------- #
# Drawer slides
# --------------------------------------------------------------------------- #


@part(
    category="Hardware/Drawer slides",
    name="Ball-bearing drawer slide",
    configurations={f"{l:g} mm": dict(length=l) for l in (350.0, 450.0, 500.0, 550.0)},
)
class BallBearingSlide(CatalogBom, Part):
    """Side-mount full-extension ball-bearing slide (Accuride 3832E
    compatible) [ACC-3832], closed: 45.7 mm high, 12.7 mm from the cabinet
    side to the drawer side.

    Three nested steel channels (cabinet, intermediate and drawer members)
    run along +Z from the front (z = 0). The cabinet member's web lies on
    the cabinet side at x = 0 (``cabinet`` anchor, ``SlideMount``), the
    drawer member's web on the drawer side at x = 12.7 (``drawer``).
    Cabinet-member holes Ø 4.4 sit on the 32 mm system from 37 mm.

    Estimated: steel 1.0 mm, member heights 45.7 / 38 / 30 mm, flange
    depths; ball cages not modelled.

    Args:
        length: closed slide length (the standard 250…700 mm in 50 mm
            steps; any length a runner system lists is accepted).
    """

    def __init__(self, length: Num(min=200, max=900, step=1) = 450.0):
        super().__init__()
        length = float(length)
        if not 200.0 <= length <= 900.0:
            raise HardwareError(f"Slide length {length:g}: 200…900 mm")
        self.length = length
        h, s, t = BALL_SLIDE_HEIGHT, BALL_SLIDE_SIDE_SPACE, 1.0
        plane = self.xy()

        def channel(x_web: float, depth: float, height: float, sign: float):
            """C-channel: web at x_web, flanges running ``depth`` toward
            ``sign`` (+1: toward +X), lips turned back 2 mm."""
            hh = height / 2.0
            xw, xf = x_web, x_web + sign * depth
            lo, hi = sorted((xw, xw + sign * t))
            pts = [
                (xw, -hh),
                (xf, -hh),
                (xf, -hh + 2.0 + t),
                (xf - sign * t, -hh + 2.0 + t),
                (xf - sign * t, -hh + t),
                (xw + sign * t, -hh + t),
                (xw + sign * t, hh - t),
                (xf - sign * t, hh - t),
                (xf - sign * t, hh - 2.0 - t),
                (xf, hh - 2.0 - t),
                (xf, hh),
                (xw, hh),
            ]
            if sign < 0:
                pts = pts[::-1]
            return Extrusion(
                CompactPolygon(
                    sketch=Sketch(plane), coords=[v for p in pts for v in p]
                ),
                length,
            )

        self.add_operation(channel(0.0, 6.0, h, 1.0))
        self.add_operation(channel(4.5, 4.5, 38.0, 1.0))
        self.add_operation(channel(s, 3.5, 30.0, -1.0))
        web = self.add_anchor(
            make_anchor(
                "web_in", (t, 0.0, 0.0), z_axis=(1.0, 0.0, 0.0), x_axis=(0.0, 0.0, 1.0)
            )
        )
        z = 37.0
        while z <= length - 20.0:
            self.add_operation(
                Hole(
                    anchor=web.offset([z, 0.0, 0.0], name=f"slide_hole_{z:g}"),
                    radius=2.2,
                    depth=t + 0.5,
                )
            )
            z += SYSTEM32_PITCH * 4
        cab = self.add_anchor(
            make_anchor(
                "cabinet",
                (0.0, 0.0, 0.0),
                z_axis=(-1.0, 0.0, 0.0),
                x_axis=(0.0, 0.0, 1.0),
            )
        )
        self.add_interface(SlideMount(kind="ball-bearing cabinet"), cab)
        drw = self.add_anchor(
            make_anchor(
                "drawer", (s, 0.0, 0.0), z_axis=(1.0, 0.0, 0.0), x_axis=(0.0, 0.0, 1.0)
            )
        )
        self.add_interface(SlideMount(kind="ball-bearing drawer"), drw)
        self.paint(ZINC)


@part(
    category="Hardware/Drawer slides",
    name="Undermount drawer slide",
    configurations={f"{l:g} mm": dict(length=l) for l in UNDERMOUNT_LENGTHS},
)
class UndermountSlide(CatalogBom, Part):
    """Concealed undermount runner (Blum TANDEM 563H compatible)
    [BLUM-TAN], closed: the cabinet member is an angle screwed to the
    cabinet side, the drawer member a channel inside the 13 mm space
    under the drawer bottom; the drawer box is opening − 42 mm inside.

    Local frame like :class:`BallBearingSlide`: +Z along the runner from
    the front, x = 0 on the cabinet side; ``cabinet`` / ``drawer``
    anchors (``SlideMount``), the drawer anchor on the runner top at
    the drawer side's bottom edge (y = 0), 5 mm from the cabinet side.
    Runners are handed: the left one is the mirror image.

    Estimated: angle 30 × 30 × 1.5 mm, runner channel 24 wide.

    Args:
        length: nominal length (the drawer box length; the 9…21" generic
            lengths, or any length a runner system lists).
        hand: ``left`` or ``right`` cabinet side.
    """

    def __init__(
        self,
        length: Num(min=200, max=900, step=1) = 457.0,
        hand: Literal["left", "right"] = "right",
    ):
        super().__init__()
        length = float(length)
        if not 200.0 <= length <= 900.0:
            raise HardwareError(f"Undermount length {length:g}: 200…900 mm")
        if hand not in ("left", "right"):
            raise HardwareError("Undermount hand: left or right")
        self.length, self.hand = length, hand
        t = 1.5
        rec = UNDERMOUNT_BOTTOM_RECESS
        # Profiles in the right-hand convention (y up, y = 0 on the runner
        # top where the drawer side bears); a left runner is the mirror.
        y_foot = -(rec + 1.0)
        angle = [
            (0.0, y_foot - 16.0),
            (30.0, y_foot - 16.0),
            (30.0, y_foot - 16.0 + t),
            (t, y_foot - 16.0 + t),
            (t, y_foot + 14.0),
            (0.0, y_foot + 14.0),
        ]
        runner = [
            (5.0, y_foot - 16.0 + t),
            (6.5, y_foot - 16.0 + t),
            (6.5, -t),
            (27.5, -t),
            (27.5, y_foot - 16.0 + t),
            (29.0, y_foot - 16.0 + t),
            (29.0, 0.0),
            (5.0, 0.0),
        ]
        s = -1.0 if hand == "left" else 1.0
        for pts in (angle, runner):
            pts = [(x, s * y) for x, y in pts]
            if s < 0:
                pts = pts[::-1]
            self.add_operation(
                Extrusion(
                    CompactPolygon(
                        sketch=Sketch(self.xy()), coords=[v for q in pts for v in q]
                    ),
                    length,
                )
            )
        cab = self.add_anchor(
            make_anchor(
                "cabinet",
                (0.0, 0.0, 0.0),
                z_axis=(-1.0, 0.0, 0.0),
                x_axis=(0.0, 0.0, 1.0),
            )
        )
        self.add_interface(SlideMount(kind="undermount cabinet"), cab)
        drw = self.add_anchor(
            make_anchor(
                "drawer", (5.0, 0.0, 0.0), z_axis=(0.0, s, 0.0), x_axis=(0.0, 0.0, 1.0)
            )
        )
        self.add_interface(SlideMount(kind="undermount drawer"), drw)
        self.paint(ZINC)


def slide_clearance(kind: str, opening: float, side_thickness: float) -> float:
    """Outside drawer-box width for a cabinet ``opening`` (mm):
    ball-bearing: opening − 2 × 12.7 [ACC-3832]; undermount: inside width
    = opening − 42, so outside = opening − 42 + 2 × side [BLUM-TAN]."""
    from .standards import UNDERMOUNT_MAX_SIDE, UNDERMOUNT_WIDTH_DEDUCTION

    if kind == "ball-bearing":
        return opening - 2.0 * BALL_SLIDE_SIDE_SPACE
    if kind == "undermount":
        if side_thickness > UNDERMOUNT_MAX_SIDE:
            raise HardwareError(
                f"Undermount slides take drawer sides up to {UNDERMOUNT_MAX_SIDE:g} mm "
                f"(got {side_thickness:g})"
            )
        return opening - UNDERMOUNT_WIDTH_DEDUCTION + 2.0 * side_thickness
    raise HardwareError(f"Unknown slide kind {kind!r}: ball-bearing / undermount")


__all__ = [
    "BallBearingSlide",
    "CatalogBom",
    "ConfirmatScrew",
    "CupHinge",
    "HardwareError",
    "HingeArmSeat",
    "HingeCup",
    "HingeCupBore",
    "HingePlate",
    "HingePlateSeat",
    "MinifixBolt",
    "MinifixHousing",
    "ShelfPin",
    "SlideMount",
    "UndermountSlide",
    "hinge_overlay",
    "plate_setback",
    "slide_clearance",
]
