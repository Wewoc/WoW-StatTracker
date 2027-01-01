#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
# config.py
# StatTracker - the one reader/writer of data/config.json (single owner).
#
#   language          "de" | "en"        (first start: the Windows UI language)
#   enabled_variants  ["_retail_", ...]  game versions offered in the GUI; default: Retail only
#   wow_dir           WoW main folder (the one containing _retail_ ...)
#   variant           last selected game version
#   accounts          {variant: account folder name}
#   check_updates     look for a new release at start (needs REPO_CONFIRMED)
#   read_icons        when importing, read the item icons of the stored equipment from the game files
#                     of the WoW installation (default on; off = icons already in data/ are still shown)
#   active_theme      number of the colour scheme of the window (core/theme.py; default 1, unknown numbers fall back)
#   group_presets     the presets of the Groups block of the stats page: [{name, by, off: [figure ids], extras: [{id, agg}]}];
#                     only the shape is checked here (what a preset may name is checked when it is applied)
#   goals             the personal goals of the stats page per game version: {variant: [{kind, stat, char, faction, target, days}]} (rules/goal_rules.py);
#                     no fixed number of goals
#   top5              the tiles of the Top 5 block at the top of the stats page, per game version: {variant: [{stat: statistic id,
#                     agg: "sum"|"avg"|"max", by: "all"|"class"|"race"|"faction"|"realm"|"char", value: the scope as text, "" for all}]},
#                     at most TOP5_MAX per version; only the shape is checked here (tile_rules and the block know what a tile may name); a version
#                     without tiles has no entry (no block). A plain list (the form before the tiles were kept per game version) is read as the
#                     tiles of Retail: its statistic ids come from Retail
#   char_rules        the rules that keep characters out of the outputs, per game version: {variant: [{type: text, value: text, for: [texts]}]},
#                     at most CHAR_RULES_MAX per version; "for" (the outputs a rule applies to) is left out when it is missing or no list; only the
#                     shape is checked here (rules/char_rules.py knows the types and targets); a version without rules has no entry
#   bank_chars        the bank characters per game version: still shown, left out where zones are compared
#   char_blacklist    the characters that were deleted from the database of a game version and that the import does not read again:
#                     {variant: ["Name-Realm", ...]}, at most CHAR_BLACKLIST_MAX per version, no key twice; a version with none has no entry
#   ai_chat           the Chat tab is switched on (default off; while off no model server is asked)
#   ai_model          the model chosen there: {"provider": "ollama"|"magnitude", "name": text}, or {}
#   ai_scope          the game version the chat looks into: a folder name, "both", or "" (the version chosen in the window)
#   ai_server         other programs may ask the statistics through "StatTracker.exe --mcp" (default off)
#   ai_ports          {provider: port} where a model server listens on another port than its usual one (no field in the window)

import json
import os
import time
import re
import sys

from core import paths, theme

LANGUAGES = ("de", "en")
DEFAULT_VARIANT = "_retail_"
VARIANT_RE = re.compile(r"_.+_")
PRESET_NAME_MAX = 40       # longest name of a preset of the Groups block
PRESETS_MAX = 100          # a longer list is not one a person made
TOP5_MAX = 5               # tiles of the Top 5 block
CHAR_RULES_MAX = 500       # rules per game version; a longer list is not one a person made
CHAR_BLACKLIST_MAX = 5000  # deleted characters per game version
AI_PROVIDERS = ("ollama", "magnitude")    # the model servers the chat knows (core/local_llm.PORTS)


def config_path():
    return paths.data_dir() / "config.json"


def default_language() -> str:
    """German if the Windows UI language is German, otherwise English."""
    if sys.platform == "win32":
        try:
            import ctypes
            lang_id = ctypes.windll.kernel32.GetUserDefaultUILanguage()
            if (lang_id & 0x3FF) == 0x07:  # LANG_GERMAN
                return "de"
        except (AttributeError, OSError):
            pass
    return "en"


def defaults() -> dict:
    return {
        "language": default_language(),
        "enabled_variants": [DEFAULT_VARIANT],
        "wow_dir": "",
        "variant": DEFAULT_VARIANT,
        "accounts": {},
        "check_updates": True,
        "read_icons": True,
        "active_theme": theme.DEFAULT_THEME,
        "group_presets": [],
        "top5": {},
        "goals": {},
        "char_rules": {},
        "char_blacklist": {},
        "bank_chars": {},
        "ai_chat": False,
        "ai_server": False,
        "ai_model": {},
        "ai_scope": "",
        "ai_ports": {},
    }


