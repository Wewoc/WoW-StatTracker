# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
# Runs StatTrackerDetails.lua (the details window and its button) with the other files of the addon in an embedded Lua (lupa) against a
# faked game: the zones of this session and of everything counted, the sum, the columns, scrolling and what the window leaves unchanged.
# Skipped without lupa.

import pytest

from test_gather_lua import GATHER, LOOT, MAPS, herb, mine, move
from test_live_lua import LIVE, WINDOW, WINDOW_STUBS
from test_sessions_lua import SESSIONS, start, wait

pytest.importorskip("lupa")

DETAILS = SESSIONS.parent / "StatTrackerDetails.lua"
FILES = (LIVE, WINDOW, SESSIONS, GATHER, DETAILS)


def boot(extra=""):
    return start(files=FILES, before=WINDOW_STUBS + MAPS + LOOT + extra)


SAVED = r'''
StatTrackerSessions = { version = 1, sessions = {
    { key = "Alice-Realm", start = 100, stop = 200, zones = { m1442 = { time = 500, afk = 20, gather = { mine = { nodes = 1, items = { [9] = 4 } } } } } },
    { key = "Bob-Realm", start = 100, stop = 200, zones = { m1442 = { time = 7777, afk = 0 } } } },
    zoneNames = { m1442 = "Stonetalon", m1440 = "Ashenvale" }, itemNames = { [9] = "Copper Ore" },
    totals = { ["Alice-Realm"] = { since = 50, zones = { m1440 = { time = 3600, afk = 60, gather = { herb = { nodes = 2, items = { [7] = 6 } } } } } } } }
'''


def shown(lua, total):
    t = lua.eval(f"NS.Details.Table({'true' if total else 'false'})")
    rows = [(t.rows[i].name, t.rows[i].time, t.rows[i].afk, dict(t.rows[i].pieces.items())) for i in range(1, len(t.rows) + 1)]
    return rows, [t.kinds[i].key for i in range(1, len(t.kinds) + 1)], t


def test_the_session_shows_only_this_session_longest_zone_first():
    lua = boot(SAVED)
    wait(lua, 30)
    move(lua, "MAP = 1442")
    wait(lua, 90)
    herb(lua, 2447, 3, "GameObject-0-1-1")
    rows, kinds, t = shown(lua, False)
    assert rows == [("Stonetalon", "1m", "0s", {"herb": 3}), ("Ashenvale", "30s", "0s", {})]
    assert kinds == ["herb"]
    assert (t.sum.name, t.sum.time, t.sum.afk, dict(t.sum.pieces.items())) == ("Sum", "2m", "0s", {"herb": 3})


def test_the_total_adds_the_dropped_the_saved_and_the_running_session_of_this_character_only():
    lua = boot(SAVED)
    wait(lua, 100)
    mine(lua, 9, 2, "GameObject-0-1-2")
    before = lua.eval("Serialize(StatTrackerSessions.totals)")
    rows, kinds, t = shown(lua, True)
    assert rows == [("Ashenvale", "1h 01m", "1m", {"herb": 6, "mine": 2}), ("Stonetalon", "8m", "20s", {"mine": 4})]
    assert kinds == ["herb", "mine"]
    assert (t.sum.time, dict(t.sum.pieces.items()), t.since) == ("1h 10m", {"herb": 6, "mine": 6}, 50)
    assert t.sum["items"][9].count == 6 and t.sum["items"][9].name == "Item 9"          # the name of the running session wins
    assert lua.eval("Serialize(StatTrackerSessions.totals)") == before                    # reading changes nothing
    assert shown(lua, True)[0] == rows                                                    # and counts nothing twice


def test_the_running_session_is_not_counted_twice_when_its_record_is_saved_already():
    lua = boot()
    wait(lua, 300)                                                    # the record of the session is written while it runs
    assert lua.eval("#StatTrackerSessions.sessions") == 1
    assert shown(lua, True)[0] == [("Ashenvale", "5m", "0s", {})]


def test_an_afk_that_one_part_does_not_know_is_a_dash():
    lua = boot(SAVED.replace("time = 3600, afk = 60", "time = 3600"))
    wait(lua, 100)
    rows, _, t = shown(lua, True)
    assert rows[0][2] == "-" and t.sum.afk == "-" and rows[1][2] == "20s"


def test_without_a_session_there_is_no_table_and_the_window_says_so():
    lua = start(login=False, files=FILES, before=WINDOW_STUBS + MAPS + LOOT)
    assert lua.eval("NS.Details.Table(false)") is None
    lua.execute("NS.Details.Open()")
    assert lua.eval("NS.Details.window.foot.text") == "No time recorded yet." and lua.eval("NS.Details.window.sum.shown") is False
    assert not [line for line in map(str, lua.eval("CHAT").values()) if "error" in line]


def cells(lua, frame):
    return [str(c.text) for c in lua.eval(f"NS.Details.window.{frame}.cells").values()]


