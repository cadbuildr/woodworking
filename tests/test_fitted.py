"""FittedRun (desk / storage wall), the straight kitchen and the fit-check report."""

import pytest

from cadbuildr.woodworking import FittedRun, FittedRunError, FittedUnit, UpperUnit
from cadbuildr.woodworking.fitted import FITTED_RULES, KNEE_WIDTH_MIN
from cadbuildr.woodworking.kitchen import (
    KITCHEN_RULES,
    Kitchen,
    KitchenError,
    Room,
    Service,
    Unit,
    fit_checks_html,
    fit_checks_markdown,
)
from cadbuildr.woodworking.report import checks_html, checks_markdown

DESK = [
    FittedUnit("tall", 600),
    FittedUnit("drawers", 450),
    FittedUnit("knee", 1100),
    FittedUnit("drawers", 450),
    FittedUnit("open", 600),
]


def codes(checks):
    return {c["code"] for c in checks if c["severity"] in ("error", "warning")}


def test_desk_wall_builds_clean():
    run = FittedRun(DESK, upper_units=[UpperUnit(1050, 600, 400, doors=0)], wall=3400)
    assert run.length == pytest.approx(3200)
    assert run.fit_checks() == []
    assert run.low_stretches() == [(600.0, 2600.0)]
    assert len(run.tops) == 1
    assert len(run.carcasses) == 5  # 4 floor carcasses + 1 upper unit
    names = {n for r in run.cut_list() for n in r.names}
    assert "top_1" in names and any(n.startswith("plinth_") for n in names)


def test_desk_wall_bom_lists_hardware():
    rows = FittedRun(DESK).bom()
    cats = {r["category"] for r in rows}
    assert {"Hinges", "Drawer runners"} <= cats
    pairs = sum(r["quantity"] for r in rows if r["category"] == "Drawer runners")
    assert pairs == 6  # two 3-drawer pedestals, one pair per drawer


def test_knee_without_support_is_an_error():
    run = FittedRun([FittedUnit("knee", 1000), FittedUnit("drawers", 450)])
    assert "fitted.top_span" in codes(run.fit_checks())


def test_narrow_knee_and_long_run_flagged():
    run = FittedRun(
        [FittedUnit("drawers", 450), FittedUnit("knee", KNEE_WIDTH_MIN - 100),
         FittedUnit("drawers", 450)],
        wall=1000,
    )  # fmt: skip
    got = codes(run.fit_checks())
    assert {"fitted.knee", "fitted.run_length"} <= got


def test_unknown_kind_rejected():
    with pytest.raises(FittedRunError):
        FittedRun([FittedUnit("sofa", 600)])


def test_straight_kitchen():
    k = Kitchen(
        Room(2400, services=(Service("water", "A", 900), Service("waste", "A", 900))),
        [Unit("drawers", 600), Unit("sink", 600), Unit("hob", 600), Unit("drawers", 600)],
        show_room=True,
    )
    assert k.straight and k.runs == "A"
    assert "kitchen.corner" not in codes(k.fit_checks())
    assert set(k.worktop_parts) == {"A"}
    assert k.bom()


def test_straight_kitchen_refuses_blind_corner_and_wall_b():
    with pytest.raises(KitchenError):
        Kitchen(Room(2400), [Unit("blind-corner", 1000), Unit("drawers", 600)])


def test_reports():
    run = FittedRun([FittedUnit("knee", 1000), FittedUnit("drawers", 450)])
    checks = run.fit_checks()
    md = checks_markdown(checks, "Desk wall", FITTED_RULES)
    assert "fitted.top_span" in md and "| Rule |" in md
    html = checks_html(checks, "Desk wall", "sub", FITTED_RULES)
    assert html.startswith("<!DOCTYPE html>") and "fitted.knee" in html
    k = Kitchen(Room(1800), [Unit("drawers", 600), Unit("base", 600)])
    assert "Rules checked" in fit_checks_html(k, k.fit_checks(), "K")
    assert set(KITCHEN_RULES) <= set(fit_checks_markdown(k, [], "K").split("`"))
