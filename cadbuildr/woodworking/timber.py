"""Timber framing: members and joints at any angle, laid out in one frame.

A timber frame is drawn the way a carpenter lofts it on the floor: every
member gets its outline in the coordinates of the whole frame, and a joint
cuts both members it touches from one description, so tenon and mortise
always agree::

    f = Framework()
    post = f.timber("post", Face((0, 0, 0), (1, 0, 0), (0, 0, 1)), [...], 200)
    beam = f.timber("beam", ...)
    f.tenon(beam, post, face, rect(-60, 60, 90), 50, pegs=[(0, 45)], span=(-100, 100))
    show(f.build(post))

``Framework.build`` then assembles the frame from the grounded member
outwards through typed interfaces. Each joint carries its own carpenter's
mark, so a tenon only enters the mortise that was cut for it, and every
joint that closes a loop is checked to meet.
"""

from __future__ import annotations

import math
from typing import Any, Iterable, Optional, Sequence

import numpy as np

from cadbuildr.foundation import (
    Assembly,
    Circle,
    CompactPolygon,
    Extrusion,
    Loft,
    Part,
    Point,
    Sketch,
    make_anchor,
)
from cadbuildr.foundation.helpers import plane_from_normal
from cadbuildr.foundation.interfaces import Interface, mate_rule

__all__ = [
    "Face",
    "Framework",
    "JointSeat",
    "JointShoulder",
    "Peg",
    "PegHole",
    "PegShank",
    "Timber",
    "bow",
    "brace_outline",
    "mirrored",
    "rect",
    "scarf_outlines",
]

#: how far a tenon is rooted in the body it grows from (mm)
ROOT = 5.0
#: a mortise is this much deeper than its tenon is long (mm)
DEPTH_CLEARANCE = 3.0
#: a peg is this much thinner than its hole (mm)
PEG_CLEARANCE = 0.3
#: longest arc drawn in one piece (radians)
ARC_STEP = math.radians(3.0)


# --------------------------------------------------------------------------- #
# Interfaces
# --------------------------------------------------------------------------- #


class JointSeat(Interface):
    """The cut that receives a member: mortise, housing, trench or notch."""

    PARAMS = ("joint", "mark")
    ROLE = "female"


class JointShoulder(Interface):
    """The shoulder of the member that enters a ``JointSeat``."""

    PARAMS = ("joint", "mark")
    ROLE = "male"


class PegHole(Interface):
    """Mouth of a hole bored for a wooden peg."""

    PARAMS = ("diameter",)
    ROLE = "female"
    AXISYMMETRIC = True


class PegShank(Interface):
    """A peg at the level where it enters the wood."""

    PARAMS = ("diameter",)
    ROLE = "male"
    AXISYMMETRIC = True


@mate_rule(JointSeat, JointShoulder, equal=["joint", "mark"])
def shoulder_on_seat(seat, shoulder, ctx):
    """A member seated in the joint cut for it (same carpenter's mark)."""
    return None


@mate_rule(PegHole, PegShank, equal=["diameter"])
def peg_in_hole(hole, peg, ctx):
    """A peg driven through its hole."""
    return None


# --------------------------------------------------------------------------- #
# Layout geometry
# --------------------------------------------------------------------------- #


def _unit(v: Sequence[float]) -> np.ndarray:
    a = np.asarray(v, float)
    return a / np.linalg.norm(a)


class Face:
    """A drawing plane in the coordinates of the frame: origin, ``x`` and
    ``y`` (made square to ``x``); ``n = x × y``."""

    def __init__(self, o: Sequence[float], x: Sequence[float], y: Sequence[float]):
        self.o = np.asarray(o, float)
        self.x = _unit(x)
        y_ = np.asarray(y, float)
        self.y = _unit(y_ - self.x * float(y_ @ self.x))
        self.n = np.cross(self.x, self.y)

    def at(self, u: float, v: float, w: float = 0.0) -> np.ndarray:
        """Frame coordinates of the point ``(u, v)``, ``w`` off the plane."""
        return self.o + self.x * u + self.y * v + self.n * w

    def vec(self, u: float, v: float) -> np.ndarray:
        return self.x * u + self.y * v

    def sub(self, o: Sequence[float], x: Sequence[float], y: Sequence[float]) -> "Face":
        """A plane lying in this one, given by 2D origin and directions."""
        return Face(self.at(*o), self.vec(*x), self.vec(*y))


