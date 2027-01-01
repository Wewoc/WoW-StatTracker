-- SPDX-License-Identifier: GPL-3.0-or-later
-- Copyright (C) 2026 Wewoc (github.com/wewoc)
-- StatTrackerGather.lua (Retail and WoW Forever)
-- How long the character of a session stays where (seconds per zone, per instance and on flight paths, "travel") and what it gathers
-- there: herbalism, mining, skinning, fishing and disenchanting (no wood). This file only counts in memory and writes no saved variable: StatTrackerSessions.lua asks for the counters when it writes the record of the session
-- and stays the only writer of StatTrackerSessions.
--
-- What ends up there:
--   record.zones = { [zone] = { time = seconds, afk = seconds of them flagged AFK (missing: the client cannot tell),
--                                combat, dead, rested, group = seconds of them in combat, dead or a ghost, resting (inn or city) and in a
--                                group (each missing: the client cannot tell, or the record began without it; they overlap),
--                                gather = { [kind] = { nodes = n, items = { [itemID] = count } } } (missing: nothing gathered),
--                                deaths, quests = how often the character died / turned in a quest there,
--                                xp, levels, gained, spent, kills, blows = what was won there, told by StatTrackerLive.lua (Gather.Add):
--                                experience, levels (0.25 = a quarter), copper received and paid out, creatures killed, killing blows
--                                levelMin, levelMax = the level of the character while it was there
--                                (each missing: not counted, or the record began without it; never a made-up 0) } }
--   StatTrackerSessions.zoneNames = { [zone] = name in the language of the client }, itemNames = { [itemID] = name }
--   record.flightTimes = { [route] = seconds in the air, from the lost control to the landing } (a route is missing when one of its
--     counted flights has no time: a record begun by an older addon),
--   record.flights = { [route] = how often } (missing: no complete flight), StatTrackerSessions.flightRoutes = { [route] = { map = continent,
--     path = "x,y;x,y;..." } }: every way once, its points in 1/10000 of the continent's width and height;
--     route = "<continent>:<x,y of the start>:<x,y of the end>" of the first flight on it
--   kind = "herb", "mine", "skin", "fish" or "disenchant"; nodes = how many objects, corpses, casts of the line or items gave something
--   zone = "m<uiMapID>" (a map of the type Zone; a cave or a house counts to the zone around it), "i<instanceID>" or "taxi"
--
-- Rules:
--   * the zone only changes when the game names a map of the type Zone: at a border it answers with the continent for a moment, the
--     character then stays in the zone before; after a loading screen the time is not counted until the zone is known;
--   * combat, dead, rested and group are flags like AFK: the seconds since the last change go to the flags that were set then; a flag
--     that cannot be read stays what it was. The totals of dropped sessions (StatTrackerSessions.totals) do not keep these four;
--   * a self flown mount is no travel: only a flight path is (UnitOnTaxi);
--   * a flight is only recorded from its start to its landing: one with a /reload, a logout, a loading screen, a missing position or a second
--     continent is dropped (its time counts as travel all the same); flights with about the same start and the same end are one route, the
--     way back is another; the newest way of a route replaces the older one;
--   * a value the client marks as secret is not used; nothing is read from the game when the counters are asked for (the logout);
--   * an item counts when its loot slot is taken (once, the game may report a slot twice), with the number the loot window shows;
--   * loot is gathering when the client calls it fishing loot, or when it follows a cast of a gathering spell at once and comes from
--     the right kind of source (a chest or a normal corpse without such a cast is not); the spells are told by their names, the ids
--     differ between the clients and the ranks;
--   * the Tauren harvest of WoW Forever first grows a duplicate of a herb and harvests that: the original, taken with the normal
--     cast soon after in the same zone and giving one of the same items, is the same node (only its items count);
--   * after a /reload the counting goes on with the record of the session (the first minute of a session has no record yet).
--
-- Gather.Place(zone) says where a zone "m<id>" lies, for a map in the program: its continent, the rectangle of the zone on it
-- and the art tiles of the continent. It only asks the game and keeps nothing; StatTrackerSessions.lua saves what it answers.
-- Gather.FlightNames(map, path) names the two ends of a way: the flight point of the game closest to each, if one is close enough.
-- Gather.Continents() and Gather.Art(map) give the map window every continent of the game, also those never visited.

local ADDON, ns = ...
if type(ns) ~= "table" then ns = {} end
local Gather = {}
ns.Gather = Gather

local MAP_ZONE = 3                              -- Enum.UIMapType.Zone
local MAP_CONTINENT = 2                         -- Enum.UIMapType.Continent
local MAP_STEPS = 6                             -- how far up from a map the zone is searched
local AREA_GRID = 12                            -- points across and down a zone's rectangle, to find one inside it
local MAX_MAP = 4000                            -- map ids asked for the continents
local RECHECK = { 1, 3, 10 }                    -- seconds after an event: the map and UnitOnTaxi answer late

