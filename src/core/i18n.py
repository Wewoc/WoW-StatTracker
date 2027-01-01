#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
# i18n.py
# StatTracker - the app's own interface text (DE/EN). Not the WoW statistic
# names: those come from the game client in the client's language and are
# stored and shown as they are.
# Leaf-Node: no project imports.
#
#   t(key, **fields)   text in the current language, str.format()-ed
#   raw(key)           text without formatting (html_* strings, formatted in JS)
#   html_strings(lang) all html_* strings of one language (embedded in stats pages)
#   names(prefix, lang) class_* / race_* names of one language (the group labels of the stats page)

LANGUAGES = {"de": "Deutsch", "en": "English"}
DEFAULT_LANGUAGE = "en"

_lang = DEFAULT_LANGUAGE

_STRINGS = {
    # ------------------------------------------------------------ main window
    "window_title": {"de": "StatTracker", "en": "StatTracker"},
    "lbl_language": {"de": "Sprache:", "en": "Language:"},
    "lbl_wow_folder": {"de": "WoW-Ordner:", "en": "WoW folder:"},
    "btn_browse": {"de": "Durchsuchen ...", "en": "Browse ..."},
    "lbl_addon_for": {"de": "Spielversion:", "en": "Game version:"},
    "lbl_account": {"de": "Account:", "en": "Account:"},
    "btn_reload": {"de": "Neu laden", "en": "Reload"},
    "btn_install": {"de": "Addon installieren / aktualisieren", "en": "Install / update addon"},
    "btn_parse_open": {"de": "Einlesen + öffnen", "en": "Read + open"},
    "btn_export": {"de": "Excel exportieren", "en": "Export to Excel"},
    "btn_uninstall": {"de": "Addon deinstallieren", "en": "Uninstall addon"},
    "browse_title": {
        "de": "WoW-Ordner wählen (der Ordner mit _retail_ ...)",
        "en": "Choose the WoW folder (the folder containing _retail_ ...)",
    },
    "footer_version": {"de": "Version {version}", "en": "Version {version}"},
    "btn_about": {"de": "Über ...", "en": "About ..."},
    "btn_check_updates": {"de": "Nach Updates suchen", "en": "Check for updates"},

    # ----------------------------------------------------------------- status
    "status_invalid_root": {
        "de": "WoW-Ordner ungültig: es wird ein Ordner mit Unterordnern wie _retail_ erwartet.",
        "en": "Invalid WoW folder: a folder containing subfolders such as _retail_ is expected.",
    },
    "status_variant_disabled": {
        "de": "Die Spielversion {variant} ist nicht aktiviert (Einstellungen ...).",
        "en": "The game version {variant} is not enabled (Settings ...).",
    },
    "status_game": {"de": "Spiel: {path}", "en": "Game: {path}"},
    "status_data_all": {"de": "Daten: {items}", "en": "Data: {items}"},
    "status_data_item": {"de": "{variant} {ts}", "en": "{variant} {ts}"},
    "status_data_item_missing": {"de": "{variant} fehlt", "en": "{variant} missing"},
    "status_no_account": {"de": "Kein Account gefunden", "en": "No account found"},
    "status_addon_missing": {"de": "Addon: nicht installiert", "en": "Addon: not installed"},
    "status_addon_ok": {"de": "Addon: Version {version}", "en": "Addon: version {version}"},
    "status_addon_outdated": {
        "de": "Addon: veraltet (installiert {installed}, mitgeliefert {bundled}) - Addon aktualisieren",
        "en": "Addon: outdated (installed {installed}, bundled {bundled}) - update the addon",
    },
    "status_addon_interface": {
        "de": "Addon: Interface-Nummer passt nicht zum Spiel (installiert {installed}, Spiel {expected}) - Addon aktualisieren",
        "en": "Addon: interface number does not match the game (installed {installed}, game {expected}) - update the addon",
    },
    "status_addon_new": {
        "de": "Addon: Version {installed} (neu: {latest}) - Addon aktualisieren",
        "en": "Addon: version {installed} (new: {latest}) - update the addon",
    },
    "status_addon_unknown": {"de": "Addon: installiert", "en": "Addon: installed"},

    # ------------------------------------------------------- messages / dialogs
    "dlg_title": {"de": "StatTracker", "en": "StatTracker"},
    "err_invalid_root": {
        "de": "WoW-Ordner ungültig.\nGewählt werden muss der Ordner, in dem _retail_ liegt.",
        "en": "Invalid WoW folder.\nChoose the folder that contains _retail_.",
    },
    "err_no_account": {"de": "Kein Account ausgewählt.", "en": "No account selected."},
    "err_no_variant": {"de": "Keine Spielversion gewählt.", "en": "No game version selected."},
    "err_nothing_to_read": {
        "de": "Keine Datendatei für den Account {account} gefunden:\n{paths}\n\nIm Spiel /statscan ausführen, auf die Spielzeit-Meldung warten, dann /reload.",
        "en": "No data file found for the account {account}:\n{paths}\n\nIn game run /statscan, wait for the played-time message, then /reload.",
    },
    "log_parse_version": {"de": "Spielversion {variant}:", "en": "Game version {variant}:"},
    "log_parse_skipped": {
        "de": "{variant}: keine Datendatei für den Account {account}, nicht eingelesen.",
        "en": "{variant}: no data file for the account {account}, not read.",
    },
    "info_no_html": {
        "de": "{name} existiert noch nicht. Zuerst Daten einlesen.",
        "en": "{name} does not exist yet. Read the data first.",
    },
    "err_config_save": {
        "de": "Konfiguration konnte nicht gespeichert werden: {error}",
        "en": "Configuration could not be saved: {error}",
    },
    "warn_config_broken": {
        "de": "Die Konfigurationsdatei war unlesbar und wurde zurückgesetzt ({detail}).",
        "en": "The configuration file was unreadable and has been reset ({detail}).",
    },

    # ---------------------------------------------------------------- log lines
    "log_install_ok": {"de": "Addon kopiert nach {dest}", "en": "Addon copied to {dest}"},
    "log_install_curseforge": {
        "de": "Das Addon gibt es auch bei CurseForge, dort kommen Updates: {url}",
        "en": "The addon is also on CurseForge, where updates arrive: {url}",
    },
    "log_install_kept": {
        "de": "Addon nicht überschrieben: installiert ist Version {installed}, neuer als die mitgelieferte {bundled} ({dest}).",
        "en": "Addon left as it is: the installed version {installed} is newer than the bundled {bundled} ({dest}).",
    },
    "log_addon_from_github": {
        "de": "Addon {version} von GitHub geladen und geprüft (Prüfsumme stimmt).",
        "en": "Addon {version} downloaded from GitHub and verified (checksum matches).",
    },
    "log_addon_fallback": {
        "de": "Addon nicht von GitHub genommen ({error}) - die mitgelieferte Kopie wird benutzt.",
        "en": "Addon not taken from GitHub ({error}) - using the bundled copy.",
    },
    "log_interface_set": {
        "de": "Interface-Nummer {number} gesetzt (Version {version}, Produkt {product}).",
        "en": "Interface number {number} set (version {version}, product {product}).",
    },
    "log_interface_unset": {
        "de": "Interface-Nummer nicht gesetzt (Produkt {product!r} nicht in .build.info gefunden). "
              "Im Spiel '/dump (select(4, GetBuildInfo()))' ausführen und in die .toc eintragen.",
        "en": "Interface number not set (product {product!r} not found in .build.info). "
              "In game run '/dump (select(4, GetBuildInfo()))' and enter the number in the .toc.",
    },
    "log_install_reload": {
        "de": "Im Spiel: WoW neu starten (neue .toc) oder /reload (nur .lua geändert).",
        "en": "In game: restart WoW (new .toc) or /reload (only .lua changed).",
    },
    "err_install_failed": {"de": "Installation fehlgeschlagen: {error}", "en": "Installation failed: {error}"},
    "err_addon_source": {"de": "Addon-Quelle unvollständig: {path}", "en": "Addon source incomplete: {path}"},
    "err_addons_dir": {"de": "AddOns-Ordner nicht gefunden: {path}", "en": "AddOns folder not found: {path}"},
    "err_copy_failed": {"de": "Kopie fehlerhaft: {path}", "en": "Copy is faulty: {path}"},
    "err_toc_interface": {"de": "Keine '## Interface:'-Zeile in {path}", "en": "No '## Interface:' line in {path}"},
    "log_parse_ok": {"de": "Einlesen erfolgreich.", "en": "Read successfully."},
    "log_parse_fail": {"de": "Einlesen fehlgeschlagen.", "en": "Reading failed."},
    "log_other_accounts": {
        "de": "Hinweis:  Weitere Accounts mit Daten, nicht eingelesen: {accounts} (im Feld Account wählen). Jeder Account hat eine eigene Datei.",
        "en": "Note:     More accounts with data, not read: {accounts} (choose them in the Account field). Every account has its own file.",
    },
    "log_parse_unexpected": {"de": "Unerwarteter Fehler: {error}", "en": "Unexpected error: {error}"},
    "log_opened": {"de": "Geöffnet: {path}", "en": "Opened: {path}"},
    "log_snapshot_fail": {"de": "Die Momentaufnahme konnte nicht geschrieben werden: {error}", "en": "The snapshot could not be written: {error}"},
    "log_browser_fail": {
        "de": "Browser konnte nicht gestartet werden. Datei: {path}",
        "en": "Could not start the browser. File: {path}",
    },
    "log_export_ok": {"de": "Excel-Export erfolgreich.", "en": "Excel export successful."},
    "log_export_fail": {"de": "Excel-Export fehlgeschlagen.", "en": "Excel export failed."},
    "log_file_open_fail": {"de": "Datei konnte nicht geöffnet werden: {path}", "en": "Could not open file: {path}"},

    # --------------------------------------------------------------- uninstall
    "confirm_uninstall": {
        "de": "Das Addon wird aus diesem Ordner entfernt:\n{dest}\n\nFortfahren?",
        "en": "The addon will be removed from this folder:\n{dest}\n\nContinue?",
    },
    "confirm_uninstall_vars": {
        "de": "Auch die vom Addon gespeicherten Daten in WoW löschen (StatTracker.lua in SavedVariables)?\n\n"
              "Nein = behalten. Die lokale Datenbank und die erzeugten Seiten in diesem Programm bleiben in beiden Fällen erhalten.",
        "en": "Also delete the data the addon saved inside WoW (StatTracker.lua in SavedVariables)?\n\n"
              "No = keep it. The local database and generated pages of this program are kept in both cases.",
    },
    "log_uninstall_ok": {"de": "Addon entfernt: {dest}", "en": "Addon removed: {dest}"},
    "log_uninstall_none": {"de": "Addon war nicht installiert: {dest}", "en": "Addon was not installed: {dest}"},
    "log_uninstall_vars": {
        "de": "{count} Datendatei(en) in WoW gelöscht.",
        "en": "{count} data file(s) deleted inside WoW.",
    },
    "log_uninstall_kept": {
        "de": "Lokale Datenbank und Seiten in {path} bleiben erhalten.",
        "en": "Local database and pages in {path} are kept.",
    },
    "err_uninstall_failed": {"de": "Deinstallation fehlgeschlagen: {error}", "en": "Uninstall failed: {error}"},
    "err_uninstall_unsafe": {
        "de": "Verweigert: {path} sieht nicht wie die StatTracker-Addon-Installation aus.",
        "en": "Refused: {path} does not look like the StatTracker addon installation.",
    },

    # ---------------------------------------------------------------- settings
    "settings_variants": {"de": "Aktivierte Spielversionen:", "en": "Enabled game versions:"},
    "settings_variants_hint": {
        "de": "Nur aktivierte Spielversionen erscheinen in der Auswahl. Getestet: Retail und WoW Forever. "
              "Alle anderen Spielversionen sind ungetestet und lassen sich nicht aktivieren; BC Anniversary stellt keine Statistiken bereit "
              "und funktioniert nicht.",
        "en": "Only enabled game versions appear in the selection. Tested: Retail and WoW Forever. "
              "All other game versions are untested and cannot be enabled; BC Anniversary provides no statistics "
              "and does not work.",
    },
    "settings_variant_untested": {"de": "Ungetestet: noch nicht freigeschaltet", "en": "Untested: not available yet"},
    "settings_check_updates": {"de": "Beim Start nach Updates suchen", "en": "Check for updates at start"},
    "settings_read_icons": {
        "de": "Item-Icons beim Einlesen aus den Spieldateien lesen",
        "en": "Read item icons from the game files when importing",
    },
    "settings_read_icons_hint": {
        "de": "Die Bilder gehören Blizzard. Sie werden nur auf diesem Rechner aus deiner WoW-Installation gelesen und in den "
              "Verlaufsseiten gezeigt; eine Seite, die du weitergibst, enthält sie. Bereits gelesene Icons bleiben auch bei "
              "ausgeschalteter Option sichtbar.",
        "en": "The pictures belong to Blizzard. They are read on this computer from your WoW installation only and shown on "
              "the history pages; a page you pass on contains them. Icons read earlier stay visible when this is off.",
    },
    "settings_none_selected": {
        "de": "Mindestens eine Spielversion muss aktiviert sein.",
        "en": "At least one game version must be enabled.",
    },
    "btn_close": {"de": "Schließen", "en": "Close"},

    # ------------------------------------------------------------------- about
    # ---------------------------------------------------------- main window (Qt): tabs, status bar, design
    "tab_settings": {"de": "Einstellungen", "en": "Settings"},
    "tab_page": {"de": "Seite", "en": "Page"},
    "tab_goals": {"de": "Ziele", "en": "Goals"},
    "goals_intro": {"de": "Persönliche Ziele der Statistik-Seite. Sie stehen dort als Liste unter den Top 5, mit Stand, Prozent und der geschätzten Restzeit.", "en": "Personal goals of the stats page. They are listed there below the Top 5, with what is reached, the percentage and the estimated time left."},
    "goals_new": {"de": "Neues Ziel", "en": "New goal"},
    "goals_lbl_kind": {"de": "Art", "en": "Kind"},
    "goals_lbl_stat": {"de": "Statistik", "en": "Statistic"},
    "goals_lbl_for": {"de": "Für", "en": "For"},
    "goals_lbl_target": {"de": "Zielzahl", "en": "Target"},
    "goals_lbl_days": {"de": "Prognose aus den letzten Tagen", "en": "Forecast from the last days"},
    "goals_btn_add": {"de": "Ziel hinzufügen", "en": "Add goal"},
    "goals_btn_remove": {"de": "Markiertes Ziel entfernen", "en": "Remove the marked goal"},
    "goals_account": {"de": "Alle Charaktere", "en": "All characters"},
    "goals_faction": {"de": "Fraktion {name}", "en": "Faction {name}"},
    "goals_kind_stat": {"de": "Statistik", "en": "Statistic"},
    "goals_kind_played": {"de": "Spielzeit", "en": "Played time"},
    "goals_kind_level": {"de": "Level", "en": "Level"},
    "goals_kind_gold": {"de": "Gold (Kontostand)", "en": "Gold (what you own)"},
    "goals_unit_gold": {"de": "Gold", "en": "gold"},
    "goals_unit_hours": {"de": "Stunden", "en": "hours"},
    "goals_row": {"de": "{name}  ·  {who}  ·  Ziel {target}  ·  {days} Tage", "en": "{name}  ·  {who}  ·  target {target}  ·  {days} days"},
    "goals_need_stat": {"de": "Wähle zuerst eine Statistik.", "en": "Choose a statistic first."},
    "goals_need_target": {"de": "Gib eine Zielzahl über 0 ein.", "en": "Enter a target above 0."},
    "log_goals_saved": {"de": "{variant}: {count} Ziele gespeichert.", "en": "{variant}: {count} goals saved."},
    "tab_top5": {"de": "Top 5", "en": "Top 5"},
    "tab_chars": {"de": "Charaktere", "en": "Characters"},
    "tab_chat": {"de": 'Chat', "en": 'Chat'},
    "chat_enable": {"de": 'KI-Chat einschalten', "en": 'Switch on the AI chat'},
    "chat_intro": {"de": 'Fragen zu deinen gespeicherten Statistiken an ein Modell, das auf diesem Rechner läuft (Ollama oder Magnitude, selbst zu installieren). StatTracker spricht nur mit diesem Rechner. Jede Frage gilt für sich, nichts wird gespeichert.', "en": 'Questions about your stored statistics to a model that runs on this computer (Ollama or Magnitude, installed by you). StatTracker only talks to this computer. Every question stands on its own, nothing is kept.'},
    "chat_model": {"de": 'Modell:', "en": 'Model:'},
    "chat_refresh": {"de": 'Neu suchen', "en": 'Search again'},
    "chat_both": {"de": 'Beide', "en": 'Both'},
    "chat_warning": {"de": 'Kleine Modelle ordnen Daten ohne Jahreszahl oft falsch zu. Schreib das Jahr dazu („seit 1. Dezember 2026“) und prüfe wichtige Antworten.', "en": 'Small models often misplace dates without a year. Write the year (“since 1 December 2026”) and check answers that matter.'},
    "chat_tested": {"de": 'Mit 15 deutschen Testfragen geprüft: Qwen4 35B (15 richtig), gemma4:e4b (11 richtig). Andere Modelle können deutlich schlechter sein.', "en": 'Tried with 15 questions in German: Qwen4 35B (15 right), gemma4:e4b (11 right). Other models can be much worse.'},
    "chat_question": {"de": 'Deine Frage, z. B. „Wie oft ist mein Jäger seit 1. Dezember 2026 gestorben?“', "en": 'Your question, e.g. “How often has my hunter died since 1 December 2026?”'},
    "chat_ask": {"de": 'Fragen', "en": 'Ask'},
    "chat_cancel": {"de": 'Abbrechen', "en": 'Cancel'},
    "chat_searching": {"de": 'Suche Modelle …', "en": 'Looking for models …'},
    "chat_no_models": {"de": 'Kein Modell gefunden. Läuft Ollama oder Magnitude?', "en": 'No model found. Is Ollama or Magnitude running?'},
    "chat_not_running": {"de": 'nicht erreichbar', "en": 'not reachable'},
    "chat_not_running_tip": {"de": '{name} läuft auf diesem Rechner nicht oder antwortet nicht.', "en": '{name} is not running on this computer or does not answer.'},
    "chat_cloud_model": {"de": 'Cloud-Modell: läuft nicht auf diesem Rechner und wird nicht benutzt.', "en": 'Cloud model: it does not run on this computer and is not used.'},
    "chat_server_title": {"de": 'Zugriff für andere KI-Programme', "en": 'Access for other AI programs'},
    "chat_server_enable": {"de": 'Andere Programme dürfen die Statistiken abfragen (MCP)', "en": 'Other programs may ask for the statistics (MCP)'},
    "chat_server_hint": {"de": 'Nur lesend, ohne Netzwerk-Port: Das KI-Programm startet StatTracker selbst. Nutzt es ein Cloud-Modell, verlassen die abgefragten Daten (auch Charakternamen und Spielzeiten) deinen Rechner. Diesen Eintrag im KI-Programm unter MCP-Server einfügen:', "en": 'Read-only, without a network port: the AI program starts StatTracker itself. If it uses a cloud model, the data it asks for (character names and play times too) leave your computer. Add this entry to the MCP servers of the AI program:'},
    "chat_server_copy": {"de": 'Eintrag kopieren', "en": 'Copy entry'},
    "update_server_running": {"de": 'Das Update wurde nicht angewendet: Ein KI-Programm nutzt StatTracker gerade. Schließe es (nicht nur das Fenster) und suche dann erneut nach Updates. Nichts wurde geändert.', "en": 'The update was not applied: an AI program is using StatTracker. Quit that program (not only its window), then check for updates again. Nothing was changed.'},
    "chat_thinking": {"de": 'Das Modell arbeitet … das kann einige Minuten dauern.', "en": 'The model is working … this can take a few minutes.'},
    "chat_cancelled": {"de": 'Abgebrochen.', "en": 'Cancelled.'},
    "chat_no_data": {"de": 'Für diese Spielversion sind noch keine Daten eingelesen.', "en": 'No data has been read for this game version yet.'},
    "chat_call_failed": {"de": 'ohne Ergebnis', "en": 'no result'},
    "chat_stopped_rounds": {"de": 'Das Modell hat zu keiner Antwort gefunden.', "en": 'The model did not get to an answer.'},
    "chat_stopped_empty": {"de": 'Das Modell hat leer geantwortet.', "en": 'The model sent an empty answer.'},
    "chat_err_unreachable": {"de": '{name} ist nicht erreichbar. Läuft das Programm?', "en": '{name} cannot be reached. Is it running?'},
    "chat_err_timeout": {"de": '{name} hat nicht rechtzeitig geantwortet.', "en": '{name} did not answer in time.'},
    "chat_err_redirect": {"de": '{name} wollte an eine andere Adresse weiterleiten. Abgebrochen.', "en": '{name} tried to redirect to another address. Stopped.'},
    "chat_err_http": {"de": '{name} meldet einen Fehler (Einzelheiten im Protokoll). Ist das Modell geladen?', "en": '{name} reports an error (details in the log). Is the model loaded?'},
    "chat_err_bad_reply": {"de": '{name} hat unverständlich geantwortet.', "en": '{name} sent an answer that cannot be read.'},
    "chat_err_unknown_model": {"de": '{name} kennt dieses Modell nicht mehr. Neu suchen.', "en": '{name} no longer knows this model. Search again.'},
    "chat_err_cloud_model": {"de": 'Cloud-Modelle werden nicht benutzt.', "en": 'Cloud models are not used.'},
    "chat_err_context_full": {"de": 'Die Frage braucht mehr Platz, als das Modell hat. Frag enger.', "en": 'The question needs more room than the model has. Ask more narrowly.'},
    "chat_err_other": {"de": 'Die Frage ist fehlgeschlagen ({error}).', "en": 'The question failed ({error}).'},
    "chars_intro": {
        "de": "Hier legst du fest, welche Charaktere die Seite und die Excel-Datei weglassen. Im Formular wählst du eine Art (Klasse, Rasse, Fraktion, Realm, Charakter oder Level), den Wert und die Ziele und nimmst die Regel in die Liste auf. Erst „Anwenden“ speichert die Liste und schreibt die Seite neu. Die Regeln bleiben in der Liste, bis du sie entfernst. Mehrere Regeln gelten zusammen: ein Charakter fehlt, sobald eine davon ihn trifft. Die Datenbank behält immer alles. Jede Spielversion hat ihre eigene Liste.",
        "en": "Here you set which characters the page and the Excel file leave out. In the form you pick a type (class, race, faction, realm, character or level), the value and the targets and add the rule to the list. Only “Apply” saves the list and writes the page again. The rules stay in the list until you take them out. Several rules work together: a character is left out as soon as one of them applies to it. The database always keeps everything. Every game version has its own list.",
    },
    "lbl_game_version": {"de": "Spielversion:", "en": "Game version:"},
    "chars_group": {"de": "Ignorieren – {variant}", "en": "Ignore – {variant}"},
    "chars_kind": {"de": "Art", "en": "Type"},
    "chars_kind_level": {"de": "Level unter", "en": "Level under"},
    "chars_value": {"de": "Wert", "en": "Value"},
    "chars_for": {"de": "Gilt für", "en": "Applies to"},
    "chars_add": {"de": "Zur Liste hinzufügen", "en": "Add to the list"},
    "chars_list_title": {"de": "Regeln in der Liste", "en": "Rules in the list"},
    "chars_list_kind": {"de": "Art", "en": "Type"},
    "chars_list_value": {"de": "Wert", "en": "Value"},
    "chars_list_for": {"de": "Gilt für", "en": "Applies to"},
    "chars_col_count": {"de": "Trifft", "en": "Hits"},
    "chars_col_page": {"de": "Seite", "en": "Page"},
    "chars_col_excel": {"de": "Excel", "en": "Excel"},
    "chars_remove": {"de": "Markierte entfernen", "en": "Remove ticked"},
    "chars_counter": {
        "de": "Seite: {page} von {total} ausgeblendet · Excel: {excel} von {total}",
        "en": "Page: {page} of {total} hidden · Excel: {excel} of {total}",
    },
    "chars_pending": {"de": "Geändert, noch nicht angewendet.", "en": "Changed, not applied yet."},
    "chars_value_invalid": {
        "de": "Der Wert passt auf keinen Eintrag der Liste. Bitte einen Eintrag wählen.",
        "en": "The value does not fit an entry of the list. Please pick an entry.",
    },
    "chars_apply": {"de": "Anwenden", "en": "Apply"},
    "chars_apply_note": {
        "de": "Anwenden speichert die Liste und schreibt die Seite dieser Spielversion und ihre Verlaufsseiten sofort neu; die Verlaufsseiten ausgeblendeter Charaktere werden gelöscht und entstehen wieder, wenn die Regel entfernt wird. Die Seiten der anderen Spielversionen folgen beim nächsten Einlesen, die Excel-Datei beim nächsten Export.",
        "en": "Apply saves the list and writes the page of this game version and its history pages again at once; the history pages of characters that are left out are deleted and come back when the rule is taken out. The pages of the other game versions follow at the next import, the Excel file at the next export.",
    },
    "log_chars_saved": {"de": "Ignorieren gespeichert ({variant}): {count} Regeln.", "en": "Ignore saved ({variant}): {count} rules."},
    "status_busy_chars_read": {"de": "Charaktere werden gelesen ...", "en": "Reading the characters ..."},
    "chars_del_group": {"de": "Löschen – {variant}", "en": "Delete – {variant}"},
    "chars_del_note": {
        "de": "Löscht Charaktere endgültig aus der Datenbank dieser Spielversion. Vorher wird eine Sicherung angelegt (Ordner backups/delete). Gelöschte Charaktere kommen auf die Blacklist, damit das Einlesen sie nicht zurückholt. Alles andere (Klasse, Rasse, Level …) geht über „Ignorieren“.",
        "en": "Deletes characters for good from the database of this game version. A copy is made first (folder backups/delete). Deleted characters go on the blacklist, so that the import does not bring them back. Everything else (class, race, level ...) is done with “Ignore”.",
    },
    "chars_del_char": {"de": "Charakter", "en": "Character"},
    "chars_del_add": {"de": "Zur Löschliste hinzufügen", "en": "Add to the delete list"},
    "chars_bank_group": {"de": "Bankcharaktere · {variant}", "en": "Bank characters · {variant}"},
    "chars_bank_note": {"de": "Ein Bankcharakter bleibt überall sichtbar. Nur wo Zonen verglichen werden (Leveln, Ertrag), zählt er nicht mit.", "en": "A bank character stays visible everywhere. Only where zones are compared (leveling, yield) it is not counted."},
    "chars_bank_add": {"de": "Als Bankcharakter merken", "en": "Mark as bank character"},
    "chars_bank_empty": {"de": "Kein Bankcharakter.", "en": "No bank character."},
    "log_bank_saved": {"de": "Bankcharaktere {variant} gespeichert: {count}", "en": "Bank characters {variant} saved: {count}"},
    "chars_del_list_title": {"de": "Zum Löschen vorgemerkt", "en": "Marked for deleting"},
    "chars_del_col_class": {"de": "Klasse", "en": "Class"},
    "chars_del_col_level": {"de": "Level", "en": "Level"},
    "chars_del_preview": {"de": "Diese Liste löscht {count} Charaktere.", "en": "This list deletes {count} characters."},
    "chars_bl_title": {
        "de": "Blacklist: gelöschte Charaktere, die das Einlesen überspringt",
        "en": "Blacklist: deleted characters that the import skips",
    },
    "chars_bl_remove": {"de": "Markierte von der Blacklist entfernen", "en": "Remove ticked from the blacklist"},
    "chars_bl_removed": {
        "de": "{count} Einträge von der Blacklist entfernt. Beim nächsten Einlesen werden diese Charaktere wieder gelesen, soweit die Datei sie noch enthält.",
        "en": "{count} entries removed from the blacklist. At the next import these characters are read again, as far as the file still holds them.",
    },
    "chars_bl_empty": {"de": "Die Blacklist ist leer.", "en": "The blacklist is empty."},
    "chars_del_empty": {"de": "Die Löschliste ist leer.", "en": "The delete list is empty."},
    "chars_del_cancelled": {"de": "Abgebrochen, es wurde nichts gelöscht.", "en": "Cancelled, nothing was deleted."},
    "chars_del_ask": {
        "de": "{count} Charaktere endgültig aus der Datenbank von {variant} löschen?\n\n{names}\n\nVorher wird eine Sicherung in {folder} angelegt; nur aus ihr lässt sich das rückgängig machen. Die Charaktere kommen auf die Blacklist, damit das Einlesen sie nicht zurückholt.",
        "en": "Delete {count} characters for good from the database of {variant}?\n\n{names}\n\nA copy is made first in {folder}; only from it can this be undone. The characters go on the blacklist, so that the import does not bring them back.",
    },
    "chars_del_more": {"de": "… und {count} weitere", "en": "... and {count} more"},
    "chars_del_blacklist_failed": {
        "de": "Die Blacklist konnte nicht gespeichert werden, es wurde nichts gelöscht.",
        "en": "The blacklist could not be saved, nothing was deleted.",
    },
    "chars_del_failed": {
        "de": "Es wurde nichts gelöscht, die Blacklist ist wie vorher (siehe Protokoll).",
        "en": "Nothing was deleted, the blacklist is as it was (see the log).",
    },
    "chars_del_stuck": {
        "de": "Die Blacklist konnte nicht zurückgesetzt werden: die Charaktere stehen noch auf ihr, obwohl nichts gelöscht wurde. Sie lassen sich in der Liste entfernen.",
        "en": "The blacklist could not be set back: the characters are still on it although nothing was deleted. They can be taken off in the list.",
    },
    "log_chars_deleted": {"de": "Gelöscht ({variant}): {count} Charaktere.", "en": "Deleted ({variant}): {count} characters."},
    "status_busy_delete": {"de": "Charaktere werden gelöscht ...", "en": "Deleting characters ..."},
    "chars_read_failed": {
        "de": "Die Daten dieser Spielversion konnten nicht gelesen werden (siehe Protokoll).",
        "en": "The data of this game version could not be read (see the log).",
    },
    "top5_group": {"de": "Die fünf Kacheln oben auf der Seite", "en": "The five tiles at the top of the page"},
    "top5_intro": {
        "de": "Jede Kachel zeigt einen Wert aus dem neuesten Scan der Charaktere: eine Statistik, zusammengefasst als Summe, Durchschnitt oder Maximum über alle Charaktere, eine Klasse, Rasse, Fraktion, einen Realm oder einen einzelnen Charakter. Eine Zeile ohne Statistik bleibt leer. Jede Spielversion hat ihre eigenen Kacheln: Die Einstellung gilt für die oben gewählte Version, ihre Seite wird sofort neu geschrieben.",
        "en": "Each tile shows one value from the newest scan of the characters: a statistic, combined as a sum, an average or a maximum over all characters, a class, a race, a faction, a realm or one single character. A row without a statistic stays empty. Every game version has its own tiles: the setting is for the version chosen above, and its page is written again at once.",
    },
    "top5_col_stat": {"de": "Statistik", "en": "Statistic"},
    "top5_col_agg": {"de": "Wert als", "en": "Value as"},
    "top5_col_scope": {"de": "für", "en": "for"},
    "top5_col_value": {"de": "Auswahl", "en": "Choice"},
    "top5_none": {"de": "– keine –", "en": "– none –"},
    "top5_scope_char": {"de": "Charakter", "en": "Character"},
    "top5_apply": {"de": "Speichern und Seite neu schreiben", "en": "Save and write the page again"},
    "top5_no_data": {"de": "Für diese Spielversion gibt es noch keine Daten. Zuerst Daten einlesen.", "en": "There is no data for this game version yet. Read the data first."},
    "top5_row_invalid": {"de": "Top 5, Zeile {n}: Die Statistik passt nicht auf genau einen Eintrag der Liste, die Zeile bleibt leer.",
                         "en": "Top 5, row {n}: the statistic does not fit exactly one entry of the list, the row stays empty."},
    "top5_value_invalid": {"de": "Top 5, Zeile {n}: Die Auswahl passt nicht auf genau einen Eintrag der Liste, die Zeile bleibt leer.",
                           "en": "Top 5, row {n}: the choice does not fit exactly one entry of the list, the row stays empty."},
    "log_top5_saved": {"de": "Top 5 gespeichert ({variant}): {count} Kacheln.", "en": "Top 5 saved ({variant}): {count} tiles."},
    "top5_discarded": {"de": "Nicht gespeicherte Änderungen der anderen Spielversion wurden verworfen.", "en": "Changes to the other game version that were not saved were dropped."},
    "log_top5_page": {"de": "Seite neu geschrieben: {path}", "en": "Page written again: {path}"},
    "log_top5_page_fail": {"de": "Die Seite konnte nicht neu geschrieben werden.", "en": "The page could not be written again."},
    "status_busy_top5": {"de": "Seite wird neu geschrieben ...", "en": "Writing the page again ..."},
    "page_building": {"de": "Die Seite wird erzeugt ...", "en": "The page is being made ..."},
    "log_pages_built": {"de": "Seiten erzeugt: {versions}", "en": "Pages made: {versions}"},
    "log_page_build_fail": {"de": "Die Seite von {variant} konnte nicht erzeugt werden.", "en": "The page of {variant} could not be made."},
    "status_busy_choices": {"de": "Statistiken werden gelesen ...", "en": "Reading the statistics ..."},
    "grp_game": {"de": "Spiel", "en": "Game"},
    "grp_options": {"de": "Optionen", "en": "Options"},
    "grp_actions": {"de": "Aktionen", "en": "Actions"},
    "grp_addon": {"de": "Addon", "en": "Addon"},
    "lbl_theme": {"de": "Design:", "en": "Design:"},
    "theme_restart": {"de": "Das neue Design gilt nach einem Neustart.", "en": "The new design applies after a restart."},
    "btn_open_browser": {"de": "Im Browser öffnen", "en": "Open in browser"},
    "log_title": {"de": "Protokoll", "en": "Log"},
    "btn_clear_log": {"de": "Leeren", "en": "Clear"},
    "page_missing": {
        "de": "Für diese Spielversion gibt es noch keine Statistik-Seite. Zuerst \"Daten einlesen\" ausführen.",
        "en": "There is no stats page for this game version yet. Read the data first.",
    },
    "status_ready": {"de": "Bereit.", "en": "Ready."},
    "status_busy_parse": {"de": "Daten werden eingelesen ...", "en": "Reading data ..."},
    "status_busy_export": {"de": "Excel-Datei wird erstellt ...", "en": "Making the Excel file ..."},
    "status_busy_update": {"de": "Update wird geladen ...", "en": "Downloading the update ..."},
    "status_busy_addon": {"de": "Addon wird bei GitHub gesucht und geprüft ...", "en": "Looking for the addon at GitHub and checking it ..."},
    "about_title": {"de": "Über StatTracker", "en": "About StatTracker"},
    "about_desc": {
        "de": "Liest die Spielstatistiken deiner WoW-Charaktere über ein kleines Addon aus, "
              "sammelt sie in einer lokalen Datenbank und vergleicht sie in einer Seite oder in Excel. "
              "Alle Daten bleiben auf deinem Rechner.",
        "en": "Reads the game statistics of your WoW characters through a small addon, "
              "collects them in a local database and compares them in a page or in Excel. "
              "All data stays on your computer.",
    },
    "about_repo": {"de": "Repository:", "en": "Repository:"},
    "about_repo_placeholder": {
        "de": "Hinweis: Der Repository-Link ist noch ein Platzhalter. Die Update-Prüfung ist deaktiviert.",
        "en": "Note: the repository link is still a placeholder. The update check is disabled.",
    },
    "about_license": {
        "de": "Lizenz: {license}. Freie Software, bereitgestellt „wie besehen“ ohne Gewährleistung - Nutzung auf eigenes Risiko.",
        "en": "License: {license}. Free software, provided \"as is\" without any warranty - use at your own risk.",
    },

    # ----------------------------------------------------------------- updater
    "update_title": {"de": "Update verfügbar", "en": "Update available"},
    "update_text": {
        "de": "Eine neue Version ist verfügbar: {title}\nInstalliert: {current}",
        "en": "A new version is available: {title}\nInstalled: {current}",
    },
    "btn_update_now": {"de": "Jetzt aktualisieren", "en": "Update now"},
    "btn_open_github": {"de": "GitHub öffnen", "en": "Open GitHub"},
    "btn_later": {"de": "Später", "en": "Later"},
    "update_none": {"de": "Du nutzt die aktuelle Version ({version}).", "en": "You are running the latest version ({version})."},
    "update_check_failed": {"de": "Update-Prüfung fehlgeschlagen: {error}", "en": "Update check failed: {error}"},
    "update_repo_placeholder": {
        "de": "Das Repository ist noch ein Platzhalter - die Update-Prüfung ist deaktiviert.",
        "en": "The repository is still a placeholder - the update check is disabled.",
    },
    "update_downloading": {
        "de": "Update auf {version}: lade herunter und prüfe ...",
        "en": "Update to {version}: downloading and verifying ...",
    },
    "update_failed": {"de": "Update fehlgeschlagen: {error}", "en": "Update failed: {error}"},
    "update_no_asset": {
        "de": "Das Release enthält kein Asset {asset}.",
        "en": "The release has no asset {asset}.",
    },
    "update_applying": {
        "de": "Update wird angewendet, StatTracker startet gleich neu ...",
        "en": "Applying the update, StatTracker restarts in a moment ...",
    },
    "update_not_frozen": {
        "de": "Selbst-Update gibt es nur in der installierten Exe-Version. Neue Version: {url}",
        "en": "Self-update is only available in the installed exe version. New version: {url}",
    },
    "err_no_checksum": {
        "de": "Dieses Release veröffentlicht keine Prüfsummen-Datei - ein ungeprüftes Update wird nicht angewendet.",
        "en": "This release does not publish a checksum file - refusing to apply an unverified update.",
    },
    "err_download": {"de": "Download fehlgeschlagen: {error}", "en": "Download failed: {error}"},
    "err_checksum": {
        "de": "Prüfsumme stimmt nicht (erwartet {expected}, erhalten {actual}). Download verworfen, nichts angewendet.",
        "en": "Checksum mismatch (expected {expected}, got {actual}). Download discarded, nothing applied.",
    },
    "err_bad_zip": {"de": "Die heruntergeladene Datei ist kein gültiges ZIP: {error}", "en": "The downloaded file is not a valid ZIP: {error}"},
    "err_payload_incomplete": {
        "de": "Das Update-Paket ist unvollständig (fehlt: {missing}) - nichts angewendet.",
        "en": "The update package is incomplete (missing: {missing}) - nothing applied.",
    },
    "err_bad_url": {"de": "Unzulässige Download-Adresse: {url}", "en": "Refused download address: {url}"},
    "err_addon_unsafe_entry": {
        "de": "Das Addon-Paket enthält einen unzulässigen Eintrag ({name}) - nichts installiert.",
        "en": "The addon package contains a refused entry ({name}) - nothing installed.",
    },
    "err_addon_layout": {
        "de": "Das Addon-Paket hat nicht den erwarteten Aufbau (ein Ordner StatTracker mit StatTracker.toc und StatTracker.lua) - nichts installiert.",
        "en": "The addon package does not have the expected layout (one folder StatTracker with StatTracker.toc and StatTracker.lua) - nothing installed.",
    },
    "err_addon_missing_file": {
        "de": "Das Addon-Paket ist unvollständig (in der .toc genannt, aber nicht enthalten: {name}) - nichts installiert.",
        "en": "The addon package is incomplete (named in the .toc but not contained: {name}) - nothing installed.",
    },
    "err_addon_too_big": {
        "de": "Das Addon-Paket ist größer als erlaubt ({limit}) - nichts installiert.",
        "en": "The addon package is larger than allowed ({limit}) - nothing installed.",
    },
    "err_addon_too_many": {
        "de": "Das Addon-Paket enthält mehr als {limit} Dateien - nichts installiert.",
        "en": "The addon package contains more than {limit} files - nothing installed.",
    },
    "err_addon_failed": {
        "de": "Das Addon-Paket konnte nicht vorbereitet werden: {error}",
        "en": "The addon package could not be prepared: {error}",
    },
    "err_addon_tag": {
        "de": "Der Tag des neuesten Addon-Releases ist keine Version: {tag}",
        "en": "The tag of the latest addon release is not a version: {tag}",
    },
    "err_addon_version_mismatch": {
        "de": "Die Addon-Version im Paket ({found}) passt nicht zum Release-Tag ({tag}) - nichts installiert.",
        "en": "The addon version in the package ({found}) does not match the release tag ({tag}) - nothing installed.",
    },

    # ------------------------------------------------------------------ parser
    "played_total": {"de": "Gesamte Spielzeit", "en": "Total time played"},
    "played_level": {"de": "Zeit auf dieser Stufe", "en": "Time played this level"},
    "played_category": {"de": "Charakter > Spielzeit", "en": "Character > Time played"},
    "duration_fmt": {
        "de": "{d} Tage, {h} Std., {m} Min., {s} Sek.",
        "en": "{d} days, {h} h, {m} min, {s} s",
    },
    "parse_err_no_chars": {
        "de": "FEHLER: StatTrackerDB enthält keine Charaktere. Im Spiel /statscan ausführen und danach /reload.",
        "en": "ERROR: StatTrackerDB contains no characters. In game run /statscan and then /reload.",
    },
    "parse_err_incomplete_char": {
        "de": "FEHLER: Charakter {key!r} hat ein unvollständiges Format.",
        "en": "ERROR: character {key!r} has an incomplete format.",
    },
    "parse_err_history_table": {
        "de": "FEHLER: 'history' in der Datei hat ein ungültiges Format.",
        "en": "ERROR: 'history' in the file has an invalid format.",
    },
    "parse_err_history_list": {
        "de": "FEHLER: Die Liste älterer Scans von {key!r} hat ein ungültiges Format.",
        "en": "ERROR: the list of older scans of {key!r} has an invalid format.",
    },
    "parse_err_incomplete_history": {
        "de": "FEHLER: Älterer Scan Nr. {n} von {key!r} hat ein unvollständiges Format.",
        "en": "ERROR: older scan no. {n} of {key!r} has an incomplete format.",
    },
    "parse_warn_scan_details": {
        "de": "WARNUNG: {key}: {count} Angaben (Ausrüstung, Ruf) im Scan vom {at} sind unbekannt oder unvollständig und wurden übersprungen.",
        "en": "WARNING: {key}: {count} details (gear, reputation) in the scan from {at} are unknown or incomplete and were skipped.",
    },
    "parse_warn_no_played": {
        "de": "WARNUNG: {key}: keine Spielzeit im Scan vom {at} (im Spiel /statscan wiederholen und auf die Spielzeit-Meldung warten).",
        "en": "WARNING: {key}: no played time in the scan from {at} (repeat /statscan in game and wait for the played-time message).",
    },
    "parse_err_played_invalid": {
        "de": "FEHLER: {key!r}: {field} ist keine gültige Sekundenzahl: {value!r}",
        "en": "ERROR: {key!r}: {field} is not a valid number of seconds: {value!r}",
    },
    "parse_err_template_missing": {"de": "FEHLER: {path} fehlt.", "en": "ERROR: {path} is missing."},
    "parse_err_marker_missing": {
        "de": "FEHLER: Platzhalter fehlt in template.html.",
        "en": "ERROR: placeholder missing in template.html.",
    },
    "parse_err_file_missing": {"de": "FEHLER: Datei nicht gefunden: {path}", "en": "ERROR: file not found: {path}"},
    "parse_err_default_path": {
        "de": "FEHLER: StatTracker.lua nicht im Standardpfad gefunden. --input PFAD angeben.",
        "en": "ERROR: StatTracker.lua not found in the default path. Pass --input PATH.",
    },
    "parse_err_multi_accounts": {
        "de": "FEHLER: mehrere Accounts gefunden, --input angeben:\n  {paths}",
        "en": "ERROR: several accounts found, pass --input:\n  {paths}",
    },
    "parse_err_db_too_new": {
        "de": "FEHLER: Die Datenbank {path} hat das Schema {found}, dieses StatTracker kennt nur bis Schema {known}. "
              "StatTracker aktualisieren; die Datenbank wurde nicht verändert.",
        "en": "ERROR: the database {path} has schema {found}, this StatTracker only knows up to schema {known}. "
              "Update StatTracker; the database was not changed.",
    },
    "parse_err_data_too_new": {
        "de": "FEHLER: Die Datei {path} hat das Datenformat {found!r}, dieses StatTracker versteht nur Datenformate "
              "bis {known}. StatTracker aktualisieren; es wurde nichts gelesen und nichts geändert.",
        "en": "ERROR: the file {path} has data format {found!r}, this StatTracker only understands data formats "
              "up to {known}. Update StatTracker; nothing was read and nothing was changed.",
    },
    "parse_err_backup_failed": {
        "de": "FEHLER: Das Backup der Datenbank ist fehlgeschlagen, es wurde nichts geändert. "
              "Freien Platz und Schreibrechte im Ordner der Datenbank prüfen. {error}",
        "en": "ERROR: the backup of the database failed, nothing was changed. "
              "Check the free space and write permission in the database folder. {error}",
    },
    "parse_err_db_damaged": {
        "de": "FEHLER: Die Datenbank besteht die Integritätsprüfung nicht. Es wurde nichts geändert und kein Backup "
              "überschrieben oder gelöscht. Eine Sicherung aus {folder} zurückspielen (siehe README). Befund: {found}",
        "en": "ERROR: the database fails its integrity check. Nothing was changed and no backup was replaced or "
              "deleted. Restore a copy from {folder} (see the README). Found: {found}",
    },
    "parse_warn_backup_rotate": {
        "de": "WARNUNG: Alte Backups konnten nicht gelöscht werden: {paths}",
        "en": "WARNING: old backups could not be deleted: {paths}",
    },
    "parse_err_read": {"de": "FEHLER beim Lesen von {path}: {error}", "en": "ERROR reading {path}: {error}"},
    "parse_err_no_db_var": {"de": "FEHLER: StatTrackerDB nicht in der Datei.", "en": "ERROR: StatTrackerDB not in the file."},
    "parse_out_source": {"de": "Quelle:   {path}", "en": "Source:   {path}"},
    "parse_out_scans": {"de": "Scans:    {new} neu, {skipped} bereits in der DB", "en": "Scans:    {new} new, {skipped} already in the DB"},
    "parse_out_sessions": {"de": "Sitzungen: {new} neu, {updated} aktualisiert, {unchanged} unverändert",
                           "en": "Sessions: {new} new, {updated} updated, {unchanged} unchanged"},
    "parse_warn_sessions_skipped": {
        "de": "WARNUNG: Sitzungen: {records} Einträge der Datei sind keine Sitzung und {parts} Angaben darin sind unbrauchbar; sie wurden übersprungen beziehungsweise als unbekannt gespeichert.",
        "en": "WARNING: sessions: {records} entries of the file are no session and {parts} values in them are unusable; they were skipped or stored as unknown.",
    },
    "parse_warn_sessions_too_new": {
        "de": "WARNUNG: Die Sitzungen in der Datei haben die Version {found}, dieses Programm kennt {known}: sie wurden nicht eingelesen (die Scans schon). Bitte das Programm aktualisieren.",
        "en": "WARNING: the sessions in the file have version {found}, this program knows {known}: they were not imported (the scans were). Please update the program.",
    },
    "parse_warn_sessions_invalid": {
        "de": "WARNUNG: Die Sitzungen in der Datei haben nicht die erwartete Form: sie wurden nicht eingelesen (die Scans schon).",
        "en": "WARNING: the sessions in the file do not have the expected form: they were not imported (the scans were).",
    },
    "parse_warn_sessions_failed": {
        "de": "WARNUNG: Die Sitzungen konnten nicht gespeichert werden ({error}); die Scans sind gespeichert.",
        "en": "WARNING: the sessions could not be stored ({error}); the scans are stored.",
    },
    "parse_out_moves": {"de": "Bewegungen: {new} neu, {updated} aktualisiert, {unchanged} unverändert",
                        "en": "Movement: {new} new, {updated} updated, {unchanged} unchanged"},
    "parse_warn_moves_skipped": {
        "de": "WARNUNG: Bewegungen: {count} Angaben der Datei sind unbrauchbar und wurden übersprungen.",
        "en": "WARNING: movement: {count} values of the file are unusable and were skipped.",
    },
    "parse_note_moves_no_scan": {
        "de": "Hinweis:  Bewegungen ohne Scan nicht eingelesen: {keys}. Sie kommen nach dem ersten Scan dieses Charakters dazu.",
        "en": "Note:     movement without a scan not imported: {keys}. It is added after the first scan of that character.",
    },
    "parse_warn_moves_too_new": {
        "de": "WARNUNG: Die Bewegungen in der Datei haben die Version {found}, dieses Programm kennt {known}: sie wurden nicht eingelesen (die Scans schon). Bitte das Programm aktualisieren.",
        "en": "WARNING: the movement in the file has version {found}, this program knows {known}: it was not imported (the scans were). Please update the program.",
    },
    "parse_warn_moves_invalid": {
        "de": "WARNUNG: Die Bewegungen in der Datei haben nicht die erwartete Form: sie wurden nicht eingelesen (die Scans schon).",
        "en": "WARNING: the movement in the file does not have the expected form: it was not imported (the scans were).",
    },
    "parse_warn_moves_failed": {
        "de": "WARNUNG: Die Bewegungen konnten nicht gespeichert werden ({error}); die Scans sind gespeichert.",
        "en": "WARNING: the movement could not be stored ({error}); the scans are stored.",
    },
    "parse_note_sessions_gap": {
        "de": "Hinweis:  Zwischen dem Ende der letzten gespeicherten Sitzung ({stop}) und dem Beginn der ältesten Sitzung in der Datei ({start}) liegen {days} Tage. Sitzungen dazwischen können fehlen: das Addon behält nur eine begrenzte Zahl der letzten Sitzungen des Accounts - am besten regelmäßig einlesen.",
        "en": "Note:     {days} days lie between the end of the last stored session ({stop}) and the start of the oldest session in the file ({start}). Sessions in between may be missing: the addon keeps only a limited number of the latest sessions of the account - best import regularly.",
    },
    "parse_note_no_new": {
        "de": "Hinweis:  Nichts Neues - der neueste Scan in der Datei ist vom {at} ({days} Tage alt). WoW schreibt die Datei erst bei /reload oder Abmelden.",
        "en": "Note:     Nothing new - the newest scan in the file is from {at} ({days} days old). WoW writes the file only on /reload or logout.",
    },
    "parse_note_gap": {
        "de": "Hinweis:  Zwischen dem vorigen Scan von {key} in der DB und dem ältesten Scan in der Datei ({at}) liegen {days} Tage. Scans dazwischen können fehlen: das Addon behält nur eine begrenzte Zahl der letzten Scans je Charakter - am besten nach jeder Spielsitzung einlesen.",
        "en": "Note:     {days} days lie between the previous scan of {key} in the DB and the oldest scan in the file ({at}). Scans made in between may be missing: the addon keeps only a limited number of the latest scans per character - best import after every play session.",
    },
    "parse_out_numbers": {
        "de": "Zahlen:   {count} gespeicherte Werte nach neuer Regel korrigiert",
        "en": "Numbers:  {count} stored values corrected by the current rules",
    },
    "parse_out_backup": {"de": "Backup:   {path}", "en": "Backup:   {path}"},
    "parse_out_db": {"de": "DB:       {path}", "en": "DB:       {path}"},
    "parse_out_html": {
        "de": "HTML:     {path}  ({chars} Charaktere, {stats} Statistiken)",
        "en": "HTML:     {path}  ({chars} characters, {stats} statistics)",
    },
    "parse_out_history": {"de": "Verläufe: {count} geschrieben ({path})", "en": "History:  {count} written ({path})"},
    "parse_warn_top5": {
        "de": "WARNUNG: Die Kacheln der Top 5 sind kein gültiges JSON und werden nicht angezeigt: {error}",
        "en": "WARNING: the tiles of the Top 5 are not valid JSON and are not shown: {error}",
    },
    "del_err_no_db": {"de": "Für diese Spielversion gibt es keine Datenbank.", "en": "There is no database for this game version."},
    "del_note_none": {
        "de": "Keiner der Charaktere steht in der Datenbank, es wurde nichts gelöscht.",
        "en": "None of the characters is in the database, nothing was deleted.",
    },
    "del_out_deleted": {
        "de": "{count} Charaktere gelöscht ({scans} Scans): {keys}",
        "en": "{count} characters deleted ({scans} scans): {keys}",
    },
    "del_warn_page_remove": {
        "de": "WARNUNG: Verlaufsseite von {key} nicht gelöscht: {error}",
        "en": "WARNING: history page of {key} not deleted: {error}",
    },
    "del_warn_page": {
        "de": "WARNUNG: Die Seite konnte nach dem Löschen nicht neu geschrieben werden: {error}",
        "en": "WARNING: the page could not be written again after deleting: {error}",
    },
    "parse_warn_skip": {
        "de": "WARNUNG: Die Liste der gelöschten Charaktere ist kein gültiges JSON und wird nicht angewendet: {error}",
        "en": "WARNING: the list of deleted characters is not valid JSON and is not applied: {error}",
    },
    "parse_note_blacklisted": {
        "de": "Hinweis: {count} Charaktere stehen auf der Liste der gelöschten und wurden nicht eingelesen: {keys}",
        "en": "Note: {count} characters are on the list of deleted ones and were not imported: {keys}",
    },
    "parse_note_merged": {
        "de": "Hinweis: {count} Scans unter einem alten Schlüssel (mit Realm) wurden mit dem Charakter ohne Realm zusammengeführt ({pairs}; {dropped} doppelte entfernt). "
              "Kopie der Datenbank davor: {copy}",
        "en": "Note: {count} scans stored under an old key (with a realm) were merged into the character without a realm ({pairs}; {dropped} duplicates dropped). "
              "Copy of the database made first: {copy}",
    },
    "parse_warn_char_rules": {
        "de": "WARNUNG: Die Regeln zum Ausblenden von Charakteren sind kein gültiges JSON und werden nicht angewendet: {error}",
        "en": "WARNING: the rules that hide characters are not valid JSON and are not applied: {error}",
    },
    "parse_warn_history": {
        "de": "WARNUNG: Verlaufsseiten nicht geschrieben: {error}",
        "en": "WARNING: history pages not written: {error}",
    },
    "parse_out_history_removed": {
        "de": "Verläufe: {count} entfernt, Charakter ausgeblendet ({path})",
        "en": "History:  {count} removed, character hidden ({path})",
    },
    "parse_out_history_merged": {
        "de": "Verläufe: {count} entfernt, Charakter unter dem Schlüssel ohne Realm zusammengeführt ({path})",
        "en": "History:  {count} removed, character merged under the key without a realm ({path})",
    },
    "parse_warn_history_remove": {
        "de": "WARNUNG: Verlaufsseite von {key} nicht entfernt: {error}",
        "en": "WARNING: history page of {key} not removed: {error}",
    },
    "parse_warn_history_char": {
        "de": "WARNUNG: Verlaufsseite von {key} nicht geschrieben: {error}",
        "en": "WARNING: history page of {key} not written: {error}",
    },
    "parse_out_icons": {
        "de": "Icons:    {count} aus den Spieldateien gelesen ({path})",
        "en": "Icons:    {count} read from the game files ({path})",
    },
    "parse_note_icons_missing": {
        "de": "Hinweis:  {count} Item-Icons sind in den Spieldateien nicht zu finden; die Verlaufsseiten zeigen dort das "
              "Symbol des Platzes (neuer Versuch nach dem nächsten Patch des Spiels).",
        "en": "Note:     {count} item icons are not in the game files; the history pages show the slot symbol for them "
              "(tried again after the next patch of the game).",
    },
    "parse_warn_icons": {
        "de": "WARNUNG: Item-Icons nicht gelesen: {error}",
        "en": "WARNING: item icons not read: {error}",
    },

    # ------------------------------------------------------------------- excel
    "xl_err_openpyxl": {
        "de": "FEHLER: openpyxl fehlt. Installieren mit:  pip install openpyxl",
        "en": "ERROR: openpyxl is missing. Install with:  pip install openpyxl",
    },
    "xl_err_no_db": {
        "de": "FEHLER: keine wow_stats*.db in {folder}. Zuerst Daten einlesen.",
        "en": "ERROR: no wow_stats*.db in {folder}. Read the data first.",
    },
    "xl_skip_no_scans": {"de": "{name}: keine Scans, übersprungen", "en": "{name}: no scans, skipped"},
    "xl_skip_hidden": {"de": "{name}: alle Charaktere ausgeblendet, übersprungen", "en": "{name}: all characters hidden, skipped"},
    "xl_hidden_info": {"de": "Blatt '{sheet}': {count} Charaktere ausgeblendet", "en": "Sheet '{sheet}': {count} characters hidden"},
    "xl_err_all_hidden": {
        "de": "FEHLER: alle Charaktere sind ausgeblendet, es gibt nichts zu exportieren.",
        "en": "ERROR: all characters are hidden, there is nothing to export.",
    },
    "xl_err_no_scans": {"de": "FEHLER: in keiner Datenbank sind Scans vorhanden.", "en": "ERROR: no database contains scans."},
    "xl_err_permission": {
        "de": "FEHLER: {path} kann nicht geschrieben werden. Ist die Datei in Excel geöffnet?",
        "en": "ERROR: {path} cannot be written. Is the file open in Excel?",
    },
    "xl_sheet_info": {
        "de": "Blatt '{sheet}': {chars} Charaktere, {stats} Statistiken (aus {db})",
        "en": "Sheet '{sheet}': {chars} characters, {stats} statistics (from {db})",
    },
    "xl_file": {"de": "Datei: {path}", "en": "File: {path}"},
    "xl_col_category": {"de": "Kategorie", "en": "Category"},
    "xl_col_stat": {"de": "Statistik", "en": "Statistic"},
    "xl_col_unit": {"de": "Einheit", "en": "Unit"},
    "xl_col_diff": {"de": "Unterschied", "en": "Differs"},
    "xl_yes": {"de": "ja", "en": "yes"},
    "xl_no": {"de": "nein", "en": "no"},
    "unit_num": {"de": "Zahl", "en": "Number"},
    "unit_gold": {"de": "Gold", "en": "Gold"},
    "unit_hours": {"de": "Std.", "en": "Hours"},
    "unit_text": {"de": "Text", "en": "Text"},
    "unit_mix": {"de": "Mix", "en": "Mixed"},

    # ------------------------------------------- derived statistics (stat_derive.py)
    "derive_kills_pve": {"de": "Kreaturen getötet pro Std.", "en": "Creatures killed per hour"},
    "derive_kills_pvp": {"de": "Ehrenhafte Siege pro Std.", "en": "Honorable kills per hour"},
    "derive_deaths": {"de": "Tode pro Std.", "en": "Deaths per hour"},
    "derive_gold": {"de": "Erhaltenes Gold pro Std. (in Gold)", "en": "Gold acquired per hour (in gold)"},
    "derive_recent_kills": {"de": "Kreaturen getötet", "en": "Creatures killed"},
    "derive_recent_killing_blows": {"de": "Todesstöße", "en": "Killing blows"},
    "derive_recent_deaths": {"de": "Tode", "en": "Deaths"},
    "derive_recent_gold": {"de": "Erhaltenes Gold (in Gold)", "en": "Gold acquired (in gold)"},
    "derive_reason_no_compare": {"de": "noch zu wenig Spielzeit", "en": "too little played time yet"},
    "derive_reason_counter_fell": {"de": "Zähler ist gesunken", "en": "counter went down"},
    "derive_reason_no_played": {"de": "keine Spielzeit", "en": "no played time"},
    "derive_reason_too_little_played": {"de": "zu wenig Spielzeit", "en": "too little played time"},
    "derive_reason_no_stat": {"de": "Statistik fehlt", "en": "statistic missing"},
    "derive_reason_no_chars": {"de": "kein Charakter verwertbar", "en": "no usable character"},

    # --------------------------------------------------- stats page (template.html)
    "html_title": {"de": "WoW-StatTracker", "en": "WoW-StatTracker"},
    "html_footer_version": {"de": "Version {version}", "en": "Version {version}"},
    "html_generated": {
        "de": "Erzeugt: {generated} · {chars} Charaktere · {stats} Statistiken",
        "en": "Generated: {generated} · {chars} characters · {stats} statistics",
    },
    "html_no_data": {"de": "Keine Daten.", "en": "No data."},
    "html_search": {"de": "Statistik suchen ...", "en": "Search statistics ..."},
    "html_all_cats": {"de": "Alle Kategorien", "en": "All categories"},
    "html_suggest_total": {"de": "Treffer: {n} \u2013 Enter zeigt alle in der Tabelle", "en": "Matches: {n} \u2013 Enter shows them all in the table"},
    "html_suggest_none": {"de": "Keine Treffer", "en": "No matches"},
    "html_snapshot": {"de": "Momentaufnahme vom {when}: Auswahl und Filter wie im Programm, die Bedienelemente sind gesperrt.",
                      "en": "Snapshot of {when}: selection and filters as in the program, the controls are locked."},
    "html_only_diff": {"de": "nur Unterschiede", "en": "differences only"},
    "html_hide_empty": {"de": "leere ausblenden", "en": "hide empty"},
    "html_map_title": {"de": "Karte", "en": "Map"},
    "html_map_time": {"de": "Zeit", "en": "Time"},
    "html_map_flights": {"de": "Flüge", "en": "Flights"},
    "html_map_both": {"de": "Zeit + Flüge", "en": "Time + flights"},
    "html_map_flights_note": {"de": "Eine Linie ist eine Flugroute, je öfter geflogen, desto dicker. Ein Klick in der Liste zeigt nur diese Route.", "en": "A line is a flight route, thicker the more often it was flown. A click in the list shows only that route."},
    "html_map_routes_all": {"de": "Alle Strecken", "en": "All routes"},
    "html_map_none": {"de": "Für die ausgewählten Charaktere liegt nichts auf der Karte.", "en": "Nothing of the ticked characters lies on the map."},
    "html_map_off": {"de": "Ohne Kartenpunkt:", "en": "Not on the map:"},
    "html_map_less": {"de": "weniger", "en": "less"},
    "html_map_more": {"de": "mehr", "en": "more"},
    "html_map_note": {"de": "Die Farbe einer Zone zeigt die Menge, den Wert zeigt der Mauszeiger. Ohne Umriss steht ein Kreis in der Mitte der Zone. Karte © Blizzard Entertainment.", "en": "The color of a zone shows how much, hover over it for the figure. Without an outline a circle stands in the middle of the zone. Map © Blizzard Entertainment."},
    "html_movemap_link": {"de": "Bewegungskarte öffnen", "en": "Open the movement map"},
    "html_movemap_title": {"de": "Bewegungskarte", "en": "Movement map"},
    "html_movemap_char": {"de": "Charakter", "en": "Character"},
    "html_movemap_all": {"de": "Alle", "en": "All"},
    "html_movemap_way": {"de": "Fortbewegung", "en": "Way of moving"},
    "html_movemap_allways": {"de": "Alle Arten", "en": "All ways"},
    "html_movemap_show": {"de": "Färben nach", "en": "Colored by"},
    "html_movemap_show_move": {"de": "Bewegung", "en": "Movement"},
    "html_movemap_show_stay": {"de": "Aufenthalt", "en": "Stay"},
    "html_movemap_show_combat": {"de": "Kampf", "en": "Combat"},
    "html_movemap_show_xp": {"de": "Erfahrung", "en": "Experience"},
    "html_movemap_show_gold": {"de": "Gold verdient", "en": "Gold earned"},
    "html_movemap_show_deaths": {"de": "Tode", "en": "Deaths"},
    "html_movemap_field_xp": {"de": "XP/h im Umfeld", "en": "XP/h around here"},
    "html_movemap_field_gold": {"de": "Gold/h im Umfeld", "en": "Gold/h around here"},
    "html_movemap_strength": {"de": "Stärke", "en": "Strength"},
    "html_movemap_continent": {"de": "Kontinent", "en": "Continent"},
    "html_movemap_back": {"de": "Zurück zum Kontinent", "en": "Back to the continent"},
    "html_movemap_stats": {"de": "Zurück zur Statistik", "en": "Back to the statistics"},
    "html_movemap_travel": {"de": "Mounts and more", "en": "Mounts and more"},
    "html_movemap_flown": {"de": "Flugrouten (zählen nicht mit): {count}", "en": "Flight paths (not counted): {count}"},
    "html_movemap_time": {"de": "Bewegungszeit", "en": "Time on the move"},
    "html_movemap_stay": {"de": "Aufenthalt", "en": "Time in the zone"},
    "html_movemap_since": {"de": "seit {date}", "en": "since {date}"},
    "html_movemap_of_moving": {"de": "davon in Bewegung", "en": "of it moving"},
    "html_movemap_of_combat": {"de": "davon im Kampf", "en": "of it in combat"},
    "html_movemap_of_dead": {"de": "davon tot", "en": "of it dead"},
    "html_movemap_of_rested": {"de": "davon erholt", "en": "of it resting"},
    "html_movemap_of_group": {"de": "davon in Gruppe", "en": "of it in a group"},
    "html_movemap_of_afk": {"de": "davon AFK", "en": "of it AFK"},
    "html_movemap_flight": {"de": "Flugroute", "en": "Flight path"},
    "html_movemap_flown_all": {"de": "Flugrouten: {count}", "en": "Flight paths: {count}"},
    "html_movemap_flown_part": {"de": "Flugrouten: {count}, Zeit nur von {timed}", "en": "Flight paths: {count}, time of {timed} only"},
    "html_movemap_note_flights": {"de": "Gezählt werden Bewegung und Flugzeit, ohne Instanzen. Karte © Blizzard Entertainment.", "en": "Movement and time on flight paths are counted, without instances. Map © Blizzard Entertainment."},
    "html_movemap_none": {"de": "Für diese Auswahl ist keine Bewegung aufgezeichnet.", "en": "No movement is recorded for this selection."},
    "html_movemap_note": {"de": "Gezählt wird nur Bewegung, ohne Flugrouten und Instanzen. Karte © Blizzard Entertainment.", "en": "Only movement is counted, without flight paths and instances. Map © Blizzard Entertainment."},
    "html_movemap_zoom": {"de": "Mausrad oder + und − zum Zoomen, Ziehen zum Verschieben.", "en": "Mouse wheel or + and − to zoom, drag to move."},
    "html_movemap_click": {"de": "Ein Klick auf eine Zone zeigt sie genauer.", "en": "Click a zone to see it closer."},
    "html_movemap_way_foot": {"de": "Zu Fuß", "en": "On foot"},
    "html_movemap_way_swim": {"de": "Schwimmen", "en": "Swimming"},
    "html_movemap_way_mount": {"de": "Bodenmount", "en": "Ground mount"},
    "html_movemap_way_fly": {"de": "Flugmount", "en": "Flying mount"},
    "html_movemap_way_travel": {"de": "Reisegestalt", "en": "Travel Form"},
    "html_movemap_way_cat": {"de": "Katzengestalt", "en": "Cat Form"},
    "html_movemap_way_bear": {"de": "Bärengestalt", "en": "Bear Form"},
    "html_movemap_way_aquatic": {"de": "Wassergestalt", "en": "Aquatic Form"},
    "html_movemap_way_flightform": {"de": "Fluggestalt", "en": "Flight Form"},
    "html_movemap_way_moonkin": {"de": "Mondkingestalt", "en": "Moonkin Form"},
    "html_movemap_way_treant": {"de": "Treantgestalt", "en": "Treant Form"},
    "html_movemap_way_tree": {"de": "Baum des Lebens", "en": "Tree of Life"},
    "html_movemap_way_wolf": {"de": "Geisterwolf", "en": "Ghost Wolf"},
    "html_movemap_way_cheetah": {"de": "Aspekt des Geparden", "en": "Aspect of the Cheetah"},
    "html_movemap_way_pack": {"de": "Aspekt des Rudels", "en": "Aspect of the Pack"},
    "html_movemap_way_other": {"de": "Anderes", "en": "Other"},
    "parse_out_maps": {"de": "Karten:   {count} Kartenbilder gespeichert in {path}", "en": "Maps:     {count} map pictures saved to {path}"},
    "parse_note_maps_missing": {"de": "HINWEIS: {count} Kartenbilder konnten nicht aus den Spieldateien gelesen werden.", "en": "NOTE: {count} map pictures could not be read from the game files."},
    "parse_warn_maps": {"de": "WARNUNG: Kartenbilder: {error}", "en": "WARNING: map pictures: {error}"},
    "html_picker_title": {"de": "Charaktere auswählen", "en": "Choose characters"},
    "html_picker_hint": {"de": "Gilt für alles darunter: Karte, Zonen, Gruppen, Spielzeit, Ruf und die Statistik-Tabelle. Die Blöcke darüber ändern sich dadurch nicht. "
                               "Ändern lässt sich die Auswahl im Programmfenster.",
                         "en": "Applies to everything below: map, zones, groups, played time, reputation and the statistics table. The blocks above do not change. "
                               "The selection can be changed in the program window."},
    "html_select_all": {"de": "Alle auswählen", "en": "Select all"},
    "html_deselect_all": {"de": "Alle abwählen", "en": "Deselect all"},
    "html_col_cat": {"de": "Kategorie", "en": "Category"},
    "html_col_stat": {"de": "Statistik", "en": "Statistic"},
    "html_since": {"de": "Erfasst seit {date}", "en": "Tracking since {date}"},
    "html_since_level": {"de": "Erfasst seit {date}, Stufe {level}", "en": "Tracking since {date}, level {level}"},
    "html_count": {"de": "{shown} von {total} Statistiken", "en": "{shown} of {total} statistics"},
    "html_rates_title": {"de": "Raten pro Spielstunde", "en": "Rates per hour played"},
    "html_rates_col_char": {"de": "Charakter", "en": "Character"},
    "html_rates_total": {"de": "Gesamt", "en": "Total"},
    "html_rates_total_of": {"de": "{used} von {of} Charakteren", "en": "{used} of {of} characters"},
    "html_rates_note": {
        "de": "Zähler geteilt durch die gesamte Spielzeit des Charakters (aktueller Scan). "
              "Gesamt = Summe der Zähler / Summe der Stunden, ohne Charaktere mit weniger als {hours} Std. Spielzeit. "
              "„--“ bei Toden und Ehrenhaften Siegen zählt als 0.",
        "en": "Counter divided by the character's total played time (latest scan). "
              "Total = sum of counters / sum of hours, leaving out characters with less than {hours} h played. "
              "“--” for deaths and honorable kills counts as 0.",
    },
    "html_heat_title": {"de": "Wann ich spiele", "en": "When I play"},
    "html_heat_week": {"de": "Wochentag und Uhrzeit", "en": "Weekday and time of day"},
    "html_heat_days": {"de": "Kalender", "en": "Calendar"},
    "html_heat_weekdays": {"de": "Mo,Di,Mi,Do,Fr,Sa,So", "en": "Mon,Tue,Wed,Thu,Fri,Sat,Sun"},
    "html_heat_months": {"de": "Jan,Feb,Mär,Apr,Mai,Jun,Jul,Aug,Sep,Okt,Nov,Dez", "en": "Jan,Feb,Mar,Apr,May,Jun,Jul,Aug,Sep,Oct,Nov,Dec"},
    "html_heat_time": {"de": "Spielzeit", "en": "Play time"},
    "html_heat_gold": {"de": "Gold", "en": "Gold"},
    "html_heat_quests": {"de": "Quests", "en": "Quests"},
    "html_heat_kills": {"de": "Kreaturen", "en": "Creatures"},
    "html_heat_deaths": {"de": "Tode", "en": "Deaths"},
    "html_heat_week_rate": {"de": "Wochentag und Uhrzeit: Durchschnitt pro Spielstunde", "en": "Weekday and time of day: average per hour of play"},
    "html_heat_days_sum": {"de": "Kalender: Summe des Tages", "en": "Calendar: total of the day"},
    "html_heat_chars": {"de": "Charakter und Woche", "en": "Character and week"},
    "html_heat_chars_sum": {"de": "Charakter und Woche: Summe der Woche", "en": "Character and week: total of the week"},
    "html_heat_week_of": {"de": "Woche ab {day}", "en": "week of {day}"},
    "html_heat_per_hour": {"de": "{n} pro Std.", "en": "{n} per h"},
    "html_heat_few": {"de": "Noch in keinem Feld {n} Sitzungen.", "en": "No square has {n} sessions yet."},
    "html_heat_note": {
        "de": "Sitzungen aller Charaktere vom Login bis zum Abmelden (AFK zählt mit), in der Ortszeit dieses Computers. Stärkere Farbe = höherer Wert, "
              "die Zahl steht beim Zeigen auf ein Feld. Der Kalender zeigt höchstens 53 Wochen. Das Addon behält nur eine begrenzte Zahl der letzten Sitzungen: "
              "was nicht rechtzeitig eingelesen wurde, fehlt.",
        "en": "Sessions of all characters from login to logout (AFK counts), in the local time of this computer. Stronger colour = higher figure; "
              "point at a square for it. The calendar shows at most 53 weeks. The addon keeps only a limited number of the latest sessions: what was not "
              "imported in time is missing."},
    "html_heat_rate_note": {
        "de": "Gold (alle Einnahmen, auch Verkäufe und Post), Quests, Kreaturen und Tode sind nur je Sitzung bekannt und werden gleichmäßig über ihre "
              "Dauer verteilt. Ein Feld nach Wochentag und Uhrzeit braucht mindestens {n} Sitzungen.",
        "en": "Gold (everything received, also sales and mail), quests, creatures and deaths are known per session only and are spread evenly over its "
              "time. A square of weekday and time of day needs at least {n} sessions."},
    "html_recent_title": {"de": "Zuletzt dazugekommen", "en": "Added lately"},
    "html_recent_col_char": {"de": "Charakter", "en": "Character"},
    "html_recent_col_since": {"de": "Verglichen mit", "en": "Compared with"},
    "html_recent_col_levels": {"de": "Level", "en": "Levels"},
    "html_recent_played": {"de": "{time} gespielt", "en": "{time} played"},
    "html_recent_per_hour": {"de": "{n} pro Std.", "en": "{n} per h"},
    "html_recent_note": {
        "de": "Zuwachs vom genannten Scan bis zum neuesten: es ist der jüngste Scan mit mindestens {minutes} Minuten weniger Spielzeit. "
              "Ein Zähler, der dazwischen gesunken ist oder fehlt, zeigt keinen Wert.",
        "en": "Growth from the named scan to the newest one: it is the latest scan with at least {minutes} minutes less played time. "
              "A counter that went down in between or is missing shows no value."},
    "html_zones_title": {"de": "Zonen", "en": "Zones"},
    "html_zones_col_zone": {"de": "Zone", "en": "Zone"},
    "html_zones_view_gather": {"de": "Sammeln", "en": "Gathering"},
    "html_zones_view_level": {"de": "Leveln", "en": "Leveling"},
    "html_zones_view_yield": {"de": "Ertrag", "en": "Yield"},
    "html_zones_col_level": {"de": "Level", "en": "Level"},
    "html_zones_col_xph": {"de": "XP/h", "en": "XP/h"},
    "html_zones_col_levelh": {"de": "Level-%/h", "en": "Level %/h"},
    "html_zones_col_quests": {"de": "Quests", "en": "Quests"},
    "html_zones_col_goldh": {"de": "Gold/h", "en": "Gold/h"},
    "html_zones_col_killsh": {"de": "Kills/h", "en": "Kills/h"},
    "html_zones_col_deaths": {"de": "Tode", "en": "Deaths"},
    "html_zones_rate_note": {"de": "Pro Stunde: nur Zeit ohne AFK, in der gezählt wurde, ab 10 Minuten; ab Addon 0.6.4. Gold/h: alles Eingenommene.", "en": "Per hour: only time without AFK in which it was counted, from 10 minutes on; from addon 0.6.4. Gold/h: everything received."},
    "html_zones_bank_note": {"de": "Ohne Bankcharaktere.", "en": "Without bank characters."},
    "html_zones_col_time": {"de": "Zeit", "en": "Time"},
    "html_zones_col_afk": {"de": "davon AFK", "en": "of it AFK"},
    "html_zones_kind_herb": {"de": "Kräuter", "en": "Herbs"},
    "html_zones_kind_mine": {"de": "Bergbau", "en": "Mining"},
    "html_zones_kind_skin": {"de": "Kürschnern", "en": "Skinning"},
    "html_zones_kind_fish": {"de": "Angeln", "en": "Fishing"},
    "html_zones_kind_disenchant": {"de": "Entzaubern", "en": "Disenchanting"},
    "html_zones_gathered": {"de": "Gesammelt", "en": "Gathered"},
    "html_zones_item": {"de": "Item {id}", "en": "Item {id}"},
    "html_zones_none": {"de": "Für die ausgewählten Charaktere ist keine Zeit je Zone erfasst.", "en": "No time per zone is recorded for the ticked characters."},
    "html_zones_note": {"de": "Nur Sitzungen, die das Addon ab Version 0.4.0 aufgezeichnet hat. In der Zeit steckt auch Questen und Herumstehen.", "en": "Only sessions recorded by the addon from version 0.4.0. The time includes questing and standing around."},
    "html_sessions_title": {"de": "Sitzungen", "en": "Sessions"},
    "html_sessions_col_char": {"de": "Charakter", "en": "Character"},
    "html_sessions_col_count": {"de": "Sitzungen", "en": "Sessions"},
    "html_sessions_col_avg": {"de": "Ø Dauer", "en": "Avg. duration"},
    "html_sessions_col_total": {"de": "Gesamtdauer", "en": "Total duration"},
    "html_sessions_col_last": {"de": "Letzte Sitzung", "en": "Latest session"},
    "html_sessions_total": {"de": "Gesamt", "en": "Total"},
    "html_sessions_hm": {"de": "{h}\u00a0Std. {m}\u00a0Min.", "en": "{h}\u00a0h {m}\u00a0min"},
    "html_sessions_ms": {"de": "{m}\u00a0Min. {s}\u00a0s", "en": "{m}\u00a0min {s}\u00a0s"},
    "html_sessions_s": {"de": "{s}\u00a0s", "en": "{s}\u00a0s"},
    "html_sessions_note": {
        "de": "Eine Sitzung läuft vom Login bis zum Abmelden; /reload setzt sie fort, kurze Pausen werden nicht zusammengelegt. "
              "Dauer = Ende minus Start (AFK zählt mit). Letzte Sitzung: Dauer und Gold-Änderung. "
              "Aufgezeichnet ab Addon 0.3.0; die Datei entsteht erst bei /reload oder Abmelden, und das Addon behält nur eine begrenzte Zahl der letzten Sitzungen des Accounts.",
        "en": "A session runs from login to logout; /reload continues it, short pauses are not joined. "
              "Duration = end minus start (AFK counts). Latest session: duration and change of gold. "
              "Recorded since addon 0.3.0; the file is written at /reload or logout only, and the addon keeps just a limited number of the latest sessions of the account.",
    },
    "html_played_title": {"de": "Spielzeit nach Klasse", "en": "Time played by class"},
    "html_played_missing": {"de": "Ohne bekannte Spielzeit, nicht mitgezählt:", "en": "Without a known played time, not counted:"},
    "html_played_note": {"de": "Gesamte Spielzeit aus dem neuesten Scan. Je kräftiger das Gold, desto mehr Zeit; welche Charaktere dazugehören, zeigt der Mauszeiger.", "en": "Total played time from the newest scan. The stronger the gold, the more time; hover over a field for its characters."},
    "html_groups_title": {"de": "Gruppen", "en": "Groups"},
    "html_groups_by": {"de": "Gruppieren nach", "en": "Group by"},
    "html_groups_by_class": {"de": "Klasse", "en": "Class"},
    "html_groups_by_race": {"de": "Rasse", "en": "Race"},
    "html_groups_by_faction": {"de": "Fraktion", "en": "Faction"},
    "html_groups_by_realm": {"de": "Realm", "en": "Realm"},
    "html_groups_pick": {"de": "Angezeigte Gruppen", "en": "Groups shown"},
    "html_groups_figures": {"de": "Kennzahlen", "en": "Figures"},
    "html_groups_col_group": {"de": "Gruppe", "en": "Group"},
    "html_groups_fig_chars": {"de": "Charaktere", "en": "Characters"},
    "html_groups_fig_level": {"de": "Ø Level", "en": "Avg. level"},
    "html_groups_fig_played": {"de": "Spielzeit gesamt", "en": "Total played time"},
    "html_groups_unknown": {"de": "unbekannt", "en": "unknown"},
    "html_top5_all": {"de": "Alle Charaktere", "en": "All characters"},
    "html_goals_title": {"de": "Persönliche Ziele", "en": "Personal goals"},
    "html_goals_played": {"de": "Spielzeit", "en": "Played time"},
    "html_goals_level": {"de": "Level", "en": "Level"},
    "html_goals_gold": {"de": "Gold", "en": "Gold"},
    "html_goals_of": {"de": "{current} von {target}", "en": "{current} of {target}"},
    "html_goals_growth": {"de": "+{n} in {days} Tagen", "en": "+{n} in {days} days"},
    "html_goals_growth_xp": {"de": "+{n} XP in {days} Tagen", "en": "+{n} XP in {days} days"},
    "html_goals_day": {"de": "noch etwa {n} Tag (um den {date})", "en": "about {n} day left (around {date})"},
    "html_goals_days": {"de": "noch etwa {n} Tage (um den {date})", "en": "about {n} days left (around {date})"},
    "html_goals_weeks": {"de": "noch etwa {n} Wochen (um den {date})", "en": "about {n} weeks left (around {date})"},
    "html_goals_far": {"de": "mehr als 10 Jahre", "en": "more than 10 years"},
    "html_goals_done": {"de": "erreicht", "en": "reached"},
    "html_goals_few": {"de": "zu wenig Verlauf", "en": "not enough history"},
    "html_goals_flat": {"de": "kein Zuwachs im Zeitraum", "en": "no growth in the period"},
    "html_goals_unknown": {"de": "keine Daten", "en": "no data"},
    "html_groups_none_selected": {"de": "Keine Charaktere ausgewählt.", "en": "No characters selected."},
    "html_groups_no_value": {"de": "kein Wert", "en": "no value"},
    "html_groups_hours": {"de": "{n} Std.", "en": "{n} h"},      # no-break space: the unit stays with the number
    "html_groups_note": {
        "de": "Klasse und Rasse stammen aus dem Scan: Charaktere, die seit dem Addon-Update nicht neu gescannt wurden, "
              "stehen unter „unbekannt“. Raten = Summe der Zähler / Summe der Stunden der Gruppe, ohne Charaktere mit "
              "weniger als {hours} Std. Spielzeit. Gesamt gilt für die angezeigten Gruppen; es zählen die "
              "angehakten Charaktere.",
        "en": "Class and race come from the scan: characters not scanned again since the addon update are listed "
              "under “unknown”. Rates = sum of counters / sum of hours of the group, leaving out characters with "
              "less than {hours} h played. Total covers the groups shown; the ticked characters are counted.",
    },
    "html_groups_extra": {"de": "Weitere Statistik", "en": "More statistics"},
    "html_groups_agg_sum": {"de": "Summe", "en": "Sum"},
    "html_groups_agg_avg": {"de": "Durchschnitt", "en": "Average"},
    "html_groups_agg_max": {"de": "Maximum", "en": "Maximum"},
    "html_groups_add": {"de": "Hinzufügen", "en": "Add"},
    "html_groups_remove": {"de": "Entfernen", "en": "Remove"},
    "html_groups_gold": {"de": "{n} g", "en": "{n} g"},
    "html_groups_extra_note": {
        "de": "Eine Summe ergibt nur bei Zählern einen Sinn. Charaktere, für die die Statistik keine Zahl hat "
              "(Dauer, Prozent, Text), werden ausgelassen; Gold wird in Gold angezeigt.",
        "en": "A sum only makes sense for counters. Characters for which the statistic has no number "
              "(duration, percent, text) are left out; gold is shown in gold.",
    },
    "html_groups_preset": {"de": "Voreinstellung", "en": "Preset"},
    "html_groups_preset_none": {"de": "– keine –", "en": "– none –"},
    "html_groups_preset_name": {"de": "Name", "en": "Name"},
    "html_groups_preset_save": {"de": "Speichern", "en": "Save"},
    "html_groups_preset_delete": {"de": "Löschen", "en": "Delete"},
    "html_groups_preset_note": {
        "de": "Eine Voreinstellung merkt sich die Gruppierung, die Kennzahlen und die weiteren Statistiken, nicht "
              "die Auswahl der Charaktere oder der Gruppen. Sie wird in den Einstellungen des Programms gespeichert "
              "und gilt für alle seine Seiten.",
        "en": "A preset remembers the grouping, the figures and the added statistics, not the characters or groups "
              "ticked. It is stored in the settings of the program and applies to all its pages.",
    },
    "html_groups_preset_failed": {
        "de": "Konnte nicht gespeichert werden (die Einstellungsdatei lässt sich nicht schreiben).",
        "en": "Could not be saved (the settings file cannot be written).",
    },
    "html_faction_Alliance": {"de": "Allianz", "en": "Alliance"},
    "html_faction_Horde": {"de": "Horde", "en": "Horde"},
    "html_faction_Neutral": {"de": "Neutral", "en": "Neutral"},

    # ------------------------------------------------------- history page of one character (history.html)
    "html_hist_title": {"de": "Verlauf – {char}", "en": "History – {char}"},
    "html_hist_sub": {"de": "Scans: {scans} · {first} bis {last}", "en": "Scans: {scans} · {first} to {last}"},
    "html_hist_pick": {"de": "Statistiken (höchstens {n} gleichzeitig)", "en": "Statistics (at most {n} at a time)"},
    "html_hist_only_changed": {"de": "nur veränderte", "en": "changed only"},
    "html_hist_count": {"de": "{shown} von {total} Statistiken", "en": "{shown} of {total} statistics"},
    "html_hist_mode_abs": {"de": "Absolut", "en": "Absolute"},
    "html_hist_mode_index": {"de": "Index (erster Wert = 100)", "en": "Index (first value = 100)"},
    "html_hist_mode_index_last": {"de": "Index (letzter Wert = 100)", "en": "Index (last value = 100)"},
    "html_hist_limit": {"de": "Höchstens {n} Statistiken gleichzeitig.", "en": "At most {n} statistics at a time."},
    "html_hist_none_selected": {
        "de": "Wähle mindestens eine Statistik aus der Liste.",
        "en": "Pick at least one statistic from the list.",
    },
    "html_hist_one_scan": {
        "de": "Bisher gibt es nur einen Scan dieses Charakters: ein Punkt je Statistik, noch kein Verlauf.",
        "en": "There is only one scan of this character so far: one point per statistic, no history yet.",
    },
    "html_hist_index_skipped": {
        "de": "Im Index nicht dargestellt (der erste Wert ist 0): {names}",
        "en": "Not shown in the index (the first value is 0): {names}",
    },
    "html_hist_index_skipped_last": {
        "de": "Im Index nicht dargestellt (der letzte Wert ist 0): {names}",
        "en": "Not shown in the index (the last value is 0): {names}",
    },
    "html_hist_note": {
        "de": "Die Punkte sind die gespeicherten Scans. Dazwischen wird nichts aufgefüllt, ein Scan ohne Zahl "
              "unterbricht die Linie. In der absoluten Darstellung teilen sich alle Linien eine Achse; bei sehr "
              "verschiedenen Größenordnungen hilft der Index.",
        "en": "The points are the stored scans. Nothing is filled in between them, and a scan without a number "
              "breaks the line. In the absolute view all lines share one axis; the index helps when the "
              "magnitudes differ a lot.",
    },
    "html_hist_level": {"de": "Level", "en": "Level"},
    "html_hist_level_cat": {"de": "Charakter", "en": "Character"},
    "html_hist_ilvl_equipped": {"de": "Item Level / Gegenstandsstufe (ausgerüstet)", "en": "Item level (equipped)"},
    "html_hist_ilvl_total": {"de": "Item Level / Gegenstandsstufe (gesamt)", "en": "Item level (overall)"},
    "html_hist_ilvl_note": {
        "de": "Item Level / Gegenstandsstufe: „ausgerüstet“ ist der Durchschnitt dessen, was der Charakter gerade trägt. "
              "„Gesamt“ nimmt für jeden Slot das beste Teil, das er bei sich hat (angelegt oder in den Taschen), und liegt "
              "höher, wenn dort ein besseres Teil wartet.",
        "en": "Item level: “equipped” is the average of what the character is wearing right now. “Overall” takes the best "
              "piece for each slot among everything the character carries (worn or in the bags), so it is higher when a "
              "better piece is waiting there.",
    },
    "html_hist_sessions_cat": {"de": "Sitzungen", "en": "Sessions"},
    "html_hist_balance": {"de": "Kontostand (Gold)", "en": "Gold balance"},
    "html_hist_gained": {"de": "Eingenommen je Sitzung (Gold, brutto)", "en": "Gold received per session (gross)"},
    "html_hist_spent": {"de": "Ausgegeben je Sitzung (Gold, brutto)", "en": "Gold spent per session (gross)"},
    "html_hist_sessions_note": {
        "de": "Sitzungen: Der Kontostand ist der Stand zu Beginn und am Ende jeder Sitzung. Die Linie verbindet nur diese gemessenen "
              "Punkte; zwischen zwei Sitzungen kann sich der Stand geändert haben. „Eingenommen“ und „ausgegeben“ sind brutto: "
              "jede Änderung zählt (auch Gold, das zur Bank oder von ihr bewegt wird); eine Sitzung, die das Addon nicht gezählt hat "
              "(Addon vor 0.3.1), hat dort keinen Punkt.",
        "en": "Sessions: the balance is the amount at the start and at the end of each session. The line only joins these measured "
              "points; the amount may have changed between two sessions. “Received” and “spent” are gross: every change counts "
              "(also gold moved to or from a bank); a session the addon did not count (addon before 0.3.1) has no point there.",
    },
    "html_hist_gear_title": {"de": "Charakter", "en": "Character"},
    "html_hist_gear_ilvl": {
        "de": "Item Level / Gegenstandsstufe {total} (ausgerüstet {equipped})",
        "en": "Item level {total} (equipped {equipped})",
    },
    "html_hist_gear_role_tank": {"de": "Tank", "en": "Tank"},
    "html_hist_gear_role_healer": {"de": "Heilung", "en": "Healer"},
    "html_hist_gear_role_damager": {"de": "Schaden", "en": "Damage"},
    "html_hist_gear_prev": {"de": "Vorheriger Scan", "en": "Previous scan"},
    "html_hist_gear_next": {"de": "Nächster Scan", "en": "Next scan"},
    "html_hist_gear_scan_n": {"de": "{when} (Scan {n} von {total})", "en": "{when} (scan {n} of {total})"},
    "html_hist_gear_compare": {"de": "mit dem vorigen Scan vergleichen", "en": "compare with the previous scan"},
    "html_hist_gear_changed": {"de": "Geändert: {n}", "en": "Changed: {n}"},
    "html_hist_gear_unchanged": {"de": "Keine Änderung zum vorigen Scan", "en": "No change since the previous scan"},
    "html_hist_gear_empty": {"de": "leer", "en": "empty"},
    "html_hist_gear_socket_empty": {"de": "Sockel leer", "en": "Empty socket"},
    "html_hist_gear_sockets_empty": {"de": "{n} Sockel leer", "en": "{n} empty sockets"},
    "html_hist_gear_sum": {
        "de": "Summe der Werte der angelegten Teile",
        "en": "Sum of the stats of the equipped items",
    },
    "html_hist_gear_gems_note": {
        "de": "Die Werte eingesetzter Edelsteine stehen nicht in den gespeicherten Daten und fehlen in der Summe.",
        "en": "The stats of inserted gems are not in the stored data and are missing from the sum.",
    },
    "html_hist_gear_icons_note": {
        "de": "Symbole der Gegenstände: © Blizzard Entertainment, aus den Spieldateien des Rechners gelesen, der diese Seite erzeugt hat.",
        "en": "Item icons: © Blizzard Entertainment, read from the game files of the computer that made this page.",
    },
    "html_hist_plotly": {"de": "Diagramme: plotly.js {version} (MIT-Lizenz)", "en": "Charts: plotly.js {version} (MIT license)"},
    "html_hist_back": {"de": "← Übersicht", "en": "← Overview"},
    "html_hist_links_title": {"de": "Verläufe", "en": "History"},
    "html_hist_links_note": {
        "de": "Pro Charakter eine eigene Seite mit dem Verlauf aller Statistiken; in Klammern die Zahl der Scans. "
              "Die Seiten liegen im Ordner „{dir}“ neben dieser Seite. Gibst du diese Seite allein weiter, "
              "funktionieren die Links nicht.",
        "en": "One page per character with the history of all statistics; the number of scans in brackets. "
              "The pages are in the folder \"{dir}\" next to this page. If you pass this page on by itself, "
              "the links do not work.",
    },
    "html_hist_links_missing": {
        "de": "Noch ohne Verlauf (nur ein Scan): {n}",
        "en": "Without history yet (only one scan): {n}",
    },
    "html_hist_no_chart": {
        "de": "Das Diagramm konnte nicht aufgebaut werden (plotly.js fehlt).",
        "en": "The chart could not be built (plotly.js is missing).",
    },

    # ------------------------------------------- reputation block of the stats page
    "html_rep_title": {"de": "Ruf", "en": "Reputation"},
    "html_rep_search": {"de": "Fraktion suchen …", "en": "Search faction …"},
    "html_rep_col_faction": {"de": "Fraktion", "en": "Faction"},
    "html_rep_account": {"de": "kontoweit", "en": "account-wide"},
    "html_rep_none_selected": {"de": "Keine Charaktere ausgewählt.", "en": "No character selected."},
    "html_rep_no_match": {"de": "Keine Fraktion passt zur Suche.", "en": "No faction matches the search."},
    "html_rep_missing": {
        "de": "Ohne Rufdaten (der letzte Scan stammt nicht vom aktuellen Addon): {names}",
        "en": "Without reputation data (the last scan is not from the current addon): {names}",
    },
    "html_rep_level": {"de": "Stufe {n} von {max}", "en": "Level {n} of {max}"},
    "html_rep_standing_n": {"de": "Stufe {n}", "en": "Level {n}"},
    "html_rep_renown": {"de": "Ruhm {n} von {max}", "en": "Renown {n} of {max}"},
    "html_rep_max": {"de": "Maximum", "en": "Maximum"},
    "html_rep_paragon": {"de": "Paragon {value} / {threshold}", "en": "Paragon {value} / {threshold}"},
    "html_rep_paragon_ready": {"de": "Belohnung wartet", "en": "Reward waiting"},
    "html_rep_note": {
        "de": "Es zählt der letzte Scan jedes angehakten Charakters. Kontoweiter Ruf steht einmal je Fraktion und "
              "stammt aus dem neuesten Scan der angehakten Charaktere. Die Fortschrittsbalken zeigen den Weg zur "
              "nächsten Stufe; beim Paragon den Stand im laufenden Durchgang.",
        "en": "The last scan of every ticked character is used. Account-wide reputation is shown once per faction, "
              "from the newest scan of the ticked characters. The bars show the way to the next level; for paragon "
              "the progress of the current round.",
    },

    # ------------------------------------------- class and race names for the groups on the stats page
    # Keyed by the language independent file name the game gives (UnitClass/UnitRace, second value):
    # one neutral name per class or race, whatever the gender of the character. Unknown file names
    # are shown with the text stored in the scan. New races are added here by hand.
    "class_WARRIOR": {"de": "Krieger", "en": "Warrior"},
    "class_PALADIN": {"de": "Paladin", "en": "Paladin"},
    "class_HUNTER": {"de": "Jäger", "en": "Hunter"},
    "class_ROGUE": {"de": "Schurke", "en": "Rogue"},
    "class_PRIEST": {"de": "Priester", "en": "Priest"},
    "class_DEATHKNIGHT": {"de": "Todesritter", "en": "Death Knight"},
    "class_SHAMAN": {"de": "Schamane", "en": "Shaman"},
    "class_MAGE": {"de": "Magier", "en": "Mage"},
    "class_WARLOCK": {"de": "Hexenmeister", "en": "Warlock"},
    "class_MONK": {"de": "Mönch", "en": "Monk"},
    "class_DRUID": {"de": "Druide", "en": "Druid"},
    "class_DEMONHUNTER": {"de": "Dämonenjäger", "en": "Demon Hunter"},
    "class_EVOKER": {"de": "Rufer", "en": "Evoker"},
    "race_Human": {"de": "Mensch", "en": "Human"},
    "race_Orc": {"de": "Orc", "en": "Orc"},
    "race_Dwarf": {"de": "Zwerg", "en": "Dwarf"},
    "race_NightElf": {"de": "Nachtelf", "en": "Night Elf"},
    "race_Scourge": {"de": "Untoter", "en": "Undead"},
    "race_Tauren": {"de": "Tauren", "en": "Tauren"},
    "race_Gnome": {"de": "Gnom", "en": "Gnome"},
    "race_Troll": {"de": "Troll", "en": "Troll"},
    "race_Goblin": {"de": "Goblin", "en": "Goblin"},
    "race_BloodElf": {"de": "Blutelf", "en": "Blood Elf"},
    "race_Draenei": {"de": "Draenei", "en": "Draenei"},
    "race_Worgen": {"de": "Worgen", "en": "Worgen"},
    "race_Pandaren": {"de": "Pandaren", "en": "Pandaren"},
    "race_Nightborne": {"de": "Nachtgeborener", "en": "Nightborne"},
    "race_HighmountainTauren": {"de": "Hochbergtauren", "en": "Highmountain Tauren"},
    "race_VoidElf": {"de": "Leerenelf", "en": "Void Elf"},
    "race_LightforgedDraenei": {"de": "Lichtgeschmiedeter Draenei", "en": "Lightforged Draenei"},
    "race_ZandalariTroll": {"de": "Zandalaritroll", "en": "Zandalari Troll"},
    "race_KulTiran": {"de": "Kul Tiraner", "en": "Kul Tiran"},
    "race_DarkIronDwarf": {"de": "Dunkeleisenzwerg", "en": "Dark Iron Dwarf"},
    "race_Vulpera": {"de": "Vulpera", "en": "Vulpera"},
    "race_MagharOrc": {"de": "Mag'har", "en": "Mag'har Orc"},
    "race_Mechagnome": {"de": "Mechagnom", "en": "Mechagnome"},
    "race_Dracthyr": {"de": "Dracthyr", "en": "Dracthyr"},

    # ------------------------------------------- reputation levels (the number `reaction` of a faction, 1..8)
    # From knowledge of the game texts, not checked in the game (only the numbers 4, 5, 6, 7 and 8 were seen in
    # real data, never the names). A number without a name here is shown as "Level {n}" on the page.
    "standing_1": {"de": "Hasserfüllt", "en": "Hated"},
    "standing_2": {"de": "Feindselig", "en": "Hostile"},
    "standing_3": {"de": "Unfreundlich", "en": "Unfriendly"},
    "standing_4": {"de": "Neutral", "en": "Neutral"},
    "standing_5": {"de": "Freundlich", "en": "Friendly"},
    "standing_6": {"de": "Wohlwollend", "en": "Honored"},
    "standing_7": {"de": "Respektvoll", "en": "Revered"},
    "standing_8": {"de": "Ehrfürchtig", "en": "Exalted"},

    # ------------------------------------------- equipment (history page): slots, item stats, upgrade tracks
    # Slot names are the game's own (global strings HEADSLOT ... SECONDARYHANDSLOT), keyed by the inventory slot
    # number; the shirt (4) and the tabard (19) are not shown, so they have no name. Two fingers and two trinkets are
    # numbered here. German "Taille" and "Schildhand" are the client's words, not "Gürtel" and "Nebenhand".
    "slot_1": {"de": "Kopf", "en": "Head"},
    "slot_2": {"de": "Hals", "en": "Neck"},
    "slot_3": {"de": "Schulter", "en": "Shoulders"},
    "slot_5": {"de": "Brust", "en": "Chest"},
    "slot_6": {"de": "Taille", "en": "Waist"},
    "slot_7": {"de": "Beine", "en": "Legs"},
    "slot_8": {"de": "Füße", "en": "Feet"},
    "slot_9": {"de": "Handgelenk", "en": "Wrist"},
    "slot_10": {"de": "Hände", "en": "Hands"},
    "slot_11": {"de": "Finger 1", "en": "Finger 1"},
    "slot_12": {"de": "Finger 2", "en": "Finger 2"},
    "slot_13": {"de": "Schmuck 1", "en": "Trinket 1"},
    "slot_14": {"de": "Schmuck 2", "en": "Trinket 2"},
    "slot_15": {"de": "Rücken", "en": "Back"},
    "slot_16": {"de": "Waffenhand", "en": "Main Hand"},
    "slot_17": {"de": "Schildhand", "en": "Off Hand"},
    # Item stats, keyed by the raw key the addon stores (GetItemStats). The texts are the game's global strings of the
    # same name (ITEM_MOD_*_SHORT, RESISTANCE0_NAME), compared on 2026-11-03 with the German and English client texts of
    # the mirror github.com/Ketho/BlizzardInterfaceResources (state 2026-10-22); not compared with a running client.
    # A key without a name is shown with the raw key.
    "itemstat_ITEM_MOD_STRENGTH_SHORT": {"de": "Stärke", "en": "Strength"},
    "itemstat_ITEM_MOD_AGILITY_SHORT": {"de": "Beweglichkeit", "en": "Agility"},
    "itemstat_ITEM_MOD_INTELLECT_SHORT": {"de": "Intelligenz", "en": "Intellect"},
    "itemstat_ITEM_MOD_STAMINA_SHORT": {"de": "Ausdauer", "en": "Stamina"},
    "itemstat_ITEM_MOD_CRIT_RATING_SHORT": {"de": "Kritischer Trefferwert", "en": "Critical Strike"},
    "itemstat_ITEM_MOD_HASTE_RATING_SHORT": {"de": "Tempo", "en": "Haste"},
    "itemstat_ITEM_MOD_MASTERY_RATING_SHORT": {"de": "Meisterschaft", "en": "Mastery"},
    "itemstat_ITEM_MOD_VERSATILITY": {"de": "Vielseitigkeit", "en": "Versatility"},
    "itemstat_ITEM_MOD_CR_AVOIDANCE_SHORT": {"de": "Vermeidung", "en": "Avoidance"},
    "itemstat_ITEM_MOD_CR_SPEED_SHORT": {"de": "Bewegungsgeschwindigkeit", "en": "Speed"},
    "itemstat_ITEM_MOD_CR_STURDINESS_SHORT": {"de": "Unzerstörbar", "en": "Indestructible"},
    "itemstat_ITEM_MOD_CR_LIFESTEAL_SHORT": {"de": "Lebensraub", "en": "Leech"},
    "itemstat_ITEM_MOD_DAMAGE_PER_SECOND_SHORT": {"de": "Schaden pro Sekunde", "en": "Damage Per Second"},
    "itemstat_RESISTANCE0_NAME": {"de": "Rüstung", "en": "Armor"},
    # Upgrade tracks, keyed by the track id (upgrade.trackStringID). Only the ids seen in real data (971 to 973); the German
    # names match the item tooltips on wowhead.com/de, the English ones are from knowledge. Another track is shown with
    # the text the game stored with the scan.
    "track_971": {"de": "Abenteurer", "en": "Adventurer"},
    "track_972": {"de": "Veteran", "en": "Veteran"},
    "track_973": {"de": "Champion", "en": "Champion"},
}


def set_language(lang: str) -> None:
    global _lang
    _lang = lang if lang in LANGUAGES else DEFAULT_LANGUAGE


def get_language() -> str:
    return _lang


def raw(key: str, /, lang: str = None) -> str:
    entry = _STRINGS.get(key)
    if entry is None:
        return f"[{key}]"  # visible, never silently empty
    return entry.get(lang or _lang) or entry[DEFAULT_LANGUAGE]


def t(key: str, /, **fields) -> str:  # positional-only: some messages have a {key} field of their own
    text = raw(key)
    if not fields:
        return text
    try:
        return text.format(**fields)
    except (KeyError, IndexError, ValueError):
        return text  # a bad placeholder must not crash the GUI; tests check consistency


def html_strings(lang: str) -> dict:
    return {k[len("html_"):]: raw(k, lang) for k in _STRINGS if k.startswith("html_")}


def names(prefix: str, lang: str) -> dict:
    """{file name: text} of all keys with this prefix ("class_", "race_"), in one language."""
    return {k[len(prefix):]: raw(k, lang) for k in _STRINGS if k.startswith(prefix)}
