# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
# Runs the flights in the map window (StatTrackerMap.lua, Sessions.Flown and the totals of StatTrackerSessions.lua) in an embedded Lua
# (lupa) against a faked game: which lines are drawn where and how thick, with and without the time, for the session or for everything
# counted, and that they are only drawn again after a change. Skipped without lupa.

import pytest

from test_live_lua import LIVE, WINDOW_STUBS
from test_gather_lua import LOOT, MAPS
from test_map_lua import DRAW, FILES, SAVED, boot, choices, choose, click, drawn, files, hover, show
from test_sessions_lua import SESSIONS, start, wait

pytest.importorskip("lupa")

A, B, C = "1414:1000,2000:3000,2000", "1414:5000,5000:5000,9000", "1415:1000,1000:2000,2000"
FLIGHTS = SAVED + f'''
StatTrackerSessions.flightRoutes = {{ ["{A}"] = {{ map = 1414, path = "1000,2000;2000,4000;3000,2000" }},
    ["{B}"] = {{ map = 1414, path = "5000,5000;5000,9000" }}, ["{C}"] = {{ map = 1415, path = "1000,1000;2000,2000" }} }}
StatTrackerSessions.sessions[1].flights = {{ ["{A}"] = 3, ["{C}"] = 1, ["1414:1,1:2,2"] = 5 }}
StatTrackerSessions.sessions[2].flights = {{ ["{B}"] = 9 }}
StatTrackerSessions.totals = {{ ["Alice-Realm"] = {{ since = 1, zones = {{}}, flights = {{ ["{A}"] = 1 }} }} }}
'''
W, H = 701.4, 350.7                                         # the faked picture is 1000 x 500


def lines(lua):
    pool = lua.eval("NS.Map.window.canvas.lines")
    return [line for line in pool.values() if line.shown] if pool is not None else []


def ends(lua):
    return [tuple(round(v, 1) for v in (*line["from"].values(), *line.to.values())) for line in lines(lua)]


def foot(lua):
    return lua.eval("NS.Map.window.foot.text")


def test_the_time_alone_draws_no_line():
    lua = boot(FLIGHTS)
    assert lines(lua) == [] and files(lua) == [42] and "flights" not in foot(lua)


def test_flights_draws_only_the_ways_of_the_character_on_this_continent():
    lua = boot(FLIGHTS)
    show(lua, "Flights")
    assert ends(lua) == [(round(.1 * W, 1), round(.2 * H, 1), round(.2 * W, 1), round(.4 * H, 1)),
                         (round(.2 * W, 1), round(.4 * H, 1), round(.3 * W, 1), round(.2 * H, 1))]
    assert files(lua) == [] and drawn(lua, "OVERLAY") == [] and len(drawn(lua, "BACKGROUND")) == 2      # the grey map stays
    assert lua.eval("NS.Map.window.metricButton.text") == "Flights" and foot(lua).startswith("Lines: flights")
    choose(lua, "* Eastern")
    assert len(lines(lua)) == 1


def test_time_and_flights_draws_both():
    lua = boot(FLIGHTS)
    show(lua, "Time + flights")
    assert len(lines(lua)) == 2 and files(lua) == [42] and len(drawn(lua, "OVERLAY")) == 1
    assert foot(lua).startswith("Yellow little, red much. Lines: flights")
    show(lua, "Time")
    assert lines(lua) == [] and files(lua) == [42]


def test_a_route_is_thicker_the_more_often_it_was_flown_up_to_a_limit():
    lua = boot(FLIGHTS)
    show(lua, "Flights")
    assert {line.thickness for line in lines(lua)} == {3.5}        # 3 flights of the session and 1 of the totals
    choose(lua, "* Eastern")
    assert lines(lua)[0].thickness == 2
    lua = boot(FLIGHTS.replace(f'["{A}"] = 3', f'["{A}"] = 300'))
    show(lua, "Flights")
    assert lines(lua)[0].thickness == 5


