# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
# Runs the session record of the addon (StatTrackerSessions.lua) in an embedded Lua (lupa) against the faked WoW API of
# test_live_lua.py (with a virtual clock): one record per session (key and start of StatTrackerUI.session), the game is read while it
# runs (20 s after the login, every minute, after money/kill/quest events) and NEVER at the logout (seen in the game: GetMoney answers 0
# there), a /reload goes on with the same record, nothing under 60 seconds, a ring of 200, the AFK seconds, a missing value is missing
# (never 0), only finite numbers are saved, the scan data and the live data are never written, and any error stays inside the handler.
# This only shows what the code does against a faked game. Skipped without lupa (listed in requirements-dev.txt).
# Note: lupa embeds Lua 5.4, WoW runs 5.1 - the addon only uses constructs common to both.

import re

import pytest

from test_live_lua import ADDON_DIR, FAKE_WOW, LIVE, coin, load, set_stats

lupa = pytest.importorskip("lupa")

SESSIONS = ADDON_DIR / "StatTrackerSessions.lua"

AFK_BOOL = "AFK = false\nfunction UnitIsAFK() return AFK end"
AFK_NUMBER = "AFK = false\nfunction UnitIsAFK() if AFK then return 1 end return nil end"     # the old clients answer 1 or nil

# the game as it is at the logout: the character is taken apart, GetMoney answers 0 (seen in the game), the statistics answer nothing
LOGOUT_GAME = "GetMoney = function() return 0 end; GetStatistic = function() return nil end"
# counts the calls of the functions that read the game
COUNT_CALLS = ("CALLS = 0\nlocal money, stat, played = GetMoney, GetStatistic, RequestTimePlayed\n"
               "GetMoney = function(...) CALLS = CALLS + 1 return money(...) end\n"
               "GetStatistic = function(...) CALLS = CALLS + 1 return stat(...) end\n"
               "RequestTimePlayed = function(...) CALLS = CALLS + 1 return played(...) end")


# counts the readings of the session file (it reads the game only through ns.Live.Values; the live file's own timers read too)
COUNT_VALUES = ("READINGS = 0\nlocal values = NS.Live.Values\n"
                "NS.Live.Values = function(...) READINGS = READINGS + 1 return values(...) end")


def boot(lua, files=(LIVE, SESSIONS)):
    """What the start of the game (or a /reload) does: new Lua state of the addon, the saved variables stay."""
    lua.execute("FRAMES = {}; TIMERS = {}; CHAT = {}; NS = {}")
    for path in files:
        load(lua, path)("StatTracker", lua.globals().NS)
    lua.execute('Fire("ADDON_LOADED", "StatTracker")')


def start(before="", login=True, files=(LIVE, SESSIONS), afk=AFK_BOOL):
    lua = lupa.LuaRuntime(unpack_returned_tuples=True)
    lua.execute('LOCALE = "enUS"')
    lua.execute(FAKE_WOW)
    if afk:
        lua.execute(afk)
    if before:
        lua.execute(before)
    boot(lua, files)
    if login:
        enter(lua, initial=True)
    return lua


def enter(lua, initial):
    lua.execute('Fire("PLAYER_ENTERING_WORLD", true, false)' if initial else 'Fire("PLAYER_ENTERING_WORLD", false, true)')


def logout(lua):
    lua.execute('Fire("PLAYER_LOGOUT")')


def reload_ui(lua, files=(LIVE, SESSIONS)):
    logout(lua)
    boot(lua, files)
    enter(lua, initial=False)


def wait(lua, seconds):
    lua.execute(f"RunTimers({seconds})")


def idle(lua, seconds):
    """Time that passes without the addon running (the game is closed)."""
    lua.execute(f"NOW = NOW + {seconds}")


def set_afk(lua, on, unit="player"):
    lua.execute(f"AFK = {'true' if on else 'false'}")
    lua.execute(f'Fire("PLAYER_FLAGS_CHANGED", "{unit}")')


def count(lua):
    return lua.eval("#StatTrackerSessions.sessions")


def record(lua, index=1):
    return lua.eval(f"StatTrackerSessions.sessions[{index}]")


