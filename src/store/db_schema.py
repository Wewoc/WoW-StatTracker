#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
# db_schema.py
# StatTracker - the schema of the statistics database (SCHEMA_VERSION, MIGRATIONS, SCHEMA_SQL, the column lists of
# scan_gear and scan_reputation), check_schema, and init_db: the only way the database is opened for writing
# (it takes the copy via db_backup before the first change). Needs db_backup and i18n.
# Moved out of stat_parser.py; the rules are unchanged.

import sqlite3
import sys
from pathlib import Path

from core.i18n import t
from store import db_backup


# Schema version of the statistics database, kept in SQLite's PRAGMA user_version.
# 0 = no number written yet (databases of v0.1.x), 1 = the same layout, 2 = the layout below
# (scans gained class_file, race, race_file), 3 = the layout below (scans gained the specialization and item level,
# new tables scan_gear, rep_defs, scan_reputation), 4 = scans gained the surname (the optional last name of a character, data contract 5),
# 5 = new tables sessions and session_stats (the play sessions of the addon variable StatTrackerSessions),
# 6 = new tables session_zones, session_gather, session_gather_items, zone_defs, gather_item_defs (time per zone and what was gathered in a
# session),
# 7 = new tables map_defs and zone_places (where a zone lies and the picture of its continent),
# 8 = new table zone_areas (the shape of a zone on its continent),
# 9 = new tables session_flights and flight_routes (how often a session flew which flight path, and its way),
# 10 = new tables movement, movement_art and movement_layers (where the characters moved on the zone maps, and the pictures of those zones),
# 11 = new table movement_world (where a zone map lies in the world, for the minimap tiles),
# 12 = flight_routes gained from_name and to_name (the flight points at the start and the end of a way),
# 13 = session_zones gained combat_seconds, dead_seconds, rested_seconds and group_seconds; session_flights gained seconds.
# 14 = sessions gained the experience (xp_gained, xp_levels, level_start, level_stop); session_zones gained what was counted in a zone (xp,
#      levels, gained, spent, deaths, quests, kills, blows, level_min, level_max); new table movement_spots (what happened in a cell of a map).
# 15 = sessions gained warband (the gold in the warband bank at the last reading of the session that knew it; it belongs to the account) and
#      level_progress (how far into level_stop the character was, 0 to under 1).
# Changing the layout means a new entry in MIGRATIONS and a higher SCHEMA_VERSION; an old step is never edited.
# A database newer than SCHEMA_VERSION is refused untouched (fail-closed).
SCHEMA_VERSION = 15


def _migrate_0_to_1(conn):
    """Schema 0 has the same layout as schema 1: only the number is set (by init_db)."""


def _migrate_1_to_2(conn):
    """Schema 2 adds the stable class name and the race to every scan. Scans taken before stay
    NULL: they are never filled in from a later scan, because a race can change."""
    for column in ("class_file", "race", "race_file"):
        conn.execute(f"ALTER TABLE scans ADD COLUMN {column} TEXT")


# What schema 3 adds. One definition for a new file (SCHEMA_SQL) and for the migration of an old one, so that the two
# cannot drift apart (tests/test_db_schema.py compares a fresh with a migrated database).
SCAN_COLUMNS_V3 = (("spec_id", "INTEGER"), ("spec_name", "TEXT"), ("role", "TEXT"),
                   ("ilvl_total", "REAL"), ("ilvl_equipped", "REAL"))
TABLES_V3 = (
    """CREATE TABLE IF NOT EXISTS scan_gear (
            scan_id      INTEGER NOT NULL REFERENCES scans(scan_id),
            slot         INTEGER NOT NULL,
            item_id      INTEGER,
            name         TEXT,
            quality      INTEGER,
            ilvl         INTEGER,
            icon_id      INTEGER,
            enchant_id   INTEGER,
            enchant_text TEXT,
            upg_track_id INTEGER,
            upg_track    TEXT,
            upg_level    INTEGER,
            upg_max      INTEGER,
            sockets      INTEGER,
            gem_ids      TEXT,
            stats        TEXT,
            PRIMARY KEY (scan_id, slot)
        )""",
    """CREATE TABLE IF NOT EXISTS rep_defs (
            faction_id INTEGER PRIMARY KEY,
            name       TEXT NOT NULL
        )""",
    """CREATE TABLE IF NOT EXISTS scan_reputation (
            scan_id      INTEGER NOT NULL REFERENCES scans(scan_id),
            ord          INTEGER NOT NULL,
            faction_id   INTEGER NOT NULL,
            is_header    INTEGER NOT NULL DEFAULT 0,
            is_child     INTEGER NOT NULL DEFAULT 0,
            account_wide INTEGER NOT NULL DEFAULT 0,
            kind         TEXT,
            reaction     INTEGER,
            standing     INTEGER,
            lo           INTEGER,
            hi           INTEGER,
            level        INTEGER,
            max_level    INTEGER,
            renown       INTEGER,
            earned       INTEGER,
            need         INTEGER,
            max_renown   INTEGER,
            p_value      INTEGER,
            p_threshold  INTEGER,
            p_quest      INTEGER,
            p_pending    INTEGER,
            PRIMARY KEY (scan_id, ord)
        )""",
)


