#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
# importer.py
# StatTracker - reads the scans out of the parsed SavedVariables table (read_scan, scans_by_char), stores them
# (import_data, refresh_numbers; import_data leaves out the characters of the blacklist), deletes the scans of characters
# on request (delete_chars) and says what the import found (import_notes). key_aliases, folded_keys and fold_chars
# bring the scans of an old character key ("Name-Realm") together with the key without a realm ("Name-") that the client
# writes since it names no realm (WoW Forever). read_session and import_sessions store the play sessions of the addon variable
# StatTrackerSessions (schema 5; the zones of a session since schema 6, the map data since schema 7, the flights since schema 9): unlike a scan a session is updated in place while it grows. DATA_VERSION and check_data_version
# are the contract with the addon (SESSIONS_VERSION is the one of the sessions variable). Needs db_schema, stat_values and i18n.
# Moved out of stat_parser.py; the rules are unchanged.

import json
import math
import re
import sqlite3
import sys
from datetime import datetime
from typing import NamedTuple

from core.i18n import t
from store import db_schema
from store import stat_values


# The contract between the addon and this parser is StatTrackerDB.version (header of
# StatTracker.lua). The addon writes it for the whole file, so it is a ceiling, not a mark on
# a single scan: a file with a higher number than DATA_VERSION is refused, a missing number is
# accepted (hand-made files, older tests). Raising it goes with the change of the fields.
DATA_VERSION = 5


def check_data_version(db, path):
    """Exits with a message if the data version of the file is higher than this program
    knows or is not a whole number; a missing one passes. main() calls it before the database
    is opened, so a refused file leaves no copy and no change behind."""
    found = db.get("version") if isinstance(db, dict) else None
    if found is None:
        return
    if isinstance(found, bool) or not isinstance(found, int) or found > DATA_VERSION:
        sys.exit(t("parse_err_data_too_new", path=path, found=found, known=DATA_VERSION))


def _name_or_none(value):
    """Display text from the addon (class file, race): a non-empty string, otherwise NULL.
    A scan from an older addon has none; a wrong type is not worth stopping the import for."""
    return value.strip() if isinstance(value, str) and value.strip() else None


