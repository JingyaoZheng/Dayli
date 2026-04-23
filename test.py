"""Smoke-test harness for the MCP tools.

Tools defined with @tool() from claude_agent_sdk become SdkMcpTool objects, not
plain callables — access the underlying async function via ``.handler``.

Usage:
    conda activate dayli
    cd /d <repo-path>
    chcp 65001 & set PYTHONIOENCODING=utf-8
    python test.py               # run all smoke tests
    python test.py notion        # run just one by keyword
"""
from __future__ import annotations

import asyncio
import json
import sys
from datetime import datetime, timedelta, timezone

from src.config import load_config
from src.tools_chat_history import (
    fetch_chatgpt_export,
    fetch_claude_ai_export,
    fetch_claude_code_transcripts,
)
from src.tools_fetch import (
    fetch_calendar_tomorrow,
    fetch_github_activity,
    fetch_notion_unfinished_tasks,
    fetch_zotero_recent,
)


def _window_yesterday_utc() -> tuple[str, str]:
    cfg = load_config()
    yesterday = (cfg.local_now() - timedelta(days=1)).date().isoformat()
    since, until = cfg.window_for_date(yesterday)
    return since, until


async def _run(label: str, tool, args: dict) -> None:
    print(f"\n===== {label} =====")
    print(f"  args: {args}")
    try:
        result = await tool.handler(args)
    except Exception as e:
        print(f"  EXCEPTION: {type(e).__name__}: {e}")
        return

    is_error = result.get("is_error", False)
    content = result.get("content", [])
    text = content[0]["text"] if content else ""

    try:
        parsed = json.loads(text)
        preview = json.dumps(parsed, ensure_ascii=False, indent=2)[:600]
    except (ValueError, TypeError):
        preview = text[:600]

    status = "⚠ is_error=True" if is_error else "✓ ok"
    print(f"  {status}")
    print(f"  {preview}")


async def main() -> None:
    keyword = sys.argv[1].lower() if len(sys.argv) > 1 else ""
    since, until = _window_yesterday_utc()
    tomorrow = (datetime.now(timezone.utc) + timedelta(days=1)).date().isoformat()

    scenarios = [
        ("github", fetch_github_activity, {"since_iso": since, "until_iso": until, "include_prs": True, "include_issues": True}),
        ("zotero", fetch_zotero_recent, {"since_iso": since, "until_iso": until, "limit": 10}),
        ("notion tasks", fetch_notion_unfinished_tasks, {"status_not_in": ["Done", "Cancelled"]}),
        ("calendar", fetch_calendar_tomorrow, {"date_iso": tomorrow}),
        ("claude code transcripts", fetch_claude_code_transcripts, {"since_iso": since, "until_iso": until, "max_chars": 2000}),
        ("chatgpt export", fetch_chatgpt_export, {"since_iso": since, "until_iso": until, "max_chars": 2000}),
        ("claude.ai export", fetch_claude_ai_export, {"since_iso": since, "until_iso": until, "max_chars": 2000}),
    ]

    for label, tool, args in scenarios:
        if keyword and keyword not in label:
            continue
        await _run(label, tool, args)


if __name__ == "__main__":
    asyncio.run(main())