def player_session(lua, seconds=300):
    """One whole session: a login, `seconds` later the logout."""
    wait(lua, seconds)
    logout(lua)


# ---------------------------------------------------------------- the record
def test_a_session_writes_one_record_with_start_and_end_values():
    lua = start(login=False)
    set_stats(lua, {107: "100", 1487: "50", 60: "4", 98: "12", 328: coin(silver=21, copper=66)})
    lua.globals().MONEY = 5000
    enter(lua, initial=True)
    wait(lua, 100)
    lua.execute('Fire("TIME_PLAYED_MSG", 3600, 60)')                  # the answer of the game at 1100
    set_stats(lua, {107: "130", 328: coin(silver=30)})
    lua.globals().MONEY = 7000
    wait(lua, 200)                                                    # readings at 1102 (the events), 1140, 1200, 1260
    lua.execute(LOGOUT_GAME)
    logout(lua)                                                       # at 1300
    assert count(lua) == 1
    r = record(lua)
    assert r.key == "Alice-Realm" and r.start == 1000 and r.stop == 1300
    assert r.sampled == 1260                                          # the values are those of the last reading
    assert r.afk == 0
    assert r.playedTotal == 3760 and r.playedEstimate is True        # the answer plus the 160 seconds between it and the reading
    assert r.money.start == 5000 and r.money.stop == 7000
    assert (r.stats[107].start, r.stats[107].stop) == (100, 130)
    assert (r.stats[1487].start, r.stats[1487].stop) == (50, 50)
    assert (r.stats[60].start, r.stats[60].stop) == (4, 4) and (r.stats[98].start, r.stats[98].stop) == (12, 12)
    assert (r.stats[328].start, r.stats[328].stop) == (2166, 3000)
    assert lua.eval("StatTrackerSessions.version") == 1


def test_the_file_creates_its_saved_variable_and_a_session_shorter_than_a_minute_writes_no_record():
    lua = start()
    assert lua.eval("StatTrackerSessions.version") == 1 and count(lua) == 0
    player_session(lua, 59)
    assert count(lua) == 0
    lua = start()
    player_session(lua, 60)
    assert count(lua) == 1


def test_nothing_is_read_from_the_game_at_the_logout():
    lua = start(login=False)
    set_stats(lua, {107: "100"})
    lua.globals().MONEY = 5000
    enter(lua, initial=True)
    wait(lua, 100)
    set_stats(lua, {107: "130"})
    lua.globals().MONEY = 7000
    wait(lua, 100)                                                    # readings until 1180
    lua.execute(COUNT_CALLS)
    lua.execute(LOGOUT_GAME)                                          # what the game answers at the logout: money 0, no statistics
    logout(lua)
    assert lua.globals().CALLS == 0                                   # no GetMoney, no GetStatistic, no RequestTimePlayed
    r = record(lua)
    assert r.money.stop == 7000 and r.stats[107].stop == 130          # the last readings stay, not the 0 of the logout
    assert r.stop == 1200 and r.sampled == 1200


def test_the_readings_come_20_seconds_after_the_login_and_then_every_minute():
    lua = start()
    wait(lua, 79)                                                     # readings at 1020 (no record yet, a minute is not over) and 1080 not yet
    assert count(lua) == 0
    wait(lua, 2)
    assert count(lua) == 1 and record(lua).sampled == 1080
    wait(lua, 60)
    assert record(lua).sampled == 1140


def test_a_zone_change_does_not_start_a_second_timer():
    lua = start()
    for _ in range(3):
        enter(lua, initial=False)                                     # every loading screen sends the event again
    lua.execute(COUNT_VALUES)
    wait(lua, 21)                                                     # one reading at 1020
    assert lua.globals().READINGS == 1
    wait(lua, 60)                                                     # and one more at 1080
    assert lua.globals().READINGS == 2


@pytest.mark.parametrize("event", ["PLAYER_MONEY", "PARTY_KILL", "QUEST_TURNED_IN"])
def test_each_of_the_events_alone_triggers_a_reading_two_seconds_later(event):
    lua = start()
    wait(lua, 100)
    lua.execute(COUNT_VALUES)
    lua.execute(f'Fire("{event}")')
    wait(lua, 1)
    assert lua.globals().READINGS == 0
    wait(lua, 2)
    assert lua.globals().READINGS == 1 and record(lua).sampled == 1102


