#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
"""Writes the landing page (GitHub Pages) from one source: docs/index.html (English), docs/de/index.html (German) and docs/sitemap.xml.
Developer tool (not part of the release). Every language has an address of its own, so a search engine finds each in its language; the two
pages link to each other (hreflang). Never edit the written files by hand: change the texts here and run

  python tools/make_site.py

Every text stands here as a pair (English, German). tests/test_docs_site.py checks that the files on disk are the ones this writes.
The version in the data for search engines is RELEASED_VERSION, the newest release with a download (a version without one must not raise it),
so raise it with every release and run this again.
"""
import html
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
LANGS = ("en", "de")
SITE = "https://wewoc.github.io/WoW-StatTracker/"
ADDRESS = {"en": SITE, "de": SITE + "de/"}
REPO = "https://github.com/Wewoc/WoW-StatTracker"
RELEASED_VERSION = "0.7.1"      # the newest release with a download; app_info.APP_VERSION may be ahead of it
CURSEFORGE = "https://www.curseforge.com/wow/addons/stattracker"

TITLE = ("StatTracker - WoW addon and tool to track and compare your characters",
         "StatTracker - WoW-Addon und Programm: Charaktere vergleichen und auswerten")
DESCRIPTION = ("Free World of Warcraft addon and Windows tool: character stats, time per zone, herbs and ore gathered, gold per hour and a heat map of where you were.",
               "World-of-Warcraft-Addon und Programm, kostenlos: Charakterstatistiken, Zeit je Zone, gesammelte Kräuter und Erze, Gold pro Stunde und Heatmap-Karte.")

ICON = ("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E%3Crect width='64' height='64' rx='12' "
        "fill='%23121212'/%3E%3Cpath d='M12 48V30h8v18zm16 0V16h8v32zm16 0V24h8v24z' fill='%23f4c430'/%3E%3C/svg%3E")

