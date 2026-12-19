"""Kitchen planner on the generic EU grid: placement, fit checks, hardware
systems driving the boring, cut list and BOM."""

import pytest
from cadbuildr.woodworking import Carcass
from cadbuildr.woodworking.kitchen import (
    Kitchen,
    KitchenError,
    Opening,
    Room,
    Service,
    Unit,
    WallUnit,
    bom_markdown,
    cabinet_system,
    cut_list_csv,
)
from cadbuildr.woodworking.kitchen import standards as S
from cadbuildr.woodworking.systems import (
    HardwareSystemError,
    HingeSystem,
    hinge_system,
    register_hinge_system,
    runner_system,
)

ROOM = Room(
    wall_a=3600, wall_b=2800, ceiling=2500,
    windows_b=[Opening(1150, 1000, 1050, 1100)],
    services=[Service("water", "B", 1650), Service("waste", "B", 1650)],
)  # fmt: skip
RUN_A = [Unit("blind-corner", 1000), Unit("drawers", 600), Unit("hob", 600),
         Unit("drawers", 400), Unit("base", 300), Unit("fridge", 600)]  # fmt: skip
RUN_B = [Unit("dishwasher", 600), Unit("sink", 800, doors=2), Unit("drawers", 600)]


@pytest.fixture(scope="module")
def kitchen():
    return Kitchen(ROOM, RUN_A, RUN_B,
                   wall_a=[WallUnit(1000, 600), WallUnit(2200, 400), WallUnit(2600, 300)],
                   wall_b=[WallUnit(2200, 600)])  # fmt: skip


def test_generic_kitchen_passes_its_fit_checks(kitchen):
    assert [c for c in kitchen.fit_checks() if c["severity"] == "error"] == []


def test_corner_geometry(kitchen):
    sys = cabinet_system()
    # run B starts past run A's depth + front + filler; the blind door clears it
    assert kitchen.blind == sys.base_depth + sys.front_thickness + S.CORNER_FILLER
    assert kitchen.start["B"] == kitchen.blind


def test_fit_checks_catch_mistakes():
    bad = Kitchen(ROOM, [Unit("blind-corner", 1000), Unit("hob", 600), Unit("fridge", 600)],
                  [Unit("sink", 800), Unit("dishwasher", 600)],
                  corner_filler=20)  # fmt: skip
    codes = {c["code"] for c in bad.fit_checks() if c["severity"] == "error"}
    assert "kitchen.corner" in codes  # 20 mm filler: handles collide
    assert "kitchen.hob" in codes  # hob right against the tall unit


def test_run_a_must_start_in_the_corner():
    with pytest.raises(KitchenError):
        Kitchen(ROOM, [Unit("base", 600)], RUN_B)


def test_cut_list_and_bom(kitchen):
    rows = kitchen.cut_list()
    assert rows and "worktop" in cut_list_csv(rows)
    bom = kitchen.bom()
    kinds = {r["category"] for r in bom}
    assert {"Hinges", "Drawer runners", "Appliances"} <= kinds
    assert "| Qty |" in bom_markdown(bom)


def test_hinge_system_drives_boring_and_count():
    hs = hinge_system()
    assert hs.count(700) == 2 and hs.count(1800) == 4
    assert hs.overlay("full", 5.0) == 16.0
    with pytest.raises(HardwareSystemError):
        hs.overlay("full", 9.0)  # outside the C range
    four = register_hinge_system(
        HingeSystem(id="test-4", name="test", plate_holes=(-16.0, 16.0))
    )
    cab = Carcass(600, 1800, 560, kind="tall", front="doors", hinge_system=four.id)
    assert len(cab.hinges) == 4 and len(cab.side_holes) == 8


def test_runner_system_length_and_width():
    rs = runner_system()
    assert rs.length_for(520.0) == 457.0
    with pytest.raises(HardwareSystemError):
        rs.length_for(200.0)


def test_unknown_systems_name_the_package():
    with pytest.raises(HardwareSystemError, match="vendor package"):
        hinge_system("nope")
