#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
# zones.py
# StatTracker - the block "Zones" of the stats page: where the play time of the ticked characters went and what was gathered there, one row per
# zone (instances and travel are rows too), the longest time first; a column per kind of gathering that has anything, the single items fold out
# under the zone. The figures come from the payload ("zones", read by page_payload), the adding up is zone_rules. A time or amount that is
# unknown or not there shows a dash, never 0. render() gives the whole block with every ticked character; handle() answers "selection" (the
# ticked characters changed) with zonesNone and zonesWrap. When the payload has "counts", a choice above (radio buttons, the styles of the page
# switch the table) shows gathering, leveling (experience and levels per hour) or yield (gold and kills per hour); the last two leave out the bank
# characters (payload "bank"). Left out (empty text) without
# zones. Needs markup, view, numfmt, zone_rules.

from pages.blocks.markup import duration, esc, fmt, ui
from pages.blocks.view import View
from rules import numfmt
from rules import zone_rules as rules

USES_SELECTION = True
DASH = "–"


def _number(payload, value) -> str:
    return numfmt.fixed(value, 0, payload.get("lang") or "en")


def _kind(payload, kind) -> str:
    """The word for a kind of gathering; a kind without a text shows the addon's own word."""
    names = {"herb": ui(payload, "zones_kind_herb"), "mine": ui(payload, "zones_kind_mine"), "skin": ui(payload, "zones_kind_skin"),
             "fish": ui(payload, "zones_kind_fish"), "disenchant": ui(payload, "zones_kind_disenchant")}
    return names.get(kind) or kind


def _items(payload, row) -> str:
    """The fold-out with the single items of a zone, one line per kind; empty text without items."""
    if not row["items"]:
        return ""
    names = payload["zones"].get("items") or {}
    lines = {}
    for kind, item, count in row["items"]:
        name = names.get(item) or fmt(ui(payload, "zones_item"), id=item)
        lines.setdefault(kind, []).append(f"{name} {_number(payload, count)}")
    text = "".join(f'<span class="small">{esc(_kind(payload, kind))}: {esc(" · ".join(parts))}</span>' for kind, parts in lines.items())
    return f'<details><summary>{esc(ui(payload, "zones_gathered"))}</summary>{text}</details>'


def _table(payload, rows, kinds) -> str:
    columns = [ui(payload, "zones_col_time"), ui(payload, "zones_col_afk")] + [_kind(payload, kind) for kind in kinds]
    head = f'<th>{esc(ui(payload, "zones_col_zone"))}</th>' + "".join(f'<th class="num">{esc(text)}</th>' for text in columns)
    names = payload["zones"].get("names") or {}
    body = []
    for row in rows:
        cells = [duration(payload, row["seconds"]), DASH if row["afk"] is None else duration(payload, row["afk"])]
        cells += [_number(payload, row["totals"][kind]) if kind in row["totals"] else DASH for kind in kinds]
        body.append(f'<tr><td>{esc(names.get(row["zone"]) or row["zone"])}{_items(payload, row)}</td>'
                    + "".join(f'<td class="num">{esc(text)}</td>' for text in cells) + "</tr>")
    return f'<table id="zonest" class="zv-gather"><thead><tr>{head}</tr></thead><tbody>{"".join(body)}</tbody></table>'


def _amount(payload, value, digits=0) -> str:
    return DASH if value is None else numfmt.fixed(value, digits, payload.get("lang") or "en")


def _gold(payload, copper) -> str:
    return DASH if copper is None else fmt(ui(payload, "groups_gold"), n=_amount(payload, copper / 10000, 2))


def _levels(counts) -> str:
    low, high = counts.get("levelMin"), counts.get("levelMax")
    if low is None or high is None:
        return DASH
    return str(low) if low == high else f"{low}\u2013{high}"


def _level_cells(payload, counts) -> list:
    share = rules.rate(counts, "levels")
    return [_levels(counts), _amount(payload, rules.rate(counts, "xp")),
            DASH if share is None else _amount(payload, share * 100, 1) + "\u00a0%", _amount(payload, counts.get("quests"))]


