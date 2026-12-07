"""Tests: Vermögensverlauf, Auffälligkeiten, Vorschau, Budget-Übertrag, gespeicherte
Suchen, Regeln auf Bestand, Duplikate, Backups verwalten, Plan-Vergleich, Freibetrag."""
import datetime
import sqlite3

import pytest

from test_db import store, _cat  # noqa: F401

TODAY = datetime.date(2026, 6, 15)


def _month(offset):
    d = TODAY.replace(day=1)
    year, mon = d.year, d.month + offset
    while mon < 1:
        mon += 12
        year -= 1
    return datetime.date(year, mon, 1)


# -- Vermögensverlauf ------------------------------------------------------------

def test_wealth_history_needs_starting_balance(store):
    assert store.wealth_history(6, today=TODAY) is None


def test_wealth_history_points_and_forecast(store):
    inc = _cat(store, "Gehalt", "einnahme")
    out = _cat(store, "Miete")
    store.set_starting_balance(1000.0, "2026-01-01")
    for m in range(1, 7):
        store.add_transaction(f"2026-{m:02d}-02", 2000.0, inc, "Gehalt")
        store.add_transaction(f"2026-{m:02d}-03", -1500.0, out, "Miete")
    h = store.wealth_history(6, today=TODAY, forecast_months=3)
    totals = [p["total"] for p in h["points"]]
    assert totals == [1500.0, 2000.0, 2500.0, 3000.0, 3500.0, 4000.0]
    assert h["points"][-1]["date"] == TODAY.isoformat()
    assert h["change"] == 2500.0
    assert len(h["forecast"]) == 4 and h["forecast"][0]["month"] == "2026-06"


def test_wealth_history_skips_months_before_start_and_counts_other_accounts(store):
    store.set_starting_balance(500.0, "2026-05-01")
    acc = store.add_account("Tagesgeld", "🏦", opening_amount=200.0, opening_date="2026-05-01")
    h = store.wealth_history(6, today=TODAY)
    assert [p["month"] for p in h["points"]] == ["2026-05", "2026-06"]
    assert h["points"][-1]["total"] == 700.0 and acc


# -- Auffälligkeiten und Vorjahr ------------------------------------------------------

def test_spending_anomalies(store):
    fun = _cat(store, "Freizeit")
    food = _cat(store, "Lebensmittel")
    new = _cat(store, "Neukauf")
    for back in range(1, 5):
        d = _month(-back)
        store.add_transaction(d.replace(day=5).isoformat(), -100.0, fun, "x")
        store.add_transaction(d.replace(day=6).isoformat(), -300.0, food, "x")
    cur = _month(0)
    store.add_transaction(cur.replace(day=4).isoformat(), -250.0, fun, "Konzert")   # 2,5-fach
    store.add_transaction(cur.replace(day=5).isoformat(), -310.0, food, "Essen")    # normal
    store.add_transaction(cur.replace(day=6).isoformat(), -400.0, new, "Neu")       # neu
    res = store.spending_anomalies("2026-06")
    names = {a["category_name"]: a for a in res}
    assert set(names) == {"Freizeit", "Neukauf"}
    assert names["Freizeit"]["average"] == 100.0 and names["Freizeit"]["ratio"] == pytest.approx(2.5)
    assert names["Neukauf"]["new"] is True
    assert res[0]["category_name"] == "Neukauf"  # größte Abweichung zuerst


def test_spending_anomalies_needs_history_and_ignores_savings(store):
    food = _cat(store, "Lebensmittel")
    store.add_transaction(_month(-1).replace(day=5).isoformat(), -50.0, food, "a")
    store.add_transaction(_month(0).replace(day=5).isoformat(), -500.0, food, "b")
    assert store.spending_anomalies("2026-06") == []   # zu wenig Verlauf
    sav = store.add_category("Rücklage", "ausgabe", is_savings=True)
    for back in range(1, 5):
        store.add_transaction(_month(-back).replace(day=5).isoformat(), -10.0, sav, "s")
    store.add_transaction(_month(0).replace(day=5).isoformat(), -900.0, sav, "s")
    assert all(a["category_name"] != "Rücklage" for a in store.spending_anomalies("2026-06"))


