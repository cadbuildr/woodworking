"""Kitchens: plan a room on a cabinet system, drill it for real hardware,
check the fit, and list what to cut and what to buy.

- :mod:`.standards`: EU / US size grids, worktops, appliance niches and
  clearances, each value with its source;
- :mod:`.cabinets`: cabinet systems (size grid + articles), the generic
  EU frameless grid, and the registry vendor packages add to;
- :mod:`.appliances`: niche / cut-out specs and stand-in bodies;
- :mod:`.plan`: :class:`Kitchen` (an L-shaped or straight kitchen from a
  :class:`Room` and :class:`Unit` lists);
- :mod:`.checks`: the fit rules; :mod:`.outputs`: cut list and BOM;
  :mod:`.report`: the fit checks as a Markdown or HTML report.

Hinges and runners come from :mod:`cadbuildr.woodworking.systems`, so a
vendor catalog (``cadbuildr-vendor-blum``) decides how the doors and sides
are bored and which SKUs go on the BOM::

    from cadbuildr.woodworking.kitchen import Kitchen, Room, Unit
    k = Kitchen(room, run_a, run_b, cabinets="ikea-metod",
                hinges="blum-clip-top-blumotion-110", runners="blum-tandem-550h")
    k.fit_checks(); k.cut_list(); k.bom()
"""

from . import standards
from .appliances import GENERIC_APPLIANCES, ApplianceBody, ApplianceSpec
from .cabinets import (
    ARTICLE_KINDS,
    EU_FRAMELESS,
    CabinetSystem,
    CabinetSystemError,
    cabinet_system,
    cabinet_systems,
    register_cabinet_system,
)
from .outputs import bom_csv, bom_markdown, cut_list_csv, kitchen_bom, kitchen_cut_list
from .report import KITCHEN_RULES, fit_checks_html, fit_checks_markdown
from .plan import (
    UNIT_KINDS,
    Kitchen,
    KitchenError,
    Opening,
    Room,
    Service,
    Unit,
    WallUnit,
    Worktop,
)

__all__ = [
    "ARTICLE_KINDS",
    "ApplianceBody",
    "ApplianceSpec",
    "CabinetSystem",
    "CabinetSystemError",
    "EU_FRAMELESS",
    "GENERIC_APPLIANCES",
    "KITCHEN_RULES",
    "Kitchen",
    "KitchenError",
    "Opening",
    "Room",
    "Service",
    "UNIT_KINDS",
    "Unit",
    "WallUnit",
    "Worktop",
    "bom_csv",
    "bom_markdown",
    "cabinet_system",
    "cabinet_systems",
    "cut_list_csv",
    "fit_checks_html",
    "fit_checks_markdown",
    "kitchen_bom",
    "kitchen_cut_list",
    "register_cabinet_system",
    "standards",
]
