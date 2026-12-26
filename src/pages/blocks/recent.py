#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
# recent.py
# StatTracker - the block "Added lately" of the stats page: one row per character with what it gained between an older scan and the newest one
# (stat_derive.recent): the date of the older scan and the play time between the two, the levels, and per count the growth and the value per
# hour. A value that cannot be calculated shows a dash and the reason. The numbers come from the payload ("recent"); this block only writes
# them. Static: it does not change with the characters ticked above. Left out (empty text) without the field. Needs markup and numfmt.

from pages.blocks.markup import duration, esc, fmt, label, ui
from rules import numfmt

DASH = "–"


def _num(text, small="") -> str:
    return f'<td class="num">{esc(text)}' + (f'<span class="small">{esc(small)}</span>' if small else "") + "</td>"


def _value(payload, role, result) -> str:
    """The growth of one count with the value per hour below; a dash and the reason without one."""
    if not result or "delta" not in result:
        return _num(DASH, (result or {}).get("why") or "")
    lang = payload.get("lang") or "en"
    delta = numfmt.fixed(result["delta"], 2 if role["unit"] == "gold" else 0, lang)
    sign = "+" if result["delta"] > 0 else ""
    return _num(sign + delta, fmt(ui(payload, "recent_per_hour"), n=numfmt.rate(result["rate"], lang)))


def _row(payload, roles, char, entry) -> str:
    name = f"<td>{esc(label(char))}</td>"
    if not entry or "since" not in entry:
        return f'<tr>{name}{_num(DASH, (entry or {}).get("why") or "")}' + _num(DASH) * (len(roles) + 1) + "</tr>"
    levels = entry.get("levels")
    gained = DASH if levels is None else ("+" if levels > 0 else "") + numfmt.fixed(levels, 0, payload.get("lang") or "en")
    since = _num(entry["since"][:16], fmt(ui(payload, "recent_played"), time=duration(payload, entry["seconds"])))
    values = "".join(_value(payload, role, (entry.get("roles") or {}).get(role["role"])) for role in roles)
    return f"<tr>{name}{since}{_num(gained)}{values}</tr>"


def render(payload, view=None, slot=None, **_) -> str:
    """The block as HTML, or "" without the field. Reads the payload only."""
    data = payload.get("recent") or {}
    chars = payload.get("chars") or []
    by_char = data.get("chars") or {}
    roles = data.get("roles") or []
    if not chars or not by_char or not roles:
        return ""
    columns = [ui(payload, "recent_col_since"), ui(payload, "recent_col_levels")] + [role["label"] for role in roles]
    head = f'<th>{esc(ui(payload, "recent_col_char"))}</th>' + "".join(f'<th class="num">{esc(text)}</th>' for text in columns)
    rows = "".join(_row(payload, roles, char, by_char.get(char["key"])) for char in chars)
    return (
        '<details class="rates" id="recent">\n'
        f'  <summary id="recentTitle">{esc(ui(payload, "recent_title"))}</summary>\n'
        f'  <div class="rwrap"><table id="rct"><thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table></div>\n'
        f'  <div class="note" id="recentNote">{esc(fmt(ui(payload, "recent_note"), minutes=data.get("minutes")))}</div>\n'
        '</details>')
