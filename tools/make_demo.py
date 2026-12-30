#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
"""Invented demo data for the landing page screenshots (docs/images/).
Developer tool (not part of the release). Nothing here comes from a real character:
the names, realms and numbers are made up and the numbers are deterministic, so the
same pictures can be made again after the stats page changes.

Per language (the statistic names come from the client, so each language gets its own
database) it writes a SavedVariables-style StatTracker.lua, runs the normal stat_parser
on it (with five invented Top 5 tiles, DEMO_TOP5, and invented play sessions) and also writes variants of the page for the screenshots. They are made like the program
shows a page after you used it: a View (pages/blocks/view.py) gets the actions of the blocks and the page is written from it, and the script that
locks the controls of a page without the program is left out of these copies (the real page is not touched):
  shot-stats.html    the page as it is
  shot-rates.html    the same, with the rates block opened
  shot-compare.html  one character deselected, sorted by the first character
  shot-groups.html   the Groups block opened: by faction, two more statistics added
  shot-sessions.html the Sessions block and the block "When I play" (the two heatmaps) opened
  shot-zones.html    the Zones block opened (invented time in zones and invented gathering)
  shot-map.html      the Map block opened with the time and the invented flight routes; with --maps-from-game WOW_FOLDER it shows the game's continents, else circles on an empty ground
  shot-recent.html   the block "Added lately" opened (only with --snapshots: it compares two scans)
The movement map lies beside the page, in stats_map/ (index.html and one page per walked zone, from invented walks, DEMO_WALKS); with
--maps-from-game it shows the continent and the minimap of the game.
The pictures of the program window (Settings and Top 5 tab) are made from this output by tools/make_window_shots.py.

With --snapshots N (N > 1) every character gets N scans, three days apart, the last one being
exactly the single scan of the default run. They are imported one after the other like the program
does, so the page also gets its History block and <folder>/<lang>/history/ holds the history pages,
plus
  history/shot-history.html   the history page of one character, four statistics as an index
  history/shot-balance.html   the same page with the gold balance of the play sessions alone, in gold
  history/shot-character.html the same page with the Character block opened (the equipment of the newest scan)
The counters grow along curves of their own, so the lines on a history page differ. The default
(--snapshots 1) makes no history and the same pages as before. Four of the five characters also carry invented
equipment and a specialization (GEAR_BY_CHAR), which changes over the snapshots for the Character block of the
history pages; the last character has none. Those pages show invented placeholder icons (a colored tile per
slot, made here into <folder>/<lang>/icons/), unless --icons-from-game WOW_FOLDER is given: then the pages show the pictures
of the game for sixteen fixed ids (GAME_ICON_IDS), read from that WoW installation into the same folder, which therefore has to lie
outside the repository; only the finished screenshot goes into docs/images/.

Usage (from the repository root):
  python tools/make_demo.py --out <folder>             # both languages
  python tools/make_demo.py --out <folder> --lang de
  python tools/make_demo.py --out <folder> --snapshots 12
Then one picture per page, 1920 x 1140 (see docs/DEVELOPMENT.md, "Landing page"). The history pages
need plotly.js: run python compiler/plotly_fetch.py once.
"""
import argparse
import colorsys
import contextlib
import io
import json
import random
import re
import shutil
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from app import stat_parser  # noqa: E402
from core import i18n  # noqa: E402
from game import blp_decode  # noqa: E402
from game import wow_icons  # noqa: E402
from pages import outputs, stat_history  # noqa: E402
from pages.blocks import layout  # noqa: E402
from pages.blocks.view import View  # noqa: E402

LANGS = ("en", "de")
MAX_SNAPSHOTS = 60
SNAPSHOT_DAYS = 3                  # between two scans of the history demo
HISTORY_CHAR = "Mirella-Dawnspire"

# Invented characters. 'weight' scales the generic counters, 'played' is the total played time
# in seconds; the last one has too little played time on purpose (the page then says why
# there is no rate).
CHARS = (
    dict(key="Korvak-Ironmaw", cls=("Warrior", "Krieger"), level=74, faction=("Horde", "Horde"),
         cls_file="WARRIOR", race=("Orc", "Orc"), race_file="Orc",
         at="2026-10-26 19:42:10", epoch=1793043730, played=1503997, level_played=105279, weight=0.55,
         mount="Ashen Warwolf"),
    dict(key="Mirella-Dawnspire", cls=("Mage", "Magier"), level=80, faction=("Alliance", "Alliance"),
         cls_file="MAGE", race=("Human", "Mensch"), race_file="Human",
         at="2026-10-25 19:41:10", epoch=1792957270, played=2583885, level_played=180871, weight=1.0,
         mount="Cloudweaver Drake"),
    dict(key="Selwyn-Moonvale", cls=("Druid", "Druide"), level=58, faction=("Alliance", "Alliance"),
         cls_file="DRUID", race=("Night Elf", "Nachtelfe"), race_file="NightElf",
         at="2026-10-27 19:43:10", epoch=1793130190, played=579555, level_played=40568, weight=0.25,
         mount="Moonlit Stag"),
    dict(key="Thalrin-Sunhaven", cls=("Paladin", "Paladin"), level=80, faction=("Horde", "Horde"),
         cls_file="PALADIN", race=("Blood Elf", "Blutelf"), race_file="BloodElf",
         at="2026-10-24 19:40:10", epoch=1792870810, played=3619171, level_played=253341, weight=1.3,
         mount="Sunmane Charger"),
    dict(key="Pippa-Brightwater", cls=("Priest", "Priester"), level=9, faction=("Alliance", "Alliance"),
         cls_file="PRIEST", race=("Dwarf", "Zwerg"), race_file="Dwarf",
         at="2026-10-28 19:44:10", epoch=1793216650, played=2520, level_played=2520, weight=0.004,
         mount="Brightwater Pony"),
)

# Statistics with a rate (real stat IDs, see stat_derive.ROLES). Per character in the order of
# CHARS: events or gold per played hour; the counter is rate x hours. 0 is shown as "--" like
# the game does for a counter that never fired.
RATE_STATS = (
    # (stat_id, kind, en name, de name, en category, de category, rates)
    (107, "count", "Creatures killed", "Kreaturen getötet", "Combat", "Kampf", (45, 62, 30, 55, 40)),
    (588, "count", "Total honorable kills", "Ehrenhafte Siege insgesamt", "Combat", "Kampf", (1.8, 0, 0.4, 3.6, 0)),
    (60, "count", "Total deaths", "Tode insgesamt", "Combat", "Kampf", (0.35, 0.18, 0.12, 0.42, 0)),
    (328, "gold", "Total gold acquired", "Erhaltenes Gold insgesamt", "Wealth", "Wohlstand", (95, 160, 40, 210, 15)),
)

# Killing blows have no rate of their own (stat_derive.KILLING_BLOWS): only the block "Added lately" reads them. Per character per played hour.
KILLING_BLOWS = (1487, "Total Killing Blows", "Todesstöße insgesamt", "Combat", "Kampf", (28, 41, 19, 33, 24))

