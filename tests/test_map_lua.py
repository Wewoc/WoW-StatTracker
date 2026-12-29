# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
# Runs StatTrackerMap.lua (the map window and its button) with the other files of the addon in an embedded Lua (lupa) against a faked game:
# what is drawn where and in which color, the two looks, the choices, the mouse and what the window leaves unchanged. Skipped without lupa.

import pytest

from test_gather_lua import GATHER, LOOT, MAPS
from test_live_lua import LIVE, WINDOW, WINDOW_STUBS
from test_sessions_lua import SESSIONS, start, wait

pytest.importorskip("lupa")

DETAILS = SESSIONS.parent / "StatTrackerDetails.lua"
MAP = SESSIONS.parent / "StatTrackerMap.lua"
FILES = (LIVE, WINDOW, SESSIONS, GATHER, DETAILS, MAP)
FIT = 701.4 / 1000                                          # the faked pictures are 1000 x 500, fitted into 701.4 x 467.6

# textures that remember what was set on them, the measures of a frame and the mouse over it
DRAW = r'''
local plain = CreateFrame
function CreateFrame(...)
    local f = plain(...)
    f.textures = {}
    function f:CreateTexture(name, layer)
        local t = { layer = layer }
        function t:SetTexture(v) self.file = v end
        function t:SetTexCoord(a, b, c, d) self.coord = { a, b, c, d } end
        function t:SetVertexColor(r, g, b) self.color = { r, g, b } end
        function t:SetDesaturated(v) self.grey = v end
        function t:SetBlendMode(v) self.blend = v end
        function t:ClearAllPoints() end
        function t:SetPoint(p, rel, relp, x, y) self.at = { p, x, y } end
        function t:SetWidth(w) self.width = w end
        function t:SetHeight(h) self.height = h end
        function t:Show() self.shown = true end
        function t:Hide() self.shown = false end
        self.textures[#self.textures + 1] = t
        return t
    end
    function f:CreateLine(name, layer)
        local l = { layer = layer }
        function l:SetColorTexture(r, g, b, a) self.color = { r, g, b, a }; DRAWN = (DRAWN or 0) + 1 end
        function l:SetThickness(v) self.thickness = v end
        function l:SetStartPoint(p, rel, x, y) self.from = { x, -y } end
        function l:SetEndPoint(p, rel, x, y) self.to = { x, -y } end
        function l:Show() self.shown = true end
        function l:Hide() self.shown = false end
        self.lines = self.lines or {}
        self.lines[#self.lines + 1] = l
        return l
    end
    function f:IsMouseOver() return MOUSE ~= nil end
    function f:GetLeft() return 0 end
    function f:GetTop() return 1000 end
    function f:GetWidth() return self.width end
    function f:GetHeight() return self.height end
    return f
end
function GetCursorPosition() return MOUSE[1], 1000 - MOUSE[2] end
C_Map.GetMapInfoAtPosition = function(map, x, y) if x < 0.5 then return { mapID = 1442, name = "Stonetalon" } end return { mapID = 1, name = "Sea" } end
'''

SAVED = r'''
StatTrackerSessions = { version = 1, sessions = {
    { key = "Alice-Realm", start = 100, stop = 200, zones = { m1442 = { time = 900, afk = 0, gather = { mine = { nodes = 1, items = { [9] = 4 } } } },
                                                             m1456 = { time = 100, afk = 0 }, m1446 = { time = 3600, afk = 0 }, taxi = { time = 50 } } },
    { key = "Bob-Realm", start = 100, stop = 200, zones = { m1443 = { time = 7777, afk = 0 } } } },
    zoneNames = { m1442 = "Stonetalon", m1446 = "Tanaris", m1456 = "Thunder Bluff" }, itemNames = { [9] = "Copper Ore" },
    zonePlaces = {
        m1442 = { map = 1414, rect = { 0.1, 0.2, 0.3, 0.4 }, area = { file = 42, texX = 0.5, texY = 0.75, left = 0.1, top = 0.2, width = 0.3, height = 0.4 } },
        m1446 = { map = 1415, rect = { 0, 1, 0, 1 }, area = { file = 46, texX = 1, texY = 1, left = 0, top = 0, width = 1, height = 1 } },
        m1456 = { map = 1414, rect = { 0.4, 0.6, 0.2, 0.4 } },
        m1443 = { map = 1414, rect = { 0, 1, 0, 1 }, area = { file = 43, texX = 1, texY = 1, left = 0, top = 0, width = 1, height = 1 } } },
    maps = { [1414] = { name = "Kalimdor", width = 1000, height = 500, tileWidth = 512, tileHeight = 512, tiles = { 11, 12 } },
             [1415] = { name = "Eastern", width = 1000, height = 500, tileWidth = 512, tileHeight = 512, tiles = { 21, 22 } } } }
'''


