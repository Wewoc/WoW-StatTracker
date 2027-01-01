# Changelog

Changes of the addon (`addon/StatTracker`), newest first; one chapter per version of the `.toc`.
The lines of a chapter become the changelog of an addon release.

## 0.6.6

- New: a padlock beside the close button of the live window locks and releases its position
- New: each play session records the gold in the warband bank (Retail) and how far you are in your level (StatTracker 0.7.1 uses both for goals)
- New: for every spot of the movement recording it also records how long you stayed there, combat, deaths, experience and gold received (StatTracker 0.7.0 and later show them); `/statmoves` switches and resets this too
- Changed: gold received while a vendor, the mail, the auction house, a trade or a bank is open no longer counts for a zone; the totals of a session are unchanged

## 0.6.5

- New: for every spot of the movement recording it also records how long you stayed there, combat, deaths, experience and gold received (StatTracker 0.7.0 shows them); `/statmoves` switches and resets this too
- Changed: gold received while a vendor, the mail, the auction house, a trade or a bank is open no longer counts for a zone; the totals of a session are unchanged

## 0.6.4

- New: the live window and `/statlive text` show experience per hour, level percent per hour and the time to the next level (below the maximum level)
- New: a check box for these rows on the StatTracker page in the game's options
- New: each play session records the experience and levels gained
- New: for every zone it also records experience, level progress, gold received and paid out, creatures killed, killing blows, deaths, quests turned in and your level there
- Fixed: a loading screen could book your whole money as paid out and received again in a session
- Note: these values are saved from now on; the desktop program and the map do not show them yet

## 0.6.3

- New: the time in each zone also notes how long you were in combat, dead, resting and in a group
- New: how long the flights of each route took
- Note: the desktop program 0.5.3 shows them

## 0.6.2

- New: flight routes carry the names of the flight points at start and destination, also routes recorded earlier
- Note: the desktop program 0.5.2 shows the names

## 0.6.1

