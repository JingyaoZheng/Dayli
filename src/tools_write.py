"""Write tools: local markdown file, Notion journal page, email.

Each receives the already-composed markdown string — the LLM only composes
once and all three writers consume the same text.
"""
from __future__ import annotations

import re
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Any

from claude_agent_sdk import tool
from notion_client import Client as NotionClient

from .config import load_config


def _ok(text: str) -> dict[str, Any]:
    return {"content": [{"type": "text", "text": text}]}


def _err(msg: str) -> dict[str, Any]:
    return {"content": [{"type": "text", "text": msg}], "is_error": True}


# -------- Local markdown --------
@tool(
    "write_markdown_log",
    "Persist the composed Chinese markdown summary to logs\\<date>.md under the project root. "
    "Returns the absolute path.",
    {"date_iso": str, "markdown": str},
)
async def write_markdown_log(args: dict[str, Any]) -> dict[str, Any]:
    try:
        cfg = load_config()
        cfg.logs_dir.mkdir(parents=True, exist_ok=True)
        path = cfg.logs_dir / f"{args['date_iso']}.md"
        path.write_text(args["markdown"], encoding="utf-8")
        return _ok(f"wrote {path}")
    except Exception as e:
        return _err(f"write_markdown_log failed: {e}")


# -------- Markdown → Notion blocks --------
_BULLET_RE = re.compile(r"^\s*[-*]\s+(.*)")
_NUM_RE = re.compile(r"^\s*\d+\.\s+(.*)")


def _rich_text(text: str) -> list[dict[str, Any]]:
    """Split into ≤2000-char chunks per Notion's per-rich_text limit."""
    if not text:
        return []
    chunks = [text[i : i + 1900] for i in range(0, len(text), 1900)]
    return [{"type": "text", "text": {"content": c}} for c in chunks]


def _paragraph(text: str) -> dict[str, Any]:
    return {"object": "block", "type": "paragraph", "paragraph": {"rich_text": _rich_text(text)}}


def _heading(level: int, text: str) -> dict[str, Any]:
    key = {1: "heading_1", 2: "heading_2", 3: "heading_3"}[level]
    return {"object": "block", "type": key, key: {"rich_text": _rich_text(text)}}


def _bullet(text: str) -> dict[str, Any]:
    return {
        "object": "block",
        "type": "bulleted_list_item",
        "bulleted_list_item": {"rich_text": _rich_text(text)},
    }


def _numbered(text: str) -> dict[str, Any]:
    return {
        "object": "block",
        "type": "numbered_list_item",
        "numbered_list_item": {"rich_text": _rich_text(text)},
    }


def markdown_to_blocks(markdown: str) -> list[dict[str, Any]]:
    blocks: list[dict[str, Any]] = []
    for line in markdown.splitlines():
        stripped = line.rstrip()
        if not stripped.strip():
            continue
        if stripped.startswith("### "):
            blocks.append(_heading(3, stripped[4:].strip()))
        elif stripped.startswith("## "):
            blocks.append(_heading(2, stripped[3:].strip()))
        elif stripped.startswith("# "):
            blocks.append(_heading(1, stripped[2:].strip()))
        elif m := _BULLET_RE.match(stripped):
            blocks.append(_bullet(m.group(1)))
        elif m := _NUM_RE.match(stripped):
            blocks.append(_numbered(m.group(1)))
        else:
            blocks.append(_paragraph(stripped.strip()))
    # Notion caps children at 100 per request; split if needed upstream.
    return blocks


@tool(
    "write_notion_journal_entry",
    "Create a new page in the Notion journal database with the composed markdown as page body. "
    "Sets Title, Date, and Summary properties.",
    {"date_iso": str, "title": str, "markdown": str, "summary_cn": str},
)
async def write_notion_journal_entry(args: dict[str, Any]) -> dict[str, Any]:
    try:
        cfg = load_config()
        notion = NotionClient(auth=cfg.notion_token)

        from .notion_helpers import get_data_source_id
        ds_id = get_data_source_id(notion, cfg.notion_journal_db_id)

        blocks = markdown_to_blocks(args["markdown"])
        first_batch, remaining = blocks[:100], blocks[100:]

        # notion-client 3.x requires parent={"data_source_id": ...} for DB children.
        page = notion.pages.create(
            parent={"type": "data_source_id", "data_source_id": ds_id},
            properties={
                cfg.notion_journal_title_prop: {"title": _rich_text(args["title"])},
                cfg.notion_journal_date_prop: {"date": {"start": args["date_iso"]}},
                cfg.notion_journal_summary_prop: {"rich_text": _rich_text(args["summary_cn"])},
            },
            children=first_batch,
        )

        while remaining:
            batch, remaining = remaining[:100], remaining[100:]
            notion.blocks.children.append(block_id=page["id"], children=batch)

        return _ok(f"notion page created: {page.get('url')}")
    except Exception as e:
        return _err(f"write_notion_journal_entry failed: {e}")


# -------- Email --------
def _markdown_to_html(md: str) -> str:
    lines = md.splitlines()
    html_parts: list[str] = ['<html><body style="font-family: -apple-system, Segoe UI, sans-serif; line-height: 1.55;">']
    in_list = False

    def close_list() -> None:
        nonlocal in_list
        if in_list:
            html_parts.append("</ul>")
            in_list = False

    for line in lines:
        stripped = line.rstrip()
        if not stripped.strip():
            close_list()
            continue
        if stripped.startswith("### "):
            close_list()
            html_parts.append(f"<h3>{stripped[4:].strip()}</h3>")
        elif stripped.startswith("## "):
            close_list()
            html_parts.append(f"<h2>{stripped[3:].strip()}</h2>")
        elif stripped.startswith("# "):
            close_list()
            html_parts.append(f"<h1>{stripped[2:].strip()}</h1>")
        elif m := _BULLET_RE.match(stripped):
            if not in_list:
                html_parts.append("<ul>")
                in_list = True
            html_parts.append(f"<li>{m.group(1)}</li>")
        else:
            close_list()
            html_parts.append(f"<p>{stripped.strip()}</p>")
    close_list()
    html_parts.append("</body></html>")
    return "\n".join(html_parts)


@tool(
    "send_summary_email",
    "Send the daily summary email to the configured recipient via Gmail SMTP. "
    "Renders markdown to simple HTML when html is omitted.",
    {
        "type": "object",
        "properties": {
            "subject": {"type": "string"},
            "markdown": {"type": "string"},
            "html": {"type": "string", "description": "Optional pre-rendered HTML; if omitted, will be generated from markdown"},
        },
        "required": ["subject", "markdown"],
    },
)
async def send_summary_email(args: dict[str, Any]) -> dict[str, Any]:
    try:
        cfg = load_config()
        html = args.get("html") or _markdown_to_html(args["markdown"])

        msg = MIMEMultipart("alternative")
        msg["Subject"] = args["subject"]
        msg["From"] = cfg.gmail_address
        msg["To"] = cfg.email_to
        msg.attach(MIMEText(args["markdown"], "plain", "utf-8"))
        msg.attach(MIMEText(html, "html", "utf-8"))

        with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=30) as server:
            server.login(cfg.gmail_address, cfg.gmail_app_password)
            server.send_message(msg)

        return _ok(f"email sent to {cfg.email_to}")
    except Exception as e:
        return _err(f"send_summary_email failed: {e}")
