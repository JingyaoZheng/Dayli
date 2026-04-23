"""Check whether two concurrent CLI subprocesses in the same cwd kill each other."""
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
                print(f"[{label}] RESULT subtype={msg.subtype} cost={msg.total_cost_usd}")
            elif isinstance(msg, AssistantMessage):
                for b in msg.content:
                    if isinstance(b, TextBlock):
                        print(f"[{label}] TXT: {b.text[:120]!r}")
    except Exception as e:
        print(f"[{label}] FAILED: {type(e).__name__}: {e}")


async def main() -> None:
    # Fire two concurrently — simulates bootstrap + manual-regenerate
    a = run_query("A", "Reply with exactly: pongA")
    b = run_query("B", "Reply with exactly: pongB")
    await asyncio.gather(a, b)


if __name__ == "__main__":
    asyncio.run(main())
