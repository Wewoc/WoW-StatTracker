# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
"""The pages of the movement map (pages/move_map) and their link on the stats page: what is on them, when they are written and removed."""

import json
import re
from pathlib import Path

import pytest

from core import i18n
from game import map_art
from pages import move_map, outputs, page_payload
from pages.blocks import zone_map
from pages.blocks.view import View
from store import db_schema, importer
from test_map_block import BLUE, RED, Reader, solid

ALICE, BOB = "Alice-Realm", "Bob-Realm"


@pytest.fixture
def conn(tmp_path):
    connection = db_schema.init_db(tmp_path / "moves.db")
    for key in (ALICE, BOB):
        connection.execute("INSERT INTO scans(char_key, scanned_at, class, level, faction) VALUES(?, '2026-12-01 10:00:00', 'Druid', 10, 'Horde')", (key,))
    connection.execute("INSERT INTO zone_defs(zone, name) VALUES('m1413', 'The <Barrens>')")
    connection.execute("INSERT INTO zone_places(zone, map_id, min_x, max_x, min_y, max_y) VALUES('m1413', 1414, 0.2, 0.4, 0.3, 0.6)")
    connection.execute("INSERT INTO map_defs(map_id, name, width, height, tile_width, tile_height, tiles) VALUES(1414, 'Kalimdor', 8, 8, 8, 8, '[1]')")
    record(connection, ALICE, "m1413:200x133", "foot", "1,2,3;4,5,6")
    record(connection, ALICE, "m1413:200x133", "form5", "1,2,1")
    record(connection, BOB, "m1413:200x133", "form8", "1,2,10")
    record(connection, BOB, "m99:200x133", "mount", "0,0,5", source="100-000002")
    yield connection
    connection.close()


def record(conn, key, zone, way, cells, source="100-000001"):
    art = {zone.split(":")[0]: {"width": 16, "height": 8, "tileWidth": 8, "tileHeight": 8, "tiles": {1: 1, 2: 2},
                                "explored": {"0:0:8:8": {"x": 0, "y": 0, "w": 8, "h": 8, "files": {1: 3}}}}}
    importer.import_moves(conn, {"version": 1, "source": source, "chars": {key: {zone: {way: cells}}}, "art": art})


def data_of(path):
    return json.loads(re.search(r"const DATA = (\{.*\});\n", path.read_text(encoding="utf-8"))[1])


def write(conn, tmp_path, rules=None, **more):
    payload = page_payload.build_payload(conn, "en", rules=rules)
    return move_map.write(conn, payload, tmp_path / "stats.html", tmp_path / "icons", **more)


def names(tmp_path):
    return sorted(p.name for p in (tmp_path / "stats_map").iterdir())


def test_the_ways_are_grouped_and_all_recordings_add_up(conn):
    record(conn, ALICE, "m1413:200x133", "foot", "1,2,4", source="100-000009")
    zones = move_map.read_movement(conn, {ALICE, BOB})
    assert zones["m1413"]["chars"][ALICE] == {"foot": {401: 7, 1004: 6}, "bear": {401: 1}}
    assert zones["m1413"]["chars"][BOB] == {"bear": {401: 10}}
    assert list(move_map.read_movement(conn, {ALICE})) == ["m1413"]


def test_cells_of_another_grid_go_to_the_finest_one(conn):
    record(conn, ALICE, "m1413:100x67", "foot", "1,1,2", source="100-000003")
    zone = move_map.read_movement(conn, {ALICE})["m1413"]
    assert (zone["grid"], zone["rows"]) == (200, 133) and zone["chars"][ALICE]["foot"][2 * 200 + 3] == 2


