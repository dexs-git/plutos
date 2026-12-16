"""Wie ui_smoke_qt.py, für die GTK-Oberfläche (braucht PyGObject und einen X-Server, z. B. xvfb)."""
import datetime
import os
import sys
import tempfile
from pathlib import Path

home = tempfile.mkdtemp(prefix="plutos-smoke-")
for var in ("HOME", "XDG_DATA_HOME"):
    os.environ[var] = home
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "gtk"))
sys.argv = ["plutos"]

import faulthandler  # noqa: E402
faulthandler.dump_traceback_later(120, exit=True)
import main as app_main  # noqa: E402
from gi.repository import Gtk  # noqa: E402

win = app_main.MainWindow()
# Kein Netzwerk im Test: Ein gefundenes Update öffnet einen modalen Dialog und würde die Schleife blockieren.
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
# Historie für Auffälligkeiten, kommende Buchungen, Duplikate, ETF-Pläne, Freibetrag, gespeicherte Suche
for back in range(1, 5):
    d = (today.replace(day=1) - datetime.timedelta(days=30 * back)).replace(day=5)
    store.add_transaction(d.isoformat(), -40.0, expense, "Alltag")
store.add_transaction(today.isoformat(), -400.0, expense, "Ausreißer")
store.add_transaction((today + datetime.timedelta(days=5)).isoformat(), -2500.0, expense, "Große Rechnung")
store.add_transaction((today + datetime.timedelta(days=12)).isoformat(), 2400.0, income, "Gehalt")
for _ in range(2):
    store.add_transaction((today - datetime.timedelta(days=3)).isoformat(), -9.9, expense, "Doppelt")
store.add_etf_plan("Plan A", 100.0, 6.0, today.isoformat(), 10)
store.add_etf_plan("Plan B", 250.0, 5.0, today.isoformat(), 15, annual_increase_percent=2.0)
store.set_freibetrag(today.year, [{"name": "Broker", "allowance": 800, "used": 120}, {"name": "Bank", "allowance": 200, "used": 0}])
store.save_search("Alltag", {"text": "Alltag", "period": "alle"})
store.set_budget_carryover(True)
goal = store.add_goal("Notgroschen", 3000.0, None)
store.add_contribution(goal, today.isoformat(), 100.0, create_transaction=True, goal_name="Notgroschen")
win.show_all()


def pump():
    while Gtk.events_pending():
        Gtk.main_iteration()


def walk():
    for key in win.page_keys:
        win.stack.set_visible_child_name(key)
        pump()


walk()
win.payday_spin.set_value(15)
win.period_combo.set_active_id("cycle")
walk()
win.period_combo.set_active_id("calendar")
walk()


# -- neue Abschnitte -------------------------------------------------------------
win._refresh_dashboard()
win.stats_view_combo.set_active_id("vermoegen")
pump()
win.wealth_forecast_check.set_active(True)
win.wealth_months_combo.set_active_id("24")
pump()
assert win._wealth_view[0] and len(win._wealth_view[1]) == 2, "Vermögensverlauf leer"
win.stats_view_combo.set_active_id("trend")
win.trend_prev_check.set_active(True)
pump()
assert "prev_expense" in win._trend_data[0]
win.upcoming_days_combo.set_active_id("90")
pump()
assert len(win.upcoming_store) >= 2, "Kommende Buchungen leer"
win.budget_carry_check.set_active(False)
win.budget_carry_check.set_active(True)
win._refresh_budgets_tab()
win._reload_saved_searches()
win.saved_search_combo.set_active_id("Alltag")
pump()
assert win.search_text.get_text() == "Alltag" and len(win.search_store) >= 4
# „Suche speichern…“ öffnet einen modalen Dialog; hier nur Speichern/Laden der Filter prüfen
win.store.save_search("Test", win._current_search_filters())
win._reload_saved_searches(select="Test")
win._refresh_etf_plan_compare()
for check in win._etf_cmp_checks.values():
    check.set_active(True)
win.etf_cmp_real_check.set_active(True)
pump()
assert len(win.etf_cmp_store) == 2 and len(win._etf_cmp_view[1]) == 2
win.etf_real_check.set_active(True)
win._on_calculate_etf(None)
win._fill_etf_result_table()
win._on_apply_freibetrag(None)
assert win.etf_pauschbetrag_spin.get_value() == 880
win._refresh_freibetrag()
win._reload_everything()
walk()

# Dialoge nur bauen (nie run(): modale Dialoge würden den Test blockieren)
dialogs = [app_main.DuplicatesDialog(win, store), app_main.BackupsDialog(win, store),
           app_main.FreibetragDialog(win, store, today.year),
           app_main.RulesPreviewDialog(win, [{"date": today.isoformat(), "description": "x", "amount": -1.0,
                                              "from_name": "Sonstige Ausgaben", "to_name": "Lebensmittel"}]),
           app_main.CategoryRulesDialog(win, store)]
assert len(dialogs[0].list_store) == 2
pump()
for d in dialogs:
    d.destroy()
# Statusdatei für Kurzbefehle: mit Sync-Ordner entstehen status.json/status.html
win.sync_cfg.sync_dir = str(Path(home) / "sync")
win._refresh_status(force=True)
_status = Path(home) / "sync" / "status" / "status.json"
assert _status.exists() and (_status.parent / "status.html").exists(), "Statusdatei fehlt"
import json as _json  # noqa: E402
assert "saldo" in _json.loads(_status.read_text(encoding="utf-8"))
win.destroy()
print("SMOKE-OK")