def boot(extra=SAVED, total=True):
    lua = start(files=FILES, before=WINDOW_STUBS + MAPS + LOOT + DRAW + extra)
    wait(lua, 10)
    lua.execute("NS.Map.Open()")
    if total:
        click(lua, "viewButton")
        if "[1414]" in extra:
            choose(lua, "* Kalimdor")                          # the window starts on the continent with the most time
    return lua


def click(lua, name):
    lua.execute(f"local b = NS.Map.window.{name}; b.scripts.OnClick(b)")


def entries(lua):
    return [b.text for b in lua.eval("NS.Map.window.list.entries").values() if b.shown]


def choose(lua, name):
    click(lua, "continentButton")
    lua.execute(f"for _, b in ipairs(NS.Map.window.list.entries) do if b.shown and b.text == '{name}' then b.scripts.OnClick(b) end end")


def choices(lua):
    return [b.text for b in lua.eval("NS.Map.window.choices.entries").values() if b.shown]


def show(lua, name):
    """Picks what the map shows from the list of the button."""
    click(lua, "metricButton")
    assert name in choices(lua)
    lua.execute(f"for _, b in ipairs(NS.Map.window.choices.entries) do if b.shown and b.text == '{name}' then b.scripts.OnClick(b) end end")


def drawn(lua, layer):
    out = []
    for t in lua.eval("NS.Map.window.canvas.textures").values():
        if t.shown and t.layer == layer:
            out.append(t)
    return out


def rgb(t):
    return tuple(round(v, 2) for v in t.color.values())


def files(lua, layer="ARTWORK"):
    return sorted({t.file for t in drawn(lua, layer)})


def test_the_continent_is_drawn_in_grey_cut_to_its_size_and_dark_at_first():
    lua = boot()
    tiles = drawn(lua, "BACKGROUND")
    assert [t.file for t in tiles] == [11, 12] and all(t.grey and rgb(t) == (0.35, 0.35, 0.35) for t in tiles)
    assert list(tiles[1].coord.values()) == pytest.approx([0, 488 / 512, 0, 500 / 512])
    assert (tiles[1].width, tiles[1].at[2]) == (pytest.approx(488 * FIT), pytest.approx(512 * FIT))
    assert (lua.eval("NS.Map.window.width"), lua.eval("NS.Map.window.height")) == (pytest.approx(721.4), pytest.approx(56 + 500 * FIT + 26))


def test_a_zone_is_lit_where_it_lies_and_colored_by_its_share_of_the_longest():
    lua = boot()
    lit = drawn(lua, "ARTWORK")
    assert len(lit) == 2 and {t.file for t in lit} == {42} and all(t.blend == "ADD" and t.grey for t in lit)    # not the zone of Bob
    t = lit[0]
    assert list(t.coord.values()) == [0, 0.5, 0, 0.75]
    assert list(t.at.values()) == ["TOPLEFT", pytest.approx(100 * FIT), pytest.approx(-100 * FIT)]
    assert (t.width, t.height) == (pytest.approx(300 * FIT), pytest.approx(200 * FIT))
    assert rgb(t) == (1.0, 0.55, 0.04)                       # 900 of 3600 seconds: the root is one half, orange
    choose(lua, "* Eastern")
    assert lua.eval("NS.Map.window.continentButton.text") == "Eastern" and files(lua) == [46]
    assert rgb(drawn(lua, "ARTWORK")[0]) == (0.78, 0.08, 0.08)