def test_money_a_kill_and_a_quest_trigger_a_reading_two_seconds_later_and_several_events_make_one():
    lua = start()
    wait(lua, 100)                                                    # the record exists, last reading at 1080
    for event in ("PLAYER_MONEY", "PARTY_KILL", "QUEST_TURNED_IN"):
        lua.globals().MONEY = lua.globals().MONEY + 100
        lua.execute(f'Fire("{event}")')
    lua.execute(COUNT_VALUES)
    wait(lua, 1)
    assert record(lua).sampled == 1080                                # not yet
    wait(lua, 2)
    assert record(lua).sampled == 1102 and record(lua).money.stop == 300
    assert lua.globals().READINGS == 1                                # the three events made one reading
    wait(lua, 10)                                                     # nothing more is waiting
    assert record(lua).sampled == 1102


def test_a_client_without_timers_reads_at_the_events():
    lua = start(login=False, before="C_Timer = nil")
    lua.globals().MONEY = 5000
    enter(lua, initial=True)
    idle(lua, 100)
    lua.globals().MONEY = 6500
    lua.execute('Fire("PLAYER_MONEY")')                               # no timer to wait with: the reading is made at once
    logout(lua)
    assert count(lua) == 1 and record(lua).money.start == 5000 and record(lua).money.stop == 6500 and record(lua).sampled == 1100


def test_a_reload_goes_on_with_the_same_record_and_the_end_grows():
    lua = start()
    wait(lua, 120)
    reload_ui(lua)                                                    # the logout of the reload writes the open session
    assert count(lua) == 1 and record(lua).stop == 1120
    wait(lua, 120)
    logout(lua)
    assert count(lua) == 1
    r = record(lua)
    assert r.start == 1000 and r.stop == 1240


def test_after_a_reload_the_values_of_the_record_stay_until_the_next_reading_even_if_the_game_answers_nothing():
    lua = start(login=False)
    set_stats(lua, {107: "100"})
    lua.globals().MONEY = 5000
    enter(lua, initial=True)
    wait(lua, 100)
    lua.execute('Fire("TIME_PLAYED_MSG", 3600, 60)')                  # the answer of the game at 1100
    set_stats(lua, {107: "130"})
    lua.globals().MONEY = 7000
    wait(lua, 100)
    lua.execute(LOGOUT_GAME)
    reload_ui(lua)                                                    # the logout of the reload: nothing is read, the game answers 0
    logout(lua)                                                       # and at once the logout again, before any new reading
    r = record(lua)
    assert count(lua) == 1 and r.money.start == 5000 and r.money.stop == 7000
    assert (r.stats[107].start, r.stats[107].stop) == (100, 130) and r.sampled == 1200
    assert r.playedTotal == 3700 and r.playedEstimate is True        # the played time of that reading stays too


def test_a_reload_before_the_minute_writes_nothing_and_the_logout_after_it_does():
    lua = start()
    wait(lua, 30)
    reload_ui(lua)
    assert count(lua) == 0
    wait(lua, 270)
    logout(lua)
    assert count(lua) == 1 and (record(lua).start, record(lua).stop) == (1000, 1300)


def test_a_new_login_is_a_new_record_and_the_old_one_stays():
    lua = start()
    player_session(lua, 300)
    idle(lua, 500)                                                    # the character selection screen: not part of any session
    boot(lua)
    enter(lua, initial=True)
    player_session(lua, 100)
    assert count(lua) == 2
    assert (record(lua, 1).start, record(lua, 1).stop) == (1000, 1300)
    assert (record(lua, 2).start, record(lua, 2).stop) == (1800, 1900)


def test_a_clock_that_went_back_leaves_an_existing_record_as_it_was():
    lua = start()
    wait(lua, 200)                                                    # the record exists, last reading at 1200
    lua.execute("NOW = 500")                                          # the end would lie before the start
    logout(lua)
    assert count(lua) == 1 and record(lua).stop == 1200
    lua = start()
    wait(lua, 30)                                                     # no record yet: none is made
    lua.execute("NOW = 500")
    logout(lua)
    assert count(lua) == 0


