"""Synchronisation über einen Ordner (z. B. mit Syncthing) und Inbox-Import.

Gemeinsames Modul von Qt- und GTK-Version (die Dateien sind identisch);
es braucht nur die Standardbibliothek.

Zwei Bausteine:

1. SNAPSHOTS – Plutos schreibt beim Beenden eine Kopie der Datenbank in
   <Sync-Ordner>/snapshots/. Jedes Gerät hat dort genau EINE eigene Datei
   (plutos-<Gerät>-<ID>.db), die nur dieses Gerät schreibt – dadurch entstehen
   mit Syncthing & Co. keine Konfliktkopien. Beim Start erkennt Plutos neuere
   Stände anderer Geräte und bietet an, sie zu laden. Die laufende Datenbank
   liegt immer lokal und wird nie direkt synchronisiert (SQLite-Dateien
   sollten nicht live über Sync-Dienste geteilt werden).
   Das ist KEIN Zusammenführen: Es gewinnt jeweils ein ganzer Stand. Vor dem
   Laden wird der lokale Stand gesichert.

2. INBOX – Einträge vom Handy (oder anderen Quellen) landen als kleine
   Textdateien in einem Ordner und werden von Plutos zu Buchungen gemacht.
   Unterstützt: .json (ein Objekt oder eine Liste), .txt/.csv (eine Buchung
   je Zeile: Betrag;Kategorie;Beschreibung;Tags;Datum – hinten darf alles
   fehlen). Verarbeitete Dateien wandern nach verarbeitet/, fehlerhafte nach
   fehler/ (mit einer .fehler.txt, die den Grund nennt).

3. STATUS – Plutos schreibt außerdem <Sync-Ordner>/status/status.json und
   status.html mit den Kennzahlen des aktuellen Zeitraums (Saldo, Kontostand,
   Budget). Ein Handy-Kurzbefehl liest die Datei aus dem synchronisierten
   Ordner, ohne dass Plutos dort laufen muss.

Die geräteabhängige Einstellung (Sync-Ordner, Gerätename …) liegt bewusst in
einer eigenen Datei (sync.json im Datenordner) und NICHT in der Datenbank, damit
sie nicht von einem Snapshot eines anderen Geräts überschrieben wird."""
import datetime
import json
import os
import re
import shutil
import socket
import sqlite3
import time
import uuid
from pathlib import Path

# Einstellungen, die beim Laden eines fremden Snapshots lokal bleiben.
LOCAL_SETTING_KEYS = ("theme", "language")
SNAPSHOT_DIR = "snapshots"
INBOX_EXTENSIONS = (".json", ".txt", ".csv")
# Dateien jünger als so viele Sekunden werden übersprungen (evtl. noch im Transfer).
MIN_FILE_AGE_SECONDS = 2.0


def _now_utc():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def _safe(name):
    return re.sub(r"[^A-Za-z0-9._-]+", "-", name).strip("-") or "geraet"


