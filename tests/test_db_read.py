# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
# store/db_read.py: the read-only queries on the statistics database.

import sqlite3

import pytest

from store import db_read, db_schema, stat_values


@pytest.fixture
def database(tmp_path):
    path = tmp_path / "wow_stats.db"
    conn = db_schema.init_db(path)
    conn.executemany("INSERT INTO scans(char_key, scanned_at, class, level) VALUES(?,?,?,?)",
                     [("B-Two", "2026-01-02 10:00:00", "Mage", 5), ("A-One", "2026-01-03 10:00:00", "Druid", 20),
                      ("A-One", "2026-01-01 10:00:00", "Druid", 10)])
    conn.execute("INSERT INTO stat_defs(stat_id, name, category) VALUES(7, 'Deaths', 'General')")
    conn.executemany("INSERT INTO stat_values(scan_id, stat_id, value_text, value_num) VALUES(?, 7, ?, ?)", [(2, "3", 3), (1, "9", 9)])
    conn.executemany("INSERT INTO sessions(char_key, started_at, stopped_at) VALUES('A-One', ?, ?)",
                     [(1_700_000_000, 1_700_000_600), (10**15, 10**15)])
    conn.commit()
    conn.close()
    return path


def test_the_connection_cannot_write_and_creates_no_file(database, tmp_path):
    conn = db_read.open_readonly(database)
    with pytest.raises(sqlite3.OperationalError):
        conn.execute("DELETE FROM scans")
    conn.close()
    with pytest.raises(sqlite3.OperationalError):
        db_read.open_readonly(tmp_path / "missing.db")
    assert not (tmp_path / "missing.db").exists()


def test_newest_and_first_scan_go_by_time_not_by_row(database):
    conn = db_read.open_readonly(database)
    assert [(r[1], r[2], r[4]) for r in db_read.newest_scans(conn)] == [("A-One", "2026-01-03 10:00:00", 20), ("B-Two", "2026-01-02 10:00:00", 5)]
    assert db_read.first_scans(conn)["A-One"] == ("2026-01-01 10:00:00", 10)
    conn.close()


def test_values_and_sessions_of_one_character(database):
    conn = db_read.open_readonly(database)
    assert db_read.stat_names(conn) == {7: ("Deaths", "General")}
    assert list(db_read.char_values(conn, "A-One")) == [(2, 7, "3", 3)]
    (session,) = db_read.sessions_of(conn, "A-One")            # the one with a time no calendar has is left out alone
    assert session["money_start"] is None and session["start"] < session["stop"]
    assert db_read.sessions_of(conn, "B-Two") is None
    conn.close()


def test_the_unit_of_a_statistic():
    assert stat_values.unit_of(-1, False) == "seconds"
    assert stat_values.unit_of(7, True) == "gold"
    assert stat_values.unit_of(7, False) == "number"
