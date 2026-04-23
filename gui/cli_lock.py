"""Cross-module gate that makes the chat window wait for the morning greeting.

**Why this exists** — launching a `ClaudeSDKClient` (chat) while a `query()` call
(greeting) is still streaming from the same project CWD reliably crashes the
bundled Claude Code CLI on Windows + qasync with exit code 3221225786
(`STATUS_CONTROL_C_EXIT`). Root cause appears to be stdio-pipe contention
between concurrent CLI subprocesses under Qt's event loop — the symptom is the
older subprocess dying a few seconds after a newer one launches. Minimal dummy
repros work; the failure only materialises under the real greeting prompt,
which streams ~5k tokens and ~8 MCP tool calls.

Greeting is a once-per-day, ~60s event, so serialising is an acceptable UX
cost. Event is set-by-default so chat works normally when no greeting is
pending.
"""
from __future__ import annotations

import asyncio
import logging

log = logging.getLogger(__name__)

_greeting_done: asyncio.Event | None = None


def _event() -> asyncio.Event:
    global _greeting_done
    if _greeting_done is None:
        _greeting_done = asyncio.Event()
        _greeting_done.set()
    return _greeting_done


def mark_greeting_started() -> None:
    _event().clear()
    log.info("CLI gate: greeting in flight, chat will wait")


def mark_greeting_finished() -> None:
    _event().set()
    log.info("CLI gate: greeting finished, chat released")


def is_greeting_in_flight() -> bool:
    return not _event().is_set()


async def wait_for_greeting_done() -> None:
    """Block until any in-flight greeting completes. Returns immediately
    (same event loop tick) if nothing is running."""
    await _event().wait()
