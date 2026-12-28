-- SPDX-License-Identifier: GPL-3.0-or-later
-- Copyright (C) 2026 Wewoc (github.com/wewoc)
-- StatTrackerMap.lua (Retail and WoW Forever)
-- The map window of the logged-in character, opened by the button "Map" of the live window: a continent in grey with the visited zones lit
-- up from yellow (little) to red (much), by the time there or by the pieces of one kind of gathering, of this session or of everything
-- counted. The numbers are those of the details window (Details.Table); where a zone lies and what it looks like is what
-- StatTrackerSessions.lua saved (zonePlaces, maps). It changes no counted data; only position and look are kept in
-- StatTrackerUI.settings.map = { point, rel, x, y, light }.
--   * the game can only add the highlight pictures as light: the dark ground (default) keeps the colors apart, the light one is the other look;
--   * the list of the continent button names every continent of the game (Gather.Continents), those with recorded time first and marked
--     with "*"; of several maps of one name only those with data are listed (else one);
--     until one is chosen there, the continent with the most time is shown, without any time the one the character stands on;
--   * every picture is fitted into the same space, whatever its size (Retail's are far larger than Forever's);
--   * a zone without a picture (a capital) is a dot in the middle of its place; zones without a place (instances, travel) are not shown;
--   * the mouse over a zone names it and its figure; "-" is nothing there;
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
local DOT_SMALL, DOT_LARGE = 10, 22
local CIRCLE = "Interface\\CharacterFrame\\TempPortraitAlphaMask"
local REFRESH = 5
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
local metric = "time"                     -- or a kind of gathering
local continent                           -- the shown map id
local chosen                              -- the one picked from the list, or nil: the window decides
local tiles, glows, dots = {}, {}, {}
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
    local t = Details.Table(all)
    local out = { zones = {}, kinds = t and t.kinds or {}, top = 0 }
    local known = metric == "time"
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
    if not row then return 0 end
    if metric == "time" then return Finite(row.seconds) and row.seconds or 0 end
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

local function Label(kinds)
    for _, kind in ipairs(kinds) do
        if kind.key == metric then return kind.label end
    end
    return Tr("Zeit", "Time")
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
    local scale = art and math.min(BOX_W / art.width, BOX_H / art.height) or 1
    local width, height = art and art.width * scale or BOX_W, art and art.height * scale or BOX_H
    win:SetWidth(width + 2 * PAD)
    win:SetHeight(TOP + height + BOTTOM)
    win.canvas:SetWidth(width)
    win.canvas:SetHeight(height)
    if art then
        Ground(art, light and 1 or DARK_SHADE, scale)
        Zones(data, width, height, light)
    else
        HideFrom(tiles, 1)
        HideFrom(glows, 1)
        HideFrom(dots, 1)
        view.zones, view.dots = {}, {}
    end
    win.continentButton:SetText(name or "-")
    win.metricButton:SetText(Label(data.kinds))
    win.lookButton:SetText(light and Tr("Hell", "Light") or Tr("Dunkel", "Dark"))
    Try(win.sessionButton, all and "Enable" or "Disable")            -- the button of what is shown is greyed
    Try(win.totalButton, all and "Disable" or "Enable")
    win.foot:SetText(art and Tr("Gelb wenig, rot viel. Karte (c) Blizzard Entertainment.", "Yellow little, red much. Map (c) Blizzard Entertainment.")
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
    if win.canvas:IsMouseOver() and continent and not win.list:IsShown() then ok, zone, name = pcall(Under) end
    if not ok or not zone then
        if hovered then hovered = nil; GameTooltip:Hide() end
        return
    end
    local row = view.zones[zone]
    local value = Map.Value(row)
    local figure = "-"
    if value > 0 then
        figure = metric == "time" and row.time or (win.metricButton:GetText() or metric) .. " " .. string.format("%.0f", value)
    end
    if hovered == zone .. figure then return end
    hovered = zone .. figure
    GameTooltip:SetOwner(win.canvas, "ANCHOR_CURSOR")
    GameTooltip:AddLine(row and row.name or name or zone, 1, 1, 1)
    GameTooltip:AddLine(figure, 0.7, 0.7, 0.7)
    GameTooltip:Show()
end

-- ---------------------------------------------------------------------------------------------------- the frame

local function SavePosition()
    local s = Settings()
    if not s or not win then return end
    local ok, point, _, rel, x, y = pcall(win.GetPoint, win)
    if ok and ANCHORS[point] and ANCHORS[rel] and Finite(x) and Finite(y) then
        s.map = { point = point, rel = rel, x = x, y = y, light = Light() }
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

local function CloseList()
    if win and win.list then win.list:Hide() end
end

local function Entry(i)
    local list = win.list
    if not list.entries[i] then
        local b = CreateFrame("Button", nil, list, "UIPanelButtonTemplate")
        b:SetWidth(LIST_W)
        b:SetHeight(ROW_H)
        b:SetPoint("TOPLEFT", list, "TOPLEFT", 6 + math.floor((i - 1) / LIST_ROWS) * LIST_W, -6 - ((i - 1) % LIST_ROWS) * ROW_H)
        b:SetScript("OnClick", function(self)
            chosen = self.map
            CloseList()
            SafeRender()
        end)
        list.entries[i] = b
    end
    return list.entries[i]
end

local function ToggleList()
    if win.list:IsShown() then CloseList() return end
    local ok, err = pcall(function()
        local list = Map.Continents(Map.Data())
        for i, one in ipairs(list) do
            local b = Entry(i)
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

local function NextMetric()
    local kinds = Map.Data().kinds
    local choices = { "time" }
    for _, kind in ipairs(kinds) do choices[#choices + 1] = kind.key end
    for i, key in ipairs(choices) do
        if key == metric then metric = choices[i % #choices + 1]; break end
    end
    SafeRender()
end

local function Show(total)
    all = total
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
    f:SetScript("OnDragStart", function() Try(win, "StartMoving") end)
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
    f.sessionButton = Button(Tr("Sitzung", "Session"), 204, 80, function() Show(false) end)
    f.totalButton = Button(Tr("Gesamt", "Total"), 288, 80, function() Show(true) end)
    f.metricButton = Button(Tr("Zeit", "Time"), 372, 110, NextMetric)
    f.lookButton = Button(Tr("Dunkel", "Dark"), 486, 80, SwitchLook)
    f.canvas = CreateFrame("Frame", nil, f)
    f.canvas:SetPoint("TOPLEFT", f, "TOPLEFT", PAD, -TOP)
    Try(f.canvas, "SetClipsChildren", true)
    f.list = CreateFrame("Frame", nil, f, BackdropTemplateMixin and "BackdropTemplate" or nil)
    f.list.entries = {}
    f.list:SetPoint("TOPLEFT", f, "TOPLEFT", 10, -50)
    Try(f.list, "SetFrameStrata", "DIALOG")          -- above the map
    Try(f.list, "EnableMouse", true)
    Try(f.list, "SetBackdrop", { bgFile = "Interface\\Tooltips\\UI-Tooltip-Background", edgeFile = "Interface\\Tooltips\\UI-Tooltip-Border",
                                 edgeSize = 12, insets = { left = 3, right = 3, top = 3, bottom = 3 } })
    Try(f.list, "SetBackdropColor", 0, 0, 0, 1)
    f.list:Hide()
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
