"""Furniture and small projects as configurable library assemblies.

Each project is a ``@assembly`` built ONLY with joinery interfaces: no
coordinates, no ``translate``. Closed frames (four aprons between four
legs, shelves between two sides, mitered picture frames, finger-jointed
boxes) close their loops through :class:`~.interfaces.Joinery`, which
verifies the last joint lands where the geometry says it should.

Every project exposes its parts by role (``self.legs``, ``self.shelves``…)
and its cut list via :func:`~.cutlist.cut_list`.
"""

from __future__ import annotations

from typing import Optional

from cadbuildr.foundation import Assembly, RigidJoint
from cadbuildr.foundation.library import Num, assembly

from .beam import Beam
from .board import Board
from .interfaces import Joinery
from .specs import DadoSpec, FingerSpec, MiterSpec, TenonSpec

OAK = "#b98b54"
PINE = "#d9bc88"
WALNUT = "#7a5236"
MAPLE = "#e2c799"


@assembly(
    category="Projects/Tables",
    name="Table frame (legs + aprons)",
    configurations={
        "Dining table": dict(
            length=1600, width=850, height=750, leg=60, apron_height=100
        ),
        "Coffee table": dict(
            length=1100, width=600, height=450, leg=45, apron_height=80
        ),
        "Side table": dict(length=500, width=500, height=600, leg=40, apron_height=80),
        "Stool": dict(
            length=350,
            width=350,
            height=450,
            leg=38,
            apron_height=60,
            apron_thickness=20,
            top_thickness=28,
            overhang=15,
        ),
    },
)
class TableFrame(Assembly):
    """Four legs joined by four aprons with mortise & tenon joints, and an
    optional top resting on the legs.

    The aprons close a loop (leg → apron → leg … → first leg): the builder
    checks the fourth apron lands on the first leg. Tenons are kept short
    enough that the two mortises meeting in each leg never cross.

    Args:
        length: overall frame length along X (outside of the legs).
        width: overall frame width along Y (outside of the legs).
        height: leg height (the top sits on the legs).
        leg: square leg section.
        apron_height: apron board width (vertical).
        apron_thickness: apron board thickness.
        with_top: add a solid top on the legs.
        top_thickness: thickness of the top.
        overhang: how far the top overhangs the legs on every side.
    """

    def __init__(
        self,
        length: Num(min=200, max=3000, step=10) = 1200.0,
        width: Num(min=200, max=1500, step=10) = 700.0,
        height: Num(min=200, max=1100, step=10) = 740.0,
        leg: Num(min=25, max=120, step=1) = 50.0,
        apron_height: Num(min=30, max=200, step=1) = 90.0,
        apron_thickness: Num(min=12, max=40, step=1) = 22.0,
        with_top: bool = True,
        top_thickness: Num(min=12, max=60, step=1) = 25.0,
        overhang: Num(min=0, max=300, step=5) = 30.0,
    ):
        super().__init__()
        if apron_height >= height:
            raise ValueError(
                f"TableFrame: apron_height {apron_height:g} must be below the "
                f"leg height {height:g}"
            )
        if min(length, width) <= 2 * leg + 20:
            raise ValueError(
                f"TableFrame: {length:g} x {width:g} leaves no room for aprons "
                f"between {leg:g} mm legs"
            )
        # Mortises from two adjacent faces must not cross in the leg core:
        # stay 1 mm short of the other mortise's cheek.
        tenon_t = apron_thickness / 2.0
        tenon_len = min(leg / 2.0 - tenon_t / 2.0 - 1.0, 0.6 * leg)
        spec = TenonSpec(length=tenon_len, thickness=tenon_t, shoulder=6.0)

        self.legs = [Beam(leg, leg, height, color=OAK) for _ in range(4)]
        span_x = length - 2 * leg + 2 * tenon_len
        span_y = width - 2 * leg + 2 * tenon_len
        self.aprons = [
            Board(apron_height, apron_thickness, span, color=PINE)
            for span in (span_x, span_y, span_x, span_y)
        ]
        # Faces each apron leaves / enters, walking the legs counter-clockwise.
        faces = (("px", "nx"), ("py", "ny"), ("nx", "px"), ("ny", "py"))
        at = height - apron_height / 2.0
        j = Joinery()
        for i, apron in enumerate(self.aprons):
            leave, enter = faces[i]
            j.mortise_and_tenon(
                apron.end("a"), self.legs[i].face(leave).at(at, from_="a"), spec
            )
            j.mortise_and_tenon(
                apron.end("b"),
                self.legs[(i + 1) % 4].face(enter).at(at, from_="a"),
                spec,
            )
        j.build(ground=self.legs[0], assembly=self)

        self.top: Optional[Board] = None
        if with_top:
            top_w = width + 2 * overhang
            top_l = length + 2 * overhang
            self.top = Board(top_w, top_thickness, top_l, color=OAK)
            # The top's underside centre lands on the middle of the leg tops
            # (leg 0 is the grounded corner; the frame runs +X, +Y from it).
            centre = (
                self.legs[0]
                .anchor("end_b")
                .offset(
                    [(length - leg) / 2.0, (width - leg) / 2.0, 0.0], name="top_centre"
                )
            )
            seat = self.top.anchor("face_ny").offset(
                [top_l / 2.0, 0.0, 0.0], name="top_seat"
            )
            self.add_joint(RigidJoint(parent_anchor=centre, child_anchor=seat))