STYLE = """
  :root { --bg:#121212; --panel:#1b1b1b; --line:#2e2e2e; --fg:#e0e0e0; --dim:#9a9a9a; --gold:#f4c430; --best:#5dd16b; --link:#7ab7ff; }
  * { box-sizing: border-box; }
  html { scroll-behavior: smooth; }
  body { margin: 0; background: var(--bg); color: var(--fg); font: 16px/1.6 system-ui, "Segoe UI", Arial, sans-serif; }
  a { color: var(--link); }
  img { max-width: 100%; height: auto; display: block; }
  .wrap { max-width: 1080px; margin: 0 auto; padding: 0 20px; }
  header { position: sticky; top: 0; z-index: 5; background: rgba(18,18,18,.92); backdrop-filter: blur(6px); border-bottom: 1px solid var(--line); }
  .nav { display: flex; align-items: center; gap: 18px; min-height: 56px; flex-wrap: wrap; }
  .brand { color: var(--gold); font-weight: 700; font-size: 1.15rem; text-decoration: none; margin-right: auto; }
  .nav a.link { color: var(--fg); text-decoration: none; font-size: .92rem; }
  .nav a.link:hover { color: var(--gold); }
  .nav a.lang { border: 1px solid var(--line); border-radius: 6px; padding: 3px 10px; font-size: .85rem; text-decoration: none; }
  :focus-visible { outline: 2px solid var(--gold); outline-offset: 2px; }
  .hero { padding: 56px 0 32px; text-align: center; }
  .hero h1 { margin: 0 0 12px; font-size: clamp(1.8rem, 4.6vw, 2.8rem); line-height: 1.15; color: var(--gold); }
  .hero p.lead { max-width: 720px; margin: 0 auto 24px; font-size: 1.1rem; }
  .btns { display: flex; gap: 12px; justify-content: center; flex-wrap: wrap; margin-bottom: 36px; }
  .btn { display: inline-block; padding: 10px 22px; border-radius: 8px; text-decoration: none; font-weight: 600; border: 1px solid var(--gold); }
  .btn.primary { background: var(--gold); color: #1a1a1a; }
  .btn.ghost { color: var(--gold); }
  .btn:hover { filter: brightness(1.12); }
  .shot { border: 1px solid var(--line); border-radius: 10px; box-shadow: 0 12px 40px rgba(0,0,0,.55); background: var(--panel); }
  .note { color: var(--dim); font-size: .85rem; margin-top: 10px; }
  section { padding: 44px 0; }
  h2 { margin: 0 0 10px; font-size: 1.6rem; color: var(--gold); }
  p.intro { margin: 0 0 22px; max-width: 760px; }
  .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(290px, 1fr)); gap: 16px; margin-bottom: 34px; }
  .card { background: var(--panel); border: 1px solid var(--line); border-radius: 10px; padding: 18px 20px; }
  .card h3 { margin: 0 0 6px; font-size: 1.05rem; }
  .card p { margin: 0; color: #c9c9c9; font-size: .95rem; }
  ol.steps { list-style: none; counter-reset: s; padding: 0; margin: 0 0 26px; display: grid; gap: 14px; }
  ol.steps li { counter-increment: s; position: relative; padding: 14px 18px 14px 62px; background: var(--panel); border: 1px solid var(--line); border-radius: 10px; }
  ol.steps li::before { content: counter(s); position: absolute; left: 16px; top: 12px; width: 32px; height: 32px; border-radius: 50%; background: var(--gold); color: #1a1a1a; font-weight: 700; display: grid; place-items: center; }
  code { background: #0d0d0d; border: 1px solid var(--line); border-radius: 4px; padding: 1px 6px; font-size: .9em; color: var(--best); }
  .shots { display: grid; gap: 28px; }
  figure { margin: 0; }
  figure img { margin: 0 auto; }
  figcaption { color: var(--dim); font-size: .9rem; margin: 8px auto 0; }
  figure.app img, figure.app figcaption { max-width: 902px; }
  figure.live img, figure.live figcaption { max-width: 420px; }
  figure.table img, figure.table figcaption { max-width: 630px; }
  figure.map img, figure.map figcaption { max-width: 780px; }
  details { background: var(--panel); border: 1px solid var(--line); border-radius: 10px; padding: 12px 18px; margin-bottom: 10px; }
  summary { cursor: pointer; font-weight: 600; }
  details p { margin: 10px 0 2px; color: #c9c9c9; }
  footer { border-top: 1px solid var(--line); margin-top: 24px; padding: 28px 0 40px; color: var(--dim); font-size: .88rem; text-align: center; }
  footer p { margin: 4px 0; }
"""

# ------------------------------------------------------------------ the texts

# (title, text) pairs; each entry is ((English title, German title), (English text, German text))
IN_GAME = (
    (("Live window", "Live-Fenster"),
     ("A small window for the character you play: statistics with the change since login, session gold, played time, rates per hour, experience per hour, your "
      "current zone and what you gathered. <code>/statlive</code> shows or hides it.",
      "Ein kleines Fenster für den Charakter, den du spielst: Statistiken mit der Änderung seit dem Einloggen, Session-Gold, Spielzeit, "
      "Raten pro Stunde, Erfahrung pro Stunde, deine aktuelle Zone und das Gesammelte. <code>/statlive</code> blendet es ein oder aus.")),
    (("Time per zone and gathering", "Zeit je Zone und Sammeln"),
     ("How long you were in each zone, with the AFK time in it, and what you gathered there: herbs, ore, leather, fish and disenchanted "
      "materials. The button <em>Details</em> lists it for this session or in total.",
      "Wie lange du in jeder Zone warst, mit der AFK-Zeit darin, und was du dort gesammelt hast: Kräuter, Erz, Leder, Fisch und "
      "entzauberte Materialien. Der Knopf <em>Details</em> listet es für diese Sitzung oder insgesamt.")),
    (("Map of where you were", "Karte, wo du warst"),
     ("The button <em>Map</em> opens the continents in grey with your zones lit up from yellow (little) to red (much), by time or by what "
      "you gathered, your flight routes as lines and, under <em>Movement</em>, where you moved.",
      "Der Knopf <em>Karte</em> öffnet die Kontinente in Grau, deine Zonen leuchten von Gelb (wenig) bis Rot (viel), nach Zeit oder nach "
      "dem Gesammelten, dazu deine Flugrouten als Linien und unter <em>Bewegung</em>, wo du unterwegs warst.")),
)

