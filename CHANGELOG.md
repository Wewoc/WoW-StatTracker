# Changelog

## 0.7.1

- New: **personal goals**: on the new Goals tab set a target for one character, a faction or all characters (a statistic, played time, level or gold); below the Top 5 the page shows how far you are and, from the last days, when you may reach it.
- New: the gold in the **warband bank** (Retail) is read and counts for a gold goal of all characters.
- Note: level goals in WoW Forever are calculated in experience; Retail goals count levels.
- Note: the warband bank and the progress in a level need addon 0.6.6. An estimate needs at least one day of history.
- Note: the database is converted at the first import (a backup is written first); an older StatTracker cannot open it afterwards.

## 0.7.0

- New: the **Zones** block has the views **Leveling** (experience and level percent per hour, level range, quests) and **Yield** (gold and kills per hour, deaths).
- New: the **Map** block can color the zones by level percent, gold and kills per hour.
- New: on a zone page of the movement map, **Colored by** shows movement, stay, combat, experience, gold earned or deaths; the pointer on a spot names its values.
- New: **bank characters** can be marked on the Characters tab; they are left out where zones are compared.
- Changed: the circles of the map are smaller, so they cover less of the zones below.
- Note: values per spot, and gold per zone without vendor, mail, auction house, trade and bank, need addon 0.6.5. Experience and the other values per zone are recorded since addon 0.6.4; the sessions still in the addon's file are filled in at the next read. Nothing earlier can be added.
- Note: the database is converted at the first import (a backup is written first); an older StatTracker cannot open it afterwards.

## 0.6.0

- New: a **Chat** tab (off by default) answers questions about your stored statistics with a model running on your computer (Ollama or Magnitude, installed by you).
- New: other AI programs can ask for the statistics through **MCP** (off by default): read-only, without a network port. If such a program uses a cloud model, the data it asks for goes to its provider.
- New: the README is now a short overview; the details are in the user manual under `docs/usermanual`.
- Note: small models often get the year of a date wrong; write the year with every date.
- Note: characters that the Characters tab keeps off the page are not shown to a model or an AI program either.
- Note: quit a connected AI program before you update StatTracker.

## 0.5.4

- Fixed: an update that failed because a program file was held open by another program could delete parts of the installation. It now stays complete. Your data folder was never affected.
- Note: the update is carried out by the version you already have, so the fix works from the update **after** this one. Before updating to 0.5.4, close programs that may have files of the StatTracker folder open.

## 0.5.3

- New: a zone page of the movement map shows the whole **time in the zone** since the movement is recorded, and how much of it you were moving, in combat, dead, resting, in a group or away from the keyboard.
- New: on the continents the time of your **flights** counts to **Mounts and more**.
- Note: combat, death, rest, group and flight time need addon 0.6.3 and are recorded from then on; earlier sessions and flights cannot be added.
- Note: the database is converted at the first import (a backup is written first); an older StatTracker cannot open it afterwards.

## 0.5.2

- New: the block **When I play** has buttons to choose what it shows: play time, **gold**, **quests**, **creatures** or **deaths** of your sessions. Per weekday and hour it is the average per hour of play (from three sessions on), per day the total.
- New: a third heatmap there, **character and week**: a row per character, a square per week.
- New: next to the map a list of your **flight routes**, start → destination with the number of flights; a click shows only that line. It also works in the page opened in a browser.
- Note: the names of the flight points come from addon 0.6.2. Routes already recorded get them while you play, nothing has to be flown again.
- Note: the database is converted at the first import (a backup is written first); an older StatTracker cannot open it afterwards.
- Note: the figures are known per session only and are spread evenly over its time. Gold is everything received, also from sales and mail.

## 0.5.1

- New: the **movement map**: a page of its own, opened from the block **Map**, shows where your characters moved. Choose the continent, click a zone and see it as the minimap of the game (Kalimdor and the Eastern Kingdoms, else the painted map), with zoom; the more time in a spot, the stronger its colour.
- New: next to the map the time on the move and the share of each way of moving, with mounts and travel forms summed up as **Mounts and more**; a click on a line shows only that way. Filters for character, way of moving and strength.
- Note: needs addon 0.6.1 and is recorded from then on; earlier movement cannot be added.
- Note: on small maps (cities) fast movement shows as separate dots, not as a closed trail.
- Note: the database is converted at the first import (a backup is written first); an older StatTracker cannot open it afterwards.

## 0.5.0

- New: the block **Map** shows your **flight routes** as lines on the continents, thicker the more often they were flown: alone (**Flights**) or over the time (**Time + flights**), for the ticked characters.
- New: a block **Time played by class** below the groups: the total played time of the ticked characters as a heatmap, class against race, faction or realm, with the sums.
- New: the READMEs start with an animated picture of the pages.
- Note: flight routes need addon 0.6.0 and are recorded from then on; earlier flights cannot be added.
- Note: the database is converted at the first import (a backup is written first); an older StatTracker cannot open it afterwards.

## 0.4.0

- New: a block **Zones** on the statistics page: per zone the time there, the time away from the keyboard and what was gathered (herbs, ore, leather, fish, disenchanting), for the ticked characters.
- New: a block **Map**: the continents in grey with the visited zones colored by time or by what was gathered. The pictures are read from your own WoW installation.
- New: under every character the table says since when it is tracked, with the level of then.
- Changed: the blocks that follow the choice of characters now stand below it, and the choice has a heading that says what it does.
- Note: zones and map need addon 0.5.0 (time and gathering are recorded since 0.4.0); sessions already imported get their zones at the next import, as long as the addon still keeps them.
- Note: the database is converted at the first import (a backup is written first); an older StatTracker cannot open it afterwards.

