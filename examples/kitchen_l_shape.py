"""An L-shaped kitchen on the generic EU frameless grid (shop-made carcasses).

Wall A 3600 mm, wall B 2800 mm with a window, water and waste on wall B.
Run A: blind corner, drawers, hob over drawers, drawers, 300 base, tall
fridge housing; run B: dishwasher, 80 cm sink base, drawers. Prints the fit
checks, the cut list and the BOM.
"""

from cadbuildr.foundation import show
from cadbuildr.woodworking.kitchen import (
    Kitchen,
    Opening,
    Room,
    Service,
    Unit,
    WallUnit,
    bom_markdown,
    cut_list_csv,
)

room = Room(
    wall_a=3600,
    wall_b=2800,
    ceiling=2500,
    windows_b=[Opening(1150, 1000, 1050, 1100)],
    services=[Service("water", "B", 1650), Service("waste", "B", 1650)],
)
kitchen = Kitchen(
    room,
    [Unit("blind-corner", 1000), Unit("drawers", 600), Unit("hob", 600),
     Unit("drawers", 400), Unit("base", 300), Unit("fridge", 600)],
    [Unit("dishwasher", 600), Unit("sink", 800, doors=2), Unit("drawers", 600)],
    wall_a=[WallUnit(1000, 600), WallUnit(2200, 400), WallUnit(2600, 300)],
    wall_b=[WallUnit(2200, 600)],
)  # fmt: skip

if __name__ == "__main__":
    for c in kitchen.fit_checks():
        print(f"{c['severity']:8s} {c['code']}: {c['message']}")
    print(cut_list_csv(kitchen.cut_list()))
    print(bom_markdown(kitchen.bom()))

show(kitchen)
