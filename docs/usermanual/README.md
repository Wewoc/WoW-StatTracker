# StatTracker — User manual

[Deutsch](README.de.md) · [← Back to the overview](../../README.md)

StatTracker reads the **game statistics** of your World of Warcraft characters through a small addon, keeps every scan in a local database (with history) and lets you **compare your characters** on a page inside the program window (or opened in your browser) or in an Excel file. Everything stays on your computer.

![Animated tour with invented demo data: the table comparing the characters, the groups, the heatmaps of the play time, the map with flight routes and a history chart.](../images/tour-en.gif)

- Windows program with its own window: the stats page is shown inside it, there is no browser to set up; English and German interface, six colour schemes
- **Top 5**: five tiles at the top of the page, each one value you chose (a statistic, summed up for all characters, a class, a race, a faction, a realm or one character)
- **Personal goals**: a list below the Top 5 with what you reached of a target (a statistic, played time, a level or your gold), in percent, and when you will probably get there
- Rates per hour played (kills, deaths, gold) for each character and as a total; if a number cannot be worked out, the page says why
- **Added lately**: what each character gained since an earlier scan (creatures killed, killing blows, deaths, gold, levels), with the value per hour of play
- **Sessions**: per character the number of play sessions, their average and total duration and the latest one with its change of gold (recorded by the addon, 0.3.0 and later)
- **When I play**: two heatmaps of your play time from the sessions, by weekday and time of day and as a calendar with a square per day
- Groups your characters by class, race, faction or realm
- **Time played by class**: a heatmap of the total played time, class against race, faction or realm
- **Characters** tab: leave characters out of the page, the history pages and the Excel file (by class, race, faction, realm, level or one by one) without losing anything, or delete a character from the database for good (with a copy first)
- **Zones and gathering** (addon 0.5.0): the time in each zone, instance and on flight paths, and what you gathered where with herbalism, mining, skinning, fishing and disenchanting - as a table and as a **map** with the visited zones colored from yellow (little) to red (much)
- **Flight routes** (addon 0.6.0): the ways you flew with the flight masters, as lines on the map, thicker the more often you flew them; beside the map a list with start and destination (names from addon 0.6.2), a click shows only that route
- **Movement map** (addon 0.6.1): where your characters moved, zone by zone on the minimap of the game, with the share of time on foot, on a mount and in travel forms
- Under every character the page says since when it is tracked, with the level of then
- **Live window in game** (the addon alone, no program needed): the statistics of the character you play, with the change since login, the session gold, the played time, rates per hour, your current zone and what you gathered; a button each for the **details** of all zones and for the **map**; `/statlive` shows or hides it
- A history page for every character with at least two scans: pick statistics and see them as lines over your scans
- Works per game version; by default only **Retail** is enabled
- **Chat** tab (off by default): ask about your statistics in your own words; a model running on your computer (Ollama or Magnitude) answers
- Your own AI program can ask for the statistics through **MCP** (off by default)

![The StatTracker stats page: five Top 5 tiles at the top, below them a table comparing five characters, the best value of each row highlighted in green.](../images/stats-en.png)

## Contents

