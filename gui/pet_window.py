"""Frameless transparent always-on-top pet window with edge-snap peek.

Holds an AnimatedSprite and a SpeechBubble. The whole visible surface is a
drag handle: the sprite passes its mouse events through to this window, and
the speech bubble explicitly forwards drag moves while keeping single-click
semantics intact. When a drag ends with the sprite centre within a threshold
of a screen edge, the window animates so that only half the sprite sits on
the visible side of that edge — a passive "peek" state the user can drag
back out of.
"""
from __future__ import annotations

from pathlib import Path
from typing import Callable

import random

from PySide6.QtCore import (
    QEasingCurve,
    QPoint,
    QPropertyAnimation,
    QSize,
    Qt,
    QTimer,
    Signal,
)
from PySide6.QtGui import QKeySequence, QPainter, QShortcut
from PySide6.QtWidgets import QApplication, QMenu, QVBoxLayout, QWidget

from ._win_dwm import disable_frameless_decorations
from .animated_sprite import AnimatedSprite
from .busy_indicator import BusyIndicator
from .i18n import t
from .import_conversations import extract_conversations_zip
from .speech_bubble import SpeechBubble
from .state import State

_SNAP_THRESHOLD = 64  # px — sprite centre within this of a screen edge triggers peek
_SNAP_DURATION_MS = 220
_DRAG_SLACK = 5       # px of motion before a press counts as a drag, not a click
_PAT_BOUNCE_PX = 10   # how high the pet hops on a pat
_PAT_BOUNCE_MS = 200  # total up+down bounce duration
_PAT_BUBBLE_MS = 2500  # pat reaction bubble autoclose (shorter than 10 s default)
_IMPORT_BUBBLE_MS = 5000  # drop-import feedback stays up long enough to read


