"""Cabinetry: the 32 mm system, hardware, doors and drawers, furniture,
sheet nesting and edge banding — geometry checked against the datasheet
and hand-computed values."""

import math

import numpy as np
import pytest

from cadbuildr.foundation.dag_utils import show_dag
from cadbuildr.woodworking import (
    BallBearingSlide,
    BaseCabinet,
    BedFrame,
    Bookcase,
    Carcass,
    CarcassError,
    ConfirmatScrew,
    CupHinge,
    CutListError,
    Desk,
    DiningChair,
    DiningTable,
    DoorError,
    DovetailSpec,
    DrawerBox,
    FaceFrame,
    FurnitureError,
    HardwareError,
    HingePlate,
    Joinery,
    MinifixBolt,
    MinifixHousing,
    Panel,
    ShakerDoor,
    ShelfPin,
    SlabDoor,
    TallCabinet,
    UndermountSlide,
    WallCabinet,
    Beam,
    cut_list,
    door_size,
    edge_banding_bom,
    hardware_bom,
    hinge_overlay,
    nest_sheets,
    slide_clearance,
    standards,
)
from cadbuildr.woodworking.geometry import (
    bounds,
    boxed_volume,
    drilled_holes,
    world_point,
)


def _ops(part, name):
    return [op for op in part.operations if type(op).__name__ == name]


def _val(x):
    return float(getattr(x, "value", x))


# --------------------------------------------------------------------------- #
# Standards
# --------------------------------------------------------------------------- #


def test_mattress_sizes_are_the_published_inch_and_metric_sizes():
    inch = 25.4
    us = {
        "Twin (US)": (38, 75),
        "Full (US)": (54, 75),
        "Queen (US)": (60, 80),
        "King (US)": (76, 80),
    }
    for name, (w, l) in us.items():
        mw, ml = standards.MATTRESS_SIZES[name]
        assert mw == pytest.approx(w * inch, abs=0.6) and ml == pytest.approx(
            l * inch, abs=0.6
        )
    for w in (90, 140, 160, 180):
        assert standards.MATTRESS_SIZES[f"EU {w}x200"] == (w * 10.0, 2000.0)


def test_carcass_materials_use_real_sheet_thicknesses():
    from cadbuildr.woodworking.stock import SHEET_THICKNESS

    got = {k: SHEET_THICKNESS[v[0]] for k, v in standards.CARCASS_MATERIALS.items()}
    assert got["18 mm birch ply"] == 18.0
    assert got["19 mm MDF"] == 19.0
    assert got["16 mm melamine"] == 16.0
    assert got['3/4" ply (18.3 mm)'] == pytest.approx(18.3)


# --------------------------------------------------------------------------- #
# Hinges
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    "overlay,expected",
    [
        ("full", (14, 15, 16, 17, 18)),
        ("half", (4.5, 5.5, 6.5, 7.5, 8.5)),
        ("inset", (-4, -3, -2, -1, 0)),
    ],
)
def test_hinge_overlay_matches_the_overlay_table(overlay, expected):
    # Blum CLIP top 110° tables, mounting plate 0 mm, C = 3…7 mm.
    assert [hinge_overlay(overlay, c) for c in (3, 4, 5, 6, 7)] == list(expected)
    # Every mm of plate height takes a mm off the overlay.
    assert hinge_overlay(overlay, 5, 3) == hinge_overlay(overlay, 5) - 3


def test_hinge_overlay_validation():
    with pytest.raises(HardwareError, match="drilling distance"):
        hinge_overlay("full", 8)
    with pytest.raises(HardwareError, match="Mounting plate"):
        hinge_overlay("full", 5, 4)
    with pytest.raises(HardwareError, match="Unknown overlay"):
        hinge_overlay("lay-on", 5)


