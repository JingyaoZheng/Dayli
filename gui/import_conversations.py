"""Extract ``conversations.json`` from a dragged Claude/ChatGPT export zip
and drop it into the matching data-source directory.

The daily-report tools (``fetch_chatgpt_export`` / ``fetch_claude_ai_export``
in ``src/tools_chat_history.py``) already scan their configured dirs for the
newest ``*.json`` — so extracting into those dirs is enough; no further
wiring is needed.

Format detection uses first-record shape:
- Claude exports: each record has ``chat_messages``
- ChatGPT exports: each record has ``mapping``
"""
from __future__ import annotations

import json
import logging
import zipfile
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

log = logging.getLogger(__name__)

_CONVERSATIONS_NAME = "conversations.json"


@dataclass
class ImportResult:
    ok: bool
    kind: str           # 'claude' | 'openai' | 'unknown'
    count: int
    output_path: Path | None
    error_key: str | None  # i18n key when ok == False


def _detect_kind(records: object) -> str:
    if not isinstance(records, list) or not records:
        return "unknown"
    first = records[0]
    if not isinstance(first, dict):
        return "unknown"
    if "chat_messages" in first:
        return "claude"
    if "mapping" in first:
        return "openai"
    return "unknown"


def extract_conversations_zip(
    zip_path: Path,
    claude_dir: Path,
    openai_dir: Path,
) -> ImportResult:
    """Open ``zip_path``, pull out ``conversations.json``, dispatch to the
    matching export dir based on detected schema. Returns an ``ImportResult``
    — caller uses ``error_key`` to format the bubble message."""
    if not zipfile.is_zipfile(zip_path):
        return ImportResult(False, "unknown", 0, None, "import_error_not_zip")

    try:
        with zipfile.ZipFile(zip_path, "r") as zf:
            member = next(
                (n for n in zf.namelist() if n.endswith(_CONVERSATIONS_NAME)),
                None,
            )
            if member is None:
                return ImportResult(False, "unknown", 0, None, "import_error_no_conversations")
            with zf.open(member) as fp:
                raw = fp.read()
    except (zipfile.BadZipFile, OSError):
        log.exception("read zip failed: %s", zip_path)
        return ImportResult(False, "unknown", 0, None, "import_error_read_failed")

    try:
        records = json.loads(raw)
    except json.JSONDecodeError:
        log.exception("malformed JSON in %s", zip_path)
        return ImportResult(False, "unknown", 0, None, "import_error_malformed")

    kind = _detect_kind(records)
    if kind == "unknown":
        return ImportResult(False, "unknown", 0, None, "import_error_unknown_schema")

    target_dir = claude_dir if kind == "claude" else openai_dir
    target_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y-%m-%d_%H%M%S")
    out = target_dir / f"{ts}.json"
    out.write_bytes(raw)
    count = len(records)
    log.info("imported %d %s conversations → %s", count, kind, out)
    return ImportResult(True, kind, count, out, None)
