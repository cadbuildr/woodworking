"""Kitchen planning data: size grids, worktops, appliance niches, clearances.

Every value is in mm and carries a source key from :data:`SOURCES`.
Values that are typical practice or a modelling choice (no published
figure found) are listed in :data:`ESTIMATED`.

The cabinet-making layer below the kitchen (32 mm system, hinge boring,
runner clearances, connectors) is :mod:`cadbuildr.woodworking.standards`.
"""

from __future__ import annotations

#: Source key -> URL (all opened 2026-12-10).
SOURCES = {
    "CATAS": "https://catas.com/uploads/media/unien1116-eng.pdf",  # EN 1116:2018 summary
    "IKEA-PG": "https://www.ikea.com/gb/en/files/pdf/44/22/4422f7ab/ikea-kitchen-planning-guide.pdf",
    "IKEA-CAB": "https://www.ikea.com/gb/en/files/pdf/f8/4f/f84f4466/metod-cabinets-guide.pdf",
    "IKEA-STONE": "https://www.ikea.com/be/en/files/pdf/69/b3/69b3f100/stone-worktops_min-measurements_be_en_v6.pdf",
    "NOB-TECH": "https://www.nobilia.de/fileadmin/assets/downloads/nobilia-Technische-Produktbeschreibung-en.pdf",
    "NOB-ERGO": "https://nobilia.de/en/products/interior-fittings/ergonomics",
    "DIYK-CARC": "https://advice.diy-kitchens.com/customer-questions/kitchen-unit-carcasses-specification/",
    "DIYK-GAP": "https://advice.diy-kitchens.com/customer-questions/gap-between-worktop-wall-units/amp/",
    "BOSCH-FAQ": "https://bosch-home.com/ne/products/fridges-freezers/fridges/installation-faq",
    "BOSCH-DEPTH": "https://media3.bosch-home.com/Documents/9001556820/en-GB/214854539.html",
    "BOSCH-OVEN": "https://www.bosch-home.co.uk/en/product/ovens/built-in-ovens/single-ovens/HBS573BS0B",
    "BOSCH-DW": "https://bosch-home.co.uk/en/mkt-product/SMV46MX00G",
    "BOSCH-HOB60": "https://www.bosch-home.co.uk/en/product/PUE611BB5E",
    "LIEB-ZA": "https://www.liebherr.com/en-za/fridges-freezers/fridges-6634158",
    "CDA": "https://manualslib.com/manual/767364/Cda-Cst.html?page=8",
    "KRAFTMAID": "https://www.kraftmaid.com/kraftmaid/kitchen-cabinet-sizes",
    "NKBA-SUM": "https://www.thewcsupply.com/pages/kitchen-design-guidelines-standard-clearances",
    "TOOLST": "https://www.toolstation.com/help-and-advice/how-to-guides/how-to-fit-a-kitchen-worktop",
}

# --------------------------------------------------------------------------- #
# EN 1116 coordinating sizes [CATAS]
# --------------------------------------------------------------------------- #

EN1116_WORKTOP_HEIGHTS = (850.0, 900.0, 950.0)
EN1116_UNDER_COUNTER_RECESS = {850.0: 820.0, 900.0: 870.0, 950.0: 920.0}  # min
EN1116_WALL_UNIT_GAP_MIN = 450.0  # worktop top to wall-unit underside
EN1116_PLINTH_MIN = 80.0
EN1116_WORKTOP_DEPTH_MIN = 600.0
EN1116_WALL_DEPTH = (310.0, 400.0)  # min, max
EN1116_APPLIANCE_WIDTHS = (450.0, 600.0)

# --------------------------------------------------------------------------- #
# Generic European frameless grid (UK / DE practice)
# --------------------------------------------------------------------------- #