local FLIGHT_STEP = 5                           -- seconds between two points of a flight
local TAKEOFF_WAIT = 11                         -- seconds from the lost control to the flag of the flight at most (the last RECHECK)
local SAME_PLACE = 100                          -- 1/10000 of the continent: starts (or ends) this close are the same place
local MAX_POINTS = 720                          -- an hour; more is no flight path

local LOOT_WAIT = 3                             -- seconds between a gathering cast and its loot window at most
local ITEM_SLOT = 1                             -- Enum.LootSlotType.Item

local DUPLICATE_WAIT = 120                      -- seconds from the duplicate to the original at most
local DUPLICATE_SPELLS = { 20552, 1312650 }     -- the Tauren harvest of WoW Forever

-- one id of every gathering spell seen or known: other ranks and clients carry the same name
local SPELLS = {
    [2366] = "herb", [11993] = "herb", [20552] = "herb", [1312650] = "herb",       -- the last two: DUPLICATE_SPELLS
    [2575] = "mine", [2576] = "mine", [195122] = "mine", [423341] = "mine", [471013] = "mine",
    [8613] = "skin",
    [13262] = "disenchant",
}
local SOURCES = {                               -- what the loot of a kind may come from (the start of its GUID)
    herb = { GameObject = true, Creature = true, Vehicle = true },
    mine = { GameObject = true, Creature = true, Vehicle = true },
    skin = { Creature = true, Vehicle = true },
    disenchant = { Item = true },
}

local names = {}                                -- [zone] = name, seen since the start of the addon
local itemNames = {}                            -- [itemID] = name
local armed = nil                               -- { kind, at, duplicate }: the last gathering cast that has no loot window yet
local grown = nil                               -- { source, zone, at, items }: what a duplicate gave, until its original is taken
local window = nil                              -- the slots of the open loot window that count: [slot] = { kind, item, count, source }
local kindOf = {}                               -- [source GUID] = kind: a window that is opened again (full bags) still counts
local counted = {}                              -- [kind .. source GUID] = true: the node is counted
local routes = {}                               -- [route] = { map, path }: the ways flown since the start of the addon
local flight = nil                              -- { map, points, session = bound }: the flight that is being recorded
local grounded = false                          -- the character was seen off a flight path: the next flight is seen from its start
local takeoff = nil                             -- { map, point, at }: where the control was lost last
local bound = nil                               -- { key, start, flights, zones, zone = current or nil, since = epoch, afk = flagged or nil }
local afkTracked = false
-- further flags of the character, counted like the AFK time: [field of a zone] = the game function that tells it and its events
local STATES = {
    combat = { api = "UnitAffectingCombat", unit = "player", events = { "PLAYER_REGEN_DISABLED", "PLAYER_REGEN_ENABLED" } },
    dead = { api = "UnitIsDeadOrGhost", unit = "player", events = { "PLAYER_DEAD", "PLAYER_ALIVE", "PLAYER_UNGHOST" } },
    rested = { api = "IsResting", events = { "PLAYER_UPDATE_RESTING" } },
    group = { api = "IsInGroup", events = { "GROUP_ROSTER_UPDATE" } },
}
local tracked = {}                              -- [field] = true: the client has the function and one of its events

local COUNTS = { "xp", "levels", "gained", "spent", "deaths", "quests", "kills", "blows" }      -- what is counted per zone besides the time
local isCount = {}
for _, field in ipairs(COUNTS) do isCount[field] = true end
local counting = {}                             -- [field] = true: this client counts it, every new zone starts it with 0

local function Have(fn) return type(fn) == "function" end
local function Finite(x) return type(x) == "number" and x == x and x ~= math.huge and x ~= -math.huge end

local function Readable(v)                      -- false for a secret value: it must not be compared, tested or used as a key
    if type(issecretvalue) ~= "function" then return true end
    return not issecretvalue(v)
end

local function Read(fn, ...)                    -- the first answer of a game function, or nil (missing, an error or a secret value)
    if not Have(fn) then return nil end
    local ok, value = pcall(fn, ...)
    if not ok or not Readable(value) then return nil end
    return value
end

local function Text(v)
    if type(v) == "string" and Readable(v) and v ~= "" then return v end
    return nil
end

-- ---------------------------------------------------------------------------------------------------- where the character is

local function Instance()                       -- "i<id>", name; or nil outside of instances
    if not Read(IsInInstance) or not Have(GetInstanceInfo) then return nil end
    local ok, name, _, _, _, _, _, _, id = pcall(GetInstanceInfo)
    if not ok or not Readable(id) or not Finite(id) then return nil end
    return "i" .. id, Text(name)
end

