#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
# answers.py
# StatTracker - the tools: list_characters, find_stats, stat_history, compare_characters, changes_since, sessions. Each takes the sources
# (access.Source) and plain arguments and returns a dict that goes to the model as JSON. StatTracker does the comparing and
# adding up, not the model. Unknown is "no data" or absent, never 0. Lists are cut at LIMIT and say so. The texts are
# English on purpose: a model reads them, not the user. Money is written out
# ("681g 26s 66c"), so that no model has to convert copper. Needs access, db_read, stat_values, group_rules and session_rules.

from datetime import date, datetime, timedelta

from ask import access
from rules import group_rules
from rules import session_rules
from store import db_read
from store import stat_values

LIMIT = 50
NO_DATA = "no data"
WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
MONEY = "gold"                  # stat_values.unit_of: the numbers are copper
NAMES_NOTE = ("statistic names are stored in the language of the game client; if nothing is found, search again "
              "in another language")
WENT_DOWN = "the value went down, possibly reset by the game"


def _day(text):
    """'2026-11-01 19:00:00' -> '2026-11-01 19:00:00 (Sunday)'."""
    try:
        return f"{text} ({WEEKDAYS[date.fromisoformat(text[:10]).weekday()]})"
    except ValueError:
        return text


def _date(value, name):
    try:
        return date.fromisoformat(str(value).strip())
    except ValueError:
        raise access.Refusal(f"{name} has to be a date like 2026-11-01, not {value!r}") from None


def _duration(seconds):
    return {"seconds": int(seconds), "as_text": f"{int(seconds) // 3600}h {int(seconds) % 3600 // 60}m"}


def _cut(answer, field, items):
    answer[field] = items[:LIMIT]
    if len(items) > LIMIT:
        answer["truncated"] = f"{LIMIT} of {len(items)} shown"


def _done(answer, unavailable):
    if unavailable:
        answer["unavailable"] = unavailable
    return answer


def _chosen(stores, character):
    """(the (store, key) pairs a tool works on, the note of the name resolution or None)."""
    if character:
        store, key, note = access.find_character(stores, character)
        return [(store, key)], note
    return [(store, key) for store in stores for key in store.chars], None


def _unit(sid, *texts):
    """The unit of a statistic from the texts of its numeric values (stat_values.unit_of)."""
    coin = all(stat_values.COIN_TEXT.fullmatch(stat_values.clean_text(text)) for text in texts)
    return stat_values.unit_of(sid, bool(texts) and coin)


def _money(copper):
    """68126666 -> '6812g 66s 66c'; "no data" stays."""
    if copper == NO_DATA:
        return NO_DATA
    whole = int(round(copper))
    rest = abs(whole)
    return f"{'-' if whole < 0 else ''}{rest // 10000}g {rest // 100 % 100}s {rest % 100}c"


def _shown(cell):
    """The stored text of a value; "no data" where the scan has none or the game shows "--"."""
    text = "" if cell is None else stat_values.clean_text(cell[0])
    return NO_DATA if text in ("", "--") else text


def list_characters(sources, version=None):
    with access.opened(sources, version) as (stores, unavailable):
        found = []
        for store in stores:
            first = db_read.first_scans(store.conn)
            for key, char in store.chars.items():
                found.append({"character": key, "name": char["label"], "version": store.version,
                              "class": char["class"] or NO_DATA, "level": NO_DATA if char["level"] is None else char["level"],
                              "faction": char["faction"] or NO_DATA, "race": char["race"] or NO_DATA,
                              "last_scan": _day(char["scanned_at"]), "tracked_since": _day(first[key][0])})
        answer = {"count": len(found)}
        _cut(answer, "characters", found)
        return _done(answer, unavailable)