def _migrate_2_to_3(conn):
    """Schema 3 adds the specialization and item level to every scan and the tables of gear and reputation. Scans taken
    before stay NULL and have no rows there: nothing is filled in from a later scan."""
    for column, kind in SCAN_COLUMNS_V3:
        conn.execute(f"ALTER TABLE scans ADD COLUMN {column} {kind}")
    for statement in TABLES_V3:
        conn.execute(statement)


# What schema 4 adds (one definition for a new file and for the migration, like SCAN_COLUMNS_V3).
SCAN_COLUMNS_V4 = (("surname", "TEXT"),)


def _migrate_3_to_4(conn):
    """Schema 4 adds the optional last name to every scan. Scans taken before stay NULL: it is never filled in from a later scan."""
    for column, kind in SCAN_COLUMNS_V4:
        conn.execute(f"ALTER TABLE scans ADD COLUMN {column} {kind}")


# What schema 5 adds: the play sessions of the addon (one definition for a new file and for the migration, like TABLES_V3). A session is
# identified by its character key and its start (epoch seconds); the import updates a session in place while it grows (a /reload goes on with
# the same one), so the table has a surrogate key like scans and the per-statistic start and stop values hang on it. Every value except the key
# and the times is NULL when the addon did not know it: unknown is never 0.
TABLES_V5 = (
    """CREATE TABLE IF NOT EXISTS sessions (
            session_id      INTEGER PRIMARY KEY AUTOINCREMENT,
            char_key        TEXT NOT NULL,
            started_at      INTEGER NOT NULL,
            stopped_at      INTEGER NOT NULL,
            sampled_at      INTEGER,
            afk_seconds     REAL,
            played_total    REAL,
            played_estimate INTEGER,
            money_start     INTEGER,
            money_stop      INTEGER,
            money_gained    INTEGER,
            money_spent     INTEGER,
            UNIQUE (char_key, started_at)
        )""",
    """CREATE TABLE IF NOT EXISTS session_stats (
            session_id  INTEGER NOT NULL REFERENCES sessions(session_id),
            stat_id     INTEGER NOT NULL,
            start_value INTEGER,
            stop_value  INTEGER,
            PRIMARY KEY (session_id, stat_id)
        )""",
)


def _migrate_4_to_5(conn):
    """Schema 5 adds the tables of the play sessions. They start empty: the sessions come with the next import of a file that has them."""
    for statement in TABLES_V5:
        conn.execute(statement)


# What schema 6 adds: where the time of a session went and what was gathered there (record.zones of the addon), and the names of the zones and
# items, each kept once (in the language of the client that wrote them last). A zone is the key of the addon ("m<uiMapID>", "i<instanceID>",
# "taxi"), a kind is its word for a kind of gathering ("herb", "mine" ...). An AFK time the addon did not know is NULL, never 0.
TABLES_V6 = (
    """CREATE TABLE IF NOT EXISTS session_zones (
            session_id  INTEGER NOT NULL REFERENCES sessions(session_id),
            zone        TEXT NOT NULL,
            seconds     REAL NOT NULL,
            afk_seconds REAL,
            PRIMARY KEY (session_id, zone)
        )""",
    """CREATE TABLE IF NOT EXISTS session_gather (
            session_id INTEGER NOT NULL REFERENCES sessions(session_id),
            zone       TEXT NOT NULL,
            kind       TEXT NOT NULL,
            nodes      INTEGER NOT NULL,
            PRIMARY KEY (session_id, zone, kind)
        )""",
    """CREATE TABLE IF NOT EXISTS session_gather_items (
            session_id INTEGER NOT NULL REFERENCES sessions(session_id),
            zone       TEXT NOT NULL,
            kind       TEXT NOT NULL,
            item_id    INTEGER NOT NULL,
            count      INTEGER NOT NULL,
            PRIMARY KEY (session_id, zone, kind, item_id)
        )""",
    """CREATE TABLE IF NOT EXISTS zone_defs (
            zone TEXT PRIMARY KEY,
            name TEXT NOT NULL
        )""",
    """CREATE TABLE IF NOT EXISTS gather_item_defs (
            item_id INTEGER PRIMARY KEY,
            name    TEXT NOT NULL
        )""",
)