Outline = Sequence[Sequence[float]]


def rect(s0: float, s1: float, length: float) -> list[tuple[float, float]]:
    """A straight tenon from ``s0`` to ``s1`` along the face, ``length`` deep."""
    return [(s0, 0.0), (s1, 0.0), (s1, length), (s0, length)]


def _normalised_raw(outline: Outline) -> tuple[list[float], list[float]]:
    """(coords, bulges), counter-clockwise. A vertex is ``(u, v)`` or
    ``(u, v, bulge)`` with the bulge of the edge that leaves it."""
    p = [(float(q[0]), float(q[1]), float(q[2]) if len(q) > 2 else 0.0) for q in outline]
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(p, p[1:] + p[:1]))
    if area < 0:
        r = p[::-1]
        # the edge leaving r[i] is the one that entered it before
        p = [(r[i][0], r[i][1], -r[(i + 1) % len(r)][2]) for i in range(len(r))]
    return [c for q in p for c in q[:2]], [q[2] for q in p]


def _normalised(outline: Outline) -> tuple[list[float], list[float]]:
    """``_normalised_raw`` with long arcs split into short tangent ones, so
    that a flat curve is drawn smoothly at any mesh setting."""
    coords, bulges = _normalised_raw(outline)
    p = list(zip(coords[0::2], coords[1::2]))
    xy: list[float] = []
    ks: list[float] = []
    for (a, b), (c, d), k in zip(p, p[1:] + p[:1], bulges):
        n = math.ceil(4.0 * math.atan(abs(k)) / ARC_STEP - 1e-9) if k else 1
        n = max(1, n)
        xy += [a, b]
        ks.append(math.tan(math.atan(k) / n))
        if n == 1:
            continue
        m = (1.0 / k - k) / 4.0
        cx = (a + c) / 2.0 - m * (d - b)
        cy = (b + d) / 2.0 + m * (c - a)
        r, t0, sweep = math.hypot(a - cx, b - cy), math.atan2(b - cy, a - cx), 4.0 * math.atan(k)
        for i in range(1, n):
            t = t0 + sweep * i / n
            xy += [cx + r * math.cos(t), cy + r * math.sin(t)]
            ks.append(math.tan(math.atan(k) / n))
    return xy, ks


def mirrored(right: Outline) -> list[tuple[float, float, float]]:
    """A symmetric outline from its right half (an open path from the bottom
    to the top, not touching the axis)."""
    r = [(float(q[0]), float(q[1]), float(q[2]) if len(q) > 2 else 0.0) for q in right]
    left = [(-r[i][0], r[i][1], r[i - 1][2] if i else 0.0) for i in range(len(r) - 1, -1, -1)]
    r[-1] = (r[-1][0], r[-1][1], 0.0)
    return r + left


def bow(p: Sequence[float], q: Sequence[float], target: Sequence[float], bulge: float) -> float:
    """``bulge`` signed so that the arc from ``p`` to ``q`` bows to ``target``."""
    d, t = np.subtract(q, p), np.subtract(target, p)
    return bulge if d[0] * t[1] - d[1] * t[0] < 0 else -bulge


def brace_outline(
    corner: Sequence[float],
    d1: Sequence[float],
    d2: Sequence[float],
    a1: float,
    a2: float,
    width: float,
    bulge: float = 0.15,
) -> list[tuple[float, float, float]]:
    """A curved brace across the corner of two members. ``d1`` / ``d2`` run
    along their faces away from ``corner``; the brace covers ``a .. a + width``
    on each and bows towards the corner."""
    c, u, v = np.asarray(corner, float), _unit(d1), _unit(d2)
    p0, p1 = c + u * (a1 + width), c + v * (a2 + width)
    q1, q0 = c + v * a2, c + u * a1
    return [
        (*p0, bow(p0, p1, c, bulge)),
        (*p1, 0.0),
        (*q1, bow(q1, q0, c, bulge)),
        (*q0, 0.0),
    ]