## 0.3.2

- **New:** The statistics page has a block *Added lately* below the rates: for each character what was added since an earlier scan (creatures killed, killing blows, deaths, gold, levels), with the value per hour of play. It compares the newest scan with the latest one that has at least 30 minutes less played time.
- **Note:** A character without such a scan, or a count that is missing or went down in between, shows a dash and the reason instead of a number.
- **Note:** The database layout does not change.
- **Note (internal):** `stat_derive.recent`, `pages/blocks/recent.py`; `tests/test_stat_derive.py`, `tests/test_recent_block.py`.

## 0.3.1

- New: a block **When I play** on the statistics page, below the sessions: two heatmaps of the play time of all characters, one by **weekday and time of day** and one **calendar** with a square per day (at most 53 weeks). Stronger colour means more time, the figure is shown when the pointer rests on a square. It is worked out from the play sessions (addon 0.3.0 and later), in the local time of the computer; time away from the keyboard counts.
- Fixed: both READMEs still said that the program does not read the play sessions.
- Note: existing history pages are written again once after the update.
- Note: the addon that comes with the program is still 0.3.1; the database layout does not change.
- Docs: both READMEs, the landing page and `docs/DEVELOPMENT.md`.
- Developer: `rules/heat_rules.py`, `pages/blocks/heatmaps.py`, `markup.duration`; `tests/test_heat_rules.py`, `tests/test_heatmaps_block.py`.

## 0.3.0

- New: the program reads the **play sessions** that the addon records (addon 0.3.0 and later) and stores them in the database. Reading the same file again changes nothing, a session that is still running is updated with its later state, and a value the addon did not record stays unknown, never 0. The log says how many sessions are new, updated and unchanged. Joining a WoW Forever character and deleting a character include its sessions.
- New: a block **Sessions** on the statistics page, below the rates: per character and over all, the number of sessions, their average and total duration and the latest session with its change of gold. The duration is the time from start to end, time away from the keyboard included. A character without sessions shows a dash.
- New: the history pages have three more lines in the category **Sessions**: the **gold balance** at the start and end of every session, and the gold **received** and **spent** per session (both need addon 0.3.1; gold moved to or from a bank counts as well).
- New: the log notes when play sessions may be missing, because the oldest session in the file starts at least two days after the last one in the database (the addon keeps only the latest 200 sessions of the account).
- Note: the database gets a new layout (version 5). Before it is changed, a copy is written to `data/backups/migration/`. An older version of the program refuses the changed database.
- Note: existing history pages are written again once after the update.
- Note: the addon that comes with the program is 0.3.1.
- Docs: both READMEs, the landing page and `docs/DEVELOPMENT.md`.
- Developer: tables `sessions` and `session_stats`, `importer.import_sessions`, `rules/session_rules.py`, `pages/blocks/sessions.py`; `tests/test_sessions_import.py`, `tests/test_session_rules.py`, `tests/test_sessions_block.py`.

## 0.2.8

- New: the history page has a third view, **Index (last value = 100)**. The newest value of each line is 100 and every earlier value is shown relative to it, so a line that started near zero (level 1, the first seconds of played time) no longer flattens the others. A line whose last value is 0 is not drawn and is named below the chart. The lines move with every new scan, because the newest value is always 100.
- Note: existing history pages are written again once after the update, so they get the new view.
- Developer: `html_hist_mode_index_last`, `html_hist_index_skipped_last`.

## 0.2.7

- Fixed: on **WoW Forever** a character could appear twice. The game stopped reporting a realm name, so the addon saved new scans under `Name-` instead of `Name-<realm>`, and the program counted the character twice (an old copy at an old level and a new one). The program now joins the two when it is sure they are the same character: both keys exist, the newest scan of each carries the same non-empty surname, and exactly one key with a realm fits. Otherwise nothing is joined and nothing is guessed. The scans of the old key move to the new one, the history page of the old key is removed once the character has its own, and a read of the saved variables keeps mapping the old key (the addon keeps it for good). Retail is not affected.
- Changed: a character saved without a realm name is shown as `Name` (with a surname `Name Surname`), not `Name-`.
- Note: before the scans of an old key are moved, StatTracker writes a copy of the database to `data/backups/merge/`. If that copy cannot be written, the read stops and nothing is changed. These copies are never deleted automatically.
- Note: the addon itself is unchanged (still 0.3.1). Keys that you entered by hand in `top5`, the ignore rules or the delete list in `config.json` are not rewritten.
- Docs: both READMEs and `docs/DEVELOPMENT.md` name the folder `backups/merge/`.
- Developer: `importer.key_aliases` and `importer.fold_chars`, `importer.scans_by_char`/`import_data`/`import_notes` take the mapping, `db_backup.merge_backup`, `outputs.remove_merged_pages`, `char_names.display`; `tests/test_key_merge.py`.

## 0.2.6

