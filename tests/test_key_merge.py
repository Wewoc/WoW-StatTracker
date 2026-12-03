# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
# One character under two keys: the WoW Forever client names no realm, so the addon writes "Name-" where it wrote "Name-Realm" before. The importer
# files the old scans under the new key (importer.key_aliases says which keys are one character, importer.fold_chars moves what the database holds,
# db_backup.merge_backup makes the copy before, stat_parser.main orders the steps). Nothing is guessed: both keys need the same surname.

import sqlite3

import pytest

from app import stat_parser
import json

from pages import plotly_asset, stat_history
from store import db_backup, db_schema, importer
from test_data_contract import NEW_PARTS, scan_lua
from test_history_hook import res  # noqa: F401  (the fixture: templates and a fake plotly.js, pinned)

OLD = "Catless-CAMWOW EU4 Realm 3 PvE"
NEW = "Catless-"
SURNAME = 'surname = "Everbeen",'
TABLES = ("scans", "stat_values", "scan_gear", "scan_reputation")


# ---------------------------------------------------------------- helpers
def rich(at, surname=SURNAME):
    """A scan with equipment and a reputation list (so the rows that hang on a scan are there), written at `at`."""
    return NEW_PARTS.replace("2026-10-01 10:00:00", at).replace('stats = { [1] = "5" },', f'stats = {{ [1] = "5" }}, {surname}', 1)


def write_file(folder, entries):
    """StatTracker.lua: entries = {key: [scan text, ...]} newest first; the first one is `chars`, the rest `history`."""
    chars = ", ".join(f'["{key}"] = {scans[0]}' for key, scans in entries.items())
    history = ", ".join(f'["{key}"] = {{ {", ".join(scans[1:])} }}' for key, scans in entries.items() if len(scans) > 1)
    path = folder / "StatTracker.lua"
    path.write_text('StatTrackerDB = { version = 5, meta = { [1] = { name = "x", cat = "y" } }, '
                    f'repMeta = {{ [2696] = {{ name = "Amani" }}, [2698] = {{ name = "Midnight" }} }}, history = {{ {history} }}, chars = {{ {chars} }} }}',
                    encoding="utf-8")
    return path


def run(folder, lua, *extra):
    stat_parser.main(["--input", str(lua), "--db", str(folder / "wow_stats.db"), "--output", str(folder / "stats.html"), *extra])


def counts(folder):
    conn = sqlite3.connect(folder / "wow_stats.db")
    try:
        return {table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] for table in TABLES}
    finally:
        conn.close()


def keys_in(folder):
    conn = sqlite3.connect(folder / "wow_stats.db")
    try:
        return dict(conn.execute("SELECT char_key, COUNT(*) FROM scans GROUP BY char_key"))
    finally:
        conn.close()


def copies(folder):
    return sorted((folder / "backups" / "merge").glob("*.pre-merge.bak")) if (folder / "backups" / "merge").exists() else []


def scan_d(at, surname=None):
    return {"scannedAt": at, "stats": {1: "5"}, **({"surname": surname} if surname is not None else {})}


def plain(chars, history=None):
    return {"meta": {1: {"name": "x", "cat": "y"}}, "chars": chars, "history": history or {}}


@pytest.fixture
def conn(tmp_path):
    connection = db_schema.init_db(tmp_path / "wow_stats.db")
    yield connection
    connection.close()


# ---------------------------------------------------------------- which keys are one character
def test_a_key_with_a_realm_maps_to_the_key_without_one_when_both_have_the_same_surname(conn):
    db = plain({OLD: scan_d("2026-11-19 10:00:00", "Everbeen"), NEW: scan_d("2026-12-02 10:00:00", "Everbeen")})
    assert importer.key_aliases(conn, db) == {OLD: NEW}


