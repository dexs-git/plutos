"""Tests: Kategorie-Regeln, Cashflow-Vorschau, Monte-Carlo-Streuung, Berichtsdaten."""
import datetime

import pytest

from test_db import store, _cat, _load  # noqa: F401


# -- Kategorie-Regeln -------------------------------------------------------------

def test_rules_suggest_longest_keyword_and_case_insensitive(store):
    food = _cat(store, "Lebensmittel")
    drug = _cat(store, "Drogerie")
    store.add_category_rule("rewe", food)
    store.add_category_rule("rewe drogerie", drug)
    assert store.suggest_category("Einkauf REWE Markt")["id"] == food
    assert store.suggest_category("REWE Drogerie Müller")["id"] == drug   # längster Begriff gewinnt
    assert store.suggest_category("Tankstelle") is None
    assert store.suggest_category("") is None and store.suggest_category(None) is None


def test_rules_validation_update_delete(store):
    food = _cat(store, "Lebensmittel")
    other = _cat(store, "Sonstiges")
    rid = store.add_category_rule(" Aldi ", food)
    with pytest.raises(ValueError):
        store.add_category_rule("ALDI", other)          # Duplikat, egal wie geschrieben
    with pytest.raises(ValueError):
        store.add_category_rule("  ", food)
    with pytest.raises(ValueError):
        store.add_category_rule("x", 99999)
    store.update_category_rule(rid, "aldi süd", other)
    assert store.suggest_category("Aldi Süd")["id"] == other
    rows = store.list_category_rules()
    assert [r["keyword"] for r in rows] == ["aldi süd"] and rows[0]["category_name"] == "Sonstiges"
    store.delete_category_rule(rid)
    assert store.list_category_rules() == []


def test_rules_in_backup_roundtrip(store, tmp_path):
    food = _cat(store, "Lebensmittel")
    store.add_category_rule("rewe", food)
    path = tmp_path / "b.json"
    store.export_backup_json(str(path))
    store.delete_category_rule(store.list_category_rules()[0]["id"])
    store.import_backup_json(str(path))
    assert [r["keyword"] for r in store.list_category_rules()] == ["rewe"]
    assert store.suggest_category("REWE")["name"] == "Lebensmittel"


# -- Cashflow ---------------------------------------------------------------------

def _forecast_setup(store):
    store.set_starting_balance(1000.0, "2026-01-01")
    rent = _cat(store, "Miete")
    pay = _cat(store, "Gehalt", "einnahme")
    food = _cat(store, "Essen")
    store.add_recurring_template(rent, -500.0, "Miete", "monatlich", "2026-11-01")
    store.add_recurring_template(pay, 2000.0, "Gehalt", "monatlich", "2026-11-28")
    for m in ("2026-08", "2026-09", "2026-10"):
        store.add_transaction(f"{m}-15", -300.0, food, "Alltag")
    return food


def test_cashflow_forecast_with_and_without_estimate(store):
    _forecast_setup(store)
    today = datetime.date(2026, 11, 10)
    start = store.get_balance_breakdown()["total"]
    # Ohne Schätzung: nur bekannte Buchungen
    fc = store.cashflow_forecast(3, today=today, include_estimate=False)
    assert fc["start_balance"] == pytest.approx(start)
    assert [m["month"] for m in fc["months"]] == ["2026-11", "2026-12", "2027-01", "2027-02"]
    nov = fc["months"][0]
    assert nov["recurring_in"] == 2000.0 and nov["recurring_out"] == 0.0   # Miete 1.11. liegt vor heute
    assert nov["balance"] == pytest.approx(start + 2000.0)
    dec = fc["months"][1]
    assert dec["net"] == 1500.0 and dec["balance"] == pytest.approx(start + 3500.0)
    # Mit Schätzung: Durchschnitt Alltag = 300 € Ausgaben pro Monat
    fc2 = store.cashflow_forecast(3, today=today, include_estimate=True)
    assert fc2["months_used"] == 3 and fc2["avg_out"] == 300.0 and fc2["avg_in"] == 0.0
    assert fc2["months"][1]["est_out"] == 300.0
    assert fc2["months"][1]["net"] == 1200.0
    assert fc2["lowest"]["balance"] == min(m["balance"] for m in fc2["months"])
    assert fc2["first_negative"] is None


