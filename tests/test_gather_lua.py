# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
# Runs StatTrackerGather.lua (time per zone, instance and flight path) with the live file and the session file in an embedded Lua (lupa)
# against a faked game: a zone only changes on a map of the type Zone, caves count to their zone, a flight is its own entry, secret
# values are not used, the counters go into the record of the session and survive a /reload, and an error never costs the record.
# This only shows what the code does against a faked game. Skipped without lupa (listed in requirements-dev.txt).

import pytest

from test_live_lua import LIVE
from test_sessions_lua import SESSIONS, count, logout, record, reload_ui, set_afk, start, wait

pytest.importorskip("lupa")

GATHER = SESSIONS.parent / "StatTrackerGather.lua"
FILES = (LIVE, SESSIONS, GATHER)

# world 947 > continent 1414 > zones 1440 and 1442; 1500 is a cave in 1440
MAPS = r'''
MAPINFO = { [947] = { name = "Azeroth", mapType = 1, parentMapID = 0 }, [1414] = { name = "Kalimdor", mapType = 2, parentMapID = 947 },
    [1440] = { name = "Ashenvale", mapType = 3, parentMapID = 1414 }, [1442] = { name = "Stonetalon", mapType = 3, parentMapID = 1414 },
    [1500] = { name = "A cave", mapType = 5, parentMapID = 1440 } }
MAP = 1440
TAXI = false
INSTANCE = nil
C_Map = { GetBestMapForUnit = function() return MAP end, GetMapInfo = function(id) return MAPINFO[id] end }
function UnitOnTaxi() return TAXI end
function IsInInstance() return INSTANCE ~= nil end
function GetInstanceInfo()
    if not INSTANCE then return "Kalimdor", "none", 0, "", 0, 0, false, 1 end
    return INSTANCE.name, "party", 1, "", 5, 0, false, INSTANCE.id
end
'''


def boot(**kwargs):
    kwargs.setdefault("before", MAPS)
    return start(files=FILES, **kwargs)


def move(lua, what, event="ZONE_CHANGED_NEW_AREA"):
    lua.execute(what)
    lua.execute(f'Fire("{event}")')


def zones(lua, index=1):
    table = record(lua, index).zones
    return {} if table is None else {zone: entry.time for zone, entry in table.items()}


def test_the_time_of_a_session_goes_to_the_zone():
    lua = boot()
    wait(lua, 100)
    move(lua, "MAP = 1442")
    wait(lua, 50)
    logout(lua)
    assert zones(lua) == {"m1440": 100, "m1442": 50}
    assert lua.eval("StatTrackerSessions.zoneNames.m1440") == "Ashenvale"
    assert lua.eval("StatTrackerSessions.zoneNames.m1442") == "Stonetalon"


def test_a_cave_counts_to_the_zone_around_it():
    lua = boot()
    wait(lua, 60)
    move(lua, "MAP = 1500", "ZONE_CHANGED_INDOORS")
    wait(lua, 40)
    logout(lua)
    assert zones(lua) == {"m1440": 100}


def test_the_continent_alone_does_not_change_the_zone_and_a_late_answer_does():
    lua = boot()
    wait(lua, 100)
    move(lua, "MAP = 1414")
    lua.execute("C_Timer.After(2, function() MAP = 1442 end)")      # seen with the recheck after 3 seconds
    wait(lua, 100)
    logout(lua)
    assert zones(lua) == {"m1440": 103, "m1442": 97}


def test_a_flight_is_travel_even_over_other_zones():
    lua = boot()
    wait(lua, 100)
    move(lua, "", "PLAYER_CONTROL_LOST")                            # the flag comes a second later
    lua.execute("C_Timer.After(1, function() TAXI = true end)")
    wait(lua, 30)
    move(lua, "MAP = 1442")
    wait(lua, 30)
    move(lua, "TAXI = false", "PLAYER_CONTROL_GAINED")
    wait(lua, 40)
    logout(lua)
    assert zones(lua) == {"m1440": 101, "taxi": 59, "m1442": 40}
    assert lua.eval("StatTrackerSessions.zoneNames.taxi") == "Travel"


def test_an_instance_is_its_own_entry_and_a_loading_screen_without_a_map_counts_nothing():
    lua = boot()
    wait(lua, 100)
    lua.execute('INSTANCE = { name = "Uldaman", id = 70 }; MAP = nil')
    lua.execute('Fire("PLAYER_ENTERING_WORLD", false, false)')
    wait(lua, 100)
    lua.execute("INSTANCE = nil")
    lua.execute('Fire("PLAYER_ENTERING_WORLD", false, false)')      # outside, the map is not there yet
    wait(lua, 20)
    move(lua, "MAP = 1440")
    wait(lua, 10)
    logout(lua)
    assert zones(lua) == {"m1440": 110, "i70": 100}
    assert lua.eval("StatTrackerSessions.zoneNames.i70") == "Uldaman"


