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
win.resize(1300, 900)
win.show()


def walk():
    for key in win.tab_index:
        win._go_to(key)
        app.processEvents()


walk()
win.payday_spin.setValue(15)
win.period_combo.setCurrentIndex(1)
walk()
win.period_combo.setCurrentIndex(0)
walk()
win.close()
print("SMOKE-OK")
