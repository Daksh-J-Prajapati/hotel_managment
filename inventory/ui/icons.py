"""Vector icons drawn with QPainter (no font/emoji dependency)."""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap, QPolygonF


def _pixmap(size: int) -> QPixmap:
    pm = QPixmap(size, size)
    pm.setDevicePixelRatio(1.0)
    pm.fill(Qt.transparent)
    return pm


def edit_icon(color: str, size: int = 40) -> QIcon:
    """A pencil, drawn on the diagonal."""
    pm = _pixmap(size)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    col = QColor(color)
    s = size

    p.translate(s * 0.5, s * 0.5)
    p.rotate(45)  # make the vertical pencil sit diagonally

    w = s * 0.26
    L = s * 0.60
    x = -w / 2
    top = -L / 2
    body_h = L * 0.66

    pen = QPen(col, max(1.5, s * 0.055))
    pen.setJoinStyle(Qt.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    # pencil body (eraser end)
    p.drawRoundedRect(QRectF(x, top, w, body_h), s * 0.03, s * 0.03)
    # ferrule band
    p.drawLine(QPointF(x, top + body_h * 0.70), QPointF(x + w, top + body_h * 0.70))
    # sharpened nib (filled triangle)
    nib_top = top + body_h
    tri = QPolygonF([QPointF(x, nib_top), QPointF(x + w, nib_top), QPointF(0, top + L)])
    p.setBrush(col)
    p.drawPolygon(tri)
    p.end()
    return QIcon(pm)


def trash_icon(color: str, size: int = 40) -> QIcon:
    """A trash can with lid, handle, and ribs."""
    pm = _pixmap(size)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    col = QColor(color)
    s = size

    pen = QPen(col, max(1.5, s * 0.06))
    pen.setJoinStyle(Qt.RoundJoin)
    pen.setCapStyle(Qt.RoundCap)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)

    # lid
    p.drawLine(QPointF(s * 0.22, s * 0.30), QPointF(s * 0.78, s * 0.30))
    # handle
    p.drawLine(QPointF(s * 0.42, s * 0.30), QPointF(s * 0.44, s * 0.21))
    p.drawLine(QPointF(s * 0.44, s * 0.21), QPointF(s * 0.56, s * 0.21))
    p.drawLine(QPointF(s * 0.56, s * 0.21), QPointF(s * 0.58, s * 0.30))
    # can body (slightly tapered)
    p.drawLine(QPointF(s * 0.29, s * 0.35), QPointF(s * 0.33, s * 0.78))
    p.drawLine(QPointF(s * 0.71, s * 0.35), QPointF(s * 0.67, s * 0.78))
    p.drawLine(QPointF(s * 0.33, s * 0.78), QPointF(s * 0.67, s * 0.78))
    # ribs
    p.drawLine(QPointF(s * 0.43, s * 0.41), QPointF(s * 0.44, s * 0.71))
    p.drawLine(QPointF(s * 0.50, s * 0.41), QPointF(s * 0.50, s * 0.71))
    p.drawLine(QPointF(s * 0.57, s * 0.41), QPointF(s * 0.56, s * 0.71))
    p.end()
    return QIcon(pm)
