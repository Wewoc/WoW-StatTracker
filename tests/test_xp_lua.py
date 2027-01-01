# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
# Runs the experience counting of StatTrackerLive.lua in an embedded Lua (lupa) against the faked WoW API of test_live_lua.py: gains per
# session, level-ups (also several at once), level and experience that arrive one after the other, the maximum level, experience switched off,
# a missing or unusable API, and the rates per hour. Only finite numbers may be saved. This only shows what the code does against a faked
# game. Skipped without lupa (listed in requirements-dev.txt).

import pytest

from store import importer
from test_live_lua import start, window_lines, window_start
from test_sessions_lua import enter, logout, record, reload_ui, start as sessions_start

lupa = pytest.importorskip("lupa")

GAME = r'''
LEVEL, XP, XPMAX = 10, 200, 1000
function UnitLevel() return LEVEL end
function UnitXP() return XP end
function UnitXPMax() return XPMAX end
'''


def begin(before="", locale="enUS"):
    return start(locale, before=GAME + before)


def gain(lua, xp, level=None, xpmax=None, event="PLAYER_XP_UPDATE"):
    """The game's numbers change and the event comes."""
    if level is not None:
        lua.globals().LEVEL = level
    if xpmax is not None:
        lua.globals().XPMAX = xpmax
    lua.globals().XP = xp
    lua.execute(f'Fire("{event}", "player")')


def saved(lua, field):
    return lua.eval(f"StatTrackerUI.session.xp.{field}")


def values(lua):
    return lua.eval("NS.Live.Values()")


def finite(lua):
    return lua.eval("NonFinite(StatTrackerUI)") is False


def test_a_login_takes_the_base_and_gains_count_while_the_window_is_closed():
    lua = begin()
    assert (saved(lua, "gained"), saved(lua, "levels"), saved(lua, "startLevel")) == (0, 0, 10)
    gain(lua, 300)
    gain(lua, 450)
    assert saved(lua, "gained") == 250 and saved(lua, "levels") == pytest.approx(0.25)


def test_a_level_up_counts_the_rest_of_the_old_level_and_the_start_of_the_new_one():
    lua = begin()
    gain(lua, 900)
    gain(lua, 100, level=11, xpmax=2000)
    assert saved(lua, "gained") == 700 + 100 + 100                        # 200 -> 900, the rest 100, then 100
    assert saved(lua, "levels") == pytest.approx(0.8 + 0.05)
    assert values(lua).xp.gained == 900 and finite(lua)


def test_several_levels_at_once_keep_the_levels_and_give_up_the_raw_experience():
    lua = begin()
    gain(lua, 500, level=13, xpmax=2000)
    assert saved(lua, "levels") == pytest.approx(0.8 + 2 + 0.25)
    xp = values(lua).xp
    assert xp.gained is None and xp.levels == pytest.approx(3.05)
    lua.execute("RunTimers(120)")
    rates = values(lua).rates
    assert rates.xp is None and rates.levels > 0


@pytest.mark.parametrize("level, xp, xpmax", [(10, 50, 2000), (10, 50, 1000), (11, 200, 1000)])
def test_numbers_that_do_not_fit_together_are_not_counted_and_the_next_observation_resolves_them(level, xp, xpmax):
    lua = begin()                                                          # new experience with the old level, or the other way round
    gain(lua, xp, level=level, xpmax=xpmax)
    assert (saved(lua, "gained"), saved(lua, "level"), saved(lua, "cur")) == (0, 10, 200)
    gain(lua, 50, level=11, xpmax=2000)
    assert saved(lua, "gained") == 800 + 50 and saved(lua, "levels") == pytest.approx(0.825)


def test_numbers_that_stay_odd_become_the_new_base_without_counting():
    lua = begin()
    gain(lua, 100)                                                         # less experience at the same level
    lua.execute("RunTimers(10)")
    lua.execute('Fire("PLAYER_XP_UPDATE", "player")')
    assert (saved(lua, "cur"), saved(lua, "gained")) == (100, 0)


def test_reaching_the_maximum_level_counts_the_rest_and_hides_the_values():
    lua = begin("function GetMaxPlayerLevel() return 11 end")
    gain(lua, 0, level=11, xpmax=0)
    assert saved(lua, "gained") == 800 and saved(lua, "levels") == pytest.approx(0.8)
    assert values(lua).xp is None and finite(lua)


@pytest.mark.parametrize("before", [
    "function GetMaxPlayerLevel() return 10 end",
    "function IsPlayerAtEffectiveMaxLevel() return true end",
    "function IsXPUserDisabled() return true end",
    "XPMAX = 0",
    "UnitXP = nil",
    "UnitXP = function() error('boom') end",
    "XP = 0/0",
    "function issecretvalue(x) return x == 200 end",
])
def test_without_usable_experience_nothing_is_saved_or_shown(before):
    lua = begin(before)
    lua.execute('Fire("PLAYER_XP_UPDATE", "player"); RunTimers(200)')
    assert lua.eval("StatTrackerUI.session.xp") is None and values(lua).xp is None
    assert values(lua).rates.levels is None and finite(lua)


