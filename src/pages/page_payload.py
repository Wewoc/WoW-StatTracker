#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
# page_payload.py
# StatTracker - the data of the stats page: build_payload (the newest scan of every character, the statistics,
# the rates of stat_derive, the reputation list, what was added since an older scan, the play sessions, the zones and the play time heatmaps, the texts of the page; a statistic with a coin text has "gold": true),
# derived_payload, recent_payload (stat_derive.recent), rep_payload, sessions_payload (the figures of the play sessions, rules/session_rules.py), zones_payload (time and gathering per zone) and heat_payload (rules/heat_rules.py).
# Reads the statistics database through the connection it is given and writes nothing. The characters that the rules of the game version
# (config.char_rules, see rules/char_rules.py) keep off the page are taken out first, so everything built from the characters (the statistics, the rates,
# the reputation, and with them every block) never sees them; the database is not changed. Needs db_read, stat_values,
# importer (the format of a scan time), stat_derive, char_rules, session_rules, heat_rules, char_names (the label a character is shown with), i18n and app_info. Moved out of stat_parser.py; the rules are unchanged.

import json
from datetime import datetime

from core import app_info
from core import i18n
from rules import char_names
from rules import char_rules
from rules import goal_rules
from rules import heat_rules
from rules import session_rules
from rules import stat_derive
from rules import xp_curve
from store import db_read
from store import importer
from store import stat_values


def derived_payload(stats, chars, lang):
    """Rates per played hour (stat_derive) with the display texts of `lang` filled in:
    "label" per role, "why" next to every "reason"."""
    derived = stat_derive.compute(stats, [c["key"] for c in chars])
    for role in derived["roles"]:
        role["label"] = i18n.raw(role.pop("label_key"), lang)
        for res in (*role["chars"].values(), role["total"]):
            if "reason" in res:
                res["why"] = i18n.raw(stat_derive.REASON_KEYS[res["reason"]], lang)
    return derived


def recent_payload(conn, chars, lang):
    """What the characters of the page added lately (stat_derive.recent over all their scans) with the display texts of `lang`:
    {"minutes", "roles": [{"role", "label", "unit"}], "chars": {key: ...}}, or None when no character has a second scan."""
    ids = [stat_derive.PLAYED_TOTAL_ID] + [sid for role in stat_derive.RECENT_ROLES for sid in role.ids]
    keys = {c["key"] for c in chars}
    by_char = {}
    for key, scan_id, at, level, stat_id, text, num in conn.execute(
            "SELECT s.char_key, s.scan_id, s.scanned_at, s.level, v.stat_id, v.value_text, v.value_num FROM scans s "
            f"LEFT JOIN stat_values v ON v.scan_id = s.scan_id AND v.stat_id IN ({','.join('?' * len(ids))}) "
            "ORDER BY s.char_key, s.scanned_at, s.scan_id", ids):
        if key not in keys:
            continue
        scan = by_char.setdefault(key, {}).setdefault(scan_id, {"at": at, "level": level, "played": None, "cells": {}})
        if stat_id == stat_derive.PLAYED_TOTAL_ID:
            scan["played"] = num
        elif stat_id is not None:
            scan["cells"][stat_id] = (text, num)
    if not any(len(scans) > 1 for scans in by_char.values()):
        return None
    result = {key: stat_derive.recent(list(scans.values())) for key, scans in by_char.items()}
    for entry in result.values():
        for item in (entry, *entry.get("roles", {}).values()):
            if "reason" in item:
                item["why"] = i18n.raw(stat_derive.REASON_KEYS[item["reason"]], lang)
    return {"minutes": stat_derive.RECENT_MIN_SECONDS // 60,
            "roles": [{"role": r.key, "label": i18n.raw(stat_derive.RECENT_LABEL_KEYS[r.key], lang), "unit": r.unit} for r in stat_derive.RECENT_ROLES],
            "chars": result}


REP_PAYLOAD_NUMBERS = ("reaction", "standing", "lo", "hi", "level", "max_level", "renown", "earned", "need", "max_renown")
REP_PAYLOAD_PARAGON = (("value", "p_value"), ("threshold", "p_threshold"), ("quest", "p_quest"), ("pending", "p_pending"))