def test_a_zone_without_a_picture_is_a_dot_in_the_middle_of_its_place():
    lua = boot()
    (dot,) = drawn(lua, "OVERLAY")
    assert list(dot.at.values()) == ["CENTER", pytest.approx(500 * FIT), pytest.approx(-150 * FIT)]
    assert dot.width == pytest.approx(10 + 12 * (100 / 3600) ** 0.5) and dot.file.endswith("TempPortraitAlphaMask")


def test_the_light_look_is_kept_and_adds_more_light_on_the_bright_ground():
    lua = boot()
    assert lua.eval("NS.Map.window.lookButton.text") == "Dark"
    click(lua, "lookButton")
    assert lua.eval("NS.Map.window.lookButton.text") == "Light" and len(drawn(lua, "ARTWORK")) == 5
    assert rgb(drawn(lua, "BACKGROUND")[0]) == (1, 1, 1) and lua.eval("StatTrackerUI.settings.map.light") is True
    click(lua, "lookButton")
    assert len(drawn(lua, "ARTWORK")) == 2 and lua.eval("StatTrackerUI.settings.map.light") is False


def test_the_position_is_kept_with_the_look():
    lua = boot()
    click(lua, "lookButton")
    lua.execute("local w = NS.Map.window; w:ClearAllPoints(); w:SetPoint('TOPLEFT', UIParent, 'TOPLEFT', 40, -50); w.scripts.OnDragStop(w)")
    s = lua.eval("StatTrackerUI.settings.map")
    assert (s.point, s.rel, s.x, s.y, s.light) == ("TOPLEFT", "TOPLEFT", 40, -50, True)


def test_the_list_offers_the_time_the_flights_both_and_what_was_gathered():
    lua = boot()
    button = lambda: lua.eval("NS.Map.window.metricButton.text")
    assert button() == "Time"
    show(lua, "Ore")
    assert choices(lua) == ["Time", "Flights", "Time + flights", "Ore"] and lua.eval("NS.Map.window.choices:IsShown()") is False
    assert button() == "Ore" and files(lua) == [42] and drawn(lua, "OVERLAY") == []
    assert rgb(drawn(lua, "ARTWORK")[0]) == (0.78, 0.08, 0.08)          # the most ore: red
    show(lua, "Time")
    assert button() == "Time" and files(lua) == [42]


def test_session_shows_only_this_session_and_leaves_a_gone_choice():
    lua = boot()
    show(lua, "Ore")
    assert lua.eval("NS.Map.window.viewButton.text") == "Total"
    click(lua, "viewButton")
    assert lua.eval("NS.Map.window.viewButton.text") == "Session"
    assert lua.eval("NS.Map.window.metricButton.text") == "Time" and files(lua) == [] and drawn(lua, "OVERLAY") == []


def hover(lua, x, y):
    lua.execute(f"MOUSE = {{ {x}, {y} }}; local w = NS.Map.window; w.scripts.OnUpdate(w)")
    return (lua.eval("TIP[1]"), lua.eval("TIP[2]"), lua.eval("TIP.shown"))


def test_the_mouse_names_the_zone_under_it_and_its_figure():
    lua = boot()
    assert hover(lua, 100, 100) == ("Stonetalon", "15m", True)
    assert hover(lua, 351, 106)[:2] == ("Thunder Bluff", "1m")              # the dot lies over the sea
    assert hover(lua, 600, 300)[:2] == ("Sea", "-")
    show(lua, "Ore")
    assert hover(lua, 100, 100)[:2] == ("Stonetalon", "Ore 4")
    lua.execute("MOUSE = nil; local w = NS.Map.window; w.scripts.OnUpdate(w)")
    assert lua.eval("TIP.shown") is False


def test_the_button_of_the_live_window_opens_and_closes_the_map():
    lua = start(files=FILES, before=WINDOW_STUBS + MAPS + LOOT + DRAW + SAVED)
    wait(lua, 10)
    lua.execute("NS.Live.OpenWindow()")
    assert lua.eval("NS.Live.window.map.text") == "Map" and lua.eval("NS.Map.window") is None
    lua.execute("local b = NS.Live.window.map; b.scripts.OnClick(b)")
    assert lua.eval("NS.Map.window:IsShown()") is True and lua.eval("NS.Map.window.title.text") == "StatTracker - Map: Alice-Realm"
    lua.execute("local b = NS.Live.window.map; b.scripts.OnClick(b)")
    assert lua.eval("NS.Map.window:IsShown()") is False


