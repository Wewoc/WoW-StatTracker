# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
# Runs the recording of movement (StatTrackerMoves.lua, with the zone lookup of StatTrackerGather.lua) in an embedded Lua (lupa) against a
# faked game: only a changed position counts, the way of moving and its order, what is not counted, secret values, the saved text, the
# picture of a zone, off and reset, and no call to the game at the logout.
# This only shows what the code does against a faked game. Skipped without lupa (listed in requirements-dev.txt).

from pathlib import Path

import pytest

pytest.importorskip("lupa")
from lupa import LuaRuntime                                                    # noqa: E402

ADDON_DIR = Path(__file__).resolve().parent.parent / "addon" / "StatTracker"

FAKE = r'''
NOW, X, Y, MAP, CALLS, PRINTED = 1000, 0.5, 0.5, 1440, 0, {}
MOUNTED, FLYING, SWIMMING, TAXI, VEHICLE, DEAD, INSTANCE, FORM, AURAS, SECRETAURA = false, false, false, false, false, false, false, nil, {}, false
local timers, frames = {}, {}
local function ask(v) CALLS = CALLS + 1 return v end
print = function(t) PRINTED[#PRINTED + 1] = tostring(t) end
time = function() return NOW end
function issecretvalue(v) return v == "SECRET" end
C_Timer = { After = function(delay, fn) timers[#timers + 1] = { at = NOW + delay, fn = fn } end }
function CreateFrame()
    local f = { events = {} }
    f.RegisterEvent = function(self, e) self.events[e] = true end
    f.UnregisterEvent = function(self, e) self.events[e] = nil end
    f.SetScript = function(self, _, fn) self.handler = fn end
    frames[#frames + 1] = f
    return f
end
function Fire(event, arg)
    for _, f in ipairs(frames) do
        if f.events[event] and f.handler then f.handler(f, event, arg) end
    end
end
function Wait(seconds, dx)                      -- second by second; dx: how far the character moves in each
    for _ = 1, seconds do
        NOW = NOW + 1
        if dx then X = X + dx end
        local due = timers
        timers = {}
        for _, t in ipairs(due) do
            if t.at <= NOW then t.fn() else timers[#timers + 1] = t end
        end
    end
end
MAPINFO = { [1440] = { mapType = 3, name = "Ashenvale", parentMapID = 1414 }, [1442] = { mapType = 3, name = "Stonetalon", parentMapID = 1414 },
            [1414] = { mapType = 2, name = "Kalimdor" } }
EXPLORED = { { offsetX = 1, offsetY = 2, textureWidth = 300, textureHeight = 200, fileDataIDs = { 7, 8 } } }
C_Map = {
    GetBestMapForUnit = function() return ask(MAP) end,
    GetMapInfo = function(id) return ask(MAPINFO[id]) end,
    GetPlayerMapPosition = function() return ask({ x = X, y = Y }) end,
    GetMapArtLayers = function() return ask({ { layerWidth = 1002, layerHeight = 668, tileWidth = 256, tileHeight = 256 } }) end,
    GetMapArtLayerTextures = function() return ask({ 101, 102 }) end,
    GetWorldPosFromMapPos = function(_, v)
        return ask(1), { GetXY = function() return WORLDTOP - v.y * 600, 500 - v.x * 900 end }
    end,
}
WORLDTOP = 1000
function CreateVector2D(x, y) return { x = x, y = y } end
C_MapExplorationInfo = { GetExploredMapTextures = function() return ask(EXPLORED) end }
C_UnitAuras = { GetAuraDataByIndex = function(_, i)
    CALLS = CALLS + 1
    if SECRETAURA then return "SECRET" end
    if AURAS[i] then return { spellId = AURAS[i] } end
end }
function IsMounted() return ask(MOUNTED) end
function IsFlying() return ask(FLYING) end
function IsSwimming() return ask(SWIMMING) end
function UnitOnTaxi() return ask(TAXI) end
function UnitInVehicle() return ask(VEHICLE) end
function UnitIsDeadOrGhost() return ask(DEAD) end
function IsInInstance() return ask(INSTANCE) end
function GetShapeshiftFormID() return ask(FORM) end
function GetLocale() return "enUS" end
SlashCmdList = {}
NS = { Live = { CharKey = function() return "Alice-Realm" end } }
'''


