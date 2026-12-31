# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
# Runs the recording of flight paths (StatTrackerGather.lua, saved by StatTrackerSessions.lua) in an embedded Lua (lupa) against a faked
# game: a flight becomes one route with the points of its way, the same flight again only counts, the way back is another route, an
# incomplete flight is dropped while its time still counts as travel, and an error never costs the record of the session.
# This only shows what the code does against a faked game. Skipped without lupa (listed in requirements-dev.txt).

import pytest

from test_gather_lua import FILES, boot, move, zones
from test_sessions_lua import boot as boot_files, count, enter, logout, record, reload_ui, wait

pytest.importorskip("lupa")

# the position of the character on the continent 1414 (AT), and on any other map nothing
POSITION = "AT = { x = 0.1, y = 0.2 }\nC_Map.GetPlayerMapPosition = function(map) if map == CONTINENT then return AT end end\nCONTINENT = 1414"
OUT = "1414:1000,2000:3000,2000"


@pytest.fixture
def lua():
    runtime = boot()
    runtime.execute(POSITION)
    wait(runtime, 100)
    return runtime


def at(lua, x, y=0.2):
    lua.execute(f"AT = {{ x = {x}, y = {y} }}")


def take_off(lua, late=True):
    """The game takes the control; the flag of the flight comes a second later, or is there at once."""
    if late:
        lua.execute('Fire("PLAYER_CONTROL_LOST"); C_Timer.After(1, function() TAXI = true end)')
    else:
        move(lua, "TAXI = true", "PLAYER_CONTROL_LOST")
    wait(lua, 2)


def land(lua):
    move(lua, "TAXI = false", "PLAYER_CONTROL_GAINED")
    wait(lua, 12)


def fly(lua, *way, late=True):
    """A flight over the points of `way`, about five seconds each."""
    at(lua, *way[0])
    take_off(lua, late)
    for point in way[1:]:
        at(lua, *point)
        wait(lua, 5)
    land(lua)


def flights(lua, index=1):
    table = record(lua, index).flights
    return None if table is None else dict(table.items())


def ways(lua):
    table = lua.eval("StatTrackerSessions.flightRoutes")
    return {} if table is None else {route: (entry.map, entry.path) for route, entry in table.items()}


@pytest.mark.parametrize("late", [True, False])
def test_a_flight_is_one_route_with_its_way(lua, late):
    fly(lua, (0.1, 0.2), (0.2, 0.25), (0.3, 0.2), late=late)
    logout(lua)
    assert flights(lua) == {OUT: 1}
    assert ways(lua) == {OUT: (1414, "1000,2000;2000,2500;3000,2000")}


def test_the_same_flight_again_only_counts_and_the_newest_way_stays(lua):
    fly(lua, (0.1, 0.2), (0.2, 0.25), (0.3, 0.2))
    fly(lua, (0.105, 0.195), (0.2, 0.3), (0.29, 0.21))              # a little beside the start and the end, another way between
    logout(lua)
    assert flights(lua) == {OUT: 2}
    assert ways(lua) == {OUT: (1414, "1050,1950;2000,3000;2900,2100")}


def test_the_way_back_and_another_end_are_other_routes(lua):
    fly(lua, (0.1, 0.2), (0.3, 0.2))
    fly(lua, (0.3, 0.2), (0.1, 0.2))
    fly(lua, (0.1, 0.2), (0.3, 0.2101))
    fly(lua, (0.1, 0.2), (0.3101, 0.2))
    logout(lua)
    assert flights(lua) == {OUT: 1, "1414:3000,2000:1000,2000": 1, "1414:1000,2000:3000,2101": 1, "1414:1000,2000:3101,2000": 1}


