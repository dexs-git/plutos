#!/usr/bin/env python3
"""
Plutos – Das Haushaltsbuch. Budget- und Finanzplaner für Linux Mint.

Funktionen:
    - Buchungen (Einnahmen/Ausgaben) in Kalenderansicht (Monat/Woche/Jahr
      umschaltbar), inkl. wiederkehrender Einträge (laufen unbegrenzt weiter,
      werden für jeden Monat erzeugt, den man sich ansieht) und Bearbeiten
      per Doppelklick
    - Budgets pro Kategorie und Monat mit Fortschrittsbalken
    - Sparziele mit Einzahlungen/Fortschritt, optional als echte Buchung
      verbucht
    - Finanzplanung: Notgroschen-Ziel aus laufenden Fixkosten ableiten sowie
      eine Faustregel-Empfehlung zur Aufteilung von Einkommen/Startkapital auf
      mehrere Sparziele, ETF-Sparplan und Freizeitbudget (optional mit
      Risikoprofil/Anlagehorizont)
    - ETF-Sparplan-Rechner mit Jahresprojektion, steigender Sparrate (mit
      Deckel), vereinfachter deutscher Abgeltungsteuer-Berechnung (wahlweise
      mit jährlicher Vorabpauschale-Simulation) und Vergleichsdiagramm
      mehrerer gespeicherter Pläne
    - Auswertungen: Ausgaben nach Kategorie (Kreisdiagramm), Einnahmen/
      Ausgaben-Trend über mehrere Monate sowie ein Sankey-Geldfluss-Diagramm
      – als umschaltbare Ansichten, nicht alle gleichzeitig sichtbar
    - Kategorien mit eigenem Icon (Klick-Picker oder freie Eingabe), frei
      verwaltbar
    - Export als CSV (Buchungen) und JSON (Vollbackup); Import von CSV
      (automatische Format-Erkennung) und JSON-Backup

Start:
    python3 main.py
"""

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("Pango", "1.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Gtk, Gdk, GLib, Pango, PangoCairo
import cairo

import datetime
import re
import math
import threading

from db import FinanceStore, add_months, DATA_DIR, year_summary_lines
import sync_tools
import update_check
import self_update
import report_pdf
from version import APP_VERSION
import theme
from theme import make_card, make_link_button, ProgressRow, PaceBar, MiniTrend, NavIcon
from i18n import tr, set_language, get_language, LANGUAGES, months, months_short, weekdays, weekdays_short

CURRENCY = "€"

CATEGORY_COLORS = [
    (0.20, 0.47, 0.75), (0.85, 0.37, 0.13), (0.17, 0.63, 0.34),
    (0.58, 0.20, 0.75), (0.90, 0.62, 0.00), (0.13, 0.59, 0.66),
    (0.75, 0.18, 0.36), (0.40, 0.40, 0.40), (0.35, 0.70, 0.90),
    (0.95, 0.80, 0.20),
]



def _localize_import_error(line):
    """Fehlertexte aus db.py sind deutsch; hier passend zur Sprache ausgeben."""
    m = re.match(r"^Zeile (\d+): Datum oder Betrag nicht lesbar, übersprungen\.$", line)
    if m:
        return tr("Zeile {0}: Datum oder Betrag nicht lesbar, übersprungen.").format(m.group(1))
    return line


def fmt_amount(value):
    return f"{value:,.2f} {CURRENCY}".replace(",", "X").replace(".", ",").replace("X", ".")


def color_for_index(i):
    return CATEGORY_COLORS[i % len(CATEGORY_COLORS)]



# Vorausgewählte Icons für den Klick-Picker in der Kategorienverwaltung.
ICON_PICKER_CHOICES = [
    "💶", "💼", "🏠", "🛒", "🍔", "☕", "🚌", "🚗", "⛽", "✈️",
    "🎉", "🎬", "🎮", "📱", "💻", "👕", "💊", "🏥", "🛡️", "📚",
    "🎓", "🐶", "🐱", "🎸", "⚽", "🏋️", "🎁", "💰", "📦", "➕",
]




def format_delta(row):
    """Text für die Veränderung einer Kategorie, z. B. '+34,20 € (+12 %)'."""
    if row["previous"] <= 0 and row["current"] > 0:
        return tr('+{0} (neu)').format(fmt_amount(row['diff']))
    if row["current"] <= 0 and row["previous"] > 0:
        return f"−{fmt_amount(-row['diff'])} (−100 %)"
    sign = "+" if row["diff"] > 0 else ("−" if row["diff"] < 0 else "±")
    pct = f"{abs(row['pct']):.0f} %" if row["pct"] is not None else "–"
    return f"{sign}{fmt_amount(abs(row['diff']))} ({sign}{pct})"


def month_label(date_obj):
    return f"{months()[date_obj.month - 1]} {date_obj.year}"



def goal_plan_text(plan, has_date):
    """Kurztext zur Sparziel-Planung für die Tabelle."""
    status = plan["status"]
    if status == "done":
        return tr('✓ erreicht')
    if status == "overdue":
        return tr('⚠ Zieldatum überschritten – noch {0} offen').format(fmt_amount(plan["remaining"]))
    if status == "on_track":
        return tr('✓ im Plan ({0} pro Monat nötig)').format(fmt_amount(plan["needed"]))
    if status == "behind":
        return tr('⚠ {0} pro Monat nötig, bisher Ø {1}').format(
            fmt_amount(plan["needed"]), fmt_amount(plan["pace"]))
    if status == "needed":
        return tr('{0} pro Monat nötig').format(fmt_amount(plan["needed"]))
    if plan["eta_months"]:
        return tr('bei Ø {0} pro Monat noch ca. {1} Monate').format(fmt_amount(plan["pace"]), plan["eta_months"])
    return "–"


def goal_date_text(iso):
    if not iso:
        return "–"
    try:
        return datetime.date.fromisoformat(iso).strftime("%d.%m.%Y")
    except ValueError:
        return iso


def period_text(store, key):
    """Bezeichnung eines Auswertungszeitraums (Schlüssel YYYY-MM): Monatsname
    oder – im Zahltag-Zyklus – der Datumsbereich."""
    if store.get_period_mode() == "cycle":
        a, b = store.period_label_dates(key)
        return f"{a.day}.{a.month}.–{b.day}.{b.month}.{b.year}"
    return f"{months()[int(key[5:7]) - 1]} {key[:4]}"


def _widget_fg_color(widget):
    """Liest die tatsächliche Vordergrundfarbe des aktuellen GTK-Themes aus,
    damit selbst gezeichneter (Cairo-)Text bei dunklen wie hellen Themes
    lesbar bleibt, statt eine feste Farbe zu verwenden."""
    ctx = widget.get_style_context()
    color = ctx.get_color(Gtk.StateFlags.NORMAL)
    return (color.red, color.green, color.blue)


def _short_amount(value):
    """Betrag ohne Nachkommastellen für Achsenbeschriftungen („12.345 €“)."""
    return f"{value:,.0f} €".replace(",", ".")


def _draw_band_chart(widget, cr, labels, series, band=None, zero_line=False, empty_text=""):
    """Liniendiagramm mit optionalem Streuband (Cashflow-Vorschau und
    Monte-Carlo-Korridor). series: dicts mit name, color (r, g, b), values,
    optional dashed; band: dict mit name, color, low, high."""
    width = widget.get_allocated_width()
    height = widget.get_allocated_height()
    fg = _widget_fg_color(widget)
    cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
    cr.set_font_size(11)
    n = len(labels)
    if n == 0 or not series:
        cr.set_source_rgba(*fg, 0.7)
        cr.move_to(20, height / 2)
        cr.show_text(empty_text)
        return False
    left, right, top, bottom = 84, 34, 30, 28
    plot_w = max(10, width - left - right)
    plot_h = max(10, height - top - bottom)

    values = [v for s in series for v in s["values"] if v is not None]
    if not values:
        cr.set_source_rgba(*fg, 0.7)
        cr.move_to(20, height / 2)
        cr.show_text(empty_text)
        return False
    if band:
        values += list(band["low"]) + list(band["high"])
    lo, hi = min(values), max(values)
    if hi - lo < 1e-9:
        lo, hi = lo - 1, hi + 1
    pad = (hi - lo) * 0.06
    if lo >= 0 and lo < 0.4 * hi:
        lo, hi = 0.0, hi + pad
    else:
        lo, hi = lo - pad, hi + pad

    def px(i):
        return left + (plot_w / 2 if n == 1 else i / (n - 1) * plot_w)

    def py(v):
        return top + (hi - v) / (hi - lo) * plot_h

    cr.set_line_width(1)
    for k in range(5):
        value = lo + (hi - lo) * k / 4
        y = py(value)
        cr.set_source_rgba(*fg, 0.16)
        cr.move_to(left, y)
        cr.line_to(left + plot_w, y)
        cr.stroke()
        text = _short_amount(value)
        cr.set_source_rgba(*fg, 0.75)
        cr.move_to(left - 8 - cr.text_extents(text).x_advance, y + 4)
        cr.show_text(text)
    if zero_line and lo < 0 < hi:
        cr.set_source_rgba(0.75, 0.22, 0.15, 0.7)
        cr.set_dash([6, 4])
        cr.move_to(left, py(0))
        cr.line_to(left + plot_w, py(0))
        cr.stroke()
        cr.set_dash([])

    step = max(1, math.ceil(n / 8))
    cr.set_source_rgba(*fg, 0.75)
    for i in range(0, n, step):
        text = str(labels[i])
        cr.move_to(px(i) - cr.text_extents(text).x_advance / 2, height - bottom + 18)
        cr.show_text(text)

    if band and n > 1:
        cr.set_source_rgba(*band["color"], 0.22)
        cr.move_to(px(0), py(band["high"][0]))
        for i in range(1, n):
            cr.line_to(px(i), py(band["high"][i]))
        for i in range(n - 1, -1, -1):
            cr.line_to(px(i), py(band["low"][i]))
        cr.close_path()
        cr.fill()

    for s in series:
        cr.set_source_rgb(*s["color"])
        cr.set_line_width(2.2)
        cr.set_dash([6, 4] if s.get("dashed") else [])
        if n == 1:
            cr.arc(px(0), py(s["values"][0]), 3, 0, 2 * math.pi)
            cr.fill()
            continue
        pen_down = False
        for i, v in enumerate(s["values"]):
            if v is None:  # Lücke: Linie beginnt später neu
                pen_down = False
                continue
            if not pen_down:
                cr.move_to(px(i), py(v))
                pen_down = True
            else:
                cr.line_to(px(i), py(v))
        cr.stroke()
    cr.set_dash([])

    x = left
    legend = ([(band["name"], band["color"], True)] if band else []) + \
             [(s["name"], s["color"], False) for s in series]
    for name, color, is_band in legend:
        cr.set_source_rgba(*color, 0.45 if is_band else 1.0)
        cr.rectangle(x, 10, 12, 8)
        cr.fill()
        cr.set_source_rgba(*fg, 0.9)
        cr.move_to(x + 17, 18)
        cr.show_text(name)
        x += 17 + cr.text_extents(name).x_advance + 16
    return False


def _help_button(explanation):
    """Erzeugt einen kleinen '?'-Button, der beim Klick ein Popover mit einer
    kurzen Erklärung zeigt. Für Fachbegriffe/Einstellungen gedacht, die nicht
    selbsterklärend sind (z. B. Teilfreistellung, Sparerpauschbetrag)."""
    button = Gtk.Button(label="?")
    button.set_relief(Gtk.ReliefStyle.NONE)
    button.set_size_request(26, 26)
    button.set_tooltip_text(explanation)

    popover = Gtk.Popover()
    popover.set_relative_to(button)
    label = Gtk.Label(label=explanation)
    label.set_line_wrap(True)
    label.set_max_width_chars(42)
    label.set_margin_top(8)
    label.set_margin_bottom(8)
    label.set_margin_start(8)
    label.set_margin_end(8)
    popover.add(label)
    label.show()

    button.connect("clicked", lambda w: popover.popup())
    return button


class ButtonRow(Gtk.Box):
    """Button-Leiste aus mehreren Zeilen, damit schmale Spalten das Fenster
    nicht verbreitern. Versteht pack_start() wie eine Gtk.Box;
    break_line() beginnt eine neue Zeile."""

    def __init__(self):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self._line = None
        self.break_line()

    def break_line(self):
        self._line = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        Gtk.Box.pack_start(self, self._line, False, False, 0)

    def pack_start(self, child, *_args):
        self._line.pack_start(child, False, False, 0)


def _nav_button(label_text, callback):
    """Erzeugt einen kompakten ◀/▶-Navigationsbutton. Wird an vier Stellen
    für die Vor-/Zurück-Navigation (Woche, Jahr, Kreisdiagramm-Monat,
    Sankey-Monat) verwendet, um die sich sonst wiederholende
    Button-Erstellung + Signalverbindung zu bündeln."""
    button = Gtk.Button(label=label_text)
    button.connect("clicked", callback)
    return button


def _run_message_dialog(parent, message_type, buttons, text, secondary_text=None):
    """Erzeugt, zeigt (modal) und schließt einen Gtk.MessageDialog in einem
    Aufruf; gibt die Response zurück (z. B. Gtk.ResponseType.OK). Bündelt die
    sonst an vier Stellen wiederholte Erzeugen/run/destroy-Boilerplate für
    Fehler-, Info- und Bestätigungs-Meldungen."""
    dialog = Gtk.MessageDialog(
        transient_for=parent, flags=0, message_type=message_type,
        buttons=buttons, text=text, secondary_text=secondary_text,
    )
    response = dialog.run()
    dialog.destroy()
    return response


# ---------------------------------------------------------------------------
# Hauptfenster
# ---------------------------------------------------------------------------

class MainWindow(Gtk.Window):
    def show_all(self):
        _center_inputs(self)
        super().show_all()

    def __init__(self):
        super().__init__(title="Plutos – Das Haushaltsbuch")
        self.set_default_size(1050, 680)
        self.store = FinanceStore()
        set_language(self.store.get_setting("language", "de"))
        self.set_title(tr("Plutos – Das Haushaltsbuch"))
        self.store.ensure_horizon(datetime.date.today())
        try:  # tägliches automatisches Datenbank-Backup; darf den Start nie verhindern
            self.store.create_db_backup()
        except Exception as exc:
            print(f"Automatisches Backup fehlgeschlagen: {exc}")

        self.sync_cfg = sync_tools.SyncConfig(DATA_DIR / "sync.json")
        self._startup_messages = []
        self._import_result = None       # letztes Inbox-Ergebnis (für die Hinweis-Karte)
        try:  # Sync/Inbox dürfen den Start nie verhindern
            self._sync_startup()
        except Exception as exc:
            print(f"Sync beim Start fehlgeschlagen: {exc}")

        self.selected_day = datetime.date.today()
        self.stats_month = datetime.datetime.strptime(self.store.current_period(), "%Y-%m").date()
        self.trend_months = 6
        self.current_etf_plan_id = None

        self.set_border_width(0)
        self.set_default_size(1300, 780)
        theme.apply_theme(self.store.get_setting("theme", "system"))

        self.stack = Gtk.Stack()
        self.stack.set_transition_type(Gtk.StackTransitionType.NONE)
        self.etf_tab_page = None
        pages = [
            ("overview", tr('Übersicht'), self._build_dashboard_tab),
            ("bookings", tr('Buchungen'), self._build_transactions_tab),
            ("budgets", tr('Budgets'), self._build_budgets_tab),
            ("goals", tr('Sparziele'), self._build_goals_tab),
            ("planning", tr('Finanzplanung'), self._build_planning_tab),
            ("etf", tr('ETF-Sparplan'), self._build_etf_tab),
            ("stats", tr('Auswertungen'), self._build_stats_tab),
            ("search", tr('Suche'), self._build_search_tab),
            ("export", tr('Export / Import'), self._build_export_tab),
        ]
        self.page_keys = [key for key, _label, _builder in pages]
        for key, _label, builder in pages:
            page = builder()
            if key == "etf":
                self.etf_tab_page = page
            if key != "overview":
                wrap = Gtk.Box()
                for side in ("start", "end", "top", "bottom"):
                    getattr(wrap, f"set_margin_{side}")(14)
                wrap.pack_start(page, True, True, 0)
                page = wrap
            self.stack.add_named(page, key)

        root = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        root.pack_start(self._build_sidebar(pages), False, False, 0)
        root.pack_start(self.stack, True, True, 0)
        self.add(root)
        self.stack.connect("notify::visible-child-name", self._on_page_changed)
        self._go_to("overview")

        self.connect("destroy", self._on_destroy)
        if self._startup_messages:
            GLib.timeout_add(400, self._show_startup_messages)
        GLib.timeout_add(1500, self._start_update_check)
        GLib.timeout_add(2500, lambda: self._refresh_status(force=True) and False)
        GLib.timeout_add_seconds(60, self._refresh_status_tick)
        

    # =====================================================================
    # Seitenleiste und Übersichtsseite
    # =====================================================================
    def _build_sidebar(self, pages):
        side = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        side.get_style_context().add_class("sidebar")
        side.set_size_request(224, -1)
        head = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        head.set_margin_start(14)
        head.set_margin_top(16)
        head.set_margin_bottom(14)
        head.pack_start(theme.make_label("Plutos", "brand"), False, False, 0)
        head.pack_start(theme.make_label(tr('Das Haushaltsbuch'), "muted"), False, False, 0)
        side.pack_start(head, False, False, 0)

        self.nav = Gtk.ListBox()
        self.nav.get_style_context().add_class("nav")
        self.nav.set_selection_mode(Gtk.SelectionMode.SINGLE)
        icons = {"overview": "overview", "bookings": "bookings", "budgets": "budgets",
                 "goals": "goals", "planning": "planning", "etf": "etf", "stats": "stats",
                 "search": "search", "export": "export"}
        self.nav_icons = []
        for key, label, _builder in pages:
            row = Gtk.ListBoxRow()
            row.page_key = key
            box = Gtk.Box(spacing=12)
            icon = NavIcon(icons[key], row)
            self.nav_icons.append(icon)
            box.pack_start(icon, False, False, 0)
            box.pack_start(Gtk.Label(label=label, xalign=0.0), True, True, 0)
            row.add(box)
            self.nav.add(row)
        self.nav.connect("row-selected", self._on_nav_row)
        side.pack_start(self.nav, False, False, 0)
        return side

    def _on_nav_row(self, listbox, row):
        for icon in self.nav_icons:
            icon.queue_draw()
        if row is not None and self.stack.get_visible_child_name() != row.page_key:
            self.stack.set_visible_child_name(row.page_key)

    def _go_to(self, key):
        self.stack.set_visible_child_name(key)
        self.nav.select_row(self.nav.get_row_at_index(self.page_keys.index(key)))
        if key == "overview":
            self._refresh_dashboard()

    def _on_page_changed(self, stack, _param):
        name = stack.get_visible_child_name()
        if name == "overview":
            self._refresh_dashboard()
        elif name == "planning":
            self._refresh_current_balance_display()       # inkl. Cashflow-Vorschau
        elif name == "export":
            self._refresh_report_months()

    def _build_dashboard_tab(self):
        self.dashboard_scroll = Gtk.ScrolledWindow()
        self.dashboard_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.dashboard_holder = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.dashboard_scroll.add(self.dashboard_holder)
        return self.dashboard_scroll

    def _kpi_card(self, title, value, sub, value_class=None):
        card, inner = make_card()
        inner.pack_start(theme.make_label(title, "card-title"), False, False, 0)
        v_label = theme.make_label(value, "kpi-value")
        if value_class:
            v_label.get_style_context().add_class(value_class)
        inner.pack_start(v_label, False, False, 0)
        s_label = theme.make_label(sub, "kpi-sub", wrap=True)
        inner.pack_start(s_label, False, False, 0)
        return card, inner

    def _card_header(self, inner, title, link_text=None, link_key=None):
        row = Gtk.Box()
        row.pack_start(theme.make_label(title, "card-title"), True, True, 0)
        if link_text:
            row.pack_end(make_link_button(link_text, lambda: self._go_to(link_key)), False, False, 0)
        inner.pack_start(row, False, False, 0)

    def _payday_card(self, pc, t):
        """„Bis zum nächsten Gehalt“: Resttage, voraussichtlich Übriges, Tagesbudget
        und wie viel davon in den Notgroschen kann."""
        card, lay = make_card()
        self._card_header(lay, tr('Bis zum nächsten Gehalt'), tr('Einstellen'), "planning")
        nxt = pc["next_payday"]
        when = f"{nxt.day:02d}.{nxt.month:02d}."
        head = Gtk.Box(spacing=10)
        head.pack_start(theme.make_label(
            tr('{0} Tage bis {1}').format(pc["days_left"], when) if pc["days_left"] != 1
            else tr('1 Tag bis {0}').format(when), "pace-amount"), False, False, 0)
        verdict = tr('im Plan') if pc["on_track"] else tr('wird knapp')
        chip = theme.make_label(verdict, "positive" if pc["on_track"] else "negative")
        chip.set_markup(f"<b>{GLib.markup_escape_text(verdict)}</b>")
        head.pack_start(chip, False, False, 0)
        lay.pack_start(head, False, False, 0)

        rows = [(tr('Heute auf dem Konto'), fmt_amount(pc["balance"]), None),
                (tr('Fest eingeplant bis dahin'), fmt_amount(-pc["known_out"] if pc["known_out"] else 0), None),
                (tr('Alltag (geschätzt, Ø {0} pro Tag)').format(fmt_amount(pc["avg_daily"])),
                 fmt_amount(-pc["est_variable"] if pc["est_variable"] else 0), None),
                (tr('Voraussichtlich übrig'), fmt_amount(pc["projected_leftover"]),
                 t["positive"] if pc["projected_leftover"] >= 0 else t["negative"])]
        grid = Gtk.Grid(column_spacing=12, row_spacing=3)
        for i, (label, value, color) in enumerate(rows):
            name = theme.make_label(label, "kpi-sub", wrap=True)
            name.set_hexpand(True)
            name.set_xalign(0.0) if hasattr(name, "set_xalign") else None
            val = Gtk.Label(xalign=1.0)
            if color:
                val.set_markup(f'<span foreground="{color}"><b>{GLib.markup_escape_text(value)}</b></span>')
            else:
                val.set_text(value)
            grid.attach(name, 0, i, 1, 1)
            grid.attach(val, 1, i, 1, 1)
        lay.pack_start(grid, False, False, 0)

        if pc["on_track"]:
            tip = tr('Davon in den Notgroschen: {0} (nach {1} Puffer). Spielraum: {2} pro Tag.').format(
                fmt_amount(pc["suggestion"]), fmt_amount(pc["buffer"]), fmt_amount(pc["daily_allowance"]))
        else:
            tip = tr('Bis zum Gehalt fehlen voraussichtlich {0} zum Puffer von {1}. Spielraum: {2} pro Tag.').format(
                fmt_amount(pc["buffer"] - pc["projected_leftover"]), fmt_amount(pc["buffer"]),
                fmt_amount(pc["daily_allowance"]))
        tip_label = Gtk.Label(xalign=0.0)
        tip_label.set_line_wrap(True)
        tip_label.set_markup(f"<b>{GLib.markup_escape_text(tip)}</b>")
        lay.pack_start(tip_label, False, False, 0)
        lay.pack_start(theme.make_label(
            tr('Seit dem letzten Gehalt ausgegeben: {0} (Tag {1} von {2}).').format(
                fmt_amount(pc["cycle_expense"]), pc["cycle_day"], pc["cycle_days"]),
            "kpi-sub", wrap=True), False, False, 0)
        if pc.get("low_history"):
            lay.pack_start(theme.make_label(
                tr('Hinweis: Die Schätzung für den Alltag beruht erst auf {0} Tagen Buchungen und ist noch ungenau.').format(pc["history_days"]), "kpi-sub", wrap=True), False, False, 0)
        return card

    def _month_summary_card(self, sm):
        """Kleine Rückschau auf den Vormonat – bleibt, bis man sie ausblendet."""
        t = theme.current()
        card, lay = make_card()
        year, mon = int(sm["month"][:4]), int(sm["month"][5:7])
        row = Gtk.Box()
        row.pack_start(theme.make_label(
            tr('Monatsabschluss {0}').format(period_text(self.store, sm["month"])), "card-title"), True, True, 0)
        row.pack_end(make_link_button(tr('Ausblenden'), lambda: self._dismiss_month_summary(sm["month"])), False, False, 0)
        row.pack_end(make_link_button(tr('Als PDF…'), lambda: self._on_export_month_pdf(sm["month"])), False, False, 0)
        row.pack_end(make_link_button(tr('Auswertungen'), lambda: self._go_to("stats")), False, False, 0)
        lay.pack_start(row, False, False, 0)

        saved = sm["saved"]
        head = theme.make_label("", "pace-amount")
        head.set_markup(f'<span foreground="{t["positive"] if saved >= 0 else t["negative"]}" size="x-large"><b>'
                        f'{GLib.markup_escape_text(tr("Gespart {0}").format(fmt_amount(saved)))}</b></span>')
        lay.pack_start(head, False, False, 0)
        lines = [tr('Einnahmen {0} · Ausgaben {1}').format(fmt_amount(sm["income"]), fmt_amount(sm["expense"]))]
        if sm["saving_rate"] is not None:
            lines[0] += " · " + tr('Sparquote {0:.0f} %').format(sm["saving_rate"] * 100)
        if sm["expense_change"] is not None:
            ch = sm["expense_change"] * 100
            lines.append(tr('Ausgaben {0}{1:.0f} % gegenüber dem Vormonat').format("+" if ch > 0 else "−", abs(ch)))
        top = sm["top_category"]
        if top:
            lines.append(tr('Größte Ausgabe: {0} {1} ({2}, {3:.0f} %)').format(
                top["icon"], top["name"], fmt_amount(top["amount"]), top["share"] * 100))
        if sm["budget_count"]:
            text = tr('Budgets: {0} von {1} eingehalten').format(sm["budgets_ok"], sm["budget_count"])
            if sm["budgets_over"]:
                text += " – " + tr('drüber: {0}').format(", ".join(
                    f"{b['icon']} {b['name']} (+{fmt_amount(b['over_by'])})" for b in sm["budgets_over"][:3]))
            lines.append(text)
        for text in lines:
            lay.pack_start(theme.make_label(text, "kpi-sub", wrap=True), False, False, 0)
        return card

    def _notice_card(self, title, lines, buttons):
        """Kleine Hinweis-Karte: Titel, Textzeilen, Link-Buttons rechts im Kopf."""
        card, lay = make_card()
        row = Gtk.Box()
        row.pack_start(theme.make_label(title, "card-title"), True, True, 0)
        for text, callback in reversed(buttons):
            row.pack_end(make_link_button(text, callback), False, False, 0)
        lay.pack_start(row, False, False, 0)
        for text in lines:
            lay.pack_start(theme.make_label(text, "kpi-sub", wrap=True), False, False, 0)
        return card

    def _import_notice_card(self, result):
        lines = [tr('{0} Buchung(en) aus {1} Datei(en) importiert.').format(result["imported"], result["files"])]
        if result.get("duplicates"):
            lines.append(tr('{0} davon sind mögliche Duplikate (gleicher Tag, gleicher Betrag).').format(result["duplicates"]))
        return self._notice_card(tr('Neu aus der Inbox'), lines, [
            (tr('Anzeigen'), self._on_show_import_review),
            (tr('Ausblenden'), self._dismiss_import_notice)])

    def _on_show_import_review(self):
        result = self._import_result
        if not result:
            return
        dialog = ImportReviewDialog(self, self.store, result["ids"], result.get("duplicate_ids", []))
        dialog.run()
        deleted = dialog.deleted
        dialog.destroy()
        if deleted:
            self._refresh_after_import_change()

    def _refresh_after_import_change(self):
        for name in ("_refresh_dashboard", "_refresh_day_list", "_refresh_budgets_tab",
                     "_refresh_week_view", "_refresh_stats"):
            fn = getattr(self, name, None)
            if fn:
                try:
                    fn()
                except Exception as exc:
                    print(f"Aktualisieren fehlgeschlagen ({name}): {exc}")

    def _dismiss_import_notice(self):
        self._import_result = None
        self._refresh_dashboard()

    def _year_summary_card(self, ys):
        t = theme.current()
        card, lay = make_card()
        row = Gtk.Box()
        row.pack_start(theme.make_label(tr('Jahresabschluss {0}').format(ys["year"]), "card-title"), True, True, 0)
        row.pack_end(make_link_button(tr('Ausblenden'), lambda: self._dismiss_year_summary(ys["year"])), False, False, 0)
        row.pack_end(make_link_button(tr('Auswertungen'), lambda: self._open_year_summary(ys["year"])), False, False, 0)
        lay.pack_start(row, False, False, 0)
        head = theme.make_label("", "pace-amount")
        head.set_markup(f'<span foreground="{t["positive"] if ys["saved"] >= 0 else t["negative"]}" size="x-large"><b>'
                        f'{GLib.markup_escape_text(tr("Gespart {0}").format(fmt_amount(ys["saved"])))}</b></span>')
        lay.pack_start(head, False, False, 0)
        for text in year_summary_lines(ys, tr, fmt_amount, months()):
            lay.pack_start(theme.make_label(text, "kpi-sub", wrap=True), False, False, 0)
        return card

    def _open_year_summary(self, year):
        self.stats_month = datetime.date(year, 1, 1)
        self._go_to("stats")
        self.stats_view_combo.set_active_id("jahresabschluss")
        self._refresh_stats()

    def _dismiss_year_summary(self, year):
        self.store.dismiss_year_summary(year)
        self._refresh_dashboard()

    # ----- Update-Hinweis -------------------------------------------------------
    def _start_update_check(self):
        if self.sync_cfg.check_updates:
            def work():
                found = update_check.check_for_update(APP_VERSION, self.sync_cfg.update_skipped)
                if found:
                    GLib.idle_add(self._on_update_found, found)
            threading.Thread(target=work, daemon=True).start()
        return False

    def _on_update_found(self, found):
        dialog = Gtk.MessageDialog(
            transient_for=self, flags=0, message_type=Gtk.MessageType.INFO,
            text=tr('Neue Version verfügbar'),
            secondary_text=tr('Plutos {0} ist erschienen (installiert: {1}).').format(found["tag"].lstrip("v"), APP_VERSION))
        dialog.add_button(tr('Später'), Gtk.ResponseType.CANCEL)
        dialog.add_button(tr('Diese Version überspringen'), Gtk.ResponseType.REJECT)
        dialog.add_button(tr('Zur Download-Seite'), Gtk.ResponseType.ACCEPT)
        can_install = self_update.can_self_update(found)
        if can_install:
            dialog.add_button(tr('Jetzt aktualisieren'), Gtk.ResponseType.APPLY)
            dialog.set_default_response(Gtk.ResponseType.APPLY)
        response = dialog.run()
        dialog.destroy()
        if response == Gtk.ResponseType.APPLY:
            self._start_self_update(found)
        elif response == Gtk.ResponseType.ACCEPT:
            try:
                Gtk.show_uri_on_window(self, found["url"], Gdk.CURRENT_TIME)
            except Exception as exc:
                print(f"Link öffnen fehlgeschlagen: {exc}")
        elif response == Gtk.ResponseType.REJECT:
            self.sync_cfg.update_skipped = found["tag"]
            self.sync_cfg.save()
        return False

    def _start_self_update(self, found):
        """Lädt und installiert das Update im Hintergrund (mit Fortschrittsfenster)."""
        try:  # erst die Datenbank sichern – im Hauptthread, dort liegt die Verbindung
            self.store.create_db_backup(force=True, label="vor-Update")
        except Exception as exc:
            d = Gtk.MessageDialog(transient_for=self, flags=0, message_type=Gtk.MessageType.WARNING,
                                  buttons=Gtk.ButtonsType.OK, text=tr('Aktualisieren'),
                                  secondary_text=tr('Die Sicherung der Datenbank vor dem Update ist fehlgeschlagen – das Update wurde nicht gestartet. ({0})').format(exc))
            d.run()
            d.destroy()
            return
        win = Gtk.Window(transient_for=self, modal=True, title=tr('Aktualisieren'),
                         default_width=360, deletable=False)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10, margin=18)
        box.pack_start(Gtk.Label(
            label=tr('Plutos {0} wird geladen …').format(found["tag"].lstrip("v"))), False, False, 0)
        bar = Gtk.ProgressBar()
        box.pack_start(bar, False, False, 0)
        win.add(box)
        win.show_all()
        state = {"pulse": True}

        def pulse():
            if state["pulse"]:
                bar.pulse()
            return win.get_visible()
        GLib.timeout_add(120, pulse)

        def progress(done, total):
            if total > 0:
                state["pulse"] = False
                GLib.idle_add(bar.set_fraction, min(0.99, done / total))

        def work():
            try:
                result = self_update.apply_update(found, progress=progress)
            except Exception as exc:
                result = {"error": str(exc)}
            GLib.idle_add(self._on_update_finished, win, result)
        threading.Thread(target=work, daemon=True).start()

    def _on_update_finished(self, win, result):
        win.destroy()

        def info(text, kind=Gtk.MessageType.INFO):
            d = Gtk.MessageDialog(transient_for=self, flags=0, message_type=kind,
                                  buttons=Gtk.ButtonsType.OK, text=tr('Aktualisieren'),
                                  secondary_text=text)
            d.run()
            d.destroy()
        if result.get("error"):
            info(tr('Das Update ist fehlgeschlagen:') + "\n" + tr(result["error"]), Gtk.MessageType.WARNING)
        elif result.get("manual"):
            info(tr('Das neue Image wurde geöffnet. Ziehe Plutos in den Ordner „Programme“, um die alte Version zu ersetzen.'))
        elif result.get("quit"):
            info(tr('Der Installer startet jetzt. Plutos wird dafür beendet.'))
            Gtk.main_quit()
        else:
            info(tr('Plutos wurde aktualisiert und startet jetzt neu.'))
            self_update.restart(result)
            Gtk.main_quit()
        return False

    def _dismiss_month_summary(self, month):
        self.store.dismiss_month_summary(month)
        self._refresh_dashboard()


    def _reminder_lines(self, items, limit=6, show_all=False):
        """(Symbol, Text, Farb-Rolle) je Erinnerung, höchstens `limit` Zeilen."""
        lines = []
        for it in items:
            if it["kind"] == "budget":
                spent, lim = fmt_amount(it["spent"]), fmt_amount(it["limit"])
                if it["level"] == "over":
                    lines.append(("⛔", tr('{0} {1}: Budget überschritten ({2} von {3})').format(
                        it["icon"], it["name"], spent, lim), "negative", it["category_id"]))
                elif it["level"] == "full":
                    lines.append(("⚠️", tr('{0} {1}: Budget ausgeschöpft ({2} von {3})').format(
                        it["icon"], it["name"], spent, lim), "warn", it["category_id"]))
                else:
                    lines.append(("⚠️", tr('{0} {1}: {2:.0f} % des Budgets verbraucht ({3} von {4})').format(
                        it["icon"], it["name"], it["percent"], spent, lim), "warn", it["category_id"]))
            elif it["kind"] == "goal":
                due = datetime.date.fromisoformat(it["date"]).strftime("%d.%m.%Y")
                key = (tr('Sparziel „{0}“: Zieldatum {1} ist überschritten, es fehlen noch {2}')
                       if it["overdue"] else tr('Sparziel „{0}“: Zieldatum {1}, es fehlen noch {2}'))
                lines.append(("🎯", key.format(it["name"], due, fmt_amount(it["missing"])),
                              "negative" if it["overdue"] else "warn", None))
            else:
                day = datetime.date.fromisoformat(it["date"])
                lines.append(("🔁", tr('Fällig am {0}: {1} {2} ({3})').format(
                    day.strftime("%d.%m."), it["icon"], it["text"], fmt_amount(it["amount"])), None, None))
        extra = len(lines) - limit
        if not show_all:
            lines = lines[:limit]
            if extra > 0:
                lines.append(("", tr('… und {0} weitere').format(extra), None, "more"))
        return lines

    def _reminders_card(self, items):
        card, lay = make_card()
        lay.pack_start(theme.make_label(tr('Erinnerungen'), "card-title"), False, False, 0)
        expanded = getattr(self, "_reminders_expanded", False)
        for icon, text, role, key in self._reminder_lines(items, show_all=expanded):
            row = Gtk.Box(spacing=8)
            sym = Gtk.Label(label=icon)
            sym.set_size_request(26, -1)
            row.pack_start(sym, False, False, 0)
            if key == "more":
                row.pack_start(make_link_button(text, self._expand_reminders), False, False, 0)
            else:
                row.pack_start(theme.make_label(text, role, wrap=True), True, True, 0)
                if key is not None:
                    mute = make_link_button(tr('Stumm schalten'), lambda cid=key: self._mute_budget_reminder(cid))
                    mute.set_tooltip_text(tr('Für dieses Budget nicht mehr erinnern'))
                    row.pack_end(mute, False, False, 0)
            lay.pack_start(row, False, False, 0)
        footer = Gtk.Box(spacing=8)
        footer.pack_end(make_link_button(tr('Erinnerungen anpassen…'), self._on_reminder_settings), False, False, 0)
        if expanded and len(self._reminder_lines(items, show_all=True)) > 6:
            footer.pack_end(make_link_button(tr('Weniger anzeigen'), self._collapse_reminders), False, False, 0)
        lay.pack_start(footer, False, False, 0)
        return card

    def _expand_reminders(self):
        self._reminders_expanded = True
        self._refresh_dashboard()
        self.dashboard_holder.show_all()

    def _collapse_reminders(self):
        self._reminders_expanded = False
        self._refresh_dashboard()
        self.dashboard_holder.show_all()

    def _mute_budget_reminder(self, category_id):
        self.store.set_budget_reminder(category_id, False)
        self._refresh_dashboard()
        self.dashboard_holder.show_all()

    def _on_reminder_settings(self, *_):
        dialog = ReminderSettingsDialog(self, self.store, self.store.current_period())
        dialog.show_all()
        if dialog.run() == Gtk.ResponseType.OK:
            dialog.save()
        dialog.destroy()
        self._refresh_dashboard()
        self.dashboard_holder.show_all()

    def _refresh_dashboard(self):
        if not hasattr(self, "dashboard_holder"):
            return
        for child in self.dashboard_holder.get_children():
            child.destroy()
        t = theme.current()
        d = self.store.dashboard_data()
        today = datetime.date.today()

        grid = Gtk.Grid(column_spacing=14, row_spacing=14, column_homogeneous=True)
        grid.set_margin_start(18)
        grid.set_margin_end(18)
        grid.set_margin_top(14)
        grid.set_margin_bottom(18)
        self.dashboard_holder.pack_start(grid, True, True, 0)

        header = Gtk.Box(spacing=12)
        header.pack_start(theme.make_label(tr('Übersicht'), "page-title"), False, False, 0)
        month = theme.make_label(period_text(self.store, d["month"]), "muted")
        month.set_valign(Gtk.Align.END)
        month.set_margin_bottom(3)
        header.pack_start(month, False, False, 0)
        grid.attach(header, 0, 0, 6, 1)

        # --- Erinnerungen -------------------------------------------------------
        reminders = self.store.reminders()
        if reminders:
            grid.attach(self._reminders_card(reminders), 0, 1, 6, 1)

        # --- Hinweise: Inbox-Import, Jahres- und Monatsabschluss -------------
        extras = []
        if self._import_result:
            extras.append(self._import_notice_card(self._import_result))
        year_summary = self.store.pending_year_summary()
        if year_summary:
            extras.append(self._year_summary_card(year_summary))
        summary = self.store.pending_month_summary()
        if summary:
            extras.append(self._month_summary_card(summary))
        try:  # Hinweise aus den Auswertungen dürfen die Übersicht nie verhindern
            upcoming = self.store.upcoming_bookings(30)
            if upcoming and upcoming["first_negative"]:
                neg = datetime.date.fromisoformat(upcoming["first_negative"]["date"])
                extras.append(self._notice_card(tr('Kontostand im Blick'), [
                    tr('Kontostand könnte am {0}.{1}. unter 0 fallen (voraussichtlich {2}). Grundlage sind die schon eingetragenen Buchungen der nächsten 30 Tage.').format(
                        f"{neg.day:02d}", f"{neg.month:02d}", fmt_amount(upcoming["first_negative"]["balance"]))],
                    [(tr('Kommende Buchungen'), lambda: self._go_to("planning"))]))
            anomalies = self.store.spending_anomalies()
            if anomalies:
                lines = []
                for a in anomalies[:5]:
                    if a["new"]:
                        lines.append(tr('{0} {1}: {2} – in den Vormonaten keine Ausgaben').format(
                            a["icon"], a["category_name"], fmt_amount(a["spent"])))
                    else:
                        lines.append(tr('{0} {1}: {2} – Ø {3} (×{4})').format(
                            a["icon"], a["category_name"], fmt_amount(a["spent"]),
                            fmt_amount(a["average"]), f"{a['ratio']:.1f}".replace(".", ",")))
                lines.append(tr('Verglichen wird mit dem Durchschnitt der bis zu 6 Zeiträume davor.'))
                extras.append(self._notice_card(tr('Auffällige Ausgaben'), lines,
                                                [(tr('Auswertungen'), lambda: self._go_to("stats"))]))
        except Exception as exc:
            print(f"Hinweise für die Übersicht fehlgeschlagen: {exc}")
        if extras:
            wrapper = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
            for card in extras:
                wrapper.pack_start(card, False, False, 0)
            grid.attach(wrapper, 0, 2, 6, 1)

        # --- Kennzahlen ---------------------------------------------------
        bd = d["balance"]
        if bd is None:
            card1, _ = self._kpi_card(tr('Kontostand'), "–",
                                      tr('Kontostand in der Finanzplanung hinterlegen'))
        elif d["pocket_enabled"] or len(bd["accounts"]) > 1:
            parts = [f"{a['name']} {fmt_amount(a['balance'])}" for a in bd["accounts"] if a["balance"] is not None]
            if d["pocket_enabled"]:
                parts.append(f"{tr('Notgroschen')} {fmt_amount(bd['pocket'])}")
            card1, _ = self._kpi_card(tr('Gesamtvermögen'), fmt_amount(bd["total"]), " · ".join(parts))
        else:
            card1, _ = self._kpi_card(tr('Kontostand'), fmt_amount(bd["giro"]), tr('Berechnet bis heute'))
        grid.attach(card1, 0, 3, 2, 1)

        saldo = d["income_sofar"] - d["expense_sofar"]
        sub = tr('Einnahmen {0} · Ausgaben {1}').format(fmt_amount(d["income_sofar"]), fmt_amount(d["expense_sofar"]))
        if d["expense_planned"] - d["expense_sofar"] > 0.005:
            sub += "\n" + tr('Bis Zyklusende geplant: {0} Ausgaben' if d["period_mode"] == "cycle"
                              else 'Bis Monatsende geplant: {0} Ausgaben').format(
                fmt_amount(d["expense_planned"] - d["expense_sofar"]))
        card2, _ = self._kpi_card((tr('Saldo im Zyklus') if d["period_mode"] == "cycle"
                                   else tr('Saldo im {0}').format(months()[today.month - 1])),
                                  fmt_amount(saldo), sub, "positive" if saldo >= 0 else "negative")
        grid.attach(card2, 2, 3, 2, 1)

        emergency = next((g for g in d["goals"] if g["name"] == "Notgroschen"), None)
        if emergency and emergency["target"] > 0:
            pct = emergency["current"] / emergency["target"] * 100
            sub3 = tr('von {0} · {1} %').format(fmt_amount(emergency["target"]), f"{pct:.0f}")
            cov = self.store.emergency_coverage()
            if cov and cov["fixed_months"] and cov["amount"] > 0:
                sub3 += "\n" + tr('reicht für {0} Monate Fixkosten').format(f"{cov['fixed_months']:.1f}")
            card3, inner3 = self._kpi_card(tr('Notgroschen'), fmt_amount(emergency["current"]), sub3)
            inner3.pack_start(ProgressRow("", "", emergency["current"] / emergency["target"],
                                          t["accent"]), False, False, 0)
        else:
            card3, inner3 = self._kpi_card(tr('Notgroschen'), "–", tr('Noch nicht eingerichtet'))
            inner3.pack_start(make_link_button(tr('In der Finanzplanung einrichten'),
                                               lambda: self._go_to("planning")), False, False, 0)
        grid.attach(card3, 4, 3, 2, 1)

        # --- Ausgabentempo ------------------------------------------------
        pace, pl = make_card()
        self._card_header(pl, tr('Ausgabentempo'))
        elapsed = d["day"] / d["days_in_month"]
        if d["baseline"]:
            ratio = d["expense_sofar"] / d["baseline"]
            basis = tr('deines Budgets') if d["baseline_kind"] == "budget" else tr('eines üblichen Monats')
            if ratio <= elapsed + 0.05:
                verdict, vclass = tr('im Rahmen'), "positive"
            elif ratio <= 1.0:
                verdict, vclass = tr('schneller als der Monat'), "warn"
            else:
                verdict, vclass = tr('über dem Rahmen'), "negative"
            head = Gtk.Box(spacing=10)
            head.pack_start(theme.make_label(
                tr('{0} von {1}').format(fmt_amount(d["expense_sofar"]), fmt_amount(d["baseline"])),
                "pace-amount"), False, False, 0)
            chip = theme.make_label(verdict, vclass)
            chip.set_markup(f"<b>{GLib.markup_escape_text(verdict)}</b>")
            head.pack_start(chip, False, False, 0)
            pl.pack_start(head, False, False, 0)
            bar = PaceBar()
            bar.set_values(ratio, elapsed)
            pl.pack_start(bar, False, False, 0)
            pl.pack_start(theme.make_label(
                tr('Tag {0} von {1}: {2} % des Zyklus sind vorbei, {3} % {4} ausgegeben.' if d["period_mode"] == "cycle"
                 else 'Tag {0} von {1}: {2} % des Monats sind vorbei, {3} % {4} ausgegeben.').format(
                    d["day"], d["days_in_month"], f"{elapsed * 100:.0f}", f"{ratio * 100:.0f}", basis),
                "kpi-sub", wrap=True), False, False, 0)
        else:
            pl.pack_start(theme.make_label(
                tr('Sobald Budgets gesetzt sind oder Buchungen aus Vormonaten vorliegen, zeigt Plutos hier, ob du im Rahmen bleibst.'),
                "kpi-sub", wrap=True), False, False, 0)
        payday = self.store.payday_cycle()
        if payday:
            grid.attach(pace, 0, 4, 3, 1)
            grid.attach(self._payday_card(payday, t), 3, 4, 3, 1)
        else:
            grid.attach(pace, 0, 4, 6, 1)

        # --- Budgets ------------------------------------------------------
        bcard, bl = make_card(spacing=8)
        self._card_header(bl, (tr('Budgets im Zyklus') if d["period_mode"] == "cycle" else tr('Budgets im Monat')), tr('Alle ansehen'), "budgets")
        if d["top_budgets"]:
            for b in d["top_budgets"]:
                color = {"over": t["negative"], "warn": t["warn"], "full": t["warn"]}.get(b["level"], t["accent"])
                bl.pack_start(ProgressRow(f"{b['icon']}  {b['name']}",
                                          f"{fmt_amount(b['spent'])} / {fmt_amount(b['limit'])}",
                                          b["spent"] / b["limit"], color), False, False, 0)
        else:
            bl.pack_start(theme.make_label(tr('Noch keine Budgets für diesen Monat.'), "kpi-sub"), False, False, 0)
            bl.pack_start(make_link_button(tr('Budget setzen'), lambda: self._go_to("budgets")), False, False, 0)
        grid.attach(bcard, 0, 5, 3, 1)

        # --- Sparziele ----------------------------------------------------
        gcard, gl = make_card(spacing=8)
        self._card_header(gl, tr('Sparziele'), tr('Alle ansehen'), "goals")
        goals = [g for g in d["goals"] if g["target"] > 0][:5]
        if goals:
            for g in goals:
                gl.pack_start(ProgressRow(g["name"],
                                          f"{fmt_amount(g['current'])} / {fmt_amount(g['target'])}",
                                          g["current"] / g["target"], t["accent"]), False, False, 0)
        else:
            gl.pack_start(theme.make_label(tr('Noch keine Sparziele angelegt.'), "kpi-sub"), False, False, 0)
            gl.pack_start(make_link_button(tr('Sparziel anlegen'), lambda: self._go_to("goals")), False, False, 0)
        grid.attach(gcard, 3, 5, 3, 1)

        # --- Verlauf ------------------------------------------------------
        tcard, tl = make_card()
        self._card_header(tl, tr('Letzte 6 Monate'), tr('Auswertungen'), "stats")
        legend = theme.make_label("", "muted")
        legend.set_markup(f'<span foreground="{t["positive"]}">■</span> {GLib.markup_escape_text(tr("Einnahmen"))}   '
                          f'<span foreground="{t["accent"]}">■</span> {GLib.markup_escape_text(tr("Ausgaben"))}')
        tl.pack_start(legend, False, False, 0)
        trend = MiniTrend()
        trend.set_rows([(months_short()[int(r["month"][5:]) - 1], r["income"], r["expense"],
                         r["month"] == d["month"]) for r in d["trend"]])
        tl.pack_start(trend, True, True, 0)
        grid.attach(tcard, 0, 6, 3, 1)

        # --- Letzte Buchungen ---------------------------------------------
        rcard, rl = make_card(spacing=6)
        self._card_header(rl, tr('Letzte Buchungen'), tr('Alle ansehen'), "bookings")
        if d["recent"]:
            for r in d["recent"]:
                row = Gtk.Box(spacing=8)
                day = datetime.date.fromisoformat(r["date"])
                date_label = theme.make_label(f"{day.day:02d}.{day.month:02d}.", "muted")
                date_label.set_size_request(46, -1)
                text = (r["description"] or r["category_name"]).strip()
                name = Gtk.Label(label=f"{r['icon']}  {text}", xalign=0.0)
                name.set_ellipsize(Pango.EllipsizeMode.END)
                amount = Gtk.Label(label=fmt_amount(r["amount"]), xalign=1.0)
                if r["amount"] > 0:
                    amount.get_style_context().add_class("positive")
                row.pack_start(date_label, False, False, 0)
                row.pack_start(name, True, True, 0)
                row.pack_end(amount, False, False, 0)
                rl.pack_start(row, False, False, 0)
        else:
            rl.pack_start(theme.make_label(tr('Noch keine Buchungen.'), "kpi-sub"), False, False, 0)
            rl.pack_start(make_link_button(tr('Buchung hinzufügen'), lambda: self._go_to("bookings")), False, False, 0)
        grid.attach(rcard, 3, 6, 3, 1)
        self.dashboard_holder.show_all()

# =====================================================================
# Tab 1: Buchungen (Kalenderansicht)
# =====================================================================

    def _shift_calendar_month(self, delta):
        """Wechselt den Monat der Kalenderansicht."""

        self.month_display_date = add_months(
            self.month_display_date,
            delta
        )

        self.store.ensure_horizon(
            self.month_display_date
        )

        self._refresh_custom_calendar()
        self._refresh_month_balance()
        self._refresh_budgets_tab()


    def _refresh_custom_calendar(self):
        """Aktualisiert die Monatsansicht mit stabilen Kalenderfeldgrößen."""

        if not hasattr(self, "month_day_buttons"):
            return

        year = self.month_display_date.year
        month = self.month_display_date.month

        # ---------------------------------------------------------------
        # Monatsüberschrift
        # ---------------------------------------------------------------

        self.custom_calendar_month_label.set_markup(
            tr('<b>{0}</b>').format(month_label(self.month_display_date))
        )

        # ---------------------------------------------------------------
        # Erster Tag des Monats
        # ---------------------------------------------------------------

        first_day = datetime.date(
            year,
            month,
            1
        )

        start_offset = first_day.weekday()

        # ---------------------------------------------------------------
        # Anzahl Tage des Monats
        # ---------------------------------------------------------------

        if month == 12:
            next_month = datetime.date(
                year + 1,
                1,
                1
            )
        else:
            next_month = datetime.date(
                year,
                month + 1,
                1
            )

        days_in_month = (
            next_month - first_day
        ).days

        # ---------------------------------------------------------------
        # Vorheriger Monat
        # ---------------------------------------------------------------

        if month == 1:
            prev_year = year - 1
            prev_month = 12
        else:
            prev_year = year
            prev_month = month - 1

        prev_month_start = datetime.date(
            prev_year,
            prev_month,
            1
        )

        if prev_month == 12:
            after_prev = datetime.date(
                prev_year + 1,
                1,
                1
            )
        else:
            after_prev = datetime.date(
                prev_year,
                prev_month + 1,
                1
            )

        prev_days = (
            after_prev - prev_month_start
        ).days

        today = datetime.date.today()

        # ---------------------------------------------------------------
        # Kalenderwochen aktualisieren
        # ---------------------------------------------------------------

        for row in range(6):

            monday_index = (
                row * 7 - start_offset
            )

            monday_date = (
                first_day
                + datetime.timedelta(
                    days=monday_index
                )
            )

            kw = monday_date.isocalendar().week

            self.calendar_week_labels[row].set_markup(
                tr('<span foreground="#777777">{0:02d}</span>').format(kw)
            )

        # ---------------------------------------------------------------
        # 42 Kalenderfelder
        # ---------------------------------------------------------------

        for index, (button, label) in enumerate(
            self.month_day_buttons
        ):

            day_number = (
                index - start_offset + 1
            )

            # -----------------------------------------------------------
            # Datum bestimmen
            # -----------------------------------------------------------

            if day_number < 1:

                d = datetime.date(
                    prev_year,
                    prev_month,
                    prev_days + day_number
                )

            elif day_number > days_in_month:

                d = datetime.date(
                    year,
                    month,
                    days_in_month
                ) + datetime.timedelta(
                    days=day_number - days_in_month
                )

            else:

                d = datetime.date(
                    year,
                    month,
                    day_number
                )

            button._calendar_date = d

            # -----------------------------------------------------------
            # Buchungen
            # -----------------------------------------------------------

            rows = self.store.list_transactions_for_day(
                d.isoformat()
            )

            income = sum(
                r["amount"]
                for r in rows
                if r["amount"] > 0
            )

            expense = sum(
                -r["amount"]
                for r in rows
                if r["amount"] < 0
            )

            saldo = income - expense

            has_transactions = bool(rows)

            # -----------------------------------------------------------
            # Saldo-Farbe
            # -----------------------------------------------------------

            if saldo > 0:
                saldo_color = theme.current()["positive"]
            elif saldo < 0:
                saldo_color = theme.current()["negative"]
            else:
                saldo_color = theme.current()["muted"]

            # -----------------------------------------------------------
            # Grunddarstellung
            #
            # Immer exakt zwei Zeilen.
            # -----------------------------------------------------------

            if has_transactions:

                markup = (
                    f"<b>{d.day}</b>\n"
                    f'<span foreground="{saldo_color}">'
                    f"{fmt_amount(saldo)}"
                    f"</span>"
                )

            else:

                markup = (
                    f"{d.day}\n"
                    f'<span foreground="{theme.current()["muted"]}">–</span>'
                )

            # -----------------------------------------------------------
            # HEUTE
            # -----------------------------------------------------------

            if d == today and d != self.selected_day:

                if has_transactions:

                    markup = (
                        f'<span foreground="{theme.current()["accent"]}">'
                        f"<b>{d.day}</b>"
                        "</span>\n"
                        f'<span foreground="{saldo_color}">'
                        f"{fmt_amount(saldo)}"
                        "</span>"
                    )

                else:

                    markup = (
                        f'<span foreground="{theme.current()["accent"]}">'
                        f"<b>{d.day}</b>"
                        "</span>\n"
                        f'<span foreground="{theme.current()["muted"]}">–</span>'
                    )

            # -----------------------------------------------------------
            # AUSGEWÄHLTER TAG
            # -----------------------------------------------------------

            if d == self.selected_day:

                if has_transactions:

                    markup = (
                        f'<span background="{theme.current()["accent"]}" foreground="{theme.current()["accent_text"]}">'
                        f"<b>{d.day}</b>"
                        "</span>\n"
                        f'<span foreground="{saldo_color}">'
                        f"{fmt_amount(saldo)}"
                        "</span>"
                    )

                else:

                    markup = (
                        f'<span background="{theme.current()["accent"]}" foreground="{theme.current()["accent_text"]}">'
                        f"<b>{d.day}</b>"
                        "</span>\n"
                        f'<span foreground="{theme.current()["muted"]}">–</span>'
                    )

            label.set_markup(markup)

            # -----------------------------------------------------------
            # Opacity
            # -----------------------------------------------------------

            if (
                d.month != month
                or d.year != year
            ):
                opacity = 0.35
            else:
                opacity = 1.0

            if d.weekday() >= 5:
                opacity = min(
                    opacity,
                    0.85
                )

            label.set_opacity(opacity)

            # -----------------------------------------------------------
            # Tooltip
            # -----------------------------------------------------------

            if rows:

                tooltip = (
                    tr('{0}\nEinnahmen: {1}\nAusgaben: {2}\nSaldo: {3}').format(d.strftime('%d.%m.%Y'), fmt_amount(income), fmt_amount(expense), fmt_amount(saldo))
                )

            else:

                tooltip = d.strftime(
                    "%d.%m.%Y"
                )

            button.set_tooltip_text(
                tooltip
            )

            # -----------------------------------------------------------
            # GTK-Auswahl deaktivieren
            # -----------------------------------------------------------

            button.unset_state_flags(
                Gtk.StateFlags.SELECTED
            )

            # -----------------------------------------------------------
            # FESTE GRÖSSE
            # -----------------------------------------------------------

            button.show_all()

    def _on_custom_calendar_day_clicked(
        self,
        button
    ):
        """Einfachklick auf einen Kalendertag."""

        d = getattr(
            button,
            "_calendar_date",
            None
        )

        if d is None:
            return

        # Angeclickten Tag auswählen
        self.selected_day = d

        # Falls Tag aus anderem Monat stammt,
        # direkt in diesen Monat wechseln.
        if (
            d.year != self.month_display_date.year
            or d.month != self.month_display_date.month
        ):

            self.month_display_date = d.replace(
                day=1
            )

            self.store.ensure_horizon(
                self.month_display_date
            )

        # Kalender aktualisieren
        self._refresh_custom_calendar()

        # Tagesliste aktualisieren
        self._refresh_day_list()

        # Monatssaldo aktualisieren
        self._refresh_month_balance()

        # Budgets aktualisieren
        self._refresh_budgets_tab()


    def _on_custom_calendar_key_press(
        self,
        button,
        event
    ):
        """Enter auf einem Kalendertag öffnet neue Buchung."""

        if event.keyval in (
            Gdk.KEY_Return,
            Gdk.KEY_KP_Enter
        ):

            d = getattr(
                button,
                "_calendar_date",
                None
            )

            if d is None:
                return False

            self.selected_day = d

            # Bei Enter auf einen anderen Monat
            # in diesen Monat wechseln.
            if (
                d.year != self.month_display_date.year
                or d.month != self.month_display_date.month
            ):

                self.month_display_date = d.replace(
                    day=1
                )

                self.store.ensure_horizon(
                    self.month_display_date
                )

            dialog = TransactionDialog(
                self,
                self.store,
                d
            )

            if dialog.run() == Gtk.ResponseType.OK:
                dialog.save()

            dialog.destroy()

            self._after_transactions_changed()

            return True

        return False


    def _on_custom_calendar_button_press(
        self,
        button,
        event
    ):
        """Doppelklick auf einen Kalendertag öffnet neue Buchung."""

        if event.type == Gdk.EventType._2BUTTON_PRESS:

            d = getattr(
                button,
                "_calendar_date",
                None
            )

            if d is None:
                return False

            self.selected_day = d

            # Bei Doppelklick auf einen anderen Monat
            # in diesen Monat wechseln.
            if (
                d.year != self.month_display_date.year
                or d.month != self.month_display_date.month
            ):

                self.month_display_date = d.replace(
                    day=1
                )

                self.store.ensure_horizon(
                    self.month_display_date
                )

            dialog = TransactionDialog(
                self,
                self.store,
                d
            )

            if dialog.run() == Gtk.ResponseType.OK:
                dialog.save()

            dialog.destroy()

            self._after_transactions_changed()

            return True

        return False


    def _build_transactions_tab(self):

        root = Gtk.Box(
            orientation=Gtk.Orientation.HORIZONTAL,
            spacing=10
        )

        root.set_border_width(0)

        # ================================================================
        # LINKE SEITE
        # ================================================================

        left_box = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=5
        )

        # Die Monatsansicht darf niemals kleiner werden, nur weil der
        # aktuell angezeigte Monat keine Buchungen enthält.
        # 414 px entsprechen 8 Kalender-Spalten à 50 px + 7 Abstände à 2 px.
        left_box.set_size_request(
            600,
            -1
        )

        root.pack_start(
            left_box,
            False,
            False,
            0
        )

        # ================================================================
        # ANSICHT AUSWÄHLEN
        # ================================================================

        self.view_switcher_combo = Gtk.ComboBoxText()

        self.view_switcher_combo.append(
            "monat",
            tr('Monatsansicht')
        )

        self.view_switcher_combo.append(
            "woche",
            tr('Wochenansicht')
        )

        self.view_switcher_combo.append(
            "jahr",
            tr('Jahresansicht')
        )

        self.view_switcher_combo.set_active_id(
            "monat"
        )

        self.view_switcher_combo.connect(
            "changed",
            self._on_view_switch_changed
        )

        left_box.pack_start(
            self.view_switcher_combo,
            False,
            False,
            0
        )

        # ================================================================
        # STACK
        # ================================================================

        self.view_stack = Gtk.Stack()

        self.view_stack.set_transition_type(
            Gtk.StackTransitionType.CROSSFADE
        )

        left_box.pack_start(
            self.view_stack,
            True,
            True,
            0
        )

        # ================================================================
        # MONATSANSICHT
        # ================================================================

        month_page = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=5
        )

        # Feste Mindestfläche für die komplette Monatsansicht.
        # Dadurch kann GTK bei einem Monat ohne Buchungen weder Höhe noch
        # Breite aus den kleineren Label-Inhalten ableiten.
        month_page.set_size_request(
            600,
            327
        )

        # ================================================================
        # MONATSNAVIGATION
        # ================================================================

        month_nav = Gtk.Box(
            orientation=Gtk.Orientation.HORIZONTAL,
            spacing=5
        )

        prev_month_btn = _nav_button(
            "◀",
            lambda w: self._shift_calendar_month(-1)
        )

        month_nav.pack_start(
            prev_month_btn,
            False,
            False,
            0
        )

        self.custom_calendar_month_label = Gtk.Label()

        self.custom_calendar_month_label.set_markup(
            tr('<b>Monat</b>')
        )

        month_nav.pack_start(
            self.custom_calendar_month_label,
            True,
            False,
            0
        )

        next_month_btn = _nav_button(
            "▶",
            lambda w: self._shift_calendar_month(1)
        )

        month_nav.pack_start(
            next_month_btn,
            False,
            False,
            0
        )

        today_month_btn = Gtk.Button(
            label=tr('Heute')
        )

        today_month_btn.connect(
            "clicked",
            self._goto_current_month
        )

        month_nav.pack_start(
            today_month_btn,
            False,
            False,
            0
        )

        month_page.pack_start(
            month_nav,
            False,
            False,
            0
        )

                                              
        # ================================================================
        # KALENDER MIT KW-SPALTE
        # ================================================================

        # Ein einziges Grid für KW + Kalender.
        # Dadurch haben KW-Zahlen und Kalendertage garantiert
        # exakt dieselben Zeilenhöhen und können nicht verrutschen.
       
        # Kein Gtk.Grid für die eigentliche Monatsgeometrie:
        # Gtk.Grid kann die Zeilenhöhe aus dem Inhalt neu berechnen.
        # Bei einem Monat ohne Buchungen ist dieser Inhalt kleiner und die
        # Ansicht kann dadurch zusammengestaucht werden.
        # Gtk.Fixed hält dagegen die Position und Größe jeder Zelle unabhängig
        # vom Textinhalt konstant. Die normalen Gtk.Button/Gtk.Label bleiben
        # dabei vollständig erhalten – inklusive Schrift, Farben und Buchungen.
        calendar_grid = Gtk.Fixed()

        # Exakte, unveränderliche Kalenderfläche:
        # KW-Spalte 40 px + 7 × 50 px, jeweils 2 px Abstand.
        # Höhe: Kopfzeile + 6 Wochenzeilen = 7 × 45 px + 6 × 2 px.
        calendar_grid.set_size_request(
            600,
            327
        )

        calendar_grid.set_halign(
            Gtk.Align.START
        )

        calendar_grid.set_valign(
            Gtk.Align.START
        )



        # ================================================================
        # KW-SPALTE
        # ================================================================

        self.calendar_week_labels = []

        kw_header = Gtk.Label(
            label=tr('KW')
        )

        kw_header.set_markup(
            tr('<span foreground="#777777"><b>KW</b></span>')
        )

        kw_header.set_xalign(0.5)
        kw_header.set_yalign(0.5)

        # KW-Spalte bekommt eine feste Breite.
        kw_header.set_size_request(
            40,
            45
        )

        calendar_grid.put(
            kw_header,
            0,
            0
        )


        # ================================================================
        # WOCHENTAGE
        # ================================================================

        weekday_names = weekdays_short()

        for col, name in enumerate(
            weekday_names,
            start=1
        ):

            label = Gtk.Label()

            label.set_markup(
                tr('<b>{0}</b>').format(name)
            )

            label.set_xalign(0.5)
            label.set_yalign(0.5)

            # Feste Breite verhindert, dass lange Inhalte
            # die Kalender-Spalten verschieben.
            label.set_size_request(
                78,
                45
            )

            calendar_grid.put(
                label,
                42 + (col - 1) * 80,
                0
            )


        # ================================================================
        # KW-ZEILEN
        # ================================================================

        for row in range(6):

            kw_label = Gtk.Label()

            kw_label.set_size_request(
                40,
                45
            )

            kw_label.set_xalign(0.5)
            kw_label.set_yalign(0.5)


            self.calendar_week_labels.append(
                kw_label
            )

            calendar_grid.put(
                kw_label,
                0,
                47 + row * 47
            )


        # ================================================================
        # 42 KALENDERFELDER
        # ================================================================

        self.month_day_buttons = []

        for row in range(6):

            for col in range(7):

                # --------------------------------------------------------
                # FESTE KALENDERZELLE
                # --------------------------------------------------------

                button = Gtk.Button()

                button.set_relief(
                    Gtk.ReliefStyle.NONE
                )

                # WICHTIG:
                # Die Kalenderzelle hat immer exakt diese Größe.
                button.set_size_request(
                    78,
                    45
                )

                button.set_hexpand(False)
                button.set_vexpand(False)

                button.set_halign(
                    Gtk.Align.CENTER
                )

                button.set_valign(
                    Gtk.Align.CENTER
                )

                # --------------------------------------------------------
                # LABEL
                # --------------------------------------------------------

                # --------------------------------------------------------
                # FESTE ZELLENHÖHE
                # --------------------------------------------------------
                # Die Kalenderzelle selbst bestimmt die Größe. Der Text
                # darf die GTK-Mindesthöhe der Grid-Zeile NICHT beeinflussen.
                # Deshalb bekommt das Label eine exakt begrenzte
                # Ein-Zeilen-Pango-Layoutfläche; der Text enthält weiterhin
                # den Zeilenumbruch zwischen Tag und Betrag.

                label = Gtk.Label()
                label.set_justify(Gtk.Justification.CENTER)
                label.set_xalign(0.5)
                label.set_yalign(0.5)
                label.set_halign(Gtk.Align.CENTER)
                label.set_valign(Gtk.Align.CENTER)
                label.set_hexpand(False)
                label.set_vexpand(False)

                # Exakte Zeichenfläche innerhalb der 50x45px-Zelle.
                # Keine zusätzliche Höhe aus langem Betrags-Text.
                label.set_size_request(76, 40)
                label.set_line_wrap(False)
                label.set_max_width_chars(8)
                label.set_ellipsize(Pango.EllipsizeMode.END)
                label.set_single_line_mode(False)

                button.add(label)

                # --------------------------------------------------------
                # KLICK
                # --------------------------------------------------------

                button.connect(
                    "clicked",
                    self._on_custom_calendar_day_clicked
                )

                # --------------------------------------------------------
                # DOPPELKLICK
                # --------------------------------------------------------

                button.connect(
                    "button-press-event",
                    self._on_custom_calendar_button_press
                )

                # --------------------------------------------------------
                # ENTER
                # --------------------------------------------------------

                button.connect(
                    "key-press-event",
                    self._on_custom_calendar_key_press
                )

                # --------------------------------------------------------
                # INS GRID
                # --------------------------------------------------------

                calendar_grid.put(
                    button,
                    42 + col * 80,
                    47 + row * 47
                )

                self.month_day_buttons.append(
                    (
                        button,
                        label
                    )
                )



        # ================================================================
        # KALENDER-CONTAINER
        # ================================================================

        calendar_container = Gtk.Box(
            orientation=Gtk.Orientation.HORIZONTAL,
            spacing=0
        )

        calendar_container.set_halign(
            Gtk.Align.START
        )

        calendar_container.set_valign(
            Gtk.Align.START
        )

        calendar_container.pack_start(
            calendar_grid,
            False,
            False,
            0
        )



        # ================================================================
        # KALENDER IN DIE MONATSANSICHT
        # ================================================================

        month_page.pack_start(
            calendar_container,
            False,
            False,
            0
        )

        # ================================================================
        # MONATSSALDO
        # ================================================================

        self.month_balance_label = Gtk.Label(
            xalign=0
        )

        self.month_balance_label.set_line_wrap(
            True
        )

        month_page.pack_start(
            self.month_balance_label,
            False,
            False,
            0
        )

        # ================================================================
        # HINWEIS
        # ================================================================

        legend = Gtk.Label(
            xalign=0
        )

        legend.set_markup(
            tr('<b>Fett</b> = Buchung(en)\n<b>Klick</b> = Tagesbuchungen anzeigen\n<b>Doppelklick / Enter</b> = Neue Buchung')
        )

        legend.set_line_wrap(
            True
        )

        legend.set_max_width_chars(
            42
        )

        month_page.pack_start(
            legend,
            False,
            False,
            0
        )

        self.view_stack.add_named(
            month_page,
            "monat"
        )

        # ================================================================
        # WOCHEN- UND JAHRESANSICHT
        # ================================================================

        self.view_stack.add_named(
            self._build_week_view(),
            "woche"
        )

        self.view_stack.add_named(
            self._build_year_view(),
            "jahr"
        )

        # ================================================================
        # KATEGORIEN
        # ================================================================

        manage_cat_btn = Gtk.Button(
            label=tr('Kategorien verwalten')
        )

        manage_cat_btn.connect(
            "clicked",
            self._on_manage_categories
        )

        left_box.pack_start(
            manage_cat_btn,
            False,
            False,
            5
        )

        # ================================================================
        # RECHTE SEITE – TAGESLISTE
        # ================================================================

        right_box = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=5
        )

        root.pack_start(
            right_box,
            True,
            True,
            0
        )

        self.day_title_label = Gtk.Label(
            xalign=0
        )

        right_box.pack_start(
            self.day_title_label,
            False,
            False,
            0
        )

        scroller = Gtk.ScrolledWindow()

        right_box.pack_start(
            scroller,
            True,
            True,
            0
        )

        self.day_store = Gtk.ListStore(
            int,
            str,
            str,
            float,
            str,
            bool
        )

        self.day_view = Gtk.TreeView(
            model=self.day_store
        )

        self.day_view.connect(
            "row-activated",
            self._on_edit_transaction
        )

        scroller.add(
            self.day_view
        )

        # ================================================================
        # KATEGORIE
        # ================================================================

        cat_renderer = Gtk.CellRendererText()

        cat_col = Gtk.TreeViewColumn(
            tr('Kategorie'),
            cat_renderer,
            text=1
        )

        self.day_view.append_column(
            cat_col
        )

        # ================================================================
        # ART
        # ================================================================

        art_renderer = Gtk.CellRendererText()

        art_col = Gtk.TreeViewColumn(
            tr('Art'),
            art_renderer,
            text=2
        )

        self.day_view.append_column(
            art_col
        )

        # ================================================================
        # BETRAG
        # ================================================================

        amount_renderer = Gtk.CellRendererText()

        amount_renderer.set_property(
            "xalign",
            1.0
        )

        amount_col = Gtk.TreeViewColumn(
            tr('Betrag'),
            amount_renderer
        )

        amount_col.set_cell_data_func(
            amount_renderer,
            self._render_amount_cell,
            3
        )

        self.day_view.append_column(
            amount_col
        )

        # ================================================================
        # BESCHREIBUNG
        # ================================================================

        desc_renderer = Gtk.CellRendererText()

        desc_renderer.set_property(
            "ellipsize",
            Pango.EllipsizeMode.END
        )

        desc_col = Gtk.TreeViewColumn(
            tr('Beschreibung'),
            desc_renderer,
            text=4
        )

        desc_col.set_expand(
            True
        )

        self.day_view.append_column(
            desc_col
        )

        # ================================================================
        # WIEDERKEHREND
        # ================================================================

        rec_renderer = Gtk.CellRendererToggle()

        rec_renderer.set_property(
            "activatable",
            False
        )

        rec_col = Gtk.TreeViewColumn(
            tr('Wiederk.'),
            rec_renderer,
            active=5
        )

        self.day_view.append_column(
            rec_col
        )

        # ================================================================
        # HINWEIS
        # ================================================================

        hint = Gtk.Label(
            label=(
                tr('Tipp: Doppelklick auf eine Buchung öffnet sie zum Bearbeiten.')
            ),
            xalign=0
        )
        hint.set_line_wrap(True)
        hint.set_max_width_chars(10)

        right_box.pack_start(
            hint,
            False,
            False,
            0
        )

        # ================================================================
        # BUTTONS
        # ================================================================

        btn_box = ButtonRow()

        right_box.pack_start(
            btn_box,
            False,
            False,
            0
        )

        # ------------------------------------------------
        # Hinzufügen
        # ------------------------------------------------

        add_btn = Gtk.Button(
            label=tr('Buchung hinzufügen')
        )

        add_btn.connect(
            "clicked",
            self._on_add_transaction
        )

        btn_box.pack_start(
            add_btn,
            False,
            False,
            0
        )

        # ------------------------------------------------
        # Bearbeiten
        # ------------------------------------------------

        edit_btn = Gtk.Button(
            label=tr('Bearbeiten')
        )

        edit_btn.connect(
            "clicked",
            self._on_edit_selected
        )

        btn_box.pack_start(
            edit_btn,
            False,
            False,
            0
        )

        # ------------------------------------------------
        # Löschen
        # ------------------------------------------------

        del_btn = Gtk.Button(
            label=tr('Löschen')
        )

        del_btn.connect(
            "clicked",
            self._on_delete_transaction
        )

        btn_box.pack_start(
            del_btn,
            False,
            False,
            0
        )

        # ------------------------------------------------
        # Wiederkehrende Vorlagen
        # ------------------------------------------------

        rec_btn = Gtk.Button(
            label=tr('Wiederkehrende Vorlagen verwalten')
        )

        rec_btn.connect(
            "clicked",
            self._on_manage_recurring
        )

        btn_box.break_line()
        btn_box.pack_start(
            rec_btn,
            False,
            False,
            0
        )

        # ------------------------------------------------
        # Zweite Reihe: Rückgängig, Vorlagen
        # ------------------------------------------------

        btn_box2 = btn_box

        self.undo_btn = Gtk.Button(label=tr('Rückgängig'))
        self.undo_btn.set_tooltip_text(tr('Zuletzt gelöschte Buchung wiederherstellen (Strg+Z)'))
        self.undo_btn.set_sensitive(False)
        self.undo_btn.connect("clicked", self._on_undo_delete)
        btn_box2.pack_start(self.undo_btn, False, False, 0)

        save_tpl_btn = Gtk.Button(label=tr('Als Vorlage speichern'))
        save_tpl_btn.set_tooltip_text(tr('Die markierte Buchung als Schnellbuchungs-Vorlage merken'))
        save_tpl_btn.connect("clicked", self._on_save_quick_template)
        btn_box2.break_line()
        btn_box2.pack_start(save_tpl_btn, False, False, 0)

        use_tpl_btn = Gtk.Button(label=tr('Aus Vorlage buchen…'))
        use_tpl_btn.connect("clicked", self._on_book_from_template)
        btn_box2.pack_start(use_tpl_btn, False, False, 0)

        self.connect("key-press-event", self._on_window_key_press)

        # ================================================================
        # INITIALISIERUNG
        # ================================================================

        self.month_display_date = (
            datetime.date.today().replace(
                day=1
            )
        )

        self.selected_day = (
            datetime.date.today()
        )

        self._refresh_custom_calendar()
        self._refresh_day_list()
        self._refresh_month_balance()
        self._refresh_week_view()
        self._refresh_year_view()

        return root


    def _goto_current_month(
        self,
        widget=None
    ):
        today = datetime.date.today()

        self.month_display_date = today.replace(
            day=1
        )

        self.selected_day = today

        self._refresh_custom_calendar()
        self._refresh_day_list()
        self._refresh_month_balance()
        self._refresh_budgets_tab()


    def _on_view_switch_changed(
        self,
        combo
    ):
        self.view_stack.set_visible_child_name(
            combo.get_active_id()
        )

        if combo.get_active_id() == "woche":
            self._refresh_week_view()

        elif combo.get_active_id() == "jahr":
            self._refresh_year_view()


    # -- Wochenansicht -------------------------------------------------------

    def _build_week_view(self):

        box = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=6
        )

        nav = Gtk.Box(
            orientation=Gtk.Orientation.HORIZONTAL,
            spacing=6
        )

        box.pack_start(
            nav,
            False,
            False,
            0
        )

        prev_btn = _nav_button(
            "◀",
            lambda w: self._shift_week(-1)
        )

        nav.pack_start(
            prev_btn,
            False,
            False,
            0
        )

        self.week_range_label = Gtk.Label(
            label=""
        )

        nav.pack_start(
            self.week_range_label,
            False,
            False,
            0
        )

        next_btn = _nav_button(
            "▶",
            lambda w: self._shift_week(1)
        )

        nav.pack_start(
            next_btn,
            False,
            False,
            0
        )

        today_btn = Gtk.Button(
            label=tr('Diese Woche')
        )

        today_btn.connect(
            "clicked",
            lambda w: self._goto_current_week()
        )

        nav.pack_start(
            today_btn,
            False,
            False,
            6
        )

        self.week_grid = Gtk.Grid(
            column_spacing=4,
            row_spacing=2
        )

        self.week_grid.set_column_homogeneous(
            True
        )

        box.pack_start(
            self.week_grid,
            False,
            False,
            0
        )

        self.week_day_buttons = []

        for i in range(7):

            btn = Gtk.Button()

            btn.set_size_request(
                80,
                64
            )

            lbl = Gtk.Label()
            # Kacheln sind über das homogene Grid gleich breit (7 x 80 px + Abstände
            # passen in die feste 600-px-Spalte links). Der Label-Inhalt darf die
            # Breite nie beeinflussen: Mindestbreite 1 Zeichen + Ellipsis; die
            # Schrift der Beträge wird in _refresh_week_view bei Bedarf
            # einheitlich verkleinert, sodass nichts abgeschnitten wird.
            lbl.set_width_chars(1)
            lbl.set_max_width_chars(1)
            lbl.set_ellipsize(Pango.EllipsizeMode.END)

            lbl.set_justify(
                Gtk.Justification.CENTER
            )

            btn.add(
                lbl
            )

            btn.connect(
                "clicked",
                self._on_week_day_clicked,
                i
            )

            self.week_grid.attach(
                btn,
                i,
                0,
                1,
                1
            )

            self.week_day_buttons.append(
                (
                    btn,
                    lbl
                )
            )

        hint = Gtk.Label(
            xalign=0
        )

        hint.set_markup(
            tr('<b>Klick auf einen Tag</b> = Buchungen des Tages rechts anzeigen.\nMonatsübersicht und Budgets folgen automatisch der angezeigten Woche.')
        )

        hint.set_line_wrap(
            True
        )

        hint.set_max_width_chars(
            28
        )

        box.pack_start(
            hint,
            False,
            False,
            0
        )

        self.week_start = self._monday_of(
            datetime.date.today()
        )

        return box


    @staticmethod
    def _monday_of(d):
        return d - datetime.timedelta(
            days=d.weekday()
        )


    def _sync_calendar_to_week(self):
        """Synchronisiert die Monatsansicht mit dem Monat
        der aktuell angezeigten Woche."""

        month_date = self.week_start.replace(
            day=1
        )

        self.month_display_date = month_date

        self.store.ensure_horizon(
            month_date
        )

        self._refresh_custom_calendar()
        self._refresh_month_balance()
        self._refresh_budgets_tab()


    def _shift_week(
        self,
        delta
    ):
        self.week_start = (
            self.week_start
            + datetime.timedelta(
                weeks=delta
            )
        )

        self._refresh_week_view()
        self._sync_calendar_to_week()


    def _goto_current_week(self):

        self.week_start = self._monday_of(
            datetime.date.today()
        )

        self._refresh_week_view()
        self._sync_calendar_to_week()


    def _on_week_day_clicked(
        self,
        button,
        offset
    ):

        d = (
            self.week_start
            + datetime.timedelta(
                days=offset
            )
        )

        self.selected_day = d

        self.month_display_date = d.replace(
            day=1
        )

        self.store.ensure_horizon(
            self.month_display_date
        )

        self._refresh_custom_calendar()
        self._refresh_month_balance()
        self._refresh_day_list()
        self._refresh_budgets_tab()


    def _refresh_week_view(self):

        if not hasattr(
            self,
            "week_range_label"
        ):
            return

        weekday_names = weekdays_short()

        start = self.week_start

        end = (
            start
            + datetime.timedelta(
                days=6
            )
        )

        self.week_range_label.set_text(
            f"{start.strftime('%d.%m.')} – "
            f"{end.strftime('%d.%m.%Y')}"
        )

        self.store.ensure_horizon(
            start.replace(day=1)
        )

        tiles = []
        for i, (btn, lbl) in enumerate(
            self.week_day_buttons
        ):

            d = (
                start
                + datetime.timedelta(
                    days=i
                )
            )

            rows = self.store.list_transactions_for_day(
                d.isoformat()
            )

            income = sum(
                r["amount"]
                for r in rows
                if r["amount"] > 0
            )

            expense = sum(
                -r["amount"]
                for r in rows
                if r["amount"] < 0
            )

            saldo = income - expense

            if rows:

                color = (
                    theme.current()["positive"]
                    if saldo >= 0
                    else theme.current()["negative"]
                )

                saldo_text = fmt_amount(
                    saldo
                )

            else:

                color = theme.current()["muted"]
                saldo_text = "–"

            today_marker = (
                " •"
                if d == datetime.date.today()
                else ""
            )

            tiles.append((lbl, weekday_names[i], today_marker, d, color, saldo_text))

        # Fest vorgegebene Kachelbreite: Der Betrag wird je Kachel nur so weit
        # verkleinert, dass er hineinpasst – die Größe der
        # Ansicht ändert sich dadurch beim Blättern nie.
        available = 80 - 26
        base = tiles[0][0].get_style_context().get_font(Gtk.StateFlags.NORMAL).get_size()
        for lbl, wd, marker, d, color, saldo_text in tiles:
            width = lbl.create_pango_layout(saldo_text).get_pixel_size()[0]
            scale = min(1.0, available / width) if width else 1.0
            amount = (f'<span size="{int(base * max(scale, 0.45))}">{saldo_text}</span>'
                      if scale < 1.0 else saldo_text)
            lbl.set_markup(
                tr('<b>{0}{1}</b>\n{2}.{3}.\n<span foreground="{4}">{5}</span>').format(
                    wd, marker, d.day, d.month, color, amount)
            )

    # -- Jahresansicht -------------------------------------------------------

    def _build_year_view(self):

        box = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=6
        )

        nav = Gtk.Box(
            orientation=Gtk.Orientation.HORIZONTAL,
            spacing=6
        )

        box.pack_start(
            nav,
            False,
            False,
            0
        )

        prev_btn = _nav_button(
            "◀",
            lambda w: self._shift_year(-1)
        )

        nav.pack_start(
            prev_btn,
            False,
            False,
            0
        )

        self.year_label = Gtk.Label(
            label=""
        )

        nav.pack_start(
            self.year_label,
            False,
            False,
            0
        )

        next_btn = _nav_button(
            "▶",
            lambda w: self._shift_year(1)
        )

        nav.pack_start(
            next_btn,
            False,
            False,
            0
        )

        self.year_grid = Gtk.Grid(
            column_spacing=4,
            row_spacing=4
        )

        self.year_grid.set_column_homogeneous(
            True
        )

        self.year_grid.set_row_homogeneous(
            True
        )

        box.pack_start(
            self.year_grid,
            False,
            False,
            0
        )

        self.year_month_buttons = []

        for m in range(12):

            btn = Gtk.Button()

            btn.set_size_request(
                -1,
                50
            )

            lbl = Gtk.Label()

            lbl.set_justify(
                Gtk.Justification.CENTER
            )

            btn.add(
                lbl
            )

            btn.connect(
                "clicked",
                self._on_year_month_clicked,
                m + 1
            )

            self.year_grid.attach(
                btn,
                m % 3,
                m // 3,
                1,
                1
            )

            self.year_month_buttons.append(
                (
                    btn,
                    lbl
                )
            )

        hint = Gtk.Label(
            xalign=0
        )

        hint.set_markup(
            tr('<b>Klick auf einen Monat</b> = wechselt in die Monatsansicht.')
        )

        hint.set_line_wrap(
            True
        )

        hint.set_max_width_chars(
            28
        )

        box.pack_start(
            hint,
            False,
            False,
            0
        )

        self.year_reference = (
            datetime.date.today().year
        )

        return box


    def _shift_year(
        self,
        delta
    ):
        self.year_reference += delta
        self._refresh_year_view()


    def _refresh_year_view(self):

        if not hasattr(
            self,
            "year_label"
        ):
            return

        self.year_label.set_text(
            str(self.year_reference)
        )

        overview = self.store.yearly_overview(
            self.year_reference
        )

        for i, (btn, lbl) in enumerate(
            self.year_month_buttons
        ):

            data = overview[i]

            saldo = (
                data["income"]
                - data["expense"]
            )

            has_data = bool(
                data["income"]
                or data["expense"]
            )

            if has_data:

                color = (
                    theme.current()["positive"]
                    if saldo >= 0
                    else theme.current()["negative"]
                )

            else:

                color = theme.current()["muted"]

            text = (
                fmt_amount(saldo)
                if has_data
                else "–"
            )

            name = months()[i][:3]

            lbl.set_markup(
                tr('<b>{0}</b>\n<span foreground="{1}">{2}</span>').format(name, color, text)
            )


    def _on_year_month_clicked(
        self,
        button,
        month
    ):

        self.month_display_date = datetime.date(
            self.year_reference,
            month,
            1
        )

        self.store.ensure_horizon(
            self.month_display_date
        )

        self._refresh_custom_calendar()
        self._refresh_month_balance()
        self._refresh_budgets_tab()

        self.view_switcher_combo.set_active_id(
            "monat"
        )

        self.view_stack.set_visible_child_name(
            "monat"
        )


    def _selected_calendar_month(self):
        return self.month_display_date


    def _refresh_month_balance(self):

        month_start = self.month_display_date

        month_str = month_start.strftime(
            "%Y-%m"
        )

        rows = self.store.list_transactions(
            month=month_str
        )

        income = sum(
            r["amount"]
            for r in rows
            if r["amount"] > 0
        )

        expense = sum(
            -r["amount"]
            for r in rows
            if r["amount"] < 0
        )

        saldo = income - expense

        sign = "+" if saldo >= 0 else ""

        self.month_balance_label.set_markup(
            tr('<b>{0}</b>\nEinnahmen: {1}\nAusgaben: {2}\nSaldo: {3}{4}').format(month_label(month_start), fmt_amount(income), fmt_amount(expense), sign, fmt_amount(saldo))
        )


    def _description_with_tags(self, r):
        """Beschreibung, gefolgt von den Tags der Buchung als „#Tag“."""
        tags = " ".join(f"#{t}" for t in self.store.split_tags(r["tags"]))
        text = r["description"] or ""
        return f"{text}  {tags}".strip() if tags else text

    def _refresh_day_list(self):

        weekday_names = weekdays()

        d = self.selected_day

        self.day_title_label.set_markup(
            tr('<b>{0}, {1}</b>').format(weekday_names[d.weekday()], d.strftime('%d.%m.%Y'))
        )

        self.day_store.clear()

        rows = self.store.list_transactions_for_day(
            d.isoformat()
        )

        if not rows:

            self.day_store.append(
                [
                    0,
                    "",
                    "",
                    0.0,
                    tr('Keine Buchungen an diesem Tag.'),
                    False
                ]
            )

        else:

            for r in rows:

                self.day_store.append(
                    [
                        r["id"],
                        f"{r['icon']} {r['category_name']}",
                        (
                            tr('Einnahme')
                            if r["kind"] == "einnahme"
                            else tr('Ausgabe')
                        ),
                        r["amount"],
                        self._description_with_tags(r),
                        r["recurring_template_id"] is not None,
                    ]
                )


    def _render_amount_cell(
        self,
        column,
        cell,
        model,
        tree_iter,
        col_index
    ):

        row_id = model.get_value(
            tree_iter,
            0
        )

        if row_id == 0:

            cell.set_property(
                "text",
                ""
            )

            return

        value = model.get_value(
            tree_iter,
            col_index
        )

        cell.set_property(
            "text",
            fmt_amount(value)
        )

        cell.set_property(
            "foreground",
            theme.current()["positive"]
            if value >= 0
            else theme.current()["negative"]
        )


    def _selected_transaction_id(self):

        selection = self.day_view.get_selection()

        model, tree_iter = (
            selection.get_selected()
        )

        if tree_iter is None:
            return None

        row_id = model.get_value(
            tree_iter,
            0
        )

        return (
            row_id
            if row_id != 0
            else None
        )


    def _on_add_transaction(
        self,
        widget
    ):

        dialog = TransactionDialog(
            self,
            self.store,
            self.selected_day
        )

        saved = None
        while dialog.run() == Gtk.ResponseType.OK:
            similar = dialog.find_similar()
            if similar:
                first = similar[0]
                answer = _run_message_dialog(
                    dialog, Gtk.MessageType.QUESTION, Gtk.ButtonsType.YES_NO,
                    tr('Mögliches Duplikat'),
                    tr('Am {0} gibt es schon eine Buchung über {1} ({2}).\n\nTrotzdem speichern?').format(
                        datetime.date.fromisoformat(first["date"]).strftime("%d.%m.%Y"),
                        fmt_amount(abs(first["amount"])),
                        (first["description"] or first["category_name"]).strip()))
                if answer != Gtk.ResponseType.YES:
                    continue     # Dialog mit den eingegebenen Werten erneut zeigen
            dialog.save()
            saved = dialog.last_saved
            break

        dialog.destroy()

        self._after_transactions_changed()
        self._warn_if_budget_crossed(saved, is_new=True)


    def _on_edit_selected(
        self,
        widget
    ):

        tx_id = self._selected_transaction_id()

        if tx_id is not None:

            self._open_edit_dialog(
                tx_id
            )


    def _on_edit_transaction(
        self,
        tree_view,
        path,
        column
    ):

        model = tree_view.get_model()

        tree_iter = model.get_iter(
            path
        )

        row_id = model.get_value(
            tree_iter,
            0
        )

        if row_id != 0:

            self._open_edit_dialog(
                row_id
            )


    def _open_edit_dialog(
        self,
        tx_id
    ):

        existing = self.store.get_transaction(
            tx_id
        )

        dialog = TransactionDialog(
            self,
            self.store,
            self.selected_day,
            existing=existing
        )

        saved = None
        if dialog.run() == Gtk.ResponseType.OK:
            dialog.save()
            saved = dialog.last_saved

        dialog.destroy()

        self._after_transactions_changed()
        self._warn_if_budget_crossed(saved, is_new=False)


    def _on_delete_transaction(
        self,
        widget
    ):

        tx_id = self._selected_transaction_id()

        if tx_id is not None:

            self.store.delete_transaction(
                tx_id
            )

            self.undo_btn.set_sensitive(True)
            self._after_transactions_changed()

    def _on_undo_delete(self, widget=None):
        if not self.store.can_undo_delete():
            return
        restored = self.store.undo_delete_transaction()
        self.undo_btn.set_sensitive(False)
        if restored:
            self.store.ensure_horizon(datetime.date.fromisoformat(restored["date"]))
            self._after_transactions_changed()
            self._refresh_stats()

    def _on_window_key_press(self, widget, event):
        ctrl = event.state & Gdk.ModifierType.CONTROL_MASK
        if ctrl and event.keyval in (Gdk.KEY_z, Gdk.KEY_Z):
            # Nicht stören, wenn gerade in einem Textfeld getippt wird.
            focus = self.get_focus()
            if not isinstance(focus, (Gtk.Entry, Gtk.TextView)):
                self._on_undo_delete()
                return True
        return False

    def _on_save_quick_template(self, widget):
        tx_id = self._selected_transaction_id()
        if tx_id is None:
            _run_message_dialog(self, Gtk.MessageType.INFO, Gtk.ButtonsType.OK,
                                tr('Bitte zuerst in der Liste eine Buchung markieren.'))
            return
        tx = self.store.get_transaction(tx_id)
        dialog = Gtk.Dialog(title=tr('Als Vorlage speichern'), transient_for=self, flags=0)
        dialog.add_buttons(Gtk.STOCK_CANCEL, Gtk.ResponseType.CANCEL,
                           Gtk.STOCK_OK, Gtk.ResponseType.OK)
        area = dialog.get_content_area()
        area.set_spacing(8)
        area.set_border_width(10)
        area.add(Gtk.Label(label=tr('Name der Vorlage:'), xalign=0))
        entry = Gtk.Entry()
        entry.set_text(tx["description"] or tr("Vorlage"))
        entry.set_activates_default(True)
        area.add(entry)
        dialog.set_default_response(Gtk.ResponseType.OK)
        dialog.show_all()
        if dialog.run() == Gtk.ResponseType.OK and entry.get_text().strip():
            self.store.add_quick_template(entry.get_text(), tx["category_id"], tx["amount"],
                                          tx["description"], tags=tx["tags"])
        dialog.destroy()

    def _on_book_from_template(self, widget):
        dialog = QuickTemplatesDialog(self, self.store, self.selected_day)
        dialog.run()
        booked = dialog.booked
        dialog.destroy()
        if booked:
            self._after_transactions_changed()
            self._refresh_stats()
            for saved in booked:
                self._warn_if_budget_crossed(saved, is_new=True)

    def _warn_if_budget_crossed(self, saved, is_new):
        """Zeigt einen Hinweis, wenn eine Ausgabe das Monatsbudget ihrer
        Kategorie über 80 % bzw. 100 % hebt (nur beim Überschreiten einer
        Schwelle, nicht bei jeder weiteren Buchung)."""
        if not saved or saved["amount"] >= 0:
            return
        month = saved["date"][:7]
        status = self.store.budget_status(saved["category_id"], month)
        if not status:
            return
        before = self.store.budget_level(status["spent"] - (-saved["amount"] if is_new else 0),
                                         status["limit"])
        after = status["level"]
        if after == before or after not in ("warn", "full", "over"):
            return
        category = next((c for c in self.store.list_categories()
                         if c["id"] == saved["category_id"]), None)
        name = category["name"] if category else tr('Kategorie')
        percent = status["spent"] / status["limit"] * 100
        text = (tr('Budget „{0}“ ({1}/{2}): {3} von {4} ({5:.0f} %).').format(name, month[5:], month[:4], fmt_amount(status['spent']), fmt_amount(status['limit']), percent))
        if after == "over":
            _run_message_dialog(
                self, Gtk.MessageType.WARNING, Gtk.ButtonsType.OK,
                tr('Budget überschritten'),
                text + tr('\nDas Budget ist um {0} überschritten.').format(fmt_amount(status['spent'] - status['limit'])))
        elif after == "full":
            _run_message_dialog(self, Gtk.MessageType.INFO, Gtk.ButtonsType.OK,
                                tr('Budget ausgeschöpft'),
                                text + tr('\nDas Budget ist damit vollständig ausgeschöpft.'))
        else:
            _run_message_dialog(self, Gtk.MessageType.INFO, Gtk.ButtonsType.OK,
                                tr('Budget fast aufgebraucht'),
                                text + tr("\nDie 80-%-Marke ist erreicht."))


    def _on_manage_recurring(
        self,
        widget
    ):

        dialog = RecurringTemplatesDialog(
            self,
            self.store
        )

        dialog.run()
        dialog.destroy()

        self.store.ensure_horizon(
            self.month_display_date
        )

        self._after_transactions_changed()


    def _on_manage_categories(
        self,
        widget
    ):

        dialog = CategoryManagerDialog(
            self,
            self.store
        )

        dialog.run()
        rules_applied = getattr(dialog, "rules_applied", False)
        dialog.destroy()
        self._reload_search_categories()
        self._run_search()
        if rules_applied:
            self._after_transactions_changed()
            self._refresh_stats()
            self._refresh_dashboard()

        self._refresh_day_list()


    def _after_transactions_changed(self):

        self._refresh_custom_calendar()
        self._refresh_day_list()
        self._refresh_month_balance()
        self._refresh_budgets_tab()
        self._refresh_week_view()
        self._refresh_year_view()
        self._refresh_current_balance_display()
        self._run_search()

    # =====================================================================
    # Tab 2: Budgets
    # =====================================================================

    def _build_budgets_tab(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        box.set_border_width(10)

        info = Gtk.Label(label=tr('Budgets gelten für den im Buchungen-Tab im Kalender sichtbaren Monat. Ein Budget läuft ab dem Monat, für den du es setzt, automatisch weiter (↺ = übernommen), bis du es änderst oder beendest.'), xalign=0)
        info.set_line_wrap(True)
        info.set_max_width_chars(10)
        box.pack_start(info, False, False, 0)

        self.budget_period_label = theme.make_label("", "kpi-sub", wrap=True)
        self.budget_period_label.set_no_show_all(True)
        box.pack_start(self.budget_period_label, False, False, 0)

        scroller = Gtk.ScrolledWindow()
        box.pack_start(scroller, True, True, 0)

        # category_id, name(icon+name), limit_text, spent_text, remaining_text, fraction
        # + Textfarbe, Farbe-aktiv, Fortschrittstext
        self.budget_store = Gtk.ListStore(int, str, str, str, str, int, str, bool, str)
        self.budget_view = Gtk.TreeView(model=self.budget_store)
        scroller.add(self.budget_view)

        for title, col_id in [(tr('Kategorie'), 1), ("Budget", 2), ("Ausgegeben", 3),
                               ("Verbleibend", 4)]:
            renderer = Gtk.CellRendererText()
            if col_id in (3, 4):  # Warnfarbe bei ≥ 80 % bzw. ≥ 100 %
                column = Gtk.TreeViewColumn(tr(title), renderer, text=col_id,
                                            foreground=6, foreground_set=7)
            else:
                column = Gtk.TreeViewColumn(tr(title), renderer, text=col_id)
            self.budget_view.append_column(column)

        progress_renderer = Gtk.CellRendererProgress()
        progress_col = Gtk.TreeViewColumn(tr('Fortschritt'), progress_renderer, value=5, text=8)
        progress_col.set_expand(True)
        self.budget_view.append_column(progress_col)

        carry_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.budget_carry_check = Gtk.CheckButton(
            label=tr('Nicht ausgegebenes Budget in den nächsten Zeitraum übertragen'))
        self.budget_carry_check.set_active(self.store.get_budget_carryover())
        self.budget_carry_check.connect("toggled", self._on_toggle_budget_carry)
        carry_row.pack_start(self.budget_carry_check, False, False, 0)
        carry_row.pack_start(_help_button(
            tr('Was in einer Kategorie vom Budget übrig bleibt, wird zum Limit des Folgezeitraums addiert (Umschlag-Prinzip). Überziehungen werden nicht mitgenommen, der Übertrag wird höchstens über die letzten 12 Zeiträume aufgerollt. Standardmäßig ist das aus.')),
            False, False, 0)
        box.pack_start(carry_row, False, False, 0)

        btn_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        box.pack_start(btn_box, False, False, 0)

        set_btn = Gtk.Button(label=tr('Budget setzen/ändern'))
        set_btn.connect("clicked", self._on_set_budget)
        btn_box.pack_start(set_btn, False, False, 0)

        end_btn = Gtk.Button(label=tr('Budget beenden'))
        end_btn.set_tooltip_text(tr('Beendet das Budget der markierten Kategorie ab dem angezeigten Monat; frühere Monate bleiben unverändert.'))
        end_btn.connect("clicked", self._on_end_budget)
        btn_box.pack_start(end_btn, False, False, 0)

        remind_btn = Gtk.Button(label=tr('Erinnerungen…'))
        remind_btn.set_tooltip_text(tr('Festlegen, für welche Budgets die Übersicht erinnert'))
        remind_btn.connect("clicked", self._on_reminder_settings)
        btn_box.pack_start(remind_btn, False, False, 0)

        refresh_btn = Gtk.Button(label=tr('Aktualisieren'))
        refresh_btn.connect("clicked", lambda w: self._refresh_budgets_tab())
        btn_box.pack_start(refresh_btn, False, False, 0)

        self._refresh_budgets_tab()
        return box

    def _refresh_budgets_tab(self):
        self.budget_store.clear()
        month_str = self._selected_calendar_month().strftime("%Y-%m")
        cycle = self.store.get_period_mode() == "cycle"
        if cycle:
            self.budget_period_label.set_text(
                tr('Im Zahltag-Zyklus-Modus gilt das Budget des gewählten Monats für den Zyklus, der in diesem Monat am Zahltag beginnt: {0}.').format(period_text(self.store, month_str)))
        self.budget_period_label.set_visible(cycle)
        for r in self.store.budget_overview(month_str):
            limit_amount = r["limit_amount"]
            spent = r["spent"]
            label = f"{r['icon']} {r['category_name']}"
            if limit_amount is None:
                self.budget_store.append([
                    r["category_id"], label, tr('— kein Budget —'),
                    fmt_amount(spent), "–", 0, "", False, "0 %",
                ])
            else:
                remaining = limit_amount - spent
                fraction = int(min(100, max(0, (spent / limit_amount) * 100))) if limit_amount else 0
                level = self.store.budget_level(spent, limit_amount)
                color = {"warn": "#e0a030", "full": "#e0a030", "over": "#e05245"}.get(level, "")
                percent = spent / limit_amount * 100 if limit_amount else 0
                marker = {"warn": "⚠ ", "full": "⚠ ", "over": "⛔ "}.get(level, "")
                self.budget_store.append([
                    r["category_id"], label,
                    fmt_amount(limit_amount) + ("  ↺" if r["inherited_from"] else "")
                    + ("  " + tr('(inkl. {0} Übertrag)').format(fmt_amount(r["carry"])) if r.get("carry") else ""),
                    fmt_amount(spent), fmt_amount(remaining), fraction,
                    color or theme.current()["text"], True, f"{marker}{percent:.0f} %",
                ])

    def _on_toggle_budget_carry(self, widget):
        self.store.set_budget_carryover(widget.get_active())
        self._refresh_budgets_tab()
        self._refresh_dashboard()

    def _on_set_budget(self, widget):
        selection = self.budget_view.get_selection()
        model, tree_iter = selection.get_selected()
        preselect_category_id = model.get_value(tree_iter, 0) if tree_iter else None

        dialog = BudgetDialog(self, self.store, self._selected_calendar_month(),
                               preselect_category_id)
        if dialog.run() == Gtk.ResponseType.OK:
            dialog.save()
        dialog.destroy()
        self._refresh_budgets_tab()

    def _on_end_budget(self, widget):
        model, tree_iter = self.budget_view.get_selection().get_selected()
        if not tree_iter:
            _run_message_dialog(self, Gtk.MessageType.INFO, Gtk.ButtonsType.OK,
                                tr('Bitte zuerst eine Kategorie markieren.'))
            return
        category_id = model.get_value(tree_iter, 0)
        month_str = self._selected_calendar_month().strftime("%Y-%m")
        if self.store.budget_status(category_id, month_str) is None:
            _run_message_dialog(self, Gtk.MessageType.INFO, Gtk.ButtonsType.OK,
                                tr('Für diese Kategorie gilt in diesem Monat kein Budget.'))
            return
        self.store.end_budget(category_id, month_str)
        self._refresh_budgets_tab()

    # =====================================================================
    # Tab 3: Sparziele
    # =====================================================================

    def _build_goals_tab(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        box.set_border_width(10)

        info = Gtk.Label(
            xalign=0,
            label=tr('Die Reihenfolge hier legt fest, in welcher Priorität die Finanzplanung-Empfehlung Startkapital/Sparbetrag auf die Ziele verteilt (oben = zuerst befüllt). Mit „Nach oben“/„Nach unten“ frei sortierbar.'),
        )
        info.set_line_wrap(True)
        box.pack_start(info, False, False, 0)

        scroller = Gtk.ScrolledWindow()
        box.pack_start(scroller, True, True, 0)

        # id, name, zielbetrag, angespart, zieldatum, fortschritt(0-100)
        self.goal_store = Gtk.ListStore(int, str, str, str, str, int, str)
        self.goal_view = Gtk.TreeView(model=self.goal_store)
        scroller.add(self.goal_view)

        for title, col_id in [(tr('Priorität / Ziel'), 1), ("Zielbetrag", 2), ("Angespart", 3),
                               ("Zieldatum", 4)]:
            renderer = Gtk.CellRendererText()
            column = Gtk.TreeViewColumn(tr(title), renderer, text=col_id)
            self.goal_view.append_column(column)

        progress_renderer = Gtk.CellRendererProgress()
        progress_col = Gtk.TreeViewColumn(tr('Fortschritt'), progress_renderer, value=5)
        progress_col.set_expand(True)
        self.goal_view.append_column(progress_col)

        plan_col = Gtk.TreeViewColumn(tr('Planung'), Gtk.CellRendererText(), text=6)
        self.goal_view.append_column(plan_col)

        btn_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        box.pack_start(btn_box, False, False, 0)

        add_btn = Gtk.Button(label=tr('Ziel hinzufügen'))
        add_btn.connect("clicked", self._on_add_goal)
        btn_box.pack_start(add_btn, False, False, 0)

        contrib_btn = Gtk.Button(label=tr('Einzahlen'))
        contrib_btn.connect("clicked", self._on_add_contribution)
        btn_box.pack_start(contrib_btn, False, False, 0)

        edit_goal_btn = Gtk.Button(label=tr('Bearbeiten'))
        edit_goal_btn.set_tooltip_text(tr('Zielbetrag und (optionales) Zieldatum ändern'))
        edit_goal_btn.connect("clicked", self._on_edit_goal)
        btn_box.pack_start(edit_goal_btn, False, False, 0)

        del_btn = Gtk.Button(label=tr('Ziel löschen'))
        del_btn.connect("clicked", self._on_delete_goal)
        btn_box.pack_start(del_btn, False, False, 0)

        up_btn = Gtk.Button(label=tr('▲ Nach oben'))
        up_btn.connect("clicked", self._on_move_goal_priority, -1)
        btn_box.pack_start(up_btn, False, False, 0)

        down_btn = Gtk.Button(label=tr('▼ Nach unten'))
        down_btn.connect("clicked", self._on_move_goal_priority, 1)
        btn_box.pack_start(down_btn, False, False, 0)

        self._refresh_goals_tab()
        return box

    def _refresh_goals_tab(self):
        self.goal_store.clear()
        for i, g in enumerate(self.store.list_goals(), start=1):
            fraction = int(min(100, (g["current_amount"] / g["target_amount"]) * 100)) \
                if g["target_amount"] else 0
            self.goal_store.append([
                g["id"], f"{i}. {g['name']}", fmt_amount(g["target_amount"]),
                fmt_amount(g["current_amount"]), goal_date_text(g["target_date"]), fraction,
                goal_plan_text(self.store.goal_plan(g), bool(g["target_date"])),
            ])

    def _on_move_goal_priority(self, widget, direction):
        selection = self.goal_view.get_selection()
        model, tree_iter = selection.get_selected()
        if tree_iter is None:
            return
        goal_id = model.get_value(tree_iter, 0)
        if self.store.move_goal_priority(goal_id, direction):
            self._refresh_goals_tab()
            # Die verschobene Zeile nach dem Neuaufbau wieder auswählen, damit
            # man mehrfach hintereinander verschieben kann, ohne neu klicken
            # zu müssen.
            for row in self.goal_store:
                if row[0] == goal_id:
                    self.goal_view.get_selection().select_iter(row.iter)
                    break

    def _on_edit_goal(self, widget):
        selection = self.goal_view.get_selection()
        model, tree_iter = selection.get_selected()
        if tree_iter is None:
            return
        goal_id = model.get_value(tree_iter, 0)
        goal = next((g for g in self.store.list_goals() if g["id"] == goal_id), None)
        if goal is None:
            return
        dialog = GoalDialog(self, goal=goal)
        if dialog.run() == Gtk.ResponseType.OK:
            data = dialog.get_data()
            if data:
                self.store.update_goal(goal_id, data["target_amount"], data["target_date"])
        dialog.destroy()
        self._refresh_goals_tab()
        self._refresh_dashboard()

    def _on_add_goal(self, widget):
        dialog = GoalDialog(self)
        if dialog.run() == Gtk.ResponseType.OK:
            data = dialog.get_data()
            if data:
                self.store.add_goal(**data)
        dialog.destroy()
        self._refresh_goals_tab()

    def _on_add_contribution(self, widget):
        selection = self.goal_view.get_selection()
        model, tree_iter = selection.get_selected()
        if tree_iter is None:
            return
        goal_id = model.get_value(tree_iter, 0)
        goal_name = model.get_value(tree_iter, 1)

        dialog = ContributionDialog(
            self, goal_name,
            pocket_goal=self.store.notgroschen_pocket_enabled() and goal_name == "Notgroschen")
        book_as_transaction = False
        if dialog.run() == Gtk.ResponseType.OK:
            amount = dialog.get_amount()
            book_as_transaction = dialog.get_book_as_transaction()
            if amount:
                self.store.add_contribution(
                    goal_id, datetime.date.today().isoformat(), amount,
                    create_transaction=book_as_transaction, goal_name=goal_name,
                )
        dialog.destroy()
        self._refresh_goals_tab()
        if book_as_transaction:
            self._after_transactions_changed()
            self._refresh_stats()

    def _on_delete_goal(self, widget):
        selection = self.goal_view.get_selection()
        model, tree_iter = selection.get_selected()
        if tree_iter is not None:
            self.store.delete_goal(model.get_value(tree_iter, 0))
            self._refresh_goals_tab()

    # =====================================================================
    # Tab 4: Finanzplanung (Notgroschen + Anlage-Empfehlung)
    # =====================================================================

    def _build_planning_tab(self):
        outer = Gtk.ScrolledWindow()
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        box.set_border_width(10)
        outer.add(box)

        # -- Abschnitt: Kontostand --
        balance_frame = Gtk.Frame(label=tr('Kontostand'))
        box.pack_start(balance_frame, False, False, 0)
        balance_grid = Gtk.Grid(column_spacing=8, row_spacing=6)
        balance_grid.set_border_width(8)
        balance_frame.add(balance_grid)

        balance_grid.attach(Gtk.Label(label=tr('Stichtag (TT.MM.JJJJ):'), xalign=0), 0, 0, 1, 1)
        existing_amount, existing_date = self.store.get_starting_balance()
        default_date = (datetime.date.fromisoformat(existing_date) if existing_date
                         else datetime.date.today())
        self.balance_date_entry = Gtk.Entry(text=default_date.strftime("%d.%m.%Y"))
        balance_grid.attach(self.balance_date_entry, 1, 0, 1, 1)

        balance_grid.attach(Gtk.Label(label=tr('Kontostand an diesem Tag (€):'), xalign=0), 0, 1, 1, 1)
        self.balance_amount_spin = Gtk.SpinButton(
            adjustment=Gtk.Adjustment(value=existing_amount or 0, lower=-1000000, upper=10000000,
                                       step_increment=10, page_increment=100),
            numeric=True, digits=2,
        )
        balance_grid.attach(self.balance_amount_spin, 1, 1, 1, 1)
        balance_grid.attach(_help_button(
            tr('Dein tatsächliches Kontoguthaben an einem bestimmten Tag (z. B. heute) – nicht nur die in Plutos erfassten Buchungen. Der aktuelle Kontostand wird daraus als Startguthaben + alle Buchungen ab diesem Stichtag berechnet, du musst also nicht jede einzelne Buchung seit Kontoeröffnung nacherfassen.')
        ), 2, 1, 1, 1)

        save_balance_btn = Gtk.Button(label=tr('Speichern'))
        save_balance_btn.connect("clicked", self._on_save_starting_balance)
        balance_grid.attach(save_balance_btn, 0, 2, 2, 1)

        self.current_balance_label = Gtk.Label(xalign=0)
        self.current_balance_label.set_line_wrap(True)
        balance_grid.attach(self.current_balance_label, 0, 3, 3, 1)

        self.pocket_check = Gtk.CheckButton(
            label=tr('Notgroschen als eigenes Unterkonto führen (z. B. Tagesgeld)'))
        self.pocket_check.set_active(self.store.notgroschen_pocket_enabled())
        self.pocket_check.connect("toggled", self._on_toggle_pocket)
        balance_grid.attach(self.pocket_check, 0, 5, 3, 1)

        apply_balance_btn = Gtk.Button(
            label=tr('Aktuellen Kontostand als Startkapital in der Empfehlung übernehmen'))
        apply_balance_btn.connect("clicked", self._on_apply_balance_to_recommendation)
        balance_grid.attach(apply_balance_btn, 0, 4, 3, 1)

        accounts_btn = Gtk.Button(label=tr('Konten verwalten…'))
        accounts_btn.connect("clicked", self._on_manage_accounts)
        balance_grid.attach(accounts_btn, 0, 7, 3, 1)

        balance_hint = Gtk.Label(
            xalign=0,
            label=tr('Praktisch, wenn du gerade erst anfängst, für etwas zu sparen, einen Notgroschen aufzubauen oder in ETFs zu investieren: so zählt dein tatsächlich vorhandenes Geld, nicht nur das, was du seit Nutzung von Plutos gebucht hast.'),
        )
        balance_hint.set_line_wrap(True)
        balance_grid.attach(balance_hint, 0, 6, 3, 1)

        # -- Abschnitt: Zahltag --
        pd_frame = Gtk.Frame(label=tr('Zahltag'))
        box.pack_start(pd_frame, False, False, 0)
        pd_box = Gtk.Box(spacing=8)
        pd_box.set_border_width(8)
        pd_frame.add(pd_box)
        pd_box.pack_start(Gtk.Label(label=tr('Gehalt kommt am:')), False, False, 0)
        self.payday_spin = Gtk.SpinButton(
            adjustment=Gtk.Adjustment(value=self.store.get_payday(), lower=0, upper=28,
                                      step_increment=1, page_increment=5), numeric=True)
        pd_box.pack_start(self.payday_spin, False, False, 0)
        pd_box.pack_start(Gtk.Label(label=tr('. des Monats (0 = aus)')), False, False, 0)
        pd_box.pack_start(Gtk.Label(label=tr('Puffer bis zum Gehalt:')), False, False, 0)
        self.payday_buffer_spin = Gtk.SpinButton(
            adjustment=Gtk.Adjustment(value=self.store.get_payday_buffer(), lower=0, upper=1000000,
                                      step_increment=50, page_increment=500), digits=0, numeric=True)
        pd_box.pack_start(self.payday_buffer_spin, False, False, 0)
        pd_box.pack_start(Gtk.Label(label="€"), False, False, 0)
        pd_box.pack_start(Gtk.Label(label=tr('Auswerten nach:')), False, False, 0)
        self.period_combo = Gtk.ComboBoxText()
        self.period_combo.append("calendar", tr('Kalendermonat'))
        self.period_combo.append("cycle", tr('Zahltag-Zyklus'))
        self.period_combo.set_active_id(self.store.get_period_mode())
        self.period_combo.set_sensitive(self.store.get_payday() > 0)
        pd_box.pack_start(self.period_combo, False, False, 0)
        pd_box.pack_start(_help_button(
            tr('Mit Zahltag zeigt die Übersicht eine Karte „Bis zum nächsten Gehalt“: Resttage, was voraussichtlich bis dahin übrig bleibt (Konto minus bereits eingetragene Ausgaben minus geschätzte Alltagsausgaben der letzten 30 Tage) und wie viel davon in den Notgroschen kann. Der Puffer bleibt auf dem Konto. Künftige Einnahmen vor dem Zahltag werden nicht eingerechnet. 0 = aus. Das ist eine Hochrechnung, keine Vorhersage. „Auswerten nach“ legt fest, ob Übersicht, Monatsabschluss, Budgets, Auswertungen und PDF-Bericht den Kalendermonat (Standard) oder den Zyklus von Zahltag zu Zahltag verwenden. Die Kalenderansicht, Jahresabschluss und Jahresvergleiche bleiben beim Kalender.')),
            False, False, 0)
        self.payday_spin.connect("value-changed", self._on_payday_changed)
        self.payday_buffer_spin.connect("value-changed", self._on_payday_changed)
        self.period_combo.connect("changed", self._on_period_mode_changed)

        # -- Abschnitt: Cashflow-Vorschau --
        cf_frame = Gtk.Frame(label=tr('Cashflow-Vorschau'))
        box.pack_start(cf_frame, False, False, 0)
        cf_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        cf_box.set_border_width(8)
        cf_frame.add(cf_box)
        cf_controls = Gtk.Box(spacing=8)
        cf_box.pack_start(cf_controls, False, False, 0)
        cf_controls.pack_start(Gtk.Label(label=tr('Zeitraum:')), False, False, 0)
        self.cashflow_months_combo = Gtk.ComboBoxText()
        for n in (3, 6, 12):
            self.cashflow_months_combo.append(str(n), tr('{0} Monate').format(n))
        self.cashflow_months_combo.set_active_id("6")
        cf_controls.pack_start(self.cashflow_months_combo, False, False, 0)
        self.cashflow_estimate_check = Gtk.CheckButton(label=tr('Alltagsbuchungen schätzen'))
        self.cashflow_estimate_check.set_active(True)
        cf_controls.pack_start(self.cashflow_estimate_check, False, False, 0)
        cf_controls.pack_start(_help_button(
            tr('Zeigt, wie sich dein Gesamtkontostand (alle Konten) bis zum Ende der nächsten Monate entwickeln könnte. Grundlage sind die bereits eingetragenen künftigen und wiederkehrenden Buchungen. Mit „Alltagsbuchungen schätzen“ kommt je Monat der Durchschnitt deiner nicht wiederkehrenden Einnahmen und Ausgaben der letzten bis zu drei Monate dazu – abzüglich dessen, was im Monat schon eingetragen ist. Angezeigt werden Monatsendstände – zwischendurch kann der Stand tiefer liegen (z. B. Miete vor Gehaltseingang). Das ist eine Hochrechnung, keine Vorhersage.')),
            False, False, 0)
        self.cashflow_area = Gtk.DrawingArea()
        self.cashflow_area.set_size_request(-1, 250)
        self.cashflow_area.connect("draw", self._on_draw_cashflow)
        cf_box.pack_start(self.cashflow_area, False, False, 0)
        self.cashflow_label = Gtk.Label(xalign=0)
        self.cashflow_label.set_line_wrap(True)
        self.cashflow_label.set_selectable(False)
        cf_box.pack_start(self.cashflow_label, False, False, 0)
        self._cashflow_view = ([], [], "")
        self.cashflow_months_combo.connect("changed", self._refresh_cashflow)
        self.cashflow_estimate_check.connect("toggled", self._refresh_cashflow)

        # -- Abschnitt: Kommende Buchungen --
        up_frame = Gtk.Frame(label=tr('Kommende Buchungen'))
        box.pack_start(up_frame, False, False, 0)
        up_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        up_box.set_border_width(8)
        up_frame.add(up_box)
        up_controls = Gtk.Box(spacing=8)
        up_box.pack_start(up_controls, False, False, 0)
        up_controls.pack_start(Gtk.Label(label=tr('Zeitraum:')), False, False, 0)
        self.upcoming_days_combo = Gtk.ComboBoxText()
        for n in (14, 30, 60, 90):
            self.upcoming_days_combo.append(str(n), tr('{0} Tage').format(n))
        self.upcoming_days_combo.set_active_id("30")
        up_controls.pack_start(self.upcoming_days_combo, False, False, 0)
        up_controls.pack_start(_help_button(
            tr('Alle schon eingetragenen Buchungen des Girokontos der nächsten Tage – auch aus wiederkehrenden Vorlagen – mit dem Kontostand danach. So siehst du, ob das Konto vor dem Gehaltseingang knapp wird. ↺ = wiederkehrend, ◔ = Sparbeitrag. Nicht eingetragene Alltagsausgaben fehlen; das ist keine Vorhersage.')),
            False, False, 0)
        self.upcoming_label = Gtk.Label(xalign=0)
        self.upcoming_label.set_line_wrap(True)
        up_box.pack_start(self.upcoming_label, False, False, 0)
        # Datum, Beschreibung, Kategorie, Betrag, Kontostand danach, Farbe Saldo, Farbe Betrag
        self.upcoming_store = Gtk.ListStore(str, str, str, str, str, str, str)
        self.upcoming_view = Gtk.TreeView(model=self.upcoming_store)
        for i, title in enumerate((tr('Datum'), tr('Beschreibung'), tr('Kategorie'),
                                   tr('Betrag'), tr('Kontostand danach'))):
            renderer = Gtk.CellRendererText()
            if i >= 3:
                renderer.set_property("xalign", 1.0)
            attrs = {"text": i}
            if i == 3:
                attrs.update(foreground=6)
            if i == 4:
                attrs.update(foreground=5)
            column = Gtk.TreeViewColumn(title, renderer, **attrs)
            column.set_resizable(True)
            if i == 1:
                column.set_expand(True)
            self.upcoming_view.append_column(column)
        up_scroll = Gtk.ScrolledWindow()
        up_scroll.set_min_content_height(190)
        up_scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        up_scroll.add(self.upcoming_view)
        up_box.pack_start(up_scroll, False, False, 0)
        self.upcoming_days_combo.connect("changed", self._refresh_upcoming)

        # -- Abschnitt A: Notgroschen einrichten --
        ng_frame = Gtk.Frame(label=tr('Notgroschen einrichten (3–6 Monate Fixkosten)'))
        box.pack_start(ng_frame, False, False, 0)
        ng_grid = Gtk.Grid(column_spacing=8, row_spacing=6)
        ng_grid.set_border_width(8)
        ng_frame.add(ng_grid)

        ng_grid.attach(Gtk.Label(label=tr('Monatliche Fixkosten (€):'), xalign=0), 0, 0, 1, 1)
        self.planning_fixed_costs_spin = Gtk.SpinButton(
            adjustment=Gtk.Adjustment(value=self.store.estimate_monthly_fixed_costs(),
                                       lower=0, upper=100000, step_increment=10,
                                       page_increment=100),
            numeric=True, digits=2,
        )
        self.planning_fixed_costs_spin.connect("value-changed",
                                                lambda w: self._update_notgroschen_preview())
        ng_grid.attach(self.planning_fixed_costs_spin, 1, 0, 1, 1)

        recalc_btn = Gtk.Button(label=tr('Aus wiederkehrenden Ausgaben schätzen'))
        recalc_btn.connect("clicked", self._on_recalc_fixed_costs)
        ng_grid.attach(recalc_btn, 2, 0, 1, 1)

        ng_grid.attach(Gtk.Label(label=tr('Ziel: Monate an Fixkosten:'), xalign=0), 0, 1, 1, 1)
        self.planning_months_spin = Gtk.SpinButton(
            adjustment=Gtk.Adjustment(value=4, lower=1, upper=12,
                                       step_increment=1, page_increment=1),
            numeric=True,
        )
        self.planning_months_spin.connect("value-changed",
                                           lambda w: self._update_notgroschen_preview())
        ng_grid.attach(self.planning_months_spin, 1, 1, 1, 1)
        ng_grid.attach(_help_button(
            tr('Wie viele Monate an Fixkosten der Notgroschen abdecken soll – eine Reserve für unerwartete Ausgaben oder Einkommensausfälle (z. B. Jobverlust, Reparaturen). 3 Monate gelten als absolutes Minimum, 6 Monate als komfortabel; bei unsicherem Einkommen (Selbstständigkeit) eher mehr.')
        ), 2, 1, 1, 1)

        fixed_hint = Gtk.Label(
            xalign=0,
            label=tr('Vorbelegt aus deinen laufenden wiederkehrenden Ausgaben-Vorlagen (Miete, Versicherungen, …). Frei anpassbar, falls nicht alle Fixkosten als wiederkehrende Buchung erfasst sind. Üblich sind 3–6 Monate: eher 3 bei sicherem Einkommen (z. B. Beamte), eher 6 bei unsicherem Einkommen (z. B. Selbstständigkeit).'),
        )
        fixed_hint.set_line_wrap(True)
        ng_grid.attach(fixed_hint, 0, 2, 3, 1)

        self.notgroschen_preview_label = Gtk.Label(xalign=0)
        self.notgroschen_preview_label.set_line_wrap(True)
        ng_grid.attach(self.notgroschen_preview_label, 0, 3, 3, 1)

        ng_create_btn = Gtk.Button(label=tr('Notgroschen-Ziel anlegen/aktualisieren'))
        ng_create_btn.connect("clicked", self._on_create_or_update_notgroschen)
        ng_grid.attach(ng_create_btn, 0, 4, 3, 1)

        # -- Abschnitt B: Anlage-Empfehlung --
        rec_frame = Gtk.Frame(label=tr('Anlage-Empfehlung (einfache Faustregel)'))
        box.pack_start(rec_frame, False, False, 0)
        rec_grid = Gtk.Grid(column_spacing=8, row_spacing=6)
        rec_grid.set_border_width(8)
        rec_frame.add(rec_grid)

        rec_grid.attach(Gtk.Label(label=tr('Netto-Einkommen (monatlich, €):'), xalign=0), 0, 0, 1, 1)
        self.planning_income_spin = Gtk.SpinButton(
            adjustment=Gtk.Adjustment(value=2500, lower=0, upper=1000000,
                                       step_increment=50, page_increment=200),
            numeric=True, digits=2,
        )
        rec_grid.attach(self.planning_income_spin, 1, 0, 1, 1)

        rec_grid.attach(Gtk.Label(label=tr('Startkapital (€):'), xalign=0), 0, 1, 1, 1)
        self.planning_capital_spin = Gtk.SpinButton(
            adjustment=Gtk.Adjustment(value=0, lower=0, upper=10000000,
                                       step_increment=100, page_increment=1000),
            numeric=True, digits=2,
        )
        rec_grid.attach(self.planning_capital_spin, 1, 1, 1, 1)

        rec_grid.attach(Gtk.Label(label=tr('Freizeit-/Pufferbudget (% vom Netto):'), xalign=0),
                         0, 2, 1, 1)
        self.planning_leisure_percent_spin = Gtk.SpinButton(
            adjustment=Gtk.Adjustment(value=10, lower=0, upper=50,
                                       step_increment=1, page_increment=5),
            numeric=True, digits=1,
        )
        rec_grid.attach(self.planning_leisure_percent_spin, 1, 2, 1, 1)
        rec_grid.attach(_help_button(
            tr('Anteil des Netto-Einkommens, der für Freizeit, Hobbys oder als spontaner finanzieller Puffer reserviert bleibt, statt komplett auf Notgroschen/Sparziele/ETF verteilt zu werden. Rein informativ – wird nirgends automatisch als Buchung angelegt.')
        ), 2, 2, 1, 1)

        self.planning_include_goals_check = Gtk.CheckButton(
            label=tr('Weitere Sparziele einbeziehen (Priorität siehe Sparziele-Tab)')
        )
        self.planning_include_goals_check.set_active(True)
        rec_grid.attach(self.planning_include_goals_check, 0, 3, 2, 1)

        # -- Optional: Risikoprofil/Anlagehorizont --
        self.planning_risk_check = Gtk.CheckButton(
            label=tr('Risikoprofil/Anlagehorizont für den ETF-Anteil berücksichtigen (optional)')
        )
        self.planning_risk_check.connect("toggled", self._on_risk_toggle_changed)
        rec_grid.attach(self.planning_risk_check, 0, 4, 2, 1)

        risk_subgrid = Gtk.Grid(column_spacing=8, row_spacing=4)
        risk_subgrid.set_margin_start(20)
        rec_grid.attach(risk_subgrid, 0, 5, 2, 1)

        risk_subgrid.attach(Gtk.Label(label=tr('Anlagehorizont (Jahre):'), xalign=0), 0, 0, 1, 1)
        self.planning_horizon_spin = Gtk.SpinButton(
            adjustment=Gtk.Adjustment(value=10, lower=0, upper=60,
                                       step_increment=1, page_increment=5),
            numeric=True,
        )
        self.planning_horizon_spin.set_sensitive(False)
        risk_subgrid.attach(self.planning_horizon_spin, 1, 0, 1, 1)
        risk_subgrid.attach(_help_button(
            tr('Wie viele Jahre das Geld voraussichtlich investiert bleibt, bevor es gebraucht wird. Kurzer Horizont = höheres Risiko, dass ein Kurseinbruch sich nicht mehr erholt, bevor das Geld gebraucht wird – daher bei kurzem Horizont ein kleinerer ETF-Anteil.')
        ), 2, 0, 1, 1)

        risk_subgrid.attach(Gtk.Label(label=tr('Risikoprofil:'), xalign=0), 0, 1, 1, 1)
        self.planning_risk_combo = Gtk.ComboBoxText()
        self.planning_risk_combo.append("konservativ", tr('Konservativ'))
        self.planning_risk_combo.append("ausgewogen", tr('Ausgewogen'))
        self.planning_risk_combo.append("offensiv", tr('Offensiv'))
        self.planning_risk_combo.set_active_id("ausgewogen")
        self.planning_risk_combo.set_sensitive(False)
        risk_subgrid.attach(self.planning_risk_combo, 1, 1, 1, 1)
        risk_subgrid.attach(_help_button(
            tr('Wie viel Wertschwankung (und damit Verlustrisiko) du bereit bist einzugehen, um langfristig höhere Renditechancen zu haben. Konservativ = mehr Sicherheitsreserve, weniger ETF-Anteil; offensiv = mehr ETF-Anteil, mehr Schwankung.')
        ), 2, 1, 1, 1)

        risk_hint = Gtk.Label(
            xalign=0,
            label=tr('Grobe Faustregel: je kürzer der Horizont bzw. je konservativer das Profil, desto mehr vom Investitionsbetrag als Sicherheitsreserve (Tagesgeld) statt in den ETF-Sparplan. Unter 3 Jahren Horizont wird ganz von Aktien-ETFs abgeraten, da kurzfristige Kursschwankungen zu riskant wären.'),
        )
        risk_hint.set_line_wrap(True)
        risk_subgrid.attach(risk_hint, 0, 2, 2, 1)

        calc_rec_btn = Gtk.Button(label=tr('Empfehlung berechnen'))
        calc_rec_btn.connect("clicked", self._on_calculate_recommendation)
        rec_grid.attach(calc_rec_btn, 0, 6, 2, 1)

        self.recommendation_label = Gtk.Label(xalign=0)
        self.recommendation_label.set_line_wrap(True)
        rec_grid.attach(self.recommendation_label, 0, 7, 2, 1)

        action_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        rec_grid.attach(action_box, 0, 8, 2, 1)

        apply_etf_btn = Gtk.Button(label=tr('Monatliche ETF-Rate übernehmen'))
        apply_etf_btn.connect("clicked", self._on_apply_recommendation_to_etf)
        action_box.pack_start(apply_etf_btn, False, False, 0)

        apply_capital_btn = Gtk.Button(label=tr('Startkapital-Anteile als Fortschritt vormerken'))
        apply_capital_btn.connect("clicked", self._on_apply_capital_to_notgroschen)
        action_box.pack_start(apply_capital_btn, False, False, 0)

        self.apply_capital_as_transaction_check = Gtk.CheckButton(
            label=tr('Dabei auch als Buchung verbuchen (Kontostand sinkt entsprechend)')
        )
        self.apply_capital_as_transaction_check.set_active(True)
        rec_grid.attach(self.apply_capital_as_transaction_check, 0, 9, 2, 1)

        capital_hint = Gtk.Label(
            xalign=0,
            label=tr('Wichtig: Ohne diese Buchung bleibt dein Kontostand oben unverändert, obwohl die Sparziele-Fortschritte steigen – dasselbe Geld würde dir beim nächsten Mal fälschlich erneut als Startkapital angeboten. Häkchen nur entfernen, wenn das eingegebene Startkapital NICHT aus deinem hinterlegten Kontostand stammt (z. B. separates Erbe/Depot, das dort nicht mitgezählt wird).'),
        )
        capital_hint.set_line_wrap(True)
        rec_grid.attach(capital_hint, 0, 10, 2, 1)

        disclaimer = Gtk.Label(xalign=0)
        disclaimer.set_line_wrap(True)
        disclaimer.set_markup(
            tr('<small>Diese Aufteilung folgt der gängigen Faustregel „Notgroschen (und ggf. weitere Ziele) vor Investieren“ sowie einer einfachen Horizont-/Risiko-Faustregel für den ETF-Anteil. Beides sind transparente Modellrechnungen – KEINE individuelle Finanzberatung. Sie berücksichtigen weder Schulden noch Steuern noch deine tatsächliche persönliche Risikotragfähigkeit. Alle Werte lassen sich frei anpassen; für eine verbindliche Einschätzung wende dich an eine unabhängige Finanzberatung.</small>')
        )
        rec_grid.attach(disclaimer, 0, 11, 2, 1)

        self._current_recommendation = None
        self._update_notgroschen_preview()
        self._refresh_current_balance_display()
        return outer

    def _on_save_starting_balance(self, widget):
        try:
            date_obj = datetime.datetime.strptime(
                self.balance_date_entry.get_text().strip(), "%d.%m.%Y"
            ).date()
        except ValueError:
            date_obj = datetime.date.today()
        self.store.set_starting_balance(self.balance_amount_spin.get_value(), date_obj.isoformat())
        self._refresh_current_balance_display()

    def _refresh_current_balance_display(self):
        if not hasattr(self, "current_balance_label"):
            return
        balance = self.store.get_current_account_balance()
        if balance is None:
            self.current_balance_label.set_markup(
                tr('<i>Noch kein Kontostand hinterlegt – oben Stichtag und Betrag eintragen und speichern.</i>')
            )
        else:
            bd = self.store.get_balance_breakdown()
            if bd and (self.store.notgroschen_pocket_enabled() or len(bd["accounts"]) > 1):
                lines = [f"{GLib.markup_escape_text(a['name'])}: <b>{fmt_amount(a['balance'])}</b>"
                         for a in bd["accounts"]]
                if self.store.notgroschen_pocket_enabled():
                    lines.append(tr('Notgroschen-Unterkonto: <b>{0}</b>').format(fmt_amount(bd['pocket'])))
                lines.append(tr('Gesamt: <b>{0}</b>').format(fmt_amount(bd['total'])))
                self.current_balance_label.set_markup("\n".join(lines))
            else:
                self.current_balance_label.set_markup(
                    tr('Aktueller Kontostand (berechnet): <b>{0}</b>').format(fmt_amount(balance))
                )
        self._refresh_cashflow()
        self._refresh_upcoming()

    def _on_payday_changed(self, *_args):
        self.store.set_payday(int(self.payday_spin.get_value()))
        self.store.set_payday_buffer(self.payday_buffer_spin.get_value())
        self.period_combo.set_sensitive(self.store.get_payday() > 0)
        if self.store.get_setting("period_mode", "calendar") == "cycle":
            self._apply_period_change()

    def _on_period_mode_changed(self, combo):
        self.store.set_period_mode(combo.get_active_id() or "calendar")
        self._apply_period_change()

    def _apply_period_change(self):
        """Zeitraum-Modus (oder Zahltag) hat sich geändert: alles neu zeichnen."""
        self.stats_month = datetime.datetime.strptime(self.store.current_period(), "%Y-%m").date()
        self._refresh_dashboard()
        self._refresh_stats()
        self._refresh_budgets_tab()
        self._refresh_report_months()

    def _refresh_cashflow(self, *_args):
        if not hasattr(self, "cashflow_area"):
            return
        fc = self.store.cashflow_forecast(int(self.cashflow_months_combo.get_active_id() or 6),
                                          include_estimate=self.cashflow_estimate_check.get_active())
        if fc is None:
            self._cashflow_view = ([], [], tr('Erst oben einen Kontostand hinterlegen – dann erscheint hier die Vorschau.'))
            self.cashflow_label.set_text("")
            self.cashflow_area.queue_draw()
            return
        names = months_short()
        month_names = months()

        def short(month):
            return f"{names[int(month[5:7]) - 1]} {month[2:4]}"

        def long_label(month):
            return f"{month_names[int(month[5:7]) - 1]} {month[:4]}"

        pts = fc["months"]
        labels = [tr('Heute')] + [short(m["month"]) for m in pts]
        values = [fc["start_balance"]] + [m["balance"] for m in pts]
        self._cashflow_view = (labels, [{"name": tr('Gesamtkontostand'), "color": (0.2, 0.47, 0.75),
                                         "values": values}], "")
        end = pts[-1]
        lines = [tr('Kontostand heute {0} → Ende {1}: {2}.').format(
            fmt_amount(fc["start_balance"]), long_label(end["month"]), fmt_amount(end["balance"]))]
        if fc["first_negative"]:
            lines.append(tr('Achtung: Zum Ende {0} liegt das Konto voraussichtlich im Minus (tiefster Monatsendstand {1}).').format(
                long_label(fc["first_negative"]), fmt_amount(fc["lowest"]["balance"])))
        else:
            lines.append(tr('Tiefster erwarteter Stand zum Monatsende: {0} ({1}).').format(
                fmt_amount(fc["lowest"]["balance"]), long_label(fc["lowest"]["month"])))
        if fc["include_estimate"]:
            if fc["months_used"]:
                lines.append(tr('Geschätzt: im Schnitt {0} Einnahmen und {1} Ausgaben pro Monat außerhalb wiederkehrender Buchungen (Ø der letzten {2} Monate).').format(
                    fmt_amount(fc["avg_in"]), fmt_amount(fc["avg_out"]), fc["months_used"]))
            else:
                lines.append(tr('Keine Vormonate mit Buchungen – es zählen nur eingetragene und wiederkehrende Buchungen.'))
        self.cashflow_label.set_text("\n".join(lines))
        self.cashflow_area.queue_draw()

    def _refresh_upcoming(self, *_args):
        if not hasattr(self, "upcoming_store"):
            return
        self.upcoming_store.clear()
        t = theme.current()
        data = self.store.upcoming_bookings(int(self.upcoming_days_combo.get_active_id() or 30))
        if data is None:
            self.upcoming_label.set_text(tr('Erst oben einen Kontostand hinterlegen – dann erscheinen hier die kommenden Buchungen.'))
            return

        def short(iso):
            d = datetime.date.fromisoformat(iso)
            return f"{d.day:02d}.{d.month:02d}."
        for it in data["items"]:
            mark = (" ↺" if it["recurring"] else "") + (" ◔" if it["savings"] else "")
            self.upcoming_store.append([
                short(it["date"]), (it["description"] or it["category_name"]) + mark,
                f"{it['icon']} {it['category_name']}", fmt_amount(it["amount"]),
                fmt_amount(it["balance"]),
                t["negative"] if it["balance"] < 0 else t["text"],
                t["positive"] if it["amount"] > 0 else t["text"]])
        if not data["items"]:
            self.upcoming_label.set_text(tr('In den nächsten {0} Tagen sind keine Buchungen eingetragen. Kontostand heute: {1}.').format(
                data["days"], fmt_amount(data["start_balance"])))
            return
        low = data["lowest"]
        lines = [tr('Heute {0} → nach {1} Tagen {2}. Niedrigster Stand: {3} am {4}').format(
            fmt_amount(data["start_balance"]), data["days"], fmt_amount(data["end_balance"]),
            fmt_amount(low["balance"]), short(low["date"]))]
        if data["first_negative"]:
            lines.append(tr('Achtung: Am {0} liegt das Konto voraussichtlich im Minus.').format(
                short(data["first_negative"]["date"])))
        self.upcoming_label.set_text("\n".join(lines))

    def _on_draw_cashflow(self, widget, cr):
        labels, series, empty = self._cashflow_view
        return _draw_band_chart(widget, cr, labels, series, zero_line=True, empty_text=empty)

    def _on_manage_accounts(self, widget):
        dialog = AccountsDialog(self, self.store)
        dialog.run()
        dialog.destroy()
        self._refresh_current_balance_display()
        self._refresh_dashboard()

    def _on_toggle_pocket(self, widget):
        self.store.set_notgroschen_pocket(widget.get_active())
        self._refresh_current_balance_display()

    def _on_apply_balance_to_recommendation(self, widget):
        bd = self.store.get_balance_breakdown()
        if bd is not None:
            self.planning_capital_spin.set_value(max(0.0, bd["total"] - bd["pocket"]))

    def _on_recalc_fixed_costs(self, widget):
        self.planning_fixed_costs_spin.set_value(self.store.estimate_monthly_fixed_costs())

    def _update_notgroschen_preview(self):
        if not hasattr(self, "notgroschen_preview_label"):
            return
        fixed = self.planning_fixed_costs_spin.get_value()
        months = int(self.planning_months_spin.get_value())
        target = fixed * months
        existing = self.store.get_goal_by_name("Notgroschen")
        if existing:
            current = existing["current_amount"]
            status = (tr('Bestehendes Sparziel „Notgroschen“: {0} von aktuell {1} angespart.').format(fmt_amount(current), fmt_amount(existing['target_amount'])))
        else:
            status = tr('Noch kein Sparziel „Notgroschen“ angelegt.')
        text = tr('Zielbetrag bei {0} Monaten Fixkosten: <b>{1}</b>\n{2}').format(months, fmt_amount(target), status)
        cov = self.store.emergency_coverage()
        if cov and cov["fixed_months"] and cov["amount"] > 0:
            if cov["total_months"]:
                text += "\n" + GLib.markup_escape_text(tr('Abgesichert: {0} – das reicht für {1} Monate Fixkosten (bei deinen durchschnittlichen Gesamtausgaben: {2} Monate).').format(
                    fmt_amount(cov["amount"]), f"{cov['fixed_months']:.1f}", f"{cov['total_months']:.1f}"))
            else:
                text += "\n" + GLib.markup_escape_text(tr('Abgesichert: {0} – das reicht für {1} Monate Fixkosten.').format(
                    fmt_amount(cov["amount"]), f"{cov['fixed_months']:.1f}"))
        self.notgroschen_preview_label.set_markup(text)

    def _on_create_or_update_notgroschen(self, widget):
        fixed = self.planning_fixed_costs_spin.get_value()
        months = int(self.planning_months_spin.get_value())
        target = fixed * months
        existing = self.store.get_goal_by_name("Notgroschen")
        if existing:
            self.store.update_goal_target(existing["id"], target)
        else:
            self.store.add_goal("Notgroschen", target, None)
        self._update_notgroschen_preview()
        self._refresh_goals_tab()

    def _on_risk_toggle_changed(self, widget):
        active = widget.get_active()
        self.planning_horizon_spin.set_sensitive(active)
        self.planning_risk_combo.set_sensitive(active)

    def _on_calculate_recommendation(self, widget):
        net_income = self.planning_income_spin.get_value()
        capital = self.planning_capital_spin.get_value()
        leisure = net_income * (self.planning_leisure_percent_spin.get_value() / 100)
        fixed = self.planning_fixed_costs_spin.get_value()
        months = int(self.planning_months_spin.get_value())
        ng_target = fixed * months

        if self.planning_include_goals_check.get_active():
            # Alle Sparziele in ihrer manuell im Sparziele-Tab festgelegten
            # Priorität übernehmen. Der Notgroschen-Zielbetrag wird dabei
            # immer live aus den Feldern oben berechnet (nicht aus dem
            # gespeicherten Ziel gelesen), damit sich Änderungen an den
            # Fixkosten/Zielmonaten sofort in der Vorschau widerspiegeln.
            all_goals = self.store.list_goals()
            goals_input = []
            has_notgroschen = any(g["name"] == "Notgroschen" for g in all_goals)
            if not has_notgroschen:
                # Noch kein Notgroschen-Ziel angelegt -> virtuell an erster
                # Stelle einplanen, damit die Empfehlung trotzdem sinnvoll ist.
                goals_input.append({"id": None, "name": "Notgroschen",
                                     "target_amount": ng_target, "current_amount": 0.0})
            for g in all_goals:
                target = ng_target if g["name"] == "Notgroschen" else g["target_amount"]
                goals_input.append({
                    "id": g["id"], "name": g["name"],
                    "target_amount": target, "current_amount": g["current_amount"],
                })
        else:
            # Nur Notgroschen berücksichtigen, unabhängig von seiner Priorität
            # unter den übrigen Zielen.
            ng_existing = self.store.get_goal_by_name("Notgroschen")
            ng_current = ng_existing["current_amount"] if ng_existing else 0.0
            goals_input = [{
                "id": ng_existing["id"] if ng_existing else None,
                "name": "Notgroschen", "target_amount": ng_target, "current_amount": ng_current,
            }]

        rec = FinanceStore.recommend_allocation_multi(
            net_income=net_income, monthly_fixed_costs=fixed, leisure_amount=leisure,
            starting_capital=capital, goals=goals_input,
        )

        if self.planning_risk_check.get_active():
            horizon = self.planning_horizon_spin.get_value()
            profile = self.planning_risk_combo.get_active_id()
            share = FinanceStore.suggest_equity_share(horizon, profile)
            rec["risk_applied"] = True
            rec["equity_share_percent"] = share
            rec["monthly_to_equity"] = round(rec["monthly_to_etf"] * share / 100, 2)
            rec["monthly_to_safety"] = round(rec["monthly_to_etf"] - rec["monthly_to_equity"], 2)
            rec["capital_to_equity"] = round(rec["capital_to_etf"] * share / 100, 2)
            rec["capital_to_safety"] = round(rec["capital_to_etf"] - rec["capital_to_equity"], 2)
        else:
            rec["risk_applied"] = False

        self._current_recommendation = rec

        lines = [
            tr('Monatlich verfügbar (Netto abzüglich Fixkosten von {0} und Freizeitbudget von {1}): <b>{2}</b>').format(fmt_amount(fixed), fmt_amount(leisure), fmt_amount(rec['monthly_available'])),
            tr('Startkapital: <b>{0}</b>').format(fmt_amount(capital)),
            "",
        ]
        for g in rec["goals"]:
            if g["fully_funded"]:
                status = tr("bereits voll gedeckt") if g["gap_before"] <= 0 else tr('wird damit voll gedeckt')
            else:
                eta = (tr(', ca. {0} Monate bei diesem Tempo').format(g['months_to_fill'])
                       if g["months_to_fill"] else tr(', reicht mit aktuellem Tempo noch nicht'))
                status = tr('Lücke bleibt: {0}{1}').format(fmt_amount(g['remaining_gap']), eta)
            lines.append(
                tr('• <b>{0}</b> (Ziel: {1}, bereits {2} vorhanden): {3} aus Startkapital, {4}/Monat – {5}').format(g['name'], fmt_amount(g['target_amount']), fmt_amount(g['current_amount']), fmt_amount(g['capital_allocated']), fmt_amount(g['monthly_allocated']), status)
            )

        lines.append("")
        warn = theme.current()["warn"]
        if not rec["all_goals_funded"]:
            # Noch nicht alles angespart: Hinweis, was danach investierbar wäre.
            eta = (tr(' (ca. {0} Monate bei diesem Tempo)').format(rec['months_until_funded'])
                   if rec["months_until_funded"] else "")
            lines.append(f'<span foreground="{warn}"><b>' + tr('Rest zum Investieren: aktuell {0}, weil noch nicht alle Sparziele (z. B. der Notgroschen) angespart sind.').format(fmt_amount(0)) + '</b></span>')
            if rec["monthly_available"] > 0:
                lines.append(f'<span foreground="{warn}"><b>' + tr('Sobald sie gedeckt sind{0}, könntest du die folgenden Beträge investieren:').format(eta) + '</b></span>')
                if rec["risk_applied"]:
                    future_equity = round(rec["monthly_available"] * rec["equity_share_percent"] / 100, 2)
                    future_safety = round(rec["monthly_available"] - future_equity, 2)
                    lines.append(tr('  → ETF-Sparplan: <b>{0}</b>/Monat (empfohlener ETF-Anteil {1}% bei {2} Jahren Horizont, Profil „{3}“)').format(fmt_amount(future_equity), rec['equity_share_percent'], int(self.planning_horizon_spin.get_value()), self.planning_risk_combo.get_active_text()))
                    lines.append(tr('  → Sicherheitsreserve (z. B. Tagesgeld): <b>{0}</b>/Monat').format(fmt_amount(future_safety)))
                else:
                    lines.append(tr('  → z. B. ETF-Sparplan: <b>{0}</b>/Monat').format(fmt_amount(rec['monthly_available'])))
        elif rec["risk_applied"]:
            lines.append(
                tr('Rest zum Investieren – bei {0} Jahren Horizont, Profil „{1}“: empfohlener ETF-Anteil <b>{2}%</b>, Rest als Sicherheitsreserve:').format(int(self.planning_horizon_spin.get_value()), self.planning_risk_combo.get_active_text(), rec['equity_share_percent'])
            )
            lines.append(
                tr('  → ETF-Sparplan: <b>{0}</b>/Monat, <b>{1}</b> Startkapital').format(fmt_amount(rec['monthly_to_equity']), fmt_amount(rec['capital_to_equity']))
            )
            lines.append(
                tr('  → Sicherheitsreserve (z. B. Tagesgeld): <b>{0}</b>/Monat, <b>{1}</b> Startkapital').format(fmt_amount(rec['monthly_to_safety']), fmt_amount(rec['capital_to_safety']))
            )
        if rec["all_goals_funded"] and not rec["risk_applied"]:
            lines.append(
                tr('Rest zum Investieren (z. B. ETF-Sparplan): <b>{0}</b>/Monat, <b>{1}</b> Startkapital').format(fmt_amount(rec['monthly_to_etf']), fmt_amount(rec['capital_to_etf']))
            )

        self.recommendation_label.set_markup("\n".join(lines))

    def _on_apply_recommendation_to_etf(self, widget):
        if not self._current_recommendation:
            return
        rec = self._current_recommendation
        amount = rec["monthly_to_equity"] if rec.get("risk_applied") else rec["monthly_to_etf"]
        if amount <= 0:
            return
        self.etf_amount_spin.set_value(amount)
        self._go_to("etf")

    def _on_apply_capital_to_notgroschen(self, widget):
        if not self._current_recommendation:
            return
        book_as_transaction = self.apply_capital_as_transaction_check.get_active()
        applied_any = False
        for g in self._current_recommendation["goals"]:
            amount = g["capital_allocated"]
            if amount <= 0:
                continue
            goal_id = g["id"]
            if goal_id is None:
                # Notgroschen-Ziel existierte noch nicht -> zuerst anlegen
                self._on_create_or_update_notgroschen(widget)
                created = self.store.get_goal_by_name("Notgroschen")
                goal_id = created["id"] if created else None
                if goal_id is None:
                    continue
            # Standardmäßig als echte Buchung verbucht (Checkbox), damit der
            # Kontostand oben entsprechend sinkt und dasselbe Geld nicht beim
            # nächsten Mal erneut als Startkapital angeboten wird. Nur ohne
            # Buchung, wenn das Startkapital nachweislich NICHT aus dem
            # hinterlegten Kontostand stammt.
            self.store.add_contribution(
                goal_id, datetime.date.today().isoformat(), amount,
                create_transaction=book_as_transaction, goal_name=g["name"],
            )
            applied_any = True
        if applied_any:
            self._update_notgroschen_preview()
            self._refresh_goals_tab()
            if book_as_transaction:
                self._after_transactions_changed()
            else:
                self._refresh_current_balance_display()

    # =====================================================================
    # Tab 5: ETF-Sparplan
    # =====================================================================

    def _build_etf_tab(self):
        outer = Gtk.ScrolledWindow()
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        box.set_border_width(10)
        outer.add(box)

        form = Gtk.Grid(column_spacing=8, row_spacing=6)
        box.pack_start(form, False, False, 0)

        row = 0
        form.attach(Gtk.Label(label=tr('Name:'), xalign=0), 0, row, 1, 1)
        self.etf_name_entry = Gtk.Entry(text="Mein ETF-Sparplan")
        form.attach(self.etf_name_entry, 1, row, 1, 1)

        row += 1
        form.attach(Gtk.Label(label=tr('Monatliche Rate (€):'), xalign=0), 0, row, 1, 1)
        self.etf_amount_spin = Gtk.SpinButton(
            adjustment=Gtk.Adjustment(value=100, lower=1, upper=100000,
                                       step_increment=10, page_increment=50),
            numeric=True, digits=2,
        )
        form.attach(self.etf_amount_spin, 1, row, 1, 1)

        row += 1
        form.attach(Gtk.Label(label=tr('Erwartete jährl. Rendite (%):'), xalign=0), 0, row, 1, 1)
        self.etf_return_spin = Gtk.SpinButton(
            adjustment=Gtk.Adjustment(value=6.0, lower=-20, upper=30,
                                       step_increment=0.5, page_increment=1),
            numeric=True, digits=2,
        )
        form.attach(self.etf_return_spin, 1, row, 1, 1)

        row += 1
        form.attach(Gtk.Label(label=tr('Laufzeit (Jahre):'), xalign=0), 0, row, 1, 1)
        self.etf_years_spin = Gtk.SpinButton(
            adjustment=Gtk.Adjustment(value=10, lower=1, upper=60,
                                       step_increment=1, page_increment=5),
            numeric=True,
        )
        form.attach(self.etf_years_spin, 1, row, 1, 1)

        row += 1
        form.attach(Gtk.Label(label=tr('Jährliche Erhöhung der Sparrate (%):'), xalign=0),
                    0, row, 1, 1)
        self.etf_increase_spin = Gtk.SpinButton(
            adjustment=Gtk.Adjustment(value=0, lower=0, upper=50,
                                       step_increment=0.5, page_increment=5),
            numeric=True, digits=2,
        )
        form.attach(self.etf_increase_spin, 1, row, 1, 1)
        form.attach(_help_button(
            tr('Erhöht die monatliche Sparrate jedes Jahr um diesen Prozentsatz, z. B. um eine erwartete Gehaltssteigerung nachzubilden. 0 % = die Sparrate bleibt über die gesamte Laufzeit konstant.')
        ), 2, row, 1, 1)

        row += 1
        form.attach(Gtk.Label(label=tr('Maximale Sparrate (€, 0 = kein Deckel):'), xalign=0),
                    0, row, 1, 1)
        self.etf_cap_spin = Gtk.SpinButton(
            adjustment=Gtk.Adjustment(value=0, lower=0, upper=100000,
                                       step_increment=10, page_increment=50),
            numeric=True, digits=2,
        )
        form.attach(self.etf_cap_spin, 1, row, 1, 1)
        form.attach(_help_button(
            tr('Obergrenze für die Sparrate, falls sie sich durch die jährliche Erhöhung sonst unbegrenzt weiter steigern würde. 0 bedeutet: kein Deckel, die Rate wächst ungebremst weiter.')
        ), 2, row, 1, 1)

        # -- Steuer-Einstellungen --
        tax_frame = Gtk.Frame(label=tr('Deutsche Kapitalertragsteuer (vereinfacht, anpassbar)'))
        box.pack_start(tax_frame, False, False, 0)
        tax_grid = Gtk.Grid(column_spacing=8, row_spacing=6)
        tax_grid.set_border_width(8)
        tax_frame.add(tax_grid)

        self.etf_vorab_check = Gtk.CheckButton(
            label=tr('Jährliche Vorabpauschale simulieren (statt Einmalbesteuerung am Laufzeitende)')
        )
        self.etf_vorab_check.connect("toggled", self._on_vorab_toggled)
        tax_grid.attach(self.etf_vorab_check, 0, 0, 3, 1)

        tax_grid.attach(Gtk.Label(label=tr('Basiszins (%, jährlich vom BMF festgelegt):'), xalign=0),
                         0, 1, 1, 1)
        self.etf_basiszins_spin = Gtk.SpinButton(
            adjustment=Gtk.Adjustment(value=2.55, lower=0, upper=15,
                                       step_increment=0.1, page_increment=0.5),
            numeric=True, digits=2,
        )
        self.etf_basiszins_spin.set_sensitive(False)
        tax_grid.attach(self.etf_basiszins_spin, 1, 1, 1, 1)
        tax_grid.attach(_help_button(
            tr('Zinssatz, den das Bundesfinanzministerium jährlich für die Vorabpauschale-Berechnung festlegt (orientiert sich an langfristigen Bundesanleihen). Ändert sich jährlich – der voreingestellte Wert ist nur ein Richtwert, aktuellen Wert bei Bedarf nachschlagen.')
        ), 2, 1, 1, 1)

        tax_grid.attach(Gtk.Label(label=tr('Teilfreistellung (%):'), xalign=0), 0, 2, 1, 1)
        self.etf_teilfreistellung_spin = Gtk.SpinButton(
            adjustment=Gtk.Adjustment(value=30, lower=0, upper=60,
                                       step_increment=5, page_increment=10),
            numeric=True, digits=1,
        )
        tax_grid.attach(self.etf_teilfreistellung_spin, 1, 2, 1, 1)
        tax_grid.attach(_help_button(
            tr('Anteil des Fondsgewinns, der steuerfrei bleibt (§20 InvStG), um die Vorbelastung durch Unternehmenssteuern auszugleichen. 30 % ist der übliche Satz für Aktienfonds-ETFs mit mindestens 51 % Aktienquote. Bei Anleihen-ETFs 0 %, bei Mischfonds meist 15 %, bei Immobilienfonds 60–80 %.')
        ), 2, 2, 1, 1)

        tax_grid.attach(Gtk.Label(label=tr('Kapitalertragsteuer (%):'), xalign=0), 0, 3, 1, 1)
        self.etf_kest_spin = Gtk.SpinButton(
            adjustment=Gtk.Adjustment(value=25, lower=0, upper=50,
                                       step_increment=1, page_increment=5),
            numeric=True, digits=2,
        )
        tax_grid.attach(self.etf_kest_spin, 1, 3, 1, 1)
        tax_grid.attach(_help_button(
            tr('Die pauschale Abgeltungsteuer auf Kapitalerträge in Deutschland, gesetzlich 25 %. In der Regel nicht anzupassen, außer für Was-wäre-wenn-Szenarien.')
        ), 2, 3, 1, 1)

        tax_grid.attach(Gtk.Label(label=tr('Solidaritätszuschlag (%):'), xalign=0), 0, 4, 1, 1)
        self.etf_soli_spin = Gtk.SpinButton(
            adjustment=Gtk.Adjustment(value=5.5, lower=0, upper=20,
                                       step_increment=0.5, page_increment=1),
            numeric=True, digits=2,
        )
        tax_grid.attach(self.etf_soli_spin, 1, 4, 1, 1)
        tax_grid.attach(_help_button(
            tr('Zuschlag von 5,5 % auf die Kapitalertragsteuer (nicht auf den Gewinn selbst) – gesetzlich vorgegeben, in der Regel nicht anzupassen.')
        ), 2, 4, 1, 1)

        tax_grid.attach(Gtk.Label(label=tr('Sparerpauschbetrag (€/Jahr):'), xalign=0), 0, 5, 1, 1)
        self.etf_pauschbetrag_spin = Gtk.SpinButton(
            adjustment=Gtk.Adjustment(value=1000, lower=0, upper=5000,
                                       step_increment=100, page_increment=500),
            numeric=True, digits=0,
        )
        tax_grid.attach(self.etf_pauschbetrag_spin, 1, 5, 1, 1)
        tax_grid.attach(_help_button(
            tr('Steuerfreibetrag auf Kapitalerträge: 1.000 € pro Jahr bei Einzelveranlagung, 2.000 € bei Zusammenveranlagung (Ehepaare, Stand 2023). Wird hier nur einmalig (ohne Vorabpauschale) bzw. jährlich (mit Vorabpauschale) angesetzt – in der Realität ist er über einen Freistellungsauftrag auf mehrere Banken/Depots aufteilbar.')
        ), 2, 5, 1, 1)

        self.etf_tax_hint = Gtk.Label(xalign=0)
        self.etf_tax_hint.set_line_wrap(True)
        self._update_tax_hint()
        tax_grid.attach(self.etf_tax_hint, 0, 6, 3, 1)

        # -- Freibetrag-Tracker --
        fb_frame = Gtk.Frame(label=tr('Freibetrag (Sparerpauschbetrag) im Jahr'))
        box.pack_start(fb_frame, False, False, 0)
        fb_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        fb_box.set_border_width(8)
        fb_frame.add(fb_box)
        fb_top = Gtk.Box(spacing=8)
        fb_box.pack_start(fb_top, False, False, 0)
        fb_top.pack_start(Gtk.Label(label=tr('Jahr:')), False, False, 0)
        self.freibetrag_year_spin = Gtk.SpinButton(
            adjustment=Gtk.Adjustment(value=datetime.date.today().year, lower=2000, upper=2100,
                                       step_increment=1, page_increment=5), numeric=True)
        self.freibetrag_year_spin.connect("value-changed", lambda w: self._refresh_freibetrag())
        fb_top.pack_start(self.freibetrag_year_spin, False, False, 0)
        fb_top.pack_start(_help_button(
            tr('Hier pflegst du, wie viel deines Freistellungsauftrags je Bank/Depot schon verbraucht ist. Den verbrauchten Betrag findest du in der Steuerbescheinigung bzw. im Online-Banking deiner Bank – Plutos kennt deine Depots nicht und trägt ihn nicht selbst ein. Das ist eine Gedächtnisstütze, keine Steuerberatung.')),
            False, False, 0)
        self.freibetrag_label = Gtk.Label(xalign=0)
        self.freibetrag_label.set_line_wrap(True)
        fb_box.pack_start(self.freibetrag_label, False, False, 0)
        self.freibetrag_bar = Gtk.ProgressBar()
        fb_box.pack_start(self.freibetrag_bar, False, False, 0)
        fb_buttons = Gtk.Box(spacing=8)
        fb_box.pack_start(fb_buttons, False, False, 0)
        fb_manage = Gtk.Button(label=tr('Freibetrag verwalten…'))
        fb_manage.connect("clicked", self._on_manage_freibetrag)
        fb_buttons.pack_start(fb_manage, False, False, 0)
        fb_apply = Gtk.Button(label=tr('Restfreibetrag in Rechner übernehmen'))
        fb_apply.set_tooltip_text(tr('Setzt den Sparerpauschbetrag im Rechner oben auf den noch freien Betrag.'))
        fb_apply.connect("clicked", self._on_apply_freibetrag)
        fb_buttons.pack_start(fb_apply, False, False, 0)
        self._refresh_freibetrag()

        calc_btn = Gtk.Button(label=tr('Berechnen & Speichern'))
        calc_btn.connect("clicked", self._on_calculate_etf)
        box.pack_start(calc_btn, False, False, 0)

        self.etf_summary_label = Gtk.Label(label="", xalign=0)
        self.etf_summary_label.set_line_wrap(True)
        box.pack_start(self.etf_summary_label, False, False, 0)

        scen_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        box.pack_start(scen_box, False, False, 0)
        scen_label = Gtk.Label()
        scen_label.set_markup(tr('<b>Szenarien</b> – Rendite ±'))
        scen_box.pack_start(scen_label, False, False, 0)
        self.etf_spread_spin = Gtk.SpinButton(
            adjustment=Gtk.Adjustment(value=2.0, lower=0, upper=20,
                                       step_increment=0.5, page_increment=1),
            digits=1, numeric=True)
        scen_box.pack_start(self.etf_spread_spin, False, False, 0)
        scen_box.pack_start(Gtk.Label(label=tr('Prozentpunkte   Inflation:')), False, False, 0)
        self.etf_inflation_spin = Gtk.SpinButton(
            adjustment=Gtk.Adjustment(value=2.0, lower=0, upper=15,
                                       step_increment=0.5, page_increment=1),
            digits=1, numeric=True)
        scen_box.pack_start(self.etf_inflation_spin, False, False, 0)
        scen_box.pack_start(Gtk.Label(label=tr('% p.a.')), False, False, 0)
        scen_box.pack_start(_help_button(
            tr('Zeigt, wie stark das Ergebnis streuen kann, wenn die Rendite besser oder schlechter ausfällt als angenommen. „Kaufkraftbereinigt“ zieht die Inflation ab und gibt den Endwert nach Steuern in heutiger Kaufkraft an. Das sind Rechenbeispiele, keine Prognose und keine Anlageempfehlung.')),
            False, False, 0)

        # Szenario, Rendite, Endwert vor Steuern, nach Steuern, kaufkraftbereinigt
        self.etf_scenario_store = Gtk.ListStore(str, str, str, str, str)
        self.etf_scenario_view = Gtk.TreeView(model=self.etf_scenario_store)
        for i, title in enumerate(("Szenario", "Rendite p.a.", tr('Endwert vor Steuern'),
                                   tr('Endwert nach Steuern'), tr('nach Steuern, heutige Kaufkraft'))):
            renderer = Gtk.CellRendererText()
            renderer.set_property("xalign", 1.0 if i else 0.0)
            column = Gtk.TreeViewColumn(tr(title), renderer, text=i)
            column.set_expand(True)
            self.etf_scenario_view.append_column(column)
        box.pack_start(self.etf_scenario_view, False, False, 0)

        mc_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        box.pack_start(mc_box, False, False, 0)
        mc_label = Gtk.Label()
        mc_label.set_markup(tr('<b>Streuung</b> – Schwankung (Volatilität):'))
        mc_box.pack_start(mc_label, False, False, 0)
        self.etf_vol_spin = Gtk.SpinButton(
            adjustment=Gtk.Adjustment(value=15.0, lower=0, upper=60, step_increment=0.5, page_increment=5),
            digits=1, numeric=True)
        mc_box.pack_start(self.etf_vol_spin, False, False, 0)
        mc_box.pack_start(Gtk.Label(label=tr('% p.a.')), False, False, 0)
        mc_box.pack_start(_help_button(
            tr('800 Zufallsverläufe mit der oben eingestellten Rendite und Schwankung. Das Band zeigt, in welchem Bereich 80 % der Verläufe landen (10 %–90 %), die Linie den Median. Breit gestreute Aktien-ETFs schwanken historisch grob um 15 % pro Jahr – das ist ein Rechenbeispiel, keine Prognose und keine Anlageempfehlung. Die Steuer wird in dieser Grafik vereinfacht am Laufzeitende angesetzt.')),
            False, False, 0)
        self.etf_mc_area = Gtk.DrawingArea()
        self.etf_mc_area.set_size_request(-1, 260)
        self.etf_mc_area.connect("draw", self._on_draw_etf_mc)
        box.pack_start(self.etf_mc_area, False, False, 0)
        self.etf_mc_label = Gtk.Label(xalign=0)
        self.etf_mc_label.set_line_wrap(True)
        box.pack_start(self.etf_mc_label, False, False, 0)
        self._etf_mc_view = None

        self.etf_real_check = Gtk.CheckButton(label=tr('Werte in heutiger Kaufkraft anzeigen'))
        self.etf_real_check.set_tooltip_text(tr('Zinst „Wert“ und „Gewinn“ mit der oben eingestellten Inflation auf heute ab. „Eingezahlt“ bleibt nominal.'))
        self.etf_real_check.connect("toggled", lambda w: self._fill_etf_result_table())
        box.pack_start(self.etf_real_check, False, False, 0)
        self._etf_last_results = []

        self.etf_result_store = Gtk.ListStore(int, str, str, str, str)
        # jahr, sparrate, eingezahlt, wert, gewinn
        self.etf_result_view = Gtk.TreeView(model=self.etf_result_store)
        self.etf_result_view.set_size_request(-1, 220)
        box.pack_start(self.etf_result_view, False, False, 0)
        self._etf_result_columns = {}
        for title, col_id in [(tr('Jahr'), 0), ("Sparrate", 1), ("Eingezahlt", 2),
                               ("Wert", 3), (tr('Gewinn'), 4)]:
            renderer = Gtk.CellRendererText()
            renderer.set_property("xalign", 1.0 if col_id > 0 else 0.0)
            column = Gtk.TreeViewColumn(tr(title), renderer, text=col_id)
            self.etf_result_view.append_column(column)
            self._etf_result_columns[col_id] = column

        plan_manage_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        box.pack_start(plan_manage_box, False, False, 0)

        plan_manage_box.pack_start(Gtk.Label(label=tr('Gespeicherter Plan:')), False, False, 0)
        self.etf_saved_plans_combo = Gtk.ComboBoxText()
        plan_manage_box.pack_start(self.etf_saved_plans_combo, True, True, 0)

        del_btn = Gtk.Button(label=tr('Löschen'))
        del_btn.connect("clicked", self._on_delete_etf_plan)
        plan_manage_box.pack_start(del_btn, False, False, 0)

        box.pack_start(Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL), False, False, 4)

        compare_label = Gtk.Label(
            xalign=0,
            label=tr('Vergleich gespeicherter Sparpläne (Wertentwicklung, vor Steuern):'),
        )
        box.pack_start(compare_label, False, False, 0)

        self.etf_compare_area = Gtk.DrawingArea()
        self.etf_compare_area.set_size_request(-1, 260)
        self.etf_compare_area.connect("draw", self._on_draw_etf_comparison)
        box.pack_start(self.etf_compare_area, False, False, 0)

        box.pack_start(Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL), False, False, 4)
        cmp_title = Gtk.Label(xalign=0)
        cmp_title.set_markup(tr('<b>Pläne vergleichen</b> – gespeicherte Pläne nebeneinander (Steuer wie oben eingestellt)'))
        box.pack_start(cmp_title, False, False, 0)
        self.etf_cmp_checks_box = Gtk.FlowBox()
        self.etf_cmp_checks_box.set_selection_mode(Gtk.SelectionMode.NONE)
        self.etf_cmp_checks_box.set_max_children_per_line(3)
        box.pack_start(self.etf_cmp_checks_box, False, False, 0)
        self._etf_cmp_selected = set()
        self._etf_cmp_checks = {}
        cmp_opts = Gtk.Box(spacing=8)
        box.pack_start(cmp_opts, False, False, 0)
        self.etf_cmp_real_check = Gtk.CheckButton(label=tr('in heutiger Kaufkraft'))
        self.etf_cmp_real_check.connect("toggled", lambda w: self._refresh_etf_plan_compare())
        cmp_opts.pack_start(self.etf_cmp_real_check, False, False, 0)
        cmp_opts.pack_start(_help_button(
            tr('Wählt mindestens zwei gespeicherte Pläne aus. Mit „in heutiger Kaufkraft“ werden Verlauf und Endwerte mit der Inflation aus dem Szenario-Feld oben auf heute abgezinst. Teilfreistellung, Steuersätze und Sparerpauschbetrag stammen aus den Steuer-Einstellungen oben (einfache Besteuerung am Ende, ohne Vorabpauschale). Das sind Rechenbeispiele, keine Prognose und keine Anlageempfehlung.')),
            False, False, 0)
        # Name, Laufzeit, Rate, Rendite, eingezahlt, Endwert, nach Steuern, nach Steuern (heute)
        self.etf_cmp_store = Gtk.ListStore(str, str, str, str, str, str, str, str)
        self.etf_cmp_view = Gtk.TreeView(model=self.etf_cmp_store)
        self._etf_cmp_columns = []
        for i, title in enumerate((tr('Plan'), tr('Laufzeit'), tr('Rate'), tr('Rendite p.a.'),
                                   tr('Eingezahlt'), tr('Endwert vor Steuern'),
                                   tr('Endwert nach Steuern'), tr('nach Steuern, heutige Kaufkraft'))):
            renderer = Gtk.CellRendererText()
            renderer.set_property("xalign", 1.0 if i else 0.0)
            column = Gtk.TreeViewColumn(title, renderer, text=i)
            column.set_expand(i == 0)
            self.etf_cmp_view.append_column(column)
            self._etf_cmp_columns.append(column)
        box.pack_start(self.etf_cmp_view, False, False, 0)
        self.etf_cmp_area = Gtk.DrawingArea()
        self.etf_cmp_area.set_size_request(-1, 260)
        self.etf_cmp_area.connect("draw", self._on_draw_etf_cmp)
        box.pack_start(self.etf_cmp_area, False, False, 0)
        self.etf_cmp_label = Gtk.Label(xalign=0)
        self.etf_cmp_label.set_line_wrap(True)
        box.pack_start(self.etf_cmp_label, False, False, 0)
        self._etf_cmp_view = ([], [], "")

        self._refresh_etf_plan_selector()
        self._refresh_etf_comparison()
        self._refresh_etf_plan_compare()

        for spin in (self.etf_amount_spin, self.etf_return_spin, self.etf_years_spin,
                     self.etf_increase_spin, self.etf_cap_spin, self.etf_basiszins_spin,
                     self.etf_teilfreistellung_spin, self.etf_kest_spin, self.etf_soli_spin,
                     self.etf_pauschbetrag_spin, self.etf_spread_spin, self.etf_inflation_spin,
                     self.etf_vol_spin):
            spin.connect("value-changed", self._refresh_etf_scenarios)
        self.etf_inflation_spin.connect("value-changed", lambda w: self._fill_etf_result_table())
        for spin in (self.etf_teilfreistellung_spin, self.etf_kest_spin, self.etf_soli_spin,
                     self.etf_pauschbetrag_spin, self.etf_inflation_spin):
            spin.connect("value-changed", lambda w: self._refresh_etf_plan_compare())
        self.etf_vorab_check.connect("toggled", self._refresh_etf_scenarios)
        self._refresh_etf_scenarios()
        return outer

    def _refresh_etf_scenarios(self, *_args):
        if not hasattr(self, "etf_scenario_store"):
            return
        cap = self.etf_cap_spin.get_value()
        scenarios = FinanceStore.etf_scenarios(
            self.etf_amount_spin.get_value(), self.etf_return_spin.get_value(),
            int(self.etf_years_spin.get_value()),
            annual_increase_percent=self.etf_increase_spin.get_value(),
            max_monthly_amount=cap if cap > 0 else None,
            spread_percent=self.etf_spread_spin.get_value(),
            inflation_percent=self.etf_inflation_spin.get_value(),
            use_vorabpauschale=self.etf_vorab_check.get_active(),
            basiszins_percent=self.etf_basiszins_spin.get_value(),
            teilfreistellung_percent=self.etf_teilfreistellung_spin.get_value(),
            kapitalertragsteuer_percent=self.etf_kest_spin.get_value(),
            soli_percent=self.etf_soli_spin.get_value(),
            sparerpauschbetrag=self.etf_pauschbetrag_spin.get_value(),
        )
        self.etf_scenario_store.clear()
        for sc in scenarios:
            self.etf_scenario_store.append([
                sc["label"], f"{sc['annual_return']:.2f} %", fmt_amount(sc["value"]),
                fmt_amount(sc["value_after_tax"]), fmt_amount(sc["real_value_after_tax"]),
            ])
        self._refresh_etf_monte_carlo(cap)

    def _refresh_etf_monte_carlo(self, cap):
        if not hasattr(self, "etf_mc_area"):
            return
        mc = FinanceStore.etf_monte_carlo(
            self.etf_amount_spin.get_value(), self.etf_return_spin.get_value(),
            self.etf_vol_spin.get_value(), int(self.etf_years_spin.get_value()),
            annual_increase_percent=self.etf_increase_spin.get_value(),
            max_monthly_amount=cap if cap > 0 else None,
            inflation_percent=self.etf_inflation_spin.get_value(),
            teilfreistellung_percent=self.etf_teilfreistellung_spin.get_value(),
            kapitalertragsteuer_percent=self.etf_kest_spin.get_value(),
            soli_percent=self.etf_soli_spin.get_value(),
            sparerpauschbetrag=self.etf_pauschbetrag_spin.get_value())
        blue = (0.2, 0.47, 0.75)
        self._etf_mc_view = (
            [tr('J{0}').format(y) for y in mc["years"]],
            [{"name": tr('Median'), "color": blue, "values": mc["p50"]},
             {"name": tr('Eingezahlt'), "color": (0.47, 0.53, 0.59), "values": mc["invested"],
              "dashed": True}],
            {"name": tr('mittlere 80 % der Verläufe'), "color": blue,
             "low": mc["p10"], "high": mc["p90"]})
        f = mc["final"]
        self.etf_mc_label.set_text(tr('Nach {0} Jahren (vor Steuern): Median {1}; in 10 % der Verläufe weniger als {2}, in 10 % mehr als {3}.\nNach Steuern in heutiger Kaufkraft: Median {4} (unten {5}, oben {6}). In {7:.0f} % der Verläufe liegt der Endwert unter den Einzahlungen.').format(
            mc["years"][-1], fmt_amount(f["p50"]["value"]), fmt_amount(f["p10"]["value"]),
            fmt_amount(f["p90"]["value"]), fmt_amount(f["p50"]["real_value_after_tax"]),
            fmt_amount(f["p10"]["real_value_after_tax"]), fmt_amount(f["p90"]["real_value_after_tax"]),
            mc["loss_probability"] * 100))
        self.etf_mc_area.queue_draw()

    def _on_draw_etf_mc(self, widget, cr):
        if not self._etf_mc_view:
            return False
        labels, series, band = self._etf_mc_view
        return _draw_band_chart(widget, cr, labels, series, band=band)

    def _on_vorab_toggled(self, widget):
        self.etf_basiszins_spin.set_sensitive(widget.get_active())
        self._update_tax_hint()

    def _update_tax_hint(self):
        if self.etf_vorab_check.get_active():
            text = (tr('Hinweis: Simuliert die jährliche Vorabpauschale (Basisertrag = Wert zu Jahresbeginn × Basiszins × 70 %, gedeckelt auf den tatsächlichen Wertzuwachs). Der Sparerpauschbetrag steht dabei JÄHRLICH neu zur Verfügung. Bereits versteuerte Beträge werden bei der Steuer am Laufzeitende angerechnet (keine Doppelbesteuerung). Kirchensteuer bleibt unberücksichtigt.'))
        else:
            text = (tr('Hinweis: Vereinfachte Rechnung ohne jährliche Vorabpauschale – Steuer wird pauschal auf den Gesamtgewinn am Laufzeitende angesetzt, mit dem Sparerpauschbetrag nur EINMALIG am Ende. Kirchensteuer bleibt unberücksichtigt. Standardwerte: 30 % Teilfreistellung für Aktienfonds-ETFs, 25 % Kapitalertragsteuer, 5,5 % Soli, 1.000 € Sparerpauschbetrag (Einzelveranlagung).'))
        self.etf_tax_hint.set_text(text)

    def _on_calculate_etf(self, widget):
        name = self.etf_name_entry.get_text().strip() or "ETF-Sparplan"
        monthly_amount = self.etf_amount_spin.get_value()
        annual_return = self.etf_return_spin.get_value()
        years = int(self.etf_years_spin.get_value())
        increase = self.etf_increase_spin.get_value()
        cap = self.etf_cap_spin.get_value()
        cap = cap if cap > 0 else None

        teilfreistellung = self.etf_teilfreistellung_spin.get_value()
        kest = self.etf_kest_spin.get_value()
        soli = self.etf_soli_spin.get_value()
        pauschbetrag = self.etf_pauschbetrag_spin.get_value()

        if self.etf_vorab_check.get_active():
            results, cumulative_pretaxed_gain = FinanceStore.project_etf_plan_with_vorabpauschale(
                monthly_amount, annual_return, years,
                annual_increase_percent=increase, max_monthly_amount=cap,
                basiszins_percent=self.etf_basiszins_spin.get_value(),
                teilfreistellung_percent=teilfreistellung,
                kapitalertragsteuer_percent=kest, soli_percent=soli,
                sparerpauschbetrag=pauschbetrag,
            )
            final = results[-1]
            tax = FinanceStore.apply_final_tax_with_vorabpauschale_credit(
                final["value"], final["invested"], cumulative_pretaxed_gain,
                teilfreistellung_percent=teilfreistellung,
                kapitalertragsteuer_percent=kest, soli_percent=soli,
                sparerpauschbetrag=pauschbetrag,
            )
            total_vorab_tax_paid = sum(r["tax_paid"] for r in results)
            vorab_note = (
                tr(' Während der Laufzeit wurden bereits <b>{0}</b> Steuern auf Vorabpauschalen gezahlt (im Endwert schon berücksichtigt); davon <b>{1}</b> Gewinn wurden bei der Steuer am Ende angerechnet.').format(fmt_amount(total_vorab_tax_paid), fmt_amount(cumulative_pretaxed_gain))
            )
        else:
            results = FinanceStore.project_etf_plan(
                monthly_amount, annual_return, years,
                annual_increase_percent=increase, max_monthly_amount=cap,
            )
            final = results[-1]
            tax = FinanceStore.apply_german_capital_gains_tax(
                final["value"], final["invested"],
                teilfreistellung_percent=teilfreistellung,
                kapitalertragsteuer_percent=kest, soli_percent=soli,
                sparerpauschbetrag=pauschbetrag,
            )
            vorab_note = ""

        self._etf_last_results = results
        self._fill_etf_result_table()

        value_after_tax = tax.get("value_after_tax")
        final_tax_amount = tax.get("final_tax", tax.get("tax"))
        self.etf_summary_label.set_markup(
            tr('Nach <b>{0} Jahren</b> bei <b>{1:.2f}% p.a.</b>: eingezahlt <b>{2}</b>, Endwert vor Abschluss-Steuer <b>{3}</b>, Gewinn <b>{4}</b>.\nSteuer bei (angenommenem) Verkauf: <b>{5}</b> → Endwert nach Steuern ca. <b>{6}</b>.{7}').format(years, annual_return, fmt_amount(final['invested']), fmt_amount(final['value']), fmt_amount(tax['gain']), fmt_amount(final_tax_amount), fmt_amount(value_after_tax), vorab_note)
        )

        self.current_etf_plan_id = self.store.add_etf_plan(
            name, monthly_amount, annual_return, datetime.date.today().isoformat(),
            years, annual_increase_percent=increase, max_monthly_amount=cap,
        )
        self._refresh_etf_plan_selector()
        self._refresh_etf_comparison()
        self._refresh_etf_plan_compare()

    def _fill_etf_result_table(self):
        real = self.etf_real_check.get_active()
        infl = self.etf_inflation_spin.get_value()
        self._etf_result_columns[3].set_title(tr('Wert (heutige Kaufkraft)') if real else tr('Wert'))
        self._etf_result_columns[4].set_title(tr('Gewinn (heutige Kaufkraft)') if real else tr('Gewinn'))
        self.etf_result_store.clear()
        for r in self._etf_last_results:
            value = FinanceStore.real_value(r["value"], r["year"], infl) if real else r["value"]
            gain = value - r["invested"] if real else r["gain"]
            self.etf_result_store.append([
                r["year"], fmt_amount(r["monthly_rate_amount"]),
                fmt_amount(r["invested"]), fmt_amount(value), fmt_amount(gain),
            ])

    def _refresh_etf_plan_selector(self):
        """Befüllt die Auswahlliste mit ALLEN gespeicherten Plänen (nicht nur
        dem zuletzt berechneten), damit jeder einzeln ausgewählt und gelöscht
        werden kann."""
        self.etf_saved_plans_combo.remove_all()
        plans = self.store.list_etf_plans()
        for plan in plans:
            label = tr('{0} ({1} Jahre, {2})').format(plan['name'], plan['duration_years'], plan['start_date'])
            self.etf_saved_plans_combo.append(str(plan["id"]), label)
        if plans:
            # Zuletzt berechneten/gespeicherten Plan vorauswählen, falls vorhanden
            active_id = str(self.current_etf_plan_id) if self.current_etf_plan_id else str(plans[-1]["id"])
            self.etf_saved_plans_combo.set_active_id(active_id)

    def _on_delete_etf_plan(self, widget):
        selected_id = self.etf_saved_plans_combo.get_active_id()
        if selected_id is None:
            return
        plan_id = int(selected_id)
        self.store.delete_etf_plan(plan_id)
        if self.current_etf_plan_id == plan_id:
            self.current_etf_plan_id = None
            self.etf_result_store.clear()
            self.etf_summary_label.set_text("")
        self._refresh_etf_plan_selector()
        self._refresh_etf_comparison()
        self._refresh_etf_plan_compare()

    def _refresh_etf_comparison(self):
        self._etf_comparison_data = []
        for i, plan in enumerate(self.store.list_etf_plans()):
            results = FinanceStore.project_etf_plan(
                plan["monthly_amount"], plan["annual_return_percent"], plan["duration_years"],
                annual_increase_percent=plan["annual_increase_percent"] or 0,
                max_monthly_amount=plan["max_monthly_amount"],
            )
            self._etf_comparison_data.append({
                "name": plan["name"],
                "color": color_for_index(i),
                "points": [(r["year"], r["value"]) for r in results],
            })
        if hasattr(self, "etf_compare_area"):
            self.etf_compare_area.queue_draw()

    def _refresh_etf_plan_compare(self, *_args):
        if not hasattr(self, "etf_cmp_store"):
            return
        plans = list(self.store.list_etf_plans())
        known = {p["id"] for p in plans}
        self._etf_cmp_selected &= known
        if not getattr(self, "_etf_cmp_built", None) == [p["id"] for p in plans]:
            for child in self.etf_cmp_checks_box.get_children():
                child.destroy()
            self._etf_cmp_checks = {}
            for plan in plans:
                check = Gtk.CheckButton(label=f"{plan['name']} ({plan['duration_years']} J.)")
                check.set_active(plan["id"] in self._etf_cmp_selected)
                check.connect("toggled", self._on_etf_cmp_toggled, plan["id"])
                self._etf_cmp_checks[plan["id"]] = check
                self.etf_cmp_checks_box.add(check)
            self._etf_cmp_built = [p["id"] for p in plans]
            self.etf_cmp_checks_box.show_all()
        real = self.etf_cmp_real_check.get_active()
        self._etf_cmp_columns[7].set_visible(real)
        self.etf_cmp_store.clear()
        chosen = [p["id"] for p in plans if p["id"] in self._etf_cmp_selected]
        if len(chosen) < 2:
            self._etf_cmp_view = ([], [], tr('Mindestens zwei gespeicherte Pläne ankreuzen, um sie zu vergleichen.'))
            self.etf_cmp_label.set_text("")
            self.etf_cmp_area.queue_draw()
            return
        infl = self.etf_inflation_spin.get_value()
        result = self.store.compare_etf_plans(
            chosen, inflation_percent=infl,
            teilfreistellung_percent=self.etf_teilfreistellung_spin.get_value(),
            kapitalertragsteuer_percent=self.etf_kest_spin.get_value(),
            soli_percent=self.etf_soli_spin.get_value(),
            sparerpauschbetrag=self.etf_pauschbetrag_spin.get_value())
        longest = max(r["years"] for r in result)
        series = []
        for i, r in enumerate(result):
            self.etf_cmp_store.append([
                r["name"], tr('{0} Jahre').format(r["years"]), fmt_amount(r["monthly"]),
                f"{r['annual_return']:.2f} %", fmt_amount(r["invested"]), fmt_amount(r["value"]),
                fmt_amount(r["value_after_tax"]), fmt_amount(r["real_value_after_tax"])])
            key = "real_value" if real else "value"
            values = [row[key] for row in r["series"]] + [None] * (longest - r["years"])
            series.append({"name": r["name"], "color": color_for_index(i), "values": values})
        self._etf_cmp_view = ([tr('J{0}').format(y) for y in range(1, longest + 1)], series, "")
        best = max(result, key=lambda r: r["real_value_after_tax"] if real else r["value_after_tax"])
        self.etf_cmp_label.set_text(
            tr('Rechenbeispiel, keine Empfehlung: Bei den angenommenen Renditen ergibt „{0}“ den höchsten Endwert nach Steuern – er hängt aber stark von Annahmen, Laufzeit und eingezahlter Summe ab.').format(best["name"])
            + (" " + tr('Werte in heutiger Kaufkraft bei {0} % Inflation.').format(f"{infl:g}") if real else ""))
        self.etf_cmp_area.queue_draw()

    def _on_etf_cmp_toggled(self, check, plan_id):
        if check.get_active():
            self._etf_cmp_selected.add(plan_id)
        else:
            self._etf_cmp_selected.discard(plan_id)
        self._refresh_etf_plan_compare()

    def _on_draw_etf_cmp(self, widget, cr):
        labels, series, empty = self._etf_cmp_view
        return _draw_band_chart(widget, cr, labels, series, empty_text=empty)

    # -- Freibetrag --

    def _refresh_freibetrag(self, *_args):
        if not hasattr(self, "freibetrag_label"):
            return
        year = int(self.freibetrag_year_spin.get_value())
        f = self.store.get_freibetrag(year)
        if not f["configured"] or not f["depots"]:
            self.freibetrag_label.set_text(tr('Für {0} ist noch kein Freistellungsauftrag eingetragen. Über „Freibetrag verwalten…“ kannst du Depots mit ihrem Auftrag und dem schon verbrauchten Betrag anlegen.').format(year))
            self.freibetrag_bar.set_fraction(0.0)
            self.freibetrag_bar.set_text("")
            self.freibetrag_bar.set_show_text(False)
            return
        lines = [tr('{0}: Freistellungsaufträge {1} · verbraucht {2} · noch frei {3}').format(
            year, fmt_amount(f["total_allowance"]), fmt_amount(f["total_used"]), fmt_amount(f["remaining"]))]
        for d in f["depots"]:
            lines.append(f"• {d['name']}: {fmt_amount(min(d['used'], d['allowance']))} / {fmt_amount(d['allowance'])}")
        lines.append(tr('Der verbrauchte Betrag stammt aus der Steuerbescheinigung deiner Bank und wird von Hand gepflegt.'))
        self.freibetrag_label.set_text("\n".join(lines))
        frac = f["total_used"] / f["total_allowance"] if f["total_allowance"] else 0.0
        self.freibetrag_bar.set_fraction(max(0.0, min(1.0, frac)))
        self.freibetrag_bar.set_show_text(True)
        self.freibetrag_bar.set_text(f"{frac * 100:.0f} %")

    def _on_manage_freibetrag(self, widget):
        dialog = FreibetragDialog(self, self.store, int(self.freibetrag_year_spin.get_value()))
        if dialog.run() == Gtk.ResponseType.OK:
            dialog.save()
        dialog.destroy()
        self._refresh_freibetrag()

    def _on_apply_freibetrag(self, widget):
        f = self.store.get_freibetrag(int(self.freibetrag_year_spin.get_value()))
        if not f["configured"] or not f["depots"]:
            _run_message_dialog(self, Gtk.MessageType.INFO, Gtk.ButtonsType.OK,
                                tr('Bitte zuerst über „Freibetrag verwalten…“ einen Freistellungsauftrag eintragen.'))
            return
        self.etf_pauschbetrag_spin.set_value(max(0.0, min(5000.0, f["remaining"])))

    def _on_draw_etf_comparison(self, widget, cr):
        width = widget.get_allocated_width()
        height = widget.get_allocated_height()
        data = getattr(self, "_etf_comparison_data", [])
        fg = _widget_fg_color(widget)

        cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
        cr.set_font_size(11)

        if not data:
            cr.set_source_rgba(*fg, 0.7)
            cr.move_to(20, height / 2)
            cr.show_text(tr('Noch keine gespeicherten Sparpläne zum Vergleichen.'))
            return False

        margin_left, margin_right = 70, 140
        margin_top, margin_bottom = 16, 30
        plot_w = max(10, width - margin_left - margin_right)
        plot_h = max(10, height - margin_top - margin_bottom)

        max_year = max(p[0] for plan in data for p in plan["points"])
        max_value = max(p[1] for plan in data for p in plan["points"]) or 1

        # Achsen
        cr.set_source_rgba(*fg, 0.4)
        cr.set_line_width(1)
        cr.move_to(margin_left, margin_top)
        cr.line_to(margin_left, height - margin_bottom)
        cr.line_to(width - margin_right, height - margin_bottom)
        cr.stroke()

        cr.set_source_rgba(*fg, 0.75)
        for fraction in (0, 0.5, 1.0):
            y = height - margin_bottom - fraction * plot_h
            cr.move_to(4, y + 4)
            cr.show_text(fmt_amount(max_value * fraction))
        for fraction in (0, 0.5, 1.0):
            x = margin_left + fraction * plot_w
            year = max(1, round(max_year * fraction))
            cr.move_to(x - 6, height - margin_bottom + 16)
            cr.show_text(tr('J{0}').format(year))

        legend_y = margin_top
        for plan in data:
            points = plan["points"]
            cr.set_source_rgb(*plan["color"])
            cr.set_line_width(2)
            for i, (year, value) in enumerate(points):
                x = margin_left + (year / max_year) * plot_w if max_year else margin_left
                y = height - margin_bottom - (value / max_value) * plot_h if max_value else \
                    height - margin_bottom
                if i == 0:
                    cr.move_to(x, y)
                else:
                    cr.line_to(x, y)
            cr.stroke()

            legend_x = width - margin_right + 14
            cr.set_source_rgb(*plan["color"])
            cr.rectangle(legend_x, legend_y, 14, 4)
            cr.fill()
            cr.set_source_rgba(*fg, 0.9)
            final_value = points[-1][1] if points else 0
            cr.move_to(legend_x + 20, legend_y + 8)
            cr.show_text(f"{plan['name']}")
            cr.move_to(legend_x + 20, legend_y + 20)
            cr.show_text(fmt_amount(final_value))
            legend_y += 40

        return False

    # =====================================================================
    # Tab 6: Auswertungen (Kreisdiagramm, Trend, Sankey-Geldfluss)
    # =====================================================================

    def _build_stats_tab(self):
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        root.set_border_width(10)

        switcher_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        root.pack_start(switcher_box, False, False, 0)
        switcher_box.pack_start(Gtk.Label(label=tr('Ansicht:')), False, False, 0)

        self.stats_view_combo = Gtk.ComboBoxText()
        self.stats_view_combo.append("kategorien", tr('Ausgaben nach Kategorie (Kreisdiagramm)'))
        self.stats_view_combo.append("trend", tr('Einnahmen/Ausgaben-Trend'))
        self.stats_view_combo.append("vermoegen", tr('Vermögensverlauf'))
        self.stats_view_combo.append("fluss", tr('Geldfluss (Sankey-Diagramm)'))
        self.stats_view_combo.append("vergleich", tr('Kategorien vergleichen'))
        self.stats_view_combo.append("jahresvergleich", tr('Jahresübersicht (mit Vorjahr)'))
        self.stats_view_combo.append("budgetjahr", tr('Budgets im Jahr'))
        self.stats_view_combo.append("tags", tr('Tags'))
        self.stats_view_combo.append("jahresabschluss", tr('Jahresabschluss'))
        self.stats_view_combo.set_active_id("kategorien")
        self.stats_view_combo.connect("changed", self._on_stats_view_changed)
        switcher_box.pack_start(self.stats_view_combo, False, False, 0)

        self.stats_stack = Gtk.Stack()
        self.stats_stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        root.pack_start(self.stats_stack, True, True, 0)

        self.stats_stack.add_named(self._build_pie_section(), "kategorien")
        self.stats_stack.add_named(self._build_trend_section(), "trend")
        self.stats_stack.add_named(self._build_wealth_section(), "vermoegen")
        self.stats_stack.add_named(self._build_sankey_section(), "fluss")
        self.stats_stack.add_named(self._build_compare_section(), "vergleich")
        self.stats_stack.add_named(self._build_year_compare_section(), "jahresvergleich")
        self.stats_stack.add_named(self._build_budget_year_section(), "budgetjahr")
        self.stats_stack.add_named(self._build_tags_section(), "tags")
        self.stats_stack.add_named(self._build_year_summary_section(), "jahresabschluss")

        self._refresh_stats()
        return root

    def _on_stats_view_changed(self, combo):
        self.stats_stack.set_visible_child_name(combo.get_active_id())

    def _build_pie_section(self):
        pie_section = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)

        pie_nav = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        pie_section.pack_start(pie_nav, False, False, 0)
        pie_nav.pack_start(Gtk.Label(label=tr('Ausgaben nach Kategorie –')), False, False, 0)

        prev_btn = _nav_button("◀", lambda w: self._shift_stats_month(-1))
        pie_nav.pack_start(prev_btn, False, False, 0)

        self.stats_month_label = Gtk.Label(label="")
        pie_nav.pack_start(self.stats_month_label, False, False, 0)

        next_btn = _nav_button("▶", lambda w: self._shift_stats_month(1))
        pie_nav.pack_start(next_btn, False, False, 0)

        self.pie_area = Gtk.DrawingArea()
        self.pie_area.set_size_request(-1, 380)
        self.pie_area.connect("draw", self._on_draw_pie)
        pie_section.pack_start(self.pie_area, True, True, 0)

        return pie_section

    def _build_trend_section(self):
        trend_section = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)

        trend_nav = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        trend_section.pack_start(trend_nav, False, False, 0)
        trend_nav.pack_start(Gtk.Label(label=tr('Trend – letzte')), False, False, 0)

        self.trend_months_spin = Gtk.SpinButton(
            adjustment=Gtk.Adjustment(value=6, lower=2, upper=24,
                                       step_increment=1, page_increment=3),
            numeric=True,
        )
        self.trend_months_spin.connect("value-changed", self._on_trend_months_changed)
        trend_nav.pack_start(self.trend_months_spin, False, False, 0)
        trend_nav.pack_start(Gtk.Label(label=tr('Monate (bezogen auf den gewählten Monat)')),
                              False, False, 0)
        self.trend_prev_check = Gtk.CheckButton(label=tr('Vorjahr zeigen'))
        self.trend_prev_check.set_tooltip_text(tr('Blendet als Strich in jedem Balken den Wert des gleichen Monats im Vorjahr ein.'))
        self.trend_prev_check.connect("toggled", lambda w: self._refresh_stats())
        trend_nav.pack_start(self.trend_prev_check, False, False, 6)

        legend_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        trend_nav.pack_end(legend_box, False, False, 0)
        income_swatch = Gtk.Label()
        income_swatch.set_markup(tr('<span foreground="#1e8c3d">■</span>'))
        legend_box.pack_start(income_swatch, False, False, 0)
        legend_box.pack_start(Gtk.Label(label=tr('Einnahmen')), False, False, 0)
        expense_swatch = Gtk.Label()
        expense_swatch.set_markup(tr('<span foreground="#bf3826">■</span>'))
        legend_box.pack_start(expense_swatch, False, False, 6)
        legend_box.pack_start(Gtk.Label(label=tr('Ausgaben')), False, False, 0)

        self.trend_area = Gtk.DrawingArea()
        self.trend_area.set_size_request(-1, 380)
        self.trend_area.connect("draw", self._on_draw_trend)
        trend_section.pack_start(self.trend_area, True, True, 0)

        return trend_section

    def _build_wealth_section(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        controls = Gtk.Box(spacing=8)
        box.pack_start(controls, False, False, 0)
        controls.pack_start(Gtk.Label(label=tr('Vermögensverlauf – Zeitraum:')), False, False, 0)
        self.wealth_months_combo = Gtk.ComboBoxText()
        for n in (6, 12, 24):
            self.wealth_months_combo.append(str(n), tr('{0} Monate').format(n))
        self.wealth_months_combo.set_active_id("12")
        controls.pack_start(self.wealth_months_combo, False, False, 0)
        self.wealth_forecast_check = Gtk.CheckButton(label=tr('Hochrechnung'))
        controls.pack_start(self.wealth_forecast_check, False, False, 0)
        controls.pack_start(_help_button(
            tr('Gesamtvermögen aller Konten (inkl. Notgroschen-Unterkonto) jeweils zum Monatsende, der letzte Punkt ist heute. Monate vor dem Stichtag des Startguthabens fehlen. Die gestrichelte Hochrechnung schreibt die schon eingetragenen künftigen Buchungen und den Durchschnitt deiner Alltagsbuchungen für 6 Monate fort – das ist eine Fortschreibung, keine Vorhersage.')),
            False, False, 0)
        self.wealth_area = Gtk.DrawingArea()
        self.wealth_area.set_size_request(-1, 340)
        self.wealth_area.connect("draw", self._on_draw_wealth)
        box.pack_start(self.wealth_area, True, True, 0)
        self.wealth_label = Gtk.Label(xalign=0)
        self.wealth_label.set_line_wrap(True)
        box.pack_start(self.wealth_label, False, False, 0)
        self._wealth_view = ([], [], "")
        self.wealth_months_combo.connect("changed", lambda w: self._refresh_wealth())
        self.wealth_forecast_check.connect("toggled", lambda w: self._refresh_wealth())
        return box

    def _refresh_wealth(self):
        if not hasattr(self, "wealth_area"):
            return
        months_n = int(self.wealth_months_combo.get_active_id() or 12)
        fc_n = 6 if self.wealth_forecast_check.get_active() else 0
        data = self.store.wealth_history(months_n, forecast_months=fc_n)
        if data is None or not data["points"]:
            self._wealth_view = ([], [], tr('Erst in der Finanzplanung einen Kontostand hinterlegen – dann erscheint hier der Vermögensverlauf.'))
            self.wealth_label.set_text("")
            self.wealth_area.queue_draw()
            return

        def short(month):
            return f"{month[5:7]}/{month[2:4]}"
        pts = data["points"]
        labels = [short(p["month"]) for p in pts]
        actual = [p["total"] for p in pts]
        series = [{"name": tr('Gesamtvermögen'), "color": (0.2, 0.47, 0.75), "values": list(actual)}]
        future = [f for f in data["forecast"] if f["month"] > pts[-1]["month"]]
        if future:
            labels += [short(f["month"]) for f in future]
            series[0]["values"] += [None] * len(future)
            series.append({"name": tr('Hochrechnung'), "color": (0.85, 0.55, 0.1), "dashed": True,
                           "values": [None] * (len(pts) - 1) + [actual[-1]] + [f["total"] for f in future]})
        self._wealth_view = (labels, series, "")
        change = data["change"]
        sign = "+" if change > 0 else ("−" if change < 0 else "")
        lines = [tr('Heute {0}. Veränderung seit {1}: {2}{3}.').format(
            fmt_amount(actual[-1]), short(pts[0]["month"]), sign, fmt_amount(abs(change)))]
        if future:
            lines.append(tr('Hochrechnung bis {0}: {1} (Fortschreibung, keine Vorhersage).').format(
                short(future[-1]["month"]), fmt_amount(future[-1]["total"])))
        self.wealth_label.set_text("\n".join(lines))
        self.wealth_area.queue_draw()

    def _on_draw_wealth(self, widget, cr):
        labels, series, empty = self._wealth_view
        return _draw_band_chart(widget, cr, labels, series, empty_text=empty)

    def _build_sankey_section(self):
        sankey_section = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)

        sankey_nav = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        sankey_section.pack_start(sankey_nav, False, False, 0)
        sankey_nav.pack_start(Gtk.Label(label=tr('Geldfluss –')), False, False, 0)

        prev_btn = _nav_button("◀", lambda w: self._shift_stats_month(-1))
        sankey_nav.pack_start(prev_btn, False, False, 0)

        self.sankey_month_label = Gtk.Label(label="")
        sankey_nav.pack_start(self.sankey_month_label, False, False, 0)

        next_btn = _nav_button("▶", lambda w: self._shift_stats_month(1))
        sankey_nav.pack_start(next_btn, False, False, 0)

        hint = Gtk.Label(xalign=0)

        hint.set_markup(
            tr('<b>Links</b> = Einnahmen nach Kategorie. <b>Rechts</b> = Ausgaben nach Kategorie sowie <span foreground="#4caf50"><b>Überschuss</b></span> / <span foreground="#e05245"><b>Fehlbetrag</b></span>, falls Einnahmen und Ausgaben nicht übereinstimmen.\nDie Bänder zeigen keine direkte 1:1-Zuordnung einzelner Euro, sondern die anteilige Verteilung über das monatliche Gesamtbudget.')
        )

        hint.set_line_wrap(True)

        sankey_section.pack_start(hint, False, False, 0)

        self.sankey_area = Gtk.DrawingArea()
        self.sankey_area.set_size_request(-1, 380)
        self.sankey_area.connect("draw", self._on_draw_sankey)
        sankey_section.pack_start(self.sankey_area, True, True, 0)

        return sankey_section

    def _build_compare_section(self):
        section = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)

        nav = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        section.pack_start(nav, False, False, 0)

        self.compare_mode_combo = Gtk.ComboBoxText()
        self.compare_mode_combo.append("monat", tr('Monat gegen Vormonat'))
        self.compare_mode_combo.append("jahr", tr('Jahresverlauf'))
        self.compare_mode_combo.set_active_id("monat")
        self.compare_mode_combo.connect("changed", lambda w: self._refresh_stats())
        nav.pack_start(self.compare_mode_combo, False, False, 0)

        nav.pack_start(_nav_button("◀", lambda w: self._shift_compare(-1)), False, False, 0)
        self.compare_label = Gtk.Label(label="")
        nav.pack_start(self.compare_label, False, False, 0)
        nav.pack_start(_nav_button("▶", lambda w: self._shift_compare(1)), False, False, 0)

        self.compare_category_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.compare_category_box.set_margin_start(16)
        nav.pack_start(self.compare_category_box, False, False, 0)
        self.compare_category_box.pack_start(Gtk.Label(label=tr('Kategorie:')), False, False, 0)
        self.compare_category_combo = Gtk.ComboBoxText()
        self.compare_category_combo.connect("changed", self._on_compare_category_changed)
        self.compare_category_box.pack_start(self.compare_category_combo, False, False, 0)
        # Kinder jetzt anzeigen und show_all() des Hauptfensters überspringen
        # lassen; die Box selbst wird nur im Jahresmodus eingeblendet.
        self.compare_category_box.show_all()
        self.compare_category_box.set_no_show_all(True)

        self.compare_area = Gtk.DrawingArea()
        self.compare_area.set_size_request(-1, 380)
        self.compare_area.connect("draw", self._on_draw_compare)
        section.pack_start(self.compare_area, True, True, 0)

        self.compare_summary = Gtk.Label(xalign=0)
        self.compare_summary.set_line_wrap(True)
        section.pack_start(self.compare_summary, False, False, 0)

        self._compare_rows = []
        self._compare_year_values = []
        self._compare_average = 0.0
        self._compare_future_from = 12
        self._updating_compare_combo = False
        return section

    def _on_compare_category_changed(self, combo):
        if not self._updating_compare_combo:
            self._refresh_stats()

    def _shift_compare(self, delta):
        step = 12 if self.compare_mode_combo.get_active_id() == "jahr" else 1
        self.stats_month = add_months(self.stats_month, delta * step)
        self._refresh_stats()

    def _refresh_compare(self, month_str):
        year_mode = self.compare_mode_combo.get_active_id() == "jahr"
        self.compare_category_box.set_visible(year_mode)

        if not year_mode:
            prev_month = add_months(self.stats_month, -1)
            prev_str = prev_month.strftime("%Y-%m")
            self.compare_label.set_text(
                tr('{0} gegen {1}').format(period_text(self.store, month_str), period_text(self.store, prev_str)))
            rows = self.store.category_comparison(month_str, prev_str)
            self._compare_rows = rows[:12]
            self._compare_labels = (period_text(self.store, month_str), period_text(self.store, prev_str))
            total_cur = sum(r["current"] for r in rows)
            total_prev = sum(r["previous"] for r in rows)
            diff = total_cur - total_prev
            if rows:
                pct = f" ({diff / total_prev * 100:+.0f} %)" if total_prev > 0 else ""
                self.compare_summary.set_text(
                    tr('Gesamtausgaben: {0} gegenüber {1} im Vormonat – Veränderung {2}{3}. Rot = mehr ausgegeben, grün = weniger.').format(fmt_amount(total_cur), fmt_amount(total_prev), fmt_amount(diff), pct))
            else:
                self.compare_summary.set_text("")
            self.compare_area.queue_draw()
            return

        year = self.stats_month.year
        self.compare_label.set_text(tr('Jahr {0}').format(year))
        previous_choice = self.compare_category_combo.get_active_id()
        self._updating_compare_combo = True
        self.compare_category_combo.remove_all()
        self.compare_category_combo.append("__alle__", tr('Alle Ausgaben'))
        for r in self.store.expense_categories_in_year(year):
            self.compare_category_combo.append(r["category_name"],
                                               f"{r['icon']} {r['category_name']}")
        if not self.compare_category_combo.set_active_id(previous_choice or "__alle__"):
            self.compare_category_combo.set_active_id("__alle__")
        self._updating_compare_combo = False

        chosen = self.compare_category_combo.get_active_id()
        category = None if chosen in (None, "__alle__") else chosen
        values = self.store.category_year_series(year, category)

        # Durchschnitt nur über bereits begonnene Monate; spätere Monate
        # enthalten nur geplante Buchungen und werden blasser gezeichnet.
        today = datetime.date.today()
        if year < today.year:
            months_counted = 12
        elif year == today.year:
            months_counted = today.month
        else:
            months_counted = 0
        elapsed_total = sum(values[:months_counted])
        average = elapsed_total / months_counted if months_counted and elapsed_total > 0 else 0.0
        total = sum(values)
        self._compare_year_values = values
        self._compare_average = average
        self._compare_future_from = months_counted
        if total > 0:
            peak = max(range(12), key=lambda i: values[i])
            self.compare_summary.set_text(
                tr('Summe {0} (inkl. geplanter Buchungen): {1} · Ø pro Monat bisher: {2} · teuerster Monat: {3} ({4}). Rote Balken liegen über 120 % des Durchschnitts.').format(year, fmt_amount(total), fmt_amount(average), months()[peak], fmt_amount(values[peak])))
        else:
            self.compare_summary.set_text("")
        self.compare_area.queue_draw()

    @staticmethod
    def _text_width(cr, text, size=12):
        layout = PangoCairo.create_layout(cr)
        font = Pango.FontDescription()
        font.set_family("Sans")
        font.set_size(size * Pango.SCALE)
        layout.set_font_description(font)
        layout.set_text(text, -1)
        return layout.get_pixel_size()[0]

    def _on_draw_compare(self, widget, cr):
        width = widget.get_allocated_width()
        height = widget.get_allocated_height()
        fg = _widget_fg_color(widget)
        if self.compare_mode_combo.get_active_id() == "jahr":
            self._draw_compare_year(cr, width, height, fg)
        else:
            self._draw_compare_month(cr, width, height, fg)
        return False

    def _draw_category_rows(self, cr, width, height, fg, rows, labels):
        """Horizontale Balkenpaare je Kategorie (Vergleichswert grau, aktuell blau)."""
        if not rows:
            self._draw_text(cr, tr('Keine Ausgaben in diesen beiden Zeiträumen.'), 20, height / 2 - 8,
                            (*fg, 0.7))
            return
        prev_color, cur_color = (0.47, 0.53, 0.59), (0.20, 0.47, 0.75)
        label_w, delta_w, top = 170, 190, 30
        plot_x = label_w + 8
        plot_w = max(40, width - plot_x - delta_w - 70)
        row_h = (height - top - 6) / len(rows)
        bar_h = min(18.0, row_h * 0.36)
        max_val = max([r["current"] for r in rows] + [r["previous"] for r in rows] + [1])

        x = label_w
        for color, text in ((prev_color, labels[1]),
                            (cur_color, labels[0])):
            cr.set_source_rgb(*color)
            cr.rectangle(x, 8, 12, 12)
            cr.fill()
            self._draw_text(cr, text, x + 18, 5, (*fg, 1.0))
            x += 18 + self._text_width(cr, text) + 24

        for i, r in enumerate(rows):
            y = top + i * row_h
            mid = y + row_h / 2
            name = f"{r['icon']} {r['name']}"
            if self._text_width(cr, name) > label_w - 6:
                while len(name) > 3 and self._text_width(cr, name + "…") > label_w - 6:
                    name = name[:-1]
                name += "…"
            self._draw_text(cr, name, label_w - 6 - self._text_width(cr, name), mid - 9,
                            (*fg, 1.0))
            for k, (value, color) in enumerate(((r["previous"], prev_color),
                                                (r["current"], cur_color))):
                by = mid - bar_h - 1 if k == 0 else mid + 1
                bw = value / max_val * plot_w
                cr.set_source_rgb(*color)
                cr.rectangle(plot_x, by, max(bw, 1 if value > 0 else 0), bar_h)
                cr.fill()
                self._draw_text(cr, fmt_amount(value), plot_x + bw + 6, by + bar_h / 2 - 8,
                                (*fg, 0.8), size=11)
            if r["diff"] > 0.005:
                color = (0.88, 0.32, 0.27)
            elif r["diff"] < -0.005:
                color = (0.30, 0.69, 0.31)
            else:
                color = fg
            text = format_delta(r)
            self._draw_text(cr, text, width - 6 - self._text_width(cr, text), mid - 9,
                            (*color, 1.0))

    def _draw_compare_month(self, cr, width, height, fg):
        self._draw_category_rows(cr, width, height, fg, self._compare_rows, self._compare_labels)

    def _draw_compare_year(self, cr, width, height, fg):
        values = self._compare_year_values
        if not values or max(values) <= 0:
            self._draw_text(cr, tr('Keine Ausgaben in diesem Jahr.'), 20, height / 2 - 8,
                            (*fg, 0.7))
            return
        average = self._compare_average
        margin_left, margin_right, margin_top, margin_bottom = 70, 20, 26, 30
        plot_w = max(10, width - margin_left - margin_right)
        plot_h = max(10, height - margin_top - margin_bottom)
        max_val = max(max(values), average) * 1.08

        cr.set_source_rgba(*fg, 0.4)
        cr.set_line_width(1)
        cr.move_to(margin_left, margin_top)
        cr.line_to(margin_left, height - margin_bottom)
        cr.line_to(width - margin_right, height - margin_bottom)
        cr.stroke()
        for fraction in (0, 0.5, 1.0):
            y = height - margin_bottom - fraction * plot_h
            self._draw_text(cr, fmt_amount(max_val * fraction), 4, y - 8, (*fg, 0.75), size=11)

        group_w = plot_w / 12
        bar_w = group_w * 0.62
        for i, value in enumerate(values):
            x0 = margin_left + i * group_w + (group_w - bar_w) / 2
            h = value / max_val * plot_h
            high = average > 0 and value > average * 1.2
            r, g, b = (0.78, 0.25, 0.20) if high else (0.20, 0.47, 0.75)
            alpha = 0.35 if i >= self._compare_future_from else 1.0
            cr.set_source_rgba(r, g, b, alpha)
            cr.rectangle(x0, height - margin_bottom - h, bar_w, h)
            cr.fill()
            label_w = self._text_width(cr, months_short()[i], 11)
            self._draw_text(cr, months_short()[i], x0 + bar_w / 2 - label_w / 2,
                            height - margin_bottom + 6, (*fg, 0.9), size=11)
            if value > 0:
                txt = f"{value:,.0f}".replace(",", ".")
                self._draw_text(cr, txt, x0 + bar_w / 2 - self._text_width(cr, txt, 9) / 2,
                                height - margin_bottom - h - 16, (*fg, 0.9), size=9)

        if average > 0:
            y = height - margin_bottom - average / max_val * plot_h
            cr.set_source_rgb(0.90, 0.62, 0.0)
            cr.set_line_width(2)
            cr.set_dash([6, 4])
            cr.move_to(margin_left, y)
            cr.line_to(width - margin_right, y)
            cr.stroke()
            cr.set_dash([])
            self._draw_text(cr, tr('Ø {0}').format(fmt_amount(average)), margin_left + 6, y - 18,
                            (0.90, 0.62, 0.0, 1.0), size=11)

    def _build_year_compare_section(self):
        section = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)

        nav = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        section.pack_start(nav, False, False, 0)

        self.yearcmp_mode_combo = Gtk.ComboBoxText()
        self.yearcmp_mode_combo.append("monate", tr('Monate'))
        self.yearcmp_mode_combo.append("kategorien", tr('Nach Kategorie'))
        self.yearcmp_mode_combo.set_active_id("monate")
        self.yearcmp_mode_combo.connect("changed", lambda w: self._refresh_stats())
        nav.pack_start(self.yearcmp_mode_combo, False, False, 0)

        self.yearcmp_metric_combo = Gtk.ComboBoxText()
        self.yearcmp_metric_combo.append("expense", tr('Ausgaben'))
        self.yearcmp_metric_combo.append("income", tr('Einnahmen'))
        self.yearcmp_metric_combo.set_active_id("expense")
        self.yearcmp_metric_combo.connect("changed", lambda w: self._refresh_stats())
        nav.pack_start(self.yearcmp_metric_combo, False, False, 0)

        nav.pack_start(_nav_button("◀", lambda w: self._shift_yearcmp(-1)), False, False, 0)
        self.yearcmp_label = Gtk.Label(label="")
        nav.pack_start(self.yearcmp_label, False, False, 0)
        nav.pack_start(_nav_button("▶", lambda w: self._shift_yearcmp(1)), False, False, 0)

        self.yearcmp_area = Gtk.DrawingArea()
        self.yearcmp_area.set_size_request(-1, 380)
        self.yearcmp_area.connect("draw", self._on_draw_yearcmp)
        section.pack_start(self.yearcmp_area, True, True, 0)

        self.yearcmp_summary = Gtk.Label(xalign=0)
        self.yearcmp_summary.set_line_wrap(True)
        section.pack_start(self.yearcmp_summary, False, False, 0)

        self._yearcmp_months = []
        self._yearcmp_rows = []
        self._yearcmp_labels = ("", "")
        self._yearcmp_future_from = 12
        return section

    def _year_nav(self, section, label_attr):
        nav = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        section.pack_start(nav, False, False, 0)
        nav.pack_start(_nav_button("◀", lambda w: self._shift_yearcmp(-1)), False, False, 0)
        label = Gtk.Label(label="")
        setattr(self, label_attr, label)
        nav.pack_start(label, False, False, 0)
        nav.pack_start(_nav_button("▶", lambda w: self._shift_yearcmp(1)), False, False, 0)
        return nav

    @staticmethod
    def _grid_cell(text, css=None, xalign=0.5, bold=False, italic=False, color=None):
        label = Gtk.Label(xalign=xalign)
        markup = GLib.markup_escape_text(text)
        if bold:
            markup = f"<b>{markup}</b>"
        if italic:
            markup = f"<i>{markup}</i>"
        if color:
            markup = f'<span foreground="{color}">{markup}</span>'
        label.set_markup(markup)
        label.set_margin_start(5)
        label.set_margin_end(5)
        label.set_margin_top(4)
        label.set_margin_bottom(4)
        return label

    def _build_year_summary_section(self):
        section = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self._year_nav(section, "yearsummary_label")
        self.yearsummary_head = Gtk.Label(xalign=0)
        section.pack_start(self.yearsummary_head, False, False, 0)
        self.yearsummary_body = theme.make_label("", "kpi-sub", wrap=True)
        section.pack_start(self.yearsummary_body, False, False, 0)
        return section

    def _refresh_year_summary_view(self):
        if not hasattr(self, "yearsummary_body"):
            return
        year = self.stats_month.year
        self.yearsummary_label.set_text(tr('Jahresabschluss {0}').format(year))
        ys = self.store.year_summary(year)
        t = theme.current()
        if not ys["count"]:
            self.yearsummary_head.set_text("")
            self.yearsummary_body.set_text(tr('Für {0} gibt es keine Buchungen.').format(year))
            return
        self.yearsummary_head.set_markup(
            f'<span foreground="{t["positive"] if ys["saved"] >= 0 else t["negative"]}" size="x-large"><b>'
            f'{GLib.markup_escape_text(tr("Gespart {0}").format(fmt_amount(ys["saved"])))}</b></span>')
        self.yearsummary_body.set_text("\n\n".join(year_summary_lines(ys, tr, fmt_amount, months())))

    def _build_budget_year_section(self):
        section = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self._year_nav(section, "budgetyear_label")
        scroller = Gtk.ScrolledWindow()
        scroller.set_shadow_type(Gtk.ShadowType.IN)
        self.budgetyear_holder = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        scroller.add(self.budgetyear_holder)
        section.pack_start(scroller, True, True, 0)
        self.budgetyear_summary = Gtk.Label(xalign=0)
        self.budgetyear_summary.set_line_wrap(True)
        self.budgetyear_summary.set_max_width_chars(10)
        section.pack_start(self.budgetyear_summary, False, False, 0)
        return section

    def _refresh_budget_year(self):
        if not hasattr(self, "budgetyear_holder"):
            return
        year = self.stats_month.year
        self.budgetyear_label.set_text(str(year))
        data = self.store.budget_year_summary(year)
        tk = theme.current()
        for child in self.budgetyear_holder.get_children():
            child.destroy()
        rows = data["rows"]
        if not rows:
            self.budgetyear_summary.set_text(tr('Für dieses Jahr gibt es noch keine Budgets. Lege sie im Tab „Budgets“ an.'))
            return
        grid = Gtk.Grid()
        headers = ([tr('Kategorie')] + list(months_short())
                   + [tr('× drüber'), tr('× drunter'), tr('Summe drüber'), tr('Summe drunter'), tr('Saldo')])
        for c, text in enumerate(headers):
            grid.attach(self._grid_cell(text, bold=True, color=tk["muted"],
                                        xalign=0.0 if c == 0 else 0.5), c, 0, 1, 1)

        def signed(value):
            return f"{'+' if value > 0.005 else ('−' if value < -0.005 else '±')}{abs(value):,.0f}".replace(",", ".")

        def net_color(v):
            return tk["negative"] if v > 0.005 else tk["positive"]

        for i, row in enumerate(rows, start=1):
            grid.attach(self._grid_cell(f"{row['icon']} {row['category_name']}", xalign=0.0), 0, i, 1, 1)
            for m, cell in enumerate(row["cells"]):
                if cell is None:
                    grid.attach(self._grid_cell(""), 1 + m, i, 1, 1)
                    continue
                widget = self._grid_cell(signed(cell["diff"]), italic=not cell["complete"],
                                         color=net_color(cell["diff"]))
                tip = tr('Budget {0}, ausgegeben {1}').format(fmt_amount(cell["limit"]), fmt_amount(cell["spent"]))
                if not cell["complete"]:
                    tip += " – " + tr('Monat läuft noch, zählt noch nicht mit')
                widget.set_tooltip_text(tip)
                grid.attach(widget, 1 + m, i, 1, 1)
            grid.attach(self._grid_cell(str(row["months_over"]),
                                        color=tk["negative"] if row["months_over"] else None), 13, i, 1, 1)
            grid.attach(self._grid_cell(str(row["months_under"])), 14, i, 1, 1)
            grid.attach(self._grid_cell(fmt_amount(row["over_sum"]) if row["over_sum"] else "–", xalign=1.0), 15, i, 1, 1)
            grid.attach(self._grid_cell(fmt_amount(row["under_sum"]) if row["under_sum"] else "–", xalign=1.0), 16, i, 1, 1)
            grid.attach(self._grid_cell(("+" if row["net"] > 0.005 else "") + fmt_amount(row["net"]),
                                        xalign=1.0, bold=True, color=net_color(row["net"])), 17, i, 1, 1)
        t = data["totals"]
        last = len(rows) + 1
        grid.attach(self._grid_cell(tr('Gesamt'), bold=True, xalign=0.0), 0, last, 1, 1)
        grid.attach(self._grid_cell(str(t["months_over"]), bold=True), 13, last, 1, 1)
        grid.attach(self._grid_cell(str(t["months_under"]), bold=True), 14, last, 1, 1)
        grid.attach(self._grid_cell(fmt_amount(t["over_sum"]), bold=True, xalign=1.0), 15, last, 1, 1)
        grid.attach(self._grid_cell(fmt_amount(t["under_sum"]), bold=True, xalign=1.0), 16, last, 1, 1)
        grid.attach(self._grid_cell(("+" if t["net"] > 0.005 else "") + fmt_amount(t["net"]),
                                    bold=True, xalign=1.0, color=net_color(t["net"])), 17, last, 1, 1)
        self.budgetyear_holder.pack_start(grid, False, False, 0)
        self.budgetyear_holder.show_all()
        self.budgetyear_summary.set_text(
            tr('Pro Monat ist angegeben, wie viel Euro du über (+) oder unter (−) dem Budget lagst. Gezählt werden nur abgeschlossene Monate mit geltendem Budget; der laufende Monat ist kursiv und zählt noch nicht mit. „Saldo“ positiv = insgesamt mehr ausgegeben als budgetiert.'))

    def _build_tags_section(self):
        section = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        nav = self._year_nav(section, "tags_label")
        self.tags_all_check = Gtk.CheckButton(label=tr('Alle Jahre'))
        self.tags_all_check.connect("toggled", lambda w: self._refresh_stats())
        nav.pack_start(self.tags_all_check, False, False, 8)
        scroller = Gtk.ScrolledWindow()
        scroller.set_shadow_type(Gtk.ShadowType.IN)
        # Tag, Anzahl, Ausgaben, Einnahmen, Saldo, Saldo-Farbe
        self.tags_store = Gtk.ListStore(str, str, str, str, str, str)
        view = Gtk.TreeView(model=self.tags_store)
        for col, title in enumerate((tr('Tag'), tr('Buchungen'), tr('Ausgaben'), tr('Einnahmen'), tr('Saldo'))):
            renderer = Gtk.CellRendererText()
            if col:
                renderer.set_property("xalign", 1.0)
            if col == 4:
                column = Gtk.TreeViewColumn(title, renderer, text=col, foreground=5)
            else:
                column = Gtk.TreeViewColumn(title, renderer, text=col)
            if col == 0:
                column.set_expand(True)
            view.append_column(column)
        scroller.add(view)
        section.pack_start(scroller, True, True, 0)
        self.tags_hint = Gtk.Label(xalign=0)
        self.tags_hint.set_line_wrap(True)
        self.tags_hint.set_max_width_chars(10)
        section.pack_start(self.tags_hint, False, False, 0)
        return section

    def _refresh_tags(self):
        if not hasattr(self, "tags_store"):
            return
        all_years = self.tags_all_check.get_active()
        year = None if all_years else self.stats_month.year
        self.tags_label.set_text(tr('alle Jahre') if all_years else str(year))
        rows = self.store.tag_summary(year)
        tk = theme.current()
        self.tags_store.clear()
        for e in rows:
            saldo = e["income"] - e["expense"]
            self.tags_store.append([f"#{e['tag']}", str(e["count"]), fmt_amount(e["expense"]),
                                    fmt_amount(e["income"]), fmt_amount(saldo),
                                    tk["positive"] if saldo >= 0 else tk["negative"]])
        self.tags_hint.set_text("" if rows else tr('Noch keine Buchungen mit Tags. Beim Anlegen oder Bearbeiten einer Buchung kannst du Tags wie „Urlaub“ eintragen; unabhängig von den Kategorien siehst du hier, was sie insgesamt gekostet haben.'))

    def _shift_yearcmp(self, delta):
        self.stats_month = add_months(self.stats_month, 12 * delta)
        self._refresh_stats()

    @staticmethod
    def _year_delta_text(current, previous):
        diff = current - previous
        if previous <= 0:
            return "" if current <= 0 else tr(" (Vorjahr: –)")
        sign = "+" if diff > 0 else ("−" if diff < 0 else "±")
        return (tr(' (Vorjahr {0}, {1}{2} / {3}{4:.0f} %)').format(fmt_amount(previous), sign, fmt_amount(abs(diff)), sign, abs(diff / previous * 100)))

    def _refresh_year_compare(self):
        year = self.stats_month.year
        self.yearcmp_label.set_text(tr('{0} gegen {1}').format(year, year - 1))
        by_month = self.yearcmp_mode_combo.get_active_id() == "monate"
        self.yearcmp_metric_combo.set_visible(by_month)

        data = self.store.year_comparison(year)
        today = datetime.date.today()
        self._yearcmp_future_from = (12 if year < today.year
                                     else (today.month if year == today.year else 0))
        self._yearcmp_months = data["months"]
        self._yearcmp_rows = self.store.category_comparison(str(year), str(year - 1))[:12]
        self._yearcmp_labels = (str(year), str(year - 1))

        t = data["totals"]
        rate = t["saved"] / t["income"] * 100 if t["income"] > 0 else None
        prev_rate = t["prev_saved"] / t["prev_income"] * 100 if t["prev_income"] > 0 else None
        parts = [
            tr('Einnahmen {0}{1}').format(fmt_amount(t['income']), self._year_delta_text(t['income'], t['prev_income'])),
            tr('Ausgaben {0}{1}').format(fmt_amount(t['expense']), self._year_delta_text(t['expense'], t['prev_expense'])),
            tr('Gespart {0} (Vorjahr {1})').format(fmt_amount(t['saved']), fmt_amount(t['prev_saved'])),
        ]
        if rate is not None:
            rate_text = tr('Sparquote {0:.0f} %').format(rate)
            if prev_rate is not None:
                rate_text += tr(' (Vorjahr {0:.0f} %)').format(prev_rate)
            parts.append(rate_text)
        note = ""
        if year >= today.year:
            note = (tr(' Hinweis: Bei laufenden Jahren sind geplante, noch nicht erreichte Monate blass dargestellt und in den Summen enthalten.'))
        self.yearcmp_summary.set_text(" · ".join(parts) + "." + note)
        self.yearcmp_area.queue_draw()

    def _on_draw_yearcmp(self, widget, cr):
        width = widget.get_allocated_width()
        height = widget.get_allocated_height()
        fg = _widget_fg_color(widget)
        if self.yearcmp_mode_combo.get_active_id() == "kategorien":
            self._draw_category_rows(cr, width, height, fg, self._yearcmp_rows,
                                     self._yearcmp_labels)
        else:
            self._draw_year_months(cr, width, height, fg)
        return False

    def _draw_year_months(self, cr, width, height, fg):
        key = self.yearcmp_metric_combo.get_active_id() or "expense"
        prev_key = "prev_" + key
        months = self._yearcmp_months
        if not months or max([m[key] for m in months] + [m[prev_key] for m in months]) <= 0:
            self._draw_text(cr, tr('Keine Buchungen in diesen beiden Jahren.'), 20, height / 2 - 8,
                            (*fg, 0.7))
            return
        prev_color, cur_color = (0.47, 0.53, 0.59), (0.20, 0.47, 0.75)
        margin_left, margin_right, margin_top, margin_bottom = 70, 20, 34, 30
        plot_w = max(10, width - margin_left - margin_right)
        plot_h = max(10, height - margin_top - margin_bottom)
        max_val = max([m[key] for m in months] + [m[prev_key] for m in months]) * 1.05

        x = margin_left
        for color, text in ((prev_color, self._yearcmp_labels[1]),
                            (cur_color, self._yearcmp_labels[0])):
            cr.set_source_rgb(*color)
            cr.rectangle(x, 10, 12, 12)
            cr.fill()
            self._draw_text(cr, text, x + 18, 7, (*fg, 1.0))
            x += 18 + self._text_width(cr, text) + 24

        cr.set_source_rgba(*fg, 0.4)
        cr.set_line_width(1)
        cr.move_to(margin_left, margin_top)
        cr.line_to(margin_left, height - margin_bottom)
        cr.line_to(width - margin_right, height - margin_bottom)
        cr.stroke()
        for fraction in (0, 0.5, 1.0):
            y = height - margin_bottom - fraction * plot_h
            self._draw_text(cr, fmt_amount(max_val * fraction), 4, y - 8, (*fg, 0.75), size=11)

        group_w = plot_w / 12
        bar_w = group_w * 0.36
        for i, m in enumerate(months):
            x0 = margin_left + i * group_w + group_w * 0.12
            for k, (value, color) in enumerate(((m[prev_key], prev_color), (m[key], cur_color))):
                alpha = 0.35 if (k == 1 and i >= self._yearcmp_future_from) else 1.0
                h = value / max_val * plot_h
                cr.set_source_rgba(*color, alpha)
                cr.rectangle(x0 + k * (bar_w + 2), height - margin_bottom - h, bar_w, h)
                cr.fill()
            label = months_short()[i]
            self._draw_text(cr, label, x0 + bar_w - self._text_width(cr, label, 11) / 2 + 1,
                            height - margin_bottom + 6, (*fg, 0.9), size=11)

    def _shift_stats_month(self, delta):
        self.stats_month = add_months(self.stats_month, delta)
        self._refresh_stats()

    def _on_trend_months_changed(self, widget):
        self.trend_months = int(widget.get_value())
        self._refresh_stats()

    def _refresh_stats(self):
        month_str = self.stats_month.strftime("%Y-%m")
        self.stats_month_label.set_text(period_text(self.store, month_str))
        self.sankey_month_label.set_text(period_text(self.store, month_str))

        expense_rows = self.store.spending_by_category(month_str)
        self._pie_data = []
        for i, r in enumerate(expense_rows):
            self._pie_data.append((r["category_name"], r["icon"], r["total"], color_for_index(i)))
        self.pie_area.queue_draw()

        if self.trend_prev_check.get_active():
            self._trend_data = self.store.monthly_trend_prev_year(self.trend_months, end_month=month_str)
        else:
            self._trend_data = self.store.monthly_trend(self.trend_months, end_month=month_str)
        self.trend_area.queue_draw()
        self._refresh_wealth()

        income_rows = self.store.income_by_category(month_str)
        left_nodes = [(r["category_name"], r["icon"], r["total"], color_for_index(i))
                      for i, r in enumerate(income_rows)]
        right_nodes = [(r["category_name"], r["icon"], r["total"], color_for_index(i))
                       for i, r in enumerate(expense_rows)]
        total_income = sum(n[2] for n in left_nodes)
        total_expense = sum(n[2] for n in right_nodes)

        if total_income > total_expense + 0.005:
            right_nodes.append((tr('Übrig/Gespart'), "💰", total_income - total_expense,
                                 (0.12, 0.55, 0.24)))
        elif total_expense > total_income + 0.005:
            left_nodes.append((tr("Fehlbetrag"), "⚠️", total_expense - total_income,
                                (0.75, 0.22, 0.17)))

        self._sankey_data = {
            "left": left_nodes, "right": right_nodes,
            "total": max(total_income, total_expense),
        }
        self.sankey_area.queue_draw()
        self._refresh_compare(month_str)
        self._refresh_year_compare()
        self._refresh_budget_year()
        self._refresh_year_summary_view()
        self._refresh_tags()

    def _draw_text(self, cr, text, x, y, color, size=12, bold=False):
        """Zeichnet Text über Pango, damit Emoji-Fallback-Schriften funktionieren."""
        layout = PangoCairo.create_layout(cr)

        font = Pango.FontDescription()
        font.set_family("Sans")
        font.set_size(size * Pango.SCALE)

        if bold:
            font.set_weight(Pango.Weight.BOLD)
        else:
            font.set_weight(Pango.Weight.NORMAL)

        layout.set_font_description(font)
        layout.set_text(text, -1)

        cr.set_source_rgba(*color)
        cr.move_to(x, y)

        PangoCairo.show_layout(cr, layout)

        return layout


    def _on_draw_pie(self, widget, cr):
        width = widget.get_allocated_width()
        height = widget.get_allocated_height()
        data = getattr(self, "_pie_data", [])
        fg = _widget_fg_color(widget)

        cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
        cr.set_font_size(13)

        if not data:
            cr.set_source_rgba(*fg, 0.7)
            cr.move_to(20, height / 2)
            cr.show_text(tr('Keine Ausgaben in diesem Monat.'))
            return False

        total = sum(v for _, _, v, _ in data)
        cx, cy = width * 0.30, height / 2
        radius = max(10, min(cx, cy) - 20)

        start_angle = -math.pi / 2
        for label, icon, value, color in data:
            fraction = value / total if total else 0
            angle = fraction * 2 * math.pi
            cr.set_source_rgb(*color)
            cr.move_to(cx, cy)
            cr.arc(cx, cy, radius, start_angle, start_angle + angle)
            cr.close_path()
            cr.fill()
            start_angle += angle

        legend_x = width * 0.58
        legend_y = 16
        line_h = 22
        for i, (label, icon, value, color) in enumerate(data):
            y = legend_y + i * line_h
            if y > height - 10:
                cr.set_source_rgba(*fg, 0.7)
                cr.move_to(legend_x, y)
                cr.show_text("…")
                break
            cr.set_source_rgb(*color)
            cr.rectangle(legend_x, y, 14, 14)
            cr.fill()
            cr.set_source_rgba(*fg, 0.9)

            pct = (value / total * 100) if total else 0

            self._draw_text(
                cr,
                f"{icon} {label}: {fmt_amount(value)} ({pct:.0f}%)",
                legend_x + 20,
                y - 1,
                fg,
                size=13
            )


        return False

    def _on_draw_trend(self, widget, cr):
        width = widget.get_allocated_width()
        height = widget.get_allocated_height()
        data = getattr(self, "_trend_data", [])
        fg = _widget_fg_color(widget)

        cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
        cr.set_font_size(11)

        if not data:
            cr.set_source_rgba(*fg, 0.7)
            cr.move_to(20, height / 2)
            cr.show_text(tr('Keine Daten.'))
            return False

        margin_left, margin_right = 70, 20
        margin_top, margin_bottom = 20, 34
        plot_w = max(10, width - margin_left - margin_right)
        plot_h = max(10, height - margin_top - margin_bottom)

        show_prev = "prev_expense" in data[0]
        max_val = max([d["income"] for d in data] + [d["expense"] for d in data] + [1]
                      + ([d["prev_income"] for d in data] + [d["prev_expense"] for d in data] if show_prev else []))

        # Achsen
        cr.set_source_rgba(*fg, 0.4)
        cr.set_line_width(1)
        cr.move_to(margin_left, margin_top)
        cr.line_to(margin_left, height - margin_bottom)
        cr.line_to(width - margin_right, height - margin_bottom)
        cr.stroke()

        # Y-Achsen-Beschriftung (0, Mitte, Max)
        cr.set_source_rgba(*fg, 0.75)
        for fraction in (0, 0.5, 1.0):
            y = height - margin_bottom - fraction * plot_h
            value = max_val * fraction
            cr.move_to(4, y + 4)
            cr.show_text(fmt_amount(value))

        n = len(data)
        group_w = plot_w / n
        bar_w = group_w * 0.32

        for i, d in enumerate(data):
            x0 = margin_left + i * group_w + group_w * 0.12
            income_h = (d["income"] / max_val) * plot_h if max_val else 0
            expense_h = (d["expense"] / max_val) * plot_h if max_val else 0

            cr.set_source_rgb(0.12, 0.55, 0.24)
            cr.rectangle(x0, height - margin_bottom - income_h, bar_w, income_h)
            cr.fill()

            cr.set_source_rgb(0.75, 0.22, 0.17)
            cr.rectangle(x0 + bar_w + 3, height - margin_bottom - expense_h, bar_w, expense_h)
            cr.fill()

            if show_prev:  # Vorjahreswerte als Strich über/in dem Balken
                cr.set_source_rgba(*fg, 0.9)
                cr.set_line_width(2.5)
                for k, key in enumerate(("prev_income", "prev_expense")):
                    if d[key] > 0:
                        yy = height - margin_bottom - (d[key] / max_val) * plot_h
                        xx = x0 + k * (bar_w + 3)
                        cr.move_to(xx - 2, yy)
                        cr.line_to(xx + bar_w + 2, yy)
                        cr.stroke()
                cr.set_line_width(1)

            cr.set_source_rgba(*fg, 0.9)
            label = datetime.datetime.strptime(d["month"], "%Y-%m").strftime("%m/%y")
            text_extents = cr.text_extents(label)
            cr.move_to(x0 + bar_w - text_extents.width / 2, height - margin_bottom + 16)
            cr.show_text(label)

        if show_prev:
            cr.set_source_rgba(*fg, 0.9)
            cr.set_line_width(2.5)
            cr.move_to(width - margin_right - 110, 12)
            cr.line_to(width - margin_right - 94, 12)
            cr.stroke()
            cr.set_line_width(1)
            cr.move_to(width - margin_right - 88, 16)
            cr.show_text(tr('Vorjahr'))

        return False

    @staticmethod
    def _draw_flow_band(cr, x0, y0_top, y0_bottom, x1, y1_top, y1_bottom, color, alpha=0.55):
        """Zeichnet ein weiches, gebogenes 'Sankey'-Band zwischen zwei vertikalen
        Segmenten (x0/y0-Bereich -> x1/y1-Bereich)."""
        cx = (x0 + x1) / 2
        cr.move_to(x0, y0_top)
        cr.curve_to(cx, y0_top, cx, y1_top, x1, y1_top)
        cr.line_to(x1, y1_bottom)
        cr.curve_to(cx, y1_bottom, cx, y0_bottom, x0, y0_bottom)
        cr.close_path()
        cr.set_source_rgba(color[0], color[1], color[2], alpha)
        cr.fill()

    def _on_draw_sankey(self, widget, cr):
        width = widget.get_allocated_width()
        height = widget.get_allocated_height()
        data = getattr(self, "_sankey_data", None)
        fg = _widget_fg_color(widget)

        if not data or data["total"] <= 0:
            self._draw_text(
                cr,
                tr('Keine Buchungen in diesem Monat.'),
                20,
                height / 2 - 8,
                fg,
                size=12
            )
            return False

        left_nodes = data["left"]
        right_nodes = data["right"]
        total = data["total"]

        margin_top = 24
        margin_bottom = 24

        plot_h = max(
            10,
            height - margin_top - margin_bottom
        )

        scale = plot_h / total

        bar_w = 18
        x_left = 8
        x_mid = width / 2 - bar_w / 2
        x_right = width - 8 - bar_w
        gap = 2

        # ---------------------------------------------------------
        # Label-Positionen berechnen
        # ---------------------------------------------------------
        def label_positions(nodes):
            positions = []
            y = margin_top

            min_gap = 20

            for name, icon, value, color in nodes:
                raw_h = value * scale

                positions.append(
                    y + raw_h / 2
                )

                y += raw_h

            # Mindestabstand zwischen Labels
            for i in range(1, len(positions)):
                positions[i] = max(
                    positions[i],
                    positions[i - 1] + min_gap
                )

            # Nach unten absichern
            if positions:
                max_y = height - margin_bottom - 8

                if positions[-1] > max_y:
                    shift = positions[-1] - max_y
                    positions = [
                        p - shift
                        for p in positions
                    ]

            # Nach oben absichern
            if positions:
                min_y = margin_top + 8

                if positions[0] < min_y:
                    shift = min_y - positions[0]
                    positions = [
                        p + shift
                        for p in positions
                    ]

            return positions

        left_labels = label_positions(left_nodes)
        right_labels = label_positions(right_nodes)

        # =========================================================
        # LABEL-TEXTE VORAB BERECHNEN
        # =========================================================

        left_label_data = []
        right_label_data = []

        font = Pango.FontDescription()
        font.set_family("Sans")
        font.set_size(12 * Pango.SCALE)

        # Linke Labels
        for i, (name, icon, value, color) in enumerate(left_nodes):
            label = f"{icon} {name}: {fmt_amount(value)}"

            layout = PangoCairo.create_layout(cr)
            layout.set_font_description(font)
            layout.set_text(label, -1)

            _, logical_rect = layout.get_pixel_extents()

            left_label_data.append(
                (
                    label,
                    left_labels[i],
                    logical_rect.width,
                    logical_rect.height
                )
            )

        # Rechte Labels
        for i, (name, icon, value, color) in enumerate(right_nodes):
            label = f"{icon} {name}: {fmt_amount(value)}"

            layout = PangoCairo.create_layout(cr)
            layout.set_font_description(font)
            layout.set_text(label, -1)

            _, logical_rect = layout.get_pixel_extents()

            right_label_data.append(
                (
                    label,
                    right_labels[i],
                    logical_rect.width,
                    logical_rect.height
                )
            )

        # =========================================================
        # LINKE SEITE – FLÄCHEN
        # =========================================================

        y = margin_top

        for i, (name, icon, value, color) in enumerate(left_nodes):

            raw_h = value * scale
            h = max(1.0, raw_h - gap)

            node_center = y + raw_h / 2

            # Band
            self._draw_flow_band(
                cr,
                x_left + bar_w,
                y,
                y + h,
                x_mid,
                y,
                y + h,
                color
            )

            # Balken
            cr.set_source_rgb(*color)

            cr.rectangle(
                x_left,
                y,
                bar_w,
                h
            )

            cr.fill()

            # Verbindungslinie wird ebenfalls vor den
            # Beschriftungen gezeichnet.
            label_y = left_labels[i]

            if abs(label_y - node_center) > 8:

                cr.set_source_rgba(
                    fg[0],
                    fg[1],
                    fg[2],
                    0.35
                )

                cr.set_line_width(1)

                cr.move_to(
                    x_left + bar_w,
                    node_center
                )

                cr.line_to(
                    x_left + bar_w + 4,
                    label_y
                )

                cr.stroke()

            y += raw_h

        # =========================================================
        # MITTE
        # =========================================================

        cr.set_source_rgba(
            fg[0],
            fg[1],
            fg[2],
            0.25
        )

        cr.rectangle(
            x_mid,
            margin_top,
            bar_w,
            plot_h
        )

        cr.fill()

        # "Gesamt"
        layout = PangoCairo.create_layout(cr)

        layout.set_font_description(font)
        layout.set_text(tr('Gesamt'), -1)

        _, logical_rect = layout.get_pixel_extents()

        text_width = logical_rect.width
        text_height = logical_rect.height

        self._draw_text(
            cr,
            tr('Gesamt'),
            x_mid + bar_w / 2 - text_width / 2,
            margin_top - text_height - 4,
            fg,
            size=12
        )

        # =========================================================
        # RECHTE SEITE – FLÄCHEN
        # =========================================================

        y = margin_top

        for i, (name, icon, value, color) in enumerate(right_nodes):

            raw_h = value * scale
            h = max(1.0, raw_h - gap)

            node_center = y + raw_h / 2
            label_y = right_labels[i]

            # Band
            self._draw_flow_band(
                cr,
                x_mid + bar_w,
                y,
                y + h,
                x_right,
                y,
                y + h,
                color
            )

            # Balken
            cr.set_source_rgb(*color)

            cr.rectangle(
                x_right,
                y,
                bar_w,
                h
            )

            cr.fill()

            # Verbindungslinie
            if abs(label_y - node_center) > 8:

                cr.set_source_rgba(
                    fg[0],
                    fg[1],
                    fg[2],
                    0.35
                )

                cr.set_line_width(1)

                cr.move_to(
                    x_right,
                    node_center
                )

                cr.line_to(
                    x_right - 4,
                    label_y
                )

                cr.stroke()

            y += raw_h

        # =========================================================
        # BESCHRIFTUNGEN GANZ ZUM SCHLUSS ZEICHNEN
        #
        # Dadurch liegen die Texte garantiert über den
        # farbigen Sankey-Flächen.
        # =========================================================

        for label, label_y, text_width, text_height in left_label_data:

            self._draw_text(
                cr,
                label,
                x_left + bar_w + 6,
                label_y - 8,
                fg,
                size=12
            )

        for label, label_y, text_width, text_height in right_label_data:

            self._draw_text(
                cr,
                label,
                x_right - text_width - 6,
                label_y - 8,
                fg,
                size=12
            )

        return False



    # =====================================================================
    # Tab: Suche (alle Buchungen filtern)
    # =====================================================================

    def _build_search_tab(self):
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        root.set_border_width(10)

        row0 = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        root.pack_start(row0, False, False, 0)
        row0.pack_start(Gtk.Label(label=tr('Gespeicherte Suchen:')), False, False, 0)
        self.saved_search_combo = Gtk.ComboBoxText()
        self.saved_search_combo.set_size_request(180, -1)
        self.saved_search_combo.connect("changed", self._on_saved_search_selected)
        row0.pack_start(self.saved_search_combo, False, False, 0)
        save_search_btn = Gtk.Button(label=tr('Suche speichern…'))
        save_search_btn.connect("clicked", self._on_save_search)
        row0.pack_start(save_search_btn, False, False, 0)
        del_search_btn = Gtk.Button(label=tr('Löschen'))
        del_search_btn.connect("clicked", self._on_delete_saved_search)
        row0.pack_start(del_search_btn, False, False, 0)
        row0.pack_start(_help_button(
            tr('Speichert die aktuellen Filter (Text, Art, Kategorie, Zeitraum, Betrag) unter einem Namen, z. B. „Auto 2025“. Relative Zeiträume wie „Dieses Jahr“ werden beim Laden neu berechnet.')),
            False, False, 0)
        dup_btn = Gtk.Button(label=tr('Doppelte Buchungen suchen…'))
        dup_btn.connect("clicked", self._on_find_duplicates)
        row0.pack_end(dup_btn, False, False, 0)

        row1 = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        root.pack_start(row1, False, False, 0)
        self.search_text = Gtk.SearchEntry()
        self.search_text.set_placeholder_text(tr('Suchen in Beschreibung und Kategorie …'))
        self.search_text.connect("search-changed", self._run_search)
        row1.pack_start(self.search_text, True, True, 0)

        self.search_kind = Gtk.ComboBoxText()
        self.search_kind.append("", tr("Alle Arten"))
        self.search_kind.append("ausgabe", tr('Ausgaben'))
        self.search_kind.append("einnahme", tr('Einnahmen'))
        self.search_kind.set_active(0)
        self.search_kind.connect("changed", self._run_search)
        row1.pack_start(self.search_kind, False, False, 0)

        self.search_category = Gtk.ComboBoxText()
        self.search_category.connect("changed", self._run_search)
        row1.pack_start(self.search_category, False, False, 0)

        row2 = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        root.pack_start(row2, False, False, 0)
        row2.pack_start(Gtk.Label(label=tr('Zeitraum:')), False, False, 0)
        self.search_period = Gtk.ComboBoxText()
        for key, label in (("alle", tr("Alle")), ("monat", tr('Dieser Monat')),
                           ("3monate", tr('Letzte 3 Monate')), ("jahr", tr('Dieses Jahr')),
                           ("vorjahr", tr('Letztes Jahr')), ("eigen", tr("Eigener Zeitraum"))):
            self.search_period.append(key, label)
        self.search_period.set_active_id("alle")
        self.search_period.connect("changed", self._on_search_period_changed)
        row2.pack_start(self.search_period, False, False, 0)

        self.search_from = Gtk.Entry()
        self.search_to = Gtk.Entry()
        for entry in (self.search_from, self.search_to):
            entry.set_width_chars(11)
            entry.set_placeholder_text(tr('TT.MM.JJJJ'))
            entry.set_sensitive(False)
            entry.connect("changed", self._run_search)
        row2.pack_start(self.search_from, False, False, 0)
        row2.pack_start(Gtk.Label(label=tr('bis')), False, False, 0)
        row2.pack_start(self.search_to, False, False, 0)

        row2.pack_start(Gtk.Label(label=tr('   Betrag von')), False, False, 0)
        self.search_min = Gtk.SpinButton(
            adjustment=Gtk.Adjustment(value=0, lower=0, upper=1000000,
                                       step_increment=10, page_increment=100),
            digits=2, numeric=True)
        self.search_max = Gtk.SpinButton(
            adjustment=Gtk.Adjustment(value=0, lower=0, upper=1000000,
                                       step_increment=10, page_increment=100),
            digits=2, numeric=True)
        for spin in (self.search_min, self.search_max):
            spin.set_width_chars(8)
            spin.connect("value-changed", self._run_search)
        row2.pack_start(self.search_min, False, False, 0)
        row2.pack_start(Gtk.Label(label=tr('bis')), False, False, 0)
        row2.pack_start(self.search_max, False, False, 0)
        row2.pack_start(Gtk.Label(label=tr('€ (0 = egal)')), False, False, 0)

        self.search_future = Gtk.CheckButton(label=tr('auch geplante (zukünftige) Buchungen'))
        self.search_future.connect("toggled", self._run_search)
        root.pack_start(self.search_future, False, False, 0)

        # id, Datum, Kategorie, Art, Betrag, Betragsfarbe, Beschreibung
        self.search_store = Gtk.ListStore(int, str, str, str, str, str, str)
        self.search_view = Gtk.TreeView(model=self.search_store)
        for title, col in (("Datum", 1), (tr('Kategorie'), 2), ("Art", 3),
                           (tr('Betrag'), 4), ("Beschreibung", 6)):
            renderer = Gtk.CellRendererText()
            attrs = {"text": col}
            if title in ("Betrag", tr("Betrag")):
                renderer.set_property("xalign", 1.0)
                attrs["foreground"] = 5
            if title == "Beschreibung":
                renderer.set_property("ellipsize", Pango.EllipsizeMode.END)
            column = Gtk.TreeViewColumn(tr(title), renderer, **attrs)
            column.set_resizable(True)
            if title == "Beschreibung":
                column.set_expand(True)
            self.search_view.append_column(column)
        self.search_view.connect("row-activated", self._on_search_row_activated)
        scroller = Gtk.ScrolledWindow()
        scroller.set_shadow_type(Gtk.ShadowType.IN)
        scroller.add(self.search_view)
        root.pack_start(scroller, True, True, 0)

        self.search_summary = Gtk.Label(label="", xalign=0)
        root.pack_start(self.search_summary, False, False, 0)
        root.pack_start(Gtk.Label(
            label=tr('Doppelklick auf eine Zeile öffnet die Buchung zum Bearbeiten.'), xalign=0),
            False, False, 0)

        self._reload_search_categories()
        self._reload_saved_searches()
        self._run_search()
        return root

    # -- gespeicherte Suchen --

    def _reload_saved_searches(self, select=None):
        self._search_loading = True
        try:
            self.saved_search_combo.remove_all()
            self.saved_search_combo.append("", tr('– keine –'))
            for item in self.store.list_saved_searches():
                self.saved_search_combo.append(item["name"], item["name"])
            if not (select and self.saved_search_combo.set_active_id(select)):
                self.saved_search_combo.set_active(0)
        finally:
            self._search_loading = False

    def _current_search_filters(self):
        category_id = self.search_category.get_active_id()
        filters = {"text": self.search_text.get_text(), "kind": self.search_kind.get_active_id() or "",
                   "category_id": int(category_id) if category_id else None,
                   "period": self.search_period.get_active_id() or "alle",
                   "min_amount": self.search_min.get_value() or None,
                   "max_amount": self.search_max.get_value() or None,
                   "include_future": self.search_future.get_active()}
        if filters["period"] == "eigen":
            filters["date_from"] = self._parse_search_date(self.search_from.get_text())
            filters["date_to"] = self._parse_search_date(self.search_to.get_text())
        return filters

    def _apply_search_filters(self, f):
        self._search_loading = True
        try:
            self.search_text.set_text(f.get("text") or "")
            self.search_kind.set_active_id(f.get("kind") or "")
            cat = f.get("category_id")
            if not (cat is not None and self.search_category.set_active_id(str(cat))):
                self.search_category.set_active(0)
            self.search_min.set_value(f.get("min_amount") or 0)
            self.search_max.set_value(f.get("max_amount") or 0)
            self.search_future.set_active(bool(f.get("include_future")))
            period = f.get("period") or ("eigen" if f.get("date_from") or f.get("date_to") else "alle")
            self.search_period.set_active_id(period)
            if period == "eigen":
                for entry, key in ((self.search_from, "date_from"), (self.search_to, "date_to")):
                    entry.set_text(datetime.date.fromisoformat(f[key]).strftime("%d.%m.%Y") if f.get(key) else "")
        finally:
            self._search_loading = False
        self._run_search()

    def _on_saved_search_selected(self, combo):
        if getattr(self, "_search_loading", False):
            return
        name = combo.get_active_id()
        if not name:
            return
        for item in self.store.list_saved_searches():
            if item["name"] == name:
                self._apply_search_filters(item["filters"])
                break

    def _on_save_search(self, widget):
        dialog = Gtk.Dialog(title=tr('Suche speichern'), transient_for=self, flags=0)
        dialog.add_buttons(Gtk.STOCK_CANCEL, Gtk.ResponseType.CANCEL, Gtk.STOCK_SAVE, Gtk.ResponseType.OK)
        area = dialog.get_content_area()
        area.set_border_width(10)
        area.set_spacing(6)
        area.pack_start(Gtk.Label(label=tr('Name der Suche:'), xalign=0.0), False, False, 0)
        entry = Gtk.Entry()
        entry.set_activates_default(True)
        entry.set_text(self.saved_search_combo.get_active_id() or "")
        area.pack_start(entry, False, False, 0)
        dialog.set_default_response(Gtk.ResponseType.OK)
        dialog.show_all()
        name = ""
        if dialog.run() == Gtk.ResponseType.OK:
            name = entry.get_text().strip()
        dialog.destroy()
        if not name:
            return
        self.store.save_search(name, self._current_search_filters())
        self._reload_saved_searches(select=name)

    def _on_delete_saved_search(self, widget):
        name = self.saved_search_combo.get_active_id()
        if not name:
            return
        if _run_message_dialog(self, Gtk.MessageType.QUESTION, Gtk.ButtonsType.OK_CANCEL,
                               tr('Gespeicherte Suche „{0}“ löschen?').format(name)) == Gtk.ResponseType.OK:
            self.store.delete_saved_search(name)
            self._reload_saved_searches()

    def _on_find_duplicates(self, widget):
        dialog = DuplicatesDialog(self, self.store)
        dialog.run()
        changed = dialog.deleted
        dialog.destroy()
        if changed:
            self._after_transactions_changed()
            self._refresh_stats()
            self._refresh_dashboard()

    def _reload_search_categories(self):
        current = self.search_category.get_active_id()
        self.search_category.handler_block_by_func(self._run_search)
        self.search_category.remove_all()
        self.search_category.append("", tr('Alle Kategorien'))
        for c in self.store.list_categories():
            self.search_category.append(str(c["id"]), f"{c['icon']} {c['name']}")
        if not (current and self.search_category.set_active_id(current)):
            self.search_category.set_active(0)
        self.search_category.handler_unblock_by_func(self._run_search)

    @staticmethod
    def _parse_search_date(text):
        try:
            return datetime.datetime.strptime(text.strip(), "%d.%m.%Y").date().isoformat()
        except ValueError:
            return None

    def _on_search_period_changed(self, combo):
        key = combo.get_active_id()
        today = datetime.date.today()
        ranges = {
            "monat": (today.replace(day=1), today),
            "3monate": (add_months(today.replace(day=1), -2), today),
            "jahr": (today.replace(month=1, day=1), today),
            "vorjahr": (datetime.date(today.year - 1, 1, 1),
                        datetime.date(today.year - 1, 12, 31)),
        }
        custom = key == "eigen"
        self.search_from.set_sensitive(custom)
        self.search_to.set_sensitive(custom)
        if key in ranges:
            self.search_from.handler_block_by_func(self._run_search)
            self.search_to.handler_block_by_func(self._run_search)
            self.search_from.set_text(ranges[key][0].strftime("%d.%m.%Y"))
            self.search_to.set_text(ranges[key][1].strftime("%d.%m.%Y"))
            self.search_from.handler_unblock_by_func(self._run_search)
            self.search_to.handler_unblock_by_func(self._run_search)
        self._run_search()

    def _run_search(self, *_args):
        if not hasattr(self, "search_store") or getattr(self, "_search_loading", False):
            return
        if self.search_period.get_active_id() == "alle":
            date_from = date_to = None
        else:
            date_from = self._parse_search_date(self.search_from.get_text())
            date_to = self._parse_search_date(self.search_to.get_text())
        category_id = self.search_category.get_active_id()
        rows, truncated = self.store.search_transactions(
            text=self.search_text.get_text() or None,
            category_id=int(category_id) if category_id else None,
            kind=self.search_kind.get_active_id() or None,
            date_from=date_from, date_to=date_to,
            min_amount=self.search_min.get_value() or None,
            max_amount=self.search_max.get_value() or None,
            include_future=self.search_future.get_active(),
        )
        self.search_store.clear()
        income = expense = 0.0
        for r in rows:
            d = datetime.date.fromisoformat(r["date"])
            self.search_store.append([
                r["id"], d.strftime("%d.%m.%Y"), f"{r['icon']} {r['category_name']}",
                tr('Einnahme') if r["kind"] == "einnahme" else tr('Ausgabe'),
                fmt_amount(r["amount"]),
                "#4caf50" if r["amount"] >= 0 else "#e05245",
                self._description_with_tags(r),
            ])
            if r["amount"] >= 0:
                income += r["amount"]
            else:
                expense += -r["amount"]
        text = (tr('{0} Treffer · Einnahmen {1} · Ausgaben {2} · Saldo {3}').format(len(rows), fmt_amount(income), fmt_amount(expense), fmt_amount(income - expense)))
        if truncated:
            text += tr(' · nur die neuesten 2000 Treffer werden angezeigt – Filter enger setzen')
        self.search_summary.set_text(text)

    def _on_search_row_activated(self, tree_view, path, column):
        tx_id = self.search_store[path][0]
        existing = self.store.get_transaction(tx_id)
        if existing is None:
            return
        day = datetime.date.fromisoformat(existing["date"])
        dialog = TransactionDialog(self, self.store, day, existing=existing)
        if dialog.run() == Gtk.ResponseType.OK:
            dialog.save()
        dialog.destroy()
        self._after_transactions_changed()
        self._refresh_stats()

    # =====================================================================
    # Tab 7: Export / Import
    # =====================================================================

    def _build_export_tab(self):
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        outer.set_margin_end(4)
        scroll.add(outer)

        def section(title):
            card, inner = make_card(spacing=8)
            inner.pack_start(theme.make_label(title, "card-title"), False, False, 0)
            outer.pack_start(card, False, False, 0)
            return inner

        def text(box, content):
            label = Gtk.Label(label=content, xalign=0.0)
            label.set_line_wrap(True)
            label.set_max_width_chars(10)
            label.set_hexpand(True)
            box.pack_start(label, False, False, 0)
            return label

        def button(box, label, callback):
            btn = Gtk.Button(label=label)
            btn.set_halign(Gtk.Align.START)
            btn.connect("clicked", callback)
            box.pack_start(btn, False, False, 0)
            return btn

        box = section(tr('Tabelle (CSV)'))
        text(box, tr('CSV-Export aller Buchungen – zum Öffnen/Weiterverarbeiten in Excel oder LibreOffice Calc.'))
        button(box, tr('Buchungen als CSV exportieren…'), self._on_export_csv)
        text(box, tr("CSV-Import: Buchungen aus einer anderen Haushaltsbuch- oder Banking-Software übernehmen. Trennzeichen (';' oder ',') sowie deutsche/englische Zahlen- und Datumsformate werden automatisch erkannt. Erwartet werden Spalten für Datum und Betrag (z. B. 'Datum'/'Date', 'Betrag'/'Amount'); Kategorie, Art und Beschreibung sind optional – unbekannte Kategorien werden automatisch angelegt."))
        button(box, tr('Buchungen aus CSV importieren…'), self._on_import_csv)

        box = section(tr('PDF-Monatsbericht'))
        text(box, tr('Ein Monat auf ein bis zwei Seiten: Kennzahlen, Ausgaben nach Kategorie, Einnahmen, Budgets und die größten Ausgaben – zum Ablegen oder Ausdrucken.'))
        pdf_row = Gtk.Box(spacing=8)
        self.report_month_combo = Gtk.ComboBoxText()
        self._refresh_report_months()
        pdf_row.pack_start(self.report_month_combo, False, False, 0)
        pdf_btn = Gtk.Button(label=tr('Bericht als PDF speichern…'))
        pdf_btn.connect("clicked", self._on_export_month_pdf_clicked)
        pdf_row.pack_start(pdf_btn, False, False, 0)
        box.pack_start(pdf_row, False, False, 0)

        box = section(tr('Sicherung'))
        text(box, tr('Vollständiges Backup (JSON) – enthält alle Buchungen, Vorlagen, Budgets, Sparziele, ETF-Pläne und Kategorien (inkl. Icons). Zum Sichern oder Übertragen auf einen anderen Rechner mit diesem Programm.'))
        row = Gtk.Box(spacing=8)
        button(row, tr('Backup als JSON exportieren…'), self._on_export_json)
        button(row, tr('Backup aus JSON importieren…'), self._on_import_json)
        box.pack_start(row, False, False, 0)
        self.backup_info_label = text(box, tr('Automatische Sicherung: Beim ersten Start eines Tages legt Plutos eine Kopie der Datenbank in {0} an (die letzten {1} bleiben erhalten).').format(self.store.backup_dir, self.store.get_backup_keep()))
        row = Gtk.Box(spacing=8)
        button(row, tr('Datenbank jetzt sichern'), self._on_backup_now)
        button(row, tr('Sicherungen verwalten…'), self._on_manage_backups)
        box.pack_start(row, False, False, 0)

        box = section(tr('Synchronisation & Inbox'))
        text(box, tr('Mit einem Sync-Ordner (z. B. per Syncthing) kannst du Plutos auf mehreren Geräten nutzen: Beim Beenden legt Plutos einen Snapshot der Datenbank dort ab; beim Start wird ein neuerer Stand eines anderen Geräts zum Laden angeboten. Wichtig: Es gewinnt immer ein ganzer Stand – bitte nicht auf zwei Geräten gleichzeitig arbeiten.'))
        cfg = self.sync_cfg

        def folder_row(grid, label, value, placeholder, title):
            grid.attach(Gtk.Label(label=label, xalign=0.0), 0, 0, 1, 1)
            entry = Gtk.Entry()
            entry.set_text(value)
            entry.set_hexpand(True)
            entry.set_width_chars(10)
            entry.set_alignment(0.0)
            if placeholder:
                entry.set_placeholder_text(placeholder)
            entry.connect("focus-out-event", lambda *a: self._save_sync_settings())
            grid.attach(entry, 1, 0, 1, 1)
            pick = Gtk.Button(label=tr('Wählen…'))
            pick.connect("clicked", lambda *_: self._pick_folder(entry, title))
            grid.attach(pick, 2, 0, 1, 1)
            return entry

        sgrid = Gtk.Grid(column_spacing=8, row_spacing=8)
        self.sync_dir_entry = folder_row(sgrid, tr('Sync-Ordner:'), cfg.sync_dir, "", tr('Ordner für den Sync wählen'))
        box.pack_start(sgrid, False, False, 0)
        dgrid = Gtk.Grid(column_spacing=8, row_spacing=8)
        dgrid.attach(Gtk.Label(label=tr('Gerätename:'), xalign=0.0), 0, 0, 1, 1)
        self.device_name_entry = Gtk.Entry()
        self.device_name_entry.set_text(cfg.device_name)
        self.device_name_entry.set_width_chars(10)
        self.device_name_entry.set_hexpand(True)
        self.device_name_entry.set_alignment(0.0)
        self.device_name_entry.connect("focus-out-event", lambda *a: self._save_sync_settings())
        dgrid.attach(self.device_name_entry, 1, 0, 1, 1)
        box.pack_start(dgrid, False, False, 0)
        row = Gtk.Box(spacing=8)
        button(row, tr('Snapshot jetzt schreiben'), self._on_snapshot_now)
        button(row, tr('Nach neuerem Stand suchen'), self._on_check_newer)
        box.pack_start(row, False, False, 0)

        text(box, tr('Inbox: Buchungen vom Handy (z. B. Textdateien per KDE Connect) werden hier eingelesen und zu Buchungen. Eine Zeile pro Buchung: Betrag;Kategorie;Beschreibung;Tags;Datum – alles ab der Beschreibung ist optional. Auch .json-Dateien werden gelesen.'))
        igrid = Gtk.Grid(column_spacing=8, row_spacing=8)
        self.inbox_dir_entry = folder_row(igrid, tr('Inbox-Ordner:'), cfg.inbox_dir,
                                          tr('leer = Unterordner „inbox“ im Sync-Ordner'), tr('Inbox-Ordner wählen'))
        box.pack_start(igrid, False, False, 0)
        self.inbox_auto_check = Gtk.CheckButton(label=tr('Inbox beim Start automatisch einlesen'))
        self.inbox_auto_check.set_active(cfg.auto_import_inbox)
        self.inbox_auto_check.connect("toggled", lambda *_: self._save_sync_settings())
        box.pack_start(self.inbox_auto_check, False, False, 0)
        keep_row = Gtk.Box(spacing=8)
        keep_row.pack_start(Gtk.Label(label=tr('Verarbeitete Dateien löschen nach (Tagen, 0 = nie):'), xalign=0.0), False, False, 0)
        self.inbox_keep_spin = Gtk.SpinButton.new_with_range(0, 3650, 1)
        self.inbox_keep_spin.set_value(cfg.processed_keep_days)
        self.inbox_keep_spin.set_alignment(0.5)
        self.inbox_keep_spin.connect("value-changed", lambda *_: self._save_sync_settings())
        keep_row.pack_start(self.inbox_keep_spin, False, False, 0)
        box.pack_start(keep_row, False, False, 0)
        button(box, tr('Inbox jetzt einlesen'), self._on_import_inbox_now)

        text(box, tr('Status für Kurzbefehle: Plutos legt im Sync-Ordner den Unterordner „status“ mit status.json und status.html an (Saldo, Kontostand, Budget des laufenden Zeitraums). Ein Handy-Kurzbefehl kann die Datei lesen – Beispiel siehe docs/SYNC.md. Die Datei enthält Salden im Klartext.'))
        self.status_file_check = Gtk.CheckButton(label=tr('Statusdatei im Sync-Ordner aktuell halten'))
        self.status_file_check.set_active(cfg.write_status)
        self.status_file_check.connect("toggled", lambda *_: self._save_sync_settings())
        box.pack_start(self.status_file_check, False, False, 0)

        box = section(tr('Darstellung'))
        grid = Gtk.Grid(column_spacing=12, row_spacing=8)
        grid.attach(Gtk.Label(label="Sprache / Language:", xalign=0.0), 0, 0, 1, 1)
        self.language_combo = Gtk.ComboBoxText()
        for code, name in LANGUAGES.items():
            self.language_combo.append(code, name)
        self.language_combo.set_active_id(get_language())
        self.language_combo.connect("changed", self._on_language_changed)
        self.language_combo.set_halign(Gtk.Align.START)
        grid.attach(self.language_combo, 1, 0, 1, 1)
        grid.attach(Gtk.Label(label=tr('Darstellung:'), xalign=0.0), 0, 1, 1, 1)
        self.theme_combo = Gtk.ComboBoxText()
        for key, label in (("system", tr('Wie das System')), ("light", tr('Hell')), ("dark", tr('Dunkel'))):
            self.theme_combo.append(key, label)
        self.theme_combo.set_active_id(self.store.get_setting("theme", "system"))
        self.theme_combo.connect("changed", self._on_theme_changed)
        self.theme_combo.set_halign(Gtk.Align.START)
        grid.attach(self.theme_combo, 1, 1, 1, 1)
        box.pack_start(grid, False, False, 0)

        box = section(tr('Updates'))
        text(box, tr('Installierte Version: {0}').format(APP_VERSION))
        self.update_check_box = Gtk.CheckButton(
            label=tr('Beim Start nach einer neuen Version suchen (fragt nur GitHub ab, sendet keine Daten)'))
        self.update_check_box.set_active(self.sync_cfg.check_updates)
        self.update_check_box.connect("toggled", self._on_toggle_update_check)
        box.pack_start(self.update_check_box, False, False, 0)

        self.export_status_label = Gtk.Label(label="", xalign=0.0)
        self.export_status_label.set_line_wrap(True)
        self.export_status_label.set_max_width_chars(10)
        outer.pack_start(self.export_status_label, False, False, 0)
        return scroll

    # ----- Synchronisation & Inbox -----------------------------------------
    def _refresh_status(self, force=False):
        """Hält status/status.json + status.html im Sync-Ordner aktuell (für Handy-Kurzbefehle)."""
        try:
            sync_tools.refresh_status(self.sync_cfg, self.store, force=force)
        except Exception as exc:
            print(f"Statusdatei schreiben fehlgeschlagen: {exc}")

    def _refresh_status_tick(self):
        self._refresh_status()
        return True

    def _on_destroy(self, widget):
        self._refresh_status(force=True)
        try:
            if self.sync_cfg.sync_enabled:
                sync_tools.write_snapshot(self.sync_cfg, self.store)
        except Exception as exc:
            print(f"Snapshot beim Beenden fehlgeschlagen: {exc}")
        Gtk.main_quit()

    def _sync_startup(self):
        """Beim Start (vor dem Aufbau der Oberfläche): neueren Stand eines
        anderen Geräts anbieten und die Inbox einlesen."""
        cfg = self.sync_cfg
        for meta in sync_tools.find_newer(cfg):
            dialog = Gtk.MessageDialog(
                transient_for=None, flags=0, message_type=Gtk.MessageType.QUESTION,
                text=tr('Neuerer Stand gefunden'),
                secondary_text=tr('Auf „{0}“ gibt es einen neueren Stand ({1} Buchungen, gespeichert {2}).\n\nJetzt laden? Dein jetziger Stand wird vorher gesichert (Ordner: {3}).').format(
                    meta["device_name"], meta["tx_count"], sync_tools.format_saved_at(meta["saved_at"]),
                    DATA_DIR / "sync-backups"))
            dialog.add_button(tr('Später'), Gtk.ResponseType.CANCEL)
            dialog.add_button(tr('Diese Version ignorieren'), Gtk.ResponseType.REJECT)
            dialog.add_button(tr('Laden'), Gtk.ResponseType.ACCEPT)
            response = dialog.run()
            dialog.destroy()
            if response == Gtk.ResponseType.ACCEPT:
                try:
                    backup = sync_tools.load_snapshot(cfg, self.store, meta, DATA_DIR / "sync-backups")
                    self._startup_messages.append(tr('Stand von „{0}“ geladen. Vorherige Daten gesichert: {1}').format(meta["device_name"], backup))
                except Exception as exc:
                    self._startup_messages.append(tr('Laden fehlgeschlagen: {0}').format(exc))
            elif response == Gtk.ResponseType.REJECT:
                sync_tools.ignore_snapshot(cfg, meta)
        self._run_inbox_import(startup=True)

    def _show_startup_messages(self):
        _run_message_dialog(self, Gtk.MessageType.INFO, Gtk.ButtonsType.OK,
                            tr('Synchronisation & Inbox'), "\n\n".join(self._startup_messages))
        self._startup_messages = []
        self._refresh_dashboard()
        return False

    def _run_inbox_import(self, startup=False):
        cfg = self.sync_cfg
        inbox = cfg.effective_inbox()
        if startup and not cfg.auto_import_inbox:
            return None
        if not inbox:
            return None
        try:
            sync_tools.cleanup_processed(inbox, cfg.processed_keep_days)
        except Exception as exc:
            print(f"Aufräumen der Inbox fehlgeschlagen: {exc}")
        result = sync_tools.import_inbox(self.store, inbox)
        if result["imported"]:
            self._import_result = result
        lines = sync_tools.describe_inbox_result(result, tr)
        if startup:
            self._startup_messages.extend(lines)
        return result, lines

    def _pick_folder(self, entry, title):
        dialog = Gtk.FileChooserDialog(title=title, parent=self,
                                       action=Gtk.FileChooserAction.SELECT_FOLDER)
        dialog.add_buttons(Gtk.STOCK_CANCEL, Gtk.ResponseType.CANCEL,
                           Gtk.STOCK_OPEN, Gtk.ResponseType.OK)
        if entry.get_text().strip():
            dialog.set_current_folder(entry.get_text().strip())
        if dialog.run() == Gtk.ResponseType.OK:
            entry.set_text(dialog.get_filename())
            self._save_sync_settings()
        dialog.destroy()

    def _on_toggle_update_check(self, widget):
        self.sync_cfg.check_updates = widget.get_active()
        self.sync_cfg.save()

    def _save_sync_settings(self, *_args):
        cfg = self.sync_cfg
        cfg.sync_dir = self.sync_dir_entry.get_text().strip()
        cfg.inbox_dir = self.inbox_dir_entry.get_text().strip()
        cfg.device_name = self.device_name_entry.get_text().strip() or cfg.device_name
        cfg.auto_import_inbox = self.inbox_auto_check.get_active()
        cfg.processed_keep_days = int(self.inbox_keep_spin.get_value())
        cfg.write_status = self.status_file_check.get_active()
        cfg.save()
        return False

    def _on_snapshot_now(self, widget):
        self._save_sync_settings()
        if not self.sync_cfg.sync_enabled:
            self.export_status_label.set_text(tr('Kein Sync-Ordner eingestellt.'))
            return
        try:
            path = sync_tools.write_snapshot(self.sync_cfg, self.store)
            self._refresh_status(force=True)
            self.export_status_label.set_text(tr('Snapshot geschrieben: {0}').format(path))
        except Exception as exc:
            self.export_status_label.set_text(tr('Fehler: {0}').format(exc))

    def _on_check_newer(self, widget):
        self._save_sync_settings()
        if not self.sync_cfg.sync_enabled:
            self.export_status_label.set_text(tr('Kein Sync-Ordner eingestellt.'))
            return
        newer = sync_tools.find_newer(self.sync_cfg)
        if not newer:
            self.export_status_label.set_text(tr('Kein neuerer Stand anderer Geräte gefunden.'))
            return
        m = newer[0]
        self.export_status_label.set_text(
            tr('Es gibt einen neueren Stand von „{0}“ ({1} Buchungen, gespeichert {2}). Er wird beim nächsten Start von Plutos zum Laden angeboten.').format(
                m["device_name"], m["tx_count"], sync_tools.format_saved_at(m["saved_at"])))

    def _on_import_inbox_now(self, widget):
        self._save_sync_settings()
        out = self._run_inbox_import()
        if out is None:
            self.export_status_label.set_text(tr('Kein Inbox-Ordner eingestellt.'))
            return
        _, lines = out
        self.export_status_label.set_text("\n".join(lines) or tr('Keine neuen Inbox-Dateien.'))
        for name in ("_refresh_dashboard", "_refresh_day_list", "_refresh_budgets_tab", "_refresh_week_view"):
            fn = getattr(self, name, None)
            if fn:
                try:
                    fn()
                except Exception as exc:
                    print(f"Aktualisieren fehlgeschlagen ({name}): {exc}")

    def _on_theme_changed(self, combo):
        mode = combo.get_active_id()
        if mode:
            self.store.set_setting("theme", mode)
            theme.apply_theme(mode)  # wirkt sofort auf das ganze Programm
            self._refresh_dashboard()
            self.queue_draw()
            self.export_status_label.set_text(
                tr('Die Darstellung wird nach einem Neustart vollständig übernommen.'))

    def _on_language_changed(self, combo):
        code = combo.get_active_id()
        if code:
            self.store.set_setting("language", code)
            self.export_status_label.set_text(
                "Neustart erforderlich, damit die Sprache wirksam wird. / "
                "Please restart Plutos to apply the language.")

    def _reload_everything(self):
        """Lädt nach dem Zurückspielen einer Sicherung alle Ansichten neu."""
        self.store.ensure_horizon(datetime.date.today())
        self._after_transactions_changed()
        self._reload_search_categories()
        self._reload_saved_searches()
        for name in ("_refresh_goals_tab", "_refresh_stats", "_refresh_dashboard",
                     "_refresh_etf_plan_selector", "_refresh_etf_comparison", "_refresh_etf_plan_compare",
                     "_refresh_freibetrag", "_refresh_upcoming"):
            fn = getattr(self, name, None)
            if fn:
                try:
                    fn()
                except Exception as exc:
                    print(f"Aktualisieren fehlgeschlagen ({name}): {exc}")

    def _on_manage_backups(self, widget):
        dialog = BackupsDialog(self, self.store)
        dialog.run()
        restored = dialog.restored
        dialog.destroy()
        self.backup_info_label.set_text(tr('Automatische Sicherung: Beim ersten Start eines Tages legt Plutos eine Kopie der Datenbank in {0} an (die letzten {1} bleiben erhalten).').format(self.store.backup_dir, self.store.get_backup_keep()))
        if restored:
            self._reload_everything()
            self.export_status_label.set_text(tr('Sicherung wiederhergestellt.'))

    def _on_backup_now(self, widget):
        path = self.store.create_db_backup(force=True)
        self.export_status_label.set_text(tr('Datenbank gesichert: {0}').format(path))

    def _on_export_csv(self, widget):
        dialog = Gtk.FileChooserDialog(
            title=tr('Buchungen als CSV exportieren'), parent=self,
            action=Gtk.FileChooserAction.SAVE,
        )
        dialog.add_buttons(Gtk.STOCK_CANCEL, Gtk.ResponseType.CANCEL,
                            Gtk.STOCK_SAVE, Gtk.ResponseType.OK)
        dialog.set_current_name("haushaltsbuch_export.csv")
        if dialog.run() == Gtk.ResponseType.OK:
            path = dialog.get_filename()
            self.store.export_transactions_csv(path)
            self.export_status_label.set_text(tr('CSV exportiert nach: {0}').format(path))
        dialog.destroy()

    def _on_import_csv(self, widget):
        dialog = Gtk.FileChooserDialog(
            title=tr('Buchungen aus CSV importieren'), parent=self,
            action=Gtk.FileChooserAction.OPEN,
        )
        dialog.add_buttons(Gtk.STOCK_CANCEL, Gtk.ResponseType.CANCEL,
                            Gtk.STOCK_OPEN, Gtk.ResponseType.OK)
        csv_filter = Gtk.FileFilter()
        csv_filter.set_name("CSV-Dateien")
        csv_filter.add_pattern("*.csv")
        dialog.add_filter(csv_filter)

        if dialog.run() != Gtk.ResponseType.OK:
            dialog.destroy()
            return
        path = dialog.get_filename()
        dialog.destroy()

        try:
            csv_dialog = CsvImportDialog(self, self.store, path)
            if len(csv_dialog._pre["headers"]) == 0:
                csv_dialog.destroy()
                raise ValueError(tr('Datei enthält keine Kopfzeile.'))
            response = csv_dialog.run()
            mapping, remember = csv_dialog.get_mapping(), csv_dialog.remember()
            csv_dialog.destroy()
            if response != Gtk.ResponseType.OK:
                return
            result = self.store.import_transactions_csv(path, mapping=mapping, remember=remember)
        except Exception as exc:
            _run_message_dialog(self, Gtk.MessageType.ERROR, Gtk.ButtonsType.OK,
                                 tr('CSV konnte nicht gelesen werden:\n{0}').format(exc))
            return

        summary = tr('{0} Buchung(en) importiert').format(result['imported'])
        if result.get("duplicates"):
            summary += tr(', {0} bereits vorhanden (nicht doppelt angelegt)').format(result['duplicates'])
        if result["skipped"]:
            summary += tr(', {0} übersprungen').format(result['skipped'])
        if result.get("by_rule"):
            summary += tr(', {0} per Kategorie-Regel zugeordnet').format(result['by_rule'])
        self.export_status_label.set_text(tr('CSV importiert von: {0} – {1}.').format(path, summary))

        message_type = Gtk.MessageType.INFO if not result["errors"] else Gtk.MessageType.WARNING
        detail_lines = "\n".join(_localize_import_error(e) for e in result["errors"][:15])
        if len(result["errors"]) > 15:
            detail_lines += tr('\n… und {0} weitere.').format(len(result['errors']) - 15)
        _run_message_dialog(self, message_type, Gtk.ButtonsType.OK,
                             summary + (":" if detail_lines else "."), detail_lines or None)

        self.store.ensure_horizon(self._selected_calendar_month())
        self._after_transactions_changed()
        self._refresh_stats()

    def _refresh_report_months(self):
        if not hasattr(self, "report_month_combo"):
            return
        previous = self.report_month_combo.get_active_id()
        self.report_month_combo.remove_all()
        names = months()
        for m in self.store.list_months_with_transactions():
            self.report_month_combo.append(m, period_text(self.store, m))
        if not (previous and self.report_month_combo.set_active_id(previous)):
            self.report_month_combo.set_active(0)

    def _on_export_month_pdf_clicked(self, widget):
        self._on_export_month_pdf(self.report_month_combo.get_active_id())

    def _on_export_month_pdf(self, month):
        if not month:
            _run_message_dialog(self, Gtk.MessageType.INFO, Gtk.ButtonsType.OK,
                                tr('Noch keine Buchungen vorhanden.'))
            return
        dialog = Gtk.FileChooserDialog(
            title=tr('PDF-Monatsbericht speichern'), parent=self,
            action=Gtk.FileChooserAction.SAVE,
        )
        dialog.add_buttons(Gtk.STOCK_CANCEL, Gtk.ResponseType.CANCEL,
                            Gtk.STOCK_SAVE, Gtk.ResponseType.OK)
        dialog.set_current_name(f"plutos-bericht-{month}.pdf")
        dialog.set_do_overwrite_confirmation(True)
        path = dialog.get_filename() if dialog.run() == Gtk.ResponseType.OK else None
        dialog.destroy()
        if not path:
            return
        try:
            report_pdf.build_month_report(self.store.month_report_data(month), path, tr,
                                          fmt_amount, months())
        except OSError as exc:
            _run_message_dialog(self, Gtk.MessageType.WARNING, Gtk.ButtonsType.OK, str(exc))
            return
        if hasattr(self, "export_status_label"):
            self.export_status_label.set_text(tr('Bericht gespeichert: {0}').format(path))
        try:
            Gtk.show_uri_on_window(self, GLib.filename_to_uri(path, None), Gdk.CURRENT_TIME)
        except GLib.Error:
            pass

    def _on_export_json(self, widget):
        dialog = Gtk.FileChooserDialog(
            title=tr('Backup als JSON exportieren'), parent=self,
            action=Gtk.FileChooserAction.SAVE,
        )
        dialog.add_buttons(Gtk.STOCK_CANCEL, Gtk.ResponseType.CANCEL,
                            Gtk.STOCK_SAVE, Gtk.ResponseType.OK)
        dialog.set_current_name("haushaltsbuch_backup.json")
        if dialog.run() == Gtk.ResponseType.OK:
            path = dialog.get_filename()
            self.store.export_backup_json(path)
            self.export_status_label.set_text(tr('Backup exportiert nach: {0}').format(path))
        dialog.destroy()

    def _on_import_json(self, widget):
        response = _run_message_dialog(
            self, Gtk.MessageType.WARNING, Gtk.ButtonsType.OK_CANCEL,
            tr('Import ersetzt alle aktuellen Daten. Fortfahren?'),
        )
        if response != Gtk.ResponseType.OK:
            return

        dialog = Gtk.FileChooserDialog(
            title=tr('Backup importieren'), parent=self,
            action=Gtk.FileChooserAction.OPEN,
        )
        dialog.add_buttons(Gtk.STOCK_CANCEL, Gtk.ResponseType.CANCEL,
                            Gtk.STOCK_OPEN, Gtk.ResponseType.OK)
        if dialog.run() == Gtk.ResponseType.OK:
            path = dialog.get_filename()
            self.store.import_backup_json(path)
            self.store.ensure_horizon(self._selected_calendar_month())
            self.export_status_label.set_text(tr('Backup importiert von: {0}').format(path))
            self._after_transactions_changed()
            self._refresh_goals_tab()
            self._refresh_stats()
        dialog.destroy()


# ---------------------------------------------------------------------------
# Dialoge
# ---------------------------------------------------------------------------

def _center_inputs(obj):
    """Zahlen- und Datumsfelder (Gtk.SpinButton sowie Datums-/Suchbereichs-
    Einträge) mittig ausrichten – gefunden über die Attribute von `obj`."""
    for name, w in list(vars(obj).items()):
        if isinstance(w, Gtk.SpinButton):
            w.set_alignment(0.5)
        elif isinstance(w, Gtk.Entry) and ("date" in name or name in ("search_from", "search_to")):
            w.set_alignment(0.5)


class FormDialog(Gtk.Dialog):
    """Basisklasse für einfache Abbrechen/OK-Eingabedialoge mit einem
    Gtk.Grid als Content-Bereich (self.grid). Bündelt die sonst in fast
    jedem Dialog wiederholte Boilerplate (Buttons, Grid-Aufbau,
    Innenabstände) – Unterklassen befüllen nur noch self.grid und lesen ihre
    Werte in einer eigenen save()/get_data()-Methode aus."""

    def __init__(self, parent, title):
        super().__init__(title=tr(title), transient_for=parent, flags=0)
        self.add_buttons(Gtk.STOCK_CANCEL, Gtk.ResponseType.CANCEL,
                          Gtk.STOCK_OK, Gtk.ResponseType.OK)
        area = self.get_content_area()
        area.set_spacing(8)
        area.set_border_width(10)
        self.grid = Gtk.Grid(column_spacing=8, row_spacing=8)
        area.add(self.grid)

    def show_all(self):
        _center_inputs(self)
        super().show_all()

class TransactionDialog(FormDialog):
    """Dialog zum Hinzufügen ODER Bearbeiten einer Buchung.
    Wird `existing` übergeben (Zeile aus get_transaction), läuft der Dialog im
    Bearbeiten-Modus: Felder sind vorausgefüllt, die Option "wiederkehrend"
    ist ausgeblendet (bearbeitet wird immer nur die einzelne Buchung)."""

    def __init__(self, parent, store: FinanceStore, default_date, existing=None):
        title = tr('Buchung bearbeiten') if existing else tr('Buchung hinzufügen')
        super().__init__(parent, title)
        self.set_default_size(400, 320)
        self.store = store
        self.existing = existing
        grid = self.grid

        self._internal = False          # True, solange das Programm (nicht der Nutzer) Felder ändert
        grid.attach(Gtk.Label(label=tr('Art:'), xalign=0), 0, 0, 1, 1)
        self.kind_combo = Gtk.ComboBoxText()
        self.kind_combo.append("ausgabe", tr('Ausgabe'))
        self.kind_combo.append("einnahme", tr('Einnahme'))
        default_kind = existing["kind"] if existing else "ausgabe"
        self.kind_combo.set_active_id(default_kind)
        self.kind_combo.connect("changed", lambda w: self._reload_categories())
        grid.attach(self.kind_combo, 1, 0, 1, 1)

        grid.attach(Gtk.Label(label=tr('Kategorie:'), xalign=0), 0, 1, 1, 1)
        self.category_combo = Gtk.ComboBoxText()
        grid.attach(self.category_combo, 1, 1, 1, 1)
        self._reload_categories(preselect=existing["category_id"] if existing else None)

        grid.attach(Gtk.Label(label=tr('Betrag (€):'), xalign=0), 0, 2, 1, 1)
        initial_amount = abs(existing["amount"]) if existing else 0
        self.amount_spin = Gtk.SpinButton(
            adjustment=Gtk.Adjustment(value=initial_amount, lower=0, upper=1000000,
                                       step_increment=1, page_increment=10),
            numeric=True, digits=2,
        )
        grid.attach(self.amount_spin, 1, 2, 1, 1)

        grid.attach(Gtk.Label(label=tr('Datum (TT.MM.JJJJ):'), xalign=0), 0, 3, 1, 1)
        if existing:
            initial_date = datetime.date.fromisoformat(existing["date"])
        else:
            initial_date = default_date
        self.date_entry = Gtk.Entry(text=initial_date.strftime("%d.%m.%Y"))
        grid.attach(self.date_entry, 1, 3, 1, 1)

        grid.attach(Gtk.Label(label=tr('Beschreibung:'), xalign=0), 0, 4, 1, 1)
        self.description_entry = Gtk.Entry(text=existing["description"] if existing else "")
        grid.attach(self.description_entry, 1, 4, 1, 1)
        # Kategorie-Regeln: beim Tippen der Beschreibung die Kategorie vorschlagen,
        # solange Art/Kategorie nicht selbst geändert wurden (nur bei neuen Buchungen).
        self._category_touched = bool(existing)
        self.kind_combo.connect("changed", self._on_combo_touched)
        self.category_combo.connect("changed", self._on_combo_touched)
        self.description_entry.connect("changed", self._on_description_changed)

        grid.attach(Gtk.Label(label=tr('Tags:'), xalign=0), 0, 5, 1, 1)
        self.tags_entry = Gtk.Entry(
            text=", ".join(store.split_tags(existing["tags"])) if existing else "")
        self.tags_entry.set_placeholder_text(tr('z. B. Urlaub, Geschenk (mit Komma trennen)'))
        grid.attach(self.tags_entry, 1, 5, 1, 1)

        self.accounts = store.list_accounts()
        self.account_label = Gtk.Label(label=tr('Konto:'), xalign=0)
        grid.attach(self.account_label, 0, 6, 1, 1)
        self.account_combo = Gtk.ComboBoxText()
        current_account = (existing["account_id"] if existing and existing["account_id"] is not None
                           else store.default_account_id())
        for acc in self.accounts:
            self.account_combo.append(str(acc["id"]), f"{acc['icon']} {acc['name']}")
        self.account_combo.set_active_id(str(current_account))
        grid.attach(self.account_combo, 1, 6, 1, 1)
        if len(self.accounts) < 2:      # ohne weitere Konten keine Auswahl anzeigen
            for w in (self.account_label, self.account_combo):
                w.set_no_show_all(True)
                w.hide()

        if not existing:
            self.recurring_check = Gtk.CheckButton(label=tr('Wiederkehrende Buchung'))
            self.recurring_check.connect("toggled", self._on_recurring_toggled)
            grid.attach(self.recurring_check, 0, 7, 2, 1)

            self.frequency_combo = Gtk.ComboBoxText()
            self.frequency_combo.append("woechentlich", tr('Wöchentlich'))
            self.frequency_combo.append("monatlich", tr('Monatlich'))
            self.frequency_combo.append("jaehrlich", tr('Jährlich'))
            self.frequency_combo.set_active_id("monatlich")
            self.frequency_combo.set_sensitive(False)
            grid.attach(self.frequency_combo, 0, 8, 2, 1)
        else:
            self.recurring_check = None
            if existing["recurring_template_id"] is not None:
                note = Gtk.Label(
                    xalign=0,
                    label=tr('Diese Buchung stammt aus einer wiederkehrenden Vorlage. Änderungen betreffen nur diese einzelne Buchung.'),
                )
                note.set_line_wrap(True)
                grid.attach(note, 0, 7, 2, 1)

        self.rule_hint = Gtk.Label(xalign=0)
        self.rule_hint.get_style_context().add_class("dim-label")
        self.rule_hint.set_no_show_all(True)
        grid.attach(self.rule_hint, 0, 9, 2, 1)

        self.show_all()

    def _on_combo_touched(self, widget):
        if not self._internal:
            self._category_touched = True
            self.rule_hint.hide()

    def _on_description_changed(self, entry):
        if self._category_touched:
            return
        cat = self.store.suggest_category(entry.get_text())
        if cat is None:
            self.rule_hint.hide()
            return
        self._internal = True
        try:
            if self.kind_combo.get_active_id() != cat["kind"]:
                self.kind_combo.set_active_id(cat["kind"])        # lädt die Kategorien neu
            self.category_combo.set_active_id(str(cat["id"]))
        finally:
            self._internal = False
        self.rule_hint.set_text(tr('Kategorie nach Regel vorgeschlagen: {0} {1}').format(
            cat["icon"], cat["name"]))
        self.rule_hint.show()

    def find_similar(self):
        """Bereits vorhandene Buchungen am selben Tag mit demselben Betrag (mögliche
        Duplikate) – nur beim Anlegen einer einzelnen, nicht wiederkehrenden Buchung."""
        if self.existing or (self.recurring_check is not None and self.recurring_check.get_active()):
            return []
        raw = self.amount_spin.get_value()
        if raw <= 0:
            return []
        try:
            date_obj = datetime.datetime.strptime(self.date_entry.get_text().strip(), "%d.%m.%Y").date()
        except ValueError:
            date_obj = datetime.date.today()
        amount = raw if self.kind_combo.get_active_id() == "einnahme" else -raw
        return self.store.similar_transactions(date_obj.isoformat(), amount)

    def _reload_categories(self, preselect=None):
        kind = self.kind_combo.get_active_id()
        previous = self._internal
        self._internal = True           # Neuaufbau der Liste zählt nicht als Nutzerwahl
        try:
            self.category_combo.remove_all()
            active_index = 0
            for i, cat in enumerate(self.store.list_categories(kind=kind)):
                self.category_combo.append(str(cat["id"]), f"{cat['icon']} {cat['name']}")
                if preselect and cat["id"] == preselect:
                    active_index = i
            self.category_combo.set_active(active_index)
        finally:
            self._internal = previous

    def _on_recurring_toggled(self, widget):
        self.frequency_combo.set_sensitive(widget.get_active())

    def save(self):
        kind = self.kind_combo.get_active_id()
        category_id = int(self.category_combo.get_active_id())
        raw_amount = self.amount_spin.get_value()
        amount = raw_amount if kind == "einnahme" else -raw_amount
        description = self.description_entry.get_text().strip()

        try:
            date_obj = datetime.datetime.strptime(
                self.date_entry.get_text().strip(), "%d.%m.%Y"
            ).date()
        except ValueError:
            date_obj = datetime.date.today()

        # Für Hinweise nach dem Speichern (z. B. Budget-Warnung)
        self.last_saved = {"category_id": category_id, "date": date_obj.isoformat(),
                           "amount": amount}

        if self.existing:
            self.store.update_transaction(
                self.existing["id"], date_obj.isoformat(), amount, category_id, description,
                tags=self.tags_entry.get_text(),
                account_id=int(self.account_combo.get_active_id())
            )
        elif self.recurring_check is not None and self.recurring_check.get_active():
            frequency = self.frequency_combo.get_active_id()
            self.store.add_recurring_template(
                category_id, amount, description, frequency, date_obj.isoformat(),
                tags=self.tags_entry.get_text()
            )
        else:
            self.store.add_transaction(
                date_obj.isoformat(), amount, category_id, description,
                tags=self.tags_entry.get_text(),
                account_id=int(self.account_combo.get_active_id())
            )


class RecurringTemplatesDialog(Gtk.Dialog):
    def __init__(self, parent, store: FinanceStore):
        super().__init__(title=tr("Wiederkehrende Vorlagen"), transient_for=parent, flags=0)
        self.add_buttons(Gtk.STOCK_CLOSE, Gtk.ResponseType.CLOSE)
        self.set_default_size(650, 380)
        self.store = store

        area = self.get_content_area()
        area.set_border_width(10)

        info = Gtk.Label(
            xalign=0,
            label=tr('Läuft eine Vorlage weiter, werden ihre Buchungen automatisch für jeden Monat erzeugt, den du dir im Kalender ansiehst – unbegrenzt, bis du sie hier löschst. Tipp: Doppelklick auf eine Vorlage öffnet sie zum Bearbeiten.'),
        )
        info.set_line_wrap(True)
        area.pack_start(info, False, False, 4)

        scroller = Gtk.ScrolledWindow()
        area.pack_start(scroller, True, True, 0)

        self.list_store = Gtk.ListStore(int, str, str, str, str, str)
        # id, kategorie, betrag, häufigkeit, start, ende
        self.tree_view = Gtk.TreeView(model=self.list_store)
        self.tree_view.connect("row-activated", self._on_edit)
        scroller.add(self.tree_view)

        for title, col_id in [(tr('Kategorie'), 1), (tr('Betrag'), 2), (tr('Häufigkeit'), 3),
                               ("Start", 4), ("Ende", 5)]:
            renderer = Gtk.CellRendererText()
            column = Gtk.TreeViewColumn(tr(title), renderer, text=col_id)
            self.tree_view.append_column(column)

        btn_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        area.pack_start(btn_box, False, False, 6)

        edit_btn = Gtk.Button(label=tr('Bearbeiten'))
        edit_btn.connect("clicked", self._on_edit)
        btn_box.pack_start(edit_btn, False, False, 0)

        del_btn = Gtk.Button(label=tr('Löschen (inkl. künftiger Buchungen)'))
        del_btn.connect("clicked", self._on_delete)
        btn_box.pack_start(del_btn, False, False, 0)

        self._refresh()
        self.show_all()

    def _refresh(self):
        self.list_store.clear()
        freq_names = {"woechentlich": tr('Wöchentlich'), "monatlich": tr('Monatlich'),
                      "jaehrlich": tr('Jährlich')}
        for t in self.store.list_recurring_templates():
            self.list_store.append([
                t["id"], f"{t['icon']} {t['category_name']}", fmt_amount(t["amount"]),
                freq_names.get(t["frequency"], t["frequency"]),
                t["start_date"], t["end_date"] or tr('läuft weiter'),
            ])

    def _selected_template_id(self):
        selection = self.tree_view.get_selection()
        model, tree_iter = selection.get_selected()
        return model.get_value(tree_iter, 0) if tree_iter is not None else None

    def _on_edit(self, widget, *_args):
        # *_args fängt die zusätzlichen Argumente von "row-activated" ab
        # (path, column), die beim Klick über den Button nicht mitkommen.
        template_id = self._selected_template_id()
        if template_id is None:
            return
        template = self.store.get_recurring_template(template_id)
        dialog = RecurringTemplateEditDialog(self, self.store, template)
        if dialog.run() == Gtk.ResponseType.OK:
            dialog.save()
        dialog.destroy()
        self._refresh()

    def _on_delete(self, widget):
        template_id = self._selected_template_id()
        if template_id is None:
            return

        confirm = Gtk.MessageDialog(
            transient_for=self, flags=0, message_type=Gtk.MessageType.WARNING,
            buttons=Gtk.ButtonsType.OK_CANCEL,
            text=tr('Wiederkehrende Vorlage löschen?'),
            secondary_text=tr('Zukünftige (heute oder später datierte) Buchungen dieser Vorlage werden dabei immer entfernt.'),
        )
        past_check = Gtk.CheckButton(
            label=tr('Auch bereits vergangene Buchungen dieser Vorlage löschen')
        )
        content_area = confirm.get_content_area()
        content_area.pack_start(past_check, False, False, 6)
        content_area.show_all()

        response = confirm.run()
        delete_past = past_check.get_active()
        confirm.destroy()

        if response == Gtk.ResponseType.OK:
            self.store.delete_recurring_template(template_id, delete_past_transactions=delete_past)
            self._refresh()


class RecurringTemplateEditDialog(FormDialog):
    """Dialog zum Bearbeiten einer wiederkehrenden Vorlage. Änderungen wirken
    sich nur auf zukünftige Buchungen aus; bereits vergangene bleiben als
    historischer Stand unangetastet (siehe update_recurring_template in db.py)."""

    def __init__(self, parent, store: FinanceStore, template):
        super().__init__(parent, tr("Wiederkehrende Vorlage bearbeiten"))
        self.store = store
        self.template = template
        grid = self.grid

        grid.attach(Gtk.Label(label=tr('Art:'), xalign=0), 0, 0, 1, 1)
        self.kind_combo = Gtk.ComboBoxText()
        self.kind_combo.append("ausgabe", tr('Ausgabe'))
        self.kind_combo.append("einnahme", tr('Einnahme'))
        self.kind_combo.set_active_id(template["kind"])
        self.kind_combo.connect("changed", lambda w: self._reload_categories())
        grid.attach(self.kind_combo, 1, 0, 1, 1)

        grid.attach(Gtk.Label(label=tr('Kategorie:'), xalign=0), 0, 1, 1, 1)
        self.category_combo = Gtk.ComboBoxText()
        grid.attach(self.category_combo, 1, 1, 1, 1)
        self._reload_categories(preselect=template["category_id"])

        grid.attach(Gtk.Label(label=tr('Betrag (€):'), xalign=0), 0, 2, 1, 1)
        self.amount_spin = Gtk.SpinButton(
            adjustment=Gtk.Adjustment(value=abs(template["amount"]), lower=0, upper=1000000,
                                       step_increment=1, page_increment=10),
            numeric=True, digits=2,
        )
        grid.attach(self.amount_spin, 1, 2, 1, 1)

        grid.attach(Gtk.Label(label=tr('Beschreibung:'), xalign=0), 0, 3, 1, 1)
        self.description_entry = Gtk.Entry(text=template["description"] or "")
        grid.attach(self.description_entry, 1, 3, 1, 1)

        grid.attach(Gtk.Label(label=tr('Tags:'), xalign=0), 0, 4, 1, 1)
        self.tags_entry = Gtk.Entry(text=", ".join(store.split_tags(template["tags"])))
        self.tags_entry.set_placeholder_text(tr('z. B. Urlaub, Geschenk (mit Komma trennen)'))
        grid.attach(self.tags_entry, 1, 4, 1, 1)

        grid.attach(Gtk.Label(label=tr('Häufigkeit:'), xalign=0), 0, 5, 1, 1)
        self.frequency_combo = Gtk.ComboBoxText()
        self.frequency_combo.append("woechentlich", tr('Wöchentlich'))
        self.frequency_combo.append("monatlich", tr('Monatlich'))
        self.frequency_combo.append("jaehrlich", tr('Jährlich'))
        self.frequency_combo.set_active_id(template["frequency"])
        grid.attach(self.frequency_combo, 1, 5, 1, 1)

        grid.attach(Gtk.Label(label=tr('Startdatum (TT.MM.JJJJ):'), xalign=0), 0, 6, 1, 1)
        start_date = datetime.date.fromisoformat(template["start_date"])
        self.start_date_entry = Gtk.Entry(text=start_date.strftime("%d.%m.%Y"))
        grid.attach(self.start_date_entry, 1, 6, 1, 1)

        grid.attach(Gtk.Label(label=tr('Enddatum (TT.MM.JJJJ, optional):'), xalign=0), 0, 7, 1, 1)
        self.end_date_entry = Gtk.Entry()
        if template["end_date"]:
            end_date = datetime.date.fromisoformat(template["end_date"])
            self.end_date_entry.set_text(end_date.strftime("%d.%m.%Y"))
        self.end_date_entry.set_placeholder_text(tr('leer = läuft unbegrenzt weiter'))
        grid.attach(self.end_date_entry, 1, 7, 1, 1)

        note = Gtk.Label(
            xalign=0,
            label=tr('Änderungen wirken standardmäßig nur auf zukünftige Buchungen (ab heute) – bereits vergangene bleiben als historischer Stand unverändert (z. B. sinnvoll bei einer Gehaltserhöhung: alte Monate zeigen weiterhin den alten Betrag).'),
        )
        note.set_line_wrap(True)
        grid.attach(note, 0, 8, 2, 1)

        self.apply_to_past_check = Gtk.CheckButton(
            label=tr('Änderungen auch auf bereits vergangene Buchungen anwenden (überschreibt deren bisherige Werte rückwirkend)')
        )
        grid.attach(self.apply_to_past_check, 0, 9, 2, 1)

        self.show_all()

    def _reload_categories(self, preselect=None):
        kind = self.kind_combo.get_active_id()
        self.category_combo.remove_all()
        active_index = 0
        for i, cat in enumerate(self.store.list_categories(kind=kind)):
            self.category_combo.append(str(cat["id"]), f"{cat['icon']} {cat['name']}")
            if preselect and cat["id"] == preselect:
                active_index = i
        self.category_combo.set_active(active_index)

    def save(self):
        kind = self.kind_combo.get_active_id()
        category_id = int(self.category_combo.get_active_id())
        raw_amount = self.amount_spin.get_value()
        amount = raw_amount if kind == "einnahme" else -raw_amount
        description = self.description_entry.get_text().strip()
        frequency = self.frequency_combo.get_active_id()

        try:
            start_date = datetime.datetime.strptime(
                self.start_date_entry.get_text().strip(), "%d.%m.%Y"
            ).date()
        except ValueError:
            start_date = datetime.date.fromisoformat(self.template["start_date"])

        end_text = self.end_date_entry.get_text().strip()
        end_date = None
        if end_text:
            try:
                end_date = datetime.datetime.strptime(end_text, "%d.%m.%Y").date().isoformat()
            except ValueError:
                end_date = None

        self.store.update_recurring_template(
            self.template["id"], category_id, amount, description, frequency,
            start_date.isoformat(), end_date,
            apply_to_past=self.apply_to_past_check.get_active(),
            tags=self.tags_entry.get_text(),
        )


class ReminderSettingsDialog(FormDialog):
    """Legt fest, für welche Budgets die Übersicht erinnern soll
    (z. B. Miete abwählen, weil sie jeden Monat ausgeschöpft ist)."""

    def __init__(self, parent, store: FinanceStore, month):
        super().__init__(parent, tr('Budget-Erinnerungen'))
        self.store = store
        info = Gtk.Label(
            label=tr('Für abgehakte Budgets zeigt die Übersicht Erinnerungen an (ab 80 % verbraucht). Nicht abgehakte Budgets bleiben still.'),
            xalign=0)
        info.set_line_wrap(True)
        info.set_max_width_chars(48)
        self.grid.attach(info, 0, 0, 1, 1)
        muted = store.muted_budget_reminders()
        self.checks = []
        row = 1
        for r in store.budget_overview(month):
            if not r["limit_amount"] and r["category_id"] not in muted:
                continue
            cb = Gtk.CheckButton(label=f"{r['icon']}  {r['category_name']}")
            cb.set_active(r["category_id"] not in muted)
            self.grid.attach(cb, 0, row, 1, 1)
            self.checks.append((r["category_id"], cb))
            row += 1
        if not self.checks:
            self.grid.attach(Gtk.Label(label=tr('Noch keine Budgets gesetzt.'), xalign=0), 0, 1, 1, 1)

    def save(self):
        for category_id, cb in self.checks:
            self.store.set_budget_reminder(category_id, cb.get_active())


class BudgetDialog(FormDialog):
    def __init__(self, parent, store: FinanceStore, month, preselect_category_id=None):
        super().__init__(parent, tr("Budget setzen"))
        self.store = store
        self.month = month
        grid = self.grid

        grid.attach(Gtk.Label(label=tr('Kategorie:'), xalign=0), 0, 0, 1, 1)
        self.category_combo = Gtk.ComboBoxText()
        active_index = 0
        for i, cat in enumerate(store.list_categories(kind="ausgabe")):
            self.category_combo.append(str(cat["id"]), f"{cat['icon']} {cat['name']}")
            if preselect_category_id and cat["id"] == preselect_category_id:
                active_index = i
        self.category_combo.set_active(active_index)
        grid.attach(self.category_combo, 1, 0, 1, 1)

        grid.attach(Gtk.Label(label=tr('Monatsbudget ab {0} (€):').format(month_label(month)),
                               xalign=0), 0, 1, 1, 1)
        self.amount_spin = Gtk.SpinButton(
            adjustment=Gtk.Adjustment(value=0, lower=0, upper=1000000,
                                       step_increment=10, page_increment=50),
            numeric=True, digits=2,
        )
        grid.attach(self.amount_spin, 1, 1, 1, 1)

        hint = Gtk.Label(label=tr('Das Budget gilt ab diesem Monat und läuft danach automatisch weiter, bis du es änderst oder beendest. Frühere Monate bleiben unverändert.'), xalign=0)
        hint.set_line_wrap(True)
        hint.set_max_width_chars(44)
        hint.get_style_context().add_class("muted")
        grid.attach(hint, 0, 2, 2, 1)

        self._limits = {r["category_id"]: r["limit_amount"]
                        for r in store.budget_overview(month.strftime("%Y-%m"))}
        self.category_combo.connect("changed", self._preload_amount)
        self._preload_amount()
        self.show_all()

    def _preload_amount(self, *_args):
        category_id = self.category_combo.get_active_id()
        self.amount_spin.set_value((self._limits.get(int(category_id)) or 0) if category_id else 0)

    def save(self):
        category_id = int(self.category_combo.get_active_id())
        amount = self.amount_spin.get_value()
        self.store.set_budget(category_id, self.month.strftime("%Y-%m"), amount)


class GoalDialog(FormDialog):
    def __init__(self, parent, goal=None):
        super().__init__(parent, tr('Sparziel bearbeiten') if goal else tr('Sparziel hinzufügen'))
        grid = self.grid

        grid.attach(Gtk.Label(label=tr('Name:'), xalign=0), 0, 0, 1, 1)
        self.name_entry = Gtk.Entry()
        grid.attach(self.name_entry, 1, 0, 1, 1)

        grid.attach(Gtk.Label(label=tr('Zielbetrag (€):'), xalign=0), 0, 1, 1, 1)
        self.amount_spin = Gtk.SpinButton(
            adjustment=Gtk.Adjustment(value=1000, lower=1, upper=10000000,
                                       step_increment=50, page_increment=500),
            numeric=True, digits=2,
        )
        grid.attach(self.amount_spin, 1, 1, 1, 1)

        grid.attach(Gtk.Label(label=tr('Zieldatum (TT.MM.JJJJ, optional):'), xalign=0), 0, 2, 1, 1)
        self.date_entry = Gtk.Entry()
        self.date_entry.set_placeholder_text(tr('z. B. 31.12.2027'))
        grid.attach(self.date_entry, 1, 2, 1, 1)

        if goal is not None:  # Bearbeiten: Name bleibt (z. B. „Notgroschen“ wird per Name gefunden)
            self.name_entry.set_text(goal["name"])
            self.name_entry.set_sensitive(False)
            self.amount_spin.set_value(goal["target_amount"])
            if goal["target_date"]:
                self.date_entry.set_text(
                    datetime.date.fromisoformat(goal["target_date"]).strftime("%d.%m.%Y"))

        self.show_all()

    def get_data(self):
        name = self.name_entry.get_text().strip()
        if not name:
            return None
        target_amount = self.amount_spin.get_value()
        date_text = self.date_entry.get_text().strip()
        target_date = None
        if date_text:
            try:
                target_date = datetime.datetime.strptime(date_text, "%d.%m.%Y").date().isoformat()
            except ValueError:
                target_date = None
        return {"name": name, "target_amount": target_amount, "target_date": target_date}


class CsvImportDialog(FormDialog):
    """Vorschau und Spaltenzuordnung für den CSV-Import (z. B. Bank-Export)."""

    FIELDS = (
        ("date", 'Datum *'), ("amount", 'Betrag'), ("debit", 'Soll (Ausgang)'),
        ("credit", 'Haben (Eingang)'), ("description", 'Verwendungszweck'),
        ("payee", 'Empfänger / Auftraggeber'), ("category", 'Kategorie'),
    )

    def __init__(self, parent, store, path):
        super().__init__(parent, tr('CSV-Import'))
        self.store = store
        self.path = path
        self.set_default_size(760, 560)
        grid = self.grid
        pre = store.csv_preview(path)
        self._pre = pre
        self.info_label = Gtk.Label(xalign=0)
        self.info_label.set_line_wrap(True)
        grid.attach(self.info_label, 0, 0, 4, 1)

        self.combos = {}
        for row, (field, label) in enumerate(self.FIELDS):
            grid.attach(Gtk.Label(label=tr(label), xalign=0), (row % 2) * 2, 1 + row // 2, 1, 1)
            combo = Gtk.ComboBoxText()
            combo.append("", tr('– keine –'))
            for header in pre["headers"]:
                combo.append(header, header)
            combo.set_active_id(pre["mapping"].get(field, "") or "")
            combo.connect("changed", lambda *_: self._update_preview())
            grid.attach(combo, (row % 2) * 2 + 1, 1 + row // 2, 1, 1)
            self.combos[field] = combo

        self.preview_store = Gtk.ListStore(str, str, str)
        view = Gtk.TreeView(model=self.preview_store)
        for i, title in enumerate((tr('Datum'), tr('Betrag'), tr('Beschreibung'))):
            column = Gtk.TreeViewColumn(title, Gtk.CellRendererText(), text=i)
            column.set_expand(i == 2)
            view.append_column(column)
        scroller = Gtk.ScrolledWindow()
        scroller.set_min_content_height(200)
        scroller.set_hexpand(True)
        scroller.set_vexpand(True)
        scroller.add(view)
        grid.attach(scroller, 0, 6, 4, 1)

        self.remember_check = Gtk.CheckButton(label=tr('Zuordnung für Dateien mit diesen Spalten merken'))
        self.remember_check.set_active(True)
        grid.attach(self.remember_check, 0, 7, 4, 1)

        note = Gtk.Label(xalign=0, label=tr('Bereits vorhandene Buchungen werden nicht doppelt angelegt. Die Kategorie kommt aus deinen Kategorie-Regeln oder einfachen Standard-Stichwörtern; sonst „Sonstige …“.'))
        note.set_line_wrap(True)
        grid.attach(note, 0, 8, 4, 1)
        self.show_all()
        self._update_preview()

    def get_mapping(self):
        return {field: combo.get_active_id() for field, combo in self.combos.items()
                if combo.get_active_id()}

    def remember(self):
        return self.remember_check.get_active()

    def _update_preview(self):
        pre = self.store.csv_preview(self.path, mapping=self.get_mapping())
        note = tr('{0} Datenzeilen · Trennzeichen „{1}“ · Zeichensatz {2}').format(
            pre["total_rows"], "TAB" if pre["delimiter"] == "\t" else pre["delimiter"], pre["encoding"])
        if self._pre["profile_used"]:
            note += "\n" + tr('Gespeicherte Zuordnung für diese Spaltenüberschriften wird verwendet.')
        self.info_label.set_text(note)
        self.preview_store.clear()
        for row in pre["rows"]:
            date_text = datetime.date.fromisoformat(row["date"]).strftime("%d.%m.%Y") if row["date"] else "?"
            amount_text = fmt_amount(row["amount"]) if row["amount"] is not None else "?"
            self.preview_store.append([date_text, amount_text, row["description"]])
        self.set_response_sensitive(Gtk.ResponseType.OK, bool(pre["ok"]))


class ContributionDialog(FormDialog):
    def __init__(self, parent, goal_name, pocket_goal=False):
        super().__init__(parent, tr('Einzahlen: {0}').format(goal_name))
        grid = self.grid

        grid.attach(Gtk.Label(label=tr('Einzuzahlender Betrag (€):'), xalign=0), 0, 0, 1, 1)
        self.amount_spin = Gtk.SpinButton(
            adjustment=Gtk.Adjustment(value=50, lower=0.01, upper=1000000,
                                       step_increment=10, page_increment=50),
            numeric=True, digits=2,
        )
        grid.attach(self.amount_spin, 1, 0, 1, 1)

        self.book_check = Gtk.CheckButton(
            label=tr('Als Buchung im Haushaltsbuch verbuchen (Kategorie „Sparbeitrag“)')
        )
        self.book_check.set_active(True)
        grid.attach(self.book_check, 0, 1, 2, 1)

        hint = Gtk.Label(
            xalign=0,
            label=tr('Die Buchung senkt deinen Kontostand und erscheint im Kalender, zählt aber nicht als Ausgabe in Saldo, Ausgabentempo und Auswertungen. Zum rein informativen Vormerken (z. B. externes Depot) kannst du das Häkchen entfernen.'),
        )
        hint.set_line_wrap(True)
        grid.attach(hint, 0, 2, 2, 1)

        # Notgroschen-Unterkonto aktiv: ohne Buchung würde das Vermögen doppelt gezählt
        self.pocket_warning = Gtk.Label(xalign=0, label=tr('Achtung: Ohne Buchung sinkt das Girokonto nicht, das Notgroschen-Unterkonto wächst aber – dein Gesamtvermögen würde um diesen Betrag zu hoch angezeigt.'))
        self.pocket_warning.set_line_wrap(True)
        self.pocket_warning.set_markup('<span foreground="#c0392b">%s</span>' % GLib.markup_escape_text(self.pocket_warning.get_text()))
        grid.attach(self.pocket_warning, 0, 3, 2, 1)
        self.show_all()
        self.pocket_warning.set_visible(False)
        if pocket_goal:
            self.book_check.connect("toggled", lambda w: self.pocket_warning.set_visible(not w.get_active()))

    def get_book_as_transaction(self):
        return self.book_check.get_active()

    def get_amount(self):
        return self.amount_spin.get_value()


class CategoryManagerDialog(Gtk.Dialog):
    def __init__(self, parent, store: FinanceStore):
        super().__init__(title=tr('Kategorien verwalten'), transient_for=parent, flags=0)
        self.add_buttons(Gtk.STOCK_CLOSE, Gtk.ResponseType.CLOSE)
        self.set_default_size(480, 400)
        self.store = store

        area = self.get_content_area()
        area.set_border_width(10)

        scroller = Gtk.ScrolledWindow()
        area.pack_start(scroller, True, True, 0)

        self.list_store = Gtk.ListStore(int, str, str, str)  # id, icon, name, art
        self.tree_view = Gtk.TreeView(model=self.list_store)
        scroller.add(self.tree_view)

        icon_renderer = Gtk.CellRendererText()
        self.tree_view.append_column(Gtk.TreeViewColumn(tr('Icon'), icon_renderer, text=1))
        name_renderer = Gtk.CellRendererText()
        self.tree_view.append_column(Gtk.TreeViewColumn(tr('Name'), name_renderer, text=2))
        kind_renderer = Gtk.CellRendererText()
        self.tree_view.append_column(Gtk.TreeViewColumn(tr('Art'), kind_renderer, text=3))

        btn_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        area.pack_start(btn_box, False, False, 6)

        add_btn = Gtk.Button(label=tr('Hinzufügen'))
        add_btn.connect("clicked", self._on_add)
        btn_box.pack_start(add_btn, False, False, 0)

        edit_btn = Gtk.Button(label=tr('Bearbeiten'))
        edit_btn.connect("clicked", self._on_edit)
        btn_box.pack_start(edit_btn, False, False, 0)

        del_btn = Gtk.Button(label=tr('Löschen'))
        del_btn.connect("clicked", self._on_delete)
        btn_box.pack_start(del_btn, False, False, 0)

        rules_btn = Gtk.Button(label=tr('Regeln…'))
        rules_btn.set_tooltip_text(tr('Stichwörter, die Buchungen automatisch einer Kategorie zuordnen'))
        rules_btn.connect("clicked", self._on_rules)
        btn_box.pack_start(rules_btn, False, False, 0)

        self._refresh()
        self.show_all()

    def _on_rules(self, widget):
        dialog = CategoryRulesDialog(self, self.store)
        dialog.run()
        self.rules_applied = dialog.applied
        dialog.destroy()

    def _refresh(self):
        self.list_store.clear()
        for c in self.store.list_categories():
            kind_text = tr('Einnahme') if c["kind"] == "einnahme" else tr('Ausgabe')
            if c["is_savings"]:
                kind_text += " · " + tr('Sparen')
            self.list_store.append([c["id"], c["icon"], c["name"], kind_text])

    def _on_add(self, widget):
        dialog = CategoryEditDialog(self)
        if dialog.run() == Gtk.ResponseType.OK:
            data = dialog.get_data()
            if data:
                self.store.add_category(data["name"], data["kind"], data["icon"],
                                        is_savings=data["is_savings"])
        dialog.destroy()
        self._refresh()

    def _on_edit(self, widget):
        selection = self.tree_view.get_selection()
        model, tree_iter = selection.get_selected()
        if tree_iter is None:
            return
        category_id = model.get_value(tree_iter, 0)
        current_icon = model.get_value(tree_iter, 1)
        current_name = model.get_value(tree_iter, 2)

        current = next((c for c in self.store.list_categories() if c["id"] == category_id), None)
        dialog = CategoryEditDialog(self, name=current_name, icon=current_icon, edit_mode=True,
                                    is_savings=bool(current and current["is_savings"]))
        if dialog.run() == Gtk.ResponseType.OK:
            data = dialog.get_data()
            if data:
                self.store.update_category(category_id, data["name"], data["icon"])
                self.store.set_category_savings(category_id, data["is_savings"])
        dialog.destroy()
        self._refresh()

    def _on_delete(self, widget):
        selection = self.tree_view.get_selection()
        model, tree_iter = selection.get_selected()
        if tree_iter is None:
            return
        category_id = model.get_value(tree_iter, 0)
        name = model.get_value(tree_iter, 2)

        response = _run_message_dialog(
            self, Gtk.MessageType.WARNING, Gtk.ButtonsType.OK_CANCEL,
            tr('Kategorie "{0}" wirklich löschen?').format(name),
            tr('Achtung: Dabei werden auch ALLE Buchungen und wiederkehrenden Vorlagen dieser Kategorie unwiderruflich gelöscht.'),
        )
        if response == Gtk.ResponseType.OK:
            self.store.delete_category(category_id)
            self._refresh()


class RuleEditDialog(FormDialog):
    """Stichwort + Kategorie für eine Kategorie-Regel."""

    def __init__(self, parent, store: FinanceStore, keyword="", category_id=None):
        super().__init__(parent, tr('Regel bearbeiten') if keyword else tr('Regel hinzufügen'))
        self.set_default_size(400, 200)
        grid = self.grid
        grid.attach(Gtk.Label(label=tr('Stichwort:'), xalign=0), 0, 0, 1, 1)
        self.keyword_entry = Gtk.Entry(text=keyword)
        self.keyword_entry.set_hexpand(True)
        self.keyword_entry.set_placeholder_text(tr('z. B. rewe (Groß-/Kleinschreibung egal)'))
        grid.attach(self.keyword_entry, 1, 0, 1, 1)
        grid.attach(Gtk.Label(label=tr('Kategorie:'), xalign=0), 0, 1, 1, 1)
        self.category_combo = Gtk.ComboBoxText()
        for cat in store.list_categories():
            kind = tr('Einnahme') if cat["kind"] == "einnahme" else tr('Ausgabe')
            self.category_combo.append(str(cat["id"]), f"{cat['icon']} {cat['name']} ({kind})")
        if category_id is not None:
            self.category_combo.set_active_id(str(category_id))
        else:
            self.category_combo.set_active(0)
        grid.attach(self.category_combo, 1, 1, 1, 1)
        note = Gtk.Label(
            label=tr('Enthält die Beschreibung einer Buchung das Stichwort, wird diese Kategorie vorgeschlagen.'),
            xalign=0)
        note.set_line_wrap(True)
        note.set_max_width_chars(40)
        note.get_style_context().add_class("dim-label")
        grid.attach(note, 0, 2, 2, 1)
        self.show_all()

    def get_data(self):
        keyword = self.keyword_entry.get_text().strip()
        cat_id = self.category_combo.get_active_id()
        if not keyword or cat_id is None:
            return None
        return keyword, int(cat_id)


class CategoryRulesDialog(Gtk.Dialog):
    """Verwaltung der Kategorie-Regeln inkl. kleinem Ausprobier-Feld."""

    def __init__(self, parent, store: FinanceStore):
        super().__init__(title=tr('Kategorie-Regeln'), transient_for=parent, flags=0)
        self.add_buttons(Gtk.STOCK_CLOSE, Gtk.ResponseType.CLOSE)
        self.set_default_size(520, 460)
        self.store = store
        self.applied = False
        area = self.get_content_area()
        area.set_border_width(10)
        area.set_spacing(6)
        intro = Gtk.Label(
            label=tr('Regeln ordnen Buchungen anhand eines Stichworts in der Beschreibung automatisch einer Kategorie zu – beim Eintippen, im Sync-Ordner (Kategorie leer lassen) und überall, wo keine Kategorie angegeben ist. Bei mehreren Treffern gewinnt das längste Stichwort.'),
            xalign=0)
        intro.set_line_wrap(True)
        intro.set_max_width_chars(60)
        area.pack_start(intro, False, False, 0)

        scroller = Gtk.ScrolledWindow()
        area.pack_start(scroller, True, True, 0)
        self.list_store = Gtk.ListStore(int, str, str, int)    # id, Stichwort, Kategorie, Kategorie-ID
        self.tree_view = Gtk.TreeView(model=self.list_store)
        for i, title in enumerate((tr('Stichwort'), tr('Kategorie'))):
            column = Gtk.TreeViewColumn(title, Gtk.CellRendererText(), text=i + 1)
            column.set_expand(True)
            self.tree_view.append_column(column)
        self.tree_view.connect("row-activated", lambda *a: self._on_edit(None))
        scroller.add(self.tree_view)

        btn_box = Gtk.Box(spacing=6)
        area.pack_start(btn_box, False, False, 0)
        for label, handler in ((tr('Hinzufügen'), self._on_add), (tr('Bearbeiten'), self._on_edit),
                               (tr('Löschen'), self._on_delete)):
            btn = Gtk.Button(label=label)
            btn.connect("clicked", handler)
            btn_box.pack_start(btn, False, False, 0)

        apply_btn = Gtk.Button(label=tr('Auf vorhandene Buchungen anwenden…'))
        apply_btn.set_tooltip_text(tr('Betrifft nur Buchungen, die noch in einer „Sonstige …“-Kategorie liegen. Bewusst gewählte Kategorien bleiben unverändert.'))
        apply_btn.connect("clicked", self._on_apply_existing)
        btn_box.pack_end(apply_btn, False, False, 0)

        test_row = Gtk.Box(spacing=6)
        area.pack_start(test_row, False, False, 0)
        test_row.pack_start(Gtk.Label(label=tr('Ausprobieren:')), False, False, 0)
        self.test_entry = Gtk.Entry()
        self.test_entry.set_placeholder_text(tr('Beschreibung eintippen …'))
        self.test_entry.connect("changed", self._on_test)
        test_row.pack_start(self.test_entry, True, True, 0)
        self.test_result = Gtk.Label(label="")
        test_row.pack_start(self.test_result, False, False, 0)

        self._refresh()
        self.show_all()

    def _refresh(self):
        self.list_store.clear()
        for r in self.store.list_category_rules():
            self.list_store.append([r["id"], r["keyword"],
                                    f"{r['category_icon']} {r['category_name']}", r["category_id"]])
        self._on_test(self.test_entry)

    def _on_test(self, entry):
        text = entry.get_text()
        cat = self.store.suggest_category(text) if text.strip() else None
        self.test_result.set_text(f"→ {cat['icon']} {cat['name']}" if cat else
                                  (tr('→ keine Regel passt') if text.strip() else ""))

    def _selected(self):
        model, tree_iter = self.tree_view.get_selection().get_selected()
        if tree_iter is None:
            return None
        return model[tree_iter][0], model[tree_iter][1], model[tree_iter][3]

    def _run_edit(self, title, dialog, action):
        while dialog.run() == Gtk.ResponseType.OK:
            data = dialog.get_data()
            if not data:
                break
            try:
                action(*data)
            except ValueError as exc:
                _run_message_dialog(self, Gtk.MessageType.WARNING, Gtk.ButtonsType.OK, tr(str(exc)))
                continue
            break
        dialog.destroy()
        self._refresh()

    def _on_add(self, widget):
        self._run_edit(tr('Regel hinzufügen'), RuleEditDialog(self, self.store),
                       self.store.add_category_rule)

    def _on_edit(self, widget):
        selected = self._selected()
        if not selected:
            return
        rule_id, keyword, category_id = selected
        self._run_edit(tr('Regel bearbeiten'), RuleEditDialog(self, self.store, keyword, category_id),
                       lambda kw, cid: self.store.update_category_rule(rule_id, kw, cid))

    def _on_delete(self, widget):
        selected = self._selected()
        if selected:
            self.store.delete_category_rule(selected[0])
            self._refresh()

    def _on_apply_existing(self, widget):
        preview = self.store.apply_rules_to_existing(dry_run=True)
        if not preview:
            _run_message_dialog(self, Gtk.MessageType.INFO, Gtk.ButtonsType.OK,
                                tr('Keine Buchung in einer „Sonstige …“-Kategorie passt zu einer Regel.'))
            return
        dialog = RulesPreviewDialog(self, preview)
        confirmed = dialog.run() == Gtk.ResponseType.OK
        dialog.destroy()
        if confirmed:
            done = self.store.apply_rules_to_existing(dry_run=False)
            self.applied = True
            _run_message_dialog(self, Gtk.MessageType.INFO, Gtk.ButtonsType.OK,
                                tr('{0} Buchung(en) neu zugeordnet.').format(len(done)))


class CategoryEditDialog(FormDialog):
    def __init__(self, parent, name="", icon="", edit_mode=False, is_savings=False):
        title = tr('Kategorie bearbeiten') if edit_mode else tr('Kategorie hinzufügen')
        super().__init__(parent, title)
        self.set_default_size(380, 420)
        self.edit_mode = edit_mode
        grid = self.grid

        grid.attach(Gtk.Label(label=tr('Icon:'), xalign=0), 0, 0, 1, 1)
        icon_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.icon_entry = Gtk.Entry(text=icon or "💶")
        self.icon_entry.set_max_length(4)
        self.icon_entry.set_width_chars(4)
        icon_box.pack_start(self.icon_entry, False, False, 0)
        icon_box.pack_start(Gtk.Label(label=tr('aktuell ausgewählt'), xalign=0), False, False, 0)
        grid.attach(icon_box, 1, 0, 1, 1)

        grid.attach(Gtk.Label(label=tr('Icon auswählen:'), xalign=0), 0, 1, 1, 1)
        picker_scroller = Gtk.ScrolledWindow()
        picker_scroller.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        picker_scroller.set_min_content_height(140)
        picker_scroller.set_max_content_height(140)
        grid.attach(picker_scroller, 0, 2, 2, 1)

        flow = Gtk.FlowBox()
        flow.set_selection_mode(Gtk.SelectionMode.NONE)
        flow.set_max_children_per_line(8)
        flow.set_min_children_per_line(6)
        flow.set_row_spacing(4)
        flow.set_column_spacing(4)
        picker_scroller.add(flow)

        for emoji in ICON_PICKER_CHOICES:
            btn = Gtk.Button(label=emoji)
            btn.set_relief(Gtk.ReliefStyle.NONE)
            btn.connect("clicked", self._on_icon_picked, emoji)
            flow.add(btn)

        hint = Gtk.Label(xalign=0, label=tr('Eigenes Emoji eintippen geht auch – z. B. über die Emoji-Tastatur mit Strg+.'))
        hint.set_line_wrap(True)
        grid.attach(hint, 0, 3, 2, 1)

        grid.attach(Gtk.Label(label=tr('Name:'), xalign=0), 0, 4, 1, 1)
        self.name_entry = Gtk.Entry(text=name)
        grid.attach(self.name_entry, 1, 4, 1, 1)

        if not edit_mode:
            grid.attach(Gtk.Label(label=tr('Art:'), xalign=0), 0, 5, 1, 1)
            self.kind_combo = Gtk.ComboBoxText()
            self.kind_combo.append("ausgabe", tr('Ausgabe'))
            self.kind_combo.append("einnahme", tr('Einnahme'))
            self.kind_combo.set_active_id("ausgabe")
            grid.attach(self.kind_combo, 1, 5, 1, 1)
        else:
            self.kind_combo = None

        self.savings_check = Gtk.CheckButton(label=tr('Zählt als Sparen (keine Ausgabe in Saldo und Auswertungen)'))
        self.savings_check.set_tooltip_text(tr('Für Kategorien wie „ETF-Sparplan“ oder „Tagesgeld“: Das Geld ist nicht weg, sondern angelegt. Die Buchung senkt den Kontostand, zählt aber nicht als Ausgabe.'))
        self.savings_check.set_active(bool(is_savings))
        grid.attach(self.savings_check, 0, 6, 2, 1)

        self.show_all()

    def _on_icon_picked(self, button, emoji):
        self.icon_entry.set_text(emoji)

    def get_data(self):
        name = self.name_entry.get_text().strip()
        icon = self.icon_entry.get_text().strip() or "💶"
        if not name:
            return None
        data = {"name": name, "icon": icon, "is_savings": self.savings_check.get_active()}
        if self.kind_combo is not None:
            data["kind"] = self.kind_combo.get_active_id()
        return data


class QuickTemplatesDialog(Gtk.Dialog):
    """Liste gespeicherter Schnellbuchungs-Vorlagen: per Doppelklick oder
    "Jetzt buchen" wird daraus eine Buchung am gewählten Datum; Vorlagen lassen
    sich löschen. (Neue Vorlagen entstehen über "Als Vorlage speichern" in der
    Buchungsliste.)"""

    def __init__(self, parent, store: FinanceStore, booking_date):
        super().__init__(title=tr("Aus Vorlage buchen"), transient_for=parent, flags=0)
        self.add_buttons(Gtk.STOCK_CLOSE, Gtk.ResponseType.CLOSE)
        self.set_default_size(480, 360)
        self.store = store
        self.booking_date = booking_date
        self.booked = []

        area = self.get_content_area()
        area.set_spacing(8)
        area.set_border_width(10)
        area.pack_start(Gtk.Label(
            label=tr('Buchungsdatum: {0}').format(booking_date.strftime('%d.%m.%Y')), xalign=0),
            False, False, 0)

        # id, Name, Kategorie, Betrag
        self.model = Gtk.ListStore(int, str, str, str)
        self.view = Gtk.TreeView(model=self.model)
        for i, title in enumerate(("Name", tr('Kategorie'), tr('Betrag')), start=1):
            renderer = Gtk.CellRendererText()
            if title in ("Betrag", tr("Betrag")):
                renderer.set_property("xalign", 1.0)
            column = Gtk.TreeViewColumn(tr(title), renderer, text=i)
            column.set_resizable(True)
            if title == "Name":
                column.set_expand(True)
            self.view.append_column(column)
        self.view.connect("row-activated", lambda *a: self._book())
        scroller = Gtk.ScrolledWindow()
        scroller.set_shadow_type(Gtk.ShadowType.IN)
        scroller.add(self.view)
        area.pack_start(scroller, True, True, 0)

        self.hint = Gtk.Label(label="", xalign=0)
        self.hint.set_line_wrap(True)
        area.pack_start(self.hint, False, False, 0)

        buttons = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        area.pack_start(buttons, False, False, 0)
        book_btn = Gtk.Button(label=tr('Jetzt buchen'))
        book_btn.connect("clicked", lambda w: self._book())
        buttons.pack_start(book_btn, False, False, 0)
        delete_btn = Gtk.Button(label=tr('Vorlage löschen'))
        delete_btn.connect("clicked", lambda w: self._delete())
        buttons.pack_start(delete_btn, False, False, 0)

        self._reload()
        self.show_all()

    def _reload(self):
        self.model.clear()
        templates = self.store.list_quick_templates()
        for t in templates:
            self.model.append([t["id"], t["name"], f"{t['icon']} {t['category_name']}",
                               fmt_amount(t["amount"])])
        self.hint.set_text("" if templates else
                           tr('Noch keine Vorlagen. Wähle in der Buchungsliste eine Buchung und klicke auf „Als Vorlage speichern“.'))

    def _selected_id(self):
        model, tree_iter = self.view.get_selection().get_selected()
        return model.get_value(tree_iter, 0) if tree_iter else None

    def _book(self):
        template_id = self._selected_id()
        if template_id is None:
            return
        template = next(t for t in self.store.list_quick_templates() if t["id"] == template_id)
        self.store.book_quick_template(template_id, self.booking_date.isoformat())
        self.booked.append({"category_id": template["category_id"],
                            "date": self.booking_date.isoformat(),
                            "amount": template["amount"]})
        self.hint.set_text(tr('„{0}“ gebucht ({1}).').format(template['name'], fmt_amount(template['amount'])))

    def _delete(self):
        template_id = self._selected_id()
        if template_id is not None:
            self.store.delete_quick_template(template_id)
            self._reload()


# ---------------------------------------------------------------------------
# Konten & Umbuchungen
# ---------------------------------------------------------------------------

def _parse_date_entry(text):
    try:
        return datetime.datetime.strptime(text.strip(), "%d.%m.%Y").date()
    except ValueError:
        return datetime.date.today()


class AccountEditDialog(FormDialog):
    """Konto anlegen oder bearbeiten. Das Standardkonto nutzt das Startguthaben
    aus der Finanzplanung, hier lässt sich nur Name und Symbol ändern."""

    def __init__(self, parent, account=None):
        super().__init__(parent, tr('Konto bearbeiten') if account else tr('Konto hinzufügen'))
        self.set_default_size(380, 260)
        self.account = account
        self.is_default = bool(account and account["is_default"])
        grid = self.grid
        grid.attach(Gtk.Label(label=tr('Icon:'), xalign=0), 0, 0, 1, 1)
        self.icon_entry = Gtk.Entry(text=account["icon"] if account else "🏦")
        self.icon_entry.set_max_length(4)
        self.icon_entry.set_width_chars(4)
        self.icon_entry.set_hexpand(False)
        grid.attach(self.icon_entry, 1, 0, 1, 1)
        picker = Gtk.Box(spacing=2)
        for emoji in ["🏦", "💰", "👛", "💳", "🐷", "📈", "🏠", "🎯"]:
            btn = Gtk.Button(label=emoji, relief=Gtk.ReliefStyle.NONE)
            btn.connect("clicked", lambda w, e=emoji: self.icon_entry.set_text(e))
            picker.pack_start(btn, False, False, 0)
        grid.attach(picker, 1, 1, 1, 1)
        grid.attach(Gtk.Label(label=tr('Name:'), xalign=0), 0, 2, 1, 1)
        self.name_entry = Gtk.Entry(text=account["name"] if account else "")
        self.name_entry.set_hexpand(True)
        grid.attach(self.name_entry, 1, 2, 1, 1)
        self.amount_spin = Gtk.SpinButton(
            adjustment=Gtk.Adjustment(value=float(account["opening_amount"]) if account and not self.is_default else 0.0,
                                      lower=-1000000, upper=10000000, step_increment=10, page_increment=100),
            numeric=True, digits=2)
        iso = (account["opening_date"] if account and account["opening_date"]
               else datetime.date.today().isoformat())
        self.date_entry = Gtk.Entry(text=datetime.date.fromisoformat(iso).strftime("%d.%m.%Y"))
        if self.is_default:
            note = Gtk.Label(label=tr('Startguthaben und Stichtag des Standardkontos stehen in der Finanzplanung.'), xalign=0)
            note.set_line_wrap(True)
            note.set_max_width_chars(36)
            grid.attach(note, 0, 3, 2, 1)
        else:
            grid.attach(Gtk.Label(label=tr('Guthaben am Stichtag (€):'), xalign=0), 0, 3, 1, 1)
            grid.attach(self.amount_spin, 1, 3, 1, 1)
            grid.attach(Gtk.Label(label=tr('Stichtag (TT.MM.JJJJ):'), xalign=0), 0, 4, 1, 1)
            grid.attach(self.date_entry, 1, 4, 1, 1)
        self.show_all()

    def get_data(self):
        name = self.name_entry.get_text().strip()
        if not name:
            return None
        return {"name": name, "icon": self.icon_entry.get_text().strip() or "🏦",
                "opening_amount": self.amount_spin.get_value(),
                "opening_date": _parse_date_entry(self.date_entry.get_text()).isoformat()}


class TransferDialog(FormDialog):
    """Umbuchung zwischen zwei Konten (zählt nicht als Einnahme/Ausgabe)."""

    def __init__(self, parent, store: FinanceStore, default_date=None):
        super().__init__(parent, tr('Umbuchung'))
        self.set_default_size(380, 260)
        accounts = store.list_accounts()
        grid = self.grid
        grid.attach(Gtk.Label(label=tr('Von:'), xalign=0), 0, 0, 1, 1)
        self.from_combo = Gtk.ComboBoxText()
        grid.attach(self.from_combo, 1, 0, 1, 1)
        grid.attach(Gtk.Label(label=tr('Nach:'), xalign=0), 0, 1, 1, 1)
        self.to_combo = Gtk.ComboBoxText()
        grid.attach(self.to_combo, 1, 1, 1, 1)
        for acc in accounts:
            for combo in (self.from_combo, self.to_combo):
                combo.append(str(acc["id"]), f"{acc['icon']} {acc['name']}")
        self.from_combo.set_active(0)
        self.to_combo.set_active(1 if len(accounts) > 1 else 0)
        grid.attach(Gtk.Label(label=tr('Betrag (€):'), xalign=0), 0, 2, 1, 1)
        self.amount_spin = Gtk.SpinButton(
            adjustment=Gtk.Adjustment(value=0, lower=0, upper=1000000, step_increment=10, page_increment=100),
            numeric=True, digits=2)
        grid.attach(self.amount_spin, 1, 2, 1, 1)
        grid.attach(Gtk.Label(label=tr('Datum (TT.MM.JJJJ):'), xalign=0), 0, 3, 1, 1)
        d = default_date or datetime.date.today()
        self.date_entry = Gtk.Entry(text=d.strftime("%d.%m.%Y"))
        grid.attach(self.date_entry, 1, 3, 1, 1)
        grid.attach(Gtk.Label(label=tr('Beschreibung:'), xalign=0), 0, 4, 1, 1)
        self.description_entry = Gtk.Entry()
        self.description_entry.set_hexpand(True)
        grid.attach(self.description_entry, 1, 4, 1, 1)
        self.show_all()

    def get_data(self):
        return (_parse_date_entry(self.date_entry.get_text()).isoformat(), self.amount_spin.get_value(),
                int(self.from_combo.get_active_id()), int(self.to_combo.get_active_id()),
                self.description_entry.get_text().strip())


class AccountsDialog(Gtk.Dialog):
    """Konten verwalten und Umbuchungen erfassen."""

    def __init__(self, parent, store: FinanceStore):
        super().__init__(title=tr('Konten verwalten'), transient_for=parent, flags=0)
        self.add_buttons(Gtk.STOCK_CLOSE, Gtk.ResponseType.CLOSE)
        self.set_default_size(560, 520)
        self.store = store
        area = self.get_content_area()
        area.set_border_width(10)
        area.set_spacing(6)

        area.pack_start(Gtk.Label(label=tr('Konten'), xalign=0), False, False, 0)
        scroller = Gtk.ScrolledWindow()
        scroller.set_shadow_type(Gtk.ShadowType.IN)
        area.pack_start(scroller, True, True, 0)
        self.account_store = Gtk.ListStore(int, str, str, str)   # id, icon, name, saldo
        self.account_view = Gtk.TreeView(model=self.account_store)
        scroller.add(self.account_view)
        for i, title in enumerate((tr('Icon'), tr('Name'), tr('Saldo')), start=1):
            renderer = Gtk.CellRendererText()
            if i == 3:
                renderer.set_property("xalign", 1.0)
            col = Gtk.TreeViewColumn(title, renderer, text=i)
            col.set_expand(i == 2)
            self.account_view.append_column(col)

        row = Gtk.Box(spacing=6)
        for label, handler in ((tr('Hinzufügen'), self._on_add), (tr('Bearbeiten'), self._on_edit),
                               (tr('Löschen'), self._on_delete), (tr('Umbuchung…'), self._on_transfer)):
            btn = Gtk.Button(label=label)
            btn.connect("clicked", handler)
            row.pack_start(btn, False, False, 0)
        area.pack_start(row, False, False, 0)

        area.pack_start(Gtk.Label(label=tr('Letzte Umbuchungen'), xalign=0), False, False, 0)
        scroller2 = Gtk.ScrolledWindow()
        scroller2.set_shadow_type(Gtk.ShadowType.IN)
        area.pack_start(scroller2, True, True, 0)
        self.transfer_store = Gtk.ListStore(int, str, str, str, str)  # id, datum, von→nach, betrag, text
        self.transfer_view = Gtk.TreeView(model=self.transfer_store)
        scroller2.add(self.transfer_view)
        for i, title in enumerate((tr('Datum'), tr('Von → Nach'), tr('Betrag'), tr('Beschreibung')), start=1):
            renderer = Gtk.CellRendererText()
            if i == 3:
                renderer.set_property("xalign", 1.0)
            col = Gtk.TreeViewColumn(title, renderer, text=i)
            col.set_expand(i == 4)
            self.transfer_view.append_column(col)
        del_transfer = Gtk.Button(label=tr('Umbuchung löschen'))
        del_transfer.set_halign(Gtk.Align.START)
        del_transfer.connect("clicked", self._on_delete_transfer)
        area.pack_start(del_transfer, False, False, 0)
        self._refresh()
        self.show_all()

    def _refresh(self):
        self.account_store.clear()
        for acc in self.store.list_accounts():
            bal = self.store.get_account_balance(acc["id"])
            name = acc["name"] + (" " + tr('(Standard)') if acc["is_default"] else "")
            self.account_store.append([acc["id"], acc["icon"], name, fmt_amount(bal) if bal is not None else "–"])
        self.transfer_store.clear()
        for t in self.store.list_transfers(limit=50):
            self.transfer_store.append([
                t["id"], datetime.date.fromisoformat(t["date"]).strftime("%d.%m.%Y"),
                f"{t['from_icon']} {t['from_name']} → {t['to_icon']} {t['to_name']}",
                fmt_amount(t["amount"]), t["description"] or ""])

    def _selected_id(self, view):
        model, tree_iter = view.get_selection().get_selected()
        return model.get_value(tree_iter, 0) if tree_iter is not None else None

    def _error(self, exc):
        _run_message_dialog(self, Gtk.MessageType.WARNING, Gtk.ButtonsType.OK, tr('Konten verwalten'), tr(str(exc)))

    def _on_add(self, widget):
        dialog = AccountEditDialog(self)
        if dialog.run() == Gtk.ResponseType.OK:
            data = dialog.get_data()
            if data:
                try:
                    self.store.add_account(data["name"], data["icon"], data["opening_amount"], data["opening_date"])
                except ValueError as exc:
                    self._error(exc)
        dialog.destroy()
        self._refresh()

    def _on_edit(self, widget):
        acc_id = self._selected_id(self.account_view)
        if acc_id is None:
            return
        dialog = AccountEditDialog(self, self.store.get_account(acc_id))
        if dialog.run() == Gtk.ResponseType.OK:
            data = dialog.get_data()
            if data:
                try:
                    self.store.update_account(acc_id, data["name"], data["icon"],
                                              data["opening_amount"], data["opening_date"])
                except ValueError as exc:
                    self._error(exc)
        dialog.destroy()
        self._refresh()

    def _on_delete(self, widget):
        acc_id = self._selected_id(self.account_view)
        if acc_id is None:
            return
        try:
            self.store.delete_account(acc_id)
        except ValueError as exc:
            self._error(exc)
        self._refresh()

    def _on_transfer(self, widget):
        if len(self.store.list_accounts()) < 2:
            _run_message_dialog(self, Gtk.MessageType.INFO, Gtk.ButtonsType.OK, tr('Umbuchung'),
                                tr('Für eine Umbuchung brauchst du mindestens zwei Konten.'))
            return
        dialog = TransferDialog(self, self.store)
        if dialog.run() == Gtk.ResponseType.OK:
            try:
                self.store.add_transfer(*dialog.get_data())
            except ValueError as exc:
                self._error(exc)
        dialog.destroy()
        self._refresh()

    def _on_delete_transfer(self, widget):
        t_id = self._selected_id(self.transfer_view)
        if t_id is not None:
            self.store.delete_transfer(t_id)
            self._refresh()


class ImportReviewDialog(Gtk.Dialog):
    """Zeigt die zuletzt aus der Inbox importierten Buchungen; mögliche Duplikate
    sind markiert und lassen sich hier direkt löschen."""

    def __init__(self, parent, store: FinanceStore, ids, duplicate_ids):
        super().__init__(title=tr('Importierte Buchungen'), transient_for=parent, flags=0)
        self.add_buttons(Gtk.STOCK_CLOSE, Gtk.ResponseType.CLOSE)
        self.set_default_size(640, 420)
        self.store = store
        self.ids = list(ids)
        self.duplicate_ids = set(duplicate_ids)
        self.deleted = 0
        area = self.get_content_area()
        area.set_border_width(10)
        area.set_spacing(6)
        hint = Gtk.Label(label=tr('Markierte Zeilen haben am selben Tag einen anderen Eintrag mit demselben Betrag – mögliche Duplikate. Wähle Buchungen aus und lösche sie, wenn sie doppelt sind.'), xalign=0)
        hint.set_line_wrap(True)
        hint.set_max_width_chars(60)
        area.pack_start(hint, False, False, 0)
        scroller = Gtk.ScrolledWindow()
        scroller.set_shadow_type(Gtk.ShadowType.IN)
        area.pack_start(scroller, True, True, 0)
        self.list_store = Gtk.ListStore(int, str, str, str, str, str)  # id, datum, kategorie, text, betrag, hinweis
        self.view = Gtk.TreeView(model=self.list_store)
        self.view.get_selection().set_mode(Gtk.SelectionMode.MULTIPLE)
        scroller.add(self.view)
        for i, title in enumerate((tr('Datum'), tr('Kategorie'), tr('Beschreibung'), tr('Betrag'), tr('Hinweis')), start=1):
            renderer = Gtk.CellRendererText()
            if i == 4:
                renderer.set_property("xalign", 1.0)
            col = Gtk.TreeViewColumn(title, renderer, text=i)
            col.set_expand(i == 3)
            self.view.append_column(col)
        delete = Gtk.Button(label=tr('Ausgewählte löschen'))
        delete.set_halign(Gtk.Align.START)
        delete.connect("clicked", self._on_delete)
        area.pack_start(delete, False, False, 0)
        self._refresh()
        self.show_all()

    def _refresh(self):
        self.list_store.clear()
        cats = {c["id"]: c for c in self.store.list_categories()}
        for tx_id in self.ids:
            t = self.store.get_transaction(tx_id)
            if t is None:
                continue
            cat = cats.get(t["category_id"])
            self.list_store.append([
                t["id"], datetime.date.fromisoformat(t["date"]).strftime("%d.%m.%Y"),
                f"{cat['icon']} {cat['name']}" if cat else "", t["description"] or "",
                fmt_amount(t["amount"]),
                tr('Mögliches Duplikat') if t["id"] in self.duplicate_ids else ""])

    def _on_delete(self, widget):
        model, paths = self.view.get_selection().get_selected_rows()
        ids = [model[p][0] for p in paths]
        for tx_id in ids:
            self.store.delete_transaction(tx_id)
            self.deleted += 1
        self.ids = [i for i in self.ids if i not in ids]
        self._refresh()


class RulesPreviewDialog(Gtk.Dialog):
    """Vorschau: welche Buchungen die Kategorie-Regeln neu zuordnen würden."""

    def __init__(self, parent, preview):
        super().__init__(title=tr('Regeln anwenden – Vorschau'), transient_for=parent, flags=0)
        self.add_buttons(Gtk.STOCK_CANCEL, Gtk.ResponseType.CANCEL,
                         tr('Jetzt zuordnen'), Gtk.ResponseType.OK)
        self.set_default_size(640, 400)
        area = self.get_content_area()
        area.set_border_width(10)
        area.set_spacing(6)
        hint = Gtk.Label(label=tr('{0} Buchung(en) in „Sonstige …“-Kategorien würden einer anderen Kategorie zugeordnet. Alle anderen Buchungen bleiben unverändert.').format(len(preview)), xalign=0)
        hint.set_line_wrap(True)
        hint.set_max_width_chars(60)
        area.pack_start(hint, False, False, 0)
        scroller = Gtk.ScrolledWindow()
        scroller.set_shadow_type(Gtk.ShadowType.IN)
        area.pack_start(scroller, True, True, 0)
        store = Gtk.ListStore(str, str, str, str)
        for p in preview:
            store.append([datetime.date.fromisoformat(p["date"]).strftime("%d.%m.%Y"),
                          p["description"], fmt_amount(p["amount"]), f"{p['from_name']} → {p['to_name']}"])
        view = Gtk.TreeView(model=store)
        for i, title in enumerate((tr('Datum'), tr('Beschreibung'), tr('Betrag'), tr('Kategorie'))):
            renderer = Gtk.CellRendererText()
            if i == 2:
                renderer.set_property("xalign", 1.0)
            col = Gtk.TreeViewColumn(title, renderer, text=i)
            col.set_expand(i in (1, 3))
            view.append_column(col)
        scroller.add(view)
        self.show_all()


class DuplicatesDialog(Gtk.Dialog):
    """Findet Buchungen mit gleichem Datum, Betrag und gleicher Beschreibung."""

    def __init__(self, parent, store: FinanceStore):
        super().__init__(title=tr('Doppelte Buchungen'), transient_for=parent, flags=0)
        self.add_buttons(Gtk.STOCK_CLOSE, Gtk.ResponseType.CLOSE)
        self.set_default_size(680, 440)
        self.store = store
        self.deleted = 0
        area = self.get_content_area()
        area.set_border_width(10)
        area.set_spacing(6)
        self.hint = Gtk.Label(xalign=0)
        self.hint.set_line_wrap(True)
        self.hint.set_max_width_chars(70)
        area.pack_start(self.hint, False, False, 0)
        scroller = Gtk.ScrolledWindow()
        scroller.set_shadow_type(Gtk.ShadowType.IN)
        area.pack_start(scroller, True, True, 0)
        self.list_store = Gtk.ListStore(int, str, str, str, str, str)  # id, Datum, Beschreibung, Betrag, Kategorie, Gruppe
        self.view = Gtk.TreeView(model=self.list_store)
        for i, title in enumerate((tr('Datum'), tr('Beschreibung'), tr('Betrag'), tr('Kategorie'), tr('Gruppe')), start=1):
            renderer = Gtk.CellRendererText()
            if i == 3:
                renderer.set_property("xalign", 1.0)
            col = Gtk.TreeViewColumn(title, renderer, text=i)
            col.set_expand(i == 2)
            self.view.append_column(col)
        scroller.add(self.view)
        delete = Gtk.Button(label=tr('Diese Buchung löschen'))
        delete.set_halign(Gtk.Align.START)
        delete.connect("clicked", self._on_delete)
        area.pack_start(delete, False, False, 0)
        self._refresh()
        self.show_all()

    def _refresh(self):
        self.list_store.clear()
        groups = self.store.find_duplicate_groups()
        for n, g in enumerate(groups, start=1):
            for r in g["rows"]:
                self.list_store.append([
                    r["id"], datetime.date.fromisoformat(g["date"]).strftime("%d.%m.%Y"),
                    r["description"] or "", fmt_amount(g["amount"]),
                    f"{r['icon']} {r['category_name']}", f"#{n}"])
        if groups:
            self.hint.set_text(tr('{0} Gruppe(n) mit gleichem Datum, Betrag und gleicher Beschreibung. Markiere die überzählige Buchung einer Gruppe und lösche sie – nicht jede Wiederholung ist ein Fehler (z. B. zweimal derselbe Einkauf).').format(len(groups)))
        else:
            self.hint.set_text(tr('Keine doppelten Buchungen gefunden.'))

    def _on_delete(self, widget):
        model, tree_iter = self.view.get_selection().get_selected()
        if tree_iter is None:
            return
        self.store.delete_transaction(model[tree_iter][0])
        self.deleted += 1
        self._refresh()


class FreibetragDialog(Gtk.Dialog):
    """Freistellungsaufträge und verbrauchten Freibetrag je Depot und Jahr pflegen."""

    def __init__(self, parent, store: FinanceStore, year):
        super().__init__(title=tr('Freibetrag verwalten'), transient_for=parent, flags=0)
        self.add_buttons(Gtk.STOCK_CANCEL, Gtk.ResponseType.CANCEL, Gtk.STOCK_SAVE, Gtk.ResponseType.OK)
        self.set_default_size(560, 380)
        self.store = store
        self.year = year
        self._cache = {}   # Jahr -> [[name, allowance, used], ...] (noch nicht gespeichert)
        area = self.get_content_area()
        area.set_border_width(10)
        area.set_spacing(6)
        top = Gtk.Box(spacing=8)
        area.pack_start(top, False, False, 0)
        top.pack_start(Gtk.Label(label=tr('Jahr:')), False, False, 0)
        self.year_spin = Gtk.SpinButton(
            adjustment=Gtk.Adjustment(value=year, lower=2000, upper=2100, step_increment=1, page_increment=5),
            numeric=True)
        self.year_spin.connect("value-changed", self._on_year_changed)
        top.pack_start(self.year_spin, False, False, 0)
        hint = Gtk.Label(label=tr('Je Zeile ein Depot bzw. eine Bank: Freistellungsauftrag und bereits verbrauchter Betrag laut Steuerbescheinigung. Zellen per Doppelklick bearbeiten.'), xalign=0)
        hint.set_line_wrap(True)
        hint.set_max_width_chars(60)
        area.pack_start(hint, False, False, 0)
        scroller = Gtk.ScrolledWindow()
        scroller.set_shadow_type(Gtk.ShadowType.IN)
        area.pack_start(scroller, True, True, 0)
        self.list_store = Gtk.ListStore(str, float, float)
        self.view = Gtk.TreeView(model=self.list_store)
        for i, title in enumerate((tr('Depot / Bank'), tr('Freistellungsauftrag (€)'), tr('Verbraucht (€)'))):
            renderer = Gtk.CellRendererText()
            renderer.set_property("editable", True)
            if i:
                renderer.set_property("xalign", 1.0)
            renderer.connect("edited", self._on_cell_edited, i)
            col = Gtk.TreeViewColumn(title, renderer)
            col.set_cell_data_func(renderer, self._render_cell, i)
            col.set_expand(i == 0)
            self.view.append_column(col)
        scroller.add(self.view)
        btns = Gtk.Box(spacing=6)
        area.pack_start(btns, False, False, 0)
        add = Gtk.Button(label=tr('Zeile hinzufügen'))
        add.connect("clicked", self._on_add)
        btns.pack_start(add, False, False, 0)
        remove = Gtk.Button(label=tr('Zeile entfernen'))
        remove.connect("clicked", self._on_remove)
        btns.pack_start(remove, False, False, 0)
        self.total_label = Gtk.Label(xalign=1.0)
        btns.pack_end(self.total_label, False, False, 0)
        self._load(year)
        self.show_all()

    @staticmethod
    def _render_cell(column, cell, model, tree_iter, index):
        value = model[tree_iter][index]
        cell.set_property("text", value if index == 0 else fmt_amount(value))

    def _load(self, year):
        self.year = year
        self.list_store.clear()
        rows = self._cache.get(year)
        if rows is None:
            rows = [[d["name"], d["allowance"], d["used"]] for d in self.store.get_freibetrag(year)["depots"]]
        for r in rows:
            self.list_store.append(r)
        self._update_total()

    def _stash(self):
        self._cache[self.year] = [list(r) for r in self.list_store]

    def _on_year_changed(self, spin):
        self._stash()
        self._load(int(spin.get_value()))

    def _on_cell_edited(self, renderer, path, new_text, index):
        if index == 0:
            self.list_store[path][0] = new_text.strip() or tr('Depot')
        else:
            try:
                value = float(new_text.replace("€", "").replace(".", "").replace(",", ".").strip()
                              if "," in new_text else new_text.replace("€", "").strip())
            except ValueError:
                return
            self.list_store[path][index] = max(0.0, value)
        self._update_total()

    def _on_add(self, widget):
        self.list_store.append([tr('Depot {0}').format(len(self.list_store) + 1), 1000.0 if not len(self.list_store) else 0.0, 0.0])
        self._update_total()

    def _on_remove(self, widget):
        model, tree_iter = self.view.get_selection().get_selected()
        if tree_iter is not None:
            model.remove(tree_iter)
            self._update_total()

    def _update_total(self):
        total = sum(r[1] for r in self.list_store)
        used = sum(min(r[2], r[1]) for r in self.list_store)
        self.total_label.set_text(tr('Gesamt {0} · frei {1}').format(fmt_amount(total), fmt_amount(total - used)))

    def save(self):
        self._stash()
        for year, rows in self._cache.items():
            self.store.set_freibetrag(year, [{"name": r[0], "allowance": r[1], "used": r[2]} for r in rows])


class BackupsDialog(Gtk.Dialog):
    """Datenbank-Sicherungen ansehen, Aufbewahrung festlegen, eine wiederherstellen."""

    def __init__(self, parent, store: FinanceStore):
        super().__init__(title=tr('Sicherungen verwalten'), transient_for=parent, flags=0)
        self.add_buttons(Gtk.STOCK_CLOSE, Gtk.ResponseType.CLOSE)
        self.set_default_size(620, 440)
        self.store = store
        self.restored = False
        area = self.get_content_area()
        area.set_border_width(10)
        area.set_spacing(6)
        keep_row = Gtk.Box(spacing=8)
        keep_row.pack_start(Gtk.Label(label=tr('Tägliche Sicherungen behalten:')), False, False, 0)
        self.keep_spin = Gtk.SpinButton(
            adjustment=Gtk.Adjustment(value=store.get_backup_keep(), lower=3, upper=90,
                                       step_increment=1, page_increment=7), numeric=True)
        self.keep_spin.connect("value-changed", self._on_keep_changed)
        keep_row.pack_start(self.keep_spin, False, False, 0)
        keep_row.pack_start(_help_button(
            tr('Beim ersten Start eines Tages legt Plutos eine Kopie der Datenbank an. Es bleiben die letzten N dieser täglichen Sicherungen erhalten (3–90). Sicherungen mit Zusatz wie „vor-Update“ oder „vor-Wiederherstellung“ werden getrennt gezählt; davon bleiben die letzten 5.')),
            False, False, 0)
        area.pack_start(keep_row, False, False, 0)
        scroller = Gtk.ScrolledWindow()
        scroller.set_shadow_type(Gtk.ShadowType.IN)
        area.pack_start(scroller, True, True, 0)
        self.list_store = Gtk.ListStore(str, str, str, str)  # Pfad, Zeitpunkt, Größe, Art
        self.view = Gtk.TreeView(model=self.list_store)
        for i, title in enumerate((tr('Zeitpunkt'), tr('Größe'), tr('Art')), start=1):
            renderer = Gtk.CellRendererText()
            if i == 2:
                renderer.set_property("xalign", 1.0)
            col = Gtk.TreeViewColumn(title, renderer, text=i)
            col.set_expand(i == 3)
            self.view.append_column(col)
        scroller.add(self.view)
        self.folder_label = Gtk.Label(label=tr('Ordner: {0}').format(store.backup_dir), xalign=0)
        self.folder_label.set_line_wrap(True)
        self.folder_label.set_selectable(True)
        area.pack_start(self.folder_label, False, False, 0)
        restore = Gtk.Button(label=tr('Diese Sicherung wiederherstellen…'))
        restore.set_halign(Gtk.Align.START)
        restore.connect("clicked", self._on_restore)
        area.pack_start(restore, False, False, 0)
        self._refresh()
        self.show_all()

    def _refresh(self):
        self.list_store.clear()
        for b in self.store.list_db_backups():
            size = f"{b['size'] / 1024:,.0f} KB".replace(",", ".")
            self.list_store.append([str(b["path"]), b["mtime"].strftime("%d.%m.%Y %H:%M:%S"), size,
                                    b["label"] or tr('täglich (automatisch)')])

    def _on_keep_changed(self, spin):
        self.store.set_backup_keep(int(spin.get_value()))

    def _on_restore(self, widget):
        model, tree_iter = self.view.get_selection().get_selected()
        if tree_iter is None:
            _run_message_dialog(self, Gtk.MessageType.INFO, Gtk.ButtonsType.OK,
                                tr('Bitte zuerst eine Sicherung markieren.'))
            return
        path, when = model[tree_iter][0], model[tree_iter][1]
        if _run_message_dialog(
                self, Gtk.MessageType.WARNING, Gtk.ButtonsType.OK_CANCEL,
                tr('Sicherung vom {0} wiederherstellen?').format(when),
                tr('Alle aktuellen Daten werden durch den Stand der Sicherung ersetzt. Vorher legt Plutos automatisch eine Sicherung des jetzigen Stands an („vor-Wiederherstellung“).')) != Gtk.ResponseType.OK:
            return
        try:
            self.store.restore_db_backup(path)
        except ValueError as exc:
            _run_message_dialog(self, Gtk.MessageType.ERROR, Gtk.ButtonsType.OK,
                                tr('Wiederherstellung fehlgeschlagen.'), str(exc))
            return
        self.restored = True
        self._refresh()
        self.response(Gtk.ResponseType.CLOSE)


def main():
    win = MainWindow()
    win.show_all()
    Gtk.main()


if __name__ == "__main__":
    main()
