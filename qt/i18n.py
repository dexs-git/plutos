"""Mehrsprachigkeit (Deutsch / Englisch) für Plutos.

Alle Oberflächentexte im Code stehen auf Deutsch und werden über tr()
geleitet. Ist die Sprache „en“ gewählt, wird der Text aus EN nachgeschlagen;
fehlt eine Übersetzung, bleibt der deutsche Text stehen (nie ein Fehler).
Die Sprache wird in der Datenbank (Einstellung „language“) gespeichert und
beim Start einmalig gesetzt; ein Wechsel wirkt nach dem Neustart.
Auch per Umgebungsvariable PLUTOS_LANG=en|de überschreibbar.
"""
import os

LANGUAGES = {"de": "Deutsch", "en": "English"}
_current = "de"


def set_language(code):
    global _current
    code = (os.environ.get("PLUTOS_LANG") or code or "de").lower()[:2]
    _current = code if code in LANGUAGES else "de"
    return _current


def get_language():
    return _current


_MONTHS = {
    "de": ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli",
           "August", "September", "Oktober", "November", "Dezember"],
    "en": ["January", "February", "March", "April", "May", "June", "July",
           "August", "September", "October", "November", "December"],
}
_MONTHS_SHORT = {
    "de": ["Jan", "Feb", "Mär", "Apr", "Mai", "Jun", "Jul", "Aug", "Sep", "Okt", "Nov", "Dez"],
    "en": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
}


_WEEKDAYS = {
    "de": ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"],
    "en": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
}
_WEEKDAYS_SHORT = {
    "de": ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"],
    "en": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
}


def weekdays():
    return _WEEKDAYS[_current]


def weekdays_short():
    return _WEEKDAYS_SHORT[_current]


def months():
    return _MONTHS[_current]


def months_short():
    return _MONTHS_SHORT[_current]


def tr(text):
    if _current == "de":
        return text
    return EN.get(text, text)