#: Carcass widths. EN 1116's appliance table names 400/500/600/900; the
#: full 150…1200 range is common practice (ESTIMATED: no published module).
EU_WIDTHS = (
    150.0, 200.0, 300.0, 400.0, 450.0, 500.0, 600.0, 800.0, 900.0, 1000.0, 1200.0,
)  # fmt: skip
EU_BASE_BODY_HEIGHT = 720.0  # [DIYK-GAP] (nobilia 720 std [NOB-ERGO])
EU_BASE_DEPTH = 560.0  # ESTIMATED: 560 body + 18 front + 22 overhang = 600 worktop
EU_WALL_HEIGHTS = (570.0, 720.0, 900.0)  # [DIYK-CARC]
EU_WALL_DEPTH = 320.0  # inside EN 1116's 310…400 [CATAS]; value ESTIMATED
EU_TALL_HEIGHTS = (1970.0, 2150.0)  # [DIYK-GAP]
EU_PLINTH_HEIGHT = 150.0  # [DIYK-GAP], nobilia default [NOB-TECH]
EU_PLINTH_SETBACK = 60.0  # ESTIMATED: no published plinth setback found
PLINTH_BOARD_THICKNESS = 13.0  # nobilia MDF plinth [NOB-TECH]
FRONT_GAP = 3.0  # ESTIMATED: Blum's gap table allows 1.5–3 for 19 mm fronts

# --------------------------------------------------------------------------- #
# US (frameless / face-frame) [KRAFTMAID]
# --------------------------------------------------------------------------- #

US_BASE_HEIGHT = 876.3  # 34-1/2" incl. toe kick
US_BASE_DEPTH = 609.6  # 24"
US_COUNTER_HEIGHT = 914.4  # 36" with a 1-1/2" top
US_WIDTHS = tuple(25.4 * w for w in range(6, 49, 3))  # 6…48" in 3" steps
US_WALL_DEPTH = 304.8  # 12"
US_WALL_BOTTOM_ABOVE_COUNTER = 457.2  # 18"
US_TALL_HEIGHTS = tuple(25.4 * h for h in (84, 87, 90, 93, 96))

# --------------------------------------------------------------------------- #
# Worktops
# --------------------------------------------------------------------------- #

WORKTOP_THICKNESS = 38.0  # laminate [NOB-TECH] (UK 40 [DIYK-GAP])
WORKTOP_DEPTH = 600.0  # EN 1116 minimum [CATAS]; IKEA full depth 635 [IKEA-STONE]
WORKTOP_MAX_LENGTH = (
    4100.0  # ESTIMATED: common laminate stock (nobilia 5100 [NOB-TECH])
)
WORKTOP_FRONT_OVERHANG = (10.0, 20.0)  # [TOOLST] typical
CUTOUT_TO_JOINT_MIN = 50.0  # hob cut-out to worktop joint [IKEA-STONE]
CUTOUT_BACK_MIN = 50.0  # ESTIMATED: worktop left behind a cut-out
SINK_TO_EDGE_MIN = 100.0  # sink edge to worktop end [IKEA-PG]

# --------------------------------------------------------------------------- #
# Clearances and ergonomics
# --------------------------------------------------------------------------- #

WALL_UNIT_GAP = 500.0  # IKEA recommendation [IKEA-CAB]; EN minimum 450
HOOD_ABOVE_ELECTRIC_HOB = 650.0  # recommended [CDA]
HOOD_ABOVE_GAS_HOB = 750.0  # recommended [CDA]
HOB_WALL_UNIT_CLEARANCE = HOOD_ABOVE_ELECTRIC_HOB
HOB_TO_WALL_MIN = 200.0  # hob to side wall [IKEA-PG]
HOB_TO_TALL_MIN = 200.0  # ESTIMATED: the side-wall rule applied to a tall unit
HOB_TO_SINK_MIN = 400.0  # worktop between hob and sink [IKEA-PG]
HOB_LANDING_MIN = 305.0  # 12" one side (15" the other) [NKBA-SUM]
CORNER_FILLER = 50.0  # filler so doors/drawers clear [IKEA-PG]
HANDLE_PROJECTION = 35.0  # ESTIMATED: bar handle projection
MIN_FRONT_GAP = 1.5  # ESTIMATED: smallest gap in Blum's gap table
SINK_SERVICE_REACH = 400.0  # ESTIMATED: sink centre to water / waste point
DISHWASHER_TO_SINK_MAX = 914.4  # 36" edge to edge [NKBA-SUM]

