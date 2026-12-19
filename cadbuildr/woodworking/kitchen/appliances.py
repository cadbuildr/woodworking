"""Appliances as the niches and cut-outs they need, plus simple stand-in bodies.

An :class:`ApplianceSpec` is what a kitchen plan needs from an appliance:
the niche it fits (width / height ranges, minimum depth), the worktop
cut-out it needs, its ventilation and the gaps it asks of its neighbours.
The generic specs (:data:`GENERIC_APPLIANCES`) come from
:mod:`.standards`; an appliance vendor catalog provides real models with
their installation drawings' numbers.

The bodies are envelopes (boxes, a glass slab, a bowl), coloured, with no
vendor geometry: enough to see the kitchen and to collide-check it.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping, Optional, Tuple

from cadbuildr.foundation import (
    Extrusion,
    Part,
    Point,
    Rectangle,
    Sketch,
    anchor_plane,
    make_anchor,
)

from . import standards as S

STEEL = "#c9ccd1"
GLASS = "#1d1f22"
WHITE = "#f2f2f0"


@dataclass(frozen=True)
class ApplianceSpec:
    """What an appliance needs from the kitchen (all mm).

    Attributes:
        kind: ``fridge`` / ``dishwasher`` / ``hob`` / ``sink`` / ``oven``.
        name: model or generic name.
        body: (width, depth, height) of the appliance envelope.
        niche_width / niche_height: allowed niche (min, max), or None.
        niche_depth_min: minimum niche depth.
        cutout: worktop cut-out (width across the run, depth front-back),
            or None.
        cutout_front: cut-out front edge behind the worktop front edge.
        min_side_clearance: free space each side to a tall unit / wall.
        integrated: takes a kitchen front (fridge, dishwasher).
        vent_cm2: ventilation cross-section the housing must keep open.
        bom: BOM line of the model (vendor catalog), else generic.
        sources: where the numbers come from.
    """

    kind: str
    name: str
    body: Tuple[float, float, float]
    niche_width: Optional[Tuple[float, float]] = None
    niche_height: Optional[Tuple[float, float]] = None
    niche_depth_min: Optional[float] = None
    cutout: Optional[Tuple[float, float]] = None
    cutout_front: float = 50.0
    min_side_clearance: float = 0.0
    integrated: bool = False
    vent_cm2: Optional[float] = None
    bom: Optional[Mapping[str, Any]] = None
    sources: Tuple[str, ...] = ()
    notes: Mapping[str, str] = field(default_factory=dict)

    def fits_niche(self, width: float, height: Optional[float], depth: float) -> list:
        """Problems (strings) fitting this appliance into a niche."""
        out = []
        if self.niche_width:
            lo, hi = self.niche_width
            if not lo <= width <= hi:
                out.append(f"niche width {width:g} not in {lo:g}…{hi:g}")
        if self.niche_height and height is not None:
            lo, hi = self.niche_height
            if not lo <= height <= hi:
                out.append(f"niche height {height:g} not in {lo:g}…{hi:g}")
        if self.niche_depth_min and depth < self.niche_depth_min:
            out.append(f"niche depth {depth:g} < {self.niche_depth_min:g}")
        return out

    def bom_line(self) -> Mapping[str, Any]:
        if self.bom:
            return self.bom
        return {
            "part_number": f"generic-{self.kind}",
            "designation": self.name,
            "category": "Appliances",
            "procurement": "buy",
        }


def _generic(kind: str, name: str, **kw: Any) -> ApplianceSpec:
    return ApplianceSpec(kind=kind, name=name, **kw)


#: Generic appliances from the niche / cut-out standards (:mod:`.standards`).
GENERIC_APPLIANCES = {
    "fridge": _generic(
        "fridge",
        "Integrated fridge-freezer, 1780 niche (generic)",
        body=S.FRIDGE_1780["body"],
        niche_width=S.FRIDGE_1780["niche_width"],
        niche_height=S.FRIDGE_1780["niche_height"],
        niche_depth_min=S.FRIDGE_1780["niche_depth_min"],
        integrated=True,
        vent_cm2=S.FRIDGE_1780["vent_cm2"],
        sources=(S.FRIDGE_1780["source"],),
    ),
    "dishwasher": _generic(
        "dishwasher",
        "Fully integrated dishwasher 60 cm (generic)",
        body=S.DISHWASHER_60["body"],
        niche_width=S.DISHWASHER_60["niche_width"],
        niche_height=S.DISHWASHER_60["niche_height"],
        niche_depth_min=S.DISHWASHER_60["niche_depth_min"],
        integrated=True,
        sources=(S.DISHWASHER_60["source"],),
    ),
    "hob": _generic(
        "hob",
        "Induction hob 60 cm (generic)",
        body=S.HOB_60["body"],
        cutout=S.HOB_60["cutout"],
        cutout_front=S.HOB_60["cutout_front"],
        min_side_clearance=S.HOB_60["side_clearance"],
        sources=(S.HOB_60["source"],),
    ),
    "sink": _generic(
        "sink",
        "Inset single-bowl sink for an 800 base (generic)",
        body=S.SINK_800["body"],
        cutout=S.SINK_800["cutout"],
        cutout_front=S.SINK_800["cutout_front"],
        sources=(S.SINK_800["source"],),
    ),
    "oven": _generic(
        "oven",
        "Built-in oven 60 cm (generic)",
        body=S.OVEN_60["body"],
        niche_width=S.OVEN_60["niche_width"],
        niche_height=S.OVEN_60["niche_height"],
        niche_depth_min=S.OVEN_60["niche_depth_min"],
        sources=(S.OVEN_60["source"],),
    ),
}


def _box(p: Part, lo, hi, name: str, cut: bool = False) -> None:
    (x0, y0, z0), (x1, y1, z1) = lo, hi
    idx = len(getattr(p, "anchors", None) or [])
    a = p.add_anchor(make_anchor(f"{name}_{idx}", (0.0, 0.0, z0)))
    s = Sketch(anchor_plane(a))
    rect = Rectangle.from_center_and_sides(
        Point(s, (x0 + x1) / 2.0, (y0 + y1) / 2.0), x1 - x0, y1 - y0
    )
    p.add_operation(Extrusion(rect, z1 - z0, 0.0, cut=cut))


class ApplianceBody(Part):
    """Envelope of an appliance in its niche.

    Local frame: origin at the front-left-bottom corner of the body, +X
    along the run (width), +Y into the niche (depth), +Z up.
    """

    def __init__(self, spec: ApplianceSpec):
        super().__init__()
        self.spec = spec
        w, d, h = spec.body
        if spec.kind == "hob":
            # glass top 6 mm proud of the worktop, the body below it
            cw, cd = spec.cutout or (w - 30.0, d - 30.0)
            _box(self, (0.0, 0.0, 0.0), (w, d, 6.0), "glass")
            _box(
                self,
                ((w - cw) / 2 + 5, (d - cd) / 2 + 5, -(h - 6.0)),
                ((w + cw) / 2 - 5, (d + cd) / 2 - 5, 0.0),
                "body",
            )
            self.paint(GLASS)
        elif spec.kind == "sink":
            cw, cd = spec.cutout or (w - 30.0, d - 30.0)
            _box(self, (0.0, 0.0, 0.0), (w, d, 1.5), "rim")
            _box(
                self,
                ((w - cw) / 2 + 10, (d - cd) / 2 + 10, -(h - 1.5)),
                ((w + cw) / 2 - 10, (d + cd) / 2 - 10, 1.5),
                "bowl",
            )
            _box(
                self,
                ((w - cw) / 2 + 11, (d - cd) / 2 + 11, -(h - 2.5)),
                ((w + cw) / 2 - 11, (d + cd) / 2 - 11, 2.0),
                "basin",
                cut=True,
            )
            self.paint(STEEL)
        else:
            _box(self, (0.0, 0.0, 0.0), (w, d, h), "body")
            self.paint(WHITE if spec.integrated else STEEL)
        self.add_anchor(make_anchor("origin", (0.0, 0.0, 0.0)))


__all__ = ["ApplianceBody", "ApplianceSpec", "GENERIC_APPLIANCES"]
