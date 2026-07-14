"""Masterlist tab: searchable, filterable inventory table with CRUD.

Styled to match the HTML prototype — KPI cards, colored category chips,
and LOW/OK status pills.
"""

from __future__ import annotations

from typing import List

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView, QCheckBox, QComboBox, QFrame, QHBoxLayout, QHeaderView,
    QLabel, QLineEdit, QMessageBox, QProgressBar, QPushButton, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget,
)

from ..models import InventoryItem, fmt_num
from .item_dialog import ItemDialog
from .effects import game_heading, pulse_glow
from .icons import edit_icon, trash_icon
from . import theme

_LOW_BG = QColor(60, 24, 24)


def _kpi_card(title: str, accent: str = theme.ACCENT) -> QFrame:
    card = QFrame()
    card.setMinimumWidth(150)
    card.setStyleSheet(
        f"QFrame {{ background: qlineargradient(x1:0,y1:0,x2:0,y2:1, "
        f"stop:0 {theme.PANEL}, stop:1 #0a1122); "
        f"border:1px solid {theme.LINE_HI}; border-radius:12px; }}"
    )
    lay = QVBoxLayout(card)
    lay.setContentsMargins(18, 12, 18, 12)
    num = QLabel("0")
    num.setStyleSheet(
        f"font-size:32px; font-weight:800; border:none; color:{accent}; "
        f"font-family:'{theme.GAME_FONT}'; letter-spacing:2px;"
    )
    lbl = QLabel(title.upper())
    lbl.setStyleSheet(
        f"color:{theme.MUTED}; font-size:11px; border:none; letter-spacing:1.5px;"
    )
    lay.addWidget(num)
    lay.addWidget(lbl)
    card.num = num  # type: ignore[attr-defined]
    pulse_glow(card, accent, min_radius=8, max_radius=22)
    return card


