"""Declarative joinery interfaces with validation.

The old one-liners guessed which end, which direction, and never looked at
each other. Here an interface is a value object over explicit
:mod:`~.sites`, and a :class:`Joinery` builder applies them in phases::

    j = Joinery()
    j.box_corner(a.end("b").inside("ny"), b.end("a").inside("ny"), FingerSpec(6))
    ...
    assembly = j.build(ground=a)

``build()`` then:

1. checks site bookkeeping (a beam end hosts at most one interface),
2. checks interface occupancy volumes for collisions inside shared beams
   (crossing tenons in a table leg raise instead of silently overlapping),
3. emits every interface as one foundation ``Connection`` (the rigid mate
   plus ``PartModifier`` cuts on both beams), walking the interface graph
   outward from the grounded part so each connection places a new part
   (any ends, any order), and
4. lets foundation verify loop-closing interfaces: a connection between two
   already-placed parts places nothing and raises ``LoopClosureError`` when
   they don't meet — a four-corner box is a first-class citizen.

The assembly therefore carries the connection metadata (which joint, which
cuts) exactly like the one-liners in :mod:`~.joints`.
"""

from __future__ import annotations

import math
from typing import Any, Optional

import numpy as np

from cadbuildr.foundation import (
    OBB,
    Assembly,
    Connection,
    LoopClosureError,
    PartModifier,
    RigidJoint,
    StringParameter,
    obb_intersects,
)

from .cuts import CUT_MARGIN, offset_pocket_cut, pocket_cut, shoulder_cuts
from .standards import CONFIRMAT, MINIFIX
from .sites import EndSite, FaceSite
from .specs import ButtSpec, DadoSpec, DovetailSpec, FingerSpec, MiterSpec, TenonSpec


class JoineryError(ValueError):
    """Base class for joinery validation failures."""


class SiteConflictError(JoineryError):
    """The same beam end was claimed by two interfaces."""


class JointCollisionError(JoineryError):
    """Two interfaces occupy overlapping wood inside the same beam."""


class ClosureError(JoineryError, LoopClosureError):
    """A loop-closing interface does not geometrically close.

    Raised from foundation's ``LoopClosureError`` (and still one), with the
    interface label in front."""


class PlacementError(JoineryError):
    """The interface graph cannot place every part."""


# Occupancy boxes (part-local): the wood every interface claims inside each
# beam it touches. Foundation's OBB / separating-axis test does the geometry;
# ``_OCCUPANCY_MARGIN`` shrinks both boxes so surface contact and fit
# clearances don't count as collisions.
_OCCUPANCY_MARGIN = 0.05


def _rot_about(axis: np.ndarray, angle: float) -> np.ndarray:
    axis = axis / np.linalg.norm(axis)
    k = np.array(
        [[0, -axis[2], axis[1]], [axis[2], 0, -axis[0]], [-axis[1], axis[0], 0]]
    )
    return np.eye(3) + math.sin(angle) * k + (1 - math.cos(angle)) * (k @ k)


# --------------------------------------------------------------------------- #
# Interfaces
# --------------------------------------------------------------------------- #


class Interface:
    """A joinery interface between two beams.

    Subclasses provide: consumed end sites, occupancy OBBs per beam, the
    ``PartModifier`` cuts on each beam, and the two mate anchors (either may
    act as the rigid-joint parent — a rigid mate with flip is symmetric).
    """

    label: str

    @property
    def parts(self) -> tuple[Any, Any]:
        raise NotImplementedError

    def consumed_ends(self) -> list[EndSite]:
        return []

    def occupancies(self) -> list[tuple[Any, OBB]]:
        raise NotImplementedError

    def modifiers(self) -> list[PartModifier]:
        """The joinery cuts, one ``PartModifier`` per beam (anchored on it)."""
        raise NotImplementedError

    def mate_anchors(self) -> tuple[Any, Any]:
        """(anchor on parts[0], anchor on parts[1]); mated with flip."""
        raise NotImplementedError

    def connection(self, parent: Any, child: Any) -> Connection:
        """This interface as a foundation connection: mate + cuts."""
        return Connection(
            name=StringParameter(value=self.label),
            joint=RigidJoint(parent_anchor=parent, child_anchor=child),
            modifiers=[m for m in self.modifiers() if m.operations],
        )