def find_stats(sources, query, version=None):
    with access.opened(sources, version) as (stores, unavailable):
        found, examples = [], []
        for store in stores:
            held = db_read.stat_ids_of(store.conn, list(store.chars))
            defs = {sid: d for sid, d in db_read.stat_names(store.conn).items() if sid in held}
            ids, how = access.matching_stats(defs, query)
            found += [{"id": sid, "name": defs[sid][0], "category": defs[sid][1], "version": store.version,
                       **({"approximate": True} if how == "near" else {})} for sid in ids]
            examples += [name for sid, (name, _cat) in sorted(defs.items()) if sid > 0][:3]
        answer = {"matches": len(found)}
        _cut(answer, "statistics", found)
        if not found:
            answer["note"] = NAMES_NOTE
            answer["example_names"] = examples
        return _done(answer, unavailable)


def _one_stat(defs, query):
    """(stat id, note) of the one statistic the query names; a Refusal that lists the candidates otherwise."""
    ids, how = access.matching_stats(defs, query)
    if len(ids) == 1:
        note = None if how == "exact" else f"{query!r} was read as the statistic {defs[ids[0]][0]!r} (id {ids[0]})"
        return ids[0], note
    if ids:
        raise access.Refusal(f"several statistics match {query!r}: did you mean one of these? Ask again with its id.",
                             matches=len(ids), candidates=[{"id": sid, "name": defs[sid][0], "category": defs[sid][1]}
                                                           for sid in ids[:access.CANDIDATES]])
    raise access.Refusal(f"no statistic matches {query!r}; {NAMES_NOTE}")


def stat_history(sources, character, stat, version=None):
    with access.opened(sources, version) as (stores, unavailable):
        store, key, note = access.find_character(stores, character)
        held = db_read.stat_ids_of(store.conn, [key])
        defs = {sid: d for sid, d in db_read.stat_names(store.conn).items() if sid in held}
        sid, stat_note = _one_stat(defs, stat)
        cells = {scan_id: (text, num) for scan_id, stat_id, text, num in db_read.char_values(store.conn, key) if stat_id == sid}
        unit = _unit(sid, *(text for text, num in cells.values() if num is not None))
        scans = db_read.scan_list(store.conn, key)
        points = []
        for scan_id, at, _level in scans:
            cell = cells.get(scan_id)
            point = {"date": _day(at), "value": _shown(cell)}
            if unit != MONEY and cell is not None and cell[1] is not None:
                point["number"] = cell[1]
            points.append(point)
        answer = {"character": key, "version": store.version, "statistic": defs[sid][0], "category": defs[sid][1], "id": sid,
                  "unit": "money" if unit == MONEY else unit, "scans": len(points)}
        answer["values"] = points[-LIMIT:]                       # oldest first; the newest are the ones kept
        if len(points) > LIMIT:
            answer["truncated"] = f"the newest {LIMIT} of {len(points)} scans shown"
        notes = [n for n in (note, stat_note) if n]
        if notes:
            answer["notes"] = notes
        return _done(answer, unavailable)


def compare_characters(sources, stat, version=None):
    with access.opened(sources, version) as (stores, unavailable):
        comparisons = []
        for store in stores:
            held = db_read.stat_ids_of(store.conn, list(store.chars))
            defs = {sid: d for sid, d in db_read.stat_names(store.conn).items() if sid in held}
            if not access.matching_stats(defs, stat)[0]:
                continue
            sid, note = _one_stat(defs, stat)
            rows, texts = [], []
            for key, char in store.chars.items():
                scan_id, at, _level = db_read.scan_list(store.conn, key)[-1]
                cell = db_read.scan_values(store.conn, scan_id).get(sid)
                number = cell[1] if cell else None
                if number is not None:
                    texts.append(cell[0])
                rows.append((number, {"character": key, "value": _shown(cell), "last_scan": _day(at)}))
            rows.sort(key=lambda row: (row[0] is None, -(row[0] or 0), row[1]["character"]))
            unit = _unit(sid, *texts)
            entry = {"version": store.version, "statistic": defs[sid][0], "category": defs[sid][1], "id": sid,
                     "unit": "money" if unit == MONEY else unit}
            _cut(entry, "highest_first", [row for _number, row in rows])
            if note:
                entry["note"] = note
            comparisons.append(entry)
        if stores and not comparisons:
            raise access.Refusal(f"no statistic matches {stat!r}; {NAMES_NOTE}")
        return _done({"comparisons": comparisons}, unavailable)


