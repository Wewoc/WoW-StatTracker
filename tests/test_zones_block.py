# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
"""The block "Zones": the adding up (rules/zone_rules), the payload field "zones" (page_payload) and what the block writes."""

import json
import re

import pytest

from core import i18n
from pages import page_payload
from pages.blocks import layout, zones
from pages.blocks.view import View
from rules import char_rules, zone_rules
from store import db_schema, importer

GATHER = {"mine": {"nodes": 1, "items": {2770: 4}}, "herb": {"nodes": 3, "items": {2449: 3, 765: 7}}}
RECORDS = [{"key": "A-", "start": 100, "stop": 200, "zones": {"m1": {"time": 600, "afk": 30, "gather": GATHER}, "taxi": {"time": 100, "afk": 0}}},
           {"key": "A-", "start": 300, "stop": 400, "zones": {"m1": {"time": 100, "afk": 5, "gather": {"herb": {"nodes": 1, "items": {765: 1}}}}}},
           {"key": "B-", "start": 100, "stop": 200, "zones": {"m1": {"time": 50}, "m2": {"time": 900, "afk": 0}}}]
NAMES = {"zoneNames": {"m1": "Loch <Modan>", "taxi": "Travel", "m2": "Durotar", "m9": "Unused"}, "itemNames": {765: "Silverleaf", 2449: "Earthroot", 9: "Unused"}}


@pytest.fixture
def conn(tmp_path):
    connection = db_schema.init_db(tmp_path / "wow_stats.db")
    yield connection
    connection.close()


def stored(conn, records=RECORDS):
    importer.import_sessions(conn, {"version": 1, "sessions": dict(enumerate(records, 1)), **NAMES})
    return page_payload.zones_payload(conn, {"A-", "B-"})


def payload(data, lang="en"):
    return json.loads(json.dumps({"lang": lang, "ui": i18n.html_strings(lang), "chars": [{"key": "A-"}, {"key": "B-"}], "zones": data}))


def rows(html):
    body = html.split("<tbody>")[1].split("</tbody>")[0]
    return [[re.sub(r"<details>.*</details>|<[^>]+>", "", cell) for cell in re.findall(r"<td[^>]*>(.*?)</td>", row)]
            for row in re.findall(r"<tr>(.*?)</tr>", body)]


def test_the_payload_adds_the_sessions_up_per_character_and_names_only_what_is_used(conn):
    data = stored(conn)
    assert data["chars"]["A-"]["m1"] == {"seconds": 700, "afk": 35, "gather": {"herb": {"765": 8, "2449": 3}, "mine": {"2770": 4}}}
    assert data["chars"]["B-"]["m1"] == {"seconds": 50, "afk": None, "gather": {}}
    assert data["names"] == {"m1": "Loch <Modan>", "taxi": "Travel", "m2": "Durotar"} and data["items"] == {"765": "Silverleaf", "2449": "Earthroot"}


def test_characters_kept_off_the_page_are_not_in_the_payload(conn):
    stored(conn)
    assert set(page_payload.zones_payload(conn, {"B-"})["chars"]) == {"B-"}
    assert page_payload.zones_payload(conn, set()) is None


def test_no_zones_or_a_database_before_schema_6_gives_no_field(conn):
    assert page_payload.zones_payload(conn, {"A-"}) is None
    conn.execute("DROP TABLE session_zones")
    assert page_payload.zones_payload(conn, {"A-"}) is None


def test_build_payload_carries_the_zones_of_the_characters_on_the_page(conn):
    importer.import_data(conn, {"meta": {1: {"name": "x", "cat": "y"}}, "chars": {"A-": {"scannedAt": "2026-12-01 10:00:00", "stats": {1: "5"}}}, "history": {}})
    assert "zones" not in page_payload.build_payload(conn, "en")
    stored(conn)
    assert set(page_payload.build_payload(conn, "en")["zones"]["chars"]) == {"A-"}


def test_the_rows_are_sorted_by_time_and_an_unknown_afk_time_makes_the_sum_unknown(conn):
    data = payload(stored(conn))
    table, kinds = zone_rules.table(data["zones"]["chars"], ["A-", "B-"])
    assert [(row["zone"], row["seconds"], row["afk"]) for row in table] == [("m2", 900, 0), ("m1", 750, None), ("taxi", 100, 0)]
    assert kinds == ["herb", "mine"] and table[1]["totals"] == {"herb": 11, "mine": 4}
    assert table[1]["items"] == [("herb", "765", 8), ("herb", "2449", 3), ("mine", "2770", 4)]
    assert zone_rules.table(data["zones"]["chars"], ["A-"])[0][0]["afk"] == 35
    assert zone_rules.table(data["zones"]["chars"], []) == ([], [])


def test_a_kind_of_a_newer_addon_comes_after_the_known_ones_and_a_count_of_0_is_no_column():
    chars = {"A-": {"m1": {"seconds": 1, "afk": 0, "gather": {"wood": {"1": 2}, "fish": {"2": 1}, "skin": {"3": 0}}}}}
    assert zone_rules.table(chars, ["A-"])[1] == ["fish", "wood"]


