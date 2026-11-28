"""Library content: stock catalog, dados, pocket screws, projects, cut lists.

Every new configurable builds a DAG, appears in the manifest with sensible
widgets, and its geometry lands where a woodworker would put it.
"""

import json

import numpy as np
import pytest

from cadbuildr.foundation import Assembly
from cadbuildr.foundation.dag_utils import show_dag
from cadbuildr.foundation.library import get_manifest
from cadbuildr.foundation.library.evaluate import evaluate
from cadbuildr.foundation.math_utils import (
    quaternion_rotate_vector,
    tf_relative_to_frame,
)
from cadbuildr.woodworking import (
    Board,
    Bookshelf,
    CutListError,
    DadoSpec,
    Dowel,
    FingerJointBox,
    Joinery,
    JointCollisionError,
    Lumber,
    Panel,
    PictureFrame,
    TableFrame,
    cut_list,
    format_cut_list,
    joinery_dado,
    optimize_lengths,
    pocket_screw,
    pocket_screw_length,
)


def _world(assembly, part, p_local):
    t, q = tf_relative_to_frame(part.frame, assembly.frame)
    return np.array(quaternion_rotate_vector(q, list(p_local))) + np.array(t)


# --------------------------------------------------------------------------- #
# Manifest
# --------------------------------------------------------------------------- #


@pytest.fixture(scope="module")
def manifest():
    m = get_manifest("cadbuildr.woodworking")
    json.dumps(m)  # serializable
    return m


def test_manifest_has_no_errors_and_toolbar_resolves(manifest):
    assert "errors" not in manifest
    ids = {i["id"] for i in manifest["items"]}
    listed = [x for s in manifest["toolbar"]["sections"] for x in s["items"]]
    assert set(listed) == ids, "every item sits in exactly one ribbon section"
    assert len(listed) == len(set(listed))
    labels = [s["label"] for s in manifest["toolbar"]["sections"]]
    assert labels == [
        "Stock",
        "Joinery",
        "Quick joints",
        "Fastening",
        "Projects",
        "Cabinetry",
        "Doors & drawers",
        "Hardware",
        "Furniture",
    ]


def test_site_operations_pick_sites_and_edit_specs(manifest):
    items = {i["cls"]: i for i in manifest["items"]}
    mt = {i["name"]: i["widget"] for i in items["joinery_mortise_and_tenon"]["inputs"]}
    assert mt["tenon"] == {"kind": "existing", "type": "EndSite", "lookup": "pick"}
    assert mt["mortise"] == {"kind": "existing", "type": "FaceSite", "lookup": "pick"}
    assert mt["spec"]["kind"] == "object" and mt["spec"]["type"] == "TenonSpec"
    fields = {f["name"] for f in mt["spec"]["fields"]}
    assert {"width", "thickness", "length", "shoulder", "fit", "through"} <= fields
    dado = {i["name"]: i["widget"] for i in items["joinery_dado"]["inputs"]}
    assert dado["wall"]["type"] == "FaceSite" and dado["spec"]["type"] == "DadoSpec"


def test_stock_configurations(manifest):
    items = {i["cls"]: i for i in manifest["items"]}
    lumber = items["Lumber"]
    assert lumber["category"] == "Stock/Lumber"
    names = [c["name"] for c in lumber["configurations"]]
    assert "2x4" in names and "45x95" in names
    panel = {i["name"]: i["widget"] for i in items["Panel"]["inputs"]}
    assert (
        panel["thickness"]["kind"] == "enum"
        and "18 mm" in panel["thickness"]["options"]
    )
    assert panel["edge_banding"]["options"] == ["none", "front", "long edges", "all"]
    assert [c["name"] for c in items["Dowel"]["configurations"]][:2] == ["6x30", "8x30"]
    beam = {i["name"]: i["widget"] for i in items["Beam"]["inputs"]}
    assert beam["color"]["kind"] == "enum" and beam["color"].get("custom")


@pytest.mark.parametrize(
    "item, inputs",
    [
        ("woodworking:Lumber", {"size": "2x6", "length": 1200}),
        ("woodworking:Panel", {"thickness": '3/4" ply', "edge_banding": "front"}),
        ("woodworking:Board", {}),
        ("woodworking:Dowel", {"diameter": 10, "length": 50}),
        ("woodworking:PictureFrame", {"moulding": 30}),
        ("woodworking:FingerJointBox", {"fingers": 7}),
        ("woodworking:Bookshelf", {"shelves": 3, "height": 900}),
        ("woodworking:TableFrame", {"with_top": False}),
    ],
)
def test_items_evaluate(item, inputs):
    out = evaluate({"item": item, "inputs": inputs})
    assert out["ok"], out.get("error")
    assert out["dag"]["DAG"]


@pytest.mark.parametrize(
    "cls",
    [TableFrame, Bookshelf, PictureFrame, FingerJointBox],
    ids=lambda c: c.__name__,
)
def test_every_project_configuration_builds(cls):
    for config in cls.__library_item__.configurations():
        dag = show_dag(cls(**config["values"]))
        assert dag["DAG"], config["name"]


