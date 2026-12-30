# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
"""The minimap on the zone pages: the place of a zone in the world (import), the tiles listed in the WDT, the pictures made of them (map_art)
and what the page gets (move_map)."""

import struct

import pytest

from game import blp_decode, map_art, wow_icons
from store import importer
from test_blp_decode import blp2, dxt1
from test_map_block import BLUE, RED, Reader, png_pixel
from test_move_map import conn, data_of, write                                   # noqa: F401  (conn is a fixture)

Y = map_art.TILE_YARDS
GREEN = 0x07E0


def tile(color):
    return blp2(512, 512, dxt1(color, color, [0] * 16) * (128 * 128))


def wdt(tiles):
    """A WDT with a chunk before MAID; `tiles`: {(x, y): file id}."""
    table = bytearray(64 * 64 * 32)
    for (x, y), file_id in tiles.items():
        struct.pack_into("<I", table, (y * 64 + x) * 32 + 28, file_id)
    return b"REVM" + struct.pack("<II", 4, 18) + b"DIAM" + struct.pack("<I", len(table)) + bytes(table)


def entry(spots=((0.25, 0.25, 5),), **more):
    """A zone of 2 x 2 tiles whose upper left one is tile 30/31."""
    return {"zone": "m1413", "instance": 1, "west": 2 * Y, "east": 0.0, "north": Y, "south": -Y, "spots": list(spots), **more}


def files(**more):
    return {map_art.WDT[1]: wdt({(30, 31): 1, (31, 31): 2, (30, 32): 3}), 1: tile(RED), 2: tile(BLUE), 3: tile(GREEN), **more}


def extract(tmp_path, zone, found=None):
    return map_art.extract_minimaps([zone], tmp_path, "game", "wow", lambda *a: Reader(found or files()))


def test_the_small_decoding_is_a_quarter_of_the_size_with_the_colors_of_the_blocks():
    width, height, rgba = blp_decode.decode_small(tile(RED))
    assert (width, height, len(rgba)) == (128, 128, 128 * 128 * 4) and rgba[:4] == bytes((255, 0, 0, 255))


def test_the_overview_holds_every_tile_and_a_missing_one_stays_empty(tmp_path):
    zone = entry()
    run = extract(tmp_path, zone)
    assert run.written == ["m1413"]
    view = map_art.minimap_view(tmp_path, zone)
    assert (view["width"], view["height"]) == (256, 256)
    png = view["image"].read_bytes()
    assert png_pixel(png, 5, 5) == (255, 0, 0) and png_pixel(png, 200, 5) == (0, 0, 255) and png_pixel(png, 5, 200) == (0, 255, 0)
    assert png_pixel(png, 200, 200) == (0, 0, 0)


def test_an_overview_of_a_zone_that_starts_inside_a_tile_is_cut_there(tmp_path):
    zone = entry(west=1.5 * Y, east=0.5 * Y)                          # half of tile 30 and half of tile 31
    extract(tmp_path, zone)
    view = map_art.minimap_view(tmp_path, zone)
    png = view["image"].read_bytes()
    assert view["width"] == 128 and png_pixel(png, 10, 5) == (255, 0, 0) and png_pixel(png, 100, 5) == (0, 0, 255)


def test_the_sharp_tiles_are_those_walked_and_their_neighbours_the_busiest_first(monkeypatch):
    zone = entry([(0.75, 0.25, 9), (0.25, 0.25, 1)])
    assert map_art.sharp_tiles(zone)[:2] == [(31, 31), (30, 31)] and set(map_art.sharp_tiles(zone)) >= {(30, 32), (31, 32)}
    monkeypatch.setattr(map_art, "SHARP_MAX", 1)
    assert map_art.sharp_tiles(zone) == [(31, 31)]


def test_a_sharp_tile_lies_where_it_belongs(tmp_path):
    zone = entry()
    extract(tmp_path, zone)
    tiles = map_art.minimap_view(tmp_path, zone)["tiles"]
    assert len(tiles) == 3
    by_name = {t[4].name: t[:4] for t in tiles}
    assert by_name["tile-2.png"] == (0.5, 0.0, 0.5, 0.5) and by_name["tile-3.png"] == (0.0, 0.5, 0.5, 0.5)
    assert struct.unpack(">II", tiles[0][4].read_bytes()[16:24]) == (256, 256)


def test_a_tile_of_a_character_who_is_not_on_the_page_is_not_shown(tmp_path):
    wide = entry(west=8 * Y, spots=[(0.01, 0.25, 5), (0.9, 0.25, 5)])
    extract(tmp_path, wide, files(**{}) | {map_art.WDT[1]: wdt({(24, 31): 1, (31, 31): 2})})
    assert len(map_art.minimap_view(tmp_path, wide)["tiles"]) == 2
    assert len(map_art.minimap_view(tmp_path, {**wide, "spots": wide["spots"][:1]})["tiles"]) == 1
    assert map_art.minimap_view(tmp_path, {**wide, "spots": []})["tiles"] == []


