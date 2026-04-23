"""Unified Settings dialog.

Consolidates what used to be three separate dialogs (persona editor, report-
style editor, API settings) into one ``SettingsDialog`` with a QTabWidget.
Each tab is a ``*Page`` QWidget defined in its own module; this file owns the
API page + the composition + the single Save button that persists all three.
"""
from __future__ import annotations

import json
import logging
import os
import urllib.error
import urllib.request
from pathlib import Path

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from src.config import Config

from . import theme
from ._win_dwm import set_light_titlebar
from .i18n import t
from .persona_editor import PersonaPage
from .report_prompt_editor import ReportStylePage

log = logging.getLogger(__name__)

DEFAULT_BASE_URL = "https://api.anthropic.com"


def _normalize_base_url(raw: str) -> str:
    """Match what the Claude Code CLI actually does: it appends ``/v1/...`` to
    ``ANTHROPIC_BASE_URL`` unconditionally. If the user types the URL with a
    trailing ``/v1`` (common mistake on OpenAI-compatible proxies), the CLI
    ends up hitting ``/v1/v1/...`` and every request fails. Strip it here so
    the dialog input matches CLI intent.
    """
    v = raw.strip().rstrip("/")
    if v.endswith("/v1"):
        v = v[:-3].rstrip("/")
    return v


