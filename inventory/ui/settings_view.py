"""Settings tab: Google Sheet target, OAuth client, and Gmail alert config."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QFileDialog, QFormLayout, QGroupBox, QHBoxLayout,
    QLabel, QLineEdit, QMessageBox, QPushButton, QScrollArea, QSpinBox,
    QVBoxLayout, QWidget,
)

from ..config import AppConfig, SMS_GATEWAYS
from ..emailer import EmailError, send_test_email, send_test_sms
from .effects import heading


class SettingsView(QWidget):
    def __init__(self, controller):
        super().__init__()
        self.c = controller
        cfg = controller.config

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.NoFrame)
        content = QWidget()
        outer.addWidget(scroll)
        scroll.setWidget(content)

        root = QVBoxLayout(content)
        root.setContentsMargins(16, 14, 16, 14)
        root.addWidget(heading("System Configuration"))

        # ---- Google Sheet ----
        sheet_box = QGroupBox("Google Sheet (source of truth)")
        sf = QFormLayout(sheet_box)
        self.sheet_id = QLineEdit(cfg.spreadsheet_id)
        self.inv_tab = QLineEdit(cfg.inventory_worksheet)
        self.txn_tab = QLineEdit(cfg.transactions_worksheet)

        self.auth_method = QComboBox()
        self.auth_method.addItem("Service account (no browser)", "service_account")
        self.auth_method.addItem("OAuth (browser login)", "oauth")
        i = self.auth_method.findData(cfg.auth_method)
        self.auth_method.setCurrentIndex(i if i >= 0 else 0)
        self.auth_method.currentIndexChanged.connect(self._toggle_auth_rows)

        # Service-account key row
        sa_row = QHBoxLayout()
        self.sa = QLineEdit(cfg.service_account_path)
        self.sa.setPlaceholderText("Path to service-account JSON key")
        self._sa_browse = QPushButton("Browse…")
        self._sa_browse.clicked.connect(self._browse_sa)
        sa_row.addWidget(self.sa)
        sa_row.addWidget(self._sa_browse)

        # OAuth client-secret row
        cred_row = QHBoxLayout()
        self.cred = QLineEdit(cfg.oauth_client_secret_path)
        self.cred.setPlaceholderText("Path to OAuth 'Desktop app' client_secret.json")
        self._oauth_browse = QPushButton("Browse…")
        self._oauth_browse.clicked.connect(self._browse_cred)
        cred_row.addWidget(self.cred)
        cred_row.addWidget(self._oauth_browse)

        self.user = QLineEdit(cfg.current_user)
        self.user.setPlaceholderText("Your name (recorded on check in/out)")

        sf.addRow("Spreadsheet ID", self.sheet_id)
        sf.addRow("Inventory tab", self.inv_tab)
        sf.addRow("Transactions tab", self.txn_tab)
        sf.addRow("Auth method", self.auth_method)
        self._sa_label = QLabel("Service-account key")
        sf.addRow(self._sa_label, sa_row)
        self._sa_widget = sa_row
        self._oauth_label = QLabel("OAuth client secret")
        sf.addRow(self._oauth_label, cred_row)
        self._oauth_widget = cred_row
        sf.addRow("Operator name", self.user)
        root.addWidget(sheet_box)
        self._toggle_auth_rows()

        # ---- Alert notifications (email + text, sent via a Gmail sender) ----
        sms_box = QGroupBox("Alert notifications (email + text)")
        sf2 = QFormLayout(sms_box)
        self.sms_enabled = QCheckBox("Send low-stock alerts by email and text")
        self.sms_enabled.setChecked(cfg.alert.sms_enabled)
        self.recipients = QLineEdit(", ".join(cfg.alert.recipients))
        self.recipients.setPlaceholderText("who receives the emails")
        # Up to 3 phone contacts, each with its own carrier.
        self.sms_rows = []
        contacts = (cfg.alert.sms_contacts + [{}, {}, {}])[:3]
        for c in contacts:
            num = QLineEdit(c.get("number", ""))
            num.setPlaceholderText("e.g. 762-303-9535 (optional)")
            carrier = QComboBox()
            for label in SMS_GATEWAYS:
                carrier.addItem(label or "— select carrier —", SMS_GATEWAYS[label])
            j = carrier.findData(c.get("gateway", ""))
            carrier.setCurrentIndex(j if j >= 0 else 0)
            self.sms_rows.append((num, carrier))
        # The Gmail account the alerts are sent FROM.
        self.sender = QLineEdit(cfg.alert.sender_email)
        self.sender.setPlaceholderText("you@gmail.com")
        self.app_pw = QLineEdit(cfg.alert.app_password)
        self.app_pw.setEchoMode(QLineEdit.Password)
        self.app_pw.setPlaceholderText("16-char App Password")
        sf2.addRow(self.sms_enabled)
        sf2.addRow("Email to", self.recipients)
        for idx, (num, carrier) in enumerate(self.sms_rows, start=1):
            row = QHBoxLayout()
            row.addWidget(num, 2)
            row.addWidget(carrier, 1)
            sf2.addRow(f"Phone {idx}", row)
        sf2.addRow("Sending Gmail", self.sender)
        sf2.addRow("App password", self.app_pw)
        sms_hint = QLabel(
            "Alerts are emailed to the address(es) above and texted to each phone "
            "below (free, via the carrier's email-to-SMS gateway). Add up to three "
            "phones — each with its own carrier; fill at least one. Everything is "
            "sent from the 'Sending Gmail' — enter that Gmail and its 16-char App "
            "Password (2-Step Verification on; create one at "
            "myaccount.google.com/apppasswords)."
        )
        sms_hint.setWordWrap(True)
        sms_hint.setStyleSheet("color:#94a3b8;font-size:12px;")
        sf2.addRow(sms_hint)
        root.addWidget(sms_box)

        # ---- Inventory Chatbot (ChatGPT / OpenAI) ----
        ai_box = QGroupBox("AI Assistant")
        af = QFormLayout(ai_box)
        self.ai_enabled = QCheckBox("Optional: upgrade the chat to ChatGPT (needs an OpenAI key)")
        self.ai_enabled.setChecked(cfg.use_ai)
        self.ai_key = QLineEdit(cfg.openai_api_key)
        self.ai_key.setEchoMode(QLineEdit.Password)
        self.ai_key.setPlaceholderText("sk-… (OpenAI API key)")
        self.ai_model = QLineEdit(cfg.openai_model)
        af.addRow(self.ai_enabled)
        af.addRow("OpenAI API key", self.ai_key)
        af.addRow("Model", self.ai_model)
        ai_hint = QLabel(
            "The Dashboard chat works with NO setup — a built-in assistant answers "
            "your inventory questions offline, no API key or internet needed. "
            "Enabling this only adds an optional upgrade to full ChatGPT (general "
            "questions), which requires your own OpenAI API key. Leave it off to "
            "keep the free built-in assistant."
        )
        ai_hint.setWordWrap(True)
        ai_hint.setStyleSheet("color:#94a3b8;font-size:12px;")
        af.addRow(ai_hint)
        root.addWidget(ai_box)

        # ---- buttons ----
        btns = QHBoxLayout()
        test_email = QPushButton("Send test email")
        test_email.clicked.connect(self._test_email)
        test_sms = QPushButton("Send test text")
        test_sms.clicked.connect(self._test_sms)
        save = QPushButton("Save settings")
        save.clicked.connect(self._save)
        connect = QPushButton("Save && Connect to sheet")
        connect.clicked.connect(self._save_and_connect)
        btns.addWidget(test_email)
        btns.addWidget(test_sms)
        btns.addStretch(1)
        btns.addWidget(save)
        btns.addWidget(connect)
        root.addLayout(btns)
        root.addStretch(1)

    def _toggle_auth_rows(self):
        is_sa = self.auth_method.currentData() == "service_account"
        for w in (self._sa_label, self.sa, self._sa_browse):
            w.setVisible(is_sa)
        for w in (self._oauth_label, self.cred, self._oauth_browse):
            w.setVisible(not is_sa)

    def _browse_cred(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Select OAuth client_secret.json", "", "JSON files (*.json)"
        )
        if path:
            self.cred.setText(path)

    def _browse_sa(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Select service-account JSON key", "", "JSON files (*.json)"
        )
        if path:
            self.sa.setText(path)

    def _collect(self) -> AppConfig:
        cfg = self.c.config
        cfg.spreadsheet_id = self.sheet_id.text().strip()
        cfg.inventory_worksheet = self.inv_tab.text().strip() or "Inventory"
        cfg.transactions_worksheet = self.txn_tab.text().strip() or "Transactions"
        cfg.auth_method = self.auth_method.currentData()
        cfg.oauth_client_secret_path = self.cred.text().strip()
        cfg.service_account_path = self.sa.text().strip()
        cfg.current_user = self.user.text().strip()
        cfg.alert.smtp_host = "smtp.gmail.com"
        cfg.alert.smtp_port = 587
        cfg.alert.sender_email = self.sender.text().strip()
        cfg.alert.app_password = self.app_pw.text()
        cfg.alert.recipients = [
            r.strip() for r in self.recipients.text().split(",") if r.strip()
        ]
        cfg.alert.enabled = self.sms_enabled.isChecked()
        cfg.alert.sms_enabled = self.sms_enabled.isChecked()
        cfg.alert.sms_contacts = [
            {"number": num.text().strip(), "gateway": carrier.currentData()}
            for num, carrier in self.sms_rows
        ]
        cfg.use_ai = self.ai_enabled.isChecked()
        cfg.openai_api_key = self.ai_key.text().strip()
        cfg.openai_model = self.ai_model.text().strip() or "gpt-4o-mini"
        return cfg

    def _save(self):
        self._collect().save()
        QMessageBox.information(self, "Saved", "Settings saved.")

    def _save_and_connect(self):
        self._collect().save()
        self.c.connect_sheet()

    def _test_email(self):
        cfg = self._collect()
        if not cfg.alert.recipients:
            QMessageBox.warning(self, "No recipient",
                                "Enter an 'Email to' address first.")
            return
        try:
            send_test_email(cfg.alert)
        except EmailError as exc:
            QMessageBox.critical(self, "Email failed", str(exc))
            return
        QMessageBox.information(
            self, "Sent", f"Test email sent to: {', '.join(cfg.alert.recipients)}"
        )

    def _test_sms(self):
        cfg = self._collect()
        if not cfg.alert.sms_addresses():
            QMessageBox.warning(
                self, "No text contacts",
                "Fill in at least one phone number AND pick its carrier under "
                "'Alert notifications' first (and set the sending Gmail + App "
                "Password there too)."
            )
            return
        try:
            send_test_sms(cfg.alert)
        except EmailError as exc:
            QMessageBox.critical(self, "Text failed", str(exc))
            return
        QMessageBox.information(
            self, "Sent",
            f"Test text sent to {cfg.alert.sms_display()}. "
            f"Check the phone(s) — carrier gateways can take a minute."
        )
