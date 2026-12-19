"""Fit-check reports: the findings of ``fit_checks()`` (foundation
``issue`` records: ``severity``, ``code``, ``message``, ``fix``) as a
Markdown table or one self-contained HTML page (inline CSS, no scripts, no
external fetches) for a project page.

``rules`` maps each rule code a builder runs to what it checks, so the
report also lists the rules that found nothing::

    from cadbuildr.woodworking.report import checks_html, checks_markdown
    from cadbuildr.woodworking.kitchen import KITCHEN_RULES
    html = checks_html(k.fit_checks(), "Kitchen fit checks", rules=KITCHEN_RULES)
"""

from __future__ import annotations

from html import escape
from typing import Iterable, Mapping, Optional

#: Severity colours (CADbuildr brand: martian red, logo orange, logo gray).
SEVERITY_COLOR = {"error": "#9C340A", "warning": "#E87724", "info": "#40494B"}
_TEXT = "#1f2937"

_CSS = f"""
body {{ font-family: Figtree, system-ui, -apple-system, Segoe UI, sans-serif;
  color: {_TEXT}; margin: 24px; line-height: 1.45; }}
h1, h2 {{ font-family: Cabin, system-ui, sans-serif; font-weight: 500; }}
h1 {{ margin: 0 0 4px; font-size: 22px; }}
h2 {{ font-size: 17px; margin: 28px 0 8px; }}
.sub {{ color: {SEVERITY_COLOR['info']}; margin: 0 0 20px; }}
.tiles {{ display: flex; gap: 12px; flex-wrap: wrap; }}
.tile {{ border: 1px solid #d1d5db; border-radius: 10px; padding: 10px 16px;
  min-width: 110px; }}
.tile b {{ display: block; font-size: 26px; }}
table {{ border-collapse: collapse; width: 100%; font-size: 14px; }}
th, td {{ text-align: left; padding: 7px 10px; border-bottom: 1px solid #e5e7eb;
  vertical-align: top; }}
th {{ color: {SEVERITY_COLOR['info']}; font-weight: 600; }}
code {{ font-size: 12.5px; color: {SEVERITY_COLOR['info']}; }}
.sev {{ display: inline-block; padding: 1px 8px; border-radius: 999px;
  color: #fff; font-size: 12px; font-weight: 600; }}
.ok {{ color: {SEVERITY_COLOR['info']}; }}
"""


def _badge(sev: str) -> str:
    color = SEVERITY_COLOR.get(sev, _TEXT)
    return f'<span class="sev" style="background:{color}">{escape(sev)}</span>'


def _count(checks: Iterable[Mapping]) -> dict:
    checks = list(checks)
    return {s: sum(c["severity"] == s for c in checks) for s in SEVERITY_COLOR}


def checks_markdown(
    checks: list,
    title: str,
    rules: Optional[Mapping[str, str]] = None,
    intro: str = "",
) -> str:
    """The findings as a Markdown page: a count line, the findings table
    and, with ``rules``, the rules checked and their result."""
    n = _count(checks)
    lines = [f"# {title}", ""]
    if intro:
        lines += [intro, ""]
    lines += [
        f"{n['error']} error(s), {n['warning']} warning(s), {n['info']} note(s).",
        "",
        "| Severity | Rule | Finding | Fix |",
        "|---|---|---|---|",
    ]
    lines += [
        f"| {c['severity']} | `{c['code']}` | {c['message']} | {c.get('fix') or ''} |"
        for c in checks
    ]
    if rules:
        found: dict = {}
        for c in checks:
            found.setdefault(c["code"], []).append(c["severity"])
        lines += ["", "| Rule | What it checks | Result |", "|---|---|---|"]
        lines += [
            f"| `{code}` | {what} | {', '.join(found.get(code, [])) or 'no finding'} |"
            for code, what in rules.items()
        ]
    return "\n".join(lines) + "\n"


def checks_html(
    checks: list,
    title: str,
    subtitle: str = "",
    rules: Optional[Mapping[str, str]] = None,
) -> str:
    """The findings as one self-contained HTML page: severity tiles, the
    findings table and, with ``rules``, every rule with its result."""
    n = _count(checks)
    tiles = "".join(
        f'<div class="tile"><b style="color:{SEVERITY_COLOR[s]}">{k}</b>{s}s</div>'
        for s, k in n.items()
    )
    rows = "".join(
        f"<tr><td>{_badge(c['severity'])}</td><td><code>{escape(c['code'])}</code></td>"
        f"<td>{escape(c['message'])}</td><td>{escape(c.get('fix') or '')}</td></tr>"
        for c in checks
    ) or '<tr><td colspan="4" class="ok">No findings.</td></tr>'
    rules_html = ""
    if rules:
        found: dict = {}
        for c in checks:
            found.setdefault(c["code"], []).append(c["severity"])
        body = "".join(
            f"<tr><td><code>{escape(code)}</code></td><td>{escape(what)}</td><td>"
            + (
                " ".join(_badge(s) for s in found[code])
                if code in found
                else '<span class="ok">no finding</span>'
            )
            + "</td></tr>"
            for code, what in rules.items()
        )
        rules_html = (
            "<h2>Rules checked</h2><table><tr><th>Rule</th><th>What it checks</th>"
            f"<th>Result</th></tr>{body}</table>"
        )
    sub = f'<p class="sub">{escape(subtitle)}</p>' if subtitle else ""
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)}</title><style>{_CSS}</style></head>
<body>
<h1>{escape(title)}</h1>
{sub}
<div class="tiles">{tiles}</div>
<h2>Findings</h2>
<table><tr><th>Severity</th><th>Rule</th><th>Finding</th><th>Fix</th></tr>{rows}</table>
{rules_html}
</body></html>
"""


__all__ = ["SEVERITY_COLOR", "checks_html", "checks_markdown"]