def boot(saved=None):
    lua = LuaRuntime()
    lua.execute(FAKE)
    if saved:
        lua.execute(saved)
    for name in ("StatTrackerGather.lua", "StatTrackerMoves.lua"):
        source = (ADDON_DIR / name).read_text(encoding="utf-8")
        lua.eval("function(source, name) assert(load(source, name))('StatTracker', NS) end")(source, name)
    lua.execute('Fire("ADDON_LOADED", "StatTracker"); Fire("PLAYER_ENTERING_WORLD")')
    return lua


def logout(lua):
    lua.execute('Fire("PLAYER_LOGOUT")')


def recorded(lua):
    """{way: {(column, row): seconds}} of Alice over all zones, from the saved text."""
    out = {}
    char = lua.eval('StatTrackerMoves.chars["Alice-Realm"]')
    for _zone, ways in ([] if char is None else char.items()):
        for way, text in ways.items():
            for part in filter(None, text.split(";")):
                column, row, seconds = map(int, part.split(","))
                cell = out.setdefault(way, {})
                cell[(column, row)] = cell.get((column, row), 0) + seconds
    return out


def seconds(lua):
    return {way: sum(cells.values()) for way, cells in recorded(lua).items()}


def walk(lua, count=10, step=0.001):
    lua.execute(f"Wait({count}, {step})")


def test_only_a_changed_position_counts():
    lua = boot()
    lua.execute("Wait(30)")
    walk(lua, 10)
    lua.execute("Wait(30)")
    logout(lua)
    assert seconds(lua) == {"foot": 10}                    # the first reading is made while standing
    assert list(lua.eval('StatTrackerMoves.chars["Alice-Realm"]').keys()) == ["m1440:200x133"]


def test_the_cell_is_the_one_on_the_grid():
    lua = boot()
    lua.execute("Wait(1); X, Y = 0.501, 0.25; Wait(1)")
    logout(lua)
    assert recorded(lua) == {}                             # 33 rows in one second: a teleport
    lua.execute("X = 0.503; Wait(1)")
    logout(lua)
    assert recorded(lua) == {"foot": {(100, 33): 1}}


@pytest.mark.parametrize("state, way", [
    ("MOUNTED = true", "mount"), ("MOUNTED, FLYING = true, true", "fly"), ("FORM = 3", "form3"), ("FORM = 8", "form8"),
    ("FORM = 16", "form16"), ("FORM = 30", "foot"), ("FORM = 17", "foot"), ("AURAS = { 1, 5118 }", "cheetah"),
    ("AURAS = { 13159 }", "pack"), ("SWIMMING = true", "swim"), ("FLYING = true", "fly"),
    ("MOUNTED, FORM, SWIMMING = true, 3, true", "mount"), ("FORM, SWIMMING = 4, true", "form4"),
])
def test_the_way_of_moving(state, way):
    lua = boot()
    lua.execute(state)
    lua.execute("Wait(1)")
    walk(lua, 5)
    logout(lua)
    assert seconds(lua) == {way: 5}


def test_secret_buffs_keep_the_last_way_and_without_one_it_is_on_foot():
    lua = boot()
    lua.execute("AURAS = { 5118 }; Wait(1)")
    walk(lua, 3)
    lua.execute("SECRETAURA = true")
    walk(lua, 4)
    logout(lua)
    assert seconds(lua) == {"cheetah": 7}
    lua = boot()
    lua.execute("SECRETAURA = true; Wait(1)")
    walk(lua, 3)
    logout(lua)
    assert seconds(lua) == {"foot": 3}


def test_a_secret_mount_flag_keeps_the_last_way():
    lua = boot()
    lua.execute("MOUNTED = true; Wait(1)")
    walk(lua, 2)
    lua.execute('MOUNTED = "SECRET"')
    walk(lua, 2)
    logout(lua)
    assert seconds(lua) == {"mount": 4}


@pytest.mark.parametrize("state", ["TAXI = true", "VEHICLE = true", "DEAD = true", "INSTANCE = true", 'X = "SECRET"', "MAP = 1414"])
def test_what_is_not_counted(state):
    lua = boot()
    lua.execute("Wait(1)")
    lua.execute(state)
    lua.execute("Wait(5, 0.001)" if not state.startswith("X") else "Wait(5)")
    logout(lua)
    assert seconds(lua) == {}


