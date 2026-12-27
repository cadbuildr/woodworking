"""Wood joinery library: beams + joinery interfaces built on foundation anchors.

Two API levels:

- :mod:`interfaces` — the precise API: explicit sites (``beam.end("b")``,
  ``beam.face("px").at(650, from_="a")``), spec objects, and a validating
  :class:`Joinery` builder (site bookkeeping, collision checks, loop closing).
- :mod:`joints` — legacy one-liners kept for the demo gallery; they guess
  ends/faces/directions and cannot express closed loops. Prefer the
  interfaces API for anything beyond a single-joint illustration.

Every joint lands in the assembly as a foundation ``Connection`` (mate +
``PartModifier`` cuts). :mod:`cuts` exposes the shared cut helpers for
geometry no joint makes for you.

Library content (all in the ``cadbuildr.library-manifest``):

- stock (:mod:`beam`, :mod:`board`, :mod:`stock`): ``Beam``, ``Board``,
  ``Lumber`` (nominal sizes), ``Panel`` (sheet goods), ``Dowel``;
- joints: the site-based :mod:`site_joints` operations and the legacy
  one-liners in :mod:`joints`, plus ``screwed_overlap``;
- projects (:mod:`projects`): ``TableFrame``, ``Bookshelf``,
  ``PictureFrame``, ``FingerJointBox`` — configurable, built only with
  joinery interfaces;
- :mod:`cutlist`: ``cut_list`` / ``format_cut_list`` / ``optimize_lengths``,
  sheet nesting (``nest_sheets``), ``edge_banding_bom``, ``hardware_bom``;
- cabinetry on the 32 mm system (:mod:`carcass`, :mod:`furniture`):
  ``Carcass``, ``BaseCabinet``, ``WallCabinet``, ``TallCabinet``,
  ``Bookcase``; hardware (:mod:`hardware`): ``CupHinge``, ``HingePlate``,
  ``BallBearingSlide``, ``UndermountSlide``, ``ConfirmatScrew``,
  ``MinifixHousing``, ``MinifixBolt``, ``ShelfPin``; doors and drawers
  (:mod:`doors`): ``SlabDoor``, ``ShakerDoor``, ``DrawerFront``,
  ``DrawerBox``, ``FaceFrame``;
- furniture (:mod:`furniture`): ``Desk``, ``DiningTable``, ``DiningChair``,
  ``BedFrame`` (standard mattress sizes);
- fitted runs (:mod:`fitted`): ``FittedRun`` (a desk / storage / media wall
  of carcasses with a continuous top), ``FittedUnit``, ``UpperUnit``;
- timber framing and curved work (:mod:`timber`): ``Framework``, ``Timber``,
  ``Face``: members drawn as outlines at any angle, joints that cut both
  members and mate them, draw-bored pegs, scarfs, curved braces, cut list;
- hardware systems (:mod:`systems`): the hinge and runner data a carcass is
  bored for, registered by vendor catalogs; kitchens (:mod:`kitchen`):
  ``Kitchen`` (L-shaped or straight) with fit checks, cut list and BOM;
  fit-check reports (:mod:`report`).

Data tables with their sources live in :mod:`standards`.
"""

from .beam import DOWEL_SIZES, Beam, Dowel
from .board import Board
from .stock import LUMBER_SIZES, SHEET_SIZES, SHEET_THICKNESS, Lumber, Panel
from .cutlist import (
    BandingLine,
    CutListError,
    CutListRow,
    Placement,
    SheetLayout,
    StockBoard,
    cut_list,
    edge_banding_bom,
    format_cut_list,
    format_sheets,
    hardware_bom,
    nest_sheets,
    optimize_lengths,
    stock_pieces,
)
from .cuts import CUT_MARGIN, offset_pocket_cut, pocket_cut, shoulder_cuts
from .fastened import (
    POCKET_SCREW_LENGTHS,
    pocket_screw,
    pocket_screw_length,
    screwed_overlap,
)
from .interfaces import (
    BoxCorner,
    Butt,
    ClosureError,
    Dado,
    DovetailCorner,
    Interface,
    JoineryError,
    Joinery,
    JointCollisionError,
    MiterCorner,
    MortiseTenon,
    PlacementError,
    SiteConflictError,
)
from .sites import EndSite, FaceSite
from .specs import ButtSpec, DadoSpec, DovetailSpec, FingerSpec, MiterSpec, TenonSpec
from .site_joints import (
    joinery_box_corner,
    joinery_dado,
    joinery_miter,
    joinery_mortise_and_tenon,
)
from .projects import Bookshelf, FingerJointBox, PictureFrame, TableFrame
from .hardware import (
    BallBearingSlide,
    ConfirmatScrew,
    CupHinge,
    HardwareError,
    HingePlate,
    MinifixBolt,
    MinifixHousing,
    ShelfPin,
    UndermountSlide,
    hinge_overlay,
    plate_setback,
    slide_clearance,
)
from .doors import (
    DoorError,
    DrawerBox,
    DrawerFront,
    FaceFrame,
    ShakerDoor,
    SlabDoor,
    door_size,
    hinge_count,
    hinge_positions,
)
from .carcass import Carcass, CarcassError, line_bore, system32_rows
from .fitted import FittedRun, FittedRunError, FittedUnit, UpperUnit
from .furniture import (
    BaseCabinet,
    BedFrame,
    Bookcase,
    Desk,
    DiningChair,
    DiningTable,
    FurnitureError,
    TallCabinet,
    WallCabinet,
)
from .timber import (
    Face,
    Framework,
    JointSeat,
    JointShoulder,
    Peg,
    PegHole,
    PegShank,
    Timber,
)
from . import standards
from .joints import (
    box_joint,
    butt_joint,
    cross_lap,
    dado_joint,
    doweled_butt,
    edge_joint,
    end_lap,
    mitered_butt,
    mortise_and_tenon,
    rabbet_joint,
    sliding_dovetail,
    through_dovetail,
    tongue_and_groove,
)

