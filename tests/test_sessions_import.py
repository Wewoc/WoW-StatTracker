# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
# The import of the play sessions (schema 5, their zones schema 6): the addon keeps one record per session in its own variable StatTrackerSessions, importer.read_session checks a
# record, importer.import_sessions stores it (one row per character and start, updated in place while the session grows, an older state never replaces a newer
# one), stat_parser.main calls it after the scans. The sessions are an extra: every problem with them is a warning and never stops the scans.
# The sessions follow the scans where the scans go: importer.fold_chars moves them under a merged key (the same session under both keys: the later end
# stays) and importer.delete_chars deletes them with their character.

import copy
import re
import sqlite3
from datetime import datetime
from pathlib import Path

import pytest

from app import actions, stat_parser
from core import i18n
from store import db_backup, db_schema, importer
from store.importer import SessionsResult
from test_char_delete import A, B
from test_delete_action import make   # noqa: F401  (a database for Retail with the characters A-One and B-Two; needs the `instance` fixture)
from test_key_merge import NEW, OLD, SURNAME, plain, rich, run, scan_d, write_file   # noqa: F401  (the helpers that write a Forever-like file)

ADDON_SESSIONS = Path(__file__).resolve().parent.parent / "addon" / "StatTracker" / "StatTrackerSessions.lua"

FULL = {"sampled": 1590, "afk": 40, "playedTotal": 3800.5, "playedEstimate": True,
        "money": {"start": 5000, "stop": 7000, "gained": 2600, "spent": 600},
        "stats": {107: {"start": 100, "stop": 130}, 328: {"stop": 3000}}}


# ---------------------------------------------------------------- helpers
def rec(key="A-B", start=1000, stop=1600, **more):
    return {"key": key, "start": start, "stop": stop, **more}


def table(*records, **more):
    """The variable as the reader gives it: a table whose list is a dict with the keys 1..n."""
    return {"version": 1, "sessions": {i: r for i, r in enumerate(records, 1)}, **more}


def sessions(conn):
    return conn.execute("SELECT char_key, started_at, stopped_at, sampled_at, afk_seconds, played_total, played_estimate, money_start, money_stop, "
                        "money_gained, money_spent FROM sessions ORDER BY char_key, started_at").fetchall()


def stats(conn):
    return conn.execute("SELECT s.char_key, s.started_at, t.stat_id, t.start_value, t.stop_value FROM session_stats t "
                        "JOIN sessions s USING (session_id) ORDER BY 1, 2, 3").fetchall()


def ids(conn):
    return conn.execute("SELECT session_id FROM sessions ORDER BY session_id").fetchall()


def stat_rows(conn):
    """Every row of session_stats, also one that hangs on no session (stats() joins and would not show it)."""
    return conn.execute("SELECT COUNT(*) FROM session_stats").fetchone()[0]


def counted(result):
    """The counts of a SessionsResult without the two times that session_gap reads and the keys it touched (those have their own tests)."""
    return result._replace(previous_stop=None, oldest_start=None, touched=())


@pytest.fixture
def conn(tmp_path):
    connection = db_schema.init_db(tmp_path / "wow_stats.db")
    yield connection
    connection.close()


# ---------------------------------------------------------------- what is stored
def test_a_new_session_is_stored_with_everything_it_knows(conn):
    result = importer.import_sessions(conn, table(rec(**FULL)))
    assert counted(result) == SessionsResult("ok", new=1)
    assert sessions(conn) == [("A-B", 1000, 1600, 1590, 40, 3800.5, 1, 5000, 7000, 2600, 600)]
    assert stats(conn) == [("A-B", 1000, 107, 100, 130), ("A-B", 1000, 328, None, 3000)]      # a start value that is not known stays unknown


def test_what_the_addon_did_not_know_stays_unknown_and_is_never_0(conn):
    importer.import_sessions(conn, table(rec()))
    assert sessions(conn) == [("A-B", 1000, 1600) + (None,) * 8]
    assert stats(conn) == []


def test_an_estimate_flag_of_false_is_stored_as_0_and_none_as_unknown(conn):
    importer.import_sessions(conn, table(rec(start=1, stop=2, playedEstimate=False), rec(start=3, stop=4)))
    assert conn.execute("SELECT played_estimate FROM sessions ORDER BY started_at").fetchall() == [(0,), (None,)]


def test_a_session_of_a_character_without_scans_is_stored_too(conn):
    importer.import_sessions(conn, table(rec(key="Nobody-Here")))
    assert [row[0] for row in sessions(conn)] == ["Nobody-Here"]


def test_a_file_without_the_variable_stores_nothing(conn):
    assert counted(importer.import_sessions(conn, None)) == SessionsResult("absent")
    assert sessions(conn) == []


@pytest.mark.parametrize("variable", [table(), {"version": 1}, {"version": 1, "sessions": None}, {"sessions": {}}])
def test_a_variable_without_records_is_fine_and_stores_nothing(conn, variable):
    assert counted(importer.import_sessions(conn, variable)) == SessionsResult("ok")
    assert sessions(conn) == []


def test_the_version_may_be_missing(conn):
    assert importer.import_sessions(conn, {"sessions": {1: rec()}}).new == 1


# ---------------------------------------------------------------- one session is one row, updated while it grows
def test_importing_the_same_file_again_changes_nothing(conn):
    variable = table(rec(**FULL), rec(start=5000, stop=5100))
    importer.import_sessions(conn, variable)
    before = (sessions(conn), stats(conn), ids(conn))
    assert counted(importer.import_sessions(conn, variable)) == SessionsResult("ok", unchanged=2)
    assert (sessions(conn), stats(conn), ids(conn)) == before


def test_a_session_that_grew_is_replaced_in_place_and_keeps_its_id(conn):
    importer.import_sessions(conn, table(rec(**FULL)))
    (first,) = ids(conn)
    later = rec(stop=1700, sampled=1690, afk=55, playedTotal=3900.5, playedEstimate=False,
                money={"start": 5000, "stop": 9000, "gained": 4600, "spent": 600},
                stats={107: {"start": 100, "stop": 150}, 60: {"start": 3, "stop": 4}})
    assert counted(importer.import_sessions(conn, table(later))) == SessionsResult("ok", updated=1)
    assert ids(conn) == [first]
    assert sessions(conn) == [("A-B", 1000, 1700, 1690, 55, 3900.5, 0, 5000, 9000, 4600, 600)]
    assert stats(conn) == [("A-B", 1000, 60, 3, 4), ("A-B", 1000, 107, 100, 150)]       # the record replaces the whole state: 328 is gone, not mixed in


def test_an_older_state_never_replaces_a_newer_one(conn):
    importer.import_sessions(conn, table(rec(stop=1700, **{"stats": {107: {"start": 1, "stop": 9}}})))
    before = (sessions(conn), stats(conn))
    assert counted(importer.import_sessions(conn, table(rec(stop=1650, **{"stats": {107: {"start": 1, "stop": 2}}})))) == SessionsResult("ok", unchanged=1)
    assert (sessions(conn), stats(conn)) == before