class PetWindow(QWidget):
    speech_requested = Signal(str)
    clicked = Signal()
    bubble_clicked = Signal(str)

    def __init__(
        self,
        sprite_path: Path,
        fallback_path: Path,
        state: State,
        state_path: Path,
        size: int = 140,
        pat_reactions: list[str] | None = None,
        claude_import_dir: Path | None = None,
        openai_import_dir: Path | None = None,
        lang: str = "zh",
        on_drop_regenerate: Callable[[], bool] | None = None,
    ):
        super().__init__()
        self._state = state
        self._state_path = state_path
        # Exposed read-only so menu.py can surface scheduler status without
        # needing another constructor arg or a separate state import path.
        self._sprite_size = size
        # Reactions shown in the speech bubble on single-click "pat". If None,
        # pat still fires the bounce but shows no bubble text.
        self._pat_reactions = list(pat_reactions or [])
        # Drag-and-drop export-zip import targets. Enabled only when both dirs
        # are provided — leaving either None disables the feature (keeps the
        # widget usable in tests / standalone previews).
        self._claude_import_dir = claude_import_dir
        self._openai_import_dir = openai_import_dir
        self._lang = lang
        # Called after a successful extract. Expected to decide (on-the-spot)
        # whether to kick off a regen and schedule the async work itself —
        # returns True if it did, False otherwise. Keeping the decision in the
        # caller (which has cfg + state) lets PetWindow stay config-free.
        self._on_drop_regenerate = on_drop_regenerate

        flags = (
            Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.Tool
            | Qt.WindowDoesNotAcceptFocus
        )
        self.setWindowFlags(flags)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_NoSystemBackground)
        # Without an explicit transparent stylesheet here, Qt's stylesheet
        # style engine paints a pale fill beneath the translucent window on
        # some Windows configurations — the "grid lines" the user was seeing.
        # The selector is scoped to ``.PetWindow`` (leading dot = exact class)
        # so the rule cannot cascade into Qt-parented dialogs like the settings
        # and persona editors, which would otherwise inherit ``transparent`` as
        # their body background and render as dark on Win11 dark mode.
        self.setStyleSheet(".PetWindow { background: transparent; border: none; }")

        self._busy = BusyIndicator(self)
        self._bubble = SpeechBubble(self)
        self._sprite = AnimatedSprite(
            sprite_path, fallback_path, size=QSize(size, size), parent=self
        )
        # Route sprite clicks to this window so the whole body is a drag handle.
        # The bubble forwards its own drag events (see _forward_* below) while
        # keeping single-click semantics for the "expand chat with context" flow.
        self._sprite.setAttribute(Qt.WA_TransparentForMouseEvents)
        self._busy.setAttribute(Qt.WA_TransparentForMouseEvents)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        # Order top-to-bottom: [busy pill] [bubble] [sprite]. The first two
        # are hidden most of the time; when greeting is running the pill
        # lights up, bubble stays hidden until the LLM returns a TL;DR.
        layout.addWidget(self._busy, alignment=Qt.AlignCenter)
        layout.addWidget(self._bubble, alignment=Qt.AlignCenter)
        layout.addWidget(self._sprite, alignment=Qt.AlignCenter)

        # Extra vertical headroom so the pill + bubble never crowd the sprite
        # and so the peek-to-edge math still leaves the sprite visible.
        self.resize(max(220, size + 80), size + 140)
        self._restore_position()

        self.speech_requested.connect(self._bubble.show_text)
        self._bubble.clicked.connect(self._on_bubble_clicked)
        self._bubble.drag_began.connect(self._forward_bubble_press)
        self._bubble.drag_moved.connect(self._forward_bubble_move)
        self._bubble.drag_ended.connect(self._forward_bubble_release)

        self._drag_origin: QPoint | None = None
        self._drag_start_pos: QPoint | None = None
        self._dragged = False
        self._context_menu: QMenu | None = None
        self._snap_anim: QPropertyAnimation | None = None
        self._pat_anim: QPropertyAnimation | None = None

        # Single-click is deferred so it can be cancelled by a double-click
        # arriving within the system's double-click interval. Timer interval
        # matches QApplication.doubleClickInterval() so a legit double-click
        # always suppresses the pat, at the cost of a small delay before the
        # pat reaction plays for a pure single click.
        self._single_click_timer = QTimer(self)
        self._single_click_timer.setSingleShot(True)
        self._single_click_timer.setInterval(QApplication.doubleClickInterval())
        self._single_click_timer.timeout.connect(self._fire_pat)

        quit_shortcut = QShortcut(QKeySequence("Ctrl+Q"), self)
        quit_shortcut.activated.connect(lambda: QApplication.instance().quit())

        if self._claude_import_dir is not None and self._openai_import_dir is not None:
            self.setAcceptDrops(True)

    # --- position persistence -----------------------------------------------
    # --- visuals -----------------------------------------------------------
    def paintEvent(self, event):
        # Explicitly clear our own surface to fully transparent. Without this,
        # the Qt stylesheet style engine can leave a faint cream fill on the
        # PetWindow itself (children draw on top of that) — the "grid line"
        # the user reported. Children have their own paintEvents, so they
        # remain visible.
        painter = QPainter(self)
        painter.setCompositionMode(QPainter.CompositionMode_Source)
        painter.fillRect(self.rect(), Qt.transparent)

    def showEvent(self, event):
        # Kill the Win11 DWM 1px border + corner rounding that otherwise draw
        # around a frameless top-level window.
        try:
            hwnd = int(self.winId())
        except Exception:
            hwnd = 0
        if hwnd:
            disable_frameless_decorations(hwnd)
        super().showEvent(event)

    def _restore_position(self) -> None:
        if self._state.window_x is not None and self._state.window_y is not None:
            self.move(self._state.window_x, self._state.window_y)
        else:
            screen = self.screen().availableGeometry()
            self.move(
                screen.right() - self.width() - 40,
                screen.bottom() - self.height() - 40,
            )

    def _save_position(self) -> None:
        self._state.window_x = self.x()
        self._state.window_y = self.y()
        self._state.save(self._state_path)

    # --- drag / click on the whole window ----------------------------------
    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._cancel_snap()
            self._begin_drag(event.globalPosition().toPoint())
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._drag_origin is not None and event.buttons() & Qt.LeftButton:
            self._continue_drag(event.globalPosition().toPoint())
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            was_drag = self._end_drag()
            if not was_drag:
                # Defer single-click action — if a double-click arrives within
                # the system interval we want to open chat, not pat. The timer
                # fires the pat if no second click interrupts it.
                self._single_click_timer.start()
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.LeftButton:
            # Cancel the pending single-click pat and fire the chat signal.
            self._single_click_timer.stop()
            self.clicked.emit()
        super().mouseDoubleClickEvent(event)

    # --- drag events forwarded from the speech bubble ----------------------
    def _forward_bubble_press(self, global_pos: QPoint) -> None:
        self._cancel_snap()
        self._begin_drag(global_pos)

    def _forward_bubble_move(self, global_pos: QPoint) -> None:
        if self._drag_origin is not None:
            self._continue_drag(global_pos)

    def _forward_bubble_release(self, global_pos: QPoint) -> None:
        # If the press never escalated past the drag slack the bubble handles
        # the click itself (via its ``clicked`` signal). This hook only fires
        # when the user actually dragged — otherwise drag_ended is suppressed.
        self._end_drag()

    # --- drag state helpers (shared between window + bubble) ---------------
    def _begin_drag(self, global_pos: QPoint) -> None:
        self._drag_origin = global_pos - self.frameGeometry().topLeft()
        self._drag_start_pos = global_pos
        self._dragged = False

    def _continue_drag(self, global_pos: QPoint) -> None:
        if self._drag_origin is None:
            return
        if self._drag_start_pos is not None:
            if (global_pos - self._drag_start_pos).manhattanLength() > _DRAG_SLACK:
                self._dragged = True
        self.move(global_pos - self._drag_origin)

    def _end_drag(self) -> bool:
        dragged = self._dragged
        self._drag_origin = None
        self._drag_start_pos = None
        self._dragged = False
        if dragged and not self._maybe_snap_to_edge():
            self._save_position()
        return dragged

    # --- edge snap ----------------------------------------------------------
    def _maybe_snap_to_edge(self) -> bool:
        """Slide to a half-body peek position if the sprite's centre is close
        to a screen edge. Returns True when an animation starts so the caller
        can defer persistence until the animation finishes.
        """
        screen = self.screen().availableGeometry()

        # Sprite centre in window-local and screen coords. Using sprite (not
        # window) geometry keeps "half body" honest regardless of bubble
        # visibility or layout margins.
        sx_local = self._sprite.x() + self._sprite.width() // 2
        sy_local = self._sprite.y() + self._sprite.height() // 2
        scx = self.x() + sx_local
        scy = self.y() + sy_local

        candidates = (
            ("left",   scx - screen.left(),    QPoint(screen.left()   - sx_local, self.y())),
            ("right",  screen.right() - scx,   QPoint(screen.right()  - sx_local, self.y())),
            ("top",    scy - screen.top(),     QPoint(self.x(), screen.top()    - sy_local)),
            ("bottom", screen.bottom() - scy,  QPoint(self.x(), screen.bottom() - sy_local)),
        )
        _, dist, target = min(candidates, key=lambda c: c[1])
        if dist > _SNAP_THRESHOLD:
            return False

        anim = QPropertyAnimation(self, b"pos", self)
        anim.setDuration(_SNAP_DURATION_MS)
        anim.setStartValue(self.pos())
        anim.setEndValue(target)
        anim.setEasingCurve(QEasingCurve.OutCubic)
        anim.finished.connect(self._save_position)
        anim.start()
        self._snap_anim = anim
        return True

    def _cancel_snap(self) -> None:
        if self._snap_anim is not None and self._snap_anim.state() == QPropertyAnimation.Running:
            self._snap_anim.stop()

    # --- pat ----------------------------------------------------------------
    def _fire_pat(self) -> None:
        """Single-click reaction: window hops up and back + random reaction
        bubble. Kept deliberately cheap — no tool calls, no audio; this is a
        purely cosmetic response so the pet feels alive under touch."""
        # Short bubble with a random reaction (if any configured). Calling
        # show_text directly rather than via speech_requested so we can pass
        # a shorter autoclose — the signal connection uses the 10 s default.
        # Skip the bubble while a busy pill is active: during the morning
        # greeting the bubble carries the "正在回顾昨天…" status, and we don't
        # want a pat to overwrite that.
        if self._pat_reactions and not self._busy.isVisible():
            self._bubble.show_text(
                random.choice(self._pat_reactions),
                autoclose_ms=_PAT_BUBBLE_MS,
            )

        # Bounce the window: up by _PAT_BOUNCE_PX, then back. Use key frames on
        # a single QPropertyAnimation so we don't chain two animations. Cancel
        # any in-flight snap so it doesn't fight the bounce.
        self._cancel_snap()
        if self._pat_anim is not None and self._pat_anim.state() == QPropertyAnimation.Running:
            self._pat_anim.stop()

        start = self.pos()
        up = QPoint(start.x(), start.y() - _PAT_BOUNCE_PX)
        anim = QPropertyAnimation(self, b"pos", self)
        anim.setDuration(_PAT_BOUNCE_MS)
        anim.setStartValue(start)
        anim.setKeyValueAt(0.5, up)
        anim.setEndValue(start)
        anim.setEasingCurve(QEasingCurve.OutQuad)
        anim.start()
        self._pat_anim = anim

    # --- misc --------------------------------------------------------------
    def _on_bubble_clicked(self) -> None:
        self.bubble_clicked.emit(self._bubble.current_text)

    # --- drag-and-drop export-zip import -----------------------------------
    def dragEnterEvent(self, event):
        if self._claude_import_dir is None or self._openai_import_dir is None:
            return
        md = event.mimeData()
        if md.hasUrls() and any(
            u.toLocalFile().lower().endswith(".zip") for u in md.urls()
        ):
            event.acceptProposedAction()

    def dragMoveEvent(self, event):
        event.acceptProposedAction()

    def dropEvent(self, event):
        if self._claude_import_dir is None or self._openai_import_dir is None:
            return
        zips = [
            Path(u.toLocalFile())
            for u in event.mimeData().urls()
            if u.toLocalFile().lower().endswith(".zip")
        ]
        if not zips:
            return
        event.acceptProposedAction()
        # Only the first zip — multi-zip drops onto a pet are unusual and
        # showing one bubble per file would stomp over the previous one.
        result = extract_conversations_zip(
            zips[0], self._claude_import_dir, self._openai_import_dir
        )
        if result.ok:
            regen_triggered = bool(self._on_drop_regenerate()) if self._on_drop_regenerate else False
            suffix = "_regen" if regen_triggered else ""
            msg = t(self._lang, f"import_success_{result.kind}{suffix}", count=result.count)
        else:
            msg = t(self._lang, result.error_key or "import_error_read_failed")
        self._bubble.show_text(msg, autoclose_ms=_IMPORT_BUBBLE_MS)

    # --- busy-indicator proxy -----------------------------------------------
    def show_busy(self, text: str) -> None:
        self._busy.start(text)

    def update_busy(self, text: str) -> None:
        self._busy.update_text(text)

    def hide_busy(self) -> None:
        self._busy.finish()

    def toggle_visible(self) -> None:
        if self.isVisible():
            self.hide()
        else:
            self.show()
            self.raise_()

    @property
    def state(self) -> State:
        return self._state

    def set_context_menu(self, menu: QMenu) -> None:
        """Attach an app-wide menu so right-clicking the pet shows Chat / Hide / Quit."""
        self._context_menu = menu

    def contextMenuEvent(self, event):
        if self._context_menu is not None:
            self._context_menu.exec(event.globalPos())
        else:
            super().contextMenuEvent(event)
