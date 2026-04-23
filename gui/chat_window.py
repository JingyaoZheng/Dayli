"""Non-modal chat dialog backed by ClaudeSDKClient (multi-turn, streaming)."""
from __future__ import annotations

import asyncio
import logging
from contextlib import contextmanager
from html import escape

from claude_agent_sdk import (
    AssistantMessage,
    ClaudeSDKClient,
    ResultMessage,
    TextBlock,
    ToolUseBlock,
)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QKeySequence, QShortcut, QTextCursor
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLineEdit,
    QPushButton,
    QTextBrowser,
    QVBoxLayout,
)

from src.config import Config

from . import theme
from .claude_options import build_options
from .cli_lock import is_greeting_in_flight, wait_for_greeting_done
from .i18n import read_lang_prompt, t

log = logging.getLogger(__name__)


class ChatWindow(QDialog):
    message_rendered = Signal()

    def __init__(self, cfg: Config, parent=None):
        super().__init__(parent)
        self._cfg = cfg
        self._lang = cfg.pet_language
        self.setWindowTitle(t(self._lang, "chat_title", pet_name=cfg.pet_name))
        self.resize(580, 640)

        self._transcript = QTextBrowser(self)
        self._transcript.setOpenExternalLinks(True)
        self._transcript.setFrameShape(self._transcript.Shape.NoFrame)
        self._transcript.setStyleSheet(
            f"QTextBrowser {{ background: {theme.SURFACE}; border: none;"
            f" padding: {theme.SPACE_L}px; }}"
        )

        self._input = QLineEdit(self)
        self._input.setPlaceholderText(t(self._lang, "chat_placeholder"))
        self._input.setMinimumHeight(36)

        self._send_btn = QPushButton(t(self._lang, "chat_send"), self)
        self._send_btn.setMinimumHeight(36)
        self._send_btn.clicked.connect(self._send)
        self._input.returnPressed.connect(self._send)

        row = QHBoxLayout()
        row.setContentsMargins(theme.SPACE_L, 0, theme.SPACE_L, theme.SPACE_L)
        row.setSpacing(theme.SPACE_S)
        row.addWidget(self._input)
        row.addWidget(self._send_btn)

        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(theme.SPACE_S)
        v.addWidget(self._transcript)
        v.addLayout(row)

        QShortcut(QKeySequence("Esc"), self).activated.connect(self.hide)

        self._queue: asyncio.Queue[str | None] = asyncio.Queue()
        self._task: asyncio.Task | None = None
        self._primed = False
        self._pending_assistant_html = ""

    # Public -----------------------------------------------------------------
    def open_with_context(self, context: str | None = None) -> None:
        """Show the dialog; if given context, drop it into the transcript as bubble echo."""
        if self._task is None:
            self._task = asyncio.create_task(self._run())
        self.show()
        self.raise_()
        self.activateWindow()
        self._input.setFocus()
        if context and not self._primed:
            self._append_system(f"🫧 {context}")

    def append_greeting_summary(self, markdown: str) -> None:
        """Called by summary_flow after the morning greeting finishes."""
        self._append_system(t(self._lang, "greeting_summary_note"))
        self._append_assistant_markdown(markdown)

    def show_existing_report(self, date_iso: str, markdown: str) -> None:
        """Surface an already-generated report in the chat transcript.

        Deliberately does *not* call ``open_with_context`` — that would spawn
        the chat's own ``ClaudeSDKClient`` subprocess, which is wasteful when
        the user only wants to re-read a stored markdown. ``_send`` now
        lazily starts the task on the first actual user message, so the chat
        still becomes fully interactive if the user types afterwards.
        """
        self.show()
        self.raise_()
        self.activateWindow()
        self._append_system(t(self._lang, "chat_viewing_report", date=date_iso))
        self._append_assistant_markdown(markdown)

    def append_status_line(self, text: str) -> None:
        """Small muted footer line — used by summary_flow to surface cost/usage."""
        with self._sticky_scroll():
            self._transcript.append(
                f'<p style="color:{theme.INK_SUBTLE};'
                f' font-size:{theme.SIZE_SMALL}px;margin:6px 0"><i>{escape(text)}</i></p>'
            )

    async def shutdown(self) -> None:
        await self._queue.put(None)
        if self._task is not None:
            try:
                await asyncio.wait_for(self._task, timeout=3.0)
            except (asyncio.TimeoutError, asyncio.CancelledError):
                self._task.cancel()

    # Qt hooks ---------------------------------------------------------------
    def closeEvent(self, event):
        event.ignore()
        self.hide()

    # Internals --------------------------------------------------------------
    def _send(self) -> None:
        text = self._input.text().strip()
        if not text:
            return
        self._input.clear()
        self._append_user(text)
        # Lazy-start the run loop — show_existing_report can surface stored
        # reports without ever spawning a subprocess, and we only pay for the
        # CLI once the user actually types.
        if self._task is None:
            self._task = asyncio.create_task(self._run())
        self._queue.put_nowait(text)

    # QTextBrowser's HTML subset doesn't support border-radius on inline or block
    # elements, so each message is a flat panel distinguished by a coloured left
    # rule + soft tinted background. Indentation makes user vs. pet obvious at a
    # glance without fragile flex/align tricks.

    _STICK_THRESHOLD_PX = 40

    @contextmanager
    def _sticky_scroll(self):
        """Sample scroll position *before* the append; after the yielded block
        runs, scroll to the new bottom only if the user was already within
        ``_STICK_THRESHOLD_PX`` of the max. Re-reading mid-history stays put;
        following the live tail keeps following it.

        Usage::

            with self._sticky_scroll():
                self._transcript.append(html)
        """
        bar = self._transcript.verticalScrollBar()
        was_near = (bar.maximum() - bar.value()) <= self._STICK_THRESHOLD_PX
        yield
        if was_near:
            bar.setValue(bar.maximum())

    def _append_user(self, text: str) -> None:
        label = t(self._lang, "chat_you")
        esc = escape(text).replace("\n", "<br>")
        with self._sticky_scroll():
            self._transcript.append(
                f'<table width="100%" cellspacing="0" cellpadding="0" style="margin:8px 0">'
                f'<tr><td width="56"></td><td style="background:{theme.USER_BG};'
                f' border-left:3px solid {theme.USER_ACCENT}; padding:10px 14px">'
                f'<div style="color:{theme.USER_ACCENT}; font-size:{theme.SIZE_SMALL}px;'
                f' font-weight:600; margin-bottom:4px">{escape(label)}</div>'
                f'<div style="color:{theme.INK}">{esc}</div>'
                f'</td></tr></table>'
            )

    def _append_system(self, text: str) -> None:
        with self._sticky_scroll():
            self._transcript.append(
                f'<p style="color:{theme.INK_SUBTLE}; font-size:{theme.SIZE_SMALL}px;'
                f' margin:8px 0; text-align:center"><i>{escape(text)}</i></p>'
            )

    def _append_assistant_text(self, text: str) -> None:
        esc = escape(text).replace("\n", "<br>")
        with self._sticky_scroll():
            self._transcript.append(
                f'<table width="100%" cellspacing="0" cellpadding="0" style="margin:8px 0">'
                f'<tr><td style="background:{theme.PET_BG};'
                f' border-left:3px solid {theme.PET_ACCENT}; padding:10px 14px">'
                f'<div style="color:{theme.PET_ACCENT}; font-size:{theme.SIZE_SMALL}px;'
                f' font-weight:600; margin-bottom:4px">{escape(self._cfg.pet_name)}</div>'
                f'<div style="color:{theme.INK}">{esc}</div>'
                f'</td><td width="56"></td></tr></table>'
            )

    def _append_assistant_markdown(self, md: str) -> None:
        """Render the daily report as actual formatted markdown (headings,
        bold, lists) instead of raw preformatted text. Uses Qt's built-in
        QTextCursor.insertMarkdown (Qt 6.4+) so # headings and ** bold **
        display correctly.

        Both callers (`append_greeting_summary`, `show_existing_report`) emit
        a ``_append_system`` framing note first, so this method intentionally
        adds no header — just the rendered content and a trailing divider."""
        with self._sticky_scroll():
            cursor = self._transcript.textCursor()
            cursor.movePosition(QTextCursor.End)
            cursor.insertMarkdown(md.strip() + "\n")
            cursor.insertHtml(
                f'<hr style="border:none; border-top:1px solid {theme.BORDER}; margin:10px 0">'
            )

    def _append_tool_use(self, name: str) -> None:
        prefix = t(self._lang, "chat_tool_line_prefix")
        with self._sticky_scroll():
            self._transcript.append(
                f'<p style="color:{theme.TOOL_FG}; font-size:{theme.SIZE_SMALL}px;'
                f' margin:4px 0 4px 60px"><code style="background:{theme.TOOL_BG};'
                f' padding:2px 8px">{escape(prefix)} {escape(name)}</code></p>'
            )

    def _append_error(self, text: str) -> None:
        prefix = t(self._lang, "chat_error_prefix")
        with self._sticky_scroll():
            self._transcript.append(
                f'<p style="color:{theme.DANGER}; font-size:{theme.SIZE_SMALL}px;'
                f' margin:8px 0"><i>{escape(prefix)} {escape(text)}</i></p>'
            )

    async def _run(self) -> None:
        try:
            # Wait for any in-flight morning greeting — concurrent CLI subprocesses
            # crash the bundled Claude Code CLI on Windows + qasync. See gui/cli_lock.py.
            if is_greeting_in_flight():
                self._append_system(t(self._lang, "chat_waiting_for_greeting"))
                await wait_for_greeting_done()

            options = build_options(self._cfg, max_turns=None, permission_mode="default")
            try:
                preamble = read_lang_prompt(self._cfg, "chat_preamble")
            except FileNotFoundError:
                preamble = ""

            async with ClaudeSDKClient(options=options) as client:
                if preamble.strip():
                    await client.query(preamble.replace("{pet_name}", self._cfg.pet_name))
                    async for msg in client.receive_response():
                        self._handle_message(msg)
                self._primed = True

                while True:
                    text = await self._queue.get()
                    if text is None:
                        return
                    try:
                        await client.query(text)
                        async for msg in client.receive_response():
                            self._handle_message(msg)
                    except Exception as e:
                        log.exception("chat turn failed")
                        self._append_error(str(e))
        except asyncio.CancelledError:
            raise
        except Exception as e:
            log.exception("chat window run loop failed")
            self._append_error(t(self._lang, "chat_connect_failed", error=str(e)))

    def _handle_message(self, msg) -> None:
        if isinstance(msg, AssistantMessage):
            for block in msg.content:
                if isinstance(block, ToolUseBlock):
                    self._append_tool_use(block.name)
                elif isinstance(block, TextBlock) and block.text.strip():
                    self._append_assistant_text(block.text)
        elif isinstance(msg, ResultMessage):
            if msg.subtype != "success":
                self._append_error(f"turn ended: {msg.subtype}")
            self._append_cost_footer(msg)

    def _append_cost_footer(self, msg: "ResultMessage") -> None:
        cost = msg.total_cost_usd
        usage = msg.usage or {}
        # Anthropic usage shape: input_tokens / output_tokens (+ cache_* on hits).
        in_tok = usage.get("input_tokens") or 0
        out_tok = usage.get("output_tokens") or 0
        duration_s = (msg.duration_api_ms or msg.duration_ms or 0) / 1000.0
        if cost is None:
            text = t(self._lang, "cost_unavailable")
        else:
            text = t(
                self._lang,
                "cost_line",
                cost=cost,
                input_tok=in_tok,
                output_tok=out_tok,
                seconds=duration_s,
            )
        with self._sticky_scroll():
            self._transcript.append(
                f'<p style="color:{theme.INK_SUBTLE}; font-size:{theme.SIZE_SMALL}px;'
                f' margin:2px 0 10px 0"><i>{escape(text)}</i></p>'
            )