- New: the addon records **where you move**, once a second: the place in the zone and how you got there (on foot, swimming, on a mount, flying or in a druid's form). Standing still, flight paths, instances, vehicles and the time as a ghost are not counted
- New: the map window offers **Movement**: your ways on the continent, yellow (little) to red (much); click a zone to see it large, **Back** returns. A button sets the strength of the colour
- New: `/statmoves off`, `on` and `reset`, and a check box in the options, to switch the recording off or delete what it recorded
- Note: the recording is kept in a new saved variable, `StatTrackerMoves`; the desktop program 0.5.1 shows it in detail

## 0.6.0

- New: the addon records your **flight routes**: the way of every flight with a flight master, each route once, and how often you flew it in each session. A flight that is cut short by `/reload` or logout, or that leads to another continent, is not recorded as a route; its time still counts as travel
- New: the map shows the routes as light blue lines, thicker the more often you flew them, alone (**Flights**) or over the time (**Time + flights**)
- Changed: the button for time and gathering on the map opens a list instead of stepping through
- Changed: in the map and the details one button switches between **Session** and **Total** and names what is shown

## 0.5.0

- New: the live window shows the current zone with your time there and what you gathered in this session
- New: a button **Details** opens a list of all zones with time, AFK time and what was gathered, for this session or everything counted
- New: a button **Map** opens the continents in grey with your zones lit up from yellow (little) to red (much); light or dark look
- New: the window says since when a character is tracked
- Changed: the addon keeps 1000 sessions instead of 200, and adds up the zones of dropped sessions for good

## 0.4.1

- Fixed: the addon carries the interface number of Retail 12.1.7, so the game no longer lists it as out of date. Nothing else changed

## 0.4.0

- New: every session now records **how long you were in each zone**, with the AFK time in it. Instances are counted on their own, caves count to the zone around them, and time on a flight path is counted as travel
- New: every session now records **what you gathered in which zone**: herbalism, mining, skinning, fishing and disenchanting, with the items, their number and how many nodes, corpses or casts gave them. Wood is not counted. Only what you take out of the loot window counts; chests and the normal loot of creatures do not
- New: on WoW Forever the Tauren's duplicate of a herb and its original count as one node
- Changed: a session shorter than a minute is now also recorded when something was gathered in it
- Note: the data is collected only; neither the addon nor the program shows it yet. It is kept in `StatTrackerSessions` (`zones`, `zoneNames`, `itemNames`) with the last 200 sessions. The scan data (`StatTrackerDB`, data contract 5) are unchanged

## 0.3.1

- New: the addon counts the **gold that comes in and the gold that goes out** in every session, gross and whatever the source (mail, auction house, vendors, trade): `StatTrackerSessions` gets `gained` and `spent` next to the money at the start and at the end (copper; `gained` minus `spent` is the change). Every change of your money is compared with the one before it, also while the window is closed: only your money is read at that moment, nothing else
- New: the tooltip of the "Session gold" row in the window and `/statlive text` tell how much you received and how much you spent in the session
- Changed: a session shorter than a minute is now recorded when gold changed in it (a short login only to collect the mail); the end value of the money is the one of the last change or reading
- Note: several changes within the same moment count as one difference; payments into or out of the Warband bank (Retail) count as received or spent; a session that was already running when the addon was updated is counted from its start value on; a session in which the game gave no money value has no `gained` and `spent`, never 0. Nothing is read at the logout, as before; the scan data (`StatTrackerDB`, data contract 5) are unchanged and the program still ignores the variable

## 0.3.0

- New: the addon **records every play session** of a character in a third saved variable, `StatTrackerSessions`: when the session started and ended, how long the character was flagged AFK, the played time (an estimate, marked so), the gold and the five live statistics (creatures killed, killing blows, deaths, quests completed, gold received) at the start and at the end. The game is read while you play (about 20 seconds after the login, then every minute and shortly after money, kills and quests) and the values go into the record at once; the logout only closes it, because the game gives wrong values at that moment (the money reads 0). A `/reload` goes on with the same session. Time on the character selection screen is not part of a session, and sessions shorter than a minute are not recorded. The last 200 sessions are kept. A value the game does not give is left out of the record, never written as 0; the values are those of the last reading (field `sampled`)
- Note: the record needs a clean logout or `/reload`: nothing is written when the game crashes or is killed, and with two game clients running at the same time the one that ends last replaces the list. The AFK time is the game's own AFK flag (`/afk` or after some idle minutes); someone idle without the flag counts as active. No scan is made at the logout
- Note: the scan data (`StatTrackerDB`, data contract 5) and the window settings (`StatTrackerUI`) are unchanged; the program ignores the new variable until a later version reads it

## 0.2.5

- New: the live window can be **locked in place**: `/statlive lock` keeps it from being dragged by mistake (the corner at the bottom right still changes the width), `/statlive unlock` releases it. The lock is kept over a `/reload`
- New: the page **StatTracker** in the game's *Options -> Addons* has **check boxes** for the window: lock the position, colour the numbers, and which rows the window shows (the five statistics, session gold, played time, rates per hour and the footer with the age of the last scan). All rows are shown by default; with fewer rows the window gets smaller. `/statlive text` in the chat still shows every value
- New: optional **green and red numbers** (off by default, a check box on the options page): a statistic is green or red when your rate in the session (change per hour) is at least 10 % above or below the average of the character (value of the last scan divided by its played time), with a "^" or "v" behind the value and a line in the tooltip. Deaths are the other way round (fewer is green). Nothing is coloured in the first ten minutes of a session or without an average (no scan, no played time): no number is made up
- Note: the settings are kept in the second saved variable `StatTrackerUI` (`settings.window.locked`, `settings.rows`, `settings.colored`); the scan data (`StatTrackerDB`) and the data contract (5) are unchanged, and the program ignores the new settings

## 0.2.4

- New: a **live window** in game for the current character. `/statlive` shows or hides it (it can be put in a macro on a key), `/statlive text` prints the values in the chat and `/statlive watch` follows every change. It shows five statistics (creatures killed, killing blows, deaths, quests completed, gold received) with the change since login, the session gold, the played time (estimated between the game's own answers, and marked so) and, after a few minutes, rates per hour. A value that comes from the last scan instead of the game is marked "(Scan)" and dimmed; a value the game does not give reads "no value", never 0. The tooltip of a statistic row tells the value of the last scan and how old it is. The window can be moved, its width is changed at the bottom right corner, and it remembers position, width and whether it was open (also after `/reload` and a new login). Nothing runs while it is closed
- New: the page **StatTracker** in the game's *Options -> Addons* with a short explanation (including the command that shows and hides the window), the link to the project page in a field to copy from, and what the program is good for
