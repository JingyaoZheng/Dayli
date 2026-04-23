"""A small 'pill' widget shown above the pet sprite while a long-running
task (morning greeting, manual regenerate) is streaming.

Design: pulsing lavender dot on the left + a short status label that
updates as each tool call fires. Background is a semi-transparent white
pill that matches the speech bubble language, but the indicator never
auto-closes — the caller explicitly invokes ``finish()`` when work is
done. That's the whole point of this widget: the speech bubble fades
after 10 s, which is shorter than the greeting flow and leaves the
user with no visible signal for the remaining ~50 s.
"""
from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, Qt
from PySide6.QtWidgets import (
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QWidget,
)

from . import theme


class BusyIndicator(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("busy-pill")

        self._dot = QLabel("●", self)
        self._dot.setStyleSheet(
            f"color: {theme.ACCENT}; font-size: 14px; background: transparent;"
        )

        self._text = QLabel("", self)
        self._text.setStyleSheet(
            f"color: {theme.INK}; font-size: {theme.SIZE_SMALL}px; "
            f"font-weight: {theme.WEIGHT_MEDIUM}; background: transparent;"
        )
        self._text.setWordWrap(False)
        self._text.setMaximumWidth(220)

        row = QHBoxLayout(self)
        row.setContentsMargins(12, 6, 14, 6)
        row.setSpacing(8)
        row.addWidget(self._dot)
        row.addWidget(self._text)

        # The pill chrome itself. The #busy-pill scope keeps the sprite and
        # bubble inside this parent tree from inheriting the white fill.
        self.setStyleSheet(
            "QWidget#busy-pill {"
            "  background: rgba(255, 255, 255, 235);"
            f"  border: 1px solid {theme.BORDER};"
            f"  border-radius: 14px;"
            "}"
        )

        # Pulse the dot's opacity — slow, ease-in-out, loops forever while busy.
        self._dot_opacity = QGraphicsOpacityEffect(self._dot)
        self._dot_opacity.setOpacity(1.0)
        self._dot.setGraphicsEffect(self._dot_opacity)

        self._pulse = QPropertyAnimation(self._dot_opacity, b"opacity", self)
        self._pulse.setDuration(900)
        self._pulse.setStartValue(0.25)
        self._pulse.setEndValue(1.0)
        self._pulse.setLoopCount(-1)
        self._pulse.setEasingCurve(QEasingCurve.InOutSine)

        self.hide()

    # Public API ------------------------------------------------------------
    def start(self, text: str) -> None:
        self._text.setText(text)
        self.adjustSize()
        self.show()
        self.raise_()
        self._pulse.start()

    def update_text(self, text: str) -> None:
        self._text.setText(text)
        self.adjustSize()

    def finish(self) -> None:
        self._pulse.stop()
        self._dot_opacity.setOpacity(1.0)
        self.hide()
