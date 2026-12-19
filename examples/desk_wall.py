"""A fitted desk-and-storage wall: a tall cupboard, two drawer pedestals
round a knee space under one continuous top, open shelving at the end and
two open shelf units above the desk.

    python examples/desk_wall.py
"""

from cadbuildr.foundation import show
from cadbuildr.woodworking import FittedRun, FittedUnit, UpperUnit

run = FittedRun(
    [
        FittedUnit("tall", 600, doors=1, label="cupboard"),
        FittedUnit("drawers", 450, label="pedestal_l"),
        FittedUnit("knee", 1100),
        FittedUnit("drawers", 450, label="pedestal_r"),
        FittedUnit("open", 600, label="shelving"),
    ],
    upper_units=[UpperUnit(1050, 600, 400, doors=0), UpperUnit(1650, 600, 400, doors=0)],
    wall=3400,
)
for c in run.fit_checks():
    print(c["severity"], c["code"], c["message"])
show(run)