# --------------------------------------------------------------------------- #
# Appliance niches (generic = one published model's installation figures)
# --------------------------------------------------------------------------- #

FRIDGE_1780 = dict(
    body=(540.0, 545.0, 1770.0),  # ESTIMATED envelope inside the niche
    niche_width=(560.0, 570.0),  # [LIEB-ZA]
    niche_height=(1772.0, 1788.0),  # [LIEB-ZA]; Bosch 1775 [BOSCH-FAQ]
    niche_depth_min=550.0,  # [BOSCH-DEPTH] (560 recommended)
    vent_cm2=200.0,  # back and bottom openings [BOSCH-FAQ]
    source="LIEB-ZA, BOSCH-FAQ, BOSCH-DEPTH",
)
DISHWASHER_60 = dict(
    body=(598.0, 550.0, 815.0),  # ESTIMATED envelope at minimum height
    niche_width=(600.0, 608.0),  # [BOSCH-DW]
    niche_height=(815.0, 875.0),  # [BOSCH-DW]
    niche_depth_min=550.0,  # [BOSCH-DW]
    source="BOSCH-DW",
)
HOB_60 = dict(
    body=(
        592.0,
        522.0,
        57.0,
    ),  # ESTIMATED glass 592 x 522; 51 below the top [BOSCH-HOB60]
    cutout=(560.0, 490.0),  # 560 x 490…500 [BOSCH-HOB60]
    cutout_front=50.0,  # ESTIMATED
    side_clearance=HOB_TO_WALL_MIN,
    source="BOSCH-HOB60",
)
SINK_800 = dict(
    body=(780.0, 500.0, 190.0),  # ESTIMATED generic inset sink
    cutout=(760.0, 480.0),  # ESTIMATED
    cutout_front=60.0,  # ESTIMATED
    source="generic (no sink maker table in the census yet)",
)
OVEN_60 = dict(
    body=(594.0, 548.0, 595.0),  # [BOSCH-OVEN]
    niche_width=(560.0, 568.0),  # [BOSCH-OVEN]
    niche_height=(585.0, 595.0),  # [BOSCH-OVEN]
    niche_depth_min=550.0,  # [BOSCH-OVEN]
    source="BOSCH-OVEN",
)

ESTIMATED = {
    "EU_WIDTHS": "150…1200 common practice; EN 1116 lists 400/500/600/900 for appliance bases",
    "EU_BASE_DEPTH": "560 body so 560 + 18 front + 22 overhang = 600 worktop",
    "EU_WALL_DEPTH": "320, inside EN 1116's 310…400 range",
    "EU_PLINTH_SETBACK": "60 mm; no published plinth setback found",
    "FRONT_GAP": "3 mm between fronts",
    "WORKTOP_MAX_LENGTH": "4100 mm laminate stock",
    "CUTOUT_BACK_MIN": "50 mm of worktop behind a cut-out",
    "HOB_TO_TALL_MIN": "the 200 mm hob-to-side-wall rule applied to a tall unit side",
    "HANDLE_PROJECTION": "35 mm bar handle",
    "MIN_FRONT_GAP": "1.5 mm",
    "SINK_SERVICE_REACH": "400 mm sink centre to the water / waste point",
    "FRIDGE_1780.body / DISHWASHER_60.body / HOB_60.body / SINK_800": "appliance envelopes",
    "HOB_60.cutout_front / SINK_800.cutout_front": "cut-out set-back from the worktop front",
}