def test_the_afk_seconds_are_counted_per_zone():
    lua = boot()
    wait(lua, 100)
    set_afk(lua, True)
    wait(lua, 30)
    move(lua, "MAP = 1442")
    wait(lua, 20)
    set_afk(lua, False)
    wait(lua, 10)
    logout(lua)
    entries = record(lua).zones
    assert (entries.m1440.time, entries.m1440.afk) == (130, 30)
    assert (entries.m1442.time, entries.m1442.afk) == (30, 20)


def test_without_an_afk_flag_the_field_is_missing_never_zero():
    lua = boot(afk=None)
    wait(lua, 100)
    logout(lua)
    assert record(lua).zones.m1440.time == 100 and record(lua).zones.m1440.afk is None


def test_the_counting_goes_on_over_a_reload():
    lua = boot()
    wait(lua, 100)
    reload_ui(lua, FILES)
    wait(lua, 100)
    logout(lua)
    assert count(lua) == 1 and zones(lua) == {"m1440": 200}


def test_a_new_login_starts_new_counters_and_keeps_the_old_record():
    lua = boot()
    wait(lua, 100)
    logout(lua)
    lua.execute("NOW = NOW + 500; MAP = 1442; FRAMES = {}; TIMERS = {}; NS = {}")
    for path in FILES:
        lua.eval("load")(path.read_text(encoding="utf-8"))("StatTracker", lua.globals().NS)
    lua.execute('Fire("ADDON_LOADED", "StatTracker"); Fire("PLAYER_ENTERING_WORLD", true, false)')
    wait(lua, 70)
    logout(lua)
    assert count(lua) == 2
    assert zones(lua, 1) == {"m1440": 100} and zones(lua, 2) == {"m1442": 70}


def test_nothing_about_the_place_is_read_at_the_logout():
    lua = boot()
    wait(lua, 100)
    lua.execute("""
        CALLS = 0
        local function counted() CALLS = CALLS + 1 end
        C_Map.GetBestMapForUnit = counted; UnitOnTaxi = counted; IsInInstance = counted; GetInstanceInfo = counted
    """)
    logout(lua)
    assert lua.globals().CALLS == 0 and zones(lua) == {"m1440": 100}


def test_secret_values_are_not_used_and_nothing_breaks():
    lua = boot()
    wait(lua, 100)
    lua.execute("function issecretvalue(v) return v == 1442 end")
    move(lua, "MAP = 1442")
    wait(lua, 100)
    logout(lua)
    assert zones(lua) == {"m1440": 200}


@pytest.mark.parametrize("broken", ["error('x')", "return { m1 = { time = 0 / 0 } }"])
def test_broken_counters_never_cost_the_record(broken):
    lua = boot()
    wait(lua, 100)
    reload_ui(lua, FILES)                                           # the record now has zones
    wait(lua, 100)
    lua.execute(f"NS.Gather.Zones = function() {broken} end")
    logout(lua)
    assert count(lua) == 1 and record(lua).stop == 1200
    assert zones(lua) == {"m1440": 180}                             # what the record had: the reading 180 seconds in


def test_a_client_without_the_map_functions_writes_the_record_without_zones():
    lua = start(files=FILES)
    wait(lua, 100)
    logout(lua)
    assert count(lua) == 1 and record(lua).zones is None


def test_a_session_file_of_a_newer_addon_is_left_alone():
    lua = boot(before=MAPS + "StatTrackerSessions = { version = 99, sessions = {} }")
    wait(lua, 100)
    logout(lua)
    assert count(lua) == 0 and lua.eval("StatTrackerSessions.zoneNames") is None


def test_the_program_ignores_the_zones_until_it_reads_them(tmp_path):
    from store import db_schema, importer
    plain = {"key": "A-B", "start": 1000, "stop": 1600}
    with_zones = dict(plain, zones={"m1440": {"time": 600, "afk": 0}})
    conn = db_schema.init_db(tmp_path / "wow_stats.db")
    try:
        result = importer.import_sessions(conn, {"version": 1, "sessions": {1: with_zones}, "zoneNames": {"m1440": "Ashenvale"}})
        assert (result.status, result.new) == ("ok", 1)
        assert importer.import_sessions(conn, {"version": 1, "sessions": {1: plain}}).new == 0
    finally:
        conn.close()