ON_PC = (
    (("Compare characters", "Charaktere vergleichen"),
     ("All your characters side by side: search, filter by category, show only differences, sort, and see the best value of each row.",
      "Alle deine Charaktere nebeneinander: suchen, nach Kategorie filtern, nur Unterschiede zeigen, sortieren und den besten Wert jeder "
      "Zeile sehen.")),
    (("Zones and heat map", "Zonen und Heatmap-Karte"),
     ("A table of time and gathering per zone, and a map of the continents with the visited zones colored from yellow to red and your "
      "flight routes. The movement map shows zone by zone, on the minimap of the game, where you moved and how much of it on a mount. Experience, gold and kills per hour show which zones pay off.",
      "Eine Tabelle mit Zeit und Gesammeltem je Zone und eine Karte der Kontinente, auf der die besuchten Zonen von Gelb bis Rot "
      "eingefärbt sind, mit deinen Flugrouten. Die Bewegungskarte zeigt Zone für Zone auf der Minikarte des Spiels, wo du unterwegs warst "
      "und wie viel davon auf dem Mount. Erfahrung, Gold und Kills je Stunde zeigen, welche Zonen sich lohnen.")),
    (("Gold, kills and deaths per hour", "Gold, Kills und Tode pro Stunde"),
     ("Rates per hour played for each character and as a total, and what was added since an earlier scan. If a number cannot be worked "
      "out, the page says why.",
      "Raten pro Spielstunde je Charakter und insgesamt, dazu was seit einem früheren Scan dazugekommen ist. Lässt sich eine Zahl nicht "
      "berechnen, nennt die Seite den Grund.")),
    (("Play time and sessions", "Spielzeit und Sitzungen"),
     ("How often and how long you play each character, with two heatmaps: by weekday and time of day, and as a calendar.",
      "Wie oft und wie lange du jeden Charakter spielst, mit zwei Heatmaps: nach Wochentag und Uhrzeit und als Kalender.")),
    (("History charts and equipment", "Verlaufsdiagramme und Ausrüstung"),
     ("A page per character: statistics, item level and gold balance over time, and the equipment of every scan compared with the one "
      "before.",
      "Eine Seite je Charakter: Statistiken, Itemlevel und Kontostand im Verlauf und die Ausrüstung jedes Scans, verglichen mit dem davor.")),
    (("Top 5, groups and Excel", "Top 5, Gruppen und Excel"),
     ("Five tiles of your choice, your own goals with an estimate of when you reach them, groups by class, race, faction or realm, "
      "the played time by class as a heatmap, and an Excel export.",
      "Fünf Kacheln deiner Wahl, eigene Ziele mit einer Schätzung, wann du sie erreichst, Gruppen nach Klasse, Rasse, Fraktion oder "
      "Realm, die Spielzeit nach Klasse als Heatmap und ein Excel-Export.")),
    (("Ask your statistics", "Frag deine Statistiken"),
     ("Optional <em>Chat</em> tab: ask in your own words, and a model running on your computer (Ollama or Magnitude) answers. Known "
      "problem: small models often get the year wrong, so write it with every date. Or connect your own AI program through MCP, "
      "read-only and off by default.",
      "Optionaler Reiter <em>Chat</em>: in eigenen Worten fragen, und ein Modell auf deinem Rechner (Ollama oder Magnitude) antwortet. "
      "Bekanntes Problem: Kleine Modelle irren sich oft beim Jahr, schreib es deshalb zu jedem Datum. Oder binde dein eigenes "
      "KI-Programm über MCP an, nur lesend und standardmäßig aus.")),
    (("Your data stays with you", "Deine Daten bleiben bei dir"),
     ("Every scan is kept in a local database. No account, no cloud service of ours. Characters can be left out or deleted.",
      "Jeder Scan bleibt in einer lokalen Datenbank. Kein Konto, kein Cloud-Dienst von uns. Charaktere lassen sich weglassen oder löschen.")),
)