def test_the_session_of_another_character_is_not_written_for_the_one_logged_in():
    lua = start(login=False, before='StatTrackerUI = { version = 1, settings = {}, session = { key = "Bob-Realm", start = 100, stats = {} } }')
    wait(lua, 300)
    logout(lua)                                                       # no login happened: the saved session belongs to another character
    assert count(lua) == 0


def test_the_ring_keeps_the_last_1000_sessions():
    lua = start(before=('StatTrackerSessions = { version = 1, sessions = {} }\n'
                        'for i = 1, 1000 do StatTrackerSessions.sessions[i] = { key = "Old-Realm", start = i, stop = i + 100 } end'))
    assert count(lua) == 1000
    player_session(lua, 100)
    assert count(lua) == 1000
    assert record(lua, 1).start == 2 and record(lua, 1000).key == "Alice-Realm"
    assert lua.eval("StatTrackerSessions.totals") is None                  # a record without zones adds nothing


# ---------------------------------------------------------------- the totals of the zones of dropped sessions
def full_list(*first, before=""):
    """A saved list of 1000 records; `first` are Lua records put in front of them (so that many are dropped at the load)."""
    lua = ('StatTrackerSessions = { version = 1, sessions = {} }\n'
           'for i = 1, 1000 do StatTrackerSessions.sessions[i] = { key = "Old-Realm", start = 5000 + i, stop = 5100 + i } end\n')
    for index, text in enumerate(first, 1):
        lua += f"table.insert(StatTrackerSessions.sessions, {index}, {text})\n"
    return start(login=False, before=lua + before)


def totals(lua, key, zone):
    return lua.eval(f'StatTrackerSessions.totals["{key}"].zones["{zone}"]')


def test_the_zones_of_dropped_sessions_are_added_up_per_character():
    lua = full_list(
        '{ key = "A-R", start = 100, stop = 200, zones = { m1 = { time = 60, afk = 5, gather = { herb = { nodes = 2, items = { [7] = 3 } } } } } }',
        '{ key = "B-R", start = 150, stop = 250, zones = { m1 = { time = 11, afk = 0 } } }',
        '{ key = "A-R", start = 300, stop = 400, zones = { m1 = { time = 40, afk = 1, gather = { herb = { nodes = 1, items = { [7] = 2, [8] = 4 } },'
        ' mine = { nodes = 1, items = { [9] = 1 } } } }, taxi = { time = 9, afk = 0 } } }')
    assert count(lua) == 1000
    a = totals(lua, "A-R", "m1")
    assert (a.time, a.afk, a.gather.herb.nodes, a.gather.mine.nodes) == (100, 6, 3, 1)
    assert dict(a.gather.herb["items"].items()) == {7: 5, 8: 4} and dict(a.gather.mine["items"].items()) == {9: 1}
    assert totals(lua, "A-R", "taxi").time == 9 and totals(lua, "A-R", "taxi").gather is None
    assert totals(lua, "B-R", "m1").time == 11
    assert lua.eval('StatTrackerSessions.totals["A-R"].since') == 100 and lua.eval('StatTrackerSessions.totals["Old-Realm"]') is None
    assert lua.eval("NonFinite(StatTrackerSessions)") is False


@pytest.mark.parametrize("pair", [("{ time = 60 }", "{ time = 40, afk = 1 }"), ("{ time = 60, afk = 5 }", "{ time = 40 }")])
def test_the_afk_total_is_missing_when_one_session_did_not_know_it(pair):
    lua = full_list(*[f'{{ key = "A-R", start = {n}, stop = {n + 1}, zones = {{ m1 = {zone} }} }}' for n, zone in enumerate(pair, 1)])
    assert (totals(lua, "A-R", "m1").time, totals(lua, "A-R", "m1").afk) == (100, None)


