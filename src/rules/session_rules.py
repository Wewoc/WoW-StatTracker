#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
# session_rules.py
# StatTracker - the rules of the "Sessions" block of the stats page: per character the number of play sessions, their total and average duration and the
# newest one, and the same over all characters. A session is one record of the addon (a /reload continues it; another character or a new login is a new
# one; short pauses are not joined). Its duration is the wall clock, end minus start (the played time of a session is an estimate). The average over all
# characters is the total duration divided by the number of sessions, not the mean of the averages. A gold value the addon did not know stays None,
# never 0. Pure calculation (numbers in, numbers out), no texts, no I/O, no project module.


def _net(session):
    """The gold at the end minus the gold at the start (copper), None when one of them is unknown."""
    start, stop = session.get("money_start"), session.get("money_stop")
    return None if start is None or stop is None else stop - start


def _figures(sessions):
    seconds = sum(s["stop"] - s["start"] for s in sessions)
    return {"count": len(sessions), "seconds": seconds, "avg": seconds / len(sessions)}


def _last(sessions):
    newest = max(sessions, key=lambda s: (s["start"], s["stop"]))
    return {"start": newest["start"], "seconds": newest["stop"] - newest["start"], "net": _net(newest),
            "gained": newest.get("gained"), "spent": newest.get("spent")}


def summary(by_char: dict):
    """{character key: [session, ...]} with a session {"start", "stop" (epoch seconds, stop >= start), "money_start", "money_stop", "gained", "spent"
    (copper or None)} -> {"chars": {key: {"count", "seconds", "avg", "last"}}, "total": {"count", "seconds", "avg"}}. A character without a session is
    not in "chars"; None when nobody has one."""
    chars = {key: dict(_figures(sessions), last=_last(sessions)) for key, sessions in by_char.items() if sessions}
    if not chars:
        return None
    return {"chars": chars, "total": _figures([s for sessions in by_char.values() for s in sessions])}
