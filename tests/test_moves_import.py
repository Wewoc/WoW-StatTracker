# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
# The import of the movement of the addon variable StatTrackerMoves (importer.import_moves, schema 10): the migration, an import repeated,
# two recordings, folding two keys of one character, deleting, the blacklist, what is left out, and the pictures of the zones.

import re
import sqlite3
from pathlib import Path

import pytest

from store import db_schema, importer

ADDON_MOVES = Path(__file__).resolve().parent.parent / "addon" / "StatTracker" / "StatTrackerMoves.lua"
ZONE = "m1413:200x133"


def database(path):
    conn = db_schema.init_db(path)
    for key in ("Alice-Realm", "Bob-Realm", "Alice-"):
        conn.execute("INSERT INTO scans(char_key, scanned_at) VALUES(?, '2026-12-01 10:00:00')", (key,))
    conn.commit()
    return conn


@pytest.fixture
def conn(tmp_path):
    connection = database(tmp_path / "moves.db")
    yield connection
    connection.close()


def variable(cells="1,2,3;4,5,6", source="100-000001", key="Alice-Realm", way="foot", zone=ZONE, art=None, **more):
    return {"version": 1, "source": source, "chars": {key: {zone: {way: cells}}}, "art": art or {}, **more}


def rows(conn):
    return conn.execute("SELECT source, file_key, char_key, zone, grid, rows, way, cells FROM movement ORDER BY 1, 2, 7").fetchall()


def picture(explored=None):
    return {"width": 1002, "height": 668, "tileWidth": 256, "tileHeight": 256, "tiles": {i: 100 + i for i in range(1, 13)},
            **({"explored": explored} if explored is not None else {})}


def part(x, files=(7,)):
    return {"x": x, "y": 2, "w": 300, "h": 200, "files": {i: f for i, f in enumerate(files, 1)}}


def test_the_version_is_the_one_of_the_addon():
    text = ADDON_MOVES.read_text(encoding="utf-8")
    assert int(re.search(r"(?m)^local VERSION = (\d+)", text)[1]) == importer.MOVES_VERSION


def test_a_new_database_and_a_migrated_one_have_the_same_tables_and_nothing_is_lost(tmp_path):
    fresh = database(tmp_path / "fresh.db")
    old = database(tmp_path / "old.db")
    for table in ("movement", "movement_art", "movement_layers", "movement_world"):
        old.execute(f"DROP TABLE {table}")
    for column in ("from_name", "to_name"):                        # a schema 9 file does not have them either (schema 12)
        old.execute(f"ALTER TABLE flight_routes DROP COLUMN {column}")
    for column in ("combat_seconds", "dead_seconds", "rested_seconds", "group_seconds"):      # nor these (schema 13)
        old.execute(f"ALTER TABLE session_zones DROP COLUMN {column}")
    old.execute("ALTER TABLE session_flights DROP COLUMN seconds")
    old.execute("DROP TABLE movement_spots")                       # nor what schema 14 added
    for table, added in (("sessions", ("xp_gained", "xp_levels", "level_start", "level_stop")),
                         ("session_zones", ("xp", "levels", "gained", "spent", "deaths", "quests", "kills", "blows", "level_min", "level_max"))):
        for column in added:
            old.execute(f"ALTER TABLE {table} DROP COLUMN {column}")
    for column in ("warband", "level_progress"):                   # nor what schema 15 added
        old.execute(f"ALTER TABLE sessions DROP COLUMN {column}")
    old.execute("PRAGMA user_version = 9")
    old.commit()
    old.close()
    migrated = db_schema.init_db(tmp_path / "old.db")
    schema = "SELECT name, sql FROM sqlite_master WHERE name LIKE 'movement%' ORDER BY name"
    assert migrated.execute(schema).fetchall() == fresh.execute(schema).fetchall() and len(fresh.execute(schema).fetchall()) >= 3
    assert db_schema.schema_version(migrated) == db_schema.SCHEMA_VERSION
    assert migrated.execute("SELECT COUNT(*) FROM scans").fetchone()[0] == 3
    assert list(tmp_path.rglob(f"*.pre-v{db_schema.SCHEMA_VERSION}.bak"))
    fresh.close()
    migrated.close()


def test_the_movement_is_stored_and_the_same_file_again_changes_nothing(conn):
    assert importer.import_moves(conn, variable())[:4] == ("ok", 1, 0, 0)
    before = rows(conn)
    assert before == [("100-000001", "Alice-Realm", "Alice-Realm", "m1413", 200, 133, "foot", "1,2,3;4,5,6")]
    assert importer.import_moves(conn, variable())[:4] == ("ok", 0, 0, 1)
    assert rows(conn) == before


