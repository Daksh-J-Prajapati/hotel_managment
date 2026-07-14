"""A custom-painted neon donut chart with a summary in the hole.

Segments are clickable: clicking a ring segment emits ``segmentClicked(key)``
so the dashboard can reveal the items behind that slice.
"""

from __future__ import annotations

import math
from typing import List, Tuple

from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QWidget

from . import theme


class DonutChart(QWidget):
    """Ring chart. Segments = list of (key, label, value, color-hex)."""

    segmentClicked = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._segments: List[Tuple[str, str, float, str]] = []
        self._center_big = ""
        self._center_small = ""
        self._center_sub = ""
        self._ranges: List[Tuple[str, float, float]] = []  # (key, lo_deg, hi_deg)
        self._geom = (0.0, 0.0, 0.0, 0.0)  # cx, cy, inner_r, outer_r
        self.setMinimumSize(280, 280)
        self.setCursor(Qt.PointingHandCursor)

    def set_data(self, segments, center_big: str, center_small: str, center_sub: str = ""):
        self._segments = [(k, l, float(v), c) for k, l, v, c in segments if v > 0]
        self._center_big = center_big
        self._center_small = center_small
        self._center_sub = center_sub
        self.update()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)

        side = min(self.width(), self.height())
        thickness = max(24, int(side * 0.13))
        margin = thickness / 2 + 8
        rect = QRectF(
            (self.width() - side) / 2 + margin,
            (self.height() - side) / 2 + margin,
            side - 2 * margin,
            side - 2 * margin,
        )
        radius = rect.width() / 2
        cx, cy = rect.center().x(), rect.center().y()
        self._geom = (cx, cy, radius - thickness / 2, radius + thickness / 2)

        total = sum(v for _, _, v, _ in self._segments) or 1

        track = QPen(QColor(theme.LINE), thickness)
        track.setCapStyle(Qt.FlatCap)
        p.setPen(track)
        p.drawArc(rect, 0, 360 * 16)

        # segments, drawn clockwise from the top (90° math)
        self._ranges = []
        start_deg = 90.0
        for key, _label, value, color in self._segments:
            span_deg = value / total * 360.0
            pen = QPen(QColor(color), thickness)
            pen.setCapStyle(Qt.FlatCap)
            p.setPen(pen)
            p.drawArc(rect, int(start_deg * 16), int(-span_deg * 16))
            self._ranges.append((key, start_deg - span_deg, start_deg))
            start_deg -= span_deg

        # center summary text
        cx, cy = self.width() / 2, self.height() / 2
        if self._center_big:
            p.setPen(QColor(theme.ACCENT))
            f = QFont(theme.GAME_FONT)
            f.setPointSize(max(20, int(side * 0.11)))
            f.setBold(True)
            p.setFont(f)
            p.drawText(QRectF(0, cy - side * 0.16, self.width(), side * 0.18),
                       Qt.AlignHCenter | Qt.AlignVCenter, self._center_big)
        if self._center_small:
            p.setPen(QColor(theme.MUTED))
            f = QFont(theme.UI_FONT.split(",")[0].strip('"'))
            f.setPointSize(max(9, int(side * 0.035)))
            f.setBold(True)
            f.setLetterSpacing(QFont.PercentageSpacing, 130)
            p.setFont(f)
            p.drawText(QRectF(0, cy + side * 0.01, self.width(), side * 0.10),
                       Qt.AlignHCenter | Qt.AlignTop, self._center_small)
        if self._center_sub:
            p.setPen(QColor(theme.TEXT))
            f = QFont(theme.UI_FONT.split(",")[0].strip('"'))
            f.setPointSize(max(8, int(side * 0.03)))
            p.setFont(f)
            p.drawText(QRectF(0, cy + side * 0.11, self.width(), side * 0.10),
                       Qt.AlignHCenter | Qt.AlignTop, self._center_sub)

    def mousePressEvent(self, event):
        cx, cy, inner_r, outer_r = self._geom
        pos = event.position()
        dx, dy = pos.x() - cx, pos.y() - cy
        dist = math.hypot(dx, dy)
        if not (inner_r <= dist <= outer_r):
            return
        ang = math.degrees(math.atan2(-dy, dx)) % 360.0
        for key, lo, hi in self._ranges:
            for a in (ang, ang - 360.0, ang + 360.0):
                if lo <= a <= hi:
                    self.segmentClicked.emit(key)
                    return
