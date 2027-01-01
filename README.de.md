# StatTracker

[English](README.md)

StatTracker liest die **Spielstatistiken** deiner World-of-Warcraft-Charaktere über ein kleines Addon, behält jeden Scan mit seiner Historie auf deinem Rechner und lässt dich **deine Charaktere vergleichen**. Für Windows, für Retail und WoW Forever. Kein Konto, keine Cloud.

![Animierter Rundgang mit erfundenen Demo-Daten: die Tabelle zum Vergleich der Charaktere, die Gruppen, die Heatmaps der Spielzeit, die Karte mit Flugrouten und ein Verlaufsdiagramm.](docs/images/tour-de.gif)

- Alle Charaktere nebeneinander **vergleichen**, mit Top-5-Kacheln, eigenen Zielen mit Prognose, Gruppen, Raten pro Stunde und Excel-Export
- **Verlauf** je Charakter: Diagramme zu Statistiken, Gold und Ausrüstung über die Zeit
- **Zonen, Sammeln und Bewegung** auf Karten: wo du warst, was du gesammelt hast, welche Routen du geflogen bist - und wo sich Leveln und Gold lohnen (je Stunde)
- **Spielsitzungen**: wie oft, wie lange und wann du spielst
- **Im Spiel** (das Addon allein): Live-Fenster, Details je Zone und eine Karte
- **Lokale KI** (optional): in eigenen Worten nach deinen Statistiken fragen, oder dein eigenes KI-Programm anbinden (MCP) - [mehr](https://github.com/Wewoc/WoW-StatTracker/blob/main/docs/usermanual/README.de.md#ki-chat-lokales-modell)

**[Handbuch](https://github.com/Wewoc/WoW-StatTracker/blob/main/docs/usermanual/README.de.md)** - alles ausführlich, mit Bildern.

## Schnellstart

1. `StatTracker.zip` aus dem [neuesten Release](https://github.com/Wewoc/WoW-StatTracker/releases/latest) laden und in **einen eigenen Ordner** entpacken (nicht nach `C:\Program Files`).
2. `StatTracker.exe` starten. Warnt Windows SmartScreen (die Datei ist nicht signiert): *Weitere Informationen -> Trotzdem ausführen*.
3. WoW-Ordner und Account wählen und **Addon installieren / aktualisieren** anklicken.
4. Im Spiel `/statscan` eingeben, auf „Spielzeit ... erfasst“ warten, dann `/reload`. Zurück im Programm **Einlesen + öffnen** anklicken.

Das Addon allein gibt es auch bei [CurseForge](https://www.curseforge.com/wow/addons/stattracker).

## Spielversionen

**Retail** und **WoW Forever** sind getestet und funktionieren. **BC Anniversary** funktioniert nicht (das Spiel stellt dort keine Statistiken bereit). Alle anderen sind ungetestet.

## Deine Daten

Alles liegt im Ordner `data` neben dem Programm; Updates fassen ihn nie an. Kopien der Datenbank liegen in `data/backups/`. So stellst du eine wieder her: StatTracker schließen, eine `.bak`-Datei aus dem Ordner kopieren, in `wow_stats.db` umbenennen (`wow_stats_<Version>.db` bei den anderen Spielversionen) und in `data` legen. Mehr dazu im [Handbuch](https://github.com/Wewoc/WoW-StatTracker/blob/main/docs/usermanual/README.de.md#wo-liegen-meine-daten).

## Haftungsausschluss

Diese Software wird **„wie besehen“ (as is)** bereitgestellt, ohne Gewährleistung jeglicher Art, weder ausdrücklich noch stillschweigend. **Die Nutzung erfolgt auf eigenes Risiko.** Der Autor haftet nicht für Schäden oder Verluste, die aus der Nutzung entstehen, darunter verlorene oder beschädigte Daten, Probleme mit deiner Spielinstallation oder deinem Account oder Folgen nach den Nutzungsbedingungen des Spiels, deren Einhaltung in deiner Verantwortung liegt.

StatTracker installiert und entfernt Dateien in deinem WoW-Ordner, ersetzt beim Selbst-Update seine eigenen Programmdateien und legt neben sich eine Datenbank an - sichere, was dir wichtig ist (zum Beispiel den Ordner `data`). Siehe Abschnitte 15 bis 17 der [LICENSE](https://github.com/Wewoc/WoW-StatTracker/blob/main/LICENSE) (Gewährleistungsausschluss, Haftungsbeschränkung). Addon und Programm sind mit Hilfe von KI entstanden.

## Lizenz

Copyright (C) 2026 Wewoc. GNU General Public License v3.0 oder neuer - siehe [LICENSE](https://github.com/Wewoc/WoW-StatTracker/blob/main/LICENSE). Dies ist ein Fan-Werkzeug; World of Warcraft ist eine Marke von Blizzard Entertainment, die mit diesem Projekt nicht verbunden ist.

Software von Dritten: Die Verlaufsseiten enthalten [plotly.js](https://github.com/plotly/plotly.js) 2.27.0, Copyright 2012-2023 Plotly, Inc., MIT-Lizenz. Sie ist nicht Teil dieses Repositorys: Der Build lädt sie einmal herunter und prüft sie gegen eine feste SHA-256-Summe, der Lizenzhinweis bleibt im Kopf der eingebetteten Datei. Die Seiten stellen keine Netzwerkanfragen.

CascLib von Ladislav Zezula (MIT-Lizenz, <https://github.com/ladislav-zezula/CascLib>) liest die Spieldateien für die Item-Bilder: Der Build holt ihren Quelltext bei einem festen Commit von GitHub und baut daraus `CascLib.dll`, die zum Programm gehört. Der Lizenztext steht in [THIRD_PARTY_LICENSES.md](https://github.com/Wewoc/WoW-StatTracker/blob/main/THIRD_PARTY_LICENSES.md) (im Ordner `info` des Releases).

Das Fenster ist mit [PyQt6](https://www.riverbankcomputing.com/software/pyqt/) (GPL v3) gebaut und zeigt die Seiten mit der Browser-Engine Qt WebEngine (Qt 6 unter der LGPL v3, auf Chromium aufbauend); beides gehört zum Release, darum ist das Programm größer als früher. Hinweise, Lizenztexte (`LICENSE-LGPL-3.0.txt`) und wo der Quelltext von Qt zu finden ist, stehen in [THIRD_PARTY_LICENSES.md](https://github.com/Wewoc/WoW-StatTracker/blob/main/THIRD_PARTY_LICENSES.md), die auch Python, PyInstaller und openpyxl nennt.
