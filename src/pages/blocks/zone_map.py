#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
# zone_map.py
# StatTracker - the block "Map" of the stats page: the continents in grey with the zones of the ticked characters colored in, from the low to
# the high color the more; a zone without an outline (payload "zones.areas") gets a circle in its middle instead, the larger the more; a
# choice above says what the colors show (the time, the pieces of one kind of gathering, or level percent, gold or kills
# per hour, these without the bank characters). With flights in the payload ("zones.flights") the
# choice also has the flight routes alone and the time with the routes over it: a line per route, thicker the more often it was flown, and beside
# the maps the list of the routes (start and end, how often): a click on one shows only its line. The choice and the list are plain radio
# buttons and CSS, so they also work in the file opened in a browser. The pictures are not in the block: the page script gives every
# <img data-map> its picture out of the data of the page ("zones.images"), so the page holds each picture once; without one the zones stand
# on an empty ground. Zones without a place on a map (instances, travel) are named under the maps. The figures come from the payload, the
# adding up is zone_rules. render() gives the whole block; handle() answers "selection" with the zones, the list, the hidden maps and the two texts.
# Left out (empty text) without a zone that has a place and without a flight. Needs markup, view, numfmt, zone_rules.

import math

from pages.blocks.markup import duration, esc, ui
from pages.blocks.view import View
from rules import numfmt
from rules import zone_rules as rules

USES_SELECTION = True
SMALL, LARGE = 10, 28            # the diameter of the smallest and the largest circle in pixels (small: a circle covers the zones under it)
RATES = {"levelh": ("levels", 100), "goldh": ("gained", 1 / 10000), "killsh": ("kills", 1)}      # choice -> (count, factor shown per hour)
THIN, THICK, STEP = 2, 5, 0.5    # the width of a route flown once, the largest one, and what every further flight adds (as in the addon)
SHAPE = (1002, 668)              # the shape of a map that has no picture data


def _value(row, metric):
    if metric in RATES:
        return rules.rate(row["counts"], RATES[metric][0]) or 0
    return row["seconds"] if metric == "time" else row["totals"].get(metric, 0)


def _compared(payload, chars) -> list:
    """The rows the rates are taken from: those of `chars` without the bank characters (payload "bank")."""
    bank = set(payload.get("bank") or [])
    return rules.table(payload["zones"]["chars"], [c["key"] for c in chars if c["key"] not in bank])[0]


def _rate_label(payload, metric) -> str:
    return {"levelh": ui(payload, "zones_col_levelh"), "goldh": ui(payload, "zones_col_goldh"),
            "killsh": ui(payload, "zones_col_killsh")}[metric]


def _kind(payload, kind) -> str:
    return {"herb": ui(payload, "zones_kind_herb"), "mine": ui(payload, "zones_kind_mine"), "skin": ui(payload, "zones_kind_skin"),
            "fish": ui(payload, "zones_kind_fish"), "disenchant": ui(payload, "zones_kind_disenchant")}.get(kind) or ui(payload, "map_time")


def _text(payload, metric, value) -> str:
    lang = payload.get("lang") or "en"
    if metric in RATES:
        digits = {"levelh": 1, "goldh": 2, "killsh": 0}[metric]
        return f"{_rate_label(payload, metric)} {numfmt.fixed(value * RATES[metric][1], digits, lang)}"
    return duration(payload, value) if metric == "time" else f"{_kind(payload, metric)} {numfmt.fixed(value, 0, lang)}"


def _metrics(payload) -> list:
    """What can be chosen: the time, every kind of gathering that any character of the page has somewhere, and every rate that any zone has."""
    chars = payload.get("chars") or []
    _rows, kinds = rules.table(payload["zones"]["chars"], [c["key"] for c in chars])
    compared = _compared(payload, chars)
    return ["time"] + [kind for kind in rules.KINDS if kind in kinds] + [rate for rate in RATES if any(_value(row, rate) for row in compared)]


def _choices(payload) -> list:
    """[(name, text)] of the choice above the maps, in the order of the addon: the time, with flights these two, the kinds of gathering."""
    first, *kinds = _metrics(payload)
    flights = [("flights", ui(payload, "map_flights")), ("both", ui(payload, "map_both"))] if _routes(payload) else []
    return [(first, ui(payload, "map_time")), *flights,
            *((kind, _rate_label(payload, kind) if kind in RATES else _kind(payload, kind)) for kind in kinds)]


def _routes(payload) -> dict:
    return (payload["zones"].get("flights") or {}).get("routes") or {}


def _flown(payload, view) -> list:
    """[(route, flights)] of the ticked characters, the most flown first; the place in this list ties a line to its row of the list."""
    by_char = (payload["zones"].get("flights") or {}).get("chars") or {}
    counts = {}
    for char in view.chars():
        for route, count in (by_char.get(char["key"]) or {}).items():
            counts[route] = counts.get(route, 0) + count
    return sorted(counts.items(), key=lambda pair: (-pair[1], pair[0]))


def _list(payload, view) -> str:
    """The list beside the maps: a row for all routes and one per route. A radio button and its own CSS rule per route hide the other lines."""
    routes, rows, rules_css = _routes(payload), [], []
    for index, (route, count) in enumerate(_flown(payload, view)):
        start, end = (routes[route].get(field) or "" for field in ("from", "to"))
        short = " \u2192 ".join(name.split(",")[0].strip() or "\u2013" for name in (start, end))
        full = " \u2192 ".join(name or "\u2013" for name in (start, end))
        rows.append(f'<input type="radio" name="mapr" id="mapr_{index}"><label for="mapr_{index}" title="{esc(full)}">'
                    f'<span>{esc(short)}</span><b>{esc(numfmt.fixed(count, 0, payload.get("lang") or "en"))}</b></label>')
        rules_css.append(f'#mapWrap:has(#mapr_{index}:checked) .m-flights:not([data-r="{index}"])')
    if not rows:
        return ""
    return (f'<style>{",".join(rules_css)}{{display:none}}</style>'
            f'<input type="radio" name="mapr" id="mapr_all" checked><label for="mapr_all"><span>{esc(ui(payload, "map_routes_all"))}</span></label>'
            + "".join(rows))