def test_cashflow_estimate_does_not_double_count_known_one_offs(store):
    food = _forecast_setup(store)
    today = datetime.date(2026, 11, 10)
    store.add_transaction("2026-12-20", -120.0, food, "schon geplant")
    fc = store.cashflow_forecast(2, today=today)
    dec = fc["months"][1]
    assert dec["other_out"] == 120.0 and dec["est_out"] == 180.0     # 300 Durchschnitt - 120 bekannt


def add_months(d, n):
    y, m = divmod(d.year * 12 + d.month - 1 + n, 12)
    return datetime.date(y, m + 1, 1)


def test_cashflow_first_negative_and_none_without_start(store):
    food = _cat(store, "Essen")
    today = datetime.date.today()          # der Kontostand wird zum echten Heute berechnet
    assert store.cashflow_forecast(3, today=today) is None
    store.set_starting_balance(100.0, "2020-01-01")
    rent = _cat(store, "Miete")
    first = add_months(today.replace(day=1), 1)
    store.add_recurring_template(rent, -80.0, "Miete", "monatlich", first.replace(day=15).isoformat())
    fc = store.cashflow_forecast(4, today=today, include_estimate=False)
    assert fc["first_negative"] == add_months(first, 1).strftime("%Y-%m")
    assert fc["lowest"]["month"] == fc["months"][-1]["month"]


# -- Monte-Carlo --------------------------------------------------------------------

def test_monte_carlo_zero_volatility_equals_deterministic_line(store):
    F = type(store)
    det = F.project_etf_plan(200, 6.0, 10)
    mc = F.etf_monte_carlo(200, 6.0, 0.0, 10, runs=20)
    assert mc["p50"] == pytest.approx([r["value"] for r in det], abs=0.02)
    assert mc["p10"] == mc["p50"] == mc["p90"]
    assert mc["invested"][-1] == det[-1]["invested"]
    assert mc["loss_probability"] == 0.0


def test_monte_carlo_band_order_deterministic_and_loss_probability(store):
    F = type(store)
    a = F.etf_monte_carlo(200, 6.0, 15.0, 15, runs=300)
    b = F.etf_monte_carlo(200, 6.0, 15.0, 15, runs=300)
    assert a == b                                                  # feste Startzahl
    assert all(lo <= mid <= hi for lo, mid, hi in zip(a["p10"], a["p50"], a["p90"]))
    assert a["p10"][-1] < a["p50"][-1] < a["p90"][-1]
    f = a["final"]
    assert f["p10"]["real_value_after_tax"] < f["p10"]["value_after_tax"] <= f["p10"]["value"]
    assert 0.0 <= a["loss_probability"] < 0.5
    risky = F.etf_monte_carlo(200, 1.0, 30.0, 3, runs=300)         # kurz, riskant, wenig Rendite
    assert risky["loss_probability"] > a["loss_probability"]
    assert len(a["years"]) == 15 == len(a["invested"])


def test_monte_carlo_increase_and_cap(store):
    F = type(store)
    flat = F.etf_monte_carlo(100, 5.0, 0.0, 4, runs=10)
    grow = F.etf_monte_carlo(100, 5.0, 0.0, 4, annual_increase_percent=10, max_monthly_amount=110, runs=10)
    assert flat["invested"] == [1200.0, 2400.0, 3600.0, 4800.0]
    assert grow["invested"] == [1200.0, 2520.0, 3840.0, 5160.0]     # 100, 110, 110, 110 €/Monat


# -- Berichtsdaten ----------------------------------------------------------------