__all__ = [
    "FittedRun",
    "FittedRunError",
    "FittedUnit",
    "UpperUnit",
    "Beam",
    "Board",
    "Dowel",
    "DOWEL_SIZES",
    "Lumber",
    "LUMBER_SIZES",
    "Panel",
    "SHEET_SIZES",
    "SHEET_THICKNESS",
    "screwed_overlap",
    "pocket_screw",
    "pocket_screw_length",
    "POCKET_SCREW_LENGTHS",
    # projects
    "Bookshelf",
    "FingerJointBox",
    "PictureFrame",
    "TableFrame",
    # cabinetry + hardware
    "BallBearingSlide",
    "BaseCabinet",
    "BedFrame",
    "Bookcase",
    "Butt",
    "ButtSpec",
    "Carcass",
    "CarcassError",
    "ConfirmatScrew",
    "CupHinge",
    "Desk",
    "DiningChair",
    "DiningTable",
    "DoorError",
    "DovetailCorner",
    "DovetailSpec",
    "DrawerBox",
    "DrawerFront",
    "FaceFrame",
    "FurnitureError",
    "HardwareError",
    "HingePlate",
    "MinifixBolt",
    "MinifixHousing",
    "ShakerDoor",
    "ShelfPin",
    "SlabDoor",
    "TallCabinet",
    "UndermountSlide",
    "WallCabinet",
    "door_size",
    "hinge_count",
    "hinge_overlay",
    "hinge_positions",
    "line_bore",
    "plate_setback",
    "slide_clearance",
    "standards",
    "system32_rows",
    # timber framing
    "Face",
    "Framework",
    "JointSeat",
    "JointShoulder",
    "Peg",
    "PegHole",
    "PegShank",
    "Timber",
    # cut list / stock optimisation
    "BandingLine",
    "Placement",
    "SheetLayout",
    "edge_banding_bom",
    "format_sheets",
    "hardware_bom",
    "nest_sheets",
    "CutListError",
    "CutListRow",
    "StockBoard",
    "cut_list",
    "format_cut_list",
    "optimize_lengths",
    "stock_pieces",
    # shared cut helpers
    "CUT_MARGIN",
    "offset_pocket_cut",
    "pocket_cut",
    "shoulder_cuts",
    # precise interfaces API
    "BoxCorner",
    "ClosureError",
    "Dado",
    "DadoSpec",
    "EndSite",
    "FaceSite",
    "FingerSpec",
    "Interface",
    "Joinery",
    "JoineryError",
    "JointCollisionError",
    "MiterCorner",
    "MiterSpec",
    "MortiseTenon",
    "PlacementError",
    "SiteConflictError",
    "TenonSpec",
    "joinery_box_corner",
    "joinery_dado",
    "joinery_miter",
    "joinery_mortise_and_tenon",
    # legacy one-liners
    "box_joint",
    "butt_joint",
    "cross_lap",
    "dado_joint",
    "doweled_butt",
    "edge_joint",
    "end_lap",
    "mitered_butt",
    "mortise_and_tenon",
    "rabbet_joint",
    "sliding_dovetail",
    "through_dovetail",
    "tongue_and_groove",
]

# Library metadata read by ``python -m cadbuildr.foundation.library manifest``.
LIBRARY_ID = "woodworking"
LIBRARY_NAME = "CADbuildr woodworking"
LIBRARY_TAB = "Woodworking"

# Ribbon layout: what a woodworker reaches for, in build order.
TOOLBAR = {
    "tab": "Woodworking",
    "sections": [
        {
            "id": "stock",
            "label": "Stock",
            "items": ["Beam", "Board", "Lumber", "Panel", "Dowel"],
        },
        {
            "id": "joinery",
            "label": "Joinery",
            "items": [
                "joinery_mortise_and_tenon",
                "joinery_dado",
                "joinery_box_corner",
                "joinery_miter",
            ],
        },
        {
            "id": "quick-joints",
            "label": "Quick joints",
            "items": [
                "mortise_and_tenon",
                "dado_joint",
                "rabbet_joint",
                "cross_lap",
                "end_lap",
                "butt_joint",
                "doweled_butt",
                "mitered_butt",
                "box_joint",
                "through_dovetail",
                "sliding_dovetail",
                "edge_joint",
                "tongue_and_groove",
            ],
        },
        {
            "id": "fastening",
            "label": "Fastening",
            "items": ["screwed_overlap", "pocket_screw"],
        },
        {
            "id": "projects",
            "label": "Projects",
            "items": ["TableFrame", "Bookshelf", "PictureFrame", "FingerJointBox"],
        },
        {
            "id": "cabinetry",
            "label": "Cabinetry",
            "items": [
                "Carcass",
                "BaseCabinet",
                "WallCabinet",
                "TallCabinet",
                "Bookcase",
            ],
        },
        {
            "id": "doors-drawers",
            "label": "Doors & drawers",
            "items": [
                "SlabDoor",
                "ShakerDoor",
                "DrawerFront",
                "DrawerBox",
                "FaceFrame",
            ],
        },
        {
            "id": "hardware",
            "label": "Hardware",
            "items": [
                "CupHinge",
                "HingePlate",
                "BallBearingSlide",
                "UndermountSlide",
                "ConfirmatScrew",
                "MinifixHousing",
                "MinifixBolt",
                "ShelfPin",
            ],
        },
        {
            "id": "furniture",
            "label": "Furniture",
            "items": ["Desk", "DiningTable", "DiningChair", "BedFrame"],
        },
    ],
}