def _period(scans, since):
    """(first scan, last scan, note) that are compared for "since this day", or (None, None, note) when nothing can be."""
    newest = scans[-1]
    day = since.isoformat()
    before = [s for s in scans if s[1][:10] < day]
    if newest[1][:10] < day:
        return None, None, f"no new scan since {day}"
    if before:
        return before[-1], newest, f"counted from the last scan before {day}"
    if len(scans) < 2:
        return None, None, f"only one scan since {day}, nothing to compare it with"
    return scans[0], newest, f"no scan before {day}: counted from the first scan after it"


def _change(sid, defs, old, new):
    """(one statistic between two scans: before, now and, when both are numbers, the difference; that difference as a number
    or None; its unit)."""
    entry = {"statistic": defs[sid][0], "category": defs[sid][1], "id": sid, "before": _shown(old), "now": _shown(new)}
    if old and new and old[1] is not None and new[1] is not None:
        difference = new[1] - old[1]
        difference = round(difference, 2) if isinstance(difference, float) else difference
        unit = _unit(sid, old[0], new[0])
        entry["difference"] = _money(difference) if unit == MONEY else difference
        if unit != MONEY:
            entry["unit"] = unit
        if difference < 0:
            entry["note"] = WENT_DOWN
        return entry, difference, unit
    return entry, None, None


def _differs(old, new):
    return _shown(old) != _shown(new)


def _overview(defs, old, new):
    """Without a search term: how many statistics changed per category, no ranking."""
    categories = {}
    for sid in old.keys() | new.keys():
        if sid > 0 and sid in defs and _differs(old.get(sid), new.get(sid)):
            categories[defs[sid][1]] = categories.get(defs[sid][1], 0) + 1
    played = next(sid for sid, field, _key in stat_values.PLAYED_STATS if field == "playedTotal")
    before, now = old.get(played), new.get(played)
    known = before and now and before[1] is not None and now[1] is not None
    return {"played_time_added": _duration(now[1] - before[1]) if known else NO_DATA,
            "changed_statistics_per_category": dict(sorted(categories.items()))}


def _combined(rows, combine, results):
    """One figure per statistic over the differences of several characters, as asked for, with who is in it, from which scan,
    and who is not."""
    by_stat = {}
    for version, character, entry, number, unit in rows:
        by_stat.setdefault((version, entry["id"]), []).append((character, entry["statistic"], number, unit))
    result = []
    for (version, sid), found in by_stat.items():
        counted = {character: number for character, _name, number, _unit_ in found if number is not None}
        if not counted:
            continue
        numbers = list(counted.values())
        value = sum(numbers) if combine == "sum" else max(numbers) if combine == "max" else sum(numbers) / len(numbers)
        value = round(value, 2) if isinstance(value, float) else value
        unit = next(unit for _c, _name, number, unit in found if number is not None)
        mine = [r for r in results if r["version"] == version]
        result.append({"statistic": found[0][1], "id": sid, "version": version, "computed": f"{combine} of the differences",
                       "value": _money(value) if unit == MONEY else value, "characters_counted": len(counted),
                       "counted": [{"character": r["character"], "from": r["compared_from"], "to": r["compared_to"]}
                                   for r in mine if r["character"] in counted],
                       "not_counted": [{"character": r["character"],
                                        "why": NO_DATA if "compared_from" in r else r.get("note", NO_DATA)}
                                       for r in mine if r["character"] not in counted]})
    return result