def test_cup_hinge_arm_cranks_are_9_5_and_18_mm():
    full, half, inset = (CupHinge(o) for o in ("full", "half", "inset"))
    # The arm seat moves 9.5 / 18 mm away from the door edge.
    assert half.seat_x - full.seat_x == pytest.approx(9.5)
    assert inset.seat_x - full.seat_x == pytest.approx(18.0)
    lo, hi = bounds(full)
    # The cup: Ø 35 hanging 11.5 mm into the 13 mm bore.
    assert lo[0] == pytest.approx(-17.5) and lo[2] == pytest.approx(-11.5)
    from cadbuildr.foundation.interfaces import interfaces_of

    assert {n.type.value for n in interfaces_of(full)} >= {"HingeCup", "HingeArmSeat"}


def test_slab_door_is_bored_on_the_45_9_5_pattern():
    door = SlabDoor(596, 716, hinge_side="left", drilling_distance=5)
    holes = drilled_holes(door)
    cups = [h for h in holes if h[0] == pytest.approx(17.5)]
    pilots = [h for h in holes if h[0] == pytest.approx(1.25)]
    assert len(cups) == 2 and len(pilots) == 4
    assert all(d == standards.HINGE_CUP_BORE_DEPTH for _, d in cups)
    # Cup centres 100 mm from the ends, C + 17.5 = 22.5 mm from the hinged
    # (px) edge, on the inside (ny) face; pilots 45 apart on a line 9.5 mm
    # further from the edge.
    from cadbuildr.foundation.math_utils import tf_relative_to_frame

    for bore, z in zip(door.bores, (100.0, 616.0)):
        t, _ = tf_relative_to_frame(bore.frame, door.frame)
        assert t[0] == pytest.approx(596 / 2 - 22.5)
        assert t[1] == pytest.approx(-9.0)
        assert t[2] == pytest.approx(z)
    assert door.hinge_heights == [100.0, 616.0]
    pilot_anchors = [a for a in door.anchors if a.name.value.startswith("hinge_pilot0")]
    del pilot_anchors


def test_hinge_count_follows_door_height():
    assert len(SlabDoor(596, 716).bores) == 2
    assert len(SlabDoor(596, 1200).bores) == 3
    assert len(SlabDoor(596, 1996).bores) == 4


@pytest.mark.parametrize("overlay", ["full", "half", "inset"])
def test_hung_door_overlays_the_side_by_the_table_value(overlay):
    # The carcass closes a loop on every hinge arm / mounting plate pair,
    # so building at all proves the arm geometry; here the door edge.
    c = WallCabinet(600, 720, 320, overlay=overlay)
    door = c.doors[0]
    t = c.thickness
    fa = hinge_overlay(overlay, 5.0)
    # Door +X points to the world's -Y (left): its px edge is the hinged one.
    edge = world_point(c, door, (door.width / 2.0, 0, 0))
    assert edge[1] == pytest.approx(t / 2.0 - fa, abs=1e-6)
    # Overlay doors' backs sit on the front edge; inset fronts are flush.
    front = world_point(c, door, (0, door.height / 2.0, 0))[0]
    assert front == pytest.approx(
        c.depth / 2.0 + (door.height if overlay != "inset" else 0.0)
    )
    # Plates on the 37 mm line (inset: back by door thickness + 1.5).
    plate = c.plates[0]
    x = world_point(c, plate, (0, 0, 0))[0]
    setback = 37.0 + (18.0 + 1.5 if overlay == "inset" else 0.0)
    assert x == pytest.approx(c.depth / 2.0 - setback)
    assert len(c.hinges) == len(c.plates) == 2


def test_door_size_from_opening():
    assert door_size(564, 684, "full") == (564 + 32, 684 + 32)
    assert door_size(564, 684, "inset") == (560, 680)
    w, h = door_size(764, 684, "full", doors=2, gap=2)
    assert w == pytest.approx((764 + 32 - 2) / 2)


def test_hinge_plate_rib_height():
    for p in (0.0, 3.0, 6.0, 9.0):
        lo, hi = bounds(HingePlate(p))
        assert hi[2] == pytest.approx(10.0 + p)
    with pytest.raises(HardwareError):
        HingePlate(4)