def test_the_session_shows_its_own_flights_as_soon_as_they_are_over():
    lua = boot(FLIGHTS)
    show(lua, "Flights")
    click(lua, "viewButton")
    choose(lua, "* Kalimdor" if "* Kalimdor" in listed(lua) else "Kalimdor")
    assert lines(lua) == [] and foot(lua).startswith("No flights on this continent yet.")
    lua.execute(f'''NS.Gather.Flights = function() return {{ ["{B}"] = 1, new = 1 }},
                    {{ new = {{ map = 1414, path = "0,0;10000,10000" }} }} end''')
    wait(lua, 6)                                                    # the window draws itself again
    assert sorted(ends(lua)) == [(0, 0, W, round(H, 1)), (round(.5 * W, 1), round(.5 * H, 1), round(.5 * W, 1), round(.9 * H, 1))]


def test_the_running_session_is_counted_once_in_the_total():
    lua = boot(FLIGHTS)
    lua.execute(f'NS.Gather.Flights = function() return {{ ["{B}"] = 2 }}, {{}} end')
    wait(lua, 100)                                                  # the running session has a saved record now
    assert lua.eval(f'StatTrackerSessions.sessions[3].flights["{B}"]') == 2
    show(lua, "Flights")
    assert sorted(line.thickness for line in lines(lua)) == [2.5, 3.5, 3.5]


def listed(lua):
    click(lua, "continentButton")
    names = [b.text for b in lua.eval("NS.Map.window.list.entries").values() if b.shown]
    click(lua, "continentButton")
    return names


def test_without_flights_the_window_says_so_and_the_time_still_shows():
    lua = boot()
    show(lua, "Flights")
    assert lines(lua) == [] and foot(lua) == "No flights on this continent yet. Map (c) Blizzard Entertainment."
    show(lua, "Time + flights")
    assert files(lua) == [42] and "No flights" in foot(lua)


def test_the_lines_are_only_drawn_again_after_a_change():
    lua = boot(FLIGHTS)
    show(lua, "Flights")
    lua.execute("DRAWN = 0")
    wait(lua, 60)
    assert lua.globals().DRAWN == 0 and len(lines(lua)) == 2
    lua.execute(f'StatTrackerSessions.sessions[1].flights["{A}"] = 5')
    wait(lua, 6)
    assert lua.globals().DRAWN == 2 and lines(lua)[0].thickness == 4.5
    lua.execute(f'StatTrackerSessions.flightRoutes["{A}"].path = "1000,2000;3000,2000"')
    wait(lua, 6)
    assert len(lines(lua)) == 1
    show(lua, "Time")
    show(lua, "Flights")                                            # hidden in between: drawn again
    assert len(lines(lua)) == 1


def test_short_pieces_are_put_together_and_the_end_is_kept():
    way = ";".join(f"{1000 + 10 * i},2000" for i in range(101))     # 100 pieces of 0.7 pixels
    lua = boot(FLIGHTS.replace("1000,2000;2000,4000;3000,2000", way))
    show(lua, "Flights")
    found = ends(lua)
    assert 10 < len(found) < 20 and found[-1][2] == round(.2 * W, 1)
    assert all(a[2:] == b[:2] for a, b in zip(found, found[1:]))    # no gap


def test_only_one_list_is_open_at_a_time_and_closing_the_window_closes_it():
    lua = boot(FLIGHTS)
    shown = lambda name: lua.eval(f"NS.Map.window.{name}:IsShown()")
    click(lua, "metricButton")
    assert shown("choices") and hover(lua, 100, 100)[0] is None
    click(lua, "continentButton")
    assert shown("list") and not shown("choices")
    click(lua, "metricButton")
    assert shown("choices") and not shown("list")
    click(lua, "metricButton")
    assert not shown("choices")
    click(lua, "metricButton")
    lua.execute("local c = NS.Map.window.close; c.scripts.OnClick(c)")
    assert not shown("choices")


def test_a_kind_that_is_gone_leaves_the_list():
    lua = boot(FLIGHTS)
    click(lua, "metricButton")
    assert choices(lua) == ["Time", "Flights", "Time + flights", "Ore"]
    click(lua, "viewButton")
    click(lua, "metricButton")
    click(lua, "metricButton")
    assert choices(lua) == ["Time", "Flights", "Time + flights"]


