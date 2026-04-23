"""Reproduce under qasync — same Qt loop the pet uses.

If this crashes where the plain-asyncio version succeeds, the bug is qasync's
handling of subprocess stdio on Windows for Claude Code CLI.
"""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import qasync
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from claude_agent_sdk import (
    AssistantMessage,
    ClaudeSDKClient,
    ResultMessage,
    TextBlock,
    query,
)

from gui.claude_options import build_options
from src.config import load_config


async def run_query(label: str, prompt: str) -> None:
    cfg = load_config()
    options = build_options(cfg, max_turns=3, permission_mode="bypassPermissions")
    try:
        async for msg in query(prompt=prompt, options=options):
            if isinstance(msg, ResultMessage):
                print(f"[{label}] RESULT {msg.subtype} cost={msg.total_cost_usd}")
            elif isinstance(msg, AssistantMessage):
                for b in msg.content:
                    if isinstance(b, TextBlock):
                        print(f"[{label}] TXT: {b.text[:120]!r}")
    except Exception as e:
        print(f"[{label}] FAILED {type(e).__name__}: {e}")


async def run_streaming(label: str) -> None:
    cfg = load_config()
    options = build_options(cfg, max_turns=None, permission_mode="default")
    try:
        async with ClaudeSDKClient(options=options) as client:
            await client.query("Reply with exactly: streamOK")
            async for msg in client.receive_response():
                if isinstance(msg, ResultMessage):
                    print(f"[{label}] stream RESULT {msg.subtype} cost={msg.total_cost_usd}")
                elif isinstance(msg, AssistantMessage):
                    for b in msg.content:
                        if isinstance(b, TextBlock):
                            print(f"[{label}] stream TXT: {b.text[:120]!r}")
    except Exception as e:
        print(f"[{label}] stream FAILED {type(e).__name__}: {e}")


async def main(app: QApplication) -> None:
    # Scenario 1 — sequential: plain query + streaming client
    print("=== seq: plain query ===", flush=True)
    await run_query("plain", "Reply with exactly: pong1")
    print("=== seq: streaming client ===", flush=True)
    await run_streaming("stream-solo")

    # Scenario 2 — concurrent: plain query + streaming client at once
    print("=== concurrent: plain + stream ===", flush=True)
    await asyncio.gather(
        run_query("plainQ", "Reply with exactly: pong2"),
        run_streaming("streamC"),
    )

    print("=== all done ===", flush=True)
    app.quit()


def entry() -> int:
    app = QApplication.instance() or QApplication(sys.argv)
    loop = qasync.QEventLoop(app)
    asyncio.set_event_loop(loop)
    with loop:
        loop.create_task(main(app))
        loop.run_forever()
    return 0


if __name__ == "__main__":
    sys.exit(entry())