def test_the_button_of_the_live_window_opens_and_closes_the_details():
    lua = boot(SAVED)
    wait(lua, 100)
    lua.execute("NS.Live.OpenWindow()")
    assert lua.eval("NS.Live.window.details.text") == "Details" and lua.eval("NS.Details.window") is None
    rows = len(lua.eval("NS.Live.WindowLines(NS.Live.Values())"))
    assert lua.eval("NS.Live.window.height") == 26 + 16 * rows + 18 + 22
    lua.execute("local b = NS.Live.window.details; b.scripts.OnClick(b)")
    assert lua.eval("NS.Details.window:IsShown()") is True
    assert cells(lua, "head")[:4] == ["Zone", "Time", "AFK", ""] and cells(lua, "sum")[:3] == ["Sum", "1m", "0s"]
    assert lua.eval("NS.Details.window.title.text") == "StatTracker - Details: Alice-Realm"
    assert lua.eval("NS.Details.window.viewButton.text") == "Session"
    lua.execute("local b = NS.Details.window.viewButton; b.scripts.OnClick(b)")
    assert lua.eval("NS.Details.window.viewButton.text") == "Total"
    assert cells(lua, "head")[:5] == ["Zone", "Time", "AFK", "Herbs", "Ore"]
    assert cells(lua, "sum")[:5] == ["Sum", "1h 10m", "1m", "6", "4"]
    assert cells(lua, "rows[2]")[:5] == ["Stonetalon", "8m", "20s", "-", "4"]
    assert lua.eval("NS.Details.window.width") == 20 + 150 + 2 * 62 + 2 * 70
    lua.execute("local r = NS.Details.window.rows[2]; r.scripts.OnEnter(r)")
    assert (lua.eval("TIP[1]"), lua.eval("TIP[2]")) == ("Stonetalon", "Copper Ore 4")
    lua.execute("local b = NS.Details.window.viewButton; b.scripts.OnClick(b)")
    assert lua.eval("NS.Details.window.viewButton.text") == "Session"
    assert cells(lua, "head")[3] == "" and lua.eval("NS.Details.window.rows[2].shown") is False
    lua.execute("local b = NS.Live.window.details; b.scripts.OnClick(b)")
    assert lua.eval("NS.Details.window:IsShown()") is False


def test_the_open_window_follows_the_time_and_a_closed_one_does_nothing():
    lua = boot()
    wait(lua, 100)
    lua.execute("NS.Details.Open()")
    wait(lua, 100)
    assert cells(lua, "sum")[1] == "3m"
    lua.execute("local c = NS.Details.window.close; c.scripts.OnClick(c)")
    wait(lua, 600)
    assert cells(lua, "sum")[1] == "3m" and lua.eval("NS.Details.window:IsShown()") is False


def test_many_zones_scroll_with_the_mouse_wheel():
    zones = ", ".join(f"m{n} = {{ time = {100 * n}, afk = 0 }}" for n in range(1, 21))
    lua = boot(f'StatTrackerSessions = {{ version = 1, sessions = {{ {{ key = "Alice-Realm", start = 1, stop = 2, zones = {{ {zones} }} }} }} }}')
    wait(lua, 10)
    lua.execute("NS.Details.Open(); local b = NS.Details.window.viewButton; b.scripts.OnClick(b)")
    first = lambda: cells(lua, "rows[1]")[0]
    assert first() == "m20" and "zones 1-14 of 21" in lua.eval("NS.Details.window.foot.text")
    wheel = "local w = NS.Details.window; w.scripts.OnMouseWheel(w, %d)"
    lua.execute(wheel % -1)
    assert first() == "m19"
    lua.execute(wheel % -100)
    assert "zones 8-21 of 21" in lua.eval("NS.Details.window.foot.text")
    lua.execute(wheel % 100)
    assert first() == "m20"


def test_the_position_is_kept_in_the_settings_of_the_window():
    lua = boot()
    lua.execute("NS.Details.Open(); local w = NS.Details.window; w:ClearAllPoints(); w:SetPoint('TOPLEFT', UIParent, 'TOPLEFT', 40, -50); w.scripts.OnDragStop(w)")
    saved = lua.eval("StatTrackerUI.settings.details")
    assert (saved.point, saved.rel, saved.x, saved.y) == ("TOPLEFT", "TOPLEFT", 40, -50)


@pytest.mark.parametrize("locale, sum_name, since", [("enUS", "Sum", "Counted since "), ("deDE", "Summe", "Gezaehlt seit ")])
def test_the_texts_follow_the_language_and_stay_ascii(locale, sum_name, since):
    lua = boot(f'function GetLocale() return "{locale}" end\n' + SAVED)
    wait(lua, 100)
    lua.execute("NS.Details.Open()")
    text = DETAILS.read_text(encoding="utf-8")
    assert text.isascii()
    if lua.eval("NS.Details.window.sum.cells[1].text") == sum_name:                        # the language is read when the files load
        assert lua.eval("NS.Details.window.foot.text").startswith(since)


def test_two_items_of_one_kind_in_a_zone_are_added():
    lua = boot()
    wait(lua, 10)
    herb(lua, 2447, 3, "GameObject-0-1-1")
    herb(lua, 765, 5, "GameObject-0-1-2")
    assert shown(lua, False)[0][0][3] == {"herb": 8}


def test_a_window_hidden_by_the_game_is_not_drawn_again():
    lua = boot()
    wait(lua, 100)
    lua.execute("NS.Details.Open()")
    lua.execute("NS.Details.window:Hide()")                           # not through Close
    wait(lua, 600)
    assert cells(lua, "sum")[1] == "1m"


def test_switching_between_session_and_total_starts_at_the_top_again():
    zones = ", ".join(f"m{n} = {{ time = {100 * n}, afk = 0 }}" for n in range(1, 21))
    lua = boot(f'StatTrackerSessions = {{ version = 1, sessions = {{ {{ key = "Alice-Realm", start = 1, stop = 2, zones = {{ {zones} }} }} }} }}')
    wait(lua, 10)
    lua.execute("NS.Details.Open(); local b = NS.Details.window.viewButton; b.scripts.OnClick(b)")
    lua.execute("local t = NS.Details.Table; NS.Details.Table = function() return t(true) end")      # the session is as long
    lua.execute("local w = NS.Details.window; w.scripts.OnMouseWheel(w, -3); local b = w.viewButton; b.scripts.OnClick(b)")
    assert cells(lua, "rows[1]")[0] == "m20"
