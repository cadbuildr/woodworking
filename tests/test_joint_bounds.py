"""Joint positions must intersect the stock — the "mortise vertices: 0" class.

A cloud chair run requested ``mortise_and_tenon(..., at=650)`` on a 450 mm
leg: the library silently cut the pocket in thin air and mated the rail off
the stock, and the first downstream consumer that selected geometry in the
joint region got an empty set (``min() arg is an empty sequence``). Same
class as the fastened.py floating-screw bug (0.2.2): positions along a part
must land ON the part, validated at the joint call, never downstream.
"""

import pytest

from cadbuildr.foundation import Assembly
from cadbuildr.foundation.dag_utils import show_dag
from cadbuildr.foundation.math_utils import tf_relative_to_frame

from cadbuildr.woodworking import (
    Beam,
    butt_joint,
    cross_lap,
    dado_joint,
    doweled_butt,
    mortise_and_tenon,
)


def _t_frame(assembly):
    leg = Beam(45, 45, 450)
    rail = Beam(45, 45, 350)
    assembly.add_component(leg)
    return leg, rail


def test_mortise_off_the_beam_raises():
    """The wooden-chair crash: mortise requested past the leg's end."""
    assembly = Assembly()
    leg, rail = _t_frame(assembly)
    with pytest.raises(ValueError, match="does not intersect"):
        mortise_and_tenon(assembly, rail, leg, face="px", at=650)


def test_mortise_negative_at_raises():
    assembly = Assembly()
    leg, rail = _t_frame(assembly)
    with pytest.raises(ValueError, match="does not intersect"):
        mortise_and_tenon(assembly, rail, leg, face="px", at=-30)


def test_mortise_error_names_joint_and_beams():
    """The message must be actionable: joint, position, beam, and the swap hint."""
    assembly = Assembly()
    leg, rail = _t_frame(assembly)
    with pytest.raises(ValueError) as err:
        mortise_and_tenon(assembly, rail, leg, face="px", at=650)
    message = str(err.value)
    assert "mortise_and_tenon" in message
    assert "at=650" in message
    assert "450" in message  # the mortise beam's length
    assert "swap" in message  # hint: tenon_beam / mortise_beam order


def test_mortise_inside_overlap_still_works():
    """Chair-like valid call: joint requested ON the leg — no regression."""
    assembly = Assembly()
    leg, rail = _t_frame(assembly)
    leg_ops, rail_ops = len(leg.operations), len(rail.operations)
    mortise_and_tenon(assembly, rail, leg, face="px", at=225)

    # Pocket cut into the leg, 4 shoulder cuts on the rail, rigid placement.
    assert len(leg.operations) == leg_ops + 1
    assert len(rail.operations) == rail_ops + 4
    assert len(assembly.joints) == 1
    # The tenon shoulder actually seats on the leg's face (x = 22.5) at the
    # requested height — the joint region intersects both beams.
    t_end_b, _ = tf_relative_to_frame(rail.anchor("end_b").frame, assembly.frame)
    assert t_end_b[2] == pytest.approx(225.0)
    assert -22.5 < t_end_b[0] < 22.5  # tenon tip inside the leg
    assert show_dag(assembly)["DAG"]


def test_cross_lap_off_beam_raises():
    assembly = Assembly()
    a = Beam(45, 45, 600)
    b = Beam(45, 45, 600)
    assembly.add_component(a)
    with pytest.raises(ValueError, match="does not intersect"):
        cross_lap(assembly, a, b, at_a=700, at_b=300)
    with pytest.raises(ValueError, match="does not intersect"):
        cross_lap(assembly, a, b, at_a=200, at_b=-10)


def test_dado_off_wall_raises():
    assembly = Assembly()
    wall = Beam(20, 300, 800)
    shelf = Beam(20, 250, 400)
    assembly.add_component(wall)
    with pytest.raises(ValueError, match="does not intersect"):
        dado_joint(assembly, shelf, wall, face="px", at=900)


def test_butt_off_beam_raises():
    assembly = Assembly()
    leg, rail = _t_frame(assembly)
    with pytest.raises(ValueError, match="does not intersect"):
        butt_joint(assembly, rail, leg, face="px", at=460)


def test_doweled_butt_off_beam_raises():
    assembly = Assembly()
    leg, rail = _t_frame(assembly)
    with pytest.raises(ValueError, match="does not intersect"):
        doweled_butt(assembly, rail, leg, face="px", at=460)