def test_trend_prev_year(store):
    food = _cat(store, "Lebensmittel")
    store.add_transaction("2025-06-10", -80.0, food, "a")
    store.add_transaction("2026-06-10", -120.0, food, "b")
    t = store.monthly_trend_prev_year(2, "2026-06")
    assert t[-1]["expense"] == 120.0 and t[-1]["prev_expense"] == 80.0
    assert t[0]["month"] == "2026-05" and t[0]["prev_expense"] == 0.0


# -- Vorschau kommender Buchungen ------------------------------------------------------

def test_upcoming_bookings_running_balance(store):
    inc = _cat(store, "Gehalt", "einnahme")
    out = _cat(store, "Miete")
    assert store.upcoming_bookings(30, today=TODAY) is None
    store.set_starting_balance(200.0, "2026-06-01")
    store.add_transaction("2026-06-20", -500.0, out, "Miete")
    store.add_transaction("2026-06-28", 2000.0, inc, "Gehalt")
    store.add_transaction("2026-08-01", -9.0, out, "zu spät")
    r = store.upcoming_bookings(30, today=TODAY)
    assert r["start_balance"] == 200.0
    assert [i["balance"] for i in r["items"]] == [-300.0, 1700.0]
    assert r["lowest"] == {"date": "2026-06-20", "balance": -300.0}
    assert r["first_negative"]["date"] == "2026-06-20"
    assert r["end_balance"] == 1700.0


def test_upcoming_bookings_includes_recurring_and_marks_savings(store):
    out = _cat(store, "Streaming")
    sav = store.add_category("Notgroschen-Rate", "ausgabe", is_savings=True)
    store.set_starting_balance(1000.0, "2026-06-01")
    store.add_recurring_template(out, -12.0, "Abo", "monatlich", "2026-06-20")
    store.add_transaction("2026-06-25", -100.0, sav, "Sparen")
    r = store.upcoming_bookings(30, today=TODAY)
    kinds = {(i["description"], i["recurring"], i["savings"]) for i in r["items"]}
    assert ("Abo", True, False) in kinds and ("Sparen", False, True) in kinds
    assert r["first_negative"] is None


# -- Budget-Übertrag -----------------------------------------------------------------------

def test_budget_carryover_optional(store):
    food = _cat(store, "Lebensmittel")
    store.set_budget(food, "2026-03", 300.0)
    store.add_transaction("2026-03-10", -200.0, food, "a")   # 100 übrig
    store.add_transaction("2026-04-10", -350.0, food, "b")   # 50 drüber, Übertrag 100 -> 0 Rest
    row = lambda m: next(r for r in store.budget_overview(m) if r["category_id"] == food)  # noqa: E731
    assert store.get_budget_carryover() is False
    assert row("2026-04")["limit_amount"] == 300.0 and row("2026-04")["carry"] == 0.0
    store.set_budget_carryover(True)
    assert row("2026-03")["carry"] == 0.0
    assert row("2026-04")["carry"] == 100.0 and row("2026-04")["limit_amount"] == 400.0
    assert row("2026-04")["base_limit"] == 300.0
    assert row("2026-05")["carry"] == 50.0          # 400 - 350
    store.add_transaction("2026-05-10", -999.0, food, "c")
    assert row("2026-06")["carry"] == 0.0           # Überziehung wird nicht mitgeschleppt
    store.set_budget_carryover(False)
    assert row("2026-04")["limit_amount"] == 300.0


def test_budget_carryover_stops_without_budget(store):
    food = _cat(store, "Lebensmittel")
    store.set_budget(food, "2026-03", 300.0)
    store.end_budget(food, "2026-04")
    store.set_budget(food, "2026-06", 100.0)
    store.set_budget_carryover(True)
    r = next(r for r in store.budget_overview("2026-06") if r["category_id"] == food)
    assert r["carry"] == 0.0 and r["limit_amount"] == 100.0


