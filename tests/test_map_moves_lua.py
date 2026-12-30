# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
# The movement in the map window (StatTrackerMap.lua with Moves.Walked of StatTrackerMoves.lua) against a faked game: where the blocks lie,
# their color and strength, the limit of their number, the total view and the strength button. Skipped without lupa.

import pytest

from test_map_lua import DRAW, FILES, SAVED, choose, click, drawn, files, show
from test_sessions_lua import SESSIONS, start, wait
from test_gather_lua import LOOT, MAPS
from test_live_lua import WINDOW_STUBS

pytest.importorskip("lupa")

MOVES = SESSIONS.parent / "StatTrackerMoves.lua"
W, H = 701.4, 350.7                                          # the faked picture is 1000 x 500
TEXTURE = """
local made = CreateFrame
function CreateFrame(...)
    local f = made(...)
    local create = f.CreateTexture
    function f:CreateTexture(name, layer)
        local t = create(self, name, layer)
        function t:SetDrawLayer(l) self.layer = l end
        function t:SetColorTexture(r, g, b, a) self.rgba = { r, g, b, a }; PAINTED = (PAINTED or 0) + 1 end
        return t
    end
    return f
end
"""


def saved(chars):
    return SAVED + 'StatTrackerMoves = { version = 1, source = "1-000001", art = {}, chars = { %s } }' % chars


# m1442 lies at x 0.1..0.2, y 0.3..0.4 of the continent; a zone map of 200 x 133 cells
ALICE = '["Alice-Realm"] = { ["m1442:200x133"] = { foot = "0,0,1;199,132,4", mount = "0,0,3" } }, ["Bob-Realm"] = { ["m1442:200x133"] = { foot = "100,60,9" } }'


def boot(chars=ALICE, continent="* Kalimdor"):
    lua = start(files=FILES + (MOVES,), before=WINDOW_STUBS + MAPS + LOOT + DRAW + TEXTURE + saved(chars))
    wait(lua, 10)
    lua.execute("NS.Map.Open()")
    show(lua, "Movement")
    choose(lua, continent)
    return lua


def blocks(lua):
    out = []
    for t in lua.eval("NS.Map.window.canvas.textures").values():
        if t.shown and t.rgba is not None:
            out.append((t.at[2], -t.at[3], t.width, [round(v, 3) for v in t.rgba.values()]))
    return sorted(out)


def test_the_blocks_lie_in_the_zone_and_show_only_this_character():
    lua = boot()
    found = blocks(lua)
    assert [(b[0], b[1], b[2]) for b in found] == [(int(.1 * W / 4) * 4, int((.3 + .1 * .5 / 133) * H / 4) * 4, 4),
                                                  (int((.1 + .1 * 199.5 / 200) * W / 4) * 4, int((.3 + .1 * 132.5 / 133) * H / 4) * 4, 4)]
    assert len(found) == 2 and files(lua) == [] and drawn(lua, "BACKGROUND")        # the grey map, no lit zone


def test_equal_time_gets_equal_color_and_the_most_walked_the_full_strength():
    lua = boot()
    first, second = blocks(lua)
    assert first[3] == second[3] and first[3][3] == 0.55            # 1 s on foot + 3 s on the mount = 4 s, like the other
    click(lua, "strengthButton")
    assert blocks(lua)[0][3][3] == 0.7 and lua.eval("NS.Map.window.strengthButton.text") == "Strength 3"
    click(lua, "strengthButton")
    assert blocks(lua)[0][3][3] == 0.4 and lua.eval("StatTrackerUI.settings.map.strength") == 1


def test_a_less_walked_block_is_fainter():
    lua = boot('["Alice-Realm"] = { ["m1442:200x133"] = { foot = "0,0,1;199,132,100" } }')
    first, second = blocks(lua)
    assert first[3][3] < second[3][3] and first[3][1] > second[3][1]          # yellow has more green than red has


def test_the_view_is_the_total_and_the_other_choices_get_their_button_back():
    lua = boot()
    text = lambda: (lua.eval("NS.Map.window.viewButton.text"), lua.eval("NS.Map.window.strengthButton:IsShown()"))
    assert text() == ("Total", True)
    click(lua, "viewButton")
    assert text() == ("Total", True) and len(blocks(lua)) == 2
    show(lua, "Time")
    assert text() == ("Session", False) and blocks(lua) == []


def test_many_blocks_become_larger_ones():
    cells = ";".join(f"{x},{y},1" for x in range(0, 200, 2) for y in range(0, 133, 3))
    lua = boot('["Alice-Realm"] = { ["m1446:200x133"] = { foot = "%s" } }' % cells, continent="* Eastern")
    found = blocks(lua)
    assert 0 < len(found) <= 1500 and found[0][2] > 4


def test_without_movement_the_window_says_so():
    lua = boot("")
    assert blocks(lua) == [] and lua.eval("NS.Map.window.foot.text").startswith("No movement on this continent yet.")


def test_it_is_drawn_again_only_after_a_change():
    lua = boot()
    lua.execute("PAINTED = 0")
    wait(lua, 30)
    assert lua.globals().PAINTED == 0