local function Zone()                           -- "m<id>", name; or nil when no map of the type Zone is known
    if type(C_Map) ~= "table" then return nil end
    local map = Read(C_Map.GetBestMapForUnit, "player")
    for _ = 1, MAP_STEPS do
        if not Finite(map) or map <= 0 then return nil end
        local info = Read(C_Map.GetMapInfo, map)
        if type(info) ~= "table" or not Readable(info.mapType) then return nil end
        if info.mapType == MAP_ZONE then return "m" .. map, Text(info.name) end
        map = info.parentMapID
        if not Readable(map) then return nil end
    end
    return nil
end
Gather.Zone = Zone                              -- StatTrackerMoves.lua counts on the same zone maps

local function Where()
    if Read(UnitOnTaxi, "player") then return "taxi", (Read(GetLocale) == "deDE") and "Reisezeit" or "Travel" end
    local zone, name = Instance()
    if zone then return zone, name end
    return Zone()
end

-- ---------------------------------------------------------------------------------------------------- the place on the map

local function Number(v) return Readable(v) and Finite(v) end

local function Art(map)                         -- the picture of a continent: its size, the size of a tile and the file of every tile; or nil
    local layers = Read(C_Map.GetMapArtLayers, map)
    local layer = type(layers) == "table" and layers[1] or nil
    if type(layer) ~= "table" then return nil end
    local art = { width = layer.layerWidth, height = layer.layerHeight, tileWidth = layer.tileWidth, tileHeight = layer.tileHeight }
    for _, field in ipairs({ "width", "height", "tileWidth", "tileHeight" }) do
        if not Number(art[field]) or art[field] <= 0 then return nil end
    end
    local files = Read(C_Map.GetMapArtLayerTextures, map, 1)
    if type(files) ~= "table" then return nil end
    art.tiles = {}
    for i, file in ipairs(files) do
        if not Number(file) then return nil end      -- a picture with a hole would be put together wrongly
        art.tiles[i] = file
    end
    return art.tiles[1] and art or nil
end

function Gather.Art(map)                        -- the picture of a map, or nil
    if type(C_Map) ~= "table" then return nil end
    return Art(map)
end

function Gather.Here()                          -- the continent the character stands on (map id and name), or nil
    if type(C_Map) ~= "table" then return nil end
    local map = Read(C_Map.GetBestMapForUnit, "player")
    for _ = 1, MAP_STEPS do
        if not Number(map) or map <= 0 then return nil end
        local info = Read(C_Map.GetMapInfo, map)
        if type(info) ~= "table" or not Readable(info.mapType) then return nil end
        if info.mapType == MAP_CONTINENT then return map, Text(info.name) end
        map = info.parentMapID
    end
    return nil
end