# Other statistics; the value is base x character weight x a fixed jitter (IDs are invented).
GENERIC = (
    # (kind, en name, de name, en category, de category, base)
    ("count", "Emotes used", "Verwendete Emotes", "Character", "Charakter", 1200),
    ("count", "Hearthstone uses", "Benutzungen des Ruhesteins", "Character", "Charakter", 260),
    ("count", "Jumps", "Sprünge", "Character", "Charakter", 38000),
    ("count", "Flight paths taken", "Bereiste Flugrouten", "Character", "Charakter", 540),
    ("count", "Dungeons entered", "Betretene Instanzen", "Character", "Charakter", 320),
    ("count", "Pets collected", "Gesammelte Haustiere", "Character", "Charakter", 240),
    ("count", "Critical hits", "Kritische Treffer", "Combat", "Kampf", 90000),
    ("count", "Enemies defeated", "Besiegte Gegner", "Combat", "Kampf", 46000),
    ("count", "Highest hit dealt", "Höchster verursachter Schaden", "Combat", "Kampf", 1700000),
    ("count", "Battlegrounds won", "Gewonnene Schlachtfelder", "Combat", "Kampf", 200),
    ("count", "Duels won", "Gewonnene Duelle", "Combat", "Kampf", 50),
    ("count", "Fish caught", "Gefangene Fische", "Crafting", "Handwerk", 550),
    ("count", "Herbs gathered", "Gesammelte Kräuter", "Crafting", "Handwerk", 5000),
    ("count", "Ore mined", "Abgebauter Erz", "Crafting", "Handwerk", 3200),
    ("count", "Items crafted", "Hergestellte Gegenstände", "Crafting", "Handwerk", 1700),
    ("count", "Quests completed", "Abgeschlossene Quests", "Quests", "Quests", 2600),
    ("count", "Auction house sales", "Verkäufe im Auktionshaus", "Wealth", "Wohlstand", 1600),
    ("gold", "Gold spent at vendors", "Gold bei Händlern ausgegeben", "Wealth", "Wohlstand", 126000),
    ("gold", "Gold earned from quests", "Durch Quests verdientes Gold", "Quests", "Quests", 53000),
    ("gold", "Highest single sale", "Höchster Einzelverkauf", "Wealth", "Wohlstand", 52000),
)
# Invented reputation, written in the format of the addon (data version 4). Account-wide entries are the same for every
# character; of the others a character knows a faction when (faction index + character index) % 3 != 0, and its standing
# varies. The last character has no list at all (the page then names it as without data).
REP_DEMO = (
    # (faction id, kind, account-wide, en name, de name)
    (9100, "cat", False, "Old Roads", "Alte Pfade"),
    (9101, "std", False, "Ashfall Wardens", "Aschenfall-Wächter"),
    (9102, "std", False, "Lantern Guild", "Laternengilde"),
    (9103, "friend", True, "Greywater Pact", "Graswasser-Pakt"),
    (9110, "cat", False, "Far Shores", "Ferne Küsten"),
    (9111, "major", True, "Tide Court", "Gezeitenhof"),
    (9112, "major", True, "Salt Caravans", "Salzkarawanen"),
    (9113, "std", False, "Reef Scouts", "Riffspäher"),
)
REP_BANDS = {4: (0, 3000), 5: (3000, 9000), 6: (9000, 21000), 7: (21000, 42000), 8: (42000, 42000)}
# Invented equipment and specialization, written in the format of the addon (data version 4). The last character has
# none at all (its history page then has no Character block). Over the snapshots the older scans differ: the items of
# the even slots were a little lower, the trinket in slot 13 was another one, the off hand was missing and the rings
# were not enchanted yet, so the comparison of two scans has something to show.
GEAR_BY_CHAR = {
    # key: (spec id, en name, de name, role, main stat, item level of the final scan, extra item level in the bags)
    "Korvak-Ironmaw": (71, "Arms", "Waffen", "DAMAGER", "ITEM_MOD_STRENGTH_SHORT", 255, 0.0),
    "Mirella-Dawnspire": (64, "Frost", "Frost", "DAMAGER", "ITEM_MOD_INTELLECT_SHORT", 276, 1.25),
    "Selwyn-Moonvale": (104, "Guardian", "Wächter", "TANK", "ITEM_MOD_AGILITY_SHORT", 205, 2.5),
    "Thalrin-Sunhaven": (65, "Holy", "Heilig", "HEALER", "ITEM_MOD_INTELLECT_SHORT", 280, 0.0),
}
GEAR_SLOTS = (1, 2, 3, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17)
ICON_ID_BASE = 130000              # the demo items' icon id is this plus the slot
# For the Character picture of the landing page (--icons-from-game): the file data ids of the pictures of one real set
# of sixteen items, one per slot. Only numbers: the pictures are read from a WoW installation when the demo is made,
# stay in the output folder and never go into the repository; only the finished screenshot does.
GAME_ICON_IDS = {1: 133111, 2: 632840, 3: 135102, 5: 132639, 6: 7082300, 7: 457953, 8: 7082301, 9: 132607,
                 10: 7082304, 11: 133661, 12: 629698, 13: 643912, 14: 643421, 15: 622728, 16: 801001, 17: 464338}
ICON_IDS = {slot: ICON_ID_BASE + slot for slot in GEAR_SLOTS}      # what the demo items carry; make() swaps it for a run
GEAR_NAMES = {      # slot: (en, de); nothing here is a real item
    1: ("Helm of Ashen Oaths", "Helm der Aschenschwüre"),
    2: ("Lantern Pendant", "Laternenanhänger"),
    3: ("Spaulders of the Old Roads", "Schulterstücke der Alten Pfade"),
    5: ("Reefplate Cuirass", "Riffplatten-Brustpanzer"),
    6: ("Saltweave Girdle", "Salzgewebe-Gürtel"),
    7: ("Greaves of the Tide Court", "Beinschienen des Gezeitenhofs"),
    8: ("Caravan Treads", "Karawanentritte"),
    9: ("Bracers of Grey Water", "Armschienen des Graswassers"),
    10: ("Gauntlets of Quiet Sparks", "Stulpen der stillen Funken"),
    11: ("Ember Band", "Glutband"),
    12: ("Signet of the Scouts", "Siegelring der Späher"),
    13: ("Wardens' Hourglass", "Sanduhr der Wächter"),
    14: ("Idol of the Far Shore", "Idol der Fernen Küste"),
    15: ("Cloak of Drifting Salt", "Umhang des treibenden Salzes"),
    16: ("Lantern-Keeper's Blade", "Klinge des Laternenhüters"),
    17: ("Aegis of the Pact", "Aigis des Paktes"),
}
OLD_TRINKET = ("Cracked Hourglass", "Rissige Sanduhr")            # slot 13 in the older scans
GEAR_ENCHANT = {11: ("Ring - Ember Surge", "Ring - Glutwelle"), 12: ("Ring - Quiet Edge", "Ring - Stille Schneide"),
                16: ("Weapon - Lantern Flame", "Waffe - Laternenflamme")}
GEAR_TRACKS = {971: ("Adventurer", "Abenteurer"), 972: ("Veteran", "Veteran"), 973: ("Champion", "Champion")}
GEAR_SECONDARY = ("ITEM_MOD_CRIT_RATING_SHORT", "ITEM_MOD_HASTE_RATING_SHORT", "ITEM_MOD_MASTERY_RATING_SHORT",
                  "ITEM_MOD_VERSATILITY")