def rep_payload(conn, scan_to_char):
    """The reputation list of the newest scan of every character that has one, for the stats page:
    {"defs": {faction id: name}, "chars": {char key: [entry, ...]}} with the entries in the order of the game, or None
    when no character has a list. An entry carries only what is set: "id", "hdr"/"child"/"aw" (1), "kind", the numbers of
    its kind and "par" (paragon). A character whose newest scan has no list is not in "chars": an older scan is never
    used in its place (the page says "no value")."""
    columns = ", ".join(REP_PAYLOAD_NUMBERS + tuple(column for _, column in REP_PAYLOAD_PARAGON))
    chars = {}
    for row in conn.execute("SELECT scan_id, faction_id, is_header, is_child, account_wide, kind, " + columns
                            + " FROM scan_reputation ORDER BY scan_id, ord"):
        key = scan_to_char.get(row[0])
        if key is None:
            continue
        entry = {"id": row[1]}
        entry.update({name: 1 for name, flag in zip(("hdr", "child", "aw"), row[2:5]) if flag})
        if row[5]:
            entry["kind"] = row[5]
        values = dict(zip(REP_PAYLOAD_NUMBERS + tuple(name for name, _ in REP_PAYLOAD_PARAGON), row[6:]))
        entry.update({name: values[name] for name in REP_PAYLOAD_NUMBERS if values[name] is not None})
        par = {name: values[name] for name, _ in REP_PAYLOAD_PARAGON if values[name] is not None}
        if par:
            entry["par"] = par
        chars.setdefault(key, []).append(entry)
    if not chars:
        return None
    used = {entry["id"] for entries in chars.values() for entry in entries}
    defs = {faction: name for faction, name in conn.execute("SELECT faction_id, name FROM rep_defs") if faction in used}
    return {"defs": defs, "chars": chars}


SESSION_COLUMNS = ("char_key", "started_at", "stopped_at", "money_start", "money_stop", "money_gained", "money_spent")


def sessions_payload(conn, keys):
    """The figures of the play sessions of the characters of the page (session_rules.summary), the start of the newest session of each as the text of a
    scan time (local time, None for a time no calendar has). None without sessions, also for a database from before schema 5, which is only read."""
    if not set(SESSION_COLUMNS) <= {row[1] for row in conn.execute("PRAGMA table_info(sessions)")}:
        return None
    by_char = {}
    for key, start, stop, money_start, money_stop, gained, spent in conn.execute(
            f"SELECT {', '.join(SESSION_COLUMNS)} FROM sessions ORDER BY char_key, started_at, session_id"):
        if key in keys:
            by_char.setdefault(key, []).append({"start": start, "stop": stop, "money_start": money_start, "money_stop": money_stop,
                                                "gained": gained, "spent": spent})
    result = session_rules.summary(by_char)
    for entry in (result or {}).get("chars", {}).values():
        last = entry["last"]
        try:
            last["start"] = datetime.fromtimestamp(last["start"]).strftime(importer.SCAN_TIME_FORMAT)
        except (OverflowError, OSError, ValueError):
            last["start"] = None
    return result


HEAT_STATS = {98: "quests", 107: "kills", 60: "deaths"}      # statistic id -> the name of the value in the heatmaps


def heat_payload(conn, keys):
    """The play time of the characters of the page per weekday and hour and per day, with the gold received and the growth of the statistics of
    HEAT_STATS in the sessions (heat_rules.heat). None without sessions, also for a database from before schema 5, which is only read."""
    if not set(SESSION_COLUMNS) <= {row[1] for row in conn.execute("PRAGMA table_info(sessions)")}:
        return None
    growth = {}
    marks = ", ".join("?" * len(HEAT_STATS))
    for session, stat, start, stop in conn.execute(
            f"SELECT session_id, stat_id, start_value, stop_value FROM session_stats WHERE stat_id IN ({marks})", tuple(HEAT_STATS)):
        if start is not None and stop is not None:
            growth.setdefault(session, {})[HEAT_STATS[stat]] = stop - start
    rows = conn.execute("SELECT session_id, char_key, started_at, stopped_at, money_gained FROM sessions ORDER BY session_id")
    return heat_rules.heat((start, stop, dict(growth.get(session, {}), gold=gained), key)
                           for session, key, start, stop, gained in rows if key in keys)


