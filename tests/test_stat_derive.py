# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)

import ast
import json
import re
from pathlib import Path

import pytest

from app import stat_parser
from core import i18n
from rules import stat_derive
from rules.stat_derive import MIN_PLAYED_SECONDS, PLAYED_TOTAL_ID, ROLES, Role
from store import stat_values

HOUR = 3600
SRC = Path(__file__).resolve().parent.parent / "src"


def stats_for(**chars):
    """payload["stats"] shape from {char_key: {stat_id: (text, number)}}."""
    by_id = {}
    for key, cells in chars.items():
        for sid, cell in cells.items():
            by_id.setdefault(sid, {})[key] = list(cell)
    return [{"id": sid, "v": v} for sid, v in by_id.items()]


def char(hours, **counters):
    """Cells of one scan: played time in hours plus counters by role name (number or '--')."""
    ids = {"kills_pve": 107, "kills_pvp": 588, "deaths": 60, "gold": 328}
    cells = {}
    if hours is not None:
        cells[PLAYED_TOTAL_ID] = ("x", int(hours * HOUR))
    for name, value in counters.items():
        cells[ids[name]] = ("--", None) if value == "--" else (str(value), value)
    return cells


def role(key):
    return next(r for r in ROLES if r.key == key)


def one(data, key="kills_pve", who="A"):
    result = stat_derive.compute(stats_for(**data), list(data))
    return next(r for r in result["roles"] if r["role"] == key)["chars"][who]


def test_rate_is_counter_per_played_hour():
    r = one({"A": char(100, kills_pve=1000)})
    assert r["rate"] == pytest.approx(10.0)
    assert r["hours"] == pytest.approx(100) and r["amount"] == 1000


def test_gold_is_converted_from_copper():
    r = one({"A": char(10, gold=5_000_000)}, key="gold")      # 500 gold in 10 hours
    assert r["rate"] == pytest.approx(50.0)
    assert r["amount"] == pytest.approx(500)


def test_zero_counter_is_a_real_zero():
    assert one({"A": char(10, deaths=0)}, key="deaths")["rate"] == 0


def test_minimum_played_time_is_inclusive():
    just_below = {PLAYED_TOTAL_ID: ("x", MIN_PLAYED_SECONDS - 1), 107: ("5", 5)}
    exactly = {PLAYED_TOTAL_ID: ("x", MIN_PLAYED_SECONDS), 107: ("5", 5)}
    assert one({"A": just_below}) == {"reason": "too_little_played"}
    assert one({"A": exactly})["rate"] == pytest.approx(5.0)


def test_custom_minimum_can_be_passed():
    data = {"A": char(2, kills_pve=10)}
    result = stat_derive.compute(stats_for(**data), ["A"], min_played=3 * HOUR)
    assert result["min_played_seconds"] == 3 * HOUR
    assert result["roles"][0]["chars"]["A"] == {"reason": "too_little_played"}


@pytest.mark.parametrize("played", [None, 0, -5, True, float("nan")])
def test_missing_or_invalid_played_time_gives_no_value(played):
    cells = {107: ("5", 5)}
    if played is not None:
        cells[PLAYED_TOTAL_ID] = ("x", played)
    assert one({"A": cells}) == {"reason": "no_played"}


def test_character_without_any_values_is_reported_not_dropped():
    result = stat_derive.compute(stats_for(A=char(10, kills_pve=100)), ["A", "B"])
    kills = result["roles"][0]
    assert kills["chars"]["B"] == {"reason": "no_played"}
    assert kills["total"]["of"] == 2 and kills["total"]["used"] == 1


def test_missing_or_non_numeric_stat_gives_no_value():
    assert one({"A": char(10)}) == {"reason": "no_stat"}                     # id absent
    cells = char(10)
    cells[107] = ("5164 (Humanoid)", None)                                   # text only
    assert one({"A": cells}) == {"reason": "no_stat"}


def test_negative_counter_is_rejected():
    cells = char(10)
    cells[107] = ("-3", -3)
    assert one({"A": cells}) == {"reason": "no_stat"}


def test_dash_is_zero_only_for_roles_that_allow_it():
    # '--' = counter never fired (seen in real data for PvP kills and deaths)
    assert one({"A": char(10, kills_pvp="--")}, key="kills_pvp")["rate"] == 0
    assert one({"A": char(10, deaths="--")}, key="deaths")["rate"] == 0
    assert one({"A": char(10, kills_pve="--")}, key="kills_pve") == {"reason": "no_stat"}
    assert one({"A": char(10, gold="--")}, key="gold") == {"reason": "no_stat"}


def test_dash_does_not_help_without_played_time():
    assert one({"A": char(None, deaths="--")}, key="deaths") == {"reason": "no_played"}


