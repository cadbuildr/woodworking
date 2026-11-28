"""Screwed board-on-rail joints — the slat-construction primitive.

Mortise-and-tenon (``joints`` / ``interfaces``) cuts wood into wood.
Slat construction is different: a flat board lies ACROSS rails and is
pulled down with countersunk wood screws through its broad face — the
vocabulary of decks, fences, and Adirondack-style chairs.

``screwed_overlap`` is that operation for ONE board-rail crossing:
optionally mate the board flat onto the rail (``join=True``, exactly
once per board — a slat spanning several rails is PLACED by its first
crossing and only SCREWED at the rest with ``join=False``), then for
each screw position drill the clearance hole through the board, a
pilot into the rail, and place a real screw part. Any screw honoring
the stdlib contract works (``body_radius``/``body_height`` +
``head_seat`` anchor, fully-embedded seat = head top) — stdlib's
``WoodScrew`` is the natural choice.
"""

from __future__ import annotations

import math
from typing import Any, Callable, Literal, Optional

from cadbuildr.foundation import (
    Assembly,
    Connection,
    CounterSinkHole,
    Hole,
    PartModifier,
    RigidJoint,
)
from cadbuildr.foundation.library import Num, operation

from .beam import Beam

PILOT_FACTOR = 0.7  # pilot radius = factor * screw shank radius


def _clearance_hole(entry: Any, screw: Any, depth: float, clearance: float) -> Any:
    """Clearance bore through the board, countersunk when the screw declares
    a head (``head_radius``; cone depth ``head_height`` or an 82° cone).

    Without the countersink the conical head interpenetrates the board and
    renders as z-fighting crescents around the screw. The radial
    ``clearance`` keeps bore and recess a hair wider than shank and head, so
    no coincident faces.
    """
    radius = screw.body_radius + clearance
    head_radius = getattr(screw, "head_radius", None)
    if not head_radius:
        return Hole(anchor=entry, radius=radius, depth=depth)
    cone_depth = getattr(screw, "head_height", None) or (
        (head_radius - screw.body_radius) / math.tan(math.radians(41.0))
    )
    half_angle = math.atan((head_radius - screw.body_radius) / cone_depth)
    return CounterSinkHole(
        anchor=entry,
        radius=radius,
        depth=depth,
        csink_radius=head_radius + clearance,
        csink_angle_deg=2.0 * math.degrees(half_angle),
    )