def test_totals_that_are_there_go_on_and_damaged_ones_are_replaced():
    record_text = '{ key = "A-R", start = 900, stop = 950, zones = { m1 = { time = 10, afk = 0 }, bad = 5, m2 = { afk = 1 } } }'
    lua = full_list(record_text, before='StatTrackerSessions.totals = { ["A-R"] = { since = 50, zones = { m1 = { time = 90, afk = 2 } } } }')
    assert (totals(lua, "A-R", "m1").time, totals(lua, "A-R", "m1").afk) == (100, 2)
    assert lua.eval('StatTrackerSessions.totals["A-R"].since') == 50
    assert totals(lua, "A-R", "bad") is None and totals(lua, "A-R", "m2") is None
    for damaged in ('"text"', '{ ["A-R"] = 5 }', '{ ["A-R"] = { zones = "text" } }'):
        lua = full_list(record_text, before=f"StatTrackerSessions.totals = {damaged}")
        assert (count(lua), totals(lua, "A-R", "m1").time) == (1000, 10)


def test_a_record_that_cannot_be_added_stays_in_the_list():
    lua = full_list('{ key = "A-R", start = 900, stop = 950, zones = { m1 = { time = 10, gather = { herb = { items = {} } } } } }',
                    before='local real = math.min\n'
                           'StatTrackerSessions.totals = { ["A-R"] = { since = 1, zones = {} } }\n'
                           'math.min = function() error("boom") end')
    assert count(lua) == 1001 and record(lua, 1).key == "A-R"
    assert lua.eval('next(StatTrackerSessions.totals["A-R"].zones)') is None          # nothing half added


def test_a_new_record_pushes_the_oldest_into_the_totals():
    lua = start(before=('StatTrackerSessions = { version = 1, sessions = {} }\n'
                        'for i = 1, 1000 do StatTrackerSessions.sessions[i] = { key = "Old-Realm", start = i, stop = i + 100,'
                        ' zones = { m1 = { time = 100, afk = 0 } } } end'))
    assert lua.eval("StatTrackerSessions.totals") is None
    player_session(lua, 100)
    assert count(lua) == 1000 and totals(lua, "Old-Realm", "m1").time == 100
    assert lua.eval('StatTrackerSessions.totals["Old-Realm"].since') == 1


def test_records_that_cannot_be_used_are_dropped_when_the_file_loads():
    lua = start(login=False, before=('StatTrackerSessions = { version = 1, sessions = { { key = "A-B", start = 1, stop = 2 }, 5, "x", '
                                      '{ key = "C-D", start = 1, stop = 0/0 }, { key = 7, start = 1, stop = 2 }, '
                                      '{ key = "E-F", start = 5, stop = 3 }, { key = "G-H", start = 1, stop = 2, afk = math.huge } } }'))
    assert count(lua) == 1 and record(lua).key == "A-B"
    assert lua.eval("NonFinite(StatTrackerSessions)") is False
    lua = start(login=False, before='StatTrackerSessions = { version = 1, sessions = "text" }')
    assert count(lua) == 0


# ---------------------------------------------------------------- values that are not known
def test_a_value_that_is_not_known_is_missing_from_the_record_never_zero():
    lua = start(before="GetMoney = nil")                              # no statistics (they are all nil), no money, no answer about the played time
    player_session(lua, 300)
    r = record(lua)
    assert r.money is None and r.playedTotal is None and r.playedEstimate is None
    assert lua.eval("next(StatTrackerSessions.sessions[1].stats)") is None


def test_a_logout_before_any_reading_leaves_the_stop_values_out_instead_of_asking_the_game():
    lua = start(login=False, before="C_Timer = nil")                  # no timer, no event: no reading at all
    set_stats(lua, {107: "100"})
    lua.globals().MONEY = 5000
    enter(lua, initial=True)
    idle(lua, 300)
    logout(lua)
    r = record(lua)
    assert r.money.start == 5000 and r.money.stop is None and r.stats[107].start == 100 and r.stats[107].stop is None
    assert r.sampled is None and r.playedTotal is None


def test_a_statistic_that_shows_up_after_the_start_has_no_start_value():
    lua = start()
    wait(lua, 100)                                                    # past the window in which the live file fills start values
    set_stats(lua, {107: "50"})
    wait(lua, 60)                                                     # the next reading
    logout(lua)
    assert record(lua).stats[107].start is None and record(lua).stats[107].stop == 50