@pytest.mark.parametrize("chars", [
    {OLD: scan_d("2026-11-19 10:00:00", "Everbeen"), NEW: scan_d("2026-12-02 10:00:00", "Other")},       # another surname: another character
    {OLD: scan_d("2026-11-19 10:00:00"), NEW: scan_d("2026-12-02 10:00:00", "Everbeen")},                # no surname at the old key: not sure
    {OLD: scan_d("2026-11-19 10:00:00", "Everbeen"), NEW: scan_d("2026-12-02 10:00:00")},                # no surname at the new key: not sure
    {OLD: scan_d("2026-11-19 10:00:00", "Everbeen")},                                                    # no twin without a realm (Retail)
    {NEW: scan_d("2026-12-02 10:00:00", "Everbeen")},                                                    # nothing to merge
    {"Catless-Other": scan_d("2026-11-19 10:00:00", "Everbeen"), OLD: scan_d("2026-11-19 10:00:00", "Everbeen"),
     NEW: scan_d("2026-12-02 10:00:00", "Everbeen")},                                                    # two old keys for one: which one? none
    {"Wewoc-Antonidas": scan_d("2026-11-19 10:00:00", "Everbeen"), "Other-": scan_d("2026-12-02 10:00:00", "Everbeen")},   # another name
], ids=["other-surname", "old-no-surname", "new-no-surname", "no-twin", "only-new", "two-old-keys", "other-name"])
def test_nothing_is_merged_unless_it_is_sure(conn, chars):
    assert importer.key_aliases(conn, plain(chars)) == {}


def test_a_key_on_the_blacklist_is_never_merged(conn):
    db = plain({OLD: scan_d("2026-11-19 10:00:00", "Everbeen"), NEW: scan_d("2026-12-02 10:00:00", "Everbeen")})
    assert importer.key_aliases(conn, db, skip=[OLD]) == {} and importer.key_aliases(conn, db, skip=[NEW]) == {}
    assert importer.key_aliases(conn, db, skip=["Other-One"]) == {OLD: NEW}


def test_the_newest_scan_of_a_key_decides_which_surname_it_has(conn):
    ring = {OLD: {1: scan_d("2026-11-01 10:00:00")}}                                      # an older scan without a surname does not count
    db = plain({OLD: scan_d("2026-11-19 10:00:00", "Everbeen"), NEW: scan_d("2026-12-02 10:00:00", "Everbeen")}, ring)
    assert importer.key_aliases(conn, db) == {OLD: NEW}
    silent = plain({OLD: scan_d("2026-11-19 10:00:00"), NEW: scan_d("2026-12-02 10:00:00", "Everbeen")},
                   {OLD: {1: scan_d("2026-11-01 10:00:00", "Everbeen")}})                   # the newest has none: not sure
    assert importer.key_aliases(conn, silent) == {}


def test_the_database_counts_as_well_as_the_file(conn):
    importer.import_data(conn, plain({OLD: scan_d("2026-11-19 10:00:00", "Everbeen"), NEW: scan_d("2026-12-01 10:00:00", "Everbeen")}))
    file_only_new = plain({NEW: scan_d("2026-12-02 10:00:00", "Everbeen")})
    assert importer.key_aliases(conn, file_only_new) == {OLD: NEW}                         # the old key is in the database only
    assert importer.folded_keys(conn, {OLD: NEW}) == {OLD: NEW}
    assert importer.folded_keys(conn, {"Nobody-Here": NEW}) == {}


def test_an_older_scan_in_the_file_does_not_overrule_a_newer_one_in_the_database(conn):
    importer.import_data(conn, plain({OLD: scan_d("2026-11-19 10:00:00", "Everbeen"), NEW: scan_d("2026-12-05 10:00:00", "Everbeen")}))
    stale = plain({NEW: scan_d("2026-12-02 10:00:00", "Other")})                         # the newest scan of NEW is the one in the database
    assert importer.key_aliases(conn, stale) == {OLD: NEW}


def test_a_file_that_is_no_scan_table_gives_no_mapping_and_is_left_to_import_data(conn):
    assert importer.key_aliases(conn, {"meta": {}}) == {} and importer.key_aliases(conn, {"chars": {}}) == {} and importer.key_aliases(conn, None) == {}