@operation(category="Fastening/Screws", name="Screwed board on rail")
def screwed_overlap(
    assembly: Assembly,
    board: Beam,
    rail: Beam,
    at_board: Optional[float] = None,
    at_rail: Optional[float] = None,
    cross: bool = True,
    join: bool = True,
    rail_face: Literal["px", "nx", "py", "ny"] = "py",
    flip: bool = False,
    screw_factory: Optional[Callable[[], Any]] = None,
    n_screws: int = 2,
    screw_pitch: Optional[float] = None,
    clearance: Num(min=0, max=2, step=0.05) = 0.3,
) -> Connection:
    """Fasten ``board`` flat onto ``rail`` at one crossing.

    Args:
        at_board / at_rail: crossing centers, mm along each part
            (default: mid-length).
        cross: rotate 90° so the board runs perpendicular to the rail
            (the deck/slat default); ``False`` lays them parallel.
        rail_face: which rail face the board seats on (``px``/``nx``/
            ``py``/``ny``) — pick the face that points where the board
            should lie (up for a deck, forward for a backrest).
        flip: reverse the board's run direction at the crossing (which
            way its far end points).
        join: place the board with a rigid mate at this crossing. A part
            may be placed only once — for a slat spanning several rails,
            keep the default on the FIRST crossing and pass
            ``join=False`` for the others: a joint-less connection that
            only drills and screws.
        screw_factory: zero-arg callable returning a fresh screw part per
            position (e.g. ``lambda: WoodScrew("8", 32)``). Omit for a
            geometry-only mate.
        n_screws: screws in the row, centered on the crossing along the
            RAIL's run.
        screw_pitch: spacing between screws (mm). Default: a quarter of the
            seat (6–24 mm from the center), i.e. a pair spread across it.
        clearance: clearance-hole radius margin in the board (mm).

    Returns the crossing's Connection: the rigid mate (``join=True``, or
    none with ``join=False``) plus the clearance holes and pilots. Each
    screw is placed by its own connection on its entry anchor.
    """
    if at_board is None:
        at_board = board.length / 2.0
    if at_rail is None:
        at_rail = rail.length / 2.0
    if not join and screw_factory is None:
        raise ValueError("screwed_overlap with join=False needs a screw_factory.")
    # Crossing centers must lie ON the parts. Without this, swapped
    # at_board/at_rail arguments silently put screws and bores in thin
    # air (an unfastened joint that renders as a floating screw — the
    # adirondack high-rail bug, 2026-07-20).
    if not 0.0 <= at_board <= board.length:
        raise ValueError(
            f"at_board={at_board:g} is outside the board (length "
            f"{board.length:g}). at_board runs along the BOARD being "
            "fastened; did you swap at_board and at_rail?"
        )
    if not 0.0 <= at_rail <= rail.length:
        raise ValueError(
            f"at_rail={at_rail:g} is outside the rail (length "
            f"{rail.length:g}). at_rail runs along the RAIL being screwed "
            "into; did you swap at_board and at_rail?"
        )

    joint = None
    if join:
        seat_board = board.anchor("face_ny").offset(
            [at_board, 0.0, 0.0], name="screwseat"
        )
        seat_rail = rail.anchor(f"face_{rail_face}").offset(
            [at_rail, 0.0, 0.0], name="screwseat"
        )
        angle = (math.pi / 2.0 if cross else 0.0) + (math.pi if flip else 0.0)
        parent = seat_rail.rotated(angle, name="screwseat_rot") if angle else seat_rail
        joint = RigidJoint(parent_anchor=parent, child_anchor=seat_board)

    if screw_factory is None:
        connection = Connection(joint=joint)
        assembly.add_connection(connection)
        return connection

    screws = [screw_factory() for _ in range(n_screws)]
    screw = screws[0]
    if screw_pitch is None:
        seat_run = board.width if cross else min(board.length, rail.length)
        screw_pitch = 2.0 * max(min(seat_run / 4.0, 24.0), 6.0)
    first = -(n_screws - 1) / 2.0 * screw_pitch
    for off in (first, -first):
        pilot_pos = at_rail + off
        if not 0.0 <= pilot_pos <= rail.length:
            raise ValueError(
                f"{n_screws} screws at pitch {screw_pitch:g} put a pilot at "
                f"{pilot_pos:g} along the rail, outside its length "
                f"({rail.length:g})."
            )

    # The row runs along the rail. Entries sit on the board's TOP face:
    # after the 90° cross mate the rail's run is the board's width axis
    # (face-frame local y); parallel mates keep it along the board's length.
    if cross:
        entry_0 = board.anchor("face_py").offset(
            [at_board, first, 0.0], name="screw_entry"
        )
        entries = entry_0.linear_pattern(
            n_screws, screw_pitch, direction=(0.0, 1.0, 0.0)
        )
    else:
        entry_0 = board.anchor("face_py").offset(
            [at_board + first, 0.0, 0.0], name="screw_entry"
        )
        entries = entry_0.linear_pattern(n_screws, screw_pitch)
    pilot_0 = rail.anchor(f"face_{rail_face}").offset(
        [at_rail + first, 0.0, 0.0], name="pilot"
    )
    pilots = pilot_0.linear_pattern(n_screws, screw_pitch)

    pilot_depth = max(screw.body_height - board.height + 2.0, 3.0)
    connection = Connection(
        joint=joint,
        modifiers=[
            # Clearance through the board + head countersink...
            PartModifier(
                anchor=entry_0,
                operations=[
                    _clearance_hole(e, screw, board.height + clearance, clearance)
                    for e in entries
                ],
            ),
            # ...pilot into the rail beneath.
            PartModifier(
                anchor=pilot_0,
                operations=[
                    Hole(
                        anchor=p,
                        radius=PILOT_FACTOR * screw.body_radius,
                        depth=pilot_depth,
                    )
                    for p in pilots
                ],
            ),
        ],
    )
    assembly.add_connection(connection)
    for entry, part in zip(entries, screws):
        assembly.add_connection(
            Connection(
                joint=RigidJoint(
                    parent_anchor=entry, child_anchor=part.anchor("head_seat")
                )
            )
        )
    return connection


