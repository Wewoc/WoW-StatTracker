#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
"""Picture of the live window of the addon (docs/images/live-en.png and live-de.png): an ILLUSTRATION, not a screenshot of the game.
Developer tool (not part of the release; it needs lupa and PyQt6, so run it with the build venv).

What it does: the real addon files (StatTrackerLive.lua, StatTrackerWindow.lua) run in an embedded Lua against the faked game API of
tests/test_live_lua.py (the one place that fakes it) with INVENTED values of the demo character Mirella-Dawnspire (tools/make_demo.py): a login,
a played-time answer, 47 minutes of play with some kills and gold. The rows (texts, states, order, the title with the version of the .toc) are what
`Live.WindowLines` returns for them, so the words and numbers are those the addon writes. Only the drawing is not the game's: Qt paints a dark frame,
the rows and the corner on a plain background, with a system font. Nothing of a real character or of the game is in the picture.

Two more illustrations of the addon are made the same way: details-<lang>.png (the window behind the button "Details", its rows from
`Details.Table` of StatTrackerDetails.lua over invented zones) and, with --demo, addonmap-<lang>.png (the window behind the button "Map": the grey
continent and the zone outlines that tools/make_demo.py --maps-from-game read into <demo folder>/<lang>/maps/, lit by the same invented zones)
and movement-<lang>.png (the same window showing "Movement" in one zone, with the invented walks of make_demo.DEMO_WALKS).

Usage (from the repository root):
  .venv-build/Scripts/python.exe tools/make_live_shot.py --out <folder>            # live-en.png and live-de.png
  .venv-build/Scripts/python.exe tools/make_live_shot.py --out <folder> --lang de
Then copy the pictures to docs/images/ (the captions and alt texts say "illustration").
"""
import argparse
import os
import re
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
if sys.platform == "win32" and Path(r"C:\Windows\Fonts").is_dir():
    os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "tools"))

from PyQt6.QtCore import QPointF, QRectF, Qt  # noqa: E402
from PyQt6.QtGui import QBrush, QColor, QFont, QGuiApplication, QImage, QLinearGradient, QPainter, QPainterPath, QPen  # noqa: E402

import make_demo  # noqa: E402  (the invented zones and continents)
import test_live_lua as lua_env  # noqa: E402  (the faked game API; importing it needs lupa)
from game import wow_install  # noqa: E402

CHAR_NAME, CHAR_REALM = "Mirella", "Dawnspire"      # the demo character of make_demo.CHARS
LANGS = ("en", "de")
LOCALE = {"en": "enUS", "de": "deDE"}
NAMES = {                                            # the statistic names the game gives (the ids of StatTrackerLive.lua)
    "en": {107: "Creatures killed", 1487: "Total killing blows", 60: "Total deaths", 98: "Quests completed", 328: "Total gold acquired"},
    "de": {107: "Kreaturen getötet", 1487: "Todesstöße insgesamt", 60: "Tode insgesamt", 98: "Quests abgeschlossen", 328: "Erhaltenes Gold insgesamt"},
}

LOGIN = 1_793_000_000                                # the virtual clock of the fake game (seconds)
PLAYED_TOTAL, PLAYED_LEVEL = 2_583_885, 180_871      # what the game answers to /played (the demo character: 29 days 21 hours)
AT_LOGIN = {107: 4139, 1487: 3247, 60: 36, 98: 808}  # invented statistic values at the login ...
NOW_VALUES = {107: 4210, 1487: 3305, 60: 37, 98: 812}   # ... and 47 minutes later
GOLD_AT_LOGIN = (18420, 12, 40)                      # gold, silver, copper of "Total gold acquired" (a coin text in the game)
GOLD_NOW = (18552, 52, 55)
MONEY_AT_LOGIN = 25_120_000                          # copper in the bag
SESSION_MINUTES = 47
LAST_SCAN_HOURS = 3
CLOCK = "21:14:08"
XP_LEVEL, XP_MAX = 34, 41_000                        # level and experience the level needs ...
XP_AT_LOGIN, XP_NOW = 6_200, 24_200                  # ... and the experience at the login and 47 minutes later
SINCE, SINCE_DE, SINCE_LEVEL = "2026-10-03", "03.10.2026", 12     # since when the demo character is tracked
ZONE_NOW = {"en": "The Hinterlands", "de": "Hinterland"}
# the zones of the details window and of the map: (zone id of make_demo.DEMO_ZONES, seconds, AFK seconds, {kind: pieces})
ZONES = (("m1425", 15180, 900, {"herb": 74, "mine": 41, "skin": 58}), ("m1413", 9840, 420, {"herb": 33, "mine": 27, "skin": 36}),
         ("m1434", 7020, 240, {"skin": 25, "fish": 19}), ("m1446", 4440, 120, {"mine": 22, "skin": 11}),
         ("m1420", 3120, 180, {"herb": 18}), ("m1447", 1980, 0, {"herb": 7, "fish": 6}), ("m1454", 1380, 660, {}))