EN = {
    '\n    <b><font color="#c8ced6">Klick auf einen Monat</font></b>\n    <font color="#aeb6c0"> – wechselt in die Monatsansicht.</font>\n    ':
        '\n    <b><font color="#c8ced6">Click a month</font></b>\n    <font color="#aeb6c0"> – switches to the month view.</font>\n    ',
    '\n    <b><font color="#d8dee9">Hinweise</font></b><br>\n    <b><font color="#c8ced6">Fett</font></b>\n    <font color="#aeb6c0"> – Buchungen an diesem Tag</font><br>\n    <b><font color="#c8ced6">Einfachklick</font></b>\n    <font color="#aeb6c0"> – Buchungen des Tages anzeigen</font><br>\n    <b><font color="#c8ced6">Doppelklick / Enter</font></b>\n    <font color="#aeb6c0"> – neue Buchung für dieses Datum anlegen</font>\n    ':
        '\n    <b><font color="#d8dee9">Hints</font></b><br>\n    <b><font color="#c8ced6">Bold</font></b>\n    <font color="#aeb6c0"> – bookings on this day</font><br>\n    <b><font color="#c8ced6">Single click</font></b>\n    <font color="#aeb6c0"> – show the day\'s bookings</font><br>\n    <b><font color="#c8ced6">Double click / Enter</font></b>\n    <font color="#aeb6c0"> – create a new booking for this date</font>\n    ',
    '\n    <font color="#aeb6c0">\n        <b><font color="#c8ced6">Klick auf einen Tag</font></b>\n        – Buchungen des Tages rechts anzeigen.<br>\n        Monatsübersicht und Budgets folgen automatisch der angezeigten Woche.\n    </font>\n    ':
        '\n    <font color="#aeb6c0">\n        <b><font color="#c8ced6">Click a day</font></b>\n        – shows the day\'s bookings on the right.<br>\n        Monthly overview and budgets automatically follow the displayed week.\n    </font>\n    ',
    '\n    <font color="#aeb6c0">\n        <b><font color="#c8ced6">Links - </font></b>\n        Einnahmen nach Kategorie&nbsp;&nbsp;·&nbsp;&nbsp;\n        <b><font color="#c8ced6">Rechts - </font></b>\n        Ausgaben nach Kategorie\n        (<font color="#4caf50"><b>Überschuss</b></font> /\n        <font color="#e05245"><b>Fehlbetrag</b></font>).<br>\n        Die Bänder zeigen die anteilige Verteilung des Geldflusses\n        und keine direkte Zuordnung einzelner Buchungen.\n    </font>\n    ':
        '\n    <font color="#aeb6c0">\n        <b><font color="#c8ced6">Left - </font></b>\n        Income by category&nbsp;&nbsp;·&nbsp;&nbsp;\n        <b><font color="#c8ced6">Right - </font></b>\n        Expenses by category\n        (<font color="#4caf50"><b>Surplus</b></font> /\n        <font color="#e05245"><b>Shortfall</b></font>).<br>\n        The bands show the proportional distribution of the money flow,\n        not a direct assignment of individual bookings.\n    </font>\n    ',
    '\n    <font color="#aeb6c0">\n        Die Reihenfolge legt fest, in welcher Priorität die\n        Finanzplanungsempfehlung das\n        <b><font color="#c8ced6">Startkapital / den Sparbetrag</font></b>\n        auf die Ziele verteilt.\n        <b><font color="#c8ced6">Oben</font></b> = zuerst befüllt.<br>\n        Mit <b><font color="#c8ced6">„Nach oben“</font></b> /\n        <b><font color="#c8ced6">„Nach unten“</font></b>\n        frei sortierbar.\n    </font>\n    ':
        '\n    <font color="#aeb6c0">\n        The order determines the priority in which the financial planning\n        recommendation distributes the\n        <b><font color="#c8ced6">starting capital / savings amount</font></b>\n        across the goals.\n        <b><font color="#c8ced6">Top</font></b> = filled first.<br>\n        Reorder freely with <b><font color="#c8ced6">“Move up”</font></b> /\n        <b><font color="#c8ced6">“Move down”</font></b>.\n    </font>\n    ',
    '   Betrag von':
        '   Amount from',
    ' % p.a.':
        ' % p.a.',
    ' Prozentpunkte':
        ' percentage points',
    '% p.a.':
        '% p.a.',
    '<b>Fett</b> = Buchung(en)\n<b>Klick</b> = Tagesbuchungen anzeigen\n<b>Doppelklick / Enter</b> = Neue Buchung':
        "<b>Bold</b> = booking(s)\n<b>Click</b> = show the day's bookings\n<b>Double click / Enter</b> = new booking",
    '<b>Klick auf einen Monat</b> = wechselt in die Monatsansicht.':
        '<b>Click a month</b> = switches to the month view.',
    '<b>Klick auf einen Tag</b> = Buchungen des Tages rechts anzeigen.\nMonatsübersicht und Budgets folgen automatisch der angezeigten Woche.':
        "<b>Click a day</b> = show the day's bookings on the right.\nMonthly overview and budgets automatically follow the displayed week.",
    '<b>Links</b> = Einnahmen nach Kategorie. <b>Rechts</b> = Ausgaben nach Kategorie sowie <span foreground="#4caf50"><b>Überschuss</b></span> / <span foreground="#e05245"><b>Fehlbetrag</b></span>, falls Einnahmen und Ausgaben nicht übereinstimmen.\nDie Bänder zeigen keine direkte 1:1-Zuordnung einzelner Euro, sondern die anteilige Verteilung über das monatliche Gesamtbudget.':
        '<b>Left</b> = income by category. <b>Right</b> = expenses by category plus <span foreground="#4caf50"><b>surplus</b></span> / <span foreground="#e05245"><b>shortfall</b></span> if income and expenses do not match.\nThe bands do not show a direct 1:1 assignment of individual euros but the proportional distribution across the total monthly budget.',
    '<b>Monat</b>':
        '<b>Month</b>',
    '<b>Szenarien</b> – Rendite ±':
        '<b>Scenarios</b> – return ±',
    '<b>{0}, {1}</b>':
        '<b>{0}, {1}</b>',
    '<b>{0}</b>':
        '<b>{0}</b>',
    '<b>{0}</b>\n<span foreground="{1}">{2}</span>':
        '<b>{0}</b>\n<span foreground="{1}">{2}</span>',
    '<b>{0}</b>\nEinnahmen: {1}\nAusgaben: {2}\nSaldo: {3}{4}':
        '<b>{0}</b>\nIncome: {1}\nExpenses: {2}\nBalance: {3}{4}',
    '<b>{0}{1}</b>\n{2}.{3}.\n<span foreground="{4}">{5}</span>':
        '<b>{0}{1}</b>\n{2}.{3}.\n<span foreground="{4}">{5}</span>',
    '<i>Noch kein Kontostand hinterlegt – oben Stichtag und Betrag eintragen und speichern.</i>':
        '<i>No account balance set yet – enter a reference date and amount above and save.</i>',
    '<small>Diese Aufteilung folgt der gängigen Faustregel „Notgroschen (und ggf. weitere Ziele) vor Investieren“ sowie einer einfachen Horizont-/Risiko-Faustregel für den ETF-Anteil. Beides sind transparente Modellrechnungen – KEINE individuelle Finanzberatung. Sie berücksichtigen weder Schulden noch Steuern noch deine tatsächliche persönliche Risikotragfähigkeit. Alle Werte lassen sich frei anpassen; für eine verbindliche Einschätzung wende dich an eine unabhängige Finanzberatung.</small>':
        '<small>This allocation follows the common rule of thumb “emergency fund (and any other goals) before investing” plus a simple horizon/risk rule of thumb for the ETF share. Both are transparent model calculations – NOT individual financial advice. They take neither debts nor taxes nor your actual personal risk tolerance into account. All values can be adjusted freely; for a binding assessment, consult an independent financial adviser.</small>',
    '<span foreground="#1e8c3d">■</span>':
        '<span foreground="#1e8c3d">■</span>',
    '<span foreground="#777777"><b>KW</b></span>':
        '<span foreground="#777777"><b>CW</b></span>',
    '<span foreground="#777777">{0:02d}</span>':
        '<span foreground="#777777">{0:02d}</span>',
    '<span foreground="#bf3826">■</span>':
        '<span foreground="#bf3826">■</span>',
    'Achtung: Dabei werden auch ALLE Buchungen und wiederkehrenden Vorlagen dieser Kategorie unwiderruflich gelöscht.':
        'Warning: this also permanently deletes ALL bookings and recurring templates of this category.',
    'Aktualisieren':
        'Refresh',
    'Aktuellen Kontostand als Startkapital in der Empfehlung übernehmen':
        'Use current balance as starting capital in the recommendation',
    'Aktueller Kontostand (berechnet): <b>{0}</b>':
        'Current balance (calculated): <b>{0}</b>',
    'Alle Arten':
        'All types',
    'Alle Ausgaben':
        'All expenses',
    'Alle Kategorien':
        'All categories',
    'Als Buchung im Haushaltsbuch verbuchen (Kategorie „Sparbeitrag“)':
        'Record as a booking in the household book (category “Savings contribution”)',
    'Als Vorlage speichern':
        'Save as template',
    'Angespart':
        'Saved',
    'Anlage-Empfehlung (einfache Faustregel)':
        'Investment recommendation (simple rule of thumb)',
    'Anlagehorizont (Jahre):':
        'Investment horizon (years):',
    'Ansicht:':
        'View:',
    'Anteil des Fondsgewinns, der steuerfrei bleibt (§20 InvStG), um die Vorbelastung durch Unternehmenssteuern auszugleichen. 30 % ist der übliche Satz für Aktienfonds-ETFs mit mindestens 51 % Aktienquote. Bei Anleihen-ETFs 0 %, bei Mischfonds meist 15 %, bei Immobilienfonds 60–80 %.':
        'Share of the fund gain that stays tax-free (§20 InvStG) to offset the prior burden of corporate taxes. 30 % is the usual rate for equity ETFs with at least 51 % equity share. 0 % for bond ETFs, usually 15 % for mixed funds, 60–80 % for real-estate funds.',
    'Anteil des Fondsgewinns, der steuerfrei bleibt (§20 InvStG). 30 % ist der übliche Satz für Aktienfonds-ETFs mit mindestens 51 % Aktienquote. Bei Anleihen-ETFs 0 %, bei Mischfonds meist 15 %, bei Immobilienfonds 60–80 %.':
        'Share of the fund gain that stays tax-free (§20 InvStG). 30 % is the usual rate for equity ETFs with at least 51 % equity share. 0 % for bond ETFs, usually 15 % for mixed funds, 60–80 % for real-estate funds.',
    'Anteil des Netto-Einkommens, der für Freizeit, Hobbys oder als spontaner finanzieller Puffer reserviert bleibt, statt komplett auf Notgroschen/Sparziele/ETF verteilt zu werden. Rein informativ – wird nirgends automatisch als Buchung angelegt.':
        'Share of net income kept aside for leisure, hobbies or as a spontaneous financial buffer instead of being fully allocated to emergency fund/savings goals/ETF. Informational only – never booked automatically.',
    'Art':
        'Type',
    'Art:':
        'Type:',
    'Auch bereits vergangene Buchungen dieser Vorlage löschen':
        'Also delete past bookings of this template',
    'Aus Vorlage buchen':
        'Book from template',
    'Aus Vorlage buchen…':
        'Book from template…',
    'Aus wiederkehrenden Ausgaben schätzen':
        'Estimate from recurring expenses',
    'Ausgabe':
        'Expense',
    'Ausgaben':
        'Expenses',
    'Ausgaben nach Kategorie (Kreisdiagramm)':
        'Expenses by category (pie chart)',
    'Ausgaben nach Kategorie –':
        'Expenses by category –',
    'Ausgegeben':
        'Spent',
    'Ausgewogen':
        'Balanced',
    'Auswertungen':
        'Reports',
    'Automatische Sicherung: Beim ersten Start eines Tages legt Plutos eine Kopie der Datenbank in {0} an (die letzten {1} bleiben erhalten).':
        'Automatic backup: on the first start of each day Plutos saves a copy of the database in {0} (the last {1} are kept).',
    'Backup als JSON exportieren':
        'Export backup as JSON',
    'Backup als JSON exportieren…':
        'Export backup as JSON…',
    'Backup aus JSON importieren…':
        'Import backup from JSON…',
    'Backup exportiert nach: {0}':
        'Backup exported to: {0}',
    'Backup importieren':
        'Import backup',
    'Backup importiert von: {0}':
        'Backup imported from: {0}',
    'Basiszins (%, jährlich vom BMF festgelegt):':
        'Base rate (%, set annually by the German Federal Ministry of Finance):',
    'Bearbeiten':
        'Edit',
    'Berechnen & Speichern':
        'Calculate & save',
    'Beschreibung':
        'Description',
    'Beschreibung:':
        'Description:',
    'Betrag':
        'Amount',
    'Betrag (€):':
        'Amount (€):',
    'Betrag von':
        'Amount from',
    'Bitte zuerst in der Liste eine Buchung markieren.':
        'Please select a booking in the list first.',
    'Buchung hinzufügen':
        'Add booking',
    'Buchungen':
        'Bookings',
    'Buchungen als CSV exportieren':
        'Export bookings as CSV',
    'Buchungen als CSV exportieren…':
        'Export bookings as CSV…',
    'Buchungen aus CSV importieren':
        'Import bookings from CSV',
    'Buchungen aus CSV importieren…':
        'Import bookings from CSV…',
    'Buchungsdatum: {0}':
        'Booking date: {0}',
    'Budget':
        'Budget',
    'Budget fast aufgebraucht':
        'Budget almost used up',
    'Budget setzen':
        'Set budget',
    'Budget setzen/ändern':
        'Set/change budget',
    'Budget überschritten':
        'Budget exceeded',
    'Budgets':
        'Budgets',
    'Budgets gelten für den im Buchungen-Tab im Kalender sichtbaren Monat.':
        'Budgets apply to the month visible in the calendar on the Bookings tab.',
    'CSV exportiert nach: {0}':
        'CSV exported to: {0}',
    'CSV importiert von: {0} – {1}.':
        'CSV imported from: {0} – {1}.',
    'CSV konnte nicht gelesen werden:\n{0}':
        'CSV could not be read:\n{0}',
    'CSV-Export aller Buchungen – zum Öffnen/Weiterverarbeiten in Excel oder LibreOffice Calc.':
        'CSV export of all bookings – to open/process in Excel or LibreOffice Calc.',
    'CSV-Export aller Buchungen – zum Öffnen/Weiterverarbeiten in Excel oder Numbers/LibreOffice Calc.':
        'CSV export of all bookings – to open/process in Excel or Numbers/LibreOffice Calc.',
    "CSV-Import: Buchungen aus einer anderen Haushaltsbuch- oder Banking-Software übernehmen. Trennzeichen (';' oder ',') sowie deutsche/englische Zahlen- und Datumsformate werden automatisch erkannt. Erwartet werden Spalten für Datum und Betrag (z. B. 'Datum'/'Date', 'Betrag'/'Amount'); Kategorie, Art und Beschreibung sind optional – unbekannte Kategorien werden automatisch angelegt.":
        "CSV import: take over bookings from another household-budget or banking software. Separators (';' or ',') as well as German/English number and date formats are detected automatically. Columns for date and amount are expected (e.g. 'Datum'/'Date', 'Betrag'/'Amount'); category, type and description are optional – unknown categories are created automatically.",
    'CSV-Import: Buchungen aus einer anderen Haushaltsbuch- oder Banking-Software übernehmen. Trennzeichen sowie deutsche/englische Zahlen- und Datumsformate werden automatisch erkannt.':
        'CSV import: take over bookings from another household-budget or banking software. Separators as well as German/English number and date formats are detected automatically.',
    'Dabei auch als Buchung verbuchen (Kontostand sinkt entsprechend)':
        'Also record as a booking (the balance decreases accordingly)',
    'Damit taucht die Einzahlung als Ausgabe im Kalender, in Budgets und Auswertungen auf – so wie das Geld tatsächlich vom Konto abgeht. Zum rein informativen Vormerken (z. B. externes Depot) kannst du das Häkchen entfernen.':
        'This way the deposit appears as an expense in the calendar, budgets and reports – just as the money actually leaves the account. For purely informational tracking (e.g. an external brokerage account) you can uncheck this.',
    'Datenbank gesichert: {0}':
        'Database backed up: {0}',
    'Datenbank jetzt sichern':
        'Back up database now',
    'Datum':
        'Date',
    'Datum (TT.MM.JJJJ):':
        'Date (DD.MM.YYYY):',
    'Datum:':
        'Date:',
    'Dein tatsächliches Kontoguthaben an einem bestimmten Tag (z. B. heute) – nicht nur die in Plutos erfassten Buchungen. Der aktuelle Kontostand wird daraus als Startguthaben + alle Buchungen ab diesem Stichtag berechnet, du musst also nicht jede einzelne Buchung seit Kontoeröffnung nacherfassen.':
        'Your actual account balance on a given day (e.g. today) – not just the bookings recorded in Plutos. The current balance is calculated from it as starting balance + all bookings since that date, so you do not have to enter every single booking since opening the account.',
    'Deutsche Kapitalertragsteuer (vereinfacht, anpassbar)':
        'German capital gains tax (simplified, adjustable)',
    'Die Reihenfolge hier legt fest, in welcher Priorität die Finanzplanung-Empfehlung Startkapital/Sparbetrag auf die Ziele verteilt (oben = zuerst befüllt). Mit „Nach oben“/„Nach unten“ frei sortierbar.':
        'The order here determines the priority in which the financial-planning recommendation distributes starting capital/savings amount across the goals (top = filled first). Reorder freely with “Move up”/“Move down”.',
    'Die markierte Buchung als Schnellbuchungs-Vorlage merken':
        'Remember the selected booking as a quick-booking template',
    'Die pauschale Abgeltungsteuer auf Kapitalerträge in Deutschland, gesetzlich 25 %.':
        'The flat-rate withholding tax on capital gains in Germany, 25 % by law.',
    'Die pauschale Abgeltungsteuer auf Kapitalerträge in Deutschland, gesetzlich 25 %. In der Regel nicht anzupassen, außer für Was-wäre-wenn-Szenarien.':
        'The flat-rate withholding tax on capital gains in Germany, 25 % by law. Normally not to be changed, except for what-if scenarios.',
    'Diese Aufteilung folgt der gängigen Faustregel „Notgroschen (und ggf. weitere Ziele) vor Investieren“ sowie einer einfachen Horizont-/Risiko-Faustregel für den ETF-Anteil. Beides sind transparente Modellrechnungen – KEINE individuelle Finanzberatung. Sie berücksichtigen weder Schulden noch Steuern noch deine tatsächliche persönliche Risikotragfähigkeit. Alle Werte lassen sich frei anpassen; für eine verbindliche Einschätzung wende dich an eine unabhängige Finanzberatung.':
        'This allocation follows the common rule of thumb “emergency fund (and any other goals) before investing” plus a simple horizon/risk rule of thumb for the ETF share. Both are transparent model calculations – NOT individual financial advice. They take neither debts nor taxes nor your actual personal risk tolerance into account. All values can be adjusted freely; for a binding assessment, consult an independent financial adviser.',
    'Diese Buchung stammt aus einer wiederkehrenden Vorlage. Änderungen betreffen nur diese einzelne Buchung.':
        'This booking comes from a recurring template. Changes only affect this single booking.',
    'Diese Woche':
        'This week',
    'Doppelklick auf eine Zeile öffnet die Buchung zum Bearbeiten.':
        'Double-click a row to open the booking for editing.',
    'ETF-Sparplan':
        'ETF savings plan',
    'Eigenes Emoji eintippen geht auch – z. B. über die Emoji-Tastatur mit Strg+.':
        'You can also type your own emoji – e.g. via the emoji keyboard with Ctrl+.',
    'Eingezahlt':
        'Paid in',
    'Einnahme':
        'Income',
    'Einnahmen':
        'Income',
    'Einnahmen/Ausgaben-Trend':
        'Income/expense trend',
    'Einzahlen':
        'Pay in',
    'Einzahlen: {0}':
        'Pay in: {0}',
    'Einzuzahlender Betrag (€):':
        'Amount to pay in (€):',
    'Empfehlung berechnen':
        'Calculate recommendation',
    'Enddatum (TT.MM.JJJJ, optional):':
        'End date (DD.MM.YYYY, optional):',
    'Enddatum:':
        'End date:',
    'Ende':
        'End',
    'Endwert nach Steuern':
        'Final value after tax',
    'Endwert vor Steuern':
        'Final value before tax',
    'Erhöht die monatliche Sparrate jedes Jahr um diesen Prozentsatz, z. B. um eine erwartete Gehaltssteigerung nachzubilden. 0 % = die Sparrate bleibt über die gesamte Laufzeit konstant.':
        'Increases the monthly savings rate by this percentage every year, e.g. to model an expected salary increase. 0 % = the savings rate stays constant over the whole term.',
    'Erwartete jährl. Rendite (%):':
        'Expected annual return (%):',
    'Export / Import':
        'Export / Import',
    'Fehler':
        'Error',
    'Finanzplanung':
        'Financial planning',
    'Fortschritt':
        'Progress',
    'Freizeit-/Pufferbudget (% vom Netto):':
        'Leisure/buffer budget (% of net):',
    'Geldfluss (Sankey-Diagramm)':
        'Money flow (Sankey diagram)',
    'Geldfluss –':
        'Money flow –',
    'Gesamt':
        'Total',
    'Gesamtausgaben: {0} gegenüber {1} im Vormonat – Veränderung {2}{3}. Rot = mehr ausgegeben, grün = weniger.':
        'Total expenses: {0} versus {1} in the previous month – change {2}{3}. Red = spent more, green = spent less.',
    'Gespeicherter Plan:':
        'Saved plan:',
    'Gewinn':
        'Gain',
    'Girokonto: <b>{0}</b>\nNotgroschen-Unterkonto: <b>{1}</b>\nGesamt: <b>{2}</b>':
        'Checking account: <b>{0}</b>\nEmergency-fund sub-account: <b>{1}</b>\nTotal: <b>{2}</b>',
    'Grobe Faustregel: je kürzer der Horizont bzw. je konservativer das Profil, desto mehr vom Investitionsbetrag als Sicherheitsreserve (Tagesgeld) statt in den ETF-Sparplan. Unter 3 Jahren Horizont wird ganz von Aktien-ETFs abgeraten, da kurzfristige Kursschwankungen zu riskant wären.':
        'Rough rule of thumb: the shorter the horizon or the more conservative the profile, the more of the investment amount goes into a safety reserve (call money) instead of the ETF savings plan. Below a 3-year horizon equity ETFs are advised against entirely, as short-term price swings would be too risky.',
    'Heute':
        'Today',
    'Hinzufügen':
        'Add',
    'Häufigkeit':
        'Frequency',
    'Häufigkeit:':
        'Frequency:',
    'Icon':
        'Icon',
    'Icon auswählen:':
        'Choose icon:',
    'Icon:':
        'Icon:',
    'Import ersetzt alle aktuellen Daten. Fortfahren?':
        'Import replaces all current data. Continue?',
    'Inflation:':
        'Inflation:',
    'Jahr':
        'Year',
    'Jahr {0}':
        'Year {0}',
    'Jahresansicht':
        'Year view',
    'Jahresverlauf':
        'Year trend',
    'Jahresübersicht (mit Vorjahr)':
        'Year overview (with previous year)',
    'Jetzt buchen':
        'Book now',
    'J{0}':
        'Y{0}',
    'Jährlich':
        'Yearly',
    'Jährliche Erhöhung der Sparrate (%):':
        'Annual increase of the savings rate (%):',
    'Jährliche Vorabpauschale simulieren (statt Einmalbesteuerung am Laufzeitende)':
        'Simulate annual advance lump sum (instead of one-time taxation at the end of the term)',
    'KW':
        'CW',
    'Kapitalertragsteuer (%):':
        'Capital gains tax (%):',
    'Kategorie':
        'Category',
    'Kategorie "{0}" wirklich löschen?':
        'Really delete category "{0}"?',
    'Kategorie "{0}" wirklich löschen?\n\nAchtung: Dabei werden auch ALLE Buchungen und wiederkehrenden Vorlagen dieser Kategorie unwiderruflich gelöscht.':
        'Really delete category "{0}"?\n\nWarning: this also permanently deletes ALL bookings and recurring templates of this category.',
    'Kategorie löschen':
        'Delete category',
    'Kategorie:':
        'Category:',
    'Kategorien vergleichen':
        'Compare categories',
    'Kategorien verwalten':
        'Manage categories',
    'Kein Zieldatum':
        'No target date',
    'Keine Ausgaben in diesem Jahr.':
        'No expenses in this year.',
    'Keine Ausgaben in diesem Monat.':
        'No expenses in this month.',
    'Keine Ausgaben in diesen beiden Monaten.':
        'No expenses in these two months.',
    'Keine Ausgaben in diesen beiden Zeiträumen.':
        'No expenses in these two periods.',
    'Keine Buchungen in diesem Monat.':
        'No bookings in this month.',
    'Keine Buchungen in diesen beiden Jahren.':
        'No bookings in these two years.',
    'Keine Daten.':
        'No data.',
    'Konservativ':
        'Conservative',
    'Kontostand':
        'Balance',
    'Kontostand an diesem Tag (€):':
        'Balance on this day (€):',
    'Laufzeit (Jahre):':
        'Term (years):',
    'Läuft eine Vorlage weiter, werden ihre Buchungen automatisch für jeden Monat erzeugt, den du dir im Kalender ansiehst – unbegrenzt, bis du sie hier löschst. Tipp: Doppelklick auf eine Vorlage öffnet sie zum Bearbeiten.':
        'While a template keeps running, its bookings are generated automatically for every month you view in the calendar – indefinitely, until you delete it here. Tip: double-click a template to edit it.',
    'Läuft unbegrenzt weiter':
        'Runs indefinitely',
    'Löschen':
        'Delete',
    'Löschen (inkl. künftiger Buchungen)':
        'Delete (incl. future bookings)',
    'Maximale Sparrate (€, 0 = kein Deckel):':
        'Maximum savings rate (€, 0 = no cap):',
    'Monat gegen Vormonat':
        'Month vs. previous month',
    'Monate':
        'Months',
    'Monate (bezogen auf den gewählten Monat)':
        'Months (relative to the selected month)',
    'Monatlich':
        'Monthly',
    'Monatliche ETF-Rate übernehmen':
        'Use monthly ETF amount',
    'Monatliche Fixkosten (€):':
        'Monthly fixed costs (€):',
    'Monatliche Rate (€):':
        'Monthly amount (€):',
    'Monatsansicht':
        'Month view',
    'Monatsbudget für {0} (€):':
        'Monthly budget for {0} (€):',
    'Nach <b>{0} Jahren</b> bei <b>{1:.2f}% p.a.</b>: eingezahlt <b>{2}</b>, Endwert vor Abschluss-Steuer <b>{3}</b>, Gewinn <b>{4}</b>.\nSteuer bei (angenommenem) Verkauf: <b>{5}</b> → Endwert nach Steuern ca. <b>{6}</b>.{7}':
        'After <b>{0} years</b> at <b>{1:.2f}% p.a.</b>: paid in <b>{2}</b>, final value before closing tax <b>{3}</b>, gain <b>{4}</b>.\nTax on (assumed) sale: <b>{5}</b> → final value after tax approx. <b>{6}</b>.{7}',
    'Nach Kategorie':
        'By category',
    'Nach {0} Jahren bei {1:.2f}% p.a.: eingezahlt {2}, Endwert vor Abschluss-Steuer {3}, Gewinn {4}.\nSteuer bei (angenommenem) Verkauf: {5} → Endwert nach Steuern ca. {6}.{7}':
        'After {0} years at {1:.2f}% p.a.: paid in {2}, final value before closing tax {3}, gain {4}.\nTax on (assumed) sale: {5} → final value after tax approx. {6}.{7}',
    'Name':
        'Name',
    'Name der Vorlage:':
        'Template name:',
    'Name:':
        'Name:',
    'Netto-Einkommen (monatlich, €):':
        'Net income (monthly, €):',
    'Noch kein Kontostand hinterlegt – oben Stichtag und Betrag eintragen und speichern.':
        'No account balance set yet – enter a reference date and amount above and save.',
    'Noch keine gespeicherten Sparpläne zum Vergleichen.':
        'No saved savings plans to compare yet.',
    'Notgroschen als eigenes Unterkonto führen (z. B. Tagesgeld)':
        'Keep the emergency fund as its own sub-account (e.g. call money)',
    'Notgroschen einrichten (3–6 Monate Fixkosten)':
        'Set up emergency fund (3–6 months of fixed costs)',
    'Notgroschen-Ziel anlegen/aktualisieren':
        'Create/update emergency-fund goal',
    'Obergrenze für die Sparrate, falls sie sich durch die jährliche Erhöhung sonst unbegrenzt weiter steigern würde. 0 bedeutet: kein Deckel, die Rate wächst ungebremst weiter.':
        'Upper limit for the savings rate in case the annual increase would otherwise keep raising it indefinitely. 0 means: no cap, the rate keeps growing unchecked.',
    'Offensiv':
        'Aggressive',
    'Plutos – Das Haushaltsbuch':
        'Plutos – the household budget book',
    'Praktisch, wenn du gerade erst anfängst, für etwas zu sparen, einen Notgroschen aufzubauen oder in ETFs zu investieren: so zählt dein tatsächlich vorhandenes Geld, nicht nur das, was du seit Nutzung von Plutos gebucht hast.':
        'Handy when you are just starting to save for something, build an emergency fund or invest in ETFs: this way your actual money counts, not just what you have booked since you started using Plutos.',
    'Priorität / Ziel':
        'Priority / goal',
    'Prozentpunkte   Inflation:':
        'percentage points   Inflation:',
    'Rendite p.a.':
        'Return p.a.',
    'Risikoprofil/Anlagehorizont für den ETF-Anteil berücksichtigen (optional)':
        'Take risk profile/investment horizon into account for the ETF share (optional)',
    'Risikoprofil:':
        'Risk profile:',
    'Rückgängig':
        'Undo',
    'Schließen':
        'Close',
    'Solidaritätszuschlag (%):':
        'Solidarity surcharge (%):',
    'Sparerpauschbetrag (€/Jahr):':
        "Saver's allowance (€/year):",
    'Sparplan':
        'Savings plan',
    'Sparrate':
        'Savings rate',
    'Sparziel hinzufügen':
        'Add savings goal',
    'Sparziele':
        'Savings goals',
    'Speichern':
        'Save',
    'Start':
        'Start',
    'Startdatum (TT.MM.JJJJ):':
        'Start date (DD.MM.YYYY):',
    'Startdatum:':
        'Start date:',
    'Startkapital (€):':
        'Starting capital (€):',
    'Startkapital-Anteile als Fortschritt vormerken':
        'Note starting-capital shares as progress',
    'Steuerfreibetrag auf Kapitalerträge: 1.000 € pro Jahr bei Einzelveranlagung, 2.000 € bei Zusammenveranlagung (Ehepaare, Stand 2023).':
        'Tax-free allowance on capital gains: €1,000 per year for single filers, €2,000 for joint filers (married couples, as of 2023).',
    'Steuerfreibetrag auf Kapitalerträge: 1.000 € pro Jahr bei Einzelveranlagung, 2.000 € bei Zusammenveranlagung (Ehepaare, Stand 2023). Wird hier nur einmalig (ohne Vorabpauschale) bzw. jährlich (mit Vorabpauschale) angesetzt – in der Realität ist er über einen Freistellungsauftrag auf mehrere Banken/Depots aufteilbar.':
        'Tax-free allowance on capital gains: €1,000 per year for single filers, €2,000 for joint filers (married couples, as of 2023). Applied here only once (without advance lump sum) or annually (with advance lump sum) – in reality it can be split across several banks/brokerage accounts via an exemption order.',
    'Stichtag (TT.MM.JJJJ):':
        'Reference date (DD.MM.YYYY):',
    'Stichtag:':
        'Reference date:',
    'Suche':
        'Search',
    'Suchen in Beschreibung und Kategorie …':
        'Search in description and category …',
    'Summe {0} (inkl. geplanter Buchungen): {1} · Ø pro Monat bisher: {2} · teuerster Monat: {3} ({4}). Rote Balken liegen über 120 % des Durchschnitts.':
        'Total {0} (incl. planned bookings): {1} · Avg. per month so far: {2} · most expensive month: {3} ({4}). Red bars are above 120 % of the average.',
    'Szenario':
        'Scenario',
    'TT.MM.JJJJ':
        'DD.MM.YYYY',
    'Teilfreistellung (%):':
        'Partial exemption (%):',
    'Tipp: Doppelklick auf eine Buchung öffnet sie zum Bearbeiten.':
        'Tip: double-click a booking to open it for editing.',
    'Trend – letzte':
        'Trend – last',
    'Verbleibend':
        'Remaining',
    'Vergleich gespeicherter Sparpläne (Wertentwicklung, vor Steuern):':
        'Comparison of saved savings plans (value development, before tax):',
    'Vollständiges Backup (JSON) – enthält alle Buchungen, Vorlagen, Budgets, Sparziele, ETF-Pläne und Kategorien (inkl. Icons). Zum Sichern oder Übertragen auf einen anderen Rechner mit diesem Programm.':
        'Full backup (JSON) – contains all bookings, templates, budgets, savings goals, ETF plans and categories (incl. icons). For saving or transferring to another computer running this program.',
    'Vollständiges Backup (JSON) – enthält alle Buchungen, Vorlagen, Budgets, Sparziele, ETF-Pläne und Kategorien.':
        'Full backup (JSON) – contains all bookings, templates, budgets, savings goals, ETF plans and categories.',
    'Vorbelegt aus deinen laufenden wiederkehrenden Ausgaben-Vorlagen (Miete, Versicherungen, …). Frei anpassbar, falls nicht alle Fixkosten als wiederkehrende Buchung erfasst sind.':
        'Pre-filled from your running recurring-expense templates (rent, insurance, …). Freely adjustable if not all fixed costs are recorded as recurring bookings.',
    'Vorbelegt aus deinen laufenden wiederkehrenden Ausgaben-Vorlagen (Miete, Versicherungen, …). Frei anpassbar, falls nicht alle Fixkosten als wiederkehrende Buchung erfasst sind. Üblich sind 3–6 Monate: eher 3 bei sicherem Einkommen (z. B. Beamte), eher 6 bei unsicherem Einkommen (z. B. Selbstständigkeit).':
        'Pre-filled from your running recurring-expense templates (rent, insurance, …). Freely adjustable if not all fixed costs are recorded as recurring bookings. 3–6 months is typical: rather 3 with secure income (e.g. civil servants), rather 6 with uncertain income (e.g. self-employment).',
    'Vorlage löschen':
        'Delete template',
    'Weitere Sparziele einbeziehen (Priorität siehe Sparziele-Tab)':
        'Include further savings goals (priority: see Savings goals tab)',
    'Wert':
        'Value',
    'Wichtig: Ohne diese Buchung bleibt dein Kontostand oben unverändert, obwohl die Sparziele-Fortschritte steigen – dasselbe Geld würde dir beim nächsten Mal fälschlich erneut als Startkapital angeboten. Häkchen nur entfernen, wenn das eingegebene Startkapital NICHT aus deinem hinterlegten Kontostand stammt (z. B. separates Erbe/Depot, das dort nicht mitgezählt wird).':
        'Important: without this booking your balance above stays unchanged although the savings-goal progress increases – the same money would wrongly be offered again as starting capital next time. Only uncheck if the entered starting capital does NOT come from your stored balance (e.g. a separate inheritance/brokerage account that is not counted there).',
    'Wie viel Wertschwankung (und damit Verlustrisiko) du bereit bist einzugehen, um langfristig höhere Renditechancen zu haben. Konservativ = mehr Sicherheitsreserve, weniger ETF-Anteil; offensiv = mehr ETF-Anteil, mehr Schwankung.':
        'How much price fluctuation (and thus risk of loss) you are willing to accept for better long-term return prospects. Conservative = more safety reserve, smaller ETF share; aggressive = larger ETF share, more fluctuation.',
    'Wie viele Jahre das Geld voraussichtlich investiert bleibt, bevor es gebraucht wird. Kurzer Horizont = höheres Risiko, dass ein Kurseinbruch sich nicht mehr erholt, bevor das Geld gebraucht wird – daher bei kurzem Horizont ein kleinerer ETF-Anteil.':
        'How many years the money is expected to stay invested before it is needed. A short horizon = higher risk that a price slump will not recover before the money is needed – hence a smaller ETF share for a short horizon.',
    'Wie viele Monate an Fixkosten der Notgroschen abdecken soll – eine Reserve für unerwartete Ausgaben oder Einkommensausfälle (z. B. Jobverlust, Reparaturen). 3 Monate gelten als absolutes Minimum, 6 Monate als komfortabel; bei unsicherem Einkommen (Selbstständigkeit) eher mehr.':
        'How many months of fixed costs the emergency fund should cover – a reserve for unexpected expenses or loss of income (e.g. job loss, repairs). 3 months is considered the absolute minimum, 6 months comfortable; with uncertain income (self-employment) rather more.',
    'Wiederk.':
        'Recurr.',
    'Wiederkehrende Buchung':
        'Recurring booking',
    'Wiederkehrende Vorlage bearbeiten':
        'Edit recurring template',
    'Wiederkehrende Vorlage löschen?':
        'Delete recurring template?',
    'Wiederkehrende Vorlagen':
        'Recurring templates',
    'Wiederkehrende Vorlagen verwalten':
        'Manage recurring templates',
    'Wochenansicht':
        'Week view',
    'Wöchentlich':
        'Weekly',
    'Zeigt, wie stark das Ergebnis streuen kann, wenn die Rendite besser oder schlechter ausfällt als angenommen. „Kaufkraftbereinigt“ zieht die Inflation ab und gibt den Endwert nach Steuern in heutiger Kaufkraft an. Das sind Rechenbeispiele, keine Prognose und keine Anlageempfehlung.':
        "Shows how widely the result can scatter if the return turns out better or worse than assumed. “Real terms” deducts inflation and states the final value after tax in today's purchasing power. These are calculation examples, not a forecast and not investment advice.",
    'Zeitraum:':
        'Period:',
    'Ziel hinzufügen':
        'Add goal',
    'Ziel löschen':
        'Delete goal',
    'Ziel: Monate an Fixkosten:':
        'Goal: months of fixed costs:',
    'Zielbetrag':
        'Target amount',
    'Zielbetrag (€):':
        'Target amount (€):',
    'Zielbetrag bei {0} Monaten Fixkosten: <b>{1}</b>\n{2}':
        'Target amount for {0} months of fixed costs: <b>{1}</b>\n{2}',
    'Zielbetrag bei {0} Monaten Fixkosten: {1}\n{2}':
        'Target amount for {0} months of fixed costs: {1}\n{2}',
    'Zieldatum':
        'Target date',
    'Zieldatum (TT.MM.JJJJ, optional):':
        'Target date (DD.MM.YYYY, optional):',
    'Zieldatum:':
        'Target date:',
    'Zinssatz, den das Bundesfinanzministerium jährlich für die Vorabpauschale-Berechnung festlegt (orientiert sich an langfristigen Bundesanleihen). Ändert sich jährlich – der voreingestellte Wert ist nur ein Richtwert, aktuellen Wert bei Bedarf nachschlagen.':
        'Interest rate that the German Federal Ministry of Finance sets annually for the advance-lump-sum calculation (based on long-term federal bonds). Changes every year – the preset value is only a guide, look up the current value if needed.',
    'Zinssatz, den das Bundesfinanzministerium jährlich für die Vorabpauschale-Berechnung festlegt (orientiert sich an langfristigen Bundesanleihen). Ändert sich jährlich – der voreingestellte Wert ist nur ein Richtwert.':
        'Interest rate that the German Federal Ministry of Finance sets annually for the advance-lump-sum calculation (based on long-term federal bonds). Changes every year – the preset value is only a guide.',
    'Zukünftige (heute oder später datierte) Buchungen dieser Vorlage werden dabei immer entfernt.':
        'Future bookings of this template (today or later) are always removed.',
    'Zuletzt gelöschte Buchung wiederherstellen (Strg+Z)':
        'Restore the last deleted booking (Ctrl+Z)',
    'Zuschlag von 5,5 % auf die Kapitalertragsteuer (nicht auf den Gewinn selbst) – gesetzlich vorgegeben, in der Regel nicht anzupassen.':
        'Surcharge of 5.5 % on the capital gains tax (not on the gain itself) – set by law, normally not to be changed.',
    'Zuschlag von 5,5 % auf die Kapitalertragsteuer (nicht auf den Gewinn selbst) – gesetzlich vorgegeben.':
        'Surcharge of 5.5 % on the capital gains tax (not on the gain itself) – set by law.',
    'aktuell ausgewählt':
        'currently selected',
    'auch geplante (zukünftige) Buchungen':
        'also planned (future) bookings',
    'bis':
        'to',
    'egal':
        'any',
    'leer = läuft unbegrenzt weiter':
        'empty = runs indefinitely',
    'nach Steuern, heutige Kaufkraft':
        "after tax, today's purchasing power",
    'z. B. 31.12.2027':
        'e.g. 31.12.2027',
    '{0}\nEinnahmen: {1}\nAusgaben: {2}\nSaldo: {3}{4}':
        '{0}\nIncome: {1}\nExpenses: {2}\nBalance: {3}{4}',
    '{0} gegen {1}':
        '{0} vs. {1}',
    'Änderungen auch auf bereits vergangene Buchungen anwenden (überschreibt deren bisherige Werte rückwirkend)':
        'Also apply changes to past bookings (retroactively overwrites their previous values)',
    'Änderungen wirken standardmäßig nur auf zukünftige Buchungen (ab heute) – bereits vergangene bleiben als historischer Stand unverändert (z. B. sinnvoll bei einer Gehaltserhöhung: alte Monate zeigen weiterhin den alten Betrag).':
        'By default changes only affect future bookings (from today) – past ones remain unchanged as a historical record (useful e.g. for a raise: old months still show the old amount).',
    'Ø {0}':
        'Ø {0}',
    '„{0}“ gebucht ({1}).':
        '“{0}” booked ({1}).',
    '€ (0 = egal)':
        '€ (0 = any)',
    '▲ Nach oben':
        '▲ Move up',
    '▼ Nach unten':
        '▼ Move down',
    '🟩 Einnahmen   🟥 Ausgaben':
        '🟩 Income   🟥 Expenses',
    '\nDas Budget ist um {0} überschritten.':
        '\nThe budget is exceeded by {0}.',
    '\n… und {0} weitere.':
        '\n… and {0} more.',
    '  → ETF-Sparplan: <b>{0}</b>/Monat, <b>{1}</b> Startkapital':
        '  → ETF savings plan: <b>{0}</b>/month, <b>{1}</b> starting capital',
    '  → ETF-Sparplan: {0}/Monat, {1} Startkapital':
        '  → ETF savings plan: {0}/month, {1} starting capital',
    '  → Sicherheitsreserve (z. B. Tagesgeld): <b>{0}</b>/Monat, <b>{1}</b> Startkapital':
        '  → Safety reserve (e.g. call money): <b>{0}</b>/month, <b>{1}</b> starting capital',
    '  → Sicherheitsreserve (z. B. Tagesgeld): {0}/Monat, {1} Startkapital':
        '  → Safety reserve (e.g. call money): {0}/month, {1} starting capital',
    ' Hinweis: Bei laufenden Jahren sind geplante, noch nicht erreichte Monate blass dargestellt und in den Summen enthalten.':
        ' Note: for the current year, planned months not yet reached are shown faded and included in the totals.',
    ' Während der Laufzeit wurden bereits <b>{0}</b> Steuern auf Vorabpauschalen gezahlt (im Endwert schon berücksichtigt); davon <b>{1}</b> Gewinn wurden bei der Steuer am Ende angerechnet.':
        ' During the term, <b>{0}</b> of tax on advance lump sums has already been paid (already included in the final value); of that, <b>{1}</b> of gain was credited against the tax at the end.',
    ' Während der Laufzeit wurden bereits {0} Steuern auf Vorabpauschalen gezahlt (im Endwert schon berücksichtigt); davon {1} Gewinn wurden bei der Steuer am Ende angerechnet.':
        ' During the term, {0} of tax on advance lump sums has already been paid (already included in the final value); of that, {1} of gain was credited against the tax at the end.',
    ' · nur die neuesten 2000 Treffer werden angezeigt – Filter enger setzen':
        ' · only the newest 2000 hits are shown – narrow the filter',
    ', ca. {0} Monate bei diesem Tempo':
        ', approx. {0} months at this pace',
    ', reicht mit aktuellem Tempo noch nicht':
        ', not enough yet at the current pace',
    ', {0} bereits vorhanden (nicht doppelt angelegt)':
        ', {0} already existed (not created twice)',
    ', {0} übersprungen':
        ', {0} skipped',
    'Aktueller Kontostand (berechnet): {0}':
        'Current balance (calculated): {0}',
    'Ausgaben {0}{1}':
        'Expenses {0}{1}',
    'Bestehendes Sparziel „Notgroschen“: {0} von aktuell {1} angespart.':
        'Existing savings goal “Emergency fund”: {0} of currently {1} saved.',
    'Buchung bearbeiten':
        'Edit booking',
    'Budget „{0}“ ({1}/{2}): {3} von {4} ({5:.0f} %).':
        'Budget “{0}” ({1}/{2}): {3} of {4} ({5:.0f} %).',
    'Dieser Monat':
        'This month',
    'Dieses Jahr':
        'This year',
    'Einnahmen {0}{1}':
        'Income {0}{1}',
    'Girokonto: {0}\nNotgroschen-Unterkonto: {1}\nGesamt: {2}':
        'Checking account: {0}\nEmergency-fund sub-account: {1}\nTotal: {2}',
    'Hinweis: Simuliert die jährliche Vorabpauschale (Basisertrag = Wert zu Jahresbeginn × Basiszins × 70 %, gedeckelt auf den tatsächlichen Wertzuwachs). Der Sparerpauschbetrag steht dabei JÄHRLICH neu zur Verfügung. Bereits versteuerte Beträge werden bei der Steuer am Laufzeitende angerechnet (keine Doppelbesteuerung). Kirchensteuer bleibt unberücksichtigt.':
        "Note: simulates the annual advance lump sum (base income = value at start of year × base rate × 70 %, capped at the actual gain in value). The saver's allowance is available anew EVERY year. Amounts already taxed are credited against the tax at the end of the term (no double taxation). Church tax is not taken into account.",
    'Hinweis: Vereinfachte Rechnung ohne jährliche Vorabpauschale – Steuer wird pauschal auf den Gesamtgewinn am Laufzeitende angesetzt, mit dem Sparerpauschbetrag nur EINMALIG am Ende. Kirchensteuer bleibt unberücksichtigt.':
        "Note: simplified calculation without annual advance lump sum – tax is applied as a flat rate on the total gain at the end of the term, with the saver's allowance only ONCE at the end. Church tax is not taken into account.",
    'Hinweis: Vereinfachte Rechnung ohne jährliche Vorabpauschale – Steuer wird pauschal auf den Gesamtgewinn am Laufzeitende angesetzt, mit dem Sparerpauschbetrag nur EINMALIG am Ende. Kirchensteuer bleibt unberücksichtigt. Standardwerte: 30 % Teilfreistellung für Aktienfonds-ETFs, 25 % Kapitalertragsteuer, 5,5 % Soli, 1.000 € Sparerpauschbetrag (Einzelveranlagung).':
        "Note: simplified calculation without annual advance lump sum – tax is applied as a flat rate on the total gain at the end of the term, with the saver's allowance only ONCE at the end. Church tax is not taken into account. Defaults: 30 % partial exemption for equity ETFs, 25 % capital gains tax, 5.5 % solidarity surcharge, €1,000 saver's allowance (single filer).",
    'Kategorie bearbeiten':
        'Edit category',
    'Kategorie hinzufügen':
        'Add category',
    'Keine Buchungen an diesem Tag.':
        'No bookings on this day.',
    'Letzte 3 Monate':
        'Last 3 months',
    'Letztes Jahr':
        'Last year',
    'Lücke bleibt: {0}{1}':
        'Gap remains: {0}{1}',
    'Monatlich verfügbar (Netto abzüglich Fixkosten von {0} und Freizeitbudget von {1}): <b>{2}</b>':
        'Monthly available (net minus fixed costs of {0} and leisure budget of {1}): <b>{2}</b>',
    'Monatlich verfügbar (Netto abzüglich Fixkosten von {0} und Freizeitbudget von {1}): {2}':
        'Monthly available (net minus fixed costs of {0} and leisure budget of {1}): {2}',
    'Noch kein Sparziel „Notgroschen“ angelegt.':
        'No savings goal “Emergency fund” created yet.',
    'Noch keine Vorlagen. Wähle in der Buchungsliste eine Buchung und klicke auf „Als Vorlage speichern“.':
        'No templates yet. Select a booking in the list and click “Save as template”.',
    'Rest zum Investieren (z. B. ETF-Sparplan): <b>{0}</b>/Monat, <b>{1}</b> Startkapital':
        'Remainder to invest (e.g. ETF savings plan): <b>{0}</b>/month, <b>{1}</b> starting capital',
    'Rest zum Investieren (z. B. ETF-Sparplan): {0}/Monat, {1} Startkapital':
        'Remainder to invest (e.g. ETF savings plan): {0}/month, {1} starting capital',
    'Rest zum Investieren – bei {0} Jahren Horizont, Profil „{1}“: empfohlener ETF-Anteil <b>{2}%</b>, Rest als Sicherheitsreserve:':
        'Remainder to invest – with a {0}-year horizon, profile “{1}”: recommended ETF share <b>{2}%</b>, remainder as safety reserve:',
    'Rest zum Investieren – bei {0} Jahren Horizont, Profil „{1}“: empfohlener ETF-Anteil {2}%, Rest als Sicherheitsreserve:':
        'Remainder to invest – with a {0}-year horizon, profile “{1}”: recommended ETF share {2}%, remainder as safety reserve:',
    'läuft weiter':
        'runs on',
    'wird damit voll gedeckt':
        'will be fully covered',
    '{0}\nEinnahmen: {1}\nAusgaben: {2}\nSaldo: {3}':
        '{0}\nIncome: {1}\nExpenses: {2}\nBalance: {3}',
    '{0} ({1} Jahre, {2})':
        '{0} ({1} years, {2})',
    '{0} Buchung(en) importiert':
        '{0} booking(s) imported',
    '{0} Treffer · Einnahmen {1} · Ausgaben {2} · Saldo {3}':
        '{0} hits · Income {1} · Expenses {2} · Balance {3}',
    'Übrig/Gespart':
        'Left over/Saved',
    '— kein Budget —':
        '— no budget —',
    '• <b>{0}</b> (Ziel: {1}, bereits {2} vorhanden): {3} aus Startkapital, {4}/Monat – {5}':
        '• <b>{0}</b> (goal: {1}, {2} already available): {3} from starting capital, {4}/month – {5}',
    '• {0} (Ziel: {1}, bereits {2} vorhanden): {3} aus Startkapital, {4}/Monat – {5}':
        '• {0} (goal: {1}, {2} already available): {3} from starting capital, {4}/month – {5}',
    'Alle':
        'All',
    'Eigener Zeitraum':
        'Custom period',
    'Zeile {0}: Datum oder Betrag nicht lesbar, übersprungen.':
        'Row {0}: date or amount unreadable, skipped.',
    '\nDie 80-%-Marke ist erreicht.':
        '\nThe 80 % mark has been reached.',
    ' (Vorjahr {0:.0f} %)':
        ' (previous year {0:.0f} %)',
    ' (Vorjahr {0}, {1}{2} / {3}{4:.0f} %)':
        ' (previous year {0}, {1}{2} / {3}{4:.0f} %)',
    ' (Vorjahr: –)':
        ' (previous year: –)',
    '+{0} (neu)':
        '+{0} (new)',
    'CSV-Import':
        'CSV import',
    'Fehlbetrag':
        'Shortfall',
    'Gespart {0} (Vorjahr {1})':
        'Saved {0} (previous year {1})',
    'Sparquote {0:.0f} %':
        'Savings rate {0:.0f} %',
    'Startkapital: <b>{0}</b>':
        'Starting capital: <b>{0}</b>',
    'Startkapital: {0}':
        'Starting capital: {0}',
    'Vorlage':
        'Template',
    'bereits voll gedeckt':
        'already fully covered',
    'Alle ansehen':
        'View all',
    'Ausgabentempo':
        'Spending pace',
    'Berechnet bis heute':
        'Calculated up to today',
    'Bis Monatsende geplant: {0} Ausgaben':
        'Planned until month end: {0} in expenses',
    'Budgets im Monat':
        'Budgets this month',
    'Darstellung:':
        'Appearance:',
    'Das Haushaltsbuch':
        'The household book',
    'Die Darstellung wird nach einem Neustart vollständig übernommen.':
        'The appearance is fully applied after a restart.',
    'Dunkel':
        'Dark',
    'Einnahmen {0} · Ausgaben {1}':
        'Income {0} · Expenses {1}',
    'Gesamtvermögen':
        'Total assets',
    'Girokonto {0} · Notgroschen {1}':
        'Checking account {0} · Emergency fund {1}',
    'Hell':
        'Light',
    'In der Finanzplanung einrichten':
        'Set up in Financial planning',
    'Kontostand in der Finanzplanung hinterlegen':
        'Enter your balance under Financial planning',
    'Letzte 6 Monate':
        'Last 6 months',
    'Letzte Buchungen':
        'Recent bookings',
    'Noch keine Buchungen.':
        'No bookings yet.',
    'Noch keine Budgets für diesen Monat.':
        'No budgets for this month yet.',
    'Noch keine Sparziele angelegt.':
        'No savings goals yet.',
    'Noch nicht eingerichtet':
        'Not set up yet',
    'Notgroschen':
        'Emergency fund',
    'Saldo im {0}':
        'Balance in {0}',
    'Sobald Budgets gesetzt sind oder Buchungen aus Vormonaten vorliegen, zeigt Plutos hier, ob du im Rahmen bleibst.':
        'Once budgets are set or earlier months have bookings, Plutos shows here whether you are on track.',
    'Sparziel anlegen':
        'Create savings goal',
    'Tag {0} von {1}: {2} % des Monats sind vorbei, {3} % {4} ausgegeben.':
        'Day {0} of {1}: {2} % of the month is over, {3} % {4} spent.',
    'Wie das System':
        'Same as system',
    'deines Budgets':
        'of your budget',
    'eines üblichen Monats':
        'of a typical month',
    'heute':
        'today',
    'im Rahmen':
        'on track',
    'schneller als der Monat':
        'faster than the month',
    'von {0} · {1} %':
        'of {0} · {1} %',
    '{0} von {1}':
        '{0} of {1}',
    'Übersicht':
        'Overview',
    'über dem Rahmen':
        'over the limit',
    'Tabelle (CSV)':
        'Spreadsheet (CSV)',
    'Sicherung':
        'Backup',
    'Darstellung':
        'Appearance',
    'Budgets gelten für den im Buchungen-Tab im Kalender sichtbaren Monat. Ein Budget läuft ab dem Monat, für den du es setzt, automatisch weiter (↺ = übernommen), bis du es änderst oder beendest.':
        'Budgets apply to the month shown in the calendar on the Bookings tab. A budget runs on automatically from the month you set it (↺ = carried over) until you change or end it.',
    'Budget beenden':
        'End budget',
    'Beendet das Budget der markierten Kategorie ab dem angezeigten Monat; frühere Monate bleiben unverändert.':
        'Ends the budget of the selected category from the month shown; earlier months stay unchanged.',
    'Budgets im Jahr':
        'Budgets over the year',
    'Tags':
        'Tags',
    'Alle Jahre':
        'All years',
    'Tag':
        'Tag',
    'Saldo':
        'Balance',
    'Ausblenden':
        'Dismiss',
    'Bitte zuerst eine Kategorie markieren.':
        'Please select a category first.',
    'Für diese Kategorie gilt in diesem Monat kein Budget.':
        'This category has no budget in this month.',
    '× drüber':
        '× over',
    '× drunter':
        '× under',
    'Summe drüber':
        'Total over',
    'Summe drunter':
        'Total under',
    'Pro Monat ist angegeben, wie viel Euro du über (+) oder unter (−) dem Budget lagst. Gezählt werden nur abgeschlossene Monate mit geltendem Budget; der laufende Monat ist kursiv und zählt noch nicht mit. „Saldo“ positiv = insgesamt mehr ausgegeben als budgetiert.':
        'Each month shows how many euros you were over (+) or under (−) the budget. Only completed months with an active budget are counted; the current month is in italics and does not count yet. A positive “Balance” means you spent more than budgeted overall.',
    'Für dieses Jahr gibt es noch keine Budgets. Lege sie im Tab „Budgets“ an.':
        'There are no budgets for this year yet. Create them on the “Budgets” tab.',
    'alle Jahre':
        'all years',
    'Noch keine Buchungen mit Tags. Beim Anlegen oder Bearbeiten einer Buchung kannst du Tags wie „Urlaub“ eintragen; unabhängig von den Kategorien siehst du hier, was sie insgesamt gekostet haben.':
        'No bookings with tags yet. When adding or editing a booking you can enter tags such as “Holiday”; independent of categories, this shows what they cost in total.',
    'Monatsabschluss {0}':
        'Month in review: {0}',
    'Gespart {0}':
        'Saved {0}',
    'Budgets: {0} von {1} eingehalten':
        'Budgets: {0} of {1} kept',
    'Ausgaben {0}{1:.0f} % gegenüber dem Vormonat':
        'Expenses {0}{1:.0f} % compared with the previous month',
    'Größte Ausgabe: {0} {1} ({2}, {3:.0f} %)':
        'Biggest expense: {0} {1} ({2}, {3:.0f} %)',
    'Budget {0}, ausgegeben {1}':
        'Budget {0}, spent {1}',
    'Monat läuft noch, zählt noch nicht mit':
        'month still running, not counted yet',
    'drüber: {0}':
        'over: {0}',
    'Übernommen aus {0}':
        'Carried over from {0}',
    'z. B. Urlaub, Geschenk (mit Komma trennen)':
        'e.g. Holiday, Gift (separate with commas)',
    'Das Budget gilt ab diesem Monat und läuft danach automatisch weiter, bis du es änderst oder beendest. Frühere Monate bleiben unverändert.':
        'The budget applies from this month and then continues automatically until you change or end it. Earlier months stay unchanged.',
    'Tags:':
        'Tags:',
    'Monatsbudget ab {0} (€):':
        'Monthly budget from {0} (€):',
    '{0} {1}: Budget überschritten ({2} von {3})':
        '{0} {1}: budget exceeded ({2} of {3})',
    '{0} {1}: {2:.0f} % des Budgets verbraucht ({3} von {4})':
        '{0} {1}: {2:.0f} % of the budget used ({3} of {4})',
    'Sparziel „{0}“: Zieldatum {1} ist überschritten, es fehlen noch {2}':
        'Savings goal “{0}”: target date {1} has passed, {2} still missing',
    'Sparziel „{0}“: Zieldatum {1}, es fehlen noch {2}':
        'Savings goal “{0}”: target date {1}, {2} still missing',
    'Fällig am {0}: {1} {2} ({3})':
        'Due on {0}: {1} {2} ({3})',
    '… und {0} weitere':
        '… and {0} more',
    'Erinnerungen':
        'Reminders',
    '{0} {1}: Budget ausgeschöpft ({2} von {3})':
        '{0} {1}: budget used up ({2} of {3})',
    'Budget ausgeschöpft':
        'Budget used up',
    '\nDas Budget ist damit vollständig ausgeschöpft.':
        '\nThe budget is now fully used up.',
    ' (ca. {0} Monate bei diesem Tempo)':
        ' (about {0} months at this pace)',
    'Rest zum Investieren: aktuell {0}, weil noch nicht alle Sparziele (z. B. der Notgroschen) angespart sind.':
        'Left to invest: currently {0}, because not all savings goals (e.g. the emergency fund) have been saved up yet.',
    'Sobald sie gedeckt sind{0}, könntest du die folgenden Beträge investieren:':
        'Once they are covered{0}, you could invest the following amounts:',
    '  → ETF-Sparplan: {0}/Monat (empfohlener ETF-Anteil {1}% bei {2} Jahren Horizont, Profil „{3}“)':
        '  → ETF savings plan: {0}/month (recommended ETF share {1}% for a {2}-year horizon, profile “{3}”)',
    '  → Sicherheitsreserve (z. B. Tagesgeld): {0}/Monat':
        '  → Safety reserve (e.g. savings account): {0}/month',
    '  → z. B. ETF-Sparplan: {0}/Monat':
        '  → e.g. ETF savings plan: {0}/month',
    '  → ETF-Sparplan: <b>{0}</b>/Monat (empfohlener ETF-Anteil {1}% bei {2} Jahren Horizont, Profil „{3}“)':
        '  → ETF savings plan: <b>{0}</b>/month (recommended ETF share {1}% for a {2}-year horizon, profile “{3}”)',
    '  → Sicherheitsreserve (z. B. Tagesgeld): <b>{0}</b>/Monat':
        '  → Safety reserve (e.g. savings account): <b>{0}</b>/month',
    '  → z. B. ETF-Sparplan: <b>{0}</b>/Monat':
        '  → e.g. ETF savings plan: <b>{0}</b>/month',
    'Budget-Erinnerungen':
        'Budget reminders',
    'Für abgehakte Budgets zeigt die Übersicht Erinnerungen an (ab 80 % verbraucht). Nicht abgehakte Budgets bleiben still.':
        'The overview shows reminders for checked budgets (from 80 % used). Unchecked budgets stay quiet.',
    'Noch keine Budgets gesetzt.':
        'No budgets set yet.',
    'Für dieses Budget nicht mehr erinnern':
        'Stop reminding me about this budget',
    'Weniger anzeigen':
        'Show less',
    'Erinnerungen anpassen…':
        'Adjust reminders…',
    'Erinnerungen…':
        'Reminders…',
    'Festlegen, für welche Budgets die Übersicht erinnert':
        'Choose which budgets the overview reminds you about',
    'Stumm schalten':
        'Mute',
    'Synchronisation & Inbox':
        'Synchronization & inbox',
    'Mit einem Sync-Ordner (z. B. per Syncthing) kannst du Plutos auf mehreren Geräten nutzen: Beim Beenden legt Plutos einen Snapshot der Datenbank dort ab; beim Start wird ein neuerer Stand eines anderen Geräts zum Laden angeboten. Wichtig: Es gewinnt immer ein ganzer Stand – bitte nicht auf zwei Geräten gleichzeitig arbeiten.':
        'With a sync folder (e.g. via Syncthing) you can use Plutos on several devices: on exit Plutos stores a snapshot of the database there; on start a newer state from another device is offered for loading. Important: a whole state always wins – please do not work on two devices at the same time.',
    'Sync-Ordner:':
        'Sync folder:',
    'Wählen…':
        'Choose…',
    'Gerätename:':
        'Device name:',
    'Snapshot jetzt schreiben':
        'Write snapshot now',
    'Nach neuerem Stand suchen':
        'Check for newer state',
    'Inbox: Buchungen vom Handy (z. B. Textdateien per KDE Connect) werden hier eingelesen und zu Buchungen. Eine Zeile pro Buchung: Betrag;Kategorie;Beschreibung;Tags;Datum – alles ab der Beschreibung ist optional. Auch .json-Dateien werden gelesen.':
        'Inbox: bookings from your phone (e.g. text files via KDE Connect) are read here and turned into bookings. One line per booking: amount;category;description;tags;date – everything after the description is optional. .json files are read as well.',
    'Inbox-Ordner:':
        'Inbox folder:',
    'leer = Unterordner „inbox“ im Sync-Ordner':
        'empty = subfolder “inbox” in the sync folder',
    'Inbox beim Start automatisch einlesen':
        'Import inbox automatically on start',
    'Inbox jetzt einlesen':
        'Import inbox now',
    'Ordner für den Sync wählen':
        'Choose sync folder',
    'Inbox-Ordner wählen':
        'Choose inbox folder',
    'Neuerer Stand gefunden':
        'Newer state found',
    'Auf „{0}“ gibt es einen neueren Stand ({1} Buchungen, gespeichert {2}).\n\nJetzt laden? Dein jetziger Stand wird vorher gesichert (Ordner: {3}).':
        'There is a newer state on “{0}” ({1} bookings, saved {2}).\n\nLoad it now? Your current state is backed up first (folder: {3}).',
    'Laden':
        'Load',
    'Diese Version ignorieren':
        'Ignore this version',
    'Später':
        'Later',
    'Stand von „{0}“ geladen. Vorherige Daten gesichert: {1}':
        'State from “{0}” loaded. Previous data backed up: {1}',
    'Laden fehlgeschlagen: {0}':
        'Loading failed: {0}',
    'Kein Sync-Ordner eingestellt.':
        'No sync folder set.',
    'Snapshot geschrieben: {0}':
        'Snapshot written: {0}',
    'Fehler: {0}':
        'Error: {0}',
    'Es gibt einen neueren Stand von „{0}“ ({1} Buchungen, gespeichert {2}). Er wird beim nächsten Start von Plutos zum Laden angeboten.':
        'There is a newer state from “{0}” ({1} bookings, saved {2}). It will be offered for loading the next time Plutos starts.',
    'Kein neuerer Stand anderer Geräte gefunden.':
        'No newer state from other devices found.',
    'Kein Inbox-Ordner eingestellt.':
        'No inbox folder set.',
    'Keine neuen Inbox-Dateien.':
        'No new inbox files.',
    '{0} Buchung(en) aus {1} Datei(en) importiert.':
        '{0} booking(s) imported from {1} file(s).',
    'Fehlerhafte Dateien ({0}): {1} – sie liegen im Unterordner „fehler“.':
        'Faulty files ({0}): {1} – they are in the subfolder “fehler”.',
    'Verarbeitete Dateien löschen nach (Tagen, 0 = nie):':
        'Delete processed files after (days, 0 = never):',
    '(Standard)':
        '(default)',
    'Am {0} gibt es schon eine Buchung über {1} ({2}).\n\nTrotzdem speichern?':
        'There is already a booking of {1} on {0} ({2}).\n\nSave anyway?',
    'Anzeigen':
        'Show',
    'Ausgaben {0}{1:.0f} % gegenüber {2}':
        'Expenses {0}{1:.0f} % compared to {2}',
    'Ausgewählte löschen':
        'Delete selected',
    'Beim Start nach einer neuen Version suchen (fragt nur GitHub ab, sendet keine Daten)':
        'Check for a new version on start (only queries GitHub, sends no data)',
    'Bester Sparmonat: {0} ({1})':
        'Best saving month: {0} ({1})',
    'Diese Version überspringen':
        'Skip this version',
    'Durchschnittliche Ausgaben pro Monat: {0}':
        'Average expenses per month: {0}',
    'Für eine Umbuchung brauchst du mindestens zwei Konten.':
        'A transfer needs at least two accounts.',
    'Für {0} gibt es keine Buchungen.':
        'There are no bookings for {0}.',
    'Gesamt: <b>{0}</b>':
        'Total: <b>{0}</b>',
    'Gesamt: {0}':
        'Total: {0}',
    'Größte Ausgaben: {0}':
        'Biggest expenses: {0}',
    'Guthaben am Stichtag (€):':
        'Balance on the reference date (€):',
    'Hinweis':
        'Note',
    'Importierte Buchungen':
        'Imported bookings',
    'In Sparziele eingezahlt: {0}':
        'Paid into savings goals: {0}',
    'Installierte Version: {0}':
        'Installed version: {0}',
    'Jahresabschluss':
        'Year summary',
    'Jahresabschluss {0}':
        'Year summary {0}',
    'Konten':
        'Accounts',
    'Konten verwalten':
        'Manage accounts',
    'Konten verwalten…':
        'Manage accounts…',
    'Konto bearbeiten':
        'Edit account',
    'Konto hinzufügen':
        'Add account',
    'Konto:':
        'Account:',
    'Letzte Umbuchungen':
        'Recent transfers',
    'Markierte Zeilen haben am selben Tag einen anderen Eintrag mit demselben Betrag – mögliche Duplikate. Wähle Buchungen aus und lösche sie, wenn sie doppelt sind.':
        'Highlighted rows have another entry with the same amount on the same day – possible duplicates. Select bookings and delete them if they are duplicates.',
    'Mögliches Duplikat':
        'Possible duplicate',
    'Nach:':
        'To:',
    'Neu aus der Inbox':
        'New from the inbox',
    'Neue Version verfügbar':
        'New version available',
    'Notgroschen-Unterkonto: <b>{0}</b>':
        'Emergency-fund sub-account: <b>{0}</b>',
    'Notgroschen-Unterkonto: {0}':
        'Emergency-fund sub-account: {0}',
    'Plutos {0} ist erschienen (installiert: {1}).':
        'Plutos {0} has been released (installed: {1}).',
    'Startguthaben und Stichtag des Standardkontos stehen in der Finanzplanung.':
        'The opening balance and reference date of the default account are set in financial planning.',
    'Teuerster Monat: {0} ({1})':
        'Most expensive month: {0} ({1})',
    'Umbuchung':
        'Transfer',
    'Umbuchung löschen':
        'Delete transfer',
    'Umbuchung…':
        'Transfer…',
    'Updates':
        'Updates',
    'Von → Nach':
        'From → To',
    'Von:':
        'From:',
    'Zur Download-Seite':
        'Go to download page',
    '{0} davon sind mögliche Duplikate (gleicher Tag, gleicher Betrag).':
        '{0} of them are possible duplicates (same day, same amount).',
    'Der Kontoname darf nicht leer sein.':
        'The account name must not be empty.',
    'Das Standardkonto kann nicht gelöscht werden.':
        'The default account cannot be deleted.',
    'Das Konto hat noch Buchungen oder Umbuchungen und kann nicht gelöscht werden.':
        'The account still has bookings or transfers and cannot be deleted.',
    'Der Betrag einer Umbuchung muss größer als 0 sein.':
        'The amount of a transfer must be greater than 0.',
    'Quell- und Zielkonto müssen verschieden sein.':
        'Source and target account must be different.',
    'Konto nicht gefunden.':
        'Account not found.',
    'Cashflow-Vorschau':
        'Cash flow forecast',
    'Alltagsbuchungen schätzen':
        'Estimate everyday bookings',
    'PDF-Monatsbericht':
        'PDF monthly report',
    'Ein Monat auf ein bis zwei Seiten: Kennzahlen, Ausgaben nach Kategorie, Einnahmen, Budgets und die größten Ausgaben – zum Ablegen oder Ausdrucken.':
        'One month on one or two pages: key figures, spending by category, income, budgets and the largest expenses – to file away or print.',
    'Bericht als PDF speichern…':
        'Save report as PDF…',
    'PDF-Monatsbericht speichern':
        'Save PDF monthly report',
    'Als PDF…':
        'As PDF…',
    'Zeigt, wie sich dein Gesamtkontostand (alle Konten) bis zum Ende der nächsten Monate entwickeln könnte. Grundlage sind die bereits eingetragenen künftigen und wiederkehrenden Buchungen. Mit „Alltagsbuchungen schätzen“ kommt je Monat der Durchschnitt deiner nicht wiederkehrenden Einnahmen und Ausgaben der letzten bis zu drei Monate dazu – abzüglich dessen, was im Monat schon eingetragen ist. Angezeigt werden Monatsendstände – zwischendurch kann der Stand tiefer liegen (z. B. Miete vor Gehaltseingang). Das ist eine Hochrechnung, keine Vorhersage.':
        'Shows how your total balance (all accounts) could develop by the end of the coming months. It is based on the future and recurring bookings already entered. With “Estimate everyday bookings”, each month also includes the average of your non-recurring income and expenses of the last up to three months – minus what is already entered for that month. Month-end balances are shown – in between, the balance can be lower (e.g. rent before salary arrives). This is an extrapolation, not a prediction.',
    '<b>Streuung</b> – Schwankung (Volatilität):':
        '<b>Spread</b> – fluctuation (volatility):',
    '800 Zufallsverläufe mit der oben eingestellten Rendite und Schwankung. Das Band zeigt, in welchem Bereich 80 % der Verläufe landen (10 %–90 %), die Linie den Median. Breit gestreute Aktien-ETFs schwanken historisch grob um 15 % pro Jahr – das ist ein Rechenbeispiel, keine Prognose und keine Anlageempfehlung. Die Steuer wird in dieser Grafik vereinfacht am Laufzeitende angesetzt.':
        '800 random paths using the return set above and the fluctuation. The band shows the range in which 80 % of the paths end up (10 %–90 %), the line is the median. Broadly diversified equity ETFs have historically fluctuated by roughly 15 % per year – this is a calculation example, not a forecast and not investment advice. In this chart, tax is applied in a simplified way at the end of the term.',
    'Noch keine Buchungen vorhanden.':
        'No bookings yet.',
    'Erst oben einen Kontostand hinterlegen – dann erscheint hier die Vorschau.':
        'Set a balance above first – the forecast will then appear here.',
    'Gesamtkontostand':
        'Total balance',
    'Kontostand heute {0} → Ende {1}: {2}.':
        'Balance today {0} → end of {1}: {2}.',
    'Keine Vormonate mit Buchungen – es zählen nur eingetragene und wiederkehrende Buchungen.':
        'No previous months with bookings – only entered and recurring bookings count.',
    'Median':
        'Median',
    'mittlere 80 % der Verläufe':
        'middle 80 % of paths',
    'Nach {0} Jahren (vor Steuern): Median {1}; in 10 % der Verläufe weniger als {2}, in 10 % mehr als {3}.\nNach Steuern in heutiger Kaufkraft: Median {4} (unten {5}, oben {6}). In {7:.0f} % der Verläufe liegt der Endwert unter den Einzahlungen.':
        "After {0} years (before tax): median {1}; in 10 % of paths less than {2}, in 10 % more than {3}.\nAfter tax in today's purchasing power: median {4} (low {5}, high {6}). In {7:.0f} % of paths the final value is below the amount paid in.",
    '{0} Monate':
        '{0} months',
    'Achtung: Zum Ende {0} liegt das Konto voraussichtlich im Minus (tiefster Monatsendstand {1}).':
        'Warning: at the end of {0} the account is expected to be overdrawn (lowest month-end balance {1}).',
    'Tiefster erwarteter Stand zum Monatsende: {0} ({1}).':
        'Lowest expected balance at month end: {0} ({1}).',
    'Bericht gespeichert: {0}':
        'Report saved: {0}',
    'Geschätzt: im Schnitt {0} Einnahmen und {1} Ausgaben pro Monat außerhalb wiederkehrender Buchungen (Ø der letzten {2} Monate).':
        'Estimated: on average {0} income and {1} expenses per month outside recurring bookings (average of the last {2} months).',
    'Regeln…':
        'Rules…',
    'Stichwörter, die Buchungen automatisch einer Kategorie zuordnen':
        'Keywords that automatically assign bookings to a category',
    'z. B. rewe (Groß-/Kleinschreibung egal)':
        'e.g. rewe (case does not matter)',
    'Enthält die Beschreibung einer Buchung das Stichwort, wird diese Kategorie vorgeschlagen.':
        "If a booking's description contains the keyword, this category is suggested.",
    'Kategorie-Regeln':
        'Category rules',
    'Regeln ordnen Buchungen anhand eines Stichworts in der Beschreibung automatisch einer Kategorie zu – beim Eintippen, im Sync-Ordner (Kategorie leer lassen) und überall, wo keine Kategorie angegeben ist. Bei mehreren Treffern gewinnt das längste Stichwort.':
        'Rules automatically assign bookings to a category based on a keyword in the description – while typing, in the sync folder (leave the category empty) and wherever no category is given. If several rules match, the longest keyword wins.',
    'Beschreibung eintippen …':
        'Type a description …',
    'Regel bearbeiten':
        'Edit rule',
    'Regel hinzufügen':
        'Add rule',
    'Stichwort:':
        'Keyword:',
    'Stichwort':
        'Keyword',
    'Ausprobieren:':
        'Try it out:',
    'Kategorie nach Regel vorgeschlagen: {0} {1}':
        'Category suggested by rule: {0} {1}',
    '→ keine Regel passt':
        '→ no rule matches',
    'Plutos – Monatsbericht':
        'Plutos – monthly report',
    'Gespart':
        'Saved',
    'Sparquote':
        'Savings rate',
    'Ausgaben nach Kategorie':
        'Spending by category',
    'Einnahmen nach Kategorie':
        'Income by category',
    'Größte Ausgaben':
        'Largest expenses',
    'Erstellt am {0}':
        'Created on {0}',
    '{0} Buchungen in diesem Monat.':
        '{0} bookings this month.',
    'Ausgaben {0:+.0f} % gegenüber dem Vormonat ({1}).':
        'Spending {0:+.0f} % compared with the previous month ({1}).',
    'Gesamtkontostand am Monatsende: {0}.':
        'Total balance at month end: {0}.',
    'Weitere Kategorien':
        'Other categories',
    '{0} von {1} Budgets eingehalten.':
        '{0} of {1} budgets met.',
    'Stichwort fehlt':
        'Keyword missing',
    'Kategorie unbekannt':
        'Unknown category',
    'Für dieses Stichwort gibt es schon eine Regel':
        'There is already a rule for this keyword',
}