def _migrate_5_to_6(conn):
    """Schema 6 adds the tables of the zones and of what was gathered. They start empty: the next import of a file fills them, also for
    sessions that are stored already, as far as the file still has them."""
    for statement in TABLES_V6:
        conn.execute(statement)


# What schema 7 adds: the picture of a continent (size, tile size and the file data ids of its tiles as a JSON list) and the place of a zone on
# it, as fractions of the continent. Both come from the addon; they belong to no character.
TABLES_V7 = (
    """CREATE TABLE IF NOT EXISTS map_defs (
            map_id      INTEGER PRIMARY KEY,
            name        TEXT,
            width       INTEGER NOT NULL,
            height      INTEGER NOT NULL,
            tile_width  INTEGER NOT NULL,
            tile_height INTEGER NOT NULL,
            tiles       TEXT NOT NULL
        )""",
    """CREATE TABLE IF NOT EXISTS zone_places (
            zone   TEXT PRIMARY KEY,
            map_id INTEGER NOT NULL,
            min_x  REAL NOT NULL,
            max_x  REAL NOT NULL,
            min_y  REAL NOT NULL,
            max_y  REAL NOT NULL
        )""",
)


# What schema 8 adds: the shape of a zone, the way the game lights it up on its continent: the file data id of the picture, the used part of
# that picture and where it goes, as fractions of the continent. From the addon; belongs to no character.
TABLES_V8 = (
    """CREATE TABLE IF NOT EXISTS zone_areas (
            zone    TEXT PRIMARY KEY,
            file_id INTEGER NOT NULL,
            tex_x   REAL NOT NULL,
            tex_y   REAL NOT NULL,
            pos_x   REAL NOT NULL,
            pos_y   REAL NOT NULL,
            width   REAL NOT NULL,
            height  REAL NOT NULL
        )""",
)


# What schema 9 adds: how often a session flew which route (record.flights of the addon), and the way of every route once: its continent and its
# points "x,y;x,y;..." in 1/10000 of the continent's width and height. A route is the key of the addon ("<continent>:<x,y of the start>:<x,y of
# the end>"); it belongs to no character. A session without a complete flight has no row, never a 0.
TABLES_V9 = (
    """CREATE TABLE IF NOT EXISTS session_flights (
            session_id INTEGER NOT NULL REFERENCES sessions(session_id),
            route      TEXT NOT NULL,
            count      INTEGER NOT NULL,
            PRIMARY KEY (session_id, route)
        )""",
    """CREATE TABLE IF NOT EXISTS flight_routes (
            route  TEXT PRIMARY KEY,
            map_id INTEGER NOT NULL,
            path   TEXT NOT NULL
        )""",
)


# What schema 10 adds: the movement of the addon variable StatTrackerMoves. A row of movement is what ONE recording (source) knows about one
# character key of its file in one zone, on one grid and for one way of moving: cells = "column,row,seconds;...". file_key is the key the file
# used and never changes; char_key is the character it belongs to (two keys of one character are folded there). The picture of a zone
# (movement_art) and every part of it that was ever discovered (movement_layers) come from the same variable and belong to no character.
TABLES_V10 = (
    """CREATE TABLE IF NOT EXISTS movement (
            source   TEXT NOT NULL,
            file_key TEXT NOT NULL,
            char_key TEXT NOT NULL,
            zone     TEXT NOT NULL,
            grid     INTEGER NOT NULL,
            rows     INTEGER NOT NULL,
            way      TEXT NOT NULL,
            cells    TEXT NOT NULL,
            PRIMARY KEY (source, file_key, zone, grid, rows, way)
        )""",
    """CREATE TABLE IF NOT EXISTS movement_art (
            zone        TEXT PRIMARY KEY,
            width       INTEGER NOT NULL,
            height      INTEGER NOT NULL,
            tile_width  INTEGER NOT NULL,
            tile_height INTEGER NOT NULL,
            tiles       TEXT NOT NULL
        )""",
    """CREATE TABLE IF NOT EXISTS movement_layers (
            zone   TEXT NOT NULL,
            x      INTEGER NOT NULL,
            y      INTEGER NOT NULL,
            width  INTEGER NOT NULL,
            height INTEGER NOT NULL,
            files  TEXT NOT NULL,
            PRIMARY KEY (zone, x, y, width, height)
        )""",
)