# (file stem, class of the figure, width, height, (alt en, alt de), (caption en, caption de))
ILLUSTRATION = (" Illustration with invented demo values, not a screenshot of the game.",
                " Illustration mit erfundenen Demo-Werten, kein Screenshot des Spiels.")
GAME_SHOTS = (
    ("live", "live", 792, 792,
     ("WoW addon live window with statistics, gold, played time, current zone, gathering and the buttons Details and Map",
      "Live-Fenster des WoW-Addons mit Statistiken, Gold, Spielzeit, aktueller Zone, Gesammeltem und den Knöpfen Details und Karte"),
     ("The live window in game." + ILLUSTRATION[0], "Das Live-Fenster im Spiel." + ILLUSTRATION[1])),
    ("details", "table", 1260, 568,
     ("Details window of the addon: time, AFK time, herbs, ore, leather and fish per zone",
      "Detailfenster des Addons: Zeit, AFK-Zeit, Kräuter, Erz, Leder und Fisch je Zone"),
     ("The details of all zones." + ILLUSTRATION[0], "Die Details aller Zonen." + ILLUSTRATION[1])),
    ("addonmap", "map", 1554, 1172,
     ("Map window of the addon: a grey WoW continent with the visited zones lit from orange to red and flight routes as blue lines",
      "Kartenfenster des Addons: ein grauer WoW-Kontinent, die besuchten Zonen leuchten von Orange bis Rot, Flugrouten als blaue Linien"),
     ("The map in game, in its dark look." + ILLUSTRATION[0] + " Map © Blizzard Entertainment.",
      "Die Karte im Spiel in der dunklen Darstellung." + ILLUSTRATION[1] + " Karte © Blizzard Entertainment.")),
)
PC_SHOTS = (
    ("map", "", 1872, 820,
     ("Heat map of World of Warcraft zones: two continents, the visited zones colored from yellow to red by time, with flight routes",
      "Heatmap-Karte der World-of-Warcraft-Zonen: zwei Kontinente, die besuchten Zonen nach Zeit von Gelb bis Rot eingefärbt, mit Flugrouten"),
     ("Where you were and for how long, which routes you flew, or where you gathered how much. Map © Blizzard Entertainment.",
      "Wo du warst und wie lange, welche Routen du geflogen bist, oder wo du wie viel gesammelt hast. Karte © Blizzard Entertainment.")),
    ("zones", "", 1872, 760,
     ("Table of zones with time, AFK time and gathered herbs, ore, leather and fish",
      "Zonentabelle mit Zeit, AFK-Zeit und gesammelten Kräutern, Erzen, Leder und Fischen"),
     ("Time and gathering per zone.", "Zeit und Gesammeltes je Zone.")),
    ("compare", "", 1920, 1390,
     ("The stats page with one character deselected and the table sorted by a character",
      "Die Statistik-Seite mit einem abgewählten Charakter und nach einem Charakter sortierter Tabelle"),
     ("Compare your characters; the best value of each row is green.",
      "Charaktere vergleichen; der beste Wert jeder Zeile ist grün.")),
    ("groups", "", 1920, 1710,
     ("Groups block: characters grouped by faction with level, played time and rates per hour",
      "Gruppen-Block: Charaktere nach Fraktion mit Level, Spielzeit und Raten pro Stunde"),
     ("Groups by class, race, faction or realm.", "Gruppen nach Klasse, Rasse, Fraktion oder Realm.")),
    ("rates", "", 1920, 1140,
     ("Rates per hour played: creatures killed, honorable kills, deaths and gold",
      "Raten pro Spielstunde: getötete Kreaturen, Ehrenhafte Siege, Tode und Gold"),
     ("Rates per hour played, per character and in total.", "Raten pro Spielstunde, je Charakter und insgesamt.")),
    ("recent", "", 1920, 1140,
     ("Added lately: gains of each character since an earlier scan",
      "Zuletzt dazugekommen: Zuwachs jedes Charakters seit einem früheren Scan"),
     ("What was added since an earlier scan.", "Was seit einem früheren Scan dazugekommen ist.")),
    ("sessions", "", 1920, 1710,
     ("Play sessions per character with a heatmap by weekday and time of day and a calendar",
      "Spielsitzungen je Charakter mit Heatmap nach Wochentag und Uhrzeit und Kalender"),
     ("Play sessions and when you play.", "Spielsitzungen und wann du spielst.")),
    ("history", "", 1920, 1320,
     ("History page of one character: statistics over twelve scans",
      "Verlaufsseite eines Charakters: Statistiken über zwölf Scans"),
     ("Follow statistics over your scans.", "Statistiken über die Scans verfolgen.")),
    ("balance", "", 1920, 1320,
     ("Gold balance of one character over the play sessions",
      "Kontostand eines Charakters über die Spielsitzungen"),
     ("The gold balance over your play sessions.", "Der Kontostand über deine Spielsitzungen.")),
    ("character", "", 1920, 1650,
     ("Equipment of a character with item level, enchantments and stats, compared with the previous scan",
      "Ausrüstung eines Charakters mit Itemlevel, Verzauberungen und Werten, verglichen mit dem vorigen Scan"),
     ("The equipment of one scan; changed slots are marked. Item pictures © Blizzard Entertainment.",
      "Die Ausrüstung eines Scans; geänderte Slots sind markiert. Item-Bilder © Blizzard Entertainment.")),
    ("app", "app", 1770, 1080,
     ("The StatTracker program window: WoW folder, account, addon install and the button to read the data",
      "Das StatTracker-Programmfenster: WoW-Ordner, Account, Addon installieren und der Knopf zum Einlesen"),
     ("The program window.", "Das Programmfenster.")),
    ("top5", "app", 1770, 612,
     ("The Top 5 tab: five rows to choose the tiles of the stats page",
      "Der Reiter Top 5: fünf Zeilen zur Wahl der Kacheln der Statistik-Seite"),
     ("Choose your five tiles.", "Die fünf Kacheln wählen.")),
)