EN.update({
    'Bis zum nächsten Gehalt': 'Until the next salary',
    'Einstellen': 'Set up',
    'Zahltag': 'Payday',
    'aus': 'off',
    '. des Monats': '. of the month',
    '. des Monats (0 = aus)': '. of the month (0 = off)',
    'im Plan': 'on track',
    'wird knapp': 'getting tight',
    'Heute auf dem Konto': 'On the account today',
    'Fest eingeplant bis dahin': 'Already planned until then',
    'Voraussichtlich übrig': 'Expected to be left',
    'Gehalt kommt am:': 'Salary arrives on the:',
    'Puffer bis zum Gehalt:': 'Buffer until salary:',
    'Mit Zahltag zeigt die Übersicht eine Karte „Bis zum nächsten Gehalt“: Resttage, was voraussichtlich bis dahin übrig bleibt (Konto minus bereits eingetragene Ausgaben minus geschätzte Alltagsausgaben der letzten 30 Tage) und wie viel davon in den Notgroschen kann. Der Puffer bleibt auf dem Konto. Künftige Einnahmen vor dem Zahltag werden nicht eingerechnet. 0 = aus. Das ist eine Hochrechnung, keine Vorhersage.':
        'With a payday set, the overview shows an “Until the next salary” card: days left, what is expected to be left until then (balance minus bookings already entered minus estimated everyday spending based on the last 30 days) and how much of it can go into the emergency fund. The buffer stays on the account. Future income before the payday is not counted. 0 = off. This is an extrapolation, not a prediction.',
    'Seit dem letzten Gehalt ausgegeben: {0} (Tag {1} von {2}).': 'Spent since the last salary: {0} (day {1} of {2}).',
    '{0} Tage bis {1}': '{0} days until {1}',
    '1 Tag bis {0}': '1 day until {0}',
    'Alltag (geschätzt, Ø {0} pro Tag)': 'Everyday spending (estimated, avg. {0} per day)',
    'Davon in den Notgroschen: {0} (nach {1} Puffer). Spielraum: {2} pro Tag.': 'Of which into the emergency fund: {0} (after a {1} buffer). Room to spend: {2} per day.',
    'Bis zum Gehalt fehlen voraussichtlich {0} zum Puffer von {1}. Spielraum: {2} pro Tag.': 'Until payday you are expected to fall {0} short of the {1} buffer. Room to spend: {2} per day.',
    'Der Zahltag muss zwischen 1 und 28 liegen': 'The payday must be between 1 and 28',
})