- New: **Install / update addon** can take the addon from GitHub. With the update check on, the button asks the repository `StatTracker-Addon` for its newest release and uses it when it is newer than both the addon that comes with the program and the installed one. The ZIP is checked against its checksum file (no checksum, no addon) and every file in it is checked before anything is unpacked. If anything fails, or the update check is off, the addon that comes with the program is installed and the log says why. A newer addon therefore reaches you without a new program release.
- New: the status line shows "(new: x.y.z)" behind the version of the installed addon when the check at start (or *Check for updates*) found a newer addon at GitHub. There is no dialog for it, and the log says nothing when GitHub has nothing newer.
- Changed: the setting *Check for updates at start* now covers the program and the addon. With it off, no request is sent and the button installs the addon that comes with the program. The only network requests are these checks and the downloads that follow your click.
- Note: the addon itself is unchanged (still 0.2.5). The button never overwrites a newer installed addon, whichever source it uses.
- Docs: both READMEs, the landing page and `docs/DEVELOPMENT.md` describe the check and the download of the addon.
- Developer: `updater.prepare_addon` (at most 2 MB, checksum mandatory, every entry of the archive is checked before anything is written, extraction entry by entry into `_addon_pending/`), `actions.fetch_addon_release`, `actions.prepare_addon_source` (`AddonSource`: the newest release is used only when it is strictly newer than the bundled and the installed addon, the `.toc` of the ZIP must carry the version of the release tag), `app_info.ADDON_*`; `tests/test_updater_addon.py` and `tests/test_addon_source.py`.

## 0.2.5

- New: after a click on **Install / update addon** the log names the CurseForge page of the addon, where its updates arrive (a link that can be clicked or copied). It is only text: nothing is asked online, there is no "update available" check.
- Changed: **Install / update addon** never overwrites a newer installed addon (for example one that an addon manager brought): if the installed version is newer than the one that comes with the program, nothing is copied and the log says so. The same or an older version, a version that cannot be read and a missing addon are copied as before, so a damaged addon can still be repaired this way.
- Changed: the log is a text browser now, so it can show a link. It looks the same; clicking a link opens the CurseForge page and nothing else.
- Fixed: a `data/config.json` saved with a byte order mark (for example by a text editor) is read as usual instead of being moved to `config.json.broken`, and the interface number of an installed addon is found in a `.toc` saved with a byte order mark.
- Note: the addon itself is unchanged (still 0.2.4). The program and the addon have separate release paths now: the changes of the addon are written in `addon/CHANGELOG.md` and no longer in this file. Tried by hand in the built program (test build, WoW Forever): the CurseForge link in the log (click, *Copy link address*, readable in a light and in a dark colour scheme) and the install button with a newer addon installed (it copies nothing and says so).
- Docs: both READMEs name the CurseForge page and say that the button never overwrites a newer addon.
- Developer: `addon/CHANGELOG.md` (one chapter `## x.y.z` per addon version) is the source of the changelog of an addon release (`compiler/addon_package.py`), so an addon release no longer needs an app version. `compiler/addon_zip.py` builds `StatTracker-addon.zip` (the folder `StatTracker/` exactly as in the repository, the same files give the same bytes), its `.sha256` and the release notes; `compiler/addon-repo/` holds the workflow and the README of the public repository `Wewoc/StatTracker-Addon`, which only carries addon releases (started by hand, the workflow never changes a release that exists). The program does not use it yet.

## 0.2.4

