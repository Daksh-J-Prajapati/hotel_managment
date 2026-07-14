"""Activity tab: recent check in/out transactions read from the sheet."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView, QHBoxLayout, QHeaderView, QMessageBox, QPushButton,
    QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from .effects import heading


class ActivityView(QWidget):
    def __init__(self, controller):
        super().__init__()
        self.c = controller

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        bar = QHBoxLayout()
        bar.addWidget(heading("Activity Log"))
        bar.addStretch(1)
        refresh = QPushButton("↻ Refresh log")
        refresh.clicked.connect(self.refresh)
        bar.addWidget(refresh)
        root.addLayout(bar)

        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(
            ["Timestamp", "Item", "Action", "Change", "New qty", "By / note"]
        )
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(5, QHeaderView.Stretch)
        root.addWidget(self.table)

    def refresh(self):
        if not self.c.client.connected:
            QMessageBox.information(self, "Not connected", "Connect to the sheet first.")
            return
        self.c.run_async(
            lambda: self.c.client.list_transactions(),
            on_ok=self._render,
            on_err=lambda m: QMessageBox.critical(self, "Error", m),
        )

    def _render(self, rows):
        self.table.setRowCount(len(rows))
        for r, row in enumerate(rows):
            note = " · ".join(x for x in [str(row.get("User", "")), str(row.get("Note", ""))] if x)
            values = [
                row.get("Timestamp", ""), row.get("Item", ""), row.get("Action", ""),
                row.get("Change", ""), row.get("NewQuantity", ""), note,
            ]
            for col, val in enumerate(values):
                item = QTableWidgetItem(str(val))
                if col in (3, 4):
                    item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                self.table.setItem(r, col, item)