GEAR_TERTIARY = {2: ("ITEM_MOD_CR_AVOIDANCE_SHORT", 35), 8: ("ITEM_MOD_CR_SPEED_SHORT", 40),
                 9: ("ITEM_MOD_CR_LIFESTEAL_SHORT", 28)}
GEAR_ARMOR_SLOTS = (1, 3, 5, 6, 7, 8, 9, 10, 15)
GEAR_GEM = 90301                    # an invented gem id
# Invented play sessions (StatTrackerSessions, addon 0.3.0): one per chosen day in the SESSION_DAYS before the final scan of a character, the
# last one ending with that scan. Mostly in the evening, at the weekend also over the day. Less than 200 in all, the limit of the addon.
SESSION_DAYS = 56
SESSIONS_BY_CHAR = {"Korvak-Ironmaw": 30, "Mirella-Dawnspire": 46, "Selwyn-Moonvale": 16, "Thalrin-Sunhaven": 52, "Pippa-Brightwater": 1}
MOUNT = ("Favourite mount", "Lieblingsreittier", "Character", "Charakter")
GENERIC_FIRST_ID = 9001            # far away from the real IDs used above

COMPARE_OFF = "Selwyn-Moonvale"          # the character deselected in the comparison picture
COMPARE_SORT = "Korvak-Ironmaw"          # the table is sorted by this character, the biggest number first
# the demo statistics 9003 (Jumps, a counter) and 328 (Total gold acquired, shown in gold), added to the Groups picture
GROUP_EXTRAS = (("9003", "sum"), ("328", "avg"))
# the five tiles of the demo (the settings of the program, config.top5): gold of everybody, the kills of one faction, the most deaths of one
# class, the played time of all and the jumps of one character
DEMO_TOP5 = (
    {"stat": 328, "agg": "sum", "by": "all", "value": ""},
    {"stat": 107, "agg": "sum", "by": "faction", "value": "Alliance"},
    {"stat": 60, "agg": "max", "by": "class", "value": "PALADIN"},
    {"stat": -1, "agg": "sum", "by": "all", "value": ""},
    {"stat": 9003, "agg": "max", "by": "char", "value": "Mirella-Dawnspire"},
)
# on the history page: Creatures killed (107), Total deaths (60), Total gold acquired (328) and Jumps (9003), as an index
HISTORY_JS = ('chosen.clear(); [107, 60, 328, 9003].forEach(id => chosen.add(id)); '
              '$("mode").value = "index"; renderList(); renderChart();')
# on the same page: the gold balance of the sessions, in gold (next to the growing counters it would be a flat line)
BALANCE_JS = ('chosen.clear(); chosen.add("balance"); '
              '$("mode").value = "abs"; renderList(); renderChart();')
# on the same page: the Character block opened (the newest scan, compared with the one before)
CHARACTER_JS = '$("gear").open = true;'


def _number(n, i):
    """Thousands separator of the client language (i: 0 = en, 1 = de)."""
    return f"{n:,}".replace(",", "." if i else ",")


def _count_text(n, i):
    return "--" if n == 0 else _number(n, i)


def _gold_text(copper, i):
    gold, rest = divmod(copper, 10000)
    silver, cop = divmod(rest, 100)
    return f"{_number(gold, i)}g {silver}s {cop}c" if gold else f"{silver}s {cop}c"


def _jitter(stat_id, char_index):
    return random.Random(f"{stat_id}:{char_index}").uniform(0.8, 1.25)


def _share(stat_id, char_index, k, snapshots):
    """Fraction of its final value a counter has reached at snapshot k (0-based) of `snapshots`. The last
    snapshot is the final value; before it every counter grows along a curve of its own (a fixed exponent
    per statistic and character), so the lines on a history page differ."""
    if k == snapshots - 1:
        return 1.0
    exponent = random.Random(f"grow:{stat_id}:{char_index}").uniform(0.8, 1.4)
    return ((k + 1) / snapshots) ** exponent