def test_every_way_has_a_text_and_every_form_of_the_addon_a_name():
    for way in move_map.WAYS:
        assert i18n.raw(f"html_movemap_way_{way}", "de") != f"html_movemap_way_{way}"
    text = (__import__("pathlib").Path(move_map.__file__).parents[2] / "addon" / "StatTracker" / "StatTrackerMoves.lua").read_text(encoding="utf-8")
    forms = re.findall(r"\[(\d+)\] = true", re.search(r"(?s)local FORMS = \{(.*?)\}", text)[1])
    assert forms and {f"form{number}" for number in forms} == set(move_map.FORMS)


def test_one_index_and_one_page_per_zone(conn, tmp_path):
    link, lines = write(conn, tmp_path)
    assert link == {"href": "stats_map/index.html"} and lines == [] and names(tmp_path) == ["index.html", "zone-m1413.html", "zone-m99.html"]
    index = data_of(tmp_path / "stats_map" / "index.html")
    assert index["ways"] == ["foot", "mount", "bear"] and index["stats"] == "../stats.html"
    barrens, other = sorted(index["zones"], key=lambda z: z["zone"])
    assert barrens["name"] == "The <Barrens>" and barrens["place"]["map"] == "1414" and {"x", "y"} <= set(barrens["place"])
    assert barrens["totals"] == {ALICE: {"foot": 9, "bear": 1}, BOB: {"bear": 10}}
    assert other["name"] == "m99" and other["place"] is None and index["maps"]["1414"]["image"] is None
    zone = data_of(tmp_path / "stats_map" / "zone-m1413.html")
    assert zone["cells"][ALICE]["foot"] == [[401, 3], [1004, 6]] and (zone["width"], zone["height"], zone["image"]) == (16, 8, None)
    assert "<Barrens>" not in (tmp_path / "stats_map" / "zone-m1413.html").read_text(encoding="utf-8")


def test_with_the_game_the_pages_hold_their_pictures(conn, tmp_path):
    files = {1: solid(8, 8, RED), 2: solid(8, 8, BLUE), 3: solid(8, 8, BLUE)}
    _link, lines = write(conn, tmp_path, game_dir="game", product="wow", open_reader=lambda *a: Reader(files))
    assert lines and data_of(tmp_path / "stats_map" / "zone-m1413.html")["image"].startswith("data:image/png;base64,")
    assert data_of(tmp_path / "stats_map" / "index.html")["maps"]["1414"]["image"].startswith("data:image/png;base64,")
    assert list((tmp_path / "maps" / "zones-stats").glob("zone-m1413-*.png"))
    write(conn, tmp_path)                                                            # without the game the pictures stay
    assert data_of(tmp_path / "stats_map" / "zone-m1413.html")["image"]


def test_a_page_is_written_only_when_it_changes(conn, tmp_path, monkeypatch):
    write(conn, tmp_path)
    written = []
    real = move_map.wow_icons.write_atomic
    monkeypatch.setattr(move_map.wow_icons, "write_atomic", lambda target, work: (written.append(target.name), real(target, work)))
    write(conn, tmp_path)
    assert written == []
    record(conn, ALICE, "m1413:200x133", "foot", "1,2,50")
    write(conn, tmp_path)
    assert sorted(written) == ["index.html", "zone-m1413.html"]


def test_a_hidden_character_is_on_no_page_and_its_zone_goes(conn, tmp_path):
    write(conn, tmp_path)
    write(conn, tmp_path, rules=[{"type": "char", "value": BOB}])
    assert names(tmp_path) == ["index.html", "zone-m1413.html"]
    for name in names(tmp_path):
        assert "Bob" not in (tmp_path / "stats_map" / name).read_text(encoding="utf-8")


def test_without_movement_there_is_no_folder_and_old_pages_go_but_other_files_stay(conn, tmp_path):
    write(conn, tmp_path)
    (tmp_path / "stats_map" / "mine.txt").write_text("keep", encoding="utf-8")
    conn.execute("DELETE FROM movement")
    assert write(conn, tmp_path) == (None, []) and names(tmp_path) == ["mine.txt"]
    empty = tmp_path / "other"
    assert move_map.write(conn, page_payload.build_payload(conn), empty / "stats.html") == (None, []) and not empty.exists()


