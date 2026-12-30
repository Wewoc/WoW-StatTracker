-- SPDX-License-Identifier: GPL-3.0-or-later
-- Copyright (C) 2026 Wewoc (github.com/wewoc)
-- StatTrackerMap.lua (Retail and WoW Forever)
-- The map window of the logged-in character, opened by the button "Map" of the live window: a continent in grey with the visited zones lit
-- up from yellow (little) to red (much), by the time there or by the pieces of one kind of gathering, of this session or of everything
-- counted. The numbers are those of the details window (Details.Table); where a zone lies and what it looks like is what
-- StatTrackerSessions.lua saved (zonePlaces, maps). It changes no counted data; only position and look are kept in
-- StatTrackerUI.settings.map = { point, rel, x, y, light, strength }.
--   * "Movement" shows where the character walked (Moves.Walked), coarse: blocks of a few pixels, at most MAX_BLOCKS of them, always of
--     everything recorded; the strength button (three levels) says how much of the map stays visible under them;
--   * a click on a zone there (or on a way) shows that zone large, with the picture the recording saved (the ground and what was
--     discovered) and the ways on it; the button "Back", another continent or another choice leads back;
--   * every button names what is shown now; a click switches (session or total, dark or light) or opens a list;
--   * the game can only add the highlight pictures as light: the dark ground (default) keeps the colors apart, the light one is the other look;
--   * the list of the continent button names every continent of the game (Gather.Continents), those with recorded time first and marked
--     with "*"; of several maps of one name only those with data are listed (else one);
--     until one is chosen there, the continent with the most time is shown, without any time the one the character stands on;
--   * every picture is fitted into the same space, whatever its size (Retail's are far larger than Forever's);
--   * a zone without a picture (a capital) is a dot in the middle of its place; zones without a place (instances, travel) are not shown;
--   * what is shown is chosen from a list: the time, the flights (lines on the grey map), both, or a kind of gathering that has pieces;
--     the lines are the ways StatTrackerGather.lua recorded (Sessions.Flown), the more often flown the thicker, after the landing;
--   * the mouse over a zone names it and its figure; "-" is nothing there; with the flights alone it only names the zone;
--   * while it is shown it is drawn again every few seconds; closed, nothing runs.

local ADDON, ns = ...
local Live = type(ns) == "table" and ns.Live
local Details = type(ns) == "table" and ns.Details
if type(Live) ~= "table" or type(Details) ~= "table" then return end
local Map = {}
ns.Map = Map

local BOX_W, BOX_H = 701.4, 467.6         -- the space of the continent picture, whatever its size
local LIST_ROWS, LIST_W, ROW_H = 16, 190, 18
local TOP, PAD, BOTTOM = 56, 10, 26
local LIGHT_LAYERS, DARK_LAYERS = 5, 2    -- how often a highlight picture is added on itself
local DARK_SHADE = 0.35                   -- the brightness of the ground of the dark look
local ZONE_SHADE = 0.55                   -- the same for one zone: its picture is darker itself
local DOT_SMALL, DOT_LARGE = 10, 22
local LINE_COLOR = { 0.45, 0.8, 1, 0.9 }  -- light blue: apart from the yellow to red of the zones
local LINE_THIN, LINE_THICK, LINE_STEP = 2, 5, 0.5
local LINE_MIN = 4                        -- a piece of a line is at least this long: fewer pieces, no visible difference
local CHOICE_X, CHOICE_W = 288, 120       -- the button of what is shown and its list
local CIRCLE = "Interface\\CharacterFrame\\TempPortraitAlphaMask"
local REFRESH = 5
local BLOCK, MAX_BLOCKS = 4, 1500         -- the side of a block of movement in pixels, doubled until there are few enough
local STRENGTHS, FAINT = { 0.4, 0.55, 0.7 }, 0.2      -- how solid the most walked block is, and the least walked one
local ANCHORS = { TOPLEFT = true, LEFT = true, BOTTOMLEFT = true, TOP = true, CENTER = true, BOTTOM = true, TOPRIGHT = true, RIGHT = true,
    BOTTOMRIGHT = true }

local Tr, Say = Live.Tr, Live.Say
local function Have(fn) return type(fn) == "function" end
local function Finite(x) return type(x) == "number" and x == x and x ~= math.huge and x ~= -math.huge end
local function Try(obj, method, ...)
    if obj and Have(obj[method]) then pcall(obj[method], obj, ...) end
end

local win
local all = false                         -- false: this session, true: everything counted
local metric = "time"                     -- or "flights", "both" (time and flights) or a kind of gathering
local continent                           -- the shown map id
local chosen                              -- the one picked from the list, or nil: the window decides
local tiles, glows, dots, lines = {}, {}, {}, {}
local linesOf                             -- what the lines show, nil: nothing
local moved, movedOf, movedAny = {}, nil, false        -- the blocks of movement and what they show
local zoomed                              -- "m<id>": the zone shown large, nil: the continent
local spots, drawnParts, dragged = {}, {}, false      -- the drawn blocks for a click, the textures of the zone picture
local view = { zones = {}, dots = {} }    -- what is drawn, for the mouse
local hovered
local art_of = {}                         -- [map id] = picture or false, asked once per start
local tickGen = 0

