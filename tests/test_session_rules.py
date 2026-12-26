# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
"""The figures of the play sessions: the rules (session_rules) and the payload field of the stats page."""
from datetime import datetime

from pages import page_payload
from rules import session_rules
from store import db_schema
from store import importer

AT = 1794501092          # an epoch in November 2026


def session(start, seconds, money=(None, None), gross=(None, None)):
    return {"start": start, "stop": start + seconds, "money_start": money[0], "money_stop": money[1], "gained": gross[0], "spent": gross[1]}


def test_count_total_and_average_per_character_and_over_all():
    result = session_rules.summary({"A-": [session(AT, 100), session(AT + 500, 300)], "B-": [session(AT, 50)]})
    assert {k: result["chars"]["A-"][k] for k in ("count", "seconds", "avg")} == {"count": 2, "seconds": 400, "avg": 200}
    assert result["total"] == {"count": 3, "seconds": 450, "avg": 150}          # 450 / 3, not the mean of 200 and 50


def test_the_newest_session_with_its_gold():
    newest = session(AT + 1000, 60, money=(1000, 700), gross=(100, 400))
    result = session_rules.summary({"A-": [newest, session(AT, 100, money=(1, 5000))]})          # the order does not matter
    assert result["chars"]["A-"]["last"] == {"start": AT + 1000, "seconds": 60, "net": -300, "gained": 100, "spent": 400}


def test_unknown_gold_stays_unknown_never_zero():
    for money in ((None, 500), (500, None), (None, None)):
        last = session_rules.summary({"A-": [session(AT, 60, money=money)]})["chars"]["A-"]["last"]
        assert last["net"] is None and last["gained"] is None and last["spent"] is None
    assert session_rules.summary({"A-": [session(AT, 60, money=(5, 5))]})["chars"]["A-"]["last"]["net"] == 0          # a real zero


def test_nobody_with_a_session():
    assert session_rules.summary({}) is None and session_rules.summary({"A-": []}) is None
    assert list(session_rules.summary({"A-": [], "B-": [session(AT, 10)]})["chars"]) == ["B-"]


def database(path, keys=("A-", "B-")):
    conn = db_schema.init_db(path)
    for key in keys:
        importer.import_data(conn, {"meta": {1: {"name": "Deaths", "cat": "Combat"}},
                                    "chars": {key: {"scannedAt": "2026-10-01 10:00:00", "scannedEpoch": 1, "class": "Mage", "level": 80,
                                                    "faction": "Alliance", "stats": {1: "1"}}}})
    return conn


def records(*items):
    return {"version": 1, "sessions": {i: {"key": key, "start": start, "stop": start + seconds, "money": {"start": 100, "stop": 700}}
                                       for i, (key, start, seconds) in enumerate(items, 1)}}


def test_the_payload_carries_the_figures_of_the_characters_of_the_page(tmp_path):
    conn = database(tmp_path / "s.db")
    importer.import_sessions(conn, records(("A-", AT, 60), ("B-", AT, 40), ("Nobody-", AT, 999)))          # no scan: not a character of the page
    payload = page_payload.build_payload(conn, "en")
    field = payload["sessions"]
    assert sorted(field["chars"]) == ["A-", "B-"] and field["total"] == {"count": 2, "seconds": 100, "avg": 50}
    assert field["chars"]["A-"]["last"]["start"] == datetime.fromtimestamp(AT).strftime(importer.SCAN_TIME_FORMAT)
    assert field["chars"]["A-"]["last"]["net"] == 600 and field["chars"]["A-"]["last"]["gained"] is None


def test_a_character_kept_off_the_page_is_not_in_the_figures(tmp_path):
    conn = database(tmp_path / "s.db")
    importer.import_sessions(conn, records(("A-", AT, 60), ("B-", AT, 40)))
    field = page_payload.build_payload(conn, "en", rules=[{"type": "char", "value": "B-"}])["sessions"]
    assert list(field["chars"]) == ["A-"] and field["total"]["seconds"] == 60


def test_no_field_without_sessions_or_before_schema_5(tmp_path):
    conn = database(tmp_path / "s.db")
    assert "sessions" not in page_payload.build_payload(conn, "en")
    conn.execute("DROP TABLE session_stats")
    conn.execute("DROP TABLE sessions")
    assert "sessions" not in page_payload.build_payload(conn, "en")


def test_a_time_no_calendar_has_is_unknown_and_the_figures_stay(tmp_path):
    conn = database(tmp_path / "s.db", keys=("A-",))
    importer.import_sessions(conn, records(("A-", AT, 60)))
    conn.execute("UPDATE sessions SET started_at = ?, stopped_at = ?", (10 ** 17, 10 ** 17 + 60))
    entry = page_payload.build_payload(conn, "en")["sessions"]["chars"]["A-"]
    assert entry["count"] == 1 and entry["seconds"] == 60 and entry["last"]["start"] is None
