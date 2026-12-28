#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
# map_art.py
# StatTracker - the outlines of the zones (the game's highlight pictures traced into an SVG path, kept as text in data/maps/) and the pictures of the continents for the map of the stats page: puts the art tiles of a continent (file data ids the addon
# saved) together and keeps the picture as PNG in data/maps/.
#
# Single owner of that folder: the only writer, and the one place that names the files (image_path). The game files are read, never changed,
# with the reader of the item icons (wow_icons.GameFilesReader: local storage only, no network). No texts: extract() returns what happened.
# Fail-soft, the picture is an extra: what cannot be read ends in MapRun.error or MapRun.failed, never in an exception, and the page shows
# the circles on an empty ground.
#
# The storage is opened without a language (locale 0): with all languages CascLib picks variants of a tile that are not installed.
# The file name holds a hash of the tile ids and the size, so a picture that a game patch changed is made again.

import functools
import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path

from game import blp_decode
from game import wow_icons

WIDE = 1100                      # a picture wider than this is taken from a smaller mip level of its tiles
open_game_files = functools.partial(wow_icons.GameFilesReader, locale=0)


@dataclass
class MapRun:
    written: list = field(default_factory=list)       # map ids whose picture was made now
    failed: list = field(default_factory=list)        # map ids whose tiles could not be read
    error: str = None                                 # why the run stopped early; None = it ran through
    traced: list = field(default_factory=list)        # zones whose outline was made now
    lost: list = field(default_factory=list)          # zones whose picture could not be read


def _level(width):
    """The mip level whose picture is at most WIDE wide."""
    level = 0
    while width >> level > WIDE:
        level += 1
    return level


def image_path(maps_dir, entry):
    """The file of the picture of this map (an entry with map_id, width, height, tile_width, tile_height, tiles)."""
    text = json.dumps([entry["width"], entry["height"], entry["tile_width"], entry["tile_height"], list(entry["tiles"])])
    return Path(maps_dir) / f"map-{int(entry['map_id'])}-{hashlib.sha256(text.encode()).hexdigest()[:12]}.png"