def _flights(conn, keys):
    """The flights of the characters of the page over all their sessions: {"chars": {key: {route: count}}, "routes": {route: {"map": map id as
    text, "path": "x,y;x,y;..." in 1/10000 of the map, "from", "to": the names of the flight points}}}. A name that is not known is left
    out, also all of them for a database from before schema 12. A route whose way is not known is left out. None without a flight, also
    for a database from before schema 9."""
    columns = {row[1] for row in conn.execute("PRAGMA table_info(flight_routes)")}
    if not columns:
        return None
    names = "r.from_name, r.to_name" if {"from_name", "to_name"} <= columns else "NULL, NULL"
    chars, routes = {}, {}
    for key, route, map_id, path, start, end, count in conn.execute(
            f"SELECT s.char_key, f.route, r.map_id, r.path, {names}, SUM(f.count) FROM session_flights f JOIN sessions s USING (session_id) "
            "JOIN flight_routes r USING (route) GROUP BY s.char_key, f.route ORDER BY s.char_key, f.route"):
        if key in keys:
            chars.setdefault(key, {})[route] = count
            routes[route] = {"map": str(map_id), "path": path}
            routes[route].update({field: name for field, name in (("from", start), ("to", end)) if name})
    return {"chars": chars, "routes": routes} if chars else None


def _places(conn, zones, more=()):
    """({zone: {"map": map id as text, "x", "y": the middle of the zone as fractions of the map}}, {map id as text: {"name", "width",
    "height"}}) for the zones of the page, the maps with those of `more`; both empty for a database from before schema 7."""
    if not conn.execute("PRAGMA table_info(zone_places)").fetchone():
        return {}, {}
    places = {zone: {"map": str(map_id), "x": (min_x + max_x) / 2, "y": (min_y + max_y) / 2}
              for zone, map_id, min_x, max_x, min_y, max_y in conn.execute("SELECT zone, map_id, min_x, max_x, min_y, max_y FROM zone_places")
              if zone in zones}
    used = {place["map"] for place in places.values()} | set(more)
    maps = {str(map_id): {"name": name, "width": width, "height": height}
            for map_id, name, width, height in conn.execute("SELECT map_id, name, width, height FROM map_defs") if str(map_id) in used}
    return places, maps


def map_entries(conn, ids):
    """The maps with these ids (text) as map_art takes them: what their pictures are put together from."""
    entries = []
    for map_id in sorted(ids):
        row = conn.execute("SELECT width, height, tile_width, tile_height, tiles FROM map_defs WHERE map_id = ?", (int(map_id),)).fetchone()
        if row:
            entries.append({"map_id": int(map_id), "width": row[0], "height": row[1], "tile_width": row[2], "tile_height": row[3],
                            "tiles": json.loads(row[4])})
    return entries


def area_entries(conn, zones):
    """The shapes of these zones as map_art takes them, with the size of their map; empty for a database from before schema 8."""
    if not conn.execute("PRAGMA table_info(zone_areas)").fetchone():
        return []
    rows = conn.execute("SELECT a.zone, a.file_id, a.tex_x, a.tex_y, a.pos_x, a.pos_y, a.width, a.height, m.width, m.height "
                        "FROM zone_areas a JOIN zone_places p ON p.zone = a.zone JOIN map_defs m ON m.map_id = p.map_id ORDER BY a.zone")
    fields = ("zone", "file_id", "tex_x", "tex_y", "x", "y", "width", "height", "map_width", "map_height")
    return [dict(zip(fields, row)) for row in rows if row[0] in zones]


