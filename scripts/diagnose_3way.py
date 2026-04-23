"""Reproduce the pet's startup-race: bootstrap-greeting + manual-regenerate + chat
all launched within a few seconds of each other, under qasync.

Expected: the two query() subprocesses and the ClaudeSDKClient subprocess run in
parallel, and we see whether any of them dies with exit 3221225786.
"""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import qasync
from PySide6.QtWidgets import QApplication

from claude_agent_sdk import (
    AssistantMessage,
    ClaudeSDKClient,
    ResultMessage,
    TextBlock,
    query,
)

from gui.claude_options import build_options
from gui.i18n import read_lang_prompt
from src.config import load_config


async def fake_greeting(label: str, cfg) -> None:
    options = build_options(cfg, max_turns=15, permission_mode="bypassPermissions")
    # Mimic the real greeting prompt structure (tools + markdown output)
    prompt = (
        "Call fetch_github_activity for the last 24 hours, then reply with "
        "<BUBBLE>hi</BUBBLE> <MARKDOWN>ok</MARKDOWN> — exactly those tags."
    )
    try:
        async for msg in query(prompt=prompt, options=options):
            if isinstance(msg, ResultMessage):
                print(f"[{label}] RESULT {msg.subtype} cost={msg.total_cost_usd}", flush=True)
    except Exception as e:
        print(f"[{label}] FAILED {type(e).__name__}: {e}", flush=True)


async def fake_chat(label: str, cfg) -> None:
    options = build_options(cfg, max_turns=None, permission_mode="default")
    try:
        preamble = read_lang_prompt(cfg, "chat_preamble")
    except FileNotFoundError:
        preamble = ""
    try:
        async with ClaudeSDKClient(options=options) as client:
            if preamble.strip():
                await client.query(preamble.replace("{pet_name}", cfg.pet_name))
                async for msg in client.receive_response():
                    if isinstance(msg, ResultMessage):
                        print(f"[{label}] preamble RESULT {msg.subtype}", flush=True)
            await client.query("Say exactly: chatOK")
            async for msg in client.receive_response():
                if isinstance(msg, ResultMessage):
                    print(f"[{label}] turn RESULT {msg.subtype} cost={msg.total_cost_usd}", flush=True)
                elif isinstance(msg, AssistantMessage):
                    for b in msg.content:
                        if isinstance(b, TextBlock):
                            print(f"[{label}] TXT: {b.text[:100]!r}", flush=True)
    except Exception as e:
        print(f"[{label}] FAILED {type(e).__name__}: {e}", flush=True)


async def main(app: QApplication) -> None:
    cfg = load_config()

    # Fire all three like the pet: bootstrap first, then 3s later regenerate,
    # then another 3s later the chat window (mirroring the 11:25-11:26 pattern).
    t1 = asyncio.create_task(fake_greeting("BOOT", cfg))
    print("BOOT started", flush=True)
    await asyncio.sleep(3)
    t2 = asyncio.create_task(fake_greeting("REGEN", cfg))
    print("REGEN started", flush=True)
    await asyncio.sleep(3)
    t3 = asyncio.create_task(fake_chat("CHAT", cfg))
    print("CHAT started", flush=True)

    await asyncio.gather(t1, t2, t3, return_exceptions=True)
    print("all done", flush=True)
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
