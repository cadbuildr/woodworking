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
from .sites import EndSite, FaceSite
from .specs import DadoSpec, FingerSpec, MiterSpec, TenonSpec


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
            .offset([0.0, 0.0, -self.resolved.depth], name="dado_floor")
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
