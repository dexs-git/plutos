"""
Dialoge für die Qt-Variante von HaushaltsBuch.

Nutzt QDateEdit (mit Kalender-Popup) statt manuell geparster Text-Datumsfelder
wie in der GTK-Version - robuster und komfortabler, kein eigener
Datums-Parser mehr nötig.
"""

import datetime

from PySide6.QtWidgets import (
    QCompleter,
    QDialog, QVBoxLayout, QGridLayout, QHBoxLayout, QLabel, QLineEdit,
    QComboBox, QDoubleSpinBox, QDateEdit, QCheckBox, QPushButton,
    QDialogButtonBox, QTableWidget, QTableWidgetItem, QHeaderView,
    QAbstractItemView, QToolButton, QToolTip, QMessageBox, QWidget, QSpinBox,
)
from PySide6.QtCore import Qt, QDate

from i18n import tr, months
from db import FinanceStore
from charts import fmt_amount

ICON_PICKER_CHOICES = [
    "💶", "💼", "🏠", "🛒", "🍔", "☕", "🚌", "🚗", "⛽", "✈️",
    "🎉", "🎬", "🎮", "📱", "💻", "👕", "💊", "🏥", "🛡️", "📚",
    "🎓", "🐶", "🐱", "🎸", "⚽", "🏋️", "🎁", "💰", "📦", "➕",
]


def make_help_button(text):
    """Kleiner '?'-Button: zeigt beim Klick (und beim Hovern) eine kurze
    Erklärung. Pendant zu _help_button() in der GTK-Version."""
    button = QToolButton()
    button.setText("?")
    button.setToolTip(text)
    button.setFixedSize(22, 22)
    button.setAutoRaise(True)
    button.clicked.connect(
        lambda: QToolTip.showText(button.mapToGlobal(button.rect().bottomLeft()), text, button)
    )
    return button


def _qdate_to_iso(qdate: QDate) -> str:
    return qdate.toString("yyyy-MM-dd")


def _iso_to_qdate(iso_text: str) -> QDate:
    return QDate.fromString(iso_text, "yyyy-MM-dd")


class TransactionDialog(QDialog):
    """Dialog zum Hinzufügen ODER Bearbeiten einer Buchung. Wird `existing`
    übergeben, läuft der Dialog im Bearbeiten-Modus: Felder sind
    vorausgefüllt, die Option "wiederkehrend" ist ausgeblendet (bearbeitet
    wird immer nur die einzelne Buchung, nicht die Vorlage)."""

    def __init__(self, parent, store: FinanceStore, default_date: datetime.date, existing=None):
        super().__init__(parent)
        self.store = store
        self.existing = existing
        self.setWindowTitle(tr('Buchung bearbeiten') if existing else tr('Buchung hinzufügen'))
        self.setMinimumWidth(380)

        layout = QVBoxLayout(self)
        grid = QGridLayout()
        layout.addLayout(grid)

        grid.addWidget(QLabel(tr('Art:')), 0, 0)
        self.kind_combo = QComboBox()
        self.kind_combo.addItem(tr('Ausgabe'), "ausgabe")
        self.kind_combo.addItem(tr('Einnahme'), "einnahme")
        default_kind = existing["kind"] if existing else "ausgabe"
        self.kind_combo.setCurrentIndex(0 if default_kind == "ausgabe" else 1)
        self.kind_combo.currentIndexChanged.connect(self._reload_categories)
        grid.addWidget(self.kind_combo, 0, 1)

        grid.addWidget(QLabel(tr('Kategorie:')), 1, 0)
        self.category_combo = QComboBox()
        grid.addWidget(self.category_combo, 1, 1)
        self._reload_categories(preselect=existing["category_id"] if existing else None)

        grid.addWidget(QLabel(tr('Betrag (€):')), 2, 0)
        self.amount_spin = QDoubleSpinBox()
        self.amount_spin.setRange(0, 1_000_000)
        self.amount_spin.setDecimals(2)
        self.amount_spin.setSuffix(" €")
        self.amount_spin.setValue(abs(existing["amount"]) if existing else 0)
        grid.addWidget(self.amount_spin, 2, 1)

        grid.addWidget(QLabel(tr('Datum:')), 3, 0)
        self.date_edit = QDateEdit()
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDisplayFormat("dd.MM.yyyy")
        initial_date = datetime.date.fromisoformat(existing["date"]) if existing else default_date
        self.date_edit.setDate(QDate(initial_date.year, initial_date.month, initial_date.day))
        grid.addWidget(self.date_edit, 3, 1)

        grid.addWidget(QLabel(tr('Beschreibung:')), 4, 0)
        self.description_edit = QLineEdit(existing["description"] if existing else "")
        grid.addWidget(self.description_edit, 4, 1)
        # Kategorie-Regeln: beim Tippen der Beschreibung die Kategorie vorschlagen,
        # solange man Art/Kategorie nicht selbst angefasst hat (nur bei neuen Buchungen).
        self._category_touched = bool(existing)
        self.category_combo.activated.connect(self._mark_category_touched)
        self.kind_combo.activated.connect(self._mark_category_touched)
        self.description_edit.textEdited.connect(self._on_description_edited)

        grid.addWidget(QLabel(tr('Tags:')), 5, 0)
        self.tags_edit = QLineEdit(
            ", ".join(store.split_tags(existing["tags"])) if existing else "")
        self.tags_edit.setPlaceholderText(tr('z. B. Urlaub, Geschenk (mit Komma trennen)'))
        completer = QCompleter(store.list_tags(), self)
        completer.setCaseSensitivity(Qt.CaseInsensitive)
        self.tags_edit.setCompleter(completer)
        grid.addWidget(self.tags_edit, 5, 1)

        self.accounts = store.list_accounts()
        grid.addWidget(QLabel(tr('Konto:')), 6, 0)
        self.account_combo = QComboBox()
        current_account = (existing["account_id"] if existing and existing["account_id"] is not None
                           else store.default_account_id())
        for acc in self.accounts:
            self.account_combo.addItem(f"{acc['icon']} {acc['name']}", acc["id"])
            if acc["id"] == current_account:
                self.account_combo.setCurrentIndex(self.account_combo.count() - 1)
        grid.addWidget(self.account_combo, 6, 1)
        if len(self.accounts) < 2:      # ohne weitere Konten keine Auswahl anzeigen
            self.account_combo.hide()
            grid.itemAtPosition(6, 0).widget().hide()

        if not existing:
            self.recurring_check = QCheckBox(tr('Wiederkehrende Buchung'))
            self.recurring_check.toggled.connect(self._on_recurring_toggled)
            grid.addWidget(self.recurring_check, 7, 0, 1, 2)

            self.frequency_combo = QComboBox()
            self.frequency_combo.addItem(tr('Wöchentlich'), "woechentlich")
            self.frequency_combo.addItem(tr('Monatlich'), "monatlich")
            self.frequency_combo.addItem(tr('Jährlich'), "jaehrlich")
            self.frequency_combo.setCurrentIndex(1)
            self.frequency_combo.setEnabled(False)
            grid.addWidget(self.frequency_combo, 8, 0, 1, 2)
        else:
            self.recurring_check = None
            if existing["recurring_template_id"] is not None:
                note = QLabel(
                    tr('Diese Buchung stammt aus einer wiederkehrenden Vorlage. Änderungen betreffen nur diese einzelne Buchung.')
                )
                note.setWordWrap(True)
                grid.addWidget(note, 7, 0, 1, 2)

        self.rule_hint = QLabel("")
        self.rule_hint.setEnabled(False)
        self.rule_hint.hide()
        layout.addWidget(self.rule_hint)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _mark_category_touched(self, *_args):
        self._category_touched = True
        self.rule_hint.hide()

    def _on_description_edited(self, text):
        if self._category_touched:
            return
        cat = self.store.suggest_category(text)
        if cat is None:
            self.rule_hint.hide()
            return
        index = self.kind_combo.findData(cat["kind"])
        if index >= 0 and index != self.kind_combo.currentIndex():
            self.kind_combo.setCurrentIndex(index)      # lädt die Kategorien neu
        index = self.category_combo.findData(cat["id"])
        if index >= 0:
            self.category_combo.setCurrentIndex(index)
        self.rule_hint.setText(tr('Kategorie nach Regel vorgeschlagen: {0} {1}').format(
            cat["icon"], cat["name"]))
        self.rule_hint.show()

    def find_similar(self):
        """Bereits vorhandene Buchungen am selben Tag mit demselben Betrag (mögliche
        Duplikate) – nur beim Anlegen einer einzelnen, nicht wiederkehrenden Buchung."""
        if self.existing or (self.recurring_check is not None and self.recurring_check.isChecked()):
            return []
        kind = self.kind_combo.currentData()
        raw = self.amount_spin.value()
        amount = raw if kind == "einnahme" else -raw
        if raw <= 0:
            return []
        return self.store.similar_transactions(_qdate_to_iso(self.date_edit.date()), amount)

    def _reload_categories(self, *_args, preselect=None):
        kind = self.kind_combo.currentData()
        self.category_combo.clear()
        active_index = 0
        for i, cat in enumerate(self.store.list_categories(kind=kind)):
            self.category_combo.addItem(f"{cat['icon']} {cat['name']}", cat["id"])
            if preselect and cat["id"] == preselect:
                active_index = i
        self.category_combo.setCurrentIndex(active_index)

    def _on_recurring_toggled(self, active):
        self.frequency_combo.setEnabled(active)

    def save(self):
        kind = self.kind_combo.currentData()
        category_id = self.category_combo.currentData()
        raw_amount = self.amount_spin.value()
        amount = raw_amount if kind == "einnahme" else -raw_amount
        description = self.description_edit.text().strip()
        date_iso = _qdate_to_iso(self.date_edit.date())
        # Für Hinweise nach dem Speichern (z. B. Budget-Warnung)
        self.last_saved = {"category_id": category_id, "date": date_iso, "amount": amount}

        if self.existing:
            self.store.update_transaction(self.existing["id"], date_iso, amount,
                                           category_id, description,
                                           tags=self.tags_edit.text(),
                                           account_id=self.account_combo.currentData())
        elif self.recurring_check is not None and self.recurring_check.isChecked():
            frequency = self.frequency_combo.currentData()
            self.store.add_recurring_template(category_id, amount, description,
                                               frequency, date_iso,
                                               tags=self.tags_edit.text())
        else:
            self.store.add_transaction(date_iso, amount, category_id, description,
                                       tags=self.tags_edit.text(),
                                       account_id=self.account_combo.currentData())


