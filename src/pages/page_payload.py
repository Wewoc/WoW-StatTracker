#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
# page_payload.py
# StatTracker - the data of the stats page: build_payload (the newest scan of every character, the statistics,
# the rates of stat_derive, the reputation list, what was added since an older scan, the play sessions and the play time heatmaps, the texts of the page; a statistic with a coin text has "gold": true),
# derived_payload, recent_payload (stat_derive.recent), rep_payload, sessions_payload (the figures of the play sessions, rules/session_rules.py) and heat_payload (rules/heat_rules.py).
# Reads the statistics database through the connection it is given and writes nothing. The characters that the rules of the game version
# (config.char_rules, see rules/char_rules.py) keep off the page are taken out first, so everything built from the characters (the statistics, the rates,
# the reputation, and with them every block) never sees them; the database is not changed. Needs stat_values,
# importer (the format of a scan time), stat_derive, char_rules, session_rules, heat_rules, char_names (the label a character is shown with), i18n and app_info. Moved out of stat_parser.py; the rules are unchanged.

from datetime import datetime

from core import app_info
from core import i18n
from rules import char_names
from rules import char_rules
from rules import heat_rules
from rules import session_rules
from rules import stat_derive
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


def heat_payload(conn, keys):
    """The play time of the characters of the page per weekday and hour and per day (heat_rules.heat). None without sessions, also for a database
    from before schema 5, which is only read."""
    if not set(SESSION_COLUMNS) <= {row[1] for row in conn.execute("PRAGMA table_info(sessions)")}:
        return None
    rows = conn.execute("SELECT char_key, started_at, stopped_at FROM sessions")
    return heat_rules.heat((start, stop) for key, start, stop in rows if key in keys)


def _newest_scans(conn):
    """(the rows of the newest scan of every character, the characters made from them as the page has them), ordered by character key. The one
    place that reads "the newest scan of a character": the page and the rules that keep characters off it both start from it."""
    have = {row[1] for row in conn.execute("PRAGMA table_info(scans)")}
    surname = "s.surname" if "surname" in have else "NULL"                          # a database from before schema 4 has none: it is read without a migration
    scans = conn.execute(f"""
        SELECT s.scan_id, s.char_key, s.scanned_at, s.class, s.level, s.faction,
               s.class_file, s.race, s.race_file, {surname}
        FROM scans s
        WHERE s.scan_id = (SELECT scan_id FROM scans WHERE char_key = s.char_key
                           ORDER BY scanned_at DESC, scan_id DESC LIMIT 1)
        ORDER BY s.char_key""").fetchall()
    chars = [{"key": r[1], "label": char_names.display(r[1], r[9]), "surname": r[9], "scanned_at": r[2], "class": r[3], "level": r[4], "faction": r[5],
              "class_file": r[6], "race": r[7], "race_file": r[8]}
             for r in scans]
    return scans, chars


def hidden_keys(conn, rules, target="page") -> set:
    """The keys of the characters in the database that the rules keep out of this output (char_rules.hidden_keys on the newest scans), none without
    rules. The database is only read. outputs asks it before it writes the history pages, which come before the page."""
    return char_rules.hidden_keys(_newest_scans(conn)[1], rules, target) if rules else set()


def build_payload(conn, lang=None, history=None, top5=None, rules=None):
    """The data of the stats page. history: the links to the history pages (update_history_pages),
    left out of the payload when there are none. top5: the tiles of the Top 5 block (config.top5), left out when there are none.
    rules: the rules of this game version (config.char_rules[variant]); a character they keep off the page is not in the payload at all
    (none given = nobody is kept off, which is what the settings of the window read to offer every character)."""
    lang = lang or i18n.get_language()
    scans, chars = _newest_scans(conn)
    hidden = char_rules.hidden_keys(chars, rules, "page")
    chars = [c for c in chars if c["key"] not in hidden]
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
    recent = recent_payload(conn, chars, lang)
    if recent:
        payload["recent"] = recent
    rep = rep_payload(conn, scan_to_char)
    if rep:
        payload["rep"] = rep
    sessions = sessions_payload(conn, {c["key"] for c in chars})
    if sessions:
        payload["sessions"] = sessions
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
    return payload