def _zone_counts(conn, keys, chars):
    """Adds "counts" to the zones of `chars` that have any: the sums of what the addon counted there and, for every sum that becomes a rate, the
    seconds without AFK of exactly the sessions that counted it ("xpTime" for "xp"...). A value no session knows is left out, never 0. Nothing
    for a database from before schema 14."""
    if "xp" not in {row[1] for row in conn.execute("PRAGMA table_info(session_zones)")}:
        return
    rated = ("xp", "levels", "gained", "kills")
    parts = [f"SUM(CASE WHEN z.afk_seconds IS NOT NULL THEN z.{name} END), "
             f"SUM(CASE WHEN z.{name} IS NOT NULL AND z.afk_seconds IS NOT NULL THEN z.seconds - z.afk_seconds END)" for name in rated]
    names = [n for name in rated for n in (name, f"{name}Time")] + ["quests", "deaths", "levelMin", "levelMax"]
    for key, zone, *values in conn.execute(
            f"SELECT s.char_key, z.zone, {', '.join(parts)}, SUM(z.quests), SUM(z.deaths), MIN(z.level_min), MAX(z.level_max) "
            "FROM session_zones z JOIN sessions s USING (session_id) GROUP BY s.char_key, z.zone"):
        counts = {name: value for name, value in zip(names, values) if value is not None}
        if key in keys and counts:
            chars[key][zone]["counts"] = counts


def zones_payload(conn, keys):
    """The time per zone and what was gathered there, added up per character of the page over all its sessions: {"chars": {key: {zone:
    {"seconds", "afk", "gather": {kind: {item id as text: count}}}}}, "names": {zone: name}, "items": {item id as text: name}},
    with "flights" (see _flights) only when there is one. The ids are text,
    because the page hands the data back as JSON. An AFK time that one session does not know is None for the sum. None without zones, also for a
    database from before schema 6, which is only read."""
    if not (set(SESSION_COLUMNS) <= {row[1] for row in conn.execute("PRAGMA table_info(sessions)")}
            and conn.execute("PRAGMA table_info(session_zones)").fetchone()):
        return None
    chars = {}
    for key, zone, seconds, unknown, afk in conn.execute(
            "SELECT s.char_key, z.zone, SUM(z.seconds), COUNT(*) - COUNT(z.afk_seconds), SUM(z.afk_seconds) "
            "FROM session_zones z JOIN sessions s USING (session_id) GROUP BY s.char_key, z.zone ORDER BY s.char_key, z.zone"):
        if key in keys:
            chars.setdefault(key, {})[zone] = {"seconds": seconds, "afk": None if unknown else afk, "gather": {}}
    if not chars:
        return None
    _zone_counts(conn, keys, chars)
    used = set()
    for key, zone, kind, item, count in conn.execute(
            "SELECT s.char_key, g.zone, g.kind, g.item_id, SUM(g.count) FROM session_gather_items g JOIN sessions s USING (session_id) "
            "GROUP BY s.char_key, g.zone, g.kind, g.item_id ORDER BY s.char_key, g.zone, g.kind, g.item_id"):
        entry = chars.get(key, {}).get(zone)
        if entry is not None:
            entry["gather"].setdefault(kind, {})[str(item)] = count
            used.add(item)
    zones = {zone for entries in chars.values() for zone in entries}
    flights = _flights(conn, keys)
    places, maps = _places(conn, zones, {route["map"] for route in flights["routes"].values()} if flights else ())
    return {"chars": chars, "places": places, "maps": maps, **({"flights": flights} if flights else {}),
            "names": {zone: name for zone, name in conn.execute("SELECT zone, name FROM zone_defs") if zone in zones},
            "items": {str(item): name for item, name in conn.execute("SELECT item_id, name FROM gather_item_defs") if item in used}}


def _scan_time(text):
    try:
        return datetime.strptime(text, importer.SCAN_TIME_FORMAT).timestamp()
    except (TypeError, ValueError, OverflowError, OSError):
        return None


def _in_experience(conn, goal, keys, curve, series, now):
    """A level goal of a game version with a known curve, calculated in experience: percent, growth and the days left follow what the levels
    cost; "current" and "target" stay levels. The growth is the experience the addon counted ("xpGrowth"). None when the curve does not
    reach the target or a level."""
    if goal["target"] > xp_curve.last_level(curve):
        return None
    counted = {}
    for key, at, gained, parts, level in conn.execute(
            "SELECT char_key, stopped_at, xp_gained, xp_levels, level_stop FROM sessions"):
        if key in keys and parts is not None and level is not None and 1 <= level <= len(curve):
            # the raw experience is missing when levels were skipped: then the parts of a level, priced at the level reached
            counted.setdefault(key, []).append((at, parts * curve[level - 1] if gained is None else gained))
    converted = []
    for key, one in series.items():
        readings = [(at, xp_curve.total(curve, level)) for at, level in one["readings"]]
        if any(value is None for _, value in readings):
            return None
        converted.append({"readings": readings, "gains": counted.get(key, [])})
    result = goal_rules.evaluate({**goal, "kind": "level", "target": xp_curve.total(curve, goal["target"])}, converted, now)
    if result["current"] is None:
        return None
    levels = goal_rules.evaluate(goal, list(series.values()), now)
    return {**result, "current": levels["current"], "target": goal["target"], "growth": None, "xpGrowth": result["growth"]}