class RecurringTemplateEditDialog(QDialog):
    """Bearbeitet eine wiederkehrende Vorlage. Änderungen wirken sich nur auf
    zukünftige Buchungen aus; vergangene bleiben als historischer Stand
    unverändert (siehe update_recurring_template in db.py)."""

    def __init__(self, parent, store: FinanceStore, template):
        super().__init__(parent)
        self.store = store
        self.template = template
        self.setWindowTitle(tr('Wiederkehrende Vorlage bearbeiten'))
        self.setMinimumWidth(380)

        layout = QVBoxLayout(self)
        grid = QGridLayout()
        layout.addLayout(grid)

        grid.addWidget(QLabel(tr('Art:')), 0, 0)
        self.kind_combo = QComboBox()
        self.kind_combo.addItem(tr('Ausgabe'), "ausgabe")
        self.kind_combo.addItem(tr('Einnahme'), "einnahme")
        self.kind_combo.setCurrentIndex(0 if template["kind"] == "ausgabe" else 1)
        self.kind_combo.currentIndexChanged.connect(
            lambda: self._reload_categories(preselect=template["category_id"]))
        grid.addWidget(self.kind_combo, 0, 1)

        grid.addWidget(QLabel(tr('Kategorie:')), 1, 0)
        self.category_combo = QComboBox()
        grid.addWidget(self.category_combo, 1, 1)
        self._reload_categories(preselect=template["category_id"])

        grid.addWidget(QLabel(tr('Betrag (€):')), 2, 0)
        self.amount_spin = QDoubleSpinBox()
        self.amount_spin.setRange(0, 1_000_000)
        self.amount_spin.setDecimals(2)
        self.amount_spin.setValue(abs(template["amount"]))
        grid.addWidget(self.amount_spin, 2, 1)

        grid.addWidget(QLabel(tr('Beschreibung:')), 3, 0)
        self.description_edit = QLineEdit(template["description"] or "")
        grid.addWidget(self.description_edit, 3, 1)

        grid.addWidget(QLabel(tr('Tags:')), 4, 0)
        self.tags_edit = QLineEdit(", ".join(store.split_tags(template["tags"])))
        self.tags_edit.setPlaceholderText(tr('z. B. Urlaub, Geschenk (mit Komma trennen)'))
        grid.addWidget(self.tags_edit, 4, 1)

        grid.addWidget(QLabel(tr('Häufigkeit:')), 5, 0)
        self.frequency_combo = QComboBox()
        self.frequency_combo.addItem(tr('Wöchentlich'), "woechentlich")
        self.frequency_combo.addItem(tr('Monatlich'), "monatlich")
        self.frequency_combo.addItem(tr('Jährlich'), "jaehrlich")
        freq_index = {"woechentlich": 0, "monatlich": 1, "jaehrlich": 2}[template["frequency"]]
        self.frequency_combo.setCurrentIndex(freq_index)
        grid.addWidget(self.frequency_combo, 5, 1)

        grid.addWidget(QLabel(tr('Startdatum:')), 6, 0)
        self.start_date_edit = QDateEdit()
        self.start_date_edit.setCalendarPopup(True)
        self.start_date_edit.setDisplayFormat("dd.MM.yyyy")
        self.start_date_edit.setDate(_iso_to_qdate(template["start_date"]))
        grid.addWidget(self.start_date_edit, 6, 1)

        self.no_end_check = QCheckBox(tr('Läuft unbegrenzt weiter'))
        self.no_end_check.setChecked(template["end_date"] is None)
        self.no_end_check.toggled.connect(lambda checked: self.end_date_edit.setEnabled(not checked))
        grid.addWidget(self.no_end_check, 7, 0, 1, 2)

        grid.addWidget(QLabel(tr('Enddatum:')), 8, 0)
        self.end_date_edit = QDateEdit()
        self.end_date_edit.setCalendarPopup(True)
        self.end_date_edit.setDisplayFormat("dd.MM.yyyy")
        if template["end_date"]:
            self.end_date_edit.setDate(_iso_to_qdate(template["end_date"]))
        else:
            self.end_date_edit.setDate(QDate.currentDate())
        self.end_date_edit.setEnabled(template["end_date"] is not None)
        grid.addWidget(self.end_date_edit, 8, 1)

        note = QLabel(
            tr('Änderungen wirken standardmäßig nur auf zukünftige Buchungen (ab heute) – bereits vergangene bleiben als historischer Stand unverändert (z. B. sinnvoll bei einer Gehaltserhöhung: alte Monate zeigen weiterhin den alten Betrag).')
        )
        note.setWordWrap(True)
        grid.addWidget(note, 9, 0, 1, 2)

        self.apply_to_past_check = QCheckBox(
            tr('Änderungen auch auf bereits vergangene Buchungen anwenden (überschreibt deren bisherige Werte rückwirkend)')
        )
        grid.addWidget(self.apply_to_past_check, 10, 0, 1, 2)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _reload_categories(self, preselect=None):
        kind = self.kind_combo.currentData()
        self.category_combo.clear()
        active_index = 0
        for i, cat in enumerate(self.store.list_categories(kind=kind)):
            self.category_combo.addItem(f"{cat['icon']} {cat['name']}", cat["id"])
            if preselect and cat["id"] == preselect:
                active_index = i
        self.category_combo.setCurrentIndex(active_index)

    def save(self):
        kind = self.kind_combo.currentData()
        category_id = self.category_combo.currentData()
        raw_amount = self.amount_spin.value()
        amount = raw_amount if kind == "einnahme" else -raw_amount
        description = self.description_edit.text().strip()
        frequency = self.frequency_combo.currentData()
        start_date = _qdate_to_iso(self.start_date_edit.date())
        end_date = None if self.no_end_check.isChecked() else _qdate_to_iso(self.end_date_edit.date())

        self.store.update_recurring_template(
            self.template["id"], category_id, amount, description, frequency,
            start_date, end_date,
            apply_to_past=self.apply_to_past_check.isChecked(),
            tags=self.tags_edit.text(),
        )


class RecurringTemplatesDialog(QDialog):
    def __init__(self, parent, store: FinanceStore):
        super().__init__(parent)
        self.store = store
        self.setWindowTitle(tr('Wiederkehrende Vorlagen'))
        self.resize(650, 380)

        layout = QVBoxLayout(self)

        info = QLabel(
            tr('Läuft eine Vorlage weiter, werden ihre Buchungen automatisch für jeden Monat erzeugt, den du dir im Kalender ansiehst – unbegrenzt, bis du sie hier löschst. Tipp: Doppelklick auf eine Vorlage öffnet sie zum Bearbeiten.')
        )
        info.setWordWrap(True)
        layout.addWidget(info)

        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(
            [tr('Kategorie'), tr('Betrag'), tr('Häufigkeit'), tr('Start'), tr('Ende')])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.itemDoubleClicked.connect(self._on_edit)
        layout.addWidget(self.table)

        btn_box = QHBoxLayout()
        layout.addLayout(btn_box)

        edit_btn = QPushButton(tr('Bearbeiten'))
        edit_btn.clicked.connect(self._on_edit)
        btn_box.addWidget(edit_btn)

        del_btn = QPushButton(tr('Löschen (inkl. künftiger Buchungen)'))
        del_btn.clicked.connect(self._on_delete)
        btn_box.addWidget(del_btn)
        btn_box.addStretch()

        close_btn = QPushButton(tr('Schließen'))
        close_btn.clicked.connect(self.accept)
        btn_box.addWidget(close_btn)

        self._refresh()

    def _refresh(self):
        freq_names = {"woechentlich": tr('Wöchentlich'), "monatlich": tr('Monatlich'),
                      "jaehrlich": tr('Jährlich')}
        templates = self.store.list_recurring_templates()
        self.table.setRowCount(len(templates))
        for row, t in enumerate(templates):
            values = [
                f"{t['icon']} {t['category_name']}", fmt_amount(t["amount"]),
                freq_names.get(t["frequency"], t["frequency"]),
                t["start_date"], t["end_date"] or tr('läuft weiter'),
            ]
            for col, value in enumerate(values):
                item = QTableWidgetItem(value)
                item.setData(Qt.UserRole, t["id"])
                self.table.setItem(row, col, item)

    def _selected_template_id(self):
        row = self.table.currentRow()
        if row < 0:
            return None
        return self.table.item(row, 0).data(Qt.UserRole)

    def _on_edit(self, *_args):
        template_id = self._selected_template_id()
        if template_id is None:
            return
        template = self.store.get_recurring_template(template_id)
        dialog = RecurringTemplateEditDialog(self, self.store, template)
        if dialog.exec() == QDialog.Accepted:
            dialog.save()
            self._refresh()

    def _on_delete(self):
        template_id = self._selected_template_id()
        if template_id is None:
            return

        box = QMessageBox(
            QMessageBox.Warning, tr('Wiederkehrende Vorlage löschen?'),
            tr('Zukünftige (heute oder später datierte) Buchungen dieser Vorlage werden dabei immer entfernt.'),
            QMessageBox.Ok | QMessageBox.Cancel, parent=self,
        )
        past_check = QCheckBox(tr('Auch bereits vergangene Buchungen dieser Vorlage löschen'))
        box.setCheckBox(past_check)
        response = box.exec()

        if response == QMessageBox.Ok:
            self.store.delete_recurring_template(
                template_id, delete_past_transactions=past_check.isChecked())
            self._refresh()