EN.update({
    'Mit Zahltag zeigt die Übersicht eine Karte „Bis zum nächsten Gehalt“: Resttage, was voraussichtlich bis dahin übrig bleibt (Konto minus bereits eingetragene Ausgaben minus geschätzte Alltagsausgaben der letzten 30 Tage) und wie viel davon in den Notgroschen kann. Der Puffer bleibt auf dem Konto. Künftige Einnahmen vor dem Zahltag werden nicht eingerechnet. 0 = aus. Das ist eine Hochrechnung, keine Vorhersage. „Auswerten nach“ legt fest, ob Übersicht, Monatsabschluss, Budgets, Auswertungen und PDF-Bericht den Kalendermonat (Standard) oder den Zyklus von Zahltag zu Zahltag verwenden. Die Kalenderansicht, Jahresabschluss und Jahresvergleiche bleiben beim Kalender.':
        'With a payday set, the overview shows an “Until the next salary” card: days left, what is expected to be left until then (balance minus bookings already entered minus estimated everyday spending based on the last 30 days) and how much of it can go into the emergency fund. The buffer stays on the account. Future income before the payday is not counted. 0 = off. This is an extrapolation, not a prediction. “Evaluate by” decides whether the overview, month summary, budgets, statistics and PDF report use the calendar month (default) or the cycle from payday to payday. The calendar view, year summary and year comparisons always stay calendar-based.',
    'Auswerten nach:': 'Evaluate by:',
    'Kalendermonat': 'Calendar month',
    'Zahltag-Zyklus': 'Payday cycle',
    'Saldo im Zyklus': 'Balance this cycle',
    'Bis Zyklusende geplant: {0} Ausgaben': 'Planned until end of cycle: {0} expenses',
    'Zeitraum von Zahltag zu Zahltag': 'Period from payday to payday',
    'Unbekannter Zeitraum-Modus': 'Unknown period mode',
})