def _goal_series(conn, kind, stat, keys):
    """{character key: series of goal_rules} for one value, from the scans and the play sessions; the warband bank (kind "gold") is the
    series of the key "" and belongs to no character."""
    series = {}

    def add(key, field, at, value):
        if at is not None and value is not None:
            series.setdefault(key, {"readings": [], "gains": []})[field].append((at, value))

    columns = {row[1] for row in conn.execute("PRAGMA table_info(sessions)")}
    if kind in ("stat", "played"):
        stat = stat_derive.PLAYED_TOTAL_ID if kind == "played" else stat
        for key, at, value in conn.execute("SELECT s.char_key, s.scanned_at, v.value_num FROM scans s JOIN stat_values v USING (scan_id) "
                                           "WHERE v.stat_id = ?", (stat,)):
            if key in keys:
                add(key, "readings", _scan_time(at), value)
        if kind == "played" and "played_total" in columns:
            rows = conn.execute("SELECT char_key, stopped_at, played_total FROM sessions")
        elif conn.execute("PRAGMA table_info(session_stats)").fetchone():
            rows = conn.execute("SELECT s.char_key, s.stopped_at, t.stop_value FROM session_stats t JOIN sessions s USING (session_id) "
                                "WHERE t.stat_id = ?", (stat,))
        else:
            rows = ()
        for key, at, value in rows:
            if key in keys:
                add(key, "readings", at, value)
    elif kind == "level":
        for key, at, level in conn.execute("SELECT char_key, scanned_at, level FROM scans"):
            if key in keys:
                add(key, "readings", _scan_time(at), level)
        if "level_progress" in columns:
            for key, at, level, progress, parts in conn.execute(
                    "SELECT char_key, stopped_at, level_stop, level_progress, xp_levels FROM sessions"):
                if key in keys:
                    add(key, "readings", at, None if level is None else level + (progress or 0))
                    add(key, "gains", at, parts)
    elif kind == "gold" and "warband" in columns:
        for key, at, money, warband in conn.execute("SELECT char_key, stopped_at, money_stop, warband FROM sessions"):
            if key in keys:
                add(key, "readings", at, money)
                add("", "readings", at, warband)
    return series


def goals_payload(conn, keys, goals, now=None, variant=None, factions=None):
    """The personal goals (config) with what goal_rules makes of them, in their order. A goal of a character that is not on the page is
    left out. None when nothing is left. variant: the game version; where its experience per level is known (xp_curve), level goals are
    calculated in experience. factions: {character key: faction}; a goal of a faction counts its characters only, without the warband bank."""
    now = datetime.now().timestamp() if now is None else now
    out = []
    for goal in goals or ():
        char = goal.get("char") or ""
        faction = None if char else goal.get("faction")
        if char:
            members = {char} & set(keys)
        elif faction:
            members = {key for key in keys if (factions or {}).get(key) == faction}
        else:
            members = set(keys)
        if not members:
            continue
        series = _goal_series(conn, goal["kind"], goal.get("stat"), members)
        if char or faction:
            series.pop("", None)                       # the warband bank belongs to the account, not to a character or a faction
        result = None
        if goal["kind"] == "level" and variant in xp_curve.CURVES and "xp_gained" in {r[1] for r in conn.execute("PRAGMA table_info(sessions)")}:
            result = _in_experience(conn, goal, members, xp_curve.CURVES[variant], series, now)
        out.append({**goal, **(result or goal_rules.evaluate(goal, list(series.values()), now))})
    return out or None


