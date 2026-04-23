"""Report-style form page.

Exposes ``ReportStylePage(QWidget)`` — a form fragment for editing the
user's style addendum injected into the daily-report prompt. Intended for
embedding as a tab inside the unified SettingsDialog.

The full greeting prompt is intentionally **not** editable here: it carries
tool-use wiring and the strict <BUBBLE>/<MARKDOWN> output contract. This
page edits ``prompts/report_style.<lang>.md`` (or language-agnostic
``report_style.md``), whose content is injected via ``{user_style_guide}``.
"""
from __future__ import annotations

import logging
import os
from pathlib import Path

from PySide6.QtCore import QTime
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QTimeEdit,
    QVBoxLayout,
    QWidget,
)

from src.config import Config

from . import theme
from .i18n import t
from .persona_editor import _set_frozen, _write_env_value

log = logging.getLogger(__name__)


_EXAMPLE_ZH = """# 示例：我想让日报更简短 + 强调数字

- 每节≤3 条，挑最重要的
- 代码章节优先列"昨天合并了几个 PR"
- 今日计划只要前 3 条
- 一句话总结用数字开头（如"合并 2 PR / 读 1 篇论文"）
"""

_EXAMPLE_EN = """# Example: terser report, number-first summary

- ≤3 bullets per section, keep only what matters
- Code section lead with "merged N PRs"
- Today plan: only the top 3
- TL;DR must start with a number (e.g. "2 PRs merged / 1 paper")
"""


def _to_qtime(raw: str) -> QTime:
    """Mirror of gui.summary_flow._parse_greeting_time: tolerate garbage and
    fall back to 08:00 so a bad .env value doesn't block the dialog opening."""
    try:
        h_str, m_str = raw.strip().split(":", 1)
        h, m = int(h_str), int(m_str)
        if 0 <= h <= 23 and 0 <= m <= 59:
            return QTime(h, m)
    except (ValueError, AttributeError):
        pass
    return QTime(8, 0)


def _style_path(cfg: Config) -> Path:
    """Prefer language-scoped file; fall back to language-agnostic one."""
    base = cfg.project_root / "prompts"
    lang_specific = base / f"report_style.{cfg.pet_language}.md"
    if lang_specific.exists():
        return lang_specific
    generic = base / "report_style.md"
    if generic.exists():
        return generic
    return lang_specific


def _example_text(cfg: Config) -> str:
    return _EXAMPLE_EN if cfg.pet_language == "en" else _EXAMPLE_ZH


class ReportStylePage(QWidget):
    """Tab-page widget: edit the style addendum file + the daily-run time.
    ``save()`` returns True on success (even when the file content hasn't
    changed — write is idempotent)."""

    def __init__(self, cfg: Config, parent=None):
        super().__init__(parent)
        self._cfg = cfg
        self._lang = cfg.pet_language
        self._path = _style_path(cfg)

        # Schedule row at the top. QTimeEdit guarantees a valid HH:mm, so no
        # manual parse/validate is needed on save.
        time_label = QLabel(t(self._lang, "schedule_time_label"))
        time_label.setObjectName("field-label")
        self._time_edit = QTimeEdit(self)
        self._time_edit.setDisplayFormat("HH:mm")
        self._time_edit.setTime(_to_qtime(cfg.pet_greeting_time))
        self._time_edit.setMinimumHeight(36)
        self._time_edit.setFixedWidth(110)

        schedule_hint = QLabel(t(self._lang, "schedule_time_hint"))
        schedule_hint.setObjectName("hint")
        schedule_hint.setWordWrap(True)

        subtitle = QLabel(t(self._lang, "report_prompt_subtitle"))
        subtitle.setObjectName("inline-note")
        subtitle.setWordWrap(True)

        hint = QLabel(t(self._lang, "report_prompt_hint", path=str(self._path.name)))
        hint.setObjectName("hint")
        hint.setWordWrap(True)

        self._editor = QPlainTextEdit(self)
        self._editor.setTabChangesFocus(False)
        mono = QFont()
        mono.setFamilies(["Cascadia Mono", "JetBrains Mono", "Consolas", "Microsoft YaHei UI"])
        mono.setPointSize(11)
        self._editor.setFont(mono)
        self._editor.setPlainText(self._load_initial())
        self._editor.setPlaceholderText(t(self._lang, "report_prompt_placeholder"))

        example_btn = QPushButton(t(self._lang, "report_prompt_example"))
        example_btn.setObjectName("secondary")
        example_btn.clicked.connect(self._on_load_example)

        clear_btn = QPushButton(t(self._lang, "report_prompt_clear"))
        clear_btn.setObjectName("secondary")
        clear_btn.clicked.connect(self._on_clear)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(theme.SPACE_L, theme.SPACE_L, theme.SPACE_L, theme.SPACE_L)
        layout.setSpacing(theme.SPACE_S)

        time_row = QHBoxLayout()
        time_row.addWidget(time_label)
        time_row.addWidget(self._time_edit)
        time_row.addStretch(1)
        layout.addLayout(time_row)
        layout.addWidget(schedule_hint)
        layout.addSpacing(theme.SPACE_M)

        layout.addWidget(subtitle)
        layout.addSpacing(theme.SPACE_M)
        layout.addWidget(hint)
        layout.addSpacing(theme.SPACE_XS)
        layout.addWidget(self._editor, 1)

        helper_row = QHBoxLayout()
        helper_row.addWidget(example_btn)
        helper_row.addWidget(clear_btn)
        helper_row.addStretch(1)
        layout.addLayout(helper_row)

    def _load_initial(self) -> str:
        if self._path.exists():
            try:
                return self._path.read_text(encoding="utf-8")
            except OSError as e:
                log.exception("report_style read failed")
                QMessageBox.warning(self, t(self._lang, "report_prompt_title"), str(e))
        return ""

    def _on_load_example(self) -> None:
        self._editor.setPlainText(_example_text(self._cfg))

    def _on_clear(self) -> None:
        confirm = QMessageBox.question(
            self,
            t(self._lang, "report_prompt_clear"),
            t(self._lang, "report_prompt_clear_confirm"),
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if confirm == QMessageBox.Yes:
            self._editor.clear()

    def save(self) -> bool:
        # 1. Schedule time → .env + live cfg mutation so the running scheduler
        #    picks up the new target on its next 60 s poll without a restart.
        new_time = self._time_edit.time().toString("HH:mm")
        if new_time != self._cfg.pet_greeting_time:
            env_path = self._cfg.project_root / ".env"
            try:
                _write_env_value(env_path, "PET_GREETING_TIME", new_time)
            except OSError as e:
                log.exception("failed to write PET_GREETING_TIME to .env")
                QMessageBox.warning(self, t(self._lang, "report_prompt_title"), str(e))
                return False
            os.environ["PET_GREETING_TIME"] = new_time
            _set_frozen(self._cfg, "pet_greeting_time", new_time)
            log.info("pet_greeting_time updated to %s", new_time)

        # 2. Style addendum file.
        text = self._editor.toPlainText()
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            self._path.write_text(text, encoding="utf-8")
        except OSError as e:
            log.exception("report_style write failed")
            QMessageBox.warning(self, t(self._lang, "report_prompt_title"), str(e))
            return False
        log.info("report_style updated at %s (%d chars)", self._path, len(text))
        return True