def scarf_outlines(
    s0: float, s1: float, at: float, depth: float, length: float, key: float
) -> tuple[list, list, tuple[float, float, float]]:
    """A keyed, stop-splayed scarf with undersquinted ends (*trait de
    Jupiter*) between ``s0`` and ``s1``: both outlines in (along, up)
    coordinates, and the key slot ``(at, low, high)``. The hooks pull against
    the key when the beam is in tension."""
    half, k = length / 2.0, key / 2.0
    e = 0.18 * depth
    q = 0.35 * e
    lo, hi = 0.38 * depth, 0.62 * depth
    p0, p1 = (at - half, depth), (at - half - q, depth - e)
    p4, p5 = (at + half + q, e), (at + half, 0.0)
    a = [(s0, 0.0), p5, p4, (at + k, hi), (at + k, lo), (at - k, lo), p1, p0, (s0, depth)]
    b = [(s1, 0.0), (s1, depth), p0, p1, (at - k, lo), (at - k, hi), (at + k, hi), p4, p5]
    return a, b, (at, lo, hi)


# --------------------------------------------------------------------------- #
# Parts
# --------------------------------------------------------------------------- #


class Timber(Part):
    """One member, drawn in frame coordinates: ``outline`` on ``face``,
    ``width`` thick, centred on the face (or ``offset`` from it). The part's
    own frame has Z along ``along`` (a 2D direction on the face). ``ease``
    rounds the long edges to that radius; joints cut later stay crisp."""

    def __init__(
        self,
        label: str,
        face: Face,
        outline: Outline,
        width: float,
        color: str = "#b98a55",
        along: Sequence[float] = (1.0, 0.0),
        offset: float = 0.0,
        material: str = "oak",
        ease: float = 0.0,
    ):
        super().__init__()
        self.label, self.color, self.material = label, color, material
        z = _unit(face.vec(*along))
        first = face.at(float(outline[0][0]), float(outline[0][1]), offset)
        self.R = np.column_stack([face.n, np.cross(z, face.n), z])
        self.origin = first
        self._lo = np.full(3, np.inf)
        self._hi = np.full(3, -np.inf)
        w0, w1 = offset - width / 2.0, offset + width / 2.0
        if ease > 0:
            self._eased(face, outline, w0, w1, float(ease))
        else:
            self.grow(face, outline, w0, w1)

    # -- shaping, all in frame coordinates ----------------------------------
    def _local(self, p: Sequence[float]) -> np.ndarray:
        return self.R.T @ (np.asarray(p, float) - self.origin)

    def _prism(self, face: Face, shape: Any, w0: float, w1: float, cut: bool) -> None:
        plane = plane_from_normal(
            self,
            origin=self._local(face.o),
            normal=self.R.T @ face.n,
            x_dir=self.R.T @ face.x,
        )
        sketch = Sketch(plane)
        self.add_operation(Extrusion(shape(sketch), float(w0), float(w1), cut=cut))

    def _eased(self, face: Face, outline: Outline, w0: float, w1: float, radius: float) -> None:
        """The plain member, then a rounding cutter run along both rims: one
        pass from sharp corner to sharp corner, carried on past the outside
        corners as a router would be."""
        coords, _ = _normalised(outline)
        loop = np.array(coords).reshape(-1, 2)
        self.grow(face, [tuple(p) for p in loop], w0, w1)
        out = 0.6 * radius
        # cutter section: (distance in from the edge, depth below the face)
        arc = [(radius * (1 - math.sin(a)), radius * (1 - math.cos(a))) for a in map(math.radians, (0, 30, 60, 90))]
        section = [(-out, -out), (radius, -out), *arc, (-out, radius)]
        for w, side in ((w0, 1.0), (w1, -1.0)):
            for path in _passes(loop, 3.0 * radius):
                shapes = []
                for p, m in path:
                    size = float(np.linalg.norm(m))
                    x = face.vec(*m) / size
                    plane = plane_from_normal(
                        self,
                        origin=self._local(face.at(p[0], p[1], w)),
                        normal=self.R.T @ np.cross(x, face.n * side),
                        x_dir=self.R.T @ x,
                    )
                    ring = [c for a, b in section for c in (a * size, b)]
                    shapes.append(CompactPolygon(Sketch(plane), ring, [0.0] * len(section)))
                self.add_operation(Loft(shapes, ruled=True, cut=True))

    def grow(self, face: Face, outline: Outline, w0: float, w1: float) -> None:
        coords, bulges = _normalised(outline)
        self._prism(face, lambda s: CompactPolygon(s, coords, bulges), w0, w1, False)
        for u, v in _sampled(coords, bulges):
            for w in (w0, w1):
                p = self._local(face.at(u, v, w))
                self._lo, self._hi = np.minimum(self._lo, p), np.maximum(self._hi, p)

    def cut(self, face: Face, outline: Outline, w0: float, w1: float) -> None:
        coords, bulges = _normalised(outline)
        self._prism(face, lambda s: CompactPolygon(s, coords, bulges), w0, w1, True)

    def bore(self, face: Face, u: float, v: float, diameter: float, w0: float, w1: float) -> None:
        self._prism(face, lambda s: Circle(Point(s, u, v), diameter / 2.0), w0, w1, True)

    def chamfer(
        self,
        p0: Sequence[float],
        p1: Sequence[float],
        n1: Sequence[float],
        n2: Sequence[float],
        size: float,
    ) -> None:
        """A stopped chamfer on the edge from ``p0`` to ``p1`` between the
        faces with outward normals ``n1`` and ``n2``."""
        a, b = _unit(n1), _unit(n2)
        p0, p1 = np.asarray(p0, float), np.asarray(p1, float)
        face = Face(p0, a, b)
        run = float((p1 - p0) @ face.n)
        self.cut(face, [(1, 1), (-size - 1, 1), (1, -size - 1)], min(0, run), max(0, run))

    def keep_box(self, lo: Sequence[float], hi: Sequence[float]) -> None:
        """Saw off everything outside a box of the frame (joint samples)."""
        big = 3.0e4
        for axis in range(3):
            n = np.eye(3)[axis]
            x = np.eye(3)[(axis + 1) % 3]
            face = Face(n * 0.0, x, np.cross(n, x))
            square = [(-big, -big), (big, -big), (big, big), (-big, big)]
            self.cut(face, square, hi[axis], hi[axis] + big)
            self.cut(face, square, lo[axis] - big, lo[axis])

    # -- data ----------------------------------------------------------------
    @property
    def stock(self) -> tuple[float, float, float]:
        """Smallest sawn stock the member is cut from: width, depth, length."""
        w, d, length = self._hi - self._lo
        return (min(w, d), max(w, d), length)

    def seat(self, name: str, interface: Interface, at, z_out, x) -> Any:
        """Bind an interface at a frame point; ``z_out`` leaves the wood."""
        anchor = make_anchor(
            name,
            tuple(self._local(at)),
            z_axis=tuple(self.R.T @ np.asarray(z_out, float)),
            x_axis=tuple(self.R.T @ np.asarray(x, float)),
        )
        return self.add_interface(interface, anchor)