def test_without_map_data_the_window_says_so_and_nothing_is_changed():
    lua = boot("")
    assert lua.eval("NS.Map.window.foot.text") == "No map data recorded yet." and drawn(lua, "ARTWORK") == []
    assert lua.eval("NS.Map.window.continentButton.text") == "-"
    assert not [line for line in map(str, lua.eval("CHAT").values()) if "error" in line]
    lua = boot()
    before = lua.eval("Serialize(StatTrackerSessions.zonePlaces)") + lua.eval("Serialize(StatTrackerSessions.sessions[1])")
    click(lua, "continentButton")
    click(lua, "metricButton")
    assert lua.eval("Serialize(StatTrackerSessions.zonePlaces)") + lua.eval("Serialize(StatTrackerSessions.sessions[1])") == before


def test_the_open_window_is_drawn_again_and_a_closed_one_is_not():
    lua = boot()
    lua.execute("StatTrackerSessions.zonePlaces.m1442.area.file = 77")
    wait(lua, 10)
    assert files(lua) == [77]
    lua.execute("local c = NS.Map.window.close; c.scripts.OnClick(c); StatTrackerSessions.zonePlaces.m1442.area.file = 88")
    wait(lua, 600)
    assert files(lua) == [77] and lua.eval("NS.Map.window:IsShown()") is False


def test_the_texts_stay_ascii():
    assert MAP.read_text(encoding="utf-8").isascii()


def test_the_look_still_switches_without_saved_settings():
    lua = boot()
    lua.execute("StatTrackerUI.settings = nil")
    click(lua, "lookButton")
    assert lua.eval("NS.Map.window.lookButton.text") == "Light" and len(drawn(lua, "ARTWORK")) == 5


def test_a_choice_that_the_session_does_not_have_falls_back_to_the_time():
    lua = boot()
    lua.execute("StatTrackerSessions.zonePlaces.m1440 = { map = 1414, rect = { 0, 1, 0, 1 }, "
                "area = { file = 45, texX = 1, texY = 1, left = 0, top = 0, width = 1, height = 1 } }")
    show(lua, "Ore")
    click(lua, "viewButton")                                    # this session: time in Ashenvale, no ore
    assert lua.eval("NS.Map.window.metricButton.text") == "Time" and files(lua) == [45]


def test_a_zone_without_a_place_does_not_set_the_scale():
    lua = boot(SAVED.replace("m1446 = { map = 1415", "other = { map = 1415"))
    assert rgb(drawn(lua, "ARTWORK")[0]) == (0.78, 0.08, 0.08)     # Stonetalon is the longest of those with a place


# the game knows more continents than have data: one more with a picture, a second "Eastern" and one without a picture
GAME = r'''
MAPINFO[1415] = { name = "Eastern", mapType = 2, parentMapID = 947 }
MAPINFO[113] = { name = "Northrend", mapType = 2, parentMapID = 947 }
MAPINFO[1208] = { name = "Eastern", mapType = 2, parentMapID = 947 }
MAPINFO[999] = { name = "Nowhere", mapType = 2, parentMapID = 947 }
C_Map.GetMapArtLayers = function(id) if id == 999 then return {} end return { { layerWidth = 3840, layerHeight = 2560, tileWidth = 256, tileHeight = 256 } } end
C_Map.GetMapArtLayerTextures = function(id) local t = {} for i = 1, 150 do t[i] = id * 1000 + i end return t end
'''


def test_the_list_names_every_continent_of_the_game_those_with_time_first():
    lua = boot(SAVED + GAME)
    click(lua, "continentButton")
    assert lua.eval("NS.Map.window.list:IsShown()") is True
    assert entries(lua) == ["* Eastern", "* Kalimdor", "Northrend"]          # one "Eastern", none without a picture
    click(lua, "continentButton")
    assert lua.eval("NS.Map.window.list:IsShown()") is False


