"""Reproduce the chat-window failure path in isolation.

Runs the exact same setup as gui/chat_window.py:_run() — ClaudeSDKClient with
our MCP server + daily tools + persona — but outside of Qt, so any Windows
console-handling peculiarities of the bundled Node CLI are clearly visible.
"""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from claude_agent_sdk import (
    AssistantMessage,
    ClaudeSDKClient,
    ResultMessage,
    TextBlock,
    ToolUseBlock,
)

from gui.claude_options import build_options
from gui.i18n import read_lang_prompt
from src.config import load_config


async def main() -> None:
    cfg = load_config()
    options = build_options(cfg, max_turns=None, permission_mode="default")
    try:
        preamble = read_lang_prompt(cfg, "chat_preamble")
    except FileNotFoundError:
        preamble = ""
    print(f"preamble len: {len(preamble)}")
    print(f"model: {cfg.claude_model}")

    async with ClaudeSDKClient(options=options) as client:
        if preamble.strip():
            await client.query(preamble.replace("{pet_name}", cfg.pet_name))
            async for msg in client.receive_response():
                if isinstance(msg, AssistantMessage):
                    for b in msg.content:
                        if isinstance(b, TextBlock):
                            print("TXT:", b.text[:200])
                        elif isinstance(b, ToolUseBlock):
                            print("TOOL:", b.name)
                elif isinstance(msg, ResultMessage):
                    print("RESULT:", msg.subtype, "cost=", msg.total_cost_usd)

        # One real turn
        await client.query("Say exactly: pong")
        async for msg in client.receive_response():
            if isinstance(msg, AssistantMessage):
                for b in msg.content:
                    if isinstance(b, TextBlock):
                        print("TXT:", b.text[:200])
            elif isinstance(msg, ResultMessage):
                print("RESULT:", msg.subtype, "cost=", msg.total_cost_usd)


if __name__ == "__main__":
    asyncio.run(main())
