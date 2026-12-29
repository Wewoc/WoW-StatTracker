#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
# played_rules.py
# StatTracker - the table of the block "Time played": the classes against the races, factions or realms of the characters shown, with the played time
# of each combination and the sums of every row, every column and all. The groups, their names and the figure "played time" are those of
# group_rules, so the sums are the ones of the Groups block. A combination without a character has no cell; one whose characters have no
# played time has a Cell without a value (never 0). Calculation only.

from typing import NamedTuple

from rules import group_rules

COLUMNS = ("race", "faction", "realm")      # what the classes can be set against


class Cross(NamedTuple):
    rows: list        # group_rules.Group, the classes
    columns: list     # group_rules.Group
    cells: dict       # (key of the row, key of the column) -> (group_rules.Cell, characters)
    row_sums: list    # a Cell per row
    column_sums: list
    total: object     # the Cell over all characters


def played_figure(stats):
    """The figure "played time" of the Groups block: calc(characters) gives the Cell with the hours of those that have a played time."""
    return next(figure for figure in group_rules.standard_figures(stats, None) if figure.id == "played")


def cross(chars, by, stats, names, factions, unknown) -> Cross:
    """The classes of `chars` against their groups by `by` (one of COLUMNS). names, factions and unknown: see group_rules.group_label."""
    calc = played_figure(stats).calc
    rows = group_rules.build_groups(chars, "class", names, factions, unknown)
    columns = group_rules.build_groups(chars, by, names, factions, unknown)
    cells = {}
    for row in rows:
        for column in columns:
            members = [char for char in row.members if group_rules.group_key(char, by) == column.key]
            if members:
                cells[row.key, column.key] = (calc(members), members)
    return Cross(rows, columns, cells, [calc(row.members) for row in rows], [calc(column.members) for column in columns], calc(chars))
