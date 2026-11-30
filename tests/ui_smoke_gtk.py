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
win.destroy()
print("SMOKE-OK")
