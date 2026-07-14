"""Check-In / Check-Out views.

One class, two modes: an instance is either an IN view or an OUT view, so the
app can show them as two separate tabs. Each records stock movements and
(on check-out) fires low-stock alerts. The panel is centered and enlarged.
"""

from __future__ import annotations

from typing import List

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox, QDoubleSpinBox, QFormLayout, QGroupBox, QHBoxLayout, QLabel,
    QLineEdit, QMessageBox, QPushButton, QVBoxLayout, QWidget,
)

from ..models import InventoryItem, fmt_num
from .effects import pulse_glow
from . import theme


class CheckMovementView(QWidget):
    """Records a stock movement in a single direction (``mode`` = 'in'|'out')."""

    def __init__(self, controller, mode: str):
        super().__init__()
        assert mode in ("in", "out")
        self.c = controller
        self.mode = mode
        self.sign = 1 if mode == "in" else -1
        self._items: List[InventoryItem] = []

        is_in = mode == "in"
        accent = theme.OK if is_in else theme.WARN
        title = "STOCK IN — RECEIVE / RESTOCK" if is_in else "CHECK OUT — USE / ISSUE"
        glyph = "⬇" if is_in else "⬆"

        # Center the panel both horizontally and vertically.
        outer = QVBoxLayout(self)
        outer.addStretch(1)
        mid = QHBoxLayout()
        mid.addStretch(1)

        box = QGroupBox()
        box.setMinimumWidth(660)
        box.setMaximumWidth(760)
        col = QVBoxLayout(box)
        col.setContentsMargins(34, 30, 34, 30)
        col.setSpacing(16)

        # Big glowing glyph + heading
        head = QLabel(f"{glyph}  {title}")
        head.setAlignment(Qt.AlignCenter)
        head.setStyleSheet(
            f"color:{accent}; font-family:'{theme.GAME_FONT}'; font-size:20px; "
            f"font-weight:800; letter-spacing:3px;"
        )
        pulse_glow(head, accent, min_radius=8, max_radius=22)
        col.addWidget(head)

        form = QFormLayout()
        form.setSpacing(16)
        form.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)

        self.item = QComboBox()
        self.item.setMinimumHeight(44)
        self.item.currentIndexChanged.connect(self._update_current)

        self.qty = QDoubleSpinBox()
        self.qty.setRange(0.5, 1_000_000)
        self.qty.setDecimals(1)
        self.qty.setValue(1)
        self.qty.setSingleStep(1)
        self.qty.setMinimumHeight(44)

        self.current = QLineEdit()
        self.current.setReadOnly(True)
        self.current.setMinimumHeight(44)
        self.user = QLineEdit()
        self.user.setMinimumHeight(40)
        self.user.setPlaceholderText(
            "e.g. Delivery — PO#1234" if is_in else "e.g. Housekeeping — room 204"
        )
        self.note = QLineEdit()
        self.note.setMinimumHeight(40)
        self.note.setPlaceholderText("Reason for movement")

        for label, widget in (
            ("Item", self.item), ("Quantity", self.qty),
            ("Current on hand", self.current),
            ("Person / reference", self.user), ("Note", self.note),
        ):
            tag = QLabel(label)
            tag.setStyleSheet(f"color:{theme.MUTED}; font-size:13px; letter-spacing:0.5px;")
            form.addRow(tag, widget)
        col.addLayout(form)

        self.action_btn = QPushButton(f"{glyph}  STOCK IN" if is_in else f"{glyph}  CHECK OUT")
        self.action_btn.clicked.connect(self._move)
        self.action_btn.setMinimumHeight(56)
        tint = "rgba(52,211,153,0.14)" if is_in else "rgba(251,191,36,0.14)"
        hover = "rgba(52,211,153,0.30)" if is_in else "rgba(251,191,36,0.30)"
        self.action_btn.setStyleSheet(
            f"QPushButton {{ background:{tint}; color:{accent}; "
            f"border:1px solid {accent}; border-radius:10px; padding:14px; "
            f"font-family:'{theme.GAME_FONT}'; font-weight:800; font-size:15px; "
            f"letter-spacing:3px; }}"
            f"QPushButton:hover {{ background:{hover}; color:#ffffff; }}"
        )
        pulse_glow(self.action_btn, accent, min_radius=8, max_radius=24)
        col.addWidget(self.action_btn)

        hint = QLabel(
            "Adds to on-hand stock."
            if is_in
            else "Blocked below zero. Crossing below the minimum sends a low-stock email alert."
        )
        hint.setWordWrap(True)
        hint.setAlignment(Qt.AlignCenter)
        hint.setStyleSheet(f"color:{theme.MUTED}; font-size:12px;")
        col.addWidget(hint)

        mid.addWidget(box)
        mid.addStretch(1)
        outer.addLayout(mid)
        outer.addStretch(1)

    def set_items(self, items: List[InventoryItem]):
        self._items = sorted(items, key=lambda i: i.name.lower())
        prev = self.item.currentData()
        self.item.blockSignals(True)
        self.item.clear()
        for it in self._items:
            label = f"{it.name} — {fmt_num(it.quantity)} {it.unit}".strip()
            if it.is_low:
                label += "  ⚠"
            self.item.addItem(label, it.name)
        i = self.item.findData(prev)
        self.item.setCurrentIndex(i if i >= 0 else 0)
        self.item.blockSignals(False)
        self._update_current()

    def _current_item(self):
        name = self.item.currentData()
        return next((it for it in self._items if it.name == name), None)

    def _update_current(self):
        it = self._current_item()
        self.current.setText(
            f"{fmt_num(it.quantity)} {it.unit} (min {fmt_num(it.minimum)})" if it else "—"
        )

    def _move(self):
        it = self._current_item()
        if not it:
            QMessageBox.warning(self, "No item", "Select an item first.")
            return
        delta = self.sign * self.qty.value()
        user, note = self.user.text().strip(), self.note.text().strip()

        def work():
            return self.c.client.adjust_quantity(it.name, delta, user, note)

        def ok(result):
            item, _txn, crossed = result
            self.note.clear()
            if crossed:
                self.c.notify_low_stock(item)
            verb = "Stocked in" if self.sign > 0 else "Checked out"
            self.c.reload(f"{verb} {fmt_num(abs(delta))} {it.unit} of '{it.name}'.")

        self.c.run_async(work, on_ok=ok, on_err=lambda m: QMessageBox.critical(self, "Error", m))
