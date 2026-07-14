"""Low-stock email alerts over Gmail SMTP.

Uses smtplib with STARTTLS and a Gmail *App Password* (not the account
password). The sending account must have 2-Step Verification enabled and an
app password generated at https://myaccount.google.com/apppasswords.
"""

from __future__ import annotations

import smtplib
from email.message import EmailMessage
from typing import List

from .config import AlertConfig
from .models import InventoryItem, fmt_num


class EmailError(RuntimeError):
    """Raised when an alert email cannot be sent."""


def _send(alert: AlertConfig, subject: str, body: str, recipients=None) -> None:
    to = recipients if recipients is not None else alert.recipients
    if not alert.can_send():
        raise EmailError(
            "Email/SMS not configured — set the sender Gmail and a 16-char App "
            "Password in Settings → Gmail alerts."
        )
    if not to:
        raise EmailError("No recipient configured.")
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = alert.sender_email
    msg["To"] = ", ".join(to)
    msg.set_content(body)

    try:
        with smtplib.SMTP(alert.smtp_host, alert.smtp_port, timeout=20) as server:
            server.starttls()
            server.login(alert.sender_email, alert.app_password)
            server.send_message(msg)
    except smtplib.SMTPAuthenticationError as exc:
        raise EmailError(
            "Gmail rejected the login. Check the sender address and that you "
            "are using a 16-character App Password, not your normal password."
        ) from exc
    except (smtplib.SMTPException, OSError) as exc:
        raise EmailError(f"Failed to send email: {exc}") from exc


def send_low_stock_alert(alert: AlertConfig, item: InventoryItem) -> None:
    """Notify recipients that a single item dropped below its minimum."""
    cats = ", ".join(str(t) for t in item.tags) or "—"
    subject = f"[Inventory] Low stock: {item.name}"
    body = (
        "A low-stock threshold has been crossed.\n\n"
        f"  Item:        {item.name}\n"
        f"  On hand:     {fmt_num(item.quantity)} {item.unit}\n"
        f"  Minimum:     {fmt_num(item.minimum)} {item.unit}\n"
        f"  Supplier:    {item.supplier or '—'}\n"
        f"  Categories:  {cats}\n"
        f"  Updated:     {item.last_updated}\n\n"
        "Please restock as soon as possible.\n\n"
        "-- Inventory Management System"
    )
    _send(alert, subject, body)


def send_low_stock_digest(alert: AlertConfig, items: List[InventoryItem]) -> None:
    """Send one summary email covering several low items."""
    if not items:
        return
    subject = f"[Inventory] {len(items)} item(s) below minimum"
    lines = ["The following items are at or below their minimum level:\n"]
    for it in items:
        lines.append(
            f"  - {it.name}: {fmt_num(it.quantity)} on hand, min {fmt_num(it.minimum)}"
        )
    lines.append("\n-- Inventory Management System")
    _send(alert, subject, "\n".join(lines))


def _short_low_stock_text(items: List[InventoryItem]) -> str:
    """A compact one-message summary suitable for a text message."""
    out = [i for i in items if i.quantity <= 0]
    low = [i for i in items if 0 < i.quantity < i.minimum]
    parts = [f"Inventory: {len(out)} out, {len(low)} low."]
    for it in (out + low)[:6]:
        parts.append(f"{it.name} {fmt_num(it.quantity)}/{fmt_num(it.minimum)}")
    extra = (len(out) + len(low)) - 6
    if extra > 0:
        parts.append(f"+{extra} more")
    return " | ".join(parts)


def send_low_stock_sms(alert: AlertConfig, items: List[InventoryItem]) -> None:
    """Text a short low/out-of-stock summary to every filled phone contact."""
    addrs = alert.sms_addresses()
    if not addrs:
        raise EmailError(
            "No text contacts set up — add a phone number and pick its carrier "
            "in Settings → Alert notifications."
        )
    _send(alert, "Low-stock alert", _short_low_stock_text(items), recipients=addrs)


def send_test_email(alert: AlertConfig) -> None:
    """Send a connectivity test message so users can verify Settings."""
    _send(
        alert,
        "[Inventory] Test alert",
        "This is a test message from your Inventory Management System. "
        "If you received it, low-stock alerts are configured correctly.",
    )


def send_test_sms(alert: AlertConfig) -> None:
    """Send a test text to every filled phone contact to verify SMS setup."""
    addrs = alert.sms_addresses()
    if not addrs:
        raise EmailError(
            "No text contacts set up — enter at least one phone number and pick "
            "its carrier in Settings → Alert notifications."
        )
    _send(
        alert,
        "Inventory",
        "Test text from your Inventory Manager. If you got this, SMS alerts work.",
        recipients=addrs,
    )
