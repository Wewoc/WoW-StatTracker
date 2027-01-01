-- SPDX-License-Identifier: GPL-3.0-or-later
-- Copyright (C) 2026 Wewoc (github.com/wewoc)
-- StatTrackerMoves.lua (Retail and WoW Forever)
-- Where a character moves and how: once a second the position on the zone map is read, and a second of movement is added to the cell of a
-- grid for the way of moving. This file is the only writer of its own SavedVariable StatTrackerMoves; it reads no other one. It also keeps
-- the picture of every zone it counted in (and what of it was ever discovered) and where that map lies in the world, for a map in the program.
--
-- StatTrackerMoves (account-wide, in the same file as StatTrackerDB):
--   version = 1, source = "<time>-<number>"   made once and again after a reset: the program adds up different sources
--   off = true or nil                          recording switched off
--   chars = { ["Name-Realm"] = { ["m<uiMapID>:<GRID>x<rows>"] = { [way] = "column,row,seconds;..." } } }
--   spots = the same shape for what happened in a cell, never mixed with the ways of moving: "stay" (seconds there, standing or moving, not
--     while away from the keyboard), "combat" (seconds of those in a fight), "deaths" (number), "xp" (experience), "gold" (copper received,
--     but not while a vendor, the mail, the auction house, a trade or a bank is open: that gold was not earned at this place)
--     GRID cells across the zone map, rows down (about square cells); column and row from 0.
--     way: "foot", "swim", "mount", "fly" (a flying mount, or in the air without one), "form<id>" (GetShapeshiftFormID, only the forms of
--     movement in FORMS), "cheetah", "pack" (buffs)
--   art = { ["m<uiMapID>"] = { width, height, tileWidth, tileHeight, tiles = { fileID, ... },
--                              explored = { ["x:y:w:h"] = { x, y, w, h, files = { fileID, ... } } },   only ever added to
--                              world = { instance, north, south, west, east } } }   the edges of the zone map in the yards of the game
--                              world: x grows to the north, y to the west; the program finds the minimap tiles with it
--
-- Rules:
--   * movement is a change of the position since the last reading (the speed is secret in a fight); more than JUMP cells in a second (on foot and in slow forms)
--     is a teleport and does not count; after a loading screen the first reading only says where the character is;
--   * not counted: a flight path (also not the seconds between the lost control and its flag), a vehicle, an instance, dead or ghost;
--     ships and zeppelins cannot be told apart and count;
--   * spots follow the same limits and are not counted during a loading screen; a death counts although the character is dead then;
--   * what the client keeps secret (buffs in a fight) does not change the way: the last one that could be read is kept, else "foot";
--   * only finite numbers are saved; nothing is read from the game at the logout; a version of a newer addon is not touched.

local ADDON, ns = ...
if type(ns) ~= "table" then ns = {} end
local Moves = {}
ns.Moves = Moves

local VERSION = 1
local GRID = 200                                -- cells across a zone map
local TICK = 1                                  -- seconds between two readings
local SAVE_EVERY = 60                           -- readings until the counters become text in the saved variable
local JUMP = 5                                  -- cells in one reading: more is no movement
local TAKEOFF_WAIT = 11                         -- seconds the flag of a flight path may come after the lost control
local MAX_BUFFS = 60
local FORMS = { [1] = true, [2] = true, [3] = true, [4] = true, [5] = true, [8] = true, [16] = true, [27] = true, [29] = true,
                [31] = true, [32] = true, [33] = true, [34] = true, [35] = true, [36] = true }      -- druid forms and Ghost Wolf
local BUFFS = { [5118] = "cheetah", [13159] = "pack" }

