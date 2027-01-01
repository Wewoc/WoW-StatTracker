# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
"""The map of the stats page: the pictures put together from the tiles (game/map_art), the data (page_payload, outputs) and the block "Map"."""

import json
import re
import struct

import pytest

from core import i18n
from game import blp_decode, map_art, wow_icons
from pages import outputs, page_payload
from pages.blocks import layout, zone_map
from pages.blocks.view import View
from store import db_schema, importer
from test_blp_decode import blp2, dxt1

RED, BLUE = 0xF800, 0x001F


# ---------------------------------------------------------------- the pictures
def solid(width, height, color):
    return blp2(width, height, dxt1(color, 0, [0] * 16) * ((width // 4) * (height // 4)))


def entry(**more):
    return {"map_id": 7, "width": 12, "height": 8, "tile_width": 8, "tile_height": 8, "tiles": [1, 2], **more}


def png_pixel(png, x, y):
    width = struct.unpack(">I", png[16:20])[0]
    start = png.index(b"IDAT") + 4
    length = struct.unpack(">I", png[start - 8:start - 4])[0]
    import zlib
    raw = zlib.decompress(png[start:start + length])
    at = y * (width * 4 + 1) + 1 + x * 4
    return tuple(raw[at:at + 3])


def test_a_map_is_put_together_from_its_tiles_and_cut_to_its_size():
    files = {1: solid(8, 8, RED), 2: solid(8, 8, BLUE)}
    png = map_art.build(entry(), files.get)
    assert struct.unpack(">II", png[16:24]) == (12, 8)
    assert png_pixel(png, 7, 7) == (255, 0, 0) and png_pixel(png, 8, 0) == (0, 0, 255) and png_pixel(png, 11, 7) == (0, 0, 255)


@pytest.mark.parametrize("files", [{1: solid(8, 8, RED)}, {1: solid(8, 8, RED), 2: b"junk"}, {1: solid(8, 8, RED), 2: solid(4, 4, BLUE)}])
def test_a_missing_or_wrong_tile_gives_no_picture(files):
    assert map_art.build(entry(), files.get) is None


def test_a_wide_map_is_taken_from_a_smaller_mip_level():
    assert [map_art._level(w) for w in (1002, 1100, 1101, 3840)] == [0, 0, 1, 2]
    big, small = dxt1(RED, 0, [0] * 16) * 4, dxt1(BLUE, 0, [0] * 16)
    data = bytearray(blp2(8, 8, big + small, size=len(big)))
    struct.pack_into("<I", data, blp_decode.OFFSETS_AT + 4, 0x94 + 1024 + len(big))
    struct.pack_into("<I", data, blp_decode.SIZES_AT + 4, len(small))
    assert blp_decode.decode(bytes(data), 1)[:2] == (4, 4) and blp_decode.decode(bytes(data), 1)[2][:3] == bytes((0, 0, 255))
    assert blp_decode.decode(bytes(data))[:2] == (8, 8)
    with pytest.raises(blp_decode.BlpError):
        blp_decode.decode(bytes(data), 2)                       # 2 x 2 is no whole block


class Reader:
    def __init__(self, files):
        self.files, self.closed = files, False

    def read(self, file_id):
        found = self.files.get(file_id)
        if isinstance(found, Exception):
            raise found
        return found

    def close(self):
        self.closed = True


def test_a_picture_is_read_once_and_a_broken_map_costs_only_itself(tmp_path):
    reader = Reader({1: solid(8, 8, RED), 2: solid(8, 8, BLUE), 3: wow_icons.IconError("x")})
    opened = []
    run = map_art.extract([entry(map_id=1, tiles=[3, 2]), entry()], tmp_path, "game", "wow", lambda *a: opened.append(a) or reader)
    assert (run.written, run.failed, run.error) == ([7], [1], None) and reader.closed
    assert map_art.image_path(tmp_path, entry()).is_file() and not list(tmp_path.glob("*.part"))
    again = map_art.extract([entry()], tmp_path, "game", "wow", lambda *a: pytest.fail("opened again"))
    assert again.written == [] and len(opened) == 1
    assert map_art.image_path(tmp_path, entry(tiles=[2, 1])) != map_art.image_path(tmp_path, entry())     # new tiles, new file


def test_a_storage_that_cannot_be_opened_is_reported(tmp_path):
    def closed(*_):
        raise wow_icons.IconError("no storage")
    assert map_art.extract([entry()], tmp_path, "game", "wow", closed).error == "no storage"


def test_the_game_files_are_opened_without_a_language():
    assert map_art.open_game_files.keywords == {"locale": 0}


# ---------------------------------------------------------------- the data
RECORDS = [{"key": "A-", "start": 100, "stop": 200, "zones": {"m1": {"time": 400, "gather": {"herb": {"nodes": 1, "items": {5: 9}}}},
                                                             "taxi": {"time": 60}}},
           {"key": "B-", "start": 100, "stop": 200, "zones": {"m2": {"time": 100}}}]
MAPS = {1414: {"name": "Kali<mdor", "width": 12, "height": 8, "tileWidth": 8, "tileHeight": 8, "tiles": {1: 1, 2: 2}},
        1415: {"name": "Unused", "width": 8, "height": 8, "tileWidth": 8, "tileHeight": 8, "tiles": {1: 3}}}      # no zone of a session lies on it
PLACES = {"m1": {"map": 1414, "rect": {1: 0.2, 2: 0.4, 3: 0.1, 4: 0.3}}, "m2": {"map": 1414, "rect": {1: 0.6, 2: 0.8, 3: 0.5, 4: 0.9}},
          "m3": {"map": 1415, "rect": {1: 0, 2: 1, 3: 0, 4: 1}}}


@pytest.fixture
def conn(tmp_path):
    connection = db_schema.init_db(tmp_path / "wow_stats.db")
    importer.import_sessions(connection, {"version": 1, "sessions": dict(enumerate(RECORDS, 1)), "maps": MAPS, "zonePlaces": PLACES,
                                          "zoneNames": {"m1": "Ashen<vale", "m2": "Durotar", "taxi": "Travel"}})
    yield connection
    connection.close()


def payload(conn, lang="en"):
    zones = page_payload.zones_payload(conn, {"A-", "B-"})
    return json.loads(json.dumps({"lang": lang, "ui": i18n.html_strings(lang), "chars": [{"key": "A-"}, {"key": "B-"}], "zones": zones}))


def test_the_payload_has_the_middle_of_each_zone_and_only_the_maps_in_use(conn):
    zones = page_payload.zones_payload(conn, {"A-", "B-"})
    assert set(zones["places"]) == {"m1", "m2"} and zones["places"]["m1"]["map"] == "1414"
    assert zones["places"]["m1"]["x"] == pytest.approx(0.3) and zones["places"]["m1"]["y"] == pytest.approx(0.2)
    assert zones["maps"] == {"1414": {"name": "Kali<mdor", "width": 12, "height": 8}}
    assert page_payload.map_entries(conn, zones["maps"]) == [entry(map_id=1414)]


def test_a_database_before_schema_7_has_zones_without_places(conn):
    conn.execute("DROP TABLE zone_places")
    zones = page_payload.zones_payload(conn, {"A-"})
    assert zones["places"] == {} and zones["maps"] == {} and zone_map.render({"chars": [{"key": "A-"}], "zones": zones}) == ""


def test_the_pictures_are_put_into_the_payload_as_data_uris(conn, tmp_path):
    data = {"zones": page_payload.zones_payload(conn, {"A-"})}
    reader = Reader({1: solid(8, 8, RED), 2: solid(8, 8, BLUE)})
    extract = lambda entries, folder, game, product, areas: map_art.extract(entries, folder, game, product, lambda *a: reader, areas)
    lines = outputs.add_map_images(conn, data, tmp_path / "icons", "game", "wow", extract)
    assert len(lines) == 1 and data["zones"]["images"]["1414"].startswith("data:image/png;base64,iVBOR")
    assert list((tmp_path / "maps").glob("map-1414-*.png"))
    again = {"zones": page_payload.zones_payload(conn, {"A-"})}
    assert outputs.add_map_images(conn, again, tmp_path / "icons") == [] and again["zones"]["images"] == data["zones"]["images"]      # no game: the kept file


def test_no_picture_is_no_field_and_a_failure_is_a_warning(conn, tmp_path):
    data = {"zones": page_payload.zones_payload(conn, {"A-"})}
    assert outputs.add_map_images(conn, data, tmp_path / "icons") == [] and "images" not in data["zones"]
    lines = outputs.add_map_images(conn, data, tmp_path / "icons", "game", "wow", lambda *a, **k: 1 / 0)
    assert len(lines) == 1 and "ZeroDivisionError" in lines[0]
    assert outputs.add_map_images(conn, {}, tmp_path / "icons") == []


# ---------------------------------------------------------------- the block
def dots(html, metric):
    return re.findall(rf'class="dot m-{metric}" style="left:([\d.]+)%;top:([\d.]+)%;width:(\d+)px;height:\d+px;background:[^"]*" title="([^"]*)"', html)


def test_the_block_draws_a_circle_per_zone_and_choice_and_names_the_rest(conn):
    html = zone_map.render(payload(conn)).replace("\u00a0", " ")
    assert dots(html, "time") == [("30.00", "20.00", "28", "Ashen&lt;vale: 6 min 40 s"), ("70.00", "70.00", "19", "Durotar: 1 min 40 s")]
    assert dots(html, "herb") == [("30.00", "20.00", "28", "Ashen&lt;vale: Herbs 9")]
    assert 'id="mapm_time" checked' in html and 'id="mapm_herb"' in html and 'id="mapm_mine"' not in html
    assert '<img data-map="1414" alt="">' in html and "Kali&lt;mdor" in html and "aspect-ratio: 12 / 8" in html
    assert "Not on the map: Travel 1 min 0 s" in html and "<vale" not in html and "src=" not in html


def test_the_map_follows_the_ticked_characters(conn):
    data = payload(conn)
    view = View(data)
    view.select(["B-"])
    updates = {u["id"]: u for u in zone_map.handle(data, view, 15, "selection", {})}
    assert [d[3].split(":")[0] for d in dots(updates["mapdots_1414"]["html"], "time")] == ["Durotar"]
    assert updates["mapfig_1414"]["hidden"] is False and updates["mapOff"]["hidden"] and updates["mapNone"]["hidden"]
    view.select([])
    updates = {u["id"]: u for u in zone_map.handle(data, view, 15, "selection", {})}
    assert updates["mapfig_1414"]["hidden"] and updates["mapdots_1414"]["html"] == "" and not updates["mapNone"]["hidden"]
    assert zone_map.handle(data, view, 15, "attach", {}) == []


def test_the_block_stands_in_place_15_and_the_page_sets_the_pictures():
    assert layout.INDEX[15] == ("zone_map", {}) and layout.MODULES["zone_map"] is zone_map
    text = (__import__("pathlib").Path(page_payload.__file__).parent.parent / "template.html").read_text(encoding="utf-8")
    assert text.index('data-slot="4"') < text.index('data-slot="15"') < text.index('data-slot="14"')
    assert 'querySelectorAll("img[data-map]")' in text
    for metric in ("time", "herb", "mine", "skin", "fish", "disenchant"):
        assert f"#mapm_{metric}:checked ~ #mapWrap .m-{metric}" in text


# ---------------------------------------------------------------- the outlines of the zones
def shape(**more):
    """A zone shape of 8 x 8 map pixels at (20, 10) on a map of 100 x 50."""
    return {"zone": "m1", "file_id": 9, "tex_x": 1.0, "tex_y": 1.0, "x": 0.2, "y": 0.2, "width": 0.08, "height": 0.16,
            "map_width": 100, "map_height": 50, **more}


def glow(width, height, inside):
    """A highlight picture: red 255 where `inside(block x, block y)`, black elsewhere (blocks of 4 x 4 pixels)."""
    blocks = b"".join(dxt1(RED if inside(x, y) else 0, 0, [0] * 16) for y in range(height // 4) for x in range(width // 4))
    return blp2(width, height, blocks)


def test_the_outline_runs_around_the_bright_pixels_where_they_lie_on_the_map():
    assert map_art.trace(shape(), glow(8, 8, lambda x, y: True)) == "M20 10L28 10L28 18L20 18Z"
    assert map_art.trace(shape(), glow(8, 8, lambda x, y: x == 0)) == "M20 10L24 10L24 18L20 18Z"
    two = map_art.trace(shape(width=0.16), glow(16, 8, lambda x, y: x in (0, 3)))
    assert two.count("Z") == 2
    assert map_art.trace(shape(tex_x=0.5), glow(16, 8, lambda x, y: x < 2)) == "M20 10L28 10L28 18L20 18Z"   # only the used part


@pytest.mark.parametrize("data", [glow(8, 8, lambda x, y: False), b"junk"])
def test_a_picture_without_a_zone_or_an_unreadable_one_gives_no_outline(data):
    assert map_art.trace(shape(), data) is None


@pytest.mark.parametrize("more", [{"width": 0.0}, {"width": 1.5}, {"height": 0.001}])
def test_a_shape_that_does_not_fit_its_map_gives_no_outline(more):
    assert map_art.trace(shape(**more), glow(8, 8, lambda x, y: True)) is None


def test_an_outline_is_made_once_and_a_broken_one_costs_only_its_zone(tmp_path):
    reader = Reader({9: glow(8, 8, lambda x, y: True), 8: wow_icons.IconError("x")})
    run = map_art.extract([], tmp_path, "game", "wow", lambda *a: reader, [shape(zone="m2", file_id=8), shape(), shape(file_id=7)])
    assert (run.traced, run.lost, run.error) == (["m1"], ["m2", "m1"], None) and reader.closed
    assert map_art.area_path(tmp_path, shape()).read_text() == "M20 10L28 10L28 18L20 18Z" and not list(tmp_path.glob("*.part"))
    again = map_art.extract([], tmp_path, "game", "wow", lambda *a: pytest.fail("opened again"), [shape()])
    assert again.traced == []
    assert map_art.area_path(tmp_path, shape(x=0.3)) != map_art.area_path(tmp_path, shape())


AREA = {"file": 9, "texX": 1, "texY": 1, "left": 0.0, "top": 0.0, "width": 1, "height": 1}


def with_area(conn, area=AREA):
    places = {"m1": {**PLACES["m1"], "area": area}}
    return importer.import_sessions(conn, {"version": 1, "sessions": dict(enumerate(RECORDS, 1)), "maps": MAPS, "zonePlaces": places})


def test_the_shape_of_a_zone_is_stored_with_its_place(conn):
    with_area(conn)
    assert conn.execute("SELECT * FROM zone_areas").fetchall() == [("m1", 9, 1.0, 1.0, 0.0, 0.0, 1.0, 1.0)]
    with_area(conn, {**AREA, "file": 10})
    with_area(conn, None)                                   # a file without the shape keeps the one that is there
    assert conn.execute("SELECT file_id FROM zone_areas").fetchall() == [(10,)]


@pytest.mark.parametrize("bad", ["x", {**AREA, "file": 0}, {**AREA, "texX": 0}, {**AREA, "texY": 1.5}, {**AREA, "width": 0},
                                 {**AREA, "left": float("nan")}, {k: v for k, v in AREA.items() if k != "top"}])
def test_an_unusable_shape_is_counted_and_the_place_is_still_stored(conn, bad):
    conn.execute("DELETE FROM zone_places")
    with_area(conn, bad)
    assert conn.execute("SELECT COUNT(*) FROM zone_areas").fetchone()[0] == 0
    assert conn.execute("SELECT zone FROM zone_places").fetchall() == [("m1",)]


def test_the_outlines_are_put_into_the_payload_and_kept(conn, tmp_path):
    with_area(conn)
    data = {"zones": page_payload.zones_payload(conn, {"A-"})}
    reader = Reader({1: solid(8, 8, RED), 2: solid(8, 8, BLUE), 9: glow(8, 8, lambda x, y: True)})
    extract = lambda entries, folder, game, product, areas: map_art.extract(entries, folder, game, product, lambda *a: reader, areas)
    lines = outputs.add_map_images(conn, data, tmp_path / "icons", "game", "wow", extract)
    assert len(lines) == 1 and data["zones"]["areas"] == {"m1": "M0 0L12 0L12 8L0 8Z"}
    again = {"zones": page_payload.zones_payload(conn, {"A-"})}
    outputs.add_map_images(conn, again, tmp_path / "icons")
    assert again["zones"]["areas"] == data["zones"]["areas"]
    conn.execute("DROP TABLE zone_areas")
    assert page_payload.area_entries(conn, {"m1": 1}) == []


def test_a_zone_with_an_outline_is_colored_the_others_keep_their_circle(conn):
    data = payload(conn)
    data["zones"]["areas"] = {"m1": "M0 0L1 0L1 1Z"}
    html = zone_map.render(data).replace("\u00a0", " ")
    found = re.findall(r'<path class="m-(\w+)" d="M0 0L1 0L1 1Z" style="fill:([^"]*)"><title>([^<]*)</title>', html)
    assert [(metric, title) for metric, _, title in found] == [("time", "Ashen&lt;vale: 6 min 40 s"), ("herb", "Ashen&lt;vale: Herbs 9")]
    assert found[0][1] == "color-mix(in srgb, var(--heat-high) 100%, var(--heat-mid))"
    assert [d[3].split(":")[0] for d in dots(html, "time")] == ["Durotar"]           # no outline: still a circle
    assert 'viewBox="0 0 12 8"' in html and 'id="mapKey"' in html and ">less<i></i>more<" in html
    assert zone_map._heat(0.25) == "color-mix(in srgb, var(--heat-mid) 50%, var(--heat-low))"


def test_the_page_shows_the_maps_in_grey_with_the_colors_of_the_root():
    text = (__import__("pathlib").Path(page_payload.__file__).parent.parent / "template.html").read_text(encoding="utf-8")
    assert "filter: grayscale(1)" in text
    for name in ("low", "mid", "high", "edge"):
        assert f"--heat-{name}: #" in text
    for metric in ("time", "herb", "mine", "skin", "fish", "disenchant"):
        assert f"#mapm_{metric}:checked ~ #mapWrap .m-{metric}" in text


# ---------------------------------------------------------------- the flight routes
AB, BA = "1414:0,0:5000,10000", "1414:5000,10000:0,0"
WAYS = {AB: {"map": 1414, "path": "0,0;2500,2500;5000,10000"}, BA: {"map": 1414, "path": "5000,10000;0,0"}}


def with_flights(conn, first, second, ways=WAYS):
    """The characters A- and B- with a further session each that has these flights."""
    records = [{"key": key, "start": 900, "stop": 990, "zones": {"taxi": {"time": 5}}, "flights": flights} for key, flights in (("A-", first), ("B-", second))]
    importer.import_sessions(conn, {"version": 1, "sessions": dict(enumerate(records, 1)), "flightRoutes": ways})


def drawn(html):
    """[(title, points, width)] of the routes in the order they are drawn; the wide line for the mouse has the same points."""
    found = re.findall(r'<g class="m-flights" data-r="\d+"><title>([^<]*)</title><polyline class="reach" points="([^"]*)"/>'
                       r'<polyline class="way" points="([^"]*)" style="stroke-width:([\d.]+)px"/></g>', html)
    assert all(reach == way for _t, reach, way, _w in found) and html.count("<g ") == len(found)
    return [(title, way, width) for title, _reach, way, width in found]


def test_the_payload_has_the_flights_per_character_and_each_way_once(conn):
    with_flights(conn, {AB: 2}, {AB: 1, BA: 1})
    importer.import_sessions(conn, {"version": 1, "sessions": {1: {"key": "A-", "start": 2000, "stop": 2100, "flights": {AB: 3, "no way": 1}}}})
    flights = page_payload.zones_payload(conn, {"A-", "B-"})["flights"]
    assert flights["chars"] == {"A-": {AB: 5}, "B-": {AB: 1, BA: 1}}                       # a route without a way is left out
    assert flights["routes"] == {route: {"map": "1414", "path": way["path"]} for route, way in WAYS.items()}
    assert set(page_payload.zones_payload(conn, {"A-"})["flights"]["routes"]) == {AB}      # a character that is not on the page brings none


def test_without_flights_the_page_is_as_before(conn):
    zones = page_payload.zones_payload(conn, {"A-", "B-"})
    html = zone_map.render(payload(conn))
    assert "flights" not in zones and "m-flights" not in html and "mapm_flights" not in html and "mapm_both" not in html and "flight route" not in html
    conn.execute("DROP TABLE session_flights")
    conn.execute("DROP TABLE flight_routes")
    assert page_payload.zones_payload(conn, {"A-", "B-"}) == zones                          # a database from before schema 9


def test_the_choice_has_the_order_of_the_addon(conn):
    with_flights(conn, {AB: 1}, {})
    html = zone_map.render(payload(conn))
    assert re.findall(r'id="mapm_(\w+)"( checked)?><label for="mapm_\w+">([^<]*)<', html) == [
        ("time", " checked", "Time"), ("flights", "", "Flights"), ("both", "", "Time + flights"), ("herb", "", "Herbs")]
    assert "A line is a flight route" in html
    german = zone_map.render(payload(conn, "de"))
    assert ">Fl\u00fcge</label>" in german and ">Zeit + Fl\u00fcge</label>" in german


def test_a_route_is_a_line_on_its_map_and_gets_thicker_up_to_a_limit(conn):
    with_flights(conn, {AB: 2, BA: 1}, {AB: 1})
    assert drawn(zone_map.render(payload(conn))) == [("Flights: 3", "0.0,0.0 3.0,2.0 6.0,8.0", "3"), ("Flights: 1", "6.0,8.0 0.0,0.0", "2")]
    with_flights(conn, {AB: 7}, {})
    importer.import_sessions(conn, {"version": 1, "sessions": {1: {"key": "A-", "start": 3000, "stop": 3100, "flights": {AB: 90}}}})
    assert drawn(zone_map.render(payload(conn)))[0][2] == "5"


def test_the_routes_follow_the_ticked_characters(conn):
    with_flights(conn, {AB: 2}, {BA: 1})
    data = payload(conn)
    view = View(data)
    for keys, wanted in ((["B-"], ["Flights: 1"]), (["A-"], ["Flights: 2"]), ([], [])):
        view.select(keys)
        updates = {u["id"]: u for u in zone_map.handle(data, view, 15, "selection", {})}
        assert [line[0] for line in drawn(updates["mapdots_1414"]["html"])] == wanted
    assert updates["mapfig_1414"]["hidden"]


def test_a_continent_with_nothing_but_a_flight_is_shown_with_its_picture(conn):
    with_flights(conn, {"1415:x": 1}, {}, {"1415:x": {"map": 1415, "path": "0,0;10000,10000"}})
    data = payload(conn)
    assert set(data["zones"]["maps"]) == {"1414", "1415"}
    html = zone_map.render(data)
    assert '<img data-map="1415" alt="">' in html and "Unused" in html and [line[1] for line in drawn(html)] == ["0.0,0.0 8.0,8.0"]


def test_flights_alone_are_enough_for_the_block_and_an_unknown_map_has_the_usual_shape(conn):
    with_flights(conn, {AB: 1}, {})
    conn.execute("DELETE FROM zone_places")
    conn.execute("DELETE FROM map_defs")
    data = payload(conn)
    assert drawn(zone_map.render(data))[0][1] == "0.0,0.0 250.5,167.0 501.0,668.0"
    assert zone_map.handle(data, View(data), 15, "selection", {})


def test_the_page_shows_the_routes_for_two_choices_and_the_time_below_them():
    text = (__import__("pathlib").Path(page_payload.__file__).parent.parent / "template.html").read_text(encoding="utf-8")
    for rule in ("#mapm_flights:checked ~ #mapWrap .m-flights", "#mapm_both:checked ~ #mapWrap .m-flights", "#mapm_both:checked ~ #mapWrap .m-time",
                 "#mapm_flights:checked ~ #mapKey { display: none; }", "stroke: var(--map-flight)", "--map-flight: #"):
        assert rule in text
    assert "#mapm_flights:checked ~ #mapWrap .m-time" not in text


def test_the_payload_has_the_names_of_the_flight_points_that_are_known(conn):
    ways = {AB: {**WAYS[AB], "from": "Thunder Bluff, Mulgore", "to": "Orgrimmar, Durotar"}, BA: {**WAYS[BA], "to": "Thunder Bluff, Mulgore"}}
    with_flights(conn, {AB: 1, BA: 1}, {}, ways)
    routes = page_payload.zones_payload(conn, {"A-", "B-"})["flights"]["routes"]
    assert routes[AB] == {"map": "1414", "path": WAYS[AB]["path"], "from": "Thunder Bluff, Mulgore", "to": "Orgrimmar, Durotar"}
    assert routes[BA] == {"map": "1414", "path": WAYS[BA]["path"], "to": "Thunder Bluff, Mulgore"}      # no name, no field


def test_a_database_from_before_the_names_is_still_read(conn):
    with_flights(conn, {AB: 1}, {}, {AB: {**WAYS[AB], "from": "Start", "to": "End"}})
    for column in ("from_name", "to_name"):                        # a schema 11 file does not have them (schema 12)
        conn.execute(f"ALTER TABLE flight_routes DROP COLUMN {column}")
    routes = page_payload.zones_payload(conn, {"A-"})["flights"]["routes"]
    assert routes == {AB: {"map": "1414", "path": WAYS[AB]["path"]}}


def listed(html):
    """[(row id, full names, shown names, flights)] of the list beside the maps."""
    return re.findall(r'<label for="mapr_(\d+)" title="([^"]*)"><span>([^<]*)</span><b>([^<]*)</b></label>', html)


def test_the_list_has_a_row_per_route_with_short_names_and_the_count_the_most_flown_first(conn):
    ways = {AB: {**WAYS[AB], "from": "Thunder Bluff, Mulgore", "to": "Org<rim>mar, Durotar"}, BA: WAYS[BA]}
    with_flights(conn, {AB: 1}, {BA: 3}, ways)
    html = zone_map.render(payload(conn))
    assert listed(html) == [("0", "\u2013 \u2192 \u2013", "\u2013 \u2192 \u2013", "3"),
                            ("1", "Thunder Bluff, Mulgore \u2192 Org&lt;rim&gt;mar, Durotar", "Thunder Bluff \u2192 Org&lt;rim&gt;mar", "1")]
    assert 'id="mapr_all" checked><label for="mapr_all"><span>All routes</span>' in html


def test_a_row_of_the_list_and_its_line_share_one_number_and_a_rule_hides_the_others(conn):
    with_flights(conn, {AB: 1}, {BA: 3})
    html = zone_map.render(payload(conn))
    assert re.findall(r'data-r="(\d+)"><title>Flights: (\d+)<', html) == [("0", "3"), ("1", "1")]
    assert ('<style>#mapWrap:has(#mapr_0:checked) .m-flights:not([data-r="0"]),'
            '#mapWrap:has(#mapr_1:checked) .m-flights:not([data-r="1"]){display:none}</style>') in html


def test_the_list_follows_the_ticked_characters_and_is_missing_without_flights(conn):
    assert "mapRoutes" not in zone_map.render(payload(conn)) and "mapFigs" not in zone_map.render(payload(conn))
    with_flights(conn, {AB: 2}, {BA: 1})
    data = payload(conn)
    view = View(data)
    view.selected = ["B-"]
    (update,) = [u for u in zone_map.handle(data, view, 15, "selection", {}) if u["id"] == "mapRoutes"]
    assert [row[3] for row in listed(update["html"])] == ["1"]
    view.selected = []
    (update,) = [u for u in zone_map.handle(data, view, 15, "selection", {}) if u["id"] == "mapRoutes"]
    assert update["html"] == ""


def test_the_page_shows_the_list_only_with_the_flights():
    text = (__import__("pathlib").Path(page_payload.__file__).parent.parent / "template.html").read_text(encoding="utf-8")
    assert "#mapRoutes { display: none;" in text
    assert "#mapm_flights:checked ~ #mapWrap #mapRoutes, #mapm_both:checked ~ #mapWrap #mapRoutes { display: block; }" in text


def test_the_map_colors_by_rates_and_leaves_bank_characters_out_of_them(conn):
    record = {"key": "B-", "start": 9000, "stop": 9900, "zones": {"m2": {"time": 900, "afk": 0, "levels": 0.5, "gained": 300000, "kills": 60}}}
    importer.import_sessions(conn, {"version": 1, "sessions": {1: record}})
    data = payload(conn)
    html = zone_map.render(data).replace("\u00a0", " ")
    assert 'id="mapm_levelh"' in html and 'id="mapm_goldh"' in html and 'id="mapm_killsh"' in html
    assert [d[3] for d in dots(html, "levelh")] == ["Durotar: Level %/h 200.0"]
    assert [d[3] for d in dots(html, "goldh")] == ["Durotar: Gold/h 120.00"]
    data["bank"] = ["B-"]
    banked = zone_map.render(data)
    assert 'id="mapm_levelh"' not in banked and 'id="mapm_time"' in banked