class MortiseTenon(Interface):
    """``tenon`` (an end site) into ``mortise`` (a pinned face site)."""

    def __init__(
        self, tenon: EndSite, mortise: FaceSite, spec: Optional[TenonSpec] = None
    ):
        if tenon.beam is mortise.beam:
            raise JoineryError("A mortise & tenon cannot join a beam to itself")
        self.tenon = tenon
        self.mortise = mortise
        self.spec = spec or TenonSpec()
        self.resolved = self.spec.resolve(tenon, mortise)
        self.label = f"mortise_tenon({tenon.label} -> {mortise.label})"

    @property
    def parts(self) -> tuple[Any, Any]:
        return (self.mortise.beam, self.tenon.beam)

    def consumed_ends(self) -> list[EndSite]:
        return [self.tenon]

    def occupancies(self) -> list[tuple[Any, OBB]]:
        r = self.resolved
        # Pocket volume behind the mortise face, rotated by the site clocking.
        face = self.mortise
        normal = face.normal
        along = np.array([0.0, 0.0, 1.0])
        rot = _rot_about(normal, face.clock_rad)
        x_ax = rot @ along
        z_ax = normal
        y_ax = np.cross(z_ax, x_ax)
        pocket = OBB(
            center=face.center_local() - normal * (r.length / 2.0),
            axes=np.column_stack([x_ax, y_ax, z_ax]),
            half=np.array(
                [r.width / 2.0 + r.fit, r.thickness / 2.0 + r.fit, r.length / 2.0]
            ),
        )
        # Tenon stub at the beam end (always aligned with the beam axes).
        end = self.tenon
        stub = OBB(
            center=np.array([0.0, 0.0, end.z_at]) - end.outward * (r.length / 2.0),
            axes=np.eye(3),
            half=np.array([r.width / 2.0, r.thickness / 2.0, r.length / 2.0]),
        )
        return [(face.beam, pocket), (end.beam, stub)]

    def modifiers(self) -> list[PartModifier]:
        r = self.resolved
        beam = self.tenon.beam
        end_anchor = self.tenon.anchor()
        shoulder_ops = shoulder_cuts(
            end_anchor, beam.width, beam.height, r.width, r.thickness, r.length
        )
        pocket_anchor = self._pocket_anchor()
        pocket_op = pocket_cut(
            pocket_anchor,
            r.width + 2.0 * r.fit,
            r.thickness + 2.0 * r.fit,
            r.length + (CUT_MARGIN if r.through else r.fit),
        )
        return [
            PartModifier(anchor=end_anchor, operations=shoulder_ops),
            PartModifier(anchor=pocket_anchor, operations=[pocket_op]),
        ]

    def _pocket_anchor(self) -> Any:
        if not hasattr(self, "_pocket_anchor_cache"):
            self._pocket_anchor_cache = self.mortise.anchor()
        return self._pocket_anchor_cache

    def mate_anchors(self) -> tuple[Any, Any]:
        shoulder = self.tenon.anchor().offset(
            [0.0, 0.0, -self.resolved.length], name="mt_shoulder"
        )
        return (self._pocket_anchor(), shoulder)


class Dado(Interface):
    """``shelf`` (an end site) housed in a slot across ``wall`` (a pinned
    face site) — the bookcase joint.

    The slot runs across the wall face (through both edges), as wide as the
    shelf is thick; the shelf's width lies across the face and its whole end
    sits on the slot floor. A shelf between two sides is two dados: the
    second one closes the loop (cut only, foundation checks it meets).
    """

    def __init__(self, shelf: EndSite, wall: FaceSite, spec: Optional[DadoSpec] = None):
        if shelf.beam is wall.beam:
            raise JoineryError("A dado cannot join a board to itself")
        self.shelf = shelf
        self.wall = wall
        self.spec = spec or DadoSpec()
        self.resolved = self.spec.resolve(shelf, wall)
        self.label = f"dado({shelf.label} -> {wall.label})"

    @property
    def parts(self) -> tuple[Any, Any]:
        return (self.wall.beam, self.shelf.beam)

    def consumed_ends(self) -> list[EndSite]:
        return [self.shelf]

    def occupancies(self) -> list[tuple[Any, OBB]]:
        r = self.resolved
        face = self.wall
        normal = face.normal
        along = np.array([0.0, 0.0, 1.0])
        rot = _rot_about(normal, face.clock_rad)
        x_ax = rot @ along
        y_ax = np.cross(normal, x_ax)
        slot = OBB(
            center=face.center_local() - normal * (r.depth / 2.0),
            axes=np.column_stack([x_ax, y_ax, normal]),
            half=np.array([r.width / 2.0, r.span / 2.0, r.depth / 2.0]),
        )
        end = self.shelf
        beam = end.beam
        stub = OBB(
            center=np.array([0.0, 0.0, end.z_at]) - end.outward * (r.depth / 2.0),
            axes=np.eye(3),
            half=np.array([beam.width / 2.0, beam.height / 2.0, r.depth / 2.0]),
        )
        return [(face.beam, slot), (end.beam, stub)]

    def _slot_anchor(self) -> Any:
        if not hasattr(self, "_slot_anchor_cache"):
            self._slot_anchor_cache = self.wall.anchor()
        return self._slot_anchor_cache

    def modifiers(self) -> list[PartModifier]:
        r = self.resolved
        anchor = self._slot_anchor()
        slot = pocket_cut(anchor, r.width, r.span + 2.0 * CUT_MARGIN, r.depth)
        return [PartModifier(anchor=anchor, operations=[slot])]

    def mate_anchors(self) -> tuple[Any, Any]:
        # Slot floor, turned 90° so the shelf's width (its local X) runs
        # across the wall face and its thickness along the wall. The turn's
        # sign follows the shelf end (end_a anchors are flipped about X), so
        # the shelf's +Y always runs toward the wall's end_b: two sides
        # joined by shelves stand the same way up.
        floor = (
            self._slot_anchor()
            .offset(
                [0.0, self.resolved.across, -self.resolved.depth], name="dado_floor"
            )
            .rotated(self.shelf.y_sign * math.pi / 2.0, name="dado_cross")
        )
        return (floor, self.shelf.anchor())