# --------------------------------------------------------------------------- #
# Slides
# --------------------------------------------------------------------------- #


def test_ball_bearing_slide_matches_the_datasheet_envelope():
    s = BallBearingSlide(450)
    lo, hi = bounds(s)
    assert hi[1] - lo[1] == pytest.approx(45.7)  # 1.80"
    assert hi[0] - lo[0] == pytest.approx(12.7)  # 1/2" side space
    assert hi[2] - lo[2] == pytest.approx(450.0)
    with pytest.raises(HardwareError, match="Slide length"):
        BallBearingSlide(950)


def test_slide_clearances():
    assert slide_clearance("ball-bearing", 564, 15) == pytest.approx(564 - 25.4)
    assert slide_clearance("undermount", 564, 16) - 2 * 16 == pytest.approx(564 - 42)
    with pytest.raises(HardwareError, match="16"):
        slide_clearance("undermount", 564, 18)


@pytest.mark.parametrize("slide", ["ball-bearing", "undermount"])
def test_drawer_bank_on_slides(slide):
    c = BaseCabinet(457, 876, 610, front="drawers", drawers=3, slide=slide)
    assert len(c.drawers) == 3 and len(c.slides) == 6 and len(c.drawer_fronts) == 3
    t, wi = c.thickness, c.inside_width
    for box in c.drawers:
        ys = sorted(world_point(c, s, (0, 0, 0))[1] for s in box.sides)
        st = box.side_thickness
        gap_l = (ys[0] - st / 2.0) - t / 2.0
        gap_r = (t / 2.0 + wi) - (ys[1] + st / 2.0)
        if slide == "ball-bearing":
            assert gap_l == pytest.approx(12.7) and gap_r == pytest.approx(12.7)
        else:
            inside = (ys[1] - st / 2.0) - (ys[0] + st / 2.0)
            assert inside == pytest.approx(wi - 42.0)
        # The box runs back from the front plane, as long as the slide.
        left = box.sides[0]
        front = world_point(c, left, (0, 0, float(left.length)))[0]
        assert front == pytest.approx(c.depth / 2.0)
        assert box.depth == c.slide_length
    # Ball-bearing: each slide's drawer member lands on the box side.
    if slide == "ball-bearing":
        s = c.slides[0]  # on the left side
        member = world_point(c, s, (12.7, 0, 0))[1]
        box_side = (
            min(world_point(c, b, (0, 0, 0))[1] for b in c.drawers[0].sides) - 7.5
        )
        assert member == pytest.approx(box_side)
        # Slide centred on the box side height.
        assert world_point(c, s, (0, 0, 0))[2] == pytest.approx(
            world_point(c, c.drawers[0].sides[0], (0, 0, 0))[2]
        )


def test_undermount_runner_is_handed():
    l, r = UndermountSlide(457, "left"), UndermountSlide(457, "right")
    (llo, lhi), (rlo, rhi) = bounds(l), bounds(r)
    assert llo[1] == pytest.approx(-rhi[1]) and lhi[1] == pytest.approx(-rlo[1])


# --------------------------------------------------------------------------- #
# 32 mm carcass
# --------------------------------------------------------------------------- #


def test_line_boring_is_on_the_32_mm_system():
    c = WallCabinet(600, 720, 320, shelves=2)
    side = c.sides[0]
    pins = [
        h for h in drilled_holes(side) if h[0] == pytest.approx(2.5) and h[1] == 12.0
    ]
    rows = c.rows
    assert rows[0] == pytest.approx(320 / 2 - 37.0)  # front row 37 mm in
    assert (rows[0] - rows[1]) % 32.0 == pytest.approx(0.0)
    assert len(pins) == 2 * len(c.hole_heights)
    assert np.allclose(np.diff(c.hole_heights), 32.0)
    # Shelves rest on the pins: bottom face 2.5 mm above a hole centre.
    for shelf in c.shelves:
        bottom = world_point(c, shelf, (0, -c.thickness / 2.0, 0))[2]
        assert any(abs(bottom - (z + 2.5)) < 1e-6 for z in c.hole_heights)
    assert len(c.pins) == 4 * len(c.shelves)
    pin = c.pins[0]
    assert world_point(c, pin, (0, 0, 0))[0] == pytest.approx(rows[0])