KIND_NAMES = {"en": {"herb": "Herbs", "mine": "Ore", "skin": "Leather", "fish": "Fish"},
              "de": {"herb": "Kraeuter", "mine": "Erz", "skin": "Leder", "fish": "Fisch"}}
BUTTON_H = 24

# the window of StatTrackerWindow.lua: width 340, a row 16 high, 26 above the first row and 18 below the last
WIDTH, ROW_H, TOP, PAD = 340, 16, 26, 18
COLORS = {"HEAD": (255, 209, 0), "LIVE": (255, 255, 255), "SNAPSHOT": (166, 166, 166), "UNKNOWN": (128, 128, 128), "FOOT": (140, 140, 140)}
SCALE = 2                                            # the picture is made at twice the size of the window
MARGIN = 28
_APP = None


def _before(lang):
    names = ", ".join(f"[{i}] = {name!r}".replace("'", '"') for i, name in NAMES[lang].items())
    version = wow_install.toc_version(lua_env.ADDON_DIR / "StatTracker.toc") or "0"
    return f'''
NOW = {LOGIN}
TOC_VERSION = "{version}"
function UnitName() return "{CHAR_NAME}" end
function GetRealmName() return "{CHAR_REALM}" end
XP = {XP_AT_LOGIN}
function UnitLevel() return {XP_LEVEL} end
function UnitXP() return XP end
function UnitXPMax() return {XP_MAX} end
local names = {{ {names} }}
function GetAchievementInfo(id) return id, names[id] end
date = function(format) if format == "%H:%M:%S" then return "{CLOCK}" end if format == "%d.%m.%Y" then return "{SINCE_DE}" end return "{SINCE}" end
StatTrackerDB = {{ version = 5, chars = {{ ["{CHAR_NAME}-{CHAR_REALM}"] = {{ scannedEpoch = {LOGIN - LAST_SCAN_HOURS * 3600}, stats = {{}} }} }} }}
'''


def window_content(lang):
    """(title, rows) of the window after the invented session; rows are dicts with label, value and state."""
    lua = lua_env.start(LOCALE[lang], before=_before(lang), login=False, window=True)
    lua_env.set_stats(lua, {**AT_LOGIN, 328: lua_env.coin(*GOLD_AT_LOGIN)})
    lua.globals().MONEY = MONEY_AT_LOGIN
    lua_env.do_login(lua)
    lua.execute(f'Fire("TIME_PLAYED_MSG", {PLAYED_TOTAL}, {PLAYED_LEVEL})')
    lua.execute("RunTimers(1500)")
    lua_env.set_stats(lua, {**NOW_VALUES, 328: lua_env.coin(*GOLD_NOW)})
    lua.globals().XP = XP_NOW
    lua.globals().MONEY = MONEY_AT_LOGIN + (GOLD_NOW[0] - GOLD_AT_LOGIN[0]) * 10000 + (GOLD_NOW[1] - GOLD_AT_LOGIN[1]) * 100 \
        + (GOLD_NOW[2] - GOLD_AT_LOGIN[2])
    lua.execute(f"RunTimers({SESSION_MINUTES * 60 - 1500})")
    # the zone and the gathering need a map and loot the fake game does not have: the two modules are answered with invented values
    lua.execute(f'''NS.Gather = {{ Now = function() return {{ name = "{ZONE_NOW[lang]}", time = 1680, afk = 60,
        here = {{ herb = 9, mine = 4 }}, total = {{ herb = 14, mine = 9 }}, items = {{}} }} end }}
        NS.Sessions = {{ First = function() return {{ at = 0, level = {SINCE_LEVEL} }} end }}''')
    rows = lua.eval("NS.Live.WindowLines(NS.Live.Values())")
    out = []
    for i in range(1, len(rows) + 1):
        row = rows[i]
        out.append({"label": str(row["label"]), "value": str(row["value"]), "state": str(row["state"])})
    return str(lua.eval("NS.Live.WindowTitle()")), out