class SyncConfig:
    """Geräteabhängige Sync-Einstellungen (JSON-Datei außerhalb der Datenbank)."""

    def __init__(self, path):
        self.path = Path(path)
        data = {}
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            pass
        self.sync_dir = data.get("sync_dir", "") or ""
        self.inbox_dir = data.get("inbox_dir", "") or ""
        self.device_id = data.get("device_id") or uuid.uuid4().hex
        self.device_name = data.get("device_name") or socket.gethostname() or "geraet"
        self.last_saved_at = data.get("last_saved_at", "") or ""
        self.loaded = dict(data.get("loaded", {}))     # Geräte-ID -> geladener Stand
        self.ignored = dict(data.get("ignored", {}))   # Geräte-ID -> ignorierter Stand
        self.auto_import_inbox = bool(data.get("auto_import_inbox", True))
        self.write_status = bool(data.get("write_status", True))        # status/status.json + .html für Kurzbefehle
        self.check_updates = bool(data.get("check_updates", True))      # Update-Hinweis beim Start
        self.update_skipped = data.get("update_skipped", "") or ""      # übersprungene Version (Tag)
        try:
            self.processed_keep_days = max(0, int(data.get("processed_keep_days", 14)))
        except (TypeError, ValueError):
            self.processed_keep_days = 14   # 0 = verarbeitete Dateien nie löschen
        if not data.get("device_id"):
            self.save()

    def save(self):
        data = {
            "sync_dir": self.sync_dir, "inbox_dir": self.inbox_dir,
            "device_id": self.device_id, "device_name": self.device_name,
            "last_saved_at": self.last_saved_at, "loaded": self.loaded,
            "ignored": self.ignored, "auto_import_inbox": self.auto_import_inbox,
            "processed_keep_days": self.processed_keep_days,
            "write_status": self.write_status,
            "check_updates": self.check_updates, "update_skipped": self.update_skipped,
        }
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_name(self.path.name + ".tmp")
        tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, self.path)

    @property
    def sync_enabled(self):
        return bool(self.sync_dir)

    def effective_inbox(self):
        """Inbox-Ordner: explizit gesetzt, sonst <Sync-Ordner>/inbox, sonst ''."""
        if self.inbox_dir:
            return self.inbox_dir
        if self.sync_dir:
            return str(Path(self.sync_dir) / "inbox")
        return ""


# ---------------------------------------------------------------------------
# Snapshots
# ---------------------------------------------------------------------------

def snapshot_path(cfg):
    name = f"plutos-{_safe(cfg.device_name)}-{cfg.device_id[:8]}.db"
    return Path(cfg.sync_dir) / SNAPSHOT_DIR / name


def write_snapshot(cfg, store):
    """Schreibt (atomar) den aktuellen Stand als eigenen Snapshot dieses Geräts
    in den Sync-Ordner. Rückgabe: Pfad der Snapshot-Datei."""
    if not cfg.sync_enabled:
        raise ValueError("Kein Sync-Ordner eingestellt.")
    final = snapshot_path(cfg)
    final.parent.mkdir(parents=True, exist_ok=True)
    tmp = final.with_name(final.name + ".plutos-tmp")
    if tmp.exists():
        tmp.unlink()
    store.conn.commit()
    saved_at = _now_utc()
    count = store.conn.execute("SELECT COUNT(*) FROM transactions").fetchone()[0]
    dst = sqlite3.connect(str(tmp))
    try:
        store.conn.backup(dst)
        dst.execute("CREATE TABLE IF NOT EXISTS sync_meta "
                    "(device_id TEXT, device_name TEXT, saved_at TEXT, tx_count INTEGER)")
        dst.execute("DELETE FROM sync_meta")
        dst.execute("INSERT INTO sync_meta VALUES (?, ?, ?, ?)",
                    (cfg.device_id, cfg.device_name, saved_at, count))
        dst.commit()
    finally:
        dst.close()
    os.replace(tmp, final)
    cfg.last_saved_at = saved_at
    cfg.save()
    return final


# ---------------------------------------------------------------------------
# Status für Kurzbefehle (status.json / status.html)
# ---------------------------------------------------------------------------

STATUS_DIR = "status"


def _eur(value, signed=False):
    """1234.5 -> '1.234,50 €' (deutsch), optional mit Vorzeichen."""
    if value is None:
        return "–"
    text = f"{abs(value):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    sign = "-" if value < -0.004 else ("+" if signed and value > 0.004 else "")
    return f"{sign}{text} €"


