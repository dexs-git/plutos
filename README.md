# Plutos – Das Haushaltsbuch

<p align="center">
  <img src="docs/screenshots/13-uebersicht-dunkel.png" alt="Plutos – Übersichtsseite (dunkles Design)" width="720">
</p>

Plutos ist ein Haushaltsbuch für den Desktop, benannt nach dem griechischen
Gott des Reichtums. Es führt Buchungen wie ein echtes Kontobuch – mit
wiederkehrenden Einträgen, die wirklich wiederkehren, deutscher
Abgeltungsteuer samt Vorabpauschale und einer Finanzplanung, die deinen
tatsächlichen Kontostand kennt.

Plutos ist aus einem einfachen Kalender-Skript für Linux Mint gewachsen und
wurde Stück für Stück ausgebaut – jede Funktion entstand, weil sie im echten
Gebrauch fehlte. Es gibt **zwei unabhängige Oberflächen**, die sich dieselbe
Datenbank-Logik teilen:

| Ordner | Oberfläche | Plattformen |
|---|---|---|
| [`gtk/`](gtk/) | GTK3 | Linux (nativ für Linux Mint/Cinnamon) |
| [`qt/`](qt/) | Qt / PySide6 | macOS, Windows, Linux |

## Funktionen

- **Buchungen** in Monats-, Wochen- und Jahresansicht; Doppelklick auf einen
  Tag legt direkt eine Buchung mit diesem Datum an
- **Wiederkehrende Buchungen**, die unbegrenzt weiterlaufen und sich
  nachträglich bearbeiten lassen – wahlweise nur für die Zukunft oder
  rückwirkend
- **Budgets** pro Kategorie mit Fortschrittsbalken; ein Budget gilt ab dem Monat, für den
  es gesetzt wird, automatisch weiter (↺ = übernommen), bis man es ändert oder beendet –
  frühere Monate bleiben unverändert
- **Sparziele** mit manuell einstellbarer Priorität
- **Finanzplanung**: Kontostand (Startguthaben + Buchungen seitdem),
  Notgroschen-Berechnung aus den laufenden Fixkosten und eine transparente
  Faustregel-Empfehlung zur Aufteilung auf Notgroschen, Sparziele und
  ETF-Sparplan – optional mit Risikoprofil und Anlagehorizont
- **ETF-Sparplan-Rechner** mit steigender Sparrate, deutscher
  Kapitalertragsteuer (Teilfreistellung, Soli, Sparerpauschbetrag) und
  wahlweise jährlicher Vorabpauschale-Simulation, plus Vergleichsdiagramm
  gespeicherter Pläne
- **Auswertungen**: Kreisdiagramm, Trend über mehrere Monate,
  Sankey-Geldfluss-Diagramm und ein **Kategorienvergleich** (Monat gegen
  Vormonat mit Differenz in € und %, Jahresverlauf je Kategorie mit
  Durchschnittslinie)
- **Kategorien** mit eigenem Icon, **CSV-/JSON-Export und -Import** – der
  CSV-Import erkennt Bank-Spalten, schlägt Kategorien aus dem
  Buchungstext vor und legt bereits vorhandene Buchungen nicht doppelt an
- **Suche und Filter** über alle Buchungen: Freitext, Art, Kategorie,
  Zeitraum und Betragsspanne, mit Summenzeile – ein Doppelklick öffnet die
  Buchung zum Bearbeiten
- **Schnellbuchungs-Vorlagen** („Tanken 60 €“ per Klick) und **Rückgängig**
  (Strg+Z) für die zuletzt gelöschte Buchung
- **Budget-Warnungen**: Farbmarkierung ab 80 % und 100 % im Budgets-Tab,
  dazu ein Hinweis, sobald eine neue Ausgabe eine dieser Schwellen überschreitet
- **Jahresübersicht mit Vorjahresvergleich**: Einnahmen, Ausgaben und
  Sparquote je Monat, dem gleichen Monat des Vorjahres gegenübergestellt
- **ETF-Szenarien**: pessimistisch / erwartet / optimistisch nebeneinander,
  inklusive Kosten-Spread, Steuern und inflationsbereinigtem Endwert
  (Simulation, keine Anlageempfehlung)
- **Notgroschen als Unterkonto** (optional): Girokonto und Notgroschen werden
  getrennt ausgewiesen, ohne dass gebuchte Sparbeiträge doppelt zählen
- **Budgets im Jahr**: je Kategorie und Monat, um wie viel man über oder unter dem
  Budget lag, dazu wie oft und in welcher Summe – nur abgeschlossene Monate zählen
