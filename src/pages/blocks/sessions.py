#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
# sessions.py
# StatTracker - the block "Sessions" of the stats page: a total row on top and one row per character with the number of play sessions, their average
# and total duration and the newest one (start, duration, net gold). The figures come from the payload ("sessions", worked out by page_payload with
# session_rules); this block only writes them. A character without a session, an unknown time and unknown gold show a dash, never 0. Static: it does
# not change with the characters ticked. Left out (empty text) without sessions. Needs markup and numfmt.

from pages.blocks.markup import esc, fmt, label, ui
from rules import numfmt

DASH = "–"


def _duration(payload, seconds) -> str:
    """Hours and minutes, minutes and seconds, or seconds, in the words of the page."""
    total = int(seconds + 0.5)
    hours, rest = divmod(total, 3600)
    minutes, secs = divmod(rest, 60)
    text = ui(payload, "sessions_hm") if hours else ui(payload, "sessions_ms") if minutes else ui(payload, "sessions_s")
    return fmt(text, h=hours, m=minutes, s=secs)


def _gold(payload, net) -> str:
    """The change of gold in copper with its sign, or a dash when it is unknown."""
    if net is None:
        return DASH
    sign = "+" if net > 0 else "−" if net < 0 else ""
    return sign + fmt(ui(payload, "groups_gold"), n=numfmt.fixed(abs(net) / 10000, 2, payload.get("lang") or "en"))


def _num(text, small="") -> str:
    return f'<td class="num">{esc(text)}' + (f'<span class="small">{esc(small)}</span>' if small else "") + "</td>"


def _figures(payload, entry) -> str:
    """The cells count, average and total; dashes without a session."""
    if not entry:
        return _num(DASH) * 3
    return (_num(numfmt.fixed(entry["count"], 0, payload.get("lang") or "en")) + _num(_duration(payload, entry["avg"]))
            + _num(_duration(payload, entry["seconds"])))


def _last(payload, last) -> str:
    if not last:
        return _num(DASH)
    start = last["start"][:16] if last["start"] else DASH
    return _num(start, f'{_duration(payload, last["seconds"])} · {_gold(payload, last["net"])}')


def render(payload, view=None, slot=None, **_) -> str:
    """The block as HTML, or "" without sessions. Reads the payload only."""
    data = payload.get("sessions") or {}
    chars = payload.get("chars") or []
    by_char = data.get("chars") or {}
    if not chars or not by_char:
        return ""
    columns = (ui(payload, "sessions_col_count"), ui(payload, "sessions_col_avg"), ui(payload, "sessions_col_total"), ui(payload, "sessions_col_last"))
    head = f'<th>{esc(ui(payload, "sessions_col_char"))}</th>' + "".join(f'<th class="num">{esc(text)}</th>' for text in columns)
    rows = [f'<tr class="total"><td>{esc(ui(payload, "sessions_total"))}</td>{_figures(payload, data.get("total"))}{_num(DASH)}</tr>']
    for char in chars:
        entry = by_char.get(char["key"])
        rows.append(f'<tr><td>{esc(label(char))}</td>{_figures(payload, entry)}{_last(payload, (entry or {}).get("last"))}</tr>')
    return (
        '<details class="rates" id="sessions">\n'
        f'  <summary id="sessionsTitle">{esc(ui(payload, "sessions_title"))}</summary>\n'
        f'  <div class="rwrap"><table id="sest"><thead><tr>{head}</tr></thead><tbody>{"".join(rows)}</tbody></table></div>\n'
        f'  <div class="note" id="sessionsNote">{esc(ui(payload, "sessions_note"))}</div>\n'
        '</details>')