def test_the_stats_page_links_the_map_and_a_snapshot_does_not(conn, tmp_path):
    payload, _lines = outputs.build_outputs(conn, tmp_path / "stats.html", set())
    assert payload["movemap"] == {"href": "stats_map/index.html"}
    assert 'href="stats_map/index.html"' in (tmp_path / "stats.html").read_text(encoding="utf-8")
    assert 'href="stats_map/index.html"' in zone_map.render(payload)
    outputs.write_snapshot(View(payload), tmp_path / "stats_snapshot.html", "now")
    assert "stats_map" not in (tmp_path / "stats_snapshot.html").read_text(encoding="utf-8")


def test_a_failure_is_a_warning_and_the_stats_page_has_no_link(conn, tmp_path, monkeypatch):
    monkeypatch.setattr(move_map, "write", lambda *a: (_ for _ in ()).throw(RuntimeError("boom")))
    payload, lines = outputs.build_outputs(conn, tmp_path / "stats.html", set())
    assert "movemap" not in payload and any("boom" in line for line in lines) and (tmp_path / "stats.html").is_file()


def test_the_zone_pictures_of_each_stats_page_are_kept_apart(conn, tmp_path):
    files = {1: solid(8, 8, RED), 2: solid(8, 8, BLUE), 3: solid(8, 8, BLUE)}
    payload = page_payload.build_payload(conn, "en")
    move_map.write(conn, payload, tmp_path / "stats_forever.html", tmp_path / "icons", "game", "wowf", lambda *a: Reader(files))
    assert (tmp_path / "stats_forever_map" / "index.html").is_file() and list((tmp_path / "maps" / "zones-stats_forever").iterdir())
    assert map_art.zone_image(tmp_path / "maps" / "zones-stats", {"zone": "m1413", "width": 1, "height": 1, "tile_width": 1,
                                                                  "tile_height": 1, "tiles": [], "layers": []}) is None


def test_the_mounts_and_more_group_of_the_page_holds_the_ways_of_travel_only():
    template = (Path(__file__).resolve().parents[1] / "src" / "movemap.html").read_text(encoding="utf-8")
    travel = set(re.findall(r'"(\w+)"', re.search(r"const TRAVEL = \[(.*?)\];", template).group(1)))
    assert travel == {"mount", "fly", "travel", "aquatic", "flightform", "wolf", "cheetah", "pack"} and travel <= set(move_map.WAYS)
    assert not travel & {"foot", "swim", "cat", "bear", "moonkin", "treant", "tree", "other"}


def test_every_value_the_page_reads_is_written(conn, tmp_path):
    write(conn, tmp_path)
    written = set(data_of(tmp_path / "stats_map" / "index.html")) | set(data_of(tmp_path / "stats_map" / "zone-m1413.html"))
    template = (Path(__file__).resolve().parents[1] / "src" / "movemap.html").read_text(encoding="utf-8")
    read = set(re.findall(r"\bDATA\.([A-Za-z]+)", template))
    assert read and read <= written, sorted(read - written)


def test_after_a_failed_write_no_old_page_stays(conn, tmp_path, monkeypatch):
    write(conn, tmp_path)
    (tmp_path / "stats_map" / "note.txt").write_text("mine", encoding="utf-8")
    monkeypatch.setattr(move_map, "_put", lambda *a: (_ for _ in ()).throw(OSError("disk full")))
    payload, lines = outputs.build_outputs(conn, tmp_path / "stats.html", set())
    assert "movemap" not in payload and any("disk full" in line for line in lines) and names(tmp_path) == ["note.txt"]


def test_forgetting_removes_the_pages_and_the_minimap_files_but_not_the_terrain(conn, tmp_path):
    write(conn, tmp_path)
    zones = tmp_path / "maps" / "zones-stats"
    zones.mkdir(parents=True)
    for name in ("mini-m1413.json", "mini-m1413-abc.png", "tile-7-1.png", "zone-m1413-abc.png"):
        (zones / name).write_bytes(b"x")
    move_map.forget(tmp_path / "stats.html", tmp_path / "icons")
    assert names(tmp_path) == [] and [p.name for p in zones.iterdir()] == ["zone-m1413-abc.png"]


