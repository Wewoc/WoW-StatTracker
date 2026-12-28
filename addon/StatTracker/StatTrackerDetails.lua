-- SPDX-License-Identifier: GPL-3.0-or-later
-- Copyright (C) 2026 Wewoc (github.com/wewoc)
-- StatTrackerDetails.lua (Retail and WoW Forever)
-- The details window of the logged-in character, opened by the button "Details" of the live window: one row per zone with the time there,
-- the AFK time and the pieces gathered per kind, and the sum of all zones on top. "Session" shows this session, "Total" everything counted
-- (Sessions.Overview: the totals of dropped sessions plus the saved ones). It reads nothing from the game and changes no counted data;
-- only its position is kept in StatTrackerUI.settings.details = { point, rel, x, y }.
--   * a column only for a kind that was gathered; "-" is nothing there or (AFK) not known;
--   * the mouse wheel scrolls more zones than fit, the mouse over a row names its items;
--   * while it is shown it is drawn again every few seconds; closed, nothing runs.

local ADDON, ns = ...
local Live = type(ns) == "table" and ns.Live
if type(Live) ~= "table" or type(Live.GATHER_KINDS) ~= "table" then return end
local Details = {}
ns.Details = Details

local MAX_ROWS = 14                       -- zones shown at once
local ROW_H = 16
local TOP = 90                            -- title, the two buttons, the head of the table and the sum
local BOTTOM = 26                         -- the footer
local NAME_W, TIME_W, KIND_W = 150, 62, 70
local MIN_W = 340
local REFRESH = 5
local ANCHORS = { TOPLEFT = true, LEFT = true, BOTTOMLEFT = true, TOP = true, CENTER = true, BOTTOM = true, TOPRIGHT = true, RIGHT = true,
    BOTTOMRIGHT = true }

local Tr, Say = Live.Tr, Live.Say
local function Have(fn) return type(fn) == "function" end
local function Finite(x) return type(x) == "number" and x == x and x ~= math.huge and x ~= -math.huge end
local function Try(obj, method, ...)
    if obj and Have(obj[method]) then pcall(obj[method], obj, ...) end
end

local function Short(seconds)             -- 15180 -> "4h 13m", 2880 -> "48m", 30 -> "30s"
    if not Finite(seconds) then return "-" end
    local s = math.floor(seconds)
    if s >= 3600 then return string.format("%.0fh %02.0fm", math.floor(s / 3600), math.floor((s % 3600) / 60)) end
    if s >= 60 then return string.format("%.0fm", math.floor(s / 60)) end
    return string.format("%.0fs", s)
end

-- ---------------------------------------------------------------------------------------------------- the table

-- One row out of the counters of a zone: the cells and the items behind it.
local function Row(name, entry, itemNames, zone)
    local row = { zone = zone, name = name, seconds = entry.time, time = Short(entry.time), afk = Short(entry.afk), pieces = {}, items = {} }
    for kind, found in pairs(entry.gather or {}) do
        for item, count in pairs(found.items or {}) do
            row.pieces[kind] = (row.pieces[kind] or 0) + count
            local one = row.items[item] or { count = 0, name = itemNames[item] }
            one.count = one.count + count
            row.items[item] = one
        end
    end
    return row
end

local function Total(zones)               -- all zones as one entry; afk only when every zone knows it
    local total = { time = 0, afk = 0, gather = {} }
    for _, entry in pairs(zones) do
        total.time = total.time + entry.time
        total.afk = (total.afk and entry.afk) and total.afk + entry.afk or nil
        for kind, found in pairs(entry.gather or {}) do
            total.gather[kind] = total.gather[kind] or { items = {} }
            for item, count in pairs(found.items or {}) do
                total.gather[kind].items[item] = (total.gather[kind].items[item] or 0) + count
            end
        end
    end
    return total
end

