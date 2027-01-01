# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
# Runs what StatTrackerGather.lua counts per zone besides the time (deaths, quests, the level, and what Gather.Add is told) in an embedded
# Lua (lupa) against the faked game of test_gather_lua.py: it goes into the record of the session, survives a /reload and stays in the
# totals of dropped sessions. Only finite numbers, nothing made up. Skipped without lupa (listed in requirements-dev.txt).

import pytest

from test_gather_lua import FILES, MAPS, boot, move
from test_live_lua import set_stats
from test_sessions_lua import logout, record, reload_ui, wait

pytest.importorskip("lupa")

LEVEL = MAPS + "LEVEL = 10\nfunction UnitLevel() return LEVEL end\n"


def zone(lua, name="m1440"):
    return record(lua).zones[name]


def add(lua, field, amount):
    lua.execute(f'NS.Gather.Add("{field}", {amount})')


def test_deaths_and_quests_count_in_the_zone_they_happen_in():
    lua = boot(before=LEVEL)
    wait(lua, 60)
    move(lua, "", "PLAYER_DEAD")
    move(lua, "", "QUEST_TURNED_IN")
    move(lua, "", "QUEST_TURNED_IN")
    move(lua, "MAP = 1442")
    move(lua, "", "PLAYER_DEAD")
    wait(lua, 60)
    logout(lua)
    assert (zone(lua).deaths, zone(lua).quests) == (1, 2)
    assert (zone(lua, "m1442").deaths, zone(lua, "m1442").quests) == (1, 0)


def test_what_is_told_goes_to_the_current_zone_and_survives_a_reload():
    lua = boot(before=LEVEL)
    wait(lua, 60)
    add(lua, "xp", 500)
    add(lua, "levels", 0.25)
    add(lua, "gained", 120)
    move(lua, "MAP = 1442")
    add(lua, "kills", 3)
    wait(lua, 60)
    reload_ui(lua, files=FILES)
    wait(lua, 30)
    add(lua, "kills", 2)
    logout(lua)
    assert (zone(lua).xp, zone(lua).levels, zone(lua).gained, zone(lua).kills) == (500, 0.25, 120, None)      # kills were told only after leaving
    assert zone(lua, "m1442").kills == 5 and zone(lua, "m1442").xp == 0


def test_what_was_never_told_is_missing_not_zero():
    lua = boot(before=LEVEL + "GetMoney = nil")                           # no money, no experience, no statistics
    wait(lua, 60)
    logout(lua)
    entry = zone(lua)
    assert (entry.xp, entry.levels, entry.gained, entry.spent, entry.kills, entry.blows) == (None,) * 6


@pytest.mark.parametrize("call", ['"xp", 0/0', '"xp", 1/0', '"xp", -1', '"nonsense", 5', '"time", 5', '"xp", "7"', '"xp", nil'])
def test_unusable_amounts_change_nothing(call):
    lua = boot(before=LEVEL)
    wait(lua, 60)
    lua.execute(f"NS.Gather.Add({call})")
    logout(lua)
    assert zone(lua).xp is None and zone(lua).time == 60 and lua.eval("NonFinite(StatTrackerSessions)") is False


def test_the_level_range_of_a_zone():
    lua = boot(before=LEVEL)
    wait(lua, 60)
    lua.execute('LEVEL = 11; Fire("PLAYER_LEVEL_UP", 11)')
    wait(lua, 60)
    move(lua, "MAP = 1442")
    wait(lua, 60)
    logout(lua)
    assert (zone(lua).levelMin, zone(lua).levelMax) == (10, 11)
    assert (zone(lua, "m1442").levelMin, zone(lua, "m1442").levelMax) == (11, 11)


