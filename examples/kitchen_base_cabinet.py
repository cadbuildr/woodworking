"""EU 800 mm kitchen base cabinet with two doors on a plinth.

Carcass, shelves, toe kick and two overlay doors on hinges come from
woodworking's BaseCabinet; the cut list prints the boards to saw.

BaseCabinet's doors face +X (depth runs along X, width along Y). The scene
grounds it turned DOORS_TO_FRONT about Z so the doors face -Y, the viewer's
"front" side: the front and iso presets then show the doors, not the back.

Run: python kitchen_base_cabinet.py  (or Play in the CADbuildr Prototype)
"""

from cadbuildr.foundation import Assembly, show
from cadbuildr.woodworking import BaseCabinet, cut_list, format_cut_list

DOORS_TO_FRONT = -90.0  # deg about Z: the doors' +X normal turns to -Y

cabinet = BaseCabinet(width=800, height=870, depth=560, toe_kick="eu", doors=2)
print(format_cut_list(cut_list(cabinet)))

scene = Assembly()
scene.ground(cabinet, rot_deg=DOORS_TO_FRONT)
show(scene)
