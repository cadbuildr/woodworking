"""Upright Adirondack chair from the park photo — hierarchical build.

Functional groups are SUBASSEMBLIES (`back`, `seat`), so the part tree
reads like the object: chair → back / seat / legs+arms, instead of a
flat list of 60 parts. Subassemblies share the chair's coordinate
system (placed with no tf); parts that bridge two groups (front legs,
paddle arms) and the group-to-group fastening screws live at the top
level, added with `join=False` so groups stay groups.

Chair frame: front = -X, up = +Z, seat spans +Y.
"""

from cadbuildr.foundation import Assembly, show
from cadbuildr.stdlib.fasteners import WoodScrew
from cadbuildr.woodworking import Beam, Board, cross_lap, screwed_overlap

SCREW = lambda: WoodScrew("8", 32)

SEAT_H = 440
SEAT_W = 470            # rail length; posts sit 60mm in from each rail end
POST = 40
STRINGER = dict(w=70, t=32, l=520)

# Deck poses on the rear posts — exactly what screwed_overlap gives the
# stringers when jointed to the posts at SEAT_H (rail_face "py" left,
# "px"+flip right). Named so the whole deck can live in its own
# subassembly and still land on the posts to the millimetre.
LEFT_STRINGER_POSE = {
    "translation": [-480.0, 36.0, 440.0],
    "rotation": [-0.70710678, 0.0, -0.70710678, 0.0],
}
RIGHT_STRINGER_POSE = {
    "translation": [-480.0, 314.0, 440.0],
    "rotation": [0.0, 0.70710678, 0.0, 0.70710678],
}

chair = Assembly(name="chair")

# --- BACK: rear posts + rails + 7-slat fan (self-contained group) --------
back = Assembly(name="back")
rear_left = Beam(POST, POST, 980)
back.add_component(rear_left)  # grounded: vertical at origin

back_rail_low = Board(70, 22, SEAT_W)
# Flat on the post's -X (front) face, running across in Y.
screwed_overlap(back, back_rail_low, rear_left, at_board=60,
                at_rail=SEAT_H + 150, rail_face="nx",
                screw_factory=SCREW, n_screws=1)
# The rail carries the second rear post near its far end.
rear_right = Beam(POST, POST, 980)
screwed_overlap(back, rear_right, back_rail_low, at_board=SEAT_H + 150,
                at_rail=SEAT_W - 60, rail_face="ny",
                screw_factory=SCREW, n_screws=1)

back_rail_high = Board(70, 22, SEAT_W)
screwed_overlap(back, back_rail_high, rear_left, at_board=60,
                at_rail=SEAT_H + 430, rail_face="nx",
                screw_factory=SCREW, n_screws=1)
screwed_overlap(back, back_rail_high, rear_right, at_board=SEAT_W - 60,
                at_rail=SEAT_H + 430, rail_face="nx", join=False,
                screw_factory=SCREW, n_screws=1)

# Fan: 7 slats, tops on an arc.
FAN_LENGTHS = [560, 640, 700, 720, 700, 640, 560]
FAN_POS = [50, 112, 174, 236, 298, 360, 422]  # along the back rails
for length, rpos in zip(FAN_LENGTHS, FAN_POS):
    fan_slat = Board(56, 16, length)
    screwed_overlap(back, fan_slat, back_rail_low, at_board=90,
                    at_rail=rpos, rail_face="py", flip=True,
                    screw_factory=SCREW, n_screws=1)
    screwed_overlap(back, fan_slat, back_rail_high, at_board=370,
                    at_rail=rpos, rail_face="py", join=False,
                    screw_factory=SCREW, n_screws=1)

chair.add_component(back)

# --- SEAT: stringer deck + 4 slats (self-contained group) ----------------
seat = Assembly(name="seat")
left_stringer = Board(STRINGER["w"], STRINGER["t"], STRINGER["l"])
right_stringer = Board(STRINGER["w"], STRINGER["t"], STRINGER["l"])
seat.add_component(left_stringer, tf=LEFT_STRINGER_POSE)
seat.add_component(right_stringer, tf=RIGHT_STRINGER_POSE)

SLAT = dict(w=88, t=20, l=SEAT_W)
for pos in (90, 195, 300, 405):
    seat_slat = Board(SLAT["w"], SLAT["t"], SLAT["l"])
    screwed_overlap(seat, seat_slat, left_stringer, at_board=60,
                    at_rail=pos, rail_face="nx", screw_factory=SCREW)
    screwed_overlap(seat, seat_slat, right_stringer, at_board=SLAT["l"] - 60,
                    at_rail=pos, rail_face="nx", join=False,
                    screw_factory=SCREW)

chair.add_component(seat)

# --- fasten the deck to the rear posts (screws only — groups stay groups)
screwed_overlap(chair, left_stringer, rear_left, at_board=STRINGER["l"] - 40,
                at_rail=SEAT_H, rail_face="py", join=False,
                screw_factory=SCREW)
screwed_overlap(chair, right_stringer, rear_right, at_board=STRINGER["l"] - 40,
                at_rail=SEAT_H, rail_face="px", flip=True, join=False,
                screw_factory=SCREW)

# --- front legs up to arm height (bridge parts: deck → arms) -------------
ARM_H = 660
front_left = Beam(POST, POST, ARM_H)
front_right = Beam(POST, POST, ARM_H)
screwed_overlap(chair, front_left, left_stringer,
                at_board=SEAT_H - STRINGER["t"] / 2,
                at_rail=60, rail_face="py", flip=True, screw_factory=SCREW)
screwed_overlap(chair, front_right, right_stringer,
                at_board=SEAT_H - STRINGER["t"] / 2,
                at_rail=60, rail_face="py", screw_factory=SCREW)

# --- paddle arms on the front posts ---------------------------------------
# cross_lap runs mirror on the mirrored post; measure the lap from the
# opposite arm end on the right so both paddles reach forward.
for post, lap_at in ((front_left, 110), (front_right, 430)):
    arm = Board(130, 22, 540)
    cross_lap(chair, post, arm, at_a=ARM_H - 11, at_b=lap_at)

show(chair)
