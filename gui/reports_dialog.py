"""Dialog for viewing / deleting past daily reports.

Each row is a two-line widget: date + surface badges on top, section-6
TL;DR preview below. Selection highlights the whole row via QListWidget's
``::item:selected`` rule (accent-soft background + left rail). View opens
the report in the chat window; Delete archives the Notion page and removes
the local markdown.

Notion "delete" is really archive — recoverable for 30 days.
"""
from __future__ import annotations

import logging

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from src.config import Config

from . import theme
from ._win_dwm import set_light_titlebar
from .i18n import t
from .reports import (
    archive_notion_journal_page,
    delete_local_log,
    list_local_report_dates,
    list_notion_journal_dates,
    read_local_log,
    read_tldr_for_date,
)

log = logging.getLogger(__name__)


class _ReportRowWidget(QWidget):
    """Two-line row: date + badges on top, TL;DR preview muted below.

    Paints nothing on its own — the QListWidget::item cell handles the
    selection / hover background via the app stylesheet. Labels are
    explicitly transparent so the cell colour shows through cleanly.
    """

    def __init__(self, date_iso: str, badges: list[str], tldr: str, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TranslucentBackground)

        date_label = QLabel(date_iso)
        date_label.setStyleSheet(
            f"color: {theme.INK}; font-size: {theme.SIZE_BODY}px;"
            f" font-weight: {theme.WEIGHT_MEDIUM}; background: transparent;"
        )

        badge_text = "  ·  ".join(badges) if badges else ""
        badge_label = QLabel(badge_text)
        badge_label.setStyleSheet(
            f"color: {theme.INK_SUBTLE}; font-size: {theme.SIZE_SMALL}px;"
            f" background: transparent;"
        )

        top_row = QHBoxLayout()
        top_row.setContentsMargins(0, 0, 0, 0)
        top_row.setSpacing(theme.SPACE_S)
        top_row.addWidget(date_label)
        top_row.addStretch(1)
        top_row.addWidget(badge_label)

        if tldr:
            preview_text = tldr if len(tldr) <= 90 else tldr[:87].rstrip() + "…"
        else:
            preview_text = t(
                parent._lang if hasattr(parent, "_lang") else "zh",
                "reports_dialog_no_tldr",
            )
        preview_label = QLabel(preview_text)
        preview_label.setStyleSheet(
            f"color: {theme.INK_MUTED}; font-size: {theme.SIZE_SMALL}px;"
            f" background: transparent;"
        )
        preview_label.setWordWrap(False)  # cap width via ellipsis, not wrap, to keep row height stable

        layout = QVBoxLayout(self)
        layout.setContentsMargins(2, 2, 2, 2)
        layout.setSpacing(4)
        layout.addLayout(top_row)
        layout.addWidget(preview_label)


def _build_empty_state(lang: str) -> QWidget:
    """Centered empty-state block shown when there are no reports at all.

    Distinct from a disabled list item — an actual informational surface
    with a large icon + title + CTA hint. Reads as "there's a real state
    to be here, it's just empty right now" rather than "the list is broken".
    """
    w = QWidget()
    w.setStyleSheet(
        f"background: {theme.SURFACE}; border: 1px dashed {theme.BORDER};"
        f" border-radius: {theme.RADIUS_CARD}px;"
    )
    icon = QLabel("📭")
    icon.setAlignment(Qt.AlignCenter)
    icon.setStyleSheet("font-size: 48px; background: transparent; border: none;")

    title = QLabel(t(lang, "reports_dialog_empty_title"))
    title.setAlignment(Qt.AlignCenter)
    title.setStyleSheet(
        f"color: {theme.INK}; font-size: {theme.SIZE_LEAD}px;"
        f" font-weight: {theme.WEIGHT_MEDIUM};"
        f" background: transparent; border: none;"
    )

    hint = QLabel(t(lang, "reports_dialog_empty_hint"))
    hint.setAlignment(Qt.AlignCenter)
    hint.setWordWrap(True)
    hint.setStyleSheet(
        f"color: {theme.INK_SUBTLE}; font-size: {theme.SIZE_SMALL}px;"
        f" background: transparent; border: none;"
    )

    layout = QVBoxLayout(w)
    layout.setContentsMargins(theme.SPACE_XL, theme.SPACE_XL, theme.SPACE_XL, theme.SPACE_XL)
    layout.addStretch(1)
    layout.addWidget(icon)
    layout.addSpacing(theme.SPACE_M)
    layout.addWidget(title)
    layout.addSpacing(theme.SPACE_S)
    layout.addWidget(hint)
    layout.addStretch(2)
    return w


