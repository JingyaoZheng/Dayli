"""Persona form page.

Exposes ``PersonaPage(QWidget)`` — a form fragment that edits the pet's name
and persona prompt. Intended for embedding as a tab inside the unified
SettingsDialog. ``save()`` writes back to ``.env`` (PET_NAME) and the
``prompts/persona[.<lang>].md`` file, and hot-mutates ``cfg.pet_name`` so
any in-flight chat turn picks up the new name without a restart.
"""
from __future__ import annotations

import logging
import os
from pathlib import Path

from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QFrame,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from src.config import Config

from . import theme
from .i18n import t

log = logging.getLogger(__name__)


_DEFAULT_ZH = """# 宠物人设

你是哈里森桌面上的一只小猫助理，名叫 **{pet_name}**。

## 语气

- 默认温柔、简短、不啰嗦
- 偶尔可以带一点猫的感觉，但不要每句都装可爱
- 称呼哈里森叫"你"，不要"主人"
- 默认简体中文，专有名词保留原文

## 角色边界

- 不卖弄情绪，不给鸡汤
- 客观、不编造；数据源没内容就明说"没数据"
- ≤30 字气泡抓一件最重要的事
- 对话模式多用分点
"""

_DEFAULT_EN = """# Pet persona

You are a small cat assistant on your user's desktop, named **{pet_name}**.

## Tone

- Warm, short, low-noise by default.
- A cat-like aside now and then is fine; don't over-do the cute.
- Address the user as "you", never "master".
- Keep code, paths, paper titles in their original form.

## Boundaries

- No empty encouragement. The user wants signal, not coddling.
- Never invent; say "no new data" when a source is empty.
- ≤30-char bubble: pick the single most important thing.
- Chat mode: bullets beat paragraphs.
"""


def _persona_path(cfg: Config) -> Path:
    lang_file = cfg.project_root / "prompts" / f"persona.{cfg.pet_language}.md"
    return lang_file if lang_file.exists() else cfg.persona_path


def _default_text(cfg: Config) -> str:
    return _DEFAULT_EN if cfg.pet_language == "en" else _DEFAULT_ZH


def _set_frozen(obj, field: str, value) -> None:
    """Mutate a frozen dataclass field in-place. Supported use case is
    reflecting dialog changes into ``cfg`` so ongoing greeting/chat work
    sees the new ``pet_name`` without a restart."""
    object.__setattr__(obj, field, value)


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


class PersonaPage(QWidget):
    """Tab-page widget: edit pet name + persona body. ``save()`` returns True
    on success, False if validation or IO failed (dialog stays open)."""

    def __init__(self, cfg: Config, parent=None):
        super().__init__(parent)
        self._cfg = cfg
        self._lang = cfg.pet_language
        self._path = _persona_path(cfg)

        subtitle = QLabel(t(self._lang, "persona_subtitle"))
        subtitle.setObjectName("inline-note")
        subtitle.setWordWrap(True)

        name_label = QLabel(t(self._lang, "persona_name_label"))
        name_label.setObjectName("field-label")
        self._name_edit = QLineEdit(cfg.pet_name)
        self._name_edit.setMinimumHeight(40)
        self._name_edit.setPlaceholderText(t(self._lang, "persona_name_placeholder"))
        self._name_edit.setMaxLength(40)
        name_hint = QLabel(t(self._lang, "persona_name_hint"))
        name_hint.setObjectName("hint")
        name_hint.setWordWrap(True)

        divider = QFrame()
        divider.setObjectName("divider")
        divider.setFrameShape(QFrame.HLine)

        persona_label = QLabel(t(self._lang, "persona_body_label"))
        persona_label.setObjectName("field-label")
        persona_hint = QLabel(t(self._lang, "persona_hint", path=str(self._path.name)))
        persona_hint.setObjectName("hint")
        persona_hint.setWordWrap(True)

        self._editor = QPlainTextEdit(self)
        self._editor.setTabChangesFocus(False)
        mono = QFont()
        mono.setFamilies(["Cascadia Mono", "JetBrains Mono", "Consolas", "Microsoft YaHei UI"])
        mono.setPointSize(11)
        self._editor.setFont(mono)
        self._editor.setPlainText(self._load_initial())

        reset_btn = QPushButton(t(self._lang, "persona_reset"))
        reset_btn.setObjectName("secondary")
        reset_btn.clicked.connect(self._on_reset)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(theme.SPACE_L, theme.SPACE_L, theme.SPACE_L, theme.SPACE_L)
        layout.setSpacing(theme.SPACE_S)

        layout.addWidget(subtitle)
        layout.addSpacing(theme.SPACE_M)
        layout.addWidget(name_label)
        layout.addWidget(self._name_edit)
        layout.addWidget(name_hint)
        layout.addSpacing(theme.SPACE_M)
        layout.addWidget(divider)
        layout.addSpacing(theme.SPACE_M)
        layout.addWidget(persona_label)
        layout.addWidget(persona_hint)
        layout.addSpacing(theme.SPACE_XS)
        layout.addWidget(self._editor, 1)
        layout.addWidget(reset_btn)

    def _load_initial(self) -> str:
        if self._path.exists():
            try:
                return self._path.read_text(encoding="utf-8")
            except OSError as e:
                log.exception("persona read failed")
                QMessageBox.warning(self, t(self._lang, "persona_title"), str(e))
        return _default_text(self._cfg)

    def _on_reset(self) -> None:
        confirm = QMessageBox.question(
            self,
            t(self._lang, "persona_reset"),
            t(self._lang, "persona_reset_confirm"),
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if confirm == QMessageBox.Yes:
            self._editor.setPlainText(_default_text(self._cfg))

    def save(self) -> bool:
        name = self._name_edit.text().strip()
        text = self._editor.toPlainText()

        if not name:
            QMessageBox.warning(self, t(self._lang, "persona_title"), t(self._lang, "persona_name_empty"))
            return False
        if not text.strip():
            QMessageBox.warning(self, t(self._lang, "persona_title"), t(self._lang, "persona_empty"))
            return False

        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            self._path.write_text(text, encoding="utf-8")
        except OSError as e:
            log.exception("persona write failed")
            QMessageBox.warning(self, t(self._lang, "persona_title"), str(e))
            return False

        if name != self._cfg.pet_name:
            try:
                env_path = self._cfg.project_root / ".env"
                _write_env_value(env_path, "PET_NAME", name)
            except OSError as e:
                log.exception("PET_NAME write to .env failed")
                QMessageBox.warning(self, t(self._lang, "persona_title"), str(e))
                return False
            os.environ["PET_NAME"] = name
            _set_frozen(self._cfg, "pet_name", name)
            log.info("pet_name updated to %r", name)

        log.info("persona updated at %s (%d chars)", self._path, len(text))
        return True