local ready, frozen, ticking = false, false, false
local cells = {}                                -- [key][zone][way] = { [row * GRID + column] = seconds }
local spots = {}                                -- as cells, for what happened in a cell
local dirty = {}                                -- [counters] = { key, zone, way, root }: changed since they were written
local last = nil                                -- { map, x, y }: the reading before
local lastWay = nil                             -- the last way of moving that could be read
local lost = nil                                -- { at, held = { { key, zone, way, cell } } }: the control was lost, a flight may begin
local since = 0                                 -- readings since the counters were written
local current = nil                             -- the zone of the reading before, "m<id>"
local looked = {}                               -- [zone] = true: its picture was asked in this login
local revision = 0                              -- grows with every change of the counters, for the map window
local open = {}                                 -- [window] = true: a window is open in which gold only changes hands

local WINDOWS = {                               -- event = { window, true when it opens }
    MERCHANT_SHOW = { "merchant", true }, MERCHANT_CLOSED = { "merchant" },
    MAIL_SHOW = { "mail", true }, MAIL_CLOSED = { "mail" },
    AUCTION_HOUSE_SHOW = { "auction", true }, AUCTION_HOUSE_CLOSED = { "auction" },
    TRADE_SHOW = { "trade", true }, TRADE_CLOSED = { "trade" },
    BANKFRAME_OPENED = { "bank", true }, BANKFRAME_CLOSED = { "bank" },
    GUILDBANKFRAME_OPENED = { "guild", true }, GUILDBANKFRAME_CLOSED = { "guild" },
    PLAYER_INTERACTION_MANAGER_FRAME_SHOW = { "guild", true }, PLAYER_INTERACTION_MANAGER_FRAME_HIDE = { "guild" },
}

local function Have(fn) return type(fn) == "function" end
local function Finite(x) return type(x) == "number" and x == x and x ~= math.huge and x ~= -math.huge end

local function Readable(v)                      -- false for a secret value: it must not be compared, tested or used as a key
    if type(issecretvalue) ~= "function" then return true end
    return not issecretvalue(v)
end

local function Ask(fn, ...)                     -- true and the first answer (nil: the client has no such function); false: not readable
    if not Have(fn) then return true, nil end
    local ok, value = pcall(fn, ...)
    if not ok or not Readable(value) then return false, nil end
    return true, value
end

local function Is(fn, ...)                      -- a yes that could be read
    local _, value = Ask(fn, ...)
    return value and true or false
end

local function Tr(de, en)
    local _, locale = Ask(GetLocale)
    return locale == "deDE" and de or en
end

local function Say(text) print("|cff66ccffStatTracker|r: " .. text) end

local function NewSource()
    return string.format("%d-%06d", time(), math.random(0, 999999))
end

-- ---------------------------------------------------------------------------------------------------- saved data

local function InitSaved()
    if type(StatTrackerMoves) ~= "table" then StatTrackerMoves = {} end
    local db = StatTrackerMoves
    if type(db.version) == "number" and db.version > VERSION then
        frozen = true                           -- written by a newer addon: change nothing
        return
    end
    db.version = VERSION
    if type(db.source) ~= "string" then db.source = NewSource() end
    if type(db.chars) ~= "table" then db.chars = {} end
    if type(db.spots) ~= "table" then db.spots = {} end
    if type(db.art) ~= "table" then db.art = {} end
    ready = true
end

local function Counters(key, zone, way, root)   -- the counters in memory, read from the saved text at the first use; root: "chars" or "spots"
    local memory = root == "spots" and spots or cells
    local char = memory[key]
    if not char then char = {}; memory[key] = char end
    local place = char[zone]
    if not place then place = {}; char[zone] = place end
    local counters = place[way]
    if counters then return counters end
    counters = {}
    local saved = StatTrackerMoves[root or "chars"][key]
    local text = type(saved) == "table" and type(saved[zone]) == "table" and saved[zone][way] or nil
    if type(text) == "string" then
        for column, row, seconds in text:gmatch("(%d+),(%d+),(%d+)") do
            counters[tonumber(row) * GRID + tonumber(column)] = tonumber(seconds)
        end
    end
    place[way] = counters
    return counters
end

local function Add(key, zone, way, cell)
    local counters = Counters(key, zone, way)
    counters[cell] = (counters[cell] or 0) + TICK
    revision = revision + 1
    dirty[counters] = { key, zone, way, "chars" }
end