def _scan_values(c, k, snapshots):
    """(scanned_at, epoch, level, played, level_played) of character c at snapshot k; the last snapshot
    is its final scan, the ones before lie SNAPSHOT_DAYS apart and have less played time."""
    back = snapshots - 1 - k
    if back == 0:
        return c["at"], c["epoch"], c["level"], c["played"], c["level_played"]
    share = (k + 1) / snapshots
    at = datetime.strptime(c["at"], "%Y-%m-%d %H:%M:%S") - timedelta(days=SNAPSHOT_DAYS * back)
    return (at.strftime("%Y-%m-%d %H:%M:%S"), c["epoch"] - 86400 * SNAPSHOT_DAYS * back,
            max(1, c["level"] - back // 4), max(1, round(c["played"] * share)),
            max(1, round(c["level_played"] * share)))


def _tables(i, k=0, snapshots=1):
    """(meta, stats): meta = {id: (name, category)}, stats = [{id: text}] per character, as of snapshot k."""
    meta = {}
    stats = [{} for _ in CHARS]
    for sid, kind, en, de, cat_en, cat_de, rates in RATE_STATS:
        meta[sid] = ((en, de)[i], (cat_en, cat_de)[i])
        for n, c in enumerate(CHARS):
            amount = rates[n] * c["played"] / 3600 * _share(sid, n, k, snapshots)
            stats[n][sid] = (_gold_text(round(amount * 10000), i) if kind == "gold"
                             else _count_text(round(amount), i))
    sid, en, de, cat_en, cat_de, rates = KILLING_BLOWS
    meta[sid] = ((en, de)[i], (cat_en, cat_de)[i])
    for n, c in enumerate(CHARS):
        stats[n][sid] = _count_text(round(rates[n] * c["played"] / 3600 * _share(sid, n, k, snapshots)), i)
    for j, (kind, en, de, cat_en, cat_de, base) in enumerate(GENERIC):
        sid = GENERIC_FIRST_ID + j
        meta[sid] = ((en, de)[i], (cat_en, cat_de)[i])
        for n, c in enumerate(CHARS):
            value = base * c["weight"] * _jitter(sid, n) * _share(sid, n, k, snapshots)
            stats[n][sid] = (_gold_text(round(value * 10000), i) if kind == "gold"
                             else _count_text(round(value), i))
    sid = GENERIC_FIRST_ID + len(GENERIC)
    meta[sid] = (MOUNT[i], MOUNT[2 + i])
    for n, c in enumerate(CHARS):
        stats[n][sid] = c["mount"]
    return meta, stats


def _lua_str(text):
    assert '"' not in text and "\\" not in text, text
    return f'"{text}"'


def _rep_lines(n):
    """The `rep` table of character n as Lua lines; none for the last character."""
    if n == len(CHARS) - 1:
        return []
    lines, ord_ = ['\t\t\t["rep"] = {'], 0
    for f, (fid, kind, aw, _en, _de) in enumerate(REP_DEMO):
        if kind == "std" and (n + f) % 3 == 0:
            continue                                    # this character never met the faction
        ord_ += 1
        head = f'["id"] = {fid}, ["ord"] = {ord_}' + (', ["aw"] = true' if aw else "")
        if kind == "cat":
            body = ', ["hdr"] = true'
        elif kind == "std":
            reaction = 4 + (n + f) % 5
            lo, hi = REP_BANDS[reaction]
            standing = lo + (hi - lo) * ((n * 7 + f * 3) % 10) // 10
            body = (f', ["kind"] = "std", ["reaction"] = {reaction}, ["standing"] = {standing}, ["lo"] = {lo}, ["hi"] = {hi}'
                    + (', ["paragon"] = { ["value"] = 13950, ["threshold"] = 10000, ["quest"] = 70001, ["pending"] = true }'
                       if reaction == 8 else ""))
        elif kind == "friend":
            body = ', ["kind"] = "friend", ["standing"] = 6200, ["lo"] = 4200, ["hi"] = 8400, ["level"] = 5, ["maxLevel"] = 8'
        elif fid == 9111:
            body = ', ["kind"] = "major", ["renown"] = 14, ["earned"] = 1200, ["need"] = 2500, ["maxRenown"] = 20'
        else:
            body = (', ["kind"] = "major", ["renown"] = 20, ["earned"] = 0, ["need"] = 2500, ["maxRenown"] = 20, '
                    '["paragon"] = { ["value"] = 4200, ["threshold"] = 7500, ["quest"] = 70002, ["pending"] = false }')
        lines.append(f"\t\t\t\t{{ {head}{body} }},")
    return lines + ["\t\t\t},"]


def _gear_items(g, i, back):
    """{slot: item fields} of a character with GEAR_BY_CHAR entry g, `back` scans before its final one (0 = final)."""
    _spec, _en, _de, _role, main, final, _bag = g
    drop = 2 * ((back + 2) // 3)                       # item level the even slots gained since
    items = {}
    for slot in GEAR_SLOTS:
        if slot == 17 and back >= 8:
            continue                                   # no off hand yet
        old_trinket = slot == 13 and back >= 4
        ilvl = final + (slot * 5) % 7 - 3 - (drop if slot % 2 == 0 else 0) - (14 if old_trinket else 0)
        stats = {main: round(ilvl * 0.33), "ITEM_MOD_STAMINA_SHORT": round(ilvl * 5.2)}
        stats[GEAR_SECONDARY[slot % 4]] = round(ilvl * 0.2)
        stats[GEAR_SECONDARY[(slot + 1) % 4]] = round(ilvl * 0.12)
        if slot in GEAR_TERTIARY:
            stats[GEAR_TERTIARY[slot][0]] = GEAR_TERTIARY[slot][1]
        if slot in GEAR_ARMOR_SLOTS:
            stats["RESISTANCE0_NAME"] = round(ilvl * 0.18)
        if slot == 16:
            stats["ITEM_MOD_DAMAGE_PER_SECOND_SHORT"] = round(ilvl * 0.11)
        item = {"itemID": 91000 + slot * 10 + old_trinket, "name": (OLD_TRINKET if old_trinket else GEAR_NAMES[slot])[i],
                "quality": 4 if slot % 3 else 3, "ilvl": ilvl, "iconID": ICON_IDS[slot], "stats": stats}
        if slot in GEAR_ENCHANT and not (slot in (11, 12) and back >= 6):
            item["enchantID"], item["enchantText"] = 7000 + slot, GEAR_ENCHANT[slot][i]
        if slot % 3:
            track = 971 + slot % 3
            item["upgrade"] = {"trackID": track, "track": GEAR_TRACKS[track][i], "level": 1 + slot % 5, "max": 6}
        if slot in (11, 12):
            item["sockets"] = 1
            item["gems"] = [0 if (slot == 12 and back >= 5) else GEAR_GEM]
            stats["EMPTY_SOCKET_PRISMATIC"] = 1
        items[slot] = item
    return items


def placeholder_icon(slot):
    """An invented 64 x 64 picture for the demo items: a tile with a lighter diamond, its color from the slot.
    Nothing of the game: the pictures of the landing page never carry a Blizzard icon."""
    red, green, blue = (int(c * 255) for c in colorsys.hsv_to_rgb((slot * 0.173) % 1.0, 0.55, 0.62))
    pixels = bytearray()
    for y in range(64):
        for x in range(64):
            if min(x, y, 63 - x, 63 - y) < 2:
                pixels += bytes((20, 20, 20, 255))
                continue
            lift = 1.5 if abs(x - 31.5) + abs(y - 31.5) < 14 else 1.0
            shade = 0.75 + 0.25 * y / 63                       # darker towards the bottom
            pixels += bytes(min(255, int(c * lift * shade)) for c in (red, green, blue)) + b"\xff"
    return blp_decode.to_png(64, 64, bytes(pixels))


def make_placeholder_icons(folder):
    """One placeholder PNG per demo slot in `folder`, named like the icons of the program (wow_icons.icon_path)."""
    Path(folder).mkdir(parents=True, exist_ok=True)
    for slot in GEAR_SLOTS:
        wow_icons.icon_path(folder, ICON_ID_BASE + slot).write_bytes(placeholder_icon(slot))


def read_game_icons(folder, game_dir, product="wow"):
    """The pictures of GAME_ICON_IDS, read from the WoW installation into `folder` (wow_icons: local files, read only).
    Stops with a message if one is missing: a picture with a few symbols among real icons would look like a bug."""
    wanted = set(GAME_ICON_IDS.values())
    run = wow_icons.extract(wanted, folder, game_dir, product)
    missing = sorted(wanted - wow_icons.present(folder))
    if run.error or missing:
        raise SystemExit("The pictures of the game could not be read: "
                         + (run.error or "missing " + ", ".join(str(i) for i in missing)))


def _lua_value(v):
    if isinstance(v, dict):
        return "{ " + ", ".join((f'["{k}"]' if isinstance(k, str) else f"[{k}]") + f" = {_lua_value(x)}" for k, x in v.items()) + " }"
    if isinstance(v, list):
        return "{ " + ", ".join(f"[{n}] = {_lua_value(x)}" for n, x in enumerate(v, 1)) + " }"
    return _lua_str(v) if isinstance(v, str) else repr(v)


def _gear_lines(c, i, back):
    """Specialization, item levels and the `gear` table of a character as Lua lines; none for a character without."""
    g = GEAR_BY_CHAR.get(c["key"])
    if g is None:
        return []
    items = _gear_items(g, i, back)
    equipped = round(sum(it["ilvl"] for it in items.values()) / len(GEAR_SLOTS), 2)
    lines = [f'\t\t\t["specID"] = {g[0]}, ["specName"] = {_lua_str(g[1 + i])}, ["role"] = {_lua_str(g[3])},',
             f'\t\t\t["ilvlTotal"] = {round(equipped + g[6], 2)}, ["ilvlEquipped"] = {equipped},', '\t\t\t["gear"] = {']
    lines += [f"\t\t\t\t[{slot}] = {_lua_value(item)}," for slot, item in items.items()]
    return lines + ["\t\t\t},"]


# Invented time in zones and invented gathering for the pictures of the zones block and the map. Only numbers and the game's zone names; where the
# zones lie and which pictures make up a continent are numbers measured from the game (the addon stores the same): no file of the game is here.
# Per continent: map id, (English, German name), file data ids of its 12 tiles.
DEMO_MAPS = {1414: (("Kalimdor", "Kalimdor"), (8025526, 8025566, 8025567, 8025572, 8025573, 8025574, 8025575, 8025576, 8025577, 8025527, 8025548, 8025561)),
             1415: (("Eastern Kingdoms", "Östliche Königreiche"),
                    (8023297, 8023301, 8023302, 8023303, 8023304, 8023305, 8023306, 8023307, 8023308, 8023298, 8023299, 8023300))}
# zone id: (English, German name, map id, rect on the continent (min x, max x, min y, max y), outline file id or None, herb or ore found there)
DEMO_ZONES = {
    "m1411": ("Durotar", "Durotar", 1414, (0.5171, 0.6608, 0.448, 0.5917), 137134, ("herb",)),
    "m1413": ("The Barrens", "Brachland", 1414, (0.3925, 0.6679, 0.456, 0.7314), 137094, ("herb", "mine", "skin")),
    "m1440": ("Ashenvale", "Eschental", 1414, (0.4176, 0.5743, 0.3313, 0.4879), 137089, ("herb", "mine", "fish")),
    "m1446": ("Tanaris", "Tanaris", 1414, (0.4697, 0.6572, 0.7612, 0.9487), 137169, ("mine", "skin")),
    "m1447": ("Azshara", "Azshara", 1414, (0.5528, 0.6906, 0.304, 0.4418), 137090, ("herb", "fish")),
    "m1420": ("Tirisfal Glades", "Tirisfal", 1415, (0.3684, 0.4967, 0.1546, 0.283), 137175, ("herb",)),
    "m1425": ("The Hinterlands", "Hinterland", 1415, (0.4993, 0.6087, 0.2557, 0.3651), 137145, ("herb", "mine", "skin")),
    "m1434": ("Stranglethorn Vale", "Schlingendorntal", 1415, (0.3915, 0.5727, 0.7941, 0.9754), 137165, ("skin", "fish", "herb")),
    "m1454": ("Orgrimmar", "Orgrimmar", 1414, (0.5638, 0.6019, 0.4291, 0.4672), None, ()),
}
# kind: ((item id, English, German), ...)
DEMO_ITEMS = {"herb": ((2447, "Peacebloom", "Friedensblume"), (765, "Silverleaf", "Silberblatt"), (3356, "Kingsblood", "Königsblut")),
              "mine": ((2770, "Copper Ore", "Kupfererz"), (2772, "Iron Ore", "Eisenerz")),
              "skin": ((2318, "Light Leather", "Leichtes Leder"), (4234, "Heavy Leather", "Schweres Leder")),
              "fish": ((6303, "Raw Slitherskin Mackerel", "Rohe Glitschmakrele"), (6358, "Oily Blackmouth", "Öliges Schwarzmaul"))}

# Invented flight routes: (map id, the places the way passes, in 1/10000 of the continent as the addon writes them). The way is rounded between them.
DEMO_FLIGHTS = ((1414, ((5830, 4480), (5780, 4800), (5560, 5080), (5330, 5250), (5150, 5600))),
                (1414, ((5150, 5600), (5230, 6100), (5080, 6600), (5180, 7100), (5420, 7600), (5480, 8300))),
                (1414, ((5830, 4480), (5650, 4250), (5350, 4180), (5150, 4330), (4950, 4150))),
                (1414, ((5830, 4480), (5900, 4150), (6080, 3950), (6300, 3700))),
                (1415, ((4450, 2250), (4700, 2600), (5000, 2700), (5250, 3050), (5550, 3200))),
                (1415, ((5550, 3200), (5400, 4000), (5560, 4900), (5350, 5900), (5420, 6900), (5050, 7900), (4750, 8700))))
FLIGHT_WEIGHTS = (9, 5, 2, 1, 6, 1)          # how often each is flown, so the lines differ in width
# (map id, x, y) of the start or the end of a flight route: the name of the flight point there, (English, German)
DEMO_FLIGHT_POINTS = {
    (1414, 5830, 4480): ("Orgrimmar, Durotar", "Orgrimmar, Durotar"),
    (1414, 5150, 5600): ("Crossroads, The Barrens", "Crossroads, Brachland"),
    (1414, 5480, 8300): ("Gadgetzan, Tanaris", "Gadgetzan, Tanaris"),
    (1414, 4950, 4150): ("Sun Rock Retreat, Stonetalon Mountains", "Sonnenfels, Steinkrallengebirge"),
    (1414, 6300, 3700): ("Valormok, Azshara", "Valormok, Azshara"),
    (1415, 4450, 2250): ("Undercity, Tirisfal", "Undercity, Tirisfal"),
    (1415, 5550, 3200): ("Hammerfall, Arathi", "Hammerfall, Arathi"),
    (1415, 4750, 8700): ("Booty Bay, Stranglethorn", "Beutebucht, Schlingendorntal"),
}


def _way(places, steps=5):
    """The path text "x,y;x,y;..." of a route: a smooth curve through its places (Catmull-Rom), `steps` points from one to the next."""
    ends = (places[0], *places, places[-1])
    points = []
    for a, b, c, d in zip(ends, ends[1:], ends[2:], ends[3:]):
        for s in range(steps):
            u = s / steps
            points.append(tuple(round((2 * b[i] + (c[i] - a[i]) * u + (2 * a[i] - 5 * b[i] + 4 * c[i] - d[i]) * u * u
                                       + (3 * b[i] - a[i] - 3 * c[i] + d[i]) * u ** 3) / 2) for i in (0, 1)))
    return ";".join(f"{x},{y}" for x, y in (*points, places[-1]))


def _route(flight):
    """The key of a route as the addon makes it: the continent, the start and the end."""
    map_id, places = flight
    return "{}:{},{}:{},{}".format(map_id, *places[0], *places[-1])


def _flights_of(n, r):
    """The invented `flights` of one session: {route: count}, empty for some. A generator of its own, as in _zones_of."""
    rng = random.Random(f"flights:{n}:{datetime.fromtimestamp(r['start'])}")          # the local time: the same in every time zone
    flights = {}
    for flight in rng.choices(DEMO_FLIGHTS, FLIGHT_WEIGHTS, k=rng.choice((0, 0, 0, 1))):
        flights[_route(flight)] = flights.get(_route(flight), 0) + 1
    return flights


def _zones_of(n, r):
    """The invented `zones` of one session: its time divided among one to three zones, and what was gathered there. A generator of its own,
    so that the other numbers of the demo stay as they were."""
    rng = random.Random(f"zones:{n}:{r['start']}")
    ids = list(DEMO_ZONES)
    weights = [5 if z in ("m1425", "m1413") else 3 if z in ("m1446", "m1434", "m1440") else 1 for z in ids]
    picked = []
    for _ in range(rng.randint(1, 3)):
        zone = rng.choices(ids, weights)[0]
        if zone not in picked:
            picked.append(zone)
    total, left, afk = r["stop"] - r["start"], r["stop"] - r["start"], r["afk"]
    zones = {}
    for k, zone in enumerate(picked):
        seconds = left if k == len(picked) - 1 else rng.randint(left // 4, left * 3 // 4)
        left -= seconds
        entry = {"time": seconds, "afk": afk * seconds // total}
        gather = {}
        for kind in DEMO_ZONES[zone][5]:
            nodes = seconds // rng.randint(300, 900)
            if nodes and rng.random() < 0.7:
                items = {}
                for _ in range(nodes):
                    item = rng.choice(DEMO_ITEMS[kind])[0]
                    items[item] = items.get(item, 0) + rng.randint(1, 3)
                gather[kind] = {"nodes": nodes, "items": items}
        if gather:
            entry["gather"] = gather
        zones[zone] = entry
    return zones


# Invented movement (StatTrackerMoves, addon 0.6.1) for the pictures of the movement map. The walks are made up; the numbers of the zones are the game's:
# zones walked in that no session names: id: (English, German name, continent, rect on it, outline file id)
MOVE_PLACES = {"m1442": ("Stonetalon Mountains", "Steinkrallengebirge", 1414, (0.3756, 0.5083, 0.4029, 0.5356), 137163),
               "m1444": ("Feralas", "Feralas", 1414, (0.3159, 0.5048, 0.6182, 0.8071), 137141)}
# zone id: (file data ids of its 12 tiles, its place in the world (instance, north, south, west, east) for the minimap or None for the painted
# map, the discovered parts of a painted map as (x, y, width, height, file data id))
MOVE_ART = {
    "m1413": ((8095987, 8095991, 8095992, 8095993, 8095994, 8095995, 8095996, 8095997, 8095998, 8095988, 8095989, 8095990), None,
              ((507, 294, 128, 128, 8096010), (555, 0, 128, 128, 8096000), (419, 63, 128, 128, 8096003), (556, 189, 128, 128, 8096011),
               (498, 119, 256, 128, 8096021), (492, 63, 128, 128, 8096006), (564, 52, 128, 256, 8096004), (341, 537, 128, 128, 8096013),
               (355, 402, 256, 256, 8096005), (340, 234, 256, 256, 8095985), (335, 462, 256, 128, 8095999), (431, 118, 256, 256, 8096015),
               (384, 115, 128, 128, 8096017), (412, 0, 128, 128, 8096019), (456, 0, 256, 128, 8096020), (306, 130, 128, 128, 8096007),
               (317, 29, 256, 256, 8096016), (527, 307, 256, 128, 8096009), (365, 350, 256, 128, 8096002), (365, 177, 256, 256, 8096008),
               (581, 247, 128, 128, 8096018), (481, 211, 256, 128, 8096014), (431, 479, 128, 128, 8095986))),
    "m1444": ((8078747, 8078751, 8078752, 8078753, 8078754, 8078755, 8078756, 8078757, 8078758, 8078748, 8078749, 8078750),
              (1, -2366.67, -7000.0, 5441.67, -1508.33), ()),
}
# (character, zone, way of the addon, the places walked in 1/1000 of the zone, how often)
DEMO_WALKS = (
    ("Mirella-Dawnspire", "m1444", "mount", ((760, 430), (690, 460), (610, 440), (540, 470), (470, 450), (390, 500), (310, 470)), 6),
    ("Mirella-Dawnspire", "m1444", "foot", ((540, 470), (560, 530), (530, 580), (480, 560), (500, 500)), 3),
    ("Thalrin-Sunhaven", "m1444", "mount", ((540, 470), (545, 560), (575, 650), (550, 740), (560, 830)), 4),
    ("Selwyn-Moonvale", "m1444", "form3", ((310, 470), (330, 380), (400, 330), (480, 300), (560, 340), (610, 440)), 2),
    ("Selwyn-Moonvale", "m1444", "form5", ((740, 420), (770, 360), (810, 340), (840, 390), (800, 440), (760, 430)), 3),
    ("Selwyn-Moonvale", "m1444", "foot", ((760, 430), (770, 480), (735, 500)), 4),
    ("Selwyn-Moonvale", "m1444", "form1", ((575, 650), (640, 680), (690, 640), (720, 690)), 1),
    ("Mirella-Dawnspire", "m1413", "mount", ((520, 130), (510, 250), (515, 330), (500, 450), (450, 550), (440, 690), (430, 820)), 5),
    ("Mirella-Dawnspire", "m1413", "mount", ((510, 250), (580, 320), (630, 370)), 2),
    ("Mirella-Dawnspire", "m1413", "foot", ((500, 450), (560, 470), (580, 540), (520, 560), (450, 550)), 1),
    ("Thalrin-Sunhaven", "m1413", "mount", ((515, 300), (580, 320), (630, 370)), 6),
    ("Selwyn-Moonvale", "m1413", "form3", ((510, 250), (440, 230), (400, 180), (430, 120), (520, 130)), 2),
    ("Selwyn-Moonvale", "m1413", "foot", ((500, 450), (560, 470), (580, 540), (520, 560), (450, 550)), 2),
)
GRID, ROWS = 200, 133


def _walk_cells(places):
    """The cells ((column, row), in order, each once) along a smooth way through `places`."""
    points = [tuple(int(n) for n in spot.split(",")) for spot in _way(places, 12).split(";")]
    cells = []
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        for s in range(8):
            cell = (int((x0 + (x1 - x0) * s / 8) / 1000 * GRID), int((y0 + (y1 - y0) * s / 8) / 1000 * ROWS))
            if cell not in cells:
                cells.append(cell)
    return cells


def _moves_lines():
    """The variable StatTrackerMoves. The walks are not tied to a snapshot: every file of a run holds the same."""
    chars = {}
    for key, zone, way, places, times in DEMO_WALKS:
        cells = chars.setdefault(key, {}).setdefault(f"{zone}:{GRID}x{ROWS}", {}).setdefault(way, {})
        for cell in _walk_cells(places):
            cells[cell] = cells.get(cell, 0) + times
    out = ["StatTrackerMoves = {", '\t["version"] = 1,', '\t["source"] = "demo",', '\t["chars"] = {']
    for key, zones in chars.items():
        text = {zone: {way: ";".join(f"{c},{r},{n}" for (c, r), n in cells.items()) for way, cells in ways.items()}
                for zone, ways in zones.items()}
        out.append(f"\t\t[{_lua_str(key)}] = {_lua_value(text)},")
    out += ["\t},", '\t["art"] = {']
    for zone, (tiles, world, parts) in MOVE_ART.items():
        art = {"width": 1002, "height": 668, "tileWidth": 256, "tileHeight": 256, "tiles": list(tiles)}
        if world:
            art["world"] = dict(zip(("instance", "north", "south", "west", "east"), world))
        if parts:
            art["explored"] = {f"{x}:{y}:{w}:{h}": {"x": x, "y": y, "w": w, "h": h, "files": [f]} for x, y, w, h, f in parts}
        out.append(f"\t\t[{_lua_str(zone)}] = {_lua_value(art)},")
    return out + ["\t},", "}"]


def _zone_variables(records, i):
    """zoneNames, itemNames, zonePlaces, maps and flightRoutes of the addon for `records`, in language i."""
    used = sorted({z for r in records for z in r["zones"]} | {walk[1] for walk in DEMO_WALKS})
    items = sorted((item, names[i]) for kind in DEMO_ITEMS.values() for item, *names in kind)
    places = {}
    for zone in used:
        _en, _de, map_id, rect, file_id = (DEMO_ZONES.get(zone) or MOVE_PLACES[zone])[:5]
        places[zone] = {"map": map_id, "rect": list(rect)}
        if file_id:
            places[zone]["area"] = {"file": file_id, "texX": 1, "texY": 0.666667, "left": rect[0], "top": rect[2],
                                    "width": round(rect[1] - rect[0], 4), "height": round(rect[3] - rect[2], 4)}
    maps = {map_id: {"name": names[i], "width": 1002, "height": 668, "tileWidth": 256, "tileHeight": 256, "tiles": list(tiles)}
            for map_id, (names, tiles) in DEMO_MAPS.items()}
    tables = (("zoneNames", {z: (DEMO_ZONES.get(z) or MOVE_PLACES[z])[i] for z in used}), ("itemNames", dict(items)), ("zonePlaces", places), ("maps", maps),
              ("flightRoutes", {_route(f): {"map": f[0], "path": _way(f[1]), "from": DEMO_FLIGHT_POINTS[(f[0], *f[1][0])][i],
                                            "to": DEMO_FLIGHT_POINTS[(f[0], *f[1][-1])][i]} for f in DEMO_FLIGHTS}))
    out = []
    for name, table in tables:
        out.append(f'\t["{name}"] = {{')
        out += [f"\t\t[{_lua_str(k) if isinstance(k, str) else k}] = {_lua_value(v)}," for k, v in table.items()]
        out.append("\t},")
    return out


def _session_stats(n, epoch, seconds):
    """The counters of one session at its start and end (quests, creatures, deaths), from a random row of their own: the other figures of the
    sessions stay as they were."""
    rng = random.Random(f"session-stats:{n}:{epoch}")
    return {stat_id: {"start": 1000, "stop": 1000 + round(seconds / 3600 * rng.uniform(low, high))}
            for stat_id, low, high in ((98, 1, 9), (107, 20, 90), (60, 0, 0.9))}


def _sessions(n, c):
    """The invented sessions of character n as the records of the addon, oldest first. They depend only on the character, so the file of an
    earlier snapshot holds the same ones, as far as they had ended by then."""
    rng = random.Random(f"session:{n}")
    last = datetime.strptime(c["at"], "%Y-%m-%d %H:%M:%S")
    count = SESSIONS_BY_CHAR[c["key"]]
    records, money = [], round(c["weight"] * 18000 * 10000) + 250000
    for back in sorted(rng.sample(range(1, SESSION_DAYS), count - 1), reverse=True) + [0]:
        day = last - timedelta(days=back)
        seconds = rng.randint(25 * 60, 170 * 60)
        if back == 0:
            seconds = min(seconds, c["played"])
            start = last - timedelta(seconds=seconds)
        else:
            weekend = day.weekday() >= 5
            hour = rng.choice((10, 11, 13, 14, 15, 17, 19, 20, 20, 21) if weekend else (17, 18, 19, 19, 20, 20, 20, 21, 21, 22))
            start = day.replace(hour=hour, minute=rng.randrange(60), second=rng.randrange(60))
        gained = round(seconds / 3600 * rng.uniform(60, 240) * 10000)
        spent = min(money + gained, round(gained * rng.choice((0.1, 0.3, 0.5, 0.7, 1.6))))
        epoch = int(start.timestamp())
        records.append({"key": c["key"], "start": epoch, "stop": epoch + seconds, "afk": rng.randint(0, seconds // 8),
                        "money": {"start": money, "stop": money + gained - spent, "gained": gained, "spent": spent},
                        "stats": _session_stats(n, epoch, seconds)})
        money += gained - spent
    return records


def _session_lines(k, snapshots, i):
    """The variable StatTrackerSessions as of snapshot k: every session that had ended by the scan of its character."""
    records = []
    for n, c in enumerate(CHARS):
        until = datetime.strptime(_scan_values(c, k, snapshots)[0], "%Y-%m-%d %H:%M:%S").timestamp()
        records += [dict(r, zones=_zones_of(n, r), flights=_flights_of(n, r)) for r in _sessions(n, c) if r["stop"] <= until]
    records.sort(key=lambda r: (r["start"], r["key"]))
    return ["StatTrackerSessions = {", '\t["version"] = 1,', '\t["sessions"] = {',
            *(f"\t\t{_lua_value(r)}," for r in records), "\t},", *_zone_variables(records, i), "}"]


def build_lua(lang, k=None, snapshots=1):
    """The demo SavedVariables file (StatTrackerDB and StatTrackerSessions) for one language: snapshot k (0-based) of `snapshots`,
    by default the final one, which is the single scan of a run without --snapshots."""
    i = LANGS.index(lang)
    k = snapshots - 1 if k is None else k
    meta, stats = _tables(i, k, snapshots)
    out = ["StatTrackerDB = {", '\t["version"] = 4,', '\t["auto"] = true,', '\t["meta"] = {']
    for sid, (name, cat) in meta.items():
        out.append(f'\t\t[{sid}] = {{ ["name"] = {_lua_str(name)}, ["cat"] = {_lua_str(cat)} }},')
    out += ["\t},", '\t["repMeta"] = {']
    out += [f'\t\t[{fid}] = {{ ["name"] = {_lua_str(names[i])} }},' for fid, _kind, _aw, *names in REP_DEMO]
    out += ["\t},", '\t["chars"] = {']
    for n, (c, values) in enumerate(zip(CHARS, stats)):
        at, epoch, level, played, level_played = _scan_values(c, k, snapshots)
        out += [f'\t\t[{_lua_str(c["key"])}] = {{',
                f'\t\t\t["scannedAt"] = {_lua_str(at)}, ["scannedEpoch"] = {epoch},',
                f'\t\t\t["class"] = {_lua_str(c["cls"][i])}, ["level"] = {level}, '
                f'["faction"] = {_lua_str(c["faction"][i])},',
                f'\t\t\t["classFile"] = {_lua_str(c["cls_file"])}, ["race"] = {_lua_str(c["race"][i])}, '
                f'["raceFile"] = {_lua_str(c["race_file"])},',
                '\t\t\t["stats"] = {']
        out += [f"\t\t\t\t[{sid}] = {_lua_str(text)}," for sid, text in values.items()]
        out += ["\t\t\t},",
                f'\t\t\t["playedTotal"] = {played}, ["playedLevel"] = {level_played},',
                *_gear_lines(c, i, snapshots - 1 - k),
                *_rep_lines(n),
                "\t\t},"]
    out += ["\t},", "}", *_session_lines(k, snapshots, i), *_moves_lines(), ""]
    return "\n".join(out)


def payload_of(html):
    """The data a written stats page carries (what the page hands to the program when it is shown in the window)."""
    return json.loads(re.search(r"const DATA = (.*?);\s*const \$ =", html, re.S).group(1).replace("<\\/", "</"))


def _shot_page(payload, view, scratch):
    """The page written from `view` (outputs.write_html), as a copy for a screenshot: without the call that locks the controls of a page that has no
    connection to the program (a picture should look like the page in the window)."""
    outputs.write_html(payload, scratch, view)
    text = Path(scratch).read_text(encoding="utf-8")
    Path(scratch).unlink()
    assert "  STT.start();\n" in text, "template changed: adjust _shot_page"
    return text.replace("  STT.start();\n", "", 1)


def _opened(html, marker):
    """The block that starts with `marker` (a <details ...> tag) opened."""
    assert html.count(marker) == 1, f"template changed: adjust shot_variants ({marker})"
    return html.replace(marker, marker[:-1] + " open>", 1)


def shot_variants(html, scratch):
    """The screenshot pages made from the generated one: {file name: html}. Only these copies are changed; the real page and the template are not.
    `scratch` is a path for a file that is written and removed again."""
    payload = payload_of(html)
    stats = _shot_page(payload, View(payload), scratch)
    rates = _opened(stats, '<details class="rates" id="rates">')
    view = View(payload)
    view.select([c["key"] for c in payload["chars"] if c["key"] != COMPARE_OFF])
    layout.dispatch(view, 8, "sort", {"key": COMPARE_SORT, "controls": {}})
    compare = _shot_page(payload, view, scratch)
    view = View(payload)
    layout.dispatch(view, 2, "by", {"value": "faction", "controls": {}})
    for stat, agg in GROUP_EXTRAS:
        layout.dispatch(view, 2, "add", {"controls": {"xstat": stat, "xagg": agg}})
    groups = _opened(_shot_page(payload, view, scratch), '<details class="rates groups" id="groups">')
    sessions = _opened(_opened(stats, '<details class="rates" id="sessions">'), '<details class="rates" id="heat">')
    shots = {"shot-stats.html": stats, "shot-rates.html": rates, "shot-compare.html": compare, "shot-groups.html": groups,
             "shot-sessions.html": sessions}
    if payload.get("zones"):
        shots["shot-zones.html"] = _opened(stats, '<details class="rates" id="zones">')
        flown = stats.replace('id="mapm_time" checked>', 'id="mapm_time">').replace('id="mapm_both">', 'id="mapm_both" checked>')
        shots["shot-map.html"] = _opened(flown, '<details class="rates" id="map">')
    if payload.get("recent"):                                  # only with two scans (--snapshots)
        shots["shot-recent.html"] = _opened(stats, '<details class="rates" id="recent">')
    return shots


def history_shot(html, js=HISTORY_JS):
    """The history page of one character with `js` run after init(): by default four statistics picked, as
    an index (a copy for the screenshot, the page itself is not touched)."""
    tail = "init();\n</script>"
    i = html.rindex(tail)
    return html[:i] + f"init();\n{js}\n</script>" + html[i + len(tail):]


def _import(args, show_all):
    """One normal import. The output is shown only for the last of several (and any warning)."""
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        stat_parser.main(args)
    for line in buf.getvalue().splitlines():
        if show_all or line.startswith(("WARNING", "WARNUNG")):
            print(line)


def make(out_dir, lang, snapshots=1, game=None, maps=None):
    """Writes the demo for one language into <out_dir>/<lang>/ and returns that folder. With snapshots > 1
    the characters get that many scans, imported one after the other, and the history pages, which show
    invented placeholder tiles for the items; with `game` = (WoW folder, product) they show the pictures of the
    game for GAME_ICON_IDS instead, read from that installation into <out_dir>/<lang>/icons/."""
    folder = Path(out_dir) / lang
    folder.mkdir(parents=True, exist_ok=True)
    lua = folder / "StatTracker.lua"
    db = folder / "demo.db"
    history = folder / "history"
    icons = folder / "icons"
    if db.exists():
        db.unlink()                     # always from scratch: same input, same pages
    for leftover in (history, icons, folder / "backups"):
        shutil.rmtree(leftover, ignore_errors=True)
    page = folder / "stats.html"
    previous = i18n.get_language()
    base_ids = dict(ICON_IDS)
    i18n.set_language(lang)
    try:
        if snapshots > 1:
            if game:
                ICON_IDS.update(GAME_ICON_IDS)
                read_game_icons(icons, *game)
            else:
                make_placeholder_icons(icons)
        for k in range(snapshots):
            lua.write_text(build_lua(lang, k, snapshots), encoding="utf-8")
            args = ["--input", str(lua), "--db", str(db), "--output", str(page), "--top5", json.dumps(list(DEMO_TOP5))]
            if snapshots > 1:
                args += ["--history-dir", str(history), "--icons-dir", str(icons)]
                if maps and k == snapshots - 1:          # the continents and outlines of the map, from the game version that has them
                    args += ["--game-dir", maps[0], "--product", maps[1]]
            _import(args, show_all=k == snapshots - 1)
    finally:
        i18n.set_language(previous)
        ICON_IDS.clear()
        ICON_IDS.update(base_ids)
    for name, text in shot_variants(page.read_text(encoding="utf-8"), folder / "_shot.html").items():
        (folder / name).write_text(text, encoding="utf-8")
    shot_source = history / stat_history.page_name(HISTORY_CHAR)
    if snapshots > 1 and shot_source.is_file():
        source = shot_source.read_text(encoding="utf-8")
        (history / "shot-history.html").write_text(history_shot(source), encoding="utf-8")
        (history / "shot-balance.html").write_text(history_shot(source, BALANCE_JS), encoding="utf-8")
        (history / "shot-character.html").write_text(history_shot(source, CHARACTER_JS), encoding="utf-8")
    return folder


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", required=True, help="folder for the demo files (outside the repository)")
    ap.add_argument("--lang", choices=LANGS + ("both",), default="both")
    ap.add_argument("--snapshots", type=int, default=1,
                    help=f"scans per character, 1 to {MAX_SNAPSHOTS} (default 1; more also makes the history pages)")
    ap.add_argument("--icons-from-game", metavar="WOW_FOLDER",
                    help="show the pictures of the game instead of placeholder tiles on the history pages: read from this "
                         "WoW installation into <out>/<lang>/icons/ (needs --snapshots 2 or more; keep --out outside the repository)")
    ap.add_argument("--product", default="wow", help="the product of the game version in .build.info (default wow)")
    ap.add_argument("--maps-from-game", metavar="WOW_FOLDER",
                    help="draw the continents of the map block: their pictures and the outlines of the zones are read from this WoW "
                         "installation into <out>/<lang>/maps/ (needs --snapshots 2 or more; keep --out outside the repository)")
    ap.add_argument("--maps-product", default="wowf", help="the product of that game version in .build.info (default wowf, WoW Forever)")
    a = ap.parse_args(argv)
    if not 1 <= a.snapshots <= MAX_SNAPSHOTS:
        ap.error(f"--snapshots must be between 1 and {MAX_SNAPSHOTS}")
    if a.icons_from_game and a.snapshots < 2:
        ap.error("--icons-from-game needs --snapshots 2 or more: the pictures are for the history pages")
    if a.maps_from_game and a.snapshots < 2:
        ap.error("--maps-from-game needs --snapshots 2 or more")
    game = (a.icons_from_game, a.product) if a.icons_from_game else None
    maps = (a.maps_from_game, a.maps_product) if a.maps_from_game else None
    for lang in (LANGS if a.lang == "both" else (a.lang,)):
        print(make(a.out, lang, a.snapshots, game, maps))


if __name__ == "__main__":
    main()
