# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
"""The block "Sessions" of the stats page: what it writes from the payload field "sessions"."""
import re
from pathlib import Path

from core import i18n
from pages.blocks import layout
from pages.blocks import sessions
from pages.blocks.view import View

ROOT = Path(__file__).resolve().parent.parent
NB = "\u00a0"


def payload(lang="en", last=None, chars=("A-", "B-"), with_sessions=True):
    last = {"start": "2026-12-17 12:35:52", "seconds": 94, "net": 99924, "gained": 99924, "spent": 0} if last is None else last
    data = {"lang": lang, "ui": i18n.html_strings(lang), "chars": [{"key": k, "label": k.rstrip("-")} for k in chars]}
    if with_sessions:
        data["sessions"] = {"total": {"count": 1234, "seconds": 7500, "avg": 6.0776},
                            "chars": {"A-": {"count": 3, "seconds": 3700, "avg": 1233.6, "last": last}}}
    return data


def rows(html):
    """The body rows as lists of the visible texts of their cells."""
    body = html.split("<tbody>")[1].split("</tbody>")[0]
    out = []
    for row in re.findall(r"<tr[^>]*>(.*?)</tr>", body):
        out.append([re.sub(r"<[^>]+>", "|", cell).strip("|") for cell in re.findall(r"<td[^>]*>(.*?)</td>", row)])
    return out


def render(data):
    return sessions.render(data, View(data), slot=11)


def test_the_total_row_comes_first_and_a_character_without_a_session_shows_dashes():
    total, a, b = rows(render(payload()))
    assert total == ["Total", "1,234", f"6{NB}s", f"2{NB}h 5{NB}min", "–"]
    assert a == ["A", "3", f"20{NB}min 34{NB}s", f"1{NB}h 1{NB}min", f"2026-12-17 12:35|1{NB}min 34{NB}s · +9.99{NB}g"]
    assert b == ["B", "–", "–", "–", "–"]


def test_the_gold_has_its_sign_and_unknown_gold_and_time_are_dashes():
    last = {"start": "2026-12-17 12:35:52", "seconds": 5, "net": -60, "gained": 0, "spent": 60}
    assert rows(render(payload(last=last)))[1][4].endswith(f"5{NB}s · −0.01{NB}g")
    assert rows(render(payload(last=dict(last, net=0))))[1][4].endswith(f"· 0.00{NB}g")
    assert rows(render(payload(last=dict(last, net=None))))[1][4] == f"2026-12-17 12:35|5{NB}s · –"
    assert rows(render(payload(last=dict(last, start=None))))[1][4].startswith("–|5")


def test_german_numbers_and_words():
    total, a, _b = rows(render(payload("de")))
    assert total[1] == "1.234" and total[3] == f"2{NB}Std. 5{NB}Min." and a[4].endswith(f"+9,99{NB}g")
    assert ">Sitzungen</summary>" in render(payload("de"))


def test_a_name_with_markup_cannot_break_out():
    html = render(payload(chars=("<b>x",)))
    assert "<b>x" not in html and "&lt;b&gt;x" in html


def test_the_block_is_empty_without_sessions_or_characters():
    assert render(payload(with_sessions=False)) == ""
    assert render(payload(chars=())) == ""
    empty = payload()
    empty["sessions"]["chars"] = {}
    assert render(empty) == ""


def test_the_block_has_place_11_right_after_the_rates():
    assert layout.INDEX[11] == ("sessions", {}) and layout.MODULES["sessions"] is sessions
    template = (ROOT / "src" / "template.html").read_text(encoding="utf-8")
    assert template.index('data-slot="1"') < template.index('data-slot="11"') < template.index('data-slot="2"')
    assert 'id="sessions"' in layout.fill('<div data-slot="11"></div>', payload())
    assert layout.fill('<div data-slot="11"></div>', payload(with_sessions=False)) == '<div data-slot="11"></div>'