def _is_int(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def clean_presets(raw) -> list:
    """The presets of the Groups block that are shaped like one: a unique name of 1 to PRESET_NAME_MAX characters, a grouping
    (text), the ids of the figures unticked (texts) and the statistics added ({"id": whole number >= 0, "agg": text}). Whatever
    is not shaped like that is dropped; at most PRESETS_MAX are kept."""
    if not isinstance(raw, list):
        return []
    names, clean = set(), []
    for item in raw:
        if not isinstance(item, dict):
            continue
        name, by, off, extras = item.get("name"), item.get("by"), item.get("off"), item.get("extras")
        if not (isinstance(name, str) and 0 < len(name) <= PRESET_NAME_MAX and name not in names and isinstance(by, str)
                and isinstance(off, list) and isinstance(extras, list)):
            continue
        names.add(name)
        clean.append({"name": name, "by": by, "off": [i for i in off if isinstance(i, str)],
                      "extras": [{"id": e["id"], "agg": e["agg"]} for e in extras
                                 if isinstance(e, dict) and _is_int(e.get("id")) and e["id"] >= 0 and isinstance(e.get("agg"), str)]})
    return clean[:PRESETS_MAX]


GOAL_KINDS = ("stat", "played", "level", "gold")


def clean_top5(raw) -> list:
    """The tiles of the Top 5 block that are shaped like one: a statistic (whole number), a function, a scope and its value (texts; the value
    may be empty). Whatever is not shaped like that is dropped; at most TOP5_MAX are kept, in their order."""
    if not isinstance(raw, list):
        return []
    clean = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        stat, agg, by, value = item.get("stat"), item.get("agg"), item.get("by"), item.get("value", "")
        if _is_int(stat) and isinstance(agg, str) and isinstance(by, str) and isinstance(value, str):
            clean.append({"stat": stat, "agg": agg, "by": by, "value": value})
    return clean[:TOP5_MAX]


def clean_top5_by_variant(raw) -> dict:
    """The tiles per game version (clean_top5 for each): only entries whose key is a game version folder name and that keep a tile. A plain list is the
    old form (one list for every game version): it becomes the tiles of Retail, whose statistic ids it was made with."""
    if isinstance(raw, list):
        raw = {DEFAULT_VARIANT: raw}
    if not isinstance(raw, dict):
        return {}
    clean = {}
    for variant, tiles in raw.items():
        if isinstance(variant, str) and VARIANT_RE.fullmatch(variant):
            tiles = clean_top5(tiles)
            if tiles:
                clean[variant] = tiles
    return clean


def clean_goals(raw) -> list:
    """The personal goals that are shaped like one: a kind, a target above 0, the days of the period (1 to 365), the character ("" = the
    account), for a statistic its number and, for a goal of one faction instead of the account, that faction. Whatever is not shaped like that is dropped; their number is not limited."""
    if not isinstance(raw, list):
        return []
    clean = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        kind, stat, char, target, days = (item.get(k) for k in ("kind", "stat", "char", "target", "days"))
        if not (kind in GOAL_KINDS and isinstance(char, str) and _is_int(days) and 1 <= days <= 365
                and (_is_int(target) or isinstance(target, float)) and 0 < target < 10 ** 18 and (kind != "stat" or _is_int(stat))):
            continue
        goal = {"kind": kind, "char": char, "target": target, "days": days}
        if kind == "stat":
            goal["stat"] = stat
        faction = item.get("faction")
        if not char and isinstance(faction, str) and faction:
            goal["faction"] = faction
        clean.append(goal)
    return clean


def clean_goals_by_variant(raw) -> dict:
    """clean_goals for every game version that keeps a goal."""
    if not isinstance(raw, dict):
        return {}
    clean = {variant: clean_goals(goals) for variant, goals in raw.items() if isinstance(variant, str) and VARIANT_RE.fullmatch(variant)}
    return {variant: goals for variant, goals in clean.items() if goals}


def clean_rule_list(raw) -> list:
    """The rules of one game version that are shaped like one: a type and a value (texts, the value must be there: an empty one is a value, a missing
    one is not), and, when it is a list, "for" with the texts in it. Whatever is not shaped like that is dropped; at most CHAR_RULES_MAX are kept,
    in their order."""
    if not isinstance(raw, list):
        return []
    clean = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        kind, value, targets = item.get("type"), item.get("value"), item.get("for")
        if not (isinstance(kind, str) and isinstance(value, str)):
            continue
        rule = {"type": kind, "value": value}
        if isinstance(targets, list):
            rule["for"] = [x for x in targets if isinstance(x, str)]
        clean.append(rule)
    return clean[:CHAR_RULES_MAX]


def clean_char_rules(raw) -> dict:
    """The rules per game version (clean_rule_list for each): only entries whose key is a game version folder name and that keep at least one rule."""
    if not isinstance(raw, dict):
        return {}
    clean = {}
    for variant, rules in raw.items():
        if isinstance(variant, str) and VARIANT_RE.fullmatch(variant):
            rules = clean_rule_list(rules)
            if rules:
                clean[variant] = rules
    return clean


def clean_key_list(raw) -> list:
    """A list of character keys: the texts that are not empty, each once, in their order; at most CHAR_BLACKLIST_MAX. Anything else gives none."""
    if not isinstance(raw, list):
        return []
    return list(dict.fromkeys(key for key in raw if isinstance(key, str) and key))[:CHAR_BLACKLIST_MAX]


def clean_char_blacklist(raw) -> dict:
    """The deleted characters per game version (clean_key_list for each): only entries whose key is a game version folder name and that keep a character."""
    if not isinstance(raw, dict):
        return {}
    clean = {}
    for variant, keys in raw.items():
        if isinstance(variant, str) and VARIANT_RE.fullmatch(variant):
            keys = clean_key_list(keys)
            if keys:
                clean[variant] = keys
    return clean


def _sanitize(raw: dict) -> dict:
    cfg = defaults()
    if raw.get("language") in LANGUAGES:
        cfg["language"] = raw["language"]
    variants = raw.get("enabled_variants")
    if isinstance(variants, list):
        clean = [v for v in variants if isinstance(v, str) and VARIANT_RE.fullmatch(v)]
        if clean:
            cfg["enabled_variants"] = list(dict.fromkeys(clean))
    if isinstance(raw.get("wow_dir"), str):
        cfg["wow_dir"] = raw["wow_dir"]
    if isinstance(raw.get("variant"), str):
        cfg["variant"] = raw["variant"]
    if isinstance(raw.get("accounts"), dict):
        cfg["accounts"] = {k: v for k, v in raw["accounts"].items()
                           if isinstance(k, str) and isinstance(v, str)}
    if isinstance(raw.get("check_updates"), bool):
        cfg["check_updates"] = raw["check_updates"]
    if isinstance(raw.get("read_icons"), bool):
        cfg["read_icons"] = raw["read_icons"]
    if theme.is_known(raw.get("active_theme")):
        cfg["active_theme"] = raw["active_theme"]
    cfg["group_presets"] = clean_presets(raw.get("group_presets"))
    cfg["top5"] = clean_top5_by_variant(raw.get("top5"))
    cfg["goals"] = clean_goals_by_variant(raw.get("goals"))
    cfg["char_rules"] = clean_char_rules(raw.get("char_rules"))
    cfg["char_blacklist"] = clean_char_blacklist(raw.get("char_blacklist"))
    cfg["bank_chars"] = clean_char_blacklist(raw.get("bank_chars"))          # the same shape: keys per game version
    if isinstance(raw.get("ai_chat"), bool):
        cfg["ai_chat"] = raw["ai_chat"]
    if isinstance(raw.get("ai_server"), bool):
        cfg["ai_server"] = raw["ai_server"]
    model = raw.get("ai_model")
    if isinstance(model, dict) and model.get("provider") in AI_PROVIDERS and isinstance(model.get("name"), str):
        cfg["ai_model"] = {"provider": model["provider"], "name": model["name"]}
    scope = raw.get("ai_scope")
    if isinstance(scope, str) and (scope == "both" or VARIANT_RE.fullmatch(scope)):
        cfg["ai_scope"] = scope
    ports = raw.get("ai_ports")
    if isinstance(ports, dict):
        cfg["ai_ports"] = {k: v for k, v in ports.items() if k in AI_PROVIDERS and _is_int(v) and 0 < v < 65536}
    return cfg


def _read(path):
    """The cleaned settings of the file; raises OSError or ValueError if it cannot be read."""
    raw = json.loads(path.read_text(encoding="utf-8-sig"))      # -sig: a file saved with a BOM (some editors) is still fine
    if not isinstance(raw, dict):
        raise ValueError("not a JSON object")
    return _sanitize(raw)


def read_only():
    """The settings for a reader that must change nothing (the server for other programs): a missing file gives the
    defaults, an unreadable one raises OSError or ValueError and stays where it is."""
    path = config_path()
    return _read(path) if path.is_file() else defaults()


def load():
    """Returns (config, warning). A missing file gives the defaults and no warning.
    An unreadable/corrupt file is moved to config.json.broken (never silently
    overwritten) and reported via `warning`."""
    path = config_path()
    if not path.is_file():
        return defaults(), None
    try:
        return _read(path), None
    except (OSError, ValueError) as exc:
        broken = path.with_name(path.name + ".broken")
        try:
            os.replace(path, broken)
        except OSError:
            broken = path
        return defaults(), f"{path.name}: {exc} -> {broken.name}"


def save(cfg: dict) -> None:
    """Atomic write (temp file + replace); raises OSError on failure."""
    path = config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")
    for attempt in range(10):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:          # Windows: the file is open in a reader (the server) for a moment
            if attempt == 9:
                raise
            time.sleep(0.05)