class _CornerInterface(Interface):
    """Shared machinery for 90° end-to-end corners (box joint, miter).

    Both sites must declare their inside face (`.inside('py'|'ny')`) — the
    corner folds so those faces meet at the interior. ``s_a``/``s_b`` are the
    inside directions expressed in each site's END-ANCHOR coordinates; ``m``
    decides whether the child anchor needs a 180° clock so its inside face
    lands on the interior.
    """

    def __init__(self, site_a: EndSite, site_b: EndSite):
        if site_a.beam is site_b.beam:
            raise JoineryError("A corner cannot join a beam to itself")
        self.site_a = site_a
        self.site_b = site_b
        self.s_a = site_a.inside_y_sign() * site_a.y_sign
        self.s_b = site_b.inside_y_sign() * site_b.y_sign
        # With no clock the child's anchor +Y lands on the parent's -Y_p
        # (= s_a * along-parent): its inside normal points at s_b * that.
        # Interior is at -z of the parent anchor, so clock 180° about the
        # mate axis whenever the signs multiply the wrong way.
        self.child_clock = 0.0 if self.s_a * self.s_b > 0 else math.pi

    @property
    def parts(self) -> tuple[Any, Any]:
        return (self.site_a.beam, self.site_b.beam)

    def consumed_ends(self) -> list[EndSite]:
        return [self.site_a, self.site_b]

    def _child_anchor(self) -> Any:
        child = self.site_b.anchor()
        if self.child_clock:
            child = child.rotated(self.child_clock, name="corner_clk")
        return child

    def _end_zone(self, site: EndSite, depth: float) -> OBB:
        beam = site.beam
        return OBB(
            center=np.array([0.0, 0.0, site.z_at]) - site.outward * (depth / 2.0),
            axes=np.eye(3),
            half=np.array([beam.width / 2.0, beam.height / 2.0, depth / 2.0]),
        )

    def _x_mirror(self) -> float:
        """Map of the child's anchor X onto the parent's anchor X."""
        return -1.0 if self.child_clock == 0.0 else 1.0


class BoxCorner(_CornerInterface):
    """Box (finger) corner between two beam ends, fold direction explicit."""

    def __init__(
        self, site_a: EndSite, site_b: EndSite, spec: Optional[FingerSpec] = None
    ):
        super().__init__(site_a, site_b)
        self.spec = spec or FingerSpec()
        if site_a.beam.width != site_b.beam.width:
            raise JoineryError(
                f"box_corner({site_a.label}, {site_b.label}): boards must share "
                f"width across the fingers "
                f"({site_a.beam.width:g} != {site_b.beam.width:g})"
            )
        self.label = f"box_corner({site_a.label}, {site_b.label})"

    def occupancies(self) -> list[tuple[Any, OBB]]:
        return [
            (self.site_a.beam, self._end_zone(self.site_a, self.site_b.beam.height)),
            (self.site_b.beam, self._end_zone(self.site_b, self.site_a.beam.height)),
        ]

    def modifiers(self) -> list[PartModifier]:
        n = self.spec.count
        fit = self.spec.fit
        w = self.site_a.beam.width
        fw = w / n
        mirror = self._x_mirror()

        # Parent keeps even-indexed segments (in its own anchor X). The child
        # must keep exactly the complement, expressed in ITS anchor X.
        parent_keeps = {i for i in range(n) if i % 2 == 0}

        def child_keeps(j: int) -> bool:
            i = j if mirror > 0 else n - 1 - j
            return i not in parent_keeps

        def sockets(site: EndSite, keep, depth: float) -> PartModifier:
            anchor = site.anchor()
            ops = []
            for i in range(n):
                if keep(i):
                    continue
                x_c = -w / 2.0 + (i + 0.5) * fw
                ops.append(
                    offset_pocket_cut(
                        anchor,
                        (x_c, 0.0),
                        fw + fit,
                        site.beam.height + 2 * CUT_MARGIN,
                        depth + fit,
                    )
                )
            return PartModifier(anchor=anchor, operations=ops)

        return [
            sockets(self.site_a, lambda i: i in parent_keeps, self.site_b.beam.height),
            sockets(self.site_b, child_keeps, self.site_a.beam.height),
        ]

    def mate_anchors(self) -> tuple[Any, Any]:
        s = self.s_a
        t_b = self.site_b.beam.height
        t_a = self.site_a.beam.height
        parent = (
            self.site_a.anchor()
            .rotated(-s * math.pi / 2.0, axis=[1.0, 0.0, 0.0], name="corner_tilt")
            .rotated(math.pi, name="corner_spin")
            .offset([0.0, -s * t_b / 2.0, -t_a / 2.0], name="corner_seat")
        )
        return (parent, self._child_anchor())