def _lines(payload, view) -> dict:
    """{map id: the flight routes of the ticked characters as HTML}, each route once with the flights of all of them added up."""
    routes = _routes(payload)
    found = {}
    for index, (route, count) in enumerate(_flown(payload, view)):          # thin lines last: they lie on top of the thick ones
        width, height = _size_of((payload["zones"].get("maps") or {}).get(routes[route]["map"]) or {})
        spots = [spot.split(",") for spot in routes[route]["path"].split(";")]
        points = " ".join(f"{int(x) * width / 10000:.1f},{int(y) * height / 10000:.1f}" for x, y in spots)
        thick = min(THICK, THIN + (count - 1) * STEP)
        title = f'{ui(payload, "map_flights")}: {numfmt.fixed(count, 0, payload.get("lang") or "en")}'
        found.setdefault(routes[route]["map"], []).append(
            f'<g class="m-flights" data-r="{index}"><title>{esc(title)}</title><polyline class="reach" points="{points}"/>'
            f'<polyline class="way" points="{points}" style="stroke-width:{thick:g}px"/></g>')
    return {map_id: "".join(lines) for map_id, lines in found.items()}


def _map_ids(payload) -> list:
    """The maps any character of the page has a zone or a flight on."""
    zones = payload["zones"]
    places = zones.get("places") or {}
    used = {places[zone]["map"] for entries in zones["chars"].values() for zone in entries if zone in places}
    used |= {route["map"] for route in _routes(payload).values()}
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
    compared = [row for row in _compared(payload, view.chars()) if row["zone"] in places]
    for metric in _metrics(payload):
        found_in = compared if metric in RATES else placed
        top = max((_value(row, metric) for row in found_in), default=0)
        for row in sorted(found_in, key=lambda r: -_value(r, metric)):        # small circles last: they lie on top of the large ones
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
    drawn, lines = {}, _lines(payload, view)
    for map_id, found in dots.items():
        width, height = _size_of(defs.get(map_id) or {})
        area = (f'<svg viewBox="0 0 {width} {height}" preserveAspectRatio="none" fill-rule="evenodd">{"".join(shapes[map_id])}</svg>'
                if shapes[map_id] else "")
        over = f'<svg class="ways" viewBox="0 0 {width} {height}" preserveAspectRatio="none">{lines[map_id]}</svg>' if map_id in lines else ""
        drawn[map_id] = area + "".join(found) + over
    return drawn, off, rows


def _updates(payload, view):
    dots, off, _rows = _state(payload, view)
    shown = any(dots.values())
    updates = [{"id": "mapNone", "html": "" if shown else esc(ui(payload, "map_none")), "hidden": shown},
               {"id": "mapOff", "html": esc(off), "hidden": not off}]
    for map_id, html in dots.items():
        updates += [{"id": f"mapfig_{map_id}", "hidden": not html}, {"id": f"mapdots_{map_id}", "html": html}]
    if _routes(payload):
        updates.append({"id": "mapRoutes", "html": _list(payload, view)})
    return updates


def render(payload, view=None, slot=None, **_) -> str:
    """The whole block, or "" when no zone has a place on a map, there is no flight and no movement map. Reads the payload only."""
    zones = payload.get("zones") or {}
    href = (payload.get("movemap") or {}).get("href")
    move = f'<div class="note" id="mapMove"><a href="{esc(href)}">{esc(ui(payload, "movemap_link"))}</a></div>' if href else ""
    if not zones.get("chars") or not payload.get("chars") or not _map_ids(payload):
        return (f'<details class="rates" id="map">\n  <summary id="mapTitle">{esc(ui(payload, "map_title"))}</summary>\n  {move}\n</details>'
                if move else "")
    view = view or View(payload)
    dots, off, _rows = _state(payload, view)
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
        f'<input type="radio" name="mapm" id="mapm_{name}"{" checked" if name == "time" else ""}>'
        f'<label for="mapm_{name}">{esc(text)}</label>'
        for name, text in _choices(payload))
    note = ui(payload, "map_note") + (f' {ui(payload, "map_flights_note")}' if _routes(payload) else "")
    shown = any(dots.values())
    maps = "".join(figures)
    if _routes(payload):
        maps = f'<div id="mapFigs">{maps}</div><div id="mapRoutes">{_list(payload, view)}</div>'
    return (
        '<details class="rates" id="map">\n'
        f'  <summary id="mapTitle">{esc(ui(payload, "map_title"))}</summary>\n'
        f'  {move}{choice}\n'
        f'  <div class="gnone" id="mapNone"{" hidden" if shown else ""}>{"" if shown else esc(ui(payload, "map_none"))}</div>\n'
        f'  <div id="mapWrap">{maps}</div>\n'
        f'  <div class="mapkey" id="mapKey">{esc(ui(payload, "map_less"))}<i></i>{esc(ui(payload, "map_more"))}</div>\n'
        f'  <div class="note" id="mapOff"{"" if off else " hidden"}>{esc(off)}</div>\n'
        f'  <div class="note" id="mapNote">{esc(note)}</div>\n'
        '</details>')


def handle(payload, view, slot, action, args):
    """The parts of the block that change when the ticked characters change."""
    if action != "selection" or not (payload.get("zones") or {}).get("chars") or not _map_ids(payload):
        return []
    return _updates(payload, view)
