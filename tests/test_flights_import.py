# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
"""The flights of the play sessions in the database (schema 9): what is stored, what is left out and counted, and what happens to them when a
session grows, a character is merged or deleted, or the database refuses."""

import sqlite3

import pytest

from store import importer
from store.importer import SessionsResult
from test_sessions_import import NEW, OLD, conn, counted, ids, rec, table, twin_scans  # noqa: F401  (conn is a fixture)

A, B = "1414:1000,2000:3000,2000", "1414:3000,2000:1000,2000"
ROUTES = {A: {"map": 1414, "path": "1000,2000;2000,2500;3000,2000"}, B: {"map": 1414, "path": "3000,2000;1000,2000"}}


def flights(conn):
    """Every row with the character of its session; a row that hangs on no session shows with None."""
    return conn.execute("SELECT s.char_key, f.route, f.count FROM session_flights f LEFT JOIN sessions s USING (session_id) "
                        "ORDER BY s.char_key, f.route").fetchall()


def routes(conn):
    return conn.execute("SELECT route, map_id, path FROM flight_routes ORDER BY route").fetchall()


def test_the_flights_of_a_session_and_the_ways_are_stored(conn):
    result = importer.import_sessions(conn, table(rec(flights={B: 1, A: 3}), flightRoutes=ROUTES))
    assert counted(result) == SessionsResult("ok", new=1)
    assert flights(conn) == [("A-B", A, 3), ("A-B", B, 1)]
    assert routes(conn) == [(A, 1414, "1000,2000;2000,2500;3000,2000"), (B, 1414, "3000,2000;1000,2000")]


def test_the_same_file_again_changes_nothing(conn):
    variable = table(rec(flights={B: 1, A: 3}), flightRoutes=ROUTES)
    importer.import_sessions(conn, variable)
    before = (flights(conn), routes(conn), ids(conn))
    result = importer.import_sessions(conn, variable)
    assert counted(result) == SessionsResult("ok", unchanged=1) and result.touched == ()
    assert (flights(conn), routes(conn), ids(conn)) == before


def test_a_session_stored_without_flights_gets_them_from_the_next_import(conn):
    importer.import_sessions(conn, table(rec()))
    before = ids(conn)
    result = importer.import_sessions(conn, table(rec(flights={A: 1}), flightRoutes=ROUTES))      # the same end: only the flights are new
    assert counted(result) == SessionsResult("ok", updated=1) and ids(conn) == before and flights(conn) == [("A-B", A, 1)]


def test_a_later_state_replaces_the_flights_and_an_older_one_does_not(conn):
    importer.import_sessions(conn, table(rec(flights={A: 1})))
    importer.import_sessions(conn, table(rec(stop=1700, flights={A: 2, B: 1})))
    assert flights(conn) == [("A-B", A, 2), ("A-B", B, 1)]
    assert importer.import_sessions(conn, table(rec(stop=1650, flights={A: 9}))).unchanged == 1
    assert flights(conn) == [("A-B", A, 2), ("A-B", B, 1)]


def test_a_new_way_replaces_the_old_one_and_a_route_that_is_not_in_the_file_stays(conn):
    importer.import_sessions(conn, table(rec(), flightRoutes=ROUTES))
    importer.import_sessions(conn, table(rec(), flightRoutes={A: {"map": 1414, "path": "1000,2000;3000,2000"}}))
    assert routes(conn) == [(A, 1414, "1000,2000;3000,2000"), (B, 1414, "3000,2000;1000,2000")]


@pytest.mark.parametrize("bad, parts", [("x", 1), ({A: 0}, 1), ({A: -1}, 1), ({A: "2"}, 1), ({A: 1.5}, 1), ({A: 2 ** 70}, 1), ({A: True}, 1), ({"": 1}, 1),
                                        ({5: 1}, 1), ({A: None, 5: 1}, 2)])
def test_an_unusable_count_is_left_out_and_counted_and_the_session_stays(conn, bad, parts):
    result = importer.import_sessions(conn, table(rec(flights=bad)))
    assert counted(result) == SessionsResult("ok", new=1, parts=parts) and flights(conn) == []
    if isinstance(bad, dict):
        assert importer.import_sessions(conn, table(rec(start=5000, stop=5100, flights={**bad, B: 4}))).parts == parts
        assert flights(conn) == [("A-B", B, 4)]


@pytest.mark.parametrize("bad", ["x", {}, {"map": 0, "path": "1,1;2,2"}, {"map": "5", "path": "1,1;2,2"}, {"map": 5}, {"map": 5, "path": 7},
                                 {"map": 5, "path": ""}, {"map": 5, "path": "1,1"}, {"map": 5, "path": "1,1;"}, {"map": 5, "path": "1,1;2"},
                                 {"map": 5, "path": "1,1;2,10001"}, {"map": 5, "path": "1,1;-2,2"}, {"map": 5, "path": "1,1;2,2\n"},
                                 {"map": 5, "path": "1,1;2,2\"><script>"}, {"map": 5, "path": "1,1;2,\u0662"}, {"map": 5, "path": ";".join(["1,1"] * 2001)}])
def test_an_unusable_way_is_left_out_and_counted(conn, bad):
    result = importer.import_sessions(conn, table(rec(flights={A: 1}), flightRoutes={A: bad, B: ROUTES[B]}))
    assert result.status == "ok" and result.parts == 1
    assert flights(conn) == [("A-B", A, 1)] and [row[0] for row in routes(conn)] == [B]          # the flight itself still counts