EN.update({
    'Tag {0} von {1}: {2} % des Zyklus sind vorbei, {3} % {4} ausgegeben.': 'Day {0} of {1}: {2} % of the cycle is over, {3} % {4} spent.',
    'Budgets im Zyklus': 'Budgets this cycle',
})

EN.update({
    'Jetzt aktualisieren': 'Update now',
    'Aktualisieren': 'Update',
    'Plutos {0} wird geladen …': 'Downloading Plutos {0} …',
    'Das Update ist fehlgeschlagen:': 'The update failed:',
    'Das neue Image wurde geöffnet. Ziehe Plutos in den Ordner „Programme“, um die alte Version zu ersetzen.': 'The new disk image has been opened. Drag Plutos into the “Applications” folder to replace the old version.',
    'Der Installer startet jetzt. Plutos wird dafür beendet.': 'The installer is starting now. Plutos will close for it.',
    'Plutos wurde aktualisiert und startet jetzt neu.': 'Plutos has been updated and is restarting.',
    'Diese Installation kann sich nicht selbst aktualisieren': 'This installation cannot update itself',
    'Im Release gibt es keine AppImage-Datei': 'The release has no AppImage file',
    'Im Release gibt es keinen Windows-Installer': 'The release has no Windows installer',
    'Im Release gibt es keine dmg-Datei': 'The release has no dmg file',
    'Die Datei ist ungewöhnlich groß – Abbruch': 'The file is unusually large – aborting',
    'Unerwartete Versionsbezeichnung': 'Unexpected version name',
    'Nur HTTPS-Adressen werden geladen': 'Only HTTPS addresses are downloaded',
})