def test_import_data_files_the_scans_of_an_old_key_under_the_new_one(conn):
    db = plain({OLD: scan_d("2026-11-19 10:00:00", "Everbeen"), NEW: scan_d("2026-12-02 10:00:00", "Everbeen")},
               {OLD: {1: scan_d("2026-11-18 10:00:00", "Everbeen")}})
    assert importer.import_data(conn, db, aliases={OLD: NEW}) == (3, 0, [NEW])
    assert dict(conn.execute("SELECT char_key, COUNT(*) FROM scans GROUP BY char_key")) == {NEW: 3}
    assert importer.import_data(conn, db, aliases={OLD: NEW}) == (0, 3, [])                # again: nothing new, nothing doubled


# ---------------------------------------------------------------- the move in the database
def test_the_scans_in_the_database_move_with_everything_that_hangs_on_them(tmp_path):
    run(tmp_path, write_file(tmp_path, {OLD: [rich("2026-11-19 10:00:00"), rich("2026-11-18 10:00:00")]}))
    before = counts(tmp_path)
    assert keys_in(tmp_path) == {OLD: 2} and all(before.values())
    run(tmp_path, write_file(tmp_path, {NEW: [rich("2026-12-02 10:00:00")]}))
    assert keys_in(tmp_path) == {NEW: 3}                                                   # one character, all its scans
    after = counts(tmp_path)
    assert after["scans"] == 3 and after["stat_values"] > before["stat_values"] and after["scan_gear"] > before["scan_gear"]
    conn = sqlite3.connect(tmp_path / "wow_stats.db")
    try:
        assert conn.execute("SELECT COUNT(*) FROM scan_gear g LEFT JOIN scans s ON s.scan_id = g.scan_id WHERE s.scan_id IS NULL").fetchone()[0] == 0
        assert conn.execute("SELECT MAX(level), MAX(scanned_at) FROM scans WHERE char_key = ?", (NEW,)).fetchone()[1] == "2026-12-02 10:00:00"
    finally:
        conn.close()


def test_a_copy_of_the_database_is_made_first_and_says_so(tmp_path, capsys):
    run(tmp_path, write_file(tmp_path, {OLD: [rich("2026-11-19 10:00:00")]}))
    assert copies(tmp_path) == []                                                          # nothing to merge yet, no copy for nothing
    capsys.readouterr()
    run(tmp_path, write_file(tmp_path, {NEW: [rich("2026-12-02 10:00:00")]}))
    (copy,) = copies(tmp_path)
    kept = sqlite3.connect(copy)
    try:
        assert dict(kept.execute("SELECT char_key, COUNT(*) FROM scans GROUP BY char_key")) == {OLD: 1}       # the state before the merge
    finally:
        kept.close()
    out = capsys.readouterr().out
    assert f"{OLD} -> {NEW}" in out and str(copy) in out


def test_a_second_import_with_both_keys_still_in_the_file_changes_nothing(tmp_path, capsys):
    run(tmp_path, write_file(tmp_path, {OLD: [rich("2026-11-19 10:00:00")]}))
    both = write_file(tmp_path, {OLD: [rich("2026-11-19 10:00:00")], NEW: [rich("2026-12-02 10:00:00")]})   # the addon keeps the old entry for good
    run(tmp_path, both)
    state = (counts(tmp_path), keys_in(tmp_path), len(copies(tmp_path)))
    capsys.readouterr()
    run(tmp_path, both)
    assert (counts(tmp_path), keys_in(tmp_path), len(copies(tmp_path))) == state and state[1] == {NEW: 2} and state[2] == 1
    out = capsys.readouterr().out
    assert "merged" not in out and "zusammengef" not in out and "pre-merge" not in out


def test_a_new_database_with_both_keys_in_the_file_gets_one_character_and_no_copy(tmp_path):
    run(tmp_path, write_file(tmp_path, {OLD: [rich("2026-11-19 10:00:00"), rich("2026-11-18 10:00:00")], NEW: [rich("2026-12-02 10:00:00")]}))
    assert keys_in(tmp_path) == {NEW: 3} and copies(tmp_path) == []


def test_a_retail_character_with_a_realm_is_not_touched(tmp_path, capsys):
    run(tmp_path, write_file(tmp_path, {"Wewoc-Antonidas": [rich("2026-11-19 10:00:00")]}))
    run(tmp_path, write_file(tmp_path, {"Wewoc-Antonidas": [rich("2026-11-20 10:00:00")], "Other-": [rich("2026-11-20 10:00:00")]}))
    assert keys_in(tmp_path) == {"Wewoc-Antonidas": 2, "Other-": 1} and copies(tmp_path) == []