def test_the_totals_of_dropped_sessions_keep_the_counts_and_the_time_they_cover():
    old = '{ key = "A-R", start = 10, stop = 100, zones = { m1 = { time = 90 } } }'
    new = ('{ key = "A-R", start = 200, stop = 300, zones = { m1 = { time = 100, xp = 50, levels = 0.5, deaths = 1, quests = 2, gained = 7, '
           'spent = 3, kills = 4, blows = 5, levelMin = 8, levelMax = 9 } } }')
    lua = boot(login=False, before=LEVEL)
    lua.execute(f"StatTrackerSessions = {{ version = 1, sessions = {{ {old}, {new} }} }}; "
                'for i = 1, 1000 do table.insert(StatTrackerSessions.sessions, { key = "B-R", start = 1000 + i, stop = 1001 + i }) end')
    lua.execute('for _, f in ipairs(FRAMES) do f:RegisterEvent("ADDON_LOADED") end; Fire("ADDON_LOADED", "StatTracker")')
    entry = lua.eval('StatTrackerSessions.totals["A-R"].zones.m1')
    assert (entry.time, entry.counted) == (190, 100)
    assert (entry.xp, entry.levels, entry.deaths, entry.quests, entry.gained, entry.spent, entry.kills, entry.blows) == (50, 0.5, 1, 2, 7, 3, 4, 5)
    assert (entry.levelMin, entry.levelMax) == (8, 9)


# ---------------------------------------------------------------- what the live file tells
XPGAME = LEVEL + r"""
XP, XPMAX = 200, 1000
function UnitXP() return XP end
function UnitXPMax() return XPMAX end
"""


def test_experience_counts_to_the_zone_it_was_won_in_also_over_a_level_up():
    lua = boot(before=XPGAME)
    wait(lua, 60)
    lua.execute('XP = 500; Fire("PLAYER_XP_UPDATE", "player")')
    move(lua, "MAP = 1442")
    lua.execute('LEVEL, XP, XPMAX = 11, 100, 2000; Fire("PLAYER_LEVEL_UP", 11); Fire("PLAYER_XP_UPDATE", "player")')
    wait(lua, 60)
    logout(lua)
    assert zone(lua).xp == 300 and zone(lua).levels == pytest.approx(0.3)
    assert zone(lua, "m1442").xp == 600 and zone(lua, "m1442").levels == pytest.approx(0.55)
    assert record(lua).xp.gained == 900                                    # the zones add up to the session
    assert lua.eval("NonFinite(StatTrackerSessions)") is False


def test_skipped_levels_give_the_zone_the_levels_but_no_raw_experience():
    lua = boot(before=XPGAME)
    wait(lua, 60)
    lua.execute('LEVEL, XP, XPMAX = 13, 500, 2000; Fire("PLAYER_XP_UPDATE", "player")')
    logout(lua)
    assert zone(lua).xp == 0 and zone(lua).levels == pytest.approx(0.8 + 2 + 0.25)


def test_money_received_and_paid_out_counts_to_the_zone():
    lua = boot(before=XPGAME)
    wait(lua, 60)
    lua.execute('MONEY = 300; Fire("PLAYER_MONEY")')
    move(lua, "MAP = 1442")
    lua.execute('MONEY = 250; Fire("PLAYER_MONEY")')
    wait(lua, 60)
    logout(lua)
    assert (zone(lua).gained, zone(lua).spent) == (300, 0)
    assert (zone(lua, "m1442").gained, zone(lua, "m1442").spent) == (0, 50)


def test_kills_and_killing_blows_count_with_the_reading_after_them():
    lua = boot(before=XPGAME)
    set_stats(lua, {107: "100", 1487: "40"})
    wait(lua, 100)
    set_stats(lua, {107: "103", 1487: "41"})
    wait(lua, 70)                                                          # the next regular reading
    move(lua, "MAP = 1442")
    set_stats(lua, {107: "108", 1487: "41"})
    wait(lua, 70)
    logout(lua)
    assert (zone(lua).kills, zone(lua).blows) == (3, 1)
    assert (zone(lua, "m1442").kills, zone(lua, "m1442").blows) == (5, 0)


def test_an_older_session_does_not_dump_its_kills_into_the_current_zone():
    lua = boot(before=XPGAME)
    set_stats(lua, {107: "100"})
    wait(lua, 200)
    set_stats(lua, {107: "150"})
    lua.execute("StatTrackerUI.session.seen = nil")                        # a session begun with an addon that did not keep it
    wait(lua, 70)
    logout(lua)
    assert zone(lua).kills == 0