FAQ = (
    (("Do I need the program, or is the addon enough?", "Brauche ich das Programm, oder reicht das Addon?"),
     ("The addon alone gives you the live window, the details of all zones and the map in game. The program adds the history, the "
      "comparison of characters and the charts.",
      "Das Addon allein gibt dir das Live-Fenster, die Details aller Zonen und die Karte im Spiel. Das Programm ergänzt die Historie, den "
      "Vergleich der Charaktere und die Diagramme.")),
    (("Which game versions work?", "Welche Spielversionen funktionieren?"),
     ("<strong>Retail</strong> and <strong>WoW Forever</strong> are tested and work. <strong>BC Anniversary</strong> does <em>not</em> work: it provides no statistics. All other "
      "versions are untested.",
      "<strong>Retail</strong> und <strong>WoW Forever</strong> sind getestet und funktionieren. <strong>BC Anniversary</strong> funktioniert <em>nicht</em>: Es "
      "stellt keine Statistiken bereit. Alle anderen Versionen sind ungetestet.")),
    (("Is my data sent anywhere?", "Werden meine Daten irgendwohin gesendet?"),
     ("StatTracker sends none of it. Statistics, database and pages stay on your computer; its only requests that leave it are the "
      "optional checks for a new release on GitHub and the downloads you start. The optional chat talks to a model server on your own "
      "computer. One case you choose yourself: if you connect your own AI program (MCP) and it uses a cloud model, what it asks for "
      "goes to its provider.",
      "StatTracker sendet nichts davon. Statistiken, Datenbank und Seiten bleiben auf deinem Rechner; seine einzigen Anfragen nach "
      "außen sind die optionalen Prüfungen auf ein neues Release bei GitHub und die Downloads, die du auslöst. Der optionale Chat "
      "spricht mit einem Modell-Server auf deinem eigenen Rechner. Einen Fall wählst du selbst: Bindest du dein eigenes KI-Programm "
      "an (MCP) und es nutzt ein Cloud-Modell, geht das Abgefragte an dessen Anbieter.")),
    (("Where do the item pictures and maps come from?", "Woher kommen die Item-Bilder und Karten?"),
     ("From the game files of your own WoW installation, read-only and on your computer. They belong to Blizzard Entertainment and are not "
      "part of StatTracker. You can switch the reading off in the settings.",
      "Aus den Spieldateien deiner eigenen WoW-Installation, nur lesend und auf deinem Rechner. Sie gehören Blizzard Entertainment und sind "
      "nicht Teil von StatTracker. Das Lesen lässt sich in den Einstellungen abschalten.")),
    (("Windows warns about the file.", "Windows warnt vor der Datei."),
     ("The program is not code-signed, so SmartScreen may show a warning: <em>More info</em>, then <em>Run anyway</em>. The source code is "
      "open, and every update is verified against a published checksum.",
      "Das Programm ist nicht signiert, daher zeigt SmartScreen eventuell eine Warnung: <em>Weitere Informationen</em>, dann <em>Trotzdem "
      "ausführen</em>. Der Quellcode ist offen, und jedes Update wird gegen eine veröffentlichte Prüfsumme geprüft.")),
    (("How do I uninstall it?", "Wie deinstalliere ich es?"),
     ("Use <em>Uninstall addon</em> in the program (it asks before touching the data the addon saved inside WoW), then delete the program "
      "folder.",
      "Nutze <em>Addon deinstallieren</em> im Programm (es fragt, bevor es die vom Addon in WoW gespeicherten Daten anfasst) und lösche "
      "danach den Programmordner.")),
)


