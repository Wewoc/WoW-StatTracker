#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
# stat_parser.py
# StatTracker parser: the command line and the order of the steps (main).
#
# Reads WTF/Account/<ACCOUNT>/SavedVariables/StatTracker.lua (lua_reader), stores every scan in a SQLite database
# with history (db_schema opens it and takes the copy first, importer stores the scans) and builds a self-contained
# stats page from it (page_payload makes the data, outputs writes the page; data embedded, no web server needed).
# With --history-dir it also keeps the history pages of the characters up to date (outputs.update_history_pages,
# written by stat_history) and links them from the page; with --icons-dir as well, those pages show the item icons
# that folder holds, and with --game-dir and --product the import first reads the icons of the stored equipment that
# the folder lacks from the game files (outputs.update_icons, read by wow_icons); the characters whose icons are
# new get their page written.
#
# --top5 gives the tiles of the Top 5 block (a JSON list, config.top5; the window hands over its settings); without it the page has no tiles.
# --hide gives the rules of this game version that keep characters off the stats page (a JSON list, config.char_rules[variant]; rules/char_rules.py);
# without it nobody is kept off. The database is not changed by either.
# --skip gives the characters the import does not store (a JSON list of keys, config.char_blacklist of the game version: characters deleted on purpose);
# their scans in the file are checked but not stored, and a line names them.
# A client that names no realm (WoW Forever) writes "Name-" where it wrote "Name-Realm": main files the old scans under the new key first (importer.key_aliases,
# a copy of the database in backups/merge/, importer.fold_chars) when both keys carry the same surname; the file's old entries are mapped the same way.
# The play sessions of the addon variable StatTrackerSessions (if the file has it) are stored after the scans (importer.import_sessions, the same key mapping and
# the same blacklist); they are an extra: a problem with them is a warning line, never a reason to stop.
#
# Usage:
#     python stat_parser.py --input PATH\StatTracker.lua [--db FILE] [--output FILE] [--history-dir DIR]
#                           [--icons-dir DIR [--game-dir WOW_FOLDER --product wow]] [--top5 JSON] [--hide JSON] [--skip JSON]
# No external dependencies.

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

from core import config, paths
from core.i18n import t
from pages import outputs
from store import db_backup
from store import db_schema
from store import importer
from store import lua_reader

DEFAULT_WTF = Path(r"C:\Program Files (x86)\World of Warcraft\_retail_\WTF\Account")


# ---------------------------------------------------------------------- Main
def find_input(arg):
    if arg:
        p = Path(arg)
        if not p.is_file():
            sys.exit(t("parse_err_file_missing", path=p))
        return p
    found = sorted(DEFAULT_WTF.glob("*/SavedVariables/StatTracker.lua")) if DEFAULT_WTF.exists() else []
    if len(found) == 1:
        return found[0]
    if not found:
        sys.exit(t("parse_err_default_path"))
    sys.exit(t("parse_err_multi_accounts", paths="\n  ".join(map(str, found))))


def read_goals(text):
    """The personal goals from the JSON text of --goals; none for no or no usable text."""
    try:
        return config.clean_goals(json.loads(text)) if text else []
    except ValueError:
        return []


def read_tiles(text):
    """(the tiles of the Top 5 block from the JSON text of --top5, lines to print): none and no line without the argument; a text that is no
    JSON gives no tiles and a warning (the tiles are an extra: they never stop an import)."""
    if not text:
        return None, []
    try:
        return config.clean_top5(json.loads(text)), []
    except ValueError as exc:
        return None, [t("parse_warn_top5", error=exc)]


def read_rules(text):
    """(the rules that keep characters off the stats page from the JSON text of --hide, lines to print): none and no line without the argument; a text
    that is no JSON gives no rules and a warning (like the tiles, they never stop an import)."""
    if not text:
        return None, []
    try:
        return config.clean_rule_list(json.loads(text)), []
    except ValueError as exc:
        return None, [t("parse_warn_char_rules", error=exc)]


def read_skip(text):
    """(the keys of the characters the import leaves out, from the JSON text of --skip, lines to print): none and no line without the argument; a text
    that is no JSON gives none and a warning. (A blacklist that cannot be read must not stop an import; the characters are stored then, and the line says so.)"""
    if not text:
        return [], []
    try:
        return config.clean_key_list(json.loads(text)), []
    except ValueError as exc:
        return [], [t("parse_warn_skip", error=exc)]


def session_lines(result):
    """The lines about the play sessions of the file (importer.SessionsResult): a count line, a warning for what was unusable or not read; none when the
    file has no sessions variable or nothing came of it. The sessions are an extra, so every problem here is a warning and never stops the import."""
    if result.status == "too_new":
        return [t("parse_warn_sessions_too_new", found=result.detail, known=importer.SESSIONS_VERSION)]
    if result.status == "invalid":
        return [t("parse_warn_sessions_invalid")]
    if result.status == "error":
        return [t("parse_warn_sessions_failed", error=result.detail)]
    lines = []
    if result.status == "ok":
        if result.new + result.updated + result.unchanged:
            lines.append(t("parse_out_sessions", new=result.new, updated=result.updated, unchanged=result.unchanged))
        if result.skipped or result.parts:
            lines.append(t("parse_warn_sessions_skipped", records=result.skipped, parts=result.parts))
        gap = importer.session_gap(result)
        if gap:
            try:        # the times are whole numbers up to what SQLite holds: one that no calendar has is no reason to stop (no note then)
                stop, start = (datetime.fromtimestamp(at).strftime(importer.SCAN_TIME_FORMAT) for at in gap[1:])
            except (OverflowError, OSError, ValueError):
                stop = None
            if stop:
                lines.append(t("parse_note_sessions_gap", days=gap[0], stop=stop, start=start))
    return lines