class ReminderSettingsDialog(QDialog):
    """Legt fest, für welche Budgets die Übersicht erinnern soll
    (z. B. Miete abwählen, weil sie jeden Monat ausgeschöpft ist)."""

    def __init__(self, parent, store: FinanceStore, month):
        super().__init__(parent)
        self.store = store
        self.setWindowTitle(tr('Budget-Erinnerungen'))
        self.setMinimumWidth(420)
        layout = QVBoxLayout(self)
        info = QLabel(tr('Für abgehakte Budgets zeigt die Übersicht Erinnerungen an (ab 80 % verbraucht). Nicht abgehakte Budgets bleiben still.'))
        info.setWordWrap(True)
        layout.addWidget(info)
        muted = store.muted_budget_reminders()
        self.checks = []
        for r in store.budget_overview(month):
            if not r["limit_amount"] and r["category_id"] not in muted:
                continue
            cb = QCheckBox(f"{r['icon']}  {r['category_name']}")
            cb.setChecked(r["category_id"] not in muted)
            layout.addWidget(cb)
            self.checks.append((r["category_id"], cb))
        if not self.checks:
            layout.addWidget(QLabel(tr('Noch keine Budgets gesetzt.')))
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def save(self):
        for category_id, cb in self.checks:
            self.store.set_budget_reminder(category_id, cb.isChecked())


class BudgetDialog(QDialog):
    def __init__(self, parent, store: FinanceStore, month, preselect_category_id=None):
        super().__init__(parent)
        self.store = store
        self.month = month
        self.setWindowTitle(tr('Budget setzen'))
        self.setMinimumWidth(400)

        layout = QVBoxLayout(self)
        grid = QGridLayout()
        layout.addLayout(grid)

        grid.addWidget(QLabel(tr('Kategorie:')), 0, 0)
        self.category_combo = QComboBox()
        active_index = 0
        for i, cat in enumerate(store.list_categories(kind="ausgabe")):
            self.category_combo.addItem(f"{cat['icon']} {cat['name']}", cat["id"])
            if preselect_category_id and cat["id"] == preselect_category_id:
                active_index = i
        self.category_combo.setCurrentIndex(active_index)
        grid.addWidget(self.category_combo, 0, 1)

        grid.addWidget(QLabel(tr('Monatsbudget ab {0} (€):').format(
            f"{months()[month.month - 1]} {month.year}")), 1, 0)
        self.amount_spin = QDoubleSpinBox()
        self.amount_spin.setRange(0, 1_000_000)
        self.amount_spin.setDecimals(2)
        grid.addWidget(self.amount_spin, 1, 1)

        hint = QLabel(tr('Das Budget gilt ab diesem Monat und läuft danach automatisch weiter, bis du es änderst oder beendest. Frühere Monate bleiben unverändert.'))
        hint.setWordWrap(True)
        hint.setObjectName("muted")
        layout.addWidget(hint)

        self._limits = {r["category_id"]: r["limit_amount"]
                        for r in store.budget_overview(month.strftime("%Y-%m"))}
        self.category_combo.currentIndexChanged.connect(self._preload_amount)
        self._preload_amount()

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _preload_amount(self, *_args):
        self.amount_spin.setValue(self._limits.get(self.category_combo.currentData()) or 0)

    def save(self):
        category_id = self.category_combo.currentData()
        amount = self.amount_spin.value()
        self.store.set_budget(category_id, self.month.strftime("%Y-%m"), amount)


class GoalDialog(QDialog):
    def __init__(self, parent, goal=None):
        super().__init__(parent)
        self.setWindowTitle(tr('Sparziel bearbeiten') if goal else tr('Sparziel hinzufügen'))

        layout = QVBoxLayout(self)
        grid = QGridLayout()
        layout.addLayout(grid)

        grid.addWidget(QLabel(tr('Name:')), 0, 0)
        self.name_edit = QLineEdit()
        grid.addWidget(self.name_edit, 0, 1)

        grid.addWidget(QLabel(tr('Zielbetrag (€):')), 1, 0)
        self.amount_spin = QDoubleSpinBox()
        self.amount_spin.setRange(1, 10_000_000)
        self.amount_spin.setDecimals(2)
        self.amount_spin.setValue(1000)
        grid.addWidget(self.amount_spin, 1, 1)

        self.no_date_check = QCheckBox(tr('Kein Zieldatum'))
        self.no_date_check.setChecked(True)
        self.no_date_check.toggled.connect(lambda checked: self.date_edit.setEnabled(not checked))
        grid.addWidget(self.no_date_check, 2, 0, 1, 2)

        grid.addWidget(QLabel(tr('Zieldatum:')), 3, 0)
        self.date_edit = QDateEdit()
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDisplayFormat("dd.MM.yyyy")
        self.date_edit.setDate(QDate.currentDate().addYears(1))
        self.date_edit.setEnabled(False)
        grid.addWidget(self.date_edit, 3, 1)
        if goal is not None:  # Bearbeiten: Name bleibt (z. B. „Notgroschen“ wird per Name gefunden)
            self.name_edit.setText(goal["name"])
            self.name_edit.setEnabled(False)
            self.amount_spin.setValue(goal["target_amount"])
            if goal["target_date"]:
                self.date_edit.setDate(QDate.fromString(goal["target_date"], "yyyy-MM-dd"))
                self.no_date_check.setChecked(False)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def get_data(self):
        name = self.name_edit.text().strip()
        if not name:
            return None
        target_date = None if self.no_date_check.isChecked() else _qdate_to_iso(self.date_edit.date())
        return {"name": name, "target_amount": self.amount_spin.value(), "target_date": target_date}


class ContributionDialog(QDialog):
    def __init__(self, parent, goal_name, pocket_goal=False):
        super().__init__(parent)
        self.setWindowTitle(tr('Einzahlen: {0}').format(goal_name))

        layout = QVBoxLayout(self)

        layout.addWidget(QLabel(tr('Einzuzahlender Betrag (€):')))
        self.amount_spin = QDoubleSpinBox()
        self.amount_spin.setRange(0.01, 1_000_000)
        self.amount_spin.setDecimals(2)
        self.amount_spin.setValue(50)
        layout.addWidget(self.amount_spin)

        self.book_check = QCheckBox(tr('Als Buchung im Haushaltsbuch verbuchen (Kategorie „Sparbeitrag“)'))
        self.book_check.setChecked(True)
        layout.addWidget(self.book_check)

        hint = QLabel(
            tr('Die Buchung senkt deinen Kontostand und erscheint im Kalender, zählt aber nicht als Ausgabe in Saldo, Ausgabentempo und Auswertungen. Zum rein informativen Vormerken (z. B. externes Depot) kannst du das Häkchen entfernen.')
        )
        hint.setWordWrap(True)
        layout.addWidget(hint)

        # Notgroschen-Unterkonto aktiv: ohne Buchung würde das Vermögen doppelt gezählt
        self.pocket_warning = QLabel(tr('Achtung: Ohne Buchung sinkt das Girokonto nicht, das Notgroschen-Unterkonto wächst aber – dein Gesamtvermögen würde um diesen Betrag zu hoch angezeigt.'))
        self.pocket_warning.setWordWrap(True)
        self.pocket_warning.setStyleSheet('color: #c0392b;')
        self.pocket_warning.setVisible(False)
        layout.addWidget(self.pocket_warning)
        if pocket_goal:
            self.book_check.toggled.connect(lambda on: self.pocket_warning.setVisible(not on))

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def get_amount(self):
        return self.amount_spin.value()

    def get_book_as_transaction(self):
        return self.book_check.isChecked()