def test_carcass_side_volume_is_panel_minus_groove_and_toe_kick():
    c = BaseCabinet(600, 876, 580, toe_kick="us", hardware=False)
    t, h, d = 18.0, 876.0, 580.0
    side = c.sides[0]
    groove = 6.5 * 8.0 * (h - 102.0)  # 6 mm back + 0.5, 8 deep, above the kick
    notch = 76.0 * t * 102.0
    assert boxed_volume(side) == pytest.approx(d * h * t - groove - notch)
    # The kick board's face is 76 mm behind the front edge.
    kick = c.kick_board
    face = world_point(c, kick, (0, t / 2.0, 0))[0]
    face2 = world_point(c, kick, (0, -t / 2.0, 0))[0]
    assert max(face, face2) == pytest.approx(d / 2.0 - 76.0)


def test_back_panel_sits_in_the_groove():
    c = WallCabinet(600, 720, 320, hardware=False)
    back, t = c.back, c.thickness
    assert back.width == pytest.approx(c.inside_width + 2 * 8.0 - 1.0)
    x = world_point(c, back, (0, 0, 0))[0]
    assert x == pytest.approx(-320 / 2 + 18.0 + 6.5 / 2)
    y_edge = world_point(c, back, (-back.width / 2.0, 0, 0))[1]
    y_edge2 = world_point(c, back, (back.width / 2.0, 0, 0))[1]
    assert min(y_edge, y_edge2) == pytest.approx(t / 2.0 - 7.5)


def test_rabbeted_back_and_dados():
    c = Carcass(
        600,
        720,
        320,
        kind="wall",
        back="rabbet",
        joinery="dado",
        front="none",
        hardware=False,
    )
    assert c.bottom.width == pytest.approx(320 - 6.5)
    # Shortened bottom stays flush with the front edges.
    front = max(
        world_point(c, c.bottom, (s * c.bottom.width / 2.0, 0, 0))[0] for s in (1, -1)
    )
    assert front == pytest.approx(160.0)
    # Dados a third of the side deep: the bottom reaches into both sides.
    assert c.bottom.length == pytest.approx(564 + 2 * 6.0)


def test_confirmat_and_minifix_drilling():
    c = WallCabinet(600, 720, 320, joinery="confirmat")
    side = c.sides[0]
    cs = [op for op in side.operations if type(op).__name__ == "Lathe"]  # countersinks
    pilots = [h for h in drilled_holes(c.bottom) if h[0] == 2.5]
    assert len(pilots) == len(cs) and all(
        d == pytest.approx(50 - 18 + 2) for _, d in pilots
    )
    assert hardware_bom(c)["ConfirmatScrew"] == len(cs) * 2
    lo, hi = bounds(ConfirmatScrew(50))
    assert hi[2] == pytest.approx(50.0) and hi[0] == pytest.approx(5.0)

    m = WallCabinet(600, 720, 320, joinery="minifix")
    housings = [h for h in drilled_holes(m.bottom) if h[0] == 7.5]
    assert housings and all(d == 12.5 for _, d in housings)
    bolts = [h for h in drilled_holes(m.sides[0]) if h[0] == 2.5 and h[1] == 11.0]
    assert len(bolts) == len(housings)  # bottom + top bolts in each side
    cam = next(p for p in m.screws if isinstance(p, MinifixHousing))
    # Housing centre 24 mm in from the bottom's end (B = 24).
    centre = world_point(m, cam, (0, 0, 0))[1]
    assert min(abs(centre - 9.0), abs(centre - (9.0 + 564))) == pytest.approx(24.0)
    bom = hardware_bom(m)
    assert bom["MinifixHousing"] == bom["MinifixBolt"]
    from cadbuildr.woodworking import ButtSpec, JoineryError

    thin, wall = Panel(300, 500, "12 mm"), Panel(300, 700, "18 mm")
    with pytest.raises(JoineryError, match="Minifix 15 needs"):
        Joinery().butt(
            thin.end("a"),
            wall.face("py").at(100, from_="a"),
            ButtSpec(fastener="minifix"),
        )
    with pytest.raises(JoineryError, match="confirmat"):
        # 35 mm stock leaves under 20 mm of a 7 x 50 confirmat in the edge.
        thick = Beam(300, 35, 700)
        Joinery().butt(
            wall.end("a"),
            thick.face("py").at(100, from_="a"),
            ButtSpec(fastener="confirmat"),
        )
    m16 = Carcass(material="16 mm melamine", joinery="confirmat", hardware=False)
    assert m16.thickness == 16.0