# -- Gespeicherte Suchen -------------------------------------------------------------------------

def test_saved_searches(store):
    assert store.list_saved_searches() == []
    store.save_search("Auto 2025", {"text": "auto", "date_from": "2025-01-01"})
    store.save_search("Alle Urlaube", {"tag": "Urlaub"})
    store.save_search("auto 2025", {"text": "kfz"})        # gleicher Name (egal wie geschrieben) ersetzt
    names = [s["name"] for s in store.list_saved_searches()]
    assert names == ["Alle Urlaube", "auto 2025"]
    assert store.list_saved_searches()[1]["filters"] == {"text": "kfz"}
    with pytest.raises(ValueError):
        store.save_search("  ", {})
    store.delete_saved_search("ALLE URLAUBE")
    assert [s["name"] for s in store.list_saved_searches()] == ["auto 2025"]


# -- Regeln auf Bestand -----------------------------------------------------------------------------

def test_apply_rules_to_existing_only_touches_catch_all(store):
    other = _cat(store, "Sonstige Ausgaben")
    food = _cat(store, "Lebensmittel")
    fun = _cat(store, "Freizeit")
    store.add_category_rule("rewe", food)
    a = store.add_transaction("2026-06-01", -20.0, other, "REWE Markt")
    b = store.add_transaction("2026-06-02", -30.0, fun, "REWE bewusst Freizeit")
    c = store.add_transaction("2026-06-03", -5.0, other, "Kiosk")
    preview = store.apply_rules_to_existing(dry_run=True)
    assert [p["id"] for p in preview] == [a] and preview[0]["to_name"] == "Lebensmittel"
    assert store.get_transaction(a)["category_id"] == other   # Vorschau ändert nichts
    store.apply_rules_to_existing(dry_run=False)
    assert store.get_transaction(a)["category_id"] == food
    assert store.get_transaction(b)["category_id"] == fun and store.get_transaction(c)["category_id"] == other


# -- Duplikate -----------------------------------------------------------------------------------------

def test_find_duplicate_groups(store):
    food = _cat(store, "Lebensmittel")
    for _ in range(2):
        store.add_transaction("2026-06-01", -12.5, food, "Bäcker")
    store.add_transaction("2026-06-01", -12.5, food, "bäcker ")      # Schreibweise egal
    store.add_transaction("2026-06-01", -12.5, food, "Anderes")
    store.add_transaction("2026-06-02", -12.5, food, "Bäcker")
    groups = store.find_duplicate_groups()
    assert len(groups) == 1 and len(groups[0]["rows"]) == 3 and groups[0]["amount"] == -12.5


def test_duplicates_ignore_same_recurring_template(store):
    out = _cat(store, "Streaming")
    tid = store.add_recurring_template(out, -10.0, "Abo", "woechentlich", "2026-06-01")
    store.ensure_horizon(datetime.date(2026, 7, 1))
    store.conn.execute("UPDATE transactions SET date = '2026-06-01' WHERE recurring_template_id = ?", (tid,))
    store.conn.commit()
    assert store.find_duplicate_groups() == []


# -- Backups verwalten -----------------------------------------------------------------------------------

def test_backup_rotation_and_listing(store):
    store.set_backup_keep(3)
    assert store.get_backup_keep() == 3
    store.backup_dir.mkdir(parents=True, exist_ok=True)
    for day in range(1, 8):
        (store.backup_dir / f"finanzen-202601{day:02d}-120000.db").write_bytes(b"x")
    for day in range(1, 8):
        (store.backup_dir / f"finanzen-202602{day:02d}-120000-vor-Update.db").write_bytes(b"x")
    store.create_db_backup(force=True)
    backups = store.list_db_backups()
    daily = [b for b in backups if not b["label"]]
    labelled = [b for b in backups if b["label"]]
    assert len(daily) == 3 and len(labelled) == store.BACKUP_LABELLED_KEEP
    assert backups[0]["name"] >= backups[-1]["name"]
    store.set_backup_keep(1)
    assert store.get_backup_keep() == 3   # Untergrenze


