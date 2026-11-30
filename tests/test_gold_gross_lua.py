# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
# Runs the gross gold of the session (Addon 0.3.1) in an embedded Lua (lupa) against the faked WoW API of test_live_lua.py: every money event
# and every reading compares the money with the last observation (a rise is "gained", a fall is "spent", both in copper), the counters live
# in StatTrackerUI.session of StatTrackerLive.lua (they survive a /reload, they count with the window closed), gained - spent = last
# money - start money, no start value means no counting (never a made-up 0), only finite numbers are saved, the record of
# StatTrackerSessions.lua carries the counters, a short session in which gold changed is written, and the window and the chat show the two
# amounts. This only shows what the code does against a faked game. Skipped without lupa (listed in requirements-dev.txt).

import pytest

from test_live_lua import coin, do_login, set_stats, start as live_start, window_lines, window_start
from test_sessions_lua import (LIVE, SESSIONS, COUNT_CALLS, LOGOUT_GAME, boot, count, enter, logout, player_session, record, reload_ui,
                               start as sessions_start, wait)

lupa = pytest.importorskip("lupa")


def begin(money=5000, before="", files=(LIVE, SESSIONS)):
    """A login with `money` copper (the start value of the session)."""
    lua = sessions_start(login=False, before=before, files=files)
    lua.globals().MONEY = money
    enter(lua, initial=True)
    return lua


def pay(lua, money):
    """The money of the character becomes `money` and the game sends the event."""
    lua.globals().MONEY = money
    lua.execute('Fire("PLAYER_MONEY")')


def ui(lua, field):
    return lua.eval(f"StatTrackerUI.session.{field}")


# ---------------------------------------------------------------- counting in the live file
def test_every_money_event_counts_a_rise_as_gained_and_a_fall_as_spent_while_the_window_is_closed():
    lua = begin(5000)
    pay(lua, 5300)
    pay(lua, 5100)
    pay(lua, 5100)                                                    # an event without a change counts nothing
    pay(lua, 4000)
    assert (ui(lua, "gained"), ui(lua, "spent")) == (300, 1300)
    assert ui(lua, "money") == 5000 and ui(lua, "moneyLast") == 4000
    assert ui(lua, "gained") - ui(lua, "spent") == ui(lua, "moneyLast") - ui(lua, "money")
    assert lua.eval("NS.Live.last") is None                           # nobody showed the data: no poll, only the event counted


def test_gross_means_that_money_in_and_out_do_not_cancel_each_other():
    lua = begin(5000)
    pay(lua, 5500)
    pay(lua, 5000)
    assert (ui(lua, "gained"), ui(lua, "spent")) == (500, 500)        # the net is 0, the gross is not
    assert lua.eval("NS.Live.Values().gold.delta") == 0


def test_several_changes_inside_one_event_are_one_difference():
    lua = begin(5000)
    lua.globals().MONEY = 5200
    lua.globals().MONEY = 4900                                        # two changes before the game's event is handled
    lua.execute('Fire("PLAYER_MONEY")')
    assert (ui(lua, "gained"), ui(lua, "spent")) == (0, 100)


def test_a_reading_counts_too_when_no_event_came():
    lua = begin(5000)
    lua.globals().MONEY = 5700
    assert lua.eval("NS.Live.Values().gold.gained") == 700
    assert (ui(lua, "gained"), ui(lua, "spent")) == (700, 0)


def test_the_counters_are_missing_until_the_first_observation_never_zero():
    lua = begin(5000)
    assert ui(lua, "money") == 5000
    assert ui(lua, "gained") is None and ui(lua, "spent") is None and ui(lua, "moneyLast") is None


def test_the_first_observation_counts_everything_since_the_start_value():
    lua = begin(5000)                                                 # the same as a session that began with an addon without counters
    pay(lua, 6000)
    assert (ui(lua, "gained"), ui(lua, "spent"), ui(lua, "moneyLast")) == (1000, 0, 6000)


def test_the_counters_go_on_over_a_reload():
    lua = begin(5000)
    pay(lua, 5400)
    reload_ui(lua)
    assert (ui(lua, "gained"), ui(lua, "spent")) == (400, 0)          # the saved variable keeps them
    pay(lua, 5200)
    assert (ui(lua, "gained"), ui(lua, "spent"), ui(lua, "moneyLast")) == (400, 200, 5200)


def test_a_new_login_starts_new_counters():
    lua = begin(5000)
    pay(lua, 5400)
    logout(lua)
    boot(lua)
    enter(lua, initial=True)
    assert ui(lua, "gained") is None and ui(lua, "money") == 5400


# ---------------------------------------------------------------- no start value, bad values
def test_without_a_start_value_the_first_observation_in_the_window_is_the_start_and_counts_nothing():
    lua = sessions_start(login=False, before="GetMoney = function() return nil end")
    enter(lua, initial=True)
    assert ui(lua, "money") is None
    lua.execute("GetMoney = function() return MONEY end")
    pay(lua, 800)
    assert (ui(lua, "money"), ui(lua, "gained"), ui(lua, "spent")) == (800, 0, 0)
    pay(lua, 1000)
    assert (ui(lua, "gained"), ui(lua, "spent")) == (200, 0)