def test_the_closest_of_several_known_routes_is_taken(lua):
    lua.execute("""StatTrackerSessions.flightRoutes = { ["1414:1000,2000:3090,2000"] = { map = 1414, path = "x" },
        ["1414:1000,2000:3010,2000"] = { map = 1414, path = "x" }, ["1415:1000,2000:3000,2000"] = { map = 1415, path = "x" } }""")
    fly(lua, (0.1, 0.2), (0.3, 0.2))
    logout(lua)
    assert flights(lua) == {"1414:1000,2000:3010,2000": 1}


def test_a_known_route_is_found_again_after_a_reload_and_the_count_goes_on(lua):
    fly(lua, (0.1, 0.2), (0.3, 0.2))
    reload_ui(lua, FILES)
    wait(lua, 5)
    fly(lua, (0.101, 0.2), (0.3, 0.2))
    logout(lua)
    assert count(lua) == 1 and flights(lua) == {OUT: 2} and list(ways(lua)) == [OUT]


def test_a_reload_without_another_flight_keeps_count_and_way(lua):
    fly(lua, (0.1, 0.2), (0.3, 0.2))
    reload_ui(lua, FILES)
    wait(lua, 100)
    logout(lua)
    assert flights(lua) == {OUT: 1} and ways(lua) == {OUT: (1414, "1000,2000;3000,2000")}


def test_a_flight_with_a_reload_in_it_is_dropped_and_the_next_one_counts(lua):
    take_off(lua)
    at(lua, 0.2)
    wait(lua, 5)
    reload_ui(lua, FILES)
    lua.execute('Fire("PLAYER_CONTROL_LOST")')                       # even if the game tells it again
    wait(lua, 5)
    at(lua, 0.3)
    land(lua)
    assert record(lua).flights is None and ways(lua) == {}
    fly(lua, (0.3, 0.2), (0.5, 0.2))
    logout(lua)
    assert flights(lua) == {"1414:3000,2000:5000,2000": 1}


def test_a_flight_that_is_not_over_at_the_logout_is_not_counted_and_nothing_is_read_there(lua):
    take_off(lua)
    at(lua, 0.2)
    wait(lua, 5)
    lua.execute("CALLS = 0; C_Map.GetPlayerMapPosition = function() CALLS = CALLS + 1 end; UnitOnTaxi = C_Map.GetPlayerMapPosition")
    logout(lua)
    assert lua.globals().CALLS == 0 and flights(lua) is None and zones(lua)["taxi"] > 0


@pytest.mark.parametrize("trouble", [
    "AT = nil", "AT = { x = 0.2 }", "AT = { x = 0/0, y = 0.2 }", "AT = { x = 1.2, y = 0.2 }", "function issecretvalue(v) return v == 0.2 end",
    "C_Map.GetPlayerMapPosition = function() error('x') end", "C_Map.GetPlayerMapPosition = nil",
    "MAPINFO[1415] = { name = 'East', mapType = 2, parentMapID = 947 }; MAPINFO[1442].parentMapID = 1415; MAP = 1442",
    'Fire("PLAYER_ENTERING_WORLD", false, false)',
])
def test_a_flight_with_a_hole_or_on_two_continents_is_dropped_but_stays_travel(lua, trouble):
    lua.execute("BEFORE = { AT = AT, get = C_Map.GetPlayerMapPosition }")
    take_off(lua)
    at(lua, 0.2, 0.3)
    wait(lua, 5)
    lua.execute(trouble)
    wait(lua, 6)
    lua.execute("AT = { x = 0.3, y = 0.3 }; C_Map.GetPlayerMapPosition = BEFORE.get; issecretvalue = nil; MAP = 1440")
    wait(lua, 6)
    land(lua)
    logout(lua)
    assert flights(lua) is None and ways(lua) == {}
    assert zones(lua)["taxi"] >= 15
    assert count(lua) == 1


def test_the_continent_alone_as_the_map_does_not_end_a_flight(lua):
    take_off(lua)
    lua.execute("MAP = nil")
    at(lua, 0.2)
    wait(lua, 5)
    lua.execute("MAP = 1414")
    at(lua, 0.3)
    wait(lua, 5)
    land(lua)
    logout(lua)
    assert flights(lua) == {OUT: 1}


