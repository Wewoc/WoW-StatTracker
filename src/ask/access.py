#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
# access.py
# StatTracker - what the tools may see and how they find it: the databases the caller passes in (one per game version),
# opened read-only, and the characters in them that are visible. Visible is an allow-list: a character with a scan that the
# rules do not keep off the stats page (target "page") and that is not on the blacklist. Also resolves a name a model wrote
# (a character, a statistic) without guessing between several. Needs db_read, char_rules and char_names.

import difflib
from contextlib import contextmanager
from typing import NamedTuple

from rules import char_names
from rules import char_rules
from store import db_read

CLOSE_ENOUGH = 0.75        # difflib ratio from which a written name counts as a near match
CANDIDATES = 10            # how many names a "did you mean" lists

UNUSABLE = {
    "missing": "no database yet: the data has to be imported in StatTracker first",
    "older": "the database is from an older version of StatTracker: import once again in the program",
    "newer": "the database was written by a newer version of StatTracker: update the program",
    "busy": "the database is in use (an import may be running): try again in a moment",
    "broken": "the database cannot be read",
}


class Source(NamedTuple):
    """One game version as the caller knows it: its name, the database file, the character rules (config.char_rules) and the
    keys deleted on purpose (config.char_blacklist). Game versions the user switched off are not passed in."""
    version: str
    db_path: object
    rules: tuple = ()
    blacklist: tuple = ()


class Refusal(Exception):
    """A call that cannot be answered; the text goes to the model. `details` are added to the answer."""

    def __init__(self, message, **details):
        super().__init__(message)
        self.details = details


class Store(NamedTuple):
    """One opened source: the connection and the visible characters ({key: dict with "label"})."""
    version: str
    conn: object
    chars: dict


def visible(conn, source):
    chars = db_read.characters(db_read.newest_scans(conn))
    hidden = char_rules.hidden_keys(chars, list(source.rules), "page") | set(source.blacklist)
    return {c["key"]: dict(c, label=char_names.display(c["key"], c["surname"])) for c in chars if c["key"] not in hidden}


@contextmanager
def opened(sources, version=None):
    """(stores, unavailable): every source of `version` (all without one) that can be read, and for the others why not.
    The connections are closed on the way out."""
    if version:
        wanted = [s for s in sources if s.version.casefold() == str(version).casefold()]
        if not wanted:
            raise Refusal(f"unknown game version {version!r}", versions=[s.version for s in sources])
    else:
        wanted = list(sources)
    stores, unavailable, connections = [], [], []
    try:
        for source in wanted:
            try:
                conn = db_read.open_checked(source.db_path)
            except db_read.DatabaseUnusable as exc:
                unavailable.append({"version": source.version, "reason": UNUSABLE[exc.reason]})
                continue
            connections.append(conn)
            stores.append(Store(source.version, conn, visible(conn, source)))
        yield stores, unavailable
    finally:
        for conn in connections:
            conn.close()


def close_names(written, names):
    """The entries of `names` (casefolded) that are spelled nearly like `written`, best first."""
    return difflib.get_close_matches(written.casefold(), list(names), n=CANDIDATES, cutoff=CLOSE_ENOUGH)


def find_character(stores, written):
    """(store, key, note) of the one visible character that `written` names; note says what was assumed, or None. "Name (Version)",
    as a "did you mean" lists a character, looks in that game version only."""
    name_part, bracket, version_part = str(written).strip().rpartition(" (")
    if bracket and version_part.endswith(")"):
        named = [s for s in stores if s.version.casefold() == version_part[:-1].casefold()]
        if named:
            stores, written = named, name_part
    exact, near = {}, {}
    for store in stores:
        for key, char in store.chars.items():
            names = {key.casefold(), char["label"].casefold()}
            short = {key.split("-")[0].casefold(), char["label"].split(" ")[0].casefold()}
            entry = (store, key)
            for name in names:
                exact.setdefault(name, set()).add((store.version, key))
            for name in names | short:
                near.setdefault(name, {})[(store.version, key)] = entry
    wanted = str(written).strip().casefold()
    found = dict(near.get(wanted, {}))
    if not found:
        for name in close_names(wanted, near):
            found.update(near[name])
    if len(found) == 1:
        (mark, (store, key)), = found.items()
        note = None if mark in exact.get(wanted, ()) else f"{written!r} was read as {key} ({store.version})"
        return store, key, note
    if found:
        raise Refusal(f"several characters match {written!r}: did you mean one of these?",
                      candidates=sorted({f"{key} ({version})" for version, key in found}))
    raise Refusal(f"there is no character {written!r}",
                  characters=sorted(key for store in stores for key in store.chars)[:CANDIDATES * 5])


def matching_stats(defs, query):
    """(ids, how) of the statistics of `defs` ({id: (name, category)}) that the query names: "exact" (the id, or the whole
    name), "words" (every word is in the name or category), "near" (nearly spelled like the name) or "none"."""
    wanted = str(query).strip().casefold()
    if wanted.lstrip("-").isdigit() and int(wanted) in defs:
        return [int(wanted)], "exact"
    exact = [sid for sid, (name, _cat) in defs.items() if name.casefold() == wanted]
    if exact:
        return exact, "exact"
    words = wanted.split()
    found = [sid for sid, (name, cat) in defs.items() if words and all(w in f"{name} {cat}".casefold() for w in words)]
    if found:
        return found, "words"
    by_name = {}
    for sid, (name, _cat) in defs.items():
        by_name.setdefault(name.casefold(), []).append(sid)
    found = [sid for name in close_names(wanted, by_name) for sid in by_name[name]]
    return (found, "near") if found else ([], "none")
