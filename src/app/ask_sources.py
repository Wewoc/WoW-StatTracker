#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
# ask_sources.py
# StatTracker - which databases and hiding rules the tools of ask/ get, the same for the Chat tab and for the server for other
# programs. Needs ask/access and game/wow_install.

from ask import access
from game import wow_install


def version_name(variant):
    """'_retail_' -> 'Retail': how a game version is named to the player and to the model."""
    return variant.strip("_").replace("_", " ").title()


def variant_order(variants):
    """Retail first."""
    return sorted(variants, key=lambda name: (name != wow_install.DEFAULT_VARIANT, name))


def build(cfg, variants):
    """access.Source for each of `variants` that has a database, with the character rules of the settings."""
    sources = []
    for variant in variants:
        db_path = wow_install.out_files(variant)[0]
        if db_path.is_file():
            sources.append(access.Source(version_name(variant), db_path, tuple(cfg["char_rules"].get(variant, [])),
                                         tuple(cfg["char_blacklist"].get(variant, []))))
    return sources
