"""Cut list and BOM of a :class:`~.plan.Kitchen`.

The BOM rows are plain dicts so this library does not depend on
``cadbuildr-bom``; the hardware parts also carry their catalog line through
``__bom__`` (:class:`~..hardware.CatalogBom`), so
``cadbuildr.bom.build_bom(kitchen)`` sees the same SKUs.
"""

from __future__ import annotations

import csv
import math
import io
from collections import OrderedDict
from typing import Any, List, Mapping, Optional

from ..cutlist import cut_list as _cut_list


def kitchen_cut_list(k) -> list:
    """Panels to cut: the site-made parts (fillers, blind panel, plinths,
    worktops) and every drawer box; with a ``make`` system also the
    carcasses and the decor fronts."""
    parts: List[Any] = list(k.made)
    if k.sys.procurement == "buy":
        parts += [b for *_, c, _s, _w in k.carcasses for b in c.drawers]
    else:
        parts = (
            [c for *_, c, _s, _w in k.carcasses]
            + [p for *_, p in getattr(k, "decor_fronts", [])]
            + parts
        )
    return _cut_list(parts)


def _line(
    rows: "OrderedDict[str, dict]",
    line: Optional[Mapping[str, Any]],
    fallback: str,
    qty: float = 1.0,
    category: str = "",
) -> None:
    if line:
        pn = str(line.get("part_number"))
        vendors = line.get("vendors") or [{}]
        v = vendors[0]
        extra = line.get("extra") or {}
        row = rows.setdefault(
            pn,
            dict(
                quantity=0.0,
                part_number=pn,
                designation=line.get("designation", pn),
                category=line.get("category") or category,
                procurement=line.get("procurement", "buy"),
                vendor=v.get("vendor", ""),
                url=v.get("url", ""),
                last_verified=extra.get("last_verified", ""),
                catalog=extra.get("catalog_package", ""),
            ),
        )
    else:
        row = rows.setdefault(
            fallback,
            dict(
                quantity=0.0,
                part_number="",
                designation=fallback,
                category=category,
                procurement="buy",
                vendor="",
                url="",
                last_verified="",
                catalog="",
            ),
        )
    row["quantity"] += qty


#: Unit kind -> the carcass article kind a cabinet system sells.
_ARTICLE_KIND = {
    "wall": "wall",
    "fridge": "appliance-high",
    "sink": "sink-base",
    "blind-corner": "corner-base",
}


def carcass_hardware(rows: "OrderedDict[str, dict]", c, fittings: bool = True) -> None:
    """Add one carcass's hinges, mounting plates and runner pairs (each with
    the SKU line of its hardware system) to ``rows``; with ``fittings`` also
    its shelf pins and carcass connectors (a made carcass: a bought frame
    comes with them)."""
    for h in c.hinges:
        _line(
            rows,
            h.catalog_bom,
            f"35 mm cup hinge, {h.overlay} overlay",
            category="Hinges",
        )
    for p in c.plates:
        _line(rows, p.catalog_bom, "hinge mounting plate", category="Hinges")
    slides = list(c.slides)
    for sl in slides[1::2]:  # left/right pairs, billed on the right runner
        _line(
            rows,
            sl.catalog_bom,
            f"drawer runner pair {sl.length:g} mm",
            category="Drawer runners",
        )
    if not fittings:
        return
    if c.pins:
        _line(rows, None, "shelf pin 5 mm", qty=len(c.pins), category="Fittings")
    if c.screws:
        _line(
            rows,
            None,
            "carcass connector (confirmat 7x50)",
            qty=len(c.screws),
            category="Fittings",
        )


def finish_rows(rows: "OrderedDict[str, dict]") -> List[dict]:
    """The BOM rows as a list, whole quantities as ints."""
    out = []
    for r in rows.values():
        q = r["quantity"]
        r["quantity"] = int(q) if float(q).is_integer() else q
        out.append(r)
    return out