- **Tags** an Buchungen („Urlaub“, „Geschenk“ …): in der Suche auffindbar, in den
  Auswertungen nach Tag aufsummiert, im CSV-Export/-Import enthalten
- **Erinnerungen** auf der Übersichtsseite: Budgets ab 80 % bzw. überschritten, Sparziele
  mit baldigem oder überschrittenem Zieldatum und wiederkehrende Buchungen der nächsten
  7 Tage – sie verschwinden von selbst, sobald die Ursache erledigt ist
- **Monatsabschluss**: Rückblick auf den Vormonat auf der Übersichtsseite (Gespart,
  Sparquote, Vergleich zum Vormonat, größte Ausgabe, eingehaltene Budgets), bis man ihn ausblendet
- **Jahresabschluss**: Rückblick auf das Vorjahr (Gespart, Sparquote, Vergleich
  mit dem Vorjahr, größte Ausgaben, teuerster und bester Sparmonat) – im Januar
  bis März auf der Übersichtsseite, jederzeit unter Auswertungen
- **Mehrere Konten** (Girokonto, Tagesgeld, Bargeld …) mit Startguthaben und
  **Umbuchungen** dazwischen; Umbuchungen zählen nicht als Einnahme oder Ausgabe
- **Ähnliche Buchungen erkennen**: Beim Anlegen warnt Plutos vor einer
  Buchung mit gleichem Tag und Betrag; nach dem Inbox-Import zeigt eine
  Hinweiskarte auf der Übersicht die neuen Buchungen samt möglicher Duplikate
- **Kategorie-Regeln**: Stichwort in der Beschreibung → Kategorie (z. B. „rewe“ → Lebensmittel).
  Wirkt beim Eintippen einer Buchung und im Sync-Ordner (Kategorie leer lassen)
- **Cashflow-Vorschau** (Finanzplanung): voraussichtlicher Gesamtkontostand der nächsten
  3, 6 oder 12 Monate aus wiederkehrenden Buchungen plus geschätzten Alltagsbuchungen,
  mit Warnung vor einem Minus am Monatsende
- **Zahltag** (Finanzplanung): Wer sein Gehalt z. B. zum 15. bekommt, sieht auf der
  Übersicht „Bis zum nächsten Gehalt“ – Resttage, voraussichtlich Übriges, Tagesspielraum
  und wie viel davon (nach einem einstellbaren Puffer) in den Notgroschen kann
- **Sparbeiträge sind keine Ausgaben**: Einzahlungen auf Sparziele (Kategorie „Sparbeitrag“) zählen
  nicht zu Ausgaben, Saldo, Ausgabentempo, Zahltag-Zyklus, Monats-/Jahresabschluss und Berichten.
  Die Markierung hängt an der Kategorie, nicht am Namen – Umbenennen ist möglich.
  Das Girokonto sinkt trotzdem, und mit Notgroschen-Unterkonto bleibt das Gesamtvermögen korrekt
- **Eigene Sparkategorien**: Im Kategorie-Dialog lässt sich „Zählt als Sparen“ ankreuzen
  (z. B. „ETF-Sparplan“) – solche Buchungen senken den Kontostand, zählen aber nicht als Ausgabe
  und nicht als Fixkosten
- **Sparziele mit optionalem Zieldatum**: Mit Datum zeigt die Tabelle, wie viel pro Monat nötig ist
  und ob dein bisheriges Spartempo reicht; ohne Datum, wie lange es beim bisherigen Tempo dauert.
  Zielbetrag und Datum lassen sich über „Bearbeiten“ ändern oder entfernen
- **Notgroschen-Reichweite**: Die Übersicht zeigt, für wie viele Monate Fixkosten der Notgroschen
  reicht (in der Finanzplanung zusätzlich bezogen auf deine durchschnittlichen Gesamtausgaben)
- **Vermögensverlauf** (Auswertungen): Gesamtvermögen aller Konten zum Monatsende, optional mit Hochrechnung
  (reine Fortschreibung, keine Prognose). Im Trend lässt sich das Vorjahr als Marker einblenden.
- **Auffällige Ausgaben**: Die Übersicht zeigt Kategorien, die deutlich über dem Schnitt der Vorzeiträume liegen.
- **Kommende Buchungen** (Finanzplanung): Alle schon eingetragenen Buchungen der nächsten 14–90 Tage mit
  Kontostand danach; Übersicht warnt, wenn das Konto ins Minus rutschen könnte.
- **Budget-Übertrag** (optional, standardmäßig aus): Nicht ausgegebenes Budget wandert in den nächsten Zeitraum.
- **Gespeicherte Suchen** und **Duplikat-Suche**; Kategorie-Regeln lassen sich auf vorhandene Buchungen in
  „Sonstige …“-Kategorien anwenden.
