"""Upright Adirondack chair: slats and flat paddle arms, every joint screwed.

Functional groups are SUBASSEMBLIES (`back`, `seat`), so the part tree
reads like the object: chair → back / seat / legs, arms and apron, instead
of a flat list of parts. Subassemblies share one frame (placed with the
same tf, FACING); parts that bridge two groups (front legs, arm
rails, arms) and the group-to-group screws live at the top level, added
with `join=False` so groups stay groups.

Build frame: front = -X, up = +Z, seat spans +Y. The rear posts stand at
Y = 0 and Y = POST_SPAN; the origin is the foot of the left one. FACING
turns the finished chair to look along -Y, the front view.
"""

from cadbuildr.foundation import Assembly, show
from cadbuildr.stdlib.fasteners import WoodScrew
from cadbuildr.woodworking import Beam, Board, screwed_overlap


def screw(length):
    """A fresh #8 wood screw per position."""
    return lambda: WoodScrew("8", length)


SLAT_SCREW = screw(32)  # through 16-20 mm slats
BOARD_SCREW = screw(45)  # through 22 mm boards
RAIL_SCREW = screw(57)  # through 30-32 mm rails

POST = 40
POST_SPAN = 500  # rear post centres, across the chair
SEAT_H = 420  # stringer centre line
STRINGER_W, STRINGER_T, STRINGER_L = 70, 32, 520
REAR_POST_AT = STRINGER_L - 40  # where the stringers cross the rear posts
FRONT_LEG_AT = POST / 2  # flush with the front end of the stringers

# The stringers run front to back against the inner faces of the posts: named
# poses, so the whole deck lives in its own subassembly.
STRINGER_Y = (POST + STRINGER_T) / 2
LEFT_STRINGER_POSE = {
    "translation": [-REAR_POST_AT, STRINGER_Y, SEAT_H],
    "rotation": [-0.70710678, 0.0, -0.70710678, 0.0],
}
RIGHT_STRINGER_POSE = {
    "translation": [-REAR_POST_AT, POST_SPAN - STRINGER_Y, SEAT_H],
    "rotation": [0.0, 0.70710678, 0.0, 0.70710678],
}

FACING = {
    "translation": [0.0, 0.0, 0.0],
    "rotation": [0.70710678, 0.0, 0.0, 0.70710678],
}

chair = Assembly(name="chair")

# --- BACK: rear posts + rails + 7-slat fan (self-contained group) --------
RAIL_L = 620
RAIL_OVERHANG = (RAIL_L - POST_SPAN) / 2
LOW_RAIL_H, HIGH_RAIL_H = SEAT_H + 130, SEAT_H + 430

back = Assembly(name="back")
rear_left = Beam(POST, POST, 960)
back.add_component(rear_left)  # grounded: vertical at origin

back_rail_low = Board(70, 22, RAIL_L)
# Flat on the post's -X (front) face, running across in Y.
screwed_overlap(back, back_rail_low, rear_left, at_board=RAIL_OVERHANG,
                at_rail=LOW_RAIL_H, rail_face="nx", screw_factory=BOARD_SCREW)
# The rail carries the second rear post near its far end.
rear_right = Beam(POST, POST, 960)
screwed_overlap(back, rear_right, back_rail_low, at_board=LOW_RAIL_H,
                at_rail=RAIL_L - RAIL_OVERHANG, rail_face="ny",
                screw_factory=screw(57))

back_rail_high = Board(70, 22, RAIL_L)
screwed_overlap(back, back_rail_high, rear_left, at_board=RAIL_OVERHANG,
                at_rail=HIGH_RAIL_H, rail_face="nx", screw_factory=BOARD_SCREW)
screwed_overlap(back, back_rail_high, rear_right,
                at_board=RAIL_L - RAIL_OVERHANG, at_rail=HIGH_RAIL_H,
                rail_face="nx", join=False, screw_factory=BOARD_SCREW)

# Fan: 7 slats, tops on an arc, centred on the rails.
FAN_LENGTHS = [560, 640, 700, 720, 700, 640, 560]
FAN_PITCH = 70
FAN_FOOT = 70  # slat foot to the low rail's centre line
for i, length in enumerate(FAN_LENGTHS):
    fan_slat = Board(62, 16, length)
    at = RAIL_L / 2 + (i - 3) * FAN_PITCH
    screwed_overlap(back, fan_slat, back_rail_low, at_board=FAN_FOOT,
                    at_rail=at, rail_face="py", flip=True,
                    screw_factory=SLAT_SCREW)
    screwed_overlap(back, fan_slat, back_rail_high,
                    at_board=FAN_FOOT + HIGH_RAIL_H - LOW_RAIL_H,
                    at_rail=at, rail_face="py", join=False,
                    screw_factory=SLAT_SCREW)

