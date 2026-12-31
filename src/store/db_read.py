#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
# db_read.py
# StatTracker - reading the statistics database: the read-only connection and the queries that more than the pages need
# (the newest and the oldest scan of every character, the names of the statistics, the values and the play sessions of one
# character). Writes nothing and knows nothing about outputs: no rules, no labels, no page. open_checked() and the queries after
# sessions_of() are for the tool layer (ask): it answers with a message where the program would exit. Needs db_schema (schema
# version) and stat_values (names of the played-time statistics). Partly moved out of stat_history.py and page_payload.py.

import sqlite3
from datetime import datetime
from pathlib import Path

from store import db_schema
from store import stat_values

TIME_FORMAT = "%Y-%m-%d %H:%M:%S"               # the text of a scan time; the times of the sessions (epochs) are written the same way
SESSION_COLUMNS = ("started_at", "stopped_at", "money_start", "money_stop", "money_gained", "money_spent")      # sessions.* since schema 5


def open_readonly(db_path):
    """Read-only connection to an existing statistics database, schema checked (a database newer
    than this program exits with the usual message). A missing file raises sqlite3.OperationalError
    instead of being created."""
    path = Path(db_path)
    conn = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)
    try:
        db_schema.check_schema(conn, path)
    except BaseException:
        conn.close()
        raise
    return conn


class DatabaseUnusable(Exception):
    """The database cannot be read now. reason: "missing", "older" (needs an import), "newer" (needs a newer program), "busy"
    (locked or half written) or "broken"."""

    def __init__(self, reason):
        super().__init__(reason)
        self.reason = reason


def open_checked(db_path, timeout=2.0):
    """A read-only connection inside one read transaction, only for a database of exactly this schema version; else DatabaseUnusable.
    Never exits and never migrates. The caller closes it soon: while it is open an import waits to commit."""
    path = Path(db_path)
    if not path.is_file():
        raise DatabaseUnusable("missing")
    conn = None
    try:
        conn = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True, timeout=timeout)
        conn.execute("BEGIN")
        found = db_schema.schema_version(conn)
        if found != db_schema.SCHEMA_VERSION:
            raise DatabaseUnusable("older" if found < db_schema.SCHEMA_VERSION else "newer")
    except sqlite3.OperationalError:
        if conn:
            conn.close()
        raise DatabaseUnusable("busy") from None
    except sqlite3.DatabaseError:
        if conn:
            conn.close()
        raise DatabaseUnusable("broken") from None
    except DatabaseUnusable:
        conn.close()
        raise
    return conn


def newest_scans(conn):
    """The newest scan of every character, ordered by character key: (scan_id, char_key, scanned_at, class, level, faction,
    class_file, race, race_file, surname). The one place that says which scan is "the newest of a character"."""
    have = {row[1] for row in conn.execute("PRAGMA table_info(scans)")}
    surname = "s.surname" if "surname" in have else "NULL"                          # a database from before schema 4 has none: it is read without a migration
    return conn.execute(f"""
        SELECT s.scan_id, s.char_key, s.scanned_at, s.class, s.level, s.faction,
               s.class_file, s.race, s.race_file, {surname}
        FROM scans s
        WHERE s.scan_id = (SELECT scan_id FROM scans WHERE char_key = s.char_key
                           ORDER BY scanned_at DESC, scan_id DESC LIMIT 1)
        ORDER BY s.char_key""").fetchall()


def characters(scans):
    """The rows of newest_scans as one dict per character, with the fields the rules of char_rules read; no label."""
    return [{"key": r[1], "surname": r[9], "scanned_at": r[2], "class": r[3], "level": r[4], "faction": r[5],
             "class_file": r[6], "race": r[7], "race_file": r[8]}
            for r in scans]


def first_scans(conn):
    """{char_key: (scanned_at, level)} of the oldest scan of every character."""
    return {key: (at, level) for key, at, level in conn.execute(
        "SELECT char_key, scanned_at, level FROM scans s WHERE scan_id = "
        "(SELECT scan_id FROM scans WHERE char_key = s.char_key ORDER BY scanned_at, scan_id LIMIT 1)")}


def stat_names(conn):
    """{stat_id: (name, category)}; the names of the played-time statistics are in the current language."""
    defs = {r[0]: (r[1], r[2]) for r in conn.execute("SELECT stat_id,name,category FROM stat_defs")}
    for sid, label in stat_values.played_labels().items():
        if sid in defs:
            defs[sid] = label
    return defs


def char_values(conn, char_key):
    """(scan_id, stat_id, value_text, value_num) of every stored value of one character."""
    return conn.execute(
        "SELECT v.scan_id, v.stat_id, v.value_text, v.value_num FROM stat_values v "
        "JOIN scans s ON s.scan_id = v.scan_id WHERE s.char_key=?", (char_key,))


def _time_text(epoch):
    """A session time (epoch seconds, as the addon wrote it) as the text of a scan time, in local time. Raises OverflowError, OSError or ValueError for a
    number no calendar has."""
    return datetime.fromtimestamp(epoch).strftime(TIME_FORMAT)


def sessions_of(conn, char_key):
    """The play sessions of one character, oldest first, as [{start, stop, money_start, money_stop, gained, spent}, ...] (times as the text of a scan
    time, money in copper as stored, None where the addon did not know it), or None if the database has no such part (before schema 5) or no
    session of this character. A session whose time no calendar has is left out alone."""
    have = {r[1] for r in conn.execute("PRAGMA table_info(sessions)")}
    if not set(SESSION_COLUMNS) <= have:
        return None
    found = []
    for started, stopped, money_start, money_stop, gained, spent in conn.execute(
            f"SELECT {', '.join(SESSION_COLUMNS)} FROM sessions WHERE char_key=? ORDER BY started_at, session_id", (char_key,)):
        try:
            start, stop = _time_text(started), _time_text(stopped)
        except (OverflowError, OSError, ValueError):
            continue
        found.append({"start": start, "stop": stop, "money_start": money_start, "money_stop": money_stop,
                      "gained": gained, "spent": spent})
    return found or None


def scan_list(conn, char_key):
    """(scan_id, scanned_at, level) of every scan of one character, oldest first."""
    return conn.execute("SELECT scan_id, scanned_at, level FROM scans WHERE char_key=? ORDER BY scanned_at, scan_id", (char_key,)).fetchall()


def scan_values(conn, scan_id):
    """{stat_id: (value_text, value_num)} of one scan."""
    return {sid: (text, num) for sid, text, num in conn.execute(
        "SELECT stat_id, value_text, value_num FROM stat_values WHERE scan_id=?", (scan_id,))}


def stat_ids_of(conn, keys):
    """The ids of the statistics that any scan of these characters holds."""
    marks = ", ".join("?" * len(keys))
    return {sid for (sid,) in conn.execute(
        f"SELECT DISTINCT v.stat_id FROM stat_values v JOIN scans s ON s.scan_id = v.scan_id WHERE s.char_key IN ({marks})", tuple(keys))}


def session_rows(conn, char_key):
    """The play sessions of one character as stored (epoch seconds, copper, None where unknown), oldest first."""
    names = ("start", "stop", "afk", "money_start", "money_stop", "gained", "spent")
    return [dict(zip(names, row)) for row in conn.execute(
        "SELECT started_at, stopped_at, afk_seconds, money_start, money_stop, money_gained, money_spent FROM sessions "
        "WHERE char_key=? ORDER BY started_at, session_id", (char_key,))]