def _int_or_none(value):
    """A whole number from the addon, otherwise NULL. A bool is not a number."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return None


def _number_or_none(value):
    """A finite number from the addon (item level 276.5), otherwise NULL."""
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        return None
    return value


def _flag(value):
    """The marks of the addon (category, sub category, account wide) are true or absent."""
    return 1 if value is True else 0


def _sequence(value):
    """The values of a positional Lua table in their order. LuaReader returns every table as a dict, a positional
    one with the keys 1..n; anything else (text, a key that is not a whole number) is not a sequence: None."""
    if not isinstance(value, dict) or not all(isinstance(k, int) and not isinstance(k, bool) for k in value):
        return None
    return [value[k] for k in sorted(value)]


GEAR_SLOTS = range(1, 20)                       # inventory slots the addon reads
REP_KINDS = ("std", "friend", "major")
# the numbers an entry of each kind carries: column name -> field of the addon
REP_FIELDS = {"std": {"reaction": "reaction", "standing": "standing", "lo": "lo", "hi": "hi"},
              "friend": {"standing": "standing", "lo": "lo", "hi": "hi", "level": "level", "max_level": "maxLevel"},
              "major": {"renown": "renown", "earned": "earned", "need": "need", "max_renown": "maxRenown"}}


def _item_stats(value):
    """{ITEM_MOD_...: number} without what is not a text key with a number."""
    if not isinstance(value, dict):
        return None
    stats = {k: v for k, v in value.items() if isinstance(k, str) and _number_or_none(v) is not None}
    return stats or None


def _read_gear(value):
    """(rows, skipped): the equipped items of a scan. A slot outside 1..19, an entry that is not a table or has no item id
    is skipped and counted (a nil gap is no entry); a field of the wrong type is NULL."""
    if value is None:
        return [], 0
    if not isinstance(value, dict):
        return [], 1
    rows, skipped = [], 0
    for slot, item in sorted(value.items(), key=lambda kv: str(kv[0])):
        if item is None:
            continue                                        # WoW writes a gap in the table as "nil,": an empty slot, not an error
        item_id = _int_or_none(item.get("itemID")) if isinstance(item, dict) else None
        if _int_or_none(slot) not in GEAR_SLOTS or item_id is None:
            skipped += 1
            continue
        up = item.get("upgrade") if isinstance(item.get("upgrade"), dict) else {}
        gems = _sequence(item.get("gems")) if item.get("gems") is not None else None
        if gems is not None and any(_int_or_none(g) is None for g in gems):
            gems = None                                     # one unreadable id would shift the others: all or nothing
        rows.append({"slot": _int_or_none(slot), "item_id": item_id,
                     "name": _name_or_none(item.get("name")), "quality": _int_or_none(item.get("quality")),
                     "ilvl": _int_or_none(item.get("ilvl")), "icon_id": _int_or_none(item.get("iconID")),
                     "enchant_id": _int_or_none(item.get("enchantID")),
                     "enchant_text": _name_or_none(item.get("enchantText")),
                     "upg_track_id": _int_or_none(up.get("trackID")), "upg_track": _name_or_none(up.get("track")),
                     "upg_level": _int_or_none(up.get("level")), "upg_max": _int_or_none(up.get("max")),
                     "sockets": _int_or_none(item.get("sockets")),
                     "gem_ids": None if gems is None else [_int_or_none(g) for g in gems],
                     "stats": _item_stats(item.get("stats"))})
    return rows, skipped


def _read_rep(value):
    """(rows, skipped): the reputation list of a scan in the order of the game. An entry without a faction id or
    position, with a position seen before, or of an unknown kind is skipped and counted."""
    if value is None:
        return [], 0
    entries = _sequence(value)
    if entries is None:
        return [], 1
    rows, skipped, seen = [], 0, set()
    for e in entries:
        faction = _int_or_none(e.get("id")) if isinstance(e, dict) else None
        ord_ = _int_or_none(e.get("ord")) if isinstance(e, dict) else None
        kind = e.get("kind") if isinstance(e, dict) else None
        if faction is None or faction <= 0 or ord_ is None or ord_ < 1 or ord_ in seen \
                or (kind is not None and kind not in REP_KINDS):
            skipped += 1
            continue
        seen.add(ord_)
        row = {"ord": ord_, "faction_id": faction, "is_header": _flag(e.get("hdr")), "is_child": _flag(e.get("child")),
               "account_wide": _flag(e.get("aw")), "kind": kind}
        for column in ("reaction", "standing", "lo", "hi", "level", "max_level", "renown", "earned", "need", "max_renown",
                       "p_value", "p_threshold", "p_quest", "p_pending"):
            row[column] = None
        for column, field in REP_FIELDS.get(kind, {}).items():
            row[column] = _int_or_none(e.get(field))
        par = e.get("paragon")
        if isinstance(par, dict):
            row.update(p_value=_int_or_none(par.get("value")), p_threshold=_int_or_none(par.get("threshold")),
                       p_quest=_int_or_none(par.get("quest")),
                       p_pending=None if not isinstance(par.get("pending"), bool) else int(par["pending"]))
        rows.append(row)
    return rows, skipped


def read_scan(c):
    """One scan of the file (the entry of `chars`, or one of `history`) as checked values, or None when it is not a
    scan at all (no table, no statistics, no scan time). The parts added by version 4 are optional: a field of the
    wrong type is NULL, an unusable gear or reputation entry is skipped and counted in "skipped"."""
    stats = c.get("stats") if isinstance(c, dict) else None
    if not isinstance(stats, dict) or not stats or "scannedAt" not in c:
        return None
    gear, skipped_gear = _read_gear(c.get("gear"))
    rep, skipped_rep = _read_rep(c.get("rep"))
    return {"at": c["scannedAt"], "class": c.get("class"), "level": c.get("level"), "faction": c.get("faction"),
            "class_file": _name_or_none(c.get("classFile")), "race": _name_or_none(c.get("race")),
            "race_file": _name_or_none(c.get("raceFile")), "surname": _name_or_none(c.get("surname")), "stats": stats, "raw": c,
            "spec_id": _int_or_none(c.get("specID")), "spec_name": _name_or_none(c.get("specName")),
            "role": _name_or_none(c.get("role")), "ilvl_total": _number_or_none(c.get("ilvlTotal")),
            "ilvl_equipped": _number_or_none(c.get("ilvlEquipped")),
            "gear": gear, "rep": rep, "skipped": skipped_gear + skipped_rep}


def scans_by_char(db, aliases=None):
    """{char key: [scan, ...] oldest first}: the newest scan of `chars` and the older ones of `history`, all checked by
    read_scan. Anything that is not a scan stops the import (it has not touched the database yet). `aliases` ({old key: key}, from
    key_aliases): the scans of an old key are filed under the key it maps to; no mapping without it."""
    chars, history = db.get("chars"), db.get("history")
    aliases = aliases or {}
    if history is not None and not isinstance(history, dict):
        sys.exit(t("parse_err_history_table"))
    found = {}
    for key, c in chars.items():
        scan = read_scan(c)
        if scan is None:
            sys.exit(t("parse_err_incomplete_char", key=key))
        found.setdefault(aliases.get(key, key), []).append(scan)
    for key, entries in (history or {}).items():
        sequence = _sequence(entries)
        if sequence is None:
            sys.exit(t("parse_err_history_list", key=key))
        for n, c in enumerate(sequence, 1):
            scan = read_scan(c)
            if scan is None:
                sys.exit(t("parse_err_incomplete_history", key=key, n=n))
            found.setdefault(aliases.get(key, key), []).append(scan)
    for scans in found.values():
        scans.sort(key=lambda s: str(s["at"]))             # oldest first, so the numbers in the database follow the time
    return found


def _json_or_none(value):
    return None if value is None else json.dumps(value, sort_keys=True, separators=(",", ":"))




def store_details(conn, scan_id, scan):
    """The gear and the reputation list of a scan that was just inserted (never of one that was already there)."""
    conn.executemany(
        f"INSERT INTO scan_gear(scan_id,{','.join(db_schema.GEAR_COLUMNS)}) VALUES(?{',?' * len(db_schema.GEAR_COLUMNS)})",
        [(scan_id, *(_json_or_none(row[c]) if c in ("gem_ids", "stats") else row[c] for c in db_schema.GEAR_COLUMNS))
         for row in scan["gear"]])
    conn.executemany(
        f"INSERT INTO scan_reputation(scan_id,{','.join(db_schema.REP_COLUMNS)}) VALUES(?{',?' * len(db_schema.REP_COLUMNS)})",
        [(scan_id, *(row[c] for c in db_schema.REP_COLUMNS)) for row in scan["rep"]])


def import_data(conn, db, skip=(), aliases=None):
    """Stores the scans of the file: the newest of every character and the older ones in `history`. Returns
    (new, skipped, changed): the number of new scans, the number already in the database, and the keys of the
    characters that got a new scan. `skip`: the keys of characters that were deleted on purpose (the blacklist, config.char_blacklist):
    their scans in the file are checked like all others, but nothing of them is stored. `aliases` ({old key: key}, from key_aliases): the scans
    of an old key are stored under the key it maps to."""
    meta = db.get("meta")
    chars = db.get("chars")
    if not isinstance(meta, dict) or not isinstance(chars, dict) or not chars:
        sys.exit(t("parse_err_no_chars"))
    by_char = scans_by_char(db, aliases)
    skip = set(skip or ())
    by_char = {key: scans for key, scans in by_char.items() if key not in skip}

    for sid, m in meta.items():
        conn.execute("INSERT INTO stat_defs(stat_id,name,category) VALUES(?,?,?) "
                     "ON CONFLICT(stat_id) DO UPDATE SET name=excluded.name, category=excluded.category",
                     (int(sid), str(m.get("name", "")), str(m.get("cat", ""))))

    for sid, (name, cat) in stat_values.played_labels().items():
        conn.execute("INSERT INTO stat_defs(stat_id,name,category) VALUES(?,?,?) "
                     "ON CONFLICT(stat_id) DO UPDATE SET name=excluded.name, category=excluded.category",
                     (sid, name, cat))

    for faction, entry in (db.get("repMeta") if isinstance(db.get("repMeta"), dict) else {}).items():
        faction_id = _int_or_none(faction)
        name = _name_or_none(entry.get("name")) if isinstance(entry, dict) else None
        if faction_id and faction_id > 0 and name:
            conn.execute("INSERT INTO rep_defs(faction_id,name) VALUES(?,?) "
                         "ON CONFLICT(faction_id) DO UPDATE SET name=excluded.name", (faction_id, name))

    new = skipped = 0
    changed = []
    for key, scans in by_char.items():
        for scan in scans:
            c = scan["raw"]
            cur = conn.execute(
                "INSERT OR IGNORE INTO scans(char_key,scanned_at,class,level,faction,class_file,race,race_file,"
                "spec_id,spec_name,role,ilvl_total,ilvl_equipped,surname) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (key, scan["at"], scan["class"], scan["level"], scan["faction"],
                 scan["class_file"], scan["race"], scan["race_file"],
                 scan["spec_id"], scan["spec_name"], scan["role"], scan["ilvl_total"], scan["ilvl_equipped"], scan["surname"]))
            if cur.rowcount == 0:
                skipped += 1
                continue
            scan_id = cur.lastrowid
            conn.executemany(
                "INSERT INTO stat_values(scan_id,stat_id,value_text,value_num) VALUES(?,?,?,?)",
                [(scan_id, int(sid), stat_values.clean_text(str(v)), stat_values.to_number(str(v))) for sid, v in scan["stats"].items()])

            if any(field not in c for _sid, field, _key in stat_values.PLAYED_STATS):
                print(t("parse_warn_no_played", key=key, at=scan["at"]))
            for sid, field, _key in stat_values.PLAYED_STATS:
                if field not in c:
                    continue
                sec = c[field]
                if isinstance(sec, bool) or not isinstance(sec, (int, float)) or sec < 0:
                    sys.exit(t("parse_err_played_invalid", key=key, field=field, value=sec))
                conn.execute("INSERT INTO stat_values(scan_id,stat_id,value_text,value_num) VALUES(?,?,?,?)",
                             (scan_id, sid, stat_values.fmt_duration(sec), int(sec)))
            store_details(conn, scan_id, scan)
            if scan["skipped"]:
                print(t("parse_warn_scan_details", key=key, at=scan["at"], count=scan["skipped"]))
            new += 1
            if key not in changed:
                changed.append(key)
    conn.commit()
    return new, skipped, changed


def skipped_keys(db, skip):
    """The keys of the characters in the file that the blacklist `skip` keeps from being stored (sorted), for the line the import prints."""
    chars = db.get("chars") if isinstance(db, dict) else None
    return sorted(key for key in chars if key in set(skip or ())) if isinstance(chars, dict) else []


def key_aliases(conn, db, skip=()):
    """{old key: key}: which character keys of the file or the database are one character. Since the WoW Forever client names no realm, the addon writes
    "Name-" (nothing after the "-") where it wrote "Name-Realm" before; the scans of both belong together. A key "Name-Realm" maps to "Name-" only if
    both exist (in the file or in the database), the newest scan of each carries the SAME non-empty surname, exactly one "Name-Realm" qualifies for that
    "Name-", and neither is on the blacklist `skip`; anything else is left alone, nothing is guessed. A Retail character has a realm in its key
    and no "Name-" twin, so nothing maps. The file is checked like import_data does (a file that is no scan table gives {} here; import_data reports it)."""
    chars = db.get("chars") if isinstance(db, dict) else None
    if not isinstance(chars, dict) or not chars:
        return {}
    skip = set(skip or ())
    newest = {}                                           # key -> (time of its newest scan, surname of that scan)
    for key, at, surname in conn.execute("SELECT char_key, scanned_at, surname FROM scans s "
                                         "WHERE scanned_at = (SELECT MAX(scanned_at) FROM scans WHERE char_key = s.char_key)"):
        newest[key] = (str(at), surname)
    for key, scans in scans_by_char(db).items():
        last = scans[-1]                                  # oldest first
        if key not in newest or str(last["at"]) > newest[key][0]:
            newest[key] = (str(last["at"]), last["surname"])
    sources = {}                                          # "Name-" -> the keys "Name-Realm" that qualify
    for key, (_at, surname) in newest.items():
        name, sep, realm = key.partition("-")
        target = f"{name}-"
        if not (sep and name and realm) or target not in newest or key in skip or target in skip:
            continue
        if surname and surname == newest[target][1]:
            sources.setdefault(target, []).append(key)
    return {key: target for target, keys in sources.items() if len(keys) == 1 for key in keys}


def folded_keys(conn, aliases):
    """The part of `aliases` ({old key: key}) whose old key still has scans, sessions or movement in the database: what fold_chars would change."""
    present = {key for (key,) in conn.execute("SELECT char_key FROM scans UNION SELECT char_key FROM sessions UNION SELECT char_key FROM movement "
                                          "UNION SELECT char_key FROM movement_spots")}
    return {old: key for old, key in (aliases or {}).items() if old in present}


def _fold_sessions(conn, old, key):
    """Files the sessions of the old key under `key` (inside fold_chars' transaction; it moves the row, so the statistics that hang on it move with it).
    A session that `key` has already at the very same start is the same session written under both keys: the state with the later end stays (on a tie
    the one under `key`), the other one is dropped with its statistics."""
    conn.execute("UPDATE OR IGNORE sessions SET char_key = ? WHERE char_key = ?", (key, old))
    for session_id, stopped_at, started_at in conn.execute("SELECT session_id, stopped_at, started_at FROM sessions WHERE char_key = ?", (old,)).fetchall():
        target_id, target_stop = conn.execute("SELECT session_id, stopped_at FROM sessions WHERE char_key = ? AND started_at = ?", (key, started_at)).fetchone()
        if stopped_at > target_stop:
            values = conn.execute(f"SELECT {', '.join(SESSION_COLUMNS)} FROM sessions WHERE session_id = ?", (session_id,)).fetchone()
            conn.execute(f"UPDATE sessions SET {', '.join(f'{column} = ?' for column in SESSION_COLUMNS)} WHERE session_id = ?", (*values, target_id))
            for table in SESSION_DETAILS:
                conn.execute(f"DELETE FROM {table} WHERE session_id = ?", (target_id,))
                conn.execute(f"UPDATE {table} SET session_id = ? WHERE session_id = ?", (target_id, session_id))
        for table in SESSION_DETAILS:
            conn.execute(f"DELETE FROM {table} WHERE session_id = ?", (session_id,))
        conn.execute("DELETE FROM sessions WHERE session_id = ?", (session_id,))


def fold_chars(conn, aliases):
    """Files the stored scans and sessions of every old key under the key it maps to ({old key: key}, from key_aliases/folded_keys), in one transaction: all of
    it or, on an error, none (the statistic values, equipment and reputation hang on the scan, the statistics on the session, and move with it). A scan the key
    already has at the very same time is a copy: the old one is dropped (for a session see _fold_sessions). Returns (scans moved, copies dropped), scans only.
    The caller makes a copy of the database first (db_backup.merge_backup)."""
    moved = dropped = 0
    try:
        for old, key in (aliases or {}).items():
            moved += conn.execute("UPDATE OR IGNORE scans SET char_key = ? WHERE char_key = ?", (key, old)).rowcount
            for table in ("stat_values", "scan_gear", "scan_reputation"):
                conn.execute(f"DELETE FROM {table} WHERE scan_id IN (SELECT scan_id FROM scans WHERE char_key = ?)", (old,))
            dropped += conn.execute("DELETE FROM scans WHERE char_key = ?", (old,)).rowcount
            _fold_sessions(conn, old, key)
            for table in ("movement", "movement_spots"):                                       # file_key stays: a later import finds the row again
                conn.execute(f"UPDATE {table} SET char_key = ? WHERE char_key = ?", (key, old))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    return moved, dropped


def delete_chars(conn, keys):
    """Deletes every stored scan and session of these characters (the statistic values, equipment and reputation of the scans and the statistics of the
    sessions with them) in one transaction: all of it or, on an error, none. Returns the number of scans deleted. The names of the statistics and factions
    (stat_defs, rep_defs) stay, they belong to no character. Nothing is written for a key the database does not have. The caller makes a copy of the database
    first and keeps the keys from coming back (db_backup.delete_backup, the blacklist in config.char_blacklist)."""
    keys = list(dict.fromkeys(key for key in keys or () if isinstance(key, str)))
    if not keys:
        return 0
    deleted = 0
    try:
        for key in keys:
            for table in ("stat_values", "scan_gear", "scan_reputation"):
                conn.execute(f"DELETE FROM {table} WHERE scan_id IN (SELECT scan_id FROM scans WHERE char_key = ?)", (key,))
            deleted += conn.execute("DELETE FROM scans WHERE char_key = ?", (key,)).rowcount
            for table in SESSION_DETAILS:
                conn.execute(f"DELETE FROM {table} WHERE session_id IN (SELECT session_id FROM sessions WHERE char_key = ?)", (key,))
            conn.execute("DELETE FROM sessions WHERE char_key = ?", (key,))
            for table in ("movement", "movement_spots"):                        # the pictures of the zones stay: they belong to no character
                conn.execute(f"DELETE FROM {table} WHERE char_key = ?", (key,))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    return deleted


# ---------------------------------------------------------------------------------------------------- play sessions (schema 5)
# The addon keeps one record per play session in its own variable StatTrackerSessions (header of StatTrackerSessions.lua, which keeps
# VERSION; tests/test_sessions_import.py holds the two numbers equal). Unlike StatTrackerDB a higher version does not stop the import: the
# sessions are an extra, so they are skipped with a warning and the scans are still stored.
SESSIONS_VERSION = 1
INT_LIMIT = 2 ** 63 - 1                                 # what a SQLite INTEGER holds (a bigger number from a file must not stop the import)
SESSION_COLUMNS = ("stopped_at", "sampled_at", "afk_seconds", "played_total", "played_estimate",
                   "money_start", "money_stop", "money_gained", "money_spent",
                   "xp_gained", "xp_levels", "level_start", "level_stop",
                   "warband", "level_progress")
# what hangs on a session, one row per entry: table -> its columns after session_id (the key in read_session's result is the table without "session_")
SESSION_DETAILS = {"session_stats": ("stat_id", "start_value", "stop_value"),
                   "session_zones": ("zone", "seconds", "afk_seconds", "combat_seconds", "dead_seconds", "rested_seconds", "group_seconds",
                                     "xp", "levels", "gained", "spent", "deaths", "quests", "kills", "blows", "level_min", "level_max"),
                   "session_gather": ("zone", "kind", "nodes"),
                   "session_gather_items": ("zone", "kind", "item_id", "count"),
                   "session_flights": ("route", "count", "seconds")}


class SessionsResult(NamedTuple):
    """What import_sessions did. `status`: "absent" (no variable in the file), "ok", "too_new" (a higher version than SESSIONS_VERSION, `detail`
    is the number), "invalid" (not the table the addon writes) or "error" (the database refused: nothing of the sessions was stored, `detail` is
    the message). `skipped`: records that are no session at all; `parts`: fields of the other records that were unusable (stored as unknown).
    `previous_stop`: the newest end among the sessions stored before this import (None: none stored); `oldest_start`: the earliest start among the
    records of the file that were looked at (valid, not of a deleted character; None: none); session_gap compares the two. `touched`: the keys (as
    stored) of the characters that got a new or a changed session: their history pages are written again (a session arrives without a new scan)."""
    status: str
    new: int = 0
    updated: int = 0
    unchanged: int = 0
    skipped: int = 0
    parts: int = 0
    detail: str = ""
    previous_stop: int = None
    oldest_start: int = None
    touched: tuple = ()


def _session_int(value, low=0):
    """A whole number from the sessions file that a SQLite INTEGER holds (and at least `low`), otherwise None."""
    number = _int_or_none(value)
    return number if number is not None and low <= number <= INT_LIMIT else None


def _session_real(value):
    """A finite number of at least 0 (seconds), otherwise None."""
    number = _number_or_none(value)
    return number if number is not None and number >= 0 else None


def _id(value):
    """A positive whole number used as a key of a Lua table (statistic, item), otherwise None."""
    return _session_int(value, low=1) if isinstance(value, int) and not isinstance(value, bool) else None


ZONE_TIMES = ("afk", "combat", "dead", "rested", "group")   # the optional times of a zone, in the order of their columns in session_zones
# what was counted in a zone, in the order of their columns after the times: the addon's word and how it is checked
ZONE_COUNTS = (("xp", _session_int), ("levels", _session_real), ("gained", _session_int), ("spent", _session_int), ("deaths", _session_int),
               ("quests", _session_int), ("kills", _session_int), ("blows", _session_int), ("levelMin", _session_int), ("levelMax", _session_int))


def _read_zones(zones):
    """(zones, gather, items, parts) of record.zones: the rows of the three tables, sorted, and the number of unusable entries. A zone without a
    usable time is left out with what hangs on it; a kind of gathering needs its number of nodes and a table of items; an item an id and a count."""
    if zones is None:
        return [], [], [], 0
    if not isinstance(zones, dict):
        return [], [], [], 1
    times, gather, items, parts = [], [], [], 0
    for zone, entry in zones.items():
        seconds = _session_real(entry.get("time")) if isinstance(entry, dict) else None
        if not isinstance(zone, str) or not zone or seconds is None:
            parts += 1
            continue
        extra = [_session_real(entry.get(field)) for field in ZONE_TIMES]
        parts += sum(value is None and entry.get(field) is not None for field, value in zip(ZONE_TIMES, extra))
        counts = [None if entry.get(field) is None else check(entry.get(field)) for field, check in ZONE_COUNTS]
        parts += sum(value is None and entry.get(field) is not None for (field, _check), value in zip(ZONE_COUNTS, counts))
        times.append((zone, seconds, *extra, *counts))
        kinds = entry.get("gather")
        if kinds is None:
            continue
        if not isinstance(kinds, dict):
            parts += 1
            continue
        for kind, found in kinds.items():
            nodes = _session_int(found.get("nodes")) if isinstance(found, dict) else None
            counts = found.get("items") if isinstance(found, dict) else None
            if not isinstance(kind, str) or not kind or nodes is None or not isinstance(counts, dict):
                parts += 1
                continue
            gather.append((zone, kind, nodes))
            for item, count in counts.items():
                item_id, number = _id(item), _session_int(count)
                if item_id is None or number is None:
                    parts += 1
                    continue
                items.append((zone, kind, item_id, number))
    return sorted(times), sorted(gather), sorted(items), parts


def _read_flights(flights, times):
    """(rows, parts) of record.flights and record.flightTimes: (route, count, seconds or None) sorted, and the number of unusable entries. A
    count is at least 1; a time without its flight is ignored."""
    if flights is None:
        return [], 0
    if not isinstance(flights, dict):
        return [], 1
    rows = [(route, _session_int(count, low=1)) for route, count in flights.items() if isinstance(route, str) and route]
    rows = sorted(row for row in rows if row[1] is not None)
    parts = len(flights) - len(rows)
    if times is not None and not isinstance(times, dict):
        parts += 1
    times = times if isinstance(times, dict) else {}
    seconds = {route: _session_real(times.get(route)) for route, _count in rows}
    parts += sum(seconds[route] is None and times.get(route) is not None for route, _count in rows)
    return [(route, count, seconds[route]) for route, count in rows], parts


def read_session(record):
    """(session, parts): one record of StatTrackerSessions.sessions as checked values and the number of its unusable fields, or (None, 0) when it is not a
    session at all (not a table, no key, no whole-number start or stop, or a stop before the start). A value the addon did not know is missing and stays
    None, never 0; a field of the wrong type, a negative time or amount, or a number the database cannot hold is None and counted in `parts`. The two
    counters of the gross gold are kept only together (the addon writes both or neither), a statistic only with a positive whole-number id."""
    if not isinstance(record, dict):
        return None, 0
    key, start, stop = record.get("key"), _session_int(record.get("start")), _session_int(record.get("stop"))
    if not isinstance(key, str) or not key.strip() or start is None or stop is None or stop < start:
        return None, 0
    parts = 0

    def take(value, convert):
        nonlocal parts
        got = None if value is None else convert(value)
        if value is not None and got is None:
            parts += 1
        return got

    estimate = record.get("playedEstimate")
    if estimate is not None and not isinstance(estimate, bool):
        parts += 1
    money = record.get("money")
    if money is not None and not isinstance(money, dict):
        parts += 1
    money = money if isinstance(money, dict) else {}
    amounts = {name: take(money.get(name), _session_int) for name in ("start", "stop", "gained", "spent")}
    if (amounts["gained"] is None) != (amounts["spent"] is None):
        amounts["gained"] = amounts["spent"] = None
        parts += 1
    stats = record.get("stats")
    if stats is not None and not isinstance(stats, dict):
        parts += 1
    found = []
    for sid, entry in sorted((stats if isinstance(stats, dict) else {}).items(), key=lambda kv: str(kv[0])):
        stat_id = _id(sid)
        values = (take(entry.get("start"), _session_int), take(entry.get("stop"), _session_int)) if isinstance(entry, dict) else (None, None)
        if stat_id is None or values == (None, None):
            parts += 1
            continue
        found.append((stat_id, *values))
    found.sort()
    xp = record.get("xp")
    if xp is not None and not isinstance(xp, dict):
        parts += 1
    xp = xp if isinstance(xp, dict) else {}
    experience = {"xp_gained": take(xp.get("gained"), _session_int), "xp_levels": take(xp.get("levels"), _session_real),
                  "level_start": take(xp.get("startLevel"), _session_int), "level_stop": take(xp.get("stopLevel"), _session_int)}
    zones, gather, items, bad = _read_zones(record.get("zones"))
    flights, unusable = _read_flights(record.get("flights"), record.get("flightTimes"))
    parts += bad + unusable
    return {"key": key, "started_at": start, "stopped_at": stop, "sampled_at": take(record.get("sampled"), _session_int),
            "afk_seconds": take(record.get("afk"), _session_real), "played_total": take(record.get("playedTotal"), _session_real),
            "played_estimate": None if not isinstance(estimate, bool) else int(estimate),
            "money_start": amounts["start"], "money_stop": amounts["stop"], "money_gained": amounts["gained"],
            "money_spent": amounts["spent"], **experience, "warband": take(record.get("warband"), _session_int),
            "level_progress": take(xp.get("progress"), _session_real), "stats": found, "zones": zones, "gather": gather, "gather_items": items, "flights": flights}, parts


def _put_session_details(conn, session_id, session):
    for table, columns in SESSION_DETAILS.items():
        conn.executemany(f"INSERT INTO {table}(session_id, {', '.join(columns)}) VALUES(?{', ?' * len(columns)})",
                         [(session_id, *entry) for entry in session[table.removeprefix("session_")]])


def _same_details(conn, session_id, session):
    """True when every table that hangs on the stored session holds what `session` has."""
    for table, columns in SESSION_DETAILS.items():
        stored = conn.execute(f"SELECT {', '.join(columns)} FROM {table} WHERE session_id = ? ORDER BY {', '.join(columns)}", (session_id,))
        if [tuple(entry) for entry in stored] != session[table.removeprefix("session_")]:
            return False
    return True


def _store_session(conn, key, session):
    """Stores one checked session under `key`: "new" when it was not there, "updated" when it replaced a stored one, "unchanged" when the stored one
    is the same or newer. A session is one row per character and start; while it runs the addon writes the same session again with a later end, so
    the record of the later end replaces the stored one completely (it holds everything the earlier one knew); an older state never does."""
    row = tuple(session[column] for column in SESSION_COLUMNS)
    found = conn.execute(f"SELECT session_id, {', '.join(SESSION_COLUMNS)} FROM sessions WHERE char_key = ? AND started_at = ?",
                         (key, session["started_at"])).fetchone()
    if found is None:
        cur = conn.execute(f"INSERT INTO sessions(char_key, started_at, {', '.join(SESSION_COLUMNS)}) VALUES(?, ?{', ?' * len(SESSION_COLUMNS)})",
                           (key, session["started_at"], *row))
        _put_session_details(conn, cur.lastrowid, session)
        return "new"
    session_id, stored = found[0], tuple(found[1:])
    if session["stopped_at"] < stored[0]:
        return "unchanged"
    if stored == row and _same_details(conn, session_id, session):
        return "unchanged"
    conn.execute(f"UPDATE sessions SET {', '.join(f'{column} = ?' for column in SESSION_COLUMNS)} WHERE session_id = ?", (*row, session_id))
    for table in SESSION_DETAILS:
        conn.execute(f"DELETE FROM {table} WHERE session_id = ?", (session_id,))
    _put_session_details(conn, session_id, session)
    return "updated"


def _store_names(conn, variable):
    """Keeps the names of the zones and items of the file (the newest one wins). Returns the number of unusable entries."""
    parts = 0
    for field, table, column, convert in (("zoneNames", "zone_defs", "zone", lambda key: key if isinstance(key, str) and key else None),
                                          ("itemNames", "gather_item_defs", "item_id", _id)):
        names = variable.get(field)
        if names is None:
            continue
        if not isinstance(names, dict):
            parts += 1
            continue
        for key, value in names.items():
            key, name = convert(key), _name_or_none(value)
            if key is None or name is None:
                parts += 1
                continue
            conn.execute(f"INSERT INTO {table}({column}, name) VALUES(?, ?) ON CONFLICT({column}) DO UPDATE SET name = excluded.name", (key, name))
    return parts


MAP_SIDE = 8192                  # a continent picture is at most this wide and high
TILE_SIDE = 1024
ROUTE_POINTS = 2000              # the addon stops a flight long before


def _map_row(value):
    """The columns of map_defs after map_id for an entry of `maps`, or None when it cannot be put together: the sizes and exactly one file
    data id per tile."""
    if not isinstance(value, dict):
        return None
    sides = [_session_int(value.get(field), low=1) for field in ("width", "height", "tileWidth", "tileHeight")]
    tiles = _sequence(value.get("tiles"))
    if None in sides or tiles is None:
        return None
    width, height, tile_width, tile_height = sides
    if width > MAP_SIDE or height > MAP_SIDE or tile_width > TILE_SIDE or tile_height > TILE_SIDE:
        return None
    if len(tiles) != math.ceil(width / tile_width) * math.ceil(height / tile_height) or any(_id(tile) is None for tile in tiles):
        return None
    return (_name_or_none(value.get("name")), width, height, tile_width, tile_height, json.dumps(tiles))


def _place_row(value):
    """(map id, min x, max x, min y, max y) of an entry of `zonePlaces`, or None."""
    if not isinstance(value, dict):
        return None
    map_id, rect = _id(value.get("map")), _sequence(value.get("rect"))
    if map_id is None or rect is None or len(rect) != 4 or any(_number_or_none(v) is None or not -1 <= v <= 2 for v in rect):
        return None
    return (map_id, *rect) if rect[1] > rect[0] and rect[3] > rect[2] else None


def _area_row(value):
    """(file id, tex x, tex y, x, y, width, height) of the `area` of a place, or None."""
    if not isinstance(value, dict):
        return None
    file_id = _id(value.get("file"))
    numbers = [value.get(field) for field in ("texX", "texY", "left", "top", "width", "height")]
    if file_id is None or any(_number_or_none(v) is None or not -1 <= v <= 2 for v in numbers):
        return None
    tex_x, tex_y, _left, _top, width, height = numbers
    return (file_id, *numbers) if 0 < tex_x <= 1 and 0 < tex_y <= 1 and width > 0 and height > 0 else None


def _route_row(value):
    """(map id, path, from name, to name) of an entry of `flightRoutes`, or None: at least two points "x,y", each number from 0 to 10000.
    The names of the flight points are optional: NULL without a usable one."""
    if not isinstance(value, dict):
        return None
    map_id, path = _id(value.get("map")), value.get("path")
    if map_id is None or not isinstance(path, str) or not re.fullmatch(r"[0-9]{1,5},[0-9]{1,5}(;[0-9]{1,5},[0-9]{1,5})+", path):
        return None
    numbers = [int(number) for number in re.findall("[0-9]+", path)]
    if len(numbers) > 2 * ROUTE_POINTS or max(numbers) > 10000:
        return None
    return (map_id, path, _name_or_none(value.get("from")), _name_or_none(value.get("to")))


def _store_maps(conn, variable):
    """Keeps the continent pictures, the places of the zones and the ways of the flight routes of the file (the newest one wins). Returns the number of unusable entries."""
    parts = 0
    for field, table, columns, key_of, row_of in (
            ("maps", "map_defs", ("map_id", "name", "width", "height", "tile_width", "tile_height", "tiles"), _id, _map_row),
            ("zonePlaces", "zone_places", ("zone", "map_id", "min_x", "max_x", "min_y", "max_y"),
             lambda key: key if isinstance(key, str) and key else None, _place_row),
            ("flightRoutes", "flight_routes", ("route", "map_id", "path", "from_name", "to_name"),
             lambda key: key if isinstance(key, str) and key else None, _route_row)):
        entries = variable.get(field)
        if entries is None:
            continue
        if not isinstance(entries, dict):
            parts += 1
            continue
        for key, value in entries.items():
            key, row = key_of(key), row_of(value)
            if key is None or row is None:
                parts += 1
                continue
            insert = f"INTO {table}({', '.join(columns)}) VALUES(?{', ?' * len(row)})"
            if table == "flight_routes":    # a file without names (an older addon, no flight points) keeps the stored ones
                conn.execute(f"INSERT {insert} ON CONFLICT(route) DO UPDATE SET map_id = excluded.map_id, path = excluded.path, "
                             "from_name = COALESCE(excluded.from_name, from_name), to_name = COALESCE(excluded.to_name, to_name)",
                             (key, *row))
            else:
                conn.execute(f"INSERT OR REPLACE {insert}", (key, *row))
            if table == "zone_places" and value.get("area") is not None:
                area = _area_row(value["area"])
                if area is None:
                    parts += 1
                    continue
                conn.execute("INSERT OR REPLACE INTO zone_areas(zone, file_id, tex_x, tex_y, pos_x, pos_y, width, height) "
                             "VALUES(?, ?, ?, ?, ?, ?, ?, ?)", (key, *area))
    return parts


def import_sessions(conn, variable, skip=(), aliases=None):
    """Stores the sessions of the parsed variable StatTrackerSessions (None when the file has none) and returns a SessionsResult. A record is checked by
    read_session; one that is no session is skipped and counted. `skip`: the keys of the characters that were deleted on purpose (their sessions are not
    stored, like their scans). `aliases` ({old key: key}, from key_aliases): the sessions of an old key are stored under the key it maps to, so a
    session that was written under both keys is one. The sessions are an extra: a variable that is not the table the addon writes or has a higher
    version is reported and nothing is stored, a database error rolls everything back (all of it or none); none of it stops the import of the scans.
    The caller has stored the scans before (import_data); this commits its own work."""
    if variable is None:
        return SessionsResult("absent")
    if not isinstance(variable, dict):
        return SessionsResult("invalid")
    version = variable.get("version")
    if version is not None:
        if isinstance(version, bool) or not isinstance(version, int) or version < 1:
            return SessionsResult("invalid")
        if version > SESSIONS_VERSION:
            return SessionsResult("too_new", detail=str(version))
    records = [] if variable.get("sessions") is None else _sequence(variable.get("sessions"))
    if records is None:
        return SessionsResult("invalid")
    skip, aliases = set(skip or ()), aliases or {}
    counts = {"new": 0, "updated": 0, "unchanged": 0}
    skipped = parts = 0
    oldest = None
    touched = []
    try:
        previous = conn.execute("SELECT MAX(stopped_at) FROM sessions").fetchone()[0]       # what the database knew before this file
        for record in records:
            session, bad = read_session(record)
            parts += bad
            if session is None:
                skipped += 1
                continue
            key = aliases.get(session["key"], session["key"])
            if key in skip or session["key"] in skip:
                continue
            oldest = session["started_at"] if oldest is None else min(oldest, session["started_at"])
            outcome = _store_session(conn, key, session)
            counts[outcome] += 1
            if outcome != "unchanged":
                touched.append(key)
        parts += _store_names(conn, variable)
        parts += _store_maps(conn, variable)
        conn.commit()
    except sqlite3.Error as exc:
        conn.rollback()
        return SessionsResult("error", detail=str(exc))
    return SessionsResult("ok", **counts, skipped=skipped, parts=parts, previous_stop=previous, oldest_start=oldest,
                          touched=tuple(dict.fromkeys(touched)))


# ---------------------------------------------------------------------------------------------------- movement (schema 10)
# The addon records where a character moved in its own variable StatTrackerMoves (header of StatTrackerMoves.lua, which keeps VERSION;
# tests/test_moves_import.py holds the two numbers equal). Like the sessions it is an extra: a higher version does not stop the import.
MOVES_VERSION = 1
GRID_LIMIT = 1000                # cells across or down a zone map
LAYER_FILES = 1024               # the pictures one discovered part may be made of
MOVES_ZONE = re.compile(r"(m[0-9]{1,9}):([0-9]{1,4})x([0-9]{1,4})")
MOVES_WAY = re.compile(r"[a-z]{1,12}[0-9]{0,4}")
MOVES_CELLS = re.compile(r"[0-9]{1,4},[0-9]{1,4},[0-9]{1,12}(;[0-9]{1,4},[0-9]{1,4},[0-9]{1,12})*")


class MovesResult(NamedTuple):
    """What import_moves did. `status` and `detail` as in SessionsResult. `new`, `updated`, `unchanged`: rows of movement (one per recording,
    character key, zone, grid and way). `skipped`: entries that could not be used; `unknown`: the keys (sorted) left out because the database has
    no scan of them (they could be neither shown nor deleted)."""
    status: str
    new: int = 0
    updated: int = 0
    unchanged: int = 0
    skipped: int = 0
    detail: str = ""
    unknown: tuple = ()


def _read_cells(text, grid, rows):
    """{(column, row): seconds} of the text of one way, or None when it is not what the addon writes or a cell lies outside the grid."""
    if not isinstance(text, str) or not MOVES_CELLS.fullmatch(text):
        return None
    cells = {}
    for part in text.split(";"):
        column, row, seconds = map(int, part.split(","))
        if column >= grid or row >= rows:
            return None
        cells[column, row] = max(seconds, cells.get((column, row), 0))
    return cells


def _cells_text(cells):
    return ";".join(f"{column},{row},{seconds}" for (column, row), seconds in sorted(cells.items(), key=lambda kv: (kv[0][1], kv[0][0])))


def _store_movement(conn, row, cells, table="movement", column="way"):
    """Stores one way of one zone: `row` = (source, file_key, char_key, zone, grid, rows, way). Within one recording the seconds of a cell only
    grow, so the larger value of the stored and the new one stays: an older file never takes anything away. The same holds for the spots
    (table movement_spots, column what)."""
    source, file_key, char_key, zone, grid, rows, way = row
    where = (source, file_key, zone, grid, rows, way)
    found = conn.execute(f"SELECT char_key, cells FROM {table} WHERE source = ? AND file_key = ? AND zone = ? AND grid = ? AND rows = ? AND {column} = ?",
                         where).fetchone()
    if found is None:
        conn.execute(f"INSERT INTO {table}(source, file_key, char_key, zone, grid, rows, {column}, cells) VALUES(?, ?, ?, ?, ?, ?, ?, ?)",
                     (*row, _cells_text(cells)))
        return "new"
    stored = _read_cells(found[1], grid, rows) or {}
    merged = dict(stored)
    for cell, seconds in cells.items():
        merged[cell] = max(seconds, merged.get(cell, 0))
    if merged == stored and found[0] == char_key:
        return "unchanged"
    conn.execute(f"UPDATE {table} SET char_key = ?, cells = ? WHERE source = ? AND file_key = ? AND zone = ? AND grid = ? AND rows = ? AND {column} = ?",
                 (char_key, _cells_text(merged), *where))
    return "updated"


def _layer_row(value):
    """(x, y, width, height, files) of a discovered part of a zone picture, or None."""
    if not isinstance(value, dict):
        return None
    x, y = (_session_int(value.get(field)) for field in ("x", "y"))
    width, height = (_session_int(value.get(field), low=1) for field in ("w", "h"))
    files = _sequence(value.get("files"))
    if None in (x, y, width, height) or max(x, y, width, height) > MAP_SIDE:
        return None
    if not files or len(files) > LAYER_FILES or any(_id(file) is None for file in files):
        return None
    return (x, y, width, height, json.dumps(files))


WORLD_LIMIT = 100000             # yards from the middle of a continent


def _world_row(value):
    """(instance, north, south, west, east) of the place of a zone map in the world, or None."""
    if not isinstance(value, dict):
        return None
    instance = _session_int(value.get("instance"))
    edges = [_number_or_none(value.get(field)) for field in ("north", "south", "west", "east")]
    if instance is None or instance > WORLD_LIMIT or any(edge is None or not -WORLD_LIMIT <= edge <= WORLD_LIMIT for edge in edges):
        return None
    north, south, west, east = edges
    return (instance, north, south, west, east) if north > south and west > east else None


def _store_zone_art(conn, pictures):
    """Keeps the picture of every zone of the file and adds its discovered parts: a part at the same place and size is replaced by the newest
    one, none is ever removed (another character of the account may have discovered less). Returns the number of unusable entries."""
    if pictures is None:
        return 0
    if not isinstance(pictures, dict):
        return 1
    bad = 0
    for zone, value in pictures.items():
        picture = _map_row(value)                       # the same fields as the picture of a continent; the name is not used
        if not isinstance(zone, str) or not zone or picture is None:
            bad += 1
            continue
        conn.execute("INSERT OR REPLACE INTO movement_art(zone, width, height, tile_width, tile_height, tiles) VALUES(?, ?, ?, ?, ?, ?)",
                     (zone, *picture[1:]))
        if value.get("world") is not None:
            world = _world_row(value["world"])
            if world is None:
                bad += 1
            else:
                conn.execute("INSERT OR REPLACE INTO movement_world(zone, instance, north, south, west, east) VALUES(?, ?, ?, ?, ?, ?)",
                             (zone, *world))
        parts = value.get("explored")
        if parts is None:
            continue
        if not isinstance(parts, dict):
            bad += 1
            continue
        for part in parts.values():
            row = _layer_row(part)
            if row is None:
                bad += 1
                continue
            conn.execute("INSERT OR REPLACE INTO movement_layers(zone, x, y, width, height, files) VALUES(?, ?, ?, ?, ?, ?)", (zone, *row))
    return bad


def _store_spots(conn, source, spots, known, skip, aliases):
    """Stores StatTrackerMoves.spots (what happened in a cell) like the ways of moving; returns (unusable entries, keys without a scan). They are
    not counted in the rows of movement the result reports."""
    if spots is None:
        return 0, set()
    if not isinstance(spots, dict):
        return 1, set()
    bad, unknown = 0, set()
    for file_key, zones in spots.items():
        if not isinstance(file_key, str) or not file_key.strip() or not isinstance(zones, dict):
            bad += 1
            continue
        key = aliases.get(file_key, file_key)
        if key in skip or file_key in skip:
            continue
        if key not in known:
            unknown.add(key)
            continue
        for name, kinds in zones.items():
            match = MOVES_ZONE.fullmatch(name) if isinstance(name, str) else None
            grid, rows = (int(match[2]), int(match[3])) if match else (0, 0)
            if not match or not 0 < grid <= GRID_LIMIT or not 0 < rows <= GRID_LIMIT or not isinstance(kinds, dict):
                bad += 1
                continue
            for what, text in kinds.items():
                if text == "":
                    continue
                cells = _read_cells(text, grid, rows)
                if not isinstance(what, str) or not MOVES_WAY.fullmatch(what) or cells is None:
                    bad += 1
                    continue
                _store_movement(conn, (source, file_key, key, match[1], grid, rows, what), cells, "movement_spots", "what")
    return bad, unknown


def import_moves(conn, variable, skip=(), aliases=None):
    """Stores the movement of the parsed variable StatTrackerMoves (None when the file has none) and returns a MovesResult. `skip`: the keys of
    the characters that were deleted on purpose; `aliases` ({old key: key}, from key_aliases): the movement of an old key belongs to the key it
    maps to. A key without any scan in the database is left out. Like the sessions it is an extra: reported and left alone when it is not what
    the addon writes, rolled back as a whole on a database error, and none of it stops the import. The caller has stored the scans before."""
    if variable is None:
        return MovesResult("absent")
    if not isinstance(variable, dict):
        return MovesResult("invalid")
    version = variable.get("version")
    if version is not None:
        if isinstance(version, bool) or not isinstance(version, int) or version < 1:
            return MovesResult("invalid")
        if version > MOVES_VERSION:
            return MovesResult("too_new", detail=str(version))
    source, chars = variable.get("source"), variable.get("chars")
    chars = {} if chars is None else chars
    if not isinstance(source, str) or not 0 < len(source) <= 64 or not isinstance(chars, dict):
        return MovesResult("invalid")
    skip, aliases = set(skip or ()), aliases or {}
    counts = {"new": 0, "updated": 0, "unchanged": 0}
    skipped, unknown = 0, set()
    try:
        known = {key for (key,) in conn.execute("SELECT DISTINCT char_key FROM scans")}
        for file_key, zones in chars.items():
            if not isinstance(file_key, str) or not file_key.strip() or not isinstance(zones, dict):
                skipped += 1
                continue
            key = aliases.get(file_key, file_key)
            if key in skip or file_key in skip:
                continue
            if key not in known:
                unknown.add(key)
                continue
            for name, ways in zones.items():
                match = MOVES_ZONE.fullmatch(name) if isinstance(name, str) else None
                grid, rows = (int(match[2]), int(match[3])) if match else (0, 0)
                if not match or not 0 < grid <= GRID_LIMIT or not 0 < rows <= GRID_LIMIT or not isinstance(ways, dict):
                    skipped += 1
                    continue
                for way, text in ways.items():
                    if text == "":
                        continue
                    cells = _read_cells(text, grid, rows)
                    if not isinstance(way, str) or not MOVES_WAY.fullmatch(way) or cells is None:
                        skipped += 1
                        continue
                    counts[_store_movement(conn, (source, file_key, key, match[1], grid, rows, way), cells)] += 1
        bad, missing = _store_spots(conn, source, variable.get("spots"), known, skip, aliases)
        skipped, unknown = skipped + bad, unknown | missing
        skipped += _store_zone_art(conn, variable.get("art"))
        conn.commit()
    except sqlite3.Error as exc:
        conn.rollback()
        return MovesResult("error", detail=str(exc))
    return MovesResult("ok", **counts, skipped=skipped, unknown=tuple(sorted(unknown)))


def session_gap(result):
    """(days, previous_stop, oldest_start) when sessions may be missing, otherwise None. The addon keeps only the latest sessions of the whole account
    (a list of limited length, the oldest dropped first), so a file whose earliest session starts after the end of the newest one the database already has no
    longer reaches back to it: what happened in between may be gone for good (or the file is a new one). A file that reaches back (its earliest
    start is not after that end) proves nothing is missing; with nothing stored yet there is nothing to compare. From GAP_NOTE_DAYS whole days."""
    if result.status != "ok" or result.previous_stop is None or result.oldest_start is None:
        return None
    if result.oldest_start <= result.previous_stop:
        return None
    days = (result.oldest_start - result.previous_stop) // 86400
    return (days, result.previous_stop, result.oldest_start) if days >= GAP_NOTE_DAYS else None


def refresh_numbers(conn):
    """Recomputes value_num of all stored statistic values by the current rules
    (corrects old data after a rule change in stat_values.to_number). Played time (stat_id < 0)
    is left alone. Returns the number of corrected values."""
    changed = 0
    rows = conn.execute("SELECT scan_id,stat_id,value_text,value_num FROM stat_values WHERE stat_id >= 0").fetchall()
    for scan_id, stat_id, text, num in rows:
        new = stat_values.to_number(text)
        if new != num:
            conn.execute("UPDATE stat_values SET value_num=? WHERE scan_id=? AND stat_id=?",
                         (new, scan_id, stat_id))
            changed += 1
    conn.commit()
    return changed


# The addon keeps only a limited number of the latest scans per character (one in a file of version 3, a ring of
# them since version 4), so a scan made between two imports can be gone for good. Which ones were lost cannot be
# known; from this many days between the previous scan in the database and the oldest scan in the file that is newer
# the import says so. A file that reaches back to the previous scan (or beyond) proves nothing is missing.
GAP_NOTE_DAYS = 2
SCAN_TIME_FORMAT = "%Y-%m-%d %H:%M:%S"


def last_scan_times(conn):
    """{char_key: time of the newest scan in the database}. Read before the import."""
    return dict(conn.execute("SELECT char_key, MAX(scanned_at) FROM scans GROUP BY char_key"))


def _scan_time(text):
    try:
        return datetime.strptime(str(text), SCAN_TIME_FORMAT)
    except ValueError:
        return None


def _file_scan_times(db, aliases=None):
    """{char key: [time of every scan of the file, oldest first]}: the newest one of `chars` and the older ones of
    `history`. What is not a scan with a readable time is left out (import_data reports it). `aliases` ({old key: key}): the times of an old key
    count for the key it maps to."""
    chars = db.get("chars") if isinstance(db, dict) else None
    if not isinstance(chars, dict):
        return {}
    history = db.get("history")
    aliases = aliases or {}
    found = {}
    for key, c in chars.items():
        entries = [c] + (_sequence((history or {}).get(key)) or [] if isinstance(history, dict) else [])
        times = sorted(at for at in (_scan_time(e.get("scannedAt")) for e in entries if isinstance(e, dict)) if at)
        if times:
            found.setdefault(aliases.get(key, key), []).extend(times)
    for times in found.values():
        times.sort()
    return found


def import_notes(db, before, new, now=None, skip=(), aliases=None):
    """Lines about the age of the data after an import: how old the newest scan is when nothing new
    came, or that scans may be missing when days lie between the previous scan of a character in the
    database (`before`, from last_scan_times) and the oldest scan of the file that is newer. A file that reaches
    back to the previous scan or beyond has nothing missing in between. Anything odd in the data is
    left to import_data to report: no note then. `skip`: the blacklist: its characters are not looked at. `aliases` ({old key: key}, from key_aliases):
    an old key counts as the key it maps to (`before` is read after fold_chars, so it already holds them together)."""
    skip = set(skip or ())
    times = {key: at for key, at in _file_scan_times(db, aliases).items() if key not in skip}
    if not times:
        return []
    if new == 0:
        newest = max(at[-1] for at in times.values())
        days = max(0, ((now or datetime.now()) - newest).days)
        return [t("parse_note_no_new", at=newest.strftime(SCAN_TIME_FORMAT), days=days)]
    worst = None
    for key, scans in times.items():
        previous = _scan_time(before.get(key))
        if not previous or scans[0] <= previous:
            continue
        days = (scans[0] - previous).days
        if worst is None or days > worst[0]:
            worst = (days, key, scans[0])
    if worst and worst[0] >= GAP_NOTE_DAYS:
        return [t("parse_note_gap", days=worst[0], key=worst[1], at=worst[2].strftime(SCAN_TIME_FORMAT))]
    return []