class CategoryEditDialog(QDialog):
    def __init__(self, parent, name="", icon="", edit_mode=False, is_savings=False):
        super().__init__(parent)
        self.setWindowTitle(tr('Kategorie bearbeiten') if edit_mode else tr('Kategorie hinzufügen'))
        self.edit_mode = edit_mode
        self.setMinimumWidth(380)

        layout = QVBoxLayout(self)
        grid = QGridLayout()
        layout.addLayout(grid)

        grid.addWidget(QLabel(tr('Icon:')), 0, 0)
        self.icon_edit = QLineEdit(icon or "💶")
        self.icon_edit.setMaxLength(4)
        self.icon_edit.setFixedWidth(50)
        grid.addWidget(self.icon_edit, 0, 1)

        grid.addWidget(QLabel(tr('Icon auswählen:')), 1, 0)
        picker = QWidget()
        picker_layout = QGridLayout(picker)
        picker_layout.setContentsMargins(0, 0, 0, 0)
        for i, emoji in enumerate(ICON_PICKER_CHOICES):
            btn = QToolButton()
            btn.setText(emoji)
            btn.setAutoRaise(True)
            btn.clicked.connect(lambda checked=False, e=emoji: self.icon_edit.setText(e))
            picker_layout.addWidget(btn, i // 8, i % 8)
        grid.addWidget(picker, 1, 1)

        grid.addWidget(QLabel(tr('Name:')), 2, 0)
        self.name_edit = QLineEdit(name)
        grid.addWidget(self.name_edit, 2, 1)

        if not edit_mode:
            grid.addWidget(QLabel(tr('Art:')), 3, 0)
            self.kind_combo = QComboBox()
            self.kind_combo.addItem(tr('Ausgabe'), "ausgabe")
            self.kind_combo.addItem(tr('Einnahme'), "einnahme")
            grid.addWidget(self.kind_combo, 3, 1)
        else:
            self.kind_combo = None

        self.savings_check = QCheckBox(tr('Zählt als Sparen (keine Ausgabe in Saldo und Auswertungen)'))
        self.savings_check.setToolTip(tr('Für Kategorien wie „ETF-Sparplan“ oder „Tagesgeld“: Das Geld ist nicht weg, sondern angelegt. Die Buchung senkt den Kontostand, zählt aber nicht als Ausgabe.'))
        self.savings_check.setChecked(bool(is_savings))
        layout.addWidget(self.savings_check)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def get_data(self):
        name = self.name_edit.text().strip()
        icon = self.icon_edit.text().strip() or "💶"
        if not name:
            return None
        data = {"name": name, "icon": icon, "is_savings": self.savings_check.isChecked()}
        if self.kind_combo is not None:
            data["kind"] = self.kind_combo.currentData()
        return data


class CategoryManagerDialog(QDialog):
    def __init__(self, parent, store: FinanceStore):
        super().__init__(parent)
        self.store = store
        self.setWindowTitle(tr('Kategorien verwalten'))
        self.resize(480, 400)

        layout = QVBoxLayout(self)

        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels([tr('Icon'), tr('Name'), tr('Art')])
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        layout.addWidget(self.table)

        btn_box = QHBoxLayout()
        layout.addLayout(btn_box)

        add_btn = QPushButton(tr('Hinzufügen'))
        add_btn.clicked.connect(self._on_add)
        btn_box.addWidget(add_btn)

        edit_btn = QPushButton(tr('Bearbeiten'))
        edit_btn.clicked.connect(self._on_edit)
        btn_box.addWidget(edit_btn)

        del_btn = QPushButton(tr('Löschen'))
        del_btn.clicked.connect(self._on_delete)
        btn_box.addWidget(del_btn)

        rules_btn = QPushButton(tr('Regeln…'))
        rules_btn.setToolTip(tr('Stichwörter, die Buchungen automatisch einer Kategorie zuordnen'))
        rules_btn.clicked.connect(lambda: CategoryRulesDialog(self, self.store).exec())
        btn_box.addWidget(rules_btn)
        btn_box.addStretch()

        close_btn = QPushButton(tr('Schließen'))
        close_btn.clicked.connect(self.accept)
        btn_box.addWidget(close_btn)

        self._refresh()

    def _refresh(self):
        categories = self.store.list_categories()
        self.table.setRowCount(len(categories))
        for row, c in enumerate(categories):
            icon_item = QTableWidgetItem(c["icon"])
            icon_item.setData(Qt.UserRole, c["id"])
            self.table.setItem(row, 0, icon_item)
            self.table.setItem(row, 1, QTableWidgetItem(c["name"]))
            kind_text = tr('Einnahme') if c["kind"] == "einnahme" else tr('Ausgabe')
            if c["is_savings"]:
                kind_text += " · " + tr('Sparen')
            self.table.setItem(row, 2, QTableWidgetItem(kind_text))

    def _selected_category(self):
        row = self.table.currentRow()
        if row < 0:
            return None
        return {
            "id": self.table.item(row, 0).data(Qt.UserRole),
            "icon": self.table.item(row, 0).text(),
            "name": self.table.item(row, 1).text(),
        }

    def _on_add(self):
        dialog = CategoryEditDialog(self)
        if dialog.exec() == QDialog.Accepted:
            data = dialog.get_data()
            if data:
                self.store.add_category(data["name"], data["kind"], data["icon"],
                                        is_savings=data["is_savings"])
                self._refresh()

    def _on_edit(self):
        selected = self._selected_category()
        if not selected:
            return
        current = next((c for c in self.store.list_categories() if c["id"] == selected["id"]), None)
        dialog = CategoryEditDialog(self, name=selected["name"], icon=selected["icon"],
                                     edit_mode=True, is_savings=bool(current and current["is_savings"]))
        if dialog.exec() == QDialog.Accepted:
            data = dialog.get_data()
            if data:
                self.store.update_category(selected["id"], data["name"], data["icon"])
                self.store.set_category_savings(selected["id"], data["is_savings"])
                self._refresh()

    def _on_delete(self):
        selected = self._selected_category()
        if not selected:
            return
        response = QMessageBox.warning(
            self, tr('Kategorie löschen'),
            tr('Kategorie "{0}" wirklich löschen?\n\nAchtung: Dabei werden auch ALLE Buchungen und wiederkehrenden Vorlagen dieser Kategorie unwiderruflich gelöscht.').format(selected["name"]),
            QMessageBox.Ok | QMessageBox.Cancel,
        )
        if response == QMessageBox.Ok:
            self.store.delete_category(selected["id"])
            self._refresh()


class RuleEditDialog(QDialog):
    """Stichwort + Kategorie für eine Kategorie-Regel."""

    def __init__(self, parent, store: FinanceStore, keyword="", category_id=None):
        super().__init__(parent)
        self.setWindowTitle(tr('Regel bearbeiten') if keyword else tr('Regel hinzufügen'))
        self.setMinimumWidth(380)
        layout = QVBoxLayout(self)
        grid = QGridLayout()
        layout.addLayout(grid)
        grid.addWidget(QLabel(tr('Stichwort:')), 0, 0)
        self.keyword_edit = QLineEdit(keyword)
        self.keyword_edit.setPlaceholderText(tr('z. B. rewe (Groß-/Kleinschreibung egal)'))
        grid.addWidget(self.keyword_edit, 0, 1)
        grid.addWidget(QLabel(tr('Kategorie:')), 1, 0)
        self.category_combo = QComboBox()
        for cat in store.list_categories():
            kind = tr('Einnahme') if cat["kind"] == "einnahme" else tr('Ausgabe')
            self.category_combo.addItem(f"{cat['icon']} {cat['name']} ({kind})", cat["id"])
            if cat["id"] == category_id:
                self.category_combo.setCurrentIndex(self.category_combo.count() - 1)
        grid.addWidget(self.category_combo, 1, 1)
        note = QLabel(tr('Enthält die Beschreibung einer Buchung das Stichwort, wird diese Kategorie vorgeschlagen.'))
        note.setWordWrap(True)
        note.setEnabled(False)
        layout.addWidget(note)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def get_data(self):
        keyword = self.keyword_edit.text().strip()
        if not keyword or self.category_combo.currentData() is None:
            return None
        return keyword, self.category_combo.currentData()


class CategoryRulesDialog(QDialog):
    """Verwaltung der Kategorie-Regeln inkl. kleinem Ausprobier-Feld."""

    def __init__(self, parent, store: FinanceStore):
        super().__init__(parent)
        self.store = store
        self.setWindowTitle(tr('Kategorie-Regeln'))
        self.resize(500, 460)
        layout = QVBoxLayout(self)
        intro = QLabel(tr('Regeln ordnen Buchungen anhand eines Stichworts in der Beschreibung automatisch einer Kategorie zu – beim Eintippen, im Sync-Ordner (Kategorie leer lassen) und überall, wo keine Kategorie angegeben ist. Bei mehreren Treffern gewinnt das längste Stichwort.'))
        intro.setWordWrap(True)
        layout.addWidget(intro)

        self.table = QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels([tr('Stichwort'), tr('Kategorie')])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.doubleClicked.connect(lambda *_: self._on_edit())
        layout.addWidget(self.table)

        btn_box = QHBoxLayout()
        layout.addLayout(btn_box)
        for label, handler in ((tr('Hinzufügen'), self._on_add), (tr('Bearbeiten'), self._on_edit),
                               (tr('Löschen'), self._on_delete)):
            btn = QPushButton(label)
            btn.clicked.connect(handler)
            btn_box.addWidget(btn)
        apply_btn = QPushButton(tr('Auf vorhandene Buchungen anwenden…'))
        apply_btn.setToolTip(tr('Sortiert bereits gebuchte Einträge um, die noch in einer „Sonstige …“-Kategorie liegen'))
        apply_btn.clicked.connect(self._on_apply_existing)
        btn_box.addWidget(apply_btn)
        btn_box.addStretch()

        test_row = QHBoxLayout()
        layout.addLayout(test_row)
        test_row.addWidget(QLabel(tr('Ausprobieren:')))
        self.test_edit = QLineEdit()
        self.test_edit.setPlaceholderText(tr('Beschreibung eintippen …'))
        self.test_edit.textChanged.connect(self._on_test)
        test_row.addWidget(self.test_edit, 1)
        self.test_result = QLabel("")
        test_row.addWidget(self.test_result)

        close_row = QHBoxLayout()
        layout.addLayout(close_row)
        close_row.addStretch()
        close_btn = QPushButton(tr('Schließen'))
        close_btn.clicked.connect(self.accept)
        close_row.addWidget(close_btn)
        self._refresh()

    def _refresh(self):
        rules = self.store.list_category_rules()
        self.table.setRowCount(len(rules))
        for row, r in enumerate(rules):
            kw = QTableWidgetItem(r["keyword"])
            kw.setData(Qt.UserRole, r["id"])
            kw.setData(Qt.UserRole + 1, r["category_id"])
            self.table.setItem(row, 0, kw)
            self.table.setItem(row, 1, QTableWidgetItem(f"{r['category_icon']} {r['category_name']}"))
        self._on_test(self.test_edit.text())

    def _on_test(self, text):
        cat = self.store.suggest_category(text) if text.strip() else None
        self.test_result.setText(f"→ {cat['icon']} {cat['name']}" if cat else
                                 (tr('→ keine Regel passt') if text.strip() else ""))

    def _selected(self):
        row = self.table.currentRow()
        if row < 0:
            return None
        item = self.table.item(row, 0)
        return item.data(Qt.UserRole), item.text(), item.data(Qt.UserRole + 1)

    def _on_add(self):
        dialog = RuleEditDialog(self, self.store)
        while dialog.exec() == QDialog.Accepted:
            data = dialog.get_data()
            if not data:
                return
            try:
                self.store.add_category_rule(*data)
            except ValueError as exc:
                QMessageBox.warning(self, tr('Regel hinzufügen'), tr(str(exc)))
                continue
            self._refresh()
            return

    def _on_edit(self):
        selected = self._selected()
        if not selected:
            return
        rule_id, keyword, category_id = selected
        dialog = RuleEditDialog(self, self.store, keyword, category_id)
        while dialog.exec() == QDialog.Accepted:
            data = dialog.get_data()
            if not data:
                return
            try:
                self.store.update_category_rule(rule_id, *data)
            except ValueError as exc:
                QMessageBox.warning(self, tr('Regel bearbeiten'), tr(str(exc)))
                continue
            self._refresh()
            return

    def _on_delete(self):
        selected = self._selected()
        if selected:
            self.store.delete_category_rule(selected[0])
            self._refresh()

    def _on_apply_existing(self):
        dialog = ApplyRulesDialog(self, self.store)
        if dialog.changes and dialog.exec() == QDialog.Accepted:
            count = len(self.store.apply_rules_to_existing(dry_run=False))
            notify_main_window(self)
            QMessageBox.information(self, tr('Regeln anwenden'),
                                    tr('{0} Buchungen wurden umsortiert.').format(count))
        elif not dialog.changes:
            QMessageBox.information(self, tr('Regeln anwenden'),
                                    tr('Es gibt keine Buchungen in „Sonstige …“-Kategorien, auf die eine Regel passt.'))


def notify_main_window(widget):
    """Lässt das Hauptfenster nach Änderungen an Buchungen alle Ansichten neu
    laden (Dialoge kennen das Hauptfenster nur über die Eltern-Kette)."""
    w = widget
    while w is not None:
        if hasattr(w, "_after_transactions_changed"):
            w._after_transactions_changed()
            for name in ("_refresh_dashboard", "_refresh_stats", "_refresh_goals_tab"):
                getattr(w, name, lambda: None)()
            return
        w = w.parent()


class ApplyRulesDialog(QDialog):
    """Vorschau: welche Buchungen würden durch die Regeln umsortiert?"""

    def __init__(self, parent, store: FinanceStore):
        super().__init__(parent)
        self.setWindowTitle(tr('Regeln auf vorhandene Buchungen anwenden'))
        self.resize(640, 420)
        self.changes = store.apply_rules_to_existing(dry_run=True)
        layout = QVBoxLayout(self)
        note = QLabel(tr('Betroffen sind nur Buchungen, die noch in einer „Sonstige …“-Kategorie liegen und zu denen eine Regel passt. Bewusst gewählte andere Kategorien bleiben unverändert. Vorschau – es wird erst mit „Anwenden“ etwas geändert.'))
        note.setWordWrap(True)
        layout.addWidget(note)
        self.table = QTableWidget(len(self.changes), 4)
        self.table.setHorizontalHeaderLabels([tr('Datum'), tr('Beschreibung'), tr('Betrag'), tr('Kategorie (alt → neu)')])
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        for row, c in enumerate(self.changes):
            day = datetime.date.fromisoformat(c["date"])
            cells = [day.strftime("%d.%m.%Y"), c["description"], fmt_amount(c["amount"]),
                     f"{c['from_name']} → {c['to_name']}"]
            for col, text in enumerate(cells):
                item = QTableWidgetItem(text)
                if col == 2:
                    item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                self.table.setItem(row, col, item)
        layout.addWidget(self.table)
        layout.addWidget(QLabel(tr('{0} Buchungen würden umsortiert.').format(len(self.changes))))
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Ok).setText(tr('Anwenden'))
        buttons.button(QDialogButtonBox.Cancel).setText(tr('Abbrechen'))
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)