class _TestWorker(QThread):
    finished_ok = Signal(str)
    finished_err = Signal(str)

    def __init__(self, base_url: str, api_key: str, model: str, parent=None):
        super().__init__(parent)
        self._base_url = _normalize_base_url(base_url) or DEFAULT_BASE_URL
        self._api_key = api_key
        self._model = model

    def _messages_url(self) -> str:
        return f"{self._base_url}/v1/messages"

    def run(self) -> None:
        url = self._messages_url()
        body = json.dumps(
            {
                "model": self._model,
                "max_tokens": 8,
                "messages": [{"role": "user", "content": "ping"}],
            }
        ).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=body,
            method="POST",
            headers={
                "x-api-key": self._api_key,
                "authorization": f"Bearer {self._api_key}",
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
        except urllib.error.HTTPError as e:
            detail = e.read().decode("utf-8", errors="replace")[:400]
            self.finished_err.emit(f"HTTP {e.code}: {detail}")
            return
        except Exception as e:
            self.finished_err.emit(str(e))
            return
        try:
            data = json.loads(raw)
            label = data.get("model") or data.get("id") or "ok"
        except Exception:
            label = "ok"
        self.finished_ok.emit(f"model={label}")


def _env_path(cfg: Config) -> Path:
    return cfg.project_root / ".env"


def _write_env_value(env_path: Path, key: str, value: str) -> None:
    """Update or append ``KEY=value`` in a .env file, preserving other lines."""
    if env_path.exists():
        text = env_path.read_text(encoding="utf-8")
        trailing_newline = text.endswith("\n")
        lines = text.splitlines()
    else:
        lines = []
        trailing_newline = True
    prefix = f"{key}="
    found = False
    new_lines: list[str] = []
    for line in lines:
        stripped = line.lstrip()
        if stripped.startswith(prefix) and not stripped.startswith("#"):
            new_lines.append(f"{key}={value}")
            found = True
        else:
            new_lines.append(line)
    if not found:
        new_lines.append(f"{key}={value}")
    out = "\n".join(new_lines)
    if trailing_newline:
        out += "\n"
    env_path.write_text(out, encoding="utf-8")


class ApiPage(QWidget):
    """Tab-page widget: edit ANTHROPIC_BASE_URL + API key, plus a live
    "Test connection" button that runs a real /v1/messages POST off-thread."""

    def __init__(self, cfg: Config, parent=None):
        super().__init__(parent)
        self._cfg = cfg
        self._lang = cfg.pet_language

        subtitle = QLabel(t(self._lang, "settings_subtitle"))
        subtitle.setObjectName("inline-note")
        subtitle.setWordWrap(True)

        base_label = QLabel(t(self._lang, "settings_base_url"))
        base_label.setObjectName("field-label")
        self._base_url_edit = QLineEdit(os.environ.get("ANTHROPIC_BASE_URL", "").strip())
        self._base_url_edit.setPlaceholderText(DEFAULT_BASE_URL)
        self._base_url_edit.setMinimumHeight(40)
        base_hint = QLabel(t(self._lang, "settings_base_url_hint"))
        base_hint.setObjectName("hint")
        base_hint.setWordWrap(True)

        key_label = QLabel(t(self._lang, "settings_api_key"))
        key_label.setObjectName("field-label")
        initial_key = (
            os.environ.get("ANTHROPIC_AUTH_TOKEN", "").strip()
            or os.environ.get("ANTHROPIC_API_KEY", "").strip()
        )
        self._api_key_edit = QLineEdit(initial_key)
        self._api_key_edit.setEchoMode(QLineEdit.Password)
        self._api_key_edit.setPlaceholderText("sk-…")
        self._api_key_edit.setMinimumHeight(40)

        self._show_key = QCheckBox(t(self._lang, "settings_show_key"))
        self._show_key.toggled.connect(self._toggle_key_visibility)

        self._status = QLabel("")
        self._status.setObjectName("status-muted")
        self._status.setWordWrap(True)
        self._status.setMinimumHeight(18)

        self._test_btn = QPushButton(t(self._lang, "settings_test"))
        self._test_btn.setObjectName("secondary")
        self._test_btn.setMinimumHeight(36)
        self._test_btn.clicked.connect(self._on_test)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(theme.SPACE_L, theme.SPACE_L, theme.SPACE_L, theme.SPACE_L)
        layout.setSpacing(theme.SPACE_S)

        layout.addWidget(subtitle)
        layout.addSpacing(theme.SPACE_M)
        layout.addWidget(base_label)
        layout.addWidget(self._base_url_edit)
        layout.addWidget(base_hint)
        layout.addSpacing(theme.SPACE_M)
        layout.addWidget(key_label)
        layout.addWidget(self._api_key_edit)
        layout.addWidget(self._show_key)
        layout.addSpacing(theme.SPACE_M)

        test_row = QHBoxLayout()
        test_row.addWidget(self._test_btn)
        test_row.addWidget(self._status, 1)
        layout.addLayout(test_row)

        layout.addStretch(1)

        self._worker: _TestWorker | None = None

    def _toggle_key_visibility(self, on: bool) -> None:
        self._api_key_edit.setEchoMode(QLineEdit.Normal if on else QLineEdit.Password)

    def _set_status(self, text: str, colour: str) -> None:
        self._status.setText(text)
        self._status.setStyleSheet(f"color:{colour}; font-size:{theme.SIZE_SMALL}px")

    def _on_test(self) -> None:
        base = self._base_url_edit.text().strip()
        key = self._api_key_edit.text().strip()
        if not key:
            self._set_status(t(self._lang, "settings_key_missing"), theme.DANGER)
            return
        self._set_status(t(self._lang, "settings_testing"), theme.INK_SUBTLE)
        self._test_btn.setEnabled(False)
        worker = _TestWorker(base, key, self._cfg.claude_model, parent=self)
        worker.finished_ok.connect(self._on_test_ok)
        worker.finished_err.connect(self._on_test_err)
        worker.finished.connect(lambda: self._test_btn.setEnabled(True))
        self._worker = worker
        worker.start()

    def _on_test_ok(self, detail: str) -> None:
        self._set_status(f"{t(self._lang, 'settings_test_ok')} — {detail}", theme.SUCCESS)

    def _on_test_err(self, detail: str) -> None:
        self._set_status(f"{t(self._lang, 'settings_test_err')} — {detail}", theme.DANGER)

    def save(self) -> bool:
        base = _normalize_base_url(self._base_url_edit.text())
        key = self._api_key_edit.text().strip()
        env_path = _env_path(self._cfg)
        try:
            _write_env_value(env_path, "ANTHROPIC_BASE_URL", base)
            _write_env_value(env_path, "ANTHROPIC_AUTH_TOKEN", key)
            if not base:
                _write_env_value(env_path, "ANTHROPIC_API_KEY", key)
        except OSError as e:
            log.exception("failed to write .env")
            QMessageBox.warning(self, t(self._lang, "settings_title"), str(e))
            return False

        os.environ["ANTHROPIC_BASE_URL"] = base
        os.environ["ANTHROPIC_AUTH_TOKEN"] = key
        if not base:
            os.environ["ANTHROPIC_API_KEY"] = key

        # Reflect normalization back to the field so the user sees what was saved.
        self._base_url_edit.setText(base)
        return True


class SettingsDialog(QDialog):
    """Unified settings — three tabs on one dialog, one Save button persists all.

    Tab order (left to right): persona / report style / API. Save runs each
    page's ``save()`` in order; if any fails, we stop, show the page-level
    warning, and leave the dialog open so the user can fix the failing tab.
    """

    def __init__(self, cfg: Config, parent=None):
        super().__init__(parent)
        self._cfg = cfg
        self._lang = cfg.pet_language
        self.setWindowTitle(t(self._lang, "settings_unified_title"))
        self.resize(760, 640)

        self._persona = PersonaPage(cfg, self)
        self._report = ReportStylePage(cfg, self)
        self._api = ApiPage(cfg, self)

        self._tabs = QTabWidget(self)
        self._tabs.addTab(self._persona, t(self._lang, "tab_persona"))
        self._tabs.addTab(self._report, t(self._lang, "tab_report_style"))
        self._tabs.addTab(self._api, t(self._lang, "tab_api"))

        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self._on_save)
        buttons.rejected.connect(self.reject)

        button_row = QHBoxLayout()
        button_row.setContentsMargins(theme.SPACE_L, 0, theme.SPACE_L, theme.SPACE_L)
        button_row.addWidget(buttons, 1)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self._tabs, 1)
        layout.addLayout(button_row)

        QShortcut(QKeySequence("Ctrl+S"), self, activated=self._on_save)
        QShortcut(QKeySequence("Esc"), self, activated=self.reject)

    def showEvent(self, event):
        super().showEvent(event)
        try:
            set_light_titlebar(int(self.winId()))
        except Exception:
            pass

    def _on_save(self) -> None:
        # Save in order; on first failure, switch to that tab so the user sees
        # which page's warning popped.
        pages: list[tuple[int, QWidget]] = [
            (0, self._persona),
            (1, self._report),
            (2, self._api),
        ]
        for idx, page in pages:
            if not page.save():
                self._tabs.setCurrentIndex(idx)
                return
        QMessageBox.information(
            self,
            t(self._lang, "settings_saved_title"),
            t(self._lang, "settings_saved_msg"),
        )
        self.accept()
