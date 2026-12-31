# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
# The tool layer src/ask: what the tools answer and, above all, what they never show.

import json
import sqlite3
from datetime import datetime

import pytest

from ask import access, answers, catalog
from store import db_schema


def epoch(*parts):
    return int(datetime(*parts).timestamp())


def make_database(path):
    """Catless and Dogmar are visible; Secret (hidden by a rule), Gone (blacklisted) and Ghost (a session, no scan) are not."""
    conn = db_schema.init_db(path)
    scans = [(1, "Catless-Realm", "2026-10-20 10:00:00", "Druid", 10), (2, "Catless-Realm", "2026-11-05 10:00:00", "Druid", 20),
             (3, "Dogmar-Realm", "2026-11-03 10:00:00", "Mage", 30), (4, "Dogmar-Realm", "2026-11-04 10:00:00", "Mage", 31),
             (5, "Secret-Realm", "2026-10-20 10:00:00", "Rogue", 76), (6, "Secret-Realm", "2026-11-05 10:00:00", "Rogue", 77),
             (7, "Gone-Realm", "2026-11-05 10:00:00", "Monk", 55)]
    conn.executemany("INSERT INTO scans(scan_id, char_key, scanned_at, class, level) VALUES(?,?,?,?,?)", scans)
    conn.executemany("INSERT INTO stat_defs(stat_id, name, category) VALUES(?,?,?)",
                     [(-1, "playedTotal", "played"), (7, "Total deaths", "Deaths"), (8, "Deaths from falling", "Deaths"),
                      (9, "Gold looted", "Wealth"), (10, "Secret handshakes", "Social")])
    values = [(1, 7, "3", 3), (2, 7, "10", 10), (1, 8, "--", None), (2, 8, "2", 2), (1, 9, "5g 0s 0c", 50000), (2, 9, "4g 0s 0c", 40000),
              (1, -1, "1h", 3600), (2, -1, "3h", 10800), (3, 7, "1", 1), (4, 7, "5", 5),
              (5, 7, "900001", 900001), (6, 7, "900009", 900009), (6, 10, "900077", 900077), (7, 7, "800008", 800008)]
    conn.executemany("INSERT INTO stat_values(scan_id, stat_id, value_text, value_num) VALUES(?,?,?,?)", values)
    conn.executemany("INSERT INTO sessions(char_key, started_at, stopped_at, afk_seconds, money_gained, money_spent) VALUES(?,?,?,?,?,?)", [
        ("Catless-Realm", epoch(2026, 10, 19, 20), epoch(2026, 10, 19, 21), 60, 100, 40),
        ("Catless-Realm", epoch(2026, 11, 2, 23, 30), epoch(2026, 11, 3, 1, 30), None, 200, 0),
        ("Secret-Realm", epoch(2026, 11, 2, 1), epoch(2026, 11, 2, 9), 0, 900002, 0),
        ("Gone-Realm", epoch(2026, 11, 2, 1), epoch(2026, 11, 2, 9), 0, 800002, 0),
        ("Ghost-Realm", epoch(2026, 11, 2, 1), epoch(2026, 11, 2, 9), 0, 700002, 0)])
    conn.commit()
    conn.close()


@pytest.fixture
def sources(tmp_path):
    path = tmp_path / "wow_stats.db"
    make_database(path)
    return [access.Source("Retail", path, ({"type": "char", "value": "Secret-Realm"},), ("Gone-Realm",))]


# every tool in every way that reaches all characters
EVERY_CALL = [
    ("list_characters", {}),
    ("find_stats", {"query": "deaths"}), ("find_stats", {"query": "secret"}), ("find_stats", {"query": "zzzz"}),
    ("stat_history", {"character": "Catless", "stat": "7"}), ("stat_history", {"character": "zzzz", "stat": "7"}),
    ("compare_characters", {"stat": "Total deaths"}), ("compare_characters", {"stat": "Gold looted"}),
    ("changes_since", {"since": "2026-11-01", "stat": "Gold looted", "combine": "sum"}),
    ("changes_since", {"since": "2026-11-01"}), ("changes_since", {"since": "2026-11-01", "stat": "deaths"}),
    ("changes_since", {"since": "2026-11-01", "stat": "deaths", "combine": "sum"}),
    ("sessions", {}), ("sessions", {"since": "2026-11-01"}),
]
NEVER_SHOWN = ("Secret-Realm", "Rogue", "77", "9000", "Gone-Realm", "Monk", "8000", "Ghost", "7000", "Secret handshakes", "90g", "80g", "70g")


@pytest.mark.parametrize("name, arguments", EVERY_CALL)
def test_no_tool_shows_a_hidden_deleted_or_scanless_character(sources, name, arguments):
    text = json.dumps(catalog.call(sources, name, arguments))
    assert [word for word in NEVER_SHOWN if word in text] == []