def moves_lines(result):
    """The lines about the movement for the output of the import (none when the file has no movement or nothing to say)."""
    if result.status == "too_new":
        return [t("parse_warn_moves_too_new", found=result.detail, known=importer.MOVES_VERSION)]
    if result.status == "invalid":
        return [t("parse_warn_moves_invalid")]
    if result.status == "error":
        return [t("parse_warn_moves_failed", error=result.detail)]
    lines = []
    if result.status == "ok":
        if result.new or result.updated or result.unchanged:
            lines.append(t("parse_out_moves", new=result.new, updated=result.updated, unchanged=result.unchanged))
        if result.skipped:
            lines.append(t("parse_warn_moves_skipped", count=result.skipped))
        if result.unknown:
            lines.append(t("parse_note_moves_no_scan", keys=", ".join(result.unknown)))
    return lines


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--input", help="path to StatTracker.lua (SavedVariables)")
    ap.add_argument("--db", default=str(paths.data_dir() / "wow_stats.db"))
    ap.add_argument("--output", default=str(paths.data_dir() / "stats.html"))
    ap.add_argument("--history-dir", help="folder for the history pages of the characters (no pages if not given)")
    ap.add_argument("--icons-dir", help="folder with the item icons the history pages show (no icons if not given; "
                                        "only used together with --history-dir)")
    ap.add_argument("--game-dir", help="the WoW folder (with .build.info): with --product, --icons-dir and --history-dir "
                                       "the import also reads the item icons it lacks from the game files")
    ap.add_argument("--product", help="the product of the game version in .build.info, e.g. wow (see --game-dir)")
    ap.add_argument("--top5", help="the tiles of the Top 5 block as a JSON list (config.top5; no tiles if not given)")
    ap.add_argument("--hide", help="the rules that keep characters off the stats page as a JSON list (config.char_rules of the game version; nobody is kept off if not given)")
    ap.add_argument("--skip", help="the characters the import leaves out (deleted on purpose) as a JSON list of keys (config.char_blacklist of the game version; none if not given)")
    ap.add_argument("--goals", help="the personal goals of the game version as a JSON list (config.goals; no goals if not given)")
    ap.add_argument("--variant", help="the folder name of the game version, e.g. _forever_ (level goals are calculated by its experience)")
    a = ap.parse_args(argv)

    tiles, tile_lines = read_tiles(a.top5)
    rules, rule_lines = read_rules(a.hide)
    skip, skip_lines = read_skip(a.skip)
    src = find_input(a.input)
    try:
        parsed = lua_reader.LuaReader(src.read_text(encoding="utf-8")).parse_file()
    except lua_reader.LuaError as e:
        sys.exit(t("parse_err_read", path=src, error=e))
    if "StatTrackerDB" not in parsed:
        sys.exit(t("parse_err_no_db_var"))
    importer.check_data_version(parsed["StatTrackerDB"], src)

    conn = db_schema.init_db(a.db)
    try:
        # A client without a realm name writes "Name-" where it wrote "Name-Realm": the old scans in the database are filed under the new key first
        # (after a copy; a copy that fails stops everything), and the same mapping applies to what the file brings
        aliases = importer.key_aliases(conn, parsed["StatTrackerDB"], skip)
        folds = importer.folded_keys(conn, aliases)
        merge_lines = []
        if folds:
            try:
                copy = db_backup.merge_backup(conn, a.db)
            except db_backup.BackupError as exc:
                sys.exit(t("parse_err_backup_failed", error=exc))
            moved, dropped = importer.fold_chars(conn, folds)
            merge_lines.append(t("parse_note_merged", count=moved, dropped=dropped, copy=copy,
                                 pairs=", ".join(f"{old} -> {key}" for old, key in folds.items())))
        before = importer.last_scan_times(conn)
        new, skipped, changed = importer.import_data(conn, parsed["StatTrackerDB"], skip, aliases)
        sessions = importer.import_sessions(conn, parsed.get("StatTrackerSessions"), skip, aliases)      # the play sessions: an extra, after the scans
        moves = importer.import_moves(conn, parsed.get("StatTrackerMoves"), skip, aliases)             # the movement: another extra
        changed = list(dict.fromkeys([*changed, *folds.values(), *sessions.touched]))     # the page of a character that got older scans or a new session is written again
        fixed = importer.refresh_numbers(conn)
        payload, lines = outputs.build_outputs(conn, a.output, changed, a.history_dir, a.icons_dir, a.game_dir, a.product, top5=tiles, rules=rules,
                                               goals=read_goals(a.goals), variant=a.variant)
        lines = lines + outputs.remove_merged_pages(a.history_dir, aliases, payload)     # the page of an old key goes once the character has its own
    finally:
        conn.close()

    print(t("parse_out_source", path=src))
    print(t("parse_out_scans", new=new, skipped=skipped))
    for line in session_lines(sessions) + moves_lines(moves):
        print(line)
    if fixed:
        print(t("parse_out_numbers", count=fixed))
    print(t("parse_out_db", path=a.db))
    print(t("parse_out_html", path=a.output, chars=len(payload["chars"]), stats=len(payload["stats"])))
    for line in tile_lines + rule_lines + skip_lines + merge_lines + lines:
        print(line)
    left_out = importer.skipped_keys(parsed["StatTrackerDB"], skip)
    if left_out:
        print(t("parse_note_blacklisted", count=len(left_out), keys=", ".join(left_out)))
    for line in importer.import_notes(parsed["StatTrackerDB"], before, new, skip=skip, aliases=aliases):
        print(line)


if __name__ == "__main__":
    main()
