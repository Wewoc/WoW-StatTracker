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
import re
import struct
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
    partial: list = field(default_factory=list)       # zones whose picture lacks discovered parts (extract_zones)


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


def _tiles(entry, read):
    """(width, height, RGBA, mip level) of a map put together from its tiles (row by row, cut to the size of the map), or None when a tile is
    missing or not a texture of the expected size. `read(file id)` gives the bytes or None."""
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
    return width, height, picture, level


def build(entry, read):
    """The PNG of a map from its tiles (_tiles), or None."""
    made = _tiles(entry, read)
    if made is None:
        return None
    width, height, picture, _level_used = made
    return blp_decode.to_png(width, height, bytes(picture))


# ------------------------------------------------------------- the pictures of the zones
# The art tiles of a zone map are only its ground (in most zones empty parchment); what the land looks like comes as the parts a character has
# discovered, each made of its own textures and laid over the ground with their alpha. An entry: zone ("m<uiMapID>"), the fields of a map and
# layers = [{x, y, width, height, files}] in the pixels of the map.

def zone_path(zones_dir, entry):
    """The file of the picture of this zone with exactly these parts."""
    layers = sorted([p["x"], p["y"], p["width"], p["height"], list(p["files"])] for p in entry["layers"])
    text = json.dumps([entry["width"], entry["height"], entry["tile_width"], entry["tile_height"], list(entry["tiles"]), layers])
    return Path(zones_dir) / f"zone-{entry['zone']}-{hashlib.sha256(text.encode()).hexdigest()[:12]}.png"


def zone_image(zones_dir, entry):
    """The picture there is for this zone: the whole one, else the one that lacks parts, else None."""
    whole = zone_path(zones_dir, entry)
    for path in (whole, whole.with_suffix(".partial.png")):
        if path.is_file():
            return path
    return None


def _lay(picture, width, height, rgba, tex_width, left, top, wide, high):
    """Lays the upper left `wide` x `high` pixels of a texture over the picture at left/top, by the alpha of the texture."""
    wide, high = min(wide, width - left), min(high, height - top)
    for row in range(max(0, high)):
        source, target = row * tex_width * 4, ((top + row) * width + left) * 4
        for _ in range(max(0, wide)):
            alpha = rgba[source + 3]
            if alpha == 255:
                picture[target:target + 3] = rgba[source:source + 3]
                picture[target + 3] = 255
            elif alpha:
                keep = 255 - alpha
                for channel in range(3):
                    picture[target + channel] = (rgba[source + channel] * alpha + picture[target + channel] * keep) // 255
                picture[target + 3] = max(alpha, picture[target + 3])
            source += 4
            target += 4


