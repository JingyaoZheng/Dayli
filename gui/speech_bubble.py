"""Fade-in speech bubble that sits above the pet sprite."""
from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QPoint, QPropertyAnimation, Qt, QTimer, Signal
from PySide6.QtWidgets import QGraphicsOpacityEffect, QLabel, QWidget

from . import theme

_DRAG_SLACK = 5  # px; same threshold as PetWindow so both surfaces feel identical


class SpeechBubble(QWidget):
    clicked = Signal()
    # Drag events forwarded to the parent PetWindow so the bubble surface is
    # draggable too, without stealing the click-to-expand-chat signal.
    drag_began = Signal(QPoint)
    drag_moved = Signal(QPoint)
    drag_ended = Signal(QPoint)

    def __init__(self, parent=None):
        super().__init__(parent)
        # PetWindow's stylesheet is now scoped to ``.PetWindow`` so it no
        # longer cascades a transparent rule onto us. Set our own wrapper
        # transparent so only the inner rounded label paints a bubble chrome.
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setStyleSheet("SpeechBubble { background: transparent; }")

        self._label = QLabel("", self)
        self._label.setWordWrap(True)
        self._label.setAlignment(Qt.AlignCenter)
        self._label.setStyleSheet(
            "QLabel {"
            "  background: rgba(255, 255, 255, 235);"
            f"  color: {theme.INK};"
            f"  border: 1px solid {theme.BORDER};"
            f"  border-radius: {theme.RADIUS_BUBBLE}px;"
            "  padding: 8px 12px;"
            f"  font-size: {theme.SIZE_BODY - 1}px;"
            f"  font-family: {theme.FONT_PRIMARY};"
            "}"
        )
        self._label.setMaximumWidth(260)
        self._label.setMinimumWidth(140)

        self._opacity = QGraphicsOpacityEffect(self)
        self._opacity.setOpacity(0.0)
        self.setGraphicsEffect(self._opacity)

        # Entry animation: a 220 ms OutCubic fade feels snappier than the old
        # 350 ms linear curve — reads as "immediately present" while still
        # avoiding the hard-pop that 0 ms would give. The easing front-loads
        # most of the opacity gain in the first ~100 ms so the bubble reads
        # as "landed" before the curve finishes.
        self._fade = QPropertyAnimation(self._opacity, b"opacity", self)
        self._fade.setDuration(220)
        self._fade.setEasingCurve(QEasingCurve.OutCubic)

        self._autoclose = QTimer(self)
        self._autoclose.setSingleShot(True)
        self._autoclose.timeout.connect(self.hide_bubble)

        self._current_text = ""
        self._press_global: QPoint | None = None
        self._is_dragging = False
        self.hide()

    def sizeHint(self):
        return self._label.sizeHint()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._label.resize(self.size())

    # Drag-aware click handling: a short press releases as ``clicked`` (expand
    # chat with bubble text). Motion past _DRAG_SLACK escalates to a drag and
    # the event stream is forwarded to PetWindow via the drag_* signals.
    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._press_global = event.globalPosition().toPoint()
            self._is_dragging = False
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._press_global is not None and event.buttons() & Qt.LeftButton:
            pos = event.globalPosition().toPoint()
            if not self._is_dragging and (pos - self._press_global).manhattanLength() > _DRAG_SLACK:
                self._is_dragging = True
                self.drag_began.emit(self._press_global)
            if self._is_dragging:
                self.drag_moved.emit(pos)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            pos = event.globalPosition().toPoint() if event else QPoint()
            if self._is_dragging:
                self.drag_ended.emit(pos)
            else:
                self.clicked.emit()
            self._press_global = None
            self._is_dragging = False
        super().mouseReleaseEvent(event)

    @property
    def current_text(self) -> str:
        return self._current_text

    def show_text(self, text: str, autoclose_ms: int = 10000) -> None:
        self._current_text = text
        self._label.setText(text)
        self._label.adjustSize()
        self.resize(self._label.sizeHint())
        self.show()
        self.raise_()

        self._fade.stop()
        self._fade.setStartValue(self._opacity.opacity())
        self._fade.setEndValue(1.0)
        self._fade.start()

        self._autoclose.stop()
        if autoclose_ms > 0:
            self._autoclose.start(autoclose_ms)

    def hide_bubble(self) -> None:
        self._fade.stop()
        self._fade.setStartValue(self._opacity.opacity())
        self._fade.setEndValue(0.0)
        self._fade.finished.connect(self._on_hidden)
        self._fade.start()

    def _on_hidden(self) -> None:
        try:
            self._fade.finished.disconnect(self._on_hidden)
        except (TypeError, RuntimeError):
            pass
        if self._opacity.opacity() == 0.0:
            self.hide()