def test_a_database_that_holds_both_keys_from_before_is_merged_and_the_page_of_the_character_is_written_again(tmp_path, monkeypatch):
    seen = []
    real = stat_parser.outputs.build_outputs

    def spy(conn, output, changed, *args, **kwargs):
        seen.append(list(changed))
        return real(conn, output, changed, *args, **kwargs)
    monkeypatch.setattr(stat_parser.outputs, "build_outputs", spy)
    conn = db_schema.init_db(tmp_path / "wow_stats.db")                                      # what a program without the merge made of such a file
    importer.import_data(conn, plain({k: scan_d(s, "Everbeen") for k, s in
                                      ((OLD, "2026-11-19 10:00:00"), (NEW, "2026-12-02 10:00:00"))},
                                     {OLD: {1: scan_d("2026-11-18 10:00:00", "Everbeen")}}))
    conn.close()
    assert keys_in(tmp_path) == {OLD: 2, NEW: 1}
    run(tmp_path, write_file(tmp_path, {OLD: [rich("2026-11-19 10:00:00"), rich("2026-11-18 10:00:00")], NEW: [rich("2026-12-02 10:00:00")]}))
    assert keys_in(tmp_path) == {NEW: 3} and len(copies(tmp_path)) == 1
    assert seen[-1] == [NEW]                                                                 # no scan was new, but the page of the character has more scans now


def test_a_scan_the_new_key_already_has_at_the_same_time_is_a_copy_and_is_dropped(conn):
    importer.import_data(conn, plain({OLD: scan_d("2026-11-19 10:00:00", "Everbeen")}, {OLD: {1: scan_d("2026-11-18 10:00:00", "Everbeen")}}))
    importer.import_data(conn, plain({NEW: scan_d("2026-11-19 10:00:00", "Everbeen")}))
    assert importer.fold_chars(conn, {OLD: NEW}) == (1, 1)                                 # the 18th moves, the 19th was there already
    assert dict(conn.execute("SELECT char_key, COUNT(*) FROM scans GROUP BY char_key")) == {NEW: 2}
    assert conn.execute("SELECT COUNT(*) FROM stat_values WHERE scan_id NOT IN (SELECT scan_id FROM scans)").fetchone()[0] == 0


def test_an_error_while_merging_leaves_the_database_as_it_was(tmp_path):
    run(tmp_path, write_file(tmp_path, {OLD: [rich("2026-11-19 10:00:00"), rich("2026-11-18 10:00:00")], "Other-One": [rich("2026-11-19 10:00:00", "")]}))
    conn = sqlite3.connect(tmp_path / "wow_stats.db")
    before = counts(tmp_path)

    def counts_of(connection):
        return {table: connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] for table in TABLES}

    class Fails:
        def __init__(self, inner):
            self.inner = inner

        def execute(self, sql, params=()):
            if "scan_reputation" in sql and params == (OLD,):
                raise sqlite3.OperationalError("boom")
            return self.inner.execute(sql, params)

        def commit(self):
            self.inner.commit()

        def rollback(self):
            self.inner.rollback()
    with pytest.raises(sqlite3.OperationalError, match="boom"):
        importer.fold_chars(Fails(conn), {OLD: NEW})
    assert counts_of(conn) == before and dict(conn.execute("SELECT char_key, COUNT(*) FROM scans GROUP BY char_key")) == {OLD: 2, "Other-One": 1}
    # ^ all or nothing, seen from the same connection (the move of the scans was undone, not just left uncommitted)
    conn.close()
    assert keys_in(tmp_path) == {OLD: 2, "Other-One": 1} and counts(tmp_path) == before     # and nothing was committed behind the back