def draw(title, rows, path):
    """Paint the window on a plain background and save it as a PNG."""
    global _APP
    if QGuiApplication.instance() is None:
        _APP = QGuiApplication([])           # kept in a variable: an application that is not referenced is deleted at once and the process dies
    height = TOP + len(rows) * ROW_H + PAD + BUTTON_H
    full_w, full_h = WIDTH + 2 * MARGIN, height + 2 * MARGIN
    image = QImage(full_w * SCALE, full_h * SCALE, QImage.Format.Format_ARGB32)
    p = QPainter(image)
    p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
    p.scale(SCALE, SCALE)
    back = QLinearGradient(0, 0, 0, full_h)                  # a plain background, nothing of the game
    back.setColorAt(0, QColor(58, 52, 44))
    back.setColorAt(1, QColor(30, 27, 23))
    p.fillRect(QRectF(0, 0, full_w, full_h), QBrush(back))
    frame = QRectF(MARGIN, MARGIN, WIDTH, height)
    p.setBrush(QColor(8, 8, 10, 235))
    p.setPen(QPen(QColor(120, 120, 120), 1.2))
    p.drawRoundedRect(frame, 5, 5)

    font = QFont("Segoe UI")
    font.setPixelSize(11)
    p.setFont(font)
    p.setPen(QColor(240, 240, 240))
    p.drawText(QPointF(MARGIN + 9, MARGIN + 17), title)
    for n, row in enumerate(rows):
        base = MARGIN + TOP + n * ROW_H
        p.setPen(QColor(*COLORS.get(row["state"], COLORS["LIVE"])))
        box = QRectF(MARGIN + 9, base, WIDTH - 18, ROW_H)
        p.drawText(box, int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), row["label"])
        p.drawText(box, int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), row["value"])
    for n, text in enumerate(("Details", "Karte" if rows[-1]["label"].startswith("Letzter") else "Map")):
        _button(p, QRectF(MARGIN + 8 + n * 96, MARGIN + height - 28, 90, 20), text)
    close = QRectF(MARGIN + WIDTH - 22, MARGIN + 4, 16, 16)     # the close button
    p.setBrush(QColor(150, 70, 20))
    p.setPen(QPen(QColor(230, 150, 60), 1))
    p.drawRoundedRect(close, 3, 3)
    p.setPen(QPen(QColor(255, 235, 200), 1.6))
    p.drawLine(QPointF(close.left() + 4.5, close.top() + 4.5), QPointF(close.right() - 4.5, close.bottom() - 4.5))
    p.drawLine(QPointF(close.left() + 4.5, close.bottom() - 4.5), QPointF(close.right() - 4.5, close.top() + 4.5))
    p.setPen(QPen(QColor(150, 150, 150), 1))                     # the corner that changes the width
    right, bottom = MARGIN + WIDTH - 4, MARGIN + height - 4
    for step in (4, 8, 12):
        p.drawLine(QPointF(right - step, bottom), QPointF(right, bottom - step))
    p.end()
    path.parent.mkdir(parents=True, exist_ok=True)
    if not image.save(str(path), "PNG"):
        raise OSError(f"could not write {path}")
    return image.width(), image.height()


def _button(p, box, text, pressed=False):
    """A button of the game: red with a gold word, grey when it is the choice that is shown."""
    p.setBrush(QColor(70, 70, 70) if pressed else QColor(120, 20, 16))
    p.setPen(QPen(QColor(120, 110, 90), 1))
    p.drawRoundedRect(box, 3, 3)
    p.setPen(QColor(150, 150, 150) if pressed else QColor(255, 209, 0))
    p.drawText(box, int(Qt.AlignmentFlag.AlignCenter), text)


