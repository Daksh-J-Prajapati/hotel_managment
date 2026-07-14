"""Domain models for the inventory system.

Items are keyed by name and carry a many-to-many list of category tags
(each ``Tag`` is a top category + optional sub-category). Because the Google
Sheet is a flat grid, the tag list is serialized into a single ``Categories``
cell as ``cat>sub | cat>sub`` and parsed back on read.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import List

# Inventory worksheet columns, in order.
INVENTORY_HEADERS = [
    "Item", "Supplier", "SupplierCode", "Quantity", "Unit", "Minimum",
    "Categories", "Location", "Notes", "LastUpdated",
]

# Transaction (check in/out log) worksheet columns, in order.
TRANSACTION_HEADERS = [
    "Timestamp", "Item", "Action", "Change", "NewQuantity", "User", "Note",
]

_TAG_SEP = " | "     # separates tags in the Categories cell
_SUB_SEP = ">"       # separates category from sub-category


def _to_num(value, default: float = 0.0) -> float:
    if value is None or value == "":
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def fmt_num(n: float) -> str:
    """Render 3.0 as '3' but keep 1.5 as '1.5'."""
    f = float(n)
    return str(int(f)) if f == int(f) else str(f)


@dataclass(frozen=True)
class Tag:
    """A single category assignment: top category + optional sub-category."""

    cat: str
    sub: str = ""

    def __str__(self) -> str:
        return f"{self.cat}{_SUB_SEP}{self.sub}" if self.sub else self.cat


def parse_tags(cell: str) -> List[Tag]:
    """Parse a serialized ``Categories`` cell into Tag objects."""
    tags: List[Tag] = []
    for chunk in (cell or "").split(_TAG_SEP.strip()):
        chunk = chunk.strip()
        if not chunk:
            continue
        if _SUB_SEP in chunk:
            cat, sub = chunk.split(_SUB_SEP, 1)
            tags.append(Tag(cat.strip(), sub.strip()))
        else:
            tags.append(Tag(chunk, ""))
    return tags


def serialize_tags(tags: List[Tag]) -> str:
    """Serialize Tag objects into a single ``Categories`` cell value."""
    return _TAG_SEP.join(str(t) for t in tags)


@dataclass
class InventoryItem:
    """A single stock line in the masterlist (keyed by name)."""

    name: str
    supplier: str = ""
    code: str = ""
    quantity: float = 0.0
    unit: str = ""
    minimum: float = 0.0
    tags: List[Tag] = field(default_factory=list)
    location: str = ""
    notes: str = ""
    last_updated: str = ""

    @property
    def is_low(self) -> bool:
        return self.quantity < self.minimum

    @property
    def categories(self) -> List[str]:
        """Distinct top categories this item belongs to."""
        seen, out = set(), []
        for t in self.tags:
            if t.cat not in seen:
                seen.add(t.cat)
                out.append(t.cat)
        return out

    def matches_filter(self, cat: str, sub: str) -> bool:
        """True if this item has a tag matching the (cat, sub) filter."""
        if not cat:
            return True
        return any(t.cat == cat and (not sub or t.sub == sub) for t in self.tags)

    @classmethod
    def from_record(cls, record: dict) -> "InventoryItem":
        return cls(
            name=str(record.get("Item", "")).strip(),
            supplier=str(record.get("Supplier", "")).strip(),
            code=str(record.get("SupplierCode", "")).strip(),
            quantity=_to_num(record.get("Quantity")),
            unit=str(record.get("Unit", "")).strip(),
            minimum=_to_num(record.get("Minimum")),
            tags=parse_tags(str(record.get("Categories", ""))),
            location=str(record.get("Location", "")).strip(),
            notes=str(record.get("Notes", "")).strip(),
            last_updated=str(record.get("LastUpdated", "")).strip(),
        )

    @classmethod
    def from_dict(cls, d: dict) -> "InventoryItem":
        """Build from the bundled seed_data.json shape."""
        return cls(
            name=d.get("name", ""),
            supplier=d.get("supplier", ""),
            code=d.get("code", ""),
            quantity=_to_num(d.get("quantity")),
            unit=d.get("unit", ""),
            minimum=_to_num(d.get("minimum", 1)),
            tags=[Tag(t.get("cat", ""), t.get("sub", "")) for t in d.get("tags", [])],
            location=d.get("location", ""),
            notes=d.get("notes", ""),
        )

    def to_row(self) -> list:
        return [
            self.name,
            self.supplier,
            self.code,
            fmt_num(self.quantity),
            self.unit,
            fmt_num(self.minimum),
            serialize_tags(self.tags),
            self.location,
            self.notes,
            self.last_updated or now_stamp(),
        ]


@dataclass
class Transaction:
    """A check-in or check-out event appended to the log worksheet."""

    name: str
    action: str  # "IN" or "OUT"
    change: float
    new_quantity: float
    user: str = ""
    note: str = ""
    timestamp: str = field(default_factory=lambda: now_stamp())

    def to_row(self) -> list:
        return [
            self.timestamp, self.name, self.action,
            fmt_num(self.change), fmt_num(self.new_quantity), self.user, self.note,
        ]


def now_stamp() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")
