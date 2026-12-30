#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
# heatmaps.py
# StatTracker - the block "When I play" of the stats page: three heatmaps, one by weekday and hour, one calendar with a square per day (a column per
# week) and one with a row per character and a square per week (the sum of that week). They show the play time and, chosen with radio buttons (plain CSS, so it also works in the file opened in a browser), the gold, quests, kills
# or deaths of the sessions: per weekday and hour the average per hour of play, per day the sum. The figures come from the payload ("heat", worked
# out by page_payload with heat_rules); this block only writes them. A value without a single session that knows it has no button. A square has four
# strengths of --gold, measured against the largest square of its own heatmap; a square without a figure stays empty, a known 0 has no colour but
# says 0. The figure of a square is its title (shown when the pointer rests on it). Static: it does not change with the characters ticked. Left out
# (empty text) without sessions. Needs markup, numfmt, heat_rules.

import math
from datetime import date, timedelta

from pages.blocks.markup import duration, esc, fmt, label, ui
from rules import heat_rules, numfmt

LEVELS = 4
METRICS = ("gold", "quests", "kills", "deaths")      # the values beside the play time, in the order of their buttons


def _cell(value, largest, where, text) -> str:
    """One square: empty without a figure, else its figure as the title and, above 0, its strength (1..LEVELS)."""
    if value is None:
        return "<td></td>"
    mark = f'<i class="h{min(LEVELS, math.ceil(value * LEVELS / largest))}"></i>' if value else ""
    return f'<td title="{esc(where + " · " + text(value))}">{mark}</td>'


def _week(week, days, table, text) -> str:
    """Seven rows (Monday first) of 24 hours."""
    largest = max((value for hours in week for value in hours if value), default=0)
    head = "<th></th>" + "".join(f'<th colspan="3">{hour}</th>' for hour in range(0, 24, 3))
    rows = []
    for name, hours in zip(days, week):
        cells = "".join(_cell(value, largest, f"{name} {hour:02d}:00", text) for hour, value in enumerate(hours))
        rows.append(f"<tr><th>{esc(name)}</th>{cells}</tr>")
    return f'<table id="{table}"><thead><tr>{head}</tr></thead><tbody>{"".join(rows)}</tbody></table>'


def _months(mondays, names) -> str:
    """The header of the calendar: a month over the weeks that begin in it, unnamed where it has too few weeks for its name."""
    spans = []
    for monday in mondays:
        if spans and spans[-1][0] == monday.month:
            spans[-1][1] += 1
        else:
            spans.append([monday.month, 1])
    return "".join(f'<th colspan="{count}">{esc(names[month - 1]) if count > 2 else ""}</th>' for month, count in spans)


def _calendar(per_day, span, days, months, table, text) -> str:
    """A column per week from the week of the first day with play time to the week of the newest one, a row per weekday."""
    values = {date.fromisoformat(day): value for day, value in per_day.items()}
    first, newest = span
    largest = max((value for value in values.values() if value), default=0)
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
                cells.append(_cell(values.get(day), largest, f"{name} {day.isoformat()}", text))
        rows.append(f'<tr><th>{esc(name)}</th>{"".join(cells)}</tr>')
    return f'<table id="{table}"><thead><tr><th></th>{_months(mondays, months)}</tr></thead><tbody>{"".join(rows)}</tbody></table>'


