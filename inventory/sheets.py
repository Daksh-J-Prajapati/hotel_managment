"""Google Sheets data access layer.

The Google Sheet is the single source of truth: every read and write hits the
sheet directly. Authentication is an interactive OAuth (user login) flow via
gspread, which opens a browser once and then caches an authorized-user token.
Items are keyed by their name (column A).
"""

from __future__ import annotations

from typing import List, Optional, Tuple

import gspread
from google.auth.exceptions import GoogleAuthError

from .config import AppConfig, TOKEN_PATH
from .models import (
    INVENTORY_HEADERS,
    TRANSACTION_HEADERS,
    InventoryItem,
    Transaction,
    now_stamp,
)

_SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive",
]

def _col(header: str) -> str:
    """Spreadsheet column letter for a header (A-Z; inventory has < 26 cols)."""
    return chr(ord("A") + INVENTORY_HEADERS.index(header))


# Column letters derived from INVENTORY_HEADERS (stay correct if columns move).
_QTY_COL = _col("Quantity")
_UPDATED_COL = _col("LastUpdated")
_LAST_COL = _col("LastUpdated")


class SheetsError(RuntimeError):
    """Recoverable Sheets/auth failure carrying a user-friendly message."""


class SheetsClient:
    """Thin wrapper around a single inventory spreadsheet."""

    def __init__(self, config: AppConfig):
        self.config = config
        self._client: Optional[gspread.Client] = None
        self._spreadsheet: Optional[gspread.Spreadsheet] = None

    @property
    def connected(self) -> bool:
        return self._spreadsheet is not None

    # ---- connection ------------------------------------------------------
    def connect(self) -> None:
        """Authenticate and open the sheet.

        Uses a service-account key (no browser) when ``auth_method`` is
        ``service_account``; otherwise the OAuth browser flow.
        """
        try:
            if self.config.auth_method == "service_account":
                if not self.config.service_account_path:
                    raise SheetsError(
                        "No service-account key configured. Set it in Settings "
                        "(create a service account in Google Cloud, download its "
                        "JSON key, and share the sheet with its email)."
                    )
                self._client = gspread.service_account(
                    filename=self.config.service_account_path, scopes=_SCOPES
                )
            else:
                if not self.config.oauth_client_secret_path:
                    raise SheetsError(
                        "No OAuth client secret configured. Set it in Settings "
                        "(download a 'Desktop app' OAuth client from Google Cloud)."
                    )
                self._client = gspread.oauth(
                    credentials_filename=self.config.oauth_client_secret_path,
                    authorized_user_filename=str(TOKEN_PATH),
                    scopes=_SCOPES,
                )
        except SheetsError:
            raise
        except (GoogleAuthError, OSError, ValueError) as exc:
            raise SheetsError(f"Google authentication failed: {exc}") from exc

        try:
            self._spreadsheet = self._client.open_by_key(self.config.spreadsheet_id)
        except gspread.exceptions.APIError as exc:
            raise SheetsError(
                "Could not open the spreadsheet. Confirm the ID is correct and "
                f"that your Google account has access. ({exc})"
            ) from exc
        self._ensure_worksheets()

    def _ensure_worksheets(self) -> None:
        self._ensure_tab(self.config.inventory_worksheet, INVENTORY_HEADERS)
        self._ensure_tab(self.config.transactions_worksheet, TRANSACTION_HEADERS)

    def _ensure_tab(self, title: str, headers: List[str]) -> gspread.Worksheet:
        assert self._spreadsheet is not None
        try:
            ws = self._spreadsheet.worksheet(title)
        except gspread.exceptions.WorksheetNotFound:
            ws = self._spreadsheet.add_worksheet(
                title=title, rows=200, cols=max(len(headers), 10)
            )
            ws.update([headers], "A1")
            return ws
        if not ws.row_values(1):
            ws.update([headers], "A1")
        return ws

    def _inv_ws(self) -> gspread.Worksheet:
        if self._spreadsheet is None:
            raise SheetsError("Not connected. Connect to the sheet first.")
        return self._spreadsheet.worksheet(self.config.inventory_worksheet)

    def _txn_ws(self) -> gspread.Worksheet:
        if self._spreadsheet is None:
            raise SheetsError("Not connected. Connect to the sheet first.")
        return self._spreadsheet.worksheet(self.config.transactions_worksheet)

    # ---- reads -----------------------------------------------------------
    def list_items(self) -> List[InventoryItem]:
        try:
            records = self._inv_ws().get_all_records(expected_headers=INVENTORY_HEADERS)
        except gspread.exceptions.APIError as exc:
            raise SheetsError(f"Failed to read inventory: {exc}") from exc
        items = [InventoryItem.from_record(r) for r in records]
        return [it for it in items if it.name]

    def _find_row(self, name: str) -> Tuple[Optional[int], Optional[InventoryItem]]:
        ws = self._inv_ws()
        try:
            records = ws.get_all_records(expected_headers=INVENTORY_HEADERS)
        except gspread.exceptions.APIError as exc:
            raise SheetsError(f"Failed to read inventory: {exc}") from exc
        target = name.strip().lower()
        for idx, record in enumerate(records):
            item = InventoryItem.from_record(record)
            if item.name.lower() == target:
                return idx + 2, item  # +2: header row + 1-based
        return None, None

    def get_item(self, name: str) -> Optional[InventoryItem]:
        _, item = self._find_row(name)
        return item

    # ---- writes ----------------------------------------------------------
    def add_item(self, item: InventoryItem) -> None:
        if not item.name.strip():
            raise SheetsError("Item name is required.")
        row_idx, _ = self._find_row(item.name)
        if row_idx is not None:
            raise SheetsError(f"An item named '{item.name}' already exists.")
        item.last_updated = now_stamp()
        try:
            self._inv_ws().append_row(item.to_row(), value_input_option="USER_ENTERED")
        except gspread.exceptions.APIError as exc:
            raise SheetsError(f"Failed to add item: {exc}") from exc

    def update_item(self, item: InventoryItem, original_name: str = "") -> None:
        key = original_name or item.name
        row_idx, _ = self._find_row(key)
        if row_idx is None:
            raise SheetsError(f"No item named '{key}'.")
        item.last_updated = now_stamp()
        try:
            self._inv_ws().update(
                [item.to_row()], f"A{row_idx}:{_LAST_COL}{row_idx}",
                value_input_option="USER_ENTERED",
            )
        except gspread.exceptions.APIError as exc:
            raise SheetsError(f"Failed to update item: {exc}") from exc

    def delete_item(self, name: str) -> None:
        row_idx, _ = self._find_row(name)
        if row_idx is None:
            raise SheetsError(f"No item named '{name}'.")
        try:
            self._inv_ws().delete_rows(row_idx)
        except gspread.exceptions.APIError as exc:
            raise SheetsError(f"Failed to delete item: {exc}") from exc

    def adjust_quantity(
        self, name: str, delta: float, user: str = "", note: str = ""
    ) -> Tuple[InventoryItem, Transaction, bool]:
        """Apply a signed quantity change (check in/out) and log it.

        Returns (updated item, logged transaction, crossed_below_min) where
        ``crossed_below_min`` is True only on the transition into low state.
        """
        row_idx, item = self._find_row(name)
        if row_idx is None or item is None:
            raise SheetsError(f"No item named '{name}'.")

        new_qty = item.quantity + delta
        if new_qty < 0:
            raise SheetsError(
                f"Cannot check out {abs(delta):g} - only {item.quantity:g} "
                f"{item.unit or 'units'} of '{item.name}' on hand."
            )

        was_low = item.is_low
        item.quantity = new_qty
        item.last_updated = now_stamp()
        try:
            self._inv_ws().update(
                [[new_qty]], f"{_QTY_COL}{row_idx}", value_input_option="USER_ENTERED"
            )
            self._inv_ws().update(
                [[item.last_updated]], f"{_UPDATED_COL}{row_idx}",
                value_input_option="USER_ENTERED",
            )
        except gspread.exceptions.APIError as exc:
            raise SheetsError(f"Failed to adjust quantity: {exc}") from exc

        txn = Transaction(
            name=item.name,
            action="IN" if delta >= 0 else "OUT",
            change=abs(delta),
            new_quantity=new_qty,
            user=user,
            note=note,
        )
        self._log_transaction(txn)
        crossed = item.is_low and not was_low
        return item, txn, crossed

    def _log_transaction(self, txn: Transaction) -> None:
        try:
            self._txn_ws().append_row(txn.to_row(), value_input_option="USER_ENTERED")
        except gspread.exceptions.APIError as exc:
            raise SheetsError(f"Quantity changed, but logging failed: {exc}") from exc

    def list_transactions(self, limit: int = 200) -> List[dict]:
        """Return recent transaction rows (newest first)."""
        try:
            records = self._txn_ws().get_all_records(expected_headers=TRANSACTION_HEADERS)
        except gspread.exceptions.APIError as exc:
            raise SheetsError(f"Failed to read transactions: {exc}") from exc
        return list(reversed(records))[:limit]

    def replace_all(self, items: List[InventoryItem]) -> None:
        """Overwrite the whole inventory sheet (used by the seed importer)."""
        ws = self._inv_ws()
        try:
            ws.clear()
            rows = [INVENTORY_HEADERS] + [it.to_row() for it in items]
            ws.update(rows, "A1", value_input_option="USER_ENTERED")
        except gspread.exceptions.APIError as exc:
            raise SheetsError(f"Failed to write items: {exc}") from exc
