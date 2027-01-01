# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
# The version of the statistics database (PRAGMA user_version): a new database gets the current
# number, a v0.1.x database (no number) is stamped without losing a row, a database from a newer
# program is refused untouched, and a migration is all or nothing.

import hashlib
import shutil
import sqlite3

import pytest

from app import stat_parser
from export import export_xlsx
from store import db_schema
from store.db_schema import SCHEMA_VERSION

# The layout of v0.1.0 to v0.1.2, written out here on purpose: the test must not follow the code.
V01_LAYOUT = """
    CREATE TABLE scans (
        scan_id    INTEGER PRIMARY KEY AUTOINCREMENT,
        char_key   TEXT NOT NULL,
        scanned_at TEXT NOT NULL,
        class      TEXT,
        level      INTEGER,
        faction    TEXT,
        UNIQUE (char_key, scanned_at)
    );
    CREATE TABLE stat_defs (
        stat_id  INTEGER PRIMARY KEY,
        name     TEXT NOT NULL,
        category TEXT NOT NULL
    );
    CREATE TABLE stat_values (
        scan_id    INTEGER NOT NULL REFERENCES scans(scan_id),
        stat_id    INTEGER NOT NULL,
        value_text TEXT NOT NULL,
        value_num  INTEGER,
        PRIMARY KEY (scan_id, stat_id)
    );
    INSERT INTO scans VALUES (1, 'Alice-Realm', '2026-10-01 10:00:00', 'Mage', 80, 'Alliance');
    INSERT INTO stat_defs VALUES (1, 'Total deaths', 'Combat');
    INSERT INTO stat_values VALUES (1, 1, '1.234', 1234);
"""


# The columns of the v0.1 layout: a later schema may add columns, the old ones must stay as they were.
V01_COLUMNS = {"scans": "scan_id, char_key, scanned_at, class, level, faction",
               "stat_defs": "stat_id, name, category",
               "stat_values": "scan_id, stat_id, value_text, value_num"}


def rows(path):
    conn = sqlite3.connect(path)
    try:
        return [conn.execute(f"SELECT {cols} FROM {t} ORDER BY 1, 2").fetchall()
                for t, cols in V01_COLUMNS.items()]
    finally:
        conn.close()


def columns(path, table="scans"):
    conn = sqlite3.connect(path)
    try:
        return [(r[1], r[2]) for r in conn.execute(f"PRAGMA table_info({table})")]
    finally:
        conn.close()


def version(path):
    conn = sqlite3.connect(path)
    try:
        return conn.execute("PRAGMA user_version").fetchone()[0]
    finally:
        conn.close()


def make_v01(path, user_version=0):
    conn = sqlite3.connect(path)
    conn.executescript(V01_LAYOUT)
    conn.execute(f"PRAGMA user_version = {user_version}")
    conn.commit()
    conn.close()
    return path


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_every_version_up_to_the_current_one_has_a_migration():
    assert SCHEMA_VERSION >= 1
    assert set(db_schema.MIGRATIONS) == set(range(1, SCHEMA_VERSION + 1))


def test_new_database_gets_the_current_version(tmp_path):
    db = tmp_path / "new.db"
    conn = db_schema.init_db(db)
    assert db_schema.schema_version(conn) == SCHEMA_VERSION
    conn.close()
    assert version(db) == SCHEMA_VERSION
    assert rows(db) == [[], [], []]


def test_empty_existing_file_counts_as_new(tmp_path):
    db = tmp_path / "empty.db"
    db.touch()
    db_schema.init_db(db).close()
    assert version(db) == SCHEMA_VERSION and rows(db) == [[], [], []]


def test_v01_database_is_stamped_and_keeps_every_row(tmp_path):
    db = make_v01(tmp_path / "old.db")
    assert version(db) == 0
    before = rows(db)
    db_schema.init_db(db).close()
    assert version(db) == SCHEMA_VERSION
    assert before[2] == [(1, 1, "1.234", 1234)]          # the fixture really holds a value
    assert rows(db) == before


def migration_copies(folder):
    target = folder / "backups" / "migration"
    return sorted(target.iterdir()) if target.is_dir() else []