def test_month_report_data(store):
    food, rent = _cat(store, "Essen"), _cat(store, "Miete")
    pay = _cat(store, "Gehalt", "einnahme")
    store.set_starting_balance(1000.0, "2026-01-01")
    store.add_transaction("2026-10-01", 2000.0, pay, "Gehalt")
    store.add_transaction("2026-10-02", -600.0, rent, "Miete")
    store.add_transaction("2026-10-05", -80.0, food, "REWE")
    store.add_transaction("2026-11-02", -50.0, food, "später")
    store.set_budget(food, "2026-10", 100.0) if hasattr(store, "set_budget") else None
    data = store.month_report_data("2026-10")
    assert data["summary"]["income"] == 2000.0 and data["summary"]["expense"] == 680.0
    assert [r["category_name"] for r in data["spending"]] == ["Miete", "Essen"]
    assert data["income"][0]["category_name"] == "Gehalt"
    assert data["biggest"][0]["amount"] == -600.0 and len(data["biggest"]) == 2
    assert data["balance_end"] == pytest.approx(1000.0 + 2000.0 - 680.0)   # ohne die Novemberbuchung


# -- PDF-Bericht ------------------------------------------------------------------

def _load_report(variant):
    import importlib.util
    from test_db import ROOT
    spec = importlib.util.spec_from_file_location(f"rp_{variant}", ROOT / variant / "report_pdf.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


MONTHS = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September",
          "Oktober", "November", "Dezember"]


def _fmt(v):
    return f"{v:,.2f} €".replace(",", "X").replace(".", ",").replace("X", ".")


@pytest.mark.parametrize("variant", ["gtk", "qt"])
def test_month_report_pdf_is_valid_and_paginates(store, tmp_path, variant):
    rp = _load_report(variant)
    pay = _cat(store, "Gehalt", "einnahme")
    store.set_starting_balance(500.0, "2026-01-01")
    store.add_transaction("2026-10-01", 2000.0, pay, "Gehalt")
    big = _cat(store, "Auto")
    store.add_transaction("2026-10-03", -999.0, big, "Reparatur (Auto) \\ 😀")  # Klammern, Backslash, Emoji
    for i in range(40):
        cid = _cat(store, f"Kategorie {i}")
        store.add_transaction("2026-10-02", -10.0 - i, cid, f"Eintrag {i}")
        store.set_budget(cid, "2026-10", 20.0) if hasattr(store, "set_budget") else None
    out = tmp_path / "bericht.pdf"
    rp.build_month_report(store.month_report_data("2026-10"), str(out), lambda x: x, _fmt, MONTHS,
                          today=datetime.date(2026, 11, 2))
    raw = out.read_bytes()
    assert raw.startswith(b"%PDF-1.4") and raw.rstrip().endswith(b"%%EOF")
    assert raw.count(b"/Type /Page ") >= 2                       # mehrere Seiten
    startxref = int(raw.rsplit(b"startxref", 1)[1].split()[0])
    assert raw[startxref:startxref + 4] == b"xref"               # Verweistabelle stimmt
    assert b"Oktober 2026" in raw and b"\\(Auto\\)" in raw     # Klammern maskiert


@pytest.mark.parametrize("variant", ["gtk", "qt"])
def test_pdf_text_helpers(variant):
    rp = _load_report(variant)
    assert rp.clean("Kaffee ☕ 3€") == "Kaffee  3€"
    assert rp.text_width("iii", 10) < rp.text_width("WWW", 10)
    short = rp.fit_text("Ein sehr langer Beschreibungstext der nicht passt", 10, 80)
    assert short.endswith("...") and rp.text_width(short, 10) <= 80
    assert rp.fit_text("kurz", 10, 80) == "kurz"


# -- Regeln im Inbox-Import -------------------------------------------------------

