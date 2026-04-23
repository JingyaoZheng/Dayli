"""Register all tools on a single in-process MCP server named 'daily'.

Exposed to Claude as mcp__daily__<tool_name>. Use the wildcard
``mcp__daily__*`` in allowed_tools.

The email writer is conditionally omitted when PET_ENABLE_EMAIL=false so the
LLM doesn't see it as an option (cleaner than letting it try and fail).
"""
from __future__ import annotations

from claude_agent_sdk import create_sdk_mcp_server

from .config import load_config
from .tools_chat_history import (
    fetch_chatgpt_export,
    fetch_claude_ai_export,
    fetch_claude_code_transcripts,
)
from .tools_fetch import (
    fetch_calendar_tomorrow,
    fetch_github_activity,
    fetch_notion_edits,
    fetch_notion_unfinished_tasks,
    fetch_zotero_recent,
)
from .tools_write import (
    send_summary_email,
    write_markdown_log,
    write_notion_journal_entry,
)


_server_cache = None


def get_daily_server():
    """Lazy singleton — avoids loading config at import time so startup errors
    land in the friendly logger, not as a raw import-time traceback."""
    global _server_cache
    if _server_cache is not None:
        return _server_cache

    cfg = load_config()
    tools = [
        # fetch
        fetch_github_activity,
        fetch_zotero_recent,
        fetch_notion_unfinished_tasks,
        fetch_notion_edits,
        fetch_calendar_tomorrow,
        fetch_claude_code_transcripts,
        fetch_chatgpt_export,
        fetch_claude_ai_export,
        # write
        write_markdown_log,
        write_notion_journal_entry,
    ]
    if cfg.pet_enable_email:
        tools.append(send_summary_email)

    _server_cache = create_sdk_mcp_server(name="daily", version="0.2.0", tools=tools)
    return _server_cache
