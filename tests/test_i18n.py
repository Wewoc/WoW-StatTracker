# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)

import re
import string
from pathlib import Path

import pytest

from core import i18n

SRC = Path(__file__).resolve().parent.parent / "src"
NAME_PREFIXES = ("class_", "race_", "standing_", "slot_", "itemstat_", "track_")
TEMPLATES = ("template.html", "history.html", "movemap.html")          # the pages whose texts come from the html_* keys
BLOCKS = SRC / "pages" / "blocks"                       # the block modules read html_* texts as ui(payload, "name")


def _templates():
    return {name: (SRC / name).read_text(encoding="utf-8") for name in TEMPLATES}


def _block_texts():
    source = "\n".join(p.read_text(encoding="utf-8") for p in sorted(BLOCKS.glob("*.py")))
    return set(re.findall(r'\bui\(\s*\w+\s*,\s*"(\w+)"', source))


def _fields(text):
    return {name for _lit, name, _spec, _conv in string.Formatter().parse(text) if name is not None}


def test_every_key_has_both_languages():
    for key, entry in i18n._STRINGS.items():
        assert set(entry) == {"de", "en"}, key
        assert entry["de"].strip() and entry["en"].strip(), key


def test_placeholders_match_between_languages():
    for key, entry in i18n._STRINGS.items():
        assert _fields(entry["de"]) == _fields(entry["en"]), key


def _code_files():
    return [p for p in SRC.rglob("*.py") if p.name != "i18n.py"]


def test_every_key_used_in_code_exists():
    literal = re.compile(r"""\bt\(\s*f?["']([A-Za-z0-9_{}]+)["']""")
    for path in _code_files():
        for key in literal.findall(path.read_text(encoding="utf-8")):
            if "{" in key:          # dynamic key (f-string), covered by test_dynamic_unit_keys
                continue
            assert key in i18n._STRINGS, f"{path.name}: unknown i18n key {key!r}"


def test_dynamic_unit_keys():
    for code in ("num", "gold", "hours", "text", "mix"):
        assert f"unit_{code}" in i18n._STRINGS


def test_every_key_is_used_somewhere():
    code = "\n".join(p.read_text(encoding="utf-8") for p in _code_files())
    template = "\n".join(_templates().values())
    unused = []
    for key in i18n._STRINGS:
        if key.startswith("html_"):
            if key.startswith("html_movemap_way_") and 'UI["movemap_way_" + w]' in template:     # read by the way of moving
                continue
            if f"UI.{key[len('html_'):]}" not in template and key[len('html_'):] not in _block_texts():
                unused.append(key)
        elif key.startswith("unit_"):
            if 'f"unit_{' not in code:
                unused.append(key)
        elif key.startswith(NAME_PREFIXES):             # class_* / race_* / ...: read through i18n.names(prefix, lang)
            prefix = next(p for p in NAME_PREFIXES if key.startswith(p))
            if f'names("{prefix}"' not in code:
                unused.append(key)
        elif f'"{key}"' not in code:
            unused.append(key)
    assert not unused, f"unused i18n keys: {unused}"


def test_t_formats_and_switches_language():
    i18n.set_language("de")
    assert i18n.t("btn_close") == "Schließen"
    i18n.set_language("en")
    assert i18n.t("btn_close") == "Close"
    assert i18n.t("update_none", version="1.2.3").endswith("(1.2.3).")


def test_unknown_key_is_visible_not_empty():
    assert i18n.t("no_such_key") == "[no_such_key]"


def test_unknown_language_falls_back_to_english():
    i18n.set_language("fr")
    assert i18n.get_language() == "en"


@pytest.mark.parametrize("name", TEMPLATES)
def test_html_strings_cover_the_template(name):
    used = set(re.findall(r"UI\.(\w+)", _templates()[name]))
    for lang in ("de", "en"):
        provided = set(i18n.html_strings(lang))
        assert used <= provided, (name, lang, used - provided)


@pytest.mark.parametrize("lang", ("de", "en"))
def test_html_strings_cover_the_blocks(lang):
    used = _block_texts()
    assert used, "the blocks read no page text at all: is the pattern still right?"
    assert used <= set(i18n.html_strings(lang)), used - set(i18n.html_strings(lang))


CLASS_FILES = {"WARRIOR", "PALADIN", "HUNTER", "ROGUE", "PRIEST", "DEATHKNIGHT", "SHAMAN", "MAGE",
               "WARLOCK", "MONK", "DRUID", "DEMONHUNTER", "EVOKER"}


@pytest.mark.parametrize("lang", ["de", "en"])
def test_names_hold_every_class_and_the_known_races(lang):
    classes, races = i18n.names("class_", lang), i18n.names("race_", lang)
    assert set(classes) == CLASS_FILES                      # the game has exactly these classes
    assert {"Human", "Orc", "NightElf", "Scourge", "BloodElf", "Dracthyr"} <= set(races)
    assert all(v and not v.startswith("[") for v in (*classes.values(), *races.values()))
    assert not any(k in classes or k in races for k in ("", "Mage "))


@pytest.mark.parametrize("key", ["html_groups_hours", "html_groups_gold"])
def test_a_unit_stays_with_its_number_in_the_group_table(key):
    for lang in ("de", "en"):
        text = i18n.raw(key, lang)
        assert text.startswith("{n} ") and " " not in text, (key, lang)      # no-break space, no plain space


SHOWN_SLOTS = {1, 2, 3, *range(5, 18)}                   # the history page leaves out the shirt (4) and the tabard (19)


@pytest.mark.parametrize("lang", ["de", "en"])
def test_equipment_names_cover_what_the_history_page_shows(lang):
    slots, stats, tracks = (i18n.names(p, lang) for p in ("slot_", "itemstat_", "track_"))
    assert set(slots) == {str(n) for n in SHOWN_SLOTS}
    assert {"ITEM_MOD_CRIT_RATING_SHORT", "ITEM_MOD_HASTE_RATING_SHORT", "ITEM_MOD_MASTERY_RATING_SHORT",
            "ITEM_MOD_VERSATILITY", "ITEM_MOD_STAMINA_SHORT", "RESISTANCE0_NAME"} <= set(stats)
    assert set(tracks) == {"971", "972", "973"}
    assert all(v and not v.startswith("[") for v in (*slots.values(), *stats.values(), *tracks.values()))


def test_equipment_names_are_the_games_words():
    de, en = i18n.names("itemstat_", "de"), i18n.names("itemstat_", "en")
    assert de["ITEM_MOD_CR_STURDINESS_SHORT"] == "Unzerstörbar" and en["ITEM_MOD_CR_STURDINESS_SHORT"] == "Indestructible"
    assert de["ITEM_MOD_CRIT_RATING_SHORT"] == "Kritischer Trefferwert"
    assert i18n.names("slot_", "de")["6"] == "Taille" and i18n.names("slot_", "de")["17"] == "Schildhand"


def test_names_are_neutral_and_differ_by_language():
    assert i18n.names("class_", "de")["DRUID"] == "Druide"          # not "Druidin"
    assert i18n.names("class_", "en")["DEATHKNIGHT"] == "Death Knight"
    assert i18n.names("race_", "de")["Scourge"] == "Untoter"


@pytest.mark.parametrize("lang", ["de", "en"])
def test_format_helpers_with_real_fields(lang):
    i18n.set_language(lang)
    # catches a placeholder that t() would silently leave unformatted
    assert "{" not in i18n.t("status_addon_outdated", installed="1", bundled="2")
    assert "{" not in i18n.t("duration_fmt", d=1, h=2, m=3, s=4)