# --------------------------------------------------------------------------- #
# Pocket-hole joinery
# --------------------------------------------------------------------------- #

# Stock thickness (mm, upper bound) -> recommended pocket screw length (mm),
# after the pocket-hole jig makers' charts (1/2" stock: 1" screws, 3/4": 1-1/4",
# 1-1/2": 2-1/2").
POCKET_SCREW_LENGTHS: tuple[tuple[float, float], ...] = (
    (17.0, 25.0),
    (22.0, 32.0),
    (28.0, 38.0),
    (32.0, 51.0),
    (40.0, 64.0),
)
POCKET_BORE_DIAMETER = 9.5  # stepped drill: pocket (counterbore) diameter
POCKET_PILOT_DIAMETER = 4.0  # stepped drill: pilot diameter


def pocket_screw_length(thickness: float) -> float:
    """Recommended pocket screw length (mm) for stock of ``thickness`` mm."""
    for limit, length in POCKET_SCREW_LENGTHS:
        if thickness <= limit:
            return length
    raise ValueError(
        f"No pocket screw for {thickness:g} mm stock: pocket holes are for "
        f"stock up to {POCKET_SCREW_LENGTHS[-1][0]:g} mm — use a mortise & "
        "tenon or bolts for heavier timber"
    )


def pocket_hole_ops(
    end_board: Beam,
    end: str = "b",
    pocket_face: str = "ny",
    n_screws: int = 2,
    angle_deg: float = 15.0,
):
    """The stepped pocket holes a pocket-hole jig drills in ``end_board``.

    Returns ``(end_anchor, operations, exits, stop, exits_fn)``: the holes
    (a 9.5 mm pocket stopping short of the end, a 4 mm pilot exiting the
    end grain at mid-thickness), one exit anchor per screw (+Z along the
    screw, out of the end grain), the wood left under the pocket floor
    along the axis, and ``exits_fn(frame, tag)`` that lays the same exits
    out on another frame (the mating face). Shared by :func:`pocket_screw`
    and the ``Butt`` joinery interface (``fastener="pocket"``).
    """
    t = float(end_board.height)
    angle = math.radians(angle_deg)
    # Along the screw axis: from the pocket face to the exit at mid-thickness
    # on the end grain, and the wood left between the pocket floor and the end.
    run = (t / 2.0) / math.sin(angle)
    stop = min(0.45 * run, 12.0)
    outside = 12.0  # the drill starts above the face: full oblong pocket

    end_anchor = end_board.anchor(f"end_{end}")
    # Pockets on -Y (ny) drill toward +Y as they run to the end. In end-anchor
    # coordinates end_a's Y is the beam's -Y (z_down), hence the y_sign.
    y_sign = 1.0 if end == "b" else -1.0
    side = 1.0 if pocket_face == "ny" else -1.0
    tilt = -side * y_sign * angle

    width = float(end_board.width)
    pitch = width / n_screws
    xs = [-width / 2.0 + (i + 0.5) * pitch for i in range(n_screws)]

    def _exits(frame: Any, tag: str) -> list[Any]:
        # +Z of each exit anchor = the screw direction, out of the end grain.
        return [
            frame.offset([x, 0.0, 0.0], name=f"{tag}{i}").rotated(
                tilt, axis=[1.0, 0.0, 0.0], name=f"{tag}{i}_tilt"
            )
            for i, x in enumerate(xs)
        ]

    exits = _exits(end_anchor, "pocket_exit")
    pocket_ops = []
    for e in exits:
        pocket_ops.append(
            Hole(anchor=e, radius=POCKET_PILOT_DIAMETER / 2.0, depth=run + 1.0)
        )
        mouth = e.offset([0.0, 0.0, -(run + outside)], name="pocket_mouth").flipped(
            name="pocket_mouth_in"
        )
        pocket_ops.append(
            Hole(
                anchor=mouth,
                radius=POCKET_BORE_DIAMETER / 2.0,
                depth=outside + run - stop,
            )
        )
    return end_anchor, pocket_ops, exits, stop, _exits


