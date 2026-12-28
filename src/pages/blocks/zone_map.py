#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
# zone_map.py
# StatTracker - the block "Map" of the stats page: the continents in grey with the zones of the ticked characters colored in, from the low to
# the high color the more; a zone without an outline (payload "zones.areas") gets a circle in its middle instead, the larger the more; a
# choice above says what the colors show (the time or the pieces of one kind of gathering). The choice is plain radio
# buttons and CSS, so it also works in the file opened in a browser. The pictures are not in the block: the page script gives every
# <img data-map> its picture out of the data of the page ("zones.images"), so the page holds each picture once; without one the zones stand
# on an empty ground. Zones without a place on a map (instances, travel) are named under the maps. The figures come from the payload, the
# adding up is zone_rules. render() gives the whole block; handle() answers "selection" with the zones, the hidden maps and the two texts.
# Left out (empty text) without a zone that has a place. Needs markup, view, numfmt, zone_rules.

import math

from pages.blocks.markup import duration, esc, ui
from pages.blocks.view import View
from rules import numfmt
from rules import zone_rules as rules

USES_SELECTION = True
SMALL, LARGE = 12, 48            # the diameter of the smallest and the largest circle in pixels
SHAPE = (1002, 668)              # the shape of a map that has no picture data


def _value(row, metric):
    return row["seconds"] if metric == "time" else row["totals"].get(metric, 0)


def _kind(payload, kind) -> str:
    return {"herb": ui(payload, "zones_kind_herb"), "mine": ui(payload, "zones_kind_mine"), "skin": ui(payload, "zones_kind_skin"),
            "fish": ui(payload, "zones_kind_fish"), "disenchant": ui(payload, "zones_kind_disenchant")}.get(kind) or ui(payload, "map_time")


def _text(payload, metric, value) -> str:
    return duration(payload, value) if metric == "time" else f"{_kind(payload, metric)} {numfmt.fixed(value, 0, payload.get('lang') or 'en')}"


def _metrics(payload) -> list:
    """What can be chosen: the time and every kind of gathering that any character of the page has somewhere."""
    _rows, kinds = rules.table(payload["zones"]["chars"], [c["key"] for c in payload.get("chars") or []])
    return ["time"] + [kind for kind in rules.KINDS if kind in kinds]


def _map_ids(payload) -> list:
    """The maps any character of the page has a zone on."""
    zones = payload["zones"]
    places = zones.get("places") or {}
    used = {places[zone]["map"] for entries in zones["chars"].values() for zone in entries if zone in places}
    return sorted(used, key=lambda i: (len(i), i))


def _heat(share) -> str:
    """The color of a zone: from the low over the middle to the high color of the page, `share` from 0 to 1."""
    low, high, part = ("low", "mid", share * 2) if share <= 0.5 else ("mid", "high", share * 2 - 1)
    return f"color-mix(in srgb, var(--heat-{high}) {part * 100:.0f}%, var(--heat-{low}))"


def _size_of(entry) -> tuple:
    return int(entry.get("width") or SHAPE[0]), int(entry.get("height") or SHAPE[1])


