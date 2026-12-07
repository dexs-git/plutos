"""gtk/ und qt/ teilen sich Logik als Kopien. Dieser Test verhindert, dass sie auseinanderlaufen."""
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SHARED = ["i18n.py", "self_update.py", "update_check.py", "report_pdf.py", "sync_tools.py", "version.py"]


@pytest.mark.parametrize("name", SHARED)
def test_shared_module_is_identical(name):
    assert (ROOT / "qt" / name).read_bytes() == (ROOT / "gtk" / name).read_bytes(), \
        f"qt/{name} und gtk/{name} weichen ab – eine Kopie nach der anderen überschreiben (cp qt/{name} gtk/{name})"


def test_db_class_is_identical():
    def body(path):
        text = path.read_text(encoding="utf-8")
        return text[text.index("class FinanceStore"):]
    assert body(ROOT / "qt" / "db.py") == body(ROOT / "gtk" / "db.py"), \
        "FinanceStore in qt/db.py und gtk/db.py weicht ab (nur Kopfbereich/Datenordner dürfen sich unterscheiden)"