def test_a_continent_never_visited_is_asked_from_the_game_and_fitted_into_the_same_space():
    lua = boot(SAVED + GAME)
    choose(lua, "Northrend")
    assert lua.eval("NS.Map.window.list:IsShown()") is False and lua.eval("NS.Map.window.continentButton.text") == "Northrend"
    tiles = drawn(lua, "BACKGROUND")
    assert len(tiles) == 150 and tiles[0].file == 113001 and drawn(lua, "ARTWORK") == []
    assert (lua.eval("NS.Map.window.canvas.width"), lua.eval("NS.Map.window.canvas.height")) == (pytest.approx(701.4), pytest.approx(467.6))
    assert tiles[0].width == pytest.approx(256 * 701.4 / 3840)
    assert lua.eval("StatTrackerSessions.maps[113]") is None                   # nothing is saved


def test_without_a_choice_the_continent_with_the_most_time_is_shown():
    lua = boot(SAVED, total=False)
    lua.execute("NS.Map.window.list:Hide()")
    lua.execute("local b = NS.Map.window.viewButton; b.scripts.OnClick(b)")
    choose(lua, "* Kalimdor")
    assert lua.eval("NS.Map.window.continentButton.text") == "Kalimdor"


def test_the_mouse_over_the_open_list_names_no_zone_and_closing_closes_the_list():
    lua = boot()
    click(lua, "continentButton")
    assert hover(lua, 100, 100)[0] is None
    lua.execute("local c = NS.Map.window.close; c.scripts.OnClick(c)")
    assert lua.eval("NS.Map.window.list:IsShown()") is False


def test_many_continents_stand_in_columns():
    many = "".join(f'MAPINFO[{n}] = {{ name = "C{n:02}", mapType = 2, parentMapID = 947 }}\n' for n in range(10, 35))
    lua = boot(SAVED + GAME + many)
    click(lua, "continentButton")
    assert len(entries(lua)) == 28
    assert (lua.eval("NS.Map.window.list.width"), lua.eval("NS.Map.window.list.height")) == (12 + 2 * 190, 12 + 16 * 18)


def test_the_map_starts_on_the_continent_with_the_most_time_not_the_first_by_name():
    # the session has no time on a map, so the list starts on "Eastern"; a new window on the total must pick by time
    lua = start(files=FILES, before=WINDOW_STUBS + MAPS + LOOT + DRAW + SAVED.replace("time = 900,", "time = 9000,"))
    wait(lua, 10)
    lua.execute("local d = NS.Details.Table; NS.Details.Table = function() return d(true) end; NS.Map.Open()")
    assert lua.eval("NS.Map.window.continentButton.text") == "Kalimdor"


def test_a_shorter_list_hides_the_entries_that_are_left_over():
    lua = boot(SAVED + GAME)
    click(lua, "continentButton")
    click(lua, "continentButton")
    lua.execute("NS.Gather.Continents = function() return {} end")
    click(lua, "continentButton")
    assert entries(lua) == ["* Eastern", "* Kalimdor"]


def shown_name(lua):
    return lua.eval("NS.Map.window.continentButton.text")


def test_without_any_time_the_continent_the_character_stands_on_is_shown():
    lua = boot(SAVED + GAME, total=False)                      # this session: Ashenvale, which has no place in the saved data
    assert shown_name(lua) == "Kalimdor"                       # not "Eastern", the first of the list


def test_where_the_character_stands_is_found_by_name_when_its_map_was_left_out():
    lua = boot(SAVED + GAME + 'MAPINFO[1416] = { name = "Northrend", mapType = 2, parentMapID = 947 }\nMAPINFO[1440].parentMapID = 1416\n', total=False)
    assert shown_name(lua) == "Northrend"                      # 113 is listed, the character is on 1416


def test_the_start_follows_the_view_until_a_continent_is_chosen():
    lua = boot(SAVED + GAME, total=False)
    click(lua, "viewButton")
    assert shown_name(lua) == "Eastern"                        # the most time
    choose(lua, "Northrend")
    click(lua, "viewButton")
    click(lua, "viewButton")
    assert shown_name(lua) == "Northrend"