EN.update({
    'Die Buchung senkt deinen Kontostand und erscheint im Kalender, zählt aber nicht als Ausgabe in Saldo, Ausgabentempo und Auswertungen. Zum rein informativen Vormerken (z. B. externes Depot) kannst du das Häkchen entfernen.':
        'The booking lowers your account balance and appears in the calendar, but does not count as an expense in balance, spending pace and statistics. For purely informational tracking (e.g. an external brokerage account) you can untick it.',
    'Achtung: Ohne Buchung sinkt das Girokonto nicht, das Notgroschen-Unterkonto wächst aber – dein Gesamtvermögen würde um diesen Betrag zu hoch angezeigt.':
        'Warning: without a booking the current account does not decrease, but the emergency-fund sub-account grows – your total wealth would be shown too high by this amount.',
})

EN.update({
    'Im Zahltag-Zyklus-Modus gilt das Budget des gewählten Monats für den Zyklus, der in diesem Monat am Zahltag beginnt: {0}.':
        'In payday-cycle mode the budget of the selected month applies to the cycle that starts on payday in that month: {0}.',
    'Hinweis: Die Schätzung für den Alltag beruht erst auf {0} Tagen Buchungen und ist noch ungenau.':
        'Note: the estimate for everyday spending is based on only {0} days of bookings so far and is still imprecise.',
})

EN.update({
    'Die Sicherung der Datenbank vor dem Update ist fehlgeschlagen – das Update wurde nicht gestartet. ({0})':
        'Backing up the database before the update failed – the update was not started. ({0})',
})

