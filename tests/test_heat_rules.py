#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
"""The play time per weekday and hour and per day: the rules (heat_rules) and the payload field "heat" of the stats page.
Times are built from local calendar times, so the tests do not depend on the time zone of the computer."""

from datetime import date, datetime, timedelta

from pages import page_payload
from rules import heat_rules
from store import db_schema, importer


def at(*parts) -> int:
    return int(datetime(*parts).timestamp())


def filled(week):
    return {(day, hour): seconds for day, hours in enumerate(week) for hour, seconds in enumerate(hours) if seconds}


def test_a_session_is_cut_at_the_full_hours():
    result = heat_rules.heat([(at(2026, 12, 14, 9, 50, 30), at(2026, 12, 14, 11, 10))])      # a Monday
    assert filled(result["week"]) == {(0, 9): 570, (0, 10): 3600, (0, 11): 600}
    assert result["days"] == {"2026-12-14": 4770}
    assert len(result["week"]) == 7 and all(len(hours) == 24 for hours in result["week"])


def test_midnight_splits_day_and_weekday_and_sunday_is_the_last_row():
    result = heat_rules.heat([(at(2026, 12, 20, 23, 30), at(2026, 12, 21, 0, 15))])          # Sunday into Monday
    assert filled(result["week"]) == {(6, 23): 1800, (0, 0): 900}
    assert result["days"] == {"2026-12-20": 1800, "2026-12-21": 900}


def test_sessions_add_up_and_nothing_is_lost():
    sessions = [(at(2026, 12, 14, 9), at(2026, 12, 14, 9, 20)), (at(2026, 12, 14, 9, 30), at(2026, 12, 14, 9, 45)),
                (at(2026, 10, 24, 22), at(2026, 10, 25, 5)), (at(2027, 3, 27, 23), at(2027, 3, 28, 4))]      # around the clock changes of Europe
    result = heat_rules.heat(sessions)
    total = sum(stop - start for start, stop in sessions)
    assert sum(map(sum, result["week"])) == total and sum(result["days"].values()) == total
    assert result["week"][0][9] >= 35 * 60


def test_a_clock_set_back_does_not_stop_the_loop(monkeypatch):
    class Clock(datetime):
        @classmethod
        def fromtimestamp(cls, seconds, tz=None):                 # after one hour the local clock shows the same hour again
            return datetime(2026, 10, 25, 2, 0) + timedelta(seconds=seconds % 3600)

    monkeypatch.setattr(heat_rules, "datetime", Clock)
    result = heat_rules.heat([(3600, 3600 * 3)])
    assert filled(result["week"]) == {(6, 2): 7200} and result["days"] == {"2026-10-25": 7200}


def test_only_the_newest_53_weeks_of_days_are_kept_the_weekday_figures_keep_all():
    newest = date(2026, 12, 16)                                   # a Wednesday; its week begins on 2026-12-14
    first = date(2026, 12, 14) - timedelta(weeks=52)
    days = (first - timedelta(days=1), first, newest)
    result = heat_rules.heat([(at(d.year, d.month, d.day, 12), at(d.year, d.month, d.day, 13)) for d in days])
    assert list(result["days"]) == [first.isoformat(), newest.isoformat()]
    assert sum(map(sum, result["week"])) == 3 * 3600


def test_broken_sessions_are_left_out():
    good = (at(2026, 12, 14, 9), at(2026, 12, 14, 10))
    broken = [(good[0], good[0]), (good[1], good[0]), (good[0], good[0] + heat_rules.MAX_SECONDS + 1), (2 ** 62, 2 ** 62 + 60)]
    assert heat_rules.heat(broken) is None and heat_rules.heat([]) is None
    assert heat_rules.heat([(good[0], good[0] + 8 * 24 * 3600)]) is None          # the limit is a week, not just any number
    assert heat_rules.heat(broken + [good])["days"] == {"2026-12-14": 3600}
    week = heat_rules.heat([(good[0], good[0] + heat_rules.MAX_SECONDS)])
    assert sum(map(sum, week["week"])) == heat_rules.MAX_SECONDS


def database(path, keys=("A-", "B-")):
    conn = db_schema.init_db(path)
    for key in keys:
        importer.import_data(conn, {"meta": {1: {"name": "Deaths", "cat": "Combat"}},
                                    "chars": {key: {"scannedAt": "2026-10-01 10:00:00", "scannedEpoch": 1, "class": "Mage", "level": 80,
                                                    "faction": "Alliance", "stats": {1: "1"}}}})
    return conn


def records(*items):
    return {"version": 1, "sessions": {i: {"key": key, "start": start, "stop": start + seconds} for i, (key, start, seconds) in enumerate(items, 1)}}


def test_the_payload_counts_the_characters_of_the_page_only(tmp_path):
    conn = database(tmp_path / "s.db")
    importer.import_sessions(conn, records(("A-", at(2026, 12, 14, 9), 60), ("B-", at(2026, 12, 15, 9), 40), ("Nobody-", at(2026, 12, 16, 9), 999)))
    assert page_payload.build_payload(conn, "en")["heat"]["days"] == {"2026-12-14": 60, "2026-12-15": 40}
    hidden = page_payload.build_payload(conn, "en", rules=[{"type": "char", "value": "B-"}])["heat"]
    assert hidden["days"] == {"2026-12-14": 60} and filled(hidden["week"]) == {(0, 9): 60}


def test_no_field_without_sessions_and_for_an_older_database(tmp_path):
    conn = database(tmp_path / "s.db")
    assert "heat" not in page_payload.build_payload(conn, "en")
    conn.execute("DROP TABLE session_stats")
    conn.execute("DROP TABLE sessions")
    assert "heat" not in page_payload.build_payload(conn, "en")
