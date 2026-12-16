"""Tests für sync_tools.py (Snapshots über einen Sync-Ordner, Inbox-Import)."""
import importlib.util
import json
import os
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


def _load(variant, name):
    spec = importlib.util.spec_from_file_location(f"{name}_{variant}", ROOT / variant / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(params=["gtk", "qt"])
def env(request, tmp_path):
    db = _load(request.param, "db")
    st = _load(request.param, "sync_tools")
    return db, st, tmp_path


def _store(db, path):
    return db.FinanceStore(path)


def test_sync_tools_files_identical():
    assert (ROOT / "gtk" / "sync_tools.py").read_text() == (ROOT / "qt" / "sync_tools.py").read_text()


def test_parse_amount_and_date(env):
    _, st, _ = env
    assert st.parse_amount("12,50") == 12.5
    assert st.parse_amount("-12.50") == -12.5
    assert st.parse_amount("1.234,56 €") == 1234.56
    assert st.parse_amount("1,234.56") == 1234.56
    assert st.parse_amount("1.234") == 1234.0 or st.parse_amount("1.234") == 1.234
    with pytest.raises(ValueError):
        st.parse_amount("abc")
    assert str(st.parse_date("28.10.2026")) == "2026-10-28"
    assert str(st.parse_date("2026-10-28")) == "2026-10-28"


def _old(path):
    t = time.time() - 60
    os.utime(path, (t, t))


def test_inbox_import_text_json_and_errors(env):
    db, st, tmp = env
    s = _store(db, tmp / "a.db")
    s.get_or_create_category("Lebensmittel", "ausgabe", "x")
    s.get_or_create_category("Gehalt", "einnahme", "x")
    inbox = tmp / "inbox"
    inbox.mkdir()
    (inbox / "a.txt").write_text("12,50;lebensmittel;Rewe;Wocheneinkauf, Bio;28.10.2026\n"
                                 "2500;Gehalt\n", encoding="utf-8")
    (inbox / "b.json").write_text(json.dumps(
        {"datum": "2026-10-27", "betrag": -3.2, "kategorie": "Lebensmittel", "id": "x1"}), encoding="utf-8")
    (inbox / "c.txt").write_text("5;Unbekannt\n", encoding="utf-8")
    (inbox / "d.json").write_text(json.dumps(
        {"betrag": 7, "kategorie": "Neu", "art": "ausgabe"}), encoding="utf-8")
    (inbox / "ignored.png").write_text("x")
    for p in inbox.iterdir():
        _old(p)
    (inbox / "frisch.txt").write_text("1;Lebensmittel\n")   # zu neu -> übersprungen

    res = st.import_inbox(s, inbox)
    assert res["imported"] == 4 and res["files"] == 3
    assert [e[0] for e in res["errors"]] == ["c.txt"]
    assert "unbekannt" in res["errors"][0][1]
    assert (inbox / "fehler" / "c.txt.fehler.txt").exists()
    assert (inbox / "verarbeitet" / "a.txt").exists() and (inbox / "frisch.txt").exists()

    rows = {(r["date"], r["description"]): r for r in s.list_transactions()}
    rewe = rows[("2026-10-28", "Rewe")]
    assert rewe["amount"] == -12.5 and rewe["tags"] == "Wocheneinkauf,Bio"
    assert any(r["amount"] == 2500.0 for r in s.list_transactions())   # Einnahme positiv
    assert any(r["amount"] == -7.0 and r["category_name"] == "Neu" for r in s.list_transactions())

    # dieselbe Datei mit gleicher id noch einmal -> keine Doppelbuchung
    (inbox / "b2.json").write_text(json.dumps(
        {"datum": "2026-10-27", "betrag": -3.2, "kategorie": "Lebensmittel", "id": "x1"}), encoding="utf-8")
    _old(inbox / "b2.json")
    before = len(s.list_transactions())
    st.import_inbox(s, inbox)
    assert len(s.list_transactions()) == before
    s.conn.close()


def test_snapshot_roundtrip_between_two_devices(env):
    db, st, tmp = env
    sync = tmp / "sync"
    a, b = _store(db, tmp / "a.db"), _store(db, tmp / "b.db")
    cfg_a = st.SyncConfig(tmp / "cfg_a.json"); cfg_a.sync_dir = str(sync); cfg_a.device_name = "Laptop"
    cfg_b = st.SyncConfig(tmp / "cfg_b.json"); cfg_b.sync_dir = str(sync); cfg_b.device_name = "Desktop"
    assert cfg_a.device_id != cfg_b.device_id

    cat = a.get_or_create_category("Testessen", "ausgabe", "x")["id"]
    a.add_transaction("2026-10-01", -9.99, cat, "Snapshot-Test")
    a.set_setting("theme", "dark")
    b.set_setting("theme", "light")
    assert st.find_newer(cfg_b) == []
    path = st.write_snapshot(cfg_a, a)
    assert path.exists() and not list(path.parent.glob("*.plutos-tmp"))

    assert st.find_newer(cfg_a) == []                  # eigener Snapshot zählt nicht
    newer = st.find_newer(cfg_b)
    assert len(newer) == 1 and newer[0]["device_name"] == "Laptop" and newer[0]["tx_count"] == 1

    backup = st.load_snapshot(cfg_b, b, newer[0], tmp / "backups")
    assert backup.exists()
    assert any(r["description"] == "Snapshot-Test" for r in b.list_transactions())
    assert b.get_setting("theme") == "light"            # geräteabhängig, bleibt lokal
    assert st.find_newer(cfg_b) == []                   # schon geladen

    # ignorieren
    a.add_transaction("2026-10-02", -1.0, cat, "später")
    st.write_snapshot(cfg_a, a)
    again = st.find_newer(cfg_b)
    assert len(again) == 1
    st.ignore_snapshot(cfg_b, again[0])
    assert st.find_newer(cfg_b) == []
    a.conn.close(); b.conn.close()


def test_cleanup_processed_only_old_files_in_verarbeitet(env):
    _db, sync_tools, tmp_path = env
    inbox = tmp_path / "inbox"
    done = inbox / "verarbeitet"
    err = inbox / "fehler"
    done.mkdir(parents=True)
    err.mkdir()
    old, new = done / "alt.txt", done / "neu.txt"
    keep_err, keep_inbox = err / "x.txt", inbox / "offen.txt"
    for p in (old, new, keep_err, keep_inbox):
        p.write_text("1;a")
    now = time.time()
    for p in (old, keep_err, keep_inbox):
        os.utime(p, (now - 40 * 86400, now - 40 * 86400))
    assert sync_tools.cleanup_processed(inbox, 0, now) == 0
    assert old.exists()
    assert sync_tools.cleanup_processed(inbox, 14, now) == 1
    assert not old.exists() and new.exists() and keep_err.exists() and keep_inbox.exists()


def test_inbox_items_duplicates_and_account(env):
    db, st, tmp_path = env
    store = _store(db, tmp_path / "t.db")
    store.get_or_create_category("Essen", "ausgabe", "•")
    tag = store.add_account("Tagesgeld")
    food = store.conn.execute("SELECT id FROM categories WHERE name='Essen'").fetchone()["id"]
    store.add_transaction("2026-05-01", -12.5, food, "schon da")
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    f1 = inbox / "a.txt"
    f1.write_text("12,50;Essen;Doppelt;;01.05.2026\n3;Essen;Neu;;02.05.2026;Tagesgeld\n")
    old = time.time() - 60
    os.utime(f1, (old, old))
    result = st.import_inbox(store, inbox)
    assert result["imported"] == 2 and len(result["ids"]) == 2
    assert result["duplicates"] == 1
    dup = store.get_transaction(result["duplicate_ids"][0])
    assert dup["description"] == "Doppelt"
    neu = store.get_transaction(result["ids"][1])
    assert neu["account_id"] == tag
    bad = inbox / "b.txt"
    bad.write_text("5;Essen;x;;;Gibtsnicht\n")
    os.utime(bad, (old, old))
    result = st.import_inbox(store, inbox)
    assert result["errors"] and "Konto" in result["errors"][0][1]


# -- Status für Kurzbefehle ---------------------------------------------------------------

def _status_setup(env):
    db, st, tmp = env
    store = _store(db, tmp / "s.db")
    cfg = st.SyncConfig(tmp / "sync.json")
    cfg.sync_dir = str(tmp / "sync")
    inc = store.get_or_create_category("Gehalt", "einnahme", "•")
    out = store.get_or_create_category("Miete", "ausgabe", "•")
    inc, out = (inc["id"] if hasattr(inc, "keys") else inc), (out["id"] if hasattr(out, "keys") else out)
    return db, st, tmp, store, cfg, inc, out


def test_status_values_and_files(env):
    import datetime
    db, st, tmp, store, cfg, inc, out = _status_setup(env)
    today = datetime.date(2026, 6, 15)
    sav = store.add_category("Rücklage", "ausgabe", is_savings=True)
    store.set_starting_balance(1000.0, "2026-06-01")
    store.add_transaction("2026-06-02", 2000.0, inc, "Gehalt")
    store.add_transaction("2026-06-03", -800.0, out, "Miete")
    store.add_transaction("2026-06-04", -100.0, sav, "Sparen")
    store.set_budget(out, "2026-06", 900.0)
    status = st.build_status(store, today=today)
    assert status["zeitraum"] == "2026-06" and status["zeitraum_von"] == "2026-06-01"
    assert status["zeitraum_bis"] == "2026-06-30"
    assert status["einnahmen"] == 2000.0 and status["ausgaben"] == 800.0   # Sparbeitrag ist keine Ausgabe
    assert status["saldo"] == 1200.0 and status["gespart"] == 100.0
    assert status["kontostand"] == 2100.0                                  # 1000 + 2000 - 800 - 100
    assert status["budget_rest"] == 100.0
    assert status["text"] == "Saldo +1.200,00 € · Kontostand 2.100,00 € · Budget übrig 100,00 €"
    path = st.write_status(cfg, store, today=today)
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["saldo"] == 1200.0 and data["version"] == 1
    html = (path.parent / "status.html").read_text(encoding="utf-8")
    assert "<!doctype html>" in html and "1.200,00 €" in html and "Plutos" in html
    assert not list(path.parent.glob("*.plutos-tmp"))


def test_status_without_balance_or_budget(env):
    db, st, tmp, store, cfg, inc, out = _status_setup(env)
    status = st.build_status(store)
    assert status["kontostand"] is None and status["budget_limit"] is None
    assert status["saldo"] == 0.0 and status["text"] == "Saldo 0,00 €"
    st.write_status(cfg, store)   # darf mit None-Werten nicht scheitern (HTML)


def test_status_html_escapes_and_marks_negative(env):
    import datetime
    db, st, tmp, store, cfg, inc, out = _status_setup(env)
    store.add_transaction(datetime.date.today().isoformat(), -50.0, out, "<b>x</b>")
    html = st._status_html(st.build_status(store))
    assert "<b>" not in html and 'class="n neg' in html


def test_refresh_status_only_on_change_and_respects_options(env):
    db, st, tmp, store, cfg, inc, out = _status_setup(env)
    folder = Path(cfg.sync_dir) / "status"
    cfg.write_status = False
    assert st.refresh_status(cfg, store) is None and not folder.exists()
    cfg.write_status = True
    assert st.refresh_status(cfg, store) is not None
    assert st.refresh_status(cfg, store) is None                  # nichts geändert
    store.add_transaction("2026-06-05", -5.0, out, "x")
    assert st.refresh_status(cfg, store) is not None              # Datenänderung
    assert st.refresh_status(cfg, store, force=True) is not None  # erzwingen
    cfg.sync_dir = ""
    assert st.refresh_status(cfg, store, force=True) is None      # ohne Sync-Ordner nichts
    with pytest.raises(ValueError):
        st.write_status(cfg, store)


def test_status_option_persists_in_config(env):
    db, st, tmp = env
    cfg = st.SyncConfig(tmp / "c.json")
    assert cfg.write_status is True
    cfg.write_status = False
    cfg.save()
    assert st.SyncConfig(tmp / "c.json").write_status is False
