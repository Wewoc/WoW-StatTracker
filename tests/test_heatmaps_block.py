#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
"""The block "When I play" of the stats page: what it writes from the payload field "heat"."""

import re
from pathlib import Path

from core import i18n
from pages.blocks import heatmaps, layout

TEMPLATE = Path(__file__).resolve().parents[1] / "src" / "template.html"


def payload(days=None, week=None, lang="de"):
    grid = [[0] * 24 for _ in range(7)]
    for (day, hour), seconds in (week or {(0, 9): 3600, (6, 23): 900}).items():
        grid[day][hour] = seconds
    return {"lang": lang, "ui": i18n.html_strings(lang), "chars": [{"key": "A-"}],
            "heat": {"week": grid, "days": days if days is not None else {"2026-12-16": 3600, "2026-12-20": 900}}}


def rows(html, table):
    body = html.split(f'id="{table}"')[1].split("<tbody>")[1].split("</tbody>")[0]
    return [re.findall(r"<td[^>]*>.*?</td>", row) for row in body.split("</tr>")[:-1]]


def test_the_weekday_table_has_a_row_per_day_and_a_column_per_hour():
    table = rows(heatmaps.render(payload()), "heatWeek")
    assert len(table) == 7 and all(len(cells) == 24 for cells in table)
    assert table[0][9] == '<td title="Mo 09:00 · 1\xa0Std. 0\xa0Min."><i class="h4"></i></td>'
    assert table[6][23] == '<td title="So 23:00 · 15\xa0Min. 0\xa0s"><i class="h1"></i></td>'
    assert table[0][10] == "<td></td>"


def test_the_strength_is_a_quarter_of_the_largest_square_rounded_up():
    table = rows(heatmaps.render(payload(week={(0, 0): 1, (0, 1): 100, (0, 2): 101, (0, 3): 200, (0, 4): 300, (0, 5): 301, (0, 6): 400})), "heatWeek")
    assert [re.search(r"h(\d)", cell)[1] for cell in table[0][:7]] == ["1", "1", "2", "2", "3", "4", "4"]


def test_the_calendar_runs_from_the_first_to_the_newest_day_in_week_columns():
    html = heatmaps.render(payload(days={"2026-12-16": 3600, "2026-12-28": 60}, lang="en"))      # Wednesday to Monday two weeks later
    table = rows(html, "heatDays")
    assert len(table) == 7 and all(len(cells) == 3 for cells in table)
    off = '<td class="off"></td>'
    assert table[0][0] == table[1][0] == off                                      # before the first day
    assert "Wed 2026-12-16" in table[2][0] and table[3][0] == "<td></td>"         # a day without play time stays empty
    assert "Mon 2026-12-28" in table[0][2] and table[1][2] == off                 # after the newest day
    assert 'class="h1"' in table[0][2]                                            # measured against the largest day of the calendar


def test_a_month_is_named_when_it_has_three_weeks():
    html = heatmaps.render(payload(days={"2026-10-26": 60, "2026-12-14": 60}))
    head = html.split('id="heatDays"')[1].split("</thead>")[0]
    assert re.findall(r'<th colspan="(\d+)">(\w*)</th>', head) == [("1", ""), ("5", "Nov"), ("2", "")]


def test_without_sessions_or_characters_the_block_is_left_out():
    assert heatmaps.render({"chars": [{"key": "A-"}], "ui": {}}) == ""
    assert heatmaps.render(payload(days={})) == ""
    assert heatmaps.render(dict(payload(), chars=[])) == ""


def test_the_block_stands_below_the_sessions():
    assert layout.INDEX[12] == ("heatmaps", {}) and layout.MODULES["heatmaps"] is heatmaps
    template = TEMPLATE.read_text(encoding="utf-8")
    assert template.index('data-slot="11"') < template.index('data-slot="12"') < template.index('data-slot="2"')
    assert 'id="heat"' in layout.fill('<div data-slot="12"></div>', payload())


