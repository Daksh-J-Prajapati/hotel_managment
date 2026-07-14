"""Offline local data store — mirrors SheetsClient's interface.

Lets the app run fully populated without any Google login (like the HTML
prototype's localStorage). Seeds from the bundled seed_data.json on first
run and persists changes to ~/.inventory_manager/local_data.json. When the
user connects a real Google Sheet, the app swaps this out for SheetsClient.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import List, Optional, Tuple

from .config import CONFIG_DIR
from .models import InventoryItem, Transaction, now_stamp
from .resources import resource_path

_SEED_PATH = resource_path("seed_data.json")
_LOCAL_PATH = CONFIG_DIR / "local_data.json"


class LocalStore:
    """In-memory inventory persisted to a local JSON file."""

    def __init__(self):
        self._items: List[InventoryItem] = []
        self._txns: List[dict] = []

    @property
    def connected(self) -> bool:
        return True

    # ---- persistence ---------------------------------------------------
    def connect(self) -> None:
        """Load the local file, seeding it from the bundle on first run."""
        if _LOCAL_PATH.exists():
            data = json.loads(_LOCAL_PATH.read_text(encoding="utf-8"))
            self._items = [InventoryItem.from_dict(d) for d in data.get("items", [])]
            self._txns = data.get("transactions", [])
        else:
            seed = json.loads(_SEED_PATH.read_text(encoding="utf-8"))
            self._items = [InventoryItem.from_dict(d) for d in seed]
            self._txns = []
            self._save()

    def _save(self) -> None:
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        payload = {
            "items": [
                {
                    "name": it.name, "supplier": it.supplier, "code": it.code,
                    "quantity": it.quantity, "unit": it.unit, "minimum": it.minimum,
                    "notes": it.notes,
                    "tags": [{"cat": t.cat, "sub": t.sub} for t in it.tags],
                }
                for it in self._items
            ],
            "transactions": self._txns,
        }
        _LOCAL_PATH.write_text(json.dumps(payload, indent=2, ensure_ascii=False),
                               encoding="utf-8")

    # ---- reads ---------------------------------------------------------
    def list_items(self) -> List[InventoryItem]:
        return list(self._items)

    def _find(self, name: str) -> Optional[InventoryItem]:
        t = name.strip().lower()
        return next((it for it in self._items if it.name.lower() == t), None)

    def get_item(self, name: str) -> Optional[InventoryItem]:
        return self._find(name)

    def list_transactions(self, limit: int = 200) -> List[dict]:
        return list(reversed(self._txns))[:limit]

    # ---- writes --------------------------------------------------------
    def add_item(self, item: InventoryItem) -> None:
        if not item.name.strip():
            raise RuntimeError("Item name is required.")
        if self._find(item.name):
            raise RuntimeError(f"An item named '{item.name}' already exists.")
        item.last_updated = now_stamp()
        self._items.append(item)
        self._save()

    def update_item(self, item: InventoryItem, original_name: str = "") -> None:
        existing = self._find(original_name or item.name)
        if not existing:
            raise RuntimeError(f"No item named '{original_name or item.name}'.")
        item.last_updated = now_stamp()
        idx = self._items.index(existing)
        self._items[idx] = item
        self._save()

    def delete_item(self, name: str) -> None:
        existing = self._find(name)
        if not existing:
            raise RuntimeError(f"No item named '{name}'.")
        self._items.remove(existing)
        self._save()

    def adjust_quantity(
        self, name: str, delta: float, user: str = "", note: str = ""
    ) -> Tuple[InventoryItem, Transaction, bool]:
        item = self._find(name)
        if not item:
            raise RuntimeError(f"No item named '{name}'.")
        new_qty = item.quantity + delta
        if new_qty < 0:
            raise RuntimeError(
                f"Cannot check out {abs(delta):g} - only {item.quantity:g} "
                f"{item.unit or 'units'} of '{item.name}' on hand."
            )
        was_low = item.is_low
        item.quantity = new_qty
        item.last_updated = now_stamp()
        txn = Transaction(
            name=item.name, action="IN" if delta >= 0 else "OUT",
            change=abs(delta), new_quantity=new_qty, user=user, note=note,
        )
        self._txns.append(dict(zip(
            ["Timestamp", "Item", "Action", "Change", "NewQuantity", "User", "Note"],
            txn.to_row(),
        )))
        self._save()
        return item, txn, (item.is_low and not was_low)

    def replace_all(self, items: List[InventoryItem]) -> None:
        self._items = list(items)
        self._save()
