"""Timber framing: joints cut both members, loops close, stock is right."""

import math

import pytest

from cadbuildr.foundation.dag_utils import show_dag
from cadbuildr.woodworking.timber import (
    Face,
    Framework,
    bow,
    rect,
    scarf_outlines,
)

FRONT = Face((0, 0, 0), (1, 0, 0), (0, 0, 1))


def _frame(braced: bool = True) -> Framework:
    fr = Framework()
    post = fr.timber("post", FRONT, [(-90, 0), (90, 0), (90, 2400), (-90, 2400)], 180, along=(0, 1))
    beam = fr.timber("beam", FRONT, [(90, 2000), (1500, 2000), (1500, 2200), (90, 2200)], 160)
    end = FRONT.sub((90, 2100), (0, 1), (-1, 0))
    fr.tenon(beam, post, end, rect(-70, 70, 120), 45, pegs=[(-35, 55), (35, 55)], span=(-90, 90), joint="beam tenon")
    if braced:
        brace = fr.timber("brace", FRONT, [(90, 1200), (890, 2000), (740, 2000), (90, 1350)], 80)
        fr.tenon(brace, post, FRONT.sub((90, 1275), (0, 1), (-1, 0)), rect(-60, 60, 80), 40, joint="brace tenon")
        fr.tenon(brace, beam, FRONT.sub((815, 2000), (1, 0), (0, 1)), rect(-60, 60, 80), 40, joint="brace tenon")
    return fr


def test_one_call_cuts_both_members_and_bores_the_pegs():
    fr = _frame(braced=False)
    assert len(fr.pegs) == 2
    assert all(len(m.operations) > 1 for m in fr.members.values())


def test_a_braced_corner_closes_its_loop():
    fr = _frame()
    asm = fr.build(fr.members["post"])
    assert len(fr.connections) == len(fr.joints) + len(fr.pegs)
    assert len(asm.joints) == len(fr.members) + len(fr.pegs) - 1  # one mate places each part
    assert [i for i in asm.check() if i.get("severity") == "error"] == []
    assert show_dag(asm)["DAG"]


def test_cut_list_counts_tenons_in_the_length():
    rows = {r["name"]: r for r in _frame().cut_list()}
    assert rows["post"]["length"] == pytest.approx(2400, abs=1)
    assert rows["beam"]["length"] == pytest.approx(1410 + 120, abs=1)
    assert rows["peg"]["quantity"] == 2


def test_names_are_unique():
    fr = _frame()
    with pytest.raises(ValueError):
        fr.timber("post", FRONT, rect(0, 10, 10), 10)


def test_scarf_halves_share_the_key_slot():
    a, b, (at, lo, hi) = scarf_outlines(0, 6000, 3000, 200, 900, 40)
    assert (at + 20, hi) in a and (at + 20, hi) in b
    assert (at - 20, lo) in a and (at - 20, lo) in b
    assert lo < 100 < hi


def test_bow_goes_towards_the_target():
    assert bow((0, 0), (10, 0), (5, 50), 0.2) == -bow((0, 0), (10, 0), (5, -50), 0.2)
    assert math.isclose(abs(bow((0, 0), (10, 0), (5, 50), 0.2)), 0.2)


def test_eased_member_keeps_its_stock_size():
    fr = Framework()
    leg = fr.timber("leg", FRONT, [(0, 0), (40, 0, 0.1), (60, 800), (20, 800, -0.1)], 34, along=(0, 1), ease=4)
    w, d, length = leg.stock
    assert w == pytest.approx(34) and length == pytest.approx(800, abs=0.5) and d > 60