def test_alias_list_uses_the_first_id_with_a_number():
    aliases = (Role("x", (10, 20), "k", "count", 1, False),)

    def rate(cells):
        cells = {PLAYED_TOTAL_ID: ("x", HOUR), **cells}
        return stat_derive.compute(stats_for(A=cells), ["A"], roles=aliases)["roles"][0]["chars"]["A"]

    assert rate({10: ("4", 4), 20: ("9", 9)})["rate"] == 4        # both present: first wins
    assert rate({20: ("9", 9)})["rate"] == 9                      # first absent: second counts
    assert rate({10: ("--", None), 20: ("9", 9)})["rate"] == 9    # a number beats a dash
    assert rate({10: ("x (y)", None)}) == {"reason": "no_stat"}


def test_alias_with_dash_on_a_dash_role_is_zero():
    aliases = (Role("x", (10, 20), "k", "count", 1, True),)
    cells = {PLAYED_TOTAL_ID: ("x", HOUR), 20: ("--", None)}
    r = stat_derive.compute(stats_for(A=cells), ["A"], roles=aliases)["roles"][0]["chars"]["A"]
    assert r["rate"] == 0


def test_account_rate_is_sum_over_sum_not_mean_of_rates():
    data = {"A": char(1, kills_pve=10), "B": char(10, kills_pve=1000)}     # 10/h and 100/h
    total = stat_derive.compute(stats_for(**data), ["A", "B"])["roles"][0]["total"]
    assert total["rate"] == pytest.approx(1010 / 11)                      # a mean would give 55
    assert (total["used"], total["of"]) == (2, 2)


def test_account_rate_skips_unusable_characters_and_says_how_many():
    data = {"A": char(10, kills_pve=100), "B": char(0.5, kills_pve=999), "C": char(10)}
    total = stat_derive.compute(stats_for(**data), ["A", "B", "C"])["roles"][0]["total"]
    assert total["rate"] == pytest.approx(10.0)
    assert (total["used"], total["of"]) == (1, 3)


def test_account_rate_without_usable_characters_has_a_reason():
    total = stat_derive.compute(stats_for(A=char(0.5, kills_pve=9)), ["A"])["roles"][0]["total"]
    assert total == {"used": 0, "of": 1, "reason": "no_chars"}
    assert "rate" not in total


def test_empty_input_does_not_crash():
    result = stat_derive.compute([], [])
    assert [r["role"] for r in result["roles"]] == [r.key for r in ROLES]
    assert all(r["total"]["reason"] == "no_chars" for r in result["roles"])


def test_unknown_characters_in_stats_are_ignored():
    stats = stats_for(A=char(10, kills_pve=100), Other=char(10, kills_pve=1))
    assert stat_derive.compute(stats, ["A"])["roles"][0]["total"]["of"] == 1


def test_accepts_tuples_and_lists_as_cells():
    cells = {PLAYED_TOTAL_ID: ["x", HOUR], 107: ("7", 7)}
    assert one({"A": cells})["rate"] == 7


# ---- the role table is the single source and agrees with the rest of the project
def test_role_table_is_well_formed():
    keys = [r.key for r in ROLES]
    assert len(keys) == len(set(keys))
    ids = [sid for r in ROLES for sid in r.ids]
    assert len(ids) == len(set(ids)), "a statistic ID belongs to one role only"
    assert all(isinstance(sid, int) and sid > 0 for sid in ids)     # negative IDs are played time
    assert all(r.unit in ("count", "gold") and r.scale >= 1 for r in ROLES)


def test_played_total_id_matches_the_parser():
    sid, field, _key = stat_values.PLAYED_STATS[0]
    assert (sid, field) == (PLAYED_TOTAL_ID, "playedTotal")


def test_every_text_key_exists_in_both_languages():
    assert set(stat_derive.REASON_KEYS) == {"no_played", "too_little_played", "no_stat", "no_chars", "no_compare", "counter_fell"}
    keys = [r.label_key for r in ROLES] + list(stat_derive.REASON_KEYS.values()) + list(stat_derive.RECENT_LABEL_KEYS.values())
    assert list(stat_derive.RECENT_LABEL_KEYS) == [r.key for r in stat_derive.RECENT_ROLES]
    for key in keys:
        assert set(i18n._STRINGS[key]) == {"de", "en"}, key


