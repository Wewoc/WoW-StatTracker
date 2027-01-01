#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
# xp_curve.py
# StatTracker - the experience each level costs, for the game versions where a level goal is calculated in experience (a level near the
# end costs many times one near the start). Facts of the game, not a value of the program: KEEP AN EYE ON THEM. Check with every game patch;
# the saved session data shows what the game asks ("max" of the current level) to compare with.
#
# WoW Forever: the curve of the original game, levels 1 to 59 (from each level to the next). Taken from
# https://warcraft.wiki.gg/wiki/Experience_to_level ("Vanilla / Classic table"), 2027-01-01; they add up to 4,084,700. Level 7 = 4,500
# was seen in the game. Retail has no table here (its curve changes with the expansions): level goals there count levels.

CLASSIC = (
    400, 900, 1400, 2100, 2800, 3600, 4500, 5400, 6500, 7600, 8800, 10100, 11400, 12900, 14400, 16000, 17700, 19400, 21300, 23200,
    25200, 27300, 29400, 31700, 34000, 36400, 38900, 41400, 44300, 47400, 50800, 54500, 58600, 62800, 67100, 71600, 76100, 80800, 85700,
    90700, 95800, 101000, 106300, 111800, 117500, 123200, 129100, 135100, 141200, 147500, 153900, 160400, 167100, 173900, 180800,
    187900, 195000, 202300, 209800,
)
CURVES = {"_forever_": CLASSIC}             # game version folder -> experience per level


def last_level(curve) -> int:
    """The highest level the curve reaches."""
    return len(curve) + 1


def total(curve, level):
    """The experience of a character at `level` (11.5 = half way through level 11) since level 1; None outside the curve."""
    if level is None or not 1 <= level <= last_level(curve):
        return None
    whole = int(level)
    part = (level - whole) * curve[whole - 1] if whole <= len(curve) else 0
    return sum(curve[:whole - 1]) + part