def _migrate_6_to_7(conn):
    """Schema 7 adds the tables of the map. They start empty: the next import of a file of an addon that saves the map data fills them."""
    for statement in TABLES_V7:
        conn.execute(statement)


def _migrate_7_to_8(conn):
    """Schema 8 adds the table of the zone shapes. It starts empty: the next import of a file of an addon that saves them fills it."""
    for statement in TABLES_V8:
        conn.execute(statement)


def _migrate_8_to_9(conn):
    """Schema 9 adds the tables of the flights. They start empty: the next import of a file fills them, also for sessions that are stored
    already, as far as the file still has them."""
    for statement in TABLES_V9:
        conn.execute(statement)


def _migrate_9_to_10(conn):
    """Schema 10 adds the tables of the movement. They start empty: the next import of a file of an addon that records it fills them."""
    for statement in TABLES_V10:
        conn.execute(statement)


# What schema 11 adds: the edges of a zone map in the yards of the game (x grows to the north, y to the west) and the continent they belong to
# (instance id). From the addon; belongs to no character.
TABLES_V11 = (
    """CREATE TABLE IF NOT EXISTS movement_world (
            zone     TEXT PRIMARY KEY,
            instance INTEGER NOT NULL,
            north    REAL NOT NULL,
            south    REAL NOT NULL,
            west     REAL NOT NULL,
            east     REAL NOT NULL
        )""",
)


def _migrate_10_to_11(conn):
    for statement in TABLES_V11:
        conn.execute(statement)


# What schema 12 adds: the names of the two flight points of a way, as the game calls them. NULL = the addon did not say.
TABLES_V12 = (
    "ALTER TABLE flight_routes ADD COLUMN from_name TEXT",
    "ALTER TABLE flight_routes ADD COLUMN to_name TEXT",
)


def _migrate_11_to_12(conn):
    """Schema 12 adds the names of the flight points. They start empty: the next import of a file of an addon that saves them fills them."""
    for statement in TABLES_V12:
        conn.execute(statement)


# What schema 13 adds: how many seconds of a zone the character was in combat, dead or a ghost, resting and in a group. They overlap each
# other and the AFK time. And how many seconds the flights of a session on a route took together. NULL = the addon did not say (never 0).
TABLES_V13 = (
    "ALTER TABLE session_zones ADD COLUMN combat_seconds REAL",
    "ALTER TABLE session_zones ADD COLUMN dead_seconds REAL",
    "ALTER TABLE session_zones ADD COLUMN rested_seconds REAL",
    "ALTER TABLE session_zones ADD COLUMN group_seconds REAL",
    "ALTER TABLE session_flights ADD COLUMN seconds REAL",
)


def _migrate_12_to_13(conn):
    """Schema 13 adds the four times of a zone and the time of the flights of a route. They start empty: the next import of a file of an addon that counts them fills them, also
    for sessions that are stored already, as far as the file still has them."""
    for statement in TABLES_V13:
        conn.execute(statement)


