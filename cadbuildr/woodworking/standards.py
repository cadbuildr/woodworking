"""Cabinet-making data tables: the 32 mm system, hardware and furniture sizes.

Every number here is cited to a standard, a datasheet or a published
reference. Values that are typical practice rather than a published
specification are listed under ``Estimated:`` in the owning docstring and
in :data:`ESTIMATED`. Brand names appear only to say which hardware the
dimensions are compatible with.

Sources
-------
- [S32] 32 mm cabinetmaking system: 5 mm holes on 32 mm centres, first row
  37 mm from the front edge, hole depth 12–14 mm.
  https://en.wikipedia.org/wiki/32_mm_cabinetmaking_system
- [BLUM-CT] Blum CLIP top / CLIP top BLUMOTION 110° hinge brochure: 35 mm
  cup, 13 mm drilling depth, overlay tables (mounting plate 0/3/6/9 mm,
  drilling distance C = 3…7 mm), inset plate set back by door thickness
  + 1.5 mm, mounting plates at A = 37 mm.
  https://www.ldlonline.co.uk/media/wysiwyg/others/media/clip-top-blumotion-1.pdf
  and the Blum catalogue https://publications.blum.com/2022/catalogue/en/118/
- [ACC-3832] Accuride 3832E side-mount ball-bearing slide technical sheet:
  height 1.80" (45.7 mm), side space 1/2" +1/32" (12.7 +0.8 mm) per side,
  lengths 6"–28" (the metric 250…700 mm range), full extension, 100 lb
  (45.5 kg), cabinet-member holes on the 32 mm system 37 mm from the front.
  https://res.cloudinary.com/amerhart/image/upload/Documents/Product/3832E%20Technical%20Sheet.pdf
- [BLUM-TAN] Blum TANDEM 563H undermount installation instructions: inside
  drawer width = opening − 42 mm, drawer sides ≤ 16 mm, bottom recess
  13 mm, 6 mm minimum top clearance.
  https://xcart.wurthlac.com/skin/common_files/files/specs/B563H2290B_Installation%20Instruction.pdf
- [HAF-CONF] Häfele Confirmat one-piece connector 7 × 50, for Ø 5 mm drill
  hole, SW4 hex socket.
  https://www.heimwerkertools.com/en/tools/fixing-material/screws/4447/haefele-joining-connector-confirmat-countersunk-head-for-borehole-oe-5-mm-steel-with-internal-hexagon-sw4-black
- [HAF-MF15] Häfele Minifix 15 connector housing: Ø 15 mm bore, drilling
  depth 12.5 (+0.5) mm for wood from 16 mm, drilling distance B = 24 or
  34 mm from the housing centre to the panel edge.
  https://heimwerkertools.com/en/furniture-fittings/furniture-connectors/minifix-connectors/152/haefele-connector-housing-minifix-15-zinc-die-cast-with-cover-edge-for-wood-thickness-16-mm
- [CAB-US] US kitchen cabinet sizes: base 34-1/2" (876 mm) high × 24"
  (610 mm) deep, toe kick 3–4-1/2" high × 3" (76 mm) deep, wall cabinets
  12" (305 mm) deep. https://houseplanshelper.com/kitchen-cabinet-dimensions.html
  and https://kitchencabinetkings.com/kitchen-cabinet-sizes
- [MATTRESS] Mattress sizes, US (twin 38×75", full 54×75", queen 60×80",
  king 76×80") and European (90/140/160/180 × 200 cm).
  https://en.wikipedia.org/wiki/Bed_size
- [EN527] EN 527-1:2011 Office furniture – Work tables and desks –
  Dimensions: fixed-height desk type A 740 mm (± 20 mm).
- [NEUFERT] Neufert, *Architects' Data* (4th ed., 2012), dining: seat
  height ≈ 450 mm, table height ≈ 750 mm, 600 mm table edge per diner.
"""

from __future__ import annotations

# --------------------------------------------------------------------------- #
# 32 mm system [S32]
# --------------------------------------------------------------------------- #

