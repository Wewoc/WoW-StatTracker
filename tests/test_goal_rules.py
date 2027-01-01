# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
# rules/goal_rules.py (percent and days still needed of a personal goal) and page_payload.goals_payload (where the values come from).

from datetime import datetime

import pytest

from core import config
from pages import page_payload
from rules import goal_rules
from rules import xp_curve
from store import db_schema
from store import importer

DAY = goal_rules.DAY
NOW = 1_800_000_000


def goal(kind="stat", target=1000, days=30, **more):
    return {"kind": kind, "target": target, "days": days, **more}


def series(*readings, gains=()):
    return {"readings": [(NOW - ago * DAY, value) for ago, value in readings], "gains": [(NOW - ago * DAY, v) for ago, v in gains]}


def test_percent_and_the_days_still_needed_from_the_growth_of_the_period():
    result = goal_rules.evaluate(goal(), [series((30, 400), (0, 700))], NOW)
    assert (result["current"], result["percent"], result["growth"], result["left"], result["reason"]) == (700, 70.0, 300, 30, None)


def test_the_value_at_the_start_of_the_period_is_the_last_reading_before_it():
    result = goal_rules.evaluate(goal(days=10), [series((50, 0), (20, 400), (0, 500))], NOW)
    assert result["growth"] == 100 and result["left"] == 50


def test_a_younger_history_counts_over_its_own_days():
    result = goal_rules.evaluate(goal(), [series((5, 500), (0, 600))], NOW)
    assert result["left"] == 20                                        # 100 in 5 days, 400 to go


@pytest.mark.parametrize("data, reason, left", [
    ([], "unknown", None),
    ([series((0, 500))], "few", None),
    ([series((0.5, 400), (0, 500))], "few", None),                     # under one day
    ([series((20, 500), (0, 500))], "flat", None),
    ([series((20, 600), (0, 500))], "flat", None),                     # gold that shrinks is no forecast
    ([series((20, 900), (0, 1200))], "done", 0),
])
def test_without_a_forecast_the_reason_is_said(data, reason, left):
    result = goal_rules.evaluate(goal(), data, NOW)
    assert (result["reason"], result["left"]) == (reason, left)


def test_an_account_goal_adds_the_characters_and_a_level_goal_takes_the_highest():
    two = [series((10, 100), (0, 200)), series((10, 50), (0, 100))]
    assert goal_rules.evaluate(goal(), two, NOW)["current"] == 300
    levels = [series((10, 20), (0, 30)), series((10, 60), (0, 61))]
    result = goal_rules.evaluate(goal("level", 70), levels, NOW)
    assert (result["current"], result["growth"]) == (61, 1)


def test_the_counted_level_parts_are_the_growth_where_there_are_any():
    one = series((10, 20), (0, 22), gains=((8, 0.5), (1, 0.75)))
    result = goal_rules.evaluate(goal("level", 32, days=10), [one], NOW)
    assert result["growth"] == 1.25 and result["left"] == 64           # 1.25 levels in the 8 days since the counting began, 10 to go


# ---------------------------------------------------------------- from the database
def at(days_ago):
    return datetime.fromtimestamp(NOW - days_ago * DAY).strftime(importer.SCAN_TIME_FORMAT)


@pytest.fixture
def conn(tmp_path):
    connection = db_schema.init_db(tmp_path / "goals.db")
    for number, (key, ago, level, kills) in enumerate((("A-R", 20, 10, 100), ("A-R", 10, 11, 200), ("B-R", 10, 30, 50)), 1):
        connection.execute("INSERT INTO scans(scan_id, char_key, scanned_at, level) VALUES(?, ?, ?, ?)", (number, key, at(ago), level))
        connection.execute("INSERT INTO stat_values VALUES(?, 107, ?, ?)", (number, str(kills), kills))
    connection.execute("INSERT INTO sessions(session_id, char_key, started_at, stopped_at, money_stop, warband, level_stop, level_progress, "
                       "xp_levels) VALUES(1, 'A-R', ?, ?, 5000, 10000, 11, 0.5, 0.5)", (NOW - 100, NOW))
    connection.execute("INSERT INTO session_stats VALUES(1, 107, 200, 300)")
    yield connection
    connection.close()


def one(conn, keys=("A-R", "B-R"), **wanted):
    (result,) = page_payload.goals_payload(conn, set(keys), [goal(**wanted)], now=NOW)
    return result


def test_statistics_come_from_scans_and_sessions(conn):
    result = one(conn, stat=107, char="A-R")
    assert (result["current"], result["growth"]) == (300, 200)
    assert one(conn, stat=107, char="")["current"] == 350