# What schema 14 adds: the experience of a session and what the addon counted per zone, and per cell of a zone map (movement_spots, built like
# movement; `what` is the addon's word: "stay", "combat", "deaths", "xp", "gold"). NULL = the addon did not say (never 0).
TABLES_V14 = (
    "ALTER TABLE sessions ADD COLUMN xp_gained INTEGER",
    "ALTER TABLE sessions ADD COLUMN xp_levels REAL",
    "ALTER TABLE sessions ADD COLUMN level_start INTEGER",
    "ALTER TABLE sessions ADD COLUMN level_stop INTEGER",
    "ALTER TABLE session_zones ADD COLUMN xp INTEGER",
    "ALTER TABLE session_zones ADD COLUMN levels REAL",
    "ALTER TABLE session_zones ADD COLUMN gained INTEGER",
    "ALTER TABLE session_zones ADD COLUMN spent INTEGER",
    "ALTER TABLE session_zones ADD COLUMN deaths INTEGER",
    "ALTER TABLE session_zones ADD COLUMN quests INTEGER",
    "ALTER TABLE session_zones ADD COLUMN kills INTEGER",
    "ALTER TABLE session_zones ADD COLUMN blows INTEGER",
    "ALTER TABLE session_zones ADD COLUMN level_min INTEGER",
    "ALTER TABLE session_zones ADD COLUMN level_max INTEGER",
    """CREATE TABLE IF NOT EXISTS movement_spots (
            source   TEXT NOT NULL,
            file_key TEXT NOT NULL,
            char_key TEXT NOT NULL,
            zone     TEXT NOT NULL,
            grid     INTEGER NOT NULL,
            rows     INTEGER NOT NULL,
            what     TEXT NOT NULL,
            cells    TEXT NOT NULL,
            PRIMARY KEY (source, file_key, zone, grid, rows, what)
        )""",
)


def _migrate_13_to_14(conn):
    """Schema 14 adds experience, the counts of a zone and of a map cell. They start empty: the next import of a file of an addon that counts
    them fills them, also for sessions that are stored already, as far as the file still has them."""
    for statement in TABLES_V14:
        conn.execute(statement)


# What schema 15 adds: the gold in the warband bank as a session saw it (copper; NULL = not read or empty, never 0) and how far into its
# level the character was at the end of the session (NULL = the addon did not say).
TABLES_V15 = (
    "ALTER TABLE sessions ADD COLUMN warband INTEGER",
    "ALTER TABLE sessions ADD COLUMN level_progress REAL",
)


def _migrate_14_to_15(conn):
    """Schema 15 adds the warband bank and the progress in a level. Both start empty: the next import of a file of an addon that records them
    fills them."""
    for statement in TABLES_V15:
        conn.execute(statement)


MIGRATIONS = {15: _migrate_14_to_15, 14: _migrate_13_to_14, 13: _migrate_12_to_13, 12: _migrate_11_to_12, 11: _migrate_10_to_11, 10: _migrate_9_to_10, 1: _migrate_0_to_1, 2: _migrate_1_to_2, 3: _migrate_2_to_3, 4: _migrate_3_to_4, 5: _migrate_4_to_5, 6: _migrate_5_to_6, 7: _migrate_6_to_7, 8: _migrate_7_to_8, 9: _migrate_8_to_9}      # target version -> step from the version before

SCHEMA_SQL = """
        CREATE TABLE IF NOT EXISTS scans (
            scan_id    INTEGER PRIMARY KEY AUTOINCREMENT,
            char_key   TEXT NOT NULL,
            scanned_at TEXT NOT NULL,
            class      TEXT,
            level      INTEGER,
            faction    TEXT,
            class_file TEXT,
            race       TEXT,
            race_file  TEXT,
{scan_columns_v3}{scan_columns_v4}            UNIQUE (char_key, scanned_at)
        );
        CREATE TABLE IF NOT EXISTS stat_defs (
            stat_id  INTEGER PRIMARY KEY,
            name     TEXT NOT NULL,
            category TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS stat_values (
            scan_id    INTEGER NOT NULL REFERENCES scans(scan_id),
            stat_id    INTEGER NOT NULL,
            value_text TEXT NOT NULL,
            value_num  INTEGER,
            PRIMARY KEY (scan_id, stat_id)
        );
"""
SCHEMA_SQL = SCHEMA_SQL.replace("{scan_columns_v3}", "".join(f"            {c} {k},\n" for c, k in SCAN_COLUMNS_V3))
SCHEMA_SQL = SCHEMA_SQL.replace("{scan_columns_v4}", "".join(f"            {c} {k},\n" for c, k in SCAN_COLUMNS_V4))
SCHEMA_SQL += ";\n".join(TABLES_V3) + ";\n"
SCHEMA_SQL += ";\n".join(TABLES_V5) + ";\n"
SCHEMA_SQL += ";\n".join(TABLES_V6) + ";\n"
SCHEMA_SQL += ";\n".join(TABLES_V7) + ";\n"
SCHEMA_SQL += ";\n".join(TABLES_V8) + ";\n"
SCHEMA_SQL += ";\n".join(TABLES_V9) + ";\n"
SCHEMA_SQL += ";\n".join(TABLES_V10) + ";\n"
SCHEMA_SQL += ";\n".join(TABLES_V11) + ";\n"
SCHEMA_SQL += ";\n".join(TABLES_V12) + ";\n"
SCHEMA_SQL += ";\n".join(TABLES_V13) + ";\n"
SCHEMA_SQL += ";\n".join(TABLES_V14) + ";\n"
SCHEMA_SQL += ";\n".join(TABLES_V15) + ";\n"


