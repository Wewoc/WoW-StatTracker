# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
"""The block "Time played by class" of the stats page: the classes against the races, factions and realms (played_rules) and what the block writes."""

import re
from pathlib import Path

import pytest

from core import i18n, theme
from pages.blocks import groups, layout, played
from pages.blocks.view import View
from rules import played_rules, stat_derive

TEMPLATE = Path(__file__).resolve().parents[1] / "src" / "template.html"


def char(key, cls, race, faction="Horde"):
    return {"key": key, "label": key.split("-")[0], "class": cls, "class_file": cls and cls.upper(), "race": race, "race_file": race,
            "faction": faction, "level": 5, "scanned_at": "2026-12-01 10:00:00"}


CHARS = [char("Ann-Alpha", "Mage", "Troll"), char("Bob-Alpha", "Mage", "Orc"), char("Cid-Beta", "Mage", "Troll"),
         char("Dot-Beta", "Druid", "Tauren"), char("Eve-", None, None, "Alliance"), char("Fay-Beta", "Druid", "Troll")]
HOURS = {"Ann-Alpha": 10, "Bob-Alpha": 2.5, "Cid-Beta": 30, "Dot-Beta": 20, "Eve-": 1}          # Fay has no played time


def payload(chars=CHARS, hours=HOURS, lang="en"):
    stat = {"id": stat_derive.PLAYED_TOTAL_ID, "name": "Total", "cat": "Played", "v": {key: ["x", h * 3600] for key, h in hours.items()}}
    return {"lang": lang, "ui": i18n.html_strings(lang), "chars": chars, "stats": [stat], "names": {"class": {"MAGE": "Mage", "DRUID": "Druid"}, "race": {}}}


def table(html, by):
    """[[(text, ground in percent or None, title or None), ...] per row] of one of the tables, with the name of the row first."""
    body = re.search(rf'<table class="pmt pm-{by}">.*?<tbody>(.*?)</tbody>', html.replace("\u00a0", " "), re.S).group(1)
    found = []
    for row in re.findall(r"<tr[^>]*>(.*?)</tr>", body):
        found.append([(text, (re.search(r"--gold\) (\d+)%", attrs) or [None, None])[1], (re.search(r'title="([^"]*)"', attrs) or [None, None])[1])
                      for attrs, text in re.findall(r"<td([^>]*)>([^<]*)</td>", row)])
    return found


def texts(html, by):
    return [[cell[0] for cell in row] for row in table(html, by)]


def head(html, by):
    return re.findall(r"<th[^>]*>([^<]*)</th>", re.search(rf'<table class="pmt pm-{by}">(.*?)</thead>', html).group(1))


def test_the_classes_against_the_races_with_the_sums_at_the_edge():
    html = played.render(payload())
    assert head(html, "race") == ["Class", "Orc", "Tauren", "Troll", "unknown", "Sum"]
    assert texts(html, "race") == [["Druid", "", "20.0 h", "\u2013", "", "20.0 h"], ["Mage", "2.5 h", "", "40.0 h", "", "42.5 h"],
                                   ["unknown", "", "", "", "1.0 h", "1.0 h"], ["Sum", "2.5 h", "20.0 h", "40.0 h", "1.0 h", "63.5 h"]]


def test_the_faction_and_the_realm_are_in_the_page_too():
    html = played.render(payload())
    assert head(html, "faction") == ["Class", "Alliance", "Horde", "Sum"]
    assert texts(html, "faction")[-1] == ["Sum", "1.0 h", "62.5 h", "63.5 h"]
    assert head(html, "realm") == ["Class", "Alpha", "Beta", "unknown", "Sum"] and texts(html, "realm")[-1] == ["Sum", "12.5 h", "50.0 h", "1.0 h", "63.5 h"]


def test_the_ground_follows_the_time_and_empty_or_unknown_cells_have_none():
    druid, mage, _unknown, total = table(played.render(payload()), "race")
    assert mage[3][1] == "40" and druid[2][1] == "31" and mage[1][1] == "18"         # the largest cell, half of it, a sixteenth: spread
    assert druid[1] == ("", None, None) and druid[3][1] is None                       # nobody, and a character without a played time
    assert all(cell[1] is None for cell in total) and mage[-1][1] is None             # the sums are no part of the heatmap