SYSTEM32_PITCH = 32.0  # hole spacing
SYSTEM32_SETBACK = 37.0  # first hole row from the front edge
SHELF_PIN_HOLE_DIAMETER = 5.0
SHELF_PIN_HOLE_DEPTH = 12.0  # [S32] 12–14 mm; the shallow end for 16 mm board

# --------------------------------------------------------------------------- #
# Sheet goods: real thicknesses (mm)
# --------------------------------------------------------------------------- #

# Carcass materials: name -> (Panel nominal thickness key, Panel material).
# 18 mm birch ply and MDF are the metric standard sizes; "19 mm" is the
# 3/4"-class metric MDF/ply; 16 mm melamine-faced chipboard is the
# flat-pack carcass standard; 3/4" US ply measures 18.3 mm (23/32").
CARCASS_MATERIALS: dict[str, tuple[str, str]] = {
    "18 mm birch ply": ("18 mm", "birch plywood"),
    "19 mm ply": ("19 mm", "plywood"),
    '3/4" ply (18.3 mm)': ('3/4" ply', "plywood"),
    "18 mm MDF": ("18 mm", "mdf"),
    "19 mm MDF": ("19 mm", "mdf"),
    "16 mm melamine": ("16 mm", "melamine"),
    "18 mm melamine": ("18 mm", "melamine"),
}

# Back panels: name -> (Panel nominal thickness key, material).
BACK_MATERIALS: dict[str, tuple[str, str]] = {
    "6 mm ply": ("6 mm", "plywood"),
    '1/4" ply (5.2 mm)': ('1/4" ply', "plywood"),
    "3 mm hardboard": ("3 mm", "mdf"),
    "8 mm melamine": ("8 mm", "melamine"),
}

# --------------------------------------------------------------------------- #
# Concealed 35 mm cup hinge (Blum CLIP top 110° compatible) [BLUM-CT]
# --------------------------------------------------------------------------- #

HINGE_CUP_DIAMETER = 35.0
HINGE_CUP_BORE_DEPTH = 13.0
HINGE_SCREW_SPACING = 45.0  # boring pattern 45/9.5: screw holes 45 mm apart
HINGE_SCREW_OFFSET = 9.5  # ... on a line 9.5 mm from the cup centre
HINGE_DRILLING_DISTANCE = (3.0, 7.0)  # C: cup edge to door edge, mm
HINGE_PLATE_SETBACK = 37.0  # mounting-plate screw line from the front edge
HINGE_PLATE_HEIGHTS = (0.0, 3.0, 6.0, 9.0)  # mounting plate "distance"

# Front overlay FA = C + k - P for C = 3…7 and plate P = 0/3/6/9 mm, read off
# the [BLUM-CT] overlay tables (overlay: 14…18 mm at P = 0; dual 4.5…8.5;
# inset -4…0). The arm crank between the three variants is therefore
# 9.5 mm (overlay -> half) and 18 mm (overlay -> inset), as Blum's
# straight / 9.5 mm / 18 mm cranked arms.
HINGE_OVERLAY_CONSTANT = {"full": 11.0, "half": 1.5, "inset": -7.0}
HINGE_INSET_PLATE_SETBACK_EXTRA = 1.5  # plate moves back door t + 1.5 mm

# --------------------------------------------------------------------------- #
# Drawer slides
# --------------------------------------------------------------------------- #

# Side-mount ball-bearing (Accuride 3832E compatible) [ACC-3832]
BALL_SLIDE_HEIGHT = 45.7
BALL_SLIDE_SIDE_SPACE = 12.7  # per side; tolerance +0.8 / -0
BALL_SLIDE_SIDE_SPACE_TOL = 0.8
BALL_SLIDE_LENGTHS = (
    250.0,
    300.0,
    350.0,
    400.0,
    450.0,
    500.0,
    550.0,
    600.0,
    650.0,
    700.0,
)
BALL_SLIDE_SETBACK = 37.0  # cabinet holes on the 32 mm line
BALL_SLIDE_LOAD_KG = 45.5