- **Sicherungen verwalten**: Liste der automatischen Sicherungen, einstellbare Aufbewahrung, Wiederherstellung
  (vorher entsteht eine Sicherung des aktuellen Stands).
- **ETF**: Gespeicherte Pläne nebeneinander vergleichen, Werte in heutiger Kaufkraft, Freibetrag-Tracker je Jahr
  (Rechenbeispiele, keine Anlageempfehlung).
- **CSV-Import vom Bankkonto**: Zeichensatz, Trennzeichen und Kopfzeile (auch mit Vorspann) werden
  erkannt, Beträge dürfen auf „Soll“/„Haben“ verteilt sein. Ein Dialog zeigt eine Vorschau und lässt
  die Spalten zuordnen; die Zuordnung wird für Dateien mit gleichen Überschriften gemerkt.
  Kategorien kommen aus deinen Kategorie-Regeln, Duplikate werden übersprungen
- **Selbst-Update**: Findet Plutos beim Start eine neuere Version auf GitHub, genügt ein
  Klick auf „Jetzt aktualisieren“. Bei der Installation per Skript werden die
  Programmdateien des Release geladen, auf Fehler geprüft und ersetzt (die alten bleiben in
  `.update-backup`), danach startet Plutos neu; beim AppImage wird die Datei ersetzt, unter
  Windows startet der neue Installer, unter macOS öffnet sich das neue dmg. Deine Daten
  bleiben unberührt und werden vorher automatisch gesichert (Ordner `backups`). Ist dem Release eine `SHA256SUMS`-Datei beigelegt, wird jeder Download vorher damit geprüft. Abschaltbar unter „Export / Import“.
- **Auswertungszeitraum** (Finanzplanung → Zahltag): Standard ist der Kalendermonat.
  Wer „Zahltag-Zyklus“ wählt, bekommt Ausgabentempo, Monatsabschluss, Budgets,
  Auswertungen und PDF-Bericht von Zahltag zu Zahltag (z. B. 15.10.–14.11.).
  Kalenderansicht, Jahresabschluss und Jahresvergleiche bleiben beim Kalender
- **Streuung statt einer Linie** (ETF-Sparplan): Zufallsverläufe mit einstellbarer
  Schwankung zeigen als Band, in welchem Bereich 80 % der Ergebnisse landen
  (Rechenbeispiel, keine Prognose und keine Anlageempfehlung)
- **PDF-Monatsbericht**: Kennzahlen, Ausgaben nach Kategorie, Einnahmen, Budgets und
  größte Ausgaben als PDF – ohne zusätzliche Programme
- **Update-Hinweis**: Beim Start wird (abschaltbar) geprüft, ob auf GitHub eine
  neuere Version erschienen ist
- **Modernes Design**: Seitenleiste mit Icons, eine **Übersichtsseite**
  (Gesamtvermögen, Monatssaldo, Notgroschen, Ausgabentempo, Budgets, Sparziele,
  Trend der letzten Monate, letzte Buchungen) sowie ein **helles und dunkles
  Design** – folgt dem System oder wird im Tab „Export / Import“ gewählt
  (GTK: wirkt sofort, Qt: nach einem Neustart). Qt- und GTK-Version sehen
  dadurch gleich aus.
- **Deutsch und Englisch**: Sprache im Tab „Export / Import“ wählbar
  (Neustart nötig); alle Beschriftungen, Hinweise und Meldungen sind übersetzt.
  Eigene Kategorienamen und die beim ersten Start angelegten Standardkategorien
  bleiben, wie sie in der Datenbank stehen.
- **Automatische Backups**: täglich eine Kopie der Datenbank (die letzten
  14 bleiben erhalten), zusätzlich „Datenbank jetzt sichern“ per Klick
- **„?“-Hilfe-Buttons** neben allen erklärungsbedürftigen Eingabefeldern

### Synchronisation & Inbox

Sync über einen gemeinsamen Ordner (z. B. Syncthing) auf mehreren Geräten und Import von Buchungen aus Textdateien vom Handy (z. B. per KDE Connect) – siehe [docs/SYNC.md](docs/SYNC.md).

Der Sync-Ordner enthält außerdem `status/status.json` und `status.html` mit Saldo, Kontostand und Budget – so kann ein Kurzbefehl auf dem Handy den aktuellen Stand abfragen (siehe [docs/SYNC.md](docs/SYNC.md)).

Beispiel für unterwegs: Ein iOS-Kurzbefehl legt eine Textdatei wie `12,50;Lebensmittel;Bäcker;;` im Ordner der Syncthing-App Synctrain ab. Eine WLAN-Automation überträgt sie beim Betreten des Heimnetzes, und Plutos legt beim Start die Buchung an.