class MasterlistView(QWidget):
    def __init__(self, controller):
        super().__init__()
        self.c = controller
        self._items: List[InventoryItem] = []

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.addWidget(game_heading("Inventory Masterlist"))

        # KPI cards
        kpis = QHBoxLayout()
        self.card_items = _kpi_card("Distinct items", theme.ACCENT)
        self.card_cats = _kpi_card("Categories", theme.ACCENT2)
        self.card_low = _kpi_card("Below minimum", theme.DANGER)
        for c in (self.card_items, self.card_cats, self.card_low):
            kpis.addWidget(c)
        kpis.addStretch(1)
        root.addLayout(kpis)

        # Toolbar
        bar = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search item or supplier…")
        self.search.textChanged.connect(self.render)
        self.cat = QComboBox()
        self.cat.currentIndexChanged.connect(self._on_cat_change)
        self.sub = QComboBox()
        self.sub.currentIndexChanged.connect(self.render)
        self.low_only = QCheckBox("Low stock only")
        self.low_only.stateChanged.connect(self.render)
        bar.addWidget(self.search, 2)
        bar.addWidget(self.cat)
        bar.addWidget(self.sub)
        bar.addWidget(self.low_only)
        bar.addStretch(1)
        add_btn = QPushButton("+ Add item")
        add_btn.clicked.connect(self._add)
        bar.addWidget(add_btn)
        root.addLayout(bar)

        # Table
        self.table = QTableWidget(0, 9)
        self.table.setHorizontalHeaderLabels(
            ["ITEM", "SUPPLIER", "LOCATION", "CATEGORIES", "ON HAND", "MIN",
             "LEVEL", "STATUS", ""]
        )
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setShowGrid(False)
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.Stretch)     # ITEM
        hh.setSectionResizeMode(3, QHeaderView.Stretch)     # CATEGORIES
        self.table.setColumnWidth(6, 150)                   # LEVEL
        root.addWidget(self.table)

        self._reload_filters()

    # ---- data hooks ----------------------------------------------------
    def set_items(self, items: List[InventoryItem]):
        self._items = items
        self._reload_filters()
        self.render()

    def _reload_filters(self):
        cur = self.cat.currentData()
        self.cat.blockSignals(True)
        self.cat.clear()
        self.cat.addItem("All categories", "")
        for c in self.c.config.taxonomy:
            self.cat.addItem(c, c)
        i = self.cat.findData(cur)
        self.cat.setCurrentIndex(i if i >= 0 else 0)
        self.cat.blockSignals(False)
        self._reload_subs()

    def _reload_subs(self):
        cat = self.cat.currentData()
        self.sub.blockSignals(True)
        self.sub.clear()
        self.sub.addItem("All sub-categories", "")
        for s in self.c.config.taxonomy.get(cat, []):
            self.sub.addItem(s, s)
        self.sub.setEnabled(bool(cat))
        self.sub.blockSignals(False)

    def _on_cat_change(self):
        self._reload_subs()
        self.render()

    # ---- rendering -----------------------------------------------------
    def render(self):
        q = self.search.text().lower()
        cat = self.cat.currentData() or ""
        sub = self.sub.currentData() or ""
        low_only = self.low_only.isChecked()

        rows = [
            it for it in self._items
            if (q in it.name.lower() or q in it.supplier.lower())
            and it.matches_filter(cat, sub)
            and (not low_only or it.is_low)
        ]

        low_total = sum(1 for it in self._items if it.is_low)
        self.card_items.num.setText(str(len(self._items)))
        self.card_cats.num.setText(str(len(self.c.config.taxonomy)))
        self.card_low.num.setText(str(low_total))
        self.card_low.num.setStyleSheet(
            f"font-size:32px; font-weight:800; border:none; letter-spacing:2px; "
            f"font-family:'{theme.GAME_FONT}'; "
            f"color:{theme.DANGER if low_total else theme.TEXT};"
        )

        self.table.setRowCount(len(rows))
        for r, it in enumerate(rows):
            name_txt = it.name + (f"\n{it.notes}" if it.notes else "")
            self._set(r, 0, name_txt)
            self._set(r, 1, it.supplier or "—")
            self._set(r, 2, it.location or "—")
            self.table.setCellWidget(r, 3, self._chip_bar(it))
            self._set(r, 4, f"{fmt_num(it.quantity)} {it.unit}".strip(),
                      Qt.AlignRight | Qt.AlignVCenter)
            self._set(r, 5, fmt_num(it.minimum), Qt.AlignRight | Qt.AlignVCenter)
            self.table.setCellWidget(r, 6, self._level_bar(it))
            self.table.setCellWidget(r, 7, self._pill(it.is_low))
            self._set_actions(r, it)
            if it.is_low:
                for col in (0, 1, 2, 4, 5):
                    cell = self.table.item(r, col)
                    if cell:
                        cell.setBackground(_LOW_BG)
        self.table.resizeRowsToContents()

    def _level_bar(self, it: InventoryItem) -> QWidget:
        """A HUD-style stock 'health bar' with the actual have/min count."""
        wrap = QWidget()
        lay = QVBoxLayout(wrap)
        lay.setContentsMargins(8, 4, 8, 4)
        lay.setSpacing(3)
        bar = QProgressBar()
        bar.setTextVisible(False)
        bar.setFixedHeight(8)
        bar.setRange(0, 100)
        if it.minimum > 0:
            pct = max(4, min(100, int(it.quantity / (it.minimum * 2) * 100)))
        else:
            pct = 100
        bar.setValue(pct)
        color = theme.DANGER if it.is_low else theme.OK
        bar.setStyleSheet(
            f"QProgressBar {{ background:#0a1122; border:1px solid {color}; "
            f"border-radius:5px; }} "
            f"QProgressBar::chunk {{ background:{color}; border-radius:4px; }}"
        )
        lay.addWidget(bar)
        # actual on-hand vs minimum, right beneath the bar
        count = QLabel(f"{fmt_num(it.quantity)} / {fmt_num(it.minimum)}")
        count.setAlignment(Qt.AlignCenter)
        count.setToolTip("on hand / minimum")
        count.setStyleSheet(f"color:{color}; font-size:11px; font-weight:700;")
        lay.addWidget(count)
        return wrap

    def _set(self, row, col, text, align=Qt.AlignLeft | Qt.AlignVCenter):
        item = QTableWidgetItem(str(text))
        item.setTextAlignment(align)
        self.table.setItem(row, col, item)

    def _chip_bar(self, it: InventoryItem) -> QWidget:
        wrap = QWidget()
        lay = QHBoxLayout(wrap)
        lay.setContentsMargins(6, 3, 6, 3)
        lay.setSpacing(3)
        if not it.tags:
            lay.addWidget(QLabel("—"))
        for t in it.tags:
            chip = QLabel(str(t))
            chip.setStyleSheet(theme.chip_style(t.cat))
            lay.addWidget(chip)
        lay.addStretch(1)
        return wrap

    def _pill(self, is_low: bool) -> QWidget:
        wrap = QWidget()
        lay = QHBoxLayout(wrap)
        lay.setContentsMargins(6, 3, 6, 3)
        pill = QLabel("LOW" if is_low else "OK")
        if is_low:
            pill.setStyleSheet(
                f"background:rgba(248,113,113,0.18); color:{theme.DANGER}; "
                f"border-radius:10px; padding:2px 10px; font-weight:600; font-size:11px;"
            )
        else:
            pill.setStyleSheet(
                f"background:rgba(52,211,153,0.16); color:{theme.OK}; "
                f"border-radius:10px; padding:2px 10px; font-weight:600; font-size:11px;"
            )
        lay.addWidget(pill)
        lay.addStretch(1)
        return wrap

    def _set_actions(self, row, it: InventoryItem):
        wrap = QWidget()
        lay = QHBoxLayout(wrap)
        lay.setContentsMargins(4, 2, 4, 2)
        lay.setSpacing(6)

        edit = QPushButton()
        edit.setObjectName("ghost")
        edit.setIcon(edit_icon(theme.ACCENT))
        edit.setIconSize(QSize(18, 18))
        edit.setToolTip(f"Edit “{it.name}”")
        edit.setFixedSize(40, 30)
        edit.setCursor(Qt.PointingHandCursor)
        edit.clicked.connect(lambda _=False, name=it.name: self._edit(name))

        delete = QPushButton()
        delete.setObjectName("danger")
        delete.setIcon(trash_icon("#fecdd3"))
        delete.setIconSize(QSize(18, 18))
        delete.setToolTip(f"Delete “{it.name}”")
        delete.setFixedSize(40, 30)
        delete.setCursor(Qt.PointingHandCursor)
        delete.clicked.connect(lambda _=False, name=it.name: self._delete(name))

        lay.addWidget(edit)
        lay.addWidget(delete)
        lay.addStretch(1)
        self.table.setCellWidget(row, 8, wrap)

    def _find(self, name):
        return next((it for it in self._items if it.name == name), None)

    # ---- actions -------------------------------------------------------
    def _add(self):
        dlg = ItemDialog(self.c.config.taxonomy, None, self)
        if dlg.exec():
            item = dlg.result_item()
            self.c.run_async(
                lambda: self.c.client.add_item(item),
                on_ok=lambda _: self.c.reload(f"Added '{item.name}'."),
                on_err=self._err,
            )

    def _edit(self, name):
        item = self._find(name)
        if not item:
            return
        dlg = ItemDialog(self.c.config.taxonomy, item, self)
        if dlg.exec():
            updated = dlg.result_item()
            self.c.run_async(
                lambda: self.c.client.update_item(updated, original_name=name),
                on_ok=lambda _: self.c.reload(f"Updated '{updated.name}'."),
                on_err=self._err,
            )

    def _delete(self, name):
        if QMessageBox.question(self, "Delete item", f"Delete '{name}'?") != QMessageBox.Yes:
            return
        self.c.run_async(
            lambda: self.c.client.delete_item(name),
            on_ok=lambda _: self.c.reload(f"Deleted '{name}'."),
            on_err=self._err,
        )

    def _err(self, msg):
        QMessageBox.critical(self, "Error", msg)