# ---------------------------------------------------------------- loading screens and zeros
def test_a_loading_screen_that_tells_zeros_counts_nothing():
    lua = boot(login=False, before=XPGAME)                                 # seen in the game: the whole money "spent" and "received" again
    lua.execute('MONEY = 772488; Fire("PLAYER_ENTERING_WORLD", true, false)')
    set_stats(lua, {107: "100"})
    wait(lua, 100)
    lua.execute('Fire("PLAYER_LEAVING_WORLD"); MONEY, XP, XPMAX = 0, 0, 0')
    set_stats(lua, {107: "0"})
    lua.execute('Fire("PLAYER_MONEY"); Fire("PLAYER_XP_UPDATE", "player")')
    wait(lua, 70)                                                          # a regular reading falls into the loading screen
    lua.execute('MONEY, XP, XPMAX = 772488, 200, 1000')
    set_stats(lua, {107: "100"})
    lua.execute('Fire("PLAYER_ENTERING_WORLD", false, false); Fire("PLAYER_MONEY")')
    wait(lua, 70)
    lua.execute('XP = 300; Fire("PLAYER_XP_UPDATE", "player")')
    logout(lua)
    assert (record(lua).money.gained, record(lua).money.spent, record(lua).money.stop) == (0, 0, 772488)
    assert (zone(lua).gained, zone(lua).spent, zone(lua).kills, zone(lua).xp) == (0, 0, 0, 100)


def test_a_zero_without_a_loading_screen_counts_only_when_it_stays():
    lua = boot(login=False, before=XPGAME)
    lua.execute('MONEY = 500; Fire("PLAYER_ENTERING_WORLD", true, false)')
    wait(lua, 100)
    lua.execute('MONEY = 0; Fire("PLAYER_MONEY"); MONEY = 500')             # gone again at the next look
    wait(lua, 10)
    assert lua.eval("StatTrackerUI.session.spent") == 0
    lua.execute('MONEY = 0; Fire("PLAYER_MONEY")')                         # really paid out: everything
    wait(lua, 10)
    logout(lua)
    assert (record(lua).money.spent, record(lua).money.stop, zone(lua).spent) == (500, 0, 500)


def test_a_statistic_that_drops_is_not_counted_again_when_it_comes_back():
    lua = boot(before=XPGAME)
    set_stats(lua, {107: "100"})
    wait(lua, 100)
    set_stats(lua, {107: "0"})
    wait(lua, 70)
    set_stats(lua, {107: "102"})
    wait(lua, 70)
    logout(lua)
    assert zone(lua).kills == 2


def test_experience_and_money_received_are_also_told_to_the_cell():
    lua = boot(before=XPGAME + "TOLD = {}")
    lua.execute('NS.Moves = { Spot = function(what, amount) if amount > 0 then TOLD[#TOLD + 1] = what .. "=" .. amount end end }')
    wait(lua, 60)
    lua.execute('XP = 500; Fire("PLAYER_XP_UPDATE", "player"); MONEY = 300; Fire("PLAYER_MONEY"); MONEY = 250; Fire("PLAYER_MONEY")')
    assert lua.eval('table.concat(TOLD, " ")') == "xp=300 gold=300"


def test_money_received_while_a_window_is_open_counts_for_no_zone_but_for_the_session():
    lua = boot(before=XPGAME)
    lua.execute('NS.Moves = { Trading = function() return OPEN end }')
    wait(lua, 60)
    lua.execute('OPEN = true; MONEY = 300; Fire("PLAYER_MONEY"); MONEY = 250; Fire("PLAYER_MONEY")')
    lua.execute('OPEN = false; MONEY = 270; Fire("PLAYER_MONEY")')
    wait(lua, 60)
    logout(lua)
    assert (zone(lua).gained, zone(lua).spent) == (20, 50)
    assert (record(lua).money.gained, record(lua).money.spent) == (320, 50)