def _chars(payload, per_char, span, months, table, text) -> str:
    """A row per character of the page that has a session, a column per week of the calendar; "" without any."""
    first, newest = span
    start = first - timedelta(days=first.weekday())
    mondays = [start + timedelta(weeks=n) for n in range((newest - start).days // 7 + 1)]
    largest = max((value for weeks in per_char.values() for value in weeks.values() if value), default=0)
    rows = []
    for char in payload["chars"]:
        weeks = per_char.get(char["key"])
        if weeks is None:
            continue
        cells = "".join(_cell(weeks.get(monday.isoformat()), largest,
                              f'{label(char)} · {fmt(ui(payload, "heat_week_of"), day=monday.isoformat())}', text) for monday in mondays)
        rows.append(f'<tr><th>{esc(label(char))}</th>{cells}</tr>')
    if not rows:
        return ""
    return f'<table id="{table}"><thead><tr><th></th>{_months(mondays, months)}</tr></thead><tbody>{"".join(rows)}</tbody></table>'


def _part(note, table) -> str:
    """One heatmap below its note; nothing without a table."""
    return f'  <div class="note">{esc(note)}</div>\n  <div class="heat">{table}</div>\n' if table else ""


def _pair(week_note, week, days_note, calendar) -> str:
    """The first two heatmaps of one choice, each below its note."""
    return (f'  <div class="note">{esc(week_note)}</div>\n'
            f'  <div class="heat">{week}</div>\n'
            f'  <div class="note">{esc(days_note)}</div>\n'
            f'  <div class="heat">{calendar}</div>\n')


def _texts(payload, name):
    """(the figure of a square of the weekday heatmap, the figure of a day) of one value, as functions of the number."""
    lang = payload.get("lang") or "en"
    if name == "gold":
        def amount(copper):
            return fmt(ui(payload, "groups_gold"), n=numfmt.fixed(copper / 10000, 2, lang))
        day = amount
    else:
        def amount(number):
            return numfmt.rate(number, lang)

        def day(number):
            return numfmt.fixed(number, 0, lang)
    return lambda value: fmt(ui(payload, "heat_per_hour"), n=amount(value)), day


def _labels(payload) -> dict:
    """The text of every button (each key written out: the test of the i18n texts looks for it)."""
    return {"time": ui(payload, "heat_time"), "gold": ui(payload, "heat_gold"), "quests": ui(payload, "heat_quests"),
            "kills": ui(payload, "heat_kills"), "deaths": ui(payload, "heat_deaths")}


def render(payload, view=None, slot=None, **_) -> str:
    """The block as HTML, or "" without sessions. Reads the payload only."""
    data = payload.get("heat") or {}
    if not payload.get("chars") or not data.get("days"):
        return ""
    days = ui(payload, "heat_weekdays").split(",")
    months = ui(payload, "heat_months").split(",")
    played = [date.fromisoformat(day) for day in data["days"]]
    span = (min(played), max(played))
    seconds = lambda value: duration(payload, value)
    time = _pair(
        ui(payload, "heat_week"),
        _week([[value or None for value in hours] for hours in data["week"]], days, "heatWeek", seconds),
        ui(payload, "heat_days"),
        _calendar(data["days"], span, days, months, "heatDays", seconds))
    time += _part(ui(payload, "heat_chars"), _chars(payload, data.get("chars") or {}, span, months, "heatChars", seconds))
    rates = data.get("rates") or {}
    names = [name for name in METRICS if name in rates]
    note = ui(payload, "heat_note")
    if not names:
        body = time
    else:
        labels = _labels(payload)
        parts = ["  " + "".join(
            f'<input type="radio" name="heatm" id="heatm_{name}"{" checked" if name == "time" else ""}>'
            f'<label for="heatm_{name}">{esc(labels[name])}</label>'
            for name in ["time", *names]) + "\n", f'  <div class="hm hm-time">\n{time}  </div>\n']
        for name in names:
            week, day = _texts(payload, name)
            grid = rates[name]["week"]
            if any(value is not None for hours in grid for value in hours):
                weekly = _week(grid, days, f"heatWeek_{name}", week)
            else:
                weekly = f'<div class="gnone">{esc(fmt(ui(payload, "heat_few"), n=heat_rules.MIN_SESSIONS))}</div>'
            pair = _pair(ui(payload, "heat_week_rate"), weekly, ui(payload, "heat_days_sum"),
                         _calendar(rates[name]["days"], span, days, months, f"heatDays_{name}", day))
            pair += _part(ui(payload, "heat_chars_sum"), _chars(payload, rates[name].get("chars") or {}, span, months, f"heatChars_{name}", day))
            parts.append(f'  <div class="hm hm-{name}">\n{pair}  </div>\n')
        body = "".join(parts)
        note += " " + fmt(ui(payload, "heat_rate_note"), n=heat_rules.MIN_SESSIONS)
    return (
        '<details class="rates" id="heat">\n'
        f'  <summary id="heatTitle">{esc(ui(payload, "heat_title"))}</summary>\n'
        f'{body}'
        f'  <div class="note" id="heatNote">{esc(note)}</div>\n'
        '</details>')