class DuplicatesDialog(QDialog):
    """Findet Buchungen mit gleichem Datum, Betrag und gleicher Beschreibung."""

    def __init__(self, parent, store: FinanceStore):
        super().__init__(parent)
        self.store = store
        self.changed = False
        self.setWindowTitle(tr('Doppelte Buchungen'))
        self.resize(720, 460)
        layout = QVBoxLayout(self)
        note = QLabel(tr('Gezeigt werden Buchungen mit gleichem Datum, gleichem Betrag und gleicher Beschreibung. Das kann Absicht sein (z. B. zweimal derselbe Einkauf) – prüfe es und lösche nur echte Doppelte.'))
        note.setWordWrap(True)
        layout.addWidget(note)
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels([tr('Datum'), tr('Beschreibung'), tr('Kategorie'), tr('Betrag'), ""])
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionMode(QAbstractItemView.NoSelection)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        layout.addWidget(self.table)
        self.status = QLabel()
        layout.addWidget(self.status)
        close_row = QHBoxLayout()
        layout.addLayout(close_row)
        close_row.addStretch()
        close_btn = QPushButton(tr('Schließen'))
        close_btn.clicked.connect(self.accept)
        close_row.addWidget(close_btn)
        self._reload()

    def _reload(self):
        groups = self.store.find_duplicate_groups()
        rows = [(g, r) for g in groups for r in g["rows"]]
        self.table.setRowCount(len(rows))
        shade = self.palette().alternateBase().color()
        for i, (g, r) in enumerate(rows):
            day = datetime.date.fromisoformat(g["date"])
            marker = "🔁 " if r.get("recurring_template_id") else ""
            cells = [day.strftime("%d.%m.%Y"), marker + (r["description"] or ""),
                     f"{r['icon']} {r['category_name']}", fmt_amount(g["amount"])]
            odd = groups.index(g) % 2 == 1
            for col, text in enumerate(cells):
                item = QTableWidgetItem(text)
                if col == 3:
                    item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                if odd:
                    item.setBackground(shade)
                self.table.setItem(i, col, item)
            btn = QPushButton(tr('Diese Buchung löschen'))
            btn.clicked.connect(lambda _c=False, tx=r["id"]: self._delete(tx))
            self.table.setCellWidget(i, 4, btn)
        self.status.setText(tr('{0} Gruppen mit möglichen Duplikaten.').format(len(groups)) if groups
                            else tr('Keine doppelten Buchungen gefunden.'))

    def _delete(self, tx_id):
        self.store.delete_transaction(tx_id)
        self.changed = True
        self._reload()
        notify_main_window(self)