## Fertige Programmpakete

Unter [Releases](../../releases) liegen – sobald ein Release veröffentlicht ist –
fertige Pakete der Qt-Version, ganz ohne Python-Installation:

| System | Datei |
|---|---|
| Linux | `Plutos-<Version>-x86_64.AppImage` (ausführbar machen, doppelklicken) |
| Linux (GTK, nativ) | `Plutos-<Version>-linux-gtk.zip` – entpacken, `install.sh` ausführen (benötigt die GTK3-Pakete des Systems, bei Linux Mint schon vorhanden) |
| macOS (Apple Silicon) | `Plutos-<Version>-macOS-arm64.dmg` |
| Windows | `Plutos-<Version>-Setup.exe` oder `…-windows-portable.zip` |

Die Programme sind nicht signiert, daher warnen macOS und Windows beim ersten Start:
unter macOS Rechtsklick auf die App → „Öffnen“, unter Windows „Weitere Informationen“
→ „Trotzdem ausführen“. Deine Daten liegen weiterhin im Benutzerordner und bleiben
bei Updates erhalten.

**Selbst bauen:** Die Pakete entstehen automatisch per GitHub Actions
(`.github/workflows/release.yml`), sobald ein Tag wie `v1.1.0` gepusht wird. Lokal:
`pip install -r qt/requirements.txt pyinstaller`, dann
`pyinstaller packaging/plutos.spec --noconfirm` (Ergebnis in `dist/Plutos/`) und unter
Linux zusätzlich `bash packaging/build-appimage.sh <Version>`.

## Screenshots

| | |
|---|---|
| ![Übersicht dunkel](docs/screenshots/13-uebersicht-dunkel.png) | ![Übersicht hell](docs/screenshots/14-uebersicht-hell.png) |
| ![Monatsabschluss](docs/screenshots/18-monatsabschluss.png) | ![Budgets im Jahr](docs/screenshots/16-budgets-im-jahr.png) |

| | |
|---|---|
| ![Budgets](docs/screenshots/02-budgets.png) | ![Sparziele](docs/screenshots/03-sparziele.png) |
| ![Finanzplanung](docs/screenshots/04-finanzplanung.png) | ![ETF-Sparplan](docs/screenshots/05-etf.png) |

![Auswertungen](docs/screenshots/06-auswertungen.png)

![Kategorienvergleich](docs/screenshots/08-kategorienvergleich.png)

## GTK und Qt im Vergleich

Beide Oberflächen zeigen dieselben Daten – links GTK (Linux), rechts Qt
(macOS, Windows, Linux):

![GTK und Qt im Vergleich](docs/screenshots/07-vergleich-gtk-qt.png)

## Installation

Jede Version bringt eigene Installer-Skripte mit, die die Programmdateien an
einen festen Ort kopieren und einen Starter bzw. Menüeintrag anlegen. Die
Datenbank liegt immer getrennt von den Programmdateien und bleibt bei
Updates und Neuinstallationen unberührt.

**Linux (GTK):** siehe [`gtk/README.md`](gtk/README.md)

```bash
cd gtk
bash install.sh
```

**macOS / Windows / Linux (Qt):** siehe [`qt/README.md`](qt/README.md)

```bash
cd qt
bash install-macos.sh      # macOS
bash install-linux.sh      # Linux
# Windows: install-windows.bat per Doppelklick
```

Eine ausführliche Problembehandlung für alle Plattformen steht in der
[`qt/README.md`](qt/README.md).

## Datenspeicherort

| Plattform | Datenordner |
|---|---|
| Linux | `~/.local/share/plutos/` |
| macOS | `~/Library/Application Support/Plutos/` |
| Windows | `%APPDATA%\Plutos\` |

## Hinweis

Plutos ist ein privates Projekt und **keine Finanzberatung**. Die Steuer- und
Finanzplanungs-Rechner sind vereinfachte Modellrechnungen zur groben
Orientierung. Für verbindliche Entscheidungen bitte eine unabhängige Finanz-
oder Steuerberatung hinzuziehen.

Entwickelt iterativ im Gespräch mit [Claude](https://claude.ai) (Anthropic).
Die Berechnungslogik ist durch automatisierte Funktionstests abgedeckt; alle
Screenshots sind echte Aufnahmen der laufenden App.

## Tests

Die gemeinsame Datenlogik (`gtk/db.py` und `qt/db.py`) wird mit `pytest`
getestet:

```bash
pip install pytest
python -m pytest tests -q
```

## Lizenz

Veröffentlicht unter der [MIT-Lizenz](LICENSE).