def changes_since(sources, since, character=None, stat=None, version=None, combine=None):
    day = _date(since, "since")
    if combine and combine not in group_rules.AGGREGATES:
        raise access.Refusal(f"combine has to be one of {', '.join(group_rules.AGGREGATES)}")
    if combine and not stat:
        raise access.Refusal("combine needs a statistic (stat)")
    with access.opened(sources, version) as (stores, unavailable):
        chosen, note = _chosen(stores, character)
        results, rows, matched = [], [], 0
        for store, key in chosen:
            entry = {"character": key, "version": store.version}
            results.append(entry)
            first, last, why = _period(db_read.scan_list(store.conn, key), day)
            if why:
                entry["note"] = why
            if first is None:
                continue
            old, new = db_read.scan_values(store.conn, first[0]), db_read.scan_values(store.conn, last[0])
            defs = db_read.stat_names(store.conn)
            entry.update(compared_from=_day(first[1]), compared_to=_day(last[1]),
                         level_before=NO_DATA if first[2] is None else first[2], level_now=NO_DATA if last[2] is None else last[2])
            if not stat:
                entry.update(_overview(defs, old, new))
                continue
            held = {sid: d for sid, d in defs.items() if sid in old or sid in new}
            ids, how = access.matching_stats(held, stat)
            matched += len(ids)
            if how == "near":
                entry["approximate"] = True
            single = len(ids) == 1
            shown = [sid for sid in sorted(ids) if single or _differs(old.get(sid), new.get(sid))]
            figures = [_change(sid, held, old.get(sid), new.get(sid)) for sid in shown]
            rows += [(store.version, key, *figure) for figure in figures]
            changes = [change for change, _number, _unit_ in figures]
            entry["unchanged_matches"] = len(ids) - len(shown)
            _cut(entry, "changes", changes)
        if stat and not matched and any("compared_from" in r for r in results):
            raise access.Refusal(f"no statistic matches {stat!r}; {NAMES_NOTE}")
        answer = {"since": _day(day.isoformat())}
        if combine:
            answer["combined"] = _combined(rows, combine, results)
        else:
            _cut(answer, "results", results)
        if note:
            answer["notes"] = [note]
        return _done(answer, unavailable)


def _session_day(epoch):
    try:
        return datetime.fromtimestamp(epoch)
    except (OverflowError, OSError, ValueError):
        return None


def _known_sum(sessions, field):
    """The sum of a figure, "no data" as soon as one session does not know it."""
    values = [s[field] for s in sessions]
    return NO_DATA if any(v is None for v in values) else sum(values)


def _session_figures(rows):
    figures = session_rules.summary({"x": rows})["chars"]["x"]
    afk = _known_sum(rows, "afk")
    gained, spent = _known_sum(rows, "gained"), _known_sum(rows, "spent")
    balance = NO_DATA if NO_DATA in (gained, spent) else gained - spent
    return {"sessions": figures["count"], "session_time": _duration(figures["seconds"]),
            "afk_time": afk if afk == NO_DATA else _duration(afk),
            "money_gained": _money(gained), "money_spent": _money(spent), "money_balance": _money(balance)}


def sessions(sources, character=None, since=None, until=None, version=None):
    first_day = _date(since, "since") if since else None
    last_day = _date(until, "until") if until else None
    with access.opened(sources, version) as (stores, unavailable):
        chosen, note = _chosen(stores, character)
        results, everything = [], []
        for store, key in chosen:
            stored = [(row, _session_day(row["start"])) for row in db_read.session_rows(store.conn, key)]
            stored = [(row, at) for row, at in stored if at is not None]
            entry = {"character": key, "version": store.version}
            results.append(entry)
            if not stored:
                entry["note"] = "no recording: no play session of this character is stored"
                continue
            entry["recorded_since"] = _day(stored[0][1].strftime(db_read.TIME_FORMAT))
            picked = [(row, at) for row, at in stored                      # a session counts on the day it started
                      if (first_day is None or at.date() >= first_day) and (last_day is None or at.date() < last_day + timedelta(days=1))]
            if not picked:
                entry["note"] = "no session recorded in this period"
                continue
            rows = [row for row, _at in picked]
            everything += rows
            entry.update(_session_figures(rows))
            if character:
                single = [{"start": _day(at.strftime(db_read.TIME_FORMAT)), "length": _duration(row["stop"] - row["start"])}
                          for row, at in reversed(picked)]                # newest first
                _cut(entry, "newest_sessions", single)
        answer = {}
        _cut(answer, "results", results)
        if not character and everything:
            answer["all_characters"] = _session_figures(everything)
        if note:
            answer["notes"] = [note]
        return _done(answer, unavailable)