def test_the_seconds_before_the_flag_of_a_flight_are_dropped():
    lua = boot()
    lua.execute("Wait(1)")
    walk(lua, 5)
    lua.execute('Fire("PLAYER_CONTROL_LOST")')
    walk(lua, 3)
    lua.execute("TAXI = true")
    walk(lua, 20)
    logout(lua)
    assert seconds(lua) == {"foot": 5}


def test_a_lost_control_without_a_flight_counts():
    lua = boot()
    lua.execute('Wait(1); Fire("PLAYER_CONTROL_LOST")')
    walk(lua, 3)
    lua.execute('Fire("PLAYER_CONTROL_GAINED")')
    walk(lua, 2)
    logout(lua)
    assert seconds(lua) == {"foot": 5}
    lua = boot()                                           # the control never comes back: after the wait it counts too
    lua.execute('Wait(1); Fire("PLAYER_CONTROL_LOST")')
    walk(lua, 30)
    logout(lua)
    assert seconds(lua) == {"foot": 30}


def test_a_loading_screen_starts_anew():
    lua = boot()
    lua.execute("Wait(1)")
    walk(lua, 3)
    lua.execute('X = X + 0.01; Fire("PLAYER_ENTERING_WORLD"); Wait(1)')
    logout(lua)
    assert seconds(lua) == {"foot": 3}


def test_the_counters_become_text_every_minute_and_at_a_zone_change():
    lua = boot()
    lua.execute("Wait(1)")
    walk(lua, 30, 0.0001)
    assert recorded(lua) == {}
    walk(lua, 40, 0.0001)
    assert sum(seconds(lua).values()) > 0
    lua = boot()
    lua.execute("Wait(1)")
    walk(lua, 5)
    lua.execute("MAP = 1442; Wait(1)")
    assert seconds(lua) == {"foot": 5}


def test_a_reload_goes_on_with_the_saved_counters():
    saved = 'StatTrackerMoves = { version = 1, source = "1-000001", art = {}, chars = { ["Alice-Realm"] = { ["m1440:200x133"] = { foot = "100,66,7" } } } }'
    lua = boot(saved)
    lua.execute("Wait(1)")
    walk(lua, 2, 0.0001)
    logout(lua)
    assert recorded(lua) == {"foot": {(100, 66): 9}}
    assert lua.eval("StatTrackerMoves.source") == "1-000001"


def test_the_picture_of_a_zone_is_kept_and_discovered_parts_are_only_added():
    saved = ('StatTrackerMoves = { version = 1, source = "1-000001", chars = {}, art = { m1440 = { explored = '
             '{ ["9:9:9:9"] = { x = 9, y = 9, w = 9, h = 9, files = { 1 } } } } } }')
    lua = boot(saved)
    lua.execute("Wait(1)")
    art = lua.eval("StatTrackerMoves.art.m1440")
    assert (art.width, art.height, art.tileWidth, list(art.tiles.values())) == (1002, 668, 256, [101, 102])
    assert sorted(art.explored.keys()) == ["1:2:300:200", "9:9:9:9"]
    lua.execute("EXPLORED = { { offsetX = 3, offsetY = 3, textureWidth = 3, textureHeight = 3, fileDataIDs = { 5 } } }; Wait(70)")
    assert sorted(lua.eval("StatTrackerMoves.art.m1440.explored").keys()) == ["1:2:300:200", "3:3:3:3", "9:9:9:9"]


def test_off_records_nothing_and_stays():
    lua = boot()
    lua.execute('SlashCmdList.STATMOVES("off"); Wait(1)')
    walk(lua)
    logout(lua)
    assert seconds(lua) == {} and lua.eval("StatTrackerMoves.off") is True
    lua.execute('SlashCmdList.STATMOVES("on"); Wait(1)')
    walk(lua, 4)
    logout(lua)
    assert seconds(lua) == {"foot": 4} and lua.eval("StatTrackerMoves.off") is None