def test_without_a_start_value_nothing_is_counted_after_the_window_and_nothing_is_made_up():
    lua = sessions_start(login=False, before="GetMoney = function() return nil end")
    enter(lua, initial=True)
    wait(lua, 100)                                                    # the 90 seconds are over
    lua.execute("GetMoney = function() return MONEY end")
    pay(lua, 800)
    pay(lua, 900)
    assert ui(lua, "money") is None and ui(lua, "gained") is None and ui(lua, "spent") is None


@pytest.mark.parametrize("bad", ["math.huge", "-math.huge", "0/0", '"text"', "nil"])
def test_a_money_value_that_is_not_a_finite_number_is_not_counted_and_nothing_bad_is_saved(bad):
    lua = begin(5000)
    pay(lua, 5100)
    lua.execute(f"GetMoney = function() return {bad} end")
    lua.execute('Fire("PLAYER_MONEY")')
    wait(lua, 100)
    logout(lua)
    assert (ui(lua, "gained"), ui(lua, "spent"), ui(lua, "moneyLast")) == (100, 0, 5100)
    assert lua.eval("NonFinite(StatTrackerUI)") is False and lua.eval("NonFinite(StatTrackerSessions)") is False


def test_a_game_that_raises_an_error_in_getmoney_stops_nothing():
    lua = begin(5000)
    lua.execute('GetMoney = function() error("boom") end')
    lua.execute('Fire("PLAYER_MONEY")')
    wait(lua, 100)
    assert ui(lua, "gained") is None


def test_saved_counters_that_are_not_numbers_start_again_at_zero():
    lua = begin(5000)
    lua.execute('StatTrackerUI.session.gained = "x"; StatTrackerUI.session.spent = 0/0; StatTrackerUI.session.moneyLast = 5000')
    pay(lua, 5050)
    assert (ui(lua, "gained"), ui(lua, "spent")) == (50, 0)
    assert lua.eval("NonFinite(StatTrackerUI)") is False


def test_a_money_event_before_the_login_does_nothing():
    lua = sessions_start(login=False)
    lua.execute('Fire("PLAYER_MONEY")')
    assert lua.eval("StatTrackerUI.session") is None


def test_an_error_in_the_game_at_a_money_event_stops_nothing():
    lua = begin(5000)
    lua.execute('UnitName = function() error("boom") end')           # CharKey fails inside the event handler
    lua.globals().MONEY = 6000
    lua.execute('Fire("PLAYER_MONEY")')                              # no error reaches the game
    assert ui(lua, "gained") is None


def test_the_session_of_another_character_is_not_counted():
    lua = begin(5000)
    lua.execute('StatTrackerUI.session.key = "Bob-Realm"')
    pay(lua, 6000)
    assert ui(lua, "gained") is None and ui(lua, "spent") is None and ui(lua, "moneyLast") is None


@pytest.mark.parametrize("event", ["PARTY_KILL", "QUEST_TURNED_IN"])
def test_only_the_money_event_counts_a_kill_or_a_quest_does_not(event):
    lua = begin(5000)
    lua.globals().MONEY = 6000
    lua.execute(f'Fire("{event}")')
    assert ui(lua, "gained") is None and ui(lua, "moneyLast") is None
    lua.execute('Fire("PLAYER_MONEY")')
    assert ui(lua, "gained") == 1000


def test_a_live_file_of_a_newer_addon_counts_nothing():
    lua = begin(5000, before="StatTrackerUI = { version = 99 }")
    pay(lua, 6000)
    assert lua.eval("StatTrackerUI.session") is None and lua.eval("StatTrackerUI.version") == 99


# ---------------------------------------------------------------- the record of the session
SEQUENCES = [[5100, 5050, 5051], [4000], [5000, 5000], [6000, 100, 0, 7000], [5000 + 120000, 5000 + 120000 - 30050]]


@pytest.mark.parametrize("steps", SEQUENCES)
def test_the_record_carries_gained_and_spent_and_they_add_up_to_the_change(steps):
    lua = begin(5000)
    wait(lua, 100)                                                    # the record exists (a minute is over)
    last, gained, spent = 5000, 0, 0
    for money in steps:
        pay(lua, money)
        gained += max(0, money - last)
        spent += max(0, last - money)
        last = money
    lua.execute(COUNT_CALLS)
    lua.execute(LOGOUT_GAME)
    logout(lua)
    assert lua.globals().CALLS == 0                                   # the logout reads nothing, also not for the counters
    r = record(lua)
    assert (r.money.start, r.money.stop, r.money.gained, r.money.spent) == (5000, last, gained, spent)
    assert r.money.gained - r.money.spent == r.money.stop - r.money.start


