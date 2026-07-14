"""Standalone importer: push the bundled starter items into the Google Sheet.

Usage:
    python seed_sheet.py

Reads inventory/seed_data.json (126 tagged items parsed from the original
sheet CSV) and OVERWRITES the configured Inventory worksheet. Uses the same
OAuth config as the app, so run the app once (or set the OAuth client secret
path in ~/.inventory_manager/config.json) before seeding.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from inventory.config import AppConfig
from inventory.models import InventoryItem
from inventory.sheets import SheetsClient, SheetsError

SEED_PATH = Path(__file__).resolve().parent / "inventory" / "seed_data.json"


def main() -> int:
    if not SEED_PATH.exists():
        print(f"Seed file not found: {SEED_PATH}", file=sys.stderr)
        return 1

    config = AppConfig.load()
    cred = (
        config.service_account_path
        if config.auth_method == "service_account"
        else config.oauth_client_secret_path
    )
    if not cred:
        print(
            f"No credential configured for auth_method='{config.auth_method}'. "
            "Set it in the app Settings tab (or in "
            "~/.inventory_manager/config.json) first.",
            file=sys.stderr,
        )
        return 1

    data = json.loads(SEED_PATH.read_text(encoding="utf-8"))
    items = [InventoryItem.from_dict(d) for d in data]

    client = SheetsClient(config)
    try:
        print("Authenticating (a browser may open)…")
        client.connect()
        print(f"Writing {len(items)} items to '{config.inventory_worksheet}'…")
        client.replace_all(items)
    except SheetsError as exc:
        print(f"Failed: {exc}", file=sys.stderr)
        return 1

    print(f"Done. Imported {len(items)} items.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