# ---- end to end: Lua file -> database -> page
LUA = """
StatTrackerDB = {
	["version"] = 2,
	["meta"] = {
		[107] = { ["name"] = "Creatures killed", ["cat"] = "Kills" },
		[588] = { ["name"] = "Total honorable kills", ["cat"] = "Kills" },
		[60] = { ["name"] = "Total deaths", ["cat"] = "Deaths" },
		[328] = { ["name"] = "Total gold acquired", ["cat"] = "Wealth" },
	},
	["chars"] = {
		["Alice-Realm"] = {
			["scannedAt"] = "2026-10-01 10:00:00", ["scannedEpoch"] = 1,
			["class"] = "Mage", ["level"] = 80, ["faction"] = "Alliance",
			["stats"] = { [107] = "1.000", [588] = "--", [60] = "50", [328] = "500g" },
			["playedTotal"] = 360000, ["playedLevel"] = 3600,
		},
		["Bob-Realm"] = {
			["scannedAt"] = "2026-10-01 11:00:00", ["scannedEpoch"] = 2,
			["class"] = "Rogue", ["level"] = 10, ["faction"] = "Horde",
			["stats"] = { [107] = "30", [588] = "--", [60] = "--", [328] = "2g" },
		},
	},
}
"""


def _page_data(tmp_path, lang):
    i18n.set_language(lang)
    src = tmp_path / "StatTracker.lua"
    src.write_text(LUA, encoding="utf-8")
    out = tmp_path / "out.html"
    stat_parser.main(["--input", str(src), "--db", str(tmp_path / "x.db"), "--output", str(out)])
    text = out.read_text(encoding="utf-8")
    return json.loads(re.search(r"const DATA = (\{.*?\});\n", text, re.S).group(1).replace("<\\/", "</"))


def test_page_carries_rates_with_texts_in_the_page_language(tmp_path):
    derived = _page_data(tmp_path, "de")["derived"]
    roles = {r["role"]: r for r in derived["roles"]}
    assert derived["min_played_seconds"] == MIN_PLAYED_SECONDS
    assert roles["kills_pve"]["label"] == "Kreaturen getötet pro Std."
    assert "label_key" not in roles["kills_pve"]

    alice, bob = roles["kills_pve"]["chars"]["Alice-Realm"], roles["kills_pve"]["chars"]["Bob-Realm"]
    assert alice["rate"] == pytest.approx(10.0)                          # 1000 kills in 100 h
    assert bob["reason"] == "no_played" and bob["why"] == "keine Spielzeit"
    assert roles["gold"]["chars"]["Alice-Realm"]["rate"] == pytest.approx(5.0)    # 500 gold in 100 h
    assert roles["kills_pvp"]["chars"]["Alice-Realm"]["rate"] == 0       # "--" = never fired
    assert roles["deaths"]["total"]["rate"] == pytest.approx(0.5)        # 50 deaths / 100 h
    assert (roles["deaths"]["total"]["used"], roles["deaths"]["total"]["of"]) == (1, 2)


def test_page_texts_follow_the_language(tmp_path):
    roles = {r["role"]: r for r in _page_data(tmp_path, "en")["derived"]["roles"]}
    assert roles["deaths"]["label"] == "Deaths per hour"
    assert roles["deaths"]["chars"]["Bob-Realm"]["why"] == "no played time"


def test_the_page_has_a_place_for_the_derived_block_and_a_block_writes_it():
    from pages.blocks import layout
    tpl = (SRC / "template.html").read_text(encoding="utf-8")
    assert 'data-slot="1"' in tpl and layout.INDEX[1][0] == "rates"


def test_module_is_a_stdlib_leaf():
    tree = ast.parse((SRC / "rules" / "stat_derive.py").read_text(encoding="utf-8"))
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            imported.add(node.module.split(".")[0])
    project = {p.stem for p in SRC.rglob("*.py")} | {p.name for p in SRC.iterdir() if p.is_dir()}      # modules and the folders (core, ...)
    assert not imported & project, imported & project


# ------------------------------------------------------------------------------------------------ what was added since an older scan
def scan(minutes, at="", level=10, **counters):
    """One scan for recent(): kills, blows, deaths, gold as (text, number) or a number."""
    ids = {"kills": 107, "blows": 1487, "deaths": 60, "gold": 328}
    cells = {ids[name]: value if isinstance(value, tuple) else (str(value), value) for name, value in counters.items()}
    return {"at": at, "played": None if minutes is None else minutes * 60, "level": level, "cells": cells}


FULL = dict(kills=100, blows=50, deaths=2, gold=50000)


def test_recent_compares_with_the_newest_scan_that_is_far_enough_back():
    scans = [scan(10, "a", 8, **FULL), scan(70, "b", 9, **FULL), scan(95, "c", **FULL),
             scan(100, "d", 11, kills=130, blows=56, deaths=2, gold=80000)]
    result = stat_derive.recent(scans)
    assert (result["since"], result["seconds"], result["levels"]) == ("b", 30 * 60, 2)      # exactly 30 minutes back is enough, 5 are not
    assert result["roles"]["kills_pve"] == {"delta": 30, "rate": 60}
    assert result["roles"]["killing_blows"] == {"delta": 6, "rate": 12}
    assert result["roles"]["deaths"] == {"delta": 0, "rate": 0}                             # a real zero
    assert result["roles"]["gold"] == {"delta": 3, "rate": 6}
    assert list(result["roles"]) == ["kills_pve", "killing_blows", "deaths", "gold"]