# ---------------------------------------------------------------- gathering
LOOT = r'''
SPELLNAMES = { [2366] = "Herbalism", [11993] = "Herbalism", [99] = "Herbalism", [2576] = "Mining", [8613] = "Skinning",
    [13262] = "Disenchant", [133] = "Fireball" }
C_Spell = { GetSpellName = function(id) return SPELLNAMES[id] end }
SLOTS = {}
FISHING = false
function GetNumLootItems() return #SLOTS end
function GetLootSlotType(i) return SLOTS[i].type or 1 end
function GetLootSlotLink(i) return SLOTS[i].item and ("|cff|Hitem:" .. SLOTS[i].item .. "::|h[x]|h|r") or nil end
function GetLootSlotInfo(i) return 1, "Item " .. tostring(SLOTS[i].item), SLOTS[i].count end
function GetLootSourceInfo(i) return SLOTS[i].source, 1 end
function IsFishingLoot() return FISHING end
function Cast(spell, unit) Fire("UNIT_SPELLCAST_SUCCEEDED", unit or "player", "Cast-1", spell) end
'''


def gatherer(**kwargs):
    lua = boot(before=MAPS + LOOT, **kwargs)
    wait(lua, 100)
    return lua


def loot(lua, *slots, take=True):
    """A loot window as the game shows it: ready, opened, ready again, every slot cleared (the first one twice), closed."""
    table = ", ".join('{ item = %s, count = %d, source = "%s" }' % slot for slot in slots)
    lua.execute("SLOTS = { %s }" % table)
    lua.execute('Fire("LOOT_READY"); Fire("LOOT_OPENED"); Fire("LOOT_READY")')
    if take:
        for number in [1] + list(range(1, len(slots) + 1)):
            lua.execute(f'Fire("LOOT_SLOT_CLEARED", {number})')
    lua.execute('Fire("LOOT_CLOSED"); Fire("LOOT_CLOSED")')


def gathered(lua, zone="m1440"):
    entry = record(lua).zones[zone]
    if entry.gather is None:
        return {}
    return {kind: (e.nodes, dict(e["items"].items())) for kind, e in entry.gather.items()}


def test_a_herb_counts_with_the_number_of_the_window_once():
    lua = gatherer()
    lua.execute("Cast(11993)")
    loot(lua, (3821, 6, "GameObject-1"))
    logout(lua)
    assert gathered(lua) == {"herb": (1, {3821: 6})}
    assert lua.eval("StatTrackerSessions.itemNames[3821]") == "Item 3821"


def test_another_rank_is_told_by_its_name():
    lua = gatherer()
    lua.execute("Cast(99)")
    loot(lua, (3821, 2, "GameObject-1"))
    logout(lua)
    assert gathered(lua) == {"herb": (1, {3821: 2})}


def test_one_node_harvested_twice_is_one_node():
    lua = gatherer()
    for _ in range(2):
        lua.execute("Cast(2576)")
        loot(lua, (2770, 1, "GameObject-7"), (2835, 2, "GameObject-7"))
    logout(lua)
    assert gathered(lua) == {"mine": (1, {2770: 2, 2835: 4})}


def test_skinning_counts_the_leather_and_not_the_meat_looted_before():
    lua = gatherer()
    loot(lua, (769, 1, "Creature-5"))
    lua.execute("Cast(8613)")
    loot(lua, (2318, 1, "Creature-5"))
    logout(lua)
    assert gathered(lua) == {"skin": (1, {2318: 1})}


def test_fishing_is_told_by_the_client_and_disenchanting_by_its_item_source():
    lua = gatherer()
    lua.execute("FISHING = true")
    loot(lua, (6308, 1, "GameObject-2"))
    lua.execute("FISHING = false; Cast(13262)")
    loot(lua, (10940, 5, "Item-3"))
    logout(lua)
    assert gathered(lua) == {"fish": (1, {6308: 1}), "disenchant": (1, {10940: 5})}


@pytest.mark.parametrize("before, source", [
    ("", "GameObject-1"),                           # a chest without a cast
    ("Cast(133)", "GameObject-1"),                  # another spell
    ("Cast(2366, 'party1')", "GameObject-1"),       # somebody else gathers
    ("Cast(8613)", "GameObject-1"),                 # skinning, then a chest
    ("Cast(2366); NOW = NOW + 4", "GameObject-1"),  # an old cast
])
def test_other_loot_is_no_gathering(before, source):
    lua = gatherer()
    lua.execute(before or "local _ = 1")
    loot(lua, (100, 1, source))
    logout(lua)
    assert gathered(lua) == {}