def test_schema_1_gets_the_race_columns_and_every_old_scan_stays_empty(tmp_path):
    db = make_v01(tmp_path / "v1.db", user_version=1)
    before = rows(db)
    db_schema.init_db(db).close()
    assert version(db) == SCHEMA_VERSION
    assert rows(db) == before                                # the old columns are untouched
    names = [c for c, _t in columns(db)]
    assert names[6:9] == ["class_file", "race", "race_file"]            # schema 2 comes right after the v0.1 columns
    assert names[9:] == [c for c, _k in db_schema.SCAN_COLUMNS_V3 + db_schema.SCAN_COLUMNS_V4]    # and schema 3 and 4 after that
    conn = sqlite3.connect(db)
    assert conn.execute("SELECT class_file, race, race_file, spec_id, spec_name, role, ilvl_total, ilvl_equipped "
                        "FROM scans").fetchall() == [(None,) * 8]
    conn.close()
    (copy,) = migration_copies(tmp_path)                     # the copy holds the state before
    assert copy.name.endswith(f".pre-v{SCHEMA_VERSION}.bak") and version(copy) == 1
    assert "race" not in [c for c, _t in columns(copy)]


def test_schema_0_takes_both_steps_and_leaves_one_permanent_copy(tmp_path):
    db = make_v01(tmp_path / "v0.db")
    db_schema.init_db(db).close()
    assert version(db) == SCHEMA_VERSION
    (copy,) = migration_copies(tmp_path)
    assert copy.name.endswith(f".pre-v{SCHEMA_VERSION}.bak") and version(copy) == 0
    assert not (tmp_path / "backups" / "daily").exists()


V2_ADDED = "ALTER TABLE scans ADD COLUMN class_file TEXT; ALTER TABLE scans ADD COLUMN race TEXT; ALTER TABLE scans ADD COLUMN race_file TEXT;"


def make_v2(path):
    """A database of schema 2 with one scan, written out here like V01_LAYOUT (the test must not follow the code)."""
    make_v01(path, user_version=2)
    conn = sqlite3.connect(path)
    conn.executescript(V2_ADDED)
    conn.execute("UPDATE scans SET class_file='MAGE', race='Human', race_file='Human'")
    conn.commit()
    conn.close()
    return path