EN.update({
    '\n    <b><font color="#d8dee9">Hinweise</font></b><br>\n    <b><font color="#c8ced6">Zahl unter dem Tag</font></b>\n    <font color="#aeb6c0"> – Saldo aller Buchungen dieses Tages</font><br>\n    <b><font color="#c8ced6">Einfachklick</font></b>\n    <font color="#aeb6c0"> – Buchungen des Tages anzeigen</font><br>\n    <b><font color="#c8ced6">Doppelklick / Enter</font></b>\n    <font color="#aeb6c0"> – neue Buchung für dieses Datum anlegen</font>\n    ':
        '\n    <b><font color="#d8dee9">Hints</font></b><br>\n    <b><font color="#c8ced6">Number below the day</font></b>\n    <font color="#aeb6c0"> – balance of all bookings of this day</font><br>\n    <b><font color="#c8ced6">Single click</font></b>\n    <font color="#aeb6c0"> – show the day\'s bookings</font><br>\n    <b><font color="#c8ced6">Double click / Enter</font></b>\n    <font color="#aeb6c0"> – create a new booking for this date</font>\n    ',
})

EN.update({
    'Zählt als Sparen (keine Ausgabe in Saldo und Auswertungen)': 'Counts as saving (not an expense in balance and statistics)',
    'Für Kategorien wie „ETF-Sparplan“ oder „Tagesgeld“: Das Geld ist nicht weg, sondern angelegt. Die Buchung senkt den Kontostand, zählt aber nicht als Ausgabe.':
        'For categories like “ETF plan” or “Savings account”: the money is not gone, it is invested. The booking lowers the account balance but does not count as an expense.',
    'Sparen': 'Saving',
})

EN.update({
    'Abgesichert: {0} – das reicht für {1} Monate Fixkosten (bei deinen durchschnittlichen Gesamtausgaben: {2} Monate).': 'Covered: {0} – that lasts {1} months of fixed costs (at your average total spending: {2} months).',
    'Abgesichert: {0} – das reicht für {1} Monate Fixkosten.': 'Covered: {0} – that lasts {1} months of fixed costs.',
    'reicht für {0} Monate Fixkosten': 'lasts {0} months of fixed costs',
})

EN.update({
    '✓ erreicht': '✓ reached',
    '⚠ Zieldatum überschritten – noch {0} offen': '⚠ Target date passed – {0} still open',
    '✓ im Plan ({0} pro Monat nötig)': '✓ on track ({0} per month needed)',
    '⚠ {0} pro Monat nötig, bisher Ø {1}': '⚠ {0} per month needed, so far on average {1}',
    '{0} pro Monat nötig': '{0} per month needed',
    'bei Ø {0} pro Monat noch ca. {1} Monate': 'at an average of {0} per month about {1} more months',
    'Planung': 'Plan',
    'Sparziel bearbeiten': 'Edit savings goal',
    'Zielbetrag und (optionales) Zieldatum ändern': 'Change the target amount and (optional) target date',
})

EN.update({
    'Datum *': 'Date *',
    'Soll (Ausgang)': 'Debit (outgoing)',
    'Haben (Eingang)': 'Credit (incoming)',
    'Verwendungszweck': 'Purpose',
    'Empfänger / Auftraggeber': 'Payee / payer',
    '– keine –': '– none –',
    'Zuordnung für Dateien mit diesen Spalten merken': 'Remember this column mapping for files with these columns',
    'Bereits vorhandene Buchungen werden nicht doppelt angelegt. Die Kategorie kommt aus deinen Kategorie-Regeln oder einfachen Standard-Stichwörtern; sonst „Sonstige …“.': 'Existing bookings are not created twice. The category comes from your category rules or simple default keywords; otherwise “Other …”.',
    '{0} Datenzeilen · Trennzeichen „{1}“ · Zeichensatz {2}': '{0} data rows · delimiter “{1}” · encoding {2}',
    'Gespeicherte Zuordnung für diese Spaltenüberschriften wird verwendet.': 'A saved mapping for these column headings is being used.',
    ', {0} per Kategorie-Regel zugeordnet': ', {0} assigned by category rule',
    'Datei enthält keine Kopfzeile.': 'The file has no header row.',
})


