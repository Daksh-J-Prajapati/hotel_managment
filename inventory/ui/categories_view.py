"""Categories tab: edit the category -> sub-category taxonomy in-app."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QGroupBox, QHBoxLayout, QInputDialog, QLabel, QListWidget, QMessageBox,
    QPushButton, QVBoxLayout, QWidget,
)

from .effects import heading
from . import theme


def _sub_label(text: str) -> QLabel:
    lbl = QLabel(text)
    lbl.setStyleSheet(f"color:{theme.MUTED}; font-size:12px; letter-spacing:1px;")
    return lbl


class CategoriesView(QWidget):
    def __init__(self, controller):
        super().__init__()
        self.c = controller

        # Centered, max-width console panel.
        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 14, 16, 16)
        outer.addWidget(heading("Category Matrix"))

        row = QHBoxLayout()
        row.addStretch(1)
        panel = QGroupBox()
        panel.setMinimumWidth(680)
        panel.setMaximumWidth(860)
        root = QVBoxLayout(panel)
        root.setContentsMargins(24, 22, 24, 22)
        root.setSpacing(14)
        root.addWidget(QLabel(
            "Manage the category → sub-category taxonomy. Items can be tagged "
            "with any category, and any of its sub-categories."
        ))

        cols = QHBoxLayout()
        cols.setSpacing(20)

        # Categories column
        cat_col = QVBoxLayout()
        cat_col.addWidget(_sub_label("CATEGORIES"))
        self.cats = QListWidget()
        self.cats.currentTextChanged.connect(self._load_subs)
        cat_col.addWidget(self.cats)
        cb = QHBoxLayout()
        add_c = QPushButton("+ Add")
        add_c.clicked.connect(self._add_cat)
        del_c = QPushButton("Remove")
        del_c.setObjectName("danger")
        del_c.clicked.connect(self._del_cat)
        cb.addWidget(add_c)
        cb.addWidget(del_c)
        cat_col.addLayout(cb)
        cols.addLayout(cat_col)

        # Sub-categories column
        sub_col = QVBoxLayout()
        sub_col.addWidget(_sub_label("SUB-CATEGORIES"))
        self.subs = QListWidget()
        sub_col.addWidget(self.subs)
        sb = QHBoxLayout()
        add_s = QPushButton("+ Add")
        add_s.clicked.connect(self._add_sub)
        del_s = QPushButton("Remove")
        del_s.setObjectName("danger")
        del_s.clicked.connect(self._del_sub)
        sb.addWidget(add_s)
        sb.addWidget(del_s)
        sub_col.addLayout(sb)
        cols.addLayout(sub_col)

        root.addLayout(cols)

        save = QPushButton("Save taxonomy")
        save.clicked.connect(self._save)
        root.addWidget(save, alignment=Qt.AlignRight)

        row.addWidget(panel)
        row.addStretch(1)
        outer.addLayout(row)
        outer.addStretch(1)

        self.reload()

    def reload(self):
        self.cats.clear()
        for c in self.c.config.taxonomy:
            self.cats.addItem(c)
        if self.cats.count():
            self.cats.setCurrentRow(0)

    def _load_subs(self, cat):
        self.subs.clear()
        for s in self.c.config.taxonomy.get(cat, []):
            self.subs.addItem(s)

    def _add_cat(self):
        name, ok = QInputDialog.getText(self, "Add category", "Category name:")
        name = name.strip().lower()
        if ok and name and name not in self.c.config.taxonomy:
            self.c.config.taxonomy[name] = []
            self.reload()

    def _del_cat(self):
        item = self.cats.currentItem()
        if not item:
            return
        name = item.text()
        if QMessageBox.question(self, "Remove", f"Remove category '{name}'?") == QMessageBox.Yes:
            self.c.config.taxonomy.pop(name, None)
            self.reload()

    def _add_sub(self):
        cat_item = self.cats.currentItem()
        if not cat_item:
            return
        cat = cat_item.text()
        name, ok = QInputDialog.getText(self, "Add sub-category", f"Sub-category for '{cat}':")
        name = name.strip().lower()
        if ok and name and name not in self.c.config.taxonomy[cat]:
            self.c.config.taxonomy[cat].append(name)
            self._load_subs(cat)

    def _del_sub(self):
        cat_item, sub_item = self.cats.currentItem(), self.subs.currentItem()
        if not cat_item or not sub_item:
            return
        self.c.config.taxonomy[cat_item.text()].remove(sub_item.text())
        self._load_subs(cat_item.text())

    def _save(self):
        self.c.config.save()
        self.c.taxonomy_changed()
        QMessageBox.information(self, "Saved", "Taxonomy saved.")