def test_text_that_is_no_cell_list_and_another_grid_are_left_out():
    lua = boot('["Alice-Realm"] = { ["m1442:100x60"] = { foot = "1,1,5" }, ["m1442:200x133"] = { foot = 7 }, junk = 3 }')
    assert blocks(lua) == []


def test_moving_the_window_keeps_the_strength():
    lua = boot()
    click(lua, "strengthButton")
    lua.execute("local w = NS.Map.window; w.GetPoint = function() return 'CENTER', nil, 'CENTER', 1, 2 end; w.scripts.OnDragStop(w)")
    assert (lua.eval("StatTrackerUI.settings.map.x"), lua.eval("StatTrackerUI.settings.map.strength")) == (1, 3)


def test_after_a_change_of_the_record_it_is_drawn_again():
    lua = boot()
    lua.execute('SlashCmdList.STATMOVES("reset confirm")')
    wait(lua, 6)
    assert blocks(lua) == []


# ------------------------------------------------------------------ one zone large

ART = """StatTrackerMoves.art.m1442 = { width = 1000, height = 500, tileWidth = 512, tileHeight = 512, tiles = { 71, 72 },
    explored = { a = { x = 100, y = 50, w = 300, h = 200, files = { 81 } } } }"""
CLICK = "local w = NS.Map.window; w.scripts.OnMouseDown(w); w.scripts.OnMouseUp(w, 'LeftButton')"


def zoomable(chars=ALICE):
    lua = boot(chars)
    lua.execute(ART)
    lua.execute("local c = NS.Map.window.canvas; c.GetEffectiveScale = function() return 1 end")
    return lua


def mouse(lua, x, y):
    lua.execute(f"MOUSE = {{ {x}, {y} }}")
    lua.execute(CLICK)


def shown_parts(lua):
    return [(t.file, t.layer, [round(v, 3) for v in t.coord.values()], round(t.width, 1))
            for t in lua.eval("NS.Map.window.canvas.textures").values() if t.shown and t.file is not None]


def back(lua):
    return lua.eval("NS.Map.window.backButton:IsShown()")


def test_a_click_on_a_way_shows_its_zone_large_and_back_leads_to_the_continent():
    lua = zoomable()
    first = blocks(lua)[0]
    assert not back(lua)
    mouse(lua, first[0] + 2, first[1] + 2)
    assert back(lua) and [p[0] for p in shown_parts(lua)] == [71, 72, 81]
    found = blocks(lua)
    assert (found[0][0], found[0][1]) == (0, 0) and found[-1][0] > 690       # the ways now span the whole picture
    assert lua.eval("NS.Map.window.foot.text").startswith("Yellow little, red much. All recorded ways.")
    click(lua, "backButton")
    assert not back(lua) and [p[0] for p in shown_parts(lua)] == [11, 12] and blocks(lua)[0][:2] == first[:2]


def test_a_discovered_part_uses_only_its_share_of_the_file():
    lua = zoomable()
    mouse(lua, *[v + 2 for v in blocks(lua)[0][:2]])
    part = shown_parts(lua)[-1]
    assert part == (81, "BORDER", [0, round(300 / 512, 3), 0, round(200 / 256, 3)], round(300 * 0.7014, 1))


def test_a_click_on_the_ground_of_a_zone_without_a_picture_stays():
    lua = zoomable()
    mouse(lua, 600, 100)                                     # the game names the map 1 there: nothing saved for it
    assert not back(lua)


def test_dragging_the_window_is_no_click_and_another_choice_leaves_the_zone():
    lua = zoomable()
    x, y = [v + 2 for v in blocks(lua)[0][:2]]
    lua.execute(f"MOUSE = {{ {x}, {y} }}")
    lua.execute("local w = NS.Map.window; w.scripts.OnMouseDown(w); w.scripts.OnDragStart(w); w.scripts.OnMouseUp(w, 'LeftButton')")
    assert not back(lua)
    mouse(lua, x, y)
    show(lua, "Time")
    assert not back(lua)
    show(lua, "Movement")
    assert not back(lua)


def test_another_continent_leaves_the_zone():
    lua = zoomable()
    mouse(lua, *[v + 2 for v in blocks(lua)[0][:2]])
    choose(lua, "* Eastern")
    assert not back(lua) and [p[0] for p in shown_parts(lua)] == [21, 22]


def test_a_zone_shown_large_has_only_its_own_ways():
    lua = zoomable('["Alice-Realm"] = { ["m1442:200x133"] = { foot = "0,0,1" }, ["m1456:200x133"] = { foot = "100,66,1" } }')
    assert len(blocks(lua)) == 2
    mouse(lua, *[v + 2 for v in blocks(lua)[0][:2]])
    assert back(lua) and len(blocks(lua)) == 1


def test_a_reused_texture_of_the_zone_picture_gets_its_layer_again():
    lua = zoomable()
    mouse(lua, *[v + 2 for v in blocks(lua)[0][:2]])
    lua.execute("for _, t in pairs(NS.Map.window.canvas.textures) do if t.layer == 'BORDER' or t.layer == 'BACKGROUND' then t.layer = 'ARTWORK' end end")
    click(lua, "backButton")
    mouse(lua, *[v + 2 for v in blocks(lua)[0][:2]])
    assert [p[1] for p in shown_parts(lua)] == ["BACKGROUND", "BACKGROUND", "BORDER"]
