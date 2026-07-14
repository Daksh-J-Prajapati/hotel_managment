"""Inventory Assistant — rule-based analysis, recommendations, and chat.

No external AI/network: it reasons directly over the current inventory to tell
the operator what to do next (reorder, set minimums, group by supplier, etc.).
Pure logic, no Qt, so it is easy to test and reuse.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Dict, List

from .models import InventoryItem, fmt_num


def analyze(items: List[InventoryItem]) -> dict:
    """Bucket items into healthy / low / out and compute headline stats."""
    out = [i for i in items if i.quantity <= 0]
    low = [i for i in items if 0 < i.quantity < i.minimum]
    healthy = [i for i in items if i.quantity >= i.minimum and i.quantity > 0]
    total = len(items)
    pct_healthy = round(len(healthy) / total * 100) if total else 0
    return {
        "total": total, "out": out, "low": low, "healthy": healthy,
        "pct_healthy": pct_healthy,
    }


def priority_label(item: InventoryItem) -> str:
    """CRITICAL (out), HIGH (badly depleted) or MEDIUM (below minimum)."""
    if item.quantity <= 0:
        return "CRITICAL"
    if item.minimum > 0 and item.quantity <= item.minimum * 0.5:
        return "HIGH"
    return "MEDIUM"


# ---- prediction model ------------------------------------------------------
# The minimum is treated as a safety par covering this many days of use at
# ~140 guests, so daily use ≈ minimum / cover-days. Consumables turn over
# fast; durable stock (linens, fixtures) is cycled far more slowly.
_COVER_DAYS_CONSUMABLE = 7
_COVER_DAYS_DURABLE = 45

_CONSUMABLE_KW = (
    "soap", "shampoo", "conditioner", "moisturizer", "tissue", "toilet paper",
    "coffee", "creamer", "sugar", "salt", "pepper", "stirrer", "cup", "plate",
    "bowl", "napkin", "lid", "filter", "juice", "milk", "water", "apple",
    "banana", "muffin", "waffle", "syrup", "premix", "bread", "condiment",
    "decaf", "clorox", "lysol", "windex", "febreze", "odoban", "bleach",
    "detergent", "softner", "softener", "stain", "peroxide", "alcohol",
    "trash bag", "glove", "liner", "oasis", "floor cleaner", "bathroom cleaner",
    "scrubbing", "spray", "light bulb", "batter", "printer", "cartridge",
    "key card", "do not disturb", "ash tray", "peppermint",
)


def is_consumable(item: InventoryItem) -> bool:
    n = item.name.lower()
    return any(k in n for k in _CONSUMABLE_KW)


def days_of_cover(item: InventoryItem):
    """Estimated days of stock left at ~140-guest usage. None if not meaningful."""
    if item.minimum <= 0:
        return None
    cover = _COVER_DAYS_CONSUMABLE if is_consumable(item) else _COVER_DAYS_DURABLE
    daily = item.minimum / cover
    if daily <= 0:
        return None
    return item.quantity / daily


def forecast(items: List[InventoryItem], horizon_days: int = 7) -> List[InventoryItem]:
    """Items predicted to run below their safety par within the horizon."""
    out = []
    for it in items:
        d = days_of_cover(it)
        if d is not None and d < horizon_days:
            out.append(it)
    return sorted(out, key=lambda i: days_of_cover(i))


def order_qty(item: InventoryItem) -> float:
    """How many units/packs to order to bring an item back to its minimum.

    For out-of-stock items with no minimum set, suggest at least 1.
    """
    need = item.minimum - item.quantity
    if need > 0:
        return need
    return max(item.minimum, 1) if item.quantity <= 0 else 0


def order_text(item: InventoryItem) -> str:
    """Human phrase like 'order 5 boxes' / 'order 3 units'."""
    qty = order_qty(item)
    unit = item.unit or "units"
    return f"order {fmt_num(qty)} {unit}"


def reorder_queue(items: List[InventoryItem]) -> List[InventoryItem]:
    """Exact items that need restocking, ranked most-important first.

    Ordering: out-of-stock before merely-low; then larger stock lines
    (higher minimum = used more heavily); then larger absolute deficit.
    """
    need = [i for i in items if i.quantity <= 0 or i.quantity < i.minimum]

    def score(i: InventoryItem):
        out_rank = 0 if i.quantity <= 0 else 1
        deficit = max(0.0, i.minimum - i.quantity)
        return (out_rank, -i.minimum, -deficit, i.name.lower())

    return sorted(need, key=score)


def _by_supplier(items: List[InventoryItem]) -> Dict[str, List[InventoryItem]]:
    groups: Dict[str, List[InventoryItem]] = defaultdict(list)
    for it in items:
        groups[it.supplier or "No supplier"].append(it)
    return dict(sorted(groups.items(), key=lambda kv: -len(kv[1])))


def recommendations(items: List[InventoryItem]) -> List[tuple]:
    """Return a prioritized list of (severity, text) recommendations.

    severity is one of 'critical', 'warn', 'info', 'ok'.
    """
    a = analyze(items)
    recs: List[tuple] = []

    if a["out"]:
        names = ", ".join(i.name for i in a["out"][:4])
        more = f" +{len(a['out']) - 4} more" if len(a["out"]) > 4 else ""
        recs.append(("critical",
                     f"{len(a['out'])} item(s) OUT OF STOCK — reorder now: {names}{more}"))
    if a["low"]:
        names = ", ".join(i.name for i in a["low"][:4])
        more = f" +{len(a['low']) - 4} more" if len(a["low"]) > 4 else ""
        recs.append(("warn",
                     f"{len(a['low'])} item(s) below minimum — restock soon: {names}{more}"))

    # Group the reorder list by supplier to batch purchase orders.
    to_reorder = a["out"] + a["low"]
    if to_reorder:
        groups = _by_supplier(to_reorder)
        top = list(groups.items())[:3]
        parts = [f"{sup} ({len(v)})" for sup, v in top]
        recs.append(("info", "Batch your orders by supplier: " + " · ".join(parts)))

    fc = forecast(items, horizon_days=7)
    if fc:
        names = ", ".join(i.name for i in fc[:4])
        more = f" +{len(fc) - 4} more" if len(fc) > 4 else ""
        recs.append(("warn",
                     f"Prediction: {len(fc)} item(s) will drop below par within ~7 days "
                     f"at 140-guest usage — {names}{more}"))

    no_min = [i for i in items if i.minimum <= 0]
    if no_min:
        recs.append(("info",
                     f"{len(no_min)} item(s) have no minimum set — add one so low-stock "
                     f"alerts can fire (e.g. {', '.join(i.name for i in no_min[:3])})."))

    no_sup = [i for i in items if not i.supplier and (i.quantity < i.minimum)]
    if no_sup:
        recs.append(("info",
                     f"{len(no_sup)} low item(s) have no supplier recorded — add one to "
                     f"speed up reordering."))

    if not a["out"] and not a["low"]:
        recs.append(("ok", "All items are at or above their minimum. Inventory is healthy ✔"))
    elif a["pct_healthy"] >= 80:
        recs.append(("ok", f"{a['pct_healthy']}% of items are healthy — good overall shape."))

    return recs


def next_actions_message(items: List[InventoryItem]) -> str:
    """The proactive opening message shown in the chat on load/refresh."""
    a = analyze(items)
    lines = [
        f"Scanned <b>{a['total']}</b> items — "
        f"<b style='color:#34d399'>{len(a['healthy'])} healthy</b>, "
        f"<b style='color:#fbbf24'>{len(a['low'])} low</b>, "
        f"<b style='color:#fb7185'>{len(a['out'])} out</b>.",
    ]
    if a["out"] or a["low"]:
        lines.append("Here's what to do next:")
        for sev, text in recommendations(items)[:3]:
            lines.append(f"&nbsp;&nbsp;• {text}")
        lines.append("Ask me things like <i>“what should I reorder?”</i>, "
                     "<i>“what's out of stock?”</i>, or <i>“status of room”</i>.")
    else:
        lines.append("Everything is stocked above minimum. Ask me for a "
                     "<i>status</i> report any time.")
    return "<br>".join(lines)


def respond(query: str, items: List[InventoryItem]) -> str:
    """Answer an operator question about the inventory (returns HTML)."""
    q = query.lower().strip()
    a = analyze(items)

    def listing(group, empty):
        if not group:
            return empty
        rows = sorted(group, key=lambda i: i.quantity)
        return "<br>".join(
            f"&nbsp;&nbsp;• <b>{i.name}</b> — {fmt_num(i.quantity)} {i.unit} "
            f"(min {fmt_num(i.minimum)}){' · ' + i.supplier if i.supplier else ''}"
            for i in rows[:15]
        )

    if not q:
        return "Ask me about reordering, out-of-stock items, or a category status."

    if any(w in q for w in ("hello", "hi", "hey", "help", "what can you")):
        return ("I'm your inventory assistant. I can tell you what to "
                "<b>reorder</b>, what's <b>out of stock</b> or <b>low</b>, batch "
                "orders <b>by supplier</b>, and give a <b>status</b> report. "
                "Try: <i>“what should I reorder?”</i>")

    if any(w in q for w in ("predict", "forecast", "run out", "run low", "when will",
                            "days left", "future", "projection")):
        fc = forecast(items, horizon_days=14)
        if not fc:
            return "Prediction: no items are expected to fall below par in the next 2 weeks ✔"
        rows = "<br>".join(
            f"&nbsp;&nbsp;• <b>{i.name}</b> — ~<b style='color:"
            f"{'#fb7185' if days_of_cover(i) < 3 else '#fbbf24'}'>"
            f"{days_of_cover(i):.0f} day(s)</b> of cover (have {fmt_num(i.quantity)} {i.unit}, "
            f"par {fmt_num(i.minimum)})"
            for i in fc[:15]
        )
        return (f"<b>Forecast (≈140-guest usage) — {len(fc)} item(s) run low within 2 weeks:</b>"
                f"<br>{rows}")

    if any(w in q for w in ("reorder", "restock", "buy", "order", "purchase")):
        to_reorder = a["out"] + a["low"]
        if not to_reorder:
            return "Nothing to reorder — every item is at or above its minimum ✔"
        groups = _by_supplier(to_reorder)
        out = ["<b>Reorder list, grouped by supplier:</b>"]
        for sup, v in groups.items():
            out.append(f"<br><b style='color:#22d3ee'>{sup}</b> ({len(v)}):")
            out.append("<br>".join(
                f"&nbsp;&nbsp;• {i.name} — have {fmt_num(i.quantity)} {i.unit}, "
                f"min {fmt_num(i.minimum)} → <b>{order_text(i)}</b>"
                for i in sorted(v, key=lambda x: x.quantity)))
        return "<br>".join(out)

    if any(w in q for w in ("out of stock", "empty", "zero", "out")):
        return "<b>Out of stock:</b><br>" + listing(a["out"], "Nothing is out of stock ✔")

    if "low" in q or "below" in q or "minimum" in q:
        return "<b>Below minimum:</b><br>" + listing(a["low"], "No items are below minimum ✔")

    if any(w in q for w in ("status", "summary", "health", "overview", "report")):
        return (f"<b>Inventory status:</b><br>"
                f"&nbsp;&nbsp;• Total items: <b>{a['total']}</b><br>"
                f"&nbsp;&nbsp;• Healthy: <b style='color:#34d399'>{len(a['healthy'])}</b><br>"
                f"&nbsp;&nbsp;• Low: <b style='color:#fbbf24'>{len(a['low'])}</b><br>"
                f"&nbsp;&nbsp;• Out: <b style='color:#fb7185'>{len(a['out'])}</b><br>"
                f"&nbsp;&nbsp;• Health score: <b>{a['pct_healthy']}%</b>")

    # Category match?
    cats = {c for i in items for c in i.categories}
    for cat in cats:
        if cat in q:
            in_cat = [i for i in items if cat in i.categories]
            low_cat = [i for i in in_cat if i.quantity < i.minimum]
            body = listing(low_cat, f"All '{cat}' items are healthy ✔")
            return f"<b>'{cat}' — {len(in_cat)} items, {len(low_cat)} need attention:</b><br>{body}"

    # Supplier match?
    for it in items:
        if it.supplier and it.supplier.lower() in q:
            sup_items = [i for i in items if i.supplier == it.supplier]
            low_sup = [i for i in sup_items if i.quantity < i.minimum]
            body = listing(low_sup, f"All items from {it.supplier} are healthy ✔")
            return f"<b>{it.supplier} — {len(low_sup)} of {len(sup_items)} need reorder:</b><br>{body}"

    return ("I didn't catch that. Try <i>“what should I reorder?”</i>, "
            "<i>“show low stock”</i>, <i>“status”</i>, or a category / supplier name.")
