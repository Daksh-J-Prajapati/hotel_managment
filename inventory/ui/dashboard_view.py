"""Command Center dashboard: donut health chart, priority reorder queue,
recommendations, and the assistant chatbot."""

from __future__ import annotations

from typing import List

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QGroupBox, QHBoxLayout, QLabel, QLineEdit, QPushButton, QScrollArea,
    QTextEdit, QVBoxLayout, QWidget,
)

from ..assistant import (
    analyze, days_of_cover, next_actions_message, order_qty, priority_label,
    recommendations, reorder_queue, respond,
)
from ..models import InventoryItem, fmt_num
from .donut import DonutChart
from .effects import game_heading, glow, pulse_glow
from . import theme

_SEV = {
    "critical": (theme.DANGER, "🔴"),
    "warn": (theme.WARN, "🟡"),
    "info": (theme.ACCENT, "◈"),
    "ok": (theme.OK, "✔"),
}
_PRIO_COLOR = {"CRITICAL": theme.DANGER, "HIGH": theme.WARN, "MEDIUM": theme.ACCENT}


class DashboardView(QWidget):
    def __init__(self, controller):
        super().__init__()
        self.c = controller
        self._items: List[InventoryItem] = []
        self._greeted = False
        self._mode = "priority"  # priority | out | low | healthy
        self._history: List[dict] = []  # ChatGPT conversation turns

        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 14, 16, 14)
        outer.setSpacing(12)
        outer.addWidget(game_heading("Command Center"))

        # ===== Top row: health donut | priority reorder queue =====
        top = QHBoxLayout()
        top.setSpacing(14)

        health_box = QGroupBox("INVENTORY HEALTH")
        hb = QVBoxLayout(health_box)
        self.donut = DonutChart()
        glow(self.donut, theme.ACCENT, radius=26)
        self.donut.segmentClicked.connect(self._on_segment)
        hb.addWidget(self.donut)
        self.legend = QLabel()
        self.legend.setAlignment(Qt.AlignCenter)
        self.legend.setTextFormat(Qt.RichText)
        hb.addWidget(self.legend)
        notify_btn = QPushButton("🔔  Send Low-Stock Report")
        notify_btn.setMinimumHeight(38)
        notify_btn.clicked.connect(self.c.notify_low_stock_report)
        pulse_glow(notify_btn, theme.DANGER, min_radius=6, max_radius=18)
        hb.addWidget(notify_btn)
        hint = QLabel("Tip: click a ring segment to list those items")
        hint.setAlignment(Qt.AlignCenter)
        hint.setStyleSheet(f"color:{theme.MUTED}; font-size:11px;")
        hb.addWidget(hint)
        health_box.setMinimumWidth(320)
        health_box.setMaximumWidth(360)
        top.addWidget(health_box)

        queue_box = QGroupBox("★  PRIORITY REORDER QUEUE")
        qb = QVBoxLayout(queue_box)
        qb.setSpacing(10)

        # Mode toolbar: dynamic title + reset-to-priority button.
        title_row = QHBoxLayout()
        self.queue_title = QLabel()
        self.queue_title.setStyleSheet(
            f"color:{theme.ACCENT}; font-size:12px; font-weight:800; letter-spacing:1.5px;"
        )
        self.priority_btn = QPushButton("★ Priority")
        self.priority_btn.setObjectName("ghost")
        self.priority_btn.clicked.connect(lambda: self._on_segment("priority"))
        title_row.addWidget(self.queue_title)
        title_row.addStretch(1)
        title_row.addWidget(self.priority_btn)
        qb.addLayout(title_row)

        self.hero = QLabel()
        self.hero.setWordWrap(True)
        self.hero.setTextFormat(Qt.RichText)
        pulse_glow(self.hero, theme.DANGER, min_radius=8, max_radius=24)
        qb.addWidget(self.hero)
        q_scroll = QScrollArea()
        q_scroll.setWidgetResizable(True)
        q_scroll.setFrameShape(QScrollArea.NoFrame)
        self.queue_holder = QWidget()
        self.queue_layout = QVBoxLayout(self.queue_holder)
        self.queue_layout.setAlignment(Qt.AlignTop)
        self.queue_layout.setSpacing(6)
        q_scroll.setWidget(self.queue_holder)
        qb.addWidget(q_scroll, 1)
        top.addWidget(queue_box, 1)

        outer.addLayout(top, 5)

        # ===== Bottom row: recommendations | assistant =====
        bottom = QHBoxLayout()
        bottom.setSpacing(14)

        rec_box = QGroupBox("RECOMMENDATIONS")
        rb = QVBoxLayout(rec_box)
        rec_scroll = QScrollArea()
        rec_scroll.setWidgetResizable(True)
        rec_scroll.setFrameShape(QScrollArea.NoFrame)
        self.rec_holder = QWidget()
        self.rec_layout = QVBoxLayout(self.rec_holder)
        self.rec_layout.setAlignment(Qt.AlignTop)
        self.rec_layout.setSpacing(8)
        rec_scroll.setWidget(self.rec_holder)
        rb.addWidget(rec_scroll)
        bottom.addWidget(rec_box, 2)

        bot_box = QGroupBox("◈  AI ASSISTANT")
        bb = QVBoxLayout(bot_box)
        self.chat = QTextEdit()
        self.chat.setReadOnly(True)
        self.chat.setStyleSheet(
            f"QTextEdit {{ background:#0a1122; border:1px solid {theme.LINE_HI}; "
            f"border-radius:10px; padding:10px; font-size:13px; }}"
        )
        bb.addWidget(self.chat, 1)
        row = QHBoxLayout()
        self.input = QLineEdit()
        self.input.setMinimumHeight(42)
        self.input.setPlaceholderText("Ask about your inventory…")
        self.input.returnPressed.connect(self._send)
        send = QPushButton("Send ▸")
        send.setMinimumHeight(42)
        send.clicked.connect(self._send)
        pulse_glow(send, theme.ACCENT, min_radius=6, max_radius=18)
        row.addWidget(self.input, 1)
        row.addWidget(send)
        bb.addLayout(row)
        quick = QHBoxLayout()
        quick.addWidget(QLabel("Quick:"))
        for label, q in (("What to reorder", "what should I reorder"),
                         ("Forecast", "predict what runs out"),
                         ("Out of stock", "what's out of stock"),
                         ("Low stock", "show low stock"),
                         ("Status", "status")):
            chip = QPushButton(label)
            chip.setObjectName("ghost")
            chip.clicked.connect(lambda _=False, text=q: self._ask(text))
            quick.addWidget(chip)
        quick.addStretch(1)
        bb.addLayout(quick)
        bottom.addWidget(bot_box, 3)

        outer.addLayout(bottom, 4)

    # ---- data ----------------------------------------------------------
    def set_items(self, items: List[InventoryItem]):
        self._items = items
        self._refresh_donut()
        self._render_queue()
        self._refresh_recs()
        if not self._greeted and items:
            self._append("assistant", next_actions_message(items))
            self._greeted = True

    def _on_segment(self, key: str):
        """Donut segment (or Priority button) selected -> switch the queue view."""
        self._mode = key
        self._render_queue()

    def _refresh_donut(self):
        a = analyze(self._items)
        self.donut.set_data(
            [("healthy", "Healthy", len(a["healthy"]), theme.OK),
             ("low", "Low", len(a["low"]), theme.WARN),
             ("out", "Out", len(a["out"]), theme.DANGER)],
            center_big=f"{a['pct_healthy']}%",
            center_small="HEALTHY",
            center_sub=f"{len(a['low'])} LOW · {len(a['out'])} OUT",
        )
        self.legend.setText(
            f"<span style='color:{theme.OK}'>●</span> Healthy {len(a['healthy'])} &nbsp;&nbsp;"
            f"<span style='color:{theme.WARN}'>●</span> Low {len(a['low'])} &nbsp;&nbsp;"
            f"<span style='color:{theme.DANGER}'>●</span> Out {len(a['out'])}"
        )

    # Bucket metadata: mode -> (title, color, item filter, chip text/None).
    def _bucket(self, mode):
        a = analyze(self._items)
        if mode == "out":
            return ("OUT OF STOCK", theme.DANGER,
                    sorted(a["out"], key=lambda i: -i.minimum), "CRITICAL")
        if mode == "low":
            return ("LOW STOCK", theme.WARN,
                    sorted(a["low"], key=lambda i: i.quantity), None)
        if mode == "healthy":
            return ("HEALTHY STOCK", theme.OK,
                    sorted(a["healthy"], key=lambda i: i.quantity), "OK")
        return ("PRIORITY", theme.ACCENT, reorder_queue(self._items), None)

    def _render_queue(self):
        title, color, items, chip = self._bucket(self._mode)
        self.queue_title.setText(f"SHOWING: {title} · {len(items)}")
        self.priority_btn.setVisible(self._mode != "priority")

        # clear the list
        while self.queue_layout.count():
            row = self.queue_layout.takeAt(0)
            if row.widget():
                row.widget().deleteLater()

        if self._mode == "priority":
            self._render_priority(items)
            return

        # bucket views: hero acts as a colored header banner
        self.hero.setStyleSheet(
            f"background:rgba(255,255,255,0.03); border:1px solid {color}; "
            f"border-radius:10px; padding:12px; color:{color}; "
            f"font-size:13px; font-weight:700; letter-spacing:1px;"
        )
        verb = {"out": "need immediate reorder", "low": "below minimum",
                "healthy": "at or above minimum"}.get(self._mode, "")
        self.hero.setText(f"{title} — <b>{len(items)}</b> item(s) {verb}. "
                          f"Click <b>★ Priority</b> to return.")
        if not items:
            note = QLabel("Nothing here right now ✔")
            note.setStyleSheet(f"color:{theme.MUTED}; font-size:12px; padding:6px;")
            self.queue_layout.addWidget(note)
            return
        for rank, it in enumerate(items, start=1):
            self.queue_layout.addWidget(
                self._queue_row(rank, it, color, chip, order=(self._mode != "healthy")))

    def _render_priority(self, queue):
        if not queue:
            self.hero.setStyleSheet(
                f"background:rgba(52,211,153,0.10); border:1px solid {theme.OK}; "
                f"border-radius:10px; padding:14px; color:{theme.OK}; font-size:14px;"
            )
            self.hero.setText("✔ &nbsp; All items are at or above their minimum — "
                              "nothing needs reordering.")
            return
        top = queue[0]
        pc = _PRIO_COLOR[priority_label(top)]
        need = order_qty(top)
        unit = top.unit or "units"
        self.hero.setStyleSheet(
            f"background:rgba(248,113,113,0.12); border:2px solid {pc}; "
            f"border-radius:10px; padding:14px;"
        )
        self.hero.setText(
            f"<span style='color:{pc}; font-size:12px; font-weight:800; "
            f"letter-spacing:2px;'>★ TOP PRIORITY · {priority_label(top)}</span><br>"
            f"<span style='font-family:\"{theme.GAME_FONT}\"; font-size:17px; "
            f"color:{theme.TEXT};'>{top.name}</span><br>"
            f"<span style='color:{theme.MUTED}; font-size:12px;'>"
            f"On hand <b style='color:{pc}'>{fmt_num(top.quantity)} {top.unit}</b> · "
            f"minimum {fmt_num(top.minimum)}"
            f"{' · ' + top.supplier if top.supplier else ''}</span><br>"
            f"<span style='color:{theme.ACCENT}; font-size:15px; font-weight:800; "
            f"letter-spacing:1px;'>▸ ORDER {fmt_num(need)} {unit.upper()}</span>"
            f"<span style='color:{theme.MUTED}; font-size:12px;'> &nbsp;→ reaches "
            f"minimum {fmt_num(top.minimum)} (your {fmt_num(top.quantity)} on hand "
            f"already counted)</span>"
            + self._cover_html(top)
        )
        if len(queue) == 1:
            note = QLabel("No other items need attention.")
            note.setStyleSheet(f"color:{theme.MUTED}; font-size:12px; padding:6px;")
            self.queue_layout.addWidget(note)
            return
        for rank, it in enumerate(queue[1:], start=2):
            self.queue_layout.addWidget(
                self._queue_row(rank, it, None, None, order=True))

    def _cover_html(self, it) -> str:
        """A '≈ N days of cover' prediction line, colored by urgency."""
        d = days_of_cover(it)
        if d is None:
            return ""
        col = theme.DANGER if d < 3 else (theme.WARN if d < 7 else theme.OK)
        return (f"<br><span style='color:{col}; font-size:12px; font-weight:700;'>"
                f"⧗ PREDICTED ≈ {d:.0f} day(s) of cover</span>")

    def _cover_inline(self, it) -> str:
        d = days_of_cover(it)
        if d is None:
            return ""
        col = theme.DANGER if d < 3 else (theme.WARN if d < 7 else theme.OK)
        return f" · <span style='color:{col}'>~{d:.0f}d left</span>"

    def _queue_row(self, rank, it, color=None, chip_text=None, order=True) -> QWidget:
        if color is None:  # priority mode: color/chip from item severity
            chip_text = priority_label(it)
            color = _PRIO_COLOR[chip_text]
        unit = it.unit or "units"
        row = QWidget()
        lay = QHBoxLayout(row)
        lay.setContentsMargins(10, 7, 10, 7)
        lay.setSpacing(10)
        row.setStyleSheet(
            f"background:rgba(255,255,255,0.02); border-left:3px solid {color}; "
            f"border-radius:6px;"
        )
        num = QLabel(f"{rank}")
        num.setFixedWidth(22)
        num.setStyleSheet(f"color:{theme.MUTED}; font-weight:700;")
        lay.addWidget(num)

        detail = f"have {fmt_num(it.quantity)} {it.unit} · min {fmt_num(it.minimum)}"
        if order:
            detail += (f" · <b style='color:{theme.ACCENT}'>order "
                       f"{fmt_num(order_qty(it))} {unit}</b> → reach {fmt_num(it.minimum)}")
        detail += self._cover_inline(it)
        info = QLabel(
            f"<b style='color:{theme.TEXT}'>{it.name}</b>"
            f"{'  ·  ' + it.supplier if it.supplier else ''}<br>"
            f"<span style='color:{theme.MUTED}; font-size:12px;'>{detail}</span>"
        )
        info.setTextFormat(Qt.RichText)
        lay.addWidget(info, 1)

        if chip_text:
            chip = QLabel(chip_text)
            chip.setStyleSheet(
                f"background:rgba(255,255,255,0.04); color:{color}; "
                f"border:1px solid {color}; border-radius:8px; padding:2px 9px; "
                f"font-size:10px; font-weight:800; letter-spacing:1px;"
            )
            lay.addWidget(chip)
        return row

    def _refresh_recs(self):
        while self.rec_layout.count():
            item = self.rec_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        for sev, text in recommendations(self._items):
            color, icon = _SEV.get(sev, (theme.ACCENT, "◈"))
            label = QLabel(f"{icon}  {text}")
            label.setWordWrap(True)
            label.setStyleSheet(
                f"color:{theme.TEXT}; background:rgba(255,255,255,0.02); "
                f"border-left:3px solid {color}; border-radius:6px; padding:9px 12px;"
            )
            self.rec_layout.addWidget(label)

    # ---- chat ----------------------------------------------------------
    def _append(self, who: str, html: str):
        if who == "user":
            block = (f"<p style='margin:8px 0;'><b style='color:{theme.ACCENT2}'>You</b>"
                     f"<br><span style='color:{theme.TEXT}'>{html}</span></p>")
        else:
            block = (f"<p style='margin:8px 0;'><b style='color:{theme.ACCENT}'>◈ Assistant</b>"
                     f"<br><span style='color:{theme.TEXT}'>{html}</span></p>")
        self.chat.append(block)
        self.chat.verticalScrollBar().setValue(self.chat.verticalScrollBar().maximum())

    def _ask(self, text: str):
        self._append("user", text)
        self._history.append({"role": "user", "content": text})
        cfg = self.c.config

        # Optional ChatGPT upgrade — only if the user opted in with a key.
        if cfg.use_ai and cfg.openai_api_key:
            self._append("assistant", "<i>⧗ thinking…</i>")
            history = list(self._history)[-20:]
            items = list(self._items)
            key, model = cfg.openai_api_key, cfg.openai_model

            def work():
                from ..ai import chatbot_reply
                return chatbot_reply(key, history, items, model)

            def ok(reply):
                self._history.append({"role": "assistant", "content": reply})
                self._append("assistant", reply.replace("\n", "<br>"))

            def err(msg):
                # Fall back to the built-in assistant on any ChatGPT error.
                self._append("assistant",
                             f"<span style='color:{theme.MUTED}'>(ChatGPT unavailable: "
                             f"{msg})</span><br>" + respond(text, items))

            self.c.run_async(work, on_ok=ok, on_err=err)
            return

        # Default: built-in offline assistant — no API key, no internet needed.
        self._append("assistant", respond(text, self._items))

    def _send(self):
        text = self.input.text().strip()
        if not text:
            return
        self.input.clear()
        self._ask(text)