class BackupsDialog(QDialog):
    """Datenbank-Sicherungen ansehen, Anzahl festlegen, eine zurückspielen."""

    def __init__(self, parent, store: FinanceStore):
        super().__init__(parent)
        self.store = store
        self.restored = False
        self.setWindowTitle(tr('Sicherungen verwalten'))
        self.resize(560, 440)
        layout = QVBoxLayout(self)
        note = QLabel(tr('Plutos sichert die Datenbank beim ersten Start eines Tages in {0}. Vor einem Update oder einer Wiederherstellung entsteht zusätzlich eine eigene Sicherung.').format(store.backup_dir))
        note.setWordWrap(True)
        layout.addWidget(note)
        keep_row = QHBoxLayout()
        layout.addLayout(keep_row)
        keep_row.addWidget(QLabel(tr('Tägliche Sicherungen behalten:')))
        self.keep_spin = QSpinBox()
        self.keep_spin.setRange(3, 90)
        self.keep_spin.setValue(store.get_backup_keep())
        self.keep_spin.valueChanged.connect(self._on_keep_changed)
        keep_row.addWidget(self.keep_spin)
        keep_row.addWidget(make_help_button(
            tr('Ältere tägliche Sicherungen werden beim nächsten Backup gelöscht. Sicherungen mit Zusatz (z. B. „vor-Update“) werden getrennt gezählt – es bleiben die letzten {0}.').format(store.BACKUP_LABELLED_KEEP)))
        keep_row.addStretch()
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels([tr('Zeitpunkt'), tr('Größe'), tr('Art')])
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        layout.addWidget(self.table)
        buttons = QHBoxLayout()
        layout.addLayout(buttons)
        restore_btn = QPushButton(tr('Diese Sicherung wiederherstellen…'))
        restore_btn.clicked.connect(self._on_restore)
        buttons.addWidget(restore_btn)
        buttons.addStretch()
        close_btn = QPushButton(tr('Schließen'))
        close_btn.clicked.connect(self.accept)
        buttons.addWidget(close_btn)
        self._reload()

    def _reload(self):
        self.backups = self.store.list_db_backups()
        self.table.setRowCount(len(self.backups))
        for i, b in enumerate(self.backups):
            size = b["size"] / 1024
            size_text = f"{size / 1024:.1f} MB" if size >= 1024 else f"{size:.0f} KB"
            cells = [b["mtime"].strftime("%d.%m.%Y %H:%M:%S"), size_text,
                     b["label"] or tr('täglich (automatisch)')]
            for col, text in enumerate(cells):
                item = QTableWidgetItem(text)
                if col == 1:
                    item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                self.table.setItem(i, col, item)

    def _on_keep_changed(self, value):
        self.store.set_backup_keep(value)

    def _on_restore(self):
        row = self.table.currentRow()
        if row < 0:
            QMessageBox.information(self, tr('Sicherung wiederherstellen'), tr('Bitte zuerst eine Sicherung markieren.'))
            return
        backup = self.backups[row]
        answer = QMessageBox.warning(
            self, tr('Sicherung wiederherstellen'),
            tr('Alle jetzigen Daten werden durch den Stand vom {0} ersetzt. Alles, was danach eingetragen wurde, geht dabei verloren. Vorher legt Plutos eine Sicherung des jetzigen Stands an („vor-Wiederherstellung“). Fortfahren?').format(
                backup["mtime"].strftime("%d.%m.%Y %H:%M")),
            QMessageBox.Ok | QMessageBox.Cancel, QMessageBox.Cancel)
        if answer != QMessageBox.Ok:
            return
        try:
            self.store.restore_db_backup(backup["path"])
        except (ValueError, OSError) as exc:
            QMessageBox.warning(self, tr('Sicherung wiederherstellen'),
                                tr('Wiederherstellung nicht möglich: {0}').format(exc))
            return
        self.restored = True
        self._reload()
        QMessageBox.information(self, tr('Sicherung wiederherstellen'), tr('Die Sicherung wurde wiederhergestellt.'))
        self.accept()


class FreibetragDialog(QDialog):
    """Freistellungsaufträge und verbrauchten Freibetrag je Jahr pflegen."""

    def __init__(self, parent, store: FinanceStore, year=None):
        super().__init__(parent)
        self.store = store
        self.year = int(year or datetime.date.today().year)
        self._drafts = {}  # Jahr -> bearbeitete Zeilen (erst mit OK gespeichert)
        self.setWindowTitle(tr('Freibetrag verwalten'))
        self.resize(560, 380)
        layout = QVBoxLayout(self)
        note = QLabel(tr('Trage je Depot/Bank den Freistellungsauftrag ein und, wie viel davon schon verbraucht ist (laut Steuerbescheinigung oder Online-Banking – von Hand zu pflegen). Plutos rechnet daraus den Rest. Das ist eine Gedankenstütze, keine Steuerberatung.'))
        note.setWordWrap(True)
        layout.addWidget(note)
        year_row = QHBoxLayout()
        layout.addLayout(year_row)
        year_row.addWidget(QLabel(tr('Jahr:')))
        self.year_spin = QSpinBox()
        self.year_spin.setRange(2000, 2100)
        self.year_spin.setValue(self.year)
        self.year_spin.valueChanged.connect(self._on_year_changed)
        year_row.addWidget(self.year_spin)
        year_row.addStretch()
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels([tr('Depot / Bank'), tr('Freistellungsauftrag'), tr('Verbraucht')])
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        layout.addWidget(self.table)
        row_btns = QHBoxLayout()
        layout.addLayout(row_btns)
        add_btn = QPushButton(tr('Depot hinzufügen'))
        add_btn.clicked.connect(lambda: self._add_row("", 0.0, 0.0))
        row_btns.addWidget(add_btn)
        del_btn = QPushButton(tr('Markiertes entfernen'))
        del_btn.clicked.connect(self._remove_row)
        row_btns.addWidget(del_btn)
        row_btns.addStretch()
        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Save).setText(tr('Speichern'))
        buttons.button(QDialogButtonBox.Cancel).setText(tr('Abbrechen'))
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self._load_year(self.year)

    def _spin(self, value):
        spin = QDoubleSpinBox()
        spin.setRange(0, 1_000_000)
        spin.setDecimals(2)
        spin.setSuffix(" €")
        spin.setValue(value)
        return spin

    def _add_row(self, name, allowance, used):
        row = self.table.rowCount()
        self.table.insertRow(row)
        self.table.setItem(row, 0, QTableWidgetItem(name))
        self.table.setCellWidget(row, 1, self._spin(allowance))
        self.table.setCellWidget(row, 2, self._spin(used))

    def _remove_row(self):
        row = self.table.currentRow()
        if row >= 0:
            self.table.removeRow(row)

    def _rows(self):
        out = []
        for row in range(self.table.rowCount()):
            item = self.table.item(row, 0)
            out.append({"name": item.text() if item else "",
                        "allowance": self.table.cellWidget(row, 1).value(),
                        "used": self.table.cellWidget(row, 2).value()})
        return out

    def _load_year(self, year):
        self.table.setRowCount(0)
        rows = self._drafts.get(year)
        if rows is None:
            rows = self.store.get_freibetrag(year)["depots"]
        for d in rows:
            self._add_row(d["name"], d["allowance"], d["used"])
        self.year = year

    def _on_year_changed(self, value):
        self._drafts[self.year] = self._rows()
        self._load_year(value)

    def _save(self):
        self._drafts[self.year] = self._rows()
        for year, rows in self._drafts.items():
            self.store.set_freibetrag(year, rows)
        self.accept()


class QuickTemplatesDialog(QDialog):
    """Liste gespeicherter Schnellbuchungs-Vorlagen: per Doppelklick oder
    "Jetzt buchen" wird daraus eine Buchung am gewählten Datum; Vorlagen lassen
    sich löschen. (Neue Vorlagen entstehen über "Als Vorlage speichern" in der
    Buchungsliste.)"""

    def __init__(self, parent, store: FinanceStore, booking_date: datetime.date):
        super().__init__(parent)
        self.store = store
        self.booking_date = booking_date
        self.booked = []  # (category_id, date_iso, amount) der gebuchten Vorlagen
        self.setWindowTitle(tr('Aus Vorlage buchen'))
        self.setMinimumWidth(460)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(tr('Buchungsdatum: {0}').format(booking_date.strftime('%d.%m.%Y'))))

        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels([tr('Name'), tr('Kategorie'), tr('Betrag')])
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.table.itemDoubleClicked.connect(lambda _item: self._book())
        layout.addWidget(self.table)

        self.hint = QLabel()
        self.hint.setWordWrap(True)
        layout.addWidget(self.hint)

        buttons = QHBoxLayout()
        layout.addLayout(buttons)
        book_btn = QPushButton(tr('Jetzt buchen'))
        book_btn.clicked.connect(self._book)
        buttons.addWidget(book_btn)
        delete_btn = QPushButton(tr('Vorlage löschen'))
        delete_btn.clicked.connect(self._delete)
        buttons.addWidget(delete_btn)
        buttons.addStretch()
        close_btn = QPushButton(tr('Schließen'))
        close_btn.clicked.connect(self.accept)
        buttons.addWidget(close_btn)
        self._reload()

    def _reload(self):
        templates = self.store.list_quick_templates()
        self.table.setRowCount(len(templates))
        for i, t in enumerate(templates):
            name_item = QTableWidgetItem(t["name"])
            name_item.setData(Qt.UserRole, t["id"])
            self.table.setItem(i, 0, name_item)
            self.table.setItem(i, 1, QTableWidgetItem(f"{t['icon']} {t['category_name']}"))
            amount_item = QTableWidgetItem(fmt_amount(t["amount"]))
            amount_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.table.setItem(i, 2, amount_item)
        self.hint.setText("" if templates else
                          tr('Noch keine Vorlagen. Wähle in der Buchungsliste eine Buchung und klicke auf „Als Vorlage speichern“.'))

    def _selected_id(self):
        row = self.table.currentRow()
        item = self.table.item(row, 0) if row >= 0 else None
        return item.data(Qt.UserRole) if item else None

    def _book(self):
        template_id = self._selected_id()
        if template_id is None:
            return
        template = next(t for t in self.store.list_quick_templates() if t["id"] == template_id)
        self.store.book_quick_template(template_id, self.booking_date.isoformat())
        self.booked.append({"category_id": template["category_id"],
                            "date": self.booking_date.isoformat(),
                            "amount": template["amount"]})
        self.hint.setText(tr('„{0}“ gebucht ({1}).').format(template['name'], fmt_amount(template['amount'])))

    def _delete(self):
        template_id = self._selected_id()
        if template_id is not None:
            self.store.delete_quick_template(template_id)
            self._reload()


