#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
# goal_rules.py
# StatTracker - the rules of the personal goals: how much of a target is reached and, from the growth of the last days, how many days are
# still missing. Calculation only: no files, no database, no clock (the caller gives `now`).
#
# A goal: {"kind": "stat" | "played" | "level" | "gold", "stat": statistic id (kind "stat"), "char": character key or "" for the whole
# account, "target": number above 0 (in the unit of the value: copper for gold, seconds for the played time), "days": the period that the
# growth is taken from}.
#
# A series is what is known of one value of one character: {"readings": [(time, value), ...], "gains": [(time, amount), ...]}. Times are
# epoch seconds. "gains" are amounts the addon counted (the level parts of a session); where the period has any, they are the growth,
# because they are exact; otherwise the growth is the difference of the readings.

import math

DAY = 86400
DEFAULT_DAYS = 30
MIN_SPAN = DAY          # a shorter history gives no forecast: one evening of playing says nothing about the days to come


def _latest(series):
    return max(series["readings"])[1] if series["readings"] else None


def _growth(series, since, now):
    """(growth since `since`, the time it is counted from, True when there is something to compare) for one series."""
    readings = sorted(series["readings"])
    gains = [amount for at, amount in series.get("gains", ()) if since <= at <= now]
    if not readings and not gains:
        return 0, None, False
    if gains:
        # counted from the first session that counted, not from an older reading: what was played before the counting began is not in them
        return sum(gains), max(min(at for at, _ in series["gains"]), since), True
    before = [r for r in readings if r[0] <= since]
    base = before[-1] if before else (readings[0] if readings else None)
    if base is None or base == readings[-1]:
        return 0, base and max(base[0], since), False
    return readings[-1][1] - base[1], max(base[0], since), True


def evaluate(goal, series, now):
    """One goal against the series of its characters (for an account goal: every character, and for gold the warband bank as one more
    series). Returns {"current", "target", "percent", "growth", "days", "left", "reason"}; "left" = the days still needed, None when
    it cannot be said, and then "reason" says why: "unknown" (no value at all), "done" (reached), "few" (too little history) or
    "flat" (no growth in the period). A level goal of the account is about its highest character, every other one is the sum."""
    days = goal.get("days") or DEFAULT_DAYS
    target = goal["target"]
    out = {"current": None, "target": target, "percent": None, "growth": None, "days": days, "left": None, "reason": "unknown"}
    known = [s for s in series if s["readings"]]
    if not known:
        return out
    if goal["kind"] == "level":
        known = [max(known, key=_latest)]
    current = sum(_latest(s) for s in known)
    out["current"] = current
    out["percent"] = math.floor(current * 1000 / target) / 10 if target > 0 else None
    grown = [_growth(s, now - days * DAY, now) for s in known]
    compared = [g for g in grown if g[2]]
    if compared:
        out["growth"] = sum(g[0] for g in compared)
    if current >= target:
        out["left"], out["reason"] = 0, "done"
        return out
    starts = [g[1] for g in grown if g[1] is not None]
    span = now - min(starts) if starts else 0
    if not compared or span < MIN_SPAN:
        out["reason"] = "few"
    elif out["growth"] <= 0:
        out["reason"] = "flat"
    else:
        out["left"], out["reason"] = math.ceil((target - current) / (out["growth"] / (span / DAY))), None
    return out
