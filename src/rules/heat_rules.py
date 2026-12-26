#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
# heat_rules.py
# StatTracker - the rules of the two play time heatmaps of the stats page: seconds played per weekday and hour, and per day. Both use the local time of
# the computer. A session counts from its start to its end (AFK included, as in the "Sessions" block) and is cut at every full hour, so each part falls
# into its own hour and day. The days kept are those of the newest 53 weeks (Monday to Sunday), counted from the newest day with play time; the
# weekday and hour figures cover all sessions. A session that is longer than a week or that no calendar has is left out. Pure calculation (numbers in,
# numbers out), no texts, no I/O, no project module.

from datetime import datetime, timedelta

WEEKS = 53
MAX_SECONDS = 7 * 24 * 3600      # longer than this is broken data, and cutting it hour by hour would take very long


def _parts(start, stop):
    """[(weekday 0 = Monday, hour, date, seconds), ...] of one session, cut at the full hours of the local time; None when no calendar has its times."""
    parts, at = [], start
    try:
        while at < stop:
            local = datetime.fromtimestamp(at)
            step = min(stop - at, 3600 - local.minute * 60 - local.second)      # counted in real seconds: a clock change cannot stop the loop
            parts.append((local.weekday(), local.hour, local.date(), step))
            at += step
    except (OverflowError, OSError, ValueError):
        return None
    return parts


def heat(sessions):
    """[(start, stop) in epoch seconds, ...] -> {"week": 7 lists (Monday first) of 24 numbers of seconds, "days": {"YYYY-MM-DD": seconds}} with only
    the days that have play time; None when no session counts."""
    week, days = [[0] * 24 for _ in range(7)], {}
    for start, stop in sessions:
        start, stop = int(start), int(stop)
        if not 0 < stop - start <= MAX_SECONDS:
            continue
        for weekday, hour, day, seconds in _parts(start, stop) or ():
            week[weekday][hour] += seconds
            days[day] = days.get(day, 0) + seconds
    if not days:
        return None
    newest = max(days)
    first = newest - timedelta(days=newest.weekday(), weeks=WEEKS - 1)
    return {"week": week, "days": {day.isoformat(): days[day] for day in sorted(days) if day >= first}}
