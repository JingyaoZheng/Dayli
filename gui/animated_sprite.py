"""QLabel-based animated sprite using QMovie (GIF/APNG).

If the configured sprite path is missing or fails to load, falls back to a
static PNG. If that's also missing, draws a simple emoji placeholder so the
pet window still renders.
"""
from __future__ import annotations

import logging
from pathlib import Path

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QMovie, QPixmap
from PySide6.QtWidgets import QFrame, QLabel

log = logging.getLogger(__name__)


class AnimatedSprite(QLabel):
    def __init__(self, sprite_path: Path, fallback_path: Path, size: QSize = QSize(240, 240), parent=None):
        super().__init__(parent)
        self.setFixedSize(size)
        self.setAlignment(Qt.AlignCenter)
        self.setFrameShape(QFrame.NoFrame)
        # Keep this explicit — the app-level QSS rule for QLabel/QWidget can
        # otherwise cause the stylesheet style engine to draw a faint panel
        # under the translucent window. Any future QSS change must leave the
        # sprite transparent.
        self.setStyleSheet("QLabel { background: transparent; border: none; padding: 0; margin: 0; }")
        self.setAttribute(Qt.WA_TranslucentBackground)

        self._movie: QMovie | None = None
        self._sprite_path = sprite_path
        self._fallback_path = fallback_path

        self._load(sprite_path, fallback_path)

    def _load(self, sprite_path: Path, fallback_path: Path) -> None:
        if sprite_path.exists() and sprite_path.suffix.lower() in (".gif", ".apng"):
            movie = QMovie(str(sprite_path))
            if movie.isValid():
                movie.setCacheMode(QMovie.CacheAll)
                movie.setScaledSize(self.size())
                self.setMovie(movie)
                movie.start()
                self._movie = movie
                return
            log.warning("QMovie invalid for %s; falling back", sprite_path)

        if sprite_path.exists() and sprite_path.suffix.lower() == ".png":
            pix = QPixmap(str(sprite_path))
            if not pix.isNull():
                self.setPixmap(pix.scaled(self.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation))
                return

        if fallback_path.exists():
            pix = QPixmap(str(fallback_path))
            if not pix.isNull():
                self.setPixmap(pix.scaled(self.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation))
                return

        # Last-resort placeholder
        self.setText("🐱")
        self.setStyleSheet("background: transparent; font-size: 120px;")
        log.warning("No sprite assets found; using emoji placeholder")

    def stop(self) -> None:
        if self._movie is not None:
            self._movie.stop()
