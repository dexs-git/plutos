"""Start-Test beider Oberflächen (übersprungen, wenn PySide6 bzw. GTK fehlen)."""
import importlib.util
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent


def _run(cmd):
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=240)
    assert "SMOKE-OK" in result.stdout, result.stdout[-2000:] + result.stderr[-3000:]


@pytest.mark.skipif(importlib.util.find_spec("PySide6") is None, reason="PySide6 nicht installiert")
def test_qt_ui_starts_and_every_tab_opens():
    _run([sys.executable, str(HERE / "ui_smoke_qt.py")])


def _gtk_python():
    """Python mit PyGObject (unter Linux oft das System-Python, nicht die venv)."""
    for exe in (sys.executable, "/usr/bin/python3", "/usr/bin/python3.12", "/usr/bin/python3.11", "/usr/bin/python3.10"):
        try:
            ok = subprocess.run([exe, "-c", "import gi; gi.require_version('Gtk','3.0'); from gi.repository import Gtk"],
                                capture_output=True, timeout=60).returncode == 0
        except (OSError, subprocess.SubprocessError):
            ok = False
        if ok:
            return exe
    return None


@pytest.mark.skipif(shutil.which("xvfb-run") is None or _gtk_python() is None,
                    reason="GTK3 oder xvfb nicht verfügbar")
def test_gtk_ui_starts_and_every_tab_opens():
    _run(["xvfb-run", "-a", _gtk_python(), str(HERE / "ui_smoke_gtk.py")])
