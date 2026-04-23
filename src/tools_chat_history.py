"""Fetch tools for AI chat history (Claude Code transcripts + manual exports).

All tools are read-only and fail-soft — missing directories/files return an
empty ``_ok`` payload with a note, not an error.
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from claude_agent_sdk import ToolAnnotations, tool

from .config import load_config

_READ_ONLY = ToolAnnotations(readOnlyHint=True)


def _ok(payload: Any) -> dict[str, Any]:
    return {"content": [{"type": "text", "text": json.dumps(payload, ensure_ascii=False, indent=2, default=str)}]}


def _err(msg: str) -> dict[str, Any]:
    return {"content": [{"type": "text", "text": msg}], "is_error": True}


def _parse_iso(s: str) -> datetime | None:
    if not s:
        return None
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00"))
    except (ValueError, AttributeError):
        return None


def _truncate(text: str, limit: int) -> str:
    text = text.strip()
    if len(text) <= limit:
        return text
    return text[: limit - 1] + "…"


def _extract_text_from_content(content: Any) -> str:
    """Pull natural-language text out of a message.content field.

    Tolerates: string, list of blocks with {type:'text', text:'...'}, plain dict.
    Skips tool_use / tool_result blocks — they're noisy and not what we want
    in a daily summary of 'what did the user discuss with Claude'.
    """
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for block in content:
            if not isinstance(block, dict):
                continue
            if block.get("type") == "text":
                parts.append(block.get("text", ""))
        return "\n".join(p for p in parts if p)
    if isinstance(content, dict):
        if content.get("type") == "text":
            return content.get("text", "")
    return ""


# -------- 1. Claude Code local transcripts --------
@tool(
    "fetch_claude_code_transcripts",
    "Scan Claude Code local transcripts under CLAUDE_CODE_PROJECTS_DIR. "
    "Each .jsonl file is one session; each line is an event. Extract user+assistant "
    "messages whose timestamp is in the UTC window. Returns grouped excerpts by project.",
    {"since_iso": str, "until_iso": str, "max_chars": int},
    annotations=_READ_ONLY,
)
async def fetch_claude_code_transcripts(args: dict[str, Any]) -> dict[str, Any]:
    try:
        cfg = load_config()
        since = _parse_iso(args["since_iso"])
        until = _parse_iso(args["until_iso"])
        max_chars = int(args.get("max_chars", 6000))
        if since is None or until is None:
            return _err("invalid since_iso/until_iso")

        root = cfg.claude_code_projects_dir
        if not root.exists():
            return _ok({"turns": [], "note": f"transcripts dir not found: {root}"})

        turns: list[dict[str, Any]] = []
        projects_scanned = 0

        for project_dir in sorted(root.iterdir()):
            if not project_dir.is_dir():
                continue
            projects_scanned += 1

            for jsonl in project_dir.glob("*.jsonl"):
                try:
                    with jsonl.open("r", encoding="utf-8") as f:
                        for line in f:
                            line = line.strip()
                            if not line:
                                continue
                            try:
                                rec = json.loads(line)
                            except json.JSONDecodeError:
                                continue

                            if rec.get("type") not in ("user", "assistant"):
                                continue

                            ts = _parse_iso(rec.get("timestamp", ""))
                            if ts is None or ts < since or ts > until:
                                continue

                            msg = rec.get("message") or {}
                            text = _extract_text_from_content(msg.get("content"))
                            if not text.strip():
                                continue

                            turns.append({
                                "project": project_dir.name,
                                "at": ts.isoformat(),
                                "role": rec.get("type"),
                                "text": _truncate(text, 500),
                            })
                except OSError:
                    continue

        # Sort chronologically, keep latest if over budget
        turns.sort(key=lambda t: t["at"])
        truncated = False
        total = sum(len(t["text"]) for t in turns)
        while total > max_chars and turns:
            removed = turns.pop(0)
            total -= len(removed["text"])
            truncated = True

        return _ok({
            "projects_scanned": projects_scanned,
            "turns_count": len(turns),
            "truncated": truncated,
            "turns": turns,
        })
    except Exception as e:
        return _err(f"fetch_claude_code_transcripts failed: {e}")


# -------- 2. ChatGPT manual export --------
def _flatten_chatgpt_mapping(mapping: dict[str, Any]) -> list[dict[str, Any]]:
    """ChatGPT stores messages as a tree keyed by node id. Linearize by create_time."""
    out: list[dict[str, Any]] = []
    for _node_id, node in mapping.items():
        if not isinstance(node, dict):
            continue
        msg = node.get("message")
        if not isinstance(msg, dict):
            continue
        author = (msg.get("author") or {}).get("role")
        if author not in ("user", "assistant"):
            continue
        content = msg.get("content") or {}
        parts = content.get("parts") or []
        text = "\n".join(str(p) for p in parts if p)
        if not text.strip():
            continue
        ts = msg.get("create_time") or 0
        out.append({"role": author, "text": text, "create_time": float(ts)})
    out.sort(key=lambda x: x["create_time"])
    return out


@tool(
    "fetch_chatgpt_export",
    "Read the most recently modified JSON export under CHATGPT_EXPORT_DIR (ChatGPT data export). "
    "Linearize each conversation's mapping by create_time, filter turns whose timestamp is in the UTC window.",
    {"since_iso": str, "until_iso": str, "max_chars": int},
    annotations=_READ_ONLY,
)
async def fetch_chatgpt_export(args: dict[str, Any]) -> dict[str, Any]:
    try:
        cfg = load_config()
        since = _parse_iso(args["since_iso"])
        until = _parse_iso(args["until_iso"])
        max_chars = int(args.get("max_chars", 6000))
        if since is None or until is None:
            return _err("invalid since_iso/until_iso")

        root = cfg.chatgpt_export_dir
        if not root.exists():
            return _ok({"conversations": [], "note": f"ChatGPT export dir not found: {root}"})

        # Pick newest *.json
        json_files = sorted((p for p in root.glob("*.json") if p.is_file()), key=lambda p: p.stat().st_mtime, reverse=True)
        if not json_files:
            return _ok({"conversations": [], "note": "no ChatGPT export JSON found — did you drop the zip contents in?"})

        latest = json_files[0]
        with latest.open("r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, list):
            return _ok({"conversations": [], "note": "unexpected ChatGPT export schema"})

        since_ts = since.timestamp()
        until_ts = until.timestamp()
        conversations: list[dict[str, Any]] = []
        total_chars = 0
        truncated = False

        for convo in data:
            if not isinstance(convo, dict):
                continue
            update_time = float(convo.get("update_time") or 0)
            if update_time < since_ts:
                continue
            mapping = convo.get("mapping") or {}
            if not isinstance(mapping, dict):
                continue

            turns_out: list[dict[str, Any]] = []
            for msg in _flatten_chatgpt_mapping(mapping):
                if msg["create_time"] < since_ts or msg["create_time"] > until_ts:
                    continue
                t = {
                    "role": msg["role"],
                    "text": _truncate(msg["text"], 500),
                    "at": datetime.fromtimestamp(msg["create_time"]).astimezone().isoformat(),
                }
                if total_chars + len(t["text"]) > max_chars:
                    truncated = True
                    break
                turns_out.append(t)
                total_chars += len(t["text"])

            if turns_out:
                conversations.append({"title": convo.get("title", ""), "turns": turns_out})
            if truncated:
                break

        return _ok({
            "source_file": latest.name,
            "conversations_count": len(conversations),
            "truncated": truncated,
            "conversations": conversations,
        })
    except Exception as e:
        return _err(f"fetch_chatgpt_export failed: {e}")


# -------- 3. claude.ai manual export --------
@tool(
    "fetch_claude_ai_export",
    "Read the most recently modified JSON export under CLAUDE_AI_EXPORT_DIR (claude.ai data export). "
    "Each conversation has chat_messages with sender (human/assistant) and created_at. "
    "Filter messages in the UTC window.",
    {"since_iso": str, "until_iso": str, "max_chars": int},
    annotations=_READ_ONLY,
)
async def fetch_claude_ai_export(args: dict[str, Any]) -> dict[str, Any]:
    try:
        cfg = load_config()
        since = _parse_iso(args["since_iso"])
        until = _parse_iso(args["until_iso"])
        max_chars = int(args.get("max_chars", 6000))
        if since is None or until is None:
            return _err("invalid since_iso/until_iso")

        root = cfg.claude_ai_export_dir
        if not root.exists():
            return _ok({"conversations": [], "note": f"claude.ai export dir not found: {root}"})

        json_files = sorted((p for p in root.glob("*.json") if p.is_file()), key=lambda p: p.stat().st_mtime, reverse=True)
        if not json_files:
            return _ok({"conversations": [], "note": "no claude.ai export JSON found"})

        latest = json_files[0]
        with latest.open("r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, list):
            return _ok({"conversations": [], "note": "unexpected claude.ai export schema"})

        conversations: list[dict[str, Any]] = []
        total_chars = 0
        truncated = False

        for convo in data:
            if not isinstance(convo, dict):
                continue
            updated = _parse_iso(convo.get("updated_at", ""))
            if updated and updated < since:
                continue

            msgs = convo.get("chat_messages") or []
            turns_out: list[dict[str, Any]] = []
            for m in msgs:
                if not isinstance(m, dict):
                    continue
                ts = _parse_iso(m.get("created_at", ""))
                if ts is None or ts < since or ts > until:
                    continue
                sender = m.get("sender", "")
                role = "user" if sender == "human" else "assistant" if sender == "assistant" else None
                if role is None:
                    continue
                text = m.get("text") or ""
                if not text.strip():
                    continue
                t = {"role": role, "text": _truncate(text, 500), "at": ts.isoformat()}
                if total_chars + len(t["text"]) > max_chars:
                    truncated = True
                    break
                turns_out.append(t)
                total_chars += len(t["text"])

            if turns_out:
                conversations.append({"name": convo.get("name") or convo.get("title") or "", "turns": turns_out})
            if truncated:
                break

        return _ok({
            "source_file": latest.name,
            "conversations_count": len(conversations),
            "truncated": truncated,
            "conversations": conversations,
        })
    except Exception as e:
        return _err(f"fetch_claude_ai_export failed: {e}")