def test_nothing_is_opened_again_until_the_character_reaches_a_new_tile_or_the_game_was_patched(tmp_path):
    wide = entry(west=8 * Y, spots=[(0.01, 0.25, 5)])
    extract(tmp_path, wide)
    closed = lambda *a: pytest.fail("opened again")
    assert map_art.extract_minimaps([wide], tmp_path, "game", "wow", closed).written == []
    further = entry(west=8 * Y, spots=[(0.01, 0.25, 5), (0.9, 0.25, 5)])
    assert extract(tmp_path, further).written == ["m1413"]
    (tmp_path / "game").mkdir()
    (tmp_path / "game" / ".build.info").write_text("new build", encoding="utf-8")
    run = map_art.extract_minimaps([further], tmp_path, tmp_path / "game", "wow", lambda *a: Reader({
        map_art.WDT[1]: wdt({(24, 31): 4}), 4: tile(GREEN)}))
    assert run.written == ["m1413"] and len(list(tmp_path.glob("mini-m1413-*.png"))) == 1
    assert [t[4].name.count("-") for t in map_art.minimap_view(tmp_path, further)["tiles"]] == [2]       # made again, with the new build in the name


def test_another_continent_no_readable_tile_or_a_closed_storage_give_no_minimap(tmp_path):
    assert map_art.extract_minimaps([entry(instance=530)], tmp_path, "game", "wow", lambda *a: pytest.fail("opened")).written == []
    assert extract(tmp_path, entry(), {map_art.WDT[1]: wdt({})}).failed == ["m1413"] and map_art.minimap_view(tmp_path, entry()) is None
    def closed(*a):
        raise wow_icons.IconError("no storage")
    assert map_art.extract_minimaps([entry()], tmp_path, "game", "wow", closed).error == "no storage"


def test_the_manifest_of_another_place_is_not_used(tmp_path):
    extract(tmp_path, entry())
    assert map_art.minimap_view(tmp_path, entry(north=2 * Y)) is None


@pytest.mark.parametrize("world", [None, {}, {"instance": 1, "north": 1, "south": 2, "west": 5, "east": 1},
                                   {"instance": 1, "north": 2, "south": 1, "west": 1e9, "east": 1}, {"instance": -1, "north": 2, "south": 1, "west": 5, "east": 1}])
def test_a_place_that_is_none_is_not_stored(world):
    assert importer._world_row(world) is None


def test_the_zone_page_shows_the_minimap_and_the_painted_map_without_a_place(conn, tmp_path):      # noqa: F811
    art = {"m1413": {"width": 16, "height": 8, "tileWidth": 8, "tileHeight": 8, "tiles": {1: 1, 2: 2},
                     "world": {"instance": 1, "north": Y, "south": -Y, "west": 2 * Y, "east": 0}}}
    importer.import_moves(conn, {"version": 1, "source": "100-000001", "chars": {}, "art": art})
    found = files()
    found[1], found[2] = tile(RED), tile(BLUE)
    write(conn, tmp_path, game_dir="game", product="wow", open_reader=lambda *a: Reader(found))
    page = data_of(tmp_path / "stats_map" / "zone-m1413.html")
    assert page["minimap"] and (page["width"], page["height"]) == (1002, 1002) and page["tiles"]
    assert all(t["src"].startswith("data:image/png;base64,") for t in page["tiles"])
    assert not list((tmp_path / "maps" / "zones-stats").glob("zone-m1413-*"))          # no painted picture is made for it
    other = data_of(tmp_path / "stats_map" / "zone-m99.html")
    assert not other["minimap"] and other["tiles"] == []


def test_a_zone_with_a_minimap_is_not_painted_and_one_without_is(conn, tmp_path, monkeypatch):      # noqa: F811
    picture = {"width": 16, "height": 8, "tileWidth": 8, "tileHeight": 8, "tiles": {1: 1, 2: 2}}
    place = {"instance": 1, "north": Y, "south": -Y, "west": 2 * Y, "east": 0}
    importer.import_moves(conn, {"version": 1, "source": "100-000001", "chars": {},
                                 "art": {"m1413": {**picture, "world": place}, "m99": picture}})
    painted = []
    real = map_art.extract_zones
    monkeypatch.setattr(map_art, "extract_zones", lambda entries, *a, **k: (painted.extend(e["zone"] for e in entries), real(entries, *a, **k))[1])
    found = files()
    found[1], found[2] = tile(RED), tile(BLUE)
    write(conn, tmp_path, game_dir="game", product="wow", open_reader=lambda *a: Reader(found))
    assert "m99" in painted and "m1413" not in painted