def test_the_record_does_not_take_a_start_value_the_live_file_fills_during_a_reading():
    lua = start()
    wait(lua, 70)
    set_stats(lua, {107: "50"})
    wait(lua, 15)                                                     # the reading at 1080 (a young session): ns.Live.Values() fills the missing start value ...
    assert lua.eval("StatTrackerUI.session.stats[107]") == 50
    logout(lua)
    assert record(lua).stats[107].start is None and record(lua).stats[107].stop == 50      # ... the record keeps what was known before


def test_a_start_value_that_the_record_has_stays_the_first_one():
    lua = start(login=False)
    set_stats(lua, {107: "100"})
    enter(lua, initial=True)
    wait(lua, 100)
    lua.execute("StatTrackerUI.session.stats[107] = 5")               # the session of the live file changes its start value: the record does not follow
    set_stats(lua, {107: "130"})
    wait(lua, 60)
    assert (record(lua).stats[107].start, record(lua).stats[107].stop) == (100, 130)


@pytest.mark.parametrize("bad", ["math.huge", "-math.huge", "0/0"])
def test_only_finite_numbers_are_saved(bad):
    lua = start(login=False, before=f"GetMoney = function() return {bad} end")
    set_stats(lua, {107: "1e999", 1487: "99"})
    enter(lua, initial=True)
    wait(lua, 100)
    set_stats(lua, {1487: "120"})
    wait(lua, 60)
    logout(lua)
    r = record(lua)
    assert r.money is None and r.stats[107] is None
    assert (r.stats[1487].start, r.stats[1487].stop) == (99, 120)
    assert lua.eval("NonFinite(StatTrackerSessions)") is False


# ---------------------------------------------------------------- AFK
@pytest.mark.parametrize("api", [AFK_BOOL, AFK_NUMBER])
@pytest.mark.parametrize("files", [(LIVE, SESSIONS), (SESSIONS, LIVE)], ids=["live-first", "sessions-first"])
def test_the_afk_seconds_are_added_over_several_changes_and_a_running_one_ends_at_the_logout(api, files):
    lua = start(files=files, afk=api)
    wait(lua, 100)
    set_afk(lua, True)
    wait(lua, 200)
    set_afk(lua, False)
    wait(lua, 50)
    set_afk(lua, True)
    wait(lua, 30)
    logout(lua)                                                       # 200 + the 30 seconds that were still running
    assert record(lua).afk == 230 and record(lua).stop - record(lua).start == 380


@pytest.mark.parametrize("files", [(LIVE, SESSIONS), (SESSIONS, LIVE)], ids=["live-first", "sessions-first"])
def test_the_afk_seconds_go_on_over_a_reload(files):
    lua = start(files=files)
    wait(lua, 100)
    set_afk(lua, True)
    wait(lua, 100)
    reload_ui(lua, files)                                             # still flagged: the counting goes on
    assert record(lua).afk == 100
    wait(lua, 100)
    logout(lua)
    assert count(lua) == 1 and record(lua).afk == 200


def test_the_flag_of_another_unit_is_not_counted_and_a_flag_event_before_the_login_is_harmless():
    lua = start(login=False)
    set_afk(lua, True)                                                # before any session exists
    set_afk(lua, False)
    enter(lua, initial=True)
    set_afk(lua, True, unit="party1")
    wait(lua, 100)
    logout(lua)
    assert record(lua).afk == 0


@pytest.mark.parametrize("before", [
    "UnitIsAFK = nil",                                                # the client has no such function
    ("local make = CreateFrame\nCreateFrame = function(...)\n    local f = make(...)\n    local register = f.RegisterEvent\n"
     "    function f:RegisterEvent(e) if e == 'PLAYER_FLAGS_CHANGED' then error('unknown event') end register(self, e) end\n    return f\nend"),
])
def test_without_the_afk_flag_the_record_has_no_afk_value_never_zero(before):
    lua = start(before=before, afk=AFK_BOOL if "UnitIsAFK = nil" not in before else "")
    player_session(lua, 300)
    assert count(lua) == 1 and record(lua).afk is None