def _window(width, height, title):
    """(image, painter): the plain background and the dark frame of an addon window with its title and close button."""
    global _APP
    if QGuiApplication.instance() is None:
        _APP = QGuiApplication([])
    full_w, full_h = width + 2 * MARGIN, height + 2 * MARGIN
    image = QImage(full_w * SCALE, full_h * SCALE, QImage.Format.Format_ARGB32)
    p = QPainter(image)
    p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing | QPainter.RenderHint.SmoothPixmapTransform)
    p.scale(SCALE, SCALE)
    back = QLinearGradient(0, 0, 0, full_h)
    back.setColorAt(0, QColor(58, 52, 44))
    back.setColorAt(1, QColor(30, 27, 23))
    p.fillRect(QRectF(0, 0, full_w, full_h), QBrush(back))
    p.setBrush(QColor(8, 8, 10, 235))
    p.setPen(QPen(QColor(120, 120, 120), 1.2))
    p.drawRoundedRect(QRectF(MARGIN, MARGIN, width, height), 5, 5)
    font = QFont("Segoe UI")
    font.setPixelSize(11)
    p.setFont(font)
    p.setPen(QColor(255, 209, 0))
    p.drawText(QPointF(MARGIN + 10, MARGIN + 18), title)
    close = QRectF(MARGIN + width - 22, MARGIN + 5, 16, 16)
    p.setBrush(QColor(150, 70, 20))
    p.setPen(QPen(QColor(230, 150, 60), 1))
    p.drawRoundedRect(close, 3, 3)
    p.setPen(QPen(QColor(255, 235, 200), 1.6))
    p.drawLine(QPointF(close.left() + 4.5, close.top() + 4.5), QPointF(close.right() - 4.5, close.bottom() - 4.5))
    p.drawLine(QPointF(close.left() + 4.5, close.bottom() - 4.5), QPointF(close.right() - 4.5, close.top() + 4.5))
    return image, p


def _save(image, p, path):
    p.end()
    path.parent.mkdir(parents=True, exist_ok=True)
    if not image.save(str(path), "PNG"):
        raise OSError(f"could not write {path}")
    return image.width(), image.height()


def details_content(lang):
    """(kinds, sum row, rows) as Details.Table of the addon makes them from the invented zones."""
    lua = lua_env.start(LOCALE[lang], before=_before(lang), login=False, window=True)
    lua_env.do_login(lua)
    i = LANGS.index(lang)
    entries, names = [], []
    for zone, seconds, afk, gathered in ZONES:
        gather = ", ".join(f"{kind} = {{ items = {{ [1] = {n} }} }}" for kind, n in gathered.items())
        entries.append(f'["{zone}"] = {{ time = {seconds}, afk = {afk}, gather = {{ {gather} }} }}')
        names.append(f'["{zone}"] = "{make_demo.DEMO_ZONES[zone][i]}"')
    lua.execute(f'''NS.Sessions = {{ Current = function() return {{ key = "k", start = 0 }} end,
        Overview = function() return {{ since = 0, itemNames = {{}}, zoneNames = {{ {", ".join(names)} }},
                                       zones = {{ {", ".join(entries)} }} }} end }}''')
    lua_env.load(lua, lua_env.ADDON_DIR / "StatTrackerDetails.lua")("StatTracker", lua.globals().NS)
    table = lua.eval("NS.Details.Table(true)")
    kinds = [(str(k["key"]), str(k["label"])) for k in table["kinds"].values()]

    def cells(row):
        return [str(row["name"]), str(row["time"]), str(row["afk"])] + \
               [f'{row["pieces"][key]:.0f}' if row["pieces"][key] else "-" for key, _label in kinds]

    return kinds, cells(table["sum"]), [cells(row) for row in table["rows"].values()]


def draw_details(lang, path):
    """The details window showing everything counted: the sum and one line per zone."""
    kinds, total, rows = details_content(lang)
    widths = [150, 62, 62] + [70] * len(kinds)
    width, height = 20 + sum(widths), 90 + len(rows) * ROW_H + 26
    image, p = _window(width, height, f"StatTracker - Details: {CHAR_NAME}-{CHAR_REALM}")
    _button(p, QRectF(MARGIN + 10, MARGIN + 28, 90, 20), "Gesamt" if lang == "de" else "Total")

    def line(values, top, color):
        x = MARGIN + 10
        p.setPen(QColor(*color))
        for n, (text, w) in enumerate(zip(values, widths)):
            side = Qt.AlignmentFlag.AlignLeft if n == 0 else Qt.AlignmentFlag.AlignRight
            p.drawText(QRectF(x, top, w, ROW_H), int(side | Qt.AlignmentFlag.AlignVCenter), text)
            x += w

    line(["Zone", "Zeit" if lang == "de" else "Time", "AFK"] + [label for _key, label in kinds], MARGIN + 56, (255, 209, 0))
    line(total, MARGIN + 72, (255, 209, 0))
    for n, row in enumerate(rows):
        line(row, MARGIN + 90 + n * ROW_H, (255, 255, 255))
    p.setPen(QColor(150, 150, 150))
    since = ("Gezaehlt seit " + SINCE_DE) if lang == "de" else ("Counted since " + SINCE)
    p.drawText(QPointF(MARGIN + 10, MARGIN + height - 9), since)
    return _save(image, p, path)


