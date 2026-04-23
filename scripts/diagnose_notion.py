"""End-to-end check of every Notion path the pet uses.

Read side:
  1. Auth + journal DB handshake (data_source_id resolution via notion-client 3.x)
  2. Latest journal page URL — the backing query for "Open in Notion" menu
  3. Task DB read — ``fetch_notion_unfinished_tasks`` sanity

Write side (opt-in):
  4. Create a throwaway "diagnostic" journal page, print its URL, then archive it.

The archive step happens only when ``--create`` is passed, so running without
flags is side-effect-free. With ``--create`` we still archive so your Notion
doesn't collect junk entries.
"""
from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from notion_client import Client as NotionClient

from src.config import load_config
from src.notion_helpers import get_data_source_id
from src.tools_fetch import fetch_notion_unfinished_tasks
from src.tools_write import markdown_to_blocks


def _ok(tag: str, detail: str = "") -> None:
    print(f"[OK]   {tag}" + (f" — {detail}" if detail else ""))


def _fail(tag: str, err: Exception | str) -> None:
    print(f"[FAIL] {tag}: {err}")


def read_journal_latest(cfg, notion: NotionClient) -> None:
    try:
        ds_id = get_data_source_id(notion, cfg.notion_journal_db_id)
        _ok("journal data_source_id", ds_id)
    except Exception as e:
        _fail("journal data_source_id", e)
        return

    try:
        res = notion.data_sources.query(
            data_source_id=ds_id,
            sorts=[{"property": cfg.notion_journal_date_prop, "direction": "descending"}],
            page_size=3,
        )
        results = res.get("results") or []
        _ok("journal query", f"{len(results)} rows")
        for i, page in enumerate(results, 1):
            title_prop = page["properties"].get(cfg.notion_journal_title_prop) or {}
            title_parts = title_prop.get("title") or []
            title = "".join(p.get("plain_text", "") for p in title_parts) or "(untitled)"
            date_prop = page["properties"].get(cfg.notion_journal_date_prop) or {}
            date = (date_prop.get("date") or {}).get("start", "—")
            print(f"        {i}. {date}  {title[:50]}  →  {page.get('url')}")
    except Exception as e:
        _fail("journal query", e)


def read_tasks(cfg, notion: NotionClient) -> None:
    try:
        ds_id = get_data_source_id(notion, cfg.notion_task_db_id)
        _ok("task data_source_id", ds_id)
    except Exception as e:
        _fail("task data_source_id", e)
        return

    # Reuse the exported tool so we hit the exact same code path the greeting does.
    try:
        # @tool wraps the coroutine in an SdkMcpTool — invoke the underlying handler.
        handler = fetch_notion_unfinished_tasks.handler
        result = asyncio.run(handler({"status_not_in": ["Done", "Cancelled"]}))
        # tool returns {"content": [{"type": "text", "text": "..."}]}
        parts = [c.get("text", "") for c in result.get("content", [])]
        text = "\n".join(parts)
        if result.get("is_error"):
            _fail("fetch_notion_unfinished_tasks", text)
        else:
            # Tool output is markdown-y — show the first couple of lines so we
            # can confirm it's not empty / truncated
            lines = [ln for ln in text.splitlines() if ln.strip()]
            _ok("fetch_notion_unfinished_tasks", f"{len(lines)} non-empty lines")
            for ln in lines[:5]:
                print(f"        {ln[:120]}")
    except Exception as e:
        _fail("fetch_notion_unfinished_tasks", e)


def write_then_archive(cfg, notion: NotionClient) -> None:
    try:
        ds_id = get_data_source_id(notion, cfg.notion_journal_db_id)
        markdown = (
            "# Diagnostic entry\n\n"
            "This page was created by `scripts/diagnose_notion.py` to verify "
            "that the pet can write into the journal database. Archiving "
            "immediately.\n\n"
            "- bullet one\n"
            "- bullet two\n"
        )
        blocks = markdown_to_blocks(markdown)

        page = notion.pages.create(
            parent={"type": "data_source_id", "data_source_id": ds_id},
            properties={
                cfg.notion_journal_title_prop: {
                    "title": [{"type": "text", "text": {"content": "[diagnostic] write test"}}]
                },
                cfg.notion_journal_date_prop: {"date": {"start": cfg.local_now().date().isoformat()}},
                cfg.notion_journal_summary_prop: {
                    "rich_text": [{"type": "text", "text": {"content": "automated write verification"}}]
                },
            },
            children=blocks,
        )
        _ok("journal write", page.get("url"))
        notion.pages.update(page_id=page["id"], archived=True)
        _ok("journal archive", "page moved to trash")
    except Exception as e:
        _fail("journal write/archive", e)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--create",
        action="store_true",
        help="Actually create + archive a throwaway page to verify write.",
    )
    args = parser.parse_args()

    cfg = load_config()
    print(f"journal_db_id: {cfg.notion_journal_db_id}")
    print(f"task_db_id:    {cfg.notion_task_db_id}")
    print(f"title/date/summary props: "
          f"{cfg.notion_journal_title_prop} / "
          f"{cfg.notion_journal_date_prop} / "
          f"{cfg.notion_journal_summary_prop}")
    print("-" * 72)

    notion = NotionClient(auth=cfg.notion_token)
    try:
        me = notion.users.me()
        _ok("auth", f"bot={me.get('name') or me.get('id')}")
    except Exception as e:
        _fail("auth", e)
        return

    read_journal_latest(cfg, notion)
    print()
    read_tasks(cfg, notion)

    if args.create:
        print()
        write_then_archive(cfg, notion)


if __name__ == "__main__":
    main()