def test_the_title_names_the_characters_with_their_time():
    druid, mage, *_ = table(played.render(payload()), "race")
    assert mage[3][2] == "Ann 10.0 h \u00b7 Cid 30.0 h" and druid[3][2] == "Fay \u2013"


def test_a_character_without_a_played_time_is_named_below():
    assert re.search(r'<div class="note" id="pmMissing">([^<]*)<', played.render(payload())).group(1) == "Without a known played time, not counted: Fay"
    assert '<div class="note" id="pmMissing" hidden></div>' in played.render(payload(chars=CHARS[:5]))


def test_the_sums_are_those_of_the_groups_block():
    data = payload()
    html = groups.render(data).replace("\u00a0", " ")
    for name, hours in (("Druid", "20.0 h"), ("Mage", "42.5 h")):
        assert re.search(rf"<td>{name}</td>.*?</tr>", html).group(0).count(hours) == 1


def test_the_block_follows_the_ticked_characters():
    data = payload()
    view = View(data)
    view.select(["Ann-Alpha", "Dot-Beta"])
    parts = {u["id"]: u for u in played.handle(data, view, 16, "selection", {})}
    assert texts(parts["pmWrap"]["html"], "race") == [["Druid", "20.0 h", "", "20.0 h"], ["Mage", "", "10.0 h", "10.0 h"], ["Sum", "20.0 h", "10.0 h", "30.0 h"]]
    assert parts["pmMissing"]["hidden"] and parts["pmNone"]["hidden"]
    view.select([])
    parts = {u["id"]: u for u in played.handle(data, view, 16, "selection", {})}
    assert parts["pmWrap"] == {"id": "pmWrap", "html": "", "hidden": True} and parts["pmNone"]["html"] == "No characters selected."
    assert played.handle(data, view, 16, "attach", {}) == []
    view.select(["Fay-Beta"])                                                          # nobody with a time: a dash everywhere, nothing breaks
    assert texts(played.render(data, view), "race") == [["Druid", "\u2013", "\u2013"], ["Sum", "\u2013", "\u2013"]]


def test_without_a_played_time_the_block_is_left_out():
    assert played.render(payload(hours={})) == "" and played.render(payload(chars=[])) == "" and played.render({"chars": CHARS}) == ""
    assert played.handle(payload(hours={}), View(payload(hours={})), 16, "selection", {}) == []


def test_names_are_escaped():
    odd = [{**char('A<b>"-R<i>', "Mage", "Orc"), "label": 'A<b>"'}]
    html = played.render(payload(chars=odd, hours={'A<b>"-R<i>': 1}))
    assert "<b>" not in html and "<i>" not in html and "R&lt;i&gt;" in html and "A&lt;b&gt;&quot; 1.0" in html


def test_the_place_and_the_choice_that_works_without_the_program():
    assert layout.INDEX[16] == ("played", {}) and layout.MODULES["played"] is played
    template = TEMPLATE.read_text(encoding="utf-8")
    assert template.index('data-slot="4"') < template.index('data-slot="2"') < template.index('data-slot="16"') < template.index('data-slot="5"')
    html = played.render(payload())
    assert re.findall(r'id="pm_(\w+)"( checked)?>', html) == [("race", " checked"), ("faction", ""), ("realm", "")] and "data-action" not in html
    for by in played_rules.COLUMNS:
        assert f"#pm_{by}:checked ~ #pmWrap .pm-{by}" in template


@pytest.mark.parametrize("number", sorted(theme.THEMES))
def test_the_text_stays_readable_on_the_strongest_ground(number):
    colors = theme.page_variables(number)
    gold, field = ([int(colors[name][i:i + 2], 16) for i in (1, 3, 5)] for name in ("--gold", "--field"))
    ground = "#" + "".join(f"{round((g * played.STRONG + f * (100 - played.STRONG)) / 100):02x}" for g, f in zip(gold, field))
    assert theme.contrast(colors["--fg"], ground) >= 4.5
