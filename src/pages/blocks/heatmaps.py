#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
# heatmaps.py
# StatTracker - the block "When I play" of the stats page: two heatmaps of the play time, one by weekday and hour and one calendar with a square per
# day (a column per week). The seconds come from the payload ("heat", worked out by page_payload with heat_rules); this block only writes them. A
# square has four strengths of --gold, measured against the largest square of its own heatmap; a square without play time stays empty. The time of a
# square is its title (shown when the pointer rests on it). Static: it does not change with the characters ticked. Left out (empty text) without
# sessions. Needs markup.

from datetime import date, timedelta

from pages.blocks.markup import duration, esc, ui

LEVELS = 4


def _cell(payload, seconds, largest, where) -> str:
    """One square: empty without play time, else its strength (1..LEVELS) and its time as the title."""
    if not seconds:
        return "<td></td>"
    level = (seconds * LEVELS + largest - 1) // largest
    return f'<td title="{esc(where + " · " + duration(payload, seconds))}"><i class="h{level}"></i></td>'


def _week(payload, week, days) -> str:
    """Seven rows (Monday first) of 24 hours."""
    largest = max(max(hours) for hours in week)
    head = "<th></th>" + "".join(f'<th colspan="3">{hour}</th>' for hour in range(0, 24, 3))
    rows = []
    for name, hours in zip(days, week):
        cells = "".join(_cell(payload, seconds, largest, f"{name} {hour:02d}:00") for hour, seconds in enumerate(hours))
        rows.append(f"<tr><th>{esc(name)}</th>{cells}</tr>")
    return f'<table id="heatWeek"><thead><tr>{head}</tr></thead><tbody>{"".join(rows)}</tbody></table>'


def _months(mondays, names) -> str:
    """The header of the calendar: a month over the weeks that begin in it, unnamed where it has too few weeks for its name."""
    spans = []
    for monday in mondays:
        if spans and spans[-1][0] == monday.month:
            spans[-1][1] += 1
        else:
            spans.append([monday.month, 1])
    return "".join(f'<th colspan="{count}">{esc(names[month - 1]) if count > 2 else ""}</th>' for month, count in spans)


def _calendar(payload, per_day, days, months) -> str:
    """A column per week from the week of the first day with play time to the week of the newest one, a row per weekday."""
    seconds = {date.fromisoformat(text): value for text, value in per_day.items()}
    first, newest = min(seconds), max(seconds)
    largest = max(seconds.values())
    start = first - timedelta(days=first.weekday())
    mondays = [start + timedelta(weeks=n) for n in range((newest - start).days // 7 + 1)]
    rows = []
    for weekday, name in enumerate(days):
        cells = []
        for monday in mondays:
            day = monday + timedelta(days=weekday)
            if not first <= day <= newest:
                cells.append('<td class="off"></td>')
            else:
                cells.append(_cell(payload, seconds.get(day, 0), largest, f"{name} {day.isoformat()}"))
        rows.append(f'<tr><th>{esc(name)}</th>{"".join(cells)}</tr>')
    return f'<table id="heatDays"><thead><tr><th></th>{_months(mondays, months)}</tr></thead><tbody>{"".join(rows)}</tbody></table>'


def render(payload, view=None, slot=None, **_) -> str:
    """The block as HTML, or "" without sessions. Reads the payload only."""
    data = payload.get("heat") or {}
    if not payload.get("chars") or not data.get("days"):
        return ""
    days = ui(payload, "heat_weekdays").split(",")
    months = ui(payload, "heat_months").split(",")
    return (
        '<details class="rates" id="heat">\n'
        f'  <summary id="heatTitle">{esc(ui(payload, "heat_title"))}</summary>\n'
        f'  <div class="note">{esc(ui(payload, "heat_week"))}</div>\n'
        f'  <div class="heat">{_week(payload, data["week"], days)}</div>\n'
        f'  <div class="note">{esc(ui(payload, "heat_days"))}</div>\n'
        f'  <div class="heat">{_calendar(payload, data["days"], days, months)}</div>\n'
        f'  <div class="note" id="heatNote">{esc(ui(payload, "heat_note"))}</div>\n'
        '</details>')
