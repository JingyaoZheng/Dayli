"""Helpers for listing / viewing / deleting previously-generated daily summaries.

Two surfaces:

* **Local** — every successful greeting writes ``logs/<YYYY-MM-DD>.md``.
  ``list_local_report_dates()`` returns the available dates; ``read_local_log()``
  returns the markdown text.
* **Notion** — each journal entry's page URL can be resolved on demand, and
  the list of all non-archived entries can be fetched with
  ``list_notion_journal_dates()``. Notion is the source of truth, so the
  dialog always renders whatever is *actually* up there right now.
"""
from __future__ import annotations

import logging
import re
import webbrowser
from pathlib import Path

from src.config import Config

log = logging.getLogger(__name__)

_DATE_FILE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def list_local_report_dates(cfg: Config) -> list[str]:
    """All ``YYYY-MM-DD`` dates that have a local log file, newest first."""
    if not cfg.logs_dir.exists():
        return []
    dates = [p.stem for p in cfg.logs_dir.glob("*.md") if _DATE_FILE_RE.match(p.stem)]
    return sorted(dates, reverse=True)


def extract_tldr(markdown: str) -> str:
    """Pull section-6 ("一句话总结" / "TL;DR") first content line as a one-line
    preview for the reports list. Skips headings, separators, and the italic
    `_生成于 ..._` / `_cost=..._` meta lines the greeting flow appends."""
    lines = markdown.splitlines()
    for i, line in enumerate(lines):
        if line.startswith("#") and ("一句话总结" in line or "TL;DR" in line.upper()):
            for j in range(i + 1, len(lines)):
                s = lines[j].strip()
                if not s:
                    continue
                if s.startswith("#") or s.startswith("---"):
                    break
                # Skip the generation-stamp / cost italic meta lines.
                if s.startswith("_") and s.endswith("_"):
                    continue
                # Light markdown-strip so "*bold*" / inline code reads cleanly.
                return s.replace("**", "").replace("*", "").replace("`", "")
    return ""


def read_tldr_for_date(cfg: Config, date_iso: str) -> str:
    """Convenience: read local log and extract its TL;DR. Empty string if
    the file is missing or the TL;DR heading isn't where we expect."""
    path = cfg.logs_dir / f"{date_iso}.md"
    if not path.exists():
        return ""
    try:
        return extract_tldr(path.read_text(encoding="utf-8"))
    except OSError:
        return ""


def list_notion_journal_dates(cfg: Config) -> dict[str, str]:
    """Return ``{date_iso: page_id}`` for every journal page. Empty dict on
    any error — caller is expected to gracefully fall back to local-only."""
    if not cfg.notion_token or not cfg.notion_journal_db_id:
        return {}
    try:
        from notion_client import Client as NotionClient

        from src.notion_helpers import get_data_source_id

        notion = NotionClient(auth=cfg.notion_token)
        ds_id = get_data_source_id(notion, cfg.notion_journal_db_id)

        dates: dict[str, str] = {}
        start_cursor: str | None = None
        # One page_size=100 call covers 3+ months of daily entries; paginate
        # beyond that only if the user has a very long history.
        while True:
            kwargs = {
                "data_source_id": ds_id,
                "sorts": [{"property": cfg.notion_journal_date_prop, "direction": "descending"}],
                "page_size": 100,
            }
            if start_cursor:
                kwargs["start_cursor"] = start_cursor
            res = notion.data_sources.query(**kwargs)
            for row in res.get("results") or []:
                # Defensive: skip anything flagged as archived / in trash.
                # Notion's query filters these by default, but depending on
                # SDK version either field can appear; don't surface zombies.
                if row.get("archived") or row.get("in_trash"):
                    continue
                props = row.get("properties") or {}
                date_prop = props.get(cfg.notion_journal_date_prop) or {}
                date_val = (date_prop.get("date") or {}).get("start")
                if date_val:
                    # Keep only the date portion (Notion may return full ISO timestamp).
                    date_only = date_val.split("T", 1)[0]
                    dates.setdefault(date_only, row["id"])
            if not res.get("has_more"):
                break
            start_cursor = res.get("next_cursor")
        return dates
    except Exception:
        log.exception("failed to list Notion journal dates")
        return {}


def delete_local_log(cfg: Config, date_iso: str) -> bool:
    """Remove ``logs/<date>.md``. Returns True on success, False if missing."""
    path = cfg.logs_dir / f"{date_iso}.md"
    if not path.exists():
        return False
    try:
        path.unlink()
    except OSError:
        log.exception("failed to delete local log %s", path)
        return False
    return True


def archive_notion_journal_page(cfg: Config, page_id: str) -> bool:
    """Archive a Notion page (Notion's closest thing to delete — recoverable
    for 30 days). Returns True on success, False on any API failure."""
    if not cfg.notion_token:
        return False
    try:
        from notion_client import Client as NotionClient

        notion = NotionClient(auth=cfg.notion_token)
        notion.pages.update(page_id=page_id, archived=True)
        return True
    except Exception:
        log.exception("failed to archive Notion page %s", page_id)
        return False


def read_local_log(path: Path) -> str:
    return path.read_text(encoding="utf-8")


# Reason codes returned by ``open_notion_latest`` so callers can pick the
# right user-facing message. ``"opened"`` is the success case; the two error
# cases are kept distinct because "DB empty" is a recoverable state (re-run
# the greeting) while "API failure" points at config/network.
NOTION_OPENED = "opened"
NOTION_UNCONFIGURED = "unconfigured"  # missing token or DB id
NOTION_EMPTY = "empty"                # query succeeded, zero rows
NOTION_API_ERROR = "api_error"        # any exception during query


def latest_notion_page_url(cfg: Config) -> tuple[str, str | None]:
    """Resolve the URL of the newest page in the journal DB on demand.

    Returns ``(reason, url)``. ``url`` is only non-None when reason is
    ``NOTION_OPENED``. The reason distinguishes "no entries yet" (the DB is
    empty — often a recoverable "greeting hasn't written it yet" state) from
    any API-level failure (network / auth / schema mismatch).
    """
    if not cfg.notion_token or not cfg.notion_journal_db_id:
        return NOTION_UNCONFIGURED, None
    try:
        from notion_client import Client as NotionClient

        from src.notion_helpers import get_data_source_id

        notion = NotionClient(auth=cfg.notion_token)
        ds_id = get_data_source_id(notion, cfg.notion_journal_db_id)
        res = notion.data_sources.query(
            data_source_id=ds_id,
            sorts=[{"property": cfg.notion_journal_date_prop, "direction": "descending"}],
            page_size=1,
        )
        results = res.get("results") or []
        if not results:
            return NOTION_EMPTY, None
        return NOTION_OPENED, results[0].get("url")
    except Exception:
        log.exception("failed to resolve latest Notion page URL")
        return NOTION_API_ERROR, None


def open_notion_latest(cfg: Config) -> str:
    """Open the most recent journal page in the default browser. Returns one
    of the ``NOTION_*`` reason codes so the caller can show a targeted
    message on failure."""
    reason, url = latest_notion_page_url(cfg)
    if reason == NOTION_OPENED and url:
        webbrowser.open(url)
        return NOTION_OPENED
    return reason
