#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
# goals.py
# StatTracker - the personal goals below the Top 5 (place 17): one line per goal with its name and whom it is about, how much of the
# target is reached (also as a bar), what was added in its period and how many days are still missing. The figures come ready from the
# payload ("goals", made by page_payload.goals_payload with goal_rules); the block only writes them. A list without a fixed number of
# lines, no state, no action; it does not follow the ticked characters. Left out (empty text) without a goal. Needs cells, markup and numfmt.

from datetime import date, timedelta

from pages.blocks import cells
from pages.blocks.markup import esc, fmt, label, ui
from rules import numfmt

WEEKS_FROM = 60             # from this many days on the time left is said in weeks
FAR = 3650                  # beyond this a date says nothing


def _lang(payload) -> str:
    return payload.get("lang") or "en"


def _value(payload, goal, stats, value) -> str:
    """A value of a goal in the words of its kind: gold (also a statistic with a coin text), hours of played time, a level, a number."""
    lang = _lang(payload)
    if goal["kind"] == "gold" or (goal["kind"] == "stat" and (stats.get(goal.get("stat")) or {}).get("gold")):
        return fmt(ui(payload, "groups_gold"), n=numfmt.fixed(value / 10000, 2, lang))
    if goal["kind"] == "played":
        return fmt(ui(payload, "groups_hours"), n=numfmt.fixed(value / 3600, 1, lang))
    if goal["kind"] == "level":
        return numfmt.fixed(value, 0 if float(value).is_integer() else 1, lang)
    return numfmt.number(value, lang)


def _name(payload, goal, stats) -> str:
    if goal["kind"] == "stat":
        return (stats.get(goal.get("stat")) or {}).get("name") or f"#{goal.get('stat')}"
    names = {"played": ui(payload, "goals_played"), "level": ui(payload, "goals_level"), "gold": ui(payload, "goals_gold")}
    return names.get(goal["kind"], "")


def _scope(payload, goal) -> str:
    key = goal.get("char")
    if not key:
        faction = goal.get("faction")
        return cells.factions(payload).get(faction, faction) if faction else ui(payload, "top5_all")
    return next((label(c) for c in payload.get("chars") or [] if c["key"] == key), key)


def _left(payload, goal) -> str:
    """When the goal will be reached, or why that cannot be said."""
    days = goal.get("left")
    if goal.get("reason") or days is None:
        reasons = {"done": ui(payload, "goals_done"), "few": ui(payload, "goals_few"), "flat": ui(payload, "goals_flat")}
        return reasons.get(goal.get("reason"), ui(payload, "goals_unknown"))
    if days > FAR:
        return ui(payload, "goals_far")
    try:
        day = date.fromisoformat((payload.get("generated") or "")[:10]) + timedelta(days=days)
        when = day.strftime("%d.%m.%Y" if _lang(payload) == "de" else "%Y-%m-%d")
    except ValueError:
        when = ""
    if days >= WEEKS_FROM:
        return fmt(ui(payload, "goals_weeks"), n=round(days / 7), date=when)
    return fmt(ui(payload, "goals_day") if days == 1 else ui(payload, "goals_days"), n=days, date=when)


def _row(payload, stats, goal) -> str:
    current, percent, growth = goal.get("current"), goal.get("percent"), goal.get("growth")
    reached = ""
    bar = ""
    if current is not None:
        reached = fmt(ui(payload, "goals_of"), current=_value(payload, goal, stats, current), target=_value(payload, goal, stats, goal["target"]))
    if percent is not None:
        reached += f" ({numfmt.fixed(percent, 1, _lang(payload))} %)"
        bar = f'<div class="rbar"><i style="width:{min(max(percent, 0), 100):.1f}%"></i></div>'
    added = ""
    if goal.get("xpGrowth"):
        added = fmt(ui(payload, "goals_growth_xp"), n=numfmt.number(round(goal["xpGrowth"]), _lang(payload)), days=goal.get("days"))
    elif growth is not None and growth > 0:
        added = fmt(ui(payload, "goals_growth"), n=_value(payload, goal, stats, growth), days=goal.get("days"))
    return ('<div class="goal">'
            f'<div class="gname">{esc(_name(payload, goal, stats))}<span class="small">{esc(_scope(payload, goal))}</span></div>'
            f'<div class="gval">{esc(reached)}{bar}</div>'
            f'<div class="gleft">{esc(_left(payload, goal))}<div class="small">{esc(added)}</div></div>'
            '</div>')


def render(payload, view=None, slot=None, **_) -> str:
    goals = payload.get("goals") or []
    if not goals:
        return ""
    stats = {s["id"]: s for s in payload.get("stats") or []}
    return (f'<div class="goals" id="goals"><div class="gtitle">{esc(ui(payload, "goals_title"))}</div>'
            + "".join(_row(payload, stats, goal) for goal in goals) + "</div>")