def test_lost_control_without_a_flight_records_nothing_and_starts_no_later_flight(lua):
    lua.execute('Fire("PLAYER_CONTROL_LOST")')                       # feared
    wait(lua, 60)
    at(lua, 0.2)
    move(lua, "TAXI = true")                                         # a flight whose start was not seen
    at(lua, 0.3)
    wait(lua, 10)
    land(lua)
    logout(lua)
    assert flights(lua) is None and ways(lua) == {}


def test_a_flight_that_never_ends_is_dropped(lua):
    take_off(lua)
    lua.execute("local n = 0; C_Map.GetPlayerMapPosition = function() n = n + 1 return { x = (n % 5000) / 10000, y = 0.2 } end")
    wait(lua, 5 * 800)
    land(lua)
    logout(lua)
    assert flights(lua) is None


def test_a_flight_that_goes_nowhere_is_no_route(lua):
    fly(lua, (0.1, 0.2), (0.1, 0.2))
    logout(lua)
    assert flights(lua) is None and ways(lua) == {}


def test_an_error_in_the_recording_does_not_stop_the_counting_of_the_zones(lua):
    lua.execute("table.concat = function() error('x') end")
    fly(lua, (0.1, 0.2), (0.3, 0.2))
    wait(lua, 100)
    logout(lua)
    assert flights(lua) is None and zones(lua)["m1440"] >= 210 and zones(lua)["taxi"] < 10


def test_no_timer_runs_while_nobody_flies(lua):
    fly(lua, (0.1, 0.2), (0.3, 0.2))
    lua.execute("CALLS = 0; C_Map.GetPlayerMapPosition = function() CALLS = CALLS + 1 end")
    wait(lua, 300)
    assert lua.globals().CALLS == 0


def test_a_new_session_does_not_take_over_the_flights_of_the_old_one(lua):
    fly(lua, (0.1, 0.2), (0.3, 0.2))
    logout(lua)
    lua.execute("NOW = NOW + 500; FRAMES = {}; TIMERS = {}; NS = {}")
    for path in FILES:
        lua.eval("load")(path.read_text(encoding="utf-8"))("StatTracker", lua.globals().NS)
    lua.execute('Fire("ADDON_LOADED", "StatTracker"); Fire("PLAYER_ENTERING_WORLD", true, false)')
    wait(lua, 100)
    logout(lua)
    assert flights(lua, 1) == {OUT: 1} and flights(lua, 2) is None


@pytest.mark.parametrize("broken", ["error('x')", "return { a = 0 / 0 }, {}", "return { a = 1 }, { a = { map = 1 / 0 } }", "return { a = 1 }"])
def test_broken_flights_never_cost_the_record(lua, broken):
    fly(lua, (0.1, 0.2), (0.3, 0.2))
    wait(lua, 70)                                                    # a reading: the record has the flight
    lua.execute(f"NS.Gather.Flights = function() {broken} end")
    wait(lua, 70)
    logout(lua)
    assert record(lua).stop == lua.globals().NOW                     # the record itself went on
    assert count(lua) == 1 and flights(lua) == {OUT: 1} and list(ways(lua)) == [OUT]


def test_a_damaged_list_of_routes_does_not_stop_the_recording(lua):
    lua.execute('StatTrackerSessions.flightRoutes = { [5] = 1, abc = {}, ["1414:1,2:3"] = {} }')
    fly(lua, (0.1, 0.2), (0.3, 0.2))
    logout(lua)
    assert flights(lua) == {OUT: 1}
    lua.execute("StatTrackerSessions.flightRoutes = 7")
    fly(lua, (0.1, 0.2), (0.3, 0.2))
    logout(lua)
    assert ways(lua)[OUT][0] == 1414


