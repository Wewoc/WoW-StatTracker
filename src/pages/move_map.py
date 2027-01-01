#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
# move_map.py
# StatTracker - the movement map: pages of their own next to the stats page, in the folder "<name of the stats page>_map": index.html (the
# continents, the zones colored by the time of movement, the flight routes) and one zone-m<id>.html per zone (its picture with the cells on it).
# Each page carries its data and pictures itself, because the program window cannot load files beside a page; the way from one to the other
# is a link. Template: src/movemap.html. The selection (character, way, what the cells show, strength, continent) travels in the "#" of the links.
# A zone page also carries what happened in each cell (stay, combat, experience, gold, deaths), to color by it and to name it on hovering.
#
# Single writer of that folder. A page is written only when its text changed, and a page of a zone that is gone is removed, so deleting or
# hiding a character, another language and a new program version need no rule of their own: the pages carry no time of writing. The database
# is only read. No network. The pictures come from map_art (read from the game files only with game_dir and product): a zone page shows the
# minimap of the game where the addon saved the place of the zone, else the painted map; without pictures the ground is empty. Zone names, the place of a zone on its continent and the outlines are those of the sessions (the same zone maps).

import base64
import json
import re
from pathlib import Path
from urllib.parse import quote

from core import app_info
from core import paths
from core.i18n import t
from game import map_art
from game import wow_icons
from pages import page_payload

TEMPLATE = "movemap.html"
DATA_MARKER = "/*__DATA__*/null"
INDEX = "index.html"
ZONE = re.compile(r"m[0-9]{1,9}")
PAGE = re.compile(r"(index|zone-m[0-9]{1,9})\.html(\.part)?")       # the only files this module removes
# the ways of the addon that are shown under one name; the order is the order of the choice on the page
WAYS = ("foot", "swim", "mount", "fly", "travel", "cat", "bear", "aquatic", "flightform", "moonkin", "treant", "tree", "wolf", "cheetah",
        "pack", "other")
FORMS = {"form1": "cat", "form2": "tree", "form3": "travel", "form4": "aquatic", "form5": "bear", "form8": "bear", "form16": "wolf",
         "form27": "flightform", "form29": "flightform", "form31": "moonkin", "form32": "moonkin", "form33": "moonkin", "form34": "moonkin",
         "form35": "moonkin", "form36": "treant"}


def folder(html_path):
    """The folder of the map pages that belong to this stats page."""
    html_path = Path(html_path)
    return html_path.parent / f"{html_path.stem}_map"


SPOTS = ("stay", "combat", "xp", "gold", "deaths")      # what the addon counts per cell besides the ways; the order is that of the choice


def _way(name):
    return FORMS.get(name) or (name if name in WAYS else "other")


def read_movement(conn, keys):
    """{zone: {"grid", "rows", "chars": {key: {way: {cell number: seconds}}}}} of these characters, all recordings added up. Cells of another
    grid are put on the finest one of the zone. {} for a database from before schema 10."""
    if not conn.execute("PRAGMA table_info(movement)").fetchone():
        return {}
    stored = [row for row in conn.execute("SELECT char_key, zone, grid, rows, way, cells FROM movement ORDER BY zone, char_key, way, source, file_key")
              if row[0] in keys and ZONE.fullmatch(row[1]) and row[2] > 0 and row[3] > 0]
    zones = {}
    for _key, zone, grid, rows, _way_name, _cells in stored:
        entry = zones.setdefault(zone, {"grid": grid, "rows": rows, "chars": {}})
        if (grid, rows) > (entry["grid"], entry["rows"]):
            entry.update(grid=grid, rows=rows)
    for key, zone, grid, rows, way, text in stored:
        entry = zones[zone]
        cells = entry["chars"].setdefault(key, {}).setdefault(_way(way), {})
        for part in text.split(";"):
            try:
                column, row, seconds = map(int, part.split(","))
            except ValueError:
                continue
            column = int((column + 0.5) / grid * entry["grid"])
            row = int((row + 0.5) / rows * entry["rows"])
            if 0 <= column < entry["grid"] and 0 <= row < entry["rows"] and seconds > 0:
                number = row * entry["grid"] + column
                cells[number] = cells.get(number, 0) + seconds
    return zones