def test_restore_db_backup(store):
    food = _cat(store, "Lebensmittel")
    store.add_transaction("2026-06-01", -10.0, food, "alt")
    path = store.create_db_backup(force=True, label="test")
    store.add_transaction("2026-06-02", -99.0, food, "neu")
    assert len(store.list_transactions("2026-06")) == 2
    store.restore_db_backup(path)
    rows = store.list_transactions("2026-06")
    assert [r["description"] for r in rows] == ["alt"]
    # sichere Kopie des Zustands vor der Wiederherstellung wurde angelegt
    assert any(b["label"] == "vor-Wiederherstellung" for b in store.list_db_backups())
    store.add_transaction("2026-06-03", -1.0, food, "danach")   # Verbindung funktioniert weiter
    assert len(store.list_transactions("2026-06")) == 2


def test_restore_rejects_foreign_files(store, tmp_path):
    bad = tmp_path / "x.db"
    bad.write_bytes(b"kein sqlite")
    with pytest.raises(ValueError):
        store.restore_db_backup(bad)
    other = tmp_path / "other.db"
    con = sqlite3.connect(other)
    con.execute("CREATE TABLE foo (a)")
    con.commit()
    con.close()
    with pytest.raises(ValueError):
        store.restore_db_backup(other)


# -- Plan-Vergleich & Kaufkraft ----------------------------------------------------------------------------

def test_real_value_and_compare_plans(store):
    assert store.real_value(1000.0, 10, 0.0) == 1000.0
    assert store.real_value(1000.0, 1, 2.0) == pytest.approx(980.39, abs=0.01)
    a = store.add_etf_plan("Klein", 100.0, 5.0, "2026-01-01", 10)
    b = store.add_etf_plan("Groß", 300.0, 5.0, "2026-01-01", 20, annual_increase_percent=2.0)
    res = store.compare_etf_plans([b, a, 9999], inflation_percent=2.0)
    assert [r["name"] for r in res] == ["Groß", "Klein"]
    assert len(res[0]["series"]) == 20 and len(res[1]["series"]) == 10
    assert res[1]["invested"] == 12000.0
    assert res[0]["real_value_after_tax"] < res[0]["value_after_tax"] <= res[0]["value"]
    assert res[1]["series"][-1]["real_value"] < res[1]["series"][-1]["value"]


# -- Freibetrag -----------------------------------------------------------------------------------------------

def test_freibetrag_tracker(store):
    f = store.get_freibetrag(2026)
    assert f["configured"] is False and f["remaining"] == 0.0 and f["depots"] == []
    store.set_freibetrag(2026, [{"name": "Broker A", "allowance": 600, "used": 150.5},
                                {"name": "Bank B", "allowance": 400, "used": 900}])
    f = store.get_freibetrag(2026)
    assert f["configured"] and f["total_allowance"] == 1000.0
    assert f["total_used"] == pytest.approx(550.5)          # Verbrauch je Depot auf den Auftrag gedeckelt
    assert f["remaining"] == pytest.approx(449.5)
    assert store.get_freibetrag(2025)["configured"] is False  # je Jahr getrennt


def test_anomalies_ignore_future_bookings_in_current_period(store):
    fun = _cat(store, "Freizeit")
    today = datetime.date(2026, 6, 15)
    for back in range(1, 5):
        store.add_transaction(_month(-back).replace(day=5).isoformat(), -100.0, fun, "x")
    store.add_transaction("2026-06-28", -2500.0, fun, "Urlaub (geplant)")
    assert store.spending_anomalies("2026-06", today=today) == []
    store.add_transaction("2026-06-10", -300.0, fun, "Konzert")
    assert [a["category_name"] for a in store.spending_anomalies("2026-06", today=today)] == ["Freizeit"]