def build_status(store, today=None, now=None):
    """Kennzahlen des laufenden Zeitraums (Kalendermonat oder Zahltag-Zyklus,
    je nach Einstellung) als dict – Grundlage von status.json/status.html.
    Sparbeiträge zählen wie in Plutos nicht als Ausgabe; `gespart` nennt sie
    getrennt. kontostand/gesamtvermoegen sind None ohne Startguthaben."""
    today = today or datetime.date.today()
    now = now or datetime.datetime.now()
    key = store.current_period(today)
    start, end = store.period_bounds(key)
    summary = store.month_summary(key)
    saved = store.conn.execute(
        "SELECT COALESCE(SUM(-amount), 0) FROM transactions WHERE date >= ? AND date < ? AND amount < 0 "
        "AND category_id IN (SELECT id FROM categories WHERE is_savings = 1)", (start, end)).fetchone()[0]
    last_day = datetime.date.fromisoformat(end) - datetime.timedelta(days=1)
    income, expense = round(float(summary["income"]), 2), round(float(summary["expense"]), 2)
    balance = store.get_current_account_balance(today.isoformat())
    breakdown = store.get_balance_breakdown()
    rows = [r for r in store.budget_overview(key) if r["limit_amount"]]
    budget = None
    if rows:
        limit = round(sum(r["limit_amount"] for r in rows), 2)
        spent = round(sum(r["spent"] for r in rows), 2)
        budget = {"limit": limit, "ausgegeben": spent, "rest": round(limit - spent, 2)}
    status = {
        "version": 1,
        "stand": now.replace(microsecond=0).isoformat(),
        "zeitraum": key,
        "zeitraum_von": start,
        "zeitraum_bis": last_day.isoformat(),
        "einnahmen": income,
        "ausgaben": expense,
        "saldo": round(income - expense, 2),
        "gespart": round(float(saved), 2),
        "kontostand": None if balance is None else round(float(balance), 2),
        "gesamtvermoegen": None if breakdown is None else round(float(breakdown["total"]), 2),
        "budget_limit": budget["limit"] if budget else None,
        "budget_ausgegeben": budget["ausgegeben"] if budget else None,
        "budget_rest": budget["rest"] if budget else None,
    }
    parts = [f"Saldo {_eur(status['saldo'], True)}"]
    if status["kontostand"] is not None:
        parts.append(f"Kontostand {_eur(status['kontostand'])}")
    if budget:
        parts.append(f"Budget übrig {_eur(budget['rest'])}")
    status["text"] = " · ".join(parts)
    return status


def _status_html(st):
    def esc(text):
        return (str(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))

    def d(iso):
        return datetime.date.fromisoformat(iso).strftime("%d.%m.%Y")

    def row(label, value, cls=""):
        return f'<tr><td>{esc(label)}</td><td class="n {cls}">{esc(value)}</td></tr>'

    neg = lambda v: "neg" if v is not None and v < -0.004 else ""  # noqa: E731
    rows = [row("Einnahmen", _eur(st["einnahmen"])), row("Ausgaben", _eur(st["ausgaben"])),
            row("Saldo", _eur(st["saldo"], True), neg(st["saldo"]) + " big")]
    if st["gespart"]:
        rows.append(row("Davon zusätzlich gespart", _eur(st["gespart"])))
    if st["kontostand"] is not None:
        rows.append(row("Kontostand", _eur(st["kontostand"]), neg(st["kontostand"])))
        rows.append(row("Gesamtvermögen", _eur(st["gesamtvermoegen"]), neg(st["gesamtvermoegen"])))
    if st["budget_limit"] is not None:
        rows.append(row("Budget", f"{_eur(st['budget_ausgegeben'])} von {_eur(st['budget_limit'])}"))
        rows.append(row("Budget übrig", _eur(st["budget_rest"]), neg(st["budget_rest"])))
    stand = datetime.datetime.fromisoformat(st["stand"]).strftime("%d.%m.%Y %H:%M")
    return f"""<!doctype html>
<html lang="de"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Plutos – Saldo</title>
<style>
:root {{ color-scheme: light dark; --fg:#1d1d1f; --bg:#f5f5f7; --card:#fff; --muted:#6e6e73; --neg:#c62828; }}
@media (prefers-color-scheme: dark) {{ :root {{ --fg:#f5f5f7; --bg:#1c1c1e; --card:#2c2c2e; --muted:#98989d; --neg:#ff6b6b; }} }}
body {{ margin:0; padding:16px; background:var(--bg); color:var(--fg); font:17px -apple-system, system-ui, sans-serif; }}
.card {{ max-width:460px; margin:0 auto; background:var(--card); border-radius:16px; padding:18px 20px; }}
h1 {{ font-size:20px; margin:0 0 2px; }} .sub {{ color:var(--muted); font-size:14px; margin-bottom:14px; }}
table {{ width:100%; border-collapse:collapse; }} td {{ padding:8px 0; border-top:1px solid rgba(128,128,128,.25); }}
td.n {{ text-align:right; font-variant-numeric:tabular-nums; }} .big {{ font-size:22px; font-weight:600; }}
.neg {{ color:var(--neg); }} .foot {{ color:var(--muted); font-size:13px; margin-top:12px; }}
</style></head><body><div class="card">
<h1>Plutos</h1>
<div class="sub">{esc(d(st["zeitraum_von"]))} – {esc(d(st["zeitraum_bis"]))}</div>
<table>{"".join(rows)}</table>
<div class="foot">Stand: {esc(stand)} (Zeitpunkt der letzten Aktualisierung am Rechner)</div>
</div></body></html>
"""


