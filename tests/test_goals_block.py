# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
# pages/blocks/goals.py: the list of the personal goals below the Top 5.

import pytest

from core import i18n
from pages.blocks import goals, layout


def payload(*entries, lang="en"):
    return {"lang": lang, "ui": i18n.html_strings(lang), "generated": "2027-01-01 12:00", "goals": list(entries),
            "chars": [{"key": "A-R", "label": "A / R"}],
            "stats": [{"id": 107, "name": "Creatures killed"}, {"id": 328, "name": "Gold looted", "gold": True}]}


def goal(kind="stat", **more):
    return {"kind": kind, "stat": 107, "char": "", "target": 10000, "days": 30, "current": 7420, "percent": 74.2, "growth": 610, "left": 127,
            "reason": None, **more}


def test_a_line_says_what_how_much_and_when():
    text = goals.render(payload(goal()))
    for part in ("Personal goals", "Creatures killed", "All characters", "7,420 of 10,000", "(74.2 %)", "width:74.2%",
                 "about 18 weeks left (around 2027-05-08)", "+610 in 30 days"):
        assert part in text, part


def test_german_numbers_and_dates_and_days_below_two_months():
    text = goals.render(payload(goal(left=10, char="A-R"), lang="de"))
    assert "7.420 von 10.000" in text and "noch etwa 10 Tage (um den 11.01.2027)" in text and "A / R" in text


@pytest.mark.parametrize("more, part", [
    ({"kind": "gold", "current": 2_500_000, "target": 10_000_000}, "250.00\xa0g of 1,000.00\xa0g"),
    ({"stat": 328, "current": 10000, "target": 20000}, "1.00\xa0g of 2.00\xa0g"),
    ({"kind": "played", "current": 5400, "target": 360000}, "1.5\xa0h of 100.0\xa0h"),
    ({"kind": "level", "current": 11.5, "target": 60}, "11.5 of 60"),
    ({"left": None, "reason": "few"}, "not enough history"),
    ({"left": 0, "reason": "done", "percent": 120.0}, "width:100.0%"),
    ({"left": 99999}, "more than 10 years"),
    ({"current": None, "percent": None, "growth": None, "left": None, "reason": "unknown"}, "no data"),
])
def test_every_kind_and_every_reason(more, part):
    assert part in goals.render(payload(goal(**more)))


def test_without_a_goal_there_is_nothing_and_text_is_escaped():
    assert goals.render(payload()) == ""
    assert "<b>" not in goals.render(payload(goal(char="<b>")))
    assert layout.INDEX[17] == ("goals", {})


def test_the_growth_of_a_level_in_experience():
    text = goals.render(payload(goal(kind="level", current=50, target=60, percent=56.5, growth=None, xpGrowth=12345.0)))
    assert "50 of 60" in text and "(56.5 %)" in text and "+12,345 XP in 30 days" in text


def test_a_goal_of_a_faction_names_it():
    assert "Horde" in goals.render(payload(goal(char="", faction="Horde")))