def test_the_same_end_with_other_values_replaces_and_with_the_same_values_does_not(conn):
    importer.import_sessions(conn, table(rec(afk=10)))
    assert importer.import_sessions(conn, table(rec(afk=10))).unchanged == 1
    assert importer.import_sessions(conn, table(rec(afk=20))).updated == 1
    assert sessions(conn)[0][4] == 20


def test_the_same_end_with_other_statistics_replaces(conn):
    importer.import_sessions(conn, table(rec(stats={107: {"start": 1, "stop": 2}})))
    assert importer.import_sessions(conn, table(rec(stats={107: {"start": 1, "stop": 3}}))).updated == 1
    assert stats(conn) == [("A-B", 1000, 107, 1, 3)]


def test_the_import_commits_its_own_work(conn, tmp_path):
    importer.import_sessions(conn, table(rec(**FULL)))
    other = sqlite3.connect(tmp_path / "wow_stats.db")                    # a second connection sees only what was committed
    try:
        assert other.execute("SELECT COUNT(*) FROM sessions").fetchone()[0] == 1
        assert other.execute("SELECT COUNT(*) FROM session_stats").fetchone()[0] == 2
    finally:
        other.close()


def test_sessions_of_other_characters_or_other_starts_are_other_rows(conn):
    importer.import_sessions(conn, table(rec(), rec(start=2000, stop=2100), rec(key="C-D")))
    assert [row[:2] for row in sessions(conn)] == [("A-B", 1000), ("A-B", 2000), ("C-D", 1000)]


# ---------------------------------------------------------------- the key mapping and the blacklist (like the scans)
def test_a_session_of_an_old_key_is_stored_under_the_key_it_maps_to(conn):
    result = importer.import_sessions(conn, table(rec(key="Catless-Realm")), aliases={"Catless-Realm": "Catless-"})
    assert result.new == 1 and [row[0] for row in sessions(conn)] == ["Catless-"]


def test_a_session_written_under_both_keys_is_one_session(conn):
    both = table(rec(key="Catless-Realm", **FULL), rec(key="Catless-", **FULL))
    assert counted(importer.import_sessions(conn, both, aliases={"Catless-Realm": "Catless-"})) == SessionsResult("ok", new=1, unchanged=1)
    assert [row[0] for row in sessions(conn)] == ["Catless-"]


def test_a_session_of_a_deleted_character_is_not_stored(conn):
    result = importer.import_sessions(conn, table(rec(key="Gone-X"), rec(key="Kept-Y")), skip=["Gone-X"])
    assert result.new == 1 and [row[0] for row in sessions(conn)] == ["Kept-Y"]


def test_the_blacklist_holds_for_the_key_a_session_maps_to(conn):
    result = importer.import_sessions(conn, table(rec(key="Old-Realm")), skip={"Old-"}, aliases={"Old-Realm": "Old-"})
    assert result.new == 0 and sessions(conn) == []


def test_the_blacklist_holds_for_the_old_key_too(conn):
    result = importer.import_sessions(conn, table(rec(key="Catless-Realm")), skip={"Catless-Realm"}, aliases={"Catless-Realm": "Catless-"})
    assert result.new == 0 and sessions(conn) == []


# ---------------------------------------------------------------- the version and the shape of the variable
def test_a_higher_version_is_not_read_and_says_which(conn):
    result = importer.import_sessions(conn, table(rec(), version=importer.SESSIONS_VERSION + 1))
    assert counted(result) == SessionsResult("too_new", detail=str(importer.SESSIONS_VERSION + 1))
    assert sessions(conn) == []


@pytest.mark.parametrize("version", [0, -1, True, "1", 1.5, {}])
def test_a_version_that_is_no_whole_number_of_at_least_1_is_invalid(conn, version):
    assert importer.import_sessions(conn, table(rec(), version=version)).status == "invalid"
    assert sessions(conn) == []


@pytest.mark.parametrize("variable", ["text", 5, True, {"version": 1, "sessions": "x"}, {"version": 1, "sessions": {"a": {}}}, {"version": 1, "sessions": [1]}])
def test_a_variable_that_is_not_the_table_the_addon_writes_is_invalid(conn, variable):
    assert importer.import_sessions(conn, variable).status == "invalid"
    assert sessions(conn) == []


# ---------------------------------------------------------------- what is not a session, and what in a session is unusable
@pytest.mark.parametrize("bad", [
    "text", 5, {}, {"start": 1, "stop": 2}, {"key": "", "start": 1, "stop": 2}, {"key": "  ", "start": 1, "stop": 2}, {"key": 5, "start": 1, "stop": 2},
    {"key": "A-B", "stop": 2}, {"key": "A-B", "start": 1}, {"key": "A-B", "start": True, "stop": 2}, {"key": "A-B", "start": "1", "stop": 2},
    {"key": "A-B", "start": 1.5, "stop": 2}, {"key": "A-B", "start": 5, "stop": 4}, {"key": "A-B", "start": -1, "stop": 2},
    {"key": "A-B", "start": 1, "stop": 1e30}, {"key": "A-B", "start": 1, "stop": 2 ** 70}])
def test_a_record_that_is_no_session_is_skipped_and_counted(conn, bad):
    assert importer.read_session(bad) == (None, 0)
    result = importer.import_sessions(conn, {"version": 1, "sessions": {1: bad, 2: rec()}})
    assert counted(result) == SessionsResult("ok", new=1, skipped=1)
    assert len(sessions(conn)) == 1


@pytest.mark.parametrize("extra, parts", [
    ({"afk": -1}, 1), ({"afk": "x"}, 1), ({"afk": True}, 1), ({"playedTotal": -5}, 1), ({"sampled": 1.5}, 1), ({"sampled": 2 ** 70}, 1),
    ({"playedEstimate": "yes"}, 1), ({"money": "5"}, 1), ({"money": {"start": 1e30}}, 1), ({"money": {"gained": 5}}, 1),
    ({"stats": "x"}, 1), ({"stats": {0: {"stop": 1}}}, 1), ({"stats": {"x": {"stop": 1}}}, 1), ({"stats": {5: "text"}}, 1), ({"stats": {6: {}}}, 1),
])
def test_an_unusable_part_is_stored_as_unknown_and_counted_and_the_rest_is_kept(conn, extra, parts):
    session, found = importer.read_session(rec(**extra))
    assert found == parts
    result = importer.import_sessions(conn, table(rec(**extra)))
    assert counted(result) == SessionsResult("ok", new=1, parts=parts)
    assert sessions(conn) == [("A-B", 1000, 1600) + (None,) * 8]
    assert stats(conn) == []