def test_carcass_validation_and_checks():
    with pytest.raises(CarcassError):
        Carcass(width=120)
    with pytest.raises(CarcassError, match="material"):
        Carcass(material="oak")
    with pytest.raises(CarcassError, match="front"):
        Carcass(front="flap")
    wide = Bookcase(1100, 900, 300, shelves=1, hardware=False)
    assert "woodworking.shelf_sag" in {i["code"] for i in wide.check()}
    assert not [
        i
        for i in Bookcase(800, 2000, 300, hardware=False).check()
        if i["severity"] == "error"
    ]


def test_tall_cabinet_has_fixed_shelf_and_four_hinges():
    c = TallCabinet(600, 2100, 580)
    assert c.fixed_shelf is not None and len(c.hinges) == 4
    assert show_dag(c)["DAG"]


# --------------------------------------------------------------------------- #
# Joinery: dovetails, butts
# --------------------------------------------------------------------------- #


def test_dovetail_tails_fill_the_pin_sockets():
    a, b = Beam(120, 15, 300), Beam(120, 15, 200)
    j = Joinery()
    corner = j.dovetail(
        a.end("b").inside("ny"),
        b.end("a").inside("ny"),
        DovetailSpec(count=3, slope=1 / 8),
    )
    from cadbuildr.foundation import Assembly

    asm = Assembly()
    j.build(ground=a, assembly=asm)
    # Tail centre at the root, mid-thickness, in the tail board ...
    for xc in corner.centers:
        p_root = world_point(asm, a, (xc, 0.0, 300 - 15.0 + 0.5))
        p_tip = world_point(asm, a, (xc, 0.0, 300 - 0.5))
        for p in (p_root, p_tip):
            # ... lands inside the pin board's end zone (one tail-board
            # thickness deep), i.e. inside a socket cut through it.
            local = world_point(b, b, (0, 0, 0))  # identity check of helper
            del local
            q = _to_local(asm, b, p)
            assert -7.5 - 1e-6 <= q[1] <= 7.5 + 1e-6
            assert q[2] <= 15.0 + 1e-6
            assert (
                abs(q[0] - xc) < corner.tip / 2.0 or abs(q[0] + xc) < corner.tip / 2.0
            )
    # Flare: tip wider than root by 2 × slope × pin-board thickness.
    assert corner.tip - corner.root == pytest.approx(2 * 15.0 / 8.0)
    with pytest.raises(Exception, match="flare"):
        Joinery().dovetail(
            a.end("a").inside("ny"),
            b.end("b").inside("ny"),
            DovetailSpec(count=6, slope=1 / 4, pin_ratio=0.1),
        )


def _to_local(asm, part, p_world):
    from cadbuildr.foundation.math_utils import (
        quaternion_rotate_vector,
        tf_relative_to_frame,
    )

    t, q = tf_relative_to_frame(part.frame, asm.frame)
    qi = [q[0], -q[1], -q[2], -q[3]]
    return np.array(quaternion_rotate_vector(qi, list(np.array(p_world) - np.array(t))))