def test_reset_asks_first_and_makes_a_new_source():
    lua = boot()
    lua.execute("Wait(1)")
    walk(lua)
    logout(lua)
    source = lua.eval("StatTrackerMoves.source")
    lua.execute('SlashCmdList.STATMOVES("reset")')
    assert seconds(lua) == {"foot": 10} and lua.eval("StatTrackerMoves.source") == source
    lua.execute('NOW = NOW + 1; SlashCmdList.STATMOVES("reset confirm")')
    logout(lua)
    assert seconds(lua) == {} and lua.eval("StatTrackerMoves.source") != source
    walk(lua, 3)
    logout(lua)
    assert sum(seconds(lua).values()) == 2                  # the first reading after the reset only says where


def test_the_logout_asks_the_game_nothing():
    lua = boot()
    lua.execute("Wait(1)")
    walk(lua)
    lua.execute('Fire("PLAYER_CONTROL_LOST")')
    walk(lua, 2)
    before = lua.eval("CALLS")
    logout(lua)
    assert lua.eval("CALLS") == before and seconds(lua) == {"foot": 12}


def test_data_of_a_newer_addon_is_not_touched():
    lua = boot('StatTrackerMoves = { version = 2, something = 1 }')
    lua.execute("Wait(1)")
    walk(lua)
    lua.execute('SlashCmdList.STATMOVES("reset confirm")')
    logout(lua)
    assert sorted(lua.eval("StatTrackerMoves").keys()) == ["something", "version"]


def test_an_error_does_not_stop_the_readings():
    lua = boot()
    lua.execute('Wait(1); local f = IsMounted; C_Map.GetPlayerMapPosition = function() error("no") end; Wait(3)')
    lua.execute("C_Map.GetPlayerMapPosition = function() return { x = X, y = Y } end; Wait(1)")
    walk(lua, 3)
    logout(lua)
    assert seconds(lua) == {"foot": 3}


def test_the_place_of_the_zone_in_the_world_is_kept():
    lua = boot()
    lua.execute("Wait(1)")
    world = lua.eval("StatTrackerMoves.art.m1440.world")
    assert (world.instance, world.north, world.south, world.west, world.east) == (1, 1000, 400, 500, -400)


@pytest.mark.parametrize("broken", ["C_Map.GetWorldPosFromMapPos = nil", "CreateVector2D = nil", "WORLDTOP = 0/0"])
def test_without_a_usable_place_the_picture_is_kept_without_one(broken):
    lua = boot()
    lua.execute(broken + "; Wait(1)")
    assert lua.eval("StatTrackerMoves.art.m1440.world") is None and lua.eval("StatTrackerMoves.art.m1440.width") == 1002


def test_a_zone_map_whose_corners_lie_on_two_continents_has_no_place():
    lua = boot()
    lua.execute("C_Map.GetWorldPosFromMapPos = function(_, v) "
                "return v.x, { GetXY = function() return 1000 - v.y * 600, 500 - v.x * 900 end } end; Wait(1)")
    assert lua.eval("StatTrackerMoves.art.m1440.world") is None


@pytest.mark.parametrize("state, way", [("MOUNTED = true", "mount"), ("MOUNTED, FLYING = true, true", "fly"), ("FORM = 27", "form27"),
                                        ("FORM = 3", "form3"), ("FORM = 16", "form16")])
def test_fast_travel_counts_however_far_it_gets_in_a_second(state, way):
    lua = boot()
    lua.execute(state)
    lua.execute("Wait(1)")
    walk(lua, 3, 0.05)                                     # 10 cells a second
    logout(lua)
    assert seconds(lua) == {way: 3}


@pytest.mark.parametrize("state", ["FORM = 5", "FORM = nil"])
def test_on_foot_and_in_slow_forms_a_long_jump_is_a_teleport(state):
    lua = boot()
    lua.execute(state)
    lua.execute("Wait(1)")
    walk(lua, 3, 0.05)
    logout(lua)
    assert recorded(lua) == {}


def spots(lua):
    """{what: total} of Alice over all zones and cells, from the saved text."""
    out = {}
    char = lua.eval('StatTrackerMoves.spots["Alice-Realm"]')
    for _zone, kinds in ([] if char is None else char.items()):
        for what, text in kinds.items():
            out[what] = out.get(what, 0) + sum(int(part.split(",")[2]) for part in filter(None, text.split(";")))
    return out


