"""Board + screwed_overlap: the slat-construction primitive."""

import pytest

from cadbuildr.foundation import Assembly, show_dag
from cadbuildr.stdlib.fasteners import WoodScrew
from cadbuildr.woodworking import Board, screwed_overlap


def test_board_is_flat_stock():
    board = Board(90, 20, 500)
    assert board.thickness == 20
    assert board.width == 90
    board.top()  # broad-face helpers resolve
    board.bottom()
    with pytest.raises(ValueError):
        Board(20, 90, 500)  # thicker than wide -> caller wants a Beam


def test_geometry_only_overlap_builds():
    assembly = Assembly()
    rail = Board(40, 30, 400)
    slat = Board(80, 18, 300)
    # Library convention: place the base; the connection places the child.
    assembly.add_component(rail)
    screwed_overlap(assembly, slat, rail, at_board=150, at_rail=200)
    dag = show_dag(assembly)
    assert len(dag["DAG"]) > 0


def test_screwed_overlap_places_screws_and_drills():
    assembly = Assembly()
    rail = Board(40, 30, 400)
    slat = Board(80, 18, 300)
    assembly.add_component(rail)
    screwed_overlap(
        assembly,
        slat,
        rail,
        at_board=150,
        at_rail=200,
        screw_factory=lambda: WoodScrew("8", 32),
    )
    dag = show_dag(assembly)
    assert len(dag["DAG"]) > 0
    # Rail + slat + two screws.
    assert len(assembly.components) == 4


def test_crossing_must_lie_on_both_parts():
    """Swapped at_board/at_rail used to put screws + bores in thin air
    (the adirondack high-rail bug): the joint LOOKED placed but was
    never fastened. Out-of-range crossings are now a hard error."""
    assembly = Assembly()
    rail = Board(40, 30, 400)
    slat = Board(80, 18, 300)
    assembly.add_component(rail)
    with pytest.raises(ValueError, match="outside the board"):
        screwed_overlap(
            assembly,
            slat,
            rail,
            at_board=870,
            at_rail=60,
            join=False,
            screw_factory=lambda: WoodScrew("8", 32),
        )
    with pytest.raises(ValueError, match="outside the rail"):
        screwed_overlap(
            assembly,
            slat,
            rail,
            at_board=150,
            at_rail=999,
            screw_factory=lambda: WoodScrew("8", 32),
        )
    with pytest.raises(ValueError, match="pilot"):
        screwed_overlap(
            assembly,
            slat,
            rail,
            at_board=150,
            at_rail=390,
            screw_factory=lambda: WoodScrew("8", 32),
            n_screws=3,
            screw_pitch=40.0,
        )


def test_countersink_recess_cut_per_screw():
    """Headed screws get a conical recess in the board — without it the
    head interpenetrates the wood and renders as z-fighting crescents
    around every screw (chair photo review, 2026-07-20)."""
    assembly = Assembly()
    rail = Board(40, 30, 400)
    slat = Board(80, 18, 300)
    assembly.add_component(rail)
    screwed_overlap(
        assembly,
        slat,
        rail,
        at_board=150,
        at_rail=200,
        screw_factory=lambda: WoodScrew("8", 32),
    )
    dag = show_dag(assembly)
    lathe_type = dag["serializableNodes"]["Lathe"]
    lathes = [
        n for n in dag["DAG"].values() if n.get("type") in (lathe_type, str(lathe_type))
    ]
    # 2 screw bodies + 2 countersink recesses.
    assert len(lathes) == 4


def test_second_crossing_is_a_jointless_connection():
    """A slat already placed by its first rail is only drilled and screwed at
    the second: a joint-less connection carrying the holes."""
    assembly = Assembly()
    rail_a = Board(40, 30, 400)
    rail_b = Board(40, 30, 400)
    slat = Board(80, 18, 300)
    assembly.add_component(rail_a)
    screwed_overlap(assembly, rail_b, rail_a, at_board=200, at_rail=50, cross=False)
    first = screwed_overlap(
        assembly,
        slat,
        rail_a,
        at_board=50,
        at_rail=200,
        screw_factory=lambda: WoodScrew("8", 32),
    )
    second = screwed_overlap(
        assembly,
        slat,
        rail_b,
        at_board=250,
        at_rail=200,
        join=False,
        screw_factory=lambda: WoodScrew("8", 32),
    )
    assert first.joint is not None
    assert second.joint is None
    # Clearance holes in the slat + pilots in the rail, one per screw.
    assert [len(m.operations) for m in second.modifiers] == [2, 2]
    # Rails + slat + 2 screws per crossing.
    assert len(assembly.components) == 7


def test_screw_row_is_an_anchor_pattern():
    assembly = Assembly()
    rail = Board(40, 30, 400)
    slat = Board(80, 18, 300)
    assembly.add_component(rail)
    screwed_overlap(
        assembly,
        slat,
        rail,
        at_board=150,
        at_rail=200,
        screw_factory=lambda: WoodScrew("8", 32),
        n_screws=3,
        screw_pitch=12.0,
    )
    seats = [j.parent_anchor.name.value for j in assembly.joints[-3:]]
    assert seats == [f"face_py_screw_entry_{i}" for i in range(3)]