@pytest.mark.parametrize("joinery", ["dovetail", "dado"])
def test_drawer_box_outside_size_and_bottom_recess(joinery):
    d = DrawerBox(500, 450, 150, 15, "6 mm", joinery, 13)
    pts = np.array(
        [
            world_point(d, b, (sx * b.width / 2, sy * b.height / 2, z))
            for b in d.sides_all
            for sx in (-1, 1)
            for sy in (-1, 1)
            for z in (0, float(b.length))
        ]
    )
    size = pts.max(axis=0) - pts.min(axis=0)
    assert sorted(np.round(size, 6)) == sorted(
        [150.0, 500.0, 450.0 if joinery == "dovetail" else 450.0]
    )
    bottom = d.bottom
    under = min(
        world_point(d, bottom, (0, s * bottom.height / 2, 0))[0] for s in (1, -1)
    )
    assert under == pytest.approx(-75.0 + 13.0 + 0.25)
    with pytest.raises(DoorError):
        DrawerBox(500, 450, 30)


def test_shaker_door_panel_floats_in_the_groove():
    d = ShakerDoor(596, 716)
    panel = d.panels[0]
    assert panel.width == pytest.approx(596 - 2 * 57 + 2 * 9.5 - 3.0)
    sl = d.stiles[0]
    edge = min(world_point(d, panel, (s * panel.width / 2, 0, 0))[0] for s in (1, -1))
    # 1.5 mm short of the groove floor (57/2 - 9.5 from the stile centre).
    assert edge == pytest.approx(57 / 2 - 9.5 + 1.5)
    del sl
    pts = np.array(
        [
            world_point(d, s, (sx * 28.5, 0, z))
            for s in d.stiles
            for sx in (-1, 1)
            for z in (0, 716)
        ]
    )
    assert (pts.max(0) - pts.min(0))[0] == pytest.approx(596.0)
    assert len(d.bores) == 2
    with pytest.raises(DoorError):
        ShakerDoor(150, 716)


def test_face_frame_pockets_and_span():
    f = FaceFrame(600, 720, mid_rails=(560,))
    assert len(f.rails) == 3
    for r in f.rails:
        assert r.length == pytest.approx(600 - 2 * 38)
        # Two pockets per end: a 9.5 mm counterbore and a 4 mm pilot each.
        holes = drilled_holes(r)
        assert sum(1 for h in holes if h[0] == pytest.approx(4.75)) == 4
        assert sum(1 for h in holes if h[0] == pytest.approx(2.0)) == 4
    dag = show_dag(f)["DAG"]
    assert dag
    m = FaceFrame(600, 720, joinery="mortise")
    assert m.rails[0].length == pytest.approx(600 - 76 + 2 * min(25.0, 38 * 0.6))
    with pytest.raises(DoorError, match="mid rail"):
        FaceFrame(600, 720, mid_rails=(30,))


# --------------------------------------------------------------------------- #
# Furniture
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("mattress", list(standards.MATTRESS_SIZES))
def test_bed_frame_opening_fits_the_mattress(mattress):
    b = BedFrame(mattress)
    mw, ml = standards.MATTRESS_SIZES[mattress]
    side_l, side_r = b.side_rails
    rt = b.rails[0].height
    y_l = world_point(b, side_l, (0, 0, 0))[0] + rt / 2
    y_r = world_point(b, side_r, (0, 0, 0))[0] - rt / 2
    assert y_r - y_l == pytest.approx(mw + 10.0)
    foot, head = b.rails[0], b.rails[2]
    x_f = world_point(b, foot, (0, 0, 0))[1] + rt / 2
    x_h = world_point(b, head, (0, 0, 0))[1] - rt / 2
    assert x_h - x_f == pytest.approx(ml + 10.0)
    assert b.slat_gap <= 70.0
    assert (b.centre_rail is not None) == (mw + 10 > 1300)
    # Slats bear on the ledger tops.
    s = b.slats[0]
    under = min(world_point(b, s, (0, sy * 9.5, s.length / 2))[2] for sy in (1, -1))
    assert under == pytest.approx(b.ledger_top)
    if b.centre_rail is not None:
        top = max(world_point(b, b.centre_rail, (0, sy * 45.0, 0))[2] for sy in (1, -1))
        assert top == pytest.approx(b.ledger_top)
        assert world_point(b, b.centre_leg, (0, 0, 0))[2] == pytest.approx(0.0)
    assert not b.check()