def test_the_mouse_names_only_the_zone_with_the_flights_alone():
    lua = boot(FLIGHTS)
    show(lua, "Flights")
    lua.execute("LINES = {}; local add = GameTooltip.AddLine; GameTooltip.AddLine = function(self, text, ...) LINES[#LINES + 1] = text; return add(self, text, ...) end")
    hover(lua, 100, 100)
    assert list(lua.globals().LINES.values()) == ["Stonetalon"]
    show(lua, "Time + flights")
    hover(lua, 100, 100)
    assert list(lua.globals().LINES.values()) == ["Stonetalon", "Stonetalon", "15m"]


def test_a_client_without_lines_still_shows_the_map():
    lua = boot(FLIGHTS)
    lua.execute("NS.Map.window.canvas.CreateLine = nil")
    show(lua, "Time + flights")
    assert files(lua) == [42] and lines(lua) == []
    assert not [line for line in map(str, lua.eval("CHAT").values()) if "error" in line]


@pytest.mark.parametrize("damage", [
    "StatTrackerSessions.flightRoutes = 5", f'StatTrackerSessions.flightRoutes["{A}"] = {{ map = "x", path = "1,1;2,2" }}',
    f'StatTrackerSessions.flightRoutes["{A}"].path = nil', f'StatTrackerSessions.flightRoutes["{A}"].path = "nonsense"',
    'StatTrackerSessions.sessions[1].flights = "x"; StatTrackerSessions.totals = 7'])
def test_damaged_flights_draw_nothing_and_break_nothing(damage):
    lua = boot(FLIGHTS)
    lua.execute(damage)
    show(lua, "Time + flights")
    assert lines(lua) == [] and files(lua) == [42]
    assert not [line for line in map(str, lua.eval("CHAT").values()) if "error" in line]


def test_the_window_changes_no_flight():
    lua = boot(FLIGHTS)
    text = "Serialize(StatTrackerSessions.flightRoutes) .. Serialize(StatTrackerSessions.sessions[1]) .. Serialize(StatTrackerSessions.totals)"
    before = lua.eval(text)
    show(lua, "Flights")
    show(lua, "Time + flights")
    assert lua.eval(text) == before


# ---------------------------------------------------------------- the flights of dropped sessions
def dropped(first, extra=""):
    lua = start(files=(LIVE, SESSIONS), login=False, before=f'''StatTrackerSessions = {{ version = 1, sessions = {{ {first} }} }}
        for i = #StatTrackerSessions.sessions + 1, 1001 do
            StatTrackerSessions.sessions[i] = {{ key = "Z-R", start = 1000 + i, stop = 1000 + i }}
        end {extra}''')
    assert lua.eval("#StatTrackerSessions.sessions") == 1000
    return lua.eval('StatTrackerSessions.totals and StatTrackerSessions.totals["A-R"]')


def test_the_flights_of_a_dropped_session_go_into_the_totals():
    record = '{ key = "A-R", start = 1, stop = 2, zones = { taxi = { time = 9 } }, flights = { r = 2, bad = "x" } }'
    total = dropped(record)
    assert dict(total.flights.items()) == {"r": 2} and total.zones.taxi.time == 9
    total = dropped(record, 'StatTrackerSessions.totals = { ["A-R"] = { since = 1, zones = {}, flights = { r = 5, s = 1 } } }')
    assert dict(total.flights.items()) == {"r": 7, "s": 1}


def test_a_dropped_session_with_flights_only_or_without_any():
    total = dropped('{ key = "A-R", start = 1, stop = 2, flights = { r = 2 } }')
    assert dict(total.flights.items()) == {"r": 2} and total.since == 1
    assert dropped('{ key = "A-R", start = 1, stop = 2, zones = { m1 = { time = 9 } } }').flights is None
    assert dropped('{ key = "A-R", start = 1, stop = 2 }') is None


def test_the_german_texts():
    lua = start(files=FILES, before="GetLocale = function() return 'deDE' end\n" + WINDOW_STUBS + MAPS + LOOT + DRAW + FLIGHTS)
    wait(lua, 10)
    lua.execute("NS.Map.Open()")
    click(lua, "metricButton")
    assert choices(lua) == ["Zeit", "Fluege", "Zeit + Fluege"]