-- What the window shows: { kinds = { { key, label } }, rows = { ... } the longest first, sum = row, since = epoch }; nil without a session.
function Details.Table(all)
    local sessions = ns.Sessions
    if type(sessions) ~= "table" or not (Have(sessions.Current) and Have(sessions.Overview)) then return nil end
    local s = sessions.Current()
    local data = s and sessions.Overview(s.key, s.start, all)
    if not data then return nil end
    local out = { kinds = {}, rows = {}, since = data.since }
    for zone, entry in pairs(data.zones) do
        out.rows[#out.rows + 1] = Row(data.zoneNames[zone] or zone, entry, data.itemNames, zone)
    end
    table.sort(out.rows, function(a, b) if a.seconds ~= b.seconds then return a.seconds > b.seconds end return a.name < b.name end)
    if out.rows[1] then out.sum = Row(Tr("Summe", "Sum"), Total(data.zones), data.itemNames) end
    for _, kind in ipairs(Live.GATHER_KINDS) do
        if out.sum and (out.sum.pieces[kind[1]] or 0) > 0 then
            out.kinds[#out.kinds + 1] = { key = kind[1], label = Tr(kind[2], kind[3]) }
        end
    end
    return out
end

-- ---------------------------------------------------------------------------------------------------- the frame

local win
local all = false                         -- false: this session, true: everything counted
local offset = 0                          -- rows scrolled past
local tickGen = 0

local function Settings()
    if Live.frozen or type(StatTrackerUI) ~= "table" or type(StatTrackerUI.settings) ~= "table" then return nil end
    return StatTrackerUI.settings
end

local function SavePosition()
    local s = Settings()
    if not s or not win then return end
    local ok, point, _, rel, x, y = pcall(win.GetPoint, win)
    if ok and ANCHORS[point] and ANCHORS[rel] and Finite(x) and Finite(y) then s.details = { point = point, rel = rel, x = x, y = y } end
end

local function ApplyPosition()
    local s = Settings()
    local w = s and s.details
    win:ClearAllPoints()
    if type(w) == "table" and ANCHORS[w.point] and ANCHORS[w.rel] and Finite(w.x) and Finite(w.y)
       and math.abs(w.x) < 10000 and math.abs(w.y) < 10000 then
        win:SetPoint(w.point, UIParent, w.rel, w.x, w.y)
    else
        win:SetPoint("CENTER", UIParent, "CENTER", 0, 0)
    end
end

local function StartMove() Try(win, "StartMoving") end
local function StopMove() Try(win, "StopMovingOrSizing") SavePosition() end

local function Text(parent, x, width, justify, y)
    local t = parent:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
    t:SetPoint("TOPLEFT", parent, "TOPLEFT", x, y or 0)
    Try(t, "SetWidth", width)
    Try(t, "SetJustifyH", justify)
    Try(t, "SetWordWrap", false)
    return t
end

-- A line of the table: a frame with a cell for the name, the time, the AFK time and every kind.
local function Line(y)
    local r = CreateFrame("Frame", nil, win)
    r:SetHeight(ROW_H)
    r:SetPoint("TOPLEFT", win, "TOPLEFT", 10, y)
    r:SetPoint("TOPRIGHT", win, "TOPRIGHT", -10, y)
    Try(r, "EnableMouse", true)
    Try(r, "RegisterForDrag", "LeftButton")
    r:SetScript("OnDragStart", StartMove)
    r:SetScript("OnDragStop", StopMove)
    r.cells = { Text(r, 0, NAME_W, "LEFT"), Text(r, NAME_W, TIME_W, "RIGHT"), Text(r, NAME_W + TIME_W, TIME_W, "RIGHT") }
    for i = 1, #Live.GATHER_KINDS do r.cells[3 + i] = Text(r, NAME_W + 2 * TIME_W + (i - 1) * KIND_W, KIND_W, "RIGHT") end
    r:SetScript("OnEnter", function(self)
        if not self.data or type(GameTooltip) ~= "table" then return end
        pcall(function()
            GameTooltip:SetOwner(self, "ANCHOR_RIGHT")
            GameTooltip:AddLine(self.data.name, 1, 1, 1)
            GameTooltip:AddLine(next(self.data.items) and Live.ItemLines(self.data.items)
                                or Tr("Hier nichts gesammelt", "Nothing gathered here"), 0.7, 0.7, 0.7)
            GameTooltip:Show()
        end)
    end)
    r:SetScript("OnLeave", function() if type(GameTooltip) == "table" then pcall(GameTooltip.Hide, GameTooltip) end end)
    return r
end

local function Fill(r, values, data, red, green, blue)
    r.data = data
    for i, cell in ipairs(r.cells) do
        cell:SetText(values[i] or "")
        Try(cell, "SetTextColor", red, green, blue)
    end
    r:Show()
end

local function Cells(row, kinds)
    local values = { row.name, row.time, row.afk }
    for i, kind in ipairs(kinds) do
        local n = row.pieces[kind.key]
        values[3 + i] = n and string.format("%.0f", n) or "-"
    end
    return values
end

local function Render()
    if not win then return end
    local t = Details.Table(all)
    local rows, kinds = t and t.rows or {}, t and t.kinds or {}
    win:SetWidth(math.max(MIN_W, 20 + NAME_W + 2 * TIME_W + #kinds * KIND_W))
    local head = { "Zone", Tr("Zeit", "Time"), "AFK" }
    for i, kind in ipairs(kinds) do head[3 + i] = kind.label end
    Fill(win.head, head, nil, 1, 0.82, 0)
    if t and t.sum then Fill(win.sum, Cells(t.sum, kinds), t.sum, 1, 0.82, 0) else win.sum:Hide() end
    offset = math.max(0, math.min(offset, #rows - MAX_ROWS))
    local shown = math.min(#rows, MAX_ROWS)
    for i = 1, MAX_ROWS do
        local row = rows[offset + i]
        if row then
            win.rows[i] = win.rows[i] or Line(-(TOP + (i - 1) * ROW_H))
            Fill(win.rows[i], Cells(row, kinds), row, 1, 1, 1)
        elseif win.rows[i] then
            win.rows[i]:Hide()
        end
    end
    local foot
    if not rows[1] then
        foot = Tr("Noch keine Zeit erfasst.", "No time recorded yet.")
    else
        foot = ""
        if Finite(t.since) and Have(date) then foot = Tr("Gezaehlt seit ", "Counted since ") .. date(Tr("%d.%m.%Y", "%Y-%m-%d"), t.since) end
        if #rows > MAX_ROWS then
            foot = foot .. string.format(Tr("   Zonen %.0f-%.0f von %.0f (Mausrad)", "   zones %.0f-%.0f of %.0f (mouse wheel)"),
                                         offset + 1, offset + shown, #rows)
        end
    end
    win.foot:SetText(foot)
    Try(win.sessionButton, all and "Enable" or "Disable")            -- the button of what is shown is greyed
    Try(win.totalButton, all and "Disable" or "Enable")
    win:SetHeight(TOP + math.max(shown, 1) * ROW_H + BOTTOM)
end

local drawError = false
local function SafeRender()
    local ok, err = pcall(Render)
    if not ok and not drawError then
        drawError = true
        Say(Tr("Details: Fehler beim Zeichnen: ", "Details: error while drawing: ") .. tostring(err))
    end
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

local function Show(total)
    all, offset = total, 0
    SafeRender()
end

local function Build()
    if win then return end
    if not (Have(CreateFrame) and UIParent) then error("no frame API") end
    local f = CreateFrame("Frame", nil, UIParent, BackdropTemplateMixin and "BackdropTemplate" or nil)
    win = f
    f.rows = {}
    f:SetWidth(MIN_W)
    f:SetHeight(TOP + BOTTOM)
    ApplyPosition()
    Try(f, "SetFrameStrata", "HIGH")
    Try(f, "SetClampedToScreen", true)
    Try(f, "SetMovable", true)
    Try(f, "EnableMouse", true)
    Try(f, "RegisterForDrag", "LeftButton")
    f:SetScript("OnDragStart", StartMove)
    f:SetScript("OnDragStop", StopMove)
    Try(f, "EnableMouseWheel", true)
    f:SetScript("OnMouseWheel", function(_, delta)
        if not Finite(delta) then return end
        offset = offset - delta                          -- Render keeps it inside the list
        SafeRender()
    end)
    Try(f, "SetBackdrop", { bgFile = "Interface\\Tooltips\\UI-Tooltip-Background", edgeFile = "Interface\\Tooltips\\UI-Tooltip-Border",
                            edgeSize = 12, insets = { left = 3, right = 3, top = 3, bottom = 3 } })
    Try(f, "SetBackdropColor", 0, 0, 0, 0.9)
    Try(f, "SetBackdropBorderColor", 0.6, 0.6, 0.6, 1)
    f.title = f:CreateFontString(nil, "OVERLAY", "GameFontHighlight")
    f.title:SetPoint("TOPLEFT", f, "TOPLEFT", 10, -9)
    local key = Live.CharKey()
    f.title:SetText("StatTracker - Details" .. (key and (": " .. key) or ""))
    f.close = CreateFrame("Button", nil, f, "UIPanelCloseButton")
    f.close:SetPoint("TOPRIGHT", f, "TOPRIGHT", 2, 2)
    f.close:SetScript("OnClick", function() Details.Close() end)
    f.sessionButton = Button(Tr("Sitzung", "Session"), 10, 90, function() Show(false) end)
    f.totalButton = Button(Tr("Gesamt", "Total"), 104, 90, function() Show(true) end)
    f.head = Line(-54)
    f.sum = Line(-72)
    f.foot = f:CreateFontString(nil, "OVERLAY", "GameFontDisableSmall")
    f.foot:SetPoint("BOTTOMLEFT", f, "BOTTOMLEFT", 10, 8)
    Details.window = f
end

function Details.Open()
    Build()
    win:Show()
    SafeRender()
    tickGen = tickGen + 1
    Tick(tickGen)
end

function Details.Close()
    if win then win:Hide() end
    tickGen = tickGen + 1
end

-- The button of the live window.
function Live.ToggleDetails()
    local ok, err = pcall(function()
        if win and win:IsShown() then Details.Close() else Details.Open() end
    end)
    if not ok then Say(Tr("Details nicht moeglich: ", "Details not possible: ") .. tostring(err)) end
end