class MiterCorner(_CornerInterface):
    """Mitered 90° corner: both ends cut 45° across the thickness.

    The mate plane is the shared 45° miter surface: the parent anchor tilts
    ``-s_a·π/4`` about its X, the child clocks 180° when the inside signs
    multiply positive (opposite of the box-corner rule — miters mate face
    planes, fingers interleave volumes) and tilts ``+s_a·π/4``. Both mate
    anchors' +Z is then the wedge-removal side on their own beam.
    """

    def __init__(
        self, site_a: EndSite, site_b: EndSite, spec: Optional[MiterSpec] = None
    ):
        super().__init__(site_a, site_b)
        self.spec = spec or MiterSpec()
        if site_a.beam.height != site_b.beam.height:
            raise JoineryError(
                f"miter({site_a.label}, {site_b.label}): a 45° miter needs "
                f"equal thicknesses ({site_a.beam.height:g} != "
                f"{site_b.beam.height:g})"
            )
        self.child_clock = math.pi if self.s_a * self.s_b > 0 else 0.0
        self.label = f"miter({site_a.label}, {site_b.label})"

    def occupancies(self) -> list[tuple[Any, OBB]]:
        # Conservative: the whole 45° end zone (one thickness deep).
        return [
            (self.site_a.beam, self._end_zone(self.site_a, self.site_a.beam.height)),
            (self.site_b.beam, self._end_zone(self.site_b, self.site_b.beam.height)),
        ]

    def _wedge_cut(self, site: EndSite, anchor: Any, span_bump: float) -> Any:
        from cadbuildr.foundation import Extrusion, Rectangle, Sketch, anchor_plane

        beam = site.beam
        # span_bump keeps the (oversized, geometry-irrelevant) cut rectangles
        # content-distinct: the kernel intermittently drops one of two
        # content-identical cut subtrees on the same part (see the
        # kernel-api render-nondeterminism bug), which left uncut corners.
        span = 2.0 * max(beam.width, beam.height, 10.0) + span_bump
        sketch = Sketch(anchor_plane(anchor))
        rect = Rectangle.from_center_and_sides(sketch.origin, span, span)
        return Extrusion(rect, span, 0.0, cut=True)

    def modifiers(self) -> list[PartModifier]:
        pa, ca = self.mate_anchors()
        return [
            PartModifier(
                anchor=pa, operations=[self._wedge_cut(self.site_a, pa, 0.25)]
            ),
            PartModifier(anchor=ca, operations=[self._wedge_cut(self.site_b, ca, 0.5)]),
        ]

    def mate_anchors(self) -> tuple[Any, Any]:
        if not hasattr(self, "_mates"):
            t = self.site_a.beam.height
            parent = (
                self.site_a.anchor()
                .offset([0.0, 0.0, -t / 2.0], name="miter_mid")
                .rotated(
                    -self.s_a * math.pi / 4.0, axis=[1.0, 0.0, 0.0], name="miter_tilt"
                )
            )
            child = self.site_b.anchor().offset([0.0, 0.0, -t / 2.0], name="miter_mid")
            if self.child_clock:
                child = child.rotated(self.child_clock, name="miter_clk")
            child = child.rotated(
                self.s_a * math.pi / 4.0, axis=[1.0, 0.0, 0.0], name="miter_tilt"
            )
            self._mates = (parent, child)
        return self._mates