def read_spots(conn, keys, movement):
    """{zone: {what: {key: {cell number: value}}}}: what happened in the cells of the zones of `movement` (read_movement), all recordings added
    up, on the grid of the zone. {} for a database from before schema 14."""
    if not conn.execute("PRAGMA table_info(movement_spots)").fetchone():
        return {}
    found = {}
    for key, zone, grid, rows, what, text in conn.execute(
            "SELECT char_key, zone, grid, rows, what, cells FROM movement_spots ORDER BY zone, char_key, what, source, file_key"):
        if key not in keys or zone not in movement or what not in SPOTS or grid <= 0 or rows <= 0:
            continue
        entry = movement[zone]
        cells = found.setdefault(zone, {}).setdefault(what, {}).setdefault(key, {})
        for part in text.split(";"):
            try:
                column, row, value = map(int, part.split(","))
            except ValueError:
                continue
            column = int((column + 0.5) / grid * entry["grid"])
            row = int((row + 0.5) / rows * entry["rows"])
            if 0 <= column < entry["grid"] and 0 <= row < entry["rows"] and value > 0:
                number = row * entry["grid"] + column
                cells[number] = cells.get(number, 0) + value
    return found


STAY_FIELDS = ("afk", "combat", "dead", "rested", "group")      # the times of a zone of a session besides the whole stay


def _columns(conn, table):
    return {row[1] for row in conn.execute(f"PRAGMA table_info({table})")}


def recording_starts(conn, keys):
    """{character: when its movement began to be recorded, in epoch seconds}: the earliest of its recordings, read from the name of the
    source ("<time>-<number>", made by the addon). Sessions are only counted from then on, so that they cover what the movement covers."""
    starts = {}
    if _columns(conn, "movement"):
        for key, source in conn.execute("SELECT DISTINCT char_key, source FROM movement"):
            began = source.split("-")[0]
            if key in keys and re.fullmatch(r"[0-9]{1,12}", began):
                starts[key] = min(int(began), starts.get(key, int(began)))
    return starts


def read_stay(conn, starts, zones):
    """{zone: {key: {"since", "seconds", "parts": {field: [seconds, start of the first session that knows it, all sessions know it]}}}}: the
    time of the sessions in these zones since the movement is recorded. A field that no session knows is left out, never 0."""
    have = _columns(conn, "session_zones")
    if "seconds" not in have:
        return {}
    picked = ", ".join(f"z.{field}_seconds" if f"{field}_seconds" in have else "NULL" for field in STAY_FIELDS)
    stay = {}
    for key, started, stopped, zone, seconds, *values in conn.execute(
            f"SELECT s.char_key, s.started_at, s.stopped_at, z.zone, z.seconds, {picked} FROM session_zones z "
            "JOIN sessions s USING (session_id) ORDER BY s.started_at, s.session_id"):
        if zone not in zones or key not in starts or stopped <= starts[key]:
            continue
        entry = stay.setdefault(zone, {}).setdefault(key, {"since": starts[key], "seconds": 0, "count": 0, "parts": {}})
        entry["seconds"] += seconds
        entry["count"] += 1
        for field, value in zip(STAY_FIELDS, values):
            if value is not None:
                part = entry["parts"].setdefault(field, [0, started, 0])
                part[0] += value
                part[2] += 1
    for found in stay.values():
        for entry in found.values():
            count = entry.pop("count")
            for part in entry["parts"].values():
                part[2] = part[2] == count
    return stay


def read_flight_time(conn, starts):
    """{key: {map id as text: {"seconds", "timed": flights with a time, "count": all flights}}} since the movement is recorded."""
    if "seconds" not in _columns(conn, "session_flights"):
        return {}
    found = {}
    for key, stopped, map_id, count, seconds in conn.execute(
            "SELECT s.char_key, s.stopped_at, r.map_id, f.count, f.seconds FROM session_flights f "
            "JOIN sessions s USING (session_id) JOIN flight_routes r USING (route)"):
        if key not in starts or stopped <= starts[key]:
            continue
        entry = found.setdefault(key, {}).setdefault(str(map_id), {"seconds": 0, "timed": 0, "count": 0})
        entry["count"] += count
        if seconds is not None:
            entry["seconds"] += seconds
            entry["timed"] += count
    return found


