"""Suppress the console window that flashes when the bundled Claude Code CLI
(a Windows console app) is spawned from ``pythonw.exe``.

Why this exists
---------------
``pythonw.exe`` has no attached console. When it spawns a subprocess that IS a
console app (``claude.exe``), Windows creates a brand new console window for
the child — visible for the lifetime of the subprocess, which is the entire
chat session. Users see an empty black cmd window pop up beside the pet.

The fix is to pass ``CREATE_NO_WINDOW`` (0x08000000) in the Popen creation
flags. ``claude-agent-sdk`` launches via ``anyio.open_process`` and doesn't
expose this, so we monkey-patch the module-level callable. The SDK does plain
attribute access (``anyio.open_process(...)``) rather than
``from anyio import open_process``, so replacing the attribute is picked up
on every call.

Call ``install()`` once during startup — it is idempotent and a no-op on
non-Windows platforms.
"""
from __future__ import annotations

import logging
import subprocess
import sys

log = logging.getLogger(__name__)

_installed = False


def install() -> None:
    global _installed
    if _installed or sys.platform != "win32":
        return

    import anyio

    original = anyio.open_process
    flag = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)

    async def _no_window_open_process(*args, **kwargs):
        kwargs["creationflags"] = kwargs.get("creationflags", 0) | flag
        return await original(*args, **kwargs)

    anyio.open_process = _no_window_open_process  # type: ignore[assignment]
    _installed = True
    log.info("installed anyio.open_process monkey-patch: CREATE_NO_WINDOW")
