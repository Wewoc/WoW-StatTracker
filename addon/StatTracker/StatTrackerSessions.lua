-- SPDX-License-Identifier: GPL-3.0-or-later
-- Copyright (C) 2026 Wewoc (github.com/wewoc)
-- StatTrackerSessions.lua (Retail and WoW Forever)
-- One record per play session of a character. The file keeps its own SavedVariable StatTrackerSessions; it never writes StatTrackerDB
-- (the scan) and never writes StatTrackerUI (it only reads the session that StatTrackerLive.lua keeps there). No scan is made: the five
-- statistics, the money and the played time are read by id through ns.Live.Values, like the live window does it.
--
-- StatTrackerSessions (account-wide, in the same file as StatTrackerDB):
--   version  = 1
--   sessions = { record, ... }                  oldest first, at most MAX_SESSIONS (1000): the oldest ones are dropped
--   totals = { ["Name-Realm"] = { since = epoch, zones = { [zone] = { time, afk, gather } },
--     flights = { [route] = how often } or nil } }    the zones and flights of the dropped sessions,
--     added up per character before a record leaves the list (totals + the records = everything counted); since = start of the oldest
--     one in the sum; afk is missing when one of the sessions did not know it. The program does not read it (it keeps the sessions itself).
--   first = { ["Name-Realm"] = { at = epoch, level = N or nil } }    since when a character is tracked, set once and never changed; a
--     character with older sessions gets the oldest of them and no level (the level of then is not known)
--   zoneNames = { [zone] = name }, itemNames = { [itemID] = name }
--   zonePlaces = { [zone] = { map = continent, rect = { minX, maxX, minY, maxY },
--     area = { file, texX, texY, left, top, width, height } or nil (the shape of the zone, Gather.Place) } }, maps = { [continent] = { name, width, height,
--     tileWidth, tileHeight, tiles = { fileID, ... } } }     where the zones lie on a map and the picture of it, asked from the game once
--                                                            per login for every zone in zoneNames (Gather.Place), also for older ones
--   flightRoutes = { [route] = { map = continent, path = "x,y;x,y;...", from = name or nil, to = name or nil } }
--     every route once, the newest way (StatTrackerGather.lua); routes stay when their sessions are dropped. from and to are the flight
--     points at the two ends, in the language of the client, asked from the game at a reading (Gather.FlightNames), also for older routes
-- record =
--   key = "Name-Realm", start = epoch, stop = epoch,       the session of one login; wall clock, without the character selection screen
--   afk = seconds flagged AFK (nil: the client cannot tell, never 0 then),
--   sampled = epoch of the last reading of the game: the values below are the ones of that moment (not of the logout),
--   playedTotal = seconds, playedEstimate = true|false,    played time of the character at `sampled` (an estimate between the game's answers)
--   money = { start = copper, stop = copper,               absolute values, the change is stop - start (the program calculates it);
--             gained = copper, spent = copper },           received / paid out in the session, both >= 0, gross per observation, from
--                                                          StatTrackerLive.lua (Observe): gained - spent = stop - start. Both are missing
--                                                          for a session that was not counted (never 0); `stop` is the money of the last
--                                                          observation (an event or a reading), `sampled` is the time of the last reading
--   warband = copper                                        the warband bank at the last reading that knew it (Retail; the bank belongs to
--                                                          the account, not to the character); missing when unknown or empty
--   stats = { [107] = { start, stop }, [1487] = ..., [60] = ..., [98] = ..., [328] = ... }   the five live statistics, absolute values
--   xp = { gained, levels, startLevel, stopLevel, progress }  experience and levels (1.25 = one level and a quarter) won in the session,
--                                                          counted by StatTrackerLive.lua; `gained` is missing when levels were skipped;
--                                                          the whole field is missing when nothing was counted (e.g. at the maximum level);
--                                                          `progress` = how far the character is into stopLevel (0 to under 1)
--   zones = { [zone] = { time, afk, gather, combat, dead, rested, group } }   where the time went and what was gathered there, counted by
--                                                            StatTrackerGather.lua (its header says what a zone and the fields are);
--                                                            the names are in StatTrackerSessions.zoneNames and itemNames
--   flights = { [route] = how often }                       the complete flights on flight paths, also from StatTrackerGather.lua (missing: none);
--   flightTimes = { [route] = seconds }                     how long these flights took together (a route is missing when not every one of its
--                                                            flights was timed; not kept in totals);
--                                                            the way of every route is once in StatTrackerSessions.flightRoutes
-- A value that is not known is missing from the record, never 0. Only finite numbers are saved (the program reads this file and stops
-- on anything else, e.g. inf or nan).
--
-- Rules:
--   * NOTHING IS READ FROM THE GAME AT THE LOGOUT: seen in the game, GetMoney answers 0 there (the character is already taken apart).
--     The values are read while the game runs: SAMPLE_FIRST seconds after a login or reload, then every SAMPLE_EVERY seconds, and
--     EVENT_DELAY seconds after a change of money, a kill or a turned-in quest. Every reading goes into the record of the session at once
--     (the table is saved at /reload and at the logout); the logout only closes the record (stop, AFK) and keeps the last values;
--   * the session is the one of StatTrackerUI.session (key and start): a login starts it, a /reload goes on with it, so the record of an
--     open session is replaced at every reading and at the logout (same key and start);
--   * a new record is only written for a session of at least MIN_SECONDS, or earlier when gold changed in it (a short login only to
--     collect the mail), experience was won or something was gathered; a record that exists is always updated;
--   * a value that a reading does not give stays what the record already had; a start value stays the first one that was known;
--   * the record is built completely first and put into the list last;
--   * start values are taken from the session as they are before the live file may fill missing ones (first 90 seconds);
--   * every API is checked before it is used, every handler runs in pcall (an error at the logout would be invisible and must not stop anything).
-- Limits: nothing is written when the game crashes or is killed (the file is only written at /reload and at a clean logout); the changes
-- of the last SAMPLE_EVERY seconds before the logout may be missing (the values are those of `sampled`); the AFK seconds of the first
-- MIN_SECONDS of a session are lost at a /reload (there is no record yet); with two game clients running at the same time the one that
-- ends last replaces the whole list. UnitIsAFK is the game's own flag (set by /afk or after some idle minutes): who idles without the flag
-- counts as active.

local ADDON, ns = ...
if type(ns) ~= "table" then ns = {} end
local Sessions = {}
ns.Sessions = Sessions

local VERSION = 1
local MAX_SESSIONS = 1000
local MIN_SECONDS = 60
local SAMPLE_FIRST = 20                         -- seconds after a login or reload until the first reading (the statistics of a login arrive late)
local SAMPLE_EVERY = 60                         -- seconds between two readings
local EVENT_DELAY = 2                           -- seconds after a change of money, a kill or a turned-in quest until the reading
local STAT_IDS = { 107, 1487, 60, 98, 328 }

local function Have(fn) return type(fn) == "function" end
local function Finite(x) return type(x) == "number" and x == x and x ~= math.huge and x ~= -math.huge end
local function First(a, b) if Finite(a) then return a end return b end
local function Now() return time() end

local function After(delay, fn)                 -- true when the timer was set
    if type(C_Timer) == "table" and Have(C_Timer.After) then
        C_Timer.After(delay, fn)
        return true
    end
    return false
end

local function NonFinite(v, depth)
    if type(v) == "number" then return not Finite(v) end
    if type(v) == "table" then
        if (depth or 0) > 6 then return true end
        for _, x in pairs(v) do
            if NonFinite(x, (depth or 0) + 1) then return true end
        end
    end
    return false
end

local ready = false                             -- the saved variable is set up and not written by a newer addon
local frozen = false
local bound = nil                               -- { key, start, afk = seconds, since = epoch or nil }: the session the AFK time is counted for
local afkTracked = false                        -- UnitIsAFK exists and the flag event could be registered
local latest = nil                              -- the newest reading { key, start, time, money, stats, playedTotal, playedEstimate }
local looping = false                           -- the timer for the regular readings runs
local pendingSample = false                     -- a reading after an event is already waiting
local placed = {}                               -- [zone] = true: its place on the map was asked in this login and answered
local asked = {}                                -- [route] = true: the names of its ends were asked in this login and answered

-- ---------------------------------------------------------------------------------------------------- the totals of dropped sessions

local function Sum(a, b) return (Finite(a) and a or 0) + (Finite(b) and b or 0) end

local function Plain(v)                          -- a copy of a table of the totals
    if type(v) ~= "table" then return v end
    local out = {}
    for key, x in pairs(v) do out[key] = Plain(x) end
    return out
end

local function AddGather(total, gather)          -- { [kind] = { nodes, items = { [item] = count } } }
    if type(gather) ~= "table" then return end
    for kind, entry in pairs(gather) do
        if type(kind) == "string" and type(entry) == "table" and type(entry.items) == "table" then
            total.gather = type(total.gather) == "table" and total.gather or {}
            local into = type(total.gather[kind]) == "table" and total.gather[kind] or {}
            total.gather[kind] = into
            into.nodes = Sum(into.nodes, entry.nodes)
            into.items = type(into.items) == "table" and into.items or {}
            for item, count in pairs(entry.items) do
                if Finite(item) and Finite(count) then into.items[item] = Sum(into.items[item], count) end
            end
        end
    end
end

local ZONE_COUNTS = { "xp", "levels", "gained", "spent", "deaths", "quests", "kills", "blows" }      -- see StatTrackerGather.lua

-- What was won in a zone: the sums of what the parts know; `counted` is the time of the parts that counted anything (what a rate per
-- hour has to be divided by, older sessions have none of this). Nothing known, nothing added.
local function AddCounts(total, entry)
    local any = false
    for _, field in ipairs(ZONE_COUNTS) do
        if Finite(entry[field]) then total[field], any = Sum(total[field], entry[field]), true end
    end
    if any then total.counted = Sum(total.counted, Finite(entry.counted) and entry.counted or entry.time) end
    if Finite(entry.levelMin) then total.levelMin = Finite(total.levelMin) and math.min(total.levelMin, entry.levelMin) or entry.levelMin end
    if Finite(entry.levelMax) then total.levelMax = Finite(total.levelMax) and math.max(total.levelMax, entry.levelMax) or entry.levelMax end
end

local function AddZones(into, zones)             -- adds { [zone] = { time, afk, gather, counts } }; afk stays only when every part knows it
    for zone, entry in pairs(zones) do
        if type(zone) == "string" and type(entry) == "table" and Finite(entry.time) then
            local total = into[zone]
            if type(total) ~= "table" then total = { time = 0, afk = 0 } into[zone] = total end
            total.time = Sum(total.time, entry.time)
            total.afk = (Finite(total.afk) and Finite(entry.afk)) and total.afk + entry.afk or nil
            AddGather(total, entry.gather)
            AddCounts(total, entry)
        end
    end
end

local function AddFlights(into, flights)         -- adds { [route] = how often }
    for route, count in pairs(type(flights) == "table" and flights or {}) do
        if type(route) == "string" and Finite(count) then into[route] = Sum(into[route], count) end
    end
end

-- Adds the zones and flights of a record to the totals of its character. The new totals of the character are built aside and put in place at the
-- end: an error leaves them as they were.
local function Fold(record)
    local zones = type(record.zones) == "table" and record.zones or {}
    local flown = {}
    AddFlights(flown, record.flights)
    if not next(zones) and not next(flown) then return end
    local db = StatTrackerSessions
    local old = type(db.totals) == "table" and db.totals[record.key] or nil
    local char = (type(old) == "table" and type(old.zones) == "table") and Plain(old) or { zones = {} }
    AddZones(char.zones, zones)
    if next(flown) then
        char.flights = type(char.flights) == "table" and char.flights or {}
        AddFlights(char.flights, flown)
    end
    char.since = Finite(char.since) and math.min(char.since, record.start) or record.start
    if type(db.totals) ~= "table" then db.totals = {} end
    db.totals[record.key] = char
end

local function Trim(list)                        -- a record only leaves the list once its zones are in the totals
    while #list > MAX_SESSIONS do
        if not pcall(Fold, list[1]) then return end
        table.remove(list, 1)
    end
end

-- ---------------------------------------------------------------------------------------------------- saved data

local function Usable(record)                   -- a record that is there is a table with a key and a finite start and stop; anything else is dropped
    return type(record) == "table" and type(record.key) == "string" and Finite(record.start) and Finite(record.stop)
        and record.stop >= record.start and not NonFinite(record)
end

local function InitSaved()
    if type(StatTrackerSessions) ~= "table" then StatTrackerSessions = {} end
    local db = StatTrackerSessions
    if type(db.version) == "number" and db.version > VERSION then
        frozen = true                           -- written by a newer addon: read nothing into it, change nothing
        return
    end
    db.version = VERSION
    local clean = {}
    if type(db.sessions) == "table" then
        for _, record in ipairs(db.sessions) do
            if Usable(record) then clean[#clean + 1] = record end
        end
    end
    Trim(clean)
    db.sessions = clean
    ready = true
end

local function Find(key, start)                 -- the record of this session (newest first search), and its place
    local list = StatTrackerSessions.sessions
    for i = #list, 1, -1 do
        local record = list[i]
        if record.key == key and record.start == start then return record, i end
    end
    return nil, nil
end

-- ---------------------------------------------------------------------------------------------------- the session and AFK

local function CurrentSession()                 -- StatTrackerUI.session of the logged-in character (only read), or nil
    local live = ns.Live
    if type(live) ~= "table" or live.frozen or not Have(live.CharKey) then return nil end
    local ui = StatTrackerUI
    local s = type(ui) == "table" and ui.session or nil
    if type(s) ~= "table" or type(s.key) ~= "string" or not Finite(s.start) or s.key ~= live.CharKey() then return nil end
    return s
end

local function IsAfk()                          -- true or false (the game may answer 1 or nil)
    local ok, flagged = pcall(UnitIsAFK, "player")
    return ok and flagged and true or false
end

-- Binds the AFK counter to the current session. Called at every use and compares with StatTrackerUI.session each time, so it does not
-- matter whether this file's frame or the live file's frame gets an event first.
local function Bind()
    local s = CurrentSession()
    if not s then
        bound = nil
        return nil, nil
    end
    if bound and bound.key == s.key and bound.start == s.start then return bound, s end
    local afk = nil
    if afkTracked then
        local record = Find(s.key, s.start)
        afk = (record and Finite(record.afk)) and record.afk or 0       -- a /reload goes on with the seconds already counted
    end
    bound = { key = s.key, start = s.start, afk = afk, since = nil }
    if afkTracked and IsAfk() then bound.since = Now() end
    return bound, s
end

local function OnFlags(unit)
    if unit ~= nil and unit ~= "player" then return end
    local b = Bind()
    if not b or not afkTracked then return end
    local afk = IsAfk()
    if afk and not b.since then
        b.since = Now()
    elseif not afk and b.since then
        b.afk = b.afk + math.max(0, Now() - b.since)
        b.since = nil
    end
end

function Sessions.Current()                     -- for StatTrackerGather.lua: the session of the logged-in character, or nil
    if not ready or frozen then return nil end
    return CurrentSession()
end

function Sessions.Record(key, start)            -- the record of a session (read only), or nil
    if not ready or frozen or type(StatTrackerSessions) ~= "table" then return nil end
    return (Find(key, start))
end

-- ---------------------------------------------------------------------------------------------------- the record

local function AddNames(field, known)           -- the names of zones and items and the ways of the routes, each kept once
    if type(known) ~= "table" then return end
    local db = StatTrackerSessions
    if type(db[field]) ~= "table" then db[field] = {} end
    for key, name in pairs(known) do
        local was = db[field][key]
        if field == "flightRoutes" and type(was) == "table" and type(name) == "table" then    -- a new way keeps the names of its ends
            name.from, name.to = name.from or was.from, name.to or was.to
        end
        db[field][key] = name
    end
end

local function Gathered(zones)
    for _, entry in pairs(zones or {}) do
        if type(entry) == "table" and entry.gather then return true end
    end
    return false
end

-- The time per zone for the record: the counters of StatTrackerGather.lua, else what the record had. The zones must never cost the
-- record: an error or a number that is not finite leaves them out. Their names go into the list of names once.
local function Zones(s, was)
    local gather = ns.Gather
    if type(gather) == "table" and Have(gather.Zones) then
        local ok, zones, known, items = pcall(gather.Zones, s.key, s.start)
        if ok and type(zones) == "table" and not NonFinite(zones) then
            return zones, known, items
        end
    end
    return type(was.zones) == "table" and was.zones or nil
end

-- The flights for the record: the counters of StatTrackerGather.lua, else what the record had. Like the zones they must never cost the record.
local function Flights(s, was)
    local gather = ns.Gather
    if type(gather) == "table" and Have(gather.Flights) then
        local ok, flights, ways, times = pcall(gather.Flights, s.key, s.start)
        if ok and type(flights) == "table" and type(ways) == "table" and not NonFinite(flights) and not NonFinite(ways) then
            if type(times) ~= "table" or not next(times) or NonFinite(times) then times = nil end
            return flights, ways, times
        end
    end
    return type(was.flights) == "table" and was.flights or nil, nil, type(was.flightTimes) == "table" and was.flightTimes or nil
end

-- For the details window (read only): the zones of a character, of the session `start` or of everything counted (all = true: the totals
-- of dropped sessions, the saved ones and the running one). { zones, since = start of the oldest part with zones, zoneNames, itemNames }
-- or nil. The running session comes from the counters, not from its saved record.
function Sessions.Overview(key, start, all)
    if not ready or frozen or type(StatTrackerSessions) ~= "table" then return nil end
    local db = StatTrackerSessions
    local zones, since = {}, nil
    local function Add(part, began)
        if type(part) ~= "table" or not next(part) then return end
        AddZones(zones, part)
        if Finite(began) then since = since and math.min(since, began) or began end
    end
    if all then
        local total = type(db.totals) == "table" and db.totals[key] or nil
        if type(total) == "table" then Add(total.zones, total.since) end
        for _, record in ipairs(db.sessions) do
            if record.key == key and record.start ~= start then Add(record.zones, record.start) end
        end
    end
    local now, known, items = Zones({ key = key, start = start }, Find(key, start) or {})
    Add(now, start)
    local out = { zones = zones, since = since, zoneNames = {}, itemNames = {} }
    for _, pair in ipairs({ { out.zoneNames, db.zoneNames, known }, { out.itemNames, db.itemNames, items } }) do
        for _, from in ipairs({ pair[2] or false, pair[3] or false }) do
            if type(from) == "table" then
                for id, name in pairs(from) do pair[1][id] = name end
            end
        end
    end
    return out
end

-- For the map window (read only): the flights of a character, of the session `start` or of everything counted (all = true, like Overview):
-- { [route] = { count, map, path } }; a route whose way is not known is left out.
function Sessions.Flown(key, start, all)
    if not ready or frozen or type(StatTrackerSessions) ~= "table" then return {} end
    local db = StatTrackerSessions
    local flown, out = {}, {}
    if all then
        local total = type(db.totals) == "table" and db.totals[key] or nil
        if type(total) == "table" then AddFlights(flown, total.flights) end
        for _, record in ipairs(db.sessions) do
            if record.key == key and record.start ~= start then AddFlights(flown, record.flights) end
        end
    end
    local now, ways = Flights({ key = key, start = start }, Find(key, start) or {})
    AddFlights(flown, now)
    local saved = type(db.flightRoutes) == "table" and db.flightRoutes or {}
    for route, count in pairs(flown) do
        local way = ways and ways[route] or saved[route]
        if type(way) == "table" and Finite(way.map) and type(way.path) == "string" then
            out[route] = { count = count, map = way.map, path = way.path }
        end
    end
    return out
end

local function Pair(start, stop)                -- { start, stop } with what is known, or nil
    if not Finite(start) and not Finite(stop) then return nil end
    local pair = {}
    if Finite(start) then pair.start = start end
    if Finite(stop) then pair.stop = stop end
    return pair
end

local function StartValues(s)                   -- the start values of the session as they are now (a copy)
    local stats, money = {}, nil
    if type(s.stats) == "table" then
        for _, id in ipairs(STAT_IDS) do
            if Finite(s.stats[id]) then stats[id] = s.stats[id] end
        end
    end
    if Finite(s.money) then money = s.money end
    return stats, money
end

local function TakeSample(s, values)            -- what a reading of ns.Live.Values() gave, as plain numbers
    local sample = { key = s.key, start = s.start, time = Now(), stats = {} }
    if type(values) ~= "table" then return sample end
    if type(values.gold) == "table" and Finite(values.gold.now) then sample.money = values.gold.now end
    if Finite(values.warband) then sample.warband = values.warband end
    if type(values.stats) == "table" then
        for _, entry in ipairs(values.stats) do
            if type(entry) == "table" and entry.id ~= nil and Finite(entry.number) then sample.stats[entry.id] = entry.number end
        end
    end
    if type(values.played) == "table" and Finite(values.played.total) then
        sample.playedTotal = values.played.total
        sample.playedEstimate = values.played.estimate and true or false
    end
    return sample
end

local function Experience(x)                    -- the field xp of a record from StatTrackerUI.session.xp (only read), or nil
    if type(x) ~= "table" or not (Finite(x.levels) and Finite(x.startLevel) and Finite(x.level)) then return nil end
    local out = { levels = x.levels, startLevel = x.startLevel, stopLevel = x.level }
    if not x.lost and Finite(x.gained) then out.gained = x.gained end
    if Finite(x.cur) and Finite(x.max) and x.cur >= 0 and x.cur < x.max then out.progress = x.cur / x.max end
    return out
end

-- Builds the record of the session and puts it into the list: start values from the record (the first known ones) or the session, stop
-- values from the newest reading or what the record already has. Reads nothing from the game. true when a record was written.
local function Store(b, s, startStats, startMoney)
    local stop = Now()
    if not Finite(stop) or stop < s.start then return false end
    local old, index = Find(s.key, s.start)
    local flows = Finite(s.gained) and Finite(s.spent) and s.gained + s.spent > 0       -- gold changed in this session
    local zones, zoneNames, itemNames = Zones(s, old or {})
    local xp = Experience(s.xp)
    local won = xp ~= nil and xp.levels > 0                                            -- experience was won in this session
    if not old and stop - s.start < MIN_SECONDS and not flows and not won and not Gathered(zones) then return false end
    if old then startStats, startMoney = {}, nil end        -- a record that exists keeps its start values: what the live file fills in later is not a start
    local sample = (latest and latest.key == s.key and latest.start == s.start) and latest or nil
    local was = old or {}
    local wasMoney = type(was.money) == "table" and was.money or {}
    local wasStats = type(was.stats) == "table" and was.stats or {}

    local record = { key = s.key, start = s.start, stop = stop }
    if afkTracked and Finite(b.afk) then
        local open = b.since and math.max(0, stop - b.since) or 0
        record.afk = b.afk + open
    end
    local sampled = First(sample and sample.time, was.sampled)
    if Finite(sampled) then record.sampled = sampled end
    if sample and Finite(sample.playedTotal) then
        record.playedTotal = sample.playedTotal
        record.playedEstimate = sample.playedEstimate and true or false
    elseif Finite(was.playedTotal) then
        record.playedTotal = was.playedTotal
        if type(was.playedEstimate) == "boolean" then record.playedEstimate = was.playedEstimate end
    end
    -- the end value is the money of the last observation (an event or a reading), which may be newer than `sampled`; the counters are the
    -- live file's (StatTrackerUI.session, only read here): gained - spent = stop - start. A session without them has neither field.
    local money = Pair(First(wasMoney.start, startMoney), First(s.moneyLast, First(sample and sample.money, wasMoney.stop)))
    if money then
        local gained, spent = First(s.gained, wasMoney.gained), First(s.spent, wasMoney.spent)
        if Finite(gained) and Finite(spent) then money.gained, money.spent = gained, spent end
        record.money = money
    end
    local warband = First(sample and sample.warband, was.warband)
    if Finite(warband) then record.warband = warband end
    local stats = {}
    for _, id in ipairs(STAT_IDS) do
        local wasPair = type(wasStats[id]) == "table" and wasStats[id] or {}
        local pair = Pair(First(wasPair.start, startStats[id]), First(sample and sample.stats[id], wasPair.stop))
        if pair then stats[id] = pair end
    end
    record.stats = stats
    record.xp = xp or (type(was.xp) == "table" and was.xp or nil)
    record.zones = zones
    local flights, ways, times = Flights(s, was)
    record.flights = flights
    record.flightTimes = times
    if NonFinite(record) then return false end

    AddNames("zoneNames", zoneNames)
    AddNames("itemNames", itemNames)
    AddNames("flightRoutes", ways)
    local list = StatTrackerSessions.sessions
    if old then
        list[index] = record
    else
        list[#list + 1] = record
        Trim(list)
    end
    return true
end

-- Since when the character of the session is tracked: written once.
local function Remember()
    local db = StatTrackerSessions
    local _, s = Bind()
    if not s or (type(db.first) == "table" and db.first[s.key] ~= nil) then return end
    local older = nil
    local total = type(db.totals) == "table" and db.totals[s.key] or nil
    if type(total) == "table" and Finite(total.since) then older = total.since end
    for _, record in ipairs(db.sessions) do
        if record.key == s.key and record.start < s.start then older = older and math.min(older, record.start) or record.start end
    end
    local first = { at = older or s.start }
    if not older then
        local ok, level = pcall(UnitLevel, "player")
        if ok and not (type(issecretvalue) == "function" and issecretvalue(level)) and Finite(level) and level > 0 then first.level = level end
    end
    if type(db.first) ~= "table" then db.first = {} end
    db.first[s.key] = first
end

--- { at = epoch, level = N or nil } of a character (read only), or nil.
function Sessions.First(key)
    if not ready or frozen or type(StatTrackerSessions) ~= "table" then return nil end
    local first = type(StatTrackerSessions.first) == "table" and StatTrackerSessions.first[key] or nil
    if type(first) ~= "table" or not Finite(first.at) then return nil end
    return { at = first.at, level = Finite(first.level) and first.level or nil }
end

-- Where the zones lie on a map: asked for every zone that has a name, once per login (a game patch may change the files of the picture).
-- A zone the game gives no place for is asked again at the next reading. Only finite values are saved.
local function PlaceZones()
    local gather = ns.Gather
    local db = StatTrackerSessions
    if type(gather) ~= "table" or not Have(gather.Place) or type(db.zoneNames) ~= "table" then return end
    for zone in pairs(db.zoneNames) do
        if not placed[zone] then
            local ok, place, art = pcall(gather.Place, zone)
            if ok and type(place) == "table" and not NonFinite(place) then
                placed[zone] = true
                if type(db.zonePlaces) ~= "table" then db.zonePlaces = {} end
                db.zonePlaces[zone] = place
                if type(art) == "table" and not NonFinite(art) then
                    if type(db.maps) ~= "table" then db.maps = {} end
                    db.maps[place.map] = art
                end
            end
        end
    end
end

-- The flight points at the ends of every route that lacks a name, asked once per login (again at the next reading without an answer).
local function NameRoutes()
    local gather = ns.Gather
    local routes = StatTrackerSessions.flightRoutes
    if type(gather) ~= "table" or not Have(gather.FlightNames) or type(routes) ~= "table" then return end
    for id, route in pairs(routes) do
        if type(route) == "table" and not (route.from and route.to) and not asked[id] then
            local ok, from, to, answered = pcall(gather.FlightNames, route.map, route.path)
            if ok and answered then
                asked[id] = true
                route.from, route.to = from or route.from, to or route.to
            end
        end
    end
end

-- A reading of the game (never at the logout): keeps the values and puts them into the record. true when a record was written.
function Sessions.Sample()
    if not ready or frozen or type(StatTrackerSessions) ~= "table" then return false end
    local live = ns.Live
    if type(live) ~= "table" or not Have(live.Values) then return false end
    local b, s = Bind()
    if not b then return false end
    local startStats, startMoney = StartValues(s)       -- before Values(): it may fill missing start values of a young session
    latest = TakeSample(s, live.Values())
    pcall(Remember)                                     -- before the record: the session itself is not an older one
    local written = Store(b, s, startStats, startMoney)
    pcall(PlaceZones)                                    -- after the record: it must never cost it
    pcall(NameRoutes)
    return written
end

-- The logout (also the one of a /reload): closes the record, reads nothing from the game. true when a record was written.
function Sessions.Finish()
    if not ready or frozen or type(StatTrackerSessions) ~= "table" then return false end
    local b, s = Bind()
    if not b then return false end
    local startStats, startMoney = StartValues(s)
    return Store(b, s, startStats, startMoney)
end

function Sessions.List()                        -- the records (read only), or an empty table
    if ready and type(StatTrackerSessions) == "table" then return StatTrackerSessions.sessions end
    return {}
end

-- ---------------------------------------------------------------------------------------------------- readings

local function Loop(delay)
    After(delay, function()
        pcall(Sessions.Sample)
        Loop(SAMPLE_EVERY)
    end)
end

local function StartLoop()                      -- once per start of the addon (a /reload starts it again)
    if looping or not (type(C_Timer) == "table" and Have(C_Timer.After)) then return end
    looping = true
    Loop(SAMPLE_FIRST)
end

local function SampleSoon()                     -- several events within the delay are one reading
    if pendingSample then return end
    pendingSample = true
    local set = After(EVENT_DELAY, function()
        pendingSample = false
        pcall(Sessions.Sample)
    end)
    if not set then
        pendingSample = false
        pcall(Sessions.Sample)
    end
end

local function OnEnter()
    Bind()
    StartLoop()
end

-- ---------------------------------------------------------------------------------------------------- events

if Have(CreateFrame) then
    local frame = CreateFrame("Frame")
    frame:RegisterEvent("ADDON_LOADED")
    frame:RegisterEvent("PLAYER_ENTERING_WORLD")
    frame:RegisterEvent("PLAYER_LOGOUT")
    if Have(UnitIsAFK) then
        afkTracked = (pcall(frame.RegisterEvent, frame, "PLAYER_FLAGS_CHANGED")) and true or false     -- no event, no counting: never a made-up 0
    end
    for _, event in ipairs({ "PLAYER_MONEY", "ACCOUNT_MONEY", "PARTY_KILL", "QUEST_TURNED_IN" }) do
        pcall(frame.RegisterEvent, frame, event)           -- an event the client does not know must not stop the others
    end
    frame:SetScript("OnEvent", function(self, event, arg1)
        if event == "ADDON_LOADED" then
            if arg1 ~= ADDON then return end
            pcall(InitSaved)
            self:UnregisterEvent("ADDON_LOADED")
        elseif not ready then
            return
        elseif event == "PLAYER_ENTERING_WORLD" then
            pcall(OnEnter)
        elseif event == "PLAYER_FLAGS_CHANGED" then
            pcall(OnFlags, arg1)
        elseif event == "PLAYER_LOGOUT" then
            pcall(Sessions.Finish)
        else                                               -- PLAYER_MONEY, ACCOUNT_MONEY, PARTY_KILL, QUEST_TURNED_IN
            if event == "ACCOUNT_MONEY" and ns.Live and ns.Live.BankChanged then pcall(ns.Live.BankChanged) end
            pcall(SampleSoon)
        end
    end)
end