class ReportsDialog(QDialog):
    """Report list with per-selection View + Delete actions."""

    def __init__(self, cfg: Config, chat_window=None, parent=None):
        super().__init__(parent)
        self._cfg = cfg
        self._lang = cfg.pet_language
        self._chat_window = chat_window
        self.setWindowTitle(t(self._lang, "reports_dialog_title"))
        self.resize(640, 560)

        # Cached on construction — if the user adds entries while the dialog
        # is open, they can close and reopen to refresh.
        self._notion_pages: dict[str, str] = list_notion_journal_dates(cfg)

        subtitle = QLabel(t(self._lang, "reports_dialog_subtitle"))
        subtitle.setObjectName("inline-note")
        subtitle.setWordWrap(True)

        self._list = QListWidget(self)
        self._list.setSpacing(0)
        self._list.itemSelectionChanged.connect(self._update_buttons)
        self._list.itemDoubleClicked.connect(lambda _item: self._on_view())

        self._empty_state = _build_empty_state(self._lang)

        # Stack lets us swap list ↔ empty-state cleanly without hide/show
        # flicker, and keeps the content block a fixed sized region so buttons
        # stay anchored at the bottom.
        self._content = QStackedWidget(self)
        self._content.addWidget(self._list)       # index 0 = populated list
        self._content.addWidget(self._empty_state)  # index 1 = empty-state card

        self._status = QLabel("")
        self._status.setObjectName("status-muted")
        self._status.setWordWrap(True)
        self._status.setMinimumHeight(18)

        # Button ordering — Windows convention (primary right, secondary next
        # to it). Destructive "Delete" sits on the far left, separated by a
        # stretch, so a muscle-memory Cmd+. on Cancel can't hit Delete.
        self._delete_btn = QPushButton(t(self._lang, "reports_dialog_delete"))
        self._delete_btn.setObjectName("danger")
        self._delete_btn.setEnabled(False)
        self._delete_btn.clicked.connect(self._on_delete)

        self._view_btn = QPushButton(t(self._lang, "reports_dialog_view"))
        self._view_btn.setEnabled(False)
        self._view_btn.setDefault(True)  # Enter triggers View on the selected row
        self._view_btn.clicked.connect(self._on_view)

        close_btn = QPushButton(t(self._lang, "reports_dialog_close"))
        close_btn.setObjectName("secondary")
        close_btn.clicked.connect(self.accept)

        form = QWidget(self)
        form_layout = QVBoxLayout(form)
        form_layout.setContentsMargins(theme.SPACE_L, theme.SPACE_L, theme.SPACE_L, theme.SPACE_S)
        form_layout.setSpacing(theme.SPACE_S)
        form_layout.addWidget(subtitle)
        form_layout.addSpacing(theme.SPACE_M)
        form_layout.addWidget(self._content, 1)
        form_layout.addWidget(self._status)

        button_row = QHBoxLayout()
        button_row.setContentsMargins(theme.SPACE_L, 0, theme.SPACE_L, theme.SPACE_L)
        button_row.setSpacing(theme.SPACE_S)
        button_row.addWidget(self._delete_btn)
        button_row.addStretch(1)
        button_row.addWidget(close_btn)
        button_row.addWidget(self._view_btn)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(form, 1)
        layout.addLayout(button_row)

        QShortcut(QKeySequence("Esc"), self, activated=self.reject)

        self._populate_list()

        # Pre-select the most recent row so the common "just view today's
        # report" case is one Enter away.
        if self._list.count() > 0:
            first = self._list.item(0)
            if first is not None and (first.flags() & Qt.ItemIsEnabled):
                self._list.setCurrentRow(0)

    def showEvent(self, event):
        super().showEvent(event)
        try:
            set_light_titlebar(int(self.winId()))
        except Exception:
            pass

    def _populate_list(self) -> None:
        self._list.clear()
        local_dates = set(list_local_report_dates(self._cfg))
        notion_dates = set(self._notion_pages.keys())
        all_dates = sorted(local_dates | notion_dates, reverse=True)

        if not all_dates:
            self._content.setCurrentIndex(1)  # empty state
            return
        self._content.setCurrentIndex(0)  # populated list

        for date_iso in all_dates:
            has_local = date_iso in local_dates
            has_notion = date_iso in notion_dates
            badges: list[str] = []
            if has_local:
                badges.append(t(self._lang, "reports_dialog_badge_local"))
            if has_notion:
                badges.append(t(self._lang, "reports_dialog_badge_notion"))

            tldr = read_tldr_for_date(self._cfg, date_iso) if has_local else ""

            item = QListWidgetItem()
            item.setData(Qt.UserRole, date_iso)
            # Explicit size hint is required when using setItemWidget, else
            # Qt falls back to 0-height rows and the widgets don't show.
            item.setSizeHint(QSize(0, 58))
            self._list.addItem(item)

            row_widget = _ReportRowWidget(date_iso, badges, tldr, parent=self)
            self._list.setItemWidget(item, row_widget)

    def _current_date(self) -> str | None:
        item = self._list.currentItem()
        if item is None or not (item.flags() & Qt.ItemIsEnabled):
            return None
        return item.data(Qt.UserRole)

    def _update_buttons(self) -> None:
        date_iso = self._current_date()
        self._view_btn.setEnabled(
            date_iso is not None
            and (self._cfg.logs_dir / f"{date_iso}.md").exists()
            and self._chat_window is not None
        )
        self._delete_btn.setEnabled(date_iso is not None)

    def _set_status(self, text: str, colour: str) -> None:
        self._status.setText(text)
        self._status.setStyleSheet(f"color:{colour}; font-size:{theme.SIZE_SMALL}px")

    def _on_view(self) -> None:
        date_iso = self._current_date()
        if not date_iso or self._chat_window is None:
            return
        path = self._cfg.logs_dir / f"{date_iso}.md"
        if not path.exists():
            self._set_status(
                t(self._lang, "reports_dialog_view_local_missing", date=date_iso),
                theme.DANGER,
            )
            return
        try:
            markdown = read_local_log(path)
        except OSError as e:
            log.exception("read local log failed")
            self._set_status(str(e), theme.DANGER)
            return
        self._chat_window.show_existing_report(date_iso, markdown)
        self.accept()

    def _on_delete(self) -> None:
        date_iso = self._current_date()
        if not date_iso:
            return
        confirm = QMessageBox.question(
            self,
            t(self._lang, "reports_dialog_title"),
            t(self._lang, "reports_dialog_delete_confirm", date=date_iso),
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if confirm != QMessageBox.Yes:
            return

        results: list[str] = []

        if (self._cfg.logs_dir / f"{date_iso}.md").exists():
            if delete_local_log(self._cfg, date_iso):
                results.append(t(self._lang, "reports_dialog_local_ok"))
            else:
                results.append(t(self._lang, "reports_dialog_local_fail"))

        page_id = self._notion_pages.get(date_iso)
        if page_id:
            if archive_notion_journal_page(self._cfg, page_id):
                self._notion_pages.pop(date_iso, None)
                results.append(t(self._lang, "reports_dialog_notion_ok"))
            else:
                results.append(t(self._lang, "reports_dialog_notion_fail"))

        self._populate_list()
        self._update_buttons()
        self._set_status(
            " · ".join(results) if results else t(self._lang, "reports_dialog_nothing"),
            theme.SUCCESS,
        )