def schema_version(conn):
    return conn.execute("PRAGMA user_version").fetchone()[0]


def check_schema(conn, path):
    """Exits with a message if the database is newer than this program knows; otherwise
    returns its version. Everything that opens a statistics database calls this first."""
    found = schema_version(conn)
    if found > SCHEMA_VERSION:
        sys.exit(t("parse_err_db_too_new", path=path, found=found, known=SCHEMA_VERSION))
    return found


def _in_transaction(conn, work):
    """Runs work() as one transaction: all or nothing. The connection keeps its normal
    transaction handling afterwards (import_data relies on it to commit only at the end)."""
    previous = conn.isolation_level
    conn.isolation_level = None            # BEGIN/COMMIT are issued here, not by sqlite3
    try:
        conn.execute("BEGIN")
        try:
            work()
            conn.execute("COMMIT")
        except BaseException:
            conn.execute("ROLLBACK")
            raise
    finally:
        conn.isolation_level = previous


def _back_up(conn, path, found):
    """A copy of an existing database before anything is written to it: before a migration
    (found < SCHEMA_VERSION) one that is kept for good, otherwise the copy of the day. If it
    cannot be written, exits with a message and nothing has been changed (fail-closed). Old daily
    copies that cannot be deleted only produce a warning."""
    try:
        if found < SCHEMA_VERSION:
            made = db_backup.migration_backup(conn, path, SCHEMA_VERSION)
        else:
            made = db_backup.daily_backup(conn, path)
    except db_backup.DamagedDatabase as exc:
        sys.exit(t("parse_err_db_damaged", folder=db_backup.daily_dir(path).parent, found="; ".join(exc.problems)))
    except db_backup.BackupError as exc:
        sys.exit(t("parse_err_backup_failed", error=exc))
    if made:
        print(t("parse_out_backup", path=made))
    if found >= SCHEMA_VERSION:
        failed = db_backup.rotate(path)
        if failed:
            print(t("parse_warn_backup_rotate", paths=", ".join(map(str, failed))))


def init_db(path):
    """Opens (or creates) the statistics database at its current schema version.
    New or empty file: created at SCHEMA_VERSION. Older database: copied (db_backup), then
    migrated step by step, each step its own transaction, the number raised at the end of it.
    Current database: copied once a day. Newer database: exits with a message and has not
    written anything. A copy that cannot be written stops everything before the first change."""
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    try:
        found = check_schema(conn, path)
        has_tables = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='scans'").fetchone() is not None
        if not has_tables:
            conn.executescript(f"BEGIN;{SCHEMA_SQL}PRAGMA user_version = {SCHEMA_VERSION};COMMIT;")
        else:
            _back_up(conn, path, found)
            for target in range(found + 1, SCHEMA_VERSION + 1):
                _in_transaction(conn, lambda: (MIGRATIONS[target](conn),
                                               conn.execute(f"PRAGMA user_version = {target}")))
    except BaseException:
        conn.close()
        raise
    return conn


# The columns the importer writes into scan_gear and scan_reputation (and stat_history reads back).
GEAR_COLUMNS = ("slot", "item_id", "name", "quality", "ilvl", "icon_id", "enchant_id", "enchant_text", "upg_track_id",
                "upg_track", "upg_level", "upg_max", "sockets", "gem_ids", "stats")
REP_COLUMNS = ("ord", "faction_id", "is_header", "is_child", "account_wide", "kind", "reaction", "standing", "lo", "hi",
               "level", "max_level", "renown", "earned", "need", "max_renown", "p_value", "p_threshold", "p_quest", "p_pending")