class DovetailCorner(BoxCorner):
    """Through-dovetail corner between two board ends: flared tails on one
    board, pins on the other, both visible on the outside faces.

    Same fold and mate as :class:`BoxCorner` (the end zones interleave);
    the cuts differ. On the tail board the sockets between the tails are
    trapezoids in its face plane, cut through its thickness; on the pin
    board the tail sockets are trapezoids in its end plane — as wide as
    the tail tips at its OUTSIDE face, as the tail roots at its inside
    face — cut one tail-board thickness deep. ``spec.tails`` picks the
    tail board (drawer boxes: the sides).
    """

    def __init__(
        self, site_a: EndSite, site_b: EndSite, spec: Optional[DovetailSpec] = None
    ):
        super().__init__(site_a, site_b, FingerSpec(count=2))
        self.spec = spec or DovetailSpec()  # type: ignore[assignment]
        self.label = f"dovetail({site_a.label}, {site_b.label})"
        w = float(site_a.beam.width)
        pitch = w / self.spec.count
        tail_site, pin_site = self.tail_pin_sites()
        rise = float(pin_site.beam.height)  # tail length = pin board thickness
        pin = self.spec.pin_ratio * pitch
        self.root = pitch - pin  # tail width at its root (pin board inside)
        self.tip = self.root + 2.0 * self.spec.slope * rise
        if self.tip >= pitch - 1.0:
            raise JoineryError(
                f"{self.label}: {self.spec.count} tails flare to {self.tip:.1f} mm "
                f"in a {pitch:.1f} mm pitch — use fewer tails, a smaller slope "
                "or a larger pin_ratio"
            )
        self.centers = [-w / 2.0 + (i + 0.5) * pitch for i in range(self.spec.count)]

    def tail_pin_sites(self) -> tuple[EndSite, EndSite]:
        if self.spec.tails == "a":
            return self.site_a, self.site_b
        return self.site_b, self.site_a

    def half_width(self, y: float) -> float:
        """Tail half-width at ``y`` mm outward of the tail board's end face
        (``y = -rise`` is the root, ``0`` the tip)."""
        _, pin_site = self.tail_pin_sites()
        rise = float(pin_site.beam.height)
        return self.root / 2.0 + (y + rise) * self.spec.slope

    def _tail_cuts(self, site: EndSite, rise: float) -> list[Any]:
        from cadbuildr.foundation import Extrusion, Sketch, anchor_plane

        beam = site.beam
        w = float(beam.width)
        fit = self.spec.fit
        # The end anchor turned +90° about X: its XY plane holds the board
        # width (x) and the outward axis (y); the cut runs through the
        # thickness (z), symmetric about mid-thickness.
        plane = site.anchor().rotated(
            math.pi / 2.0, axis=[1.0, 0.0, 0.0], name="dt_face"
        )
        y0, y1 = -rise, CUT_MARGIN
        edges = (
            [-w / 2.0 - CUT_MARGIN]
            + [c for x in self.centers for c in (x, x)]
            + [w / 2.0 + CUT_MARGIN]
        )
        cuts = []
        half_t = beam.height / 2.0 + CUT_MARGIN
        n = len(self.centers)
        for i in range(n + 1):
            lo, hi = edges[2 * i], edges[2 * i + 1]

            def x_lo(y: float) -> float:
                return lo if i == 0 else lo + self.half_width(y) + fit

            def x_hi(y: float) -> float:
                return hi if i == n else hi - self.half_width(y) - fit

            pts = [(x_lo(y0), y0), (x_hi(y0), y0), (x_hi(y1), y1), (x_lo(y1), y1)]
            sketch = Sketch(anchor_plane(plane))
            pencil = sketch.pencil
            pencil.move_to(*pts[0])
            for x, y in pts[1:]:
                pencil.line_to(x, y)
            cuts.append(Extrusion(pencil.close(), half_t, -half_t, cut=True))
        return cuts

    def _pin_cuts(self, site: EndSite, depth: float) -> list[Any]:
        from .joints import _polygon_cut

        beam = site.beam
        h = float(beam.height)
        fit = self.spec.fit
        s_in = self.s_b if site is self.site_b else self.s_a
        y_out = -s_in * (h / 2.0 + CUT_MARGIN)
        y_in = s_in * (h / 2.0 + CUT_MARGIN)
        # Extrapolate the flare past both faces by the margin.
        half_out = self.tip / 2.0 + fit + self.spec.slope * CUT_MARGIN
        half_in = self.root / 2.0 + fit - self.spec.slope * CUT_MARGIN
        cuts = []
        for c in self.centers:  # symmetric layout: the X mirror maps it onto itself
            pts = [
                (c - half_out, y_out),
                (c + half_out, y_out),
                (c + half_in, y_in),
                (c - half_in, y_in),
            ]
            cuts.append(_polygon_cut(site.anchor(), pts, depth + fit))
        return cuts

    def modifiers(self) -> list[PartModifier]:
        tail_site, pin_site = self.tail_pin_sites()
        tails = self._tail_cuts(tail_site, float(pin_site.beam.height))
        pins = self._pin_cuts(pin_site, float(tail_site.beam.height))
        return [
            PartModifier(anchor=tail_site.anchor(), operations=tails),
            PartModifier(anchor=pin_site.anchor(), operations=pins),
        ]