def test_the_calls_above_cover_every_tool():
    assert {name for name, _ in EVERY_CALL} == set(catalog.BY_NAME)


def test_asking_for_a_hidden_character_is_like_asking_for_none(sources):
    hidden = catalog.call(sources, "stat_history", {"character": "Secret-Realm", "stat": "7"})
    none = catalog.call(sources, "stat_history", {"character": "Nobody-Realm", "stat": "7"})
    assert hidden["characters"] == none["characters"] == ["Catless-Realm", "Dogmar-Realm"]
    assert hidden["error"].replace("Secret-Realm", "X") == none["error"].replace("Nobody-Realm", "X")


def test_list_characters(sources):
    answer = catalog.call(sources, "list_characters")
    assert answer["count"] == 2
    catless = answer["characters"][0]
    assert catless["character"] == "Catless-Realm" and catless["level"] == 20 and catless["race"] == "no data"
    assert catless["last_scan"] == "2026-11-05 10:00:00 (Thursday)"


def test_stat_history_shows_text_number_and_unit(sources):
    answer = catalog.call(sources, "stat_history", {"character": "catless", "stat": "Gold looted"})
    assert [p["value"] for p in answer["values"]] == ["5g 0s 0c", "4g 0s 0c"] and "number" not in answer["values"][0]
    assert answer["unit"] == "money"
    assert "was read as Catless-Realm" in answer["notes"][0]


def test_an_ambiguous_statistic_is_asked_back_and_a_near_name_is_resolved(sources):
    asked = catalog.call(sources, "stat_history", {"character": "Catless-Realm", "stat": "deaths"})
    assert "did you mean" in asked["error"] and {c["id"] for c in asked["candidates"]} == {7, 8}
    near = catalog.call(sources, "stat_history", {"character": "Catles-Realm", "stat": "Total deths"})
    assert near["id"] == 7 and len(near["notes"]) == 2


def test_changes_since_computes_from_the_last_scan_before_the_day(sources):
    answer = catalog.call(sources, "changes_since", {"since": "2026-11-01", "character": "Catless-Realm", "stat": "deaths"})
    (result,) = answer["results"]
    assert result["compared_from"].startswith("2026-10-20") and result["level_before"] == 10
    total, falling = result["changes"]
    assert total["difference"] == 7
    assert falling == {"statistic": "Deaths from falling", "category": "Deaths", "id": 8, "before": "no data", "now": "2"}
    looted = catalog.call(sources, "changes_since", {"since": "2026-11-01", "character": "Catless-Realm", "stat": "Gold looted"})
    assert looted["results"][0]["changes"][0]["difference"] == "-1g 0s 0c"
    assert looted["results"][0]["note"] == "counted from the last scan before 2026-11-01"
    assert looted["results"][0]["changes"][0]["note"] == answers.WENT_DOWN


def test_changes_since_without_a_statistic_is_an_overview(sources):
    answer = catalog.call(sources, "changes_since", {"since": "2026-11-01"})
    catless, dogmar = answer["results"]
    assert catless["played_time_added"] == {"seconds": 7200, "as_text": "2h 0m"}
    assert catless["changed_statistics_per_category"] == {"Deaths": 2, "Wealth": 1}
    assert dogmar["played_time_added"] == "no data"
    assert dogmar["note"].startswith("no scan before 2026-11-01")


def test_changes_since_without_a_new_scan_says_so(sources):
    answer = catalog.call(sources, "changes_since", {"since": "2026-12-01", "stat": "deaths"})
    assert [r["note"] for r in answer["results"]] == ["no new scan since 2026-12-01"] * 2
    assert "changes" not in answer["results"][0]


def test_changes_are_combined_only_when_asked_for(sources):
    answer = catalog.call(sources, "changes_since", {"since": "2026-11-01", "stat": "Total deaths", "combine": "sum"})
    (combined,) = answer["combined"]
    assert combined["value"] == 11 and combined["characters_counted"] == 2 and "results" not in answer
    assert [c["character"] for c in combined["counted"]] == ["Catless-Realm", "Dogmar-Realm"] and combined["not_counted"] == []
    assert combined["counted"][1]["from"].startswith("2026-11-03")
    money = catalog.call(sources, "changes_since", {"since": "2026-11-01", "stat": "Gold looted", "combine": "sum"})["combined"][0]
    assert money["value"] == "-1g 0s 0c" and money["not_counted"] == [{"character": "Dogmar-Realm", "why": "no data"}]
    assert "needs a statistic" in catalog.call(sources, "changes_since", {"since": "2026-11-01", "combine": "sum"})["error"]


