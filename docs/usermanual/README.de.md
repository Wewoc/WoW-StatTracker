# StatTracker — Handbuch

[English](README.md) · [← Zur Übersicht](../../README.de.md)

StatTracker liest die **Spielstatistiken** deiner World-of-Warcraft-Charaktere über ein kleines Addon aus, speichert jeden Scan in einer lokalen Datenbank (mit Historie) und lässt dich deine **Charaktere vergleichen** - auf einer Seite im Programmfenster (oder im Browser geöffnet) oder in einer Excel-Datei. Alles bleibt auf deinem Rechner.

![Animierter Rundgang mit erfundenen Demo-Daten: die Tabelle zum Vergleich der Charaktere, die Gruppen, die Heatmaps der Spielzeit, die Karte mit Flugrouten und ein Verlaufsdiagramm.](../images/tour-de.gif)

- Windows-Programm mit eigenem Fenster: Die Statistik-Seite wird darin gezeigt, ein Browser muss nicht eingerichtet werden; deutsche und englische Oberfläche, sechs Farbschemata
- **Top 5**: fünf Kacheln oben auf der Seite, jede mit einem Wert, den du wählst (eine Statistik, zusammengefasst für alle Charaktere, eine Klasse, Rasse, Fraktion, einen Realm oder einen einzelnen Charakter)
- **Persönliche Ziele**: eine Liste unter den Top 5 mit dem, was von einem Ziel erreicht ist (eine Statistik, Spielzeit, ein Level oder dein Gold), in Prozent, und wann du es voraussichtlich schaffst
- Raten pro Spielstunde (Kills, Tode, Gold) je Charakter und insgesamt; lässt sich eine Zahl nicht berechnen, nennt die Seite den Grund
- **Zuletzt dazugekommen**: was jeder Charakter seit einem früheren Scan dazubekommen hat (getötete Kreaturen, Todesstöße, Tode, Gold, Level), mit dem Wert pro Spielstunde
- **Sitzungen**: je Charakter die Zahl der Spielsitzungen, ihre durchschnittliche und gesamte Dauer und die letzte mit ihrer Gold-Änderung (zeichnet das Addon ab 0.3.0 auf)
- **Wann ich spiele**: zwei Heatmaps deiner Spielzeit aus den Sitzungen, nach Wochentag und Uhrzeit und als Kalender mit einem Feld je Tag
- Gruppiert deine Charaktere nach Klasse, Rasse, Fraktion oder Realm
- **Spielzeit nach Klasse**: eine Heatmap der gesamten Spielzeit, Klasse gegen Rasse, Fraktion oder Realm
- Reiter **Charaktere**: Charaktere aus Seite, Verlaufsseiten und Excel-Datei weglassen (nach Klasse, Rasse, Fraktion, Realm, Level oder einzeln), ohne etwas zu verlieren, oder einen Charakter endgültig aus der Datenbank löschen (mit vorheriger Kopie)
- **Zonen und Sammeln** (Addon 0.5.0): die Zeit in jeder Zone, Instanz und auf Flugrouten sowie was du wo mit Kräuterkunde, Bergbau, Kürschnerei, Angeln und Entzaubern gesammelt hast - als Tabelle und als **Karte**, auf der die besuchten Zonen von Gelb (wenig) bis Rot (viel) eingefärbt sind
- **Bewegungskarte** (Addon 0.6.1): wo sich deine Charaktere bewegt haben, Zone für Zone auf der Minikarte des Spiels, mit dem Anteil der Zeit zu Fuß, auf dem Mount und in Reisegestalten
- **Flugrouten** (Addon 0.6.0): die Wege, die du mit den Flugmeistern geflogen bist, als Linien auf der Karte, je öfter geflogen, desto dicker; neben der Karte eine Liste mit Start und Ziel (Namen ab Addon 0.6.2), ein Klick zeigt nur diese Strecke
- Unter jedem Charakter steht auf der Seite, seit wann er erfasst wird, mit der Stufe von damals
- **Live-Fenster im Spiel** (das Addon allein, kein Programm nötig): die Statistiken des Charakters, den du spielst, mit der Änderung seit dem Einloggen, dem Session-Gold, der Spielzeit, Raten pro Stunde, deiner aktuellen Zone und dem Gesammelten; je ein Knopf für die **Details** aller Zonen und für die **Karte**; `/statlive` blendet es ein oder aus
- Eine Verlaufsseite für jeden Charakter mit mindestens zwei Scans: Statistiken auswählen und als Linien über deine Scans ansehen
- Arbeitet pro Spielversion; standardmäßig ist nur **Retail** aktiviert
- Reiter **Chat** (standardmäßig aus): in eigenen Worten nach deinen Statistiken fragen; es antwortet ein Modell auf deinem Rechner (Ollama oder Magnitude)
- Dein eigenes KI-Programm kann die Statistiken über **MCP** abfragen (standardmäßig aus)

![Die StatTracker-Statistikseite: oben fünf Top-5-Kacheln, darunter eine Tabelle, die fünf Charaktere vergleicht, der beste Wert jeder Zeile ist grün hervorgehoben.](../images/stats-de.png)

## Inhalt