def _art_entries(conn, zones):
    """The zone pictures of the database as map_art.extract_zones takes them."""
    entries = []
    for zone, width, height, tile_width, tile_height, tiles in conn.execute(
            "SELECT zone, width, height, tile_width, tile_height, tiles FROM movement_art ORDER BY zone"):
        if zone not in zones:
            continue
        layers = [{"x": x, "y": y, "width": w, "height": h, "files": json.loads(files)} for x, y, w, h, files in conn.execute(
            "SELECT x, y, width, height, files FROM movement_layers WHERE zone = ? ORDER BY y, x, width, height", (zone,))]
        entries.append({"zone": zone, "width": width, "height": height, "tile_width": tile_width, "tile_height": tile_height,
                        "tiles": json.loads(tiles), "layers": layers})
    return entries


def _uri(path):
    if path is None or not path.is_file():
        return None
    return "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode("ascii")


def _minimap_entries(conn, movement):
    """The zones whose place in the world is known, as map_art takes them: with the spots where the characters of the page were."""
    if not conn.execute("PRAGMA table_info(movement_world)").fetchone():
        return {}
    entries = {}
    for zone, instance, north, south, west, east in conn.execute("SELECT zone, instance, north, south, west, east FROM movement_world"):
        if zone not in movement:
            continue
        found, spots = movement[zone], {}
        for ways in found["chars"].values():
            for cells in ways.values():
                for number, seconds in cells.items():
                    spots[number] = spots.get(number, 0) + seconds
        entries[zone] = {"zone": zone, "instance": instance, "north": north, "south": south, "west": west, "east": east,
                         "spots": [((number % found["grid"] + 0.5) / found["grid"], (number // found["grid"] + 0.5) / found["rows"], seconds)
                                   for number, seconds in sorted(spots.items())]}
    return entries


def _extract(entries, areas, art, minimaps, maps_dir, zones_dir, game_dir, product, open_reader):
    """Makes the missing pictures; returns the lines to print. A zone with a minimap needs no painted picture."""
    reader = {} if open_reader is None else {"open_reader": open_reader}
    runs = [map_art.extract_minimaps(list(minimaps.values()), zones_dir, game_dir, product, **reader)]
    painted = [entry for entry in art if entry["zone"] not in minimaps or map_art.minimap_view(zones_dir, minimaps[entry["zone"]]) is None]
    runs += [map_art.extract(entries, maps_dir, game_dir, product, areas=areas, **reader),
             map_art.extract_zones(painted, zones_dir, game_dir, product, **reader)]
    made = sum(len(run.written) + len(run.traced) for run in runs)
    missing = sum(len(run.failed) + len(run.lost) + len(run.partial) for run in runs)
    lines = [t("parse_out_maps", count=made, path=maps_dir)] if made else []
    if missing:
        lines.append(t("parse_note_maps_missing", count=missing))
    lines += [t("parse_warn_maps", error=error) for error in dict.fromkeys(run.error for run in runs if run.error)]
    return lines


def _document(template, payload):
    # '<' as <: valid JSON, and nothing in the data can end the script or open a comment
    return template.replace(DATA_MARKER, json.dumps(payload, ensure_ascii=False, sort_keys=True).replace("<", r"\u003c")).encode("utf-8")


def _put(target, data):
    """Writes the page unless it already is exactly this."""
    try:
        if target.read_bytes() == data:
            return False
    except OSError:
        pass
    wow_icons.write_atomic(target, lambda part: part.write_bytes(data))
    return True


def remove(html_path, keep=()):
    """Removes the map pages of this stats page (those this module writes, nothing else), except the names in `keep`."""
    target, failed = folder(html_path), None
    if target.is_dir():
        for path in sorted(target.iterdir()):
            if PAGE.fullmatch(path.name) and path.name not in keep:
                try:
                    path.unlink()
                except OSError as exc:       # one locked file must not keep the others
                    failed = exc
    if failed:
        raise failed


def forget(html_path, icons_dir):
    """Removes all pages and the minimap files of this stats page, which tell where someone walked; the next build makes them again."""
    try:
        remove(html_path)
    finally:
        if icons_dir:
            map_art.remove_minimaps(Path(icons_dir).parent / "maps" / f"zones-{Path(html_path).stem}")


def write(conn, payload, html_path, icons_dir=None, game_dir=None, product=None, open_reader=None):
    """Brings the map pages up to date for the characters of the stats page (`payload`, page_payload.build_payload: a character kept off the
    page is not in it) and returns ({"href": ...} for the stats page or None without movement, lines to print). `open_reader` is for tests."""
    html_path = Path(html_path)
    keys = [char["key"] for char in payload.get("chars") or []]
    movement = read_movement(conn, set(keys))
    if not movement:
        remove(html_path)
        return None, []
    maps_dir = Path(icons_dir).parent / "maps" if icons_dir else None
    zones_dir = maps_dir / f"zones-{html_path.stem}" if maps_dir else None        # old pictures of a zone are removed: one folder per version
    places, maps = page_payload._places(conn, set(movement))
    names = {zone: name for zone, name in conn.execute("SELECT zone, name FROM zone_defs") if zone in movement}     # there since schema 6
    used = {_way(way) for way, in conn.execute("SELECT DISTINCT way FROM movement")}
    used = [way for way in WAYS if way in used and any(way in ways for zone in movement.values() for ways in zone["chars"].values())]
    areas = page_payload.area_entries(conn, set(movement))
    entries = page_payload.map_entries(conn, maps)
    art = _art_entries(conn, set(movement))
    minimaps = _minimap_entries(conn, movement)
    lines = (_extract(entries, areas, art, minimaps, maps_dir, zones_dir, game_dir, product, open_reader)
             if maps_dir and game_dir and product else [])

    template = (paths.resource_dir() / TEMPLATE).read_text(encoding="utf-8")
    stats = quote(f"../{html_path.name}")
    chars = [{"key": c["key"], "label": c.get("label") or c["key"]} for c in payload.get("chars") or []
             if any(c["key"] in zone["chars"] for zone in movement.values())]
    common = {"lang": payload.get("lang") or "en", "ui": payload.get("ui") or {}, "chars": chars, "ways": used, "stats": stats,
              "app": {"version": app_info.APP_VERSION}}

    outlines = {}
    for area in areas:
        path = map_art.area_path(maps_dir, area) if maps_dir else None
        if path is not None and path.is_file():
            outlines[area["zone"]] = path.read_text(encoding="ascii")
    pictures = {str(entry["map_id"]): _uri(map_art.image_path(maps_dir, entry)) for entry in entries} if maps_dir else {}
    arts = {entry["zone"]: entry for entry in art}

    starts = recording_starts(conn, set(keys))
    stay = read_stay(conn, starts, set(movement))
    spots = read_spots(conn, set(keys), movement)

    listed, written = [], {INDEX}
    for zone, found in sorted(movement.items()):
        name = names.get(zone) or zone
        entry = arts.get(zone)
        mini = map_art.minimap_view(zones_dir, minimaps[zone]) if zone in minimaps and zones_dir else None
        image = _uri(mini["image"]) if mini else _uri(map_art.zone_image(zones_dir, entry)) if entry and zones_dir else None
        width, height = (1002, round(1002 * mini["height"] / mini["width"])) if mini else (
            (entry["width"], entry["height"]) if entry else (1002, 668))
        tiles = [{"left": left, "top": top, "width": wide, "height": high, "src": _uri(path)}
                 for left, top, wide, high, path in (mini["tiles"] if mini else [])]
        page = f"zone-{zone}.html"
        written.add(page)
        totals = {key: {way: sum(cells.values()) for way, cells in ways.items() if cells} for key, ways in found["chars"].items()}
        listed.append({"zone": zone, "name": name, "file": page, "place": places.get(zone), "area": outlines.get(zone),
                       "totals": totals})
        happened = {what: {key: sorted(cells.items()) for key, cells in by_key.items()} for what, by_key in spots.get(zone, {}).items()}
        zone_data = {**common, "spots": happened, "bank": payload.get("bank") or [], "kind": "zone", "name": name, "image": image, "grid": found["grid"], "rows": found["rows"],
                     "width": width, "height": height, "minimap": bool(mini), "tiles": tiles, "stay": stay.get(zone, {}),
                     "cells": {key: {way: sorted(cells.items()) for way, cells in ways.items()} for key, ways in found["chars"].items()}}
        _put(folder(html_path) / page, _document(template, zone_data))

    flights = page_payload._flights(conn, set(keys)) or {"chars": {}, "routes": {}}
    continents = {map_id: {"name": entry.get("name") or map_id, "width": entry.get("width") or 1002, "height": entry.get("height") or 668,
                           "image": pictures.get(map_id)} for map_id, entry in maps.items()}
    index = {**common, "kind": "index", "zones": listed, "maps": continents, "flights": flights,
             "flighttime": read_flight_time(conn, starts)}
    _put(folder(html_path) / INDEX, _document(template, index))
    remove(html_path, keep=written)
    return {"href": quote(f"{folder(html_path).name}/{INDEX}")}, lines