def session(conn, key, start, stop, zones, flights=None, times=None):
    entry = {"key": key, "start": start, "stop": stop, "zones": zones}
    if flights:
        entry.update(flights=flights, flightTimes=times or {})
    variable = {"version": 1, "sessions": {1: entry}, "flightRoutes": {"r": {"map": 1414, "path": "1,1;2,2"}}}
    assert importer.import_sessions(conn, variable).status == "ok"


def test_the_recording_starts_with_the_earliest_source_of_a_character(conn):
    record(conn, ALICE, "m1413:200x133", "foot", "1,2,3", source="50-000001")
    assert move_map.recording_starts(conn, {ALICE, BOB}) == {ALICE: 50, BOB: 100}
    assert move_map.recording_starts(conn, {BOB}) == {BOB: 100}


def test_the_stay_counts_the_sessions_since_the_recording_and_says_what_not_all_know(conn):
    session(conn, ALICE, 10, 90, {"m1413": {"time": 999, "afk": 9}})                       # ended before the recording began
    session(conn, ALICE, 200, 800, {"m1413": {"time": 500, "afk": 0}})                     # an addon without the new times
    session(conn, ALICE, 900, 1500, {"m1413": {"time": 400, "afk": 20, "combat": 30}, "m5": {"time": 7}})
    stay = move_map.read_stay(conn, {ALICE: 100}, {"m1413"})
    assert stay == {"m1413": {ALICE: {"since": 100, "seconds": 900, "parts": {"afk": [20, 200, True], "combat": [30, 900, False]}}}}


def test_the_flight_time_is_per_continent_and_counts_what_was_timed(conn):
    session(conn, ALICE, 200, 800, {}, {"r": 2}, {"r": 90})
    session(conn, ALICE, 900, 1500, {}, {"r": 1})
    session(conn, ALICE, 10, 90, {}, {"r": 5}, {"r": 500})
    assert move_map.read_flight_time(conn, {ALICE: 100}) == {ALICE: {"1414": {"seconds": 90, "timed": 2, "count": 3}}}


def test_the_pages_carry_the_stay_and_the_flight_time(conn, tmp_path):
    session(conn, ALICE, 200, 800, {"m1413": {"time": 500}}, {"r": 1}, {"r": 40})
    write(conn, tmp_path)
    assert data_of(tmp_path / "stats_map" / "zone-m1413.html")["stay"][ALICE]["seconds"] == 500
    assert data_of(tmp_path / "stats_map" / "zone-m99.html")["stay"] == {}
    assert data_of(tmp_path / "stats_map" / "index.html")["flighttime"] == {ALICE: {"1414": {"seconds": 40, "timed": 1, "count": 1}}}


def test_a_zone_page_carries_what_happened_in_its_cells_and_the_bank_characters(conn, tmp_path):
    spots = {ALICE: {"m1413:100x67": {"xp": "1,1,50", "stay": "1,1,400"}}, BOB: {"m1413:200x133": {"xp": "2,3,7", "unknown": "1,1,1"}}}
    importer.import_moves(conn, {"version": 1, "source": "100-000004", "chars": {}, "spots": spots})
    payload = page_payload.build_payload(conn, "en")
    payload["bank"] = [BOB]
    move_map.write(conn, payload, tmp_path / "stats.html", tmp_path / "icons")
    zone = data_of(tmp_path / "stats_map" / "zone-m1413.html")
    assert zone["spots"] == {"stay": {ALICE: [[403, 400]]}, "xp": {ALICE: [[403, 50]], BOB: [[602, 7]]}} and zone["bank"] == [BOB]
    assert data_of(tmp_path / "stats_map" / "zone-m99.html")["spots"] == {}