def test_the_gross_gold_is_kept_only_as_a_pair(conn):
    session, parts = importer.read_session(rec(money={"start": 5, "stop": 8, "gained": 3}))
    assert (session["money_start"], session["money_stop"], session["money_gained"], session["money_spent"]) == (5, 8, None, None) and parts == 1
    session, parts = importer.read_session(rec(money={"gained": 0, "spent": 0}))
    assert (session["money_gained"], session["money_spent"]) == (0, 0) and parts == 0         # a real 0 stays a 0


def test_a_statistic_with_one_known_value_is_kept(conn):
    session, parts = importer.read_session(rec(stats={7: {"start": 1.5, "stop": 2}}))
    assert session["stats"] == [(7, None, 2)] and parts == 1


def test_a_database_error_stores_nothing_of_the_sessions(conn):
    conn.execute("DROP TABLE session_stats")
    result = importer.import_sessions(conn, table(rec(**FULL), rec(start=9, stop=10)))
    assert result.status == "error" and "session_stats" in result.detail
    assert sessions(conn) == []                                           # the row of the first session was rolled back with the rest


# ---------------------------------------------------------------- the move under a merged key (importer.fold_chars) and the deleting of characters
class Fails:
    """The connection, but a statement that contains `needle` fails: everything before it has been done by then (the test asks whether it was undone)."""

    def __init__(self, inner, needle):
        self.inner, self.needle = inner, needle

    def execute(self, sql, params=()):
        if self.needle in sql:
            raise sqlite3.OperationalError("boom")
        return self.inner.execute(sql, params)

    def commit(self):
        self.inner.commit()

    def rollback(self):
        self.inner.rollback()


def twin_scans(conn):
    """One scan under the old key and one under the new key, the same surname: what a merged character looks like."""
    importer.import_data(conn, plain({OLD: scan_d("2026-11-19 10:00:00", "Everbeen"), NEW: scan_d("2026-12-02 10:00:00", "Everbeen")}))


def snapshot(conn):
    return (sessions(conn), stats(conn), ids(conn), conn.execute("SELECT char_key, scanned_at FROM scans ORDER BY scan_id").fetchall())


def test_the_sessions_of_an_old_key_move_with_the_scans_and_keep_their_statistics(conn):
    twin_scans(conn)
    importer.import_sessions(conn, table(rec(key=OLD, **FULL), rec(key=OLD, start=5000, stop=5100), rec(key="Other-One", start=7000, stop=7100)))
    before_ids = ids(conn)
    assert importer.fold_chars(conn, {OLD: NEW}) == (1, 0)                                # the return value still counts the scans only
    assert [row[0] for row in sessions(conn)] == [NEW, NEW, "Other-One"]
    assert [row[0] for row in stats(conn)] == [NEW, NEW] and ids(conn) == before_ids       # the same rows: the statistics hang on them
    assert sessions(conn)[0][1:] == (1000, 1600, 1590, 40, 3800.5, 1, 5000, 7000, 2600, 600)


def test_a_session_written_under_both_keys_keeps_the_state_with_the_later_end(conn):
    twin_scans(conn)
    importer.import_sessions(conn, table(rec(key=OLD, stop=1700, afk=70, stats={107: {"start": 1, "stop": 9}, 60: {"start": 2, "stop": 3}}),
                                         rec(key=NEW, stop=1600, afk=40, stats={328: {"start": 5, "stop": 6}})))
    importer.fold_chars(conn, {OLD: NEW})
    assert sessions(conn) == [(NEW, 1000, 1700, None, 70, None, None, None, None, None, None)]           # the older state is gone, not mixed in
    assert stats(conn) == [(NEW, 1000, 60, 2, 3), (NEW, 1000, 107, 1, 9)]
    assert conn.execute("SELECT COUNT(*) FROM session_stats WHERE session_id NOT IN (SELECT session_id FROM sessions)").fetchone()[0] == 0


@pytest.mark.parametrize("old_stop, new_stop, kept_afk", [(1500, 1600, 40), (1600, 1600, 40)])
def test_a_session_written_under_both_keys_keeps_the_one_of_the_new_key_when_it_is_not_older(conn, old_stop, new_stop, kept_afk):
    twin_scans(conn)
    importer.import_sessions(conn, table(rec(key=OLD, stop=old_stop, afk=99, stats={107: {"start": 1, "stop": 2}}),
                                         rec(key=NEW, stop=new_stop, afk=kept_afk, stats={328: {"start": 5, "stop": 6}})))
    importer.fold_chars(conn, {OLD: NEW})
    assert sessions(conn) == [(NEW, 1000, new_stop, None, kept_afk, None, None, None, None, None, None)]
    assert stats(conn) == [(NEW, 1000, 328, 5, 6)] and stat_rows(conn) == 1               # the statistics of the dropped one are gone with it


def test_a_key_that_has_only_sessions_is_still_folded(conn):
    importer.import_sessions(conn, table(rec(key=OLD)))
    assert importer.folded_keys(conn, {OLD: NEW}) == {OLD: NEW}                           # no scan under it, but a session
    importer.fold_chars(conn, {OLD: NEW})
    assert [row[0] for row in sessions(conn)] == [NEW]
    assert importer.folded_keys(conn, {OLD: NEW}) == {}                                   # and nothing is left to fold


@pytest.mark.parametrize("needle", ["UPDATE OR IGNORE sessions", "UPDATE sessions SET", "DELETE FROM sessions WHERE session_id"])
def test_an_error_while_folding_the_sessions_undoes_all_of_it(conn, needle):
    twin_scans(conn)
    importer.import_sessions(conn, table(rec(key=OLD, stop=1700, stats={107: {"start": 1, "stop": 9}}), rec(key=OLD, start=2000, stop=2100),
                                         rec(key=NEW, stop=1600, stats={328: {"start": 5, "stop": 6}})))
    before = snapshot(conn)
    with pytest.raises(sqlite3.OperationalError, match="boom"):
        importer.fold_chars(Fails(conn, needle), {OLD: NEW})
    assert snapshot(conn) == before                                                      # the scans that moved first are back as well


def test_deleting_a_character_deletes_its_sessions_and_their_statistics(conn):
    twin_scans(conn)
    importer.import_sessions(conn, table(rec(key=OLD, **FULL), rec(key=NEW, start=5000, stop=5100, **FULL), rec(key="Other-One", **FULL)))
    assert importer.delete_chars(conn, [OLD]) == 1                                        # the return value still counts the scans only
    assert [row[0] for row in sessions(conn)] == [NEW, "Other-One"] and {row[0] for row in stats(conn)} == {NEW, "Other-One"}
    assert stat_rows(conn) == 4                                                           # two statistics each, none left hanging of the deleted one
    assert importer.delete_chars(conn, [NEW, "Other-One"]) == 1
    assert sessions(conn) == [] and stat_rows(conn) == 0