# ------------------------------------------------------------------ the page

def _page(lang):
    i = LANGS.index(lang)
    other = LANGS[1 - i]
    up = "" if lang == "en" else "../"                               # the German page lies one folder deeper

    def t(pair):
        return pair[i]

    def cards(entries):
        return "\n".join(f'        <div class="card"><h3>{t(head)}</h3>\n          <p>{t(text)}</p></div>' for head, text in entries)

    def figure(stem, kind, width, height, alt, caption, first=False):
        cls = f' class="{kind}"' if kind else ""
        lazy = "" if first else ' loading="lazy"'
        return (f'        <figure{cls}>\n          <img class="shot"{lazy} src="{up}images/{stem}-{lang}.png" width="{width}" height="{height}" '
                f'alt="{html.escape(t(alt))}">\n          <figcaption>{t(caption)}</figcaption>\n        </figure>')

    schema = {"@context": "https://schema.org", "@type": "SoftwareApplication", "name": "StatTracker", "description": t(DESCRIPTION),
              "url": ADDRESS[lang], "applicationCategory": "GameApplication", "operatingSystem": "Windows 10, Windows 11",
              "softwareVersion": RELEASED_VERSION, "inLanguage": lang, "downloadUrl": REPO + "/releases/latest",
              "image": SITE + f"images/stats-{lang}.png", "isAccessibleForFree": True, "license": REPO + "/blob/main/LICENSE",
              "offers": {"@type": "Offer", "price": "0", "priceCurrency": "EUR"}, "author": {"@type": "Person", "name": "Wewoc"}}
    word = lambda en, de: (en, de)[i]
    game_figures = "\n".join(figure(*shot) for shot in GAME_SHOTS)
    pc_figures = "\n".join(figure(*shot) for shot in PC_SHOTS)
    faq = "\n".join(f'      <details><summary>{t(q)}</summary>\n        <p>{t(a)}</p></details>' for q, a in FAQ)
    return f"""<!DOCTYPE html>
<!-- Written by tools/make_site.py: change the texts there, not here. -->
<html lang="{lang}">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(t(TITLE))}</title>
<meta name="description" content="{html.escape(t(DESCRIPTION))}">
<link rel="canonical" href="{ADDRESS[lang]}">
<link rel="alternate" hreflang="en" href="{ADDRESS['en']}">
<link rel="alternate" hreflang="de" href="{ADDRESS['de']}">
<link rel="alternate" hreflang="x-default" href="{ADDRESS['en']}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="StatTracker">
<meta property="og:title" content="{html.escape(t(TITLE))}">
<meta property="og:description" content="{html.escape(t(DESCRIPTION))}">
<meta property="og:url" content="{ADDRESS[lang]}">
<meta property="og:image" content="{SITE}images/stats-{lang}.png">
<meta property="og:locale" content="{word('en_US', 'de_DE')}">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="{ICON}">
<script type="application/ld+json">{json.dumps(schema, ensure_ascii=False)}</script>
<style>{STYLE}</style>
</head>
<body>
<header>
  <div class="wrap nav">
    <a class="brand" href="#top">StatTracker</a>
    <a class="link" href="#ingame">{word('In game', 'Im Spiel')}</a>
    <a class="link" href="#pc">{word('On your PC', 'Am PC')}</a>
    <a class="link" href="#start">{word('Quick start', 'Schnellstart')}</a>
    <a class="link" href="#faq">FAQ</a>
    <a class="link" href="{REPO}">GitHub</a>
    <a class="lang" href="{word('de/', '../')}" hreflang="{other}" lang="{other}">{word('Deutsch', 'English')}</a>
  </div>
</header>

<main id="top">
  <div class="wrap hero">
    <h1>{word('Track and compare your World of Warcraft characters', 'Deine World-of-Warcraft-Charaktere auswerten und vergleichen')}</h1>
    <p class="lead">{word('A free WoW addon that shows statistics, time per zone, gathering and a map in game - and a Windows program that keeps the history and compares all your characters. Everything stays on your computer.',
                          'Ein kostenloses WoW-Addon, das Statistiken, Zeit je Zone, Gesammeltes und eine Karte im Spiel zeigt - und ein Windows-Programm, das die Historie behält und alle deine Charaktere vergleicht. Alles bleibt auf deinem Rechner.')}</p>
    <div class="btns">
      <a class="btn primary" href="{REPO}/releases/latest">{word('Download for Windows', 'Für Windows herunterladen')}</a>
      <a class="btn ghost" href="{CURSEFORGE}">{word('Get the addon on CurseForge', 'Addon bei CurseForge holen')}</a>
    </div>
    <img class="shot" src="{up}images/stats-{lang}.png" width="1920" height="2010" alt="{word('StatTracker page comparing five WoW characters: five Top 5 tiles and a table with the best value of each row highlighted', 'StatTracker-Seite, die fünf WoW-Charaktere vergleicht: fünf Top-5-Kacheln und eine Tabelle mit hervorgehobenen Bestwerten')}">
    <p class="note">{word("All screenshots show invented demo data - made-up characters, realms and numbers. Only the item pictures and the maps in them are the game's own (© Blizzard Entertainment).",
                          'Alle Bilder zeigen erfundene Demodaten - ausgedachte Charaktere, Realms und Zahlen. Nur die Item-Bilder und Karten darin stammen aus dem Spiel (© Blizzard Entertainment).')}</p>
  </div>

  <section id="ingame">
    <div class="wrap">
      <h2>{word('In game: the addon', 'Im Spiel: das Addon')}</h2>
      <p class="intro">{word('The addon works on its own, without the program. It records from the day you install it.', 'Das Addon funktioniert allein, ohne das Programm. Es erfasst ab dem Tag, an dem du es installierst.')}</p>
      <div class="grid">
{cards(IN_GAME)}
      </div>
      <div class="shots">
{game_figures}
      </div>
    </div>
  </section>

  <section id="pc">
    <div class="wrap">
      <h2>{word('On your PC: the program', 'Am PC: das Programm')}</h2>
      <p class="intro">{word('StatTracker for Windows reads what the addon saved, keeps it in a local database and shows it as pages in its own window, in your browser or in Excel.',
                             'StatTracker für Windows liest, was das Addon gespeichert hat, behält es in einer lokalen Datenbank und zeigt es als Seiten im eigenen Fenster, im Browser oder in Excel.')}</p>
      <div class="grid">
{cards(ON_PC)}
      </div>
      <div class="shots">
{pc_figures}
      </div>
    </div>
  </section>

  <section id="start">
    <div class="wrap">
      <h2>{word('Quick start', 'Schnellstart')}</h2>
      <p class="intro">{word('Only in game: install the addon from', 'Nur im Spiel: Installiere das Addon über')} <a href="{CURSEFORGE}">CurseForge</a> {word('or your addon manager, log in and type <code>/statlive</code>. With the program:', 'oder deinen Addon-Manager, logge dich ein und gib <code>/statlive</code> ein. Mit dem Programm:')}</p>
      <ol class="steps">
        <li>{word('<strong>Download</strong> <code>StatTracker.zip</code> from the latest release, unpack it into your own folder (not <code>C:\\Program Files</code>) and start <code>StatTracker.exe</code>. No Python needed; the download is about 160 MB because it carries its own browser engine.',
                  '<strong>Lade</strong> <code>StatTracker.zip</code> aus dem neuesten Release, entpacke sie in einen eigenen Ordner (nicht <code>C:\\Program Files</code>) und starte <code>StatTracker.exe</code>. Python ist nicht nötig; der Download ist etwa 160 MB groß, weil er seine eigene Browser-Engine mitbringt.')}</li>
        <li>{word('Choose your <strong>WoW folder</strong> and the account, then the game version, and click <strong>Install / update addon</strong>.',
                  'Wähle deinen <strong>WoW-Ordner</strong> und den Account, dann die Spielversion, und klicke auf <strong>Addon installieren / aktualisieren</strong>.')}</li>
        <li>{word('In game, once per character: <code>/statscan</code>. Wait for "Stat sync done", then <code>/reload</code> or log out.',
                  'Im Spiel, einmal pro Charakter: <code>/statscan</code>. Auf „Stat-Sync fertig“ warten, dann <code>/reload</code> oder ausloggen.')}</li>
        <li>{word('<strong>Read + open</strong> in the program, or <strong>Export to Excel</strong>.', '<strong>Einlesen + öffnen</strong> im Programm, oder <strong>Excel exportieren</strong>.')}</li>
      </ol>
    </div>
  </section>

  <section id="faq">
    <div class="wrap">
      <h2>FAQ</h2>
{faq}
    </div>
  </section>
</main>

<footer>
  <div class="wrap">
    <p>&copy; 2026 Wewoc &middot; {word('GNU General Public License v3.0 or later', 'GNU General Public License v3.0 oder neuer')} &middot; <a href="{REPO}">GitHub</a></p>
    <p>{word('Provided "as is", without warranty of any kind. Use at your own risk. The addon and the program were created with the help of AI.', 'Bereitgestellt „wie besehen“, ohne Gewährleistung jeglicher Art. Nutzung auf eigenes Risiko. Addon und Programm sind mit Hilfe von KI entstanden.')}</p>
    <p>{word('A fan tool. World of Warcraft is a trademark of Blizzard Entertainment, which is not affiliated with this project.', 'Ein Fan-Werkzeug. World of Warcraft ist eine Marke von Blizzard Entertainment, die mit diesem Projekt nicht verbunden ist.')}</p>
  </div>
</footer>
{_OLD_LINKS if lang == "en" else ""}</body>
</html>
"""


_OLD_LINKS = """<script>
if (new URLSearchParams(location.search).get("lang") === "de") location.replace("de/");
</script>
"""


def _sitemap():
    entries = "".join(
        f"  <url>\n    <loc>{ADDRESS[lang]}</loc>\n"
        + "".join(f'    <xhtml:link rel="alternate" hreflang="{o}" href="{ADDRESS[o]}"/>\n' for o in LANGS)
        + "  </url>\n" for lang in LANGS)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
            f'xmlns:xhtml="http://www.w3.org/1999/xhtml">\n{entries}</urlset>\n')


def build():
    """{path below docs/: text} of everything this tool writes."""
    return {"index.html": _page("en"), "de/index.html": _page("de"), "sitemap.xml": _sitemap()}


def main():
    for name, text in build().items():
        path = DOCS / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")
        print(path.relative_to(ROOT).as_posix())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
