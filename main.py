"""Inventory Management System — desktop entry point.

Run with:  python main.py
"""

from __future__ import annotations

import sys

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from inventory.config import AppConfig
from inventory.resources import resource_path
from inventory.ui import theme
from inventory.ui.main_window import MainWindow


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Inventory Manager")
    icon_path = resource_path("assets", "icon.png")
    if icon_path.exists():
        app.setWindowIcon(QIcon(str(icon_path)))
    theme.load_fonts()          # register Orbitron (display) + Inter (body)
    app.setStyleSheet(theme.qss())

    config = AppConfig.load()
    window = MainWindow(config)
    window.show()

    # Auto-connect if the active auth method already has a credential.
    has_cred = (
        config.service_account_path
        if config.auth_method == "service_account"
        else config.oauth_client_secret_path
    )
    if has_cred:
        window.connect_sheet()

    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