class Butt(Interface):
    """``end`` (an end site) butted flat against ``face`` (a pinned face
    site), held by a knock-down fastener — the carcass joint of the 32 mm
    system (bottoms, tops, fixed shelves, stretchers, toe kicks, face-frame
    rails).

    No wood is cut for the joint itself; ``spec.fastener`` drills what the
    fastener needs:

    - ``confirmat``: Ø 7 through holes with a 90° countersink from the
      OUTSIDE of the face board, Ø 5 pilots into the end board's edge
      (length 50 − face thickness + 2) [HAF-CONF];
    - ``minifix``: Ø 15 × 12.5 housing in the end board's inside face at
      B = 24 mm from its end, an Ø 8 cross bore from the end to the
      housing, and the Ø 5 bolt hole in the face board [HAF-MF15];
    - ``pocket``: stepped pocket holes in the end board's
      ``spec.pocket_face`` (face frames).

    :meth:`fastener_seats` returns the hole-entry anchors so a project can
    place the hardware parts after ``Joinery.build``.
    """

    def __init__(self, end: EndSite, face: FaceSite, spec: Optional[ButtSpec] = None):
        if end.beam is face.beam:
            raise JoineryError("A butt joint cannot join a board to itself")
        self.end = end
        self.face = face
        self.spec = spec or ButtSpec()
        self.label = f"butt({end.label} -> {face.label})"
        beam = end.beam
        self.theta = end.y_sign * math.pi / 2.0 if self.spec.cross else 0.0
        span = (
            (face.beam.height if face.which in ("px", "nx") else face.beam.width)
            if self.spec.cross
            else float(face.beam.length)
        )
        # Footprint of the end board on the face, in face-anchor coordinates.
        self.us = self._fastener_us()
        if (
            self.spec.cross
            and abs(self.spec.across) + beam.width / 2.0 > span / 2.0 + 1e-6
        ):
            raise JoineryError(
                f"{self.label}: a {beam.width:g} mm board shifted {self.spec.across:g} "
                f"mm overhangs the {span:g} mm face"
            )
        f = self.spec.fastener
        t_face = float(face.thickness)
        if f == "confirmat" and CONFIRMAT["length"] - t_face < 20.0:
            raise JoineryError(
                f"{self.label}: a 7x50 confirmat through {t_face:g} mm leaves "
                "under 20 mm of thread in the edge"
            )
        if f == "minifix" and float(beam.height) < MINIFIX["min_panel"]:
            raise JoineryError(
                f"{self.label}: Minifix 15 needs panels from "
                f"{MINIFIX['min_panel']:g} mm (got {beam.height:g})"
            )
        if f == "pocket" and float(beam.height) < 12.0:
            raise JoineryError(f"{self.label}: pocket holes need 12 mm stock")

    # -- geometry helpers --------------------------------------------------
    def _fastener_us(self) -> list[float]:
        """Fastener positions across the end board (end-anchor X, mm)."""
        if self.spec.fastener in ("none",):
            return []
        w = float(self.end.beam.width)
        e = min(self.spec.edge_distance, w / 4.0)
        run = w - 2.0 * e
        n = self.spec.count or max(2, math.ceil(run / self.spec.max_spacing) + 1)
        if n == 1:
            return [0.0]
        return [-run / 2.0 + i * run / (n - 1) for i in range(n)]

    def face_point(self, u: float) -> tuple[float, float]:
        """Face-anchor (x, y) of the point ``u`` mm across the end board."""
        return (
            u * math.cos(self.theta),
            self.spec.across + u * math.sin(self.theta),
        )

    @property
    def parts(self) -> tuple[Any, Any]:
        return (self.face.beam, self.end.beam)

    def consumed_ends(self) -> list[EndSite]:
        return [self.end]

    def occupancies(self) -> list[tuple[Any, OBB]]:
        # The end board's footprint, 1 mm into the face board: two boards
        # butted on the same spot collide, boards on opposite faces don't.
        face = self.face
        beam = self.end.beam
        normal = face.normal
        rot = _rot_about(normal, face.clock_rad)
        x_ax = rot @ np.array([0.0, 0.0, 1.0])
        y_ax = np.cross(normal, x_ax)
        w, t = float(beam.width), float(beam.height)
        hx, hy = (t / 2.0, w / 2.0) if self.spec.cross else (w / 2.0, t / 2.0)
        centre = face.center_local() - normal * 0.5 + y_ax * self.spec.across
        pad = OBB(
            center=centre,
            axes=np.column_stack([x_ax, y_ax, normal]),
            half=np.array([hx, hy, 0.5]),
        )
        return [(face.beam, pad)]

    def _seat(self) -> Any:
        if not hasattr(self, "_seat_cache"):
            seat = self.face.anchor()
            if self.spec.across:
                seat = seat.offset([0.0, self.spec.across, 0.0], name="butt_across")
            if self.theta:
                seat = seat.rotated(self.theta, name="butt_cross")
            self._seat_cache = seat
        return self._seat_cache

    def mate_anchors(self) -> tuple[Any, Any]:
        return (self._seat(), self.end.anchor())

    def fastener_seats(self) -> list[Any]:
        """Entry anchors of the fasteners (+Z out of the entry surface):
        confirmat heads on the face board's outside, Minifix housings on the
        end board's inside face, pocket mouths."""
        if hasattr(self, "_seats_cache"):
            return self._seats_cache
        f = self.spec.fastener
        seats: list[Any] = []
        t_face = float(self.face.thickness)
        if f == "confirmat":
            base = self.face.anchor()
            for i, u in enumerate(self.us):
                x, y = self.face_point(u)
                seats.append(
                    base.offset([x, y, -t_face], name=f"cf_out{i}").flipped(
                        name=f"cf_head{i}"
                    )
                )
        elif f == "minifix":
            beam = self.end.beam
            z_along = (
                MINIFIX["distance_b"]
                if self.end.which == "a"
                else float(beam.length) - MINIFIX["distance_b"]
            )
            face_name = self._minifix_face()
            base = beam.anchor(f"face_{face_name}")
            sign = 1.0 if face_name == "py" else -1.0
            for i, u in enumerate(self.us):
                seats.append(
                    base.offset([z_along, sign * u, 0.0], name=f"mf_housing{i}")
                )
        self._seats_cache = seats
        return seats

    def _minifix_face(self) -> str:
        # The housing goes in the end board's face pointing away from the
        # face board's end_b (e.g. the top face of a bottom panel).
        return self.spec.pocket_face if self.spec.pocket_face else "py"

    def modifiers(self) -> list[PartModifier]:
        from cadbuildr.foundation import CounterSinkHole, Hole

        f = self.spec.fastener
        if f == "none":
            return []
        end_anchor = self.end.anchor()
        face_anchor = self.face.anchor()
        t_face = float(self.face.thickness)
        mods: list[PartModifier] = []
        if f == "confirmat":
            c = CONFIRMAT
            face_ops = [
                CounterSinkHole(
                    anchor=s,
                    radius=c["clearance"] / 2.0,
                    depth=t_face + CUT_MARGIN,
                    csink_radius=c["head"] / 2.0,
                    csink_angle_deg=90.0,
                )
                for s in self.fastener_seats()
            ]
            pilot_depth = c["length"] - t_face + 2.0
            end_ops = [
                Hole(
                    anchor=end_anchor.offset([u, 0.0, 0.0], name=f"cf_pilot{i}"),
                    radius=c["pilot"] / 2.0,
                    depth=pilot_depth,
                )
                for i, u in enumerate(self.us)
            ]
            mods = [
                PartModifier(anchor=face_anchor, operations=face_ops),
                PartModifier(anchor=end_anchor, operations=end_ops),
            ]
        elif f == "minifix":
            m = MINIFIX
            housings = [
                Hole(
                    anchor=s,
                    radius=m["housing_diameter"] / 2.0,
                    depth=m["housing_depth"],
                )
                for s in self.fastener_seats()
            ]
            cross = [
                Hole(
                    anchor=end_anchor.offset([u, 0.0, 0.0], name=f"mf_cross{i}"),
                    radius=m["bolt_hole"] / 2.0,
                    depth=m["distance_b"] + m["housing_diameter"] / 4.0,
                )
                for i, u in enumerate(self.us)
            ]
            bolts = []
            for i, u in enumerate(self.us):
                x, y = self.face_point(u)
                bolts.append(
                    Hole(
                        anchor=face_anchor.offset([x, y, 0.0], name=f"mf_bolt{i}"),
                        radius=m["bolt_screw_hole"] / 2.0,
                        depth=m["bolt_screw_depth"],
                    )
                )
            mods = [
                PartModifier(anchor=end_anchor, operations=housings + cross),
                PartModifier(anchor=face_anchor, operations=bolts),
            ]
        elif f == "pocket":
            from .fastened import pocket_hole_ops

            anchor, ops, _, _, _ = pocket_hole_ops(
                self.end.beam,
                self.end.which,
                self.spec.pocket_face,
                self.spec.count or 2,
                15.0,
            )
            mods = [PartModifier(anchor=anchor, operations=ops)]
        return mods


