"""Small geometry helpers: where a part-local point lands in an assembly,
and the solid volume of axis-aligned stock from foundation's extents
estimate (exact for boxes minus rectangular grooves, rabbets and notches)."""

from __future__ import annotations

from typing import Any, Sequence

import numpy as np


def world_point(assembly: Any, part: Any, p_local: Sequence[float]) -> np.ndarray:
    """``p_local`` (mm, in ``part``'s frame) expressed in ``assembly``'s frame."""
    from cadbuildr.foundation.math_utils import (
        quaternion_rotate_vector,
        tf_relative_to_frame,
    )

    t, q = tf_relative_to_frame(part.frame, assembly.frame)
    return np.array(quaternion_rotate_vector(q, list(p_local))) + np.array(t)


def world_axis(assembly: Any, part: Any, v_local: Sequence[float]) -> np.ndarray:
    """Direction ``v_local`` of ``part`` expressed in ``assembly``'s frame."""
    return world_point(assembly, part, v_local) - world_point(assembly, part, (0, 0, 0))


def boxed_volume(part: Any) -> float:
    """Volume (mm³) of the union of foundation's extent boxes for ``part``.

    Foundation carves straight rectangular cuts exactly out of the boxes
    built before them, so for stock with grooves, rabbets and notches this
    is the true solid volume; holes and non-rectangular cuts are ignored
    (an upper bound). Boxes are made disjoint by the carve, so they sum."""
    from cadbuildr.foundation.interference import estimate_part_extents

    ext = estimate_part_extents(part)
    if not ext.known:
        raise ValueError(f"extents unknown: {ext.unknown}")
    return float(sum(b.volume for b in ext.boxes))


def bounds(part: Any) -> tuple[np.ndarray, np.ndarray]:
    """Part-local bounding box (lo, hi) from foundation's extents estimate."""
    from cadbuildr.foundation.interference import estimate_part_extents

    ext = estimate_part_extents(part)
    corners = np.vstack([b.corners() for b in ext.boxes])
    return corners.min(axis=0), corners.max(axis=0)


def sub_anchor(
    sub: Any,
    part: Any,
    position: Sequence[float],
    z_axis: Sequence[float],
    x_axis: Sequence[float],
    name: str,
) -> Any:
    """Add an anchor to the sub-assembly ``sub`` at a pose given in the
    frame of one of its (already placed) parts, and return it.

    A sub-assembly is placed in its parent by a joint on one of its OWN
    anchors; this puts that anchor exactly on a part feature (a door's
    inside face, a drawer box's front edge) without coordinates typed by
    hand."""
    from cadbuildr.foundation import make_anchor

    o = world_point(sub, part, (0.0, 0.0, 0.0))
    p = world_point(sub, part, position)
    z = world_point(sub, part, np.add(position, z_axis)) - p
    x = world_point(sub, part, np.add(position, x_axis)) - p
    del o
    return sub.add_anchor(
        make_anchor(name, tuple(float(v) for v in p), z_axis=tuple(z), x_axis=tuple(x))
    )


def drilled_holes(part: Any) -> list[tuple[float, float]]:
    """``(radius, depth)`` of every round hole drilled in ``part``: cut
    extrusions of a single circle (what ``Hole`` expands to)."""
    out = []
    for op in getattr(part, "operations", []) or []:
        if type(op).__name__ != "Extrusion" or not bool(
            getattr(op.cut, "value", op.cut)
        ):
            continue
        shapes = op.shape if isinstance(op.shape, list) else [op.shape]
        if len(shapes) == 1 and type(shapes[0]).__name__ == "Circle":
            r = float(getattr(shapes[0].radius, "value", shapes[0].radius))
            depth = abs(float(op.end.value) - float(op.start.value))
            out.append((r, depth))
    return out