def test_the_larger_value_stays_an_older_file_takes_nothing_away(conn):
    importer.import_moves(conn, variable("1,2,3;4,5,6"))
    assert importer.import_moves(conn, variable("1,2,9;7,8,1"))[:4] == ("ok", 0, 1, 0)
    assert rows(conn)[0][7] == "1,2,9;4,5,6;7,8,1"
    assert importer.import_moves(conn, variable("1,2,3"))[:4] == ("ok", 0, 0, 1)
    assert rows(conn)[0][7] == "1,2,9;4,5,6;7,8,1"


def test_another_recording_is_kept_beside_the_first(conn):
    importer.import_moves(conn, variable())
    importer.import_moves(conn, variable("1,2,1", source="200-000002"))
    assert [(r[0], r[7]) for r in rows(conn)] == [("100-000001", "1,2,3;4,5,6"), ("200-000002", "1,2,1")]


def test_folding_two_keys_keeps_every_row_and_the_next_import_adds_none(conn):
    importer.import_moves(conn, variable("1,2,3", key="Alice-Realm"))
    importer.import_moves(conn, variable("1,2,4", key="Alice-"))
    aliases = {"Alice-Realm": "Alice-"}
    conn.execute("DELETE FROM scans WHERE char_key = 'Alice-Realm'")
    conn.commit()
    assert importer.folded_keys(conn, aliases) == aliases          # found by its movement alone
    importer.fold_chars(conn, aliases)
    assert [(r[1], r[2], r[7]) for r in rows(conn)] == [("Alice-", "Alice-", "1,2,4"), ("Alice-Realm", "Alice-", "1,2,3")]
    assert importer.import_moves(conn, variable("1,2,3", key="Alice-Realm"), aliases=aliases)[:4] == ("ok", 0, 0, 1)
    assert len(rows(conn)) == 2


def test_deleting_a_character_removes_its_movement_and_keeps_the_pictures(conn):
    importer.import_moves(conn, variable(art={"m1413": picture({"a": part(1)})}))
    importer.import_moves(conn, variable(key="Bob-Realm"))
    importer.delete_chars(conn, ["Alice-Realm"])
    assert [r[2] for r in rows(conn)] == ["Bob-Realm"]
    assert conn.execute("SELECT COUNT(*) FROM movement_layers").fetchone()[0] == 1


@pytest.mark.parametrize("skip", [["Alice-Realm"], ["Alice-"]])
def test_the_blacklist_holds_for_the_key_of_the_file_and_the_key_it_maps_to(conn, skip):
    result = importer.import_moves(conn, variable(), skip=skip, aliases={"Alice-Realm": "Alice-"})
    assert result.status == "ok" and rows(conn) == []


def test_a_key_without_a_scan_is_left_out_and_named(conn):
    result = importer.import_moves(conn, variable(key="Carl-Realm"))
    assert result.unknown == ("Carl-Realm",) and rows(conn) == []


@pytest.mark.parametrize("bad", [
    variable("1,2"), variable("1,2,3;"), variable("200,2,3"), variable("1,133,3"), variable("-1,2,3"), variable("1,2,x"),
    variable(zone="m1413"), variable(zone="m1413:0x133"), variable(zone="m1413:2000x133"), variable(way="Foot; DROP"),
])
def test_what_is_not_the_form_of_the_addon_is_skipped_and_counted(conn, bad):
    result = importer.import_moves(conn, bad)
    assert result.status == "ok" and result.skipped == 1 and rows(conn) == []


@pytest.mark.parametrize("bad, status", [
    ([], "invalid"), ({"version": 2}, "too_new"), ({"version": "1"}, "invalid"), ({"version": 1}, "invalid"),
    ({"version": 1, "source": "a", "chars": []}, "invalid"),
])
def test_a_variable_that_cannot_be_read_changes_nothing(conn, bad, status):
    assert importer.import_moves(conn, bad).status == status
    assert rows(conn) == []


def test_without_the_variable_nothing_happens(conn):
    assert importer.import_moves(conn, None).status == "absent"


def test_a_database_error_stores_none_of_it_and_keeps_the_scans(conn):
    conn.execute("DROP TABLE movement_art")
    conn.commit()
    result = importer.import_moves(conn, variable(art={"m1413": picture()}))
    assert result.status == "error" and rows(conn) == []
    assert conn.execute("SELECT COUNT(*) FROM scans").fetchone()[0] == 3


