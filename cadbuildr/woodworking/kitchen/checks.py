"""Fit rules of a :class:`~.plan.Kitchen`: each returns foundation issues.

Rules (thresholds in :mod:`.standards`, each with its source):

- ``kitchen.run_length``: each run fits its wall.
- ``kitchen.front_gap``: neighbouring overlay fronts keep the minimum gap
  (gap = 2 × (side thickness − overlay), from the hinge system).
- ``kitchen.corner``: the corner filler clears the other run's fronts and
  handles; run A's blind section covers run B's depth (L-shaped only).
- ``kitchen.niche``: integrated appliances fit their niches.
- ``kitchen.cutout``: worktop cut-outs fit the worktop and the unit below.
- ``kitchen.hob``: landing space each side of the hob, distance to a tall
  unit, nothing low above it.
- ``kitchen.window``: wall units stay clear of windows.
- ``kitchen.service``: the sink is within reach of water and waste.
- ``kitchen.worktop``: each worktop piece fits a stock length.
- ``kitchen.dishwasher``: the dishwasher sits next to the sink unit.
"""

from __future__ import annotations

from cadbuildr.foundation.checks import issue

from . import standards as S


def run_checks(k) -> list:
    out: list = []
    room = k.room
    walls = {"A": room.wall_a, "B": room.wall_b}

    runs = k.runs
    # run lengths
    for run in runs:
        if k.end[run] > walls[run] + 1e-6:
            out.append(
                issue(
                    "error",
                    "kitchen.run_length",
                    f"run {run} ends at {k.end[run]:g} mm, wall {run} is "
                    f"{walls[run]:g} mm",
                    fix="drop or narrow a unit",
                )
            )
        elif walls[run] - k.end[run] > 0:
            left = walls[run] - k.end[run]
            if left > 150:
                out.append(
                    issue(
                        "info",
                        "kitchen.run_length",
                        f"run {run} leaves {left:g} mm free at the wall end",
                    )
                )

    # front gaps from the hinge overlay
    gap = 2.0 * (k.t - k.front_overlay)
    ft = k.sys.front_thickness
    min_gap = k.hinges.min_gap(ft, k.C) if k.hinges.min_gap else None
    basis = f"{k.hinges.name} gap table" if min_gap is not None else "generic minimum"
    if min_gap is None:
        min_gap = S.MIN_FRONT_GAP
    if gap < min_gap - 1e-6:
        out.append(
            issue(
                "error",
                "kitchen.front_gap",
                f"overlay {k.front_overlay:g} mm on {k.t:g} mm sides leaves "
                f"{gap:g} mm between {ft:g} mm fronts (< {min_gap:g}, {basis})",
                fix="lower the cup drilling distance C or use thicker sides",
            )
        )

    # corner
    need = S.HANDLE_PROJECTION + S.MIN_FRONT_GAP
    if not k.straight and k.corner_filler < need:
        out.append(
            issue(
                "error",
                "kitchen.corner",
                f"corner filler {k.corner_filler:g} mm < {need:g} mm: run B's "
                "first front or handle hits run A's fronts when opened",
            )
        )
    blind_unit = k.run_a[0]
    if not k.straight and blind_unit.width - k.blind < 300:
        out.append(
            issue(
                "warning",
                "kitchen.corner",
                f"blind-corner unit {blind_unit.width:g} wide leaves "
                f"{blind_unit.width - k.blind:g} mm of usable door",
            )
        )
    # empty runs
    for run, units in (("A", k.run_a), ("B", k.run_b))[: len(runs)]:
        widths = [u.width for u in units]
        if sum(widths) <= 0:
            out.append(issue("error", "kitchen.run_length", f"run {run} is empty"))

    # appliance niches
    if hasattr(k, "fridge_niche"):
        w, h, d = k.fridge_niche
        spec = next(u.spec() for _, u, *_ in k.carcasses if u.kind == "fridge")
        for p in spec.fits_niche(w, h, d):
            out.append(issue("error", "kitchen.niche", f"fridge: {p}"))
    for run in runs:
        for kind, a, b, u in k.spans[run]:
            if kind == "dishwasher":
                spec = u.spec()
                hh = k.z_worktop
                fix = None
                lo_h, hi_h = spec.niche_height
                if hh > hi_h and k.sys.plinth_range:
                    need = k.sys.plinth_height - (hh - hi_h)
                    lo, hi = k.sys.plinth_range
                    if lo <= need <= hi:
                        fix = (
                            f"set the legs lower: Kitchen(..., plinth_height={need:g})"
                        )
                for p in spec.fits_niche(b - a, hh, k.base_depth):
                    out.append(
                        issue("error", "kitchen.niche", f"dishwasher: {p}", fix=fix)
                    )

    # cut-outs, hob rules, services
    for run in runs:
        spans = [s for s in k.spans[run] if s[0] != "end"]
        for i, (kind, a, b, u) in enumerate(spans):
            if kind not in ("hob", "sink"):
                continue
            spec = u.spec()
            cw, cd = spec.cutout
            inner = (b - a) - 2 * k.t
            if cw > inner:
                out.append(
                    issue(
                        "error",
                        "kitchen.cutout",
                        f"{kind} cut-out {cw:g} wide > unit inside {inner:g}",
                    )
                )
            if spec.cutout_front + cd > k.worktop.depth - S.CUTOUT_BACK_MIN:
                out.append(
                    issue(
                        "error",
                        "kitchen.cutout",
                        f"{kind} cut-out leaves < {S.CUTOUT_BACK_MIN:g} mm "
                        "of worktop behind it",
                    )
                )
            if kind == "hob":
                mid = (a + b) / 2.0
                left = mid - cw / 2.0 - k.worktop_parts[run][1]
                right = k.worktop_parts[run][2] - (mid + cw / 2.0)
                for side, room_mm in (("left", left), ("right", right)):
                    if room_mm < S.HOB_LANDING_MIN:
                        out.append(
                            issue(
                                "warning",
                                "kitchen.hob",
                                f"{room_mm:g} mm of worktop {side} of the hob "
                                f"(< {S.HOB_LANDING_MIN:g} landing)",
                            )
                        )
                for kk, aa, bb, uu in spans:
                    if kk == "fridge":
                        dist = min(abs(aa - (mid + cw / 2)), abs((mid - cw / 2) - bb))
                        if dist < S.HOB_TO_TALL_MIN:
                            out.append(
                                issue(
                                    "error",
                                    "kitchen.hob",
                                    f"hob cut-out {dist:g} mm from the tall unit "
                                    f"(< {S.HOB_TO_TALL_MIN:g})",
                                )
                            )
                for wu in k.wall_units[run]:
                    if wu.start < mid + cw / 2 and wu.start + wu.width > mid - cw / 2:
                        clear = k.wall_unit_gap
                        if clear < S.HOB_WALL_UNIT_CLEARANCE:
                            out.append(
                                issue(
                                    "error",
                                    "kitchen.hob",
                                    f"wall unit {clear:g} mm above the hob "
                                    f"(< {S.HOB_WALL_UNIT_CLEARANCE:g}): use a hood",
                                )
                            )
            if kind == "sink":
                mid = (a + b) / 2.0
                for svc_kind in ("water", "waste"):
                    pts = [
                        s for s in room.services if s.kind == svc_kind and s.wall == run
                    ]
                    if not pts:
                        out.append(
                            issue(
                                "warning",
                                "kitchen.service",
                                f"no {svc_kind} point on wall {run} for the sink",
                            )
                        )
                        continue
                    d = min(abs(p.at - mid) for p in pts)
                    if d > S.SINK_SERVICE_REACH:
                        out.append(
                            issue(
                                "warning",
                                "kitchen.service",
                                f"sink centre {d:g} mm from the {svc_kind} point "
                                f"(> {S.SINK_SERVICE_REACH:g})",
                            )
                        )
                nb = [spans[j][0] for j in (i - 1, i + 1) if 0 <= j < len(spans)]
                if any(s[0] == "dishwasher" for s in spans) and "dishwasher" not in nb:
                    out.append(
                        issue(
                            "warning",
                            "kitchen.dishwasher",
                            "dishwasher is not next to the sink unit",
                        )
                    )

    # windows vs wall units
    for run, wins in (("A", room.windows_a), ("B", room.windows_b)):
        for wu in k.wall_units[run]:
            for o in wins:
                if wu.start < o.start + o.width and wu.start + wu.width > o.start:
                    out.append(
                        issue(
                            "error",
                            "kitchen.window",
                            f"wall unit at {wu.start:g} on wall {run} covers the "
                            f"window {o.start:g}…{o.start + o.width:g}",
                        )
                    )
        for o in wins:
            if o.sill < k.z_top:
                out.append(
                    issue(
                        "error",
                        "kitchen.window",
                        f"window sill {o.sill:g} below the worktop top {k.z_top:g}",
                    )
                )

    # worktop stock lengths
    for run, (top, s0, s1) in k.worktop_parts.items():
        if s1 - s0 > k.worktop.max_length:
            out.append(
                issue(
                    "warning",
                    "kitchen.worktop",
                    f"worktop {run} is {s1 - s0:g} mm: longer than "
                    f"{k.worktop.max_length:g} stock, needs a joint",
                )
            )
    return out
