"""The chair example holds together: every screw bites, no two boards overlap."""

import itertools
import runpy
from pathlib import Path

import numpy as np
import pytest

import cadbuildr.foundation as foundation
from cadbuildr.foundation.math_utils import (
    quaternion_rotate_vector,
    tf_relative_to_frame,
)
from cadbuildr.stdlib.fasteners import WoodScrew
from cadbuildr.woodworking import Beam

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "adirondack_chair.py"
MIN_BITE = 10.0


@pytest.fixture
def chair(monkeypatch):
    """The boards and the screws of the example, as (part, rotation, position)."""
    made = {Beam: [], WoodScrew: []}
    for cls, parts in made.items():
        original = cls.__init__

        def record(self, *args, _original=original, _parts=parts, **kwargs):
            _original(self, *args, **kwargs)
            if not any(part is self for part in _parts):
                _parts.append(self)

        monkeypatch.setattr(cls, "__init__", record)
    monkeypatch.setattr(foundation, "show", lambda *args, **kwargs: None)
    runpy.run_path(str(EXAMPLE))
    return tuple([_placed(part) for part in parts] for parts in made.values())


def _placed(part):
    position, quaternion = tf_relative_to_frame(part.frame)
    columns = [
        quaternion_rotate_vector(quaternion, axis) for axis in np.eye(3).tolist()
    ]
    return part, np.array(columns).T, np.array(position)


def _box(beam):
    half = np.array([beam.width / 2, beam.height / 2])
    return np.array([-half[0], -half[1], 0.0]), np.array(
        [half[0], half[1], beam.length]
    )


def _bounds(placed):
    beam, rotation, position = placed
    corners = [
        rotation @ np.array(c) + position for c in itertools.product(*zip(*_box(beam)))
    ]
    return np.min(corners, axis=0), np.max(corners, axis=0)


def test_every_screw_bites_into_a_second_board(chair):
    boards, screws = chair
    assert len(screws) > 60
    for screw, rotation, position in screws:
        # The screw's axis is its local Z: point at 0, head at body_height.
        steps = np.arange(0.5, screw.body_height, 1.0)
        points = position + steps[:, None] * rotation[:, 2]
        held = []
        for board, board_rotation, board_position in boards:
            local = (points - board_position) @ board_rotation
            lo, hi = _box(board)
            held.append(np.all((local > lo) & (local < hi), axis=1).sum())
        held = sorted((n for n in held if n), reverse=True)
        assert len(held) == 2 and held[1] >= MIN_BITE, (held, points[-1])
        assert sum(held) >= len(steps) - 1, ("the point sticks out", points[0])


def test_boards_do_not_overlap_and_the_chair_is_symmetric(chair):
    bounds = [_bounds(placed) for placed in chair[0]]
    for (a_lo, a_hi), (b_lo, b_hi) in itertools.combinations(bounds, 2):
        depth = np.min(np.minimum(a_hi, b_hi) - np.maximum(a_lo, b_lo))
        assert depth < 0.01, (a_lo, a_hi, b_lo, b_hi)
    assert min(lo[2] for lo, _ in bounds) > -0.01
    assert sum(abs(lo[2]) < 0.01 for lo, _ in bounds) == 4  # four feet on the ground

    # The chair looks along -Y: its left and right sides mirror across X.
    span = min(lo[0] for lo, _ in bounds) + max(hi[0] for _, hi in bounds)
    boxes = sorted([*lo.round(1) + 0.0, *hi.round(1) + 0.0] for lo, hi in bounds)
    mirrored = sorted(
        [*np.round([span - hi[0], lo[1], lo[2], span - lo[0], hi[1], hi[2]], 1) + 0.0]
        for lo, hi in bounds
    )
    assert boxes == mirrored