def _atomic_write(path, text):
    tmp = path.with_name(path.name + ".plutos-tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def write_status(cfg, store, today=None):
    """Schreibt status.json und status.html in <Sync-Ordner>/status/.
    Rückgabe: Pfad der JSON-Datei."""
    if not cfg.sync_enabled:
        raise ValueError("Kein Sync-Ordner eingestellt.")
    status = build_status(store, today)
    folder = Path(cfg.sync_dir) / STATUS_DIR
    folder.mkdir(parents=True, exist_ok=True)
    _atomic_write(folder / "status.json", json.dumps(status, indent=2, ensure_ascii=False) + "\n")
    _atomic_write(folder / "status.html", _status_html(status))
    return folder / "status.json"


def refresh_status(cfg, store, force=False):
    """Schreibt die Statusdateien nur, wenn Sync-Ordner und Option aktiv sind und sich seit
    dem letzten Schreiben Daten oder der Tag geändert haben (billig genug für einen
    Timer). Rückgabe: Pfad oder None, wenn nichts zu tun war."""
    if not (cfg.sync_enabled and cfg.write_status):
        return None
    marker = (store.conn.total_changes, datetime.date.today())
    if not force and getattr(cfg, "_status_marker", None) == marker:
        return None
    path = write_status(cfg, store)
    cfg._status_marker = marker
    return path


def _read_meta(path):
    try:
        con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    except sqlite3.Error:
        return None
    try:
        row = con.execute("SELECT device_id, device_name, saved_at, tx_count FROM sync_meta").fetchone()
    except sqlite3.Error:
        return None
    finally:
        con.close()
    if not row:
        return None
    return {"path": Path(path), "device_id": row[0], "device_name": row[1],
            "saved_at": row[2], "tx_count": row[3]}


def list_remote_snapshots(cfg):
    """Snapshots ANDERER Geräte im Sync-Ordner, neueste zuerst."""
    if not cfg.sync_enabled:
        return []
    found = []
    for p in sorted((Path(cfg.sync_dir) / SNAPSHOT_DIR).glob("plutos-*.db")):
        meta = _read_meta(p)
        if meta and meta["device_id"] != cfg.device_id:
            found.append(meta)
    return sorted(found, key=lambda m: m["saved_at"], reverse=True)


def find_newer(cfg):
    """Snapshots anderer Geräte, die neuer sind als mein letzter eigener
    Stand bzw. als das, was ich von diesem Gerät zuletzt geladen habe, und die
    ich nicht ausdrücklich ignoriert habe."""
    newer = []
    for meta in list_remote_snapshots(cfg):
        dev = meta["device_id"]
        known = max(cfg.last_saved_at, cfg.loaded.get(dev, ""))
        if meta["saved_at"] > known and cfg.ignored.get(dev) != meta["saved_at"]:
            newer.append(meta)
    return newer


def ignore_snapshot(cfg, meta):
    cfg.ignored[meta["device_id"]] = meta["saved_at"]
    cfg.save()


def load_snapshot(cfg, store, meta, backup_dir):
    """Ersetzt den lokalen Stand durch den Snapshot. Vorher wird der lokale
    Stand nach backup_dir gesichert. Geräteabhängige Einstellungen
    (Design, Sprache) bleiben erhalten. Rückgabe: Pfad der Sicherung."""
    src_path = Path(meta["path"])
    check = sqlite3.connect(f"file:{src_path}?mode=ro", uri=True)
    try:
        ok = check.execute("PRAGMA quick_check").fetchone()[0]
    finally:
        check.close()
    if ok != "ok":
        raise ValueError(f"Snapshot ist beschädigt ({ok}).")

    backup_dir = Path(backup_dir)
    backup_dir.mkdir(parents=True, exist_ok=True)
    backup = backup_dir / f"vor-sync-{time.strftime('%Y%m%d-%H%M%S')}.db"
    bk = sqlite3.connect(str(backup))
    try:
        store.conn.backup(bk)
    finally:
        bk.close()

    keep = {}
    for key in LOCAL_SETTING_KEYS:
        row = store.conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
        if row:
            keep[key] = row[0]

    src = sqlite3.connect(f"file:{src_path}?mode=ro", uri=True)
    try:
        src.backup(store.conn)
    finally:
        src.close()
    store.conn.execute("DROP TABLE IF EXISTS sync_meta")
    for key, value in keep.items():
        store.set_setting(key, value)
    store._migrate_schema()
    store.conn.commit()

    cfg.loaded[meta["device_id"]] = meta["saved_at"]
    cfg.ignored.pop(meta["device_id"], None)
    cfg.save()
    return backup


# ---------------------------------------------------------------------------
# Inbox
# ---------------------------------------------------------------------------

_DATE_FORMATS = ("%Y-%m-%d", "%d.%m.%Y", "%d.%m.%y", "%d/%m/%Y")


def parse_amount(text):
    """'12,50', '-12.50', '1.234,56 €', '12,5€' → float. Wirft ValueError."""
    s = str(text).strip().replace("€", "").replace("EUR", "").replace(" ", "").replace(" ", "")
    if not s:
        raise ValueError("Betrag fehlt")
    neg = s.startswith("-") or s.startswith("−")
    s = s.lstrip("+-−")
    if "," in s and "." in s:
        # das letzte Trennzeichen ist das Dezimalzeichen
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    elif "," in s:
        s = s.replace(",", ".")
    elif s.count(".") > 1:
        s = s.replace(".", "")
    value = float(s)
    return -value if neg else value


def parse_date(text):
    s = str(text).strip()
    for fmt in _DATE_FORMATS:
        try:
            return datetime.datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"Datum nicht lesbar: {text}")