def test_discovered_parts_are_only_added_and_a_new_one_at_the_same_place_replaces(conn):
    importer.import_moves(conn, variable(art={"m1413": picture({"a": part(1), "b": part(5)})}))
    importer.import_moves(conn, variable(art={"m1413": picture({"a": part(1, (9,))})}))
    importer.import_moves(conn, variable(art={"m1413": picture()}))
    assert conn.execute("SELECT x, files FROM movement_layers ORDER BY x").fetchall() == [(1, "[9]"), (5, "[7]")]
    assert conn.execute("SELECT width, height, tile_width, tile_height FROM movement_art").fetchall() == [(1002, 668, 256, 256)]


def test_an_unusable_picture_or_part_is_counted(conn):
    bad_picture = {**picture(), "tiles": {1: 5}}
    result = importer.import_moves(conn, variable(art={"m1": bad_picture, "m2": picture({"a": {"x": 1}, "b": part(3)})}))
    assert result.skipped == 2
    assert conn.execute("SELECT zone FROM movement_art").fetchall() == [("m2",)]
    assert conn.execute("SELECT zone, x FROM movement_layers").fetchall() == [("m2", 3)]


def test_the_lines_of_the_import():
    from app import stat_parser
    assert stat_parser.moves_lines(importer.MovesResult("absent")) == []
    assert stat_parser.moves_lines(importer.MovesResult("ok")) == []
    lines = stat_parser.moves_lines(importer.MovesResult("ok", new=2, skipped=1, unknown=("Carl-Realm",)))
    assert len(lines) == 3 and "2" in lines[0] and "Carl-Realm" in lines[2]
    for status in ("too_new", "invalid", "error"):
        assert len(stat_parser.moves_lines(importer.MovesResult(status, detail="x"))) == 1


def spot_rows(conn):
    return conn.execute("SELECT char_key, zone, grid, rows, what, cells FROM movement_spots ORDER BY char_key, zone, what").fetchall()


def spots(cells="1,2,30", key="Alice-Realm", what="xp"):
    return {key: {ZONE: {what: cells}}}


def test_the_spots_are_stored_apart_from_the_movement(conn):
    assert importer.import_moves(conn, variable(spots=spots()))[:4] == ("ok", 1, 0, 0)
    assert spot_rows(conn) == [("Alice-Realm", "m1413", 200, 133, "xp", "1,2,30")]
    assert [row[6] for row in rows(conn)] == ["foot"]


def test_of_a_cell_the_larger_value_stays(conn):
    importer.import_moves(conn, variable(spots=spots("1,2,30;4,5,6")))
    importer.import_moves(conn, variable(spots=spots("1,2,90;7,8,1")))
    importer.import_moves(conn, variable(spots=spots("1,2,30")))
    assert [row[5] for row in spot_rows(conn)] == ["1,2,90;4,5,6;7,8,1"]


@pytest.mark.parametrize("bad", ["x", {"Alice-Realm": "x"}, {"Alice-Realm": {"nonsense": {}}}, {"Alice-Realm": {ZONE: {"xp": "1,2"}}},
                                 {"Alice-Realm": {ZONE: {"XP!": "1,2,3"}}}])
def test_unusable_spots_are_counted_and_the_movement_is_stored(conn, bad):
    result = importer.import_moves(conn, variable(spots=bad))
    assert result.status == "ok" and result.skipped == 1 and spot_rows(conn) == [] and len(rows(conn)) == 1


def test_spots_of_a_character_without_a_scan_or_deleted_on_purpose_are_left_out(conn):
    result = importer.import_moves(conn, variable(spots={**spots(key="Nobody-Realm"), **spots(key="Bob-Realm")}), skip=["Bob-Realm"])
    assert result.unknown == ("Nobody-Realm",) and spot_rows(conn) == []


def test_deleting_and_folding_a_character_take_its_spots_along(conn):
    importer.import_moves(conn, variable(spots={**spots(key="Alice-"), **spots(key="Bob-Realm")}))
    assert importer.folded_keys(conn, {"Alice-": "Alice-Realm"}) == {"Alice-": "Alice-Realm"}
    importer.fold_chars(conn, {"Alice-": "Alice-Realm"})
    assert [row[0] for row in spot_rows(conn)] == ["Alice-Realm", "Bob-Realm"]
    importer.delete_chars(conn, ["Bob-Realm"])
    assert [row[0] for row in spot_rows(conn)] == ["Alice-Realm"]