# Undermount (Blum TANDEM 563H compatible) [BLUM-TAN]
UNDERMOUNT_WIDTH_DEDUCTION = 42.0  # inside drawer width = opening - 42
UNDERMOUNT_MAX_SIDE = 16.0
UNDERMOUNT_BOTTOM_RECESS = 13.0
UNDERMOUNT_TOP_CLEARANCE = 6.0
UNDERMOUNT_LENGTHS = (229.0, 305.0, 381.0, 457.0, 533.0)  # 9"…21" nominal

# --------------------------------------------------------------------------- #
# Knock-down fittings
# --------------------------------------------------------------------------- #

# Confirmat 7 x 50 [HAF-CONF]
CONFIRMAT = {
    "thread": 7.0,  # major diameter
    "length": 50.0,
    "pilot": 5.0,  # drill hole in the edge of the joined panel
    "clearance": 7.0,  # through hole in the face panel
    "head": 10.0,  # countersunk head diameter (Estimated)
    "hex": 4.0,  # SW4 socket
}

# Minifix 15 [HAF-MF15]
MINIFIX = {
    "housing_diameter": 15.0,
    "housing_depth": 12.5,
    "distance_b": 24.0,  # housing centre to the panel edge (24 or 34)
    "bolt_hole": 8.0,  # cross bore in the panel edge for the bolt (Estimated)
    "bolt_screw_hole": 5.0,  # bolt screwed into the side (Estimated)
    "bolt_screw_depth": 11.0,  # (Estimated)
    "min_panel": 16.0,
}

# --------------------------------------------------------------------------- #
# Cabinets [CAB-US] and European kitchen sizes
# --------------------------------------------------------------------------- #

TOE_KICK = {"us": (102.0, 76.0), "eu": (150.0, 60.0)}  # (height, setback)

# --------------------------------------------------------------------------- #
# Beds [MATTRESS]: name -> (width, length) in mm
# --------------------------------------------------------------------------- #

MATTRESS_SIZES: dict[str, tuple[float, float]] = {
    "Twin (US)": (965.0, 1905.0),
    "Full (US)": (1372.0, 1905.0),
    "Queen (US)": (1524.0, 2032.0),
    "King (US)": (1930.0, 2032.0),
    "EU 90x200": (900.0, 2000.0),
    "EU 140x200": (1400.0, 2000.0),
    "EU 160x200": (1600.0, 2000.0),
    "EU 180x200": (1800.0, 2000.0),
}

# --------------------------------------------------------------------------- #
# Tables, desks and chairs [EN527] [NEUFERT]
# --------------------------------------------------------------------------- #

DESK_HEIGHT = 740.0
DESK_HEIGHT_TOL = 20.0
DINING_TABLE_HEIGHT = 750.0
DINING_SEAT_HEIGHT = 450.0
SEAT_TO_TABLE = (270.0, 320.0)  # comfortable seat-to-table-top range
PLACE_WIDTH = 600.0  # table edge per diner

# --------------------------------------------------------------------------- #
# Edge banding
# --------------------------------------------------------------------------- #

# Banding tape is sold a few mm wider than the board and trimmed flush;
# each banded edge needs an overhang at both ends for trimming.
EDGE_BAND_OVERSIZE = 4.0  # tape width = board thickness + 4 (22 mm for 18 mm)
EDGE_BAND_TRIM = 25.0  # extra length per banded edge (both ends)

ESTIMATED = {
    "SHELF_PIN_HOLE_DEPTH": "12 mm chosen inside the 12–14 mm range",
    "CONFIRMAT.head": "10 mm head diameter, common for 7 x 50 connectors",
    "MINIFIX.bolt_hole": "8 mm cross bore for a screw-in bolt",
    "MINIFIX.bolt_screw_hole/depth": "5 mm x 11 mm for the bolt thread",
    "TOE_KICK.eu": "150 mm plinth on adjustable legs, 60 mm setback",
    "EDGE_BAND_OVERSIZE/TRIM": "tape oversize and end-trim allowance",
    "UNDERMOUNT_LENGTHS": "nominal 9/12/15/18/21 inch runners",
}