_KEYS = {
    "betrag": "amount", "amount": "amount",
    "kategorie": "category", "category": "category",
    "beschreibung": "description", "description": "description", "text": "description",
    "tags": "tags", "tag": "tags",
    "datum": "date", "date": "date",
    "id": "id", "art": "kind", "kind": "kind",
    "konto": "account", "account": "account",
}


def _entry_from_dict(raw):
    entry = {}
    for k, v in raw.items():
        key = _KEYS.get(str(k).strip().lower())
        if key and v is not None:
            entry[key] = v
    return entry


def _entries_from_text(text):
    entries = []
    for line in text.splitlines():
        if not line.strip():
            continue
        parts = [p.strip() for p in line.split(";")]
        if parts[0].lower() in ("betrag", "amount"):
            continue   # Kopfzeile
        if len(parts) < 2:
            raise ValueError(f"Zeile braucht mindestens „Betrag;Kategorie“: {line!r}")
        entry = {"amount": parts[0], "category": parts[1]}
        if len(parts) > 2 and parts[2]:
            entry["description"] = parts[2]
        if len(parts) > 3 and parts[3]:
            entry["tags"] = parts[3]
        if len(parts) > 4 and parts[4]:
            entry["date"] = parts[4]
        if len(parts) > 5 and parts[5]:
            entry["account"] = parts[5]
        entries.append(entry)
    return entries