def _state(payload, view):
    """({map id: the zones as HTML}, the text about the zones without a place, the rows) for the ticked characters."""
    zones = payload["zones"]
    places, names = zones.get("places") or {}, zones.get("names") or {}
    areas, defs = zones.get("areas") or {}, zones.get("maps") or {}
    rows, _kinds = rules.table(zones["chars"], [c["key"] for c in view.chars()])
    placed = [row for row in rows if row["zone"] in places]
    dots = {map_id: [] for map_id in _map_ids(payload)}
    shapes = {map_id: [] for map_id in dots}
    for metric in _metrics(payload):
        top = max((_value(row, metric) for row in placed), default=0)
        for row in sorted(placed, key=lambda r: -_value(r, metric)):          # small circles last: they lie on top of the large ones
            value = _value(row, metric)
            if not value or not top:
                continue
            place = places[row["zone"]]
            share = math.sqrt(value / top)          # spread, so one long stay does not leave all other zones alike
            size = round(SMALL + (LARGE - SMALL) * share)
            title = f'{names.get(row["zone"]) or row["zone"]}: {_text(payload, metric, value)}'
            if row["zone"] in areas:
                shapes[place["map"]].append(f'<path class="m-{metric}" d="{esc(areas[row["zone"]])}" style="fill:{_heat(share)}">'
                                            f'<title>{esc(title)}</title></path>')
                continue
            dots[place["map"]].append(f'<span class="dot m-{metric}" style="left:{place["x"] * 100:.2f}%;top:{place["y"] * 100:.2f}%;'
                                      f'width:{size}px;height:{size}px;background:{_heat(share)}" title="{esc(title)}"></span>')
    off = " · ".join(f'{names.get(row["zone"]) or row["zone"]} {duration(payload, row["seconds"])}' for row in rows if row["zone"] not in places)
    off = f'{ui(payload, "map_off")} {off}' if off else ""
    drawn = {}
    for map_id, found in dots.items():
        width, height = _size_of(defs.get(map_id) or {})
        area = (f'<svg viewBox="0 0 {width} {height}" preserveAspectRatio="none" fill-rule="evenodd">{"".join(shapes[map_id])}</svg>'
                if shapes[map_id] else "")
        drawn[map_id] = area + "".join(found)
    return drawn, off, rows


def _updates(payload, view):
    dots, off, _rows = _state(payload, view)
    shown = any(dots.values())
    updates = [{"id": "mapNone", "html": "" if shown else esc(ui(payload, "map_none")), "hidden": shown},
               {"id": "mapOff", "html": esc(off), "hidden": not off}]
    for map_id, html in dots.items():
        updates += [{"id": f"mapfig_{map_id}", "hidden": not html}, {"id": f"mapdots_{map_id}", "html": html}]
    return updates


def render(payload, view=None, slot=None, **_) -> str:
    """The whole block, or "" when no zone has a place on a map. Reads the payload only."""
    zones = payload.get("zones") or {}
    if not zones.get("chars") or not zones.get("places") or not payload.get("chars") or not _map_ids(payload):
        return ""
    dots, off, _rows = _state(payload, view or View(payload))
    defs = zones.get("maps") or {}
    figures = []
    for map_id, html in dots.items():
        entry = defs.get(map_id) or {}
        width, height = _size_of(entry)
        figures.append(f'<figure class="mapc" id="mapfig_{esc(map_id)}"{"" if html else " hidden"}>'
                       f'<figcaption>{esc(entry.get("name") or "")}</figcaption>'
                       f'<div class="mapbox" style="aspect-ratio: {width} / {height}"><img data-map="{esc(map_id)}" alt="">'
                       f'<div id="mapdots_{esc(map_id)}">{html}</div></div></figure>')
    choice = "".join(
        f'<input type="radio" name="mapm" id="mapm_{metric}"{" checked" if metric == "time" else ""}>'
        f'<label for="mapm_{metric}">{esc(ui(payload, "map_time") if metric == "time" else _kind(payload, metric))}</label>'
        for metric in _metrics(payload))
    shown = any(dots.values())
    return (
        '<details class="rates" id="map">\n'
        f'  <summary id="mapTitle">{esc(ui(payload, "map_title"))}</summary>\n'
        f'  {choice}\n'
        f'  <div class="gnone" id="mapNone"{" hidden" if shown else ""}>{"" if shown else esc(ui(payload, "map_none"))}</div>\n'
        f'  <div id="mapWrap">{"".join(figures)}</div>\n'
        f'  <div class="mapkey" id="mapKey">{esc(ui(payload, "map_less"))}<i></i>{esc(ui(payload, "map_more"))}</div>\n'
        f'  <div class="note" id="mapOff"{"" if off else " hidden"}>{esc(off)}</div>\n'
        f'  <div class="note" id="mapNote">{esc(ui(payload, "map_note"))}</div>\n'
        '</details>')


def handle(payload, view, slot, action, args):
    """The parts of the block that change when the ticked characters change."""
    if action != "selection" or not (payload.get("zones") or {}).get("places"):
        return []
    return _updates(payload, view)
