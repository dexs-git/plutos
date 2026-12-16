# Synchronisation & Inbox

Plutos kann seine Daten über einen gemeinsamen Ordner (z. B. mit Syncthing) auf mehrere Geräte bringen – unter Windows, Linux und macOS gleich – und Buchungen vom Handy einlesen.

Einstellungen: Tab **Export → Synchronisation & Inbox**.

## 1. Sync-Ordner (mehrere Computer)

1. Auf jedem Gerät denselben (per Syncthing geteilten) Ordner als **Sync-Ordner** wählen und einen **Gerätenamen** vergeben.
2. Beim Beenden schreibt Plutos einen Snapshot der Datenbank nach `<Sync-Ordner>/snapshots/plutos-<Gerät>-<id>.db`. Jedes Gerät schreibt nur seine **eigene** Datei – es gibt keine Sync-Konflikte.
3. Beim nächsten Start auf einem anderen Gerät wird ein neuerer Stand zum **Laden** angeboten (oder „Diese Version ignorieren“ / „Später“). Der eigene Stand wird vorher unter `sync-backups/` im Plutos-Datenordner gesichert. Theme und Sprache bleiben gerätelokal.

**Wichtig:** Es gewinnt immer ein *ganzer* Stand (kein Zusammenführen). Bitte nicht auf zwei Geräten gleichzeitig Änderungen machen, ohne dazwischen zu synchronisieren.

Syncthing: in `.stignore` des Ordners `*.plutos-tmp` eintragen (temporäre Schreibdateien).

## 2. Inbox (Buchungen vom Handy)

Plutos liest kleine Dateien aus dem **Inbox-Ordner** (Standard: `<Sync-Ordner>/inbox`, frei wählbar) beim Start (abschaltbar) oder per Knopf „Inbox jetzt einlesen“. Verarbeitete Dateien landen in `verarbeitet/`, fehlerhafte in `fehler/` samt `<Datei>.fehler.txt`. Eine Datei wird ganz oder gar nicht importiert. Dateien jünger als 2 Sekunden werden übersprungen (noch im Übertragen). Dateien in `verarbeitet/` löscht Plutos vor jedem Einlesen automatisch, sobald sie älter als die eingestellte Zahl Tage sind (Standard 14, `0` = nie löschen). `fehler/` und die Inbox selbst bleiben unangetastet.

### Textformat (`.txt`, `.csv`)

Eine Buchung pro Zeile: `Betrag;Kategorie;Beschreibung;Tags;Datum`

```
12,50;Essen;Bäcker;;
4,20;Essen;Kaffee;unterwegs,arbeit;28.10.2026
```

- Nur Betrag und Kategorie sind Pflicht. Datum leer = Datum der Datei.
- Das Vorzeichen ergibt sich aus der Kategorie (Ausgabe → negativ, Einnahme → positiv).
- Optional als sechstes Feld das **Konto** (z. B. `Tagesgeld`); ohne Angabe landet die Buchung im Standardkonto. Ein unbekannter Kontoname ist ein Fehler.
- Unbekannte Kategorien führen zu einem Fehler (die Datei wandert nach `fehler/`).
- **Kategorie leer lassen** (`12,50;;REWE Markt`) oder `?` bzw. `auto` schreiben: Dann bestimmt eine **Kategorie-Regel** (Kategorien verwalten → „Regeln…“) anhand der Beschreibung die Kategorie. Passt keine Regel, ist das ein Fehler. So muss der Kurzbefehl nur Betrag und Text schicken.

### JSON-Format (`.json`)

Ein Objekt oder eine Liste von Objekten. Schlüssel (deutsch oder englisch): `konto`/`account`, `datum`/`date`, `betrag`/`amount`, `kategorie`/`category`, `beschreibung`/`description`/`text`, `tags`, `art`/`kind`, `id`.

```json
{"betrag": 12.5, "kategorie": "Essen", "beschreibung": "Bäcker", "id": "handy-0001"}
```

Mit `id` wird dieselbe Buchung nie doppelt importiert.

## Handy → PC

- **KDE Connect:** In den Einstellungen des Plugins „Dateien empfangen“ den Ordner „Empfangene Dateien speichern in“ auf den Inbox-Ordner stellen. Dann reicht es, auf dem Handy eine Textdatei an den PC zu senden.
- **Android:** Notiz-/Datei-App mit einer Textdatei pro Buchung oder Tasker/Automate, die eine Datei im Format oben erzeugt und per KDE Connect oder Syncthing in den Inbox-Ordner legt.
- **iOS mit Synctrain (Syncthing-Client mit Kurzbefehle-Anbindung):** siehe unten.
- **iOS allgemein:** Mit einem Kurzbefehl (Eingabe „Betrag“ und „Kategorie“ abfragen → Text `Betrag;Kategorie;…` → als Datei in einen Ordner sichern, der mit dem PC synchronisiert wird, z. B. per Syncthing-kompatibler App oder iCloud-/Cloud-Ordner, den du als Inbox wählst).