def test_when_the_copy_cannot_be_written_nothing_is_merged(tmp_path, monkeypatch):
    run(tmp_path, write_file(tmp_path, {OLD: [rich("2026-11-19 10:00:00")]}))
    first = sqlite3.connect(tmp_path / "wow_stats.db")
    db_backup.daily_backup(first, tmp_path / "wow_stats.db")                                 # the copy of the day exists: only the merge asks for a copy
    first.close()
    refused = []

    def refuse(_conn, target):
        refused.append(target)
        raise db_backup.BackupError("disk full")
    monkeypatch.setattr(db_backup, "_write_copy", refuse)
    before = counts(tmp_path)
    with pytest.raises(SystemExit) as exc:
        run(tmp_path, write_file(tmp_path, {NEW: [rich("2026-12-02 10:00:00")]}))
    assert "disk full" in str(exc.value) and [p.parent.name for p in refused] == ["merge"]   # it was the copy before the merge that failed
    assert counts(tmp_path) == before and keys_in(tmp_path) == {OLD: 1}                      # nothing merged, nothing imported


def test_the_blacklist_keeps_a_key_from_being_merged_in_a_run(tmp_path):
    run(tmp_path, write_file(tmp_path, {OLD: [rich("2026-11-19 10:00:00")]}))
    run(tmp_path, write_file(tmp_path, {NEW: [rich("2026-12-02 10:00:00")]}), "--skip", f'["{NEW}"]')
    assert keys_in(tmp_path) == {OLD: 1} and copies(tmp_path) == []


# ---------------------------------------------------------------- the history page of the old key
def pages_in(folder):
    return sorted(p.name for p in (folder / "history").glob("history-*.html")) if (folder / "history").is_dir() else []


def run_with_pages(folder, entries, *extra):
    run(folder, write_file(folder, entries), "--history-dir", str(folder / "history"), *extra)


def page_links(folder):
    line = next(l for l in (folder / "stats.html").read_text(encoding="utf-8").splitlines() if l.startswith("const DATA = "))
    return json.loads(line[len("const DATA = "):].rstrip(";")).get("history", {}).get("links", {})


OLD_SCANS = [rich("2026-11-19 10:00:00"), rich("2026-11-18 10:00:00")]


def test_the_page_of_the_old_key_goes_when_the_character_has_its_own_page(tmp_path, res, capsys):
    run_with_pages(tmp_path, {OLD: OLD_SCANS})
    assert pages_in(tmp_path) == [stat_history.page_name(OLD)]
    capsys.readouterr()
    run_with_pages(tmp_path, {NEW: [rich("2026-12-02 10:00:00")]})
    assert pages_in(tmp_path) == [stat_history.page_name(NEW)] and list(page_links(tmp_path)) == [NEW]     # one page, linked once
    out = capsys.readouterr().out
    assert "1 removed" in out or "1 entfernt" in out


def test_with_both_keys_in_the_file_there_is_one_page_and_a_second_run_changes_nothing(tmp_path, res, capsys):
    both = {OLD: OLD_SCANS, NEW: [rich("2026-12-02 10:00:00")]}
    run_with_pages(tmp_path, both)
    assert pages_in(tmp_path) == [stat_history.page_name(NEW)]
    capsys.readouterr()
    run_with_pages(tmp_path, both)
    assert pages_in(tmp_path) == [stat_history.page_name(NEW)] and "removed" not in capsys.readouterr().out


def test_the_old_page_stays_when_the_new_one_could_not_be_written(tmp_path, res, capsys):
    run_with_pages(tmp_path, {OLD: OLD_SCANS})
    (res / plotly_asset.FILENAME).unlink()                                                   # no plotly.js: no page can be written
    run_with_pages(tmp_path, {NEW: [rich("2026-12-02 10:00:00")]})
    assert pages_in(tmp_path) == [stat_history.page_name(OLD)]                               # nothing lost for a failed page
    assert keys_in(tmp_path) == {NEW: 3}                                                      # the merge itself is not undone


def test_the_old_page_stays_when_only_the_page_of_this_character_failed(tmp_path, res, monkeypatch):
    other = "Pip-Realm"
    run_with_pages(tmp_path, {OLD: OLD_SCANS, other: [rich("2026-11-19 10:00:00", ""), rich("2026-11-18 10:00:00", "")]})
    real = stat_history.write_page

    def fails_for_the_character(payload, target):
        if payload["char"]["key"] == NEW:
            raise stat_history.HistoryPageError("no space")
        return real(payload, target)
    monkeypatch.setattr(stat_history, "write_page", fails_for_the_character)
    run_with_pages(tmp_path, {NEW: [rich("2026-12-02 10:00:00")], other: [rich("2026-12-02 10:00:00", "")]})
    assert pages_in(tmp_path) == sorted([stat_history.page_name(OLD), stat_history.page_name(other)])     # the page of the other character is linked, ours failed
    assert list(page_links(tmp_path)) == [other]


