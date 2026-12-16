"""Startet die Qt-Oberfläche ohne Bildschirm, füllt sie mit Beispieldaten und
öffnet jeden Tab – fängt Abstürze durch fehlende Importe/Dateien ab.
Wird von tests/test_ui_smoke.py als eigener Prozess gestartet."""
import datetime
import os
import sys
import tempfile
from pathlib import Path

home = tempfile.mkdtemp(prefix="plutos-smoke-")
for var in ("HOME", "USERPROFILE", "XDG_DATA_HOME", "APPDATA", "LOCALAPPDATA"):
    os.environ[var] = home
os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "qt"))
sys.argv = ["plutos"]

import main as app_main  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
win = app_main.MainWindow()
win.sync_cfg.check_updates = False
app_main.update_check.fetch_latest = lambda *a, **k: None
store = win.store
today = datetime.date.today()
cats = store.list_categories()
expense = next(c["id"] for c in cats if c["kind"] == "ausgabe")
income = next(c["id"] for c in cats if c["kind"] == "einnahme")
store.set_starting_balance(1500.0, (today - datetime.timedelta(days=60)).isoformat())
for i in range(1, 50, 4):
    store.add_transaction((today - datetime.timedelta(days=i)).isoformat(), -17.5, expense, "Test")
store.add_transaction((today - datetime.timedelta(days=10)).isoformat(), 2400.0, income, "Gehalt")
goal = store.add_goal("Notgroschen", 3000.0, None)
store.add_contribution(goal, today.isoformat(), 100.0, create_transaction=True, goal_name="Notgroschen")
# Zusätzliche Daten für die neuen Abschnitte: Historie (Auffälligkeiten, Vermögen),
# kommende Buchungen mit Minus, Duplikat, ETF-Pläne, Freibetrag, gespeicherte Suche, Regeln.
fun = next(c["id"] for c in cats if c["name"] == "Freizeit")
other = next(c["id"] for c in cats if c["name"] == "Sonstige Ausgaben")
for back in range(1, 6):
    first = datetime.date(today.year, today.month, 1)
    for _ in range(back):
        first = (first - datetime.timedelta(days=1)).replace(day=1)
    store.add_transaction(first.replace(day=9).isoformat(), -60.0, fun, "Kino")
store.add_transaction(today.replace(day=1).isoformat(), -400.0, fun, "Konzert")
store.add_transaction((today + datetime.timedelta(days=5)).isoformat(), -5000.0, expense, "Große Rechnung")
store.add_transaction((today - datetime.timedelta(days=3)).isoformat(), -9.99, other, "REWE Markt")
store.add_transaction((today - datetime.timedelta(days=3)).isoformat(), -9.99, other, "REWE Markt")
store.add_category_rule("rewe", expense)
store.add_etf_plan("Klein", 100.0, 5.0, today.isoformat(), 10)
store.add_etf_plan("Groß", 300.0, 6.0, today.isoformat(), 15, annual_increase_percent=2.0)
store.set_freibetrag(today.year, [{"name": "Broker", "allowance": 800, "used": 120.5},
                                  {"name": "Bank", "allowance": 200, "used": 0}])
store.save_search("Konzerte", {"text": "konzert", "period": "alle"})
store.set_budget_carryover(True)
store.set_budget(fun, (today - datetime.timedelta(days=100)).strftime("%Y-%m"), 100.0)
store.create_db_backup(force=True, label="smoke")
win.resize(1300, 900)
win.show()


def walk():
    for key in win.tab_index:
        win._go_to(key)
        app.processEvents()


walk()

# neue Abschnitte befüllen
win._refresh_dashboard()
win._refresh_upcoming()
win.upcoming_days_combo.setCurrentIndex(3)
win.stats_view_combo.setCurrentIndex(win.stats_view_combo.findData("vermoegen"))
win.wealth_forecast_check.setChecked(True)
win.wealth_months_combo.setCurrentIndex(2)
win.trend_prev_check.setChecked(True)
win._refresh_stats()
win.budget_carry_check.setChecked(False)
win.budget_carry_check.setChecked(True)
win._reload_saved_searches()
win._apply_search_filters(store.list_saved_searches()[0]["filters"])
win._on_saved_search_chosen(win.saved_search_combo.findData("Konzerte"))
win._refresh_etf_plan_selector()
win._refresh_etf_comparison()
for box_id, box in win._etf_cmp_checks:
    box.setChecked(True)
win.etf_cmp_real_check.setChecked(True)
win.etf_real_check.setChecked(True)
win._refresh_freibetrag()
win._on_apply_freibetrag()
assert win.etf_pauschbetrag_spin.value() == 879.0, win.etf_pauschbetrag_spin.value()
assert win.etf_cmp_table.rowCount() == 2
assert win.upcoming_table.rowCount() >= 1
assert win.wealth_chart.series, "Vermögensdiagramm leer"
assert "Konzerte" in [win.saved_search_combo.itemText(i) for i in range(win.saved_search_combo.count())]
app.processEvents()

# neue Dialoge einmal bauen (ohne exec, damit nichts blockiert)
import dialogs  # noqa: E402
built = [dialogs.ApplyRulesDialog(win, store), dialogs.DuplicatesDialog(win, store),
         dialogs.BackupsDialog(win, store), dialogs.FreibetragDialog(win, store)]
assert built[0].changes and built[1].table.rowCount() == 2 and built[2].table.rowCount() >= 1
rules_dialog = dialogs.CategoryRulesDialog(win, store)
for dlg in built + [rules_dialog]:
    dlg.show()
    app.processEvents()
    dlg.close()
if os.environ.get("PLUTOS_SMOKE_SHOTS"):
    shots = Path(os.environ["PLUTOS_SMOKE_SHOTS"])
    shots.mkdir(parents=True, exist_ok=True)
    win.resize(1300, 1000)
    for key in ("overview", "planning", "budgets", "search", "etf", "export"):
        win._go_to(key)
        app.processEvents()
        win.grab().save(str(shots / f"{key}.png"))
    for dlg in built:
        dlg.show()
        app.processEvents()
        dlg.grab().save(str(shots / f"dlg_{type(dlg).__name__}.png"))
        dlg.close()
    for name, widget in (("upcoming", win.upcoming_table.parentWidget()),
                         ("freibetrag", win.freibetrag_label.parentWidget()),
                         ("etf_compare", win.etf_cmp_table.parentWidget()),
                         ("etf_results", win.etf_result_table.parentWidget())):
        widget.grab().save(str(shots / f"part_{name}.png"))
    win._go_to("overview")
    win.dashboard_scroll.verticalScrollBar().setValue(10_000)
    app.processEvents()
    win.grab().save(str(shots / "overview_bottom.png"))
    win._go_to("stats")
    for view in ("vermoegen", "trend"):
        win.stats_view_combo.setCurrentIndex(win.stats_view_combo.findData(view))
        app.processEvents()
        win.grab().save(str(shots / f"stats_{view}.png"))

win.payday_spin.setValue(15)
win.period_combo.setCurrentIndex(1)
walk()
win.period_combo.setCurrentIndex(0)
walk()
# Statusdatei für Kurzbefehle: mit Sync-Ordner entstehen status.json/status.html
win.sync_cfg.sync_dir = str(Path(home) / "sync")
win._refresh_status(force=True)
_status = Path(home) / "sync" / "status" / "status.json"
assert _status.exists() and (_status.parent / "status.html").exists(), "Statusdatei fehlt"
import json as _json  # noqa: E402
assert "saldo" in _json.loads(_status.read_text(encoding="utf-8"))
win.close()
print("SMOKE-OK")