def test_no_base_is_taken_late_in_a_session():
    lua = begin("XPMAX = 0")
    lua.execute("RunTimers(100)")
    gain(lua, 300, xpmax=1000)
    assert lua.eval("StatTrackerUI.session.xp") is None


def test_the_counting_goes_on_over_a_reload():
    lua = begin()
    gain(lua, 400)
    lua.execute('Fire("PLAYER_ENTERING_WORLD", false, true)')
    gain(lua, 500)
    assert saved(lua, "gained") == 300


def test_the_rates_are_per_hour_of_the_session_with_the_time_to_the_next_level():
    lua = begin()
    gain(lua, 400)
    assert values(lua).rates.xp is None                                    # not before two minutes
    lua.execute("RunTimers(360)")
    rates = values(lua).rates
    assert rates.xp == pytest.approx(2000) and rates.levels == pytest.approx(2.0)
    assert rates.toLevel == pytest.approx(0.6 / 2.0 * 3600)


def test_no_gain_gives_a_rate_of_zero_and_no_time_to_the_next_level():
    lua = begin()
    lua.execute("RunTimers(360)")
    rates = values(lua).rates
    assert rates.xp == 0 and rates.toLevel is None


@pytest.mark.parametrize("locale, lines", [
    ("enUS", ["XP per hour: 2000", "Level % per hour: 200.0 %", "Next level in: 0d 0h 18m"]),
    ("deDE", ["XP pro Stunde: 2000", "Level-% pro Stunde: 200.0 %", "Naechstes Level in: 0d 0h 18m"]),
])
def test_the_chat_status_shows_the_experience_rates(locale, lines):
    lua = begin(locale=locale)
    gain(lua, 400)
    lua.execute("RunTimers(360); NS.Live.PrintStatus()")
    chat = "\n".join(str(line) for line in lua.globals().CHAT.values())
    for line in lines:
        assert line in chat


def rows(lua):
    return [(str(line.label), str(line.value)) for line in window_lines(lua) if "XP" in str(line.label) or "level" in str(line.label).lower()]


def test_the_window_shows_the_three_experience_rows_after_two_minutes():
    lua = window_start(before=GAME)
    assert rows(lua) == [("XP per hour", "after 2 min")]
    gain(lua, 400)
    lua.execute("RunTimers(360)")
    assert rows(lua) == [("XP per hour", "2000"), ("Level % per hour", "200.0 %"), ("Next level in", "0d 0h 18m")]
    assert lua.eval('NS.Live.SetRowShown("xp", false)') is True and rows(lua) == []


def test_the_window_has_no_experience_row_at_the_maximum_level():
    lua = window_start(before=GAME + "function GetMaxPlayerLevel() return 10 end")
    lua.execute("RunTimers(360)")
    assert rows(lua) == []


# ---------------------------------------------------------------- the record of the session (StatTrackerSessions.lua)
def played(before="", seconds=300):
    lua = sessions_start(before=GAME + before)
    gain(lua, 400)
    lua.execute(f"RunTimers({seconds})")
    return lua


def test_the_record_of_the_session_carries_the_experience_and_the_app_reads_the_record():
    lua = played()
    gain(lua, 100, level=11, xpmax=2000)
    logout(lua)
    xp = record(lua).xp
    assert (xp.gained, xp.startLevel, xp.stopLevel) == (900, 10, 11) and xp.levels == pytest.approx(0.85)
    assert lua.eval("NonFinite(StatTrackerSessions)") is False
    session, parts = importer.read_session({"key": "Alice-Realm", "start": 1000, "stop": 1300, "xp": {"gained": 900, "levels": 0.85}})
    assert parts == 0 and session is not None                              # an unknown field for this version of the app


def test_the_record_keeps_the_experience_over_a_reload():
    lua = played()
    reload_ui(lua)
    gain(lua, 500)
    logout(lua)
    assert record(lua).xp.gained == 300


def test_skipped_levels_leave_the_raw_experience_out_of_the_record():
    lua = played()
    gain(lua, 500, level=13, xpmax=2000)
    logout(lua)
    assert record(lua).xp.gained is None and record(lua).xp.stopLevel == 13


def test_a_short_session_is_written_when_experience_was_won():
    lua = played(seconds=10)
    logout(lua)
    assert record(lua).xp.gained == 200
    lua = sessions_start(before=GAME)
    lua.execute("RunTimers(10)")
    logout(lua)
    assert lua.eval("#StatTrackerSessions.sessions") == 0


def test_the_record_has_no_experience_at_the_maximum_level():
    lua = played("function GetMaxPlayerLevel() return 10 end")
    logout(lua)
    assert record(lua).xp is None


@pytest.mark.parametrize("locale, text", [("enUS", "under 1 min"), ("deDE", "unter 1 min")])
def test_less_than_a_minute_to_the_next_level_is_said_in_words(locale, text):
    lua = window_start(locale, before=GAME)
    gain(lua, 990)
    lua.execute("RunTimers(360); NS.Live.PrintStatus()")
    assert text in [str(line.value) for line in window_lines(lua)]
    assert text in "\n".join(str(line) for line in lua.globals().CHAT.values())