## iOS: Kurzbefehl + Synctrain

**Buchungs-Kurzbefehl:** Betrag (Text) abfragen → Kategorie aus Liste wählen → Beschreibung abfragen → Text `Betrag;Kategorie;Beschreibung;;` bauen → „Datei sichern“ in den Synctrain-Ordner (Dateiname z. B. `dd.MM.yyyy-HH.mm.ss.txt`, Endung `.txt` ist wichtig). Die Kategorienamen müssen exakt wie in Plutos geschrieben sein. Der Betrag darf mit oder ohne Komma stehen.

**Automation für das Heimnetz:** Kurzbefehle → Automation → WLAN → dein Heimnetz, „Beigetreten“ → „Sofort ausführen“. Aktionen: Synctrain „Ordner erneut scannen“ (Sync-Ordner) und „Eine Weile synchronisieren“ (maximal 15 Sekunden). Unterwegs bleibt die Datei im Ordner liegen und wird beim Betreten des Heimnetzes übertragen.

Eingelesene Dateien verschiebt Plutos nach `inbox/verarbeitet/` und räumt sie dort nach einigen Tagen selbst weg (einstellbar).

## Status auf dem Handy abfragen (Saldo per Kurzbefehl)

Plutos hält im Sync-Ordner den Unterordner `status/` aktuell (Einstellungen → Sync, Option „Statusdatei im Sync-Ordner aktuell halten“, standardmäßig an). Er wird beim Start, nach Änderungen (höchstens einmal pro Minute) und beim Beenden geschrieben:

- `status.json` – zum Auslesen per Kurzbefehl
- `status.html` – dieselben Zahlen als einfache Seite

Die Werte beziehen sich auf den laufenden Zeitraum (Kalendermonat oder Zahltag-Zyklus, je nach Einstellung). Sparbeiträge zählen wie überall in Plutos nicht als Ausgabe.

| Schlüssel | Bedeutung |
|---|---|
| `stand` | Zeitpunkt der letzten Aktualisierung (ISO) |
| `zeitraum`, `zeitraum_von`, `zeitraum_bis` | laufender Zeitraum |
| `einnahmen`, `ausgaben`, `saldo` | Einnahmen − Ausgaben des Zeitraums |
| `gespart` | in Sparkategorien gebucht (nicht in `ausgaben`) |
| `kontostand`, `gesamtvermoegen` | `null` ohne Startguthaben |
| `budget_limit`, `budget_ausgegeben`, `budget_rest` | `null` ohne Budgets |
| `text` | fertige Zeile, z. B. `Saldo +1.200,00 € · Kontostand 2.100,00 € · Budget übrig 100,00 €` |

**Kurzbefehl (iOS mit Synctrain):**

1. „Datei abrufen“ → Ordner „Synctrain“ → Pfad `status/status.json` (oder die Aktion „Dateien aus Ordner abrufen“ und die Datei wählen).
2. „Wörterbuch aus Eingabe abrufen“.
3. „Wert für `text` im Wörterbuch abrufen“ (oder `saldo`, `kontostand` …).
4. „Mitteilung anzeigen“, „Ergebnis anzeigen“ oder „Text sprechen“.

Optional als Vorspann: „Ordner erneut scannen“ und „Eine Weile synchronisieren“ von Synctrain, damit der Stand frisch ist. Die Datei zeigt `stand`; ist er alt, hat der Rechner länger nicht geschrieben.

**HTML auf dem iPhone:** Die Aktion „Übersicht“ (Quick Look) kann `status.html` anzeigen. In Safari lässt sich eine Datei aus dem Ordner einer anderen App meist nicht direkt öffnen – deshalb ist die JSON-Variante der verlässliche Weg.

**Hinweis:** Die Datei enthält Salden im Klartext, im Sync-Ordner liegen aber ohnehin die kompletten Datenbank-Snapshots. Gedacht für Geräte, denen du den Ordner ohnehin anvertraust.

## Nach dem Import

Auf der Übersicht erscheint eine Karte „Neu aus der Inbox“ mit der Zahl der importierten Buchungen. „Anzeigen“ öffnet eine Liste dieser Buchungen. Hat eine davon am selben Tag denselben Betrag wie eine andere Buchung, ist sie als **mögliches Duplikat** markiert – etwa wenn du dieselbe Ausgabe am Handy und am PC erfasst hast. Markierte Zeilen lassen sich dort direkt löschen. Die Karte verschwindet mit „Ausblenden“.