def test_recent_needs_an_older_scan_and_a_played_time():
    assert stat_derive.recent([]) == {"reason": "no_played"}
    assert stat_derive.recent([scan(100, **FULL)]) == {"reason": "no_compare"}
    assert stat_derive.recent([scan(71, **FULL), scan(100, **FULL)]) == {"reason": "no_compare"}
    assert stat_derive.recent([scan(10, **FULL), scan(None, **FULL)]) == {"reason": "no_played"}
    assert stat_derive.recent([scan(None, **FULL), scan(0, **FULL), scan(100, **FULL)]) == {"reason": "no_compare"}
    skipped = stat_derive.recent([scan(10, "a", **FULL), scan(None, "b", **FULL), scan(100, **FULL)])
    assert skipped["since"] == "a"


def test_recent_gives_a_reason_instead_of_a_number():
    fell = [scan(10, **FULL), scan(60, **FULL), scan(80, **dict(FULL, gold=10)), scan(100, **dict(FULL, gold=90000, kills=90))]
    roles = stat_derive.recent(fell)["roles"]
    assert roles["gold"] == {"reason": "counter_fell"}                 # fell in between, although it ends higher
    assert roles["kills_pve"] == {"reason": "counter_fell"}
    assert roles["killing_blows"] == {"delta": 0, "rate": 0}
    missing = stat_derive.recent([scan(10, deaths=("--", None)), scan(100, kills=5, deaths=3)])
    assert missing["roles"]["kills_pve"] == {"reason": "no_stat"} and missing["roles"]["gold"] == {"reason": "no_stat"}
    assert missing["roles"]["deaths"] == {"delta": 3, "rate": 2}       # "--" counts as 0 for deaths only
    gap = stat_derive.recent([scan(10, kills=1), scan(80), scan(100, kills=4)])
    assert gap["roles"]["kills_pve"] == {"delta": 3, "rate": 2}        # a scan in between without the value does not matter
    assert stat_derive.recent([scan(10, level=None, **FULL), scan(100, **FULL)])["levels"] is None
    assert stat_derive.recent([scan(10, **FULL), scan(0, **FULL)]) == {"reason": "no_played"}
    assert stat_derive.recent([scan(10, kills=1), scan(100)])["roles"]["kills_pve"] == {"reason": "no_stat"}   # the newest lacks it
    earlier = stat_derive.recent([scan(10, kills=500), scan(60, kills=2), scan(100, kills=8)])
    assert earlier["roles"]["kills_pve"] == {"delta": 6, "rate": 9}     # what happened before the compared scan does not matter


def test_the_payload_carries_what_the_characters_added(tmp_path):
    from pages import page_payload
    from store import db_schema, importer

    def entry(at, minutes, kills, level=10):
        return {"scannedAt": at, "scannedEpoch": 1, "class": "Mage", "level": level, "faction": "Alliance",
                "playedTotal": minutes * 60, "stats": {107: str(kills)}}

    conn = db_schema.init_db(tmp_path / "r.db")
    meta = {107: {"name": "Creatures killed", "cat": "Combat"}}
    importer.import_data(conn, {"meta": meta, "chars": {"A-": entry("2026-10-01 10:00:00", 60, 10)}})
    assert "recent" not in page_payload.build_payload(conn, "en")       # no character has a second scan
    importer.import_data(conn, {"meta": meta, "chars": {"A-": entry("2026-10-02 10:00:00", 120, 70, 12), "B-": entry("2026-10-02 10:00:00", 5, 1)}})
    field = page_payload.build_payload(conn, "en")["recent"]
    assert field["minutes"] == 30 and [r["role"] for r in field["roles"]] == ["kills_pve", "killing_blows", "deaths", "gold"]
    assert field["roles"][0] == {"role": "kills_pve", "label": "Creatures killed", "unit": "count"}
    a = field["chars"]["A-"]
    assert (a["since"], a["levels"], a["roles"]["kills_pve"]) == ("2026-10-01 10:00:00", 2, {"delta": 60, "rate": 60})
    assert a["roles"]["gold"] == {"reason": "no_stat", "why": "statistic missing"}
    assert field["chars"]["B-"] == {"reason": "no_compare", "why": "too little played time yet"}
    hidden = page_payload.build_payload(conn, "en", rules=[{"type": "char", "value": "B-"}])["recent"]
    assert list(hidden["chars"]) == ["A-"]