def _outline(text):
    """The path of an outline file (M, L and Z, in pixels of the continent picture)."""
    path = QPainterPath()
    path.setFillRule(Qt.FillRule.OddEvenFill)
    for command, x, y in re.findall(r"([MLZ])\s*(-?[\d.]+)?\s*(-?[\d.]+)?", text):
        if command == "Z":
            path.closeSubpath()
        elif command == "M":
            path.moveTo(float(x), float(y))
        else:
            path.lineTo(float(x), float(y))
    return path


def _heat(share):
    """Yellow over orange to red, the colours of the addon and the page."""
    low, high, part = ((255, 236, 90), (255, 140, 20), share * 2) if share <= 0.5 else ((255, 140, 20), (200, 20, 20), share * 2 - 1)
    return QColor(*(round(a + (b - a) * part) for a, b in zip(low, high)))


def draw_map(lang, demo, path, continent=1415):
    """The map window in its dark look: the grey continent, the zones with time lit on it and the invented flight routes over them."""
    maps = Path(demo) / lang / "maps"
    picture = next(iter(sorted(maps.glob(f"map-{continent}-*.png"))), None)
    if picture is None:
        raise SystemExit(f"No map picture in {maps}: run tools/make_demo.py with --maps-from-game first.")
    art = QImage(str(picture))
    scale = min(701.4 / art.width(), 467.6 / art.height())
    map_w, map_h = art.width() * scale, art.height() * scale
    width, height = round(map_w) + 20, round(map_h) + 62
    image, p = _window(width, height, f"StatTracker - {'Karte' if lang == 'de' else 'Map'}: {CHAR_NAME}-{CHAR_REALM}")
    words = ((make_demo.DEMO_MAPS[continent][0][LANGS.index(lang)], 150),) + tuple(
        zip(("Gesamt", "Zeit + Fluege", "Dunkel") if lang == "de" else ("Total", "Time + flights", "Dark"), (80, 110, 80)))
    x = MARGIN + 10
    for text, w in words:
        _button(p, QRectF(x, MARGIN + 28, w, 20), text)
        x += w + 6
    grey = art.convertToFormat(QImage.Format.Format_Grayscale8)
    target = QRectF(MARGIN + 10, MARGIN + 52, map_w, map_h)
    p.drawImage(target, grey)
    p.fillRect(target, QColor(0, 0, 0, 150))                    # the dark look of the addon
    longest = max(seconds for _zone, seconds, _afk, _gather in ZONES)
    p.save()
    p.translate(target.left(), target.top())
    p.scale(scale, scale)
    p.setPen(Qt.PenStyle.NoPen)
    for zone, seconds, _afk, _gather in ZONES:
        _en, _de, map_id, rect, file_id, _kinds = make_demo.DEMO_ZONES[zone]
        if map_id != continent:
            continue
        color = _heat((seconds / longest) ** 0.5)
        color.setAlpha(190)
        p.setBrush(color)
        files = sorted(maps.glob(f"area-{file_id}-*.txt")) if file_id else []
        if files:
            p.drawPath(_outline(files[0].read_text(encoding="ascii")))
        else:
            p.drawEllipse(QPointF((rect[0] + rect[1]) / 2 * art.width(), (rect[2] + rect[3]) / 2 * art.height()), 9, 9)
    p.setBrush(Qt.BrushStyle.NoBrush)
    for (map_id, places), count in zip(make_demo.DEMO_FLIGHTS, make_demo.FLIGHT_WEIGHTS):
        if map_id != continent:
            continue
        spots = [[int(n) / 10000 for n in spot.split(",")] for spot in make_demo._way(places).split(";")]
        way = QPainterPath(QPointF(spots[0][0] * art.width(), spots[0][1] * art.height()))
        for left, top in spots[1:]:
            way.lineTo(left * art.width(), top * art.height())
        p.setPen(QPen(QColor(115, 204, 255), min(2 + (count - 1) * 0.5, 5) / scale))       # as thick as the addon draws it
        p.drawPath(way)
    p.restore()
    return _save(image, p, path)