def _newest_scans(conn):
    """(the rows of the newest scan of every character, the characters made from them as the page has them), ordered by character key. The page
    and the rules that keep characters off it both start from it."""
    scans = db_read.newest_scans(conn)
    chars = [{"key": c["key"], "label": char_names.display(c["key"], c["surname"]), **c} for c in db_read.characters(scans)]
    first = db_read.first_scans(conn)                                   # the oldest scan of every character: tracked since then
    for char in chars:
        at, level = first[char["key"]]
        char["since"], char["since_level"] = at[:10], level
    return scans, chars


def hidden_keys(conn, rules, target="page") -> set:
    """The keys of the characters in the database that the rules keep out of this output (char_rules.hidden_keys on the newest scans), none without
    rules. The database is only read. outputs asks it before it writes the history pages, which come before the page."""
    return char_rules.hidden_keys(_newest_scans(conn)[1], rules, target) if rules else set()


def build_payload(conn, lang=None, history=None, top5=None, rules=None, goals=None, variant=None):
    """The data of the stats page. history: the links to the history pages (update_history_pages),
    left out of the payload when there are none. top5: the tiles of the Top 5 block (config.top5), left out when there are none.
    goals: the personal goals of this game version (variant), left out when there are none.
    rules: the rules of this game version (config.char_rules[variant]); a character they keep off the page is not in the payload at all
    (none given = nobody is kept off, which is what the settings of the window read to offer every character)."""
    lang = lang or i18n.get_language()
    scans, chars = _newest_scans(conn)
    hidden = char_rules.hidden_keys(chars, rules, "page")
    chars = [c for c in chars if c["key"] not in hidden]
    bank = sorted(char_rules.bank_keys(rules) & {c["key"] for c in chars})
    scan_to_char = {r[0]: r[1] for r in scans if r[1] not in hidden}

    defs = {r[0]: {"id": r[0], "name": r[1], "cat": r[2], "v": {}}
            for r in conn.execute("SELECT stat_id,name,category FROM stat_defs")}
    for sid, (name, cat) in stat_values.played_labels().items():
        if sid in defs:
            defs[sid]["name"], defs[sid]["cat"] = name, cat
    for scan_id, stat_id, text, num in conn.execute(
            "SELECT scan_id,stat_id,value_text,value_num FROM stat_values"):
        if scan_id in scan_to_char and stat_id in defs:
            if stat_id < 0 and num is not None:   # played time: text from the seconds, in the output language
                text = stat_values.fmt_duration(num)
            defs[stat_id]["v"][scan_to_char[scan_id]] = [text, num]
            if stat_values.is_coin_text(text):
                defs[stat_id]["gold"] = True       # the page shows a statistic with a coin text in gold (set once per statistic)

    payload = {"generated": datetime.now().strftime("%Y-%m-%d %H:%M"),
               "lang": lang,
               "ui": i18n.html_strings(lang),
               "names": {"class": i18n.names("class_", lang), "race": i18n.names("race_", lang),
                         "standing": i18n.names("standing_", lang)},
               "app": {"version": app_info.APP_VERSION, "copyright": app_info.COPYRIGHT,
                       "license": app_info.LICENSE_NAME, "site": app_info.SITE_URL},
               "chars": chars,
               "stats": sorted(defs.values(), key=lambda d: (d["cat"], d["name"])),
               "derived": derived_payload(list(defs.values()), chars, lang)}
    if bank:
        payload["bank"] = bank
    recent = recent_payload(conn, chars, lang)
    if recent:
        payload["recent"] = recent
    rep = rep_payload(conn, scan_to_char)
    if rep:
        payload["rep"] = rep
    sessions = sessions_payload(conn, {c["key"] for c in chars})
    if sessions:
        payload["sessions"] = sessions
    zones = zones_payload(conn, {c["key"] for c in chars})
    if zones:
        payload["zones"] = zones
    heat = heat_payload(conn, {c["key"] for c in chars})
    if heat:
        payload["heat"] = heat
    if history and hidden:                                   # the links of a character kept off the page do not stay in the data of the page either
        links = {key: item for key, item in (history.get("links") or {}).items() if key not in hidden}
        history = dict(history, links=links) if links else None
    if history:
        payload["history"] = history
    if top5:
        payload["top5"] = [dict(tile) for tile in top5]
    reached = goals_payload(conn, {c["key"] for c in chars}, goals, variant=variant, factions={c["key"]: c.get("faction") for c in chars})
    if reached:
        payload["goals"] = reached
    return payload
