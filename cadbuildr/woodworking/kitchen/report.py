"""The kitchen fit checks as a report (Markdown or one HTML page)."""

from __future__ import annotations

from ..report import checks_html, checks_markdown

#: Every rule ``Kitchen.fit_checks()`` runs, with what it checks.
KITCHEN_RULES = {
    "kitchen.run_length": "Each run fits its wall and is not empty",
    "kitchen.front_gap": "Gap between fronts against the hinge's gap table",
    "kitchen.corner": "Corner filler lets doors and drawers clear the handles (L-shaped)",
    "kitchen.niche": "Appliance niches inside the maker's installation sizes",
    "kitchen.dishwasher": "Dishwasher next to the sink",
    "kitchen.worktop": "Worktop runs against stock length",
    "kitchen.cutout": "Hob and sink cut-outs fit the unit and leave worktop behind them",
    "kitchen.hob": "Hob landing space, distance to a tall unit, wall units above it",
    "kitchen.window": "Wall units clear of the window; sill above the worktop",
    "kitchen.service": "Sink within reach of the water and waste points",
}


def _subtitle(k) -> str:
    room = k.room
    if k.straight:
        walls = f"Wall {room.wall_a:g} mm; the run ends at {k.end['A']:g} mm."
    else:
        walls = (
            f"Wall A {room.wall_a:g} mm, wall B {room.wall_b:g} mm. Run A ends at "
            f"{k.end['A']:g} mm, run B at {k.end['B']:g} mm."
        )
    return (
        f"{walls} Cabinets: {k.sys.name}; hinges: {k.hinges.name}; "
        f"runners: {k.runners.name}."
    )


def fit_checks_html(k, checks: list, title: str) -> str:
    """``k.fit_checks()`` as one self-contained HTML page."""
    return checks_html(checks, title, _subtitle(k), KITCHEN_RULES)


def fit_checks_markdown(k, checks: list, title: str) -> str:
    """``k.fit_checks()`` as a Markdown page."""
    return checks_markdown(checks, title, KITCHEN_RULES, _subtitle(k))


__all__ = ["KITCHEN_RULES", "fit_checks_html", "fit_checks_markdown"]