def test_a_cast_counts_for_one_window_only():
    lua = gatherer()
    lua.execute("Cast(2366)")
    loot(lua, (3821, 1, "GameObject-1"))
    loot(lua, (100, 1, "GameObject-2"))             # a chest right after
    logout(lua)
    assert gathered(lua) == {"herb": (1, {3821: 1})}


def test_what_is_left_in_the_window_counts_when_it_is_taken_later():
    lua = gatherer()
    lua.execute("Cast(2366)")
    loot(lua, (3821, 3, "GameObject-1"), take=False)
    logout_later = "NOW = NOW + 30"
    lua.execute(logout_later)
    loot(lua, (3821, 3, "GameObject-1"))
    logout(lua)
    assert gathered(lua) == {"herb": (1, {3821: 3})}


def test_money_and_unreadable_values_are_left_out():
    lua = gatherer()
    lua.execute("function issecretvalue(v) return v == 'GameObject-9' end; Cast(2366)")
    lua.execute('SLOTS = { { type = 2, count = 5, source = "GameObject-1" }, { item = 1, count = 1, source = "GameObject-9" },'
                ' { item = 2, count = 1, source = "GameObject-1" } }')
    lua.execute('Fire("LOOT_READY")')
    for number in (1, 2, 3):
        lua.execute(f'Fire("LOOT_SLOT_CLEARED", {number})')
    logout(lua)
    assert gathered(lua) == {"herb": (1, {2: 1})}


def test_gathering_survives_a_reload_and_goes_on():
    lua = gatherer()
    lua.execute("Cast(2366)")
    loot(lua, (3821, 6, "GameObject-1"))
    reload_ui(lua, FILES)
    wait(lua, 10)
    lua.execute("Cast(2366)")
    loot(lua, (3821, 4, "GameObject-2"))
    logout(lua)
    assert count(lua) == 1 and gathered(lua) == {"herb": (2, {3821: 10})}


def test_a_short_session_with_gathering_is_recorded():
    lua = boot(before=MAPS + LOOT)
    wait(lua, 20)
    lua.execute("Cast(2366)")
    loot(lua, (3821, 1, "GameObject-1"))
    logout(lua)
    assert count(lua) == 1 and gathered(lua) == {"herb": (1, {3821: 1})}


def test_a_known_spell_counts_even_without_a_name():
    lua = gatherer()
    lua.execute("Cast(1312650)")                    # no name for it in this fake
    loot(lua, (3821, 1, "GameObject-1"))
    logout(lua)
    assert gathered(lua) == {"herb": (1, {3821: 1})}


def test_a_window_that_reports_ready_again_after_a_slot_was_taken_counts_it_once():
    lua = gatherer()
    lua.execute('Cast(2366); SLOTS = { { item = 3821, count = 2, source = "GameObject-1" } }')
    for event in ('"LOOT_READY"', '"LOOT_SLOT_CLEARED", 1', '"LOOT_READY"', '"LOOT_SLOT_CLEARED", 1'):
        lua.execute(f"Fire({event})")
    logout(lua)
    assert gathered(lua) == {"herb": (1, {3821: 2})}


def harvest(lua, spell, source, *items):
    lua.execute(f"Cast({spell})")
    loot(lua, *[(item, count, source) for item, count in items])


@pytest.mark.parametrize("thumb", [1312650, 77])          # 77: another id with the same name
def test_the_duplicate_and_its_original_are_one_node(thumb):
    lua = gatherer()
    lua.execute('SPELLNAMES[1312650] = "Green Thumb"; SPELLNAMES[77] = "Green Thumb"')
    harvest(lua, thumb, "GameObject-1", (3821, 4))
    wait(lua, 30)
    harvest(lua, 2366, "GameObject-2", (999, 1), (3821, 3))      # the bonus item comes first
    wait(lua, 5)
    harvest(lua, 2366, "GameObject-3", (3821, 2))                # the next plant counts again
    logout(lua)
    assert gathered(lua) == {"herb": (2, {3821: 9, 999: 1})}


@pytest.mark.parametrize("between, item", [
    ("NOW = NOW + 121", 3821),                                   # too late
    ('MAP = 1442; Fire("ZONE_CHANGED_NEW_AREA")', 3821),         # another zone
    ("local _ = 1", 555),                                        # another herb
])
def test_a_harvest_that_is_not_the_original_counts_its_node(between, item):
    lua = gatherer()
    harvest(lua, 1312650, "GameObject-1", (3821, 4))
    lua.execute(between)
    harvest(lua, 2366, "GameObject-2", (item, 1))
    logout(lua)
    nodes = sum(e.gather.herb.nodes for _, e in record(lua).zones.items() if e.gather)
    assert nodes == 2