EN.update({
 "Kontostand im Blick": "Keep an eye on your balance",
 "Kommende Buchungen": "Upcoming bookings",
 "Auffälligkeiten": "Unusual spending",
 "Verglichen mit dem Durchschnitt der bis zu 6 Vorzeiträume. Im laufenden Zeitraum kann der Wert noch steigen.": "Compared with the average of up to 6 previous periods. In the current period the amount may still rise.",
 "Nicht ausgegebenes Budget in den nächsten Zeitraum übertragen": "Carry unspent budget over to the next period",
 "Freibetrag (Sparerpauschbetrag) im Jahr": "Tax-free allowance (Sparerpauschbetrag) per year",
 "Freibetrag verwalten…": "Manage allowance…",
 "Restfreibetrag in Rechner übernehmen": "Use remaining allowance in calculator",
 "Setzt den Sparerpauschbetrag oben auf den noch freien Betrag dieses Jahres": "Sets the allowance above to the amount still free this year",
 "Werte in heutiger Kaufkraft anzeigen": "Show values in today's purchasing power",
 "Zieht die oben eingestellte Inflation von „Wert“ und „Gewinn“ ab. „Eingezahlt“ bleibt nominal.": "Deducts the inflation set above from \"Value\" and \"Gain\". \"Paid in\" stays nominal.",
 "Pläne vergleichen": "Compare plans",
 "in heutiger Kaufkraft": "in today's purchasing power",
 "Vermögen": "Net worth",
 "Vorjahr zeigen": "Show previous year",
 "Zeigt je Monat einen Strich in Höhe des gleichen Monats im Vorjahr.": "Shows a marker per month at the level of the same month last year.",
 "🟩 Einnahmen   🟥 Ausgaben   ▬ Vorjahr": "🟩 Income   🟥 Expenses   ▬ Previous year",
 "Hochrechnung": "Projection",
 "Suche speichern…": "Save search…",
 "Speichert alle aktuellen Filter unter einem Namen": "Saves all current filters under a name",
 "Löscht die ausgewählte gespeicherte Suche": "Deletes the selected saved search",
 "Doppelte Buchungen suchen…": "Find duplicate bookings…",
 "– auswählen –": "– select –",
 "Suche speichern": "Save search",
 "Name der Suche:": "Name of the search:",
 "Sicherungen verwalten…": "Manage backups…",
 "Sicherung wiederhergestellt.": "Backup restored.",
 "Aus: Jeder Zeitraum startet mit seinem eingestellten Budget. An: Was von Budget (inkl. Übertrag) in einem Zeitraum übrig bleibt, kommt im nächsten obendrauf – z. B. für Kleidung oder Urlaub, die man nicht jeden Monat braucht. Überziehungen werden nicht in den Folgezeitraum geschoben, und der Übertrag wird höchstens 12 Zeiträume zurück aufgerollt. Die Einstellung wirkt auf Budgettabelle, Übersicht, Erinnerungen und „Budgets im Jahr“.": "Off: every period starts with its configured budget. On: whatever is left of a budget (including carry-over) in one period is added on top in the next – e.g. for clothing or holidays that you don't need every month. Overspending is not pushed into the next period, and the carry-over is calculated back at most 12 periods. The setting affects the budget table, overview, reminders and \"Budgets in the year\".",
 "Listet alle schon eingetragenen Buchungen des Girokontos (auch aus wiederkehrenden Vorlagen) der nächsten Tage mit dem Kontostand danach. So siehst du Engpässe vor dem Zahltag. Nicht dabei: Alltagsausgaben, die noch nicht eingetragen sind, und Umbuchungen. Sparbeiträge sind mit 💰 gekennzeichnet, wiederkehrende Buchungen mit 🔁.": "Lists all bookings already entered for the checking account (including those from recurring templates) for the next days, with the balance afterwards. This shows shortfalls before payday. Not included: everyday spending that has not been entered yet, and transfers. Savings contributions are marked 💰, recurring bookings 🔁.",
 "Kontostand danach": "Balance after",
 "Keine eingetragenen Buchungen in diesem Zeitraum.": "No bookings entered for this period.",
 "Hier führst du Buch über deine Freistellungsaufträge je Depot/Bank. Der verbrauchte Betrag stammt aus der Steuerbescheinigung oder dem Online-Banking der Bank und wird von Hand gepflegt – Plutos kennt deine Depots nicht. Gedankenstütze, keine Steuerberatung.": "Here you keep track of your tax exemption orders per custody account/bank. The used amount comes from the bank's tax certificate or online banking and is maintained by hand – Plutos does not know your accounts. A memory aid, not tax advice.",
 "Wähle mindestens zwei gespeicherte Sparpläne, um Rate, Laufzeit und Ergebnis nebeneinander zu sehen. Die Steuer (nach Steuern) wird mit den Werten aus dem Steuer-Abschnitt oben vereinfacht am Laufzeitende angesetzt. Das sind Rechenbeispiele, keine Prognose und keine Anlageempfehlung.": "Select at least two saved plans to see rate, term and result side by side. Tax (\"after tax\") is applied in simplified form at the end of the term using the values from the tax section above. These are worked examples, not a forecast and not investment advice.",
 "Plan": "Plan",
 "Laufzeit": "Term",
 "Freibetrag": "Allowance",
 "Bitte zuerst über „Freibetrag verwalten…“ einen Freibetrag eintragen.": "Please enter an allowance via \"Manage allowance…\" first.",
 "Diagramm: Wert vor Steuern, nominal. Rechenbeispiel, keine Empfehlung.": "Chart: value before tax, nominal. Worked example, not a recommendation.",
 "Gesamtvermögen – Zeitraum:": "Net worth – period:",
 "Zeigt das Gesamtvermögen (alle Konten inklusive Notgroschen-Unterkonto) jeweils zum Monatsende. Monate vor dem Stichtag des Startguthabens fehlen. Die gestrichelte Hochrechnung schreibt nur die schon eingetragenen künftigen Buchungen plus den Durchschnitt der letzten Monate fort – sie ist keine Prognose und keine Anlageempfehlung.": "Shows your net worth (all accounts including the emergency fund sub-account) at the end of each month. Months before the starting balance date are missing. The dashed projection only extends the future bookings already entered plus the average of recent months – it is not a forecast and not investment advice.",
 "Gespeicherte Suchen:": "Saved searches:",
 "Suche löschen": "Delete search",
 "Bitte zuerst eine gespeicherte Suche auswählen.": "Please select a saved search first.",
 "Kontostand könnte am {0} unter 0 fallen (voraussichtlich {1}). Grundlage sind nur schon eingetragene Buchungen.": "Your balance could fall below 0 on {0} (expected {1}). Based only on bookings already entered.",
 "Heute {0} → in {1} Tagen {2}.": "Today {0} → in {1} days {2}.",
 "Wert (heutige Kaufkraft)": "Value (today's purchasing power)",
 "Gewinn (heutige Kaufkraft)": "Gain (today's purchasing power)",
 "Mindestens zwei gespeicherte Pläne ankreuzen, um sie zu vergleichen.": "Tick at least two saved plans to compare them.",
 "Noch keine zwei Pläne gespeichert – „Berechnen & Speichern“ legt einen Plan an.": "Fewer than two plans saved – \"Calculate & Save\" creates a plan.",
 "Erst in der Finanzplanung einen Kontostand hinterlegen – dann erscheint hier der Verlauf.": "Enter a balance in Financial planning first – the history will then appear here.",
 "Gesamtvermögen heute {0}; Veränderung seit {1}: {2}{3}.": "Net worth today {0}; change since {1}: {2}{3}.",
 "{0} {1}: {2} – in den Vormonaten nicht vorgekommen (neu)": "{0} {1}: {2} – did not occur in previous months (new)",
 "{0} {1}: {2} – Ø {3} (×{4})": "{0} {1}: {2} – avg. {3} (×{4})",
 "{0} Tage": "{0} days",
 "Achtung: Ab dem {0} liegt das Konto voraussichtlich im Minus (tiefster Stand {1} am {2}).": "Warning: from {0} the account is expected to be overdrawn (lowest {1} on {2}).",
 "Tiefster erwarteter Stand: {0} (am {1}).": "Lowest expected balance: {0} (on {1}).",
 "Noch kein Freibetrag für {0} eingetragen. Über „Freibetrag verwalten…“ legst du Freistellungsaufträge und den schon verbrauchten Betrag an.": "No allowance entered for {0} yet. Use \"Manage allowance…\" to add exemption orders and the amount already used.",
 "{0} Jahre": "{0} years",
 "Diagramm: Wert vor Steuern in heutiger Kaufkraft (Inflation {0} % p.a.). Rechenbeispiel, keine Empfehlung.": "Chart: value before tax in today's purchasing power (inflation {0} % p.a.). Worked example, not a recommendation.",
 "Hochrechnung: Ende {0} etwa {1}. Das ist nur eine Fortschreibung deiner eingetragenen und durchschnittlichen Buchungen, keine Prognose.": "Projection: end of {0} about {1}. This only extends your entered and average bookings, it is not a forecast.",
 "Davon im Notgroschen-Unterkonto: {0}": "Of which in the emergency fund sub-account: {0}",
 "{0}: Freibetrag gesamt {1}, verbraucht {2}, noch frei {3}.": "{0}: total allowance {1}, used {2}, still free {3}.",
 "inkl. {0} Übertrag": "incl. {0} carried over",
 "Budget {0} + Übertrag {1} aus den Vorzeiträumen": "Budget {0} + {1} carried over from previous periods",
 "Auf vorhandene Buchungen anwenden…": "Apply to existing bookings…",
 "Sortiert bereits gebuchte Einträge um, die noch in einer „Sonstige …“-Kategorie liegen": "Re-sorts already booked entries that are still in an \"Other …\" category",
 "Regeln auf vorhandene Buchungen anwenden": "Apply rules to existing bookings",
 "Betroffen sind nur Buchungen, die noch in einer „Sonstige …“-Kategorie liegen und zu denen eine Regel passt. Bewusst gewählte andere Kategorien bleiben unverändert. Vorschau – es wird erst mit „Anwenden“ etwas geändert.": "Only bookings that are still in an \"Other …\" category and match a rule are affected. Categories you chose deliberately stay unchanged. Preview – nothing changes until you click \"Apply\".",
 "Anwenden": "Apply",
 "Abbrechen": "Cancel",
 "Doppelte Buchungen": "Duplicate bookings",
 "Gezeigt werden Buchungen mit gleichem Datum, gleichem Betrag und gleicher Beschreibung. Das kann Absicht sein (z. B. zweimal derselbe Einkauf) – prüfe es und lösche nur echte Doppelte.": "Shows bookings with the same date, amount and description. This can be intentional (e.g. the same purchase twice) – check and delete only real duplicates.",
 "Sicherungen verwalten": "Manage backups",
 "Diese Sicherung wiederherstellen…": "Restore this backup…",
 "Sicherung wiederherstellen": "Restore backup",
 "Die Sicherung wurde wiederhergestellt.": "The backup has been restored.",
 "Freibetrag verwalten": "Manage allowance",
 "Trage je Depot/Bank den Freistellungsauftrag ein und, wie viel davon schon verbraucht ist (laut Steuerbescheinigung oder Online-Banking – von Hand zu pflegen). Plutos rechnet daraus den Rest. Das ist eine Gedankenstütze, keine Steuerberatung.": "Enter the exemption order per custody account/bank and how much of it is already used (per tax certificate or online banking – maintained by hand). Plutos calculates the remainder. A memory aid, not tax advice.",
 "Depot hinzufügen": "Add account",
 "Markiertes entfernen": "Remove selected",
 "Regeln anwenden": "Apply rules",
 "Kategorie (alt → neu)": "Category (old → new)",
 "Diese Buchung löschen": "Delete this booking",
 "Keine doppelten Buchungen gefunden.": "No duplicate bookings found.",
 "Tägliche Sicherungen behalten:": "Keep daily backups:",
 "Zeitpunkt": "Time",
 "Größe": "Size",
 "Bitte zuerst eine Sicherung markieren.": "Please select a backup first.",
 "Jahr:": "Year:",
 "Depot / Bank": "Depot / bank",
 "Freistellungsauftrag": "Exemption order",
 "Verbraucht": "Used",
 "Es gibt keine Buchungen in „Sonstige …“-Kategorien, auf die eine Regel passt.": "There are no bookings in \"Other …\" categories that match a rule.",
 "Plutos sichert die Datenbank beim ersten Start eines Tages in {0}. Vor einem Update oder einer Wiederherstellung entsteht zusätzlich eine eigene Sicherung.": "Plutos backs up the database on the first start of each day in {0}. Before an update or a restore an extra backup is created.",
 "täglich (automatisch)": "daily (automatic)",
 "Alle jetzigen Daten werden durch den Stand vom {0} ersetzt. Alles, was danach eingetragen wurde, geht dabei verloren. Vorher legt Plutos eine Sicherung des jetzigen Stands an („vor-Wiederherstellung“). Fortfahren?": "All current data will be replaced by the state from {0}. Anything entered since then will be lost. Plutos first makes a backup of the current state (\"vor-Wiederherstellung\"). Continue?",
 "{0} Buchungen wurden umsortiert.": "{0} bookings were re-sorted.",
 "{0} Buchungen würden umsortiert.": "{0} bookings would be re-sorted.",
 "{0} Gruppen mit möglichen Duplikaten.": "{0} groups of possible duplicates.",
 "Ältere tägliche Sicherungen werden beim nächsten Backup gelöscht. Sicherungen mit Zusatz (z. B. „vor-Update“) werden getrennt gezählt – es bleiben die letzten {0}.": "Older daily backups are deleted at the next backup. Backups with a suffix (e.g. \"vor-Update\") are counted separately – the last {0} are kept.",
 "Wiederherstellung nicht möglich: {0}": "Restore not possible: {0}",
 "Setzt den Sparerpauschbetrag im Rechner oben auf den noch freien Betrag.": "Sets the savings allowance in the calculator above to the amount still free.",
 "Zinst „Wert“ und „Gewinn“ mit der oben eingestellten Inflation auf heute ab. „Eingezahlt“ bleibt nominal.": "Discounts \"Value\" and \"Gain\" to today using the inflation set above. \"Paid in\" stays nominal.",
 "<b>Pläne vergleichen</b> – gespeicherte Pläne nebeneinander (Steuer wie oben eingestellt)": "<b>Compare plans</b> – saved plans side by side (tax as set above)",
 "Der verbrauchte Betrag stammt aus der Steuerbescheinigung deiner Bank und wird von Hand gepflegt.": "The used amount comes from your bank's tax certificate and is maintained by hand.",
 "Vermögensverlauf": "Wealth over time",
 "Blendet als Strich in jedem Balken den Wert des gleichen Monats im Vorjahr ein.": "Shows the value of the same month last year as a line in each bar.",
 "Betrifft nur Buchungen, die noch in einer „Sonstige …“-Kategorie liegen. Bewusst gewählte Kategorien bleiben unverändert.": "Only affects bookings that are still in an \"Other …\" category. Categories you chose deliberately stay unchanged.",
 "Jetzt zuordnen": "Assign now",
 "Was in einer Kategorie vom Budget übrig bleibt, wird zum Limit des Folgezeitraums addiert (Umschlag-Prinzip). Überziehungen werden nicht mitgenommen, der Übertrag wird höchstens über die letzten 12 Zeiträume aufgerollt. Standardmäßig ist das aus.": "What is left of a category's budget is added to the next period's limit (envelope principle). Overspending is not carried over, and the carry-over is rolled up over at most the last 12 periods. Off by default.",
 "Alle schon eingetragenen Buchungen des Girokontos der nächsten Tage – auch aus wiederkehrenden Vorlagen – mit dem Kontostand danach. So siehst du, ob das Konto vor dem Gehaltseingang knapp wird. ↺ = wiederkehrend, ◔ = Sparbeitrag. Nicht eingetragene Alltagsausgaben fehlen; das ist keine Vorhersage.": "All bookings already entered for the checking account over the coming days – including those from recurring templates – with the balance afterwards. This shows whether the account gets tight before payday. ↺ = recurring, ◔ = savings contribution. Everyday spending not yet entered is missing; this is not a prediction.",
 "Erst oben einen Kontostand hinterlegen – dann erscheinen hier die kommenden Buchungen.": "Set a balance above first – then the upcoming bookings appear here.",
 "Hier pflegst du, wie viel deines Freistellungsauftrags je Bank/Depot schon verbraucht ist. Den verbrauchten Betrag findest du in der Steuerbescheinigung bzw. im Online-Banking deiner Bank – Plutos kennt deine Depots nicht und trägt ihn nicht selbst ein. Das ist eine Gedächtnisstütze, keine Steuerberatung.": "Here you track how much of your exemption order (Freistellungsauftrag) per bank/depot is already used. You find the used amount in your bank's tax certificate or online banking – Plutos does not know your depots and does not enter it itself. This is a memory aid, not tax advice.",
 "Wählt mindestens zwei gespeicherte Pläne aus. Mit „in heutiger Kaufkraft“ werden Verlauf und Endwerte mit der Inflation aus dem Szenario-Feld oben auf heute abgezinst. Teilfreistellung, Steuersätze und Sparerpauschbetrag stammen aus den Steuer-Einstellungen oben (einfache Besteuerung am Ende, ohne Vorabpauschale). Das sind Rechenbeispiele, keine Prognose und keine Anlageempfehlung.": "Select at least two saved plans. With \"in today's purchasing power\", the curve and final values are discounted to today using the inflation from the scenario field above. Partial exemption, tax rates and savings allowance come from the tax settings above (simple taxation at the end, without advance lump sum). These are worked examples, not a forecast and not investment advice.",
 "Rate": "Rate",
 "Bitte zuerst über „Freibetrag verwalten…“ einen Freistellungsauftrag eintragen.": "Please enter an exemption order first via \"Manage allowance…\".",
 "Gesamtvermögen aller Konten (inkl. Notgroschen-Unterkonto) jeweils zum Monatsende, der letzte Punkt ist heute. Monate vor dem Stichtag des Startguthabens fehlen. Die gestrichelte Hochrechnung schreibt die schon eingetragenen künftigen Buchungen und den Durchschnitt deiner Alltagsbuchungen für 6 Monate fort – das ist eine Fortschreibung, keine Vorhersage.": "Total wealth of all accounts (incl. emergency sub-account) at each month end; the last point is today. Months before the starting-balance date are missing. The dashed projection extends the future bookings already entered and the average of your everyday bookings for 6 months – this is an extrapolation, not a prediction.",
 "Erst in der Finanzplanung einen Kontostand hinterlegen – dann erscheint hier der Vermögensverlauf.": "Set a balance in Financial planning first – then the wealth curve appears here.",
 "Vorjahr": "Previous year",
 "Speichert die aktuellen Filter (Text, Art, Kategorie, Zeitraum, Betrag) unter einem Namen, z. B. „Auto 2025“. Relative Zeiträume wie „Dieses Jahr“ werden beim Laden neu berechnet.": "Saves the current filters (text, type, category, period, amount) under a name, e.g. \"Car 2025\". Relative periods such as \"This year\" are recalculated on loading.",
 "Keine Buchung in einer „Sonstige …“-Kategorie passt zu einer Regel.": "No booking in an \"Other …\" category matches a rule.",
 "Regeln anwenden – Vorschau": "Apply rules – preview",
 "Gruppe": "Group",
 "Je Zeile ein Depot bzw. eine Bank: Freistellungsauftrag und bereits verbrauchter Betrag laut Steuerbescheinigung. Zellen per Doppelklick bearbeiten.": "One depot or bank per row: exemption order and amount already used according to the tax certificate. Double-click cells to edit.",
 "Freistellungsauftrag (€)": "Exemption order (€)",
 "Verbraucht (€)": "Used (€)",
 "Zeile hinzufügen": "Add row",
 "Zeile entfernen": "Remove row",
 "Depot": "Depot",
 "Beim ersten Start eines Tages legt Plutos eine Kopie der Datenbank an. Es bleiben die letzten N dieser täglichen Sicherungen erhalten (3–90). Sicherungen mit Zusatz wie „vor-Update“ oder „vor-Wiederherstellung“ werden getrennt gezählt; davon bleiben die letzten 5.": "On the first start of a day, Plutos creates a copy of the database. The last N of these daily backups are kept (3–90). Backups with a suffix such as \"vor-Update\" or \"vor-Wiederherstellung\" are counted separately; the last 5 of those are kept.",
 "Alle aktuellen Daten werden durch den Stand der Sicherung ersetzt. Vorher legt Plutos automatisch eine Sicherung des jetzigen Stands an („vor-Wiederherstellung“).": "All current data will be replaced by the state of the backup. Beforehand, Plutos automatically backs up the current state (\"vor-Wiederherstellung\").",
 "Verglichen wird mit dem Durchschnitt der bis zu 6 Zeiträume davor.": "Compared with the average of up to 6 periods before.",
 "Heute {0} → nach {1} Tagen {2}. Niedrigster Stand: {3} am {4}": "Today {0} → after {1} days {2}. Lowest balance: {3} on {4}",
 "{0}: Freistellungsaufträge {1} · verbraucht {2} · noch frei {3}": "{0}: exemption orders {1} · used {2} · still free {3}",
 "Vermögensverlauf – Zeitraum:": "Wealth over time – period:",
 "Heute {0}. Veränderung seit {1}: {2}{3}.": "Today {0}. Change since {1}: {2}{3}.",
 "Gesamt {0} · frei {1}": "Total {0} · free {1}",
 "Wiederherstellung fehlgeschlagen.": "Restore failed.",
 "Auffällige Ausgaben": "Unusual spending",
 "In den nächsten {0} Tagen sind keine Buchungen eingetragen. Kontostand heute: {1}.": "No bookings are entered for the next {0} days. Balance today: {1}.",
 "Achtung: Am {0} liegt das Konto voraussichtlich im Minus.": "Attention: On {0} the account is expected to be overdrawn.",
 "Rechenbeispiel, keine Empfehlung: Bei den angenommenen Renditen ergibt „{0}“ den höchsten Endwert nach Steuern – er hängt aber stark von Annahmen, Laufzeit und eingezahlter Summe ab.": "Worked example, not a recommendation: with the assumed returns, \"{0}\" gives the highest final value after tax – but this depends heavily on assumptions, term and amount paid in.",
 "Für {0} ist noch kein Freistellungsauftrag eingetragen. Über „Freibetrag verwalten…“ kannst du Depots mit ihrem Auftrag und dem schon verbrauchten Betrag anlegen.": "No exemption order has been entered for {0} yet. Use \"Manage allowance…\" to add depots with their order and the amount already used.",
 "Hochrechnung bis {0}: {1} (Fortschreibung, keine Vorhersage).": "Projection to {0}: {1} (extrapolation, not a prediction).",
 "Gespeicherte Suche „{0}“ löschen?": "Delete saved search \"{0}\"?",
 "{0} Buchung(en) neu zugeordnet.": "{0} booking(s) reassigned.",
 "{0} Buchung(en) in „Sonstige …“-Kategorien würden einer anderen Kategorie zugeordnet. Alle anderen Buchungen bleiben unverändert.": "{0} booking(s) in \"Other …\" categories would be assigned to a different category. All other bookings stay unchanged.",
 "{0} Gruppe(n) mit gleichem Datum, Betrag und gleicher Beschreibung. Markiere die überzählige Buchung einer Gruppe und lösche sie – nicht jede Wiederholung ist ein Fehler (z. B. zweimal derselbe Einkauf).": "{0} group(s) with the same date, amount and description. Select the surplus booking in a group and delete it – not every repetition is a mistake (e.g. the same purchase twice).",
 "Depot {0}": "Depot {0}",
 "Ordner: {0}": "Folder: {0}",
 "Sicherung vom {0} wiederherstellen?": "Restore backup from {0}?",
 "Werte in heutiger Kaufkraft bei {0} % Inflation.": "Values in today's purchasing power at {0} % inflation.",
 "Kontostand könnte am {0}.{1}. unter 0 fallen (voraussichtlich {2}). Grundlage sind die schon eingetragenen Buchungen der nächsten 30 Tage.": "The balance could fall below 0 on {0}.{1}. (expected {2}). Based on the bookings already entered for the next 30 days.",
 "{0} {1}: {2} – in den Vormonaten keine Ausgaben": "{0} {1}: {2} – no spending in the previous months",
 "(inkl. {0} Übertrag)": "(incl. {0} carried over)"
})

EN.update({
    "Status für Kurzbefehle: Plutos legt im Sync-Ordner den Unterordner „status“ mit status.json und status.html an (Saldo, Kontostand, Budget des laufenden Zeitraums). Ein Handy-Kurzbefehl kann die Datei lesen – Beispiel siehe docs/SYNC.md. Die Datei enthält Salden im Klartext.":
        "Status for Shortcuts: Plutos creates a “status” subfolder in the sync folder with status.json and status.html (balance, account balance, budget of the current period). A phone shortcut can read the file – see docs/SYNC.md for an example. The file contains balances in plain text.",
    "Statusdatei im Sync-Ordner aktuell halten": "Keep status file in the sync folder up to date",
})