# --------------------------------------------------------------------------- #
# Stock
# --------------------------------------------------------------------------- #


def test_lumber_uses_dressed_sizes():
    stud = Lumber("2x4", 2400)
    assert (stud.thickness, stud.width, stud.length) == (38.0, 89.0, 2400)
    assert stud.size == "2x4"
    with pytest.raises(ValueError, match="Unknown lumber size"):
        Lumber("2x5")


def test_panel_thickness_material_and_banding():
    p = Panel(width=560, length=720, thickness='3/4" ply', edge_banding="long edges")
    assert p.thickness == pytest.approx(18.3)
    assert p.material == "plywood"
    assert p.edge_banding_length() == pytest.approx(2 * 720)
    assert Panel(width=300, length=400, edge_banding="all").edge_banding_length() == (
        pytest.approx(2 * 400 + 2 * 300)
    )
    with pytest.raises(ValueError, match="sheet thickness"):
        Panel(thickness="17 mm")
    with pytest.raises(ValueError, match="edge_banding"):
        Panel(edge_banding="sides")


def test_board_defaults_and_dowel_validation():
    b = Board()
    assert (b.width, b.thickness, b.length) == (140.0, 19.0, 600.0)
    with pytest.raises(ValueError, match="positive"):
        Dowel(diameter=0)


# --------------------------------------------------------------------------- #
# Dado interface
# --------------------------------------------------------------------------- #


def test_bookshelf_sides_stand_parallel_and_shelves_sit_in_dados():
    shelf = Bookshelf(height=900, width=600, depth=250, shelves=3, thickness=18)
    left, right = shelf.sides
    # Both sides upright (their end_b at the top) and width - thickness apart.
    for side in (left, right):
        top = _world(shelf, side, (0, 0, side.length))
        bottom = _world(shelf, side, (0, 0, 0))
        assert top[2] - bottom[2] == pytest.approx(900)
    gap = _world(shelf, right, (0, 0, 0)) - _world(shelf, left, (0, 0, 0))
    assert np.linalg.norm(gap) == pytest.approx(600 - 18)
    # Each shelf end sits 6 mm (a third of 18) inside its side.
    for s, h in zip(shelf.shelves, (60.0, 60.0 + (870 - 60) / 2, 870.0)):
        a = _world(shelf, s, (0, 0, 0))
        b = _world(shelf, s, (0, 0, s.length))
        assert a[2] == pytest.approx(h) and b[2] == pytest.approx(h)
        assert np.linalg.norm(b - a) == pytest.approx(600 - 2 * 18 + 2 * 6)


def test_dado_validation():
    side = Board(250, 18, 900)
    with pytest.raises(ValueError, match="pierce"):
        DadoSpec(depth=18).resolve(
            Board(250, 18, 500).end("a"), side.face("py").at(300, from_="a")
        )
    with pytest.raises(ValueError, match="overhang"):
        DadoSpec().resolve(
            Board(300, 18, 500).end("a"), side.face("py").at(300, from_="a")
        )


def test_two_dados_at_the_same_height_collide():
    side = Board(250, 18, 900)
    s1, s2 = Board(250, 18, 500), Board(250, 18, 500)
    j = Joinery()
    joinery_dado(j, s1.end("a"), side.face("py").at(300, from_="a"))
    joinery_dado(j, s2.end("a"), side.face("py").at(305, from_="a"))
    with pytest.raises(JointCollisionError):
        j.build(ground=side)


def test_skill_recipes_build():
    """The SKILL.md recipes (member between two posts, shelf in dados)."""
    from cadbuildr.woodworking import Beam, TenonSpec

    legs = [Beam(45, 45, 720) for _ in range(2)]
    apron = Board(90, 22, 700 - 2 * 45 + 2 * 16)
    j = Joinery()
    spec = TenonSpec(length=16)
    j.mortise_and_tenon(apron.end("a"), legs[0].face("px").at(675, from_="a"), spec)
    j.mortise_and_tenon(apron.end("b"), legs[1].face("nx").at(675, from_="a"), spec)
    frame = j.build(ground=legs[0])
    gap = _world(frame, legs[1], (0, 0, 0)) - _world(frame, legs[0], (0, 0, 0))
    assert gap == pytest.approx([700 - 45, 0, 0], abs=1e-6)

    left, right = Board(280, 18, 900), Board(280, 18, 900)
    shelf = Board(280, 18, 800 - 2 * 18 + 2 * 6)
    j = Joinery()
    j.dado(shelf.end("a"), left.face("py").at(300, from_="a"), DadoSpec(depth=6))
    j.dado(shelf.end("b"), right.face("ny").at(300, from_="a"), DadoSpec(depth=6))
    case = j.build(ground=left)
    gap = _world(case, right, (0, 0, 0)) - _world(case, left, (0, 0, 0))
    assert np.linalg.norm(gap) == pytest.approx(800 - 18)