def test_gold_is_the_last_of_every_character_and_the_warband_bank_of_the_account(conn):
    assert one(conn, kind="gold", char="")["current"] == 15000
    assert one(conn, kind="gold", char="A-R")["current"] == 5000


def test_the_level_has_the_progress_of_the_newest_session(conn):
    result = one(conn, kind="level", target=20, char="A-R")
    assert result["current"] == 11.5 and result["growth"] == 0.5


def test_a_goal_of_a_character_that_is_not_on_the_page_is_left_out(conn):
    assert page_payload.goals_payload(conn, {"A-R"}, [goal(stat=107, char="B-R")], now=NOW) is None
    assert page_payload.goals_payload(conn, {"A-R"}, [], now=NOW) is None


# ---------------------------------------------------------------- the experience of a level
def test_the_curve_of_forever_adds_up():
    assert xp_curve.last_level(xp_curve.CLASSIC) == 60 and sum(xp_curve.CLASSIC) == 4_084_700
    assert list(xp_curve.CLASSIC) == sorted(xp_curve.CLASSIC) and xp_curve.CLASSIC[6] == 4500
    assert xp_curve.total(xp_curve.CLASSIC, 1) == 0 and xp_curve.total(xp_curve.CLASSIC, 2.5) == 850
    assert xp_curve.total(xp_curve.CLASSIC, 60) == 4_084_700 and xp_curve.total(xp_curve.CLASSIC, 61) is None


def test_a_level_goal_of_forever_is_calculated_in_experience(conn):
    conn.execute("UPDATE sessions SET xp_gained = 900, stopped_at = ?", (NOW,))
    conn.execute("UPDATE sessions SET started_at = ?", (NOW - 100,))
    wanted = [goal("level", 60, char="A-R")]
    (result,) = page_payload.goals_payload(conn, {"A-R"}, wanted, now=NOW, variant="_forever_")
    assert (result["current"], result["target"], result["xpGrowth"]) == (11.5, 60, 900)
    assert result["percent"] < 1                                       # level 11.5 of 60 is far less than a fifth of the experience
    (plain,) = page_payload.goals_payload(conn, {"A-R"}, wanted, now=NOW, variant="_retail_")
    assert plain["percent"] == 19.1 and "xpGrowth" not in plain


def test_a_target_the_curve_does_not_reach_counts_levels(conn):
    (result,) = page_payload.goals_payload(conn, {"A-R"}, [goal("level", 70, char="A-R")], now=NOW, variant="_forever_")
    assert result["percent"] == 16.4


# ---------------------------------------------------------------- the settings
def test_only_goals_shaped_like_one_are_kept_and_their_number_is_not_limited():
    good = {"kind": "stat", "stat": 107, "char": "", "target": 10, "days": 30}
    bad = [{**good, "target": 0}, {**good, "target": float("inf")}, {**good, "days": 0}, {**good, "kind": "x"}, {**good, "stat": "107"}, "x"]
    assert config.clean_goals([good] * 40 + bad) == [good] * 40
    assert config.clean_goals_by_variant({"_retail_": [good], "_forever_": bad, "..": [good]}) == {"_retail_": [good]}
    assert config.clean_goals({}) == []


def test_a_goal_of_a_faction_counts_its_characters_without_the_warband_bank(conn):
    factions = {"A-R": "Alliance", "B-R": "Horde"}
    keys = set(factions)
    conn.execute("INSERT INTO sessions(session_id, char_key, started_at, stopped_at, money_stop) VALUES(2, 'B-R', ?, ?, 700)", (NOW - 100, NOW))

    def current(**more):
        (result,) = page_payload.goals_payload(conn, keys, [goal("gold", 10 ** 9, **more)], now=NOW, factions=factions)
        return result["current"]

    alliance, horde = current(faction="Alliance"), current(faction="Horde")
    assert alliance == current(char="A-R") and horde == current(char="B-R")
    assert current() > alliance + horde                                    # the warband bank counts for the account only
    assert page_payload.goals_payload(conn, keys, [goal("gold", 5, faction="Neutral")], now=NOW, factions=factions) is None


def test_a_faction_is_kept_only_for_a_goal_without_a_character():
    good = {"kind": "gold", "char": "", "faction": "Horde", "target": 10, "days": 30}
    assert config.clean_goals([good]) == [good]
    assert "faction" not in config.clean_goals([{**good, "char": "A-R"}])[0]
    assert "faction" not in config.clean_goals([{**good, "faction": ""}])[0]