- [Quick start (release download)](#quick-start-release-download)
- [Zones, gathering and the map](#zones-gathering-and-the-map)
- [Movement map](#movement-map)
- [The window](#the-window)
- [Top 5](#top-5)
- [Personal goals](#personal-goals)
- [Characters](#characters)
- [AI chat (local model)](#ai-chat-local-model)
- [Live window in game](#live-window-in-game)
- [Game versions](#game-versions)
- [Uninstall](#uninstall)
- [Language](#language)
- [Updates](#updates)
- [Where is my data?](#where-is-my-data)
- [Run from source](#run-from-source)

## Quick start (release download)

1. Download `StatTracker.zip` from the latest release and unpack it into **your own folder**, for example `Documents\StatTracker`. Do not use `C:\Program Files`: the program keeps its data next to itself and needs write access. The download is about 160 MB because the program carries its own browser engine to show the page.
2. Start `StatTracker.exe`. Windows SmartScreen may warn because the file is not code-signed: *More info -> Run anyway*.
3. Choose your **WoW folder** (the folder that contains `_retail_`) and the account.
4. In the *Addon* group choose the game version and click **Install / update addon**. The addon is also on [CurseForge](https://www.curseforge.com/wow/addons/stattracker), where its updates arrive through an addon manager. Every addon version is also published as a ZIP with a checksum file in the repository [StatTracker-Addon](https://github.com/Wewoc/StatTracker-Addon) (releases only, the source stays here). With the update check on, the button takes the newest of these releases when it is newer than both the addon that comes with the program and the installed one (the ZIP is checked against its checksum before anything is installed); otherwise, or if anything goes wrong, it installs the addon that comes with the program and the log says why. The button never overwrites a newer installed addon with the older copy that comes with the program.
5. In game, once per character: `/statscan`. The scan takes about 10 seconds (spread out so the game does not freeze): chat shows "Stat sync started", then "Stat sync done" and "Played time ... recorded". Wait for that, then `/reload` (or log out). The addon also scans automatically 10 seconds after login.
6. **Read + open**: it reads the data of every enabled game version one after the other and shows the pages in the *Page* tab of the window (choose the game version above) - or **Export to Excel**.

Repeat step 5/6 whenever you want fresh numbers. Scans that were read stay in the database. The addon itself keeps the last five scans per character, so a scan is only lost when more than five were made between two reads (the log says when scans may be missing): read the data after every play session if the history matters to you. Every WoW account has its own file; choose the account in the program (the log names the other accounts that have data).

The addon also records each character's class (as a language-independent name) and race with every scan. Scans taken with an older addon lack this data and it is never filled in afterwards: those characters are listed under "unknown" for class and race in the Groups block - nothing is guessed. Run *Install / update addon* and scan the character again to get it.

Each scan also records the specialization, the average item level, the equipped items (with enchantment, upgrade level and sockets) and the reputation list; they are stored in the database. The equipment is shown on the history page of the character (below); the reputation in the collapsible *Reputation* block of the stats page, which lists every faction of the ticked characters in the order of the game, with its level and a bar to the next one (friendships, renown and paragon included; account-wide reputation appears once). Scans taken with an older addon have none of this and it is never filled in afterwards: those characters are named under the block as without reputation data - scan them again with the updated addon.

The stats page shows race, class and level under each name. Its collapsible *Groups* block sums up the ticked characters by class, race, faction or realm: number of characters, average level, played time and the rates per hour. Any other statistic with a number can be added as a column (sum, average or maximum). A preset saves the grouping, the figures and the added statistics under a name; it is kept in the settings of the program (`data/config.json`), not in the page. The Excel export has no groups.

The block *Time played by class* below it shows the total played time of the ticked characters as a heatmap: the classes as rows, and race, faction or realm as columns, with the sums. The stronger the gold, the more time; the characters behind a field appear when the pointer rests on it. A class or race the scan does not know is listed as unknown.

![The Groups block: characters grouped by faction with number of characters, average level, played time, rates per hour and two added statistics.](../images/groups-en.png)

![The Added lately block: per character the gains since an earlier scan and the value per hour of play.](../images/recent-en.png)

![The Sessions block and the two heatmaps: by weekday and time of day, and as a calendar.](../images/sessions-en.png)

Every character with at least two scans also gets a **history page**, linked from the *History* block of the stats page: pick up to ten statistics and see them as lines over your scans, as absolute values or as an index (first or last value = 100). A scan without a number leaves a gap, nothing is filled in. *Read + open* makes the pages (for characters with a new scan or new item pictures) and needs no internet; the links work as long as the `history` folder lies next to the stats page.

Two more lines are on offer there: the equipped and the overall item level of every scan (the overall one takes the best piece of each slot among everything the character carries, so it is higher when a better piece waits in the bags). A third group comes from the play sessions the addon records (addon 0.3.0 and later): the **gold balance** at the start and at the end of every session, and the gold received and spent per session (gross: every change of the character's gold counts, also gold moved to or from a bank). A session the addon did not count has no point there, and the balance line only joins measured points: between two sessions the amount may have changed. Above the chart a collapsible *Character* block shows the equipment of one scan, arranged like the character screen of the game: for every slot the item with its item level, upgrade track, enchantment, stats and a note on an empty gem socket, plus the sum of the secondary stats (the values of inserted gems are not in the stored data and are not part of it). You can pick any scan and compare it with the previous one; slots that changed are marked. The shirt and the tabard are left out.

![The history page of one character: four statistics shown as an index over twelve scans, with the list of all statistics on the left.](../images/history-en.png)

![The gold balance of one character over the play sessions on the history page.](../images/balance-en.png)

![The Character block of the history page: sixteen equipment slots with item picture, name, item level, upgrade track, enchantment and stats; slots changed since the previous scan have a gold edge.](../images/character-en.png)

The slots show the item pictures of the game when StatTracker has them. While reading the data it looks up the pictures of the items your characters wore in the game files of your WoW installation (read-only, the game may be running), keeps each as a small PNG file in `data/icons` and embeds them in the history pages; where a picture is missing the page keeps the symbol of the slot. Only the pictures that are still missing are read, so the first read takes a few seconds longer and later ones hardly any; the program makes no network request for them. The option *Read item icons from the game files when importing* in the *Settings* tab is on by default; with it off, the pictures read earlier stay visible. The pictures belong to Blizzard Entertainment: they are made on your computer from your own installation, they are not part of StatTracker, the picture above shows a few of them (© Blizzard Entertainment), and a history page that you pass on contains the pictures it shows.

## Zones, gathering and the map

The addon records in which zone you are and what you take out of the loot window when you gather: herbs, ore, leather, fish and disenchanted materials (wood is not counted; chests and the normal loot of creatures do not count). The stats page shows it for the ticked characters in two blocks. **Zones** is a table per zone: time, the AFK time in it and the number of items per kind, with the items themselves one click further. **Map** shows the continents in grey with the visited zones colored by time or by one kind of gathering; the figure appears when the pointer rests on a zone. *Flights* and *Time + flights* draw your flight routes as lines, thicker the more often you flew them; the choice appears once there are flights. Beside the map a list then names each route (start → destination, names from addon 0.6.2) with the number of flights; a click shows only that line. Cities have no outline of their own and are shown as a dot. The time includes questing and standing around, so an amount per hour is not a pure farming rate.

With sessions that recorded them (experience per session from addon 0.6.4), **Zones** has three views: **Gathering** (as above), **Leveling** (time, level range, experience per hour, level percent per hour, quests) and **Yield** (gold and kills per hour, deaths). A rate is worked out only over the time in which the value was counted, without the time away from the keyboard, and only from 10 minutes on; otherwise the table shows a dash. From addon 0.6.5 on, gold per zone counts what came in while no vendor, mail, auction house, trade or bank window was open; data recorded by addon 0.6.4 still contain everything received. **Map** can color the zones by level percent per hour, gold per hour and kills per hour as well. Bank characters (see *Characters*) are left out of Leveling, Yield and these rates.

![The Map block: two continents in grey, the visited zones colored from yellow to red by the time spent there, with flight routes as blue lines. Invented demo data.](../images/map-en.png)

![The Zones block: per zone the time, the AFK time and the number of herbs, ore, leather and fish. Invented demo data.](../images/zones-en.png)

The map is drawn from your own WoW installation: while reading the data StatTracker puts the pictures of the continents and the outlines of your zones together from the game files (read-only, no network) and keeps them in `data/maps`. This goes with the option *Read item icons from the game files when importing*; with it off and nothing read before, the zones show as dots on an empty ground. The map pictures belong to Blizzard Entertainment (© Blizzard Entertainment). Time and gathering are recorded since addon 0.4.0, the places on the map since 0.5.0, flight routes since 0.6.0. Earlier flights cannot be added, and a flight that is cut short by `/reload` or logout, or that leads to another continent, is not recorded as a route.

## Movement map

From addon 0.6.1 on the addon notes once a second where you are while you move, and how: on foot, swimming, on a mount, flying or in a druid's form. It counts the seconds per spot of the zone, not the order, so this is a heat map and not a route. Standing still, flight paths, instances, vehicles and the time as a ghost are not counted as movement. Switch it off with `/statmoves off` (or the check box in the game's options); `/statmoves reset` deletes what was recorded.

From addon 0.6.5 on the addon also notes for each spot how long you stayed there (standing included, not while away from the keyboard), how much of that you were in combat, deaths, experience and gold received. Gold received while a vendor, the mail, the auction house, a trade or a bank is open is not assigned to a spot. The same switch and reset apply. On a zone page of the movement map, **Colored by** shows movement, stay, combat, experience, gold earned or deaths (only what there is data for), and the pointer on a spot names its values; where a field of 10 × 10 spots has at least 5 minutes of stay, also experience and gold per hour around there, without bank characters. The addon window does not show these values.

From addon 0.6.3 on, a zone page also shows your whole **time in the zone** since the movement is recorded, and how much of it you were moving, in combat, dead, resting, in a group or away from the keyboard. These lines overlap and do not add up. On the continent, the time of the flights counts to **Mounts and more** (flights made from then on).

In the program the block **Map** has the link *Open the movement map*. There you choose the continent and click a zone; the zone is shown as the minimap of the game (Kalimdor and the Eastern Kingdoms, else as the painted map), with mouse wheel zoom. Next to the map stand the time on the move and the share of each way of moving; mounts and travel forms are summed up as **Mounts and more**, and a click on a line shows only that way. In game, the map window of the addon offers **Movement** for the character you play, and a click on a zone shows it large.

The pages lie in the folder `stats_map` next to the stats page (`stats_<version>_map` for the other game versions) and only work together with it. A page holds its pictures and can be several MB large. Fast movement on a small map, such as flying in a city, shows as separate dots rather than a closed trail. The maps belong to Blizzard Entertainment (© Blizzard Entertainment).

## The window

The window has these tabs. **Settings** holds the game folder, game version and account, the options (game versions, update check, item pictures, the *Design*), the buttons and the log. **Page** shows the stats page inside the window; *Reload* reads the file again, and *Open in browser* opens a **snapshot** of what the window shows now - the ticked characters, filters, sorting, grouping and added statistics - as the file `stats_snapshot.html` next to the stats page (it is written again at every click). In the browser the controls of the snapshot are locked, because a page there has no connection to the program: it is a state, not a live copy. **Top 5** sets the tiles and **Goals** your personal goals (both below). **Characters** leaves characters out or deletes them (below).

![The program window, Settings tab: game folder and account, the options, the Addon group (game version, install, uninstall), the actions and the log.](../images/app-en.png)

The *Design* dropdown offers six colour schemes; the window and the stats page follow it, and the change applies after a restart. A page opened in a browser shows the original colours.

## Top 5

Up to five tiles stand at the very top of the stats page. Each shows one value from the newest scan of your characters: a statistic of your choice, combined as a **sum**, an **average** or a **maximum** over all characters, over one class, race, faction or realm, or for one character. A tile names the statistic, the function and whom it is about, and says how many characters it is made of when some had no number ("10 of 23 characters"); where no number exists it says so, nothing is made up. Gold is shown in gold and played time in hours. The tiles do not follow the ticked characters.

Set them in the **Top 5** tab: type a part of the name of a statistic and pick it from the list that opens under the box, choose the function and whom it is for (a click into the last box opens its list), then *Save and write the page again*. Every game version has its own tiles: choose the version above the rows; the page of that version is written again at once. A row without a statistic stays empty.

![The Top 5 tab: five rows with statistic, function, scope and choice, and the button to save and write the page again.](../images/top5-en.png)

## Personal goals

Set a target in the **Goals** tab: the kind (a statistic, played time, level or the gold you own), for one character, all characters together or all characters of one faction (the warband bank counts only for all together), the target number (gold in gold, played time in hours) and the number of days the forecast looks back (30 by default). *Add goal* saves it and writes the page of that game version again; mark a goal and press *Remove the marked goal* to take it out. There is no limit on the number of goals, and every game version has its own.

The page lists them below the Top 5: what is reached of the target and in percent, what was added in the period, and about how many days or weeks are still missing at that pace. The pace is counted per calendar day, so a break in playing makes the estimate longer. Without growth, or with less than a day of history, the page says so instead of guessing. A level goal of all characters is about the highest one.

- **Gold** is the money at the end of the newest play session of each character, plus the warband bank (Retail, from addon 0.6.6 on) for all characters together. A character without recorded sessions is not counted. An emptied warband bank is noted if the session in which you empty it had read an amount before and lasts at least a minute; otherwise the last amount is still counted.
- **Level goals in WoW Forever** (up to level 60) are calculated in experience, because a level near the end costs many times one near the start. The table of experience per level is part of the program and may need an update after a game patch. In Retail levels are counted as equal.


## Characters

The **Characters** tab has a block for every enabled game version (choose the version at the top); a version without data shows a note instead.

**Ignore** keeps characters off the outputs and loses nothing: the database and the addon keep every scan, and the rules are applied again each time the page, the history pages or the Excel file are made. In the form pick a *type* (class, race, faction, realm, one character, or *level under* a number), the *value* from the list and for which outputs it counts (*Page*, which includes the history pages, and/or *Excel*), then *Add to the list*. The list shows each rule with its targets and how many characters it hits; "unknown" is a value too (characters scanned before class and race were recorded). Several rules work together: a character is left out as soon as one of them hits it. For a level the newest scan counts, so a character that reaches the level appears with its whole history. Changes are a draft ("Changed, not applied yet") until you press *Apply*, which saves the list in the settings and writes the page and the history pages of that game version again (the history page of a character that is left out is deleted and made again when the rule goes). The pages of the other game versions follow at the next read and the Excel file at the next export. Every game version has its own list.

**Delete** removes a character from the database of a game version for good, for example one you deleted in game. Pick the character, add it to the delete list and press *Apply*: a question names the characters, and with *No* nothing happens. With *Yes* StatTracker first copies the database into `data/backups/delete/`, then deletes all scans, equipment and reputation of those characters in one step (all or nothing) and writes the pages again. The deleted characters go on a **blacklist**, shown below the list: the addon keeps a character in its file even after you delete it in game, so without the blacklist the next read would bring it back. If you take an entry off the blacklist (tick it, *Remove ticked from the blacklist*), the next read takes that character in again as far as the file still holds it; an entry for a character you deleted in game can simply stay. To undo a deleting afterwards, restore the copy as described under "Where is my data?".

**Bank characters** marks the characters that only hold gold and goods. Pick one and press *Mark as bank character*; the list is saved at once and the page is written again. A bank character stays on the page; only where zones are compared (Leveling, Yield, the rates on the maps) it is not counted.

## AI chat (local model)

The **Chat** tab answers questions about your stored statistics, for example "Which of my characters died most often?" or "What changed for Mirella since 1 December 2026?". It is off until you switch it on.

1. Install [Ollama](https://ollama.com) or Magnitude and download a model that can use tools. StatTracker does not bring a model with it.
2. With Magnitude, load the model there first.
3. In the *Chat* tab switch the chat on, choose the model and the game version (Retail, WoW Forever or both), and ask.

The model reads through a few fixed queries and cannot change anything. Characters that the *Characters* tab keeps off the page are not shown to it either. Under each answer you see which queries the model used. Every question stands on its own, and nothing of the chat is saved.

**Known problem: give the year with a date.** Small models often fill in a wrong year for a date like "since 1 December" and then answer from the wrong time. Write "since 1 December 2026", and check answers that matter to you.

How good the answers are depends on the model. Large models (for example Qwen4 35B, which needs a strong computer) do far better than small ones; a small model may pick the wrong statistic or give up. Depending on model and computer, an answer takes from seconds to several minutes.

The chat talks only to the model server on your own computer and refuses the cloud models of Ollama.

### Other AI programs (MCP)

AI programs that can start a local MCP server can ask StatTracker for your statistics, with the same fixed read-only queries as the chat.

1. In the *Chat* tab tick **Other programs may ask for the statistics (MCP)**. It is off until you do.
2. Click **Copy entry** and add it to the MCP servers of your AI program.
3. Ask your questions there. The AI program starts StatTracker itself; no window opens and no network port is used.

Characters that the *Characters* tab keeps off the page are not shown here either, and unticking the box takes effect at once. The entry contains the path of the program: if you move the StatTracker folder, copy it again. Quit the AI program before you update StatTracker.

**Your data:** if the AI program uses a cloud model, everything it asks for, character names and play times too, goes to its provider. StatTracker has no say in that.

## Live window in game

The addon alone, without the program, shows a small **live window** for the character you are playing. Install the addon (step 4 of the quick start); nothing else is needed. `/statlive` shows or hides the window (it can be put in a macro on a key), `/statlive text` prints the values in the chat, `/statlive watch` follows every change, and `/statlive lock` keeps the window from being dragged by mistake (`/statlive unlock` releases it). The padlock beside the close button does the same.

![Illustration of the live window: since when the character is tracked, five statistics with the change since login, session gold, played time, rates per hour, experience per hour, the current zone, what was gathered and the buttons Details and Map. Invented demo values; this is drawn from the texts of the addon, not a screenshot of the game, and the look in the game differs.](../images/live-en.png)

It shows five statistics (creatures killed, killing blows, deaths, quests completed, gold received) with the change since you logged in, the session gold, the played time and, after two minutes of play, the rates per hour for gold and kills. Below the maximum level it also shows **experience**: XP per hour, level percent per hour (100 % is one whole level) and the time to the next level at that rate; the rates are over the whole session, AFK time included, and the rows are missing at the maximum level and with experience gain switched off. A value the game gives is white; if the game gives none, the value of your last scan stands there dimmed and marked "(Scan)"; if there is none either, the row reads "no value" - never 0. The tooltip of a statistic row tells the value of the last scan and how old it is; the tooltip of the session gold row tells how much you received and spent in the session. The played time is estimated between the game's own answers and marked "(estimated)". The window can be moved, its width is changed at the bottom right corner, and it remembers position, width and whether it was open, also after `/reload` and a new login. While it is closed, only your money and your experience are noticed when they change (to count what you received, spent and gained); nothing else is read. A few seconds after a login the addon asks the game once for the played time; the game answers with two lines of its own in the chat, as it does for `/played`.

Two rows show your **current zone** with your time there in this session and what you have **gathered** in this session; their tooltips tell the AFK time and the items. The first row says since when the character is tracked. The button **Details** opens a list of all zones with time, AFK time and what was gathered, for this session or everything counted (one button switches between the two). The button **Map** opens the continents in grey with your zones lit up from yellow (little) to red (much): choose the continent from the list (those with your time are marked with `*`), this session or everything, what is shown from a second list (time, flights, time with flights, movement or one kind of gathering), and a dark or light look. Flight routes are light blue lines, thicker the more often you flew them. Neither needs the program. The addon keeps the last 1000 sessions and adds the zones and flights of older ones into a lasting sum, so *Total* does not shrink.

![Illustration of the details window: a sum and one line per zone with time, AFK time and the number of herbs, ore, leather and fish. Invented demo values, not a screenshot of the game.](../images/details-en.png)

![Illustration of the map window in its dark look: a grey continent with the visited zones lit from orange to red and the flight routes as light blue lines. Invented demo values, not a screenshot of the game; the light in the game looks different. Map © Blizzard Entertainment.](../images/addonmap-en.png)

The page *StatTracker* in the game's *Options -> Addons* explains the commands, has check boxes for the window (lock its position, colour the numbers green or red against your own average, choose which rows it shows), gives the link to the project page in a field to copy from, and says what the program is good for. The window saves its settings in a second variable of the addon, `StatTrackerUI`; the program ignores it, and the scan data (`StatTrackerDB`) are not touched. The addon also records every play session (start, end, the time you were flagged AFK, the gold at the start and at the end with how much came in and went out, the five live statistics at the start and at the end, and the experience and levels gained; and for every zone of the session the experience, level progress, gold received and paid out, creatures killed, killing blows, deaths, quests turned in and your level there) in a third variable, `StatTrackerSessions`, when you log out or reload; the program reads them with its next import and shows them on the stats page and the history pages (experience and the values per zone are not shown by the program or the addon windows yet; kills right after a zone change may count to the new zone).

## Game versions

Only game versions you enabled show up in the dropdown. The default is **Retail** only. Open the *Settings* tab to enable **WoW Forever**; game versions that are not tested yet are greyed out there and cannot be enabled. Every game version gets its own database and page (`wow_stats.db` / `stats.html` for Retail, `wow_stats_<version>.db` / `stats_<version>.html` for the others).

| Game version | Status |
|---|---|
| Retail (`_retail_`) | tested, works |
| WoW Forever (`_forever_`) | tested, works |
| BC Anniversary (`_anniversary_`) | tested, **does not work**: this game version provides no statistics, so there is nothing to read |
| all others | untested |

If WoW reports the addon as outdated: in game run `/dump (select(4, GetBuildInfo()))` and put the number into `StatTracker.toc` (`## Interface:`). The program sets it for you from `.build.info` when it installs the addon.

## Uninstall

- **Addon:** *Uninstall addon* removes `Interface\AddOns\StatTracker` of the selected game version. It asks before it also deletes the data the addon stored inside WoW (`StatTracker.lua` in `SavedVariables`) - default is to keep it. Your local database and pages are never deleted by this button.
- **Program:** close it and delete its folder.

## Language

The window language is the dropdown at the top right of the *Settings* tab (German / English), remembered between starts; the first start follows your Windows language. The generated stats page and Excel file use the same language.

The **names of the statistics** come from the WoW client and are shown in the client's language - they are not translated by StatTracker.

## Updates

At start (switch off in the *Settings* tab) StatTracker asks GitHub whether a newer release of the program and a newer release of the addon exist. If there is a newer program, *Update now* downloads `StatTracker.zip`, verifies it against `StatTracker.zip.sha256` (no checksum, no update), replaces **only the program files** and restarts. Your `data` folder is never touched. The previous version is kept in `_update_backup` and restored automatically if the new one does not start. A newer addon shows in the status line ("new: ...") and is installed by *Install / update addon*: with the update check on, the button asks GitHub again and downloads `StatTracker-addon.zip` from the repository [StatTracker-Addon](https://github.com/Wewoc/StatTracker-Addon) only if that release is newer than the addon that comes with the program and than the installed one. The ZIP is checked against `StatTracker-addon.zip.sha256` (no checksum, no addon), and every file in it is checked before anything is unpacked. If anything fails, or the update check is off, the addon that comes with the program is installed and the log says why. The only requests that leave your computer are these checks and the downloads that follow your click; they send no personal data. (The *Chat* tab, if you switch it on, talks to the model server on your own computer.)

## Where is my data?

Next to the program, in the `data` folder: `config.json` (the settings, also the lists of the *Characters* tab), `wow_stats*.db`, `stats*.html`, the `history` folder (`history_<version>` for the other game versions; it can be made again from the database), the `icons` folder (the item pictures read from the game, `icons_<version>` for the other game versions; missing ones are read again), the `maps` folder (the continent pictures, zone outlines and minimap tiles read from the game; missing ones are read again), the `stats_map` folders (the pages of the movement map), the `webview` folder (what the browser engine of the window keeps; nothing you need), `stattracker.xlsx` and the `backups` folder. Back that folder up if you care about the history.

Before an import writes to an existing database, StatTracker copies it into `data/backups/`:

- `daily/` holds one copy per day for the last 7 days; older ones are deleted automatically.
- `migration/` holds one copy before every database upgrade (the file name says which version it leads to). These are never deleted automatically; delete them by hand once you no longer need them.
- `delete/` holds one copy before characters are deleted from the database in the *Characters* tab. These are never deleted automatically either.
- `merge/` holds one copy before the scans of a character that the game saved under two keys (WoW Forever: with and without a realm name) are joined under one. Never deleted automatically either.

To restore a copy: close StatTracker, copy a `.bak` file out of the folder, rename it to `wow_stats.db` (`wow_stats_<version>.db` for the other game versions) and put it into `data`. The copies lie on the same disk as the database: they protect against a faulty import or upgrade, not against a failing disk, so keep a backup of `data` somewhere else as well. If a copy cannot be written, the import stops and changes nothing. Before a copy is made, the database gets a quick integrity check; if it fails, the import stops as well, so a damaged database is not copied over your good copies - restore one as described above.

## Run from source

Python 3.10+ (the window is made with PyQt6, which the line below installs):

```bash
pip install -r requirements.txt
python src/start.py
```

Without `src/CascLib.dll` the program runs but reads no item pictures; how to build it is in [docs/DEVELOPMENT.md](../DEVELOPMENT.md), which has more.
