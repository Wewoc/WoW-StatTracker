#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
"""The block "Added lately" of the stats page: what it writes from the payload field "recent"."""

import re
from pathlib import Path

from core import i18n
from pages.blocks import layout, recent

TEMPLATE = Path(__file__).resolve().parents[1] / "src" / "template.html"

ROLES = [{"role": "kills_pve", "label": "Creatures killed", "unit": "count"}, {"role": "gold", "label": "Gold (in gold)", "unit": "gold"}]


def payload(lang="en", with_recent=True, entry=None):
    data = {"lang": lang, "ui": i18n.html_strings(lang), "chars": [{"key": "A-", "label": "A<b>"}, {"key": "B-"}, {"key": "C-"}]}
    if with_recent:
        first = entry or {"since": "2026-10-01 10:00:00", "seconds": 4320, "levels": 2,
                          "roles": {"kills_pve": {"delta": 1500, "rate": 1250.4}, "gold": {"delta": 5.5717, "rate": 4.643}}}
        second = {"since": "2026-10-02 11:30:00", "seconds": 1800, "levels": None,
                  "roles": {"kills_pve": {"reason": "no_stat", "why": "statistic missing"}, "gold": {"delta": 0, "rate": 0}}}
        data["recent"] = {"minutes": 30, "roles": ROLES,
                          "chars": {"A-": first, "B-": second, "C-": {"reason": "no_compare", "why": "too little"}}}
    return data


def table(html):
    body = html.split("<tbody>")[1].split("</tbody>")[0]
    return [re.findall(r"<td[^>]*>.*?</td>", row) for row in body.split("</tr>")[:-1]]


def text(cell):
    return [part for part in re.split(r"<[^>]*>", cell) if part]


def test_one_row_per_character_with_growth_and_value_per_hour():
    rows = table(recent.render(payload()))
    assert [len(row) for row in rows] == [5, 5, 5]
    assert [text(cell) for cell in rows[0]] == [["A&lt;b&gt;"], ["2026-10-01 10:00", "1\xa0h 12\xa0min played"], ["+2"],
                                                ["+1,500", "1,250 per h"], ["+5.57", "4.64 per h"]]
    assert [text(cell) for cell in rows[1]][2:] == [["–"], ["–", "statistic missing"], ["0.00", "0 per h"]]
    assert [text(cell) for cell in rows[2]] == [["C-"], ["–", "too little"], ["–"], ["–"], ["–"]]


def test_the_head_the_note_and_the_number_format_follow_the_language():
    html = recent.render(payload("de"))
    assert re.findall(r"<th(?: [^>]*)?>(.*?)</th>", html) == ["Charakter", "Verglichen mit", "Level", "Creatures killed", "Gold (in gold)"]
    assert "30" in html.split('id="recentNote">')[1] and "{minutes}" not in html
    assert "+1.500" in html and "5,57" in html


def test_a_character_without_an_entry_shows_dashes():
    data = payload()
    del data["recent"]["chars"]["C-"]
    assert [text(cell) for cell in table(recent.render(data))[2]] == [["C-"], ["–"], ["–"], ["–"], ["–"]]


def test_the_block_is_empty_without_the_field_or_characters():
    assert recent.render(payload(with_recent=False)) == ""
    assert recent.render({**payload(), "chars": []}) == ""


def test_the_block_has_place_13_between_the_rates_and_the_sessions():
    assert layout.INDEX[13] == ("recent", {}) and layout.MODULES["recent"] is recent
    template = TEMPLATE.read_text(encoding="utf-8")
    assert template.index('data-slot="1"') < template.index('data-slot="13"') < template.index('data-slot="11"')
    assert 'id="recent"' in layout.fill('<div data-slot="13"></div>', payload())
    assert layout.fill('<div data-slot="13"></div>', payload(with_recent=False)) == '<div data-slot="13"></div>'


def test_no_level_gained_is_a_real_zero():
    entry = {"since": "2026-10-01 10:00:00", "seconds": 1800, "levels": 0, "roles": {}}
    assert [text(cell) for cell in table(recent.render(payload(entry=entry)))[0]][2] == ["0"]
