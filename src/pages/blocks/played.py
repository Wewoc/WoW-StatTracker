#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
# played.py
# StatTracker - the block "Time played" of the stats page: a heatmap of the total played time of the ticked characters, their classes against their races,
# factions or realms (the choice above it), with the sums at the edge. The more --gold, the more time, measured against the largest cell and spread (the square root of the share, as on the map); a
# combination nobody plays stays empty, one without a known played time shows the dash. The characters of a cell are its title. The three
# tables are all in the page and the choice is plain radio buttons and CSS, as in the block "Map", so it also works in the file opened in a browser. render() gives the whole
# block, handle() answers "selection". Left out (empty text) when no character of the page has a played time. Needs cells, markup, view, played_rules.

import math

from pages.blocks.cells import by_labels, cell_text, factions
from pages.blocks.markup import esc, label, ui
from pages.blocks.view import View
from rules import played_rules as rules

USES_SELECTION = True
WEAK, STRONG = 10, 40            # the part of --gold in the ground of the smallest and of the largest cell, in percent (the text on it stays readable)


def _hours(payload, cell) -> str:
    return cell_text(payload, cell)[0]


def _cell(payload, calc, found, largest) -> str:
    if found is None:
        return "<td></td>"
    cell, members = found
    title = " · ".join(f"{label(char)} {_hours(payload, calc([char]))}" for char in members)
    ground = ""
    if cell.value and largest:
        ground = f' style="background:color-mix(in srgb, var(--gold) {WEAK + (STRONG - WEAK) * math.sqrt(cell.value / largest):.0f}%, var(--field))"'
    return f'<td class="num"{ground} title="{esc(title)}">{esc(_hours(payload, cell))}</td>'


def _table(payload, chars, by) -> str:
    stats = payload.get("stats") or []
    calc = rules.played_figure(stats).calc
    found = rules.cross(chars, by, stats, payload.get("names") or {}, factions(payload), ui(payload, "groups_unknown"))
    largest = max((cell.value or 0 for cell, _members in found.cells.values()), default=0)
    total = esc(ui(payload, "groups_agg_sum"))
    head = "".join(f'<th class="num">{esc(column.label)}</th>' for column in found.columns)
    rows = []
    for row, row_sum in zip(found.rows, found.row_sums):
        cells = "".join(_cell(payload, calc, found.cells.get((row.key, column.key)), largest) for column in found.columns)
        rows.append(f'<tr><td>{esc(row.label)}</td>{cells}<td class="num sum">{esc(_hours(payload, row_sum))}</td></tr>')
    sums = "".join(f'<td class="num">{esc(_hours(payload, cell))}</td>' for cell in [*found.column_sums, found.total])
    return (f'<table class="pmt pm-{by}"><thead><tr><th>{esc(by_labels(payload)["class"])}</th>{head}<th class="num">{total}</th></tr></thead>'
            f'<tbody>{"".join(rows)}<tr class="total"><td>{total}</td>{sums}</tr></tbody></table>')


def _updates(payload, view) -> list:
    chars = view.chars()
    calc = rules.played_figure(payload.get("stats") or []).calc
    missing = ", ".join(label(char) for char in chars if calc([char]).value is None)
    return [{"id": "pmNone", "html": "" if chars else esc(ui(payload, "groups_none_selected")), "hidden": bool(chars)},
            {"id": "pmWrap", "html": "".join(_table(payload, chars, by) for by in rules.COLUMNS) if chars else "", "hidden": not chars},
            {"id": "pmMissing", "html": esc(f'{ui(payload, "played_missing")} {missing}') if missing else "", "hidden": not missing}]


def _shown(payload) -> bool:
    chars = payload.get("chars") or []
    return bool(chars) and rules.played_figure(payload.get("stats") or []).calc(chars).value is not None


def render(payload, view=None, slot=None, **_) -> str:
    """The whole block, or "" when no character of the page has a played time. Reads the payload only."""
    if not _shown(payload):
        return ""
    parts = {u["id"]: u for u in _updates(payload, view or View(payload))}

    def element(name, css):
        return f'<div class="{css}" id="{name}"{" hidden" if parts[name]["hidden"] else ""}>{parts[name]["html"]}</div>'

    names = by_labels(payload)
    choice = "".join(f'<input type="radio" name="pm" id="pm_{by}"{" checked" if by == rules.COLUMNS[0] else ""}>'
                     f'<label for="pm_{by}">{esc(names[by])}</label>' for by in rules.COLUMNS)
    return ('<details class="rates" id="played">\n'
            f'  <summary id="playedTitle">{esc(ui(payload, "played_title"))}</summary>\n'
            f'  {choice}\n'
            f'  {element("pmNone", "gnone")}\n'
            f'  {element("pmWrap", "rwrap")}\n'
            f'  {element("pmMissing", "note")}\n'
            f'  <div class="note" id="playedNote">{esc(ui(payload, "played_note"))}</div>\n'
            '</details>')


def handle(payload, view, slot, action, args):
    """The parts of the block that change when the ticked characters change."""
    return _updates(payload, view) if action == "selection" and _shown(payload) else []