def test_the_block_writes_names_times_amounts_and_dashes(conn):
    html = zones.render(payload(stored(conn)))
    text = html.replace("\u00a0", " ")
    assert rows(text) == [["Durotar", "15 min 0 s", "0 s", "–", "–"], ["Loch &lt;Modan&gt;", "12 min 30 s", "–", "11", "4"],
                          ["Travel", "1 min 40 s", "0 s", "–", "–"]]
    assert "Herbs: Silverleaf 8 · Earthroot 3" in text and "Mining: Item 2770 4" in text and "<Modan>" not in html
    assert html.count("<details><summary>Gathered</summary>") == 1


def test_a_zone_without_a_name_shows_its_key():
    data = {"chars": {"A-": {"m77": {"seconds": 5, "afk": 0, "gather": {}}}}}
    assert rows(zones.render(payload(data))) [0][0] == "m77"


def test_the_block_follows_the_ticked_characters(conn):
    data = payload(stored(conn))
    view = View(data)
    view.select(["B-"])
    none, wrap = zones.handle(data, view, 14, "selection", {})
    assert [row[0] for row in rows(wrap["html"])] == ["Durotar", "Loch &lt;Modan&gt;"] and none["hidden"] and not wrap["hidden"]
    view.select([])
    none, wrap = zones.handle(data, view, 14, "selection", {})
    assert not none["hidden"] and none["html"] and wrap == {"id": "zonesWrap", "html": "", "hidden": True}
    assert zones.handle(data, view, 14, "attach", {}) == []
    assert 'id="zonesWrap" hidden' in zones.render(data, view)


@pytest.mark.parametrize("change", [{"zones": None}, {"zones": {"chars": {}}}, {"chars": []}])
def test_the_block_is_left_out_without_zones_or_characters(change):
    data = {"chars": [{"key": "A-"}], "ui": {}, "zones": {"chars": {"A-": {}}}, **change}
    assert zones.render(data) == ""


def test_the_blocks_that_follow_the_ticked_characters_stand_below_the_selection():
    assert layout.INDEX[14] == ("zones", {}) and layout.MODULES["zones"] is zones
    template = (page_payload.__file__.rsplit("pages", 1)[0]) + "template.html"
    text = open(template, encoding="utf-8").read()
    picker = text.index('data-slot="4"')
    for number, (name, _args) in layout.INDEX.items():                  # also a block added later: it follows the selection, so it stands below it
        if number not in (6, 7):
            follows = getattr(layout.MODULES[name], "USES_SELECTION", False)
            assert (text.index(f'data-slot="{number}"') >= picker) == (follows or name == "footer"), name


def counted_records(seconds=1200, afk=0):
    zone = {"time": seconds, "afk": afk, "xp": 3000, "levels": 0.5, "gained": 45000, "kills": 40, "quests": 2, "deaths": 1,
            "levelMin": 49, "levelMax": 50}
    return [{"key": "A-", "start": 100, "stop": 200, "zones": {"m1": zone}},
            {"key": "A-", "start": 300, "stop": 400, "zones": {"m1": {"time": 5000, "afk": 0}}}]          # counted nothing: not in any rate


def table_of(html, view):
    return rows(html.split(f'id="zonest_{view}"')[1].replace("\u00a0", " "))


def test_the_rates_take_only_the_time_in_which_something_was_counted(conn):
    data = stored(conn, counted_records(seconds=1200, afk=300))
    assert data["chars"]["A-"]["m1"]["counts"]["xpTime"] == 900
    html = zones.render(payload(data))
    assert table_of(html, "level") == [["Loch &lt;Modan&gt;", "1 h 43 min", "49–50", "12,000", "200.0 %", "2"]]
    assert table_of(html, "yield")[0][2:] == ["18.00 g", "160", "1"]


def test_under_ten_counted_minutes_there_is_no_rate_but_the_sums_stay(conn):
    html = zones.render(payload(stored(conn, counted_records(seconds=500))))
    assert table_of(html, "level")[0][2:] == ["49–50", "–", "–", "2"]


def test_without_anything_counted_there_is_no_choice_of_views(conn):
    html = zones.render(payload(stored(conn)))
    assert "zview_" not in html and "zonest_level" not in html


def test_a_bank_character_is_left_out_of_the_views_that_compare_zones_only(conn):
    records = counted_records() + [{"key": "B-", "start": 100, "stop": 200, "zones": {"m2": {"time": 900, "afk": 0, "gained": 500000}}}]
    data = payload(stored(conn, records))
    data["bank"] = ["B-"]
    html = zones.render(data)
    assert [row[0] for row in table_of(html, "yield")] == ["Loch &lt;Modan&gt;"] and "Without bank characters." in html
    assert "Durotar" in html.split('id="zonest"')[1].split("</table>")[0]                       # still there among the gathering


def test_the_bank_marks_reach_the_payload_and_hide_nobody(conn):
    importer.import_data(conn, {"meta": {1: {"name": "x", "cat": "y"}}, "chars": {k: {"scannedAt": "2026-12-01 10:00:00", "stats": {1: "5"}}
                                                                                  for k in ("A-", "B-")}, "history": {}})
    built = page_payload.build_payload(conn, "en", rules=char_rules.with_bank([], ["B-", "Gone-"]))
    assert built["bank"] == ["B-"] and [c["key"] for c in built["chars"]] == ["A-", "B-"]
    assert "bank" not in page_payload.build_payload(conn, "en")