def test_the_names_of_days_and_months_are_complete():
    for lang in ("de", "en"):
        texts = i18n.html_strings(lang)
        assert len(texts["heat_weekdays"].split(",")) == 7 and len(texts["heat_months"].split(",")) == 12


def with_rates(**rates):
    data = payload(lang="de")
    empty = [[None] * 24 for _ in range(7)]
    for name, (squares, days) in rates.items():
        week = [list(hours) for hours in empty]
        for (day, hour), value in squares.items():
            week[day][hour] = value
        data["heat"].setdefault("rates", {})[name] = {"week": week, "days": days}
    return data


def test_without_values_there_is_no_choice():
    html = heatmaps.render(payload())
    assert "heatm" not in html and 'class="hm' not in html


def test_a_button_and_two_heatmaps_per_value_that_the_sessions_know():
    html = heatmaps.render(with_rates(deaths=({}, {"2026-12-16": 2}), gold=({(0, 9): 123456}, {"2026-12-16": 50000})))
    assert re.findall(r'id="heatm_(\w+)"', html) == ["time", "gold", "deaths"]          # the order of the buttons, only what is known
    assert 'id="heatm_time" checked' in html and html.count(" checked") == 1
    assert 'title="Mo 09:00 · 12,35\xa0g pro Std."' in html and "Mi 2026-12-16 · 5,00\xa0g" in html
    assert rows(html, "heatWeek_gold")[0][10] == "<td></td>"


def test_a_known_zero_says_zero_without_a_colour_and_too_few_sessions_say_so():
    html = heatmaps.render(with_rates(quests=({(0, 9): 0, (0, 10): 4}, {"2026-12-16": 0}), kills=({}, {"2026-12-16": 7})))
    table = rows(html, "heatWeek_quests")
    assert table[0][9] == '<td title="Mo 09:00 · 0 pro Std."></td>'
    assert table[0][10].endswith('<i class="h4"></i></td>')
    assert 'id="heatWeek_kills"' not in html and "Noch in keinem Feld 3 Sitzungen." in html
    assert rows(html, "heatDays_kills")[2][0].endswith('<i class="h4"></i></td>')


def test_the_template_shows_the_heatmaps_of_the_chosen_button():
    template = TEMPLATE.read_text(encoding="utf-8")
    for name in ("time", *heatmaps.METRICS):
        assert f"#heatm_{name}:checked ~ .hm-{name}" in template


def test_a_row_per_character_with_sessions_and_a_column_per_week():
    data = payload(days={"2026-12-16": 3600, "2026-12-28": 60})
    data["chars"] = [{"key": "A-", "label": "Anna"}, {"key": "B-", "label": "<Bo>"}, {"key": "C-"}]
    data["heat"]["chars"] = {"B-": {"2026-12-14": 3600}, "A-": {"2026-12-28": 900}}
    html = heatmaps.render(data)
    table = rows(html, "heatChars")
    assert len(table) == 2 and all(len(cells) == 3 for cells in table)          # no row for C without a session, in the order of the page
    assert html.index(">Anna</th>") < html.index(">&lt;Bo&gt;</th>")
    assert table[0][:2] == ["<td></td>", "<td></td>"] and 'class="h1"' in table[0][2]
    assert 'title="&lt;Bo&gt; · Woche ab 2026-12-14 · 1\xa0Std. 0\xa0Min."' in table[1][0]


def test_the_character_heatmap_follows_the_buttons():
    data = with_rates(gold=({}, {"2026-12-16": 50000}))
    data["heat"]["chars"] = {"A-": {"2026-12-14": 60}}
    data["heat"]["rates"]["gold"]["chars"] = {"A-": {"2026-12-14": 50000}}
    html = heatmaps.render(data)
    assert "A- · Woche ab 2026-12-14 · 5,00\xa0g" in html.split('class="hm hm-gold"')[1]
    assert 'id="heatChars_gold"' not in html.split('class="hm hm-gold"')[0]