def _yield_cells(payload, counts) -> list:
    return [_gold(payload, rules.rate(counts, "gained")), _amount(payload, rules.rate(counts, "kills")), _amount(payload, counts.get("deaths"))]


def _views(payload) -> list:
    """(name, column titles, cells of a row) of the views of what was counted."""
    return [("level", [ui(payload, "zones_col_level"), ui(payload, "zones_col_xph"), ui(payload, "zones_col_levelh"),
                       ui(payload, "zones_col_quests")], _level_cells),
            ("yield", [ui(payload, "zones_col_goldh"), ui(payload, "zones_col_killsh"), ui(payload, "zones_col_deaths")], _yield_cells)]


def _counted_table(payload, rows, note, view, columns, cells_of) -> str:
    titles = [ui(payload, "zones_col_time")] + columns
    head = f'<th>{esc(ui(payload, "zones_col_zone"))}</th>' + "".join(f'<th class="num">{esc(text)}</th>' for text in titles)
    names = payload["zones"].get("names") or {}
    body = []
    for row in rows:
        cells = [duration(payload, row["seconds"])] + cells_of(payload, row["counts"])
        body.append(f'<tr><td>{esc(names.get(row["zone"]) or row["zone"])}</td>'
                    + "".join(f'<td class="num">{esc(text)}</td>' for text in cells) + "</tr>")
    return (f'<table id="zonest_{view}" class="zv-{view}"><thead><tr>{head}</tr></thead><tbody>{"".join(body)}</tbody></table>'
            f'<div class="note zv-{view}">{esc(" ".join(filter(None, (ui(payload, "zones_rate_note"), note))))}</div>')


def _counted(payload) -> bool:
    """Whether any character of the page has something counted in a zone (then the choice of the view is shown)."""
    return any(entry.get("counts") for entries in payload["zones"]["chars"].values() for entry in entries.values())


def _choice(payload) -> str:
    names = [("gather", ui(payload, "zones_view_gather")), ("level", ui(payload, "zones_view_level")),
             ("yield", ui(payload, "zones_view_yield"))]
    return "".join(f'<input type="radio" name="zview" id="zview_{view}"{" checked" if view == "gather" else ""}>'
                   f'<label for="zview_{view}">{esc(text)}</label>' for view, text in names)


def _tables(payload, rows, kinds, keys) -> str:
    html = _table(payload, rows, kinds)
    if _counted(payload):
        bank = set(payload.get("bank") or [])
        compared, _kinds = rules.table(payload["zones"]["chars"], [key for key in keys if key not in bank])
        note = ui(payload, "zones_bank_note") if bank & set(keys) else ""
        html += "".join(_counted_table(payload, compared, note, *view) for view in _views(payload))
    return html


def _updates(payload, view):
    keys = [c["key"] for c in view.chars()]
    rows, kinds = rules.table(payload["zones"]["chars"], keys)
    return [{"id": "zonesNone", "html": "" if rows else esc(ui(payload, "zones_none")), "hidden": bool(rows)},
            {"id": "zonesWrap", "html": _tables(payload, rows, kinds, keys) if rows else "", "hidden": not rows}]


def render(payload, view=None, slot=None, **_) -> str:
    """The whole block, or "" when the page has no zones. Reads the payload only."""
    if not (payload.get("zones") or {}).get("chars") or not payload.get("chars"):
        return ""
    none, wrap = _updates(payload, view or View(payload))
    return (
        '<details class="rates" id="zones">\n'
        f'  <summary id="zonesTitle">{esc(ui(payload, "zones_title"))}</summary>\n'
        + (f'  {_choice(payload)}\n' if _counted(payload) else "") +
        f'  <div class="gnone" id="zonesNone"{" hidden" if none["hidden"] else ""}>{none["html"]}</div>\n'
        f'  <div class="rwrap" id="zonesWrap"{" hidden" if wrap["hidden"] else ""}>{wrap["html"]}</div>\n'
        f'  <div class="note" id="zonesNote">{esc(ui(payload, "zones_note"))}</div>\n'
        '</details>')


def handle(payload, view, slot, action, args):
    """The parts of the block that change when the ticked characters change."""
    if action != "selection" or not (payload.get("zones") or {}).get("chars"):
        return []
    return _updates(payload, view)