def parse_inbox_file(path):
    """Liest eine Inbox-Datei und liefert eine Liste von Roh-Einträgen (dicts)."""
    text = Path(path).read_text(encoding="utf-8-sig")
    if Path(path).suffix.lower() == ".json":
        data = json.loads(text)
        items = data if isinstance(data, list) else [data]
        return [_entry_from_dict(i) for i in items if isinstance(i, dict)]
    return _entries_from_text(text)


def _resolve_entry(store, entry, default_date):
    """Prüft einen Roh-Eintrag und macht daraus Buchungsdaten; wirft ValueError."""
    if "amount" not in entry:
        raise ValueError("Betrag fehlt")
    amount = parse_amount(entry["amount"])
    name = str(entry.get("category", "")).strip()
    cats = store.conn.execute("SELECT id, name, kind FROM categories").fetchall()
    if name.lower() in ("", "?", "auto"):
        # Keine Kategorie angegeben: Kategorie-Regel anhand der Beschreibung
        text = str(entry.get("description", "")).strip()
        suggested = store.suggest_category(text)
        if suggested is None:
            raise ValueError("Kategorie fehlt und keine Regel passt" if not text else
                             f"Kategorie fehlt und keine Regel passt zu „{text}“")
        name = suggested["name"]
    match = next((c for c in cats if c["name"].strip().lower() == name.lower()), None)
    kind_hint = str(entry.get("kind", "")).strip().lower()
    if match is None:
        if kind_hint in ("ausgabe", "einnahme"):
            category_id = store.get_or_create_category(name, kind_hint, "•")["id"]
            kind = kind_hint
        else:
            raise ValueError(f"Kategorie „{name}“ unbekannt")
    else:
        category_id, kind = match["id"], match["kind"]
    amount = abs(amount) if kind == "einnahme" else -abs(amount)
    account_id = None
    account_name = str(entry.get("account", "")).strip()
    if account_name:
        account_id = store.resolve_account_id(account_name)
        if account_id is None:
            raise ValueError(f"Konto „{account_name}“ unbekannt")
    date = parse_date(entry["date"]) if entry.get("date") else default_date
    return {
        "date": date.isoformat(), "amount": round(amount, 2), "category_id": category_id,
        "description": str(entry.get("description", "")).strip(),
        "tags": entry.get("tags", ""), "id": str(entry["id"]).strip() if entry.get("id") else None,
        "account_id": account_id,
    }


def _unique_target(folder, name):
    target = folder / name
    n = 1
    while target.exists():
        target = folder / f"{Path(name).stem}-{n}{Path(name).suffix}"
        n += 1
    return target


def cleanup_processed(inbox_dir, keep_days, now=None):
    """Löscht Dateien im Unterordner verarbeitet/, die älter als keep_days Tage
    sind (Alter = Änderungsdatum der Datei). keep_days 0 = nie löschen. Fasst
    nur verarbeitet/ an, nie die Inbox selbst oder fehler/. Gibt die Anzahl
    gelöschter Dateien zurück."""
    if not inbox_dir or keep_days <= 0:
        return 0
    folder = Path(inbox_dir) / "verarbeitet"
    if not folder.is_dir():
        return 0
    now = now if now is not None else time.time()
    limit = now - keep_days * 86400
    removed = 0
    for path in folder.iterdir():
        try:
            if path.is_file() and not path.is_symlink() and path.stat().st_mtime < limit:
                path.unlink()
                removed += 1
        except OSError:
            continue
    return removed