chair.add_component(back, tf=FACING)

# --- SEAT: stringer deck + 4 slats (self-contained group) ----------------
seat = Assembly(name="seat")
left_stringer = Board(STRINGER_W, STRINGER_T, STRINGER_L)
right_stringer = Board(STRINGER_W, STRINGER_T, STRINGER_L)
seat.add_component(left_stringer, tf=LEFT_STRINGER_POSE)
seat.add_component(right_stringer, tf=RIGHT_STRINGER_POSE)

SLAT_L = POST_SPAN - POST - 4  # between the legs, 2 mm clear each side
SLAT_OVERHANG = SLAT_L / 2 - (POST_SPAN / 2 - STRINGER_Y)
for pos in (48, 154, 260, 366):
    seat_slat = Board(96, 20, SLAT_L)
    screwed_overlap(seat, seat_slat, left_stringer, at_board=SLAT_OVERHANG,
                    at_rail=pos, rail_face="nx", screw_factory=SLAT_SCREW)
    screwed_overlap(seat, seat_slat, right_stringer,
                    at_board=SLAT_L - SLAT_OVERHANG, at_rail=pos,
                    rail_face="nx", join=False, screw_factory=SLAT_SCREW)

chair.add_component(seat, tf=FACING)

# --- fasten the deck to the rear posts (screws only — groups stay groups)
screwed_overlap(chair, left_stringer, rear_left, at_board=REAR_POST_AT,
                at_rail=SEAT_H, rail_face="py", join=False,
                screw_factory=RAIL_SCREW)
screwed_overlap(chair, right_stringer, rear_right, at_board=REAR_POST_AT,
                at_rail=SEAT_H, rail_face="px", flip=True, join=False,
                screw_factory=RAIL_SCREW)

# --- front legs, outside the stringers and in line with the rear posts ---
ARM_H = 640  # underside of the arms
front_left = Beam(POST, POST, ARM_H)
front_right = Beam(POST, POST, ARM_H)
screwed_overlap(chair, front_left, left_stringer, at_board=SEAT_H,
                at_rail=FRONT_LEG_AT, rail_face="ny",
                screw_factory=RAIL_SCREW)
screwed_overlap(chair, front_right, right_stringer, at_board=SEAT_H,
                at_rail=FRONT_LEG_AT, rail_face="ny", flip=True,
                screw_factory=RAIL_SCREW)

# --- apron across the front legs, top edge level with the seat -----------
APRON_W = 88
APRON_H = SEAT_H + STRINGER_W / 2 + 20 - APRON_W / 2
apron = Board(APRON_W, 20, POST_SPAN + POST)
screwed_overlap(chair, apron, front_left, at_board=POST / 2, at_rail=APRON_H,
                rail_face="px", screw_factory=SLAT_SCREW)
screwed_overlap(chair, apron, front_right, at_board=POST_SPAN + POST / 2,
                at_rail=APRON_H, rail_face="px", join=False,
                screw_factory=SLAT_SCREW)

# --- flat paddle arms on rails between the front legs and the rear posts --
ARM_RAIL = dict(width=40, thickness=30, length=REAR_POST_AT + POST / 2)
for leg, post, post_face, top, flip in (
    (front_left, rear_left, "ny", "px", True),
    (front_right, rear_right, "py", "nx", False),
):
    arm_rail = Board(**ARM_RAIL)
    height = ARM_H - ARM_RAIL["width"] / 2
    screwed_overlap(chair, arm_rail, leg, at_board=POST / 2, at_rail=height,
                    rail_face="py", flip=flip, screw_factory=RAIL_SCREW)
    screwed_overlap(chair, arm_rail, post,
                    at_board=ARM_RAIL["length"] - POST / 2, at_rail=height,
                    rail_face=post_face, join=False, screw_factory=RAIL_SCREW)
    # 50 mm of overhang in front of the leg; ends just short of the fan.
    arm = Board(130, 22, 468)
    screwed_overlap(chair, arm, arm_rail, at_board=arm.length / 2,
                    at_rail=arm.length / 2 - 50, cross=False, rail_face=top,
                    screw_factory=BOARD_SCREW, n_screws=3, screw_pitch=150)

show(chair)
