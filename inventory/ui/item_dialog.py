"""Add / edit item dialog, including the multi-category tag editor."""

from __future__ import annotations

from typing import Dict, List, Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout,
    QFrame, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton,
    QScrollArea, QVBoxLayout, QWidget,
)

from ..models import InventoryItem, Tag


class _TagRow(QWidget):
    """One category + dependent sub-category selector, with a remove button."""

    def __init__(self, taxonomy: Dict[str, List[str]], tag: Optional[Tag], on_remove):
        super().__init__()
        self.taxonomy = taxonomy
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self.cat = QComboBox()
        self.cat.addItem("— category —", "")
        for c in taxonomy:
            self.cat.addItem(c, c)
        self.sub = QComboBox()

        self.cat.currentIndexChanged.connect(self._reload_subs)
        layout.addWidget(self.cat, 2)
        layout.addWidget(self.sub, 2)

        remove = QPushButton("✕")
        remove.setFixedWidth(32)
        remove.clicked.connect(lambda: on_remove(self))
        layout.addWidget(remove)

        if tag and tag.cat:
            i = self.cat.findData(tag.cat)
            self.cat.setCurrentIndex(i if i >= 0 else 0)
            self._reload_subs()
            j = self.sub.findData(tag.sub)
            self.sub.setCurrentIndex(j if j >= 0 else 0)
        else:
            self._reload_subs()

    def _reload_subs(self):
        cat = self.cat.currentData()
        self.sub.clear()
        self.sub.addItem("(no sub-category)", "")
        for s in self.taxonomy.get(cat, []):
            self.sub.addItem(s, s)
        self.sub.setEnabled(bool(cat))

    def tag(self) -> Optional[Tag]:
        cat = self.cat.currentData()
        if not cat:
            return None
        return Tag(cat, self.sub.currentData() or "")


class ItemDialog(QDialog):
    """Modal dialog to create or edit a single inventory item."""

    def __init__(self, taxonomy, item: Optional[InventoryItem] = None, parent=None):
        super().__init__(parent)
        self.taxonomy = taxonomy
        self.original_name = item.name if item else ""
        self.setWindowTitle("Edit item" if item else "Add item")
        self.setMinimumWidth(460)

        root = QVBoxLayout(self)
        form = QFormLayout()

        self.name = QLineEdit(item.name if item else "")
        self.name.setEnabled(item is None)  # name is the key; immutable on edit
        self.supplier = QLineEdit(item.supplier if item else "")
        self.code = QLineEdit(item.code if item else "")
        self.unit = QLineEdit(item.unit if item else "")
        self.location = QLineEdit(item.location if item else "")
        self.location.setPlaceholderText("e.g. room, front lobby, laundry, storage A2")
        self.qty = self._spin(item.quantity if item else 0)
        self.minimum = self._spin(item.minimum if item else 1)
        self.notes = QLineEdit(item.notes if item else "")

        form.addRow("Item name *", self.name)
        form.addRow("Supplier", self.supplier)
        form.addRow("Supplier code", self.code)
        form.addRow("Location", self.location)
        form.addRow("Unit", self.unit)
        form.addRow("Quantity on hand", self.qty)
        form.addRow("Minimum level", self.minimum)
        form.addRow("Notes", self.notes)
        root.addLayout(form)

        root.addWidget(QLabel("Categories (an item can belong to several):"))
        self._rows: List[_TagRow] = []
        self._rows_box = QVBoxLayout()
        self._rows_box.setContentsMargins(0, 0, 0, 0)
        holder = QWidget()
        holder.setLayout(self._rows_box)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setWidget(holder)
        scroll.setMaximumHeight(170)
        root.addWidget(scroll)

        add_tag = QPushButton("+ Add category")
        add_tag.clicked.connect(lambda: self._add_row(None))
        root.addWidget(add_tag, alignment=Qt.AlignLeft)

        existing = (item.tags if item and item.tags else [None])
        for t in existing:
            self._add_row(t)

        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

    def _spin(self, value: float) -> QDoubleSpinBox:
        s = QDoubleSpinBox()
        s.setRange(0, 1_000_000)
        s.setDecimals(1)
        s.setSingleStep(1)
        s.setValue(float(value))
        return s

    def _add_row(self, tag: Optional[Tag]):
        row = _TagRow(self.taxonomy, tag, self._remove_row)
        self._rows.append(row)
        self._rows_box.addWidget(row)

    def _remove_row(self, row: _TagRow):
        if row in self._rows:
            self._rows.remove(row)
            row.setParent(None)

    def _on_accept(self):
        if not self.name.text().strip():
            QMessageBox.warning(self, "Missing name", "Item name is required.")
            return
        self.accept()

    # ---- result --------------------------------------------------------
    def result_item(self) -> InventoryItem:
        seen, tags = set(), []
        for row in self._rows:
            t = row.tag()
            if not t:
                continue
            key = (t.cat, t.sub)
            if key in seen:
                continue
            seen.add(key)
            tags.append(t)
        return InventoryItem(
            name=self.name.text().strip(),
            supplier=self.supplier.text().strip(),
            code=self.code.text().strip(),
            quantity=self.qty.value(),
            unit=self.unit.text().strip(),
            minimum=self.minimum.value(),
            tags=tags,
            location=self.location.text().strip(),
            notes=self.notes.text().strip(),
        )