def _pieces(length: float, stock: float) -> int:
    """Stock pieces covering ``length`` (1 when the stock length is unknown)."""
    return max(1, math.ceil(length / stock - 1e-9)) if stock > 0 else 1


def kitchen_bom(k) -> List[dict]:
    rows: "OrderedDict[str, dict]" = OrderedDict()
    sys = k.sys
    buy = sys.procurement == "buy"
    for run, u, c, s0, w in k.carcasses:
        kind = _ARTICLE_KIND.get(u.kind, "base")
        if buy:
            _line(
                rows,
                sys.frame_bom(kind, w, c.height),
                f"{kind} carcass {w:g} x {c.height:g}",
                category="Carcasses",
            )
            for d in c.doors:
                _line(
                    rows,
                    sys.front_bom(
                        "door", round(float(d.width)), round(float(d.length))
                    ),
                    f"door {float(d.width):.0f} x {float(d.length):.0f}",
                    category="Fronts",
                )
            for f in c.drawer_fronts:
                _line(
                    rows,
                    sys.front_bom(
                        "drawer", round(float(f.width)), round(float(f.length))
                    ),
                    f"drawer front {float(f.width):.0f} x {float(f.length):.0f}",
                    category="Fronts",
                )
        if kind != "wall" and sys.leg is not None:
            _line(rows, sys.leg, "leg", qty=sys.legs_per_carcass, category="Legs")
        carcass_hardware(rows, c, fittings=not buy)
    if buy:
        for kind, fw, fh, p in getattr(k, "decor_fronts", []):
            _line(
                rows,
                sys.front_bom("door", round(fw), round(fh)),
                f"{kind} decor front {fw:.0f} x {fh:.0f}",
                category="Fronts",
            )
    for run, u, body, s0 in k.appliances:
        spec = u.spec()
        _line(rows, spec.bom_line(), spec.name, category="Appliances")
    if k.worktop.bom:  # stock lengths per run (a longer run is jointed)
        for run, (top, s0, s1) in k.worktop_parts.items():
            _line(
                rows,
                k.worktop.bom,
                "worktop",
                category="Worktops",
                qty=_pieces(s1 - s0, k.worktop.max_length),
            )
    if sys.plinth is not None:
        for run, (board, length) in k.plinth_parts.items():
            _line(
                rows,
                sys.plinth,
                "plinth",
                category="Plinth",
                qty=_pieces(length, sys.plinth_length),
            )
    return finish_rows(rows)


BOM_COLUMNS = (
    "quantity",
    "part_number",
    "designation",
    "category",
    "procurement",
    "vendor",
    "url",
    "last_verified",
    "catalog",
)


def bom_csv(rows: List[dict]) -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=BOM_COLUMNS, extrasaction="ignore")
    w.writeheader()
    for r in rows:
        w.writerow(r)
    return buf.getvalue()


def bom_markdown(rows: List[dict]) -> str:
    lines = [
        "| Qty | Part number | Designation | Vendor | Link |",
        "|---:|---|---|---|---|",
    ]
    for r in rows:
        link = f"[product page]({r['url']})" if r["url"] else ""
        lines.append(
            f"| {r['quantity']} | {r['part_number'] or '—'} | {r['designation']} "
            f"| {r['vendor'] or 'generic'} | {link} |"
        )
    return "\n".join(lines)


def cut_list_csv(rows) -> str:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(
        [
            "item",
            "qty",
            "kind",
            "material",
            "thickness",
            "width",
            "length",
            "edge_banding_mm",
            "names",
        ]
    )
    for r in rows:
        w.writerow(
            [
                r.item,
                r.quantity,
                r.kind,
                r.material,
                r.thickness,
                r.width,
                r.length,
                r.edge_banding,
                " ".join(r.names),
            ]
        )
    return buf.getvalue()


__all__ = [
    "BOM_COLUMNS",
    "bom_csv",
    "bom_markdown",
    "carcass_hardware",
    "cut_list_csv",
    "finish_rows",
    "kitchen_bom",
    "kitchen_cut_list",
]