def test_sessions_without_scans_are_deleted_with_their_key_and_a_key_nobody_has_changes_nothing(conn):
    importer.import_sessions(conn, table(rec(key="Nobody-Here", **FULL), rec(key="Other-One")))
    before = snapshot(conn)
    assert importer.delete_chars(conn, ["Not-There"]) == 0 and snapshot(conn) == before
    assert importer.delete_chars(conn, ["Nobody-Here"]) == 0
    assert [row[0] for row in sessions(conn)] == ["Other-One"] and stat_rows(conn) == 0


@pytest.mark.parametrize("needle", ["DELETE FROM session_stats", "DELETE FROM sessions WHERE char_key"])
def test_an_error_while_deleting_the_sessions_undoes_all_of_it(conn, needle):
    twin_scans(conn)
    importer.import_sessions(conn, table(rec(key=OLD, **FULL), rec(key=NEW, start=5000, stop=5100, **FULL)))
    before = snapshot(conn)
    with pytest.raises(sqlite3.OperationalError, match="boom"):
        importer.delete_chars(Fails(conn, needle), [OLD, NEW])
    assert snapshot(conn) == before


def test_the_window_action_deletes_the_sessions_too(instance):
    db, _page = make(instance)
    connection = sqlite3.connect(db)
    importer.import_sessions(connection, table(rec(key=A, **FULL), rec(key=B, **FULL)))
    connection.close()
    ok, _out, deleted = actions.delete_chars("_retail_", [A])
    assert ok is True and deleted == [A]
    connection = sqlite3.connect(db)
    try:
        assert [row[0] for row in sessions(connection)] == [B] and {row[0] for row in stats(connection)} == {B}
        held = sorted(db_backup.delete_dir(db).glob("*.pre-delete.bak"))
        assert len(held) == 1                                                             # the copy before deleting holds the sessions of both
        copy = sqlite3.connect(held[0])
        try:
            assert [row[0] for row in sessions(copy)] == [A, B]
        finally:
            copy.close()
    finally:
        connection.close()


# ---------------------------------------------------------------- the version number equals the addon's
def test_the_version_of_the_sessions_variable_is_the_one_the_addon_writes():
    assert int(re.search(r"^local VERSION = (\d+)", ADDON_SESSIONS.read_text(encoding="utf-8"), re.M).group(1)) == importer.SESSIONS_VERSION


# ---------------------------------------------------------------- the whole way: file, parser, database, lines
def session_lua(key="A-B", start=1794501092, stop=1794504692):
    return (f'StatTrackerSessions = {{ ["version"] = 1, ["sessions"] = {{ {{ ["key"] = "{key}", ["start"] = {start}, ["stop"] = {stop}, '
            '["afk"] = 30, ["playedTotal"] = 3800.5, ["playedEstimate"] = true, '
            '["money"] = { ["start"] = 5000, ["stop"] = 7000, ["gained"] = 2600, ["spent"] = 600 }, '
            '["stats"] = { [107] = { ["start"] = 100, ["stop"] = 130 } } } } }')


def file_with(folder, entries, text):
    path = write_file(folder, entries)
    path.write_text(path.read_text(encoding="utf-8") + "\n" + text, encoding="utf-8")
    return path


def stored(folder):
    connection = sqlite3.connect(folder / "wow_stats.db")
    try:
        return sessions(connection), stats(connection)
    finally:
        connection.close()


def test_the_parser_stores_the_scans_and_the_sessions_and_says_so(tmp_path, capsys):
    lua = file_with(tmp_path, {"A-B": [rich("2026-12-01 10:00:00")]}, session_lua())
    run(tmp_path, lua)
    out = capsys.readouterr().out
    assert "Scans:    1 new" in out and "Sessions: 1 new, 0 updated, 0 unchanged" in out
    rows, details = stored(tmp_path)
    assert rows == [("A-B", 1794501092, 1794504692, None, 30, 3800.5, 1, 5000, 7000, 2600, 600)]
    assert details == [("A-B", 1794501092, 107, 100, 130)]
    run(tmp_path, lua)
    assert "Sessions: 0 new, 0 updated, 1 unchanged" in capsys.readouterr().out
    assert stored(tmp_path) == (rows, details)


def test_a_file_without_sessions_says_nothing_about_them(tmp_path, capsys):
    run(tmp_path, write_file(tmp_path, {"A-B": [rich("2026-12-01 10:00:00")]}))
    assert "Sessions" not in capsys.readouterr().out and stored(tmp_path) == ([], [])


def test_the_parser_leaves_out_the_sessions_of_a_deleted_character(tmp_path, capsys):
    run(tmp_path, file_with(tmp_path, {"A-B": [rich("2026-12-01 10:00:00")]}, session_lua()), "--skip", '["A-B"]')
    assert stored(tmp_path) == ([], []) and "Sessions:" not in capsys.readouterr().out


def test_the_parser_files_the_sessions_of_an_old_key_under_the_key_without_a_realm(tmp_path, capsys):
    lua = file_with(tmp_path, {OLD: [rich("2026-11-19 10:00:00")], NEW: [rich("2026-12-02 10:00:00")]}, session_lua(key=OLD))
    run(tmp_path, lua)
    assert [row[0] for row in stored(tmp_path)[0]] == [NEW]
    assert "Sessions: 1 new" in capsys.readouterr().out


def test_sessions_of_a_newer_version_are_reported_and_the_scans_are_still_imported(tmp_path, capsys):
    lua = file_with(tmp_path, {"A-B": [rich("2026-12-01 10:00:00")]}, session_lua().replace('["version"] = 1', '["version"] = 2'))
    run(tmp_path, lua)
    out = capsys.readouterr().out
    assert "Scans:    1 new" in out and "sessions in the file have version 2" in out
    connection = sqlite3.connect(tmp_path / "wow_stats.db")
    assert connection.execute("SELECT COUNT(*) FROM scans").fetchone()[0] == 1
    connection.close()
    assert stored(tmp_path) == ([], [])


def test_unusable_records_are_a_warning_and_never_stop_the_scans(tmp_path, capsys):
    text = session_lua().replace('{ { ["key"]', '{ { ["start"] = 5 }, { ["key"]', 1)
    run(tmp_path, file_with(tmp_path, {"A-B": [rich("2026-12-01 10:00:00")]}, text))
    out = capsys.readouterr().out
    assert "Sessions: 1 new" in out and "WARNING: sessions: 1 entries of the file are no session" in out
    assert len(stored(tmp_path)[0]) == 1


def test_a_sessions_table_of_the_wrong_shape_is_a_warning_and_the_scans_are_imported(tmp_path, capsys):
    run(tmp_path, file_with(tmp_path, {"A-B": [rich("2026-12-01 10:00:00")]}, 'StatTrackerSessions = "broken"'))
    out = capsys.readouterr().out
    assert "Scans:    1 new" in out and "do not have the expected form" in out
    assert stored(tmp_path) == ([], [])