def test_dining_chair_seat_height_and_back():
    c = DiningChair()
    top = max(world_point(c, c.seat, (0, s * 9.0, 0))[2] for s in (1, -1))
    assert top == pytest.approx(450.0)
    assert world_point(c, c.legs[2], (0, 0, c.legs[2].length))[2] == pytest.approx(
        900.0
    )
    # The seat is notched round the two rear legs.
    assert boxed_volume(c.seat) == pytest.approx(430 * 18 * 450 - 2 * 38 * 18 * 38)
    # The notches sit over the rear legs (world Y max side).
    leg = world_point(c, c.legs[3], (0, 0, 0))
    seat_corner = world_point(c, c.seat, (430 / 2 - 19, 0, 19))
    assert seat_corner[:2] == pytest.approx(leg[:2], abs=1e-6) or world_point(
        c, c.seat, (430 / 2 - 19, 0, 450 - 19)
    )[:2] == pytest.approx(leg[:2], abs=1e-6)
    assert "furniture.seat_table" in {
        i["code"] for i in DiningChair(table_height=900).check()
    }
    with pytest.raises(FurnitureError):
        DiningChair(back_height=600)


def test_desk_and_dining_table_heights():
    d = Desk()
    top = max(world_point(d, d.top, (0, s * 12.5, 0))[2] for s in (1, -1))
    assert top == pytest.approx(740.0)
    assert not d.check()
    assert "furniture.desk_height" in {i["code"] for i in Desk(height=800).check()}
    t = DiningTable(seats=6)
    assert t.top.length == pytest.approx(1800.0)
    top = max(world_point(t, t.top, (0, s * 15.0, 0))[2] for s in (1, -1))
    assert top == pytest.approx(750.0)
    with pytest.raises(FurnitureError):
        DiningTable(seats=5)


# --------------------------------------------------------------------------- #
# Cut list, nesting, banding
# --------------------------------------------------------------------------- #


def _overlap(a, b):
    return (
        a.x < b.x + b.length
        and b.x < a.x + a.length
        and a.y < b.y + b.width
        and b.y < a.y + a.width
    )


def test_nesting_keeps_grain_and_no_overlaps():
    c = Bookcase(800, 2000, 300, shelves=4, hardware=False)
    rows = cut_list(c)
    sheets = nest_sheets(rows, (2440, 1220), kerf=4, trim=10)
    names = [p.name for s in sheets for p in s.placements]
    panels = [r for r in rows if r.kind == "Panel"]
    assert len(names) == sum(r.quantity for r in panels)
    for s in sheets:
        for i, p in enumerate(s.placements):
            assert p.x >= 10 - 1e-9 and p.y >= 10 - 1e-9
            assert p.x + p.length <= 2430 + 1e-9 and p.y + p.width <= 1210 + 1e-9
            assert not p.rotated  # birch ply: grain along the sheet
            for q in s.placements[i + 1 :]:
                assert not _overlap(p, q)
        assert 0 < s.utilisation <= 1
    # Sides (2000 long) run along the 2440 sheet length.
    side = next(p for s in sheets for p in s.placements if p.name == "side_left")
    assert side.length == pytest.approx(2000.0)