@assembly(
    category="Projects/Storage",
    name="Bookshelf (dadoed)",
    configurations={
        "Tall bookcase": dict(height=1800, width=800, depth=280, shelves=5),
        "Low bookcase": dict(height=900, width=800, depth=280, shelves=3),
        "Wall cubby": dict(height=600, width=400, depth=200, shelves=3),
    },
)
class Bookshelf(Assembly):
    """Two sides and evenly spaced shelves housed in dados.

    Every shelf is two dados (one per side); the first shelf places the
    right side, every other shelf closes a loop and is checked.

    Args:
        height: side height.
        width: overall width (outside of the sides).
        depth: side and shelf depth.
        shelves: number of shelves (bottom and top included).
        thickness: board thickness for sides and shelves.
        bottom: height of the bottom shelf's centre above the floor.
        top_gap: distance from the top shelf's centre to the top of the sides.
    """

    def __init__(
        self,
        height: Num(min=300, max=2400, step=10) = 1200.0,
        width: Num(min=200, max=1200, step=10) = 800.0,
        depth: Num(min=100, max=600, step=10) = 280.0,
        shelves: int = 4,
        thickness: Num(min=12, max=30, step=1) = 18.0,
        bottom: Num(min=20, max=200, step=5) = 60.0,
        top_gap: Num(min=10, max=200, step=5) = 30.0,
    ):
        super().__init__()
        if shelves < 2:
            raise ValueError("Bookshelf needs at least 2 shelves (bottom and top)")
        top = height - top_gap
        if top <= bottom + thickness:
            raise ValueError(
                f"Bookshelf: height {height:g} leaves no room between the bottom "
                f"shelf ({bottom:g}) and the top shelf ({top:g})"
            )
        spec = DadoSpec(depth=thickness / 3.0)
        self.sides = [Board(depth, thickness, height, color=MAPLE) for _ in range(2)]
        shelf_len = width - 2 * thickness + 2 * spec.depth
        self.shelves = [
            Board(depth, thickness, shelf_len, color=PINE) for _ in range(shelves)
        ]
        pitch = (top - bottom) / (shelves - 1)
        left, right = self.sides
        j = Joinery()
        for i, shelf in enumerate(self.shelves):
            at = bottom + i * pitch
            j.dado(shelf.end("a"), left.face("py").at(at, from_="a"), spec)
            j.dado(shelf.end("b"), right.face("ny").at(at, from_="a"), spec)
        j.build(ground=left, assembly=self)


@assembly(
    category="Projects/Frames & boxes",
    name="Picture frame (mitered)",
    configurations={
        "A4 photo": dict(outer_width=290, outer_height=380, moulding=40),
        "Poster 50x70": dict(outer_width=560, outer_height=760, moulding=30),
        "Mirror": dict(outer_width=600, outer_height=900, moulding=70, depth=25),
    },
)
class PictureFrame(Assembly):
    """Four moulding rails mitered at 45°; the fourth corner closes the loop.

    Args:
        outer_width: outside width (long point to long point).
        outer_height: outside height.
        moulding: visible face width of the rails.
        depth: rail depth (front to back).
    """

    def __init__(
        self,
        outer_width: Num(min=80, max=2000, step=5) = 400.0,
        outer_height: Num(min=80, max=2000, step=5) = 500.0,
        moulding: Num(min=10, max=150, step=1) = 40.0,
        depth: Num(min=8, max=60, step=1) = 20.0,
    ):
        super().__init__()
        if 2 * moulding >= min(outer_width, outer_height):
            raise ValueError(
                f"PictureFrame: {moulding:g} mm moulding leaves no opening in a "
                f"{outer_width:g} x {outer_height:g} frame"
            )
        # Beam(depth, moulding): the miter runs across the beam height, so
        # the moulding face lies in the frame plane.
        lengths = (outer_width, outer_height, outer_width, outer_height)
        self.rails = [Beam(depth, moulding, length, color=WALNUT) for length in lengths]
        j = Joinery()
        for p, q in zip(self.rails, self.rails[1:] + self.rails[:1]):
            j.miter(p.end("b").inside("ny"), q.end("a").inside("ny"), MiterSpec())
        j.build(ground=self.rails[0], assembly=self)


@assembly(
    category="Projects/Frames & boxes",
    name="Finger-jointed box",
    configurations={
        "Keepsake box": dict(length=250, width=160, height=90, thickness=10, fingers=5),
        "Toolbox": dict(length=600, width=250, height=200, thickness=18, fingers=7),
    },
)
class FingerJointBox(Assembly):
    """Four sides joined by box (finger) corners; the last corner closes the
    loop.

    Args:
        length: outside length.
        width: outside width.
        height: side height (finger width across).
        thickness: board thickness.
        fingers: finger count across the height (odd looks traditional).
    """

    def __init__(
        self,
        length: Num(min=60, max=1500, step=5) = 300.0,
        width: Num(min=60, max=1500, step=5) = 200.0,
        height: Num(min=20, max=600, step=5) = 120.0,
        thickness: Num(min=4, max=40, step=1) = 15.0,
        fingers: int = 5,
    ):
        super().__init__()
        if thickness * 2 >= min(length, width):
            raise ValueError("FingerJointBox: boards too thick for the box size")
        lengths = (length, width, length, width)
        colors = (MAPLE, WALNUT, MAPLE, WALNUT)
        self.sides = [
            Beam(height, thickness, l, color=c) for l, c in zip(lengths, colors)
        ]
        spec = FingerSpec(count=fingers)
        j = Joinery()
        for p, q in zip(self.sides, self.sides[1:] + self.sides[:1]):
            j.box_corner(p.end("b").inside("ny"), q.end("a").inside("ny"), spec)
        j.build(ground=self.sides[0], assembly=self)