local function Mark(key, zone, what, cell, amount)     -- a spot; the map window of the movement does not change with it
    local counters = Counters(key, zone, what, "spots")
    counters[cell] = (counters[cell] or 0) + amount
    dirty[counters] = { key, zone, what, "spots" }
end

local function Write()                          -- the changed counters into the saved variable; asks the game nothing
    since = 0
    for counters, at in pairs(dirty) do
        local parts = {}
        for cell, seconds in pairs(counters) do
            if Finite(seconds) then
                parts[#parts + 1] = string.format("%d,%d,%d", cell % GRID, math.floor(cell / GRID), seconds)
            end
        end
        local key, zone, way = at[1], at[2], at[3]
        local chars = StatTrackerMoves[at[4]]
        if type(chars[key]) ~= "table" then chars[key] = {} end
        if type(chars[key][zone]) ~= "table" then chars[key][zone] = {} end
        chars[key][zone][way] = table.concat(parts, ";")
        dirty[counters] = nil
    end
end

local function Release()                        -- the seconds held after the lost control were no flight: they count
    local held = lost and lost.held or {}
    lost = nil
    for _, h in ipairs(held) do Add(h[1], h[2], h[3], h[4]) end
end

-- ---------------------------------------------------------------------------------------------------- the picture of a zone

local function Numbers(list)                    -- a copy of a list of finite numbers, or nil
    if type(list) ~= "table" then return nil end
    local out = {}
    for i, v in ipairs(list) do
        if not Readable(v) or not Finite(v) then return nil end
        out[i] = v
    end
    return out[1] and out or nil
end

local function Picture(map)                     -- the art of a zone map, without what was discovered; or nil
    if type(C_Map) ~= "table" then return nil end
    local _, layers = Ask(C_Map.GetMapArtLayers, map)
    local layer = type(layers) == "table" and layers[1] or nil
    if type(layer) ~= "table" then return nil end
    local art = { width = layer.layerWidth, height = layer.layerHeight, tileWidth = layer.tileWidth, tileHeight = layer.tileHeight }
    for _, field in ipairs({ "width", "height", "tileWidth", "tileHeight" }) do
        if not Readable(art[field]) or not Finite(art[field]) or art[field] <= 0 then return nil end
    end
    local _, files = Ask(C_Map.GetMapArtLayerTextures, map, 1)
    art.tiles = Numbers(files)
    return art.tiles and art or nil
end

local function Discover(map, art)               -- adds the discovered parts of the zone; none is ever taken away
    local api = type(C_MapExplorationInfo) == "table" and C_MapExplorationInfo.GetExploredMapTextures or nil
    local _, list = Ask(api, map)
    if type(list) ~= "table" then return end
    for _, t in ipairs(list) do
        local x, y, w, h = t.offsetX, t.offsetY, t.textureWidth, t.textureHeight
        local files = Numbers(t.fileDataIDs)
        if files and not t.isShownByMouseOver and Finite(x) and Finite(y) and Finite(w) and Finite(h) then
            if type(art.explored) ~= "table" then art.explored = {} end
            art.explored[string.format("%d:%d:%d:%d", x, y, w, h)] = { x = x, y = y, w = w, h = h, files = files }
        end
    end
end

local function World(map)                       -- where the zone map lies in the world, or nil
    local api = type(C_Map) == "table" and C_Map.GetWorldPosFromMapPos or nil
    if not Have(api) or not Have(CreateVector2D) then return nil end
    local function Corner(x, y)
        local ok, instance, at = pcall(api, map, CreateVector2D(x, y))
        if not ok or not Readable(instance) or not Finite(instance) or type(at) ~= "table" or not Have(at.GetXY) then return nil end
        local got, north, west = pcall(at.GetXY, at)
        if not got or not Readable(north) or not Readable(west) or not Finite(north) or not Finite(west) then return nil end
        return instance, north, west
    end
    local instance, north, west = Corner(0, 0)
    local other, south, east = Corner(1, 1)
    if not instance or instance ~= other or north <= south or west <= east then return nil end
    return { instance = instance, north = north, south = south, west = west, east = east }
end

local function Art(map, zone)                   -- the saved picture of the zone, made when it is missing; or nil
    local art = StatTrackerMoves.art[zone]
    if not looked[zone] then
        local now = Picture(map)
        if now then
            now.explored = type(art) == "table" and art.explored or nil
            now.world = World(map) or (type(art) == "table" and art.world or nil)
            art = now
            StatTrackerMoves.art[zone] = art
            looked[zone] = true
            Discover(map, art)
        end
    end
    return type(art) == "table" and art or nil
end

-- ---------------------------------------------------------------------------------------------------- the way of moving

local function Buff()                           -- the movement buff of the character or nil; false as second value: not readable
    local api = type(C_UnitAuras) == "table" and C_UnitAuras.GetAuraDataByIndex or nil
    if not Have(api) then return nil, true end
    for i = 1, MAX_BUFFS do
        local ok, aura = pcall(api, "player", i, "HELPFUL")
        if not ok or not Readable(aura) then return nil, false end
        if aura == nil then return nil, true end
        local id = aura.spellId
        if not Readable(id) then return nil, false end
        if BUFFS[id] then return BUFFS[id], true end
    end
    return nil, true
end

-- the ways that are fast enough to pass more than JUMP cells of a small map (a city) in a second: they have no such limit; a teleport made
-- in one of them would count one second at its end. Forms: travel (3), aquatic (4), ghost wolf (16), flight (27, 29)
local FAST = { mount = true, fly = true, cheetah = true, pack = true,
               form3 = true, form4 = true, form16 = true, form27 = true, form29 = true }

local function Way()
    local readable, mounted = Ask(IsMounted)
    if not readable then return lastWay or "foot" end
    local flying = Is(IsFlying)
    if mounted then return flying and "fly" or "mount" end
    local formRead, form = Ask(GetShapeshiftFormID)
    if not formRead then return lastWay or "foot" end
    if form and FORMS[form] then return "form" .. form end
    local buff, buffsRead = Buff()
    if buff then return buff end
    if not buffsRead and (lastWay == "cheetah" or lastWay == "pack") then return lastWay end
    if Is(IsSwimming) then return "swim" end
    return flying and "fly" or "foot"
end

-- ---------------------------------------------------------------------------------------------------- the reading

local function Here(dying)                      -- key, zone ("m<id>"), map, x, y of a character that can be counted; or nil
    local live = ns.Live
    if type(live) ~= "table" or live.frozen or not Have(live.CharKey) then return nil end
    if Is(UnitInVehicle, "player") or (not dying and Is(UnitIsDeadOrGhost, "player")) or Is(IsInInstance) then return nil end
    local gather = ns.Gather
    if type(gather) ~= "table" or not Have(gather.Zone) or type(C_Map) ~= "table" then return nil end
    local zone = gather.Zone()
    local map = zone and tonumber(zone:match("^m(%d+)$")) or nil
    if not map then return nil end
    local _, at = Ask(C_Map.GetPlayerMapPosition, map, "player")
    if type(at) ~= "table" or not Readable(at.x) or not Readable(at.y) or not Finite(at.x) or not Finite(at.y) then return nil end
    if at.x < 0 or at.x > 1 or at.y < 0 or at.y > 1 then return nil end
    local key = live.CharKey()
    if type(key) ~= "string" then return nil end
    return key, zone, map, at.x, at.y
end

local function CellOf(art, x, y)                -- the number of the cell and the rows of the grid of this zone map
    local rows = math.max(1, math.floor(GRID * art.height / art.width + 0.5))
    return math.min(rows - 1, math.floor(y * rows)) * GRID + math.min(GRID - 1, math.floor(x * GRID)), rows
end

local function Loading() return type(ns.Live) == "table" and ns.Live.away == true end

-- Something that happened where the character is now: counted in that cell. Nothing when the place cannot be counted.
local function Spot(what, amount)
    if not ready or frozen or StatTrackerMoves.off or Loading() or not Finite(amount) or amount <= 0 or Is(UnitOnTaxi, "player") then return end
    if what == "gold" and next(open) then return end
    local key, zone, map, x, y = Here(what == "deaths")
    if not key then return end
    local art = Art(map, zone)
    if not art then return end
    local cell, rows = CellOf(art, x, y)
    Mark(key, string.format("%s:%dx%d", zone, GRID, rows), what, cell, math.floor(amount))
end

function Moves.Spot(what, amount) pcall(Spot, what, amount) end

-- true while a window is open in which gold only changes hands (also for the zone counters, through StatTrackerLive.lua)
function Moves.Trading() return next(open) ~= nil end

local function Sample()
    if not ready or frozen or StatTrackerMoves.off then
        last, lost = nil, nil
        return
    end
    if Is(UnitOnTaxi, "player") then            -- a flight path: what was held since the lost control was its start
        last, lost = nil, nil
        return
    end
    if lost and time() - lost.at > TAKEOFF_WAIT then Release() end
    since = since + 1
    if since >= SAVE_EVERY then
        looked = {}                             -- newly discovered parts are picked up with the next reading
        Write()
    end
    local key, zone, map, x, y = Here()
    if not key then
        last = nil
        return
    end
    if zone ~= current then
        current = zone
        Write()
    end
    local art = Art(map, zone)
    if not art then
        last = nil
        return
    end
    local cell, rows = CellOf(art, x, y)
    local place = string.format("%s:%dx%d", zone, GRID, rows)
    if not Loading() and not Is(UnitIsAFK, "player") then
        Mark(key, place, "stay", cell, TICK)
        if Is(UnitAffectingCombat, "player") then Mark(key, place, "combat", cell, TICK) end
    end
    local way = Way()
    lastWay = way
    local before = last
    last = { map = map, x = x, y = y }
    if not before or before.map ~= map then return end
    local across, down = math.abs(x - before.x) * GRID, math.abs(y - before.y) * rows
    if across < 0.001 and down < 0.001 then return end
    if not FAST[way] and (across > JUMP or down > JUMP) then return end
    if lost then
        lost.held[#lost.held + 1] = { key, place, way, cell }
    else
        Add(key, place, way, cell)
    end
end

function Moves.Sample()                         -- one reading; an error must not stop the next one
    if not pcall(Sample) then last = nil end
end

-- ---------------------------------------------------------------------------------------------------- for the map window (only reading)

function Moves.Revision() return revision end

function Moves.Picture(zone)                -- the saved picture of a zone map, or nil
    if frozen or not ready then return nil end
    local art = StatTrackerMoves.art[zone]
    return type(art) == "table" and art or nil
end

-- Calls visit(zone, u, v, seconds) for every cell of this character: u and v are fractions of the zone map, seconds are those of one way of
-- moving. Nothing with data of a newer addon.
function Moves.Walked(key, visit)
    if frozen or not ready or type(key) ~= "string" then return end
    local places = {}                           -- ["m<id>:200x<rows>"] = { [way] = true }: the saved ones and those not written yet
    local function Note(list)
        if type(list) ~= "table" then return end
        for place, ways in pairs(list) do
            if type(place) == "string" and type(ways) == "table" then
                places[place] = places[place] or {}
                for way in pairs(ways) do places[place][way] = true end
            end
        end
    end
    Note(StatTrackerMoves.chars[key])
    Note(cells[key])
    for place, ways in pairs(places) do
        local zone, grid, rows = place:match("^(m%d+):(%d+)x(%d+)$")
        rows = tonumber(rows)
        if zone and tonumber(grid) == GRID and rows > 0 then
            for way in pairs(ways) do
                for cell, seconds in pairs(Counters(key, place, way)) do
                    visit(zone, (cell % GRID + 0.5) / GRID, (math.floor(cell / GRID) + 0.5) / rows, seconds)
                end
            end
        end
    end
end

-- ---------------------------------------------------------------------------------------------------- commands and events

function Moves.IsOn()                           -- the switch as saved (also for the options page, StatTrackerOptions.lua)
    return not (type(StatTrackerMoves) == "table" and StatTrackerMoves.off)
end

function Moves.SetOn(on)                        -- true when saved; false for data of a newer addon
    if frozen or not ready then return false end
    if on then
        StatTrackerMoves.off = nil
    else
        if lost then Release() end
        Write()
        StatTrackerMoves.off, last = true, nil
    end
    return true
end

local function Command(text)
    local word = tostring(text or ""):lower():match("^%s*(.-)%s*$")
    if frozen or not ready then
        Say(Tr("Bewegungen: gespeicherte Daten stammen von einem neueren Addon, nichts wird geaendert.",
               "Movement: the saved data is from a newer addon, nothing is changed."))
        return
    end
    local db = StatTrackerMoves
    if word == "off" or word == "on" then
        Moves.SetOn(word == "on")
    elseif word == "reset" then
        Say(Tr("Alle aufgezeichneten Bewegungen loeschen: /statmoves reset confirm",
               "Delete all recorded movement: /statmoves reset confirm"))
        return
    elseif word == "reset confirm" then
        db.source, db.chars, db.spots, db.art = NewSource(), {}, {}, {}
        cells, spots, dirty, looked, last, lost, current = {}, {}, {}, {}, nil, nil, nil
        revision = revision + 1
        Say(Tr("Bewegungen geloescht.", "Movement deleted."))
        return
    end
    Say(db.off and Tr("Bewegungen werden nicht aufgezeichnet. /statmoves on", "Movement is not recorded. /statmoves on")
        or Tr("Bewegungen werden aufgezeichnet. /statmoves off, /statmoves reset",
              "Movement is recorded. /statmoves off, /statmoves reset"))
end

local function Loop()
    C_Timer.After(TICK, function()
        Moves.Sample()
        Loop()
    end)
end

local function Start()                          -- once per start of the addon
    if ticking or type(C_Timer) ~= "table" or not Have(C_Timer.After) then return end
    ticking = true
    Loop()
end

if Have(CreateFrame) then
    local frame = CreateFrame("Frame")
    for _, event in ipairs({ "ADDON_LOADED", "PLAYER_ENTERING_WORLD", "PLAYER_LOGOUT",
                             "PLAYER_CONTROL_LOST", "PLAYER_CONTROL_GAINED", "PLAYER_DEAD" }) do
        pcall(frame.RegisterEvent, frame, event)
    end
    for event in pairs(WINDOWS) do pcall(frame.RegisterEvent, frame, event) end      -- an event the client does not know is left out
    frame:SetScript("OnEvent", function(self, event, arg1)
        if event == "ADDON_LOADED" then
            if arg1 ~= ADDON then return end
            pcall(InitSaved)
            self:UnregisterEvent("ADDON_LOADED")
        elseif not ready then
            return
        elseif WINDOWS[event] then
            local window = WINDOWS[event]
            -- the manager of interactions opens many windows; only the guild bank is one of ours
            if event:find("^PLAYER_INTERACTION") then
                local kinds = type(Enum) == "table" and Enum.PlayerInteractionType or nil
                if not kinds or arg1 ~= kinds.GuildBanker then return end
            end
            open[window[1]] = window[2]
        elseif event == "PLAYER_ENTERING_WORLD" then
            last, open = nil, {}
            pcall(Start)
        elseif event == "PLAYER_DEAD" then
            Moves.Spot("deaths", 1)
        elseif event == "PLAYER_CONTROL_LOST" then
            if not lost then lost = { at = time(), held = {} } end
        elseif event == "PLAYER_CONTROL_GAINED" then
            if lost and not Is(UnitOnTaxi, "player") then pcall(Release) end
        elseif event == "PLAYER_LOGOUT" then
            if lost then pcall(Release) end
            pcall(Write)
        end
    end)
end

if type(SlashCmdList) == "table" then
    SLASH_STATMOVES1 = "/statmoves"
    SlashCmdList["STATMOVES"] = function(msg) pcall(Command, msg) end
end