def test_nesting_turns_grainless_pieces_and_rejects_oversize():
    long_mdf = Panel(300, 1250, "18 mm", "mdf")
    rows = cut_list([Panel(1300, 300, "18 mm", "mdf")])
    assert nest_sheets(rows)[0].placements[0].rotated
    rows_ply = cut_list([Panel(1300, 300, "18 mm", "plywood")])
    with pytest.raises(CutListError, match="grain"):
        nest_sheets(rows_ply)
    with pytest.raises(CutListError):
        nest_sheets(cut_list([Panel(1300, 2500, "18 mm", "mdf")]))
    del long_mdf


def test_edge_banding_bom():
    rows = cut_list(
        [
            Panel(560, 720, "18 mm", "mdf", "front"),
            SlabDoor(596, 716, hinge_side="none"),
        ]
    )
    lines = {l.material: l for l in edge_banding_bom(rows)}
    mdf = lines["mdf 18 mm"]
    assert mdf.width == 22.0
    assert mdf.edges == 1 + 4
    assert mdf.length == pytest.approx(720 + 25 + 2 * (596 + 716) + 4 * 25)


def test_hardware_bom_counts_a_base_cabinet():
    c = BaseCabinet(610, 876, 610, shelves=1)
    bom = hardware_bom(c)
    assert bom["CupHinge (full overlay)"] == 2 and bom["HingePlate"] == 2
    assert bom["ShelfPin"] == 4
    assert bom["ConfirmatScrew"] > 0


def test_hardware_parts_build_and_have_interfaces():
    for p in (
        ShelfPin(),
        ConfirmatScrew(),
        MinifixHousing(),
        MinifixBolt(34),
        CupHinge("half"),
        HingePlate(6),
        BallBearingSlide(300),
        UndermountSlide(305, "left"),
    ):
        assert show_dag(p)["DAG"]
    assert ShelfPin().volume_mm3() == pytest.approx(
        math.pi * 2.5**2 * 7.6
        + math.pi * 0.4 / 3 * (2.1**2 + 2.1 * 2.5 + 2.5**2)
        + math.pi * 3.5**2 * 1.5
        + math.pi * 2.5**2 * 8.5
        + math.pi * 0.5 / 3 * (2.5**2 + 2.5 * 2.0 + 2.0**2)
    )
    lo, hi = bounds(MinifixHousing())
    assert hi[0] - lo[0] == pytest.approx(15.0) and hi[2] == pytest.approx(12.0)
    with pytest.raises(HardwareError):
        MinifixBolt(30)
    with pytest.raises(HardwareError):
        ConfirmatScrew(45)


def test_readme_quickstart_runs(capsys):
    import re
    from pathlib import Path

    readme = (Path(__file__).resolve().parents[1] / "README.md").read_text()
    section = readme.split("## Example", 1)[1].split("## What's included", 1)[0]
    code = re.search(r"```python\n(.*?)```", section, re.S).group(1)
    code = "\n".join(l for l in code.splitlines() if not l.startswith("show("))
    exec(compile(code, "README quickstart", "exec"), {})
    assert "sheets" in capsys.readouterr().out


def test_two_door_base_cabinet_doors_close_flush():
    # examples/kitchen_base_cabinet.py: both overlay doors closed, coplanar,
    # on the carcass front (+X face, depth / 2) and side by side across Y
    from cadbuildr.foundation.math_utils import tf_relative_to_frame

    cab = BaseCabinet(width=800, height=870, depth=560, toe_kick="eu", doors=2)
    doors = [c for c in cab.components if c.name.value.startswith("door")]
    assert len(doors) == 2
    poses = [tf_relative_to_frame(d.frame, cab.frame) for d in doors]
    (t1, q1), (t2, q2) = poses
    assert q1 == pytest.approx(q2)  # same orientation: no door swung open
    assert t1[0] == pytest.approx(560 / 2 + 18 / 2)  # 18 mm door on the front
    assert t2[0] == pytest.approx(t1[0])
    assert t1[2] == pytest.approx(t2[2])
    assert abs(t2[1] - t1[1]) == pytest.approx(397 + 2)  # 397 mm doors, 2 mm gap
