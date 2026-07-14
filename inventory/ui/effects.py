"""Visual effects: neon glow halos, pulsing LED indicators, tab fade-ins."""

from __future__ import annotations

from PySide6.QtCore import (
    Property, QEasingCurve, QPropertyAnimation, Qt,
)
from PySide6.QtGui import QColor, QPainter, QRadialGradient
from PySide6.QtWidgets import (
    QGraphicsDropShadowEffect, QGraphicsOpacityEffect, QLabel, QWidget,
)

from . import theme


def heading(text: str, color: str = theme.ACCENT) -> QLabel:
    """A glowing, letter-spaced section header used at the top of each tab."""
    lbl = QLabel(f"◈  {text.upper()}")
    lbl.setStyleSheet(
        f"color:{color}; font-size:16px; font-weight:800; "
        f"letter-spacing:2.5px; padding:2px 0 6px 2px;"
    )
    glow(lbl, color, radius=16)
    return lbl


def game_heading(text: str, color: str = theme.ACCENT) -> QLabel:
    """A big Orbitron arcade-style header with a strong breathing glow.

    Used only on the important tabs (Masterlist, Stock In, Check Out).
    """
    lbl = QLabel(f"▸ {text.upper()}")
    lbl.setStyleSheet(
        f"color:{color}; font-family:'{theme.GAME_FONT}'; font-size:22px; "
        f"font-weight:800; letter-spacing:4px; padding:4px 0 10px 2px;"
    )
    pulse_glow(lbl, color, min_radius=14, max_radius=32, duration=2600)
    return lbl


def glow(widget: QWidget, color: str = theme.ACCENT, radius: int = 22, offset: int = 0):
    """Attach a colored glow halo (blurred drop shadow at zero offset)."""
    eff = QGraphicsDropShadowEffect(widget)
    eff.setBlurRadius(radius)
    eff.setColor(QColor(color))
    eff.setOffset(offset, offset)
    widget.setGraphicsEffect(eff)
    return eff


def pulse_glow(widget: QWidget, color: str = theme.ACCENT,
               min_radius: int = 10, max_radius: int = 26, duration: int = 1900):
    """Attach a glow halo that gently breathes (animated blur radius)."""
    eff = QGraphicsDropShadowEffect(widget)
    eff.setColor(QColor(color))
    eff.setOffset(0, 0)
    eff.setBlurRadius(min_radius)
    widget.setGraphicsEffect(eff)

    anim = QPropertyAnimation(eff, b"blurRadius", widget)
    anim.setDuration(duration)
    anim.setLoopCount(-1)
    anim.setKeyValueAt(0.0, min_radius)
    anim.setKeyValueAt(0.5, max_radius)
    anim.setKeyValueAt(1.0, min_radius)
    anim.setEasingCurve(QEasingCurve.InOutSine)
    anim.start()
    widget._pulse_anim = anim  # keep a reference so it isn't GC'd
    return eff, anim


class LEDIndicator(QWidget):
    """A softly pulsing LED dot with a radial glow."""

    def __init__(self, color: str = theme.OK, size: int = 16, parent=None):
        super().__init__(parent)
        self._color = QColor(color)
        self._intensity = 1.0
        self.setFixedSize(size, size)
        self._anim = QPropertyAnimation(self, b"intensity", self)
        self._anim.setDuration(1600)
        self._anim.setLoopCount(-1)
        self._anim.setKeyValueAt(0.0, 0.35)
        self._anim.setKeyValueAt(0.5, 1.0)
        self._anim.setKeyValueAt(1.0, 0.35)
        self._anim.setEasingCurve(QEasingCurve.InOutSine)
        self._anim.start()

    def set_color(self, color: str):
        self._color = QColor(color)
        self.update()

    def get_intensity(self) -> float:
        return self._intensity

    def set_intensity(self, v: float):
        self._intensity = v
        self.update()

    intensity = Property(float, get_intensity, set_intensity)

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        cx, cy = w / 2, h / 2
        r = min(w, h) / 2

        # outer glow halo
        halo = QRadialGradient(cx, cy, r)
        core = QColor(self._color)
        core.setAlphaF(0.55 * self._intensity)
        edge = QColor(self._color)
        edge.setAlphaF(0.0)
        halo.setColorAt(0.0, core)
        halo.setColorAt(1.0, edge)
        p.setPen(Qt.NoPen)
        p.setBrush(halo)
        p.drawEllipse(0, 0, w, h)

        # bright core dot
        dot = QColor(self._color)
        dot.setAlphaF(0.6 + 0.4 * self._intensity)
        p.setBrush(dot)
        p.drawEllipse(int(cx - r * 0.42), int(cy - r * 0.42), int(r * 0.84), int(r * 0.84))


def fade_in(widget: QWidget, duration: int = 220):
    """Fade a widget from transparent to opaque, then drop the effect.

    Returns the animation (keep a reference so it isn't GC'd mid-run).
    """
    eff = QGraphicsOpacityEffect(widget)
    widget.setGraphicsEffect(eff)
    anim = QPropertyAnimation(eff, b"opacity", widget)
    anim.setDuration(duration)
    anim.setStartValue(0.0)
    anim.setEndValue(1.0)
    anim.setEasingCurve(QEasingCurve.OutCubic)
    # Remove the effect when done so normal rendering isn't taxed afterwards.
    anim.finished.connect(lambda: widget.setGraphicsEffect(None))
    anim.start()
    return anim