def test_a_page_of_a_character_that_is_not_merged_stays(tmp_path, res):
    run_with_pages(tmp_path, {"Wewoc-Antonidas": OLD_SCANS})
    run_with_pages(tmp_path, {"Wewoc-Antonidas": [rich("2026-11-20 10:00:00")], "Other-": [rich("2026-11-20 10:00:00")]})
    assert pages_in(tmp_path) == [stat_history.page_name("Wewoc-Antonidas")]


def test_a_page_that_cannot_be_deleted_is_a_warning_and_the_import_goes_on(tmp_path, res, monkeypatch, capsys):
    run_with_pages(tmp_path, {OLD: OLD_SCANS})

    def refuse(_folder, _key):
        raise PermissionError("in use")
    monkeypatch.setattr(stat_history, "remove_page", refuse)
    capsys.readouterr()
    run_with_pages(tmp_path, {NEW: [rich("2026-12-02 10:00:00")]})
    out = capsys.readouterr().out
    assert "in use" in out and OLD in out and keys_in(tmp_path) == {NEW: 3}
    assert stat_history.page_name(OLD) in pages_in(tmp_path)


def test_without_a_pages_folder_nothing_is_deleted(tmp_path, res):
    run_with_pages(tmp_path, {OLD: OLD_SCANS})
    run(tmp_path, write_file(tmp_path, {NEW: [rich("2026-12-02 10:00:00")]}))               # no --history-dir
    assert pages_in(tmp_path) == [stat_history.page_name(OLD)]


# ---------------------------------------------------------------- the copy before
def test_the_copy_before_the_merge_is_whole_named_by_time_and_never_rotated(tmp_path, conn):
    from datetime import datetime
    stamp = datetime(2026, 12, 3, 9, 30, 5)
    target = db_backup.merge_backup(conn, tmp_path / "wow_stats.db", now=stamp)
    assert target == tmp_path / "backups" / "merge" / "wow_stats.20261203-093005.pre-merge.bak" and target.exists()
    assert db_backup.merge_backup(conn, tmp_path / "wow_stats.db", now=stamp) == target       # the same second: the copy of that very state
    other = db_backup.merge_backup(conn, tmp_path / "wow_stats.db", now=datetime(2026, 12, 3, 9, 31, 0))
    assert other != target and db_backup.merge_dir(tmp_path / "wow_stats.db") == target.parent
    daily = tmp_path / "backups" / "daily"
    daily.mkdir(parents=True, exist_ok=True)
    for day in range(1, 12):
        (daily / f"wow_stats.2026-10-{day:02d}.bak").write_bytes(b"x")
    db_backup.rotate(tmp_path / "wow_stats.db")
    assert target.exists() and other.exists()


def test_a_damaged_database_gets_no_copy_so_nothing_may_be_merged(tmp_path):
    class Broken:
        def execute(self, *_args):
            raise sqlite3.DatabaseError("database disk image is malformed")
    with pytest.raises(db_backup.DamagedDatabase):
        db_backup.merge_backup(Broken(), tmp_path / "wow_stats.db")
    assert not (tmp_path / "backups").exists()


# ---------------------------------------------------------------- the notes of the import
def test_the_note_about_missing_scans_counts_an_old_key_as_the_key_it_maps_to():
    db = plain({OLD: scan_d("2026-10-05 10:00:00", "Everbeen"), NEW: scan_d("2026-10-10 10:00:00", "Everbeen")})
    before = {NEW: "2026-10-01 10:00:00"}
    assert "9 days" in importer.import_notes(db, before, 2)[0]                              # without the mapping the old scan is not seen
    assert "4 days" in importer.import_notes(db, before, 2, aliases={OLD: NEW})[0]          # with it the file reaches back to the 5th