def test_the_end_value_is_the_last_observation_even_when_it_is_newer_than_the_last_reading():
    lua = begin(5000)
    wait(lua, 100)                                                    # last reading at 1080
    pay(lua, 5400)
    logout(lua)                                                       # before the reading two seconds after the event
    r = record(lua)
    assert r.sampled == 1080 and r.money.stop == 5400 and r.money.gained == 400 and r.money.spent == 0


def test_a_session_that_was_never_observed_has_no_counters_in_its_record():
    lua = sessions_start(login=False, before="C_Timer = nil")         # no timer, no event: no observation at all
    lua.globals().MONEY = 5000
    enter(lua, initial=True)
    lua.execute("NOW = NOW + 300")
    logout(lua)
    r = record(lua)
    assert r.money.start == 5000 and r.money.stop is None and r.money.gained is None and r.money.spent is None


def test_a_session_without_a_money_api_has_no_money_and_so_no_counters():
    lua = begin(5000, before="GetMoney = nil")
    pay(lua, 6000)
    player_session(lua, 300)
    assert record(lua).money is None


def test_the_record_follows_the_counters_at_every_reading():
    lua = begin(5000)
    wait(lua, 100)
    pay(lua, 5400)
    wait(lua, 3)                                                      # the reading two seconds after the event
    assert (record(lua).money.gained, record(lua).money.spent) == (400, 0)
    pay(lua, 5100)
    wait(lua, 3)
    assert (record(lua).money.gained, record(lua).money.spent, record(lua).money.stop) == (400, 300, 5100)


# ---------------------------------------------------------------- short sessions
def test_a_short_session_in_which_gold_changed_is_written_and_one_without_a_change_is_not():
    lua = begin(5000)
    wait(lua, 5)
    pay(lua, 5300)                                                    # a short login only to collect the mail
    wait(lua, 3)
    assert count(lua) == 1
    logout(lua)
    r = record(lua)
    assert r.start == 1000 and r.stop - r.start < 60 and r.money.gained == 300 and r.money.spent == 0
    quiet = begin(5000)
    wait(quiet, 5)
    pay(quiet, 5000)                                                  # an event, but no change
    wait(quiet, 3)
    logout(quiet)
    assert count(quiet) == 0


def test_a_short_session_with_a_money_change_survives_a_reload_and_the_logout():
    lua = begin(5000)
    wait(lua, 4)
    pay(lua, 4000)
    reload_ui(lua)                                                    # before the reading two seconds after the event
    assert count(lua) == 1 and record(lua).money.spent == 1000
    pay(lua, 4500)
    logout(lua)
    assert count(lua) == 1 and (record(lua).money.gained, record(lua).money.spent) == (500, 1000)


# ---------------------------------------------------------------- the window and the chat
def test_the_session_gold_row_tells_received_and_spent_in_its_tooltip():
    lua = window_start(scan_db=False, login=False)
    lua.globals().MONEY = 5000
    do_login(lua)
    lua.globals().MONEY = 5000 + 120000
    lua.execute('Fire("PLAYER_MONEY")')
    lua.globals().MONEY = 5000 + 120000 - 30050
    lua.execute('Fire("PLAYER_MONEY")')
    row = {str(l.label): l for l in window_lines(lua)}["Session gold"]
    assert row.value == "+8 g 99 s 50 c"                              # the net: 12 g received, 3 g 50 c paid out
    assert str(row.tip) == "Received: 12 g 0 s 0 c\nSpent: 3 g 0 s 50 c"


def test_the_session_gold_row_is_in_german_too_and_a_row_without_a_value_has_no_tooltip():
    lua = window_start("deDE", scan_db=False, login=False)
    lua.globals().MONEY = 5000
    do_login(lua)
    lua.globals().MONEY = 15000
    row = {str(l.label): l for l in window_lines(lua)}["Session-Gold"]
    assert str(row.tip) == "Eingenommen: 1 g 0 s 0 c\nAusgegeben: 0 g 0 s 0 c"
    off = window_start(scan_db=False, login=False, before="GetMoney = nil")
    do_login(off)
    row = {str(l.label): l for l in window_lines(off)}["Session gold"]
    assert row.state == "UNKNOWN" and row.tip is None


def test_the_chat_text_names_received_and_spent_under_the_session_gold():
    lua = live_start(login=False)
    lua.globals().MONEY = 5000
    do_login(lua)
    lua.globals().MONEY = 5000 + 20000
    lua.execute('Fire("PLAYER_MONEY")')
    lua.execute('SlashCmdList["STATLIVE"]("text")')
    chat = [str(lua.eval(f"CHAT[{i}]")) for i in range(1, lua.eval("#CHAT") + 1)]
    gold = [i for i, line in enumerate(chat) if "Session gold: +2 g 0 s 0 c" in line]
    assert gold and "Received: 2 g 0 s 0 c  Spent: 0 g 0 s 0 c" in chat[gold[0] + 1]