def _load_sync(variant):
    import importlib.util
    from test_db import ROOT
    spec = importlib.util.spec_from_file_location(f"st_{variant}", ROOT / variant / "sync_tools.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_inbox_uses_rules_for_empty_category(store, tmp_path):
    import os
    import time
    st = _load_sync("gtk" if "gtk" in type(store).__module__ else "qt")
    food = _cat(store, "Lebensmittel")
    store.add_category_rule("rewe", food)
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    old = time.time() - 60
    (inbox / "a.txt").write_text("12,50;;REWE Markt\n7;?;rewe Brötchen\n", encoding="utf-8")
    (inbox / "b.txt").write_text("5;;Unbekannter Laden\n", encoding="utf-8")
    (inbox / "c.json").write_text('[{"amount": "3,20", "description": "Rewe Pfand"}]', encoding="utf-8")
    for f in inbox.iterdir():
        os.utime(f, (old, old))
    res = st.import_inbox(store, str(inbox))
    assert res["imported"] == 3 and res["files"] == 2
    assert [e[0] for e in res["errors"]] == ["b.txt"]
    assert "keine Regel" in res["errors"][0][1] and "Unbekannter Laden" in res["errors"][0][1]
    rows = store.conn.execute("SELECT amount, category_id FROM transactions ORDER BY amount").fetchall()
    assert {r["category_id"] for r in rows} == {food} and sorted(r["amount"] for r in rows) == [-12.5, -7.0, -3.2]


def test_delete_category_removes_its_rules(store):
    food = _cat(store, "Lebensmittel")
    store.add_category_rule("rewe", food)
    store.delete_category(food)
    assert store.list_category_rules() == []
    assert store.conn.execute("SELECT COUNT(*) FROM category_rules").fetchone()[0] == 0


# -- Zahltag ------------------------------------------------------------------------

def _payday_setup(store):
    store.set_starting_balance(1000.0, "2026-01-01")
    rent = _cat(store, "Miete")
    pay = _cat(store, "Gehalt", "einnahme")
    food = _cat(store, "Essen")
    store.add_transaction("2026-10-22", -150.0, food, "Alltag")      # genau 30 Tage vor dem 20.11.
    store.add_transaction("2026-11-10", -150.0, food, "Alltag")
    store.add_transaction("2026-11-15", 2000.0, pay, "Gehalt")
    store.add_recurring_template(rent, -500.0, "Miete", "monatlich", "2026-12-01")
    store.add_transaction("2026-12-10", 50.0, pay, "Erstattung")       # künftige Einnahme zählt nicht
    store.set_payday(15)
    store.set_payday_buffer(100.0)


def test_payday_cycle_numbers(store):
    _payday_setup(store)
    pc = store.payday_cycle(today=datetime.date(2026, 11, 20))
    assert pc["prev_payday"] == datetime.date(2026, 11, 15) and pc["next_payday"] == datetime.date(2026, 12, 15)
    assert pc["days_left"] == 25 and pc["cycle_day"] == 6 and pc["cycle_days"] == 30
    assert pc["balance"] == 2700.0                      # 1000 - 300 + 2000
    assert pc["known_out"] == 500.0                     # Miete am 1.12.; Gehalt/Erstattung zählen nicht
    assert pc["avg_daily"] == 10.0 and pc["est_variable"] == 250.0   # 300 € in 30 Tagen
    assert pc["projected_leftover"] == 1950.0 and pc["suggestion"] == 1850.0
    assert pc["daily_allowance"] == 84.0 and pc["on_track"] is True
    assert pc["cycle_expense"] == 0.0                   # seit 15.11. nichts ausgegeben


def test_payday_before_and_on_payday_and_one_offs(store):
    _payday_setup(store)
    food = _cat(store, "Essen")
    store.add_transaction("2026-12-05", -100.0, food, "Geplant")       # bekannte einmalige Ausgabe
    pc = store.payday_cycle(today=datetime.date(2026, 11, 20))
    assert pc["known_out"] == 600.0 and pc["est_variable"] == 150.0    # 250 - 100 schon eingeplant
    # am Zahltag selbst beginnt der neue Zyklus
    on = store.payday_cycle(today=datetime.date(2026, 11, 15))
    assert on["prev_payday"] == datetime.date(2026, 11, 15) and on["days_left"] == 30
    # vor dem Zahltag des Monats gehört der Tag noch zum alten Zyklus
    early = store.payday_cycle(today=datetime.date(2026, 11, 3))
    assert early["next_payday"] == datetime.date(2026, 11, 15) and early["prev_payday"] == datetime.date(2026, 10, 15)


def test_payday_tight_and_disabled(store):
    _payday_setup(store)
    store.set_payday_buffer(5000.0)
    pc = store.payday_cycle(today=datetime.date(2026, 11, 20))
    assert pc["on_track"] is False and pc["suggestion"] == 0.0 and pc["daily_allowance"] == 0.0
    store.set_payday(0)
    assert store.payday_cycle(today=datetime.date(2026, 11, 20)) is None
    with pytest.raises(ValueError):
        store.set_payday(31)
    assert store.get_payday() == 0


def test_payday_needs_starting_balance(store):
    store.set_payday(15)
    assert store.payday_cycle(today=datetime.date(2026, 11, 20)) is None


# -- Zeitraum-Modus: Kalendermonat (Standard) oder Zahltag-Zyklus -----------------

def _period_setup(store):
    food = _cat(store, "Essen")
    pay = _cat(store, "Gehalt", "einnahme")
    store.add_transaction("2026-10-10", -40.0, food, "alt")        # Kalender Okt / Zyklus 09
    store.add_transaction("2026-10-16", -100.0, food, "A")          # Okt / Zyklus 10
    store.add_transaction("2026-10-15", 2000.0, pay, "Gehalt")
    store.add_transaction("2026-11-05", -60.0, food, "B")           # Nov / Zyklus 10
    store.add_transaction("2026-11-20", -30.0, food, "C")           # Nov / Zyklus 11
    store.set_payday(15)


def test_period_default_is_calendar(store):
    _period_setup(store)
    assert store.get_period_mode() == "calendar"
    assert store.period_bounds("2026-10") == ("2026-10-01", "2026-11-01")
    assert store.current_period(datetime.date(2026, 11, 20)) == "2026-11"
    assert {r["category_name"]: r["total"] for r in store.spending_by_category("2026-10")}["Essen"] == 140.0


def test_period_cycle_mode_sums_and_keys(store):
    _period_setup(store)
    store.set_period_mode("cycle")
    assert store.get_period_mode() == "cycle"
    assert store.period_bounds("2026-10") == ("2026-10-15", "2026-11-15")
    assert store.period_of(datetime.date(2026, 11, 14)) == "2026-10"
    assert store.period_of(datetime.date(2026, 11, 15)) == "2026-11"
    assert store.current_period(datetime.date(2026, 11, 20)) == "2026-11"
    assert store.current_period(datetime.date(2026, 11, 3)) == "2026-10"
    assert {r["category_name"]: r["total"] for r in store.spending_by_category("2026-10")}["Essen"] == 160.0
    assert store.income_by_category("2026-10")[0]["total"] == 2000.0
    trend = store.monthly_trend(2, "2026-11")
    assert [t["month"] for t in trend] == ["2026-10", "2026-11"]
    assert trend[0]["expense"] == 160.0 and trend[1]["expense"] == 30.0
    s = store.month_summary("2026-10")
    assert s["expense"] == 160.0 and s["income"] == 2000.0 and s["prev_expense"] == 40.0
    assert store.list_months_with_transactions(), "Zeiträume vorhanden"


def test_period_cycle_without_payday_falls_back(store):
    _period_setup(store)
    store.set_period_mode("cycle")
    store.set_payday(0)
    assert store.get_period_mode() == "calendar"
    assert store.period_bounds("2026-10") == ("2026-10-01", "2026-11-01")
    with pytest.raises(ValueError):
        store.set_period_mode("quatsch")


def test_period_dashboard_and_pending_summary_in_cycle(store):
    _period_setup(store)
    store.set_period_mode("cycle")
    d = store.dashboard_data(today=datetime.date(2026, 11, 20))
    assert d["month"] == "2026-11" and d["period_mode"] == "cycle"
    assert d["day"] == 6 and d["days_in_month"] == 30
    assert d["expense_sofar"] == 30.0
    assert d["period_start"] == datetime.date(2026, 11, 15) and d["period_end"] == datetime.date(2026, 12, 14)
    pend = store.pending_month_summary(today=datetime.date(2026, 11, 20))
    assert pend["month"] == "2026-10" and pend["expense"] == 160.0
    rep = store.month_report_data("2026-10")
    assert rep["period_start"] == "2026-10-15" and rep["period_end"] == "2026-11-14"


# -- Sparbeiträge zählen nicht als Ausgabe, das Vermögen stimmt trotzdem ----------

def test_savings_contribution_is_not_an_expense_but_wealth_is_right(store):
    food = _cat(store, "Essen")
    pay = _cat(store, "Gehalt", "einnahme")
    today = datetime.date.today()
    day = today.isoformat()
    store.set_starting_balance(1000.0, "2020-01-01")
    store.add_transaction(day, 2000.0, pay, "Gehalt")
    store.add_transaction(day, -100.0, food, "Einkauf")
    goal_id = store.add_goal("Notgroschen", 5000.0, None)
    store.set_notgroschen_pocket(True)
    before = store.get_balance_breakdown()["total"]
    store.add_contribution(goal_id, day, 300.0, create_transaction=True, goal_name="Notgroschen")
    bd = store.get_balance_breakdown()
    assert bd["total"] == before                      # Gesamtvermögen unverändert
    assert bd["giro"] == 2600.0 and bd["pocket"] == 300.0

    month = today.strftime("%Y-%m")
    names = [r["category_name"] for r in store.spending_by_category(month)]
    assert "Sparbeitrag" not in names
    s = store.month_summary(month)
    assert s["expense"] == 100.0 and s["income"] == 2000.0
    assert store.monthly_trend(1, month)[0]["expense"] == 100.0
    assert store.dashboard_data(today)["expense_sofar"] == 100.0
    assert store.year_summary(today.year)["expense"] == 100.0
    assert store.yearly_overview(today.year)[today.month - 1]["expense"] == 100.0


def test_savings_contribution_not_in_payday_cycle_spending(store):
    food = _cat(store, "Essen")
    today = datetime.date.today()
    store.set_starting_balance(1000.0, (today - datetime.timedelta(days=60)).isoformat())
    store.add_transaction((today - datetime.timedelta(days=2)).isoformat(), -30.0, food, "x")
    store.set_payday(today.day if today.day <= 28 else 28)
    base = store.payday_cycle(today)
    goal_id = store.add_goal("Notgroschen", 5000.0, None)
    store.add_contribution(goal_id, (today - datetime.timedelta(days=1)).isoformat(), 250.0,
                           create_transaction=True, goal_name="Notgroschen")
    after = store.payday_cycle(today)
    assert after["cycle_expense"] == base["cycle_expense"]
    assert after["avg_daily"] == base["avg_daily"]
    assert after["balance"] == base["balance"] - 250.0     # das Girokonto sinkt trotzdem


def test_savings_flag_survives_rename_and_old_backups(store, tmp_path):
    food = _cat(store, "Essen")
    today = datetime.date.today()
    store.set_starting_balance(500.0, "2020-01-01")
    goal_id = store.add_goal("Urlaub", 1000.0, None)
    store.add_contribution(goal_id, today.isoformat(), 80.0, create_transaction=True, goal_name="Urlaub")
    store.add_transaction(today.isoformat(), -20.0, food, "x")
    cat = store.get_savings_category()
    assert cat["name"] == "Sparbeitrag" and cat["is_savings"] == 1
    store.update_category(cat["id"], "Zurückgelegt", cat["icon"])        # Umbenennen
    store.add_contribution(goal_id, today.isoformat(), 10.0, create_transaction=True, goal_name="Urlaub")
    assert store.get_savings_category()["name"] == "Zurückgelegt"          # keine zweite Kategorie
    assert store.month_summary(today.strftime("%Y-%m"))["expense"] == 20.0
    # eigene Kategorie als „Sparen“ markieren
    etf = _cat(store, "ETF-Sparplan")
    store.add_transaction(today.isoformat(), -50.0, etf, "ETF")
    assert store.month_summary(today.strftime("%Y-%m"))["expense"] == 70.0
    store.set_category_savings(etf, True)
    assert store.month_summary(today.strftime("%Y-%m"))["expense"] == 20.0

    # Backup aus älterer Version (ohne is_savings-Spalte) wird anhand des Namens markiert
    import json
    path = tmp_path / "old.json"
    path.write_text(json.dumps({
        "categories": [{"id": 1, "name": "Sparbeitrag", "kind": "ausgabe", "icon": "💰"},
                       {"id": 2, "name": "Essen", "kind": "ausgabe", "icon": "🍽"}],
        "transactions": [{"id": 1, "date": today.isoformat(), "amount": -40.0, "category_id": 1,
                          "description": "s", "recurring_template_id": None},
                         {"id": 2, "date": today.isoformat(), "amount": -5.0, "category_id": 2,
                          "description": "e", "recurring_template_id": None}]}))
    store.import_backup_json(str(path))
    assert store.month_summary(today.strftime("%Y-%m"))["expense"] == 5.0


def test_backup_label_and_low_history_hint(store):
    path = store.create_db_backup(force=True, label="vor-Update")
    assert path.name.endswith("-vor-Update.db") and path.exists()
    today = datetime.date.today()
    store.set_starting_balance(500.0, (today - datetime.timedelta(days=3)).isoformat())
    food = _cat(store, "Essen")
    store.add_transaction((today - datetime.timedelta(days=3)).isoformat(), -10.0, food, "x")
    store.set_payday(15)
    pc = store.payday_cycle(today)
    assert pc["low_history"] and pc["history_days"] == 4
    store.add_transaction((today - datetime.timedelta(days=40)).isoformat(), -10.0, food, "alt")
    pc = store.payday_cycle(today)
    assert not pc["low_history"] and pc["history_days"] == 30


# -- CSV-Import von Bankkonten ------------------------------------------------------

BANK_CSV = (
    "Umsatzanzeige;Stand 29.11.2026\n"
    "Konto;DE12 3456 7890 0000 0000 00\n"
    "\n"
    "Buchungstag;Wertstellung;Buchungstext;Beguenstigter/Zahlungspflichtiger;Verwendungszweck;Soll;Haben\n"
    "02.11.2026;02.11.2026;LASTSCHRIFT;REWE Markt GmbH;Einkauf Bäckerei;45,20;\n"
    "03.11.2026;03.11.2026;GUTSCHRIFT;Müller GmbH;Gehalt November;;2.400,00\n"
    "05.11.2026;05.11.2026;LASTSCHRIFT;Unbekannt AG;Irgendwas;12,00;\n"
)


def _bank_file(tmp_path, text=BANK_CSV, encoding="cp1252"):
    path = tmp_path / "umsaetze.csv"
    path.write_bytes(text.encode(encoding))
    return str(path)


def test_csv_bank_export_with_preamble_cp1252_and_soll_haben(store, tmp_path):
    path = _bank_file(tmp_path)
    data = store.csv_read(path)
    assert data["encoding"] == "cp1252" and data["delimiter"] == ";"
    assert data["headers"][0] == "Buchungstag" and len(data["rows"]) == 3
    pre = store.csv_preview(path)
    assert pre["ok"] and pre["mapping"]["debit"] == "Soll" and pre["mapping"]["credit"] == "Haben"
    assert pre["rows"][0]["amount"] == -45.2 and pre["rows"][1]["amount"] == 2400.0
    assert "Bäckerei" in pre["rows"][0]["description"]
    res = store.import_transactions_csv(path)
    assert res["imported"] == 3 and res["skipped"] == 0
    rows = {r["description"]: r for r in store.list_transactions()}
    assert any(abs(r["amount"] + 45.2) < 0.001 and r["category_name"] == "Lebensmittel" for r in rows.values())
    assert any(abs(r["amount"] - 2400) < 0.001 and r["category_name"] == "Gehalt" for r in rows.values())
    assert store.import_transactions_csv(path)["duplicates"] == 3       # zweiter Import: nichts doppelt


def test_csv_user_rules_beat_defaults_and_profile_is_remembered(store, tmp_path):
    path = _bank_file(tmp_path)
    cat = _cat(store, "Bäcker & Co")
    store.add_category_rule("Bäckerei", cat)
    res = store.import_transactions_csv(path)
    assert res["by_rule"] == 1
    assert any(r["category_name"] == "Bäcker & Co" for r in store.list_transactions())

    # eigene Zuordnung für andere Überschriften merken
    other = tmp_path / "x.csv"
    other.write_text("Tag;Wieviel;Wofür\n01.12.2026;-9,99;Kaffee\n", encoding="utf-8")
    assert not store.csv_preview(str(other))["ok"]
    mapping = {"date": "Tag", "amount": "Wieviel", "description": "Wofür"}
    res = store.import_transactions_csv(str(other), mapping=mapping, remember=True)
    assert res["imported"] == 1
    again = tmp_path / "y.csv"
    again.write_text("Tag;Wieviel;Wofür\n02.12.2026;-5,00;Tee\n", encoding="utf-8")
    pre = store.csv_preview(str(again))
    assert pre["ok"] and pre["profile_used"]
    assert store.import_transactions_csv(str(again))["imported"] == 1


def test_csv_sign_column_and_comma_delimiter(store, tmp_path):
    path = tmp_path / "s.csv"
    path.write_text('Date,Amount,S/H,Description\n2026-11-01,"1,234.50",S,Miete\n2026-11-02,20.00,H,Erstattung\n',
                    encoding="utf-8")
    res = store.import_transactions_csv(str(path))
    assert res["imported"] == 2
    amounts = sorted(r["amount"] for r in store.list_transactions())
    assert amounts == [-1234.5, 20.0]


# -- Sparziel-Planung, Notgroschen-Reichweite, Sparen-Kategorie --------------------

def _goal_row(store, goal_id):
    return next(g for g in store.list_goals() if g["id"] == goal_id)


def test_goal_plan_with_and_without_target_date(store):
    today = datetime.date(2026, 11, 30)
    gid = store.add_goal("Urlaub", 1200.0, "2027-05-30")            # 6 Monate
    plan = store.goal_plan(_goal_row(store, gid), today)
    assert plan["status"] is None or plan["status"] == "needed"
    assert plan["needed"] == pytest.approx(200.0, abs=3.0) and plan["pace"] is None
    store.add_contribution(gid, "2026-11-20", 300.0, create_transaction=False, goal_name="Urlaub")
    plan = store.goal_plan(_goal_row(store, gid), today)
    assert plan["remaining"] == 900.0 and plan["pace"] == 300.0
    assert plan["status"] == "on_track" and plan["eta_months"] == 3
    store.update_goal(gid, 5000.0, "2027-05-30")
    assert store.goal_plan(_goal_row(store, gid), today)["status"] == "behind"
    store.update_goal(gid, 5000.0, None)                             # Zieldatum entfernen
    plan = store.goal_plan(_goal_row(store, gid), today)
    assert _goal_row(store, gid)["target_date"] is None
    assert plan["status"] is None and plan["needed"] is None and plan["eta_months"] == 16
    store.update_goal(gid, 5000.0, "2026-10-01")
    assert store.goal_plan(_goal_row(store, gid), today)["status"] == "overdue"
    store.update_goal(gid, 100.0, None)
    assert store.goal_plan(_goal_row(store, gid), today)["status"] == "done"


def test_emergency_coverage_and_fixed_costs_ignore_savings(store):
    today = datetime.date.today()
    assert store.emergency_coverage() is None
    rent = _cat(store, "Miete")
    etf = _cat(store, "ETF-Sparplan")
    store.set_category_savings(etf, True)
    store.add_recurring_template(rent, -800.0, "Miete", "monatlich", "2026-01-01")
    store.add_recurring_template(etf, -200.0, "ETF", "monatlich", "2026-01-01")
    assert store.estimate_monthly_fixed_costs() == 800.0               # Sparplan zählt nicht als Fixkosten
    gid = store.add_goal("Notgroschen", 4000.0, None)
    store.add_contribution(gid, today.isoformat(), 2400.0, create_transaction=False, goal_name="Notgroschen")
    cov = store.emergency_coverage()
    assert cov["amount"] == 2400.0 and cov["fixed_months"] == 3.0
    food = _cat(store, "Essen")
    store.set_starting_balance(1000.0, (today - datetime.timedelta(days=60)).isoformat())
    for i in range(0, 60, 2):
        store.add_transaction((today - datetime.timedelta(days=i)).isoformat(), -30.0, food, "x")
    cov = store.emergency_coverage()
    assert cov["avg_total"] and cov["total_months"] and cov["total_months"] > 0


def test_add_category_with_savings_flag(store):
    store.add_category("Tagesgeld", "ausgabe", "💰", is_savings=True)
    assert next(c for c in store.list_categories() if c["name"] == "Tagesgeld")["is_savings"] == 1
