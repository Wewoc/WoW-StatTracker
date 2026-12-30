# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
# The GitHub Pages landing page (docs/index.html, docs/de/index.html, written by tools/make_site.py): the files are the ones the tool writes,
# every image exists and is used, both languages are complete, search engines get what they need, nothing is loaded from a third party.

import importlib.util
import json
import re
from pathlib import Path

import pytest

from core import app_info

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
PAGES = {"en": (DOCS / "index.html").read_text(encoding="utf-8"), "de": (DOCS / "de" / "index.html").read_text(encoding="utf-8")}
IMAGES = sorted(p.name for p in (DOCS / "images").glob("*.png"))
UP = {"en": "", "de": "../"}
SITE = "https://wewoc.github.io/WoW-StatTracker/"

spec = importlib.util.spec_from_file_location("make_site", ROOT / "tools" / "make_site.py")
make_site = importlib.util.module_from_spec(spec)
spec.loader.exec_module(make_site)


def used(lang):
    return re.findall(r'<img\b[^>]*\bsrc="' + re.escape(UP[lang]) + r'images/([^"]+)"', PAGES[lang])


def test_the_files_are_the_ones_the_tool_writes():
    for name, text in make_site.build().items():
        assert (DOCS / name).read_text(encoding="utf-8") == text, f"{name}: run python tools/make_site.py"


def test_the_version_for_search_engines_is_not_ahead_of_the_app():
    number = lambda text: tuple(map(int, text.split(".")))
    assert number(make_site.RELEASED_VERSION) <= number(app_info.APP_VERSION)


def test_every_referenced_image_exists_and_every_image_is_used():
    referenced = set(used("en")) | set(used("de"))
    assert referenced == set(IMAGES), (referenced ^ set(IMAGES))


@pytest.mark.parametrize("lang", ["en", "de"])
def test_every_page_shows_the_pictures_of_its_language(lang):
    names = used(lang)
    assert names and all(name.endswith(f"-{lang}.png") for name in names)
    other = "de" if lang == "en" else "en"
    assert sorted(n.replace(f"-{lang}.png", f"-{other}.png") for n in names) == sorted(used(other))


@pytest.mark.parametrize("lang", ["en", "de"])
def test_images_have_alt_text_and_their_real_size(lang):
    for tag in re.findall(r"<img\b[^>]*>", PAGES[lang]):
        assert re.search(r'\balt="[^"]{10,}"', tag), tag
        name = re.search(r'images/([^"]+)"', tag).group(1)
        header = (DOCS / "images" / name).read_bytes()[:24]
        real = (int.from_bytes(header[16:20], "big"), int.from_bytes(header[20:24], "big"))
        declared = (int(re.search(r'width="(\d+)"', tag).group(1)), int(re.search(r'height="(\d+)"', tag).group(1)))
        assert real == declared, (name, real, declared)


@pytest.mark.parametrize("lang", ["en", "de"])
def test_search_engines_find_each_language_under_its_own_address(lang):
    page = PAGES[lang]
    own = SITE if lang == "en" else SITE + "de/"
    assert f'<html lang="{lang}">' in page
    assert f'<link rel="canonical" href="{own}">' in page
    for other, address in (("en", SITE), ("de", SITE + "de/"), ("x-default", SITE)):
        assert f'<link rel="alternate" hreflang="{other}" href="{address}">' in page
    assert 50 <= len(re.search(r"<title>([^<]+)</title>", page).group(1)) <= 80
    description = re.search(r'<meta name="description" content="([^"]+)"', page).group(1)
    assert "World" in description and 110 <= len(description) <= 165
    assert page.count("<h1>") == 1 and "World" in re.search(r"<h1>([^<]+)</h1>", page).group(1)
    schema = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', page, re.S).group(1))
    assert schema["@type"] == "SoftwareApplication" and schema["url"] == own
    assert f"<loc>{own}</loc>" in (DOCS / "sitemap.xml").read_text(encoding="utf-8")


@pytest.mark.parametrize("lang", ["en", "de"])
def test_nothing_is_loaded_from_a_third_party(lang):
    page = PAGES[lang]
    loaded = re.findall(r'<(?:img|script|iframe|source|video|audio)\b[^>]*\bsrc="(https?://[^"]+)"', page)
    assert not loaded and "<script src" not in page and 'rel="stylesheet"' not in page
    links = re.findall(r'<a\b[^>]*\bhref="(https?://[^"]+)"', page)
    assert links, "expected the GitHub links"
    allowed = ("https://github.com/Wewoc/WoW-StatTracker", "https://www.curseforge.com/wow/addons/stattracker")
    assert all(u.startswith(allowed) for u in links), links


def test_the_page_says_the_data_is_invented():
    assert "invented demo data" in PAGES["en"] and "erfundene Demodaten" in PAGES["de"]


def test_the_pictures_of_the_game_are_credited_to_blizzard():
    for page in PAGES.values():
        assert page.count("© Blizzard Entertainment") >= 4   # the note, both maps and the Character picture
    assert "Only the item pictures and the maps" in PAGES["en"] and "Nur die Item-Bilder und Karten" in PAGES["de"]