def test_the_stay_counts_standing_too_and_the_fight_is_part_of_it():
    lua = boot()
    lua.execute("Wait(5)")
    lua.execute("function UnitAffectingCombat() return true end; Wait(3)")
    logout(lua)
    assert spots(lua) == {"stay": 8, "combat": 3}
    assert seconds(lua) == {}                               # standing is no movement


@pytest.mark.parametrize("state", ["function UnitIsAFK() return true end", "TAXI = true", "VEHICLE = true", "DEAD = true", "INSTANCE = true",
                                   "NS.Live.away = true"])
def test_where_no_spot_is_counted(state):
    lua = boot()
    lua.execute(state + "; Wait(5)")
    logout(lua)
    assert spots(lua) == {}


def test_a_death_counts_in_its_cell_although_dead():
    lua = boot()
    lua.execute('DEAD = true; Fire("PLAYER_DEAD")')
    logout(lua)
    assert spots(lua) == {"deaths": 1}


def test_spots_add_up_over_a_reload_and_reset_deletes_them():
    lua = boot()
    lua.execute("Wait(5)")
    logout(lua)
    saved = lua.eval('StatTrackerMoves.spots["Alice-Realm"]["m1440:200x133"]["stay"]')
    again = boot('StatTrackerMoves = { version = 1, source = "s", chars = {}, art = {}, spots = { ["Alice-Realm"] = '
                 '{ ["m1440:200x133"] = { stay = "' + saved + '" } } } }')
    again.execute("Wait(5)")
    logout(again)
    assert spots(again) == {"stay": 10}
    again.execute('SlashCmdList.STATMOVES("reset confirm")')
    assert spots(again) == {}


def test_off_counts_no_spot():
    lua = boot()
    lua.execute('SlashCmdList.STATMOVES("off"); Wait(5); Fire("PLAYER_DEAD")')
    logout(lua)
    assert spots(lua) == {}


@pytest.mark.parametrize("shown, closed", [("MERCHANT_SHOW", "MERCHANT_CLOSED"), ("MAIL_SHOW", "MAIL_CLOSED"),
                                           ("AUCTION_HOUSE_SHOW", "AUCTION_HOUSE_CLOSED"), ("TRADE_SHOW", "TRADE_CLOSED"),
                                           ("BANKFRAME_OPENED", "BANKFRAME_CLOSED")])
def test_gold_is_not_placed_while_it_only_changes_hands(shown, closed):
    lua = boot()
    lua.execute(f'Fire("{shown}"); NS.Moves.Spot("gold", 100); NS.Moves.Spot("xp", 50); Fire("{closed}"); NS.Moves.Spot("gold", 7)')
    logout(lua)
    assert spots(lua) == {"gold": 7, "xp": 50}


def test_only_the_guild_bank_of_the_interactions_holds_gold_back():
    lua = boot("Enum = { PlayerInteractionType = { GuildBanker = 10 } }")
    lua.execute('Fire("PLAYER_INTERACTION_MANAGER_FRAME_SHOW", 4); NS.Moves.Spot("gold", 1)')     # a quest giver
    lua.execute('Fire("PLAYER_INTERACTION_MANAGER_FRAME_SHOW", 10); NS.Moves.Spot("gold", 100)')
    lua.execute('Fire("PLAYER_ENTERING_WORLD"); NS.Moves.Spot("gold", 2)')                        # a loading screen closes the windows
    logout(lua)
    assert spots(lua) == {"gold": 3}


@pytest.mark.parametrize("call", ['"xp", 0/0', '"xp", 1/0', '"xp", -1', '"xp", 0', '"xp", nil'])
def test_an_unusable_amount_marks_nothing(call):
    lua = boot()
    lua.execute(f"NS.Moves.Spot({call})")
    logout(lua)
    assert spots(lua) == {}


def test_a_window_in_which_gold_changes_hands_is_told():
    lua = boot()
    assert lua.eval("NS.Moves.Trading()") is False
    lua.execute('Fire("MAIL_SHOW")')
    assert lua.eval("NS.Moves.Trading()") is True
    lua.execute('Fire("MAIL_CLOSED")')
    assert lua.eval("NS.Moves.Trading()") is False
