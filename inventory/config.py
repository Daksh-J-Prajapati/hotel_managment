"""Persistent application configuration.

Stored as JSON in ``~/.inventory_manager/config.json`` (survives upgrades,
never committed). The category taxonomy lives here too, seeded with the
locked default so the app is usable on first run and editable in-app.
"""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Dict, List

# The spreadsheet the user asked us to maintain, pre-filled as the default.
DEFAULT_SPREADSHEET_ID = "10AFLwIW-zn4tTe8MlH69rvSf7Qt62mFbChcQzNArvlQ"

CONFIG_DIR = Path.home() / ".inventory_manager"
CONFIG_PATH = CONFIG_DIR / "config.json"
# gspread caches the authorized-user token here after the OAuth browser flow.
TOKEN_PATH = CONFIG_DIR / "authorized_user.json"

# Alert delivery defaults.
DEFAULT_SENDER_EMAIL = "sakkaku1982@gmail.com"          # sends the alerts
DEFAULT_ALERT_RECIPIENT = "daysinnelberton@gmail.com"   # receives the emails
DEFAULT_SMS_NUMBER = "7623039535"  # (762) 303-9535, digits only

# US carrier email-to-SMS gateways: label -> domain (append number@domain).
SMS_GATEWAYS = {
    "": "",
    "Verizon": "vtext.com",
    "AT&T": "txt.att.net",
    "T-Mobile": "tmomail.net",
    "Tello (T-Mobile network)": "tmomail.net",
    "Sprint": "messaging.sprintpcs.com",
    "Google Fi": "msg.fi.google.com",
    "US Cellular": "email.uscc.net",
    "Boost": "sms.myboostmobile.com",
    "Cricket": "sms.cricketwireless.net",
    "Metro": "mymetropcs.com",
}

# Locked category -> sub-categories taxonomy (from the prototype sign-off).
DEFAULT_TAXONOMY: Dict[str, List[str]] = {
    "breakfast": ["beverages", "food", "condiments", "serveware"],
    "front lobby": ["coffee service", "guest supplies", "office"],
    "housekeeping": ["bedding", "bathroom supplies", "cleaning", "trash & liners"],
    "laundry": ["detergents", "stain treatment", "supplies"],
    "room": ["bedding", "bathroom", "amenities", "appliances", "furniture"],
}


@dataclass
class AlertConfig:
    """Gmail SMTP settings for low-stock alerts."""

    enabled: bool = True
    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = 587
    sender_email: str = DEFAULT_SENDER_EMAIL
    app_password: str = ""
    recipients: List[str] = field(default_factory=lambda: [DEFAULT_ALERT_RECIPIENT])
    # SMS via carrier email-to-text gateway (reuses the same Gmail SMTP).
    # Up to 3 contacts, each {"number": str, "gateway": carrier-domain}. Only
    # contacts with BOTH a number and a carrier are texted; at least one is
    # enough.
    sms_enabled: bool = True
    sms_contacts: List[dict] = field(default_factory=lambda: [
        {"number": DEFAULT_SMS_NUMBER, "gateway": ""},
        {"number": "", "gateway": ""},
        {"number": "", "gateway": ""},
    ])

    def can_send(self) -> bool:
        """SMTP is usable (sender + app password present)."""
        return bool(self.sender_email and self.app_password)

    def is_configured(self) -> bool:
        return bool(self.can_send() and self.recipients)

    @staticmethod
    def _digits(number: str) -> str:
        return "".join(c for c in (number or "") if c.isdigit())

    def sms_addresses(self) -> List[str]:
        """number@gateway for every fully-filled contact ([] if SMS off/none)."""
        if not self.sms_enabled:
            return []
        out = []
        for c in self.sms_contacts:
            digits = self._digits(c.get("number", ""))
            gw = c.get("gateway", "")
            if digits and gw:
                out.append(f"{digits}@{gw}")
        return out

    def sms_display(self) -> str:
        """Formatted list of the phone numbers that will be texted."""
        nums = []
        for c in self.sms_contacts:
            d = self._digits(c.get("number", ""))
            if d and c.get("gateway"):
                nums.append(f"({d[0:3]}) {d[3:6]}-{d[6:10]}" if len(d) >= 10 else d)
        return ", ".join(nums)


@dataclass
class AppConfig:
    """Top-level configuration for the whole application."""

    spreadsheet_id: str = DEFAULT_SPREADSHEET_ID
    inventory_worksheet: str = "Inventory"
    transactions_worksheet: str = "Transactions"
    # auth_method: "service_account" (no browser) or "oauth" (browser login).
    auth_method: str = "service_account"
    oauth_client_secret_path: str = ""
    service_account_path: str = ""
    current_user: str = ""
    # Inventory Chatbot (ChatGPT/OpenAI) — optional; falls back to the
    # rule-based assistant when disabled, unconfigured, or on error.
    use_ai: bool = False
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    taxonomy: Dict[str, List[str]] = field(
        default_factory=lambda: {k: list(v) for k, v in DEFAULT_TAXONOMY.items()}
    )
    alert: AlertConfig = field(default_factory=AlertConfig)

    # ---- persistence -----------------------------------------------------
    @classmethod
    def load(cls) -> "AppConfig":
        if not CONFIG_PATH.exists():
            cfg = cls()
            cfg.save()
            return cfg
        try:
            data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return cls()
        alert_data = data.pop("alert", {}) or {}
        cfg = cls(**{k: v for k, v in data.items() if k in cls.__annotations__})
        cfg.alert = AlertConfig(
            **{k: v for k, v in alert_data.items() if k in AlertConfig.__annotations__}
        )
        if not cfg.taxonomy:
            cfg.taxonomy = {k: list(v) for k, v in DEFAULT_TAXONOMY.items()}
        # Always route low/out-of-stock alerts to the motel address.
        if not cfg.alert.recipients:
            cfg.alert.recipients = [DEFAULT_ALERT_RECIPIENT]
        if not cfg.alert.sender_email:
            cfg.alert.sender_email = DEFAULT_SENDER_EMAIL
        return cfg

    def save(self) -> None:
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        CONFIG_PATH.write_text(json.dumps(asdict(self), indent=2), encoding="utf-8")
        try:
            os.chmod(CONFIG_PATH, 0o600)  # holds the app password
        except OSError:
            pass