# --------------------------------------------------------------------------- #
# Builder
# --------------------------------------------------------------------------- #


class Joinery:
    """Collects interfaces, validates them as a set, then builds the assembly.

    Parts must not be placed before ``build()`` — the builder owns cutting
    (before placement, so every part keeps live geometry) and placement
    (solved from the interface graph, loop closures verified).
    """

    def __init__(self) -> None:
        self.interfaces: list[Interface] = []

    def add(self, interface: Interface) -> Interface:
        self.interfaces.append(interface)
        return interface

    # sugar ----------------------------------------------------------------
    def mortise_and_tenon(
        self, tenon: EndSite, mortise: FaceSite, spec: Optional[TenonSpec] = None
    ) -> MortiseTenon:
        return self.add(MortiseTenon(tenon, mortise, spec))  # type: ignore[return-value]

    def box_corner(
        self, site_a: EndSite, site_b: EndSite, spec: Optional[FingerSpec] = None
    ) -> BoxCorner:
        return self.add(BoxCorner(site_a, site_b, spec))  # type: ignore[return-value]

    def miter(
        self, site_a: EndSite, site_b: EndSite, spec: Optional[MiterSpec] = None
    ) -> MiterCorner:
        return self.add(MiterCorner(site_a, site_b, spec))  # type: ignore[return-value]

    def dado(
        self, shelf: EndSite, wall: FaceSite, spec: Optional[DadoSpec] = None
    ) -> Dado:
        return self.add(Dado(shelf, wall, spec))  # type: ignore[return-value]

    def dovetail(
        self, site_a: EndSite, site_b: EndSite, spec: Optional[DovetailSpec] = None
    ) -> DovetailCorner:
        return self.add(DovetailCorner(site_a, site_b, spec))  # type: ignore[return-value]

    def butt(
        self, end: EndSite, face: FaceSite, spec: Optional[ButtSpec] = None
    ) -> Butt:
        return self.add(Butt(end, face, spec))  # type: ignore[return-value]

    # build ----------------------------------------------------------------
    def build(
        self,
        ground: Any,
        assembly: Optional[Assembly] = None,
        pos_tol: float = 0.05,
        angle_tol_deg: float = 0.1,
    ) -> Assembly:
        """Validate the interfaces, then add each one as a ``Connection``.

        ``pos_tol`` / ``angle_tol_deg`` are the loop-closure tolerances
        foundation applies to interfaces joining two already-placed parts.
        """
        if not self.interfaces:
            raise JoineryError("No interfaces to build")

        self._check_sites()
        self._check_collisions()
        for interface in self.interfaces:
            for part in interface.parts:
                if getattr(part, "_placed_in", None) is not None:
                    raise PlacementError(
                        "Parts must not be placed before Joinery.build(): pass "
                        "the grounded part via build(ground=...) and let the "
                        "builder place the rest"
                    )

        assembly = assembly or Assembly()
        # ``ground`` (foundation >= 0.3) records the grounded part so
        # ``assembly.check()`` does not report it as placed by coordinates.
        if hasattr(assembly, "ground"):
            try:
                assembly.ground(ground)
            except (TypeError, AttributeError):
                assembly.add_component(ground)
        else:
            assembly.add_component(ground)
        placed = {id(ground)}
        pending = list(self.interfaces)
        # Each connection needs a placed parent: take the interfaces in an
        # order that reaches out from the ground. One whose parts are both
        # placed already closes a loop — foundation checks it meets.
        while pending:
            interface = next(
                (i for i in pending if any(id(p) in placed for p in i.parts)), None
            )
            if interface is None:
                labels = ", ".join(i.label for i in pending)
                raise PlacementError(
                    f"Interfaces not reachable from the grounded part: {labels}"
                )
            pending.remove(interface)
            part_a, part_b = interface.parts
            anchor_a, anchor_b = interface.mate_anchors()
            parent, child = (
                (anchor_a, anchor_b) if id(part_a) in placed else (anchor_b, anchor_a)
            )
            try:
                assembly.add_connection(
                    interface.connection(parent, child),
                    pos_tol=pos_tol,
                    angle_tol_deg=angle_tol_deg,
                )
            except LoopClosureError as exc:
                raise ClosureError(
                    f"{exc} (check the beam lengths around the loop)"
                ) from exc
            placed.update((id(part_a), id(part_b)))

        return assembly

    # internals --------------------------------------------------------------
    def _check_sites(self) -> None:
        used: dict[tuple[int, str], Interface] = {}
        for interface in self.interfaces:
            for site in interface.consumed_ends():
                prior = used.get(site.key)
                if prior is not None:
                    raise SiteConflictError(
                        f"{site.label} is claimed by both '{prior.label}' and "
                        f"'{interface.label}' — a beam end hosts at most one "
                        "interface"
                    )
                used[site.key] = interface

    def _check_collisions(self) -> None:
        per_part: dict[int, list[tuple[Interface, OBB, Any]]] = {}
        for interface in self.interfaces:
            for beam, obb in interface.occupancies():
                per_part.setdefault(id(beam), []).append((interface, obb, beam))
        for entries in per_part.values():
            for i in range(len(entries)):
                for j in range(i + 1, len(entries)):
                    ia, obb_a, beam = entries[i]
                    ib, obb_b, _ = entries[j]
                    if ia is ib:
                        continue
                    if obb_intersects(obb_a, obb_b, margin=_OCCUPANCY_MARGIN):
                        from .sites import _beam_label

                        raise JointCollisionError(
                            f"'{ia.label}' and '{ib.label}' occupy overlapping "
                            f"wood inside {_beam_label(beam)} — offset their "
                            "positions, shorten the joints, or miter the "
                            "meeting ends"
                        )