# ---------------------------------------------------------------------------
# Konten & Umbuchungen
# ---------------------------------------------------------------------------

class AccountEditDialog(QDialog):
    """Konto anlegen oder bearbeiten. Das Standardkonto nutzt das Startguthaben
    aus der Finanzplanung, hier lässt sich nur Name und Symbol ändern."""

    def __init__(self, parent, account=None):
        super().__init__(parent)
        self.account = account
        self.is_default = bool(account and account["is_default"])
        self.setWindowTitle(tr('Konto bearbeiten') if account else tr('Konto hinzufügen'))
        self.setMinimumWidth(380)
        layout = QVBoxLayout(self)
        grid = QGridLayout()
        layout.addLayout(grid)

        grid.addWidget(QLabel(tr('Icon:')), 0, 0)
        self.icon_edit = QLineEdit(account["icon"] if account else "🏦")
        self.icon_edit.setMaxLength(4)
        self.icon_edit.setFixedWidth(50)
        grid.addWidget(self.icon_edit, 0, 1)
        picker = QWidget()
        picker_layout = QGridLayout(picker)
        picker_layout.setContentsMargins(0, 0, 0, 0)
        for i, emoji in enumerate(["🏦", "💰", "👛", "💳", "🐷", "📈", "🏠", "🎯"]):
            btn = QToolButton()
            btn.setText(emoji)
            btn.setAutoRaise(True)
            btn.clicked.connect(lambda checked=False, e=emoji: self.icon_edit.setText(e))
            picker_layout.addWidget(btn, 0, i)
        grid.addWidget(picker, 1, 1)

        grid.addWidget(QLabel(tr('Name:')), 2, 0)
        self.name_edit = QLineEdit(account["name"] if account else "")
        grid.addWidget(self.name_edit, 2, 1)

        self.amount_spin = QDoubleSpinBox()
        self.amount_spin.setRange(-1_000_000, 1_000_000)
        self.amount_spin.setDecimals(2)
        self.amount_spin.setSuffix(" €")
        self.amount_spin.setAlignment(Qt.AlignCenter)
        self.date_edit = QDateEdit()
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDisplayFormat("dd.MM.yyyy")
        self.date_edit.setAlignment(Qt.AlignCenter)
        if self.is_default:
            note = QLabel(tr('Startguthaben und Stichtag des Standardkontos stehen in der Finanzplanung.'))
            note.setWordWrap(True)
            grid.addWidget(note, 3, 0, 1, 2)
        else:
            grid.addWidget(QLabel(tr('Guthaben am Stichtag (€):')), 3, 0)
            self.amount_spin.setValue(float(account["opening_amount"]) if account else 0.0)
            grid.addWidget(self.amount_spin, 3, 1)
            grid.addWidget(QLabel(tr('Stichtag:')), 4, 0)
            iso = (account["opening_date"] if account and account["opening_date"]
                   else datetime.date.today().isoformat())
            self.date_edit.setDate(_iso_to_qdate(iso))
            grid.addWidget(self.date_edit, 4, 1)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def get_data(self):
        name = self.name_edit.text().strip()
        if not name:
            return None
        return {"name": name, "icon": self.icon_edit.text().strip() or "🏦",
                "opening_amount": self.amount_spin.value(),
                "opening_date": _qdate_to_iso(self.date_edit.date())}


class TransferDialog(QDialog):
    """Umbuchung zwischen zwei Konten (zählt nicht als Einnahme/Ausgabe)."""

    def __init__(self, parent, store: FinanceStore, default_date=None):
        super().__init__(parent)
        self.setWindowTitle(tr('Umbuchung'))
        self.setMinimumWidth(380)
        accounts = store.list_accounts()
        layout = QVBoxLayout(self)
        grid = QGridLayout()
        layout.addLayout(grid)
        grid.addWidget(QLabel(tr('Von:')), 0, 0)
        self.from_combo = QComboBox()
        grid.addWidget(self.from_combo, 0, 1)
        grid.addWidget(QLabel(tr('Nach:')), 1, 0)
        self.to_combo = QComboBox()
        grid.addWidget(self.to_combo, 1, 1)
        for acc in accounts:
            for combo in (self.from_combo, self.to_combo):
                combo.addItem(f"{acc['icon']} {acc['name']}", acc["id"])
        if len(accounts) > 1:
            self.to_combo.setCurrentIndex(1)
        grid.addWidget(QLabel(tr('Betrag (€):')), 2, 0)
        self.amount_spin = QDoubleSpinBox()
        self.amount_spin.setRange(0, 1_000_000)
        self.amount_spin.setDecimals(2)
        self.amount_spin.setSuffix(" €")
        self.amount_spin.setAlignment(Qt.AlignCenter)
        grid.addWidget(self.amount_spin, 2, 1)
        grid.addWidget(QLabel(tr('Datum:')), 3, 0)
        self.date_edit = QDateEdit()
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDisplayFormat("dd.MM.yyyy")
        self.date_edit.setAlignment(Qt.AlignCenter)
        d = default_date or datetime.date.today()
        self.date_edit.setDate(QDate(d.year, d.month, d.day))
        grid.addWidget(self.date_edit, 3, 1)
        grid.addWidget(QLabel(tr('Beschreibung:')), 4, 0)
        self.description_edit = QLineEdit()
        grid.addWidget(self.description_edit, 4, 1)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def get_data(self):
        return (_qdate_to_iso(self.date_edit.date()), self.amount_spin.value(),
                self.from_combo.currentData(), self.to_combo.currentData(),
                self.description_edit.text().strip())