def build_zone(entry, read):
    """(PNG, number of textures of discovered parts that could not be used), or None when the ground cannot be put together. `read` may raise
    wow_icons.IconError for one file."""
    made = _tiles(entry, read)
    if made is None:
        return None
    width, height, picture, level = made
    tile_width, tile_height = entry["tile_width"], entry["tile_height"]
    bad = 0
    for part in sorted(entry["layers"], key=lambda p: (p["y"], p["x"], p["width"], p["height"])):
        across = -(-part["width"] // tile_width)
        for index, file_id in enumerate(part["files"]):
            left, top = (index % across) * tile_width, (index // across) * tile_height
            wide, high = min(tile_width, part["width"] - left), min(tile_height, part["height"] - top)
            if wide <= 0 or high <= 0:
                continue
            try:
                data = read(file_id)
                if data is None:
                    bad += 1
                    continue
                tex_width, tex_height, rgba = blp_decode.decode(data, level)
            except (blp_decode.BlpError, wow_icons.IconError):
                bad += 1
                continue
            _lay(picture, width, height, rgba, tex_width, (part["x"] + left) >> level, (part["y"] + top) >> level,
                 min(wide >> level, tex_width), min(high >> level, tex_height))
    return blp_decode.to_png(width, height, bytes(picture)), bad


def _drop_old(zones_dir, zone, keep):
    """Removes the other pictures of this zone: made from fewer discovered parts or older art. One that cannot be removed stays."""
    for path in Path(zones_dir).glob(f"zone-{zone}-*.png"):
        if path != keep:
            try:
                path.unlink()
            except OSError:
                pass


def extract_zones(entries, zones_dir, game_dir, product, open_reader=open_game_files):
    """Makes the zone pictures that `entries` do not have yet. `zones_dir` belongs to ONE game version (old pictures of a zone are removed
    there). A picture that lacks parts is written as ".partial.png" and made again in the next run. Returns a MapRun like extract():
    written, partial and failed name zones."""
    run = MapRun()
    missing = [entry for entry in entries if re.fullmatch(r"m[0-9]+", entry["zone"]) and not zone_path(zones_dir, entry).is_file()]
    if not missing:
        return run
    try:
        reader = open_reader(game_dir, product)
    except wow_icons.IconError as exc:
        run.error = str(exc)
        return run
    try:
        for entry in missing:
            try:
                made = build_zone(entry, reader.read)
            except wow_icons.IconError:
                made = None
            if made is None:
                run.failed.append(entry["zone"])
                continue
            png, bad = made
            target = zone_path(zones_dir, entry)
            if bad:
                target = target.with_suffix(".partial.png")
                run.partial.append(entry["zone"])
            else:
                run.written.append(entry["zone"])
            wow_icons.write_atomic(target, lambda part: part.write_bytes(png))
            _drop_old(zones_dir, entry["zone"], target)
    except OSError as exc:
        run.error = f"the maps folder {zones_dir} is not writable ({exc})"
    finally:
        reader.close()
    return run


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


# ------------------------------------------------------------- the minimap of a zone
# The game keeps the minimap of a continent as tiles of TILE_YARDS, 64 x 64 of them; the file of every tile is listed in the chunk MAID of the
# WDT of the continent. An entry: zone, instance (the continent), north, south, west, east (the edges of the zone map in the yards of the game
# world, x grows to the north and y to the west) and spots = [(u, v, seconds)], where the character was, as fractions of the zone map.
# Kept per zone: an overview of the whole zone, a manifest "mini-<zone>.json", and sharp tiles "tile-<file id>.png" where the character was.

WDT = {0: 775971, 1: 782779}     # instance -> file data id of the WDT: Eastern Kingdoms, Kalimdor (both read in Retail and Forever)
TILE_YARDS = 1600 / 3
TILE_PIXELS = 512                # the side of a minimap tile of the game
BASE_PIXELS = 128                # the side of a tile in the overview
BASE_SIDE = 3072                 # an overview wider or higher than this gets half as many pixels per tile
SHARP_PIXELS = 256               # the side of a sharp tile
SHARP_MAX = 60                   # sharp tiles of one zone: more would make its page too large
SPAN_MAX = 32                    # tiles across a zone


def _span(entry):
    """(x0, x1, y0, y1) of the zone in tile units (x grows east, y south), or None when this is no place this module can show."""
    x0, x1 = 32 - entry["west"] / TILE_YARDS, 32 - entry["east"] / TILE_YARDS
    y0, y1 = 32 - entry["north"] / TILE_YARDS, 32 - entry["south"] / TILE_YARDS
    if entry["instance"] not in WDT or not (0 <= x0 < x1 <= 64 and 0 <= y0 < y1 <= 64) or max(x1 - x0, y1 - y0) > SPAN_MAX:
        return None
    return x0, x1, y0, y1


def _inside(span):
    """The tiles the zone touches."""
    x0, x1, y0, y1 = span
    return [(x, y) for y in range(int(y0), min(63, int(y1)) + 1) for x in range(int(x0), min(63, int(x1)) + 1)]


def sharp_tiles(entry):
    """The tiles that are kept sharp: those with the most time of the character first, then their neighbours, at most SHARP_MAX."""
    span = _span(entry)
    if span is None:
        return []
    x0, x1, y0, y1 = span
    inside, walked = set(_inside(span)), {}
    for u, v, seconds in entry["spots"]:
        spot = (int(x0 + u * (x1 - x0)), int(y0 + v * (y1 - y0)))
        walked[spot] = walked.get(spot, 0) + seconds
    wanted = sorted((spot for spot in walked if spot in inside), key=lambda spot: (-walked[spot], spot))
    near = sorted({(x + dx, y + dy) for x, y in wanted for dx in (-1, 0, 1) for dy in (-1, 0, 1)} & inside - set(wanted))
    return (wanted + near)[:SHARP_MAX]


def _stamp(game_dir):
    """Changes with a game patch: what was made before is made again then."""
    try:
        return hashlib.sha256((Path(game_dir) / ".build.info").read_bytes()).hexdigest()[:12]
    except OSError:
        return ""


def _key(entry):
    return [entry["instance"], entry["north"], entry["south"], entry["west"], entry["east"]]


def _manifest(zones_dir, entry):
    """The manifest of this zone if it belongs to this place, else None."""
    try:
        found = json.loads((Path(zones_dir) / f"mini-{entry['zone']}.json").read_text(encoding="utf-8"))
        return found if found["key"] == _key(entry) and (Path(zones_dir) / found["base"]).is_file() else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def minimap_view(zones_dir, entry):
    """What there is of the minimap of this zone: {"image": path, "width", "height" (of the overview), "tiles": [(left, top, width, height,
    path)] as fractions of the zone map}, or None."""
    found, span = _manifest(zones_dir, entry), _span(entry)
    if found is None or span is None:
        return None
    x0, x1, y0, y1 = span
    tiles = []
    for x, y in sharp_tiles(entry):                   # only where the characters of this page were, not all that is cached
        file = found["tiles"].get(f"{x},{y}")
        if file and (Path(zones_dir) / file).is_file():
            tiles.append(((x - x0) / (x1 - x0), (y - y0) / (y1 - y0), 1 / (x1 - x0), 1 / (y1 - y0), Path(zones_dir) / file))
    return {"image": Path(zones_dir) / found["base"], "width": found["width"], "height": found["height"], "tiles": tiles}


def _wdt_tiles(data):
    """{(x, y): file data id of the minimap tile} out of a WDT file."""
    tiles, at = {}, 0
    while at + 8 <= len(data):
        magic, size = data[at:at + 4][::-1], struct.unpack_from("<I", data, at + 4)[0]
        if magic == b"MAID" and size >= 64 * 64 * 32 and at + 8 + 64 * 64 * 32 <= len(data):
            for index in range(64 * 64):
                file_id = struct.unpack_from("<I", data, at + 8 + index * 32 + 28)[0]       # the eighth of the eight files of a square
                if file_id:
                    tiles[index % 64, index // 64] = file_id
        at += 8 + size
    return tiles


def _tile(read, file_id, decode):
    """(side, RGBA) of a minimap tile, or None."""
    try:
        data = None if file_id is None else read(file_id)
        if data is None:
            return None
        width, height, rgba = decode(data)
    except (blp_decode.BlpError, wow_icons.IconError):
        return None
    return (width, rgba) if width == height else None


def _overview(span, tiles, read):
    """(width, height, PNG) of the whole zone, or None when not one tile can be read."""
    x0, x1, y0, y1 = span
    pixels = BASE_PIXELS if max(x1 - x0, y1 - y0) * BASE_PIXELS <= BASE_SIDE else BASE_PIXELS // 2
    width, height = round((x1 - x0) * pixels), round((y1 - y0) * pixels)
    picture, found = bytearray(width * height * 4), False
    for x, y in _inside(span):
        tile = _tile(read, tiles.get((x, y)), blp_decode.decode_small)
        if tile is None or tile[0] != BASE_PIXELS:
            continue
        found, rgba, step = True, memoryview(tile[1]).cast("I"), BASE_PIXELS // pixels
        left, top = round((x - x0) * pixels), round((y - y0) * pixels)
        first, last = max(0, -left), min(pixels, width - left)
        for row in range(max(0, -top), min(pixels, height - top)):
            line = rgba[row * step * BASE_PIXELS:(row * step + 1) * BASE_PIXELS:step][first:last].tobytes()
            start = ((top + row) * width + left + first) * 4
            picture[start:start + len(line)] = line
    return (width, height, blp_decode.to_png(width, height, bytes(picture))) if found else None


def _sharp(read, file_id):
    """The PNG of one tile at SHARP_PIXELS, or None."""
    tile = _tile(read, file_id, blp_decode.decode)
    if tile is None or tile[0] != TILE_PIXELS:
        return None
    rgba, step = bytearray(tile[1]), TILE_PIXELS // SHARP_PIXELS
    rgba[3::4] = b"\xff" * (len(rgba) // 4)                # the alpha of a minimap tile is no transparency
    pixels = memoryview(bytes(rgba)).cast("I")
    small = b"".join(pixels[y * step * TILE_PIXELS:(y * step + 1) * TILE_PIXELS:step].tobytes() for y in range(SHARP_PIXELS))
    return blp_decode.to_png(SHARP_PIXELS, SHARP_PIXELS, small)


def remove_minimaps(zones_dir):
    """Removes the overviews, the manifests and the sharp tiles in this folder; the pictures of discovered terrain stay."""
    zones_dir = Path(zones_dir)
    for pattern in ("mini-*.png", "mini-*.json", "tile-*.png"):
        for path in zones_dir.glob(pattern):
            path.unlink(missing_ok=True)


def extract_minimaps(entries, zones_dir, game_dir, product, open_reader=open_game_files):
    """Makes what is missing of the minimaps of these zones; the storage is only opened when something is. `zones_dir` belongs to ONE game
    version. Returns a MapRun: written and failed name zones."""
    run, zones_dir, stamp = MapRun(), Path(zones_dir), _stamp(game_dir)
    todo = []
    for entry in entries:
        span = _span(entry)
        if span is None or not re.fullmatch(r"m[0-9]+", entry["zone"]):
            continue
        found = _manifest(zones_dir, entry)
        if found is not None and found.get("stamp") != stamp:
            found = None
        if found is None or any(f"{x},{y}" not in found["tiles"] for x, y in sharp_tiles(entry)):
            todo.append((entry, span, found))
    if not todo:
        return run
    try:
        reader = open_reader(game_dir, product)
    except wow_icons.IconError as exc:
        run.error = str(exc)
        return run
    lists = {}
    try:
        for entry, span, found in todo:
            instance = entry["instance"]
            if instance not in lists:
                try:
                    lists[instance] = _wdt_tiles(reader.read(WDT[instance]) or b"")
                except wow_icons.IconError:
                    lists[instance] = {}
            tiles = lists[instance]
            if found is None:
                made = _overview(span, tiles, reader.read)
                if made is None:
                    run.failed.append(entry["zone"])
                    continue
                width, height, png = made
                name = f"mini-{entry['zone']}-{hashlib.sha256(json.dumps([_key(entry), stamp]).encode()).hexdigest()[:12]}.png"
                wow_icons.write_atomic(zones_dir / name, lambda part: part.write_bytes(png))
                for old in zones_dir.glob(f"mini-{entry['zone']}-*.png"):
                    if old.name != name:
                        old.unlink(missing_ok=True)
                found = {"key": _key(entry), "stamp": stamp, "base": name, "width": width, "height": height, "tiles": {}}
            for x, y in sharp_tiles(entry):
                if f"{x},{y}" in found["tiles"]:
                    continue
                file_id = tiles.get((x, y))
                name = f"tile-{file_id}{'-' + stamp if stamp else ''}.png"      # a patch of the game makes it again
                if file_id is not None and not (zones_dir / name).is_file():
                    png = _sharp(reader.read, file_id)
                    if png is None:
                        file_id = None
                    else:
                        wow_icons.write_atomic(zones_dir / name, lambda part: part.write_bytes(png))
                        for old in [zones_dir / f"tile-{file_id}.png", *zones_dir.glob(f"tile-{file_id}-*.png")]:
                            if old.name != name:
                                old.unlink(missing_ok=True)
                found["tiles"][f"{x},{y}"] = name if file_id is not None else None       # None: the game has none, not asked again
            text = json.dumps(found, sort_keys=True).encode("ascii")
            wow_icons.write_atomic(zones_dir / f"mini-{entry['zone']}.json", lambda part: part.write_bytes(text))
            run.written.append(entry["zone"])
    except OSError as exc:
        run.error = f"the maps folder {zones_dir} is not writable ({exc})"
    finally:
        reader.close()
    return run