def test_the_program_of_today_reads_a_file_with_flights(tmp_path):
    from store import db_schema, importer
    session = {"key": "A-B", "start": 1000, "stop": 1600, "zones": {"taxi": {"time": 60}}, "flights": {OUT: 2}}
    variable = {"version": 1, "sessions": {1: session}, "flightRoutes": {OUT: {"map": 1414, "path": "1000,2000;3000,2000"}}}
    conn = db_schema.init_db(tmp_path / "wow_stats.db")
    try:
        result = importer.import_sessions(conn, variable)
        assert (result.status, result.new) == ("ok", 1)
        assert conn.execute("SELECT zone, seconds FROM session_zones").fetchall() == [("taxi", 60)]
    finally:
        conn.close()


# ------------------------------------------------------------------------------------------------ the names of the ends

def points(lua, *nodes):
    """The flight points the faked game knows on the continent 1414: (name, x, y)."""
    entries = ", ".join(f"{{ name = {name!r}, position = {{ x = {x}, y = {y} }} }}" for name, x, y in nodes)
    lua.execute(f"ASKED = 0; C_TaxiMap = {{ GetTaxiNodesForMap = function(map) ASKED = ASKED + 1; "
                f"if map == 1414 then return {{ {entries} }} end return {{}} end }}")


def names(lua):
    table = lua.eval("StatTrackerSessions.flightRoutes")
    return {route: (entry["from"], entry["to"]) for route, entry in table.items()}


def test_the_ends_of_a_route_get_the_closest_flight_point_but_no_old_one(lua):
    points(lua, ("Far", 0.1, 0.22), ("zzOLDPort", 0.1, 0.2), ("Near", 0.104, 0.2), ("Farther", 0.108, 0.2), ("End", 0.3, 0.2099))
    fly(lua, (0.1, 0.2), (0.3, 0.2))
    wait(lua, 70)
    assert names(lua) == {OUT: ("Near", "End")}


def test_an_end_without_a_flight_point_close_enough_stays_unnamed_and_is_asked_once(lua):
    points(lua, ("Start", 0.1, 0.2), ("Away", 0.3, 0.2101))
    fly(lua, (0.1, 0.2), (0.3, 0.2))
    wait(lua, 70)
    asked = lua.globals().ASKED
    wait(lua, 300)
    assert names(lua) == {OUT: ("Start", None)} and lua.globals().ASKED == asked


def test_a_route_of_an_older_file_is_named_and_a_damaged_one_is_left_alone(lua):
    lua.execute("""StatTrackerSessions.flightRoutes = { ["1414:1,1:2,2"] = { map = 1414, path = "1000,2000;3000,2000" },
        abc = {}, [5] = 1, bad = { map = 1414, path = "x" } }""")
    points(lua, ("A", 0.1, 0.2), ("B", 0.3, 0.2))
    wait(lua, 70)
    entry = lua.eval('StatTrackerSessions.flightRoutes["1414:1,1:2,2"]')
    assert (entry["from"], entry["to"]) == ("A", "B")
    assert lua.eval('StatTrackerSessions.flightRoutes["bad"]')["from"] is None


def test_without_an_answer_the_game_is_asked_again(lua):
    points(lua)                                                      # no flight point yet
    fly(lua, (0.1, 0.2), (0.3, 0.2))
    wait(lua, 70)
    assert names(lua) == {OUT: (None, None)}
    points(lua, ("A", 0.1, 0.2), ("B", 0.3, 0.2))
    wait(lua, 70)
    assert names(lua) == {OUT: ("A", "B")}


def test_the_names_stay_through_a_new_way_and_the_logout_asks_nothing(lua):
    points(lua, ("A", 0.1, 0.2), ("B", 0.3, 0.2))
    fly(lua, (0.1, 0.2), (0.3, 0.2))
    wait(lua, 70)
    lua.execute("C_TaxiMap.GetTaxiNodesForMap = function() ASKED = ASKED + 1 end; ASKED = 0")
    fly(lua, (0.1, 0.2), (0.2, 0.3), (0.3, 0.2))
    logout(lua)
    assert names(lua) == {OUT: ("A", "B")} and lua.globals().ASKED == 0
    assert ways(lua)[OUT][1] == "1000,2000;2000,3000;3000,2000"