def build(entry, read):
    """The PNG of a map, put together from its tiles (row by row, cut to the size of the map), or None when a tile is missing or not a
    texture of the expected size. `read(file id)` gives the bytes or None."""
    level = _level(entry["width"])
    width, height = entry["width"] >> level, entry["height"] >> level
    tile_width, tile_height = entry["tile_width"] >> level, entry["tile_height"] >> level
    if min(width, height, tile_width, tile_height) < 1:
        return None
    columns = -(-entry["width"] // entry["tile_width"])
    picture = bytearray(width * height * 4)
    for index, file_id in enumerate(entry["tiles"]):
        data = read(file_id)
        if data is None:
            return None
        try:
            found_width, found_height, rgba = blp_decode.decode(data, level)
        except blp_decode.BlpError:
            return None
        if (found_width, found_height) != (tile_width, tile_height):
            return None
        left, top = (index % columns) * tile_width, (index // columns) * tile_height
        line = max(0, min(tile_width, width - left)) * 4
        for row in range(max(0, min(tile_height, height - top))):
            start = ((top + row) * width + left) * 4
            picture[start:start + line] = rgba[row * tile_width * 4:row * tile_width * 4 + line]
    return blp_decode.to_png(width, height, bytes(picture))


# ------------------------------------------------------------- the outlines of the zones
DARK, RAMP = 5, 8                # the highlight is a faint glow on black: brighter than DARK + RAMP / 2 belongs to the zone
ROUGH = 1.0                      # how far (in map pixels) the outline may leave the pixels


def area_path(maps_dir, area):
    """The file of the outline of this zone shape (file_id, tex_x, tex_y, x, y, width, height, map_width, map_height)."""
    text = json.dumps([area[key] for key in ("file_id", "tex_x", "tex_y", "x", "y", "width", "height", "map_width", "map_height")])
    return Path(maps_dir) / f"area-{int(area['file_id'])}-{hashlib.sha256(text.encode()).hexdigest()[:12]}.txt"


def _mask(area, rgba, width, height):
    """The pixels of the zone at the size it has on its map, as rows of booleans."""
    columns, rows = round(area["width"] * area["map_width"]), round(area["height"] * area["map_height"])
    if not 0 < columns <= area["map_width"] or not 0 < rows <= area["map_height"]:
        return []
    used_width, used_height = width * area["tex_x"], height * area["tex_y"]

    def bright(x, y):
        at = (min(max(y, 0), height - 1) * width + min(max(x, 0), width - 1)) * 4
        return max(rgba[at], rgba[at + 1], rgba[at + 2])

    mask = []
    for row in range(rows):
        v = (row + 0.5) / rows * used_height - 0.5
        top, down = int(v // 1), v - v // 1
        line = []
        for column in range(columns):
            u = (column + 0.5) / columns * used_width - 0.5
            left, right = int(u // 1), u - u // 1
            value = (bright(left, top) * (1 - right) * (1 - down) + bright(left + 1, top) * right * (1 - down)
                     + bright(left, top + 1) * (1 - right) * down + bright(left + 1, top + 1) * right * down)
            line.append(value > DARK + RAMP / 2)
        mask.append(line)
    return mask


def _loops(mask):
    """The borders between the pixels of the zone and the others, each a closed list of corners."""
    def filled(x, y):
        return 0 <= y < len(mask) and 0 <= x < len(mask[0]) and mask[y][x]

    edges = {}
    for y, line in enumerate(mask):
        for x, inside in enumerate(line):
            if not inside:
                continue
            for missing, start, end in ((not filled(x, y - 1), (x, y), (x + 1, y)), (not filled(x + 1, y), (x + 1, y), (x + 1, y + 1)),
                                        (not filled(x, y + 1), (x + 1, y + 1), (x, y + 1)), (not filled(x - 1, y), (x, y + 1), (x, y))):
                if missing:
                    edges.setdefault(start, []).append(end)
    loops = []
    while edges:
        start = point = next(iter(edges))
        loop = []
        while point in edges:
            loop.append(point)
            following = edges[point].pop()
            if not edges[point]:
                del edges[point]
            point = following
            if point == start:
                break
        loops.append(loop)
    return loops


def _simplify(line):
    """Douglas-Peucker: the corners of an open line that are needed to stay within ROUGH of it."""
    keep = {0, len(line) - 1}
    todo = [(0, len(line) - 1)]
    while todo:
        first, last = todo.pop()
        (ax, ay), (bx, by) = line[first], line[last]
        dx, dy = bx - ax, by - ay
        length = (dx * dx + dy * dy) ** 0.5
        worst, found = ROUGH, None
        for index in range(first + 1, last):
            px, py = line[index]
            off = abs(dy * (px - ax) - dx * (py - ay)) / length if length else ((px - ax) ** 2 + (py - ay) ** 2) ** 0.5
            if off > worst:
                worst, found = off, index
        if found is not None:
            keep.add(found)
            todo += [(first, found), (found, last)]
    return [line[index] for index in sorted(keep)]


def trace(area, data):
    """The SVG path of the zone on its map (in the pixels of the map), or None when the picture cannot be read or shows nothing."""
    try:
        width, height, rgba = blp_decode.decode(data)
    except blp_decode.BlpError:
        return None
    left, top = round(area["x"] * area["map_width"]), round(area["y"] * area["map_height"])
    parts = []
    for loop in _loops(_mask(area, rgba, width, height)):
        corners = _simplify(loop + loop[:1])[:-1]
        if len(corners) >= 3:
            parts.append("M" + "L".join(f"{left + x} {top + y}" for x, y in corners) + "Z")
    return "".join(parts) or None


def extract(entries, maps_dir, game_dir, product, open_reader=open_game_files, areas=()):
    """Makes the pictures that `entries` (maps of the database) do not have yet. The storage is only opened when one is missing.
    `open_reader(game_dir, product)` gives an object with read(id) and close(); tests give their own. Returns a MapRun, never raises for
    what can go wrong with the installation or the folder."""
    run = MapRun()
    missing = [entry for entry in entries if not image_path(maps_dir, entry).is_file()]
    shapes = [area for area in areas if not area_path(maps_dir, area).is_file()]
    if not missing and not shapes:
        return run
    try:
        reader = open_reader(game_dir, product)
    except wow_icons.IconError as exc:
        run.error = str(exc)
        return run
    try:
        for entry in missing:
            try:
                png = build(entry, reader.read)
            except wow_icons.IconError:          # one file that cannot be read costs its map only
                png = None
            if png is None:
                run.failed.append(entry["map_id"])
                continue
            target = image_path(maps_dir, entry)
            wow_icons.write_atomic(target, lambda part: part.write_bytes(png))
            run.written.append(entry["map_id"])
        for area in shapes:
            try:
                data = reader.read(area["file_id"])
                path = None if data is None else trace(area, data)
            except wow_icons.IconError:
                path = None
            if path is None:
                run.lost.append(area["zone"])
                continue
            wow_icons.write_atomic(area_path(maps_dir, area), lambda part: part.write_bytes(path.encode("ascii")))
            run.traced.append(area["zone"])
    except OSError as exc:
        run.error = f"the maps folder {maps_dir} is not writable ({exc})"
    finally:
        reader.close()
    return run
