"""Shared menu builder used by both the system tray and the pet window's right-click.

Building the menu in one place keeps the tray and pet-window menus in sync — same
language, same actions, same i18n keys.
"""
from __future__ import annotations

import asyncio

from PySide6.QtGui import QAction
from PySide6.QtWidgets import QApplication, QMenu

from src.config import Config

from PySide6.QtWidgets import QMessageBox

from .i18n import t
from .reports import (
    NOTION_API_ERROR,
    NOTION_EMPTY,
    NOTION_OPENED,
    NOTION_UNCONFIGURED,
    open_notion_latest,
)
from .reports_dialog import ReportsDialog
from .settings_dialog import SettingsDialog
from .summary_flow import greeting_status_label


def build_app_menu(
    cfg: Config,
    pet_window,
    chat_window,
    on_regenerate,
    parent=None,
) -> QMenu:
    """Create a fresh QMenu with all app actions. Caller owns the lifetime."""
    lang = cfg.pet_language
    menu = QMenu(parent)

    # Status header — disabled QAction showing scheduler state (already-
    # generated / scheduled-for-today / waiting-for-next-tick). The menu is
    # built once at startup, so the label is re-computed on every ``aboutToShow``
    # signal — otherwise the status would freeze at the time the menu was
    # created and drift badly over a day. Disabled state → styled muted via
    # ``QMenu::item:disabled``.
    status_action = QAction(greeting_status_label(pet_window.state, cfg, lang), menu)
    status_action.setEnabled(False)
    menu.addAction(status_action)
    menu.addSeparator()

    menu.aboutToShow.connect(
        lambda: status_action.setText(greeting_status_label(pet_window.state, cfg, lang))
    )

    act_toggle = QAction(t(lang, "tray_toggle_pet"), menu)
    act_toggle.triggered.connect(pet_window.toggle_visible)
    menu.addAction(act_toggle)

    act_chat = QAction(t(lang, "tray_open_chat"), menu)
    act_chat.triggered.connect(lambda: chat_window.open_with_context(None))
    menu.addAction(act_chat)

    menu.addSeparator()

    act_view_local = QAction(t(lang, "tray_view_latest"), menu)
    act_view_local.triggered.connect(lambda: _open_reports_dialog(cfg, chat_window, pet_window))
    menu.addAction(act_view_local)

    act_view_notion = QAction(t(lang, "tray_open_in_notion"), menu)
    act_view_notion.triggered.connect(lambda: _open_in_notion(cfg, pet_window))
    menu.addAction(act_view_notion)

    act_regen = QAction(t(lang, "tray_regenerate"), menu)
    act_regen.triggered.connect(lambda: asyncio.create_task(on_regenerate()))
    menu.addAction(act_regen)

    menu.addSeparator()

    act_settings = QAction(t(lang, "tray_unified_settings"), menu)
    act_settings.triggered.connect(lambda: _open_dialog(SettingsDialog, cfg, pet_window))
    menu.addAction(act_settings)

    menu.addSeparator()

    act_quit = QAction(t(lang, "tray_quit"), menu)
    act_quit.triggered.connect(QApplication.instance().quit)
    menu.addAction(act_quit)

    return menu


def _open_dialog(dlg_cls, cfg: Config, parent_hint) -> None:
    # Parent to the active window rather than the pet (a frameless Tool that
    # swallows focus), so the dialog doesn't appear behind everything else.
    parent = QApplication.activeWindow() or parent_hint
    dlg = dlg_cls(cfg, parent=parent)
    dlg.exec()


def _open_reports_dialog(cfg: Config, chat_window, pet_window) -> None:
    """Open the unified reports dialog. Reports live in both local markdown
    and Notion; this dialog lets the user pick one to view (opened in chat)
    or delete (removed from both surfaces). Replaces the old "view latest"
    one-click since delete belongs next to view."""
    parent = QApplication.activeWindow() or pet_window
    dlg = ReportsDialog(cfg, chat_window=chat_window, parent=parent)
    dlg.exec()


def _open_in_notion(cfg: Config, parent_hint) -> None:
    lang = cfg.pet_language
    reason = open_notion_latest(cfg)
    if reason == NOTION_OPENED:
        return
    parent = QApplication.activeWindow() or parent_hint
    msg_key = {
        NOTION_EMPTY: "report_notion_empty",
        NOTION_API_ERROR: "report_notion_api_error",
        NOTION_UNCONFIGURED: "report_notion_unconfigured",
    }[reason]
    QMessageBox.information(parent, t(lang, "tray_open_in_notion"), t(lang, msg_key))