- Addon 0.2.4: New: a **live window** in game for the current character. `/statlive` shows or hides it (it can be put in a macro on a key), `/statlive text` prints the values in the chat and `/statlive watch` follows every change. It shows five statistics (creatures killed, killing blows, deaths, quests completed, gold received) with the change since login, the session gold, the played time (estimated between the game's own answers, and marked so) and, after a few minutes, rates per hour. A value that comes from the last scan instead of the game is marked "(Scan)" and dimmed; a value the game does not give reads "no value", never 0. The tooltip of a statistic row tells the value of the last scan and how old it is. The window can be moved, its width is changed at the bottom right corner, and it remembers position, width and whether it was open (also after `/reload` and a new login). Nothing runs while it is closed
- Addon 0.2.4: New: the page **StatTracker** in the game's *Options -> Addons* with a short explanation (including the command that shows and hides the window), the link to the project page in a field to copy from, and what the program is good for
- Note: the addon saves a second variable, `StatTrackerUI` (the window settings and the session of the current login). `StatTrackerDB` and the data contract (5) are unchanged, and the program ignores the new variable (a test keeps it so). **Update the addon** (*Install / update addon*), then `/reload` or log out; the window asks once because the bundled addon is newer
- Note: the live window needs no program: it works with the addon alone and reads only what the game gives. The window is shown in German or English by the language of the game client. A few seconds after a login the addon asks the game once for the played time (if nobody asked before); the game answers with two lines of its own in the chat, as it does for `/played`
- Note: tried by hand in game on **Retail and WoW Forever**: the window with its rows and tooltip, the width corner and the width after a restart of the game, dragging the window (also by a row), the position after `/reload` and a new login, the options page and copying the link from it with Ctrl+C, and the played time against the game's own `/played` at the same moment (on WoW Forever: the same hours and minutes)
- Developer: the addon can be released on CurseForge on its own: a tag `addon-vX.Y.Z` starts `.github/workflows/addon-release.yml` (addon tests, `compiler/addon_package.py` stages the addon with the interface number of WoW Forever added and a changelog made of the lines "Addon x.y.z: ..." of this file, the BigWigs packager uploads it; only the upload step has the token, a manual start is a dry run); the `.toc` has the CurseForge project id. A dry run (nothing uploaded) in a private test repository succeeded; the upload itself is not seen yet
- Developer: the release pipeline is hardened: `ci.yml` only reads the repository; `release.yml` has two jobs, a read-only **build** and a **publish** job that is the only one with write access and checks the checksum again; every action is pinned to a commit (and moved to a version that runs on Node 24); both workflows install `requirements-lock.txt` (every package pinned exactly); `tests/test_workflows.py` keeps all of it. A test run in a private test repository (on the state of 0.2.3) succeeded: both jobs, build and publish, were green
- Developer: `addon/StatTracker/StatTrackerLive.lua` (the values, the session, the five statistics read by id, the polling), `StatTrackerWindow.lua` (the window, `Live.WindowLines` is the pure function behind the rows), `StatTrackerOptions.lua` (the options page); `tests/test_live_lua.py` runs them in `lupa` against a stubbed game API; `tests/test_data_contract.py` checks that the parser ignores `StatTrackerUI`; the addon version is the `## Version:` of the `.toc` and is independent of `APP_VERSION`

## 0.2.3

- New: the **Page** tab has one page for every enabled game version, made automatically when the program starts (from the database, without a read; a version without a database waits for its first read). A game version chooser (*Game version*) sits at the top of the *Page*, *Top 5* and *Characters* tabs; it is **one** choice for the three tabs, so changing it in one tab changes the others. The pages keep their state while another tab is in front
- Changed: **Read data + open** and **Export Excel** now work on **all enabled game versions** at once: one page (and one sheet in the Excel file) per version. There is **one account for all game versions** (the choice in *Game*; a version without that account or without a data file is skipped with a log line, a dialog appears only when nothing could be read). The buttons *2. Read data* and *3. Open stats page* and the row *Game version* in the *Game* group are gone
- Changed: the game version list of the *Settings* tab is now the group **Addon**: a *Game version* box with *Install / update addon* and *Uninstall addon*. It controls the addon only. The status bar shows the data of every game version read and the addon state of the version in the box
- Changed: the **Top 5 are set per game version** (`top5` in `data/config.json` is now `{game version: [tiles]}`). The tiles saved before belong to Retail (their statistic ids come from Retail data) and are moved there when the settings are loaded; WoW Forever starts with none. Unsaved changes in the rows are dropped when you change the game version in the tab (the tab says so)
- Changed: check boxes of **untested game versions** are greyed out in the options (only Retail and WoW Forever can be enabled; one that is enabled already stays clickable, so it can be switched off, and is never removed silently)
- Changed: characters are shown as **First name Surname / Realm** everywhere (character selection, table head, rates, reputation, history links and pages, tiles, the lists of the *Characters* tab, the Excel sheets): `Catless Everbeen / CAMWOW EU4 Realm 3 PvE` instead of the whole key `Catless-CAMWOW EU4 Realm 3 PvE`. The key itself (`Name-Realm`) is unchanged in the database, the blacklist, the rules and the file names of the history pages, so nothing breaks and no history is split. Without a surname (older scans, Retail) it reads `Name / Realm`
- Changed: **data contract 5 and database schema 4**: the addon writes the optional field `surname` into every scan (the second return value of `UnitName("player")`; on WoW Forever it carries the surname) and the database has the new column `scans.surname` (schema 4, a copy of the database is made first, as for every migration). The newest scan decides what is shown; older scans keep it empty and are never filled in afterwards. A file of contract 4 stays readable
- Note: **update the addon** (*Install / update addon*, then scan again in game and `/reload` or log out) to get the surname; until then the name is shown without it. The surname is seen in game on WoW Forever (a character of low level); on Retail characters have no surname, so the field stays empty and the name reads `Name / Realm`
- Note: tried by hand (test build and built program, Retail and WoW Forever): the pages per game version, the version choosers, reading, the surname in the character selection and in the *Characters* tab, the status bar with two versions at 920 px width, memory and load time with two pages, the start with many history pages, the Excel file opened in Excel (one sheet per version), the Top 5 tab and tiles (also with many characters), the stats pages and the snapshot in Edge, the colour schemes and the *Characters* tab at 920 x 640. Not tried: the Excel file with rules for *Excel*, deleting characters from a real database, the smallest window size, the *Save* button of the diagrams, the rollback after a failed update
- Docs: both READMEs and the landing page describe the pages per game version, the *Addon* group and the Top 5 per game version; the pictures of the window, the stats page and the Top 5 tab are made again (the *Character* picture is unchanged)
- Developer: `src/rules/char_names.py` (the one place that knows how a character is shown: `split_key`, `display(key, surname)`); `main_window.PageTab`, `VersionPicker` and the shared choice `MainWindow._version`; `actions.import_all`, `actions.rebuild_pages`, `actions.status_parts(root, variants, account, variant)`; `wow_install.list_accounts_of`, `TESTED_VARIANTS` and `is_tested`; `config.clean_top5_by_variant`; `importer.DATA_VERSION` 5 and `db_schema.SCHEMA_VERSION` 4 (`SCAN_COLUMNS_V4`, `_migrate_3_to_4`); the field `label` in the page payload; `tests/test_docs_consistency.py` keeps the layout list of `docs/DEVELOPMENT.md`, the CHANGELOG head and the READMEs in step

## 0.2.2

- New: the **Characters** tab, with a block for every enabled game version (choose the version at the top; a version without data shows a note). It has two blocks: *Ignore* and *Delete*
- New: **Ignore** leaves characters out of the stats page, the history pages and the Excel file, and loses nothing: the database and the addon keep every scan, and the rules are applied again each time an output is made. In a form you pick a type (class, race, faction, realm, one character, or *level under* a number), the value from the data ("unknown" is a value too) and the targets (*Page*, which includes the history pages, and/or *Excel*), then add the rule to the list. The list shows every rule with its targets and how many characters it hits; a rule for something the data no longer has shows with 0. Several rules work together: a character is left out as soon as one of them hits it. For a level the newest scan counts, so a character that reaches the level appears with its whole history. A counter says how many characters are left out of the page and of the Excel file. Changes are a draft ("Changed, not applied yet") until *Apply*, which saves the list in the settings (`char_rules` in `data/config.json`, one list per game version) and writes the page and the history pages of that game version again; the pages of the other game versions follow at the next read, the Excel file at the next export. The history page of a character that is left out is deleted and made again when the rule goes
- New: **Delete** removes a character from the database of a game version for good: pick it, add it to the delete list, *Apply*. A question names the characters ("No" is preselected). With *Yes* the program first copies the database into `data/backups/delete/` (never deleted automatically), then deletes all scans, equipment and reputation of those characters in one transaction (all or nothing), removes their history pages and writes the page again. If the copy cannot be written, or the database is damaged or newer than the program, nothing is deleted
- New: the **blacklist** (`char_blacklist` in `data/config.json`, one list per game version) lists the deleted characters, and *Read data* leaves them out (the log names them). The addon keeps a character in its file even after you delete it in game, so without the blacklist the next read would bring it back. The keys go on the blacklist before the deleting starts and come off again if nothing was deleted; if the settings cannot be saved, nothing is deleted. An entry can be taken off the blacklist in the tab (it is saved at once; the next read takes the character in again as far as the file still holds it); an entry of a character you deleted in game may simply stay
- Changed: the Excel export leaves out the characters the rules name for *Excel* (a sheet whose characters are all left out is skipped, the log says how many were left out); the choice lists of the *Top 5* tab no longer offer a character that is left out of the page. The command line `python export_xlsx.py` knows no settings and exports everything
- Note: *Ignore* never changes the database. *Delete* does, and only a copy from `backups/delete/` brings a character back; restore it as described in the README. The copies are about the size of the database and are never deleted automatically: delete them by hand when you no longer need them
- Note: the addon itself is unchanged, but its version follows the program version, so after updating the window asks once to run *1. Install / update addon*
- Note: the automated tests cover the rules, the pages, the Excel file, the deleting and the window without a screen (more than 1,300 tests, with the addon tests); the look of the new tab was checked by hand in a test build. Deleting characters from a real database, the Excel file opened in Excel and the history pages written with the real plotly.js were only tested with test data
- Docs: both READMEs and the landing page describe the new tab
- Developer: `src/rules/char_rules.py` (the rules, pure calculation: who a rule names, for which target, the list changes); `importer.delete_chars` and `importer.import_data(skip=...)`; `db_backup.delete_backup`; `stat_history.remove_page` and `write_pages(hidden=...)`; `page_payload.build_payload(rules=...)` and `hidden_keys`; `export_xlsx.export(hidden=...)`; `actions.delete_chars`; the arguments `--hide` and `--skip` of the import (the parser reads no settings); the config keys `char_rules` and `char_blacklist`

## 0.2.1

- Changed: the note about game versions in the *Settings* tab now stands above the check boxes, in the accent colour instead of the dimmed hint colour, and names what is tested: Retail and WoW Forever. It says that on Forever not all statistics are unlocked yet (that depends on the character level), that all other game versions are untested, and that BC Anniversary provides no statistics. The old wording "Default: Retail only" is gone; the default is unchanged
- Docs: both READMEs and the landing page now list WoW Forever as tested and working, next to Retail
- Note: the addon itself is unchanged, but its version follows the program version, so after updating the window asks once to run *1. Install / update addon*. Tried with Retail and with WoW Forever (a character of low level; some statistics did not appear yet). The look of the note in the window was not checked by hand

## 0.2.0

- New: a new program window. It is made with PyQt6 instead of Tk and has three tabs: *Settings* (game folder, game version, account, options, the buttons and the log), *Page* (the stats page, shown inside the window: no browser has to be set up) and *Top 5*. The window and the stats page follow one of six colour schemes (*Design* in the *Settings* tab; the change applies after a restart)
- New: **Top 5**. Up to five tiles stand at the top of the stats page; each shows one value from the newest scan of your characters: a statistic you pick, combined as a sum, an average or a maximum over all characters, over one class, race, faction or realm, or for one character. A tile says whom it is about and how many characters it is made of when some had no number; where there is none it says so, nothing is made up (gold is shown in gold, played time in hours). They are set in the *Top 5* tab: type a part of the name of the statistic and pick it from the list, then *Save and write the page again*; the page of the chosen game version is written again at once
- New: *Open in browser* opens a **snapshot** of what the window shows now (the ticked characters, filters, sorting, grouping, added statistics) as the file `data/stats_snapshot.html`, written again at every click. In the browser its controls are locked, because the page there has no connection to the program
- New: the search box of the main table suggests statistics while you type (name and category, at most twelve, with the number of matches) instead of building the table again at every key, which made the window freeze for a moment. The table follows when you pick a suggestion or press Enter
- Changed: the blocks of the stats page (rates, groups, history links, character selection, reputation, filter row, counter, table, footer, and the new tiles) are now written by the program instead of by a script in the page; the page script only sends what you do and puts the answer in. The page looks and works as before; the numbers, the sort order of the names and the number format were compared with the old page on real data, cell by cell
- Changed: the presets of the *Groups* block are kept in the settings of the program (`data/config.json`) instead of in the browser. **The presets saved earlier in Edge or in the browser of the old window are not carried over**; save them again
- Changed: the download is larger: the release ZIP is about 160 MB instead of about 16 MB, because the program now carries Qt and its own browser engine (Chromium, through Qt WebEngine) to show the page. Updates download the whole ZIP; the `data` folder is still never touched. A new folder `data/webview` appears (what the engine keeps; nothing you need)
- Changed: the *Settings ...* dialog is now the *Settings* tab; the database and the Excel export are unchanged
- Changed: the addon itself is unchanged, but its version follows the program version, so after updating the window asks once to run *1. Install / update addon*
- Note: the licenses of the Qt stack (PyQt6 under the GPL v3, Qt 6 under the LGPL v3, Qt WebEngine on Chromium) and where the source code of Qt can be found are in `THIRD_PARTY_LICENSES.md` and `LICENSE-LGPL-3.0.txt` in the `info` folder of the release; the notice also names Python, PyInstaller and openpyxl
- Note: with the update check switched off, the program and its browser engine opened no network connection in a test run of 75 seconds (watched in the process table every 0.4 s, and no new name appeared in the DNS cache of Windows); this shows no connection, it does not prove there can never be one
- Note: tried with Retail on Windows, and the update from 0.1.12 to this version with the release download (it works; the rollback after a failed update is only tested by the automated tests). Not tried: the snapshot in Edge or Chrome
- Docs: both READMEs and the landing page describe the window, the Top 5 and the snapshot; the pictures of the landing page show the new window and the tiles
- Developer: the source is organized in folders (`core`, `game`, `store`, `rules`, `pages` with `pages/blocks`, `export`, `app`) with the direction of imports checked by a test; the parser is split into `lua_reader`, `stat_values`, `db_schema`, `importer`, `page_payload` and `outputs`; the stats page is a template with numbered places and one table (`pages/blocks/layout.py`) that says which block fills which place; the rules of the blocks are in `rules/` (pure calculation, tested); the window talks to the page through `app/page_bridge.py` (QWebChannel). The window tests run without a screen (`QT_QPA_PLATFORM=offscreen`); the suite has more than 1,100 tests

## 0.1.12

- New: the *Character* block of a history page shows the pictures of the items instead of the symbols of the slots, framed in the colour of the item quality. *2. Read data* reads them by itself from the game files of your WoW installation (read-only, the game may be running): the pictures of the items your characters wore, only those that are still missing. They are kept as small PNG files in `data/icons`, and the pages whose characters wore them are made again, even without a new scan. Where a picture is missing the symbol of the slot stays. The first read after the update takes a few seconds longer (in a test, about 130 pictures and opening the game files took 4 seconds), later ones hardly any
- New: the setting *Read item icons from the game files when importing* (on by default). With it off nothing is read from the game, and the pictures read earlier stay visible
- Note: the pictures belong to Blizzard Entertainment. They are made on your computer from your own installation, they are not part of StatTracker, and a history page that you pass on contains the pictures it shows; a credit stands under the block. The program calls only the functions of the game-file library for a local installation and makes no network request for the pictures
- Note: tried with Retail and the current game build, with the game running and with it closed. Reading after a patch and for other game versions is untested. A picture that the game files do not have, or of a kind the program does not decode, is not tried again before the next game build and shows the symbol of the slot
- Changed: the release now carries `CascLib.dll` (CascLib by Ladislav Zezula, MIT license) and the file `THIRD_PARTY_LICENSES.md` with its license text in the `info` folder; the ZIP is a few hundred KB larger
- Changed: the addon itself is unchanged, but its version follows the program version, so after updating the window asks once to run *1. Install / update addon*
- Docs: both READMEs and the landing page describe the item pictures and where they come from (a new entry in the FAQ); the READMEs name CascLib next to plotly.js
- Developer: the build makes `CascLib.dll` from a fixed commit of CascLib (`compiler/casclib_build.py`, `src/casclib_asset.py`; CI and the release build run it before the tests, `--require-casclib` makes a missing DLL an error, a machine without the build tools builds without it and reads no pictures); `blp_decode.py` turns the BLP pictures of the game into PNG with the standard library only; `wow_icons.py` reads and stores them; `stat_parser` takes `--icons-dir`, `--game-dir` and `--product`; the demo (`tools/make_demo.py`) makes invented placeholder pictures

## 0.1.11

- New: every history page has a collapsible *Character* block above the statistics: the equipment of one scan, arranged like the character screen of the game. Each slot shows the item in its quality colour, its item level, upgrade track, enchantment, its stats and a note on an empty gem socket; the head line names the specialization and the average item level, and below the slots stands the sum of the secondary stats of the equipped items. Pick any scan that has equipment data and compare it with the previous one: slots whose item, item level, enchantment, upgrade or gems changed get a gold edge. The shirt and the tabard are left out, and the symbols are drawn by the page: the item pictures of the game are not shown
- New: two more lines on the history page, the equipped and the overall item level of every scan. The overall one takes the best piece for each slot among everything the character carries, so it is higher when a better piece waits in the bags; a note under the chart says so
- Note: only scans taken with the addon of 0.1.10 or later have equipment and item level. Older scans leave a gap in the lines and have no Character block; nothing is filled in afterwards
- Note: the names of the slots, stats and upgrade tracks are the game's own words in German and English, compared with the client texts of the game, not with a running client. An empty gem socket is recognized from the gem ids only; the stats of inserted gems are not in the stored data and are not part of the sum
- Note: the first read after the update makes every history page again, so the new block appears without a new scan
- Changed: the addon itself is unchanged, but its version follows the program version, so after updating the window asks once to run *1. Install / update addon*
- Docs: both READMEs and the landing page describe the Character block; all pictures of the landing page are made again and a new one shows the block
- Developer: the page data of a history page carries the equipment of every scan (`gear`) and the names of slots, stats and tracks (`names`); the demo data (`tools/make_demo.py`) has invented equipment that changes over the scans and writes `history/shot-character.html` for the new picture; tests for the equipment in the page data, the names, the slots shown and the demo equipment

## 0.1.10

- New: a collapsible *Reputation* block on the stats page shows the reputation of the ticked characters: every faction in the order of the game, grouped by category, with the level and a bar to the next one. Friendships and renown are shown with their own levels, paragon progress and a waiting reward are marked. Account-wide reputation appears once per faction. A character whose last scan does not contain reputation yet (scanned with an older addon) is listed under the block as without reputation data; it needs one new scan
- New: the addon now keeps the last five scans of each character instead of only the latest one. *2. Read data* reads all of them, so a scan made between two reads is no longer lost as long as no more than five scans lie between them. The note about missing scans now compares with the oldest scan in the file
- New: each scan also records the character's specialization, its average item level, the equipped items (name, item level, stats, enchantment, upgrade level, sockets, gem ids) and the reputation list. They are stored in the database; only the reputation is shown so far
- Changed: on the stats page the character selection now sits directly above the parts it controls (Reputation and the statistics table); Rates, Groups and History stay above it
- Note: the database is updated to a new layout (schema 3) on the first read; a permanent copy of it is made first (`data/backups/migration/`). Older scans have no gear or reputation, nothing is filled in afterwards
- Note: the data file of the addon grows with the new parts: 1.2 MB with three characters scanned (before: 1.0 MB for 19 characters); about 6 MB with 19 characters is calculated, not measured in the game
- Note: gem sockets are recorded as gem ids (0 = empty), without name or values
- Changed: the addon changed, so its version follows the program version: after updating the window asks once to run *1. Install / update addon*
- Docs: both READMEs describe the last five scans and the Reputation block; the pictures of the landing page show the new order of the stats page
- Developer: tests for the ring of scans, the gear and reputation reading (with a faked game interface), the reading of `history`, schema 3, the gap note, the reputation in the page data, the order of the blocks and the version `0.1.10` in the update check; the demo data (`tools/make_demo.py`) carries an invented reputation

## 0.1.9

- New: *2. Read data* says when scans may be missing. The addon keeps only the latest scan per character, so a scan made between two reads is gone for good; when two or more days lie between the previous scan in the database and the newest one in the file, the log says so. When a read brings nothing new it shows how old the newest scan in the file is. Reading one WoW account now also names the other accounts that have data (every account has its own file)
- New: before a copy of the database is made, it gets a quick integrity check. If it fails, the read stops before anything is changed, no copy is made and no old copy is deleted, so a damaged database can no longer replace your good copies. Restore one as described in the README
- Fixed: an error while downloading an update (an interrupted download, a damaged archive) is now always shown. Before, some errors ended the download silently and every later update check did nothing until the program was restarted
- Fixed: the update helper takes every path literally. An install folder with square brackets in its name (for example `D:\Games\WoW [Retail]\StatTracker`) made the update stop with a wrong message. A rollback that cannot remove the new files now says so instead of reporting a restore, and a leftover lock file of an earlier helper no longer blocks an update when its number now belongs to another program
- Fixed: the updater refuses a redirect to an address that is not https, not only a first address that is not
- Fixed: in the Excel export a name or value from the game file that starts with `=` stays text; it was stored as a formula
- Note: the fixes to the update helper and to the download only apply to updates that start from 0.1.9 or later, because the running version supplies them. Updating from 0.1.8 still uses the old ones
- Changed: the addon itself is unchanged, but its version follows the program version, so after updating from 0.1.8 the window asks once to run *1. Install / update addon*
- Docs: both READMEs say that the addon keeps only the latest scan per character and mention the integrity check
- Developer: the build checks the finished bundle (the data files in `_internal` and every module of `src/`) and stops if something is missing; new tests guard the data version of the addon, the asset names of the release workflow, the imports of the leaf modules and which module may write files

## 0.1.8

- New: a history page for every character with at least two scans. Pick up to ten statistics and see them as lines over your scans, as absolute values or as an index (first value = 100); gold is shown in gold and played time in hours, a scan without a number leaves a gap. The stats page has a new *History* block that links the pages
- Note: *2. Read data* writes the pages into `data/history/` (`data/history_<version>/` for the other game versions), only for characters with a new scan, a missing page, or after a program update. Everything in that folder can be made again from the database. The pages need no internet; the links on the stats page work while the folder lies next to it
- Note: if a history page cannot be written (for example plotly.js is missing), the import still completes and the log shows a warning
- Changed: the addon itself is unchanged, but its version follows the program version, so after updating from 0.1.7 the window asks once to run *1. Install / update addon*
- Docs: both READMEs and the landing page describe the history pages with a picture (invented demo data) and credit plotly.js (MIT)
- Developer tool: `tools/make_demo.py --snapshots N` makes a demo with N scans per character and the history pages, for the screenshots

## 0.1.7

- New: presets for the *Groups* block. A preset remembers the grouping, the figures shown and the added statistics under a name; choose one from the list to apply it, save the current setup under a name (an existing name is overwritten) or delete a preset. The characters and groups ticked are not part of a preset
- Note: presets are kept in the browser (local storage), not in the page and not in `data/`. They apply to all StatTracker pages opened in that browser, and a page you pass on does not carry them. Where the browser blocks local storage the row is hidden and the block works as before
- Changed: the addon itself is unchanged, but its version follows the program version, so after updating from 0.1.6 the window asks once to run *1. Install / update addon*

## 0.1.6

- New: the stats page shows the race next to class and level of each character, in the rates block and in the column header. The scan date moves to a line of its own in the column header
- New: a collapsible *Groups* block groups the characters ticked above by class, race, faction or realm and shows per group the number of characters, the average level, the total played time and the four rates per hour (sum of counters / sum of hours, "n of m characters" where one cannot be used). Any statistic with a number can be added as a column (sum, average or maximum; gold is shown in gold)
- Note: class and race are grouped by the language-independent name the addon records since 0.1.5. A character not scanned again since then is listed under "unknown", nothing is guessed from the stored, gender dependent text. Faction and realm work for every character
- Note: the Excel export is unchanged and has no groups
- Docs: the landing page and both READMEs describe the Groups block, the screenshots are redone

## 0.1.5

- New: with every scan the addon records the class (as a language-independent name) and the race of the character, and the database keeps both per scan (database schema 2). The stats page does not use them yet
- Note: scans taken before have no race and never get one afterwards, because a race can change. After the update run *1. Install / update addon* and scan each character once more (`/statscan`)
- Note: the first read after the update upgrades the database to schema 2 and leaves one copy named `pre-v2` in `data/backups/migration/`
- Changed: a `StatTracker.lua` with a newer data format than the program knows is refused before the database is opened (no copy, no change), with a message to update StatTracker
- Docs: both READMEs mention the recorded class and race

## 0.1.4

- New: before an import writes to an existing database, StatTracker copies it into `data/backups/`. `daily/` keeps one copy per day for the last 7 days; `migration/` keeps one copy before every database upgrade and is never deleted automatically. If a copy cannot be written, the import stops before it changes anything
- Note: a database that has no schema number yet (it was not read since 0.1.3) gets one copy in `migration/` at its first read, named `pre-v1`
- Changed: the addon itself is unchanged, but its version follows the program version, so after updating from 0.1.3 the window asks once to run *1. Install / update addon*
- Docs: both READMEs describe the backup folders and how to restore a copy

## 0.1.3

- New: the stats page shows rates per hour played (creatures killed, honorable kills, deaths, gold) for every character and as a total over all of them, in a collapsible block. If a number cannot be worked out, for example because of too little played time, the page says why instead of showing a value
- New: the stats page is titled "WoW-StatTracker" and has a footer with the version, a link to the project page, the copyright and the license
- New: the statistics database carries a schema version. The first read with this version stamps your existing database (a number in the file header, no data changes). A database from a newer program is refused untouched, by the import and by the Excel export, with a message to update
- Changed: the addon itself is unchanged, but its version follows the program version, so after updating from 0.1.2 the window asks once to run *1. Install / update addon*
- Docs: the landing page and both READMEs describe the rates; the screenshots are new and made from invented demo data (`tools/make_demo.py`)

## 0.1.2

- Fixed: the update dialog could open twice when the check at start and a manual check overlapped; the second dialog blocked the running update and *Update now* could start a second download. It now opens once
- Changed: the addon itself is unchanged, but its version follows the program version, so after updating from 0.1.1 the window asks once to run *1. Install / update addon*

## 0.1.1

- Fixed: the addon status now also checks the interface number. After a WoW patch the game shows the addon as out of date while the window still said "ok"; it now reports "interface number does not match the game", and *1. Install / update addon* sets the new number
- Changed: the addon itself is unchanged, but its version follows the program version, so after updating from 0.1.0 the window asks once to run *1. Install / update addon*

## 0.1.0

First repository release (continues the earlier 0.0.x packages).

- New: Windows release as `StatTracker.exe` (PyInstaller `--onedir`), no Python needed
- New: German/English interface, stats page and Excel export follow the chosen language
- New: enabled game versions are configurable (*Settings*); default is Retail only
- New: *Uninstall addon* button (optionally also the addon's SavedVariables; local data is never deleted)
- New: About information in the window (version, repository link, copyright, license)
- New: self-updater with SHA256 verification, backup and automatic rollback
- New: addon status in the window (installed / outdated), addon messages in German or English by game language
- Changed: the addon scan is spread over about 10 seconds in small slices instead of one burst (no game freeze); chat shows "Stat sync started" and "Stat sync done"
- Changed: the repository is `Wewoc/WoW-StatTracker`; the update check is active, and a repository without a release counts as "up to date"
- Docs: disclaimer ("as is", use at your own risk) in both READMEs, on the landing page and in the About window
- Docs: game version status is now stated plainly - Retail tested and works, BC Anniversary tested and does not work (the game provides no statistics), all others untested; WoW Forever is no longer mentioned
- Changed: on a game version without statistics the addon says so in chat ("This game version provides no statistics ...") instead of a raw Lua error
- New: the stats page has a *Select all / Deselect all* button for the characters
- Changed: all user data lives in the `data` folder next to the program
- Changed: author and copyright are Wewoc; license GPL-3.0-or-later
- Changed: `parser.py` is now `stat_parser.py`; `check_stats.py` moved to `tools/`