def test_sessions_count_on_the_day_they_started_and_unknown_is_never_zero(sources):
    answer = catalog.call(sources, "sessions", {"since": "2026-11-02", "until": "2026-11-02"})
    catless, dogmar = answer["results"]
    assert catless["sessions"] == 1 and catless["session_time"]["seconds"] == 7200
    assert catless["afk_time"] == "no data" and catless["money_gained"] == "0g 2s 0c" and catless["money_balance"] == "0g 2s 0c"
    assert catless["recorded_since"].startswith("2026-10-19")
    assert dogmar["note"].startswith("no recording") and "session_time" not in dogmar
    assert answer["all_characters"]["sessions"] == 1
    later = catalog.call(sources, "sessions", {"since": "2026-12-01", "character": "Catless-Realm"})
    assert later["results"][0]["note"] == "no session recorded in this period"


def test_compare_characters_puts_the_highest_first(sources):
    (found,) = catalog.call(sources, "compare_characters", {"stat": "Total deaths"})["comparisons"]
    assert [(r["character"], r["value"]) for r in found["highest_first"]] == [("Catless-Realm", "10"), ("Dogmar-Realm", "5")]
    (gold,) = catalog.call(sources, "compare_characters", {"stat": "Gold looted"})["comparisons"]
    assert gold["unit"] == "money" and gold["highest_first"][-1]["value"] == "no data"
    assert "did you mean" in catalog.call(sources, "compare_characters", {"stat": "deaths"})["error"]
    assert "no statistic" in catalog.call(sources, "compare_characters", {"stat": "zzzz"})["error"]


def test_a_candidate_of_a_did_you_mean_can_be_passed_back(sources, tmp_path):
    second = tmp_path / "forever.db"
    make_database(second)
    both = sources + [access.Source("Forever", second)]
    asked = catalog.call(both, "stat_history", {"character": "Catless", "stat": "7"})
    assert asked["candidates"] == ["Catless-Realm (Forever)", "Catless-Realm (Retail)"]
    for candidate in asked["candidates"]:
        answer = catalog.call(both, "stat_history", {"character": candidate, "stat": "7"})
        assert answer["version"] in candidate and "notes" not in answer
    hidden = catalog.call(both, "stat_history", {"character": "Secret-Realm (Retail)", "stat": "7"})
    assert "no character" in hidden["error"]


@pytest.mark.parametrize("name, arguments, part", [
    ("nothing", {}, "no tool"),
    ("find_stats", {}, "missing argument query"),
    ("find_stats", {"query": "x", "limit": 3}, "unknown argument limit"),
    ("find_stats", {"query": ["x"]}, "has to be text"),
    ("find_stats", "deaths", "an object"),
    ("changes_since", {"since": "November"}, "has to be a date"),
    ("list_characters", {"version": "Classic"}, "unknown game version"),
])
def test_a_wrong_call_is_an_answer_not_an_exception(sources, name, arguments, part):
    assert part in catalog.call(sources, name, arguments)["error"]


def version_of(path, number):
    conn = sqlite3.connect(path)
    conn.execute(f"PRAGMA user_version = {number}")
    conn.close()


@pytest.mark.parametrize("number, part", [(db_schema.SCHEMA_VERSION - 1, "older version"), (db_schema.SCHEMA_VERSION + 1, "newer version")])
def test_a_database_of_another_schema_is_refused_and_left_alone(sources, number, part):
    path = sources[0].db_path
    version_of(path, number)
    before = path.read_bytes()
    answer = catalog.call(sources, "list_characters")
    assert answer["count"] == 0 and part in answer["unavailable"][0]["reason"]
    assert path.read_bytes() == before


def test_a_missing_a_locked_and_a_broken_database_are_messages(sources, tmp_path):
    broken = tmp_path / "broken.db"
    broken.write_bytes(b"no database " * 100)
    other = [access.Source("Forever", tmp_path / "none.db"), access.Source("Classic", broken)]
    answer = catalog.call(sources + other, "list_characters")
    assert answer["count"] == 2 and [u["version"] for u in answer["unavailable"]] == ["Forever", "Classic"]
    assert not (tmp_path / "none.db").exists()
    writer = sqlite3.connect(sources[0].db_path)
    writer.execute("BEGIN EXCLUSIVE")
    try:
        assert "in use" in catalog.call(sources, "list_characters")["unavailable"][0]["reason"]
    finally:
        writer.close()


def test_the_database_is_free_again_after_a_call(sources):
    catalog.call(sources, "stat_history", {"character": "Catless-Realm", "stat": "deaths"})          # ends in a refusal
    writer = sqlite3.connect(sources[0].db_path, timeout=0)
    writer.execute("BEGIN EXCLUSIVE")
    writer.close()