# --------------------------------------------------------------------------- #
# Table frame (mortise & tenon loop)
# --------------------------------------------------------------------------- #


def test_table_frame_legs_square_and_top_centred():
    t = TableFrame(length=1200, width=700, height=740, leg=50, overhang=30)
    feet = [_world(t, leg, (0, 0, 0)) for leg in t.legs]
    tops = [_world(t, leg, (0, 0, leg.length)) for leg in t.legs]
    for foot, top in zip(feet, tops):
        assert top - foot == pytest.approx([0, 0, 740], abs=1e-6)  # upright
    xs = sorted({round(f[0], 3) for f in feet})
    ys = sorted({round(f[1], 3) for f in feet})
    assert xs == pytest.approx([0, 1150]) and ys == pytest.approx([0, 650])
    # The top's underside centre is over the middle of the frame.
    centre = _world(t, t.top, (0, -t.top.thickness / 2.0, t.top.length / 2.0))
    assert centre == pytest.approx([575, 325, 740], abs=1e-6)
    end_a = _world(t, t.top, (0, 0, 0))
    assert end_a[0] == pytest.approx(-25 - 30)  # leg outside + overhang


def test_table_frame_rejects_impossible_sizes():
    with pytest.raises(ValueError, match="apron_height"):
        TableFrame(height=80, apron_height=90)
    with pytest.raises(ValueError, match="no room"):
        TableFrame(length=110, leg=50)


# --------------------------------------------------------------------------- #
# Pocket screws
# --------------------------------------------------------------------------- #


def test_pocket_screw_axis_crosses_end_grain_at_mid_thickness():
    from cadbuildr.stdlib.fasteners import WoodScrew

    asm = Assembly()
    stile, rail = Board(50, 19, 600), Board(50, 19, 300)
    asm.add_component(stile)
    length = pocket_screw_length(19)
    screws = []

    def factory():
        screws.append(WoodScrew("8", length))
        return screws[-1]

    pocket_screw(asm, rail, stile, face="px", at=300, end="a", screw_factory=factory)
    assert len(screws) == 2
    for screw in screws:
        head = _world(asm, screw, (0, 0, length))
        tip = _world(asm, screw, (0, 0, 0))
        assert head[0] > 25 > tip[0]  # head in the rail, tip in the stile
        assert abs(tip[1]) < 9.5 and abs(head[1]) < 9.5  # inside the stock
        k = (head[0] - 25) / (head[0] - tip[0])
        assert head[1] + k * (tip[1] - head[1]) == pytest.approx(0, abs=1e-6)
    assert show_dag(asm)["DAG"]


def test_pocket_screw_validation():
    asm = Assembly()
    stile = Board(50, 19, 600)
    asm.add_component(stile)
    with pytest.raises(ValueError, match="too thin"):
        pocket_screw(asm, Board(50, 9, 300), stile)
    with pytest.raises(ValueError, match="outside face_board"):
        pocket_screw(asm, Board(50, 19, 300), stile, at=700)
    assert pocket_screw_length(19) == 32.0
    with pytest.raises(ValueError, match="No pocket screw"):
        pocket_screw_length(60)


# --------------------------------------------------------------------------- #
# Cut list
# --------------------------------------------------------------------------- #


def test_cut_list_groups_identical_stock():
    rows = cut_list(TableFrame(length=1200, width=700, leg=50, with_top=False))
    by_len = {r.length: r for r in rows}
    assert by_len[740.0].quantity == 4 and by_len[740.0].kind == "Beam"
    aprons = [r for r in rows if r.kind == "Board"]
    assert sorted(r.quantity for r in aprons) == [2, 2]
    text = format_cut_list(rows)
    assert text.splitlines()[0].split()[:3] == ["#", "Qty", "Stock"]


def test_cut_list_names_lumber_and_panels():
    rows = cut_list(
        [Lumber("2x4", 1000), Lumber("2x4", 1000), Panel(edge_banding="all")]
    )
    lumber = next(r for r in rows if r.kind == "Lumber")
    panel = next(r for r in rows if r.kind == "Panel")
    assert (lumber.material, lumber.quantity, lumber.thickness, lumber.width) == (
        "2x4",
        2,
        38.0,
        89.0,
    )
    assert panel.material == "plywood 18 mm" and panel.edge_banding == 2800.0


def test_optimize_lengths_first_fit_decreasing():
    boards = optimize_lengths([1000, 1000, 700, 600, 300], stock_length=2400, kerf=3)
    assert len(boards) == 2
    assert all(b.used <= 2400 for b in boards)
    assert sum(len(b.cuts) for b in boards) == 5
    legs = optimize_lengths(
        cut_list(TableFrame(with_top=False)), stock_length=2400, section=(50, 50)
    )
    assert sorted(len(b.cuts) for b in legs) == [1, 3]
    with pytest.raises(CutListError, match="does not fit"):
        optimize_lengths([2500], stock_length=2400)