MOVE_ZONE = "m1413"                                   # the zone of the picture of the movement: the painted map with what is discovered


def draw_movement(lang, demo, path):
    """The map window showing "Movement" in one zone: the painted zone map that the demo run read and the invented ways of the demo character on
    it, yellow (little) to red (much), as blocks like the addon's."""
    pictures = sorted(Path(demo).glob(f"{lang}/maps/zones-*/zone-{MOVE_ZONE}-*.png"))
    if not pictures:
        raise SystemExit(f"No zone picture of {MOVE_ZONE} below {demo}: run tools/make_demo.py with --maps-from-game first.")
    art = QImage(str(pictures[0]))
    map_w, map_h = 701.4, 701.4 * art.height() / art.width()
    width, height = round(map_w) + 20, round(map_h) + 82
    image, p = _window(width, height, f"StatTracker - {'Karte' if lang == 'de' else 'Map'}: {CHAR_NAME}-{CHAR_REALM}")
    name = make_demo.DEMO_ZONES[MOVE_ZONE][LANGS.index(lang)]
    words = ("Gesamt", "Bewegung", "Dunkel", "Staerke 2", "Zurueck") if lang == "de" else ("Total", "Movement", "Dark", "Strength 2", "Back")
    x = MARGIN + 10
    for n, (text, w) in enumerate(zip((name,) + words, (150, 80, 110, 70, 90, 80))):
        _button(p, QRectF(x, MARGIN + 28, w, 20), text, pressed=n == 1)
        x += w + 6
    target = QRectF(MARGIN + 10, MARGIN + 52, map_w, map_h)
    p.drawImage(target, art)
    p.fillRect(target, QColor(0, 0, 0, 150))                    # the dark look of the addon
    cells = {}
    for key, zone, _way, places, times in make_demo.DEMO_WALKS:
        if key == f"{CHAR_NAME}-{CHAR_REALM}" and zone == MOVE_ZONE:
            for cell in make_demo._walk_cells(places):
                cells[cell] = cells.get(cell, 0) + times
    top = max(cells.values())
    wide, high = map_w / make_demo.GRID, map_h / make_demo.ROWS
    for (column, row), times in cells.items():
        color = _heat((times / top) ** 0.5)
        color.setAlphaF(0.2 + (0.55 - 0.2) * (times / top) ** 0.5)          # as solid as strength 2 of the addon
        p.fillRect(QRectF(target.left() + column * wide - 0.3, target.top() + row * high - 0.3, wide + 0.6, high + 0.6), color)
    p.setPen(QColor(150, 150, 150))
    p.drawText(QPointF(MARGIN + 10, MARGIN + height - 11), "Gelb wenig, rot viel. Alle aufgezeichneten Wege." if lang == "de" else "Yellow little, red much. All recorded ways.")
    return _save(image, p, path)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--out", required=True, type=Path, help="folder for the pictures")
    parser.add_argument("--lang", choices=LANGS, help="one language (default: both)")
    parser.add_argument("--demo", type=Path, help="folder of tools/make_demo.py --maps-from-game: also draws the picture of the map window")
    args = parser.parse_args(argv)
    for lang in ([args.lang] if args.lang else LANGS):
        title, rows = window_content(lang)
        size = draw(title, rows, args.out / f"live-{lang}.png")
        print(f"live-{lang}.png {size[0]} x {size[1]}")
        size = draw_details(lang, args.out / f"details-{lang}.png")
        print(f"details-{lang}.png {size[0]} x {size[1]}")
        if args.demo:
            size = draw_map(lang, args.demo, args.out / f"addonmap-{lang}.png")
            print(f"addonmap-{lang}.png {size[0]} x {size[1]}")
            size = draw_movement(lang, args.demo, args.out / f"movement-{lang}.png")
            print(f"movement-{lang}.png {size[0]} x {size[1]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
