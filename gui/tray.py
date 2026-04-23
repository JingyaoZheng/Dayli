"""System tray icon + menu."""
from __future__ import annotations

from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import QSystemTrayIcon

from src.config import Config

from .i18n import t
from .menu import build_app_menu


class Tray(QSystemTrayIcon):
    def __init__(
        self,
        cfg: Config,
        pet_window,
        chat_window,
        on_regenerate,
        parent=None,
    ):
        super().__init__(parent)
        self._lang = cfg.pet_language
        self.setIcon(self._load_icon(cfg.pet_tray_icon))
        self.setToolTip(t(self._lang, "tray_tooltip", pet_name=cfg.pet_name))

        menu = build_app_menu(cfg, pet_window, chat_window, on_regenerate)
        self.setContextMenu(menu)

        self.activated.connect(self._on_activated)
        self.show()

    def _load_icon(self, path) -> QIcon:
        if path.exists():
            pix = QPixmap(str(path))
            if not pix.isNull():
                return QIcon(pix)
        # Fallback: empty 32×32 transparent icon
        empty = QPixmap(32, 32)
        empty.fill()
        return QIcon(empty)

    def _on_activated(self, reason) -> None:
        if reason == QSystemTrayIcon.Trigger:
            # Left-click tray: toggle pet visibility
            self.contextMenu().actions()[0].trigger()
