# StatTracker

[Deutsch](README.de.md)

StatTracker reads the **game statistics** of your World of Warcraft characters through a small addon, keeps every scan with its history on your computer and lets you **compare your characters**. For Windows, for Retail and WoW Forever. No account, no cloud.

![Animated tour with invented demo data: the table comparing the characters, the groups, the heatmaps of the play time, the map with flight routes and a history chart.](docs/images/tour-en.gif)

- **Compare** all characters side by side, with Top 5 tiles, your own goals with an estimate, groups, rates per hour and an Excel export
- **History** for every character: charts of the statistics, gold and equipment over time
- **Zones, gathering and movement** on maps: where you were, what you gathered, which routes you flew, and where leveling and gold pay off (per hour)
- **Play sessions**: how often, how long and when you play
- **In game** (the addon alone): a live window, details per zone and a map
- **Local AI** (optional): ask about your statistics in your own words, or connect your own AI program (MCP) - [more](https://github.com/Wewoc/WoW-StatTracker/tree/main/docs/usermanual#ai-chat-local-model)

**[User manual](https://github.com/Wewoc/WoW-StatTracker/tree/main/docs/usermanual)** - everything in detail, with pictures.

## Quick start

1. Download `StatTracker.zip` from the [latest release](https://github.com/Wewoc/WoW-StatTracker/releases/latest) and unpack it into **your own folder** (not `C:\Program Files`).
2. Start `StatTracker.exe`. If Windows SmartScreen warns (the file is not code-signed): *More info -> Run anyway*.
3. Choose your WoW folder and account and click **Install / update addon**.
4. In game type `/statscan`, wait for "Played time ... recorded", then `/reload`. Back in the program click **Read + open**.

The addon alone is also on [CurseForge](https://www.curseforge.com/wow/addons/stattracker).

## Game versions

**Retail** and **WoW Forever** are tested and work. **BC Anniversary** does not work (the game provides no statistics there). All others are untested.

## Your data

Everything lies in the `data` folder next to the program; updates never touch it. Copies of the database are kept in `data/backups/`. To restore one: close StatTracker, copy a `.bak` file out of that folder, rename it to `wow_stats.db` (`wow_stats_<version>.db` for the other game versions) and put it into `data`. More in the [user manual](https://github.com/Wewoc/WoW-StatTracker/tree/main/docs/usermanual#where-is-my-data).

## Disclaimer

This software is provided **"as is"**, without warranty of any kind, express or implied. **You use it at your own risk.** The author is not liable for any damage or loss arising from its use, including lost or damaged data, problems with your game installation or account, or consequences under the game's terms of service, which you are responsible for complying with.

StatTracker installs and removes files in your WoW folder, replaces its own program files when it updates itself, and writes a database next to itself - back up what matters to you (for example the `data` folder). See sections 15 to 17 of the [LICENSE](https://github.com/Wewoc/WoW-StatTracker/blob/main/LICENSE) (disclaimer of warranty, limitation of liability). The addon and the program were created with the help of AI.

## License

Copyright (C) 2026 Wewoc. GNU General Public License v3.0 or later - see [LICENSE](https://github.com/Wewoc/WoW-StatTracker/blob/main/LICENSE). This is a fan tool; World of Warcraft is a trademark of Blizzard Entertainment, which is not affiliated with this project.

Third-party software: the history pages embed [plotly.js](https://github.com/plotly/plotly.js) 2.27.0, Copyright 2012-2023 Plotly, Inc., MIT license. It is not part of this repository: the build downloads it once and checks it against a fixed SHA-256, and its license notice stays in the header of the embedded file. The pages make no network requests.

CascLib by Ladislav Zezula (MIT license, <https://github.com/ladislav-zezula/CascLib>) reads the game files for the item pictures: the build fetches its source from GitHub at a fixed commit and builds `CascLib.dll`, which is part of the program. The license text is in [THIRD_PARTY_LICENSES.md](https://github.com/Wewoc/WoW-StatTracker/blob/main/THIRD_PARTY_LICENSES.md) (in the `info` folder of the release).

The window is made with [PyQt6](https://www.riverbankcomputing.com/software/pyqt/) (GPL v3) and shows the pages with the Qt WebEngine browser engine (Qt 6 under the LGPL v3, based on Chromium); both come with the release, which is why the program is larger than before. Notices, license texts (`LICENSE-LGPL-3.0.txt`) and where the source code of Qt can be found are in [THIRD_PARTY_LICENSES.md](https://github.com/Wewoc/WoW-StatTracker/blob/main/THIRD_PARTY_LICENSES.md), which also names Python, PyInstaller and openpyxl.
