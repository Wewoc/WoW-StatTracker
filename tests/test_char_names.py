# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
# rules/char_names.py: how a character is shown ("Name / Realm"); the key is only split for the text, never changed. Also that the pages and the history pages
# carry the label and that a payload made by hand without one still shows the key.

import pytest

from pages.blocks import char_picker, rates, stat_table
from pages.blocks.markup import label
from rules import char_names


@pytest.mark.parametrize("key, name, realm, shown", [
    ("Catless-CAMWOW EU4 Realm 3 PvE", "Catless", "CAMWOW EU4 Realm 3 PvE", "Catless / CAMWOW EU4 Realm 3 PvE"),
    ("Alice-Realm", "Alice", "Realm", "Alice / Realm"),
    ("Name-Realm-With-Dashes", "Name", "Realm-With-Dashes", "Name / Realm-With-Dashes"),     # split at the FIRST "-": a realm name can have one
    ("NoRealm", "NoRealm", "", "NoRealm"),
    ("-Realm", "-Realm", "", "-Realm"),                                                        # nothing before the dash: nothing is split
    ("Name-", "Name-", "", "Name"),                                                            # a client without a realm name: shown without the dash, split_key keeps it whole
    ("Name--", "Name", "-", "Name / -"),                                                       # only a key that ENDS in the first dash loses it
    ("-", "-", "", "-"),
    ("", "", "", ""),
])
def test_a_key_is_split_at_the_first_dash_and_shown_as_name_and_realm(key, name, realm, shown):
    assert char_names.split_key(key) == (name, realm)
    assert char_names.display(key) == shown


@pytest.mark.parametrize("key, surname, shown", [
    ("Catless-CAMWOW EU4 Realm 3 PvE", "Everbeen", "Catless Everbeen / CAMWOW EU4 Realm 3 PvE"),
    ("Catless-CAMWOW EU4 Realm 3 PvE", None, "Catless / CAMWOW EU4 Realm 3 PvE"),
    ("Catless-CAMWOW EU4 Realm 3 PvE", "", "Catless / CAMWOW EU4 Realm 3 PvE"),
    ("Catless-CAMWOW EU4 Realm 3 PvE", "  ", "Catless / CAMWOW EU4 Realm 3 PvE"),
    ("Catless-CAMWOW EU4 Realm 3 PvE", 5, "Catless / CAMWOW EU4 Realm 3 PvE"),            # not a text: no surname
    ("NoRealm", "Everbeen", "NoRealm Everbeen"),
    ("Catless-", "Everbeen", "Catless Everbeen"),                                              # WoW Forever, no realm: no dash between name and surname
    ("Catless-", None, "Catless"),
    ("-", "Everbeen", "- Everbeen"),                                                           # nothing before the dash: nothing is changed
])
def test_the_surname_of_the_newest_scan_follows_the_name(key, surname, shown):
    assert char_names.display(key, surname) == shown


def test_the_separator_is_one_place():
    assert char_names.SEPARATOR == " / " and char_names.display("A-B") == "A" + char_names.SEPARATOR + "B"


def test_the_pages_label_a_key_without_a_realm_with_the_name_and_surname_and_keep_the_key(tmp_path):
    from pages import page_payload, stat_history
    from store import db_schema, importer
    conn = db_schema.init_db(tmp_path / "wow_stats.db")
    try:
        scan = {"scannedAt": "2026-12-02 10:00:00", "stats": {1: "5"}, "surname": "Everbeen", "level": 34}
        scan2 = dict(scan, scannedAt="2026-12-03 10:00:00")
        importer.import_data(conn, {"meta": {1: {"name": "x", "cat": "y"}}, "chars": {"Catless-": scan2}, "history": {"Catless-": {1: scan}}})
        (char,) = page_payload.build_payload(conn, "en")["chars"]
        assert (char["key"], char["label"]) == ("Catless-", "Catless Everbeen")
        assert stat_history.build_history(conn, "Catless-")["char"]["label"] == "Catless Everbeen"
    finally:
        conn.close()


def test_a_block_shows_the_label_and_keeps_the_key_as_the_data():
    payload = {"chars": [{"key": "Alice-Realm", "label": "Alice / Realm", "class": "Mage", "level": 80}], "ui": {}}
    html = char_picker.render(payload)
    assert "Alice / Realm</label>" in html and 'data-name="Alice-Realm"' in html and 'id="chk_Alice-Realm"' in html
    assert 'data-key="Alice-Realm">Alice / Realm' in stat_table._head(payload, payload["chars"])


def test_a_payload_made_by_hand_without_a_label_shows_the_key():
    char = {"key": "Alice-Realm"}
    assert label(char) == "Alice-Realm" and label({"key": "A-B", "label": ""}) == "A-B"
    assert "Alice-Realm</label>" in char_picker.render({"chars": [char], "ui": {}})


def test_a_character_is_tracked_since_its_oldest_scan_with_the_level_of_that_scan(tmp_path):
    from pages import page_payload
    from store import db_schema, importer
    conn = db_schema.init_db(tmp_path / "wow_stats.db")
    try:
        def scan(day, level=None):
            entry = {"scannedAt": f"2026-12-{day} 10:00:00", "stats": {1: "5"}}
            if level:
                entry["level"] = level
            return entry
        importer.import_data(conn, {"meta": {1: {"name": "x", "cat": "y"}}, "chars": {"A-B": scan("03", 34), "C-D": scan("05", 9)},
                                    "history": {"A-B": {1: scan("01", 32), 2: scan("02", 33)}, "C-D": {1: scan("04")}}})
        chars = {c["key"]: (c["since"], c["since_level"], c["level"]) for c in page_payload.build_payload(conn, "en")["chars"]}
        assert chars == {"A-B": ("2026-12-01", 32, 34), "C-D": ("2026-12-04", None, 9)}
        assert page_payload.build_payload(conn, "de")["ui"]["since_level"] == "Erfasst seit {date}, Stufe {level}"
    finally:
        conn.close()