def test_the_parser_reports_a_failed_store_and_keeps_the_scans(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(importer, "_store_session", lambda *args: (_ for _ in ()).throw(sqlite3.OperationalError("disk full")))
    run(tmp_path, file_with(tmp_path, {"A-B": [rich("2026-12-01 10:00:00")]}, session_lua()))
    out = capsys.readouterr().out
    assert "Scans:    1 new" in out and "could not be stored (disk full)" in out
    connection = sqlite3.connect(tmp_path / "wow_stats.db")
    assert connection.execute("SELECT COUNT(*) FROM scans").fetchone()[0] == 1
    connection.close()
    assert stored(tmp_path) == ([], [])


# ---------------------------------------------------------------- sessions that may be missing
# The addon keeps only a limited number of the latest sessions of the whole account, the oldest dropped first. A file whose earliest session starts after the end of
# the newest one the database already has no longer reaches back to it: sessions in between may be gone (or the file is a new one).
DAY = 86400
START = 1794501092


def result_of(previous, oldest, status="ok"):
    return SessionsResult(status, previous_stop=previous, oldest_start=oldest)


def test_the_result_knows_the_end_stored_before_and_the_earliest_start_of_the_file(conn):
    first = importer.import_sessions(conn, table(rec(start=5000, stop=6000), rec(key="C-D", start=3000, stop=3500)))
    assert (first.previous_stop, first.oldest_start) == (None, 3000)
    second = importer.import_sessions(conn, table(rec(start=9000, stop=9900), rec(key="C-D", start=8000, stop=8100)))
    assert (second.previous_stop, second.oldest_start) == (6000, 8000)       # the newest end the database had before this file, not counting the file


def test_records_that_do_not_count_do_not_set_the_earliest_start(conn):
    bad = {"key": "A-B", "start": 5}                                         # no stop: no session
    result = importer.import_sessions(conn, table(rec(key="Gone-X", start=1, stop=2), bad, rec(start=7000, stop=7100)), skip=["Gone-X"])
    assert result.oldest_start == 7000
    assert importer.import_sessions(conn, table(), skip=[]).oldest_start is None
    assert importer.import_sessions(conn, table(bad)).oldest_start is None


def test_the_earliest_start_counts_a_record_under_an_old_key_like_any_other(conn):
    result = importer.import_sessions(conn, table(rec(key="Old-Realm", start=4000, stop=4100), rec(start=6000, stop=6100)), aliases={"Old-Realm": "Old-"})
    assert result.oldest_start == 4000 and [row[0] for row in sessions(conn)] == ["A-B", "Old-"]


@pytest.mark.parametrize("previous, oldest, expected", [
    (1000, 1000 + 2 * DAY, (2, 1000, 1000 + 2 * DAY)),                       # two whole days: from there on
    (1000, 1000 + 2 * DAY - 1, None),                                         # a second short of it
    (1000, 1000 + 3 * DAY + 5 * 3600, (3, 1000, 1000 + 3 * DAY + 5 * 3600)),   # whole days
    (1000, 1000 + 40 * DAY, (40, 1000, 1000 + 40 * DAY)),
    (1000, 1001, None),                                                       # a short gap says nothing
    (1000, 1000, None),                                                       # the file reaches back to the end of the last stored session
    (1000, 500, None),                                                        # and beyond it
    (None, 5000, None),                                                       # nothing stored yet: nothing to compare with
    (1000, None, None),                                                       # no usable record in the file
    (None, None, None),
])
def test_session_gap_says_so_from_two_whole_days_after_the_last_stored_end(previous, oldest, expected):
    assert importer.session_gap(result_of(previous, oldest)) == expected


@pytest.mark.parametrize("status", ["absent", "too_new", "invalid", "error"])
def test_a_file_that_was_not_imported_has_no_gap(status):
    assert importer.session_gap(result_of(1000, 1000 + 9 * DAY, status)) is None


def test_a_file_that_starts_long_after_the_last_stored_session_may_miss_sessions(conn):
    importer.import_sessions(conn, table(rec(start=1000, stop=2000)))
    later = importer.import_sessions(conn, table(rec(start=2000 + 5 * DAY + 100, stop=2000 + 5 * DAY + 500)))
    assert importer.session_gap(later) == (5, 2000, 2000 + 5 * DAY + 100)


def test_a_file_that_reaches_back_proves_nothing_is_missing(conn):
    importer.import_sessions(conn, table(rec(start=1000, stop=2000)))
    again = importer.import_sessions(conn, table(rec(start=1000, stop=2500), rec(start=2000 + 9 * DAY, stop=2000 + 9 * DAY + 60)))
    assert importer.session_gap(again) is None                                # the session that grew is in the file: reaches back


def test_a_first_import_has_nothing_to_compare_with(conn):
    assert importer.session_gap(importer.import_sessions(conn, table(rec(start=1000, stop=2000), rec(start=1000 + 9 * DAY, stop=1000 + 9 * DAY + 5)))) is None


def test_a_record_of_a_deleted_character_does_not_make_the_file_reach_back(conn):
    importer.import_sessions(conn, table(rec(start=1000, stop=2000)))
    later = importer.import_sessions(conn, table(rec(key="Gone-X", start=1500, stop=1600), rec(start=2000 + 5 * DAY, stop=2000 + 5 * DAY + 9)), skip=["Gone-X"])
    assert importer.session_gap(later) == (5, 2000, 2000 + 5 * DAY)


def test_the_gap_is_looked_for_in_the_whole_account_not_per_character(conn):
    importer.import_sessions(conn, table(rec(key="A-B", start=1000, stop=2000), rec(key="C-D", start=100, stop=200)))
    later = importer.import_sessions(conn, table(rec(key="C-D", start=2000 + 4 * DAY, stop=2000 + 4 * DAY + 9)))      # A-B's last session is not in the file at all
    assert importer.session_gap(later) == (4, 2000, 2000 + 4 * DAY)


def test_a_failed_store_has_no_gap(conn, monkeypatch):
    importer.import_sessions(conn, table(rec(start=1000, stop=2000)))
    monkeypatch.setattr(importer, "_store_session", lambda *args: (_ for _ in ()).throw(sqlite3.OperationalError("disk full")))
    assert importer.session_gap(importer.import_sessions(conn, table(rec(start=2000 + 9 * DAY, stop=2000 + 9 * DAY + 5)))) is None


# ---------------------------------------------------------------- the note in the log
def sessions_lua(*spans, key="A-B"):
    records = ", ".join(f'{{ ["key"] = "{key}", ["start"] = {start}, ["stop"] = {stop} }}' for start, stop in spans)
    return f'StatTrackerSessions = {{ ["version"] = 1, ["sessions"] = {{ {records} }} }}'


def at_text(epoch):
    return datetime.fromtimestamp(epoch).strftime(importer.SCAN_TIME_FORMAT)


SCANS = {"A-B": [rich("2026-12-01 10:00:00")]}


def test_the_parser_says_sessions_may_be_missing_and_names_both_times(tmp_path, capsys):
    run(tmp_path, file_with(tmp_path, SCANS, sessions_lua((START, START + 3600))))
    assert "may be missing" not in capsys.readouterr().out                    # the first import has nothing to compare with
    later = START + 3600 + 5 * DAY
    run(tmp_path, file_with(tmp_path, SCANS, sessions_lua((later, later + 60))))
    out = capsys.readouterr().out
    assert (f"5 days lie between the end of the last stored session ({at_text(START + 3600)}) "
            f"and the start of the oldest session in the file ({at_text(later)})") in out
    assert "Sessions: 1 new" in out and len(stored(tmp_path)[0]) == 2          # the sessions are stored all the same


def test_the_parser_says_nothing_when_the_file_reaches_back_or_the_gap_is_short(tmp_path, capsys):
    run(tmp_path, file_with(tmp_path, SCANS, sessions_lua((START, START + 3600))))
    capsys.readouterr()
    run(tmp_path, file_with(tmp_path, SCANS, sessions_lua((START, START + 3700), (START + 3600 + 9 * DAY, START + 3600 + 9 * DAY + 5))))
    assert "may be missing" not in capsys.readouterr().out                    # the first session is in the file, it only grew
    run(tmp_path, file_with(tmp_path, SCANS, sessions_lua((START + 3600 + 9 * DAY + 100, START + 3600 + 9 * DAY + 200))))
    assert "may be missing" not in capsys.readouterr().out                    # a few minutes after the last one


def test_a_time_no_calendar_has_is_no_reason_to_stop_the_import(tmp_path, capsys):
    run(tmp_path, file_with(tmp_path, SCANS, sessions_lua((START, START + 3600))))
    capsys.readouterr()
    huge = 2 ** 62
    run(tmp_path, file_with(tmp_path, SCANS, sessions_lua((huge, huge + 5))))
    out = capsys.readouterr().out
    assert "Sessions: 1 new" in out and "may be missing" not in out and len(stored(tmp_path)[0]) == 2


def test_the_note_exists_in_both_languages_with_the_same_places():
    for lang, word in (("en", "may be missing"), ("de", "können fehlen")):
        text = i18n.raw("parse_note_sessions_gap", lang)
        assert word in text and "200" not in text                 # the limit depends on the addon version: no number
        shown = text.format(days=7, stop="@@stop@@", start="@@start@@")
        assert shown.count("@@stop@@") == 1 and shown.count("@@start@@") == 1 and " 7 " in shown


# ---------------------------------------------------------------- which characters got a new or a changed session (their history pages are written again)
def test_touched_names_the_characters_with_a_new_session(conn):
    result = importer.import_sessions(conn, table(rec(key="A-B", start=1000, stop=2000), rec(key="C-D", start=3000, stop=4000), rec(key="A-B", start=5000, stop=6000)))
    assert result.touched == ("A-B", "C-D")                                   # each once, in the order they came


def test_touched_names_a_session_that_grew_and_leaves_out_an_unchanged_one(conn):
    importer.import_sessions(conn, table(rec(key="A-B", start=1000, stop=2000), rec(key="C-D", start=3000, stop=4000)))
    again = importer.import_sessions(conn, table(rec(key="A-B", start=1000, stop=2500), rec(key="C-D", start=3000, stop=4000)))
    assert again.touched == ("A-B",)
    assert importer.import_sessions(conn, table(rec(key="A-B", start=1000, stop=2500), rec(key="C-D", start=3000, stop=4000))).touched == ()


def test_touched_uses_the_key_the_session_is_stored_under_and_leaves_out_deleted_characters(conn):
    result = importer.import_sessions(conn, table(rec(key="Old-Realm", start=1000, stop=2000), rec(key="Gone-X", start=3000, stop=4000)),
                                      skip=["Gone-X"], aliases={"Old-Realm": "Old-"})
    assert result.touched == ("Old-",)


@pytest.mark.parametrize("variable", [None, {"version": 9}, "broken", table({"key": "A-B"})])
def test_nothing_is_touched_when_nothing_was_stored(conn, variable):
    assert importer.import_sessions(conn, variable).touched == ()


# ---------------------------------------------------------------- the zones of a session and what was gathered there (schema 6)
ZONES = {"m1432": {"time": 600, "afk": 30, "gather": {"herb": {"nodes": 2, "items": {2449: 3, 765: 1}}, "mine": {"nodes": 1, "items": {2770: 4}}}},
         "taxi": {"time": 120}}
NAMES = {"zoneNames": {"m1432": "Loch Modan", "taxi": "Travel"}, "itemNames": {2449: "Earthroot", 765: "Silverleaf", 2770: "Copper Ore"}}


UNKNOWN = (None, None, None, None)                  # combat, dead, rested, group of a zone the addon did not count them for


def zones(conn):
    """Every row of the three tables of the zones, with the character; rows that hang on no session show with None."""
    out = []
    for table, order in (("session_zones", "zone"), ("session_gather", "zone, kind"), ("session_gather_items", "zone, kind, item_id")):
        cursor = conn.execute(f"SELECT s.char_key, z.* FROM {table} z LEFT JOIN sessions s USING (session_id) ORDER BY s.char_key, {order}")
        end = 9 if table == "session_zones" else None          # of a zone only the times; what was counted there has its own tests
        out.append([(row[0], *row[2:end]) for row in cursor.fetchall()])
    return out


def names(conn):
    return (conn.execute("SELECT zone, name FROM zone_defs ORDER BY zone").fetchall(),
            conn.execute("SELECT item_id, name FROM gather_item_defs ORDER BY item_id").fetchall())


def test_the_zones_and_what_was_gathered_are_stored_with_their_names(conn):
    assert counted(importer.import_sessions(conn, table(rec(zones=ZONES), **NAMES))) == SessionsResult("ok", new=1)
    times, gather, items = zones(conn)
    assert times == [("A-B", "m1432", 600, 30, *UNKNOWN), ("A-B", "taxi", 120, None, *UNKNOWN)]   # what is not known stays unknown
    assert gather == [("A-B", "m1432", "herb", 2), ("A-B", "m1432", "mine", 1)]
    assert items == [("A-B", "m1432", "herb", 765, 1), ("A-B", "m1432", "herb", 2449, 3), ("A-B", "m1432", "mine", 2770, 4)]
    assert names(conn) == ([("m1432", "Loch Modan"), ("taxi", "Travel")], [(765, "Silverleaf"), (2449, "Earthroot"), (2770, "Copper Ore")])


def test_the_same_zones_again_change_nothing(conn):
    variable = table(rec(zones=ZONES), **NAMES)
    importer.import_sessions(conn, variable)
    before = (zones(conn), ids(conn))
    result = importer.import_sessions(conn, variable)
    assert counted(result) == SessionsResult("ok", unchanged=1) and result.touched == ()
    assert (zones(conn), ids(conn)) == before


def test_a_session_stored_without_zones_gets_them_from_the_next_import(conn):
    importer.import_sessions(conn, table(rec(**FULL)))
    (first,) = ids(conn)
    result = importer.import_sessions(conn, table(rec(zones=ZONES, **FULL), **NAMES))        # the same end: only the zones are new
    assert counted(result) == SessionsResult("ok", updated=1) and ids(conn) == [first]
    assert [row[1] for row in zones(conn)[0]] == ["m1432", "taxi"] and stat_rows(conn) == 2


@pytest.mark.parametrize("change", [
    lambda z: z["taxi"].update(time=121), lambda z: z["m1432"].update(afk=31), lambda z: z["m1432"]["gather"]["herb"].update(nodes=3),
    lambda z: z["m1432"]["gather"]["mine"]["items"].update({2770: 5})])
def test_a_change_in_any_of_the_three_tables_replaces_them(conn, change):
    importer.import_sessions(conn, table(rec(zones=ZONES)))
    other = copy.deepcopy(ZONES)
    change(other)
    assert importer.import_sessions(conn, table(rec(zones=other))).updated == 1
    wanted = importer.read_session(rec(zones=other))[0]
    assert zones(conn) == [[("A-B", *row[:7 if name == "zones" else None]) for row in wanted[name]] for name in ("zones", "gather", "gather_items")]


def test_an_older_state_does_not_replace_the_zones(conn):
    importer.import_sessions(conn, table(rec(stop=1700, zones=ZONES)))
    before = zones(conn)
    assert importer.import_sessions(conn, table(rec(stop=1650, zones={"m1": {"time": 1}}))).unchanged == 1
    assert zones(conn) == before


@pytest.mark.parametrize("bad, parts", [
    ("x", 1), ({"m1": "x"}, 1), ({"m1": {}}, 1), ({"m1": {"time": -1}}, 1), ({"m1": {"time": "5"}}, 1), ({"": {"time": 5}}, 1), ({5: {"time": 5}}, 1)])
def test_an_unusable_zone_is_left_out_and_counted(conn, bad, parts):
    result = importer.import_sessions(conn, table(rec(zones=bad)))
    assert counted(result) == SessionsResult("ok", new=1, parts=parts) and zones(conn) == [[], [], []]


@pytest.mark.parametrize("gather, kept_gather, kept_items, parts", [
    ("x", 0, 0, 1), ({"herb": "x"}, 0, 0, 1), ({"herb": {"items": {}}}, 0, 0, 1), ({"herb": {"nodes": 1}}, 0, 0, 1), ({5: {"nodes": 1, "items": {}}}, 0, 0, 1),
    ({"herb": {"nodes": 1, "items": {0: 1, "a": 1, True: 1, 7: -1, 8: "2", 9: 2}}}, 1, 1, 5), ({"herb": {"nodes": 0, "items": {}}}, 1, 0, 0)])
def test_an_unusable_part_of_the_gathering_is_left_out_and_the_time_is_kept(conn, gather, kept_gather, kept_items, parts):
    result = importer.import_sessions(conn, table(rec(zones={"m1": {"time": 5, "gather": gather}})))
    assert result.status == "ok" and result.parts == parts
    times, kinds, items = zones(conn)
    assert times == [("A-B", "m1", 5, None, *UNKNOWN)] and len(kinds) == kept_gather and len(items) == kept_items


def test_an_unusable_afk_time_is_unknown_and_counted(conn):
    result = importer.import_sessions(conn, table(rec(zones={"m1": {"time": 5, "afk": -2}})))
    assert result.parts == 1 and zones(conn)[0] == [("A-B", "m1", 5, None, *UNKNOWN)]


def test_the_times_of_a_zone_are_stored_each_in_its_column(conn):
    entry = {"time": 600, "afk": 1, "combat": 2, "dead": 3, "rested": 0, "group": 5}
    assert importer.import_sessions(conn, table(rec(zones={"m1": entry}))).parts == 0
    assert conn.execute("SELECT seconds, afk_seconds, combat_seconds, dead_seconds, rested_seconds, group_seconds "
                        "FROM session_zones").fetchall() == [(600, 1, 2, 3, 0, 5)]


@pytest.mark.parametrize("field", ["combat", "dead", "rested", "group"])
def test_an_unusable_time_of_a_zone_is_unknown_and_counted(conn, field):
    result = importer.import_sessions(conn, table(rec(zones={"m1": {"time": 5, field: -2}})))
    assert result.parts == 1 and zones(conn)[0] == [("A-B", "m1", 5, None, *UNKNOWN)]


def test_a_stored_session_gets_the_new_times_from_the_next_import(conn):
    importer.import_sessions(conn, table(rec(zones={"m1": {"time": 5}})))
    assert importer.import_sessions(conn, table(rec(zones={"m1": {"time": 5, "combat": 4}}))).updated == 1
    assert zones(conn)[0] == [("A-B", "m1", 5, None, 4, None, None, None)]


def test_a_new_name_replaces_the_old_one_and_unusable_names_are_counted(conn):
    importer.import_sessions(conn, table(rec(), zoneNames={"m1": "Old"}, itemNames={5: "Thing"}))
    result = importer.import_sessions(conn, table(rec(), zoneNames={"m1": "New", "m2": "", 3: "x"}, itemNames="x"))
    assert result.parts == 3 and names(conn) == ([("m1", "New")], [(5, "Thing")])


def test_the_zones_move_with_a_merged_key_and_the_later_end_wins(conn):
    twin_scans(conn)
    importer.import_sessions(conn, table(rec(key=OLD, stop=1700, zones=ZONES), rec(key=NEW, stop=1600, zones={"m1": {"time": 1}}),
                                         rec(key=OLD, start=5000, stop=5100, zones={"m2": {"time": 2}})))
    importer.fold_chars(conn, {OLD: NEW})
    times, gather, items = zones(conn)
    assert sorted(row[:2] for row in times) == [(NEW, "m1432"), (NEW, "m2"), (NEW, "taxi")]                # m1 went with the older state
    assert {row[0] for row in gather + items} == {NEW} and len(gather) == 2 and len(items) == 3


def test_the_zones_of_the_new_key_stay_when_it_is_not_older(conn):
    twin_scans(conn)
    importer.import_sessions(conn, table(rec(key=OLD, stop=1600, zones=ZONES), rec(key=NEW, stop=1600, zones={"m1": {"time": 1}})))
    importer.fold_chars(conn, {OLD: NEW})
    assert zones(conn) == [[(NEW, "m1", 1, None, *UNKNOWN)], [], []]                                    # the dropped one leaves no row behind


def test_deleting_a_character_leaves_no_row_of_its_zones(conn):
    importer.import_sessions(conn, table(rec(key="A-A", zones=ZONES), rec(key="B-B", zones=ZONES), **NAMES))
    importer.delete_chars(conn, ["A-A"])
    assert {row[0] for part in zones(conn) for row in part} == {"B-B"}
    assert len(zones(conn)[2]) == 3 and names(conn)[0]                                        # names belong to no character: they stay


@pytest.mark.parametrize("needle", ["INSERT INTO session_gather_items", "INSERT INTO zone_defs"])
def test_an_error_while_storing_the_zones_stores_nothing_of_the_sessions(conn, needle):
    class Broken(Fails):
        def executemany(self, sql, rows):
            if self.needle in sql:
                raise sqlite3.OperationalError("boom")
            return self.inner.executemany(sql, rows)

    result = importer.import_sessions(Broken(conn, needle), table(rec(zones=ZONES), **NAMES))
    assert result.status == "error" and sessions(conn) == [] and zones(conn) == [[], [], []] and names(conn) == ([], [])


# ---------------------------------------------------------------- the map data (schema 7)
def a_map(**more):
    return {"name": "Kalimdor", "width": 512, "height": 256, "tileWidth": 256, "tileHeight": 256, "tiles": {1: 11, 2: 12}, **more}


def a_place(**more):
    return {"map": 1414, "rect": {1: 0.1, 2: 0.2, 3: 0.3, 4: 0.4}, **more}


def maps(conn):
    return (conn.execute("SELECT * FROM map_defs ORDER BY map_id").fetchall(), conn.execute("SELECT * FROM zone_places ORDER BY zone").fetchall())


def test_the_map_data_is_stored_once_and_the_newest_wins(conn):
    variable = table(rec(), maps={1414: a_map()}, zonePlaces={"m1": a_place()})
    assert counted(importer.import_sessions(conn, variable)) == SessionsResult("ok", new=1)
    assert maps(conn) == ([(1414, "Kalimdor", 512, 256, 256, 256, "[11, 12]")], [("m1", 1414, 0.1, 0.2, 0.3, 0.4)])
    importer.import_sessions(conn, table(rec(), maps={1414: a_map(tiles={1: 21, 2: 22})}, zonePlaces={"m1": a_place(map=5)}))
    assert maps(conn)[0][0][6] == "[21, 22]" and maps(conn)[1][0][1] == 5


@pytest.mark.parametrize("bad", ["x", a_map(width=0), a_map(width=9000), a_map(tileWidth=2000), a_map(height=None), a_map(tiles={1: 11}),
                                 a_map(tiles={1: 11, 2: 0}), a_map(tiles="x"), a_map(tiles={1: 11, "a": 12})])
def test_an_unusable_map_is_left_out_and_counted(conn, bad):
    result = importer.import_sessions(conn, table(rec(), maps={1414: bad}))
    assert result.status == "ok" and result.parts == 1 and maps(conn) == ([], [])


@pytest.mark.parametrize("bad", ["x", a_place(map=0), a_place(rect="x"), a_place(rect={1: 0, 2: 1, 3: 0}), a_place(rect={1: 0.2, 2: 0.1, 3: 0, 4: 1}),
                                 a_place(rect={1: 0, 2: 1, 3: 1, 4: 1}), a_place(rect={1: 0, 2: 9, 3: 0, 4: 1}), a_place(rect={1: "0", 2: 1, 3: 0, 4: 1})])
def test_an_unusable_place_is_left_out_and_counted(conn, bad):
    result = importer.import_sessions(conn, table(rec(), zonePlaces={"m1": bad}))
    assert result.status == "ok" and result.parts == 1 and maps(conn) == ([], [])


def test_the_totals_the_addon_keeps_of_dropped_sessions_are_not_imported(conn):
    variable = table(rec(), totals={"A-B": {"since": 1, "zones": {"m1440": {"time": 500, "afk": 0}}}})
    result = importer.import_sessions(conn, variable)
    assert (result.status, result.new, result.parts) == ("ok", 1, 0)
    assert conn.execute("SELECT COUNT(*) FROM session_zones").fetchone() == (0,)


XP = {"gained": 900, "levels": 0.85, "startLevel": 10, "stopLevel": 11}
ZONE_FULL = {"time": 600, "afk": 30, "xp": 900, "levels": 0.85, "gained": 120, "spent": 0, "deaths": 1, "quests": 2, "kills": 7, "blows": 3,
             "levelMin": 10, "levelMax": 11}
ZONE_ROW = "SELECT xp, levels, gained, spent, deaths, quests, kills, blows, level_min, level_max FROM session_zones ORDER BY zone"


def experience(conn):
    return conn.execute("SELECT xp_gained, xp_levels, level_start, level_stop FROM sessions").fetchall()


def test_experience_and_the_counts_of_a_zone_are_stored(conn):
    importer.import_sessions(conn, table(rec(xp=XP, zones={"m1": ZONE_FULL, "m2": {"time": 5}})))
    assert experience(conn) == [(900, 0.85, 10, 11)]
    assert conn.execute(ZONE_ROW).fetchall() == [(900, 0.85, 120, 0, 1, 2, 7, 3, 10, 11), (None,) * 10]


def test_a_session_stored_without_them_gets_them_from_the_same_file(conn):
    importer.import_sessions(conn, table(rec(zones={"m1": {"time": 600, "afk": 30}})))
    result = importer.import_sessions(conn, table(rec(xp=XP, zones={"m1": ZONE_FULL})))
    assert result.updated == 1 and experience(conn) == [(900, 0.85, 10, 11)]
    assert importer.import_sessions(conn, table(rec(xp=XP, zones={"m1": ZONE_FULL}))).unchanged == 1


@pytest.mark.parametrize("bad", [-1, "7", float("inf"), True])
def test_an_unusable_count_is_unknown_and_counted(conn, bad):
    result = importer.import_sessions(conn, table(rec(xp={"gained": bad}, zones={"m1": {"time": 5, "kills": bad}})))
    assert result.parts == 2 and experience(conn) == [(None,) * 4]
    assert conn.execute("SELECT kills FROM session_zones").fetchall() == [(None,)]


def test_the_warband_bank_is_stored_and_filled_in_later(conn):
    warband = "SELECT warband FROM sessions"
    importer.import_sessions(conn, table(rec()))
    assert conn.execute(warband).fetchall() == [(None,)]              # not said is unknown, not 0
    result = importer.import_sessions(conn, table(rec(warband=10000)))
    assert result.updated == 1 and conn.execute(warband).fetchall() == [(10000,)]
    assert importer.import_sessions(conn, table(rec(warband=10000))).unchanged == 1


def test_the_progress_in_the_level_is_stored(conn):
    importer.import_sessions(conn, table(rec(xp={**XP, "progress": 0.25})))
    assert conn.execute("SELECT level_progress FROM sessions").fetchall() == [(0.25,)]
    importer.import_sessions(conn, table(rec("C-D", xp=XP)))
    assert conn.execute("SELECT level_progress FROM sessions WHERE char_key = 'C-D'").fetchall() == [(None,)]