- [Schnellstart (Release-Download)](#schnellstart-release-download)
- [Zonen, Sammeln und die Karte](#zonen-sammeln-und-die-karte)
- [Bewegungskarte](#bewegungskarte)
- [Das Fenster](#das-fenster)
- [Top 5](#top-5)
- [Persönliche Ziele](#persönliche-ziele)
- [Charaktere](#charaktere)
- [KI-Chat (lokales Modell)](#ki-chat-lokales-modell)
- [Live-Fenster im Spiel](#live-fenster-im-spiel)
- [Spielversionen](#spielversionen)
- [Deinstallieren](#deinstallieren)
- [Sprache](#sprache)
- [Updates](#updates)
- [Wo liegen meine Daten?](#wo-liegen-meine-daten)
- [Aus dem Quellcode starten](#aus-dem-quellcode-starten)

## Schnellstart (Release-Download)

1. `StatTracker.zip` aus dem neuesten Release laden und in **einen eigenen Ordner** entpacken, zum Beispiel `Dokumente\StatTracker`. Nicht nach `C:\Program Files`: Das Programm legt seine Daten neben sich ab und braucht Schreibrechte. Der Download ist etwa 160 MB groß, weil das Programm seine eigene Browser-Engine für die Seite mitbringt.
2. `StatTracker.exe` starten. Windows SmartScreen warnt eventuell, weil die Datei nicht signiert ist: *Weitere Informationen -> Trotzdem ausführen*.
3. **WoW-Ordner** wählen (der Ordner, der `_retail_` enthält), dazu den Account.
4. In der Gruppe *Addon* die Spielversion wählen und **Addon installieren / aktualisieren** anklicken. Das Addon gibt es auch bei [CurseForge](https://www.curseforge.com/wow/addons/stattracker), dort kommen seine Updates über einen Addon-Manager. Jede Addon-Version gibt es außerdem als ZIP mit Prüfsummen-Datei im Repository [StatTracker-Addon](https://github.com/Wewoc/StatTracker-Addon) (nur Releases, der Quelltext bleibt hier). Ist die Update-Prüfung an, nimmt der Knopf das neueste dieser Releases, wenn es neuer ist als das Addon, das zum Programm gehört, und als das installierte (die ZIP wird vor der Installation gegen ihre Prüfsumme geprüft); sonst, oder wenn etwas schiefgeht, installiert er das Addon, das zum Programm gehört, und das Protokoll sagt warum. Der Knopf überschreibt ein neueres installiertes Addon nie mit der älteren Kopie, die zum Programm gehört.
5. Im Spiel, einmal pro Charakter: `/statscan`. Der Scan dauert etwa 10 Sekunden (gestreckt, damit das Spiel nicht einfriert): Im Chat erscheinen „Stat-Sync gestartet“, dann „Stat-Sync fertig“ und „Spielzeit ... erfasst“. Darauf warten, dann `/reload` (oder ausloggen). Das Addon scannt auch automatisch 10 Sekunden nach dem Einloggen.
6. **Einlesen + öffnen**: Es liest die Daten jeder aktivierten Spielversion nacheinander ein und zeigt die Seiten im Reiter *Seite* des Fensters (die Spielversion oben wählen) - oder **Excel exportieren**.

Schritt 5/6 wiederholen, wenn du frische Zahlen willst. Eingelesene Scans bleiben in der Datenbank. Das Addon selbst behält die letzten fünf Scans je Charakter: Ein Scan geht nur verloren, wenn zwischen zwei Einlesungen mehr als fünf gemacht wurden (das Protokoll sagt, wenn Scans fehlen können) - lies die Daten nach jeder Spielsitzung ein, wenn dir der Verlauf wichtig ist. Jeder WoW-Account hat eine eigene Datei; wähle den Account im Programm (das Protokoll nennt die anderen Accounts mit Daten).

Das Addon speichert bei jedem Scan auch die Klasse (als sprachunabhängigen Namen) und die Rasse des Charakters. Scans eines älteren Addons haben diese Angaben nicht, sie werden nie nachgetragen: Solche Charaktere stehen im Gruppen-Block bei Klasse und Rasse unter „unbekannt“ - es wird nichts geraten. *Addon installieren / aktualisieren* ausführen und den Charakter erneut scannen, um sie zu bekommen.

Jeder Scan speichert außerdem die Spezialisierung, das durchschnittliche Itemlevel, die angelegte Ausrüstung (mit Verzauberung, Aufwertungsstufe und Sockeln) und die Rufliste; sie liegen in der Datenbank. Die Ausrüstung zeigt die Verlaufsseite des Charakters (unten), den Ruf der ausklappbare Block *Ruf* der Statistik-Seite; er listet jede Fraktion der angehakten Charaktere in der Reihenfolge des Spiels mit Stufe und einem Balken zur nächsten Stufe (Freundschaften, Ruhm und Paragon inklusive; kontoweiter Ruf steht einmal). Scans eines älteren Addons haben nichts davon und es wird nie nachgetragen: Solche Charaktere stehen unter dem Block als „ohne Rufdaten“ - mit dem aktualisierten Addon erneut scannen.

Die Statistik-Seite zeigt Rasse, Klasse und Level unter jedem Namen. Ihr ausklappbarer Block *Gruppen* fasst die angehakten Charaktere nach Klasse, Rasse, Fraktion oder Realm zusammen: Anzahl, Durchschnittslevel, Spielzeit und die Raten pro Stunde. Jede weitere Statistik mit Zahl lässt sich als Spalte hinzufügen (Summe, Durchschnitt oder Maximum). Eine Voreinstellung speichert Gruppierung, Kennzahlen und hinzugefügte Statistiken unter einem Namen; sie liegt in den Einstellungen des Programms (`data/config.json`), nicht in der Seite. Der Excel-Export hat keine Gruppen.

Der Block *Spielzeit nach Klasse* darunter zeigt die gesamte Spielzeit der angehakten Charaktere als Heatmap: die Klassen als Zeilen, Rasse, Fraktion oder Realm als Spalten, dazu die Summen. Je kräftiger das Gold, desto mehr Zeit; welche Charaktere hinter einem Feld stehen, zeigt der Mauszeiger. Eine Klasse oder Rasse, die der Scan nicht kennt, steht unter „unbekannt“.

![Der Gruppen-Block: Charaktere nach Fraktion gruppiert mit Anzahl, Durchschnittslevel, Spielzeit, Raten pro Stunde und zwei hinzugefügten Statistiken.](../images/groups-de.png)

![Der Block Zuletzt dazugekommen: je Charakter der Zuwachs seit einem früheren Scan und der Wert pro Spielstunde.](../images/recent-de.png)

![Der Block Sitzungen und die zwei Heatmaps: nach Wochentag und Uhrzeit und als Kalender.](../images/sessions-de.png)

Jeder Charakter mit mindestens zwei Scans bekommt außerdem eine **Verlaufsseite**, verlinkt im Block *Verläufe* der Statistik-Seite: bis zu zehn Statistiken auswählen und als Linien über deine Scans ansehen, absolut oder als Index (erster oder letzter Wert = 100). Ein Scan ohne Zahl hinterlässt eine Lücke, es wird nichts aufgefüllt. *Einlesen + öffnen* erzeugt die Seiten (für Charaktere mit neuem Scan oder neuen Item-Bildern) und braucht kein Internet; die Links funktionieren, solange der Ordner `history` neben der Statistik-Seite liegt.

Zwei weitere Linien stehen dort zur Wahl: das ausgerüstete und das gesamte Itemlevel (Gegenstandsstufe) jedes Scans (das gesamte nimmt für jeden Slot das beste Teil, das der Charakter bei sich hat; es liegt höher, wenn in den Taschen ein besseres Teil wartet). Eine dritte Gruppe stammt aus den Spielsitzungen, die das Addon aufzeichnet (Addon 0.3.0 und neuer): der **Kontostand** (Gold) zu Beginn und am Ende jeder Sitzung sowie das Gold, das je Sitzung eingenommen und ausgegeben wurde (brutto: jede Änderung des Charakter-Golds zählt, auch Gold, das zur Bank oder von ihr bewegt wird). Eine Sitzung, die das Addon nicht gezählt hat, hat dort keinen Punkt, und die Kontostand-Linie verbindet nur gemessene Punkte: zwischen zwei Sitzungen kann sich der Stand geändert haben. Über dem Diagramm zeigt der ausklappbare Bereich *Charakter* die Ausrüstung eines Scans, angeordnet wie der Charakterbildschirm des Spiels: je Slot das Teil mit Itemlevel, Aufwertungsspur, Verzauberung, Werten und einem Hinweis auf einen leeren Edelsteinsockel, dazu die Summe der Zweitwerte (die Werte eingesetzter Edelsteine stehen nicht in den gespeicherten Daten und sind nicht enthalten). Jeder Scan lässt sich wählen und mit dem vorigen vergleichen; geänderte Slots sind markiert. Hemd und Wappenrock fehlen.

![Die Verlaufsseite eines Charakters: vier Statistiken als Index über zwölf Scans, links die Liste aller Statistiken.](../images/history-de.png)

![Der Kontostand eines Charakters über die Spielsitzungen auf der Verlaufsseite.](../images/balance-de.png)

![Der Bereich Charakter der Verlaufsseite: sechzehn Ausrüstungsslots mit Item-Bild, Name, Itemlevel, Aufwertungsspur, Verzauberung und Werten; seit dem vorigen Scan geänderte Slots haben einen goldenen Rand.](../images/character-de.png)

Die Slots zeigen die Item-Bilder des Spiels, wenn StatTracker sie hat. Beim Einlesen der Daten sucht es die Bilder der Gegenstände, die deine Charaktere getragen haben, in den Spieldateien deiner WoW-Installation (nur lesend, das Spiel darf laufen), legt jedes als kleine PNG-Datei in `data/icons` ab und bettet sie in die Verlaufsseiten ein; wo ein Bild fehlt, bleibt das Symbol des Slots. Gelesen werden nur die Bilder, die noch fehlen: Das erste Einlesen dauert einige Sekunden länger, spätere kaum; das Programm stellt dafür keine Netzwerkanfrage. Die Option *Item-Icons beim Einlesen aus den Spieldateien lesen* im Reiter *Einstellungen* ist standardmäßig an; ausgeschaltet bleiben früher gelesene Bilder sichtbar. Die Bilder gehören Blizzard Entertainment: Sie entstehen auf deinem Rechner aus deiner eigenen Installation, sind nicht Teil von StatTracker, das Bild oben zeigt einige davon (© Blizzard Entertainment), und eine Verlaufsseite, die du weitergibst, enthält die Bilder, die sie zeigt.

## Zonen, Sammeln und die Karte

Das Addon hält fest, in welcher Zone du bist und was du beim Sammeln aus dem Beutefenster nimmst: Kräuter, Erz, Leder, Fisch und entzauberte Materialien (Holz wird nicht gezählt; Truhen und die normale Beute von Kreaturen zählen nicht). Die Statistik-Seite zeigt das für die angehakten Charaktere in zwei Blöcken. **Zonen** ist eine Tabelle je Zone: Zeit, die AFK-Zeit darin und die Zahl der Gegenstände je Art, die Gegenstände selbst einen Klick weiter. **Karte** zeigt die Kontinente in Grau, die besuchten Zonen nach Zeit oder nach einer Sammelart eingefärbt; den Wert nennt der Mauszeiger. *Flüge* und *Zeit + Flüge* zeichnen deine Flugrouten als Linien, je öfter geflogen, desto dicker; die Auswahl erscheint, sobald es Flüge gibt. Daneben nennt dann eine Liste jede Strecke (Start → Ziel, Namen ab Addon 0.6.2) mit der Zahl der Flüge; ein Klick zeigt nur diese Linie. Hauptstädte haben keinen eigenen Umriss und erscheinen als Punkt. In der Zeit steckt auch Questen und Herumstehen, eine Menge je Stunde ist also keine reine Farmrate.

Gibt es Sitzungen, die das aufgezeichnet haben (Erfahrung je Sitzung ab Addon 0.6.4), hat **Zonen** drei Ansichten: **Sammeln** (wie oben), **Leveln** (Zeit, Levelbereich, XP je Stunde, Level-Prozent je Stunde, Quests) und **Ertrag** (Gold und Kills je Stunde, Tode). Eine Rate zählt nur die Zeit, in der der Wert gezählt wurde, ohne AFK-Zeit, und erst ab 10 Minuten; sonst steht ein Strich. Ab Addon 0.6.5 zählt Gold je Zone, was hereinkam, während kein Händler-, Post-, Auktionshaus-, Handels- oder Bankfenster offen war; von Addon 0.6.4 aufgezeichnete Daten enthalten noch alles Eingenommene. Die **Karte** kann die Zonen außerdem nach Level-Prozent, Gold und Kills je Stunde färben. Bankcharaktere (siehe *Charaktere*) fehlen in Leveln, Ertrag und diesen Raten.

![Der Block Karte: zwei Kontinente in Grau, die besuchten Zonen nach der dort verbrachten Zeit von Gelb bis Rot eingefärbt, Flugrouten als blaue Linien. Erfundene Demo-Daten.](../images/map-de.png)

![Der Block Zonen: je Zone die Zeit, die AFK-Zeit und die Zahl der Kräuter, Erze, Leder und Fische. Erfundene Demo-Daten.](../images/zones-de.png)

Die Karte entsteht aus deiner eigenen WoW-Installation: Beim Einlesen setzt StatTracker die Bilder der Kontinente und die Umrisse deiner Zonen aus den Spieldateien zusammen (nur lesend, ohne Netz) und legt sie in `data/maps` ab. Das hängt an der Option *Item-Icons beim Einlesen aus den Spieldateien lesen*; ist sie aus und wurde vorher nichts gelesen, erscheinen die Zonen als Punkte auf leerem Grund. Die Kartenbilder gehören Blizzard Entertainment (© Blizzard Entertainment). Zeit und Gesammeltes werden seit Addon 0.4.0 erfasst, die Orte auf der Karte seit 0.5.0, Flugrouten seit 0.6.0. Frühere Flüge lassen sich nicht nachtragen, und ein Flug, den `/reload` oder Ausloggen abbricht oder der auf einen anderen Kontinent führt, wird nicht als Route aufgezeichnet.

## Bewegungskarte

Ab Addon 0.6.1 merkt sich das Addon einmal je Sekunde, wo du bist, während du dich bewegst, und wie: zu Fuß, schwimmend, auf dem Mount, fliegend oder in einer Druidengestalt. Gezählt werden die Sekunden je Stelle der Zone, nicht die Reihenfolge, es ist also eine Heatmap und keine Route. Stehen, Flugrouten, Instanzen, Fahrzeuge und die Zeit als Geist zählen nicht als Bewegung. Mit `/statmoves off` (oder dem Kontrollkästchen in den Optionen des Spiels) schaltest du es aus; `/statmoves reset` löscht das Aufgezeichnete.

Ab Addon 0.6.5 merkt sich das Addon außerdem je Stelle, wie lange du dort warst (auch im Stehen, nicht während AFK), wie viel davon im Kampf, Tode, Erfahrung und eingenommenes Gold. Gold, das du bei offenem Händler, Briefkasten, Auktionshaus, Handel oder Bank bekommst, wird keiner Stelle zugeordnet. Derselbe Schalter und dasselbe Zurücksetzen gelten dafür. Auf einer Zonenseite der Bewegungskarte zeigt **Färben nach** Bewegung, Aufenthalt, Kampf, Erfahrung, verdientes Gold oder Tode (nur, wozu es Daten gibt), und der Mauszeiger auf einer Stelle nennt ihre Werte; hat ein Feld von 10 × 10 Stellen mindestens 5 Minuten Aufenthalt, auch XP und Gold je Stunde in diesem Umfeld, ohne Bankcharaktere. Das Fenster des Addons zeigt diese Werte nicht an.

Ab Addon 0.6.3 zeigt eine Zonenseite außerdem deinen gesamten **Aufenthalt** in der Zone seit Beginn der Bewegungsaufzeichnung und wie viel davon du in Bewegung, im Kampf, tot, erholt, in einer Gruppe oder AFK warst. Diese Zeilen überschneiden sich und lassen sich nicht addieren. Auf dem Kontinent zählt die Zeit der Flüge zu **Mounts and more** (Flüge ab dann).

Im Programm hat der Block **Karte** den Link *Bewegungskarte öffnen*. Dort wählst du den Kontinent und klickst eine Zone an; die Zone erscheint als Minikarte des Spiels (Kalimdor und Östliche Königreiche, sonst als gemalte Karte), mit Zoom per Mausrad. Neben der Karte stehen die Bewegungszeit und der Anteil jeder Fortbewegungsart; Mounts und Reisegestalten sind als **Mounts and more** zusammengefasst, und ein Klick auf eine Zeile zeigt nur diese Art. Im Spiel bietet das Kartenfenster des Addons für den gespielten Charakter **Bewegung** an, und ein Klick auf eine Zone zeigt sie groß.

Die Seiten liegen im Ordner `stats_map` neben der Statistik-Seite (`stats_<Version>_map` bei den anderen Spielversionen) und funktionieren nur zusammen mit ihr. Eine Seite enthält ihre Bilder und kann einige MB groß sein. Schnelle Bewegung auf kleinen Karten, etwa Fliegen in einer Stadt, erscheint als einzelne Punkte statt als geschlossene Spur. Die Karten gehören Blizzard Entertainment (© Blizzard Entertainment).

## Das Fenster

Das Fenster hat diese Reiter. **Einstellungen** enthält Spielordner, Spielversion und Account, die Optionen (Spielversionen, Update-Prüfung, Item-Bilder, das *Design*), die Knöpfe und das Protokoll. **Seite** zeigt die Statistik-Seite im Fenster; *Neu laden* liest die Datei erneut, und *Im Browser öffnen* öffnet eine **Momentaufnahme** dessen, was das Fenster jetzt zeigt - die angehakten Charaktere, Filter, Sortierung, Gruppierung und hinzugefügte Statistiken - als Datei `stats_snapshot.html` neben der Statistik-Seite (sie wird bei jedem Klick neu geschrieben). Im Browser sind die Bedienelemente der Momentaufnahme gesperrt, weil eine Seite dort keine Verbindung zum Programm hat: Sie ist ein Stand, keine mitlaufende Kopie. **Top 5** stellt die Kacheln ein und **Ziele** deine persönlichen Ziele (beides unten). **Charaktere** lässt Charaktere weg oder löscht sie (unten).

![Das Programmfenster, Reiter Einstellungen: Spielordner und Account, die Optionen, die Gruppe Addon (Spielversion, installieren, deinstallieren), die Aktionen und das Protokoll.](../images/app-de.png)

Das *Design* bietet sechs Farbschemata; das Fenster und die Statistik-Seite folgen ihm, die Änderung gilt nach einem Neustart. Eine im Browser geöffnete Seite zeigt die ursprünglichen Farben.

## Top 5

Bis zu fünf Kacheln stehen ganz oben auf der Statistik-Seite. Jede zeigt einen Wert aus dem neuesten Scan deiner Charaktere: eine Statistik deiner Wahl, zusammengefasst als **Summe**, **Durchschnitt** oder **Maximum** über alle Charaktere, über eine Klasse, Rasse, Fraktion oder einen Realm oder für einen einzelnen Charakter. Die Kachel nennt die Statistik, die Funktion und für wen der Wert gilt, und sagt, aus wie vielen Charakteren er besteht, wenn einige keine Zahl hatten ("10 von 23 Charakteren"); wo es keine Zahl gibt, steht das da, nichts wird erfunden. Gold steht in Gold, Spielzeit in Stunden. Die Kacheln folgen nicht den angehakten Charakteren.

Eingestellt werden sie im Reiter **Top 5**: Einen Teil des Namens einer Statistik tippen und aus der Liste wählen, die sich unter dem Feld öffnet, Funktion und Bereich wählen (ein Klick ins letzte Feld öffnet dessen Liste), dann *Speichern und Seite neu schreiben*. Jede Spielversion hat ihre eigenen Kacheln: Die Version über den Zeilen wählen, ihre Seite wird sofort neu geschrieben. Eine Zeile ohne Statistik bleibt leer.

![Der Reiter Top 5: fünf Zeilen mit Statistik, Funktion, Bereich und Auswahl und der Knopf zum Speichern und Neuschreiben der Seite.](../images/top5-de.png)

## Persönliche Ziele

Im Reiter **Ziele** legst du ein Ziel an: die Art (eine Statistik, Spielzeit, Level oder dein Gold), für einen Charakter, alle zusammen oder alle einer Fraktion (die Kriegsmeutenbank zählt nur bei allen zusammen), die Zielzahl (Gold in Gold, Spielzeit in Stunden) und wie viele Tage die Prognose zurückschaut (Standard 30). *Ziel hinzufügen* speichert es und schreibt die Seite der Spielversion neu; ein Ziel markieren und *Markiertes Ziel entfernen* nimmt es wieder heraus. Die Zahl der Ziele ist nicht begrenzt, und jede Spielversion hat ihre eigenen.

Die Seite listet sie unter den Top 5: was vom Ziel erreicht ist, auch in Prozent, was im Zeitraum dazukam und wie viele Tage oder Wochen bei diesem Tempo etwa noch fehlen. Das Tempo zählt je Kalendertag, eine Spielpause verlängert die Schätzung also. Ohne Zuwachs oder mit weniger als einem Tag Verlauf sagt die Seite das, statt zu raten. Ein Level-Ziel für alle Charaktere meint den höchsten.

- **Gold** ist der Kontostand am Ende der neuesten Sitzung jedes Charakters, bei allen zusammen plus die Kriegsmeutenbank (Retail, ab Addon 0.6.6). Ein Charakter ohne aufgezeichnete Sitzungen zählt nicht mit. Eine geleerte Kriegsmeutenbank wird vermerkt, wenn die Sitzung, in der du sie leerst, vorher einen Betrag gelesen hat und mindestens eine Minute dauert; sonst zählt der letzte Betrag weiter.
- **Level-Ziele in WoW Forever** (bis Level 60) werden in Erfahrung gerechnet, weil ein Level am Ende ein Vielfaches eines Levels am Anfang kostet. Die Tabelle der Erfahrung je Level ist Teil des Programms und muss nach einem Spiel-Patch eventuell angepasst werden. In Retail zählt jedes Level gleich.


## Charaktere

Der Reiter **Charaktere** hat für jede aktivierte Spielversion einen Block (die Version wählst du oben); eine Version ohne Daten zeigt stattdessen einen Hinweis.

**Ignorieren** hält Charaktere aus den Ausgaben heraus und verliert nichts: Datenbank und Addon behalten jeden Scan, und die Regeln gelten bei jedem Erzeugen der Seite, der Verlaufsseiten oder der Excel-Datei neu. Im Formular wählst du eine *Art* (Klasse, Rasse, Fraktion, Realm, einen Charakter oder *Level unter* einer Zahl), den *Wert* aus der Liste und für welche Ausgaben es gilt (*Seite*, das schließt die Verlaufsseiten ein, und/oder *Excel*), dann *Zur Liste hinzufügen*. Die Liste zeigt jede Regel mit ihren Zielen und wie viele Charaktere sie trifft; "unbekannt" ist auch ein Wert (Charaktere, die vor der Aufnahme von Klasse und Rasse gescannt wurden). Mehrere Regeln gelten zusammen: Ein Charakter fehlt, sobald eine davon ihn trifft. Beim Level zählt der neueste Scan, ein Charakter, der die Grenze erreicht, erscheint also mit seiner ganzen Geschichte. Änderungen sind ein Entwurf ("Geändert, noch nicht angewendet"), bis du *Anwenden* drückst: Das speichert die Liste in den Einstellungen und schreibt die Seite und die Verlaufsseiten dieser Spielversion neu (die Verlaufsseite eines ausgeblendeten Charakters wird gelöscht und entsteht wieder, wenn die Regel entfällt). Die Seiten der anderen Spielversionen folgen beim nächsten Einlesen, die Excel-Datei beim nächsten Export. Jede Spielversion hat ihre eigene Liste.

**Löschen** entfernt einen Charakter endgültig aus der Datenbank einer Spielversion, zum Beispiel einen, den du im Spiel gelöscht hast. Den Charakter wählen, in die Löschliste aufnehmen und *Anwenden* drücken: Eine Rückfrage nennt die Charaktere, bei *Nein* passiert nichts. Bei *Ja* kopiert StatTracker zuerst die Datenbank nach `data/backups/delete/`, löscht dann alle Scans, die Ausrüstung und den Ruf dieser Charaktere in einem Schritt (ganz oder gar nicht) und schreibt die Seiten neu. Die gelöschten Charaktere kommen auf eine **Blacklist**, die unter der Liste steht: Das Addon behält einen Charakter in seiner Datei, auch wenn du ihn im Spiel löschst, ohne Blacklist würde ihn das nächste Einlesen zurückholen. Nimmst du einen Eintrag von der Blacklist (ankreuzen, *Markierte von der Blacklist entfernen*), liest das nächste Einlesen diesen Charakter wieder ein, soweit die Datei ihn noch enthält; der Eintrag eines Charakters, den du im Spiel gelöscht hast, darf einfach stehen bleiben. Um ein Löschen nachträglich rückgängig zu machen, spiele die Kopie zurück, wie unter "Wo liegen meine Daten?" beschrieben.

**Bankcharaktere** markiert Charaktere, die nur Gold und Waren halten. Einen wählen und *Als Bankcharakter merken* drücken; die Liste wird sofort gespeichert und die Seite neu geschrieben. Ein Bankcharakter bleibt auf der Seite; nur wo Zonen verglichen werden (Leveln, Ertrag, die Raten auf den Karten), zählt er nicht mit.

## KI-Chat (lokales Modell)

Der Reiter **Chat** beantwortet Fragen zu deinen gespeicherten Statistiken, zum Beispiel „Welcher meiner Charaktere ist am häufigsten gestorben?“ oder „Was hat sich bei Mirella seit dem 1. Dezember 2026 getan?“. Er ist aus, bis du ihn einschaltest.

1. [Ollama](https://ollama.com) oder Magnitude installieren und ein Modell laden, das Werkzeuge benutzen kann. StatTracker bringt kein Modell mit.
2. Bei Magnitude das Modell zuerst dort laden.
3. Im Reiter *Chat* den Chat einschalten, Modell und Spielversion wählen (Retail, WoW Forever oder beide) und fragen.

Das Modell liest über wenige feste Abfragen und kann nichts ändern. Charaktere, die der Reiter *Charaktere* von der Seite fernhält, sieht es auch nicht. Unter jeder Antwort steht, welche Abfragen das Modell benutzt hat. Jede Frage gilt für sich, vom Chat wird nichts gespeichert.

**Bekanntes Problem: Gib beim Datum das Jahr an.** Kleine Modelle setzen bei einem Datum wie „seit dem 1. Dezember“ oft ein falsches Jahr ein und antworten dann über den falschen Zeitraum. Schreib „seit dem 1. Dezember 2026“ und prüfe Antworten, die dir wichtig sind.

Wie gut die Antworten sind, hängt vom Modell ab. Große Modelle (zum Beispiel Qwen4 35B, das einen starken Rechner braucht) schneiden weit besser ab als kleine; ein kleines Modell greift auch einmal zur falschen Statistik oder gibt auf. Je nach Modell und Rechner dauert eine Antwort Sekunden bis mehrere Minuten.

Der Chat spricht nur mit dem Modell-Server auf deinem Rechner und lehnt die Cloud-Modelle von Ollama ab.

### Andere KI-Programme (MCP)

KI-Programme, die einen lokalen MCP-Server starten können, dürfen StatTracker nach deinen Statistiken fragen, mit denselben festen, nur lesenden Abfragen wie der Chat.

1. Im Reiter *Chat* den Haken bei **Andere Programme dürfen die Statistiken abfragen (MCP)** setzen. Vorher ist der Zugriff aus.
2. Auf **Eintrag kopieren** klicken und den Eintrag bei den MCP-Servern deines KI-Programms einfügen.
3. Dort deine Fragen stellen. Das KI-Programm startet StatTracker selbst; es öffnet sich kein Fenster und kein Netzwerk-Port wird benutzt.

Charaktere, die der Reiter *Charaktere* von der Seite fernhält, sind auch hier unsichtbar, und das Entfernen des Hakens wirkt sofort. Der Eintrag enthält den Pfad des Programms: Verschiebst du den StatTracker-Ordner, kopiere ihn neu. Beende das KI-Programm, bevor du StatTracker aktualisierst.

**Deine Daten:** Nutzt das KI-Programm ein Cloud-Modell, geht alles, was es abfragt, auch Charakternamen und Spielzeiten, an dessen Anbieter. Darauf hat StatTracker keinen Einfluss.

## Live-Fenster im Spiel

Das Addon allein, ohne das Programm, zeigt ein kleines **Live-Fenster** für den Charakter, den du gerade spielst. Das Addon installieren (Schritt 4 des Schnellstarts), mehr ist nicht nötig. `/statlive` blendet das Fenster ein oder aus (es lässt sich als Makro auf eine Taste legen), `/statlive text` schreibt die Werte in den Chat, `/statlive watch` verfolgt jede Änderung, und `/statlive lock` hält das Fenster fest, damit man es nicht aus Versehen verschiebt (`/statlive unlock` gibt es frei). Das Schloss neben dem Schließen-Knopf tut dasselbe.

![Illustration des Live-Fensters: seit wann der Charakter erfasst wird, fünf Statistiken mit der Änderung seit dem Einloggen, Session-Gold, Spielzeit, Raten pro Stunde, Erfahrung pro Stunde, die aktuelle Zone, das Gesammelte und die Knöpfe Details und Karte. Erfundene Demo-Werte; die Illustration ist aus den Texten des Addons gezeichnet, kein Screenshot des Spiels, und im Spiel sieht es anders aus.](../images/live-de.png)

Es zeigt fünf Statistiken (Kreaturen getötet, Todesstöße, Tode, Quests abgeschlossen, Erhaltenes Gold) mit der Änderung seit dem Einloggen, das Session-Gold, die Spielzeit und, nach zwei Minuten Spielzeit, die Raten pro Stunde für Gold und Kills. Unterhalb des Maximallevels zeigt es außerdem die **Erfahrung**: XP pro Stunde, Level-Prozent pro Stunde (100 % sind ein ganzes Level) und die Zeit bis zum nächsten Level bei diesem Tempo; gerechnet wird über die ganze Sitzung, AFK-Zeit eingeschlossen, und am Maximallevel oder bei abgeschaltetem XP-Gewinn fehlen die Zeilen. Ein Wert, den das Spiel liefert, steht weiß; liefert es keinen, steht der Wert deines letzten Scans gedimmt und mit „(Scan)“ da; gibt es auch den nicht, steht in der Zeile „kein Wert“ - nie 0. Der Tooltip einer Statistik-Zeile nennt den Wert des letzten Scans und wie alt er ist; der Tooltip der Zeile Session-Gold nennt, wie viel du in der Sitzung eingenommen und ausgegeben hast. Die Spielzeit wird zwischen den Antworten des Spiels geschätzt und mit „(geschaetzt)“ gekennzeichnet. Das Fenster lässt sich verschieben, die Breite ändert man an der Ecke unten rechts, und es merkt sich Position, Breite und ob es offen war, auch nach `/reload` und einem neuen Einloggen. Solange es geschlossen ist, werden nur dein Geld und deine Erfahrung bemerkt, wenn sie sich ändern (um Einnahmen, Ausgaben und gewonnene XP zu zählen); sonst wird nichts gelesen. Wenige Sekunden nach dem Einloggen fragt das Addon das Spiel einmal nach der Spielzeit; das Spiel antwortet mit zwei eigenen Zeilen im Chat, wie bei `/played`.

Zwei Zeilen zeigen deine **aktuelle Zone** mit deiner Zeit dort in dieser Sitzung und das in dieser Sitzung **Gesammelte**; ihre Tooltips nennen die AFK-Zeit und die Gegenstände. In der ersten Zeile steht, seit wann der Charakter erfasst wird. Der Knopf **Details** öffnet eine Liste aller Zonen mit Zeit, AFK-Zeit und Gesammeltem, für diese Sitzung oder alles Gezählte (ein Knopf wechselt zwischen beiden). Der Knopf **Karte** öffnet die Kontinente in Grau, deine Zonen leuchten von Gelb (wenig) bis Rot (viel): Kontinent aus der Liste wählen (die mit deiner Zeit tragen ein `*`), diese Sitzung oder alles, aus einer zweiten Liste was gezeigt wird (Zeit, Flüge, Zeit mit Flügen, Bewegung oder eine Sammelart), dunkle oder helle Darstellung. Flugrouten sind hellblaue Linien, je öfter geflogen, desto dicker. Beides braucht das Programm nicht. Das Addon behält die letzten 1000 Sitzungen und zählt die Zonen und Flüge älterer in eine dauerhafte Summe, *Gesamt* schrumpft also nicht.

![Illustration des Detailfensters: eine Summe und je Zone eine Zeile mit Zeit, AFK-Zeit und der Zahl der Kräuter, Erze, Leder und Fische. Erfundene Demo-Werte, kein Screenshot des Spiels.](../images/details-de.png)

![Illustration des Kartenfensters in der dunklen Darstellung: ein grauer Kontinent, die besuchten Zonen leuchten von Orange bis Rot, die Flugrouten sind hellblaue Linien. Erfundene Demo-Werte, kein Screenshot des Spiels; im Spiel sieht das Leuchten anders aus. Karte © Blizzard Entertainment.](../images/addonmap-de.png)

Die Seite *StatTracker* unter *Optionen -> Addons* im Spiel erklärt die Befehle, hat Kontrollkästchen für das Fenster (die Position sperren, die Zahlen grün oder rot gegen den eigenen Durchschnitt einfärben, wählen, welche Zeilen es zeigt), gibt den Link zur Projektseite in einem Feld zum Kopieren an und sagt, wofür das Programm gut ist. Das Fenster speichert seine Einstellungen in einer zweiten Variable des Addons, `StatTrackerUI`; das Programm ignoriert sie, die Scan-Daten (`StatTrackerDB`) bleiben unangetastet. Außerdem hält das Addon jede Spielsitzung fest (Start, Ende, die Zeit mit gesetztem AFK-Flag, das Gold am Anfang und am Ende mit dem, was hereinkam und hinausging, die fünf Live-Statistiken am Anfang und am Ende und die gewonnenen XP und Level; dazu für jede Zone der Sitzung XP, Level-Fortschritt, eingenommenes und ausgegebenes Gold, getötete Kreaturen, Todesstöße, Tode, abgegebene Quests und dein Level dort), und zwar beim Ausloggen oder Neuladen in einer dritten Variable, `StatTrackerSessions`; das Programm liest sie beim nächsten Einlesen und zeigt sie auf der Statistik-Seite und den Verlaufsseiten (die Erfahrung und die Werte je Zone zeigen das Programm und die Addon-Fenster noch nicht; Kills direkt nach einem Zonenwechsel können in der neuen Zone landen).

## Spielversionen

In den Auswahlen erscheinen nur Spielversionen, die du aktiviert hast. Standard ist nur **Retail**. Im Reiter *Einstellungen* lässt sich **WoW Forever** aktivieren; noch nicht getestete Spielversionen stehen dort ausgegraut und lassen sich nicht aktivieren. Jede Spielversion hat eigene Datenbank und Seite (`wow_stats.db` / `stats.html` für Retail, `wow_stats_<Version>.db` / `stats_<Version>.html` für die anderen).

| Spielversion | Stand |
|---|---|
| Retail (`_retail_`) | getestet, funktioniert |
| WoW Forever (`_forever_`) | getestet, funktioniert |
| BC Anniversary (`_anniversary_`) | getestet, **funktioniert nicht**: Diese Spielversion stellt keine Statistiken bereit, es gibt also nichts auszulesen |
| alle anderen | ungetestet |

Meldet WoW das Addon als veraltet: im Spiel `/dump (select(4, GetBuildInfo()))` ausführen und die Zahl in `StatTracker.toc` (`## Interface:`) eintragen. Beim Installieren setzt das Programm sie aus `.build.info` selbst.

## Deinstallieren

- **Addon:** *Addon deinstallieren* entfernt `Interface\AddOns\StatTracker` der gewählten Spielversion. Vorher wird gefragt, ob auch die vom Addon in WoW gespeicherten Daten (`StatTracker.lua` in `SavedVariables`) gelöscht werden sollen - Standard ist behalten. Deine lokale Datenbank und die Seiten löscht dieser Button nie.
- **Programm:** schließen und den Ordner löschen.

## Sprache

Die Fenstersprache stellst du oben rechts im Reiter *Einstellungen* im Dropdown ein (Deutsch / English); sie wird gemerkt. Beim ersten Start gilt deine Windows-Sprache. Die erzeugte Statistik-Seite und die Excel-Datei nutzen dieselbe Sprache.

Die **Namen der Statistiken** kommen vom WoW-Client und erscheinen in dessen Sprache - StatTracker übersetzt sie nicht.

## Updates

Beim Start (abschaltbar im Reiter *Einstellungen*) fragt StatTracker bei GitHub, ob es ein neueres Release des Programms und ein neueres Release des Addons gibt. Gibt es ein neueres Programm, lädt *Jetzt aktualisieren* die `StatTracker.zip`, prüft sie gegen `StatTracker.zip.sha256` (ohne Prüfsumme kein Update), ersetzt **nur die Programmdateien** und startet neu. Dein Ordner `data` wird nie angefasst. Die vorherige Version bleibt in `_update_backup` und wird automatisch zurückgespielt, wenn die neue nicht startet. Ein neueres Addon zeigt die Statuszeile ("neu: ...") und installiert *Addon installieren / aktualisieren*: Ist die Update-Prüfung an, fragt der Knopf noch einmal bei GitHub nach und lädt die `StatTracker-addon.zip` aus dem Repository [StatTracker-Addon](https://github.com/Wewoc/StatTracker-Addon) nur, wenn dieses Release neuer ist als das Addon, das zum Programm gehört, und als das installierte. Die ZIP wird gegen `StatTracker-addon.zip.sha256` geprüft (ohne Prüfsumme kein Addon), und jede Datei darin wird geprüft, bevor etwas entpackt wird. Scheitert etwas oder ist die Update-Prüfung aus, wird das Addon installiert, das zum Programm gehört, und das Protokoll sagt warum. Die einzigen Anfragen, die deinen Rechner verlassen, sind diese Prüfungen und die Downloads, die auf deinen Klick folgen; sie senden keine persönlichen Daten. (Der Reiter *Chat* spricht, wenn du ihn einschaltest, mit dem Modell-Server auf deinem eigenen Rechner.)

## Wo liegen meine Daten?

Neben dem Programm im Ordner `data`: `config.json` (die Einstellungen, auch die Listen des Reiters *Charaktere*), `wow_stats*.db`, `stats*.html`, der Ordner `history` (`history_<Version>` bei den anderen Spielversionen; er lässt sich aus der Datenbank neu erzeugen), der Ordner `icons` (die aus dem Spiel gelesenen Item-Bilder, `icons_<Version>` bei den anderen Spielversionen; fehlende werden neu gelesen), der Ordner `maps` (die aus dem Spiel gelesenen Kontinentbilder, Zonenumrisse und Minikarten-Kacheln; fehlende werden neu gelesen), die Ordner `stats_map` (die Seiten der Bewegungskarte), der Ordner `webview` (was die Browser-Engine des Fensters ablegt; nichts, was du brauchst), `stattracker.xlsx` und der Ordner `backups`. Sichere diesen Ordner, wenn dir die Historie wichtig ist.

Bevor ein Einlesen in eine vorhandene Datenbank schreibt, kopiert StatTracker sie nach `data/backups/`:

- `daily/` enthält eine Kopie pro Tag für die letzten 7 Tage; ältere werden automatisch gelöscht.
- `migration/` enthält eine Kopie vor jedem Datenbank-Upgrade (der Dateiname nennt die Version, zu der es führt). Diese werden nie automatisch gelöscht; lösche sie von Hand, wenn du sie nicht mehr brauchst.
- `delete/` enthält eine Kopie, bevor Charaktere im Reiter *Charaktere* aus der Datenbank gelöscht werden. Auch diese werden nie automatisch gelöscht.
- `merge/` enthält eine Kopie, bevor die Scans eines Charakters, den das Spiel unter zwei Schlüsseln gespeichert hat (WoW Forever: mit und ohne Realm-Namen), unter einem zusammengeführt werden. Auch diese werden nie automatisch gelöscht.

So stellst du eine Kopie wieder her: StatTracker schließen, eine `.bak`-Datei aus dem Ordner kopieren, in `wow_stats.db` umbenennen (`wow_stats_<Version>.db` bei den anderen Spielversionen) und in `data` legen. Die Kopien liegen auf derselben Platte wie die Datenbank: sie schützen vor einem fehlerhaften Einlesen oder Upgrade, nicht vor einer defekten Platte - sichere `data` zusätzlich an anderer Stelle. Lässt sich eine Kopie nicht schreiben, bricht das Einlesen ab und ändert nichts. Vor jeder Kopie bekommt die Datenbank eine schnelle Integritätsprüfung; fällt sie durch, bricht das Einlesen ebenfalls ab, damit eine beschädigte Datenbank nicht über deine guten Kopien kopiert wird - spiele dann eine Kopie zurück, wie oben beschrieben.

## Aus dem Quellcode starten

Python 3.10+ (das Fenster nutzt PyQt6, das die Zeile unten installiert):

```bash
pip install -r requirements.txt
python src/start.py
```

Ohne `src/CascLib.dll` läuft das Programm, liest aber keine Item-Bilder; wie man sie baut, steht in [docs/DEVELOPMENT.md](../DEVELOPMENT.md), dort steht auch mehr.
