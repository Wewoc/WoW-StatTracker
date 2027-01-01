#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
# zone_rules.py
# StatTracker - the rows of the block "Zones": the time per zone and what was gathered there, added up over the characters shown. Calculation only.
# Takes what page_payload hands over per character: {zone: {"seconds", "afk" (None when unknown), "gather": {kind: {item id as text: count}},
# "counts" (only what is known)}}.
# An AFK time that is unknown for one part is unknown for the sum (never counted as 0, never estimated).

KINDS = ("herb", "mine", "skin", "fish", "disenchant")     # the order of the columns; a kind a newer addon adds comes after them
RATE_FROM = 600          # seconds counted in a zone from which a rate per hour says something


def rate(counts, name):
    """counts[name] per hour of the time it was counted in, or None when unknown or counted for less than RATE_FROM seconds."""
    value, seconds = counts.get(name), counts.get(f"{name}Time")
    return None if value is None or not seconds or seconds < RATE_FROM else value / seconds * 3600


def _add(total, counts):
    for name, value in counts.items():
        if name not in total:
            total[name] = value
        elif name == "levelMin":
            total[name] = min(total[name], value)
        elif name == "levelMax":
            total[name] = max(total[name], value)
        else:
            total[name] += value


def _kind_order(kind):
    return (KINDS.index(kind), "") if kind in KINDS else (len(KINDS), kind)


def table(by_char, keys):
    """(rows, kinds): one row per zone of the characters in `keys`, the longest time first, and the kinds of gathering that any row has.
    A row is {"zone", "seconds", "afk" (None when unknown), "counts", "totals": {kind: pieces}, "items": [(kind, item id, count)]}, the items
    by kind, the largest count first."""
    zones = {}
    for key in keys:
        for zone, entry in (by_char.get(key) or {}).items():
            row = zones.setdefault(zone, {"seconds": 0, "afk": 0, "items": {}, "counts": {}})
            _add(row["counts"], entry.get("counts") or {})
            row["seconds"] += entry["seconds"]
            row["afk"] = None if row["afk"] is None or entry.get("afk") is None else row["afk"] + entry["afk"]
            for kind, items in (entry.get("gather") or {}).items():
                for item, count in items.items():
                    row["items"][kind, item] = row["items"].get((kind, item), 0) + count
    rows, kinds = [], set()
    for zone, row in sorted(zones.items(), key=lambda pair: (-pair[1]["seconds"], pair[0])):
        items = sorted(((kind, item, count) for (kind, item), count in row["items"].items() if count),
                       key=lambda e: (_kind_order(e[0]), -e[2], e[1]))
        totals = {}
        for kind, _item, count in items:
            totals[kind] = totals.get(kind, 0) + count
        kinds.update(totals)
        rows.append({"zone": zone, "seconds": row["seconds"], "afk": row["afk"], "counts": row["counts"], "totals": totals, "items": items})
    return rows, sorted(kinds, key=_kind_order)