@operation(category="Fastening/Pocket holes", name="Pocket-hole screws")
def pocket_screw(
    assembly: Assembly,
    end_board: Beam,
    face_board: Beam,
    face: Literal["px", "nx", "py", "ny"] = "px",
    at: Optional[float] = None,
    end: Literal["a", "b"] = "b",
    pocket_face: Literal["ny", "py"] = "ny",
    n_screws: int = 2,
    angle_deg: Num(min=10, max=20, step=0.5, unit="deg") = 15.0,
    screw_factory: Optional[Callable[[], Any]] = None,
    join: bool = True,
) -> Connection:
    """Butt ``end_board``'s end against ``face_board`` and fasten it with
    angled screws driven from pockets in ``end_board``'s back face — the
    face-frame / cabinet-carcass joint.

    Each pocket is the stepped-drill hole a pocket-hole jig makes: a
    9.5 mm pocket stopping short of the end, a 4 mm pilot exiting the end
    grain at mid-thickness, the screw continuing into ``face_board``.

    Args:
        face: which face of ``face_board`` the end butts against.
        at: millimeters along ``face_board`` (default: mid-length).
        end: which end of ``end_board`` is joined.
        pocket_face: the broad face of ``end_board`` that gets the pockets
            (the hidden one: ``ny`` is a Board's ``bottom()``).
        n_screws: screws across the board width.
        angle_deg: drilling angle from the face (jigs use 15°).
        screw_factory: zero-arg callable making one screw per pocket
            (``lambda: WoodScrew("8", pocket_screw_length(19))``). Omit for
            the holes only.
        join: place ``end_board`` with this joint. ``False`` only drills
            and screws (the board is placed by another joint).
    """
    if at is None:
        at = face_board.length / 2.0
    if not 0.0 <= at <= face_board.length:
        raise ValueError(
            f"pocket_screw: at={at:g} is outside face_board (length "
            f"{face_board.length:g}); did you swap end_board and face_board?"
        )
    if n_screws < 1:
        raise ValueError("pocket_screw needs at least one screw")
    if not join and screw_factory is None:
        raise ValueError("pocket_screw with join=False needs a screw_factory.")
    t = float(end_board.height)
    if t < 12.0:
        raise ValueError(
            f"pocket_screw: {t:g} mm stock is too thin for a pocket hole "
            "(12 mm minimum) — glue and pin it, or use a biscuit"
        )
    end_anchor, pocket_ops, exits, stop, _exits = pocket_hole_ops(
        end_board, end, pocket_face, n_screws, angle_deg
    )
    seat = face_board.anchor(f"face_{face}").offset([at, 0.0, 0.0], name="pocket")
    xs = exits

    screws = [screw_factory() for _ in xs] if screw_factory is not None else []
    modifiers = [PartModifier(anchor=end_anchor, operations=pocket_ops)]
    if screws:
        # The face board sees the end anchor's frame as its seat flipped
        # (rigid mates are face to face, 180° about X).
        face_exits = _exits(seat.flipped(name="pocket_end"), "pocket_face")
        bite = max(screws[0].body_height - stop, 1.0)
        modifiers.append(
            PartModifier(
                anchor=seat,
                operations=[
                    Hole(
                        anchor=e.flipped(name="pocket_pilot"),
                        radius=PILOT_FACTOR * screws[0].body_radius,
                        depth=bite,
                    )
                    for e in face_exits
                ],
            )
        )
    connection = Connection(
        joint=(
            RigidJoint(parent_anchor=seat, child_anchor=end_anchor) if join else None
        ),
        modifiers=modifiers,
    )
    assembly.add_connection(connection)
    for e, screw in zip(exits, screws):
        # Head on the pocket floor, shank along the axis toward the end.
        floor = e.offset([0.0, 0.0, -stop], name="pocket_floor").flipped(
            name="pocket_head"
        )
        assembly.add_connection(
            Connection(
                joint=RigidJoint(
                    parent_anchor=floor, child_anchor=screw.anchor("head_seat")
                )
            )
        )
    return connection
