"""The Joinery interfaces as library operations (manifest entries).

Each function adds ONE interface to a :class:`~.interfaces.Joinery` and
returns it; ``joinery.build(ground=...)`` validates the set and places the
parts. Declared with ``@operation`` so the viewer lists them with pick
widgets for the sites (``EndSite`` / ``FaceSite``) and object widgets for
the spec dataclasses — the same API as the ``Joinery`` methods::

    j = Joinery()
    joinery_dado(j, shelf.end("a"), side.face("py").at(300, from_="a"))
    j.build(ground=side)
"""

from __future__ import annotations

from typing import Optional

from cadbuildr.foundation.library import operation

from .interfaces import BoxCorner, Dado, Joinery, MiterCorner, MortiseTenon
from .sites import EndSite, FaceSite
from .specs import DadoSpec, FingerSpec, MiterSpec, TenonSpec

# Sites are frozen dataclasses, which the hint mapper would render as object
# forms; they are picked on the model instead (an end / a point on a face).
_PICK_END = {"widget": {"kind": "existing", "type": "EndSite", "lookup": "pick"}}
_PICK_FACE = {"widget": {"kind": "existing", "type": "FaceSite", "lookup": "pick"}}


@operation(
    category="Joinery/Mortise & tenon",
    name="Mortise and tenon (sites)",
    inputs={"tenon": _PICK_END, "mortise": _PICK_FACE},
)
def joinery_mortise_and_tenon(
    joinery: Joinery,
    tenon: EndSite,
    mortise: FaceSite,
    spec: Optional[TenonSpec] = None,
) -> MortiseTenon:
    """A tenon on a beam end into a mortise on a pinned face site.

    Args:
        joinery: the builder collecting this frame's interfaces.
        tenon: the beam end that carries the tenon (``rail.end("b")``).
        mortise: the face point the mortise is centred on
            (``leg.face("px").at(650, from_="a")``).
        spec: tenon dimensions (default: quarter-section shoulders, 60%
            deep blind tenon).
    """
    return joinery.mortise_and_tenon(tenon, mortise, spec)


@operation(
    category="Joinery/Corners",
    name="Box corner (sites)",
    inputs={"site_a": _PICK_END, "site_b": _PICK_END},
)
def joinery_box_corner(
    joinery: Joinery,
    site_a: EndSite,
    site_b: EndSite,
    spec: Optional[FingerSpec] = None,
) -> BoxCorner:
    """A finger-jointed 90° corner between two board ends.

    Args:
        joinery: the builder collecting this box's interfaces.
        site_a: first board end, with its inside face
            (``a.end("b").inside("ny")``); keeps the outer fingers.
        site_b: second board end, with its inside face.
        spec: finger count and fit.
    """
    return joinery.box_corner(site_a, site_b, spec)


@operation(
    category="Joinery/Corners",
    name="Miter corner (sites)",
    inputs={"site_a": _PICK_END, "site_b": _PICK_END},
)
def joinery_miter(
    joinery: Joinery,
    site_a: EndSite,
    site_b: EndSite,
    spec: Optional[MiterSpec] = None,
) -> MiterCorner:
    """A 45° mitered corner between two beam ends of equal thickness.

    Args:
        joinery: the builder collecting this frame's interfaces.
        site_a: first rail end, with its inside face.
        site_b: second rail end, with its inside face.
        spec: miter fit.
    """
    return joinery.miter(site_a, site_b, spec)


@operation(
    category="Joinery/Housing",
    name="Dado (sites)",
    inputs={"shelf": _PICK_END, "wall": _PICK_FACE},
)
def joinery_dado(
    joinery: Joinery,
    shelf: EndSite,
    wall: FaceSite,
    spec: Optional[DadoSpec] = None,
) -> Dado:
    """A shelf end housed in a slot across a side's face.

    Args:
        joinery: the builder collecting this case's interfaces.
        shelf: the shelf end (``shelf.end("a")``).
        wall: the face point the slot is centred on
            (``side.face("py").at(300, from_="a")``).
        spec: dado depth (default a third of the side) and fit.
    """
    return joinery.dado(shelf, wall, spec)