class AccountsDialog(QDialog):
    """Konten verwalten und Umbuchungen erfassen."""

    def __init__(self, parent, store: FinanceStore):
        super().__init__(parent)
        self.store = store
        self.setWindowTitle(tr('Konten verwalten'))
        self.resize(560, 520)
        layout = QVBoxLayout(self)

        layout.addWidget(QLabel(tr('Konten')))
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels([tr('Icon'), tr('Name'), tr('Saldo')])
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        layout.addWidget(self.table, 1)
        row = QHBoxLayout()
        for label, slot in ((tr('Hinzufügen'), self._on_add), (tr('Bearbeiten'), self._on_edit),
                            (tr('Löschen'), self._on_delete), (tr('Umbuchung…'), self._on_transfer)):
            btn = QPushButton(label)
            btn.clicked.connect(slot)
            row.addWidget(btn)
        row.addStretch()
        layout.addLayout(row)

        layout.addWidget(QLabel(tr('Letzte Umbuchungen')))
        self.transfer_table = QTableWidget(0, 4)
        self.transfer_table.setHorizontalHeaderLabels([tr('Datum'), tr('Von → Nach'), tr('Betrag'), tr('Beschreibung')])
        self.transfer_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        self.transfer_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.transfer_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.transfer_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        layout.addWidget(self.transfer_table, 1)
        row = QHBoxLayout()
        del_transfer = QPushButton(tr('Umbuchung löschen'))
        del_transfer.clicked.connect(self._on_delete_transfer)
        row.addWidget(del_transfer)
        row.addStretch()
        close = QPushButton(tr('Schließen'))
        close.clicked.connect(self.accept)
        row.addWidget(close)
        layout.addLayout(row)
        self._refresh()

    def _refresh(self):
        accounts = self.store.list_accounts()
        self.table.setRowCount(len(accounts))
        for r, acc in enumerate(accounts):
            icon = QTableWidgetItem(acc["icon"])
            icon.setData(Qt.UserRole, acc["id"])
            self.table.setItem(r, 0, icon)
            name = acc["name"] + (" " + tr('(Standard)') if acc["is_default"] else "")
            self.table.setItem(r, 1, QTableWidgetItem(name))
            bal = self.store.get_account_balance(acc["id"])
            item = QTableWidgetItem(fmt_amount(bal) if bal is not None else "–")
            item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.table.setItem(r, 2, item)
        transfers = self.store.list_transfers(limit=50)
        self.transfer_table.setRowCount(len(transfers))
        for r, t in enumerate(transfers):
            d = datetime.date.fromisoformat(t["date"]).strftime("%d.%m.%Y")
            first = QTableWidgetItem(d)
            first.setData(Qt.UserRole, t["id"])
            self.transfer_table.setItem(r, 0, first)
            self.transfer_table.setItem(r, 1, QTableWidgetItem(
                f"{t['from_icon']} {t['from_name']} → {t['to_icon']} {t['to_name']}"))
            amount = QTableWidgetItem(fmt_amount(t["amount"]))
            amount.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.transfer_table.setItem(r, 2, amount)
            self.transfer_table.setItem(r, 3, QTableWidgetItem(t["description"] or ""))

    def _selected_account_id(self):
        r = self.table.currentRow()
        return self.table.item(r, 0).data(Qt.UserRole) if r >= 0 else None

    def _error(self, exc):
        QMessageBox.warning(self, tr('Konten verwalten'), tr(str(exc)))

    def _on_add(self):
        dialog = AccountEditDialog(self)
        if dialog.exec() == QDialog.Accepted:
            data = dialog.get_data()
            if data:
                try:
                    self.store.add_account(data["name"], data["icon"], data["opening_amount"], data["opening_date"])
                except ValueError as exc:
                    self._error(exc)
                self._refresh()

    def _on_edit(self):
        acc_id = self._selected_account_id()
        if acc_id is None:
            return
        dialog = AccountEditDialog(self, self.store.get_account(acc_id))
        if dialog.exec() == QDialog.Accepted:
            data = dialog.get_data()
            if data:
                try:
                    self.store.update_account(acc_id, data["name"], data["icon"],
                                              data["opening_amount"], data["opening_date"])
                except ValueError as exc:
                    self._error(exc)
                self._refresh()

    def _on_delete(self):
        acc_id = self._selected_account_id()
        if acc_id is None:
            return
        try:
            self.store.delete_account(acc_id)
        except ValueError as exc:
            self._error(exc)
        self._refresh()

    def _on_transfer(self):
        if len(self.store.list_accounts()) < 2:
            QMessageBox.information(self, tr('Umbuchung'), tr('Für eine Umbuchung brauchst du mindestens zwei Konten.'))
            return
        dialog = TransferDialog(self, self.store)
        if dialog.exec() == QDialog.Accepted:
            try:
                self.store.add_transfer(*dialog.get_data())
            except ValueError as exc:
                self._error(exc)
            self._refresh()

    def _on_delete_transfer(self):
        r = self.transfer_table.currentRow()
        if r < 0:
            return
        self.store.delete_transfer(self.transfer_table.item(r, 0).data(Qt.UserRole))
        self._refresh()


# ---------------------------------------------------------------------------
# Importierte Buchungen prüfen
# ---------------------------------------------------------------------------

class ImportReviewDialog(QDialog):
    """Zeigt die zuletzt aus der Inbox importierten Buchungen; mögliche Duplikate
    sind markiert und lassen sich hier direkt löschen."""

    def __init__(self, parent, store: FinanceStore, ids, duplicate_ids):
        super().__init__(parent)
        self.store = store
        self.ids = list(ids)
        self.duplicate_ids = set(duplicate_ids)
        self.deleted = 0
        self.setWindowTitle(tr('Importierte Buchungen'))
        self.resize(640, 420)
        layout = QVBoxLayout(self)
        hint = QLabel(tr('Markierte Zeilen haben am selben Tag einen anderen Eintrag mit demselben Betrag – mögliche Duplikate. Wähle Buchungen aus und lösche sie, wenn sie doppelt sind.'))
        hint.setWordWrap(True)
        layout.addWidget(hint)
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels([tr('Datum'), tr('Kategorie'), tr('Beschreibung'), tr('Betrag'), tr('Hinweis')])
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        layout.addWidget(self.table, 1)
        row = QHBoxLayout()
        delete = QPushButton(tr('Ausgewählte löschen'))
        delete.clicked.connect(self._on_delete)
        row.addWidget(delete)
        row.addStretch()
        close = QPushButton(tr('Schließen'))
        close.clicked.connect(self.accept)
        row.addWidget(close)
        layout.addLayout(row)
        self._refresh()

    def _refresh(self):
        rows = [self.store.get_transaction(i) for i in self.ids]
        rows = [r for r in rows if r is not None]
        cats = {c["id"]: c for c in self.store.list_categories()}
        self.table.setRowCount(len(rows))
        for r, t in enumerate(rows):
            cat = cats.get(t["category_id"])
            first = QTableWidgetItem(datetime.date.fromisoformat(t["date"]).strftime("%d.%m.%Y"))
            first.setData(Qt.UserRole, t["id"])
            self.table.setItem(r, 0, first)
            self.table.setItem(r, 1, QTableWidgetItem(f"{cat['icon']} {cat['name']}" if cat else ""))
            self.table.setItem(r, 2, QTableWidgetItem(t["description"] or ""))
            amount = QTableWidgetItem(fmt_amount(t["amount"]))
            amount.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.table.setItem(r, 3, amount)
            dup = t["id"] in self.duplicate_ids
            self.table.setItem(r, 4, QTableWidgetItem(tr('Mögliches Duplikat') if dup else ""))
            if dup:
                for c in range(5):
                    self.table.item(r, c).setBackground(Qt.darkYellow)
                    self.table.item(r, c).setForeground(Qt.white)

    def _on_delete(self):
        rows = sorted({i.row() for i in self.table.selectedItems()})
        if not rows:
            return
        for r in rows:
            tx_id = self.table.item(r, 0).data(Qt.UserRole)
            self.store.delete_transaction(tx_id)
            self.deleted += 1
        self.ids = [i for i in self.ids if self.store.get_transaction(i) is not None]
        self._refresh()


class CsvImportDialog(QDialog):
    """Vorschau und Spaltenzuordnung für den CSV-Import (z. B. Bank-Export)."""

    FIELDS = (
        ("date", 'Datum *'), ("amount", 'Betrag'), ("debit", 'Soll (Ausgang)'),
        ("credit", 'Haben (Eingang)'), ("description", 'Verwendungszweck'),
        ("payee", 'Empfänger / Auftraggeber'), ("category", 'Kategorie'),
    )

    def __init__(self, parent, store, path):
        super().__init__(parent)
        self.store = store
        self.path = path
        self.setWindowTitle(tr('CSV-Import'))
        self.setMinimumWidth(720)
        layout = QVBoxLayout(self)

        self.info_label = QLabel()
        self.info_label.setWordWrap(True)
        layout.addWidget(self.info_label)

        grid = QGridLayout()
        layout.addLayout(grid)
        pre = store.csv_preview(path)
        self.combos = {}
        for row, (field, label) in enumerate(self.FIELDS):
            grid.addWidget(QLabel(tr(label)), row // 2, (row % 2) * 2)
            combo = QComboBox()
            combo.addItem(tr('– keine –'), "")
            for header in pre["headers"]:
                combo.addItem(header, header)
            index = combo.findData(pre["mapping"].get(field, ""))
            combo.setCurrentIndex(max(0, index))
            combo.currentIndexChanged.connect(self._update_preview)
            grid.addWidget(combo, row // 2, (row % 2) * 2 + 1)
            self.combos[field] = combo

        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels([tr('Datum'), tr('Betrag'), tr('Beschreibung')])
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setMinimumHeight(220)
        layout.addWidget(self.table)

        self.remember_check = QCheckBox(tr('Zuordnung für Dateien mit diesen Spalten merken'))
        self.remember_check.setChecked(True)
        layout.addWidget(self.remember_check)

        note = QLabel(tr('Bereits vorhandene Buchungen werden nicht doppelt angelegt. Die Kategorie kommt aus deinen Kategorie-Regeln oder einfachen Standard-Stichwörtern; sonst „Sonstige …“.'))
        note.setWordWrap(True)
        note.setObjectName("kpiSub")
        layout.addWidget(note)

        self.buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        layout.addWidget(self.buttons)
        self._pre = pre
        self._update_preview()

    def get_mapping(self):
        return {field: combo.currentData() for field, combo in self.combos.items() if combo.currentData()}

    def remember(self):
        return self.remember_check.isChecked()

    def _update_preview(self):
        pre = self.store.csv_preview(self.path, mapping=self.get_mapping())
        note = tr('{0} Datenzeilen · Trennzeichen „{1}“ · Zeichensatz {2}').format(
            pre["total_rows"], "TAB" if pre["delimiter"] == "\t" else pre["delimiter"], pre["encoding"])
        if self._pre["profile_used"]:
            note += "\n" + tr('Gespeicherte Zuordnung für diese Spaltenüberschriften wird verwendet.')
        self.info_label.setText(note)
        self.table.setRowCount(len(pre["rows"]))
        for i, row in enumerate(pre["rows"]):
            date_text = datetime.date.fromisoformat(row["date"]).strftime("%d.%m.%Y") if row["date"] else "?"
            amount_text = fmt_amount(row["amount"]) if row["amount"] is not None else "?"
            for col, text in enumerate((date_text, amount_text, row["description"])):
                self.table.setItem(i, col, QTableWidgetItem(text))
        self.buttons.button(QDialogButtonBox.Ok).setEnabled(bool(pre["ok"]))