def import_inbox(store, inbox_dir, now=None):
    """Importiert alle Dateien aus dem Inbox-Ordner.

    Rückgabe: {"imported": Anzahl Buchungen, "files": Anzahl Dateien,
               "errors": [(Dateiname, Grund), …]}.
    Eine Datei wird nur ganz oder gar nicht importiert. Entdeckt eine Datei
    einen Fehler, wandert sie samt Fehlertext nach fehler/."""
    result = {"imported": 0, "files": 0, "errors": [], "ids": [], "duplicates": 0}
    inbox = Path(inbox_dir) if inbox_dir else None
    if not inbox or not inbox.is_dir():
        return result
    now = now if now is not None else time.time()
    store.conn.execute("CREATE TABLE IF NOT EXISTS inbox_imports (id TEXT PRIMARY KEY)")

    for path in sorted(inbox.iterdir()):
        if (not path.is_file() or path.name.startswith(".")
                or path.suffix.lower() not in INBOX_EXTENSIONS):
            continue
        if now - path.stat().st_mtime < MIN_FILE_AGE_SECONDS:
            continue   # evtl. noch im Transfer
        file_date = datetime.date.fromtimestamp(path.stat().st_mtime)
        try:
            raw_entries = parse_inbox_file(path)
            if not raw_entries:
                raise ValueError("Keine Buchung in der Datei gefunden")
            resolved = [_resolve_entry(store, e, file_date) for e in raw_entries]
        except (ValueError, OSError, UnicodeDecodeError) as exc:
            reason = str(exc) or exc.__class__.__name__
            result["errors"].append((path.name, reason))
            err_dir = inbox / "fehler"
            err_dir.mkdir(exist_ok=True)
            target = _unique_target(err_dir, path.name)
            shutil.move(str(path), target)
            target.with_name(target.name + ".fehler.txt").write_text(reason + "\n", encoding="utf-8")
            continue

        for r in resolved:
            if r["id"]:
                if store.conn.execute("SELECT 1 FROM inbox_imports WHERE id = ?", (r["id"],)).fetchone():
                    continue    # schon importiert (z. B. doppelt übertragen)
                store.conn.execute("INSERT INTO inbox_imports (id) VALUES (?)", (r["id"],))
            new_id = store.add_transaction(r["date"], r["amount"], r["category_id"],
                                           r["description"], tags=r["tags"],
                                           account_id=r["account_id"])
            result["ids"].append(new_id)
            result["imported"] += 1
        store.conn.commit()
        done_dir = inbox / "verarbeitet"
        done_dir.mkdir(exist_ok=True)
        shutil.move(str(path), _unique_target(done_dir, path.name))
        result["files"] += 1
    # Mögliche Duplikate: eine andere Buchung am selben Tag mit demselben Betrag
    result["duplicate_ids"] = []
    for new_id in result["ids"]:
        row = store.get_transaction(new_id)
        if row and store.similar_transactions(row["date"], row["amount"], exclude_id=new_id):
            result["duplicate_ids"].append(new_id)
    result["duplicates"] = len(result["duplicate_ids"])
    return result


def format_saved_at(saved_at):
    """ISO-Zeitstempel (UTC) → lokale Anzeige „TT.MM.JJJJ HH:MM“."""
    try:
        dt = datetime.datetime.strptime(saved_at, "%Y-%m-%dT%H:%M:%S.%fZ")
        dt = dt.replace(tzinfo=datetime.timezone.utc).astimezone()
        return dt.strftime("%d.%m.%Y %H:%M")
    except ValueError:
        return saved_at


def describe_inbox_result(result, tr):
    """Meldungstext (Liste von Zeilen) zu einem import_inbox-Ergebnis."""
    lines = []
    if result["imported"]:
        lines.append(tr('{0} Buchung(en) aus {1} Datei(en) importiert.').format(
            result["imported"], result["files"]))
    if result.get("duplicates"):
        lines.append(tr('{0} davon sind mögliche Duplikate (gleicher Tag, gleicher Betrag).').format(
            result["duplicates"]))
    if result["errors"]:
        detail = "; ".join(f"{name}: {reason}" for name, reason in result["errors"][:5])
        lines.append(tr('Fehlerhafte Dateien ({0}): {1} – sie liegen im Unterordner „fehler“.').format(
            len(result["errors"]), detail))
    return lines