def test_a_list_of_ways_that_is_none_and_a_route_without_a_name_are_counted(conn):
    assert importer.import_sessions(conn, table(rec(), flightRoutes="x")).parts == 1
    assert importer.import_sessions(conn, table(rec(), flightRoutes={5: ROUTES[A], "": ROUTES[A]})).parts == 2
    assert routes(conn) == []


def test_the_flights_move_with_a_merged_key_and_the_later_end_wins(conn):
    twin_scans(conn)
    importer.import_sessions(conn, table(rec(key=OLD, stop=1700, flights={A: 2}), rec(key=NEW, stop=1600, flights={B: 1}),
                                         rec(key=OLD, start=5000, stop=5100, flights={B: 5})))
    importer.fold_chars(conn, {OLD: NEW})
    assert flights(conn) == [(NEW, A, 2), (NEW, B, 5)]


def test_deleting_a_character_leaves_no_flight_of_it_and_the_ways_stay(conn):
    importer.import_sessions(conn, table(rec(key="A-A", flights={A: 1}), rec(key="B-B", flights={A: 2}), flightRoutes=ROUTES))
    importer.delete_chars(conn, ["A-A"])
    assert flights(conn) == [("B-B", A, 2)] and len(routes(conn)) == 2


@pytest.mark.parametrize("name", ["session_flights", "flight_routes"])
def test_a_database_that_refuses_the_flights_stores_nothing_of_the_sessions(conn, name):
    conn.execute(f"CREATE TRIGGER no BEFORE INSERT ON {name} BEGIN SELECT RAISE(ABORT, 'boom'); END")
    result = importer.import_sessions(conn, table(rec(flights={A: 1}), flightRoutes=ROUTES))
    assert result.status == "error" and "boom" in result.detail
    assert ids(conn) == [] and flights(conn) == [] and routes(conn) == []


def test_the_flights_the_addon_keeps_of_dropped_sessions_are_not_imported(conn):
    result = importer.import_sessions(conn, table(rec(), totals={"A-B": {"since": 1, "zones": {}, "flights": {A: 7}}}))
    assert (result.status, result.parts) == ("ok", 0) and flights(conn) == []


def test_two_rows_of_one_route_in_a_session_are_impossible(conn):
    importer.import_sessions(conn, table(rec(flights={A: 1})))
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("INSERT INTO session_flights(session_id, route, count) SELECT session_id, route, 5 FROM session_flights")


def route_names(conn):
    return conn.execute("SELECT route, from_name, to_name FROM flight_routes ORDER BY route").fetchall()


def named(route, **names):
    return {**ROUTES[route], **names}


def test_the_names_of_the_flight_points_are_stored_and_a_route_without_them_has_none(conn):
    ways = {A: named(A, **{"from": "Thunder Bluff, Mulgore", "to": " Orgrimmar, Durotar "}), B: ROUTES[B]}
    result = importer.import_sessions(conn, table(rec(), flightRoutes=ways))
    assert result.parts == 0
    assert route_names(conn) == [(A, "Thunder Bluff, Mulgore", "Orgrimmar, Durotar"), (B, None, None)]


def test_a_file_without_names_deletes_none_and_a_new_name_replaces_the_old_one(conn):
    importer.import_sessions(conn, table(rec(), flightRoutes={A: named(A, **{"from": "Start", "to": "End"})}))
    importer.import_sessions(conn, table(rec(), flightRoutes={A: {"map": 1414, "path": "1000,2000;3000,2000"}}))
    assert route_names(conn) == [(A, "Start", "End")] and routes(conn) == [(A, 1414, "1000,2000;3000,2000")]    # the way itself is the new one
    importer.import_sessions(conn, table(rec(), flightRoutes={A: named(A, **{"to": "Other end"})}))
    assert route_names(conn) == [(A, "Start", "Other end")]


@pytest.mark.parametrize("bad", ["", "   ", 5, True, {}])
def test_an_unusable_name_is_none_and_the_way_is_stored(conn, bad):
    importer.import_sessions(conn, table(rec(), flightRoutes={A: named(A, **{"from": bad, "to": "End"})}))
    assert route_names(conn) == [(A, None, "End")] and routes(conn) == [(A, 1414, ROUTES[A]["path"])]


@pytest.mark.parametrize("times, seconds, parts", [
    ({"r": 90}, 90, 0), (None, None, 0), ({}, None, 0), ({"r": -1}, None, 1), ({"r": "x"}, None, 1), ("x", None, 1), ({"other": 5}, None, 0)])
def test_the_time_of_a_route_is_read_and_an_unusable_one_is_unknown(times, seconds, parts):
    record = {"key": "A-B", "start": 1000, "stop": 1600, "flights": {"r": 2}}
    if times is not None:
        record["flightTimes"] = times
    session, bad = importer.read_session(record)
    assert (session["flights"], bad) == ([("r", 2, seconds)], parts)


def test_a_stored_flight_gets_its_time_from_the_next_import(tmp_path):
    from store import db_schema
    record = {"key": "A-B", "start": 1000, "stop": 1600, "flights": {"r": 2}}
    conn = db_schema.init_db(tmp_path / "wow_stats.db")
    try:
        importer.import_sessions(conn, {"version": 1, "sessions": {1: record}})
        later = dict(record, flightTimes={"r": 90})
        assert importer.import_sessions(conn, {"version": 1, "sessions": {1: later}}).updated == 1
        assert conn.execute("SELECT route, count, seconds FROM session_flights").fetchall() == [("r", 2, 90)]
        assert importer.import_sessions(conn, {"version": 1, "sessions": {1: later}}).unchanged == 1
    finally:
        conn.close()