# ---------------------------------------------------------------- other data
def test_a_file_of_a_newer_addon_is_left_alone():
    lua = start(before='StatTrackerSessions = { version = 99, sessions = { { key = "X-Y", start = 1, stop = 2 } } }')
    before = lua.eval("Serialize(StatTrackerSessions)")
    player_session(lua, 300)
    assert lua.eval("Serialize(StatTrackerSessions)") == before


def test_a_live_file_of_a_newer_addon_means_no_record_and_it_is_not_written_either():
    lua = start(before='StatTrackerUI = { version = 99, session = { key = "Alice-Realm", start = 5 } }')
    before = lua.eval("Serialize(StatTrackerUI)")
    player_session(lua, 300)
    assert count(lua) == 0 and lua.eval("Serialize(StatTrackerUI)") == before


def test_the_session_file_never_writes_the_scan_data_or_the_live_data():
    lua = start(before='StatTrackerDB = { version = 5, chars = { ["A-B"] = { scannedAt = "x", stats = { [1] = "5" } } } }')
    db = lua.eval("Serialize(StatTrackerDB)")
    set_stats(lua, {107: "100"})
    wait(lua, 100)
    set_afk(lua, True)
    wait(lua, 100)
    ui = lua.eval("Serialize(StatTrackerUI)")
    logout(lua)                                                       # the logout is the moment the file writes
    assert count(lua) == 1
    assert lua.eval("Serialize(StatTrackerDB)") == db and lua.eval("Serialize(StatTrackerUI)") == ui


def test_the_session_file_does_not_mention_the_scan_data_and_assigns_nothing_to_the_live_data():
    code = "\n".join(line for line in SESSIONS.read_text(encoding="utf-8").splitlines() if not line.lstrip().startswith("--"))
    assert "StatTrackerDB" not in code
    assert not re.search(r"StatTrackerUI\s*=[^=]", code) and not re.search(r"StatTrackerUI[\.\[][^\n]*[^=~<>]=[^=]", code)
    assert "RequestTimePlayed" not in code and "GetStatisticsCategoryList" not in code        # no scan, no enumeration
    assert "GetMoney" not in code and "GetStatistic" not in code                              # the game is only read through ns.Live.Values


# ---------------------------------------------------------------- a client without parts of the API, and errors
def test_an_error_while_reading_stops_nothing_and_leaves_no_half_record():
    lua = start()
    lua.execute('NS.Live.Values = function() error("boom") end')
    lua.execute('Fire("PLAYER_MONEY")')                               # the reading after an event ...
    wait(lua, 100)                                                    # ... and the regular ones run in pcall: nothing is raised here
    logout(lua)
    assert count(lua) == 1 and record(lua).sampled is None             # a record with the start values only, no made-up stop values
    assert lua.eval("NonFinite(StatTrackerSessions)") is False


def test_an_error_in_the_flag_handler_or_the_enter_handler_stops_nothing():
    lua = start()
    lua.execute('NS.Live.CharKey = function() error("boom") end')
    set_afk(lua, True)                                                # PLAYER_FLAGS_CHANGED: runs in pcall
    enter(lua, initial=False)                                         # PLAYER_ENTERING_WORLD: runs in pcall
    wait(lua, 100)                                                    # the readings too
    logout(lua)
    assert count(lua) == 0


def test_without_the_live_file_or_without_a_name_there_is_no_record_and_no_error():
    lua = start(files=(SESSIONS,))
    player_session(lua, 300)
    assert count(lua) == 0
    lua = start(before="UnitName = nil")
    player_session(lua, 300)
    assert count(lua) == 0


def test_a_client_without_frames_loads_the_file_without_an_error():
    lua = lupa.LuaRuntime(unpack_returned_tuples=True)
    lua.execute('LOCALE = "enUS"')
    lua.execute(FAKE_WOW)
    lua.execute("CreateFrame = nil; NS = {}")
    load(lua, SESSIONS)("StatTracker", lua.globals().NS)
    assert lua.eval("NS.Sessions.Sample()") is False and lua.eval("NS.Sessions.Finish()") is False and lua.eval("#NS.Sessions.List()") == 0