-- ---------------------------------------------------------------------------------------------------- the data

local function Saved()
    return type(StatTrackerSessions) == "table" and StatTrackerSessions or {}
end

local function Table(name)
    local t = Saved()[name]
    return type(t) == "table" and t or {}
end

local function Good(art)
    return type(art) == "table" and type(art.tiles) == "table" and Finite(art.width) and art.width > 0 and Finite(art.height)
        and art.height > 0 and Finite(art.tileWidth) and art.tileWidth > 0 and Finite(art.tileHeight) and art.tileHeight > 0
end

-- The picture of a continent: the saved one, else asked from the game; or nil.
function Map.Art(id)
    local saved = Table("maps")[id]
    if Good(saved) then return saved end
    if art_of[id] == nil then
        local gather = ns.Gather
        local ok, art = false, nil
        if type(gather) == "table" and Have(gather.Art) then ok, art = pcall(gather.Art, id) end
        art_of[id] = ok and Good(art) and art or false
    end
    return art_of[id] or nil
end

-- The continents to choose from: { { id, name, seconds } }, those with time in the shown view first, then by name.
function Map.Continents(data)
    local seconds, places = {}, Table("zonePlaces")
    for zone, row in pairs(data and data.zones or {}) do
        local place = places[zone]
        if type(place) == "table" and place.map and Finite(row.seconds) and row.seconds > 0 then
            seconds[place.map] = (seconds[place.map] or 0) + row.seconds
        end
    end
    local names, gather = {}, ns.Gather
    if type(gather) == "table" and Have(gather.Continents) then
        local ok, list = pcall(gather.Continents)
        for _, one in ipairs(ok and type(list) == "table" and list or {}) do names[one.id] = one.name end
    end
    for id, art in pairs(Table("maps")) do
        if Finite(id) and Good(art) then names[id] = names[id] or art.name or ("Map " .. id) end
    end
    local all_of = {}
    for id, name in pairs(names) do
        if Map.Art(id) then all_of[#all_of + 1] = { id = id, name = name, seconds = seconds[id] or 0, saved = Good(Table("maps")[id]) } end
    end
    table.sort(all_of, function(a, b)                  -- of one name: with time first, then a saved one, then the lowest id
        if (a.seconds > 0) ~= (b.seconds > 0) then return a.seconds > 0 end
        if a.saved ~= b.saved then return a.saved end
        return a.id < b.id
    end)
    local out, taken = {}, {}
    for _, one in ipairs(all_of) do
        if one.seconds > 0 or not taken[one.name] then
            out[#out + 1] = one
            taken[one.name] = true
        end
    end
    table.sort(out, function(a, b)
        if (a.seconds > 0) ~= (b.seconds > 0) then return a.seconds > 0 end
        if a.name ~= b.name then return a.name < b.name end
        return a.id < b.id
    end)
    return out
end

-- { zones = { [zone] = row of the details window }, kinds = { {key, label} }, top = the largest value of the shown choice }
function Map.Data()
    local t = Details.Table(all or metric == "moves")
    local out = { zones = {}, kinds = t and t.kinds or {}, top = 0 }
    local known = metric == "time" or metric == "flights" or metric == "both" or (metric == "moves" and ns.Moves ~= nil)
    for _, kind in ipairs(out.kinds) do known = known or kind.key == metric end
    if not known then metric = "time" end
    for _, row in ipairs(t and t.rows or {}) do
        if row.zone then out.zones[row.zone] = row end
    end
    local places = Table("zonePlaces")
    for zone, row in pairs(out.zones) do
        local value = places[zone] and Map.Value(row)
        if value and value > out.top then out.top = value end
    end
    return out
end

function Map.Value(row)
    if not row or metric == "flights" or metric == "moves" then return 0 end
    if metric == "time" or metric == "both" then return Finite(row.seconds) and row.seconds or 0 end
    return row.pieces[metric] or 0
end

-- yellow over orange to red, `share` from 0 to 1
function Map.Color(share)
    if share <= 0.5 then return 1, 0.92 - 0.74 * share, 0.35 - 0.62 * share end
    local k = (share - 0.5) * 2
    return 1 - 0.22 * k, 0.55 - 0.47 * k, 0.04 + 0.04 * k
end

-- ---------------------------------------------------------------------------------------------------- the drawing

local function Settings()
    if Live.frozen or type(StatTrackerUI) ~= "table" or type(StatTrackerUI.settings) ~= "table" then return nil end
    return StatTrackerUI.settings
end

local function Stored()
    local s = Settings()
    return s and type(s.map) == "table" and s.map or nil
end

local function Light()
    local w = Stored()
    if w then return w.light == true end
    return win.light == true
end

local function Texture(pool, i, layer)
    pool[i] = pool[i] or win.canvas:CreateTexture(nil, layer)
    return pool[i]
end

local function HideFrom(pool, first)
    for i = first, #pool do pool[i]:Hide() end
end

local function Place(t, x, y, width, height, point)
    t:ClearAllPoints()
    t:SetPoint(point or "TOPLEFT", win.canvas, "TOPLEFT", x, -y)
    t:SetWidth(width)
    t:SetHeight(height)
    t:Show()
end

local function Ground(art, shade, scale)
    local columns, n = math.ceil(art.width / art.tileWidth), 0
    for i, file in ipairs(art.tiles) do
        local left, top = ((i - 1) % columns) * art.tileWidth, math.floor((i - 1) / columns) * art.tileHeight
        local width, height = math.min(art.tileWidth, art.width - left), math.min(art.tileHeight, art.height - top)
        if width > 0 and height > 0 then
            n = n + 1
            local t = Texture(tiles, n, "BACKGROUND")
            t:SetTexture(file)
            t:SetTexCoord(0, width / art.tileWidth, 0, height / art.tileHeight)
            Try(t, "SetDesaturated", true)
            t:SetVertexColor(shade, shade, shade)
            Place(t, left * scale, top * scale, width * scale, height * scale)
        end
    end
    HideFrom(tiles, n + 1)
end

local function Usable(area)
    if type(area) ~= "table" or not Finite(area.file) then return false end
    for _, field in ipairs({ "texX", "texY", "left", "top", "width", "height" }) do
        if not Finite(area[field]) then return false end
    end
    return true
end

local function Zones(data, width, height, light)
    local lit, dotted = 0, 0
    view.zones, view.dots = data.zones, {}
    for zone, place in pairs(Table("zonePlaces")) do
        local value = Map.Value(data.zones[zone])
        if type(place) == "table" and place.map == continent and value > 0 and data.top > 0 then
            local share = math.sqrt(value / data.top)        -- spread, so one long stay does not leave all other zones alike
            local r, g, b = Map.Color(share)
            local rect = place.rect
            if Usable(place.area) then
                local a = place.area
                for _ = 1, light and LIGHT_LAYERS or DARK_LAYERS do
                    lit = lit + 1
                    local t = Texture(glows, lit, "ARTWORK")
                    t:SetTexture(a.file)
                    t:SetTexCoord(0, a.texX, 0, a.texY)
                    t:SetBlendMode("ADD")
                    Try(t, "SetDesaturated", true)
                    t:SetVertexColor(r, g, b)
                    Place(t, a.left * width, a.top * height, a.width * width, a.height * height)
                end
            elseif type(rect) == "table" and Finite(rect[1]) and Finite(rect[2]) and Finite(rect[3]) and Finite(rect[4]) then
                dotted = dotted + 1
                local t = Texture(dots, dotted, "OVERLAY")
                t:SetTexture(CIRCLE)
                t:SetVertexColor(r, g, b)
                local size = DOT_SMALL + (DOT_LARGE - DOT_SMALL) * share
                local x, y = (rect[1] + rect[2]) / 2 * width, (rect[3] + rect[4]) / 2 * height
                Place(t, x, y, size, size, "CENTER")
                view.dots[#view.dots + 1] = { zone = zone, x = x, y = y, radius = size / 2 }
            end
        end
    end
    HideFrom(glows, lit + 1)
    HideFrom(dots, dotted + 1)
end

local function Choices(kinds)             -- what can be shown: { { key, label } }
    local out = { { key = "time", label = Tr("Zeit", "Time") }, { key = "flights", label = Tr("Fluege", "Flights") },
                  { key = "both", label = Tr("Zeit + Fluege", "Time + flights") } }
    if ns.Moves then out[#out + 1] = { key = "moves", label = Tr("Bewegung", "Movement") } end
    for _, kind in ipairs(kinds) do out[#out + 1] = kind end
    return out
end

local function Label(kinds)
    for _, choice in ipairs(Choices(kinds)) do
        if choice.key == metric then return choice.label end
    end
end

local function Foot(flown)                -- the line under the map; flown: a route is drawn
    if metric == "moves" then
        local text = movedAny and Tr("Gelb wenig, rot viel. Alle aufgezeichneten Wege.", "Yellow little, red much. All recorded ways.")
            or Tr("Noch keine Bewegung auf diesem Kontinent.", "No movement on this continent yet.")
        if zoomed then
            text = movedAny and text or Tr("Noch keine Bewegung in dieser Zone.", "No movement in this zone yet.")
        elseif movedAny then
            text = text .. Tr(" Klick: Zone gross.", " Click: zone large.")
        end
        return text .. Tr(" Karte (c) Blizzard Entertainment.", " Map (c) Blizzard Entertainment.")
    end
    local text = Tr("Gelb wenig, rot viel.", "Yellow little, red much.")
    if metric == "flights" or metric == "both" then
        local routes = flown and Tr("Linien: Fluege, dicker = oefter.", "Lines: flights, thicker = more often.")
            or Tr("Noch keine Fluege auf diesem Kontinent.", "No flights on this continent yet.")
        text = metric == "both" and text .. " " .. routes or routes
    end
    return text .. Tr(" Karte (c) Blizzard Entertainment.", " Map (c) Blizzard Entertainment.")
end

-- ---------------------------------------------------------------------------------------------------- the flights

function Map.Flights()                    -- { [route] = { count, map, path } } of what is shown
    local sessions = ns.Sessions
    if type(sessions) ~= "table" or not (Have(sessions.Current) and Have(sessions.Flown)) then return {} end
    local s = sessions.Current()
    return s and sessions.Flown(s.key, s.start, all) or {}
end

local function Line(i, x1, y1, x2, y2, thickness)
    local line = lines[i] or win.canvas:CreateLine(nil, "OVERLAY")
    lines[i] = line
    line:SetColorTexture(LINE_COLOR[1], LINE_COLOR[2], LINE_COLOR[3], LINE_COLOR[4])
    line:SetThickness(thickness)
    line:SetStartPoint("TOPLEFT", win.canvas, x1, -y1)
    line:SetEndPoint("TOPLEFT", win.canvas, x2, -y2)
    line:Show()
end

local function NoLines()
    HideFrom(lines, 1)
    linesOf = nil
end

-- The routes on the shown continent as lines, the more often flown the thicker; true when there is one. Drawn again only after a change.
local function Lines(width, height)
    if not Have(win.canvas.CreateLine) then return false end
    local routes, seen = {}, { continent .. ":" .. width .. ":" .. height }
    for id, route in pairs(Map.Flights()) do
        if route.map == continent then
            routes[#routes + 1] = route
            seen[#seen + 1] = id .. "=" .. route.count .. "=" .. route.path
        end
    end
    table.sort(seen)
    local state = table.concat(seen, "|")
    if state == linesOf then return #routes > 0 end
    linesOf = nil                         -- an error in between: draw everything the next time
    local n = 0
    for _, route in ipairs(routes) do
        local thickness = math.min(LINE_THICK, LINE_THIN + (route.count - 1) * LINE_STEP)
        local fromX, fromY, lastX, lastY
        for x, y in route.path:gmatch("(%d+),(%d+)") do
            lastX, lastY = tonumber(x) / 10000 * width, tonumber(y) / 10000 * height
            if not fromX then
                fromX, fromY = lastX, lastY
            elseif (lastX - fromX) ^ 2 + (lastY - fromY) ^ 2 >= LINE_MIN ^ 2 then
                n = n + 1
                Line(n, fromX, fromY, lastX, lastY, thickness)
                fromX, fromY = lastX, lastY
            end
        end
        if fromX and (fromX ~= lastX or fromY ~= lastY) then
            n = n + 1
            Line(n, fromX, fromY, lastX, lastY, thickness)
        end
    end
    HideFrom(lines, n + 1)
    linesOf = state
    return #routes > 0
end

-- ---------------------------------------------------------------------------------------------------- the movement

local function Strength()
    local w = Stored()
    local n = w and w.strength or (win and win.strength)
    return STRENGTHS[n] and n or 2
end

local function NoMoves()
    HideFrom(moved, 1)
    movedOf, movedAny = nil, false
end

local places = {}                         -- [zone] = { map, rect } or false: saved, else asked from the game once

local function Rect(zone)
    local place = Table("zonePlaces")[zone]
    if not place then
        if places[zone] == nil then
            local gather = ns.Gather
            local ok, found = false, nil
            if type(gather) == "table" and Have(gather.Place) then ok, found = pcall(gather.Place, zone) end
            places[zone] = ok and found or false
        end
        place = places[zone]
    end
    local r = type(place) == "table" and place.map == continent and place.rect
    if type(r) == "table" and Finite(r[1]) and Finite(r[2]) and Finite(r[3]) and Finite(r[4]) then return r end
end

-- { { x, y, seconds } } in blocks of `side` pixels on a canvas of this size, and the largest seconds; nil when there are too many.
local function Blocks(width, height, side)
    local found, list, rects, top = {}, {}, {}, 0
    local key = Live.CharKey()
    ns.Moves.Walked(key, function(zone, u, v, seconds)
        if zoomed and zone ~= zoomed then return end
        if rects[zone] == nil then rects[zone] = zoomed and { 0, 1, 0, 1 } or Rect(zone) or false end
        local r = rects[zone]
        if not r or not Finite(seconds) or seconds <= 0 then return end
        local x = math.floor((r[1] + u * (r[2] - r[1])) * width / side)
        local y = math.floor((r[3] + v * (r[4] - r[3])) * height / side)
        local at = y * 100000 + x
        local block = found[at]
        if not block then
            block = { x = x * side, y = y * side, seconds = 0 }
            found[at] = block
            list[#list + 1] = block
        end
        block.seconds, block.zone = block.seconds + seconds, zone
        if block.seconds > top then top = block.seconds end
    end)
    return list, top
end

-- Draws where the character walked on the shown continent. Again only after a change.
local function Moved(width, height)
    local strength = Strength()
    local state = continent .. ":" .. tostring(zoomed) .. ":" .. width .. ":" .. height .. ":" .. strength .. ":" .. ns.Moves.Revision()
    if state == movedOf then return end
    movedOf = nil                         -- an error in between: draw everything the next time
    local side = BLOCK
    local list, top = Blocks(width, height, side)
    while #list > MAX_BLOCKS do
        side = side * 2
        list, top = Blocks(width, height, side)
    end
    for i, block in ipairs(list) do
        local share = math.sqrt(block.seconds / top)
        local r, g, b = Map.Color(share)
        local t = Texture(moved, i, "OVERLAY")
        t:SetColorTexture(r, g, b, FAINT + (STRENGTHS[strength] - FAINT) * share)
        Place(t, block.x, block.y, side, side)
    end
    HideFrom(moved, #list + 1)
    spots = {}
    for _, block in ipairs(list) do spots[#spots + 1] = { x = block.x + side / 2, y = block.y + side / 2, reach = side / 2 + 6, zone = block.zone } end
    movedOf, movedAny = state, #list > 0
end

-- ---------------------------------------------------------------------------------------------------- one zone large

-- The file of a part of a texture is as large as the next power of two (the way the game stores the discovered parts).
local function FileSize(pixels)
    local size = 16
    while size < pixels do size = size * 2 end
    return size
end

local function Part(n, file, left, top, wide, high, fileWide, fileHigh, shade, scale, layer)
    local t = Texture(drawnParts, n, layer)
    t:SetDrawLayer(layer)                     -- a reused texture keeps the layer it was made with
    t:SetTexture(file)
    t:SetTexCoord(0, wide / fileWide, 0, high / fileHigh)
    Try(t, "SetDesaturated", true)
    t:SetVertexColor(shade, shade, shade)
    Place(t, left * scale, top * scale, wide * scale, high * scale)
end

local function NoZone()
    HideFrom(drawnParts, 1)
end

local function ZonePicture(art, shade, scale)
    local n = 0
    local columns = math.ceil(art.width / art.tileWidth)
    for i, file in ipairs(art.tiles) do
        local left, top = ((i - 1) % columns) * art.tileWidth, math.floor((i - 1) / columns) * art.tileHeight
        local wide, high = math.min(art.tileWidth, art.width - left), math.min(art.tileHeight, art.height - top)
        if wide > 0 and high > 0 then
            n = n + 1
            Part(n, file, left, top, wide, high, art.tileWidth, art.tileHeight, shade, scale, "BACKGROUND")
        end
    end
    for _, part in pairs(type(art.explored) == "table" and art.explored or {}) do
        if type(part) == "table" and type(part.files) == "table" and Finite(part.x) and Finite(part.y) and Finite(part.w)
            and Finite(part.h) and part.w > 0 and part.h > 0 then
            local across = math.ceil(part.w / art.tileWidth)
            for i, file in ipairs(part.files) do
                local left, top = ((i - 1) % across) * art.tileWidth, math.floor((i - 1) / across) * art.tileHeight
                local wide, high = math.min(art.tileWidth, part.w - left), math.min(art.tileHeight, part.h - top)
                if wide > 0 and high > 0 then
                    n = n + 1
                    Part(n, file, part.x + left, part.y + top, wide, high, FileSize(wide), FileSize(high), shade, scale, "BORDER")
                end
            end
        end
    end
    HideFrom(drawnParts, n + 1)
end

-- The zone of a click on the continent: that of the way under the mouse, else the zone the game names there; nil without its picture.
local function Clicked(x, y)
    local zone
    for _, spot in ipairs(spots) do
        if math.abs(x - spot.x) <= spot.reach and math.abs(y - spot.y) <= spot.reach then zone = spot.zone break end
    end
    if not zone then
        local info = C_Map.GetMapInfoAtPosition(continent, x / win.canvas:GetWidth(), y / win.canvas:GetHeight())
        if type(info) == "table" and Finite(info.mapID) then zone = "m" .. info.mapID end
    end
    return zone and Good(ns.Moves.Picture(zone)) and zone or nil
end

local function ShowStrength()             -- the button exists for the movement only; the view is then always the total
    local moves = metric == "moves"
    if moves then
        win.strengthButton:SetText(Tr("Staerke ", "Strength ") .. Strength())
        win.strengthButton:Show()
        win.viewButton:SetText(Tr("Gesamt", "Total"))
        Try(win.viewButton, "Disable")
    else
        win.strengthButton:Hide()
        Try(win.viewButton, "Enable")
    end
end

-- The continent of the list to show: the chosen one, else that of the most time, else where the character stands, else the first.
local function Pick(list)
    local by_id, best = {}, nil
    for _, one in ipairs(list) do
        by_id[one.id] = one
        if one.seconds > 0 and (not best or one.seconds > best.seconds) then best = one end
    end
    if chosen and by_id[chosen] then return by_id[chosen] end
    if best then return best end
    local gather = ns.Gather
    if type(gather) == "table" and Have(gather.Here) then
        local ok, id, name = pcall(gather.Here)
        for _, one in ipairs(list) do                 -- by name: without any time only one map of a name is listed
            if ok and id and one.name == name then return one end
        end
    end
    return list[1]
end

local function Render()
    if not win then return end
    local data = Map.Data()
    local one = Pick(Map.Continents(data))
    continent = one and one.id
    local name = one and one.name
    local art = continent and Map.Art(continent)
    local light = Light()
    if metric ~= "moves" or not art then zoomed = nil end
    local close = zoomed and ns.Moves.Picture(zoomed)
    if close and Good(close) then art = close else zoomed = nil end
    local scale = art and math.min(BOX_W / art.width, BOX_H / art.height) or 1
    local width, height = art and art.width * scale or BOX_W, art and art.height * scale or BOX_H
    win:SetWidth(width + 2 * PAD)
    win:SetHeight(TOP + height + BOTTOM)
    win.canvas:SetWidth(width)
    win.canvas:SetHeight(height)
    local flown = false
    if art then
        if zoomed then
            HideFrom(tiles, 1)
            ZonePicture(art, light and 1 or ZONE_SHADE, scale)
        else
            NoZone()
            Ground(art, light and 1 or DARK_SHADE, scale)
        end
        Zones(data, width, height, light)
        if metric == "flights" or metric == "both" then flown = Lines(width, height) else NoLines() end
        if metric == "moves" then Moved(width, height) else NoMoves() end
    else
        NoLines()
        NoMoves()
        NoZone()
        HideFrom(tiles, 1)
        HideFrom(glows, 1)
        HideFrom(dots, 1)
        view.zones, view.dots = {}, {}
    end
    win.continentButton:SetText(name or "-")
    win.metricButton:SetText(Label(data.kinds))
    win.lookButton:SetText(light and Tr("Hell", "Light") or Tr("Dunkel", "Dark"))
    win.viewButton:SetText(all and Tr("Gesamt", "Total") or Tr("Sitzung", "Session"))
    ShowStrength()
    if zoomed then win.backButton:Show() else win.backButton:Hide() end
    win.foot:SetText(art and Foot(flown)
                     or Tr("Noch keine Kartendaten erfasst.", "No map data recorded yet."))
end

local drawError = false
local function SafeRender()
    local ok, err = pcall(Render)
    if not ok and not drawError then
        drawError = true
        Say(Tr("Karte: Fehler beim Zeichnen: ", "Map: error while drawing: ") .. tostring(err))
    end
end

-- ---------------------------------------------------------------------------------------------------- the mouse

local function Under()                    -- the zone under the mouse (a dot first) and its name, or nil
    local x, y = GetCursorPosition()
    local scale = win.canvas:GetEffectiveScale()
    local left, top = win.canvas:GetLeft(), win.canvas:GetTop()
    x, y = x / scale - left, top - y / scale
    for _, dot in ipairs(view.dots) do
        if (x - dot.x) ^ 2 + (y - dot.y) ^ 2 <= dot.radius ^ 2 then return dot.zone, view.zones[dot.zone].name end
    end
    local info = C_Map.GetMapInfoAtPosition(continent, x / win.canvas:GetWidth(), y / win.canvas:GetHeight())
    if type(info) ~= "table" or not Finite(info.mapID) or info.mapID == continent then return nil end
    return "m" .. info.mapID, info.name
end

local function Hover()
    if type(GameTooltip) ~= "table" then return end
    local ok, zone, name = false, nil, nil
    if win.canvas:IsMouseOver() and continent and not zoomed and not win.list:IsShown() and not win.choices:IsShown() then ok, zone, name = pcall(Under) end
    if not ok or not zone then
        if hovered then hovered = nil; GameTooltip:Hide() end
        return
    end
    local row = view.zones[zone]
    local value = Map.Value(row)
    local figure = "-"
    if value > 0 then
        figure = (metric == "time" or metric == "both") and row.time or (win.metricButton:GetText() or metric) .. " " .. string.format("%.0f", value)
    end
    if metric == "flights" or metric == "moves" then figure = "" end
    if hovered == zone .. figure then return end
    hovered = zone .. figure
    GameTooltip:SetOwner(win.canvas, "ANCHOR_CURSOR")
    GameTooltip:AddLine(row and row.name or name or zone, 1, 1, 1)
    if figure ~= "" then GameTooltip:AddLine(figure, 0.7, 0.7, 0.7) end
    GameTooltip:Show()
end

-- ---------------------------------------------------------------------------------------------------- the frame

local function SavePosition()
    local s = Settings()
    if not s or not win then return end
    local ok, point, _, rel, x, y = pcall(win.GetPoint, win)
    if ok and ANCHORS[point] and ANCHORS[rel] and Finite(x) and Finite(y) then
        s.map = { point = point, rel = rel, x = x, y = y, light = Light(), strength = Strength() }
    end
end

local function ApplyPosition()
    local w = Stored()
    win:ClearAllPoints()
    if w and ANCHORS[w.point] and ANCHORS[w.rel] and Finite(w.x) and Finite(w.y) and math.abs(w.x) < 10000 and math.abs(w.y) < 10000 then
        win:SetPoint(w.point, UIParent, w.rel, w.x, w.y)
    else
        win:SetPoint("CENTER", UIParent, "CENTER", 0, 0)
    end
end

local function SwitchLook()
    local light = not Light()
    win.light = light
    local s = Settings()
    if s then
        s.map = type(s.map) == "table" and s.map or {}
        s.map.light = light
    end
    SafeRender()
end

local function SwitchStrength()
    local n = Strength() % #STRENGTHS + 1
    win.strength = n
    local s = Settings()
    if s then
        s.map = type(s.map) == "table" and s.map or {}
        s.map.strength = n
    end
    SafeRender()
end

local function CloseList()
    if win and win.list then win.list:Hide() end
    if win and win.choices then win.choices:Hide() end
end

local function Click()                    -- a click on the map while it shows the movement of a continent
    if metric ~= "moves" or zoomed or not continent or not win.canvas:IsMouseOver() then return end
    if win.list:IsShown() or win.choices:IsShown() then return end
    local x, y = GetCursorPosition()
    local scale = win.canvas:GetEffectiveScale()
    local zone = Clicked(x / scale - win.canvas:GetLeft(), win.canvas:GetTop() - y / scale)
    if zone then
        zoomed = zone
        SafeRender()
    end
end

local function Back()
    zoomed = nil
    CloseList()
    SafeRender()
end

local function Entry(list, i, width, onClick)
    if not list.entries[i] then
        local b = CreateFrame("Button", nil, list, "UIPanelButtonTemplate")
        b:SetWidth(width)
        b:SetHeight(ROW_H)
        b:SetPoint("TOPLEFT", list, "TOPLEFT", 6 + math.floor((i - 1) / LIST_ROWS) * width, -6 - ((i - 1) % LIST_ROWS) * ROW_H)
        b:SetScript("OnClick", function(self)
            onClick(self)
            CloseList()
            SafeRender()
        end)
        list.entries[i] = b
    end
    return list.entries[i]
end

local function ToggleList()
    local open = win.list:IsShown()
    CloseList()                               -- only one list at a time
    if open then return end
    local ok, err = pcall(function()
        local list = Map.Continents(Map.Data())
        for i, one in ipairs(list) do
            local b = Entry(win.list, i, LIST_W, function(self) chosen, zoomed = self.map, nil end)
            b.map = one.id
            b:SetText((one.seconds > 0 and "* " or "") .. one.name)
            b:Show()
        end
        for i = #list + 1, #win.list.entries do win.list.entries[i]:Hide() end
        win.list:SetWidth(12 + math.max(1, math.ceil(#list / LIST_ROWS)) * LIST_W)
        win.list:SetHeight(12 + math.max(1, math.min(#list, LIST_ROWS)) * ROW_H)
        win.list:Show()
    end)
    if not ok then Say(Tr("Karte: keine Liste: ", "Map: no list: ") .. tostring(err)) end
end

local function ToggleChoices()
    local open = win.choices:IsShown()
    CloseList()
    if open then return end
    local ok, err = pcall(function()
        local choices = Choices(Map.Data().kinds)
        for i, one in ipairs(choices) do
            local b = Entry(win.choices, i, CHOICE_W, function(self) metric = self.metric end)
            b.metric = one.key
            b:SetText(one.label)
            b:Show()
        end
        for i = #choices + 1, #win.choices.entries do win.choices.entries[i]:Hide() end
        win.choices:SetWidth(12 + CHOICE_W)
        win.choices:SetHeight(12 + #choices * ROW_H)
        win.choices:Show()
    end)
    if not ok then Say(Tr("Karte: keine Liste: ", "Map: no list: ") .. tostring(err)) end
end

local function SwitchView()               -- this session or everything counted
    if metric == "moves" then return end      -- the movement is recorded as a total only
    all = not all
    SafeRender()
end

local function Tick(gen)
    if type(C_Timer) ~= "table" or not Have(C_Timer.After) then return end
    C_Timer.After(REFRESH, function()
        if gen ~= tickGen or not (win and win:IsShown()) then return end
        SafeRender()
        Tick(gen)
    end)
end

local function Button(text, x, width, onClick)
    local b = CreateFrame("Button", nil, win, "UIPanelButtonTemplate")
    b:SetWidth(width)
    b:SetHeight(20)
    b:SetPoint("TOPLEFT", win, "TOPLEFT", x, -28)
    b:SetText(text)
    b:SetScript("OnClick", onClick)
    return b
end

local function List(x)                    -- an empty closed list under a button at x
    local list = CreateFrame("Frame", nil, win, BackdropTemplateMixin and "BackdropTemplate" or nil)
    list.entries = {}
    list:SetPoint("TOPLEFT", win, "TOPLEFT", x, -50)
    Try(list, "SetFrameStrata", "DIALOG")            -- above the map
    Try(list, "EnableMouse", true)
    Try(list, "SetBackdrop", { bgFile = "Interface\\Tooltips\\UI-Tooltip-Background", edgeFile = "Interface\\Tooltips\\UI-Tooltip-Border",
                               edgeSize = 12, insets = { left = 3, right = 3, top = 3, bottom = 3 } })
    Try(list, "SetBackdropColor", 0, 0, 0, 1)
    list:Hide()
    return list
end

local function Build()
    if win then return end
    if not (Have(CreateFrame) and UIParent) then error("no frame API") end
    local f = CreateFrame("Frame", nil, UIParent, BackdropTemplateMixin and "BackdropTemplate" or nil)
    win = f
    ApplyPosition()
    Try(f, "SetFrameStrata", "HIGH")
    Try(f, "SetClampedToScreen", true)
    Try(f, "SetMovable", true)
    Try(f, "EnableMouse", true)
    Try(f, "RegisterForDrag", "LeftButton")
    f:SetScript("OnDragStart", function() dragged = true; Try(win, "StartMoving") end)
    f:SetScript("OnMouseDown", function() dragged = false end)
    f:SetScript("OnMouseUp", function(_, button)
        if button == "LeftButton" and not dragged then pcall(Click) end
    end)
    f:SetScript("OnDragStop", function() Try(win, "StopMovingOrSizing") SavePosition() end)
    Try(f, "SetBackdrop", { bgFile = "Interface\\Tooltips\\UI-Tooltip-Background", edgeFile = "Interface\\Tooltips\\UI-Tooltip-Border",
                            edgeSize = 12, insets = { left = 3, right = 3, top = 3, bottom = 3 } })
    Try(f, "SetBackdropColor", 0, 0, 0, 0.9)
    Try(f, "SetBackdropBorderColor", 0.6, 0.6, 0.6, 1)
    f.title = f:CreateFontString(nil, "OVERLAY", "GameFontHighlight")
    f.title:SetPoint("TOPLEFT", f, "TOPLEFT", 10, -9)
    local key = Live.CharKey()
    f.title:SetText("StatTracker - " .. Tr("Karte", "Map") .. (key and (": " .. key) or ""))
    f.close = CreateFrame("Button", nil, f, "UIPanelCloseButton")
    f.close:SetPoint("TOPRIGHT", f, "TOPRIGHT", 2, 2)
    f.close:SetScript("OnClick", function() Map.Close() end)
    f.continentButton = Button("-", 10, 190, ToggleList)
    f.viewButton = Button(Tr("Sitzung", "Session"), 204, 80, SwitchView)
    f.metricButton = Button(Tr("Zeit", "Time"), CHOICE_X, CHOICE_W, ToggleChoices)
    f.lookButton = Button(Tr("Dunkel", "Dark"), CHOICE_X + CHOICE_W + 4, 80, SwitchLook)
    f.strengthButton = Button("", CHOICE_X + CHOICE_W + 88, 90, SwitchStrength)
    f.strengthButton:Hide()
    f.backButton = Button(Tr("Zurueck", "Back"), CHOICE_X + CHOICE_W + 182, 80, Back)
    f.backButton:Hide()
    f.canvas = CreateFrame("Frame", nil, f)
    f.canvas:SetPoint("TOPLEFT", f, "TOPLEFT", PAD, -TOP)
    Try(f.canvas, "SetClipsChildren", true)
    f.list, f.choices = List(10), List(CHOICE_X)
    f.foot = f:CreateFontString(nil, "OVERLAY", "GameFontDisableSmall")
    f.foot:SetPoint("BOTTOMLEFT", f, "BOTTOMLEFT", 10, 8)
    f:SetScript("OnUpdate", function() pcall(Hover) end)
    Map.window = f
end

function Map.Open()
    Build()
    win:Show()
    SafeRender()
    tickGen = tickGen + 1
    Tick(tickGen)
end

function Map.Close()
    CloseList()
    if win then win:Hide() end
    tickGen = tickGen + 1
    if hovered and type(GameTooltip) == "table" then hovered = nil; pcall(GameTooltip.Hide, GameTooltip) end
end

-- The button of the live window.
function Live.ToggleMap()
    local ok, err = pcall(function()
        if win and win:IsShown() then Map.Close() else Map.Open() end
    end)
    if not ok then Say(Tr("Karte nicht moeglich: ", "Map not possible: ") .. tostring(err)) end
end