def _passes(loop: np.ndarray, beyond: float) -> list[list[tuple[np.ndarray, np.ndarray]]]:
    """Cutter paths along a counter-clockwise polygon: (point, inward
    direction per unit of depth) from one corner sharper than 20 degrees to
    the next, ``beyond`` further at outside corners."""
    n = len(loop)
    edge = np.roll(loop, -1, axis=0) - loop
    edge = edge / np.linalg.norm(edge, axis=1)[:, None]
    into = np.column_stack([-edge[:, 1], edge[:, 0]])
    mitre = _inset(loop, 1.0) - loop
    before = np.roll(edge, 1, axis=0)
    turn = np.arctan2(before[:, 0] * edge[:, 1] - before[:, 1] * edge[:, 0], (before * edge).sum(axis=1))
    sharp = [k for k in range(n) if abs(turn[k]) > math.radians(20)] or [0, n // 2]
    out = []
    for a, b in zip(sharp, [*sharp[1:], sharp[0] + n]):
        path = [(loop[k % n], mitre[k % n]) for k in range(a, b + 1)]
        if turn[a] > 0:
            path[0] = (loop[a] - edge[a] * beyond, into[a])
        if turn[b % n] > 0:
            path[-1] = (loop[b % n] + edge[(b - 1) % n] * beyond, into[(b - 1) % n])
        out.append(path)
    return out


def _inset(loop: np.ndarray, distance: float) -> np.ndarray:
    """A counter-clockwise polygon moved inwards by ``distance``, corner by
    corner (it keeps its number of corners)."""
    before = loop - np.roll(loop, 1, axis=0)
    after = np.roll(loop, -1, axis=0) - loop
    n0, n1 = (np.column_stack([-e[:, 1], e[:, 0]]) / np.linalg.norm(e, axis=1)[:, None] for e in (before, after))
    return loop + (n0 + n1) * (distance / (1.0 + (n0 * n1).sum(axis=1)))[:, None]


def _sampled(coords: Sequence[float], bulges: Sequence[float]) -> Iterable[tuple[float, float]]:
    """Vertices plus points on the arcs (for the stock size)."""
    p = list(zip(coords[0::2], coords[1::2]))
    for (a, b), (c, d), k in zip(p, p[1:] + p[:1], bulges):
        yield a, b
        if not k:
            continue
        # centre from the bulge, then points along the sweep
        m = (1.0 / k - k) / 4.0 * 2.0
        cx = (a + c) / 2.0 - m * (d - b) / 2.0
        cy = (b + d) / 2.0 + m * (c - a) / 2.0
        t0, sweep = math.atan2(b - cy, a - cx), 4.0 * math.atan(k)
        r = math.hypot(a - cx, b - cy)
        for i in range(1, 8):
            t = t0 + sweep * i / 8.0
            yield cx + r * math.cos(t), cy + r * math.sin(t)


class Peg(Part):
    """A riven peg with a tapered point, driven from the ``entry`` side.

    Args:
        diameter: hole diameter it is made for.
        grip: wood it passes through.
        proud: length left standing at each end.
    """

    def __init__(self, diameter: float = 20.0, grip: float = 200.0, proud: float = 8.0,
                 tail: Optional[float] = None, color: str = "#6b4526"):
        super().__init__()
        self.label, self.material, self.color = "peg", "oak, riven", color
        self.diameter, self.grip = float(diameter), float(grip)
        tail = proud if tail is None else tail
        r = (diameter - PEG_CLEARANCE) / 2.0
        self.length = grip + proud + tail
        top, end = proud, -(grip + tail)
        c = min(2.0, proud / 2.0)
        point = min(6.0, max(2.0, tail))
        from cadbuildr.foundation import Lathe, Axis, Line  # local: only pegs turn

        sketch = Sketch(self.xz())
        pen = sketch.pencil
        # xz sketch: x is the radius, y runs along Z
        pen.move_to(0.0, end)
        for x, y in ((r - 2.0, end), (r, end + point), (r, top - c), (r - c, top), (0.0, top)):
            pen.line_to(x, y)
        axis = Axis(Line(Point(sketch, 0.0, 0.0), Point(sketch, 0.0, 1.0)))
        self.add_operation(Lathe(pen.close(), axis))
        anchor = make_anchor("shank", (0.0, 0.0, 0.0), z_down=True)
        self.shank = self.add_interface(PegShank(diameter=round(float(diameter), 3)), anchor)

    @property
    def stock(self) -> tuple[float, float, float]:
        return (self.diameter, self.diameter, self.length)


# --------------------------------------------------------------------------- #
# Builder
# --------------------------------------------------------------------------- #


class Framework:
    """Collects members, joints and pegs, then assembles them."""

    def __init__(self) -> None:
        self.members: dict[str, Timber] = {}
        self.pegs: list[tuple[Peg, Any, Timber]] = []
        #: (seat, shoulder, female, male, joint name)
        self.joints: list[tuple[Any, Any, Timber, Timber, str]] = []
        #: every connection ``build`` made, those that close a loop included
        self.connections: list[Any] = []

    # -- members -------------------------------------------------------------
    def timber(self, label: str, face: Face, outline: Outline, width: float, **kw: Any) -> Timber:
        if label in self.members:
            raise ValueError(f"two members are called {label!r}")
        t = Timber(label, face, outline, width, **kw)
        t.name.value = label
        t.paint(t.color)
        self.members[label] = t
        return t

    # -- joints --------------------------------------------------------------
    def mate(self, female: Timber, male: Timber, at, z_out, x, joint: str) -> int:
        """Record a joint: ``z_out`` points out of ``female`` at ``at``."""
        mark = len(self.joints) + 1
        kw = dict(joint=joint, mark=mark)
        z = np.asarray(z_out, float)
        seat = female.seat(f"seat {mark}", JointSeat(**kw), at, z, x)
        shoulder = male.seat(f"shoulder {mark}", JointShoulder(**kw), at, -z, x)
        self.joints.append((seat, shoulder, female, male, joint))
        return mark

    def tenon(
        self,
        male: Timber,
        female: Timber,
        face: Face,
        outline: Outline,
        thickness: float,
        *,
        pegs: Sequence[Sequence[float]] = (),
        peg: float = 20.0,
        span: Optional[Sequence[float]] = None,
        offset: float = 0.0,
        clearance: float = DEPTH_CLEARANCE,
        proud: float = 8.0,
        blind: bool = False,
        joint: str = "mortise and tenon",
    ) -> int:
        """A tenon on ``male`` and its mortise in ``female``.

        ``face``: origin on the shoulder, ``x`` along the female member's
        surface, ``y`` into its wood. ``outline`` starts with the two root
        corners at depth 0 and lists the rest deeper. ``pegs`` are (along,
        deep) positions; ``span`` is where a peg enters and leaves
        ``female``, measured along ``face.n``.
        """
        pts = [tuple(p) for p in outline]
        roots = [p for p in pts if abs(p[1]) < 1e-9]
        if len(roots) != 2:
            raise ValueError("a tenon outline has exactly two corners at depth 0")
        w0, w1 = offset - thickness / 2.0, offset + thickness / 2.0
        deepest = max(p[1] for p in pts)
        grown = _spliced(pts, roots, -ROOT)
        pocket = _spliced(pts, roots, -1.0)
        pocket = [(p[0], p[1] + clearance, *p[2:]) if abs(p[1] - deepest) < 1e-9 else p for p in pocket]
        male.grow(face, grown, w0, w1)
        female.cut(face, pocket, w0, w1)
        for u, v in pegs:
            if span is None:
                raise ValueError("pegs need span=(from, to) along face.n")
            self.peg(face, u, v, span, [female, male], peg, proud=proud, blind=blind)
        return self.mate(female, male, face.o, -face.y, face.x, joint)

    def peg(
        self,
        face: Face,
        u: float,
        v: float,
        span: Sequence[float],
        through: Sequence[Timber],
        diameter: float = 20.0,
        proud: float = 8.0,
        blind: bool = False,
    ) -> Peg:
        """Bore ``through`` along ``face.n`` from ``span[0]`` to ``span[1]``
        and drive a peg from the ``span[1]`` side (``blind``: it stops at
        ``span[0]`` inside the last member)."""
        lo, hi = min(span), max(span)
        for t in through:
            t.bore(face, u, v, diameter, lo - (0.5 if blind else diameter), hi + diameter)
        p = Peg(diameter, hi - lo, proud, tail=0.0 if blind else proud)
        n = len(self.pegs) + 1
        p.name.value = p.label = f"peg {n}"
        hole = through[0].seat(
            f"peg hole {n}", PegHole(diameter=round(float(diameter), 3)), face.at(u, v, hi), face.n, face.x
        )
        p.entry, p.axis, p.through = face.at(u, v, hi), face.n, list(through)
        self.pegs.append((p, hole, through[0]))
        p.paint(p.color)
        return p

    # -- result --------------------------------------------------------------
    def build(self, ground: Timber, assembly: Optional[Assembly] = None) -> Assembly:
        """Assemble every member and peg from ``ground`` outwards."""
        asm = assembly if assembly is not None else Assembly()
        asm.ground(ground, at=list(ground.origin), z_axis=tuple(ground.R[:, 2]), x_axis=tuple(ground.R[:, 0]))
        placed, pending = {id(ground)}, list(self.joints)
        while pending:
            # members first, loops as soon as both sides stand
            i = next((i for i, j in enumerate(pending) if id(j[2]) in placed or id(j[3]) in placed), None)
            if i is None:
                raise ValueError("not joined to the frame: " + ", ".join(sorted({j[3].label for j in pending})))
            seat, shoulder, female, male, _ = pending.pop(i)
            self.connections.append(asm.connect(seat, shoulder))
            placed |= {id(female), id(male)}
        loose = [m.label for m in self.members.values() if id(m) not in placed]
        if loose:
            raise ValueError("members without a joint: " + ", ".join(loose))
        for p, hole, _ in self.pegs:
            self.connections.append(asm.connect(hole, p.shank))
        return asm

    def pulled_apart(
        self,
        offsets: dict[str, Sequence[float]],
        lo: Sequence[float],
        hi: Sequence[float],
        pegs_out: float = 0.0,
        assembly: Optional[Assembly] = None,
    ) -> Assembly:
        """A joint as a sample: the members named in ``offsets``, sawn off
        outside the box ``lo .. hi`` and each moved by its offset, with the
        pegs that belong to them drawn ``pegs_out`` along their own axis."""
        asm = assembly if assembly is not None else Assembly()
        lo_, hi_ = np.asarray(lo, float), np.asarray(hi, float)
        for label, move in offsets.items():
            t = self.members[label]
            t.keep_box(lo_, hi_)
            at = t.origin + np.asarray(move, float)
            asm.ground(t, at=list(at), z_axis=tuple(t.R[:, 2]), x_axis=tuple(t.R[:, 0]))
        names = {id(self.members[k]): k for k in offsets}
        for p, _, _ in self.pegs:
            if not all(id(t) in names for t in p.through):
                continue
            if (p.entry < lo_ - 1).any() or (p.entry > hi_ + 1).any():
                continue
            at = p.entry + np.asarray(offsets[names[id(p.through[0])]], float) + p.axis * pegs_out
            asm.ground(p, at=list(at), z_axis=tuple(p.axis))
        return asm

    def cut_list(self) -> list[dict[str, Any]]:
        """Members grouped by stock size: name (without its trailing place),
        width, depth, length in mm, quantity, material."""
        rows: dict[tuple, dict[str, Any]] = {}
        for t in [*self.members.values(), *(p for p, _, _ in self.pegs)]:
            kind = t.label.split(" / ")[0] if isinstance(t, Timber) else "peg"
            w, d, length = (round(v) for v in t.stock)
            row = rows.setdefault(
                (kind, w, d, length),
                dict(name=kind, width=w, depth=d, length=length, quantity=0, material=t.material),
            )
            row["quantity"] += 1
        return sorted(rows.values(), key=lambda r: (r["name"] == "peg", r["name"], -r["length"]))


def _spliced(pts: Sequence[tuple], roots: Sequence[tuple], level: float) -> list[tuple]:
    """The outline with its root edge moved from depth 0 to ``level`` (the
    corners at depth 0 stay, so sloped flanks keep their slope)."""
    n = len(pts)
    i = next(i for i in range(n) if pts[i] in roots and pts[(i + 1) % n] in roots)
    a, b = pts[i], pts[(i + 1) % n]
    out = [pts[(i + 1 + k) % n] for k in range(n)]  # b ... a
    return [*out, (a[0], level), (b[0], level)]