def test_the_list_function_gives_the_records():
    lua = start()
    player_session(lua, 100)
    assert lua.eval("#NS.Sessions.List()") == 1 and lua.eval("NS.Sessions.List()[1].key") == "Alice-Realm"


# ---------------------------------------------------------------- since when a character is tracked
LEVEL = "LEVEL = 32\nfunction UnitLevel() return LEVEL end\n"


def first(lua, key="Alice-Realm"):
    entry = lua.eval(f"StatTrackerSessions.first and StatTrackerSessions.first['{key}']")
    return None if entry is None else (entry.at, entry.level)


def test_a_new_character_gets_the_start_and_the_level_once():
    lua = start(before=LEVEL)
    wait(lua, 100)
    at, level = first(lua)
    assert level == 32 and at == record(lua).start
    lua.execute("LEVEL = 40")
    wait(lua, 600)
    reload_ui(lua)
    idle(lua, 100000)
    wait(lua, 100)
    assert first(lua) == (at, 32)
    assert lua.eval("NS.Sessions.First('Alice-Realm').level") == 32 and lua.eval("NS.Sessions.First('Bob-Realm')") is None


def test_a_character_with_older_sessions_gets_the_oldest_of_them_and_no_level():
    old = ('StatTrackerSessions = { version = 1, sessions = { { key = "Alice-Realm", start = 500, stop = 600 }, '
           '{ key = "Alice-Realm", start = 900, stop = 950 }, { key = "Bob-Realm", start = 100, stop = 200 } } }\n')
    lua = start(before=LEVEL + old)
    wait(lua, 100)
    assert first(lua) == (500, None)


def test_the_totals_of_dropped_sessions_count_as_older():
    old = 'StatTrackerSessions = { version = 1, sessions = {}, totals = { ["Alice-Realm"] = { since = 70, zones = {} } } }\n'
    lua = start(before=LEVEL + old)
    wait(lua, 100)
    assert first(lua) == (70, None)


def test_a_client_without_a_level_keeps_the_day_only():
    lua = start(before="function UnitLevel() return nil end\n")
    wait(lua, 100)
    at, level = first(lua)
    assert level is None and at == record(lua).start


# ---------------------------------------------------------------- the warband bank
BANK = "BANK = 0\nEnum = { BankType = { Account = 2 } }\nC_Bank = { FetchDepositedMoney = function(kind) if kind == 2 then return BANK end end }"


def test_the_record_keeps_the_last_known_gold_of_the_warband_bank():
    lua = start(before=BANK, login=False)
    lua.globals().BANK = 123456
    enter(lua, initial=True)
    wait(lua, 100)
    assert record(lua).warband == 123456
    lua.globals().BANK = 0                                             # what the game may answer when it does not know: the last value stays
    wait(lua, 100)
    logout(lua)
    assert record(lua).warband == 123456


def test_an_emptied_warband_bank_is_recorded_as_zero():
    lua = start(before=BANK, login=False)
    lua.globals().BANK = 5000
    enter(lua, initial=True)
    wait(lua, 100)
    lua.globals().BANK = 0
    lua.execute('Fire("ACCOUNT_MONEY")')
    wait(lua, 300)                                                     # later readings still say 0
    logout(lua)
    assert record(lua).warband == 0


@pytest.mark.parametrize("before", ["", BANK, "C_Bank = { FetchDepositedMoney = function() error('no') end }"])
def test_without_a_known_warband_bank_the_record_has_none(before):
    lua = start(before=before, login=False)
    enter(lua, initial=True)
    wait(lua, 100)
    logout(lua)
    assert count(lua) == 1 and record(lua).warband is None


def test_the_record_keeps_how_far_the_character_is_into_the_level():
    lua = start(login=False)
    enter(lua, initial=True)
    wait(lua, 100)
    lua.execute("StatTrackerUI.session.xp = { gained = 100, levels = 0.2, startLevel = 10, level = 10, cur = 250, max = 1000 }")
    logout(lua)
    assert record(lua).xp.progress == 0.25
