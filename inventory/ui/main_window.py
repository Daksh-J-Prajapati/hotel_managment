"""Main window: owns config + Sheets client, coordinates tabs and threads."""

from __future__ import annotations

import json
from typing import Callable, List

from PySide6.QtCore import Qt, QThreadPool
from PySide6.QtWidgets import (
    QApplication, QHBoxLayout, QLabel, QMainWindow, QMessageBox, QTabWidget,
    QVBoxLayout, QWidget,
)

from ..config import AppConfig, DEFAULT_ALERT_RECIPIENT
from ..emailer import (
    EmailError, send_low_stock_alert, send_low_stock_digest, send_low_stock_sms,
)
from ..models import fmt_num
from ..local_store import LocalStore
from ..models import InventoryItem
from ..resources import resource_path
from ..sheets import SheetsClient, SheetsError
from .activity_view import ActivityView
from .categories_view import CategoriesView
from .checkinout_view import CheckMovementView
from .dashboard_view import DashboardView
from .effects import LEDIndicator, fade_in, glow, pulse_glow
from .masterlist_view import MasterlistView
from .settings_view import SettingsView
from . import theme
from .workers import Worker

_SEED_PATH = resource_path("seed_data.json")


class MainWindow(QMainWindow):
    def __init__(self, config: AppConfig):
        super().__init__()
        self.config = config
        # Start in offline mode (local store, seeded) so the app is populated
        # without any Google login — like the prototype. Connecting a sheet
        # swaps this for a SheetsClient.
        self.client = LocalStore()
        self.offline = True
        self.pool = QThreadPool.globalInstance()
        self.items: List[InventoryItem] = []

        self.setWindowTitle("Inventory Manager")
        self.setMinimumSize(820, 500)   # allow shrinking on smaller screens
        self.resize(1024, 660)

        self.tabs = QTabWidget()
        self.dashboard = DashboardView(self)
        self.masterlist = MasterlistView(self)
        self.checkin = CheckMovementView(self, "in")
        self.checkout = CheckMovementView(self, "out")
        self.activity = ActivityView(self)
        self.categories = CategoriesView(self)
        self.settings = SettingsView(self)
        self.tabs.addTab(self.dashboard, "Dashboard")
        self.tabs.addTab(self.masterlist, "Masterlist")
        self.tabs.addTab(self.checkin, "Stock In")
        self.tabs.addTab(self.checkout, "Check Out")
        self.tabs.addTab(self.activity, "Activity")
        self.tabs.addTab(self.categories, "Categories")
        self.tabs.addTab(self.settings, "Settings")
        self.tabs.currentChanged.connect(self._on_tab_changed)

        self.setCentralWidget(self._build_shell())
        self._build_menu()

        # Populate immediately (synchronously) from the offline local store.
        self.client.connect()
        self._apply_items(
            self.client.list_items(),
            "Offline preview — not connected to a Google Sheet.",
        )

    def _build_shell(self) -> QWidget:
        """Header bar (glowing title + status LED) stacked above the tabs."""
        shell = QWidget()
        col = QVBoxLayout(shell)
        col.setContentsMargins(16, 12, 16, 8)
        col.setSpacing(10)

        header = QWidget()
        hb = QHBoxLayout(header)
        hb.setContentsMargins(6, 0, 6, 0)

        title = QLabel("◈  INVENTORY  MANAGER")
        title.setObjectName("appTitle")
        pulse_glow(title, theme.ACCENT, min_radius=12, max_radius=30, duration=2600)
        badge = QLabel("HOTEL SUPPLIES")
        badge.setObjectName("badge")

        self.status_led = LEDIndicator(theme.OK, size=16)
        self.led_text = QLabel("SYSTEM ONLINE")
        self.led_text.setObjectName("ledText")

        hb.addWidget(title)
        hb.addWidget(badge)
        hb.addStretch(1)
        hb.addWidget(self.status_led)
        hb.addWidget(self.led_text)

        col.addWidget(header)
        col.addWidget(self.tabs)
        return shell

    def _on_tab_changed(self, index: int):
        w = self.tabs.widget(index)
        if w is not None:
            self._tab_anim = fade_in(w)

    def _set_led(self, color: str, text: str):
        self.status_led.set_color(color)
        self.led_text.setText(text)
        self.led_text.setStyleSheet(f"color:{color}; font-size:11px; font-weight:700; letter-spacing:2px;")

    def _build_menu(self):
        m = self.menuBar().addMenu("&Sheet")
        m.addAction("Connect to Google Sheet", self.connect_sheet)
        m.addAction("Refresh", lambda: self.reload("Refreshed."))
        m.addSeparator()
        m.addAction("Import starter data…", self.import_seed)

        alerts = self.menuBar().addMenu("&Alerts")
        alerts.addAction("Send low-stock report now", self.notify_low_stock_report)

    # ---- async plumbing ------------------------------------------------
    def run_async(self, fn: Callable, on_ok: Callable, on_err: Callable):
        worker = Worker(fn)
        worker.signals.result.connect(on_ok)
        worker.signals.error.connect(on_err)
        self.pool.start(worker)

    # ---- connection / data ---------------------------------------------
    def connect_sheet(self):
        self.statusBar().showMessage("Connecting to Google Sheet…")
        self._set_led(theme.WARN, "CONNECTING…")
        QApplication.setOverrideCursor(Qt.WaitCursor)
        sheet_client = SheetsClient(self.config)

        def done(_):
            QApplication.restoreOverrideCursor()
            self.client = sheet_client   # swap offline store -> live sheet
            self.offline = False
            self.reload("Connected to Google Sheet.")

        def failed(msg):
            QApplication.restoreOverrideCursor()
            self.statusBar().showMessage("Connection failed — still in offline preview.")
            self._set_led(theme.DANGER, "CONNECT FAILED")
            QMessageBox.critical(self, "Connection failed", msg)

        self.run_async(sheet_client.connect, on_ok=done, on_err=failed)

    def reload(self, status: str = ""):
        if not self.client.connected:
            self.statusBar().showMessage("Not connected. Configure Settings, then Connect.")
            return

        self.run_async(
            self.client.list_items,
            on_ok=lambda items: self._apply_items(items, status),
            on_err=lambda m: QMessageBox.critical(self, "Error", m),
        )

    def _apply_items(self, items, status: str = ""):
        self.items = items
        self.dashboard.set_items(items)
        self.masterlist.set_items(items)
        self.checkin.set_items(items)
        self.checkout.set_items(items)
        low = sum(1 for it in items if it.is_low)
        prefix = "Offline · " if self.offline else "Sheet · "
        msg = status or "Loaded."
        self.statusBar().showMessage(f"{prefix}{msg}  {len(items)} items · {low} below minimum.")
        if self.offline:
            self._set_led(theme.ACCENT, "OFFLINE MODE")
        else:
            self._set_led(theme.OK, "SHEET LIVE")

    # ---- callbacks used by views ---------------------------------------
    def taxonomy_changed(self):
        self.masterlist._reload_filters()
        self.masterlist.render()

    def _ensure_recipient(self):
        """Guarantee low-stock alerts always target the motel address."""
        if not self.config.alert.recipients:
            self.config.alert.recipients = [DEFAULT_ALERT_RECIPIENT]
        if not self.config.alert.sender_email:
            self.config.alert.sender_email = DEFAULT_ALERT_RECIPIENT

    def notify_low_stock(self, item: InventoryItem):
        """Auto alert (email + SMS) when an item crosses below its minimum."""
        alert = self.config.alert
        if not (alert.enabled and alert.can_send()):
            self.statusBar().showMessage(
                f"'{item.name}' is below minimum — set the sending Gmail + App "
                f"Password (Settings → Alert notifications) to send alerts."
            )
            return
        sms_addrs = alert.sms_addresses()

        def send():
            if alert.recipients:
                send_low_stock_alert(alert, item)     # email
            if sms_addrs:
                send_low_stock_sms(alert, [item])     # text (all contacts)

        dests = []
        if alert.recipients:
            dests.append(", ".join(alert.recipients))
        if sms_addrs:
            dests.append(alert.sms_display())
        where = " and ".join(dests) or "(no destination set)"
        self.run_async(
            send,
            on_ok=lambda _: self.statusBar().showMessage(
                f"Low-stock alert sent to {where} for '{item.name}'."),
            on_err=lambda m: self.statusBar().showMessage(f"Alert failed: {m}"),
        )

    def notify_low_stock_report(self):
        """Manual: show an in-app notification of all low/out items and text it."""
        out = [i for i in self.items if i.quantity <= 0]
        low = [i for i in self.items if 0 < i.quantity < i.minimum]
        attention = out + low
        alert = self.config.alert
        sms_addrs = alert.sms_addresses()

        if not attention:
            QMessageBox.information(
                self, "Low-stock report",
                "✔ All items are at or above their minimum — nothing to report."
            )
            return

        # --- in-app (manual) notification ---
        lines = [f"{len(out)} out of stock, {len(low)} below minimum.", ""]
        for it in out:
            lines.append(f"🔴 OUT — {it.name} ({it.location or '—'})")
        for it in low:
            lines.append(
                f"🟡 LOW — {it.name}: {fmt_num(it.quantity)} {it.unit} "
                f"(min {fmt_num(it.minimum)})"
            )
        can_send = alert.enabled and alert.can_send()
        email_to = ", ".join(alert.recipients) if (can_send and alert.recipients) else ""
        text_to = alert.sms_display() if (can_send and sms_addrs) else ""
        if can_send and (email_to or text_to):
            parts = []
            if email_to:
                parts.append(f"📧 Emailing to {email_to}")
            if text_to:
                parts.append(f"📱 Texting {text_to}")
            info = "\n".join(parts)
        else:
            info = ("⚠ Not sent — set the sending Gmail + App Password (and phone "
                    "carrier for texts) under Settings → Alert notifications.")

        box = QMessageBox(self)
        box.setWindowTitle("Low-stock report")
        box.setIcon(QMessageBox.Warning)
        box.setText(f"{len(attention)} item(s) need attention.")
        box.setInformativeText(info)
        box.setDetailedText("\n".join(lines))
        box.exec()

        # --- send the report (email + text) ---
        if not (can_send and (email_to or text_to)):
            self.statusBar().showMessage(
                "Report shown but NOT sent — finish Settings → Alert notifications."
            )
            return
        items = list(attention)

        def send():
            if email_to:
                send_low_stock_digest(alert, items)   # full email report
            if text_to:
                send_low_stock_sms(alert, items)      # short text summary

        where = " and ".join(x for x in [email_to, text_to] if x)
        self.run_async(
            send,
            on_ok=lambda _: self.statusBar().showMessage(
                f"Low-stock report ({len(items)} items) sent to {where}."
            ),
            on_err=lambda m: QMessageBox.critical(self, "Send failed", m),
        )

    def import_seed(self):
        if not self.client.connected:
            QMessageBox.information(self, "Not connected", "Connect to the sheet first.")
            return
        if not _SEED_PATH.exists():
            QMessageBox.warning(self, "Missing", f"Seed file not found:\n{_SEED_PATH}")
            return
        if QMessageBox.question(
            self, "Import starter data",
            "This OVERWRITES the entire Inventory tab with the 126 bundled "
            "starter items. Continue?",
        ) != QMessageBox.Yes:
            return
        data = json.loads(_SEED_PATH.read_text(encoding="utf-8"))
        items = [InventoryItem.from_dict(d) for d in data]
        self.run_async(
            lambda: self.client.replace_all(items),
            on_ok=lambda _: self.reload(f"Imported {len(items)} starter items."),
            on_err=lambda m: QMessageBox.critical(self, "Import failed", m),
        )
