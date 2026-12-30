#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
# heat_rules.py
# StatTracker - the rules of the two play time heatmaps of the stats page: seconds played per weekday and hour, and per day. Both use the local time of
# the computer. A session counts from its start to its end (AFK included, as in the "Sessions" block) and is cut at every full hour, so each part falls
# into its own hour and day. The days kept are those of the newest 53 weeks (Monday to Sunday), counted from the newest day with play time; the
# weekday and hour figures cover all sessions. A session that is longer than a week or that no calendar has is left out.
# A session may carry values it gained (gold, quests, kills, deaths). They are known for the whole session only, so they are spread over its time:
# per weekday and hour the result is the average per hour of play of the sessions that ran then (None below MIN_SESSIONS of them), per day the sum.
# A session that names its character is also summed per character and week (the key is the Monday), in the same weeks as the days.
# A value that is unknown or negative (a counter that was reset) does not count, never as 0. Pure calculation (numbers in, numbers out), no texts,
# no I/O, no project module.

from datetime import datetime, timedelta

WEEKS = 53
MAX_SECONDS = 7 * 24 * 3600      # longer than this is broken data, and cutting it hour by hour would take very long
MIN_SESSIONS = 3                 # fewer sessions in a square of weekday and hour give no average: it would be chance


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


class _Metric:
    """What one kind of value adds up to: per weekday and hour the value, the seconds and the number of the sessions that know it, per day the value."""

    def __init__(self):
        self.value = [[0.0] * 24 for _ in range(7)]
        self.seconds = [[0] * 24 for _ in range(7)]
        self.sessions = [[set() for _ in range(24)] for _ in range(7)]
        self.days = {}
        self.chars = {}             # (character, date) -> value

    def add(self, number, char, weekday, hour, day, seconds, share):
        self.value[weekday][hour] += share
        self.seconds[weekday][hour] += seconds
        self.sessions[weekday][hour].add(number)
        self.days[day] = self.days.get(day, 0) + share
        if char is not None:
            self.chars[char, day] = self.chars.get((char, day), 0) + share

    def week(self):
        return [[round(self.value[d][h] / self.seconds[d][h] * 3600, 2) if len(self.sessions[d][h]) >= MIN_SESSIONS else None
                 for h in range(24)] for d in range(7)]


def _weeks(by_day, first):
    """{(character, date): number} -> {character: {"YYYY-MM-DD" of the Monday: sum}} of the days from `first` on."""
    found = {}
    for (char, day), number in sorted(by_day.items()):
        if day >= first:
            weeks = found.setdefault(char, {})
            monday = (day - timedelta(days=day.weekday())).isoformat()
            weeks[monday] = round(weeks.get(monday, 0) + number, 2)
    return found


def heat(sessions):
    """[(start, stop) or (start, stop, {name: value}) or (start, stop, {name: value}, character) with epoch seconds, ...] -> {"week": 7 lists (Monday first) of 24 numbers of seconds,
    "days": {"YYYY-MM-DD": seconds}} with only the days that have play time; None when no session counts. With values also "rates":
    {name: {"week": 7 lists of 24 numbers per hour of play or None, "days": {"YYYY-MM-DD": sum}}} for every name a session knows. With characters also
    "chars": {character: {Monday: seconds}}, and the same field in every rate with the sum of its value."""
    week, days, metrics, played = [[0] * 24 for _ in range(7)], {}, {}, {}
    for number, (start, stop, *rest) in enumerate(sessions):
        start, stop = int(start), int(stop)
        if not 0 < stop - start <= MAX_SECONDS:
            continue
        known = {name: value for name, value in (rest[0] if rest else {}).items() if value is not None and value >= 0}
        char = rest[1] if len(rest) > 1 else None
        for weekday, hour, day, seconds in _parts(start, stop) or ():
            if char is not None:
                played[char, day] = played.get((char, day), 0) + seconds
            week[weekday][hour] += seconds
            days[day] = days.get(day, 0) + seconds
            for name, value in known.items():
                metrics.setdefault(name, _Metric()).add(number, char, weekday, hour, day, seconds, value * seconds / (stop - start))
    if not days:
        return None
    newest = max(days)
    first = newest - timedelta(days=newest.weekday(), weeks=WEEKS - 1)
    kept = [day for day in sorted(days) if day >= first]
    result = {"week": week, "days": {day.isoformat(): days[day] for day in kept}}
    if played:
        result["chars"] = _weeks(played, first)
    if metrics:
        result["rates"] = {name: {"week": metric.week(),
                                  "days": {day.isoformat(): round(metric.days[day], 2) for day in kept if day in metric.days},
                                  "chars": _weeks(metric.chars, first)}
                           for name, metric in metrics.items()}
    return result