@pytest.mark.parametrize("trouble", ["C_TaxiMap = nil", "C_TaxiMap.GetTaxiNodesForMap = function() error('x') end",
                                     "function issecretvalue(v) return v == 'A' or v == 'B' end"])
def test_a_game_without_the_flight_points_costs_nothing(lua, trouble):
    points(lua, ("A", 0.1, 0.2), ("B", 0.3, 0.2))
    lua.execute(trouble)
    fly(lua, (0.1, 0.2), (0.3, 0.2))
    wait(lua, 70)
    logout(lua)
    assert flights(lua) == {OUT: 1} and names(lua) == {OUT: (None, None)}



def zone_points(lua, rect="return 0.0, 0.5, 0.0, 0.5"):
    """A continent without flight points of its own; its zone 10 knows one on its map and one beside it."""
    lua.execute(f"""C_TaxiMap = {{ GetTaxiNodesForMap = function(map)
            if map == 10 then return {{ {{ name = "Inn", position = {{ x = 0.2, y = 0.4 }} }},
                                       {{ name = "Beside", position = {{ x = 1.4, y = 0.4 }} }} }} end
            return {{}} end }}
        C_Map.GetMapChildrenInfo = function(map) if map == 1414 then return {{ {{ mapID = 10 }}, {{ mapID = 11 }}, {{}} }} end end
        C_Map.GetMapRectOnMap = function(id, on) if id == 10 and on == 1414 then {rect} end end""")


def test_a_map_without_flight_points_takes_those_of_its_zones(lua):
    zone_points(lua)
    fly(lua, (0.1, 0.2), (0.7, 0.2))                                 # the second end lies where only "Beside" would be
    wait(lua, 70)
    assert names(lua) == {"1414:1000,2000:7000,2000": ("Inn", None)}


@pytest.mark.parametrize("rect", ["return", "error('x')", "return 0.5, 0.0, 0.0, 0.5"])
def test_a_zone_without_a_usable_place_names_nothing(lua, rect):
    zone_points(lua, rect)
    fly(lua, (0.1, 0.2), (0.3, 0.2))
    wait(lua, 70)
    assert names(lua) == {OUT: (None, None)}


def times(lua, index=1):
    table = record(lua, index).flightTimes
    return None if table is None else dict(table.items())


def test_the_seconds_of_a_route_are_added_up_and_go_on_over_a_reload(lua):
    fly(lua, (0.1, 0.2), (0.3, 0.2))                                # 2 s to the flag, 5 s to the second point
    fly(lua, (0.1, 0.2), (0.2, 0.25), (0.3, 0.2))                   # 12 s
    reload_ui(lua, FILES)
    wait(lua, 5)
    fly(lua, (0.1, 0.2), (0.3, 0.2))
    logout(lua)
    assert flights(lua) == {OUT: 3} and times(lua) == {OUT: 26}


def test_a_route_with_a_flight_that_was_never_timed_has_no_time(lua):
    fly(lua, (0.1, 0.2), (0.3, 0.2))
    logout(lua)
    lua.execute("StatTrackerSessions.sessions[1].flightTimes = nil")      # a record of the addon before the times
    boot_files(lua, FILES)
    enter(lua, initial=False)
    wait(lua, 5)
    fly(lua, (0.1, 0.2), (0.3, 0.2))
    fly(lua, (0.3, 0.2), (0.1, 0.2))
    logout(lua)
    assert flights(lua) == {OUT: 2, "1414:3000,2000:1000,2000": 1}
    assert times(lua) == {"1414:3000,2000:1000,2000": 7}
