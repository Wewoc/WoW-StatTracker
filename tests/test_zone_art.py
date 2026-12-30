# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
"""The pictures of the zones (game/map_art): the ground from the art tiles with the discovered parts laid over it."""

import struct

from game import map_art, wow_icons
from test_blp_decode import dxt1
from test_map_block import BLUE, RED, Reader, png_pixel, solid

GREEN = 0x07E0


def entry(layers=(), **more):
    return {"zone": "m1413", "width": 12, "height": 8, "tile_width": 8, "tile_height": 8, "tiles": [1, 2], "layers": list(layers), **more}


def part(x, y, width, height, *files):
    return {"x": x, "y": y, "width": width, "height": height, "files": list(files)}


def files(**more):
    return {1: solid(8, 8, BLUE), 2: solid(8, 8, BLUE), 3: solid(8, 8, RED), 4: solid(8, 8, GREEN), **more}


def test_a_part_is_laid_over_the_ground_and_cut_to_its_size():
    png, bad = map_art.build_zone(entry([part(2, 1, 4, 4, 3)]), files().get)
    assert bad == 0 and struct.unpack(">II", png[16:24]) == (12, 8)
    assert png_pixel(png, 2, 1) == (255, 0, 0) and png_pixel(png, 5, 4) == (255, 0, 0)
    assert png_pixel(png, 1, 1) == (0, 0, 255) and png_pixel(png, 6, 4) == (0, 0, 255) and png_pixel(png, 2, 5) == (0, 0, 255)


def test_a_part_of_several_textures_goes_row_by_row_and_over_the_edge_is_cut():
    png, bad = map_art.build_zone(entry([part(2, 0, 12, 8, 3, 4)]), files().get)
    assert bad == 0 and png_pixel(png, 9, 0) == (255, 0, 0) and png_pixel(png, 10, 0) == (0, 255, 0) and png_pixel(png, 11, 7) == (0, 255, 0)


def test_a_transparent_texture_leaves_the_ground():
    from test_blp_decode import blp2
    clear = blp2(8, 8, dxt1(0, RED, [3] * 16) * 4, alpha_depth=1)
    png, _bad = map_art.build_zone(entry([part(0, 0, 8, 8, 9)]), (files() | {9: clear}).get)
    assert png_pixel(png, 3, 3) == (0, 0, 255)


def test_the_picture_is_made_once_and_again_with_more_discovered_and_the_old_one_goes(tmp_path):
    reader = Reader(files())
    first = entry([part(0, 0, 4, 4, 3)])
    run = map_art.extract_zones([first], tmp_path, "game", "wow", lambda *a: reader)
    assert run.written == ["m1413"] and reader.closed and map_art.zone_image(tmp_path, first) == map_art.zone_path(tmp_path, first)
    again = map_art.extract_zones([first], tmp_path, "game", "wow", lambda *a: (_ for _ in ()).throw(AssertionError("opened again")))
    assert again.written == []
    other = entry([part(0, 0, 4, 4, 3)], zone="m141")
    map_art.extract_zones([other], tmp_path, "game", "wow", lambda *a: Reader(files()))
    more = entry([part(0, 0, 4, 4, 3), part(4, 0, 4, 4, 4)])
    map_art.extract_zones([more], tmp_path, "game", "wow", lambda *a: Reader(files()))
    assert sorted(p.name for p in tmp_path.iterdir()) == sorted([map_art.zone_path(tmp_path, more).name, map_art.zone_path(tmp_path, other).name])


def test_the_order_of_the_parts_does_not_change_the_name(tmp_path):
    a, b = part(0, 0, 4, 4, 3), part(4, 0, 4, 4, 4)
    assert map_art.zone_path(tmp_path, entry([a, b])) == map_art.zone_path(tmp_path, entry([b, a]))


def test_a_part_that_cannot_be_read_makes_a_partial_picture_that_is_made_again(tmp_path):
    zone = entry([part(0, 0, 4, 4, 3), part(4, 0, 4, 4, 99)])
    run = map_art.extract_zones([zone], tmp_path, "game", "wow", lambda *a: Reader(files(**{}) | {99: wow_icons.IconError("x")}))
    assert run.partial == ["m1413"] and run.written == [] and map_art.zone_image(tmp_path, zone).name.endswith(".partial.png")
    run = map_art.extract_zones([zone], tmp_path, "game", "wow", lambda *a: Reader(files() | {99: solid(8, 8, GREEN)}))
    assert run.written == ["m1413"] and [p.name for p in tmp_path.iterdir()] == [map_art.zone_path(tmp_path, zone).name]


def test_without_the_ground_there_is_no_picture_and_other_zones_go_on(tmp_path):
    broken, fine, strange = entry(zone="m1", tiles=[50, 2]), entry(zone="m2"), entry(zone="../x")
    run = map_art.extract_zones([broken, fine, strange], tmp_path, "game", "wow", lambda *a: Reader(files()))
    assert run.failed == ["m1"] and run.written == ["m2"] and map_art.zone_image(tmp_path, broken) is None
    assert [p.name for p in tmp_path.iterdir()] == [map_art.zone_path(tmp_path, fine).name]


def test_a_storage_that_cannot_be_opened_is_reported(tmp_path):
    def closed(*a):
        raise wow_icons.IconError("no storage")
    assert map_art.extract_zones([entry()], tmp_path, "game", "wow", closed).error == "no storage"