def layout(path):
    """Everything the layout consists of: tables with their columns, keys and indexes."""
    conn = sqlite3.connect(path)
    try:
        tables = sorted(r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"))
        return {t: ([tuple(r) for r in conn.execute(f"PRAGMA table_info({t})")],
                    sorted(r[1] for r in conn.execute(f"PRAGMA index_list({t})")),
                    [tuple(r[2:5]) for r in conn.execute(f"PRAGMA foreign_key_list({t})")])
                for t in tables}
    finally:
        conn.close()


NEW_TABLES = ["rep_defs", "scan_gear", "scan_reputation"]
V5_TABLES = ["session_stats", "sessions"]
V6_TABLES = ["gather_item_defs", "session_gather", "session_gather_items", "session_zones", "zone_defs"]
V7_TABLES = ["map_defs", "zone_places"]
V8_TABLES = ["zone_areas"]
V9_TABLES = ["flight_routes", "session_flights"]
V10_TABLES = ["movement", "movement_art", "movement_layers"]
V11_TABLES = ["movement_world"]
V14_TABLES = ["movement_spots"]


def test_a_new_database_has_the_tables_of_schema_3_and_5_to_11(tmp_path):
    db_schema.init_db(tmp_path / "new.db").close()
    assert sorted(layout(tmp_path / "new.db")) == sorted(["scans", "stat_defs", "stat_values", *NEW_TABLES, *V5_TABLES, *V6_TABLES, *V7_TABLES, *V8_TABLES, *V9_TABLES,
                                                          *V10_TABLES + V11_TABLES, *V14_TABLES])


def make_v4(path, monkeypatch):
    """A database of schema 4 with one scan: a database of schema 0 taken through the steps up to 4 (the step to 5 is held back).
    The copy that this makes is removed again, so a test sees only the copy of its own step."""
    with monkeypatch.context() as patch:
        patch.setattr(db_schema, "SCHEMA_VERSION", 4)
        make_v01(path)
        db_schema.init_db(path).close()
    shutil.rmtree(path.parent / "backups")
    assert version(path) == 4
    return path


def test_a_schema_4_database_has_exactly_the_layout_of_a_new_one_after_the_step(tmp_path, monkeypatch):
    db_schema.init_db(tmp_path / "new.db").close()
    old = make_v4(tmp_path / "old.db", monkeypatch)
    assert not set(V5_TABLES) & set(layout(old))
    db_schema.init_db(old).close()
    assert layout(old) == layout(tmp_path / "new.db")


def test_schema_4_gets_the_session_tables_empty_and_every_scan_stays(tmp_path, monkeypatch):
    db = make_v4(tmp_path / "v4.db", monkeypatch)
    conn = sqlite3.connect(db)
    scans_before = conn.execute("SELECT * FROM scans").fetchall()
    conn.close()
    before = rows(db)
    db_schema.init_db(db).close()
    assert version(db) == SCHEMA_VERSION and rows(db) == before
    conn = sqlite3.connect(db)
    assert conn.execute("SELECT * FROM scans").fetchall() == scans_before and scans_before        # the scan is untouched (and the fixture holds one)
    assert [conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in V5_TABLES] == [0, 0]
    conn.close()
    (copy,) = migration_copies(tmp_path)                                  # the copy holds the state before
    assert copy.name.endswith(f".pre-v{SCHEMA_VERSION}.bak") and version(copy) == 4
    assert not set(V5_TABLES) & set(layout(copy))


def test_a_failing_step_to_schema_5_leaves_the_database_at_schema_4(tmp_path, monkeypatch):
    db = make_v4(tmp_path / "v4.db", monkeypatch)
    before = layout(db)
    monkeypatch.setattr(db_schema, "TABLES_V5", (*db_schema.TABLES_V5[:1], "CREATE TABLE broken ("))
    with pytest.raises(sqlite3.OperationalError):
        db_schema.init_db(db)
    assert version(db) == 4 and layout(db) == before                      # the first table was rolled back with it
    assert migration_copies(tmp_path)                                     # the copy before the step stays


def test_the_session_tables_hold_what_the_import_needs(tmp_path):
    """The rules of the layout that the import of the sessions relies on: one row per character and start, an update in place keeps the
    session id (the statistics hang on it), everything but the key and the times may be unknown (NULL, never 0)."""
    conn = db_schema.init_db(tmp_path / "new.db")
    conn.execute("INSERT INTO sessions(char_key, started_at, stopped_at) VALUES ('A-B', 100, 160)")
    (first,) = conn.execute("SELECT session_id FROM sessions").fetchone()
    assert conn.execute("SELECT sampled_at, afk_seconds, played_total, played_estimate, money_start, money_stop, "
                        "money_gained, money_spent FROM sessions").fetchone() == (None,) * 8
    conn.execute("INSERT INTO session_stats(session_id, stat_id) VALUES (?, 107)", (first,))
    assert conn.execute("SELECT start_value, stop_value FROM session_stats").fetchone() == (None, None)
    conn.execute("INSERT INTO session_stats(session_id, stat_id, start_value, stop_value) VALUES (?, 1487, 5, 9)", (first,))
    assert conn.execute("SELECT COUNT(*) FROM session_stats WHERE session_id = ?", (first,)).fetchone()[0] == 2      # several statistics per session
    with pytest.raises(sqlite3.IntegrityError):                           # the same character and start is the same session
        conn.execute("INSERT INTO sessions(char_key, started_at, stopped_at) VALUES ('A-B', 100, 200)")
    with pytest.raises(sqlite3.IntegrityError):                           # one row per statistic and session
        conn.execute("INSERT INTO session_stats(session_id, stat_id) VALUES (?, 107)", (first,))
    with pytest.raises(sqlite3.IntegrityError):                           # key and times are never unknown
        conn.execute("INSERT INTO sessions(char_key, started_at, stopped_at) VALUES ('A-B', NULL, 5)")
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("INSERT INTO sessions(char_key, started_at, stopped_at) VALUES ('A-B', 300, NULL)")
    conn.execute("INSERT INTO sessions(char_key, started_at, stopped_at) VALUES ('A-B', 100, 200) "
                 "ON CONFLICT(char_key, started_at) DO UPDATE SET stopped_at = excluded.stopped_at")
    assert conn.execute("SELECT session_id, stopped_at FROM sessions").fetchall() == [(first, 200)]      # updated in place, same id
    conn.close()


@pytest.mark.parametrize("start", ["v0", "v1", "v2"])
def test_a_migrated_database_has_exactly_the_layout_of_a_new_one(tmp_path, start):
    db_schema.init_db(tmp_path / "new.db").close()
    old = {"v0": lambda p: make_v01(p), "v1": lambda p: make_v01(p, user_version=1), "v2": make_v2}[start](tmp_path / "old.db")
    db_schema.init_db(old).close()
    assert layout(old) == layout(tmp_path / "new.db")                  # columns, order, keys, indexes: all of it


def test_schema_2_gets_schema_3_and_every_old_scan_keeps_its_row_and_stays_empty(tmp_path):
    db = make_v2(tmp_path / "v2.db")
    before = rows(db)
    db_schema.init_db(db).close()
    assert version(db) == SCHEMA_VERSION and rows(db) == before
    conn = sqlite3.connect(db)
    assert conn.execute("SELECT class_file, spec_id, spec_name, role, ilvl_total, ilvl_equipped FROM scans").fetchall() == \
        [("MAGE", None, None, None, None, None)]
    assert [conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in NEW_TABLES] == [0, 0, 0]
    conn.close()
    (copy,) = migration_copies(tmp_path)
    assert copy.name.endswith(f".pre-v{SCHEMA_VERSION}.bak") and version(copy) == 2
    assert not {"spec_id", "scan_gear"} & ({c for c, _t in columns(copy)} | set(layout(copy)))


def test_a_failing_step_to_schema_3_leaves_the_database_at_schema_2(tmp_path, monkeypatch):
    db = make_v2(tmp_path / "v2.db")
    before = layout(db)
    monkeypatch.setattr(db_schema, "TABLES_V3", (*db_schema.TABLES_V3[:1], "CREATE TABLE broken ("))
    with pytest.raises(sqlite3.OperationalError):
        db_schema.init_db(db)
    assert version(db) == 2 and layout(db) == before                   # the added columns and the first table were rolled back
    assert migration_copies(tmp_path)                                  # the copy before the step stays


def test_opening_again_changes_nothing(tmp_path):
    db = make_v01(tmp_path / "old.db")
    db_schema.init_db(db).close()
    first = digest(db)
    db_schema.init_db(db).close()
    assert digest(db) == first


def test_database_from_a_newer_program_is_refused_untouched(tmp_path):
    db = make_v01(tmp_path / "future.db", user_version=SCHEMA_VERSION + 1)
    before = digest(db)
    with pytest.raises(SystemExit) as exc:
        db_schema.init_db(db)
    message = str(exc.value)
    assert str(db) in message and str(SCHEMA_VERSION + 1) in message and str(SCHEMA_VERSION) in message
    assert digest(db) == before
    assert version(db) == SCHEMA_VERSION + 1


def test_main_refuses_a_newer_database_before_it_writes_anything(tmp_path):
    db = make_v01(tmp_path / "future.db", user_version=SCHEMA_VERSION + 5)
    lua = tmp_path / "StatTracker.lua"
    lua.write_text('StatTrackerDB = { meta = { [1] = { name = "x", cat = "y" } }, chars = { ["A-B"] = '
                   '{ scannedAt = "2026-10-02 10:00:00", stats = { [1] = "5" } } } }', encoding="utf-8")
    page = tmp_path / "out.html"
    before = digest(db)
    with pytest.raises(SystemExit) as exc:
        stat_parser.main(["--input", str(lua), "--db", str(db), "--output", str(page)])
    assert "schema" in str(exc.value).lower()
    assert digest(db) == before and not page.exists()


def test_connection_keeps_its_normal_transaction_handling(tmp_path):
    # import_data commits only at its end; a migration must not leave the connection in autocommit
    for db in (tmp_path / "new.db", make_v01(tmp_path / "old.db")):
        conn = db_schema.init_db(db)
        assert conn.isolation_level == ""
        conn.close()


def test_migrations_run_in_order_and_each_raises_the_number(tmp_path, monkeypatch):
    order = []
    monkeypatch.setattr(db_schema, "SCHEMA_VERSION", 3)
    monkeypatch.setattr(db_schema, "MIGRATIONS", {
        1: lambda conn: order.append(1),
        2: lambda conn: order.append(2),
        3: lambda conn: order.append(3),
    })
    db = make_v01(tmp_path / "old.db")
    db_schema.init_db(db).close()
    assert order == [1, 2, 3] and version(db) == 3


def test_failed_migration_rolls_back_and_keeps_the_last_good_version(tmp_path, monkeypatch):
    def broken(conn):
        conn.execute("CREATE TABLE half_done (x)")
        conn.execute("DELETE FROM stat_values")
        raise RuntimeError("boom")

    monkeypatch.setattr(db_schema, "SCHEMA_VERSION", 2)
    monkeypatch.setattr(db_schema, "MIGRATIONS", {1: lambda conn: None, 2: broken})
    db = make_v01(tmp_path / "old.db")
    before = rows(db)
    with pytest.raises(RuntimeError, match="boom"):
        db_schema.init_db(db)
    assert version(db) == 1                               # step 1 is complete, step 2 left no trace
    assert rows(db) == before
    conn = sqlite3.connect(db)
    assert conn.execute("SELECT name FROM sqlite_master WHERE name='half_done'").fetchone() is None
    conn.close()


def test_excel_export_reads_unstamped_and_current_databases_without_writing(tmp_path):
    for number in (0, SCHEMA_VERSION):
        db = make_v01(tmp_path / f"wow_stats_v{number}.db", user_version=number)
        before = digest(db)
        chars, stats = export_xlsx.load_db(db)
        assert [c["key"] for c in chars] == ["Alice-Realm"]
        assert digest(db) == before and version(db) == number     # reading never stamps


def test_excel_export_refuses_a_newer_database_untouched(tmp_path):
    db = make_v01(tmp_path / "wow_stats.db", user_version=SCHEMA_VERSION + 1)
    before = digest(db)
    with pytest.raises(SystemExit) as exc:
        export_xlsx.load_db(db)
    assert str(db) in str(exc.value) and str(SCHEMA_VERSION + 1) in str(exc.value)
    assert digest(db) == before


def test_whole_export_stops_when_one_database_is_too_new(tmp_path):
    pytest.importorskip("openpyxl")
    make_v01(tmp_path / "wow_stats.db")
    newer = make_v01(tmp_path / "wow_stats_anniversary.db", user_version=SCHEMA_VERSION + 1)
    out = tmp_path / "out.xlsx"
    with pytest.raises(SystemExit) as exc:
        export_xlsx.export(out, tmp_path)
    assert newer.name in str(exc.value) or str(newer) in str(exc.value)
    assert not out.exists()                                   # no half workbook


def test_import_is_unchanged_on_a_stamped_database(tmp_path):
    db = make_v01(tmp_path / "old.db")
    lua = tmp_path / "StatTracker.lua"
    lua.write_text('StatTrackerDB = { meta = { [1] = { name = "x", cat = "y" } }, chars = { ["A-B"] = '
                   '{ scannedAt = "2026-10-02 10:00:00", stats = { [1] = "5" } } } }', encoding="utf-8")
    page = tmp_path / "out.html"
    args = ["--input", str(lua), "--db", str(db), "--output", str(page)]
    stat_parser.main(args)
    stat_parser.main(args)                                # idempotent as before
    conn = sqlite3.connect(db)
    assert conn.execute("SELECT COUNT(*) FROM scans").fetchone()[0] == 2     # the old scan + the new one
    conn.close()
    assert version(db) == SCHEMA_VERSION


def make_v5(path, monkeypatch):
    """A database of schema 5 with one scan and one session with a statistic (the step to 6 is held back), without the copy that this makes."""
    with monkeypatch.context() as patch:
        patch.setattr(db_schema, "SCHEMA_VERSION", 5)
        make_v01(path)
        db_schema.init_db(path).close()
    shutil.rmtree(path.parent / "backups")
    conn = sqlite3.connect(path)
    for table in (*V6_TABLES, *V7_TABLES):                     # a new file would get every table: a schema 5 file has none of these
        conn.execute(f"DROP TABLE IF EXISTS {table}")
    conn.execute("INSERT INTO sessions(char_key, started_at, stopped_at, money_start) VALUES ('A-B', 100, 160, 5)")
    conn.execute("INSERT INTO session_stats(session_id, stat_id, start_value, stop_value) VALUES (1, 107, 1, 2)")
    conn.commit()
    conn.close()
    assert version(path) == 5 and not set(V6_TABLES) & set(layout(path))
    return path


def test_schema_5_gets_the_zone_tables_empty_and_the_sessions_stay(tmp_path, monkeypatch):
    db_schema.init_db(tmp_path / "new.db").close()
    db = make_v5(tmp_path / "v5.db", monkeypatch)
    conn = sqlite3.connect(db)
    before = [conn.execute(f"SELECT * FROM {t}").fetchall() for t in ("scans", "sessions", "session_stats")]
    conn.close()
    db_schema.init_db(db).close()
    assert version(db) == SCHEMA_VERSION and layout(db) == layout(tmp_path / "new.db")
    conn = sqlite3.connect(db)
    after = [conn.execute(f"SELECT * FROM {t}").fetchall() for t in ("scans", "sessions", "session_stats")]
    assert [[row[:len(old[0])] for row in new] for new, old in zip(after, before)] == before and all(before)      # later columns are added
    assert [conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in V6_TABLES] == [0] * len(V6_TABLES)
    conn.close()
    (copy,) = migration_copies(tmp_path)
    assert copy.name.endswith(f".pre-v{SCHEMA_VERSION}.bak") and version(copy) == 5


def test_a_failing_step_to_schema_6_leaves_the_database_at_schema_5(tmp_path, monkeypatch):
    db = make_v5(tmp_path / "v5.db", monkeypatch)
    before = layout(db)
    monkeypatch.setattr(db_schema, "TABLES_V6", (*db_schema.TABLES_V6[:2], "CREATE TABLE broken ("))
    with pytest.raises(sqlite3.OperationalError):
        db_schema.init_db(db)
    assert version(db) == 5 and layout(db) == before
    assert migration_copies(tmp_path)


def test_schema_6_gets_the_map_tables_empty(tmp_path, monkeypatch):
    db_schema.init_db(tmp_path / "new.db").close()
    with monkeypatch.context() as patch:
        patch.setattr(db_schema, "SCHEMA_VERSION", 6)
        db = make_v01(tmp_path / "v6.db")
        db_schema.init_db(db).close()
    shutil.rmtree(tmp_path / "backups")
    conn = sqlite3.connect(db)
    for table in V7_TABLES:
        conn.execute(f"DROP TABLE IF EXISTS {table}")
    conn.execute("INSERT INTO zone_defs VALUES ('m1', 'A')")
    conn.commit()
    conn.close()
    assert version(db) == 6
    db_schema.init_db(db).close()
    assert version(db) == SCHEMA_VERSION and layout(db) == layout(tmp_path / "new.db")
    conn = sqlite3.connect(db)
    assert conn.execute("SELECT * FROM zone_defs").fetchall() == [("m1", "A")]
    assert [conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in V7_TABLES] == [0, 0]
    conn.close()
    (copy,) = migration_copies(tmp_path)
    assert version(copy) == 6


def test_schema_7_gets_the_table_of_the_zone_shapes_empty(tmp_path, monkeypatch):
    db_schema.init_db(tmp_path / "new.db").close()
    with monkeypatch.context() as patch:
        patch.setattr(db_schema, "SCHEMA_VERSION", 7)
        db = make_v01(tmp_path / "v7.db")
        db_schema.init_db(db).close()
    shutil.rmtree(tmp_path / "backups")
    conn = sqlite3.connect(db)
    conn.execute("DROP TABLE IF EXISTS zone_areas")
    conn.execute("INSERT INTO zone_places VALUES ('m1', 5, 0, 1, 0, 1)")
    conn.commit()
    conn.close()
    assert version(db) == 7
    db_schema.init_db(db).close()
    assert version(db) == SCHEMA_VERSION and layout(db) == layout(tmp_path / "new.db")
    conn = sqlite3.connect(db)
    assert conn.execute("SELECT * FROM zone_places").fetchall() == [("m1", 5, 0, 1, 0, 1)]
    assert conn.execute("SELECT COUNT(*) FROM zone_areas").fetchone()[0] == 0
    conn.close()
    (copy,) = migration_copies(tmp_path)
    assert version(copy) == 7


def make_v8(tmp_path, monkeypatch):
    """A database of schema 8 with a scan and a session, and no copy lying around."""
    with monkeypatch.context() as patch:
        patch.setattr(db_schema, "SCHEMA_VERSION", 8)
        db = make_v01(tmp_path / "v8.db")
        db_schema.init_db(db).close()
    shutil.rmtree(tmp_path / "backups")
    conn = sqlite3.connect(db)
    conn.execute("INSERT INTO sessions(char_key, started_at, stopped_at) VALUES ('A-B', 100, 160)")
    conn.execute("INSERT INTO session_zones VALUES (1, 'taxi', 60, 0)")
    conn.commit()
    conn.close()
    assert version(db) == 8 and not set(V9_TABLES) & set(layout(db))
    return db


def test_schema_8_gets_the_tables_of_the_flights_empty_and_everything_else_stays(tmp_path, monkeypatch):
    db_schema.init_db(tmp_path / "new.db").close()
    db = make_v8(tmp_path, monkeypatch)
    before = rows(db)
    db_schema.init_db(db).close()
    assert version(db) == SCHEMA_VERSION and layout(db) == layout(tmp_path / "new.db") and rows(db) == before
    conn = sqlite3.connect(db)
    assert [row[:8] for row in conn.execute("SELECT * FROM session_zones")] == [(1, "taxi", 60, 0, None, None, None, None)]
    assert [conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in V9_TABLES] == [0, 0]
    conn.close()
    (copy,) = migration_copies(tmp_path)
    assert version(copy) == 8 and not set(V9_TABLES) & set(layout(copy))


def test_a_failing_step_to_schema_9_leaves_the_database_at_schema_8(tmp_path, monkeypatch):
    db = make_v8(tmp_path, monkeypatch)
    before = layout(db)
    monkeypatch.setattr(db_schema, "TABLES_V9", (*db_schema.TABLES_V9[:1], "CREATE TABLE broken ("))
    with pytest.raises(sqlite3.OperationalError):
        db_schema.init_db(db)
    assert version(db) == 8 and layout(db) == before and migration_copies(tmp_path)


def make_v11(tmp_path, monkeypatch):
    """A database of schema 11 with one flight route: a database of schema 0 taken through the steps up to 11."""
    path = tmp_path / "v11.db"
    with monkeypatch.context() as patch:
        patch.setattr(db_schema, "SCHEMA_VERSION", 11)
        make_v01(path)
        db_schema.init_db(path).close()
    shutil.rmtree(tmp_path / "backups")
    conn = sqlite3.connect(path)
    conn.execute("INSERT INTO flight_routes(route, map_id, path) VALUES ('1414:1,1:2,2', 1414, '1,1;2,2')")
    conn.commit()
    conn.close()
    assert version(path) == 11
    return path


def flight_routes(path):
    conn = sqlite3.connect(path)
    try:
        return conn.execute("SELECT * FROM flight_routes").fetchall()
    finally:
        conn.close()


def test_schema_11_gets_the_names_of_the_flight_points_empty_and_every_route_stays(tmp_path, monkeypatch):
    db_schema.init_db(tmp_path / "new.db").close()
    db = make_v11(tmp_path, monkeypatch)
    before = rows(db)
    db_schema.init_db(db).close()
    assert version(db) == SCHEMA_VERSION and rows(db) == before
    assert layout(db) == layout(tmp_path / "new.db")
    assert [c for c, _t in columns(db, "flight_routes")][-2:] == ["from_name", "to_name"]
    assert flight_routes(db) == [("1414:1,1:2,2", 1414, "1,1;2,2", None, None)]
    (copy,) = migration_copies(tmp_path)                                  # the copy holds the state before
    assert copy.name.endswith(f".pre-v{SCHEMA_VERSION}.bak") and version(copy) == 11
    assert flight_routes(copy) == [("1414:1,1:2,2", 1414, "1,1;2,2")]


def test_a_failing_step_to_schema_12_leaves_the_database_at_schema_11(tmp_path, monkeypatch):
    db = make_v11(tmp_path, monkeypatch)
    before = layout(db)
    monkeypatch.setattr(db_schema, "TABLES_V12", (*db_schema.TABLES_V12[:1], "CREATE TABLE broken ("))
    with pytest.raises(sqlite3.OperationalError):
        db_schema.init_db(db)
    assert version(db) == 11 and layout(db) == before                     # the first column was rolled back with it
    assert migration_copies(tmp_path)


ZONE_STATE_COLUMNS = ["combat_seconds", "dead_seconds", "rested_seconds", "group_seconds"]


def make_v12(tmp_path, monkeypatch):
    """A database of schema 12 with one zone of a session: a database of schema 0 taken through the steps up to 12."""
    path = tmp_path / "v12.db"
    with monkeypatch.context() as patch:
        patch.setattr(db_schema, "SCHEMA_VERSION", 12)
        make_v01(path)
        db_schema.init_db(path).close()
    shutil.rmtree(tmp_path / "backups")
    conn = sqlite3.connect(path)
    conn.execute("INSERT INTO sessions(char_key, started_at, stopped_at) VALUES ('A-B', 100, 160)")
    conn.execute("INSERT INTO session_zones VALUES (1, 'm1425', 60, 5)")
    conn.execute("INSERT INTO session_flights VALUES (1, '1414:1,1:2,2', 3)")
    conn.commit()
    conn.close()
    assert version(path) == 12
    return path


def zone_rows(path):
    conn = sqlite3.connect(path)
    try:
        return conn.execute("SELECT * FROM session_zones").fetchall()
    finally:
        conn.close()


def test_schema_12_gets_the_times_of_a_zone_empty_and_every_zone_stays(tmp_path, monkeypatch):
    db_schema.init_db(tmp_path / "new.db").close()
    db = make_v12(tmp_path, monkeypatch)
    db_schema.init_db(db).close()
    assert version(db) == SCHEMA_VERSION and layout(db) == layout(tmp_path / "new.db")
    assert [c for c, _t in columns(db, "session_zones")][4:8] == ZONE_STATE_COLUMNS
    assert [row[:8] for row in zone_rows(db)] == [(1, "m1425", 60, 5, None, None, None, None)]     # not known is NULL, never 0
    conn = sqlite3.connect(db)
    assert conn.execute("SELECT * FROM session_flights").fetchall() == [(1, "1414:1,1:2,2", 3, None)]
    conn.close()
    (copy,) = migration_copies(tmp_path)
    assert copy.name.endswith(f".pre-v{SCHEMA_VERSION}.bak") and version(copy) == 12
    assert zone_rows(copy) == [(1, "m1425", 60, 5)]


def test_a_failing_step_to_schema_13_leaves_the_database_at_schema_12(tmp_path, monkeypatch):
    db = make_v12(tmp_path, monkeypatch)
    before = layout(db)
    monkeypatch.setattr(db_schema, "TABLES_V13", (*db_schema.TABLES_V13[:1], "CREATE TABLE broken ("))
    with pytest.raises(sqlite3.OperationalError):
        db_schema.init_db(db)
    assert version(db) == 12 and layout(db) == before
    assert migration_copies(tmp_path)