local continents                                -- { { id, name } }, asked once
function Gather.Continents()
    if continents then return continents end
    if type(C_Map) ~= "table" or not Have(C_Map.GetMapInfo) then return {} end
    local out = {}
    for id = 1, MAX_MAP do
        local info = Read(C_Map.GetMapInfo, id)
        if type(info) == "table" and Readable(info.mapType) and info.mapType == MAP_CONTINENT and Text(info.name) then
            out[#out + 1] = { id = id, name = info.name }
        end
    end
    continents = out
    return out
end

-- The area of a zone as the game lights it up on its continent: { file, texX, texY (the used part of the picture), left, top, width, height
-- (where it goes, fractions of the continent) }, or nil. The game is asked at points of the zone's rectangle until one lies in the zone.
local function Area(id, map, minX, maxX, minY, maxY)
    if not Have(C_Map.GetMapInfoAtPosition) or not Have(C_Map.GetMapHighlightInfoAtPosition) then return nil end
    for j = 1, AREA_GRID do
        for i = 1, AREA_GRID do
            local x = minX + (maxX - minX) * (i - 0.5) / AREA_GRID
            local y = minY + (maxY - minY) * (j - 0.5) / AREA_GRID
            local info = Read(C_Map.GetMapInfoAtPosition, map, x, y)
            if type(info) == "table" and Readable(info.mapID) and info.mapID == id then
                local ok, file, _, texX, texY, w, h, left, top = pcall(C_Map.GetMapHighlightInfoAtPosition, map, x, y)
                if ok and Number(file) and file > 0 and Number(texX) and texX > 0 and Number(texY) and texY > 0 and Number(w) and w > 0
                    and Number(h) and h > 0 and Number(left) and Number(top) then
                    return { file = file, texX = texX, texY = texY, left = left, top = top, width = w, height = h }
                end
            end
        end
    end
    return nil
end

-- { map = continent, rect = { minX, maxX, minY, maxY } } (fractions of the continent) and the continent { name, width, height, tileWidth,
-- tileHeight, tiles } (nil: no picture); nothing for a zone without a place (an instance, travel, a map that lies on no continent).
function Gather.Place(zone)
    local id = type(zone) == "string" and tonumber(zone:match("^m(%d+)$")) or nil
    if not id or type(C_Map) ~= "table" or not Have(C_Map.GetMapRectOnMap) then return nil end
    local map, info = id, nil
    for _ = 1, MAP_STEPS do
        info = Read(C_Map.GetMapInfo, map)
        if type(info) ~= "table" or not Readable(info.mapType) then return nil end
        if info.mapType == MAP_CONTINENT then break end
        map = info.parentMapID
        if not Number(map) or map <= 0 then return nil end
    end
    if info.mapType ~= MAP_CONTINENT then return nil end
    local ok, minX, maxX, minY, maxY = pcall(C_Map.GetMapRectOnMap, id, map)
    if not ok or not (Number(minX) and Number(maxX) and Number(minY) and Number(maxY)) or maxX <= minX or maxY <= minY then return nil end
    local art = Art(map)
    if art then art.name = Text(info.name) end
    return { map = map, rect = { minX, maxX, minY, maxY }, area = Area(id, map, minX, maxX, minY, maxY) }, art
end

-- ---------------------------------------------------------------------------------------------------- the flight points

local function FlightPoint(nodes, x, y)         -- the name of the flight point closest to x/y (1/10000 of the map), or nil: none close enough
    local best, distance = nil, nil
    for _, node in pairs(nodes) do
        local name = type(node) == "table" and Text(node.name) or nil
        local at = name and node.position
        -- "zzOLD..." are entries the game no longer uses; some lie exactly on a real flight point
        if type(at) == "table" and Number(at.x) and Number(at.y) and name:sub(1, 5) ~= "zzOLD" then
            local off = math.max(math.abs(at.x * 10000 - x), math.abs(at.y * 10000 - y))
            if off <= SAME_PLACE and (not distance or off < distance or (off == distance and name < best)) then best, distance = name, off end
        end
    end
    return best
end

-- A map can have no flight points of its own (Quel'Thalas in Retail): then those of its zones, moved into the coordinates of the map.
local function ZonePoints(map)
    if type(C_Map) ~= "table" or not Have(C_Map.GetMapRectOnMap) then return nil end
    local zones = Read(C_Map.GetMapChildrenInfo, map, MAP_ZONE, true)
    if type(zones) ~= "table" then return nil end
    local out = {}
    for _, info in pairs(zones) do
        local id = type(info) == "table" and Number(info.mapID) and info.mapID or nil
        local ok, minX, maxX, minY, maxY
        if id then ok, minX, maxX, minY, maxY = pcall(C_Map.GetMapRectOnMap, id, map) end
        if ok and Number(minX) and Number(maxX) and Number(minY) and Number(maxY) and maxX > minX and maxY > minY then
            local nodes = Read(C_TaxiMap.GetTaxiNodesForMap, id)
            for _, node in pairs(type(nodes) == "table" and nodes or {}) do
                local at = type(node) == "table" and node.position or nil
                -- a zone answers with the points of the whole continent: only those on the zone's own map count
                if type(at) == "table" and Number(at.x) and Number(at.y) and at.x >= 0 and at.x <= 1 and at.y >= 0 and at.y <= 1 then
                    out[#out + 1] = { name = node.name, position = { x = minX + at.x * (maxX - minX), y = minY + at.y * (maxY - minY) } }
                end
            end
        end
    end
    return next(out) and out or nil
end

-- The names of the start and the end of a way "x,y;x,y;..." on the map `map`: from, to (each nil without a flight point close enough),
-- and true when the game answered. It only asks the game and keeps nothing.
function Gather.FlightNames(map, path)
    if not Number(map) or type(path) ~= "string" or type(C_TaxiMap) ~= "table" then return nil end
    local x1, y1 = path:match("^(%d+),(%d+);")
    local x2, y2 = path:match(";(%d+),(%d+)$")
    if not x1 or not x2 then return nil end
    local nodes = Read(C_TaxiMap.GetTaxiNodesForMap, map)
    if type(nodes) ~= "table" or not next(nodes) then nodes = ZonePoints(map) end
    if not nodes then return nil end
    return FlightPoint(nodes, tonumber(x1), tonumber(y1)), FlightPoint(nodes, tonumber(x2), tonumber(y2)), true
end

-- ---------------------------------------------------------------------------------------------------- counting

local function CopyGather(gather)
    if type(gather) ~= "table" then return nil end
    local out = {}
    for kind, entry in pairs(gather) do
        if type(kind) == "string" and type(entry) == "table" and Finite(entry.nodes) and type(entry.items) == "table" then
            local items = {}
            for item, count in pairs(entry.items) do
                if Finite(item) and Finite(count) then items[item] = count end
            end
            out[kind] = { nodes = entry.nodes, items = items }
        end
    end
    return next(out) and out or nil
end

local function Copy(zones)                      -- the counters of a record, without anything that is not a number
    local out = {}
    if type(zones) ~= "table" then return out end
    for zone, entry in pairs(zones) do
        if type(zone) == "string" and type(entry) == "table" and Finite(entry.time) then
            out[zone] = { time = entry.time, afk = Finite(entry.afk) and entry.afk or nil, gather = CopyGather(entry.gather) }
            for field in pairs(STATES) do
                if Finite(entry[field]) then out[zone][field] = entry[field] end
            end
            for _, field in ipairs(COUNTS) do
                if Finite(entry[field]) then out[zone][field] = entry[field] end
            end
            if Finite(entry.levelMin) and Finite(entry.levelMax) then out[zone].levelMin, out[zone].levelMax = entry.levelMin, entry.levelMax end
        end
    end
    return out
end

local function CopyFlights(flights)
    local out = {}
    if type(flights) ~= "table" then return out end
    for id, count in pairs(flights) do
        if type(id) == "string" and Finite(count) then out[id] = count end
    end
    return out
end

local function Entry(zone)                      -- the counters of a zone of the bound session, made when needed
    local entry = bound.zones[zone]
    if not entry then
        entry = { time = 0 }
        if afkTracked then entry.afk = 0 end
        for field in pairs(tracked) do entry[field] = 0 end
        for field in pairs(counting) do entry[field] = 0 end
        bound.zones[zone] = entry
    end
    return entry
end

local function MarkLevel(entry, level)          -- the level of the character while it is in this zone
    if not Finite(level) then return end
    entry.levelMin = Finite(entry.levelMin) and math.min(entry.levelMin, level) or level
    entry.levelMax = Finite(entry.levelMax) and math.max(entry.levelMax, level) or level
end

local function Flush()                          -- the seconds since the last flush go to the current zone
    if not bound then return end
    local now = time()
    if bound.zone and Finite(bound.since) then
        local seconds = math.max(0, now - bound.since)
        local entry = Entry(bound.zone)
        entry.time = entry.time + seconds
        if bound.afk and entry.afk then entry.afk = entry.afk + seconds end
        for field in pairs(tracked) do
            if bound.states[field] and entry[field] then entry[field] = entry[field] + seconds end
        end
        if seconds > 0 then MarkLevel(entry, bound.level) end
    end
    bound.since = now
end

local function ReadStates(b)                    -- what the game says now; only after a Flush, or for a session that was just bound
    for field in pairs(tracked) do
        local state = STATES[field]
        local value = Read(_G[state.api], state.unit)
        if value ~= nil then b.states[field] = value and true or false end
    end
end

local function ReadLevel(b, told)               -- the level an event told, else the one of the game; kept as it was when neither is usable
    local level = told
    if not (Readable(level) and Finite(level) and level > 0) then level = Read(UnitLevel, "player") end
    if Finite(level) and level > 0 then b.level = level end
end

local function Bind()                           -- the counters of the session of the logged-in character, or nil
    local sessions = ns.Sessions
    local s = type(sessions) == "table" and Have(sessions.Current) and sessions.Current() or nil
    if not s then
        bound = nil
        return nil
    end
    if bound and bound.key == s.key and bound.start == s.start then return bound end
    local record = Have(sessions.Record) and sessions.Record(s.key, s.start) or nil
    bound = { key = s.key, start = s.start, zones = Copy(record and record.zones), since = time(),
        flights = CopyFlights(record and record.flights), flightTimes = CopyFlights(record and record.flightTimes), states = {} }
    ReadStates(bound)
    ReadLevel(bound)
    bound.afk = afkTracked and Read(UnitIsAFK, "player") and true or nil
    return bound
end

-- ---------------------------------------------------------------------------------------------------- flight paths

local function Spot(map)                        -- where the character is on a map, in 1/10000 of its width and height; or nil
    local at = Read(C_Map.GetPlayerMapPosition, map, "player")
    if type(at) ~= "table" or not Number(at.x) or not Number(at.y) then return nil end
    if at.x < 0 or at.x > 1 or at.y < 0 or at.y > 1 then return nil end
    return { math.floor(at.x * 10000 + 0.5), math.floor(at.y * 10000 + 0.5) }
end

local function Known(map, first, last)          -- the id of the closest known route with about the same start and end, or nil
    local best, distance = nil, nil
    local function Look(list)
        if type(list) ~= "table" then return end
        for id in pairs(list) do
            local m, x1, y1, x2, y2 = tostring(id):match("^(%d+):(%d+),(%d+):(%d+),(%d+)$")
            if m and tonumber(m) == map then
                local off = math.max(math.abs(x1 - first[1]), math.abs(y1 - first[2]), math.abs(x2 - last[1]), math.abs(y2 - last[2]))
                if off <= SAME_PLACE and (not distance or off < distance or (off == distance and id < best)) then best, distance = id, off end
            end
        end
    end
    Look(routes)
    Look(type(StatTrackerSessions) == "table" and StatTrackerSessions.flightRoutes)
    return best
end

local function AddPoint(points, point)
    local last = points[#points]
    if not last or last[1] ~= point[1] or last[2] ~= point[2] then points[#points + 1] = point end
end

local function Landed(b, done)                  -- a complete flight: its way is kept (the newest one wins) and it is counted
    local points = done.points
    if #points < 2 then return end
    local first, last = points[1], points[#points]
    local id = Known(done.map, first, last)
        or string.format("%d:%d,%d:%d,%d", done.map, first[1], first[2], last[1], last[2])
    local path = {}
    for i, point in ipairs(points) do path[i] = string.format("%d,%d", point[1], point[2]) end
    routes[id] = { map = done.map, path = table.concat(path, ";") }
    local before = b.flights[id] or 0
    b.flights[id] = before + 1
    -- a time only when it covers every counted flight of the route, never a part of them
    local seconds = math.max(0, time() - done.started)
    if before == 0 then
        b.flightTimes[id] = seconds
    elseif b.flightTimes[id] then
        b.flightTimes[id] = b.flightTimes[id] + seconds
    end
end

local function Fly(step)                        -- looks at the flight; step: it is time for a point
    local on = Read(UnitOnTaxi, "player")
    local b = Bind()
    if type(on) ~= "boolean" or not b or type(C_Map) ~= "table" then
        flight, grounded, takeoff = nil, false, nil
        return
    end
    if not flight then
        if not on then
            grounded = true
        elseif grounded then                    -- one try per flight: what is not seen from its start is not recorded
            grounded = false
            if takeoff and time() - takeoff.at <= TAKEOFF_WAIT then
                flight = { map = takeoff.map, points = { takeoff.point }, session = b, started = takeoff.at }
            end
            takeoff = nil
        end
        return
    end
    local here = Gather.Here()
    local point = (step or not on) and Spot(flight.map) or nil
    if flight.session ~= b or (here and here ~= flight.map) or ((step or not on) and not point) or #flight.points >= MAX_POINTS then
        flight = nil                            -- a flight with a hole or on two continents is no route
        grounded = not on
        return
    end
    if point then AddPoint(flight.points, point) end
    if not on then
        local done = flight
        flight, grounded = nil, true
        Landed(b, done)
    end
end

local function Watch(step)                      -- Fly, and a point every few seconds while a flight lasts; an error ends the recording of it
    local before = flight
    if not pcall(Fly, step) then flight, grounded, takeoff = nil, false, nil end
    if not flight or (flight == before and not step) then return end
    if type(C_Timer) ~= "table" or not Have(C_Timer.After) then
        flight = nil
        return
    end
    local this = flight
    C_Timer.After(FLIGHT_STEP, function()
        if flight == this then Watch(true) end
    end)
end

local function OnControlLost()                  -- a flight may begin: this is where (the flag of the flight may come later)
    takeoff = nil
    if flight or not grounded or type(C_Map) ~= "table" then return end
    local map = Gather.Here()
    local point = map and Spot(map)
    if point then takeoff = { map = map, point = point, at = time() } end
end

-- The flights of this session { [route] = how often }, the ways of these routes flown since the start of the addon { [route] = { map, path } }
-- and the seconds of the routes { [route] = seconds } (copies), or nil. Reads nothing from the game; a flight that is not over is not in it.
function Gather.Flights(key, start)
    if not bound or bound.key ~= key or bound.start ~= start or not next(bound.flights) then return nil end
    local flights, ways, times = {}, {}, {}
    for id, count in pairs(bound.flights) do
        flights[id] = count
        times[id] = bound.flightTimes[id]
        if routes[id] then ways[id] = { map = routes[id].map, path = routes[id].path } end
    end
    return flights, ways, times
end

local function Update()
    local b = Bind()
    if not b then return end
    local zone, name = Where()
    Flush()
    ReadStates(b)
    Watch()
    if not zone then return end                 -- not known: stay where the character was
    b.zone = zone
    if name then names[zone] = name end
end

local function Soon()                           -- now, and again a little later
    pcall(Update)
    if type(C_Timer) ~= "table" or not Have(C_Timer.After) then return end
    for _, delay in ipairs(RECHECK) do
        C_Timer.After(delay, function() pcall(Update) end)
    end
end

local function OnLoadingScreen()                -- what came before counts to the zone before; the new one is not known yet
    local b = Bind()
    if not b then return end
    Flush()
    ReadLevel(b)
    b.zone = nil
    flight, grounded, takeoff = nil, false, nil
    Soon()
end

local function OnFlags(unit)
    if unit ~= nil and unit ~= "player" then return end
    local b = Bind()
    if not b then return end
    Flush()
    b.afk = Read(UnitIsAFK, "player") and true or nil
end

local function OnLevelUp(level)                 -- the time so far counts to the old level
    local b = Bind()
    if not b then return end
    Flush()
    ReadLevel(b, level)
end

-- Something that was won in the current zone (see COUNTS). An amount of 0 says that the client counts it; without a zone (a loading
-- screen) the amount belongs to no zone.
function Gather.Add(field, amount)
    if not isCount[field] or not Finite(amount) or amount < 0 then return end
    counting[field] = true
    local b = Bind()
    if not b or not b.zone then return end
    local entry = Entry(b.zone)
    entry[field] = (Finite(entry[field]) and entry[field] or 0) + amount
    MarkLevel(entry, b.level)
end

local function OnState(event)
    local b = Bind()
    if not b then return end
    Flush()
    ReadStates(b)
    -- the two events of the combat say it themselves
    if tracked.combat and event == "PLAYER_REGEN_DISABLED" then b.states.combat = true end
    if tracked.combat and event == "PLAYER_REGEN_ENABLED" then b.states.combat = false end
end

-- ---------------------------------------------------------------------------------------------------- gathering

local function SpellName(id)
    local name
    if type(C_Spell) == "table" then name = Read(C_Spell.GetSpellName, id) end
    return Text(name or Read(GetSpellInfo, id))
end

local function GatherKind(spell)                -- the kind of a cast spell, or nil
    if not Readable(spell) or not Finite(spell) then return nil end
    if SPELLS[spell] then return SPELLS[spell] end
    local name = SpellName(spell)
    if not name then return nil end
    for id, kind in pairs(SPELLS) do
        if SpellName(id) == name then return kind end
    end
    return nil
end

local function IsDuplicate(spell)               -- the cast harvests the duplicate of a herb
    local name = SpellName(spell)
    for _, id in ipairs(DUPLICATE_SPELLS) do
        if spell == id or (name and SpellName(id) == name) then return true end
    end
    return false
end

local function OnCast(unit, _, spell)
    if unit ~= "player" then return end
    local kind = GatherKind(spell)
    if kind then armed = { kind = kind, at = time(), duplicate = kind == "herb" and IsDuplicate(spell) } end
end

-- A window with the original of a grown duplicate: its node is already counted.
local function TakeOriginal(slots)
    local b = Bind()
    if not grown or not b or b.zone ~= grown.zone or time() - grown.at > DUPLICATE_WAIT then return end
    for _, found in pairs(slots) do
        if found.kind == "herb" and grown.items[found.item] then
            for _, other in pairs(slots) do counted[other.kind .. other.source] = true end
            grown = nil
            return
        end
    end
end

local function Slot(slot, fishing, fresh)       -- what a slot of the loot window counts as, or nil
    if Read(GetLootSlotType, slot) ~= ITEM_SLOT then return nil end
    local source = Text(Read(GetLootSourceInfo, slot))
    local link = Text(Read(GetLootSlotLink, slot))
    local item = link and tonumber(link:match("item:(%d+)"))
    if not source or not item or not Have(GetLootSlotInfo) then return nil end
    local ok, _, name, count = pcall(GetLootSlotInfo, slot)
    if not ok or not Readable(count) or not Finite(count) or count <= 0 then return nil end
    local kind = fishing and "fish" or kindOf[source]
    if not kind and fresh and SOURCES[fresh][source:match("^%a+") or ""] then kind = fresh end
    if not kind then return nil end
    return { kind = kind, item = item, name = Text(name), count = count, source = source }
end

local function OnLoot()                         -- LOOT_READY and LOOT_OPENED, the first one with something in it counts
    if window then return end
    local total = Read(GetNumLootItems)
    if not Finite(total) then return end
    local fishing = Read(IsFishingLoot) and true or false
    local fresh = armed and time() - armed.at <= LOOT_WAIT and armed.kind or nil
    local slots = {}
    for slot = 1, total do
        local found = Slot(slot, fishing, fresh)
        if found then
            slots[slot] = found
            kindOf[found.source] = found.kind
        end
    end
    if not next(slots) then return end
    if fresh and armed.duplicate then
        for _, found in pairs(slots) do found.duplicate = true end
    elseif fresh == "herb" then
        TakeOriginal(slots)
    end
    window, armed = slots, nil
end

local function OnTaken(slot)
    local found = window and Readable(slot) and window[slot]
    if not found then return end
    window[slot] = nil                          -- the game may report the same slot again
    local b = Bind()
    if not b or not b.zone then return end
    local entry = Entry(b.zone)
    entry.gather = entry.gather or {}
    local kind = entry.gather[found.kind] or { nodes = 0, items = {} }
    entry.gather[found.kind] = kind
    kind.items[found.item] = (kind.items[found.item] or 0) + found.count
    if not counted[found.kind .. found.source] then
        counted[found.kind .. found.source] = true
        kind.nodes = kind.nodes + 1
    end
    if found.name then itemNames[found.item] = found.name end
    if found.duplicate then
        if not grown or grown.source ~= found.source then grown = { source = found.source, items = {} } end
        grown.zone, grown.at, grown.items[found.item] = b.zone, time(), true
    end
end

-- For the live window: the zone the character is in (zone, name, time and afk of this session there; missing while it is not known) and what
-- the session gathered: pieces per kind in this zone (here) and in all zones (total), and per item { count, name }. nil: no counters for
-- this session. Reads nothing from the game; the names of items of before a /reload are the saved ones (only read).
function Gather.Now(key, start)
    if not bound or bound.key ~= key or bound.start ~= start then return nil end
    Flush()
    local saved = type(StatTrackerSessions) == "table" and StatTrackerSessions.itemNames
    if type(saved) ~= "table" then saved = {} end
    local out = { here = {}, total = {}, items = {} }
    for zone, entry in pairs(bound.zones) do
        for kind, found in pairs(entry.gather or {}) do
            for item, count in pairs(found.items) do
                out.total[kind] = (out.total[kind] or 0) + count
                if zone == bound.zone then out.here[kind] = (out.here[kind] or 0) + count end
                local one = out.items[item] or { count = 0, name = itemNames[item] or Text(saved[item]) }
                one.count = one.count + count
                out.items[item] = one
            end
        end
    end
    local entry = bound.zone and bound.zones[bound.zone]
    if entry then out.zone, out.name, out.time, out.afk = bound.zone, names[bound.zone], entry.time, entry.afk end
    return out
end

-- The counters of this session as they are now and the names of their zones (copies), or nil. Reads nothing from the game.
function Gather.Zones(key, start)
    if not bound or bound.key ~= key or bound.start ~= start then return nil end
    Flush()
    local zones = Copy(bound.zones)
    if not next(zones) then return nil end
    local known, items = {}, {}
    for zone, entry in pairs(zones) do
        known[zone] = names[zone]
        for _, kind in pairs(entry.gather or {}) do
            for item in pairs(kind.items) do items[item] = itemNames[item] end
        end
    end
    return zones, known, items
end

-- ---------------------------------------------------------------------------------------------------- events

if Have(CreateFrame) then
    local frame = CreateFrame("Frame")
    local function Register(event) return (pcall(frame.RegisterEvent, frame, event)) end     -- unknown to a client: the others still work
    Register("PLAYER_ENTERING_WORLD")
    if Have(UnitIsAFK) then afkTracked = Register("PLAYER_FLAGS_CHANGED") end
    for _, event in ipairs({ "ZONE_CHANGED", "ZONE_CHANGED_INDOORS", "ZONE_CHANGED_NEW_AREA",
                             "PLAYER_CONTROL_LOST", "PLAYER_CONTROL_GAINED" }) do
        Register(event)
    end
    for _, event in ipairs({ "UNIT_SPELLCAST_SUCCEEDED", "LOOT_READY", "LOOT_OPENED", "LOOT_SLOT_CLEARED", "LOOT_CLOSED" }) do
        Register(event)
    end
    local stateEvents = {}
    for field, state in pairs(STATES) do
        if Have(_G[state.api]) then
            for _, event in ipairs(state.events) do
                if Register(event) then stateEvents[event], tracked[field] = true, true end
            end
        end
    end
    Register("PLAYER_LEVEL_UP")
    if Register("PLAYER_DEAD") then counting.deaths = true end
    if Register("QUEST_TURNED_IN") then counting.quests = true end
    frame:SetScript("OnEvent", function(_, event, arg1, arg2, arg3)
        if event == "PLAYER_DEAD" then pcall(Gather.Add, "deaths", 1) end      -- also a flag event of "dead": no elseif
        if event == "PLAYER_LEVEL_UP" then
            pcall(OnLevelUp, arg1)
        elseif event == "QUEST_TURNED_IN" then
            pcall(Gather.Add, "quests", 1)
        elseif event == "PLAYER_ENTERING_WORLD" then
            pcall(OnLoadingScreen)
        elseif stateEvents[event] then
            pcall(OnState, event)
        elseif event == "PLAYER_FLAGS_CHANGED" then
            pcall(OnFlags, arg1)
        elseif event == "UNIT_SPELLCAST_SUCCEEDED" then
            pcall(OnCast, arg1, arg2, arg3)
        elseif event == "LOOT_READY" or event == "LOOT_OPENED" then
            pcall(OnLoot)
        elseif event == "LOOT_SLOT_CLEARED" then
            pcall(OnTaken, arg1)
        elseif event == "LOOT_CLOSED" then
            window = nil
        elseif event ~= "PLAYER_DEAD" then
            if event == "PLAYER_CONTROL_LOST" then pcall(OnControlLost) end
            pcall(Soon)
        end
    end)
end
