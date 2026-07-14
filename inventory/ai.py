"""ChatGPT chat panel (official OpenAI SDK).

A full, general-purpose ChatGPT with multi-turn conversation. The hotel's live
inventory is provided as reference context so it can also answer questions about
the stock, but it is NOT restricted to that — it answers anything the user asks.
"""

from __future__ import annotations

from typing import List

from . import assistant
from .models import InventoryItem, fmt_num

DEFAULT_MODEL = "gpt-4o-mini"

_SYSTEM = (
    "You are ChatGPT, a large language model. Be helpful, clear, and honest, and "
    "answer any question the user asks on any topic — you are a general-purpose "
    "assistant.\n\n"
    "You happen to be embedded in a hotel/motel inventory app, so the current "
    "inventory is provided below for reference. Use it when the user's question "
    "relates to their stock; otherwise just answer normally. You are not limited "
    "to inventory topics.\n\n"
    "CURRENT INVENTORY (name | location | on_hand unit | minimum | order_needed | "
    "~days_cover | categories | supplier):\n{digest}"
)


class AIError(RuntimeError):
    """Recoverable chatbot/config failure carrying a friendly message."""


def _digest(items: List[InventoryItem]) -> str:
    a = assistant.analyze(items)
    lines = [
        f"Summary: {a['total']} items - {len(a['healthy'])} healthy, "
        f"{len(a['low'])} low, {len(a['out'])} out of stock "
        f"({a['pct_healthy']}% healthy).",
        "",
    ]
    for it in items:
        cats = "; ".join(str(t) for t in it.tags) or "-"
        d = assistant.days_of_cover(it)
        dc = f"{d:.0f}d" if d is not None else "n/a"
        lines.append(
            f"- {it.name} | {it.location or '-'} | {fmt_num(it.quantity)} {it.unit} | "
            f"{fmt_num(it.minimum)} | {fmt_num(assistant.order_qty(it))} | {dc} | "
            f"{cats} | {it.supplier or '-'}"
        )
    return "\n".join(lines)


def chatbot_reply(api_key: str, history: List[dict], items: List[InventoryItem],
                  model: str = DEFAULT_MODEL) -> str:
    """Continue a ChatGPT conversation. ``history`` is a list of
    ``{"role": "user"|"assistant", "content": str}`` turns. Returns the reply.
    """
    if not api_key:
        raise AIError("No OpenAI API key set (Settings -> ChatGPT).")
    try:
        import openai
    except ImportError as exc:
        raise AIError("The 'openai' package isn't installed. "
                      "Run: pip install openai") from exc

    client = openai.OpenAI(api_key=api_key)
    system = _SYSTEM.format(digest=_digest(items))
    try:
        resp = client.chat.completions.create(
            model=model or DEFAULT_MODEL,
            temperature=0.4,
            max_tokens=900,
            messages=[{"role": "system", "content": system}, *history],
        )
    except openai.AuthenticationError as exc:
        raise AIError("OpenAI rejected the API key - check it in Settings.") from exc
    except openai.RateLimitError as exc:
        raise AIError("OpenAI rate limit or quota hit - try again shortly.") from exc
    except openai.APIConnectionError as exc:
        raise AIError("Network error reaching OpenAI. Check your connection.") from exc
    except openai.OpenAIError as exc:
        raise AIError(f"OpenAI error: {exc}") from exc

    text = (resp.choices[0].message.content or "").strip()
    return text or "(no response)"
